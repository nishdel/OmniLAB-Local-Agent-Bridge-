"""Publish an explicitly reviewed, project-only task handoff as Markdown.

This is a workflow checkpoint, not a session scraper or automatic acceptance.
The caller supplies the review. No personal chat/memory import is supported.
"""
import argparse
import json
from pathlib import Path
import re

from catalog import SECRET, atomic_json, confined, digest, now


def record(packet, repository, output):
    if packet.get("scope") != "project" or packet.get("review", {}).get("status") != "accepted":
        raise PermissionError("Only explicitly reviewed project outcomes can be shared")
    if packet.get("review", {}).get("reviewer") not in {"codex", "human"}:
        raise PermissionError("Independent supervisor review is required")
    if packet.get("origin") not in {"codex", "local-agent", "human"}:
        raise ValueError("Unknown outcome origin")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", packet.get("id", "")):
        raise ValueError("Invalid outcome ID")
    required = {"changes", "decisions", "tests", "blockers", "revision", "evidence", "claims", "created_at"}
    if not required <= packet.keys() or SECRET.search(json.dumps(packet)):
        raise ValueError("Incomplete or quarantined handoff")
    verified = []
    for relative in packet["evidence"]:
        file = confined(repository.resolve(), relative)
        if not file.is_file() or file.stat().st_size > 512 * 1024:
            raise ValueError("Evidence is absent or exceeds the allowed bound")
        verified.append({"path": relative, "sha256": digest(file.read_bytes())})
    for claim in packet["claims"]:
        if claim.get("kind") not in {"documented_fact", "observed_test", "decision", "proposal"}:
            raise ValueError("Claims must distinguish fact, observation, decision and proposal")
        if claim["kind"] in {"documented_fact", "observed_test"} and not claim.get("evidence"):
            raise ValueError("Factual claims require evidence references")
        if claim["kind"] == "observed_test" and not claim.get("executed_at"):
            raise ValueError("Observed tests need actual execution time")
        if any(ref not in packet["evidence"] for ref in claim.get("evidence", [])):
            raise ValueError("Unknown claim evidence")
    output.mkdir(parents=True, exist_ok=True)
    target = output / (packet["id"] + ".json")
    if target.exists():
        raise ValueError("Existing outcome is immutable; create a superseding record")
    packet = {**packet, "evidence_hashes": verified, "recorded_at": now()}
    atomic_json(target, packet)
    lines = ["# " + packet.get("title", packet["id"]), "", f"Source revision: `{packet['revision']}`.",
             f"Origin: {packet['origin']}; reviewed by {packet['review']['reviewer']}. Recorded: {packet['recorded_at']}.", ""]
    for field in ["changes", "decisions", "tests", "blockers"]:
        lines += ["## " + field.title(), ""] + ["- " + item for item in packet[field]] + [""]
    lines += ["## Classified claims", ""]
    for claim in packet["claims"]:
        lines += [f"- **{claim['kind']}**: {claim['text']}"]
    lines += ["", "## Evidence", ""]
    lines += [f"- `{v['path']}` — SHA-256 `{v['sha256']}`" for v in verified]
    (output / (packet["id"] + ".md")).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"id": packet["id"], "status": "recorded", "claims": len(packet["claims"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(record(json.loads(args.packet.read_text(encoding="utf-8")), args.repository, args.output)))


if __name__ == "__main__":
    main()
