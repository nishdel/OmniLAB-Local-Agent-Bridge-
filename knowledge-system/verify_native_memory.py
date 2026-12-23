"""Isolated installed-Open-WebUI persistence check; never use the live database.

Run inside the existing container with a NEW absolute fixture directory and
phase create, then phase restart in a separate process. No HTTP/completion API,
model, production user or production vector directory is used.
"""
import argparse
import asyncio
import json
import os
from pathlib import Path
import socket
import sys
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('phase', choices=['create', 'restart'])
parser.add_argument('--fixture', required=True)
args = parser.parse_args()
fixture = Path(args.fixture).resolve()
base = Path('/app/backend/data/local-knowledge/fixtures').resolve()
if not fixture.is_relative_to(base) or fixture == base:
    raise PermissionError('Only a dedicated local-knowledge fixture directory is permitted')
if args.phase == 'create':
    fixture.mkdir(parents=True, exist_ok=False)
elif not (fixture / 'created.json').exists():
    raise ValueError('Restart requires the completed isolated create phase')
os.environ.update(DATA_DIR=str(fixture), DATABASE_URL='sqlite:///' + str(fixture / 'webui.db'),
                  STATIC_DIR=str(fixture / 'static'), ENABLE_DB_MIGRATIONS='true',
                  LOCAL_KNOWLEDGE_ROOT=str(fixture / 'metadata'), WEBUI_SECRET_KEY='isolated-test-not-a-credential',
                  OFFLINE_MODE='true', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
                  ANONYMIZED_TELEMETRY='false', SCARF_NO_ANALYTICS='true', DO_NOT_TRACK='true')
os.environ.pop('DATABASE_SCHEMA', None)
sys.path.insert(0, '/app/backend')

def denied(*unused, **kwargs):
    raise PermissionError('Network is disabled in this isolated persistence fixture')

socket.socket.connect = denied
from open_webui.env import DATA_DIR, DATABASE_URL
assert DATA_DIR == fixture and DATABASE_URL.endswith(str(fixture / 'webui.db'))
import open_webui.config  # Native migrations; all data/static paths were isolated above.
assert open_webui.config.DATA_DIR == fixture
from open_webui.models.users import Users
from open_webui.models.chats import Chats, ChatForm
from open_webui.models.memories import Memories
from knowledge_memory import Engine, Native

OWNER = 'knowledge-fixture-owner'

async def add(identity, content, **meta):
    messages = {'user-1': {'id':'user-1', 'role':'user', 'content':content,
                           'parentId':None, 'childrenIds':[], 'timestamp':int(time.time())}}
    return await Chats.insert_new_chat(identity, OWNER, ChatForm(chat={
        'title':'Disposable knowledge fixture', 'history':{'messages':messages,'currentId':'user-1'}}), internal_meta=meta)

async def main():
    engine = Engine(fixture / 'metadata', Native())
    checks = []
    if args.phase == 'create':
        assert await Users.insert_new_user(OWNER, 'Disposable fixture', 'fixture@example.invalid', role='admin')
        await add('original', 'My preferred color is lavender.')
        await add('question', 'Could I buy the CANARY-742 GPU?')
        assert await Chats.upsert_message_to_chat_by_id_and_message_id('question', 'assistant-1', {
            'id':'assistant-1','role':'assistant','content':'Suggestion: consider violet.',
            'parentId':'user-1','done':False,'error':{'content':'synthetic cancelled response'},'timestamp':int(time.time())})
        await add('temporary:excluded', 'My preferred color is red.')
        await add('private-excluded', 'My preferred color is orange.', no_memory=True)
        await add('secret-excluded', 'api_key = synthetic-not-a-real-secret')
        await engine.scan(OWNER)
        assert len(await engine.native.memories(OWNER)) == 1
        assert await engine.recall(OWNER, 'CANARY-742', 'genuinely-new-context')
        assert not await engine.recall(OWNER, 'orange')
        assert not await engine.recall(OWNER, 'api_key')
        checks += ['native-original-question-retained', 'question-not-a-memory', 'private-and-secret-excluded']
        assert await Chats.upsert_message_to_chat_by_id_and_message_id('question', 'user-1', {'content':'Could I buy the CANARY-743 GPU?'})
        await engine.scan(OWNER)
        assert not await engine.recall(OWNER, 'CANARY-742')
        assert await engine.recall(OWNER, 'CANARY-743', 'new-context')
        checks += ['native-message-edit-recalled']
        await add('correction', 'Actually, my preferred color is amber.')
        await engine.scan(OWNER)
        assert any('amber' in r['text'] for r in await engine.recall(OWNER, 'preferred color'))
        assert not await engine.recall(OWNER, 'lavender')
        memory = (await engine.native.memories(OWNER))[0]
        await Memories.delete_memory_by_id_and_user_id(memory['id'], OWNER)
        await engine.scan(OWNER)
        assert not await engine.native.memories(OWNER)
        assert not await engine.recall(OWNER, 'amber')
        checks += ['native-correction', 'native-deletion-tombstone']
    else:
        records = await engine.native.chats(OWNER)
        question = next(c for c in records if c['id'] == 'question')
        messages = question['chat']['history']['messages']
        assert messages['user-1']['content'] == 'Could I buy the CANARY-743 GPU?'
        assert messages['assistant-1']['content'] == 'Suggestion: consider violet.'
        assert messages['assistant-1'].get('error')
        await engine.scan(OWNER)
        assert await engine.recall(OWNER, 'CANARY-743', 'new-after-restart')
        assert not await engine.native.memories(OWNER)
        assert not await engine.recall(OWNER, 'lavender')
        assert not await engine.recall(OWNER, 'amber')
        checks += ['fresh-process-native-persistence', 'failed-response-record-retained', 'new-context-recall', 'deletion-survives-rescan-and-restart']
    result = {'phase':args.phase, 'status':'PASS', 'checks':checks, 'at':time.time(),
              'scope':'isolated native database; no browser or completion lifecycle test', 'network':'denied in fixture'}
    (fixture / ('created.json' if args.phase == 'create' else 'restart.json')).write_text(json.dumps(result, indent=2))
    print(json.dumps(result))

asyncio.run(main())
