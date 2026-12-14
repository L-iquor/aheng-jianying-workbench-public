from __future__ import annotations
if __name__ == '__main__' and (not globals().get('_AHENG_LOCKED_ENTRY')):
    try:
        from scripts.aheng_code_identity import run_locked_entry
    except ImportError:
        from aheng_code_identity import run_locked_entry
    run_locked_entry(__file__)
    raise SystemExit(0)
import argparse
import copy
import hashlib
import importlib
import json
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
try:
    from scripts.aheng_runtime import package_operation_lease, process_failure_detail, process_failure_kind, run_jianying_producer, JIANYING_SLOT_SECONDS, JIANYING_EXIT_SECONDS, active_jianying_producers
    from scripts.aheng_stage_contracts import WORKFLOW_STAGES, reject_stage, assert_story_voice_spine, assert_current_stage, bind_stage_inputs, discover_slots, stage_input_identities, normalize_slots, resolve_current_artifacts, resolve_dynamic_slots, resolve_package, source_story_capacity, material_rejection_path, stage_path, StageContractError, write_json_batch
    from scripts.commercial_copy import SourceValidationError, lint_copy, load_json, overlay_phrase_issues, validate_audio_candidates, validate_story_inputs
    from scripts.jianying.plan_builder import _validate_current_content_chain, load_plan, validate_plan
    from scripts.material_source import material_consumption_view, material_validation_cache_stats, validate_material_source
    from scripts.visual_diversity import audit_delivery_diversity
    from scripts.content_package_gate import GateError, DEFAULT_RESTAURANT_PRODUCTION_SLOTS, REFERENCE_FOOTAGE_QUICK_CUT_PROFILE, assert_operation_running, bind_reference_footage_quick_cut_copy, is_cloud_operation, is_reference_footage_quick_cut, visual_layout_for_slots, current_operation_for_package, visual_instruction_for_operation, current_requirement_for_package, retained_direction_binding_for_operation, same_requirement_operation, creative_requirement_from_quotes, creative_reference_samples_from_quotes, record_current_requirement, restore_registered_operation, switch_registered_operation, record_finish_delivery_operation, preflight_cloud_cut_target, reserve_cloud_cut_operation, locked_cloud_script_source, update_cloud_cut_operation_status, mark_text_correction_exports_superseded, resolve_quick_take_outputs, resume_current_operation, current_registered_export, _registered_export_slots, load_state
except ImportError:
    from aheng_runtime import package_operation_lease, process_failure_detail, process_failure_kind, run_jianying_producer, JIANYING_SLOT_SECONDS, JIANYING_EXIT_SECONDS, active_jianying_producers
    from aheng_stage_contracts import WORKFLOW_STAGES, reject_stage, assert_story_voice_spine, assert_current_stage, bind_stage_inputs, discover_slots, stage_input_identities, normalize_slots, resolve_current_artifacts, resolve_dynamic_slots, resolve_package, source_story_capacity, material_rejection_path, stage_path, StageContractError, write_json_batch
    from commercial_copy import SourceValidationError, lint_copy, load_json, overlay_phrase_issues, validate_audio_candidates, validate_story_inputs
    from jianying.plan_builder import _validate_current_content_chain, load_plan, validate_plan
    from material_source import material_consumption_view, material_validation_cache_stats, validate_material_source
    from visual_diversity import audit_delivery_diversity
    from content_package_gate import GateError, DEFAULT_RESTAURANT_PRODUCTION_SLOTS, REFERENCE_FOOTAGE_QUICK_CUT_PROFILE, assert_operation_running, bind_reference_footage_quick_cut_copy, is_cloud_operation, is_reference_footage_quick_cut, visual_layout_for_slots, current_operation_for_package, visual_instruction_for_operation, current_requirement_for_package, retained_direction_binding_for_operation, same_requirement_operation, creative_requirement_from_quotes, creative_reference_samples_from_quotes, record_current_requirement, restore_registered_operation, switch_registered_operation, record_finish_delivery_operation, preflight_cloud_cut_target, reserve_cloud_cut_operation, locked_cloud_script_source, update_cloud_cut_operation_status, mark_text_correction_exports_superseded, resolve_quick_take_outputs, resume_current_operation, current_registered_export, _registered_export_slots, load_state
PHASES = WORKFLOW_STAGES
AUTHORING_PHASES = ('direction', 'copy', 'execution')
AUTO_RESUME = 'auto'
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
GENERIC_CONTINUE_INSTRUCTIONS = {'REDACTED_1', 'REDACTED_2', 'REDACTED_3', 'REDACTED_4', 'continue', 'resume', 'REDACTED_5', 'REDACTED_6', 'REDACTED_7', 'REDACTED_8'}
PRODUCTION_FUNCTION_ORDER = ('aheng_materials.ensure_index', 'aheng_materials.plan_incremental_material_work', 'aheng_materials.author_materials', 'aheng_direction.author_stories', 'aheng_copy.author_copy_revision', 'aheng_copy.commit_copies', 'aheng_execution._prepare_execution_audio', 'aheng_execution.compile_audio_program', 'aheng_visual_options.compile_visual_candidate_catalog', 'semantic_visual_selection.author', 'aheng_execution.compile_forward_plan_bundle', 'aheng_execution.build_projects')

def validate_cloud_emphasis_registration(values: list[str]) -> list[str]:
    normalized = [str(value).strip() for value in values if str(value).strip()]
    if len(normalized) < 4:
        raise StageContractError('REDACTED_9')
    if len(set(normalized)) != len(normalized):
        raise StageContractError('REDACTED_10')
    for value in normalized:
        beat, separator, phrase = value.partition(':')
        if not separator or not beat.isdecimal() or (not phrase):
            raise StageContractError('REDACTED_11')
        issues = overlay_phrase_issues(phrase)
        if issues:
            raise StageContractError(f'REDACTED_12{value} ({issues})')
    return normalized

def _deferred_call(module_name: str, function_name: str, *args: Any, **kwargs: Any) -> Any:
    try:
        module = importlib.import_module(f'REDACTED_13{module_name}')
    except ModuleNotFoundError as exc:
        if exc.name != 'scripts':
            raise
        module = importlib.import_module(module_name)
    return getattr(module, function_name)(*args, **kwargs)

def plan_incremental_material_work(*args: Any, **kwargs: Any) -> Any:
    return _deferred_call('aheng_materials', 'plan_incremental_material_work', *args, **kwargs)

def apply_transcription_correction(*args: Any, **kwargs: Any) -> Any:
    return _deferred_call('aheng_materials', 'apply_transcription_correction', *args, **kwargs)

def query_saved_speech_event(*args: Any, **kwargs: Any) -> Any:
    return _deferred_call('aheng_speech_events', 'query_saved_speech_event', *args, **kwargs)

def prepare_copy_revision(*args: Any, **kwargs: Any) -> Any:
    return _deferred_call('aheng_copy', 'prepare_copy_revision', *args, **kwargs)

def configure_audio_copy_revision(*args: Any, **kwargs: Any) -> Any:
    return _deferred_call('aheng_copy', 'configure_audio_copy_revision', *args, **kwargs)

def prepare_subtitle_modification(*args: Any, **kwargs: Any) -> Any:
    return _deferred_call('aheng_copy', 'prepare_subtitle_modification', *args, **kwargs)

def prepare_original_onset_modification(*args: Any, **kwargs: Any) -> Any:
    return _deferred_call('aheng_copy', 'prepare_original_onset_modification', *args, **kwargs)

def prepare_original_deletion_modification(*args: Any, **kwargs: Any) -> Any:
    return _deferred_call('aheng_copy', 'prepare_original_deletion_modification', *args, **kwargs)

def publish_subtitle_modification(*args: Any, **kwargs: Any) -> Any:
    return _deferred_call('aheng_copy', 'publish_subtitle_modification', *args, **kwargs)

def _is_generic_continue_instruction(value: str) -> bool:
    return str(value).strip().strip('REDACTED_14').casefold() in GENERIC_CONTINUE_INSTRUCTIONS

def _capture_visual_rework_baseline(package_root: Path, slots: list[str]) -> dict[str, Any]:
    try:
        from scripts.aheng_visual_revision import capture_visual_revision
    except ImportError:
        from aheng_visual_revision import capture_visual_revision
    plans = {slot: load_json(path) for slot in slots if (path := stage_path(package_root, 'execution', slot)).is_file()}
    if plans and len(plans) != len(slots):
        missing = sorted(set(slots) - set(plans))
        raise StageContractError('REDACTED_15' + ', '.join(missing))
    return capture_visual_revision(plans)

def _entry_provenance(package_root: Path, operation: dict[str, Any]) -> dict[str, Any]:
    try:
        from scripts.aheng_code_identity import LOADED_IDENTITY
    except ImportError:
        from aheng_code_identity import LOADED_IDENTITY
    try:
        code_identity = subprocess.run(['git', 'REDACTED_16', 'HEAD'], cwd=WORKSPACE_ROOT, check=True, capture_output=True, text=True, encoding='utf-8', timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        code_identity = 'unconfirmed'
    return {'entry': str(Path(__file__).resolve()), 'code_root': str(WORKSPACE_ROOT), 'code_identity': code_identity, 'source_identity': LOADED_IDENTITY, 'python': str(Path(sys.executable).resolve()), 'package_root': str(package_root.resolve()), 'operation_id': str(operation.get('operation_id', '')), 'operation_kind': str(operation.get('kind', ''))}

class WorkflowStageFailure(RuntimeError):

    def __init__(self, phase: str, details: str, *, origin_stage: str, repairable: bool, error_code: str, related_materials: list[str], recovery: str) -> None:
        super().__init__(details)
        self.phase = phase
        self.details = details
        self.origin_stage = origin_stage
        self.repairable = repairable
        self.error_code = error_code
        self.related_materials = related_materials
        self.recovery = recovery
        self.phase_runs: list[dict[str, Any]] = []
        self.execution_recovery: dict[str, Any] | None = None

def _related_stage_materials(package_root: Path, stage: str, slots: list[str]) -> list[str]:
    paths: list[Path] = [package_root / 'REDACTED_17' / 'materials.json']
    if stage in {'source_story', 'direction', 'copy', 'execution'}:
        paths.append(package_root / 'REDACTED_17' / 'source_story.json')
    if stage in {'direction', 'copy', 'execution'}:
        paths.extend((package_root / 'REDACTED_17' / f'{slot}_story.json' for slot in slots))
    if stage in {'copy', 'execution'}:
        paths.extend((package_root / 'REDACTED_18' / f'{slot}_copy.json' for slot in slots))
    if stage == 'execution':
        paths.extend((package_root / 'REDACTED_19' / 'REDACTED_20' / f'{slot}REDACTED_21' for slot in slots))
    if stage in DELIVERY_RESUME_STAGES:
        paths.extend((package_root / 'REDACTED_22' / f'{slot}REDACTED_21' for slot in slots))
    return [str(path) for path in paths if path.exists()]

def _phase_failure_evidence(details: str, phase_runs) -> str:
    parts = [details]
    for row in phase_runs or []:
        if isinstance(row, dict) and (row.get('returncode') or row.get('ok') is False):
            parts.extend((str(row.get(channel) or '') for channel in ('stdout', 'stderr')))
    return '\n'.join(parts)

def _stage_failure(package_root: Path, phase: str, details: str, slots: list[str], *, phase_runs: list[dict[str, Any]] | None=None) -> WorkflowStageFailure:
    text = details.strip() or f'{phase}REDACTED_23'
    stage = {'render_and_technical_qa': 'render'}.get(phase, phase)
    origin_stage = stage if stage in (*PHASES, *DELIVERY_RESUME_STAGES) else 'execution'
    try:
        from scripts.aheng_runtime import structured_process_error, process_failure_kind
    except ImportError:
        from aheng_runtime import structured_process_error, process_failure_kind
    error_code, recovery = process_failure_kind(_phase_failure_evidence(text, phase_runs))
    repairable = False
    error = structured_process_error(text)
    if isinstance(error, dict):
        error_code = str(error.get('code') or error_code)
        repairable = error.get('repairable') is True
        recovery = str(error.get('REDACTED_24') or '').strip()
        reported_stage = str(error.get('stage', '')).strip()
        reported_stage = {'material_understanding': 'materials', 'continuous_creation': 'direction'}.get(reported_stage, reported_stage)
        if reported_stage in (*PHASES, *DELIVERY_RESUME_STAGES):
            origin_stage = reported_stage
    failure = WorkflowStageFailure(phase, text, origin_stage=origin_stage, repairable=repairable, error_code=error_code, related_materials=_related_stage_materials(package_root, origin_stage, slots), recovery=recovery)
    failure.phase_runs = list(phase_runs or [])
    return failure

def _record_workflow_issue(package_root: Path, failure: WorkflowStageFailure, *, disposition: str) -> Path:
    path = package_root / 'REDACTED_19' / 'workflow-gaps.json'
    if path.is_file():
        try:
            document = json.loads(path.read_text(encoding='utf-8-sig'))
        except (OSError, ValueError):
            document = {}
    else:
        document = {}
    gaps = document.get('gaps')
    if not isinstance(gaps, list):
        gaps = []
    operation = current_operation_for_package(package_root)
    attempt_inputs = _failure_inputs(package_root, operation, failure.origin_stage)
    gaps.append({'kind': failure.error_code, 'phase': failure.phase, 'origin_stage': failure.origin_stage, 'details': failure.details, 'REDACTED_24': failure.recovery, 'repairable': failure.repairable, 'source_identity': _entry_provenance(package_root, operation)['source_identity'], 'attempt_inputs': attempt_inputs, 'related_materials': failure.related_materials, 'phase_runs': failure.phase_runs, 'disposition': disposition, 'REDACTED_25': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'operation_id': operation.get('operation_id'), 'slots': list(operation.get('scope_slots', [])), **({'REDACTED_26': failure.execution_recovery} if failure.execution_recovery else {})})
    document.update({'schema_version': 1, 'gaps': gaps})
    write_json_batch({path: document}, allowed_root=package_root / 'REDACTED_19')
    return path

def _failure_inputs(package_root: Path, operation: dict[str, Any], stage: str) -> dict[str, Any]:
    try:
        from scripts.aheng_material_inputs import package_input_paths, source_identities
    except ImportError:
        from aheng_material_inputs import package_input_paths, source_identities
    slots = normalize_slots(operation.get('scope_slots', []))
    paths = {Path(value) for value in _related_stage_materials(package_root, stage, slots)}
    for slot in slots:
        if stage in WORKFLOW_STAGES:
            paths.add(stage_path(package_root, stage, slot))
    runtime = package_root / 'REDACTED_19'
    paths.add(runtime / 'REDACTED_27' / 'material_index.json')
    material_scope = {}
    if stage == 'materials':
        try:
            from scripts.aheng_editorial_profile import current_profile
        except ImportError:
            from aheng_editorial_profile import current_profile
        exclusions = current_profile(package_root).get('excluded_sources')
        if exclusions:
            material_scope['excluded_visual_sources'] = exclusions
    requirement = current_requirement_for_package(package_root)
    if stage in {'source_story', 'direction', 'copy'}:
        paths.add(runtime / 'copy-draft.json')
        task_id = str(requirement.get('direction_task_id', ''))
        configured_result = str(requirement.get('direction_result_path', '')).strip()
        if configured_result:
            paths.add(Path(configured_result).expanduser().resolve())
        elif task_id:
            paths.add(runtime / f'REDACTED_28{task_id}REDACTED_21')
            paths.update((Path(str(value)).expanduser().resolve() for value in requirement.get('direction_result_candidates', [])))
    if stage == 'execution':
        registered = _registered_package_record(package_root, package_root.name) or {}
        projects = registered.get('evidence', {}).get('jianying_projects', {})
        for slot in slots:
            transaction_path = projects.get(slot, {}).get('transaction', {}).get('path')
            if transaction_path:
                paths.add(Path(transaction_path) / 'manifest.json')
        config_path = WORKSPACE_ROOT / 'config' / 'aheng_production.json'
        paths.add(config_path)
        try:
            catalog = load_json(config_path).get('learned_material_catalog')
        except (OSError, ValueError):
            catalog = None
        if catalog:
            catalog_path = Path(str(catalog)).expanduser()
            paths.add(catalog_path if catalog_path.is_absolute() else WORKSPACE_ROOT / catalog_path)
        paths.add(runtime / 'execution-model-result.json')
        paths.add(runtime / 'operations' / str(operation.get('operation_id', '')) / 'cloud-visual-selection.json')
    return {'source_files': source_identities(package_root, files=package_input_paths(package_root)), 'requirement': requirement, 'operation': {**material_scope, **{key: operation.get(key) for key in ('operation_id', 'kind', 'scope_slots', 'user_text', 'revision_context', 'execution_config', 'visual_layout', 'visual_constraints', 'visual_contract', 'requested_voice_route', 'editing_profile', 'audio_cleanup_rework', 'delivery_target', 'editing_routes_by_slot', 'original_speech_rates')}, **({'REDACTED_29': operation['REDACTED_29']} if operation.get('REDACTED_29') else {})}, 'files': {str(path): hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None for path in sorted(paths, key=str)}}

def _local_binding_repair_identity(failure: dict[str, Any]) -> str:
    if failure.get('failure_kind') not in {'direct_binding_physical_gap', 'selected_picture_capacity_insufficient'}:
        return ''
    projected: dict[str, dict[str, dict[str, Any]]] = {}
    physical = failure.get('physical_failure', {})
    if isinstance(physical, dict) and physical.get('failure_kind') == 'selected_shared_source_capacity_gap':
        for constraint in physical.get('constraint_core', []):
            if not isinstance(constraint, dict) or constraint.get('kind') != 'selected_shared_source_capacity':
                continue
            slot = str(constraint.get('slot', ''))
            source_id = str(constraint.get('source_id', ''))
            remaining = max(0, int(constraint.get('minimum_source_duration_us', 0) or 0) - int(constraint.get('maximum_free_source_duration_us', 0) or 0))
            occupancy = [{'slot': slot, 'source_id': source_id}] if source_id else []
            for anchor_id in constraint.get('anchor_ids', []):
                if slot and str(anchor_id):
                    projected.setdefault(slot, {})[str(anchor_id)] = {'remaining_duration_us': remaining, 'visual_candidate_ids': [], 'occupied_source_ranges': occupancy}
    for slot, rows in failure.get('local_visual_gaps', {}).items():
        if not isinstance(rows, dict):
            continue
        for anchor_id, gap in rows.items():
            if not isinstance(gap, dict):
                gap = {}
            if not any((key in gap for key in ('remaining_duration_us', 'visual_candidate_ids', 'occupied_source_ranges'))):
                continue
            occupancy = []
            for occupied in gap.get('occupied_source_ranges', []):
                if not isinstance(occupied, dict):
                    continue
                occupancy.append({key: occupied.get(key) for key in ('slot', 'source_id', 'source_start_us', 'source_end_us', 'visual_candidate_id') if occupied.get(key) is not None})
            projected.setdefault(str(slot), {})[str(anchor_id)] = {'remaining_duration_us': int(gap.get('remaining_duration_us', 0) or 0), 'visual_candidate_ids': sorted((str(value) for value in gap.get('visual_candidate_ids', []))), 'occupied_source_ranges': sorted(occupancy, key=lambda row: (str(row.get('slot', '')), str(row.get('source_id', '')), int(row.get('source_start_us', 0) or 0), int(row.get('source_end_us', 0) or 0), str(row.get('visual_candidate_id', ''))))}
    if not projected:
        return ''
    return hashlib.sha256(json.dumps(projected, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

def _unchanged_workflow_failure(package_root: Path, package_name: str, operation: dict[str, Any], requested_slots: list[str] | None=None) -> dict[str, Any] | None:
    path = package_root / 'REDACTED_19' / 'workflow-gaps.json'
    if not path.is_file():
        return None
    try:
        gaps = load_json(path).get('gaps', [])
    except (OSError, ValueError):
        return None
    issue_index = next((i for i in range(len(gaps) - 1, -1, -1) if isinstance(gaps[i], dict) and gaps[i].get('operation_id') == operation.get('operation_id')), None)
    if issue_index is None:
        return None
    issue = gaps[issue_index]
    selected_slots = set(normalize_slots(requested_slots)) if requested_slots else set()
    issue_slots = set(normalize_slots(issue.get('slots', [])))
    if selected_slots and issue_slots and selected_slots.isdisjoint(issue_slots):
        return None
    stage = str(issue.get('origin_stage') or issue.get('phase') or '')
    kind = issue.get('kind')
    if kind == 'unclassified_stage_failure':
        classified_kind, _ = process_failure_kind(_phase_failure_evidence(str(issue.get('details') or ''), issue.get('phase_runs')))
        if classified_kind in {'machine_resource_unavailable', 'model_rate_limited', 'native_process_access_violation', 'production_code_changed', 'external_service_unavailable', 'runtime_dependency_unavailable'}:
            kind = classified_kind
    if issue.get('resolved') is True or not issue.get('attempt_inputs') or kind in {'machine_resource_unavailable', 'model_rate_limited', 'native_process_access_violation', 'production_code_changed', 'external_service_unavailable', 'runtime_dependency_unavailable'} or (stage in DELIVERY_RESUME_STAGES):
        return None
    try:
        from scripts.aheng_code_identity import LOADED_IDENTITY
    except ImportError:
        from aheng_code_identity import LOADED_IDENTITY
    if issue.get('source_identity') != LOADED_IDENTITY:
        return None
    if issue['attempt_inputs'] != _failure_inputs(package_root, operation, stage):
        return None
    if stage in {'materials', 'direction'}:
        calls = _workflow_diagnostics(package_root, operation).get('model_calls_without_saved_return', [])
        if any((isinstance(call, dict) and call.get('retryable') is True for call in calls)):
            return None
    if stage == 'execution' and kind == 'direct_binding_physical_gap':
        checkpoint = Path(str(issue.get('REDACTED_26', {}).get('checkpoint_path', '')))
        if checkpoint.is_file():
            try:
                record = load_json(checkpoint)
                pending = record.get('pending_arrangement_input', {})
                pending = pending if isinstance(pending, dict) else {}
                binding = pending.get('input_binding', {})
                binding = binding if isinstance(binding, dict) else {}
                failure = pending.get('binding_failure', {})
                failure = failure if isinstance(failure, dict) else {}
                physical = failure.get('physical_failure', {})
                physical = physical if isinstance(physical, dict) else {}
                if 'physical_rebind_attempt' in binding and int(binding.get('physical_rebind_attempt', 0) or 0) == 0 and bool(physical.get('affected_anchors')):
                    return None
            except (OSError, ValueError, TypeError):
                pass
    if stage == 'execution' and kind in {'direct_binding_physical_gap', 'selected_picture_capacity_insufficient'}:
        checkpoint = Path(str(issue.get('REDACTED_26', {}).get('checkpoint_path', '')))
        if checkpoint.is_file():
            try:
                record = load_json(checkpoint)
                pending = record.get('pending_arrangement_input', {})
                pending = pending if isinstance(pending, dict) else {}
                failure = pending.get('binding_failure', {})
                failure = failure if isinstance(failure, dict) else {}
                repair_identity = _local_binding_repair_identity(failure)
                reviewed = str(record.get('semantic_matching', {}).get('reviewed_direct_binding_repair_identity', '') or '')
                if repair_identity and reviewed != repair_identity:
                    return None
            except (OSError, ValueError, TypeError):
                pass
    if stage == 'execution' and kind == 'final_visual_selection_requires_repair':
        recovery = issue.get('REDACTED_26', {})
        checkpoint = Path(str(recovery.get('checkpoint_path', '')))
        if checkpoint.is_file():
            try:
                record = load_json(checkpoint)
                if record.get('operation_id') == operation.get('operation_id'):
                    request = record.get('semantic_matching', {}).get('request_input', {})
                    reviewed = {(str(slot), str(row.get('id', ''))): row.get('repair_requirement', {}).get('required_broll_content_class') for slot, rows in request.get('script', {}).items() for row in rows}
                    requirements = record.get('selection_gap_requirements', {})
                    if any((requirement.get('reopen_semantics') is True and requirement.get('required_broll_content_class') and (reviewed.get((str(slot), str(anchor_id))) != requirement['required_broll_content_class']) for slot, rows in requirements.items() for anchor_id, requirement in rows.items() if anchor_id in record.get('selection_gaps', {}).get(slot, {}))):
                        return None
            except (OSError, ValueError, TypeError, AttributeError):
                pass
    diagnostic = {**issue, 'evidence_file': str(path), 'evidence_pointer': f'/gaps/{issue_index}'}
    return {'ok': False, 'package_root': str(package_root), 'package_name': package_name, 'operation': operation, 'slots': list(operation.get('scope_slots', [])), 'resume_from': stage, 'requested_target_completed': False, 'failure_reused': True, 'phase_runs': [], 'needs_user_decision': False, 'error': {'code': kind, 'message': issue.get('details'), 'REDACTED_24': issue.get('REDACTED_24'), 'evidence_path': str(path), 'evidence_pointer': f'/gaps/{issue_index}'}, 'errors': [str(issue.get('details') or kind)], 'diagnostics': {'REDACTED_30': diagnostic}, **({'REDACTED_26': issue['REDACTED_26']} if issue.get('REDACTED_26') else {})}

def _remember_execution_failure(package_root: Path, result: dict[str, Any]) -> None:
    recovery = result.get('REDACTED_26')
    if not isinstance(recovery, dict) or result.get('failure_reused'):
        return
    failure = WorkflowStageFailure('execution', str(recovery.get('message') or recovery.get('kind') or 'REDACTED_31'), origin_stage='execution', repairable=False, error_code=str(recovery.get('kind') or 'unclassified_stage_failure'), related_materials=_related_stage_materials(package_root, 'execution', list(result.get('slots', []))), recovery='REDACTED_32')
    failure.phase_runs = list(result.get('phase_runs', []))
    failure.execution_recovery = copy.deepcopy(recovery)
    _record_workflow_issue(package_root, failure, disposition='stopped_at_execution_failure')

def _reject_uncommitted_direction_result(package_root: Path, *, reason: str, source: str) -> str:
    requirement = current_requirement_for_package(package_root)
    task_id = str(requirement.get('direction_task_id', '')).strip()
    if not task_id:
        raise StageContractError('REDACTED_33')
    configured = str(requirement.get('direction_result_path', '')).strip()
    path = Path(configured).expanduser().resolve() if configured else package_root / 'REDACTED_19' / f'REDACTED_28{task_id}REDACTED_21'
    if not path.is_file():
        raise StageContractError(f'REDACTED_34{path}')
    document = load_json(path)
    document['workflow_rejection'] = {'reason': reason.strip(), 'source': source.strip()}
    write_json_batch({path: document}, allowed_root=package_root / 'REDACTED_19')
    return str(path)

def _current_direction_result_rejected(package_root: Path) -> bool:
    requirement = current_requirement_for_package(package_root)
    task_id = str(requirement.get('direction_task_id', '')).strip()
    if not task_id:
        return False
    configured = str(requirement.get('direction_result_path', '')).strip()
    path = Path(configured).expanduser().resolve() if configured else package_root / 'REDACTED_19' / f'REDACTED_28{task_id}REDACTED_21'
    if not path.is_file():
        return False
    try:
        document = load_json(path)
    except (OSError, ValueError, StageContractError):
        return False
    return isinstance(document.get('workflow_rejection'), dict)

def _material_upstream_snapshot(package_root: Path, *, materials_document: dict[str, Any] | None=None) -> dict[tuple[str, str], dict[str, Any]]:
    materials_path = package_root / 'REDACTED_17' / 'materials.json'
    index_path = package_root / 'REDACTED_19' / 'REDACTED_27' / 'material_index.json'
    raw_materials = materials_document
    if raw_materials is None and materials_path.is_file():
        raw_materials = load_json(materials_path)
    index_document = load_json(index_path) if index_path.is_file() else None
    snapshot: dict[tuple[str, str], dict[str, Any]] = {}
    if isinstance(index_document, dict):
        snapshot['material_index', 'A'] = index_document
    if isinstance(raw_materials, dict):
        snapshot['materials_raw', 'A'] = raw_materials
        snapshot['materials', 'A'] = material_consumption_view(package_root, source_data=raw_materials, index_data=index_document)
    return snapshot

def _resume_stages_from_saved_results(package_root: Path, slots: list[str], *, incremental_material_work: dict[str, Any] | None=None, validated_stage_artifacts: list[dict[str, Any]] | None=None, validate_execution_documents: bool=True) -> dict[str, str | None]:
    operation = current_operation_for_package(package_root)
    script_target = operation.get('delivery_target') == 'script'
    phases = PHASES[:PHASES.index('copy') + 1] if script_target else PHASES
    if isinstance(incremental_material_work, dict) and incremental_material_work.get('materials_authoring_required') is True:
        return {slot: 'materials' for slot in slots}
    upstream_documents: dict[tuple[str, str], dict[str, Any]] | None = None

    def current_upstream_documents() -> dict[tuple[str, str], dict[str, Any]]:
        nonlocal upstream_documents
        if upstream_documents is None:
            upstream_documents = _material_upstream_snapshot(package_root)
        return upstream_documents
    validated = {(str(row.get('stage', '')), str(row.get('slot', '')).upper()) for row in validated_stage_artifacts or [] if isinstance(row, dict)}

    def already_validated(stage: str, slot: str) -> bool:
        if (stage, slot) in validated:
            return True
        return stage in {'materials', 'source_story'} and any((validated_stage == stage for validated_stage, _ in validated))

    def delivery_copy_has_audio(slot: str) -> bool:
        if script_target:
            return True
        try:
            validate_audio_candidates(stage_path(package_root, 'direction', slot), stage_path(package_root, 'copy', slot))
        except (StageContractError, SourceValidationError, OSError, ValueError, KeyError):
            return False
        return True
    result: dict[str, str | None] = {}
    all_phases = phases
    for slot in slots:
        phases = [stage for stage in all_phases if stage != 'source_story'] if operation.get('editing_routes_by_slot', {}).get(slot) == 'music_led' else all_phases
        first_missing_index = next((index for index, stage in enumerate(phases) if not stage_path(package_root, stage, slot).is_file()), len(phases))
        if first_missing_index == 0:
            result[slot] = 'materials'
            continue
        last_completed_index = first_missing_index - 1
        last_completed_stage = phases[last_completed_index]
        if already_validated(last_completed_stage, slot):
            if last_completed_stage == 'copy' and (not delivery_copy_has_audio(slot)):
                result[slot] = 'copy'
                continue
            if last_completed_stage == 'execution' and validate_execution_documents:
                try:
                    load_plan(stage_path(package_root, 'execution', slot))
                except RuntimeError as exc:
                    raise StageContractError(str(exc)) from exc
            result[slot] = phases[first_missing_index] if first_missing_index < len(phases) else None
            continue
        try:
            assert_current_stage(package_root, phases[last_completed_index], slot, upstream_documents=current_upstream_documents())
            if last_completed_stage == 'copy' and (not delivery_copy_has_audio(slot)):
                result[slot] = 'copy'
                continue
            if phases[last_completed_index] == 'execution' and validate_execution_documents:
                try:
                    load_plan(stage_path(package_root, 'execution', slot))
                except RuntimeError as exc:
                    raise StageContractError(str(exc)) from exc
            result[slot] = phases[first_missing_index] if first_missing_index < len(phases) else None
            continue
        except (StageContractError, SourceValidationError, OSError, ValueError, KeyError):
            pass
        earliest_invalid_index = 0
        for index in range(last_completed_index - 1, -1, -1):
            try:
                assert_current_stage(package_root, phases[index], slot, upstream_documents=upstream_documents)
                earliest_invalid_index = index if phases[index] == 'copy' and (not delivery_copy_has_audio(slot)) else index + 1
                break
            except (StageContractError, SourceValidationError, OSError, ValueError, KeyError):
                continue
        result[slot] = phases[earliest_invalid_index]
    phases = all_phases
    current_task_id = _registered_direction_task_id(package_root)
    if current_task_id:
        for slot in slots:
            story_path = package_root / 'REDACTED_17' / f'{slot}_story.json'
            recorded_task_id = ''
            if story_path.is_file():
                try:
                    recorded_task_id = str(load_json(story_path).get('direction_task_id', '')).strip()
                except (OSError, ValueError, AttributeError):
                    recorded_task_id = ''
            if recorded_task_id == current_task_id:
                continue
            current_stage = result.get(slot)
            if current_stage is None or phases.index('direction') < phases.index(current_stage):
                result[slot] = 'direction'
    if script_target and current_task_id:
        try:
            from scripts.tts_writing_facts import direction_facts_need_refresh
        except ImportError:
            from tts_writing_facts import direction_facts_need_refresh
        draft_path = package_root / 'REDACTED_35'
        draft = load_json(draft_path) if draft_path.is_file() else {}
        needs_direction = direction_facts_need_refresh(package_root, current_task_id) or (operation.get('kind') != 'copy' and (draft.get('operation_id') != operation.get('operation_id') or draft.get('direction_task_id') != current_task_id))
        for slot in slots:
            stage = result[slot]
            if stage in {'materials', 'source_story', 'direction'}:
                continue
            if needs_direction:
                result[slot] = 'direction'
            else:
                try:
                    _deferred_call('aheng_copy', 'script_delivery_evidence', package_root, [slot], operation)
                except (StageContractError, OSError, ValueError, KeyError):
                    result[slot] = 'copy'
    return result

def _phase_event(stdout: str) -> dict[str, Any] | None:
    try:
        value = json.loads(stdout)
    except (TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None

def _registered_package_record(package_root: Path, package_name: str, *, state: dict[str, Any] | None=None) -> dict[str, Any] | None:
    state = state if isinstance(state, dict) else load_state()
    for item in [state.get('active'), *state.get('suspended_packages', [])]:
        if not isinstance(item, dict) or item.get('name') != package_name:
            continue
        if Path(str(item.get('root', ''))).expanduser().resolve() == package_root:
            return item
    return None

def ensure_package_registered(package_root: Path, package_name: str, expected_count: int | None=None) -> dict[str, Any]:
    existing = _registered_package_record(package_root, package_name)
    if existing is not None:
        return {'registered': True, 'created': False, 'stage': existing.get('stage')}
    try:
        from scripts.content_package_gate import start_package
    except ImportError:
        from content_package_gate import start_package
    expected_count = DEFAULT_RESTAURANT_PRODUCTION_SLOTS if expected_count is None else expected_count
    start_package(package_name, package_root, expected_count)
    return {'registered': True, 'created': True, 'stage': 'editing', 'expected_count': expected_count}

def _current_registered_export(record: dict[str, Any], slot: str, *, execution_is_current: bool=False) -> dict[str, Any] | None:
    return current_registered_export(record, slot, execution_is_current=execution_is_current)
DELIVERY_RESUME_STAGES = ('export_registration', 'project_build', 'native_finish', 'render', 'technical_qa')

def _active_delivery_processes(package_name: str) -> dict[str, Any] | None:
    return active_jianying_producers(package_name)

def _original_audio_recovery(package_root: Path, slot: str) -> dict[str, Any] | None:
    path = package_root / 'REDACTED_22' / f'{slot}REDACTED_21'
    if not path.is_file():
        return None
    try:
        from scripts.aheng_smart_edit import original_onset_preparation_gaps
        from scripts.aheng_program_model import original_speech_rate_authorization
    except ImportError:
        from aheng_smart_edit import original_onset_preparation_gaps
        from aheng_program_model import original_speech_rate_authorization
    plan = load_json(path)
    gaps = original_onset_preparation_gaps(plan)
    record = _registered_package_record(package_root, package_root.name) or {}
    if gaps:
        try:
            from scripts.jianying.preserved_voice import completed_original_voice_assets
        except ImportError:
            from jianying.preserved_voice import completed_original_voice_assets
        try:
            preserved = completed_original_voice_assets(plan, record=record, inspecting_asset=True)
        except Exception:
            preserved = {}
        gaps = [row for row in gaps if row.get('node_index') not in preserved]
    operation = record.get('current_operation', {})
    if operation.get('revision_context', {}).get('copy_rework', {}).get('mode') == 'audio_only' and record.get('stage') not in {'exported', 'technical_qa_passed', 'visual_qa_passed'}:
        gaps.extend((row for row in original_onset_preparation_gaps(plan, require_current_pause_cleanup=True) if row.get('kind') == 'registered_pause_cleanup_change'))
    authorization = original_speech_rate_authorization(record.get('current_operation', {}), slot)
    if authorization and plan.get('audio_program', {}).get('original_rate_authorization') != authorization:
        gaps.append({'kind': 'registered_rate_change', 'reason': 'REDACTED_36'})
    if not gaps:
        return None
    return {'resume_from': 'execution', 'last_valid_stage': 'copy', 'original_audio_preparation': gaps, 'resume_reason': 'REDACTED_37'}

def _delivery_recovery(package_root: Path, record: dict[str, Any] | None, slot: str, target: str, *, execution_is_current: bool=False) -> dict[str, Any]:
    pending = _original_audio_recovery(package_root, slot) or {'resume_from': 'project_build', 'last_valid_stage': 'execution'}
    if any((row.get('kind') in {'registered_rate_change', 'registered_pause_cleanup_change', 'removed_protected_source_audio'} for row in pending.get('original_audio_preparation', []))):
        return pending
    if record is None:
        return pending
    try:
        from scripts.content_package_gate import GateError, PendingJointNativeFinish, _verified_native_finish, _verified_registered_project, _pending_export_autosave, _pending_native_materialization, _recoverable_untracked_native_materialization, registered_export_file_gaps, superseded_delivery_output_recovery, _registered_plan_rejected_by_current_operation, current_slot_visual_qa
        from scripts.technical_qa_cache import cache_path, load_current
    except ImportError:
        from content_package_gate import GateError, PendingJointNativeFinish, _verified_native_finish, _verified_registered_project, _pending_export_autosave, _pending_native_materialization, _recoverable_untracked_native_materialization, registered_export_file_gaps, superseded_delivery_output_recovery, _registered_plan_rejected_by_current_operation, current_slot_visual_qa
        from technical_qa_cache import cache_path, load_current
    if registered_export_file_gaps(record, [slot]):
        return {**pending, 'resume_from': 'export_registration'}
    exported = _current_registered_export(record, slot, execution_is_current=execution_is_current)
    if exported is not None:
        qa = load_current(Path(str(exported['path'])), package_root / 'REDACTED_18' / f'{slot}_copy.json', cache_path(package_root, slot), registered_results=record.get('evidence', {}).get('technical_qa'))
        content_reviewed = qa is not None and (record.get('stage') in {'visual_qa_passed', 'user_accepted', 'cloud_verified', 'archived'} and isinstance(record.get('evidence', {}).get('visual_qa'), dict) or current_slot_visual_qa(record, slot) is not None)
        return {'resume_from': 'technical_qa' if target == 'export' and qa is None else None, 'last_valid_stage': 'exported' if qa is None else 'visual_qa_passed' if content_reviewed else 'technical_qa_passed', 'export_path': str(exported['path'])}
    try:
        project = _verified_registered_project(record, slot)
    except (GateError, OSError, ValueError) as exc:
        if _registered_plan_rejected_by_current_operation(record, slot):
            return {**pending, 'resume_reason': str(exc)}
        try:
            materialization = _pending_native_materialization(record, slot)
        except (GateError, OSError, ValueError) as materialization_error:
            return {**pending, 'resume_reason': str(materialization_error)}
        if materialization is not None:
            registered = record.get('evidence', {}).get('jianying_projects', {}).get(slot, {})
            return {**pending, 'resume_from': 'native_finish', 'last_valid_stage': 'project_built', 'project_path': registered.get('path'), 'resume_reason': f'REDACTED_38{materialization}'}
        try:
            recovery_source = _recoverable_untracked_native_materialization(record, slot)
        except (GateError, OSError, ValueError) as recovery_error:
            return {**pending, 'resume_reason': str(recovery_error)}
        if recovery_source is not None:
            registered = record.get('evidence', {}).get('jianying_projects', {}).get(slot, {})
            return {**pending, 'resume_from': 'native_finish', 'last_valid_stage': 'project_built', 'project_path': registered.get('path'), 'resume_reason': f'REDACTED_39{recovery_source}'}
        try:
            autosave = _pending_export_autosave(record, slot)
        except PendingJointNativeFinish as joint_error:
            return {**pending, 'resume_from': 'native_finish', 'last_valid_stage': 'project_built', 'resume_reason': str(joint_error)}
        except (GateError, OSError, ValueError) as autosave_error:
            return {**pending, 'resume_reason': str(autosave_error)}
        if autosave is not None:
            return {**pending, 'resume_from': 'render', 'last_valid_stage': 'native_finish', 'resume_reason': f'REDACTED_40{autosave}'}
        return {**pending, 'resume_reason': str(exc)}
    pending.update(last_valid_stage='project_built', project_path=project['path'])
    if target != 'export':
        return {**pending, 'resume_from': None}
    try:
        _verified_native_finish(record, slot)
    except (GateError, OSError, ValueError) as exc:
        output_recovery = superseded_delivery_output_recovery(record, [slot])
        if output_recovery is not None:
            return {**pending, 'resume_from': 'native_finish', 'resume_reason': output_recovery['reason'], 'REDACTED_41': output_recovery}
        return {**pending, 'resume_from': 'native_finish', 'resume_reason': str(exc)}
    return {**pending, 'resume_from': 'render', 'last_valid_stage': 'native_finish'}

def _inspect_export_file_gaps(result: dict[str, Any], package_root: Path, package_name: str, *, registered_record: dict[str, Any] | None=None) -> None:
    try:
        from scripts.content_package_gate import registered_export_file_gaps
    except ImportError:
        from content_package_gate import registered_export_file_gaps
    record = registered_record or _registered_package_record(package_root, package_name)
    slots = result.get('slots', {})
    if record is None or not isinstance(slots, dict):
        return
    gaps = registered_export_file_gaps(record, slots)
    if gaps:
        result['ok'] = False
        result['delivery_file_gaps'] = gaps
        result['errors'] = [f"{slot}: {row['reason']}: {row['path']}REDACTED_42" for slot, rows in gaps.items() for row in rows]

def reopen_for_modification(package_root: Path, package_name: str, slots: list[str], instruction: str, *, source: str='REDACTED_43', preserve_unregistered_slots: list[str] | None=None, user_message_ids: list[str] | None=None, user_quotes: list[str] | None=None) -> dict[str, Any]:
    try:
        from scripts.content_package_gate import editing_reopen_required, reopen_editing
    except ImportError:
        from content_package_gate import editing_reopen_required, reopen_editing
    record = _registered_package_record(package_root, package_name)
    if record is None or not editing_reopen_required(record, slots, preserve_unregistered_slots=preserve_unregistered_slots or []):
        return {'reopened': False, 'reason': 'already_editing_or_unregistered'}
    reopen_editing(package_name, slots, reason=instruction or 'REDACTED_44', user_quote=instruction, source=source, preserve_unregistered_slots=preserve_unregistered_slots, user_message_ids=user_message_ids, user_quotes=user_quotes)
    return {'reopened': True, 'slots': slots}

def _phase(errors: list[str]) -> dict[str, Any]:
    return {'valid': not errors, 'errors': errors}

def _missing_registered_package(package_root: Path, package_name: str, state: dict | None=None) -> dict | None:
    root = Path(package_root).expanduser().resolve()
    if root.is_dir():
        return None
    record = _registered_package_record(root, package_name, state=state)
    if record is None:
        return None
    operation = record.get('current_operation', {})
    return {'ok': False, 'package_root': str(root), 'package_name': package_name, 'operation': operation, 'current_phase': 'package_location', 'requested_target_completed': False, 'slots': {slot: {'resume_from': 'package_location', 'ready_for_build': False, 'last_valid_stage': None} for slot in operation.get('scope_slots', [])}, 'errors': [f"REDACTED_45{root}REDACTED_46{record.get('stage')}REDACTED_47"]}

def _operation_work_slots(operation, requested_slots, record=None):
    scope = normalize_slots(operation.get('scope_slots', []))
    selected = normalize_slots(requested_slots) if requested_slots else scope
    if set(selected) - set(scope):
        raise StageContractError(f'REDACTED_48{selected}REDACTED_49{scope}')
    if not record or operation.get('delivery_target') != 'export':
        return selected
    try:
        from scripts.content_package_gate import preserved_delivery_by_slot
    except ImportError:
        from content_package_gate import preserved_delivery_by_slot
    completed = preserved_delivery_by_slot(record, selected)
    return [slot for slot in selected if slot not in completed or completed[slot].get('resume_from') is not None]

def _work_slots_in_scope_order(scope_slots, candidates):
    pending = set(normalize_slots(candidates)) if candidates else set()
    return [slot for slot in normalize_slots(scope_slots) if slot in pending]

def _preserved_delivery(package_root: Path, package_name: str, operation: dict, slots: list[str], record: dict | None) -> dict | None:
    if not record or not slots or operation.get('delivery_target') != 'export':
        return None
    try:
        from scripts.content_package_gate import preserved_delivery_by_slot
    except ImportError:
        from content_package_gate import preserved_delivery_by_slot
    rows = preserved_delivery_by_slot(record, slots)
    if set(rows) != set(slots):
        return None
    result = {'ok': True, 'package_root': str(package_root), 'package_name': package_name, 'operation': operation, 'slots': rows, 'historical_delivery': True, 'current_phase': 'technical_qa_passed', 'mechanically_ready': False}
    _inspect_export_file_gaps(result, package_root, package_name, registered_record=record)
    return result

def _registered_direction_task_id(package_root: Path, *, state: dict[str, Any] | None=None, slot: str | None=None) -> str:
    try:
        operation = current_operation_for_package(package_root, state=state)
    except Exception:
        operation = {}
    retained = retained_direction_binding_for_operation(operation, slot)
    if retained:
        return str(retained['direction_task_id'])
    try:
        binding = current_requirement_for_package(package_root, state=state)
    except Exception:
        return ''
    if str(binding.get('direction_binding_origin', '')) != 'registered_task':
        return ''
    return str(binding.get('direction_task_id', '')).strip()

def _operation_consumes_original_speech(operation: dict[str, Any] | None) -> bool:
    operation = operation or {}
    slots = operation.get('scope_slots', [])
    if slots and all((operation.get('editing_routes_by_slot', {}).get(slot) == 'music_led' for slot in slots)):
        return False
    return str(operation.get('requested_voice_route', '')).strip() != 'tts_only'

def _blocking_transcription_review_items(review_items: list[dict[str, Any]], materials: dict[str, Any]) -> list[dict[str, Any]]:
    rejected_event_ids: set[str] = set()
    usable_event_count = 0
    for source in materials.get('materials', []):
        source_id = str(source.get('file', ''))
        for segment in (source.get('speech_extraction_review') or {}).get('segments', []):
            event_id = f"REDACTED_50{source_id}::{segment.get('speech_segment_id', '')}"
            if segment.get('availability') == 'reject':
                rejected_event_ids.add(event_id)
            elif segment.get('speech_role') != 'production_direction':
                usable_event_count += 1
    if not usable_event_count:
        return review_items
    return [item for item in review_items if str(item.get('event_id', '')) not in rejected_event_ids]

def inspect_package(package_root: Path, package_name: str, slots: list[str] | None=None, *, compact_result: bool=False, workflow_state: dict[str, Any] | None=None) -> dict[str, Any]:
    inspection_started = time.perf_counter()
    missing = _missing_registered_package(package_root, package_name, workflow_state)
    if missing is not None:
        return project_workflow_result(missing, workflow_state=workflow_state) if compact_result else missing
    cache_before = material_validation_cache_stats()
    timings = {phase: 0.0 for phase in PHASES}
    package_root, package_name = resolve_package(package_root, package_name)
    if workflow_state is None:
        try:
            workflow_state = load_state()
        except Exception:
            workflow_state = None
    try:
        cloud_operation = current_operation_for_package(package_root, state=workflow_state)
    except Exception:
        cloud_operation = {}
    try:
        from scripts.aheng_stage_contracts import is_bgm_refresh_operation, assert_bgm_refresh_plan
    except ImportError:
        from aheng_stage_contracts import is_bgm_refresh_operation, assert_bgm_refresh_plan
    selected = slots or cloud_operation.get('scope_slots', [])
    preserved = _preserved_delivery(package_root, package_name, cloud_operation, normalize_slots(selected), _registered_package_record(package_root, package_name, state=workflow_state)) if selected else None
    if preserved is not None:
        return project_workflow_result(preserved, workflow_state=workflow_state) if compact_result else preserved
    if is_bgm_refresh_operation(cloud_operation, selected):
        selected = normalize_slots(selected)
        results = {}
        for slot in selected:
            errors = []
            try:
                assert_bgm_refresh_plan(package_root, slot)
            except Exception as exc:
                errors.append(str(exc))
            results[slot] = {'execution': _phase(errors), 'ready_for_build': not errors, 'earliest_invalid_stage': 'execution' if errors else None, 'last_valid_stage': None if errors else 'execution', 'resume_from': 'execution' if errors else 'project_build'}
        result = {'package_root': str(package_root), 'package_name': package_name, 'operation': cloud_operation, 'slots': results, 'mechanically_ready': all((row['ready_for_build'] for row in results.values())), 'current_phase': 'finish_delivery'}
        _inspect_export_file_gaps(result, package_root, package_name)
        return project_workflow_result(result, workflow_state=workflow_state) if compact_result else result
    if is_cloud_operation(cloud_operation):
        try:
            from scripts.aheng_copy import validate_copies
            from scripts.aheng_execution import _cloud_cut_registered_project
            from scripts.jianying.plan_builder import load_plan_with_current_content as cloud_load_current_plan
        except ImportError:
            from aheng_copy import validate_copies
            from aheng_execution import _cloud_cut_registered_project
            from jianying.plan_builder import load_plan_with_current_content as cloud_load_current_plan
        selected = normalize_slots(slots or cloud_operation.get('scope_slots', []))
        results = {}
        registered_record = _registered_package_record(package_root, package_name, state=workflow_state) if isinstance(workflow_state, dict) else _registered_package_record(package_root, package_name)
        for slot in selected:
            errors, last_valid, resume = ([], None, None)
            stage_documents: dict[str, dict[str, Any]] = {}
            for stage in ('copy', 'materials', 'execution'):
                try:
                    stage_document = assert_current_stage(package_root, stage, slot)
                    stage_documents[stage] = stage_document
                    if stage == 'copy':
                        locked_cloud_script_source(cloud_operation)
                        validate_copies(package_root, [slot], prepared_copies={slot: stage_document})
                    elif stage == 'execution':
                        cloud_load_current_plan(package_root / 'REDACTED_22' / f'{slot}REDACTED_21', copy_chain_prevalidated=True, validated_materials=stage_documents.get('materials'), validated_copy=stage_documents.get('copy'))
                    last_valid = stage
                except Exception as exc:
                    errors.append(str(exc))
                    resume = stage
                    break
            project = _cloud_cut_registered_project(package_root, package_name, slot) if not errors else None
            row = {'resume_from': resume, 'last_valid_stage': last_valid, 'ready_for_build': not errors, 'project_built': project is not None, 'project': project, 'errors': errors}
            if not errors:
                delivery = _delivery_recovery(package_root, registered_record, slot, str(cloud_operation.get('delivery_target', 'project')), execution_is_current=True)
                row.update(delivery)
                registered_project = (registered_record or {}).get('evidence', {}).get('jianying_projects', {}).get(slot)
                if project is None and isinstance(registered_project, dict):
                    row['project'] = copy.deepcopy(registered_project)
                    row['project_built'] = True
            results[slot] = row
        result = {'package_root': str(package_root), 'package_name': package_name, 'operation': cloud_operation, 'slots': results, 'mechanically_ready': all((row['ready_for_build'] for row in results.values())), 'current_phase': 'project_built' if all((row['project_built'] for row in results.values())) else 'cloud_cut'}
        _inspect_export_file_gaps(result, package_root, package_name, registered_record=registered_record)
        return project_workflow_result(result, workflow_state=workflow_state) if compact_result else result
    materials_path = package_root / 'REDACTED_17' / 'materials.json'
    materials_ledger: dict[str, Any] | None = None
    upstream_documents: dict[tuple[str, str], dict[str, Any]] = {}
    material_errors: list[str] = []
    stage_started = time.perf_counter()
    if not materials_path.is_file():
        material_errors.append(f'REDACTED_51{materials_path}')
    else:
        try:
            materials_ledger = load_json(materials_path)
            upstream_documents = _material_upstream_snapshot(package_root, materials_document=materials_ledger)
            validate_material_source(package_root, materials_path, stage_upstream_documents=upstream_documents)
        except Exception as exc:
            material_errors.append(str(exc))
    timings['materials'] += time.perf_counter() - stage_started
    source_errors = []
    source_story_document: dict[str, Any] | None = None
    source_started = time.perf_counter()
    if material_errors:
        source_errors.append('REDACTED_52')
    else:
        source_story_path = package_root / 'REDACTED_17' / 'source_story.json'
        if not source_story_path.is_file():
            source_errors.append(f'REDACTED_53{source_story_path}')
        else:
            try:
                source_story_document = load_json(source_story_path)
                upstream_documents['source_story', 'A'] = source_story_document
                assert_current_stage(package_root, 'source_story', 'A', upstream_documents=upstream_documents)
            except Exception as exc:
                source_errors.append(str(exc))
    timings['source_story'] += time.perf_counter() - source_started
    selected_slots = resolve_dynamic_slots(package_root, slots, cloud_operation.get('scope_slots') or ['A'])
    if isinstance(source_story_document, dict):
        for slot in selected_slots:
            upstream_documents['source_story', slot] = source_story_document
    results: dict[str, Any] = {}
    for slot in selected_slots:
        current_direction_task_id = _registered_direction_task_id(package_root, state=workflow_state, slot=slot)
        require_registered_direction_owner = bool(current_direction_task_id)
        stage_errors: dict[str, list[str]] = {'materials': list(material_errors), 'source_story': [] if cloud_operation.get('editing_routes_by_slot', {}).get(slot) == 'music_led' else list(source_errors), 'direction': [], 'copy': [], 'execution': []}
        story_path = package_root / 'REDACTED_17' / f'{slot}_story.json'
        copy_path = package_root / 'REDACTED_18' / f'{slot}_copy.json'
        plan_path = package_root / 'REDACTED_22' / f'{slot}REDACTED_21'
        story: dict[str, Any] | None = None
        stage_started = time.perf_counter()
        if material_errors or stage_errors['source_story']:
            stage_errors['direction'].append('REDACTED_54')
        elif not story_path.is_file():
            stage_errors['direction'].append(f'REDACTED_55{story_path}')
        else:
            try:
                story = assert_current_stage(package_root, 'direction', slot, upstream_documents=upstream_documents)
                upstream_documents['direction', slot] = story
                assert_story_voice_spine(story)
                if require_registered_direction_owner:
                    recorded_task_id = str(story.get('direction_task_id', '')).strip()
                    if recorded_task_id != current_direction_task_id:
                        stage_errors['direction'].append(f"REDACTED_56{current_direction_task_id}REDACTED_57{recorded_task_id or 'REDACTED_58'}")
                if cloud_operation.get('delivery_target') == 'script':
                    try:
                        from scripts.tts_writing_facts import direction_facts_need_refresh
                    except ImportError:
                        from tts_writing_facts import direction_facts_need_refresh
                    if direction_facts_need_refresh(package_root, current_direction_task_id):
                        stage_errors['direction'].append('REDACTED_59')
                stage_errors['direction'].extend(validate_story_inputs(story_path, story, validated_ledger=materials_ledger, validated_material_view=upstream_documents.get(('materials', 'A'))))
            except Exception as exc:
                stage_errors['direction'].append(str(exc))
        timings['direction'] += time.perf_counter() - stage_started
        stage_started = time.perf_counter()
        if not copy_path.is_file():
            stage_errors['copy'].append(f'REDACTED_60{copy_path}')
        elif story is not None and (not stage_errors['direction']):
            try:
                if cloud_operation.get('delivery_target') == 'script':
                    _deferred_call('aheng_copy', 'script_delivery_evidence', package_root, [slot], cloud_operation)
                copy_value = assert_current_stage(package_root, 'copy', slot, upstream_documents=upstream_documents)
                upstream_documents['copy', slot] = copy_value
                lint = {'hard_errors': []} if cloud_operation.get('delivery_target') == 'script' else lint_copy(story, copy_value)
                stage_errors['copy'].extend(map(str, lint.get('hard_errors', [])))
                if not stage_errors['copy'] and cloud_operation.get('delivery_target') != 'script':
                    validate_audio_candidates(story_path, copy_path, story, copy_document=copy_value)
            except (StageContractError, SourceValidationError, ValueError, OSError, KeyError) as exc:
                stage_errors['copy'].append(str(exc))
        else:
            stage_errors['copy'].append('REDACTED_61')
        timings['copy'] += time.perf_counter() - stage_started
        stage_started = time.perf_counter()
        if not plan_path.is_file():
            stage_errors['execution'].append(f'REDACTED_62{plan_path}')
        elif not any((stage_errors[phase] for phase in ('materials', 'source_story', 'direction', 'copy'))):
            try:
                plan = assert_current_stage(package_root, 'execution', slot, upstream_documents=upstream_documents)
                upstream_documents['execution', slot] = plan
                validate_plan(plan, validated_story=story, validated_copy=copy_value, validated_materials=materials_ledger, copy_receipt_prevalidated=True)
                if _subtitle_presentation_compile_pending(package_root, slot, cloud_operation, plan):
                    stage_errors['execution'].append('REDACTED_63')
                package = plan.get('package', {})
                if Path(str(package.get('root', ''))).expanduser().resolve() != package_root:
                    stage_errors['execution'].append('REDACTED_64')
                if str(package.get('name', '')) != package_name:
                    stage_errors['execution'].append('REDACTED_65')
                if str(package.get('slot', '')).upper() != slot:
                    stage_errors['execution'].append('REDACTED_66')
                _validate_current_content_chain(plan, package_root, validated_materials=materials_ledger, validated_story=story, validated_copy=copy_value, upstream_documents=upstream_documents, copy_chain_prevalidated=True)
            except Exception as exc:
                stage_errors['execution'].append(str(exc))
        else:
            stage_errors['execution'].append('REDACTED_67')
        timings['execution'] += time.perf_counter() - stage_started
        earliest = next((phase for phase in PHASES if stage_errors[phase]), None)
        results[slot] = {phase: _phase(stage_errors[phase]) for phase in PHASES}
        results[slot].update({'earliest_invalid_stage': earliest, 'ready_for_build': earliest is None, 'last_valid_stage': PHASES[PHASES.index(earliest) - 1] if earliest and PHASES.index(earliest) else PHASES[-1] if earliest is None else None, 'resume_from': earliest})
    diversity_started = time.perf_counter()
    diversity = audit_delivery_diversity(package_root, focus_slots=results, materials_override=materials_ledger) if materials_path.is_file() else {'passed': False, 'errors_by_slot': {}, 'status': 'materials_missing'}
    diversity_seconds = time.perf_counter() - diversity_started
    for slot, diversity_errors in diversity.get('errors_by_slot', {}).items():
        if slot not in results or not diversity_errors:
            continue
        errors = results[slot]['execution']['errors']
        errors.extend((error for error in diversity_errors if error not in errors))
        results[slot]['execution']['valid'] = False
        results[slot]['earliest_invalid_stage'] = next((phase for phase in PHASES if not results[slot][phase]['valid']))
        results[slot]['ready_for_build'] = False
    cache_after = material_validation_cache_stats()
    for result in results.values():
        earliest = result['earliest_invalid_stage']
        result['resume_from'] = earliest
        result['last_valid_stage'] = PHASES[PHASES.index(earliest) - 1] if earliest and PHASES.index(earliest) else PHASES[-1] if earliest is None else None
    try:
        capacity = source_story_capacity(package_root)
    except Exception as exc:
        capacity = {'status': 'invalid_source_story', 'error': str(exc)}
    viable_count = sum((1 for item in results.values() if item['ready_for_build']))
    all_plans_present = all(((package_root / 'REDACTED_22' / f'{slot}REDACTED_21').is_file() for slot in selected_slots))
    capacity.update({'scheduled_delivery_count': len(selected_slots), 'scheduled_slots': selected_slots, 'viable_delivery_count': viable_count, 'viability_status': 'validated' if materials_ledger is not None and all_plans_present else 'pending_execution_plan_validation' if materials_ledger is not None else 'materials_invalid'})
    incremental_started = time.perf_counter()
    explicit_material_work = bool(cloud_operation.get('required_proxy_object_ids') or cloud_operation.get('required_material_information'))
    if not material_errors and (not explicit_material_work):
        incremental_work = {'available': True, 'schema_version': 1, 'requested_slots': selected_slots, 'materials_authoring_required': False, 'status': 'current_committed_materials_reused'}
    else:
        try:
            incremental_work = plan_incremental_material_work(package_root, selected_slots)
        except Exception as exc:
            incremental_work = {'available': False, 'error': str(exc), 'note': 'REDACTED_68'}
    incremental_seconds = time.perf_counter() - incremental_started
    if incremental_work.get('available', True) is not False and incremental_work.get('materials_authoring_required') is True:
        for result in results.values():
            if not result['materials']['errors']:
                result['materials'] = _phase(['REDACTED_69'])
            result.update(earliest_invalid_stage='materials', resume_from='materials', last_valid_stage=None, ready_for_build=False)
        capacity['viable_delivery_count'] = 0
    result = {'package_name': package_name, 'package_root': str(package_root), 'slots': results, 'production_capacity': capacity, 'delivery_diversity': diversity, 'mechanically_ready': all((item['ready_for_build'] for item in results.values())), 'incremental_work': incremental_work, 'performance': {'elapsed_seconds': round(time.perf_counter() - inspection_started, 3), 'stage_seconds': {phase: round(seconds, 3) for phase, seconds in timings.items()}, 'delivery_diversity_seconds': round(diversity_seconds, 3), 'incremental_work_seconds': round(incremental_seconds, 3), 'material_validation_cache': {key: cache_after.get(key, 0) - cache_before.get(key, 0) for key in cache_after}}}
    if materials_ledger is not None and _operation_consumes_original_speech(cloud_operation):
        try:
            from scripts.aheng_speech_events import transcription_review_items
        except ImportError:
            from aheng_speech_events import transcription_review_items
        result['transcription_review'] = transcription_review_items(package_root, materials_ledger)
    _inspect_export_file_gaps(result, package_root, package_name, registered_record=_registered_package_record(package_root, package_name, state=workflow_state) if isinstance(workflow_state, dict) else None)
    return project_workflow_result(result, workflow_state=workflow_state) if compact_result else result

def _project_build_blocking_artifact_gaps(resolution: dict[str, Any], slots: list[str]) -> list[dict[str, Any]]:
    requested = {str(slot).strip().upper() for slot in slots}
    rebuild_reason = 'REDACTED_70'
    blockers: list[dict[str, Any]] = []
    for row in resolution.get('unfinished', []):
        if not isinstance(row, dict):
            blockers.append(row)
            continue
        if row.get('stage') == 'project_registration' and str(row.get('slot', '')).strip().upper() in requested and (row.get('failure') == rebuild_reason):
            continue
        blockers.append(row)
    return blockers

def _resolve_conditional_quick_take_scope(package_root: Path, package_name: str, operation: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(operation.get('quick_take_policy'), dict):
        return operation
    materials_path = package_root / 'REDACTED_17' / 'materials.json'
    if not materials_path.is_file():
        return operation
    try:
        from scripts import aheng_creative_authoring
    except ImportError:
        import aheng_creative_authoring
    materials = load_json(materials_path)
    creative_input = aheng_creative_authoring.build_creative_input(package_root, instruction='', validated_materials=materials)
    try:
        from scripts.visual_selection_policy import separate_character_genders, source_character_genders
    except ImportError:
        from visual_selection_policy import separate_character_genders, source_character_genders
    genders = separate_character_genders(operation, operation.get('scope_slots') or ['A', 'B'])
    if operation['quick_take_policy'].get('preferred_slots') == ['A', 'B']:
        selection = {'slot_genders': {slot: genders[slot] for slot in ('A', 'B') if slot in genders}, 'source_genders': source_character_genders(materials), 'required_quotes_by_slot': operation.get('required_original_quotes', {})}
        events = creative_input['dialogue_events']
        bindings = aheng_creative_authoring.select_quick_take_bindings(events, **selection)
        if bindings:
            try:
                from scripts.aheng_shot_allocator import available_original_event_ids, load_reservation_plans
            except ImportError:
                from aheng_shot_allocator import available_original_event_ids, load_reservation_plans
            available_ids = available_original_event_ids(materials, events, load_reservation_plans(package_root, operation.get('scope_slots') or ['A', 'B']))
            bindings = aheng_creative_authoring.select_quick_take_bindings([event for event in events if event.get('source_event_id') in available_ids], **selection)
    else:
        bindings = {} if genders else aheng_creative_authoring.select_quick_take_bindings(creative_input['dialogue_events'])
    stat = materials_path.stat()
    return resolve_quick_take_outputs(package_name, operation_id=str(operation.get('operation_id', '')), quick_take_bindings=bindings, material_identity={'path': str(materials_path.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns})

def run_workflow(package_root: Path, package_name: str, requested_slots: list[str], from_stage: str, build_projects: bool, max_parallel_builds: int=0, *, finish_delivery: bool=False, model: str | None=None, timeout_seconds: int=1200, instruction: str='', materials_revision_object_id: str | None=None, materials_revision_note: str='', materials_speech_need: str='auto', compact_result: bool=False, stop_after_copy: bool=False) -> dict[str, Any]:
    package_root, package_name = resolve_package(package_root, package_name)
    recorded_requirement = current_requirement_for_package(package_root)
    recorded_text = str(recorded_requirement.get('text', '')).strip()
    operation_instruction = instruction.strip()
    recorded_operation = current_operation_for_package(package_root)
    assert_operation_running(package_root, str(recorded_operation.get('operation_id', '')))
    explicit_work_scope = bool(requested_slots)
    initial_operation_scope = normalize_slots(recorded_operation.get('scope_slots', []))
    requested_scope = normalize_slots(requested_slots) if requested_slots else initial_operation_scope
    package_record = _registered_package_record(package_root, package_name)
    work_slots = _operation_work_slots(recorded_operation, requested_slots, package_record)
    preserved = _preserved_delivery(package_root, package_name, recorded_operation, requested_scope, package_record)
    if preserved is not None:
        preserved['requested_target_completed'] = not bool(preserved.get('errors'))
        return project_workflow_result(preserved) if compact_result else preserved
    requested_slots = work_slots
    operation_slots = normalize_slots(recorded_operation.get('scope_slots', [])) if isinstance(recorded_operation.get('scope_slots'), list) and recorded_operation.get('scope_slots') else []
    copy_revision_context = recorded_operation.get('revision_context', {})
    continuing_saved_local_operation = bool(operation_instruction and (str(recorded_operation.get('kind', '')).strip() in {'visual', 'subtitle'} or (str(recorded_operation.get('kind', '')).strip() == 'copy' and isinstance(copy_revision_context, dict) and bool(copy_revision_context.get('copy_rework') or copy_revision_context.get('original_onsets') or copy_revision_context.get('original_deletions')))) and (operation_instruction == str(recorded_operation.get('user_text', '')).strip()) and (set(normalize_slots(requested_slots)) <= set(operation_slots)))
    if operation_instruction and from_stage != 'execution' and (operation_instruction != recorded_text) and (not continuing_saved_local_operation) and (not materials_revision_object_id):
        raise StageContractError('REDACTED_71')
    instruction = recorded_text
    execution_instruction = visual_instruction_for_operation(recorded_operation, recorded_text, operation_instruction)
    slots = normalize_slots(requested_slots)
    if build_projects and (not finish_delivery):
        try:
            from scripts.content_package_gate import assert_registered_export_files_current
        except ImportError:
            from content_package_gate import assert_registered_export_files_current
        existing_record = _registered_package_record(package_root, package_name)
        if existing_record is not None:
            assert_registered_export_files_current(existing_record, slots)
    if finish_delivery:
        build_projects = True
    registered_artifact_resolver = None
    if build_projects:
        try:
            from scripts.content_package_gate import resolve_current_artifacts as resolve_registered_artifacts
        except ImportError:
            from content_package_gate import resolve_current_artifacts as resolve_registered_artifacts
        registered_artifact_resolver = resolve_registered_artifacts
        artifact_resolution = registered_artifact_resolver(package_name, slots, package_root=package_root)
    else:
        artifact_resolution = resolve_current_artifacts(package_root, slots)
    content_artifacts_written = False
    records: list[dict[str, Any]] = [{'phase': 'entry_provenance', 'result': _entry_provenance(package_root, recorded_operation)}, {'phase': 'production_function_order', 'result': list(PRODUCTION_FUNCTION_ORDER)}, {'phase': 'artifact_resolution', 'result': artifact_resolution}]
    validated_stage_artifacts = artifact_resolution.get('validated_stage_artifacts', [])
    materials_current = any((isinstance(row, dict) and row.get('stage') == 'materials' for row in validated_stage_artifacts))
    if materials_current and isinstance(recorded_operation.get('quick_take_policy'), dict):
        previous_scope = list(slots)
        recorded_operation = _resolve_conditional_quick_take_scope(package_root, package_name, recorded_operation)
        resolved_scope = normalize_slots(recorded_operation.get('scope_slots', []))
        slots = [slot for slot in slots if slot in resolved_scope]
        if not explicit_work_scope:
            slots += [slot for slot in resolved_scope if slot not in initial_operation_scope]
        requested_slots = list(slots)
        if slots != previous_scope:
            artifact_resolution = registered_artifact_resolver(package_name, slots, package_root=package_root) if registered_artifact_resolver is not None else resolve_current_artifacts(package_root, slots)
            records[-1]['result'] = artifact_resolution
            validated_stage_artifacts = artifact_resolution.get('validated_stage_artifacts', [])
            records.append({'phase': 'quick_take_scope_resolution', 'result': {'previous_slots': previous_scope, 'active_slots': list(slots), 'quick_take_bindings': copy.deepcopy(recorded_operation.get('quick_take_bindings', {}))}})
    explicit_material_work = bool(materials_revision_object_id or recorded_operation.get('required_proxy_object_ids') or recorded_operation.get('required_material_information') or (materials_speech_need not in {'auto', 'reuse_only'}))
    incremental_work = {'available': True, 'schema_version': 1, 'requested_slots': list(slots), 'materials_authoring_required': bool(explicit_material_work or not materials_current), 'status': 'materials_producer_required' if explicit_material_work or not materials_current else 'current_committed_materials_reused'}
    resume_by_slot = _resume_stages_from_saved_results(package_root, slots, incremental_material_work=incremental_work, validated_stage_artifacts=validated_stage_artifacts, validate_execution_documents=not build_projects)
    for unfinished in artifact_resolution.get('unfinished', []):
        if not isinstance(unfinished, dict):
            continue
        slot = str(unfinished.get('slot', '')).upper()
        stage = str(unfinished.get('stage', ''))
        if slot not in resume_by_slot or stage not in PHASES:
            continue
        current = resume_by_slot[slot]
        if current is None or PHASES.index(stage) < PHASES.index(current):
            resume_by_slot[slot] = stage
    refresh_material_projection = False
    if materials_current and (not explicit_material_work) and any((phase in {'source_story', 'direction', 'copy', 'execution'} for phase in resume_by_slot.values())):
        try:
            from scripts.aheng_materials import committed_visual_projection_refresh_required
        except ImportError:
            from aheng_materials import committed_visual_projection_refresh_required
        refresh_material_projection = committed_visual_projection_refresh_required(load_json(package_root / 'REDACTED_17' / 'materials.json'))
        if refresh_material_projection:
            incremental_work.update(materials_authoring_required=True, status='materials_producer_required')
    inspection = {'incremental_work': incremental_work, 'slots': {slot: {'earliest_invalid_stage': phase, 'resume_from': phase, 'last_valid_stage': PHASES[PHASES.index(phase) - 1] if phase and PHASES.index(phase) else PHASES[-1] if phase is None else None} for slot, phase in resume_by_slot.items()}}
    records.append({'phase': 'incremental_work_resolution', 'result': inspection.get('incremental_work', {})})
    if from_stage == AUTO_RESUME:
        incremental_material_work = inspection.get('incremental_work', {})
        materials_authoring_required = bool(materials_revision_object_id or (isinstance(incremental_material_work, dict) and incremental_material_work.get('materials_authoring_required') is True))
        if materials_authoring_required:
            command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_materials.py'), 'author', 'REDACTED_72', str(package_root), 'REDACTED_73', package_name, 'REDACTED_74', str(timeout_seconds), 'REDACTED_75', str(max_parallel_builds)]
            if model:
                command.extend(('REDACTED_76', model))
            if materials_revision_object_id:
                command.extend(('REDACTED_77', materials_revision_object_id))
                command.extend(('REDACTED_78', materials_revision_note))
            resolved_speech_need = 'reuse_only' if refresh_material_projection else materials_speech_need
            if resolved_speech_need == 'auto' and recorded_operation.get('requested_voice_route') == 'tts_only' and recorded_operation.get('creative_facts_quotes'):
                resolved_speech_need = 'visual_only'
            command.extend(('REDACTED_79', resolved_speech_need))
            assert_operation_running(package_root, str(recorded_operation.get('operation_id', '')))
            started = time.perf_counter()
            try:
                from scripts.aheng_runtime import run_bounded_machine
            except ImportError:
                from aheng_runtime import run_bounded_machine
            completed = run_bounded_machine(command, cwd=WORKSPACE_ROOT, timeout=None)
            records.append({'phase': 'materials', 'command': command, 'returncode': completed.returncode, 'elapsed_seconds': round(time.perf_counter() - started, 3), 'stdout': completed.stdout, 'stderr': completed.stderr, 'result': _phase_event(completed.stdout)})
            if completed.returncode:
                raise _stage_failure(package_root, 'materials', 'REDACTED_80' + process_failure_detail(completed.stdout, completed.stderr), slots, phase_runs=records)
            content_artifacts_written = True
            material_phase_result = records[-1].get('result') or {}
            previous_scope = list(slots)
            recorded_operation = _resolve_conditional_quick_take_scope(package_root, package_name, recorded_operation)
            resolved_scope = normalize_slots(recorded_operation.get('scope_slots', []))
            slots = [slot for slot in slots if slot in resolved_scope]
            if not explicit_work_scope:
                slots += [slot for slot in resolved_scope if slot not in initial_operation_scope and slot not in slots]
            requested_slots = list(slots)
            if slots != previous_scope:
                records.append({'phase': 'quick_take_scope_resolution', 'result': {'previous_slots': previous_scope, 'active_slots': list(slots), 'quick_take_bindings': copy.deepcopy(recorded_operation.get('quick_take_bindings', {}))}})
            review_items = material_phase_result.get('transcription_review', []) if _operation_consumes_original_speech(recorded_operation) else []
            if review_items:
                review_items = _blocking_transcription_review_items(review_items, load_json(package_root / 'REDACTED_17' / 'materials.json'))
            if review_items and (not any((recorded_operation.get('editing_routes_by_slot', {}).get(slot) == 'music_led' for slot in slots))):
                return {'ok': True, 'package_name': package_name, 'package_root': str(package_root), 'operation': recorded_operation, 'phase_runs': records, 'completed_stage': 'materials', 'resume_from': 'direction', 'needs_user_decision': True, 'requested_target_completed': False, 'transcription_review': review_items, 'host_work': {'kind': 'transcription_review', 'items': review_items, 'instruction': 'REDACTED_81'}}
            if recorded_operation.get('delivery_target') != 'script':
                cover_work = _deferred_call('aheng_cover', 'generate_covers', package_root, package_name, slots)
                if cover_work.get('pending'):
                    return {'ok': True, 'package_name': package_name, 'package_root': str(package_root), 'operation': recorded_operation, 'slots': list(slots), 'phase_runs': records, 'completed_stage': 'materials', 'resume_from': 'direction', 'needs_user_decision': False, 'requested_target_completed': False, 'host_work': {'cover': cover_work, 'continue_in_parallel': True, 'instruction': 'REDACTED_82'}}
            earliest_by_slot = _resume_stages_from_saved_results(package_root, slots, incremental_material_work={'materials_authoring_required': False, 'status': 'materials_just_committed'}, validated_stage_artifacts=[{'stage': 'materials', 'slot': slots[0] if slots else 'A'}], validate_execution_documents=not build_projects)
        else:
            earliest_by_slot = {slot: result['earliest_invalid_stage'] for slot, result in inspection['slots'].items()}
            unresolved_material_slots = [slot for slot, phase in earliest_by_slot.items() if phase == 'materials']
            if unresolved_material_slots:
                raise _stage_failure(package_root, 'materials', 'REDACTED_83', unresolved_material_slots)
        source_story_required = any((phase == 'source_story' for phase in earliest_by_slot.values()))
        direction_slots = _work_slots_in_scope_order(slots, [slot for slot, phase in earliest_by_slot.items() if phase in {'source_story', 'direction'}])
        copy_slots = _work_slots_in_scope_order(slots, [slot for slot, phase in earliest_by_slot.items() if phase in {'source_story', 'direction', 'copy'}])
        execution_slots = _work_slots_in_scope_order(slots, [slot for slot, phase in earliest_by_slot.items() if phase in {'source_story', 'direction', 'copy', 'execution'}])
    else:
        for slot, result in inspection['slots'].items():
            earliest = result['earliest_invalid_stage']
            source_story_will_be_authored = from_stage == 'direction' and earliest == 'source_story'
            if earliest and PHASES.index(earliest) < PHASES.index(from_stage) and (not source_story_will_be_authored):
                raise RuntimeError(f"{slot}REDACTED_84{from_stage}REDACTED_85{earliest}REDACTED_86{result['last_valid_stage']}")
        source_story_required = from_stage == 'direction' and any((result['earliest_invalid_stage'] == 'source_story' for result in inspection['slots'].values()))
        start_index = AUTHORING_PHASES.index(from_stage)
        direction_slots = list(slots) if start_index <= 0 else []
        copy_slots = list(slots) if start_index <= 1 else []
        execution_slots = list(slots)
    if execution_slots:
        from scripts.aheng_music_led import normal_action_window_conflicts, usable_visuals
        music_execution_slots = [slot for slot in execution_slots if slot not in direction_slots and slot not in copy_slots and (recorded_operation.get('editing_routes_by_slot', {}).get(slot) == 'music_led')]
        if music_execution_slots:
            candidates = usable_visuals(load_json(package_root / 'REDACTED_87'), recorded_operation)
            for slot in music_execution_slots:
                story = assert_current_stage(package_root, 'direction', slot)
                if normal_action_window_conflicts(story['music_authoring_decision'], candidates):
                    direction_slots.append(slot)
                    copy_slots.append(slot)
    music_author_slots = [slot for slot in slots if slot in set(direction_slots + copy_slots) and recorded_operation.get('editing_routes_by_slot', {}).get(slot) == 'music_led']
    voice_direction_slots = [slot for slot in direction_slots if slot not in music_author_slots]
    pending_transcription_work: dict[str, Any] = {}
    if voice_direction_slots and _operation_consumes_original_speech(recorded_operation):
        try:
            from scripts.aheng_speech_events import transcription_review_items
        except ImportError:
            from aheng_speech_events import transcription_review_items
        required_review_event_ids = None
        if source_story_required:
            selected_review_event_ids = {str(row.get('event_id', '')) for row in recorded_operation.get('user_confirmations', {}).values() if isinstance(row, dict) and (row.get('take_status') == 'successful' and str(row.get('event_id', '')).startswith('REDACTED_50') or str(row.get('event_id', '')).startswith('REDACTED_88'))}
            if selected_review_event_ids:
                required_review_event_ids = selected_review_event_ids
        else:
            source_story = load_json(package_root / 'REDACTED_17' / 'source_story.json')
            required_review_event_ids = {str(event_id) for story in source_story.get('stories', []) if isinstance(story, dict) for event_id in story.get('ordered_event_ids', []) if str(event_id)}
        materials_ledger = load_json(package_root / 'REDACTED_17' / 'materials.json')
        review_items = transcription_review_items(package_root, materials_ledger, required_event_ids=required_review_event_ids)
        if source_story_required and required_review_event_ids is None:
            review_items = _blocking_transcription_review_items(review_items, materials_ledger)
        if review_items:
            pending_transcription_work = {'ok': True, 'package_name': package_name, 'package_root': str(package_root), 'operation': recorded_operation, 'phase_runs': records, 'completed_stage': 'materials', 'resume_from': 'direction', 'needs_user_decision': True, 'requested_target_completed': False, 'transcription_review': review_items, 'host_work': {'kind': 'transcription_review', 'items': review_items, 'instruction': 'REDACTED_89'}}
            independent_slots = [slot for slot in slots if recorded_operation.get('editing_routes_by_slot', {}).get(slot) == 'music_led']
            if not independent_slots:
                return pending_transcription_work
            pending_transcription_work['output_scope'] = {'requested_slots': list(slots)}
            slots = independent_slots
            requested_slots = list(slots)
            direction_slots = [slot for slot in direction_slots if slot in slots]
            copy_slots = [slot for slot in copy_slots if slot in slots]
            execution_slots = [slot for slot in execution_slots if slot in slots]

    def finish_result(result: dict[str, Any]) -> dict[str, Any]:
        if pending_transcription_work:
            result.update({key: pending_transcription_work[key] for key in ('needs_user_decision', 'requested_target_completed', 'transcription_review', 'output_scope')})
            result.setdefault('host_work', pending_transcription_work['host_work'])
        return project_workflow_result(result) if compact_result else result

    def run_stage(phase: str, command: list[str], timeout: int, *, stdin_payload: dict[str, Any] | None=None) -> dict[str, Any] | None:
        nonlocal content_artifacts_written
        assert_operation_running(package_root, str(recorded_operation.get('operation_id', '')))
        print(f'REDACTED_90{phase}REDACTED_91', file=sys.stderr, flush=True)
        phase_started = time.perf_counter()
        try:
            from scripts.aheng_runtime import run_bounded_machine
        except ImportError:
            from aheng_runtime import run_bounded_machine
        completed = run_bounded_machine(command, cwd=WORKSPACE_ROOT, timeout=timeout, input=json.dumps(stdin_payload, ensure_ascii=False) if stdin_payload is not None else None)
        phase_result = _phase_event(completed.stdout.strip())
        records.append({'phase': phase, 'command': command, 'returncode': completed.returncode, 'stdout': completed.stdout.strip(), 'stderr': completed.stderr.strip(), 'result': phase_result, 'elapsed_seconds': round(time.perf_counter() - phase_started, 3)})
        if completed.returncode != 0:
            raise _stage_failure(package_root, phase, f'{phase}REDACTED_92{completed.returncode}REDACTED_93{process_failure_detail(completed.stdout, completed.stderr)}', slots, phase_runs=records)
        if phase in {'direction', 'copy', 'execution'} and (not (isinstance(phase_result, dict) and phase_result.get('REDACTED_26'))):
            content_artifacts_written = True
        return phase_result
    if music_author_slots:
        command = [sys.executable, str(WORKSPACE_ROOT / 'REDACTED_94'), 'author', 'REDACTED_72', str(package_root), 'REDACTED_73', package_name, 'REDACTED_74', str(timeout_seconds)]
        for slot in music_author_slots:
            command.extend(('REDACTED_95', slot))
        if model:
            command.extend(('REDACTED_76', model))
        run_stage('direction', command, (3 * timeout_seconds + 300) * len(music_author_slots))
        direction_slots = [slot for slot in direction_slots if slot not in music_author_slots]
        copy_slots = [slot for slot in copy_slots if slot not in music_author_slots]
    if direction_slots:
        command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_direction.py'), 'author', 'REDACTED_72', str(package_root), 'REDACTED_73', package_name, 'REDACTED_74', str(timeout_seconds)]
        direction_output_slots = [] if source_story_required and (not requested_slots) else copy_slots
        for slot in direction_output_slots:
            command.extend(('REDACTED_95', slot))
        if model:
            command.extend(('REDACTED_76', model))
        direction_result = run_stage('direction', command, timeout_seconds + 300)
        produced_slots = direction_result.get('slots', []) if isinstance(direction_result, dict) else []
        if produced_slots:
            produced = set(normalize_slots(produced_slots))
            direction_targets = set(direction_slots)
            preserved_copy_slots = [slot for slot in copy_slots if slot not in direction_targets]
            preserved_execution_slots = [slot for slot in execution_slots if slot not in direction_targets]
            if isinstance(direction_result, dict) and direction_result.get('formal_direction_reused'):
                pending_copy_slots = direction_result.get('copy_commit_slots', [])
                updated_copy_slots = normalize_slots(pending_copy_slots) if isinstance(pending_copy_slots, list) and pending_copy_slots else []
            else:
                updated_copy_slots = [slot for slot in direction_slots if slot in produced]
            pending_copy = [*preserved_copy_slots, *updated_copy_slots]
            pending_execution = [*preserved_execution_slots, *(slot for slot in direction_slots if slot in produced)]
            copy_slots = _work_slots_in_scope_order(slots, pending_copy)
            execution_slots = _work_slots_in_scope_order(slots, pending_execution)
        elif source_story_required:
            copy_slots = list(requested_slots)
            execution_slots = list(requested_slots)
    quick_priority = [slot for slot in recorded_operation.get('quick_take_bindings', {}) if slot in execution_slots]
    if quick_priority:
        slots = [*quick_priority, *[slot for slot in slots if slot not in quick_priority]]
        copy_slots = [*[slot for slot in quick_priority if slot in copy_slots], *[slot for slot in copy_slots if slot not in quick_priority]]
        execution_slots = [*quick_priority, *[slot for slot in execution_slots if slot not in quick_priority]]
    if recorded_operation.get('delivery_target') == 'script':
        if recorded_operation.get('kind') == 'copy' and isinstance(recorded_operation.get('revision_context', {}).get('copy_rework'), dict):
            command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_copy.py'), 'revise', 'REDACTED_72', str(package_root), 'REDACTED_73', package_name, 'REDACTED_74', str(timeout_seconds)]
            for slot in requested_slots:
                command.extend(('REDACTED_95', slot))
            if model:
                command.extend(('REDACTED_76', model))
            run_stage('copy', command, timeout_seconds + 300)
        command = [sys.executable, str(WORKSPACE_ROOT / 'REDACTED_96'), 'commit', 'REDACTED_72', str(package_root), 'REDACTED_73', package_name, 'REDACTED_97', str(package_root / 'REDACTED_35')]
        for slot in requested_slots:
            command.extend(('REDACTED_95', slot))
        run_stage('copy', command, timeout_seconds + 300)
        evidence = _deferred_call('aheng_copy', 'script_delivery_evidence', package_root, requested_slots, recorded_operation)
        return {'ok': True, 'requested_target_completed': True, 'delivery_target': 'script', 'slots': requested_slots, 'phase_runs': records, 'output_paths': [row['path'] for row in evidence.values()], 'script_delivery': evidence, 'current_phase': 'copy', 'resume_from': None, 'completed_stage': 'copy'}
    if copy_slots:
        copy_rework = recorded_operation.get('revision_context', {}).get('copy_rework')
        normal_copy_revision = recorded_operation.get('kind') == 'copy' and isinstance(copy_rework, dict)
        exact_original_edit = recorded_operation.get('revision_context', {}).get('original_deletions')
        scoped_revisions = {} if normal_copy_revision or exact_original_edit else _deferred_call('aheng_copy', 'visual_gap_copy_revisions', package_root, copy_slots, recorded_operation)
        for recovery_slot in scoped_revisions:
            command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_copy.py'), 'revise', 'REDACTED_72', str(package_root), 'REDACTED_73', package_name, 'REDACTED_95', recovery_slot, 'REDACTED_74', str(timeout_seconds)]
            if model:
                command.extend(('REDACTED_76', model))
            run_stage('copy', command, timeout_seconds + 300)
        if normal_copy_revision:
            revision_command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_copy.py'), 'revise', 'REDACTED_72', str(package_root), 'REDACTED_73', package_name, 'REDACTED_74', str(timeout_seconds)]
            for slot in copy_slots:
                revision_command.extend(('REDACTED_95', slot))
            if model:
                revision_command.extend(('REDACTED_76', model))
            run_stage('copy', revision_command, timeout_seconds + 300)
        command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_copy.py'), 'commit', 'REDACTED_72', str(package_root), 'REDACTED_73', package_name, 'REDACTED_97', str(package_root / 'REDACTED_19' / 'copy-draft.json')]
        for slot in copy_slots:
            command.extend(('REDACTED_95', slot))
        run_stage('copy', command, timeout_seconds + 300)
    if stop_after_copy:
        copy_paths = [str((package_root / 'REDACTED_18' / f'{slot}_copy.json').resolve()) for slot in slots]
        missing_copy = [path for path in copy_paths if not Path(path).is_file()]
        if missing_copy:
            raise _stage_failure(package_root, 'copy', 'REDACTED_98', slots, phase_runs=records)
        result = {'ok': True, 'package_name': package_name, 'package_root': str(package_root), 'slots': list(slots), 'from_stage': from_stage, 'completed_stage': 'copy', 'resume_from': 'execution', 'requested_target_completed': False, 'phase_runs': records, 'output_paths': copy_paths}
        return finish_result(result)
    if execution_slots:
        command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_execution.py'), 'author', 'REDACTED_72', str(package_root), 'REDACTED_73', package_name, 'REDACTED_74', str(timeout_seconds), 'REDACTED_99', str(max_parallel_builds)]
        for slot in execution_slots:
            command.extend(('REDACTED_95', slot))
        if model:
            command.extend(('REDACTED_76', model))
        if execution_instruction:
            command.extend(('REDACTED_100', execution_instruction))
        execution_result = run_stage('execution', command, timeout_seconds * (len(execution_slots) + 2) + 300 * len(execution_slots), stdin_payload=None)
        if isinstance(execution_result, dict) and execution_result.get('REDACTED_26'):
            result = {'ok': False, 'package_name': package_name, 'package_root': str(package_root), 'slots': list(slots), 'resume_from': 'execution', 'completed_stage': 'copy', 'requested_target_completed': False, 'needs_user_decision': False, 'REDACTED_26': execution_result['REDACTED_26'], 'phase_runs': records, **({'host_work': execution_result['host_work']} if execution_result.get('host_work') else {}), 'REDACTED_101': {slot: {'resume_from': 'execution', 'last_valid_stage': 'copy', 'ready_for_build': False} for slot in execution_slots}}
            return finish_result(result)
    if build_projects:
        current_record = _registered_package_record(package_root, package_name)
        audio_recovery_slots = [slot for slot in slots if slot not in execution_slots and _original_audio_recovery(package_root, slot) is not None and (_delivery_recovery(package_root, current_record, slot, 'project').get('resume_from') == 'execution')]
        if audio_recovery_slots:
            command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_execution.py'), 'author', 'REDACTED_72', str(package_root), 'REDACTED_73', package_name, 'REDACTED_74', str(timeout_seconds)]
            for slot in audio_recovery_slots:
                command.extend(('REDACTED_95', slot))
            if model:
                command.extend(('REDACTED_76', model))
            recovered_audio = run_stage('execution', command, timeout_seconds + 300)
            if isinstance(recovered_audio, dict) and recovered_audio.get('REDACTED_26'):
                result = {'ok': False, 'package_root': str(package_root), 'package_name': package_name, 'slots': slots, 'resume_from': 'execution', 'completed_stage': 'copy', 'requested_target_completed': False, 'needs_user_decision': False, 'REDACTED_26': recovered_audio['REDACTED_26'], 'phase_runs': records, 'REDACTED_101': {slot: {'resume_from': 'execution', 'last_valid_stage': 'copy', 'ready_for_build': False} for slot in audio_recovery_slots}}
                return finish_result(result)
    registered_artifact_resolution: dict[str, Any] | None = None
    if build_projects:
        if registered_artifact_resolver is None:
            raise StageContractError('REDACTED_102')
        registered_artifact_resolution = registered_artifact_resolver(package_name, slots, package_root=package_root) if content_artifacts_written else artifact_resolution
        blocking_artifact_gaps = _project_build_blocking_artifact_gaps(registered_artifact_resolution, slots)
        if blocking_artifact_gaps:
            raise _stage_failure(package_root, 'project_build', 'REDACTED_103' + json.dumps(blocking_artifact_gaps, ensure_ascii=False), slots)
        reusable_project_slots: list[str] = []
        verified_reusable_projects: dict[str, dict[str, Any]] = {}
        project_build_slots: list[str] = []
        package_record = _registered_package_record(package_root, package_name)
        if isinstance(package_record, dict):
            try:
                from scripts.content_package_gate import project_for_native_finish
            except ImportError:
                from content_package_gate import project_for_native_finish
            for slot in slots:
                try:
                    resolved_project = registered_artifact_resolution.get('_verified_projects', {}).get(slot)
                    registered_project = package_record.get('evidence', {}).get('jianying_projects', {}).get(slot)
                    if isinstance(resolved_project, dict) and resolved_project != registered_project:
                        raise StageContractError(f'{slot}REDACTED_104')
                    verified_reusable_projects[slot] = copy.deepcopy(resolved_project if isinstance(resolved_project, dict) else project_for_native_finish(package_record, slot))
                    reusable_project_slots.append(slot)
                except Exception:
                    registered = package_record.get('evidence', {}).get('jianying_projects', {}).get(slot)
                    changed_plan = any((row.get('stage') == 'project_registration' and row.get('slot') == slot and (row.get('reason_code') == 'registered_project_plan_changed' or row.get('failure') == 'REDACTED_70') for row in registered_artifact_resolution.get('unfinished', []) if isinstance(row, dict)))
                    if registered and (not changed_plan):
                        raise
                    project_build_slots.append(slot)
        else:
            project_build_slots = list(slots)
        if reusable_project_slots:
            records.append({'phase': 'project_build', 'skipped': True, 'reason': 'REDACTED_105', 'slots': reusable_project_slots})
    else:
        project_build_slots = []
    if project_build_slots:
        if isinstance(package_record, dict) and package_record.get('stage') in {'exported', 'technical_qa_passed', 'visual_qa_passed'}:
            reopen_for_modification(package_root, package_name, project_build_slots, 'REDACTED_106', source='REDACTED_107')
        try:
            from scripts.aheng_execution import validate_plans
        except ImportError:
            from aheng_execution import validate_plans
        validate_plans(package_root, package_name, project_build_slots)
        quick_build_slots = [slot for slot in recorded_operation.get('quick_take_bindings', {}) if slot in project_build_slots]
        build_batches = [batch for batch in (quick_build_slots, [slot for slot in project_build_slots if slot not in quick_build_slots]) if batch]
        for build_batch in build_batches:
            command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_execution.py'), 'build', 'REDACTED_108', 'REDACTED_72', str(package_root), 'REDACTED_73', package_name, 'REDACTED_99', str(max_parallel_builds)]
            for slot in build_batch:
                command.extend(('REDACTED_95', slot))
            run_stage('project_build', command, 3900)
    if finish_delivery:
        delivery = finish_registered_delivery(package_root, package_name, slots, max_parallel_builds=max_parallel_builds, _current_artifact_resolution=registered_artifact_resolution if not project_build_slots else None, _current_verified_projects=verified_reusable_projects if not project_build_slots else None)
        records.extend(delivery.get('phase_runs', []))
        if not delivery.get('requested_target_completed'):
            result = {'package_name': package_name, 'package_root': str(package_root), 'slots': slots, 'output_scope': {'requested_slots': list(slots)}, 'from_stage': from_stage, 'completed_stage': 'project_built', 'phase_runs': records, 'checkpoint': {'saved_stages_verified_after_each_write': True, 'full_inspect_deferred_to_explicit_inspect_command': True}, **delivery}
            return finish_result(result)
        records.append({'phase': 'technical_qa', 'result': delivery['technical_qa']})
    result = {'package_name': package_name, 'package_root': str(package_root), 'slots': slots, 'output_scope': {'requested_slots': list(slots)}, 'from_stage': from_stage, 'completed_stage': 'technical_qa_passed' if finish_delivery else 'project_built' if build_projects else 'execution', 'phase_runs': records, 'checkpoint': {'saved_stages_verified_after_each_write': True, 'full_inspect_deferred_to_explicit_inspect_command': True}}
    if finish_delivery:
        result.update(recovery_by_slot=delivery['REDACTED_101'], output_paths=delivery['output_paths'], requested_target_completed=delivery['requested_target_completed'])
    return finish_result(result)

def run_workflow_once(package_root: Path, package_name: str, requested_slots: list[str], from_stage: str, build_projects: bool, max_parallel_builds: int=0, *, finish_delivery: bool=False, model: str | None=None, timeout_seconds: int=1200, instruction: str='', materials_revision_object_id: str | None=None, materials_revision_note: str='', materials_speech_need: str='auto', compact_result: bool=False, stop_after_copy: bool=False) -> dict[str, Any]:
    package_root, package_name = resolve_package(package_root, package_name)
    try:
        with package_operation_lease(package_name, 'workflow'):
            operation = current_operation_for_package(package_root)
            assert_operation_running(package_root, str(operation.get('operation_id', '')))
            saved_failure = _unchanged_workflow_failure(package_root, package_name, operation, requested_slots)
            if saved_failure is not None:
                return project_workflow_result(saved_failure) if compact_result else saved_failure
            result = run_workflow(package_root, package_name, requested_slots, from_stage, build_projects, max_parallel_builds, finish_delivery=finish_delivery, model=model, timeout_seconds=timeout_seconds, instruction=instruction.strip(), materials_revision_object_id=materials_revision_object_id, materials_revision_note=materials_revision_note, materials_speech_need=materials_speech_need, compact_result=compact_result, stop_after_copy=stop_after_copy)
            _remember_execution_failure(package_root, result)
            return result
    except WorkflowStageFailure as failure:
        evidence = _record_workflow_issue(package_root, failure, disposition='stopped_after_single_attempt' if failure.repairable else 'stopped_at_stage_failure')
        recovery = failure.recovery or 'REDACTED_109'
        raise RuntimeError(f'{failure.phase}REDACTED_110{failure.origin_stage}REDACTED_111{evidence}REDACTED_112{recovery}REDACTED_113{failure.details}') from failure

def _continue_bgm_delivery(package_root: Path, package_name: str, slots: list[str], *, max_parallel_builds: int) -> dict[str, Any]:
    try:
        from scripts.aheng_execution import refresh_plan_bgm, build_projects
        from scripts.content_package_gate import _file_state
    except ImportError:
        from aheng_execution import refresh_plan_bgm, build_projects
        from content_package_gate import _file_state

    def reopen(changed):
        return reopen_for_modification(package_root, package_name, changed, str(current_operation_for_package(package_root).get('user_text', '')), source='REDACTED_114')
    updated = refresh_plan_bgm(package_root, package_name, slots, before_commit=reopen)
    active = _registered_package_record(package_root, package_name)
    if active is None:
        raise StageContractError('REDACTED_115')
    build_slots = []
    for slot in slots:
        project = active.get('evidence', {}).get('jianying_projects', {}).get(slot, {})
        plan_path = (package_root / 'REDACTED_22' / f'{slot}REDACTED_21').resolve()
        expected = {'path': str(plan_path), **_file_state(plan_path)}
        if any((project.get('plan', {}).get(k) != v for k, v in expected.items())):
            build_slots.append(slot)
    if build_slots:
        reopen(build_slots)
        build_projects(package_root, package_name, build_slots, already_validated=True, max_parallel_builds=max_parallel_builds)
    result = finish_registered_delivery(package_root, package_name, slots, max_parallel_builds=max_parallel_builds)
    result['bgm_refresh'] = updated
    return result

def _continue_cloud_delivery(package_root: Path, package_name: str, slots: list[str], *, max_parallel_builds: int) -> dict[str, Any]:
    try:
        from scripts.content_package_gate import resolve_current_artifacts, project_for_native_finish
        from scripts.aheng_execution import recompile_cloud_delivery_controls, build_projects, validate_plans
    except ImportError:
        from content_package_gate import resolve_current_artifacts, project_for_native_finish
        from aheng_execution import recompile_cloud_delivery_controls, build_projects, validate_plans
    with package_operation_lease(package_name, 'REDACTED_116'):
        resolution = resolve_current_artifacts(package_name, slots, package_root=package_root)
        gaps = resolution.get('unfinished', [])
        if any((row.get('stage') != 'execution' for row in gaps)):
            raise StageContractError('REDACTED_117' + json.dumps(gaps, ensure_ascii=False))
        repair_slots = normalize_slots([row['slot'] for row in gaps]) if gaps else []
        active = _registered_package_record(package_root, package_name)
        if active is None:
            raise StageContractError('REDACTED_118')
        if repair_slots:
            if active.get('stage') not in {'editing', 'exported', 'technical_qa_passed', 'visual_qa_passed'}:
                raise StageContractError('REDACTED_119')
            try:
                recompile_cloud_delivery_controls(package_root, package_name, repair_slots)
            except Exception as exc:
                raise StageContractError('REDACTED_120' + str(exc) + 'REDACTED_121' + json.dumps(gaps, ensure_ascii=False)) from exc
            resolution = None
        projects = {}
        build_slots = []
        for slot in slots:
            try:
                projects[slot] = project_for_native_finish(active, slot)
            except Exception:
                registered_project = active.get('evidence', {}).get('jianying_projects', {}).get(slot)
                if slot not in repair_slots and isinstance(registered_project, dict):
                    raise
                build_slots.append(slot)
        if build_slots:
            reopen_for_modification(package_root, package_name, build_slots, 'REDACTED_122', source='REDACTED_123')
            unvalidated_slots = [slot for slot in build_slots if slot not in repair_slots]
            if unvalidated_slots:
                validate_plans(package_root, package_name, unvalidated_slots)
            build_projects(package_root, package_name, build_slots, already_validated=True, max_parallel_builds=max_parallel_builds)
            resolution = None
        return finish_registered_delivery(package_root, package_name, slots, max_parallel_builds=max_parallel_builds, _current_artifact_resolution=resolution, _current_verified_projects=projects if not build_slots else None)

def finish_registered_delivery(package_root: Path, package_name: str, slots: list[str], *, max_parallel_builds: int=0, _current_artifact_resolution: dict[str, Any] | None=None, _current_verified_projects: dict[str, dict[str, Any]] | None=None) -> dict[str, Any]:
    package_root, package_name = resolve_package(package_root, package_name)
    with package_operation_lease(package_name, 'REDACTED_116'):
        try:
            return _finish_registered_delivery(package_root, package_name, slots, max_parallel_builds=max_parallel_builds, current_artifact_resolution=_current_artifact_resolution, current_verified_projects=_current_verified_projects)
        except WorkflowStageFailure as failure:
            evidence = _record_workflow_issue(package_root, failure, disposition='stopped_at_delivery_failure')
            raise RuntimeError(f'{failure.phase}REDACTED_124{evidence}REDACTED_125{failure.details[-1600:]}') from failure

def _delivery_failure_result(package_root: Path, package_name: str, slots: list[str], error: Exception) -> dict[str, Any]:
    result: dict[str, Any] = {'package_root': str(package_root), 'package_name': package_name, 'slots': slots}
    try:
        result.update(inspect_package(package_root, package_name, slots))
    except Exception as inspection_error:
        result['errors'] = [f'REDACTED_126{inspection_error}']
    result.update(ok=False, requested_target='export', export_status='blocked_external', requested_target_completed=False, render_error=str(error))
    return result

def _finish_registered_delivery(package_root: Path, package_name: str, slots: list[str], *, max_parallel_builds: int=0, current_artifact_resolution: dict[str, Any] | None=None, current_verified_projects: dict[str, dict[str, Any]] | None=None) -> dict[str, Any]:
    del max_parallel_builds
    package_root, package_name = resolve_package(package_root, package_name)
    assert_operation_running(package_root)
    slots = normalize_slots(slots)
    operation = current_operation_for_package(package_root)
    quick_priority = [slot for slot in operation.get('quick_take_bindings', {}) if slot in slots]
    if quick_priority:
        slots = [*quick_priority, *[slot for slot in slots if slot not in quick_priority]]
    preserved = _preserved_delivery(package_root, package_name, current_operation_for_package(package_root), slots, _registered_package_record(package_root, package_name))
    if preserved is not None:
        return preserved
    try:
        from scripts.content_package_gate import RenderLaneUnavailable, _verified_native_finish, NativeFinishRequired, project_for_native_finish, assert_native_finish_output_targets_clear, superseded_delivery_output_recovery, retire_rejected_local_exports, ensure_export_technical_qa, guard_package, promote_render_owner, reconcile_committed_same_session_exports, resolve_current_artifacts, verified_export_cover
    except ImportError:
        from content_package_gate import RenderLaneUnavailable, _verified_native_finish, NativeFinishRequired, project_for_native_finish, assert_native_finish_output_targets_clear, superseded_delivery_output_recovery, retire_rejected_local_exports, ensure_export_technical_qa, guard_package, promote_render_owner, reconcile_committed_same_session_exports, resolve_current_artifacts, verified_export_cover
    if current_artifact_resolution is None:
        resolution = resolve_current_artifacts(package_name, slots, package_root=package_root)
    else:
        resolution = current_artifact_resolution
        if Path(str(resolution.get('package_root', ''))).expanduser().resolve() != package_root or normalize_slots(resolution.get('slots', [])) != normalize_slots(slots):
            raise StageContractError('REDACTED_127')
    if current_verified_projects is None:
        current_verified_projects = resolution.get('_verified_projects', {})
    elif current_artifact_resolution is None:
        raise StageContractError('REDACTED_128')
    if resolution.get('unfinished'):
        raise RuntimeError('REDACTED_129' + json.dumps(resolution['unfinished'], ensure_ascii=False))
    active = _registered_package_record(package_root, package_name)
    if active is None:
        raise StageContractError('REDACTED_118')
    try:
        from scripts.content_package_gate import assert_registered_export_files_current
    except ImportError:
        from content_package_gate import assert_registered_export_files_current
    assert_registered_export_files_current(active, slots)
    projects: dict[str, Any] = {}
    execution_files: dict[str, tuple[int, int]] = {}
    validated_execution_slots = {str(row.get('slot', '')).strip().upper() for row in resolution.get('validated_stage_artifacts', []) if isinstance(row, dict) and row.get('stage') == 'execution'}
    for slot in slots:
        if slot not in validated_execution_slots:
            raise StageContractError(f'{slot}REDACTED_130')
        reused_project = current_verified_projects.get(slot) if isinstance(current_verified_projects, dict) else None
        current_registration = active.get('evidence', {}).get('jianying_projects', {}).get(slot)
        if isinstance(reused_project, dict) and reused_project != current_registration:
            raise StageContractError(f'{slot}REDACTED_131')
        projects[slot] = copy.deepcopy(reused_project) if isinstance(reused_project, dict) else project_for_native_finish(active, slot)
        plan_stat = stage_path(package_root, 'execution', slot).stat()
        execution_files[slot] = (plan_stat.st_size, plan_stat.st_mtime_ns)

    def completed_delivery(qa: dict[str, Any]) -> dict[str, Any]:
        current = _registered_package_record(package_root, package_name)
        recovery: dict[str, Any] = {}
        for slot in slots:
            stat = stage_path(package_root, 'execution', slot).stat()
            if execution_files[slot] != (stat.st_size, stat.st_mtime_ns):
                raise StageContractError(f'{slot}REDACTED_132')
            recovery[slot] = _delivery_recovery(package_root, current, slot, 'export', execution_is_current=True)
        if any((row.get('resume_from') is not None or row.get('last_valid_stage') not in {'technical_qa_passed', 'visual_qa_passed'} for row in recovery.values())):
            raise StageContractError('REDACTED_133' + json.dumps(recovery, ensure_ascii=False))
        content_reviewed = all((row.get('last_valid_stage') == 'visual_qa_passed' for row in recovery.values()))
        return {**qa, 'ok': True, 'requested_target': 'export', 'completed_stage': 'visual_qa_passed' if content_reviewed else 'technical_qa_passed', 'project_status': 'built', 'export_status': 'exported', 'requested_target_completed': True, 'content_review_required': not content_reviewed, 'mechanically_ready': True, 'slots': slots, 'projects': projects, 'phase_runs': records, 'REDACTED_101': recovery, 'output_paths': [row['export_path'] for row in recovery.values()]}
    exports = active.get('evidence', {}).get('exports', {})
    registered_export_slots = {str(item.get('jianying_project', {}).get('slot', '')).strip().upper() for item in exports.values() if isinstance(item, dict) and isinstance(item.get('jianying_project'), dict) and str(item.get('jianying_project', {}).get('slot', '')).strip()} if isinstance(exports, dict) else set()
    exported_slots = {slot for slot in registered_export_slots if _current_registered_export(active, slot) is not None}
    delivery_slots = [slot for slot in slots if slot not in exported_slots]
    records: list[dict[str, Any]] = []
    if not delivery_slots:
        qa = ensure_export_technical_qa(package_name, slots)
        return completed_delivery(qa)
    for slot in delivery_slots:
        verified_export_cover(active, slot, projects[slot])
    native_finish_slots: list[str] = []
    for slot in delivery_slots:
        try:
            _verified_native_finish(active, slot, verified_project=projects[slot])
        except NativeFinishRequired:
            native_finish_slots.append(slot)
    output_recovery = superseded_delivery_output_recovery(active, native_finish_slots)
    if output_recovery is not None:
        if not output_recovery['automatic']:
            raise StageContractError(output_recovery['reason'])
        retire_rejected_local_exports(package_name, output_recovery['slots'], expected_operation_id=output_recovery['operation_id'])
        active = _registered_package_record(package_root, package_name)
    assert_native_finish_output_targets_clear(active, native_finish_slots)
    try:
        promote_render_owner(package_name)
    except RenderLaneUnavailable as wait:
        return {'ok': False, 'package_name': package_name, 'package_root': str(package_root), 'requested_target': 'export', 'completed_stage': 'project_built', 'project_status': 'built', 'export_status': 'waiting_for_render_lane', 'requested_target_completed': False, 'needs_user_decision': False, 'slots': slots, 'projects': projects, 'phase_runs': records, 'render_lane': {'status': 'waiting', 'requested_package': package_name, 'owner': wait.owner, 'owner_pending_slots': wait.owner_pending_slots, 'owner_scope_slots': wait.owner_scope_slots, 'reason': 'another_registered_package_owns_the_single_jianying_lane', 'physical_reason': wait.physical_reason}}
    active = guard_package(package_name, 'render')

    def run_external(phase: str, command: list[str], timeout: int, *, stdin_text: str | None=None) -> None:
        assert_operation_running(package_root)
        started = time.perf_counter()
        timeout_error = None
        try:
            completed = run_jianying_producer(command, cwd=WORKSPACE_ROOT, input=stdin_text, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            timeout_error = exc

            def decoded(value: str | bytes | None) -> str:
                return value.decode('utf-8', errors='replace') if isinstance(value, bytes) else value or ''
            completed = subprocess.CompletedProcess(command, -1, decoded(exc.stdout), decoded(exc.stderr))
        records.append({'phase': phase, 'returncode': completed.returncode, 'elapsed_seconds': round(time.perf_counter() - started, 3), 'stdout': completed.stdout, 'stderr': completed.stderr, 'timed_out': timeout_error is not None, 'producer_pid': getattr(timeout_error, 'producer_pid', None), 'owner_exit_unconfirmed': getattr(timeout_error, 'owner_exit_unconfirmed', False)})
        if completed.returncode:
            details = f'{phase}REDACTED_134{completed.returncode}REDACTED_93{process_failure_detail(completed.stdout, completed.stderr)}'
            if timeout_error is not None:
                details += f"\n{phase}REDACTED_135{timeout}REDACTED_136{getattr(timeout_error, 'producer_pid', None)}REDACTED_137"
            failure = _stage_failure(package_root, phase, details, slots)
            failure.phase_runs = list(records)
            raise failure from timeout_error
    if native_finish_slots:
        native_command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'jianying_native_finish.py'), 'REDACTED_138', package_name, 'REDACTED_139', str(package_root / 'QA' / 'REDACTED_140'), 'REDACTED_141', 'REDACTED_142', 'REDACTED_143']
        for slot in native_finish_slots:
            native_command.extend(('REDACTED_95', slot))
        run_external('native_finish', native_command, int(JIANYING_SLOT_SECONDS * len(native_finish_slots) + JIANYING_EXIT_SECONDS), stdin_text=json.dumps({slot: projects[slot] for slot in native_finish_slots}, ensure_ascii=False, separators=(',', ':')))
    active = _registered_package_record(package_root, package_name)
    delivery_slots = [slot for slot in delivery_slots if _current_registered_export(active, slot, execution_is_current=True) is None]
    if not delivery_slots:
        return completed_delivery(ensure_export_technical_qa(package_name, slots))
    reconcile_committed_same_session_exports(package_name, delivery_slots)
    render_command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_render_batch.py'), 'run', 'REDACTED_138', package_name, 'REDACTED_141']
    for slot in delivery_slots:
        render_command.extend(('REDACTED_144', str(package_root / 'REDACTED_22' / f'{slot}REDACTED_21')))
    run_external('render_and_technical_qa', render_command, int(JIANYING_SLOT_SECONDS * len(delivery_slots) + 3600 + JIANYING_EXIT_SECONDS))
    qa = ensure_export_technical_qa(package_name, slots)
    return completed_delivery(qa)

def _prepare_reserved_cloud_copy(package_root: Path, operation: dict[str, Any], *, timeout_seconds: int) -> Path:
    try:
        from scripts.aheng_copy import commit_locked_script, locked_copy_execution_context, _file_state
        from scripts.aheng_stage_contracts import StageContractError as CloudStageContractError, locked_script_source
    except ImportError:
        from aheng_copy import commit_locked_script, locked_copy_execution_context, _file_state
        from aheng_stage_contracts import StageContractError as CloudStageContractError, locked_script_source
    source = locked_cloud_script_source(operation)
    rework = operation.get('audio_cleanup_rework', {})
    if rework.get('state') == 'pending':
        try:
            from scripts.aheng_copy import commit_locked_audio_cleanup
            from scripts.content_package_gate import finish_cloud_audio_cleanup
        except ImportError:
            from aheng_copy import commit_locked_audio_cleanup
            from content_package_gate import finish_cloud_audio_cleanup
        import asyncio
        assert_operation_running(package_root, str(operation['operation_id']))
        result = asyncio.run(asyncio.wait_for(commit_locked_audio_cleanup(package_root, operation), timeout=timeout_seconds))
        finish_cloud_audio_cleanup(package_root, binding=rework['binding'], locked_copy_identity=result['locked_copy_identity'], tts_identity=result['tts_identity'])
        return Path(result['locked_copy_identity']['path'])
    if source is None:
        path = str(operation.get('locked_copy_identity', {}).get('path', '')).strip()
        if not path:
            raise StageContractError('REDACTED_145')
        return Path(path).expanduser().resolve()
    operation_id = str(operation.get('operation_id', ''))
    slot = str(operation.get('target_slot', ''))
    assert_operation_running(package_root, operation_id)
    output = (package_root / 'REDACTED_18' / f'{slot}_copy.json').resolve()
    registered = operation.get('locked_copy_identity')
    if registered and (not output.is_file() or _file_state(output) != registered):
        raise StageContractError('REDACTED_146')
    if output.is_file():
        document = None
        try:
            document = assert_current_stage(package_root, 'copy', slot)
        except CloudStageContractError:
            saved_document = load_json(output)
            if not (bool(operation.get('replace_existing_plan', False)) and locked_script_source(saved_document) == source.expanduser().resolve()):
                raise
            import asyncio
            output = asyncio.run(asyncio.wait_for(commit_locked_script(package_root, slot, source, expected_source_identity=operation['locked_script_identity'], existing_tts_identities=[dict(value) for value in operation.get('existing_tts_identity', []) if isinstance(value, dict)], replace_existing=True, operation_id=operation_id), timeout=timeout_seconds))
        if document is not None and locked_script_source(document) == source:
            locked_copy_execution_context(document)
            expected_tts = [dict(value) for value in operation.get('existing_tts_identity', []) if isinstance(value, dict)]
            if expected_tts:
                current_tts = [_file_state((package_root / str(beat.get('audio_path', ''))).resolve()) for beat in document.get('beats', []) if isinstance(beat, dict) and beat.get('voice_mode') == 'tts']
                if current_tts != expected_tts:
                    if not bool(operation.get('replace_existing_plan', False)):
                        raise StageContractError('REDACTED_147')
                    import asyncio
                    output = asyncio.run(asyncio.wait_for(commit_locked_script(package_root, slot, source, expected_source_identity=operation['locked_script_identity'], existing_tts_identities=expected_tts, replace_existing=True, operation_id=operation_id), timeout=timeout_seconds))
        elif document is not None and bool(operation.get('replace_existing_plan', False)):
            import asyncio
            output = asyncio.run(asyncio.wait_for(commit_locked_script(package_root, slot, source, expected_source_identity=operation['locked_script_identity'], existing_tts_identities=[dict(value) for value in operation.get('existing_tts_identity', []) if isinstance(value, dict)], replace_existing=True, operation_id=operation_id), timeout=timeout_seconds))
        elif document is not None:
            raise StageContractError('REDACTED_148')
    else:
        import asyncio
        output = asyncio.run(asyncio.wait_for(commit_locked_script(package_root, slot, source, expected_source_identity=operation['locked_script_identity'], existing_tts_identities=[dict(value) for value in operation.get('existing_tts_identity', []) if isinstance(value, dict)], operation_id=operation_id), timeout=timeout_seconds))
    locked_cloud_script_source(operation)
    identity = _file_state(output)
    if operation.get('locked_copy_identity') != identity:
        update_cloud_cut_operation_status(package_root, operation_id, 'prepared', locked_copy_identity=identity)
    assert_operation_running(package_root, operation_id)
    return output

def _continue_cloud_material_reobservation(package_root: Path, package_name: str, operation: dict[str, Any], *, model: str | None, timeout_seconds: int, max_parallel_builds: int, registered_only: bool=False) -> dict[str, Any] | None:
    path = stage_path(package_root, 'materials', 'A')
    document = load_json(path) if path.is_file() else {}
    rejection = document.get('workflow_rejection', {})
    if rejection and (not (rejection.get('visual_source_files') or rejection.get('take_source_files'))):
        return None
    try:
        from scripts.aheng_materials import author_materials, pending_visual_input_recovery, privacy_recovery_scope
    except ImportError:
        from aheng_materials import author_materials, pending_visual_input_recovery, privacy_recovery_scope
    privacy_scope = privacy_recovery_scope(package_root, document, operation=operation)
    if registered_only and (not (rejection.get('visual_source_files') or rejection.get('take_source_files') or privacy_scope)):
        return None
    input_recovery = privacy_scope.get('source_files', []) or ([] if rejection.get('visual_source_files') or rejection.get('take_source_files') else pending_visual_input_recovery(package_root, document))
    if not (rejection.get('visual_source_files') or rejection.get('take_source_files') or input_recovery):
        return None
    if rejection.get('operation_id') not in (None, '', operation['operation_id']):
        raise StageContractError('REDACTED_149')
    assert_operation_running(package_root, operation['operation_id'])
    started = time.perf_counter()
    try:
        prepared = author_materials(package_root, package_name, model=model, timeout_seconds=timeout_seconds, semantic_keywords=[], max_parallel_semantic_batches=max_parallel_builds, speech_need='reuse_only')
        return {'ok': True, 'phase': 'materials', 'elapsed_seconds': time.perf_counter() - started, 'execution_counts': copy.deepcopy(prepared.get('execution_counts', {}))}
    except GateError:
        raise
    except Exception as exc:
        return {'ok': False, 'code': 'cloud_cut_materials_gap', 'resume_from': 'materials', 'completed_stage': 'not_started', 'requested_target_completed': False, 'error': str(exc), 'phase_runs': [{'phase': 'materials', 'ok': False, 'elapsed_seconds': time.perf_counter() - started}], 'operation': operation, 'package_root': str(package_root), 'package_name': package_name, 'slots': list(operation['scope_slots']), 'project_status': 'not_started', 'export_status': 'not_started'}

def continue_registered_operation(package_root: Path, package_name: str, operation: dict[str, Any], *, model: str | None=None, timeout_seconds: int=1200, max_parallel_builds: int=0, requested_delivery_target: str | None=None, cloud_emphasis: list[str] | None=None, requested_slots: list[str] | None=None, plan_only: bool=False) -> dict[str, Any]:
    missing = _missing_registered_package(package_root, package_name)
    if missing is not None:
        if missing['operation'].get('operation_id') != operation.get('operation_id'):
            raise StageContractError('REDACTED_150')
        return missing
    package_root, package_name = resolve_package(package_root, package_name)
    with package_operation_lease(package_name, 'continue'):
        return _continue_registered_operation(package_root, package_name, operation, model=model, timeout_seconds=timeout_seconds, max_parallel_builds=max_parallel_builds, requested_delivery_target=requested_delivery_target, cloud_emphasis=cloud_emphasis, requested_slots=requested_slots, plan_only=plan_only)

def _continue_registered_operation(package_root: Path, package_name: str, operation: dict[str, Any], *, model: str | None=None, timeout_seconds: int=1200, max_parallel_builds: int=0, requested_delivery_target: str | None=None, cloud_emphasis: list[str] | None=None, requested_slots: list[str] | None=None, plan_only: bool=False) -> dict[str, Any]:
    package_root, package_name = resolve_package(package_root, package_name)
    saved = current_operation_for_package(package_root)
    if str(saved.get('operation_id', '')) != str(operation.get('operation_id', '')) or str(saved.get('kind', 'full_production')) != str(operation.get('kind', 'full_production')):
        raise StageContractError('REDACTED_151')
    operation_scope = normalize_slots(saved.get('scope_slots', []))
    selected_slots = normalize_slots(requested_slots) if requested_slots else operation_scope
    if plan_only and (saved.get('kind', 'full_production') not in {'full_production', 'copy', 'story', 'materials', 'visual', 'subtitle'} or is_cloud_operation(saved) or saved.get('audio_cleanup_rework')):
        raise StageContractError('REDACTED_152')
    if set(selected_slots) - set(operation_scope):
        raise StageContractError(f'REDACTED_48{selected_slots}REDACTED_49{operation_scope}')
    assert_operation_running(package_root, str(saved.get('operation_id', '')), allow_paused=True)
    pending_audio_rework = saved.get('audio_cleanup_rework', {}).get('state') == 'pending'
    registered_audio_rework = saved.get('audio_cleanup_rework', {}).get('state') in {'pending', 'completed'}
    preserved = _preserved_delivery(package_root, package_name, saved, selected_slots, _registered_package_record(package_root, package_name))
    bgm_refresh = saved.get('kind') == 'finish_delivery' and saved.get('refresh_bgm') is True
    if preserved is not None and (not pending_audio_rework) and (not bgm_refresh) and (requested_delivery_target in (None, 'export')):
        return preserved
    if requested_delivery_target in (None, saved.get('delivery_target')):
        saved_failure = _unchanged_workflow_failure(package_root, package_name, saved, selected_slots)
        if saved_failure is not None:
            return saved_failure
    resume_current_operation(package_root, delivery_target=requested_delivery_target)
    operation = current_operation_for_package(package_root)
    execution_config = operation.get('execution_config', {})
    if not isinstance(execution_config, dict):
        execution_config = {}
    model = execution_config.get('model') or model
    timeout_seconds = int(execution_config.get('timeout_seconds', timeout_seconds))
    max_parallel_builds = int(execution_config.get('max_parallel_builds', max_parallel_builds))
    kind = str(operation.get('kind') or 'full_production')
    pending_audio_rework = operation.get('audio_cleanup_rework', {}).get('state') == 'pending'
    registered_audio_rework = operation.get('audio_cleanup_rework', {}).get('state') in {'pending', 'completed'}
    slots = list(selected_slots)
    delivery_target = str(operation.get('delivery_target', 'project'))
    build_projects = not plan_only and delivery_target in {'project', 'export'}
    finish_delivery = not plan_only and delivery_target == 'export'
    material_recovery = None
    framing_only = kind == 'visual' and operation.get('revision_context', {}).get('framing_only') is True
    color_only = kind == 'visual' and operation.get('revision_context', {}).get('color_only') is True
    if kind in {'full_production', 'copy', 'story', 'materials', 'visual', 'cloud_cut_tts'}:
        material_recovery = _continue_cloud_material_reobservation(package_root, package_name, operation, model=model, timeout_seconds=timeout_seconds, max_parallel_builds=max_parallel_builds, registered_only=framing_only or color_only or bool(operation.get('revision_context', {}).get('reference_sheet')))
        if material_recovery is not None and (not material_recovery['ok']):
            return material_recovery
    active = _registered_package_record(package_root, package_name)
    if (kind == 'cloud_cut_tts' or pending_audio_rework) and operation.get('replace_existing_plan') is True and (operation.get('status') == 'prepared') and (active is not None):
        registered_slots = _registered_export_slots(active.get('evidence', {}).get('exports', {}))
        replacement_slots = [slot for slot in slots if slot in registered_slots]
        if replacement_slots:
            reopen_for_modification(package_root, package_name, replacement_slots, str(operation.get('user_text') or 'REDACTED_153'), source='REDACTED_154')
            active = _registered_package_record(package_root, package_name)
    if not pending_audio_rework and kind != 'finish_delivery' and (delivery_target == 'export') and (active is not None) and all((current_registered_export(active, slot) is not None for slot in slots)):
        result = finish_registered_delivery(package_root, package_name, slots)
        result.update(entry='continue_existing_export', operation=operation)
        if material_recovery:
            result.setdefault('phase_runs', []).insert(0, material_recovery)
            observed_calls = material_recovery['execution_counts'].get('material_model_calls')
            result['model_call_count'] = None if observed_calls is None or result.get('model_call_count') is None else int(result['model_call_count']) + int(observed_calls)
        return result
    if kind == 'finish_delivery':
        try:
            if operation.get('refresh_bgm') is True:
                result = _continue_bgm_delivery(package_root, package_name, slots, max_parallel_builds=max_parallel_builds)
            elif is_cloud_operation(operation):
                result = _continue_cloud_delivery(package_root, package_name, slots, max_parallel_builds=max_parallel_builds)
            else:
                result = run_workflow_once(package_root, package_name, slots, AUTO_RESUME, build_projects=True, max_parallel_builds=max_parallel_builds, finish_delivery=True, model=model, timeout_seconds=timeout_seconds)
        except Exception as exc:
            result = _delivery_failure_result(package_root, package_name, slots, exc)
        result['entry'] = 'continue_finish_delivery'
    elif operation.get('revision_context', {}).get('reference_sheet'):
        from scripts.aheng_reference_cut import recompile_reference
        compiled = recompile_reference(package_root, package_name, slots, operation)
        result = _finish_mechanical_operation(package_root, package_name, slots, build_projects=build_projects, finish_delivery=finish_delivery, max_parallel_builds=max_parallel_builds)
        result.update(entry='continue_reference_cut', reference_revision=compiled)
    elif color_only:
        from scripts.aheng_color_revision import recompile_color
        compiled = recompile_color(package_root, package_name, slots, model=model, timeout_seconds=timeout_seconds)
        result = _finish_mechanical_operation(package_root, package_name, slots, build_projects=build_projects, finish_delivery=finish_delivery, max_parallel_builds=max_parallel_builds)
        result.update(entry='continue_color_only', color_revision=compiled)
    elif framing_only:
        try:
            from scripts.aheng_framing_revision import recompile_framing
        except ImportError:
            from aheng_framing_revision import recompile_framing
        compiled = recompile_framing(package_root, package_name, slots)
        result = _finish_mechanical_operation(package_root, package_name, slots, build_projects=build_projects, finish_delivery=finish_delivery, max_parallel_builds=max_parallel_builds)
        result.update(entry='continue_framing_only', framing_revision=compiled)
    elif registered_audio_rework or kind == 'cloud_cut_tts' or (is_reference_footage_quick_cut(operation) and kind in {'full_production', 'story', 'copy', 'materials', 'visual'}) or (kind == 'visual' and is_cloud_operation(operation)):
        try:
            from scripts.aheng_execution import cloud_cut_tts_forward_path
        except ImportError:
            from aheng_execution import cloud_cut_tts_forward_path
        preparation = None
        if is_reference_footage_quick_cut(operation) and kind in {'full_production', 'story', 'copy', 'materials'}:
            preparation = run_workflow_once(package_root, package_name, slots, AUTO_RESUME, build_projects=False, max_parallel_builds=max_parallel_builds, finish_delivery=False, model=model, timeout_seconds=timeout_seconds, instruction='', stop_after_copy=True)
            if preparation.get('completed_stage') != 'copy':
                preparation['entry'] = 'continue_reference_footage_quick_cut_preparation'
                return preparation
            operation = bind_reference_footage_quick_cut_copy(package_root, operation_id=str(operation.get('operation_id', '')), slot=slots[0])
        target_slot = str(operation.get('target_slot') or slots[0]).strip().upper()
        locked_copy = _prepare_reserved_cloud_copy(package_root, operation, timeout_seconds=timeout_seconds)
        operation = current_operation_for_package(package_root)
        try:
            from scripts.visual_selection_policy import visual_contract_for_operation
        except ImportError:
            from visual_selection_policy import visual_contract_for_operation
        revision_constraints = operation.get('revision_context', {}).get('visual_constraints')
        active_visual_constraints = list(revision_constraints) if isinstance(revision_constraints, list) else list(operation.get('visual_constraints', []))
        proxy_only_visual_revision = kind == 'visual' and bool(active_visual_constraints) and all((str(value).startswith(('REDACTED_155', 'REDACTED_156', 'REDACTED_157', 'REDACTED_158', 'REDACTED_159', 'REDACTED_160', 'REDACTED_161', 'REDACTED_162')) for value in active_visual_constraints))
        active_visual_method = 'reuse_existing_visual_program' if proxy_only_visual_revision else str(operation.get('visual_method') or 'deterministic_quick_match')
        result = cloud_cut_tts_forward_path(package_root, package_name, target_slot, locked_copy, operation_id=str(operation.get('operation_id', '')), emphasis=cloud_emphasis or execution_config.get('cloud_emphasis'), delivery_target=delivery_target, cover_source_slot=operation.get('cover_source_slot'), predecessor_slots=list(operation.get('excluded_predecessor_slots', [])) or None, visual_constraints=active_visual_constraints, visual_contract=visual_contract_for_operation(operation), existing_tts_paths=[Path(str(value.get('path', ''))) for value in operation.get('existing_tts_identity', []) if isinstance(value, dict) and str(value.get('path', '')).strip()], max_parallel_builds=max_parallel_builds, visual_layout=str(operation.get('visual_layout') or 'single_track'), visual_method=active_visual_method, requested_voice_route=str(operation.get('requested_voice_route') or '') or None, replace_existing_plan=bool(operation.get('replace_existing_plan', False)), model=model, timeout_seconds=timeout_seconds)
        _remember_execution_failure(package_root, result)
        if delivery_target == 'export' and result.get('project_status') == 'built' and (not result.get('requested_target_completed')):
            try:
                result.update(finish_registered_delivery(package_root, package_name, [target_slot], max_parallel_builds=max_parallel_builds))
            except Exception as exc:
                result.update(_delivery_failure_result(package_root, package_name, [target_slot], exc))
        result['entry'] = 'continue_cloud_cut'
        if is_reference_footage_quick_cut(operation):
            result.update(production_profile=REFERENCE_FOOTAGE_QUICK_CUT_PROFILE, ordinary_editing_goal_calls=0, ordinary_editing_recipe_calls=0)
            if preparation:
                result['phase_runs'] = [*preparation.get('phase_runs', []), *result.get('phase_runs', [])]
    elif kind == 'subtitle':
        result = _continue_subtitle_operation(package_root, package_name, {**operation, 'instruction': str(operation.get('user_text', ''))}, model=model, timeout_seconds=timeout_seconds, max_parallel_builds=max_parallel_builds, build_projects=build_projects, finish_delivery=finish_delivery)
        result['entry'] = 'continue_subtitle'
    elif kind == 'story_preview':
        requirement = current_requirement_for_package(package_root)
        draft_path = package_root / 'REDACTED_19' / 'copy-draft.json'
        task_id = str(requirement.get('direction_task_id', '')).strip()
        result_path = package_root / 'REDACTED_19' / f'REDACTED_28{task_id}REDACTED_21'
        available: list[str] = []
        if result_path.is_file() and draft_path.is_file():
            draft = load_json(draft_path)
            draft_requirement = str(draft.get('creative_input', {}).get('current_requirement', {}).get('text', '')).strip()
            if draft_requirement == str(requirement.get('text', '')).strip():
                available.append(str(draft_path))
        result = {'ok': bool(available), 'entry': 'continue_story_preview', 'completed_stage': 'text_result_available' if available else 'awaiting_text_result', 'requested_target_completed': bool(available), 'production_requirement': requirement, 'text_outputs': available, 'direction_model_calls': 0, 'media_calls': 0}
    elif kind in {'full_production', 'copy', 'story', 'materials', 'visual'}:
        revision_context = operation.get('revision_context', {})
        if not isinstance(revision_context, dict):
            revision_context = {}
        result = run_workflow_once(package_root, package_name, slots, AUTO_RESUME, build_projects=build_projects, max_parallel_builds=max_parallel_builds, finish_delivery=finish_delivery, model=model, timeout_seconds=timeout_seconds, instruction=str(operation.get('user_text', '')) if kind == 'visual' else '', materials_speech_need=str(revision_context.get('materials_speech_need', 'auto')) if kind == 'materials' else 'auto')
        result['entry'] = 'continue_' + kind
    else:
        raise StageContractError(f'REDACTED_163{kind}')
    result['operation'] = current_operation_for_package(package_root)
    if plan_only:
        result['execution_limit'] = 'plan_only'
        if delivery_target != 'script':
            result['requested_target_completed'] = False
    if material_recovery:
        result.setdefault('phase_runs', []).insert(0, material_recovery)
        observed_calls = material_recovery['execution_counts'].get('material_model_calls')
        result['model_call_count'] = None if observed_calls is None or result.get('model_call_count') is None else int(result['model_call_count']) + int(observed_calls)
    result.setdefault('package_root', str(package_root))
    result.setdefault('package_name', package_name)
    return result

def _subtitle_rework_baseline_path(package_root: Path, slot: str) -> Path:
    return package_root / 'REDACTED_19' / 'REDACTED_164' / f'{slot}REDACTED_21'

def _capture_subtitle_rework_baselines(package_root: Path, slots: list[str], reason: str, source: str) -> list[str]:
    documents: dict[Path, dict[str, Any]] = {}
    for slot in slots:
        plan_path = package_root / 'REDACTED_22' / f'{slot}REDACTED_21'
        if not plan_path.is_file():
            raise RuntimeError(f'REDACTED_165{plan_path}')
        plan = json.loads(plan_path.read_text(encoding='utf-8-sig'))
        baseline = {'schema': 'aheng_subtitle_rework_baseline_v2', 'slot': slot, 'reason': reason, 'source': source, 'plan': plan}
        destination = _subtitle_rework_baseline_path(package_root, slot)
        documents[destination] = baseline
    write_json_batch(documents, allowed_root=package_root / 'REDACTED_19' / 'REDACTED_164')
    return [str(path) for path in documents]

def _check_subtitle_rework_baselines(package_root: Path, slots: list[str]) -> list[dict[str, Any]]:
    try:
        from scripts.aheng_execution import assert_subtitle_plan_preserved
    except ImportError:
        from aheng_execution import assert_subtitle_plan_preserved
    results: list[dict[str, Any]] = []
    for slot in slots:
        baseline_path = _subtitle_rework_baseline_path(package_root, slot)
        if not baseline_path.is_file():
            raise RuntimeError(f'REDACTED_166{baseline_path}')
        baseline = json.loads(baseline_path.read_text(encoding='utf-8-sig'))
        plan = assert_current_stage(package_root, 'execution', slot)
        previous = baseline.get('plan')
        if not isinstance(previous, dict):
            raise StageContractError(f'{slot}REDACTED_167')
        assert_subtitle_plan_preserved(previous, plan)
        results.append({'slot': slot, 'audio_structure_unchanged': True, 'visual_program_unchanged': True, 'baseline': str(baseline_path)})
    return results

def _subtitle_presentation_compile_pending(package_root: Path, slot: str, operation: dict[str, Any], plan: dict[str, Any] | None=None) -> bool:
    if operation.get('kind') != 'subtitle' or not operation.get('revision_context', {}).get('presentation_only'):
        return False
    baseline = load_json(_subtitle_rework_baseline_path(package_root, slot))
    current = plan if plan is not None else load_json(stage_path(package_root, 'execution', slot))
    return current.get('project', {}).get('name') == baseline.get('plan', {}).get('project', {}).get('name')

def _pending_local_operation(package_root: Path, package_name: str, operation: dict[str, Any]) -> dict[str, Any]:
    kind = str(operation.get('kind', '')).strip()
    target_stage = {'visual': 'execution', 'subtitle': 'execution'}.get(kind)
    text = str(operation.get('user_text', '')).strip()
    raw_slots = operation.get('scope_slots', [])
    if not target_stage or not text or (not isinstance(raw_slots, list)) or (not raw_slots):
        return {}
    slots = normalize_slots(raw_slots)
    if operation.get('revision_context', {}).get('color_only') is True:
        from scripts.aheng_color_revision import color_compile_pending
        if color_compile_pending(package_root, operation):
            return {'kind': kind, 'instruction': text, 'scope_slots': slots, 'resume_from': 'execution', 'remaining_stage': 'execution', 'checkpoints_by_slot': {}}
    if operation.get('revision_context', {}).get('framing_only') is True:
        try:
            from scripts.aheng_framing_revision import framing_compile_pending
        except ImportError:
            from aheng_framing_revision import framing_compile_pending
        if framing_compile_pending(package_root, operation):
            return {'kind': kind, 'instruction': text, 'scope_slots': slots, 'resume_from': 'execution', 'remaining_stage': 'execution', 'checkpoints_by_slot': {}}
    checkpoints: dict[str, dict[str, Any]] = {}
    for slot in slots:
        try:
            assert_current_stage(package_root, target_stage, slot)
            if _subtitle_presentation_compile_pending(package_root, slot, operation):
                raise StageContractError('REDACTED_63')
        except Exception:
            return {'kind': kind, 'instruction': text, 'scope_slots': slots, 'resume_from': target_stage, 'remaining_stage': 'execution', 'checkpoints_by_slot': checkpoints}
        checkpoints[slot] = {'execution': True}
    record = _registered_package_record(package_root, package_name)
    missing_stages: set[str] = set()
    for slot in slots:
        delivery = _delivery_recovery(package_root, record, slot, str(operation.get('delivery_target', 'project')))
        checkpoints[slot].update(delivery)
        if delivery['resume_from'] is not None:
            missing_stages.add(delivery['resume_from'])
    first_remaining = next((stage for stage in DELIVERY_RESUME_STAGES if stage in missing_stages), 'complete')
    return {'kind': kind, 'instruction': text, 'scope_slots': slots, 'resume_from': AUTO_RESUME, 'remaining_stage': first_remaining, 'checkpoints_by_slot': checkpoints}

def _resolve_rejection_slots(requested_slots: list[str], operation: dict[str, Any], *, expected_operation_id: str | None=None) -> list[str]:
    operation_id = str(operation.get('operation_id', ''))
    scope = normalize_slots(operation.get('scope_slots', []))
    if not operation_id or not scope:
        raise StageContractError('REDACTED_168')
    if expected_operation_id and expected_operation_id != operation_id:
        raise StageContractError(f'REDACTED_169{expected_operation_id}REDACTED_170{operation_id}REDACTED_171')
    slots = normalize_slots(requested_slots) if requested_slots else scope
    if set(slots) - set(scope):
        raise StageContractError(f'REDACTED_172{slots}REDACTED_173{operation_id}REDACTED_174{scope}REDACTED_171')
    return slots

def _resolve_inspect_slots(package_root: Path, explicit_slots: list[str], operation: dict[str, Any], saved_scope: list[str]) -> list[str]:
    if explicit_slots:
        return normalize_slots(explicit_slots)
    operation_slots = operation.get('scope_slots', [])
    if isinstance(operation_slots, list) and operation_slots:
        return normalize_slots(operation_slots)
    return resolve_dynamic_slots(package_root, [], saved_slots=saved_scope)

def _continue_subtitle_operation(package_root: Path, package_name: str, operation: dict[str, Any], *, model: str | None, timeout_seconds: int, max_parallel_builds: int, build_projects: bool, finish_delivery: bool) -> dict[str, Any]:
    slots = normalize_slots(operation['scope_slots'])
    instruction = str(operation['instruction'])
    missing_baselines = [slot for slot in slots if not _subtitle_rework_baseline_path(package_root, slot).is_file()]
    if missing_baselines:
        raise StageContractError(f'REDACTED_175{missing_baselines}REDACTED_176')
    copy_is_current = True
    for slot in slots:
        try:
            assert_current_stage(package_root, 'copy', slot)
        except Exception:
            copy_is_current = False
            break
    copy_result: dict[str, Any] | None = None
    if not copy_is_current:
        prepared = prepare_subtitle_modification(package_root, package_name, slots, instruction, presentation_only=bool(operation.get('revision_context', {}).get('presentation_only')))
        copy_result = publish_subtitle_modification(package_root, package_name, prepared)
    command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_execution.py'), 'REDACTED_177', 'REDACTED_72', str(package_root), 'REDACTED_73', package_name]
    for slot in slots:
        command.extend(('REDACTED_95', slot))
    execution_current = True
    for slot in slots:
        try:
            assert_current_stage(package_root, 'execution', slot)
            if _subtitle_presentation_compile_pending(package_root, slot, operation):
                execution_current = False
                break
        except Exception:
            execution_current = False
            break
    compile_stdout = ''
    if not execution_current:
        assert_operation_running(package_root)
        try:
            from scripts.aheng_runtime import run_bounded_machine
        except ImportError:
            from aheng_runtime import run_bounded_machine
        completed = run_bounded_machine(command, cwd=WORKSPACE_ROOT, timeout=900)
        if completed.returncode:
            raise RuntimeError('REDACTED_178' + process_failure_detail(completed.stdout, completed.stderr))
        compile_stdout = completed.stdout
    checks = _check_subtitle_rework_baselines(package_root, slots)
    try:
        from scripts.aheng_execution import clear_preserved_execution_visual_gaps
    except ImportError:
        from aheng_execution import clear_preserved_execution_visual_gaps
    cleared_visual_gaps = clear_preserved_execution_visual_gaps(package_root, slots)
    del model, timeout_seconds
    delivery: dict[str, Any] = {'ok': True, 'requested_target': 'execution', 'completed_stage': 'execution', 'requested_target_completed': not build_projects, 'slots': slots, 'cleared_visual_gaps': cleared_visual_gaps}
    delivery.update(_finish_mechanical_operation(package_root, package_name, slots, build_projects=build_projects, finish_delivery=finish_delivery, max_parallel_builds=max_parallel_builds))
    return {**delivery, 'subtitle_operation': {'instruction': instruction, 'scope_slots': slots, 'copy_result': copy_result or {'reused_current_copy': True}, 'compile_stdout': compile_stdout, 'checks': checks}}

def _finish_mechanical_operation(package_root, package_name, slots, *, build_projects, finish_delivery, max_parallel_builds):
    delivery = {'ok': True, 'requested_target': 'execution', 'completed_stage': 'execution', 'slots': slots, 'requested_target_completed': not build_projects}
    artifact_resolution = None
    project_build_slots = []
    if build_projects:
        try:
            from scripts.aheng_execution import build_projects as build_execution_projects
            from scripts.content_package_gate import resolve_current_artifacts, _verified_registered_project, pending_joint_native_finish
        except ImportError:
            from aheng_execution import build_projects as build_execution_projects
            from content_package_gate import resolve_current_artifacts, _verified_registered_project, pending_joint_native_finish
        artifact_resolution = resolve_current_artifacts(package_name, slots, package_root=package_root)
        current_execution_slots = {row['slot'] for row in artifact_resolution.get('validated_stage_artifacts', []) if row.get('stage') == 'execution'}
        build_gaps = {row['slot'] for row in artifact_resolution.get('unfinished', []) if row.get('stage') == 'project_registration' and row.get('reason_code') == 'registered_project_plan_changed' and (row.get('slot') in current_execution_slots.intersection(slots))}
        blocking = [row for row in artifact_resolution.get('unfinished', []) if not (row.get('stage') == 'project_registration' and row.get('reason_code') == 'registered_project_plan_changed' and (row.get('slot') in build_gaps))]
        if blocking:
            raise StageContractError('REDACTED_179' + json.dumps(blocking, ensure_ascii=False))
        record = _registered_package_record(package_root, package_name)
        for slot in slots:
            if slot in build_gaps:
                project_build_slots.append(slot)
                continue
            if pending_joint_native_finish(record, slot) is not None:
                continue
            try:
                _verified_registered_project(record, slot)
            except Exception:
                if record.get('evidence', {}).get('jianying_projects', {}).get(slot):
                    raise
                project_build_slots.append(slot)
        delivery['project_builds'] = build_execution_projects(package_root, package_name, project_build_slots, already_validated=True, max_parallel_builds=max_parallel_builds) if project_build_slots else []
        delivery.update(requested_target='project', completed_stage='project_built', project_status='built', requested_target_completed=not finish_delivery)
    if finish_delivery:
        delivery.update(finish_registered_delivery(package_root, package_name, slots, max_parallel_builds=max_parallel_builds, _current_artifact_resolution=artifact_resolution if not project_build_slots else None))
    return delivery
_TRANSCRIPT_TEXT_KEYS = {'text', 'statement', 'spoken_text', 'final_text', 'script', 'caption_text', 'caption_units', 'subtitle_units', 'semantic_unit'}

def _recorded_failure_matches_recovery(issue: dict[str, Any], recovery_by_slot: dict[str, Any] | None) -> bool:
    if recovery_by_slot is None or not recovery_by_slot:
        return True
    active_resume_stages = {str(row.get('resume_from', '')).strip() for row in recovery_by_slot.values() if isinstance(row, dict) and row.get('resume_from')}
    if not active_resume_stages:
        return False
    phase = str(issue.get('origin_stage') or issue.get('phase') or '').strip()
    phase = {'render_and_technical_qa': 'render'}.get(phase, phase)
    matching_resume_stages = {'materials': {'materials'}, 'source_story': {'source_story'}, 'direction': {'direction'}, 'copy': {'copy'}, 'execution': {'execution'}, 'project_build': {'project_build'}, 'native_finish': {'native_finish'}, 'render': {'render', 'export_registration', 'technical_qa'}, 'export_registration': {'export_registration'}, 'technical_qa': {'technical_qa'}}.get(phase)
    if matching_resume_stages is None:
        return True
    slots = issue.get('slots')
    scoped_slots = [str(slot).strip().upper() for slot in slots if str(slot).strip()] if isinstance(slots, list) and slots else list(recovery_by_slot)
    return any((isinstance(recovery_by_slot.get(slot), dict) and recovery_by_slot[slot].get('resume_from') in matching_resume_stages for slot in scoped_slots))

def _workflow_diagnostics(package_root: Path, operation: dict[str, Any], recovery_by_slot: dict[str, Any] | None=None) -> dict[str, Any]:
    diagnostics: dict[str, Any] = {}
    active_resume_stages: set[str] | None = None
    if recovery_by_slot:
        active_resume_stages = {str(row.get('resume_from', '')).strip() for row in recovery_by_slot.values() if isinstance(row, dict) and row.get('resume_from')}
    issue_path = package_root / 'REDACTED_19' / 'workflow-gaps.json'
    if (active_resume_stages is None or active_resume_stages) and issue_path.is_file():
        try:
            issues = load_json(issue_path).get('gaps', [])
            for index in range(len(issues) - 1, -1, -1):
                issue = issues[index]
                if not isinstance(issue, dict) or issue.get('resolved') is True or (not str(issue.get('details', '')).strip()):
                    continue
                bound = issue.get('operation_id')
                if bound and bound != operation.get('operation_id'):
                    continue
                if not _recorded_failure_matches_recovery(issue, recovery_by_slot):
                    continue
                key = 'REDACTED_30' if bound else 'historical_failure_without_operation_binding'
                diagnostics[key] = {**{name: issue.get(name) for name in ('kind', 'phase', 'origin_stage', 'REDACTED_24', 'REDACTED_25', 'operation_id', 'slots')}, 'details_tail': str(issue.get('details', ''))[-1200:], 'phase_runs': [{key: row.get(key) for key in ('phase', 'returncode', 'elapsed_seconds', 'timed_out')} for row in issue.get('phase_runs', []) if isinstance(row, dict)], 'evidence_file': str(issue_path), 'evidence_pointer': f'/gaps/{index}'}
                break
        except (OSError, ValueError, StageContractError) as exc:
            diagnostics['evidence_read_error'] = str(exc)
    inspect_direction_calls = active_resume_stages is None or bool(active_resume_stages & {'source_story', 'direction'})
    inspect_material_calls = active_resume_stages is None or 'materials' in active_resume_stages
    task_id = _registered_direction_task_id(package_root) if inspect_direction_calls else ''
    material_calls = {key for key, row in operation.get('material_observation', {}).get('requests', {}).items() if isinstance(row, dict) and row.get('raw_return_saved') is not True} if inspect_material_calls else set()
    calls = []
    if task_id or material_calls:
        try:
            from scripts import aheng_copy_authoring as model_calls
        except ImportError:
            import aheng_copy_authoring as model_calls
        response_paths = package_root.joinpath('REDACTED_19').glob('REDACTED_180')
        for path in response_paths:
            if not (task_id and path.name.startswith('REDACTED_181') or any((path.name.startswith(f'REDACTED_182{work_id}-') for work_id in material_calls))):
                continue
            try:
                record = load_json(path)
                work = record.get('work_identity', {})
                if not isinstance(work, dict):
                    continue
                bound = work.get('kind') == 'continuous_creative_authoring' and task_id and (work.get('direction_task_id') == task_id) or (work.get('kind') == 'material_observation' and work.get('work_id') in material_calls)
                if not bound or isinstance(record.get('response_text'), str):
                    continue
                status = model_calls.inspect_model_call(path, record)
                calls.append({key: value for key, value in status.items() if key not in {'response_text', 'transport', 'matching_schema_paths'}})
            except (OSError, ValueError, StageContractError) as exc:
                calls.append({'REDACTED_183': str(path), 'state': 'unknown', 'retryable': False, 'error': str(exc)})
    if calls:
        diagnostics['model_calls_without_saved_return'] = calls
    if diagnostics:
        diagnostics = {'checked_at': datetime.now(timezone.utc).isoformat(timespec='seconds'), **diagnostics}
    return diagnostics
FAILURE_REPAIR_ORDER = 'REDACTED_184'

def failure_review(result: dict[str, Any]) -> dict[str, Any]:
    recovery = result.get('REDACTED_26')
    error = result.get('error')
    diagnostic = result.get('diagnostics', {}).get('REDACTED_30', {})
    previous = result.get('failure_review')
    failed_attempt = result.get('ok') is False and bool(result.get('phase_runs'))
    if isinstance(previous, dict) and (not recovery) and (not error) and (not failed_attempt):
        return copy.deepcopy(previous)
    if not recovery and (not error) and (not failed_attempt) and (not diagnostic):
        return {}
    review: dict[str, Any] = {'scope': 'unresolved', 'next_action': 'review_shared_producer_and_consumers', 'repair_order': FAILURE_REPAIR_ORDER}
    if isinstance(recovery, dict):
        kind = recovery.get('kind')
        review['evidence_path'] = recovery.get('checkpoint_path')
        review['material_set_infeasible_proven'] = recovery.get('material_set_infeasible_proven') is True
        review['basis'] = 'REDACTED_185'
    elif error:
        if isinstance(error, dict):
            kind = error.get('code') or process_failure_kind(json.dumps({'error': error}, ensure_ascii=False))[0]
            review['evidence_path'] = error.get('evidence_path')
            review['evidence_pointer'] = error.get('evidence_pointer')
        else:
            kind, _ = process_failure_kind(str(error))
    elif failed_attempt:
        failed_rows = [row for row in result.get('phase_runs', []) if isinstance(row, dict) and (row.get('returncode') or row.get('ok') is False)]
        kind, _ = process_failure_kind(json.dumps(failed_rows[-1:] or result.get('errors', []), ensure_ascii=False))
    else:
        kind = diagnostic.get('kind')
        review['evidence_path'] = diagnostic.get('evidence_file')
        review['evidence_pointer'] = diagnostic.get('evidence_pointer')
    if kind:
        review['failure_kind'] = kind
    if kind == 'producer_interface_error':
        review.update(scope='public_code_review', next_action='review_shared_producer_and_consumers')
    elif kind in {'machine_resource_unavailable', 'model_rate_limited', 'native_process_access_violation', 'external_service_unavailable', 'runtime_dependency_unavailable'}:
        review.update(scope='runtime_environment', next_action='inspect_current_runtime_evidence')
    elif kind == 'production_code_changed':
        review.update({'scope': 'runtime_version', 'next_action': 'restart_same_operation_with_current_code', 'basis': 'REDACTED_186'})
    return review

def project_workflow_result(result: dict[str, Any], *, workflow_state: dict[str, Any] | None=None) -> dict[str, Any]:
    inspection = result.get('inspection')
    if isinstance(inspection, dict):
        projected = project_workflow_result(inspection, workflow_state=workflow_state)
        projected['action_ok'] = bool(result.get('ok', False))
        projected['rejected_paths'] = list(result.get('rejected', []))
        return projected
    operation = result.get('operation', {}) if isinstance(result.get('operation'), dict) else {}
    slots = result.get('slots')
    execution_current_by_slot = {str(slot): bool(isinstance(row, dict) and (isinstance(row.get('execution'), dict) and row['execution'].get('valid') is True or (is_cloud_operation(operation) and row.get('ready_for_build') is True))) for slot, row in slots.items()} if isinstance(slots, dict) else {}
    if isinstance(slots, dict):
        slot_names = sorted((str(value) for value in slots))
    elif isinstance(slots, list):
        slot_names = [str(value) for value in slots]
    else:
        slot_names = [str(value) for value in operation.get('scope_slots', [])]
    outputs: list[str] = []
    errors: list[str] = []
    transcription_review: list[dict[str, Any]] = []

    def collect(value: Any, key: str='') -> None:
        if isinstance(value, dict):
            for child_key, child in value.items():
                if child_key in {'outputs', 'output_paths'} and isinstance(child, (dict, list)):
                    paths = child.values() if isinstance(child, dict) else child
                    outputs.extend((path for path in paths if isinstance(path, str) and path))
                    continue
                if child_key == 'transcription_review' and isinstance(child, list):
                    for item in child:
                        if isinstance(item, dict) and item not in transcription_review:
                            transcription_review.append(item)
                    continue
                if child_key not in {'REDACTED_101', 'operation', 'diagnostics', 'entry_provenance'}:
                    collect(child, str(child_key))
        elif isinstance(value, list):
            for child in value:
                collect(child, key)
        elif isinstance(value, str):
            if key in {'output', 'output_path', 'project_path', 'artifact'} and value:
                outputs.append(value)
            if key in {'error', 'errors', 'hard_errors', 'render_error', 'required_visual_evidence', 'missing_or_invalid_artifacts', 'incompatible_voice_route', 'requested_changes_requiring_authoring', 'missing_or_invalid_input'} and value:
                errors.append(value if len(value) <= 1200 else value[:200] + 'REDACTED_187' + value[-997:])
    collect(result)
    errors = list(dict.fromkeys(errors))
    outputs.extend((str(value) for value in result.get('output_paths', []) if value))
    current_phase = (result.get('resume_from') if result.get('ok') is False else None) or result.get('completed_stage') or result.get('resume_from') or result.get('phase') or result.get('current_phase')
    active_production = result.get('active_production')
    script_completed = False
    script_target = (operation.get('delivery_target') or result.get('requested_target') or result.get('delivery_target')) == 'script'
    recovery = result.get('REDACTED_101', {})
    if isinstance(slots, dict):
        recovery = {slot: {key: value.get(key) for key in ('resume_from', 'last_valid_stage', 'ready_for_build', 'export_path', 'historical_delivery', 'historical_technical_qa_passed', 'registered_export_path') if key in value} for slot, value in slots.items() if isinstance(value, dict)}
        pending = [value.get('resume_from') for value in recovery.values() if value.get('resume_from') in PHASES]
        if pending:
            current_phase = min(pending, key=PHASES.index)
        elif recovery and all((value.get('ready_for_build') for value in recovery.values())):
            current_phase = 'execution'
        outputs.extend((str(row['export_path']) for row in recovery.values() if row.get('export_path')))
    if result.get('package_root'):
        root = Path(str(result['package_root']))
        record = _registered_package_record(root, str(result.get('package_name') or root.name), state=workflow_state)
        if record is not None:
            active_production = _active_delivery_processes(str(record['name']))
            if not operation:
                operation = record.get('current_operation', {}) or {}
            target = str(operation.get('delivery_target') or result.get('requested_target') or result.get('delivery_target') or 'project')
            script_target = target == 'script'
            if script_target:
                outputs = []
                try:
                    evidence = _deferred_call('aheng_copy', 'script_delivery_evidence', root, slot_names, operation)
                    script_completed = True
                    outputs = [row['path'] for row in evidence.values()]
                except (StageContractError, OSError, ValueError, KeyError) as exc:
                    errors.append(str(exc))
            if script_completed:
                errors = []
                recovery = {slot: {'resume_from': None, 'last_valid_stage': 'copy', 'ready_for_build': False} for slot in slot_names}
                current_phase = 'copy'
            exported_paths: list[str] = []
            for slot in slot_names:
                row = recovery.get(slot, {})
                if row.get('resume_from') not in PHASES and (row.get('ready_for_build') or row.get('historical_delivery') or row.get('export_path') or row.get('registered_export_path')):
                    if active_production and _current_registered_export(record, slot) is None:
                        row.update(resume_from=None, recovery_deferred_until_exit=True, resume_reason='REDACTED_188' if active_production['state'] == 'running' else 'REDACTED_189')
                    else:
                        row.update(_delivery_recovery(root, record, slot, target, execution_is_current=execution_current_by_slot.get(slot, False)))
                    if row.get('export_path'):
                        exported_paths.append(str(row['export_path']))
                elif slot not in recovery:
                    exported = _current_registered_export(record, slot)
                    if exported is not None:
                        exported_paths.append(str(exported['path']))
            if exported_paths and (not script_target):
                outputs = exported_paths
            if recovery:
                pending = {row.get('resume_from') for row in recovery.values() if isinstance(row, dict)}
                next_stage = next((stage for stage in (*PHASES, *DELIVERY_RESUME_STAGES) if stage in pending), None)
                if next_stage is not None:
                    current_phase = next_stage
                elif all((row.get('last_valid_stage') == 'visual_qa_passed' for row in recovery.values())):
                    current_phase = 'visual_qa_passed'
                elif all((row.get('last_valid_stage') == 'technical_qa_passed' for row in recovery.values())):
                    current_phase = 'technical_qa_passed'
                elif all((row.get('last_valid_stage') in {'project_built', 'exported', 'technical_qa_passed', 'visual_qa_passed'} for row in recovery.values())):
                    current_phase = 'project_built' if target == 'project' else 'exported'
    phase_runs = result.get('phase_runs', result.get('REDACTED_190', []))
    delivery_file_gaps = result.get('delivery_file_gaps', {})
    if delivery_file_gaps:
        for slot in delivery_file_gaps:
            recovery.setdefault(slot, {}).update(resume_from='export_registration')
        current_phase = 'export_registration'
    if active_production and active_production.get('state') == 'running':
        current_phase = active_production['phase']
    delivery_target = str(operation.get('delivery_target') or result.get('requested_target') or result.get('delivery_target') or 'project')
    completed_delivery_target = bool(delivery_target == 'export' and slot_names and (not active_production) and (not delivery_file_gaps) and all((isinstance(recovery.get(slot), dict) and recovery[slot].get('resume_from') not in (*PHASES, *DELIVERY_RESUME_STAGES) and (recovery[slot].get('last_valid_stage') in {'technical_qa_passed', 'visual_qa_passed'}) for slot in slot_names)))
    mechanically_ready = bool(delivery_target == 'export' and slot_names and (not active_production) and (not delivery_file_gaps) and all((isinstance(recovery.get(slot), dict) and recovery[slot].get('resume_from') not in (*PHASES, *DELIVERY_RESUME_STAGES) and (recovery[slot].get('last_valid_stage') in {'technical_qa_passed', 'visual_qa_passed'}) for slot in slot_names)))
    if mechanically_ready:
        errors = []
    diagnostics = result.get('diagnostics', {})
    if result.get('package_root'):
        diagnostics = _workflow_diagnostics(Path(str(result['package_root'])), operation, recovery)
    review = {} if mechanically_ready or script_completed else failure_review({**result, 'diagnostics': diagnostics})
    return {'ok': script_completed if script_target else True if mechanically_ready else result.get('ok', not errors), 'operation_id': operation.get('operation_id') or result.get('operation_id'), 'paused': operation.get('paused', result.get('paused')), 'current_phase': current_phase, 'REDACTED_101': recovery, 'work_type': operation.get('kind') or result.get('work_type') or result.get('operation') or result.get('entry'), 'slots': slot_names, 'delivery_target': operation.get('delivery_target') or result.get('requested_target') or result.get('delivery_target'), **({'execution_limit': result['execution_limit']} if result.get('execution_limit') else {}), 'output_paths': sorted(set(outputs)), 'counts': {'scope': 'current_invocation', 'phase_runs': len(phase_runs) if phase_runs else result.get('counts', {}).get('phase_runs', 0), 'outputs': len(set(outputs)), 'errors': len(errors)}, 'errors': errors, 'event_ids': list(result.get('event_ids', [])) if isinstance(result.get('event_ids'), list) else [], 'files': sorted(set(outputs)), 'needs_user_decision': bool(result.get('needs_user_decision', False)), **({'transcription_review': transcription_review} if transcription_review else {}), **({'requested_target_completed': result['requested_target_completed']} if 'requested_target_completed' in result else {}), **({'requested_target_completed': True} if completed_delivery_target else {}), **({'content_review_required': True, 'mechanically_ready': True} if mechanically_ready and any((recovery[slot].get('last_valid_stage') != 'visual_qa_passed' for slot in slot_names)) else {}), **({'requested_target_completed': script_completed} if script_target else {}), **({'active_production': active_production, 'requested_target_completed': False} if active_production else {}), **({'diagnostics': diagnostics} if diagnostics else {}), **({'delivery_file_gaps': delivery_file_gaps, 'requested_target_completed': False} if delivery_file_gaps else {}), **({'historical_delivery': True} if result.get('historical_delivery') else {}), **({'content_review_required': bool(result['content_review_required'])} if 'content_review_required' in result else {}), **({'mechanically_ready': bool(result['mechanically_ready'])} if 'mechanically_ready' in result else {}), **({'host_work': result['host_work'], 'requested_target_completed': False} if result.get('host_work') else {}), **({'render_lane': result['render_lane'], 'requested_target_completed': False} if result.get('render_lane') else {}), **({'failure_review': review} if review else {}), **({'failure_reused': True} if result.get('failure_reused') else {}), **({'REDACTED_26': result['REDACTED_26'], 'requested_target_completed': False} if result.get('REDACTED_26') else {}), **({'action_ok': result['action_ok'], 'rejected_paths': result.get('rejected_paths', [])} if 'action_ok' in result else {}), **({'registration_only': True, 'requested_target_completed': False} if result.get('registration_only') else {})}

def _emit_cli_result(result: dict[str, Any], *, package_root: Path, detailed_output: bool, persist_detail: bool=True, workflow_state: dict[str, Any] | None=None) -> None:
    if detailed_output and (not persist_detail):
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    projected = project_workflow_result(result, workflow_state=workflow_state)
    if detailed_output:
        detail_path = package_root / 'REDACTED_19' / f"REDACTED_191{datetime.now().strftime('REDACTED_192')}REDACTED_21"
        write_json_batch({detail_path: result}, allowed_root=package_root / 'REDACTED_19')
        projected['details_file'] = str(detail_path)
    print(json.dumps(projected, ensure_ascii=False, indent=2))

def _emit_registered_operation(package_root: Path, package_name: str, *, detailed_output: bool) -> int:
    operation = current_operation_for_package(package_root)
    if not operation.get('operation_id') or not operation.get('scope_slots'):
        raise StageContractError('REDACTED_193')
    result = inspect_package(package_root, package_name, operation['scope_slots'])
    result.update(operation=operation, action_ok=True, registration_only=True)
    _emit_cli_result(result, package_root=package_root, detailed_output=detailed_output)
    return 0

def _is_event_candidate(value: dict[str, Any], event_id: str) -> bool:
    if not event_id.startswith('REDACTED_50') or '::' not in event_id:
        return False
    source_id, segment_id = event_id.removeprefix('REDACTED_50').rsplit('::', 1)
    return value.get('candidate_id') == f'REDACTED_194{segment_id}' and str(value.get('source_id', '')).replace('\\', '/').casefold() == source_id.replace('\\', '/').casefold()

def _references_event(value: Any, event_id: str) -> bool:
    if isinstance(value, dict):
        return _is_event_candidate(value, event_id) or any((_references_event(item, event_id) for item in value.values()))
    if isinstance(value, list):
        return any((_references_event(item, event_id) for item in value))
    return str(value) == event_id

def _replace_referenced_transcript_text(value: Any, *, event_id: str, old_text: str, new_text: str, character_start: int, character_end: int, corrected_text: str, parent_key: str='', inherited_match: bool=False) -> Any:
    if isinstance(value, dict):
        direct_refs = {str(item) for key, item in value.items() if key in {'source_event_id', 'source_event_ids', 'supports_source_event_ids', 'ordered_event_ids', 'context_turn_ids'} for item in (item if isinstance(item, list) else [item]) if not isinstance(item, (dict, list))}
        declares_refs = any((key in {'source_event_id', 'source_event_ids', 'supports_source_event_ids', 'ordered_event_ids', 'context_turn_ids'} for key in value))
        matched = event_id in direct_refs or _is_event_candidate(value, event_id) or (inherited_match and (not declares_refs))
        if event_id in direct_refs and (str(value.get('voice_mode', '')) == 'tts' or str(value.get('kind', '')).startswith('tts_')):
            return value
        revised = {key: _replace_referenced_transcript_text(item, event_id=event_id, old_text=old_text, new_text=new_text, character_start=character_start, character_end=character_end, corrected_text=corrected_text, parent_key=str(key), inherited_match=matched) for key, item in value.items()}
        beats = revised.get('beats')
        if isinstance(beats, list) and any((isinstance(beat, dict) and _references_event(beat, event_id) for beat in beats)):
            beat_text = [str(beat.get('text', '')) for beat in beats if isinstance(beat, dict)]
            if beat_text and all(beat_text):
                revised['script'] = ''.join(beat_text)
        return revised
    if isinstance(value, list):
        return [_replace_referenced_transcript_text(item, event_id=event_id, old_text=old_text, new_text=new_text, character_start=character_start, character_end=character_end, corrected_text=corrected_text, parent_key=parent_key, inherited_match=inherited_match) for item in value]
    if inherited_match and isinstance(value, str) and (parent_key in _TRANSCRIPT_TEXT_KEYS):
        if value == old_text:
            return new_text
        offset = old_text.find(value)
        if offset >= 0 and old_text.find(value, offset + 1) < 0:
            local_start = character_start - offset
            local_end = character_end - offset
            if 0 <= local_start < local_end <= len(value):
                return value[:local_start] + corrected_text + value[local_end:]
    return value

def _media_structure(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _media_structure(item) for key, item in value.items() if key not in _TRANSCRIPT_TEXT_KEYS and 'character_' not in key and (key not in {'final_text_start', 'final_text_end', 'transcription_correction_dependencies', 'selected_text_unit_ids'})}
    if isinstance(value, list):
        return [_media_structure(item) for item in value]
    return value

def _shift_character_boundary(value: int, start: int, end: int, replacement_length: int, *, is_end: bool) -> int:
    if value <= start:
        return value
    if value >= end:
        return value + replacement_length - (end - start)
    return start + (replacement_length if is_end else 0)

def _refresh_event_text_mapping(value: Any, *, event_id: str, old_text: str, new_text: str, character_start: int, character_end: int, replacement_length: int) -> list[dict[str, Any]]:
    dependencies: list[dict[str, Any]] = []
    if isinstance(value, list):
        for item in value:
            dependencies.extend(_refresh_event_text_mapping(item, event_id=event_id, old_text=old_text, new_text=new_text, character_start=character_start, character_end=character_end, replacement_length=replacement_length))
        return dependencies
    if not isinstance(value, dict):
        return dependencies
    refs = {str(value.get('source_event_id', '')), *[str(item) for item in value.get('source_event_ids', []) if str(item)]}
    if event_id in refs:
        if str(value.get('voice_mode', '')) == 'tts' or str(value.get('kind', '')).startswith('tts_'):
            dependency = {'event_id': event_id, 'requires': 'direction_review_and_tts_rematerialization', 'reason': 'REDACTED_195'}
            value.setdefault('transcription_correction_dependencies', []).append(dependency)
            dependencies.append(dependency)
            return dependencies
        selected_ids = value.get('selected_text_unit_ids')
        if isinstance(selected_ids, list) and selected_ids:
            try:
                from scripts.aheng_smart_edit import build_dialogue_text_units
            except ImportError:
                from aheng_smart_edit import build_dialogue_text_units
            old_units = build_dialogue_text_units([{'source_event_id': event_id, 'text': old_text}])[event_id]
            new_units = build_dialogue_text_units([{'source_event_id': event_id, 'text': new_text}])[event_id]
            new_by_id = {unit['unit_id']: unit for unit in new_units}
            if value.get('position_status') == 'pending_sound_preparation' and (not value.get('text_to_source_mapping')) and all((unit_id in new_by_id for unit_id in selected_ids)) and (''.join((new_by_id[unit_id]['text'] for unit_id in selected_ids)) == value.get('final_text')):
                return dependencies
            old_by_id = {unit['unit_id']: unit for unit in old_units}
            selected = [old_by_id[unit_id] for unit_id in selected_ids if unit_id in old_by_id]
            if len(selected) != len(selected_ids):
                raise StageContractError('REDACTED_196')
            ranges: list[list[int]] = []
            for unit in selected:
                start = unit['transcript_character_start']
                end = unit['transcript_character_end']
                if ranges and ranges[-1][1] == start:
                    ranges[-1][1] = end
                else:
                    ranges.append([start, end])
            revised_units: list[dict[str, Any]] = []
            for start, end in ranges:
                if start < character_end and end > character_start and (not (start <= character_start and end >= character_end)):
                    raise StageContractError('REDACTED_197')
                shifted_start = _shift_character_boundary(start, character_start, character_end, replacement_length, is_end=False)
                shifted_end = _shift_character_boundary(end, character_start, character_end, replacement_length, is_end=True)
                matching = [unit for unit in new_units if unit['transcript_character_start'] >= shifted_start and unit['transcript_character_end'] <= shifted_end]
                if ''.join((unit['text'] for unit in matching)) != new_text[shifted_start:shifted_end]:
                    raise StageContractError('REDACTED_198')
                revised_units.extend(matching)
            value['selected_text_unit_ids'] = [unit['unit_id'] for unit in revised_units]
            value['transcript_character_references'] = [{key: unit[key] for key in ('transcript_character_start', 'transcript_character_end')} for unit in revised_units]
        mapping = value.get('text_to_source_mapping')
        matching_rows = [row for row in mapping or [] if isinstance(row, dict) and str(row.get('source_event_id', '')) == event_id and isinstance(row.get('transcript_character_start'), int) and isinstance(row.get('transcript_character_end'), int) and (int(row['transcript_character_start']) <= character_start) and (int(row['transcript_character_end']) >= character_end) and isinstance(row.get('final_text_start'), int) and isinstance(row.get('final_text_end'), int)]
        local_final_range: tuple[int, int] | None = None
        if len(matching_rows) == 1:
            row = matching_rows[0]
            transcript_start = int(row['transcript_character_start'])
            final_start = int(row['final_text_start'])
            local_final_range = (final_start + character_start - transcript_start, final_start + character_end - transcript_start)
            final_text = value.get('final_text')
            if isinstance(final_text, str):
                start, end = local_final_range
                if final_text[start:end] != old_text[character_start:character_end]:
                    local_final_range = None
                else:
                    value['final_text'] = final_text[:start] + new_text[character_start:character_start + replacement_length] + final_text[end:]
        for key in ('caption_units', 'subtitle_units'):
            units = value.get(key)
            if isinstance(units, list) and local_final_range is not None:
                joined = ''.join((str(item) for item in units))
                boundaries: list[int] = []
                total = 0
                for unit in units:
                    total += len(str(unit))
                    boundaries.append(total)
                local_start, local_end = local_final_range
                revised_text = joined[:local_start] + new_text[character_start:character_start + replacement_length] + joined[local_end:]
                revised_boundaries = [_shift_character_boundary(boundary, local_start, local_end, replacement_length, is_end=True) for boundary in boundaries]
                revised_boundaries = [boundary for index, boundary in enumerate(revised_boundaries) if boundary > 0 and (index == 0 or boundary > revised_boundaries[index - 1])]
                if not revised_boundaries or revised_boundaries[-1] != len(revised_text):
                    revised_boundaries.append(len(revised_text))
                start = 0
                value[key] = []
                for boundary in revised_boundaries:
                    value[key].append(revised_text[start:boundary])
                    start = boundary
        if isinstance(mapping, list):
            for row in mapping:
                if not isinstance(row, dict):
                    continue
                if isinstance(row.get('transcript_character_start'), int):
                    row['transcript_character_start'] = _shift_character_boundary(row['transcript_character_start'], character_start, character_end, replacement_length, is_end=False)
                if isinstance(row.get('transcript_character_end'), int):
                    row['transcript_character_end'] = _shift_character_boundary(row['transcript_character_end'], character_start, character_end, replacement_length, is_end=True)
                if local_final_range is not None:
                    local_start, local_end = local_final_range
                    if isinstance(row.get('final_text_start'), int):
                        row['final_text_start'] = _shift_character_boundary(row['final_text_start'], local_start, local_end, replacement_length, is_end=False)
                    if isinstance(row.get('final_text_end'), int):
                        row['final_text_end'] = _shift_character_boundary(row['final_text_end'], local_start, local_end, replacement_length, is_end=True)
    for item in value.values():
        dependencies.extend(_refresh_event_text_mapping(item, event_id=event_id, old_text=old_text, new_text=new_text, character_start=character_start, character_end=character_end, replacement_length=replacement_length))
    return dependencies

def submit_transcription_correction(package_root: Path, package_name: str, *, event_id: str, character_start: int, character_end: int, original_text_version: str, corrected_text: str, authorization: dict[str, Any], corrected_speech_role: str='') -> dict[str, Any]:
    with package_operation_lease(package_name, 'REDACTED_199'):
        assert_operation_running(package_root, str(authorization.get('operation_id', '')))
        return _submit_transcription_correction(package_root, package_name, event_id=event_id, character_start=character_start, character_end=character_end, original_text_version=original_text_version, corrected_text=corrected_text, authorization=authorization, corrected_speech_role=corrected_speech_role)

def _submit_transcription_correction(package_root: Path, package_name: str, *, event_id: str, character_start: int, character_end: int, original_text_version: str, corrected_text: str, authorization: dict[str, Any], corrected_speech_role: str='') -> dict[str, Any]:
    materials_path = package_root / 'REDACTED_17' / 'materials.json'
    if event_id.startswith('REDACTED_88'):
        try:
            from scripts.aheng_speech_events import query_indexed_speech_source, apply_indexed_source_correction, record_dialect_correction
        except ImportError:
            from aheng_speech_events import query_indexed_speech_source, apply_indexed_source_correction, record_dialect_correction
        prior_materials = load_json(materials_path) if materials_path.is_file() else None
        relative = event_id.removeprefix('REDACTED_88')
        if prior_materials and any((row.get('file', '').replace('\\', '/') == relative and row.get('speech_extraction_review', {}).get('segments') for row in prior_materials.get('materials', []))):
            raise StageContractError('REDACTED_200')
        if corrected_speech_role or authorization.get('take_status'):
            raise StageContractError('REDACTED_201')
        event = query_indexed_speech_source(package_root, event_id=event_id)
        expected = {'package': package_name, 'package_root': str(package_root.resolve()), 'event_id': event_id, 'original_text_version': original_text_version, 'character_start': character_start, 'character_end': character_end, 'corrected_text': corrected_text, 'operation_id': current_operation_for_package(package_root).get('operation_id')}
        if not event.get('found') or any((authorization.get(k) != v for k, v in expected.items())) or authorization.get('source_identity') != event['source_identity']:
            raise StageContractError('REDACTED_202')
        index_path = package_root / 'REDACTED_203'
        previous_index_stat = index_path.stat()
        previous_index = load_json(index_path)
        updated = apply_indexed_source_correction(previous_index, event, authorization)
        compiled = None
        if prior_materials:
            try:
                from scripts import aheng_materials as material_author
            except ImportError:
                import aheng_materials as material_author
            result = {'artifact': prior_materials['material_observation_objects'], 'blocker': prior_materials.get('material_result_uncertainties', [])}
            catalog = material_author.build_material_object_catalog(package_root, updated)
            catalog = material_author._catalog_for_material_result(catalog, result)
            compiled = material_author.compile_materials(package_root, updated, result, attached_images=[Path(p) for p in prior_materials.get('REDACTED_204', {}).get('attached_images', [])], object_catalog=catalog)
            compiled = material_author._carry_forward_explicit_transcript_revisions(package_root, compiled)
            compiled['material_authoring_inputs'] = copy.deepcopy(prior_materials['material_authoring_inputs'])
            compiled['material_authoring_inputs']['object_identities'] = catalog['object_identities']
        write_json_batch({index_path: updated}, allowed_root=package_root / 'REDACTED_19')
        try:
            if compiled is not None:
                try:
                    from scripts.aheng_direction import commit_materials
                except ImportError:
                    from aheng_direction import commit_materials
                compiled['material_authoring_inputs']['index'] = {'path': str(index_path), 'bytes': index_path.stat().st_size, 'modified_ns': index_path.stat().st_mtime_ns}
                source_draft = package_root / material_author.MATERIAL_DRAFT_RELATIVE
                write_json_batch({source_draft: compiled}, allowed_root=package_root / 'REDACTED_19')
                commit_materials(package_root, source_draft)
        except BaseException:
            write_json_batch({index_path: previous_index}, allowed_root=package_root / 'REDACTED_19')
            os.utime(index_path, ns=(previous_index_stat.st_atime_ns, previous_index_stat.st_mtime_ns))
            raise
        current_text = query_indexed_speech_source(package_root, event_id=event_id)['current_text']
        correction_record = record_dialect_correction(package_root, event, authorization, current_text)
        return {'ok': True, 'operation': 'transcription_correction', 'event_id': event_id, 'current_text': current_text, 'REDACTED_205': correction_record, 'resume_from': 'materials', 'model_calls': 0}
    materials = load_json(materials_path)
    draft_path = package_root / 'REDACTED_19' / 'copy-draft.json'
    draft = load_json(draft_path) if draft_path.is_file() else None
    before = query_saved_speech_event(package_root, materials, event_id=event_id)
    if not before.get('found'):
        raise StageContractError(f'REDACTED_206{event_id}')
    old_text = str(before['current_text'])
    prior = before.get('transcription_correction') or {}
    replay = before.get('text_version') != original_text_version and prior.get('authorization') == authorization and (prior.get('original_text_version') == original_text_version) and (prior.get('character_start') == character_start) and (prior.get('character_end') == character_end) and (prior.get('replacement_text') == corrected_text) and (prior.get('corrected_text') == old_text) and (not corrected_speech_role)
    if replay:
        if any((package_root / 'REDACTED_18').glob('REDACTED_207')) or any((package_root / 'REDACTED_22').glob('REDACTED_208')):
            raise StageContractError('REDACTED_209')
        old_text = str(prior['original_text'])
    updated_materials = copy.deepcopy(materials) if replay else apply_transcription_correction(materials, event_id=event_id, character_start=character_start, character_end=character_end, original_text_version=original_text_version, corrected_text=corrected_text, authorization=authorization, package_name=package_name, package_root=package_root, operation_id=str(authorization.get('operation_id', '')), expected_current_text=old_text, corrected_speech_role=corrected_speech_role)
    new_text = old_text[:character_start] + corrected_text + old_text[character_end:]
    if draft is not None:
        if draft.get('phase') != 'copy' or not isinstance(draft.get('artifacts'), dict):
            raise StageContractError('REDACTED_210')
        for slot, document in draft['artifacts'].items():
            expected = draft.get('workflow_inputs', {}).get(slot)
            if replay:
                expected = _replace_referenced_transcript_text(expected, event_id=event_id, old_text=old_text, new_text=new_text, character_start=character_start, character_end=character_end, corrected_text=corrected_text)
                current = _replace_referenced_transcript_text(stage_input_identities(package_root, 'copy', slot, consumer_document=document), event_id=event_id, old_text=old_text, new_text=new_text, character_start=character_start, character_end=character_end, corrected_text=corrected_text)
                if expected != current:
                    raise StageContractError('REDACTED_211')
            else:
                bind_stage_inputs(package_root, 'copy', copy.deepcopy(document), slot, expected=expected)
    documents: dict[Path, dict[str, Any]] = {materials_path: updated_materials}
    upstream: dict[tuple[str, str], dict[str, Any]] = {('materials', 'A'): updated_materials}
    affected: dict[str, list[str]] = {'source_story': [], 'direction': [], 'copy': [], 'copy_draft': [], 'execution': []}
    role_changed = bool(str(corrected_speech_role).strip())
    source_story_path = package_root / 'REDACTED_17' / 'source_story.json'
    if source_story_path.is_file():
        document = load_json(source_story_path)
        if role_changed:
            document['workflow_rejection'] = {'stage': 'source_story', 'reason': 'REDACTED_212', 'speech_role_correction': {'event_id': event_id, 'corrected_speech_role': corrected_speech_role, 'authorization_id': str(authorization.get('authorization_id', ''))}}
            affected['source_story'].append('source_story')
        elif _references_event(document, event_id):
            dependencies = [] if replay else _refresh_event_text_mapping(document, event_id=event_id, old_text=old_text, new_text=new_text, character_start=character_start, character_end=character_end, replacement_length=len(corrected_text))
            document = _replace_referenced_transcript_text(document, event_id=event_id, old_text=old_text, new_text=new_text, character_start=character_start, character_end=character_end, corrected_text=corrected_text)
            if dependencies:
                document['workflow_rejection'] = {'stage': 'source_story', 'reason': 'REDACTED_213', 'transcription_correction_dependencies': dependencies}
            affected['source_story'].append('source_story')
        expected = stage_input_identities(package_root, 'source_story', 'A', consumer_document=document, upstream_documents=upstream)
        if not document.get('workflow_rejection'):
            bind_stage_inputs(package_root, 'source_story', document, 'A', expected=expected, upstream_documents=upstream)
        documents[source_story_path] = document
        upstream['source_story', 'A'] = document
    operation_scope = {str(slot).strip().upper() for slot in current_operation_for_package(package_root).get('scope_slots', []) if str(slot).strip()}
    slots = [slot for slot in discover_slots(package_root) if not operation_scope or slot in operation_scope]
    for slot in slots:
        for stage, path in (('direction', package_root / 'REDACTED_17' / f'{slot}_story.json'), ('copy', package_root / 'REDACTED_18' / f'{slot}_copy.json'), ('execution', package_root / 'REDACTED_22' / f'{slot}REDACTED_21')):
            if not path.is_file():
                continue
            try:
                assert_current_stage(package_root, stage, slot)
            except StageContractError:
                continue
            document = load_json(path)
            references_event = _references_event(document, event_id)
            original_audio = _media_structure(document.get('audio_program', document.get('resolved_voice_sequence', [])))
            original_visual = copy.deepcopy(document.get('visual_program', {}))
            dependencies: list[dict[str, Any]] = []
            if role_changed:
                document['workflow_rejection'] = {'stage': stage, 'reason': 'REDACTED_214', 'upstream_stage': 'source_story' if stage == 'direction' else 'direction' if stage == 'copy' else 'copy', 'speech_role_correction': {'event_id': event_id, 'corrected_speech_role': corrected_speech_role, 'authorization_id': str(authorization.get('authorization_id', ''))}}
                affected[stage].append(slot)
            elif references_event:
                dependencies = [] if replay else _refresh_event_text_mapping(document, event_id=event_id, old_text=old_text, new_text=new_text, character_start=character_start, character_end=character_end, replacement_length=len(corrected_text))
                document = _replace_referenced_transcript_text(document, event_id=event_id, old_text=old_text, new_text=new_text, character_start=character_start, character_end=character_end, corrected_text=corrected_text)
            if dependencies:
                document['workflow_rejection'] = {'stage': stage, 'reason': 'REDACTED_215', 'transcription_correction_dependencies': dependencies}
            expected = stage_input_identities(package_root, stage, slot, consumer_document=document, upstream_documents=upstream)
            parent_stage = {'direction': 'source_story', 'copy': 'direction', 'execution': 'copy'}[stage]
            parent_document = upstream.get((parent_stage, slot)) or upstream.get((parent_stage, 'A'))
            if isinstance(parent_document, dict) and parent_document.get('workflow_rejection'):
                document['workflow_rejection'] = {'stage': stage, 'reason': 'REDACTED_216', 'upstream_stage': parent_stage}
            if not document.get('workflow_rejection'):
                bind_stage_inputs(package_root, stage, document, slot, expected=expected, upstream_documents=upstream)
            if stage in {'copy', 'execution'}:
                if original_visual != document.get('visual_program', {}):
                    raise StageContractError('REDACTED_217')
                after_audio = _media_structure(document.get('audio_program', document.get('resolved_voice_sequence', [])))
                if original_audio != after_audio:
                    raise StageContractError('REDACTED_218')
            documents[path] = document
            upstream[stage, slot] = document
            if references_event and (not role_changed):
                affected[stage].append(slot)
    if draft is not None:
        for slot, document in draft['artifacts'].items():
            if operation_scope and str(slot).strip().upper() not in operation_scope:
                continue
            references_event = _references_event(document, event_id)
            if role_changed:
                document['workflow_rejection'] = {'stage': 'copy', 'reason': 'REDACTED_219', 'upstream_stage': 'direction'}
            elif references_event:
                original_media = _media_structure(document.get('resolved_voice_sequence', []))
                dependencies = _refresh_event_text_mapping(document, event_id=event_id, old_text=old_text, new_text=new_text, character_start=character_start, character_end=character_end, replacement_length=len(corrected_text))
                document = _replace_referenced_transcript_text(document, event_id=event_id, old_text=old_text, new_text=new_text, character_start=character_start, character_end=character_end, corrected_text=corrected_text)
                if dependencies:
                    document['workflow_rejection'] = {'stage': 'copy', 'reason': 'REDACTED_220', 'transcription_correction_dependencies': dependencies}
                if original_media != _media_structure(document.get('resolved_voice_sequence', [])):
                    raise StageContractError('REDACTED_221')
            parent_document = upstream.get(('direction', slot), {})
            if parent_document.get('workflow_rejection'):
                document['workflow_rejection'] = {'stage': 'copy', 'reason': 'REDACTED_222', 'upstream_stage': 'direction'}
            expected = stage_input_identities(package_root, 'copy', slot, consumer_document=document, upstream_documents=upstream)
            if not document.get('workflow_rejection'):
                bind_stage_inputs(package_root, 'copy', document, slot, expected=expected, upstream_documents=upstream)
            draft['artifacts'][slot] = document
            draft['workflow_inputs'][slot] = expected
            if references_event or role_changed:
                affected['copy_draft'].append(slot)
        documents[draft_path] = draft
    affected_slots = sorted(set(affected['copy']) | set(affected['execution']))
    superseded: dict[str, Any] = {'superseded': [], 'preserved_visual_qa': True}

    def finalize_state() -> None:
        nonlocal superseded
        if role_changed or authorization.get('take_status'):
            validate_material_source(package_root, materials_path, require_speech_story_contract=True)
        if affected_slots:
            superseded = mark_text_correction_exports_superseded(package_root, slots=affected_slots, event_id=event_id, authorization_id=str(authorization.get('authorization_id', '')))
    write_json_batch(documents, allowed_root=package_root, after_write=finalize_state)
    try:
        from scripts.aheng_speech_events import record_dialect_correction
    except ImportError:
        from aheng_speech_events import record_dialect_correction
    try:
        dialect_learning = record_dialect_correction(package_root, before, authorization, new_text)
    except (OSError, ValueError) as exc:
        dialect_learning = {'status': 'failed', 'error': str(exc), 'model_weights_updated': False}
    return {'ok': True, 'operation': 'transcription_correction', 'dialect_learning': dialect_learning, 'event_id': event_id, 'old_text_version': original_text_version, 'new_text': new_text, 'corrected_speech_role': corrected_speech_role or None, 'affected': affected, 'old_exports': superseded, 'model_call_count': 0, 'asr_call_count': 0, 'frame_decode_count': 0, 'preserved': ['source_media', 'raw_fun_asr', 'audio_ranges', 'pause_cuts', 'visual_program']}

def main(argv: list[str] | None=None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments and arguments[0] == 'REDACTED_223':
        try:
            from scripts.aheng_show_highlights import main as show_highlights_main
        except ModuleNotFoundError as exc:
            if exc.name != 'scripts':
                raise
            from aheng_show_highlights import main as show_highlights_main
        return show_highlights_main(arguments[1:])
    parser = argparse.ArgumentParser(description='REDACTED_224', epilog='REDACTED_225')
    parser.add_argument('command', choices=('inspect', 'run', 'start', 'continue', 'modify', 'reject', 'REDACTED_226', 'REDACTED_116', 'REDACTED_227', 'REDACTED_199', 'REDACTED_228', 'REDACTED_229', 'REDACTED_230', 'REDACTED_231'))
    parser.add_argument('REDACTED_72', required=True)
    parser.add_argument('REDACTED_73')
    parser.add_argument('REDACTED_95', action='append', default=[])
    parser.add_argument('REDACTED_232', choices=(AUTO_RESUME, *AUTHORING_PHASES), default=AUTO_RESUME, help='REDACTED_233')
    parser.add_argument('REDACTED_234', choices=WORKFLOW_STAGES)
    parser.add_argument('REDACTED_235', default='', help='REDACTED_236')
    parser.add_argument('REDACTED_237', action='append', default=[], help='REDACTED_238')
    parser.add_argument('REDACTED_239', action='store_true', help='REDACTED_240')
    parser.add_argument('REDACTED_241', action='append', default=[], help='REDACTED_242')
    parser.add_argument('REDACTED_243', action='append', default=[], help='REDACTED_244')
    parser.add_argument('REDACTED_245', action='append', default=[], help='REDACTED_246')
    parser.add_argument('REDACTED_247')
    parser.add_argument('REDACTED_248')
    parser.add_argument('REDACTED_249', help='REDACTED_250')
    parser.add_argument('REDACTED_251', help='REDACTED_252')
    parser.add_argument('REDACTED_253', help='REDACTED_254')
    parser.add_argument('REDACTED_76')
    parser.add_argument('REDACTED_74', type=int, default=1200)
    parser.add_argument('REDACTED_100', default='')
    parser.add_argument('REDACTED_255', default='', help='REDACTED_256')
    parser.add_argument('REDACTED_257', default='', help='REDACTED_258')
    parser.add_argument('REDACTED_259', default='', help='REDACTED_260')
    parser.add_argument('REDACTED_261', action='append', default=[], help='REDACTED_262')
    parser.add_argument('REDACTED_263', action='append', default=[], help='REDACTED_264')
    parser.add_argument('REDACTED_265', action='append', default=[], help='REDACTED_266')
    parser.add_argument('REDACTED_267', action='store_true', help='REDACTED_268')
    parser.add_argument('REDACTED_269', action='append', default=[], help='REDACTED_270')
    parser.add_argument('REDACTED_271', action='append', default=[], help='REDACTED_272')
    parser.add_argument('REDACTED_273', action='append', default=[], help='REDACTED_274')
    parser.add_argument('REDACTED_275', action='append', default=[], help='REDACTED_276')
    parser.add_argument('REDACTED_277', action='append', default=[], help='REDACTED_278')
    parser.add_argument('REDACTED_279', action='append', default=[], help='REDACTED_280')
    parser.add_argument('REDACTED_281', choices=['video_transcript', 'post_caption'], default='video_transcript', help='REDACTED_282')
    parser.add_argument('REDACTED_283', action='append', default=[], help='REDACTED_284')
    parser.add_argument('REDACTED_285', action='append', default=[], help='REDACTED_286')
    parser.add_argument('REDACTED_287', default='', help='REDACTED_288')
    parser.add_argument('REDACTED_289', action='append', default=[], help='REDACTED_290')
    parser.add_argument('REDACTED_291', help='REDACTED_292')
    parser.add_argument('REDACTED_293', default='', help='REDACTED_294')
    parser.add_argument('REDACTED_295', choices=('auto', 'full_dialogue', 'fact_source', 'reuse_only', 'visual_only'), default='auto')
    parser.add_argument('REDACTED_296')
    parser.add_argument('REDACTED_297', default='', help='REDACTED_298')
    parser.add_argument('REDACTED_299', action='store_true', help='REDACTED_300')
    parser.add_argument('REDACTED_301', action='store_true', help='REDACTED_302')
    parser.add_argument('REDACTED_303', action='append', default=[], help='REDACTED_304')
    parser.add_argument('REDACTED_305')
    parser.add_argument('REDACTED_306', action='append', default=[])
    parser.add_argument('REDACTED_307', action='append', default=[])
    parser.add_argument('REDACTED_308', action='append', default=[], help='REDACTED_309')
    parser.add_argument('REDACTED_310', action='store_true', help='REDACTED_311')
    parser.add_argument('REDACTED_312', action='append', default=[], metavar='REDACTED_313', help='REDACTED_314')
    parser.add_argument('REDACTED_315', action='store_true', help='REDACTED_316')
    parser.add_argument('REDACTED_317', action='store_true', help='REDACTED_318')
    parser.add_argument('REDACTED_319', action='append', default=[], help='REDACTED_320')
    parser.add_argument('REDACTED_321')
    parser.add_argument('REDACTED_322', type=float, help='REDACTED_323')
    parser.add_argument('REDACTED_324', type=float, help='REDACTED_325')
    parser.add_argument('REDACTED_326', default='')
    parser.add_argument('REDACTED_327', default='')
    parser.add_argument('REDACTED_328', type=int)
    parser.add_argument('REDACTED_329', type=int)
    parser.add_argument('REDACTED_330', default='')
    parser.add_argument('REDACTED_331', default='')
    parser.add_argument('REDACTED_332', choices=('story_dialogue',), default='')
    parser.add_argument('REDACTED_333', default='')
    parser.add_argument('REDACTED_334', action='store_true', help='REDACTED_335')
    parser.add_argument('REDACTED_336', type=int, default=1)
    parser.add_argument('REDACTED_337', choices=('script', 'project', 'export'), default=None)
    parser.add_argument('REDACTED_338', choices=('single_track', 'dual_track'), default=None)
    parser.add_argument('REDACTED_339', choices=('reuse_existing_visual_program', 'deterministic_quick_match'), default='deterministic_quick_match', help='REDACTED_340')
    parser.add_argument('REDACTED_341', action='store_true', help='REDACTED_342')
    parser.add_argument('REDACTED_343', choices=('tts_only', 'original_only', 'mixed_original_tts'))
    parser.add_argument('REDACTED_344', action='append', default=[], metavar='REDACTED_345', help='REDACTED_346')
    parser.add_argument('REDACTED_347', choices=('REDACTED_348', 'REDACTED_349'), help='REDACTED_350')
    parser.add_argument('REDACTED_351', action='append', default=[], help='REDACTED_352')
    parser.add_argument('REDACTED_353', choices=('visual', 'subtitle_presentation', 'copy', 'story', 'materials'), help='REDACTED_354')
    parser.add_argument('REDACTED_355', action='store_true', help='REDACTED_356')
    parser.add_argument('REDACTED_357', action='store_true', help='REDACTED_358')
    parser.add_argument('REDACTED_359', action='store_true', help='REDACTED_360')
    parser.add_argument('REDACTED_361', action='store_true', help='REDACTED_362')
    parser.add_argument('REDACTED_363', action='append', choices=['sound', 'effect', 'sticker', 'text', 'framing'], default=[], help='REDACTED_364')
    parser.add_argument('REDACTED_365', action='append', default=[], help='REDACTED_366')
    parser.add_argument('REDACTED_367', action='append', default=[], metavar='SLOT', help='REDACTED_368')
    parser.add_argument('REDACTED_369', action='append', default=[], help='REDACTED_370')
    parser.add_argument('REDACTED_371', action='store_true')
    parser.add_argument('REDACTED_372', action='store_true', help='REDACTED_373')
    parser.add_argument('REDACTED_374', action='store_true', help='REDACTED_375')
    parser.add_argument('REDACTED_99', type=int, default=0, help='REDACTED_376')
    parser.add_argument('REDACTED_377', choices=['eyewear'], default='')
    parser.add_argument('REDACTED_378', default='')
    parser.add_argument('REDACTED_379', default='')
    parser.add_argument('REDACTED_380', action='append', default=[])
    args = parser.parse_args(argv)
    if args.reference_cut_sheet and (args.command != 'modify' or args.change_kind not in {'visual', 'story'} or args.framing_only or args.color_only or args.visual_constraint or args.audio_only or args.original_delete or args.original_onset or args.editing_reference_manifest or args.color_reference_manifest or args.requested_voice_route or (args.delivery_target == 'script')):
        parser.error('REDACTED_381')
    if args.editing_reference_manifest:
        if args.command not in {'start', 'modify'}:
            parser.error('REDACTED_382')
        from scripts.reference_color import _reference
        reference, _, _ = _reference({'reference_manifest': args.editing_reference_manifest})
        if not reference.get('video_path'):
            parser.error('REDACTED_383')
    if args.color_reference_manifest:
        if args.command != 'start' and (args.command != 'modify' or args.change_kind not in {'visual', 'story'}):
            parser.error('REDACTED_384')
        from scripts.reference_color import _reference
        _reference({'reference_manifest': args.color_reference_manifest})
    args.editing_routes_by_slot = None
    if args.editing_route:
        if args.command not in {'start', 'modify'}:
            parser.error('REDACTED_385')
        if not args.instruction.strip() or not args.slot:
            parser.error('REDACTED_386')
        if args.command == 'modify' and args.change_kind != 'story':
            parser.error('REDACTED_387')
        args.editing_routes_by_slot = {}
        for value in args.editing_route:
            parts = value.split(':', 1)
            if len(parts) != 2 or not parts[0].strip():
                parser.error('REDACTED_388')
            slot, mode = (parts[0].strip().upper(), parts[1].strip())
            if slot in args.editing_routes_by_slot or mode not in {'voice_led', 'music_led'}:
                parser.error('REDACTED_389')
            args.editing_routes_by_slot[slot] = mode
    try:
        from scripts.aheng_external_reference import load_external_references
    except ImportError:
        from aheng_external_reference import load_external_references
    try:
        args.creative_reference_media, external_reference_quotes = load_external_references(args.creative_reference_video, args.creative_reference_transcript, args.creative_reference_locator, text_kind=args.creative_reference_text_kind)
    except ValueError as exc:
        parser.error(str(exc))
    if external_reference_quotes:
        if args.creative_reference_quote:
            parser.error('REDACTED_390')
        args.creative_reference_quote = external_reference_quotes
    if args.editorial_domain and args.command not in {'start', 'modify'}:
        parser.error('REDACTED_391')
    if args.framing_only and args.color_only:
        parser.error('REDACTED_392')
    if (args.framing_only or args.color_only) and (args.command != 'modify' or args.change_kind != 'visual' or args.rebuild_visuals or args.visual_constraint or args.original_onset or args.original_delete or args.requested_voice_route or args.source_voice_override or args.food_action_scene_majority or args.narration_pictures or args.media_reuse_user_quote):
        parser.error('REDACTED_393')
    if args.refresh_bgm and (args.command != 'REDACTED_116' or not args.instruction.strip() or (not args.slot)):
        parser.error('REDACTED_394')
    if args.media_reuse_user_quote and args.command not in {'start', 'modify'}:
        parser.error('REDACTED_395')
    if args.regenerate_tts and (not args.audio_only):
        parser.error('REDACTED_396')
    if args.audio_only and (args.command != 'modify' or args.change_kind != 'copy' or args.original_onset or args.original_delete or args.preserve_existing_export):
        parser.error('REDACTED_397')
    if args.original_delete and (args.command != 'modify' or args.change_kind != 'copy' or args.original_onset or (args.delivery_target == 'script')):
        parser.error('REDACTED_398')
    if args.preserve_existing_export and (args.command != 'modify' or not set(args.preserve_existing_export) <= set(args.slot) or (not args.user_message_id) or (not args.user_quote)):
        parser.error('REDACTED_399')
    if args.original_onset and (args.command != 'modify' or args.change_kind != 'copy'):
        parser.error('REDACTED_400')
    if args.reobserve_visual_source and (args.command != 'reject' or args.reject_stage != 'materials'):
        parser.error('REDACTED_401')
    if args.packaging_material_kind and (not args.packaging_only):
        parser.error('REDACTED_402')
    if args.packaging_only and (args.command != 'reject' or args.reject_stage != 'execution' or args.visual_option_id or args.visual_anchor_id or args.reobserve_visual_source):
        parser.error('REDACTED_403')
    if args.visual_span_id and (len(args.slot) != 1 or not (args.command == 'reject' and args.reject_stage == 'execution' or (args.command == 'modify' and args.change_kind == 'visual' and args.color_only))):
        parser.error('REDACTED_404')
    if args.visual_option_id and (args.command != 'reject' or args.reject_stage != 'execution' or len(args.slot) != 1 or args.visual_span_id):
        parser.error('REDACTED_405')
    if args.visual_anchor_id and (args.command != 'reject' or args.reject_stage != 'execution' or len(args.slot) != 1 or args.visual_span_id or args.visual_option_id):
        parser.error('REDACTED_406')
    if args.register_only:
        if args.command not in {'start', 'modify', 'REDACTED_226', 'REDACTED_116'}:
            parser.error('REDACTED_407')
        persist_materials_speech_need = args.command == 'modify' and args.change_kind == 'materials' and (args.materials_speech_need != 'auto')
        if args.material_object_id or args.material_revision_note or (args.materials_speech_need != 'auto' and (not persist_materials_speech_need)):
            parser.error('REDACTED_408')
    if bool(args.user_message_id) != bool(args.user_quote) or len(args.user_message_id) != len(args.user_quote):
        parser.error('REDACTED_409')
    if args.confirmed_proposal_quote and args.command not in {'start', 'modify'}:
        parser.error('REDACTED_410')
    if (args.user_message_id or args.user_quote) and args.command not in {'start', 'modify', 'REDACTED_226', 'REDACTED_116', 'reject'}:
        parser.error('REDACTED_411')
    if args.command == 'reject' and (args.user_message_id or args.user_quote) and (not args.visual_anchor_id):
        parser.error('REDACTED_412')
    if args.creative_user_quote:
        if args.command not in {'start', 'modify'}:
            parser.error('REDACTED_413')
        if args.command == 'modify' and args.change_kind not in {'copy', 'story', 'materials'}:
            parser.error('REDACTED_414')
        creative_requirement_from_quotes(args.instruction, args.creative_user_quote)
    if args.creative_reference_quote:
        if args.command not in {'start', 'modify'}:
            parser.error('REDACTED_415')
        if args.command == 'modify' and args.change_kind not in {'copy', 'story'}:
            parser.error('REDACTED_416')
        creative_reference_samples_from_quotes('\n'.join(args.creative_reference_quote) if args.creative_reference_media else args.instruction, args.creative_reference_quote)
    if args.narration_pictures and (not (args.command == 'start' or (args.command == 'modify' and args.change_kind == 'visual'))):
        parser.error('REDACTED_417')
    args.visual_contract = {field: True for field in ('food_action_scene_majority', 'narration_pictures') if getattr(args, field)}
    required_original_updates = {}
    for value in args.required_original:
        slot, separator, quote = value.partition(':')
        slot, quote = (slot.strip().upper(), quote.strip())
        if not separator or not slot or (not quote):
            parser.error('REDACTED_418')
        required_original_updates.setdefault(slot, []).append(quote)
    for slot in args.clear_required_original:
        slot = slot.strip().upper()
        if slot in required_original_updates:
            parser.error('REDACTED_419')
        required_original_updates[slot] = []
    args.required_original_quotes = required_original_updates or None
    if args.required_original_quotes is not None:
        if not args.instruction.strip() or _is_generic_continue_instruction(args.instruction) or args.material_object_id or (args.command != 'start' and (not (args.command == 'modify' and args.change_kind == 'story'))):
            parser.error('REDACTED_420')
    override_ids_by_slot: dict[str, list[str]] = {}
    if args.source_voice_override and (not args.instruction.strip()):
        parser.error('REDACTED_421')
    for raw_override in args.source_voice_override:
        slot, separator, event_id = str(raw_override).partition(':')
        slot = slot.strip().upper()
        event_id = event_id.strip()
        if not separator or not slot or (not event_id):
            parser.error('REDACTED_422')
        override_ids_by_slot.setdefault(slot, []).append(event_id)
    args.source_voice_overrides = {slot: {'mode': 'replace_unintelligible_original_with_tts', 'user_quote': args.instruction.strip(), 'source': f'REDACTED_423{args.command}', 'source_event_ids': list(dict.fromkeys(event_ids))} for slot, event_ids in override_ids_by_slot.items()}
    if args.change_kind == 'subtitle_presentation':
        args.change_kind = 'subtitle'
    if args.presentation_only and (args.command != 'modify' or args.change_kind != 'subtitle'):
        parser.error('REDACTED_424')
    package_root, package_name = resolve_package(args.package_root, args.package_name)
    if args.command in {'inspect', 'REDACTED_227'}:
        return _dispatch_command(args, parser, package_root, package_name)
    with package_operation_lease(package_name, f'REDACTED_425{args.command}'):
        return _dispatch_command(args, parser, package_root, package_name)

def _dispatch_command(args: argparse.Namespace, parser: argparse.ArgumentParser, package_root: Path, package_name: str) -> int:
    if args.command == 'REDACTED_230':
        if not args.operation_id or len(args.slot) != 1 or args.original_speech_rate is None or (not args.instruction.strip()) or (not args.source):
            parser.error('REDACTED_426')
        try:
            from scripts.content_package_gate import register_original_speech_rate
        except ImportError:
            from content_package_gate import register_original_speech_rate
        register_original_speech_rate(package_root, operation_id=args.operation_id, slot=normalize_slots(args.slot)[0], rate=args.original_speech_rate, user_quote=args.instruction, source=args.source)
        return _emit_registered_operation(package_root, package_name, detailed_output=args.detailed_output)
    if args.command == 'REDACTED_231':
        if not args.operation_id or len(args.slot) != 1 or args.visual_playback_rate_multiplier is None or (not args.instruction.strip()) or (not args.source):
            parser.error('REDACTED_427')
        try:
            from scripts.content_package_gate import register_visual_playback_rate_multiplier
        except ImportError:
            from content_package_gate import register_visual_playback_rate_multiplier
        register_visual_playback_rate_multiplier(package_root, operation_id=args.operation_id, slot=normalize_slots(args.slot)[0], multiplier=args.visual_playback_rate_multiplier, user_quote=args.instruction, source=args.source)
        return _emit_registered_operation(package_root, package_name, detailed_output=args.detailed_output)
    if args.command == 'REDACTED_229':
        if not args.restore_operation_id or not args.reason or (not args.source):
            parser.error('REDACTED_428')
        switch_registered_operation(package_root, operation_id=args.restore_operation_id, reason=args.reason, source=args.source, readback_path=args.operation_readback)
        return _emit_registered_operation(package_root, package_name, detailed_output=args.detailed_output)
    if args.command == 'REDACTED_228':
        if not args.restore_operation_id or not args.reason or (not args.source):
            parser.error('REDACTED_429')
        restore_registered_operation(package_root, operation_id=args.restore_operation_id, reason=args.reason, source=args.source, direction_task_id=args.restore_direction_task_id, slots=normalize_slots(args.slot) if args.slot else [])
        return _emit_registered_operation(package_root, package_name, detailed_output=args.detailed_output)
    inspection_state: dict[str, Any] | None = None
    if args.command == 'inspect':
        try:
            inspection_state = load_state()
        except Exception:
            inspection_state = None
    saved_requirement: dict[str, Any] = {}
    try:
        saved_operation: dict[str, Any] = current_operation_for_package(package_root, state=inspection_state)
    except Exception:
        saved_operation = {}
    requirement_error: Exception | None = None
    try:
        saved_requirement = current_requirement_for_package(package_root, state=inspection_state)
    except Exception as exc:
        requirement_error = exc
        if args.command not in {'start', 'inspect', 'run', 'REDACTED_226', 'continue', 'modify', 'REDACTED_227'}:
            raise
    saved_scope = saved_requirement.get('scope_slots', [])
    requested_delivery_target = 'export' if args.finish_delivery else args.delivery_target
    if args.reference_footage_quick_cut:
        if args.command != 'start':
            parser.error('REDACTED_430')
        if args.editing_reference_manifest:
            parser.error('REDACTED_431')
        args.visual_layout = args.visual_layout or 'single_track'
        if args.visual_layout != 'single_track':
            parser.error('REDACTED_432')
        args.requested_voice_route = args.requested_voice_route or 'tts_only'
        if args.requested_voice_route not in {'tts_only', 'original_only'}:
            parser.error('REDACTED_433')
        requested_delivery_target = requested_delivery_target or 'export'
    args.delivery_target = requested_delivery_target or (saved_operation.get('delivery_target', 'project') if args.command in {'continue', 'modify'} else 'project')
    if args.command in {'start', 'continue', 'modify'}:
        args.build_projects = args.delivery_target in {'project', 'export'}
        args.finish_delivery = args.delivery_target == 'export'
    requirement_optional = args.command in {'start', 'inspect', 'run', 'REDACTED_226', 'REDACTED_227'} or (args.command in {'continue', 'modify'} and (is_cloud_operation(saved_operation) or saved_operation.get('kind') == 'finish_delivery'))
    if requirement_error is not None and (not requirement_optional):
        raise requirement_error
    pending_operation = _pending_local_operation(package_root, package_name, saved_operation) if args.command == 'continue' and (not args.instruction.strip()) else {}
    if args.command == 'REDACTED_227':
        operation_scope = []
    elif args.command == 'REDACTED_199':
        operation_scope = normalize_slots(args.slot) if args.slot else []
    elif args.command == 'REDACTED_226':
        if not args.instruction.strip():
            parser.error('REDACTED_434')
        args.visual_layout = args.visual_layout or 'single_track'
        if args.visual_layout != 'single_track':
            parser.error('REDACTED_435')
        if args.new_slot_count != 1:
            parser.error('REDACTED_436')
        if not args.locked_copy:
            parser.error('REDACTED_437')
        try:
            args.cloud_emphasis = validate_cloud_emphasis_registration(args.cloud_emphasis)
        except StageContractError as exc:
            parser.error(str(exc))
        locked_copy = Path(args.locked_copy).expanduser().resolve()
        inferred_slot = locked_copy.stem.removesuffix('_copy').upper()
        operation_scope = normalize_slots(args.slot or [inferred_slot])
        if len(operation_scope) != 1:
            parser.error('REDACTED_438')
    elif args.command == 'start':
        operation_scope = normalize_slots(args.slot) if args.slot else resolve_dynamic_slots(package_root)
    elif args.command == 'inspect':
        operation_scope = _resolve_inspect_slots(package_root, args.slot, saved_operation, saved_scope)
    elif args.command == 'continue':
        operation_scope = resolve_dynamic_slots(package_root, args.slot, saved_slots=pending_operation.get('scope_slots', []) or saved_operation.get('scope_slots', []) or saved_scope)
    elif args.command == 'reject':
        if args.preserve_visual_source and (args.reject_stage != 'execution' or not args.visual_span_id):
            parser.error('REDACTED_439')
        operation_scope = _resolve_rejection_slots(args.slot, saved_operation, expected_operation_id=args.operation_id)
    elif args.command == 'modify' and args.change_kind != 'materials':
        operation_scope = normalize_slots(args.slot)
    else:
        operation_scope = resolve_dynamic_slots(package_root, args.slot, saved_slots=saved_scope)
    slots = operation_scope
    if args.reference_footage_quick_cut and len(slots) != 1:
        parser.error('REDACTED_440')
    args.creative_reference_selection = {}
    if args.creative_facts_quote:
        if args.command != 'start' and (not (args.command == 'modify' and args.change_kind in {'copy', 'story'})):
            parser.error('REDACTED_441')
        creative_requirement_from_quotes(args.instruction, args.creative_facts_quote)
    if args.creative_reference_id or args.creative_reference_selection_quote:
        if args.command != 'start' and (not (args.command == 'modify' and args.change_kind in {'copy', 'story'})):
            parser.error('REDACTED_442')
        try:
            from scripts.commercial_copy import validate_zigou_reference_selection
        except ImportError:
            from commercial_copy import validate_zigou_reference_selection
        args.creative_reference_selection = validate_zigou_reference_selection(args.instruction, {'sample_ids': args.creative_reference_id, 'user_quote': args.creative_reference_selection_quote})
    if args.command == 'REDACTED_227':
        materials_path = package_root / 'REDACTED_17' / 'materials.json'
        materials = load_json(materials_path) if materials_path.is_file() else {}
        result = query_saved_speech_event(package_root, materials, event_id=args.event_id, text=args.query_text)
    elif args.command == 'REDACTED_199':
        if args.character_start is None or args.character_end is None:
            parser.error('REDACTED_443')
        authorization = saved_operation.get('user_confirmations', {}).get(args.authorization_id)
        if not isinstance(authorization, dict):
            parser.error('REDACTED_444')
        result = submit_transcription_correction(package_root, package_name, event_id=args.event_id, character_start=args.character_start, character_end=args.character_end, original_text_version=args.original_text_version, corrected_text=args.corrected_text, authorization=authorization, corrected_speech_role=args.corrected_speech_role)
    elif args.command == 'REDACTED_226':
        ensure_package_registered(package_root, package_name, 1)
        try:
            from scripts.aheng_execution import assess_cloud_cut_applicability
        except ImportError:
            from aheng_execution import assess_cloud_cut_applicability
        target_slot = slots[0]
        operation_id = str(args.operation_id or uuid.uuid4())
        preflight_cloud_cut_target(package_root, requested_slot=target_slot, operation_id=operation_id, replace_existing_plan=args.replace_existing_plan, allow_unaccepted_replacement=args.replace_existing_plan)
        locked_copy = Path(str(args.locked_copy)).expanduser().resolve()
        formal_copy = (package_root / 'REDACTED_18' / f'{target_slot}_copy.json').resolve()
        locked_script_identity = None
        if locked_copy != formal_copy:
            if args.requested_voice_route != 'tts_only':
                parser.error('REDACTED_445')
            try:
                from scripts.aheng_copy import prepare_locked_script, _file_state
            except ImportError:
                from aheng_copy import prepare_locked_script, _file_state
            _document, locked_script_identity = prepare_locked_script(package_root, target_slot, locked_copy, replace_existing=args.replace_existing_plan)
            if saved_operation.get('operation_id') != operation_id:
                try:
                    from scripts.content_package_gate import validate_locked_script_authorization
                except ImportError:
                    from content_package_gate import validate_locked_script_authorization
                validate_locked_script_authorization(locked_script_identity, args.instruction, args.locked_script_user_quote)
            applicability = {'ok': True, 'code': 'locked_script_preflight_passed', 'locked_copy_identity': _file_state(formal_copy) if formal_copy.is_file() else {}}
        else:
            applicability = assess_cloud_cut_applicability(package_root, target_slot, locked_copy, cover_source_slot=args.cover_source_slot, requested_voice_route=args.requested_voice_route)
        if not applicability.get('ok'):
            result = dict(applicability)
        else:
            record = _registered_package_record(package_root, package_name)
            known_slots = {str(value).strip().upper() for value in [*((record or {}).get('required_slots') or []), *((record or {}).get('extra_slots') or [])] if str(value).strip()}
            replacing_rendered_slot = bool(args.replace_existing_plan and isinstance(record, dict) and (str(record.get('stage', '')) != 'editing' or target_slot in _registered_export_slots(record.get('evidence', {}).get('exports', {}))) and (target_slot in known_slots or (package_root / 'REDACTED_22' / f'{target_slot}REDACTED_21').is_file()))
            if replacing_rendered_slot:
                reopen_for_modification(package_root, package_name, [target_slot], args.instruction.strip() or 'REDACTED_446', source='REDACTED_447')
            operation = reserve_cloud_cut_operation(package_root, operation_id=operation_id, user_quote=args.instruction.strip(), source='REDACTED_447', locked_copy_identity=applicability['locked_copy_identity'], locked_script_identity=locked_script_identity, locked_script_user_quote=args.locked_script_user_quote, existing_tts_identity=[{'path': str(Path(value).expanduser().resolve()), 'bytes': Path(value).expanduser().resolve().stat().st_size, 'modified_ns': Path(value).expanduser().resolve().stat().st_mtime_ns} for value in args.existing_tts], delivery_target=args.delivery_target, visual_layout=args.visual_layout, visual_method=args.cloud_visual_method, replace_existing_plan=args.replace_existing_plan, requested_slot=target_slot, excluded_predecessor_slots=args.exclude_predecessor_slot, visual_constraints=args.visual_constraint, cover_source_slot=args.cover_source_slot, requested_voice_route=args.requested_voice_route, requested_tts_voice=args.requested_tts_voice, execution_config={'model': args.model, 'timeout_seconds': args.timeout_seconds, 'max_parallel_builds': args.max_parallel_builds, 'cloud_emphasis': list(args.cloud_emphasis)}, user_message_ids=args.user_message_id, user_quotes=args.user_quote)
            if args.register_only:
                return _emit_registered_operation(package_root, package_name, detailed_output=args.detailed_output)
            result = continue_registered_operation(package_root, package_name, operation)
        result['entry'] = 'REDACTED_226'
        result['REDACTED_448'] = applicability
    elif args.command == 'REDACTED_116':
        if not args.instruction.strip():
            parser.error('REDACTED_449')
        if not args.slot:
            slots = normalize_slots(saved_operation.get('scope_slots', []) or saved_scope)
        finish_operation = record_finish_delivery_operation(package_root, scope_slots=slots, user_quote=args.instruction.strip(), source='REDACTED_450', visual_layout=args.visual_layout, refresh_bgm=args.refresh_bgm, user_message_ids=args.user_message_id, user_quotes=args.user_quote)
        if args.register_only:
            return _emit_registered_operation(package_root, package_name, detailed_output=args.detailed_output)
        try:
            result = continue_registered_operation(package_root, package_name, finish_operation, max_parallel_builds=args.max_parallel_builds)
        except Exception as exc:
            record = _registered_package_record(package_root, package_name)
            project_rows: dict[str, Any] = {}
            if isinstance(record, dict):
                try:
                    from scripts.content_package_gate import _verified_registered_project
                except ImportError:
                    from content_package_gate import _verified_registered_project
                for slot in slots:
                    try:
                        project_rows[slot] = _verified_registered_project(record, slot)
                    except Exception:
                        project_rows = {}
                        break
            if not project_rows:
                raise
            result = _delivery_failure_result(package_root, package_name, slots, exc)
            result['projects'] = project_rows
        result['entry'] = 'REDACTED_116'
        result['operation'] = finish_operation
    elif args.command in {'start', 'continue'}:
        registration = ensure_package_registered(package_root, package_name, max(1, len(slots)))
        if args.command == 'continue' and saved_operation.get('kind') in {'full_production', 'cloud_cut_tts', 'finish_delivery', 'visual', 'subtitle', 'story', 'copy', 'materials', 'story_preview'} and (not args.material_object_id):
            result = continue_registered_operation(package_root, package_name, saved_operation, model=args.model, timeout_seconds=args.timeout_seconds, max_parallel_builds=args.max_parallel_builds, requested_delivery_target=requested_delivery_target, cloud_emphasis=args.cloud_emphasis, requested_slots=operation_scope)
            result['registration'] = registration
            _emit_cli_result(result, package_root=package_root, detailed_output=args.detailed_output)
            return 0 if result.get('ok', result.get('mechanically_ready', True)) else 2
        if args.command == 'start' and args.instruction.strip() and (not args.material_object_id) and (not _is_generic_continue_instruction(args.instruction)):
            registered_requirement = record_current_requirement(package_root, args.instruction, source=f'REDACTED_423{args.command}', creative_user_quotes=args.creative_user_quote, creative_reference_quotes=args.creative_reference_quote, creative_reference_media=args.creative_reference_media, creative_reference_selection=args.creative_reference_selection, creative_facts_quotes=args.creative_facts_quote, scope_slots=slots, change_kind='production', production_profile=REFERENCE_FOOTAGE_QUICK_CUT_PROFILE if args.reference_footage_quick_cut else '', visual_constraints=args.visual_constraint, media_reuse_user_quote=args.media_reuse_user_quote, delivery_target='export' if args.finish_delivery else args.delivery_target, visual_layout=args.visual_layout, requested_voice_route=args.requested_voice_route, editing_routes_by_slot=args.editing_routes_by_slot, requested_tts_voice=args.requested_tts_voice, visual_contract=args.visual_contract, source_voice_overrides=args.source_voice_overrides, required_original_quotes=args.required_original_quotes, execution_config={'model': args.model, 'timeout_seconds': args.timeout_seconds, 'max_parallel_builds': args.max_parallel_builds, **({'color_reference_manifest': args.color_reference_manifest} if args.color_reference_manifest else {}), **({'editing_reference_manifest': args.editing_reference_manifest} if args.editing_reference_manifest else {})}, user_message_ids=args.user_message_id, user_quotes=args.user_quote, confirmed_proposal_quotes=args.confirmed_proposal_quote, editorial_domain=args.editorial_domain, observed_store_name=args.observed_store_name, store_name_reference=args.store_name_reference, excluded_visual_sources=args.exclude_visual_source)
        else:
            registered_requirement = current_requirement_for_package(package_root)
        if args.register_only:
            return _emit_registered_operation(package_root, package_name, detailed_output=args.detailed_output)
        if args.reference_footage_quick_cut:
            result = continue_registered_operation(package_root, package_name, current_operation_for_package(package_root), model=args.model, timeout_seconds=args.timeout_seconds, max_parallel_builds=args.max_parallel_builds, requested_delivery_target=args.delivery_target)
            result.update(entry='start_reference_footage_quick_cut', registration=registration)
            _emit_cli_result(result, package_root=package_root, detailed_output=args.detailed_output)
            return 0 if result.get('ok', result.get('mechanically_ready', True)) else 2
        registered_task_id = str(registered_requirement.get('direction_task_id', '')).strip()
        formal_direction_matches = bool(registered_task_id)
        for slot in slots:
            story_path = package_root / 'REDACTED_17' / f'{slot}_story.json'
            if not story_path.is_file():
                formal_direction_matches = False
                break
            try:
                formal_task_id = str(load_json(story_path).get('direction_task_id', '')).strip()
            except (OSError, ValueError, AttributeError):
                formal_direction_matches = False
                break
            if formal_task_id != registered_task_id:
                formal_direction_matches = False
                break
        if pending_operation.get('kind') == 'visual':
            resume_from = str(pending_operation.get('resume_from'))
        elif args.command == 'start' and (not formal_direction_matches):
            resume_from = 'direction'
        else:
            resume_from = AUTO_RESUME
        operation_instruction = str(pending_operation.get('user_text', pending_operation.get('instruction', ''))) if pending_operation else args.instruction if args.command == 'start' and (not _is_generic_continue_instruction(args.instruction)) else ''
        if pending_operation.get('kind') == 'subtitle' and pending_operation.get('remaining_stage') == 'execution':
            result = _continue_subtitle_operation(package_root, package_name, pending_operation, model=args.model, timeout_seconds=args.timeout_seconds, max_parallel_builds=args.max_parallel_builds, build_projects=args.build_projects, finish_delivery=args.finish_delivery)
        else:
            result = run_workflow_once(package_root, package_name, slots, resume_from, args.build_projects, args.max_parallel_builds, finish_delivery=args.finish_delivery, model=args.model, timeout_seconds=args.timeout_seconds, instruction=operation_instruction, materials_revision_object_id=args.material_object_id, materials_revision_note=args.material_revision_note.strip() or args.instruction.strip(), materials_speech_need=args.materials_speech_need)
        result['entry'] = args.command
        result['registration'] = registration
        if pending_operation:
            result['continued_operation'] = {**pending_operation, 'result': {'from_stage': result.get('from_stage'), 'slots': result.get('slots', []), 'phase_runs': result.get('phase_runs', [])}}
    elif args.command == 'modify':
        if not args.color_reference_manifest:
            prior_reference = saved_operation.get('execution_config', {}).get('color_reference_manifest', '')
            if prior_reference:
                from scripts.reference_color import _reference
                _reference({'reference_manifest': prior_reference})
                args.color_reference_manifest = prior_reference
        if args.optional_original_slot and args.change_kind != 'story':
            parser.error('REDACTED_451')
        if args.rebuild_visuals and args.change_kind != 'visual':
            parser.error('REDACTED_452')
        if not args.change_kind:
            parser.error('REDACTED_453')
        if args.change_kind != 'materials' and (not args.slot):
            parser.error('REDACTED_454')
        if not args.instruction.strip():
            parser.error('REDACTED_455')
        creative_requirement_from_quotes(args.instruction, args.creative_user_quote)
        ensure_package_registered(package_root, package_name, max(1, len(slots)))
        previous_layout = visual_layout_for_slots(package_root, slots)
        modification_layout = args.visual_layout or previous_layout
        if modification_layout != previous_layout and (not (args.change_kind == 'visual' and args.rebuild_visuals and (not args.framing_only))):
            raise StageContractError('REDACTED_456')
        cloud_modification = is_cloud_operation(saved_operation) and (not (args.rebuild_visuals or args.reference_cut_sheet))
        if cloud_modification and len(slots) != 1 and (not args.color_only):
            raise StageContractError('REDACTED_457')
        if cloud_modification and args.change_kind == 'copy' and args.audio_only:
            if args.creative_user_quote or args.creative_reference_quote or args.creative_reference_selection or args.creative_facts_quote or args.source_voice_overrides or (args.requested_voice_route not in (None, '', 'tts_only')):
                raise StageContractError('REDACTED_458')
            try:
                from scripts.aheng_copy import prepare_locked_audio_cleanup
                from scripts.content_package_gate import register_cloud_audio_cleanup
            except ImportError:
                from aheng_copy import prepare_locked_audio_cleanup
                from content_package_gate import register_cloud_audio_cleanup
            if saved_operation.get('audio_cleanup_rework', {}).get('state') == 'pending' and saved_operation.get('audio_cleanup_rework', {}).get('user_quote') == args.instruction.strip() and (saved_operation.get('scope_slots') == slots) and (not args.regenerate_tts or set(args.regenerate_tts) == {f"{row['slot']}:{row['node']}" for row in saved_operation.get('audio_cleanup_rework', {}).get('binding', {}).get('regeneration', {}).get('targets', [])}):
                binding = saved_operation['audio_cleanup_rework']['binding']
            else:
                binding = prepare_locked_audio_cleanup(package_root, saved_operation, slots, regenerate_tts=args.regenerate_tts, user_text=args.instruction)
                reopen_for_modification(package_root, package_name, slots, args.instruction)
                if any((stage_path(package_root, 'execution', slot).is_file() for slot in slots)):
                    reject_stage(package_root, 'execution', slots, reason=args.instruction, source='REDACTED_459', operation_id=saved_operation['operation_id'])
            registered = register_cloud_audio_cleanup(package_root, binding=binding, user_quote=args.instruction, source='REDACTED_459', delivery_target=args.delivery_target)
            if args.register_only:
                return _emit_registered_operation(package_root, package_name, detailed_output=args.detailed_output)
            result = continue_registered_operation(package_root, package_name, registered)
            _emit_cli_result(result, package_root=package_root, detailed_output=args.detailed_output)
            return 0 if result.get('ok') else 2
        if cloud_modification and args.change_kind not in {'visual', 'subtitle'} and (not (args.change_kind in {'story', 'copy'} and (args.delivery_target == 'script' or (is_reference_footage_quick_cut(saved_operation) and args.delivery_target in {'project', 'export'})))):
            raise StageContractError('REDACTED_460')
        if cloud_modification and args.change_kind == 'visual' and (not (args.framing_only or args.color_only)):
            if not args.visual_constraint or any((value.partition(':')[0] not in {'exclude_source', 'exclude_candidate', 'exclude_content_focus', 'require_content_focus', 'prefer_source_at_us', 'trim_tts_pickup', 'full_showcase', 'spoken_lead', 'sentence_accents', 'remove_source_subtitles', 'reframe_candidate_region'} or (value.partition(':')[0] == 'exclude_content_focus' and value.partition(':')[2] != 'person_or_face') or (value.partition(':')[0] == 'require_content_focus' and value.partition(':')[2] != 'food_or_preparation_action') or (value.partition(':')[0] == 'remove_source_subtitles' and value.partition(':')[2] != 'inpaint_proxies') or (value.partition(':')[0] == 'reframe_candidate_region' and len(value.split(':')) != 6) or (not value.partition(':')[2].strip()) for value in args.visual_constraint)):
                raise StageContractError('REDACTED_461')
        same_modification = same_requirement_operation(saved_operation, args.instruction, args.change_kind, slots, media_reuse_user_quote=args.media_reuse_user_quote, visual_layout=modification_layout, requested_voice_route=args.requested_voice_route, visual_contract=args.visual_contract, source_voice_overrides=args.source_voice_overrides, required_original_quotes=args.required_original_quotes, creative_user_quotes=args.creative_user_quote, creative_reference_quotes=args.creative_reference_quote) and (not (args.change_kind == 'story' and _current_direction_result_rejected(package_root)))
        saved_onsets = saved_operation.get('revision_context', {}).get('original_onsets', {})
        saved_deletions = saved_operation.get('revision_context', {}).get('original_deletions', {})
        same_modification = same_modification and set(args.optional_original_slot) == set(saved_operation.get('optional_original_slots', []))
        same_modification = same_modification and saved_operation.get('creative_reference_selection', {}) == args.creative_reference_selection
        if args.editing_routes_by_slot is not None:
            same_modification = same_modification and saved_operation.get('editing_routes_by_slot', {}) == args.editing_routes_by_slot
        same_modification = same_modification and (not args.creative_facts_quote or saved_operation.get('creative_facts_quotes', []) == args.creative_facts_quote)
        if args.change_kind == 'visual':
            saved_constraints = set(saved_operation.get('visual_constraints', [])) | set(saved_operation.get('revision_context', {}).get('visual_constraints', []))
            same_modification = same_modification and set(args.visual_constraint).issubset(saved_constraints)
        if not args.editing_reference_manifest:
            args.editing_reference_manifest = saved_operation.get('execution_config', {}).get('editing_reference_manifest', '')
        same_modification = same_modification and args.editing_reference_manifest == str(saved_operation.get('execution_config', {}).get('editing_reference_manifest', ''))
        same_modification = same_modification and args.color_reference_manifest == str(saved_operation.get('execution_config', {}).get('color_reference_manifest', ''))
        same_modification = same_modification and args.original_onset == saved_onsets.get('targets', [])
        same_modification = same_modification and args.original_delete == saved_deletions.get('targets', [])
        same_modification = same_modification and sorted(set(args.preserve_existing_export)) == saved_operation.get('revision_context', {}).get('preserve_existing_export', [])
        same_modification = same_modification and bool(args.rebuild_visuals) == bool(saved_operation.get('revision_context', {}).get('rebuild_visuals'))
        same_modification = same_modification and bool(args.framing_only) == bool(saved_operation.get('revision_context', {}).get('framing_only'))
        same_modification = same_modification and bool(args.color_only) == bool(saved_operation.get('revision_context', {}).get('color_only'))
        if args.color_only:
            saved_color_spans = saved_operation.get('revision_context', {}).get('color_span_ids_by_slot', {})
            if args.visual_span_id:
                same_modification = same_modification and set(args.visual_span_id) == set(saved_color_spans.get(slots[0], []))
            else:
                same_modification = same_modification and all((set(saved_color_spans.get(slot, [])) == {span['visual_span_id'] for span in read_json(stage_path(package_root, 'execution', slot))['visual_program']['spans']} for slot in slots))
        if args.change_kind == 'materials':
            same_modification = same_modification and args.materials_speech_need == str(saved_operation.get('revision_context', {}).get('materials_speech_need', 'auto'))
        prepared_subtitles: dict[str, Any] | None = None
        visual_revision_context: dict[str, Any] | None = None
        reopened: dict[str, Any] = {'reopened': False, 'reason': 'same_operation'}
        baselines: list[str] = []
        rejected: list[str] = []
        reject_slots = slots
        next_operation_id = uuid.uuid4().hex if not same_modification else ''
        if args.reference_cut_sheet:
            from scripts.aheng_reference_cut import capture_sheet, digest
            saved_sheet = saved_operation.get('revision_context', {}).get('reference_sheet', {})
            same_modification = same_modification and saved_sheet.get('sha256') == digest(args.reference_cut_sheet)
            sheet = saved_sheet if same_modification else capture_sheet(package_root, slots, args.reference_cut_sheet, args.change_kind, args.editing_routes_by_slot, args.rebuild_visuals)
        elif saved_operation.get('revision_context', {}).get('reference_sheet'):
            same_modification = False
        if not same_modification and (not next_operation_id):
            next_operation_id = uuid.uuid4().hex
        if args.audio_only and same_modification:
            visual_revision_context = copy.deepcopy(saved_operation.get('revision_context', {}))
            revision = visual_revision_context.get('copy_rework')
            if not isinstance(revision, dict):
                raise StageContractError('REDACTED_462')
            visual_revision_context['copy_rework'] = configure_audio_copy_revision(revision, args.regenerate_tts)
            next_operation_id = str(saved_operation['operation_id'])
        if not same_modification:
            if saved_onsets and (not args.original_onset):
                visual_revision_context = {}
            if args.original_delete:
                visual_revision_context = {'original_deletions': prepare_original_deletion_modification(package_root, package_name, slots, next_operation_id, args.original_delete, args.instruction)}
            elif args.original_onset:
                onset_revision = prepare_original_onset_modification(package_root, package_name, slots, args.original_onset, args.instruction)
                visual_revision_context = {'original_onsets': onset_revision}
                reject_slots = sorted({row['slot'] for row in onset_revision['changes']})
            elif args.change_kind == 'subtitle':
                prepared_subtitles = prepare_subtitle_modification(package_root, package_name, slots, args.instruction, presentation_only=args.presentation_only)
                if args.presentation_only:
                    visual_revision_context = {'presentation_only': True}
            elif args.change_kind == 'copy':
                visual_revision_context = {'copy_rework': prepare_copy_revision(package_root, package_name, slots, next_operation_id, args.instruction, creative_user_quotes=args.creative_user_quote, creative_reference_quotes=args.creative_reference_quote, creative_reference_selection=args.creative_reference_selection, creative_facts_quotes=args.creative_facts_quote or saved_requirement.get('creative_facts_quotes', []), audio_only=args.audio_only, regenerate_tts=args.regenerate_tts)}
            elif args.change_kind == 'visual':
                if args.color_only:
                    from scripts.aheng_color_revision import capture_color_revision
                    visual_revision_context = capture_color_revision(package_root, slots, args.visual_span_id)
                elif args.framing_only:
                    try:
                        from scripts.aheng_framing_revision import capture_framing_revision
                    except ImportError:
                        from aheng_framing_revision import capture_framing_revision
                    visual_revision_context = capture_framing_revision(package_root, slots)
                else:
                    visual_revision_context = {'rebuild_visuals': True} if args.rebuild_visuals else _capture_visual_rework_baseline(package_root, slots)
                if args.visual_constraint and (not (args.framing_only or args.color_only)):
                    visual_revision_context['visual_constraints'] = list(args.visual_constraint)
            elif args.change_kind == 'materials':
                visual_revision_context = {'materials_speech_need': args.materials_speech_need}
            if args.reference_cut_sheet:
                visual_revision_context = dict(visual_revision_context or {}, reference_sheet=sheet)
            if args.preserve_existing_export:
                visual_revision_context = dict(visual_revision_context or {})
                visual_revision_context['preserve_existing_export'] = sorted(set(args.preserve_existing_export))
            reopened = reopen_for_modification(package_root, package_name, reject_slots, args.instruction, preserve_unregistered_slots=args.preserve_existing_export, user_message_ids=args.user_message_id, user_quotes=args.user_quote)
            stage_by_kind = {'visual': 'execution', 'subtitle': 'copy', 'copy': 'copy', 'story': 'direction', 'materials': 'materials'}
            reject_target = 'copy' if args.original_onset else stage_by_kind[args.change_kind]
            if args.change_kind == 'subtitle':
                baselines = _capture_subtitle_rework_baselines(package_root, slots, args.instruction, 'REDACTED_43')
            existing_reject_slots = [slot for slot in reject_slots if stage_path(package_root, reject_target, slot).is_file()]
            rejected = reject_stage(package_root, reject_target, existing_reject_slots, reason=args.instruction, source='REDACTED_43', operation_id=next_operation_id) if existing_reject_slots and (not (args.framing_only or args.color_only)) else []
        record_current_requirement(package_root, args.instruction, source='REDACTED_43', creative_user_quotes=args.creative_user_quote, creative_reference_quotes=args.creative_reference_quote, creative_reference_media=args.creative_reference_media, creative_reference_selection=args.creative_reference_selection, creative_facts_quotes=args.creative_facts_quote, scope_slots=slots, change_kind=args.change_kind, media_reuse_user_quote=args.media_reuse_user_quote, delivery_target=args.delivery_target, visual_layout=modification_layout, requested_voice_route=args.requested_voice_route, editing_routes_by_slot=args.editing_routes_by_slot, requested_tts_voice=args.requested_tts_voice, visual_contract=args.visual_contract, source_voice_overrides=args.source_voice_overrides, required_original_quotes=args.required_original_quotes, execution_config={'model': args.model, 'timeout_seconds': args.timeout_seconds, 'max_parallel_builds': args.max_parallel_builds, **({'color_reference_manifest': args.color_reference_manifest} if args.color_reference_manifest else {}), **({'editing_reference_manifest': args.editing_reference_manifest} if args.editing_reference_manifest else {})}, revision_context=visual_revision_context, optional_original_slots=args.optional_original_slot, operation_id=next_operation_id or None, user_message_ids=args.user_message_id, user_quotes=args.user_quote, confirmed_proposal_quotes=args.confirmed_proposal_quote, editorial_domain=args.editorial_domain, observed_store_name=args.observed_store_name, store_name_reference=args.store_name_reference, excluded_visual_sources=args.exclude_visual_source)
        if args.register_only:
            return _emit_registered_operation(package_root, package_name, detailed_output=args.detailed_output)
        if prepared_subtitles is not None:
            publish_subtitle_modification(package_root, package_name, prepared_subtitles)
        result = continue_registered_operation(package_root, package_name, current_operation_for_package(package_root), model=args.model, timeout_seconds=args.timeout_seconds, max_parallel_builds=args.max_parallel_builds, requested_delivery_target=requested_delivery_target)
        result.update(entry='continue_existing_modification' if same_modification else 'modify', change_kind=args.change_kind, reopened=reopened, rejected=rejected)
        if baselines:
            result['subtitle_baselines'] = baselines
    elif args.command == 'reject':
        if not args.reject_stage or not args.reason or (not args.source):
            parser.error('REDACTED_463')
        existing_slots = [slot for slot in slots if args.reject_stage == 'execution' or stage_path(package_root, args.reject_stage, slot).is_file() or (args.reject_stage == 'materials' and args.reobserve_visual_source and material_rejection_path(package_root).is_file())]
        outputs = reject_stage(package_root, args.reject_stage, existing_slots, reason=args.reason, source=args.source, visual_span_ids=args.visual_span_id, preserve_visual_source=args.preserve_visual_source, visual_option_ids=args.visual_option_id, visual_anchor_ids=args.visual_anchor_id, user_message_ids=args.user_message_id, user_quotes=args.user_quote, packaging_only=args.packaging_only, packaging_material_kinds=args.packaging_material_kind, visual_source_files=args.reobserve_visual_source, operation_id=str(saved_operation.get('operation_id', ''))) if existing_slots else []
        if args.reject_stage in {'source_story', 'direction'}:
            try:
                raw_rejection = _reject_uncommitted_direction_result(package_root, reason=args.reason, source=args.source)
            except StageContractError:
                if not outputs:
                    raise
            else:
                if raw_rejection not in outputs:
                    outputs.append(raw_rejection)
        if not outputs:
            raise StageContractError(f'{args.reject_stage}REDACTED_464')
        package_record = _registered_package_record(package_root, package_name)
        if isinstance(package_record, dict) and package_record.get('stage') in {'editing', 'exported', 'technical_qa_passed', 'visual_qa_passed'}:
            reopen_for_modification(package_root, package_name, slots, args.reason, source=args.source)
        result = {'ok': True, 'rejected': outputs, 'inspection': inspect_package(package_root, package_name, slots)}
    elif args.command == 'run':
        result = run_workflow_once(package_root, package_name, slots, args.from_stage, args.build_projects, args.max_parallel_builds, finish_delivery=args.finish_delivery, model=args.model, timeout_seconds=args.timeout_seconds, instruction=args.instruction, materials_revision_object_id=args.material_object_id, materials_revision_note=args.material_revision_note, materials_speech_need=args.materials_speech_need)
    else:
        result = inspect_package(package_root, package_name, slots, workflow_state=inspection_state)
    _emit_cli_result(result, package_root=package_root, detailed_output=args.detailed_output, persist_detail=args.command != 'inspect', workflow_state=inspection_state)
    return 0 if result.get('ok', result.get('mechanically_ready', True)) else 2
if __name__ == '__main__':
    raise SystemExit(main())
