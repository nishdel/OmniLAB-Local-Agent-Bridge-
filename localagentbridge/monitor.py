"""Read-only browser views over existing job and usage records; no executor.

Only configured stores are opened. URL parameters never select filesystem paths.
Historical stores are read without migrations, including while workers own them.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import time

from .usage_report import aggregate, select_streams

MAX_ROWS = 100000


def approved(repository, roots):
    if not repository:
        return False
    try:
        path = Path(repository).resolve()
        return any(path.is_relative_to(Path(root).resolve()) for root in roots)
    except (OSError, ValueError):
        return False


def object_value(raw):
    try:
        value = json.loads(raw or '{}')
        return value if isinstance(value, dict) else {}
    except (TypeError, ValueError):
        return {}


def store_key(config):
    return hashlib.sha256(str(config.data_dir.resolve()).encode()).hexdigest()


class MonitorView:
    def __init__(self, config):
        self.config = config
        self.roots = config.approved_projects or ([str(config.source_root)] if config.source_root else [])
        self.data_roots = list(dict.fromkeys([config.data_dir, *(Path(p) for p in config.monitor_data_dirs)]))
        self.errors = []
        self.truncated = False

    def read(self, path, table, optional=False):
        if not path.is_file():
            if not optional:
                self.errors.append({'store': path.parent.name, 'reason': 'Store does not exist'})
            return []
        try:
            with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=1) as db:
                db.row_factory = sqlite3.Row
                if not db.execute('SELECT 1 FROM sqlite_master WHERE type=? AND name=?', ('table', table)).fetchone():
                    if optional:
                        return []
                    raise ValueError('Required table missing')
                rows = [dict(row) for row in db.execute(f'SELECT * FROM {table} LIMIT ?', (MAX_ROWS + 1,))]
                self.truncated |= len(rows) > MAX_ROWS
                return rows[:MAX_ROWS]
        except (OSError, sqlite3.Error, ValueError):
            self.errors.append({'store': path.parent.name, 'table': table,
                                'reason': 'Store unreadable, busy, or incompatible; check monitor logs and permissions'})
            return []

    def snapshot(self, *, project=None, state=None, offset=0, limit=50, since=0, until=None, task_id=None):
        self.errors, self.truncated = [], False
        scope = {}
        def in_scope(repository):
            # Resolve each unique path once per view. Repeating filesystem
            # resolution for every receipt makes long histories needlessly slow.
            if repository not in scope:
                scope[repository] = approved(repository, self.roots)
            return scope[repository]
        until = time.time() if until is None else until
        companion = self.config.data_dir / 'companion' / 'companion.sqlite3'
        def history(table):
            return [r for root in self.data_roots
                    for r in self.read(root/'companion'/'companion.sqlite3', table, optional=True)]
        runs = {r['id']: r for r in history('runs')
                if in_scope(r.get('repository'))}
        if project:
            runs = {k: r for k, r in runs.items() if r['repository'] == project}
        contracts = {r['job_id']: r for r in history('contract_jobs')}
        reviews = {r['job_id']: r for r in history('events')}
        measurements = defaultdict(list)
        seen_measurements = set()
        for row in history('task_measurements'):
            if (row['job_id'], row['key']) not in seen_measurements:
                measurements[row['job_id']].append(object_value(row.get('payload')))
                seen_measurements.add((row['job_id'], row['key']))
        jobs = {}
        for row in history('jobs'):
            run = runs.get(row['run_id'])
            if run is None:
                continue
            request = object_value(row.get('request'))
            contract = request.get('contract') or {}
            lifecycle = contracts.get(row['id'], {})
            review = reviews.get(row['id'], {})
            elapsed = (row['ended'] - row['started']) if row.get('ended') is not None and row.get('started') is not None else None
            metrics = measurements[row['id']]
            evidence = object_value(lifecycle.get('evidence'))
            def observed(key):
                values = [m.get('metrics', {}).get(key) for m in metrics if m.get('kind') == 'observed']
                known = [v for v in values if v is not None]
                return sum(known) if known else None
            jobs[row['id']] = dict(id=row['id'], task_id=contract.get('task_id', row['task_key']),
                run_id=row['run_id'], repository=run['repository'], base_revision=run['base_revision'],
                state=row['state'], created=row['created'], started=row.get('started'), ended=row.get('ended'),
                seconds=elapsed, lane=lifecycle.get('lane', 'local_advisory'),
                agent='OpenHands' if lifecycle.get('lane') == 'local_implementation' else
                      'Codex' if lifecycle.get('lane') == 'codex_direct' else 'OmniLab advisory',
                model=contract.get('model') or request.get('model') or 'unknown',
                backend='codex' if lifecycle.get('lane') == 'codex_direct' else lifecycle.get('backend'),
                attempt=lifecycle.get('attempt_number'),
                retries=max(0, lifecycle['attempt_number'] - 1) if lifecycle.get('attempt_number') else None,
                iterations=observed('iterations'), human_interventions=observed('human_interventions'),
                codex_interventions=observed('codex_interventions'),
                verification=lifecycle.get('verification_status', 'unknown'),
                review=lifecycle.get('review_status') or review.get('decision') or review.get('state', 'unknown'),
                integration=lifecycle.get('integration_status', 'unknown'),
                candidate_hash=lifecycle.get('candidate_hash'),
                tests=[{k:c.get(k) for k in ('id','exit_code','timed_out','skip_detected','output_truncated')}
                       for c in evidence.get('checks', []) if isinstance(c,dict)],
                changed_files=evidence.get('files_changed', []),
                error=str(row.get('error') or '')[:2000], cancelled=bool(row.get('cancel_requested')),
                measurements=metrics, usage={'cloud': aggregate([]), 'local': aggregate([])})
        records, bindings, activities = [], {}, []
        paths = [path for root in self.data_roots
                 for path in (root/'usage.sqlite3', root/'companion'/'usage'/'usage.sqlite3')]
        for path in paths:
            for b in self.read(path, 'usage_bindings', optional=True):
                key = (b['kind'], b['session_id'], b['logical_id'])
                if key not in bindings:
                    bindings[key] = b
                elif bindings[key] is not None and any(bindings[key].get(k) != b.get(k)
                                                       for k in ('run_id', 'task_id', 'category')):
                    bindings[key] = None
                    self.errors.append({'reason': 'Conflicting task attribution across configured stores'})
            for r in self.read(path, 'usage', optional=True):
                r['_store'] = str(path)
                records.append(r)
            activities.extend(self.read(path, 'activity', optional=True))
        visible, excluded = [], 0
        for r in records:
            kind = 'local' if r['source'] == 'local' else 'cloud'
            # A whole-session binding applies to any observed stream for that
            # session, including collector records in another configured store.
            key = (kind, r['session_id'], r.get('logical_id') or '')
            b = bindings.get(key) if key in bindings else bindings.get((kind, r['session_id'], ''))
            # Accounting runs may use human labels distinct from executor run IDs.
            # A receipt's original executor session remains authoritative evidence.
            run = runs.get((b or {}).get('run_id')) or runs.get(r['session_id'])
            repository = (run or {}).get('repository') or r.get('repository')
            if not in_scope(repository) or (project and repository != project):
                excluded += 1
                continue
            r['repository'] = repository
            r['binding'] = b
            if since <= r['started'] <= until:
                visible.append(r)
        # Copies imported into two stores retain their event identity. Prefer the
        # attributed copy, never add it twice. Stream preference is shared with CLI.
        unique = {}
        for r in visible:
            key = (r['source'], r['session_id'], r['id'])
            if key not in unique or r['binding']:
                unique[key] = r
        visible = select_streams(list(unique.values()))
        for job in jobs.values():
            for kind in ('cloud', 'local'):
                rows = []
                for r in visible:
                    if (r['source'] == 'local') != (kind == 'local'):
                        continue
                    binding = r.get('binding') or {}
                    task_bound = binding.get('run_id') == job['run_id'] and binding.get('task_id') == job['task_id']
                    # Exact local attempt IDs take precedence over a shared
                    # parent-task label, otherwise retry receipts appear twice.
                    belongs = r['logical_id'] == job['id'] if kind == 'local' and r.get('logical_id') else task_bound
                    if belongs:
                        rows.append(r)
                job['usage'][kind] = aggregate(rows)
        selected = [j for j in jobs.values() if since <= j['created'] <= until]
        states = Counter(j['state'] for j in selected)
        durations = [j['seconds'] for j in selected if j['seconds'] is not None]
        accepted = sum(j['review'] in ('accepted', 'accepted_after_local_retry', 'accepted_first_pass') for j in selected)
        terminal = sum(states.get(k, 0) for k in ('succeeded', 'failed', 'cancelled', 'interrupted'))
        retries = sum(j['retries'] for j in selected if j['retries'] is not None)
        execution_paths = []
        for lane in sorted({j['lane'] for j in selected}):
            members = [j for j in selected if j['lane'] == lane]
            ids = {j['id'] for j in members}
            labels = {(j['run_id'], j['task_id']) for j in members}
            receipts = [r for r in visible if
                        (r['source'] == 'local' and r.get('logical_id') in ids) or
                        ((r.get('binding') or {}).get('run_id'),
                         (r.get('binding') or {}).get('task_id')) in labels]
            elapsed = [j['seconds'] for j in members if j['seconds'] is not None]
            execution_paths.append(dict(lane=lane, tasks=len(members),
                accepted=sum(j['review'] == 'accepted' for j in members),
                failed=sum(j['state'] == 'failed' for j in members),
                average_seconds=sum(elapsed)/len(elapsed) if elapsed else None,
                usage={kind: aggregate([r for r in receipts if (r['source']=='local') == (kind=='local')])
                       for kind in ('cloud','local')}))
        groups, daily = defaultdict(list), defaultdict(list)
        for r in visible:
            kind = 'local' if r['source'] == 'local' else 'cloud'
            groups[(kind, r['model'])].append(r)
            daily[(datetime.fromtimestamp(r['started'], timezone.utc).date().isoformat(), kind)].append(r)
        settings = {r['key']: object_value(r['value']) if r['key'] == 'controller_process' else r['value']
                    for r in self.read(companion, 'settings', optional=True)}
        try:
            from .process_control import alive
            controller_alive = alive(settings.get('controller_process'))
        except (OSError, ValueError, TypeError):
            controller_alive = None
        if state:
            selected = [j for j in selected if j['state'] == state]
        if task_id:
            selected = [j for j in selected if j['id'] == task_id]
        selected.sort(key=lambda j: (j['created'], j['id']), reverse=True)
        active = [dict(model=a['model'], source=a['source'], started=a['started'], updated=a['updated'],
                       status=a['status'], output_tokens=a.get('output_tokens'), live_tokens='estimated')
                  for a in activities if in_scope(a.get('repository')) and a['status'] == 'active'
                  and time.time() - a['updated'] <= self.config.stale_seconds
                  and (not project or a.get('repository') == project)]
        return dict(schema_version=1, generated_at=time.time(), store_key=store_key(self.config),
            projects=sorted({r['repository'] for r in runs.values()} | {r['repository'] for r in visible}),
            controller={'running': controller_alive, 'jobs_active': sum(j['state'] not in ('succeeded','failed','cancelled','interrupted') for j in jobs.values())},
            activity=active, tasks=selected[offset:offset+limit], total_tasks=len(selected), offset=offset,
            execution_paths=execution_paths,
            next_offset=offset+limit if offset+limit < len(selected) else None,
            overview=dict(states=dict(states), accepted=accepted, recorded_tasks=sum(states.values()),
                execution_success_rate=states.get('succeeded', 0)/terminal if terminal else None,
                execution_failure_rate=states.get('failed', 0)/terminal if terminal else None,
                rate_denominator='Terminal attempts, including cancelled/interrupted; retries are separate attempts',
                average_completion_seconds=sum(durations)/len(durations) if durations else None,
                retries=retries),
            usage={kind: aggregate([r for r in visible if (r['source']=='local') == (kind=='local')]) for kind in ('cloud','local')},
            models=[dict(kind=k, model=m, **aggregate(rows)) for (k,m),rows in sorted(groups.items())],
            trends=[dict(day=d, kind=k, **aggregate(rows)) for (d,k),rows in sorted(daily.items())],
            coverage={'errors': self.errors, 'truncated': self.truncated, 'excluded_unattributed_or_unapproved': excluded,
                      'last_usage_at': max((r['started'] for r in visible), default=None),
                      'complete_task_accounting': False,
                      'note': 'Observed records only. Missing counters and unbound cloud supervision remain unknown.'},
            savings={'status':'not established', 'cloud_tokens_avoided':None, 'money_saved':None},
            storage=[{'store':p.parent.name, 'bytes':sum(f.stat().st_size for f in (p,Path(str(p)+'-wal'),Path(str(p)+'-shm')) if f.exists()),
                      'budget_bytes':self.config.telemetry_max_bytes} for p in paths],
            semantics='Input includes cached input; output includes reasoning. Local tokens are not cloud tokens saved. Tokens are not subscription charges.')
