"""Small loopback OTLP/HTTP logs receiver. Discard bodies and unknown fields."""
import gzip
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
import time
import math
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from google.protobuf.json_format import MessageToDict
from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import ExportLogsServiceRequest
from .telemetry import LOG

MAX_BODY = 2 * 1024 * 1024


def attributes(items):
    allowed = {"event.name", "event_name", "model", "conversation.id", "conversation_id", "session_id",
               "event.kind", "event_kind", "kind", "response_id", "response.id", "input_token_count",
               "cached_token_count", "output_token_count", "reasoning_token_count", "total_token_count",
               "input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens", "total_tokens"}
    result = {}
    for item in items:
        key = item.get("key")
        if key in allowed:
            value = item.get("value", {})
            scalar = next((value[k] for k in ("stringValue", "intValue", "doubleValue") if k in value), None)
            if scalar is not None:
                result[key] = scalar
    return result


def ingest_logs(document, store):
    accepted = 0
    for resource in document.get("resourceLogs", []):
        common = attributes(resource.get("resource", {}).get("attributes", []))
        for scope in resource.get("scopeLogs", []):
            for record in scope.get("logRecords", []):
                a = common | attributes(record.get("attributes", []))
                # Some exporters put structured attributes in a kvlist body.
                a.update(attributes(record.get("body", {}).get("kvlistValue", {}).get("values", [])))
                name = record.get("eventName") or a.get("event.name") or a.get("event_name")
                if name not in ("codex.sse_event", "codex.websocket_event"):
                    continue
                kind = a.get("event.kind") or a.get("event_kind") or a.get("kind")
                if kind != "response.completed":
                    continue
                session = a.get("conversation.id") or a.get("conversation_id") or a.get("session_id")
                model = a.get("model")
                if not isinstance(session, str) or not isinstance(model, str):
                    continue  # No safe reconciliation key; rollout remains available.
                values = {}
                aliases = {"input_tokens": "input_token_count", "cached_input_tokens": "cached_token_count",
                           "output_tokens": "output_token_count", "reasoning_output_tokens": "reasoning_token_count",
                           "total_tokens": "total_token_count"}
                try:
                    for key, alias in aliases.items():
                        raw = a.get(key, a.get(alias))
                        values[key] = max(0, int(raw)) if raw is not None else None
                    if values["total_tokens"] is None and values["input_tokens"] is not None and values["output_tokens"] is not None:
                        values["total_tokens"] = values["input_tokens"] + values["output_tokens"]
                    stamp = record.get("timeUnixNano") or record.get("observedTimeUnixNano")
                    if not stamp or values["total_tokens"] is None:
                        continue
                    when = int(stamp) / 1e9
                except (ValueError, TypeError, OverflowError):
                    continue
                identity = a.get("response.id") or a.get("response_id") or str(stamp)
                identity = hashlib.sha256(json.dumps([session, model, identity, values], sort_keys=True).encode()).hexdigest()
                store.usage(id="otel:" + identity, source="otel", session_id=session[:160], model=model,
                            started=when, **values)
                accepted += 1
    return accepted


def make_receiver(store, port, view=None, health=None):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(3)

        def log_message(self, *args):
            pass  # Never log request bodies, URLs or headers.

        def local_request(self):
            actual_port = self.server.server_address[1]
            return self.headers.get('Host') in (f'127.0.0.1:{actual_port}', f'localhost:{actual_port}')

        def reply(self, content, content_type='application/json', status=200):
            if not isinstance(content, bytes):
                content = json.dumps(content, allow_nan=False).encode()
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            if not view:
                self.send_error(404)
                return
            configured = getattr(getattr(view, 'config', None), 'monitor_origins', [])
            host = self.headers.get('Host', '')
            remote_origin = next((origin for origin in configured if urlsplit(origin).netloc == host), None)
            expected = remote_origin or ('http://' + host if self.local_request() else None)
            if (not expected or self.headers.get('Sec-Fetch-Site') not in (None, 'none', 'same-origin')
                or self.headers.get('Origin') not in (None, expected)):
                self.send_error(403)
                return
            url = urlsplit(self.path)
            assets = {'/': ('index.html', 'text/html; charset=utf-8'),
                      '/monitor.js': ('monitor.js', 'text/javascript; charset=utf-8'),
                      '/monitor.css': ('monitor.css', 'text/css; charset=utf-8')}
            if url.path in assets:
                name, mime = assets[url.path]
                self.reply((Path(__file__).parent / 'monitor_assets' / name).read_bytes(), mime)
                return
            if url.path == '/healthz':
                self.reply(health() if health else {'status':'running'})
                return
            if url.path == '/api/stack':
                from .stack.status import read_status
                self.reply(read_status(getattr(getattr(view, 'config', None), 'stack_state', None)))
                return
            if url.path not in ('/api/overview', '/api/tasks', '/api/usage') and not url.path.startswith('/api/tasks/'):
                self.send_error(404)
                return
            try:
                query = parse_qs(url.query, max_num_fields=8)
                if set(query) - {'project','state','offset','limit','since','until'} or any(len(v) != 1 for v in query.values()):
                    raise ValueError('Unknown or repeated parameter')
                args = {k:v[0] for k,v in query.items()}
                for key, low, high in (('offset',0,100000), ('limit',1,200)):
                    if key in args:
                        args[key] = int(args[key])
                        if not low <= args[key] <= high:
                            raise ValueError('Pagination outside bounds')
                for key in ('since','until'):
                    if key in args:
                        args[key] = float(args[key])
                        if not math.isfinite(args[key]) or args[key] < 0:
                            raise ValueError('Invalid timestamp')
                if args.get('since',0) > args.get('until',time.time()):
                    raise ValueError('Invalid date range')
                if url.path.startswith('/api/tasks/'):
                    args['task_id'] = url.path.removeprefix('/api/tasks/')
                result = view.snapshot(**args)
                if 'task_id' in args and not result['tasks']:
                    self.send_error(404)
                    return
                self.reply(result)
            except ValueError:
                self.reply({'error':'Invalid query parameters'}, status=400)
            except Exception:
                LOG.exception('monitor_read_failed')
                self.reply({'error':'Monitor data unavailable; inspect local logs'}, status=503)

        def do_POST(self):
            if not self.local_request() or self.headers.get('Tailscale-User-Login') or self.headers.get('X-Forwarded-For'):
                self.send_error(403)
                return
            if self.path != "/v1/logs":
                self.send_error(404)
                return
            if self.headers.get("Origin") or self.headers.get("Transfer-Encoding"):
                self.send_error(403)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_BODY:
                    raise ValueError()
                raw = self.rfile.read(length)
                encoding = self.headers.get("Content-Encoding", "identity")
                if encoding == "gzip":
                    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as zipped:
                        raw = zipped.read(MAX_BODY + 1)
                elif encoding != "identity":
                    raise ValueError()
                if len(raw) > MAX_BODY:
                    raise ValueError()
                content_type = self.headers.get("Content-Type", "").split(";")[0]
                if content_type == "application/x-protobuf":
                    request = ExportLogsServiceRequest()
                    request.ParseFromString(raw)
                    document = MessageToDict(request)
                    reply = b""
                elif content_type == "application/json":
                    document = json.loads(raw)
                    reply = b"{}"
                else:
                    raise ValueError()
                accepted = ingest_logs(document, store)
                if accepted:
                    LOG.info("codex_otel accepted_records=%d", accepted)
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(reply)))
                self.end_headers()
                self.wfile.write(reply)
            except RuntimeError:
                self.send_error(503, 'Telemetry capacity unavailable')
            except Exception:
                # Untrusted HTTP payload; deliberately omit exception details.
                self.send_error(400, "Invalid telemetry payload")

    server = HTTPServer(("127.0.0.1", port), Handler)
    return server
