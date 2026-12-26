"""Run inside the existing owner-authorized container after staging private client settings."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path('/app/backend/data/lab-stack')
sys.path.insert(0, '/app/backend/data/local-knowledge')
from openwebui_admin import api


def main():
    cfg = json.loads((ROOT/'client.json').read_text())
    backups = ROOT/('backup-'+str(int(time.time())))
    backups.mkdir()
    with closing(sqlite3.connect('/app/backend/data/webui.db')) as original, closing(sqlite3.connect(backups/'webui.db')) as backup:
        original.backup(backup)
        before = {table: original.execute('SELECT COUNT(*) FROM '+table).fetchone()[0] for table in ('chat', 'memory')}
    with api() as client:
        user = client.get('/auths/'); user.raise_for_status()
        assert user.json()['id'] == cfg['owner_id']
        response = client.get('/configs/export'); response.raise_for_status(); settings = response.json()
        (backups/'config.json').write_text(json.dumps(settings))
        response = client.get('/functions/export'); response.raise_for_status()
        (backups/'functions.json').write_text(json.dumps(response.json()))
        # Export through the application's supported API before disabling its native writer.
        response = client.get('/memories/')
        if response.status_code in (403,404) and before['memory'] == 0:
            memories = []
        else:
            response.raise_for_status(); memories = response.json()
        (backups/'memories.json').write_text(json.dumps(memories))
        if memories:
            raise ValueError('Import the exported memories through LAB and verify hashes before rerunning cutover')
        for key in ('memories.enable', 'memories.system_context.enable', 'memories.background_review.enable',
                    'openai.enable', 'direct.enable', 'direct.integrations.enable',
                    'task.title.enable', 'task.tags.enable', 'task.follow_up.enable'):
            settings[key] = False
        settings['ollama.base_urls'] = [cfg['url']]
        settings['ollama.api_configs'] = {'0': {'key': cfg['read_token'], 'enable': True}}
        response = client.post('/configs/import', json={'config': settings}); response.raise_for_status()
        old_path = Path('/app/backend/data/local-knowledge/config.json')
        legacy = json.loads(old_path.read_text()); (backups/'legacy-config.json').write_text(json.dumps(legacy))
        legacy.update(shared_local_profiles=cfg['local_profiles'], shared_local_models=cfg['local_models'], shared_ollama_urls=[cfg['url']])
        old_path.write_text(json.dumps(legacy))
        if cfg.get('project_client'):
            project_path = Path('/app/backend/data/local-knowledge/project-client.json')
            if project_path.exists():
                (backups/'project-client.json').write_bytes(project_path.read_bytes())
            project_path.write_text(json.dumps(cfg['project_client']))
        for identity, filename, title, globally in (
            ('local_knowledge_privacy','openwebui_filter.py','Local knowledge privacy boundary',True),
            ('local_knowledge_controls','openwebui_pipe.py','LAB Shared Knowledge and Memory',False),
            ('lab_local_evidence','openwebui_retrieval.py','LAB Local Evidence',True)):
            old = client.get('/functions/id/'+identity)
            payload = {'id': identity, 'name': title, 'content': (ROOT/filename).read_text(),
                       'meta': {'description':'LAB shared adapters/1.0; reviewed local operations only'}}
            path = '/functions/create' if old.status_code in (401,404) else '/functions/id/'+identity+'/update'
            response = client.post(path, json=payload); response.raise_for_status(); record=response.json()
            if globally and not record.get('is_global'):
                client.post('/functions/id/'+identity+'/toggle/global').raise_for_status()
            if not record.get('is_active'):
                client.post('/functions/id/'+identity+'/toggle').raise_for_status()
        after = client.get('/configs/export'); after.raise_for_status()
        assert after.json()['memories.enable'] is False
    result = {'backup':str(backups), 'before':before, 'memory_owner':'lab', 'native_memory_writers':False}
    (ROOT/'cutover.json').write_text(json.dumps(result,indent=2)); print(json.dumps(result))


if __name__ == '__main__':
    main()
