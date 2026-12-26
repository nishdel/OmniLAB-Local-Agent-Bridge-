"""Read-only operational metadata, without opening memory or request payloads."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3


def read_status(path):
    result = {'status': 'not_configured', 'events': [], 'requests': [], 'cloud_tokens_saved': None,
              'savings_basis': 'Equivalent accepted baseline and full attributable cloud costs required'}
    if path is None:
        return result
    try:
        with closing(sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True, timeout=1)) as db:
            db.row_factory = sqlite3.Row
            result['events'] = [dict(r) for r in db.execute('SELECT at,kind,client,metadata FROM events ORDER BY at DESC LIMIT 50')]
            result['requests'] = [dict(r) for r in db.execute('SELECT id,kind,client,state,expires FROM requests ORDER BY created DESC LIMIT 20')]
        for event in result['events']:
            event['metadata'] = json.loads(event['metadata'])
        result['status'] = 'recorded_metadata'
    except (OSError, sqlite3.Error, ValueError):
        result.update(status='unavailable', events=[], requests=[])
    return result
