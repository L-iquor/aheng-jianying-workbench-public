from __future__ import annotations
if __name__ == '__main__' and (not globals().get('_AHENG_LOCKED_ENTRY')):
    try:
        from scripts.aheng_code_identity import run_locked_entry
    except ImportError:
        from aheng_code_identity import run_locked_entry
    run_locked_entry(__file__)
    raise SystemExit(0)
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable
try:
    from scripts import aheng_workflow
    from scripts.aheng_code_identity import production_code_scope
    from scripts.aheng_copy_authoring import content_model_launch_arguments, resolve_codex_executable
    from scripts.aheng_speech_events import query_saved_speech_event
    from scripts.content_package_gate import current_operation_for_package, _registered_package, load_state, pause_current_operation
except ImportError:
    import aheng_workflow
    from aheng_code_identity import production_code_scope
    from aheng_copy_authoring import content_model_launch_arguments, resolve_codex_executable
    from aheng_speech_events import query_saved_speech_event
    from content_package_gate import current_operation_for_package, _registered_package, load_state, pause_current_operation
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = WORKSPACE_ROOT / 'config' / 'aheng_controlled_production.json'
_COPY_DRAFT_PAIR_DIVERSITY_ERROR = re.compile('REDACTED_4278')

def _controlled_result_projection(result: dict[str, Any]) -> dict[str, Any]:
    projected = dict(result)
    review_items = projected.pop('transcription_review', [])
    if isinstance(review_items, list) and review_items:
        event_ids = list(dict.fromkeys((str(item.get('event_id', '')).strip() for item in review_items if isinstance(item, dict) and str(item.get('event_id', '')).strip())))
        summary: dict[str, Any] = {'count': len(review_items), 'event_ids': event_ids, 'details_tool': 'speech_event'}
        if projected.get('needs_user_decision'):
            summary['items'] = [{key: item[key] for key in ('event_id', 'character_start', 'character_end', 'original_text_version', 'question') if key in item} for item in review_items if isinstance(item, dict)]
        projected['transcription_review_summary'] = summary
    diagnostics = projected.get('diagnostics')
    if isinstance(diagnostics, dict):
        compact_diagnostics: dict[str, Any] = {}
        for key, value in diagnostics.items():
            if not isinstance(value, dict):
                compact_diagnostics[key] = value
                continue
            row = dict(value)
            row.pop('details_tail', None)
            compact_diagnostics[key] = row
        projected['diagnostics'] = compact_diagnostics
    return projected

def _invalid_copy_draft_slots(details: list[str], allowed_slots: list[str]) -> dict[str, list[str]]:
    allowed = {str(slot).strip().upper() for slot in allowed_slots}
    invalid: dict[str, list[str]] = {}
    unbound_duplicate_errors: list[str] = []
    for detail in details:
        pair_match = _COPY_DRAFT_PAIR_DIVERSITY_ERROR.match(detail)
        if pair_match:
            pair_slots = [slot.strip().upper() for slot in pair_match.group(1).split(',')]
            if len(pair_slots) < 2 or any((slot not in allowed for slot in pair_slots)):
                raise RuntimeError('REDACTED_4279')
            for slot in pair_slots:
                invalid.setdefault(slot, []).append(detail)
            continue
        if detail == 'REDACTED_4280':
            unbound_duplicate_errors.append(detail)
            continue
        slot, separator, _tail = detail.partition(':')
        slot = slot.strip().upper()
        if separator and slot in allowed and ('REDACTED_4281' in detail or 'REDACTED_4282' in detail):
            invalid.setdefault(slot, []).append(detail)
            continue
        raise RuntimeError('REDACTED_4283')
    if not invalid:
        raise RuntimeError('REDACTED_4284')
    for detail in unbound_duplicate_errors:
        for slot in invalid:
            invalid[slot].append(detail)
    return invalid

def _uncommitted_direction_failure_slots(package_root: Path, operation_id: str, direction_task_id: str, allowed_slots: list[str]) -> dict[str, list[str]]:
    gaps_path = package_root / 'REDACTED_1301' / 'workflow-gaps.json'
    if not gaps_path.is_file():
        raise RuntimeError('REDACTED_4285')
    document = json.loads(gaps_path.read_text(encoding='utf-8-sig'))
    issue = next((row for row in reversed(document.get('gaps', [])) if isinstance(row, dict) and row.get('operation_id') == operation_id and (row.get('phase') == 'direction') and (row.get('origin_stage') == 'direction') and (row.get('kind') == 'creative_contract_violation')), None)
    if issue is None:
        raise RuntimeError('REDACTED_4285')
    details = str(issue.get('details', ''))
    payload_start = details.find('REDACTED_4286')
    if payload_start < 0:
        raise RuntimeError('REDACTED_4287')
    try:
        error = json.loads(details[payload_start:])['error']
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError('REDACTED_4288') from exc
    if error.get('code') != 'creative_contract_violation' or error.get('stage') != 'direction' or error.get('function') != 'validate_creative_result':
        raise RuntimeError('REDACTED_4289')
    result_path = Path(str(error.get('result_path', ''))).expanduser().resolve()
    runtime = (package_root / 'REDACTED_1301').resolve()
    if result_path.parent != runtime or not result_path.name.startswith(f'REDACTED_2332{direction_task_id}-') or (not result_path.is_file()):
        raise RuntimeError('REDACTED_4290')
    response = json.loads(result_path.read_text(encoding='utf-8-sig'))
    if response.get('work_identity', {}).get('kind') != 'continuous_creative_authoring' or response.get('work_identity', {}).get('direction_task_id') != direction_task_id:
        raise RuntimeError('REDACTED_4291')
    marker = runtime / f'REDACTED_2249{direction_task_id}REDACTED_454'
    if not marker.is_file():
        raise RuntimeError('REDACTED_4292')
    message = str(error.get('message', '')).strip()
    if not message:
        raise RuntimeError('REDACTED_4293')
    return _invalid_copy_draft_slots([line.strip() for line in message.splitlines() if line.strip()], allowed_slots)

class ControlledProductionSession:

    def __init__(self, package_name: str, continue_handler: Callable[..., dict[str, Any]] | None=None, *, plan_only: bool=False) -> None:
        self.config = json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
        state = load_state()
        package = _registered_package(state, package_name)
        if package.get('name') != package_name:
            raise RuntimeError('REDACTED_4294')
        operation = package.get('current_operation')
        if not isinstance(operation, dict):
            raise RuntimeError('REDACTED_4295')
        self.package_root = Path(str(package['root'])).expanduser().resolve()
        self.package_name = str(package['name'])
        bound_operation = current_operation_for_package(self.package_root)
        self.operation_id = str(bound_operation.get('operation_id', ''))
        self.slots = [str(value) for value in bound_operation.get('scope_slots', [])]
        self.delivery_target = str(bound_operation.get('delivery_target', 'project'))
        self.operation_kind = str(bound_operation.get('kind', 'full_production'))
        self._continue_handler = continue_handler or self._continue_bound
        self.plan_only = plan_only
        self._bound_operation()

    def manifest(self) -> dict[str, Any]:
        try:
            from scripts.aheng_code_identity import LOADED_IDENTITY
        except ImportError:
            from aheng_code_identity import LOADED_IDENTITY
        return {'package': self.package_name, 'source_identity': LOADED_IDENTITY, 'operation_id': self.operation_id, 'slots': self.slots, 'delivery_target': self.delivery_target, 'plan_only': self.plan_only, 'tools': list(self.config['allowed_business_operations']), 'forbidden_parameter_classes': list(self.config['forbidden_parameter_classes']), 'adapter_only': True, 'host_permission_effective': False}

    def _bound_operation(self) -> dict[str, Any]:
        package = _registered_package(load_state(), self.package_name)
        if Path(str(package['root'])).expanduser().resolve() != self.package_root:
            raise RuntimeError('REDACTED_4296')
        operation = current_operation_for_package(self.package_root)
        if str(operation.get('operation_id', '')) != self.operation_id:
            raise RuntimeError('REDACTED_4297')
        current_slots = [str(value) for value in operation.get('scope_slots', [])]
        if current_slots != self.slots:
            resolution = operation.get('quick_take_resolution')
            bindings = operation.get('quick_take_bindings')
            conditional_slots = current_slots[2:] if current_slots[:2] == ['A', 'B'] else []
            authorized_quick_expansion = self.slots == ['A', 'B'] and current_slots in (['A', 'B', 'C'], ['A', 'B', 'C', 'D']) and isinstance(resolution, dict) and (resolution.get('active_slots') == current_slots) and isinstance(bindings, dict) and (list(bindings) == conditional_slots) and all((isinstance(bindings.get(slot), dict) and bindings[slot].get('slot') == slot and (bindings[slot].get('effective_voice_duration_us', 0) >= 15000000) for slot in conditional_slots))
            if not authorized_quick_expansion:
                raise RuntimeError('REDACTED_4298')
            self.slots = current_slots
        if str(operation.get('kind', 'full_production')) != self.operation_kind or str(operation.get('delivery_target', 'project')) != self.delivery_target:
            raise RuntimeError('REDACTED_4299')
        return operation

    def status(self) -> dict[str, Any]:
        operation = self._bound_operation()
        inspection = aheng_workflow.inspect_package(self.package_root, self.package_name, self.slots)
        inspection['operation'] = operation
        result = aheng_workflow.project_workflow_result(inspection)
        result.update({'action_ok': True, 'operation_binding_valid': True, 'REDACTED_4300': None if result.get('active_production') else 'continue', 'package': self.package_name, 'operation_status': operation.get('status'), 'paused': operation.get('paused') if isinstance(operation.get('paused'), dict) else None, 'needs_user_decision': bool(result.get('needs_user_decision') or operation.get('needs_user_decision'))})
        return _controlled_result_projection(result)

    def speech_event(self, *, event_id: str='', text: str='') -> dict[str, Any]:
        self._bound_operation()
        materials_path = self.package_root / 'REDACTED_1297' / 'materials.json'
        materials = json.loads(materials_path.read_text(encoding='utf-8')) if materials_path.is_file() else {}
        return query_saved_speech_event(self.package_root, materials, event_id=event_id, text=text)

    def visual_recovery(self) -> dict[str, Any]:
        self._bound_operation()
        try:
            from scripts.aheng_execution import visual_recovery_evidence
        except ImportError:
            from aheng_execution import visual_recovery_evidence
        return visual_recovery_evidence(self.package_root, self.slots, self.operation_id)

    def timeline_review(self, *, slot: str, start_seconds: float, end_seconds: float) -> dict[str, Any]:
        import base64
        import math
        import tempfile
        from scripts.content_package_gate import current_registered_export, _matches_file_state
        from scripts.aheng_timeline_view import render_timeline
        self._bound_operation()
        slot = str(slot).strip().upper()
        if slot not in self.slots:
            raise ValueError('REDACTED_4301')
        start, end = (float(start_seconds), float(end_seconds))
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or (end <= start):
            raise ValueError('REDACTED_4302')
        package = _registered_package(load_state(), self.package_name)
        exported = current_registered_export(package, slot)
        if exported is None:
            raise RuntimeError('REDACTED_4303')
        video = Path(exported['path']).resolve()
        probe = subprocess.run(['ffprobe', 'REDACTED_998', 'error', 'REDACTED_1002', 'REDACTED_4126', 'REDACTED_1004', 'REDACTED_4304', str(video)], capture_output=True, text=True, check=True)
        duration = float(probe.stdout.strip())
        if end >= duration:
            raise ValueError('REDACTED_4305')
        with tempfile.TemporaryDirectory(prefix='REDACTED_4306') as directory:
            image = Path(directory) / 'timeline.png'
            render_timeline(video, start, end, image, 8, None)
            if not _matches_file_state(video, exported):
                raise RuntimeError('REDACTED_4307')
            image_data = base64.b64encode(image.read_bytes()).decode('ascii')
        return {'action_ok': True, 'operation_id': self.operation_id, 'slot': slot, 'start_seconds': start, 'end_seconds': end, 'duration_seconds': duration, 'evidence_limit': 'REDACTED_4308', '_mcp_image_base64': image_data}

    def reject_copy_for_visual_gap(self, *, slot: str, evidence_id: str, reason: str, revision_instruction: str) -> dict[str, Any]:
        with aheng_workflow.package_operation_lease(self.package_name, 'REDACTED_4309'):
            operation = self._bound_operation()
            if operation.get('kind') not in {'full_production', 'story'}:
                raise RuntimeError('REDACTED_4310')
            if operation.get('paused') or operation.get('needs_user_decision'):
                raise RuntimeError('REDACTED_4311')
            evidence = self.visual_recovery()
            if evidence['kind'] not in {'observed_visual_candidates_exhausted', 'observed_visual_mismatch'}:
                raise RuntimeError('REDACTED_4312')
            if evidence_id != evidence['evidence_id']:
                raise RuntimeError('REDACTED_4313')
            if slot not in evidence['local_visual_gaps']:
                raise RuntimeError('REDACTED_4314')
            if not isinstance(revision_instruction, str) or not revision_instruction.strip():
                raise RuntimeError('REDACTED_4315')
            if not isinstance(reason, str) or not reason.strip():
                raise RuntimeError('REDACTED_4316')
            try:
                from scripts.aheng_stage_contracts import reject_stage
            except ImportError:
                from aheng_stage_contracts import reject_stage
            self._bound_operation()
            paths = reject_stage(self.package_root, 'copy', [slot], reason=reason.strip(), source=f'REDACTED_1393{self.operation_id}:{evidence_id}', operation_id=self.operation_id, copy_revision_instruction=revision_instruction.strip())
            return {'action_ok': True, 'operation_id': self.operation_id, 'rejected_slots': [slot], 'rejected_paths': paths, 'resume_from': 'copy', 'REDACTED_4300': 'continue', 'requested_target_completed': False}

    def reject_invalid_copy_draft(self) -> dict[str, Any]:
        with aheng_workflow.package_operation_lease(self.package_name, 'REDACTED_4317'):
            operation = self._bound_operation()
            if operation.get('kind') not in {'full_production', 'story'}:
                raise RuntimeError('REDACTED_4318')
            if operation.get('paused') or operation.get('needs_user_decision'):
                raise RuntimeError('REDACTED_4319')
            try:
                from scripts import aheng_copy
                from scripts.aheng_stage_contracts import StageContractError, load_stage_bundle, reject_stage
            except ImportError:
                import aheng_copy
                from aheng_stage_contracts import StageContractError, load_stage_bundle, reject_stage
            draft_path = self.package_root / 'REDACTED_1301' / 'copy-draft.json'
            if not draft_path.is_file():
                requirement = aheng_workflow.current_requirement_for_package(self.package_root)
                task_id = str(requirement.get('direction_task_id', '')).strip()
                if not task_id:
                    raise RuntimeError('REDACTED_4320')
                invalid = _uncommitted_direction_failure_slots(self.package_root, self.operation_id, task_id, self.slots)
                reason = 'REDACTED_1689'.join((f"{slot}: {'REDACTED_1689'.join(details)}" for slot, details in invalid.items()))
                self._bound_operation()
                rejected = aheng_workflow._reject_uncommitted_direction_result(self.package_root, reason=reason, source=f'REDACTED_4321{self.operation_id}')
                return {'action_ok': True, 'operation_id': self.operation_id, 'rejected_slots': list(invalid), 'rejected_paths': [rejected], 'validation_errors': invalid, 'resume_from': 'direction', 'REDACTED_4300': 'continue', 'requested_target_completed': False}
            stories = aheng_copy._load_ready_stories(self.package_root, self.slots)
            copies = load_stage_bundle(draft_path, phase='copy', package_root=self.package_root, package_name=self.package_name, slots=self.slots, allow_slot_superset=True)
            if any(((self.package_root / 'REDACTED_1325' / f'{slot}_copy.json').is_file() for slot in self.slots)):
                raise RuntimeError('REDACTED_4322')
            try:
                aheng_copy._validate_copy_content(self.package_root, self.slots, stories, copies, draft=True)
            except StageContractError as exc:
                message = str(exc)
                lines = [line.strip() for line in message.splitlines() if line.strip()]
                detail_lines = lines[1:] if lines and lines[0].startswith('REDACTED_4323') else lines
                details = [line.removeprefix('- ').strip() for line in detail_lines]
                if not details:
                    raise RuntimeError('REDACTED_4283') from exc
                try:
                    invalid = _invalid_copy_draft_slots(details, self.slots)
                except RuntimeError as parse_error:
                    raise parse_error from exc
            else:
                invalid = {}
            if not invalid:
                raise RuntimeError('REDACTED_4324')
            reason = 'REDACTED_1689'.join((f"{slot}: {'REDACTED_1689'.join(details)}" for slot, details in invalid.items()))
            self._bound_operation()
            paths = reject_stage(self.package_root, 'direction', list(invalid), reason=reason, source=f'REDACTED_4325{self.operation_id}', operation_id=self.operation_id)
            return {'action_ok': True, 'operation_id': self.operation_id, 'rejected_slots': list(invalid), 'rejected_paths': paths, 'validation_errors': invalid, 'resume_from': 'direction', 'REDACTED_4300': 'continue', 'requested_target_completed': False}

    def _continue_bound(self) -> dict[str, Any]:
        operation = self._bound_operation()
        result = aheng_workflow.continue_registered_operation(self.package_root, self.package_name, operation, **{'plan_only': True} if self.plan_only else {})
        return _controlled_result_projection(aheng_workflow.project_workflow_result(result))

    def continue_work(self) -> dict[str, Any]:
        try:
            from scripts.aheng_code_identity import assert_code_identity
        except ImportError:
            from aheng_code_identity import assert_code_identity
        assert_code_identity()
        return self._continue_handler()

    def pause(self, *, reason: str) -> dict[str, Any]:
        self._bound_operation()
        return {'operation_id': self.operation_id, 'paused': pause_current_operation(self.package_root, reason=reason), 'needs_user_decision': False}

    def submit_transcription_correction(self, *, event_id: str, character_start: int, character_end: int, original_text_version: str, corrected_text: str, authorization_id: str, corrected_speech_role: str='') -> dict[str, Any]:
        operation = self._bound_operation()
        authorization = operation.get('user_confirmations', {}).get(authorization_id)
        if not isinstance(authorization, dict):
            raise RuntimeError('REDACTED_4326')
        expected = {'package': self.package_name, 'package_root': str(self.package_root), 'operation_id': self.operation_id, 'event_id': event_id, 'original_text_version': original_text_version, 'character_start': character_start, 'character_end': character_end, 'corrected_text': corrected_text}
        if corrected_speech_role:
            expected['corrected_speech_role'] = corrected_speech_role
        if any((authorization.get(key) != value for key, value in expected.items())):
            raise RuntimeError('REDACTED_4327')
        return aheng_workflow.submit_transcription_correction(self.package_root, self.package_name, event_id=event_id, character_start=character_start, character_end=character_end, original_text_version=original_text_version, corrected_text=corrected_text, authorization=authorization, corrected_speech_role=corrected_speech_role)

@production_code_scope()
def launch_controlled_session(session: ControlledProductionSession, instruction: str) -> int:
    operation = session._bound_operation()
    if operation.get('delivery_target') != 'script' and (session.package_root / 'REDACTED_1297' / 'materials.json').is_file():
        try:
            from scripts.aheng_cover import generate_covers
        except ImportError:
            from aheng_cover import generate_covers
        cover_work = generate_covers(session.package_root, session.package_name, session.slots)
        if cover_work.get('pending'):
            print(json.dumps({'event': 'host_work_ready', 'operation_id': session.operation_id, 'host_work': {'cover': cover_work}, 'continue_in_parallel': True, 'instruction': 'REDACTED_4328'}, ensure_ascii=False), flush=True)
    server = WORKSPACE_ROOT / 'scripts' / 'aheng_production_mcp.py'
    config = {'features.non_prefixed_mcp_tool_names': False, 'features.code_mode.direct_only_tool_namespaces': ['mcp__aheng_production'], 'mcp_servers.aheng_production.command': str(Path(sys.executable).resolve()), 'mcp_servers.aheng_production.args': ['REDACTED_4333', 'utf8', 'REDACTED_1274', str(server), 'REDACTED_1550', session.package_name, 'REDACTED_3803', session.operation_id, *(['REDACTED_4267'] if session.plan_only else [])], 'mcp_servers.aheng_production.required': True, 'REDACTED_4329': '1', 'REDACTED_4330': os.environ['AHENG_PRODUCTION_CODE_IDENTITY'], 'REDACTED_4331': str(WORKSPACE_ROOT), 'REDACTED_4332': 'utf-8', 'mcp_servers.aheng_production.default_tools_approval_mode': 'approve', 'mcp_servers.aheng_production.enabled_tools': session.config['allowed_business_operations'], 'mcp_servers.aheng_production.tool_timeout_sec': 21600}
    for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        value = os.environ.get(name)
        if value is not None:
            config[f'REDACTED_4334{name}'] = value
    command = [resolve_codex_executable(), *content_model_launch_arguments(), 'REDACTED_4335', str(WORKSPACE_ROOT), 'REDACTED_387']
    for key, value in config.items():
        command.extend(('REDACTED_1070', f'{key}={json.dumps(value, ensure_ascii=False)}'))
    command.append(f'REDACTED_4336{aheng_workflow.FAILURE_REPAIR_ORDER}REDACTED_4337{session.package_name}REDACTED_4338{session.operation_id}REDACTED_255' + ('REDACTED_4339' if session.plan_only else '') + f'REDACTED_4340{instruction}')
    environment = dict(os.environ)
    environment.pop('OPENAI_API_KEY', None)
    environment.pop('CODEX_API_KEY', None)
    environment['PYTHONIOENCODING'] = 'utf-8'
    process = subprocess.Popen(command, cwd=WORKSPACE_ROOT, env=environment, stdin=subprocess.DEVNULL)
    try:
        return process.wait(timeout=21600)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError('REDACTED_4341') from exc
    finally:
        if process.poll() is None:
            subprocess.run([str(Path(os.environ['SystemRoot']) / 'REDACTED_4342' / 'taskkill.exe'), 'REDACTED_1700', str(process.pid), 'REDACTED_1701', 'REDACTED_1702'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            process.wait(timeout=30)

def main(argv: list[str] | None=None) -> int:
    parser = argparse.ArgumentParser(description='REDACTED_4343')
    parser.add_argument('operation', choices=('status', 'REDACTED_4344', 'continue', 'pause', 'REDACTED_4345', 'manifest', 'launch'))
    parser.add_argument('REDACTED_1550', required=True)
    parser.add_argument('REDACTED_4267', action='store_true', help='REDACTED_4346')
    parser.add_argument('REDACTED_2350', default='REDACTED_4347')
    parser.add_argument('REDACTED_4348', default='')
    parser.add_argument('REDACTED_505', default='')
    parser.add_argument('REDACTED_4349', default='REDACTED_4350')
    parser.add_argument('REDACTED_4351', type=int)
    parser.add_argument('REDACTED_4352', type=int)
    parser.add_argument('REDACTED_4353', default='')
    parser.add_argument('REDACTED_4354', default='')
    parser.add_argument('REDACTED_4355', choices=('story_dialogue',), default='')
    parser.add_argument('REDACTED_4356', default='')
    args = parser.parse_args(argv)
    session = ControlledProductionSession(args.package_name, plan_only=args.plan_only)
    if args.operation == 'launch':
        return launch_controlled_session(session, args.instruction)
    if args.operation == 'status':
        result = session.status()
    elif args.operation == 'REDACTED_4344':
        result = session.speech_event(event_id=args.event_id, text=args.text)
    elif args.operation == 'continue':
        result = session.continue_work()
    elif args.operation == 'pause':
        result = session.pause(reason=args.reason)
    elif args.operation == 'REDACTED_4345':
        if args.character_start is None or args.character_end is None:
            parser.error('REDACTED_4357')
        result = session.submit_transcription_correction(event_id=args.event_id, character_start=args.character_start, character_end=args.character_end, original_text_version=args.original_text_version, corrected_text=args.corrected_text, authorization_id=args.authorization_id, corrected_speech_role=args.corrected_speech_role)
    else:
        result = session.manifest()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
