"""Small client shared by native adapters. Credentials never enter tool results."""
import json
from pathlib import Path
import urllib.request
from urllib.parse import urlsplit


class Client:
    def __init__(self, path, session):
        self.cfg = json.loads(Path(path).read_text(encoding="utf-8"))
        self.session = session
        endpoint = urlsplit(self.cfg["endpoint"])
        if endpoint.scheme != "http" or endpoint.hostname not in {"127.0.0.1", "localhost", "host.docker.internal"} or endpoint.port != 4372:
            raise ValueError("Only the scoped local task service is allowed")
        if endpoint.path not in {"", "/"} or endpoint.query or endpoint.fragment or endpoint.username:
            raise ValueError("Invalid task service address")
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def call(self, action, **args):
        request = urllib.request.Request(self.cfg["endpoint"].rstrip("/") + "/v1/actions",
            json.dumps({"session": self.session, "action": action, "args": args}).encode(),
            {"Authorization": "Bearer " + self.cfg["token"], "Content-Type": "application/json"}, method="POST")
        with self.opener.open(request, timeout=60) as response:
            return json.loads(response.read(1000000))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise PermissionError("Credential forwarding is prohibited")
