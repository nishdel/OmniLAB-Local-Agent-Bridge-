"""Exact approved native actions; applications cannot supply shell programs."""
import hashlib
import os
from pathlib import Path
import subprocess
from .state import digest


def file_hash(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def confined(root, value, exists=True):
    root, path = Path(root).resolve(), Path(value)
    if not path.is_absolute():
        path = root / path
    if not path.resolve().is_relative_to(root) or path.resolve() == root:
        raise PermissionError('Action escapes approved scope')
    current = path
    while current != root:
        if current.is_symlink() or getattr(current, 'is_junction', lambda: False)():
            raise PermissionError('Action targets a reparse point')
        current = current.parent
    if exists and not path.is_file():
        raise ValueError('Expected an existing file')
    return path.resolve()


class Actions:
    def __init__(self, state, catalog):
        self.state, self.catalog = state, catalog

    def prepare(self, client, action_id, parameters, request_id=None):
        action = self.catalog.get(action_id)
        if not action or client not in action['clients']:
            raise PermissionError('Action is not registered for this application')
        if set(parameters) != set(action.get('parameters', [])):
            raise ValueError('Unexpected action parameters')
        kind = action['kind']
        payload = {'action_id': action_id, 'catalog_digest': digest(action), 'kind': kind}
        if kind in {'launch', 'install', 'setting'}:
            # Command, cwd, arguments and privilege are authored in the trusted catalog.
            if parameters:
                raise ValueError('Executable actions have exact catalog arguments')
            executable = Path(action['executable']).resolve()
            actual_hash = file_hash(executable)
            if actual_hash != action['sha256']:
                raise ValueError('Executable identity changed')
            payload.update(executable=str(executable), sha256=actual_hash, argv=action.get('argv', []),
                           cwd=action.get('cwd', str(executable.parent)), elevated=action.get('elevated', False),
                           files=action.get('files', {}))
            for filename, expected in payload['files'].items():
                if file_hash(filename) != expected:
                    raise ValueError('Action supporting file changed')
        elif kind in {'copy', 'move'}:
            source = confined(action['root'], parameters['source'])
            target = confined(action['root'], parameters['destination'], exists=False)
            if target.exists():
                raise ValueError('Destination exists; overwrites are not approved')
            payload.update(source=str(source), destination=str(target), sha256=file_hash(source), root=action['root'])
        else:
            raise ValueError('Unsupported native action; no general shell')
        return self.state.request('windows_action', client, payload, request_id)

    def execute(self, request_id, expected_digest):
        import shutil
        request = self.state.get(request_id)
        payload = request['payload']
        action = self.catalog.get(payload['action_id'])
        if not action or digest(action) != payload['catalog_digest']:
            raise PermissionError('Action catalog changed after approval')
        if payload['kind'] in {'launch', 'install', 'setting'}:
            if file_hash(payload['executable']) != payload['sha256']:
                raise PermissionError('Executable changed after approval')
            for filename, expected in payload.get('files', {}).items():
                if file_hash(filename) != expected:
                    raise PermissionError('Action supporting file changed after approval')
            if payload['elevated'] and os.name != 'nt':
                raise PermissionError('Windows elevation requires the native Windows runner')
        else:
            source = confined(payload['root'], payload['source'])
            target = confined(payload['root'], payload['destination'], exists=False)
            if target.exists() or file_hash(source) != payload['sha256']:
                raise PermissionError('File state changed after approval')
        self.state.claim(request_id, expected_digest, 'windows_action')
        try:
            if payload['kind'] in {'copy', 'move'}:
                # Exclusive creation prevents an intervening file from being overwritten.
                with source.open('rb') as inp, target.open('xb') as out:
                    shutil.copyfileobj(inp, out)
                if file_hash(target) != payload['sha256']:
                    raise ValueError('Copied file failed verification')
                if payload['kind'] == 'move':
                    if file_hash(source) != payload['sha256']:
                        raise ValueError('Source changed; copied destination retained, source not removed')
                    source.unlink()
                result = {'verified': True}
            elif payload['elevated']:
                result = elevated_run(payload, min(1800, action.get('timeout', 300)))
            elif payload['kind'] == 'launch':
                child = subprocess.Popen([payload['executable'], *payload['argv']], cwd=payload['cwd'],
                                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                         creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                result = {'pid': child.pid, 'launched': True}
            else:
                child = subprocess.run([payload['executable'], *payload['argv']], cwd=payload['cwd'],
                                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       timeout=min(1800, action.get('timeout', 300)),
                                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                result = {'returncode': child.returncode}
                if child.returncode:
                    raise RuntimeError('Native action reported failure')
            self.state.finish(request_id, 'completed', result)
            return result
        except Exception as error:
            # An installer may have changed the machine before failing. Never replay it.
            self.state.finish(request_id, 'uncertain', {'error': type(error).__name__, 'automatic_retry': False})
            raise


def elevated_run(payload, timeout):
    """Windows displays UAC after LAB's exact approval. No shell or credential bypass."""
    import win32api
    import win32event
    import win32process
    from win32com.shell import shell, shellcon
    launched = shell.ShellExecuteEx(fMask=shellcon.SEE_MASK_NOCLOSEPROCESS,
        lpVerb='runas', lpFile=payload['executable'],
        lpParameters=subprocess.list2cmdline(payload['argv']), lpDirectory=payload['cwd'], nShow=0)
    handle = launched['hProcess']
    try:
        if win32event.WaitForSingleObject(handle, timeout*1000) != win32event.WAIT_OBJECT_0:
            raise TimeoutError('Elevated action remains uncertain; do not replay it')
        code = win32process.GetExitCodeProcess(handle)
        if code:
            raise RuntimeError('Elevated native action reported failure')
        return {'returncode': code, 'elevated': True}
    finally:
        win32api.CloseHandle(handle)
