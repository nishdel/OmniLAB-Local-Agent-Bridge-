"""Real child-process/HTTP checks using disposable Markdown, no inference."""
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest


HERE = Path(__file__).parent


def eventually(fn, timeout=15):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            value = fn()
            if value:
                return value
        except (OSError, json.JSONDecodeError, KeyError):
            pass
        time.sleep(.15)
    raise AssertionError("Timed out waiting for real service state")


def test_watch_restart_host_boundary_and_missing_source(tmp_path):
    installed = HERE / ".local/runtime.json"
    if not installed.exists():
        pytest.skip("Set up pinned viewer runtime before running its process test")
    config = json.loads(installed.read_text())
    source = tmp_path / "fixture"
    source.mkdir()
    (source / "README.md").write_text("# Disposable fixture\n\nMarker: evidence-one.\n")
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps({"sources": [{"id": "fixture", "title": "Disposable", "root": str(source),
        "sentinel": "README.md", "files": ["README.md"], "clients": ["owner"], "viewer": True, "revision": "fixture-1"}]}))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    runtime = tmp_path / "runtime.json"
    config.update(registry=str(registry), port=port, interval_seconds=2)
    runtime.write_text(json.dumps(config))
    status_file = tmp_path / "service-status.json"
    url = f"http://127.0.0.1:{port}"

    def state():
        return json.loads(status_file.read_text())

    def request(name):
        return urllib.request.urlopen(url + "/" + name, timeout=2)

    proc = subprocess.Popen([sys.executable, str(HERE / "service.py"), "run", "--config", str(runtime)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        eventually(lambda: state()["status"] == "running")
        with request("viewer.js") as response:
            assert response.headers["Content-Type"] == "application/javascript"
        with request("pages.json") as response:
            assert response.headers["Cache-Control"] == "no-store"
            assert "connect-src 'self'" in response.headers["Content-Security-Policy"]
            assert "evidence-one" in response.read().decode()
        bad_host = urllib.request.Request(url + "/pages.json", headers={"Host": "attacker.invalid"})
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(bad_host, timeout=2)
        assert e.value.code == 403
        bad_host.method = "HEAD"
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(bad_host, timeout=2)
        assert e.value.code == 403
        (tmp_path / "stop.json").write_text("{interrupted marker")
        (source / "README.md").write_text("# Disposable fixture\n\nMarker: evidence-two.\n")

        def changed():
            with request("pages.json") as response:
                return "evidence-two" in response.read().decode()

        eventually(changed)
        pointer = tmp_path / "state/fixture.json"
        before = json.loads(pointer.read_text())["generation_hash"]
        (source / "README.md").rename(source / "README.unavailable")
        eventually(lambda: json.loads(pointer.read_text())["status"] == "unavailable")
        assert json.loads(pointer.read_text())["generation_hash"] == before
        (source / "README.unavailable").rename(source / "README.md")
        eventually(lambda: json.loads(pointer.read_text())["status"] == "staged")
        (tmp_path / "stop.json").write_text(json.dumps({"owner": state()["owner"]}))
        proc.wait(timeout=6)
        assert proc.returncode == 0
        assert state()["status"] == "stopped"
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=5)
    # Restart does not require deleting a stale lease or replaying inference.
    second = subprocess.Popen([sys.executable, str(HERE / "service.py"), "run", "--config", str(runtime)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        # Windows venv redirector PID can differ from the actual interpreter.
        eventually(lambda: state()["status"] == "running" and state()["owner"] != json.loads((tmp_path / "stop.json").read_text())["owner"])
        assert json.loads((tmp_path / "state/fixture.json").read_text())["delta"]["unchanged"] == 1
        assert state()["model_calls"] == 0
        (tmp_path / "stop.json").write_text(json.dumps({"owner": state()["owner"]}))
        second.wait(timeout=6)
    finally:
        if second.poll() is None:
            (tmp_path / "stop.json").write_text(json.dumps({"owner": state()["owner"]}))
            try:
                second.wait(timeout=6)
            except subprocess.TimeoutExpired:
                second.terminate()
                second.wait(timeout=5)
