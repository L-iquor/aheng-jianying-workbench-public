from __future__ import annotations
import argparse
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from typing import Any
try:
    from scripts.aheng_runtime import inherited_package_operation, package_operation_lease, run_jianying_producer, JIANYING_SLOT_SECONDS, check_jianying_producer_deadline, process_failure_detail
    from scripts.content_package_gate import assert_operation_running, current_registered_export, guard_package, record_exports, record_technical_qa, resolve_current_artifacts, verified_export_cover, _expected_output_slots
    from scripts.jianying_ui_operator import _home_draft_search_query, _plan_export_contract
    from scripts.technical_qa_cache import cache_path, run_and_cache
except ImportError:
    from aheng_runtime import inherited_package_operation, package_operation_lease, run_jianying_producer, JIANYING_SLOT_SECONDS, check_jianying_producer_deadline, process_failure_detail
    from content_package_gate import assert_operation_running, current_registered_export, guard_package, record_exports, record_technical_qa, resolve_current_artifacts, verified_export_cover, _expected_output_slots
    from jianying_ui_operator import _home_draft_search_query, _plan_export_contract
    from technical_qa_cache import cache_path, run_and_cache
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
OPERATOR = WORKSPACE_ROOT / 'scripts' / 'jianying_ui_operator.py'

def _output_scope(active: dict[str, Any]) -> tuple[int, tuple[str, ...]]:
    required = tuple((str(slot).strip().upper() for slot in active.get('required_slots', []) if str(slot).strip()))
    expected_count = int(active.get('expected_count', 0))
    if not required or expected_count != len(required):
        raise RuntimeError('REDACTED_4600')
    return (expected_count, tuple(sorted(_expected_output_slots(active))))

def _exported_slots(active: dict[str, Any]) -> set[str]:
    exports = active.get('evidence', {}).get('exports', {})
    result: set[str] = set()
    if not isinstance(exports, dict):
        return result
    for export in exports.values():
        if not isinstance(export, dict):
            continue
        project = export.get('jianying_project')
        slot = str(project.get('slot', '')).strip().upper() if isinstance(project, dict) else ''
        if slot and current_registered_export(active, slot) is not None:
            result.add(slot)
    return result

def _assert_same_output_scope(package: str, expected: tuple[int, tuple[str, ...]]) -> None:
    current = guard_package(package, 'render')
    if _output_scope(current) != expected:
        raise RuntimeError('REDACTED_4601')

def requested_output_scope(active: dict[str, Any], contracts: list[dict[str, Any]]) -> dict[str, Any]:
    expected_count, allowed_slots = _output_scope(active)
    slots = [str(contract.get('slot', '')).strip().upper() for contract in contracts]
    unknown = [slot for slot in slots if slot not in allowed_slots]
    already_exported = [slot for slot in slots if slot in _exported_slots(active)]
    if unknown:
        raise RuntimeError(f'REDACTED_4602{unknown}')
    if already_exported:
        raise RuntimeError(f'REDACTED_4603{already_exported}')
    return {'requested_slots': slots, 'package_expected_count': expected_count, 'package_required_slots': list(active.get('required_slots', [])), 'package_extra_slots': list(active.get('extra_slots', [])), 'package_allowed_slots': list(allowed_slots), 'existing_exported_slots': sorted(_exported_slots(active))}

def preflight_batch(package: str, plan_paths: list[Path], *, require_render_owner: bool=False, defer_cover: bool=False, stages_already_resolved: bool=False, retain_internal_handoff: bool=False) -> list[dict[str, Any]]:
    if not plan_paths:
        raise RuntimeError('REDACTED_4604')
    active = guard_package(package, 'render' if require_render_owner else 'build')
    contracts = [_plan_export_contract(path, active, allow_existing_export=True, stages_already_resolved=stages_already_resolved) for path in plan_paths]
    if not retain_internal_handoff:
        for contract in contracts:
            for key in [value for value in contract if value.startswith('_')]:
                contract.pop(key, None)
    slots = [contract['slot'] for contract in contracts]
    projects = [contract['project'] for contract in contracts]
    queries = [_home_draft_search_query(project) for project in projects]
    if len(set(slots)) != len(slots):
        raise RuntimeError(f'REDACTED_4605{slots}')
    if len(set(projects)) != len(projects):
        raise RuntimeError(f'REDACTED_4606{projects}')
    if any((not query.strip() for query in queries)) or len(set(queries)) != len(queries):
        raise RuntimeError(f'REDACTED_4607{dict(zip(projects, queries))}')
    requested_output_scope(active, contracts)
    for slot in slots:
        verified_export_cover(active, slot, active['evidence']['jianying_projects'][slot], defer_cover=defer_cover)
    return [{**contract, 'home_search_query': query} for contract, query in zip(contracts, queries)]

def _sidecar_command(value: str) -> list[str]:
    try:
        command = json.loads(value)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f'REDACTED_4608{exc}') from exc
    if not isinstance(command, list) or not command or any((not isinstance(item, str) or not item for item in command)):
        raise RuntimeError('REDACTED_4609')
    return command

def _run_command(command: list[str], timeout: float, *, stdin_text: str | None=None, jianying_producer: bool=False) -> dict[str, Any]:
    started = time.perf_counter()
    if jianying_producer:
        try:
            completed = run_jianying_producer(command, cwd=WORKSPACE_ROOT, input=stdin_text, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"REDACTED_4610{getattr(exc, 'producer_pid', None)}REDACTED_4611{exc.output!r}REDACTED_4612{exc.stderr!r}") from exc
        if completed.returncode:
            raise RuntimeError(f'REDACTED_4613{completed.returncode}REDACTED_4614{process_failure_detail(completed.stdout, completed.stderr)}')
        return {'command': command, 'returncode': completed.returncode, 'stdout': completed.stdout.strip(), 'stderr': completed.stderr.strip(), 'elapsed_seconds': round(time.perf_counter() - started, 3)}
    with tempfile.TemporaryDirectory(prefix='REDACTED_4615') as temporary:
        output_root = Path(temporary)
        stdout_path = output_root / 'stdout.log'
        stderr_path = output_root / 'stderr.log'
        with stdout_path.open('w', encoding='utf-8', errors='replace') as stdout_file, stderr_path.open('w', encoding='utf-8', errors='replace') as stderr_file:
            process = subprocess.Popen(command, cwd=WORKSPACE_ROOT, stdin=subprocess.PIPE if stdin_text is not None else None, stdout=stdout_file, stderr=stderr_file, text=True, encoding='utf-8', errors='replace')
            if stdin_text is not None and process.stdin is not None:
                try:
                    process.stdin.write(stdin_text)
                    process.stdin.close()
                except BrokenPipeError:
                    pass
            while process.poll() is None:
                now = time.perf_counter()
                if now - started >= timeout:
                    subprocess.run(['taskkill', 'REDACTED_1700', str(process.pid), 'REDACTED_1701', 'REDACTED_1702'], capture_output=True, text=True, check=False)
                    process.wait()
                    raise RuntimeError(f'REDACTED_4616{timeout:.0f}REDACTED_4617')
                time.sleep(0.25)
        stdout = stdout_path.read_text(encoding='utf-8', errors='replace')
        stderr = stderr_path.read_text(encoding='utf-8', errors='replace')
    result = {'command': command, 'returncode': process.returncode, 'stdout': stdout.strip(), 'stderr': stderr.strip(), 'elapsed_seconds': round(time.perf_counter() - started, 3)}
    if process.returncode != 0:
        raise RuntimeError(f"REDACTED_4618{process.returncode}REDACTED_4614{process_failure_detail(result['stdout'], result['stderr'])}")
    return result

def _export_command(package: str, contract: dict[str, Any], *, wait: float, duration_tolerance: float, keep_open: bool=False, stages_already_resolved: bool=True, preflight_contract_from_stdin: bool=False) -> list[str]:
    evidence_dir = Path(contract['package_root']) / 'QA' / 'REDACTED_4619' / contract['slot']
    command = [sys.executable, str(OPERATOR), 'REDACTED_4620', package, 'REDACTED_4621', 'render', 'REDACTED_4622', 'REDACTED_3413', contract['plan'], 'REDACTED_4623', str(wait), 'REDACTED_4624', str(duration_tolerance), 'REDACTED_3569', str(evidence_dir)]
    if keep_open:
        command.append('REDACTED_4625')
    if stages_already_resolved:
        command.append('REDACTED_4626')
    if preflight_contract_from_stdin:
        command.append('REDACTED_4627')
    return command

def register_export_and_submit_qa(package: str, slot: str, video: Path, package_root: Path, executor: ThreadPoolExecutor, *, defer_cover: bool=False, user_quote: str='', source: str='', stages_already_resolved: bool=False) -> Future[dict[str, Any]]:
    record_exports(package, [video], defer_cover=defer_cover, user_quote=user_quote, source=source, stages_already_resolved=stages_already_resolved)
    return executor.submit(run_and_cache, video, package_root / 'REDACTED_1325' / f'{slot}_copy.json', cache_path(package_root, slot))

def record_batch_technical_qa(package: str, qa_results: dict[str, dict[str, Any]], *, plans_already_resolved: bool=False) -> bool:
    if not qa_results or guard_package(package, 'render').get('stage') != 'exported':
        return False
    record_technical_qa(package, slots=list(qa_results), plans_already_resolved=plans_already_resolved, precomputed_results=qa_results)
    return guard_package(package, 'review').get('stage') == 'technical_qa_passed'

def run_batch(package: str, plan_paths: list[Path], *, wait: float=2.0, duration_tolerance: float=0.1, qa_workers: int=2, sidecar_json: list[str] | None=None, defer_cover: bool=False, user_quote: str='', source: str='', stages_already_resolved: bool=False) -> dict[str, Any]:
    if qa_workers < 1:
        raise RuntimeError('REDACTED_4628')
    batch_started = time.perf_counter()
    if not stages_already_resolved:
        active = guard_package(package, 'render')
        slots = [path.stem.strip().upper() for path in plan_paths]
        resolution = resolve_current_artifacts(package, slots, package_root=active['root'])
        gaps = [row for row in resolution.get('unfinished', []) if isinstance(row, dict) and row.get('stage') in {'execution', 'project_registration'} and (row.get('slot') in slots)]
        if gaps:
            raise RuntimeError('REDACTED_4629' + json.dumps(gaps, ensure_ascii=False))
    preflight_started = time.perf_counter()
    contracts = preflight_batch(package, plan_paths, require_render_owner=True, defer_cover=defer_cover, stages_already_resolved=True, retain_internal_handoff=True)
    preflight_seconds = time.perf_counter() - preflight_started
    active = guard_package(package, 'render')
    package_scope = _output_scope(active)
    output_scope = requested_output_scope(active, contracts)
    sidecars = [_sidecar_command(value) for value in sidecar_json or []]
    package_root = Path(contracts[0]['package_root'])
    exports: list[dict[str, Any]] = []
    qa_results: dict[str, dict[str, Any]] = {}
    sidecar_results: list[dict[str, Any]] = []
    qa_futures: dict[Future[dict[str, Any]], str] = {}
    sidecar_futures: list[Future[dict[str, Any]]] = []
    with ThreadPoolExecutor(max_workers=max(1, qa_workers + len(sidecars)), thread_name_prefix='REDACTED_4630') as executor:
        for command in sidecars:
            sidecar_futures.append(executor.submit(_run_command, command, 3600.0))
        render_started = time.perf_counter()
        sidecars_joined = False
        for index, contract in enumerate(contracts):
            check_jianying_producer_deadline()
            assert_operation_running(package)
            _assert_same_output_scope(package, package_scope)
            if contract.get('existing_export_requires_registration'):
                export_result = {'command': [], 'returncode': 0, 'stdout': '', 'stderr': '', 'elapsed_seconds': 0.0, 'reused_existing_export': True}
            else:
                command = _export_command(package, contract, wait=wait, duration_tolerance=duration_tolerance, keep_open=True, stages_already_resolved=not sidecars, preflight_contract_from_stdin=not sidecars)
                export_result = _run_command(command, JIANYING_SLOT_SECONDS, jianying_producer=True, stdin_text=json.dumps(contract, ensure_ascii=False, separators=(',', ':')) if not sidecars else None)
            expected_export = Path(contract['expected_export'])
            if not expected_export.is_file():
                raise RuntimeError(f"REDACTED_1433{contract['slot']}REDACTED_4631{expected_export}")
            exports.append({'slot': contract['slot'], **export_result})
            if not sidecars_joined:
                for future in sidecar_futures:
                    sidecar_results.append(future.result())
                sidecars_joined = True
            future = register_export_and_submit_qa(package, contract['slot'], expected_export, package_root, executor, defer_cover=defer_cover, user_quote=user_quote, source=source, stages_already_resolved=not sidecars)
            qa_futures[future] = contract['slot']
        render_seconds = time.perf_counter() - render_started
        qa_join_started = time.perf_counter()
        for future in as_completed(qa_futures):
            slot = qa_futures[future]
            qa_results[slot] = future.result()
        qa_join_seconds = time.perf_counter() - qa_join_started
    package_technical_qa_recorded = record_batch_technical_qa(package, qa_results, plans_already_resolved=not sidecars)
    public_contracts = [{key: value for key, value in contract.items() if not key.startswith('_')} for contract in contracts]
    return {'ok': True, 'package': package, 'contracts': public_contracts, 'exports': exports, 'technical_qa': [qa_results[contract['slot']] for contract in contracts], 'REDACTED_4632': package_technical_qa_recorded, 'sidecars': sidecar_results, 'render_owner_reacquisitions': 0, 'output_scope': output_scope, 'timing': {'preflight_seconds': round(preflight_seconds, 3), 'serial_render_seconds': round(render_seconds, 3), 'qa_tail_seconds': round(qa_join_seconds, 3), 'total_seconds': round(time.perf_counter() - batch_started, 3)}}

def main(argv: list[str] | None=None) -> int:
    parser = argparse.ArgumentParser(description='REDACTED_4633')
    parser.add_argument('command', choices=('preflight', 'run'))
    parser.add_argument('REDACTED_4620', required=True)
    parser.add_argument('REDACTED_3413', action='append', type=Path, required=True)
    parser.add_argument('REDACTED_4623', type=float, default=2.0)
    parser.add_argument('REDACTED_4624', type=float, default=0.1)
    parser.add_argument('REDACTED_4634', type=int, default=2)
    parser.add_argument('REDACTED_4635', action='append', default=[], help='REDACTED_4636')
    parser.add_argument('REDACTED_4637', action='store_true')
    parser.add_argument('REDACTED_1901', default='')
    parser.add_argument('REDACTED_1181', default='')
    parser.add_argument('REDACTED_4626', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.command == 'preflight':
        result: Any = {'ok': True, 'contracts': preflight_batch(args.package, args.plan)}
    else:
        if args.stages_resolved_by_parent and (not inherited_package_operation(args.package)):
            parser.error('REDACTED_4638')
        with package_operation_lease(args.package, 'REDACTED_4619'):
            result = run_batch(args.package, args.plan, wait=args.wait, duration_tolerance=args.duration_tolerance, qa_workers=args.qa_workers, sidecar_json=args.sidecar_json, defer_cover=args.defer_cover, user_quote=args.user_quote, source=args.source, stages_already_resolved=args.stages_resolved_by_parent)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
