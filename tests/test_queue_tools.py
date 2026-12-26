from pathlib import Path
import asyncio,json,uuid
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import pytest
import httpx
from localagentbridge import tool_guard as g,queue_health as q,ollama_accounting as oa
from localagentbridge.task_store import TaskStore
from localagentbridge.companion_store import CompanionStore
from localagentbridge.inference import ChatProvider
from localagentbridge.task_contract import TaskLimits
from test_selective_contracts import contract,request
from localagentbridge.companion import worker

fields=dict(command={'type':'string'},path={'type':'string'},new_str={'type':'string'},insert_line={'type':'integer'},file_text={'type':'string'})
tools=[dict(type='function',function=dict(name='file_editor',parameters=dict(type='object',properties=fields,required=['path','command'])))]
schema=g.schemas(tools)
c=SimpleNamespace(permitted_files=['README.md'],context_files=[],acceptance_files=['check.py'],model='m',limits=TaskLimits())
def edit(**kw):
 args=dict(command='insert',path='/workspace/README.md',insert_line=0,new_str='hello\n')|kw
 return dict(function=dict(name='file_editor',arguments=json.dumps(args)))
def test_unicode_markdown():
 text=('### Delta Î” Î©\n~~~typescript\nconst x = "ðŸ’¡";\n~~~\n~~~json\n{"quote":"\\\"","path":"fixture\\\\tmp"}\n~~~\n'*130)
 call=edit(new_str=text)
 g.validate([call],schema,c)
 assert json.loads(call['function']['arguments'])['new_str']==text
 g.validate([dict(function=dict(name='file_editor',arguments=json.dumps(dict(command='create',path='README.md',file_text='# Guide\n'))))],schema,c)
@pytest.mark.parametrize('bad',[dict(path='check.py'),dict(path='../README.md'),dict(insert_line=True),dict(new_str=5),dict(extra='x'),dict(command='undo_edit'),dict(insert_line=-1)])
def test_invalid(bad):
 with pytest.raises(g.GenerationError):g.validate([edit(**bad)],schema,c)
def test_duplicate():
 with pytest.raises(g.GenerationError):g.validate([edit(),edit()],schema,c)
 for raw in ['{"x":1,"x":2}','{"x":NaN}','{"x":"']:
  with pytest.raises(ValueError):g.strict_loads(raw)
 with pytest.raises(ValueError):g.schemas(tools*2)
def test_remote_ref():
 with pytest.raises(ValueError):g.schemas([dict(type='function',function=dict(name='terminal',parameters={'$ref':'https://example.invalid'}))])
raw=json.dumps({'error':'llama-server returned invalid tool call arguments for "file_editor": unexpected end of JSON input'}).encode()
@pytest.mark.parametrize('status,data,valid',[(500,raw,True),(503,raw,False),(500,b'{}',False),(500,raw[:-1],False)])
def test_500(status,data,valid):assert g.malformed_500(status,data)==valid
@pytest.mark.parametrize('error',['length','http','schema'])
@pytest.mark.parametrize('n,remaining,repairs,ok',[(1,2,1,True),(2,3,2,True),(3,8,2,False),(1,1,2,False),(1,8,0,False)])
def test_recover(error,n,remaining,repairs,ok):
 seen=[]
 def handler(req):
  seen.append(json.loads(req.content))
  fail=len(seen)<=n
  if fail and error=='http':return httpx.Response(500,content=raw)
  call=edit(insert_line=-1 if fail and error=='schema' else 0)
  call['function']['arguments']=json.loads(call['function']['arguments'])
  return httpx.Response(200,json=dict(done=True,done_reason='length' if fail and error=='length' else 'stop',message=dict(role='assistant',content='',tool_calls=[call]),prompt_eval_count=50,eval_count=50))
 p=ChatProvider('ollama',dict(endpoint='http://127.0.0.1:11434',runtime_binding=dict(maximum_output_tokens=4096),native_context=True),httpx.MockTransport(handler))
 async def inspect(_):return {}
 p.inspect=inspect
 events=[]
 body=dict(messages=[dict(role='user',content='make a guide')],tools=tools)
 task=g.generate(p,c,body,remaining,repairs,events.append)
 if ok:assert len(asyncio.run(task)['tool_calls'])==1
 else:
  with pytest.raises(g.GenerationError,match='exhausted'):asyncio.run(task)
 assert len(seen)==min(n+1,remaining,repairs+1)
 assert len(events)==min(len(seen),n)
 assert all(len(m['messages'])==2 for m in seen[1:])
 assert len(body['messages'])==1
def test_budget(monkeypatch):
 monkeypatch.setattr(oa,'count',lambda *a:(29000,'hash',dict(pid=1)))
 limits=TaskLimits(context_tokens=32768,output_tokens=4096,context_safety_tokens=1024)
 payload,info,_=asyncio.run(oa.measure({},limits,'',dict(tools=tools,messages=[],options={}),dict(request_sha256='old')))
 assert payload['options']['num_predict']==2744 and info['remaining_tokens']==0
def queue(tmp_path):
 s=CompanionStore(tmp_path/'state')
 for i in range(2):
  r=s.create_run(str(tmp_path),'a'*40)
  TaskStore(s).submit_many(r,[request(contract(tmp_path))])
 return s
def test_concurrent(tmp_path):
 s=queue(tmp_path)
 with ThreadPoolExecutor(4) as pool:
  jobs=list(pool.map(lambda i:s.claim_job(dict(pid=i)),range(4)))
 assert sum(bool(j) for j in jobs)==1
@pytest.mark.parametrize('end',['failed','cancelled','interrupted'])
def test_stale(tmp_path,monkeypatch,end):
 s=queue(tmp_path)
 j=s.claim_job({})
 t=TaskStore(s)
 t.reserve(j)
 t.release(j,False)
 monkeypatch.setattr(q,'idle_proof',lambda j:False)
 assert not q.reconcile_locked(s)
 s.complete(j['id'],j['attempt_id'],state=end,error='test')
 assert not q.status(s)['dispatcher_ready'] and not s.claim_job({})
 assert not q.reconcile_locked(s)
 with pytest.raises(ValueError):t.reconcile_resource(j['id'],'test',attempt_id=str(uuid.uuid4()))
 monkeypatch.setattr(q,'idle_proof',lambda j:True)
 assert q.reconcile_locked(s)
 assert s.claim_job({})['id']!=j['id']
def test_worker_lock(tmp_path):
 s=queue(tmp_path)
 with q.Lock(s.directory/'worker.lock'):
  with pytest.raises(RuntimeError):worker(s.directory)
 assert q.status(s)['queued']==2
def test_restart(tmp_path,monkeypatch):
 s=queue(tmp_path)
 calls=[]
 async def fake(store,j):
  calls.append(j['id'])
  store.complete(j['id'],j['attempt_id'],state='failed',error='rejected')
 monkeypatch.setattr('localagentbridge.companion.execute',fake)
 worker(s.directory)
 assert len(set(calls))==2 and q.status(s)['queued']==0


@pytest.mark.parametrize('first',['failed','succeeded','cancelled'])
def test_terminal_followed_by_success(tmp_path,monkeypatch,first):
 s=queue(tmp_path)
 calls=[]
 async def fake(store,j):
  t=TaskStore(store)
  t.reserve(j)
  calls.append(j['id'])
  store.complete(j['id'],j['attempt_id'],state=first if len(calls)==1 else 'succeeded',result={'test':True})
  t.release(j)
 monkeypatch.setattr('localagentbridge.companion.execute',fake)
 worker(s.directory)
 assert len(set(calls))==2 and s.job(calls[1])['state']=='succeeded'
 assert not s.snapshot()['inference_reservation']

def test_crash_after_terminal_before_release(tmp_path,monkeypatch):
 s=queue(tmp_path)
 j=s.claim_job({})
 TaskStore(s).reserve(j)
 s.complete(j['id'],j['attempt_id'],state='failed',error='test')
 monkeypatch.setattr(q,'idle_proof',lambda j:False)
 worker(s.directory)
 assert s.snapshot()['inference_reservation']['state']=='cancellation_pending'
 assert q.status(s)['queued']==1
 monkeypatch.setattr(q,'idle_proof',lambda j:True)
 async def fake(store,job):
  assert job['id']!=j['id']
  store.complete(job['id'],job['attempt_id'],state='succeeded',result={'test':True})
 monkeypatch.setattr('localagentbridge.companion.execute',fake)
 worker(s.directory)
 assert q.status(s)['queued']==0 and q.status(s)['dispatcher_ready']

def test_schema_error_no_tool_dispatch():
 with pytest.raises(g.GenerationError):g.validate([edit(path='README.md'),edit(path='check.py')],schema,c)


def test_disconnect_and_recovery(tmp_path,monkeypatch):
 from localagentbridge import companion as cp
 s=queue(tmp_path)
 assert not q.status(s)['dispatcher_ready']
 started=[]
 monkeypatch.setattr(cp,'_spawn',lambda s,k:started.append(k))
 with q.Lock(s.directory/'controller.lock'):
  s.setting('controller_process',cp.identity())
  s.setting('controller_heartbeat',s.clock())
  assert q.status(s)['controller_live']
  cp.ensure_worker(s)
  assert not started
  cp.ensure_worker(s,controller=True)
  assert started==['dispatcher']
  s.setting('queue_recovery',dict(state='restart limit'))
  assert not q.status(s)['dispatcher_ready']
  cp.ensure_worker(s,controller=True)
  assert started==['dispatcher']
  s.setting('queue_recovery',dict(state='requested'))
  s.setting('controller_heartbeat',s.clock()-60)
  assert not q.status(s)['controller_live']
  cp.ensure_worker(s)
  assert started==['dispatcher','dispatcher']

def test_stale_worker_heartbeat(tmp_path):
 from localagentbridge.process_control import identity
 s=queue(tmp_path)
 s.claim_job({})
 with q.Lock(s.directory/'worker.lock'):
  s.setting('worker_pulse',dict(process=identity(),time=s.clock()-31))
  assert not q.status(s)['dispatcher_ready']
  s.setting('worker_pulse',dict(process=identity(),time=s.clock()))
  assert q.status(s)['dispatcher_ready']

@pytest.mark.parametrize('bad',['{"command":"insert",','{"path":"\\ud800"}','{"x":1e9999}'])
def test_malformed_body(bad):
 with pytest.raises(g.GenerationError):g.validate([dict(function=dict(name='file_editor',arguments=bad))],schema,c)

def test_wrong_500_duplicate_keys():
 assert not g.malformed_500(500,b'{"error":"other",'+raw[1:])

@pytest.mark.parametrize('pending',[False,True])
def test_application_reservation(tmp_path,monkeypatch,pending):
 from localagentbridge.stack.inference import Reservation
 from localagentbridge import companion as cp
 s=queue(tmp_path)
 external=Reservation([s.path])
 external.acquire()
 if pending:external.release(False)
 started=[]
 monkeypatch.setattr(cp,'_spawn',lambda s,k:started.append(k))
 before=s.snapshot()['inference_reservation']
 assert q.status(s)['reservation_owner']=='application'
 assert not q.status(s)['dispatcher_ready']
 assert not q.reconcile_locked(s)
 cp.ensure_worker(s,controller=True)
 cp.ensure_worker(s)
 worker(s.directory)
 assert not started and before==s.snapshot()['inference_reservation']
 assert q.status(s)['queued']==2
 if not pending:
  external.release(True)
  cp.ensure_worker(s,controller=True)
  assert started==['dispatcher']

def test_controller_restart_after_dispatch_failure(tmp_path):
 from localagentbridge import companion as cp
 s=CompanionStore(tmp_path/'state')
 s.setting('queue_recovery',dict(state='restart limit'))
 cp.serve(s.directory,once=True)
 assert q.status(s)['dispatcher_ready']
 assert s.setting('queue_recovery')['prior']['state']=='restart limit'

@pytest.mark.parametrize('bad',[False,True])
def test_resident_profile_before_count(monkeypatch,bad):
 calls=[]
 row=dict(name='m',digest='expected',context_length=32768,size_vram=1024)
 def handle(req):
  if req.url.path=='/api/ps':return httpx.Response(200,json=dict(models=[row]))
  body=json.loads(req.content)
  assert body['messages']==[] and 'tools' not in body and body['options']=={'num_gpu':30}
  calls.append('load')
  if bad:row['digest']='different'
  return httpx.Response(200,json={'done_reason':'load'})
 client=ChatProvider('ollama',dict(endpoint='http://127.0.0.1:11434',num_gpu=30,runtime_binding=dict(identity='expected')),httpx.MockTransport(handle))
 async def measure(*args):calls.append('count')
 monkeypatch.setattr(oa,'measure',measure)
 def prepare():
  return asyncio.run(oa.prepare(client,dict(model='m',messages=[dict(role='user',content='a')],tools=tools,options={'num_gpu':30},think=False,truncate=False,shift=False),TaskLimits(context_tokens=32768),dict(serialized_bytes=400)))
 if bad:
  with pytest.raises(ValueError):prepare()
  assert calls==['load']
 else:
  prepare()
  prepare()
  assert calls==['load','count','count']
