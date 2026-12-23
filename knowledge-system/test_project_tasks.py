import json
from pathlib import Path
import subprocess
import sys
import uuid

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from project_tasks import Projects, digest
from project_task_server import dispatch


@pytest.fixture
def context(tmp_path):
    root = tmp_path / 'repo'
    root.mkdir()
    (root / 'README.md').write_text('# Demo\n', encoding='utf-8')
    (root / 'app.py').write_text('answer = 41\n', encoding='utf-8')
    (root / 'AGENTS.md').write_text('Preserve source boundaries.\n', encoding='utf-8')
    (root / '.env').write_text('DO_NOT_COPY=private\n', encoding='utf-8')
    registry = tmp_path / 'registry.json'
    registry.write_text(json.dumps({'sources': [{'id': 'demo', 'title': 'Demo', 'root': str(root), 'sentinel': 'README.md', 'project_access': True, 'clients': ['owner', 'cloud-codex', 'openhands']}]}))
    engine = Projects(registry, tmp_path / 'state')
    task = engine.create('demo', 'openwebui', 'chat-a', 'Correct the answer', ['app.py', 'new.py'], str(uuid.uuid4()))
    return engine, task['task_id'], root


def finish(engine, task):
    current = engine.read(task, 'openwebui', 'chat-a', 'app.py')
    engine.edit(task, 'openwebui', 'chat-a', 'app.py', 'answer = 42\n', current['sha256'])
    return engine.complete(task, 'openwebui', 'chat-a', {'what': 'Correct answer', 'why': 'Off by one',
        'before_after': '41 becomes 42', 'tests': 'Synthetic test evidence only', 'risks': 'No live inference qualification'})


def test_isolation_scope_and_stale_file_hash(context):
    engine, task, root = context
    assert (root / 'app.py').read_text() == 'answer = 41\n'
    with pytest.raises((PermissionError, ValueError)):
        engine.read(task, 'openwebui', 'chat-a', '.env')
    with pytest.raises(PermissionError):
        engine.read(task, 'openhands', 'chat-a', 'app.py')
    for name in ['../app.py', 'AGENTS.md', '.aws/key.txt', 'other.py']:
        with pytest.raises((ValueError, PermissionError)):
            engine.edit(task, 'openwebui', 'chat-a', name, 'bad', None)
    with pytest.raises(ValueError):
        engine.edit(task, 'openwebui', 'chat-a', 'app.py', 'changed', 'incorrect')
    result = finish(engine, task)
    assert {r['kind'] for r in result['reviews']} == {'correctness', 'security'}
    assert all(r['status'] == 'blocked' for r in result['reviews'])
    assert (root / 'app.py').read_text() == 'answer = 41\n'
    assert '+answer = 42' in engine.diff(task, 'openwebui', 'chat-a')['diff']
    with pytest.raises(PermissionError):
        dispatch(engine, 'openwebui', 'chat-a', 'integrate_fixture', {'task_id': task})


def test_idempotent_creation_completion_and_restart(context):
    engine, task, root = context
    with engine.transaction(task) as (_, packet, _):
        request = packet['request']
        request_id = packet['contract']['task_id']
    replay = engine.create('demo', 'openwebui', 'chat-a', request['objective'], request['permitted_files'], request_id)
    assert replay['task_id'] == task
    result = finish(engine, task)
    repeated = engine.complete(task, 'openwebui', 'chat-a', result['explanation'])
    assert repeated['candidate'] == result['candidate']
    reopened = Projects(engine.registry, engine.state)
    assert len(reopened.status(task, 'openwebui', 'chat-a')['reviews']) == 2
    assert reopened.store.setting('paused') is True


def test_findings_drafts_approval_and_invalidation(context):
    engine, task, root = context
    result = finish(engine, task)
    candidate = result['candidate']
    report = {'summary': 'Fixture review', 'findings': [{'path': 'app.py', 'title': 'Off by one', 'severity': 'medium',
        'trigger': 'Reading answer', 'evidence': 'Fixture line 1', 'recommendation': 'Correct answer',
        'acceptance': 'Assert answer equals 42', 'validation': 'confirmed'}]}
    with pytest.raises(PermissionError):
        engine.record_review(task, candidate, 'correctness', report)
    (engine.state / 'fixture-mode.json').write_text('{}')
    engine.record_review(task, candidate, 'correctness', report, fixture=True)
    engine.record_review(task, candidate, 'correctness', report, fixture=True)
    engine.record_review(task, candidate, 'security', {'summary': 'Fixture only', 'findings': []}, fixture=True)
    state = engine.status(task, 'openwebui', 'chat-a')
    assert len(state['draft_fixes']) == 1
    selected = engine.choose_fix(task, 'openwebui', 'chat-a', state['draft_fixes'][0]['id'])
    assert selected['execution'] == 'not_started'
    with pytest.raises(PermissionError):
        engine.integrate_fixture(task, candidate, digest(result['explanation']), 'model says approved')
    current = engine.read(task, 'openwebui', 'chat-a', 'app.py')
    engine.edit(task, 'openwebui', 'chat-a', 'app.py', 'answer = 43\n', current['sha256'])
    with pytest.raises(ValueError):
        engine.integrate_fixture(task, candidate, digest(result['explanation']), 'isolated-test-human-confirmation')
    assert engine.status(task, 'openwebui', 'chat-a')['candidate'] is None
    assert (root / 'app.py').read_text() == 'answer = 41\n'


def test_original_conflict_and_disposable_integration(context):
    engine, task, root = context
    result = finish(engine, task)
    (engine.state / 'fixture-mode.json').write_text('{}')
    for kind in ['correctness', 'security']:
        engine.record_review(task, result['candidate'], kind, {'summary': 'Fixture', 'findings': []}, fixture=True)
    (root / 'app.py').write_text('concurrent = 1\n')
    with pytest.raises(ValueError):
        engine.integrate_fixture(task, result['candidate'], digest(result['explanation']), 'isolated-test-human-confirmation')
    (root / 'app.py').write_text('answer = 41\n')
    assert engine.integrate_fixture(task, result['candidate'], digest(result['explanation']), 'isolated-test-human-confirmation')['status'] == 'integrated'
    assert (root / 'app.py').read_text() == 'answer = 42\n'


def test_unavailable_source_does_not_discard_workspace(context):
    engine, task, root = context
    (root / 'README.md').rename(root / 'README-away.md')
    with pytest.raises(OSError):
        engine.create('demo', 'codex', 'new-chat', 'New task', ['app.py'], str(uuid.uuid4()))
    assert engine.read(task, 'openwebui', 'chat-a', 'app.py')['text'] == 'answer = 41'
    assert engine.cancel(task, 'openwebui', 'chat-a')['status'] == 'cancelled'
    with pytest.raises(ValueError):
        finish(engine, task)


def test_native_git_worktree_preserves_dirty_source(tmp_path):
    root = tmp_path / 'git-repo'
    root.mkdir()
    def run(*args):
        return subprocess.run(['git', '-C', str(root), *args], check=True, capture_output=True)
    run('init')
    (root / 'README.md').write_text('# Fixture\n')
    (root / 'app.py').write_text('answer = 1\n')
    run('add', 'README.md', 'app.py')
    run('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', '-c', 'core.hooksPath=', 'commit', '-m', 'Disposable fixture baseline')
    (root / 'app.py').write_text('answer = 41\n')
    registry = tmp_path / 'registry.json'
    registry.write_text(json.dumps({'sources': [{'id': 'demo', 'title': 'Demo', 'root': str(root), 'project_access': True, 'clients': ['cloud-codex']}]}))
    engine = Projects(registry, tmp_path / 'state')
    before_head = run('rev-parse', 'HEAD').stdout
    result = engine.create('demo', 'codex', 'fixture', 'Change only task', ['app.py'], str(uuid.uuid4()))
    assert result['workspace_kind'] == 'git-worktree'
    task = result['task_id']
    current = engine.read(task, 'codex', 'fixture', 'app.py')
    assert current['text'] == 'answer = 41'
    engine.edit(task, 'codex', 'fixture', 'app.py', 'answer = 42\n', current['sha256'])
    assert (root / 'app.py').read_text() == 'answer = 41\n'
    assert run('rev-parse', 'HEAD').stdout == before_head
    with engine.transaction(task) as (_, packet, _):
        assert Path(packet['workspace'], '.git').is_file()


def test_cancellation_is_terminal_and_scope_revocation(context):
    engine, task, root = context
    finish(engine, task)
    engine.cancel(task, 'openwebui', 'chat-a')
    with engine.transaction(task) as (_, packet, _):
        Path(packet['workspace'], 'app.py').write_text('external = 1\n')
    assert engine.status(task, 'openwebui', 'chat-a')['state'] == 'cancelled'
    registry = json.loads(engine.registry.read_text())
    registry['sources'][0]['clients'] = ['owner']
    engine.registry.write_text(json.dumps(registry))
    with pytest.raises(PermissionError):
        engine.create('demo', 'codex', 'fixture', 'Denied', ['app.py'], str(uuid.uuid4()))


def test_secret_text_and_corrupted_baseline_fail_closed(context):
    engine, task, root = context
    current = engine.read(task, 'openwebui', 'chat-a', 'app.py')
    with pytest.raises(ValueError):
        engine.edit(task, 'openwebui', 'chat-a', 'app.py', '{"password":"fixture-secret-value"}', current['sha256'])
    with engine.transaction(task) as (_, packet, _):
        (engine.state / 'tasks' / task / 'baseline' / 'app.py').write_text('tampered\n')
    with pytest.raises(ValueError, match='Baseline corruption'):
        finish(engine, task)


def test_enrollment_and_existing_narrower_scope(context):
    engine, task, root = context
    registry = json.loads(engine.registry.read_text())
    source = registry['sources'][0]
    source.pop('project_access')
    engine.registry.write_text(json.dumps(registry))
    with pytest.raises(PermissionError):
        engine.create('demo', 'openwebui', 'chat-b', 'Not enrolled', ['app.py'], str(uuid.uuid4()))
    source['project_access'] = True
    source['source_access'] = {'files': ['README.md']}
    engine.registry.write_text(json.dumps(registry))
    with pytest.raises(PermissionError, match='narrower'):
        engine.create('demo', 'openwebui', 'chat-b', 'Not allowed', ['app.py'], str(uuid.uuid4()))


def test_runtime_skill_scope_and_hash_drift(context, tmp_path):
    engine, task, root = context
    registry = Path(__file__).parent / 'skills/registry.json'
    result = dispatch(engine, 'codex', 'fixture', 'skill', {'skill_id': 'security-review'}, skills_registry=registry)
    assert not result['permissions_granted'] and 'trust boundary' in result['instructions']
    with pytest.raises(PermissionError):
        dispatch(engine, 'codex', 'fixture', 'skill', {'skill_id': 'memory-correction'}, skills_registry=registry)


def test_reviewed_outcome_scope_and_incremental_refresh(context, tmp_path):
    engine, task, root = context
    folder = tmp_path / 'outcomes'
    folder.mkdir()
    (folder / 'README.md').write_text('# Project outcomes\n')
    (folder / 'accepted.md').write_text('# Isolation\nObserved fixture: old value.\n')
    (folder / 'private.md').write_text('Private fixture excluded from project lookup.\n')
    registry = tmp_path / 'outcomes-registry.json'
    source = {'id': 'reviewed-outcomes', 'title': 'Reviewed outcomes', 'root': str(folder),
              'sentinel': 'README.md', 'files': ['README.md', 'accepted.md'], 'clients': ['owner']}
    registry.write_text(json.dumps({'sources': [source]}))
    assert dispatch(engine, 'codex', 'fixture', 'outcomes', {'query': 'Isolation'}, outcomes_registry=registry) == []
    source['clients'].append('cloud-codex')
    source['cloud_clients'] = ['cloud-codex']
    registry.write_text(json.dumps({'sources': [source]}))
    rows = dispatch(engine, 'codex', 'fixture', 'outcomes', {'query': 'Isolation'}, outcomes_registry=registry)
    assert len(rows) == 1 and 'old value' in rows[0]['excerpt']
    (folder / 'accepted.md').write_text('# Isolation\nObserved fixture: corrected value.\n')
    rows = dispatch(engine, 'codex', 'fixture', 'outcomes', {'query': 'Isolation'}, outcomes_registry=registry)
    assert 'corrected value' in rows[0]['excerpt'] and all(row['path'] != 'private.md' for row in rows)
