import importlib.util
import hashlib
import json
from pathlib import Path

import pytest

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("skill_registry", HERE / "skill_registry.py")
registry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(registry)


def test_discovery_export_drift_and_version_rollback(tmp_path):
    source = HERE / "skills/registry.json"
    entries = json.loads(source.read_text())["skills"]
    for skill in entries:
        for runtime in skill["runtimes"]:
            data = registry.export(source, skill["id"], runtime, tmp_path / "exports")
            assert data["activation"] == "not_activated"
            assert data["instruction_only"]
    with pytest.raises(PermissionError):
        registry.resolve(source, "memory-correction", "codex")
    # Test reviewed version upgrade and rollback in a disposable registry.
    raw = (HERE / "skills/docs-evidence/SKILL.md").read_bytes()
    local = tmp_path / "fixture"
    local.mkdir()
    (local / "SKILL.md").write_bytes(raw)
    entry = next(s for s in entries if s["id"] == "docs-evidence").copy()
    entry["path"] = "SKILL.md"
    file = local / "registry.json"
    file.write_text(json.dumps({"skills": [entry]}))
    registry.export(file, entry["id"], "openhands", tmp_path / "versions")
    registry.activate_codex(file, entry["id"], tmp_path / "native", tmp_path / "versions")
    changed = raw + b"\nSynthetic reviewed update.\n"
    (local / "SKILL.md").write_bytes(changed)
    with pytest.raises(ValueError, match="drift"):
        registry.export(file, entry["id"], "openhands", tmp_path / "versions")
    entry.update(version="0.1.1", sha256=hashlib.sha256(changed).hexdigest())
    file.write_text(json.dumps({"skills": [entry]}))
    registry.export(file, entry["id"], "openhands", tmp_path / "versions")
    registry.activate_codex(file, entry["id"], tmp_path / "native", tmp_path / "versions")
    assert (tmp_path / "native/local-docs-evidence/SKILL.md").read_bytes() == changed
    registry.rollback_codex(entry["id"], tmp_path / "native", tmp_path / "versions")
    assert (tmp_path / "native/local-docs-evidence/SKILL.md").read_bytes() == raw
    old = tmp_path / "versions/openhands/docs-evidence/0.1.0/SKILL.md"
    assert old.read_bytes() == raw
    # Restoring the reviewed pointer is independent of adding a new executable tool.
    (local / "SKILL.md").write_bytes(old.read_bytes())
    entry.update(version="0.1.0", sha256=hashlib.sha256(raw).hexdigest())
    file.write_text(json.dumps({"skills": [entry]}))
    assert registry.resolve(file, entry["id"], "openhands")[1] == raw
