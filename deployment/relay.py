"""Fixed-destination transports for an Internet-isolated coding container.

No credentials, CONNECT, arbitrary URLs, filesystem access or approval API.
The native gateway authenticates each request and enforces client capabilities.
The separate UI listener proxies only the existing OpenCode server, whose own
authentication remains required. No request can select either upstream host.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import httpx

READ = {'/health', '/v1/models'}
WRITE = {'/v1/actions', '/v1/chat/completions'}
CAPACITY = threading.BoundedSemaphore(4)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def forward(self, method, permitted):
        if self.path not in permitted or self.headers.get('Origin') or self.headers.get('Transfer-Encoding'):
            self.send_error(403); return
        if not CAPACITY.acquire(blocking=False):
            self.send_error(429); return
        started = False
        try:
            self.connection.settimeout(15)
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 <= length <= 256000:
                raise ValueError('Request too large')
            body = self.rfile.read(length) if length else None
            with httpx.Client(trust_env=False, follow_redirects=False, timeout=httpx.Timeout(190, connect=5)) as api:
                with api.stream(method, 'http://host.docker.internal:4373'+self.path, content=body,
                                headers={'Authorization':self.headers.get('Authorization',''), 'Content-Type':'application/json'}) as response:
                    self.send_response(response.status_code)
                    self.send_header('Content-Type',response.headers.get('Content-Type','application/json'))
                    self.send_header('Connection','close'); self.send_header('Cache-Control','no-store')
                    self.end_headers(); self.close_connection=True; started=True
                    for chunk in response.iter_bytes():
                        self.wfile.write(chunk); self.wfile.flush()
        except (ValueError, OSError, httpx.HTTPError):
            if not started: self.send_error(502)
        finally:
            CAPACITY.release()

    def do_GET(self):
        self.forward('GET', READ)

    def do_POST(self):
        self.forward('POST', WRITE)


class UIHandler(BaseHTTPRequestHandler):
    capacity = threading.BoundedSemaphore(8)

    def log_message(self, *_):
        pass

    def forward(self):
        if not self.path.startswith('/') or self.path.startswith('//') or self.headers.get('Transfer-Encoding'):
            self.send_error(403); return
        if not self.capacity.acquire(blocking=False):
            self.send_error(429); return
        started = False
        try:
            self.connection.settimeout(15)
            length = int(self.headers.get('Content-Length','0'))
            if not 0 <= length <= 256000:
                raise ValueError('Request too large')
            headers = {name:self.headers[name] for name in ('Authorization','Content-Type','Accept','Origin') if name in self.headers}
            body = self.rfile.read(length) if length else None
            with httpx.Client(trust_env=False,follow_redirects=False,timeout=httpx.Timeout(190,connect=5)) as api:
                with api.stream(self.command,'http://opencode:4096'+self.path,content=body,headers=headers) as response:
                    self.send_response(response.status_code)
                    for name in ('Content-Type','Location','WWW-Authenticate','Access-Control-Allow-Origin','Access-Control-Allow-Headers','Access-Control-Allow-Methods'):
                        if name in response.headers: self.send_header(name,response.headers[name])
                    self.send_header('Cache-Control','no-store'); self.send_header('Connection','close')
                    self.end_headers(); self.close_connection=True; started=True
                    for chunk in response.iter_bytes():
                        self.wfile.write(chunk); self.wfile.flush()
        except (ValueError,OSError,httpx.HTTPError):
            if not started: self.send_error(502)
        finally:
            self.capacity.release()

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = do_OPTIONS = do_HEAD = forward


if __name__ == '__main__':
    threading.Thread(target=ThreadingHTTPServer(('0.0.0.0',4096),UIHandler).serve_forever,daemon=True).start()
    ThreadingHTTPServer(('0.0.0.0',4373), Handler).serve_forever()
