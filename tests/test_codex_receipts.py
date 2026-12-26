import json
import pytest
from localagentbridge.codex_receipts import import_receipt
from localagentbridge.telemetry import Store


def receipt(tmp_path, events):
    path=tmp_path/'receipt.jsonl'
    path.write_text(''.join(json.dumps(e)+'\n' for e in events))
    return path


def test_receipt_import_replay_failed_turn_and_subset_counters(tmp_path):
    store=Store(tmp_path/'usage')
    path=receipt(tmp_path,[{'type':'thread.started','thread_id':'test-session'},
        {'type':'item.completed','item':{'text':'PRIVATE_CONTENT_NEVER_STORED'}},
        {'type':'turn.completed','usage':{'input_tokens':80,'cached_input_tokens':50,'output_tokens':20,'reasoning_output_tokens':7}},
        {'type':'turn.failed','error':{'message':'PRIVATE_ERROR_NEVER_STORED'}}])
    for _ in range(2):result=import_receipt(store,path,model='test-model',repository=str(tmp_path),started=100)
    assert result['turns']==2 and result['failed_turns']==1
    with store.connect() as db:rows=[dict(r) for r in db.execute('SELECT * FROM usage')]
    assert len(rows)==2 and rows[0]['total_tokens']==100 and rows[1]['total_tokens'] is None
    assert rows[0]['cached_input_tokens']==50 and rows[0]['reasoning_output_tokens']==7
    assert 'PRIVATE_' not in json.dumps(rows)


@pytest.mark.parametrize('bad',[{'input_tokens':-1},{'output_tokens':True},{'total_tokens':'12'}])
def test_invalid_receipt_does_not_partially_import(tmp_path,bad):
    store=Store(tmp_path/'usage')
    path=receipt(tmp_path,[{'type':'thread.started','thread_id':'test-session'},
        {'type':'turn.completed','usage':{'input_tokens':1,'output_tokens':0}}, {'type':'turn.completed','usage':bad}])
    with pytest.raises(ValueError):import_receipt(store,path,model='m',repository=str(tmp_path),started=0)
    assert store.totals()==[]


def test_incomplete_receipt_is_not_accepted(tmp_path):
    store=Store(tmp_path/'usage');path=tmp_path/'receipt.jsonl'
    path.write_text('{"type":"thread.started","thread_id":"s"}')
    with pytest.raises(ValueError):import_receipt(store,path,model='m',repository=str(tmp_path),started=0)


def test_conflicting_receipt_cannot_double_count(tmp_path):
    store=Store(tmp_path/'usage')
    path=receipt(tmp_path,[{'type':'thread.started','thread_id':'s'},
        {'type':'turn.completed','usage':{'input_tokens':80,'output_tokens':20}}])
    import_receipt(store,path,model='m',repository=str(tmp_path),started=0)
    path=receipt(tmp_path,[{'type':'thread.started','thread_id':'s'},
        {'type':'turn.completed','usage':{'input_tokens':90,'output_tokens':20}}])
    with pytest.raises(ValueError,match='Conflicting'):
        import_receipt(store,path,model='m',repository=str(tmp_path),started=0)
    assert store.totals()[0]['total_tokens']==100
