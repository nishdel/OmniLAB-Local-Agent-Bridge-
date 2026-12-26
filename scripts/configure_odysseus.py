"""Register the scoped LAB adapter with an existing, backed-up native Odysseus pilot."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import httpx


def configure(root, installation, owner):
    import win32crypt
    cfg = json.loads((root/'private/stack.json').read_text())
    manifest = json.loads((root/'runtime-manifest.json').read_text())
    runtime = root/manifest.get('directory','runtime')
    adapter_name = 'LAB shared context '+runtime.name
    token = next(c['token'] for c in cfg['clients'] if c['id'] == 'odysseus')
    credentials = json.loads(win32crypt.CryptUnprotectData((installation/'config/initial-credentials.dpapi').read_bytes(), None, None, None, 1)[1])
    backup = root/'backups/odysseus-before-adapter.db'
    if not backup.exists():
        with closing(sqlite3.connect(installation/'data/app.db')) as source, closing(sqlite3.connect(backup)) as target:
            source.backup(target)
    with httpx.Client(base_url='http://127.0.0.1:7000', trust_env=False, timeout=45, headers={'Connection':'close'}) as api:
        api.post('/api/auth/login', json={'username':'admin', 'password':credentials['admin']}).raise_for_status()
        old = api.get('/api/model-endpoints'); old.raise_for_status()
        backup = root/'backups/odysseus-endpoints.json'
        if not backup.exists(): backup.write_text(json.dumps(old.json()))
        existing = next((x for x in old.json() if x['name']=='LAB shared local gateway'), None)
        if existing:
            endpoint = existing['id']
        else:
            result = api.post('/api/model-endpoints', data={'name':'LAB shared local gateway', 'base_url':'http://127.0.0.1:4373/v1',
                'api_key':token, 'endpoint_kind':'local', 'supports_tools':'true', 'shared':'true', 'require_models':'true',
                'model_refresh_mode':'manual', 'pinned_models':json.dumps(['qwen3.5:9b'])})
            result.raise_for_status(); endpoint = result.json()['id']
        servers = api.get('/api/mcp/servers'); servers.raise_for_status()
        for server in servers.json():
            if server['name'].startswith('LAB shared context') and server['name'] != adapter_name and server.get('is_enabled'):
                api.patch('/api/mcp/servers/'+server['id'],data={'is_enabled':'false'}).raise_for_status()
        if not any(x['name'] == adapter_name for x in servers.json()):
            result = api.post('/api/mcp/servers', data={'name':adapter_name, 'transport':'stdio', 'command':sys.executable,
                'args':json.dumps(['-m','localagentbridge.stack.mcp','--client',str(root/'private/odysseus-mcp.json')]),
                'env':json.dumps({'PYTHONPATH':str(runtime), 'PYTHONNOUSERSITE':'1', 'PYTHONDONTWRITEBYTECODE':'1'})})
            result.raise_for_status()
        result = api.get('/api/auth/features'); result.raise_for_status()
        backup = root/'backups/odysseus-features.json'
        if not backup.exists(): backup.write_text(json.dumps(result.json()))
        api.post('/api/auth/features', json={'memory':False}).raise_for_status()
        for row in old.json():
            if row['id'] != endpoint and row.get('is_enabled'):
                api.patch('/api/model-endpoints/'+row['id'], json={'is_enabled':False}).raise_for_status()
        status = api.get('/api/mcp/servers').json()
        api.post('/api/auth/logout').raise_for_status()
        api.post('/api/auth/login', json={'username':owner, 'password':credentials[owner]}).raise_for_status()
        for key,value in {'default_model':'qwen3.5:9b','default_endpoint_id':endpoint,'auto_memory':False,
                          'auto_skills':False,'tasks_enabled':False,'foreground_fallback_enabled':False}.items():
            api.put('/api/prefs/'+key, json={'value':value}).raise_for_status()
        api.post('/api/auth/logout').raise_for_status()
    evidence = {'endpoint':endpoint, 'mcp_connected':any(x['name']==adapter_name and x['status']=='connected' for x in status),
                'adapter':adapter_name,
                'native_memory_feature':False, 'promoted':False,
                'remaining_gates':['continuous voice', 'native memory API writer enforcement', 'live quality acceptance']}
    (root/'evidence/odysseus-adapter.json').write_text(json.dumps(evidence,indent=2))
    print(json.dumps(evidence))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deployment', type=Path, required=True)
    parser.add_argument('--installation', type=Path, required=True)
    parser.add_argument('--owner', required=True)
    args = parser.parse_args()
    configure(args.deployment, args.installation, args.owner)
