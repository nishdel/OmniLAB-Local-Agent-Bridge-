"""Operator commands. Approval is deliberately absent from application APIs."""
import argparse
import getpass
import json
from pathlib import Path
from .actions import Actions
from .definitions import inventory, export_bundle
from .memory import Memory
from .state import State


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--settings', required=True, type=Path)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('serve')
    commands.add_parser('status')
    commands.add_parser('inventory')
    recovery = commands.add_parser('reconcile-inference')
    recovery.add_argument('--id', required=True); recovery.add_argument('--model', required=True)
    recovery.add_argument('--digest', required=True)
    export = commands.add_parser('export-definition')
    export.add_argument('--id', required=True); export.add_argument('--runtime', required=True)
    export.add_argument('--destination', required=True, type=Path)
    imp = commands.add_parser('memory-import')
    imp.add_argument('--file', required=True, type=Path); imp.add_argument('--account', required=True)
    imp.add_argument('--source', choices=['openwebui', 'odysseus'], required=True)
    backup = commands.add_parser('memory-backup'); backup.add_argument('--destination', required=True, type=Path)
    inspect = commands.add_parser('inspect-request'); inspect.add_argument('--id', required=True)
    approve = commands.add_parser('approve'); approve.add_argument('--id', required=True); approve.add_argument('--digest', required=True)
    execute = commands.add_parser('execute'); execute.add_argument('--id', required=True); execute.add_argument('--digest', required=True)
    args = parser.parse_args()
    cfg = json.loads(args.settings.read_text(encoding='utf-8-sig'))
    if args.command == 'serve':
        from .server import serve
        serve(args.settings)
        return
    if args.command == 'inventory':
        result = inventory(cfg['definition_sources'])
        Path(cfg['definitions']).write_text(json.dumps(result, indent=2), encoding='utf-8')
        result = {'definitions': result['count'], 'complete': result['complete'], 'missing_sources': result['missing_sources']}
    elif args.command == 'export-definition':
        result = {'path': export_bundle(json.loads(Path(cfg['definitions']).read_text()), args.id, args.runtime, args.destination)}
    elif args.command == 'memory-import':
        result = Memory(cfg['memory']).import_records(args.account, args.source, json.loads(args.file.read_text(encoding='utf-8')))
    elif args.command == 'memory-backup':
        result = Memory(cfg['memory']).backup(args.destination)
    else:
        state = State(cfg['state'])
        if args.command == 'reconcile-inference':
            from .inference import reconcile
            result = reconcile(cfg['inference'], state, args.id, args.model, args.digest)
        elif args.command == 'status':
            result = state.overview()
        elif args.command == 'inspect-request':
            result = state.get(args.id)
        elif args.command == 'approve':
            record = state.approve(args.id, args.digest, getpass.getuser())
            result = {k: record[k] for k in ('id', 'kind', 'fingerprint', 'state', 'expires')}
        elif args.command == 'execute':
            request = state.get(args.id)
            if request['kind'] != 'windows_action':
                raise PermissionError('Approved cloud packets must be delivered through an explicitly selected supervisor; no cloud dispatcher')
            result = Actions(state, cfg.get('actions', {})).execute(args.id, args.digest)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
