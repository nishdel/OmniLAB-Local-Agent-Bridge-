"""Regression boundaries for the native Ollama transport. No live model needed."""
import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest

from localagentbridge import ollama_accounting as oa
from localagentbridge.inference import ChatProvider, ProviderError, context_accounting
from localagentbridge.task_contract import TaskLimits

LIMITS = TaskLimits(context_tokens=32768, output_tokens=1536, context_safety_tokens=1024)


def measure(monkeypatch, payload, *counts):
    seq = iter(counts)
    monkeypatch.setattr(oa, 'count', lambda *args: (next(seq), 'hash', {'pid':1}))
    return asyncio.run(oa.measure({}, LIMITS, '', payload, context_accounting(payload, LIMITS)))


@pytest.mark.parametrize('size,n,accepted', [(32248,7053,True),(41698,9674,True),
                                             (36000,30208,True),(36000,30209,False)])
def test_budget(monkeypatch, size, n, accepted):
    payload = {'messages':[{'role':'user','content':''}]}
    payload['messages'][0]['content'] = 'x'*(size-len(json.dumps(payload)))
    base = context_accounting(payload,LIMITS)
    assert base['serialized_bytes']==size and not base['admitted']
    sent, info, _ = measure(monkeypatch,payload,n)
    assert sent == payload and info['admitted'] is accepted
    assert info['remaining_tokens']==30208-n and info['required_capacity_bound']==n+2560


def test_compact_only_earlier_duplicate_results(monkeypatch):
    item = {'role':'tool','content':'☃'*512,'tool_call_id':'a','name':'terminal'}
    payload = {'messages':[{'role':'system','content':'policy'},item,
                           {'role':'user','content':'☃'*512},item|{'tool_call_id':'b'},
                           item|{'name':'other','tool_call_id':'c'}]}
    original = json.dumps(payload)
    smaller,info,_ = measure(monkeypatch,payload,33000,29000)
    assert info['history_compacted'] and info['admitted']
    assert [r['index'] for r in info['duplicate_results']]==[1]
    assert smaller['messages'][1]['tool_call_id']=='a'
    assert smaller['messages'][2:]==payload['messages'][2:] and original==json.dumps(payload)
    assert not measure(monkeypatch,payload,33000,32000)[1]['admitted']
    assert not measure(monkeypatch,payload,6000)[1]['history_compacted']


def test_nonmatching_binding_keeps_legacy_limits():
    assert not oa.supported({'runtime_binding':{},'verify_loaded_context':True,'strict_context':True})


def test_socket_owner_required(monkeypatch):
    class Connection:
        def __init__(self,*args,**kwargs):
            self.sock=SimpleNamespace(getpeername=lambda:(), getsockname=lambda:())
        def connect(self):pass
        def close(self):pass
        def request(self,*args):pytest.fail('sent data to unverified recipient')
    monkeypatch.setattr(oa.http.client,'HTTPConnection',Connection)
    with pytest.raises(ValueError,match='owner'):
        oa.post(SimpleNamespace(net_connections=lambda **kw:[]),1234,'/tokenize',{})


@pytest.mark.parametrize('mode', ['ok','load','unavailable','drift','overflow','bad_digest'])
def test_dispatch_and_withholding(monkeypatch,mode):
    requests=[]
    version,template,identity=oa.PARITY
    settings=dict(endpoint='http://127.0.0.1:11434',native_context=True,strict_context=True,
                  verify_loaded_context=True,num_gpu=30,runtime_binding=dict(identity=identity,
                  backend_version=version,template_sha256=template,maximum_output_tokens=1536))
    def respond(req):
        if req.url.path=='/api/ps':
            row=dict(name='m',digest=identity if mode!='bad_digest' else 'changed',context_length=32768,size_vram=1024)
            return httpx.Response(200,json={'models':[] if mode=='load' and not requests else [row]})
        assert req.url.path=='/api/chat'
        body=json.loads(req.content)
        assert not body['truncate'] and not body['shift'] and body['options']['num_predict']==1536
        requests.append(body)
        if not body['messages']:return httpx.Response(200,json={'done_reason':'load'})
        return httpx.Response(200,json={'done':True,'done_reason':'stop','message':{'role':'assistant','content':'ok'},
                                       'prompt_eval_count':7053,'eval_count':1})
    runner={'pid':123}
    def count(*args):
        if mode=='unavailable':raise ValueError('bad renderer')
        return (30209 if mode=='overflow' else 7054 if mode=='drift' else 7053,'render',runner)
    async def inspect(model):return {'ready':True,'identity_verified':True,'identity':identity}
    client=ChatProvider('ollama',settings,httpx.MockTransport(respond))
    monkeypatch.setattr(client,'inspect',inspect)
    monkeypatch.setattr(oa,'count',count)
    monkeypatch.setattr('localagentbridge.runtime_profile.runner_evidence',lambda *args:runner)
    call=client.chat('m',[dict(role='user',content='a'*41000)],LIMITS)
    if mode in ('ok','load'):
        answer=asyncio.run(call)
        assert answer['context_accounting']['actual_input_tokens']==7053
        assert len(requests)==(2 if mode=='load' else 1)
    else:
        with pytest.raises(ProviderError) as err:asyncio.run(call)
        assert err.value.termination_confirmed
        assert len(requests)==int(mode=='drift')
        assert not client.last_accounting['admitted']
