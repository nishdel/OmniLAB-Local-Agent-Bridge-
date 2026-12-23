import json
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from project_task_client import Client


def test_real_process_auth_restart_and_no_approval(tmp_path):
    registry = tmp_path / 'registry.json'
    registry.write_text('{"sources": []}')
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    config = tmp_path / 'config.json'
    state = tmp_path / 'state'
    config.write_text(json.dumps({'registry': str(registry), 'state': str(state), 'port': port,
        'stop_nonce': 'fixture-stop', 'clients': [{'origin': 'codex', 'token': 'x' * 48}]}))
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    url = f'http://127.0.0.1:{port}'
    def request(path, body=None, headers=None):
        req = urllib.request.Request(url + path, json.dumps(body).encode() if body else None, headers or {})
        with opener.open(req, timeout=3) as response:
            return json.load(response)
    for _ in range(2):
        with (tmp_path / 'process.log').open('a') as log:
            proc = subprocess.Popen([sys.executable, str(Path(__file__).with_name('project_task_server.py')), '--config', str(config)], stdout=log, stderr=log)
            try:
                for __ in range(100):
                    try:
                        if request('/health')['status'] == 'ready':
                            break
                    except OSError:
                        time.sleep(.05)
                else:
                    pytest.fail('Service did not become ready')
                body = {'session': 'fixture', 'action': 'projects', 'args': {}}
                with pytest.raises(urllib.error.HTTPError) as e:
                    request('/v1/actions', body)
                assert e.value.code == 401
                auth = {'Authorization': 'Bearer ' + 'x' * 48}
                assert request('/v1/actions', body, auth) == []
                with pytest.raises(urllib.error.HTTPError) as e:
                    request('/v1/actions', body, {**auth, 'Origin': 'http://evil.invalid'})
                assert e.value.code == 403
                with pytest.raises(urllib.error.HTTPError) as e:
                    request('/v1/actions', {**body, 'action': 'integrate_interactive'}, auth)
                assert e.value.code == 403
                duplicate = subprocess.run([sys.executable, str(Path(__file__).with_name('project_task_server.py')), '--config', str(config)], capture_output=True, timeout=10)
                assert duplicate.returncode != 0
                assert request('/health')['inference_enabled'] is False
                (state / 'stop.json').write_text('{"nonce":"fixture-stop"}')
                assert proc.wait(timeout=10) == 0
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=10)


def test_client_refuses_external_or_embedded_credentials(tmp_path):
    for url in ['https://example.com:4372', 'http://localhost:4372@evil.invalid:4372', 'http://127.0.0.1:4372/other']:
        path = tmp_path / 'client.json'
        path.write_text(json.dumps({'endpoint': url, 'token': 'fixture'}))
        with pytest.raises(ValueError):
            Client(path, 'fixture')
