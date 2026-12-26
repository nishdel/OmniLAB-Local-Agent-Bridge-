import time
from sync_service import retry_gate


def test_retries_stop_after_three_failures_and_survive_restart():
    prior = {'generation':'one','attempts':3,'retry_after':0}
    assert not retry_gate(prior, 'one')['allowed']
    assert retry_gate(prior, 'one', manual=True)['attempts'] == 0
    assert retry_gate(prior, 'two')['allowed']


def test_backoff_is_respected_before_retry():
    prior = {'generation':'one','attempts':1,'retry_after':time.time()+60}
    assert not retry_gate(prior, 'one')['allowed']
    prior['retry_after'] = 0
    assert retry_gate(prior, 'one') == {'allowed':True,'attempts':1}
