"""Admission for the locally validated native Qwen chat template.

Only render/tokenize on the already selected Ollama child. Never generate on
the runner API, trust a port alone, or put prompts in accounting diagnostics.
"""
import asyncio
import hashlib
import http.client
import json
from pathlib import Path
from urllib.parse import urlsplit

import psutil

from .runtime_profile import runner_evidence
from .task_contract import digest

# Enable only for versions with recorded native /api/chat parity.
PARITY = ('0.40.25', 'fa5c7fb06ab489f810663114f507c0473460162d89721c3b6b85081a1b65da4f',
          '8bacc226e18e7e15d0fae8729e3373e06e0fecc5c58ea46f840b30a24ddc3c9e')
MAX_WIRE = 1_000_000


def supported(settings):
    b = settings.get('runtime_binding') or {}
    return (settings.get('verify_loaded_context') and settings.get('strict_context')
            and (b.get('backend_version'), b.get('template_sha256'), b.get('identity')) == PARITY)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def post(process, port, path, body):
    """Connect first, authenticate both ends via the OS, then send bytes."""
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=15)
    try:
        conn.connect()
        peer, local = conn.sock.getpeername(), conn.sock.getsockname()
        require(any(c.status == psutil.CONN_ESTABLISHED and c.laddr == peer and c.raddr == local
                    for c in process.net_connections(kind='tcp')) and process.is_running(),
                'Runner connection owner changed')
        conn.request('POST', path, json.dumps(body, ensure_ascii=False).encode(),
                     {'Content-Type': 'application/json'})
        response = conn.getresponse()
        require(response.status == 200, 'Runner metadata request failed')
        raw = response.read(8_000_001)
        require(len(raw) <= 8_000_000, 'Oversized tokenizer response')
        return json.loads(raw)
    finally:
        conn.close()


def count(binding, limits, origin, payload):
    runner = runner_evidence(binding, limits)
    proc = psutil.Process(runner['pid'])
    parent = proc.parent()
    url = urlsplit(origin)
    require(url.hostname == '127.0.0.1' and url.scheme == 'http' and parent
            and parent.name().lower() == 'ollama.exe'
            and Path(proc.exe()) == Path(parent.exe()).parent/'lib'/'ollama'/'llama-server.exe'
            and proc.create_time() == runner['created']
            and any(c.status == psutil.CONN_LISTEN and c.laddr == (url.hostname, url.port)
                    for c in parent.net_connections(kind='tcp')), 'Unverified Ollama process tree')
    args = proc.cmdline()
    require(args.count('--port') == 1 and runner['flags'].get('--host') == '127.0.0.1'
            and '--offline' in args, 'Require one offline loopback runner')
    port = int(args[args.index('--port')+1])
    request = dict(messages=payload['messages'], chat_template_kwargs={'enable_thinking':False})
    if payload.get('tools'):
        request['tools'] = payload['tools']
    rendered = post(proc, port, '/apply-template', request)['prompt']
    require(isinstance(rendered, str) and rendered and len(rendered.encode()) <= 2*MAX_WIRE,
            'Invalid rendered prompt')
    ids = post(proc, port, '/tokenize', dict(content=rendered, parse_special=True, add_special=True))['tokens']
    require(isinstance(ids, list) and ids and all(type(i) is int and i >= 0 for i in ids),
            'Invalid token sequence')
    require(runner_evidence(binding, limits) == runner, 'Runner changed while counting')
    return len(ids), hashlib.sha256(rendered.encode()).hexdigest(), runner


def compact(payload):
    """Replace only earlier byte-identical tool results. Retain all calls and
    IDs, every unique result, the latest full copy and all user instructions."""
    seen, changes = set(), []
    messages = list(payload['messages'])
    for i in reversed(range(len(messages))):
        m = messages[i]
        if m['role'] != 'tool' or not isinstance(m.get('content'), str) or len(m['content']) < 256:
            continue
        key = (m.get('name'), m['content'])
        if key in seen:
            fingerprint = hashlib.sha256(m['content'].encode()).hexdigest()
            messages[i] = m | {'content': '[Duplicate tool output. Identical full copy follows. SHA256 '+fingerprint+']'}
            changes.append(dict(index=i, sha256=fingerprint))
        seen.add(key)
    return payload | {'messages': messages}, changes


async def prepare(provider, payload, limits, base):
    settings = provider.settings
    binding = settings['runtime_binding']
    require(base['serialized_bytes'] <= MAX_WIRE, 'Request exceeds mailbox limit')
    require(payload.get('think') is False and payload.get('shift') is False
            and payload.get('truncate') is False and payload['messages'], 'Require strict native text request')
    for m in payload['messages']:
        require(m.get('role') in ('user','assistant','system','tool')
                and not set(m)-{'role','content','tool_calls','tool_call_id','name','thinking','tool_name'},
                'Unqualified message shape')
    async with provider.client(limits.inference_deadline_seconds) as client:
        async def loaded():
            response = await client.get(provider.origin+'/api/ps', timeout=5)
            response.raise_for_status()
            return response.json()['models']
        rows = await loaded()
        # Another gateway may leave the correct model resident with different
        # options. Apply our pinned options before counting the first SDK turn.
        # Never evict another model or relax verification after the load.
        if rows:
            require(len(rows)==1 and rows[0]['name']==payload['model']
                    and rows[0]['digest']==binding['identity']
                    and rows[0]['context_length']==limits.context_tokens
                    and (not settings.get('num_gpu') or rows[0]['size_vram']>0),
                    'Loaded runner does not match the approved profile')
        if rows == [] or (payload.get('tools') and not getattr(provider,'tool_profile_loaded',False)):
            # Empty native chat is a model load, never a speculative completion.
            load = {k:v for k,v in payload.items() if k not in ('tools','messages')}
            provider.request_dispatched = True
            response = await client.post(provider.origin+'/api/chat', json=load | {'messages':[]})
            response.raise_for_status()
            require(response.json().get('done_reason') == 'load', 'Unconfirmed runner load')
            provider.request_dispatched = False
            rows = await loaded()
        require(len(rows) == 1 and rows[0]['name'] == payload['model']
                and rows[0]['digest'] == binding['identity']
                and rows[0]['context_length'] == limits.context_tokens
                and (not settings.get('num_gpu') or rows[0]['size_vram'] > 0),
                'Loaded runner does not match the approved profile')
    result=await measure(binding, limits, provider.origin, payload, base)
    if payload.get('tools'):
        provider.tool_profile_loaded=True
    return result


async def measure(binding, limits, origin, payload, base):
    def size(n):
        return n + limits.output_tokens + limits.context_safety_tokens
    n, prompt_hash, runner = await asyncio.to_thread(count, binding, limits, origin, payload)
    initial, changes = n, []
    if size(n) > limits.context_tokens:
        smaller, changes = compact(payload)
        if changes:
            n, prompt_hash, after = await asyncio.to_thread(count, binding, limits, origin, smaller)
            require(after == runner, 'Runner changed during compaction')
            payload = smaller
    # Template and tokenizer do not depend on num_predict. Never enlarge a contract.
    available = limits.context_tokens - n - limits.context_safety_tokens
    if payload.get('tools') and 1536 <= available < limits.output_tokens:
        payload = payload | {'options': payload['options'] | {'num_predict': available}}
        limits = limits.model_copy(update={'output_tokens':available})
    admitted = size(n) <= limits.context_tokens
    return payload, dict(method='ollama_runner_template_v1', exact_tokenizer=True,
                         reserved_output_tokens=limits.output_tokens, input_token_upper_bound=n, counted_input_tokens=n,
                         original_input_tokens=initial, required_capacity_bound=size(n),
                         remaining_tokens=limits.context_tokens-size(n), admitted=admitted,
                         classification='admitted' if admitted else 'exact_admission_rejection',
                         history_compacted=bool(changes), duplicate_results=changes,
                         original_request_sha256=base['request_sha256'], request_sha256=digest(payload),
                         rendered_sha256=prompt_hash, runner_pid=runner['pid']), runner
