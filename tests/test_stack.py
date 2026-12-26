import hashlib
import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path

import httpx
import pytest

from localagentbridge.stack.actions import Actions, file_hash
from localagentbridge.stack.definitions import inventory, read_definition, export_bundle
from localagentbridge.stack.inference import Reservation
from localagentbridge.stack.memory import Memory
from localagentbridge.stack.routing import Router
from localagentbridge.stack.server import create_server
from localagentbridge.stack.state import State, digest


def test_memory_is_account_scoped_reviewed_correctable_and_forgotten(tmp_path):
    store = Memory(tmp_path)
    pending = store.add('a', 'Prefer short replies')
    assert not store.search('a')
    assert store.search('a', pending=True)[0]['id'] == pending['id']
    with pytest.raises(PermissionError):
        store.get('b', pending['id'])
    row = store.change('a', pending['id'], 1, 'accept')
    assert row['state'] == 'active'
    with pytest.raises(ValueError):
        store.change('a', row['id'], 1, 'correct', 'stale')
    row = store.change('a', row['id'], 2, 'correct', 'Prefer detailed replies')
    assert store.search('a', 'detailed')
    store.change('a', row['id'], 3, 'forget')
    assert not Memory(tmp_path).search('a')
    assert store.get('a', row['id'])['content'] == ''
    with pytest.raises(PermissionError):
        store.add('a', 'private', explicit=True, provenance={'temporary': True})


def test_memory_migration_idempotency_conflict_and_tombstones(tmp_path):
    store = Memory(tmp_path)
    records = [{'id': 'source-1', 'content': 'Green', 'created_at': 10, 'updated_at': 12}]
    assert store.import_records('a', 'openwebui', records)['imported'] == 1
    assert store.import_records('a', 'openwebui', records)['unchanged'] == 1
    assert store.import_records('a', 'openwebui', [{'id': 'source-1', 'content': 'Blue'}])['conflicts'] == 1
    row = store.search('a')[0]
    store.change('a', row['id'], row['revision'], 'forget')
    assert store.import_records('a', 'openwebui', records)['suppressed'] == 1
    dest = tmp_path/'backup.db'
    assert store.backup(dest)['bytes'] > 0
    with pytest.raises(ValueError): store.backup(dest)


def test_approval_is_exact_expiring_single_use_and_crash_safe(tmp_path):
    state = State(tmp_path)
    rid = str(uuid.uuid4())
    row = state.request('cloud_handoff', 'app', {'content': 'approved scope'}, rid)
    assert state.request('cloud_handoff', 'app', {'content': 'approved scope'}, rid)['id'] == rid
    with pytest.raises(ValueError): state.request('cloud_handoff', 'app', {'content': 'other'}, rid)
    with pytest.raises(PermissionError): state.approve(rid, 'wrong', 'owner')
    with pytest.raises(PermissionError): state.claim(rid, row['fingerprint'], 'cloud_handoff')
    state.approve(rid, row['fingerprint'], 'owner')
    state.claim(rid, row['fingerprint'], 'cloud_handoff')
    with pytest.raises(PermissionError): State(tmp_path).claim(rid, row['fingerprint'], 'cloud_handoff')
    with pytest.raises(PermissionError): state.get(rid, 'other-app')
    assert state.get(rid)['state'] == 'executing'


def test_telemetry_does_not_accept_personal_content(tmp_path):
    state = State(tmp_path)
    with pytest.raises(ValueError): state.event('x', 'y', prompt='secret')
    assert state.overview()['cloud_tokens_saved'] is None


def test_native_action_rechecks_exact_files_and_never_overwrites(tmp_path):
    source = tmp_path/'a.txt'; source.write_text('before')
    state = State(tmp_path/'state')
    catalog = {'copy': {'kind': 'copy', 'clients': ['app'], 'parameters': ['source', 'destination'], 'root': str(tmp_path)}}
    actions = Actions(state, catalog)
    row = actions.prepare('app', 'copy', {'source': 'a.txt', 'destination': 'b.txt'})
    state.approve(row['id'], row['fingerprint'], 'owner')
    source.write_text('changed')
    with pytest.raises(PermissionError): actions.execute(row['id'], row['fingerprint'])
    assert not (tmp_path/'b.txt').exists()
    row = actions.prepare('app', 'copy', {'source': 'a.txt', 'destination': 'b.txt'})
    state.approve(row['id'], row['fingerprint'], 'owner')
    assert actions.execute(row['id'], row['fingerprint'])['verified']
    with pytest.raises(PermissionError): actions.execute(row['id'], row['fingerprint'])
    with pytest.raises(PermissionError): actions.prepare('app', 'copy', {'source': '../outside', 'destination': 'c'})


def test_definition_inventory_support_files_and_drift(tmp_path):
    root = tmp_path/'source'; root.mkdir()
    (root/'SKILL.md').write_text('---\nname: example\ndescription: Example\n---\nUse helper.py')
    (root/'helper.py').write_text('print(1)')
    result = inventory([{'id': 'local', 'path': str(root), 'format': 'skill'}])
    row = result['definitions'][0]
    assert len(row['files']) == 2 and result['complete']
    assert read_definition(result, row['id'], 'opencode')['permissions_granted'] is False
    assert read_definition(result, row['id'], 'opencode', 'helper.py')['content'] == 'print(1)'
    with pytest.raises(PermissionError): read_definition(result, row['id'], 'opencode', '../outside')
    target = export_bundle(result, row['id'], 'opencode', tmp_path/'export')
    assert (tmp_path/target/'helper.py').is_file()
    (root/'helper.py').write_text('print(2)')
    with pytest.raises(ValueError): read_definition(result, row['id'], 'opencode')


def test_platform_skill_is_explicitly_supervisor_only(tmp_path):
    (tmp_path/'SKILL.md').write_text('Requires platform connector')
    result = inventory([{'id': 'platform', 'path': str(tmp_path), 'format': 'skill', 'platform_tools': True}])
    with pytest.raises(PermissionError): read_definition(result, result['definitions'][0]['id'], 'odysseus')


def test_decider_never_authorizes_and_shadow_handoff_requires_approval(tmp_path):
    health = {'status': 'ready', 'model': 'jevos-v5', 'model_files': {'test': 'fixed'}, 'fingerprint': 'fixed'}
    def handle(request):
        if request.url.path == '/health': return httpx.Response(200, json=health)
        return httpx.Response(200, json={'model': 'jevos-v5', 'answers': {'route': {
            'choice': 'project-search', 'confidence': .99, 'probabilities': {'project-search': .99, 'supervisor': .01}}}})
    config = {'candidates': [{'id': 'project-search', 'description': 'Read project docs', 'clients': ['a']}],
              'enabled': True, 'shadow': True, 'endpoint': 'http://127.0.0.1:8017',
              'health_digest': digest({k: health[k] for k in ('model', 'model_files', 'fingerprint')}), 'model': 'jevos-v5', 'api_key': 'fixture'}
    router = Router(config, State(tmp_path), httpx.MockTransport(handle))
    direct = router.recommend({'id': 'a'}, '/docs architecture')
    assert direct['route'] == 'project-search' and direct['source'] == 'deterministic'
    result = router.recommend({'id': 'a'}, 'Find documentation')
    assert result['recommendation'] == 'project-search' and result['route'] is None
    assert result['handoff'] == 'approval_required' and result['permissions_granted'] is False
    config['shadow'] = False
    assert router.recommend({'id': 'b'}, '/docs architecture')['route'] is None


def test_shared_reservations_block_other_clients_and_preserve_uncertainty(tmp_path):
    path = tmp_path/'companion.db'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE inference_reservation(singleton INTEGER PRIMARY KEY,job_id TEXT,attempt_id TEXT,backend TEXT,state TEXT)')
    a, b = Reservation([path]), Reservation([path])
    a.acquire()
    with pytest.raises(ValueError): b.acquire()
    a.release(False)
    with pytest.raises(ValueError): b.acquire()
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT state FROM inference_reservation').fetchone()[0] == 'cancellation_pending'


def server_config(tmp_path):
    manifest = tmp_path/'definitions.json'
    manifest.write_text(json.dumps({'definitions': [], 'count': 0, 'complete': True}))
    return {'port': 0, 'state': str(tmp_path/'state'), 'memory': str(tmp_path/'private'), 'definitions': str(manifest),
            'clients': [{'id': 'reader', 'token': 'a'*40, 'runtime': 'opencode', 'operations': ['status', 'cloud.request']}],
            'routing': {}, 'inference': {}}


def test_http_rejects_unauthenticated_approval_and_personal_memory(tmp_path):
    server, app = create_server(server_config(tmp_path))
    # Port zero is allowed for isolated tests; host checks use bound port below.
    port = server.server_port
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{port}', trust_env=False,
                          headers={'Host': '127.0.0.1:0'}) as api:
            assert api.get('/health').status_code == 200
            assert api.get('/v1/status').status_code == 403
            api.headers['Authorization'] = 'Bearer ' + 'a'*40
            assert api.get('/v1/status').json()['memory_owner'] == 'lab'
            for operation in ('approve', 'execute', 'memory.search'):
                assert api.post('/v1/actions', json={'operation': operation, 'args': {}}).status_code == 403
            api.headers['Origin'] = 'https://untrusted.invalid'
            assert api.get('/v1/status').status_code == 403
    finally:
        server.shutdown(); server.server_close(); thread.join(3)


def test_temporary_webui_controls_never_read_or_write_personal_memory(tmp_path, monkeypatch):
    import asyncio
    import importlib.util
    source = Path(__file__).resolve().parents[1]/'deployment/openwebui_pipe.py'
    spec = importlib.util.spec_from_file_location('lab_webui_pipe', source)
    pipe = importlib.util.module_from_spec(spec); spec.loader.exec_module(pipe)
    config = tmp_path/'client.json'; config.write_text(json.dumps({'owner_id':'owner'}))
    monkeypatch.setattr(pipe,'Path',lambda _:config)
    for command in ('/memories','/pending','/recall preference','/remember private','/forget x 1'):
        result = asyncio.run(pipe.Pipe().pipe({'messages':[{'role':'user','content':command}]},{'id':'owner'}))
        assert result == 'Personal memory is disabled for this conversation.'


def test_openai_translation_enforces_native_runtime_and_preserves_tool_results(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from localagentbridge.stack.inference import Inference, native_messages, openai_record
    monkeypatch.setattr('localagentbridge.stack.inference.psutil.virtual_memory', lambda: SimpleNamespace(available=32*1024**3))
    options = {'num_ctx':65536,'num_predict':1536,'num_gpu':28,'draft_num_predict':4,'temperature':0}
    model = Inference({'models':{'exact':{'options':options,'tools':True}}}, State(tmp_path))
    payload,_ = model.prepare({'models':['exact']}, {'model':'exact','messages':[{'role':'user','content':'test'}],
        'max_tokens':99999,'options':{'num_ctx':999999,'num_gpu':99},'stream':True}, '/v1/chat/completions')
    assert payload['options'] == options and payload['think'] is False
    model.settings['models']['exact']['minimum_available_bytes'] = 64*1024**3
    with pytest.raises(ValueError, match='model_headroom_requirement_not_met'):
        next(model.stream({'id':'fixture','models':['exact']}, {'model':'exact','messages':[{'role':'user','content':'test'}]}, '/api/chat'))
    assert State(tmp_path).overview()['events'][0]['metadata']['status'] == 'blocked'
    rows = native_messages([{'role':'assistant','tool_calls':[{'id':'a','function':{'name':'read','arguments':'{"path":"a"}'}}]},
                            {'role':'tool','tool_call_id':'a','content':'text'}])
    assert rows[0]['tool_calls'][0]['function']['arguments'] == {'path':'a'}
    assert rows[1]['tool_name'] == 'read'
    with pytest.raises(ValueError): native_messages([{'role':'tool','tool_call_id':'unknown','content':'text'}])
    record = openai_record({'message':{'content':'done'},'done':True,'prompt_eval_count':12,'eval_count':3},'test','exact',True)
    assert record['usage']['total_tokens'] == 15


def test_telemetry_read_never_exposes_disclosure_or_memory(tmp_path):
    from localagentbridge.stack.status import read_status
    state = State(tmp_path)
    state.request('cloud_handoff','a',{'content':'private secret'})
    result = read_status(state.path)
    assert 'private secret' not in json.dumps(result)
    assert result['cloud_tokens_saved'] is None
    missing = tmp_path/'absent.sqlite3'
    assert read_status(missing)['status'] == 'unavailable' and not missing.exists()


def test_operator_recovery_requires_exact_uncertain_reservation_and_confirmed_unload(tmp_path):
    from localagentbridge.stack.inference import reconcile
    path = tmp_path/'companion.db'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE inference_reservation(singleton INTEGER PRIMARY KEY,job_id TEXT,attempt_id TEXT,backend TEXT,state TEXT)')
    reservation = Reservation([path]); reservation.acquire(); reservation.release(False)
    settings = {'models':{'exact':{'digest':'pin'}},'reservation_stores':[str(path)]}
    def handle(request):
        if request.url.path == '/api/tags': return httpx.Response(200,json={'models':[{'name':'exact','digest':'pin'}]})
        if request.url.path == '/api/ps': return httpx.Response(200,json={'models':[]})
        assert json.loads(request.content) == {'model':'exact','keep_alive':0,'stream':False}
        return httpx.Response(200,json={'done':True})
    with pytest.raises(PermissionError): reconcile(settings,State(tmp_path/'state'),'restricted-job','exact','pin')
    result = reconcile(settings,State(tmp_path/'state'),reservation.id,'exact','pin',httpx.MockTransport(handle))
    assert result['released'] == reservation.id
    with sqlite3.connect(path) as db: assert db.execute('SELECT COUNT(*) FROM inference_reservation').fetchone()[0] == 0


def test_definition_catalog_pages_and_compatibility_are_client_scoped(tmp_path):
    from localagentbridge.stack.server import Application
    cfg = server_config(tmp_path)
    rows = [{'id':str(i),'original_id':'example','version':'1','sha256':'fixed',
             'compatibility':{'opencode':{'status':'instructions-only'},'codex':{'status':'supported'}}} for i in range(25)]
    Path(cfg['definitions']).write_text(json.dumps({'count':25,'complete':True,'definitions':rows}))
    app = Application(cfg)
    client = {'runtime':'opencode','operations':['definitions']}
    page = app.dispatch(client,'definitions',{})
    assert page['total'] == 25 and len(page['definitions']) == 12 and page['next_offset'] == 12
    assert page['definitions'][0]['compatibility'] == {'status':'instructions-only'}
    assert len(app.dispatch(client,'definitions',{'offset':24})['definitions']) == 1


def test_real_core_process_start_duplicate_stop(tmp_path):
    import shutil
    import subprocess
    import sys
    repo = Path(__file__).resolve().parents[1]
    for name in ('state','private','runtime'): (tmp_path/name).mkdir()
    shutil.copytree(repo/'localagentbridge',tmp_path/'runtime/localagentbridge',ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copyfile(repo/'scripts/stack_runtime.py',tmp_path/'stack_runtime.py')
    files = {p.relative_to(tmp_path/'runtime').as_posix():file_hash(p) for p in (tmp_path/'runtime').rglob('*') if p.is_file()}
    (tmp_path/'runtime-manifest.json').write_text(json.dumps({'files':files}))
    (tmp_path/'private/runtime.json').write_text(json.dumps({'children':[{'id':'fixture','argv':['-c','import time; time.sleep(60)']}]}))
    (tmp_path/'private/stack.json').write_text(json.dumps({'inference':{'reservation_stores':[]}}))
    command = [sys.executable,str(tmp_path/'stack_runtime.py'),'--deployment',str(tmp_path)]
    try:
        subprocess.run([*command,'start'],check=True,capture_output=True,timeout=25)
        first = json.loads((tmp_path/'state/core.json').read_text())['pid']
        subprocess.run([*command,'start'],check=True,capture_output=True,timeout=25)
        assert json.loads((tmp_path/'state/core.json').read_text())['pid'] == first
    finally:
        subprocess.run([*command,'stop'],check=True,capture_output=True,timeout=35)
    assert not (tmp_path/'state/core.json').exists()


def test_coding_relay_allows_only_fixed_gateway_paths(monkeypatch):
    import importlib.util
    import urllib.error
    import urllib.request
    from contextlib import contextmanager
    source = Path(__file__).resolve().parents[1]/'deployment/relay.py'
    spec = importlib.util.spec_from_file_location('lab_coding_relay', source)
    relay = importlib.util.module_from_spec(spec); spec.loader.exec_module(relay)
    forwarded = []

    class Client:
        def __init__(self, **kwargs):
            assert kwargs['trust_env'] is False and kwargs['follow_redirects'] is False
        def __enter__(self): return self
        def __exit__(self, *_): pass
        @contextmanager
        def stream(self, method, url, **kwargs):
            forwarded.append((method, url, kwargs))
            yield httpx.Response(200, json={'fixture':True})

    monkeypatch.setattr(relay.httpx, 'Client', Client)
    server = relay.ThreadingHTTPServer(('127.0.0.1', 0), relay.Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    base = f'http://127.0.0.1:{server.server_port}'
    try:
        for path, headers in [('/api/generate',{}), ('/v1/actions?url=evil',{}),
                              ('/health',{'Origin':'https://evil.invalid'}),
                              ('/health',{'Transfer-Encoding':'chunked'})]:
            with pytest.raises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(urllib.request.Request(base+path,headers=headers),timeout=3)
            assert error.value.code == 403
        assert not forwarded
        request = urllib.request.Request(base+'/v1/actions', data=b'{}', headers={'Authorization':'Bearer fixture'})
        with urllib.request.urlopen(request, timeout=3) as response:
            assert json.load(response) == {'fixture':True}
        assert forwarded == [('POST','http://host.docker.internal:4373/v1/actions',
                               {'content':b'{}','headers':{'Authorization':'Bearer fixture','Content-Type':'application/json'}})]
    finally:
        server.shutdown(); server.server_close(); thread.join(3)
