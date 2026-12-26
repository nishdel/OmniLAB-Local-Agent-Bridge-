"""Loopback-only, authenticated project operations. No shell or approval RPC."""
import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
import sqlite3

from project_tasks import Projects, ORIGINS
from catalog import lookup

ACTIONS = {"projects", "create", "status", "read", "files", "edit", "complete", "diff", "cancel", "choose_fix", "knowledge", "skills", "skill", "outcomes"}


def dispatch(projects, origin, session, action, args, knowledge_state=None, skills_registry=None, outcomes_registry=None):
    if origin not in ORIGINS or action not in ACTIONS or not isinstance(args, dict):
        raise PermissionError("Unsupported operation")
    if action == "projects":
        return projects.list_projects(origin)
    if action == 'outcomes':
        from catalog import stage
        if not outcomes_registry:
            raise PermissionError('Reviewed project outcomes are not configured')
        approved = json.loads(Path(outcomes_registry).read_text(encoding='utf-8'))
        client = {'codex': 'cloud-codex', 'openhands': 'openhands', 'openwebui': 'owner',
                  'odysseus': 'owner', 'opencode': 'local-advisory'}[origin]
        rows = []
        for source in approved['sources']:
            if client not in source.get('clients', []):
                continue
            receipt = stage(source, projects.state / 'outcome-cache')
            rows.extend(lookup(source, receipt, args['query'], client, limit=3))
        return rows[:3]
    if action in {'skills', 'skill'}:
        from skill_registry import resolve
        if not skills_registry:
            raise PermissionError('Shared skill registry is not configured')
        data = json.loads(Path(skills_registry).read_text(encoding='utf-8'))
        if action == 'skills':
            return [{'id': s['id'], 'description': s['description'], 'version': s['version']}
                    for s in data['skills'] if s['status'] == 'reviewed' and origin in s['runtimes']]
        skill, raw = resolve(skills_registry, args['skill_id'], origin)
        return {'id': skill['id'], 'version': skill['version'], 'sha256': skill['sha256'],
                'instructions': raw.decode('utf-8'), 'permissions_granted': False}
    if action == "create":
        return projects.create(origin=origin, session=session, **args)
    if action == "knowledge":
        source = next((s for s in projects.projects() if s["id"] == args["project_id"]), None)
        if not source or not knowledge_state:
            raise PermissionError("Unknown collection")
        receipt = json.loads((Path(knowledge_state) / (source["id"] + ".json")).read_text(encoding="utf-8"))
        client = "cloud-codex" if origin == "codex" else ("openhands" if origin == "openhands" else "owner")
        return lookup(source, receipt, args["query"], client, limit=4)
    if action == "files":
        with projects.transaction(args["task_id"]) as (_, packet, _):
            projects.owner(packet, origin, session)
            prefix = args.get("prefix", "")
            if not isinstance(prefix, str) or len(prefix) > 200:
                raise ValueError("Invalid prefix")
            names = sorted(set(packet["before"]) | set(packet["request"]["permitted_files"]))
            return {"files": [n for n in names if n.startswith(prefix)][:200], "limit": 200}
    return getattr(projects, action)(origin=origin, session=session, **args)


def serve(config):
    cfg = json.loads(Path(config).read_text(encoding="utf-8-sig"))
    projects = Projects(cfg["registry"], cfg["state"])
    # Process-held lock, separate from transactions; stale files are not ownership.
    lease = sqlite3.connect(Path(cfg['state']) / 'service.lock.sqlite3', timeout=0)
    lease.execute('CREATE TABLE IF NOT EXISTS lease(id INTEGER PRIMARY KEY)')
    lease.execute('BEGIN IMMEDIATE')
    stop_file = Path(cfg['state']) / 'stop.json'
    if stop_file.exists():
        stop_file.unlink()  # We hold ownership; no old worker remains to consume it.
    port = cfg.get("port", 4372)
    credentials = cfg["clients"]
    if not all(c["origin"] in ORIGINS and len(c["token"]) >= 32 for c in credentials):
        raise ValueError("Invalid client credentials")
    stop_nonce = cfg["stop_nonce"]
    throttle = threading.BoundedSemaphore(4)

    class Handler(BaseHTTPRequestHandler):
        server_version = "LocalProjectTasks/0.1"

        def log_message(self, *_):
            pass

        def respond(self, value, status=200):
            raw = json.dumps(value, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(raw)

        def host_ok(self):
            return self.headers.get("Host", "") in {f"127.0.0.1:{port}", f"localhost:{port}", f"host.docker.internal:{port}"}

        def do_GET(self):
            if not self.host_ok():
                return self.respond({"error": "Host rejected"}, 403)
            if self.path == "/health":
                return self.respond({"status": "ready", "service": "project-tasks", "version": "0.1.0", "approval_rpc": False, "inference_enabled": False})
            return self.respond({"error": "Not found"}, 404)

        def do_POST(self):
            if not self.host_ok() or self.headers.get("Origin"):
                return self.respond({"error": "Browser cross-origin operations rejected"}, 403)
            auth = self.headers.get("Authorization", "")
            client = next((c for c in credentials if hmac.compare_digest(auth, "Bearer " + c["token"])), None)
            if not client:
                return self.respond({"error": "Unauthorized"}, 401)
            if self.path != "/v1/actions":
                return self.respond({"error": "No approval, integration, or shell endpoint"}, 404)
            if not throttle.acquire(blocking=False):
                return self.respond({"error": "Busy; retry after the current operation"}, 429)
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 600000:
                    raise ValueError("Invalid request size")
                self.connection.settimeout(20)
                body = json.loads(self.rfile.read(length))
                if set(body) != {"session", "action", "args"}:
                    raise ValueError("Invalid request envelope")
                result = dispatch(projects, client["origin"], body["session"], body["action"], body["args"], cfg.get("knowledge_state"), cfg.get('skills_registry'), cfg.get('outcomes_registry'))
                self.respond(result)
            except PermissionError:
                self.respond({"error": "Operation denied by project/task scope"}, 403)
            except (ValueError, KeyError, TypeError, UnicodeError):
                self.respond({"error": "Invalid or stale request; inspect the task and current file hash"}, 409)
            except Exception as error:
                self.respond({"error": "Operation unavailable; originals retained", "type": type(error).__name__}, 503)
            finally:
                throttle.release()

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = False
    from catalog import atomic_json
    import os
    atomic_json(Path(cfg["state"]) / "service.json", {"pid": os.getpid(), "port": port, "started": time.time(), "nonce": stop_nonce})

    def stop_watch():
        stop = Path(cfg["state"]) / "stop.json"
        while True:
            try:
                if stop.exists() and json.loads(stop.read_text(encoding="utf-8")).get("nonce") == stop_nonce:
                    server.shutdown()
                    return
            except (OSError, ValueError):
                pass
            time.sleep(1)
    threading.Thread(target=stop_watch, daemon=True).start()
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()
        lease.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    serve(parser.parse_args().config)
