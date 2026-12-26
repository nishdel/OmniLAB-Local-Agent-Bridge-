"""Ollama admission shared with existing contract reservations, without sandbox changes."""
import json
from pathlib import Path
import sqlite3
import time
import uuid
from contextlib import closing
import httpx
import psutil


class AdmissionError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class Reservation:
    def __init__(self, stores):
        self.stores = sorted(set(str(Path(p).resolve()) for p in stores))
        self.id = 'application-' + str(uuid.uuid4())
        self.claimed = []

    def acquire(self):
        if not self.stores:
            raise ValueError('Shared inference reservation stores must be configured')
        try:
            for path in self.stores:
                if not Path(path).is_file():
                    raise ValueError('Configured companion store is unavailable')
                with closing(sqlite3.connect(path, timeout=2)) as db, db:
                    db.execute('BEGIN IMMEDIATE')
                    if db.execute('SELECT 1 FROM inference_reservation WHERE singleton=1').fetchone():
                        raise ValueError('Local inference is reserved; wait for the existing task')
                    db.execute('INSERT INTO inference_reservation VALUES(1,?,?,?,?)',
                               (self.id, self.id, 'ollama', 'active'))
                self.claimed.append(path)
        except Exception:
            self.release(True)
            raise

    def release(self, confirmed):
        for path in self.claimed:
            with closing(sqlite3.connect(path, timeout=5)) as db, db:
                if confirmed:
                    db.execute('DELETE FROM inference_reservation WHERE job_id=? AND attempt_id=?', (self.id, self.id))
                else:
                    db.execute("UPDATE inference_reservation SET state='cancellation_pending' WHERE job_id=?", (self.id,))
        self.claimed.clear()


class Inference:
    def __init__(self, settings, state):
        self.settings, self.state = settings, state

    def prepare(self, client, body, path):
        if path not in {'/api/chat', '/v1/chat/completions'}:
            raise PermissionError('Only chat generation is exposed')
        model = body.get('model')
        profile = self.settings['models'].get(model)
        if not profile or model not in client.get('models', []):
            raise PermissionError('Model is not approved for this client')
        messages = body.get('messages')
        if not isinstance(messages, list) or not 1 <= len(messages) <= 80:
            raise ValueError('Bounded messages required')
        if len(json.dumps(body).encode()) > 128000:
            raise ValueError('Conversation exceeds gateway context byte bound')
        if body.get('tools') and not profile.get('tools', False):
            raise PermissionError('Tools disabled for this model profile')
        if psutil.virtual_memory().available < self.settings.get('minimum_available_bytes', 6*1024**3):
            raise AdmissionError('insufficient_host_memory')
        if psutil.virtual_memory().available < profile.get('minimum_available_bytes', 0):
            raise AdmissionError('model_headroom_requirement_not_met')
        payload = {k: body[k] for k in ('model', 'messages', 'tools', 'stream', 'format') if k in body}
        payload.setdefault('stream', path == '/api/chat')
        options = dict(profile['options'])
        if path == '/api/chat':
            # Caller may lower an output budget, never change context/GPU/runtime policy.
            requested = body.get('options', {}).get('num_predict', options['num_predict'])
            if type(requested) is not int or requested <= 0:
                raise ValueError('Invalid output limit')
            options['num_predict'] = min(requested, options['num_predict'])
            payload.update(options=options, keep_alive=profile.get('keep_alive', '120s'), think=profile.get('think', False))
        else:
            requested = body.get('max_tokens', profile['options']['num_predict'])
            if type(requested) is not int or requested <= 0:
                raise ValueError('Invalid output limit')
            options['num_predict'] = min(requested, options['num_predict'])
            payload.update(options=options, keep_alive=profile.get('keep_alive', '120s'), think=profile.get('think', False))
            payload['messages'] = native_messages(messages)
            if body.get('tool_choice', 'auto') not in ('auto', None):
                raise ValueError('Only automatic tool selection is supported by this native profile')
            if body.get('response_format'):
                response_format = body['response_format']
                if response_format.get('type') == 'json_object':
                    payload['format'] = 'json'
                elif response_format.get('type') == 'json_schema':
                    payload['format'] = response_format['json_schema']['schema']
                else:
                    raise ValueError('Unsupported response format')
        return payload, profile

    def stream(self, client, body, path):
        try:
            payload, profile = self.prepare(client, body, path)
        except AdmissionError as error:
            self.state.event('admission',client['id'],model=body['model'],status='blocked',reason=error.code)
            raise
        reserve = Reservation(self.settings['reservation_stores'])
        reserve.acquire()
        completed, dispatched, started, input_tokens, output_tokens = False, False, time.monotonic(), None, None
        try:
            with httpx.Client(base_url='http://127.0.0.1:11434', trust_env=False, follow_redirects=False,
                              timeout=httpx.Timeout(180, connect=5)) as api:
                inventory = api.get('/api/tags'); inventory.raise_for_status()
                row = next((r for r in inventory.json()['models'] if r['name'] == payload['model']), None)
                if not row or row['digest'] != profile['digest']:
                    raise ValueError('Exact model identity changed')
                loaded = api.get('/api/ps'); loaded.raise_for_status()
                if any(r['name'] != payload['model'] for r in loaded.json()['models']):
                    raise ValueError('Another model remains resident; explicit release required')
                dispatched = True
                completion_id = 'chatcmpl-' + uuid.uuid4().hex
                tool_output = False
                with api.stream('POST', '/api/chat', json=payload) as response:
                    response.raise_for_status()
                    for line in response.iter_lines():
                        if psutil.virtual_memory().available < 3*1024**3:
                            raise ValueError('Host memory pressure stop')
                        if not line.strip():
                            continue
                        record = json.loads(line)
                        if record.get('error'):
                            raise ValueError('Native provider returned an error')
                        input_tokens = record.get('prompt_eval_count', input_tokens)
                        output_tokens = record.get('eval_count', output_tokens)
                        completed = record.get('done') is True
                        if path == '/api/chat':
                            yield (line + '\n').encode()
                        else:
                            translated = openai_record(record, completion_id, payload['model'], payload['stream'])
                            tool_output = tool_output or bool(record.get('message', {}).get('tool_calls'))
                            if payload['stream']:
                                translated['choices'][0]['finish_reason'] = ('tool_calls' if tool_output else translated['choices'][0]['finish_reason']) if completed else None
                            encoded = json.dumps(translated, ensure_ascii=False)
                            yield (('data: ' + encoded + '\n\n') if payload['stream'] else encoded).encode()
                    if not completed:
                        raise ValueError('Provider ended without a completion receipt')
                    if path.startswith('/v1') and payload['stream']:
                        yield b'data: [DONE]\n\n'
        finally:
            reserve.release(completed or not dispatched)
            self.state.event('inference', client['id'], model=payload['model'],
                             model_digest=profile['digest'], elapsed_ms=round((time.monotonic()-started)*1000),
                             input_tokens=input_tokens, output_tokens=output_tokens,
                             status='completed' if completed else ('uncertain' if dispatched else 'blocked'), provider='ollama',
                             coverage='provider_receipt' if input_tokens is not None else 'unknown')


def native_messages(messages):
    """Translate text/tool messages; reject unsupported modalities instead of losing data."""
    translated, names = [], {}
    for message in messages:
        content = message.get('content') or ''
        if isinstance(content, list):
            if any(part.get('type') != 'text' for part in content):
                raise ValueError('This profile accepts text only')
            content = '\n'.join(part['text'] for part in content)
        if not isinstance(content, str):
            raise ValueError('Invalid message content')
        native = {'role': message['role'], 'content': content}
        if message.get('tool_calls'):
            native['tool_calls'] = []
            for call in message['tool_calls']:
                fn = dict(call['function'])
                names[call['id']] = fn['name']
                if isinstance(fn['arguments'], str):
                    fn['arguments'] = json.loads(fn['arguments'])
                native['tool_calls'].append({'function': fn})
        if message.get('tool_call_id'):
            if message['tool_call_id'] not in names:
                raise ValueError('Tool result lacks its preceding tool call')
            native['tool_name'] = names[message['tool_call_id']]
        translated.append(native)
    return translated


def openai_record(record, key, model, streaming):
    message = {'role': 'assistant', 'content': record.get('message', {}).get('content', '')}
    calls = record.get('message', {}).get('tool_calls', [])
    if calls:
        message['tool_calls'] = [{'id': 'call_' + uuid.uuid4().hex, 'type': 'function',
            **({'index': i} if streaming else {}), 'function': {'name': call['function']['name'],
            'arguments': json.dumps(call['function']['arguments'])}} for i, call in enumerate(calls)]
    reason = None
    if record.get('done'):
        reason = 'length' if record.get('done_reason') == 'length' else 'stop'
    if calls:
        reason = 'tool_calls'
    result = {'id': key, 'object': 'chat.completion.chunk' if streaming else 'chat.completion',
              'created': int(time.time()), 'model': model,
              'choices': [{'index': 0, 'delta' if streaming else 'message': message, 'finish_reason': reason}]}
    if record.get('done'):
        inp, out = record.get('prompt_eval_count'), record.get('eval_count')
        if inp is not None and out is not None:
            result['usage'] = {'prompt_tokens': inp, 'completion_tokens': out, 'total_tokens': inp+out}
    return result


def reconcile(settings, state, reservation_id, model, expected_digest, transport=None):
    """Operator-only recovery of this gateway's uncertain reservation, never a LAB job."""
    if not reservation_id.startswith('application-'):
        raise PermissionError('Cannot release a restricted worker reservation')
    uuid.UUID(reservation_id.removeprefix('application-'))
    profile = settings['models'].get(model)
    if not profile or profile['digest'] != expected_digest:
        raise PermissionError('Exact configured model digest required')
    stores = settings['reservation_stores']
    for path in stores:
        with closing(sqlite3.connect(path)) as db:
            rows = db.execute('SELECT job_id,state FROM inference_reservation').fetchall()
            if rows != [(reservation_id, 'cancellation_pending')]:
                raise PermissionError('Only the exact uncertain gateway reservation can be reconciled')
    with httpx.Client(base_url='http://127.0.0.1:11434', transport=transport, trust_env=False, timeout=30) as api:
        tags = api.get('/api/tags'); tags.raise_for_status()
        if not any(x['name'] == model and x['digest'] == expected_digest for x in tags.json()['models']):
            raise ValueError('Native model identity changed')
        response = api.post('/api/generate', json={'model':model,'keep_alive':0,'stream':False})
        response.raise_for_status()
        if response.json().get('done') is not True:
            raise ValueError('Native unload was not confirmed')
        loaded = api.get('/api/ps'); loaded.raise_for_status()
        if any(x['name'] == model for x in loaded.json()['models']):
            raise ValueError('Native model remains resident; ownership retained')
    for path in stores:
        with closing(sqlite3.connect(path)) as db, db:
            changed = db.execute("DELETE FROM inference_reservation WHERE job_id=? AND attempt_id=? AND state='cancellation_pending'", (reservation_id,reservation_id))
            if changed.rowcount != 1:
                raise ValueError('Reservation changed during reconciliation')
    state.event('recovery','operator',request_id=reservation_id,model=model,model_digest=expected_digest,
                status='released',reason='explicit_native_unload_confirmed')
    return {'released':reservation_id,'model_unloaded':model,'automatic_retry':False}
