from __future__ import annotations
'REDACTED_3515'
import argparse
import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable
from PIL import Image, ImageDraw, ImageFont, ImageOps
try:
    from scripts.visual_framing import display_source_dimensions
except ImportError:
    from visual_framing import display_source_dimensions
try:
    from scripts.aheng_material_feedback import source_feedback, request_feedback
    from scripts import aheng_copy_authoring as model_authoring
    from scripts.aheng_incremental_work import adapt_saved_observations, observation_identity_matches, parse_incremental_work, resolve_required_material_information, source_semantic_identity, subset_observation_work_unit
    from scripts.aheng_material_inputs import index_request_identity, indexed_video_duration_us, indexed_audio_range_us, package_input_paths, approved_generated_visuals, validate_generated_visual_approval, normalized_visual_text, generated_approvals_by_source, generated_approval_for_interval, observed_generated_windows, partition_generated_window, combine_generated_candidates
    from scripts.aheng_media_inputs import MediaInputError, batch_cached_media_frames, cached_media_frame
    from scripts.index_store_materials_native import automatic_semantic_keywords, apply_semantic_timing_view, cached_coarse_speech_is_current, cached_semantic_review, inspect_media_metadata
    from scripts.aheng_prestory_roughcut import PrestoryRoughcutError, bind_contextual_take_review, resolved_contextual_take_review, source_start_retention_input, take_structure_review, RETAINED_TAKE_CLASSIFICATIONS, ABORTED_TAKE_VISUAL_POLICY, CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS, PRESTORY_ROUGHCUT_SCHEMA_VERSION, PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION, PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY, prestory_roughcut_is_current, prepare_prestory_roughcuts, restore_prestory_manifest, needs_material_body_review
    from scripts.aheng_runtime import package_operation_lease, process_failure_detail
    from scripts.aheng_speech_index import speech_processing_decision
    from scripts.aheng_speech_events import bind_saved_segment_semantics, resolve_segment_text, text_version, transcription_correction_range_valid, material_speech_source_range, original_sync_picture_range
    from scripts.aheng_time import seconds_to_us
    from scripts.aheng_stage_contracts import assert_current_stage, StageContractError, read_json, resolve_package, write_json_batch, material_rejection_path
    from scripts.content_package_gate import current_operation_for_package, finish_material_observation_call, reserve_material_observation_call
    from scripts.material_result_contract import FACT_GROUPS, MATERIAL_RESULT_CONTRACT_VERSION, MATERIAL_RESULT_SCHEMA, SPEAKER_GENDERS, SPEECH_ROLES, VISUAL_ROLE_CONTRACT, VISUAL_ROLES, MaterialResultContractError, build_material_result_schema, validate_material_result
    from scripts.material_source import ASSISTED_SPEECH_GUARD_US, MaterialSourceError, assert_material_observation_ready, fun_asr_semantic_binding, requires_storefront_contact_review, privacy_region_source_range, validate_fun_asr_primary_text, validate_material_source
except ImportError:
    from aheng_material_feedback import source_feedback, request_feedback
    import aheng_copy_authoring as model_authoring
    from aheng_incremental_work import adapt_saved_observations, observation_identity_matches, parse_incremental_work, resolve_required_material_information, source_semantic_identity, subset_observation_work_unit
    from aheng_material_inputs import index_request_identity, indexed_video_duration_us, indexed_audio_range_us, package_input_paths, approved_generated_visuals, validate_generated_visual_approval, normalized_visual_text, generated_approvals_by_source, generated_approval_for_interval, observed_generated_windows, partition_generated_window, combine_generated_candidates
    from aheng_media_inputs import MediaInputError, batch_cached_media_frames, cached_media_frame
    from index_store_materials_native import automatic_semantic_keywords, apply_semantic_timing_view, cached_coarse_speech_is_current, cached_semantic_review, inspect_media_metadata
    from aheng_prestory_roughcut import PrestoryRoughcutError, bind_contextual_take_review, resolved_contextual_take_review, source_start_retention_input, take_structure_review, RETAINED_TAKE_CLASSIFICATIONS, ABORTED_TAKE_VISUAL_POLICY, CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS, PRESTORY_ROUGHCUT_SCHEMA_VERSION, PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION, PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY, prestory_roughcut_is_current, prepare_prestory_roughcuts, restore_prestory_manifest, needs_material_body_review
    from aheng_runtime import package_operation_lease, process_failure_detail
    from aheng_speech_index import speech_processing_decision
    from aheng_speech_events import bind_saved_segment_semantics, resolve_segment_text, text_version, transcription_correction_range_valid, material_speech_source_range, original_sync_picture_range
    from aheng_time import seconds_to_us
    from aheng_stage_contracts import assert_current_stage, StageContractError, read_json, resolve_package, write_json_batch, material_rejection_path
    from content_package_gate import current_operation_for_package, finish_material_observation_call, reserve_material_observation_call
    from material_result_contract import FACT_GROUPS, MATERIAL_RESULT_CONTRACT_VERSION, MATERIAL_RESULT_SCHEMA, SPEAKER_GENDERS, SPEECH_ROLES, VISUAL_ROLE_CONTRACT, VISUAL_ROLES, MaterialResultContractError, build_material_result_schema, validate_material_result
    from material_source import ASSISTED_SPEECH_GUARD_US, MaterialSourceError, assert_material_observation_ready, fun_asr_semantic_binding, requires_storefront_contact_review, privacy_region_source_range, validate_fun_asr_primary_text, validate_material_source
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
INDEX_RELATIVE = Path('REDACTED_2136')
MATERIAL_DRAFT_RELATIVE = Path('REDACTED_3516')
MATERIAL_MODEL_RESULT_RELATIVE = Path('REDACTED_3517')
MATERIAL_REVISION_REQUEST_RELATIVE = Path('REDACTED_3518')
GAPS_RELATIVE = Path('REDACTED_3519')
REFERENCE_SUFFIXES = {'REDACTED_535', 'REDACTED_1255', 'REDACTED_454', 'REDACTED_3520', 'REDACTED_3521', 'REDACTED_3522'}
IMAGE_SUFFIXES = {'REDACTED_2633', 'REDACTED_3523', 'REDACTED_1010', 'REDACTED_3524'}
STORY_SPEECH_ROLES = {'host_delivery', 'merchant_answer', 'customer_dialogue', 'story_dialogue'}
MATERIAL_COMPILE_CONTRACT_VERSION = 21

def _source_audio_is_discarded(value: Any) -> bool:
    return isinstance(value, str) and value.startswith('discard_')
VISUAL_OBSERVATION_WINDOW_US = 2500000
MEDIA_BOUNDARY_TOLERANCE_US = 100000
MATERIAL_CONTACT_SHEET_COLUMNS = 2
MATERIAL_CONTACT_SHEET_ROWS = 3
MATERIAL_MAX_CONTACT_SHEETS = 12
MATERIAL_MAX_UNDERLYING_IMAGES = MATERIAL_MAX_CONTACT_SHEETS * MATERIAL_CONTACT_SHEET_COLUMNS * MATERIAL_CONTACT_SHEET_ROWS
MATERIAL_CONTACT_THUMB_SIZE = (320, 568)
MATERIAL_REOBSERVATION_CONTACT_THUMB_SIZE = (540, 960)
MATERIAL_REOBSERVATION_INPUT_VERSION = 1
MATERIAL_CONTACT_LABEL_HEIGHT = 36
PRODUCTION_DIRECTION_ONLY_FOOD_CLASSES = {'REDACTED_3525', 'REDACTED_3526', 'REDACTED_3527'}
PRODUCTION_DIRECTION_ONLY_FACE_CLASSES = {'REDACTED_3528', 'REDACTED_3529'}

class MaterialAuthoringError(RuntimeError):
    pass

class MaterialInputCapacityError(MaterialAuthoringError):
    pass

def _normalize_media_interval_end(end_us: int, duration_us: int) -> int:
    if duration_us >= 0 and duration_us < end_us <= duration_us + MEDIA_BOUNDARY_TOLERANCE_US:
        return duration_us
    return end_us

def _locator_boundary_us(locator: dict[str, Any], name: str) -> int:
    native = locator.get(f'{name}_us')
    if isinstance(native, int) and (not isinstance(native, bool)):
        return native
    canonical_aliases = {'suggested_source_start': 'source_start_us', 'suggested_source_end': 'source_end_us', 'detected_speech_start': 'detected_speech_start_us', 'detected_speech_end': 'detected_speech_end_us'}
    alias = locator.get(canonical_aliases.get(name, ''))
    if isinstance(alias, int) and (not isinstance(alias, bool)):
        return alias
    return seconds_to_us(locator[name])

def _write_runtime(package_root: Path, relative: Path, value: Any) -> Path:
    target = package_root / relative
    write_json_batch({target: value}, allowed_root=package_root / 'REDACTED_1301')
    return target

def _record_gap(package_root: Path, *, stage: str, reason: str, affected_sources: list[str] | None=None) -> None:
    path = package_root / GAPS_RELATIVE
    current: dict[str, Any] = {'schema_version': 1, 'gaps': []}
    if path.is_file():
        try:
            current = read_json(path)
        except (OSError, ValueError):
            pass
    gaps = current.setdefault('gaps', [])
    row = {'stage': stage, 'reason': reason, 'affected_sources': affected_sources or [], 'resolved': False}
    if row not in gaps:
        gaps.append(row)
    _write_runtime(package_root, GAPS_RELATIVE, current)

def _run(command: list[str], *, timeout: int | None) -> None:
    completed = subprocess.run(command, cwd=WORKSPACE_ROOT, text=True, encoding='utf-8', errors='replace', capture_output=True, check=False, timeout=timeout)
    if completed.returncode:
        raise MaterialAuthoringError(process_failure_detail(completed.stdout, completed.stderr))

def material_index_preparation(package_root: Path, index: dict[str, Any] | None, *, speech_need: str, semantic_keywords: list[str] | None=None) -> list[dict[str, Any]]:
    if index is None:
        return [{'kind': 'missing_index'}]
    if semantic_keywords is None:
        semantic_keywords = index.get('index_request', {}).get('semantic_keywords', [])
    expected = index_request_identity(package_root, semantic_keywords=semantic_keywords, model='medium', speech_guard_ms=250, dialect_lexicon=WORKSPACE_ROOT / 'config' / 'aheng_dialect_lexicon.json')
    gaps: list[dict[str, Any]] = []
    recorded_request = index.get('index_request')
    if isinstance(recorded_request, dict) and recorded_request.get('scope') == 'selected_speech_sources':
        gaps.append({'kind': 'partial_speech_index'})
    materials = index.get('materials')
    if not isinstance(materials, list) or any((not isinstance(row, dict) for row in materials)):
        return [*gaps, {'kind': 'invalid_index_entries'}]
    indexed = {str(row.get('relative_path', '')): row for row in materials}
    sources = {row['relative_path']: row for row in expected['sources']}
    if not sources:
        gaps.append({'kind': 'no_source_videos'})
    if len(indexed) != len(materials):
        gaps.append({'kind': 'duplicate_index_entries'})
    missing = sorted(sources.keys() - indexed.keys())
    unexpected = sorted(indexed.keys() - sources.keys())
    if missing:
        gaps.append({'kind': 'missing_source_entries', 'sources': missing})
    if unexpected:
        gaps.append({'kind': 'unexpected_source_entries', 'sources': unexpected})
    for relative in sorted(sources.keys() & indexed.keys()):
        row = indexed[relative]
        if any((row.get(key) != sources[relative][key] for key in ('bytes', 'modified_ns'))):
            gaps.append({'kind': 'source_identity_changed', 'source': relative})
            continue
        if indexed_video_duration_us(row) is None or not isinstance(row.get('has_audio'), bool):
            gaps.append({'kind': 'missing_media_metadata', 'source': relative})
        for gap in _speech_input_gaps(row, speech_need):
            gaps.append({**gap, 'source': relative})
    return gaps

def _source_cleanup_consumers(root: Path) -> list[Path]:
    try:
        from scripts.content_package_gate import load_state, _registered_package, _registered_draft_lock_proof
    except ImportError:
        from content_package_gate import load_state, _registered_package, _registered_draft_lock_proof
    record = _registered_package(load_state(), root)
    if record.get('stage') in {'user_accepted', 'cloud_verified', 'archived'} or record.get('evidence', {}).get('user_acceptance'):
        raise MaterialAuthoringError('REDACTED_3530')
    _registered_draft_lock_proof(record)
    consumers = [*root.glob('REDACTED_3531'), *root.glob('REDACTED_3532'), *root.glob('REDACTED_3533')]
    for project in record.get('evidence', {}).get('jianying_projects', {}).values():
        directory = Path(str(project['path']))
        if not directory.is_dir():
            raise MaterialAuthoringError(f'REDACTED_3534{directory}')
        drafts = [path for path in directory.rglob('REDACTED_1264') if path.is_file()]
        if not drafts:
            raise MaterialAuthoringError(f'REDACTED_3535{directory}')
        consumers.extend(drafts)
    return sorted(set(consumers))

def _cleanup_consumer_identity(paths: list[Path]) -> list[dict[str, Any]]:
    return [{'path': str(path), 'bytes': path.stat().st_size, 'modified_ns': path.stat().st_mtime_ns} for path in paths]

def _explicit_source_discard_matches(row: dict[str, Any]) -> bool:
    authorization = row.get('user_discard_authorization')
    snapshot = row.get('source_snapshot', {})
    return isinstance(authorization, dict) and authorization == {'scope': 'entire_source_audio_and_visual', 'source_identity': {key: snapshot.get(key) for key in ('relative_path', 'bytes', 'modified_ns')}, 'user_quote': row.get('user_quote')} and bool(str(row.get('user_quote', '')).strip())

def _recompile_after_source_deletions(root: Path, index: dict[str, Any]) -> dict[str, Any]:
    deleted = {str(row['source_snapshot']['relative_path']).replace('\\', '/').casefold() for row in index.get('source_deletions', []) if row.get('status') == 'deleted'}
    formal_path = root / 'REDACTED_1297' / 'materials.json'
    prior = read_json(formal_path)
    still_referenced = deleted.intersection((str(row.get('file', '')).replace('\\', '/').casefold() for row in prior.get('materials', [])))
    if not still_referenced:
        return {'materials': str(formal_path), 'model_calls': 0, 'already_rebuilt': True}
    last = index.get('source_deletions', [])[-1]
    if prior.get('workflow_rejection') != last.get('material_rejection'):
        raise MaterialAuthoringError('REDACTED_3536')
    old_objects = prior.get('material_observation_objects')
    if not isinstance(old_objects, dict):
        raise MaterialAuthoringError('REDACTED_3537')
    catalog = build_material_object_catalog(root, index)
    raw = {'artifact': copy.deepcopy(old_objects), 'blocker': []}
    removed_ids: set[str] = set()
    for field, group in (('source_observations', 'sources'), ('speech_locator_observations', 'speech_locators'), ('visual_interval_observations', 'visual_intervals')):
        old = raw['artifact'].get(field, {})
        if not isinstance(old, dict):
            raise MaterialAuthoringError(f'REDACTED_3538{field}')
        removed_ids.update(set(old) - set(catalog[group]))
        raw['artifact'][field] = {key: row for key, row in old.items() if key in catalog[group]}

    def retired_ref(ref: str) -> bool:
        value = str(ref)
        if value.removeprefix('REDACTED_3539') in removed_ids:
            return True
        return value.removeprefix('REDACTED_3540').replace('\\', '/').casefold() in deleted
    for link in raw['artifact'].get('fact_sources', []):
        link['source_refs'] = [ref for ref in link.get('source_refs', []) if not retired_ref(ref)]
    raw = _merge_incremental_material_returns([], base=raw, target_scopes=[])
    catalog = _catalog_for_material_result(catalog, raw)
    result = compile_materials(root, index, raw, attached_images=[], object_catalog=catalog, result_schema=build_material_result_schema(catalog))
    result = _carry_forward_explicit_transcript_revisions(root, result)
    result['material_authoring_inputs'] = {**copy.deepcopy(prior.get('material_authoring_inputs', {})), 'object_identities': copy.deepcopy(catalog.get('object_identities', {})), 'index': {'path': str(root / INDEX_RELATIVE), 'bytes': (root / INDEX_RELATIVE).stat().st_size, 'modified_ns': (root / INDEX_RELATIVE).stat().st_mtime_ns}}
    draft = _write_runtime(root, MATERIAL_DRAFT_RELATIVE, result)
    _run([sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_direction.py'), 'REDACTED_2345', 'REDACTED_1549', str(root), 'REDACTED_1550', root.name, 'REDACTED_1552', str(draft)], timeout=1200)
    return {'materials': str(formal_path), 'model_calls': 0, 'remaining_sources': len(index['materials'])}

def _resume_source_deletions(package_root: Path, index: dict[str, Any]) -> dict[str, Any]:
    root = package_root.resolve()
    records = index.get('source_deletions', [])
    if not any((row.get('status') == 'pending' for row in records)):
        return index
    consumers = _cleanup_consumer_identity(_source_cleanup_consumers(root))
    for row in records:
        if row.get('status') != 'pending':
            continue
        if row.get('consumer_identity') != consumers:
            raise MaterialAuthoringError('REDACTED_3541')
        ledger = read_json(root / 'REDACTED_1297' / 'materials.json')
        if ledger.get('workflow_rejection') != row.get('material_rejection'):
            raise MaterialAuthoringError('REDACTED_3542')
        snapshot = row['source_snapshot']
        relative = str(snapshot['relative_path'])
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or path == root or path.suffix.casefold() not in {'REDACTED_1051', 'REDACTED_1177', 'REDACTED_3543', 'REDACTED_3544', 'REDACTED_3545'}:
            raise MaterialAuthoringError(f'REDACTED_3546{relative}')
        if not str(row.get('user_quote', '')).strip():
            raise MaterialAuthoringError(f'REDACTED_3547{relative}')
        bound_item = {**snapshot, 'contextual_take_review': row.get('decision')}
        review = take_structure_review(bound_item)
        if not _explicit_source_discard_matches(row) and (not review or review.get('classification') != 'explicitly_aborted_source'):
            raise MaterialAuthoringError(f'REDACTED_3548{relative}')
        if path.exists():
            stat = path.stat()
            if stat.st_size != snapshot['bytes'] or stat.st_mtime_ns != snapshot['modified_ns']:
                raise MaterialAuthoringError(f'REDACTED_3549{relative}')
            path.unlink()
        if path.exists():
            raise MaterialAuthoringError(f'REDACTED_3550{relative}')
        index['materials'] = [item for item in index.get('materials', []) if str(item.get('relative_path', '')).casefold() != relative.casefold()]
        request = index.get('index_request', {})
        if isinstance(request.get('sources'), list):
            request['sources'] = [item for item in request['sources'] if str(item.get('relative_path', '')).casefold() != relative.casefold()]
        index['complete_mp4_count'] = len(index['materials'])
        index['prestory_roughcut_count'] = sum((bool(item.get('prestory_roughcut')) for item in index['materials']))
        row['status'] = 'deleted'
        row['deleted_at_ns'] = time.time_ns()
        write_json_batch({root / INDEX_RELATIVE: index}, allowed_root=root)
    return index

def delete_confirmed_sources(package_root: Path, *, source_files: list[str], user_quote: str, user_confirmed_discard: bool=False, dry_run: bool=False) -> dict[str, Any]:
    if not source_files or not user_quote.strip():
        raise MaterialAuthoringError('REDACTED_3551')
    root = package_root.resolve()
    index = read_json(root / INDEX_RELATIVE)
    if not dry_run:
        index = _resume_source_deletions(root, index)
    if not dry_run and index.get('source_deletions'):
        _recompile_after_source_deletions(root, index)
    materials = read_json(root / 'REDACTED_1297' / 'materials.json')
    if not dry_run and materials.get('workflow_rejection'):
        raise MaterialAuthoringError('REDACTED_3552')
    indexed = {str(row['relative_path']).casefold(): row for row in index['materials']}
    observed = {str(row['file']).casefold(): row for row in materials['materials']}
    pending = []
    already_deleted: list[str] = []
    blocked: list[dict[str, Any]] = []
    consumers = _source_cleanup_consumers(root)
    consumer_identity = _cleanup_consumer_identity(consumers)
    consumer_documents: list[tuple[Path, dict[str, Any]]] | None = None
    for requested in dict.fromkeys(source_files):
        path = (root / requested).resolve()
        if not path.is_relative_to(root) or path == root:
            raise MaterialAuthoringError(f'REDACTED_3553{requested}')
        relative = path.relative_to(root).as_posix()
        item = indexed.get(relative.casefold())
        observation = observed.get(relative.casefold(), {})
        if item is None:
            if not path.exists() and any((row.get('status') == 'deleted' and str(row.get('source_snapshot', {}).get('relative_path', '')).casefold() == relative.casefold() for row in index.get('source_deletions', []))):
                already_deleted.append(relative)
                continue
            raise MaterialAuthoringError(f'REDACTED_3554{relative}')
        decision = observation.get('contextual_take_review')
        review = take_structure_review({**item, 'contextual_take_review': decision})
        if not user_confirmed_discard and (not review or review.get('classification') != 'explicitly_aborted_source'):
            if dry_run:
                blocked.append({'source': relative, 'reason': 'not_confirmed_waste', 'references': []})
                continue
            raise MaterialAuthoringError(f'REDACTED_3555{relative}')
        if not user_confirmed_discard and any((str(row.get('source_id', '')).replace('\\', '/').casefold() == relative.casefold() for row in materials.get('visual_candidates', []))):
            if dry_run:
                blocked.append({'source': relative, 'reason': 'material_candidates_not_retired', 'references': []})
                continue
            raise MaterialAuthoringError(f'REDACTED_3556{relative}')
        needles = {relative.casefold(), str(path).replace('\\', '/').casefold()}

        def references(value: Any) -> bool:
            if isinstance(value, dict):
                evidence_fields = {'REDACTED_1349', 'workflow_inputs', 'REDACTED_1427', 'material_authoring_inputs', 'writing_context', 'reference_input', 'context_turn_ids', 'context_event_ids'}
                return any((references(child) for key, child in value.items() if key not in evidence_fields))
            if isinstance(value, list):
                return any((references(child) for child in value))
            if isinstance(value, str):
                normalized = value.replace('\\', '/').casefold()
                return normalized in needles or any((normalized.startswith('REDACTED_1953' + needle + '::') for needle in needles))
            return False
        if consumer_documents is None:
            consumer_documents = []
            for consumer in consumers:
                document = read_json(consumer)
                if consumer == root / 'REDACTED_1297' / 'source_story.json':
                    document = {key: value for key, value in document.items() if key != 'events'}
                consumer_documents.append((consumer, document))
            if _cleanup_consumer_identity(_source_cleanup_consumers(root)) != consumer_identity:
                raise MaterialAuthoringError('REDACTED_3557')
        used_by = [str(consumer) for consumer, document in consumer_documents if references(document)]
        if used_by:
            if dry_run:
                blocked.append({'source': relative, 'reason': 'active_references', 'references': used_by})
                continue
            raise MaterialAuthoringError(f'REDACTED_3558{relative}: {used_by}')
        stat = path.stat()
        if stat.st_size != item['bytes'] or stat.st_mtime_ns != item['modified_ns']:
            raise MaterialAuthoringError(f'REDACTED_3559{relative}')
        pending.append({'status': 'pending', 'source_snapshot': copy.deepcopy(item), 'decision': copy.deepcopy(decision), 'user_quote': user_quote, 'consumer_identity': consumer_identity, 'prepared_at_ns': time.time_ns()})
        if user_confirmed_discard:
            pending[-1]['user_discard_authorization'] = {'scope': 'entire_source_audio_and_visual', 'source_identity': {key: item.get(key) for key in ('relative_path', 'bytes', 'modified_ns')}, 'user_quote': user_quote}
    if dry_run:
        return {'dry_run': True, 'ready': [row['source_snapshot']['relative_path'] for row in pending], 'blocked': blocked, 'already_deleted': already_deleted, 'materials_rejected': bool(materials.get('workflow_rejection')), 'deleted': []}
    if not pending:
        return {'deleted': [], 'already_deleted': already_deleted, 'remaining_sources': len(index['materials'])}
    try:
        from scripts.aheng_stage_contracts import reject_stage
    except ImportError:
        from aheng_stage_contracts import reject_stage
    reject_stage(root, 'materials', ['A'], reason='REDACTED_3560' + ', '.join(source_files), source=user_quote)
    rejection = read_json(root / 'REDACTED_1297' / 'materials.json')['workflow_rejection']
    for row in pending:
        row['material_rejection'] = copy.deepcopy(rejection)
    index.setdefault('source_deletions', []).extend(pending)
    write_json_batch({root / INDEX_RELATIVE: index}, allowed_root=root)
    index = _resume_source_deletions(root, index)
    rebuilt = _recompile_after_source_deletions(root, index)
    return {'deleted': [row['source_snapshot']['relative_path'] for row in pending], 'already_deleted': already_deleted, 'material_rebuild': rebuilt, 'remaining_sources': len(index['materials'])}

def register_source_start_retention(package_root: Path, *, source_files: list[str], user_quote: str, operation_id: str, dry_run: bool=False) -> dict[str, Any]:
    operation = current_operation_for_package(package_root)
    if not operation_id or operation.get('operation_id') != operation_id:
        raise MaterialAuthoringError('REDACTED_3561')
    if not source_files or not user_quote.strip():
        raise MaterialAuthoringError('REDACTED_3562')
    if committed_materials_available(package_root):
        raise MaterialAuthoringError('REDACTED_3563')
    index_path = package_root / INDEX_RELATIVE
    index = read_json(index_path)
    by_path = {str(row['relative_path']): row for row in index.get('materials', [])}
    writes: dict[Path, Any] = {}
    output_dir = index_path.parent / 'REDACTED_3564'
    for relative in dict.fromkeys(source_files):
        if relative not in by_path:
            raise MaterialAuthoringError(f'REDACTED_3565{relative}')
        item = by_path[relative]
        source = (package_root / relative).resolve()
        if not source.is_relative_to(package_root.resolve()):
            raise MaterialAuthoringError('REDACTED_3566')
        stat = source.stat()
        if stat.st_size != item.get('bytes') or stat.st_mtime_ns != item.get('modified_ns'):
            raise MaterialAuthoringError(f'REDACTED_3567{relative}')
        restore_prestory_manifest(package_root, output_dir, item)
        identity = source_start_retention_input(item)
        retained = {'mode': 'retain_source_start', 'input': identity, 'user_quote': user_quote, 'operation_id': operation_id}
        saved = {**(item.get('prestory_roughcut') or {}), 'source_identity': identity['source'], 'source_start_retention': retained}
        item['prestory_roughcut'] = saved
        resolved_contextual_take_review(item, item.get('contextual_take_review'))
        saved['take_structure_review'] = copy.deepcopy(take_structure_review(item))
        path = (output_dir / Path(relative).parent / f'{source.name}_roughcut.mp4').with_suffix('REDACTED_454')
        writes[path] = saved
    writes[index_path] = index
    if not dry_run:
        write_json_batch(writes, allowed_root=package_root / 'REDACTED_1301')
    return {'ok': True, 'registration_only': True, 'dry_run': dry_run, 'source_count': len(set(source_files)), 'operation_id': operation_id, 'resume_from': 'materials', 'model_calls': 0, 'asr_calls': 0}

def ensure_index(package_root: Path, *, semantic_keywords: list[str], max_parallel_semantic_batches: int, timeout_seconds: int, speech_need: str='auto') -> tuple[dict[str, Any], dict[str, Any]]:
    index_path = package_root / INDEX_RELATIVE
    if index_path.is_file():
        existing = _resume_source_deletions(package_root, read_json(index_path))
        if existing.get('source_deletions'):
            _recompile_after_source_deletions(package_root, existing)
        materials = existing.get('materials')
        restored_semantic_views = 0
        effective_keywords = automatic_semantic_keywords(package_root, semantic_keywords)
        if isinstance(materials, list):
            for item in materials:
                if not isinstance(item, dict):
                    continue
                relative = str(item.get('relative_path', '')).strip()
                source = package_root / relative
                if not relative or not source.is_file():
                    continue
                source_stat = source.stat()
                if item.get('bytes') != source_stat.st_size or item.get('modified_ns') != source_stat.st_mtime_ns:
                    continue
                review = item.get('semantic_transcription_review')
                if isinstance(review, dict) and review.get('status') == 'accepted':
                    restored_semantic_views += int(apply_semantic_timing_view(item))
                    continue
                saved_review = cached_semantic_review(index_path.parent, relative, keywords=effective_keywords, source=source) if relative else None
                if saved_review is not None:
                    item['semantic_transcription_review'] = saved_review
                    apply_semantic_timing_view(item)
                    restored_semantic_views += 1
        if restored_semantic_views:
            write_json_batch({index_path: existing}, allowed_root=package_root / 'REDACTED_1301')
        if not material_index_preparation(package_root, existing, speech_need=speech_need, semantic_keywords=semantic_keywords):
            return (existing, {'index_reused': True, 'indexer_invoked': False})
    command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'index_store_materials_native.py'), 'REDACTED_3568', str(package_root), 'REDACTED_3569', str(package_root / 'REDACTED_1301' / 'REDACTED_1954'), 'REDACTED_3570', str(max_parallel_semantic_batches), 'REDACTED_3571', str(timeout_seconds), 'REDACTED_3572', speech_need]
    for keyword in semantic_keywords:
        command.extend(('REDACTED_3573', keyword))
    _run(command, timeout=None)
    if not index_path.is_file():
        raise MaterialAuthoringError('REDACTED_3574')
    index = read_json(index_path)
    gaps = material_index_preparation(package_root, index, speech_need=speech_need, semantic_keywords=semantic_keywords)
    if gaps:
        raise MaterialAuthoringError(f'REDACTED_3575{gaps}')
    return (index, {'index_reused': False, 'indexer_invoked': True})

def _speech_input_gaps(item: dict[str, Any], speech_need: str) -> list[dict[str, Any]]:
    need = str(speech_need).strip().casefold()
    if need in {'visual_only', 'reuse_only', 'auto'}:
        return []
    if need not in {'full_dialogue', 'fact_source'}:
        return [{'kind': 'unsupported_speech_need', 'speech_need': speech_need}]
    if item.get('has_audio') is not True:
        return []
    activity = item.get('speech_activity_review', {})
    receipt = item.get('REDACTED_1957')
    receipt = receipt if isinstance(receipt, dict) else {}
    decision = speech_processing_decision(activity if isinstance(activity, dict) else {}, need, cached_transcript_available=receipt.get('status') == 'accepted')
    if decision == 'skip':
        return []
    if cached_coarse_speech_is_current(item):
        return []
    gaps = []
    semantic = item.get('semantic_transcription_review')
    semantic = semantic if isinstance(semantic, dict) else {}
    locator = item.get('speech_locator_review')
    locator = locator if isinstance(locator, dict) else {}
    if semantic.get('status') != 'accepted':
        gaps.append({'kind': 'missing_semantic_transcription', 'status': semantic.get('status'), 'error': semantic.get('error', '')})
    if receipt.get('status') != 'accepted':
        gaps.append({'kind': 'speech_timing_gap', 'status': receipt.get('status'), 'error': receipt.get('error', '')})
    elif not isinstance(locator.get('segments'), list):
        gaps.append({'kind': 'missing_speech_locator'})
    return gaps

def _validated_model_result(result: dict[str, Any], schema: dict[str, Any] | None=None) -> dict[str, Any]:
    result = copy.deepcopy(result)
    if schema is None or 'food_framing' in schema.get('REDACTED_1579', {}).get('REDACTED_3576', {}).get('properties', {}):
        for row in result.get('artifact', {}).get('visual_interval_observations', {}).values():
            if isinstance(row, dict):
                row.setdefault('food_framing', None)
    if schema is None or 'lighting' in schema.get('REDACTED_1579', {}).get('REDACTED_3576', {}).get('properties', {}):
        for row in result.get('artifact', {}).get('visual_interval_observations', {}).values():
            if isinstance(row, dict):
                row.setdefault('lighting', None)
    for row in result.get('artifact', {}).get('source_observations', {}).values():
        if isinstance(row, dict):
            row.setdefault('contextual_take_review', None)
            row.setdefault('writing_replaced_by', None)
    try:
        if schema and schema.get('REDACTED_3577') == 'material_observations_model_v2':
            try:
                from scripts.material_result_contract import material_result_from_model
            except ImportError:
                from material_result_contract import material_result_from_model
            return material_result_from_model(result, schema)
        return validate_material_result(result, schema)
    except MaterialResultContractError as exc:
        raise MaterialAuthoringError(f'REDACTED_3578{exc}') from exc

def render_prestory_roughcuts(package_root: Path, index: dict[str, Any] | None=None, *, required_source_ids: set[str] | None=None) -> tuple[dict[str, Any], dict[str, Any]]:
    index_path = package_root / INDEX_RELATIVE
    current = index if index is not None else read_json(index_path)
    requested = {str(value).replace('\\', '/').casefold() for value in required_source_ids or set() if str(value).strip()}
    if not requested:
        return (current, {'source_count': 0, 'index_reused': True, 'manifest_reused': [], 'proxy_reused': [], 'proxy_rendered': [], 'reason': 'no_current_consumer_requires_proxy'})
    selected = [row for row in current.get('materials', []) if isinstance(row, dict) and str(row.get('relative_path', '')).replace('\\', '/').casefold() in requested]
    missing = sorted(requested - {str(row.get('relative_path', '')).replace('\\', '/').casefold() for row in selected})
    if missing:
        raise MaterialAuthoringError(f'REDACTED_3579{missing}')
    if all((prestory_roughcut_is_current(row, source_path=package_root / str(row.get('relative_path', ''))) for row in selected if isinstance(row, dict))):
        return (current, {'source_count': len(selected), 'index_reused': True, 'manifest_reused': [str(row.get('relative_path', '')) for row in selected], 'proxy_reused': [str(row.get('relative_path', '')) for row in selected], 'proxy_rendered': []})
    report = prepare_prestory_roughcuts(package_root, current.get('materials', []), index_path.parent / 'REDACTED_3564', max_workers=1, consumer_source_ids={str(row.get('relative_path', '')) for row in selected})
    index = current
    index['prestory_roughcut_count'] = sum((1 for item in index.get('materials', []) if item.get('prestory_roughcut', {}).get('status') == 'ready'))
    index['story_viewing_ready'] = bool(index.get('materials')) and all((item.get('prestory_roughcut', {}).get('status') == 'ready' for item in index.get('materials', [])))
    _write_runtime(package_root, INDEX_RELATIVE, index)
    pending = [str(item.get('relative_path', '')) for item in selected if item.get('prestory_roughcut', {}).get('status') != 'ready']
    if pending:
        _record_gap(package_root, stage='prestory_roughcut', reason='REDACTED_3580', affected_sources=pending)
    return (index, report)

def _package_references(package_root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    text_budget = 120000
    for path in package_input_paths(package_root, REFERENCE_SUFFIXES | IMAGE_SUFFIXES):
        relative = path.relative_to(package_root)
        suffix = path.suffix.casefold()
        row: dict[str, Any] = {'path': relative.as_posix(), 'bytes': path.stat().st_size, 'modified_ns': path.stat().st_mtime_ns, 'kind': 'image' if suffix in IMAGE_SUFFIXES else 'text'}
        if suffix in REFERENCE_SUFFIXES and text_budget > 0:
            try:
                text = path.read_text(encoding='utf-8-sig')
            except (OSError, UnicodeError):
                text = ''
            row['text'] = text[:text_budget]
            text_budget -= len(row['text'])
        rows.append(row)
    return rows

def _indexed_source_frame_records(source: dict[str, Any]) -> list[dict[str, Any]]:
    records = source.get('frame_sampling', {}).get('REDACTED_3494', [])
    current = [copy.deepcopy(row) for row in records if isinstance(row, dict) and str(row.get('path', '')).strip() and Path(str(row.get('path', ''))).is_file()] if isinstance(records, list) else []
    if current:
        return current
    legacy_paths = [str(value) for value in source.get('frames', []) if str(value).strip() and Path(str(value)).is_file()]
    single = str(source.get('frame', '')).strip()
    if not legacy_paths and single and Path(single).is_file():
        legacy_paths = [single]
    duration_us = int(source.get('duration_us', 0) or 0)
    count = len(legacy_paths)
    return [{'path': path, 'requested_at_us': round(duration_us * index / (count + 1)), 'actual_at_us': round(duration_us * index / (count + 1)), 'time_precision': 'legacy_indexed_frame_estimated_position'} for index, path in enumerate(legacy_paths, start=1)]

def _source_interval_intersections(timeline_map: list[dict[str, Any]], start_us: int, end_us: int) -> list[tuple[int, int]]:
    pieces = [(max(start_us, int(row['source_start_us'])), min(end_us, int(row['source_end_us']))) for row in timeline_map if isinstance(row, dict) and isinstance(row.get('source_start_us'), int) and isinstance(row.get('source_end_us'), int)]
    return [(left, right) for left, right in pieces if left < right]

def _material_image_plan(package_root: Path, index: dict[str, Any], *, source_ids: set[str] | None=None, source_samples: dict[str, list[dict[str, Any]]] | None=None, source_intervals: dict[str, list[dict[str, Any]]] | None=None, high_resolution_reobservation: bool=False) -> dict[str, Any]:
    references = [{'path': str((package_root / row['path']).resolve()), 'reference_id': f'REDACTED_3581{index:03d}', 'relative_path': str(row['path']), 'bytes': int(row['bytes']), 'modified_ns': int(row['modified_ns'])} for index, row in enumerate(_package_references(package_root), start=1) if row['kind'] == 'image' and (package_root / row['path']).is_file()]
    roughcut_frames: list[dict[str, Any]] = []
    wanted = {str(value).replace('\\', '/').casefold() for value in source_ids or set()}
    samples_by_source = {str(source).replace('\\', '/').casefold(): [copy.deepcopy(row) for row in rows if isinstance(row, dict)] for source, rows in (source_samples or {}).items()}
    intervals_by_source = {str(source).replace('\\', '/').casefold(): rows for source, rows in (source_intervals or {}).items()}
    for item in index.get('materials', []):
        if not isinstance(item, dict):
            continue
        relative = str(item.get('relative_path', '')).replace('\\', '/')
        if wanted and relative.casefold() not in wanted:
            continue
        roughcut = item.get('prestory_roughcut', {})
        if not isinstance(roughcut, dict):
            roughcut = {}
        proxy = roughcut.get('proxy', {})
        proxy_path = Path(str(proxy.get('path', ''))).expanduser().resolve()
        proxy_duration_us = int(proxy.get('duration_us', 0) or 0)
        timeline_map = roughcut.get('timeline_map', [])
        requested_samples = samples_by_source.get(relative.casefold(), [])
        if roughcut.get('status') == 'ready' and prestory_roughcut_is_current(item, source_path=package_root / relative) and proxy_path.is_file() and (proxy_duration_us > 0) and isinstance(timeline_map, list) and timeline_map:
            token = zlib.crc32(relative.encode('utf-8')) & 4294967295
            sample_points: list[tuple[int, int, str]] = []
            for record in requested_samples:
                source_at_us = int(record.get('actual_at_us', -1))
                roughcut_at_us = _source_to_roughcut_us(timeline_map, source_at_us)
                if roughcut_at_us is not None:
                    sample_points.append((roughcut_at_us, source_at_us, f's{source_at_us:012d}'))
            for interval in intervals_by_source.get(relative.casefold(), []):
                start, end = (int(interval['source_start_us']), int(interval['source_end_us']))
                if any((start <= point[1] < end for point in sample_points)):
                    continue
                available = _source_interval_intersections(timeline_map, start, end)
                if not available:
                    raise MaterialAuthoringError(f"REDACTED_3582{interval.get('interval_id', '')}REDACTED_193{relative}REDACTED_3583")
                left, right = max(available, key=lambda pair: (pair[1] - pair[0], -pair[0]))
                source_at_us = (left + right) // 2
                sample_points.append((_source_to_roughcut_us(timeline_map, source_at_us), source_at_us, f's{source_at_us:012d}'))
            if not sample_points:
                for ratio in (0.05, 0.2, 0.4, 0.6, 0.8, 0.95):
                    roughcut_at_us = min(proxy_duration_us - 1, max(0, round(proxy_duration_us * ratio)))
                    sample_points.append((roughcut_at_us, _roughcut_to_source_us(timeline_map, roughcut_at_us), f'r{round(ratio * 100):02d}'))
            seen_proxy_points: set[tuple[int, int]] = set()
            for roughcut_at_us, source_at_us, sample_token in sample_points:
                point_identity = (roughcut_at_us, source_at_us)
                if point_identity in seen_proxy_points:
                    continue
                seen_proxy_points.add(point_identity)
                roughcut_frames.append({'source': relative, 'proxy': str(proxy_path), 'proxy_bytes': proxy_path.stat().st_size, 'proxy_modified_ns': proxy_path.stat().st_mtime_ns, 'time_us': roughcut_at_us, 'requested_at_us': source_at_us, 'actual_at_us': source_at_us, 'input_kind': 'prestory_roughcut_proxy_frame', 'time_precision': 'roughcut_timeline_map_to_source_us', 'output': str(package_root / 'REDACTED_1301' / 'REDACTED_1954' / 'REDACTED_3584' / f'{token:REDACTED_3585}-{sample_token}REDACTED_2633')})
            continue
        raise MaterialAuthoringError(f'REDACTED_3586{relative}REDACTED_3587')
    return {'schema_version': 2, 'fixed_pages': [], 'source_frames': [], 'roughcut_frames': roughcut_frames, 'reference_images': references, **({'contact_thumb_size': list(MATERIAL_REOBSERVATION_CONTACT_THUMB_SIZE), 'visual_reobservation_input_version': MATERIAL_REOBSERVATION_INPUT_VERSION} if high_resolution_reobservation else {})}

def _material_contact_sheet_specs(plan: dict[str, Any]) -> list[dict[str, Any]]:
    raw_thumb_size = plan.get('contact_thumb_size', MATERIAL_CONTACT_THUMB_SIZE)
    if not isinstance(raw_thumb_size, (list, tuple)) or len(raw_thumb_size) != 2 or any((not isinstance(value, int) or value <= 0 for value in raw_thumb_size)):
        raise MaterialAuthoringError('REDACTED_3588')
    thumb_size = (int(raw_thumb_size[0]), int(raw_thumb_size[1]))
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()
    for row in plan.get('roughcut_frames', []):
        if not isinstance(row, dict):
            continue
        source = str(row.get('source', '')).replace('\\', '/')
        actual_at_us = int(row.get('actual_at_us', -1))
        identity = (source.casefold(), actual_at_us)
        if not source or actual_at_us < 0 or identity in seen:
            continue
        seen.add(identity)
        rows.append(row)
    rows.sort(key=lambda row: (str(row.get('source', '')).replace('\\', '/').casefold(), int(row.get('actual_at_us', -1)), str(row.get('output', row.get('path', '')))))
    per_page = MATERIAL_CONTACT_SHEET_COLUMNS * MATERIAL_CONTACT_SHEET_ROWS
    specs: list[dict[str, Any]] = []
    for offset in range(0, len(rows), per_page):
        page_rows = rows[offset:offset + per_page]
        row_count = (len(page_rows) + MATERIAL_CONTACT_SHEET_COLUMNS - 1) // MATERIAL_CONTACT_SHEET_COLUMNS
        specs.append({'sources': list(dict.fromkeys((str(row.get('source', '')).replace('\\', '/') for row in page_rows))), 'frames': page_rows, 'thumb_size': thumb_size, 'columns': MATERIAL_CONTACT_SHEET_COLUMNS, 'label_height': MATERIAL_CONTACT_LABEL_HEIGHT, 'width': thumb_size[0] * MATERIAL_CONTACT_SHEET_COLUMNS, 'height': (thumb_size[1] + MATERIAL_CONTACT_LABEL_HEIGHT) * row_count})
    return specs

def _reference_image_rows(plan: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, value in enumerate(plan.get('reference_images', []), start=1):
        row = copy.deepcopy(value) if isinstance(value, dict) else {'path': str(value)}
        path = str(row.get('path', '')).strip()
        normalized = path.replace('\\', '/').casefold()
        if not path or normalized in seen:
            continue
        seen.add(normalized)
        row['path'] = path
        row.setdefault('reference_id', f'REDACTED_3589{index:03d}')
        rows.append(row)
    return rows

def _material_reference_contact_sheet_specs(plan: dict[str, Any]) -> list[dict[str, Any]]:
    rows = _reference_image_rows(plan)
    per_page = MATERIAL_CONTACT_SHEET_COLUMNS * MATERIAL_CONTACT_SHEET_ROWS
    specs: list[dict[str, Any]] = []
    for offset in range(0, len(rows), per_page):
        page_rows = [{**copy.deepcopy(row), 'cell_ref': f'R{offset + index + 1:03d}'} for index, row in enumerate(rows[offset:offset + per_page])]
        row_count = (len(page_rows) + MATERIAL_CONTACT_SHEET_COLUMNS - 1) // MATERIAL_CONTACT_SHEET_COLUMNS
        specs.append({'frames': page_rows, 'width': MATERIAL_CONTACT_THUMB_SIZE[0] * MATERIAL_CONTACT_SHEET_COLUMNS, 'height': (MATERIAL_CONTACT_THUMB_SIZE[1] + MATERIAL_CONTACT_LABEL_HEIGHT) * row_count})
    return specs

def _roughcut_to_source_us(timeline_map: list[dict[str, Any]], roughcut_at_us: int) -> int:
    rows = [row for row in timeline_map if isinstance(row, dict)]
    if not rows:
        raise MaterialAuthoringError('REDACTED_3590')
    for row in rows:
        rough_start = int(row.get('roughcut_start_us', 0))
        rough_end = int(row.get('roughcut_end_us', 0))
        if rough_start <= roughcut_at_us < rough_end:
            return int(row.get('source_start_us', 0)) + (roughcut_at_us - rough_start)
    last = rows[-1]
    if roughcut_at_us == int(last.get('roughcut_end_us', -1)):
        return int(last.get('source_end_us', 0))
    last_roughcut_end_us = int(last.get('roughcut_end_us', -1))
    if last_roughcut_end_us < roughcut_at_us <= last_roughcut_end_us + MEDIA_BOUNDARY_TOLERANCE_US:
        return max(int(last.get('source_start_us', 0)), int(last.get('source_end_us', 0)) - 1)
    raise MaterialAuthoringError(f'REDACTED_3591{roughcut_at_us}')

def _source_to_roughcut_us(timeline_map: list[dict[str, Any]], source_at_us: int) -> int | None:
    for row in timeline_map:
        if not isinstance(row, dict):
            continue
        source_start = int(row.get('source_start_us', 0))
        source_end = int(row.get('source_end_us', 0))
        if source_start <= source_at_us < source_end:
            return int(row.get('roughcut_start_us', 0)) + (source_at_us - source_start)
    return None

def _decoded_interval_has_coverage(interval: dict[str, Any], actual_source_points: set[int]) -> bool:
    start_us = int(interval['source_start_us'])
    end_us = int(interval['source_end_us'])
    return any((start_us - MEDIA_BOUNDARY_TOLERANCE_US <= at <= end_us + MEDIA_BOUNDARY_TOLERANCE_US for at in actual_source_points))

def _decoded_frame_belongs_to_interval(interval: dict[str, Any], frame: dict[str, Any]) -> bool:
    actual_at_us = int(frame.get('actual_at_us', -1))
    if int(interval['source_start_us']) <= actual_at_us < int(interval['source_end_us']):
        return True
    requested_at_us = int(frame.get('requested_at_us', -1))
    return int(interval['source_start_us']) <= requested_at_us < int(interval['source_end_us']) and _decoded_interval_has_coverage(interval, {actual_at_us})

def _prestory_proxy_relative(package_root: Path, proxy: Path) -> str:
    logical_root = Path(os.path.abspath(os.fspath(package_root)))
    logical_proxy = Path(os.path.abspath(os.fspath(proxy)))
    try:
        relative = logical_proxy.relative_to(logical_root)
    except ValueError as exc:
        runtime_logical = logical_root / 'REDACTED_1301'
        try:
            runtime_relative = proxy.resolve().relative_to(runtime_logical.resolve())
        except ValueError:
            raise MaterialAuthoringError(f'REDACTED_3592{proxy}') from exc
        relative = Path('REDACTED_1301') / runtime_relative
    allowed = Path('REDACTED_1301') / 'REDACTED_1954' / 'REDACTED_3564'
    if not relative.is_relative_to(allowed):
        raise MaterialAuthoringError(f'REDACTED_3593{proxy}')
    return relative.as_posix()

def _material_images(package_root: Path, index: dict[str, Any], *, plan: dict[str, Any] | None=None, namespace: str) -> list[Path]:
    plan = plan or _material_image_plan(package_root, index)
    if plan.get('privacy_frames'):
        return _privacy_frame_images(package_root, plan, namespace)
    if plan.get('fixed_pages') or plan.get('source_frames'):
        raise MaterialAuthoringError('REDACTED_3594')
    package_root = package_root.resolve()
    frame_paths: dict[tuple[str, int], Path] = {}
    missing_requests: list[tuple[str, int]] = []
    intervals = plan.get('visual_intervals', [])
    indexed = {str(row.get('relative_path', '')).replace('\\', '/').casefold(): row for row in index.get('materials', [])}
    allowed_ranges: dict[tuple[str, int], tuple[int, int]] = {}
    for row in plan.get('roughcut_frames', []):
        if not isinstance(row, dict):
            continue
        proxy_path = Path(str(row['proxy']))
        frame_path = Path(str(row['output']))
        try:
            proxy_relative = _prestory_proxy_relative(package_root, proxy_path)
            time_us = int(row['time_us'])
            key = (proxy_relative, time_us)
            if intervals:
                source = str(row['source']).replace('\\', '/').casefold()
                manifest = indexed.get(source, {}).get('prestory_roughcut', {})
                if Path(str(manifest.get('proxy', {}).get('path', ''))).resolve() != proxy_path.resolve():
                    raise MaterialAuthoringError(f'REDACTED_3595{source}')
                segment = next((part for part in manifest.get('timeline_map', []) if int(part['roughcut_start_us']) <= time_us < int(part['roughcut_end_us'])), None)
                if segment is None:
                    raise MaterialAuthoringError(f'REDACTED_3596{source}@{time_us}')
                left, right = (int(segment['roughcut_start_us']), int(segment['roughcut_end_us']))
                source_at = _roughcut_to_source_us(manifest['timeline_map'], time_us)
                for interval in intervals:
                    if str(interval['source']).replace('\\', '/').casefold() == source and int(interval['source_start_us']) <= source_at < int(interval['source_end_us']):
                        offset = int(segment['roughcut_start_us']) - int(segment['source_start_us'])
                        left = max(int(segment['roughcut_start_us']), int(interval['source_start_us']) + offset - MEDIA_BOUNDARY_TOLERANCE_US)
                        right = min(int(segment['roughcut_end_us']), int(interval['source_end_us']) + offset + MEDIA_BOUNDARY_TOLERANCE_US)
                if key in allowed_ranges:
                    left = max(left, allowed_ranges[key][0])
                    right = min(right, allowed_ranges[key][1])
                allowed_ranges[key] = (left, right)
            if not intervals and frame_path.is_file() and (frame_path.stat().st_size > 0) and (frame_path.stat().st_mtime_ns >= proxy_path.stat().st_mtime_ns):
                frame_paths[key] = frame_path
            else:
                missing_requests.append(key)
        except (OSError, KeyError, ValueError) as exc:
            raise MaterialAuthoringError(f"REDACTED_3597{row.get('source', '')}REDACTED_3598{exc}") from exc
    if missing_requests:
        try:
            decoded = batch_cached_media_frames(package_root, missing_requests, allowed_ranges=allowed_ranges)['frames']
            frame_paths.update({key: Path(str(decoded[key]['path'])) for key in set(missing_requests)})
        except (MediaInputError, OSError, KeyError, TypeError, ValueError) as exc:
            raise MaterialAuthoringError(f'REDACTED_3599{exc}') from exc
    if intervals:
        actual_by_source: dict[str, set[int]] = {}
        for row in plan['roughcut_frames']:
            source = str(row['source']).replace('\\', '/').casefold()
            manifest = indexed.get(source, {}).get('prestory_roughcut', {})
            if Path(str(manifest.get('proxy', {}).get('path', ''))).resolve() != Path(row['proxy']).resolve():
                raise MaterialAuthoringError(f'REDACTED_3595{source}')
            key = (_prestory_proxy_relative(package_root, Path(row['proxy'])), int(row['time_us']))
            actual = _roughcut_to_source_us(manifest['timeline_map'], int(decoded[key]['actual_at_us']))
            row['actual_at_us'] = actual
            row['output'] = str(decoded[key]['path'])
            row['time_precision'] = 'decoded_proxy_pts_to_source_us'
            actual_by_source.setdefault(source, set()).add(actual)
        for interval in intervals:
            source = str(interval['source']).replace('\\', '/').casefold()
            if not _decoded_interval_has_coverage(interval, actual_by_source.get(source, set())):
                raise MaterialAuthoringError(f"REDACTED_3600{interval['interval_id']}REDACTED_3601")
    pages: list[Path] = []
    font_path = Path('REDACTED_3602')
    font = ImageFont.truetype(str(font_path), 16) if font_path.is_file() else ImageFont.load_default()
    contact_root = package_root / 'REDACTED_1301' / 'REDACTED_1954' / 'REDACTED_3584' / 'REDACTED_3603' / namespace
    for page_index, spec in enumerate(_material_contact_sheet_specs(plan), start=1):
        thumb_size = tuple(spec['thumb_size'])
        columns = int(spec['columns'])
        label_height = int(spec['label_height'])
        page_path = contact_root / f'REDACTED_2632{page_index:03d}REDACTED_2633'
        page_path.parent.mkdir(parents=True, exist_ok=True)
        sheet = Image.new('RGB', (int(spec['width']), int(spec['height'])), (16, 16, 16))
        draw = ImageDraw.Draw(sheet)
        try:
            for index, row in enumerate(spec['frames']):
                proxy_relative = _prestory_proxy_relative(package_root, Path(str(row['proxy'])))
                frame_path = frame_paths[proxy_relative, int(row['time_us'])]
                with Image.open(frame_path) as opened:
                    thumb = ImageOps.contain(opened.convert('RGB'), thumb_size, method=Image.Resampling.LANCZOS)
                column = index % columns
                line = index // columns
                x = column * thumb_size[0]
                y = line * (thumb_size[1] + label_height)
                cell = Image.new('RGB', thumb_size, (16, 16, 16))
                cell.paste(thumb, ((thumb_size[0] - thumb.width) // 2, (thumb_size[1] - thumb.height) // 2))
                sheet.paste(cell, (x, y))
                source_label = Path(str(row.get('source', 'unknown_source'))).stem[:14]
                draw.text((x + 6, y + thumb_size[1] + 7), f"F{index + 1}REDACTED_749{source_label}REDACTED_749{int(row['actual_at_us']) / 1000000:.3f}s", font=font, fill=(255, 235, 180))
            temporary = page_path.with_name(f'.{page_path.stem}.tmp.jpg')
            sheet.save(temporary, quality=90)
            temporary.replace(page_path)
        except (OSError, KeyError, ValueError) as exc:
            raise MaterialAuthoringError(f"REDACTED_3604{', '.join(spec['sources'])}REDACTED_3605{exc}") from exc
        pages.append(page_path)
    for page_index, spec in enumerate(_material_reference_contact_sheet_specs(plan), start=1):
        page_path = contact_root / f'REDACTED_3606{page_index:03d}REDACTED_2633'
        page_path.parent.mkdir(parents=True, exist_ok=True)
        sheet = Image.new('RGB', (int(spec['width']), int(spec['height'])), (16, 16, 16))
        draw = ImageDraw.Draw(sheet)
        try:
            for index, row in enumerate(spec['frames']):
                with Image.open(str(row['path'])) as opened:
                    thumb = ImageOps.contain(opened.convert('RGB'), MATERIAL_CONTACT_THUMB_SIZE, method=Image.Resampling.LANCZOS)
                column = index % MATERIAL_CONTACT_SHEET_COLUMNS
                line = index // MATERIAL_CONTACT_SHEET_COLUMNS
                x = column * MATERIAL_CONTACT_THUMB_SIZE[0]
                y = line * (MATERIAL_CONTACT_THUMB_SIZE[1] + MATERIAL_CONTACT_LABEL_HEIGHT)
                cell = Image.new('RGB', MATERIAL_CONTACT_THUMB_SIZE, (16, 16, 16))
                cell.paste(thumb, ((MATERIAL_CONTACT_THUMB_SIZE[0] - thumb.width) // 2, (MATERIAL_CONTACT_THUMB_SIZE[1] - thumb.height) // 2))
                sheet.paste(cell, (x, y))
                draw.text((x + 6, y + MATERIAL_CONTACT_THUMB_SIZE[1] + 7), f"{row['cell_ref']}REDACTED_749{Path(str(row['path'])).stem[:22]}", font=font, fill=(180, 235, 255))
            temporary = page_path.with_name(f'.{page_path.stem}.tmp.jpg')
            sheet.save(temporary, quality=90)
            temporary.replace(page_path)
        except (OSError, KeyError, ValueError) as exc:
            raise MaterialAuthoringError(f'REDACTED_3607{exc}') from exc
        pages.append(page_path)
    return list(dict.fromkeys(pages))

def build_material_context(package_root: Path, index: dict[str, Any]) -> dict[str, Any]:
    saved_path = package_root / 'REDACTED_1297' / 'materials.json'
    saved_materials = read_json(saved_path) if saved_path.is_file() else {}
    generated = generated_approvals_by_source(approved_generated_visuals(package_root, saved_materials))
    sources: list[dict[str, Any]] = []
    for item in index.get('materials', []):
        if not isinstance(item, dict):
            continue
        roughcut = item.get('prestory_roughcut', {})
        locators = item.get('speech_locator_review', {}).get('segments', [])
        sources.append({'source_id': item.get('relative_path'), **({'REDACTED_1786': copy.deepcopy(generated[str(item['relative_path']).casefold()])} if str(item.get('relative_path', '')).casefold() in generated else {}), **({'observed_generated_windows': observed_generated_windows(package_root, saved_materials, package_root / item['relative_path'])} if str(item.get('relative_path', '')).casefold() in generated else {}), 'bytes': item.get('bytes'), 'modified_ns': item.get('modified_ns'), 'duration_us': item.get('duration_us'), 'width': item.get('width'), 'height': item.get('height'), 'transcript_timing': item.get('segments', []), 'semantic_transcript': item.get('semantic_transcription_review', {}), 'speech_locator_review': item.get('speech_locator_review', {}), 'semantic_bindings': [{'locator_index': locator_index, **fun_asr_semantic_binding(item, locator, locator_index=locator_index)} for locator_index, locator in enumerate(locators) if isinstance(locator, dict)], 'prestory_roughcut': roughcut, 'frame': item.get('frame'), 'frames': item.get('frames', []), 'frame_sampling': item.get('frame_sampling', {}), 'visual_classification': item.get('visual_classification', {})})
    return {'schema_version': 1, 'package_root': str(package_root.resolve()), 'package': package_root.name, 'observation_capability': {'input': 'multi_time_real_frames_plus_roughcut_samples_and_machine_located_audio_text', 'continuous_synchronized_audiovisual': False, 'human_listened': False, 'required_wording': 'REDACTED_3608'}, 'sources': sources, 'package_references': _package_references(package_root), 'output_contract': copy.deepcopy(MATERIAL_RESULT_SCHEMA)}

def _material_model_source_projection(source: dict[str, Any], *, catalog_source_id: str, catalog_source: dict[str, Any] | None=None, catalog_speech_locators: dict[str, dict[str, Any]] | None=None) -> dict[str, Any]:
    semantic = source.get('semantic_transcript', {})
    semantic = semantic if isinstance(semantic, dict) else {}
    chunks: list[dict[str, Any]] = []
    for index, row in enumerate(semantic.get('chunks', [])):
        if not isinstance(row, dict):
            continue
        start = row.get('source_start_us')
        end = row.get('source_end_us')
        if not isinstance(start, int):
            start = seconds_to_us(row.get('source_start', 0))
        if not isinstance(end, int):
            end = seconds_to_us(row.get('source_end', 0))
        chunks.append({'chunk_index': index, 'source_start_us': int(start), 'source_end_us': int(end), 'text': str(row.get('text', ''))})
    relationship_fields = ('speech_role', 'speaker_line_id', 'speaker_gender', 'question_event_id', 'answer_event_id', 'take_id', 'take_relation', 'retake_of', 'repeat_of')
    locator_rows: list[dict[str, Any]] = []
    source_audio_disposition = catalog_source.get('source_audio_disposition') if isinstance(catalog_source, dict) else source.get('prestory_roughcut', {}).get('source_audio_disposition')
    locators = [] if _source_audio_is_discarded(source_audio_disposition) else source.get('speech_locator_review', {}).get('segments', [])
    active_catalog_locators = {int(row.get('locator_index', -1)): row for row in (catalog_speech_locators or {}).values() if isinstance(row, dict) and str(row.get('source_id', '')) == catalog_source_id and (int(row.get('locator_index', -1)) >= 0)}
    for locator_index, locator in enumerate(locators if isinstance(locators, list) else []):
        if not isinstance(locator, dict):
            continue
        catalog_locator = active_catalog_locators.get(locator_index)
        if catalog_speech_locators is not None and catalog_locator is None:
            continue
        binding = next((row for row in source.get('semantic_bindings', []) if row.get('locator_index') == locator_index), None)
        if binding is None:
            binding = fun_asr_semantic_binding(source, locator, locator_index=locator_index)
        semantic_reference = copy.deepcopy(binding.get('event_text_reference', {}))
        if isinstance(semantic_reference, dict):
            semantic_reference.pop('text', None)
        locator_row = {'locator_index': locator_index, 'locator_range': {'source_start_us': int(catalog_locator['source_start_us']), 'source_end_us': int(catalog_locator['source_end_us']), 'timing_source': 'prestory_retained_take_locator'} if isinstance(catalog_locator, dict) else copy.deepcopy(binding.get('locator_range', {})), 'semantic_reference': semantic_reference, 'position_precision': str(binding.get('position_basis', {}).get('precision', ''))}
        for field in relationship_fields:
            if locator.get(field) not in (None, '', []):
                locator_row[field] = copy.deepcopy(locator[field])
        locator_rows.append(locator_row)
    roughcut = source.get('prestory_roughcut', {})
    fun_asr = {'status': str(semantic.get('status', '')), 'timing_authority': False, 'text': str(semantic.get('transcript', '')), 'scope': 'complete_source_context', 'input_ranges': [{key: value for key, value in row.items() if key != 'text'} for row in chunks]}
    display_geometry = catalog_source.get('source_display_geometry', {}) if isinstance(catalog_source, dict) else {}
    projection = {'source_id': catalog_source_id, 'duration_us': int(source.get('duration_us', 0) or 0), 'width': int(display_geometry.get('width', source.get('width', 0)) or 0), 'height': int(display_geometry.get('height', source.get('height', 0)) or 0), 'fun_asr': fun_asr, 'speech_events': locator_rows}
    if display_geometry.get('coordinate_space'):
        projection['coordinate_space'] = str(display_geometry['coordinate_space'])
    if isinstance(display_geometry.get('source_rotation_degrees'), int):
        projection['source_rotation_degrees'] = int(display_geometry['source_rotation_degrees'])
    if source.get('REDACTED_1786') or source.get('generated_visual_approval'):
        projection['generated_visual_usage'] = {'origin': 'REDACTED_3609', 'allowed_use': 'REDACTED_3610', 'observation_rule': 'REDACTED_3611'}
    if isinstance(roughcut, dict):
        for field in ('take_structure_review', 'confirmed_prefix_exclusion', 'confirmed_take_end'):
            if roughcut.get(field) not in (None, '', []):
                projection[field] = copy.deepcopy(roughcut[field])
        if isinstance(projection.get('take_structure_review'), dict):
            projection['take_structure_review'].pop('semantic_text', None)
    if isinstance(roughcut, dict) and roughcut.get('source_audio_disposition') == PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION:
        for field in ('source_audio_disposition', 'visual_eligibility_policy', 'visual_preselection_disposition'):
            if roughcut.get(field) not in (None, '', []):
                projection[field] = copy.deepcopy(roughcut[field])
    if isinstance(catalog_source, dict):
        for field in ('source_audio_disposition', 'visual_eligibility_policy', 'visual_preselection_disposition'):
            if catalog_source.get(field) not in (None, '', []):
                projection[field] = copy.deepcopy(catalog_source[field])
    for field in relationship_fields:
        if source.get(field) not in (None, '', []):
            projection[field] = copy.deepcopy(source[field])
    return projection

@lru_cache(maxsize=512)
def _material_media_dimensions(path: str, size: int, modified_ns: int, is_proxy: bool) -> tuple[int, int]:
    if is_proxy:
        metadata = inspect_media_metadata(Path(path))
        dimensions = (int(metadata['width']), int(metadata['height']))
    else:
        with Image.open(path) as image:
            dimensions = image.size
    if min(dimensions) <= 0:
        raise MaterialAuthoringError(f'REDACTED_3612{path}')
    return dimensions

def _material_attachment_dimensions(path: str, row: dict[str, Any] | None) -> tuple[int, int]:
    actual = Path(path).resolve()
    is_proxy = False
    if row is not None and row.get('proxy'):
        proxy = Path(str(row['proxy'])).resolve()
        proxy_stat = proxy.stat()
        if not actual.is_file() or actual.stat().st_size == 0 or actual.stat().st_mtime_ns < proxy_stat.st_mtime_ns:
            actual, is_proxy = (proxy, True)
    stat = actual.stat()
    return _material_media_dimensions(str(actual), stat.st_size, stat.st_mtime_ns, is_proxy)

def _material_media_projection(image_plan: dict[str, Any], *, target_source_paths: set[str], source_id_by_path: dict[str, str], include_package_images: bool) -> tuple[dict[str, Any], dict[str, Any], int, int]:
    attachment_plan = {'fixed_pages': copy.deepcopy(image_plan.get('fixed_pages', [])) if include_package_images else [], 'source_frames': [], 'roughcut_frames': [], 'reference_images': copy.deepcopy(image_plan.get('reference_images', [])), 'visual_intervals': copy.deepcopy(image_plan.get('visual_intervals', [])), **({'contact_thumb_size': copy.deepcopy(image_plan['contact_thumb_size']), 'visual_reobservation_input_version': int(image_plan['visual_reobservation_input_version'])} if 'contact_thumb_size' in image_plan and 'visual_reobservation_input_version' in image_plan else {})}
    for key in ('source_frames', 'roughcut_frames'):
        for row in image_plan.get(key, []):
            if not isinstance(row, dict):
                continue
            source_path = str(row.get('source', '')).replace('\\', '/').casefold()
            if source_path in target_source_paths:
                attachment_plan[key].append(copy.deepcopy(row))
    original_sources = {str(row.get('source', '')).replace('\\', '/').casefold() for row in attachment_plan['source_frames'] if isinstance(row, dict)}
    proxy_sources = {str(row.get('source', '')).replace('\\', '/').casefold() for row in attachment_plan['roughcut_frames'] if isinstance(row, dict)}
    duplicate_transports = sorted((original_sources & proxy_sources) - {''})
    if duplicate_transports:
        raise MaterialAuthoringError('REDACTED_3613' + json.dumps(duplicate_transports, ensure_ascii=False))
    images: list[dict[str, Any]] = []
    seen_image_identities: set[tuple[Any, ...]] = set()
    attachment_index = 0
    image_pixels = 0
    underlying_image_count = 0

    def append_direct_image(*, path: str, kind: str, row: dict[str, Any] | None=None) -> None:
        nonlocal attachment_index, image_pixels, underlying_image_count
        normalized_path = str(path).replace('\\', '/').casefold()
        source_path = str((row or {}).get('source', '')).replace('\\', '/').casefold()
        actual_at_us = (row or {}).get('actual_at_us')
        image_identity = ('source_frame', source_path, int(actual_at_us)) if source_path and isinstance(actual_at_us, int) else ('path', normalized_path)
        if not normalized_path or image_identity in seen_image_identities:
            return
        seen_image_identities.add(image_identity)
        width, height = _material_attachment_dimensions(path, row)
        image_pixels += width * height
        attachment_index += 1
        underlying_image_count += 1
        images.append({'image_ref': f'REDACTED_3614{attachment_index:04d}', 'attachment_index': attachment_index, 'kind': kind, 'source_id': source_id_by_path.get(source_path, 'package_reference'), **({'requested_at_us': int((row or {}).get('requested_at_us', 0)), 'actual_at_us': int((row or {}).get('actual_at_us', 0))} if row is not None else {})})
    for path in attachment_plan['fixed_pages']:
        append_direct_image(path=str(path), kind='contact_sheet')
    for row in attachment_plan['source_frames']:
        append_direct_image(path=str(row.get('path', '')), kind='source_frame', row=row)
    for spec in _material_contact_sheet_specs(attachment_plan):
        attachment_index += 1
        image_pixels += int(spec['width']) * int(spec['height'])
        underlying_image_count += len(spec['frames'])
        images.append({'image_ref': f'REDACTED_3614{attachment_index:04d}', 'attachment_index': attachment_index, 'kind': 'roughcut_contact_sheet', 'cells': [{'cell_ref': f'F{index + 1}', 'source_id': source_id_by_path.get(str(row.get('source', '')).replace('\\', '/').casefold(), 'unknown_source'), 'requested_at_us': int(row.get('requested_at_us', 0)), 'actual_at_us': int(row.get('actual_at_us', 0))} for index, row in enumerate(spec['frames'])]})
    for spec in _material_reference_contact_sheet_specs(attachment_plan):
        attachment_index += 1
        image_pixels += int(spec['width']) * int(spec['height'])
        underlying_image_count += len(spec['frames'])
        images.append({'image_ref': f'REDACTED_3614{attachment_index:04d}', 'attachment_index': attachment_index, 'kind': 'package_reference_contact_sheet', 'cells': [{'cell_ref': str(row['cell_ref']), 'reference_id': str(row['reference_id'])} for row in spec['frames']]})
    return ({'transport': 'attached_labelled_contact_sheets', 'continuous_synchronized_audiovisual': False, 'images': images}, attachment_plan, image_pixels, underlying_image_count)

def _material_model_catalog_projection(catalog: dict[str, Any]) -> dict[str, Any]:
    fields = {'sources': ('source_id', 'duration_us', 'source_audio_disposition', 'visual_eligibility_policy', 'visual_preselection_disposition'), 'speech_locators': ('locator_id', 'source_id', 'locator_index', 'source_start_us', 'source_end_us'), 'visual_intervals': ('interval_id', 'candidate_id', 'source_id', 'source_start_us', 'source_end_us')}
    return {'schema_version': int(catalog.get('schema_version', 1)), **{group: {str(object_id): {field: copy.deepcopy(row[field]) for field in allowed if field in row} for object_id, row in catalog.get(group, {}).items() if isinstance(row, dict)} for group, allowed in fields.items()}}

def build_material_model_request(context: dict[str, Any], image_plan: dict[str, Any], *, model: str | None=None, object_catalog: dict[str, Any] | None=None) -> dict[str, Any]:
    catalog = copy.deepcopy(object_catalog or context.get('object_catalog') or _program_catalog_from_context(context))
    target_source_paths = {str(row.get('source_path', '')).replace('\\', '/').casefold() for row in catalog.get('sources', {}).values() if isinstance(row, dict)}
    source_id_by_path = {str(row.get('source_path', '')).replace('\\', '/').casefold(): str(source_id) for source_id, row in catalog.get('sources', {}).items() if isinstance(row, dict)}
    readonly_sources = [_material_model_source_projection(source, catalog_source_id=source_id_by_path[str(source.get('source_id', '')).replace('\\', '/').casefold()], catalog_source=catalog.get('sources', {}).get(source_id_by_path[str(source.get('source_id', '')).replace('\\', '/').casefold()]), catalog_speech_locators=catalog.get('speech_locators', {})) for source in context.get('sources', []) if isinstance(source, dict) and str(source.get('source_id', '')).replace('\\', '/').casefold() in target_source_paths]
    readonly_by_id = {str(row.get('source_id', '')): row for row in readonly_sources if isinstance(row, dict)}
    ordered_sources = [row for row in context.get('sources', []) if isinstance(row, dict)]
    for source_index, source in enumerate(ordered_sources):
        source_path = str(source.get('source_id', '')).replace('\\', '/').casefold()
        target_id = source_id_by_path.get(source_path)
        target = readonly_by_id.get(str(target_id or ''))
        if target is None:
            continue
        adjacent: list[dict[str, Any]] = []
        for neighbor_index, relation in ((source_index - 1, 'REDACTED_3615'), (source_index + 1, 'REDACTED_3616')):
            if not 0 <= neighbor_index < len(ordered_sources):
                continue
            neighbor = ordered_sources[neighbor_index]
            semantic = neighbor.get('semantic_transcript', {})
            semantic = semantic if isinstance(semantic, dict) else {}
            adjacent.append({'sequence_relation': relation, 'source_id': str(neighbor.get('source_id', '')), 'fun_asr': {'status': str(semantic.get('status', '')), 'text': str(semantic.get('transcript', '')), 'scope': 'REDACTED_3617'}, 'evidence_limit': 'REDACTED_3618'})
        if adjacent:
            target['REDACTED_3619'] = adjacent
    prepared_take_ids = set(context.get('prepared_take_source_ids', []))
    review_paths = {str(value).replace('\\', '/').casefold() for value in context.get('take_reobservation', {}).get('source_files', [])}
    pending_take_review_ids = {source_id_by_path[path] for path in review_paths if path in source_id_by_path and source_id_by_path[path] not in prepared_take_ids}
    for row in readonly_sources:
        if row.get('source_id') not in pending_take_review_ids:
            continue
        for field in ('take_structure_review', 'confirmed_prefix_exclusion', 'confirmed_take_end', 'source_audio_disposition', 'visual_eligibility_policy', 'visual_preselection_disposition'):
            row.pop(field, None)
    prompt_catalog = _material_model_catalog_projection(catalog)
    for source_id in pending_take_review_ids:
        row = prompt_catalog.get('sources', {}).get(source_id, {})
        for field in ('source_audio_disposition', 'visual_eligibility_policy', 'visual_preselection_disposition'):
            row.pop(field, None)
    actual_media_inputs, media_attachments, image_pixels, underlying_image_count = _material_media_projection(image_plan, target_source_paths=target_source_paths, source_id_by_path=source_id_by_path, include_package_images=bool(catalog.get('sources')))
    model_input = {'observation_contract': {'result': 'one_observation_per_catalog_object', 'evidence_source': 'current_catalog_interval_id', 'unknown_value': 'null_or_unknown_bound_to_object', 'contact_check_scope': 'storefront_frames', 'contact_location': 'normalized_spatial_coordinates', 'visual_roles': copy.deepcopy(VISUAL_ROLE_CONTRACT), 'program_owned_fields': ['path', 'id', 'integer_microsecond_time', 'containment', 'media_mapping']}, 'object_catalog': prompt_catalog, 'readonly_source_context': readonly_sources, 'actual_media_inputs': actual_media_inputs, 'package_references': [{'reference_id': f'REDACTED_3581{index:03d}', 'kind': str(row.get('kind', '')), **({'text': str(row.get('text', ''))} if row.get('kind') == 'text' else {})} for index, row in enumerate(context.get('package_references', []), start=1) if isinstance(row, dict)]}
    if context.get('source_take_preparation'):
        model_input['observation_contract']['source_take_preparation'] = 'REDACTED_3620'
    if any((isinstance(row, dict) and row.get('source_audio_disposition') == PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION for row in prompt_catalog.get('sources', {}).values())):
        model_input['observation_contract']['production_direction_only'] = {'audio': 'REDACTED_3621', 'face': 'REDACTED_3622', 'food': 'REDACTED_3623'}
    if any((isinstance(row, dict) and row.get('visual_eligibility_policy') == ABORTED_TAKE_VISUAL_POLICY for row in prompt_catalog.get('sources', {}).values())):
        model_input['observation_contract']['explicitly_aborted_take'] = {'disposition': 'REDACTED_3624'}
    for kind in ('visual', 'take'):
        if context.get(f'{kind}_reobservation'):
            model_input[f'{kind}_reobservation'] = request_feedback(context[f'{kind}_reobservation'], list(target_source_paths), kind)
    semantic_identity_model_input = copy.deepcopy(model_input)
    roles = semantic_identity_model_input['observation_contract']['visual_roles']
    roles['selection'] = roles['selection'].replace('REDACTED_3625', 'REDACTED_3626')
    source_context_by_id = {source_id_by_path[str(source.get('source_id', '')).replace('\\', '/').casefold()]: source for source in context.get('sources', []) if isinstance(source, dict) and str(source.get('source_id', '')).replace('\\', '/').casefold() in source_id_by_path}
    for row in semantic_identity_model_input['readonly_source_context']:
        source = source_context_by_id.get(str(row.get('source_id', '')), {})
        semantic = source.get('semantic_transcript', {})
        semantic = semantic if isinstance(semantic, dict) else {}
        fun_asr = row.get('fun_asr', {})
        if isinstance(fun_asr, dict) and fun_asr.get('chunks'):
            fun_asr['text'] = str(semantic.get('transcript', ''))
    for row in readonly_sources:
        review = row.get('take_structure_review')
        if isinstance(review, dict):
            review.pop('context_reason', None)
            review.pop('visual_reason', None)
            for take in review.get('takes', []):
                take.pop('context_reason', None)
    prompt = json.dumps(model_input, ensure_ascii=False, separators=(',', ':'))
    if any((row.get('take_structure_review') for row in readonly_sources)):
        prompt += 'REDACTED_3627'
    request = {'schema_version': 1, 'model_selection': model or 'configured_default', 'model_input': model_input, 'semantic_identity_model_input': semantic_identity_model_input, 'result_contract': build_material_result_schema(catalog, for_model=True, required_take_review_source_ids=[str(row['source_id']) for row in readonly_sources if str(row.get('fun_asr', {}).get('text', '')).strip() and (not row.get('take_structure_review')) and ('source_observation_ids' not in context or row['source_id'] in context['source_observation_ids'])]), 'media_attachments': media_attachments, 'prompt': prompt}
    request['input_metrics'] = {'text_characters': len(prompt), 'independent_image_count': len(actual_media_inputs['images']), 'underlying_image_count': underlying_image_count, 'image_pixels': image_pixels, 'output_object_count': sum((len(catalog.get(key, {})) for key in ('sources', 'speech_locators', 'visual_intervals')))}
    return request

def _segment_id(source_id: str, index: int) -> str:
    from urllib.parse import quote
    source_key = source_id.replace('\\', '/').casefold()
    return f"REDACTED_3628{quote(source_key, safe='')}-{index + 1:02d}"

def _object_token(prefix: str, value: str) -> str:
    return f"{prefix}-{zlib.crc32(value.encode('utf-8')) & 4294967295:REDACTED_3585}"

def _observation_object_identity(group: str, row: dict[str, Any]) -> dict[str, Any]:
    fields = {'sources': ('source_id', 'source_path', 'duration_us', 'bytes', 'modified_ns'), 'speech_locators': ('locator_id', 'source_id', 'locator_index', 'source_start_us', 'source_end_us', 'provisional_text', 'source_bytes', 'source_modified_ns'), 'visual_intervals': ('interval_id', 'candidate_id', 'source_id', 'source_start_us', 'source_end_us', 'source_bytes', 'source_modified_ns')}
    identity = {key: copy.deepcopy(row.get(key)) for key in fields[group]}
    if group == 'sources' and _source_audio_is_discarded(row.get('source_audio_disposition')):
        identity.update({'source_audio_disposition': row.get('source_audio_disposition'), 'visual_eligibility_policy': row.get('visual_eligibility_policy'), 'visual_preselection_disposition': row.get('visual_preselection_disposition')})
    if group == 'visual_intervals' and row.get('visual_eligibility_policy') == PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY:
        identity.update({'content_class': row.get('content_class'), 'visual_eligibility_policy': row.get('visual_eligibility_policy')})
    return identity

def _shot_scoped_observation_rows(source, rows, carrier_ranges):
    classification = source.get('visual_classification') or {}
    shots = classification.get('shot_ranges') or []
    if classification.get('source_bytes') != source.get('bytes') or classification.get('source_modified_ns') != source.get('modified_ns') or (not shots):
        return rows
    cursor = 0
    for shot in shots:
        start, end = (shot.get('source_start_us'), shot.get('source_end_us'))
        if type(start) is not int or type(end) is not int or start != cursor or (end <= start):
            return rows
        cursor = end
    if cursor != source.get('duration_us'):
        return rows
    result = []
    for start, end in rows:
        if (start, end) in carrier_ranges:
            pieces = [(start, end)]
        else:
            pieces = [(max(start, s['source_start_us']), min(end, s['source_end_us'])) for s in shots if start < s['source_end_us'] and end > s['source_start_us']]
        for piece in pieces:
            if piece not in result:
                result.append(piece)
    return result

def _program_material_objects(context: dict[str, Any]) -> dict[str, Any]:
    sources: list[dict[str, Any]] = []
    locators: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    intervals: list[dict[str, Any]] = []
    object_ids: list[str] = []
    for source in context.get('sources', []):
        if not isinstance(source, dict):
            continue
        source_path = str(source.get('source_id', '')).replace('\\', '/')
        duration_us = int(source.get('duration_us', 0))
        source_id = _object_token('SRC', source_path.casefold())
        candidate_id = _object_token('VC', source_path.casefold())
        roughcut = source.get('prestory_roughcut', {})
        roughcut = roughcut if isinstance(roughcut, dict) else {}
        retained_visual_map = roughcut.get('timeline_map', []) if roughcut.get('status') == 'ready' and isinstance(roughcut.get('timeline_map'), list) else []
        source_audio_disposition = str(roughcut.get('source_audio_disposition') or 'reviewed_source_ranges')
        visual_eligibility_policy = str(roughcut.get('visual_eligibility_policy') or 'standard_material_observation')
        direction_only = source_audio_disposition == PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION
        direction_visual_restricted = direction_only and visual_eligibility_policy == PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY
        discard_entire_source = visual_eligibility_policy == ABORTED_TAKE_VISUAL_POLICY
        confirmed_prefix = roughcut.get('confirmed_prefix_exclusion', {})
        retained_take_start_us = int(confirmed_prefix.get('source_end_us')) if isinstance(confirmed_prefix, dict) and confirmed_prefix.get('classification') in CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS and isinstance(confirmed_prefix.get('source_end_us'), int) else None
        confirmed_end = roughcut.get('confirmed_take_end')
        retained_take_end_us = confirmed_end.get('source_end_us') if isinstance(confirmed_end, dict) else None
        classification = source.get('visual_classification', {})
        classification = classification if isinstance(classification, dict) else {}
        classified_frames = [row for row in classification.get('frames', []) if isinstance(row, dict) and (retained_take_start_us is None or int(row.get('actual_at_us', -1)) >= retained_take_start_us) and (retained_take_end_us is None or int(row.get('actual_at_us', -1)) < retained_take_end_us)]
        classified_focuses = {str(row.get('content_class', '')) for row in classified_frames if str(row.get('content_class', ''))}
        visual_preselection_disposition = 'discard_zero_audio_zero_visual' if discard_entire_source or (direction_visual_restricted and classified_focuses.intersection(PRODUCTION_DIRECTION_ONLY_FACE_CLASSES)) else 'silent_food_or_preparation_review' if direction_visual_restricted else 'standard_material_observation'
        source_row = {'source_id': source_id, 'source_path': source_path, 'duration_us': duration_us, 'width': source.get('width'), 'height': source.get('height'), 'bytes': int(source.get('bytes', -1) or -1), 'modified_ns': int(source.get('modified_ns', -1) or -1)}
        generated_approvals = source.get('REDACTED_1786') or ([source['generated_visual_approval']] if source.get('generated_visual_approval') else [])
        if generated_approvals:
            source_row['REDACTED_1786'] = copy.deepcopy(generated_approvals)
        if _source_audio_is_discarded(source_audio_disposition):
            source_row.update({'source_audio_disposition': source_audio_disposition, 'visual_eligibility_policy': visual_eligibility_policy, 'visual_preselection_disposition': visual_preselection_disposition})
        sources.append(source_row)
        object_ids.append(source_id)
        locator_ids: list[str] = []
        locator_visual_rows: list[tuple[int, int]] = []
        segments = [] if _source_audio_is_discarded(source_audio_disposition) else source.get('speech_locator_review', {}).get('segments', [])
        for locator_index, locator in enumerate(segments):
            if not isinstance(locator, dict):
                continue
            locator_id = f'REDACTED_3629{source_id[4:]}-{locator_index + 1:02d}'
            locator_start_us = _locator_boundary_us(locator, 'suggested_source_start')
            locator_end_us = _locator_boundary_us(locator, 'suggested_source_end')
            if 0 <= locator_start_us < locator_end_us <= duration_us:
                locator_visual_rows.append((locator_start_us, locator_end_us))
            if retained_take_start_us is not None and locator_end_us <= retained_take_start_us:
                continue
            if retained_take_start_us is not None:
                locator_start_us = max(locator_start_us, retained_take_start_us)
            if retained_take_end_us is not None:
                locator_end_us = min(locator_end_us, retained_take_end_us)
            if locator_end_us <= locator_start_us:
                continue
            locator_ids.append(locator_id)
            locators.append({'locator_id': locator_id, 'source_id': source_id, 'locator_index': locator_index, 'source_start_us': locator_start_us, 'source_end_us': locator_end_us, 'provisional_text': str(locator.get('provisional_text', '')), 'source_bytes': source_row['bytes'], 'source_modified_ns': source_row['modified_ns']})
            object_ids.append(locator_id)
        window_us = min(max(duration_us, 1), VISUAL_OBSERVATION_WINDOW_US)
        ratios = source.get('frame_sampling', {}).get('ratios', [])
        if not isinstance(ratios, list) or not ratios:
            ratios = [0.5]
        legal_rows: list[tuple[int, int]] = []
        for ratio in ratios:
            try:
                center = round(duration_us * float(ratio))
            except (TypeError, ValueError):
                continue
            start = max(0, min(center - window_us // 2, duration_us - window_us))
            end = min(duration_us, start + window_us)
            if end > start and (start, end) not in legal_rows:
                legal_rows.append((start, end))
        for locator_row in locator_visual_rows:
            if locator_row not in legal_rows:
                legal_rows.append(locator_row)
        if not legal_rows and duration_us > 0:
            legal_rows.append((retained_take_start_us or 0, duration_us))
        original_interval_indices = {row: i for i, row in enumerate(legal_rows)}
        if not generated_approvals:
            legal_rows = _shot_scoped_observation_rows(source, legal_rows, set(locator_visual_rows))
        if generated_approvals:
            pieces = [piece for row in generated_approvals for piece in partition_generated_window(row['source_start_us'], row['source_end_us'], source.get('observed_generated_windows', []))]
            legal_rows = [(start, end) for start, end, _ in pieces]
            reused_windows = {(start, end): observed for start, end, observed in pieces if observed}
        interval_ids: list[str] = []
        for interval_index, (start, end) in enumerate(legal_rows):
            original_index = original_interval_indices.get((start, end), interval_index) if not generated_approvals else interval_index
            interval_id = f'REDACTED_3630{source_id[4:]}-{original_index + 1:02d}'
            if not generated_approvals and (start, end) not in original_interval_indices:
                interval_id = f'REDACTED_3630{source_id[4:]}REDACTED_3631{start}-{end}'
            if generated_approvals and len(legal_rows) != len(generated_approvals):
                interval_id = f'REDACTED_3630{source_id[4:]}REDACTED_3631{start}-{end}'
            if retained_take_start_us is not None:
                if end <= retained_take_start_us:
                    continue
                start = max(start, retained_take_start_us)
            if retained_take_end_us is not None:
                end = min(end, retained_take_end_us)
            if end <= start:
                continue
            if retained_visual_map and (not generated_approvals) and (not _source_interval_intersections(retained_visual_map, start, end)):
                continue
            matching_frames = [row for row in classified_frames if start <= int(row.get('actual_at_us', -1)) < end]
            classification_candidates = matching_frames or classified_frames if generated_approvals or (start, end) in original_interval_indices else matching_frames
            nearest_frame = min(classification_candidates, key=lambda row: abs(int(row.get('actual_at_us', 0)) - (start + end) // 2), default={})
            content_class = str(nearest_frame.get('content_class', ''))
            if direction_visual_restricted:
                if visual_preselection_disposition == 'discard_zero_audio_zero_visual':
                    continue
                if content_class and content_class not in PRODUCTION_DIRECTION_ONLY_FOOD_CLASSES:
                    continue
            interval_ids.append(interval_id)
            interval = {'interval_id': interval_id, 'candidate_id': candidate_id, 'source_id': source_id, 'source_start_us': start, 'source_end_us': end, 'content_class': content_class, 'classification_frame_at_us': nearest_frame.get('actual_at_us'), 'source_bytes': source_row['bytes'], 'source_modified_ns': source_row['modified_ns']}
            if generated_approvals:
                interval['generated_visual_approval'] = copy.deepcopy(generated_approval_for_interval(generated_approvals, start, end))
                observed = reused_windows.get((start, end))
                if observed:
                    observation = copy.deepcopy(observed['observation'])
                    for support in observation.get('evidence_support', []):
                        support['interval_id'] = interval_id
                    interval['reused_observation'] = observation
                    interval['observation_provenance'] = copy.deepcopy(observed['provenance'])
            if direction_only:
                interval['visual_eligibility_policy'] = visual_eligibility_policy
            intervals.append(interval)
            object_ids.append(interval_id)
        candidates.append({'candidate_id': candidate_id, 'source_id': source_id, 'source_start_us': retained_take_start_us or 0, 'source_end_us': retained_take_end_us if retained_take_end_us is not None else duration_us, 'locator_ids': locator_ids, 'legal_interval_ids': interval_ids})
        object_ids.append(candidate_id)
    return {'schema_version': 1, 'sources': sources, 'locators': locators, 'candidates': candidates, 'legal_intervals': intervals, 'object_ids': object_ids}

def _program_catalog_from_context(context: dict[str, Any]) -> dict[str, Any]:
    program = _program_material_objects(context)
    groups = {'sources': ('sources', 'source_id'), 'speech_locators': ('locators', 'locator_id'), 'visual_intervals': ('legal_intervals', 'interval_id')}
    catalog: dict[str, Any] = {'schema_version': 1}
    identities: dict[str, Any] = {}
    for output, (source_key, id_key) in groups.items():
        catalog[output] = {str(row[id_key]): copy.deepcopy(row) for row in program.get(source_key, []) if isinstance(row, dict) and row.get(id_key)}
        for object_id, row in catalog[output].items():
            identities[object_id] = _observation_object_identity(output, row)
    catalog['object_identities'] = identities
    catalog['object_source_ids'] = {**{object_id: object_id for object_id in catalog['sources']}, **{object_id: str(row.get('source_id', '')) for key in ('speech_locators', 'visual_intervals') for object_id, row in catalog[key].items()}}
    context_by_path = {str(row.get('source_id', '')).replace('\\', '/').casefold(): row for row in context.get('sources', []) if isinstance(row, dict) and row.get('source_id')}
    package_root_value = str(context.get('package_root', '')).strip()
    package_root = Path(package_root_value) if package_root_value else None
    if package_root is not None:
        for row in catalog['sources'].values():
            relative = str(row.get('source_path', ''))
            source_context = context_by_path.get(relative.replace('\\', '/').casefold(), {})
            row['source_display_geometry'] = display_source_dimensions(package_root / relative, {'width': int(source_context.get('width', 0) or 0), 'height': int(source_context.get('height', 0) or 0)})
    catalog['source_context'] = {source_id: copy.deepcopy(context_by_path.get(str(row.get('source_path', '')).casefold(), {})) for source_id, row in catalog['sources'].items()}
    return catalog

def _project_visual_only_catalog(catalog: dict[str, Any]) -> dict[str, Any]:
    projected_source_ids: set[str] = set()
    for source_id, row in catalog.get('sources', {}).items():
        if isinstance(row, dict) and row.get('source_audio_disposition') == PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION and (row.get('visual_eligibility_policy') == PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY):
            row['visual_eligibility_policy'] = 'standard_material_observation'
            row['visual_preselection_disposition'] = 'standard_material_observation'
            projected_source_ids.add(str(source_id))
    for row in catalog.get('visual_intervals', {}).values():
        if isinstance(row, dict) and str(row.get('source_id', '')) in projected_source_ids:
            row['visual_eligibility_policy'] = 'standard_material_observation'
    if projected_source_ids:
        catalog['object_identities'] = {oid: _observation_object_identity(group, row) for group in ('sources', 'speech_locators', 'visual_intervals') for oid, row in catalog.get(group, {}).items()}
    return catalog

def _catalog_uses_visual_only_projection(catalog: dict[str, Any]) -> bool:
    return any((isinstance(row, dict) and row.get('source_audio_disposition') == PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION and (row.get('visual_eligibility_policy') == 'standard_material_observation') for row in catalog.get('sources', {}).values()))

def _build_visual_only_catalog(package_root: Path, index: dict[str, Any]) -> dict[str, Any]:
    context = build_material_context(package_root, index)
    for source in context.get('sources', []):
        if not isinstance(source, dict):
            continue
        roughcut = source.get('prestory_roughcut')
        if isinstance(roughcut, dict) and roughcut.get('source_audio_disposition') == PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION and (roughcut.get('visual_eligibility_policy') == PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY):
            source['prestory_roughcut'] = {**copy.deepcopy(roughcut), 'visual_eligibility_policy': 'standard_material_observation'}
    return _project_visual_only_catalog(_program_catalog_from_context(context))

def build_material_object_catalog(package_root: Path, index: dict[str, Any], image_plan: dict[str, Any] | None=None) -> dict[str, Any]:
    del image_plan
    context = build_material_context(package_root, index)
    program = _program_material_objects(context)
    groups = {'sources': ('sources', 'source_id'), 'speech_locators': ('locators', 'locator_id'), 'visual_intervals': ('legal_intervals', 'interval_id')}
    catalog: dict[str, Any] = {'schema_version': 1}
    identities: dict[str, Any] = {}
    for output, (source_key, id_key) in groups.items():
        catalog[output] = {str(row[id_key]): copy.deepcopy(row) for row in program.get(source_key, []) if isinstance(row, dict) and row.get(id_key)}
        for object_id, row in catalog[output].items():
            identities[object_id] = _observation_object_identity(output, row)
    catalog['object_identities'] = identities
    catalog['object_source_ids'] = {**{object_id: object_id for object_id in catalog['sources']}, **{object_id: str(row.get('source_id', '')) for object_id, row in catalog['speech_locators'].items()}, **{object_id: str(row.get('source_id', '')) for object_id, row in catalog['visual_intervals'].items()}}
    context_by_path = {str(row.get('source_id', '')).replace('\\', '/').casefold(): row for row in context.get('sources', []) if isinstance(row, dict) and row.get('source_id')}
    for row in catalog['sources'].values():
        relative = str(row.get('source_path', ''))
        source_context = context_by_path.get(relative.replace('\\', '/').casefold(), {})
        row['source_display_geometry'] = display_source_dimensions(package_root / relative, {'width': int(source_context.get('width', 0) or 0), 'height': int(source_context.get('height', 0) or 0)})
    catalog['source_context'] = {source_id: copy.deepcopy(context_by_path.get(str(row.get('source_path', '')).casefold(), {})) for source_id, row in catalog['sources'].items()}
    return catalog

def _empty_material_result() -> dict[str, Any]:
    return {'artifact': {'source_observations': {}, 'speech_locator_observations': {}, 'visual_interval_observations': {}, 'facts': {group: [] for group in FACT_GROUPS}, 'fact_sources': []}, 'blocker': []}

def _adapt_material_result_shape(value: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(value)
    artifact = result.setdefault('artifact', {})
    for field in ('source_observations', 'speech_locator_observations', 'visual_interval_observations'):
        artifact.setdefault(field, {})
    facts = artifact.get('facts')
    if isinstance(facts, list):
        grouped = {group: [] for group in FACT_GROUPS}
        converted_sources: list[dict[str, Any]] = []
        unknown: list[dict[str, Any]] = []
        for old_index, item in enumerate(facts):
            if not isinstance(item, dict):
                unknown.append({'object_type': 'package', 'object_id': f'REDACTED_3632{old_index + 1}', 'fields': ['fact_sources'], 'detail': str(item), 'required_for_current_task': False})
                continue
            group = str(item.get('group', '')).strip()
            text = str(item.get('text') or item.get('statement') or item.get('value') or '').strip()
            if group not in grouped or not text:
                unknown.append({'object_type': 'package', 'object_id': f'REDACTED_3632{old_index + 1}', 'fields': ['facts'], 'detail': json.dumps(item, ensure_ascii=False, sort_keys=True), 'required_for_current_task': False})
                continue
            new_index = len(grouped[group])
            grouped[group].append(text)
            refs = [str(value).strip() for value in item.get('object_refs', []) if str(value).strip()]
            if refs:
                converted_sources.append({'fact_ref': f'REDACTED_3493{group}[{new_index}]', 'source_refs': refs})
            else:
                unknown.append({'object_type': 'package', 'object_id': f'REDACTED_3632{old_index + 1}', 'fields': ['fact_sources'], 'detail': f'{group}:{text}', 'required_for_current_task': False})
        artifact['facts'] = grouped
        existing_sources = artifact.get('fact_sources')
        artifact['fact_sources'] = converted_sources if converted_sources else copy.deepcopy(existing_sources) if isinstance(existing_sources, list) else []
        existing_blocker = result.get('blocker')
        result['blocker'] = (copy.deepcopy(existing_blocker) if isinstance(existing_blocker, list) else []) + unknown
    elif not isinstance(facts, dict):
        artifact['facts'] = {group: [] for group in FACT_GROUPS}
    else:
        artifact['facts'] = {group: [str(item) for item in facts.get(group, [])] for group in FACT_GROUPS}
    artifact.setdefault('fact_sources', [])
    interval_observations = artifact.get('visual_interval_observations')
    if isinstance(interval_observations, dict):
        for observation in interval_observations.values():
            if isinstance(observation, dict):
                observation.pop('semantic_group', None)
                observation.setdefault('content_focus', 'unknown')
                observation.setdefault('face_visibility', 'unknown')
    result.setdefault('blocker', [])
    return result

def _valid_object_index(raw_result: Any, catalog: dict[str, Any]) -> dict[str, Any]:
    adapted = adapt_saved_observations(catalog, raw_result)
    result: dict[str, Any] = {'source_observations': {}, 'speech_locator_observations': {}, 'visual_interval_observations': {}, 'facts': copy.deepcopy(adapted.get('facts', {group: [] for group in FACT_GROUPS})), 'fact_sources': copy.deepcopy(adapted.get('fact_sources', [])), 'blocker': copy.deepcopy(adapted.get('blocker', []))}
    for object_id, row in adapted['REDACTED_3494'].items():
        if row['state'] in {'usable', 'convertible', 'returned_uncompiled'}:
            result[row['group']][object_id] = copy.deepcopy(row['observation'])
    return result

def _missing_targets(catalog: dict[str, Any], value: dict[str, Any]) -> dict[str, set[str]]:
    artifact = value.get('artifact', value) if isinstance(value, dict) else {}
    return {'sources': set(catalog.get('sources', {})) - set(artifact.get('source_observations', {})), 'speech_locators': set(catalog.get('speech_locators', {})) - set(artifact.get('speech_locator_observations', {})), 'visual_intervals': set(catalog.get('visual_intervals', {})) - set(artifact.get('visual_interval_observations', {}))}

def _filter_object_index_by_identity(value: Any, saved_identities: Any, catalog: dict[str, Any]) -> dict[str, Any]:
    indexed = value if isinstance(value, dict) else {}
    saved = saved_identities if isinstance(saved_identities, dict) else {}
    current = catalog.get('object_identities', {})
    result: dict[str, Any] = {'facts': {group: [] for group in FACT_GROUPS}, 'fact_sources': [], 'blocker': []}
    surviving: set[str] = set()
    for group in ('source_observations', 'speech_locator_observations', 'visual_interval_observations'):
        result[group] = {object_id: copy.deepcopy(row) for object_id, row in indexed.get(group, {}).items() if object_id in current and observation_identity_matches(saved.get(object_id), current.get(object_id))}
        surviving.update(result[group])
    if isinstance(indexed.get('facts'), dict):
        result['facts'] = copy.deepcopy(indexed['facts'])
    result['fact_sources'] = [copy.deepcopy(row) for row in indexed.get('fact_sources', []) if isinstance(row, dict)]
    result['blocker'] = [copy.deepcopy(row) for row in indexed.get('blocker', []) if row.get('object_type') == 'package' or str(row.get('object_id')) in surviving]
    return result

def _catalog_subset(catalog: dict[str, Any], targets: dict[str, set[str]]) -> dict[str, Any]:
    target_aliases = {'sources': targets.get('sources', targets.get('source_observations', set())), 'speech_locators': targets.get('speech_locators', targets.get('speech_locator_observations', set())), 'visual_intervals': targets.get('visual_intervals', targets.get('visual_interval_observations', set()))}
    subset = {'schema_version': catalog.get('schema_version', 1)}
    for key in ('sources', 'speech_locators', 'visual_intervals'):
        subset[key] = {object_id: copy.deepcopy(row) for object_id, row in catalog.get(key, {}).items() if object_id in target_aliases[key]}
    source_ids = set(subset['sources'])
    source_ids.update((str(row.get('source_id', '')) for row in subset['speech_locators'].values()))
    source_ids.update((str(row.get('source_id', '')) for row in subset['visual_intervals'].values()))
    subset['sources'] = {source_id: copy.deepcopy(catalog.get('sources', {}).get(source_id, {})) for source_id in source_ids if source_id in catalog.get('sources', {})}
    subset['source_context'] = {source_id: copy.deepcopy(catalog.get('source_context', {}).get(source_id, catalog.get('sources', {}).get(source_id, {}))) for source_id in source_ids}
    transcript_unit_ids = {str(unit_id) for row in subset['speech_locators'].values() for unit_id in row.get('transcript_unit_ids', []) if str(unit_id)}
    subset['transcript_units'] = {unit_id: copy.deepcopy(row) for unit_id, row in catalog.get('transcript_units', {}).items() if unit_id in transcript_unit_ids}
    subset['speech_context'] = {key: copy.deepcopy(value) for key, value in catalog.get('speech_context', {}).items() if key in source_ids or key in subset['speech_locators']}
    return subset

def _catalog_for_material_result(catalog: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    artifact = result.get('artifact', {}) if isinstance(result, dict) else {}
    names = (('source_observations', 'sources'), ('speech_locator_observations', 'speech_locators'), ('visual_interval_observations', 'visual_intervals'))
    targets: dict[str, set[str]] = {}
    for result_key, catalog_key in names:
        value = artifact.get(result_key, {}) if isinstance(artifact, dict) else {}
        if isinstance(value, dict):
            targets[catalog_key] = {str(object_id) for object_id in value}
        elif isinstance(value, list):
            id_key = {'sources': 'source_id', 'speech_locators': 'locator_id', 'visual_intervals': 'interval_id'}[catalog_key]
            targets[catalog_key] = {str(row.get(id_key, '')) for row in value if isinstance(row, dict) and str(row.get(id_key, '')).strip()}
    result_catalog = _catalog_subset(catalog, targets)
    included = {oid for key in ('sources', 'speech_locators', 'visual_intervals') for oid in result_catalog[key]}
    result_catalog['object_identities'] = {oid: copy.deepcopy(value) for oid, value in catalog.get('object_identities', {}).items() if oid in included}
    return result_catalog

def _targets_for_revision(catalog: dict[str, Any], object_id: str) -> dict[str, set[str]]:
    result = {'sources': set(), 'speech_locators': set(), 'visual_intervals': set()}
    matches = [key for key in result if object_id in catalog.get(key, {})]
    if len(matches) != 1:
        raise MaterialAuthoringError(f'REDACTED_3633{object_id}')
    result[matches[0]].add(object_id)
    return result

def _returned_targets(saved: dict[str, Any]) -> dict[str, set[str]]:
    result = {'sources': set(), 'speech_locators': set(), 'visual_intervals': set()}
    entries = [saved.get('raw_result'), saved.get('result')]
    entries.extend((row.get('raw_result') for row in saved.get('raw_returns', []) if isinstance(row, dict)))
    entries.extend((row.get('raw_result') for row in saved.get('work_units', {}).values() if isinstance(row, dict)))
    for entry in entries:
        artifact = entry.get('artifact', {}) if isinstance(entry, dict) else {}
        for key, field in (('sources', 'source_observations'), ('speech_locators', 'speech_locator_observations'), ('visual_intervals', 'visual_interval_observations')):
            if isinstance(artifact.get(field), dict):
                result[key].update((str(value) for value in artifact[field]))
    return result

def resolve_material_next_step(catalog: dict[str, Any], combined: dict[str, Any], saved: dict[str, Any], *, revise_object_id: str | None=None) -> tuple[str, dict[str, set[str]]]:
    if revise_object_id:
        return ('revise_object', _targets_for_revision(catalog, revise_object_id))
    missing = _missing_targets(catalog, combined)
    returned = _returned_targets(saved)
    unobserved = {key: values - returned[key] for key, values in missing.items()}
    if any(unobserved.values()):
        return ('observe_missing_objects', unobserved)
    if any(missing.values()):
        return ('compile_saved_observation', {key: set() for key in missing})
    return ('compile', {key: set() for key in missing})

def committed_materials_available(package_root: Path) -> bool:
    try:
        validate_material_source(package_root, package_root / 'REDACTED_1297' / 'materials.json')
    except (StageContractError, MaterialSourceError, OSError, ValueError):
        return False
    return True

def _resolve_material_speech_need(speech_need: str, *, materials_available: bool, reobserve_visual_sources: list[str], review_take_sources: list[str] | None=None) -> str:
    if speech_need != 'auto':
        return speech_need
    return 'reuse_only' if materials_available or reobserve_visual_sources or review_take_sources else 'full_dialogue'

def _visual_reobservation_sources(materials: dict[str, Any], requested: list[str] | None=None) -> list[str]:
    pending = materials.get('workflow_rejection', {}).get('visual_source_files', [])
    if not isinstance(pending, list) or any((not isinstance(value, str) or not value.strip() for value in pending)):
        raise MaterialAuthoringError('REDACTED_3634')
    return list(dict.fromkeys([*pending, *(requested or [])]))

def _take_reobservation_sources(materials: dict[str, Any]) -> list[str]:
    pending = materials.get('workflow_rejection', {}).get('take_source_files', [])
    if not isinstance(pending, list) or any((not isinstance(value, str) or not value.strip() for value in pending)):
        raise MaterialAuthoringError('REDACTED_3635')
    return list(dict.fromkeys(pending))

def _request_image_paths(request: dict[str, Any]) -> set[str]:
    return {str(row.get('path', '')) if isinstance(row, dict) else str(row) for row in request.get('images', [])}

def _request_visual_coverage(record: dict[str, Any], *, attached_images: set[str] | None=None) -> dict[str, bool]:
    coverage = {}
    for request in record.get('requests', []):
        if attached_images is not None and (not attached_images.intersection(_request_image_paths(request))):
            continue
        try:
            prompt, _ = json.JSONDecoder().raw_decode(str(request.get('prompt', '')).lstrip())
        except ValueError:
            continue
        times: dict[str, set[int]] = {}
        for image in prompt.get('actual_media_inputs', {}).get('images', []):
            for cell in image.get('cells', [image]):
                if isinstance(cell.get('actual_at_us'), int):
                    times.setdefault(str(cell.get('source_id', '')), set()).add(cell['actual_at_us'])
        for oid, interval in prompt.get('object_catalog', {}).get('visual_intervals', {}).items():
            start, end = (interval.get('source_start_us'), interval.get('source_end_us'))
            if isinstance(start, int) and isinstance(end, int):
                coverage[oid] = any((start <= value < end for value in times.get(interval.get('source_id'), set())))
    return coverage

def _pending_visual_input_objects(package_root: Path, materials: dict[str, Any]) -> dict[str, str]:
    observations = materials.get('material_observation_objects', {}).get('visual_interval_observations', {})
    unknown = {oid for oid, row in observations.items() if row.get('usability') == 'unknown' and (not row.get('visible_evidence'))}
    attached = set(materials.get('REDACTED_3636', {}).get('attached_images', []))
    path = package_root / MATERIAL_MODEL_RESULT_RELATIVE
    objects = {}
    state = read_json(path) if path.is_file() else {}
    work_units = state.get('work_units', {})
    if unknown and attached:
        for unit in work_units.values():
            bindings = unit.get('validated_observation_inputs', {})
            targets = unknown & bindings.keys()
            response = Path(str(unit.get('REDACTED_2426', '')))
            if not targets or not response.is_file():
                continue
            record = read_json(response)
            if not any((attached.intersection(_request_image_paths(request)) for request in record.get('requests', []))):
                continue
            coverage = _request_visual_coverage(record, attached_images=attached)
            for oid in targets:
                if coverage.get(oid) is not False:
                    continue
                source = bindings[oid].get('source', {})
                relative = str(source.get('source', ''))
                target = (package_root / relative).resolve()
                if not target.is_relative_to(package_root.resolve()) or not target.is_file():
                    continue
                stat = target.stat()
                if (source.get('bytes'), source.get('modified_ns')) == (stat.st_size, stat.st_mtime_ns):
                    objects[oid] = relative
    observations = materials.get('material_observation_objects', {}).get('visual_interval_observations', {})
    for blocker in materials.get('material_result_uncertainties', []):
        if not isinstance(blocker, dict) or blocker.get('required_for_current_task') is not True:
            continue
        fields = {str(value) for value in blocker.get('fields', [])}
        if not fields or not all((value == 'visual_interval_observations' or value.startswith('food_framing') for value in fields)):
            continue
        unit = work_units.get(str(blocker.get('object_id', '')), {})
        bindings = unit.get('validated_observation_inputs', {})
        for oid, binding in bindings.items():
            if binding.get('group') != 'visual_interval_observations':
                continue
            if oid not in materials.get('material_authoring_inputs', {}).get('object_identities', {}):
                continue
            observation = observations.get(oid, {})
            if fields != {'visual_interval_observations'} and observation.get('food_framing') is not None:
                continue
            source = binding.get('source', {})
            relative = str(source.get('source', ''))
            target = (package_root / relative).resolve()
            if not target.is_relative_to(package_root.resolve()) or not target.is_file():
                continue
            stat = target.stat()
            if (source.get('bytes'), source.get('modified_ns')) == (stat.st_size, stat.st_mtime_ns):
                objects[str(oid)] = relative
    return objects

def _clear_recovered_visual_input_blockers(package_root: Path, result: dict[str, Any], recovered_object_ids: set[str]) -> dict[str, Any]:
    if not recovered_object_ids:
        return result
    path = package_root / MATERIAL_MODEL_RESULT_RELATIVE
    state = read_json(path) if path.is_file() else {}
    failed_work_ids = {str(work_id) for work_id, unit in state.get('work_units', {}).items() if recovered_object_ids.intersection(unit.get('validated_observation_inputs', {}).keys())}
    cleaned = copy.deepcopy(result)
    cleaned['blocker'] = [row for row in cleaned.get('blocker', []) if not (isinstance(row, dict) and str(row.get('object_id', '')) in failed_work_ids and (row.get('required_for_current_task') is True) and row.get('fields') and all((str(value) == 'visual_interval_observations' or str(value).startswith('food_framing') for value in row['fields'])))]
    return cleaned

def privacy_recovery_scope(root: Path, materials: dict[str, Any], *, operation: dict[str, Any] | None=None) -> dict[str, Any]:
    operation = operation if operation is not None else current_operation_for_package(root)
    if not isinstance(operation, dict) or operation.get('revision_context', {}).get('framing_only') is not True:
        return {}
    rejection = materials.get('workflow_rejection', {})
    if rejection.get('operation_id') not in (None, '', operation.get('operation_id')):
        return {}
    requests = operation.get('material_observation', {}).get('requests', {})
    required = [row for row in materials.get('material_result_uncertainties', []) if isinstance(row, dict) and row.get('required_for_current_task') is True and row.get('fields') and all((str(f).startswith('privacy_review') for f in row['fields']))]
    failed_work = {str(row.get('object_id', '')) for row in required} & requests.keys()
    failed_objects = {str(row.get('object_id', '')) for row in required}
    for work_id, request in requests.items():
        targets = set(request.get('targets', {}).get('visual_interval_observations', []))
        if targets & failed_objects:
            failed_work.add(work_id)
    sources = {str(p).replace('\\', '/').casefold() for p in rejection.get('visual_source_files', [])}
    if not sources and (not failed_work):
        return {}
    targets = {oid for wid in failed_work for oid in requests[wid].get('targets', {}).get('visual_interval_observations', [])}
    candidates = {str(row.get('material_interval_id', '')): row for row in materials.get('visual_candidates', []) if isinstance(row, dict)}
    if sources:
        targets.update((oid for oid, row in candidates.items() if str(row.get('source_id', '')).replace('\\', '/').casefold() in sources))
    if not targets or not targets <= candidates.keys():
        raise MaterialAuthoringError('REDACTED_3637')
    paths = sorted({str(candidates[oid]['source_id']) for oid in targets})
    return {'operation_id': operation['operation_id'], 'object_ids': sorted(targets), 'source_files': paths, 'failed_work_ids': sorted(failed_work), 'operation_work_ids': sorted(requests), 'restore_previous_semantics': bool(failed_work)}

def _privacy_repair_base(root: Path, materials: dict[str, Any], catalog: dict[str, Any], base: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
    base = copy.deepcopy(base)
    targets = set(scope['object_ids'])
    current = _observation_input_bindings(catalog, {})
    formal = materials.get('material_observation_objects', {}).get('visual_interval_observations', {})
    restored = {}
    if not scope['restore_previous_semantics']:
        saved_identities = materials.get('material_authoring_inputs', {}).get('object_identities', {})
        if any((saved_identities.get(oid) != catalog.get('object_identities', {}).get(oid) for oid in targets)):
            raise MaterialAuthoringError('REDACTED_3638')
        restored = {oid: copy.deepcopy(formal[oid]) for oid in targets if oid in formal}
    else:
        state = read_json(root / MATERIAL_MODEL_RESULT_RELATIVE)
        excluded = set(scope['operation_work_ids'])
        for work_id, unit in state.get('work_units', {}).items():
            if work_id in excluded:
                continue
            bindings = unit.get('validated_observation_inputs', {})
            matches = {oid for oid in targets & bindings.keys() if not bindings[oid].get('scope') and all((bindings[oid].get(key) == current.get(oid, {}).get(key) for key in ('group', 'source', 'object', 'semantic_transcript')))}
            path = Path(str(unit.get('REDACTED_2426', '')))
            if not matches or not path.is_file():
                continue
            result = _saved_material_result(read_json(path))
            if any((row.get('required_for_current_task') is True for row in result.get('blocker', []))):
                continue
            for oid in matches:
                observation = result.get('artifact', {}).get('visual_interval_observations', {}).get(oid)
                if isinstance(observation, dict) and 'proof_tags' in observation:
                    restored[oid] = copy.deepcopy(observation)
    if set(restored) != targets:
        raise MaterialAuthoringError('REDACTED_3639' + str(sorted(targets - restored.keys())))
    base['artifact']['visual_interval_observations'].update(restored)
    failed = set(scope['failed_work_ids'])
    base['blocker'] = [row for row in base.get('blocker', []) if not (row.get('object_id') in failed | targets and row.get('fields') and all((str(f).startswith('privacy_review') for f in row['fields'])))]
    return base

def _privacy_continuous_plan(root, index, catalog, scope, *, cache_root=None, sampled_result=None):
    try:
        from scripts.aheng_media_inputs import continuous_privacy_frames
        from scripts.aheng_framing_revision import plan_digest
        from scripts.aheng_visual_repetition import visible_source_uses
        from scripts.aheng_stage_contracts import stage_path
    except ImportError:
        from aheng_media_inputs import continuous_privacy_frames
        from aheng_framing_revision import plan_digest
        from aheng_visual_repetition import visible_source_uses
        from aheng_stage_contracts import stage_path
    operation = current_operation_for_package(root)
    if operation.get('operation_id') != scope['operation_id']:
        raise MaterialAuthoringError('REDACTED_3640')
    intervals = {oid: copy.deepcopy(catalog['visual_intervals'][oid]) for oid in scope['object_ids']}
    frames, mappings = ([], {})
    indexed = {str(row['relative_path']).replace('\\', '/').casefold(): row for row in index['materials']}
    for sid in sorted({row['source_id'] for row in intervals.values()}):
        source = catalog['sources'][sid]
        name = source['source_path']
        item = indexed[name.replace('\\', '/').casefold()]
        stat = (root / name).stat()
        if (stat.st_size, stat.st_mtime_ns) != (source['bytes'], source['modified_ns']):
            raise MaterialAuthoringError('REDACTED_3641' + name)
        ranges = [(row['source_start_us'], row['source_end_us']) for row in intervals.values() if row['source_id'] == sid]
        for frame in continuous_privacy_frames(root, name, ranges, cache_root=cache_root):
            frames.append({**frame, 'source_id': sid})
        mappings[sid] = copy.deepcopy(item.get('prestory_roughcut', {}).get('timeline_map', []))
    uses = []
    if sampled_result is None:
        candidates = {row['candidate_id']: row['material_interval_id'] for row in read_json(root / 'REDACTED_1297' / 'materials.json')['visual_candidates']}
        for slot in operation.get('scope_slots', []):
            plan = read_json(stage_path(root, 'execution', slot))
            expected = operation.get('revision_context', {}).get('framing_baselines', {}).get(slot, {})
            if plan_digest(plan) != expected.get('sha256'):
                raise MaterialAuthoringError('REDACTED_3642' + slot)
            for use in visible_source_uses(plan, package_root=root):
                oid = candidates.get(use.get('visual_candidate_id'))
                if oid in intervals:
                    interval = intervals[oid]
                    if not interval['source_start_us'] <= use['source_start_us'] < use['source_end_us'] <= interval['source_end_us']:
                        raise MaterialAuthoringError('REDACTED_3643' + oid)
                    uses.append({**use, 'slot': slot, 'interval_id': oid})
    hints = []
    state_path = root / MATERIAL_MODEL_RESULT_RELATIVE
    state = read_json(state_path) if state_path.is_file() else {}
    current = _observation_input_bindings(catalog, {})
    if sampled_result is not None:
        for oid in intervals:
            review = sampled_result['artifact']['visual_interval_observations'][oid].get('privacy_review') or {}
            for region in review.get('regions', []):
                if region.get('end_us', 0) - region.get('start_us', 0) == 1:
                    hint = {'source_id': intervals[oid]['source_id'], 'observed_point_us': region['start_us'], 'region': {k: region[k] for k in ('label', 'x', 'y', 'width', 'height')}}
                    if hint not in hints:
                        hints.append(hint)
    for work_id in scope.get('operation_work_ids', []):
        unit = state.get('work_units', {}).get(work_id, {})
        path = Path(str(unit.get('REDACTED_2426', '')))
        if not path.is_file():
            continue
        record = read_json(path)
        if not any((r.get('schema', {}).get('REDACTED_3577') == 'material_privacy_only_v1' for r in record.get('requests', []))):
            continue
        answer = json.loads(record['response_text'])
        for oid, observation in answer.get('artifact', {}).get('visual_interval_observations', {}).items():
            binding = unit.get('validated_observation_inputs', {}).get(oid, {})
            if oid not in intervals or any((binding.get(key) != current.get(oid, {}).get(key) for key in ('source', 'object'))):
                continue
            for region in (observation.get('privacy_review') or {}).get('regions', []):
                if region.get('end_us', 0) - region.get('start_us', 0) != 1:
                    continue
                hint = {'source_id': intervals[oid]['source_id'], 'observed_point_us': region['start_us'], 'region': {k: region[k] for k in ('label', 'x', 'y', 'width', 'height')}}
                if hint not in hints:
                    hints.append(hint)
    return {'schema_version': 3, 'privacy_frames': frames, 'privacy_intervals': intervals, 'roughcut_source_mapping': mappings, 'current_visible_source_uses': uses, 'prior_sample_points': sorted(hints, key=lambda r: (r['source_id'], r['observed_point_us'])), 'reference_images': [], 'roughcut_frames': [], 'source_frames': [], 'fixed_pages': []}

def _privacy_frame_schema(frame_ids):

    def obj(properties):
        return {'type': 'object', 'properties': properties, 'required': list(properties), 'REDACTED_11': False}
    box = obj({'label': {'type': 'string'}, **{key: {'type': 'number', 'minimum': 0, 'maximum': 1} for key in ('x', 'y', 'width', 'height')}})
    observation = obj({'contact_result': {'type': 'string', 'enum': ['clear', 'mosaic_required', 'unknown']}, 'regions': {'type': 'array', 'items': box}, 'finding': {'type': 'string'}})
    return {'REDACTED_3577': 'material_privacy_frames_v2', **obj({'artifact': obj({'privacy_frame_observations': obj({fid: copy.deepcopy(observation) for fid in frame_ids})})})}

def _privacy_frame_request(context, plan, unit, *, model):
    ids = set(unit.get('_privacy_frame_ids', [r['frame_id'] for r in plan['privacy_frames']]))
    frames = [copy.deepcopy(r) for r in plan['privacy_frames'] if r['frame_id'] in ids]
    if not frames or len(frames) > 48:
        raise MaterialInputCapacityError('REDACTED_3644')
    targets = set(unit['questions']['visual_interval_observations'])
    intervals = {oid: copy.deepcopy(plan['privacy_intervals'][oid]) for oid in sorted(targets)}
    attachment = {**copy.deepcopy(plan), 'privacy_frames': frames, 'privacy_intervals': intervals}
    by_source = {}
    for frame in frames:
        geometry = {k: frame[k] for k in ('encoded_width', 'encoded_height', 'width', 'height', 'rotation_degrees', 'coordinate_space')}
        if frame['source_id'] in by_source and by_source[frame['source_id']] != geometry:
            raise MaterialAuthoringError('REDACTED_3645')
        by_source[frame['source_id']] = geometry
    pages = _material_contact_sheet_specs({'roughcut_frames': frames})
    image_input = [{'attachment_index': i, 'kind': 'continuous_source_frames', 'cells': [{'cell_ref': f'F{j + 1}', 'frame_id': row['frame_id'], 'source_id': row['source_id'], 'source_start_us': row['source_start_us'], 'source_end_us': row['source_end_us']} for j, row in enumerate(page['frames'])]} for i, page in enumerate(pages, 1)]
    prompt_input = {'task': 'REDACTED_3646', 'coordinate_contract': 'REDACTED_3647', 'coverage_contract': 'REDACTED_3648', 'review_contract': 'REDACTED_3649', 'source_display_geometry': by_source, 'object_intervals': intervals, 'actual_media_inputs': image_input, 'roughcut_source_mapping': {sid: plan['roughcut_source_mapping'].get(sid, []) for sid in sorted(by_source)}, 'current_visible_source_uses': [r for r in plan['current_visible_source_uses'] if r['interval_id'] in targets], 'prior_sample_points': [r for r in plan['prior_sample_points'] if any((f['source_id'] == r['source_id'] and f['source_start_us'] <= r['observed_point_us'] < f['source_end_us'] for f in frames))]}
    attachment['prior_sample_points'] = copy.deepcopy(prompt_input['prior_sample_points'])
    request = {'schema_version': 2, 'model_selection': model or 'configured_default', 'model_input': prompt_input, 'semantic_identity_model_input': copy.deepcopy(prompt_input), 'media_attachments': attachment, 'result_contract': _privacy_frame_schema([f['frame_id'] for f in frames]), 'required_information': copy.deepcopy(unit['questions'])}
    identity = {'model_input': prompt_input, 'frames': [{k: v for k, v in f.items() if k != 'output'} for f in frames], 'required_information': request['required_information']}
    request['work_id'] = hashlib.sha256(json.dumps(identity, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    request['prompt'] = json.dumps(prompt_input, ensure_ascii=False, separators=(',', ':'))
    request['input_metrics'] = {'text_characters': len(request['prompt']), 'independent_image_count': len(pages), 'underlying_image_count': len(frames), 'image_pixels': sum((p['width'] * p['height'] for p in pages)), 'output_object_count': len(frames)}
    if len(pages) > 12 or request['input_metrics']['image_pixels'] > 96000000 or len(request['prompt']) > 120000:
        raise MaterialInputCapacityError('REDACTED_3650')
    return request

def _split_privacy_frame_units(context, plan, unit, *, model):
    targets = set(unit['questions']['visual_interval_observations'])
    frames = [r for r in plan['privacy_frames'] if any((r['source_id'] == plan['privacy_intervals'][oid]['source_id'] and r['source_start_us'] < plan['privacy_intervals'][oid]['source_end_us'] and (r['source_end_us'] > plan['privacy_intervals'][oid]['source_start_us']) for oid in targets))]
    frames.sort(key=lambda r: (r['source_id'], r['source_start_us'], r['frame_id']))
    jobs = []
    for offset in range(0, len(frames), 48):
        batch = frames[offset:offset + 48]
        batch_ids = {r['frame_id'] for r in batch}
        needed = {oid for oid in targets if any((r['source_id'] == plan['privacy_intervals'][oid]['source_id'] and r['source_start_us'] < plan['privacy_intervals'][oid]['source_end_us'] and (r['source_end_us'] > plan['privacy_intervals'][oid]['source_start_us']) for r in batch))}
        child = subset_observation_work_unit(unit, needed)
        child['_privacy_frame_ids'] = sorted(batch_ids)
        child['include_package_references'] = False
        jobs.append((child, _privacy_frame_request(context, plan, child, model=model)))
    return jobs

def _privacy_frame_images(root, plan, namespace):
    pages = []
    font_path = Path('REDACTED_3602')
    font = ImageFont.truetype(str(font_path), 16) if font_path.is_file() else ImageFont.load_default()
    for i, spec in enumerate(_material_contact_sheet_specs({'roughcut_frames': plan['privacy_frames']}), 1):
        path = root / 'REDACTED_1301' / 'REDACTED_1954' / 'REDACTED_3651' / namespace / f'REDACTED_2632{i:03d}REDACTED_2633'
        path.parent.mkdir(parents=True, exist_ok=True)
        with Image.new('RGB', (spec['width'], spec['height']), (16, 16, 16)) as sheet:
            draw = ImageDraw.Draw(sheet)
            for j, row in enumerate(spec['frames']):
                source = root / row['source']
                stat = source.stat()
                if (stat.st_size, stat.st_mtime_ns) != (row['source_identity']['bytes'], row['source_identity']['modified_ns']):
                    raise MaterialAuthoringError('REDACTED_3652')
                with Image.open(row['output']) as opened:
                    if opened.size != (row['width'], row['height']):
                        raise MaterialAuthoringError('REDACTED_3653')
                    thumb = ImageOps.contain(opened.convert('RGB'), MATERIAL_CONTACT_THUMB_SIZE, method=Image.Resampling.LANCZOS)
                x = j % MATERIAL_CONTACT_SHEET_COLUMNS * MATERIAL_CONTACT_THUMB_SIZE[0]
                y = j // MATERIAL_CONTACT_SHEET_COLUMNS * (MATERIAL_CONTACT_THUMB_SIZE[1] + MATERIAL_CONTACT_LABEL_HEIGHT)
                sheet.paste(thumb, (x + (MATERIAL_CONTACT_THUMB_SIZE[0] - thumb.width) // 2, y + (MATERIAL_CONTACT_THUMB_SIZE[1] - thumb.height) // 2))
                thumb.close()
                draw.text((x + 4, y + MATERIAL_CONTACT_THUMB_SIZE[1] + 7), f"F{j + 1}REDACTED_749{row['source_start_us'] / 1000000.0:.3f}-{row['source_end_us'] / 1000000.0:.3f}s", font=font, fill=(255, 235, 180))
            temporary = path.with_suffix('.tmp.jpg')
            sheet.save(temporary, quality=94)
            temporary.replace(path)
        pages.append(path)
    return pages

def _resolve_privacy_boundary_unknowns(observations, frames):
    resolved = copy.deepcopy(observations)
    by_source = {}
    for frame in frames.values():
        by_source.setdefault(frame['source_id'], []).append(frame)
    for source_frames in by_source.values():
        source_frames.sort(key=lambda frame: frame['source_start_us'])
        for index, frame in enumerate(source_frames):
            fid = frame['frame_id']
            row = resolved[fid]
            if row['contact_result'] != 'unknown' or index == 0 or index + 1 >= len(source_frames):
                continue
            previous_frame = source_frames[index - 1]
            next_frame = source_frames[index + 1]
            if previous_frame['source_end_us'] != frame['source_start_us'] or frame['source_end_us'] != next_frame['source_start_us']:
                continue
            previous = resolved[previous_frame['frame_id']]
            following = resolved[next_frame['frame_id']]
            if {previous['contact_result'], following['contact_result']} != {'clear', 'mosaic_required'}:
                continue
            masked = previous if previous['contact_result'] == 'mosaic_required' else following
            if not masked['regions']:
                continue
            original_finding = str(row.get('finding', '')).strip()
            row['contact_result'] = 'mosaic_required'
            row['regions'] = copy.deepcopy(masked['regions'])
            row['finding'] = 'REDACTED_3654' + (f'REDACTED_257{original_finding}' if original_finding else '')
    return resolved

def _merge_privacy_frame_returns(values, base, plan):
    observations = {}
    for value in values:
        for fid, row in value['artifact']['privacy_frame_observations'].items():
            if fid in observations and observations[fid] != row:
                raise MaterialAuthoringError('REDACTED_3655' + fid)
            observations[fid] = copy.deepcopy(row)
    frames = {r['frame_id']: r for r in plan['privacy_frames']}
    if set(observations) != set(frames):
        raise MaterialAuthoringError('REDACTED_3656')
    observations = _resolve_privacy_boundary_unknowns(observations, frames)
    for fid, row in observations.items():
        status, boxes = (row['contact_result'], row['regions'])
        if status == 'unknown':
            raise MaterialAuthoringError(f"REDACTED_3657{fid}REDACTED_3658{row['finding']}")
        if status == 'clear' and boxes or (status == 'mosaic_required' and (not boxes)):
            raise MaterialAuthoringError('REDACTED_3659' + fid)
        if any((b['width'] <= 0 or b['height'] <= 0 or b['x'] + b['width'] > 1.000001 or (b['y'] + b['height'] > 1.000001) for b in boxes)):
            raise MaterialAuthoringError('REDACTED_3660' + fid)
    merged = copy.deepcopy(base)
    for oid, interval in plan['privacy_intervals'].items():
        a, b = (interval['source_start_us'], interval['source_end_us'])
        selected = sorted([f for f in frames.values() if f['source_id'] == interval['source_id'] and f['source_start_us'] < b and (f['source_end_us'] > a)], key=lambda f: f['source_start_us'])
        cursor, regions = (a, [])
        for frame in selected:
            left, right = (max(a, frame['source_start_us']), min(b, frame['source_end_us']))
            if left != cursor:
                raise MaterialAuthoringError('REDACTED_3661' + oid)
            cursor = right
            for region in observations[frame['frame_id']]['regions']:
                regions.append({**copy.deepcopy(region), 'frame_id': frame['frame_id'], 'start_us': left, 'end_us': right})
        if cursor != b:
            raise MaterialAuthoringError('REDACTED_3662' + oid)
        merged['artifact']['visual_interval_observations'][oid]['privacy_review'] = {'contact_result': 'mosaic_required' if regions else 'clear', 'finding': 'REDACTED_3663', 'regions': regions, 'frame_ids': [f['frame_id'] for f in selected]}
    completed = set(plan['privacy_intervals'])
    completed_sources = {str(plan['privacy_intervals'][oid].get('source_id', '')) for oid in completed if isinstance(plan['privacy_intervals'].get(oid), dict)}
    unresolved_package_privacy = any((isinstance(observation.get('privacy_review'), dict) and observation['privacy_review'].get('contact_result') is None and str(observation['privacy_review'].get('finding', '')).strip() for observation in merged['artifact']['visual_interval_observations'].values()))
    unresolved_sources = {str(plan['privacy_intervals'][oid].get('source_id', '')) for oid, observation in merged['artifact']['visual_interval_observations'].items() if oid in plan['privacy_intervals'] and isinstance(plan['privacy_intervals'].get(oid), dict) and isinstance(observation.get('privacy_review'), dict) and (observation['privacy_review'].get('contact_result') is None) and str(observation['privacy_review'].get('finding', '')).strip()}
    merged['blocker'] = [row for row in merged.get('blocker', []) if not (row.get('fields') and all((str(field).startswith('privacy_review') for field in row['fields'])) and (row.get('object_id') in completed or (row.get('object_type') == 'source' and row.get('object_id') in completed_sources and (row.get('object_id') not in unresolved_sources)) or (row.get('object_type') == 'package' and (not unresolved_package_privacy))))]
    return merged

def _pending_privacy_intervals(catalog, context, result):
    package_privacy_required = any((blocker.get('required_for_current_task') and blocker.get('object_type') == 'package' and blocker.get('fields') and all((str(field).startswith('privacy_review') for field in blocker['fields'])) for blocker in result.get('blocker', [])))
    source_privacy_required = {str(blocker.get('object_id', '')) for blocker in result.get('blocker', []) if blocker.get('required_for_current_task') and blocker.get('object_type') == 'source' and blocker.get('fields') and all((str(field).startswith('privacy_review') for field in blocker['fields']))}
    reobserved_visual_sources = {str(value).casefold() for value in (context.get('visual_reobservation') or {}).get('source_files', []) if str(value).strip()}

    def interval_source(oid):
        interval = catalog.get('visual_intervals', {}).get(oid, {})
        source_id = str(interval.get('source_id', ''))
        source = catalog.get('sources', {}).get(source_id, {})
        return (source_id, str(source.get('source_path', '')).casefold())
    return sorted((oid for oid, observation in result['artifact']['visual_interval_observations'].items() if any((region.get('end_us', 0) - region.get('start_us', 0) == 1 and (not region.get('frame_id')) for region in (observation.get('privacy_review') or {}).get('regions', []))) or ((package_privacy_required or interval_source(oid)[0] in source_privacy_required or interval_source(oid)[1] in reobserved_visual_sources) and isinstance(observation.get('privacy_review'), dict) and (observation['privacy_review'].get('contact_result') is None) and str(observation['privacy_review'].get('finding', '')).strip())))

def _complete_sampled_privacy(root, index, catalog, context, result, *, model, timeout_seconds, max_parallel_semantic_batches):
    targets = _pending_privacy_intervals(catalog, context, result)
    approved = [oid for oid, observation in result['artifact']['visual_interval_observations'].items() if (observation.get('privacy_review') or {}).get('frame_ids')]
    if context.get('privacy_only_reobservation') or not (targets or approved):
        return (result, [], {'actual_model_calls': 0}, None)
    operation = current_operation_for_package(root)
    scope = {'operation_id': operation['operation_id'], 'object_ids': sorted(set(targets + approved))}
    plan = _privacy_continuous_plan(root, index, catalog, scope, sampled_result=result)
    if not targets:
        return (result, [], {'actual_model_calls': 0}, plan)
    pending_intervals = {oid: plan['privacy_intervals'][oid] for oid in targets}
    pending_plan = {**plan, 'privacy_intervals': pending_intervals, 'privacy_frames': [f for f in plan['privacy_frames'] if any((f['source_id'] == i['source_id'] and f['source_start_us'] < i['source_end_us'] and (f['source_end_us'] > i['source_start_us']) for i in pending_intervals.values()))]}
    rows = {oid: {'group': 'visual_interval_observations', 'source': catalog['sources'][catalog['visual_intervals'][oid]['source_id']], 'actual_inputs': []} for oid in targets}
    unit = subset_observation_work_unit({'_object_rows': rows, 'include_package_references': False}, targets)
    privacy_context = {**context, 'privacy_only_reobservation': scope}
    merged, images, _reused, counts = _execute_material_work_units(root, index, privacy_context, pending_plan, [unit], base_result=result, object_catalog=catalog, model=model, timeout_seconds=timeout_seconds, max_parallel_semantic_batches=max_parallel_semantic_batches)
    return (merged, images, counts, plan)

def _remove_registered_excluded_visuals(root: Path, catalog: dict[str, Any], result: dict[str, Any]) -> tuple[dict[str, Any], set[str]]:
    try:
        from scripts.aheng_editorial_profile import current_profile
    except ImportError:
        from aheng_editorial_profile import current_profile
    excluded_paths = {str(Path(row['path']).expanduser().resolve()).casefold() for row in current_profile(root).get('excluded_sources', []) if isinstance(row, dict) and str(row.get('path', '')).strip()}
    if not excluded_paths:
        return (result, set())
    excluded_source_ids = {str(source_id) for source_id, source in catalog.get('sources', {}).items() if isinstance(source, dict) and str((root / str(source.get('source_path', ''))).resolve()).casefold() in excluded_paths}
    excluded_interval_ids = {str(interval_id) for interval_id, interval in catalog.get('visual_intervals', {}).items() if isinstance(interval, dict) and str(interval.get('source_id', '')) in excluded_source_ids}
    if not excluded_interval_ids:
        return (result, set())
    filtered = copy.deepcopy(result)
    observations = filtered.get('artifact', {}).get('visual_interval_observations', {})
    for interval_id in excluded_interval_ids:
        observations.pop(interval_id, None)
    filtered['blocker'] = [row for row in filtered.get('blocker', []) if not (isinstance(row, dict) and (str(row.get('object_id', '')) in excluded_interval_ids or (str(row.get('object_id', '')) in excluded_source_ids and row.get('fields') and all((str(field).startswith('privacy_review') for field in row['fields'])))))]
    return (filtered, excluded_interval_ids)

def pending_visual_input_recovery(package_root: Path, materials: dict[str, Any]) -> list[str]:
    return sorted(set(_pending_visual_input_objects(package_root, materials).values()))

def _saved_take_recompile(root: Path, index: dict[str, Any], materials: dict[str, Any]) -> dict[str, Any] | None:
    targets = _take_reobservation_sources(materials)
    path = root / MATERIAL_MODEL_RESULT_RELATIVE
    if not targets or not path.is_file():
        return None
    saved = read_json(path)
    result = saved.get('result')
    if not isinstance(result, dict):
        return None
    observations = result.get('artifact', {}).get('source_observations', {})
    required = {}
    current_inputs = _observation_input_bindings(_program_catalog_from_context(build_material_context(root, index)), materials.get('workflow_rejection', {}))
    indexed = {str(row['relative_path']).replace('\\', '/').casefold(): row for row in index.get('materials', [])}
    for name in targets:
        item = indexed.get(name.replace('\\', '/').casefold())
        if item is None:
            return None
        sid = _object_token('SRC', str(item['relative_path']).replace('\\', '/').casefold())
        observation = observations.get(sid)
        if not isinstance(observation, dict) or not observation.get('contextual_take_review'):
            return None
        try:
            decision = observation['contextual_take_review']
            if item.get('source_transcription_corrections'):
                decision = _corrected_returned_take_review(item, sid, decision, saved.get('work_units', {}))
            bound = bind_contextual_take_review(item, decision)
        except PrestoryRoughcutError:
            return None
        if bound != item.get('contextual_take_review'):
            return None
        stat = (root / item['relative_path']).stat()
        if (stat.st_size, stat.st_mtime_ns) != (item['bytes'], item['modified_ns']):
            return None
        required[sid] = observation
    proven = set()
    units = saved.get('work_units', {})
    for unit in units.values() if isinstance(units, dict) else units:
        response_path = Path(str(unit.get('REDACTED_2426', '')))
        if not response_path.is_file():
            continue
        validated_inputs = unit.get('validated_observation_inputs', {})
        record = read_json(response_path)
        if not record.get('response_text'):
            continue
        matching_sources = set()
        for request in record.get('requests', []):
            try:
                prompt, _ = json.JSONDecoder().raw_decode(str(request.get('prompt', '')).lstrip())
            except ValueError:
                continue
            old_feedback = prompt.get('take_reobservation', {})
            for name in targets:
                sid = _object_token('SRC', name.replace('\\', '/').casefold())
                old = old_feedback.get('requirements_by_source', {}).get(name.replace('\\', '/').casefold()) if 'requirements_by_source' in old_feedback else source_feedback(old_feedback.get('reason', {}), 'take', name)
                if sid in prompt.get('object_catalog', {}).get('sources', {}) and validated_inputs.get(sid) == current_inputs.get(sid) and (old == source_feedback(materials.get('workflow_rejection', {}), 'take', name)):
                    matching_sources.add(sid)
        if not matching_sources:
            continue
        try:
            answer = json.loads(record['response_text'])
        except ValueError:
            continue
        for sid, observation in answer.get('artifact', {}).get('source_observations', {}).items():
            if sid in required and sid in matching_sources and (observation == required[sid]):
                proven.add(sid)
    return copy.deepcopy(result) if proven == set(required) else None

def _observation_input_bindings(catalog: dict[str, Any], rejection: dict[str, Any]) -> dict[str, Any]:
    result = {}
    groups = {'source_observations': 'sources', 'speech_locator_observations': 'speech_locators', 'visual_interval_observations': 'visual_intervals'}
    for group, field in groups.items():
        for oid, obj in catalog.get(field, {}).items():
            sid = oid if field == 'sources' else obj.get('source_id')
            source = catalog.get('sources', {}).get(sid, {})
            context = catalog.get('source_context', {}).get(sid, {})
            kind = 'visual' if field == 'visual_intervals' else 'take'
            result[oid] = {'group': group, 'source': source_semantic_identity(source), 'object': copy.deepcopy(catalog.get('object_identities', {}).get(oid)), 'semantic_transcript': copy.deepcopy(context.get('semantic_transcript', {})), 'feedback': source_feedback(rejection, kind, str(source.get('source_path', ''))), 'material_result_contract_version': MATERIAL_RESULT_CONTRACT_VERSION}
    return result

def _saved_material_result(record: dict[str, Any]) -> dict[str, Any]:
    result = json.loads(record['response_text'])
    schemas = [row['schema'] for row in record.get('requests', []) if isinstance(row.get('schema'), dict)]
    if schemas:
        schema = schemas[0]
        if any((value != schema for value in schemas[1:])):
            raise MaterialAuthoringError('REDACTED_3664')
        if schema.get('REDACTED_3577') == 'material_observations_model_v2':
            result = _validated_model_result(result, schema)
        else:
            try:
                result = validate_material_result(result, schema)
            except MaterialResultContractError as exc:
                raise MaterialAuthoringError(f'REDACTED_3665{exc}') from exc
    return _adapt_material_result_shape(result)

def _reuse_completed_material_objects(root: Path, catalog: dict[str, Any], rejection: dict[str, Any], adapted: dict[str, Any]) -> int:
    path = root / MATERIAL_MODEL_RESULT_RELATIVE
    if not path.is_file():
        return 0
    state = read_json(path)
    current = _observation_input_bindings(catalog, rejection)
    restored = set()
    for unit in state.get('work_units', {}).values():
        inputs = unit.get('validated_observation_inputs', {})
        matches = {oid for oid, value in inputs.items() if value == current.get(oid) and adapted.get('REDACTED_3494', {}).get(oid, {}).get('state') in {'missing', 'source_changed', 'missing_for_current_use'}}
        if not matches:
            continue
        response = Path(str(unit.get('REDACTED_2426', '')))
        if not response.is_file():
            continue
        try:
            record = read_json(response)
            answer = _saved_material_result(record)
        except (ValueError, KeyError, TypeError):
            continue
        coverage = _request_visual_coverage(record)
        matches = {oid for oid in matches if not (current[oid]['group'] == 'visual_interval_observations' and coverage.get(oid) is False)}
        for oid in matches:
            group = current[oid]['group']
            observation = answer.get('artifact', {}).get(group, {}).get(oid)
            if isinstance(observation, dict):
                adapted['REDACTED_3494'][oid] = {'object_id': oid, 'group': group, 'state': 'returned_uncompiled', 'observation': copy.deepcopy(observation)}
                restored.add(oid)
        parent_source_ids = {str(current[oid].get('object', {}).get('source_id', '')) for oid in matches if current[oid]['group'] != 'source_observations'}
        for source_id in parent_source_ids:
            source_input = current.get(source_id)
            source_record = adapted.get('REDACTED_3494', {}).get(source_id, {})
            observation = answer.get('artifact', {}).get('source_observations', {}).get(source_id)
            matching_children = [oid for oid in matches if str(current[oid].get('object', {}).get('source_id', '')) == source_id]
            if not source_id or not isinstance(source_input, dict) or source_record.get('state') not in {'missing', 'source_changed', 'missing_for_current_use'} or (not isinstance(observation, dict)) or (not str(observation.get('content') or '').strip()) or (not isinstance(observation.get('has_person_action'), bool)) or (not any((current[oid].get('source') == source_input.get('source') and current[oid].get('semantic_transcript') == source_input.get('semantic_transcript') for oid in matching_children))):
                continue
            adapted['REDACTED_3494'][source_id] = {'object_id': source_id, 'group': 'source_observations', 'state': 'returned_uncompiled', 'observation': copy.deepcopy(observation)}
            restored.add(source_id)
        valid_objects = {oid for oid, value in inputs.items() if value == current.get(oid)}
        for binding in answer.get('artifact', {}).get('fact_sources', []):
            refs = binding.get('source_refs', [])
            match = re.fullmatch('REDACTED_3666', str(binding.get('fact_ref', '')))
            if not match or not refs or (not set(refs) <= valid_objects):
                continue
            group, position = (match.group(1), int(match.group(2)))
            values = answer.get('artifact', {}).get('facts', {}).get(group, [])
            if group not in FACT_GROUPS or position >= len(values):
                continue
            target = adapted.setdefault('facts', {}).setdefault(group, [])
            if values[position] not in target:
                target.append(values[position])
            rebound = {'fact_ref': f'REDACTED_3493{group}[{target.index(values[position])}]', 'source_refs': refs}
            saved_facts = adapted.setdefault('fact_sources', [])
            if rebound not in saved_facts:
                saved_facts.append(copy.deepcopy(rebound))
        for blocker in answer.get('blocker', []):
            if blocker.get('object_id') in matches and blocker not in adapted.setdefault('blocker', []):
                adapted['blocker'].append(copy.deepcopy(blocker))
    return len(restored)

def plan_incremental_material_work(package_root: Path, requested_slots: list[str], *, speech_need: str='auto', index: dict[str, Any] | None=None, catalog: dict[str, Any] | None=None, prepare_inputs: bool=False, reobserve_visual_sources: list[str] | None=None, recover_visual_object_ids: set[str] | None=None, committed_materials_current: bool | None=None, prepared_index_current: bool=False) -> dict[str, Any]:
    package_root = package_root.expanduser().resolve()
    index_path = package_root / INDEX_RELATIVE
    current_index = index if index is not None else read_json(index_path) if index_path.is_file() else None
    formal_materials_path = package_root / 'REDACTED_1297' / 'materials.json'
    saved_paths = (formal_materials_path,) if formal_materials_path.is_file() else (package_root / MATERIAL_DRAFT_RELATIVE, package_root / MATERIAL_MODEL_RESULT_RELATIVE)
    saved_documents: list[dict[str, Any]] = []
    saved_by_path: dict[Path, dict[str, Any]] = {}
    for path in saved_paths:
        if path.is_file():
            try:
                saved = read_json(path)
            except (OSError, ValueError):
                continue
            if saved:
                saved_documents.append(saved)
                saved_by_path[path] = saved
    rejection_path = material_rejection_path(package_root)
    rejection_document = saved_by_path.get(rejection_path, {})
    reobserve_visual_sources = _visual_reobservation_sources(rejection_document, reobserve_visual_sources)
    review_take_sources = _take_reobservation_sources(rejection_document)
    operation = current_operation_for_package(package_root)
    operation = copy.deepcopy(operation) if isinstance(operation, dict) else {}
    operation['committed_materials_available'] = committed_materials_available(package_root) if committed_materials_current is None else committed_materials_current
    speech_need = _resolve_material_speech_need(speech_need, materials_available=operation['committed_materials_available'], reobserve_visual_sources=reobserve_visual_sources, review_take_sources=review_take_sources)
    existing_slots = [path.stem.removesuffix('_story').upper() for path in (package_root / 'REDACTED_1297').glob('REDACTED_2211')] if (package_root / 'REDACTED_1297').is_dir() else []
    index_preparation = [] if prepared_index_current else material_index_preparation(package_root, current_index, speech_need=speech_need)
    if index_preparation:
        return parse_incremental_work(operation=operation, requested_slots=requested_slots, existing_slots=existing_slots, catalog={}, adapted_observations={}, speech_need=speech_need, index_preparation=index_preparation)
    reusable_committed_materials = formal_materials_path.is_file() and operation.get('committed_materials_available') is True and (speech_need in {'reuse_only', 'visual_only'}) and (not reobserve_visual_sources) and (not operation.get('required_material_information')) and (not review_take_sources) and (not operation.get('required_proxy_object_ids')) and (catalog is None)
    if reusable_committed_materials:
        reused = parse_incremental_work(operation=operation, requested_slots=requested_slots, existing_slots=existing_slots, catalog={}, adapted_observations={}, speech_need=speech_need)
        reused.update(status='current_committed_materials_reused', reused_committed_observations=True)
        return reused
    if speech_need == 'visual_only':
        catalog = _build_visual_only_catalog(package_root, current_index)
    else:
        catalog = catalog or build_material_object_catalog(package_root, current_index)
    adapted = adapt_saved_observations(catalog, {})
    for saved in saved_documents:
        current = adapt_saved_observations(catalog, saved, current_object_identities=catalog.get('object_identities', {}))
        for object_id, row in current.get('REDACTED_3494', {}).items():
            if row.get('state') != 'missing':
                adapted['REDACTED_3494'][object_id] = copy.deepcopy(row)
        if any(current.get('facts', {}).values()):
            adapted['facts'] = copy.deepcopy(current['facts'])
            adapted['fact_sources'] = copy.deepcopy(current.get('fact_sources', []))
        if current.get('blocker'):
            adapted['blocker'] = copy.deepcopy(current['blocker'])
    for source_id, source_row in catalog.get('sources', {}).items():
        if not isinstance(source_row, dict) or source_row.get('visual_eligibility_policy') != ABORTED_TAKE_VISUAL_POLICY:
            continue
        adapted['REDACTED_3494'][source_id] = {'object_id': source_id, 'group': 'source_observations', 'state': 'usable', 'observation': {'content': 'REDACTED_3667', 'subjects': [], 'actions': [], 'scenes': [], 'has_person_action': False, 'selection_summary': 'REDACTED_3668', 'dialogue_relationships': []}}
    new_source_ids: set[str] = set()
    if formal_materials_path.is_file():
        new_source_ids = {source_id for source_id in catalog.get('sources', {}) if adapted.get('REDACTED_3494', {}).get(source_id, {}).get('state') == 'missing'}
        for object_id, source_id in catalog.get('object_source_ids', {}).items():
            if source_id not in new_source_ids:
                continue
            row = adapted.get('REDACTED_3494', {}).get(object_id)
            if isinstance(row, dict) and row.get('state') == 'missing':
                row['state'] = 'missing_for_current_use'
    for oid, interval in catalog.get('visual_intervals', {}).items():
        if isinstance(interval.get('reused_observation'), dict):
            adapted['REDACTED_3494'][oid] = {'object_id': oid, 'group': 'visual_interval_observations', 'state': 'usable', 'observation': copy.deepcopy(interval['reused_observation'])}
    locator_by_interval = {(str(row.get('source_id', '')), int(row.get('source_start_us', -1)), int(row.get('source_end_us', -1))): locator_id for locator_id, row in catalog.get('speech_locators', {}).items() if isinstance(row, dict)}
    for interval_id, interval in catalog.get('visual_intervals', {}).items():
        if not isinstance(interval, dict):
            continue
        locator_id = locator_by_interval.get((str(interval.get('source_id', '')), int(interval.get('source_start_us', -1)), int(interval.get('source_end_us', -1))))
        locator_record = adapted.get('REDACTED_3494', {}).get(locator_id, {})
        interval_record = adapted.get('REDACTED_3494', {}).get(interval_id, {})
        locator_observation = locator_record.get('observation', {})
        interval_observation = interval_record.get('observation', {})
        if locator_id and isinstance(locator_observation, dict) and (locator_observation.get('speaker_visible') is True) and isinstance(interval_observation, dict) and (not str(interval_observation.get('visible_evidence') or '').strip()):
            adapted['REDACTED_3494'][interval_id] = {'object_id': interval_id, 'group': 'visual_interval_observations', 'state': 'missing', 'observation': None}
    if reobserve_visual_sources:
        requested_paths = {value.replace('\\', '/').casefold() for value in reobserve_visual_sources}
        source_ids = {key for key, row in catalog.get('sources', {}).items() if str(row.get('source_path', '')).replace('\\', '/').casefold() in requested_paths}
        matched_paths = {str(catalog['sources'][key]['source_path']).replace('\\', '/').casefold() for key in source_ids}
        if matched_paths != requested_paths:
            raise MaterialAuthoringError(f'REDACTED_3669{sorted(requested_paths - matched_paths)}')
        targets = {key for key, row in catalog.get('visual_intervals', {}).items() if row.get('source_id') in source_ids}
        if recover_visual_object_ids is not None:
            missing_ids = recover_visual_object_ids - targets
            if missing_ids:
                saved_identities = rejection_document.get('material_authoring_inputs', {}).get('object_identities', {})
                missing_paths = set()
                for object_id in missing_ids:
                    old_interval = saved_identities.get(object_id, {})
                    old_source = saved_identities.get(str(old_interval.get('source_id', '')), {})
                    path = str(old_source.get('source_path', '')).replace('\\', '/').casefold()
                    if not path:
                        raise MaterialAuthoringError('REDACTED_3670')
                    missing_paths.add(path)
                if not missing_paths <= requested_paths:
                    raise MaterialAuthoringError('REDACTED_3670')
            else:
                targets = targets & recover_visual_object_ids
        if not targets:
            raise MaterialAuthoringError('REDACTED_3671')
        required_information = operation.setdefault('required_material_information', {})
        for group, rows in (('source_observations', catalog.get('sources', {})), ('speech_locator_observations', catalog.get('speech_locators', {})), ('visual_interval_observations', catalog.get('visual_intervals', {}))):
            added = {object_id for object_id, row in rows.items() if (object_id if group == 'source_observations' else row.get('source_id')) in new_source_ids}
            if group == 'visual_interval_observations':
                added.update(targets)
            required_information[group] = sorted(set(required_information.get(group, [])) | added)
        for object_id in targets:
            adapted['REDACTED_3494'][object_id] = {'object_id': object_id, 'group': 'visual_interval_observations', 'state': 'missing_for_current_use', 'observation': None}
    if review_take_sources:
        requested_paths = {value.replace('\\', '/').casefold() for value in review_take_sources}
        source_ids = {key for key, row in catalog.get('sources', {}).items() if str(row.get('source_path', '')).replace('\\', '/').casefold() in requested_paths}
        matched = {str(catalog['sources'][key]['source_path']).replace('\\', '/').casefold() for key in source_ids}
        if matched != requested_paths:
            raise MaterialAuthoringError(f'REDACTED_3672{sorted(requested_paths - matched)}')
        groups = {'source_observations': source_ids, 'speech_locator_observations': {key for key, row in catalog.get('speech_locators', {}).items() if row.get('source_id') in source_ids}}
        required_information = operation.setdefault('required_material_information', {})
        for group, targets in groups.items():
            required_information[group] = sorted(set(required_information.get(group, [])) | targets)
            for object_id in targets:
                adapted['REDACTED_3494'][object_id] = {'object_id': object_id, 'group': group, 'state': 'missing_for_current_use', 'observation': None}
    _reuse_completed_material_objects(package_root, catalog, rejection_document.get('workflow_rejection', {}), adapted)
    if reobserve_visual_sources:
        for object_id in targets:
            adapted['REDACTED_3494'][object_id] = {'object_id': object_id, 'group': 'visual_interval_observations', 'state': 'missing_for_current_use', 'observation': None}
    privacy_scope = privacy_recovery_scope(package_root, rejection_document)
    if privacy_scope:
        for oid in privacy_scope['object_ids']:
            if oid in adapted.get('REDACTED_3494', {}):
                adapted['REDACTED_3494'][oid].update(state='missing_for_current_use', observation=None)
    operation['required_proxy_object_ids'] = sorted({str(value) for value in operation.get('required_proxy_object_ids', []) if str(value).strip()})
    required = resolve_required_material_information(operation, catalog, adapted)
    if speech_need in {'visual_only', 'reuse_only'} and (not reobserve_visual_sources) and (not review_take_sources):
        for locator_id in catalog.get('speech_locators', {}):
            row = adapted.get('REDACTED_3494', {}).get(locator_id)
            if isinstance(row, dict) and row.get('state') == 'source_changed' and isinstance(row.get('observation'), dict):
                row['state'] = 'usable'
        required['speech_locator_observations'] = set(catalog.get('speech_locators', {}))
    pending_input_ids = {object_id for group, object_ids in required.items() for object_id in object_ids if adapted.get('REDACTED_3494', {}).get(object_id, {}).get('state', 'missing') in {'missing', 'source_changed', 'missing_for_current_use'}}
    sources_for_object = {object_id: catalog['sources'].get(source_id, {}) for object_id, source_id in catalog.get('object_source_ids', {}).items()}
    actual_inputs: dict[str, list[dict[str, Any]]] = {}
    for object_id, source_id in catalog.get('object_source_ids', {}).items():
        if object_id not in pending_input_ids:
            continue
        source_context = catalog.get('source_context', {}).get(source_id, {})
        records = _indexed_source_frame_records(source_context)
        target = catalog.get('visual_intervals', {}).get(object_id) or catalog.get('speech_locators', {}).get(object_id) or {}
        start_us = target.get('source_start_us')
        end_us = target.get('source_end_us')
        if isinstance(start_us, int) and isinstance(end_us, int) and (end_us > start_us):
            records = [row for row in records if start_us <= int(row.get('actual_at_us', -1)) < end_us]
        if prepare_inputs and (not records) and (object_id in catalog.get('visual_intervals', {})):
            interval = catalog['visual_intervals'][object_id]
            start_us = int(interval.get('source_start_us', -1))
            end_us = int(interval.get('source_end_us', -1))
            source_path = str(catalog.get('sources', {}).get(source_id, {}).get('source_path', ''))
            if source_path and start_us >= 0 and (end_us > start_us):
                at_us = start_us + (end_us - start_us) // 2
                records = [{'path': str(cached_media_frame(package_root, source_path, at_us)), 'requested_at_us': at_us, 'actual_at_us': at_us}]
        frame_pixels = int(source_context.get('width', 0) or 0) * int(source_context.get('height', 0) or 0)
        if frame_pixels > 0 and len(records) > 1:
            max_frames = max(1, 80000000 // frame_pixels)
            if len(records) > max_frames:
                selected_indexes = [round(index * (len(records) - 1) / (max_frames - 1)) for index in range(max_frames)] if max_frames > 1 else [len(records) // 2]
                records = [records[index] for index in selected_indexes]
        actual_inputs[object_id] = [{'kind': 'image', 'source_id': source_id, 'path': str(frame.get('path', '')), 'requested_at_us': int(frame.get('requested_at_us', 0)), 'actual_at_us': int(frame.get('actual_at_us', 0)), 'width': int(source_context.get('width', 0) or 0), 'height': int(source_context.get('height', 0) or 0)} for frame in records]
    context_for_object = {object_id: _material_model_source_projection(catalog.get('source_context', {}).get(source_id, {}), catalog_source_id=str(source_id), catalog_source=catalog.get('sources', {}).get(str(source_id)), catalog_speech_locators=catalog.get('speech_locators', {})) for object_id, source_id in catalog.get('object_source_ids', {}).items()}
    plan = parse_incremental_work(operation=operation, requested_slots=requested_slots, existing_slots=existing_slots, catalog=catalog, adapted_observations=adapted, derivative_state={str(row.get('relative_path', '')): {'proxy_ready': prestory_roughcut_is_current(row, source_path=package_root / str(row.get('relative_path', '')))} for row in current_index.get('materials', []) if isinstance(row, dict)}, speech_need=speech_need, sources_by_object=sources_for_object, actual_inputs_by_object=actual_inputs, context_by_object=context_for_object)
    plan['object_catalog'] = copy.deepcopy(catalog)
    plan['adapted_observations'] = copy.deepcopy(adapted)
    return plan

def _corrected_returned_take_review(item: dict[str, Any], source_id: str, decision: dict[str, Any], saved_units: dict[str, Any]) -> dict[str, Any]:
    corrections = item.get('source_transcription_corrections') or []
    if not corrections:
        return decision
    registered = item.get('contextual_take_review')
    if isinstance(registered, dict) and registered.get('semantic_text') == item.get('semantic_transcription_review', {}).get('transcript') and (registered.get('source_identity') == {key: item.get(key) for key in ('relative_path', 'bytes', 'modified_ns')}) and (set(decision) == {'takes', 'visual_disposition'}) and all((registered.get(key) == value for key, value in decision.items())):
        return decision
    try:
        from scripts.aheng_speech_events import apply_indexed_source_correction
    except ImportError:
        from aheng_speech_events import apply_indexed_source_correction
    observed = {}
    for unit in saved_units.values():
        binding = unit.get('validated_observation_inputs', {}).get(source_id, {})
        identity = binding.get('source', {})
        if binding.get('group') != 'source_observations' or str(identity.get('source', '')).replace('\\', '/').casefold() != str(item['relative_path']).replace('\\', '/').casefold() or any((identity.get(key) != item.get(key) for key in ('bytes', 'modified_ns'))):
            continue
        response = Path(str(unit.get('REDACTED_2426', '')))
        if not response.is_file():
            continue
        original = _saved_material_result(read_json(response))
        returned = original.get('artifact', {}).get('source_observations', {}).get(source_id, {})
        if returned.get('contextual_take_review') == decision:
            semantic = binding.get('semantic_transcript', {})
            if isinstance(semantic.get('transcript'), str):
                observed[semantic['transcript']] = semantic
    if len(observed) != 1:
        raise MaterialAuthoringError(f"{item['relative_path']}REDACTED_3673")
    old, semantic = next(iter(observed.items()))
    current_text = item.get('semantic_transcription_review', {}).get('transcript', '')
    if old == current_text:
        return decision
    first = next((n for n, edit in enumerate(corrections) if edit.get('original_text') == old), None)
    if first is None:
        raise MaterialAuthoringError(f"{item['relative_path']}REDACTED_3674")
    replay = copy.deepcopy(item)
    replay['semantic_transcription_review'] = copy.deepcopy(semantic)
    replay['transcript'] = old
    replay['contextual_take_review'] = bind_contextual_take_review(replay, decision)
    replay['source_transcription_corrections'] = []
    for edit in corrections[first:]:
        authorization = edit['authorization']
        if edit.get('original_text') != replay['semantic_transcription_review']['transcript']:
            raise MaterialAuthoringError(f"{item['relative_path']}REDACTED_3675")
        replay = apply_indexed_source_correction({'materials': [replay]}, {'source_identity': {key: item[key] for key in ('relative_path', 'bytes', 'modified_ns')}, 'event_id': 'REDACTED_3229' + str(item['relative_path']).replace('\\', '/')}, authorization)['materials'][0]
    if replay['semantic_transcription_review']['transcript'] != current_text:
        raise MaterialAuthoringError(f"{item['relative_path']}REDACTED_3676")
    return {**decision, 'takes': replay['contextual_take_review']['takes']}

def _prepare_returned_take_decisions(package_root: Path, index: dict[str, Any], result: dict[str, Any], catalog: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    current = copy.deepcopy(index)
    projected = copy.deepcopy(result)
    by_path = {str(row['relative_path']).replace('\\', '/').casefold(): row for row in current.get('materials', [])}
    pending: list[tuple[dict[str, Any], dict[str, Any]]] = []
    affected: set[str] = set()
    saved_units = None
    locator_observations = projected.get('artifact', {}).get('speech_locator_observations', {})
    locators_by_source: dict[str, list[dict[str, Any]]] = {}
    for locator_id, locator in catalog.get('speech_locators', {}).items():
        decision = locator_observations.get(locator_id)
        if isinstance(locator, dict) and isinstance(decision, dict):
            locators_by_source.setdefault(str(locator.get('source_id', '')), []).append(decision)
    for source_id, observation in projected.get('artifact', {}).get('source_observations', {}).items():
        decision = observation.get('contextual_take_review')
        if decision is None:
            continue
        directory = catalog['sources'][source_id]
        item = by_path[str(directory['source_path']).replace('\\', '/').casefold()]
        if any((directory.get(key) != item.get(key) for key in ('bytes', 'modified_ns'))):
            raise MaterialAuthoringError(f"REDACTED_3677{item['relative_path']}")
        source_stat = (package_root / item['relative_path']).stat()
        if source_stat.st_size != item['bytes'] or source_stat.st_mtime_ns != item['modified_ns']:
            raise MaterialAuthoringError(f"REDACTED_3678{item['relative_path']}")
        semantic = item.get('semantic_transcription_review', {})
        transcript = str(semantic.get('transcript', '')) if isinstance(semantic, dict) else ''
        if item.get('source_transcription_corrections'):
            if saved_units is None:
                saved_units = read_json(package_root / MATERIAL_MODEL_RESULT_RELATIVE).get('work_units', {})
            decision = _corrected_returned_take_review(item, source_id, decision, saved_units)
            observation['contextual_take_review'] = decision
        user_take_decision = item.get('user_take_status_decision', {})
        if isinstance(user_take_decision, dict) and user_take_decision.get('take_status') == 'visual_only':
            identity = user_take_decision.get('source_identity', {})
            if not isinstance(identity, dict) or any((identity.get(key) != item.get(key) for key in ('relative_path', 'bytes', 'modified_ns'))):
                raise MaterialAuthoringError(f"{item['relative_path']}REDACTED_3679")
            registered_review = item.get('contextual_take_review')
            if not isinstance(registered_review, dict) or not registered_review.get('takes') or any((not isinstance(take, dict) or take.get('status') != 'unusable' or take.get('body_character_start') is not None for take in registered_review.get('takes', []))):
                raise MaterialAuthoringError(f"{item['relative_path']}REDACTED_3680")
            decision = {'takes': [{key: copy.deepcopy(take[key]) for key in ('transcript_character_start', 'transcript_character_end', 'body_character_start', 'status', 'context_reason') if key in take} for take in registered_review['takes']], 'visual_disposition': registered_review['visual_disposition'], **({'context_reason': registered_review['context_reason']} if registered_review.get('context_reason') else {}), **({'visual_reason': registered_review['visual_reason']} if registered_review.get('visual_reason') else {})}
            observation['contextual_take_review'] = decision
        if not transcript.strip():
            projected['artifact']['source_observations'][source_id]['contextual_take_review'] = None
            continue
        source_locators = locators_by_source.get(str(source_id), [])
        if len(source_locators) == 1 and source_locators[0].get('content_category') == 'production_direction' and (source_locators[0].get('speech_role') == 'production_direction') and (source_locators[0].get('usability') == 'context_only'):
            decision = copy.deepcopy(decision)
            for take in decision.get('takes', []):
                if isinstance(take, dict) and take.get('status') == 'successful':
                    take['status'] = 'context'
                    take['body_character_start'] = None
            observation['contextual_take_review'] = decision
        try:
            bound = bind_contextual_take_review(item, decision)
        except PrestoryRoughcutError as exc:
            projected['artifact']['source_observations'][source_id]['contextual_take_review'] = None
            blockers = projected.setdefault('blocker', [])
            if not any((isinstance(row, dict) and row.get('object_type') == 'source' and (row.get('object_id') == source_id) and ('contextual_take_review.takes' in row.get('fields', [])) for row in blockers)):
                blockers.append({'object_type': 'source', 'object_id': source_id, 'fields': ['contextual_take_review.takes'], 'detail': str(exc), 'required_for_current_task': True})
            continue
        if bound is None:
            continue
        projected['blocker'] = [row for row in projected.get('blocker', []) if not (isinstance(row, dict) and row.get('object_type') == 'source' and (row.get('object_id') == source_id) and ('contextual_take_review.takes' in row.get('fields', [])))]
        pending.append((item, bound))
    if not pending:
        return (index, projected, _catalog_for_material_result(catalog, projected), {'proxy_rendered': [], 'reason': 'no_returned_take_decisions'})
    changed = False
    for item, bound in pending:
        changed = changed or item.get('contextual_take_review') != bound
        item['contextual_take_review'] = bound
        review = take_structure_review(item)
        if review and review.get('classification') in RETAINED_TAKE_CLASSIFICATIONS | {'explicitly_aborted_source', 'failed_speech_visual_retained', 'context_only_source'}:
            affected.add(str(item['relative_path']))
    if changed:
        _write_runtime(package_root, INDEX_RELATIVE, current)
    current, media_report = render_prestory_roughcuts(package_root, current, required_source_ids=affected)
    prepared_catalog = _build_visual_only_catalog(package_root, current) if affected and _catalog_uses_visual_only_projection(catalog) else build_material_object_catalog(package_root, current) if affected else catalog
    removed_ids: set[str] = set()
    for field, group in (('source_observations', 'sources'), ('speech_locator_observations', 'speech_locators'), ('visual_interval_observations', 'visual_intervals')):
        observations = projected['artifact'][field]
        removed_ids.update(set(observations) - set(prepared_catalog[group]))
        projected['artifact'][field] = {key: value for key, value in observations.items() if key in prepared_catalog[group]}
    for link in projected['artifact'].get('fact_sources', []):
        link['source_refs'] = [ref for ref in link.get('source_refs', []) if str(ref).removeprefix('REDACTED_3539') not in removed_ids]
    projected = _merge_incremental_material_returns([], base=projected, target_scopes=[])
    return (current, projected, _catalog_for_material_result(prepared_catalog, projected), media_report)

def summarize_incremental_material_work(plan: dict[str, Any]) -> dict[str, Any]:
    work = plan.get('work', {})
    if not isinstance(work, dict):
        work = {}
    work_counts = {key: len(value) if isinstance(value, list) else int(bool(value)) for key, value in work.items() if key != 'reuse_existing_results'}
    reused = work.get('reuse_existing_results', [])
    summary = {key: copy.deepcopy(plan[key]) for key in ('available', 'schema_version', 'requested_slots', 'speech_need', 'materials_authoring_required', 'status', 'error', 'note') if key in plan}
    summary['counts'] = copy.deepcopy(plan.get('counts', {}))
    summary['work_counts'] = work_counts
    summary['reused_result_count'] = len(reused) if isinstance(reused, list) else 0
    return summary

def _as_text(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, list):
        items = [str(item).strip() for item in value if str(item).strip()]
        return 'REDACTED_1689'.join(items) or None
    return None

def _resolved_material_speech_role(decision: dict[str, Any]) -> str:
    role = str(decision.get('speech_role') or '')
    if role in SPEECH_ROLES:
        return role
    if decision.get('content_category') == 'story_dialogue' and decision.get('usability') == 'usable':
        return 'story_dialogue'
    return 'ambient_speech'

def _bind_program_material_result(package_root: Path, index: dict[str, Any], validated_result: dict[str, Any], *, object_catalog: dict[str, Any] | None=None) -> dict[str, Any]:
    context = build_material_context(package_root, index)
    catalog = object_catalog or _program_catalog_from_context(context)
    artifact = copy.deepcopy(validated_result['artifact'])
    source_observations = artifact.get('source_observations', {})
    locator_observations = artifact.get('speech_locator_observations', {})
    interval_observations = artifact.get('visual_interval_observations', {})
    for field, value in (('source_observations', source_observations), ('speech_locator_observations', locator_observations), ('visual_interval_observations', interval_observations)):
        if not isinstance(value, dict):
            raise MaterialAuthoringError(f'{field}REDACTED_3681')
    expected = {'source_observations': set(catalog.get('sources', {})), 'speech_locator_observations': set(catalog.get('speech_locators', {})), 'visual_interval_observations': set(catalog.get('visual_intervals', {}))}
    actual = {'source_observations': set(source_observations), 'speech_locator_observations': set(locator_observations), 'visual_interval_observations': set(interval_observations)}
    for field in expected:
        if actual[field] != expected[field]:
            raise MaterialAuthoringError(f'{field}REDACTED_3682{sorted(expected[field] - actual[field])}REDACTED_3683{sorted(actual[field] - expected[field])}')
    indexed_by_path = {str(row.get('relative_path', '')).replace('\\', '/').casefold(): row for row in index.get('materials', []) if isinstance(row, dict)}
    source_paths = {source_id: str(row.get('source_path', source_id)).replace('\\', '/') for source_id, row in catalog.get('sources', {}).items()}
    discarded_audio_sources = {str(source_id) for source_id, row in catalog.get('sources', {}).items() if isinstance(row, dict) and _source_audio_is_discarded(row.get('source_audio_disposition'))}
    direction_only_sources = {source_id for source_id in discarded_audio_sources if catalog.get('sources', {}).get(source_id, {}).get('source_audio_disposition') == PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION}
    direction_visual_restricted_sources = {source_id for source_id in direction_only_sources if catalog.get('sources', {}).get(source_id, {}).get('visual_eligibility_policy') == PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY}
    discarded_visual_sources = {str(source_id) for source_id, row in catalog.get('sources', {}).items() if isinstance(row, dict) and row.get('visual_preselection_disposition') == 'discard_zero_audio_zero_visual'}
    for interval_id, observation in interval_observations.items():
        directory = catalog.get('visual_intervals', {}).get(interval_id, {})
        if isinstance(directory, dict) and str(directory.get('source_id', '')) in direction_visual_restricted_sources and isinstance(observation, dict) and (observation.get('content_focus') == 'person_or_face'):
            discarded_visual_sources.add(str(directory.get('source_id', '')))
    bound_observations: dict[str, dict[str, Any]] = {}
    for source_id, observation in source_observations.items():
        source_path = source_paths[source_id]
        normalized = copy.deepcopy(observation)
        normalized['source_id'] = source_path
        normalized['speech_segments'] = []
        replacement = observation.get('writing_replaced_by')
        if replacement:
            if replacement == source_id or replacement not in source_paths or source_observations.get(replacement, {}).get('writing_replaced_by'):
                raise MaterialAuthoringError('REDACTED_3684')
            normalized['writing_replaced_by'] = source_paths[replacement]
        catalog_source = catalog.get('sources', {}).get(source_id, {})
        if source_id in discarded_audio_sources and isinstance(catalog_source, dict):
            normalized['source_audio_disposition'] = str(catalog_source.get('source_audio_disposition'))
            normalized['visual_eligibility_policy'] = str(catalog_source.get('visual_eligibility_policy'))
        if source_id in discarded_visual_sources:
            normalized['visual_disposition'] = 'discard_zero_audio_zero_visual'
        bound_observations[source_id] = normalized
    for locator_id, locator in catalog.get('speech_locators', {}).items():
        decision = locator_observations[locator_id]
        source_id = str(locator['source_id'])
        source_path = source_paths[source_id]
        indexed = indexed_by_path.get(source_path.casefold(), {})
        indexed_locators = indexed.get('speech_locator_review', {}).get('segments', [])
        sibling_ids = [value for value, row in catalog.get('speech_locators', {}).items() if str(row.get('source_id', '')) == source_id]
        locator_index = int(locator.get('locator_index', sibling_ids.index(locator_id)))
        semantic_binding = copy.deepcopy(locator.get('semantic_binding'))
        if not isinstance(semantic_binding, dict):
            semantic_binding = fun_asr_semantic_binding(indexed, indexed_locators[locator_index], locator_index=locator_index) if 0 <= locator_index < len(indexed_locators) else {'text': '', 'semantic_text_source': 'unavailable', 'source_ranges': [], 'timing_authority': False}
        semantic_text = _as_text(semantic_binding.get('text'))
        speech_role = _resolved_material_speech_role(decision)
        transcription_resolution_candidate = None
        if decision.get('transcription_questions'):
            if decision.get('usability') != 'reject' and speech_role in STORY_SPEECH_ROLES:
                transcription_resolution_candidate = {'speech_role': speech_role, 'model_disposition': 'selected'}
            speech_role = 'ambient_speech'
            decision = {**decision, 'usability': 'context_only'}
        source_take_review = take_structure_review(indexed)
        if source_take_review and source_take_review.get('classification') in {'failed_speech_visual_retained', 'context_only_source', 'explicitly_aborted_source'}:
            speech_role = 'ambient_speech'
            decision = {**decision, 'usability': 'reject'}
        if not semantic_text and speech_role in STORY_SPEECH_ROLES:
            speech_role = 'ambient_speech'
        bound_observations[source_id]['speech_segments'].append({'locator_index': locator_index, 'speech_role': speech_role, 'speaker_line_id': str(decision.get('speaker_line_id') or (f'REDACTED_3685{source_id}-{locator_index + 1}' if speech_role == 'story_dialogue' else f'REDACTED_3686{source_id}')), 'speaker_gender': str(decision.get('speaker_gender') or 'unknown'), 'speaker_visual_review': {'review_method': 'sampled_frame_model_review', 'speaker_visible': bool(decision.get('speaker_visible')), 'gender_determined_from_visible_person': bool(decision.get('gender_determined_from_visible_person')), 'coverage_limitations': 'REDACTED_3687'}, 'semantic_primary_text': semantic_text, 'transcription_questions': copy.deepcopy(decision.get('transcription_questions', [])), 'model_disposition': 'rejected' if decision.get('usability') == 'reject' or decision.get('transcription_questions') else 'selected', **({'transcription_resolution_candidate': transcription_resolution_candidate} if transcription_resolution_candidate is not None else {})})
    facts = artifact.get('facts', {})
    fact_sources = artifact.get('fact_sources', [])
    valid_fact_refs = {f'REDACTED_3493{group}[{index}]' for group in FACT_GROUPS for index, _ in enumerate(facts.get(group, []))}
    rebound_fact_sources = [copy.deepcopy(row) for row in fact_sources if isinstance(row, dict) and str(row.get('fact_ref', '')) in valid_fact_refs]
    for row in rebound_fact_sources:
        normalized_refs: list[str] = []
        for raw_ref in row.get('source_refs', []):
            ref = str(raw_ref)
            if ref in source_paths:
                ref = f'REDACTED_3540{source_paths[ref]}'
            else:
                program_row = catalog.get('visual_intervals', {}).get(ref) or catalog.get('speech_locators', {}).get(ref)
                if isinstance(program_row, dict):
                    program_source_id = str(program_row.get('source_id', ''))
                    if program_source_id in source_paths:
                        ref = f'REDACTED_3540{source_paths[program_source_id]}'
            if ref not in normalized_refs:
                normalized_refs.append(ref)
        row['source_refs'] = normalized_refs
    proof_refs_by_text = {str(text): f'REDACTED_3688{index}]' for index, text in enumerate(facts.get('proofs', []))}

    def bind_visible_observation_fact(text: str, source_path: str) -> str:
        normalized = str(text).strip()
        fact_ref = proof_refs_by_text.get(normalized)
        if fact_ref is None:
            fact_ref = f"REDACTED_3688{len(facts.setdefault('proofs', []))}]"
            facts['proofs'].append(normalized)
            proof_refs_by_text[normalized] = fact_ref
            valid_fact_refs.add(fact_ref)
        source_ref = f'REDACTED_3540{source_path}'
        row = next((item for item in rebound_fact_sources if str(item.get('fact_ref', '')) == fact_ref), None)
        if row is None:
            rebound_fact_sources.append({'fact_ref': fact_ref, 'source_refs': [source_ref]})
        elif source_ref not in row.get('source_refs', []):
            row.setdefault('source_refs', []).append(source_ref)
        return fact_ref
    visual_candidates: list[dict[str, Any]] = []
    for interval_id, directory in catalog.get('visual_intervals', {}).items():
        observation = interval_observations[interval_id]
        source_id = str(directory['source_id'])
        direction_only = source_id in direction_visual_restricted_sources
        content_focus = str(observation.get('content_focus') or 'unknown')
        if direction_only and content_focus == 'unknown':
            classifier_content = str(directory.get('content_class', ''))
            if classifier_content in PRODUCTION_DIRECTION_ONLY_FOOD_CLASSES:
                content_focus = 'food_or_preparation_action'
            elif classifier_content in PRODUCTION_DIRECTION_ONLY_FACE_CLASSES:
                content_focus = 'person_or_face'
        if source_id in discarded_visual_sources:
            continue
        store_identity_observation = observation.get('store_identity')
        direction_only_store_identity = bool(direction_only and content_focus != 'food_or_preparation_action' and isinstance(store_identity_observation, dict) and str(store_identity_observation.get('visible_store_name', '')).strip())
        if direction_only and content_focus != 'food_or_preparation_action' and (not direction_only_store_identity):
            continue
        source_path = source_paths[source_id]
        start_us = int(directory['source_start_us'])
        end_us = int(directory['source_end_us'])
        duration_us = int(catalog['sources'][source_id].get('duration_us', -1))
        end_us = _normalize_media_interval_end(end_us, duration_us)
        if start_us < 0 or end_us <= start_us or end_us > duration_us:
            raise MaterialAuthoringError(f'REDACTED_3689{interval_id}')
        usability = str(observation.get('usability') or 'unknown')
        if direction_only_store_identity:
            usability = 'reject'
        candidate_id = _object_token('VCI', interval_id)
        family_id = _object_token('FAMILY', str(observation.get('shot_relation') or interval_id))
        supports: list[dict[str, Any]] = []
        generated_approval = directory.get('generated_visual_approval') or generated_approval_for_interval(catalog['sources'][source_id].get('REDACTED_1786') or ([catalog['sources'][source_id]['generated_visual_approval']] if catalog['sources'][source_id].get('generated_visual_approval') else []), start_us, end_us)
        interval_supports = observation.get('evidence_support', [])
        if not interval_supports and usability in {'primary', 'supporting', 'transition'} and str(observation.get('visible_evidence') or '').strip():
            interval_supports = [{'interval_id': interval_id, 'level': 'direct', 'visible_evidence': observation['visible_evidence'], 'evidence_refs': []}]
        for support_index, support in enumerate(interval_supports, 1):
            if not isinstance(support, dict):
                continue
            support_interval_id = str(support.get('interval_id', ''))
            support_interval = catalog.get('visual_intervals', {}).get(support_interval_id, {})
            support_start = int(support_interval.get('source_start_us', -1))
            support_end = _normalize_media_interval_end(int(support_interval.get('source_end_us', -1)), duration_us)
            if support_interval.get('source_id') != source_id or not start_us <= support_start < support_end <= end_us:
                continue
            refs = [str(value) for value in support.get('evidence_refs', []) if str(value) in valid_fact_refs]
            visible_evidence = str(support.get('visible_evidence') or observation.get('visible_evidence') or source_path)
            if generated_approval:
                if refs:
                    raise MaterialAuthoringError('REDACTED_3690')
                refs = []
            elif not refs:
                refs = [bind_visible_observation_fact(visible_evidence, source_path)]
            supports.append({'support_id': f'REDACTED_3691{candidate_id}-{support_index:02d}', 'source_start_us': support_start, 'source_end_us': support_end, 'level': str(support.get('level') or 'context'), 'visible_evidence': visible_evidence, 'evidence_refs': refs, 'interval_id': support_interval_id})
        contact_review_required = requires_storefront_contact_review({'visual_statement': observation.get('visible_evidence'), 'proof_tags': observation.get('proof_tags', []), 'store_identity_review': observation.get('store_identity'), 'privacy_review': observation.get('privacy_review')})
        privacy = observation.get('privacy_review', {}) if contact_review_required else {}
        privacy = privacy if isinstance(privacy, dict) else {}
        regions = []
        for region in privacy.get('regions', []):
            if not isinstance(region, dict):
                raise MaterialAuthoringError('REDACTED_3692')
            region_start, region_end = privacy_region_source_range(region, start_us, end_us)
            regions.append({**copy.deepcopy(region), 'start_us': region_start, 'end_us': region_end, 'interval_id': interval_id})
        contact_result = privacy.get('contact_result') if contact_review_required else 'clear'
        if regions:
            contact_result = 'mosaic_required'
        elif contact_review_required and contact_result not in {'clear', 'mosaic_required'}:
            contact_result = 'mosaic_required'
            regions = [{'label': 'REDACTED_3693', 'x': 0.0, 'y': 0.0, 'width': 1.0, 'height': 1.0, 'start_us': start_us, 'end_us': end_us, 'interval_id': interval_id}]
            usability = 'reject'
        privacy_mask_unavailable = bool(contact_review_required and contact_result == 'mosaic_required' and (not regions))
        if privacy_mask_unavailable:
            usability = 'reject'
        if usability in {'primary', 'supporting'} and (not supports):
            usability = 'reject'
        if usability == 'reject':
            supports = []
        if direction_only and usability not in {'primary', 'supporting'} and (not direction_only_store_identity):
            continue
        store_identity_review = copy.deepcopy(observation.get('store_identity'))
        if isinstance(store_identity_review, dict):
            store_identity_review.setdefault('review_method', 'sampled_frame_model_review')
            store_identity_review.setdefault('reviewed_full_interval_at_100_percent', False)
            store_identity_review.setdefault('coverage_limitations', 'REDACTED_3694')
        candidate = {'candidate_id': candidate_id, 'source_id': source_path, 'source_start_us': start_us, 'source_end_us': end_us, 'usability': 'unresolved' if usability == 'unknown' else usability, 'visual_statement': str(observation.get('visible_evidence') or 'REDACTED_3695'), 'quality_notes': 'REDACTED_3696', 'proof_tags': [] if usability in {'reject', 'unknown'} else list(observation.get('proof_tags', [])), 'allowed_roles': [] if usability in {'reject', 'unknown'} else list(observation.get('allowed_roles', [])), 'limitations': list(observation.get('limitations', [])) + (['REDACTED_3697'] if not supports and str(observation.get('usability')) in {'primary', 'supporting'} else []) + (['REDACTED_3698'] if privacy_mask_unavailable else []), 'privacy_review': {'review_method': 'sampled_frame_model_review', 'reviewed_full_interval': False, 'contact_result': contact_result, 'finding': privacy.get('finding') if contact_review_required else 'REDACTED_3699', 'coverage_limitations': 'REDACTED_3700' if contact_review_required else 'not_required_non_storefront', 'regions': regions, **({'frame_ids': copy.deepcopy(privacy['frame_ids'])} if 'frame_ids' in privacy else {})}, 'store_identity_review': store_identity_review, 'classifier_content_class': str(directory.get('content_class', '')), 'content_focus': content_focus, 'food_framing': copy.deepcopy(observation.get('food_framing')), 'lighting': copy.deepcopy(observation.get('lighting')), 'source_dimensions': display_source_dimensions(package_root / str(catalog['sources'][source_id]['source_path']), {key: catalog['sources'][source_id].get(key) for key in ('width', 'height')}), 'face_visibility': observation.get('face_visibility', 'unknown'), 'classification_frame_at_us': directory.get('classification_frame_at_us'), 'shot_family_id': family_id, 'evidence_support': supports, 'material_interval_id': interval_id}
        if usability in {'primary', 'supporting', 'transition'} and 'proof' in candidate['allowed_roles'] and (not candidate['proof_tags']):
            candidate['allowed_roles'] = [role for role in candidate['allowed_roles'] if role != 'proof']
            candidate['limitations'] = list(candidate['limitations']) + ['REDACTED_3701']
        if usability in {'primary', 'supporting', 'transition'} and (not candidate['allowed_roles']):
            candidate['usability'] = 'reject'
            candidate['proof_tags'] = []
            candidate['evidence_support'] = []
            candidate['limitations'] = list(candidate['limitations']) + ['REDACTED_3702']
        if direction_only:
            candidate['allowed_roles'] = [role for role in candidate['allowed_roles'] if role in {'aroll', 'proof'}]
            if not candidate['allowed_roles'] and (not direction_only_store_identity):
                continue
        if generated_approval:
            if store_identity_review or any((row.get('evidence_refs') for row in supports)):
                raise MaterialAuthoringError('REDACTED_3703')
            candidate['generated_visual_approval'] = copy.deepcopy(generated_approval)
            candidate['allowed_roles'] = [role for role in candidate['allowed_roles'] if role == 'proof']
            candidate['proof_tags'] = ['REDACTED_3704'] if candidate['allowed_roles'] else []
            if usability in {'primary', 'supporting'} and (not candidate['allowed_roles']):
                raise MaterialAuthoringError('REDACTED_3705')
        visual_candidates.append(candidate)
    visual_candidates = combine_generated_candidates(visual_candidates)
    try:
        from scripts.aheng_edit_intent import cached_source_actions
        from scripts.aheng_material_inputs import combine_observed_action_candidates
    except ImportError:
        from aheng_edit_intent import cached_source_actions
        from aheng_material_inputs import combine_observed_action_candidates
    action_records = {}
    for source_path in dict.fromkeys((c['source_id'] for c in visual_candidates)):
        record = cached_source_actions(package_root / source_path)
        if record is not None:
            action_records[source_path] = record
    visual_candidates = combine_observed_action_candidates(visual_candidates, action_records)
    candidate_source_ids = {str(row.get('source_id', '')).replace('\\', '/').casefold() for row in visual_candidates if isinstance(row, dict)}
    for source_id in direction_visual_restricted_sources:
        if source_id in discarded_visual_sources:
            continue
        source_path = source_paths[source_id]
        bound_observations[source_id]['visual_disposition'] = 'silent_food_or_preparation_candidates_only' if source_path.casefold() in candidate_source_ids else 'no_eligible_food_or_preparation_visual'
    return {'artifact': {'source_observations': [bound_observations[source_id] for source_id in catalog.get('sources', {})], 'visual_candidates': visual_candidates, 'facts': copy.deepcopy(facts), 'fact_sources': rebound_fact_sources}, 'blocker': copy.deepcopy(validated_result.get('blocker', []))}

def compile_materials(package_root: Path, index: dict[str, Any], result: dict[str, Any], *, attached_images: list[Path], object_catalog: dict[str, Any] | None=None, result_schema: dict[str, Any] | None=None) -> dict[str, Any]:
    catalog = object_catalog or build_material_object_catalog(package_root, index)
    schema = result_schema or build_material_result_schema(catalog)
    semantic_result = _validated_model_result(_adapt_material_result_shape(result), schema)
    validated_result = _bind_program_material_result(package_root, index, semantic_result, object_catalog=catalog)
    artifact = validated_result['artifact']
    observations = artifact.get('source_observations')
    assert isinstance(observations, list)
    observation_by_source = {str(item.get('source_id', '')).replace('\\', '/').casefold(): item for item in observations if isinstance(item, dict) and str(item.get('source_id', '')).strip()}
    if len(observation_by_source) != len(observations):
        raise MaterialAuthoringError('REDACTED_3706')
    indexed_sources = {str(item.get('relative_path', '')).replace('\\', '/').casefold(): item for item in index.get('materials', []) if isinstance(item, dict)}
    missing_observations = sorted(set(indexed_sources) - set(observation_by_source))
    extra_observations = sorted(set(observation_by_source) - set(indexed_sources))
    if missing_observations or extra_observations:
        raise MaterialAuthoringError(f'REDACTED_3707{missing_observations}REDACTED_3683{extra_observations}')
    visual_candidates = artifact.get('visual_candidates')
    assert isinstance(visual_candidates, list)
    unresolved_candidates = [candidate for candidate in visual_candidates if isinstance(candidate, dict) and candidate.get('usability') == 'unresolved']
    for candidate in unresolved_candidates:
        _record_gap(package_root, stage='materials', reason=f"REDACTED_3708{candidate.get('candidate_id')}REDACTED_3709{'; '.join(candidate.get('limitations', [])) or 'REDACTED_3710'}", affected_sources=[str(candidate.get('source_id', ''))])
    visual_candidates = [candidate for candidate in visual_candidates if isinstance(candidate, dict) and candidate.get('usability') != 'unresolved']
    for candidate in visual_candidates:
        source_key = str(candidate.get('source_id', '')).replace('\\', '/').casefold()
        indexed = indexed_sources.get(source_key)
        if indexed is None:
            raise MaterialAuthoringError(f"REDACTED_3708{candidate.get('candidate_id')}REDACTED_3711")
        start = int(candidate.get('source_start_us', -1))
        end = int(candidate.get('source_end_us', -1))
        duration_us = int(indexed.get('duration_us', -1))
        end = _normalize_media_interval_end(end, duration_us)
        candidate['source_end_us'] = end
        if start < 0 or end <= start or end > duration_us:
            raise MaterialAuthoringError(f"REDACTED_3708{candidate.get('candidate_id')}REDACTED_3712")
        for support in candidate.get('evidence_support', []):
            support_start = int(support.get('source_start_us', -1))
            support_end = int(support.get('source_end_us', -1))
            support_end = _normalize_media_interval_end(support_end, duration_us)
            support['source_end_us'] = support_end
            if support_start < start or support_end <= support_start or support_end > end:
                raise MaterialAuthoringError(f"REDACTED_3708{candidate.get('candidate_id')}REDACTED_3713")
    candidate_ids_by_source: dict[str, list[str]] = {}
    for candidate in visual_candidates:
        if not isinstance(candidate, dict):
            continue
        source_key = str(candidate.get('source_id', '')).replace('\\', '/').casefold()
        candidate_ids_by_source.setdefault(source_key, []).append(str(candidate.get('candidate_id', '')))
        privacy = candidate.setdefault('privacy_review', {})
        privacy.setdefault('review_method', 'sampled_frame_model_review')
        privacy.setdefault('reviewed_full_interval', False)
        privacy.setdefault('coverage_limitations', 'REDACTED_3714')
    materials: list[dict[str, Any]] = []
    story_claims: list[dict[str, Any]] = []
    for item in index.get('materials', []):
        source_id = str(item.get('relative_path', '')).replace('\\', '/')
        observation = observation_by_source.get(source_id.casefold())
        if not isinstance(observation, dict):
            raise MaterialAuthoringError(f'REDACTED_3715{source_id}')
        if not isinstance(observation.get('content'), str) or not observation['content'].strip():
            raise MaterialAuthoringError(f'{source_id}REDACTED_3716')
        if not isinstance(observation.get('has_person_action'), bool):
            raise MaterialAuthoringError(f'{source_id}REDACTED_3717')
        roughcut = item.get('prestory_roughcut', {})
        proxy = roughcut.get('proxy', {}) if isinstance(roughcut, dict) else {}
        source_audio_disposition = str(observation.get('source_audio_disposition') or (roughcut.get('source_audio_disposition') if isinstance(roughcut, dict) else '') or 'reviewed_source_ranges')
        discarded_audio = _source_audio_is_discarded(source_audio_disposition)
        direction_only = source_audio_disposition == PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION
        direction_visual_restricted = direction_only and str(observation.get('visual_eligibility_policy') or (roughcut.get('visual_eligibility_policy') if isinstance(roughcut, dict) else '')) == PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY
        indexed_locators = item.get('speech_locator_review', {}).get('segments', [])
        catalog_source_ids = {object_id for object_id, row in catalog.get('sources', {}).items() if str(row.get('source_path', object_id)).replace('\\', '/').casefold() == source_id.casefold()}
        active_locator_rows = [] if discarded_audio else [copy.deepcopy(row) for row in catalog.get('speech_locators', {}).values() if str(row.get('source_id', '')) in catalog_source_ids]
        active_locator_indices = {int(row.get('locator_index', -1)) for row in active_locator_rows if int(row.get('locator_index', -1)) >= 0}
        active_locator_by_index = {int(row['locator_index']): row for row in active_locator_rows if int(row.get('locator_index', -1)) >= 0}
        locator_rows = [(locator_index, locator) for locator_index, locator in enumerate(indexed_locators) if locator_index in active_locator_indices]
        if not indexed_locators:
            locator_rows = sorted(((int(row.get('locator_index', 0)), row) for row in active_locator_rows), key=lambda pair: (pair[0], int(pair[1].get('source_start_us', 0))))
        segment_decisions = [] if discarded_audio else observation.get('speech_segments', [])
        decisions = {int(value.get('locator_index')): value for value in segment_decisions if isinstance(value, dict) and isinstance(value.get('locator_index'), int)}
        if len(decisions) != len(segment_decisions):
            raise MaterialAuthoringError(f'{source_id}REDACTED_3718')
        expected_locator_indices = {locator_index for locator_index, _ in locator_rows}
        if set(decisions) != expected_locator_indices:
            raise MaterialAuthoringError(f'{source_id}REDACTED_3719{sorted(expected_locator_indices)}REDACTED_3720{sorted(decisions)}')
        segments: list[dict[str, Any]] = []
        complete_semantic = fun_asr_semantic_binding(item)
        for locator_index, locator in locator_rows:
            decision = decisions.get(locator_index)
            if not isinstance(decision, dict):
                raise MaterialAuthoringError(f'{source_id}REDACTED_3721{locator_index + 1}REDACTED_3722')
            audio_start_us, duration_us = indexed_audio_range_us(item)
            locator_start_us = _locator_boundary_us(locator, 'suggested_source_start')
            locator_end_us = _locator_boundary_us(locator, 'suggested_source_end')
            detected_start_us = max(audio_start_us, min(duration_us, _locator_boundary_us(locator, 'detected_speech_start')))
            detected_end_us = max(audio_start_us, min(duration_us, _locator_boundary_us(locator, 'detected_speech_end')))
            start_us = max(audio_start_us, min(locator_start_us, detected_start_us))
            end_us = min(duration_us, max(locator_end_us, detected_end_us))
            adopted_locator = active_locator_by_index.get(locator_index)
            if isinstance(adopted_locator, dict):
                adopted_start_us = int(adopted_locator['source_start_us'])
                adopted_end_us = int(adopted_locator['source_end_us'])
                start_us = max(start_us, adopted_start_us)
                end_us = min(end_us, adopted_end_us)
                detected_start_us = max(detected_start_us, adopted_start_us)
                detected_end_us = min(detected_end_us, adopted_end_us)
            if end_us <= start_us or detected_end_us <= detected_start_us:
                raise MaterialAuthoringError(f'{source_id}REDACTED_3721{locator_index + 1}REDACTED_3723')
            segment_id = _segment_id(source_id, locator_index)
            semantic_value = decision.get('semantic_primary_text')
            selected_semantic_text = semantic_value.strip() if isinstance(semantic_value, str) else ''
            take_review = roughcut.get('take_structure_review') or {} if isinstance(roughcut, dict) else {}
            retained_take_text = str(take_review.get('retained_text', ''))
            if selected_semantic_text and retained_take_text:
                normalized_selected = re.sub('REDACTED_3724', '', selected_semantic_text).casefold()
                normalized_retained = re.sub('REDACTED_3724', '', retained_take_text).casefold()
                if not normalized_selected or normalized_selected not in normalized_retained:
                    raise MaterialAuthoringError(f'{source_id}REDACTED_3725')
            if selected_semantic_text:
                complete_binding = fun_asr_semantic_binding(item)
                if not validate_fun_asr_primary_text(selected_semantic_text, complete_binding):
                    selected_semantic_text = ''
            semantic_binding = fun_asr_semantic_binding(item, locator, locator_index=locator_index, selected_text=selected_semantic_text)
            semantic_primary_text = str(semantic_binding.get('event_text_reference', {}).get('text', '')).strip()
            speech_role = decision.get('speech_role')
            if speech_role not in SPEECH_ROLES:
                raise MaterialAuthoringError(f'{source_id}REDACTED_3721{locator_index + 1}REDACTED_3726')
            speaker_line_id = decision.get('speaker_line_id')
            if not isinstance(speaker_line_id, str) or not speaker_line_id.strip():
                raise MaterialAuthoringError(f'{source_id}REDACTED_3721{locator_index + 1}REDACTED_3727')
            speaker_visual_review = decision.get('speaker_visual_review')
            if not isinstance(speaker_visual_review, dict) or not all((isinstance(speaker_visual_review.get(field), bool) for field in ('speaker_visible', 'gender_determined_from_visible_person'))):
                raise MaterialAuthoringError(f'{source_id}REDACTED_3721{locator_index + 1}REDACTED_3728')
            if semantic_primary_text and (not validate_fun_asr_primary_text(semantic_primary_text, semantic_binding)):
                raise MaterialAuthoringError(f'{source_id}REDACTED_3721{locator_index + 1}REDACTED_3729')
            start_us, end_us = material_speech_source_range(item, locator, semantic_binding)
            detected_start_us = max(detected_start_us, start_us)
            detected_end_us = min(detected_end_us, end_us)
            if detected_end_us <= detected_start_us:
                raise MaterialAuthoringError(f'{source_id}REDACTED_3721{locator_index + 1}REDACTED_3730')
            questions = decision.get('transcription_questions', [])
            if not isinstance(questions, list) or any((not isinstance(quote, str) or not quote.strip() for quote in questions)):
                raise MaterialAuthoringError(f'{source_id}REDACTED_3731')
            questions = [quote for quote in questions if quote in semantic_primary_text]
            resolved_candidate = decision.get('transcription_resolution_candidate')
            corrected_take_review = resolved_contextual_take_review(item, observation.get('contextual_take_review') or item.get('contextual_take_review'))
            if item.get('source_transcription_corrections') and (not questions) and any((take.get('status') == 'successful' for take in (corrected_take_review or {}).get('takes', []))) and isinstance(resolved_candidate, dict) and (resolved_candidate.get('speech_role') in STORY_SPEECH_ROLES):
                speech_role = resolved_candidate['speech_role']
                decision = {**decision, 'model_disposition': resolved_candidate.get('model_disposition') or 'selected'}
            segment = {'speech_segment_id': segment_id, 'locator_index': locator_index, 'source_start_us': start_us, 'source_end_us': end_us, 'detected_speech_start_us': detected_start_us, 'detected_speech_end_us': detected_end_us, 'locator_range': {'source_start_us': start_us, 'source_end_us': end_us, 'timing_source': (semantic_binding.get('locator_range') or {}).get('timing_source', 'faster_whisper_vad_guarded_locator')}, 'provisional_text': str(locator.get('provisional_text', '')).strip(), 'semantic_primary_text': semantic_primary_text, 'transcription_questions': list(dict.fromkeys(questions)), 'semantic_text_source': semantic_binding['semantic_text_source'], 'semantic_source_ranges': semantic_binding['source_ranges'], 'semantic_timing_authority': semantic_binding['timing_authority'], 'semantic_binding': semantic_binding, 'speech_role': speech_role, 'speaker_line_id': speaker_line_id, 'speaker_gender': decision.get('speaker_gender', 'unknown'), 'speaker_visual_review': speaker_visual_review, 'model_disposition': str(decision.get('model_disposition') or 'selected'), 'availability': 'reject' if str(decision.get('model_disposition')) == 'rejected' else 'usable', **({'transcription_resolution_candidate': copy.deepcopy(decision['transcription_resolution_candidate'])} if isinstance(decision.get('transcription_resolution_candidate'), dict) else {})}
            segments.append(segment)
            if segment['speech_role'] in STORY_SPEECH_ROLES and segment['availability'] != 'reject' and (not segment['transcription_questions']):
                if not segment['semantic_primary_text']:
                    continue
                candidate_id = f'REDACTED_3732{segment_id}'
                story_claims.append({'candidate_id': candidate_id, 'source_id': source_id, 'source_start_us': start_us, 'source_end_us': end_us, 'event_type': 'speech_action', 'speech_segment_id': segment_id, 'spoken_text': segment['semantic_primary_text'], 'speech_role': segment['speech_role'], 'speaker_line_id': segment['speaker_line_id'], 'speaker_gender': segment['speaker_gender'], 'audio_edit_review': {'review_method': 'asr_vad_guarded', 'human_listened': False, 'user_listening_required_at_acceptance': True, 'editing_policy': 'whole_guarded_segment_only', 'keep_reason': 'REDACTED_3733', 'retained_ranges': [{'source_start_us': start_us, 'source_end_us': end_us, 'provisional_text': segment['provisional_text']}], 'removed_ranges': []}})
        candidate_ids = candidate_ids_by_source.get(source_id.casefold(), [])
        aborted_take_source = isinstance(roughcut, dict) and roughcut.get('visual_eligibility_policy') == ABORTED_TAKE_VISUAL_POLICY
        visual_disposition = str(observation.get('visual_disposition') or ('discard_zero_audio_zero_visual' if aborted_take_source else 'silent_food_or_preparation_candidates_only' if direction_visual_restricted and candidate_ids else 'no_eligible_food_or_preparation_visual' if direction_visual_restricted else 'standard_material_observation'))
        material_record = {'file': source_id, 'source_transcription_corrections': copy.deepcopy(item.get('source_transcription_corrections', [])), 'writing_replaced_by': observation.get('writing_replaced_by'), 'contextual_take_review': resolved_contextual_take_review(item, observation.get('contextual_take_review') or item.get('contextual_take_review')), 'bytes': int(item.get('bytes', -1)), 'duration_us': int(item.get('duration_us', -1)), 'width': item.get('width'), 'height': item.get('height'), 'has_human_speech': bool(segments), 'has_person_action': observation.get('has_person_action'), 'content': observation.get('content'), 'semantic_transcript': complete_semantic, 'speech_extraction_review': {'review_method': 'asr_vad_provisional', 'human_listened': False, 'user_listening_required_at_acceptance': True, 'extraction_complete': False if discarded_audio else len(locator_rows) == len(indexed_locators), 'locator_indexing_complete': True, 'semantic_review_scope': 'production_direction_only_discarded' if direction_only else 'producer_discarded_source_audio' if discarded_audio else 'complete' if len(locator_rows) == len(indexed_locators) else 'current_consumer_subset', 'unobserved_locator_indices': list(range(len(indexed_locators))) if discarded_audio else sorted(set(range(len(indexed_locators))) - {locator_index for locator_index, _ in locator_rows}), 'segments': segments}, 'selection_review': {'review_method': 'sampled_frame_model_review', 'reviewed_for_usable_intervals': False, 'coverage_limitations': 'REDACTED_3734', 'disposition': 'usable' if candidate_ids else 'no_story_value', 'candidate_ids': candidate_ids, 'summary': 'REDACTED_3668' if aborted_take_source else 'REDACTED_3735' if visual_disposition == 'discard_zero_audio_zero_visual' else observation.get('selection_summary') or observation.get('content')}, 'prestory_roughcut_review': {'schema_version': 1, 'source_mapping_used': True, 'manual_roughcut_approval_required': False, 'review_source': proxy.get('path')}, 'speech_cleanup_review': item.get('speech_cleanup_review')}
        if discarded_audio:
            material_record.update({'source_audio_disposition': source_audio_disposition, 'visual_eligibility_policy': str(observation.get('visual_eligibility_policy') or (roughcut.get('visual_eligibility_policy') if isinstance(roughcut, dict) else '') or 'standard_material_observation'), 'visual_disposition': visual_disposition})
        generated_approvals = next((row.get('REDACTED_1786') or ([row['generated_visual_approval']] if row.get('generated_visual_approval') else []) for row in catalog.get('sources', {}).values() if row.get('source_path') == source_id), None)
        if generated_approvals:
            if segments:
                raise MaterialAuthoringError('REDACTED_3736')
            material_record['REDACTED_1786'] = copy.deepcopy(generated_approvals)
        materials.append(material_record)
    result = {'schema_version': 8, 'package': package_root.name, 'approved_generated_visuals': copy.deepcopy(approved_generated_visuals(package_root)), 'voice_policy': {'mode': 'adaptive_three_route', 'source_audio_disposition': 'reviewed_source_ranges_then_route', 'asr_policy': 'locate_with_vad_guards_only', 'speech_fact_policy': 'provisional_text_not_fact'}, 'store_identity_evidence_version': 1, 'materials': materials, 'visual_candidates': visual_candidates, 'story_claims': story_claims, 'facts': artifact.get('facts'), 'fact_sources': {str(row['fact_ref']): list(row['source_refs']) for row in artifact.get('fact_sources', [])}, 'material_result_contract_version': MATERIAL_RESULT_CONTRACT_VERSION, 'material_observation_objects': copy.deepcopy(semantic_result['artifact']), 'material_result_uncertainties': copy.deepcopy(validated_result['blocker']), 'REDACTED_3636': {'method': 'sampled_frames_plus_machine_located_audio_text', 'continuous_synchronized_audiovisual': False, 'human_listened': False, 'attached_images': [str(path) for path in attached_images], 'material_result_contract_version': MATERIAL_RESULT_CONTRACT_VERSION}}
    assert_material_observation_ready(result, object_identities=catalog.get('object_identities', {}))
    return result

def _apply_targeted_transcript_revision(materials: dict[str, Any], object_id: str, revision_note: str, *, package_root: Path) -> dict[str, Any]:
    claims = [row for row in materials.get('story_claims', []) if row.get('candidate_id') == object_id]
    if len(claims) != 1:
        raise MaterialAuthoringError('REDACTED_3737')
    claim = claims[0]
    event_id = f"REDACTED_1953{claim['source_id']}::{claim['speech_segment_id']}"
    operation = current_operation_for_package(package_root)
    records = [row for row in operation.get('user_confirmations', {}).values() if row.get('event_id') == event_id and row.get('user_quote') == revision_note.strip()]
    if len(records) != 1:
        raise MaterialAuthoringError('REDACTED_3738')
    authorization = records[0]
    return apply_transcription_correction(materials, event_id=event_id, character_start=authorization['character_start'], character_end=authorization['character_end'], original_text_version=authorization['original_text_version'], corrected_text=authorization['corrected_text'], authorization=authorization, package_name=authorization['package'], package_root=package_root, operation_id=operation['operation_id'])

def apply_transcription_correction(materials: dict[str, Any], *, event_id: str, character_start: int, character_end: int, original_text_version: str, corrected_text: str, authorization: dict[str, Any], package_name: str, package_root: Path, operation_id: str, expected_current_text: str='', corrected_speech_role: str='') -> dict[str, Any]:
    event_id = str(event_id).strip()
    corrected_text = str(corrected_text)
    if not event_id.startswith('REDACTED_1953') or '::' not in event_id:
        raise MaterialAuthoringError('REDACTED_3739')
    if not isinstance(authorization, dict) or not all((str(authorization.get(key, '')).strip() for key in ('authorization_id', 'user_message_id', 'user_quote', 'package', 'package_root', 'operation_id', 'event_id', 'original_text_version'))):
        raise MaterialAuthoringError('REDACTED_3740')
    expected_authorization = {'package': str(package_name), 'package_root': str(package_root.expanduser().resolve()), 'operation_id': str(operation_id), 'event_id': event_id, 'original_text_version': str(original_text_version), 'character_start': int(character_start), 'character_end': int(character_end), 'corrected_text': corrected_text}
    corrected_speech_role = str(corrected_speech_role).strip()
    if corrected_speech_role:
        expected_authorization['corrected_speech_role'] = corrected_speech_role
    if any((authorization.get(key) != value for key, value in expected_authorization.items())):
        raise MaterialAuthoringError('REDACTED_3741')
    take_status = str(authorization.get('take_status', ''))
    if take_status and take_status not in {'successful', 'failed', 'visual_only'}:
        raise MaterialAuthoringError('REDACTED_3742')
    identity = event_id.removeprefix('REDACTED_1953')
    source_id, segment_id = identity.rsplit('::', 1)
    matching: list[dict[str, Any]] = []
    for material in materials.get('materials', []):
        if not isinstance(material, dict) or str(material.get('file', '')).replace('\\', '/').casefold() != source_id.replace('\\', '/').casefold():
            continue
        review = material.get('speech_extraction_review', {})
        for segment in review.get('segments', []) if isinstance(review, dict) else []:
            if isinstance(segment, dict) and str(segment.get('speech_segment_id', '')) == segment_id:
                matching.append(segment)
    if len(matching) != 1:
        raise MaterialAuthoringError(f'REDACTED_3743{event_id}')
    segment = matching[0]
    resolved = resolve_segment_text(segment)
    current = str(resolved['current_text'] or expected_current_text)
    if text_version(current) != str(original_text_version):
        raise MaterialAuthoringError('REDACTED_3744')
    if not transcription_correction_range_valid(current, int(character_start), int(character_end), corrected_text):
        raise MaterialAuthoringError('REDACTED_3745')
    revised = current[:int(character_start)] + corrected_text + current[int(character_end):]
    role_changed = False
    role_record: dict[str, Any] | None = None
    if corrected_speech_role:
        current_role = str(segment.get('speech_role', '')).strip()
        if current_role != 'ambient_speech' or corrected_speech_role != 'story_dialogue':
            raise MaterialAuthoringError('REDACTED_3746')
        position_basis = resolved.get('semantic_binding', {}).get('position_basis', {})
        if not current.strip() or not segment.get('transcription_corrections') or segment.get('availability') != 'usable' or (not isinstance(position_basis, dict)) or (not (position_basis.get('supports_keep_original') is True or position_basis.get('supports_trim_original') is True)) or (int(segment.get('source_start_us', -1)) < 0) or (int(segment.get('source_end_us', -1)) <= int(segment.get('source_start_us', -1))):
            raise MaterialAuthoringError('REDACTED_3747')
        role_changed = True
        role_record = {'event_id': event_id, 'original_speech_role': current_role, 'corrected_speech_role': corrected_speech_role, 'text_version': str(original_text_version), 'source_range': {'source_start_us': int(segment['source_start_us']), 'source_end_us': int(segment['source_end_us'])}, 'authorization': copy.deepcopy(authorization)}
    confirmation_only = revised == current and (not role_changed) and (not take_status)
    record: dict[str, Any] | None = None
    if revised != current or take_status or confirmation_only:
        record = {'event_id': event_id, 'character_start': int(character_start), 'character_end': int(character_end), 'original_text_version': str(original_text_version), 'original_text': current, 'corrected_text': revised, 'replacement_text': corrected_text, 'authorization': copy.deepcopy(authorization), 'confirmation_only': confirmation_only, **({'take_status': take_status} if take_status else {})}
        corrections = segment.setdefault('transcription_corrections', [])
        if not isinstance(corrections, list):
            raise MaterialAuthoringError('REDACTED_3748')
        if not corrections or corrections[-1] != record:
            corrections.append(record)
    if role_record is not None:
        role_corrections = segment.setdefault('speech_role_corrections', [])
        if not isinstance(role_corrections, list):
            raise MaterialAuthoringError('REDACTED_3749')
        role_corrections.append(role_record)
        segment['speech_role'] = corrected_speech_role
    for claim in materials.get('story_claims', []):
        if not isinstance(claim, dict):
            continue
        if str(claim.get('source_id', '')).replace('\\', '/').casefold() == source_id.replace('\\', '/').casefold() and str(claim.get('speech_segment_id', '')) == segment_id:
            claim['spoken_text'] = revised
            if record is not None:
                claim.setdefault('transcription_corrections', []).append(copy.deepcopy(record))
            if role_record is not None:
                claim['speech_role'] = corrected_speech_role
                claim.setdefault('speech_role_corrections', []).append(copy.deepcopy(role_record))
    if role_record is not None and (not any((isinstance(claim, dict) and str(claim.get('source_id', '')).replace('\\', '/').casefold() == source_id.replace('\\', '/').casefold() and (str(claim.get('speech_segment_id', '')) == segment_id) for claim in materials.get('story_claims', [])))):
        materials.setdefault('story_claims', []).append({'candidate_id': f'REDACTED_3732{segment_id}', 'source_id': source_id, 'source_start_us': int(segment['source_start_us']), 'source_end_us': int(segment['source_end_us']), 'event_type': 'speech_action', 'speech_segment_id': segment_id, 'spoken_text': revised, 'speech_role': corrected_speech_role, 'speaker_line_id': str(segment.get('speaker_line_id', '')), 'speaker_gender': str(segment.get('speaker_gender', 'unknown')), 'transcription_corrections': copy.deepcopy(segment.get('transcription_corrections', [])), 'speech_role_corrections': [copy.deepcopy(role_record)], 'audio_edit_review': {'review_method': 'asr_vad_guarded', 'human_listened': False, 'user_listening_required_at_acceptance': True, 'editing_policy': 'whole_guarded_segment_only', 'keep_reason': 'REDACTED_3750', 'retained_ranges': [{'source_start_us': int(segment['source_start_us']), 'source_end_us': int(segment['source_end_us']), 'provisional_text': str(segment.get('provisional_text', ''))}], 'removed_ranges': []}})
    return _carry_forward_explicit_transcript_revisions(package_root, materials, current=copy.deepcopy(materials))

def _carry_forward_explicit_transcript_revisions(package_root: Path, materials: dict[str, Any], *, current: dict[str, Any] | None=None) -> dict[str, Any]:
    if current is None:
        current_path = package_root / 'REDACTED_1297' / 'materials.json'
        if not current_path.is_file():
            return materials
        current = read_json(current_path)
    revised_claims = {str(row.get('candidate_id', '')): row for row in current.get('story_claims', []) if isinstance(row, dict) and isinstance(row.get('user_text_corrections'), list) and row.get('user_text_corrections') and str(row.get('spoken_text', '')).strip()}
    target_claims = {str(row.get('candidate_id', '')): row for row in materials.get('story_claims', []) if isinstance(row, dict)}
    segments_by_id = {str(segment.get('speech_segment_id', '')): segment for material in materials.get('materials', []) if isinstance(material, dict) for segment in material.get('speech_extraction_review', {}).get('segments', []) if isinstance(segment, dict)}
    for candidate_id, previous in revised_claims.items():
        target = target_claims.get(candidate_id)
        if target is None:
            continue
        corrected_text = str(previous['spoken_text']).strip()
        corrections = copy.deepcopy(previous['user_text_corrections'])
        target['spoken_text'] = corrected_text
        target['user_text_corrections'] = corrections
        segment = segments_by_id.get(str(target.get('speech_segment_id', '')))
        if segment is not None:
            segment['human_corrected_text'] = corrected_text
            segment['user_text_corrections'] = copy.deepcopy(corrections)
    explicit_by_source_segment = {(str(material.get('file', '')).replace('\\', '/').casefold(), str(segment.get('speech_segment_id', ''))): copy.deepcopy(segment.get('transcription_corrections', [])) for material in current.get('materials', []) if isinstance(material, dict) for segment in material.get('speech_extraction_review', {}).get('segments', []) if isinstance(segment, dict) and segment.get('transcription_corrections')}
    role_by_source_segment = {(str(material.get('file', '')).replace('\\', '/').casefold(), str(segment.get('speech_segment_id', ''))): copy.deepcopy(segment.get('speech_role_corrections', [])) for material in current.get('materials', []) if isinstance(material, dict) for segment in material.get('speech_extraction_review', {}).get('segments', []) if isinstance(segment, dict) and segment.get('speech_role_corrections')}

    def ensure_original_sync_carrier(material: dict[str, Any], segment: dict[str, Any], claim_id: str) -> None:
        source_id = str(material.get('file', '')).strip()
        segment_id = str(segment.get('speech_segment_id', '')).strip()
        picture_range = original_sync_picture_range(material, segment)
        if picture_range is None:
            return
        start_us, end_us = picture_range
        review = material.get('contextual_take_review') or {}
        if not source_id or not segment_id or start_us < 0 or (end_us <= start_us) or (int(material.get('width', 0) or 0) <= 0) or (int(material.get('height', 0) or 0) <= 0) or (material.get('has_person_action') is not True) or (review.get('visual_disposition') != 'usable') or (not any((isinstance(take, dict) and take.get('status') == 'successful' for take in review.get('takes', [])))):
            return
        visual_statement = str(material.get('content', '')).strip()
        if not visual_statement or not re.search('REDACTED_3751', visual_statement):
            return
        source_key = source_id.replace('\\', '/').casefold()
        candidates = materials.setdefault('visual_candidates', [])
        if any((isinstance(row, dict) and str(row.get('source_id', '')).replace('\\', '/').casefold() == source_key and (row.get('usability') != 'reject') and {'speaker_base', 'aroll'}.intersection(row.get('allowed_roles', [])) and (int(row.get('source_start_us', -1)) <= start_us) and (int(row.get('source_end_us', -1)) >= end_us) for row in candidates)):
            return
        privacy_review = {'review_method': 'inherited_source_observation', 'reviewed_full_interval': False, 'contact_result': 'clear', 'finding': 'REDACTED_3699', 'coverage_limitations': 'not_required_non_storefront', 'regions': []}
        if re.search('REDACTED_3752', visual_statement):
            privacy_review = next((copy.deepcopy(row.get('privacy_review')) for row in candidates if isinstance(row, dict) and str(row.get('source_id', '')).replace('\\', '/').casefold() == source_key and isinstance(row.get('privacy_review'), dict) and (row['privacy_review'].get('contact_result') == 'clear')), None)
            if privacy_review is None:
                return
        identity = hashlib.sha256(f'{source_key}:{segment_id}'.encode('utf-8')).hexdigest()[:12]
        candidate_id = f'REDACTED_3753{identity}'
        if any((isinstance(row, dict) and row.get('candidate_id') == candidate_id for row in candidates)):
            return
        candidate = {'candidate_id': candidate_id, 'source_id': source_id, 'source_start_us': start_us, 'source_end_us': end_us, 'usability': 'primary', 'visual_statement': visual_statement, 'quality_notes': 'REDACTED_3754', 'proof_tags': [], 'allowed_roles': ['speaker_base'], 'limitations': ['REDACTED_3755'], 'shot_family_id': f'REDACTED_3756{identity}', 'evidence_support': [{'support_id': f'REDACTED_3757{identity}', 'source_start_us': start_us, 'source_end_us': end_us, 'level': 'direct', 'visible_evidence': visual_statement, 'evidence_refs': [f'REDACTED_2230{claim_id}']}], 'content_focus': 'visible_presenter_original_sync', 'source_dimensions': {'width': int(material.get('width', 0)), 'height': int(material.get('height', 0))}, 'privacy_review': privacy_review}
        candidates.append(candidate)
        selection_review = material.get('selection_review')
        if isinstance(selection_review, dict):
            selection_review.setdefault('candidate_ids', []).append(candidate_id)
            if selection_review.get('disposition') in {'not_selected', 'no_story_value'}:
                selection_review['disposition'] = 'usable'

    def restore_resolved_observed_speech(material: dict[str, Any], segment: dict[str, Any]) -> None:
        candidate = segment.get('transcription_resolution_candidate')
        corrections = segment.get('transcription_corrections') or []
        if not isinstance(candidate, dict) or not corrections:
            return
        try:
            from scripts.aheng_speech_events import pending_transcription_questions
        except ImportError:
            from aheng_speech_events import pending_transcription_questions
        review_segment = {**segment, 'availability': 'context_only'}
        if pending_transcription_questions(review_segment):
            return
        role = str(candidate.get('speech_role', '')).strip()
        if role not in STORY_SPEECH_ROLES:
            return
        takes = (material.get('contextual_take_review') or {}).get('takes', [])
        if takes and (not any((isinstance(take, dict) and take.get('status') == 'successful' for take in takes))):
            return
        segment['speech_role'] = role
        segment['model_disposition'] = str(candidate.get('model_disposition') or 'selected')
        segment['availability'] = 'usable'
        segment_id = str(segment.get('speech_segment_id', ''))
        source_id = str(material.get('file', ''))
        corrected_text = str(resolve_segment_text(segment)['current_text']).strip()
        if not corrected_text:
            return
        matching_claim = next((claim for claim in materials.get('story_claims', []) if isinstance(claim, dict) and str(claim.get('source_id', '')).replace('\\', '/').casefold() == source_id.replace('\\', '/').casefold() and (str(claim.get('speech_segment_id', '')) == segment_id)), None)
        if matching_claim is None:
            matching_claim = {'candidate_id': f'REDACTED_3732{segment_id}', 'source_id': source_id, 'source_start_us': int(segment.get('source_start_us', -1)), 'source_end_us': int(segment.get('source_end_us', -1)), 'event_type': 'speech_action', 'speech_segment_id': segment_id, 'spoken_text': corrected_text, 'speech_role': role, 'speaker_line_id': str(segment.get('speaker_line_id', '')), 'speaker_gender': str(segment.get('speaker_gender', 'unknown')), 'transcription_corrections': copy.deepcopy(corrections), 'audio_edit_review': {'review_method': 'asr_vad_guarded', 'human_listened': False, 'user_listening_required_at_acceptance': True, 'editing_policy': 'whole_guarded_segment_only', 'keep_reason': 'REDACTED_3758', 'retained_ranges': [{'source_start_us': int(segment.get('source_start_us', -1)), 'source_end_us': int(segment.get('source_end_us', -1)), 'provisional_text': str(segment.get('provisional_text', ''))}], 'removed_ranges': []}}
            materials.setdefault('story_claims', []).append(matching_claim)
        ensure_original_sync_carrier(material, segment, str(matching_claim['candidate_id']))
    for material in materials.get('materials', []):
        if not isinstance(material, dict):
            continue
        source_key = str(material.get('file', '')).replace('\\', '/').casefold()
        for segment in material.get('speech_extraction_review', {}).get('segments', []):
            if not isinstance(segment, dict):
                continue
            saved = explicit_by_source_segment.get((source_key, str(segment.get('speech_segment_id', ''))))
            if saved:
                segment['transcription_corrections'] = saved
                corrected = resolve_segment_text(segment)['current_text']
                for claim in materials.get('story_claims', []):
                    if str(claim.get('source_id', '')).replace('\\', '/').casefold() == source_key and claim.get('speech_segment_id') == segment.get('speech_segment_id'):
                        claim['spoken_text'] = corrected
                        claim['transcription_corrections'] = copy.deepcopy(saved)
                restore_resolved_observed_speech(material, segment)
            saved_roles = role_by_source_segment.get((source_key, str(segment.get('speech_segment_id', ''))))
            if not saved_roles:
                continue
            latest = saved_roles[-1] if isinstance(saved_roles[-1], dict) else {}
            corrected_role = str(latest.get('corrected_speech_role', '')).strip()
            if corrected_role not in STORY_SPEECH_ROLES:
                continue
            segment['speech_role_corrections'] = saved_roles
            segment['speech_role'] = corrected_role
            segment_id = str(segment.get('speech_segment_id', ''))
            corrected_text = str(resolve_segment_text(segment)['current_text']).strip()
            matching_claim = next((claim for claim in materials.get('story_claims', []) if isinstance(claim, dict) and str(claim.get('source_id', '')).replace('\\', '/').casefold() == source_key and (str(claim.get('speech_segment_id', '')) == segment_id)), None)
            if matching_claim is None and corrected_text:
                matching_claim = {'candidate_id': f'REDACTED_3732{segment_id}', 'source_id': str(material.get('file', '')), 'source_start_us': int(segment.get('source_start_us', -1)), 'source_end_us': int(segment.get('source_end_us', -1)), 'event_type': 'speech_action', 'speech_segment_id': segment_id, 'spoken_text': corrected_text, 'speech_role': corrected_role, 'speaker_line_id': str(segment.get('speaker_line_id', '')), 'speaker_gender': str(segment.get('speaker_gender', 'unknown')), 'audio_edit_review': {'review_method': 'asr_vad_guarded', 'human_listened': False, 'user_listening_required_at_acceptance': True, 'editing_policy': 'whole_guarded_segment_only', 'keep_reason': 'REDACTED_3750', 'retained_ranges': [{'source_start_us': int(segment.get('source_start_us', -1)), 'source_end_us': int(segment.get('source_end_us', -1)), 'provisional_text': str(segment.get('provisional_text', ''))}], 'removed_ranges': []}}
                materials.setdefault('story_claims', []).append(matching_claim)
            if isinstance(matching_claim, dict):
                matching_claim['spoken_text'] = corrected_text
                matching_claim['speech_role'] = corrected_role
                matching_claim['speech_role_corrections'] = copy.deepcopy(saved_roles)
                matching_claim['transcription_corrections'] = copy.deepcopy(segment.get('transcription_corrections', []))
                ensure_original_sync_carrier(material, segment, str(matching_claim['candidate_id']))
    try:
        from scripts.aheng_speech_events import apply_saved_speech_dispositions
    except ImportError:
        from aheng_speech_events import apply_saved_speech_dispositions
    return apply_saved_speech_dispositions(materials)

def _preserve_speech_for_visual_reobservation(materials, previous, index):
    if not previous.get('materials'):
        return materials
    previous_by_source = {str(row.get('file', '')).replace('\\', '/').casefold(): row for row in previous.get('materials', []) if isinstance(row, dict)}
    index_by_source = {str(row.get('relative_path', '')).replace('\\', '/').casefold(): row for row in index.get('materials', []) if isinstance(row, dict)}
    speech_fields = ('semantic_transcript', 'speech_extraction_review', 'speech_cleanup_review', 'source_transcription_corrections', 'contextual_take_review', 'has_human_speech')
    for row in materials.get('materials', []):
        old = previous_by_source.get(str(row.get('file', '')).replace('\\', '/').casefold())
        if old is None:
            continue
        if _source_audio_is_discarded(str(row.get('source_audio_disposition', ''))):
            continue
        for field in speech_fields:
            if field in old:
                row[field] = copy.deepcopy(old[field])
            else:
                row.pop(field, None)
        index_item = index_by_source.get(str(row.get('file', '')).replace('\\', '/').casefold())
        review = row.get('speech_extraction_review')
        if index_item is not None and isinstance(review, dict):
            locators = index_item.get('speech_locator_review', {}).get('segments', [])
            projected_segments = []
            for segment in review.get('segments', []):
                if not isinstance(segment, dict):
                    projected_segments.append(segment)
                    continue
                projected = bind_saved_segment_semantics(index_item, segment)
                locator_index = projected.get('locator_index')
                locator = locators[locator_index] if isinstance(locator_index, int) and (not isinstance(locator_index, bool)) and (0 <= locator_index < len(locators)) else None
                binding = projected.get('semantic_binding')
                if isinstance(locator, dict) and isinstance(binding, dict):
                    start_us, end_us = material_speech_source_range(index_item, locator, binding)
                    projected.update(source_start_us=start_us, source_end_us=end_us)
                projected_segments.append(projected)
            review['segments'] = projected_segments
    materials['story_claims'] = copy.deepcopy(previous.get('story_claims', []))
    segments_by_source_and_id = {(str(row.get('file', '')).replace('\\', '/').casefold(), str(segment.get('speech_segment_id', ''))): segment for row in materials.get('materials', []) if isinstance(row, dict) for segment in row.get('speech_extraction_review', {}).get('segments', []) if isinstance(segment, dict)}
    for claim in materials['story_claims']:
        if not isinstance(claim, dict) or claim.get('event_type') != 'speech_action' or claim.get('user_review_correction') is not None:
            continue
        segment = segments_by_source_and_id.get((str(claim.get('source_id', '')).replace('\\', '/').casefold(), str(claim.get('speech_segment_id', ''))))
        if segment is None:
            continue
        claim.update(source_start_us=int(segment['source_start_us']), source_end_us=int(segment['source_end_us']))
        review = claim.get('audio_edit_review')
        retained = review.get('retained_ranges') if isinstance(review, dict) else None
        if isinstance(review, dict) and review.get('review_method') == 'asr_vad_guarded' and isinstance(retained, list) and (len(retained) == 1) and isinstance(retained[0], dict):
            retained[0].update(source_start_us=int(segment['source_start_us']), source_end_us=int(segment['source_end_us']), provisional_text=str(segment.get('provisional_text', '')))
    return materials

def _merge_incremental_material_returns(values: list[dict[str, Any]], *, base: dict[str, Any] | None=None, target_scopes: list[dict[str, set[str]]] | None=None) -> dict[str, Any]:
    merged = _adapt_material_result_shape(base) if isinstance(base, dict) else _empty_material_result()
    artifact = merged.setdefault('artifact', {})
    object_fields = ('source_observations', 'speech_locator_observations', 'visual_interval_observations')
    for field in object_fields:
        if not isinstance(artifact.get(field), dict):
            artifact[field] = {}
    facts = artifact.get('facts')
    if not isinstance(facts, dict):
        facts = {group: [] for group in FACT_GROUPS}
    fact_links: dict[tuple[str, str], set[str]] = {}

    def collect_fact_links(value: dict[str, Any]) -> None:
        current = value.get('artifact', {})
        current_facts = current.get('facts', {})
        if not isinstance(current_facts, dict):
            return
        lookup = {f'REDACTED_3493{group}[{index}]': (group, str(text)) for group in FACT_GROUPS for index, text in enumerate(current_facts.get(group, []))}
        for row in current.get('fact_sources', []):
            if not isinstance(row, dict) or str(row.get('fact_ref', '')) not in lookup:
                continue
            fact_links.setdefault(lookup[str(row['fact_ref'])], set()).update((str(ref) for ref in row.get('source_refs', []) if str(ref).strip()))
    collect_fact_links(merged)
    scopes = target_scopes or []
    for index, value in enumerate(values):
        if not isinstance(value, dict):
            continue
        current = value.get('artifact', {})
        has_explicit_scope = index < len(scopes)
        scope = scopes[index] if has_explicit_scope else {field: set(current.get(field, {})) for field in object_fields}
        targeted = {str(object_id) for field in object_fields for object_id in scope.get(field, set())}
        if targeted:
            for key in list(fact_links):
                fact_links[key] = {ref for ref in fact_links[key] if ref.removeprefix('REDACTED_3539') not in targeted}
                if not fact_links[key]:
                    fact_links.pop(key)
        for field in object_fields:
            rows = current.get(field, {})
            if not isinstance(rows, dict):
                continue
            target_ids = {str(value) for value in scope.get(field, set())}
            if has_explicit_scope and (not target_ids):
                if field == 'source_observations':
                    for object_id, row in rows.items():
                        object_id = str(object_id)
                        if object_id not in artifact[field] and isinstance(row, dict) and str(row.get('content') or '').strip() and isinstance(row.get('has_person_action'), bool):
                            artifact[field][object_id] = copy.deepcopy(row)
                continue
            for object_id in target_ids:
                artifact[field].pop(object_id, None)
            for object_id, row in rows.items():
                if not target_ids or str(object_id) in target_ids:
                    artifact[field][str(object_id)] = copy.deepcopy(row)
        collect_fact_links(value)
        blockers = [row for row in merged.get('blocker', []) if not isinstance(row, dict) or str(row.get('object_id', '')) not in targeted]
        blockers.extend((copy.deepcopy(row) for row in value.get('blocker', []) if isinstance(row, dict) and row not in blockers))
        merged['blocker'] = blockers
    source_fields = {'content', 'subjects', 'actions', 'scenes', 'has_person_action', 'selection_summary', 'dialogue_relationships', 'contextual_take_review', 'writing_replaced_by'}
    for row in artifact['source_observations'].values():
        if not isinstance(row, dict):
            continue
        row.setdefault('content', None)
        row.setdefault('selection_summary', None)
        row.setdefault('contextual_take_review', None)
        row.setdefault('writing_replaced_by', None)
        for field in set(row) - source_fields:
            row.pop(field, None)
        for field in ('subjects', 'actions', 'scenes', 'dialogue_relationships'):
            if not isinstance(row.get(field), list):
                row[field] = []
        if row.get('has_person_action') is None:
            row['has_person_action'] = False
    locator_fields = {'content_category', 'usability', 'speech_role', 'speaker_line_id', 'speaker_gender', 'speaker_visible', 'gender_determined_from_visible_person', 'transcript_correction', 'transcription_questions'}
    locator_nullable_fields = locator_fields - {'speaker_gender', 'transcription_questions'}
    for row in artifact['speech_locator_observations'].values():
        if not isinstance(row, dict):
            continue
        for field in set(row) - locator_fields:
            row.pop(field, None)
        for field in locator_nullable_fields:
            row.setdefault(field, None)
        row.setdefault('speaker_gender', 'unknown')
        row.setdefault('transcription_questions', [])
        if row.get('speaker_visible') is not True or row.get('gender_determined_from_visible_person') is not True:
            row['speaker_gender'] = 'unknown'
    all_fact_values = set(fact_links)
    rebound_facts = {group: [] for group in FACT_GROUPS}
    rebound_sources: list[dict[str, Any]] = []
    for group in FACT_GROUPS:
        for _, text in sorted((row for row in all_fact_values if row[0] == group), key=lambda row: row[1]):
            ref = f'REDACTED_3493{group}[{len(rebound_facts[group])}]'
            rebound_facts[group].append(text)
            refs = sorted(fact_links.get((group, text), set()))
            if refs:
                rebound_sources.append({'fact_ref': ref, 'source_refs': refs})
    artifact['facts'] = rebound_facts
    artifact['fact_sources'] = rebound_sources
    return merged

def _bind_material_proxy_inputs(unit: dict[str, Any], image_plan: dict[str, Any], catalog: dict[str, Any]) -> dict[str, Any]:
    rebound = copy.deepcopy(unit)
    if image_plan.get('privacy_frames'):
        rebound['_privacy_frame_ids'] = [r['frame_id'] for r in image_plan['privacy_frames']]
        return rebound
    for oid, object_row in rebound.get('_object_rows', {}).items():
        old_inputs = object_row.get('actual_inputs', [])
        images = [row for row in old_inputs if row.get('kind') == 'image']
        source_ids = {str(row.get('source_id', '')) for row in images}
        interval = catalog.get('visual_intervals', {}).get(oid)
        if not source_ids and isinstance(interval, dict):
            source_id = str(interval.get('source_id', ''))
            if source_id:
                source_ids.add(source_id)
        new_inputs = [row for row in old_inputs if row.get('kind') != 'image']
        for source_id in sorted(source_ids):
            source = catalog.get('sources', {}).get(source_id, {})
            path = str(source.get('source_path', '')).replace('\\', '/').casefold()
            frames = [row for row in image_plan.get('roughcut_frames', []) if str(row.get('source', '')).replace('\\', '/').casefold() == path]
            if interval:
                frames = [row for row in frames if _decoded_frame_belongs_to_interval(interval, row)]
            times = {int(row.get('actual_at_us', -1)) for row in images if str(row.get('source_id', '')) == source_id}
            selected = [row for row in frames if int(row['actual_at_us']) in times or int(row.get('requested_at_us', -1)) in times]
            if not selected:
                selected = frames
            if not selected:
                raise MaterialAuthoringError(f'REDACTED_3600{oid}REDACTED_193{path}REDACTED_3759')
            basis = next((row for row in images if str(row.get('source_id', '')) == source_id), {'kind': 'image', 'source_id': source_id})
            new_inputs.extend(({**basis, 'path': str(row['output']), 'requested_at_us': int(row['requested_at_us']), 'actual_at_us': int(row['actual_at_us'])} for row in selected))
        object_row['actual_inputs'] = new_inputs
    return subset_observation_work_unit(rebound, rebound['object_ids'])

def _material_request_for_work_unit(context: dict[str, Any], image_plan: dict[str, Any], unit: dict[str, Any], *, model: str | None) -> dict[str, Any]:
    if image_plan.get('privacy_frames'):
        return _privacy_frame_request(context, image_plan, unit, model=model)
    full_catalog = context.get('object_catalog')
    if not isinstance(full_catalog, dict):
        full_catalog = _program_catalog_from_context(context)
    targets = {key: {str(value) for value in values} for key, values in unit.get('questions', {}).items()}
    unit_catalog = _catalog_subset(full_catalog, targets)
    source_paths = {str(row.get('source_path', '')).replace('\\', '/').casefold() for row in unit_catalog.get('sources', {}).values() if isinstance(row, dict) and str(row.get('source_path', '')).strip()}
    include_package_references = bool(unit.get('include_package_references', True))
    subset_context = {**context, 'source_observation_ids': sorted(targets.get('source_observations', set())), 'sources': [copy.deepcopy(row) for row in context.get('sources', []) if str(row.get('source_id', '')).replace('\\', '/').casefold() in source_paths], 'package_references': copy.deepcopy(context.get('package_references', [])) if include_package_references else []}
    unit_actual_times_by_source: dict[str, set[int]] = {}
    for row in unit.get('actual_inputs', []):
        if not isinstance(row, dict) or row.get('kind') != 'image':
            continue
        catalog_source = unit_catalog.get('sources', {}).get(str(row.get('source_id', '')), {})
        source_path = str(catalog_source.get('source_path', '')).replace('\\', '/').casefold()
        if source_path:
            unit_actual_times_by_source.setdefault(source_path, set()).add(int(row.get('actual_at_us', -1)))
    subset_plan = {'fixed_pages': [], 'visual_intervals': [{'interval_id': oid, 'source': unit_catalog['sources'][row['source_id']]['source_path'], 'source_start_us': row['source_start_us'], 'source_end_us': row['source_end_us']} for oid, row in unit_catalog.get('visual_intervals', {}).items()], 'reference_images': copy.deepcopy(image_plan.get('reference_images', [])) if include_package_references else [], 'source_frames': [], 'roughcut_frames': [copy.deepcopy(row) for row in image_plan.get('roughcut_frames', []) if str(row.get('source', '')).replace('\\', '/').casefold() in source_paths and (not unit_actual_times_by_source.get(str(row.get('source', '')).replace('\\', '/').casefold()) or int(row.get('actual_at_us', -1)) in unit_actual_times_by_source[str(row.get('source', '')).replace('\\', '/').casefold()])]}
    observed_sources = {str(row.get('source', '')).replace('\\', '/').casefold() for row in subset_plan['roughcut_frames']}
    missing_sources = source_paths - observed_sources
    semantic_only = bool(context.get('source_take_preparation'))
    if semantic_only and (not targets.get('source_observations') or any((values for key, values in targets.items() if key != 'source_observations')) or subset_plan['roughcut_frames']):
        raise MaterialAuthoringError('REDACTED_3760')
    if missing_sources and (not semantic_only):
        raise MaterialAuthoringError(f"REDACTED_3761{unit.get('work_id', 'REDACTED_1981')}REDACTED_3762{sorted(missing_sources)}REDACTED_3763")
    for oid, interval in unit_catalog.get('visual_intervals', {}).items():
        path = str(unit_catalog['sources'][interval['source_id']]['source_path']).replace('\\', '/').casefold()
        if not any((str(row['source']).replace('\\', '/').casefold() == path and _decoded_frame_belongs_to_interval(interval, row) for row in subset_plan['roughcut_frames'])):
            raise MaterialAuthoringError(f'REDACTED_3600{oid}REDACTED_3764')
    subset_context['object_catalog'] = unit_catalog
    request = build_material_model_request(subset_context, subset_plan, model=model, object_catalog=unit_catalog)
    request['required_information'] = copy.deepcopy(unit.get('questions', {}))
    request['work_id'] = hashlib.sha256(json.dumps({'material_result_contract_version': MATERIAL_RESULT_CONTRACT_VERSION, 'model_input': request.get('semantic_identity_model_input', request['model_input']), 'media_attachments': request['media_attachments'], 'required_information': request['required_information']}, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
    request['prompt'] += 'REDACTED_3765' + json.dumps({'work_id': request['work_id'], 'required_information': unit.get('questions', {}), 'object_ids': unit.get('object_ids', [])}, ensure_ascii=False)
    request['input_metrics']['text_characters'] = len(request['prompt'])
    metrics = request['input_metrics']
    limits = {'attached_contact_sheets_and_references': (int(metrics['independent_image_count']), MATERIAL_MAX_CONTACT_SHEETS), 'observed_frames_and_references': (int(metrics['underlying_image_count']), MATERIAL_MAX_UNDERLYING_IMAGES), 'unique_image_pixels': (int(metrics['image_pixels']), 96000000), 'shared_context_characters': (int(metrics['text_characters']), 120000)}
    exceeded = {key: {'actual': actual, 'limit': limit} for key, (actual, limit) in limits.items() if actual > limit}
    if exceeded:
        raise MaterialInputCapacityError('REDACTED_3766' + json.dumps(exceeded, ensure_ascii=False, sort_keys=True))
    unit['work_id'] = request['work_id']
    unit['budget'] = copy.deepcopy(request['input_metrics'])
    return request

def _split_material_work_unit_to_capacity(context: dict[str, Any], image_plan: dict[str, Any], unit: dict[str, Any], *, model: str | None) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    if image_plan.get('privacy_frames'):
        return _split_privacy_frame_units(context, image_plan, unit, model=model)
    try:
        request = _material_request_for_work_unit(context, image_plan, unit, model=model)
    except MaterialInputCapacityError:
        object_rows = unit.get('_object_rows', {})
        if not isinstance(object_rows, dict) or not object_rows:
            raise
    else:
        return [(unit, request)]
    ordered_ids = sorted((str(value) for value in unit.get('object_ids', [])), key=lambda object_id: (json.dumps(source_semantic_identity(object_rows.get(object_id, {}).get('source', {})), ensure_ascii=False, sort_keys=True, separators=(',', ':')), str(object_rows.get(object_id, {}).get('group', '')), object_id))
    source_groups: list[list[str]] = []
    source_group_keys: list[str] = []
    for object_id in ordered_ids:
        source_key = json.dumps(source_semantic_identity(object_rows.get(object_id, {}).get('source', {})), ensure_ascii=False, sort_keys=True, separators=(',', ':'))
        if source_group_keys and source_key == source_group_keys[-1]:
            source_groups[-1].append(object_id)
        else:
            source_group_keys.append(source_key)
            source_groups.append([object_id])
    references_pending = bool(unit.get('include_package_references', True))
    packed: list[tuple[dict[str, Any], dict[str, Any]]] = []
    current_ids: list[str] = []
    current_pair: tuple[dict[str, Any], dict[str, Any]] | None = None

    def build(ids: list[str]) -> tuple[dict[str, Any], dict[str, Any]]:
        child = subset_observation_work_unit(unit, ids)
        child['include_package_references'] = references_pending
        return (child, _material_request_for_work_unit(context, image_plan, child, model=model))

    def flush() -> None:
        nonlocal current_ids, current_pair, references_pending
        if current_pair is not None:
            packed.append(current_pair)
            references_pending = False
        current_ids = []
        current_pair = None
    for source_group in source_groups:
        try:
            candidate_pair = build([*current_ids, *source_group])
        except MaterialInputCapacityError:
            if current_ids:
                flush()
            try:
                current_pair = build(source_group)
                current_ids = list(source_group)
                continue
            except MaterialInputCapacityError:
                for object_id in source_group:
                    try:
                        candidate_pair = build([*current_ids, object_id])
                    except MaterialInputCapacityError:
                        if not current_ids:
                            raise
                        flush()
                        candidate_pair = build([object_id])
                    current_ids = [*current_ids, object_id]
                    current_pair = candidate_pair
                continue
        current_ids.extend(source_group)
        current_pair = candidate_pair
    flush()
    return packed

def _coalesce_material_work_units(context: dict[str, Any], image_plan: dict[str, Any], jobs: list[tuple[dict[str, Any], dict[str, Any]]], *, model: str | None, has_saved_request: Callable[[dict[str, Any], dict[str, Any]], bool]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    if image_plan.get('privacy_frames'):
        return jobs
    packed: list[tuple[dict[str, Any], dict[str, Any]]] = []
    current = None
    for unit, request in jobs:
        if has_saved_request(unit, request):
            if current is not None:
                packed.append(current)
                current = None
            packed.append((unit, request))
            continue
        if current is None:
            current = (unit, request)
            continue
        left = current[0]
        combined = {'questions': {key: sorted(set(left.get('questions', {}).get(key, [])) | set(unit.get('questions', {}).get(key, []))) for key in sorted(set(left.get('questions', {})) | set(unit.get('questions', {})))}, 'object_ids': sorted(set(left['object_ids']) | set(unit['object_ids'])), 'include_package_references': bool(left.get('include_package_references', True) or unit.get('include_package_references', True))}
        combined['_object_rows'] = copy.deepcopy(left.get('_object_rows', {}))
        for object_id, row in unit.get('_object_rows', {}).items():
            if object_id in combined['_object_rows'] and combined['_object_rows'][object_id] != row:
                raise MaterialAuthoringError(f'REDACTED_3767{object_id}')
            combined['_object_rows'][object_id] = copy.deepcopy(row)
        for key in ('sources', 'actual_inputs'):
            combined[key] = list({json.dumps(row, ensure_ascii=False, sort_keys=True): row for row in [*left.get(key, []), *unit.get(key, [])]}.values())
        try:
            combined_request = _material_request_for_work_unit(context, image_plan, combined, model=model)
        except MaterialInputCapacityError:
            combined_request = None
        if combined_request is None:
            packed.append(current)
            current = (unit, request)
        else:
            current = (combined, combined_request)
            if has_saved_request(combined, combined_request):
                packed.append(current)
                current = None
    if current is not None:
        packed.append(current)
    return packed

def _save_material_model_state(package_root: Path, state: dict[str, Any]) -> Path:
    return _write_runtime(package_root, MATERIAL_MODEL_RESULT_RELATIVE, state)

def _result_from_adapted_observations(adapted: dict[str, Any]) -> dict[str, Any]:
    result = _empty_material_result()
    for object_id, row in adapted.get('REDACTED_3494', {}).items():
        if row.get('state') not in {'usable', 'convertible', 'returned_uncompiled'}:
            continue
        group = str(row.get('group', ''))
        if group in result['artifact'] and isinstance(row.get('observation'), dict):
            result['artifact'][group][str(object_id)] = copy.deepcopy(row['observation'])
    adapted_facts = adapted.get('facts', {})
    adapted_sources = adapted.get('fact_sources', [])
    linked_facts: dict[tuple[str, int], list[str]] = {}
    if isinstance(adapted_facts, dict) and isinstance(adapted_sources, list):
        for row in adapted_sources:
            if not isinstance(row, dict):
                continue
            match = re.fullmatch('REDACTED_3666', str(row.get('fact_ref', '')))
            refs = [str(value) for value in row.get('source_refs', []) if str(value).strip()]
            if match and match.group(1) in FACT_GROUPS and refs:
                linked_facts[match.group(1), int(match.group(2))] = refs
    for group in FACT_GROUPS:
        values = adapted_facts.get(group, []) if isinstance(adapted_facts, dict) else []
        for old_index, text in enumerate(values if isinstance(values, list) else []):
            refs = linked_facts.get((group, old_index))
            if not refs:
                continue
            new_index = len(result['artifact']['facts'][group])
            result['artifact']['facts'][group].append(str(text))
            result['artifact']['fact_sources'].append({'fact_ref': f'REDACTED_3493{group}[{new_index}]', 'source_refs': refs})
    result['blocker'] = copy.deepcopy(adapted.get('blocker', []))
    return result

def _execute_material_work_units(package_root: Path, index: dict[str, Any], context: dict[str, Any], image_plan: dict[str, Any], units: list[dict[str, Any]], *, base_result: dict[str, Any], object_catalog: dict[str, Any], model: str | None, timeout_seconds: int, max_parallel_semantic_batches: int) -> tuple[dict[str, Any], list[Path], bool, dict[str, int]]:

    def returned_object_from_record(path: Path) -> dict[str, Any] | None:
        if not path.is_file():
            return None
        record, _ = model_authoring.recover_model_call(path)
        response_text = record.get('response_text')
        if not isinstance(response_text, str):
            return None
        return model_authoring._parse_response_object(response_text)
    response_paths: dict[str, Path] = {}

    def response_record_for(work_id: str, unit: dict[str, Any]) -> Path | None:
        if work_id in response_paths:
            return response_paths[work_id]
        path = model_authoring.saved_response_record_for_work(package_root / 'REDACTED_1301' / f'REDACTED_3768{work_id}REDACTED_454', {'kind': 'material_observation', 'work_id': work_id, 'targets': unit.get('questions', {})})
        if path is not None:
            response_paths[work_id] = path
        return path
    state_path = package_root / MATERIAL_MODEL_RESULT_RELATIVE
    state: dict[str, Any] = read_json(state_path) if state_path.is_file() else {}
    state['schema_version'] = 4
    saved_units = state.setdefault('work_units', {})
    rejection = (context.get('take_reobservation') or context.get('visual_reobservation') or {}).get('reason', {})
    input_bindings = _observation_input_bindings(object_catalog, rejection)
    if context.get('privacy_only_reobservation'):
        for binding in input_bindings.values():
            binding['scope'] = 'privacy_frames_v2'
    if context.get('source_take_preparation'):
        for binding in input_bindings.values():
            binding['scope'] = 'source_take_preparation'

    def completed_inputs(unit: dict[str, Any]) -> dict[str, Any]:
        return {oid: copy.deepcopy(input_bindings[oid]) for oid in unit.get('object_ids', []) if oid in input_bindings}
    legacy_raw_returns = [row for row in state.get('raw_returns', []) if isinstance(row, dict) and isinstance(row.get('raw_result'), dict)]
    if legacy_raw_returns:
        state['raw_returns'] = legacy_raw_returns
    else:
        state.pop('raw_returns', None)
    proxy_identities: dict[str, dict[str, Any] | None] = {}

    def semantic_identity(request: dict[str, Any]) -> str | None:
        media = copy.deepcopy(request.get('media_attachments', {}))
        for frame in media.get('roughcut_frames', []):
            proxy_name = str(frame.get('proxy', ''))
            if proxy_name not in proxy_identities:
                proxy_identities[proxy_name] = None
                try:
                    proxy_path = Path(proxy_name)
                    manifest = read_json(proxy_path.with_suffix('REDACTED_454'))
                    proxy = manifest['proxy']
                    source_identity = manifest['source_identity']
                    source = package_root / source_identity['relative_path']
                    proxy_stat, source_stat = (proxy_path.stat(), source.stat())
                    if Path(proxy['path']).resolve() == proxy_path.resolve() and proxy['bytes'] == proxy_stat.st_size and (proxy['modified_ns'] == proxy_stat.st_mtime_ns) and (source_identity['bytes'] == source_stat.st_size) and (source_identity['modified_ns'] == source_stat.st_mtime_ns) and (manifest.get('status') == 'ready'):
                        proxy_identities[proxy_name] = {key: copy.deepcopy(manifest.get(key)) for key in ('schema_version', 'source_identity', 'REDACTED_3769', 'retained_source_ranges', 'removed_source_ranges', 'confirmed_prefix_exclusion', 'timeline_map')}
                        if _source_audio_is_discarded(manifest.get('source_audio_disposition')):
                            proxy_identities[proxy_name].update({'source_audio_disposition': manifest.get('source_audio_disposition'), 'visual_eligibility_policy': manifest.get('visual_eligibility_policy')})
                        proxy_identities[proxy_name]['proxy'] = {key: proxy[key] for key in ('bytes', 'duration_us', 'has_video', 'has_audio')}
                except (OSError, ValueError, KeyError, TypeError):
                    pass
            identity = proxy_identities[proxy_name]
            if identity is None:
                return None
            try:
                proxy_stat = Path(proxy_name).stat()
                if frame['proxy_bytes'] != proxy_stat.st_size or frame['proxy_modified_ns'] != proxy_stat.st_mtime_ns:
                    return None
            except (OSError, KeyError):
                return None
            frame['proxy'] = identity
            frame.pop('proxy_modified_ns', None)
        model_input = copy.deepcopy(request.get('semantic_identity_model_input', request.get('model_input')))
        if isinstance(model_input, dict):
            model_input.pop('actual_media_inputs', None)
        return json.dumps({'material_result_contract_version': MATERIAL_RESULT_CONTRACT_VERSION, 'model_input': model_input, 'media_attachments': media, 'required_information': request.get('required_information')}, ensure_ascii=False, sort_keys=True, separators=(',', ':'))

    def semantic_reuse_key(request: dict[str, Any]) -> str | None:
        identity = semantic_identity(request)
        return hashlib.sha256(identity.encode('utf-8')).hexdigest() if identity is not None else None
    equivalent_saved: dict[str, dict[str, Any]] = {}
    for unit_key, saved_unit in list(saved_units.items()):
        if not isinstance(saved_unit, dict) or saved_unit.get('raw_return_saved') is not True:
            continue
        saved_request = saved_unit.get('request')
        reuse_key = str(saved_unit.get('semantic_reuse_key', '')).strip()
        if not reuse_key and isinstance(saved_request, dict):
            reuse_key = semantic_reuse_key(saved_request) or ''
        compact = {key: copy.deepcopy(saved_unit[key]) for key in ('work_id', 'REDACTED_2426', 'raw_return_saved', 'raw_result', 'included_package_references', 'validated_observation_inputs') if key in saved_unit}
        if reuse_key:
            compact['semantic_reuse_key'] = reuse_key
            equivalent_saved[reuse_key] = compact
        saved_units[unit_key] = compact
    result_rows: dict[str, tuple[dict[str, Any], dict[str, set[str]], list[Path]]] = {}
    deduplicated: dict[str, dict[str, Any]] = {}
    requests_by_work_id: dict[str, dict[str, Any]] = {}
    package_references_pending = not any((isinstance(saved_unit, dict) and saved_unit.get('raw_return_saved') is True and (saved_unit.get('included_package_references', True) is True) for saved_unit in saved_units.values()))
    for raw_unit in units:
        unit = copy.deepcopy(raw_unit)
        unit['include_package_references'] = package_references_pending and bool(unit.get('include_package_references', True))
        jobs = _split_material_work_unit_to_capacity(context, image_plan, unit, model=model)
        if any((job_unit.get('include_package_references') for job_unit, _ in jobs)):
            package_references_pending = False
        for job_unit, request in jobs:
            work_id = str(request['work_id'])
            deduplicated[work_id] = job_unit
            requests_by_work_id[work_id] = request
    actual_model_calls = 0
    returned_model_results = 0
    parsed_model_results = 0
    actual_input_text_characters = 0
    actual_image_paths: set[str] = set()
    pending: list[dict[str, Any]] = []

    def reuse_return(unit: dict[str, Any], request: dict[str, Any]) -> bool:
        work_id = str(request['work_id'])
        schema = request['result_contract']
        saved = saved_units.get(work_id, {}) if isinstance(saved_units, dict) else {}
        returned = saved.get('raw_result') if isinstance(saved, dict) else None
        response_path: Path | None = None
        reused_equivalent_return = False
        if not isinstance(returned, dict) and isinstance(saved, dict):
            saved_path = str(saved.get('REDACTED_2426', '')).strip()
            if saved_path:
                response_path = Path(saved_path)
                returned = returned_object_from_record(response_path)
        if not isinstance(returned, dict):
            response_path = response_record_for(work_id, unit)
            returned = returned_object_from_record(response_path) if response_path else None
        if not isinstance(returned, dict):
            equivalent = equivalent_saved.get(semantic_reuse_key(request) or '', {})
            saved_path = str(equivalent.get('REDACTED_2426', '')).strip()
            if saved_path:
                response_path = Path(saved_path)
                returned = returned_object_from_record(response_path)
                if isinstance(returned, dict):
                    saved = {}
                    reused_equivalent_return = True
        if isinstance(returned, dict) and (saved.get('raw_return_saved') is True or response_path is not None):
            attached = [Path(value) for value in saved.get('attached_images', [])]
            if not attached:
                response = read_json(response_path) if response_path else {}
                original_requests = response.get('requests', [])
                if original_requests:
                    attached = [Path(row['path']) for row in original_requests[0].get('images', []) if isinstance(row, dict) and row.get('path')]
            validated = _validated_model_result(returned, schema)
            result_rows[work_id] = (validated, {key: {str(value) for value in values} for key, values in unit.get('questions', {}).items()}, attached)
            if saved.get('raw_return_saved') is not True or not saved.get('REDACTED_2426'):
                saved_units[work_id] = {'work_id': work_id, 'REDACTED_2426': str(response_path), 'raw_return_saved': True, 'included_package_references': bool(unit.get('include_package_references', True)), **({'semantic_reuse_key': reuse_key} if (reuse_key := semantic_reuse_key(request)) else {})}
                observation = current_operation_for_package(package_root).get('material_observation', {})
                if not reused_equivalent_return and isinstance(observation, dict) and (work_id in observation.get('requests', {})):
                    finish_material_observation_call(package_root, work_identity=work_id, elapsed_seconds=0, raw_return_saved=True)
            saved_units[work_id]['validated_observation_inputs'] = completed_inputs(unit)
            _save_material_model_state(package_root, state)
            return True
        return False
    unsent = [(unit, requests_by_work_id[work_id]) for work_id, unit in deduplicated.items() if not reuse_return(unit, requests_by_work_id[work_id])]
    observation = current_operation_for_package(package_root).get('material_observation', {})
    registered_requests = observation.get('requests', {}) if isinstance(observation, dict) else {}

    def has_saved_request(unit: dict[str, Any], request: dict[str, Any]) -> bool:
        work_id = str(request['work_id'])
        if work_id in saved_units or work_id in registered_requests or work_id in response_paths:
            return True
        return work_id not in requests_by_work_id and response_record_for(work_id, unit) is not None
    packed = _coalesce_material_work_units(context, image_plan, unsent, model=model, has_saved_request=has_saved_request)
    deduplicated = {work_id: unit for work_id, unit in deduplicated.items() if work_id in result_rows}
    for unit, request in packed:
        work_id = str(request['work_id'])
        deduplicated[work_id] = unit
        if work_id not in requests_by_work_id and reuse_return(unit, request):
            continue
        schema = request['result_contract']
        response_record_path = package_root / 'REDACTED_1301' / f'REDACTED_3768{work_id}REDACTED_454'
        pending.append({'unit': unit, 'work_id': work_id, 'request': request, 'schema': schema, 'REDACTED_2426': response_record_path, 'reserved': False})

    def run_pending(job: dict[str, Any]) -> dict[str, Any]:
        runner = model_authoring.CodexRunner(model=model, timeout_seconds=timeout_seconds)
        reservation = reserve_material_observation_call(package_root, work_identity=str(job['work_id']), model_selection=model or 'configured_default', targets={key: list(values) for key, values in job['unit'].get('questions', {}).items()}, semantic_change=True)
        if reservation.get('reserved') is not True:
            raise MaterialAuthoringError(f"REDACTED_3761{job['work_id']}REDACTED_3770{reservation.get('reason')}REDACTED_3771")
        job['reserved'] = True
        job['started'] = time.perf_counter()
        try:
            return runner(str(job['request']['prompt']), job['schema'], images=job['images'], response_record_path=job['REDACTED_2426'], work_identity={'kind': 'material_observation', 'work_id': str(job['work_id']), 'targets': copy.deepcopy(job['unit'].get('questions', {}))})
        finally:
            job['elapsed_seconds'] = time.perf_counter() - job['started']
    failures: list[Exception] = []
    if pending:
        if max_parallel_semantic_batches > 0:
            worker_count = min(len(pending), max_parallel_semantic_batches)
        else:
            worker_count = min(len(pending), max(2, min(8, max(1, (os.cpu_count() or 4) // 2))))
        with ThreadPoolExecutor(max_workers=worker_count, thread_name_prefix='REDACTED_3772') as executor:
            futures = {}
            for job in pending:
                try:
                    job['images'] = _material_images(package_root, index, plan=job['request']['media_attachments'], namespace=str(job['work_id']))
                    prepared_plan = job['request']['media_attachments']
                    prepared_unit = _bind_material_proxy_inputs(job['unit'], prepared_plan, object_catalog)
                    prepared_request = _material_request_for_work_unit(context, prepared_plan, prepared_unit, model=model)
                    old_id, new_id = (str(job['work_id']), str(prepared_request['work_id']))
                    if new_id != old_id and old_id in registered_requests:
                        raise MaterialAuthoringError(f'REDACTED_3773{old_id}REDACTED_3774')
                    deduplicated.pop(old_id, None)
                    deduplicated[new_id] = prepared_unit
                    job.update({'unit': prepared_unit, 'work_id': new_id, 'request': prepared_request, 'schema': prepared_request['result_contract'], 'REDACTED_2426': package_root / 'REDACTED_1301' / f'REDACTED_3768{new_id}REDACTED_454'})
                    if reuse_return(prepared_unit, prepared_request):
                        continue
                except Exception as exc:
                    failures.append(exc)
                    continue
                futures[executor.submit(run_pending, job)] = job
                actual_model_calls += 1
                actual_input_text_characters += int(job['request']['input_metrics']['text_characters'])
                actual_image_paths.update((str(path.resolve()) for path in job['images']))
            for future in as_completed(futures):
                job = futures[future]
                work_id = str(job['work_id'])
                unit = job['unit']
                try:
                    returned = future.result()
                except Exception as exc:
                    if job['reserved']:
                        finish_material_observation_call(package_root, work_identity=work_id, elapsed_seconds=job['elapsed_seconds'], raw_return_saved=False, error=str(exc))
                    failures.append(exc)
                    continue
                unit_images = job['images']
                request = job['request']
                returned_model_results += 1
                response_record_path = response_record_for(work_id, unit)
                if response_record_path is None:
                    failures.append(MaterialAuthoringError(f'REDACTED_3761{work_id}REDACTED_3775'))
                    continue
                row = {'work_id': work_id, 'REDACTED_2426': str(response_record_path), 'raw_return_saved': True, 'included_package_references': bool(unit.get('include_package_references', True)), **({'semantic_reuse_key': reuse_key} if (reuse_key := semantic_reuse_key(request)) else {})}
                saved_units[work_id] = row
                _save_material_model_state(package_root, state)
                finish_material_observation_call(package_root, work_identity=work_id, elapsed_seconds=job['elapsed_seconds'], raw_return_saved=True)
                try:
                    validated = _validated_model_result(returned, job['schema'])
                except Exception as exc:
                    failures.append(exc)
                    continue
                parsed_model_results += 1
                row['validated_observation_inputs'] = completed_inputs(unit)
                _save_material_model_state(package_root, state)
                result_rows[work_id] = (validated, {key: {str(value) for value in values} for key, values in unit.get('questions', {}).items()}, list(unit_images))
    if failures:
        raise failures[0]
    results: list[dict[str, Any]] = []
    scopes: list[dict[str, set[str]]] = []
    attached_images: list[Path] = []
    for work_id in deduplicated:
        result, scope, images = result_rows[work_id]
        results.append(result)
        scopes.append(scope)
        attached_images.extend(images)
    merged = _merge_privacy_frame_returns(results, base_result, image_plan) if context.get('privacy_only_reobservation') else _merge_incremental_material_returns(results, base=base_result, target_scopes=scopes)
    merged_catalog = _catalog_for_material_result(object_catalog, merged)
    merged = _validated_model_result(merged, build_material_result_schema(merged_catalog))
    if not context.get('source_take_preparation'):
        state['result'] = copy.deepcopy(merged)
    _save_material_model_state(package_root, state)
    return (merged, list(dict.fromkeys(attached_images)), not pending, {'planned_model_calls': len(deduplicated), 'pending_units_before_packing': len(unsent), 'pending_units_after_packing': len(packed), 'actual_model_calls': actual_model_calls, 'returned_model_results': returned_model_results, 'parsed_model_results': parsed_model_results, 'reused_model_returns': len(deduplicated) - actual_model_calls, 'actual_input_text_characters': actual_input_text_characters, 'independent_image_count': len(actual_image_paths)})

def _prepare_material_body_starts(package_root: Path, index: dict[str, Any], context: dict[str, Any], catalog: dict[str, Any], plan: dict[str, Any], required_sources: set[str], *, model: str | None, timeout_seconds: int, max_parallel_semantic_batches: int) -> tuple[dict[str, Any], dict[str, Any]]:
    needed_paths = {str(value).replace('\\', '/').casefold() for value in context.get('take_reobservation', {}).get('source_files', [])}
    for item in index.get('materials', []):
        relative = str(item['relative_path'])
        if relative.replace('\\', '/').casefold() in needed_paths:
            continue
        if relative not in required_sources:
            continue
        restore_prestory_manifest(package_root, (package_root / INDEX_RELATIVE).parent / 'REDACTED_3564', item)
        if needs_material_body_review(item) and (not prestory_roughcut_is_current(item, source_path=package_root / item['relative_path'])):
            needed_paths.add(str(item['relative_path']).replace('\\', '/').casefold())
    ids = {oid for oid, row in catalog.get('sources', {}).items() if str(row['source_path']).replace('\\', '/').casefold() in needed_paths}
    counts = {'actual_model_calls': 0, 'proxy_rendered': [], 'source_ids': sorted(ids)}
    if not ids:
        return (index, counts)
    scope = {'source_observations': ids}
    base = _result_from_adapted_observations(plan['adapted_observations'])
    base = _merge_incremental_material_returns([base], base=_empty_material_result(), target_scopes=[scope])
    units = []
    for unit in plan['work']['observe_missing_visuals']:
        selected = ids.intersection(unit.get('questions', {}).get('source_observations', []))
        if selected:
            child = subset_observation_work_unit(unit, selected)
            child['include_package_references'] = False
            child['actual_inputs'] = []
            for row in child.get('_object_rows', {}).values():
                row['actual_inputs'] = []
            units.append(child)
    if units:
        context = {**context, 'object_catalog': catalog, 'source_take_preparation': True}
        base, _, _, execution = _execute_material_work_units(package_root, index, context, {'fixed_pages': [], 'source_frames': [], 'roughcut_frames': [], 'reference_images': []}, units, base_result=base, object_catalog=catalog, model=model, timeout_seconds=timeout_seconds, max_parallel_semantic_batches=max_parallel_semantic_batches)
        counts['actual_model_calls'] = execution['actual_model_calls']
    index, _, _, media = _prepare_returned_take_decisions(package_root, index, base, catalog)
    counts['proxy_rendered'] = media.get('proxy_rendered', [])
    return (index, counts)

def committed_visual_projection_refresh_required(materials: dict[str, Any], *, speech_need: str='reuse_only') -> bool:
    stale_contract = int(materials.get('material_authoring_inputs', {}).get('material_compile_contract_version', 0)) < MATERIAL_COMPILE_CONTRACT_VERSION and isinstance(materials.get('material_observation_objects'), dict)
    visual_only_route_change = speech_need == 'visual_only' and isinstance(materials.get('material_observation_objects'), dict) and any((isinstance(row, dict) and row.get('source_audio_disposition') == PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION and (row.get('visual_eligibility_policy') == PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY) for row in materials.get('materials', [])))
    return stale_contract or visual_only_route_change

def refresh_observed_action_materials(package_root: Path, materials: dict, records: dict) -> dict:
    from scripts.aheng_material_inputs import combine_observed_action_candidates
    from scripts.aheng_direction import commit_materials
    projected = combine_observed_action_candidates(materials['visual_candidates'], records)
    if len(projected) == len(materials['visual_candidates']):
        return materials
    refreshed = _refresh_committed_visual_projection(package_root, materials, read_json(package_root / INDEX_RELATIVE))
    draft_path = _write_runtime(package_root, MATERIAL_DRAFT_RELATIVE, refreshed)
    commit_materials(package_root, draft_path)
    return read_json(package_root / 'REDACTED_2244')

def _refresh_committed_visual_projection(package_root: Path, materials: dict[str, Any], index: dict[str, Any], *, speech_need: str='reuse_only') -> dict[str, Any]:
    raw = {'artifact': copy.deepcopy(materials['material_observation_objects']), 'blocker': copy.deepcopy(materials.get('material_result_uncertainties', []))}
    catalog = _committed_observation_catalog(package_root, materials, index, speech_need=speech_need)
    if speech_need == 'visual_only':
        _project_visual_only_catalog(catalog)
    compiled = compile_materials(package_root, index, raw, object_catalog=catalog, attached_images=[Path(p) for p in materials['REDACTED_3636']['attached_images']])
    refreshed = copy.deepcopy(materials)
    references: dict[str, str] = {}
    for group, values in compiled['facts'].items():
        previous = refreshed['facts'].setdefault(group, [])
        for position, text in enumerate(values):
            if text not in previous:
                previous.append(text)
            old_ref = f'REDACTED_3493{group}[{position}]'
            new_ref = f'REDACTED_3493{group}[{previous.index(text)}]'
            references[old_ref] = new_ref
            linked = refreshed['fact_sources'].setdefault(new_ref, [])
            for source in compiled['fact_sources'].get(old_ref, []):
                if source not in linked:
                    linked.append(source)
    for candidate in compiled['visual_candidates']:
        for support in candidate.get('evidence_support', []):
            support['evidence_refs'] = [references[ref] for ref in support.get('evidence_refs', [])]
    refreshed['visual_candidates'] = compiled['visual_candidates']
    compiled_materials = {str(row.get('file', '')).replace('\\', '/').casefold(): row for row in compiled.get('materials', []) if isinstance(row, dict) and str(row.get('file', '')).strip()}
    for row in refreshed.get('materials', []):
        if not isinstance(row, dict):
            continue
        current = compiled_materials.get(str(row.get('file', '')).replace('\\', '/').casefold())
        if not isinstance(current, dict):
            raise MaterialAuthoringError(f"REDACTED_3776{row.get('file', '')}")
        row['selection_review'] = copy.deepcopy(current['selection_review'])
        for field in ('source_audio_disposition', 'visual_eligibility_policy'):
            if field in current:
                row[field] = str(current[field])
            else:
                row.pop(field, None)
        if 'visual_disposition' in current:
            row['visual_disposition'] = str(current['visual_disposition'])
        else:
            row.pop('visual_disposition', None)
        if _source_audio_is_discarded(str(current.get('source_audio_disposition', ''))):
            for field in ('has_human_speech', 'speech_extraction_review', 'contextual_take_review'):
                row[field] = copy.deepcopy(current[field])
    refreshed.setdefault('material_authoring_inputs', {})['material_compile_contract_version'] = MATERIAL_COMPILE_CONTRACT_VERSION
    refreshed['material_authoring_inputs']['object_identities'] = copy.deepcopy(catalog['object_identities'])
    refreshed.pop('REDACTED_1349', None)
    return refreshed

def _committed_observation_catalog(package_root: Path, materials: dict[str, Any], index: dict[str, Any], *, speech_need: str='reuse_only') -> dict[str, Any]:
    catalog = _build_visual_only_catalog(package_root, index) if speech_need == 'visual_only' else build_material_object_catalog(package_root, index)
    identities = materials.get('material_authoring_inputs', {}).get('object_identities', {})
    observations = materials['material_observation_objects']
    legacy_catalogs = None
    for group, field in (('sources', 'source_observations'), ('speech_locators', 'speech_locator_observations'), ('visual_intervals', 'visual_interval_observations')):
        restored = {}
        for oid in observations.get(field, {}):
            saved_identity = identities.get(oid)
            current = catalog[group].get(oid)
            if current and observation_identity_matches(saved_identity, _observation_object_identity(group, current)):
                restored[oid] = current
                continue
            alternatives = []
            if isinstance(saved_identity, dict):
                alternatives.append(saved_identity)
            if not isinstance(saved_identity, dict) and legacy_catalogs is None:
                path = package_root / MATERIAL_MODEL_RESULT_RELATIVE
                state = read_json(path) if path.is_file() else {}
                legacy_catalogs = [unit.get('request', {}).get('model_input', {}).get('object_catalog', {}) for unit in state.get('work_units', {}).values() if isinstance(unit, dict)]
            alternatives.extend((old[group][oid] for old in legacy_catalogs or [] if oid in old.get(group, {})))
            matches = []
            for old in alternatives:
                row = copy.deepcopy(old)
                source = catalog['sources'].get(str(row.get('source_id', '')), {})
                if group == 'sources':
                    continue
                if not source or not observation_identity_matches(identities.get(source['source_id']), _observation_object_identity('sources', source)):
                    continue
                row.update(source_bytes=source['bytes'], source_modified_ns=source['modified_ns'])
                if not (isinstance(row.get('source_start_us'), int) and isinstance(row.get('source_end_us'), int) and (0 <= row['source_start_us'] < row['source_end_us'] <= source['duration_us'])):
                    continue
                if observation_identity_matches(saved_identity, _observation_object_identity(group, row)):
                    if not any((_observation_object_identity(group, row) == _observation_object_identity(group, other) for other in matches)):
                        matches.append(row)
            if len(matches) != 1:
                raise MaterialAuthoringError(f'REDACTED_3777{oid}REDACTED_3778')
            restored[oid] = matches[0]
        catalog[group] = restored
    catalog['object_identities'] = {oid: _observation_object_identity(group, row) for group in ('sources', 'speech_locators', 'visual_intervals') for oid, row in catalog[group].items()}
    catalog['object_source_ids'] = {oid: row.get('source_id', oid) for group in ('sources', 'speech_locators', 'visual_intervals') for oid, row in catalog[group].items()}
    return catalog

def author_materials(package_root: Path, package_name: str, *, model: str | None, timeout_seconds: int, semantic_keywords: list[str], max_parallel_semantic_batches: int, revise_object_id: str | None=None, revision_note: str='', speech_need: str='auto', reobserve_visual_sources: list[str] | None=None) -> dict[str, Any]:
    package_root, package_name = resolve_package(package_root, package_name)
    formal_materials_path = package_root / 'REDACTED_1297' / 'materials.json'
    existing_index_path = package_root / INDEX_RELATIVE
    rejection_path = material_rejection_path(package_root)
    existing_materials = read_json(rejection_path) if rejection_path.is_file() else {}
    reobserve_visual_sources = _visual_reobservation_sources(existing_materials, reobserve_visual_sources)
    privacy_scope = privacy_recovery_scope(package_root, existing_materials)
    if privacy_scope:
        reobserve_visual_sources = privacy_scope['source_files']
    recover_visual_object_ids = set(privacy_scope['object_ids']) if privacy_scope else None
    if not reobserve_visual_sources and (not existing_materials.get('workflow_rejection')):
        input_objects = _pending_visual_input_objects(package_root, existing_materials)
        reobserve_visual_sources = sorted(set(input_objects.values()))
        recover_visual_object_ids = set(input_objects) if input_objects else None
    review_take_sources = _take_reobservation_sources(existing_materials)
    materials_current = committed_materials_available(package_root)
    speech_need = _resolve_material_speech_need(speech_need, materials_available=materials_current, reobserve_visual_sources=reobserve_visual_sources, review_take_sources=review_take_sources)
    operation = current_operation_for_package(package_root)
    explicit_material_work = bool(operation.get('required_material_information') or operation.get('required_proxy_object_ids')) if isinstance(operation, dict) else False
    if formal_materials_path.is_file() and existing_index_path.is_file() and (not revise_object_id) and (not reobserve_visual_sources) and (not review_take_sources) and (not explicit_material_work) and materials_current and (speech_need in {'reuse_only', 'visual_only'}):
        result = {'ok': True, 'phase': 'materials', 'status': 'committed_materials_reused_read_only', 'index': str(existing_index_path), 'output': str(formal_materials_path), 'incremental_work': {'available': True, 'schema_version': 1, 'requested_slots': [], 'speech_need': speech_need, 'materials_authoring_required': False, 'status': 'current_committed_materials_reused', 'counts': {}, 'work_counts': {}, 'reused_result_count': 0}, 'execution_counts': {'index_processes': 0, 'whisper_sources': 0, 'fun_asr_sources': 0, 'asr_calls': 0, 'material_model_calls': 0, 'deterministic_conversions': 0, 'derivative_rebuilds': 0, 'material_compiles': 0, 'material_commits': 0}}
        current = read_json(formal_materials_path)
        if committed_visual_projection_refresh_required(current, speech_need=speech_need):
            refreshed = _refresh_committed_visual_projection(package_root, current, read_json(existing_index_path), speech_need=speech_need)
            draft_path = _write_runtime(package_root, MATERIAL_DRAFT_RELATIVE, refreshed)
            _run([sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_direction.py'), 'REDACTED_2345', 'REDACTED_1549', str(package_root), 'REDACTED_1550', package_name, 'REDACTED_1552', str(draft_path)], timeout=timeout_seconds)
            result['status'] = 'committed_visual_projection_refreshed'
            result['execution_counts'].update(material_compiles=1, material_commits=1)
        return result
    index, index_reuse = ensure_index(package_root, semantic_keywords=semantic_keywords, max_parallel_semantic_batches=max_parallel_semantic_batches, timeout_seconds=timeout_seconds, speech_need=speech_need)
    saved_take_result = _saved_take_recompile(package_root, index, existing_materials)
    initial_context = build_material_context(package_root, index)
    if review_take_sources:
        initial_context['take_reobservation'] = {'source_files': review_take_sources, 'reason': copy.deepcopy(existing_materials['workflow_rejection']), 'scope': 'REDACTED_3779'}
    initial_catalog = _build_visual_only_catalog(package_root, index) if speech_need == 'visual_only' else _program_catalog_from_context(initial_context)
    initial_incremental_work = plan_incremental_material_work(package_root, [], speech_need=speech_need, index=index, catalog=initial_catalog, prepare_inputs=True, reobserve_visual_sources=reobserve_visual_sources, recover_visual_object_ids=recover_visual_object_ids, committed_materials_current=materials_current, prepared_index_current=True)
    required_proxy_sources = {str(value) for value in initial_incremental_work['work']['rebuild_media_derivatives']}
    initial_work_units = initial_incremental_work['work']['observe_missing_visuals']
    if saved_take_result is not None:
        initial_work_units = []
        required_proxy_sources = set()
    initial_observation_source_ids = {str(row.get('source_path', '')) for unit in initial_work_units for row in unit.get('sources', []) if isinstance(row, dict) and str(row.get('source_path', '')).strip()}
    required_proxy_sources.update(initial_observation_source_ids)
    index_run_metrics = index.get('run_metrics', {}) if index_reuse.get('indexer_invoked') else {}
    actual_counts = {'index_processes': 1 if index_reuse.get('indexer_invoked') else 0, 'whisper_sources': int(index_run_metrics.get('whisper_sources', 0)), 'fun_asr_sources': int(index_run_metrics.get('fun_asr_sources', 0)), 'asr_calls': int(index_run_metrics.get('whisper_sources', 0)) + int(index_run_metrics.get('fun_asr_sources', 0)), 'material_model_calls': 0, 'deterministic_conversions': 0, 'derivative_rebuilds': 0, 'material_compiles': 0, 'material_commits': 0}
    try:
        body_preparation = {'actual_model_calls': 0, 'proxy_rendered': [], 'source_ids': []}
        if saved_take_result is None:
            index, body_preparation = _prepare_material_body_starts(package_root, index, initial_context, initial_catalog, initial_incremental_work, required_proxy_sources, model=model, timeout_seconds=timeout_seconds, max_parallel_semantic_batches=max_parallel_semantic_batches)
        actual_counts['material_model_calls'] += body_preparation['actual_model_calls']
        actual_counts['derivative_rebuilds'] += len(body_preparation['proxy_rendered'])
        index, roughcut_reuse = render_prestory_roughcuts(package_root, index, required_source_ids=required_proxy_sources)
        actual_counts['derivative_rebuilds'] += len(roughcut_reuse.get('proxy_rendered', []))
        context = build_material_context(package_root, index)
        catalog = _build_visual_only_catalog(package_root, index) if speech_need == 'visual_only' else _program_catalog_from_context(context)
        incremental_work = plan_incremental_material_work(package_root, [], speech_need=speech_need, index=index, catalog=catalog, prepare_inputs=True, reobserve_visual_sources=reobserve_visual_sources, recover_visual_object_ids=recover_visual_object_ids, committed_materials_current=materials_current, prepared_index_current=True)
        work_units = incremental_work['work']['observe_missing_visuals']
        if saved_take_result is not None:
            work_units = []
        observation_source_ids = {str(row.get('source_path', '')) for unit in work_units for row in unit.get('sources', []) if isinstance(row, dict) and str(row.get('source_path', '')).strip()}
        context['object_catalog'] = catalog
        if privacy_scope:
            context['privacy_only_reobservation'] = privacy_scope
        if reobserve_visual_sources:
            context['visual_reobservation'] = {'source_files': list(reobserve_visual_sources), 'reason': existing_materials.get('workflow_rejection', {}), 'scope': 'REDACTED_3780'}
        if review_take_sources:
            context['take_reobservation'] = copy.deepcopy(initial_context['take_reobservation'])
            context['prepared_take_source_ids'] = body_preparation['source_ids']
        source_path_by_id = {str(source_id): str(row.get('source_path', '')) for source_id, row in catalog.get('sources', {}).items() if isinstance(row, dict) and str(row.get('source_path', '')).strip()}
        observation_source_samples: dict[str, list[dict[str, Any]]] = {}
        observation_source_intervals: dict[str, list[dict[str, Any]]] = {}
        for unit in work_units:
            for oid in unit.get('questions', {}).get('visual_interval_observations', []):
                interval = catalog['visual_intervals'][oid]
                path = source_path_by_id[interval['source_id']]
                observation_source_intervals.setdefault(path, []).append(interval)
            for row in unit.get('actual_inputs', []):
                if not isinstance(row, dict) or row.get('kind') != 'image':
                    continue
                source_path = source_path_by_id.get(str(row.get('source_id', '')), '')
                if source_path:
                    observation_source_samples.setdefault(source_path, []).append(row)
        image_plan = _privacy_continuous_plan(package_root, index, catalog, privacy_scope) if privacy_scope else _material_image_plan(package_root, index, source_ids=observation_source_ids, source_samples=observation_source_samples, source_intervals=observation_source_intervals, high_resolution_reobservation=bool(reobserve_visual_sources)) if work_units else {'schema_version': 2, 'fixed_pages': [], 'source_frames': [], 'roughcut_frames': [], 'reference_images': []}
        work_units = [_bind_material_proxy_inputs(unit, image_plan, catalog) for unit in work_units]
        incremental_work['work']['observe_missing_visuals'] = work_units
        index_path = package_root / INDEX_RELATIVE
        authoring_inputs = {'material_compile_contract_version': MATERIAL_COMPILE_CONTRACT_VERSION, 'material_result_contract_version': MATERIAL_RESULT_CONTRACT_VERSION, 'index': {'path': str(index_path), 'bytes': index_path.stat().st_size, 'modified_ns': index_path.stat().st_mtime_ns}, 'object_identities': copy.deepcopy(catalog.get('object_identities', {})), 'references': context['package_references'], 'model': model or 'configured_default', 'material_image_plan': image_plan}
        draft_path = package_root / MATERIAL_DRAFT_RELATIVE
        materials: dict[str, Any] | None = None
        reused_model_result = False
        execution_counts = {'planned_model_calls': incremental_work['counts']['material_model_calls'], 'actual_model_calls': 0, 'returned_model_results': 0, 'parsed_model_results': 0, 'reused_model_returns': 0, 'actual_input_text_characters': 0, 'independent_image_count': 0}
        if revise_object_id:
            revision_source = draft_path if draft_path.is_file() else package_root / 'REDACTED_1297' / 'materials.json'
            if not revision_source.is_file():
                raise MaterialAuthoringError('REDACTED_3781')
            materials = _apply_targeted_transcript_revision(read_json(revision_source), revise_object_id, revision_note, package_root=package_root)
            materials.pop('workflow_rejection', None)
            materials['material_authoring_inputs'] = authoring_inputs
            materials['materials_revision_note'] = revision_note.strip()
            _write_runtime(package_root, MATERIAL_REVISION_REQUEST_RELATIVE, {'schema_version': 1, 'object_id': revise_object_id, 'revision_note': revision_note.strip(), 'source': 'explicit_user_material_correction'})
            draft_path = _write_runtime(package_root, MATERIAL_DRAFT_RELATIVE, materials)
        else:
            base_result = _result_from_adapted_observations(incremental_work['adapted_observations'])
            if recover_visual_object_ids:
                base_result = _clear_recovered_visual_input_blockers(package_root, base_result, recover_visual_object_ids)
            if privacy_scope:
                base_result = _privacy_repair_base(package_root, existing_materials, catalog, base_result, privacy_scope)
                context['privacy_baseline'] = copy.deepcopy(base_result['artifact']['visual_interval_observations'])
            attached_images: list[Path] = []
            if saved_take_result is not None:
                raw_result = saved_take_result
                reused_model_result = True
                execution_counts['planned_model_calls'] = 0
                execution_counts['reused_model_returns'] = 1
            elif work_units:
                raw_result, attached_images, reused_model_result, execution_counts = _execute_material_work_units(package_root, index, context, image_plan, work_units, base_result=base_result, object_catalog=catalog, model=model, timeout_seconds=timeout_seconds, max_parallel_semantic_batches=max_parallel_semantic_batches)
            else:
                raw_result = _merge_incremental_material_returns([], base=base_result, target_scopes=[])
                result_catalog = _catalog_for_material_result(catalog, raw_result)
                raw_result = _validated_model_result(raw_result, build_material_result_schema(result_catalog))
                actual_counts['deterministic_conversions'] = len(incremental_work['work']['deterministic_conversion'])
            index, raw_result, result_catalog, take_media_report = _prepare_returned_take_decisions(package_root, index, raw_result, catalog)
            raw_result, excluded_visual_intervals = _remove_registered_excluded_visuals(package_root, result_catalog, raw_result)
            if excluded_visual_intervals:
                result_catalog = _catalog_for_material_result(catalog, raw_result)
            actual_counts['derivative_rebuilds'] += len(take_media_report.get('proxy_rendered', []))
            authoring_inputs['index'] = {'path': str(index_path), 'bytes': index_path.stat().st_size, 'modified_ns': index_path.stat().st_mtime_ns}
            authoring_inputs['object_identities'] = copy.deepcopy(result_catalog.get('object_identities', {}))
            actual_counts['material_model_calls'] += execution_counts['actual_model_calls']
            raw_result, privacy_images, privacy_counts, privacy_plan = _complete_sampled_privacy(package_root, index, result_catalog, context, raw_result, model=model, timeout_seconds=timeout_seconds, max_parallel_semantic_batches=max_parallel_semantic_batches)
            attached_images = list(dict.fromkeys([*attached_images, *privacy_images]))
            actual_counts['material_model_calls'] += privacy_counts['actual_model_calls']
            if privacy_plan is not None:
                authoring_inputs['material_image_plan'].update({key: privacy_plan[key] for key in ('privacy_frames', 'privacy_intervals')})
            materials = compile_materials(package_root, index, raw_result, attached_images=attached_images, object_catalog=result_catalog, result_schema=build_material_result_schema(result_catalog))
            materials = _carry_forward_explicit_transcript_revisions(package_root, materials)
            if reobserve_visual_sources and (not review_take_sources):
                materials = _preserve_speech_for_visual_reobservation(materials, existing_materials, index)
            actual_counts['material_compiles'] = 1
            materials['material_authoring_inputs'] = authoring_inputs
            materials['prestory_reuse'] = roughcut_reuse
            authoring_inputs['reused_generated_observations'] = {oid: copy.deepcopy(row['observation_provenance']) for oid, row in result_catalog.get('visual_intervals', {}).items() if row.get('observation_provenance')}
            draft_path = _write_runtime(package_root, MATERIAL_DRAFT_RELATIVE, materials)
    except Exception as exc:
        _record_gap(package_root, stage='materials', reason=str(exc))
        raise
    command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'aheng_direction.py'), 'REDACTED_2345', 'REDACTED_1549', str(package_root), 'REDACTED_1550', package_name, 'REDACTED_1552', str(draft_path)]
    try:
        _run(command, timeout=timeout_seconds)
    except Exception as exc:
        _record_gap(package_root, stage='materials', reason=str(exc))
        raise
    actual_counts['material_commits'] = 1
    try:
        from scripts.aheng_speech_events import transcription_review_items
    except ImportError:
        from aheng_speech_events import transcription_review_items
    return {'ok': True, 'phase': 'materials', 'transcription_review': transcription_review_items(package_root, materials), 'index': str(package_root / INDEX_RELATIVE), 'draft': str(draft_path), 'output': str(package_root / 'REDACTED_1297' / 'materials.json'), 'observation_capability': materials['REDACTED_3636'], 'reuse': {**index_reuse, 'prestory': roughcut_reuse, 'model_result_reused': reused_model_result}, 'incremental_work': summarize_incremental_material_work(incremental_work), 'execution_counts': actual_counts, 'work_unit_execution': execution_counts}

def register_generated_visual(package_root: Path, package_name: str, *, source_file: str, slot: str, operation_id: str, source_start_us: int, source_end_us: int, target_text: str, user_quote: str, usage: str='emotional_completion_broll_only', dry_run: bool=False) -> dict[str, Any]:
    package_root, package_name = resolve_package(package_root, package_name)
    operation = current_operation_for_package(package_root)
    initial_cloud = operation.get('kind') == 'cloud_cut_tts' and operation.get('visual_layout') == 'single_track' and (operation.get('scope_slots') == [slot]) and (operation.get('target_slot') == slot)
    initial_full = operation.get('kind') == 'full_production'
    if operation.get('operation_id') != operation_id or (operation.get('kind') not in {'visual', 'story', 'copy'} and (not (initial_cloud or initial_full))) or slot not in operation.get('scope_slots', []):
        raise MaterialAuthoringError('REDACTED_3782')
    source = (package_root / source_file).resolve()
    enhanced = (package_root / 'REDACTED_3783').resolve()
    if not source.is_relative_to(enhanced) or not enhanced.is_relative_to(package_root):
        raise MaterialAuthoringError('REDACTED_3784')
    if initial_cloud or initial_full:
        try:
            from scripts.aheng_stage_contracts import assert_current_stage
        except ImportError:
            from aheng_stage_contracts import assert_current_stage
        if (package_root / 'REDACTED_2897' / f'{slot}REDACTED_454').exists():
            raise MaterialAuthoringError('REDACTED_3785')
        document = assert_current_stage(package_root, 'copy', slot)
    else:
        document = read_json(package_root / 'REDACTED_1325' / f'{slot}_copy.json')
    if initial_cloud:
        try:
            from scripts.aheng_stage_contracts import locked_script_source
            from scripts.content_package_gate import locked_cloud_script_source
        except ImportError:
            from aheng_stage_contracts import locked_script_source
            from content_package_gate import locked_cloud_script_source
        copy_path = package_root / 'REDACTED_1325' / f'{slot}_copy.json'
        current_identity = {'path': str(copy_path.resolve()), 'bytes': copy_path.stat().st_size, 'modified_ns': copy_path.stat().st_mtime_ns}
        locked_source = locked_cloud_script_source(operation)
        if operation.get('locked_copy_identity') != current_identity or (locked_source is not None and locked_script_source(document) != locked_source):
            raise MaterialAuthoringError('REDACTED_3786')
    text = ''.join((str(beat.get('text', '')) for beat in document.get('beats', [])))
    target = normalized_visual_text(target_text)
    if not target or normalized_visual_text(text).count(target) != 1:
        raise MaterialAuthoringError('REDACTED_3787')
    metadata = inspect_media_metadata(source)
    row = {'origin': 'user_approved_generated_visual', 'usage': usage, 'package_root': str(package_root), 'package_name': package_name, 'operation_id': operation_id, 'slot': slot, 'relative_path': source.relative_to(package_root).as_posix(), 'bytes': source.stat().st_size, 'modified_ns': source.stat().st_mtime_ns, 'duration_us': metadata['duration_us'], 'has_audio': metadata['has_audio'], 'source_start_us': source_start_us, 'source_end_us': source_end_us, 'target_text': target_text, 'user_quote': user_quote}
    validate_generated_visual_approval(package_root, row)
    material_path = package_root / 'REDACTED_1297' / 'materials.json'
    materials = read_json(material_path)
    approvals = approved_generated_visuals(package_root, materials)
    same_file = lambda item: item['relative_path'].replace('\\', '/').casefold() == row['relative_path'].casefold()
    if any((same_file(item) and item['slot'] != slot for item in approvals)):
        raise MaterialAuthoringError('REDACTED_3788')
    updated = list(approvals)
    replacement = next((index for index, item in enumerate(updated) if same_file(item) and (item['source_start_us'], item['source_end_us']) == (source_start_us, source_end_us)), None)
    if replacement is None:
        updated.append(row)
    else:
        updated[replacement] = row
    try:
        approved_generated_visuals(package_root, {'approved_generated_visuals': updated})
    except ValueError as exc:
        raise MaterialAuthoringError(str(exc)) from exc
    if current_operation_for_package(package_root).get('operation_id') != operation_id:
        raise MaterialAuthoringError('REDACTED_3789')
    validate_generated_visual_approval(package_root, row)
    if dry_run:
        return {'ok': True, 'dry_run': True, 'registration_only': False, 'approval': row, 'model_calls': 0, 'writes': 0}
    if row in approvals:
        return {'ok': True, 'registration_only': True, 'reused': True, 'approval': row, 'resume_from': 'materials', 'model_calls': 0}
    materials['approved_generated_visuals'] = updated
    try:
        from scripts.aheng_stage_contracts import reject_stage, has_execution_rejection_target
    except ImportError:
        from aheng_stage_contracts import reject_stage, has_execution_rejection_target
    if has_execution_rejection_target(package_root, slot):
        reject_stage(package_root, 'execution', [slot], reason='REDACTED_3790', source=user_quote)
    write_json_batch({material_path: materials}, allowed_root=package_root)
    return {'ok': True, 'registration_only': True, 'approval': row, 'resume_from': 'materials', 'model_calls': 0}

def register_source_visual_only(package_root: Path, *, source_files: list[str], user_quote: str, operation_id: str) -> dict[str, Any]:
    operation = current_operation_for_package(package_root)
    if not operation_id or operation.get('operation_id') != operation_id:
        raise MaterialAuthoringError('REDACTED_3791')
    if not source_files or not user_quote.strip():
        raise MaterialAuthoringError('REDACTED_3792')
    index_path = package_root / INDEX_RELATIVE
    index = read_json(index_path)
    by_path = {str(row.get('relative_path', '')).replace('\\', '/').casefold(): row for row in index.get('materials', []) if isinstance(row, dict)}
    targets = list(dict.fromkeys((str(value).replace('\\', '/') for value in source_files)))
    for relative in targets:
        item = by_path.get(relative.casefold())
        source = (package_root / relative).resolve()
        if item is None or not source.is_relative_to(package_root.resolve()) or (not source.is_file()):
            raise MaterialAuthoringError(f'REDACTED_3793{relative}')
        stat = source.stat()
        if stat.st_size != item.get('bytes') or stat.st_mtime_ns != item.get('modified_ns'):
            raise MaterialAuthoringError(f'REDACTED_3794{relative}')
        review = bind_contextual_take_review(item, item.get('contextual_take_review'))
        if not isinstance(review, dict) or not review.get('takes'):
            raise MaterialAuthoringError(f'REDACTED_3795{relative}')
        visual_only = copy.deepcopy(review)
        for take in visual_only['takes']:
            take['status'] = 'unusable'
            take['body_character_start'] = None
        visual_only['visual_disposition'] = 'usable'
        item['contextual_take_review'] = bind_contextual_take_review(item, visual_only)
        item['user_take_status_decision'] = {'take_status': 'visual_only', 'operation_id': operation_id, 'user_quote': user_quote.strip(), 'source_identity': {'relative_path': str(item['relative_path']), 'bytes': int(item['bytes']), 'modified_ns': int(item['modified_ns'])}}
    index, media_report = render_prestory_roughcuts(package_root, index, required_source_ids=set(targets))
    _write_runtime(package_root, INDEX_RELATIVE, index)
    try:
        from scripts.aheng_stage_contracts import reject_stage
    except ImportError:
        from aheng_stage_contracts import reject_stage
    reject_stage(package_root, 'materials', ['A'], reason='REDACTED_3796', source=user_quote, visual_source_files=targets, operation_id=operation_id)
    return {'ok': True, 'registration_only': True, 'take_status': 'visual_only', 'sources': targets, 'operation_id': operation_id, 'resume_from': 'materials', 'model_calls': 0, 'prestory': media_report}

def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='REDACTED_3797')
    parser.add_argument('command', choices=('author', 'context', 'REDACTED_3798', 'REDACTED_3799', 'REDACTED_3800', 'REDACTED_3801', 'REDACTED_3802'))
    parser.add_argument('REDACTED_1551')
    parser.add_argument('REDACTED_3803')
    parser.add_argument('REDACTED_3804', type=int)
    parser.add_argument('REDACTED_3805', type=int)
    parser.add_argument('REDACTED_3806', default='')
    parser.add_argument('REDACTED_3807', choices=('emotional_completion_broll_only', 'user_authorized_reference_montage'), default='emotional_completion_broll_only', help='REDACTED_3808')
    parser.add_argument('REDACTED_1549', required=True)
    parser.add_argument('REDACTED_1550')
    parser.add_argument('REDACTED_3809', action='append', default=[], help='REDACTED_3810')
    parser.add_argument('REDACTED_1901', default='', help='REDACTED_3811')
    parser.add_argument('REDACTED_3812', action='store_true', help='REDACTED_3813')
    parser.add_argument('REDACTED_3814', action='store_true', help='REDACTED_3815')
    parser.add_argument('REDACTED_1554')
    parser.add_argument('REDACTED_1555', type=int, default=1200)
    parser.add_argument('REDACTED_3573', action='append', default=[])
    parser.add_argument('REDACTED_3570', type=int, default=0)
    parser.add_argument('REDACTED_3572', choices=('auto', 'full_dialogue', 'fact_source', 'reuse_only', 'visual_only'), default='auto')
    parser.add_argument('REDACTED_3816')
    parser.add_argument('REDACTED_3817', action='append', default=[], help='REDACTED_3818')
    parser.add_argument('REDACTED_3819', default='', help='REDACTED_3820')
    return parser

def main(argv: list[str] | None=None) -> int:
    args = _parser().parse_args(argv)
    if args.user_confirmed_discard and args.command != 'REDACTED_3801':
        raise MaterialAuthoringError('REDACTED_3821')
    if args.dry_run and args.command not in {'REDACTED_3801', 'REDACTED_3802', 'REDACTED_3800'}:
        raise MaterialAuthoringError('REDACTED_3822')
    package_root, package_name = resolve_package(args.package_root, args.package_name)
    if args.command == 'context':
        index_path = package_root / INDEX_RELATIVE
        if not index_path.is_file():
            raise MaterialAuthoringError('REDACTED_3823')
        result = build_material_context(package_root, read_json(index_path))
    elif args.command == 'REDACTED_3802':
        if len(args.source_file) != 1:
            raise MaterialAuthoringError('REDACTED_3824')
        with package_operation_lease(package_name, 'REDACTED_3825'):
            result = register_generated_visual(package_root, package_name, source_file=args.source_file[0], slot=args.slot, operation_id=args.operation_id, source_start_us=args.source_start_us, source_end_us=args.source_end_us, target_text=args.target_text, user_quote=args.user_quote, usage=args.generated_visual_usage, dry_run=args.dry_run)
    elif args.command == 'REDACTED_3800':
        with package_operation_lease(package_name, 'REDACTED_3826'):
            result = register_source_start_retention(package_root, source_files=args.source_file, user_quote=args.user_quote, operation_id=args.operation_id or '', dry_run=args.dry_run)
    elif args.command == 'REDACTED_3799':
        with package_operation_lease(package_name, 'REDACTED_3827'):
            result = register_source_visual_only(package_root, source_files=args.source_file, user_quote=args.user_quote, operation_id=args.operation_id or '')
    elif args.command == 'REDACTED_3798':
        if not args.user_quote.strip():
            raise MaterialAuthoringError('REDACTED_3828')
        try:
            from scripts.aheng_stage_contracts import reject_stage
        except ImportError:
            from aheng_stage_contracts import reject_stage
        with package_operation_lease(package_name, 'REDACTED_3829'):
            current_index = read_json(package_root / INDEX_RELATIVE)
            targets = list(dict.fromkeys(args.source_file or [str(row['relative_path']) for row in current_index.get('materials', []) if str(row.get('semantic_transcription_review', {}).get('transcript', '')).strip()]))
            if not targets:
                raise MaterialAuthoringError('REDACTED_3830')
            reject_stage(package_root, 'materials', ['A'], reason='REDACTED_3831', source=args.user_quote, take_source_files=targets, operation_id=str(current_operation_for_package(package_root).get('operation_id', '')))
            result = {'ok': True, 'registration_only': True, 'source_count': len(targets), 'resume_from': 'materials', 'model_calls': 0, 'asr_calls': 0}
    elif args.command == 'REDACTED_3801':
        with package_operation_lease(package_name, 'REDACTED_3832'):
            result = delete_confirmed_sources(package_root, source_files=args.source_file, user_quote=args.user_quote, user_confirmed_discard=args.user_confirmed_discard, dry_run=args.dry_run)
    else:
        with package_operation_lease(package_name, 'materials'):
            result = author_materials(package_root, package_name, model=args.model, timeout_seconds=args.timeout_seconds, semantic_keywords=args.semantic_keyword, max_parallel_semantic_batches=args.max_parallel_semantic_batches, revise_object_id=args.revise_object_id, revision_note=args.revision_note, speech_need=args.speech_need, reobserve_visual_sources=args.reobserve_visual_source)
    if args.reobserve_visual_source:
        result = {key: result.get(key) for key in ('ok', 'phase', 'output', 'execution_counts', 'work_unit_execution')}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (MaterialAuthoringError, MaterialSourceError, model_authoring.AuthoringError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(str(exc)) from exc
