"""Controller and independent, serial local worker. CLI/file interface, no listener."""
import asyncio
import hashlib
from pathlib import Path
import subprocess
import sys
import time

from .bridge import Bridge
from .companion_store import CompanionStore
from .config import Config
from .process_control import Lock, detached, identity
from .selection import discover, select_model


def git_identity(repository):
    repository = Path(repository).resolve(strict=True)
    def git(*args):
        return subprocess.check_output(['git','-C',str(repository),*args],text=True,
            stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform=='win32' else 0).strip()
    root = Path(git('rev-parse','--show-toplevel')).resolve()
    if root != repository:
        raise ValueError('Select a repository/worktree root')
    return str(root), git('rev-parse','HEAD')


def verify_repository(run):
    root, revision = git_identity(run['repository'])
    if revision != run['base_revision']:
        raise ValueError('Repository base revision changed; create a new run after reviewing changes')
    return root


async def submit(store, config, run_id, task_key, tool, objective, content, model=None, no_deadline=False,
                 execution=None, **options):
    if execution not in (None,'exact','routed'):
        raise ValueError('Unknown execution mode')
    if execution=='routed' and model is not None:
        raise ValueError('An exact model override conflicts with configured routing')
    if execution=='routed' or execution is None and model is None and config.roles:
        from dataclasses import replace
        from .companion_workflows import submit_service
        return await submit_service(store,replace(config,no_inference_deadline=no_deadline),run_id,
                                    task_key,tool,objective,content,**options)
    if options:
        raise ValueError('Role/routing/consensus options require routed execution')
    if tool not in ('analyze_code','summarize_context','review_diff','analyze_test_output','second_opinion'):
        raise ValueError('Unsupported bounded contribution tool')
    if not content.strip() or len(content)+len(objective)>config.max_input_chars:
        raise ValueError('Empty or oversized contribution; supply a bounded excerpt')
    snap = store.snapshot(run_id)
    if not snap['runs']:
        raise ValueError('Unknown run')
    run = snap['runs'][0]
    verify_repository(run)
    if config.source_root is None or str(config.source_root) != run['repository']:
        raise ValueError('Configured source_root must match the selected worktree')
    rows = await discover(config)
    selected = select_model(rows, model or store.setting('default_model') or config.adaptive.preferred_model or config.model)
    selected_backend = selected.get('backend', 'ollama')
    selected_name = selected.get('model', selected['name'])
    if any(p['model']==selected_name and p['backend']==selected_backend for p in config.selective.get('model_profiles', [])):
        from .local_profile import resolve_contract
        from .selective import prepare
        from .task_store import TaskStore
        c = resolve_contract(config, dict(task_id=task_key, objective=objective, requirement_ref='Companion '+tool,
            acceptance={'advisory':'Answer the bounded request; supervisor independently reviews findings'},
            repository=run['repository'],base_revision=run['base_revision'],context=content,model=selected_name,backend=selected_backend,
            requested_lane='local_advisory',risk='low',ambiguity=False,supervisor_approved=True,
            coherent_scope=True,reversible=True,category='advisory'))
        requests = await prepare(config,[c])
        return TaskStore(store).submit_many(run_id,requests)[0]
    if selected_backend != 'ollama':
        raise ValueError('Strata selection requires a qualified selective profile')
    request = dict(tool=tool, objective=objective, content=content, selection=selected,
                   endpoint=config.endpoint, timeout_seconds=None if no_deadline else config.timeout_seconds,
                   max_input_chars=config.max_input_chars, max_output_tokens=config.max_output_tokens,
                   max_output_bytes=config.max_output_bytes, num_ctx=config.num_ctx,
                   source_sha256=hashlib.sha256(content.encode()).hexdigest(),
                   thinking=next((p.thinking for p in config.model_registry if p.name==selected['name']), config.thinking))
    return store.submit(run_id, task_key, request)


def job_config(store, job):
    req = job['request']
    run = store.snapshot(job['run_id'])['runs'][0]
    verify_repository(run)
    cfg = Config(model=req['selection']['name'], endpoint=req['endpoint'], source_root=Path(run['repository']),
                 data_dir=store.directory/'usage', max_input_chars=req['max_input_chars'],
                 max_output_tokens=req['max_output_tokens'], max_output_bytes=req['max_output_bytes'],
                 num_ctx=req['num_ctx'], timeout_seconds=req['timeout_seconds'] or 180,
                 no_inference_deadline=req['timeout_seconds'] is None, thinking=req['thinking'])
    return cfg


async def execute(store, job):
    if job['request'].get('execution') == 'contract':
        from .selective import execute as execute_contract
        return await execute_contract(store,job)
    attempt = job['attempt_id']
    service = None
    journal = None
    started = time.time()
    try:
        req = job['request']
        if req.get('execution') in ('workflow','routed'):
            from .companion_workflows import service_for, perform, usage_since
            service = service_for(store,job)
            if req['execution']=='workflow':
                from .workflow_recovery import RecoveryJournal
                journal = RecoveryJournal(service.workflows.ledger,job)
                service.workflows.ledger.journal = journal
            bridge = service.bridge
            task = asyncio.create_task(perform(service,req))
        else:
            cfg = job_config(store, job)
            selection = select_model(await discover(cfg), cfg.model)
            if selection.get('digest') != req['selection'].get('digest'):
                raise ValueError('Selected model digest changed since submission')
            bridge = Bridge(cfg)
            task = asyncio.create_task(bridge.analyze(req['tool'],req['content'],req['objective'],with_metadata=True))
        try:
            while not task.done():
                if store.job(job['id'])['cancel_requested']:
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
                    store.complete(job['id'],attempt,state='cancelled',error='HTTP request cancelled; shared Ollama may continue inference')
                    return
                # Controller runtime checks cancellation; no Codex/model polling calls.
                await asyncio.wait({task}, timeout=.25)
            result = task.result()
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task,return_exceptions=True)
        if service:
            usage = usage_since(service,started)
        else:
            with bridge.store.connect() as db:
                row = db.execute('SELECT * FROM usage WHERE id=?',(result['_meta']['request_id'],)).fetchone()
                usage = dict(row) if row else None
        if journal:
            journal.deliver(store,job['id'])
        else:
            store.complete(job['id'],attempt,result={'answer':result,'usage':usage})
    except Exception as error:
        if journal:
            with journal.ledger.store.connect() as db:
                operation = journal.operation(db,job['id'])
            if operation and operation['receipt']:
                # The authoritative transition already committed. Do not replace
                # it with a failure merely because downstream delivery failed.
                raise
        store.complete(job['id'],attempt,error=type(error).__name__+': '+str(error),state='failed')


def worker(directory):
    import threading
    from .queue_health import reconcile_locked
    store = CompanionStore(directory)
    with Lock(store.directory/'worker.lock'):
        stop=threading.Event()
        owner=identity()
        owner.pop('args',None)  # Heartbeats need process identity only, never command-line content.
        def pulse():
            while not stop.wait(5):
                store.setting('worker_pulse',dict(process=owner,time=store.clock()))
        store.setting('worker_pulse',dict(process=owner,time=store.clock()))
        thread=threading.Thread(target=pulse,daemon=True)
        thread.start()
        try:
            _drain(store,reconcile_locked)
        finally:
            stop.set()
            thread.join(timeout=6)


def _drain(store,reconcile_locked):
    from .companion_recovery import recover_locked
    recover_locked(store)
    # An acquired kernel lock proves there is no previous cooperating worker.
    # A crash after complete() but before finally/release() must retain an
    # explicit uncertainty that the supervisor can reconcile, not strand an
    # active reservation forever or replay completed inference.
    reservation = store.snapshot().get('inference_reservation')
    if reservation and reservation['job_id'].startswith('application-'):
        return  # The independent application gateway exclusively owns this lease.
    if reservation and reservation['state'] == 'active':
        reserved = store.job(reservation['job_id'])
        if reserved['state'] != 'running' and reserved['attempt_id']==reservation['attempt_id']:
            from .task_store import TaskStore
            TaskStore(store).release(reserved, confirmed=False)
    for old in store.snapshot()['jobs']:
        if old['state']=='running' and old['request'].get('execution')=='contract':
            from .task_store import TaskStore
            if old['request']['routing']['effective_lane']=='local_implementation':
                asyncio.run(execute(store,old))
            else:
                TaskStore(store).release(old, confirmed=False)
                TaskStore(store).update(old,execution_status='interrupted',review_status='escalated')
                store.complete(old['id'],old['attempt_id'],state='interrupted',error='Uncertain contract inference; not replayed')
            continue
        if old['state']=='running':
            store.complete(old['id'],old['attempt_id'],state='interrupted',error='Worker exited; generation cannot resume mid-token')
    while True:
        job = store.claim_job(identity())
        if job is None:
            if reconcile_locked(store):
                store.setting('queue_recovery',dict(state='idle verified',time=store.clock()))
                continue
            return
        asyncio.run(execute(store,job))


def _spawn(store, mode):
    runtime = Path(__file__).resolve().parents[1]
    return detached([sys.executable,'-B','-m','localagentbridge.companion',mode,str(store.directory)],
                    runtime, store.directory/'worker.stdout.log',store.directory/'worker.stderr.log')


def _needed(store):
    from .task_store import eligible
    if store.setting('paused'):
        return False
    with store.db() as db:
        if db.execute("SELECT 1 FROM jobs WHERE state='running'").fetchone():
            return True
        rows=db.execute("SELECT j.* FROM jobs j JOIN runs r ON r.id=j.run_id WHERE j.state='queued' AND r.cancel_requested=0").fetchall()
        return any(eligible(db,row) for row in rows)


def dispatch_queue(directory):
    # The supervisor outlives the stdio client. Only the worker can acquire a
    # job or reconcile a reservation. The dispatcher never changes job state.
    store=CompanionStore(directory)
    lock=Lock(store.directory/'dispatcher.lock')
    try:
        lock.__enter__()
    except RuntimeError:
        return
    failed=0
    checks=0
    try:
        while not store.setting('paused'):
            try:
                with Lock(store.directory/'worker.lock'):
                    pass
            except RuntimeError:
                time.sleep(2)
                continue
            store.setting('dispatch_attempt',store.clock())
            child=_spawn(store,'worker')
            code=child.wait()
            if code:
                failed+=1
                store.setting('queue_recovery',dict(state='worker exited',code=code,time=store.clock()))
                if failed>=3:
                    store.setting('queue_recovery',dict(state='restart limit',time=store.clock()))
                    return
                time.sleep(failed)
                continue
            state=store.snapshot()
            row=state.get('inference_reservation')
            if row and row['job_id'].startswith('application-'):
                return
            if row and row['state']=='cancellation_pending' and row['backend']=='ollama':
                checks+=1
                if checks>20:
                    store.setting('queue_recovery',dict(state='idle unverified; operator review required',time=store.clock()))
                    return
                store.setting('queue_recovery',dict(state='waiting for provider idle',time=store.clock(),next_check=store.clock()+10))
                time.sleep(10)
                continue
            if row:
                store.setting('queue_recovery',dict(state='idle unverified; operator review required',time=store.clock()))
                return
            if not _needed(store):
                break
    finally:
        lock.__exit__(None,None,None)
    # Cover submissions between the last empty read and kernel lock release.
    if _needed(store):
        ensure_worker(store)


def ensure_worker(store, *, controller=False):
    from .queue_health import controlled
    if (store.setting('queue_recovery') or {}).get('state') in ('restart limit','idle unverified; operator review required'):
        return None
    with store.db() as db:
        reservation=db.execute('SELECT job_id,backend,state FROM inference_reservation WHERE singleton=1').fetchone()
    if reservation and reservation['job_id'].startswith('application-'):
        return None
    if not controller and controlled(store):
        return None  # The independent controller owns process creation.
    if controller:
        # Never loop on a dependency, unknown lease, or exhausted restart budget.
        if not reservation and not _needed(store):
            return None
        if reservation and reservation['state']=='cancellation_pending' and reservation['backend']!='ollama':
            return None
    snapshot = store.snapshot()
    if snapshot['paused'] or not (snapshot.get('inference_reservation') or
            any(j['state'] in ('queued','running') for j in snapshot['jobs'])):
        return None
    try:
        with Lock(store.directory/'dispatcher.lock'):
            pass
    except RuntimeError:
        return None
    store.setting('dispatch_attempt',store.clock())
    return _spawn(store,'dispatcher')


def serve(directory, codex_exe=None, once=False):
    from .callbacks import dispatch
    store = CompanionStore(directory)
    with Lock(store.directory/'controller.lock'):
        store.recover_deliveries()
        from .companion_recovery import recover
        try:
            recover(store)
        except RuntimeError:
            pass  # A cooperating live worker still owns the journal.
        store.setting('controller_stop',False)
        store.setting('controller_process',identity())
        # Starting a new standalone controller after repair is an explicit
        # restart. Retain the prior diagnostic and never clear a lease.
        recovery=store.setting('queue_recovery') or {}
        if recovery.get('state')=='restart limit':
            store.setting('queue_recovery',dict(state='controller restarted',time=store.clock(),prior=recovery))
        child=None
        try:
            while not store.setting('controller_stop'):
                store.setting('controller_heartbeat',store.clock())
                if child is None or child.poll() is not None:
                    if child is not None and child.returncode:
                        store.setting('queue_recovery',dict(state='restart limit',time=store.clock()))
                    child=ensure_worker(store,controller=True)
                if codex_exe:
                    event = store.claim_event()
                    if event:
                        dispatch(store,event,codex_exe)
                if once:
                    return
                time.sleep(1)  # Process scheduling; no active Codex turn while waiting.
        finally:
            store.setting('controller_stopped_at',store.clock())


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='worker':
        worker(sys.argv[2])
    elif len(sys.argv)==3 and sys.argv[1]=='dispatcher':
        dispatch_queue(sys.argv[2])
    elif len(sys.argv) in (3,4) and sys.argv[1]=='controller':
        serve(sys.argv[2],sys.argv[3] if len(sys.argv)==4 else None)
    else:
        raise SystemExit('Internal entry point: worker|controller DIRECTORY [CODEX_EXE]')
