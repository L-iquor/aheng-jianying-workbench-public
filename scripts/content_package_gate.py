from __future__ import annotations
import argparse
import copy
import filecmp
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Iterable, Iterator, TypeVar
from PIL import Image, UnidentifiedImageError
try:
    from scripts.aheng_outro import outro_omitted
    from scripts.aheng_user_evidence import confirmed_requirement_from_evidence, UserInstructionEvidenceError, privileged_instruction, reverify_user_instruction, verify_user_instruction
    from scripts.aheng_material_inputs import package_input_paths
    from scripts.jianying.project_control import _jianying_draft_is_open
    from scripts.aheng_visual_layout import DUAL_TRACK, SINGLE_TRACK, resolve_visual_layout
    from scripts.visual_selection_policy import SEMANTIC_UNIQUE_SOURCE, visual_contract_for_operation
except ModuleNotFoundError:
    from aheng_outro import outro_omitted
    from aheng_user_evidence import confirmed_requirement_from_evidence, UserInstructionEvidenceError, privileged_instruction, reverify_user_instruction, verify_user_instruction
    from aheng_material_inputs import package_input_paths
    from jianying.project_control import _jianying_draft_is_open
    from aheng_visual_layout import DUAL_TRACK, SINGLE_TRACK, resolve_visual_layout
    from visual_selection_policy import SEMANTIC_UNIQUE_SOURCE, visual_contract_for_operation
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
_PRODUCTION_CONFIG = WORKSPACE_ROOT / 'config' / 'aheng_controlled_production.json'
_STATE_BINDING = json.loads(_PRODUCTION_CONFIG.read_text(encoding='utf-8-sig')).get('state_binding', '.production_state.json') if _PRODUCTION_CONFIG.is_file() else '.production_state.json'
DEFAULT_STATE_PATH = (WORKSPACE_ROOT / _STATE_BINDING).resolve()
DETERMINISTIC_QUICK_CUT_PROFILE = 'deterministic_quick_cut_v1'

def editing_profile_from_requirement(requirement_text: str) -> str:
    compact = ''.join(str(requirement_text or '').split())
    if any((marker in compact for marker in ('REDACTED_1', 'REDACTED_2', 'REDACTED_3'))):
        return DETERMINISTIC_QUICK_CUT_PROFILE
    if re.search('REDACTED_4', compact):
        return DETERMINISTIC_QUICK_CUT_PROFILE
    return ''
FINAL_VIDEO_LIBRARY = Path('REDACTED_5')
IN_PROGRESS_VIDEO_LIBRARY = Path(os.environ.get('AHENG_IN_PROGRESS_VIDEO_LIBRARY', 'REDACTED_6'))
F = TypeVar('F', bound=Callable[..., Any])
STAGES = ('editing', 'exported', 'technical_qa_passed', 'visual_qa_passed', 'user_accepted', 'cloud_verified', 'archived')
CLOUD_CUT_APPENDABLE_STAGES = {'editing', 'exported', 'technical_qa_passed', 'visual_qa_passed'}
OPERATION_STAGES = {'build': {'editing'}, 'render': {'editing', 'exported'}, 'modify_output': {'editing', 'exported'}, 'review': {'exported', 'technical_qa_passed', 'visual_qa_passed', 'user_accepted', 'cloud_verified'}, 'prepare_upload': {'user_accepted', 'cloud_verified'}, 'upload': {'user_accepted', 'cloud_verified'}, 'cloud_verify': {'user_accepted', 'cloud_verified'}, 'archive': {'cloud_verified'}, 'dispatch': {'archived'}}
VISUAL_QA_CHECKS = ('continuous_playback', 'primary_voice_continuity', 'speech_boundary_integrity', 'voice_noise_control', 'speech_music_balance', 'voice_source_transitions', 'broll_ambience_intent', 'semantic_shot_checkpoints', 'color_consistency', 'subtitle_checkpoints', 'vip_template_lifecycle', 'mobile_check')
NATIVE_FINISH_CHECKS = ('configured_native_color_controls_applied', 'original_voice_intelligent_noise_reduction_applied', 'original_voice_enhancement_applied', 'project_saved_and_reregistered')
ORIGINAL_VOICE_NATIVE_FINISH_CHECKS = {'original_voice_intelligent_noise_reduction_applied', 'original_voice_enhancement_applied'}
JIANYYING_SLOT_PATTERN = 'REDACTED_7'
DEFAULT_RESTAURANT_PRODUCTION_SLOTS = 3
QUICK_TAKE_MINIMUM_EFFECTIVE_VOICE_US = 15000000
QUICK_TAKE_CONDITIONAL_SLOTS = ('C', 'D')
JIANYYING_TRANSACTION_ARTIFACTS = ('draft_info.json', 'draft_content.json', 'REDACTED_8', 'draft_meta_info.json')

class GateError(RuntimeError):
    pass

class NativeFinishRequired(GateError):
    pass

class ExportAutosaveIdentityMismatch(GateError):
    pass

class NativeMaterializationIdentityMismatch(GateError):
    pass

class PendingJointNativeFinish(GateError):

    def __init__(self, message: str, transaction_dir: Path):
        super().__init__(message)
        self.transaction_dir = transaction_dir

class RenderLaneUnavailable(GateError):

    def __init__(self, requested_package: str, owner: str, owner_pending_slots: list[str], owner_scope_slots: list[str], physical_reason: str='') -> None:
        self.requested_package = requested_package
        self.owner = owner
        self.owner_pending_slots = list(owner_pending_slots)
        self.owner_scope_slots = list(owner_scope_slots)
        self.physical_reason = physical_reason
        detail = physical_reason or f"REDACTED_9{', '.join(owner_pending_slots)}REDACTED_10{', '.join(owner_scope_slots)}"
        super().__init__(f'REDACTED_11{owner}REDACTED_12{detail}')

class OperationPaused(GateError):
    pass

def assert_operation_running(package: str | Path, operation_id: str='', *, allow_paused: bool=False) -> None:
    try:
        from scripts.aheng_code_identity import assert_bound_code_identity
    except ImportError:
        from aheng_code_identity import assert_bound_code_identity
    assert_bound_code_identity()
    operation = current_operation_for_package(package)
    if operation_id and operation.get('operation_id') != operation_id:
        raise GateError('REDACTED_13')
    if operation.get('paused') and (not allow_paused):
        raise OperationPaused('REDACTED_14')
    evidence = operation.get('user_instruction_evidence')
    if evidence or privileged_instruction(str(operation.get('user_text', ''))):
        try:
            reverify_user_instruction(str(operation.get('user_text', '')), evidence)
        except UserInstructionEvidenceError as exc:
            raise GateError('REDACTED_15') from exc
OPERATION_KINDS = {'full_production', 'cloud_cut_tts', 'finish_delivery'}
CLOUD_CUT_DELIVERY_TARGETS = {'project', 'export'}
CLOUD_CUT_VISUAL_METHODS = {'reuse_existing_visual_program', 'deterministic_quick_match'}
REFERENCE_FOOTAGE_QUICK_CUT_PROFILE = 'reference_footage_quick_cut_v1'

def _ordinary_slot_name(index: int) -> str:
    value = index + 1
    letters: list[str] = []
    while value:
        value, remainder = divmod(value - 1, 26)
        letters.append(chr(ord('A') + remainder))
    return ''.join(reversed(letters))

def _ordinary_slots_for_count(count: int) -> list[str]:
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise GateError('REDACTED_16')
    return [_ordinary_slot_name(index) for index in range(count)]

def _is_controlled_slot(slot: str) -> bool:
    return re.fullmatch(JIANYYING_SLOT_PATTERN, str(slot).strip().upper()) is not None

def _slot_sort_key(slot: str) -> tuple[int, int | str]:
    normalized = str(slot).strip().upper()
    if normalized.isalpha():
        rank = 0
        for char in normalized:
            rank = rank * 26 + ord(char) - ord('A') + 1
        return (0, rank)
    return (1, normalized)

def verify_package_identity(package_root: Path) -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    for item in package_input_paths(package_root):
        relative = item.relative_to(package_root)
        stat = item.stat()
        record: dict[str, Any] = {'path': relative.as_posix(), 'name': item.name, 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
        files.append(record)
    if not files:
        raise GateError('REDACTED_17')
    return {'root': str(package_root), 'directory_name': package_root.name, 'file_count': len(files), 'total_bytes': sum((int(item['bytes']) for item in files)), 'files': files, 'verified_at': utc_now()}

@contextmanager
def _state_write_lock(path: str | Path | None=None) -> Iterator[None]:
    target = state_path(path)
    lock_path = target.with_suffix(target.suffix + 'REDACTED_18')
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open('REDACTED_19') as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b'REDACTED')
            handle.flush()
        handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

def _serialized_state_write(function: F) -> F:

    @wraps(function)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        with _state_write_lock(kwargs.get('path')):
            return function(*args, **kwargs)
    return wrapped

def utc_now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')

def state_path(path: str | Path | None=None) -> Path:
    if path is not None and Path(path).expanduser().resolve() != DEFAULT_STATE_PATH:
        raise GateError(f'REDACTED_20{DEFAULT_STATE_PATH}')
    return DEFAULT_STATE_PATH

def load_state(path: str | Path | None=None) -> dict[str, Any]:
    target = state_path(path)
    if not target.is_file():
        raise GateError(f'REDACTED_21{target}REDACTED_22')
    try:
        data = json.loads(target.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise GateError(f'REDACTED_23{target}: {exc}') from exc
    if data.get('schema_version') != 1:
        raise GateError(f"REDACTED_24{data.get('schema_version')!r}")
    active = data.get('active')
    if active is not None and active.get('stage') not in STAGES:
        raise GateError(f"REDACTED_25{active.get('stage')!r}")
    return data

def save_state(data: dict[str, Any], path: str | Path | None=None) -> Path:
    try:
        from scripts.aheng_code_identity import assert_bound_code_identity
    except ImportError:
        from aheng_code_identity import assert_bound_code_identity
    assert_bound_code_identity()
    target = state_path(path)
    _write_json_atomic(data, target)
    return target

def _operation_binding_snapshot(package: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy({key: package.get(key) for key in ('root', 'opened_at', 'current_operation', 'production_requirement', 'current_requirement')})

def _replace_current_operation(package: dict[str, Any], operation: dict[str, Any]) -> None:
    prior_id = package.get('current_operation', {}).get('operation_id')
    if prior_id and prior_id != operation.get('operation_id'):
        package.setdefault('saved_operations', {})[prior_id] = _operation_binding_snapshot(package)
    package['current_operation'] = operation

@_serialized_state_write
def retire_feishu_completed_from_work_queue(package_names: Iterable[str], *, path: str | Path | None=None) -> dict[str, Any]:
    completed = {str(name).strip() for name in package_names if str(name).strip()}
    data = load_state(path)
    removed: list[str] = []

    def can_retire(record: dict[str, Any]) -> bool:
        evidence = record.get('evidence', {})
        appended = evidence.get('accepted_output_extension') or evidence.get('rendered_output_extension')
        return record.get('stage') != 'editing' and (not appended or record.get('stage') == 'cloud_verified')
    active = data.get('active')
    if isinstance(active, dict) and active.get('name') in completed and can_retire(active):
        _preserve_completed_registration(data, active)
        removed.append(str(active['name']))
        data['active'] = None
    suspended = data.get('suspended_packages', [])
    if isinstance(suspended, list):
        kept = []
        for item in suspended:
            if isinstance(item, dict) and item.get('name') in completed and can_retire(item):
                _preserve_completed_registration(data, item)
                removed.append(str(item['name']))
            else:
                kept.append(item)
        if kept:
            data['suspended_packages'] = kept
        else:
            data.pop('suspended_packages', None)
    if removed:
        save_state(data, path)
    return {'retired_from_work_queue': sorted(set(removed))}

@_serialized_state_write
def restore_retired_rework(package: str, operation_id: str, *, path=None) -> dict[str, Any]:
    data = load_state(path)
    live = [data.get('active'), *data.get('suspended_packages', [])]
    if any((isinstance(row, dict) and row.get('name') == package for row in live)):
        raise GateError('REDACTED_26')
    history = [row for row in data.get('package_archive_index', []) if row.get('package') == package and row.get('archive_kind') == 'completed_in_place']
    if len(history) != 1:
        raise GateError('REDACTED_27')
    record = copy.deepcopy(history[0].get('registration_snapshot', {}))
    operation = record.get('current_operation', {})
    if record.get('stage') != 'editing' or not operation_id or operation.get('operation_id') != operation_id or (not operation.get('user_instruction_evidence')):
        raise GateError('REDACTED_28')
    root = Path(record['root']).resolve()
    if not root.is_dir() or any((isinstance(row, dict) and Path(str(row.get('root', ''))).resolve() == root for row in live)):
        raise GateError('REDACTED_29')
    data.setdefault('suspended_packages', []).append(record)
    save_state(data, path)
    return {'package': package, 'operation_id': operation_id, 'restored': True}

def _preserve_completed_registration(data: dict[str, Any], record: dict[str, Any]) -> None:
    index = data.setdefault('package_archive_index', [])
    matches = [row for row in index if row.get('package') == record['name'] and row.get('archive_kind') == 'completed_in_place']
    if len(matches) > 1:
        raise GateError('REDACTED_30')
    entry = matches[0] if matches else {'archive_id': _new_id('completed'), 'package': record['name'], 'archive_kind': 'completed_in_place'}
    entry.update({'root': record['root'], 'opened_at': record.get('opened_at', ''), 'expected_count': record.get('expected_count'), 'required_slots': copy.deepcopy(record.get('required_slots', [])), 'registration_snapshot': copy.deepcopy(record)})
    if not matches:
        index.append(entry)

def restore_completed_registration(package: str, readback_log: str | Path, user_quote: str, source: str, *, execute: bool=False, path: str | Path | None=None) -> dict[str, Any]:
    if not user_quote.strip() or not source.strip():
        raise GateError('REDACTED_31')
    try:
        from scripts.aheng_registration_recovery import recover_delivery_record
    except ImportError:
        from aheng_registration_recovery import recover_delivery_record
    try:
        record, provenance = recover_delivery_record(Path(readback_log), package)
    except (OSError, ValueError, KeyError) as exc:
        raise GateError(str(exc)) from exc
    if Path(record['root']).resolve() != (IN_PROGRESS_VIDEO_LIBRARY / package).resolve():
        raise GateError('REDACTED_32')
    record['evidence']['REDACTED_33'] = {**provenance, 'user_quote': user_quote, 'source': source, 'at': utc_now()}
    result = {'package': package, 'slots': record['required_slots'], 'stage': record['stage'], 'verified_exports': len(record['evidence']['exports']), 'executed': False, 'readback_log': str(Path(readback_log).resolve())}
    with _state_write_lock(path):
        data = load_state(path)
        live = [data.get('active'), *data.get('suspended_packages', [])]
        if any((isinstance(row, dict) and (row.get('name') == package or Path(str(row.get('root', ''))).resolve() == Path(record['root']).resolve()) for row in live)):
            raise GateError('REDACTED_34')
        if any((row.get('package') == package for row in data.get('package_archive_index', []))):
            raise GateError('REDACTED_35')
        if execute:
            _preserve_completed_registration(data, record)
            save_state(data, path)
            result['executed'] = True
    return result

def _write_json_atomic(data: dict[str, Any], target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f'.{target.name}.{os.getpid()}.{secrets.token_hex(8)}REDACTED_36')
    try:
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        for attempt in range(40):
            try:
                os.replace(temporary, target)
                break
            except PermissionError:
                if attempt == 39:
                    raise
                time.sleep(0.05)
    finally:
        temporary.unlink(missing_ok=True)

def _new_id(prefix: str) -> str:
    return f'{prefix}-{secrets.token_hex(10)}'

def _remote_relative(value: str) -> str:
    normalized = value.strip().replace('\\', '/').strip('/')
    parts = normalized.split('/') if normalized else []
    if not parts or any((part in {'', '.', '..'} for part in parts)):
        raise GateError(f'REDACTED_37{value!r}')
    return '/'.join(parts)

def _file_state(path: Path) -> dict[str, int]:
    stat = path.stat()
    return {'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}

def _cloud_file_entries(values: Iterable[str | dict[str, Any]]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for raw in values:
        if isinstance(raw, dict):
            name = str(raw.get('name') or raw.get('remote_path') or '').strip()
            size_value = raw.get('bytes')
            modified_at = str(raw.get('modified_at') or '').strip()
        else:
            parts = str(raw).split('REDACTED_38', 2)
            if len(parts) != 3:
                raise GateError('REDACTED_39')
            name, size_value, modified_at = (parts[0].strip(), parts[1], parts[2].strip())
        if not name or not modified_at:
            raise GateError('REDACTED_40')
        try:
            size = int(size_value)
        except (TypeError, ValueError) as exc:
            raise GateError(f'REDACTED_41{raw}') from exc
        if size <= 0:
            raise GateError(f'REDACTED_42{raw}')
        entries.append({'name': name, 'bytes': size, 'modified_at': modified_at})
    if not entries:
        raise GateError('REDACTED_43')
    return entries

def _delivery_claim_file_sizes(claim: dict[str, Any]) -> dict[str, int]:
    expected: dict[str, int] = {}
    for item in claim.get('uploads', []):
        if not isinstance(item, dict):
            raise GateError('REDACTED_44')
        name = PurePosixPath(str(item.get('destination', '')).replace('\\', '/')).name
        try:
            size = int(item.get('size', -1))
        except (TypeError, ValueError) as exc:
            raise GateError('REDACTED_45') from exc
        if not name or size <= 0 or name in expected:
            raise GateError('REDACTED_46')
        expected[name] = size
    if not expected:
        raise GateError('REDACTED_47')
    return expected

def _cloud_entry_file_sizes(entries: Iterable[dict[str, Any]]) -> dict[str, int]:
    actual: dict[str, int] = {}
    for item in entries:
        name = PurePosixPath(str(item.get('name', '')).replace('\\', '/')).name
        if not name or name in actual:
            raise GateError('REDACTED_48')
        actual[name] = int(item.get('bytes', -1))
    return actual

def _completed_delivery_file_sizes(active: dict[str, Any], package: str) -> dict[str, int] | None:
    completed = active.get('evidence', {}).get('delivery_upload_completion')
    if not isinstance(completed, dict):
        return None
    authorization = completed.get('authorization')
    if completed.get('package') != package or completed.get('status') != 'completed' or completed.get('remote_root') != f'REDACTED_49{package}' or (not isinstance(authorization, dict)) or ('cloud_verify' not in set(authorization.get('scopes', []))):
        raise GateError('REDACTED_50')
    expected = _delivery_claim_file_sizes(completed)
    recorded = _cloud_entry_file_sizes(completed.get('remote_files', []))
    if recorded != expected:
        raise GateError(f'REDACTED_51{expected}REDACTED_52{recorded}')
    return expected

def _draft_artifact_state(path: Path) -> dict[str, Any]:
    state = _file_state(path)
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b'REDACTED'):
            digest.update(chunk)
    if state != _file_state(path):
        raise GateError(f'REDACTED_53{path}')
    return {'path': str(path), **state, 'draft_sha256': digest.hexdigest()}

def _matches_file_state(path: Path, recorded: dict[str, Any]) -> bool:
    if not path.is_file():
        return False
    stat = path.stat()
    expected_size = recorded.get('bytes', recorded.get('size'))
    if expected_size is not None and stat.st_size != expected_size:
        return False
    expected_modified = recorded.get('modified_ns')
    if expected_modified is not None and stat.st_mtime_ns != expected_modified:
        return False
    if 'draft_sha256' in recorded:
        return _draft_artifact_state(path)['draft_sha256'] == recorded['draft_sha256']
    return True

def current_registered_export(record: dict[str, Any], slot: str, *, execution_is_current: bool=False) -> dict[str, Any] | None:
    normalized_slot = str(slot).strip().upper()
    exports = record.get('evidence', {}).get('exports', {})
    if not isinstance(exports, dict):
        return None
    registered = record.get('evidence', {}).get('jianying_projects', {}).get(normalized_slot)
    if not isinstance(registered, dict):
        return None
    plan = registered.get('plan')
    if not isinstance(plan, dict) or not _matches_file_state(Path(str(plan.get('path', ''))), plan):
        return None
    for row in exports.values():
        if not isinstance(row, dict):
            continue
        project = row.get('jianying_project')
        if not isinstance(project, dict) or str(project.get('slot', '')).strip().upper() != normalized_slot or any((project.get(key) != registered.get(key) for key in ('path', 'name', 'artifacts'))):
            continue
        path = Path(str(row.get('path', ''))).expanduser().resolve()
        if _matches_file_state(path, row):
            if not execution_is_current:
                if record.get('production_type') == 'show_highlights':
                    try:
                        from scripts.aheng_show_highlights import show_export_contract
                        show_export_contract(registered['run'], registered['clip'])
                    except (ValueError, RuntimeError, OSError, KeyError):
                        return None
                    return row
                try:
                    from scripts.aheng_stage_contracts import assert_current_stage
                except ImportError:
                    from aheng_stage_contracts import assert_current_stage
                try:
                    assert_current_stage(Path(str(record.get('root', ''))), 'execution', normalized_slot)
                except (ValueError, RuntimeError, OSError, KeyError):
                    return None
            return row
    return None

def preserved_delivery_by_slot(record: dict[str, Any], slots: Iterable[str]) -> dict[str, dict[str, Any]]:
    evidence = record.get('evidence', {})
    exports = evidence.get('exports', {})
    qa_rows = evidence.get('technical_qa', [])
    if not isinstance(exports, dict) or not isinstance(qa_rows, list):
        return {}
    result = {}
    gaps = registered_export_file_gaps(record, slots)
    for slot in slots:
        slot = str(slot).strip().upper()
        if _registered_plan_rejected_by_current_operation(record, slot):
            continue
        project = evidence.get('jianying_projects', {}).get(slot)
        if not isinstance(project, dict):
            continue
        plan = project.get('plan', {})
        if not isinstance(plan, dict) or not _matches_file_state(Path(str(plan.get('path', ''))), plan):
            continue
        for exported in exports.values():
            if not isinstance(exported, dict):
                continue
            previous = exported.get('jianying_project', {})
            if not isinstance(previous, dict) or str(previous.get('slot', '')).upper() != slot or any((previous.get(key) != project.get(key) for key in ('path', 'name', 'artifacts'))):
                continue
            historical_qa = any((isinstance(qa, dict) and all((qa.get(key) is not None and qa.get(key) == exported.get(key) for key in ('path', 'bytes', 'modified_ns'))) for qa in qa_rows))
            if slot not in gaps and (not historical_qa):
                continue
            if slot not in gaps and (not _matches_file_state(Path(str(exported.get('path', ''))), exported)):
                continue
            result[slot] = {'ready_for_build': False, 'historical_delivery': True, 'historical_technical_qa_passed': historical_qa, 'resume_from': 'export_registration' if slot in gaps else None, 'last_valid_stage': 'technical_qa_passed' if historical_qa else 'exported', 'registered_export_path': exported['path'], **({'export_path': exported['path']} if slot not in gaps else {})}
            break
    return result

def registered_export_file_gaps(record: dict[str, Any], slots: Iterable[str]) -> dict[str, list[dict[str, Any]]]:
    evidence = record.get('evidence', {})
    exports = evidence.get('exports', {})
    if not isinstance(exports, dict):
        return {}
    gaps: dict[str, list[dict[str, Any]]] = {}
    for slot in slots:
        slot = str(slot).strip().upper()
        project = evidence.get('jianying_projects', {}).get(slot)
        if not isinstance(project, dict):
            continue
        plan = project.get('plan', {})
        if not isinstance(plan, dict) or not _matches_file_state(Path(str(plan.get('path', ''))), plan):
            continue
        matching = [row for row in exports.values() if isinstance(row, dict) and isinstance((previous := row.get('jianying_project')), dict) and (str(previous.get('slot', '')).strip().upper() == slot) and all((previous.get(key) == project.get(key) for key in ('path', 'name', 'artifacts')))]
        if not matching or any((_matches_file_state(Path(str(row.get('path', ''))), row) for row in matching)):
            continue
        gaps[slot] = [{'path': str(row.get('path', '')), 'reason': 'REDACTED_54' if not Path(str(row.get('path', ''))).is_file() else 'REDACTED_55', 'expected_bytes': row.get('bytes'), 'expected_modified_ns': row.get('modified_ns')} for row in matching]
    return gaps

def assert_registered_export_files_current(record: dict[str, Any], slots: Iterable[str]) -> None:
    gaps = registered_export_file_gaps(record, slots)
    if gaps:
        raise GateError('REDACTED_56' + json.dumps(gaps, ensure_ascii=False))

def assert_native_finish_output_targets_clear(record: dict[str, Any], slots: Iterable[str]) -> None:
    package = str(record.get('name', '')).strip()
    root_value = str(record.get('root', '')).strip()
    package_root = Path(root_value).expanduser().resolve()
    if not package or not root_value or (not package_root.is_dir()):
        raise GateError('REDACTED_57')
    occupied: dict[str, str] = {}
    for value in slots:
        slot = str(value).strip().upper()
        if not _is_controlled_slot(slot):
            raise GateError(f'REDACTED_58{value}')
        target = package_root / 'REDACTED_59' / 'REDACTED_60' / f'{package}{slot}REDACTED_61'
        if target.exists():
            if pending_joint_native_finish(record, slot) is not None:
                continue
            occupied[slot] = str(target)
    if occupied:
        raise GateError('REDACTED_62' + json.dumps(occupied, ensure_ascii=False))

def _output_retirement_operation(record: dict[str, Any], slots: Iterable[str]) -> dict[str, Any]:
    operation = record.get('current_operation', {})
    mix_refresh = operation.get('kind') == 'finish_delivery' and operation.get('refresh_bgm') is True
    same_operation_placeholder = False
    if operation.get('kind') == 'full_production':
        root = Path(str(record.get('root', ''))).expanduser().resolve()
        package = str(record.get('name', '')).strip()
        instruction_times = []
        for row in operation.get('user_instruction_evidence', []):
            try:
                instruction_times.append(datetime.fromisoformat(str(row.get('timestamp', ''))).timestamp())
            except (TypeError, ValueError):
                continue
        native_finishes = record.get('evidence', {}).get('native_finishes', {})
        same_operation_placeholder = bool(package and instruction_times) and all((isinstance((finish := native_finishes.get(str(slot).strip().upper())), dict) and isinstance((export := finish.get('same_session_export')), dict) and (target := (root / 'REDACTED_59' / 'REDACTED_60' / f'{package}{str(slot).strip().upper()}REDACTED_61')).is_file() and (Path(str(export.get('path', ''))).expanduser().resolve() == target) and _matches_file_state(target, export) and (target.stat().st_mtime >= min(instruction_times)) for slot in slots))
    if operation.get('kind') not in {'story', 'copy', 'visual', 'subtitle_presentation', 'materials'} and (not mix_refresh) and (not same_operation_placeholder) or not operation.get('operation_id') or (not str(operation.get('user_text', '')).strip()) or (not set(slots) <= set(operation.get('scope_slots', []))):
        raise GateError('REDACTED_63')
    evidence = record.get('evidence', {})
    if evidence.get('user_acceptance') or evidence.get('cloud_verification'):
        protected = set(evidence.get('protected_accepted_slots', []))
        if record.get('stage') != 'editing' or not protected or set(slots).intersection(protected):
            raise GateError('REDACTED_64')
    return operation

def superseded_delivery_output_recovery(record: dict[str, Any], slots: Iterable[str]) -> dict[str, Any] | None:
    root = Path(record['root']).resolve()
    occupied = [str(slot).upper() for slot in slots if (root / 'REDACTED_59' / 'REDACTED_60' / f"{record['name']}{str(slot).upper()}REDACTED_61").exists()]
    occupied = [slot for slot in occupied if pending_joint_native_finish(record, slot) is None]
    if not occupied:
        return None
    try:
        operation = _output_retirement_operation(record, occupied)
        plan = rejected_local_export_plan(record, occupied)
    except (GateError, OSError, ValueError) as exc:
        return {'action': 'resolve_export_provenance', 'automatic': False, 'slots': occupied, 'reason': str(exc)}
    return {'action': 'retire_rejected_local_exports', 'automatic': True, 'operation_id': operation['operation_id'], 'slots': plan['slots'], 'files': [{'slot': slot, 'path': str(file), **identity} for slot, file, identity in plan['files']], 'reason': 'REDACTED_65'}

def _is_jianying_generated_content_mirror(draft_root: Path, name: str, recorded: dict[str, Any], transaction_after: dict[str, Any]) -> bool:
    if name != 'draft_content.json' or bool(recorded.get('exists')):
        return False
    content_path = draft_root / 'draft_content.json'
    info_path = draft_root / 'draft_info.json'
    info_recorded = transaction_after.get('draft_info.json')
    if not content_path.is_file() or not info_path.is_file() or (not isinstance(info_recorded, dict)) or (not info_recorded.get('exists')) or (not _matches_file_state(info_path, info_recorded)):
        return False
    content_stat = content_path.stat()
    info_stat = info_path.stat()
    if content_stat.st_size != info_stat.st_size or content_stat.st_mtime_ns != info_stat.st_mtime_ns:
        return False
    return content_path.read_bytes() == info_path.read_bytes()

def _delivery_uploads(package: str, local_root: str | Path, values: Iterable[str | dict[str, str]]) -> list[dict[str, Any]]:
    root = Path(local_root).expanduser().resolve()
    if not root.is_dir():
        raise GateError(f'REDACTED_66{root}')
    if root.name != 'REDACTED_59' or root.parent.name != package:
        raise GateError(f'REDACTED_67{package}REDACTED_68')
    state = load_state()
    package_records = [item for item in [state.get('active'), *state.get('suspended_packages', [])] if isinstance(item, dict) and item.get('name') == package]
    if len(package_records) != 1:
        raise GateError(f'REDACTED_69{package}')
    registered_cover_states: dict[Path, dict[str, Any]] = {}
    for export in package_records[0].get('evidence', {}).get('exports', {}).values():
        if not isinstance(export, dict) or not isinstance(export.get('cover'), dict):
            continue
        cover_state = export['cover']
        cover_path = Path(str(cover_state.get('path', ''))).expanduser().resolve()
        registered_cover_states[cover_path] = cover_state
    uploads: list[dict[str, Any]] = []
    for value in values:
        if isinstance(value, dict):
            source_text = str(value.get('source', ''))
            destination_text = str(value.get('destination', ''))
        else:
            text = str(value)
            if '=>' not in text:
                raise GateError('REDACTED_70')
            source_text, destination_text = text.split('=>', 1)
        source = Path(source_text).expanduser().resolve()
        destination = _remote_relative(destination_text)
        if not source.is_file() or source.parent not in {root / 'REDACTED_60', root / 'REDACTED_71'}:
            raise GateError(f'REDACTED_72{source}')
        if source.name != Path(destination).name:
            raise GateError('REDACTED_73')
        suffix = source.suffix.casefold()
        if source.parent == root / 'REDACTED_60':
            if not destination.startswith('REDACTED_74'):
                raise GateError('REDACTED_75')
            if suffix != 'REDACTED_61' or not re.fullmatch(f'{re.escape(package)}{JIANYYING_SLOT_PATTERN}REDACTED_76', source.name):
                raise GateError('REDACTED_77')
        else:
            if not destination.startswith('REDACTED_78'):
                raise GateError('REDACTED_79')
            canonical_name = re.fullmatch(f'{re.escape(package)}{JIANYYING_SLOT_PATTERN}REDACTED_80', source.name, re.IGNORECASE)
            registered_state = registered_cover_states.get(source)
            registered_plan_cover = isinstance(registered_state, dict) and _matches_file_state(source, registered_state)
            if suffix not in {'REDACTED_81', 'REDACTED_82', 'REDACTED_83'} or not (canonical_name or registered_plan_cover):
                raise GateError('REDACTED_84')
        stat = source.stat()
        uploads.append({'source': str(source), 'destination': destination, 'size': stat.st_size, 'modified_ns': stat.st_mtime_ns})
    if not uploads:
        raise GateError('REDACTED_85')
    fingerprints = {(item['source'], item['destination']) for item in uploads}
    if len(fingerprints) != len(uploads):
        raise GateError('REDACTED_86')
    return uploads

def _verify_delivery_upload_fingerprints(claim: dict[str, Any]) -> None:
    for item in claim.get('uploads', []):
        source = Path(str(item.get('source', ''))).resolve()
        if not source.is_file():
            raise GateError(f'REDACTED_87{source}')
        if source.stat().st_size != item.get('size'):
            raise GateError(f'REDACTED_88{source.name}')
        if source.stat().st_mtime_ns != item.get('modified_ns'):
            raise GateError(f'REDACTED_89{source.name}')

def guard_delivery_upload_execution(package: str, claim_id: str, local_path: str | Path, remote_directory: str, *, path: str | Path | None=None, directory_uploads: list[dict[str, Any]] | None=None) -> dict[str, Any]:
    data = load_state(path)
    claim = _find_delivery_upload_claim(data, claim_id)
    if claim.get('package') != package or claim.get('status') != 'claimed':
        raise GateError('REDACTED_90')
    local = Path(local_path).expanduser().resolve()
    if directory_uploads is not None:
        if not directory_uploads or directory_uploads != claim.get('uploads') or local != Path(str(claim.get('local_root', ''))).resolve():
            raise GateError('REDACTED_91')
        if _remote_relative(remote_directory) != str(claim.get('remote_root', '')):
            raise GateError('REDACTED_92')
        _verify_delivery_upload_fingerprints(claim)
        return claim
    registered_upload = next((item for item in claim.get('uploads', []) if local == Path(str(item.get('source', ''))).resolve()), None)
    if registered_upload is None:
        raise GateError('REDACTED_93')
    expected_remote = str(PurePosixPath(str(claim.get('remote_root', ''))) / PurePosixPath(str(registered_upload.get('destination', ''))).parent)
    if _remote_relative(remote_directory) != expected_remote:
        raise GateError('REDACTED_94')
    _verify_delivery_upload_fingerprints(claim)
    return claim

def _delivery_upload_claims(data: dict[str, Any]) -> list[dict[str, Any]]:
    claims = data.get('delivery_upload_claims')
    if not isinstance(claims, list):
        claims = []
        data['delivery_upload_claims'] = claims
    return claims

def _find_delivery_upload_claim(data: dict[str, Any], claim_id: str) -> dict[str, Any]:
    claim = next((item for item in _delivery_upload_claims(data) if item.get('claim_id') == claim_id), None)
    if not isinstance(claim, dict):
        raise GateError('REDACTED_95')
    return claim

def _package_name(value: str | Path) -> str:
    text = str(value).strip()
    if not text:
        raise GateError('REDACTED_96')
    candidate = Path(text)
    parts = list(candidate.parts)
    lowered = [part.casefold() for part in parts]
    if 'REDACTED_97' in lowered:
        index = lowered.index('REDACTED_97') + 1
        if index < len(parts) and parts[index] == 'REDACTED_98':
            index += 1
        if index < len(parts):
            return parts[index]
    return candidate.name if len(parts) > 1 else text

def _active(data: dict[str, Any], package: str | Path) -> dict[str, Any]:
    active = data.get('active')
    if not active:
        raise GateError('REDACTED_99')
    requested = _package_name(package)
    if active.get('name') != requested:
        requested_path = Path(str(package)).expanduser()
        active_root = Path(str(active.get('root', ''))).expanduser().resolve()
        same_registered_root = requested_path.is_absolute() and requested_path.resolve() == active_root
        if not same_registered_root:
            raise GateError(f"REDACTED_100{active.get('name')}REDACTED_101{requested}REDACTED_102")
    return active

def _registered_package(data: dict[str, Any], package: str | Path) -> dict[str, Any]:
    requested = _package_name(package)
    requested_path = Path(str(package)).expanduser()
    candidates = []
    active = data.get('active')
    if isinstance(active, dict):
        candidates.append(active)
    candidates.extend((item for item in data.get('suspended_packages', []) if isinstance(item, dict)))
    matches = []
    for candidate in candidates:
        candidate_root = Path(str(candidate.get('root', ''))).expanduser().resolve()
        same_name = candidate.get('name') == requested
        same_root = requested_path.is_absolute() and requested_path.resolve() == candidate_root
        if same_name or same_root:
            matches.append(candidate)
    if len(matches) != 1:
        names = 'REDACTED_103'.join((str(item.get('name', 'REDACTED_104')) for item in candidates)) or 'REDACTED_105'
        raise GateError(f'REDACTED_106{requested}REDACTED_107{names}')
    return matches[0]

def _read_only_story_request(text: str) -> bool:
    normalized = str(text).strip().strip('REDACTED_108')
    return bool(normalized in {'REDACTED_109', 'REDACTED_110', 'REDACTED_111', 'REDACTED_112'} or (any((token in normalized for token in ('REDACTED_113', 'REDACTED_114', 'REDACTED_115'))) and (not any((token in normalized for token in ('REDACTED_116', 'REDACTED_117', 'REDACTED_118', 'REDACTED_119'))))))

def _saved_production_requirement(target: dict[str, Any]) -> dict[str, Any]:
    runtime_root = Path(str(target.get('root', ''))) / 'REDACTED_120'
    prior: list[tuple[int, dict[str, str]]] = []
    for request_path in runtime_root.glob('REDACTED_121'):
        try:
            record = json.loads(request_path.read_text(encoding='utf-8-sig'))
            saved_text = str(record.get('request', {}).get('creative_input', {}).get('current_requirement', {}).get('text', '')).strip()
            saved_samples = record.get('request', {}).get('creative_input', {}).get('zigou_samples', [])
            saved_reference_quotes = [str(sample.get('full_text', '')) for sample in saved_samples if isinstance(sample, dict) and str(sample.get('sample_id', '')).startswith('user_reference_') and str(sample.get('full_text', '')).strip()]
            modified = request_path.stat().st_mtime_ns
        except (OSError, UnicodeError, ValueError, AttributeError):
            continue
        if saved_text and (not _read_only_story_request(saved_text)):
            task_id = str(record.get('direction_task_id') or record.get('direction_task_binding', {}).get('direction_task_id') or '').strip()
            prior.append((modified, {'text': saved_text, 'direction_task_id': task_id, 'direction_request_path': str(request_path), 'creative_reference_quotes': saved_reference_quotes}))
    return max(prior, key=lambda row: row[0])[1] if prior else {}

def current_requirement_for_package(package: str | Path, *, path: str | Path | None=None, state: dict[str, Any] | None=None) -> dict[str, Any]:
    data = state if isinstance(state, dict) else load_state(path)
    target = _registered_package(data, package)
    requirement = target.get('production_requirement')
    if not isinstance(requirement, dict):
        requirement = target.get('current_requirement')
    if not isinstance(requirement, dict):
        raise GateError(f"REDACTED_122{target['name']}REDACTED_123")
    text = str(requirement.get('user_text', requirement.get('text', ''))).strip()
    restored_from = 'REDACTED_124'
    restored: dict[str, Any] = {}
    if _read_only_story_request(text):
        restored = _saved_production_requirement(target)
        if restored:
            text = restored['text']
            restored_from = 'saved_direction_request'
    if not text:
        raise GateError(f"REDACTED_122{target['name']}REDACTED_123")
    operation = target.get('current_operation')
    if not isinstance(operation, dict):
        operation = {}
    return {'text': text, 'user_text': text, **({'required_original_quotes': copy.deepcopy(requirement['required_original_quotes'])} if requirement.get('required_original_quotes') else {}), **({'media_reuse_permission': copy.deepcopy(requirement['media_reuse_permission'])} if requirement.get('media_reuse_permission') else {}), 'scope_slots': list(target.get('required_slots', []) if restored_from == 'saved_direction_request' and target.get('required_slots') else requirement.get('scope_slots', [])), 'source': str(requirement.get('source', 'user_message')), 'restored_from': restored_from, 'direction_task_id': str(restored.get('direction_task_id') or requirement.get('direction_task_id', '')), 'direction_binding_origin': str(requirement.get('direction_binding_origin', '')), 'direction_rejected_task_id': str(requirement.get('direction_rejected_task_id', '')), 'direction_request_path': str(restored.get('direction_request_path') or requirement.get('direction_request_path', '')), 'visual_layout': resolve_visual_layout(requirement.get('visual_layout') or operation.get('visual_layout'), default=DUAL_TRACK), 'requested_voice_route': str(requirement.get('requested_voice_route') or operation.get('requested_voice_route') or target.get('requested_voice_route', '')).strip(), 'editing_routes_by_slot': copy.deepcopy(requirement.get('editing_routes_by_slot') or operation.get('editing_routes_by_slot', {})), 'editing_work_types_by_slot': copy.deepcopy(requirement.get('editing_work_types_by_slot') or operation.get('editing_work_types_by_slot', {})), 'creative_reference_quotes': copy.deepcopy(restored.get('creative_reference_quotes') or requirement.get('creative_reference_quotes', [])), 'creative_reference_selection': copy.deepcopy(requirement.get('creative_reference_selection', {})), 'creative_facts_quotes': copy.deepcopy(requirement.get('creative_facts_quotes', [])), **({'modification': copy.deepcopy(requirement['modification'])} if requirement.get('modification') else {})}

def _remember_cover_decisions(target: dict[str, Any], text: str='', slots: Iterable[str]=()) -> None:
    decisions = target.setdefault('evidence', {}).setdefault('cover_decisions', {})
    prior = target.get('current_operation', {})
    for index, (quote, scope) in enumerate(((str(prior.get('user_text', '')), prior.get('scope_slots', [])), (str(text), slots))):
        if any((phrase in quote for phrase in ('REDACTED_125', 'REDACTED_126', 'REDACTED_127'))):
            for slot in scope:
                key = str(slot).strip().upper()
                if key and (key not in decisions or (index == 1 and decisions[key].get('enabled') is not False)):
                    decisions[key] = {'enabled': False, 'user_instruction': quote.strip()}

def cover_decision_for_package(package: str | Path, slot: str, *, path: str | Path | None=None) -> dict[str, Any] | None:
    target = _registered_package(load_state(path), package)
    _remember_cover_decisions(target)
    decision = target.get('evidence', {}).get('cover_decisions', {}).get(slot)
    return copy.deepcopy(decision) if isinstance(decision, dict) else None

@_serialized_state_write
def record_cover_decision(package: str | Path, slot: str, *, enabled: bool, user_quote: str, path: str | Path | None=None) -> None:
    if not str(user_quote).strip():
        raise GateError('REDACTED_128')
    data = load_state(path)
    target = _registered_package(data, package)
    _remember_cover_decisions(target)
    target['evidence']['cover_decisions'][slot] = {'enabled': enabled, 'user_instruction': user_quote.strip()}
    save_state(data, path)

def current_operation_for_package(package: str | Path, *, path: str | Path | None=None, state: dict[str, Any] | None=None) -> dict[str, Any]:
    data = state if isinstance(state, dict) else load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation')
    if not isinstance(operation, dict):
        return {}
    result = dict(operation)
    reference_manifest = result.get('execution_config', {}).get('color_reference_manifest')
    if reference_manifest:
        result['color_policy'] = {'mode': 'reference_lighting_groups_v1', 'reference_manifest': reference_manifest}
    elif target.get('color_policy'):
        result['color_policy'] = copy.deepcopy(target['color_policy'])
    if result.get('visual_layout') != SINGLE_TRACK or result.get('visual_method') == SEMANTIC_UNIQUE_SOURCE:
        result['visual_selection_policy'] = SEMANTIC_UNIQUE_SOURCE
    if not str(result.get('editing_profile', '')).strip():
        profile = editing_profile_from_requirement(str(result.get('user_text', '')))
        if profile:
            result['editing_profile'] = profile
    if not str(result.get('operation_id', '')).strip():
        payload = {key: result.get(key) for key in ('kind', 'user_text', 'scope_slots', 'delivery_target', 'target_slot', 'locked_copy_identity', 'invoked_by')}
        encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode('utf-8')
        result['operation_id'] = 'REDACTED_129' + hashlib.sha256(encoded).hexdigest()[:20]
    return result

@_serialized_state_write
def resolve_quick_take_outputs(package: str | Path, *, operation_id: str, quick_take_bindings: dict[str, dict[str, Any]], material_identity: dict[str, Any], path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation')
    if not isinstance(operation, dict) or str(operation.get('operation_id', '')) != str(operation_id):
        raise GateError('REDACTED_130')
    policy = operation.get('quick_take_policy')
    if not isinstance(policy, dict):
        return copy.deepcopy(operation)
    if operation.get('kind') != 'full_production':
        raise GateError('REDACTED_131')
    prefer_presenters = policy.get('preferred_slots') == ['A', 'B']
    take_slots = ('A', 'B') if prefer_presenters else QUICK_TAKE_CONDITIONAL_SLOTS
    if policy != {'minimum_effective_voice_us': QUICK_TAKE_MINIMUM_EFFECTIVE_VOICE_US, **({'preferred_slots': ['A', 'B']} if prefer_presenters else {'conditional_slots': list(QUICK_TAKE_CONDITIONAL_SLOTS)}), 'maximum_per_speaker': 1}:
        raise GateError('REDACTED_132')
    root = Path(str(target.get('root', ''))).expanduser().resolve()
    materials_path = (root / 'REDACTED_133' / 'materials.json').resolve()
    if not materials_path.is_file():
        raise GateError('REDACTED_134')
    stat = materials_path.stat()
    current_material_identity = {'path': str(materials_path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
    if material_identity != current_material_identity:
        raise GateError('REDACTED_135')
    if not isinstance(quick_take_bindings, dict):
        raise GateError('REDACTED_136')
    normalized_bindings: dict[str, dict[str, Any]] = {}
    seen_speakers: set[str] = set()
    for slot in take_slots:
        binding = quick_take_bindings.get(slot)
        if binding is None:
            continue
        if not isinstance(binding, dict) or set(binding) != {'slot', 'source_event_id', 'source_id', 'successful_take_range', 'effective_voice_duration_us', 'speaker_line_id', 'speaker_gender', 'cover_person_role'}:
            raise GateError(f'{slot}REDACTED_137')
        speaker = str(binding.get('speaker_line_id', '')).strip() or 'REDACTED_138'
        if speaker in seen_speakers:
            raise GateError('REDACTED_139')
        seen_speakers.add(speaker)
        take_range = binding.get('successful_take_range')
        if binding.get('slot') != slot or not str(binding.get('source_event_id', '')).strip() or (not str(binding.get('source_id', '')).strip()) or (not isinstance(take_range, dict)) or (set(take_range) != {'source_start_us', 'source_end_us'}) or (type(take_range.get('source_start_us')) is not int) or (type(take_range.get('source_end_us')) is not int) or (not 0 <= take_range['source_start_us'] < take_range['source_end_us']) or (type(binding.get('effective_voice_duration_us')) is not int) or (int(binding['effective_voice_duration_us']) < QUICK_TAKE_MINIMUM_EFFECTIVE_VOICE_US) or (binding.get('cover_person_role') not in {'male_host', 'female_host', 'actual_speaker'}):
            raise GateError(f'{slot}REDACTED_140')
        normalized_bindings[slot] = copy.deepcopy(binding)
    if set(quick_take_bindings) != set(normalized_bindings):
        raise GateError('REDACTED_141')
    if not prefer_presenters and 'D' in normalized_bindings and ('C' not in normalized_bindings):
        raise GateError('REDACTED_142')
    active_slots = list(operation['scope_slots']) if prefer_presenters else ['A', 'B', *normalized_bindings]
    resolution = {'material_identity': current_material_identity, 'active_slots': active_slots, 'quick_take_bindings': normalized_bindings}
    previous = operation.get('quick_take_resolution')
    if isinstance(previous, dict):
        if previous == resolution:
            return copy.deepcopy(operation)
        for slot in take_slots:
            if any((path.is_file() for path in (root / 'REDACTED_133' / f'{slot}_story.json', root / 'REDACTED_143' / f'{slot}_copy.json', root / 'REDACTED_144' / f'{slot}REDACTED_145'))):
                raise GateError('REDACTED_146')
    existing_scope = [str(value).upper() for value in operation.get('scope_slots', [])]
    if not set(existing_scope) <= set(['A', 'B', 'C', 'D']):
        raise GateError('REDACTED_147')
    if not {'A', 'B'} <= set(existing_scope):
        raise GateError('REDACTED_148')
    if prefer_presenters:
        try:
            from scripts.visual_selection_policy import separate_character_genders
        except ImportError:
            from visual_selection_policy import separate_character_genders
        genders = separate_character_genders(operation, existing_scope)
        if any((binding['speaker_gender'] != genders.get(slot) for slot, binding in normalized_bindings.items())):
            raise GateError('REDACTED_149')
    operation['quick_take_bindings'] = normalized_bindings
    operation['quick_take_resolution'] = resolution
    operation['scope_slots'] = active_slots
    operation['updated_at'] = utc_now()
    target['required_slots'] = active_slots
    target['expected_count'] = len(active_slots)
    for key in ('production_requirement', 'current_requirement'):
        requirement = target.get(key)
        if isinstance(requirement, dict):
            requirement['scope_slots'] = list(active_slots)
    save_state(data, path)
    return copy.deepcopy(operation)

@_serialized_state_write
def register_expression_reference(package: str | Path, *, operation_id: str, reference_manifest: str, user_quote: str, source: str, path: str | Path | None=None) -> dict[str, Any]:
    from scripts.reference_color import _reference
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation', {})
    if operation.get('operation_id') != operation_id or not operation_id:
        raise GateError('REDACTED_150')
    if not user_quote.strip() or not source.strip():
        raise GateError('REDACTED_151')
    manifest = Path(reference_manifest).resolve()
    reference, images, identity = _reference({'reference_manifest': str(manifest)})
    if not reference.get('video_path') or not reference.get('complete_original_script'):
        raise GateError('REDACTED_152')
    candidate = copy.deepcopy(operation)
    candidate.setdefault('execution_config', {})['expression_reference_manifest'] = str(manifest)
    candidate['execution_config']['expression_reference_authorization'] = {'reference_id': identity, 'user_quote': user_quote, 'source': source, 'operation_id': operation_id}
    target['current_operation'] = candidate
    save_state(data, path)
    return copy.deepcopy(candidate)

@_serialized_state_write
def register_original_speech_rate(package: str | Path, *, operation_id: str, slot: str, rate: float, user_quote: str, source: str, path: str | Path | None=None) -> dict[str, Any]:
    try:
        from scripts.aheng_program_model import original_speech_rate_authorization
    except ImportError:
        from aheng_program_model import original_speech_rate_authorization
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation', {})
    if not operation_id or operation.get('operation_id') != operation_id:
        raise GateError('REDACTED_153')
    if not user_quote.strip() or not source.strip():
        raise GateError('REDACTED_154')
    if not re.fullmatch(JIANYYING_SLOT_PATTERN, slot) or slot not in operation.get('scope_slots', []):
        raise GateError('REDACTED_155')
    root = Path(target['root']).resolve()
    _assert_no_active_tts_preparation(root)
    document = _artifact_json(root / 'REDACTED_143' / f'{slot}_copy.json') or {}
    if document.get('workflow_rejection') or not any((row.get('voice_mode') == 'original' for row in document.get('beats', []))):
        raise GateError('REDACTED_156')
    candidate = copy.deepcopy(operation)
    candidate.setdefault('original_speech_rates', {})[slot] = {'operation_id': operation_id, 'slot': slot, 'rate': rate, 'user_quote': user_quote.strip(), 'source': source.strip()}
    original_speech_rate_authorization(candidate, slot)
    if candidate != operation:
        target['current_operation'] = candidate
        save_state(data, path)
    return copy.deepcopy(candidate)

@_serialized_state_write
def register_visual_playback_rate_multiplier(package: str | Path, *, operation_id: str, slot: str, multiplier: float, user_quote: str, source: str, path: str | Path | None=None) -> dict[str, Any]:
    try:
        from scripts.aheng_program_model import visual_playback_rate_authorization
    except ImportError:
        from aheng_program_model import visual_playback_rate_authorization
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation', {})
    if not operation_id or operation.get('operation_id') != operation_id:
        raise GateError('REDACTED_157')
    if not user_quote.strip() or not source.strip():
        raise GateError('REDACTED_158')
    if not re.fullmatch(JIANYYING_SLOT_PATTERN, slot) or slot not in operation.get('scope_slots', []):
        raise GateError('REDACTED_159')
    candidate = copy.deepcopy(operation)
    candidate.setdefault('visual_playback_rate_multipliers', {})[slot] = {'operation_id': operation_id, 'slot': slot, 'multiplier': multiplier, 'user_quote': user_quote.strip(), 'source': source.strip()}
    visual_playback_rate_authorization(candidate, slot)
    if candidate != operation:
        target['current_operation'] = candidate
        save_state(data, path)
    return copy.deepcopy(candidate)

def is_reference_footage_quick_cut(operation: dict[str, Any]) -> bool:
    return operation.get('production_profile') == REFERENCE_FOOTAGE_QUICK_CUT_PROFILE

def is_cloud_operation(operation: dict[str, Any]) -> bool:
    return is_reference_footage_quick_cut(operation) or operation.get('kind') == 'cloud_cut_tts' or (operation.get('visual_layout') == SINGLE_TRACK and operation.get('kind') in {'visual', 'subtitle', 'finish_delivery'} and (operation.get('visual_method') != 'semantic_match_unique_source_v1'))

@_serialized_state_write
def bind_reference_footage_quick_cut_copy(package: str | Path, *, operation_id: str, slot: str, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation')
    slot = str(slot).strip().upper()
    if not isinstance(operation, dict) or operation.get('operation_id') != str(operation_id).strip() or (not is_reference_footage_quick_cut(operation)) or (operation.get('scope_slots') != [slot]) or (operation.get('visual_layout') != SINGLE_TRACK) or (operation.get('delivery_target') not in CLOUD_CUT_DELIVERY_TARGETS):
        raise GateError('REDACTED_160')
    root = Path(str(target['root'])).expanduser().resolve()
    copy_path = root / 'REDACTED_143' / f'{slot}_copy.json'
    document = _artifact_json(copy_path) or {}
    voice_route = str(document.get('voice_route', '')).strip()
    if voice_route not in {'tts_only', 'original_only'}:
        raise GateError('REDACTED_161')
    requested_route = str(operation.get('requested_voice_route', '')).strip()
    if requested_route and requested_route != voice_route:
        raise GateError('REDACTED_162')
    identity = _registration_file_identity(copy_path)
    plan_exists = (root / 'REDACTED_144' / f'{slot}REDACTED_145').is_file()
    operation.update(target_slot=slot, locked_copy_identity=identity, requested_voice_route=voice_route, visual_method='deterministic_quick_match', replace_existing_plan=plan_exists, status='prepared', updated_at=utc_now())
    save_state(data, path)
    return copy.deepcopy(operation)

def _registration_file_identity(path: Path) -> dict[str, Any]:
    stat = path.stat()
    return {'path': str(path.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}

def registration_recompile_allowed(package: Path, artifact: Path) -> bool:
    recovery = current_operation_for_package(package).get('REDACTED_33', {})
    expected = recovery.get('REDACTED_163', {}).get(str(artifact.resolve()))
    if not isinstance(expected, dict) or not artifact.is_file():
        return False
    saved = _artifact_json(artifact) or {}
    return _registration_file_identity(artifact) == expected.get('identity') and saved.get('workflow_rejection') == expected.get('rejection') and (saved.get('direction_task_id', saved.get('direction_task_binding', {}).get('direction_task_id')) == expected.get('direction_task_id', recovery.get('direction_task_id')))

def _restore_copy_direction_binding(target: dict[str, Any], *, task_id: str, slots: list[str], reason: str, source: str) -> dict[str, Any]:
    try:
        from scripts.aheng_direction import _returned_call_record
    except ImportError:
        from aheng_direction import _returned_call_record
    root = Path(target['root']).resolve()
    operation = target['current_operation']
    if not slots or len(set(slots)) != len(slots) or any((not re.fullmatch(JIANYYING_SLOT_PATTERN, slot) for slot in slots)) or (not set(slots) <= set(operation.get('scope_slots', []))) or (not re.fullmatch('REDACTED_164', task_id)):
        raise GateError('REDACTED_165')
    _assert_no_active_tts_preparation(root)
    request_path = root / 'REDACTED_120' / f'REDACTED_166{task_id}REDACTED_145'
    request = _artifact_json(request_path) or {}
    binding = request.get('direction_task_binding', {})
    requirement = target.get('production_requirement', {})
    expected_identity = {'package_root': str(root), 'package_opened_at': str(target.get('opened_at', '')), 'requirement_text': str(requirement.get('user_text', requirement.get('text', ''))).strip(), 'requirement_source': str(requirement.get('source', 'user_message'))}
    if binding.get('direction_task_id') != task_id or binding.get('identity') != expected_identity or (not set(slots) <= set(binding.get('scope_slots', []))):
        raise GateError('REDACTED_167')
    retained_copies = {}
    recompile_artifacts = {}
    marker = root / 'REDACTED_120' / f'REDACTED_168{task_id}REDACTED_145'
    artifacts = [marker]
    for slot in slots:
        copy_path = root / 'REDACTED_143' / f'{slot}_copy.json'
        document = _artifact_json(copy_path) or {}
        inputs = document.get('REDACTED_169', {}).get('inputs', [])
        projections = [row.get('projection') for row in inputs if row.get('consumes') == 'direction']
        if document.get('workflow_rejection') or not document.get('script') or len(projections) != 1 or (not isinstance(projections[0], dict)) or (projections[0].get('direction_task_id') != task_id) or (projections[0].get('delivery_story', {}).get('slot') != slot):
            raise GateError(f'{slot}REDACTED_170')
        retained_copies[slot] = _registration_file_identity(copy_path)
        artifacts.append(root / 'REDACTED_133' / f'{slot}_story.json')
    returned = _returned_call_record(root, binding)
    if returned is None:
        raise GateError('REDACTED_171')
    for artifact in artifacts:
        saved = _artifact_json(artifact) or {}
        if not saved:
            raise GateError(f'REDACTED_172{artifact}')
        recompile_artifacts[str(artifact.resolve())] = {'identity': _registration_file_identity(artifact), 'rejection': copy.deepcopy(saved.get('workflow_rejection')), 'direction_task_id': saved.get('direction_task_id', saved.get('direction_task_binding', {}).get('direction_task_id'))}
    operation['REDACTED_33'] = {'kind': 'retained_copy_direction', 'restored_operation_id': operation['operation_id'], 'direction_task_id': task_id, 'scope_slots': list(slots), 'direction_task_binding': {**copy.deepcopy(binding), 'scope_slots': list(slots), 'direction_response_path': str(returned[2])}, 'retained_copies': retained_copies, 'REDACTED_163': recompile_artifacts, 'evidence_files': [_registration_file_identity(request_path), _registration_file_identity(returned[2])], 'reason': reason.strip(), 'source': source.strip(), 'REDACTED_173': utc_now()}
    return copy.deepcopy(operation)

def _restore_corrected_direction_binding(target: dict[str, Any], *, reason: str, source: str) -> dict[str, Any]:
    try:
        from scripts.aheng_copy_authoring import model_process_alive
        from scripts.aheng_stage_contracts import assert_current_stage, load_stage_bundle
    except ImportError:
        from aheng_copy_authoring import model_process_alive
        from aheng_stage_contracts import assert_current_stage, load_stage_bundle
    root = Path(target['root']).resolve()
    operation = target['current_operation']
    requirement = target.get('production_requirement', {})
    slots = list(requirement.get('scope_slots', []))
    if operation.get('kind') != 'finish_delivery' or not slots or any((root / 'REDACTED_144').glob('REDACTED_174')):
        raise GateError('REDACTED_175')
    stories = [assert_current_stage(root, 'direction', slot) for slot in slots]
    task_ids = {str(story.get('direction_task_id', '')) for story in stories}
    if len(task_ids) != 1 or '' in task_ids:
        raise GateError('REDACTED_176')
    original_task = next(iter(task_ids))
    replaced_task = str(requirement.get('direction_task_id', ''))
    if original_task == replaced_task:
        raise GateError('REDACTED_177')
    draft_path = root / 'REDACTED_120' / 'copy-draft.json'
    drafts = load_stage_bundle(draft_path, phase='copy', package_root=root, package_name=target['name'], slots=slots)
    if any((not doc.get('script') or doc.get('workflow_rejection') for doc in drafts.values())):
        raise GateError('REDACTED_178')
    old_path = root / 'REDACTED_120' / f'REDACTED_166{original_task}REDACTED_145'
    new_path = root / 'REDACTED_120' / f'REDACTED_166{replaced_task}REDACTED_145'
    old, new = (_artifact_json(old_path) or {}, _artifact_json(new_path) or {})
    expected_identity = {'package_root': str(root), 'package_opened_at': str(target.get('opened_at', '')), 'requirement_text': str(requirement.get('user_text', requirement.get('text', ''))).strip(), 'requirement_source': str(requirement.get('source', 'user_message'))}
    if old.get('direction_task_binding', {}).get('identity') != expected_identity or new.get('direction_task_binding', {}).get('identity') != expected_identity or old.get('direction_task_binding', {}).get('scope_slots') != slots or (new.get('direction_task_binding', {}).get('scope_slots') != slots) or (new.get('operation_id') != operation.get('operation_id')):
        raise GateError('REDACTED_179')
    previous_input = old.get('request', {}).get('creative_input', {})
    next_input = new.get('request', {}).get('creative_input', {})
    if previous_input.get('zigou_samples') != next_input.get('zigou_samples') or {k: v for k, v in previous_input.get('current_requirement', {}).items() if k != 'duration_requirement'} != {k: v for k, v in next_input.get('current_requirement', {}).items() if k != 'duration_requirement'}:
        raise GateError('REDACTED_180')
    materials = _artifact_json(root / 'REDACTED_133' / 'materials.json') or {}
    corrections = {row['event_id']: row for claim in materials.get('story_claims', []) for row in claim.get('transcription_corrections', [])[-1:] if row.get('authorization', {}).get('operation_id') == operation.get('operation_id')}
    before_events = previous_input.get('dialogue_events', [])
    after_events = next_input.get('dialogue_events', [])
    if not before_events or len(before_events) != len(after_events):
        raise GateError('REDACTED_181')
    changed = []
    for before, after in zip(before_events, after_events, strict=True):
        if before == after:
            continue
        event_id = str(before.get('source_event_id', ''))
        correction = corrections.get(event_id, {})
        retained = {voice.get('final_text') for doc in drafts.values() for voice in doc.get('resolved_voice_sequence', []) if voice.get('voice_mode') == 'original' and event_id in voice.get('source_event_ids', [])}
        if {k: v for k, v in before.items() if k not in {'text', 'text_status'}} != {k: v for k, v in after.items() if k not in {'text', 'text_status'}} or before.get('text') != correction.get('original_text') or (not (after.get('text') == correction.get('corrected_text') or (after.get('text') in retained and str(correction.get('corrected_text', '')).endswith(str(after.get('text')))))):
            raise GateError('REDACTED_182')
        changed.append(event_id)
    if not changed:
        raise GateError('REDACTED_183')
    calls = []
    for file in (root / 'REDACTED_120').glob('REDACTED_184'):
        record = _artifact_json(file) or {}
        if record.get('work_identity', {}).get('direction_task_id') != replaced_task:
            continue
        transport = record.get('transport', {})
        if not transport or any((model_process_alive(transport.get(key, {})) is not False for key in ('owner', 'process'))):
            raise GateError('REDACTED_185')
        calls.append(_registration_file_identity(file))
    if not calls:
        raise GateError('REDACTED_186')
    operation['REDACTED_33'] = {'kind': 'authorized_transcription_correction', 'restored_operation_id': operation['operation_id'], 'direction_task_id': original_task, 'replaced_direction_task_id': replaced_task, 'reason': reason, 'source': source, 'REDACTED_173': utc_now(), 'event_ids': changed, 'evidence_files': calls, 'REDACTED_163': {}}
    for saved in (requirement, target.get('current_requirement', {})):
        saved['direction_task_id'] = original_task
        for key in ('direction_result_path', 'direction_response_path', 'direction_result_candidates', 'direction_response_candidates', 'direction_rejected_task_id'):
            saved.pop(key, None)
        saved['direction_request_path'] = str(old_path)
    return copy.deepcopy(operation)

def _copy_operation_from_readback(target: dict[str, Any], readback: Path) -> dict[str, Any]:
    text = readback.read_text(encoding='utf-8')
    decoder = json.JSONDecoder()
    values = {}
    for key in ('current_operation', 'production_requirement'):
        matches = list(re.finditer('REDACTED_187' + key + 'REDACTED_188', text))
        if len(matches) != 1:
            raise GateError('REDACTED_189')
        try:
            values[key], _ = decoder.raw_decode(text[matches[0].end():].lstrip())
        except ValueError as exc:
            raise GateError('REDACTED_190') from exc
    operation = values['current_operation']
    if not isinstance(operation, dict) or values['production_requirement'] != target.get('production_requirement'):
        raise GateError('REDACTED_191')
    operation_id = operation.get('operation_id', '')
    if not re.fullmatch('REDACTED_192', operation_id) or operation.get('kind') != 'copy':
        raise GateError('REDACTED_193')
    revision = operation.get('revision_context', {})
    if set(revision) != {'copy_rework'} or not isinstance(revision['copy_rework'], dict):
        raise GateError('REDACTED_194')
    rework = revision['copy_rework']
    root = Path(target['root']).resolve()
    baseline_path = root / 'REDACTED_120' / 'REDACTED_195' / f'{operation_id}REDACTED_145'
    if rework.get('operation_id') != operation_id or rework.get('baseline') != _registration_file_identity(baseline_path):
        raise GateError('REDACTED_196')
    baseline = _artifact_json(baseline_path) or {}
    if baseline.get('operation_id') != operation_id or baseline.get('package') != {'root': str(root), 'name': target['name']} or baseline.get('slots') != operation.get('scope_slots') or (baseline.get('instruction') != operation.get('user_text')) or (not baseline.get('slots')):
        raise GateError('REDACTED_197')
    for slot in baseline['slots']:
        if baseline.get('story_identities', {}).get(slot) != _registration_file_identity(root / 'REDACTED_133' / f'{slot}_story.json'):
            raise GateError(f'{slot}REDACTED_198')
    snapshot = _operation_binding_snapshot(target)
    snapshot['current_operation'] = operation
    return snapshot

def _assert_no_active_tts_preparation(root: Path) -> None:
    import psutil
    producer = (WORKSPACE_ROOT / 'scripts' / 'aheng_trained_tts.py').resolve()
    for process in psutil.process_iter(['pid', 'name', 'cmdline']):
        argv = process.info.get('cmdline') or []
        if 'python' not in str(process.info.get('name', '')).lower() or 'REDACTED_199' not in argv:
            continue
        script_arg = next((arg for arg in argv[1:] if str(arg).lower().endswith('REDACTED_200')), '')
        if Path(script_arg).name.lower() != producer.name:
            continue
        try:
            cwd = Path(process.cwd())
            script = (cwd / script_arg).resolve()
            request = (cwd / argv[argv.index('REDACTED_199') + 1]).resolve()
            if script != producer or not request.is_relative_to(root):
                continue
            if process.is_running():
                raise GateError(f'REDACTED_201{process.pid}')
        except (psutil.NoSuchProcess, psutil.ZombieProcess):
            continue
        except (psutil.AccessDenied, IndexError) as exc:
            raise GateError('REDACTED_202') from exc

def switch_registered_operation(package: str | Path, *, operation_id: str, reason: str, source: str, readback_path: str | Path | None=None, path: str | Path | None=None) -> dict[str, Any]:
    if not operation_id or not reason.strip() or (not source.strip()):
        raise GateError('REDACTED_203')
    try:
        from scripts.aheng_runtime import package_operation_lease
    except ImportError:
        from aheng_runtime import package_operation_lease
    target = _registered_package(load_state(path), package)
    with package_operation_lease(target['name'], 'REDACTED_204'):
        _assert_no_active_tts_preparation(Path(target['root']).resolve())
        with _state_write_lock(path):
            data = load_state(path)
            target = _registered_package(data, package)
            if target.get('stage') not in CLOUD_CUT_APPENDABLE_STAGES:
                raise GateError('REDACTED_205')
            if target.get('current_operation', {}).get('operation_id') == operation_id:
                return copy.deepcopy(target['current_operation'])
            snapshot = copy.deepcopy(target.get('saved_operations', {}).get(operation_id))
            evidence = None
            if snapshot is None and readback_path is not None:
                readback = Path(readback_path).resolve()
                evidence = _registration_file_identity(readback)
                snapshot = _copy_operation_from_readback(target, readback)
                if evidence != _registration_file_identity(readback):
                    raise GateError('REDACTED_206')
            if not isinstance(snapshot, dict) or any((snapshot.get(key) != target.get(key) for key in ('root', 'opened_at'))) or snapshot.get('current_operation', {}).get('operation_id') != operation_id:
                raise GateError('REDACTED_207')
            restored = snapshot['current_operation']
            previous_id = target.get('current_operation', {}).get('operation_id')
            _replace_current_operation(target, restored)
            target.get('saved_operations', {}).pop(operation_id, None)
            for key in ('production_requirement', 'current_requirement'):
                if snapshot.get(key) is None:
                    target.pop(key, None)
                else:
                    target[key] = snapshot[key]
            target['last_operation_switch'] = {'from_operation_id': previous_id, 'to_operation_id': operation_id, 'reason': reason.strip(), 'source': source.strip(), 'at': utc_now(), **({'legacy_readback': evidence} if evidence else {})}
            save_state(data, path)
            return copy.deepcopy(restored)

@_serialized_state_write
def restore_registered_operation(package: str | Path, *, operation_id: str, reason: str, source: str, direction_task_id: str | None=None, slots: list[str] | None=None, path: str | Path | None=None) -> dict[str, Any]:
    if not operation_id or not reason.strip() or (not source.strip()):
        raise GateError('REDACTED_208')
    try:
        from scripts.aheng_direction import _returned_creative_result
        from scripts.aheng_copy_authoring import inspect_model_call
    except ImportError:
        from aheng_direction import _returned_creative_result
        from aheng_copy_authoring import inspect_model_call
    data = load_state(path)
    target = _registered_package(data, package)
    root = Path(target['root']).resolve()
    current = target.get('current_operation', {})
    if direction_task_id:
        if current.get('operation_id') != operation_id:
            raise GateError('REDACTED_209')
        restored = _restore_copy_direction_binding(target, task_id=direction_task_id, slots=slots or [], reason=reason, source=source)
        save_state(data, path)
        return restored
    if current.get('operation_id') == operation_id:
        recovery = current.get('REDACTED_33', {})
        if recovery.get('restored_operation_id') == operation_id:
            return copy.deepcopy(current)
        restored = _restore_corrected_direction_binding(target, reason=reason, source=source)
        save_state(data, path)
        return restored
    if not current.get('paused') or current.get('kind') not in {'story', 'copy'}:
        raise GateError('REDACTED_210')
    evidence = target.get('evidence', {})
    if target.get('stage') != 'editing' or evidence.get('jianying_projects') or evidence.get('exports'):
        raise GateError('REDACTED_211')
    if any((root / 'REDACTED_144').glob('REDACTED_174')):
        raise GateError('REDACTED_212')
    snapshots = []
    for candidate in sorted((root / 'REDACTED_120').glob('REDACTED_213')):
        saved = _artifact_json(candidate) or {}
        operation = saved.get('operation', {})
        if saved.get('registration_only') is True and operation.get('operation_id') == operation_id and (Path(str(saved.get('package_root', ''))).resolve() == root) and (saved.get('package_name') == target['name']):
            snapshots.append((candidate, operation))
    if not snapshots or any((row[1] != snapshots[0][1] for row in snapshots[1:])):
        raise GateError('REDACTED_214')
    snapshot_path, prior = snapshots[0]
    slots = prior.get('scope_slots', [])
    if not slots or prior.get('kind') not in {'story', 'copy', 'full_production'} or any((not isinstance(slot, str) or not re.fullmatch(JIANYYING_SLOT_PATTERN, slot) for slot in slots)) or (prior.get('visual_layout') != DUAL_TRACK) or (current.get('visual_layout') != DUAL_TRACK) or (not set(current.get('scope_slots', [])) <= set(slots)):
        raise GateError('REDACTED_215')
    checked = [_registration_file_identity(snapshot_path)]
    task_ids = set()
    recompile_artifacts = {}
    mistaken_rejection = {'reason': current.get('user_text'), 'source': current.get('invoked_by')}
    for slot in slots:
        story_path = root / 'REDACTED_133' / f'{slot}_story.json'
        story = _artifact_json(story_path) or {}
        task_ids.add(str(story.get('direction_task_id', '')))
        checked.append(_registration_file_identity(story_path))
        rejection = story.get('workflow_rejection')
        if rejection:
            if slot not in current['scope_slots'] or rejection != mistaken_rejection:
                raise GateError(f'{slot}REDACTED_216')
            recompile_artifacts[str(story_path.resolve())] = {'identity': checked[-1], 'rejection': copy.deepcopy(rejection)}
        copy_path = root / 'REDACTED_143' / f'{slot}_copy.json'
        if copy_path.is_file():
            if (_artifact_json(copy_path) or {}).get('workflow_rejection'):
                raise GateError(f'{slot}REDACTED_217')
            checked.append(_registration_file_identity(copy_path))
    source_story_path = root / 'REDACTED_133' / 'source_story.json'
    if (_artifact_json(source_story_path) or {}).get('workflow_rejection'):
        raise GateError('REDACTED_218')
    checked.append(_registration_file_identity(source_story_path))
    if len(task_ids) != 1 or '' in task_ids or (not recompile_artifacts):
        raise GateError('REDACTED_219')
    task_id = next(iter(task_ids))
    if not re.fullmatch('REDACTED_164', task_id):
        raise GateError('REDACTED_220')
    request_path = root / 'REDACTED_120' / f'REDACTED_166{task_id}REDACTED_145'
    request_record = _artifact_json(request_path) or {}
    binding = request_record.get('direction_task_binding', {})
    creative_text = creative_requirement_from_quotes(prior['user_text'], prior.get('creative_user_quotes', []))
    creative_reference_samples = creative_reference_samples_from_quotes(prior['user_text'], prior.get('creative_reference_quotes', []))
    expected_identity = {'package_root': str(root), 'package_opened_at': str(target.get('opened_at', '')), 'requirement_text': creative_text, 'requirement_source': prior['invoked_by']}
    expected_requirement = {'text': creative_text}
    if prior.get('creative_modification'):
        expected_requirement['modification'] = prior['creative_modification']
    if binding.get('direction_task_id') != task_id or binding.get('identity') != expected_identity or set(binding.get('scope_slots', [])) != set(slots) or (request_record.get('request', {}).get('creative_input', {}).get('current_requirement') != expected_requirement) or (creative_reference_samples and request_record.get('request', {}).get('creative_input', {}).get('zigou_samples') != creative_reference_samples):
        raise GateError('REDACTED_221')
    checked.append(_registration_file_identity(request_path))
    returned = _returned_creative_result(root, binding, slots)
    if returned is None:
        raise GateError('REDACTED_222')
    checked.extend((_registration_file_identity(item) for item in (root / 'REDACTED_120' / f'REDACTED_168{task_id}REDACTED_145', returned[2])))
    replaced_requirement = target.get('production_requirement', {})
    replaced_task = str(replaced_requirement.get('direction_task_id', ''))
    if not replaced_task or replaced_task == task_id:
        raise GateError('REDACTED_223')
    if (root / 'REDACTED_120' / f'REDACTED_168{replaced_task}REDACTED_145').exists():
        raise GateError('REDACTED_224')
    ended_calls = []
    for record_path in sorted((root / 'REDACTED_120').glob('REDACTED_184')):
        record = _artifact_json(record_path) or {}
        if record.get('work_identity', {}).get('direction_task_id') != replaced_task:
            continue
        status = inspect_model_call(record_path, record)
        if status.get('state') not in {'ended_without_response', 'interrupted_without_response'}:
            raise GateError(f"REDACTED_225{record_path}REDACTED_226{status.get('state')}")
        ended_calls.append(_registration_file_identity(record_path))
    if not ended_calls:
        raise GateError('REDACTED_227')
    checked.extend(ended_calls)
    restored = copy.deepcopy(prior)
    restored['paused'] = copy.deepcopy(current['paused'])
    restored['REDACTED_33'] = {'restored_operation_id': operation_id, 'direction_task_id': task_id, 'replaced_operation': copy.deepcopy(current), 'replaced_requirement': copy.deepcopy(replaced_requirement), 'reason': reason.strip(), 'source': source.strip(), 'REDACTED_173': utc_now(), 'evidence_files': checked, 'REDACTED_163': recompile_artifacts}
    requirement = {'user_text': creative_text, 'scope_slots': list(slots), 'source': prior['invoked_by'], 'updated_at': prior['updated_at'], 'visual_layout': prior['visual_layout'], 'direction_task_id': task_id, 'direction_binding_origin': 'registered_task', 'direction_request_path': str(request_path), 'direction_response_path': str(returned[2])}
    if prior.get('creative_modification'):
        requirement['modification'] = copy.deepcopy(prior['creative_modification'])
    if prior.get('creative_reference_quotes'):
        requirement['creative_reference_quotes'] = copy.deepcopy(prior['creative_reference_quotes'])
    if prior.get('requested_voice_route'):
        requirement['requested_voice_route'] = prior['requested_voice_route']
    for identity in checked:
        if _registration_file_identity(Path(identity['path'])) != identity:
            raise GateError(f"REDACTED_228{identity['path']}")
    _replace_current_operation(target, restored)
    target['production_requirement'] = requirement
    target['current_requirement'] = {**{key: copy.deepcopy(value) for key, value in requirement.items() if key in {'scope_slots', 'source', 'visual_layout', 'direction_task_id', 'modification', 'requested_voice_route', 'creative_reference_quotes'}}, 'text': creative_text}
    save_state(data, path)
    return copy.deepcopy(restored)

def visual_layout_for_slots(package: str | Path, slots: Iterable[str]) -> str:
    target = _registered_package(load_state(), package)
    root = Path(target['root'])
    prior = target.get('current_operation', {})
    layouts = set()
    for slot in slots:
        plan_path = root / 'REDACTED_144' / f'{slot}REDACTED_145'
        plan = _artifact_json(plan_path) if plan_path.is_file() else {}
        layout = (plan or {}).get('project', {}).get('visual_layout')
        if not layout and slot in prior.get('scope_slots', []):
            layout = prior.get('visual_layout')
        layouts.add(resolve_visual_layout(layout, default=DUAL_TRACK))
    if len(layouts) > 1:
        raise GateError('REDACTED_229')
    return next(iter(layouts), DUAL_TRACK)

def visual_instruction_for_operation(operation: dict[str, Any], production_text: str, instruction: str='') -> str:
    registered = str(operation.get('user_text', '')).strip()
    explicit = str(instruction).strip()
    if explicit and explicit not in {registered, str(production_text).strip()}:
        return explicit
    if str(operation.get('kind', '')) == 'visual':
        return explicit or registered
    return ''

@_serialized_state_write
def pause_current_operation(package: str | Path, *, reason: str, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation')
    if not isinstance(operation, dict):
        raise GateError('REDACTED_230')
    operation['paused'] = {'at': utc_now(), 'reason': str(reason).strip() or 'REDACTED_231'}
    operation['updated_at'] = utc_now()
    save_state(data, path)
    return copy.deepcopy(operation['paused'])

def _artifact_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None

def _legacy_direction_binding(target: dict[str, Any], requirement: dict[str, Any]) -> dict[str, Any]:
    package_root = Path(str(target.get('root', ''))).expanduser().resolve()
    requirement_text = str(requirement.get('user_text', requirement.get('text', ''))).strip()
    explicit_ids: set[str] = set()
    formal_artifacts: list[str] = []
    for story_path in sorted((package_root / 'REDACTED_133').glob('REDACTED_232')):
        if story_path.name == 'source_story.json':
            continue
        story = _artifact_json(story_path)
        if not isinstance(story, dict) or story.get('workflow_rejection'):
            continue
        task_id = str(story.get('direction_task_id', '')).strip()
        if task_id:
            explicit_ids.add(task_id)
        copy_path = package_root / 'REDACTED_143' / story_path.name.replace('_story.json', '_copy.json')
        saved_copy = _artifact_json(copy_path) if copy_path.is_file() else None
        receipt = saved_copy.get('REDACTED_233') if isinstance(saved_copy, dict) else None
        current_requirement = receipt.get('current_requirement') if isinstance(receipt, dict) else None
        if isinstance(current_requirement, dict) and str(current_requirement.get('text', '')).strip() == requirement_text and (not saved_copy.get('workflow_rejection')):
            formal_artifacts.extend((str(story_path), str(copy_path)))
    matching_results: list[tuple[Path, dict[str, Any]]] = []
    runtime = package_root / 'REDACTED_120'
    for result_path in sorted(runtime.glob('REDACTED_234')):
        saved = _artifact_json(result_path)
        if not isinstance(saved, dict):
            continue
        request = saved.get('request')
        creative_input = request.get('creative_input') if isinstance(request, dict) else None
        current_requirement = creative_input.get('current_requirement') if isinstance(creative_input, dict) else None
        if not isinstance(current_requirement, dict) or str(current_requirement.get('text', '')).strip() != requirement_text:
            continue
        matching_results.append((result_path, saved))
        saved_binding = saved.get('direction_task_binding')
        task_id = str(saved_binding.get('direction_task_id', '')).strip() if isinstance(saved_binding, dict) else ''
        if task_id:
            explicit_ids.add(task_id)
    matching_responses: list[tuple[Path, dict[str, Any]]] = []
    for response_path in sorted(runtime.glob('REDACTED_235')):
        saved = _artifact_json(response_path)
        if not isinstance(saved, dict):
            continue
        requests = saved.get('requests')
        if not isinstance(requests, list) or not any((isinstance(row, dict) and requirement_text in str(row.get('prompt', '')) for row in requests)):
            continue
        matching_responses.append((response_path, saved))
        work = saved.get('work_identity')
        task_id = str(work.get('direction_task_id', '')).strip() if isinstance(work, dict) else ''
        if task_id:
            explicit_ids.add(task_id)
    if len(explicit_ids) > 1:
        raise GateError('REDACTED_236' + ','.join(sorted(explicit_ids)))
    result_path = ''
    if matching_results:
        distinct_results = {json.dumps({'request': saved.get('request'), 'result': saved.get('result')}, ensure_ascii=False, sort_keys=True) for _path, saved in matching_results}
        if len(distinct_results) == 1:
            result_path = str(matching_results[0][0])
    response_path = str(matching_responses[0][0]) if len(matching_responses) == 1 else ''
    if explicit_ids:
        task_id = next(iter(explicit_ids))
    else:
        evidence = {'package_root': str(package_root), 'package_opened_at': str(target.get('opened_at', '')), 'requirement_text': requirement_text, 'formal_artifacts': formal_artifacts, 'result_request_identities': [str(saved.get('request', {}).get('prompt', '')) for _path, saved in matching_results if isinstance(saved.get('request'), dict)], 'response_request_identities': [str(saved.get('requests', [{}])[0].get('request_identity', '')) for _path, saved in matching_responses if isinstance(saved.get('requests'), list) and saved.get('requests') and isinstance(saved['requests'][0], dict)]}
        encoded = json.dumps(evidence, ensure_ascii=False, sort_keys=True).encode('utf-8')
        task_id = 'REDACTED_237' + hashlib.sha256(encoded).hexdigest()[:17]
    recovered = {'direction_task_id': task_id, 'direction_binding_origin': 'legacy_artifacts'}
    if result_path:
        recovered['direction_result_path'] = result_path
    elif matching_results:
        recovered['direction_result_candidates'] = [str(path) for path, _saved in matching_results]
    if response_path:
        recovered['direction_response_path'] = response_path
    elif matching_responses:
        recovered['direction_response_candidates'] = [str(path) for path, _saved in matching_responses]
    return recovered

def retained_direction_binding_for_operation(operation, slot=None):
    recovery = operation.get('REDACTED_33', {})
    if recovery.get('kind') != 'retained_copy_direction':
        return {}
    scope = recovery.get('scope_slots', [])
    if slot is not None and slot not in scope:
        return {}
    if recovery.get('restored_operation_id') != operation.get('operation_id') or not set(scope).issubset(operation.get('scope_slots', [])):
        raise GateError('REDACTED_238')
    return copy.deepcopy(recovery['direction_task_binding'])

@_serialized_state_write
def direction_task_binding_for_package(package: str | Path, *, slot: str | None=None, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation', {})
    retained = retained_direction_binding_for_operation(operation, slot)
    if slot is None and retained and (set(operation.get('scope_slots', [])) != set(retained.get('scope_slots', []))):
        retained = {}
    if retained:
        return retained
    requirement = target.get('production_requirement')
    if not isinstance(requirement, dict):
        requirement = target.get('current_requirement')
    if not isinstance(requirement, dict):
        raise GateError(f"REDACTED_122{target['name']}REDACTED_239")
    text = str(requirement.get('user_text', requirement.get('text', ''))).strip()
    preview_only = _read_only_story_request(text)
    restored_from = 'REDACTED_124'
    restored_record: dict[str, str] = {}
    if preview_only:
        restored_record = _saved_production_requirement(target)
        if restored_record:
            text = restored_record['text']
            restored_from = 'saved_direction_request'
    if not text:
        raise GateError(f"REDACTED_122{target['name']}REDACTED_240")
    task_id = str(requirement.get('direction_task_id', '')).strip()
    if restored_record.get('direction_task_id'):
        task_id = restored_record['direction_task_id']
    if not task_id:
        recovered = _legacy_direction_binding(target, requirement)
        if target.get('production_requirement') is not requirement:
            migrated = copy.deepcopy(requirement)
            if 'user_text' not in migrated:
                migrated['user_text'] = text
            target['production_requirement'] = migrated
            requirement = migrated
        requirement.update(recovered)
        compatibility = target.get('current_requirement')
        if isinstance(compatibility, dict):
            compatibility['direction_task_id'] = recovered['direction_task_id']
        save_state(data, path)
        task_id = str(recovered['direction_task_id'])
    root = Path(str(target.get('root', package))).expanduser().resolve()
    identity_payload = {'package_root': str(root), 'package_opened_at': str(target.get('opened_at', '')), 'requirement_text': text, 'requirement_source': str(requirement.get('source', 'user_message'))}
    binding = {'direction_task_id': task_id, 'identity': identity_payload, 'scope_slots': list(target.get('required_slots', []) if preview_only and target.get('required_slots') else requirement.get('scope_slots', [])), 'requirement_restored_from': restored_from}
    for field in ('direction_binding_origin', 'direction_rejected_task_id', 'direction_result_path', 'direction_response_path', 'direction_request_path'):
        if requirement.get(field):
            binding[field] = str(requirement[field])
    if restored_record.get('direction_request_path'):
        binding['direction_request_path'] = restored_record['direction_request_path']
    for field in ('direction_result_candidates', 'direction_response_candidates'):
        if isinstance(requirement.get(field), list):
            binding[field] = [str(value) for value in requirement[field]]
    return binding

@_serialized_state_write
def renew_rejected_direction_task_binding(package: str | Path, *, expected_task_id: str, scope_slots: Iterable[str], path: str | Path | None=None) -> str:
    task_id = str(expected_task_id).strip()
    slots = sorted({str(slot).strip().upper() for slot in scope_slots if str(slot).strip()}, key=_slot_sort_key)
    if not task_id or not slots:
        raise GateError('REDACTED_241')
    data = load_state(path)
    target = _registered_package(data, package)
    requirement = target.get('production_requirement')
    if not isinstance(requirement, dict):
        requirement = target.get('current_requirement')
    if not isinstance(requirement, dict):
        raise GateError(f"REDACTED_122{target['name']}REDACTED_239")
    current_task_id = str(requirement.get('direction_task_id', '')).strip()
    if current_task_id != task_id:
        raise GateError(f"REDACTED_242{task_id}REDACTED_243{current_task_id or 'REDACTED_244'}")
    registered_slots = sorted({str(slot).strip().upper() for slot in requirement.get('scope_slots', []) if str(slot).strip()}, key=_slot_sort_key)
    if slots != registered_slots:
        raise GateError(f'REDACTED_245{registered_slots}REDACTED_246{slots}')
    operation = target.get('current_operation')
    if isinstance(operation, dict) and operation.get('REDACTED_33'):
        raise GateError('REDACTED_247')
    root = Path(str(target.get('root', package))).expanduser().resolve()
    configured_result = str(requirement.get('direction_result_path', '')).strip()
    result_path = Path(configured_result).expanduser().resolve() if configured_result else root / 'REDACTED_120' / f'REDACTED_168{task_id}REDACTED_145'
    raw_rejected = False
    if result_path.is_file():
        saved_result = _artifact_json(result_path)
        raw_rejected = bool(isinstance(saved_result, dict) and isinstance(saved_result.get('workflow_rejection'), dict))
    formal_rejected = False
    retained_slots = []
    for slot in slots:
        story_path = root / 'REDACTED_133' / f'{slot}_story.json'
        story = _artifact_json(story_path) if story_path.is_file() else None
        if isinstance(story, dict) and str(story.get('direction_task_id', '')).strip() == task_id and isinstance(story.get('workflow_rejection'), dict):
            formal_rejected = True
        elif isinstance(story, dict) and str(story.get('direction_task_id', '')).strip() == task_id and (not story.get('workflow_rejection')):
            document = _artifact_json(root / 'REDACTED_143' / f'{slot}_copy.json') or {}
            projections = [row.get('projection') for row in document.get('REDACTED_169', {}).get('inputs', []) if row.get('consumes') == 'direction']
            if document.get('script') and (not document.get('workflow_rejection')) and (len(projections) == 1) and isinstance(projections[0], dict) and (projections[0].get('direction_task_id') == task_id) and (projections[0].get('delivery_story', {}).get('slot') == slot):
                retained_slots.append(slot)
    if not raw_rejected and (not formal_rejected):
        raise GateError('REDACTED_248')
    if formal_rejected and retained_slots:
        _restore_copy_direction_binding(target, task_id=task_id, slots=retained_slots, reason='REDACTED_249', source='direction_rejection_renewal')
    new_task_id = 'REDACTED_250' + secrets.token_hex(12)
    stale_binding_fields = ('direction_result_path', 'direction_response_path', 'direction_request_path', 'direction_result_candidates', 'direction_response_candidates')
    requirement['direction_task_id'] = new_task_id
    requirement['direction_rejected_task_id'] = task_id
    requirement['direction_binding_origin'] = 'registered_task'
    for field in stale_binding_fields:
        requirement.pop(field, None)
    compatibility = target.get('current_requirement')
    if isinstance(compatibility, dict):
        compatibility['direction_task_id'] = new_task_id
        compatibility['direction_rejected_task_id'] = task_id
        for field in stale_binding_fields:
            compatibility.pop(field, None)
    save_state(data, path)
    return new_task_id

@_serialized_state_write
def renew_stale_direction_task_binding(package: str | Path, *, expected_task_id: str, scope_slots: Iterable[str], changed_business_inputs: Iterable[str], path: str | Path | None=None) -> str:
    task_id = str(expected_task_id).strip()
    slots = sorted({str(slot).strip().upper() for slot in scope_slots if str(slot).strip()}, key=_slot_sort_key)
    changed = sorted({str(value).strip() for value in changed_business_inputs if str(value).strip()})
    allowed_changes = {'dialogue_events', 'zigou_samples', 'current_requirement', 'current_story_scripts', 'store_facts', 'writing_contract'}
    if not task_id or not slots or (not changed) or (not set(changed) <= allowed_changes):
        raise GateError('REDACTED_251')
    data = load_state(path)
    target = _registered_package(data, package)
    requirement = target.get('production_requirement')
    if not isinstance(requirement, dict):
        requirement = target.get('current_requirement')
    if not isinstance(requirement, dict):
        raise GateError(f"REDACTED_122{target['name']}REDACTED_239")
    current_task_id = str(requirement.get('direction_task_id', '')).strip()
    if current_task_id != task_id:
        raise GateError(f"REDACTED_252{task_id}REDACTED_243{current_task_id or 'REDACTED_244'}")
    registered_slots = sorted({str(slot).strip().upper() for slot in requirement.get('scope_slots', []) if str(slot).strip()}, key=_slot_sort_key)
    if slots != registered_slots:
        raise GateError(f'REDACTED_253{registered_slots}REDACTED_246{slots}')
    operation = target.get('current_operation')
    if not isinstance(operation, dict) or operation.get('REDACTED_33'):
        raise GateError('REDACTED_254')
    root = Path(str(target.get('root', package))).expanduser().resolve()
    configured_request = str(requirement.get('direction_request_path', '')).strip()
    request_path = Path(configured_request).expanduser().resolve() if configured_request else root / 'REDACTED_120' / f'REDACTED_166{task_id}REDACTED_145'
    if not request_path.is_file():
        raise GateError('REDACTED_255')
    request_record = _artifact_json(request_path)
    if not isinstance(request_record, dict) or str(request_record.get('direction_task_id', '')).strip() != task_id:
        raise GateError('REDACTED_256')
    if 'writing_contract' in changed:
        try:
            from scripts.aheng_creative_authoring import CREATIVE_CONTRACT_VERSION
            from scripts.aheng_copy_authoring import inspect_model_call
        except ImportError:
            from aheng_creative_authoring import CREATIVE_CONTRACT_VERSION
            from aheng_copy_authoring import inspect_model_call
        previous_version = request_record.get('request', {}).get('contract_version')
        if previous_version == CREATIVE_CONTRACT_VERSION:
            raise GateError('REDACTED_257')
        ended_calls = []
        for response_path in sorted((root / 'REDACTED_120').glob('REDACTED_184')):
            response = _artifact_json(response_path) or {}
            work_identity = response.get('work_identity', {})
            if work_identity.get('direction_task_id') != task_id:
                continue
            if isinstance(response.get('response_text'), str) and response['response_text'].strip():
                raise GateError('REDACTED_258')
            status = inspect_model_call(response_path, response)
            if status.get('state') not in {'ended_without_response', 'interrupted_without_response'}:
                raise GateError(f"REDACTED_259{response_path}REDACTED_226{status.get('state')}")
            ended_calls.append(response_path)
        if not ended_calls:
            raise GateError('REDACTED_260')
    if 'store_facts' in changed:
        try:
            from scripts.tts_writing_facts import direction_facts_need_refresh
        except ImportError:
            from tts_writing_facts import direction_facts_need_refresh
        if operation.get('delivery_target') != 'script' or not direction_facts_need_refresh(root, task_id):
            raise GateError('REDACTED_261')
    new_task_id = 'REDACTED_250' + secrets.token_hex(12)
    stale_binding_fields = ('direction_result_path', 'direction_response_path', 'direction_request_path', 'direction_result_candidates', 'direction_response_candidates')
    requirement['direction_task_id'] = new_task_id
    requirement['direction_binding_origin'] = 'registered_task'
    for field in stale_binding_fields:
        requirement.pop(field, None)
    compatibility = target.get('current_requirement')
    if isinstance(compatibility, dict):
        compatibility['direction_task_id'] = new_task_id
        for field in stale_binding_fields:
            compatibility.pop(field, None)
    save_state(data, path)
    return new_task_id

@_serialized_state_write
def resume_current_operation(package: str | Path, *, delivery_target: str | None=None, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation')
    if not isinstance(operation, dict):
        raise GateError('REDACTED_262')
    if delivery_target is not None:
        if delivery_target not in {'script', 'project', 'export'}:
            raise GateError('REDACTED_263')
        operation['delivery_target'] = delivery_target
    previous = operation.pop('paused', None)
    operation['updated_at'] = utc_now()
    save_state(data, path)
    return {'resumed': isinstance(previous, dict), 'previous_pause': copy.deepcopy(previous)}

@_serialized_state_write
def record_user_transcription_authorization(package: str | Path, *, authorization_id: str, user_message_id: str, user_quote: str, event_id: str, original_text_version: str, operation_id: str, character_start: int, character_end: int, corrected_text: str, corrected_speech_role: str='', take_status: str='', dialect_terms: list[str] | None=None, dialect_scope: str='package', path: str | Path | None=None) -> dict[str, Any]:
    fields = {'authorization_id': str(authorization_id).strip(), 'user_message_id': str(user_message_id).strip(), 'user_quote': str(user_quote).strip(), 'event_id': str(event_id).strip(), 'original_text_version': str(original_text_version).strip(), 'operation_id': str(operation_id).strip(), 'character_start': int(character_start), 'character_end': int(character_end), 'corrected_text': str(corrected_text)}
    corrected_speech_role = str(corrected_speech_role).strip()
    if take_status:
        if take_status not in {'successful', 'failed', 'visual_only'}:
            raise GateError('REDACTED_264')
        fields['take_status'] = take_status
    if dialect_terms:
        if any((not isinstance(t, str) or not t.strip() or t not in corrected_text for t in dialect_terms)):
            raise GateError('REDACTED_265')
        fields['dialect_terms'] = list(dict.fromkeys(dialect_terms))
        if dialect_scope not in {'package', 'global'}:
            raise GateError('REDACTED_266')
        fields['dialect_scope'] = dialect_scope
    if corrected_speech_role:
        fields['corrected_speech_role'] = corrected_speech_role
    if not all((str(fields[key]).strip() for key in ('authorization_id', 'user_message_id', 'user_quote', 'event_id', 'original_text_version', 'operation_id'))) or fields['character_start'] < 0 or fields['character_end'] < fields['character_start']:
        raise GateError('REDACTED_267')
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation')
    if not isinstance(operation, dict):
        raise GateError('REDACTED_268')
    bound_operation = current_operation_for_package(package, path=path)
    if str(bound_operation.get('operation_id', '')) != fields['operation_id']:
        raise GateError('REDACTED_269')
    if fields['event_id'].startswith('REDACTED_270'):
        try:
            from scripts.aheng_speech_events import query_indexed_speech_source, transcription_correction_range_valid
        except ImportError:
            from aheng_speech_events import query_indexed_speech_source, transcription_correction_range_valid
        root = Path(str(target['root'])).resolve()
        event = query_indexed_speech_source(root, event_id=fields['event_id'])
        if not event.get('found') or event['text_version'] != fields['original_text_version'] or (not transcription_correction_range_valid(event['current_text'], fields['character_start'], fields['character_end'], fields['corrected_text'])):
            raise GateError('REDACTED_271')
        fields['source_identity'] = event['source_identity']
    if (fields['character_end'] == fields['character_start'] or corrected_speech_role) and (not fields['event_id'].startswith('REDACTED_270')):
        try:
            from scripts.aheng_speech_events import query_saved_speech_event, transcription_correction_range_valid
        except ImportError:
            from aheng_speech_events import query_saved_speech_event, transcription_correction_range_valid
        root = Path(str(target.get('root', ''))).expanduser().resolve()
        materials = json.loads((root / 'REDACTED_133' / 'materials.json').read_text(encoding='utf-8-sig'))
        event = query_saved_speech_event(root, materials, event_id=fields['event_id'])
        valid_event = event.get('found') and event.get('text_version') == fields['original_text_version'] and transcription_correction_range_valid(str(event.get('current_text', '')), fields['character_start'], fields['character_end'], fields['corrected_text'])
        if fields['character_end'] == fields['character_start'] and (not valid_event):
            raise GateError('REDACTED_272')
        if corrected_speech_role and (not valid_event or event.get('speech_role') != 'ambient_speech' or corrected_speech_role != 'story_dialogue' or (not event.get('transcription_correction'))):
            raise GateError('REDACTED_273')
    fields['package'] = str(target.get('name', ''))
    fields['package_root'] = str(Path(str(target.get('root', ''))).expanduser().resolve())
    authorizations = operation.setdefault('user_confirmations', {})
    if not isinstance(authorizations, dict):
        raise GateError('REDACTED_274')
    saved = authorizations.get(fields['authorization_id'])
    record = {**fields, 'REDACTED_173': utc_now()}
    if isinstance(saved, dict) and any((saved.get(key) != value for key, value in fields.items())):
        raise GateError('REDACTED_275')
    authorizations[fields['authorization_id']] = saved or record
    save_state(data, path)
    return copy.deepcopy(authorizations[fields['authorization_id']])

@_serialized_state_write
def mark_text_correction_exports_superseded(package: str | Path, *, slots: list[str], event_id: str, authorization_id: str, path: str | Path | None=None) -> dict[str, Any]:
    selected = {str(slot).strip().upper() for slot in slots if str(slot).strip()}
    data = load_state(path)
    target = _registered_package(data, package)
    evidence = target.setdefault('evidence', {})
    exports = evidence.get('exports', {})
    if not isinstance(exports, dict):
        raise GateError('REDACTED_276')
    retained: dict[str, Any] = {}
    superseded: list[dict[str, Any]] = []
    for name, item in exports.items():
        item_slot = ''
        if isinstance(item, dict):
            project = item.get('jianying_project', {})
            if isinstance(project, dict):
                item_slot = str(project.get('slot', '')).strip().upper()
        if not item_slot:
            stem = Path(str(name)).stem.upper()
            item_slot = next((slot for slot in selected if stem.endswith(slot)), '')
        if item_slot in selected:
            superseded.append({'slot': item_slot, 'event_id': event_id, 'authorization_id': authorization_id, 'superseded_at': utc_now(), 'export': copy.deepcopy(item)})
        else:
            retained[name] = item
    evidence['exports'] = retained
    if superseded:
        evidence.setdefault('superseded_exports', []).extend(superseded)
        target['stage'] = 'editing'
    for key in ('copy_qa', 'subtitle_qa', 'caption_qa'):
        evidence.pop(key, None)
    save_state(data, path)
    return {'superseded': superseded, 'preserved_visual_qa': 'visual_qa' in evidence}

def _process_is_alive(pid: int, started_at: str) -> bool:
    import psutil
    if pid <= 0:
        return False
    try:
        return psutil.Process(pid).create_time() <= datetime.fromisoformat(started_at).timestamp()
    except psutil.NoSuchProcess:
        return False
    except (psutil.AccessDenied, ValueError, OSError):
        return True

@_serialized_state_write
def reserve_material_observation_call(package: str | Path, *, work_identity: str, model_selection: str, targets: dict[str, list[str]], semantic_change: bool, path: str | Path | None=None) -> dict[str, Any]:
    work_identity = str(work_identity).strip()
    model_selection = str(model_selection).strip() or 'configured_default'
    if not work_identity:
        raise GateError('REDACTED_277')
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation')
    if not isinstance(operation, dict):
        raise GateError('REDACTED_278')
    observation = operation.setdefault('material_observation', {})
    if not isinstance(observation, dict):
        raise GateError('REDACTED_279')
    saved_model = str(observation.get('model_selection', '')).strip()
    if saved_model and saved_model != model_selection:
        raise GateError('REDACTED_280')
    observation['model_selection'] = saved_model or model_selection
    requests = observation.setdefault('requests', {})
    if not isinstance(requests, dict):
        raise GateError('REDACTED_281')
    existing = requests.get(work_identity)
    try:
        from scripts import aheng_copy_authoring as model_calls
    except ImportError:
        import aheng_copy_authoring as model_calls
    if isinstance(existing, dict):
        status = str(existing.get('status', ''))
        owner_pid = int(existing.get('owner_pid', 0) or 0)
        raw_return_saved = existing.get('raw_return_saved') is True
        if status == 'completed' or raw_return_saved:
            return {'reserved': False, 'reason': 'completed' if status == 'completed' else 'returned_uncompiled', 'REDACTED_282': copy.deepcopy(existing), 'call_count': int(observation.get('call_count', 0))}
        owner_active = False
        if status == 'in_progress':
            root = Path(str(target['root']))
            response_path = model_calls.saved_response_record_for_work(root / 'REDACTED_120' / f'REDACTED_283{work_identity}REDACTED_145', {'kind': 'material_observation', 'work_id': work_identity, 'targets': targets})
            if response_path is not None:
                call = model_calls.inspect_model_call(response_path)
                if call.get('state') in {'ended_without_response', 'interrupted_without_response'} and (not call['retryable']):
                    raise GateError('REDACTED_284' + json.dumps(call, ensure_ascii=False))
                owner_active = call.get('state') not in {'ended_without_response', 'interrupted_without_response'}
            elif isinstance(existing.get('owner'), dict):
                owner_active = model_calls.model_process_alive(existing['owner']) is not False
            else:
                owner_active = _process_is_alive(owner_pid, str(existing.get('started_at', '')))
        if owner_active:
            return {'reserved': False, 'reason': 'in_progress', 'REDACTED_282': copy.deepcopy(existing), 'call_count': int(observation.get('call_count', 0))}
    if not semantic_change:
        return {'reserved': False, 'reason': 'no_new_semantic_input', 'REDACTED_282': copy.deepcopy(existing) if isinstance(existing, dict) else {}, 'call_count': int(observation.get('call_count', 0))}
    now = utc_now()
    row = {'work_identity': work_identity, 'status': 'in_progress', 'owner_pid': os.getpid(), 'owner': model_calls.model_process_identity(), 'targets': {str(key): sorted((str(value) for value in values)) for key, values in targets.items()}, 'started_at': now, 'updated_at': now, 'attempt_count': int(existing.get('attempt_count', 0)) + 1 if isinstance(existing, dict) else 1}
    requests[work_identity] = row
    observation['call_count'] = int(observation.get('call_count', 0)) + 1
    observation['updated_at'] = now
    operation['updated_at'] = now
    save_state(data, path)
    return {'reserved': True, 'reason': 'new_semantic_input', 'REDACTED_282': copy.deepcopy(row), 'call_count': int(observation['call_count'])}

@_serialized_state_write
def finish_material_observation_call(package: str | Path, *, work_identity: str, elapsed_seconds: float, raw_return_saved: bool, error: str='', path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation')
    if not isinstance(operation, dict):
        raise GateError('REDACTED_278')
    observation = operation.get('material_observation')
    requests = observation.get('requests') if isinstance(observation, dict) else None
    row = requests.get(work_identity) if isinstance(requests, dict) else None
    if not isinstance(row, dict):
        raise GateError('REDACTED_285')
    now = utc_now()
    row['status'] = 'completed' if raw_return_saved else 'failed'
    row['raw_return_saved'] = bool(raw_return_saved)
    row['elapsed_seconds'] = round(max(0.0, float(elapsed_seconds)), 3)
    row['updated_at'] = now
    row.pop('owner_pid', None)
    row.pop('owner', None)
    if error:
        row['error'] = str(error)
    assert isinstance(observation, dict)
    observation['model_elapsed_seconds'] = round(float(observation.get('model_elapsed_seconds', 0.0)) + max(0.0, float(elapsed_seconds)), 3)
    observation['updated_at'] = now
    operation['updated_at'] = now
    save_state(data, path)
    return copy.deepcopy(row)

@_serialized_state_write
def record_material_compile(package: str | Path, *, elapsed_seconds: float, succeeded: bool, error: str='', path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation')
    if not isinstance(operation, dict):
        raise GateError('REDACTED_278')
    observation = operation.setdefault('material_observation', {})
    if not isinstance(observation, dict):
        raise GateError('REDACTED_279')
    now = utc_now()
    observation['compile_count'] = int(observation.get('compile_count', 0)) + 1
    observation['compile_elapsed_seconds'] = round(float(observation.get('compile_elapsed_seconds', 0.0)) + max(0.0, float(elapsed_seconds)), 3)
    observation['last_compile'] = {'status': 'completed' if succeeded else 'failed', 'elapsed_seconds': round(max(0.0, float(elapsed_seconds)), 3), 'error': str(error) if error else None, 'updated_at': now}
    observation['updated_at'] = now
    operation['updated_at'] = now
    save_state(data, path)
    return copy.deepcopy(observation)

def _validate_cloud_cut_target(target: dict[str, Any], requested_slot: str | None, operation_id: str, replace_existing_plan: bool, allow_unaccepted_replacement: bool=False) -> str:
    explicit = str(requested_slot or '').strip().upper()
    if not explicit or not _is_controlled_slot(explicit):
        raise GateError('REDACTED_286')
    existing = target.get('current_operation')
    same_operation = isinstance(existing, dict) and bool(operation_id) and (existing.get('operation_id') == operation_id)
    if same_operation:
        if existing.get('kind') != 'cloud_cut_tts':
            raise GateError('REDACTED_287')
        if existing.get('scope_slots') != [explicit]:
            raise GateError('REDACTED_288')
    plan = Path(target['root']) / 'REDACTED_144' / f'{explicit}REDACTED_145'
    stage = str(target.get('stage', ''))
    known_slots = {str(slot).strip().upper() for slot in [*(target.get('required_slots') or []), *(target.get('extra_slots') or [])] if str(slot).strip()}
    if not same_operation and stage not in CLOUD_CUT_APPENDABLE_STAGES:
        raise GateError('REDACTED_289')
    if not same_operation and stage != 'editing' and (explicit in known_slots or plan.is_file()) and (not (replace_existing_plan and allow_unaccepted_replacement)):
        raise GateError('REDACTED_290')
    if plan.is_file() and (not replace_existing_plan) and (not same_operation):
        raise GateError(f'REDACTED_291{explicit}REDACTED_292')
    return explicit

def preflight_cloud_cut_target(package: str | Path, *, requested_slot: str, operation_id: str, replace_existing_plan: bool=False, allow_unaccepted_replacement: bool=False, path: str | Path | None=None) -> str:
    return _validate_cloud_cut_target(_registered_package(load_state(path), package), requested_slot, operation_id, replace_existing_plan, allow_unaccepted_replacement)

def locked_cloud_script_source(operation: dict[str, Any]) -> Path | None:
    identity = operation.get('locked_script_identity')
    if identity is None:
        return None
    if not isinstance(identity, dict) or operation.get('requested_voice_route') != 'tts_only':
        raise GateError('REDACTED_293')
    script_path = Path(str(identity.get('path', ''))).expanduser().resolve()
    if not script_path.is_file():
        raise GateError('REDACTED_294')
    stat = script_path.stat()
    if identity != {'path': str(script_path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}:
        raise GateError('REDACTED_295')
    return script_path

def _approved_voice_bundle(source: Path, evidence: dict, instruction: str, quote: str, approval: dict) -> dict:
    from zipfile import ZipFile
    answer = re.fullmatch('REDACTED_296', approval['text'], re.S)
    if not answer or quote not in instruction.splitlines():
        raise GateError('REDACTED_297')
    replies = [r for r in json.loads(answer[1]) if r.get('answer') == quote]
    if len(replies) != 1 or not re.search('REDACTED_298', quote) or re.search('REDACTED_299', quote):
        raise GateError('REDACTED_300')
    reply = replies[0]
    name, call, idx = json.loads(reply['REDACTED_301'])
    if name != 'request_user_input_async' or type(idx) is not int or idx < 0:
        raise GateError('REDACTED_302')
    bundle = Path(evidence['archive']).resolve(strict=True)
    shown = question = None
    accepted = False
    with Path(approval['session_path']).open(encoding='utf8') as stream:
        for n, line in enumerate(stream, 1):
            if n >= approval['line_number']:
                break
            event = json.loads(line)
            p = event.get('payload', {})
            if event.get('type') != 'response_item':
                continue
            if p.get('type') == 'message' and p.get('role') == 'assistant' and (p.get('id') == evidence['assistant_message_id']):
                if any((f'(<{bundle.as_posix()}>)' in c.get('text', '') for c in p['content'] if c.get('type') == 'output_text')):
                    shown = event
            if p.get('call_id') == call and p.get('type') == 'function_call' and (p.get('name') == name) and shown:
                question = json.loads(p['arguments'])['questions'][idx]
            if question and p.get('call_id') == call and (p.get('type') == 'function_call_output'):
                accepted = json.loads(p['output']).get('accepted') is True
    if not accepted or question['title'] != reply['question']:
        raise GateError('REDACTED_303')
    options = [option for option in question['options'] if re.match('REDACTED_304', option)]
    if len(options) != 1:
        raise GateError('REDACTED_305')
    files = re.sub('REDACTED_304', '', options[0]).split('REDACTED_103')
    if source.name not in files or len(set(files)) != len(files):
        raise GateError('REDACTED_306')
    index = files.index(source.name)
    wav = source.with_suffix('REDACTED_307').resolve(strict=True)
    shown_time = datetime.fromisoformat(shown['timestamp']).timestamp()
    if any((max(f.stat().st_mtime, getattr(f.stat(), 'st_birthtime', 0)) > shown_time for f in (bundle, source, wav))):
        raise GateError('REDACTED_308')
    with ZipFile(bundle) as z:
        voices = [item for item in z.namelist() if item.endswith('REDACTED_307')]
        docs = [item for item in z.namelist() if item.endswith('REDACTED_309')]
        if len(voices) != len(files) or len(docs) != 1 or wav.read_bytes() != z.read(voices[index]):
            raise GateError('REDACTED_310')
        sections = re.split('REDACTED_311', z.read(docs[0]).decode('utf-8-sig'), flags=re.M)[1:]
        if len(sections) != len(files) or not re.match('REDACTED_312', voices[index]) or (not sections[index].startswith(voices[index].split('-')[0] + '\u3000')):
            raise GateError('REDACTED_313')
        lines = re.findall('REDACTED_314', sections[index], re.M)
    body = source.read_text(encoding='utf-8-sig').strip()

    def spoken(s):
        return re.sub('REDACTED_315', '', s)
    if not lines or not spoken(body) or spoken(''.join(lines)) != spoken(body):
        raise GateError('REDACTED_316')
    return {'kind': 'confirmed_voice_bundle', 'user_message_id': approval['message_id'], 'user_quote': quote, 'REDACTED_317': approval['REDACTED_318'], 'session_path': approval['session_path'], 'question_id': reply['REDACTED_301'], 'batch_option': options[0], 'assistant_message_id': evidence['assistant_message_id'], 'archive': str(bundle), 'archive_sha256': hashlib.sha256(bundle.read_bytes()).hexdigest(), 'member': voices[index], 'body_sha256': hashlib.sha256(body.encode()).hexdigest(), 'audio_identity': {'path': str(wav), 'bytes': wav.stat().st_size, 'modified_ns': wav.stat().st_mtime_ns}}

def _approved_conversation_script(source: Path, instruction: str, quote: str) -> dict[str, Any] | None:
    evidence_path = source.with_name(source.name + '.approval.json')
    if not evidence_path.is_file():
        return None
    evidence = json.loads(evidence_path.read_text(encoding='utf-8-sig'))
    if evidence.get('schema_version') != 1 or not quote.strip() or evidence.get('user_quote') != quote or (quote not in instruction):
        raise GateError('REDACTED_319')
    try:
        from scripts.aheng_user_evidence import _find_user_message
    except ImportError:
        from aheng_user_evidence import _find_user_message
    approval = _find_user_message(str(evidence.get('user_message_id', '')))
    if quote not in approval['authorized_text']:
        raise GateError('REDACTED_320')
    if evidence.get('kind') == 'confirmed_voice_bundle':
        return _approved_voice_bundle(source, evidence, instruction, quote, approval)
    sources = {}
    session_path = Path(approval['session_path'])
    with session_path.open(encoding='utf-8') as handle:
        for number, raw in enumerate(handle, 1):
            if number >= approval['line_number']:
                break
            record = json.loads(raw)
            item = record.get('payload', {})
            if record.get('type') != 'response_item' or item.get('role') != 'assistant' or item.get('phase') not in {'final', 'final_answer'}:
                continue
            text = ''.join((row.get('text', '') for row in item.get('content', []) if row.get('type') in {'output_text', 'text'}))
            sources[item.get('id', '')] = {'text': text, 'line_number': number, 'REDACTED_318': hashlib.sha256(raw.rstrip('\r\n').encode('utf-8')).hexdigest()}
    parts = evidence.get('parts')
    if not isinstance(parts, list) or not parts:
        raise GateError('REDACTED_321')
    texts, receipts = ([], [])
    for part in parts:
        if not isinstance(part, dict) or set(part) != {'assistant_message_id', 'text'}:
            raise GateError('REDACTED_322')
        original = sources.get(part['assistant_message_id'])
        text = part['text']
        if not original or not isinstance(text, str) or (not text.strip()) or (text not in original['text']):
            raise GateError('REDACTED_323')
        texts.append(text)
        receipts.append({'assistant_message_id': part['assistant_message_id'], 'line_number': original['line_number'], 'REDACTED_318': original['REDACTED_318'], 'text_sha256': hashlib.sha256(text.encode('utf-8')).hexdigest()})
    body = source.read_text(encoding='utf-8-sig').strip()
    if body != '\n'.join(texts):
        raise GateError('REDACTED_324')
    return {'user_message_id': approval['message_id'], 'user_quote': quote, 'session_path': str(session_path), 'REDACTED_317': approval['REDACTED_318'], 'parts': receipts, 'body_sha256': hashlib.sha256(body.encode('utf-8')).hexdigest()}

def validate_locked_script_authorization(identity: dict[str, Any] | None, instruction: str, quote: str) -> dict[str, Any] | None:
    if not identity:
        return
    source = Path(str(identity.get('path', '')))
    if source.suffix.casefold() not in {'REDACTED_325', 'REDACTED_309'}:
        raise GateError('REDACTED_326')
    body = source.read_text(encoding='utf-8-sig').strip()
    directly_authorized = bool(quote.strip() and quote in instruction and body and (body in quote or source.name in quote or str(source) in quote))
    exact_price_patch = False
    if body and re.search('REDACTED_327', instruction):
        target = re.search('REDACTED_328', instruction) or re.search('REDACTED_329', instruction)
        copy_dir = source.parent
        if target and copy_dir.name == 'REDACTED_143':
            for copy_path in copy_dir.glob('REDACTED_330'):
                document = _artifact_json(copy_path) or {}
                if document.get('script_origin', {}).get('source_path') != str(source.resolve()):
                    continue
                previous = str(document.get('script', ''))
                prices = list(dict.fromkeys(re.findall('REDACTED_331', previous)))
                if len(prices) == 1 and previous.replace(prices[0], target.group(1), 1) == body:
                    exact_price_patch = True
                    break
    if not directly_authorized and (not exact_price_patch):
        approval = _approved_conversation_script(source, instruction, quote)
        if approval is not None:
            return approval
        raise GateError('REDACTED_332')
    return None

def _new_editorial_policy(operation_id: str) -> dict[str, str]:
    path = Path(__file__).resolve().parents[1] / 'REDACTED_333'
    if not path.is_file():
        return {}
    policy = json.loads(path.read_text(encoding='utf-8-sig'))
    if policy.get('release') == 'approved' or (policy.get('release') == 'comparison_only' and re.fullmatch('REDACTED_192', operation_id) and (operation_id in policy.get('comparison_operation_ids', []))):
        return {'editorial_reference_policy': 'verified_work_v1'}
    return {}

@_serialized_state_write
def reserve_cloud_cut_operation(package: str | Path, *, operation_id: str, user_quote: str, source: str, locked_copy_identity: dict[str, Any], locked_script_identity: dict[str, Any] | None=None, locked_script_user_quote: str='', user_message_ids: Iterable[str]=(), user_quotes: Iterable[str]=(), existing_tts_identity: list[dict[str, Any]] | None=None, delivery_target: str='project', visual_layout: str, visual_method: str, replace_existing_plan: bool=False, requested_slot: str | None=None, excluded_predecessor_slots: Iterable[str]=(), visual_constraints: Iterable[str]=(), cover_source_slot: str | None=None, requested_voice_route: str | None=None, requested_tts_voice: str | None=None, execution_config: dict[str, Any] | None=None, path: str | Path | None=None) -> dict[str, Any]:
    operation_id = str(operation_id).strip()
    user_quote = str(user_quote).strip()
    source = str(source).strip()
    delivery_target = str(delivery_target).strip()
    if not operation_id or not user_quote or (not source):
        raise GateError('REDACTED_334')
    instruction_evidence: list[dict[str, Any]] = []
    if source == 'REDACTED_335':
        try:
            instruction_evidence = verify_user_instruction(user_quote, user_message_ids, user_quotes)
        except UserInstructionEvidenceError as exc:
            raise GateError(str(exc)) from exc
    if delivery_target not in CLOUD_CUT_DELIVERY_TARGETS:
        raise GateError('REDACTED_336')
    visual_layout = resolve_visual_layout(visual_layout)
    if visual_layout != SINGLE_TRACK:
        raise GateError('REDACTED_337')
    visual_method = str(visual_method).strip()
    if visual_method not in CLOUD_CUT_VISUAL_METHODS:
        raise GateError('REDACTED_338')
    requested_voice_route = str(requested_voice_route or '').strip()
    if requested_voice_route not in {'', 'tts_only', 'original_only'}:
        raise GateError('REDACTED_339')
    requested_tts_voice = str(requested_tts_voice or '').strip()
    if requested_tts_voice and requested_tts_voice not in {'REDACTED_340', 'REDACTED_341'}:
        raise GateError('REDACTED_342')
    if requested_tts_voice and requested_voice_route != 'tts_only':
        raise GateError('REDACTED_343')
    if not isinstance(locked_copy_identity, dict):
        raise GateError('REDACTED_344')
    if locked_script_identity is not None:
        locked_cloud_script_source({'locked_script_identity': locked_script_identity, 'requested_voice_route': requested_voice_route})
    elif not locked_copy_identity:
        raise GateError('REDACTED_345')
    data = load_state(path)
    target = _registered_package(data, package)
    previous_stage = str(target.get('stage', ''))
    explicit = _validate_cloud_cut_target(target, requested_slot, operation_id, replace_existing_plan)
    existing = target.get('current_operation')
    if isinstance(existing, dict) and existing.get('operation_id') == operation_id:
        if locked_script_identity is not None and existing.get('locked_script_identity') != locked_script_identity:
            raise GateError('REDACTED_346')
        if requested_voice_route and existing.get('requested_voice_route') not in {'', requested_voice_route}:
            raise GateError('REDACTED_347')
        if requested_tts_voice and existing.get('requested_tts_voice') not in {None, '', requested_tts_voice}:
            raise GateError('REDACTED_348')
        if existing.get('delivery_target') != delivery_target:
            raise GateError('REDACTED_349')
        saved_execution = existing.get('execution_config')
        if not isinstance(saved_execution, dict):
            saved_execution = {}
        incoming_execution = execution_config if isinstance(execution_config, dict) else {}
        saved_emphasis = [str(value).strip() for value in saved_execution.get('cloud_emphasis', []) if str(value).strip()]
        incoming_emphasis = [str(value).strip() for value in incoming_execution.get('cloud_emphasis', []) if str(value).strip()]
        if incoming_emphasis:
            if saved_emphasis and saved_emphasis != incoming_emphasis:
                target_slot = str(existing.get('target_slot', '')).strip().upper()
                plan_path = Path(str(target['root'])) / 'REDACTED_144' / f'{target_slot}REDACTED_145'
                if plan_path.is_file():
                    raise GateError('REDACTED_350')
            if saved_emphasis != incoming_emphasis:
                saved_execution = copy.deepcopy(saved_execution)
                saved_execution['cloud_emphasis'] = incoming_emphasis
                existing['execution_config'] = saved_execution
                existing['updated_at'] = utc_now()
                save_state(data, path)
        return dict(existing)
    script_approval = validate_locked_script_authorization(locked_script_identity, user_quote, locked_script_user_quote)
    if script_approval and script_approval.get('kind') == 'confirmed_voice_bundle':
        if not any((e['message_id'] == script_approval['user_message_id'] and e['quote'] == locked_script_user_quote for e in instruction_evidence)) or existing_tts_identity != [script_approval['audio_identity']] or Path(locked_script_identity['path']).stem.upper() != explicit or (not Path(locked_script_identity['path']).resolve().is_relative_to(Path(target['root']).resolve())):
            raise GateError('REDACTED_351')
    required_slots = sorted({str(slot).strip().upper() for slot in target.get('required_slots') or [] if str(slot).strip()}, key=_slot_sort_key)
    existing_extra = {str(slot).strip().upper() for slot in target.get('extra_slots') or [] if str(slot).strip()}
    if explicit not in required_slots:
        existing_extra.add(explicit)
        target['extra_slots'] = sorted(existing_extra, key=_slot_sort_key)
    recorded_at = utc_now()
    if previous_stage != 'editing':
        target['stage'] = 'editing'
        target.setdefault('evidence', {})['cloud_cut_extension'] = {'previous_stage': previous_stage, 'preserved_required_slots': required_slots, 'added_slot': explicit, 'user_quote': user_quote, 'source': source, 'at': recorded_at}
    target['required_slots'] = required_slots
    operation = {'operation_id': operation_id, 'kind': 'cloud_cut_tts', 'user_text': user_quote, **(_new_editorial_policy(operation_id) if not replace_existing_plan else {}), 'scope_slots': [explicit], 'target_slot': explicit, 'delivery_target': delivery_target, 'visual_layout': visual_layout, 'visual_method': visual_method, 'replace_existing_plan': bool(replace_existing_plan), 'locked_copy_identity': dict(locked_copy_identity), **({'locked_script_identity': dict(locked_script_identity)} if locked_script_identity is not None else {}), **({'locked_script_user_quote': locked_script_user_quote} if locked_script_user_quote else {}), **({'script_approval_evidence': script_approval} if script_approval else {}), 'existing_tts_identity': [dict(value) for value in existing_tts_identity or []], 'excluded_predecessor_slots': sorted({str(slot).strip().upper() for slot in excluded_predecessor_slots if str(slot).strip()}, key=_slot_sort_key), 'visual_constraints': [str(value).strip() for value in visual_constraints if str(value).strip()], 'cover_source_slot': str(cover_source_slot or '').strip().upper() or None, 'requested_voice_route': requested_voice_route, **({'requested_tts_voice': requested_tts_voice} if requested_tts_voice else {}), 'execution_config': copy.deepcopy(execution_config or {}), 'status': 'prepared', 'invoked_by': source, 'updated_at': recorded_at}
    if instruction_evidence:
        operation['user_instruction_evidence'] = copy.deepcopy(instruction_evidence)
    operation['visual_contract'] = visual_contract_for_operation(operation)
    _remember_cover_decisions(target, user_quote, [explicit])
    _replace_current_operation(target, operation)
    target.setdefault('evidence', {})['output_slot_configuration'] = {'required_slots': required_slots, 'extra_slots': sorted({str(slot).strip().upper() for slot in target.get('extra_slots', [])}, key=_slot_sort_key), 'user_quote': user_quote, 'source': source, 'at': recorded_at, 'reason': 'cloud_cut_slot_reservation', 'operation_id': operation_id}
    save_state(data, path)
    return dict(operation)

@_serialized_state_write
def register_cloud_audio_cleanup(package: str | Path, *, binding: dict[str, Any], user_quote: str, source: str, delivery_target: str | None=None, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation', {})
    previous = operation.get('audio_cleanup_rework', {})
    same = previous.get('binding') == binding and previous.get('user_quote') == user_quote.strip()
    presentation_followup = operation.get('kind') == 'subtitle' and operation.get('revision_context', {}).get('presentation_only') is True
    locked_identity = operation.get('locked_copy_identity', {})
    baseline_identity = binding.get('baseline_copy_identity', {})
    presentation_identity_handoff = presentation_followup and str(locked_identity.get('path', '')) == str(baseline_identity.get('path', '')) and (_registration_file_identity(Path(str(baseline_identity.get('path', '')))) == baseline_identity)
    if operation.get('operation_id') != binding.get('operation_id') or (operation.get('kind') != 'cloud_cut_tts' and (not presentation_followup)) or operation.get('visual_layout') != SINGLE_TRACK or (operation.get('scope_slots') != [binding.get('slot')]) or (not same and locked_identity != baseline_identity and (not presentation_identity_handoff)) or (target.get('stage') != 'editing') or (not user_quote.strip()) or (not source.strip()):
        raise GateError('REDACTED_352')
    if delivery_target is not None and delivery_target not in CLOUD_CUT_DELIVERY_TARGETS:
        raise GateError('REDACTED_353')
    if same and delivery_target in (None, operation.get('delivery_target')):
        return copy.deepcopy(operation)
    if not same:
        if presentation_identity_handoff:
            operation['locked_copy_identity'] = copy.deepcopy(baseline_identity)
        operation['audio_cleanup_rework'] = {'binding': copy.deepcopy(binding), 'state': 'pending', 'user_quote': user_quote.strip(), 'source': source.strip()}
    if delivery_target is not None:
        operation['delivery_target'] = delivery_target
    operation['status'] = 'prepared'
    save_state(data, path)
    return copy.deepcopy(operation)

@_serialized_state_write
def finish_cloud_audio_cleanup(package: str | Path, *, binding: dict[str, Any], locked_copy_identity: dict[str, Any], tts_identity: list[dict[str, Any]], path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation', {})
    rework = operation.get('audio_cleanup_rework', {})
    if operation.get('operation_id') != binding.get('operation_id') or rework.get('binding') != binding:
        raise GateError('REDACTED_354')
    root = Path(target['root']).resolve()
    output = root / 'REDACTED_143' / f"{binding['slot']}_copy.json"
    document = _artifact_json(output) or {}
    if locked_copy_identity.get('path') != str(output) or document.get('REDACTED_355') != binding or tts_identity != [_registration_file_identity((root / beat['audio_path']).resolve()) for beat in document.get('beats', [])]:
        raise GateError('REDACTED_356')
    for identity in [locked_copy_identity, *tts_identity]:
        if _registration_file_identity(Path(identity['path'])) != identity:
            raise GateError('REDACTED_357')
    operation['locked_copy_identity'] = copy.deepcopy(locked_copy_identity)
    operation['existing_tts_identity'] = copy.deepcopy(tts_identity)
    rework['state'] = 'completed'
    operation['status'] = 'prepared'
    save_state(data, path)
    return copy.deepcopy(operation)

@_serialized_state_write
def update_cloud_cut_operation_status(package: str | Path, operation_id: str, status: str, *, locked_copy_identity: dict[str, Any] | None=None, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    target = _registered_package(data, package)
    operation = target.get('current_operation')
    if not isinstance(operation, dict) or operation.get('operation_id') != operation_id:
        raise GateError('REDACTED_358')
    if not is_cloud_operation(operation):
        raise GateError('REDACTED_359')
    operation['status'] = str(status).strip()
    if locked_copy_identity is not None:
        operation['locked_copy_identity'] = dict(locked_copy_identity)
    operation['updated_at'] = utc_now()
    save_state(data, path)
    return dict(operation)

def merge_required_original_quotes(previous, updates):
    merged = copy.deepcopy(previous or {})
    if updates is None:
        return merged
    if not isinstance(updates, dict):
        raise GateError('REDACTED_360')
    for slot, quotes in updates.items():
        if not isinstance(slot, str) or not re.fullmatch('REDACTED_7', slot) or (not isinstance(quotes, list)) or any((not isinstance(q, str) or not any((c.isalnum() for c in q)) for q in quotes)):
            raise GateError('REDACTED_361')
        if quotes:
            merged[slot] = list(dict.fromkeys((q.strip() for q in quotes)))
        else:
            merged.pop(slot, None)
    return merged

def _confirmed_successful_speech_quotes(package_root: str | Path, instruction_text: str) -> set[str]:
    materials = _artifact_json(Path(package_root) / 'REDACTED_133' / 'materials.json') or {}
    confirmed: set[str] = set()

    def visit(value):
        if isinstance(value, dict):
            corrections = value.get('transcription_corrections', [])
            if isinstance(corrections, list):
                for correction in reversed(corrections):
                    if not isinstance(correction, dict):
                        continue
                    authorization = correction.get('authorization', {})
                    take_status = correction.get('take_status') or authorization.get('take_status')
                    user_quote = str(authorization.get('user_quote', '')).strip()
                    corrected_text = str(correction.get('corrected_text') or correction.get('replacement_text') or '').strip()
                    if take_status == 'successful' and corrected_text and user_quote and (user_quote in instruction_text) and authorization.get('event_id'):
                        confirmed.add(corrected_text)
                        break
            for nested in value.values():
                visit(nested)
        elif isinstance(value, list):
            for nested in value:
                visit(nested)
    visit(materials)
    return confirmed

def same_requirement_operation(operation: dict[str, Any], text: str, change_kind: str, scope_slots: Iterable[str], *, visual_layout: str=DUAL_TRACK, requested_voice_route: str | None=None, visual_contract: dict[str, Any] | None=None, source_voice_overrides: dict[str, Any] | None=None, required_original_quotes: dict[str, list[str]] | None=None, creative_user_quotes: Iterable[str]=(), creative_reference_quotes: Iterable[str]=(), creative_modification: list[dict[str, str]] | None=None, media_reuse_user_quote: str='') -> bool:
    kind = 'full_production' if change_kind == 'production' else change_kind
    revision_context = operation.get('revision_context', {})
    local_edit = kind in {'visual', 'subtitle'} or (kind == 'copy' and isinstance(revision_context, dict) and bool(revision_context.get('original_onsets') or revision_context.get('original_deletions') or revision_context.get('copy_rework')))
    visual_contract = visual_contract or (operation.get('visual_contract', {}) if local_edit else {})
    source_voice_overrides = source_voice_overrides or (operation.get('source_voice_overrides', {}) if local_edit else {})
    return bool(operation.get('operation_id') and kind in {'full_production', 'copy', 'story', 'materials', 'visual', 'subtitle'} and (operation.get('kind') == kind) and (str(operation.get('user_text', '')).strip() == str(text).strip()) and (set(operation.get('scope_slots', [])) == {str(slot).strip().upper() for slot in scope_slots}) and (resolve_visual_layout(operation.get('visual_layout'), default=DUAL_TRACK) == resolve_visual_layout(visual_layout, default=DUAL_TRACK)) and (str(operation.get('requested_voice_route', '')) == str(requested_voice_route or operation.get('requested_voice_route', ''))) and (operation.get('visual_contract', {}) == visual_contract) and (operation.get('source_voice_overrides', {}) == source_voice_overrides) and (operation.get('required_original_quotes', {}) == merge_required_original_quotes(operation.get('required_original_quotes', {}), required_original_quotes)) and (operation.get('creative_user_quotes', []) == list(creative_user_quotes)) and (operation.get('creative_reference_quotes', []) == list(creative_reference_quotes)) and (operation.get('creative_modification', []) == (creative_modification or [])) and (operation.get('media_reuse_permission', {}).get('user_quote', '') == media_reuse_user_quote))

def creative_requirement_from_quotes(text: str, quotes: Iterable[str]=(), *, fallback_to_operation: bool=True) -> str:
    values = list(quotes)
    if not values:
        return str(text).strip() if fallback_to_operation else ''
    if any((not isinstance(value, str) or not value.strip() or value not in text for value in values)):
        raise GateError('REDACTED_362')
    return '\n'.join(values)

def creative_reference_samples_from_quotes(text: str, quotes: Iterable[str]=()) -> list[dict[str, str]]:
    values = list(quotes)
    if any((not isinstance(value, str) or not value.strip() or value not in text for value in values)):
        raise GateError('REDACTED_363')
    if len(set(values)) != len(values):
        raise GateError('REDACTED_364')
    return [{'sample_id': 'user_reference_' + hashlib.sha256(value.encode('utf-8')).hexdigest()[:24], 'full_text': value} for value in values]
_EXPLICIT_TTS_ONLY_CUES = ('REDACTED_365', 'REDACTED_366', 'REDACTED_367', 'REDACTED_368', 'REDACTED_369', 'REDACTED_370', 'REDACTED_371', 'REDACTED_372', 'REDACTED_373', 'REDACTED_374', 'REDACTED_375', 'REDACTED_376')
_EXPLICIT_ORIGINAL_ONLY_CUES = ('REDACTED_377', 'REDACTED_378', 'REDACTED_379', 'REDACTED_380', 'REDACTED_381', 'REDACTED_382', 'REDACTED_383', 'REDACTED_384', 'REDACTED_385', 'REDACTED_386', 'REDACTED_387', 'REDACTED_388', 'REDACTED_389', 'REDACTED_390', 'REDACTED_391')
_EXPLICIT_MIXED_VOICE_CUES = ('REDACTED_392', 'REDACTED_393', 'REDACTED_394', 'REDACTED_395', 'REDACTED_396', 'REDACTED_397', 'REDACTED_398', 'REDACTED_399', 'REDACTED_400', 'REDACTED_401', 'REDACTED_402', 'REDACTED_403', 'REDACTED_404', 'mixed_original_tts')

def explicit_voice_route_from_requirement(text: str) -> str:
    normalized = re.sub('REDACTED_405', '', str(text)).casefold()
    source_speech_as_complete_copy = bool(re.search('REDACTED_406', normalized)) and any((cue in normalized for cue in ('REDACTED_407', 'REDACTED_408', 'REDACTED_409', 'REDACTED_410')))
    missing_expected_original_voice_correction = bool(re.search('REDACTED_411', normalized)) and bool(re.search('REDACTED_412', normalized))
    performance_with_missing_human_voice = any((cue in normalized for cue in ('REDACTED_413', 'REDACTED_414', 'REDACTED_415'))) and any((cue in normalized for cue in ('REDACTED_416', 'REDACTED_417', 'REDACTED_418', 'REDACTED_419', 'REDACTED_420')))
    partial_original_replacement = bool(re.search('REDACTED_421', normalized) or re.search('REDACTED_422', normalized)) and bool(re.search('REDACTED_423', normalized))
    sufficient_tts_choice = any((re.fullmatch('REDACTED_424', clause) and (not re.search('REDACTED_425', clause)) for clause in re.split('REDACTED_426', str(text).strip())))
    suppressed_source_audio_then_voiceover = any((re.match('REDACTED_427', sentence) and re.search('REDACTED_428', sentence) and (not re.search('REDACTED_429', sentence)) for raw_sentence in re.split('REDACTED_430', str(text).strip()) if (sentence := re.sub('REDACTED_405', '', raw_sentence))))
    rejected_clips_then_tts = 'REDACTED_431' in normalized and bool(re.search('REDACTED_432', normalized))
    explicit_two_voice_dialogue = bool(re.search('REDACTED_433', normalized))
    original_main_with_named_tts_sections = bool(re.search('REDACTED_434', normalized) and re.search('REDACTED_435', normalized))
    continued_human_and_tts = bool(re.search('REDACTED_436', normalized) and re.search('REDACTED_437', normalized))
    matches = {'tts_only': bool(sufficient_tts_choice or suppressed_source_audio_then_voiceover or rejected_clips_then_tts) or explicit_two_voice_dialogue or any((cue in normalized for cue in _EXPLICIT_TTS_ONLY_CUES)) or ('REDACTED_438' in normalized and 'REDACTED_439' in normalized), 'original_only': any((cue in normalized for cue in _EXPLICIT_ORIGINAL_ONLY_CUES)) or source_speech_as_complete_copy or missing_expected_original_voice_correction, 'mixed_original_tts': any((cue in normalized for cue in _EXPLICIT_MIXED_VOICE_CUES)) or performance_with_missing_human_voice or partial_original_replacement or original_main_with_named_tts_sections or continued_human_and_tts}
    selected = [route for route, matched in matches.items() if matched]
    if len(selected) > 1:
        raise GateError('REDACTED_440')
    return selected[0] if selected else ''

def confirmed_voice_route_from_proposal(text: str) -> str:
    explicit = explicit_voice_route_from_requirement(text)
    if explicit:
        return explicit
    normalized = re.sub('REDACTED_405', '', str(text)).casefold()
    if re.search('REDACTED_441', normalized) and (not re.search('REDACTED_442', normalized)):
        return 'tts_only'
    return ''

def _delivered_extension_voice_route(record: dict[str, Any], slots: Iterable[str]) -> str:
    evidence = record.get('evidence', {})
    extension = evidence.get('accepted_output_extension') or evidence.get('rendered_output_extension') or {}
    previous = extension.get('previous_required_slots', [])
    requested = set(slots)
    if not previous or not requested or (not requested <= set(extension.get('added_slots', []))) or requested & set(previous):
        return ''
    root = Path(record['root'])
    for slot in previous:
        copy_document = _artifact_json(root / 'REDACTED_143' / f'{slot}_copy.json') or {}
        if copy_document.get('voice_route') != 'tts_only':
            return ''
    assert_registered_export_files_current(record, previous)
    return 'tts_only'

@_serialized_state_write
def record_current_requirement(package: str | Path, text: str, *, source: str, scope_slots: Iterable[str]=(), change_kind: str='production', production_profile: str='', visual_layout: str | None=None, requested_voice_route: str | None=None, editing_routes_by_slot: dict[str, str] | None=None, requested_tts_voice: str | None=None, optional_original_slots: Iterable[str]=(), visual_contract: dict[str, Any] | None=None, visual_constraints: Iterable[str]=(), source_voice_overrides: dict[str, Any] | None=None, required_original_quotes: dict[str, list[str]] | None=None, execution_config: dict[str, Any] | None=None, revision_context: dict[str, Any] | None=None, creative_user_quotes: Iterable[str]=(), creative_reference_quotes: Iterable[str]=(), creative_reference_media: Iterable[dict[str, Any]]=(), creative_reference_selection: dict[str, Any] | None=None, creative_facts_quotes: Iterable[str]=(), creative_modification: list[dict[str, str]] | None=None, delivery_target: str | None=None, operation_id: str | None=None, media_reuse_user_quote: str='', user_message_ids: Iterable[str]=(), user_quotes: Iterable[str]=(), confirmed_proposal_quotes: Iterable[str]=(), editorial_domain: str='', observed_store_name: str='', store_name_reference: str='', excluded_visual_sources: Iterable[str]=(), path: str | Path | None=None) -> dict[str, Any]:
    requirement_text = str(text).strip()
    requirement_source = str(source).strip()
    production_profile = str(production_profile or '').strip()
    if production_profile not in {'', REFERENCE_FOOTAGE_QUICK_CUT_PROFILE}:
        raise GateError('REDACTED_443')
    visual_constraints = [str(value).strip() for value in visual_constraints if str(value).strip()]
    creative_user_quotes = list(creative_user_quotes)
    creative_reference_quotes = list(creative_reference_quotes)
    creative_reference_media = copy.deepcopy(list(creative_reference_media))
    creative_text = creative_requirement_from_quotes(requirement_text, creative_user_quotes)
    creative_facts_quotes = list(creative_facts_quotes)
    if creative_facts_quotes:
        creative_requirement_from_quotes(requirement_text, creative_facts_quotes)
        if not creative_user_quotes or any((quote in creative_text for quote in creative_facts_quotes)):
            raise GateError('REDACTED_444')
    if creative_reference_media:
        try:
            from scripts.aheng_external_reference import validate_external_references
        except ImportError:
            from aheng_external_reference import validate_external_references
        media_quotes = validate_external_references(creative_reference_media)
        if media_quotes != creative_reference_quotes:
            raise GateError('REDACTED_445')
        creative_reference_samples_from_quotes('\n'.join(media_quotes), media_quotes)
    else:
        creative_reference_samples_from_quotes(requirement_text, creative_reference_quotes)
    try:
        from scripts.commercial_copy import validate_zigou_reference_selection
    except ImportError:
        from commercial_copy import validate_zigou_reference_selection
    creative_reference_selection = validate_zigou_reference_selection(requirement_text, creative_reference_selection)
    if creative_reference_selection and creative_reference_quotes:
        raise GateError('REDACTED_446')
    creative_modification = copy.deepcopy(creative_modification or [])
    if not isinstance(creative_modification, list) or any((not isinstance(row, dict) or set(row) != {'kind', 'user_quote', 'target_text'} or row.get('kind') != 'replace_content' or (not isinstance(row.get('user_quote'), str)) or (not row['user_quote'].strip()) or (row['user_quote'] not in creative_text) or (not isinstance(row.get('target_text'), str)) or (not row['target_text'].strip()) for row in creative_modification)):
        raise GateError('REDACTED_447')
    if not requirement_text or not requirement_source:
        raise GateError('REDACTED_448')
    instruction_evidence: list[dict[str, Any]] = []
    if requirement_source in {'REDACTED_449', 'REDACTED_450'}:
        try:
            instruction_evidence = verify_user_instruction(requirement_text, user_message_ids, user_quotes, confirmed_proposal_quotes)
        except UserInstructionEvidenceError as exc:
            raise GateError(str(exc)) from exc
    elif user_message_ids or user_quotes:
        try:
            instruction_evidence = verify_user_instruction(requirement_text, user_message_ids, user_quotes, confirmed_proposal_quotes)
        except UserInstructionEvidenceError as exc:
            raise GateError(str(exc)) from exc
    confirmed_text = confirmed_requirement_from_evidence(instruction_evidence)
    if confirmed_proposal_quotes and (not confirmed_text):
        raise GateError('REDACTED_451')
    confirmed_instruction_text = '\n'.join(filter(None, (requirement_text, confirmed_text)))
    if confirmed_text:
        creative_text = '\n'.join(filter(None, (creative_text, confirmed_text)))
    requested_operation_id = str(operation_id or '').strip().casefold()
    if requested_operation_id and (not re.fullmatch('REDACTED_192', requested_operation_id)):
        raise GateError('REDACTED_452')
    if delivery_target is not None and delivery_target not in {'script', 'project', 'export'}:
        raise GateError('REDACTED_263')
    normalized_slots = sorted({str(slot).strip().upper() for slot in scope_slots if str(slot).strip()}, key=_slot_sort_key)
    supplied_editing_routes = editing_routes_by_slot is not None
    editing_routes_by_slot = copy.deepcopy(editing_routes_by_slot or {})
    if not isinstance(editing_routes_by_slot, dict):
        raise GateError('REDACTED_453')
    for slot, mode in editing_routes_by_slot.items():
        if slot not in normalized_slots or mode not in {'voice_led', 'music_led'}:
            raise GateError('REDACTED_454')
    explicit_slots = bool(normalized_slots)
    data = load_state(path)
    target = _registered_package(data, package)
    excluded_visual_source_states: list[dict[str, Any]] = []
    if excluded_visual_sources:
        root = Path(str(target['root'])).expanduser().resolve()
        seen_excluded: set[str] = set()
        for value in excluded_visual_sources:
            candidate = (root / str(value)).resolve()
            try:
                candidate.relative_to(root)
            except ValueError as exc:
                raise GateError('REDACTED_455') from exc
            if not candidate.is_file():
                raise GateError(f'REDACTED_456{candidate}')
            key = str(candidate).casefold()
            if key in seen_excluded:
                continue
            seen_excluded.add(key)
            stat = candidate.stat()
            excluded_visual_source_states.append({'path': str(candidate), 'name': candidate.name, 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns})
    if editorial_domain:
        try:
            from scripts.aheng_editorial_profile import register_profile
        except ImportError:
            from aheng_editorial_profile import register_profile
        target['editorial_profile'] = register_profile(target['root'], editorial_domain, observed_store_name, store_name_reference, excluded_visual_sources, requirement_text)
    previous_requirement = target.get('production_requirement')
    if not isinstance(previous_requirement, dict):
        previous_requirement = target.get('current_requirement')
    if not normalized_slots:
        prior_scope = previous_requirement.get('scope_slots', []) if isinstance(previous_requirement, dict) else []
        normalized_slots = sorted({str(slot).strip().upper() for slot in prior_scope or target.get('required_slots') or ['A', 'B']}, key=_slot_sort_key)
    optional_original_slots = sorted(set((str(value).strip().upper() for value in optional_original_slots)))
    if not set(optional_original_slots) <= set(normalized_slots):
        raise GateError('REDACTED_457')
    if optional_original_slots and (not any((phrase in requirement_text for phrase in ('REDACTED_458', 'REDACTED_459', 'REDACTED_460', 'REDACTED_461')))):
        raise GateError('REDACTED_462')
    normalized_kind = str(change_kind).strip() or 'full_production'
    if normalized_kind == 'production':
        normalized_kind = 'full_production'
    if creative_user_quotes and normalized_kind not in {'full_production', 'story', 'copy', 'materials'}:
        raise GateError('REDACTED_463')
    if creative_reference_quotes and normalized_kind not in {'full_production', 'story', 'copy'}:
        raise GateError('REDACTED_464')
    if creative_reference_selection and normalized_kind not in {'full_production', 'story', 'copy'}:
        raise GateError('REDACTED_465')
    if creative_facts_quotes and normalized_kind not in {'full_production', 'story', 'copy'}:
        raise GateError('REDACTED_466')
    if creative_modification and normalized_kind not in {'story', 'copy'}:
        raise GateError('REDACTED_467')
    preview_only = normalized_kind == 'story' and _read_only_story_request(requirement_text)
    if preview_only:
        normalized_kind = 'story_preview'
    prior_required = (previous_requirement or {}).get('required_original_quotes', {})
    resolved_required = merge_required_original_quotes(prior_required, required_original_quotes)
    if required_original_quotes is not None:
        if normalized_kind not in {'full_production', 'story'}:
            raise GateError('REDACTED_468')
        if not set(required_original_quotes) <= set(normalized_slots):
            raise GateError('REDACTED_469')
        instruction_text = '\n'.join(filter(None, (requirement_text, confirmed_text)))
        confirmed_speech_quotes = _confirmed_successful_speech_quotes(target['root'], instruction_text)
        for slot, quotes in required_original_quotes.items():
            for quote in quotes:
                quote_words = ''.join((character for character in quote if character.isalnum()))
                confirmed_excerpt = bool(quote_words and any((quote_words in ''.join((character for character in confirmed if character.isalnum())) for confirmed in confirmed_speech_quotes)))
                if quote.strip() not in instruction_text and quote.strip() not in prior_required.get(slot, []) and (quote.strip() not in confirmed_speech_quotes) and (not confirmed_excerpt):
                    raise GateError(f'{slot}REDACTED_470{quote}')
    slots_changed = False
    previous_operation = target.get('current_operation')
    if not production_profile and isinstance(previous_operation, dict) and is_reference_footage_quick_cut(previous_operation) and (normalized_kind in {'full_production', 'story', 'copy', 'materials', 'visual', 'subtitle'}):
        production_profile = REFERENCE_FOOTAGE_QUICK_CUT_PROFILE
        if not visual_constraints:
            visual_constraints = copy.deepcopy(previous_operation.get('visual_constraints', []))
    inherited_layout = (previous_operation or {}).get('visual_layout') or (previous_requirement or {}).get('visual_layout')
    first_production = normalized_kind == 'full_production' and (not previous_operation) and (not previous_requirement) and (not target.get('evidence', {}).get('jianying_projects'))
    visual_layout = resolve_visual_layout(visual_layout or inherited_layout, default=SINGLE_TRACK if first_production else DUAL_TRACK)
    audio_only_copy_rework = normalized_kind == 'copy' and isinstance(revision_context, dict) and isinstance(revision_context.get('copy_rework'), dict) and (revision_context['copy_rework'].get('mode') == 'audio_only')
    script_writing = delivery_target == 'script' and normalized_kind in {'full_production', 'story', 'copy'} and (not audio_only_copy_rework)
    requested_voice_route = str(requested_voice_route or '').strip()
    if requested_voice_route not in {'', 'tts_only', 'original_only', 'mixed_original_tts'}:
        raise GateError('REDACTED_471')
    authorized_voice_route = explicit_voice_route_from_requirement(requirement_text)
    confirmed_voice_route = confirmed_voice_route_from_proposal(confirmed_text)
    if authorized_voice_route and confirmed_voice_route and (authorized_voice_route != confirmed_voice_route):
        raise GateError('REDACTED_472')
    authorized_voice_route = confirmed_voice_route or authorized_voice_route
    requested_tts_voice = str(requested_tts_voice or '').strip()
    named_voiceover_authorized = bool(requested_voice_route == 'tts_only' and requested_tts_voice in {'REDACTED_340', 'REDACTED_341'} and (requested_tts_voice in confirmed_instruction_text) and re.search(f'REDACTED_473{re.escape(requested_tts_voice)}REDACTED_474{re.escape(requested_tts_voice)}REDACTED_475', confirmed_instruction_text))
    if requested_voice_route and requested_voice_route != authorized_voice_route and (not named_voiceover_authorized):
        raise GateError('REDACTED_476')
    if not requested_voice_route:
        requested_voice_route = authorized_voice_route
    if not requested_voice_route and production_profile == REFERENCE_FOOTAGE_QUICK_CUT_PROFILE and isinstance(previous_operation, dict):
        requested_voice_route = str(previous_operation.get('requested_voice_route', '')).strip()
    if requested_tts_voice:
        if requested_tts_voice not in {'REDACTED_340', 'REDACTED_341'}:
            raise GateError('REDACTED_477')
        if requested_tts_voice not in confirmed_instruction_text:
            raise GateError('REDACTED_478')
        if requested_voice_route != 'tts_only':
            raise GateError('REDACTED_479')
    if script_writing and (not requested_voice_route):
        if all(((_artifact_json(Path(target['root']) / 'REDACTED_143' / f'{slot}_copy.json') or {}).get('voice_route') == 'tts_only' for slot in normalized_slots)):
            requested_voice_route = 'tts_only'
        else:
            requested_voice_route = _delivered_extension_voice_route(target, normalized_slots)
    if requested_voice_route == 'tts_only' and any((resolved_required.get(slot) for slot in normalized_slots)):
        raise GateError('REDACTED_480')
    if production_profile == REFERENCE_FOOTAGE_QUICK_CUT_PROFILE:
        if len(normalized_slots) != 1 or visual_layout != SINGLE_TRACK:
            raise GateError('REDACTED_481')
        if requested_voice_route not in {'tts_only', 'original_only'}:
            raise GateError('REDACTED_482')
        if delivery_target not in CLOUD_CUT_DELIVERY_TARGETS:
            raise GateError('REDACTED_483')
        if (execution_config or {}).get('editing_reference_manifest'):
            raise GateError('REDACTED_484')
    if not supplied_editing_routes and normalized_kind in {'visual', 'subtitle', 'copy', 'story', 'materials'}:
        prior_routes = (previous_operation or {}).get('editing_routes_by_slot', {})
        editing_routes_by_slot = {slot: copy.deepcopy(prior_routes[slot]) for slot in normalized_slots if slot in prior_routes}
        prior_types = (previous_operation or {}).get('editing_work_types_by_slot', {})
        for slot in normalized_slots:
            retained_copy = _artifact_json(Path(target['root']) / 'REDACTED_143' / f'{slot}_copy.json') or {} if normalized_kind in {'visual', 'subtitle'} else {}
            inherited_route = retained_copy.get('editing_route')
            if inherited_route not in {'voice_led', 'music_led'}:
                inherited_route = {'presenter_spoken': 'voice_led', 'atmosphere': 'music_led'}.get(prior_types.get(slot, {}).get('type'))
            if slot not in editing_routes_by_slot and inherited_route:
                editing_routes_by_slot[slot] = inherited_route
    if first_production and (not supplied_editing_routes) and (normalized_slots == ['A', 'B', 'C']) and (requested_voice_route in {'', 'original_only'}) and (not resolved_required.get('C')):
        editing_routes_by_slot = {'A': 'voice_led', 'B': 'voice_led', 'C': 'music_led'}
    elif not supplied_editing_routes and normalized_kind == 'full_production' and isinstance(previous_operation, dict) and (previous_operation.get('kind') == 'full_production') and (previous_operation.get('user_text') == requirement_text) and (previous_operation.get('scope_slots') == normalized_slots):
        editing_routes_by_slot = copy.deepcopy(previous_operation.get('editing_routes_by_slot', {}))
    if any((resolved_required.get(slot) for slot, mode in editing_routes_by_slot.items() if mode == 'music_led')):
        raise GateError('REDACTED_485')
    tts_script_writing = script_writing and requested_voice_route == 'tts_only'
    if normalized_kind == 'full_production' and explicit_slots:
        required = target.get('required_slots') or _ordinary_slots_for_count(int(target.get('expected_count', 1)))
        extra = set(target.get('extra_slots', []))
        if set(normalized_slots) & extra and (not tts_script_writing):
            raise GateError('REDACTED_486')
        added = set(normalized_slots) - set(required) - (extra if tts_script_writing else set())
        if added:
            if target['stage'] not in {'editing', 'exported', 'technical_qa_passed', 'visual_qa_passed'}:
                raise GateError('REDACTED_487')
            target['stage'] = 'editing'
            _set_output_slots(target, [*required, *added], requirement_text, requirement_source)
            slots_changed = True
    if not creative_facts_quotes and isinstance(previous_requirement, dict):
        creative_facts_quotes = copy.deepcopy(previous_requirement.get('creative_facts_quotes', []))
    if media_reuse_user_quote and (len(normalized_slots) != 1 or media_reuse_user_quote not in requirement_text):
        raise GateError('REDACTED_488')
    try:
        visual_contract = visual_contract_for_operation({'visual_contract': visual_contract, 'user_text': requirement_text})
    except ValueError as exc:
        raise GateError(str(exc)) from exc
    source_voice_overrides = copy.deepcopy(source_voice_overrides or {})
    for slot, override in source_voice_overrides.items():
        if slot not in normalized_slots or not isinstance(override, dict):
            raise GateError('REDACTED_489')
        if set(override) != {'mode', 'user_quote', 'source', 'source_event_ids'} or override.get('mode') != 'replace_unintelligible_original_with_tts':
            raise GateError('REDACTED_490')
        if not str(override.get('user_quote', '')).strip() or not str(override.get('source', '')).strip() or (not isinstance(override.get('source_event_ids'), list)) or (not override['source_event_ids']):
            raise GateError('REDACTED_491')
    if not excluded_visual_source_states and normalized_kind in {'copy', 'subtitle', 'visual'}:
        root = Path(str(target['root'])).expanduser().resolve()
        inherited_operations: list[dict[str, Any]] = []
        if isinstance(previous_operation, dict):
            inherited_operations.append(previous_operation)
        saved_operations = data.get('active', {}).get('saved_operations', {})
        if isinstance(saved_operations, dict):
            matching_saved = []
            for saved in saved_operations.values():
                if not isinstance(saved, dict):
                    continue
                try:
                    saved_root = Path(str(saved.get('root', ''))).expanduser().resolve()
                except (OSError, ValueError):
                    continue
                operation = saved.get('current_operation')
                if saved_root == root and isinstance(operation, dict):
                    matching_saved.append(operation)
            inherited_operations.extend(sorted(matching_saved, key=lambda item: str(item.get('updated_at', '')), reverse=True))
        inherited = next((copy.deepcopy(operation.get('excluded_visual_sources')) for operation in inherited_operations if operation.get('excluded_visual_sources')), [])
        if inherited:
            seen_inherited: set[str] = set()
            for state in inherited:
                if not isinstance(state, dict) or not state.get('path'):
                    raise GateError('REDACTED_492')
                candidate = Path(str(state['path'])).expanduser().resolve()
                try:
                    candidate.relative_to(root)
                except ValueError as exc:
                    raise GateError('REDACTED_493') from exc
                if not candidate.is_file():
                    raise GateError(f'REDACTED_494{candidate}')
                key = str(candidate).casefold()
                if key in seen_inherited:
                    continue
                seen_inherited.add(key)
                stat = candidate.stat()
                current_state = {'path': str(candidate), 'name': candidate.name, 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
                if current_state != state:
                    raise GateError(f'REDACTED_495{candidate}')
                excluded_visual_source_states.append(current_state)
    previous_task_rejected = False
    if isinstance(previous_requirement, dict):
        previous_task_id = str(previous_requirement.get('direction_task_id', '')).strip()
        configured_result = str(previous_requirement.get('direction_result_path', '')).strip()
        root = Path(str(target.get('root', package))).expanduser().resolve()
        previous_result_path = Path(configured_result).expanduser().resolve() if configured_result else root / 'REDACTED_120' / f'REDACTED_168{previous_task_id}REDACTED_145'
        previous_result = _artifact_json(previous_result_path) if previous_task_id and previous_result_path.is_file() else None
        previous_task_rejected = bool(isinstance(previous_result, dict) and isinstance(previous_result.get('workflow_rejection'), dict))
    inherited_story_voice_route = ''
    if normalized_kind == 'story' and (not requested_voice_route):
        inherited_story_voice_route = str((previous_operation or {}).get('requested_voice_route', '')).strip()
        if inherited_story_voice_route not in {'tts_only', 'original_only', 'mixed_original_tts'}:
            copy_routes = {str((_artifact_json(Path(str(target['root'])) / 'REDACTED_143' / f'{slot}_copy.json') or {}).get('voice_route', '')).strip() for slot in normalized_slots}
            copy_routes.discard('')
            inherited_story_voice_route = next(iter(copy_routes)) if len(copy_routes) == 1 and next(iter(copy_routes)) in {'tts_only', 'original_only', 'mixed_original_tts'} else ''
    voice_route_reconciled = False
    previous_voice_route = str((previous_operation or {}).get('requested_voice_route', ''))
    if isinstance(previous_operation, dict) and requested_voice_route and (authorized_voice_route == requested_voice_route) and (previous_voice_route != requested_voice_route) and same_requirement_operation(previous_operation, requirement_text, normalized_kind, normalized_slots, visual_layout=visual_layout, requested_voice_route=previous_voice_route, visual_contract=visual_contract, media_reuse_user_quote=media_reuse_user_quote, source_voice_overrides=source_voice_overrides, required_original_quotes=required_original_quotes, creative_user_quotes=creative_user_quotes, creative_reference_quotes=creative_reference_quotes, creative_modification=creative_modification) and (not previous_task_rejected) and (previous_operation.get('creative_reference_selection', {}) == creative_reference_selection) and (previous_operation.get('creative_facts_quotes', []) == creative_facts_quotes) and (previous_operation.get('production_profile', '') == production_profile) and (previous_operation.get('visual_constraints', []) == visual_constraints) and (previous_operation.get('editing_routes_by_slot', {}) == editing_routes_by_slot) and (optional_original_slots == previous_operation.get('optional_original_slots', [])) and (previous_operation.get('excluded_visual_sources', excluded_visual_source_states) == excluded_visual_source_states) and (revision_context is None or revision_context == previous_operation.get('revision_context')):
        previous_operation['requested_voice_route'] = requested_voice_route
        if isinstance(previous_requirement, dict):
            previous_requirement['requested_voice_route'] = requested_voice_route
        current_requirement = target.get('current_requirement')
        if isinstance(current_requirement, dict):
            current_requirement['requested_voice_route'] = requested_voice_route
        voice_route_reconciled = True
    if inherited_story_voice_route and isinstance(previous_operation, dict) and (not previous_operation.get('requested_voice_route')) and same_requirement_operation(previous_operation, requirement_text, normalized_kind, normalized_slots, visual_layout=visual_layout, requested_voice_route='', visual_contract=visual_contract, media_reuse_user_quote=media_reuse_user_quote, source_voice_overrides=source_voice_overrides, required_original_quotes=required_original_quotes, creative_user_quotes=creative_user_quotes, creative_reference_quotes=creative_reference_quotes, creative_modification=creative_modification) and (not previous_task_rejected):
        previous_operation['requested_voice_route'] = inherited_story_voice_route
        if isinstance(previous_requirement, dict):
            previous_requirement['requested_voice_route'] = inherited_story_voice_route
        current_requirement = target.get('current_requirement')
        if isinstance(current_requirement, dict):
            current_requirement['requested_voice_route'] = inherited_story_voice_route
        voice_route_reconciled = True
    if isinstance(previous_operation, dict) and same_requirement_operation(previous_operation, requirement_text, normalized_kind, normalized_slots, visual_layout=visual_layout, requested_voice_route=requested_voice_route, visual_contract=visual_contract, media_reuse_user_quote=media_reuse_user_quote, source_voice_overrides=source_voice_overrides, required_original_quotes=required_original_quotes, creative_user_quotes=creative_user_quotes, creative_reference_quotes=creative_reference_quotes, creative_modification=creative_modification) and (not previous_task_rejected) and (previous_operation.get('creative_reference_selection', {}) == creative_reference_selection) and (previous_operation.get('creative_facts_quotes', []) == creative_facts_quotes) and (previous_operation.get('production_profile', '') == production_profile) and (previous_operation.get('visual_constraints', []) == visual_constraints) and (previous_operation.get('editing_routes_by_slot', {}) == editing_routes_by_slot or (not supplied_editing_routes and normalized_kind in {'visual', 'subtitle'} and all((editing_routes_by_slot.get(slot) == mode for slot, mode in previous_operation.get('editing_routes_by_slot', {}).items())))) and (not (execution_config or {}).get('color_reference_manifest') or (execution_config or {}).get('color_reference_manifest') == previous_operation.get('execution_config', {}).get('color_reference_manifest')) and (not (execution_config or {}).get('editing_reference_manifest') or (execution_config or {}).get('editing_reference_manifest') == previous_operation.get('execution_config', {}).get('editing_reference_manifest')) and (optional_original_slots == previous_operation.get('optional_original_slots', [])) and (previous_operation.get('excluded_visual_sources', excluded_visual_source_states) == excluded_visual_source_states) and (revision_context is None or revision_context == previous_operation.get('revision_context')):
        editing_routes_reconciled = previous_operation.get('editing_routes_by_slot', {}) != editing_routes_by_slot
        if editing_routes_reconciled:
            previous_operation['editing_routes_by_slot'] = copy.deepcopy(editing_routes_by_slot)
        if instruction_evidence:
            previous_operation['user_instruction_evidence'] = copy.deepcopy(instruction_evidence)
            if isinstance(previous_requirement, dict):
                previous_requirement['user_instruction_evidence'] = copy.deepcopy(instruction_evidence)
            current_requirement = target.get('current_requirement')
            if isinstance(current_requirement, dict):
                current_requirement['user_instruction_evidence'] = copy.deepcopy(instruction_evidence)
        if delivery_target is not None:
            previous_operation['delivery_target'] = delivery_target
        if excluded_visual_source_states and (not previous_operation.get('excluded_visual_sources')):
            previous_operation['excluded_visual_sources'] = copy.deepcopy(excluded_visual_source_states)
        if delivery_target is not None or slots_changed or instruction_evidence or excluded_visual_source_states or voice_route_reconciled or editing_routes_reconciled:
            save_state(data, path)
        if isinstance(previous_requirement, dict):
            return copy.deepcopy(previous_requirement)
    execution_config = copy.deepcopy(execution_config or {})
    prior_execution = (previous_operation or {}).get('execution_config', {})
    for reference_key in ('editing_reference_manifest', 'color_reference_manifest'):
        if not execution_config.get(reference_key) and prior_execution.get(reference_key):
            execution_config[reference_key] = prior_execution[reference_key]
    new_operation_id = requested_operation_id or secrets.token_hex(16)
    operation = {'operation_id': new_operation_id, **(_new_editorial_policy(new_operation_id) if not creative_modification and (not revision_context) and (normalized_kind in {'full_production', 'story', 'copy'}) else {}), 'user_text': requirement_text, 'kind': normalized_kind, 'scope_slots': normalized_slots, 'invoked_by': requirement_source, 'updated_at': utc_now(), 'visual_layout': visual_layout, 'execution_config': copy.deepcopy(execution_config or {}), 'visual_contract': visual_contract, 'source_voice_overrides': source_voice_overrides, 'required_original_quotes': resolved_required, 'creative_user_quotes': creative_user_quotes, 'creative_reference_quotes': creative_reference_quotes, 'creative_reference_media': creative_reference_media, 'creative_reference_selection': creative_reference_selection, 'creative_facts_quotes': creative_facts_quotes, 'creative_modification': creative_modification, 'editing_routes_by_slot': editing_routes_by_slot, 'optional_original_slots': optional_original_slots}
    if production_profile:
        operation['production_profile'] = production_profile
    if visual_constraints:
        operation['visual_constraints'] = copy.deepcopy(visual_constraints)
    try:
        from scripts.visual_selection_policy import registered_editing_work_types
    except ImportError:
        from visual_selection_policy import registered_editing_work_types
    work_types = registered_editing_work_types(operation, previous_operation)
    operation['editing_work_types_by_slot'] = work_types
    if excluded_visual_source_states:
        operation['excluded_visual_sources'] = excluded_visual_source_states
    if instruction_evidence:
        operation['user_instruction_evidence'] = copy.deepcopy(instruction_evidence)
    editing_profile = editing_profile_from_requirement(requirement_text)
    if editing_profile:
        operation['editing_profile'] = editing_profile
    if media_reuse_user_quote:
        operation['media_reuse_permission'] = {'kind': 'unrestricted_media_reuse', 'slot': normalized_slots[0], 'operation_id': operation['operation_id'], 'user_quote': media_reuse_user_quote, 'source': requirement_source}
    if revision_context:
        operation['revision_context'] = copy.deepcopy(revision_context)
    if production_profile == REFERENCE_FOOTAGE_QUICK_CUT_PROFILE:
        target_slot = normalized_slots[0]
        operation.update({'target_slot': target_slot, 'visual_method': 'deterministic_quick_match', 'replace_existing_plan': (Path(target['root']) / 'REDACTED_144' / f'{target_slot}REDACTED_145').is_file()})
        prior_quick_operation = previous_operation or {}
        for field in ('excluded_predecessor_slots', 'cover_source_slot'):
            if prior_quick_operation.get(field):
                operation[field] = copy.deepcopy(prior_quick_operation[field])
        cloud_emphasis = prior_quick_operation.get('execution_config', {}).get('cloud_emphasis')
        if cloud_emphasis:
            operation['execution_config']['cloud_emphasis'] = copy.deepcopy(cloud_emphasis)
    elif normalized_kind in {'full_production', 'story', 'copy'} and visual_layout == SINGLE_TRACK and (not audio_only_copy_rework) or (normalized_kind == 'visual' and (revision_context or {}).get('rebuild_visuals')) or (normalized_kind in {'visual', 'subtitle'} and previous_operation.get('visual_method') == 'semantic_match_unique_source_v1'):
        operation['visual_method'] = 'semantic_match_unique_source_v1'
    local_copy_edit = normalized_kind == 'copy' and bool((revision_context or {}).get('original_onsets') or (revision_context or {}).get('original_deletions') or (revision_context or {}).get('copy_rework'))
    if normalized_kind in {'visual', 'subtitle', 'copy', 'story', 'materials'}:
        prior = previous_operation or {}
        unchanged_spoken_content = normalized_kind in {'visual', 'subtitle'} or audio_only_copy_rework
        retained_takes = {}
        for slot, binding in prior.get('quick_take_bindings', {}).items():
            if slot not in normalized_slots:
                retained_takes[slot] = copy.deepcopy(binding)
                continue
            prior_type = prior.get('editing_work_types_by_slot', {}).get(slot, {})
            prior_route = prior.get('editing_routes_by_slot', {}).get(slot, 'music_led' if prior_type.get('type') == 'atmosphere' else 'voice_led')
            if unchanged_spoken_content and operation['editing_routes_by_slot'].get(slot, 'voice_led') == prior_route and (requested_voice_route in {'', 'original_only'} or requested_voice_route == prior.get('requested_voice_route', '')) and (not work_types.get(slot, {}).get('presenter_gender') or binding.get('speaker_gender') == work_types[slot]['presenter_gender']):
                retained_takes[slot] = copy.deepcopy(binding)
        if retained_takes:
            operation['quick_take_bindings'] = retained_takes
    if normalized_kind in {'visual', 'subtitle'} or local_copy_edit:
        prior = previous_operation if isinstance(previous_operation, dict) else {}
        prior = {**prior, 'visual_contract': visual_contract_for_operation(prior)}
        for field in ('requested_voice_route', 'visual_contract', 'source_voice_overrides'):
            if field == 'visual_contract' and (not set(normalized_slots).intersection(prior.get('scope_slots', []))):
                continue
            if not operation.get(field) and prior.get(field):
                operation[field] = copy.deepcopy(prior[field])
        if normalized_kind == 'visual':
            constraints = (revision_context or {}).get('visual_constraints', [])
            if constraints:
                operation['visual_constraints'] = list(dict.fromkeys([*prior.get('visual_constraints', []), *constraints]))
        if is_cloud_operation(operation) and delivery_target != 'script' and (not (revision_context or {}).get('framing_only')) and (not (revision_context or {}).get('color_only')):
            if len(normalized_slots) != 1:
                raise GateError('REDACTED_496')
            slot = normalized_slots[0]
            if normalized_kind == 'visual':
                overlays = (revision_context or {}).get('prior_text_overlays', {}).get(slot)
                if isinstance(overlays, list):
                    operation['execution_config']['cloud_emphasis'] = [f"{int(row['beat_index'])}:{row['text']}" for row in overlays]
                elif slot in prior.get('scope_slots', []):
                    emphasis = prior.get('execution_config', {}).get('cloud_emphasis')
                    if emphasis is not None:
                        operation['execution_config']['cloud_emphasis'] = copy.deepcopy(emphasis)
            root = Path(target['root'])
            copy_path = root / 'REDACTED_143' / f'{slot}_copy.json'
            stat = copy_path.stat()
            operation.update(target_slot=slot, replace_existing_plan=True, locked_copy_identity={'path': str(copy_path.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}, visual_method='deterministic_quick_match')
            if slot in prior.get('scope_slots', []) and is_cloud_operation(prior):
                for field in ('visual_constraints', 'excluded_predecessor_slots', 'cover_source_slot'):
                    if field in prior:
                        operation[field] = copy.deepcopy(prior[field])
            operation['requested_voice_route'] = str((_artifact_json(copy_path) or {}).get('voice_route', ''))
    if normalized_kind == 'story' and (not requested_voice_route):
        prior_route = inherited_story_voice_route
        if prior_route in {'tts_only', 'original_only', 'mixed_original_tts'}:
            operation['requested_voice_route'] = prior_route
    if requested_voice_route:
        operation['requested_voice_route'] = requested_voice_route
    if requested_tts_voice:
        operation['requested_tts_voice'] = requested_tts_voice
    _remember_cover_decisions(target, requirement_text, normalized_slots)
    _replace_current_operation(target, operation)
    if delivery_target is not None:
        operation['delivery_target'] = delivery_target
    if operation['kind'] not in {'subtitle', 'visual', 'story_preview'} and (not local_copy_edit):
        previous = previous_requirement
        previous_text = str(previous.get('user_text', previous.get('text', ''))).strip() if isinstance(previous, dict) else ''
        same_registered_task = normalized_kind in {'full_production', 'materials'} and (not previous_task_rejected) and (previous_text == creative_text) and (previous.get('required_original_quotes', {}) == resolved_required) and (previous.get('modification', []) == creative_modification) and (previous.get('creative_reference_quotes', []) == creative_reference_quotes) and (previous.get('creative_reference_selection', {}) == creative_reference_selection) and (previous.get('creative_facts_quotes', []) == creative_facts_quotes) and (previous.get('production_profile', '') == production_profile) and (previous.get('visual_constraints', []) == visual_constraints) and (previous.get('editing_routes_by_slot', {}) == editing_routes_by_slot) and isinstance(previous, dict) and (set(normalized_slots or previous.get('scope_slots', [])) == set(previous.get('scope_slots', []))) and (visual_layout == resolve_visual_layout(previous.get('visual_layout'), default=DUAL_TRACK)) and (requested_voice_route == str(previous.get('requested_voice_route', ''))) and (previous.get('media_reuse_permission', {}).get('user_quote', '') == media_reuse_user_quote) and (visual_contract == previous.get('visual_contract', {})) and (source_voice_overrides == previous.get('source_voice_overrides', {}))
        if same_registered_task:
            direction_binding = {field: previous.get(field) for field in ('direction_task_id', 'direction_binding_origin', 'direction_result_path', 'direction_response_path', 'direction_request_path', 'direction_result_candidates', 'direction_response_candidates') if previous.get(field)}
            if not direction_binding.get('direction_task_id'):
                direction_binding.update(_legacy_direction_binding(target, previous))
        else:
            direction_binding = {'direction_task_id': 'REDACTED_250' + secrets.token_hex(12), 'direction_binding_origin': 'registered_task'}
        previous_scope = list(previous.get('scope_slots', [])) if isinstance(previous, dict) else []
        stable_scope = normalized_slots or previous_scope or ['A']
        target['production_requirement'] = {'user_text': creative_text, **({'user_instruction_evidence': copy.deepcopy(instruction_evidence)} if instruction_evidence else {}), **({'media_reuse_permission': copy.deepcopy(operation['media_reuse_permission'])} if operation.get('media_reuse_permission') else {}), 'scope_slots': stable_scope, **({'required_original_quotes': copy.deepcopy(resolved_required)} if resolved_required else {}), 'source': requirement_source, 'updated_at': utc_now(), 'visual_layout': visual_layout, **({'production_profile': production_profile} if production_profile else {}), **({'visual_constraints': copy.deepcopy(visual_constraints)} if visual_constraints else {}), 'editing_routes_by_slot': copy.deepcopy(editing_routes_by_slot), 'editing_work_types_by_slot': copy.deepcopy(work_types), **direction_binding, **({'modification': creative_modification} if creative_modification else {}), **({'creative_reference_quotes': creative_reference_quotes} if creative_reference_quotes else {}), **({'creative_reference_selection': creative_reference_selection} if creative_reference_selection else {}), **({'creative_facts_quotes': creative_facts_quotes} if creative_facts_quotes else {})}
        if requested_voice_route:
            target['production_requirement']['requested_voice_route'] = requested_voice_route
        if requested_tts_voice:
            target['production_requirement']['requested_tts_voice'] = requested_tts_voice
        target['current_requirement'] = {'text': creative_text, **({'user_instruction_evidence': copy.deepcopy(instruction_evidence)} if instruction_evidence else {}), 'scope_slots': stable_scope, **({'required_original_quotes': copy.deepcopy(resolved_required)} if resolved_required else {}), 'source': requirement_source, 'visual_layout': visual_layout, **({'production_profile': production_profile} if production_profile else {}), **({'visual_constraints': copy.deepcopy(visual_constraints)} if visual_constraints else {}), 'editing_routes_by_slot': copy.deepcopy(editing_routes_by_slot), 'editing_work_types_by_slot': copy.deepcopy(work_types), 'direction_task_id': direction_binding['direction_task_id'], **({'modification': creative_modification} if creative_modification else {}), **({'creative_reference_quotes': creative_reference_quotes} if creative_reference_quotes else {}), **({'creative_reference_selection': creative_reference_selection} if creative_reference_selection else {}), **({'creative_facts_quotes': creative_facts_quotes} if creative_facts_quotes else {})}
        if requested_voice_route:
            target['current_requirement']['requested_voice_route'] = requested_voice_route
        if requested_tts_voice:
            target['current_requirement']['requested_tts_voice'] = requested_tts_voice
    save_state(data, path)
    stable = target.get('production_requirement')
    if isinstance(stable, dict):
        return dict(stable)
    return {'user_text': str(target.get('current_requirement', {}).get('text', '')), 'scope_slots': list(target.get('current_requirement', {}).get('scope_slots', [])), 'source': str(target.get('current_requirement', {}).get('source', requirement_source))}

@_serialized_state_write
def record_finish_delivery_operation(package: str | Path, *, scope_slots: Iterable[str], user_quote: str, source: str, visual_layout: str | None=None, refresh_bgm: bool=False, user_message_ids: Iterable[str]=(), user_quotes: Iterable[str]=(), path: str | Path | None=None) -> dict[str, Any]:
    slots = sorted({str(slot).strip().upper() for slot in scope_slots if str(slot).strip()}, key=_slot_sort_key)
    if not slots or not str(user_quote).strip() or (not str(source).strip()):
        raise GateError('REDACTED_497')
    instruction_evidence: list[dict[str, Any]] = []
    if source == 'REDACTED_498':
        try:
            instruction_evidence = verify_user_instruction(user_quote, user_message_ids, user_quotes)
        except UserInstructionEvidenceError as exc:
            raise GateError(str(exc)) from exc
    data = load_state(path)
    target = _registered_package(data, package)
    prior = target.get('current_operation')
    layouts = set()
    for slot in slots:
        plan_path = Path(target['root']) / 'REDACTED_144' / f'{slot}REDACTED_145'
        plan = _artifact_json(plan_path) if plan_path.is_file() else {}
        saved_layout = (plan or {}).get('project', {}).get('visual_layout')
        if saved_layout and visual_layout and (saved_layout != visual_layout):
            raise GateError(f'{slot}REDACTED_499')
        inherited_layout = prior.get('visual_layout') if isinstance(prior, dict) and slot in prior.get('scope_slots', []) else None
        layouts.add(resolve_visual_layout(saved_layout or visual_layout or inherited_layout, default=DUAL_TRACK))
    if len(layouts) != 1:
        raise GateError('REDACTED_500')
    visual_layout = next(iter(layouts))
    operation = {'operation_id': str(prior.get('operation_id', '') if isinstance(prior, dict) else '') or secrets.token_hex(16), 'kind': 'finish_delivery', 'user_text': str(user_quote).strip(), 'scope_slots': slots, 'delivery_target': 'export', 'visual_layout': visual_layout, **({'refresh_bgm': True} if refresh_bgm else {}), 'invoked_by': str(source).strip(), 'updated_at': utc_now(), 'execution_config': copy.deepcopy(prior.get('execution_config', {}) if isinstance(prior, dict) else {})}
    if instruction_evidence:
        operation['user_instruction_evidence'] = copy.deepcopy(instruction_evidence)
    route_sources = [record for record in (target.get('current_requirement'), prior) if isinstance(record, dict)]
    for field in ('editing_routes_by_slot', 'editing_work_types_by_slot', 'required_original_quotes'):
        values = {}
        for record in reversed(route_sources):
            values.update({slot: copy.deepcopy(value) for slot, value in record.get(field, {}).items() if slot in slots and slot in record.get('scope_slots', [])})
        if values:
            operation[field] = values
    for field in ('requested_voice_route', 'requested_tts_voice', 'editing_profile', 'visual_method'):
        value = next((record[field] for record in route_sources if set(slots) <= set(record.get('scope_slots', [])) and record.get(field)), None)
        if value is not None:
            operation[field] = copy.deepcopy(value)
    _remember_cover_decisions(target, user_quote, slots)
    _replace_current_operation(target, operation)
    save_state(data, path)
    return dict(operation)

def guard_package(package: str | Path, operation: str, *, path: str | Path | None=None) -> dict[str, Any]:
    if operation not in OPERATION_STAGES:
        raise GateError(f'REDACTED_501{operation}')
    data = load_state(path)
    parallel_safe_operations = {'build', 'modify_output', 'review', 'prepare_upload', 'upload', 'cloud_verify', 'archive'}
    target = _registered_package(data, package) if operation in parallel_safe_operations else _active(data, package)
    stage = target['stage']
    allowed = OPERATION_STAGES[operation]
    if stage not in allowed:
        raise GateError(f"REDACTED_122{target['name']}REDACTED_502{stage}REDACTED_503{operation}REDACTED_504{', '.join(sorted(allowed))}REDACTED_505")
    return target

def guard_package_path(package_root: str | Path, operation: str, *, path: str | Path | None=None) -> dict[str, Any]:
    requested_root = Path(package_root).expanduser().resolve()
    target = guard_package(requested_root, operation, path=path)
    registered_root = Path(str(target['root'])).expanduser().resolve()
    if requested_root != registered_root:
        raise GateError(f'REDACTED_506{requested_root}REDACTED_507{registered_root}')
    return target

def guard_archived_dispatch(package: str, *, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    archive_record = next((item for item in reversed(data.get('package_archive_index', [])) if isinstance(item, dict) and item.get('package') == package), None)
    if not archive_record:
        raise GateError(f'REDACTED_508{package}')
    if not archive_record.get('user_acceptance'):
        raise GateError(f'REDACTED_122{package}REDACTED_509')
    if not archive_record.get('cloud_verification'):
        raise GateError(f'REDACTED_122{package}REDACTED_510')
    deliverables = archive_record.get('deliverables', [])
    output_slots = {str(item.get('project_slot', '')).strip().upper() for item in deliverables if isinstance(item, dict)}
    required_recorded = archive_record.get('required_slots')
    if not isinstance(required_recorded, list) or not required_recorded:
        required_recorded = _ordinary_slots_for_count(int(archive_record.get('expected_count', 0)))
    expected_slots = {str(slot).strip().upper() for slot in [*required_recorded, *archive_record.get('extra_slots', [])]}
    if output_slots != expected_slots:
        raise GateError(f'REDACTED_122{package}REDACTED_511')
    return archive_record

def guard_source_download(package: str, local_root: str | Path, *, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    root = Path(local_root).expanduser().resolve()
    if root.name != package:
        raise GateError(f'REDACTED_512{root.name} != {package}')
    if 'REDACTED_98' in root.parts:
        raise GateError('REDACTED_513')
    if not root.parent.is_dir():
        raise GateError(f'REDACTED_514{root.parent}')
    registered = [item for item in [data.get('active'), *data.get('suspended_packages', [])] if isinstance(item, dict)]
    if any((item.get('name') == package for item in registered)):
        raise GateError(f'REDACTED_122{package}REDACTED_515')
    if any((Path(str(item.get('root', ''))).expanduser().resolve() == root for item in registered)):
        raise GateError(f'REDACTED_516{root}')
    return {'package': package, 'local_root': str(root), 'operation': 'source_download'}

def _save_with_retired_exports(data: dict[str, Any], target: dict[str, Any], files: list[tuple[str, Path, dict[str, Any]]], *, reason: str, path: str | Path | None) -> dict[str, Any]:
    package_root = Path(target['root']).resolve()
    video_root = Path(os.path.abspath(os.fspath(package_root / 'REDACTED_59' / 'REDACTED_60')))
    resolved_video_root = video_root.resolve()
    retired_at = utc_now()
    package_retired_root = package_root / 'QA' / 'REDACTED_517' / retired_at.replace(':', '-')
    package_archive_volume = os.path.splitdrive(os.path.abspath(os.fspath(package_retired_root)))[0].casefold()
    resolved_video_volume = os.path.splitdrive(os.path.abspath(os.fspath(resolved_video_root)))[0].casefold()
    external_retired_root = bool(package_archive_volume and resolved_video_volume and (package_archive_volume != resolved_video_volume))
    retired_root = resolved_video_root.parent / 'REDACTED_518' / retired_at.replace(':', '-') if external_retired_root else package_retired_root
    resolved_retired_root = retired_root.resolve()
    moves: list[tuple[Path, Path, dict[str, Any]]] = []
    seen: set[Path] = set()
    seen_slots: set[str] = set()
    for slot, current, recorded in files:
        current = Path(os.path.abspath(os.fspath(current.expanduser())))
        destination = (retired_root / slot / current.name).resolve()
        if not _is_controlled_slot(slot) or current.parent != video_root or current.resolve().parent != resolved_video_root or (current.suffix.casefold() != 'REDACTED_61') or (current in seen) or (slot in seen_slots):
            raise GateError(f'REDACTED_519{current}')
        try:
            current.relative_to(package_root)
            if external_retired_root:
                destination.relative_to(resolved_retired_root)
                destination_volume = os.path.splitdrive(os.path.abspath(os.fspath(destination)))[0].casefold()
                current_volume = os.path.splitdrive(os.path.abspath(os.fspath(current.resolve())))[0].casefold()
                if not current_volume or destination_volume != current_volume:
                    raise ValueError('REDACTED_520')
            else:
                destination.relative_to(package_root)
        except ValueError as exc:
            raise GateError('REDACTED_521') from exc
        if not _matches_file_state(current, recorded):
            raise GateError(f'REDACTED_522{current}')
        if destination.exists():
            raise GateError(f'REDACTED_523{destination}')
        seen.add(current)
        seen_slots.add(slot)
        moves.append((current, destination, {'slot': slot, 'from': str(current), 'to': str(destination), **_file_state(current), 'export': copy.deepcopy(recorded)}))
    moved: list[tuple[Path, Path]] = []
    try:
        for current, destination, recorded in moves:
            if not _matches_file_state(current, recorded):
                raise GateError(f'REDACTED_524{current}')
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(current), str(destination))
            moved.append((current, destination))
        if moves:
            evidence = target.setdefault('evidence', {})
            evidence.setdefault('retired_exports', []).append({'at': retired_at, 'reason': reason, 'files': [recorded for _, _, recorded in moves], 'authorization': evidence.get('accepted_rework_authorization')})
        save_state(data, path)
    except Exception:
        for current, destination in reversed(moved):
            if destination.is_file() and (not current.exists()):
                shutil.move(str(destination), str(current))
        raise
    return data

def _unregistered_same_session_outputs(target, slots, *, preservation_authorization=None):
    evidence = target.get('evidence', {})
    registered = _registered_export_slots(evidence.get('exports', {}))
    root = Path(target['root']).resolve()
    files = []
    for slot in sorted(slots, key=_slot_sort_key):
        output = root / 'REDACTED_59' / 'REDACTED_60' / f"{target['name']}{slot}REDACTED_61"
        if slot in registered or not output.is_file():
            continue
        authorization = preservation_authorization or {}
        if slot in authorization.get('slots', []):
            if output.resolve().parent != (root / 'REDACTED_59' / 'REDACTED_60').resolve() or output.stat().st_size <= 0:
                raise GateError(f'{slot}REDACTED_525')
            files.append((slot, output, {'path': str(output.resolve()), **_file_state(output), 'provenance': 'user_authorized_historical_output_preservation_only', 'content_approved': False, 'current_project_verified': False, 'preservation_authorization': copy.deepcopy(authorization), 'project_registration_snapshot': copy.deepcopy(evidence.get('jianying_projects', {}).get(slot))}))
            continue
        superseded = []
        for item in evidence.get('superseded_exports', []):
            if not isinstance(item, dict) or str(item.get('slot', '')).strip().upper() != slot:
                continue
            recorded = item.get('export')
            if not isinstance(recorded, dict):
                continue
            recorded_path = Path(str(recorded.get('path', ''))).expanduser().resolve()
            if recorded_path == output.resolve():
                superseded.append((item, recorded))
        if superseded:
            matching = [pair for pair in superseded if _matches_file_state(output, pair[1])]
            if len(matching) != 1:
                if not matching:
                    raise GateError(f'{slot}REDACTED_526')
                raise GateError(f'{slot}REDACTED_527')
            item, recorded = matching[0]
            files.append((slot, output, {'path': str(output.resolve()), **_file_state(output), 'provenance': 'superseded_registered_export', 'superseded_export': copy.deepcopy(item), 'source_project': copy.deepcopy(recorded.get('jianying_project'))}))
            continue
        proven = verified_committed_same_session_export(target, slot)
        if proven is None or proven.resolve() != output.resolve():
            raise GateError(f'{slot}REDACTED_528')
        project = evidence['jianying_projects'][slot]
        files.append((slot, output, {'path': str(output.resolve()), **_file_state(output), 'provenance': 'committed_same_session_export_without_export_registration', 'source_transaction': copy.deepcopy(project['transaction']), 'source_project': {key: copy.deepcopy(project[key]) for key in ('name', 'path', 'plan')}}))
    return files

def editing_reopen_required(target: dict[str, Any], slots: Iterable[str], *, preserve_unregistered_slots=()) -> bool:
    if target.get('stage') != 'editing':
        return True
    selected = {str(slot).strip().upper() for slot in slots}
    evidence = target.get('evidence', {})
    if selected.intersection(evidence.get('protected_accepted_slots', [])):
        raise GateError('REDACTED_529')
    if preserve_unregistered_slots:
        if not set(preserve_unregistered_slots) <= selected:
            raise GateError('REDACTED_530')
        return True
    return bool(selected.intersection(_registered_export_slots(evidence.get('exports', {}))) or _unregistered_same_session_outputs(target, selected))

@_serialized_state_write
def reopen_editing(package: str, slots: list[str], reason: str, user_quote: str='', source: str='', *, path: str | Path | None=None, preserve_unregistered_slots: list[str] | None=None, user_message_ids: list[str] | None=None, user_quotes: list[str] | None=None) -> dict[str, Any]:
    if not reason.strip():
        raise GateError('REDACTED_531')
    normalized_slots = sorted({str(slot).strip().upper() for slot in slots if str(slot).strip()}, key=_slot_sort_key)
    if not normalized_slots or any((not _is_controlled_slot(slot) for slot in normalized_slots)):
        raise GateError('REDACTED_532')
    data = load_state(path)
    target = _registered_package(data, package)
    unaccepted_stages = {'exported', 'technical_qa_passed', 'visual_qa_passed'}
    accepted_stages = {'user_accepted', 'cloud_verified'}
    stage = target['stage']
    preserved_slots = sorted(set(preserve_unregistered_slots or []), key=_slot_sort_key)
    preservation_authorization = None
    if preserved_slots:
        if not set(preserved_slots) <= set(normalized_slots):
            raise GateError('REDACTED_530')
        try:
            from scripts.aheng_user_evidence import verify_user_instruction
        except ImportError:
            from aheng_user_evidence import verify_user_instruction
        instruction_evidence = verify_user_instruction(user_quote, user_message_ids or [], user_quotes or [])
        preservation_authorization = {'slots': preserved_slots, 'user_quote': user_quote, 'source': source, 'instruction_evidence': instruction_evidence}
        for slot in preserved_slots:
            expected = Path(target['root']) / 'REDACTED_59' / 'REDACTED_60' / f"{target['name']}{slot}REDACTED_61"
            if not expected.is_file() or expected.stat().st_size <= 0:
                raise GateError(f'{slot}REDACTED_533')
    editing_exports = stage == 'editing' and editing_reopen_required(target, normalized_slots, preserve_unregistered_slots=preserved_slots)
    if stage not in unaccepted_stages | accepted_stages and (not editing_exports):
        raise GateError(f'REDACTED_534{stage}REDACTED_535')
    evidence = target.setdefault('evidence', {})
    registered_projects = evidence.get('jianying_projects', {})
    if not isinstance(registered_projects, dict):
        raise GateError('REDACTED_536')
    exports = evidence.get('exports', {})
    if not isinstance(exports, dict):
        raise GateError('REDACTED_276')
    export_slots = _registered_export_slots(exports)
    new_slots = set(normalized_slots) - set(registered_projects)
    if new_slots.intersection(export_slots):
        raise GateError('REDACTED_537')
    if new_slots:
        operation = target.get('current_operation') or {}
        if stage not in unaccepted_stages | {'editing'} or operation.get('kind') not in {'full_production', 'cloud_cut_tts', 'cloud_cut_original'} or (not operation.get('operation_id')) or (not new_slots <= set(operation.get('scope_slots', []))):
            raise GateError('REDACTED_538')
        if new_slots == set(normalized_slots):
            target['stage'] = 'editing'
            save_state(data, path)
            return copy.deepcopy(target)
    if stage in accepted_stages:
        registered_slots = sorted((str(slot) for slot in registered_projects if _is_controlled_slot(str(slot))), key=_slot_sort_key)
        if normalized_slots != registered_slots:
            raise GateError('REDACTED_539')
        if not user_quote.strip() or not source.strip():
            raise GateError('REDACTED_540')
        evidence['accepted_rework_authorization'] = {'user_quote': user_quote.strip(), 'source': source.strip(), 'at': utc_now()}
    selected = set(normalized_slots)
    retired_files = []
    missing_registered_exports = []
    for key, value in exports.items():
        slot = str(value['jianying_project']['slot']).strip().upper()
        if slot not in selected:
            continue
        registered_path = Path(os.path.abspath(os.fspath(Path(str(value.get('path', ''))).expanduser())))
        if not registered_path.exists():
            missing_registered_exports.append({'slot': slot, 'path': str(registered_path), 'reason': reason.strip(), 'detected_at': utc_now(), 'export': copy.deepcopy(value)})
            continue
        retired_files.append((slot, registered_path, value))
    unregistered_outputs = _unregistered_same_session_outputs(target, selected, preservation_authorization=preservation_authorization)
    if unregistered_outputs:
        _idle_render_lane_proof(data)
        retired_files.extend(unregistered_outputs)
    evidence['exports'] = {key: value for key, value in exports.items() if str(value['jianying_project']['slot']).strip().upper() not in selected}
    if missing_registered_exports:
        evidence.setdefault('missing_registered_exports', []).append({'at': utc_now(), 'reason': reason.strip(), 'files': missing_registered_exports, 'authorization': evidence.get('accepted_rework_authorization')})

    def qa_mentions_selected(value: Any) -> bool:
        qa_text = str(value).replace('/', '\\')
        return any((f'\\{slot}_' in qa_text or f'\\{slot}\\' in qa_text or f'{package}{slot}REDACTED_61' in qa_text for slot in selected))
    technical_qa = evidence.get('technical_qa')
    if isinstance(technical_qa, list):
        evidence['technical_qa'] = [item for item in technical_qa if not qa_mentions_selected(item)]
        if not evidence['technical_qa']:
            evidence.pop('technical_qa', None)
    elif technical_qa is not None:
        evidence.pop('technical_qa', None)
    evidence.pop('visual_qa', None)
    if stage in accepted_stages:
        evidence.pop('user_acceptance', None)
        evidence.pop('cloud_verification', None)
    target['stage'] = 'editing'
    operation = target.get('current_operation') or {}
    context = operation.get('revision_context') or {}
    if operation.get('kind') == 'visual' and (context.get('framing_only') is True or context.get('color_only') is True) and (selected == set(operation.get('scope_slots', []))):
        try:
            from scripts.aheng_framing_revision import capture_framing_revision
        except ImportError:
            from aheng_framing_revision import capture_framing_revision
        if context.get('color_only'):
            from scripts.aheng_color_revision import capture_color_revision
            rebased = capture_color_revision(Path(target['root']), normalized_slots)
            rebased['color_span_ids_by_slot'] = copy.deepcopy(context['color_span_ids_by_slot'])
            rebased['color_revision_feedback'] = reason.strip()
        else:
            rebased = capture_framing_revision(Path(target['root']), normalized_slots)
        operation['revision_context'] = {**context, **rebased}
    return _save_with_retired_exports(data, target, retired_files, reason=reason.strip(), path=path)

def rejected_local_export_plan(active: dict[str, Any], slots: list[str]) -> dict[str, Any]:
    package = str(active['name'])
    normalized_slots = sorted({str(slot).strip().upper() for slot in slots if str(slot).strip()}, key=_slot_sort_key)
    if not normalized_slots or any((not _is_controlled_slot(slot) for slot in normalized_slots)):
        raise GateError('REDACTED_541')
    if active.get('stage') != 'editing':
        raise GateError('REDACTED_542')
    evidence = active.get('evidence', {})
    accepted_rework = evidence.get('accepted_rework_authorization')
    if accepted_rework is not None and (not isinstance(accepted_rework, dict) or not accepted_rework.get('user_quote') or (not accepted_rework.get('source'))):
        raise GateError('REDACTED_543')
    exports = evidence.get('exports', {})
    if not isinstance(exports, dict):
        raise GateError('REDACTED_276')

    def entry_slot(key: str, value: Any) -> str:
        project = value.get('jianying_project', {}) if isinstance(value, dict) else {}
        slot = str(project.get('slot', '')).strip().upper() if isinstance(project, dict) else ''
        if not slot:
            stem = Path(str(key)).stem
            slot = stem[len(package):].strip().upper() if stem.startswith(package) else ''
        if not _is_controlled_slot(slot):
            return ''
        return slot
    projects = evidence.get('jianying_projects', {})
    if not isinstance(projects, dict) or not projects:
        raise GateError('REDACTED_544')
    package_root = Path(str(active.get('root', ''))).expanduser().resolve()
    video_root = package_root / 'REDACTED_59' / 'REDACTED_60'
    targets: list[Path] = []
    selected = set(normalized_slots)
    for slot in normalized_slots:
        current_project = projects.get(slot)
        if not isinstance(current_project, dict):
            raise GateError(f'REDACTED_545{slot}REDACTED_546')
        target = (video_root / f'{package}{slot}REDACTED_61').resolve()
        if target.parent != video_root.resolve():
            raise GateError(f'REDACTED_547{target}')
        slot_exports = [value for key, value in exports.items() if entry_slot(str(key), value) == slot]
        if len(slot_exports) > 1:
            raise GateError(f'REDACTED_545{slot}REDACTED_548')
        if slot_exports:
            old_export = slot_exports[0]
            old_path = Path(str(old_export.get('path', ''))).expanduser().resolve()
            if old_path != target:
                raise GateError(f'REDACTED_545{slot}REDACTED_549{old_path}')
            if not _matches_file_state(target, old_export):
                raise GateError(f'REDACTED_545{slot}REDACTED_550')
            old_project = old_export.get('jianying_project', {})
            old_name = str(old_project.get('name', '')).strip()
            old_path_text = str(old_project.get('path', '')).strip()
            current_name = str(current_project.get('name', '')).strip()
            current_path_text = str(current_project.get('path', '')).strip()
            same_project = old_name == current_name
            if old_path_text and current_path_text:
                same_project = same_project and Path(old_path_text).expanduser().resolve() == Path(current_path_text).expanduser().resolve()
            current_finish = evidence.get('native_finishes', {}).get(slot)
            predates_current_finish = isinstance(current_finish, dict) and _file_predates_native_finish(target, current_finish)
            if same_project and (not predates_current_finish):
                raise GateError(f'REDACTED_545{slot}REDACTED_551')
        elif target.is_file():
            current_finish = evidence.get('native_finishes', {}).get(slot)
            finish_matches_project = isinstance(current_finish, dict) and current_finish.get('project_path') == current_project.get('path') and (current_finish.get('project_name') == current_project.get('name')) and (current_finish.get('project_latest_modified') == current_project.get('latest_modified')) and (current_finish.get('plan') == current_project.get('plan'))
            predates_current = _file_predates_native_finish(target, current_finish) if finish_matches_project else _file_predates_registered_project(target, current_project)
            if not predates_current:
                raise GateError(f'REDACTED_545{slot}REDACTED_552')
        if target.is_file():
            targets.append(target)
    if not targets:
        raise GateError('REDACTED_553')
    retired_files = [(next((slot for slot in normalized_slots if target.stem == f'{package}{slot}')), target, _file_state(target)) for target in targets]
    return {'files': retired_files, 'slots': normalized_slots, 'retained_exports': {key: value for key, value in exports.items() if entry_slot(str(key), value) not in selected}}

@_serialized_state_write
def retire_rejected_local_exports(package: str, slots: list[str], user_quote: str='', source: str='', *, path: str | Path | None=None, expected_operation_id: str | None=None) -> dict[str, Any]:
    data = load_state(path)
    active = _registered_package(data, package)
    if expected_operation_id is not None:
        operation = _output_retirement_operation(active, slots)
        if operation.get('operation_id') != expected_operation_id:
            raise GateError('REDACTED_554')
    _idle_render_lane_proof(data)
    plan = rejected_local_export_plan(active, slots)
    normalized_slots = plan['slots']
    selected = set(normalized_slots)
    retired_files = plan['files']
    evidence = active.setdefault('evidence', {})
    evidence['exports'] = plan['retained_exports']

    def qa_mentions_selected(value: Any) -> bool:
        qa_text = str(value).replace('/', '\\')
        return any((f'\\{slot}_' in qa_text or f'\\{slot}\\' in qa_text or f'{package}{slot}REDACTED_61' in qa_text for slot in selected))
    technical_qa = evidence.get('technical_qa')
    if isinstance(technical_qa, list):
        evidence['technical_qa'] = [item for item in technical_qa if not qa_mentions_selected(item)]
        if not evidence['technical_qa']:
            evidence.pop('technical_qa', None)
    elif technical_qa is not None:
        evidence.pop('technical_qa', None)
    evidence.pop('visual_qa', None)
    return _save_with_retired_exports(data, active, retired_files, reason=f"REDACTED_555{expected_operation_id}: {operation['user_text']}" if expected_operation_id is not None else 'REDACTED_556', path=path)

@_serialized_state_write
def retire_mislocated_export(package: str, slot: str, misplaced_file: str | Path, user_quote: str, source: str, *, path: str | Path | None=None) -> dict[str, Any]:
    if not user_quote.strip() or not source.strip():
        raise GateError('REDACTED_557')
    normalized_slot = str(slot).strip().upper()
    if not _is_controlled_slot(normalized_slot):
        raise GateError('REDACTED_558')
    data = load_state(path)
    target = _registered_package(data, package)
    if target.get('stage') != 'editing':
        raise GateError('REDACTED_559')
    projects = target.get('evidence', {}).get('jianying_projects', {})
    if not isinstance(projects, dict) or not isinstance(projects.get(normalized_slot), dict):
        raise GateError(f'REDACTED_545{normalized_slot}REDACTED_560')
    package_root = Path(str(target.get('root', ''))).expanduser().resolve()
    expected = (package_root / 'REDACTED_59' / 'REDACTED_60' / f'{package}{normalized_slot}REDACTED_61').resolve()
    if expected.is_file():
        raise GateError(f'REDACTED_561{expected}')
    misplaced = Path(misplaced_file).expanduser().resolve()
    if misplaced.name != expected.name or not misplaced.is_file():
        raise GateError(f'REDACTED_562{expected.name}')
    registered = []
    if isinstance(data.get('active'), dict):
        registered.append(data['active'])
    registered.extend((item for item in data.get('suspended_packages', []) if isinstance(item, dict)))
    allowed_wrong_roots = {(Path(str(item.get('root', ''))).expanduser().resolve() / 'REDACTED_59' / 'REDACTED_60').resolve() for item in registered if str(item.get('name', '')) != package}
    if misplaced.parent not in allowed_wrong_roots:
        raise GateError(f'REDACTED_563{misplaced}')
    for item in registered:
        item_exports = item.get('evidence', {}).get('exports', {})
        if not isinstance(item_exports, dict):
            continue
        for export in item_exports.values():
            if not isinstance(export, dict) or not str(export.get('path', '')).strip():
                continue
            if Path(str(export['path'])).expanduser().resolve() == misplaced:
                raise GateError(f'REDACTED_564{misplaced}')
    before = misplaced.stat()
    time.sleep(0.25)
    after = misplaced.stat()
    if before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns:
        raise GateError(f'REDACTED_565{misplaced}')
    retired = {'path': str(misplaced), 'bytes': after.st_size, 'modified_ns': after.st_mtime_ns}
    misplaced.unlink()
    return {'package': package, 'slot': normalized_slot, 'expected_export': str(expected), 'retired_mislocated_export': retired}

@_serialized_state_write
def set_output_slots(package: str, slots: Iterable[str], user_quote: str, source: str, *, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    target = _registered_package(data, package)
    _set_output_slots(target, slots, user_quote, source)
    selected = list(target.get('required_slots', []))
    operation = target.get('current_operation')
    if isinstance(operation, dict) and operation.get('kind') == 'full_production':
        current_scope = [str(slot).strip().upper() for slot in operation.get('scope_slots', []) if str(slot).strip()]
        if set(selected) < set(current_scope):
            if str(operation.get('user_text', '')).strip() != user_quote.strip():
                raise GateError('REDACTED_566')
            operation['scope_slots'] = list(selected)
            operation['updated_at'] = utc_now()
            for field in ('optional_original_slots', 'source_voice_overrides', 'required_original_quotes'):
                value = operation.get(field)
                if isinstance(value, list):
                    operation[field] = [slot for slot in value if slot in selected]
                elif isinstance(value, dict):
                    operation[field] = {slot: row for slot, row in value.items() if slot in selected}
            for requirement_key in ('production_requirement', 'current_requirement'):
                requirement = target.get(requirement_key)
                if isinstance(requirement, dict):
                    requirement['scope_slots'] = list(selected)
        quick_take_fields = ('quick_take_policy', 'quick_take_bindings', 'quick_take_resolution')
        excluded_quick_slots = set(operation.get('quick_take_bindings', {})) - set(selected) if isinstance(operation.get('quick_take_bindings'), dict) else set()
        if (not {'A', 'B'} <= set(selected) or excluded_quick_slots) and any((field in operation for field in quick_take_fields)):
            if str(operation.get('user_text', '')).strip() != user_quote.strip():
                raise GateError('REDACTED_566')
            for field in quick_take_fields:
                operation.pop(field, None)
            operation['updated_at'] = utc_now()
    save_state(data, path)
    return data

@_serialized_state_write
def select_delivery_slots(package: str, slots: Iterable[str], user_quote: str, source: str, *, path: str | Path | None=None) -> dict[str, Any]:
    if not user_quote.strip() or not source.strip():
        raise GateError('REDACTED_567')
    normalized = sorted({str(slot).strip().upper() for slot in slots}, key=_slot_sort_key)
    if not normalized or any((not _is_controlled_slot(slot) for slot in normalized)):
        raise GateError('REDACTED_568')
    data = load_state(path)
    target = _registered_package(data, package)
    if target.get('stage') not in {'editing', 'exported'}:
        raise GateError('REDACTED_569')
    evidence = target.setdefault('evidence', {})
    exports = evidence.get('exports', {})
    projects = evidence.get('jianying_projects', {})
    finishes = evidence.get('native_finishes', {})
    if not isinstance(exports, dict) or not isinstance(projects, dict):
        raise GateError('REDACTED_570')
    export_slots = _registered_export_slots(exports)
    selected = set(normalized)
    if not selected <= export_slots:
        raise GateError(f'REDACTED_571{normalized}REDACTED_572{sorted(export_slots, key=_slot_sort_key)}')
    excluded_slots = sorted(export_slots - selected, key=_slot_sort_key)
    evidence.setdefault('excluded_delivery_registrations', []).append({'at': utc_now(), 'authorization': {'user_quote': user_quote.strip(), 'source': source.strip()}, 'selected_slots': normalized, 'excluded_slots': excluded_slots, 'exports': {name: copy.deepcopy(row) for name, row in exports.items() if _registered_export_slot(name, row) not in selected}, 'projects': {slot: copy.deepcopy(projects[slot]) for slot in excluded_slots if slot in projects}, 'native_finishes': {slot: copy.deepcopy(finishes[slot]) for slot in excluded_slots if isinstance(finishes, dict) and slot in finishes}})
    evidence['exports'] = {name: row for name, row in exports.items() if _registered_export_slot(name, row) in selected}
    evidence['jianying_projects'] = {slot: row for slot, row in projects.items() if str(slot).upper() in selected}
    if isinstance(finishes, dict):
        evidence['native_finishes'] = {slot: row for slot, row in finishes.items() if str(slot).upper() in selected}
    evidence.pop('technical_qa', None)
    evidence.pop('visual_qa', None)
    target['required_slots'] = normalized
    target['extra_slots'] = []
    target['expected_count'] = len(normalized)
    target['stage'] = 'exported'
    evidence['output_slot_configuration'] = {'required_slots': normalized, 'extra_slots': [], 'user_quote': user_quote.strip(), 'source': source.strip(), 'at': utc_now(), 'reason': 'explicit_delivery_subset'}
    save_state(data, path)
    return data

def _set_output_slots(target: dict[str, Any], slots: Iterable[str], user_quote: str, source: str) -> None:
    if not user_quote.strip() or not source.strip():
        raise GateError('REDACTED_573')
    normalized = [str(slot).strip().upper() for slot in slots]
    if not normalized or len(set(normalized)) != len(normalized):
        raise GateError('REDACTED_574')
    if any((not _is_controlled_slot(slot) for slot in normalized)):
        raise GateError('REDACTED_575')
    normalized.sort(key=_slot_sort_key)
    if target['stage'] != 'editing':
        raise GateError('REDACTED_576')
    extra_slots = {str(slot).strip().upper() for slot in target.get('extra_slots', [])}
    overlap = set(normalized) & extra_slots
    if overlap:
        raise GateError('REDACTED_577' + ', '.join(sorted(overlap, key=_slot_sort_key)))
    known_slots = set(normalized) | extra_slots
    projects = target.get('evidence', {}).get('jianying_projects', {})
    exports = target.get('evidence', {}).get('exports', {})
    project_slots = {str(slot).strip().upper() for slot in projects} if isinstance(projects, dict) else set()
    export_slots = _registered_export_slots(exports) if isinstance(exports, dict) else set()
    unknown = (project_slots | export_slots) - known_slots
    if unknown:
        raise GateError('REDACTED_578' + ', '.join(sorted(unknown, key=_slot_sort_key)))
    target['expected_count'] = len(normalized)
    target['required_slots'] = normalized
    target.setdefault('evidence', {})['output_slot_configuration'] = {'required_slots': normalized, 'extra_slots': sorted(extra_slots, key=_slot_sort_key), 'user_quote': user_quote.strip(), 'source': source.strip(), 'at': utc_now()}

@_serialized_state_write
def extend_accepted_output_set(package: str, additional_count: int, user_quote: str, source: str, *, allow_missing_delivered_files: bool=False, path: str | Path | None=None) -> dict[str, Any]:
    if additional_count < 1:
        raise GateError('REDACTED_579')
    if not user_quote.strip() or not source.strip():
        raise GateError('REDACTED_580')
    data = load_state(path)
    live = [data.get('active'), *data.get('suspended_packages', [])]
    if any((isinstance(row, dict) and row.get('name') == package for row in live)):
        target = _registered_package(data, package)
    else:
        history = [row for row in data.get('package_archive_index', []) if row.get('package') == package and row.get('archive_kind') == 'completed_in_place']
        if len(history) != 1 or not isinstance(history[0].get('registration_snapshot'), dict):
            raise GateError('REDACTED_581')
        target = copy.deepcopy(history[0]['registration_snapshot'])
        if not Path(target['root']).is_dir():
            raise GateError('REDACTED_582')
        if any((isinstance(row, dict) and Path(str(row.get('root', ''))).resolve() == Path(target['root']).resolve() for row in live)):
            raise GateError('REDACTED_583')
        data.setdefault('suspended_packages', []).append(target)
    previous_stage = str(target.get('stage', ''))
    if previous_stage not in {'exported', 'technical_qa_passed', 'visual_qa_passed', 'user_accepted', 'cloud_verified'}:
        raise GateError('REDACTED_584')
    previous_required = target.get('required_slots')
    if not isinstance(previous_required, list) or not previous_required:
        previous_required = _ordinary_slots_for_count(int(target.get('expected_count', 0)))
    previous_required = sorted({str(slot).strip().upper() for slot in previous_required}, key=_slot_sort_key)
    if any((re.fullmatch('REDACTED_585', slot) is None for slot in previous_required)):
        raise GateError('REDACTED_586')
    evidence = target.setdefault('evidence', {})
    projects = evidence.get('jianying_projects', {})
    exports = evidence.get('exports', {})
    if not isinstance(projects, dict) or not isinstance(exports, dict):
        raise GateError('REDACTED_587')
    project_slots = {str(slot).strip().upper() for slot in projects}
    export_slots = _registered_export_slots(exports)
    missing_delivered_files = []
    for export in exports.values():
        for artifact in (export, export.get('cover')):
            if artifact is None:
                continue
            artifact_path = Path(str(artifact.get('path', '')))
            if not artifact_path.is_file():
                if allow_missing_delivered_files:
                    missing_delivered_files.append({'path': str(artifact_path), 'bytes': artifact.get('bytes'), 'modified_ns': artifact.get('modified_ns')})
                    continue
                raise GateError('REDACTED_588')
            if _file_state(artifact_path) != {'bytes': artifact.get('bytes'), 'modified_ns': artifact.get('modified_ns')}:
                raise GateError('REDACTED_588')
    if missing_delivered_files:
        if previous_stage not in {'visual_qa_passed', 'user_accepted', 'cloud_verified'}:
            raise GateError('REDACTED_589')
        evidence['human_delivery_registration_authorization'] = {'missing_files': missing_delivered_files, 'user_quote': user_quote.strip(), 'source': source.strip(), 'at': utc_now()}
    required_set = set(previous_required)
    if project_slots != required_set or export_slots != required_set:
        raise GateError('REDACTED_590')
    occupied = set(previous_required) | project_slots | export_slots | {str(slot).strip().upper() for slot in target.get('extra_slots', [])}
    last_rank = max((int(_slot_sort_key(slot)[1]) for slot in occupied if re.fullmatch('REDACTED_585', slot)))
    added_slots = [_ordinary_slot_name(last_rank + offset) for offset in range(additional_count)]
    new_required = previous_required + added_slots
    recorded_at = utc_now()
    target['stage'] = 'editing'
    target['expected_count'] = len(new_required)
    target['required_slots'] = new_required
    evidence['protected_accepted_slots'] = previous_required
    extension_key = 'accepted_output_extension' if previous_stage in {'user_accepted', 'cloud_verified'} else 'rendered_output_extension'
    evidence[extension_key] = {'previous_stage': previous_stage, 'previous_required_slots': previous_required, 'added_slots': added_slots, 'required_slots': new_required, 'user_quote': user_quote.strip(), 'source': source.strip(), 'at': recorded_at}
    evidence['output_slot_configuration'] = {'required_slots': new_required, 'extra_slots': sorted({str(slot).strip().upper() for slot in target.get('extra_slots', [])}, key=_slot_sort_key), 'user_quote': user_quote.strip(), 'source': source.strip(), 'at': recorded_at, 'reason': 'append_after_acceptance' if previous_stage in {'user_accepted', 'cloud_verified'} else 'append_after_render'}
    save_state(data, path)
    return {'package': package, 'stage': 'editing', 'protected_accepted_slots': previous_required, 'added_slots': added_slots, 'required_slots': new_required}

@_serialized_state_write
def reset_output_set_after_upstream_change(package: str, required_slots: Iterable[str], extra_slots: Iterable[str], reason: str, user_quote: str, source: str, *, retire_current_artifacts: bool=False, path: str | Path | None=None) -> dict[str, Any]:
    if not reason.strip() or not user_quote.strip() or (not source.strip()):
        raise GateError('REDACTED_591')
    required = [str(slot).strip().upper() for slot in required_slots]
    extras = [str(slot).strip().upper() for slot in extra_slots]
    if not required or len(set(required)) != len(required):
        raise GateError('REDACTED_592')
    if len(set(extras)) != len(extras):
        raise GateError('REDACTED_593')
    if any((not _is_controlled_slot(slot) for slot in [*required, *extras])):
        raise GateError('REDACTED_594')
    if set(required) & set(extras):
        raise GateError('REDACTED_595')
    required.sort(key=_slot_sort_key)
    extras.sort(key=_slot_sort_key)
    data = load_state(path)
    target = _registered_package(data, package)
    if target.get('stage') != 'editing':
        raise GateError('REDACTED_596')
    package_root = Path(str(target.get('root', ''))).expanduser().resolve()
    if package_root.name != package or not package_root.is_dir():
        raise GateError(f'REDACTED_597{package_root}')
    evidence = target.setdefault('evidence', {})
    projects = evidence.get('jianying_projects', {})
    exports = evidence.get('exports', {})
    if not isinstance(projects, dict) or not isinstance(exports, dict):
        raise GateError('REDACTED_598')
    for slot, project in projects.items():
        project_path = Path(str(project.get('path', ''))).expanduser().resolve()
        if project_path.is_dir() and _jianying_draft_is_open(project_path):
            raise GateError(f'REDACTED_545{slot}REDACTED_599')
    previous_required = target.get('required_slots')
    if not isinstance(previous_required, list) or not previous_required:
        previous_required = _ordinary_slots_for_count(int(target.get('expected_count', 0)))
    previous_extras = {str(slot).strip().upper() for slot in target.get('extra_slots', [])}
    previous_slots = {str(slot).strip().upper() for slot in previous_required} | previous_extras
    discovered_artifact_slots: set[str] = set()
    artifact_patterns = ((package_root / 'REDACTED_133', 'REDACTED_232', '_story'), (package_root / 'REDACTED_143', 'REDACTED_330', '_copy'), (package_root / 'REDACTED_144', 'REDACTED_174', ''))
    for directory, pattern, suffix in artifact_patterns:
        if not directory.is_dir():
            continue
        for artifact in directory.glob(pattern):
            if artifact.name.casefold() == 'source_story.json':
                continue
            stem = artifact.stem
            if suffix and stem.endswith(suffix):
                stem = stem[:-len(suffix)]
            slot = stem.strip().upper()
            if _is_controlled_slot(slot):
                discovered_artifact_slots.add(slot)
    previous_slots |= discovered_artifact_slots
    obsolete_slots = previous_slots - set(required) - set(extras)

    def export_slot(key: str, value: Any) -> str:
        project = value.get('jianying_project') if isinstance(value, dict) else None
        slot = str(project.get('slot', '')).strip().upper() if isinstance(project, dict) else ''
        if not slot:
            stem = Path(str(key)).stem
            slot = stem[len(package):] if stem.startswith(package) else ''
        if not _is_controlled_slot(slot):
            raise GateError(f'REDACTED_600{key}')
        return slot
    retired_at = utc_now()
    retired_root = package_root / 'QA' / 'REDACTED_601' / retired_at.replace(':', '-')
    moves: list[tuple[Path, Path, str]] = []
    seen_sources: set[Path] = set()

    def plan_move(current: Path, destination: Path, label: str, recorded: dict[str, Any] | None=None) -> None:
        resolved = current.expanduser().resolve()
        try:
            resolved.relative_to(package_root)
        except ValueError as exc:
            raise GateError(f'REDACTED_602{resolved}') from exc
        if not resolved.is_file():
            raise GateError(f'REDACTED_603{resolved}')
        if recorded is not None and (not _matches_file_state(resolved, recorded)):
            raise GateError(f'REDACTED_604{resolved}')
        destination = destination.resolve()
        try:
            destination.relative_to(retired_root.resolve())
        except ValueError as exc:
            raise GateError(f'REDACTED_605{destination}') from exc
        if destination.exists():
            raise GateError(f'REDACTED_606{destination}')
        if resolved not in seen_sources:
            seen_sources.add(resolved)
            moves.append((resolved, destination, label))
    for key, export in exports.items():
        if not isinstance(export, dict):
            raise GateError(f'REDACTED_607{key}')
        slot = export_slot(str(key), export)
        output_path = Path(str(export.get('path', '')))
        plan_move(output_path, retired_root / 'renders' / slot / output_path.name, f'REDACTED_608{slot}', export)
        cover = export.get('cover')
        if isinstance(cover, dict) and str(cover.get('path', '')).strip():
            cover_path = Path(str(cover['path']))
            plan_move(cover_path, retired_root / 'renders' / slot / cover_path.name, f'REDACTED_609{slot}', cover)
    artifact_slots = previous_slots if retire_current_artifacts else obsolete_slots
    for slot in sorted(artifact_slots, key=_slot_sort_key):
        for relative in (Path('REDACTED_133') / f'{slot}_story.json', Path('REDACTED_143') / f'{slot}_copy.json', Path('REDACTED_144') / f'{slot}REDACTED_145'):
            current = package_root / relative
            if current.is_file():
                plan_move(current, retired_root / 'REDACTED_610' / relative, f'REDACTED_611{slot}')
    if retire_current_artifacts:
        current = package_root / 'REDACTED_133' / 'source_story.json'
        if current.is_file():
            plan_move(current, retired_root / 'REDACTED_610' / 'REDACTED_133' / current.name, 'REDACTED_612')
    retired_files: list[dict[str, Any]] = []
    moved: list[tuple[Path, Path]] = []
    try:
        for current, destination, label in moves:
            before = _file_state(current)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(current), str(destination))
            moved.append((current, destination))
            retired_files.append({'kind': label, 'from': str(current), 'to': str(destination), **before})
        evidence['jianying_projects'] = {}
        evidence['exports'] = {}
        evidence.pop('archived_rework_slots', None)
        evidence.pop('native_finishes', None)
        evidence.pop('technical_qa', None)
        evidence.pop('visual_qa', None)
        evidence.setdefault('invalidated_downstream', []).append({'at': retired_at, 'reason': reason.strip(), 'authorization': {'user_quote': user_quote.strip(), 'source': source.strip()}, 'previous_required_slots': sorted(set(previous_slots) - previous_extras, key=_slot_sort_key), 'previous_extra_slots': sorted(previous_extras, key=_slot_sort_key), 'new_required_slots': required, 'new_extra_slots': extras, 'invalidated_projects': projects, 'retired_current_artifacts': retire_current_artifacts, 'retired_files': retired_files})
        target['required_slots'] = required
        target['extra_slots'] = extras
        target['expected_count'] = len(required)
        target['stage'] = 'editing'
        evidence['output_slot_configuration'] = {'required_slots': required, 'extra_slots': extras, 'user_quote': user_quote.strip(), 'source': source.strip(), 'at': retired_at, 'reason': reason.strip()}
        save_state(data, path)
    except Exception:
        for current, destination in reversed(moved):
            if destination.is_file() and (not current.exists()):
                current.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(destination), str(current))
        raise
    return data

@_serialized_state_write
def correct_active_expected_count(package: str, expected_count: int, user_quote: str, source: str, *, path: str | Path | None=None) -> dict[str, Any]:
    if expected_count < 1:
        raise GateError('REDACTED_613')
    if not user_quote.strip() or not source.strip():
        raise GateError('REDACTED_614')
    data = load_state(path)
    active = _registered_package(data, package)
    if active.get('stage') != 'editing':
        raise GateError('REDACTED_615')
    current = int(active.get('expected_count', 0))
    if expected_count >= current:
        raise GateError(f'REDACTED_616{current}REDACTED_617')
    evidence = active.setdefault('evidence', {})
    exports = evidence.setdefault('exports', {})
    projects = evidence.get('jianying_projects', {})
    if len(exports) > expected_count:
        package_root = Path(str(active.get('root', ''))).expanduser().resolve()
        candidates: list[Path] = []
        for export in exports.values():
            if not isinstance(export, dict):
                continue
            raw_paths = [export.get('path')]
            cover = export.get('cover')
            if isinstance(cover, dict):
                raw_paths.append(cover.get('path'))
            for raw_path in raw_paths:
                if not raw_path:
                    continue
                candidate = Path(str(raw_path)).expanduser().resolve()
                try:
                    candidate.relative_to(package_root)
                except ValueError as exc:
                    raise GateError(f'REDACTED_618{candidate}') from exc
                if candidate.is_file() and candidate not in candidates:
                    candidates.append(candidate)
        if not candidates:
            raise GateError('REDACTED_619')
        for candidate in candidates:
            candidate.unlink()
        exports.clear()
    if len(projects) > expected_count:
        exported_slots = {_registered_export_slot(filename, exports[filename]) for filename in exports}
        ordered_slots = sorted(projects, key=lambda slot: (0 if slot in exported_slots else 1, _slot_sort_key(slot)))
        kept_slots = set(ordered_slots[:expected_count])
        for slot in ordered_slots[expected_count:]:
            projects.pop(slot)
        if len(projects) != expected_count or set(projects) != kept_slots:
            raise GateError('REDACTED_620')
    active['expected_count'] = expected_count
    if len(exports) == expected_count:
        active['stage'] = 'exported'
    save_state(data, path)
    return data

@_serialized_state_write
def correct_package_identity(package: str, new_name: str, new_root: str | Path, user_quote: str, source: str, *, path: str | Path | None=None) -> dict[str, Any]:
    corrected_name = new_name.strip()
    if not corrected_name or not user_quote.strip() or (not source.strip()):
        raise GateError('REDACTED_621')
    data = load_state(path)
    target = _registered_package(data, package)
    old_name = str(target.get('name', '')).strip()
    old_root = Path(str(target.get('root', ''))).expanduser().resolve()
    corrected_root = Path(new_root).expanduser().resolve()
    if corrected_root.name != corrected_name:
        raise GateError(f'REDACTED_622{corrected_root.name} != {corrected_name}')
    if old_name != corrected_name and old_root == corrected_root and corrected_root.is_dir():
        registered = [item for item in [data.get('active'), *data.get('suspended_packages', [])] if isinstance(item, dict) and item is not target]
        if any((item.get('name') == corrected_name or Path(str(item.get('root', ''))).expanduser().resolve() == corrected_root for item in registered)):
            raise GateError('REDACTED_623')
        if any((isinstance(item, dict) and item.get('package') == old_name and (item.get('status') == 'claimed') for item in data.get('delivery_upload_claims', []))):
            raise GateError('REDACTED_624')
        for export in target.get('evidence', {}).get('exports', {}).values():
            for artifact in (export, export.get('cover')):
                if artifact is not None and (not Path(str(artifact.get('path', ''))).is_file() or _file_state(Path(artifact['path'])) != {'bytes': artifact.get('bytes'), 'modified_ns': artifact.get('modified_ns')}):
                    raise GateError('REDACTED_625')
        target.setdefault('evidence', {})['package_identity_correction'] = {'previous_name': old_name, 'previous_root': str(target['root']), 'name': corrected_name, 'root': str(corrected_root), 'user_quote': user_quote.strip(), 'source': source.strip(), 'at': utc_now()}
        target['name'] = corrected_name
        target['root'] = str(corrected_root)
        save_state(data, path)
        return data
    if target.get('stage') != 'editing':
        raise GateError('REDACTED_626')
    if old_name == corrected_name:
        if old_root == corrected_root:
            raise GateError('REDACTED_627')
        if not corrected_root.is_dir():
            raise GateError(f'REDACTED_628{corrected_root}')
        registered = [item for item in [data.get('active'), *data.get('suspended_packages', [])] if isinstance(item, dict) and item is not target]
        if any((Path(str(item.get('root', ''))).expanduser().resolve() == corrected_root for item in registered)):
            raise GateError(f'REDACTED_629{corrected_root}')
        open_uploads = [item for item in data.get('delivery_upload_claims', []) if isinstance(item, dict) and item.get('package') == old_name and (item.get('status') == 'claimed')]
        if open_uploads:
            raise GateError('REDACTED_630')
        old_prefix = str(old_root)
        old_prefix_stored = str(target.get('root', '')).rstrip('\\/')
        corrected_prefix = str(corrected_root)

        def rebase_package_paths(value: Any) -> Any:
            if isinstance(value, dict):
                return {key: rebase_package_paths(item) for key, item in value.items()}
            if isinstance(value, list):
                return [rebase_package_paths(item) for item in value]
            if isinstance(value, str):
                candidate_path = Path(value).expanduser()
                if candidate_path.is_absolute():
                    try:
                        relative = candidate_path.resolve().relative_to(old_root)
                    except (OSError, ValueError):
                        pass
                    else:
                        return str(corrected_root / relative)
                for candidate in (old_prefix_stored, old_prefix):
                    if candidate and value.casefold().startswith(candidate.casefold()):
                        return corrected_prefix + value[len(candidate):]
            return value
        target['evidence'] = rebase_package_paths(target.get('evidence', {}))
        target['root'] = corrected_prefix
        save_state(data, path)
        return data
    if not old_root.is_dir():
        raise GateError(f'REDACTED_631{old_root}')
    if corrected_root.exists():
        raise GateError(f'REDACTED_632{corrected_root}')
    registered = [item for item in [data.get('active'), *data.get('suspended_packages', [])] if isinstance(item, dict) and item is not target]
    if any((item.get('name') == corrected_name for item in registered)):
        raise GateError(f'REDACTED_122{corrected_name}REDACTED_633')
    if any((Path(str(item.get('root', ''))).expanduser().resolve() == corrected_root for item in registered)):
        raise GateError(f'REDACTED_629{corrected_root}')
    evidence = target.setdefault('evidence', {})
    if evidence.get('exports'):
        raise GateError('REDACTED_634')
    open_uploads = [item for item in data.get('delivery_upload_claims', []) if isinstance(item, dict) and item.get('package') == old_name and (item.get('status') == 'claimed')]
    if open_uploads:
        raise GateError('REDACTED_635')
    invalidated_slots = sorted((str(slot) for slot in evidence.get('jianying_projects', {}).keys()))
    evidence['jianying_projects'] = {}
    evidence['exports'] = {}
    for key in ('technical_qa', 'visual_qa', 'user_acceptance', 'cloud_verification'):
        evidence.pop(key, None)
    target['name'] = corrected_name
    target['root'] = str(corrected_root)
    corrected_root.parent.mkdir(parents=True, exist_ok=True)
    old_root.rename(corrected_root)
    try:
        save_state(data, path)
    except Exception:
        if corrected_root.exists() and (not old_root.exists()):
            corrected_root.rename(old_root)
        raise
    return data

def start_package(name: str, root: str | Path, expected_count: int, *, path: str | Path | None=None) -> dict[str, Any]:
    if expected_count < 1:
        raise GateError('REDACTED_636')
    package_root = Path(root).expanduser().resolve()
    if 'REDACTED_98' in package_root.parts:
        raise GateError('REDACTED_637')
    if not package_root.is_dir():
        raise GateError(f'REDACTED_638{package_root}')
    expected_root = (IN_PROGRESS_VIDEO_LIBRARY / name).resolve()
    if package_root != expected_root:
        raise GateError(f'REDACTED_639{expected_root}REDACTED_640{package_root}')
    target = state_path(path)
    if target.exists():
        initial = load_state(target)
        if any((row.get('package') == name and row.get('archive_kind') == 'completed_in_place' for row in initial.get('package_archive_index', []))):
            raise GateError('REDACTED_641')
        registered = [item for item in [initial.get('active'), *initial.get('suspended_packages', [])] if isinstance(item, dict)]
        if any((item.get('name') == name for item in registered)):
            raise GateError(f'REDACTED_122{name}REDACTED_642')
        if any((Path(str(item.get('root', ''))).expanduser().resolve() == package_root for item in registered)):
            raise GateError(f'REDACTED_643{package_root}')
    package_identity = verify_package_identity(package_root)
    try:
        from scripts.reference_color import NEW_PACKAGE_POLICY
    except ImportError:
        from reference_color import NEW_PACKAGE_POLICY
    package_record = {'name': name, 'root': str(package_root), 'expected_count': expected_count, 'required_slots': _ordinary_slots_for_count(expected_count), 'extra_slots': [], 'stage': 'editing', 'opened_at': utc_now(), 'color_policy': copy.deepcopy(NEW_PACKAGE_POLICY), 'visual_selection_policy': SEMANTIC_UNIQUE_SOURCE, 'evidence': {'exports': {}, 'package_identity': package_identity}}
    with _state_write_lock(path):
        data = load_state(target) if target.exists() else {'schema_version': 1, 'active': None}
        registered = [item for item in [data.get('active'), *data.get('suspended_packages', [])] if isinstance(item, dict)]
        if any((item.get('name') == name for item in registered)):
            raise GateError(f'REDACTED_122{name}REDACTED_642')
        if any((Path(str(item.get('root', ''))).expanduser().resolve() == package_root for item in registered)):
            raise GateError(f'REDACTED_643{package_root}')
        active = data.get('active')
        if isinstance(active, dict) and active.get('stage') != 'archived':
            data.setdefault('suspended_packages', []).append(package_record)
        else:
            data['active'] = package_record
        save_state(data, target)
        return data

def register_show_project(run: str | Path, clip_id: str, *, exported: bool=False, path: str | Path | None=None) -> dict[str, Any]:
    from scripts.aheng_show_highlights import show_export_contract, read
    from scripts.technical_qa_cache import render_from_current_receipt
    contract = show_export_contract(run, clip_id)
    root = Path(contract['package_root'])
    if root != (IN_PROGRESS_VIDEO_LIBRARY / contract['package']).resolve():
        raise GateError('REDACTED_644')
    draft = Path(contract['draft'])
    project = {'production_type': 'show_highlights', 'name': draft.name, 'path': str(draft), 'run': contract['run'], 'clip': clip_id, 'plan': {'path': contract['plan'], **_file_state(Path(contract['plan']))}, 'artifacts': {name: _draft_artifact_state(draft / name) for name in ('draft_info.json', 'draft_meta_info.json')}}
    export = None
    if exported:
        receipt = contract['previous_export']
        transaction = Path(contract['registered_transaction'])
        manifest = read(transaction / 'manifest.json')
        video = Path(contract['expected_export'])
        parameters = read(manifest['export_parameters_path'])
        if manifest.get('status') != 'committed' or parameters.get('submission', {}).get('submitted') is not True or Path(parameters.get('expected_export', '')).resolve() != video.resolve() or (parameters.get('project') != draft.name) or (receipt.get('status') != 'technical_qa_passed') or (render_from_current_receipt(video, Path(contract['plan']), receipt.get('technical_qa')) is None):
            raise GateError('REDACTED_645')
        project['transaction'] = {'path': str(transaction)}
        export = {'path': str(video), **_file_state(video), 'production_type': 'show_highlights', 'jianying_project': {'slot': contract['slot'], 'path': str(draft), 'name': draft.name, 'artifacts': project['artifacts']}, 'technical_qa': receipt['technical_qa'], 'content_review': 'not_performed', 'REDACTED_646': contract['REDACTED_647']}
    with _state_write_lock(path):
        data = load_state(path)
        records = [data.get('active'), *data.get('suspended_packages', [])]
        matches = [r for r in records if isinstance(r, dict) and (r.get('name') == contract['package'] or Path(r.get('root', '')).resolve() == root)]
        if matches:
            if len(matches) != 1 or matches[0].get('production_type') != 'show_highlights' or matches[0].get('name') != contract['package'] or (Path(matches[0]['root']).resolve() != root):
                raise GateError('REDACTED_648')
            package = matches[0]
        else:
            package = {'name': contract['package'], 'root': str(root), 'production_type': 'show_highlights', 'expected_count': 0, 'required_slots': [], 'extra_slots': [], 'stage': 'editing', 'opened_at': utc_now(), 'evidence': {'exports': {}}}
            data.setdefault('suspended_packages', []).append(package)
        projects = package['evidence'].setdefault('jianying_projects', {})
        old = projects.get(contract['slot'])
        if old and any((old.get(k) != project.get(k) for k in ('path', 'run', 'clip', 'plan'))):
            raise GateError('REDACTED_649')
        projects[contract['slot']] = project
        if contract['slot'] not in package['required_slots']:
            package['required_slots'].append(contract['slot'])
        package['expected_count'] = len(package['required_slots'])
        if export:
            package['evidence']['exports'][Path(contract['expected_export']).name] = export
        package['stage'] = 'exported' if len(package['evidence']['exports']) == package['expected_count'] else 'editing'
        save_state(data, path)
    return project

@_serialized_state_write
def set_output_target(package: str, target_count: int, *, path: str | Path | None=None) -> dict[str, Any]:
    if target_count < 1:
        raise GateError('REDACTED_650')
    data = load_state(path)
    target = _registered_package(data, package)
    built_slots = {str(slot).upper() for slot in target.get('evidence', {}).get('jianying_projects', {})}
    allowed_slots = set(_ordinary_slots_for_count(target_count))
    extra_slots = {str(slot).upper() for slot in target.get('extra_slots', [])}
    if built_slots - allowed_slots - extra_slots:
        raise GateError('REDACTED_651')
    target['expected_count'] = target_count
    target['required_slots'] = _ordinary_slots_for_count(target_count)
    save_state(data, path)
    return data

def _expected_output_slots(active: dict[str, Any]) -> set[str]:
    rework_slots = active.get('evidence', {}).get('archived_rework_slots')
    if isinstance(rework_slots, list) and rework_slots:
        slots = {str(slot).strip().upper() for slot in rework_slots}
    else:
        expected_count = int(active['expected_count'])
        required = active.get('required_slots')
        required_slots = {str(slot).strip().upper() for slot in required} if isinstance(required, list) and required else set(_ordinary_slots_for_count(expected_count))
        extra_slots = {str(slot).strip().upper() for slot in active.get('extra_slots', [])}
        slots = required_slots | extra_slots
    if not slots or any((not _is_controlled_slot(slot) for slot in slots)):
        raise GateError('REDACTED_652')
    return slots

def _registered_export_slot(name: str, export: Any) -> str:
    project = export.get('jianying_project') if isinstance(export, dict) else None
    slot = str(project.get('slot', '')).strip().upper() if isinstance(project, dict) else ''
    if not slot:
        raise GateError(f'REDACTED_653{name}')
    return slot

def _registered_export_slots(exports: dict[str, Any]) -> set[str]:
    slots: set[str] = set()
    for name, export in exports.items():
        slot = _registered_export_slot(name, export)
        if slot in slots:
            raise GateError(f'REDACTED_654{slot}')
        slots.add(slot)
    return slots

def _render_owner_delivery_slots(record: dict[str, Any]) -> set[str]:
    operation = record.get('current_operation')
    if isinstance(operation, dict) and operation.get('delivery_target') == 'export':
        raw_slots = operation.get('scope_slots')
        slots = {str(slot).strip().upper() for slot in raw_slots} if isinstance(raw_slots, list) else set()
        if not operation.get('operation_id') or not slots or (not slots <= _expected_output_slots(record)):
            raise GateError('REDACTED_655')
        return slots
    return _expected_output_slots(record)

def _render_lane_processes() -> list[dict[str, Any]]:
    try:
        import psutil
    except ImportError as exc:
        raise GateError('REDACTED_656') from exc
    matches: list[dict[str, Any]] = []
    uncertain_python: list[int] = []
    try:
        processes = psutil.process_iter(['pid', 'name', 'cmdline'])
    except (OSError, psutil.Error) as exc:
        raise GateError('REDACTED_657') from exc
    for process in processes:
        if process.pid == os.getpid():
            continue
        name = str(process.info.get('name') or '')
        if 'python' not in name.casefold():
            continue
        try:
            command_line = ' '.join(process.info.get('cmdline') or [])
        except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess):
            uncertain_python.append(process.pid)
            continue
        normalized = command_line.replace('/', '\\').casefold()
        if 'jianying_ui_operator.py' in normalized:
            matches.append({'pid': process.pid, 'kind': 'jianying_ui_operator', 'command': command_line})
        elif 'jianying_project.py' in normalized and 'REDACTED_658' in normalized:
            matches.append({'pid': process.pid, 'kind': 'jianying_external_edit', 'command': command_line})
        elif ('aheng_show_highlights' in normalized or 'REDACTED_659' in normalized) and 'REDACTED_660' in f' {normalized} ':
            matches.append({'pid': process.pid, 'kind': 'show_export', 'command': command_line})
        elif 'jianying_native_finish.py' in normalized or ('aheng_render_batch.py' in normalized and 'REDACTED_661' in f' {normalized} '):
            matches.append({'pid': process.pid, 'kind': 'jianying_delivery_batch', 'command': command_line})
    if uncertain_python:
        raise GateError('REDACTED_662' + ', '.join((str(pid) for pid in uncertain_python)))
    return matches

def _registered_draft_lock_proof(package_record: dict[str, Any]) -> list[dict[str, Any]]:
    projects = package_record.get('evidence', {}).get('jianying_projects', {})
    if not isinstance(projects, dict):
        raise GateError('REDACTED_663')
    proof: list[dict[str, Any]] = []
    for slot, project in sorted(projects.items()):
        draft_path = str(project.get('path') or '') if isinstance(project, dict) else ''
        if not draft_path:
            raise GateError(f'REDACTED_545{slot}REDACTED_664')
        is_open = _jianying_draft_is_open(draft_path)
        if is_open is None:
            raise GateError(f'REDACTED_665{slot}REDACTED_666')
        if is_open:
            raise GateError(f'REDACTED_545{slot}REDACTED_667{draft_path}')
        proof.append({'slot': str(slot), 'draft': draft_path, 'open': False})
    return proof

def _all_registered_drafts_closed(data: dict[str, Any]) -> int:
    records = [data.get('active'), *data.get('suspended_packages', [])]
    checked = 0
    for record in records:
        if not isinstance(record, dict) or record.get('stage') == 'archived':
            continue
        checked += len(_registered_draft_lock_proof(record))
    return checked

def _idle_render_lane_proof(data: dict[str, Any]) -> int:
    running = _render_lane_processes()
    if running:
        summary = ', '.join((f"{item['kind']}REDACTED_668{item['pid']}" for item in running))
        raise GateError(f'REDACTED_669{summary}')
    return _all_registered_drafts_closed(data)

@_serialized_state_write
def promote_render_owner(package: str, *, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    current = data.get('active')
    if isinstance(current, dict) and current.get('name') == package:
        return data
    parallel = data.get('suspended_packages', [])
    if current is None:
        _idle_render_lane_proof(data)
        matches = [item for item in parallel if isinstance(item, dict) and item.get('name') == package]
        if len(matches) != 1:
            raise GateError(f'REDACTED_670{package}')
        promoted = matches[0]
        if promoted.get('stage') == 'archived':
            raise GateError('REDACTED_671')
        data['active'] = promoted
        remaining = [item for item in parallel if item is not promoted]
        if remaining:
            data['suspended_packages'] = remaining
        else:
            data.pop('suspended_packages', None)
        save_state(data, path)
        return data
    if not isinstance(current, dict):
        raise GateError('REDACTED_672')
    try:
        _idle_render_lane_proof(data)
    except GateError as exc:
        try:
            delivery_slots = _render_owner_delivery_slots(current)
        except GateError:
            delivery_slots = set()
        pending = sorted((slot for slot in delivery_slots if current_registered_export(current, slot) is None))
        raise RenderLaneUnavailable(requested_package=package, owner=str(current.get('name') or ''), owner_pending_slots=pending, owner_scope_slots=sorted(delivery_slots), physical_reason=str(exc)) from exc
    parallel = data.get('suspended_packages', [])
    matches = [item for item in parallel if isinstance(item, dict) and item.get('name') == package]
    if len(matches) != 1:
        raise GateError(f'REDACTED_670{package}')
    promoted = matches[0]
    if promoted.get('stage') == 'archived':
        raise GateError('REDACTED_671')
    data['active'] = promoted
    remaining = [item for item in parallel if item is not promoted]
    if current.get('stage') != 'archived':
        remaining.append(current)
    if remaining:
        data['suspended_packages'] = remaining
    else:
        data.pop('suspended_packages', None)
    save_state(data, path)
    return data

@_serialized_state_write
def handoff_blocked_render_owner(package: str, next_package: str, blocker: str, source: str, *, path: str | Path | None=None) -> dict[str, Any]:
    if not blocker.strip() or not source.strip():
        raise GateError('REDACTED_673')
    if package == next_package:
        raise GateError('REDACTED_674')
    data = load_state(path)
    current = data.get('active')
    if not isinstance(current, dict) or current.get('name') != package:
        owner = current.get('name') if isinstance(current, dict) else 'REDACTED_105'
        raise GateError(f'REDACTED_675{owner}REDACTED_676')
    if current.get('stage') != 'editing':
        raise GateError('REDACTED_677')
    checked_drafts = _idle_render_lane_proof(data)
    parallel = data.get('suspended_packages', [])
    matches = [item for item in parallel if isinstance(item, dict) and item.get('name') == next_package]
    if len(matches) != 1:
        raise GateError(f'REDACTED_678{next_package}')
    promoted = matches[0]
    if promoted.get('stage') == 'archived':
        raise GateError('REDACTED_679')
    remaining = [item for item in parallel if item is not promoted]
    remaining.append(current)
    data['active'] = promoted
    data['suspended_packages'] = remaining
    data.setdefault('render_handoffs', []).append({'from': package, 'to': next_package, 'from_stage': 'editing', 'blocker': blocker.strip(), 'source': source.strip(), 'idle_proof': {'official_operator_processes': 0, 'registered_drafts_checked': checked_drafts}, 'at': utc_now()})
    save_state(data, path)
    return data

@_serialized_state_write
def preempt_render_owner(package: str, user_quote: str, source: str, *, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    current = data.get('active')
    if not isinstance(current, dict):
        raise GateError('REDACTED_680')
    if current.get('name') == package:
        raise GateError(f'REDACTED_122{package}REDACTED_681')
    if current.get('stage') != 'editing':
        raise GateError('REDACTED_682')
    if len(user_quote.strip()) < 2 or not source.strip():
        raise GateError('REDACTED_683')
    replayed = any((isinstance(item, dict) and item.get('to') == package and (item.get('user_quote') == user_quote.strip()) and (item.get('source') == source.strip()) for item in data.get('render_preemptions', [])))
    if replayed:
        raise GateError('REDACTED_684')
    parallel = data.get('suspended_packages', [])
    matches = [item for item in parallel if isinstance(item, dict) and item.get('name') == package]
    if len(matches) != 1:
        raise GateError(f'REDACTED_685{package}')
    promoted = matches[0]
    if promoted.get('stage') == 'archived':
        raise GateError('REDACTED_686')
    _idle_render_lane_proof(data)
    remaining = [item for item in parallel if item is not promoted]
    remaining.append(current)
    data['active'] = promoted
    data['suspended_packages'] = remaining
    data.setdefault('render_preemptions', []).append({'from': current.get('name'), 'to': promoted.get('name'), 'user_quote': user_quote.strip(), 'source': source.strip(), 'at': utc_now()})
    save_state(data, path)
    return data

@_serialized_state_write
def activate_archived_rework(package: str, active_root: str | Path, expected_count: int, user_quote: str, source: str, *, execute: bool=False, path: str | Path | None=None) -> dict[str, Any]:
    if expected_count < 1:
        raise GateError('REDACTED_613')
    if not user_quote.strip() or not source.strip():
        raise GateError('REDACTED_687')
    target = state_path(path)
    data = load_state(target)
    current = data.get('active')
    if isinstance(current, dict) and current.get('name') == package:
        raise GateError('REDACTED_688')
    preserve_render_owner = isinstance(current, dict) and current.get('stage') != 'archived'
    archive_record = next((item for item in data.get('package_archive_index', []) if isinstance(item, dict) and item.get('package') == package), None)
    if not isinstance(archive_record, dict):
        raise GateError(f'REDACTED_689{package}')
    if not archive_record.get('user_acceptance') or not archive_record.get('cloud_verification'):
        raise GateError('REDACTED_690')
    archived_root = Path(str(archive_record.get('root', ''))).expanduser().resolve()
    requested_root = Path(active_root).expanduser().resolve()
    if requested_root.name != package or 'REDACTED_98' in requested_root.parts:
        raise GateError('REDACTED_691')
    if not archived_root.is_dir():
        raise GateError(f'REDACTED_692{archived_root}')
    if requested_root.exists():
        raise GateError(f'REDACTED_693{requested_root}')
    if not requested_root.parent.is_dir():
        raise GateError(f'REDACTED_694{requested_root.parent}')
    for required in ('REDACTED_59', 'REDACTED_144'):
        if not (archived_root / required).is_dir():
            raise GateError(f'REDACTED_695{archived_root / required}')
    preview = {'package': package, 'archived_root': str(archived_root), 'active_root': str(requested_root), 'ready': True, 'executed': False, 'render_owner_preserved': preserve_render_owner}
    if not execute:
        return preview
    moved_package = False
    try:
        shutil.move(str(archived_root), str(requested_root))
        moved_package = True
        now = utc_now()
        data['package_archive_index'] = [item for item in data.get('package_archive_index', []) if not (isinstance(item, dict) and item.get('package') == package)]
        rework_record = {'name': package, 'root': str(requested_root), 'expected_count': expected_count, 'stage': 'editing', 'opened_at': now, 'evidence': {'exports': {}}}
        if preserve_render_owner:
            suspended = [item for item in data.get('suspended_packages', []) if not (isinstance(item, dict) and item.get('name') == package)]
            suspended.append(rework_record)
            data['suspended_packages'] = suspended
        else:
            data['active'] = rework_record
        save_state(data, target)
    except Exception:
        if moved_package and requested_root.exists() and (not archived_root.exists()):
            shutil.move(str(requested_root), str(archived_root))
        raise
    preview['executed'] = True
    return preview

def _directory_tree_state(root: Path) -> dict[str, dict[str, Any]]:
    return {item.relative_to(root).as_posix(): {'size': item.stat().st_size, 'modified_ns': item.stat().st_mtime_ns} for item in sorted((path for path in root.rglob('*') if path.is_file()))}

def _tree_sizes(state: dict[str, Any]) -> dict[str, int]:
    return {name: int(metadata.get('size', metadata.get('bytes', -1))) for name, metadata in state.items() if isinstance(metadata, dict)}

def _matches_registered_draft_tree(root: Path, current: dict[str, Any], recorded: dict[str, Any]) -> bool:
    current_sizes, recorded_sizes = (_tree_sizes(current), _tree_sizes(recorded))
    if any((current_sizes.get(name) != size for name, size in recorded_sizes.items())):
        return False
    for name in current_sizes.keys() - recorded_sizes.keys():
        passive_script_backup = name.endswith('REDACTED_696')
        if name not in {'attachment_editing.json', 'attachment_editing.json.backup', 'REDACTED_697'} and (not passive_script_backup):
            return False
        if passive_script_backup:
            backup = root / name
            active = root / name.removesuffix('REDACTED_698')
            try:
                if not active.is_file():
                    return False
                payload = backup.read_bytes()
                if payload != active.read_bytes():
                    script = 'REDACTED_699'
                    copies = [key for key in recorded if key.startswith('REDACTED_700') and key.endswith('/' + script)]
                    if payload or name != script + 'REDACTED_698' or backup.is_symlink() or (script not in recorded) or (len(copies) != 1) or any((current.get(k) != v for k, v in recorded.items())) or ((root / copies[0]).read_bytes() != active.read_bytes()) or (json.loads(active.read_text(encoding='utf-8-sig')) != {'script_video': {'attachment_valid': False, 'language': '', 'REDACTED_701': [], 'overdub_sentence_ids': [], 'parts': [], 'sync_subtitle': False, 'translate_segments': [], 'translate_type': '', 'version': '1.0.0'}}):
                        return False
            except (OSError, UnicodeError, json.JSONDecodeError):
                return False
            continue
        try:
            value = json.loads((root / name).read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError, json.JSONDecodeError):
            return False
        if name == 'REDACTED_697':
            if value != {'action_scene': {'removed_segments': [], 'segment_infos': []}}:
                return False
        else:
            if not isinstance(value, dict) or set(value) != {'editing_draft'} or (not isinstance(value['editing_draft'], dict)):
                return False
            attachments = [key for key in recorded_sizes if key.startswith('REDACTED_700') and key.endswith('REDACTED_702')]
            if not attachments or any((current[key] != recorded[key] for key in attachments)):
                return False
            if name == 'attachment_editing.json':
                stable = [key for key in recorded if key.startswith('REDACTED_700') or key in {'draft_info.json', 'draft_content.json'}]
                if len(attachments) != 1 or any((current.get(key) != recorded[key] for key in stable)):
                    return False
                try:
                    timeline = json.loads((root / attachments[0]).read_text(encoding='utf-8-sig'))
                except (OSError, UnicodeError, json.JSONDecodeError):
                    return False
                if not isinstance(timeline, dict) or set(timeline) != {'editing_draft'} or (not isinstance(timeline['editing_draft'], dict)):
                    return False

                def inactive_conversion(item: Any) -> bool:
                    if isinstance(item, dict):
                        return all((type(child) is int if key in {'status', 'output_type'} else inactive_conversion(child) for key, child in item.items()))
                    return not item
                for document in (value, timeline):
                    editing = document['editing_draft']
                    for section_name in ('video_to_image_edit', 'video_to_image_info'):
                        section = editing.get(section_name)
                        if not isinstance(section, dict) or not inactive_conversion(section):
                            return False
                        editing.pop(section_name)
                if value != timeline:
                    return False
    return True

def guard_ffmpeg_output(output: str | Path, purpose: str) -> Path:
    target = Path(output).expanduser().resolve()
    allowed = {'qa_proxy', 'audio_preprocess', 'visual_proxy', 'enhancement_intermediate'}
    if 'REDACTED_59' in target.parts:
        raise GateError(f'REDACTED_703{target}REDACTED_704')
    if purpose not in allowed:
        raise GateError(f'REDACTED_705{purpose!r}REDACTED_706')
    return target

def _draft_tracks(info: dict[str, Any]) -> list[dict[str, Any]]:
    tracks = info.get('tracks', [])
    if not isinstance(tracks, list):
        raise GateError('REDACTED_707')
    return [item for item in tracks if isinstance(item, dict)]

def _segment_interval(segment: dict[str, Any]) -> tuple[int, int]:
    timerange = segment.get('target_timerange', {})
    start = int(timerange.get('start', 0) or 0)
    duration = int(timerange.get('duration', 0) or 0)
    return (start, start + duration)

def _merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(intervals):
        if not merged or start > merged[-1][1]:
            merged.append((start, end))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    return merged

def _covered(intervals: list[tuple[int, int]], target: tuple[int, int]) -> bool:
    return any((start <= target[0] and end >= target[1] for start, end in intervals))

def _uncovered_interval_count(target: tuple[int, int], covers: list[tuple[int, int]]) -> int:
    start, end = target
    cursor = start
    count = 0
    for left, right in covers:
        left = max(start, left)
        right = min(end, right)
        if right <= cursor:
            continue
        if left > cursor:
            count += 1
        cursor = max(cursor, right)
        if cursor >= end:
            break
    if cursor < end:
        count += 1
    return count

def _jianying_structure_issues(tracks: list[dict[str, Any]], materials: dict[str, Any], *, no_narration: bool=False, one_take_original_only: bool=False, conversion_mode: str='long_conversion', native_voice_processing_required: bool=False, preserve_prepared_take_continuity: bool=False, visual_layout: str=DUAL_TRACK, expression_method: str='', expression_timing_policy: str='', locked_units: int | None=None, sentence_accents: tuple=(), spoken_caption_layers: tuple=(), title_sounds: tuple=(), packaging_profile: str='dense', outro_omission: dict[str, Any] | None=None) -> tuple[list[str], dict[str, int]]:
    visual_layout = resolve_visual_layout(visual_layout, default=DUAL_TRACK)
    try:
        from scripts.jianying.plan_builder import ordinary_caption_text_issues, DEFAULT_TRACKS, EXPRESSION_TITLE_TRACK_PREFIX, NATIVE_TEMPLATE_TRACK_PREFIX, PICTURE_WINDOW_TRACK_PREFIX, packaging_sticker_track_type, FINAL_VOICE_CLEAN_SUFFIX, prepared_original_voice_is_current, ORIGINAL_VOICE_RAW_SUFFIX, MINIMUM_CONTENT, VIP_MIN_READABLE_US, minimum_content_for_profile
    except ModuleNotFoundError:
        from jianying.plan_builder import ordinary_caption_text_issues, DEFAULT_TRACKS, EXPRESSION_TITLE_TRACK_PREFIX, NATIVE_TEMPLATE_TRACK_PREFIX, PICTURE_WINDOW_TRACK_PREFIX, packaging_sticker_track_type, FINAL_VOICE_CLEAN_SUFFIX, prepared_original_voice_is_current, ORIGINAL_VOICE_RAW_SUFFIX, MINIMUM_CONTENT, VIP_MIN_READABLE_US, minimum_content_for_profile
    minimum_content = minimum_content_for_profile(one_take_original_only, conversion_mode, expression_method, expression_timing_policy, locked_units=locked_units)
    if preserve_prepared_take_continuity:
        minimum_content = dict(minimum_content)
        minimum_content['broll'] = 0
    if packaging_profile == 'simple':
        minimum_content = dict(minimum_content)
        minimum_content['sfx'] = 0
    issues: list[str] = []
    expected_types = {DEFAULT_TRACKS['aroll']: 'video', DEFAULT_TRACKS['broll']: 'video', DEFAULT_TRACKS['voice']: 'audio', DEFAULT_TRACKS['sfx']: 'audio', DEFAULT_TRACKS['captions']: 'text', DEFAULT_TRACKS['templates']: 'text', DEFAULT_TRACKS['bgm']: 'audio', DEFAULT_TRACKS['effects']: 'effect', DEFAULT_TRACKS['stickers']: 'sticker'}
    if title_sounds and expression_method == 'reiyo_expression_v1':
        title_track = DEFAULT_TRACKS['sfx'] + 'REDACTED_1136'
        expected_types[title_track] = 'audio'
        clips = sorted((s for t in tracks if t.get('name') == title_track for s in t.get('segments', [])), key=lambda s: s['target_timerange']['start'])
        paths = {m['id']: m.get('path') for m in materials.get('audios', []) if m.get('id')}
        if len(clips) != len(title_sounds):
            issues.append('REDACTED_1137')
        for clip, expected in zip(clips, sorted(title_sounds, key=lambda s: s['start'])):
            actual = clip.get('target_timerange') or {}
            source = clip.get('source_timerange') or {}
            media = paths.get(clip.get('material_id'))
            if not media or Path(media).resolve() != Path(expected['path']).resolve() or actual.get('start') != expected['start'] or (actual.get('duration') != expected['duration']) or (source.get('start') != expected['source_us']) or (source.get('duration') != expected['length_us']):
                issues.append('REDACTED_1138')
    if sentence_accents and expression_method == 'reiyo_expression_v1':
        for key, kind in [('sfx', 'audio'), ('effects', 'effect')]:
            track_name = DEFAULT_TRACKS[key] + 'REDACTED_708'
            expected_types[track_name] = kind
            actual = sorted((seg['target_timerange']['start'] for track in tracks if track.get('name') == track_name for seg in track.get('segments', [])))
            target = [r[key] for r in sentence_accents]
            if len(actual) != len(target) or any((abs(x - y) > 35000 for x, y in zip(actual, target))):
                issues.append('REDACTED_709' + track_name)
    layer_clips = []
    if spoken_caption_layers and expression_method == 'reiyo_expression_v1':
        prefix = DEFAULT_TRACKS['captions'] + 'REDACTED_875'
        lengths = {}
        for row in spoken_caption_layers:
            name = row['track']
            suffix = name[len(prefix):]
            if not (name.startswith(prefix) and suffix.isdigit() and (int(suffix) > 0) and (suffix == f'{int(suffix):02d}')):
                issues.append('REDACTED_1142')
                continue
            expected_types[name] = 'text'
            lengths.setdefault(name, []).append((row['start'], row['duration'], row['segment_id']))
        for name, expected in lengths.items():
            clips = [s for t in tracks if t.get('name') == name for s in t.get('segments', [])]
            actual = [(c['target_timerange']['start'], c['target_timerange']['duration'], c.get('id', '')) for c in clips]
            if sorted(actual) != sorted(expected):
                issues.append('REDACTED_1143' + name)
            layer_clips.extend(clips)
    privacy_track_prefix = f"{DEFAULT_TRACKS['privacy']}_"

    def is_expression_sfx_track(name):
        prefix = DEFAULT_TRACKS['sfx'] + '_'
        return expression_method in ('reiyo_expression_v1', 'reference_cut_sheet_v1') and name.startswith(prefix) and name[len(prefix):].isdigit()

    def is_native_styled_text_track(name):
        return name.startswith(NATIVE_TEMPLATE_TRACK_PREFIX) and name[len(NATIVE_TEMPLATE_TRACK_PREFIX):].isdigit()

    def is_picture_window_track(name):
        return name in {f'{PICTURE_WINDOW_TRACK_PREFIX}{index:02d}' for index in range(1, 5)}
    video_material_ids = {str(item.get('id', '')) for item in materials.get('videos', []) if isinstance(item, dict) and item.get('id')}
    text_material_ids = {str(item.get('id', '')) for item in materials.get('texts', []) if isinstance(item, dict) and item.get('id')}
    active_by_name: dict[str, list[dict[str, Any]]] = {}
    for track in tracks:
        active_segments = [item for item in track.get('segments', []) if isinstance(item, dict)]
        if not active_segments:
            continue
        name = str(track.get('name', ''))
        active_by_name.setdefault(name, []).append(track)
        expected_type = 'video' if name.startswith(privacy_track_prefix) or is_picture_window_track(name) else packaging_sticker_track_type(name) if packaging_sticker_track_type(name) else 'audio' if is_expression_sfx_track(name) else 'text' if is_native_styled_text_track(name) else 'text' if expression_method == 'reiyo_expression_v1' and (name.startswith(EXPRESSION_TITLE_TRACK_PREFIX) or name.startswith(NATIVE_TEMPLATE_TRACK_PREFIX)) else expected_types.get(name)
        if expected_type is None:
            issues.append(f"REDACTED_710{name or 'REDACTED_711'}")
        elif str(track.get('type', '')) != expected_type:
            issues.append(f'REDACTED_712{name}')
        ordered = sorted((_segment_interval(segment) for segment in active_segments))
        if any((left[0] < right[1] and right[0] < left[1] for left, right in zip(ordered, ordered[1:]))):
            issues.append(f'REDACTED_713{name}')
        for segment in active_segments:
            if is_picture_window_track(name):
                if str(segment.get('material_id', '')) not in video_material_ids:
                    issues.append(f'REDACTED_714{name}')
                if segment.get('volume') != 0:
                    issues.append(f'REDACTED_715{name}')
            start, end = _segment_interval(segment)
            if start < 0 or end <= start:
                issues.append(f'REDACTED_716{name}')
            if not str(segment.get('material_id', '')).strip():
                issues.append(f'REDACTED_717{name}')
            elif is_native_styled_text_track(name) and str(segment['material_id']) not in text_material_ids:
                issues.append(f'REDACTED_718{name}')
    for name, matching in active_by_name.items():
        if len(matching) > 1:
            issues.append(f'REDACTED_719{name}')

    def segments(key: str) -> list[dict[str, Any]]:
        return [segment for name, matching in active_by_name.items() if name == DEFAULT_TRACKS[key] or (key == 'sfx' and is_expression_sfx_track(name)) or (key == 'stickers' and packaging_sticker_track_type(name) is not None) for track in matching for segment in track.get('segments', []) if isinstance(segment, dict)]
    arroll = segments('aroll')
    broll_track = segments('broll')
    voice = segments('voice')
    sfx = segments('sfx')
    captions = segments('captions')
    visible_captions = captions + layer_clips
    template_segments = segments('templates')
    bgm = segments('bgm')
    effects = segments('effects')
    stickers = segments('stickers')
    privacy_overlays = [segment for name, matching_tracks in active_by_name.items() if name.startswith(privacy_track_prefix) for track in matching_tracks for segment in track.get('segments', []) if isinstance(segment, dict)]
    video_materials = [item for item in materials.get('videos', []) if isinstance(item, dict)]
    outro_ids = {item.get('id') for item in video_materials if item.get('id') and (str(item.get('name', '')).startswith('REDACTED_720') or 'REDACTED_721' in str(item.get('name', '')) or 'REDACTED_721' in str(item.get('path', '')))}
    arroll = [segment for segment in arroll if segment.get('material_id') not in outro_ids]
    broll = [segment for segment in broll_track if segment.get('material_id') not in outro_ids]
    outros = [segment for track in tracks if track.get('type') == 'video' for segment in track.get('segments', []) if isinstance(segment, dict) and segment.get('material_id') in outro_ids]
    template_ids = {item.get('id') for item in materials.get('text_templates', []) if isinstance(item, dict) and item.get('id')}
    real_templates = [segment for segment in template_segments if segment.get('material_id') in template_ids]
    required_color_properties = {'REDACTED_722', 'REDACTED_723', 'REDACTED_724'}

    def has_native_color_adjustments(segment: dict[str, Any]) -> bool:
        properties = {str(item.get('property_type')) for item in segment.get('common_keyframes', []) if isinstance(item, dict) and item.get('property_type')}
        return required_color_properties.issubset(properties)
    graded_visuals = [segment for segment in [*arroll, *broll] if has_native_color_adjustments(segment)]
    color_grade = len(graded_visuals)
    effect_materials = {str(item.get('id', '')): item for item in materials.get('video_effects', []) if isinstance(item, dict)}
    mosaic_ids = {material_id for material_id, item in effect_materials.items() if str(item.get('effect_id', '')) == 'REDACTED_725' and int(item.get('apply_target_type', 0)) == 0}
    for segment in privacy_overlays:
        references = {str(item) for item in segment.get('extra_material_refs', []) if item}
        if not references.intersection(mosaic_ids):
            issues.append('REDACTED_726')
        material = next((item for item in video_materials if str(item.get('id', '')) == str(segment.get('material_id', ''))), None)
        crop = material.get('crop') if isinstance(material, dict) else None
        if not isinstance(crop, dict) or crop == {'upper_left_x': 0.0, 'upper_left_y': 0.0, 'upper_right_x': 1.0, 'upper_right_y': 0.0, 'lower_left_x': 0.0, 'lower_left_y': 1.0, 'lower_right_x': 1.0, 'lower_right_y': 1.0}:
            issues.append('REDACTED_727')
        clip = segment.get('clip') if isinstance(segment.get('clip'), dict) else {}
        scale = clip.get('scale') if isinstance(clip.get('scale'), dict) else {}
        if float(scale.get('x', 1.0)) >= 1.0 and float(scale.get('y', 1.0)) >= 1.0:
            issues.append('REDACTED_728')
        material_path = str(material.get('path', '')) if isinstance(material, dict) else ''
        normalized_path = material_path.replace('-', '_').casefold()
        if 'privacy_proxy' in normalized_path:
            issues.append('REDACTED_729')
    counts = {'aroll': len(arroll), 'broll': len(broll), 'voice': len(voice), 'captions': len(captions), 'templates': len(real_templates), 'bgm': len(bgm), 'sfx': len(sfx), 'effects': len(effects), 'native_privacy_effects': len(privacy_overlays), 'stickers': len(stickers), 'color_grade': color_grade, 'outro': len(outros)}
    readable_template_capacity = sum((max(0, end - start) // VIP_MIN_READABLE_US for start, end in (_segment_interval(segment) for segment in voice)))
    minimum_content = dict(minimum_content)
    minimum_content['templates'] = min(minimum_content['templates'], readable_template_capacity)
    if visual_layout == SINGLE_TRACK:
        body_ranges = sorted((_segment_interval(segment) for segment in arroll))
        body_end = max((end for _, end in body_ranges), default=0)
        if body_end and _merge_intervals(body_ranges) != [(0, body_end)]:
            issues.append('REDACTED_730')
        if broll:
            issues.append('REDACTED_731')
        counts['aroll'] = len(arroll)
        counts['broll'] = 0
        counts['visible_shots'] = len(arroll)
        minimum_content = dict(minimum_content)
        minimum_content['broll'] = 0
    elif not one_take_original_only:
        aroll_ranges = [_segment_interval(segment) for segment in arroll]
        broll_ranges = [_segment_interval(segment) for segment in broll]
        merged_aroll = _merge_intervals(aroll_ranges)
        merged_broll = _merge_intervals(broll_ranges)
        body_end = max((end for _, end in [*aroll_ranges, *broll_ranges]), default=0)
        if body_end and merged_aroll != [(0, body_end)]:
            issues.append('REDACTED_732')
        if any((not _covered(merged_aroll, interval) for interval in broll_ranges)):
            issues.append('REDACTED_733')
        counts['aroll'] = sum((_uncovered_interval_count(interval, merged_broll) for interval in aroll_ranges))
        counts['visible_shots'] = counts['aroll'] + counts['broll']
    for key, minimum in minimum_content.items():
        if key == 'outro' and outro_omission is not None:
            try:
                outro_omitted({'package': {'root': outro_omission.get('package_root'), 'slot': outro_omission.get('slot')}, 'packaging': {'outro': None, 'outro_omission': outro_omission}})
            except (ValueError, AttributeError, TypeError):
                issues.append('REDACTED_734')
            else:
                if counts[key] != 0:
                    issues.append('REDACTED_735')
                continue
        if key in {'voice', 'captions'} and no_narration and (counts['voice'] == 0):
            continue
        if counts[key] < minimum:
            issues.append(f'{key}REDACTED_736{counts[key]}/{minimum}')
    if len(real_templates) != len(template_segments):
        issues.append('REDACTED_737')
    for segment in [*arroll, *broll]:
        if not 0.0 <= float(segment.get('volume', 0.0) or 0.0) <= 2.0:
            issues.append('REDACTED_738')
            break
        if not has_native_color_adjustments(segment):
            issues.append('REDACTED_739')
            break
    audio_materials = {str(item.get('id')): item for item in materials.get('audios', []) if isinstance(item, dict) and item.get('id')}
    for segment in voice:
        material = audio_materials.get(str(segment.get('material_id')), {})
        voice_path = Path(str(material.get('path', ''))).expanduser()
        base_voice = voice_path
        if voice_path.parent.name == 'REDACTED_740':
            try:
                from scripts.jianying.voice_treatment import treated_voice_source
            except ImportError:
                from jianying.voice_treatment import treated_voice_source
            base_voice = treated_voice_source(voice_path)
        accepted_voice = base_voice is not None and (base_voice.name.endswith(FINAL_VOICE_CLEAN_SUFFIX) or (native_voice_processing_required and base_voice.name.endswith(ORIGINAL_VOICE_RAW_SUFFIX)))
        if base_voice is not None and (base_voice.parent.parent.name == 'REDACTED_741' or (base_voice.parent / 'voice.json').is_file()):
            accepted_voice = prepared_original_voice_is_current(base_voice)
        if not accepted_voice or not voice_path.is_file():
            issues.append('REDACTED_742')
            break
    for aroll_segment in arroll if visual_layout == DUAL_TRACK else []:
        for broll_segment in broll:
            aroll_range = _segment_interval(aroll_segment)
            broll_range = _segment_interval(broll_segment)
            if not (aroll_range[0] < broll_range[1] and broll_range[0] < aroll_range[1]):
                continue
            if int(broll_segment.get('render_index', 0) or 0) <= int(aroll_segment.get('render_index', 0) or 0):
                issues.append('REDACTED_743')
                break
    if not (no_narration and (not voice)):
        voice_ranges = [_segment_interval(segment) for segment in voice]
        caption_ranges = [_segment_interval(segment) for segment in visible_captions]
        merged_voice = _merge_intervals(voice_ranges)
        merged_captions = _merge_intervals(caption_ranges)
        if any((not _covered(merged_captions, interval) for interval in voice_ranges)):
            issues.append('REDACTED_744')
        if any((not _covered(merged_voice, interval) for interval in caption_ranges)):
            issues.append('REDACTED_745')
    text_materials = {item.get('id'): item for item in materials.get('texts', []) if isinstance(item, dict) and item.get('id')}
    for caption in visible_captions:
        if caption.get('material_id') not in text_materials:
            issues.append('Missing caption material')
            continue
        material = text_materials.get(caption.get('material_id'), {})
        try:
            visible_text = str(json.loads(material.get('content') or 'REDACTED_746').get('text', ''))
        except json.JSONDecodeError:
            issues.append('REDACTED_747')
            continue
        issues.extend(ordinary_caption_text_issues(visible_text))
    return (list(dict.fromkeys(issues)), counts)

def inspect_jianying_project(draft_dir: str | Path, *, build_result: dict[str, Any] | None=None) -> dict[str, Any]:
    root = Path(draft_dir).expanduser().resolve()
    info_path = root / 'draft_info.json'
    content_path = root / 'draft_content.json'
    if not root.is_dir() or not info_path.is_file():
        raise GateError(f'REDACTED_748{root}')
    try:
        info = json.loads(info_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise GateError(f'REDACTED_749{info_path}: {exc}') from exc
    draft_id = str(info.get('id') or '').strip()
    index_draft_id = ''
    meta_path = root / 'draft_meta_info.json'
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError, json.JSONDecodeError):
            meta = None
        if isinstance(meta, dict):
            index_draft_id = str(meta.get('draft_id') or '').strip()
    tracks = _draft_tracks(info)
    materials = info.get('materials', {})
    if not isinstance(materials, dict):
        materials = {}
    config = info.get('config', {})
    no_narration = bool(isinstance(config, dict) and config.get('aheng_no_narration') is True)
    one_take_original_only = bool(isinstance(config, dict) and config.get('aheng_one_take_original_only') is True)
    conversion_mode = str(config.get('aheng_conversion_mode', 'one_take_quick' if one_take_original_only else 'long_conversion'))
    native_voice_processing_required = bool(isinstance(config, dict) and config.get('aheng_native_voice_processing_required') is True)
    preserve_prepared_take_continuity = bool(isinstance(config, dict) and config.get('aheng_preserve_prepared_take_continuity') is True)
    visual_layout = resolve_visual_layout(config.get('aheng_visual_layout') if isinstance(config, dict) else None, default=DUAL_TRACK)
    structural_issues, counts = _jianying_structure_issues(tracks, materials, no_narration=no_narration, one_take_original_only=one_take_original_only, conversion_mode=conversion_mode, native_voice_processing_required=native_voice_processing_required, preserve_prepared_take_continuity=preserve_prepared_take_continuity, visual_layout=visual_layout, outro_omission=config.get('aheng_outro_omission'), expression_method=str(config.get('aheng_expression_method', '')), expression_timing_policy=str(config.get('aheng_expression_timing_policy', '')), locked_units=config.get('aheng_locked_caption_units'), sentence_accents=tuple(config.get('aheng_sentence_accents', [])), spoken_caption_layers=tuple(config.get('aheng_spoken_caption_layers', [])), title_sounds=tuple(config.get('aheng_title_sounds', [])), packaging_profile=str(config.get('aheng_packaging_profile', 'dense')))
    expression_readback = None
    if build_result is not None and config.get('aheng_expression_method') == 'reiyo_expression_v1':
        try:
            from scripts.jianying.plan_builder import verify_reiyo_native_state
            from scripts.jianying.project_control import ProjectControlError
        except ImportError:
            from jianying.plan_builder import verify_reiyo_native_state
            from jianying.project_control import ProjectControlError
        expected = build_result.get('expression_native_build', {}).get('expected_native_state')
        if not expected or Path(str(build_result.get('draft_path', ''))).resolve() != root:
            structural_issues.append('REDACTED_750')
        else:
            try:
                expression_readback = verify_reiyo_native_state(info, expected)
            except ProjectControlError as exc:
                structural_issues.append(str(exc))
    if not draft_id:
        structural_issues.append('REDACTED_751')
    if index_draft_id and index_draft_id != draft_id:
        structural_issues.append('REDACTED_752')
    artifacts = tuple((item for item in (info_path, content_path) if item.is_file()))
    return {'path': str(root), 'name': root.name, 'draft_id': draft_id, 'index_draft_id': index_draft_id or None, 'counts': counts, 'visual_layout': visual_layout, 'outro_omission': config.get('aheng_outro_omission'), 'expression_method': str(config.get('aheng_expression_method', '')), 'expression_readback': expression_readback, 'structural_issues': structural_issues, 'latest_modified': max((item.stat().st_mtime for item in artifacts)), 'artifacts': {item.name: _draft_artifact_state(item) for item in artifacts}}

def register_jianying_project(package: str, slot: str, draft_dir: str | Path, *, transaction_dir: str | Path, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    active = _registered_package(data, package)
    if active['stage'] != 'editing':
        raise GateError('REDACTED_753')
    normalized_slot = slot.strip().upper()
    if not _is_controlled_slot(normalized_slot):
        raise GateError('REDACTED_754')
    package_root = Path(str(active['root'])).expanduser().resolve()
    try:
        from scripts.aheng_runtime import inherited_package_operation
    except ImportError:
        from aheng_runtime import inherited_package_operation
    operation_already_resolved = inherited_package_operation(package)
    if not operation_already_resolved:
        artifact_resolution = _resolve_current_artifacts(package, [normalized_slot], package_root=package_root, path=path)
        execution_gaps = [row for row in artifact_resolution.get('unfinished', []) if isinstance(row, dict) and row.get('stage') == 'execution']
        if execution_gaps:
            raise GateError('REDACTED_755' + json.dumps(execution_gaps, ensure_ascii=False))
        data = load_state(path)
        active = _registered_package(data, package)
        if active.get('stage') != 'editing' or Path(str(active.get('root', ''))).expanduser().resolve() != package_root:
            raise GateError('REDACTED_756')
    transaction_root = Path(transaction_dir).expanduser().resolve()
    manifest_path = transaction_root / 'manifest.json'
    try:
        transaction = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError(f'REDACTED_757{manifest_path}: {exc}') from exc
    if transaction.get('schema_version') != 1 or transaction.get('status') != 'committed':
        raise GateError('REDACTED_758')
    build_result_path = transaction_root / 'build_result.json'
    try:
        build_result = json.loads(build_result_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError(f'REDACTED_759{exc}') from exc
    plan_state = build_result.get('plan') if isinstance(build_result, dict) else None
    if not isinstance(plan_state, dict):
        raise GateError('REDACTED_760')
    plan_file = Path(str(plan_state.get('path', ''))).expanduser().resolve()
    expected_plan = (package_root / 'REDACTED_144' / f'{normalized_slot}REDACTED_145').resolve()
    if plan_file != expected_plan or not plan_file.is_file():
        raise GateError(f'REDACTED_761{expected_plan}')
    current_plan = {'path': str(plan_file), **_file_state(plan_file)}
    if any((plan_state.get(key) != current_plan.get(key) for key in ('path', 'bytes', 'modified_ns'))):
        raise GateError('REDACTED_762')
    try:
        plan_value = json.loads(plan_file.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError(f'REDACTED_763{exc}') from exc
    try:
        omitted = outro_omitted(plan_value)
    except ValueError as exc:
        raise GateError(str(exc)) from exc
    snapshot = inspect_jianying_project(draft_dir, build_result=build_result)
    expected_omission = plan_value.get('packaging', {}).get('outro_omission') if omitted else None
    if snapshot.get('outro_omission') != expected_omission:
        raise GateError('REDACTED_764')
    if snapshot.get('expression_method', '') != plan_value.get('packaging', {}).get('performance', {}).get('method', ''):
        raise GateError('REDACTED_765')
    if not operation_already_resolved:
        try:
            from scripts.visual_diversity import audit_delivery_diversity
        except ModuleNotFoundError:
            from visual_diversity import audit_delivery_diversity
        diversity = audit_delivery_diversity(package_root, focus_slots=[normalized_slot])
        diversity_errors = diversity.get('errors_by_slot', {}).get(normalized_slot, [])
        if diversity_errors:
            raise GateError('REDACTED_766' + 'REDACTED_226'.join(diversity_errors))
    one_take_extra = bool(isinstance(plan_value, dict) and isinstance(plan_value.get('project'), dict) and (plan_value['project'].get('one_take_original_only') is True))
    cloud_cut_extra = bool(isinstance(plan_value, dict) and isinstance(plan_value.get('project'), dict) and str(plan_value['project'].get('cloud_cut_operation_id', '')).strip() and (normalized_slot in {str(item).strip().upper() for item in active.get('extra_slots', [])}))
    required_slots = {str(item).strip().upper() for item in active.get('required_slots', _ordinary_slots_for_count(int(active.get('expected_count', 0))))}
    if not one_take_extra and (not cloud_cut_extra) and (normalized_slot not in required_slots):
        raise GateError('REDACTED_767')
    add_one_take_extra = one_take_extra and normalized_slot not in required_slots
    if Path(str(transaction.get('draft_dir', ''))).expanduser().resolve() != Path(snapshot['path']).resolve():
        raise GateError('REDACTED_768')
    if transaction_root.parent.name != snapshot['name']:
        raise GateError('REDACTED_769')
    transaction_after = transaction.get('after')
    if not isinstance(transaction_after, dict):
        raise GateError('REDACTED_770')
    if set(transaction_after) != set(JIANYYING_TRANSACTION_ARTIFACTS):
        raise GateError('REDACTED_771')
    draft_root = Path(snapshot['path']).resolve()
    generated_content_mirror = False
    for name, recorded in transaction_after.items():
        if not isinstance(recorded, dict):
            raise GateError(f'REDACTED_772{name}')
        artifact_path = draft_root / name
        if bool(recorded.get('exists')) != artifact_path.is_file():
            if _is_jianying_generated_content_mirror(draft_root, name, recorded, transaction_after):
                generated_content_mirror = True
                continue
            raise GateError(f'REDACTED_773{name}')
        if artifact_path.is_file() and (not _matches_file_state(artifact_path, recorded)):
            raise GateError(f'REDACTED_774{name}')
    for name, artifact in snapshot['artifacts'].items():
        recorded = transaction_after.get(name)
        if not isinstance(recorded, dict) or not recorded.get('exists'):
            if name == 'draft_content.json' and generated_content_mirror:
                continue
            raise GateError(f'REDACTED_775{name}')
        if not _matches_file_state(Path(artifact['path']), recorded):
            raise GateError(f'REDACTED_774{name}')
    transaction_after_tree = transaction.get('after_tree')
    if not isinstance(transaction_after_tree, dict):
        raise GateError('REDACTED_776')
    current_tree = _directory_tree_state(draft_root)
    if generated_content_mirror:
        current_tree.pop('draft_content.json', None)
    if not _matches_registered_draft_tree(draft_root, current_tree, transaction_after_tree):
        raise GateError('REDACTED_777')
    if snapshot.get('structural_issues'):
        raise GateError('REDACTED_778' + 'REDACTED_226'.join(snapshot['structural_issues']))
    projects = active.setdefault('evidence', {}).setdefault('jianying_projects', {})
    previous_target = copy.deepcopy(projects.get(normalized_slot))
    expected_count_snapshot = active.get('expected_count')
    required_slots_snapshot = copy.deepcopy(active.get('required_slots'))
    extra_slots_snapshot = copy.deepcopy(active.get('extra_slots', []))
    draft_id = str(snapshot.get('draft_id') or '').strip()
    if not draft_id:
        raise GateError('REDACTED_779')
    for other_slot, registered in projects.items():
        if str(other_slot).strip().upper() == normalized_slot or not isinstance(registered, dict):
            continue
        registered_id = str(registered.get('draft_id') or '').strip()
        if not registered_id:
            registered_path = Path(str(registered.get('path', ''))).expanduser()
            registered_info = registered_path / 'draft_info.json'
            if registered_info.is_file():
                try:
                    registered_id = str(json.loads(registered_info.read_text(encoding='utf-8-sig')).get('id') or '').strip()
                except (OSError, UnicodeError, json.JSONDecodeError):
                    registered_id = ''
        if registered_id == draft_id:
            raise GateError(f'REDACTED_780{other_slot}REDACTED_781')
    registration = {**snapshot, 'slot': normalized_slot, 'plan': dict(current_plan), 'transaction': {'transaction_id': str(transaction.get('transaction_id', '')), 'path': str(transaction_root), 'manifest_bytes': manifest_path.stat().st_size, 'manifest_modified_ns': manifest_path.stat().st_mtime_ns, 'committed_at': transaction.get('committed_at')}, 'registered_at': utc_now()}
    with _state_write_lock(path):
        current_data = load_state(path)
        current = _registered_package(current_data, package)
        current_projects = current.setdefault('evidence', {}).setdefault('jianying_projects', {})
        if current.get('stage') != 'editing' or Path(str(current.get('root', ''))).expanduser().resolve() != package_root or current.get('expected_count') != expected_count_snapshot or (current.get('required_slots') != required_slots_snapshot) or (not set(extra_slots_snapshot).issubset({str(value).strip().upper() for value in current.get('extra_slots', [])})) or (current_projects.get(normalized_slot) != previous_target):
            raise GateError('REDACTED_782')
        for other_slot, registered in current_projects.items():
            if str(other_slot).strip().upper() != normalized_slot and isinstance(registered, dict) and (str(registered.get('draft_id') or '').strip() == draft_id):
                raise GateError(f'REDACTED_780{other_slot}REDACTED_781')
        if add_one_take_extra:
            extras = current.setdefault('extra_slots', [])
            if normalized_slot not in extras:
                extras.append(normalized_slot)
                extras.sort(key=_slot_sort_key)
        current_projects[normalized_slot] = registration
        save_state(current_data, path)
        return current_data

def _verified_registered_project(active: dict[str, Any], slot: str) -> dict[str, Any]:
    projects = active.get('evidence', {}).get('jianying_projects', {})
    project = projects.get(slot) if isinstance(projects, dict) else None
    if not isinstance(project, dict):
        raise GateError(f'REDACTED_783{slot}REDACTED_784')
    plan_state = project.get('plan')
    if not isinstance(plan_state, dict):
        raise GateError(f'REDACTED_783{slot}REDACTED_785')
    plan_path = Path(str(plan_state.get('path', ''))).expanduser().resolve()
    if not plan_path.is_file():
        raise GateError(f'REDACTED_783{slot}REDACTED_786')
    current_plan_state = {'path': str(plan_path), **_file_state(plan_path)}
    if any((plan_state.get(key) != current_plan_state.get(key) for key in ('path', 'bytes', 'modified_ns'))):
        raise GateError(f'REDACTED_783{slot}REDACTED_787')
    try:
        plan_value = json.loads(plan_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError(f'REDACTED_783{slot}REDACTED_788{exc}') from exc
    return _verified_project_for_plan(project, slot, plan_value)

def verified_story_revision_project(active: dict[str, Any], slot: str) -> dict[str, Any]:
    operation = active.get('current_operation', {})
    if operation.get('kind') != 'story' or slot not in operation.get('scope_slots', []):
        raise GateError(f'{slot}REDACTED_789')
    try:
        return _verified_registered_project(active, slot)
    except GateError as exc:
        if 'REDACTED_790' not in str(exc) or not _registered_plan_rejected_by_current_operation(active, slot):
            raise
        pending = pending_joint_native_finish(active, slot)
        if pending is None:
            pending = _pending_native_materialization(active, slot)
        if pending is None:
            pending = _pending_export_autosave(active, slot)
        if pending is None:
            raise
        from scripts.jianying.project_control import finish_external_edit, read_transaction
        transaction = read_transaction(pending)
        if transaction.manifest.get('status') == 'external_edit_prepared':
            transaction = finish_external_edit(pending)
        project = active['evidence']['jianying_projects'][slot]
        build = json.loads((pending / 'build_result.json').read_text(encoding='utf-8-sig'))
        native = inspect_jianying_project(project['path'], build_result=build)
        if native['structural_issues'] or native['draft_id'] != project['draft_id']:
            raise GateError(f'{slot}REDACTED_791')
        manifest_path = pending / 'manifest.json'
        basis = {**project, **native, 'transaction': {'path': str(pending), 'transaction_id': transaction.manifest['transaction_id'], 'manifest_bytes': manifest_path.stat().st_size, 'manifest_modified_ns': manifest_path.stat().st_mtime_ns}}
        plan = json.loads(Path(project['plan']['path']).read_text(encoding='utf-8-sig'))
        return _verified_project_for_plan(basis, slot, plan)

def verified_packaging_revision_project(active: dict[str, Any], slot: str, plan: dict[str, Any], operation_id: str) -> dict[str, Any]:
    rejection = plan.get('workflow_rejection', {})
    root = Path(active['root']).resolve()
    project = active.get('evidence', {}).get('jianying_projects', {}).get(slot)
    if not operation_id or rejection.get('operation_id') != operation_id or rejection.get('scope_kind') != 'packaging' or (plan.get('package', {}).get('slot') != slot) or (Path(plan.get('package', {}).get('root', '')).resolve() != root) or (not isinstance(project, dict)) or (Path(project.get('plan', {}).get('path', '')).resolve() != (root / 'REDACTED_144' / f'{slot}REDACTED_145').resolve()):
        raise GateError(f'REDACTED_783{slot}REDACTED_792')
    try:
        return _verified_project_for_plan(project, slot, plan)
    except GateError as exc:
        if 'REDACTED_790' not in str(exc):
            raise
        pending = _pending_export_autosave(active, slot)
        if pending is None:
            raise
        from scripts.jianying.project_control import finish_external_edit, read_transaction
        transaction = read_transaction(pending)
        if transaction.manifest.get('status') == 'external_edit_prepared':
            transaction = finish_external_edit(pending)
        native = inspect_jianying_project(project['path'], build_result=json.loads((pending / 'build_result.json').read_text(encoding='utf-8-sig')))
        if native['structural_issues'] or native['draft_id'] != project['draft_id']:
            raise GateError(f'{slot}REDACTED_793')
        manifest_path = pending / 'manifest.json'
        basis = {**project, **native, 'transaction': {'path': str(pending), 'transaction_id': transaction.manifest['transaction_id'], 'manifest_bytes': manifest_path.stat().st_size, 'manifest_modified_ns': manifest_path.stat().st_mtime_ns}}
        return _verified_project_for_plan(basis, slot, plan)

def _verified_project_for_plan(project: dict[str, Any], slot: str, plan_value: dict[str, Any]) -> dict[str, Any]:
    plan_project = plan_value.get('project') if isinstance(plan_value, dict) else None
    if not isinstance(plan_project, dict):
        raise GateError(f'REDACTED_783{slot}REDACTED_794')
    try:
        omitted = outro_omitted(plan_value)
    except ValueError as exc:
        raise GateError(str(exc)) from exc
    expected_omission = plan_value.get('packaging', {}).get('outro_omission') if omitted else None
    if project.get('outro_omission') != expected_omission:
        raise GateError(f'REDACTED_783{slot}REDACTED_795')
    expected_name = str(plan_project.get('name', '')).strip()
    expected_root = Path(str(plan_project.get('drafts_root', ''))).expanduser().resolve()
    expected_path = (expected_root / expected_name).resolve()
    registered_path = Path(str(project.get('path', ''))).expanduser().resolve()
    if not expected_name or project.get('name') != expected_name or registered_path != expected_path:
        raise GateError(f'REDACTED_783{slot}REDACTED_796')
    transaction = project.get('transaction')
    if not isinstance(transaction, dict):
        raise GateError(f'REDACTED_783{slot}REDACTED_797')
    manifest_path = Path(str(transaction.get('path', ''))) / 'manifest.json'
    if not manifest_path.is_file():
        raise GateError(f'REDACTED_783{slot}REDACTED_798')
    if transaction.get('manifest_bytes') is not None and (manifest_path.stat().st_size != transaction.get('manifest_bytes') or manifest_path.stat().st_mtime_ns != transaction.get('manifest_modified_ns')):
        raise GateError(f'REDACTED_783{slot}REDACTED_798')
    try:
        manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError(f'REDACTED_783{slot}REDACTED_799{exc}') from exc
    after_tree = manifest.get('after_tree')
    transaction_after = manifest.get('after')
    draft_root = Path(str(project.get('path', ''))).expanduser().resolve()
    current_tree = _directory_tree_state(draft_root)
    if isinstance(transaction_after, dict) and isinstance(transaction_after.get('draft_content.json'), dict) and _is_jianying_generated_content_mirror(draft_root, 'draft_content.json', transaction_after['draft_content.json'], transaction_after):
        current_tree.pop('draft_content.json', None)
    if not isinstance(after_tree, dict) or not _matches_registered_draft_tree(draft_root, current_tree, after_tree):
        raise GateError(f'REDACTED_783{slot}REDACTED_800')
    for artifact in project.get('artifacts', {}).values():
        artifact_path = Path(artifact['path'])
        if not _matches_file_state(artifact_path, artifact):
            raise GateError(f'REDACTED_801{artifact_path}')
    return project

def record_native_finish(package: str, slot: str, checks: dict[str, bool], note: str, *, no_original_voice: bool=False, path: str | Path | None=None, project_verified_by_current_operation: bool=False, same_session_export: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    active = _active(data, package)
    slot = slot.strip().upper()
    if project_verified_by_current_operation:
        try:
            from scripts.aheng_runtime import inherited_package_operation
        except ImportError:
            from aheng_runtime import inherited_package_operation
        if not inherited_package_operation(package):
            raise GateError('REDACTED_802')
        project = active.get('evidence', {}).get('jianying_projects', {}).get(slot)
        if not isinstance(project, dict):
            raise GateError(f'{slot}REDACTED_803')
        project = copy.deepcopy(project)
        plan_state = project.get('plan')
        plan_path = Path(str(plan_state.get('path', ''))) if isinstance(plan_state, dict) else Path()
        if not isinstance(plan_state, dict) or not plan_path.is_file() or any((plan_state.get(key) != value for key, value in {'path': str(plan_path.resolve()), **_file_state(plan_path)}.items())):
            raise GateError(f'{slot}REDACTED_804')
    else:
        project = copy.deepcopy(_verified_registered_project(active, slot))
    if set(checks) != set(NATIVE_FINISH_CHECKS):
        raise GateError('REDACTED_805')
    if checks.get('project_saved_and_reregistered') is not True:
        raise GateError('REDACTED_806')
    plan = json.loads(Path(project['plan']['path']).read_text(encoding='utf-8-sig'))
    voice_segments = plan.get('audio_program', {}).get('segments', [])
    has_original_voice = any((isinstance(s, dict) and s.get('mode') == 'original' for s in voice_segments))
    has_original_voice = has_original_voice or any((isinstance(n, dict) and isinstance(n.get('voice'), dict) and (n['voice'].get('mode') == 'original') for n in plan.get('nodes', [])))
    if no_original_voice == has_original_voice:
        raise GateError('REDACTED_807')
    if any((checks[name] is not has_original_voice for name in ORIGINAL_VOICE_NATIVE_FINISH_CHECKS)):
        raise GateError('REDACTED_808')
    if checks.get('configured_native_color_controls_applied') is not True:
        raise GateError('REDACTED_809')
    finish = {'operation_version': 5, 'slot': slot, 'project_path': project['path'], 'project_name': project['name'], 'project_latest_modified': project.get('latest_modified'), 'plan': dict(project['plan']), 'checks': dict(checks), 'REDACTED_810': 'applied' if has_original_voice else 'REDACTED_811', 'voice_controls_scope': 'original_voice_nodes', 'note': note, 'at': utc_now()}
    if same_session_export is not None:
        export_path = Path(same_session_export).expanduser().resolve()
        if not export_path.is_file():
            raise GateError(f'REDACTED_812{export_path}')
        finish['same_session_export'] = {'path': str(export_path), **_file_state(export_path)}
    previous_finish = copy.deepcopy(active.get('evidence', {}).get('native_finishes', {}).get(slot))
    with _state_write_lock(path):
        current_data = load_state(path)
        current = _active(current_data, package)
        current_evidence = current.setdefault('evidence', {})
        current_projects = current_evidence.get('jianying_projects', {})
        current_finishes = current_evidence.setdefault('native_finishes', {})
        if not isinstance(current_projects, dict) or current_projects.get(slot) != project or current_finishes.get(slot) != previous_finish:
            raise GateError('REDACTED_813')
        current_finishes[slot] = finish
        save_state(current_data, path)
        return current_data

def _registered_plan_rejected_by_current_operation(active: dict[str, Any], slot: str) -> bool:
    normalized_slot = slot.strip().upper()
    project = active.get('evidence', {}).get('jianying_projects', {}).get(normalized_slot)
    operation = active.get('current_operation')
    if not isinstance(project, dict) or not isinstance(operation, dict):
        return False
    scope = operation.get('scope_slots')
    if not isinstance(scope, list) or normalized_slot not in {str(value).strip().upper() for value in scope}:
        return False
    operation_id = str(operation.get('operation_id', '')).strip()
    if not operation_id:
        return False
    package_root = Path(str(active.get('root', ''))).expanduser().resolve()
    rejection_paths = [package_root / 'REDACTED_133' / 'materials.json', package_root / 'REDACTED_133' / f'{normalized_slot}_source_story.json', package_root / 'REDACTED_133' / f'{normalized_slot}_story.json', package_root / 'REDACTED_143' / f'{normalized_slot}_copy.json', package_root / 'REDACTED_144' / f'{normalized_slot}REDACTED_145']
    for rejection_path in rejection_paths:
        if not rejection_path.is_file():
            continue
        try:
            stage_document = json.loads(rejection_path.read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        rejection = stage_document.get('workflow_rejection')
        if isinstance(rejection, dict) and str(rejection.get('operation_id', '')).strip() == operation_id:
            return True
    plan_state = project.get('plan')
    if not isinstance(plan_state, dict):
        return False
    plan_path = Path(str(plan_state.get('path', '')))
    if not plan_path.is_file():
        return False
    current_plan = {'path': str(plan_path.resolve()), **_file_state(plan_path)}
    if all((plan_state.get(key) == value for key, value in current_plan.items())):
        return False
    try:
        plan_document = json.loads(plan_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False
    rejection = plan_document.get('workflow_rejection')
    receipt = plan_document.get('REDACTED_169')
    if not isinstance(receipt, dict) or receipt.get('stage') != 'execution':
        return False
    if isinstance(rejection, dict) and str(rejection.get('operation_id', '')).strip() == operation_id:
        return True
    revision_context = operation.get('revision_context')
    return operation.get('kind') == 'finish_delivery' and operation.get('refresh_bgm') is True or (operation.get('invoked_by') == 'REDACTED_450' and operation.get('kind') in {'visual', 'subtitle', 'copy', 'story', 'materials'} and isinstance(revision_context, dict) and bool(revision_context))

def is_export_autosave_transaction(manifest: dict[str, Any], slot: str) -> bool:
    return manifest.get('label') == 'REDACTED_814' or (manifest.get('label') == f'REDACTED_815{slot.strip().lower()}' and bool(manifest.get('export_parameters_path')))

def pending_native_processing(active: dict[str, Any], slot: str) -> Path | None:
    project = active.get('evidence', {}).get('jianying_projects', {}).get(slot)
    if not isinstance(project, dict) or not isinstance(project.get('transaction'), dict):
        return None
    if not active.get('root') or not active.get('name') or (not isinstance(project.get('plan'), dict)):
        return None
    finish = active.get('evidence', {}).get('native_finishes', {}).get(slot)
    if _native_finish_matches_project_identity(finish, project) and finish.get('project_latest_modified') == project.get('latest_modified') or _registered_plan_rejected_by_current_operation(active, slot):
        return None
    prior_dir = Path(str(project['transaction'].get('path', '')))
    labels = {'REDACTED_814', f'REDACTED_815{slot.lower()}', f'REDACTED_816{slot.lower()}'}
    pending = []
    for path in prior_dir.parent.glob('REDACTED_817'):
        if path.parent.name <= prior_dir.name:
            continue
        manifest = json.loads(path.read_text(encoding='utf-8-sig'))
        if manifest.get('status') == 'external_edit_prepared' and manifest.get('label') in labels:
            pending.append((path.parent, manifest))
    if not pending:
        return None
    if len(pending) != 1:
        raise GateError(f'{slot}REDACTED_818')
    directory, manifest = pending[0]
    legacy_parameters = Path(active['root']) / 'QA' / 'REDACTED_819' / slot / directory.name / 'export_parameters.json'
    if manifest.get('export_parameters_path') or legacy_parameters.is_file():
        return None
    expected_export = Path(active['root']) / 'REDACTED_59' / 'REDACTED_60' / f"{active['name']}{slot}REDACTED_61"
    if expected_export.exists():
        raise GateError(f'{slot}REDACTED_820{directory}')
    prior_path = prior_dir / 'manifest.json'
    prior_state = _file_state(prior_path)
    registered = project['transaction']
    prior = json.loads(prior_path.read_text(encoding='utf-8-sig'))
    plan = project.get('plan', {})
    plan_path = Path(str(plan.get('path', ''))).resolve()
    if prior_state['bytes'] != registered.get('manifest_bytes') or prior_state['modified_ns'] != registered.get('manifest_modified_ns') or prior.get('status') != 'committed' or (manifest.get('external_edit') is not True) or (manifest.get('draft_dir') != project.get('path')) or (manifest.get('before_tree') != prior.get('after_tree')) or any((plan.get(key) != value for key, value in {'path': str(plan_path), **_file_state(plan_path)}.items())) or ((directory / 'build_result.json').read_bytes() != (prior_dir / 'build_result.json').read_bytes()):
        raise GateError(f'{slot}REDACTED_821{directory}')
    return directory

def _pending_export_autosave(active: dict[str, Any], slot: str) -> Path | None:
    processing = pending_native_processing(active, slot)
    if processing is not None:
        raise PendingJointNativeFinish(f'{slot}REDACTED_822{processing}', processing)
    project = active.get('evidence', {}).get('jianying_projects', {}).get(slot)
    if not isinstance(project, dict) or not isinstance(project.get('transaction'), dict):
        return None
    registered = project['transaction']
    prior_dir = Path(str(registered.get('path', '')))
    pending = []
    for manifest_path in prior_dir.parent.glob('REDACTED_817'):
        if manifest_path.parent.name <= prior_dir.name:
            continue
        manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
        if manifest.get('status') in {'external_edit_prepared', 'committed'} and is_export_autosave_transaction(manifest, slot):
            pending.append((manifest_path.parent, manifest))
    if not pending:
        return None
    if len(pending) != 1:
        raise GateError(f'{slot}REDACTED_823')
    directory, manifest = pending[0]
    prior_path = prior_dir / 'manifest.json'
    prior_state = _file_state(prior_path)
    if prior_state['bytes'] != registered.get('manifest_bytes') or prior_state['modified_ns'] != registered.get('manifest_modified_ns'):
        raise GateError(f'{slot}REDACTED_824')
    prior = json.loads(prior_path.read_text(encoding='utf-8-sig'))
    plan = project.get('plan', {})
    plan_path = Path(str(plan.get('path', '')))
    current_plan = {'path': str(plan_path.resolve()), **_file_state(plan_path)}
    evidence_path = Path(manifest.get('export_parameters_path') or Path(active['root']) / 'QA' / 'REDACTED_819' / slot / directory.name / 'export_parameters.json')
    expected_export = str(Path(active['root']) / 'REDACTED_59' / 'REDACTED_60' / f"{active['name']}{slot}REDACTED_61")
    finish = active.get('evidence', {}).get('native_finishes', {}).get(slot, {})
    plan_superseded = _registered_plan_rejected_by_current_operation(active, slot)
    if manifest.get('external_edit') is not True or manifest.get('draft_dir') != project.get('path') or manifest.get('before_tree') != prior.get('after_tree') or (any((plan.get(key) != value for key, value in current_plan.items())) and (not plan_superseded)) or ((directory / 'build_result.json').read_bytes() != (prior_dir / 'build_result.json').read_bytes()):
        raise ExportAutosaveIdentityMismatch(f'{slot}REDACTED_825{directory}')
    if manifest.get('status') == 'external_edit_prepared' and manifest.get('label') == f'REDACTED_815{slot.strip().lower()}' and (not plan_superseded):
        raise PendingJointNativeFinish(f'{slot}REDACTED_826{directory}', directory)
    finish_matches = finish.get('project_path') == project.get('path') and finish.get('project_name') == project.get('name') and (finish.get('project_latest_modified') == project.get('latest_modified')) and (finish.get('plan') == plan)
    if not finish_matches:
        parameters = json.loads(evidence_path.read_text(encoding='utf-8-sig')) if evidence_path.is_file() else {}
        submission = parameters.get('submission', {})
        saved_in_this_transaction = False
        try:
            created_timestamp = datetime.fromisoformat(str(manifest.get('created_at', ''))).timestamp()
        except ValueError:
            created_timestamp = None
        explicit_saved = parameters.get('native_finish_saved_evidence')
        native_root = (Path(active['root']) / 'QA' / 'REDACTED_827').resolve()
        if isinstance(explicit_saved, dict):
            saved_native = Path(str(explicit_saved.get('path', ''))).expanduser().resolve()
            transaction_saved = saved_native.parent == directory.resolve() and saved_native.name == 'native-finish-saved.png'
            try:
                saved_native.relative_to(native_root)
                native_saved = True
            except ValueError:
                native_saved = False
            if created_timestamp is not None and (native_saved or transaction_saved) and saved_native.is_file() and _matches_file_state(saved_native, explicit_saved) and (saved_native.stat().st_mtime >= created_timestamp):
                saved_in_this_transaction = True
        elif evidence_path.is_file() and created_timestamp is not None:
            parameter_timestamp = evidence_path.stat().st_mtime
            legacy_saved_candidates = (native_root / slot / 'native-finish-saved.png', native_root / 'native-finish-saved.png')
            saved_in_this_transaction = any((candidate.is_file() and created_timestamp <= candidate.stat().st_mtime <= parameter_timestamp for candidate in legacy_saved_candidates))
        if parameters.get('project') == project.get('name') and parameters.get('expected_export') == expected_export and (submission.get('submitted') is True and submission.get('same_editor_session_as_native_finish') is True or (not submission.get('submitted') and saved_in_this_transaction)):
            raise PendingJointNativeFinish(f'{slot}REDACTED_828{directory}', directory)
        raise ExportAutosaveIdentityMismatch(f'{slot}REDACTED_825{directory}')
    if not evidence_path.is_file():
        if manifest.get('status') in {'external_edit_prepared', 'committed'} and (not Path(expected_export).is_file()):
            return directory
        raise GateError(f'{slot}REDACTED_829{directory}')
    parameters = json.loads(evidence_path.read_text(encoding='utf-8-sig'))
    if parameters.get('project') != project.get('name') or parameters.get('expected_export') != expected_export:
        raise ExportAutosaveIdentityMismatch(f'{slot}REDACTED_825{directory}')
    return directory

def pending_joint_native_finish(active: dict[str, Any], slot: str) -> Path | None:
    try:
        _pending_export_autosave(active, slot)
    except PendingJointNativeFinish as exc:
        return exc.transaction_dir
    registered_project = active.get('evidence', {}).get('jianying_projects', {}).get(slot, {})
    registered_transaction = registered_project.get('transaction', {})
    if registered_transaction.get('path'):
        prior_dir = Path(registered_transaction['path']).resolve()
        prior_path = prior_dir / 'manifest.json'
        try:
            prior = json.loads(prior_path.read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError, json.JSONDecodeError):
            prior = {}
        if prior.get('native_readback') is True:
            state = _file_state(prior_path)
            plan = registered_project.get('plan', {})
            plan_path = Path(str(plan.get('path', ''))).resolve()
            if state['bytes'] != registered_transaction.get('manifest_bytes') or state['modified_ns'] != registered_transaction.get('manifest_modified_ns') or prior.get('status') != 'committed' or (prior.get('draft_dir') != registered_project.get('path')) or any((plan.get(key) != value for key, value in {'path': str(plan_path), **_file_state(plan_path)}.items())) or _registered_plan_rejected_by_current_operation(active, slot):
                raise GateError(f'{slot}REDACTED_830')
            try:
                from scripts.jianying.project_control import has_native_readback_continuation
            except ModuleNotFoundError:
                from jianying.project_control import has_native_readback_continuation
            if has_native_readback_continuation(prior_dir):
                return prior_dir
    try:
        project = _verified_registered_project(active, slot)
    except GateError:
        return None
    try:
        _verified_native_finish(active, slot, verified_project=project)
    except NativeFinishRequired:
        transaction_path = Path(project['transaction']['path']).expanduser().resolve()
        transaction_manifest = json.loads((transaction_path / 'manifest.json').read_text(encoding='utf-8-sig'))
        if transaction_manifest.get('native_readback') is True:
            return transaction_path
        if verified_committed_same_session_export(active, slot, verified_project=project) is not None:
            return Path(project['transaction']['path']).expanduser().resolve()
    return None

def project_for_native_finish(active: dict[str, Any], slot: str) -> dict[str, Any]:
    try:
        return _verified_registered_project(active, slot)
    except GateError as exc:
        if 'REDACTED_831' in str(exc) or 'REDACTED_832' in str(exc):
            raise
        pending = pending_joint_native_finish(active, slot)
        if pending is None:
            raise
    project = active['evidence']['jianying_projects'][slot]
    draft = Path(project['path'])
    opened = _jianying_draft_is_open(draft)
    if opened is not False:
        try:
            from scripts.jianying_ui_operator import _jianying_draft_lock_proof
        except ImportError:
            from jianying_ui_operator import _jianying_draft_lock_proof
        if opened is not True or not _jianying_draft_lock_proof(draft).get('matched'):
            raise GateError(f'{slot}REDACTED_833{draft}')
    try:
        from scripts.jianying.project_control import _validate_project
    except ImportError:
        from jianying.project_control import _validate_project
    _validate_project(draft)
    return copy.deepcopy(project)

def _finish_pending_external_edit_or_retire_noop(pending: Path, transaction):
    if transaction.manifest.get('status') != 'external_edit_prepared':
        return transaction
    try:
        from scripts.jianying.project_control import ProjectControlError, finish_external_edit, rollback_transaction
    except ImportError:
        from jianying.project_control import ProjectControlError, finish_external_edit, rollback_transaction
    try:
        return finish_external_edit(pending)
    except ProjectControlError as exc:
        if 'REDACTED_834' not in str(exc):
            raise
        rollback_transaction(pending)
        return None

def _native_finish_matches_project_identity(finish: Any, project: Any) -> bool:
    if not isinstance(finish, dict) or not isinstance(project, dict):
        return False
    if not finish.get('project_path') or not project.get('path'):
        return False
    return Path(str(finish['project_path'])).expanduser().resolve() == Path(str(project['path'])).expanduser().resolve() and bool(project.get('name')) and (finish.get('project_name') == project.get('name')) and isinstance(project.get('plan'), dict) and (finish.get('plan') == project['plan'])

def _pending_native_materialization(active: dict[str, Any], slot: str) -> Path | None:
    if pending_native_processing(active, slot) is not None:
        return None
    project = active.get('evidence', {}).get('jianying_projects', {}).get(slot)
    if not isinstance(project, dict) or not isinstance(project.get('transaction'), dict):
        return None
    registered = project['transaction']
    prior_dir = Path(str(registered.get('path', '')))
    pending: list[tuple[Path, dict[str, Any]]] = []
    expected_label = f'REDACTED_815{slot.strip().lower()}'
    for manifest_path in prior_dir.parent.glob('REDACTED_817'):
        if manifest_path.parent.name <= prior_dir.name:
            continue
        manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
        if manifest.get('status') in {'external_edit_prepared', 'committed'} and manifest.get('label') == expected_label and (not manifest.get('export_parameters_path')):
            pending.append((manifest_path.parent, manifest))
    if not pending:
        return None
    if len(pending) != 1:
        raise GateError(f'{slot}REDACTED_835')
    directory, manifest = pending[0]
    prior_path = prior_dir / 'manifest.json'
    prior_state = _file_state(prior_path)
    if prior_state['bytes'] != registered.get('manifest_bytes') or prior_state['modified_ns'] != registered.get('manifest_modified_ns'):
        raise GateError(f'{slot}REDACTED_836')
    prior = json.loads(prior_path.read_text(encoding='utf-8-sig'))
    prior_build = prior_dir / 'build_result.json'
    pending_build = directory / 'build_result.json'
    if manifest.get('external_edit') is not True or manifest.get('draft_dir') != project.get('path') or manifest.get('before_tree') != prior.get('after_tree') or (not prior_build.is_file()) or (not pending_build.is_file()) or (pending_build.read_bytes() != prior_build.read_bytes()) or _native_finish_matches_project_identity(active.get('evidence', {}).get('native_finishes', {}).get(slot), project):
        raise NativeMaterializationIdentityMismatch(f'{slot}REDACTED_837{directory}')
    return directory

def _recoverable_untracked_native_materialization(active: dict[str, Any], slot: str) -> Path | None:
    if pending_joint_native_finish(active, slot) is not None:
        return None
    project = active.get('evidence', {}).get('jianying_projects', {}).get(slot)
    if not isinstance(project, dict) or not isinstance(project.get('transaction'), dict):
        return None
    native_finish = active.get('evidence', {}).get('native_finishes', {}).get(slot)
    if _native_finish_matches_project_identity(native_finish, project):
        return None
    registered = project['transaction']
    source_dir = Path(str(registered.get('path', ''))).resolve()
    manifest_path = source_dir / 'manifest.json'
    if not manifest_path.is_file():
        return None
    current_manifest_state = _file_state(manifest_path)
    if current_manifest_state['bytes'] != registered.get('manifest_bytes') or current_manifest_state['modified_ns'] != registered.get('manifest_modified_ns'):
        raise GateError(f'{slot}REDACTED_838')
    try:
        registered_manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError(f'{slot}REDACTED_839{exc}') from exc
    if not isinstance(registered_manifest, dict) or registered_manifest.get('status') != 'committed' or (not (registered_manifest.get('draft_existed') is False and str(registered_manifest.get('label', '')).startswith('REDACTED_840') or str(registered_manifest.get('label', '')).startswith('REDACTED_841'))):
        return None
    try:
        from scripts.jianying.project_control import ProjectControlError, inspect_untracked_native_materialization
    except ImportError:
        from jianying.project_control import ProjectControlError, inspect_untracked_native_materialization
    try:
        evidence = inspect_untracked_native_materialization(source_dir)
    except ProjectControlError as exc:
        raise GateError(f'{slot}REDACTED_842{exc}') from exc
    if evidence is None:
        return None
    if Path(str(evidence.get('draft_dir', ''))).resolve() != Path(str(project.get('path', ''))).resolve() or Path(str(evidence.get('source_transaction', ''))).resolve() != source_dir:
        raise GateError(f'{slot}REDACTED_843')
    return source_dir

def resolve_current_artifacts(package: str, slots: Iterable[str], *, package_root: str | Path | None=None, path: str | Path | None=None) -> dict[str, Any]:
    slots = list(slots)
    result = _resolve_current_artifacts(package, slots, package_root=package_root, path=path)
    current_execution_slots = {row['slot'] for row in result.get('validated_stage_artifacts', []) if row.get('stage') == 'execution'}
    recovered_slots: set[str] = set()
    rebuild_slots: set[str] = set()
    verified_projects: dict[str, dict[str, Any]] = {}
    completed_export_slots: set[str] = set()
    for slot in slots:
        if slot not in current_execution_slots:
            continue
        active = _registered_package(load_state(path), package)
        if current_registered_export(active, slot, execution_is_current=True) is None:
            continue
        project = active.get('evidence', {}).get('jianying_projects', {}).get(slot)
        if not isinstance(project, dict):
            raise GateError(f'{slot}REDACTED_844')
        completed_export_slots.add(slot)
        verified_projects[slot] = copy.deepcopy(project)
    for slot in slots:
        if slot not in current_execution_slots or slot in completed_export_slots:
            continue
        active = _registered_package(load_state(path), package)
        if _registered_plan_rejected_by_current_operation(active, slot):
            rebuild_slots.add(slot)
            continue
        try:
            pending_materialization = _pending_native_materialization(active, slot)
        except NativeMaterializationIdentityMismatch:
            rebuild_slots.add(slot)
            continue
        if pending_materialization is not None:
            try:
                from scripts.jianying.project_control import read_transaction
            except ImportError:
                from jianying.project_control import read_transaction
            committed = read_transaction(pending_materialization)
            if committed.manifest.get('status') == 'external_edit_prepared':
                committed = _finish_pending_external_edit_or_retire_noop(pending_materialization, committed)
                if committed is None:
                    continue
            try:
                registered_data = register_jianying_project(package, slot, committed.manifest['draft_dir'], transaction_dir=committed.directory, path=path)
            except GateError as exc:
                if str(exc) != 'REDACTED_762':
                    raise
                rebuild_slots.add(slot)
                continue
            verified_projects[slot] = copy.deepcopy(_registered_package(registered_data, package)['evidence']['jianying_projects'][slot])
            recovered_slots.add(slot)
            continue
        try:
            verified_projects[slot] = copy.deepcopy(_verified_registered_project(active, slot))
        except GateError as exc:
            if 'REDACTED_831' in str(exc):
                rebuild_slots.add(slot)
                continue
        else:
            continue
        recovery_source = _recoverable_untracked_native_materialization(active, slot)
        if recovery_source is not None:
            try:
                from scripts.jianying.project_control import recover_untracked_native_materialization
            except ImportError:
                from jianying.project_control import recover_untracked_native_materialization
            committed = recover_untracked_native_materialization(recovery_source)
            registered_data = register_jianying_project(package, slot, committed.manifest['draft_dir'], transaction_dir=committed.directory, path=path)
            verified_projects[slot] = copy.deepcopy(_registered_package(registered_data, package)['evidence']['jianying_projects'][slot])
            recovered_slots.add(slot)
    for slot in slots:
        if slot not in current_execution_slots or slot in rebuild_slots or slot in completed_export_slots:
            continue
        active = _registered_package(load_state(path), package)
        superseded_export = _registered_plan_rejected_by_current_operation(active, slot)
        if superseded_export:
            continue
        try:
            pending = _pending_export_autosave(active, slot)
        except (ExportAutosaveIdentityMismatch, PendingJointNativeFinish):
            continue
        if pending is None:
            project = active.get('evidence', {}).get('jianying_projects', {}).get(slot)
            previous_finish = active.get('evidence', {}).get('native_finishes', {}).get(slot)
            transaction = project.get('transaction') if isinstance(project, dict) else None
            if isinstance(previous_finish, dict) and isinstance(transaction, dict):
                if verified_projects.get(slot) == project:
                    continue
                registration_failure: GateError | None = None
                try:
                    _verified_registered_project(active, slot)
                except GateError as registered_error:
                    if not any((marker in str(registered_error) for marker in ('REDACTED_790', 'REDACTED_845'))):
                        raise
                    registration_failure = registered_error
                else:
                    verified_projects[slot] = copy.deepcopy(project)
                    continue
                source = Path(str(transaction.get('path', '')))
                try:
                    from scripts.jianying.project_control import ProjectControlError, inspect_post_registration_lifecycle_resave, recover_post_registration_lifecycle_resave
                except ImportError:
                    from jianying.project_control import ProjectControlError, inspect_post_registration_lifecycle_resave, recover_post_registration_lifecycle_resave
                try:
                    lifecycle = inspect_post_registration_lifecycle_resave(source)
                    if lifecycle is None:
                        if registration_failure is None:
                            raise GateError(f'{slot}REDACTED_846')
                        raise registration_failure
                    committed = recover_post_registration_lifecycle_resave(source)
                    registered_data = register_jianying_project(package, slot, committed.manifest['draft_dir'], transaction_dir=committed.directory, path=path)
                    registered_active = _registered_package(registered_data, package)
                    registered_project = copy.deepcopy(registered_active.get('evidence', {}).get('jianying_projects', {}).get(slot))
                    carry_forward_native_finish_after_autosave(package, slot, dict(previous_finish), path=path, registered_project=registered_project)
                    verified_projects[slot] = registered_project
                    recovered_slots.add(slot)
                except ProjectControlError as exc:
                    raise GateError(f'{slot}REDACTED_847{exc}') from exc
            continue
        try:
            from scripts.jianying.project_control import read_transaction
        except ImportError:
            from jianying.project_control import read_transaction
        previous_finish = dict(active['evidence']['native_finishes'][slot])
        committed = read_transaction(pending)
        if committed.manifest.get('status') == 'external_edit_prepared':
            draft = Path(committed.manifest['draft_dir']).resolve()
            if _jianying_draft_is_open(draft) is not False:
                raise GateError(f'{slot}REDACTED_848{draft}')
            committed = _finish_pending_external_edit_or_retire_noop(pending, committed)
            if committed is None:
                continue
        registered_data = register_jianying_project(package, slot, committed.manifest['draft_dir'], transaction_dir=committed.directory, path=path)
        registered_active = _registered_package(registered_data, package)
        registered_project = copy.deepcopy(registered_active.get('evidence', {}).get('jianying_projects', {}).get(slot))
        carry_forward_native_finish_after_autosave(package, slot, previous_finish, path=path, registered_project=registered_project)
        verified_projects[slot] = registered_project
        recovered_slots.add(slot)
    result['_verified_projects'] = verified_projects
    if recovered_slots:
        result['state_updated'] = True
        result['unfinished'] = [row for row in result.get('unfinished', []) if not (row.get('stage') == 'project_registration' and row.get('slot') in recovered_slots)]
    return result

def _resolve_current_artifacts(package: str, slots: Iterable[str], *, package_root: str | Path | None=None, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    active = _registered_package(data, package)
    current_root = Path(package_root or active['root']).expanduser().resolve()
    if not current_root.is_dir():
        raise GateError(f'REDACTED_631{current_root}')
    try:
        from scripts.aheng_stage_contracts import resolve_current_artifacts as resolve_stage_artifacts
    except ImportError:
        from aheng_stage_contracts import resolve_current_artifacts as resolve_stage_artifacts
    original_root = str(active['root'])
    projects = copy.deepcopy(active.setdefault('evidence', {}).setdefault('jianying_projects', {}))
    result = resolve_stage_artifacts(current_root, slots, registered_projects=projects)
    resolved_projects = result.pop('registered_projects')
    changed = resolved_projects != projects or Path(original_root).resolve() != current_root
    with _state_write_lock(path):
        current_data = load_state(path)
        current_active = _registered_package(current_data, package)
        current_projects = current_active.setdefault('evidence', {}).setdefault('jianying_projects', {})
        if str(current_active.get('root', '')) != original_root or current_projects != projects:
            raise GateError('REDACTED_849')
        if changed:
            current_active['root'] = str(current_root)
            for slot, project in resolved_projects.items():
                previous = projects.get(slot, {})
                finish = current_active['evidence'].get('native_finishes', {}).get(slot)
                if isinstance(finish, dict) and finish.get('plan') == previous.get('plan') and (finish.get('project_path') == project.get('path')) and (finish.get('project_latest_modified') == project.get('latest_modified')):
                    finish['plan'] = dict(project['plan'])
            current_active['evidence']['jianying_projects'] = resolved_projects
            save_state(current_data, path)
    result['state_updated'] = changed
    return result

def carry_forward_native_finish_after_autosave(package: str, slot: str, previous_finish: dict[str, Any], *, path: str | Path | None=None, registered_project: dict[str, Any] | None=None) -> dict[str, Any]:
    data = load_state(path)
    active = _active(data, package)
    normalized_slot = slot.strip().upper()
    if registered_project is None:
        project = copy.deepcopy(_verified_registered_project(active, normalized_slot))
    else:
        project = copy.deepcopy(registered_project)
        current_project = active.get('evidence', {}).get('jianying_projects', {}).get(normalized_slot)
        if not isinstance(project, dict) or current_project != project:
            raise GateError('REDACTED_850')
    if not isinstance(previous_finish, dict):
        raise GateError('REDACTED_851')
    previous_current_finish = copy.deepcopy(active.get('evidence', {}).get('native_finishes', {}).get(normalized_slot))
    if previous_current_finish != previous_finish:
        raise GateError('REDACTED_852')
    if previous_finish.get('project_path') != project.get('path') or previous_finish.get('project_name') != project.get('name') or previous_finish.get('plan') != project.get('plan'):
        raise GateError('REDACTED_853')
    checks = previous_finish.get('checks')
    if not isinstance(checks, dict) or set(checks) != set(NATIVE_FINISH_CHECKS):
        raise GateError('REDACTED_854')
    rebound = dict(previous_finish)
    rebound['project_latest_modified'] = project.get('latest_modified')
    rebound['carried_forward_after_export_autosave_at'] = utc_now()
    with _state_write_lock(path):
        current_data = load_state(path)
        current = _active(current_data, package)
        current_evidence = current.setdefault('evidence', {})
        current_projects = current_evidence.get('jianying_projects', {})
        current_finishes = current_evidence.setdefault('native_finishes', {})
        if not isinstance(current_projects, dict) or current_projects.get(normalized_slot) != project or current_finishes.get(normalized_slot) != previous_current_finish:
            raise GateError('REDACTED_855')
        current_finishes[normalized_slot] = rebound
        save_state(current_data, path)
        return current_data

def _verified_native_finish(active: dict[str, Any], slot: str, *, verified_project: dict[str, Any] | None=None) -> dict[str, Any]:
    try:
        _pending_export_autosave(active, slot)
    except PendingJointNativeFinish as exc:
        raise NativeFinishRequired(f'{slot}REDACTED_856') from exc
    project = verified_project or _verified_registered_project(active, slot)
    finish = active.get('evidence', {}).get('native_finishes', {}).get(slot)
    if finish is None or (isinstance(finish, dict) and finish.get('operation_version') in {1, 2}):
        raise NativeFinishRequired(f'{slot}REDACTED_857')
    if not isinstance(finish, dict) or finish.get('operation_version') not in {3, 4, 5}:
        raise GateError(f'{slot}REDACTED_858')
    if not _native_finish_matches_project_identity(finish, project) or finish.get('project_latest_modified') != project.get('latest_modified'):
        raise NativeFinishRequired(f'{slot}REDACTED_859')
    checks = finish.get('checks', {})
    if set(checks) != set(NATIVE_FINISH_CHECKS) or checks.get('project_saved_and_reregistered') is not True:
        raise GateError(f'{slot}REDACTED_860')
    if checks.get('configured_native_color_controls_applied') is not True:
        raise GateError(f'{slot}REDACTED_861')
    plan_path = Path(str(project.get('plan', {}).get('path', '')))
    try:
        plan = json.loads(plan_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError(f'{slot}REDACTED_862') from exc
    has_tts = any((isinstance(segment, dict) and segment.get('mode') == 'tts' for segment in plan.get('audio_program', {}).get('segments', []))) or any((isinstance(node, dict) and isinstance(node.get('voice'), dict) and (node['voice'].get('mode') == 'tts') for node in plan.get('nodes', [])))
    has_original_voice = any((isinstance(segment, dict) and segment.get('mode') == 'original' for segment in plan.get('audio_program', {}).get('segments', []))) or any((isinstance(node, dict) and isinstance(node.get('voice'), dict) and (node['voice'].get('mode') == 'original') for node in plan.get('nodes', [])))
    if finish.get('operation_version') == 5:
        if finish.get('voice_controls_scope') != 'original_voice_nodes':
            raise GateError(f'{slot}REDACTED_863')
        controls_apply = has_original_voice
    else:
        if has_tts and (finish.get('operation_version') != 4 or finish.get('voice_controls_scope') != 'all_final_voice_nodes'):
            raise NativeFinishRequired(f'{slot}REDACTED_864')
        controls_apply = has_tts or has_original_voice
    if (finish.get('REDACTED_810') == 'applied') is not controls_apply:
        raise GateError(f'{slot}REDACTED_865')
    if any((checks.get(name) is not controls_apply for name in ORIGINAL_VOICE_NATIVE_FINISH_CHECKS)):
        raise GateError(f'{slot}REDACTED_866')
    return finish

def _file_predates_native_finish(path: Path, finish: dict[str, Any]) -> bool:
    same_session = finish.get('same_session_export')
    if isinstance(same_session, dict) and Path(str(same_session.get('path', ''))).expanduser().resolve() == path.expanduser().resolve() and _matches_file_state(path, same_session):
        return False
    finished_at = str(finish.get('at', '')).strip()
    if not finished_at:
        raise GateError('REDACTED_867')
    try:
        finished_timestamp = datetime.fromisoformat(finished_at).timestamp()
    except ValueError as exc:
        raise GateError('REDACTED_868') from exc
    return path.stat().st_mtime + 1 < finished_timestamp

def verified_committed_same_session_export(active: dict[str, Any], slot: str, *, verified_project: dict[str, Any] | None=None) -> Path | None:
    normalized_slot = str(slot).strip().upper()
    project = copy.deepcopy(verified_project) if isinstance(verified_project, dict) else _verified_registered_project(active, normalized_slot)
    registered = active.get('evidence', {}).get('jianying_projects', {}).get(normalized_slot)
    if not isinstance(registered, dict) or registered != project:
        raise GateError(f'{normalized_slot}REDACTED_869')
    transaction = project.get('transaction')
    if not isinstance(transaction, dict):
        raise GateError(f'{normalized_slot}REDACTED_870')
    transaction_dir = Path(str(transaction.get('path', ''))).expanduser().resolve()
    manifest_path = transaction_dir / 'manifest.json'
    if not manifest_path.is_file() or not _matches_file_state(manifest_path, {'bytes': transaction.get('manifest_bytes'), 'modified_ns': transaction.get('manifest_modified_ns')}):
        raise GateError(f'{normalized_slot}REDACTED_871')
    try:
        manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError(f'{normalized_slot}REDACTED_872') from exc
    if manifest.get('REDACTED_873') is True:
        return None
    if manifest.get('native_readback') is True:
        source_dir = Path(str(manifest.get('source_transaction_dir', ''))).expanduser().resolve()
        if source_dir.parent != transaction_dir.parent or source_dir.name >= transaction_dir.name or (not str(manifest.get('source_transaction_id', '')).strip()):
            raise GateError(f'{normalized_slot}REDACTED_874')
        source_manifest_path = source_dir / 'manifest.json'
        try:
            source_manifest = json.loads(source_manifest_path.read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise GateError(f'{normalized_slot}REDACTED_875') from exc
        if source_manifest.get('transaction_id') != manifest.get('source_transaction_id') or source_manifest.get('status') != 'committed' or source_manifest.get('external_edit') is not True or (source_manifest.get('draft_dir') != manifest.get('draft_dir')) or (manifest.get('before_tree') != source_manifest.get('after_tree')) or (manifest.get('before') != source_manifest.get('after')):
            raise GateError(f'{normalized_slot}REDACTED_876')
        source_project = copy.deepcopy(project)
        source_project['transaction'] = {'transaction_id': source_manifest.get('transaction_id'), 'path': str(source_dir), 'manifest_bytes': source_manifest_path.stat().st_size, 'manifest_modified_ns': source_manifest_path.stat().st_mtime_ns, 'committed_at': source_manifest.get('committed_at')}
        source_active = copy.deepcopy(active)
        source_active.setdefault('evidence', {}).setdefault('jianying_projects', {})[normalized_slot] = source_project
        source_active['evidence'].setdefault('native_finishes', {}).pop(normalized_slot, None)
        return verified_committed_same_session_export(source_active, normalized_slot, verified_project=source_project)
    if not is_export_autosave_transaction(manifest, normalized_slot) and manifest.get('REDACTED_877') is not True:
        return None
    if manifest.get('status') != 'committed' or manifest.get('external_edit') is not True or Path(str(manifest.get('draft_dir', ''))).expanduser().resolve() != Path(str(project.get('path', ''))).expanduser().resolve() or (str(manifest.get('transaction_id', '')).strip() != str(transaction.get('transaction_id', '')).strip()):
        raise GateError(f'{normalized_slot}REDACTED_878')
    visited = set()
    while manifest.get('REDACTED_877') is True:
        if transaction_dir in visited:
            raise GateError(f'{normalized_slot}REDACTED_879')
        visited.add(transaction_dir)
        source_dir = Path(str(manifest.get('source_transaction_dir', ''))).expanduser().resolve()
        if source_dir.parent != transaction_dir.parent or source_dir.name >= transaction_dir.name or manifest.get('label') != 'REDACTED_880' or (manifest.get('status') != 'committed') or (manifest.get('external_edit') is not True) or any((manifest.get('REDACTED_881', {}).get(key) is not True for key in ('registered_timeline_loaded_exactly', 'no_save_between_load_and_close', 'closed_timeline_matches_close_backup', 'canonical_draft_info_identity_unchanged', 'project_index_identity_unchanged', 'closed_stable_tree'))):
            raise GateError(f'{normalized_slot}REDACTED_882')
        source_manifest = json.loads((source_dir / 'manifest.json').read_text(encoding='utf-8-sig'))
        if source_manifest.get('status') != 'committed' or source_manifest.get('external_edit') is not True or source_manifest.get('transaction_id') != manifest.get('source_transaction_id') or (source_manifest.get('draft_dir') != manifest.get('draft_dir')) or (manifest.get('before_tree') != source_manifest.get('after_tree')) or (manifest.get('before') != source_manifest.get('after')) or ((source_dir / 'build_result.json').read_bytes() != (transaction_dir / 'build_result.json').read_bytes()):
            raise GateError(f'{normalized_slot}REDACTED_883')
        transaction_dir, manifest = (source_dir, source_manifest)
    if not is_export_autosave_transaction(manifest, normalized_slot):
        return None
    package_root = Path(str(active.get('root', ''))).expanduser().resolve()
    expected_output = (package_root / 'REDACTED_59' / 'REDACTED_60' / f"{active.get('name', '')}{normalized_slot}REDACTED_61").resolve()
    parameters_value = str(manifest.get('export_parameters_path', '')).strip()
    if not parameters_value:
        if not expected_output.exists():
            return None
        raise GateError(f'{normalized_slot}REDACTED_884')
    parameters_path = Path(parameters_value).expanduser().resolve()
    if not parameters_path.is_file():
        if not expected_output.exists():
            return None
        raise GateError(f'{normalized_slot}REDACTED_884')
    try:
        parameters = json.loads(parameters_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError(f'{normalized_slot}REDACTED_885') from exc
    submission = parameters.get('submission')
    title_readback = parameters.get('title_readback')
    if parameters.get('project') == project.get('name') and Path(str(parameters.get('expected_export', ''))).expanduser().resolve() == expected_output and isinstance(parameters.get('error'), str) and parameters.get('error', '').strip() and (submission is None) and (not expected_output.exists()):
        return None
    if parameters.get('project') != project.get('name') or Path(str(parameters.get('expected_export', ''))).expanduser().resolve() != expected_output or Path(str(parameters.get('committed_folder', ''))).expanduser().resolve() != expected_output.parent or (not isinstance(title_readback, dict)) or (title_readback.get('value') != expected_output.stem) or (not isinstance(submission, dict)) or (submission.get('submitted') is not True):
        raise GateError(f'{normalized_slot}REDACTED_886')
    same_session = submission.get('same_editor_session_as_native_finish')
    if same_session is False:
        return None
    if same_session is not True:
        raise GateError(f'{normalized_slot}REDACTED_887')
    if not expected_output.is_file() or expected_output.stat().st_size <= 0:
        return None
    submitted_at = str(submission.get('submitted_at', '')).strip()
    committed_at = str(manifest.get('committed_at', '')).strip()
    try:
        submitted_timestamp = datetime.fromisoformat(submitted_at).timestamp()
        committed_timestamp = datetime.fromisoformat(committed_at).timestamp()
    except ValueError as exc:
        raise GateError(f'{normalized_slot}REDACTED_888') from exc
    output_timestamp = expected_output.stat().st_mtime
    if committed_timestamp < submitted_timestamp or output_timestamp > committed_timestamp + 1:
        raise GateError(f'{normalized_slot}REDACTED_889')
    finish = active.get('evidence', {}).get('native_finishes', {}).get(normalized_slot)
    if isinstance(finish, dict) and finish.get('same_session_export') is not None:
        if finish.get('project_path') != project.get('path') and finish.get('project_name') != project.get('name'):
            finish = None
        else:
            finish = _verified_native_finish(active, normalized_slot, verified_project=project)
    else:
        finish = None
    if finish is not None:
        identity = finish['same_session_export']
        if not isinstance(identity, dict) or Path(str(identity.get('path', ''))).expanduser().resolve() != expected_output or (not _matches_file_state(expected_output, identity)):
            raise GateError(f'{normalized_slot}REDACTED_890')
        try:
            finished_timestamp = datetime.fromisoformat(str(finish.get('at', ''))).timestamp()
        except ValueError as exc:
            raise GateError(f'{normalized_slot}REDACTED_891') from exc
        if finished_timestamp + 1 >= committed_timestamp:
            return expected_output
    staging_recovery = parameters.get('REDACTED_892')
    if staging_recovery is not None:
        source_identity = staging_recovery.get('source') if isinstance(staging_recovery, dict) else None
        if not isinstance(staging_recovery, dict) or staging_recovery.get('placement') != 'completed' or Path(str(staging_recovery.get('expected_export', ''))).expanduser().resolve() != expected_output or (Path(str(staging_recovery.get('transaction', ''))).expanduser().resolve() != transaction_dir) or (Path(str(staging_recovery.get('parameters_path', ''))).expanduser().resolve() != parameters_path) or (not isinstance(source_identity, dict)):
            raise GateError(f'{normalized_slot}REDACTED_893')
        if not _matches_file_state(expected_output, source_identity):
            raise GateError(f'{normalized_slot}REDACTED_894')
        return expected_output
    if output_timestamp + 1 < submitted_timestamp:
        saved = parameters.get('native_finish_saved_evidence')
        saved_path = Path(str(saved.get('path', ''))).expanduser().resolve() if isinstance(saved, dict) else Path()
        action_path = parameters_path.parent / 'export_open_action.json'
        queue_path = next((candidate for candidate in (parameters_path.parent / 'export_queue_proof.png', parameters_path.parent / 'export_queue_prompt.png') if candidate.is_file()), parameters_path.parent / 'export_queue_proof.png')
        try:
            action = json.loads(action_path.read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError, json.JSONDecodeError):
            action = None
        saved_identity_matches = isinstance(saved, dict) and saved_path.is_file() and _matches_file_state(saved_path, saved)
        recorded_saved_ns = int(saved.get('modified_ns', 0) or 0) if isinstance(saved, dict) else 0
        expected_legacy_saved_path = (package_root / 'QA' / 'REDACTED_827' / normalized_slot / 'native-finish-saved.png').resolve()
        saved_superseded_in_same_transaction = isinstance(saved, dict) and saved_path.is_file() and (saved_path == expected_legacy_saved_path) and (recorded_saved_ns > 0) and action_path.is_file() and queue_path.is_file() and (recorded_saved_ns <= action_path.stat().st_mtime_ns + 1000000000) and (saved_path.stat().st_mtime_ns > queue_path.stat().st_mtime_ns) and (saved_path.stat().st_mtime_ns > recorded_saved_ns) and (saved_path.stat().st_mtime <= committed_timestamp + 1)
        early_same_session = isinstance(saved, dict) and saved_path.is_file() and (saved_identity_matches or saved_superseded_in_same_transaction) and isinstance(action, dict) and (action.get('project') == project.get('name')) and (action.get('clicked') is True) and (action.get('settings_bound') is True) and (int(action.get('editor_hwnd', 0) or 0) > 0) and queue_path.is_file() and (saved_superseded_in_same_transaction or saved_path.stat().st_mtime <= action_path.stat().st_mtime + 1) and (action_path.stat().st_mtime <= output_timestamp + 1) and (output_timestamp <= queue_path.stat().st_mtime + 1) and (queue_path.stat().st_mtime + 1 >= submitted_timestamp) and (queue_path.stat().st_mtime <= committed_timestamp + 1)
        if not early_same_session:
            raise GateError(f'{normalized_slot}REDACTED_889')
    return expected_output

def reconcile_committed_same_session_exports(package: str, slots: Iterable[str], *, path: str | Path | None=None) -> dict[str, Any]:
    changed: list[str] = []
    for value in slots:
        slot = str(value).strip().upper()
        active = _active(load_state(path), package)
        project = _verified_registered_project(active, slot)
        finish = _verified_native_finish(active, slot, verified_project=project)
        output = verified_committed_same_session_export(active, slot, verified_project=project)
        if output is None:
            continue
        existing = finish.get('same_session_export')
        if isinstance(existing, dict) and Path(str(existing.get('path', ''))).expanduser().resolve() == output and _matches_file_state(output, existing):
            continue
        record_native_finish(package, slot, dict(finish['checks']), str(finish.get('note', '')), no_original_voice=finish.get('REDACTED_810') in {'REDACTED_895', 'REDACTED_811'}, path=path, same_session_export=output)
        changed.append(slot)
    return {'changed_slots': changed}

def _file_predates_registered_project(path: Path, project: dict[str, Any]) -> bool:
    transaction = project.get('transaction')
    if not isinstance(transaction, dict):
        raise GateError('REDACTED_896')
    transaction_dir = Path(str(transaction.get('path', ''))).expanduser().resolve()
    manifest_path = transaction_dir / 'manifest.json'
    if not manifest_path.is_file() or not _matches_file_state(manifest_path, {'path': str(manifest_path), 'bytes': transaction.get('manifest_bytes'), 'modified_ns': transaction.get('manifest_modified_ns')}):
        raise GateError('REDACTED_897')
    try:
        manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError('REDACTED_898') from exc
    committed_at = str(manifest.get('committed_at', '')).strip()
    if manifest.get('status') != 'committed' or Path(str(manifest.get('draft_dir', ''))).expanduser().resolve() != Path(str(project.get('path', ''))).expanduser().resolve() or (not committed_at):
        raise GateError('REDACTED_899')
    try:
        committed_timestamp = datetime.fromisoformat(committed_at).timestamp()
    except ValueError as exc:
        raise GateError('REDACTED_900') from exc
    return path.stat().st_mtime + 1 < committed_timestamp

def _export_contract(active: dict[str, Any], video_name: str) -> tuple[str, bool]:
    package_name = str(active.get('name', '')).strip()
    root_name = Path(str(active.get('root', ''))).name
    if 'REDACTED_901' in package_name or 'REDACTED_901' in root_name:
        brand_name = package_name.split('REDACTED_901', 1)[0].strip()
        match = re.fullmatch(f'{re.escape(brand_name)}({JIANYYING_SLOT_PATTERN}REDACTED_902', video_name)
        if match is None:
            raise GateError(f'REDACTED_903{video_name}')
        return (match.group(1), False)
    if not re.fullmatch(f'{re.escape(package_name)}{JIANYYING_SLOT_PATTERN}REDACTED_76', video_name):
        raise GateError(f'REDACTED_904{video_name}')
    slot = Path(video_name).stem[len(package_name):].strip().upper()
    if re.fullmatch(JIANYYING_SLOT_PATTERN, slot) is None:
        raise GateError(f'REDACTED_905{video_name}')
    return (slot, True)

def _require_portrait_three_four_cover(path: Path) -> tuple[int, int]:
    try:
        with Image.open(path) as image:
            width, height = image.size
    except (OSError, UnidentifiedImageError) as exc:
        raise GateError(f'REDACTED_906{path}: {exc}') from exc
    if width <= 0 or height <= 0 or width * 4 != height * 3:
        raise GateError(f'REDACTED_907{width}:{height}: {path}')
    return (width, height)

def _verify_imagegen_cover_receipt(cover: Path, project: dict[str, Any]) -> dict[str, Any]:
    receipt_path = cover.parents[2] / 'QA' / 'REDACTED_908' / (cover.name + '.imagegen.json')
    try:
        receipt = json.loads(receipt_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError(f'REDACTED_909{receipt_path}') from exc
    if receipt.get('cover_mode') in {'eyewear_product_v1', 'observed_subject_v1'}:
        try:
            from scripts.aheng_product_cover import validate
        except ImportError:
            from aheng_product_cover import validate
        plan = json.loads(Path(project['plan']['path']).read_text(encoding='utf-8-sig'))
        validate(cover.parents[2], plan['package']['slot'], plan['packaging']['cover'])
        if Path(receipt['output']['path']).resolve() != cover.resolve():
            raise GateError('REDACTED_910')
        return {'path': str(receipt_path), **_file_state(receipt_path)}
    if receipt.get('tool') == 'user_selected_image':
        try:
            from scripts.aheng_cover import validate_selected_cover
        except ImportError:
            from aheng_cover import validate_selected_cover
        plan_path = Path(str(project.get('plan', {}).get('path', ''))).resolve()
        plan = json.loads(plan_path.read_text(encoding='utf-8-sig'))
        slot = str(plan.get('package', {}).get('slot', ''))
        validate_selected_cover(cover.parents[2], slot, plan.get('packaging', {}).get('cover', {}))
        if Path(receipt['output']['path']).resolve() != cover.resolve():
            raise GateError('REDACTED_911')
        return {'path': str(receipt_path), **_file_state(receipt_path)}
    if receipt.get('schema_version') not in {2, 3, 4} or receipt.get('tool') != 'image_gen' or receipt.get('series_id') != 'REDACTED_912':
        raise GateError('REDACTED_913')
    output = receipt.get('output')
    if not isinstance(output, dict) or Path(str(output.get('path', ''))).resolve() != cover:
        raise GateError('REDACTED_914')
    if not _matches_file_state(cover, output):
        raise GateError('REDACTED_915')
    inputs = receipt.get('inputs')
    if not isinstance(inputs, list):
        raise GateError('REDACTED_916')
    role_aliases = {'person_frame': 'person', 'food_frame': 'food', 'food_reference_board': 'food'}
    roles = {role_aliases.get(str(item.get('role', '')), str(item.get('role', ''))) for item in inputs if isinstance(item, dict)}
    if not {'layout_reference', 'person', 'food'}.issubset(roles):
        raise GateError('REDACTED_917')
    for item in inputs:
        if not isinstance(item, dict):
            raise GateError('REDACTED_918')
        input_path = Path(str(item.get('path', ''))).expanduser().resolve()
        if not input_path.is_file() or not _matches_file_state(input_path, item):
            raise GateError(f'REDACTED_919{input_path}')
    source_reference_inputs = receipt.get('source_reference_inputs', inputs)
    if not isinstance(source_reference_inputs, list):
        raise GateError('REDACTED_920')
    for item in source_reference_inputs:
        if not isinstance(item, dict):
            raise GateError('REDACTED_921')
        input_path = Path(str(item.get('path', ''))).expanduser().resolve()
        if not input_path.is_file() or not _matches_file_state(input_path, item):
            raise GateError(f'REDACTED_922{input_path}')
    transport = receipt.get('imagegen_transport', {'mode': 'direct'})
    if not isinstance(transport, dict):
        raise GateError('REDACTED_923')
    transport_mode = str(transport.get('mode', 'direct'))
    if transport_mode == 'food_reference_board':
        food_sources = [row for row in source_reference_inputs if isinstance(row, dict) and row.get('role') == 'food_frame']
        board_input = next((row for row in inputs if isinstance(row, dict) and row.get('role') == 'food_reference_board'), None)
        if transport.get('source_inputs') != food_sources:
            raise GateError('REDACTED_924')
        if not isinstance(board_input, dict) or transport.get('output') != {key: board_input.get(key) for key in ('path', 'name', 'bytes', 'modified_ns')}:
            raise GateError('REDACTED_925')
        if len(inputs) > int(transport.get('max_referenced_images', 0)):
            raise GateError('REDACTED_926')
    elif transport_mode == 'direct':
        if inputs != source_reference_inputs:
            raise GateError('REDACTED_927')
    else:
        raise GateError(f'REDACTED_928{transport_mode}')
    contract_inputs = receipt.get('contract_inputs', [])
    if not isinstance(contract_inputs, list) or not any((isinstance(item, dict) and item.get('role') == 'series_template' for item in contract_inputs)):
        raise GateError('REDACTED_929')
    for item in contract_inputs:
        if not isinstance(item, dict):
            raise GateError('REDACTED_930')
        input_path = Path(str(item.get('path', ''))).expanduser().resolve()
        if not input_path.is_file() or not _matches_file_state(input_path, item):
            raise GateError(f'REDACTED_931{input_path}')
    selection_references = receipt.get('selection_references', [])
    if not isinstance(selection_references, list) or not any((isinstance(item, dict) and item.get('role') == 'store_identity' for item in selection_references)):
        raise GateError('REDACTED_932')
    for item in selection_references:
        if not isinstance(item, dict):
            raise GateError('REDACTED_933')
        input_path = Path(str(item.get('path', ''))).expanduser().resolve()
        if not input_path.is_file() or not _matches_file_state(input_path, item):
            raise GateError(f'REDACTED_934{input_path}')
    source_candidates = receipt.get('source_candidates')
    if not isinstance(source_candidates, dict):
        raise GateError('REDACTED_935')
    try:
        from scripts.aheng_cover import validate_imagegen_collage_review, CoverError
    except ImportError:
        from aheng_cover import validate_imagegen_collage_review, CoverError
    try:
        validate_imagegen_collage_review(receipt)
    except CoverError as exc:
        raise GateError(str(exc)) from exc
    plan_path = Path(str(project.get('plan', {}).get('path', ''))).resolve()
    try:
        plan = json.loads(plan_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError(f'REDACTED_936{plan_path}') from exc
    try:
        from scripts.aheng_cover import validate_cover_person
    except ImportError:
        from aheng_cover import validate_cover_person
    try:
        validate_cover_person(cover.parents[2], str(plan.get('package', {}).get('slot', '')), receipt)
    except CoverError as exc:
        raise GateError(str(exc)) from exc
    expected_layout = plan.get('packaging', {}).get('cover', {}).get('layout_reference')
    expected_cover = plan.get('packaging', {}).get('cover', {})
    recorded_layout = next((item for item in inputs if isinstance(item, dict) and item.get('role') == 'layout_reference'), None)
    if not isinstance(expected_layout, dict) or not isinstance(recorded_layout, dict):
        raise GateError('REDACTED_937')
    if any((recorded_layout.get(key) != expected_layout.get(key) for key in ('path', 'bytes', 'modified_ns'))):
        raise GateError('REDACTED_938')
    expected_series = expected_cover.get('series_template')
    recorded_series = next((item for item in contract_inputs if isinstance(item, dict) and item.get('role') == 'series_template'), None)
    if not isinstance(expected_series, dict) or not isinstance(recorded_series, dict):
        raise GateError('REDACTED_939')
    if any((recorded_series.get(key) != expected_series.get(key) for key in ('path', 'bytes', 'modified_ns'))):
        raise GateError('REDACTED_940')
    if receipt.get('template_text') != expected_cover.get('template_text'):
        raise GateError('REDACTED_941')
    expected_prompt = expected_cover.get('generation_scope')
    if receipt.get('schema_version') in {3, 4}:
        try:
            from scripts.aheng_cover import imagegen_cover_prompt, validate_cover_food_inputs
        except ImportError:
            from aheng_cover import imagegen_cover_prompt, validate_cover_food_inputs
        try:
            food_references = source_candidates.get('food_references', [])
            foods = validate_cover_food_inputs(str(source_candidates.get('food_mode', '')), [str(row.get('path', '')) for row in food_references] if food_references else source_candidates.get('food'))
        except CoverError as exc:
            raise GateError(str(exc)) from exc
        recorded_reference_inputs = source_reference_inputs if receipt.get('schema_version') == 4 else inputs
        ordered_roles = [role_aliases.get(str(item.get('role', '')), str(item.get('role', ''))) for item in recorded_reference_inputs]
        if ordered_roles != ['layout_reference', 'person', *['food'] * len(foods)]:
            raise GateError('REDACTED_942')
        expected_prompt = imagegen_cover_prompt(str(expected_prompt), str(expected_cover['template_text']['store_label']), len(foods), transport_mode=transport_mode, person_role=receipt.get('generation_person_role'))
    if receipt.get('generation_prompt') != expected_prompt:
        raise GateError('REDACTED_943')
    expected_reference_images = expected_cover.get('reference_images')
    if isinstance(expected_reference_images, list):
        expected_inputs = [item for item in expected_reference_images if isinstance(item, dict) and item.get('role') in {'person', 'food', 'store_identity'}]
        recorded_inputs = [item for item in source_reference_inputs if isinstance(item, dict) and item.get('role') in {'person', 'food', 'store_identity'}]
        if not recorded_inputs:
            recorded_inputs = [{**item, 'role': {'person_frame': 'person', 'food_frame': 'food'}.get(str(item.get('role', '')), str(item.get('role', '')))} for item in source_reference_inputs if isinstance(item, dict) and item.get('role') in {'person_frame', 'food_frame'}]
        state_keys = ('role', 'path', 'name', 'bytes', 'modified_ns')
        expected_states = sorted((tuple((item.get(key) for key in state_keys)) for item in expected_inputs))
        recorded_states = sorted((tuple((item.get(key) for key in state_keys)) for item in recorded_inputs))
        if expected_states != recorded_states:
            raise GateError('REDACTED_944')
    return {'path': str(receipt_path), **_file_state(receipt_path)}

def _completed_bgm_cover(active: dict[str, Any], slot: str, project: dict[str, Any], cover: Path) -> dict[str, Any] | None:
    try:
        from scripts.aheng_stage_contracts import is_bgm_refresh_operation, assert_bgm_refresh_plan
    except ImportError:
        from aheng_stage_contracts import is_bgm_refresh_operation, assert_bgm_refresh_plan
    if not is_bgm_refresh_operation(active.get('current_operation', {}), [slot]):
        return None
    root = Path(active['root']).resolve()
    plan_path = root / 'REDACTED_144' / f'{slot}REDACTED_145'
    identity = {'path': str(plan_path), **_file_state(plan_path)}
    registered = active.get('evidence', {}).get('jianying_projects', {}).get(slot, {})
    if project.get('plan') != identity or registered.get('plan') != identity:
        raise GateError('REDACTED_945')
    plan = assert_bgm_refresh_plan(root, slot)
    if Path(str(plan.get('packaging', {}).get('cover', {}).get('output_path', ''))).resolve() != cover:
        raise GateError('REDACTED_946')
    evidence = active.get('evidence', {})
    retired = [row for batch in evidence.get('retired_exports', []) for row in batch.get('files', [])]
    deliveries = list(evidence.get('exports', {}).values()) + [row['export'] for row in retired if isinstance(row.get('export'), dict)]
    receipt_path = root / 'QA' / 'REDACTED_908' / (cover.name + '.imagegen.json')
    for delivery in deliveries:
        previous = delivery.get('cover', {})
        prior_receipt = previous.get('REDACTED_947', {})
        if previous.get('path') != str(cover) or prior_receipt.get('path') != str(receipt_path) or any((previous.get(key) != value for key, value in _file_state(cover).items())) or (not receipt_path.is_file()) or any((prior_receipt.get(key) != value for key, value in _file_state(receipt_path).items())):
            continue
        source_slot = str(delivery.get('jianying_project', {}).get('slot', ''))
        if source_slot != slot:
            manifest = root / 'REDACTED_120' / 'current-covers.json'
            if not manifest.is_file():
                continue
            selection = json.loads(manifest.read_text(encoding='utf-8-sig')).get('slots', {}).get(slot, {})
            reused_path = Path(str(selection.get('REDACTED_948', '')))
            if selection.get('cover') != str(cover) or not reused_path.is_file():
                continue
            reused = json.loads(reused_path.read_text(encoding='utf-8-sig'))
            if reused.get('reused_from_slot') != source_slot or reused.get('REDACTED_949') != str(receipt_path):
                continue
            original = json.loads(receipt_path.read_text(encoding='utf-8-sig'))
            if {key: value for key, value in reused.items() if key not in {'reused_from_slot', 'REDACTED_949'}} != original:
                continue
            if not any((row.get('slot') == slot and int(row.get('modified_ns', 0)) >= reused_path.stat().st_mtime_ns and Path(str(row.get('to', ''))).is_file() and _matches_file_state(Path(row['to']), row) for row in retired)):
                continue
        return {'REDACTED_948': copy.deepcopy(prior_receipt), 'source_slot': source_slot, 'validation_scope': 'unchanged_delivered_cover', 'current_person_review_performed': False}
    return None

def verified_export_cover(active: dict[str, Any], slot: str, project: dict[str, Any], *, defer_cover: bool=False) -> dict[str, Any] | None:
    package_root = Path(active['root']).resolve()
    try:
        plan = json.loads(Path(str(project['plan']['path'])).read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError) as exc:
        raise GateError(f'REDACTED_950{slot}REDACTED_951') from exc
    spec = plan.get('packaging', {}).get('cover', {})
    if spec.get('mode') == 'standalone_asset':
        if defer_cover:
            return None
        try:
            from scripts.aheng_cover import generate_covers
        except ImportError:
            from aheng_cover import generate_covers
        work = generate_covers(package_root, active['name'], [slot])
        current = work.get('covers', {}).get(slot)
        if current is None:
            return None
        cover = Path(current['output_path'])
        width, height = _require_portrait_three_four_cover(cover)
        return {'path': str(cover), **_file_state(cover), 'modified_at': datetime.fromtimestamp(cover.stat().st_mtime).astimezone().isoformat(timespec='seconds'), 'width': width, 'height': height, 'REDACTED_947': {'path': current['REDACTED_952'], **_file_state(Path(current['REDACTED_952']))}}
    _, required = _export_contract(active, f"{active['name']}{slot}REDACTED_61")
    if spec.get('enabled') is False:
        try:
            from scripts.aheng_cover import validate_cover_omission
        except ImportError:
            from aheng_cover import validate_cover_omission
        validate_cover_omission(package_root, slot, spec)
        required = False
    value = str(spec.get('output_path') or '').strip()
    cover = Path(value).expanduser().resolve() if value else None
    if required and cover is None:
        raise GateError(f'REDACTED_545{slot}REDACTED_953')
    if cover is not None and cover.parent != (package_root / 'REDACTED_59' / 'REDACTED_71').resolve():
        raise GateError(f'REDACTED_954{cover}')
    if defer_cover and required:
        return None
    if cover is None or not cover.is_file():
        if required:
            raise GateError(f'REDACTED_545{slot}REDACTED_955{cover}')
        return None
    width, height = _require_portrait_three_four_cover(cover)
    inherited = _completed_bgm_cover(active, slot, project, cover) if required else None
    receipt = (inherited['REDACTED_948'] if inherited else _verify_imagegen_cover_receipt(cover, project)) if required else None
    result = {'path': str(cover), **_file_state(cover), 'modified_at': datetime.fromtimestamp(cover.stat().st_mtime).astimezone().isoformat(timespec='seconds'), 'width': width, 'height': height}
    if receipt is not None:
        result['REDACTED_947'] = receipt
    if inherited is not None:
        result['review_reuse'] = {key: value for key, value in inherited.items() if key != 'REDACTED_948'}
    return result

def record_exports(package: str, files: Iterable[str | Path], *, defer_cover: bool=False, user_quote: str='', source: str='', path: str | Path | None=None, stages_already_resolved: bool=False) -> dict[str, Any]:
    if defer_cover and (not user_quote.strip() or not source.strip()):
        raise GateError('REDACTED_956')
    requested_files = [Path(os.path.abspath(os.fspath(Path(value).expanduser()))) for value in files]
    if not requested_files:
        raise GateError('REDACTED_957')
    data = load_state(path)
    active = _registered_package(data, package)
    if active['stage'] not in {'editing', 'exported'}:
        raise GateError(f"REDACTED_958{active['stage']}REDACTED_959")
    package_root = Path(active['root']).resolve()
    final_root = package_root / 'REDACTED_59'
    video_root = Path(os.path.abspath(os.fspath(final_root / 'REDACTED_60')))
    resolved_video_root = video_root.resolve()
    expected_slots = _expected_output_slots(active)
    requested: list[tuple[str, Path]] = []
    for video in requested_files:
        if video.suffix.casefold() != 'REDACTED_61' or not video.is_file():
            raise GateError(f'REDACTED_960{video}')
        if video.parent != video_root or video.resolve().parent != resolved_video_root:
            raise GateError(f'REDACTED_961{video_root}')
        slot, _ = _export_contract(active, video.name)
        if slot not in expected_slots:
            raise GateError(f"REDACTED_962{slot}REDACTED_963{', '.join(sorted(expected_slots))}")
        requested.append((slot, video))
    if len({slot for slot, _video in requested}) != len(requested):
        raise GateError('REDACTED_964')
    if not stages_already_resolved:
        resolution = resolve_current_artifacts(package, [slot for slot, _video in requested], package_root=package_root, path=path)
        export_gaps = [row for row in resolution.get('unfinished', []) if isinstance(row, dict) and row.get('stage') in {'execution', 'project_registration'} and (row.get('slot') in {slot for slot, _video in requested})]
        if export_gaps:
            raise GateError('REDACTED_965' + json.dumps(export_gaps, ensure_ascii=False))
        data = load_state(path)
        active = _registered_package(data, package)
        if Path(str(active.get('root', ''))).expanduser().resolve() != package_root:
            raise GateError('REDACTED_966')
        if active.get('stage') not in {'editing', 'exported'}:
            raise GateError(f"REDACTED_958{active.get('stage')}REDACTED_959")
        expected_slots = _expected_output_slots(active)
        disallowed = {slot for slot, _video in requested} - expected_slots
        if disallowed:
            raise GateError('REDACTED_967' + ', '.join(sorted(disallowed)))
    opened_at_value = str(active['opened_at'])
    opened_at = datetime.fromisoformat(opened_at_value).timestamp()
    evidence = active.setdefault('evidence', {})
    exports_snapshot = copy.deepcopy(evidence.setdefault('exports', {}))
    projects_snapshot = copy.deepcopy(evidence.get('jianying_projects', {}))
    finishes_snapshot = copy.deepcopy(evidence.get('native_finishes', {}))
    prepared: list[tuple[str, dict[str, Any]]] = []
    for slot, video in requested:
        project = _verified_registered_project(active, slot)
        native_finish = _verified_native_finish(active, slot, verified_project=project)
        if video.stat().st_mtime + 1 < opened_at:
            raise GateError(f'REDACTED_968{video}')
        same_session_output = verified_committed_same_session_export(active, slot, verified_project=project)
        if _file_predates_native_finish(video, native_finish) and (same_session_output is None or same_session_output.expanduser().resolve() != video.expanduser().resolve()):
            raise GateError(f'REDACTED_969{video}')
        cover = verified_export_cover(active, slot, project, defer_cover=defer_cover)
        export = {'path': str(video), **_file_state(video), 'modified_at': datetime.fromtimestamp(video.stat().st_mtime).astimezone().isoformat(timespec='seconds'), 'jianying_project': {'slot': slot, 'path': project['path'], 'name': project['name'], 'artifacts': project['artifacts']}}
        if cover is not None:
            export['cover'] = cover
        prepared.append((video.name, export))
    with _state_write_lock(path):
        current_data = load_state(path)
        current = _registered_package(current_data, package)
        current_evidence = current.setdefault('evidence', {})
        if current.get('stage') not in {'editing', 'exported'} or str(current.get('opened_at', '')) != opened_at_value or Path(str(current.get('root', ''))).expanduser().resolve() != package_root or (_expected_output_slots(current) != expected_slots) or (current_evidence.get('exports', {}) != exports_snapshot) or (current_evidence.get('jianying_projects', {}) != projects_snapshot) or (current_evidence.get('native_finishes', {}) != finishes_snapshot):
            raise GateError('REDACTED_970')
        exports = current_evidence.setdefault('exports', {})
        for video_name, export in prepared:
            exports[video_name] = export
        actual_slots = _registered_export_slots(exports)
        unexpected_slots = actual_slots - expected_slots
        if unexpected_slots:
            raise GateError('REDACTED_971' + ', '.join(sorted(unexpected_slots)))
        if actual_slots == expected_slots:
            current['stage'] = 'exported'
        save_state(current_data, path)
        return current_data

@_serialized_state_write
def refresh_export_covers(package: str, slots: Iterable[str], user_quote: str='', source: str='', *, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    record = _registered_package(data, package)
    stage = str(record.get('stage', ''))
    if stage not in {'exported', 'technical_qa_passed', 'visual_qa_passed', 'user_accepted'}:
        raise GateError('REDACTED_972')
    if stage == 'user_accepted' and (not user_quote.strip() or not source.strip()):
        raise GateError('REDACTED_973')
    requested_slots = {str(slot).strip().upper() for slot in slots}
    expected_slots = _expected_output_slots(record)
    if not requested_slots or not requested_slots <= expected_slots:
        raise GateError(f'REDACTED_974{sorted(requested_slots)}REDACTED_975{sorted(expected_slots)}')
    package_root = Path(str(record['root'])).expanduser().resolve()
    video_root = package_root / 'REDACTED_59' / 'REDACTED_60'
    cover_root = package_root / 'REDACTED_59' / 'REDACTED_71'
    exports = record.get('evidence', {}).get('exports', {})
    if not isinstance(exports, dict) or not exports:
        raise GateError('REDACTED_976')
    for slot in sorted(requested_slots):
        matches = []
        for video_name, export in exports.items():
            if not isinstance(export, dict):
                continue
            registered_slot = _registered_export_slot(video_name, export)
            if registered_slot == slot:
                matches.append((video_name, export))
        if len(matches) != 1:
            raise GateError(f'REDACTED_545{slot}REDACTED_977')
        video_name, export = matches[0]
        video = Path(str(export.get('path', ''))).expanduser().resolve()
        if video.parent != video_root.resolve() or not _matches_file_state(video, export):
            raise GateError(f'REDACTED_545{slot}REDACTED_978{video}')
        delivered = preserved_delivery_by_slot(record, [slot]).get(slot, {})
        frozen_delivery = delivered.get('historical_technical_qa_passed') is True and delivered.get('resume_from') is None
        project = record['evidence']['jianying_projects'][slot] if frozen_delivery else _verified_registered_project(record, slot)
        plan = json.loads(Path(project['plan']['path']).read_text(encoding='utf-8-sig'))
        if plan.get('packaging', {}).get('cover', {}).get('mode') == 'standalone_asset':
            current_cover = verified_export_cover(record, slot, project)
            if current_cover is None:
                raise GateError(f'REDACTED_545{slot}REDACTED_979')
            export['cover'] = current_cover
            export.pop('cover_deferred', None)
            continue
        if frozen_delivery:
            project = _verified_registered_project(record, slot)
        cover_candidates = [cover_root / (Path(video_name).stem + suffix) for suffix in ('REDACTED_980', 'REDACTED_981', 'REDACTED_982', 'REDACTED_83', 'REDACTED_81', 'REDACTED_82')]
        covers = [cover for cover in cover_candidates if cover.is_file()]
        if len(covers) != 1:
            raise GateError(f'REDACTED_545{slot}REDACTED_983')
        cover = covers[0]
        width, height = _require_portrait_three_four_cover(cover)
        project = _verified_registered_project(record, slot)
        cover_generation = _verify_imagegen_cover_receipt(cover, project)
        export['cover'] = {'path': str(cover), **_file_state(cover), 'modified_at': datetime.fromtimestamp(cover.stat().st_mtime).astimezone().isoformat(timespec='seconds'), 'width': width, 'height': height, 'REDACTED_947': cover_generation}
        export.pop('cover_deferred', None)
    if stage == 'user_accepted':
        record.setdefault('evidence', {})['accepted_cover_refresh_authorization'] = {'user_quote': user_quote.strip(), 'source': source.strip(), 'slots': sorted(requested_slots, key=_slot_sort_key), 'at': utc_now()}
    save_state(data, path)
    return data

def _complete_registered_technical_qa(record: dict[str, Any]) -> bool:
    evidence = record.get('evidence', {})
    exports = evidence.get('exports', {})
    if _registered_export_slots(exports) != _expected_output_slots(record):
        return False
    receipts = {str(Path(row.get('path', '')).resolve()): row for row in evidence.get('technical_qa', []) if isinstance(row, dict)}
    for name, item in exports.items():
        video = Path(item['path'])
        receipt = receipts.get(str(video.resolve()))
        if not receipt or not _matches_file_state(video, receipt) or (not _matches_file_state(video, item)):
            return False
        project = item.get('jianying_project', {})
        registered = evidence.get('jianying_projects', {}).get(_registered_export_slot(name, item), {})
        if not project or any((project.get(key) != registered.get(key) for key in ('path', 'name', 'artifacts'))):
            return False
        states = [*project.get('artifacts', {}).values(), registered.get('plan', {})]
        if item.get('cover'):
            states.append(item['cover'])
        if any((not state.get('path') or not _matches_file_state(Path(state['path']), state) for state in states)):
            return False
    return True

def record_technical_qa(package: str, *, path: str | Path | None=None, slots: Iterable[str] | None=None, plans_already_resolved: bool=False, precomputed_results: dict[str, dict[str, Any]] | None=None) -> dict[str, Any]:
    data = load_state(path)
    active = _registered_package(data, package)
    initial_stage = active['stage']
    if initial_stage not in {'exported', 'technical_qa_passed', 'visual_qa_passed', 'user_accepted', 'cloud_verified', 'archived'}:
        raise GateError('REDACTED_984')
    try:
        from scripts.aheng_execution import validate_plans
        from scripts.technical_qa_cache import cache_path, load_current, layout_review_manifest, render_from_current_receipt, run_and_cache
    except ModuleNotFoundError:
        from aheng_execution import validate_plans
        from technical_qa_cache import cache_path, load_current, layout_review_manifest, render_from_current_receipt, run_and_cache
    package_root = Path(str(active['root'])).expanduser().resolve()
    exports = copy.deepcopy(active.get('evidence', {}).get('exports', {}))
    if not isinstance(exports, dict):
        raise GateError('REDACTED_985')
    expected_slots = _expected_output_slots(active)
    actual_slots = _registered_export_slots(exports)
    requested = expected_slots if slots is None else {str(slot).strip().upper() for slot in slots}
    if not requested or requested - expected_slots:
        raise GateError('REDACTED_986')
    if slots is None and actual_slots != expected_slots or requested - actual_slots:
        raise GateError(f'REDACTED_987{sorted(actual_slots)}REDACTED_975{sorted(expected_slots)}')
    if not plans_already_resolved:
        try:
            validate_plans(package_root, str(active['name']), sorted(requested, key=_slot_sort_key))
        except Exception as exc:
            raise GateError(f'REDACTED_988{exc}') from exc
    supplied = {str(slot).strip().upper(): receipt for slot, receipt in (precomputed_results or {}).items()}
    unknown_supplied = set(supplied) - requested
    if unknown_supplied:
        raise GateError(f'REDACTED_989{sorted(unknown_supplied)}')
    selected_exports = {name: row for name, row in exports.items() if _registered_export_slot(name, row) in requested}
    render_results: list[dict[str, Any]] = []
    for video_name, item in sorted(selected_exports.items(), key=lambda row: _slot_sort_key(_registered_export_slot(row[0], row[1]))):
        video = Path(item['path'])
        if not _matches_file_state(video, item):
            raise GateError(f'REDACTED_990{video}')
        cover_state = item.get('cover')
        cover = None
        if isinstance(cover_state, dict):
            cover = Path(str(cover_state.get('path', '')))
            if not _matches_file_state(cover, cover_state):
                raise GateError(f'REDACTED_991{cover}')
        project = item.get('jianying_project')
        if not isinstance(project, dict):
            raise GateError(f'REDACTED_992{video}')
        for artifact in project.get('artifacts', {}).values():
            artifact_path = Path(artifact['path'])
            if not _matches_file_state(artifact_path, artifact):
                raise GateError(f'REDACTED_993{artifact_path}')
        slot = _registered_export_slot(video_name, item)
        copy_path = package_root / 'REDACTED_143' / f'{slot}_copy.json'
        if not copy_path.is_file():
            raise GateError(f'REDACTED_994{copy_path}')
        supplied_render = render_from_current_receipt(video, copy_path, supplied.get(slot))
        if supplied_render is not None:
            render_results.append(supplied_render)
            continue
        cached_render = load_current(video, copy_path, cache_path(package_root, slot))
        if cached_render is not None:
            render_results.append(cached_render)
            continue
        try:
            receipt = run_and_cache(video, copy_path, cache_path(package_root, slot))
        except (OSError, ValueError, RuntimeError) as exc:
            raise GateError(f'REDACTED_995{exc}') from exc
        render_results.append(receipt['render'])
    for name, item in selected_exports.items():
        slot = _registered_export_slot(name, item)
        project = active['evidence'].get('jianying_projects', {}).get(slot, {})
        preview = layout_review_manifest(project, item, package_root)
        if preview:
            render = next((r for r in render_results if Path(r['path']).resolve() == Path(item['path']).resolve()))
            render['layout_review_manifest'] = preview
    with _state_write_lock(path):
        current_data = load_state(path)
        current = _registered_package(current_data, package)
        if current.get('stage') != initial_stage:
            raise GateError('REDACTED_996')
        if Path(str(current.get('root', ''))).expanduser().resolve() != package_root or requested - _expected_output_slots(current) or (slots is None and _expected_output_slots(current) != expected_slots) or ({name: row for name, row in current.get('evidence', {}).get('exports', {}).items() if _registered_export_slot(name, row) in requested} != selected_exports):
            raise GateError('REDACTED_997')
        evidence = current.setdefault('evidence', {})
        paths = {str(Path(row['path']).resolve()) for row in render_results}
        previous_results = evidence.get('technical_qa')
        retained = [row for row in (previous_results if isinstance(previous_results, list) else []) if str(Path(row.get('path', '')).resolve()) not in paths]
        evidence['technical_qa'] = [*retained, *render_results]
        if initial_stage == 'exported' and _complete_registered_technical_qa(current):
            current['stage'] = 'technical_qa_passed'
        save_state(current_data, path)
        return current_data

@_serialized_state_write
def restore_retired_export_for_delivery(package: str, slot: str, user_quote: str, source: str, *, path: str | Path | None=None) -> dict[str, Any]:
    quote = user_quote.strip()
    instruction_source = source.strip()
    normalized_slot = str(slot).strip().upper()
    if len(quote) < 2 or not instruction_source:
        raise GateError('REDACTED_998')
    if not _is_controlled_slot(normalized_slot):
        raise GateError('REDACTED_999')
    data = load_state(path)
    active = _registered_package(data, package)
    if active.get('stage') != 'editing':
        raise GateError('REDACTED_1000')
    _idle_render_lane_proof(data)
    evidence = active.setdefault('evidence', {})
    if normalized_slot in _registered_export_slots(evidence.get('exports', {})):
        raise GateError(f'{normalized_slot}REDACTED_1001')
    package_root = Path(str(active['root'])).expanduser().resolve()
    expected = package_root / 'REDACTED_59' / 'REDACTED_60' / f"{active['name']}{normalized_slot}REDACTED_61"
    if expected.exists():
        raise GateError(f'REDACTED_1002{expected}')
    candidates: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for batch in evidence.get('retired_exports', []):
        if not isinstance(batch, dict):
            continue
        for item in batch.get('files', []):
            if not isinstance(item, dict) or str(item.get('slot', '')).strip().upper() != normalized_slot:
                continue
            export = item.get('export')
            retired_path = Path(str(item.get('to', ''))).expanduser().resolve()
            if isinstance(export, dict) and Path(str(item.get('from', ''))).expanduser().resolve() == expected and (Path(str(export.get('path', ''))).expanduser().resolve() == expected) and _matches_file_state(retired_path, item) and all((export.get(key) == item.get(key) for key in ('bytes', 'modified_ns'))):
                candidates.append((batch, item))
    if not candidates:
        raise GateError(f'{normalized_slot}REDACTED_1003')
    retired_batch, retired_item = candidates[-1]
    retired_path = Path(str(retired_item['to'])).expanduser().resolve()
    export = copy.deepcopy(retired_item['export'])
    project = export.get('jianying_project')
    native_finish = evidence.get('native_finishes', {}).get(normalized_slot)
    if not isinstance(project, dict) or not isinstance(native_finish, dict) or project.get('path') != native_finish.get('project_path') or (project.get('name') != native_finish.get('project_name')):
        raise GateError(f'{normalized_slot}REDACTED_1004')
    for artifact in project.get('artifacts', {}).values():
        artifact_path = Path(str(artifact.get('path', ''))).expanduser().resolve()
        if not _matches_file_state(artifact_path, artifact):
            raise GateError(f'{normalized_slot}REDACTED_1005')
    try:
        from scripts.technical_qa_cache import cache_path, load_current
    except ImportError:
        from technical_qa_cache import cache_path, load_current
    expected.parent.mkdir(parents=True, exist_ok=True)
    os.replace(retired_path, expected)
    try:
        render = load_current(expected, package_root / 'REDACTED_143' / f'{normalized_slot}_copy.json', cache_path(package_root, normalized_slot))
        if render is None:
            raise GateError(f'{normalized_slot}REDACTED_1006')
        if any((render.get(key) != export.get(key) for key in ('path', 'bytes', 'modified_ns'))):
            raise GateError(f'{normalized_slot}REDACTED_1007')
        export_name = expected.name
        evidence.setdefault('exports', {})[export_name] = export
        previous_qa = evidence.get('technical_qa')
        retained_qa = [row for row in (previous_qa if isinstance(previous_qa, list) else []) if str(Path(str(row.get('path', ''))).expanduser().resolve()) != str(expected)]
        evidence['technical_qa'] = [*retained_qa, render]
        operation = active.get('current_operation')
        if isinstance(operation, dict):
            operation['status'] = 'cancelled_by_user_restore_previous_export'
            operation['updated_at'] = utc_now()
        evidence['retired_export_restore'] = {'slot': normalized_slot, 'retired_at': retired_batch.get('at'), 'retired_path': str(retired_path), 'restored_path': str(expected), 'export': copy.deepcopy(export), 'technical_qa': copy.deepcopy(render), 'superseded_project': copy.deepcopy(evidence.get('jianying_projects', {}).get(normalized_slot)), 'authorization': {'user_quote': quote, 'source': instruction_source}, 'at': utc_now()}
        active['stage'] = 'technical_qa_passed'
        save_state(data, path)
    except BaseException:
        if expected.is_file() and (not retired_path.exists()):
            retired_path.parent.mkdir(parents=True, exist_ok=True)
            os.replace(expected, retired_path)
        raise
    return data

def ensure_export_technical_qa(package: str | Path, slots: Iterable[str], *, path: str | Path | None=None) -> dict[str, Any]:
    try:
        from scripts.technical_qa_cache import cache_path, load_current, run_and_cache
    except ImportError:
        from technical_qa_cache import cache_path, load_current, run_and_cache
    active = _registered_package(load_state(path), package)
    requested = sorted({str(slot).strip().upper() for slot in slots}, key=_slot_sort_key)
    allowed = _expected_output_slots(active)
    if not requested or set(requested) - allowed:
        raise GateError('REDACTED_986')
    package_recorded = active.get('stage') in {'technical_qa_passed', 'visual_qa_passed', 'user_accepted', 'cloud_verified', 'archived'}
    if package_recorded:
        recorded = active.get('evidence', {}).get('technical_qa')
        if not isinstance(recorded, list):
            recorded = []
        root = Path(str(active['root'])).expanduser().resolve()
        current_results = []
        missing_results = {}
        for slot in requested:
            export = current_registered_export(active, slot)
            if export is None:
                raise GateError(f'{slot}REDACTED_1008')
            render = load_current(Path(str(export['path'])), root / 'REDACTED_143' / f'{slot}_copy.json', cache_path(root, slot), registered_results=recorded)
            if render is None:
                receipt = run_and_cache(Path(str(export['path'])), root / 'REDACTED_143' / f'{slot}_copy.json', cache_path(root, slot))
                missing_results[slot] = receipt
                render = receipt['render']
            current_results.append(render)
        if missing_results:
            record_technical_qa(str(active['name']), path=path, slots=list(missing_results), plans_already_resolved=True, precomputed_results=missing_results)
        return {'requested_slots': requested, 'technical_qa': current_results, 'REDACTED_1009': True, 'content_review': 'not_performed_by_technical_check'}
    root = Path(str(active['root'])).expanduser().resolve()
    results = {}
    for slot in requested:
        export = current_registered_export(active, slot)
        if export is None:
            raise GateError(f'{slot}REDACTED_1010')
        results[slot] = run_and_cache(Path(str(export['path'])), root / 'REDACTED_143' / f'{slot}_copy.json', cache_path(root, slot))
    current = _registered_package(load_state(path), package)
    package_recorded = current.get('stage') in {'technical_qa_passed', 'visual_qa_passed', 'user_accepted', 'cloud_verified', 'archived'}
    if current.get('stage') == 'exported':
        updated = record_technical_qa(str(current['name']), path=path, slots=requested, precomputed_results=results)
        package_recorded = _registered_package(updated, package).get('stage') == 'technical_qa_passed'
    elif not package_recorded:
        for slot in requested:
            if current_registered_export(current, slot) != current_registered_export(active, slot):
                raise GateError(f'{slot}REDACTED_1011')
    return {'requested_slots': requested, 'technical_qa': results, 'REDACTED_1009': package_recorded, 'content_review': 'not_performed_by_technical_check'}

def current_slot_visual_qa(record: dict[str, Any], slot: str) -> dict[str, Any] | None:
    normalized = str(slot).strip().upper()
    reviews = record.get('evidence', {}).get('visual_qa_by_slot', {})
    review = reviews.get(normalized) if isinstance(reviews, dict) else None
    if not isinstance(review, dict):
        return None
    export = current_registered_export(record, normalized)
    bound = review.get('export')
    if not isinstance(export, dict) or not isinstance(bound, dict):
        return None
    if any((bound.get(key) != export.get(key) for key in ('path', 'bytes', 'modified_ns'))):
        return None
    path = Path(str(bound.get('path', ''))).expanduser().resolve()
    if not _matches_file_state(path, bound):
        return None
    if any((review.get(name) is not True for name in VISUAL_QA_CHECKS)):
        return None
    return review

@_serialized_state_write
def record_visual_qa(package: str, checks: dict[str, bool], note: str, *, slots: Iterable[str] | None=None, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    active = _registered_package(data, package)
    missing = [name for name in VISUAL_QA_CHECKS if checks.get(name) is not True]
    if missing:
        raise GateError(f"REDACTED_1012{', '.join(missing)}")
    if not note.strip():
        raise GateError('REDACTED_1013')
    requested = {str(slot).strip().upper() for slot in slots if str(slot).strip()} if slots is not None else None
    if requested is not None:
        expected = _expected_output_slots(active)
        if not requested or requested - expected:
            raise GateError('REDACTED_1014')
        try:
            from scripts.technical_qa_cache import cache_path, load_current
        except ImportError:
            from technical_qa_cache import cache_path, load_current
        root = Path(str(active['root'])).expanduser().resolve()
        reviews = active.setdefault('evidence', {}).setdefault('visual_qa_by_slot', {})
        for slot in sorted(requested, key=_slot_sort_key):
            export = current_registered_export(active, slot)
            if export is None:
                raise GateError(f'{slot}REDACTED_1015')
            qa = load_current(Path(str(export['path'])), root / 'REDACTED_143' / f'{slot}_copy.json', cache_path(root, slot), registered_results=active.get('evidence', {}).get('technical_qa'))
            if qa is None:
                raise GateError(f'{slot}REDACTED_1016')
            reviews[slot] = {**checks, 'note': note.strip(), 'at': utc_now(), 'export': {key: export[key] for key in ('path', 'bytes', 'modified_ns')}}
        if _complete_registered_technical_qa(active) and all((current_slot_visual_qa(active, slot) is not None for slot in _expected_output_slots(active))):
            active['stage'] = 'visual_qa_passed'
        save_state(data, path)
        return data
    if active['stage'] != 'technical_qa_passed':
        raise GateError('REDACTED_1017')
    exports = active.get('evidence', {}).get('exports', {})
    if not isinstance(exports, dict) or not exports:
        raise GateError('REDACTED_1018')
    for export in exports.values():
        video_path = Path(str(export.get('path', ''))).expanduser().resolve()
        if not _matches_file_state(video_path, export):
            raise GateError(f'REDACTED_1019{video_path}')
    active['evidence']['visual_qa'] = {**checks, 'note': note.strip(), 'at': utc_now()}
    active['stage'] = 'visual_qa_passed'
    save_state(data, path)
    return data

@_serialized_state_write
def record_user_acceptance(package: str, quote: str, source: str, replace_quote: str='', replace_source: str='', *, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    active = _registered_package(data, package)
    if active['stage'] not in {'technical_qa_passed', 'visual_qa_passed'}:
        raise GateError('REDACTED_1020')
    if len(quote.strip()) < 2 or not source.strip():
        raise GateError('REDACTED_1021')
    exports = active.get('evidence', {}).get('exports', {})
    if not isinstance(exports, dict) or not exports:
        raise GateError('REDACTED_1022')
    completed_videos: list[dict[str, Any]] = []
    prior_completed = active.get('evidence', {}).get('completed_video_library', [])
    if not isinstance(prior_completed, list):
        prior_completed = []
    planned_copies: list[tuple[Path, Path]] = []
    staged_copies: list[tuple[Path, Path]] = []
    FINAL_VIDEO_LIBRARY.mkdir(parents=True, exist_ok=True)
    try:
        for export in exports.values():
            export_path = Path(str(export.get('path', ''))).expanduser().resolve()
            if not _matches_file_state(export_path, export):
                raise GateError(f'REDACTED_1023{export_path}')
            target = FINAL_VIDEO_LIBRARY / export_path.name
            if target.exists():
                if _file_state(export_path) != _file_state(target):
                    previous = [item for item in prior_completed if isinstance(item, dict) and Path(str(item.get('path', ''))).expanduser().resolve() == target.resolve() and _matches_file_state(target, item)]
                    if len(previous) != 1:
                        raise GateError(f'REDACTED_1024{target}')
                    if not replace_quote.strip() or not replace_source.strip():
                        raise GateError(f'REDACTED_1025{target}')
                    planned_copies.append((export_path, target))
            else:
                planned_copies.append((export_path, target))
        for export_path, target in planned_copies:
            staged = target.with_name(f'.{target.name}REDACTED_1026')
            shutil.copy2(export_path, staged)
            staged_copies.append((staged, target))
        for staged, target in staged_copies:
            os.replace(staged, target)
        for export in exports.values():
            export_path = Path(str(export.get('path', ''))).expanduser().resolve()
            target = FINAL_VIDEO_LIBRARY / export_path.name
            completed_videos.append({'source': str(export_path), 'path': str(target), **_file_state(target)})
    except Exception as exc:
        for staged, _target in staged_copies:
            staged.unlink(missing_ok=True)
        if isinstance(exc, GateError):
            raise
        raise GateError(f'REDACTED_1027{FINAL_VIDEO_LIBRARY}REDACTED_1028{exc}') from exc
    active['evidence']['user_acceptance'] = {'quote': quote.strip(), 'source': source.strip(), 'at': utc_now()}
    if replace_quote.strip() and replace_source.strip():
        active['evidence']['completed_library_replace_authorization'] = {'quote': replace_quote.strip(), 'source': replace_source.strip(), 'at': utc_now()}
    active['evidence']['completed_video_library'] = completed_videos
    active['stage'] = 'user_accepted'
    save_state(data, path)
    return data

@_serialized_state_write
def record_cloud_verification(package: str, remote_path: str, remote_files: Iterable[str], *, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    active = _registered_package(data, package)
    if active['stage'] != 'user_accepted':
        raise GateError('REDACTED_1029')
    upload_authorization = active.get('evidence', {}).get('delivery_upload_authorization')
    if not isinstance(upload_authorization, dict) or not upload_authorization.get('user_quote') or (not upload_authorization.get('source')):
        raise GateError('REDACTED_1030')
    if 'cloud_verify' not in set(upload_authorization.get('scopes', ['upload', 'cloud_verify'])):
        raise GateError('REDACTED_1031')
    expected_remote = f'REDACTED_1032{package}REDACTED_68'
    if '/' + _remote_relative(remote_path) != expected_remote:
        raise GateError(f'REDACTED_1033{expected_remote}')
    entries = _cloud_file_entries(remote_files)
    expected_files = _completed_delivery_file_sizes(active, package)
    if expected_files is None:
        exports = active.get('evidence', {}).get('exports', {})
        expected_files = {}
        for item in exports.values():
            if not isinstance(item, dict):
                continue
            expected_files[Path(str(item.get('path', ''))).name] = int(item.get('bytes', -1))
            cover = item.get('cover')
            if isinstance(cover, dict):
                expected_files[Path(str(cover.get('path', ''))).name] = int(cover.get('bytes', -1))
    actual_files = _cloud_entry_file_sizes(entries)
    if actual_files != expected_files:
        raise GateError(f'REDACTED_1034{expected_files}REDACTED_52{actual_files}')
    active['evidence']['cloud_verification'] = {'remote_path': remote_path.strip(), 'files': entries, 'at': utc_now()}
    active['stage'] = 'cloud_verified'
    save_state(data, path)
    return data

@_serialized_state_write
def cancel_package_rework(package: str, user_quote: str, source: str, *, path: str | Path | None=None) -> dict[str, Any]:
    quote = user_quote.strip()
    instruction_source = source.strip()
    if len(quote) < 2 or not instruction_source:
        raise GateError('REDACTED_1035')
    data = load_state(path)
    active = data.get('active')
    if isinstance(active, dict) and active.get('name') == package:
        raise GateError('REDACTED_1036')
    suspended = data.get('suspended_packages', [])
    matches = [item for item in suspended if isinstance(item, dict) and item.get('name') == package]
    if len(matches) != 1:
        raise GateError(f'REDACTED_1037{package}')
    target = matches[0]
    data['suspended_packages'] = [item for item in suspended if item is not target]
    if not data['suspended_packages']:
        data.pop('suspended_packages', None)
    save_state(data, path)
    return data

def _resolve_archive_authorization(active: dict[str, Any], user_quote: str, source: str) -> tuple[str, str]:
    quote = user_quote.strip()
    authorization_source = source.strip()
    if len(quote) >= 2 and authorization_source:
        return (quote, authorization_source)
    delivery = active.get('evidence', {}).get('delivery_upload_authorization')
    if isinstance(delivery, dict) and 'archive' in set(delivery.get('scopes', [])) and (len(str(delivery.get('user_quote', '')).strip()) >= 2) and str(delivery.get('source', '')).strip():
        return (str(delivery['user_quote']).strip(), str(delivery['source']).strip())
    raise GateError('REDACTED_1038')

@_serialized_state_write
def record_cloud_archive_verification(package: str, source_remote: str, destination_remote: str, remote_files: Iterable[str | dict[str, Any]], user_quote: str='', authorization_source: str='', *, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    active = _registered_package(data, package)
    if active.get('stage') != 'cloud_verified':
        raise GateError('REDACTED_1039')
    package_name = str(active['name'])
    expected_source = f'REDACTED_1032{package_name}'
    expected_destination = f'REDACTED_1040{package_name}'
    if '/' + _remote_relative(source_remote) != expected_source:
        raise GateError(f'REDACTED_1041{expected_source}')
    if '/' + _remote_relative(destination_remote) != expected_destination:
        raise GateError(f'REDACTED_1042{expected_destination}')
    quote, source = _resolve_archive_authorization(active, user_quote, authorization_source)
    entries = _cloud_file_entries(remote_files)
    before = active.get('evidence', {}).get('cloud_verification', {}).get('files', [])
    expected = {PurePosixPath(str(item.get('name', '')).replace('\\', '/')).name: int(item.get('bytes', -1)) for item in before if isinstance(item, dict)}
    actual = {PurePosixPath(str(item.get('name', '')).replace('\\', '/')).name: int(item.get('bytes', -1)) for item in entries}
    if not expected or actual != expected:
        raise GateError(f'REDACTED_1043{expected}REDACTED_52{actual}')
    active.setdefault('evidence', {})['cloud_archive_verification'] = {'source': expected_source, 'destination': expected_destination, 'files': entries, 'authorization': {'user_quote': quote, 'source': source}, 'at': utc_now()}
    save_state(data, path)
    return data

@_serialized_state_write
def claim_delivery_upload(package: str, local_root: str | Path, remote_root: str, uploads: Iterable[str | dict[str, str]], user_quote: str, source: str, scopes: Iterable[str]=('upload', 'cloud_verify'), *, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    active = data.get('active') or {}
    suspended = next((item for item in data.get('suspended_packages', []) if item.get('name') == package and item.get('stage') == 'user_accepted'), None)
    record = active if active.get('name') == package else suspended
    if not isinstance(record, dict) or record.get('stage') != 'user_accepted':
        raise GateError('REDACTED_1044')
    if len(user_quote.strip()) < 2 or not source.strip():
        raise GateError('REDACTED_1045')
    normalized_scopes = {str(item).strip() for item in scopes if str(item).strip()}
    if not normalized_scopes or not normalized_scopes.issubset({'upload', 'cloud_verify', 'archive'}):
        raise GateError('REDACTED_1046')
    if 'upload' not in normalized_scopes:
        raise GateError('REDACTED_1047')
    normalized_root = _remote_relative(remote_root)
    expected_root = f'REDACTED_49{package}'
    if normalized_root != expected_root:
        raise GateError(f'REDACTED_1048{expected_root}')
    normalized_uploads = _delivery_uploads(package, local_root, uploads)
    proposed_destinations = {item['destination'] for item in normalized_uploads}
    for existing in _delivery_upload_claims(data):
        if existing.get('status') != 'claimed':
            continue
        overlap = proposed_destinations & {item.get('destination') for item in existing.get('uploads', [])}
        if overlap:
            raise GateError(f"REDACTED_1049{existing.get('claim_id')}REDACTED_1050{sorted(overlap)}")
    claimed_at = datetime.now(timezone.utc).astimezone()
    claim_id = _new_id('delivery')
    claim = {'claim_id': claim_id, 'package': package, 'status': 'claimed', 'operation': 'cloud_upload_delivery_files', 'local_root': str(Path(local_root).expanduser().resolve()), 'remote_root': normalized_root, 'uploads': normalized_uploads, 'authorization': {'user_quote': user_quote.strip(), 'source': source.strip(), 'scopes': sorted(normalized_scopes), 'at': claimed_at.isoformat(timespec='seconds')}, 'claimed_at': claimed_at.isoformat(timespec='seconds')}
    record.setdefault('evidence', {})['delivery_upload_authorization'] = claim['authorization']
    claims = _delivery_upload_claims(data)
    claims.append(claim)
    save_state(data, path)
    return {'claim': claim, 'claim_id': claim_id}

@_serialized_state_write
def complete_delivery_upload(package: str, claim_id: str, remote_files: Iterable[str | dict[str, Any]], note: str, *, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    claim = _find_delivery_upload_claim(data, claim_id)
    if claim.get('package') != package or claim.get('status') != 'claimed':
        raise GateError('REDACTED_1051')
    entries = _cloud_file_entries(remote_files)
    if not note.strip():
        raise GateError('REDACTED_1052')
    _verify_delivery_upload_fingerprints(claim)
    completed = {**claim, 'status': 'completed', 'completed_at': utc_now(), 'remote_files': entries, 'note': note.strip()}
    expected_files = _delivery_claim_file_sizes(claim)
    actual_files = _cloud_entry_file_sizes(entries)
    if actual_files != expected_files:
        raise GateError(f'REDACTED_1053{expected_files}REDACTED_52{actual_files}')
    record = _registered_package(data, package)
    record.setdefault('evidence', {})['delivery_upload_completion'] = completed
    data['delivery_upload_claims'] = [item for item in _delivery_upload_claims(data) if item is not claim]
    if not data['delivery_upload_claims']:
        data.pop('delivery_upload_claims', None)
    save_state(data, path)
    return {'claim': completed}

@_serialized_state_write
def cancel_delivery_upload(package: str, claim_id: str, reason: str, *, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    claim = _find_delivery_upload_claim(data, claim_id)
    if claim.get('package') != package or claim.get('status') != 'claimed':
        raise GateError('REDACTED_1051')
    if not reason.strip():
        raise GateError('REDACTED_1054')
    cancelled = {**claim, 'status': 'cancelled', 'cancelled_at': utc_now(), 'cancel_reason': reason.strip()}
    data['delivery_upload_claims'] = [item for item in _delivery_upload_claims(data) if item is not claim]
    if not data['delivery_upload_claims']:
        data.pop('delivery_upload_claims', None)
    save_state(data, path)
    return {'claim': cancelled}

@_serialized_state_write
def archive_package(package: str, archive_root: str | Path, user_quote: str, authorization_source: str, *, execute: bool, path: str | Path | None=None) -> dict[str, Any]:
    data = load_state(path)
    active = _registered_package(data, package)
    archiving_render_owner = data.get('active') is active
    package = str(active['name'])
    if active['stage'] != 'cloud_verified':
        raise GateError('REDACTED_1055')
    if execute:
        user_quote, authorization_source = _resolve_archive_authorization(active, user_quote, authorization_source)
        cloud_archive = active.get('evidence', {}).get('cloud_archive_verification')
        if not isinstance(cloud_archive, dict):
            raise GateError('REDACTED_1056')
        if cloud_archive.get('source') != f'REDACTED_1032{package}' or cloud_archive.get('destination') != f'REDACTED_1040{package}':
            raise GateError('REDACTED_1057')
    source = Path(active['root']).resolve()
    destination_root = Path(archive_root).expanduser().resolve()
    destination = destination_root / source.name
    if source.name != active['name']:
        raise GateError(f'REDACTED_1058{source}')
    if not source.is_dir() or source.is_symlink():
        raise GateError(f'REDACTED_1059{source}')
    if destination_root != source.parent / 'REDACTED_98':
        raise GateError(f"REDACTED_1060{source.parent / 'REDACTED_98'}")

    def interrupted_move_is_resumable() -> bool:
        if not destination.is_dir() or destination.is_symlink():
            return False
        for source_item in source.rglob('*'):
            if source_item.is_symlink():
                return False
            relative = source_item.relative_to(source)
            destination_item = destination / relative
            if source_item.is_dir():
                if not destination_item.is_dir() or destination_item.is_symlink():
                    return False
                continue
            if not destination_item.is_file() or destination_item.is_symlink():
                return False
            source_stat = source_item.stat()
            destination_stat = destination_item.stat()
            if source_stat.st_size != destination_stat.st_size:
                return False
            if abs(source_stat.st_mtime_ns - destination_stat.st_mtime_ns) > 1000000000:
                return False
        return True
    resume_interrupted_move = destination.exists() and interrupted_move_is_resumable()
    if destination.exists() and (not resume_interrupted_move):
        raise GateError(f'REDACTED_1061{destination}')
    open_uploads = [item for item in _delivery_upload_claims(data) if item.get('package') == package and item.get('status') == 'claimed']
    if open_uploads:
        raise GateError('REDACTED_1062')
    if not execute:
        return {'source': str(source), 'destination': str(destination), 'ready': True, 'executed': False, 'resume_interrupted_move': resume_interrupted_move}
    destination_root.mkdir(parents=True, exist_ok=True)
    if resume_interrupted_move:
        shutil.rmtree(source)
    else:
        shutil.move(str(source), str(destination))
    archived_at = utc_now()
    evidence = active.get('evidence', {})
    exports = evidence.get('exports', {}) if isinstance(evidence, dict) else {}

    def archived_path(value: str) -> str:
        candidate = Path(value)
        try:
            relative = candidate.relative_to(source)
        except ValueError:
            return str(candidate)
        return str(destination / relative)
    deliverables = []
    for name, item in sorted(exports.items()):
        project = item.get('jianying_project', {})
        cover = item.get('cover', {})
        deliverables.append({'video': name, 'video_path': archived_path(str(item.get('path', ''))), 'video_bytes': item.get('bytes', ''), 'video_modified_at': item.get('modified_at', ''), 'cover_path': archived_path(str(cover.get('path', ''))), 'cover_bytes': cover.get('bytes', ''), 'cover_modified_at': cover.get('modified_at', ''), 'project_slot': project.get('slot', ''), 'project_name': project.get('name', ''), 'project_path': project.get('path', '')})
    archive_payload = {'package': package, 'root': str(destination), 'opened_at': active.get('opened_at', ''), 'archived_at': archived_at, 'expected_count': active.get('expected_count'), 'required_slots': active.get('required_slots', []), 'extra_slots': active.get('extra_slots', []), 'deliverables': deliverables, 'user_acceptance': evidence.get('user_acceptance', {}), 'cloud_verification': evidence.get('cloud_verification', {}), 'cloud_archive_verification': evidence.get('cloud_archive_verification', {}), 'archive_authorization': {'user_quote': user_quote.strip(), 'source': authorization_source.strip(), 'at': archived_at}, 'visual_qa_conclusion': {'at': evidence.get('visual_qa', {}).get('at', ''), 'note': evidence.get('visual_qa', {}).get('note', '')}}
    archive_id = _new_id('archive')
    archive_record = {'archive_id': archive_id, **archive_payload}
    archive_index = data.setdefault('package_archive_index', [])
    archive_index[:] = [item for item in archive_index if item.get('package') != package]
    archive_index.append(archive_record)
    data['delivery_upload_claims'] = [item for item in _delivery_upload_claims(data) if item.get('package') != package]
    compact_record = {'name': package, 'root': str(destination), 'expected_count': active.get('expected_count'), 'stage': 'archived', 'opened_at': active.get('opened_at'), 'archived_at': archived_at, 'archive_id': archive_id}
    if archiving_render_owner:
        data['active'] = compact_record
    else:
        data['suspended_packages'] = [item for item in data.get('suspended_packages', []) if not (isinstance(item, dict) and item.get('name') == package)]
    save_state(data, path)
    return data

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='REDACTED_1063')
    sub = parser.add_subparsers(dest='command', required=True)
    status = sub.add_parser('status')
    status.add_argument('REDACTED_1064', action='store_true', help='REDACTED_1065')
    start = sub.add_parser('start')
    start.add_argument('REDACTED_1066', required=True)
    start.add_argument('REDACTED_1067', required=True)
    start.add_argument('REDACTED_1068', type=int, default=DEFAULT_RESTAURANT_PRODUCTION_SLOTS)
    output_target = sub.add_parser('REDACTED_1069')
    output_target.add_argument('REDACTED_1066', required=True)
    output_target.add_argument('REDACTED_1070', type=int, required=True)
    promote_render = sub.add_parser('REDACTED_1071')
    promote_render.add_argument('REDACTED_1066', required=True)
    blocked_handoff = sub.add_parser('REDACTED_1072')
    blocked_handoff.add_argument('REDACTED_1066', required=True)
    blocked_handoff.add_argument('REDACTED_1073', required=True)
    blocked_handoff.add_argument('REDACTED_1074', required=True)
    blocked_handoff.add_argument('REDACTED_1075', required=True)
    preempt_render = sub.add_parser('REDACTED_1076')
    preempt_render.add_argument('REDACTED_1066', required=True)
    preempt_render.add_argument('REDACTED_1077', required=True)
    preempt_render.add_argument('REDACTED_1075', required=True)
    retire_rejected = sub.add_parser('REDACTED_1078')
    retire_rejected.add_argument('REDACTED_1066', required=True)
    retire_rejected.add_argument('REDACTED_1079', nargs='+', required=True)
    retire_rejected.add_argument('REDACTED_1077', default='')
    retire_rejected.add_argument('REDACTED_1075', default='')
    retire_mislocated = sub.add_parser('REDACTED_1080')
    retire_mislocated.add_argument('REDACTED_1066', required=True)
    retire_mislocated.add_argument('REDACTED_1081', required=True)
    retire_mislocated.add_argument('REDACTED_1082', required=True)
    retire_mislocated.add_argument('REDACTED_1077', required=True)
    retire_mislocated.add_argument('REDACTED_1075', required=True)
    source_download = sub.add_parser('REDACTED_1083')
    source_download.add_argument('REDACTED_1066', required=True)
    source_download.add_argument('REDACTED_1084', required=True)
    activate_rework = sub.add_parser('REDACTED_1085')
    activate_rework.add_argument('REDACTED_1066', required=True)
    activate_rework.add_argument('REDACTED_1086', required=True)
    activate_rework.add_argument('REDACTED_1068', type=int, default=DEFAULT_RESTAURANT_PRODUCTION_SLOTS)
    activate_rework.add_argument('REDACTED_1077', required=True)
    activate_rework.add_argument('REDACTED_1075', required=True)
    activate_rework.add_argument('REDACTED_1087', action='store_true')
    check = sub.add_parser('check')
    check.add_argument('REDACTED_1066', required=True)
    check.add_argument('REDACTED_1088', required=True, choices=sorted(OPERATION_STAGES))
    reopen = sub.add_parser('REDACTED_1089')
    reopen.add_argument('REDACTED_1066', required=True)
    reopen.add_argument('REDACTED_1079', nargs='+', required=True)
    reopen.add_argument('REDACTED_1090', required=True)
    reopen.add_argument('REDACTED_1077', default='')
    reopen.add_argument('REDACTED_1075', default='')
    output_slots = sub.add_parser('REDACTED_1091')
    output_slots.add_argument('REDACTED_1066', required=True)
    output_slots.add_argument('REDACTED_1081', action='append', required=True)
    output_slots.add_argument('REDACTED_1077', required=True)
    output_slots.add_argument('REDACTED_1075', required=True)
    select_delivery = sub.add_parser('REDACTED_1092')
    select_delivery.add_argument('REDACTED_1066', required=True)
    select_delivery.add_argument('REDACTED_1081', action='append', required=True)
    select_delivery.add_argument('REDACTED_1077', required=True)
    select_delivery.add_argument('REDACTED_1075', required=True)
    extend_outputs = sub.add_parser('REDACTED_1093')
    extend_outputs.add_argument('REDACTED_1066', required=True)
    extend_outputs.add_argument('REDACTED_1094', type=int, required=True)
    extend_outputs.add_argument('REDACTED_1077', required=True)
    extend_outputs.add_argument('REDACTED_1075', required=True)
    extend_outputs.add_argument('REDACTED_1095', action='store_true')
    recover_completed = sub.add_parser('REDACTED_1096')
    recover_completed.add_argument('REDACTED_1066', required=True)
    recover_completed.add_argument('REDACTED_1097', required=True)
    recover_completed.add_argument('REDACTED_1077', required=True)
    recover_completed.add_argument('REDACTED_1075', required=True)
    recover_completed.add_argument('REDACTED_1087', action='store_true')
    reset_slots = sub.add_parser('REDACTED_1098')
    reset_slots.add_argument('REDACTED_1066', required=True)
    reset_slots.add_argument('REDACTED_1081', action='append', required=True)
    reset_slots.add_argument('REDACTED_1099', action='append', default=[])
    reset_slots.add_argument('REDACTED_1090', required=True)
    reset_slots.add_argument('REDACTED_1077', required=True)
    reset_slots.add_argument('REDACTED_1075', required=True)
    reset_slots.add_argument('REDACTED_1100', action='store_true', help='REDACTED_1101')
    correct_count = sub.add_parser('REDACTED_1102')
    correct_count.add_argument('REDACTED_1066', required=True)
    correct_count.add_argument('REDACTED_1068', type=int, required=True)
    correct_count.add_argument('REDACTED_1077', required=True)
    correct_count.add_argument('REDACTED_1075', required=True)
    correct_identity = sub.add_parser('REDACTED_1103')
    correct_identity.add_argument('REDACTED_1066', required=True)
    correct_identity.add_argument('REDACTED_1104', required=True)
    correct_identity.add_argument('REDACTED_1105', required=True)
    correct_identity.add_argument('REDACTED_1077', required=True)
    correct_identity.add_argument('REDACTED_1075', required=True)
    project = sub.add_parser('REDACTED_1106')
    project.add_argument('REDACTED_1066', required=True)
    project.add_argument('REDACTED_1081', required=True)
    project.add_argument('REDACTED_1107', required=True)
    project.add_argument('REDACTED_1108', required=True)
    native_finish = sub.add_parser('REDACTED_1109')
    native_finish.add_argument('REDACTED_1066', required=True)
    native_finish.add_argument('REDACTED_1081', required=True)
    native_finish.add_argument('REDACTED_1110', action='append', required=True, choices=NATIVE_FINISH_CHECKS)
    native_finish.add_argument('REDACTED_1111', action='store_true')
    native_finish.add_argument('REDACTED_1112', required=True)
    exports = sub.add_parser('REDACTED_1113')
    exports.add_argument('REDACTED_1066', required=True)
    exports.add_argument('REDACTED_1114', action='store_true')
    exports.add_argument('REDACTED_1077', default='')
    exports.add_argument('REDACTED_1075', default='')
    exports.add_argument('files', nargs='+')
    refresh_covers = sub.add_parser('REDACTED_1115')
    refresh_covers.add_argument('REDACTED_1066', required=True)
    refresh_covers.add_argument('REDACTED_1079', nargs='+', required=True)
    refresh_covers.add_argument('REDACTED_1077', default='')
    refresh_covers.add_argument('REDACTED_1075', default='')
    technical = sub.add_parser('REDACTED_1116')
    technical.add_argument('REDACTED_1066', required=True)
    technical.add_argument('REDACTED_1079', nargs='+')
    visual = sub.add_parser('REDACTED_1117')
    visual.add_argument('REDACTED_1066', required=True)
    visual.add_argument('REDACTED_1079', nargs='+')
    for check_name in VISUAL_QA_CHECKS:
        visual.add_argument(f"--{check_name.replace('_', '-')}", action='store_true')
    visual.add_argument('REDACTED_1112', required=True)
    accept = sub.add_parser('accept')
    accept.add_argument('REDACTED_1066', required=True)
    accept.add_argument('REDACTED_1077', required=True)
    accept.add_argument('REDACTED_1075', required=True)
    accept.add_argument('REDACTED_1118', default='')
    accept.add_argument('REDACTED_1119', default='')
    restore_retired = sub.add_parser('REDACTED_1120')
    restore_retired.add_argument('REDACTED_1066', required=True)
    restore_retired.add_argument('REDACTED_1081', required=True)
    restore_retired.add_argument('REDACTED_1077', required=True)
    restore_retired.add_argument('REDACTED_1075', required=True)
    cloud = sub.add_parser('REDACTED_1121')
    cloud.add_argument('REDACTED_1066', required=True)
    cloud.add_argument('REDACTED_1122', required=True)
    cloud.add_argument('REDACTED_1123', action='append', required=True, help='REDACTED_1124')
    cancel_rework = sub.add_parser('REDACTED_1125')
    cancel_rework.add_argument('REDACTED_1066', required=True)
    cancel_rework.add_argument('REDACTED_1077', required=True)
    cancel_rework.add_argument('REDACTED_1075', required=True)
    claim_upload = sub.add_parser('REDACTED_1126')
    claim_upload.add_argument('REDACTED_1066', required=True)
    claim_upload.add_argument('REDACTED_1084', required=True)
    claim_upload.add_argument('REDACTED_1127', required=True)
    claim_upload.add_argument('REDACTED_1128', action='append', required=True)
    claim_upload.add_argument('REDACTED_1077', required=True)
    claim_upload.add_argument('REDACTED_1075', required=True)
    claim_upload.add_argument('REDACTED_1129', action='append', choices=['upload', 'cloud_verify', 'archive'], default=[])
    complete_upload = sub.add_parser('REDACTED_1130')
    complete_upload.add_argument('REDACTED_1066', required=True)
    complete_upload.add_argument('REDACTED_1131', required=True)
    complete_upload.add_argument('REDACTED_1123', action='append', required=True)
    complete_upload.add_argument('REDACTED_1112', required=True)
    cancel_upload = sub.add_parser('REDACTED_1132')
    cancel_upload.add_argument('REDACTED_1066', required=True)
    cancel_upload.add_argument('REDACTED_1131', required=True)
    cancel_upload.add_argument('REDACTED_1090', required=True)
    archive = sub.add_parser('archive')
    archive.add_argument('REDACTED_1066', required=True)
    archive.add_argument('REDACTED_1133', required=True)
    archive.add_argument('REDACTED_1087', action='store_true')
    archive.add_argument('REDACTED_1077', default='')
    archive.add_argument('REDACTED_1075', default='')
    return parser

def main() -> None:
    args = build_parser().parse_args()
    path = None
    if args.command == 'status':
        state = load_state(path)
        if args.verbose:
            result: Any = state
        else:
            active = state.get('active') if isinstance(state.get('active'), dict) else None
            result = {'active': {key: active.get(key) for key in ('name', 'root', 'stage', 'expected_count', 'opened_at', 'archived_at') if active and active.get(key) is not None} if active else None, 'parallel_packages': [{key: item.get(key) for key in ('name', 'root', 'stage', 'expected_count', 'opened_at') if item.get(key) is not None} for item in state.get('suspended_packages', []) if isinstance(item, dict)], 'claimed_delivery_uploads': sum((1 for item in state.get('delivery_upload_claims', []) if isinstance(item, dict) and item.get('status') == 'claimed')), 'archived_packages': len(state.get('package_archive_index', []))}
    elif args.command == 'start':
        result = start_package(args.package, args.root, args.expected_count, path=path)
    elif args.command == 'REDACTED_1069':
        result = set_output_target(args.package, args.target_count, path=path)
    elif args.command == 'REDACTED_1083':
        result = guard_source_download(args.package, args.local_root, path=path)
    elif args.command == 'REDACTED_1071':
        result = promote_render_owner(args.package, path=path)
    elif args.command == 'REDACTED_1072':
        result = handoff_blocked_render_owner(args.package, args.next_package, args.blocker, args.source, path=path)
    elif args.command == 'REDACTED_1076':
        result = preempt_render_owner(args.package, args.user_quote, args.source, path=path)
    elif args.command == 'REDACTED_1078':
        result = retire_rejected_local_exports(args.package, args.slots, args.user_quote, args.source, path=path)
    elif args.command == 'REDACTED_1085':
        result = activate_archived_rework(args.package, args.active_root, args.expected_count, args.user_quote, args.source, execute=args.execute, path=path)
    elif args.command == 'check':
        result = guard_package(args.package, args.operation, path=path)
    elif args.command == 'REDACTED_1089':
        result = reopen_editing(args.package, args.slots, args.reason, args.user_quote, args.source, path=path)
    elif args.command == 'REDACTED_1091':
        result = set_output_slots(args.package, args.slot, args.user_quote, args.source, path=path)
    elif args.command == 'REDACTED_1092':
        result = select_delivery_slots(args.package, args.slot, args.user_quote, args.source, path=path)
    elif args.command == 'REDACTED_1093':
        result = extend_accepted_output_set(args.package, args.additional_count, args.user_quote, args.source, allow_missing_delivered_files=args.allow_missing_delivered_files, path=path)
    elif args.command == 'REDACTED_1096':
        result = restore_completed_registration(args.package, args.readback_log, args.user_quote, args.source, execute=args.execute, path=path)
    elif args.command == 'REDACTED_1098':
        result = reset_output_set_after_upstream_change(args.package, args.slot, args.extra_slot, args.reason, args.user_quote, args.source, retire_current_artifacts=args.retire_current_artifacts, path=path)
    elif args.command == 'REDACTED_1102':
        result = correct_active_expected_count(args.package, args.expected_count, args.user_quote, args.source, path=path)
    elif args.command == 'REDACTED_1103':
        result = correct_package_identity(args.package, args.new_name, args.new_root, args.user_quote, args.source, path=path)
    elif args.command == 'REDACTED_1106':
        result = register_jianying_project(args.package, args.slot, args.draft_dir, transaction_dir=args.transaction, path=path)
    elif args.command == 'REDACTED_1109':
        checks = {name: name in set(args.check) for name in NATIVE_FINISH_CHECKS}
        result = record_native_finish(args.package, args.slot, checks, args.note, no_original_voice=args.no_original_voice, path=path)
    elif args.command == 'REDACTED_1113':
        result = record_exports(args.package, args.files, defer_cover=args.defer_cover, user_quote=args.user_quote, source=args.source, path=path)
    elif args.command == 'REDACTED_1115':
        result = refresh_export_covers(args.package, args.slots, args.user_quote, args.source, path=path)
    elif args.command == 'REDACTED_1116':
        result = record_technical_qa(args.package, slots=args.slots, path=path)
    elif args.command == 'REDACTED_1117':
        checks = {name: bool(getattr(args, name)) for name in VISUAL_QA_CHECKS}
        result = record_visual_qa(args.package, checks, args.note, slots=args.slots, path=path)
    elif args.command == 'accept':
        result = record_user_acceptance(args.package, args.user_quote, args.source, args.replace_user_quote, args.replace_source, path=path)
    elif args.command == 'REDACTED_1120':
        result = restore_retired_export_for_delivery(args.package, args.slot, args.user_quote, args.source, path=path)
    elif args.command == 'REDACTED_1121':
        result = record_cloud_verification(args.package, args.remote_path, args.remote_file, path=path)
    elif args.command == 'REDACTED_1125':
        result = cancel_package_rework(args.package, args.user_quote, args.source, path=path)
    elif args.command == 'REDACTED_1126':
        result = claim_delivery_upload(args.package, args.local_root, args.remote_root, args.upload, args.user_quote, args.source, args.scope or ('upload', 'cloud_verify'), path=path)
    elif args.command == 'REDACTED_1080':
        result = retire_mislocated_export(args.package, args.slot, args.file, args.user_quote, args.source, path=path)
    elif args.command == 'REDACTED_1130':
        result = complete_delivery_upload(args.package, args.claim_id, args.remote_file, args.note, path=path)
    elif args.command == 'REDACTED_1132':
        result = cancel_delivery_upload(args.package, args.claim_id, args.reason, path=path)
    elif args.command == 'archive':
        result = archive_package(args.package, args.archive_root, args.user_quote, args.source, execute=args.execute, path=path)
    else:
        raise GateError(f'REDACTED_1134{args.command}')
    if args.command == 'status' and getattr(args, 'verbose', False):
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    active = result.get('active') if isinstance(result, dict) else None
    requested_package = getattr(args, 'package', None)
    target_record = active
    if requested_package and isinstance(result, dict):
        target_record = next((item for item in [active, *result.get('suspended_packages', [])] if isinstance(item, dict) and item.get('name') == requested_package), active)
    compact = {'ok': True, 'command': args.command, 'package': requested_package or (active.get('name') if isinstance(active, dict) else None), 'stage': target_record.get('stage') if isinstance(target_record, dict) else None}
    if args.command == 'status' and isinstance(result, dict):
        compact['parallel_packages'] = [f"{item.get('name')}:{item.get('stage')}" for item in result.get('parallel_packages', []) if isinstance(item, dict)]
    for key in ('claim_id', 'window_id', 'token', 'archive_id', 'executed', 'verified_exports', 'slots', 'added_slots', 'protected_accepted_slots'):
        if isinstance(result, dict) and result.get(key) is not None:
            compact[key] = result[key]
    print(json.dumps({key: value for key, value in compact.items() if value is not None}, ensure_ascii=False))
if __name__ == '__main__':
    try:
        main()
    except GateError as exc:
        raise SystemExit(f'REDACTED_1135{exc}') from exc
