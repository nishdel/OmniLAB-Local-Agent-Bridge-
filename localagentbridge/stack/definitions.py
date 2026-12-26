"""Inventory complete source bundles without activating or granting their tools."""
import hashlib
import json
from pathlib import Path
import re
import tomllib

RUNTIMES = ('lab', 'openwebui', 'odysseus', 'opencode', 'openhands', 'codex')
EXCLUDED = {'.git', '.local', '__pycache__', 'node_modules', '.venv', 'venv', '.pytest_cache'}


def files(root):
    import os
    for parent, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [d for d in sorted(dirs) if d not in EXCLUDED and not
                   (Path(parent)/d).is_symlink() and not getattr(Path(parent)/d, 'is_junction', lambda: False)()]
        for name in sorted(names):
            path = Path(parent)/name
            if not path.is_symlink() and path.is_file():
                yield path


def inventory(sources):
    entries, missing = [], []
    for source in sources:
        root = Path(source['path']).resolve()
        if not root.is_dir():
            missing.append({'source': source['id'], 'reason': 'source_unavailable'})
            continue
        declared = source.get('definition_files')
        paths = [root/name for name in declared] if declared else files(root)
        for definition in paths:
            if not definition.resolve().is_relative_to(root) or definition.is_symlink():
                raise PermissionError('Definition escaped source')
            if not declared and definition.name not in {'SKILL.md', 'AGENTS.md'} and not (source['format'] == 'lab' and definition.suffix == '.toml'):
                continue
            raw = definition.read_bytes()
            if len(raw) > 1000000:
                raise ValueError('Definition exceeds inventory bound')
            text = raw.decode('utf-8-sig')
            info = tomllib.loads(text) if source['format'] == 'lab' else {}
            relative = definition.relative_to(root).as_posix()
            key = source['id'] + ':' + relative
            name = info.get('id') or (re.search(r'(?m)^name:\s*(.+)$', text).group(1).strip() if re.search(r'(?m)^name:\s*(.+)$', text) else definition.parent.name)
            bundle = []
            bundle_root = definition.parent
            paths = [definition] if definition.name == 'AGENTS.md' or source['format'] != 'skill' else files(bundle_root)
            for path in paths:
                content = path.read_bytes()
                if len(content) > 20 * 1024 * 1024:
                    raise ValueError('Supporting asset exceeds bundle bound')
                bundle.append({'path': path.relative_to(bundle_root).as_posix(),
                               'sha256': hashlib.sha256(content).hexdigest(), 'bytes': len(content)})
            bundled_tools = source.get('platform_tools', False)
            version = re.search(r'(?m)^version:\s*(.+)$', text)
            compatibility = {}
            for runtime in RUNTIMES:
                if bundled_tools and runtime != 'codex':
                    compatibility[runtime] = {'status': 'supervisor-only', 'reason': 'Requires platform tools/credentials; instructions do not implement them'}
                elif source['format'] == 'lab':
                    compatibility[runtime] = {'status': 'supported' if runtime == 'lab' else 'adapted',
                                              'reason': 'Canonical LAB definition; other clients use bounded registry API'}
                else:
                    compatibility[runtime] = {'status': 'instructions-only',
                                              'reason': 'Bundle available; executable dependencies require separate runtime approval'}
            bundle_hash = hashlib.sha256(json.dumps(bundle, sort_keys=True).encode()).hexdigest()
            entries.append({'id': key, 'original_id': name, 'version': info.get('version', version.group(1).strip() if version else source.get('version', 'unversioned')),
                            'source': source['id'], 'path': str(definition), 'kind': source['format'],
                            'sha256': hashlib.sha256(raw).hexdigest(), 'bundle_sha256': bundle_hash, 'files': bundle,
                            'capabilities': info.get('adapter', []), 'permissions_granted': False,
                            'compatibility': compatibility})
    return {'schema_version': 1, 'definitions': entries, 'missing_sources': missing,
            'complete': not missing, 'count': len(entries)}


def read_definition(manifest, key, runtime, relative_file=None):
    if runtime not in RUNTIMES:
        raise ValueError('Unknown runtime')
    row = next((r for r in manifest['definitions'] if r['id'] == key), None)
    if not row or row['compatibility'][runtime]['status'] in {'unsupported', 'supervisor-only'}:
        raise PermissionError('Definition requires its supported supervisor')
    path = Path(row['path'])
    for file in row['files']:
        candidate = path.parent / file['path']
        if not candidate.resolve().is_relative_to(path.parent.resolve()) or candidate.is_symlink():
            raise PermissionError('Bundle escaped source')
        if hashlib.sha256(candidate.read_bytes()).hexdigest() != file['sha256']:
            raise ValueError('Bundle changed; re-inventory and review before distribution')
    if relative_file is not None:
        file = next((f for f in row['files'] if f['path'] == relative_file), None)
        if not file or file['bytes'] > 128000:
            raise PermissionError('Supporting file is absent or requires operator bundle export')
        return {'id':key, 'file':relative_file, 'sha256':file['sha256'],
                'content':(path.parent/relative_file).read_text(encoding='utf-8-sig'), 'permissions_granted':False}
    return {'id': row['id'], 'original_id': row['original_id'], 'version': row['version'],
            'instructions': path.read_text(encoding='utf-8-sig'), 'sha256': row['sha256'],
            'files': row['files'], 'compatibility': row['compatibility'][runtime], 'permissions_granted': False}


def export_bundle(manifest, key, runtime, destination):
    row = next(r for r in manifest['definitions'] if r['id'] == key)
    read_definition(manifest, key, runtime)
    target = Path(destination) / runtime / hashlib.sha256(key.encode()).hexdigest()[:16] / row.get('bundle_sha256', row['sha256'])
    for file in row['files']:
        output = target / file['path']
        raw = (Path(row['path']).parent / file['path']).read_bytes()
        if output.exists() and output.read_bytes() != raw:
            raise ValueError('Immutable export changed')
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(raw)
    (target/'manifest.json').write_text(json.dumps({k: v for k, v in row.items() if k != 'path'}, indent=2), encoding='utf-8')
    return str(target)
