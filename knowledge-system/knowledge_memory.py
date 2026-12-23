"""Local-only metadata adapter for Open WebUI 0.12.3.

Originals: native chats/messages. Facts: native Memories. This database contains
IDs, hashes, statuses and tombstones, never another editable transcript/fact store.
No embeddings or generative model required. Native UI remains authoritative.
"""
from __future__ import annotations
import argparse
import asyncio
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time

ROOT = Path(os.environ.get("LOCAL_KNOWLEDGE_ROOT", "/app/backend/data/local-knowledge"))
SECRET = re.compile(r"-----BEGIN .*PRIVATE KEY-----|\b(?:sk-[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|gh[pousr]_[A-Za-z0-9]{25,})\b|(?i:password|api[_ -]?key|access[_ -]?token|credential)\s*[:=]")
PRIVATE = re.compile(r"(?i)\b(?:no[- ]memory|do not remember|don't remember|private conversation)\b")


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def visible(message):
    value = message.get("content", "")
    if isinstance(value, list):
        value = "\n".join(x.get("text", "") for x in value if isinstance(x, dict) and x.get("type") in {"text", "output_text"})
    if not isinstance(value, str):
        return ""
    # Never derive from reasoning/output/tool calls. Drop embedded thinking too.
    value = re.sub(r"<(?:think|analysis)>.*?</(?:think|analysis)>", "", value, flags=re.S | re.I)
    value = re.sub(r"<details\b[^>]*>.*?</details>", "", value, flags=re.S | re.I)
    return value.strip()[:16000]


def candidate(text):
    """Only narrow, explicitly asserted low-risk preferences auto-save.

    Questions, quotations, conditional claims and sensitive topics never become
    facts. Other direct remember requests need the user's review in Controls.
    """
    if not text or SECRET.search(text) or "?" in text or "\n" in text:
        return None
    match = re.fullmatch(r"(?i)(?:remember(?: this)?[: ,]+)?(?:actually[, ]+|correction[: ,]+)?(?:my preferred|my favorite|my favourite) (color|colour) is ([a-z -]{2,30})[.!]?", text)
    if match:
        return ("preferred-color", "My preferred color is " + match[2].strip().lower() + ".")
    match = re.fullmatch(r"(?i)(?:remember(?: this)?[: ,]+)?(?:actually[, ]+|correction[: ,]+)?I prefer (brief|concise|detailed) (?:answers|responses)[.!]?", text)
    if match:
        return ("answer-detail", "I prefer " + match[1].lower() + " answers.")
    return None


def allowed_chat(chat):
    if str(chat["id"]).startswith(("temporary:", "local:", "channel:")):
        return False
    data, meta = chat.get("chat", {}), chat.get("meta", {})
    if any(obj.get("temporary") or obj.get("private") or obj.get("no_memory") or obj.get("memory") is False for obj in (data, meta)):
        return False
    messages = data.get("history", {}).get("messages", {})
    # Explicit opt-out applies to the WHOLE conversation, including earlier turns.
    return not any(m.get("role") == "user" and PRIVATE.search(visible(m)) for m in messages.values())


def active_messages(chat):
    history = chat.get("chat", {}).get("history", {})
    messages = history.get("messages", {})
    current = history.get("currentId")
    selected, seen = [], set()
    while current in messages and current not in seen:
        seen.add(current)
        message = {**messages[current], "id": current}
        selected.append(message)
        current = message.get("parentId")
    return list(reversed(selected))


def contains_private_context(chat):
    """Native clones preserve model identities even when adapter IDs change."""
    data = chat.get('chat', {})
    if chat.get('meta', {}).get('local_private_context') or data.get('local_private_context'):
        return True
    identities = list(data.get('models') or [])
    for message in data.get('history', {}).get('messages', {}).values():
        identities.extend([message.get('model'), message.get('modelName')])
    return any(isinstance(value, str) and value.split('.')[0] == 'local_knowledge_controls' for value in identities)


class Engine:
    def __init__(self, root, native):
        self.root, self.native = Path(root), native
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "memory-metadata.sqlite3"
        with self.db() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS messages(user TEXT, chat TEXT, message TEXT, hash TEXT,
              role TEXT, status TEXT, updated REAL, PRIMARY KEY(user,chat,message));
            CREATE TABLE IF NOT EXISTS bindings(user TEXT, key TEXT, memory TEXT, hash TEXT,
              chat TEXT, message TEXT, PRIMARY KEY(user,key));
            CREATE TABLE IF NOT EXISTS suppressed(user TEXT, key TEXT, created REAL, PRIMARY KEY(user,key));
            CREATE TABLE IF NOT EXISTS excluded(user TEXT, chat TEXT, PRIMARY KEY(user,chat));
            CREATE TABLE IF NOT EXISTS private_chats(user TEXT, chat TEXT, PRIMARY KEY(user,chat));
            CREATE TABLE IF NOT EXISTS cursors(user TEXT PRIMARY KEY, updated REAL);
            ''')
        os.chmod(self.path, 0o600)

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    async def reconcile(self, user):
        memories = {m["id"]: m for m in await self.native.memories(user)}
        with self.db() as db:
            for binding in db.execute("SELECT * FROM bindings WHERE user=?", (user,)).fetchall():
                memory = memories.get(binding["memory"])
                if not memory:
                    db.execute("INSERT OR IGNORE INTO suppressed VALUES(?,?,?)", (user, binding["key"], time.time()))
                    db.execute("DELETE FROM bindings WHERE user=? AND key=?", (user, binding["key"]))
                    db.execute("UPDATE messages SET status='suppressed' WHERE user=? AND chat=? AND message=?", (user, binding["chat"], binding["message"]))
                elif sha(memory["content"]) != binding["hash"]:
                    # A native UI correction takes precedence over an old source.
                    db.execute("UPDATE bindings SET hash=? WHERE user=? AND key=?", (sha(memory["content"]), user, binding["key"]))
        return memories

    async def forget(self, user, key):
        with self.db() as db:
            binding = db.execute("SELECT * FROM bindings WHERE user=? AND key=?", (user, key)).fetchone()
            db.execute("INSERT OR IGNORE INTO suppressed VALUES(?,?,?)", (user, key, time.time()))
            db.execute("UPDATE messages SET status='suppressed' WHERE user=? AND status='pending'", (user,)) if key == "*" else None
        if binding:
            await self.native.remove(user, binding["memory"])
            with self.db() as db:
                db.execute("DELETE FROM bindings WHERE user=? AND key=?", (user, key))
                db.execute("UPDATE messages SET status='suppressed' WHERE user=? AND chat=? AND message=?", (user, binding["chat"], binding["message"]))

    async def save(self, user, key, content, chat, message, source_hash, reviewed=False):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM suppressed WHERE user=? AND key IN (?, '*')", (user, key)).fetchone():
                return "suppressed"
            binding = db.execute("SELECT * FROM bindings WHERE user=? AND key=?", (user, key)).fetchone()
            provenance = {"adapter": "local-knowledge/0.1.0", "scope": "personal-local-only", "status": "confirmed-user",
                          "source_chat": chat, "source_message": message, "source_hash": source_hash,
                          "updated_at": time.time(), "reviewed": reviewed, "supersedes_hash": binding["hash"] if binding else None}
            record = await self.native.save(user, binding["memory"] if binding else None, content, "/local-knowledge/" + key, provenance)
            if binding and (binding['chat'], binding['message']) != (chat, message):
                db.execute("UPDATE messages SET status='superseded' WHERE user=? AND chat=? AND message=?", (user, binding['chat'], binding['message']))
            db.execute("INSERT OR REPLACE INTO bindings VALUES(?,?,?,?,?,?)", (user, key, record["id"], sha(content), chat, message))
        return "confirmed"

    async def scan(self, user):
        if self.path.stat().st_size > 64 * 1024 * 1024:
            raise OSError("Metadata capacity reached; native originals retained; operator review required")
        # Serialize with Controls and other scans. sqlite lease releases on crash.
        with self.db() as lease:
            lease.execute("CREATE TABLE IF NOT EXISTS lease(id INTEGER PRIMARY KEY)")
        lock = sqlite3.connect(self.root / "memory-scan.lock.sqlite3", timeout=0)
        lock.execute("CREATE TABLE IF NOT EXISTS lease(id INTEGER PRIMARY KEY)")
        lock.execute("BEGIN IMMEDIATE")
        try:
            await self.reconcile(user)
            chats = await self.native.chats(user)
            seen, eligible = set(), set()
            for chat in chats:
                with self.db() as db:
                    excluded = db.execute("SELECT 1 FROM excluded WHERE user=? AND chat=?", (user, chat["id"])).fetchone()
                if excluded or not allowed_chat(chat):
                    continue
                for message in active_messages(chat):
                    text = visible(message)
                    identity = (chat["id"], message["id"])
                    seen.add(identity)
                    if not text or SECRET.search(text) or message.get("role") not in {"user", "assistant"}:
                        continue
                    eligible.add(identity)
                    digest = sha(text)
                    with self.db() as db:
                        old = db.execute("SELECT * FROM messages WHERE user=? AND chat=? AND message=?", (user, *identity)).fetchone()
                    if old and old["hash"] == digest and old["status"] != "processing":
                        continue
                    with self.db() as db:
                        db.execute("INSERT OR REPLACE INTO messages VALUES(?,?,?,?,?,?,?)", (user, *identity, digest, message["role"], "processing", time.time()))
                    status = "history-only"
                    if message["role"] == "user":
                        fact = candidate(text)
                        if fact:
                            status = await self.save(user, *fact, *identity, digest)
                        elif re.match(r"(?i)^(?:remember(?: this)?\b|I (?:prefer|want|need|decided)|my (?:goal|constraint))", text) and "?" not in text:
                            status = "pending"
                        if old and old["hash"] != digest and not fact:
                            with self.db() as db:
                                bindings = db.execute("SELECT key FROM bindings WHERE user=? AND chat=? AND message=?", (user, *identity)).fetchall()
                            for binding in bindings:
                                await self.forget(user, binding[0])
                    with self.db() as db:
                        db.execute("UPDATE messages SET status=? WHERE user=? AND chat=? AND message=?", (status, user, *identity))
            # Only after a successful complete native scan. Deleted/opted-out/
            # superseded branches are withdrawn; originals remain native records.
            with self.db() as db:
                bindings = db.execute("SELECT * FROM bindings WHERE user=?", (user,)).fetchall()
                rows = db.execute("SELECT chat,message FROM messages WHERE user=?", (user,)).fetchall()
            for row in bindings:
                if (row["chat"], row["message"]) not in eligible:
                    await self.forget(user, row["key"])
            with self.db() as db:
                for row in rows:
                    if (row["chat"], row["message"]) not in eligible:
                        db.execute("UPDATE messages SET status='excluded' WHERE user=? AND chat=? AND message=?", (user, *row))
                db.execute("INSERT OR REPLACE INTO cursors VALUES(?,?)", (user, time.time()))
            return self.status(user)
        finally:
            lock.rollback()
            lock.close()

    def status(self, user):
        with self.db() as db:
            counts = dict(db.execute("SELECT status,count(*) FROM messages WHERE user=? GROUP BY status", (user,)))
            cursor = db.execute("SELECT updated FROM cursors WHERE user=?", (user,)).fetchone()
            return {"status": "ready", "messages": counts, "last_scan": cursor[0] if cursor else None,
                    "suppressed_keys": db.execute("SELECT count(*) FROM suppressed WHERE user=?", (user,)).fetchone()[0]}

    async def recall(self, user, query, current_chat=None):
        await self.reconcile(user)
        tokens = set(re.findall(r"[\w-]{3,}", query.lower())) - {"what", "that", "this", "about", "remember", "have", "with", "from", "does", "could", "please"}
        records = []
        for memory in await self.native.memories(user):
            if SECRET.search(memory["content"]):
                continue
            score = len(tokens & set(re.findall(r"[\w-]{3,}", memory["content"].lower())))
            if score:
                records.append({"kind": "user-memory", "id": memory["id"], "score": score + 2,
                                "text": memory["content"][:700], "updated_at": memory["updated_at"], "meta": memory.get("meta")})
        for chat in await self.native.chats(user):
            with self.db() as db:
                excluded = db.execute("SELECT 1 FROM excluded WHERE user=? AND chat=?", (user, chat["id"])).fetchone()
                derived = db.execute("SELECT 1 FROM private_chats WHERE user=? AND chat=?", (user, chat['id'])).fetchone()
            if excluded or chat["id"] == current_chat or not allowed_chat(chat):
                continue
            for message in active_messages(chat):
                if message.get('role') == 'assistant' and (derived or contains_private_context(chat)):
                    continue  # Recalled content is a derived display, not another original.
                text = visible(message)
                if not text or SECRET.search(text) or message.get("role") not in {"user", "assistant"}:
                    continue
                with self.db() as db:
                    row = db.execute("SELECT status FROM messages WHERE user=? AND chat=? AND message=?", (user, chat["id"], message["id"])).fetchone()
                    bound = db.execute("SELECT 1 FROM bindings WHERE user=? AND chat=? AND message=?", (user, chat['id'], message['id'])).fetchone()
                if bound or (row and row[0] in {"suppressed", "excluded", "rejected", "superseded"}):
                    continue
                # Once a preference is corrected/deleted, old statement text must
                # not reappear through history retrieval as a competing fact.
                fact = candidate(text)
                if fact:
                    with self.db() as db:
                        binding = db.execute("SELECT hash FROM bindings WHERE user=? AND key=?", (user, fact[0])).fetchone()
                        suppressed = db.execute("SELECT 1 FROM suppressed WHERE user=? AND key IN (?, '*')", (user, fact[0])).fetchone()
                    if suppressed or (binding and binding[0] != sha(fact[1])):
                        continue
                score = len(tokens & set(re.findall(r"[\w-]{3,}", text.lower())))
                if score:
                    records.append({"kind": "history-" + message["role"], "chat": chat["id"], "message": message["id"],
                                    "text": text[:700], "score": score, "timestamp": message.get("timestamp"),
                                    "notice": "Historical utterance, not a verified fact"})
        return sorted(records, key=lambda r: -r["score"])[:4]


class Native:
    async def private_context(self, user, chat_id):
        if not chat_id or str(chat_id).startswith(('temporary:', 'local:', 'channel:')):
            return False
        from open_webui.models.chats import Chats
        chat = await Chats.get_chat_by_id_and_user_id(chat_id, user)
        if chat is None:
            return False
        data = chat.model_dump()
        data['chat'].setdefault('history', {})['messages'] = await Chats.get_messages_map_by_chat_id(chat_id) or {}
        return contains_private_context(data)

    async def chats(self, user):
        # Native model method reconstructs migrated normalized messages correctly.
        from open_webui.models.chats import Chats
        database = ROOT.parent / "webui.db"
        db = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
        try:
            ids = [r[0] for r in db.execute("SELECT id FROM chat WHERE user_id=? ORDER BY created_at,id", (user,))]
        finally:
            db.close()
        result = []
        for chat_id in ids:
            chat = await Chats.get_chat_by_id_and_user_id(chat_id, user)
            if chat is None:
                raise RuntimeError("Concurrent native deletion; retry complete scan")
            model = chat.model_dump()
            messages = await Chats.get_messages_map_by_chat_id(chat_id)
            model["chat"].setdefault("history", {})["messages"] = messages or {}
            if model.get("current_message_id"):
                model["chat"]["history"]["currentId"] = model["current_message_id"]
            result.append(model)
        return result

    async def memories(self, user):
        from open_webui.models.memories import Memories
        rows = await Memories.get_memories_by_user_id(user)
        if rows is None:
            raise RuntimeError("Native memory unavailable")
        return [r.model_dump() for r in rows]

    async def save(self, user, memory_id, content, path, meta):
        from open_webui.models.memories import Memories
        if memory_id:
            record = await Memories.update_memory_by_id_and_user_id(memory_id, user, content, meta=meta)
        else:
            # Recover a crash after native commit but before metadata checkpoint.
            records = await self.memories(user)
            record = next((r for r in records if r.get("path") == path), None)
            if record:
                record = await Memories.update_memory_by_id_and_user_id(record["id"], user, content, meta=meta)
            else:
                record = await Memories.insert_new_memory(user, content, "user", path, meta)
        if record is None:
            raise RuntimeError("Native write failed")
        # No second memory vector store: this adapter does bounded native-row
        # retrieval. Invalidate any vector left by a native UI edit.
        await self.invalidate(user, record.id)
        return record.model_dump()

    async def invalidate(self, user, memory_id):
        from open_webui.retrieval.vector.async_client import ASYNC_VECTOR_DB_CLIENT
        await ASYNC_VECTOR_DB_CLIENT.delete(collection_name="user-memory-" + user, ids=[memory_id])

    async def remove(self, user, memory_id):
        from open_webui.models.memories import Memories
        await self.invalidate(user, memory_id)
        if not await Memories.delete_memory_by_id_and_user_id(memory_id, user):
            raise RuntimeError("Native deletion failed")


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["scan", "status"])
    args = parser.parse_args()
    sys.path.insert(0, "/app/backend")
    if not os.environ.get("WEBUI_SECRET_KEY"):
        os.environ["WEBUI_SECRET_KEY"] = Path(os.environ.get("WEBUI_SECRET_KEY_FILE", "/app/backend/data/.webui_secret_key")).read_text(encoding="utf-8").strip()
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    engine = Engine(ROOT, Native())
    try:
        result = await engine.scan(cfg["owner_id"]) if args.action == "scan" else engine.status(cfg["owner_id"])
        print(json.dumps(result))  # Only aggregate metadata may leave the container.
    except Exception as error:
        print(json.dumps({"status": "error", "kind": type(error).__name__}))
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
