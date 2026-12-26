"""
title: LAB Shared Knowledge and Memory
version: 1.0.0
license: MIT
description: Local project retrieval and LAB-owned memory. No host shell or cloud dispatcher.
"""
import json
from pathlib import Path
import httpx


class Pipe:
    async def pipe(self, body: dict, __user__: dict, __metadata__: dict = None):
        cfg = json.loads(Path('/app/backend/data/lab-stack/client.json').read_text())
        if __user__['id'] != cfg['owner_id']:
            raise PermissionError('Owner-only local knowledge')
        session = str((__metadata__ or {}).get('chat_id') or body.get('chat_id') or 'temporary')
        # Preserve the established model-switch protection for displayed personal recall.
        if not session.startswith(('temporary', 'local:')):
            import sys
            sys.path.insert(0, '/app/backend/data/local-knowledge')
            from knowledge_memory import Engine, Native
            with Engine(Path('/app/backend/data/local-knowledge'), Native()).db() as db:
                db.execute('INSERT OR IGNORE INTO private_chats VALUES(?,?)', (__user__['id'], session))
        text = next((m.get('content', '') for m in reversed(body.get('messages', [])) if m.get('role') == 'user'), '')
        if not isinstance(text, str):
            return 'Use a text or transcribed request.'
        memory_request = text in {'/memories','/pending'} or text.startswith(
            ('/remember ', '/correct ', '/forget ', '/accept ', '/reject ', '/recall '))
        if memory_request and (session.startswith(('temporary','local:')) or body.get('lab_memory_opt_out', False)):
            return 'Personal memory is disabled for this conversation.'
        async with httpx.AsyncClient(base_url=cfg['url'], headers={'Authorization': 'Bearer ' + cfg['token']},
                                     trust_env=False, follow_redirects=False, timeout=30) as api:
            async def call(op, args):
                response = await api.post('/v1/actions', json={'operation': op, 'args': args})
                response.raise_for_status()
                return response.json()
            if text.startswith(('/remember ', '/correct ', '/forget ', '/accept ', '/reject ')):
                result = await call('memory.command', {'command': text,
                    'temporary': session.startswith(('temporary', 'local:')),
                    'no_memory': body.get('lab_memory_opt_out', False),
                    'provenance': {'app': 'openwebui', 'chat_id': session}})
            elif text.startswith('/recall '):
                result = await call('memory.search', {'query': text[8:]})
            elif text == '/memories':
                result = await call('memory.search', {})
            elif text == '/pending':
                result = await call('memory.search', {'pending': True})
            elif text == '/skills':
                result = await call('definitions', {})
            elif text.startswith('/skills-page '):
                result = await call('definitions', {'offset':int(text[13:])})
            elif text.startswith('/skills '):
                result = await call('definitions', {'query':text[8:]})
            elif text.startswith('/skill '):
                result = await call('definition', {'id':text[7:].strip()})
            elif text == '/projects':
                result = await call('project', {'session': session, 'action': 'projects', 'args': {}})
            elif text.startswith('/docs '):
                project, _, query = text[6:].partition(' ')
                result = await call('project', {'session': session, 'action': 'knowledge',
                                              'args': {'project_id': project, 'query': query}})
            elif text == '/status':
                result = await call('status', {})
            elif text == '/windows':
                result = await call('windows.catalog', {})
            elif text.startswith('/windows request '):
                action, _, parameters = text[17:].partition(' ')
                result = await call('windows.request', {'action_id':action, 'parameters':json.loads(parameters) if parameters else {}})
            else:
                return ('LAB owns durable memory. Use `/projects`, `/docs PROJECT question`, `/skills`, '
                        '`/remember statement`, `/recall words`, `/memories`, `/pending`, '
                        '`/correct ID REVISION replacement`, `/forget ID REVISION`, '
                        '`/accept ID REVISION`, `/reject ID REVISION`, `/windows`, '
                        'or `/windows request ACTION_ID {parameters}`. Windows requests remain pending native approval. '
                        'Original chat history remains in Open WebUI. These controls do not call a model.')
        return '```json\n' + json.dumps(result, indent=2, ensure_ascii=False) + '\n```'
