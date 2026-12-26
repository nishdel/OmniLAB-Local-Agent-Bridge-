"""Windows login bootstrap: fixed local services, no downloads or loaded chat models."""
import argparse
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
import os


def ready(port):
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=1):
            return True
    except OSError:
        return False


def main(root):
    cfg = json.loads((root/'private/bootstrap.json').read_text())
    for service in cfg['native']:
        if service.get('port') and ready(service['port']):
            continue
        if service.get('check'):
            result = subprocess.run(service['check'], capture_output=True, timeout=15,
                                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if result.returncode == 0:
                continue
        executable = Path(service['executable'])
        if hashlib.sha256(executable.read_bytes()).hexdigest() != service['sha256']:
            raise ValueError('Native service executable changed; review before startup')
        startup = subprocess.STARTUPINFO() if os.name == 'nt' else None
        if startup:
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = 0
        with (root/'state'/(service['id']+'-startup.log')).open('ab') as log:
            subprocess.Popen([str(executable),*service['argv']], env={**os.environ,**service.get('environment',{})},
                stdin=subprocess.DEVNULL,stdout=log,stderr=log,startupinfo=startup,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    subprocess.run([sys.executable,str(root/'stack_runtime.py'),'--deployment',str(root),'start'],check=True,
                   creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    deadline = time.monotonic()+180
    while time.monotonic() < deadline:
        result = subprocess.run([cfg['docker'],'info','--format','{{.ServerVersion}}'],capture_output=True,
                                timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode == 0:
            subprocess.run([cfg['docker'],'compose','--env-file',str(root/'private/compose.env'),'-f',cfg['compose'],
                'up','-d','--pull','never','--no-build','open-webui','decision'],check=True,timeout=90,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            return
        time.sleep(3)
    raise RuntimeError('Docker did not become ready; native core remains available')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deployment',required=True,type=Path)
    main(parser.parse_args().deployment.resolve())
