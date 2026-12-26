"""Prepare private deployment settings from an existing approved knowledge registry.

Does not start containers, approve actions, migrate personal data or change Windows.
"""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from localagentbridge.stack.definitions import inventory
from localagentbridge.stack.state import State
from localagentbridge.stack.memory import Memory


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2), encoding='utf-8')


def prepare(root, source, knowledge, codex, companion):
    private = root/'private'
    private.mkdir(parents=True, exist_ok=True)
    if (private/'stack.json').exists():
        raise ValueError('Deployment exists; update reviewed settings explicitly')
    old = json.loads(knowledge.read_text(encoding='utf-8'))
    registry = json.loads(Path(old['registry']).read_text(encoding='utf-8'))
    definition_projects = [dict(project) for project in registry['sources']]
    current_files = next((p['files'] for p in registry['sources'] if p['id']=='omnilab-current'), [])
    for item in registry['sources']:
        if item['id'] in {'omnilab', 'omnilab-current'}:
            item['root'] = str(source)
        if item['id'] == 'omnilab-current' and 'docs/LOCAL-STACK.md' not in item['files']:
            item['files'].append('docs/LOCAL-STACK.md')
        if item['id'] == 'omnilab':
            item['files'] = list(dict.fromkeys([*item['files'], *current_files, 'docs/LOCAL-STACK.md']))
    write(private/'registry.json', registry)
    sources = [{'id': 'lab', 'path': str(source/'localagentbridge/definitions'), 'format': 'lab'},
               {'id': 'shared', 'path': str(source/'knowledge-system/skills'), 'format': 'skill'},
               {'id': 'codex-system', 'path': str(codex/'skills'), 'format': 'skill', 'platform_tools': True},
               {'id': 'codex-plugins', 'path': str(codex/'plugins/cache'), 'format': 'skill', 'platform_tools': True}]
    seen_skill_roots = set()
    for project in definition_projects + registry['sources']:
        for directory in ('.agents/skills', '.claude/skills', '.opencode/skills'):
            folder = Path(project['root'])/directory
            if folder.is_dir() and folder.resolve() not in seen_skill_roots:
                identity = project['id']+'-'+directory.replace('/', '-')
                if any(s['id']==identity for s in sources):
                    identity += '-'+hashlib.sha256(str(folder.resolve()).encode()).hexdigest()[:8]
                sources.append({'id':identity, 'path':str(folder), 'format':'skill'})
                seen_skill_roots.add(folder.resolve())
    policy_roots = {Path(project['root']).resolve() for project in definition_projects + registry['sources']}
    policy_roots.add(source.resolve())
    for folder in sorted(policy_roots):
        names = [name for name in ('AGENTS.md', 'CLAUDE.md') if (folder/name).is_file()]
        if names:
            sources.append({'id':'policy-'+hashlib.sha256(str(folder).encode()).hexdigest()[:12],
                            'path':str(folder), 'format':'policy', 'definition_files':names})
    report = inventory(sources)
    write(private/'definitions.json', report)
    runtimes = ('openwebui', 'odysseus', 'opencode', 'codex', 'openhands')
    tokens = {name: secrets.token_urlsafe(40) for name in runtimes}
    project_tokens = {name: secrets.token_urlsafe(40) for name in runtimes}
    base_ops = ['status', 'route', 'context', 'select.definition', 'definitions', 'definition', 'project', 'cloud.request', 'request.status', 'windows.catalog', 'windows.request']
    clients = []
    for runtime in runtimes:
        client = {'id': runtime, 'runtime': runtime, 'token': tokens[runtime], 'operations': list(base_ops),
                  'project_actions': ['projects', 'knowledge', 'skills', 'skill', 'outcomes']}
        if runtime == 'openwebui':
            client.update(account='owner', local_conversation=True)
            client['operations'] += ['memory.search', 'memory.propose']
        if runtime in {'opencode', 'codex'}:
            client['project_actions'] += ['create', 'status', 'files', 'read', 'edit', 'complete', 'diff', 'cancel', 'choose_fix']
        if runtime in {'openwebui', 'odysseus', 'opencode'}:
            client['operations'].append('inference')
            client['models'] = ['qwen3.5:9b', 'qwen3.8:27b', 'qwen3:4b-instruct']
        clients.append(client)
    controls = {'id': 'openwebui-controls', 'runtime': 'openwebui', 'token': secrets.token_urlsafe(40),
                'account': 'owner', 'local_conversation': True, 'operations': base_ops + ['memory.search', 'memory.command'],
                'project_actions': ['projects', 'knowledge', 'skills', 'skill', 'outcomes']}
    clients.append(controls)
    ui = {'id': 'monitor', 'runtime': 'lab', 'token': secrets.token_urlsafe(40), 'operations': ['status', 'telemetry']}
    clients.append(ui)
    import httpx
    with httpx.Client(base_url='http://127.0.0.1:11434', trust_env=False, timeout=10) as api:
        response = api.get('/api/tags'); response.raise_for_status()
        models = {m['name']: m for m in response.json()['models']}
    profiles = {}
    for name, context, output in [('qwen3.5:9b', 8192, 512), ('qwen3:4b-instruct', 4096, 512), ('qwen3.8:27b', 65536, 1536)]:
        profiles[name] = {'digest': models[name]['digest'], 'options': {'num_ctx': context, 'num_predict': output, 'temperature': 0},
                          'think': False, 'tools': True, 'keep_alive': '120s'}
        if name == 'qwen3.8:27b':
            profiles[name]['options'].update(num_gpu=28, draft_num_predict=4)
            profiles[name]['minimum_available_bytes'] = 24*1024**3
        else:
            profiles[name]['options']['num_thread'] = 6
    decision_key = secrets.token_urlsafe(40)
    settings = {'schema_version': 1, 'port': 4373, 'state': str(root/'state'), 'memory': str(root/'memory'),
                'definitions': str(private/'definitions.json'), 'definition_sources': sources, 'clients': clients,
                'projects': {'url': 'http://127.0.0.1:4372', 'tokens': project_tokens},
                'actions': {}, 'routing': {'enabled': True, 'shadow': True, 'endpoint': 'http://127.0.0.1:8017',
                    'model': 'jevos-v5', 'api_key': decision_key, 'health_digest': 'qualification_pending', 'timeout_seconds':10,
                    'threshold': .9, 'margin': .2, 'candidates': [
                    {'id': 'project-search', 'description': 'Find and discuss canonical repository documentation', 'clients': list(runtimes)},
                    {'id': 'skill-catalog', 'description': 'Discover existing agents or skills', 'clients': list(runtimes)},
                    {'id': 'status', 'description': 'Read application or task status', 'clients': list(runtimes)},
                    {'id': 'coding-review', 'description': 'Prepare a bounded coding task for independent supervisor review', 'clients': list(runtimes)}]},
                'inference': {'reservation_stores': [str(companion)], 'models': profiles, 'minimum_available_bytes': 6*1024**3}}
    write(private/'stack.json', settings)
    State(root/'state'); Memory(root/'memory')
    project = {'registry': str(private/'registry.json'), 'state': str(root/'project-tasks'), 'knowledge_state': str(root/'knowledge/state'),
               'skills_registry': str(source/'knowledge-system/skills/registry.json'), 'port': 4372,
               'stop_nonce': secrets.token_urlsafe(32),
               'clients': [{'origin': r, 'token': project_tokens[r]} for r in runtimes]}
    write(private/'project-service.json', project)
    library = {**old, 'registry': str(private/'registry.json')}
    write(root/'knowledge/runtime.json', library)
    for runtime in ('odysseus', 'opencode', 'codex'):
        write(private/(runtime+'-mcp.json'), {'url': 'http://coding-relay:4373' if runtime == 'opencode' else 'http://127.0.0.1:4373', 'token': tokens[runtime],
                    'session': 'lab-'+runtime, 'personal_memory': False})
    (private/'decision.env').write_text('JEV_API_KEY='+decision_key+'\n')
    # Secrets remain private and never appear in generated public manifests.
    env = {'PRIVATE_DIR': private.as_posix(), 'DECISION_MODEL_DIR': (root/'models/model').as_posix(),
           'CODING_WORKSPACE': (root/'coding-pilot').as_posix(),
           'DECISION_IMAGE': subprocess.check_output(['docker','image','inspect','lab-decision:jevos-v5','--format','{{.Id}}'],text=True).strip(),
           'OPENCODE_IMAGE': subprocess.check_output(['docker','image','inspect','lab-opencode:1.19.5','--format','{{.Id}}'],text=True).strip(),
           'RUNTIME_DIR': (root/'runtime').as_posix()}
    (private/'compose.env').write_text(''.join(k+'='+v+'\n' for k,v in env.items()))
    (private/'opencode.env').write_text('OPENCODE_SERVER_PASSWORD='+secrets.token_urlsafe(32)+'\n')
    (private/'odysseus.env').write_text('AUTH_ENABLED=true\nLOCALHOST_BYPASS=false\nODYSSEUS_INPROCESS_POLLERS=0\nODYSSEUS_INPROCESS_TASKS=0\n')
    write(private/'opencode.json', {'$schema': 'https://opencode.ai/config.json', 'autoupdate': False,
        'model': 'lab/qwen3.8:27b', 'small_model': 'lab/qwen3.8:27b', 'enabled_providers':['lab'],
        'mcp':{'lab':{'type':'local','command':['python','/opt/lab/client.py','--client','/etc/lab-mcp.json'],'enabled':True,'timeout':30000}},
        'provider': {'lab': {'npm': '@ai-sdk/openai-compatible', 'name': 'LAB local Ollama',
            'options': {'baseURL': 'http://coding-relay:4373/v1', 'apiKey': tokens['opencode']},
            'models': {'qwen3.8:27b': {'name': 'Qwen27 resource qualification pending', 'limit': {'context': 65536, 'output': 1536}},
                       'qwen3:4b-instruct': {'name': 'Local utility', 'limit': {'context': 4096, 'output': 512}}}}},
        'permission': {'*': 'deny', 'lab_*':'allow',
            'read': {'*':'deny', '/workspace/*':'allow', '*.env*':'deny', '*/.git/*':'deny', '/etc/*':'deny'},
            'glob':'allow', 'grep':'allow',
            'edit': {'*':'deny', '/workspace/*':'ask', **{pattern:'deny' for pattern in
                ('*/AGENTS.md','*/SKILL.md','*/CLAUDE.md','*/.agents/*','*/.claude/*','*/.opencode/*','*/.git/*','*/opencode.json*')}},
            'bash':'deny', 'external_directory':'deny', 'webfetch':'deny', 'websearch':'deny'}})
    write(root/'evidence/prepared.json', {'definitions': report['count'], 'sources_complete': report['complete'],
        'memory_owner': 'lab', 'cloud_handoff': 'ask', 'runtime_pins': env, 'deployed': False})
    print(json.dumps({'prepared': True, 'definitions': report['count'], 'images': [env['DECISION_IMAGE'],env['OPENCODE_IMAGE']]}))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('root','source','knowledge','codex','companion'): p.add_argument('--'+name, required=True, type=Path)
    a=p.parse_args(); prepare(**vars(a))
