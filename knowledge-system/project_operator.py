"""Owner operations, separate from tools exposed to models. Never runs inference."""
import argparse
import json
from pathlib import Path
import secrets
import time
import urllib.request

from catalog import atomic_json
from project_tasks import Projects

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / '.local' / 'project-service.json'


def setup():
    if CONFIG.exists():
        return {'status': 'existing configuration preserved'}
    state = ROOT / '.local' / 'project-tasks'
    state.mkdir(parents=True, exist_ok=True)
    cfg = {'schema': 1, 'registry': str(ROOT / '.local' / 'registry.json'), 'state': str(state),
           'knowledge_state': str(ROOT / '.local' / 'state'), 'skills_registry': str(ROOT / 'skills/registry.json'), 'port': 4372,
           'outcomes_registry': str(ROOT / '.local' / 'outcomes-registry.json'),
           'stop_nonce': secrets.token_hex(32), 'clients': []}
    for origin in ['codex', 'openhands', 'openwebui']:
        token = secrets.token_hex(32)
        cfg['clients'].append({'origin': origin, 'token': token})
        atomic_json(state / (origin + '-client.json'), {'endpoint': 'http://127.0.0.1:4372', 'token': token})
    atomic_json(CONFIG, cfg)
    return {'status': 'created', 'inference': 'disabled', 'host': '127.0.0.1:4372'}


def status():
    cfg = json.loads(CONFIG.read_text(encoding='utf-8'))
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open('http://127.0.0.1:4372/health', timeout=3) as response:
            service = json.load(response)
    except OSError:
        service = {'status': 'stopped_or_unavailable'}
    engine = Projects(cfg['registry'], cfg['state'])
    with engine.store.db() as db:
        counts = dict(db.execute('SELECT status, count(*) FROM project_tasks GROUP BY status'))
        reviews = dict(db.execute('SELECT status, count(*) FROM project_reviews GROUP BY status'))
    return {'service': service, 'tasks': counts, 'reviews': reviews, 'lessons': engine.lessons(),
            'utc_epoch': time.time(), 'integration': 'owner console only; qualified reviews required'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['setup', 'status', 'stop', 'serve', 'integrate'])
    parser.add_argument('--task')
    parser.add_argument('--candidate')
    args = parser.parse_args()
    if args.action == 'setup':
        result = setup()
    elif args.action == 'status':
        result = status()
    else:
        cfg = json.loads(CONFIG.read_text(encoding='utf-8'))
        if args.action == 'stop':
            atomic_json(Path(cfg['state']) / 'stop.json', {'nonce': cfg['stop_nonce'], 'requested': time.time()})
            result = {'status': 'stop requested; in-flight bounded file operations finish'}
        elif args.action == 'serve':
            from project_task_server import serve
            serve(CONFIG)
            return
        else:
            result = Projects(cfg['registry'], cfg['state']).integrate_interactive(args.task, args.candidate)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
