"""Import allowlisted usage from saved codex exec JSON; never invoke Codex."""
import hashlib
import json
import math
from pathlib import Path
from .telemetry import TOKEN_FIELDS


def import_receipt(store, path, *, model, repository, started):
    path = Path(path).resolve(strict=True)
    if path.stat().st_size > 64*1024*1024:
        raise ValueError('Receipt exceeds 64 MiB import bound')
    if not model or not repository or not math.isfinite(started) or started < 0:
        raise ValueError('Exact model, repository and observed start time required')
    session = None
    turn = 0
    rows = []
    failed = 0
    with path.open('rb') as stream:
        for raw in stream:
            if len(raw) > 2*1024*1024:
                raise ValueError('Receipt line exceeds 2 MiB')
            if not raw.endswith(b'\n'):
                raise ValueError('Receipt ends with an incomplete line; retry after completion')
            e = json.loads(raw)
            if e.get('type') == 'thread.started':
                new = e.get('thread_id')
                if not isinstance(new,str) or not new or (session and session != new):
                    raise ValueError('Receipt must belong to one identified session')
                session = new
            if e.get('type') in ('turn.completed','turn.failed'):
                if not session:
                    raise ValueError('Missing thread.started identity')
                turn += 1
                failed += e['type']=='turn.failed'
                usage = e.get('usage') or {}
                values = {}
                for key in TOKEN_FIELDS:
                    value = usage.get(key)
                    if value is not None and (type(value) is not int or value < 0):
                        raise ValueError('Invalid provider counter')
                    values[key] = value
                if values['total_tokens'] is None and values['input_tokens'] is not None and values['output_tokens'] is not None:
                    values['total_tokens'] = values['input_tokens'] + values['output_tokens']
                fingerprint = hashlib.sha256(json.dumps([session,turn]).encode()).hexdigest()
                rows.append(dict(id='codex-json:'+fingerprint,source='codex_json',session_id=session,
                                 logical_id='receipt-turn-'+str(turn),model=model,repository=repository,
                                 started=started,status='error' if e['type']=='turn.failed' else 'ok',**values))
    if not session or not rows:
        raise ValueError('No completed/failed turn receipts; usage remains unavailable')
    # Session/ordinal identity requires a complete session receipt, never an
    # independently resumed fragment. Conflicting imports must not add usage.
    with store.connect() as db:
        for row in rows:
            old = db.execute('SELECT * FROM usage WHERE id=?', (row['id'],)).fetchone()
            if old and any(old[k] != row[k] for k in (*TOKEN_FIELDS, 'model', 'repository', 'status')):
                raise ValueError('Conflicting receipt for this session/turn; use a complete dedicated-session receipt')
    for row in rows:
        store.usage(**row)
    return {'session_id':session,'turns':turn,'failed_turns':failed,'source':'codex exec JSON',
            'timestamp_scope':'Caller-observed trial start; per-turn completion times not exposed by these events',
            'coverage':'Reported turns only; failures without counters remain unknown. Bind the complete supervisor session separately.'}
