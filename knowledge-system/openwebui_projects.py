"""
title: Project Workspaces & Reviews
version: 0.1.0
license: MIT
description: Owner-only deterministic task checkouts, project evidence and explained diffs. No model, shell or integration approval.
"""
import json
from pathlib import Path
import sys

ROOT = Path('/app/backend/data/local-knowledge')


class Pipe:
    async def pipe(self, body: dict, __user__: dict, __metadata__: dict = None):
        cfg = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
        if __user__['id'] != cfg['owner_id']:
            raise PermissionError('Only the configured owner may use project task controls')
        session = (__metadata__ or {}).get('chat_id') or body.get('chat_id')
        if not session or str(session).startswith(('temporary:', 'local:')):
            return 'Save a normal project chat before creating durable task work. Temporary chats do not create task records.'
        sys.path.insert(0, str(ROOT))
        from project_task_client import Client
        client = Client(ROOT / 'project-client.json', session)
        user_text = next((m.get('content', '') for m in reversed(body.get('messages', [])) if m.get('role') == 'user'), '').strip()
        if user_text.lower() in {'/help', 'help'}:
            return ('Project-only deterministic controls. `/projects` lists the enrolled repositories. '
                    'Use `/project {"action":"knowledge","args":{"project_id":"omnilab","query":"architecture"}}` for evidence. '
                    'Use `/project {"action":"create","args":{"project_id":"PROJECT","objective":"YOUR TASK",'
                    '"permitted_files":["src/file.py"],"request_id":"FRESH-UUID"}}` for an isolated checkout. '
                    'Other actions: files, read, edit (requires current file hash), complete (requires what/why/before_after/tests/risks), '
                    'status, diff, choose_fix and cancel. Each needs task_id. skills lists compatible bundles; skill loads one skill_id. outcomes retrieves reviewed project records by query. '
                    'Reviews stay blocked until a reviewer is qualified and live inference is approved. '
                    'This interface cannot approve integration, run a shell, or call a model. Explanations and fix tasks remain in this chat.')
        if user_text == '/projects':
            action, args = 'projects', {}
        elif user_text.startswith('/project '):
            try:
                request = json.loads(user_text[len('/project '):])
                action, args = request['action'], request['args']
            except (ValueError, KeyError, TypeError):
                return 'Supply a project action and args as JSON; use /help for examples.'
        else:
            return 'Use /help or /projects. Natural-language execution is pending local-model qualification; this profile does not guess a write scope.'
        if action not in {'projects', 'create', 'status', 'files', 'read', 'edit', 'complete', 'diff', 'choose_fix', 'cancel', 'knowledge', 'skills', 'skill', 'outcomes'}:
            return 'That operation is not exposed. Model content cannot authorize integration.'
        try:
            import asyncio
            result = await asyncio.to_thread(client.call, action, **args)
            if action == 'diff':
                explanation = result.get('explanation') or {}
                return '\n\n'.join('**' + key.replace('_', ' ').title() + '**\n' + value for key, value in explanation.items()) + '\n\n```diff\n' + result['diff'] + '\n```\n\nOriginal repository unchanged. Candidate: `' + result['candidate'] + '`.'
            return '```json\n' + json.dumps(result, ensure_ascii=False, indent=2) + '\n```'
        except Exception as error:
            return 'Project operation blocked or unavailable (' + type(error).__name__ + '). Check task scope, current hashes and local service status; no approval was inferred.'
