"""Exact identifier fallback over existing approved snapshots; no new index/model."""
import hashlib
from pathlib import Path, PurePosixPath
import re


def exact_document_hits(query, root, lease, citations):
    identifiers = re.findall(r'\b[A-Za-z][\w-]*(?:\.[A-Za-z][\w.-]*|_[A-Za-z][\w-]*)\b', query[:500])
    if not identifiers:
        return None  # Natural-language questions keep native semantic retrieval.
    needles = [re.compile(r'(?<![\w.-])' + re.escape(value) + r'(?![\w.-])', re.I) for value in identifiers]
    rows, seen, total = [], set(), 0
    for file_id, citation in citations.items():
        source, name = citation['source'], citation['path']
        live = lease['sources'].get(source, {})
        generation = live.get('generation', '')
        if live.get('status') != 'staged' or not re.fullmatch('[0-9a-f]{64}', generation):
            continue
        if name.startswith('openwiki/') and not live.get('wiki_status', '').startswith('COMPLETE'):
            continue
        if (source, name) in seen:
            continue
        seen.add((source, name))
        relative = PurePosixPath(name)
        if relative.is_absolute() or '..' in relative.parts or '\\' in name or ':' in name or not re.fullmatch(r'[a-z0-9-]+', source):
            raise PermissionError('Invalid citation path')
        base = (Path(root) / 'snapshots' / source / generation / 'docs').resolve()
        path = base / name
        if path.is_symlink() or not path.resolve().is_relative_to(base) or path.stat().st_size > 512 * 1024:
            raise PermissionError('Unsafe snapshot file')
        raw = path.read_bytes()
        total += len(raw)
        if total > 32 * 1024 * 1024 or len(seen) > 3000:
            raise ValueError('Exact lookup exceeds its bounded source scope')
        if hashlib.sha256(raw).hexdigest() != citation['sha256']:
            raise ValueError('Snapshot differs from completed index')
        content = raw.decode('utf-8-sig')
        matches = [needle.search(content) for needle in needles]
        if all(matches):
            start = max(0, matches[0].start() - 300)
            rows.append((content[start:start+1800], {'file_id': file_id}))
    return rows[:3]
