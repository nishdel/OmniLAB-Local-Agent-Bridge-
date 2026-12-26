import json
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from localagentbridge.companion_store import CompanionStore
from localagentbridge.config import Config
from localagentbridge.monitor import MonitorView
from localagentbridge.otel import make_receiver
from localagentbridge.telemetry import Store
from localagentbridge.usage_report import bind_usage


def fixture(tmp_path):
    project = tmp_path/'project'; project.mkdir()
    config = Config(data_dir=tmp_path/'state', source_root=project,
                    approved_projects=[str(project)], codex_home=tmp_path/'codex')
    c = CompanionStore(config.data_dir/'companion')
    run = c.create_run(str(project), 'a'*40)
    with c.db() as db:
        for ident, state in [('first','succeeded'),('second','failed'),('third','cancelled')]:
            db.execute('INSERT INTO jobs(id,run_id,task_key,request,state,created,started,ended) VALUES(?,?,?,?,?,?,?,?)',
                       (ident,run,ident,json.dumps({'model':'local-model'}),state,100,101,105))
    s = Store(c.directory/'usage')
    s.usage(id='local-one',source='local',session_id=run,logical_id='first',model='local-model',started=102,
            input_tokens=30,output_tokens=0,total_tokens=30)
    s.usage(id='local-failed',source='local',session_id=run,logical_id='second',model='local-model',started=103,status='error')
    bind_usage(c,kind='cloud',session_id='cloud-session',run_id=run,task_id='first',category='evaluation',evidence='whole session')
    for source in ('rollout','otel'):
        s.usage(id=source,source=source,session_id='cloud-session',model='cloud-model',started=103,
                input_tokens=80,cached_input_tokens=60,output_tokens=20,reasoning_output_tokens=10,total_tokens=100)
    s.usage(id='unrelated',source='rollout',session_id='private',model='private-model',started=104,total_tokens=9000)
    return config, c, s


def test_history_scope_unknowns_and_stream_reconciliation(tmp_path):
    config,c,s = fixture(tmp_path)
    result = MonitorView(config).snapshot(limit=2)
    assert result['total_tasks'] == 3 and result['next_offset'] == 2
    assert [j['id'] for j in result['tasks']] == ['third','second']
    assert result['usage']['cloud']['tokens']['total_tokens']['known_total'] == 100
    assert result['usage']['cloud']['tokens']['cached_input_tokens']['known_total'] == 60
    assert result['usage']['local']['tokens']['total_tokens']['known_total'] == 30
    assert result['usage']['local']['tokens']['total_tokens']['total'] is None
    assert result['coverage']['excluded_unattributed_or_unapproved'] == 1
    assert 'private-model' not in json.dumps(result)
    task = MonitorView(config).snapshot(task_id='first')['tasks'][0]
    assert task['usage']['local']['tokens']['output_tokens']['total'] == 0
    assert task['usage']['cloud']['tokens']['total_tokens']['known_total'] == 100
    assert task['human_interventions'] is None
    assert result['execution_paths'][0]['usage']['cloud']['tokens']['total_tokens']['total']==100
    assert result['execution_paths'][0]['tasks']==3
    assert result['savings']['cloud_tokens_avoided'] is None


def test_filters_empty_store_and_no_database_creation(tmp_path):
    config,c,s = fixture(tmp_path)
    assert MonitorView(config).snapshot(state='failed')['total_tasks'] == 1
    assert MonitorView(config).snapshot(offset=2,limit=2)['tasks'][0]['id'] == 'first'
    assert MonitorView(config).snapshot(project='unapproved')['usage']['cloud']['records'] == 0
    assert MonitorView(config).snapshot(since=200)['tasks'] == []
    empty = Config(data_dir=tmp_path/'absent', approved_projects=[str(tmp_path)])
    assert MonitorView(empty).snapshot()['tasks'] == []
    assert not empty.data_dir.exists()


def test_named_accounting_run_keeps_original_executor_attribution(tmp_path):
    config,c,s = fixture(tmp_path)
    with c.db() as db:
        run = db.execute('SELECT run_id FROM jobs WHERE id=?', ('first',)).fetchone()[0]
    bind_usage(c,kind='local',session_id=run,run_id='named-comparison',task_id='baseline',
               category='implementation',evidence='complete executor session')
    result = MonitorView(config).snapshot(task_id='first')
    assert result['usage']['local']['tokens']['total_tokens']['known_total'] == 30
    assert result['tasks'][0]['usage']['local']['tokens']['total_tokens']['total'] == 30


def test_additional_history_is_read_only_scoped_and_deduplicated(tmp_path):
    config,c,s = fixture(tmp_path)
    other=CompanionStore(tmp_path/'other'/'companion')
    run=other.create_run(str(config.source_root),'b'*40)
    with other.db() as db:
        db.execute('INSERT INTO jobs(id,run_id,task_key,request,state,created,started) VALUES(?,?,?,?,?,?,?)',
                   ('extra-job',run,'extra','{}','running',100,101))
    local=Store(other.directory/'usage')
    local.usage(id='extra-request',source='local',session_id=run,logical_id='extra-job',model='m',started=102,total_tokens=5)
    config.monitor_data_dirs=[str(other.directory.parent)]*2
    result=MonitorView(config).snapshot()
    assert result['total_tasks']==4
    assert result['controller']['jobs_active']==1
    assert result['usage']['local']['tokens']['total_tokens']['known_total']==35
    assert not (other.directory.parent/'usage.sqlite3').exists()


def test_unreadable_database_is_reported_not_zero(tmp_path):
    config,c,s = fixture(tmp_path)
    path=config.data_dir/'usage.sqlite3';path.write_bytes(b'broken')
    result=MonitorView(config).snapshot()
    assert result['coverage']['errors']
    assert not result['coverage']['complete_task_accounting']


def test_retry_local_receipts_remain_with_their_exact_attempt(tmp_path):
    config,c,s=fixture(tmp_path)
    with c.db() as db:
        run=db.execute('SELECT run_id FROM jobs WHERE id=?',('first',)).fetchone()[0]
    s.usage(id='retry-receipt',source='local',session_id=run,logical_id='second',model='local-model',started=103,total_tokens=10)
    for job in ('first','second'):
        bind_usage(c,kind='local',session_id=run,logical_id=job,run_id=run,task_id='first',
                   category='operating',evidence='Whole task including both distinct attempts')
    tasks={t['id']:t for t in MonitorView(config).snapshot()['tasks']}
    assert tasks['first']['usage']['local']['tokens']['total_tokens']['known_total']==30
    assert tasks['second']['usage']['local']['tokens']['total_tokens']['known_total']==10


def test_session_binding_survives_stream_selection_across_stores(tmp_path):
    config,c,s = fixture(tmp_path)
    collector=Store(config.data_dir)
    collector.usage(id='more-complete',source='rollout',session_id='cloud-session',model='cloud-model',
                    repository=str(config.source_root),started=103,total_tokens=101)
    result=MonitorView(config).snapshot(task_id='first')
    assert result['usage']['cloud']['tokens']['total_tokens']['total']==201
    assert result['tasks'][0]['usage']['cloud']['tokens']['total_tokens']['total']==201
    # Conflicting metadata must never silently assign one session to two tasks.
    with collector.connect() as db, s.connect() as source:
        b=dict(source.execute('SELECT * FROM usage_bindings').fetchone())
        b['task_id']='second'
        db.execute('INSERT INTO usage_bindings VALUES(?,?,?,?,?,?,?,?)',tuple(b.values()))
    result=MonitorView(config).snapshot(task_id='first')
    assert result['coverage']['errors']
    assert result['tasks'][0]['usage']['cloud']['records']==0


def test_project_rollouts_retain_only_approved_metadata(tmp_path):
    from localagentbridge.codex_usage import RolloutReader
    config,c,s = fixture(tmp_path)
    reader=RolloutReader(config,s);state={}
    def event(kind,payload):return {'type':kind,'timestamp':'2026-10-29T00:00:00Z','payload':payload}
    token=event('event_msg',{'type':'token_count','info':{'total_token_usage':{'total_tokens':50},'last_token_usage':{'total_tokens':50}}})
    reader.ingest(event('session_meta',{'id':'other','cwd':str(tmp_path/'employer')}),state,'meta')
    reader.ingest(token,state,'excluded')
    reader.ingest(event('session_meta',{'id':'approved','cwd':str(config.source_root)}),state,'meta2')
    reader.ingest(token,state,'included')
    with s.connect() as db:
        assert db.execute('SELECT COUNT(*) FROM usage WHERE id=?',('excluded',)).fetchone()[0] == 0
        assert db.execute('SELECT repository FROM usage WHERE id=?',('included',)).fetchone()[0] == str(config.source_root)


def test_browser_routes_security_and_bounds(tmp_path):
    config,c,s=fixture(tmp_path)
    server=make_receiver(s,0,view=MonitorView(config));thread=threading.Thread(target=server.serve_forever);thread.start()
    url=f'http://127.0.0.1:{server.server_address[1]}'
    try:
        with urlopen(url) as response:
            assert b'Activity, with evidence.' in response.read()
            assert "frame-ancestors 'none'" in response.headers['Content-Security-Policy']
        for path,status,headers in [('/api/overview?limit=0',400,{}),('/api/tasks/missing',404,{}),
            ('/api/overview?since=nan',400,{}),('/api/overview?path=secret',400,{}),
            ('/api/overview',403,{'Origin':'https://outside.invalid'}),
            ('/api/overview',403,{'Host':'outside.invalid'}),
            ('/api/overview',403,{'Sec-Fetch-Site':'cross-site'}),('/../../config.toml',404,{})]:
            with pytest.raises(HTTPError) as error:urlopen(Request(url+path,headers=headers))
            assert error.value.code == status
        assert json.load(urlopen(url+'/api/tasks?state=failed'))['total_tasks'] == 1
    finally:
        server.shutdown();server.server_close();thread.join()


def test_capacity_preserves_existing_history(tmp_path):
    store=Store(tmp_path,max_bytes=1048576)
    store.usage(id='keep',source='local',session_id='s',model='m',started=1,total_tokens=1)
    with pytest.raises(RuntimeError):store.ensure_capacity(reserve_bytes=1048576)
    assert store.totals()[0]['total_tokens'] == 1


def test_real_monitor_process_duplicate_stop_restart(tmp_path):
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    config=tmp_path/'config.toml'
    config.write_text(f'data_dir="state"\nsource_root="."\ncodex_home="empty-codex"\notel_port={port}\npoll_seconds=0.5\n')
    command=[sys.executable,'-B','-m','localagentbridge','--config',str(config)]
    root=Path(__file__).resolve().parents[1]
    url=f'http://127.0.0.1:{port}/healthz'
    for iteration in range(2):
        process=subprocess.Popen(command+['dashboard','--web'],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            deadline=time.monotonic()+12
            while time.monotonic()<deadline:
                try:
                    health=json.load(urlopen(url,timeout=.5));break
                except OSError:time.sleep(.1)
            else:
                process.terminate();process.wait(timeout=10)
                raise AssertionError('Monitor did not listen: '+process.stderr.read().decode())
            assert health['status']=='running'
            duplicate=subprocess.run(command+['dashboard','--web'],cwd=root,capture_output=True,timeout=10)
            assert duplicate.returncode==0 and b'"started": false' in duplicate.stdout
            stopped=subprocess.run(command+['monitor','stop'],cwd=root,capture_output=True,timeout=10)
            assert stopped.returncode==0
            process.wait(timeout=12)
            assert process.returncode==0,process.stderr.read().decode()
        finally:
            if process.poll() is None:process.terminate();process.wait(timeout=10)


def test_explicit_remote_monitor_origin_is_read_only(tmp_path):
    config,c,store=fixture(tmp_path)
    config.monitor_origins=['https://monitor.example.test:8443']
    server=make_receiver(store,0,view=MonitorView(config))
    thread=threading.Thread(target=server.serve_forever);thread.start()
    url=f'http://127.0.0.1:{server.server_address[1]}'
    try:
        headers={'Host':'monitor.example.test:8443','Origin':'https://monitor.example.test:8443'}
        assert json.load(urlopen(Request(url+'/api/stack',headers=headers)))['status']=='not_configured'
        with pytest.raises(HTTPError) as error:
            urlopen(Request(url+'/v1/logs',data=b'{}',headers=headers))
        assert error.value.code==403
        headers['Origin']='https://foreign.example.test'
        with pytest.raises(HTTPError) as error: urlopen(Request(url+'/',headers=headers))
        assert error.value.code==403
    finally:
        server.shutdown();server.server_close();thread.join()
