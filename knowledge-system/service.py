"""Loopback documentation viewer and cheap allowlisted file watcher only.

This service does not start OpenWiki generation, oikb, embeddings, or inference.
Its status explicitly distinguishes staging from unconfigured downstream work.
"""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import threading
import time
import uuid

from catalog import atomic_json, digest, now, source_lock, stage


class Handler(SimpleHTTPRequestHandler):
    # Windows registry MIME mappings may label .js text/plain. With nosniff that
    # correctly prevents execution, so use explicit web asset types here.
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "application/javascript", ".mjs": "application/javascript",
                      ".css": "text/css", ".json": "application/json", ".html": "text/html"}

    def do_GET(self):
        if self.headers.get("Host", "") not in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}:
            self.send_error(403)
            return
        return super().do_GET()

    def do_HEAD(self):
        if self.headers.get("Host", "") not in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}:
            self.send_error(403)
            return
        return super().do_HEAD()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        super().end_headers()

    def log_message(self, format, *args):
        pass  # No URLs, queries, source excerpts or personal data in request logs.

    def list_directory(self, path):
        self.send_error(404)
        return None


def stop_requested(stop_file, owner):
    try:
        return json.loads(stop_file.read_text(encoding="utf-8")).get("owner") == owner
    except (OSError, ValueError, AttributeError):
        # An interrupted/foreign marker must never stop this worker.
        return False


def serve(config_path):
    config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    base = config_path.parent
    registry = Path(config["registry"])
    state = base / "state"
    view = base / "viewer"
    status_path = base / "service-status.json"
    stop_file = base / "stop.json"
    owner = uuid.uuid4().hex
    interval = max(2, min(60, int(config.get("interval_seconds", 30))))
    with source_lock(base, "viewer-service"):
        httpd = ThreadingHTTPServer(("127.0.0.1", int(config.get("port", 4371))), partial(Handler, directory=str(view)))
        server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        server_thread.start()
        atomic_json(status_path, {"owner": owner, "pid": os.getpid(), "started": now(), "status": "starting"})
        signature = None
        try:
            while True:
                try:
                    if stop_requested(stop_file, owner):
                        break
                    sources = json.loads(registry.read_text(encoding="utf-8-sig"))["sources"]
                    receipts = [stage(source, state) for source in sources]
                    change = digest(json.dumps([(r["id"], r["status"], r.get("generation_hash"), r.get("source_revision"), r.get("indexing"), r.get("wiki_regeneration")) for r in receipts]).encode())
                    if change != signature:
                        env = {**os.environ, "MARKED_MODULE": config["marked_module"], "MERMAID_ASSET": config["mermaid_asset"],
                               "OPENWIKI_TELEMETRY_DISABLED": "1", "DO_NOT_TRACK": "1", "LANGSMITH_TRACING": "false", "LANGCHAIN_TRACING_V2": "false"}
                        child = subprocess.Popen([config["node"], str(Path(__file__).with_name("build-viewer.mjs")), str(registry), str(state), str(view)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        deadline = time.monotonic() + 45
                        try:
                            while child.poll() is None:
                                if stop_requested(stop_file, owner):
                                    return
                                if time.monotonic() >= deadline:
                                    raise TimeoutError("Viewer build timed out")
                                time.sleep(0.1)
                            if child.returncode:
                                raise RuntimeError("Viewer build failed")
                        finally:
                            if child.poll() is None:
                                child.terminate()  # Only this worker's own renderer.
                            child.wait(timeout=5)
                        signature = change
                    atomic_json(status_path, {"owner": owner, "pid": os.getpid(), "updated": now(), "status": "running", "last_staging": now(),
                        "interval_seconds": interval, "sources": [{"id": r["id"], "status": r["status"]} for r in receipts],
                        "openwiki": "see per-source wiki_regeneration", "openwebui_sync": "see sync-status.json", "memory_extraction": "see private Open WebUI controls", "model_calls": 0})
                except Exception as error:
                    atomic_json(status_path, {"owner": owner, "pid": os.getpid(), "updated": now(), "status": "error", "error": type(error).__name__,
                                             "reason": "Worker failed; no inference or downstream deletion was attempted"})
                for _ in range(interval):
                    if stop_requested(stop_file, owner):
                        return
                    time.sleep(1)
        finally:
            httpd.shutdown()
            httpd.server_close()
            atomic_json(status_path, {"owner": owner, "pid": os.getpid(), "updated": now(), "status": "stopped"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "stop", "status"])
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "run":
        serve(args.config.resolve())
        return
    status_file = args.config.resolve().parent / "service-status.json"
    state = json.loads(status_file.read_text(encoding="utf-8")) if status_file.exists() else {"status": "not_started"}
    if args.action == "stop" and state.get("owner"):
        atomic_json(status_file.with_name("stop.json"), {"owner": state["owner"]})
        print("Stop requested for this viewer owner only; no other service was stopped.")
    else:
        print(json.dumps(state, indent=2))


if __name__ == "__main__":
    main()
