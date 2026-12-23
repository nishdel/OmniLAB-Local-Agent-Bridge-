"""Verify approved instruction-only skills and export one selected version.

No runtime is reconfigured and no skill grants an executable capability. A
native runtime import must still be confirmed independently.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re


def safe_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", value):
        raise ValueError("Invalid skill identifier")
    return value


def resolve(registry, skill_id, runtime):
    safe_id(skill_id)
    registry = Path(registry).resolve()
    data = json.loads(registry.read_text(encoding="utf-8"))
    skill = next((s for s in data["skills"] if s["id"] == skill_id), None)
    if not skill or skill["status"] != "reviewed" or runtime not in skill["runtimes"]:
        raise PermissionError("Skill/version is not approved for this runtime")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", skill["version"]):
        raise ValueError("Invalid skill version")
    if runtime not in {"codex", "openwebui", "local-advisory", "openhands"}:
        raise ValueError("Unsupported runtime")
    file = (registry.parent / skill["path"]).resolve()
    if not file.is_relative_to(registry.parent):
        raise ValueError("Skill path outside registry")
    raw = file.read_bytes()
    if hashlib.sha256(raw).hexdigest() != skill["sha256"]:
        raise ValueError("Skill drift detected; review and version before distribution")
    text = raw.decode("utf-8")
    if not re.match(r"---\r?\nname: [a-z0-9-]+\r?\ndescription: .+\r?\n---", text):
        raise ValueError("Invalid skill metadata")
    return skill, raw


def export(registry, skill_id, runtime, destination):
    skill, raw = resolve(registry, skill_id, runtime)
    # Versioned bundles are immutable. Runtime activation is separate, reversible
    # selection of a previously exported version; existing versions never change.
    root = Path(destination).resolve()
    folder = root / runtime / skill_id / skill["version"]
    if not folder.resolve().is_relative_to(root):
        raise ValueError("Invalid export destination")
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / "SKILL.md"
    if file.exists() and file.read_bytes() != raw:
        raise ValueError("Refusing to overwrite an existing version")
    file.write_bytes(raw)
    manifest = {"id": skill_id, "version": skill["version"], "sha256": skill["sha256"],
                "runtime": runtime, "permissions": skill["permissions"], "tools": skill["tools"],
                "activation": "not_activated", "instruction_only": True}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def activate_codex(registry, skill_id, skills_dir, archive):
    skill, raw = resolve(registry, skill_id, "codex")
    export(registry, skill_id, "codex", archive)
    folder = Path(skills_dir) / ("local-" + skill_id)
    folder.mkdir(parents=True, exist_ok=True)
    file, marker = folder / "SKILL.md", folder / ".managed.json"
    previous = json.loads(marker.read_text(encoding="utf-8")) if marker.exists() else None
    if file.exists() and (not previous or hashlib.sha256(file.read_bytes()).hexdigest() != previous["sha256"]):
        raise ValueError("Existing unmanaged or modified skill; preserve it and review")
    if previous:
        prior = Path(archive) / "codex" / skill_id / previous["version"] / "SKILL.md"
        if not prior.exists() or hashlib.sha256(prior.read_bytes()).hexdigest() != previous["sha256"]:
            raise ValueError("Prior version missing; rollback must remain possible")
    file.write_bytes(raw)
    marker.write_text(json.dumps({"id": skill_id, "version": skill["version"], "sha256": skill["sha256"],
                                 "previous": previous and {k: previous[k] for k in ['version', 'sha256']}}, indent=2))
    return {"id": skill_id, "version": skill["version"], "native_path": str(file), "permissions_granted": False}


def rollback_codex(skill_id, skills_dir, archive):
    safe_id(skill_id)
    folder = Path(skills_dir) / ("local-" + skill_id)
    file, marker = folder / "SKILL.md", folder / ".managed.json"
    current = json.loads(marker.read_text(encoding="utf-8"))
    previous = current.get("previous")
    if not previous or hashlib.sha256(file.read_bytes()).hexdigest() != current["sha256"]:
        raise ValueError("No verified managed previous version")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", previous["version"]):
        raise ValueError("Invalid archived version")
    raw = (Path(archive) / "codex" / skill_id / previous["version"] / "SKILL.md").read_bytes()
    if hashlib.sha256(raw).hexdigest() != previous["sha256"]:
        raise ValueError("Archived version changed")
    file.write_bytes(raw)
    marker.write_text(json.dumps({"id": skill_id, **previous, "previous": None}, indent=2))
    return {"id": skill_id, "restored_version": previous["version"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["list", "verify", "export", "activate-codex", "rollback-codex"])
    parser.add_argument("--registry", type=Path, default=Path(__file__).with_name("skills") / "registry.json")
    parser.add_argument("--runtime", choices=["codex", "openwebui", "local-advisory", "openhands"], default="codex")
    parser.add_argument("--skill")
    parser.add_argument("--destination", type=Path)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    if args.action in {"activate-codex", "rollback-codex"}:
        if not args.skill or not args.destination or not args.archive:
            parser.error("Activation/rollback requires skill, destination and archive")
        action = activate_codex if args.action == "activate-codex" else rollback_codex
        positional = [args.registry] if args.action == "activate-codex" else []
        print(json.dumps(action(*positional, args.skill, args.destination, args.archive), indent=2))
    elif args.action == "export":
        if not args.skill or not args.destination:
            parser.error("Export requires a selected skill and destination")
        print(json.dumps(export(args.registry, args.skill, args.runtime, args.destination), indent=2))
    else:
        entries = json.loads(args.registry.read_text(encoding="utf-8"))["skills"]
        rows = []
        for item in entries:
            if args.runtime in item["runtimes"] and (not args.skill or args.skill == item["id"]):
                resolve(args.registry, item["id"], args.runtime)
                rows.append({"id": item["id"], "version": item["version"], "description": item["description"], "permissions": item["permissions"]})
        print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
