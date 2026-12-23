"""Owned local synchronization worker. No inference or agent subprocesses.

Only approved immutable Markdown snapshots cross into Docker. Private chat data
stays in its existing volume; the host receives counts and status only.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import secrets
import sqlite3
import subprocess
import time
import urllib.request

import psutil
from catalog import atomic_json, now, source_lock, stage

ROOT = Path(__file__).resolve().parent
STATE = ROOT / ".local"
CONTAINER_ROOT = "/app/backend/data/local-knowledge"


def docker(*args, timeout=180):
    result = subprocess.run(["docker", *args], capture_output=True, timeout=timeout)
    if result.returncode:
        detail = "Docker operation failed; private output withheld"
        for line in result.stderr.decode('utf-8', errors='replace').splitlines():
            try:
                metadata = json.loads(line)
                if metadata.get('status') == 'error':
                    detail = 'Native adapter: ' + str(metadata.get('kind', 'unknown'))
            except (ValueError, AttributeError):
                pass
        raise RuntimeError(detail)
    return result.stdout.decode("utf-8")


def admission():
    free = psutil.virtual_memory().available / (1024 ** 3)
    if free < 8:
        return {"allowed": False, "reason": "less than 8 GiB available RAM", "available_gib": round(free, 2)}
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open("http://127.0.0.1:11434/api/ps", timeout=3) as response:
            models = json.load(response).get("models", [])
        if models:
            return {"allowed": False, "reason": "an inference model is loaded; defer indexing", "available_gib": round(free, 2)}
    except Exception:
        return {"allowed": False, "reason": "inference admission unavailable", "available_gib": round(free, 2)}
    return {"allowed": True, "available_gib": round(free, 2)}


def retry_gate(prior, generation, manual=False):
    if manual or prior.get('generation') != generation:
        return {'attempts': 0, 'allowed': True}
    attempts = prior.get('attempts', 0)
    if attempts >= 3:
        return {'attempts': attempts, 'allowed': False, 'reason': 'Three automatic attempts failed; inspect error and run sync-once after stopping the worker'}
    if prior.get('retry_after', 0) > time.time():
        return {'attempts': attempts, 'allowed': False, 'reason': 'Bounded retry backoff'}
    return {'attempts': attempts, 'allowed': True}


def cycle(owner, manual=False):
    registry = json.loads((STATE / "registry.json").read_text(encoding="utf-8"))
    receipts = [stage(source, STATE / "state") for source in registry["sources"]]
    gate = admission()
    status = {"checked_at": now(), "admission": gate, "sources": []}
    # This lease also tells the in-container retrieval filter whether the source
    # was successfully scanned recently. A failed scan never authorizes cleanup.
    lease = {"scanned_at": time.time(), "sources": {r["id"]: {
        "status": r["status"], "generation": r.get("generation_hash"),
        "revision": r.get("source_revision"), "scanned_at": r.get("last_successful_scan"),
        "wiki_status": r.get("wiki_regeneration", "not_run")
    } for r in receipts}}
    atomic_json(STATE / "source-lease.json", lease)
    docker("cp", str(STATE / "source-lease.json"), "open-webui:" + CONTAINER_ROOT + "/source-lease.json")
    # Metadata extraction is cheap, has no embeddings/LLM dependency and does not
    # return transcripts. It must keep working while indexing is deferred.
    try:
        status["memory"] = json.loads(docker("exec", "open-webui", "python", CONTAINER_ROOT + "/knowledge_memory.py", "scan"))
    except Exception as error:
        status["memory"] = {"status": "error", "kind": type(error).__name__}
    for receipt in receipts:
        stop = STATE / 'sync-stop.json'
        if stop.exists() and json.loads(stop.read_text(encoding="utf-8")).get('nonce') == owner:
            status['status'] = 'stopping'
            break
        item = {"source": receipt["id"], "status": receipt["status"]}
        checkpoint = STATE / "sync-checkpoints" / (receipt["id"] + ".json")
        previous = json.loads(checkpoint.read_text(encoding="utf-8")) if checkpoint.exists() else {}
        failure_path = STATE / 'sync-failures' / (receipt['id'] + '.json')
        prior_failure = json.loads(failure_path.read_text(encoding='utf-8')) if failure_path.exists() else {}
        retry = retry_gate(prior_failure, receipt.get('generation_hash'), manual)
        if receipt["status"] != "staged":
            item["reason"] = "unavailable source; prior index retained and retrieval disabled"
        elif previous.get("generation") == receipt["generation_hash"]:
            item.update(status="indexed", generation=receipt["generation_hash"], changed=False)
        elif not retry['allowed']:
            item.update(status='blocked' if retry['attempts'] >= 3 else 'deferred', reason=retry['reason'])
        elif not gate["allowed"]:
            item.update(status="deferred", reason=gate["reason"])
        else:
            # Recheck before EACH source, not only at the start of a long cycle.
            gate = admission()
            if not gate["allowed"]:
                item.update(status="deferred", reason=gate["reason"])
            else:
                try:
                    destination = CONTAINER_ROOT + "/snapshots/" + receipt["id"]
                    docker("exec", "open-webui", "mkdir", "-p", destination)
                    docker("cp", receipt["generation"], "open-webui:" + destination + "/")
                    proof = json.loads(docker("exec", "open-webui", "python", CONTAINER_ROOT + "/openwebui_admin.py",
                                             "sync", "--source", receipt["id"], "--generation", receipt["generation_hash"], "--owner", owner, timeout=360))
                    atomic_json(checkpoint, proof)
                    atomic_json(failure_path, {'generation': receipt['generation_hash'], 'attempts': 0})
                    item.update(proof, changed=True)
                except Exception as error:
                    item.update(status="error", kind=type(error).__name__, reason=str(error) if isinstance(error, RuntimeError) else 'Bounded operation failed')
                    attempts = retry['attempts'] + 1
                    atomic_json(failure_path, {'generation': receipt['generation_hash'], 'attempts': attempts,
                                              'retry_after': time.time() + min(300, 30 * 2 ** attempts), 'kind': item['kind']})
        status["sources"].append(item)
        with source_lock(STATE / "state", receipt["id"]):
            pointer = STATE / "state" / (receipt["id"] + ".json")
            current = json.loads(pointer.read_text(encoding="utf-8"))
            if current.get("generation_hash") == receipt.get("generation_hash"):
                current["indexing"] = item
                atomic_json(pointer, current)
        atomic_json(STATE / "sync-status.json", status)
    docker("cp", str(STATE / "sync-status.json"), "open-webui:" + CONTAINER_ROOT + "/worker-status.json")
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "once", "stop", "status", "ready"])
    args = parser.parse_args()
    owner = STATE / "sync-owner.json"
    stop = STATE / "sync-stop.json"
    if args.action == 'ready':
        deadline = time.monotonic() + 15
        while True:
            try:
                with source_lock(STATE, 'sync-worker'):
                    print('{"status":"ready"}')
                    return
            except sqlite3.OperationalError:
                stopping = owner.exists() and stop.exists() and json.loads(owner.read_text(encoding='utf-8'))['nonce'] == json.loads(stop.read_text(encoding='utf-8')).get('nonce')
                if not stopping:
                    print('{"status":"running"}')
                    return
                if time.monotonic() >= deadline:
                    raise TimeoutError('Previous owned sync is still stopping; retry after it exits')
                time.sleep(.2)
    if args.action == "status":
        status = json.loads((STATE / 'sync-status.json').read_text(encoding='utf-8')) if (STATE / 'sync-status.json').exists() else {'status':'not_started'}
        try:
            process = psutil.Process(json.loads(owner.read_text(encoding='utf-8'))['pid'])
            status['worker_running'] = any(str(Path(__file__).resolve()).casefold() == arg.casefold() for arg in process.cmdline())
        except (OSError, ValueError, psutil.Error):
            status['worker_running'] = False
        print(json.dumps(status))
        return
    if args.action == "stop":
        if owner.exists():
            atomic_json(stop, {"nonce": json.loads(owner.read_text(encoding="utf-8"))["nonce"]})
            try:
                docker('cp', str(stop), 'open-webui:' + CONTAINER_ROOT + '/cancel.json', timeout=10)
            except Exception:
                pass  # Local stop still takes effect; native attempt has a deadline.
        return
    with source_lock(STATE, "sync-worker"):
        nonce = secrets.token_hex(24)
        atomic_json(owner, {"nonce": nonce, "pid": psutil.Process().pid, "started_at": now()})
        while True:
            try:
                cycle(nonce, manual=args.action == 'once')
            except Exception as error:
                atomic_json(STATE / "sync-status.json", {"status": "error", "kind": type(error).__name__, "checked_at": now()})
            if args.action == "once":
                break
            for _ in range(30):
                if stop.exists() and json.loads(stop.read_text(encoding="utf-8")).get("nonce") == nonce:
                    return
                time.sleep(1)


if __name__ == "__main__":
    main()
