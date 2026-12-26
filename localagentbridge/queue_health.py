"""Read-only scheduling diagnostics and conservative Ollama reservation recovery."""
import subprocess
import uuid
import httpx
import psutil

from .process_control import Lock, alive
from .task_store import TaskStore, eligible


def idle_proof(job):
    """Only for a terminal, owned native Ollama contract. No time-based unlock."""
    request=job['request']
    cfg=request['policy']['providers']['ollama']
    if (job['state'] not in ('failed','cancelled','interrupted','succeeded')
            or request.get('execution')!='contract' or request['contract']['backend']!='ollama'
            or cfg.get('endpoint')!='http://127.0.0.1:11434' or not cfg.get('native_context')
            or not cfg.get('runtime_binding')):
        return False
    owner=str(uuid.UUID(job['attempt_id']))
    rows=subprocess.check_output(['docker','ps','-a','--format','{{.Names}} {{.State}}'],
        stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,text=True,timeout=8)
    for line in rows.splitlines():
        name,state=line.split()
        if name.startswith('lab-'+owner) and state not in ('exited','dead'):
            return False
    response=httpx.get(cfg['endpoint']+'/api/ps',trust_env=False,timeout=5)
    response.raise_for_status()
    if response.json()['models']!=[]:
        return False
    for process in psutil.process_iter():
        try:
            if process.name().lower()=='llama-server.exe':
                return False
        except psutil.NoSuchProcess:
            continue
    return True


def reconcile_locked(store):
    row=store.snapshot()['inference_reservation']
    if not row or row['job_id'].startswith('application-') or row['backend']!='ollama' or row['state']!='cancellation_pending':
        return False
    try:
        job=store.job(row['job_id'])
        if job['attempt_id']!=row['attempt_id'] or not idle_proof(job):
            return False
        if store.snapshot()['inference_reservation']!=row:
            return False
        TaskStore(store).reconcile_resource(job['id'],
            'Worker lock held, terminal attempt '+job['attempt_id']+
            ', no active owned sandbox, verified empty local Ollama /api/ps and absent llama-server process. No replay.',
            attempt_id=row['attempt_id'])
        return True
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError, psutil.Error, httpx.HTTPError):
        return False


def controlled(store):
    pulse = store.setting('controller_heartbeat')
    if pulse is None or not 0 <= store.clock()-pulse <= 15:
        return False
    if not alive(store.setting('controller_process')):
        return False
    try:
        with Lock(store.directory/'controller.lock'):
            return False
    except RuntimeError:
        return True


def status(store, jid=None):
    try:
        with Lock(store.directory/'worker.lock'):
            busy=False
    except RuntimeError:
        busy=True
    with store.db() as db:
        row=db.execute('SELECT * FROM inference_reservation WHERE singleton=1').fetchone()
        pending=db.execute("SELECT j.* FROM jobs j JOIN runs r ON j.run_id=r.id WHERE j.state='queued' AND r.cancel_requested=0 ORDER BY j.created,j.id").fetchall()
        running=db.execute("SELECT id FROM jobs WHERE state='running'").fetchone()
        target=next((x for x in pending if x['id']==jid),None)
        blocked=target is not None and not eligible(db,target)
    paused=bool(store.setting('paused'))
    application=bool(row and row['job_id'].startswith('application-'))
    uncertain=bool(row and row['state']=='cancellation_pending')
    pulse=store.setting('worker_pulse') or {}
    now=store.clock()  # Sample after the concurrent pulse read.
    live=busy and alive(pulse.get('process')) and 0 <= now-pulse.get('time',0) < 30
    controller=controlled(store)
    try:
        with Lock(store.directory/'dispatcher.lock'):
            dispatch=False
    except RuntimeError:
        dispatch=True
    recovery=store.setting('queue_recovery') or {}
    exhausted=recovery.get('state') in ('restart limit','idle unverified; operator review required')
    orphaned=bool(pending and not (busy or dispatch or controller))
    reason=None
    if paused:reason='Queue paused'
    elif application:
        reason=('Application gateway termination unconfirmed. Gateway operator review required'
                if uncertain else 'Local application owns inference. Waiting for the gateway to release it')
    elif uncertain:reason='Provider termination unconfirmed. Waiting for verified idle state'
    elif row and not running:reason='Reservation retained after interruption. Recovery required'
    elif running and not busy:reason='Interrupted worker. Recovery required'
    elif target is not None:
        if running:reason='Another task owns the serial worker'
        elif blocked:reason='Unaccepted dependency or resource reservation'
        elif busy:reason='Waiting for worker to claim the next eligible job'
        else:reason='Waiting for worker startup or recovery'
    if exhausted and not (busy or dispatch):
        reason='Automatic recovery stopped: '+recovery['state']+'. Check worker logs and request recovery'
        orphaned=True
    if orphaned and not reason:
        reason='Queued without a dispatcher. Request recovery'
    if busy and not live and not uncertain and not paused:
        reason='Exclusive worker lock held, waiting for verified owner'
    healthy=not (application or orphaned or (busy and not live) or paused or uncertain or (row and not running) or (running and not busy))
    return dict(queued=len(pending),position=pending.index(target)+1 if target else None,
        waiting_seconds=max(0,now-target['created']) if target else None,
        worker='running' if live else 'lock held' if busy else 'idle',
        controller_live=controller, dispatcher_active=dispatch, dispatcher_ready=bool(healthy),blocking_reason=reason,
        reservation_owner='application' if application else 'job' if row else None,
        reservation=row['state'] if row else None, model_resource_free=not bool(row or running or busy),
        last_heartbeat=pulse.get('time'),last_dispatch_attempt=store.setting('dispatch_attempt'),
        next_eligible_time=now if target and healthy and not blocked and not running else None,
        recovery=store.setting('queue_recovery'))
