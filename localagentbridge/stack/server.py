"""Authenticated local adapters. No approval/integration/host-shell HTTP endpoint."""
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import httpx
from .actions import Actions
from .definitions import read_definition
from .inference import Inference, AdmissionError
from .memory import Memory
from .routing import Router
from .state import State
from .state import digest


class Application:
    def __init__(self, config):
        self.config = config
        self.state = State(config['state'])
        self.memory = Memory(config['memory'])
        self.router = Router(config.get('routing', {}), self.state)
        self.actions = Actions(self.state, config.get('actions', {}))
        self.inference = Inference(config.get('inference', {}), self.state)
        self.manifest = json.loads(Path(config['definitions']).read_text(encoding='utf-8'))
        if not config.get('clients') or any(len(c['token']) < 32 for c in config['clients']):
            raise ValueError('Explicit strong client credentials required')

    def client(self, authorization):
        return next((c for c in self.config['clients'] if hmac.compare_digest(authorization, 'Bearer ' + c['token'])), None)

    def dispatch(self, client, operation, args):
        if operation not in client.get('operations', []):
            raise PermissionError('Operation not permitted for this application')
        if operation == 'status':
            return {'memory_owner': 'lab', 'routing_mode': 'shadow' if self.config.get('routing', {}).get('shadow', True) else 'qualified',
                    'definitions': self.manifest['count'], 'definition_sources_complete': self.manifest['complete'],
                    'personal_memory': 'local_scoped' if 'memory.search' in client['operations'] else 'unavailable_for_this_application',
                    'cloud_handoff': 'explicit_approval_required', 'windows_approval': 'native_operator_only'}
        if operation == 'telemetry':
            return self.state.overview()
        if operation == 'route':
            return self.router.recommend(client, **args)
        if operation == 'select.definition':
            terms = str(args.get('query', '')).casefold().split()[:12]
            if not terms:
                raise ValueError('A bounded selection query is required')
            rows = [r for r in self.manifest['definitions'] if r['compatibility'][client['runtime']]['status'] not in {'unsupported','supervisor-only'}]
            rows.sort(key=lambda r: -sum(t in (r['id']+' '+r['original_id']).casefold() for t in terms))
            settings = {**self.config['routing'], 'candidates':[{'id':r['id'], 'description':r['original_id']+'; '+r['kind'], 'clients':[client['id']]} for r in rows[:8]]}
            return Router(settings, self.state).recommend(client, str(args['query'])[:1000])
        if operation == 'context':
            rows = self.dispatch(client, 'project', {'session':args['session'], 'action':'knowledge',
                'args':{'project_id':args['project_id'], 'query':args['query']}})
            if len(rows) <= 1:
                return {'documents':rows, 'selection':'deterministic', 'permissions_granted':False}
            choices = {digest({k:r.get(k) for k in ('path','sha256','section','source_revision')}):r for r in rows}
            settings = {**self.config['routing'], 'candidates':[{'id':key, 'description':row['path']+'; '+row.get('section',''), 'clients':[client['id']]} for key,row in choices.items()]}
            result = Router(settings, self.state).recommend(client, str(args['query'])[:1000])
            selected = [choices[result['route']]] if result['route'] in choices else rows
            self.state.event('context', client['id'], selected_ids=[r['path'] for r in selected],
                             context_bytes=len(json.dumps(selected).encode()), reason=result['reason'])
            return {'documents':selected, 'selection':result, 'permissions_granted':False}
        if operation == 'definitions':
            query, offset = args.get('query', ''), args.get('offset', 0)
            if not isinstance(query, str) or len(query) > 300 or type(offset) is not int or not 0 <= offset <= 10000:
                raise ValueError('Invalid definition search')
            rows = [row for row in self.manifest['definitions'] if all(term in
                    (row['id']+' '+row['original_id']).casefold() for term in query.casefold().split())]
            return {'total': len(rows), 'next_offset': offset+12 if offset+12 < len(rows) else None,
                'definitions': [{**{k:row[k] for k in ('id','original_id','version','sha256')},
                                'compatibility':row['compatibility'][client['runtime']]}
                               for row in rows[offset:offset+12]]}
        if operation == 'definition':
            return read_definition(self.manifest, args['id'], client['runtime'], args.get('file'))
        if operation == 'project':
            if args['action'] not in client.get('project_actions', []):
                raise PermissionError('Project operation not granted')
            # Upstream service binds credentials to origin, session and enrolled sources.
            body = {'session': args['session'], 'action': args['action'], 'args': args.get('args', {})}
            target = self.config['projects']
            if target['url'] != 'http://127.0.0.1:4372':
                raise ValueError('Unexpected project endpoint')
            with httpx.Client(trust_env=False, follow_redirects=False, timeout=25) as api:
                reply = api.post(target['url'] + '/v1/actions', json=body,
                                 headers={'Authorization': 'Bearer ' + target['tokens'][client['runtime']]})
                reply.raise_for_status()
                return reply.json()
        if operation.startswith('memory.'):
            if client.get('local_conversation') is not True or not client.get('account'):
                raise PermissionError('Personal memory is local conversational data')
            account = client['account']
            if operation == 'memory.search':
                return self.memory.search(account, args.get('query', ''), pending=args.get('pending', False))
            if operation == 'memory.propose':
                return self.memory.add(account, args['content'], provenance=args.get('provenance'))
            if operation == 'memory.command':
                # Installed deterministic controls forward direct user commands here.
                command = args['command']
                if args.get('temporary') or args.get('no_memory'):
                    raise PermissionError('Memory disabled for this conversation')
                if command.startswith('/remember '):
                    return self.memory.add(account, command[10:], explicit=True, provenance=args.get('provenance'))
                verb, key, revision, *content = command.split(' ', 3)
                return self.memory.change(account, key, int(revision), verb.removeprefix('/'), content[0] if content else None)
        if operation == 'cloud.request':
            # Private payload stays in the local approval queue; this method sends nothing.
            payload = args['payload']
            if not isinstance(payload, dict) or set(payload) != {'destination', 'purpose', 'content'} or payload['destination'] != 'codex':
                raise ValueError('Exact disclosure packet required')
            if len(json.dumps(payload)) > 32000:
                raise ValueError('Disclosure packet exceeds bound')
            return self.state.request('cloud_handoff', client['id'], payload, args.get('request_id'))
        if operation == 'request.status':
            return self.state.get(args['id'], client['id'])
        if operation == 'windows.catalog':
            return [{'id':key, 'kind':value['kind'], 'parameters':value.get('parameters', []),
                     'approval_required':True} for key,value in self.config.get('actions', {}).items()
                    if client['id'] in value['clients']]
        if operation == 'windows.request':
            return self.actions.prepare(client['id'], args['action_id'], args.get('parameters', {}), args.get('request_id'))
        raise ValueError('Unsupported operation')


def create_server(config):
    app = Application(config)
    port = config.get('port', 4373)
    throttle = threading.BoundedSemaphore(8)
    allowed_hosts = {f'127.0.0.1:{port}', f'localhost:{port}', f'host.docker.internal:{port}'}

    class Handler(BaseHTTPRequestHandler):
        server_version = 'LABAdapters/1'

        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def log_message(self, *_):
            pass

        def reply(self, value, status=200):
            raw = json.dumps(value, ensure_ascii=False, allow_nan=False).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(raw)

        def identity(self):
            if self.headers.get('Host') not in allowed_hosts or self.headers.get('Origin') or self.headers.get('Transfer-Encoding'):
                raise PermissionError('Host/origin rejected')
            client = app.client(self.headers.get('Authorization', ''))
            if not client:
                raise PermissionError('Authentication required')
            return client

        def do_GET(self):
            try:
                if self.path == '/health' and self.headers.get('Host') in allowed_hosts:
                    return self.reply({'status': 'ready', 'service': 'lab-adapters', 'version': 1})
                client = self.identity()
                if self.path in {'/api/tags', '/v1/models', '/api/ps', '/api/version'}:
                    if 'inference' not in client['operations']:
                        raise PermissionError('Model access denied')
                    with httpx.Client(trust_env=False, timeout=5) as api:
                        result = api.get('http://127.0.0.1:11434' + self.path)
                        result.raise_for_status()
                        body = result.json()
                        if 'models' in body:
                            body['models'] = [m for m in body['models'] if m['name'] in client['models']]
                        if 'data' in body:
                            body['data'] = [m for m in body['data'] if m['id'] in client['models']]
                        return self.reply(body)
                if self.path == '/v1/status':
                    return self.reply(app.dispatch(client, 'status', {}))
                self.reply({'error': 'not_found'}, 404)
            except PermissionError:
                self.reply({'error': 'access_denied'}, 403)
            except Exception as error:
                self.reply({'error': type(error).__name__}, 503)

        def do_POST(self):
            acquired = False
            streaming_started = False
            try:
                client = self.identity()
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 256000:
                    raise ValueError('Invalid request size')
                if not throttle.acquire(blocking=False):
                    return self.reply({'error': 'busy'}, 429)
                acquired = True
                body = json.loads(self.rfile.read(length))
                if self.path in {'/api/chat', '/v1/chat/completions'}:
                    if 'inference' not in client['operations']:
                        raise PermissionError('Model access denied')
                    stream = app.inference.stream(client, body, self.path)
                    try:
                        first = next(stream)
                        self.send_response(200)
                        self.send_header('Content-Type', 'text/event-stream' if self.path.startswith('/v1') and body.get('stream') else 'application/x-ndjson')
                        self.send_header('Connection', 'close')
                        self.send_header('Cache-Control', 'no-store')
                        self.end_headers()
                        streaming_started = True
                        self.close_connection = True
                        self.wfile.write(first); self.wfile.flush()
                        for part in stream:
                            self.wfile.write(part); self.wfile.flush()
                    finally:
                        stream.close()
                    return
                if self.path == '/api/show':
                    if 'inference' not in client['operations'] or body.get('model') not in client['models']:
                        raise PermissionError('Model access denied')
                    with httpx.Client(trust_env=False, timeout=10) as api:
                        reply = api.post('http://127.0.0.1:11434/api/show', json={'model': body['model']})
                        reply.raise_for_status()
                        return self.reply(reply.json())
                if self.path != '/v1/actions' or set(body) != {'operation', 'args'} or not isinstance(body['args'], dict):
                    raise ValueError('Invalid operation envelope')
                self.reply(app.dispatch(client, body['operation'], body['args']))
            except PermissionError:
                if not streaming_started:
                    self.reply({'error': 'access_denied'}, 403)
            except AdmissionError as error:
                if not streaming_started:
                    self.reply({'error': error.code, 'automatic_retry': False}, 409)
            except (ValueError, KeyError, TypeError):
                if not streaming_started:
                    self.reply({'error': 'invalid_or_stale_request'}, 409)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as error:
                if not streaming_started:
                    self.reply({'error': type(error).__name__, 'automatic_retry': False}, 503)
            finally:
                if acquired:
                    throttle.release()

    return ThreadingHTTPServer(('127.0.0.1', port), Handler), app


def serve(path):
    from ..process_control import Lock
    config = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    Path(config['state']).mkdir(parents=True, exist_ok=True)
    with Lock(Path(config['state'])/'adapter.lock'):
        server, _ = create_server(config)
        try:
            server.serve_forever(poll_interval=.5)
        finally:
            server.server_close()
