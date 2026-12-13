from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from typing import Any
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))
from jianying.project_control import ProjectControlError, apply_operations, begin_external_edit, finish_external_edit, inspect_project, read_transaction, rollback_transaction
from jianying.plan_builder import build_from_plan
from jianying.verification import verify_render, verify_structure
try:
    from scripts.aheng_runtime import inherited_package_operation
    from scripts.visual_diversity import VisualDiversityError, assert_plan_delivery_diversity
except ImportError:
    from aheng_runtime import inherited_package_operation
    from visual_diversity import VisualDiversityError, assert_plan_delivery_diversity

def _compact_data(command: str, data: Any) -> Any:
    if not isinstance(data, dict):
        return data
    if command == 'build':
        keys = ('project', 'package', 'draft_path', 'transaction_dir', 'build_result_path', 'body_duration_us', 'total_duration_us', 'nodes', 'captions', 'visuals', 'planned_visuals', 'aroll_materials', 'original_voice_nodes', 'tts_backends', 'native_templates', 'registered')
        return {key: data.get(key) for key in keys if key in data}
    if command == 'REDACTED_9402':
        return data
    if command in {'apply', 'REDACTED_9403', 'REDACTED_9404'}:
        manifest = data.get('manifest', {}) if isinstance(data.get('manifest'), dict) else {}
        return {'transaction_dir': data.get('transaction_dir'), 'status': manifest.get('status'), 'target': manifest.get('target'), 'external_edit': manifest.get('external_edit', False), 'tree_changes': len(manifest.get('tree_changes', []))}
    return data

def _emit(ok: bool, code: str, reason: str, data: Any=None, *, command: str='', verbose: bool=False) -> int:
    payload = data if verbose else _compact_data(command, data)
    print(json.dumps({'ok': ok, 'code': code, 'reason': reason, 'data': payload}, ensure_ascii=False))
    return 0 if ok else 1

def _read_operations(path: Path) -> list[dict[str, Any]] | dict[str, Any]:
    payload = json.loads(path.read_text(encoding='utf-8-sig'))
    if isinstance(payload, dict) and 'packaging' in payload:
        return payload
    operations = payload.get('operations') if isinstance(payload, dict) else payload
    if not isinstance(operations, list) or not all((isinstance(item, dict) for item in operations)):
        raise ProjectControlError('REDACTED_9405')
    return operations

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='REDACTED_9406')
    parser.add_argument('REDACTED_8824', action='store_true', help='REDACTED_9407')
    subparsers = parser.add_subparsers(dest='command', required=True)
    inspect_parser = subparsers.add_parser('inspect', help='REDACTED_9408')
    inspect_parser.add_argument('REDACTED_1233', type=Path, required=True)
    apply_parser = subparsers.add_parser('apply', help='REDACTED_9409')
    apply_parser.add_argument('REDACTED_1233', type=Path, required=True)
    apply_parser.add_argument('REDACTED_9410', type=Path, required=True)
    apply_parser.add_argument('REDACTED_3414', type=Path, required=True)
    apply_parser.add_argument('REDACTED_9411', default='apply')
    apply_parser.add_argument('REDACTED_9412', action='store_true', help='REDACTED_9413')
    external_start_parser = subparsers.add_parser('REDACTED_9403', help='REDACTED_9414')
    external_start_parser.add_argument('REDACTED_1233', type=Path, required=True)
    external_start_parser.add_argument('REDACTED_3414', type=Path, required=True)
    external_start_parser.add_argument('REDACTED_9411', default='REDACTED_9415')
    external_finish_parser = subparsers.add_parser('REDACTED_9404', help='REDACTED_9416')
    external_finish_parser.add_argument('REDACTED_8860', type=Path, required=True)
    build_parser = subparsers.add_parser('build', help='REDACTED_9417')
    build_parser.add_argument('REDACTED_3413', type=Path, required=True)
    build_parser.add_argument('REDACTED_3414', type=Path, required=True)
    build_parser.add_argument('REDACTED_3415', help=argparse.SUPPRESS)
    build_parser.add_argument('REDACTED_3416', action='store_true', help=argparse.SUPPRESS)
    diff_parser = subparsers.add_parser('diff', help='REDACTED_9418')
    diff_parser.add_argument('REDACTED_8860', type=Path, required=True)
    rollback_parser = subparsers.add_parser('rollback', help='REDACTED_9419')
    rollback_parser.add_argument('REDACTED_8860', type=Path, required=True)
    structure_parser = subparsers.add_parser('REDACTED_9420', help='REDACTED_9421')
    structure_parser.add_argument('REDACTED_1233', type=Path, required=True)
    render_parser = subparsers.add_parser('REDACTED_9402', help='REDACTED_9422')
    render_parser.add_argument('REDACTED_9423', type=Path, required=True)
    render_parser.add_argument('REDACTED_9424', type=int, default=1080)
    render_parser.add_argument('REDACTED_9425', type=int, default=1920)
    return parser

def main(argv: list[str] | None=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == 'inspect':
            return _emit(True, 'PROJECT_VALID', 'REDACTED_9426', inspect_project(args.draft), command=args.command, verbose=args.verbose)
        if args.command == 'apply':
            transaction = apply_operations(args.draft, _read_operations(args.operations), history_root=args.history, label=args.label, native=args.native)
            return _emit(True, 'TRANSACTION_COMMITTED', 'REDACTED_9427', {'transaction_dir': str(transaction.directory), 'manifest': transaction.manifest}, command=args.command, verbose=args.verbose)
        if args.command == 'REDACTED_9403':
            transaction = begin_external_edit(args.draft, history_root=args.history, label=args.label)
            return _emit(True, 'EXTERNAL_EDIT_PREPARED', 'REDACTED_9428', {'transaction_dir': str(transaction.directory), 'manifest': transaction.manifest}, command=args.command, verbose=args.verbose)
        if args.command == 'REDACTED_9404':
            transaction = finish_external_edit(args.transaction)
            return _emit(True, 'EXTERNAL_EDIT_COMMITTED', 'REDACTED_9429', {'transaction_dir': str(transaction.directory), 'manifest': transaction.manifest}, command=args.command, verbose=args.verbose)
        if args.command == 'build':
            parent_audit = None
            if args.parent_audited_package:
                if not inherited_package_operation(args.parent_audited_package):
                    raise ProjectControlError('REDACTED_9430')
                if not args.parent_audit_from_stdin:
                    raise ProjectControlError('REDACTED_9431')
                try:
                    parent_audit = json.loads(sys.stdin.read())
                except json.JSONDecodeError as exc:
                    raise ProjectControlError(f'REDACTED_9432{exc}') from exc
            else:
                if args.parent_audit_from_stdin:
                    raise ProjectControlError('REDACTED_9433')
                assert_plan_delivery_diversity(args.plan)
            transaction, result = build_from_plan(args.plan, history_root=args.history, parent_audit=parent_audit)
            result['transaction_id'] = transaction.transaction_id
            return _emit(True, 'PLAN_BUILT', 'REDACTED_9434', result, command=args.command, verbose=args.verbose)
        if args.command == 'diff':
            transaction = read_transaction(args.transaction)
            return _emit(True, 'TRANSACTION_READ', 'REDACTED_9435', transaction.manifest, command=args.command, verbose=args.verbose)
        if args.command == 'REDACTED_9420':
            result = verify_structure(args.draft)
            return _emit(result['passed'], 'STRUCTURE_VERIFIED' if result['passed'] else 'STRUCTURE_FAILED', 'REDACTED_9436', result, command=args.command, verbose=args.verbose)
        if args.command == 'REDACTED_9402':
            result = verify_render(args.render, expected_width=args.width, expected_height=args.height)
            return _emit(result['passed'], 'RENDER_VERIFIED' if result['passed'] else 'RENDER_CHECK_FAILED', 'REDACTED_9437', result, command=args.command, verbose=args.verbose)
        transaction = rollback_transaction(args.transaction)
        return _emit(True, 'TRANSACTION_ROLLED_BACK', 'REDACTED_9438', transaction.manifest, command=args.command, verbose=args.verbose)
    except (OSError, UnicodeError, json.JSONDecodeError, ProjectControlError, VisualDiversityError) as exc:
        return _emit(False, 'PROJECT_CONTROL_ERROR', str(exc))
    except Exception as exc:
        return _emit(False, 'UNEXPECTED_ERROR', f'{type(exc).__name__}: {exc}')
if __name__ == '__main__':
    sys.exit(main())
