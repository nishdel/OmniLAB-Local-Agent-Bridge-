"""One account-scoped memory authority. Original conversations stay in their apps."""
from contextlib import contextmanager
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import time
import uuid


def bounded(value, maximum=4000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum or '\x00' in value:
        raise ValueError('Invalid bounded text')
    return value.strip()


class Memory:
    def __init__(self, directory):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / 'memory.sqlite3'
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS memories(id TEXT PRIMARY KEY, account TEXT NOT NULL,
                    content TEXT NOT NULL, revision INTEGER NOT NULL, state TEXT NOT NULL,
                    created REAL NOT NULL, updated REAL NOT NULL, provenance TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS sources(account TEXT NOT NULL, app TEXT NOT NULL,
                    source_id TEXT NOT NULL, source_hash TEXT NOT NULL, memory_id TEXT NOT NULL,
                    PRIMARY KEY(account,app,source_id));
                CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, memory_id TEXT NOT NULL,
                    revision INTEGER NOT NULL, event TEXT NOT NULL, at REAL NOT NULL);
            ''')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            with db:
                db.row_factory = sqlite3.Row
                yield db
        finally:
            db.close()

    def add(self, account, content, *, explicit=False, provenance=None):
        account, content = bounded(account, 200), bounded(content)
        key, now = str(uuid.uuid4()), time.time()
        provenance = provenance or {}
        if provenance.get('temporary') or provenance.get('no_memory'):
            raise PermissionError('This conversation is excluded from memory')
        # Provenance has only source references, never hidden reasoning or transcripts.
        if set(provenance) - {'app', 'chat_id', 'message_id', 'source_hash', 'temporary', 'no_memory', 'imported_at'}:
            raise ValueError('Unsupported provenance')
        with self.connect() as db:
            if db.execute('SELECT COUNT(*) FROM memories WHERE account=?', (account,)).fetchone()[0] >= 10000:
                raise ValueError('Memory capacity reached')
            db.execute('INSERT INTO memories VALUES(?,?,?,?,?,?,?,?)',
                       (key, account, content, 1, 'active' if explicit else 'pending', now, now, json.dumps(provenance)))
        return self.get(account, key)

    def get(self, account, key):
        with self.connect() as db:
            row = db.execute('SELECT * FROM memories WHERE id=? AND account=?', (key, account)).fetchone()
        if not row:
            raise PermissionError('Unknown memory')
        result = dict(row)
        result['provenance'] = json.loads(result['provenance'])
        return result

    def search(self, account, query='', *, pending=False):
        if not isinstance(query, str) or len(query) > 1000:
            raise ValueError('Invalid query')
        terms = query.casefold().split()[:20]
        with self.connect() as db:
            rows = [dict(r) for r in db.execute('SELECT id,content,revision,state,updated,provenance '
                    'FROM memories WHERE account=? AND state=? ORDER BY updated DESC LIMIT 10000',
                    (account, 'pending' if pending else 'active'))]
        rows = [(sum(t in row['content'].casefold() for t in terms), row) for row in rows]
        rows.sort(key=lambda pair: (-pair[0], -pair[1]['updated']))
        return [{**row, 'content': row['content'][:1000], 'provenance': json.loads(row['provenance'])}
                for score, row in rows if score or not terms][:8]

    def change(self, account, key, revision, action, content=None):
        if action not in {'correct', 'forget', 'accept', 'reject'} or type(revision) is not int:
            raise ValueError('Invalid memory operation')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT * FROM memories WHERE account=? AND id=?', (account, key)).fetchone()
            if not row or row['revision'] != revision or row['state'] in {'forgotten', 'rejected'}:
                raise ValueError('Unknown, stale or withdrawn memory')
            if action in {'accept', 'reject'} and row['state'] != 'pending':
                raise ValueError('Only pending memories can be reviewed')
            state = {'forget': 'forgotten', 'reject': 'rejected'}.get(action, 'active')
            new_content = bounded(content) if action == 'correct' else row['content']
            if state in {'forgotten', 'rejected'}:
                new_content = ''  # Tombstone preserves identity, not deleted content.
            db.execute('UPDATE memories SET content=?,revision=revision+1,state=?,updated=? WHERE id=?',
                       (new_content, state, time.time(), key))
            db.execute('INSERT INTO history(memory_id,revision,event,at) VALUES(?,?,?,?)',
                       (key, revision + 1, action, time.time()))
        return self.get(account, key)

    def import_records(self, account, app, records):
        """Idempotent migration. Conflicting later source edits require reconciliation."""
        if app not in {'openwebui', 'odysseus'} or not isinstance(records, list) or len(records) > 10000:
            raise ValueError('Invalid migration source')
        counts = {'imported': 0, 'unchanged': 0, 'suppressed': 0, 'conflicts': 0}
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            for record in records:
                source_id = bounded(record['id'], 200)
                content = bounded(record['content'])
                content_hash = hashlib.sha256(content.encode()).hexdigest()
                old = db.execute('SELECT s.*,m.state FROM sources s JOIN memories m ON m.id=s.memory_id '
                                 'WHERE s.account=? AND s.app=? AND s.source_id=?', (account, app, source_id)).fetchone()
                if old:
                    counts['suppressed' if old['state'] in {'forgotten', 'rejected'} else
                           'unchanged' if old['source_hash'] == content_hash else 'conflicts'] += 1
                    continue
                key, now = str(uuid.uuid4()), time.time()
                provenance = {'app': app, 'message_id': source_id, 'source_hash': content_hash, 'imported_at': now}
                created = record.get('created_at', now)
                updated = record.get('updated_at', created)
                if type(created) not in (int, float) or type(updated) not in (int, float) or not math.isfinite(created) or not math.isfinite(updated):
                    raise ValueError('Invalid source timestamp')
                db.execute('INSERT INTO memories VALUES(?,?,?,?,?,?,?,?)',
                           (key, account, content, 1, 'active', created, updated, json.dumps(provenance)))
                db.execute('INSERT INTO sources VALUES(?,?,?,?,?)', (account, app, source_id, content_hash, key))
                counts['imported'] += 1
        return counts

    def backup(self, destination):
        destination = Path(destination)
        if destination.exists():
            raise ValueError('Refusing to overwrite a backup')
        with self.connect() as source, sqlite3.connect(destination) as target:
            source.backup(target)
        return {'bytes': destination.stat().st_size, 'sha256': hashlib.sha256(destination.read_bytes()).hexdigest()}
