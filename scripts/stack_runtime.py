"""Start a reviewed frozen local stack; never edit or upgrade a running worker."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid
import psutil


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write(path, value):
    pending = path.with_suffix('.pending')
    pending.write_text(json.dumps(value), encoding='utf-8')
    pending.replace(path)


def owned(record):
    try:
        process = psutil.Process(record['pid'])
        return process if process.create_time() == record['created'] else None
    except (psutil.Error, KeyError):
        return None


def verify(root):
    manifest = read(root/'runtime-manifest.json')
    runtime = root/manifest.get('directory', 'runtime')
    if not runtime.resolve().is_relative_to(root.resolve()):
        raise ValueError('Runtime must stay inside the deployment directory')
    for name, expected in manifest['files'].items():
        path = (runtime/name).resolve()
        if not path.is_relative_to(runtime.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('Frozen runtime identity changed: '+name)
    return manifest


def run(root):
    manifest = verify(root)
    runtime = root/manifest.get('directory', 'runtime')
    sys.path.insert(0, str(runtime))
    from localagentbridge.process_control import Lock
    cfg = read(root/'private/runtime.json')
    children = []
    with Lock(root/'state/core.lock'):
        nonce = uuid.uuid4().hex
        record = {'pid': os.getpid(), 'created': psutil.Process().create_time(), 'nonce': nonce}
        write(root/'state/core.json', record)
        env = {**os.environ, 'PYTHONPATH': str(runtime), 'PYTHONNOUSERSITE': '1',
               'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUTF8': '1'}
        try:
            for child in cfg['children']:
                with (root/'state'/(child['id']+'.log')).open('ab') as log:
                    process = subprocess.Popen([sys.executable, *child['argv']], cwd=runtime, env=env,
                        stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                children.append((child['id'], process))
            while True:
                marker = root/'state/stop-core.json'
                if marker.exists() and read(marker).get('nonce') == nonce:
                    break
                status = {**record, 'children': [{'id': name, 'pid': p.pid, 'exit_code': p.poll()} for name,p in children]}
                write(root/'state/core.json', status)
                time.sleep(1)
        finally:
            # Only Popen handles created by this supervisor are ever stopped.
            for _, process in reversed(children):
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)
            (root/'state/core.json').unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deployment', required=True, type=Path)
    parser.add_argument('action', choices=['start', 'run', 'stop', 'status', 'widget'])
    args = parser.parse_args()
    root = args.deployment.resolve()
    marker = root/'state/core.json'
    record = read(marker) if marker.exists() else {}
    process = owned(record)
    if args.action == 'run':
        return run(root)
    if args.action == 'status':
        print(json.dumps({'running': bool(process), **(record if process else {})})); return
    if args.action == 'stop':
        if process:
            # A stopped adapter cannot prove cancellation; refuse while any shared reservation exists.
            import sqlite3
            from contextlib import closing
            cfg = read(root/'private/stack.json')
            for store in cfg['inference']['reservation_stores']:
                with closing(sqlite3.connect(Path(store).as_uri()+'?mode=ro', uri=True)) as db:
                    if db.execute('SELECT 1 FROM inference_reservation').fetchone():
                        raise ValueError('Inference reservation exists; reconcile the task before stopping')
            write(root/'state/stop-core.json', {'nonce': record['nonce']})
            process.wait(timeout=30)
        return
    manifest = verify(root)
    runtime = root/manifest.get('directory', 'runtime')
    if args.action == 'widget':
        argv = [sys.executable, '-m', 'localagentbridge', '--config', str(root/'private/monitor.toml'), 'companion', 'dock']
    elif process:
        print('Core already running'); return
    else:
        argv = [sys.executable, str(Path(__file__).resolve()), '--deployment', str(root), 'run']
    with (root/'state/core-start.log').open('ab') as log:
        subprocess.Popen(argv, cwd=runtime, env={**os.environ, 'PYTHONPATH': str(runtime)},
            stdin=subprocess.DEVNULL, stdout=log, stderr=log,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if args.action == 'start':
        deadline = time.monotonic()+15
        while time.monotonic() < deadline:
            if marker.exists() and owned(read(marker)):
                print('Frozen local core started'); return
            time.sleep(.2)
        raise RuntimeError('Core startup failed; inspect private core-start.log')


if __name__ == '__main__':
    main()
