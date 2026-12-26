import asyncio
import json
from copy import deepcopy
import pytest
from knowledge_memory import Engine, candidate


class FakeNative:
    def __init__(self):
        self.records, self.conversations = {}, []

    async def chats(self, user):
        return deepcopy(self.conversations)

    async def private_context(self, user, chat_id):
        from knowledge_memory import contains_private_context
        return any(contains_private_context(c) for c in self.conversations if c['id'] == chat_id)

    async def memories(self, user):
        return [deepcopy(m) for m in self.records.values() if m['user'] == user]

    async def save(self, user, identity, content, path, meta):
        identity = identity or str(len(self.records) + 1)
        self.records[identity] = dict(id=identity, user=user, content=content, path=path, meta=meta, updated_at=1)
        return self.records[identity]

    async def remove(self, user, identity):
        assert self.records[identity]['user'] == user
        del self.records[identity]


def chat(identity, *texts, **flags):
    messages = {str(i): dict(id=str(i), content=text, role='user', parentId=str(i-1) if i else None, timestamp=i) for i, text in enumerate(texts)}
    return dict(id=identity, meta=flags, chat=dict(history=dict(messages=messages, currentId=str(len(texts)-1))))


def test_preference_correction_native_delete_and_restart(tmp_path):
    async def run():
        native = FakeNative()
        engine = Engine(tmp_path, native)
        native.conversations = [chat('first', 'My preferred color is lavender.')]
        await engine.scan('owner')
        assert len(native.records) == 1
        native.conversations.append(chat('second', 'Actually, my preferred color is amber.'))
        await engine.scan('owner')
        recalled = await engine.recall('owner', 'preferred color')
        assert any('amber' in r['text'] for r in recalled)
        assert all('lavender' not in r['text'] for r in recalled)
        native.records.clear()  # Native UI deletion is authoritative.
        engine = Engine(tmp_path, native)
        await engine.scan('owner')
        native.conversations.append(chat('third', 'My preferred color is lavender.'))
        await engine.scan('owner')
        assert not native.records
        assert not await engine.recall('owner', 'preferred color')
    asyncio.run(run())


def test_history_failure_edit_branch_privacy_and_untrusted_answers(tmp_path):
    async def run():
        native = FakeNative()
        engine = Engine(tmp_path, native)
        good = chat('saved', 'Could I buy the synthetic GPU?', 'The fixture identifier is CANARY-742.')
        good['chat']['history']['messages']['2'] = dict(id='2', parentId='1', role='assistant', content='My preferred color is violet.', error='synthetic failure', done=False)
        good['chat']['history']['currentId'] = '2'
        native.conversations = [good, chat('temporary:x', 'My preferred color is red.'),
                                chat('private', 'My preferred color is blue.', no_memory=True),
                                chat('optout', 'My preferred color is orange.', 'No-memory please.'),
                                chat('secret', 'api_key = ' + 'sk-' + 'a' * 30)]
        await engine.scan('owner')
        assert not native.records
        assert await engine.recall('owner', 'CANARY-742', 'new-chat')
        good['chat']['history']['messages']['1']['content'] = 'The fixture identifier is CANARY-743.'
        await engine.scan('owner')
        assert not await engine.recall('owner', 'CANARY-742', 'new-chat')
        assert await engine.recall('owner', 'CANARY-743', 'new-chat')
        assert not await engine.recall('owner', 'api_key')
        assert not await engine.recall('owner', 'orange')
    asyncio.run(run())


def test_source_edit_to_question_withdraws_fact(tmp_path):
    async def run():
        native = FakeNative()
        engine = Engine(tmp_path, native)
        native.conversations = [chat('one', 'I prefer brief answers.')]
        await engine.scan('owner')
        native.conversations[0]['chat']['history']['messages']['0']['content'] = 'Could I prefer brief answers?'
        await engine.scan('owner')
        assert not native.records
    asyncio.run(run())


def test_candidate_is_deliberately_conservative():
    for text in ['Could I buy a GPU?', 'The assistant says I prefer brief answers.', 'I would prefer brief answers.',
                 'My medical diagnosis is X.', 'I prefer brief answers?', '"I prefer brief answers."']:
        assert candidate(text) is None
    assert candidate('I prefer concise answers.')[0] == 'answer-detail'


def test_filter_blocks_private_chat_model_switch_and_native_injection(tmp_path, monkeypatch):
    import openwebui_filter
    import knowledge_memory
    monkeypatch.setattr(openwebui_filter, 'ROOT', tmp_path)
    monkeypatch.setattr(knowledge_memory, 'ROOT', tmp_path)
    native = FakeNative()
    monkeypatch.setattr(knowledge_memory, 'Native', lambda: native)
    (tmp_path / 'config.json').write_text(json.dumps({'owner_id':'owner','profile_id':'project'}))
    engine = Engine(tmp_path, FakeNative())
    with engine.db() as db:
        db.execute('INSERT INTO private_chats VALUES(?,?)', ('owner','private-chat'))

    async def run():
        boundary = openwebui_filter.Filter()
        with pytest.raises(ValueError, match='personal disclosure'):
            await boundary.inlet({'model':'cloud','messages':[]}, {'id':'owner'}, {'id':'cloud'}, 'private-chat')
        body = await boundary.inlet({'model':'voice','messages':[], 'features':{'memory':True,'web_search':True}}, {'id':'owner'}, {'id':'voice'}, 'ordinary-chat')
        assert body['features'] == {'memory':False,'web_search':True}
        body = await boundary.inlet({'model':'voice','messages':[], 'features':None}, {'id':'owner'}, {'id':'voice'}, 'ordinary-chat')
        assert body['features'] == {'memory':False}
        with pytest.raises(ValueError, match='awaiting separate approval'):
            await boundary.inlet({'model':'base','messages':[]}, {'id':'owner'}, {'id':'base','info':{'id':'project'}}, 'ordinary-chat')
        cloned = chat('cloned', 'synthetic recalled context')
        cloned['chat']['models'] = ['local_knowledge_controls']
        native.conversations.append(cloned)
        with pytest.raises(ValueError, match='personal disclosure'):
            await boundary.inlet({'model':'cloud','messages':[]}, {'id':'owner'}, {'id':'cloud'}, 'cloned')
    asyncio.run(run())


def test_deleted_memory_does_not_return_via_derived_assistant_or_general_source(tmp_path):
    async def run():
        native = FakeNative()
        engine = Engine(tmp_path, native)
        source = chat('original', 'Remember that the fixture badge is lavender.')
        echo = chat('controls', 'badge')
        echo['chat']['models'] = ['local_knowledge_controls']
        echo['chat']['history']['messages']['1'] = dict(role='assistant', parentId='0', content='Confirmed memory: fixture badge lavender.')
        echo['chat']['history']['currentId'] = '1'
        native.conversations = [source, echo]
        await engine.scan('owner')
        await engine.save('owner', 'badge', 'The fixture badge is lavender.', 'original', '0', 'source', reviewed=True)
        native.records['1']['content'] = 'The fixture badge is amber.'  # Native correction.
        assert all('lavender' not in r['text'] for r in await engine.recall('owner', 'lavender'))
        await engine.forget('owner', 'badge')
        await Engine(tmp_path, native).scan('owner')
        assert not await engine.recall('owner', 'lavender')
    asyncio.run(run())
