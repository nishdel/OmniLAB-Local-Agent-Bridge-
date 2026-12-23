import hashlib
import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from document_identifiers import exact_document_hits


def test_exact_identifier_and_missing_answer(tmp_path):
    raw = b'# Review\nThe file reviewer-candidates.json records unqualified model identities.\n'
    generation = 'a' * 64
    path = tmp_path / 'snapshots/demo' / generation / 'docs/README.md'
    path.parent.mkdir(parents=True)
    path.write_bytes(raw)
    citations = {'file-1': {'source': 'demo', 'path': 'README.md', 'sha256': hashlib.sha256(raw).hexdigest()}}
    lease = {'sources': {'demo': {'status': 'staged', 'generation': generation}}}
    result = exact_document_hits('Explain reviewer-candidates.json', tmp_path, lease, citations)
    assert 'unqualified' in result[0][0] and result[0][1]['file_id'] == 'file-1'
    assert exact_document_hits('missing_identifier', tmp_path, lease, citations) == []
    assert exact_document_hits('Can a model advise me?', tmp_path, lease, citations) is None
    path.write_bytes(b'Changed evidence')
    with pytest.raises(ValueError, match='differs'):
        exact_document_hits('reviewer-candidates.json', tmp_path, lease, citations)
    lease['sources']['demo']['status'] = 'unavailable'
    assert exact_document_hits('reviewer-candidates.json', tmp_path, lease, citations) == []
