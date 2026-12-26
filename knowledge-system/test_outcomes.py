import importlib.util
from pathlib import Path

import pytest

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("record_outcome", HERE / "record_outcome.py")
outcomes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(outcomes)


def test_review_and_claim_boundaries(tmp_path):
    (tmp_path / "proof.md").write_text("Synthetic evidence: fixture test passed, not live inference.")
    packet = dict(id="fixture-outcome", scope="project", origin="local-agent", review={"status":"pending","reviewer":"codex"},
                  changes=[], decisions=[], tests=[], blockers=[], revision="fixture-1", created_at="2026-10-18T00:00:00Z",
                  evidence=["proof.md"], claims=[{"kind":"proposal","text":"Consider switching architecture; not implemented."}])
    with pytest.raises(PermissionError):
        outcomes.record(packet, tmp_path, tmp_path / "shared")
    packet["review"]["status"]="accepted"
    outcomes.record(packet, tmp_path, tmp_path / "shared")
    assert "**proposal**" in (tmp_path / "shared/fixture-outcome.md").read_text()
    packet.update(id="private", scope="personal")
    with pytest.raises(PermissionError):
        outcomes.record(packet, tmp_path, tmp_path / "shared")
    packet.update(id="unproven", scope="project", claims=[{"kind":"observed_test","text":"All tests pass"}])
    with pytest.raises(ValueError):
        outcomes.record(packet, tmp_path, tmp_path / "shared")
