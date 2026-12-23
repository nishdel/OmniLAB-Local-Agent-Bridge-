"""Allowlisted Markdown snapshots and drift receipts; never invokes a model.

Derived snapshots are immutable generations. A failed scan does not replace the
last complete generation. Consumers must pin the returned generation, never a
directory being modified by a concurrent scan. No original document is changed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
import subprocess
import tempfile
from datetime import datetime, timezone
from contextlib import contextmanager


DENIED_PARTS = {".git", ".env", ".codex", ".aws", "private", "secrets", "sessions", "rollouts", "node_modules"}
SECRET = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|"
    r"\b(?:sk-[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|gh[pousr]_[A-Za-z0-9]{25,})\b|"
    r"(?im:^\s*(?:api[_-]?key|access[_-]?token|password|secret)\s*[:=]\s*[\"']?[^\s\"'<]{8,})"
)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(content):
    return hashlib.sha256(content).hexdigest()


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
            json.dump(data, out, ensure_ascii=False, indent=2)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


@contextmanager
def source_lock(state, source_id):
    """SQLite locks are released on process death; no stale PID-file deletion."""
    state.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(state / f"{source_id}.lock.sqlite3", timeout=0)
    try:
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("CREATE TABLE IF NOT EXISTS lease (id INTEGER PRIMARY KEY)")
        db.execute("BEGIN IMMEDIATE")
        yield
    finally:
        db.rollback()
        db.close()


def confined(root, relative):
    rel = PurePosixPath(relative.replace("\\", "/"))
    if rel.is_absolute() or any(p in {"..", ""} or ":" in p for p in rel.parts):
        raise ValueError("Unsafe relative path")
    if any(p.lower() in DENIED_PARTS or p.lower().startswith(".env") for p in rel.parts):
        raise ValueError("Excluded path")
    path = root.joinpath(*rel.parts)
    # Resolve every parent, including non-existing leaf, and reject junctions.
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Source escaped its registered root")
    current = path
    while current != root:
        if current.is_symlink() or (hasattr(current, "is_junction") and current.is_junction()):
            raise ValueError("Links and junctions are not approved document sources")
        current = current.parent
    return path


def scan(source):
    root = Path(source["root"])
    if not root.is_dir():
        raise OSError("Registered root unavailable")
    sentinel = confined(root, source["sentinel"])
    if not sentinel.is_file() or not sentinel.stat().st_size:
        raise OSError("Source sentinel unavailable or empty")
    for relative in source.get("required_directories", []):
        if not confined(root, relative).is_dir():
            raise OSError("Required source directory unavailable")
    paths = set(source["files"])
    # New files only auto-enter explicitly approved directories, never a repo crawl.
    for directory in source.get("directories", []):
        folder = confined(root, directory)
        if not folder.is_dir():
            raise OSError("Approved document directory unavailable")
        for parent, dirs, files in os.walk(folder, followlinks=False, onerror=lambda e: (_ for _ in ()).throw(e)):
            dirs[:] = [d for d in dirs if d.lower() not in DENIED_PARTS and not d.startswith(".")]
            for filename in files:
                if filename.endswith(".md"):
                    paths.add((Path(parent) / filename).relative_to(root).as_posix())
    documents, excluded = {}, []
    for relative in sorted(paths):
        path = confined(root, relative)
        if path.suffix.lower() != ".md":
            raise ValueError("Only Markdown is approved")
        if not path.exists():
            # Root + sentinel were checked. A deleted explicit file is a deletion.
            continue
        before = path.stat()
        if not path.is_file() or before.st_size > 512 * 1024:
            raise ValueError("Document is not a bounded regular file")
        raw = path.read_bytes()
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise OSError("Source changed during scan; retry later")
        text = raw.decode("utf-8-sig")
        if SECRET.search(text):
            excluded.append({"path": relative, "reason": "secret-pattern quarantine; content not logged"})
            continue
        documents[relative] = {"raw": raw, "sha256": digest(raw), "mtime_ns": after.st_mtime_ns}
    if not documents:
        raise OSError("Empty source scan requires explicit operator review")
    return documents, excluded


def source_revision(source):
    root = str(Path(source["root"]).resolve())
    command = ["git", "-c", "safe.directory=" + root.replace("\\", "/"), "-C", root]
    result = subprocess.run(command + ["rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
    if result.returncode:
        return "unversioned working files; use per-file hashes"
    dirty = subprocess.run(command + ["status", "--porcelain=v1", "--untracked-files=no"], capture_output=True, text=True, timeout=10)
    return result.stdout.strip() + (" + working-tree changes" if dirty.stdout.strip() else " (tracked tree clean)")


def wiki_status(source):
    """Read native receipts and cited file hashes; never regenerate or edit them."""
    root = Path(source['root'])
    last = confined(root, 'openwiki/.last-update.json')
    if not last.exists():
        return source.get('wiki_regeneration', 'not_run')
    try:
        receipt = json.loads(last.read_text(encoding='utf-8'))
        checked, stale, unknown = 0, 0, 0
        for item in confined(root, 'openwiki/.claims').rglob('*.json'):
            item = confined(root, item.relative_to(root).as_posix())
            if item.stat().st_size > 128 * 1024 or checked > 2000:
                raise ValueError('Claim metadata limit')
            for claim in json.loads(item.read_text(encoding='utf-8')).get('claims', []):
                for evidence in claim.get('evidence', []):
                    resource, version = evidence.get('resource', ''), evidence.get('version', '')
                    if not resource.startswith('repo://') or not version.startswith('repo-file-v1:sha256:'):
                        unknown += 1
                        continue
                    file = confined(root, resource[7:].split('#')[0])
                    checked += 1
                    if not file.is_file() or file.stat().st_size > 2 * 1024 * 1024 or digest(file.read_bytes()) != version.split(':')[-1]:
                        stale += 1
        state = 'STALE — explicit update queued' if stale else receipt.get('status', 'unknown').upper()
        return f"{state}; last native generation {receipt.get('updatedAt', 'unknown')}; {stale}/{checked} cited files changed; {unknown} unsupported evidence checks"
    except (OSError, ValueError, KeyError):
        return 'UNAVAILABLE — native generation receipt/evidence could not be checked'


def stage(source, state):
    state = Path(state)
    source_id = source["id"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", source_id):
        raise ValueError("Invalid source ID")
    with source_lock(state, source_id):
        pointer = state / f"{source_id}.json"
        old = json.loads(pointer.read_text(encoding="utf-8")) if pointer.exists() else {}
        try:
            docs, excluded = scan(source)
            hashes = {k: v["sha256"] for k, v in docs.items()}
            identity = digest(json.dumps(hashes, sort_keys=True).encode())
            prior = old.get("documents", {})
            delta = {
                "added": sorted(hashes.keys() - prior.keys()),
                "changed": sorted(k for k in hashes.keys() & prior.keys() if hashes[k] != prior[k]),
                "deleted": sorted(prior.keys() - hashes.keys()),
                "unchanged": sum(hashes[k] == prior[k] for k in hashes.keys() & prior.keys()),
            }
            generation = state / "snapshots" / source_id / identity
            if not (generation / "manifest.json").exists():
                size = sum(p.stat().st_size for p in (state / "snapshots").rglob("*") if p.is_file()) if (state / "snapshots").exists() else 0
                if size + sum(len(d["raw"]) for d in docs.values()) > 256 * 1024 * 1024:
                    raise OSError("Derived snapshot capacity reached; keep originals and request cache review")
                generation.mkdir(parents=True, exist_ok=True)
                for rel, doc in docs.items():
                    dest = generation / "docs" / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(doc["raw"])
                # Re-read all originals before publishing to detect common write races.
                confirm, quarantine = scan(source)
                if {k: v["sha256"] for k, v in confirm.items()} != hashes or quarantine != excluded:
                    raise OSError("Source drifted during snapshot; checkpoint unchanged")
                atomic_json(generation / "manifest.json", {"documents": hashes, "created_at": now()})
            for rel, expected in hashes.items():
                if digest((generation / "docs" / rel).read_bytes()) != expected:
                    raise OSError("Derived snapshot hash mismatch; rebuild requires review")
            receipt = {
                "id": source_id, "status": "staged", "last_scan": now(), "last_successful_scan": now(),
                "generation": str(generation.resolve()), "generation_hash": identity,
                "documents": hashes, "delta": delta, "quarantined": excluded,
                "source_revision": source.get("revision") or source_revision(source),
                "wiki_regeneration": wiki_status(source),
                "indexing": old.get("indexing", {"status": "not_configured"}),
                "cloud_clients": source.get("cloud_clients", []),
                "excluded_files": source.get("excluded_files", {}),
            }
            if old.get("generation_hash") != identity:
                receipt["indexing"] = {"status": "pending", "generation_hash": identity}
            atomic_json(pointer, receipt)
            return receipt
        except Exception as error:
            # Do not include exception text: it may contain secret source content.
            receipt = {**old, "id": source_id, "status": "unavailable", "last_scan": now(),
                       "error": type(error).__name__, "reason": "Scan failed; retained last complete snapshot; no mirror deletion allowed"}
            atomic_json(pointer, receipt)
            return receipt


def require_scope(source, client):
    if client not in source.get("clients", []):
        raise PermissionError("Collection is not approved for this client")
    if client.startswith("cloud-") and client not in source.get("cloud_clients", []):
        raise PermissionError("External disclosure is not approved")


def lookup(source, receipt, query, client, limit=5):
    require_scope(source, client)
    if receipt.get("status") != "staged":
        raise OSError("Source unavailable; stale retrieval requires an explicit operator decision")
    tokens = set(re.findall(r"[\w:.-]+", query.casefold()))
    results = []
    for rel, expected in receipt["documents"].items():
        raw = (Path(receipt["generation"]) / "docs" / rel).read_bytes()
        if digest(raw) != expected:
            raise OSError("Snapshot changed")
        section = "Introduction"
        for paragraph in re.split(r"\n\s*\n", raw.decode("utf-8-sig")):
            if paragraph.startswith("#"):
                section = paragraph.splitlines()[0].lstrip("# ")
            score = sum(1 for token in tokens if token in paragraph.casefold())
            if score:
                results.append({"path": rel, "section": section, "score": score,
                                "excerpt": paragraph[:1800], "sha256": expected,
                                "source_revision": receipt.get("source_revision"),
                                "scanned_at": receipt["last_successful_scan"]})
    return sorted(results, key=lambda row: (-row["score"], row["path"]))[:max(1, min(limit, 8))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["scan", "status", "lookup"])
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--source")
    parser.add_argument("--client", default="owner")
    parser.add_argument("--query", default="")
    args = parser.parse_args()
    sources = json.loads(args.registry.read_text(encoding="utf-8-sig"))["sources"]
    if args.source:
        sources = [s for s in sources if s["id"] == args.source]
        if not sources:
            parser.error("Unregistered source")
    output = []
    for source in sources:
        require_scope(source, args.client)
        if args.action == "scan":
            receipt = stage(source, args.state)
        else:
            file = args.state / f'{source["id"]}.json'
            receipt = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {"status": "not_scanned"}
        if args.action == "lookup":
            output.extend(lookup(source, receipt, args.query, args.client))
        else:
            output.append({k: v for k, v in receipt.items() if k not in {"documents", "generation"}})
    print(json.dumps(output, indent=2))
    if any(row.get("status") == "unavailable" for row in output):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
