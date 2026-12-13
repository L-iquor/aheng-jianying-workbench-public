from __future__ import annotations
import argparse
import copy
import json
import os
import re
import subprocess
import sys
import threading
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any
try:
    from scripts.aheng_material_inputs import VIDEO_EXTENSIONS, indexed_video_duration_us, indexed_audio_range_us, package_input_paths, approved_generated_visuals, validate_generated_candidate_bindings
    from scripts.visual_framing import food_region, display_source_dimensions
    from scripts.aheng_time import seconds_to_us, time_base_units_to_us
    from scripts.aheng_speech_events import event_semantic_binding, resolve_segment_text, material_speech_source_range
    from scripts.aheng_prestory_roughcut import ABORTED_TAKE_VISUAL_POLICY, CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS, PRESTORY_ROUGHCUT_SCHEMA_VERSION, PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION, PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY, confirmed_take_end, speech_preparation_receipt, PrestoryRoughcutError
    from scripts.aheng_stage_contracts import assert_current_stage
    from scripts.material_result_contract import VISUAL_ROLES, material_contract_projection
    from scripts.visual_diversity import carrier_only_visual_indices
except ImportError:
    from aheng_material_inputs import VIDEO_EXTENSIONS, indexed_video_duration_us, indexed_audio_range_us, package_input_paths, approved_generated_visuals, validate_generated_candidate_bindings
    from visual_framing import food_region, display_source_dimensions
    from aheng_time import seconds_to_us, time_base_units_to_us
    from aheng_speech_events import event_semantic_binding, resolve_segment_text, material_speech_source_range
    from aheng_prestory_roughcut import ABORTED_TAKE_VISUAL_POLICY, CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS, PRESTORY_ROUGHCUT_SCHEMA_VERSION, PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION, PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY, confirmed_take_end, speech_preparation_receipt, PrestoryRoughcutError
    from aheng_stage_contracts import assert_current_stage
    from material_result_contract import VISUAL_ROLES, material_contract_projection
    from visual_diversity import carrier_only_visual_indices
VISUAL_ONLY_STANDARD_POLICY = 'standard_material_observation'
VALID_DIRECTION_ONLY_VISUAL_DISPOSITIONS = {'discard_zero_audio_zero_visual', 'silent_food_or_preparation_candidates_only', 'no_eligible_food_or_preparation_visual', VISUAL_ONLY_STANDARD_POLICY}

class MaterialSourceError(RuntimeError):
    pass
FACT_GROUPS = ('offer', 'products', 'proofs', 'convenience', 'location', 'audience')
VISUAL_USABILITY = {'primary', 'supporting', 'transition', 'reject'}
PRIVACY_RESULTS = {'clear', 'mosaic_required'}
VISUAL_REVIEW_METHODS = {'full_visual_review', 'sampled_frame_model_review'}
STORE_IDENTITY_EVIDENCE_TYPES = {'storefront_sign', 'interior_store_sign', 'merchant_name_board'}
AUDIO_BOUNDARY_ACTIONS = {'none', 'trimmed_dead_air', 'kept_natural_breath'}
AUDIO_DISFLUENCY_RESULTS = {'none_found', 'removed'}
SPEECH_ROLES = {'host_delivery', 'merchant_answer', 'customer_dialogue', 'story_dialogue', 'production_direction', 'ambient_speech', 'failed_take'}
STORY_SPEECH_ROLES = {'host_delivery', 'merchant_answer', 'customer_dialogue', 'story_dialogue'}
VOICE_POLICY_MODES = {'adaptive_three_route', 'assisted_original_required', 'reviewed_original_allowed'}

def validate_store_identity_review(candidate: dict[str, Any], owner: str) -> dict[str, Any]:
    review = candidate.get('store_identity_review')
    if not isinstance(review, dict):
        raise MaterialSourceError(f'{owner}REDACTED_9974')
    method = str(review.get('review_method', 'full_visual_review')).strip()
    complete = review.get('reviewed_full_interval_at_100_percent')
    if method not in VISUAL_REVIEW_METHODS:
        raise MaterialSourceError(f'{owner}REDACTED_9975')
    if method == 'full_visual_review' and complete is not True:
        raise MaterialSourceError(f'{owner}REDACTED_9976')
    if method == 'sampled_frame_model_review' and (complete is not False or not str(review.get('coverage_limitations', '')).strip()):
        raise MaterialSourceError(f'{owner}REDACTED_9977')
    if str(review.get('evidence_type', '')).strip() not in STORE_IDENTITY_EVIDENCE_TYPES:
        raise MaterialSourceError(f'{owner}REDACTED_9978')
    if review.get('visible_name_observed') is False or not str(review.get('visible_store_name', '')).strip():
        raise MaterialSourceError(f'{owner}REDACTED_9979')
    if not str(review.get('finding', '')).strip():
        raise MaterialSourceError(f'{owner}REDACTED_9980')
    return review

def has_observed_store_identity(candidate: dict[str, Any]) -> bool:
    try:
        validate_store_identity_review(candidate, str(candidate.get('candidate_id', 'REDACTED_9981')))
    except MaterialSourceError:
        return False
    return True

def observed_store_name_text(candidate: dict[str, Any]) -> dict[str, Any] | None:
    try:
        review = validate_store_identity_review(candidate, str(candidate.get('candidate_id', 'REDACTED_9981')))
    except MaterialSourceError:
        return None
    text = str(review['visible_store_name']).strip()
    unreadable = 'REDACTED_9982'
    annotations = [re.escape(left) + '[^' + re.escape(right) + ']*' + unreadable + '[^' + re.escape(right) + ']*' + re.escape(right) for left, right in (('[', ']'), ('REDACTED_515', 'REDACTED_516'), ('REDACTED_9983', 'REDACTED_9984'), ('REDACTED_193', 'REDACTED_194'), ('(', ')'))]
    if re.match('REDACTED_9985', text):
        return {'name': '', 'fragments': [], 'visible_text': text}
    pieces = re.split('REDACTED_9986' + 'REDACTED_401'.join(annotations) + ')', text)
    return {'name': text if len(pieces) == 1 else '', 'fragments': [piece.strip() for piece in pieces if piece.strip()], 'visible_text': text}

def observed_store_identity_anchor(candidate: dict[str, Any]) -> str | None:
    try:
        review = validate_store_identity_review(candidate, str(candidate.get('candidate_id', 'REDACTED_9981')))
    except MaterialSourceError:
        return None
    evidence_type = str(review['evidence_type'])
    return 'storefront' if evidence_type == 'storefront_sign' else evidence_type

def privacy_region_source_range(region: dict[str, Any], source_start_us: int, source_end_us: int) -> tuple[int, int]:
    present = ('start_us' in region, 'end_us' in region)
    if not any(present):
        return (source_start_us, source_end_us)
    start, end = (region.get('start_us'), region.get('end_us'))
    if not all(present) or isinstance(start, bool) or isinstance(end, bool) or (not isinstance(start, int)) or (not isinstance(end, int)) or (not source_start_us <= start < end <= source_end_us):
        raise MaterialSourceError('REDACTED_9987')
    if end - start == 1 and (not region.get('frame_id')):
        raise MaterialSourceError('REDACTED_9988')
    return (start, end)

def requires_storefront_contact_review(candidate: dict[str, Any]) -> bool:
    if (candidate.get('privacy_review') or {}).get('contact_result') == 'mosaic_required':
        return True
    identity = candidate.get('store_identity_review')
    if not isinstance(identity, dict):
        identity = candidate.get('store_identity')
    if isinstance(identity, dict) and str(identity.get('evidence_type', '')).strip() == 'storefront_sign':
        return True
    values = [candidate.get('subject_type'), candidate.get('identity_anchor'), candidate.get('visual_statement'), candidate.get('visible_evidence'), *candidate.get('proof_tags', [])]
    text = ' '.join((str(value).strip().casefold() for value in values if str(value).strip()))
    return any((term in text for term in ('storefront', 'REDACTED_4782', 'REDACTED_9989', 'REDACTED_9990')))
ASSISTED_SPEECH_GUARD_US = 250000
ASSISTED_INDEX_TIME_TOLERANCE_US = 2000
SPEECH_STORY_CONTRACT_VERSION = 4
SPEAKER_GENDERS = {'male', 'female', 'unknown'}
ASSISTED_REJECTION_REASON_CODES = {'duplicate_take', 'incomplete_take', 'user_listening_rejected'}
GENERIC_PRODUCT_LABELS = frozenset({'REDACTED_4721', 'REDACTED_4718', 'REDACTED_104', 'REDACTED_8914', 'REDACTED_133', 'REDACTED_4709', 'REDACTED_101', 'REDACTED_4715', 'REDACTED_97', 'REDACTED_8912'})

def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise MaterialSourceError(f'REDACTED_9991{path}: {exc}') from exc
    if not isinstance(value, dict):
        raise MaterialSourceError('REDACTED_9992')
    return value

def _inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False
MATERIAL_VALIDATION_CACHE_VERSION = 9
MATERIAL_VALIDATION_CACHE_DIRECTORY = 'REDACTED_9993'
_MATERIAL_VALIDATION_MEMORY_CACHE: dict[str, dict[str, Any]] = {}
_MATERIAL_CONSUMPTION_VIEW_CACHE: dict[str, dict[str, Any]] = {}
_MATERIAL_VALIDATION_CACHE_LOCK = threading.RLock()
_MATERIAL_VALIDATION_STATS = {'calls': 0, 'memory_hits': 0, 'persistent_hits': 0, 'full_validations': 0, 'media_probes': 0, 'indexed_media_reuses': 0, 'cache_write_errors': 0}

def material_validation_cache_stats() -> dict[str, int]:
    with _MATERIAL_VALIDATION_CACHE_LOCK:
        return dict(_MATERIAL_VALIDATION_STATS)

def clear_material_validation_memory_cache() -> None:
    with _MATERIAL_VALIDATION_CACHE_LOCK:
        _MATERIAL_VALIDATION_MEMORY_CACHE.clear()
        _MATERIAL_CONSUMPTION_VIEW_CACHE.clear()
        for key in _MATERIAL_VALIDATION_STATS:
            _MATERIAL_VALIDATION_STATS[key] = 0

def material_consumption_view(package_root: Path, *, source_data: dict[str, Any] | None=None, index_data: dict[str, Any] | None=None) -> dict[str, Any]:
    package_root = package_root.expanduser().resolve()
    materials_path = package_root / 'REDACTED_1297' / 'materials.json'
    index_path = package_root / 'REDACTED_1301' / 'REDACTED_1954' / 'material_index.json'
    cache_key = 'REDACTED'
    if source_data is None and materials_path.is_file():
        material_stat = materials_path.stat()
        index_identity: tuple[int, int] | None = None
        if index_path.is_file():
            index_stat = index_path.stat()
            index_identity = (index_stat.st_size, index_stat.st_mtime_ns)
        cache_key = json.dumps({'root': str(package_root), 'materials': (material_stat.st_size, material_stat.st_mtime_ns), 'index': index_identity}, ensure_ascii=False, sort_keys=True)
        with _MATERIAL_VALIDATION_CACHE_LOCK:
            cached = _MATERIAL_CONSUMPTION_VIEW_CACHE.get(cache_key)
            if cached is not None:
                return copy.deepcopy(cached)
        source_data = _read_json(materials_path)
    if source_data is None:
        return {}
    if index_data is None and index_path.is_file():
        index_data = _read_json(index_path)
    result = material_contract_projection(source_data, index_data=index_data)
    if cache_key:
        with _MATERIAL_VALIDATION_CACHE_LOCK:
            _MATERIAL_CONSUMPTION_VIEW_CACHE[cache_key] = copy.deepcopy(result)
    return result

def _package_source_snapshot(package_root: Path, source_path: Path) -> tuple[dict[str, Any], dict[str, Path]]:
    source_stat = source_path.stat()
    source_files: list[dict[str, Any]] = []
    actual_videos: dict[str, Path] = {}
    approved_paths = [package_root / row['relative_path'] for row in approved_generated_visuals(package_root)]
    for path in sorted(set(package_input_paths(package_root)) | set(approved_paths)):
        relative = path.relative_to(package_root).as_posix()
        stat = path.stat()
        source_files.append({'path': relative, 'name': path.name, 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns})
        if path.suffix.casefold() in VIDEO_EXTENSIONS:
            actual_videos[relative.casefold()] = path.resolve()
    source_files.sort(key=lambda item: str(item['path']).casefold())
    snapshot = {'cache_version': MATERIAL_VALIDATION_CACHE_VERSION, 'catalog': {'path': source_path.relative_to(package_root).as_posix(), 'name': source_path.name, 'bytes': source_stat.st_size, 'modified_ns': source_stat.st_mtime_ns}, 'source_file_count': len(source_files), 'source_files': source_files}
    material_index = package_root / 'REDACTED_1301' / 'REDACTED_1954' / 'material_index.json'
    if material_index.is_file():
        stat = material_index.stat()
        snapshot['material_index'] = {'path': material_index.relative_to(package_root).as_posix(), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
        roughcut_root = material_index.parent / 'REDACTED_3564'
        if roughcut_root.is_dir():
            snapshot['prestory_roughcuts'] = [{'path': path.relative_to(package_root).as_posix(), 'bytes': path.stat().st_size, 'modified_ns': path.stat().st_mtime_ns} for path in sorted(roughcut_root.glob('*'), key=lambda item: item.name.casefold()) if path.is_file()]
    return (snapshot, actual_videos)

def _validation_cache_key(snapshot: dict[str, Any]) -> str:
    stable = {key: value for key, value in snapshot.items() if key != 'validator_modified_ns'}
    return json.dumps(stable, ensure_ascii=False, sort_keys=True, separators=(',', ':'))

def _persistent_validation_cache_path(package_root: Path) -> Path:
    return package_root / MATERIAL_VALIDATION_CACHE_DIRECTORY / 'material_source_validation_v1.json'

def _read_persistent_validation_cache(package_root: Path, snapshot: dict[str, Any]) -> dict[str, Any] | None:
    cache_path = _persistent_validation_cache_path(package_root)
    if not cache_path.is_file():
        return None
    try:
        value = json.loads(cache_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(value, dict):
        return None
    receipt = value.get('REDACTED_1527')
    saved_snapshot = value.get('snapshot')
    if not isinstance(saved_snapshot, dict) or _validation_cache_key(saved_snapshot) != _validation_cache_key(snapshot) or (not isinstance(receipt, dict)):
        return None
    if receipt.get('passed') is not True:
        return None
    return receipt

def _write_persistent_validation_cache(package_root: Path, snapshot: dict[str, Any], receipt: dict[str, Any]) -> None:
    cache_path = _persistent_validation_cache_path(package_root)
    temporary = cache_path.with_name(f'.{cache_path.name}.{os.getpid()}.{threading.get_ident()}REDACTED_927')
    payload = {'cache_version': MATERIAL_VALIDATION_CACHE_VERSION, 'snapshot': snapshot, 'REDACTED_1527': receipt}
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        temporary.replace(cache_path)
    except OSError:
        with _MATERIAL_VALIDATION_CACHE_LOCK:
            _MATERIAL_VALIDATION_STATS['cache_write_errors'] += 1
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass

def _source_id(item: dict[str, Any]) -> str:
    return str(item.get('file') or item.get('path') or '').strip().replace('\\', '/')

def _string_list(value: Any, label: str, *, allow_empty: bool=False) -> list[str]:
    if not isinstance(value, list):
        raise MaterialSourceError(f'{label}REDACTED_9994')
    cleaned = [str(item).strip() for item in value]
    if any((not item for item in cleaned)) or len(cleaned) != len(set(cleaned)):
        raise MaterialSourceError(f'{label}REDACTED_9995')
    if not allow_empty and (not cleaned):
        raise MaterialSourceError(f'{label}REDACTED_4418')
    return cleaned

def visual_candidate_map(source_data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    result = {str(item.get('candidate_id', '')).strip(): item for item in source_data.get('visual_candidates', []) if isinstance(item, dict) and str(item.get('candidate_id', '')).strip()}
    try:
        from scripts.material_result_contract import reference_image_visual_candidates
    except ImportError:
        from material_result_contract import reference_image_visual_candidates
    for item in reference_image_visual_candidates(source_data):
        result.setdefault(str(item['candidate_id']), item)
    return result

def visual_evidence_support_map(candidate: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(item.get('support_id', '')).strip(): item for item in candidate.get('evidence_support', []) if isinstance(item, dict) and str(item.get('support_id', '')).strip()}

def validate_voice_policy(value: Any) -> dict[str, Any]:
    if value is None:
        return {'mode': 'reviewed_original_allowed', 'source_audio_disposition': 'reviewed_ranges_only', 'asr_policy': 'locate_only', 'speech_fact_policy': 'reviewed_verbatim_only', 'legacy_default': True}
    if not isinstance(value, dict):
        raise MaterialSourceError('REDACTED_9996')
    mode = str(value.get('mode', '')).strip()
    if mode not in VOICE_POLICY_MODES:
        raise MaterialSourceError(f'REDACTED_9997{sorted(VOICE_POLICY_MODES)}')
    if mode == 'adaptive_three_route':
        expected = {'source_audio_disposition': 'reviewed_source_ranges_then_route', 'asr_policy': 'locate_with_vad_guards_only', 'speech_fact_policy': 'provisional_text_not_fact'}
    elif mode == 'assisted_original_required':
        expected = {'source_audio_disposition': 'guarded_original_ranges_plus_tts', 'asr_policy': 'locate_with_vad_guards_only', 'speech_fact_policy': 'provisional_text_not_fact'}
    else:
        expected = {'source_audio_disposition': 'reviewed_ranges_only', 'asr_policy': 'locate_only', 'speech_fact_policy': 'reviewed_verbatim_only'}
    for field, required in expected.items():
        if str(value.get(field, '')).strip() != required:
            raise MaterialSourceError(f'REDACTED_9998{field}REDACTED_2775{mode}REDACTED_9999{required}')
    return {'mode': mode, **expected}

def validate_audio_edit_review(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise MaterialSourceError(f'{label}REDACTED_10000')
    if value.get('reviewed_at_normal_speed') is not True:
        raise MaterialSourceError(f'{label}REDACTED_10001')
    if value.get('spoken_content_complete') is not True:
        raise MaterialSourceError(f'{label}REDACTED_10002')
    if not str(value.get('keep_reason', '')).strip():
        raise MaterialSourceError(f'{label}REDACTED_10003')
    for boundary_name, word_field, phoneme_field in (('start_boundary', 'first_audible_words', 'initial_phoneme_complete'), ('end_boundary', 'last_audible_words', 'final_phoneme_complete')):
        boundary = value.get(boundary_name)
        if not isinstance(boundary, dict):
            raise MaterialSourceError(f'{label}.{boundary_name}REDACTED_5697')
        if not str(boundary.get(word_field, '')).strip():
            raise MaterialSourceError(f'{label}.{boundary_name}.{word_field}REDACTED_10004')
        if boundary.get(phoneme_field) is not True:
            raise MaterialSourceError(f'{label}.{boundary_name}REDACTED_10005')
        action = str(boundary.get('non_speech_action', '')).strip()
        if action not in AUDIO_BOUNDARY_ACTIONS:
            raise MaterialSourceError(f'{label}.{boundary_name}REDACTED_10006')
        if not str(boundary.get('listening_note', '')).strip():
            raise MaterialSourceError(f'{label}.{boundary_name}REDACTED_10007')
    pauses = value.get('internal_pauses')
    if not isinstance(pauses, dict):
        raise MaterialSourceError(f'{label}REDACTED_10008')
    if pauses.get('natural_breaths_preserved') is not True:
        raise MaterialSourceError(f'{label}REDACTED_10009')
    if not isinstance(pauses.get('empty_or_failed_take_removed'), bool):
        raise MaterialSourceError(f'{label}REDACTED_10010')
    if not str(pauses.get('listening_note', '')).strip():
        raise MaterialSourceError(f'{label}REDACTED_10011')
    disfluency_result = str(value.get('disfluency_result', '')).strip()
    if disfluency_result not in AUDIO_DISFLUENCY_RESULTS:
        raise MaterialSourceError(f'{label}REDACTED_10012')
    retained_ranges = value.get('retained_ranges')
    if not isinstance(retained_ranges, list) or not retained_ranges:
        raise MaterialSourceError(f'{label}REDACTED_10013')
    previous_end = -1
    for index, item in enumerate(retained_ranges):
        item_label = f'{label}REDACTED_10014{index}]'
        if not isinstance(item, dict):
            raise MaterialSourceError(f'{item_label}REDACTED_5697')
        start = item.get('source_start_us')
        end = item.get('source_end_us')
        if isinstance(start, bool) or isinstance(end, bool) or (not isinstance(start, int)) or (not isinstance(end, int)) or (start < 0) or (end <= start):
            raise MaterialSourceError(f'{item_label}REDACTED_10015')
        if start < previous_end:
            raise MaterialSourceError(f'{item_label}REDACTED_10016')
        if not str(item.get('heard_text', '')).strip():
            raise MaterialSourceError(f'{item_label}REDACTED_10017')
        previous_end = end
    removed_ranges = value.get('removed_ranges')
    if not isinstance(removed_ranges, list):
        raise MaterialSourceError(f'{label}REDACTED_10018')
    for index, item in enumerate(removed_ranges):
        item_label = f'{label}REDACTED_10019{index}]'
        if not isinstance(item, dict):
            raise MaterialSourceError(f'{item_label}REDACTED_5697')
        start = item.get('source_start_us')
        end = item.get('source_end_us')
        if isinstance(start, bool) or isinstance(end, bool) or (not isinstance(start, int)) or (not isinstance(end, int)) or (start < 0) or (end <= start):
            raise MaterialSourceError(f'{item_label}REDACTED_10015')
        if not str(item.get('reason', '')).strip():
            raise MaterialSourceError(f'{item_label}REDACTED_10020')
        if any((start < int(retained['source_end_us']) and end > int(retained['source_start_us']) for retained in retained_ranges)):
            raise MaterialSourceError(f'{item_label}REDACTED_10021')
    if disfluency_result == 'removed' and (not removed_ranges):
        raise MaterialSourceError(f'{label}REDACTED_10022')
    if disfluency_result == 'none_found' and removed_ranges:
        raise MaterialSourceError(f'{label}REDACTED_10023')
    return value

def validate_speech_extraction_review(value: Any, label: str, *, duration_us: int, has_human_speech: bool, require_speaker_visual_identity: bool=False) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise MaterialSourceError(f'{label}REDACTED_10024')
    if value.get('reviewed_at_normal_speed') is not True:
        raise MaterialSourceError(f'{label}REDACTED_10025')
    if value.get('extraction_complete') is not True:
        raise MaterialSourceError(f'{label}REDACTED_10026')
    segments = value.get('segments')
    if not isinstance(segments, list):
        raise MaterialSourceError(f'{label}REDACTED_10027')
    if has_human_speech and (not segments):
        raise MaterialSourceError(f'{label}REDACTED_10028')
    if not has_human_speech and segments:
        raise MaterialSourceError(f'{label}REDACTED_10029')
    seen: set[str] = set()
    previous_end = -1
    for index, segment in enumerate(segments):
        segment_label = f'{label}REDACTED_10030{index}]'
        if not isinstance(segment, dict):
            raise MaterialSourceError(f'{segment_label}REDACTED_5697')
        segment_id = str(segment.get('speech_segment_id', '')).strip()
        if not segment_id or segment_id in seen:
            raise MaterialSourceError(f'{segment_label}REDACTED_10031')
        seen.add(segment_id)
        start = segment.get('source_start_us')
        end = segment.get('source_end_us')
        if isinstance(start, bool) or isinstance(end, bool) or (not isinstance(start, int)) or (not isinstance(end, int)) or (start < 0) or (end <= start) or (end > duration_us):
            raise MaterialSourceError(f'{segment_label}REDACTED_10032')
        if start < previous_end:
            raise MaterialSourceError(f'{segment_label}REDACTED_10033')
        if not str(segment.get('heard_text', '')).strip():
            raise MaterialSourceError(f'{segment_label}REDACTED_10034')
        if str(segment.get('speech_role', '')).strip() not in SPEECH_ROLES:
            raise MaterialSourceError(f'{segment_label}REDACTED_10035')
        previous_end = end
    return value

def validate_assisted_speech_extraction_review(value: Any, label: str, *, duration_us: int, source_start_us: int=0, has_human_speech: bool, require_speaker_visual_identity: bool=False, production_direction_only_discarded: bool=False, source_audio_discarded: bool=False) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise MaterialSourceError(f'{label}REDACTED_10036')
    if value.get('review_method') != 'asr_vad_provisional':
        raise MaterialSourceError(f'{label}REDACTED_10037')
    if value.get('human_listened') is not False:
        raise MaterialSourceError(f'{label}REDACTED_10038')
    if value.get('reviewed_at_normal_speed') is True:
        raise MaterialSourceError(f'{label}REDACTED_10039')
    if value.get('user_listening_required_at_acceptance') is not True:
        raise MaterialSourceError(f'{label}REDACTED_10040')
    partial_semantic_scope = value.get('semantic_review_scope') == 'current_consumer_subset' and value.get('locator_indexing_complete') is True and (value.get('extraction_complete') is False) and isinstance(value.get('unobserved_locator_indices'), list)
    discarded_direction_scope = production_direction_only_discarded and value.get('semantic_review_scope') == 'production_direction_only_discarded' and (value.get('locator_indexing_complete') is True) and (value.get('extraction_complete') is False) and isinstance(value.get('unobserved_locator_indices'), list)
    discarded_audio_scope = source_audio_discarded and value.get('semantic_review_scope') == 'producer_discarded_source_audio' and (value.get('locator_indexing_complete') is True) and (value.get('extraction_complete') is False) and isinstance(value.get('unobserved_locator_indices'), list)
    if value.get('extraction_complete') is not True and (not partial_semantic_scope) and (not discarded_direction_scope) and (not discarded_audio_scope):
        raise MaterialSourceError(f'{label}REDACTED_10041')
    segments = value.get('segments')
    if not isinstance(segments, list):
        raise MaterialSourceError(f'{label}REDACTED_10027')
    if has_human_speech and (not segments):
        raise MaterialSourceError(f'{label}REDACTED_10042')
    if not has_human_speech and segments:
        raise MaterialSourceError(f'{label}REDACTED_10043')
    if (discarded_direction_scope or discarded_audio_scope) and (has_human_speech or segments):
        raise MaterialSourceError(f'{label}REDACTED_10044')
    seen: set[str] = set()
    previous_end = -1
    for index, segment in enumerate(segments):
        segment_label = f'{label}REDACTED_10030{index}]'
        if not isinstance(segment, dict):
            raise MaterialSourceError(f'{segment_label}REDACTED_5697')
        segment_id = str(segment.get('speech_segment_id', '')).strip()
        if not segment_id or segment_id in seen:
            raise MaterialSourceError(f'{segment_label}REDACTED_10031')
        seen.add(segment_id)
        start = segment.get('source_start_us')
        end = segment.get('source_end_us')
        detected_start = segment.get('detected_speech_start_us')
        detected_end = segment.get('detected_speech_end_us')
        values = (start, end, detected_start, detected_end)
        if any((isinstance(item, bool) or not isinstance(item, int) for item in values)):
            raise MaterialSourceError(f'{segment_label}REDACTED_10045')
        assert isinstance(start, int) and isinstance(end, int)
        assert isinstance(detected_start, int) and isinstance(detected_end, int)
        if not 0 <= start <= detected_start < detected_end <= end <= duration_us:
            raise MaterialSourceError(f'{segment_label}REDACTED_10046')
        if start < previous_end:
            raise MaterialSourceError(f'{segment_label}REDACTED_10047')
        locator_range = segment.get('locator_range')
        uses_canonical_locator = isinstance(locator_range, dict) and locator_range.get('source_start_us') == start and (locator_range.get('source_end_us') == end) and (locator_range.get('timing_source') in {'faster_whisper_vad_guarded_locator', 'complete_successful_source'})
        semantic_binding = segment.get('semantic_binding') or {}
        uses_bound_input_window = isinstance(locator_range, dict) and isinstance(semantic_binding, dict) and (locator_range.get('source_start_us') == start) and (locator_range.get('source_end_us') == end) and (locator_range.get('timing_source') in {'fun_asr_input_source_range_not_word_timing', 'faster_whisper_sentence_range_not_word_timing'}) and (semantic_binding.get('locator_range') == locator_range) and (semantic_binding.get('timing_authority') is False)
        required_left = min(ASSISTED_SPEECH_GUARD_US, detected_start - source_start_us)
        required_right = min(ASSISTED_SPEECH_GUARD_US, duration_us - detected_end)
        if not (uses_canonical_locator or uses_bound_input_window) and (detected_start - start < required_left or end - detected_end < required_right):
            raise MaterialSourceError(f'{segment_label}REDACTED_10048{ASSISTED_SPEECH_GUARD_US // 1000}REDACTED_10049')
        if not str(segment.get('provisional_text', '')).strip():
            raise MaterialSourceError(f'{segment_label}REDACTED_10050')
        if str(segment.get('speech_role', '')).strip() not in SPEECH_ROLES:
            raise MaterialSourceError(f'{segment_label}REDACTED_10035')
        if require_speaker_visual_identity:
            validate_speaker_visual_identity(segment, segment_label)
        previous_end = end
    return value

def validate_speaker_visual_identity(segment: dict[str, Any], label: str) -> None:
    if not str(segment.get('speaker_line_id', '')).strip():
        raise MaterialSourceError(f'{label}REDACTED_10051')
    gender = str(segment.get('speaker_gender', '')).strip()
    if gender not in SPEAKER_GENDERS:
        raise MaterialSourceError(f'{label}REDACTED_10052')
    review = segment.get('speaker_visual_review')
    if not isinstance(review, dict):
        raise MaterialSourceError(f'{label}REDACTED_10053')
    review_method = str(review.get('review_method', '')).strip()
    if review_method not in VISUAL_REVIEW_METHODS:
        raise MaterialSourceError(f'{label}REDACTED_10054')
    if review_method == 'sampled_frame_model_review' and (not str(review.get('coverage_limitations', '')).strip()):
        raise MaterialSourceError(f'{label}REDACTED_10055')
    if not isinstance(review.get('speaker_visible'), bool):
        raise MaterialSourceError(f'{label}REDACTED_10056')
    determined = review.get('gender_determined_from_visible_person')
    if not isinstance(determined, bool):
        raise MaterialSourceError(f'{label}REDACTED_10057')
    if gender in {'male', 'female'} and (not (review['speaker_visible'] and determined)):
        raise MaterialSourceError(f'{label}REDACTED_10058')
    if gender == 'unknown' and determined:
        raise MaterialSourceError(f'{label}REDACTED_10059')

def _seconds_to_us(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise MaterialSourceError(f'{label}REDACTED_10060')
    return round(float(value) * 1000000)

def _normalized_speech_text(value: Any) -> str:
    return re.sub('REDACTED_5498', '', str(value), flags=re.UNICODE).casefold()

def fun_asr_semantic_binding(index_item: dict[str, Any], locator: dict[str, Any] | None=None, *, locator_index: int | None=None, selected_text: str='') -> dict[str, Any]:
    return event_semantic_binding(index_item, locator, locator_index=locator_index, selected_text=selected_text)

def validate_fun_asr_primary_text(primary_text: Any, binding: dict[str, Any]) -> bool:
    primary = _normalized_speech_text(primary_text)
    raw_fun = binding.get('raw_fun_asr', {})
    source = _normalized_speech_text(raw_fun.get('text', '') if isinstance(raw_fun, dict) else '')
    if not source:
        reference = binding.get('event_text_reference', {})
        source = _normalized_speech_text(reference.get('text', '') if isinstance(reference, dict) else '')
    if not source:
        source = _normalized_speech_text(' '.join((str(row.get('text', '')) for row in binding.get('source_ranges', []) if isinstance(row, dict))))
    return bool(primary and source and (binding.get('semantic_text_source') == 'fun_asr_nano') and (primary in source))

def validate_assisted_speech_index_integrity(package_root: Path, source_data: dict[str, Any], *, require_index: bool=False, required_proxy_sources: set[str] | None=None, index_data: dict[str, Any] | None=None) -> None:
    index_path = package_root / 'REDACTED_1301' / 'REDACTED_1954' / 'material_index.json'
    if index_data is None:
        if not index_path.is_file():
            if require_index:
                raise MaterialSourceError('REDACTED_10061')
            return
        index_data = _read_json(index_path)
    consumption_view = material_consumption_view(package_root, source_data=source_data, index_data=index_data)
    contract = consumption_view.get('material_contract', {})
    projected_events = {str(row.get('source_event_id', '')): row for row in contract.get('speech_events', []) if isinstance(row, dict) and str(row.get('source_event_id', ''))} if isinstance(contract, dict) else {}
    indexed_materials = index_data.get('materials')
    if not isinstance(indexed_materials, list):
        raise MaterialSourceError('REDACTED_10062')
    index_by_source = {str(item.get('relative_path', '')).replace('\\', '/').casefold(): item for item in indexed_materials if isinstance(item, dict) and str(item.get('relative_path', '')).strip()}
    ledger_materials = source_data.get('materials', [])
    ledger_by_source = {_source_id(item).casefold(): item for item in ledger_materials if isinstance(item, dict) and _source_id(item)}
    if set(index_by_source) != set(ledger_by_source):
        missing = sorted(set(ledger_by_source) - set(index_by_source))
        extra = sorted(set(index_by_source) - set(ledger_by_source))
        raise MaterialSourceError(f'REDACTED_10063{missing}REDACTED_10064{extra}')
    required_proxy_keys = {str(value).replace('\\', '/').casefold() for value in required_proxy_sources or set()}
    for source_key, ledger_item in ledger_by_source.items():
        index_item = index_by_source[source_key]
        source_id = _source_id(ledger_item)
        if int(index_item.get('bytes', -1)) != int(ledger_item.get('bytes', -2)):
            raise MaterialSourceError(f'{source_id}REDACTED_10065')
        index_duration_us = int(index_item.get('duration_us', -1))
        if abs(index_duration_us - int(ledger_item.get('duration_us', -2))) > ASSISTED_INDEX_TIME_TOLERANCE_US:
            raise MaterialSourceError(f'{source_id}REDACTED_10066')
        index_review = index_item.get('speech_locator_review', {})
        cleanup_review = index_item.get('speech_cleanup_review', {})
        if not isinstance(cleanup_review, dict) or cleanup_review.get('schema_version') != 2:
            raise MaterialSourceError(f'{source_id}REDACTED_10067')
        for operation in cleanup_review.get('operations', []):
            if not isinstance(operation, dict) or str(operation.get('source_file', '')).replace('\\', '/').casefold() != source_key:
                raise MaterialSourceError(f'{source_id}REDACTED_10068')
        roughcut = index_item.get('prestory_roughcut')
        require_proxy = source_key in required_proxy_keys
        roughcut_schema = int(roughcut.get('schema_version', 0) or 0) if isinstance(roughcut, dict) else 0
        roughcut_direction_only = isinstance(roughcut, dict) and roughcut.get('source_audio_disposition') == PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION
        if require_proxy and (not isinstance(roughcut, dict) or roughcut_schema not in {4, 5, PRESTORY_ROUGHCUT_SCHEMA_VERSION} or (roughcut_direction_only and roughcut_schema not in {5, PRESTORY_ROUGHCUT_SCHEMA_VERSION})):
            raise MaterialSourceError(f'{source_id}REDACTED_10069')
        if not isinstance(roughcut, dict):
            roughcut = {}
        if require_proxy and (roughcut.get('status') != 'ready' or roughcut.get('review_policy') != 'automatic_no_manual_gate' or roughcut.get('story_viewing_source') != 'prestory_roughcut_proxy' or (roughcut.get('source_files_untouched') is not True)):
            raise MaterialSourceError(f'{source_id}REDACTED_10070')
        preparation_receipt = roughcut.get('REDACTED_3769')
        direction_only = roughcut_direction_only
        expected_preparation_receipt = {'mode': 'visual_only_silent_preview', 'semantic_edit_owner': 'explicit_take_structure_policy' if roughcut.get('visual_eligibility_policy') == ABORTED_TAKE_VISUAL_POLICY else 'production_direction_only_policy'} if direction_only else speech_preparation_receipt(roughcut.get('pause_cleanup'))
        if require_proxy and preparation_receipt != expected_preparation_receipt:
            raise MaterialSourceError(f'{source_id}REDACTED_10071')
        if require_proxy and direction_only and (roughcut.get('visual_eligibility_policy') not in {PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY, ABORTED_TAKE_VISUAL_POLICY}):
            raise MaterialSourceError(f'{source_id}REDACTED_10072')
        seam_check = roughcut.get('seam_audit')
        if require_proxy and (not isinstance(seam_check, dict) or (seam_check.get('all_joins_mapped') is not True or seam_check.get('structural_checks_passed') is not True)):
            raise MaterialSourceError(f'{source_id}REDACTED_10073')
        identity = roughcut.get('source_identity')
        if require_proxy and (not isinstance(identity, dict) or (str(identity.get('relative_path', '')).replace('\\', '/').casefold() != source_key or int(identity.get('bytes', -1)) != int(ledger_item.get('bytes', -2)) or int(identity.get('duration_us', -1)) != int(ledger_item.get('duration_us', -2)))):
            raise MaterialSourceError(f'{source_id}REDACTED_10074')
        proxy = roughcut.get('proxy')
        proxy_path = Path(str(proxy.get('path', ''))).expanduser().resolve() if isinstance(proxy, dict) else Path()
        expected_proxy_root = (index_path.parent / 'REDACTED_3564').resolve()
        if require_proxy and (not isinstance(proxy, dict) or not proxy_path.is_file() or (not _inside(proxy_path, expected_proxy_root)) or (proxy_path.stat().st_size != int(proxy.get('bytes', -1))) or (proxy_path.stat().st_mtime_ns != int(proxy.get('modified_ns', -1))) or (int(proxy.get('duration_us', 0)) <= 0)):
            raise MaterialSourceError(f'{source_id}REDACTED_10075')
        if require_proxy and direction_only and (proxy.get('has_audio') is not False):
            raise MaterialSourceError(f'{source_id}REDACTED_10076')
        mapping = roughcut.get('timeline_map')
        if require_proxy and (not isinstance(mapping, list) or not mapping):
            raise MaterialSourceError(f'{source_id}REDACTED_10077')
        if not isinstance(mapping, list):
            mapping = []
        rough_cursor = 0
        mapped_duration = 0
        for map_index, row in enumerate(mapping):
            if not isinstance(row, dict):
                raise MaterialSourceError(f'{source_id}REDACTED_10078{map_index}REDACTED_4426')
            rough_start = int(row.get('roughcut_start_us', -1))
            rough_end = int(row.get('roughcut_end_us', -1))
            source_start = int(row.get('source_start_us', -1))
            source_end = int(row.get('source_end_us', -1))
            if require_proxy and (rough_start != rough_cursor or rough_end <= rough_start or source_start < 0 or (source_end <= source_start) or (source_end > int(ledger_item.get('duration_us', -1))) or (rough_end - rough_start != source_end - source_start)):
                raise MaterialSourceError(f'{source_id}REDACTED_10078{map_index}REDACTED_10079')
            rough_cursor = rough_end
            mapped_duration += source_end - source_start
        if require_proxy and int(seam_check.get('join_count', 0)) != max(0, len(mapping) - 1):
            raise MaterialSourceError(f'{source_id}REDACTED_10080')
        if require_proxy and abs(mapped_duration - int(proxy.get('duration_us', 0))) > 200000:
            raise MaterialSourceError(f'{source_id}REDACTED_10081')
        viewing = ledger_item.get('prestory_roughcut_review')
        if require_proxy and (not isinstance(viewing, dict) or (viewing.get('schema_version') != 1 or viewing.get('source_mapping_used') is not True or viewing.get('manual_roughcut_approval_required') is not False or (Path(str(viewing.get('review_source', ''))).expanduser().resolve() != proxy_path))):
            raise MaterialSourceError(f'{source_id}REDACTED_10082')
        if any((key in viewing for key in ('migration_basis', 'inferred_from_prior_review', 'legacy_review_migration'))):
            raise MaterialSourceError(f'{source_id}REDACTED_10083')
        index_segments = index_review.get('segments', []) if isinstance(index_review, dict) else []
        ledger_review = ledger_item.get('speech_extraction_review', {})
        ledger_segments = ledger_review.get('segments', []) if isinstance(ledger_review, dict) else []
        if not isinstance(index_segments, list) or not isinstance(ledger_segments, list):
            raise MaterialSourceError(f'{source_id}REDACTED_10084')
        production_direction_only_scope = direction_only and ledger_item.get('source_audio_disposition') == PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION and (ledger_review.get('semantic_review_scope') == 'production_direction_only_discarded')
        discarded_audio_scope = isinstance(roughcut, dict) and str(roughcut.get('source_audio_disposition', '')).startswith('discard_') and (ledger_item.get('source_audio_disposition') == roughcut.get('source_audio_disposition')) and (ledger_review.get('semantic_review_scope') == 'producer_discarded_source_audio')
        if direction_only and (not production_direction_only_scope or ledger_item.get('has_human_speech') is not False or ledger_segments):
            raise MaterialSourceError(f'{source_id}REDACTED_10085')
        if discarded_audio_scope and (ledger_item.get('has_human_speech') is not False or ledger_segments):
            raise MaterialSourceError(f'{source_id}REDACTED_10086')
        partial_semantic_scope = ledger_review.get('semantic_review_scope') == 'current_consumer_subset' and ledger_review.get('locator_indexing_complete') is True and (ledger_review.get('extraction_complete') is False)
        if len(index_segments) != len(ledger_segments) and (not partial_semantic_scope) and (not production_direction_only_scope) and (not discarded_audio_scope):
            raise MaterialSourceError(f'{source_id}REDACTED_10087{len(index_segments)}REDACTED_10088{len(ledger_segments)}REDACTED_10089')
        complete_semantic = fun_asr_semantic_binding(index_item)
        if index_item.get('semantic_transcription_review', {}).get('status') == 'accepted' and complete_semantic.get('semantic_text_source') != 'fun_asr_nano':
            raise MaterialSourceError(f'{source_id}REDACTED_10090')
        indexed_ledger_pairs: list[tuple[int, dict[str, Any], dict[str, Any]]] = []
        if production_direction_only_scope or discarded_audio_scope:
            indexed_ledger_pairs = []
        elif partial_semantic_scope:
            observed_indices: set[int] = set()
            for ledger in ledger_segments:
                locator_index = ledger.get('locator_index')
                if isinstance(locator_index, bool) or not isinstance(locator_index, int) or locator_index < 0 or (locator_index >= len(index_segments)) or (locator_index in observed_indices):
                    raise MaterialSourceError(f'{source_id}REDACTED_10091')
                observed_indices.add(locator_index)
                indexed_ledger_pairs.append((locator_index, index_segments[locator_index], ledger))
            expected_unobserved = sorted(set(range(len(index_segments))) - observed_indices)
            if ledger_review.get('unobserved_locator_indices') != expected_unobserved:
                raise MaterialSourceError(f'{source_id}REDACTED_10092')
        else:
            indexed_ledger_pairs = [(index, indexed, ledger) for index, (indexed, ledger) in enumerate(zip(index_segments, ledger_segments, strict=True))]
        current_bindings = {}
        for ledger_index, indexed, ledger in indexed_ledger_pairs:
            event_id = f"REDACTED_1953{source_id}::{str(ledger.get('speech_segment_id', '')).strip()}"
            if event_id not in projected_events:
                raise MaterialSourceError(f'{source_id}REDACTED_10093{event_id}')
            primary_text = str(ledger.get('semantic_primary_text', '')).strip()
            binding = fun_asr_semantic_binding(index_item, indexed, locator_index=ledger_index, selected_text=primary_text)
            current_bindings[ledger_index] = binding
            locator_range = binding.get('locator_range')
            reference = binding.get('event_text_reference', {})
            source_ranges = binding.get('source_ranges', [])
            position_basis = binding.get('position_basis', {})
            if not isinstance(locator_range, dict) or not isinstance(reference, dict) or (not isinstance(source_ranges, list)) or (not isinstance(position_basis, dict)) or (binding.get('timing_authority') is not False) or (position_basis.get('semantic_timing_authority') is not False):
                raise MaterialSourceError(f'{source_id}REDACTED_10094')
        try:
            expected_take_end = confirmed_take_end(index_item)
        except PrestoryRoughcutError as exc:
            raise MaterialSourceError(str(exc)) from exc
        if roughcut.get('confirmed_take_end') != expected_take_end:
            raise MaterialSourceError(f'{source_id}REDACTED_10095')
        if expected_take_end is not None and any((int(row['source_end_us']) > expected_take_end['source_end_us'] for row in mapping)):
            raise MaterialSourceError(f'{source_id}REDACTED_10096')
        for segment_index, indexed, ledger in indexed_ledger_pairs:
            label = f'{source_id}REDACTED_10097{segment_index}]'
            expected_start, expected_end = material_speech_source_range(index_item, indexed, current_bindings[segment_index])
            actual_start = int(ledger.get('source_start_us', -1))
            actual_end = int(ledger.get('source_end_us', -1))
            if current_bindings[segment_index].get('position_basis', {}).get('method') == 'complete_successful_source' and ledger.get('semantic_binding', {}).get('position_basis', {}).get('method') != 'complete_successful_source':
                locator_binding = {**current_bindings[segment_index], 'position_basis': {}}
                old_start, old_end = material_speech_source_range(index_item, indexed, locator_binding)
                if (actual_start, actual_end) == (old_start, old_end):
                    actual_start, actual_end = (expected_start, expected_end)
            if abs(actual_start - expected_start) > ASSISTED_INDEX_TIME_TOLERANCE_US or abs(actual_end - expected_end) > ASSISTED_INDEX_TIME_TOLERANCE_US:
                raise MaterialSourceError(f'{label}REDACTED_10098{expected_start}-{expected_end}REDACTED_10099{actual_start}-{actual_end}us')
            indexed_text = _normalized_speech_text(indexed.get('provisional_text', ''))
            ledger_text = _normalized_speech_text(ledger.get('provisional_text', ''))
            if indexed_text != ledger_text:
                raise MaterialSourceError(f'{label}REDACTED_10100')

def validate_story_speech_claim_binding(claim: dict[str, Any], segment: dict[str, Any] | None, claim_id: str, *, require_speaker_visual_identity: bool=False) -> None:
    if segment is None:
        raise MaterialSourceError(f'REDACTED_1958{claim_id}REDACTED_10101')
    source_id = str(claim.get('source_id', '')).strip().replace('\\', '/')
    if str(segment.get('source_id', '')).casefold() != source_id.casefold():
        raise MaterialSourceError(f'REDACTED_1958{claim_id}REDACTED_10102')
    user_correction = claim.get('user_review_correction')
    active_correction = user_correction
    if active_correction is not None:
        field_name = 'user_review_correction'
        if not isinstance(active_correction, dict):
            raise MaterialSourceError(f'REDACTED_1958{claim_id}.{field_name}REDACTED_5697')
        if not str(active_correction.get('user_quote', '')).strip() or not str(active_correction.get('source', '')).strip():
            raise MaterialSourceError(f'REDACTED_1958{claim_id}REDACTED_10103')
        if int(active_correction.get('source_start_us', -1)) != int(claim.get('source_start_us', -2)) or int(active_correction.get('source_end_us', -1)) != int(claim.get('source_end_us', -2)):
            raise MaterialSourceError(f'REDACTED_1958{claim_id}REDACTED_10104')
        if str(active_correction.get('spoken_text', '')).strip() != str(claim.get('spoken_text', '')).strip():
            raise MaterialSourceError(f'REDACTED_1958{claim_id}REDACTED_10105')
    elif int(segment.get('source_start_us', -1)) != int(claim.get('source_start_us', -2)) or int(segment.get('source_end_us', -1)) != int(claim.get('source_end_us', -2)):
        raise MaterialSourceError(f'REDACTED_1958{claim_id}REDACTED_10106')
    segment_text = str(resolve_segment_text(segment).get('current_text', '')).strip()
    if active_correction is None and segment_text != str(claim.get('spoken_text', '')).strip():
        raise MaterialSourceError(f'REDACTED_1958{claim_id}REDACTED_10107')
    if str(segment.get('speech_role', '')) not in STORY_SPEECH_ROLES:
        raise MaterialSourceError(f'REDACTED_1958{claim_id}REDACTED_10108')
    if require_speaker_visual_identity:
        for field in ('speaker_line_id', 'speaker_gender', 'speech_role'):
            if claim.get(field) != segment.get(field):
                raise MaterialSourceError(f'REDACTED_1958{claim_id}.{field}REDACTED_10109')

def validate_assisted_audio_edit_review(value: Any, label: str, *, segment: dict[str, Any] | None=None) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise MaterialSourceError(f'{label}REDACTED_10110')
    review_method = value.get('review_method')
    if review_method == 'transcript_semantic_cut':
        return value
    if review_method == 'user_listening_correction':
        if value.get('human_listened') is not False:
            raise MaterialSourceError(f'{label}REDACTED_10111')
        if value.get('user_listened') is not True:
            raise MaterialSourceError(f'{label}REDACTED_10112')
        if not str(value.get('user_quote', '')).strip() or not str(value.get('source', '')).strip():
            raise MaterialSourceError(f'{label}REDACTED_10103')
        if value.get('editing_policy') != 'user_corrected_range':
            raise MaterialSourceError(f'{label}REDACTED_10113')
        retained = value.get('retained_ranges')
        if not isinstance(retained, list) or not retained:
            raise MaterialSourceError(f'{label}REDACTED_10114')
        previous_end = -1
        segment_start = segment.get('source_start_us') if isinstance(segment, dict) else None
        segment_end = segment.get('source_end_us') if isinstance(segment, dict) else None
        for index, row in enumerate(retained):
            if not isinstance(row, dict):
                raise MaterialSourceError(f'{label}REDACTED_10014{index}REDACTED_4426')
            start = row.get('source_start_us')
            end = row.get('source_end_us')
            if isinstance(start, bool) or isinstance(end, bool) or (not isinstance(start, int)) or (not isinstance(end, int)) or (start < 0) or (end <= start) or (start < previous_end) or (not str(row.get('spoken_text', '')).strip()):
                raise MaterialSourceError(f'{label}REDACTED_10014{index}REDACTED_10115')
            if isinstance(segment_start, int) and isinstance(segment_end, int) and (start < segment_start or end > segment_end):
                raise MaterialSourceError(f'{label}REDACTED_10014{index}REDACTED_10116')
            previous_end = end
        if not isinstance(value.get('removed_ranges'), list):
            raise MaterialSourceError(f'{label}REDACTED_10018')
        return value
    if review_method != 'asr_vad_guarded':
        raise MaterialSourceError(f'{label}REDACTED_10117')
    if value.get('human_listened') is not False:
        raise MaterialSourceError(f'{label}REDACTED_10038')
    if value.get('reviewed_at_normal_speed') is True:
        raise MaterialSourceError(f'{label}REDACTED_10118')
    if value.get('user_listening_required_at_acceptance') is not True:
        raise MaterialSourceError(f'{label}REDACTED_10119')
    if value.get('editing_policy') != 'whole_guarded_segment_only':
        raise MaterialSourceError(f'{label}REDACTED_10120')
    if not str(value.get('keep_reason', '')).strip():
        raise MaterialSourceError(f'{label}REDACTED_10121')
    retained = value.get('retained_ranges')
    if not isinstance(retained, list) or len(retained) != 1:
        raise MaterialSourceError(f'{label}REDACTED_10122')
    row = retained[0]
    if not isinstance(row, dict):
        raise MaterialSourceError(f'{label}REDACTED_10123')
    start = row.get('source_start_us')
    end = row.get('source_end_us')
    if isinstance(start, bool) or isinstance(end, bool) or (not isinstance(start, int)) or (not isinstance(end, int)) or (start < 0) or (end <= start):
        raise MaterialSourceError(f'{label}REDACTED_10124')
    provisional_text = str(row.get('provisional_text', '')).strip()
    if not provisional_text:
        raise MaterialSourceError(f'{label}REDACTED_10125')
    removed = value.get('removed_ranges')
    if removed != []:
        raise MaterialSourceError(f'{label}REDACTED_10126')
    if segment is not None:
        if start != segment.get('source_start_us') or end != segment.get('source_end_us'):
            raise MaterialSourceError(f'{label}REDACTED_10127')
        if provisional_text != str(segment.get('provisional_text', '')).strip():
            raise MaterialSourceError(f'{label}REDACTED_10128')
    return value

def visual_support_source_ranges(support: dict[str, Any]) -> list[tuple[int, int]]:
    outer_start = int(support.get('source_start_us', -1))
    outer_end = int(support.get('source_end_us', -1))
    if outer_start < 0 or outer_end <= outer_start:
        return []
    for field in ('action_intervals', 'observed_action_intervals', 'source_ranges'):
        value = support.get(field)
        if not isinstance(value, list):
            continue
        ranges = []
        for row in value:
            if isinstance(row, dict):
                start = max(outer_start, int(row.get('source_start_us', -1)))
                end = min(outer_end, int(row.get('source_end_us', -1)))
                if end > start:
                    ranges.append((start, end))
        if ranges:
            return ranges
    return [(outer_start, outer_end)]

def visible_program_evidence_selections(source_data: dict[str, Any], program: dict[str, Any]) -> list[dict[str, Any]]:
    try:
        from scripts.aheng_source_cleanup import cleanup_proxy_evidence_view
        from scripts.aheng_program_model import slice_source_timeline_mapping
        from scripts.visual_diversity import visible_interval_members, visible_roll_exposure
    except ImportError:
        from aheng_source_cleanup import cleanup_proxy_evidence_view
        from aheng_program_model import slice_source_timeline_mapping
        from visual_diversity import visible_interval_members, visible_roll_exposure
    candidates = visual_candidate_map(source_data)
    spans = {str(row['visual_span_id']): row for row in program['spans']}
    role_map = {'speaker_anchor': 'speaker_base', 'proof': 'proof', 'establishing': 'aroll', 'reaction': 'aroll', 'aroll': 'aroll'}
    selections = []
    for interval in visible_roll_exposure({'visual_program': program})['visible_intervals']:
        for span in visible_interval_members(interval, spans):
            candidate_id = str(span.get('visual_candidate_id', ''))
            candidate = candidates.get(candidate_id, {})
            evidence_span = cleanup_proxy_evidence_view(span, candidate=candidate) or span
            support_id = str(span.get('visual_support_id', ''))
            support = next((row for row in candidate.get('evidence_support', []) if row.get('support_id') == support_id), {})
            mapping = slice_source_timeline_mapping(evidence_span, max(int(interval['timeline_start_us']), int(evidence_span['timeline_start_us'])), min(int(interval['timeline_end_us']), int(evidence_span['timeline_end_us'])))
            start, end = (mapping['source_start_us'], mapping['source_end_us'])
            canonical_original_carrier = span.get('role') == 'speaker_anchor' and span.get('canonical_lower_carrier') is True and (span.get('boundary_review') == 'original_event_carrier')
            if not canonical_original_carrier and (not any((left <= start < end <= right for left, right in visual_support_source_ranges(support)))):
                raise MaterialSourceError(f'{candidate_id}/{support_id}REDACTED_10129{start}REDACTED_2134{end}REDACTED_10130')
            role = role_map[str(span['role'])]
            if span['role'] == 'speaker_anchor' and (span.get('canonical_lower_carrier') is True or span.get('character_speaker_carrier') is True):
                allowed = set(candidate.get('allowed_roles', []))
                role = 'speaker_base' if 'speaker_base' in allowed else 'aroll'
            selections.append({**evidence_span, **mapping, 'duration_us': end - start, 'role': role, 'carrier_only': False})
    return selections

def validate_visual_selections(package_root: Path, source_data: dict[str, Any], selections: list[dict[str, Any]], *, label: str) -> None:
    package_root = package_root.expanduser().resolve()
    candidates = visual_candidate_map(source_data)
    for index, selection in enumerate(selections):
        item_label = f'{label}[{index}]'
        candidate_id = str(selection.get('visual_candidate_id', '')).strip()
        candidate = candidates.get(candidate_id)
        if candidate is None:
            raise MaterialSourceError(f'{item_label}REDACTED_10131{candidate_id}')
        if candidate.get('usability') == 'reject':
            raise MaterialSourceError(f'{item_label}REDACTED_10132{candidate_id}')
        try:
            from scripts.aheng_source_cleanup import cleanup_proxy_evidence_view
        except ImportError:
            from aheng_source_cleanup import cleanup_proxy_evidence_view
        selection = cleanup_proxy_evidence_view(selection, candidate=candidate, package_root=package_root) or selection
        try:
            planned_path = Path(str(selection.get('source_path', selection.get('path', '')))).expanduser().resolve()
            planned_source = planned_path.relative_to(package_root).as_posix().casefold()
        except (OSError, ValueError) as exc:
            raise MaterialSourceError(f'{item_label}REDACTED_10133') from exc
        if planned_source != str(candidate.get('source_id', '')).replace('\\', '/').casefold():
            raise MaterialSourceError(f'{item_label}REDACTED_10134{candidate_id}')
        start = int(selection.get('source_start_us', -1))
        duration = int(selection.get('duration_us', -1))
        end = start + duration
        canonical_original_carrier = selection.get('canonical_lower_carrier') is True and selection.get('boundary_review') == 'original_event_carrier' and str(selection.get('playback_instance_id', '')).strip() and (str(selection.get('role', '')).strip() in {'aroll', 'speaker_base'})
        if not canonical_original_carrier and start < int(candidate.get('source_start_us', -1)) or duration <= 0 or (not canonical_original_carrier and end > int(candidate.get('source_end_us', -1))):
            raise MaterialSourceError(f'{item_label}REDACTED_10135{candidate_id}')
        role = str(selection.get('role', '')).strip()
        allowed_roles = set(candidate.get('allowed_roles', []))
        hidden_carrier_aroll = role == 'aroll' and selection.get('carrier_only') is True and ('speaker_base' in allowed_roles)
        if role not in allowed_roles and (not hidden_carrier_aroll):
            raise MaterialSourceError(f'{item_label}.{role}REDACTED_10136{candidate_id}')
        candidate_tags = set(candidate.get('proof_tags', []))
        raw_proof_tags = selection.get('proof_tags')
        if candidate_tags:
            proof_tags = set(_string_list(raw_proof_tags, f'{item_label}REDACTED_10137'))
        else:
            if raw_proof_tags not in (None, []):
                raise MaterialSourceError(f'{item_label}REDACTED_10138')
            proof_tags = set()
        unsupported = sorted(proof_tags - candidate_tags)
        if unsupported:
            raise MaterialSourceError(f'{item_label}REDACTED_10139{unsupported}')
        claims_storefront = str(selection.get('subject_type', '')).strip().casefold() == 'storefront' or str(selection.get('identity_anchor', '')).strip().casefold() == 'storefront'
        observed_identity = has_observed_store_identity(candidate)
        legacy_identity = int(source_data.get('store_identity_evidence_version', 0)) < 1 and 'REDACTED_8905' in proof_tags
        if claims_storefront and (not (observed_identity or legacy_identity)):
            raise MaterialSourceError(f'{item_label}REDACTED_10140')
        if ('REDACTED_8905' in proof_tags or claims_storefront) and int(source_data.get('store_identity_evidence_version', 0)) >= 1:
            validate_store_identity_review(candidate, item_label)
        if not str(selection.get('selection_reason', '')).strip():
            raise MaterialSourceError(f'{item_label}REDACTED_10141')
        contact_review_required = claims_storefront or requires_storefront_contact_review(candidate)
        privacy_review = candidate.get('privacy_review')
        if not contact_review_required:
            privacy_review = {'review_method': 'sampled_frame_model_review', 'reviewed_full_interval': False, 'contact_result': 'clear', 'regions': []}
        elif not isinstance(privacy_review, dict):
            raise MaterialSourceError(f'REDACTED_10142{candidate_id}REDACTED_10143')
        text_safety = selection.get('text_safety')
        if not isinstance(text_safety, dict):
            raise MaterialSourceError(f'{item_label}REDACTED_10144')
        selection_review_method = text_safety.get('review_method')
        if not selection_review_method:
            selection_review_method = privacy_review.get('review_method')
        if not selection_review_method and isinstance(text_safety.get('reviewed_full_interval'), bool):
            selection_review_method = 'full_visual_review' if text_safety['reviewed_full_interval'] else 'sampled_frame_model_review'
        if selection_review_method not in VISUAL_REVIEW_METHODS:
            raise MaterialSourceError(f'{item_label}REDACTED_10145')
        reviewed_full_interval = text_safety.get('reviewed_full_interval')
        if not isinstance(reviewed_full_interval, bool):
            raise MaterialSourceError(f'{item_label}REDACTED_10146')
        if contact_review_required and reviewed_full_interval is False and (text_safety.get('final_mp4_privacy_qa_required') is not True):
            raise MaterialSourceError(f'{item_label}REDACTED_10147')
        candidate_result = str(privacy_review.get('contact_result', '')).strip()
        selection_result = str(text_safety.get('contact_result', '')).strip()
        regions = text_safety.get('regions')
        if not isinstance(regions, list):
            raise MaterialSourceError(f'{item_label}REDACTED_10148')
        if candidate_result == 'clear':
            if selection_result != 'clear' or regions:
                raise MaterialSourceError(f'{item_label}REDACTED_10149')
        elif candidate_result == 'mosaic_required':
            selection_start = int(selection.get('source_start_us', 0))
            selection_end = selection_start + int(selection.get('duration_us', 0))
            timed_risks = privacy_review.get('regions', [])
            risk_overlaps = True
            if isinstance(timed_risks, list) and timed_risks:
                risk_overlaps = any((isinstance(risk, dict) and selection_end > int(risk.get('start_us', 0)) and (selection_start < int(risk.get('end_us', 10 ** 18))) for risk in timed_risks))
            if not risk_overlaps:
                if selection_result != 'clear' or regions:
                    raise MaterialSourceError(f'{item_label}REDACTED_10150')
            elif selection_result not in {'localized_blur', 'native_editable_mosaic'} or not regions:
                raise MaterialSourceError(f'{item_label}REDACTED_10151')
            for region_index, region in enumerate(regions if risk_overlaps else []):
                if not isinstance(region, dict):
                    raise MaterialSourceError(f'{item_label}REDACTED_10152{region_index}REDACTED_4426')
                if not str(region.get('label', '')).strip():
                    raise MaterialSourceError(f'{item_label}REDACTED_10152{region_index}REDACTED_10153')
                for field in ('x', 'y', 'width', 'height'):
                    value = region.get(field)
                    if isinstance(value, bool) or not isinstance(value, (int, float)) or (not 0 <= value <= 1):
                        raise MaterialSourceError(f'{item_label}REDACTED_10152{region_index}].{field}REDACTED_10154')
                if float(region['width']) <= 0 or float(region['height']) <= 0:
                    raise MaterialSourceError(f'{item_label}REDACTED_10152{region_index}REDACTED_10155')
        else:
            raise MaterialSourceError(f'REDACTED_10156{candidate_id}REDACTED_10157')

def validate_visual_evidence_support(source_data: dict[str, Any], nodes: list[dict[str, Any]], beats: list[dict[str, Any]], *, label: str) -> None:
    if len(nodes) != len(beats):
        raise MaterialSourceError(f'{label}REDACTED_10158')
    candidates = visual_candidate_map(source_data)
    product_values = {f'REDACTED_7644{index}]': str(value) for index, value in enumerate(source_data.get('facts', {}).get('products', []))}

    def mentioned_product_refs(text: str) -> set[str]:
        normalized = re.sub('REDACTED_4', '', text).casefold()
        result: set[str] = set()
        for ref, value in product_values.items():
            product = re.sub('REDACTED_4', '', value).casefold()
            if product in GENERIC_PRODUCT_LABELS:
                continue
            aliases = {product}
            for prefix in ('REDACTED_4783', 'REDACTED_7645', 'REDACTED_7646', 'REDACTED_7647', 'REDACTED_7648', 'REDACTED_7649', 'REDACTED_284', 'REDACTED_7650', 'REDACTED_7651', 'REDACTED_7652'):
                if product.startswith(prefix) and len(product) - len(prefix) >= 2:
                    aliases.add(product[len(prefix):])
            if any((alias and alias in normalized for alias in aliases)):
                result.add(ref)
        return result
    for node_index, (node, beat) in enumerate(zip(nodes, beats)):
        event_id = str(beat.get('event_id', '')).strip()
        if not event_id:
            raise MaterialSourceError(f'{label}[{node_index}REDACTED_10159')
        beat_refs = {str(ref) for ref in beat.get('evidence_refs', []) if str(ref)}
        product_refs = mentioned_product_refs(str(beat.get('text', ''))) & beat_refs
        required_visual_refs = {ref for ref in beat_refs if ref.startswith('REDACTED_7644') or ref.startswith('REDACTED_3688')}
        direct_shot_count = 0
        direct_evidence_refs: set[str] = set()
        visible_support_count = 0
        visible_evidence_refs: set[str] = set()
        hidden_visual_indices = carrier_only_visual_indices(node, label=f'{label}[{node_index}]')
        for visual_index, visual in enumerate(node.get('visuals', [])):
            candidate_id = str(visual.get('visual_candidate_id', '')).strip()
            candidate = candidates.get(candidate_id)
            if candidate is None:
                continue
            support_id = str(visual.get('visual_support_id', '')).strip()
            if not support_id:
                raise MaterialSourceError(f'{label}[{node_index}REDACTED_2952{visual_index}REDACTED_10160')
            support = visual_evidence_support_map(candidate).get(support_id)
            if support is None:
                raise MaterialSourceError(f'{label}[{node_index}REDACTED_2952{visual_index}REDACTED_10161{candidate_id}REDACTED_3172{support_id}')
            selection_start = int(visual.get('source_start_us', -1))
            selection_end = selection_start + int(visual.get('duration_us', -1))
            support_start = int(support.get('source_start_us', -1))
            support_end = int(support.get('source_end_us', -1))
            if selection_start < support_start or selection_end <= selection_start or selection_end > support_end:
                raise MaterialSourceError(f'{label}[{node_index}REDACTED_2952{visual_index}REDACTED_10162{selection_start}-{selection_end}REDACTED_10163{support_id}:{support_start}-{support_end}')
            support_refs = {str(ref) for ref in support.get('evidence_refs', []) if str(ref)}
            if not support_refs & beat_refs:
                raise MaterialSourceError(f'{label}[{node_index}REDACTED_2952{visual_index}REDACTED_10164{support_id}REDACTED_10165')
            level = str(support.get('level', '')).strip()
            if level not in {'direct', 'context'}:
                raise MaterialSourceError(f'REDACTED_10166{candidate_id}REDACTED_10167{event_id}REDACTED_10168')
            if not str(support.get('visible_evidence', '')).strip():
                raise MaterialSourceError(f'REDACTED_10166{candidate_id}REDACTED_10167{event_id}REDACTED_10169')
            if level == 'direct' and visual_index not in hidden_visual_indices:
                if int(visual.get('duration_us', 0)) > 0:
                    direct_shot_count += 1
                direct_evidence_refs.update(support_refs)
            if visual_index not in hidden_visual_indices and int(visual.get('duration_us', 0)) > 0:
                visible_support_count += 1
                visible_evidence_refs.update(support_refs)
        is_cta = str(beat.get('speech_act', '')).strip() == 'cta'
        if not direct_shot_count and (not (is_cta and visible_support_count)):
            raise MaterialSourceError(f'{label}[{node_index}REDACTED_10170{event_id}REDACTED_10171')
        supported_refs = visible_evidence_refs if is_cta else direct_evidence_refs
        missing_visual_refs = sorted((product_refs | required_visual_refs) - supported_refs)
        if missing_visual_refs:
            raise MaterialSourceError(f'{label}[{node_index}REDACTED_10172{missing_visual_refs}')

def _media_duration_us(path: Path) -> int:
    with _MATERIAL_VALIDATION_CACHE_LOCK:
        _MATERIAL_VALIDATION_STATS['media_probes'] += 1
    completed = subprocess.run(['ffprobe', 'REDACTED_998', 'error', 'REDACTED_999', 'REDACTED_1000', 'REDACTED_1002', 'REDACTED_10173', 'REDACTED_1004', 'json', str(path)], capture_output=True, text=True, encoding='utf-8', errors='replace', check=False)
    try:
        probe = json.loads(completed.stdout)
        stream = probe.get('streams', [{}])[0]
        if stream.get('duration_ts') is not None and stream.get('time_base'):
            numerator, denominator = map(int, stream['time_base'].split('/'))
            start_tick = max(0, int(stream.get('start_pts', 0)))
            end_tick = start_tick + max(0, int(stream['duration_ts']))
            duration_us = time_base_units_to_us(end_tick, numerator, denominator) - time_base_units_to_us(start_tick, numerator, denominator)
        else:
            duration_us = seconds_to_us(probe['format']['duration'])
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        raise MaterialSourceError(f'REDACTED_10174{path}') from exc
    if completed.returncode != 0 or duration_us <= 0:
        raise MaterialSourceError(f'REDACTED_10174{path}')
    return duration_us

def validate_privacy_frame_clock(candidate, image_plan, *, package_root):
    review = candidate.get('privacy_review') or {}
    ids = review.get('frame_ids')
    regions = review.get('regions', [])
    if ids is None:
        if any((r.get('frame_id') for r in regions)):
            raise MaterialSourceError('REDACTED_10175')
        return
    try:
        from scripts.aheng_time import time_base_units_to_us
    except ImportError:
        from aheng_time import time_base_units_to_us
    frames = {r['frame_id']: r for r in image_plan.get('privacy_frames', [])}
    if not ids or len(set(ids)) != len(ids) or (not set(ids) <= frames.keys()):
        raise MaterialSourceError('REDACTED_10176')
    name = str(candidate['source_id']).replace('\\', '/')
    stat = (package_root / name).stat()
    dimensions = candidate.get('source_dimensions', {})
    left, right = (candidate['source_start_us'], candidate['source_end_us'])
    cursor = left
    expected = {}
    for fid in ids:
        frame = frames[fid]
        identity = frame.get('source_identity', {})
        if str(identity.get('source', '')).replace('\\', '/').casefold() != name.casefold() or (identity.get('bytes'), identity.get('modified_ns')) != (stat.st_size, stat.st_mtime_ns):
            raise MaterialSourceError('REDACTED_10177')
        if frame.get('coordinate_space') != 'display' or (frame.get('width'), frame.get('height')) != (dimensions.get('width'), dimensions.get('height')):
            raise MaterialSourceError('REDACTED_10178')
        start = time_base_units_to_us(frame['pts'] - frame['stream_start_pts'], frame['time_base_num'], frame['time_base_den'])
        end = time_base_units_to_us(frame['end_pts'] - frame['stream_start_pts'], frame['time_base_num'], frame['time_base_den'])
        if (start, end) != (frame['source_start_us'], frame['source_end_us']) or end <= start:
            raise MaterialSourceError('REDACTED_10179')
        a, b = (max(left, start), min(right, end))
        if a != cursor or b <= a:
            raise MaterialSourceError('REDACTED_10180')
        cursor = b
        expected[fid] = (a, b)
    if cursor != right:
        raise MaterialSourceError('REDACTED_10181')
    for region in regions:
        if expected.get(region.get('frame_id')) != (region.get('start_us'), region.get('end_us')):
            raise MaterialSourceError('REDACTED_10182')

def assert_material_observation_ready(document: dict[str, Any], *, object_identities: dict[str, Any] | None=None) -> None:
    identities = object_identities or document.get('material_authoring_inputs', {}).get('object_identities', {})
    visual = [row for row in document.get('visual_candidates', []) if isinstance(row, dict) and row.get('usability') != 'reject' and row.get('allowed_roles')]
    claims = [row for row in document.get('story_claims', []) if isinstance(row, dict)]
    paths = {str(row.get('source_id', '')).replace('\\', '/').casefold() for row in visual + claims}
    intervals = {row.get('material_interval_id') for row in visual}

    def has_consumer(row: dict[str, Any]) -> bool:
        kind, oid = (row.get('object_type'), row.get('object_id'))
        fields = {str(value) for value in row.get('fields') or []}
        if kind == 'package' and fields and (fields <= {'speech_locator_observations', 'contextual_take_review', 'transcription_questions', 'continuous_synchronized_audiovisual'}):
            return False
        identity = identities.get(oid)
        if not isinstance(identity, dict):
            return True
        source = identity if kind == 'source' else identities.get(identity.get('source_id'), {})
        path = str(source.get('source_path', '')).replace('\\', '/').casefold()
        if kind == 'source' and path:
            fields = row.get('fields') or []
            if fields and all((str(field).startswith(('contextual_take_review', 'transcription_questions')) for field in fields)):
                speech_used = any((str(claim.get('source_id', '')).replace('\\', '/').casefold() == path for claim in claims))
                observation_objects = document.get('material_observation_objects', {})
                authored_fact_refs = {binding.get('fact_ref') for binding in observation_objects.get('fact_sources', []) if isinstance(binding, dict)}
                visual_fact_refs = {ref for candidate in visual if str(candidate.get('source_id', '')).replace('\\', '/').casefold() == path for support in candidate.get('evidence_support', []) if support.get('level') == 'direct' and support.get('visible_evidence') for ref in support.get('evidence_refs', []) if ref not in authored_fact_refs} if 'fact_sources' in observation_objects else set()
                fact_sources = document.get('fact_sources', {})
                fact_groups = (refs for ref, refs in fact_sources.items() if ref not in visual_fact_refs) if isinstance(fact_sources, dict) else (binding.get('source_refs', []) for binding in fact_sources if isinstance(binding, dict) and binding.get('fact_ref') not in visual_fact_refs)
                fact_used = any((any((str(ref).replace('\\', '/').casefold() in {path, 'REDACTED_3540' + path, str(oid).casefold(), 'REDACTED_3539' + str(oid).casefold()} for ref in refs)) for refs in fact_groups))
                return speech_used or fact_used
            return path in paths
        if kind == 'visual_interval':
            return oid in intervals
        if kind == 'speech_locator' and path:
            start, end = (identity.get('source_start_us'), identity.get('source_end_us'))
            if not isinstance(start, int) or not isinstance(end, int):
                return True
            return any((str(claim.get('source_id', '')).replace('\\', '/').casefold() == path and claim.get('source_start_us', 0) < end and (claim.get('source_end_us', 0) > start) for claim in claims))
        return True
    blockers = document.get('material_result_uncertainties', document.get('blocker', []))
    required = [row for row in blockers if isinstance(row, dict) and row.get('required_for_current_task') is True and has_consumer(row)]
    if required:
        details = '; '.join((f"{row.get('object_id', '')}: {row.get('detail', '')}" for row in required))
        raise MaterialSourceError('REDACTED_10183' + details)
    for row in visual:
        review = row.get('privacy_review')
        if isinstance(review, dict) and review.get('contact_result') == 'mosaic_required' and (not review.get('regions')):
            raise MaterialSourceError('REDACTED_10184')

def validate_material_source(package_root: Path, source_path: Path, *, require_speech_story_contract: bool=False, stage_upstream_documents: dict[tuple[str, str], dict[str, Any]] | None=None, proof_out: dict[str, Any] | None=None) -> dict[str, Any]:
    with _MATERIAL_VALIDATION_CACHE_LOCK:
        _MATERIAL_VALIDATION_STATS['calls'] += 1
    package_root = Path(os.path.abspath(os.fspath(package_root.expanduser())))
    source_path = Path(os.path.abspath(os.fspath(source_path.expanduser())))
    resolved_package_root = package_root.resolve()
    resolved_source_path = source_path.resolve()
    logical_runtime_root = package_root / 'REDACTED_1301'
    package_owned_runtime_artifact = _inside(source_path, logical_runtime_root) and source_path.is_file()
    if not source_path.is_file() or (not _inside(resolved_source_path, resolved_package_root) and (not package_owned_runtime_artifact)):
        raise MaterialSourceError('REDACTED_10185')
    if resolved_source_path == (resolved_package_root / 'REDACTED_1297' / 'materials.json').resolve():
        assert_current_stage(package_root, 'materials', upstream_documents=stage_upstream_documents)
    snapshot, actual_paths = _package_source_snapshot(package_root, source_path)
    snapshot['require_speech_story_contract'] = require_speech_story_contract
    cache_key = _validation_cache_key(snapshot)
    with _MATERIAL_VALIDATION_CACHE_LOCK:
        memory_receipt = _MATERIAL_VALIDATION_MEMORY_CACHE.get(cache_key)
        if memory_receipt is not None:
            _MATERIAL_VALIDATION_STATS['memory_hits'] += 1
            if proof_out is not None:
                proof_out.clear()
                proof_out.update({'snapshot': copy.deepcopy(snapshot), 'REDACTED_1527': copy.deepcopy(memory_receipt)})
            return copy.deepcopy(memory_receipt)
    persistent_receipt = _read_persistent_validation_cache(package_root, snapshot)
    if persistent_receipt is not None:
        with _MATERIAL_VALIDATION_CACHE_LOCK:
            _MATERIAL_VALIDATION_STATS['persistent_hits'] += 1
            _MATERIAL_VALIDATION_MEMORY_CACHE[cache_key] = copy.deepcopy(persistent_receipt)
        if proof_out is not None:
            proof_out.clear()
            proof_out.update({'snapshot': copy.deepcopy(snapshot), 'REDACTED_1527': copy.deepcopy(persistent_receipt)})
        return copy.deepcopy(persistent_receipt)
    with _MATERIAL_VALIDATION_CACHE_LOCK:
        _MATERIAL_VALIDATION_STATS['full_validations'] += 1
    source_data = _read_json(source_path)
    assert_material_observation_ready(source_data)
    if source_data.get('schema_version') != 8:
        raise MaterialSourceError('REDACTED_10186')
    if str(source_data.get('package', '')).strip() != package_root.name:
        raise MaterialSourceError('REDACTED_10187')
    voice_policy = validate_voice_policy(source_data.get('voice_policy'))
    machine_assisted = voice_policy['mode'] in {'adaptive_three_route', 'assisted_original_required'}
    speech_story_contract_version = int(source_data.get('speech_story_contract_version', 0))
    strict_speech_story_contract = require_speech_story_contract or speech_story_contract_version >= 2
    speaker_visual_identity_required = require_speech_story_contract or speech_story_contract_version >= SPEECH_STORY_CONTRACT_VERSION
    materials = source_data.get('materials')
    if not isinstance(materials, list):
        raise MaterialSourceError('REDACTED_10188')
    index_path = package_root / 'REDACTED_1301' / 'REDACTED_1954' / 'material_index.json'
    index_data = _read_json(index_path) if index_path.is_file() else None
    index_by_source = None
    if index_data is not None:
        indexed = index_data.get('materials')
        if not isinstance(indexed, list) or any((not isinstance(row, dict) for row in indexed)):
            raise MaterialSourceError('REDACTED_10189')
        index_by_source = {str(row.get('relative_path', '')).replace('\\', '/').casefold(): row for row in indexed}
        if '' in index_by_source or len(index_by_source) != len(indexed):
            raise MaterialSourceError('REDACTED_10190')
    elif machine_assisted and strict_speech_story_contract:
        raise MaterialSourceError('REDACTED_10061')
    catalogued: dict[str, dict[str, Any]] = {}
    speech_segments_by_id: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(materials):
        if not isinstance(item, dict):
            raise MaterialSourceError(f'REDACTED_10191{index}REDACTED_4426')
        source_id = _source_id(item)
        key = source_id.casefold()
        if not source_id or key in catalogued:
            raise MaterialSourceError(f'REDACTED_10191{index}REDACTED_10192')
        source = actual_paths.get(key)
        if source is None:
            raise MaterialSourceError(f'REDACTED_10193{source_id}')
        if not machine_assisted and item.get('reviewed_full_normal_speed') is not True:
            raise MaterialSourceError(f'{source_id}REDACTED_10194')
        required_boolean_fields = ('has_human_speech', 'has_person_action')
        for field in required_boolean_fields:
            if not isinstance(item.get(field), bool):
                raise MaterialSourceError(f'{source_id}.{field}REDACTED_10195')
        if not str(item.get('content', '')).strip():
            raise MaterialSourceError(f'{source_id}REDACTED_10196' if machine_assisted else f'{source_id}REDACTED_10197')
        source_stat = source.stat()
        if source_stat.st_size != int(item.get('bytes', -1)):
            raise MaterialSourceError(f'REDACTED_10198{source_id}')
        if index_by_source is None:
            duration_us = _media_duration_us(source)
        else:
            indexed = index_by_source.get(key)
            if indexed is None or indexed.get('bytes') != source_stat.st_size or indexed.get('modified_ns') != source_stat.st_mtime_ns:
                raise MaterialSourceError(f'{source_id}REDACTED_10199')
            duration_us = indexed_video_duration_us(indexed)
            if duration_us is None:
                raise MaterialSourceError(f'{source_id}REDACTED_10200')
            with _MATERIAL_VALIDATION_CACHE_LOCK:
                _MATERIAL_VALIDATION_STATS['indexed_media_reuses'] += 1
        if duration_us != int(item.get('duration_us', -1)):
            raise MaterialSourceError(f'REDACTED_10201{source_id}')
        audio_start_us, audio_end_us = indexed_audio_range_us(indexed) if index_by_source is not None else (0, duration_us)
        source_speech_segments: dict[str, dict[str, Any]] = {}
        direction_only = item.get('source_audio_disposition') == PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION
        source_audio_discarded = str(item.get('source_audio_disposition', '')).startswith('discard_')
        if machine_assisted:
            speech_review = validate_assisted_speech_extraction_review(item.get('speech_extraction_review'), f'{source_id}REDACTED_10202', duration_us=audio_end_us, source_start_us=audio_start_us, has_human_speech=bool(item['has_human_speech']), require_speaker_visual_identity=speaker_visual_identity_required, production_direction_only_discarded=direction_only, source_audio_discarded=source_audio_discarded)
            for segment in speech_review['segments']:
                segment_id = str(segment['speech_segment_id'])
                if segment_id in speech_segments_by_id:
                    raise MaterialSourceError(f'REDACTED_10203{segment_id}')
                enriched = {**segment, 'source_id': source_id}
                speech_segments_by_id[segment_id] = enriched
                source_speech_segments[segment_id] = enriched
        else:
            speech_review = validate_speech_extraction_review(item.get('speech_extraction_review'), f'{source_id}REDACTED_10202', duration_us=audio_end_us, has_human_speech=bool(item['has_human_speech']), require_speaker_visual_identity=speaker_visual_identity_required)
            for segment in speech_review['segments']:
                segment_id = str(segment['speech_segment_id'])
                if segment_id in speech_segments_by_id:
                    raise MaterialSourceError(f'REDACTED_10203{segment_id}')
                enriched = {**segment, 'source_id': source_id}
                speech_segments_by_id[segment_id] = enriched
                source_speech_segments[segment_id] = enriched
        selection_review = item.get('selection_review')
        if not isinstance(selection_review, dict):
            raise MaterialSourceError(f'{source_id}REDACTED_10204')
        selection_method = str(selection_review.get('review_method', 'full_visual_review')).strip()
        if selection_method not in VISUAL_REVIEW_METHODS:
            raise MaterialSourceError(f'{source_id}REDACTED_10205')
        reviewed_all = selection_review.get('reviewed_for_usable_intervals')
        if selection_method == 'full_visual_review' and reviewed_all is not True:
            raise MaterialSourceError(f'{source_id}REDACTED_10206')
        if selection_method == 'sampled_frame_model_review':
            if reviewed_all is not False:
                raise MaterialSourceError(f'{source_id}REDACTED_10207')
            if not str(selection_review.get('coverage_limitations', '')).strip():
                raise MaterialSourceError(f'{source_id}REDACTED_10208')
        disposition = str(selection_review.get('disposition', '')).strip()
        if disposition not in {'usable', 'mixed', 'not_selected', 'no_story_value'}:
            raise MaterialSourceError(f'{source_id}REDACTED_10209')
        candidate_ids = _string_list(selection_review.get('candidate_ids'), f'{source_id}REDACTED_10210', allow_empty=True)
        if disposition in {'not_selected', 'no_story_value'} and candidate_ids:
            raise MaterialSourceError(f'{source_id}REDACTED_10211')
        if disposition in {'usable', 'mixed'} and (not candidate_ids):
            raise MaterialSourceError(f'{source_id}REDACTED_10212')
        if direction_only:
            if item.get('has_human_speech') is not False:
                raise MaterialSourceError(f'{source_id}REDACTED_10213')
            visual_policy = item.get('visual_eligibility_policy')
            if visual_policy not in {PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY, ABORTED_TAKE_VISUAL_POLICY, VISUAL_ONLY_STANDARD_POLICY}:
                raise MaterialSourceError(f'{source_id}REDACTED_10214')
            visual_disposition = str(item.get('visual_disposition', ''))
            if visual_disposition not in VALID_DIRECTION_ONLY_VISUAL_DISPOSITIONS:
                raise MaterialSourceError(f'{source_id}REDACTED_10215')
            if (visual_policy == VISUAL_ONLY_STANDARD_POLICY) != (visual_disposition == VISUAL_ONLY_STANDARD_POLICY):
                raise MaterialSourceError(f'{source_id}REDACTED_10216')
            if visual_disposition == 'discard_zero_audio_zero_visual' and candidate_ids:
                raise MaterialSourceError(f'{source_id}REDACTED_10217')
            if visual_policy == ABORTED_TAKE_VISUAL_POLICY and (visual_disposition != 'discard_zero_audio_zero_visual' or candidate_ids):
                raise MaterialSourceError(f'{source_id}REDACTED_10218')
        catalogued[key] = {**item, '_duration_us': duration_us, '_audio_start_us': audio_start_us, '_audio_end_us': audio_end_us, '_selection_candidate_ids': candidate_ids, '_speech_segments': source_speech_segments}
    missing = sorted(set(actual_paths) - set(catalogued))
    if missing:
        raise MaterialSourceError('REDACTED_10219' + ', '.join(missing))
    if machine_assisted:
        validate_assisted_speech_index_integrity(package_root, source_data, require_index=strict_speech_story_contract, required_proxy_sources=set(), index_data=index_data)
    if 'speech_story_selection_review' in source_data:
        raise MaterialSourceError('REDACTED_10220')
    selected_speech_segment_ids = {segment_id for segment_id, segment in speech_segments_by_id.items() if str(segment.get('speech_role', '')) in STORY_SPEECH_ROLES}
    visual_candidates = source_data.get('visual_candidates')
    if not isinstance(visual_candidates, list) or not visual_candidates:
        raise MaterialSourceError('REDACTED_10221')
    candidates: dict[str, dict[str, Any]] = {}
    candidates_by_source: dict[str, list[str]] = {}
    evidence_support_rows: list[tuple[str, set[str]]] = []
    evidence_support_ids: set[str] = set()
    try:
        generated_approvals = validate_generated_candidate_bindings(package_root, source_data)
    except ValueError as exc:
        raise MaterialSourceError(str(exc)) from exc
    for index, candidate in enumerate(visual_candidates):
        if not isinstance(candidate, dict):
            raise MaterialSourceError(f'REDACTED_3471{index}REDACTED_4426')
        candidate_id = str(candidate.get('candidate_id', '')).strip()
        if not candidate_id or candidate_id in candidates:
            raise MaterialSourceError('REDACTED_10222')
        source_id = str(candidate.get('source_id', '')).strip().replace('\\', '/')
        source_approvals = generated_approvals.get(source_id.casefold(), [])
        generated = candidate.get('generated_visual_approval')
        if source_approvals and generated not in source_approvals or (not source_approvals and generated):
            raise MaterialSourceError('REDACTED_3845')
        source_item = catalogued.get(source_id.casefold())
        if source_item is None:
            raise MaterialSourceError(f'REDACTED_10223{candidate_id}')
        observation = source_data.get('material_observation_objects', {}).get('visual_interval_observations', {}).get(str(candidate.get('material_interval_id', '')), {})
        framings = [row.get('food_framing') for row in (candidate, observation) if row.get('food_framing') is not None]
        if framings:
            dimensions = display_source_dimensions(actual_paths[source_id.casefold()], candidate.get('source_dimensions') or {'width': source_item.get('width', 0), 'height': source_item.get('height', 0)})
            try:
                for framing in framings:
                    food_region(framing['region'], dimensions)
            except (KeyError, TypeError, ValueError) as exc:
                raise MaterialSourceError(f'REDACTED_10224{candidate_id}: {exc}') from exc
        start = int(candidate.get('source_start_us', -1))
        end = int(candidate.get('source_end_us', -1))
        if start < 0 or end <= start or end > int(source_item['_duration_us']):
            raise MaterialSourceError(f'REDACTED_10225{candidate_id}')
        if generated and (not generated['source_start_us'] <= start < end <= generated['source_end_us']):
            raise MaterialSourceError('REDACTED_3846')
        usability = str(candidate.get('usability', '')).strip()
        if usability not in VISUAL_USABILITY:
            raise MaterialSourceError(f'REDACTED_10226{candidate_id}')
        if not str(candidate.get('visual_statement', '')).strip():
            raise MaterialSourceError(f'REDACTED_10227{candidate_id}')
        if not str(candidate.get('quality_notes', '')).strip():
            raise MaterialSourceError(f'REDACTED_10228{candidate_id}')
        proof_tags = _string_list(candidate.get('proof_tags'), f'REDACTED_3471{index}REDACTED_10229', allow_empty=usability == 'reject' or 'proof' not in candidate.get('allowed_roles', []))
        if 'REDACTED_8905' in proof_tags and int(source_data.get('store_identity_evidence_version', 0)) >= 1:
            validate_store_identity_review(candidate, f'REDACTED_10230{candidate_id}')
        allowed_roles = _string_list(candidate.get('allowed_roles'), f'REDACTED_3471{index}REDACTED_10231', allow_empty=usability == 'reject')
        if set(allowed_roles) - set(VISUAL_ROLES):
            raise MaterialSourceError(f'REDACTED_10232{candidate_id}')
        if generated and (set(allowed_roles) - {'proof'} or candidate.get('store_identity_review') or set(proof_tags) - {'REDACTED_3704'}):
            raise MaterialSourceError('REDACTED_10233')
        if source_item.get('source_audio_disposition') == PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION:
            rejected_store_identity_only = bool(usability == 'reject' and (not allowed_roles) and has_observed_store_identity(candidate))
            if source_item.get('visual_eligibility_policy') == ABORTED_TAKE_VISUAL_POLICY:
                raise MaterialSourceError(f'{source_id}REDACTED_10234')
            if source_item.get('visual_disposition') == 'discard_zero_audio_zero_visual':
                raise MaterialSourceError(f'{source_id}REDACTED_10235')
            if source_item.get('visual_eligibility_policy') == PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY:
                if candidate.get('content_focus') != 'food_or_preparation_action' and (not rejected_store_identity_only):
                    raise MaterialSourceError(f'REDACTED_10236{candidate_id}REDACTED_10237')
                if 'speaker_base' in allowed_roles:
                    raise MaterialSourceError(f'REDACTED_10236{candidate_id}REDACTED_10238')
        limitations = _string_list(candidate.get('limitations'), f'REDACTED_3471{index}REDACTED_10239', allow_empty=usability != 'reject')
        if usability == 'reject':
            if proof_tags or allowed_roles or (not limitations):
                raise MaterialSourceError(f'REDACTED_10240{candidate_id}')
        contact_review_required = requires_storefront_contact_review(candidate)
        privacy_review = candidate.get('privacy_review') if contact_review_required else None
        if contact_review_required and (not isinstance(privacy_review, dict)):
            raise MaterialSourceError(f'REDACTED_10241{candidate_id}')
        if privacy_review is None:
            privacy_review = {}
        privacy_method = str(privacy_review.get('review_method', 'full_visual_review')).strip()
        privacy_complete = privacy_review.get('reviewed_full_interval')
        if contact_review_required and privacy_method == 'full_visual_review' and (privacy_complete is not True):
            raise MaterialSourceError(f'REDACTED_10242{candidate_id}')
        if contact_review_required and privacy_method == 'sampled_frame_model_review' and (privacy_complete is not False or not str(privacy_review.get('coverage_limitations', '')).strip()):
            raise MaterialSourceError(f'REDACTED_3708{candidate_id}REDACTED_10243')
        contact_result = str(privacy_review.get('contact_result', '')).strip()
        if contact_review_required and contact_result not in PRIVACY_RESULTS:
            raise MaterialSourceError(f'REDACTED_10244{candidate_id}')
        if contact_review_required and (not str(privacy_review.get('finding', '')).strip()):
            raise MaterialSourceError(f'REDACTED_10245{candidate_id}')
        for region in privacy_review.get('regions', []):
            if not isinstance(region, dict):
                raise MaterialSourceError(f'REDACTED_10246{candidate_id}')
            privacy_region_source_range(region, start, end)
        validate_privacy_frame_clock(candidate, source_data.get('material_authoring_inputs', {}).get('material_image_plan', {}), package_root=package_root)
        if usability != 'reject' and (not str(candidate.get('shot_family_id', '')).strip()):
            raise MaterialSourceError(f'REDACTED_10247{candidate_id}')
        if 'event_support' in candidate:
            raise MaterialSourceError(f'REDACTED_3708{candidate_id}REDACTED_10248')
        supports = candidate.get('evidence_support')
        if not isinstance(supports, list):
            raise MaterialSourceError(f'REDACTED_10249{candidate_id}')
        if usability in {'primary', 'supporting'} and (not supports):
            raise MaterialSourceError(f'REDACTED_10250{candidate_id}')
        if usability == 'reject' and supports:
            raise MaterialSourceError(f'REDACTED_10251{candidate_id}')
        for support_index, support in enumerate(supports):
            support_label = f'REDACTED_3708{candidate_id}REDACTED_10252{support_index}]'
            if not isinstance(support, dict):
                raise MaterialSourceError(f'{support_label}REDACTED_5697')
            support_id = str(support.get('support_id', '')).strip()
            if not support_id or support_id in evidence_support_ids:
                raise MaterialSourceError(f'{support_label}REDACTED_10253')
            evidence_support_ids.add(support_id)
            support_start = support.get('source_start_us')
            support_end = support.get('source_end_us')
            if isinstance(support_start, bool) or isinstance(support_end, bool) or (not isinstance(support_start, int)) or (not isinstance(support_end, int)) or (support_start < start) or (support_end <= support_start) or (support_end > end):
                raise MaterialSourceError(f'{support_label}REDACTED_10254')
            support_level = str(support.get('level', '')).strip()
            if support_level not in {'direct', 'context'}:
                raise MaterialSourceError(f'{support_label}REDACTED_10255')
            if not str(support.get('visible_evidence', '')).strip():
                raise MaterialSourceError(f'{support_label}REDACTED_10256')
            refs = set(_string_list(support.get('evidence_refs'), f'{support_label}REDACTED_10257', allow_empty=bool(generated)))
            if generated and refs:
                raise MaterialSourceError('REDACTED_10258')
            evidence_support_rows.append((support_label, refs))
        candidates[candidate_id] = candidate
        candidates_by_source.setdefault(source_id.casefold(), []).append(candidate_id)
    reviewed_candidate_ids: set[str] = set()
    for source_key, source_item in catalogued.items():
        expected = set(candidates_by_source.get(source_key, []))
        declared = set(source_item['_selection_candidate_ids'])
        if declared != expected:
            raise MaterialSourceError(f'{_source_id(source_item)}REDACTED_10259')
        reviewed_candidate_ids.update(declared)
    if reviewed_candidate_ids != set(candidates):
        raise MaterialSourceError('REDACTED_10260')
    claims = source_data.get('story_claims', [])
    if not isinstance(claims, list):
        raise MaterialSourceError('REDACTED_10261')
    claim_ids: set[str] = set()
    speech_claim_ids: set[str] = set()
    claimed_speech_segment_ids: set[str] = set()
    for index, claim in enumerate(claims):
        if not isinstance(claim, dict):
            raise MaterialSourceError(f'REDACTED_10262{index}REDACTED_4426')
        claim_id = str(claim.get('candidate_id') or '').strip()
        if not claim_id or claim_id in claim_ids:
            raise MaterialSourceError('REDACTED_10263')
        claim_ids.add(claim_id)
        source_id = str(claim.get('source_id') or '').strip().replace('\\', '/')
        source_item = catalogued.get(source_id.casefold())
        if source_item is None:
            raise MaterialSourceError(f'REDACTED_10264{claim_id}')
        start = int(claim.get('source_start_us', -1))
        end = int(claim.get('source_end_us', -1))
        event_type = str(claim.get('event_type', '')).strip()
        range_start, range_end = (source_item['_audio_start_us'], source_item['_audio_end_us']) if event_type == 'speech_action' else (0, source_item['_duration_us'])
        if start < range_start or end <= start or end > range_end:
            raise MaterialSourceError(f'REDACTED_10265{claim_id}')
        if event_type == 'speech_action':
            if source_item.get('has_human_speech') is not True or not str(claim.get('spoken_text', '')).strip():
                raise MaterialSourceError(f'REDACTED_10266{claim_id}')
            speech_segment_id = str(claim.get('speech_segment_id', '')).strip()
            segment = speech_segments_by_id.get(speech_segment_id)
            validate_story_speech_claim_binding(claim, segment, claim_id, require_speaker_visual_identity=speaker_visual_identity_required)
            if speech_segment_id in claimed_speech_segment_ids:
                raise MaterialSourceError(f'REDACTED_10267{speech_segment_id}')
            claimed_speech_segment_ids.add(speech_segment_id)
            speech_claim_ids.add(claim_id)
            if machine_assisted:
                validate_assisted_audio_edit_review(claim.get('audio_edit_review'), f'REDACTED_1958{claim_id}REDACTED_1959', segment=segment)
            else:
                validate_audio_edit_review(claim.get('audio_edit_review'), f'REDACTED_1958{claim_id}REDACTED_1959')
        elif event_type == 'visual_action':
            if source_item.get('has_person_action') is not True or not str(claim.get('visual_statement', '')).strip():
                raise MaterialSourceError(f'REDACTED_10268{claim_id}')
        else:
            raise MaterialSourceError(f'REDACTED_10269{claim_id}')
    if claimed_speech_segment_ids != selected_speech_segment_ids:
        raise MaterialSourceError('REDACTED_10270')
    facts = source_data.get('facts')
    if not isinstance(facts, dict) or set(facts) != set(FACT_GROUPS):
        raise MaterialSourceError('REDACTED_10271')
    fact_values: dict[str, str] = {}
    for group in FACT_GROUPS:
        values = facts.get(group)
        if not isinstance(values, list) or any((not isinstance(value, str) or not value.strip() for value in values)):
            raise MaterialSourceError(f'REDACTED_3493{group}REDACTED_10272')
        for fact_index, value in enumerate(values):
            fact_values[f'REDACTED_3493{group}[{fact_index}]'] = value
    fact_sources = source_data.get('fact_sources')
    if not isinstance(fact_sources, dict) or set(fact_sources) != set(fact_values):
        raise MaterialSourceError('REDACTED_10273')
    for fact_ref, refs in fact_sources.items():
        if not isinstance(refs, list) or not refs:
            raise MaterialSourceError(f'{fact_ref}REDACTED_10274')
        for ref in refs:
            ref = str(ref).strip()
            if ref.startswith('REDACTED_2230'):
                material_claim_id = ref.removeprefix('REDACTED_2230')
                if material_claim_id not in claim_ids:
                    raise MaterialSourceError(f'{fact_ref}REDACTED_10275{ref}')
                if machine_assisted and material_claim_id in speech_claim_ids:
                    raise MaterialSourceError(f'{fact_ref}REDACTED_10276')
            elif ref.startswith('REDACTED_3540'):
                if ref.removeprefix('REDACTED_3540').replace('\\', '/').casefold() in generated_approvals:
                    raise MaterialSourceError('REDACTED_10277')
                local = (package_root / ref.removeprefix('REDACTED_3540')).resolve()
                if not _inside(local, package_root) or not local.is_file():
                    raise MaterialSourceError(f'{fact_ref}REDACTED_10278{ref}')
            elif ref.startswith('REDACTED_7752'):
                if not ref.removeprefix('REDACTED_7752').strip():
                    raise MaterialSourceError(f'{fact_ref}REDACTED_10279')
            else:
                raise MaterialSourceError(f'{fact_ref}REDACTED_10280{ref}')
    valid_visual_evidence_refs = {*fact_values, *(f'REDACTED_2230{claim_id}' for claim_id in claim_ids)}
    for support_label, refs in evidence_support_rows:
        unknown = sorted(refs - valid_visual_evidence_refs)
        if unknown:
            raise MaterialSourceError(f'{support_label}REDACTED_10281{unknown}')
    receipt = {'passed': True, 'package': package_root.name, 'source_count': len(actual_paths), 'event_count': len(claims), 'speech_segment_count': len(speech_segments_by_id), 'visual_candidate_count': len(visual_candidates), 'shot_family_count': len({str(candidate.get('shot_family_id', '')).strip() for candidate in visual_candidates if isinstance(candidate, dict) and str(candidate.get('usability', '')).strip() != 'reject' and str(candidate.get('shot_family_id', '')).strip()}), 'fact_count': len(fact_values), 'voice_policy': voice_policy['mode']}
    with _MATERIAL_VALIDATION_CACHE_LOCK:
        _MATERIAL_VALIDATION_MEMORY_CACHE[cache_key] = copy.deepcopy(receipt)
    _write_persistent_validation_cache(package_root, snapshot, receipt)
    if proof_out is not None:
        proof_out.clear()
        proof_out.update({'snapshot': copy.deepcopy(snapshot), 'REDACTED_1527': copy.deepcopy(receipt)})
    return receipt

def publish_material_validation_proof(package_root: Path, source_path: Path, expected_document: dict[str, Any], proof: dict[str, Any]) -> dict[str, Any]:
    package_root = package_root.expanduser().resolve()
    source_path = source_path.expanduser().resolve()
    if not _inside(source_path, package_root) or not source_path.is_file():
        raise MaterialSourceError('REDACTED_10282')
    validated_snapshot = proof.get('snapshot')
    receipt = proof.get('REDACTED_1527')
    if not isinstance(validated_snapshot, dict) or not isinstance(receipt, dict) or receipt.get('passed') is not True or (receipt.get('package') != package_root.name):
        raise MaterialSourceError('REDACTED_10283')
    published = _read_json(source_path)
    expected = copy.deepcopy(expected_document)
    for document in (published, expected):
        workflow_receipt = document.get('REDACTED_1349')
        if isinstance(workflow_receipt, dict):
            workflow_receipt.pop('committed_modified_ns', None)
    if published != expected:
        raise MaterialSourceError('REDACTED_10284')
    published_snapshot, actual_paths = _package_source_snapshot(package_root, source_path)
    validated_inputs = {key: value for key, value in validated_snapshot.items() if key not in {'catalog', 'require_speech_story_contract'}}
    published_inputs = {key: value for key, value in published_snapshot.items() if key != 'catalog'}
    if published_inputs != validated_inputs:
        raise MaterialSourceError('REDACTED_10285')
    if int(receipt.get('source_count', -1)) != len(actual_paths):
        raise MaterialSourceError('REDACTED_10286')
    require_values = {False, bool(validated_snapshot.get('require_speech_story_contract'))}
    rebound_snapshots: dict[bool, dict[str, Any]] = {}
    for require_speech_story_contract in require_values:
        rebound_snapshot = copy.deepcopy(published_snapshot)
        rebound_snapshot['require_speech_story_contract'] = require_speech_story_contract
        rebound_snapshots[require_speech_story_contract] = rebound_snapshot
        rebound_key = _validation_cache_key(rebound_snapshot)
        with _MATERIAL_VALIDATION_CACHE_LOCK:
            _MATERIAL_VALIDATION_MEMORY_CACHE[rebound_key] = copy.deepcopy(receipt)
    _write_persistent_validation_cache(package_root, rebound_snapshots[False], receipt)
    return copy.deepcopy(receipt)

def main(argv: list[str] | None=None) -> int:
    parser = argparse.ArgumentParser(description='REDACTED_10287')
    parser.add_argument('REDACTED_1549', type=Path, required=True)
    parser.add_argument('REDACTED_1181', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        output = validate_material_source(args.package_root, args.source)
    except (MaterialSourceError, ValueError, TypeError) as exc:
        output = {'passed': False, 'errors': [str(exc)]}
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0 if output['passed'] else 2
if __name__ == '__main__':
    sys.exit(main())
