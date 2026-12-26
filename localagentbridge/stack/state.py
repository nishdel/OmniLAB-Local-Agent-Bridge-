"""Private durable metadata; never persist prompts in the operational event log."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
import time
import uuid


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class State:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / 'stack.sqlite3'
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, at REAL NOT NULL,
                    kind TEXT NOT NULL, client TEXT NOT NULL, metadata TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY, kind TEXT NOT NULL,
                    client TEXT NOT NULL, fingerprint TEXT NOT NULL, payload TEXT NOT NULL,
                    state TEXT NOT NULL, created REAL NOT NULL, expires REAL NOT NULL,
                    result TEXT, approved_by TEXT);
                CREATE TABLE IF NOT EXISTS schema_version(version INTEGER PRIMARY KEY);
                INSERT OR IGNORE INTO schema_version VALUES(1);
            ''')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            with db:
                db.row_factory = sqlite3.Row
                db.execute('PRAGMA foreign_keys=ON')
                yield db
        finally:
            db.close()

    def event(self, kind, client, **metadata):
        # A caller cannot accidentally add transcript/secret fields to metadata.
        allowed = {'task_id', 'session_id', 'model', 'model_digest', 'policy_revision',
                   'route', 'source', 'reason', 'elapsed_ms', 'input_tokens', 'output_tokens',
                   'selected_ids', 'context_ids', 'request_id', 'status', 'count',
                   'total_ms', 'provider', 'coverage', 'context_bytes', 'approval_wait_ms'}
        if metadata.keys() - allowed:
            raise ValueError('Unsupported telemetry field')
        with self.connect() as db:
            if db.execute('SELECT COUNT(*) FROM events').fetchone()[0] >= 100000:
                raise ValueError('Stack telemetry capacity reached; archive explicitly')
            db.execute('INSERT INTO events VALUES(?,?,?,?,?)',
                       (uuid.uuid4().hex, time.time(), kind, client, canonical(metadata)))

    def request(self, kind, client, payload, request_id=None, lifetime=900):
        if kind not in {'cloud_handoff', 'windows_action'}:
            raise ValueError('Unsupported request kind')
        request_id = request_id or str(uuid.uuid4())
        uuid.UUID(request_id)
        fingerprint = digest({'kind': kind, 'client': client, 'payload': payload})
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT * FROM requests WHERE id=?', (request_id,)).fetchone()
            if old:
                if old['fingerprint'] != fingerprint:
                    raise ValueError('Request ID already names different content')
            else:
                db.execute('INSERT INTO requests VALUES(?,?,?,?,?,?,?,?,?,?)',
                           (request_id, kind, client, fingerprint, canonical(payload), 'pending',
                            time.time(), time.time() + min(900, max(1, lifetime)), None, None))
        return self.get(request_id, client)

    def get(self, request_id, client=None):
        with self.connect() as db:
            row = db.execute('SELECT * FROM requests WHERE id=?', (request_id,)).fetchone()
        if not row or (client is not None and row['client'] != client):
            raise PermissionError('Unknown request')
        result = dict(row)
        result['payload'] = json.loads(result['payload'])
        if result['state'] in {'pending', 'approved'} and result['expires'] < time.time():
            result['state'] = 'expired'
        return result

    def approve(self, request_id, expected_digest, operator):
        # Operator-only API. Never exposed through application HTTP/MCP clients.
        with self.connect() as db:
            changed = db.execute('UPDATE requests SET state=?,approved_by=? WHERE id=? AND '
                                 'fingerprint=? AND state=? AND expires>?',
                                 ('approved', operator, request_id, expected_digest, 'pending', time.time()))
            if changed.rowcount != 1:
                raise PermissionError('Approval is stale, expired or already consumed')
        return self.get(request_id)

    def claim(self, request_id, expected_digest, kind):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT * FROM requests WHERE id=?', (request_id,)).fetchone()
            if not row or row['kind'] != kind or row['fingerprint'] != expected_digest or row['state'] != 'approved' or row['expires'] < time.time():
                raise PermissionError('An exact, unexpired approval is required')
            db.execute("UPDATE requests SET state='executing' WHERE id=?", (request_id,))
        return self.get(request_id)

    def finish(self, request_id, status, result):
        if status not in {'completed', 'failed', 'uncertain'}:
            raise ValueError('Invalid terminal state')
        with self.connect() as db:
            if db.execute('UPDATE requests SET state=?,result=? WHERE id=? AND state=?',
                          (status, canonical(result), request_id, 'executing')).rowcount != 1:
                raise ValueError('Request is not executing')

    def overview(self):
        with self.connect() as db:
            events = [dict(r) for r in db.execute('SELECT * FROM events ORDER BY at DESC LIMIT 100')]
            pending = [dict(r) for r in db.execute('SELECT id,kind,client,state,created,expires '
                                                  'FROM requests ORDER BY created DESC LIMIT 50')]
        for event in events:
            event['metadata'] = json.loads(event['metadata'])
        return {'events': events, 'requests': pending, 'cloud_tokens_saved': None,
                'savings_basis': 'Requires equivalent accepted baseline and complete attributable cloud usage'}
