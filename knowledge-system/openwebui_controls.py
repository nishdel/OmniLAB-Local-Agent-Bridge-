"""
title: Knowledge & Memory Controls
version: 0.1.0
license: MIT
description: Local deterministic documentation lookup, history and native memory review. No model or shell.
"""
import json
from pathlib import Path
from datetime import datetime, timezone
import re
import sys
import time
from zoneinfo import ZoneInfo
from urllib.parse import quote

ROOT = Path('/app/backend/data/local-knowledge')


class Pipe:
    async def pipe(self, body: dict, __user__: dict, __request__=None, __metadata__: dict = None):
        cfg = json.loads((ROOT / 'config.json').read_text(encoding="utf-8"))
        user = __user__['id']
        if user != cfg['owner_id']:
            raise PermissionError('This private collection is not approved for this account')
        sys.path.insert(0, str(ROOT))
        from knowledge_memory import Engine, Native, SECRET, active_messages, visible, allowed_chat, candidate, sha
        engine = Engine(ROOT, Native())
        text = next((m.get('content', '') for m in reversed(body['messages']) if m.get('role') == 'user'), '').strip()
        metadata = __metadata__ or {}
        chat_id = metadata.get('chat_id') or body.get('chat_id')
        with engine.db() as db:
            excluded = db.execute('SELECT 1 FROM excluded WHERE user=? AND chat=?', (user, chat_id)).fetchone()
            if chat_id:
                db.execute('INSERT OR IGNORE INTO private_chats VALUES(?,?)', (user, chat_id))
        if excluded or str(chat_id or '').startswith(('temporary:', 'local:')) or re.search(r'(?i)\bno[- ]memory\b', text):
            return 'Temporary/no-memory mode: personal retrieval and memory changes are disabled. The native application controls retention of the current conversation.'
        await engine.scan(user)
        if text.lower() in {'help', '/help'}:
            return ('Use `/docs your question` for bounded sourced excerpts; `/recall your question` for relevant past messages and memories; '
                    '`/memories`, `/remember explicit statement`, `/pending`, `/accept chat-id message-id`, `/reject chat-id message-id`, '
                    '`/correct memory-id replacement text`, `/forget memory-id`, or `/status`. '
                    'Native Settings → Personalization → Memory also supports review/edit/delete. '
                    'This profile runs locally without a language model. Live Project Assistant answers await approval. '
                    'Say “no-memory” to exclude the entire saved conversation from this adapter. '
                    'Deletion removes derived recall; original chats/backups remain until separately deleted.')
        if text.lower() == '/status':
            status = engine.status(user)
            if status.get('last_scan'):
                status['last_scan_berlin'] = datetime.fromtimestamp(status['last_scan'], timezone.utc).astimezone(ZoneInfo('Europe/Berlin')).isoformat()
            status['indexing'] = [json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / 'status').glob('*.json')]
            status['source_scan'] = json.loads((ROOT / 'source-lease.json').read_text(encoding="utf-8")) if (ROOT / 'source-lease.json').exists() else 'not started'
            status['worker'] = json.loads((ROOT / 'worker-status.json').read_text(encoding="utf-8")) if (ROOT / 'worker-status.json').exists() else 'not started'
            return '```json\n' + json.dumps(status, indent=2) + '\n```'
        if text.lower() in {'/memories', 'what do you remember about me?'}:
            records = await engine.native.memories(user)
            return '\n\n'.join(f"**{r['id']}** — {r['content']}\n\nSource: {json.dumps(r.get('meta') or {}, ensure_ascii=False)}" for r in records[:30]) or 'No saved memories.'
        if text.lower().startswith('/remember '):
            content = text[10:].strip()
            if not content or SECRET.search(content) or len(content) > 1500:
                return 'Supply a short explicit memory without credentials.'
            selected = None
            for chat in await engine.native.chats(user):
                if chat['id'] == chat_id and allowed_chat(chat):
                    selected = next((m for m in active_messages(chat) if m.get('role') == 'user' and visible(m) == text), None)
            if not selected:
                return 'The original user message is not yet saved; retry after saving the conversation.'
            fact = candidate(content)
            key, value = fact or ('explicit-' + sha(content)[:24], content)
            with engine.db() as db:
                db.execute('DELETE FROM suppressed WHERE user=? AND key=?', (user, key))
            await engine.save(user, key, value, chat_id, selected['id'], sha(text), reviewed=True)
            return 'Explicit memory saved with its source. This intentional command can restore that previously forgotten key.'
        if text.lower() == '/pending':
            with engine.db() as db:
                rows = db.execute("SELECT chat,message FROM messages WHERE user=? AND status='pending' ORDER BY updated DESC LIMIT 10", (user,)).fetchall()
            wanted = {(r[0], r[1]) for r in rows}
            output = []
            for chat in await engine.native.chats(user):
                if allowed_chat(chat):
                    for message in active_messages(chat):
                        if (chat['id'], message['id']) in wanted:
                            output.append(f"`{chat['id']} {message['id']}`\n\n{visible(message)[:500]}")
            return '\n\n---\n\n'.join(output) or 'No pending memory reviews.'
        match = re.fullmatch(r'/(accept|reject) ([a-zA-Z0-9-]+) ([a-zA-Z0-9-]+)', text)
        if match:
            action, source_chat, message_id = match.groups()
            with engine.db() as db:
                pending = db.execute("SELECT hash FROM messages WHERE user=? AND chat=? AND message=? AND status='pending'", (user, source_chat, message_id)).fetchone()
            if not pending:
                return 'That message is not pending review.'
            if action == 'accept':
                selected = None
                for chat in await engine.native.chats(user):
                    if chat['id'] == source_chat and allowed_chat(chat):
                        selected = next((visible(m) for m in active_messages(chat) if m['id'] == message_id and m.get('role') == 'user'), None)
                if not selected or SECRET.search(selected) or sha(selected) != pending[0]:
                    return 'Source changed or is excluded; review again.'
                await engine.save(user, 'reviewed-' + sha(source_chat + message_id)[:24], selected, source_chat, message_id, pending[0], reviewed=True)
            with engine.db() as db:
                db.execute('UPDATE messages SET status=? WHERE user=? AND chat=? AND message=?', ('confirmed' if action == 'accept' else 'rejected', user, source_chat, message_id))
            return 'Review recorded.'
        match = re.fullmatch(r'/(correct|forget) ([a-zA-Z0-9-]+)(?: (.+))?', text, re.S)
        if match:
            action, memory_id, replacement = match.groups()
            record = next((r for r in await engine.native.memories(user) if r['id'] == memory_id), None)
            if not record:
                return 'Memory not found under your account.'
            if action == 'forget':
                with engine.db() as db:
                    binding = db.execute('SELECT key FROM bindings WHERE user=? AND memory=?', (user, memory_id)).fetchone()
                if binding:
                    await engine.forget(user, binding[0])
                else:
                    await engine.native.remove(user, memory_id)
                return 'Memory removed and its managed source suppressed. Original chats and backups remain; delete a chat separately to remove its original record.'
            if not replacement or SECRET.search(replacement) or len(replacement) > 1500:
                return 'Supply a short correction without credentials.'
            await engine.native.save(user, memory_id, replacement, record.get('path'), {'corrected_by': 'user', 'corrected_at': time.time()})
            await engine.reconcile(user)
            return 'Memory corrected. Earlier managed preference text is excluded from recall.'
        if text.lower().startswith('/docs '):
            return await self.docs(text[6:], cfg, __request__, user)
        if text.lower().startswith('/recall '):
            text = text[8:]
        records = await engine.recall(user, text, chat_id)
        if records:
            return '\n\n---\n\n'.join(self.format_record(r) for r in records)
        fact = candidate(text)
        if fact:
            return 'Your explicit preference is eligible for automatic memory capture once this user message is saved. Check `/memories`; the background worker catches up without needing a successful answer.'
        return 'No matching personal evidence. Use `/docs your question` for project documentation or `/help` for controls. No fact was inferred from your question.'

    def format_record(self, record):
        if record['kind'] == 'user-memory':
            return f"**Confirmed user memory** ({record['id']})\n\n{record['text']}"
        return f"**{record['kind']} — historical utterance**\n\n{record['text']}\n\n[Original conversation](/c/{record['chat']}) · message `{record['message']}`"

    async def docs(self, query, cfg, request, user_id):
        if request is None:
            return 'Native request context unavailable.'
        lease_file = ROOT / 'source-lease.json'
        if not lease_file.exists():
            return 'Documentation synchronization has not completed.'
        lease = json.loads(lease_file.read_text(encoding="utf-8"))
        if time.time() - lease['scanned_at'] > 120:
            return 'Documentation source scan is stale. Start synchronization; no stale answer was substituted.'
        collections, citations = [], {}
        for source in cfg['sources']:
            pointer = ROOT / 'status' / (source['id'] + '.json')
            live = lease['sources'].get(source['id'], {})
            index = json.loads(pointer.read_text(encoding="utf-8")) if pointer.exists() else {}
            if live.get('status') == 'staged' and index.get('status') == 'indexed' and live.get('generation') == index.get('generation'):
                collections.append(source['kb_id'])
                citations.update(index.get('citations', {}))
        if not collections:
            return 'No current completed documentation indexes. Check `/status`; resource admission may be deferring indexing.'
        from document_identifiers import exact_document_hits
        exact = exact_document_hits(query, ROOT, lease, citations)
        if exact is not None:
            if not exact:
                return 'No documented occurrence of the exact identifier was found in current approved snapshots.'
            documents, metas = zip(*exact)
        else:
            from open_webui.models.users import Users
            from open_webui.routers.retrieval import QueryCollectionsForm, query_collection_handler
            result = await query_collection_handler(request, QueryCollectionsForm(collection_names=collections, query=query[:500], k=3, hybrid=False), await Users.get_user_by_id(user_id))
            documents = result.get('documents', [[]])[0]
            metas = result.get('metadatas', [[]])[0]
        rows = []
        for document, meta in zip(documents, metas):
            citation = citations.get(meta.get('file_id'))
            if not citation:
                continue  # Never invent a source mapping from a similar filename.
            live = lease['sources'][citation['source']]
            if citation['path'].startswith('openwiki/') and not live.get('wiki_status', '').startswith('COMPLETE'):
                continue  # Current canonical docs may remain usable while wiki regeneration waits.
            url = 'http://127.0.0.1:4371/#' + quote(citation['source'] + '/' + citation['path'], safe='')
            rows.append(f"**[{citation['path']}]({url})**\n\n{document[:1800]}\n\nSource revision: {live.get('revision')}; scanned: {live.get('scanned_at')} (not a test date); wiki status: {live.get('wiki_status', 'unknown')}; SHA-256: `{citation['sha256']}`.")
        return ('Retrieved local documentation excerpts; similarity is not proof that the question has an answer. '
                'Check the dated source and distinguish proposals from tested implementation.\n\n' + '\n\n---\n\n'.join(rows)) if rows else 'No documented answer found.'
