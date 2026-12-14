from __future__ import annotations
import copy
from contextlib import contextmanager
from decimal import Decimal
from enum import Enum
from functools import lru_cache
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable
VIP_MIN_READABLE_US = 1500000

def _native_text_minimum_duration_us(item: dict[str, Any]) -> int:
    minimum = int(item.get('minimum_duration_us', 0 if item.get('font_resource') else VIP_MIN_READABLE_US))
    animations = list(item.get('text_animations', []))
    if item.get('intro_animation'):
        animations.append(item['intro_animation'])
    return max(1, minimum, *(int(animation['duration_us']) for animation in animations))
try:
    from scripts.aheng_runtime import PROJECT_BUILD_MEDIA_THREADS
    from scripts.aheng_outro import outro_omitted, remove_outro_from_document
    from scripts.aheng_time import seconds_to_us, time_base_units_to_us
    from scripts.visual_framing import full_canvas_geometry, food_region
except ImportError:
    from aheng_runtime import PROJECT_BUILD_MEDIA_THREADS
    from aheng_outro import outro_omitted, remove_outro_from_document
    from aheng_time import seconds_to_us, time_base_units_to_us
    from visual_framing import full_canvas_geometry, food_region
try:
    from scripts.aheng_program_model import grouped_caption_units, MEDIA_BOUNDARY_TOLERANCE_US, NATIVE_PRIVACY_MOSAIC_STRENGTH, ProgramModelError, build_source_timeline_mapping, compile_visual_runtime_schedule, slice_source_timeline_mapping, validate_plan_program_projection
    from scripts.visual_diversity import VisualDiversityError, carrier_only_visual_indices, visible_roll_exposure, validate_plan_aroll_broll_separation, validate_visible_shot_duration
    from scripts.aheng_visual_layout import DUAL_TRACK, SINGLE_TRACK, resolve_visual_layout
except ImportError:
    from aheng_program_model import grouped_caption_units, MEDIA_BOUNDARY_TOLERANCE_US, NATIVE_PRIVACY_MOSAIC_STRENGTH, ProgramModelError, build_source_timeline_mapping, compile_visual_runtime_schedule, slice_source_timeline_mapping, validate_plan_program_projection
    from visual_diversity import VisualDiversityError, carrier_only_visual_indices, visible_roll_exposure, validate_plan_aroll_broll_separation, validate_visible_shot_duration
    from aheng_visual_layout import DUAL_TRACK, SINGLE_TRACK, resolve_visual_layout
from .native_templates import inject_native_templates
from .project_control import DraftTransaction, ProjectControlError, execute_mutation, inspect_project, recover_interrupted_new_project, write_mirrored_project
PLAN_SCHEMA_VERSION = 10
EXECUTION_PLAN_CONTRACT_VERSION = 39
BGM_GAIN_DB = -10.0
BGM_VOLUME = 10 ** (BGM_GAIN_DB / 20.0)
BGM_VOLUME_ABS_TOLERANCE = 1e-06
CAPTION_MAX_CHARS = 11
MIN_TTS_CHARS_PER_SECOND = 3.5
SLOW_NARRATIVE_TTS_MIN_CHARS_PER_SECOND = 2.5
SLOW_NARRATIVE_TTS_SPEAKERS = frozenset({'REDACTED_1', 'REDACTED_2'})
FINAL_VOICE_CLEAN_SUFFIX = '_voice_clean.wav'
FINAL_VOICE_PROCESSING_METHOD = 'REDACTED_3'
ORIGINAL_VOICE_RAW_SUFFIX = '_voice_raw.m4a'
MINIMUM_CONTENT = {'aroll': 0, 'broll': 0, 'voice': 1, 'captions': 3, 'templates': 4, 'bgm': 1, 'sfx': 2, 'effects': 1, 'color_grade': 1, 'outro': 1}
REAL_VOICE_SHORT_MINIMUM_CONTENT = {**MINIMUM_CONTENT}

@contextmanager
def _caption_resource_lock(style_id: str):
    lock_path = Path(tempfile.gettempdir()) / f'REDACTED_4{style_id}REDACTED_5'
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = lock_path.open('REDACTED_6')
    try:
        handle.seek(0, 2)
        if handle.tell() == 0:
            handle.write(b'REDACTED')
            handle.flush()
        if sys.platform == 'win32':
            import msvcrt
            deadline = time.monotonic() + 120
            while True:
                try:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise ProjectControlError('REDACTED_7')
                    time.sleep(0.1)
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
    finally:
        handle.close()

def _conversion_duration_contract(conversion_mode: str) -> Callable[[str, float, dict[str, Any] | None], bool]:
    try:
        from scripts.commercial_copy import conversion_duration_in_range
    except ImportError:
        from commercial_copy import conversion_duration_in_range
    return conversion_duration_in_range
ONE_TAKE_QUICK_MINIMUM_CONTENT = {'aroll': 1, 'broll': 0, 'voice': 1, 'captions': 3, 'templates': 0, 'bgm': 1, 'sfx': 0, 'effects': 2, 'stickers': 2, 'color_grade': 1, 'outro': 1}
ORIGINAL_VOICE_TAIL_ROUNDING_TOLERANCE_US = 150000
VIDEO_PROXY_OUTPUT_FRAME_TOLERANCE_US = 40000
VIDEO_PROXY_IMPORT_TAIL_MARGIN_US = 100000
COVER_SERIES_ID = 'REDACTED_8'
COLOR_GRADE_BASIC_PARAMS = ('exposure', 'brightness', 'contrast', 'highlights', 'shadows', 'temperature', 'tint', 'saturation', 'fade', 'sharpen', 'vignette', 'grain')
QUALITY_DIAGNOSIS_FIELDS = ('resolution', 'detail', 'noise_or_compression', 'motion')
QUALITY_DECISIONS = {'none', 'jianying_native', 'external_intermediate'}
JIANYYING_ENHANCE_LEVELS = {'off', 'HD', 'UHD', 'REDACTED_9'}

def _filter_intensity_for_vendor(value: Any) -> float:
    intensity = float(value)
    if not 0.0 < intensity <= 1.0:
        raise ProjectControlError('REDACTED_10')
    return intensity * 100.0

def _validate_color_grade(value: Any, label: str) -> dict[str, Any]:
    grade = _require_object(value, label)
    reference = _require_object(grade.get('reference'), f'{label}REDACTED_11')
    if not str(reference.get('source', '')).strip():
        raise ProjectControlError(f'{label}REDACTED_12')
    if not str(reference.get('target_look', '')).strip():
        raise ProjectControlError(f'{label}REDACTED_13')
    timestamp_us = reference.get('timestamp_us')
    if timestamp_us is not None:
        _positive_int(timestamp_us, f'{label}REDACTED_14', allow_zero=True)
    diagnosis = _require_object(grade.get('diagnosis'), f'{label}REDACTED_15')
    for field in ('exposure', 'white_balance', 'tonal_range', 'subject'):
        if not str(diagnosis.get(field, '')).strip():
            raise ProjectControlError(f'{label}REDACTED_16{field}REDACTED_17')
    adjustments = _require_object(grade.get('adjustments'), f'{label}REDACTED_18')
    missing = [field for field in COLOR_GRADE_BASIC_PARAMS if field not in adjustments]
    if missing:
        raise ProjectControlError(f'{label}REDACTED_19' + ', '.join(missing))
    for field in COLOR_GRADE_BASIC_PARAMS:
        raw_value = adjustments[field]
        if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
            raise ProjectControlError(f'{label}REDACTED_20{field}REDACTED_21')
        if not -100.0 <= float(raw_value) <= 100.0:
            raise ProjectControlError(f'{label}REDACTED_20{field}REDACTED_22')
    for advanced_name in ('hsl', 'curves', 'color_wheels'):
        advanced = grade.get(advanced_name)
        if advanced is not None and (not isinstance(advanced, (dict, list))):
            raise ProjectControlError(f'{label}.{advanced_name}REDACTED_23')
    filter_spec = grade.get('filter')
    if filter_spec is not None:
        filter_spec = _require_object(filter_spec, f'{label}REDACTED_24')
        if not str(filter_spec.get('name', '')).strip():
            raise ProjectControlError(f'{label}REDACTED_25')
        if not str(filter_spec.get('reason', '')).strip():
            raise ProjectControlError(f'{label}REDACTED_26')
        intensity = float(filter_spec.get('intensity', -1.0))
        if not 0.0 <= intensity <= 1.0:
            raise ProjectControlError(f'{label}REDACTED_27')
    return grade

def _validate_quality_enhancement(value: Any, label: str, visual_path: Any, source_path: Any | None=None) -> dict[str, Any]:
    enhancement = _require_object(value, label)
    diagnosis = _require_object(enhancement.get('diagnosis'), f'{label}REDACTED_15')
    for field in QUALITY_DIAGNOSIS_FIELDS:
        if not str(diagnosis.get(field, '')).strip():
            raise ProjectControlError(f'{label}REDACTED_16{field}REDACTED_17')
    decision = str(enhancement.get('decision', '')).strip()
    if decision not in QUALITY_DECISIONS:
        raise ProjectControlError(f"{label}REDACTED_28{', '.join(sorted(QUALITY_DECISIONS))}")
    if not str(enhancement.get('reason', '')).strip():
        raise ProjectControlError(f'{label}REDACTED_29')
    qa = _require_object(enhancement.get('qa'), f'{label}REDACTED_30')
    if qa.get('review_scale_percent') != 100:
        raise ProjectControlError(f'{label}REDACTED_31')
    if qa.get('check_temporal_consistency') is not True:
        raise ProjectControlError(f'{label}REDACTED_32')
    artifact_checks = _require_list(qa.get('artifact_checks'), f'{label}REDACTED_33')
    required_checks = {'text', 'food_texture', 'skin', 'halos', 'tile_seams', 'flicker_or_ghosting'}
    if not required_checks.issubset({str(item) for item in artifact_checks}):
        raise ProjectControlError(f"{label}REDACTED_34{', '.join(sorted(required_checks))}")
    native = _require_object(enhancement.get('jianying'), f'{label}REDACTED_35')
    enhance_quality = str(native.get('enhance_quality', ''))
    if enhance_quality not in JIANYYING_ENHANCE_LEVELS:
        raise ProjectControlError(f'{label}REDACTED_36')
    native_fields = ('reduce_image_noise', 'remove_flicker', 'stabilize', 'ai_frame_interpolation')
    for field in native_fields:
        if not isinstance(native.get(field), bool):
            raise ProjectControlError(f'{label}REDACTED_37{field}REDACTED_38')
    native_active = enhance_quality != 'off' or any((native[field] for field in native_fields))
    if decision == 'none' and native_active:
        raise ProjectControlError(f'{label}REDACTED_39')
    if decision == 'jianying_native' and (not native_active):
        raise ProjectControlError(f'{label}REDACTED_40')
    external = enhancement.get('external')
    if decision != 'external_intermediate':
        if external is not None:
            raise ProjectControlError(f'{label}REDACTED_41')
        return enhancement
    if native_active:
        raise ProjectControlError(f'{label}REDACTED_42')
    external = _require_object(external, f'{label}REDACTED_43')
    for field in ('source_path', 'output_path', 'engine', 'model'):
        if not str(external.get(field, '')).strip():
            raise ProjectControlError(f'{label}REDACTED_44{field}REDACTED_17')
    scale = external.get('scale')
    if isinstance(scale, bool) or scale not in {2, 3, 4}:
        raise ProjectControlError(f'{label}REDACTED_45')
    planned_path = Path(str(visual_path)).expanduser().resolve()
    output_path = Path(str(external['output_path'])).expanduser().resolve()
    if planned_path != output_path:
        raise ProjectControlError(f'{label}REDACTED_46')
    if 'REDACTED_47' not in output_path.parts or 'REDACTED_48' in output_path.parts:
        raise ProjectControlError(f'{label}REDACTED_49')
    if Path(str(external['source_path'])).expanduser().resolve() != Path(str(source_path or visual_path)).expanduser().resolve():
        raise ProjectControlError(f'{label}REDACTED_50')
    return enhancement

class _JianYingColorKeyframeProperty(Enum):
    highlights = 'REDACTED_51'
    shadows = 'REDACTED_52'
    temperature = 'REDACTED_53'
    tint = 'KFTypeTone'
    sharpen = 'REDACTED_54'
    vignette = 'REDACTED_55'
    grain = 'REDACTED_56'

def _apply_native_color_adjustments(segment: Any, color_grade: dict[str, Any], draft_module: Any, *, speed_curve=None) -> None:
    adjustments = _require_object(color_grade.get('adjustments'), 'visual.color_grade.adjustments')
    property_map = {'brightness': draft_module.KeyframeProperty.brightness, 'contrast': draft_module.KeyframeProperty.contrast, 'saturation': draft_module.KeyframeProperty.saturation, 'highlights': _JianYingColorKeyframeProperty.highlights, 'shadows': _JianYingColorKeyframeProperty.shadows, 'temperature': _JianYingColorKeyframeProperty.temperature, 'tint': _JianYingColorKeyframeProperty.tint, 'sharpen': _JianYingColorKeyframeProperty.sharpen, 'vignette': _JianYingColorKeyframeProperty.vignette, 'grain': _JianYingColorKeyframeProperty.grain}
    curves = color_grade.get('keyframes', {})
    if any((name not in property_map for name in curves)):
        raise ProjectControlError('REDACTED_57')
    for name, property_type in property_map.items():
        points = {0: float(adjustments[name])}
        for point in curves.get(name, []):
            offset, value = (point['offset_us'], point['value'])
            if type(offset) is not int or offset < 0 or type(value) not in (int, float) or (not -100 <= value <= 100):
                raise ProjectControlError('REDACTED_58')
            offset = min(offset, int(segment.target_timerange.duration))
            points[offset] = float(value)
        for offset, value in sorted(points.items()):
            native_offset = _reiyo_source_keyframe_time(segment, offset, speed_curve=speed_curve) if name in curves else offset
            divisor = 50.0 if name in {'contrast', 'saturation', 'highlights', 'shadows', 'temperature', 'vignette'} else 100.0
            segment.add_keyframe(property_type, native_offset, value / divisor)
    filter_spec = color_grade.get('filter')
    if filter_spec is None:
        return
    filter_spec = _require_object(filter_spec, 'visual.color_grade.filter')
    if float(filter_spec.get('intensity', 0.0)) == 0.0:
        return
    enum_value = draft_module.FilterType.from_name(str(filter_spec['name']))
    if enum_value is None:
        raise ProjectControlError(f"REDACTED_59{filter_spec['name']}")
    segment.add_filter(enum_value, intensity=_filter_intensity_for_vendor(filter_spec['intensity']))

def _apply_bgm_ducking(segment: Any, item: dict[str, Any], node_ranges: list[dict[str, Any]], *, start_us: int, duration_us: int) -> None:
    ducking = item.get('ducking')
    if ducking is None:
        return
    ducking = _require_object(ducking, 'bgm.ducking')
    if str(ducking.get('mode', 'voice_anchor')) != 'voice_anchor':
        raise ProjectControlError('REDACTED_60')
    duck_db = float(ducking.get('duck_db', -12.0))
    attack_us = int(ducking.get('attack_us', 150000))
    release_us = int(ducking.get('release_us', 250000))
    if not -30.0 <= duck_db <= 0.0:
        raise ProjectControlError('REDACTED_61')
    if not 0 <= attack_us <= 2000000 or not 0 <= release_us <= 2000000:
        raise ProjectControlError('REDACTED_62')
    base_volume = float(item.get('volume', 1.0))
    ducked_volume = base_volume * 10 ** (duck_db / 20.0)
    clip_end_us = start_us + duration_us
    points: dict[int, float] = {0: base_volume, duration_us: base_volume}
    for node_range in node_ranges:
        if node_range.get('voice_mode') == 'silent':
            continue
        anchor_start = max(start_us, int(node_range['start_us']))
        anchor_end = min(clip_end_us, int(node_range['start_us']) + int(node_range['duration_us']))
        if anchor_end <= anchor_start:
            continue
        points[max(0, anchor_start - attack_us - start_us)] = base_volume
        points[anchor_start - start_us] = ducked_volume
        points[anchor_end - start_us] = ducked_volume
        points[min(duration_us, anchor_end + release_us - start_us)] = base_volume
    for time_offset, volume in sorted(points.items()):
        segment.add_keyframe(_reiyo_source_keyframe_time(segment, time_offset), volume)

def _validate_bgm_mix_contract(item: dict[str, Any], label: str='bgm') -> None:
    try:
        gain_db = float(item['gain_db'])
        volume = float(item['volume'])
    except (KeyError, TypeError, ValueError) as exc:
        raise ProjectControlError(f'{label}REDACTED_63{BGM_GAIN_DB:g}REDACTED_64') from exc
    if not math.isclose(gain_db, BGM_GAIN_DB, rel_tol=0.0, abs_tol=1e-09):
        raise ProjectControlError(f'{label}REDACTED_65{BGM_GAIN_DB:g}REDACTED_66')
    if not math.isclose(volume, BGM_VOLUME, rel_tol=0.0, abs_tol=BGM_VOLUME_ABS_TOLERANCE):
        raise ProjectControlError(f'{label}REDACTED_67{BGM_GAIN_DB:g}REDACTED_68{BGM_VOLUME:.9f})')
    if item.get('ducking') is not None:
        raise ProjectControlError(f'{label}REDACTED_69{BGM_GAIN_DB:g}REDACTED_70')
LOCAL_STICKER_TRACK_SUFFIXES = {'static_image': '_local_image', 'animated': '_local_animation'}
DEFAULT_TRACKS = {'aroll': 'REDACTED_71', 'broll': 'REDACTED_72', 'voice': 'REDACTED_73', 'sfx': 'REDACTED_74', 'captions': 'REDACTED_75', 'templates': 'REDACTED_76', 'bilingual_titles': 'REDACTED_77', 'bgm': 'REDACTED_78', 'privacy': 'REDACTED_79', 'effects': 'REDACTED_80', 'stickers': 'REDACTED_81'}
EXPRESSION_TITLE_TRACK_PREFIX = 'REDACTED_82'
NATIVE_TEMPLATE_TRACK_PREFIX = 'REDACTED_83'
PICTURE_WINDOW_TRACK_PREFIX = 'picture_window_'
PACKAGING_LANDING_TARGET = {'sfx': 4, 'effects': 4, 'stickers': 4, 'emphasis': 4}
FRAMING_EFFECT_RESOURCES = frozenset({'REDACTED_84', 'REDACTED_85'})

def expressive_effect_resource(item):
    resource = str((item.get('effect_resource') or {}).get('id') or item.get('resource_id') or '')
    return resource if resource and resource not in FRAMING_EFFECT_RESOURCES else None

def count_expressive_effect_landings(landings):
    by_resource = {}
    for resource, start in landings:
        if resource:
            by_resource.setdefault(resource, set()).add(start)
    starts = set().union(*by_resource.values()) if by_resource else set()
    return min(len(starts), sum((min(2, len(values)) for values in by_resource.values())))

def validate_packaging_landings(plan, document=None):
    targets = plan.get('project', {}).get('packaging_landing_targets')
    if targets is None:
        return
    if targets != PACKAGING_LANDING_TARGET:
        raise ProjectControlError('REDACTED_86')
    packaging = plan['packaging']
    planned_effects = [(expressive_effect_resource(item), (item.get('node'), item.get('start_us', item.get('offset_us', 0)))) for item in packaging.get('effects', []) if int(item.get('duration_us', 0)) > 0]
    marks = packaging.get('sentence_accents', {}).get('rows', [])
    for mark in marks:
        sound, effect = (mark['sound'], mark['effect'])
        if not sound.get('path') or not Path(sound['path']).is_file() or min(sound['duration_us'], effect['duration_us']) <= 0 or (not sound['start_us'] <= mark['land_us'] < sound['start_us'] + sound['duration_us']) or (effect['start_us'] != mark['land_us']) or (not expressive_effect_resource(effect)):
            raise ProjectControlError('REDACTED_87')
        planned_effects.append((expressive_effect_resource(effect), (None, mark['land_us'])))
    if document is None:
        rows = {key: packaging.get(key, []) for key in ('sfx', 'stickers')}
        rows['sfx'] = rows['sfx'] + [m['sound'] for m in marks]
        rows['emphasis'] = packaging.get('native_templates', {}).get('items', [])
        counts = {key: len({(item.get('node'), item.get('start_us', item.get('offset_us', 0))) for item in items if int(item.get('duration_us', 0)) > 0}) for key, items in rows.items()}
        counts['effects'] = count_expressive_effect_landings(planned_effects)
    else:
        prefixes = {'sfx': (DEFAULT_TRACKS['sfx'],), 'stickers': (DEFAULT_TRACKS['stickers'],), 'emphasis': (DEFAULT_TRACKS['templates'], NATIVE_TEMPLATE_TRACK_PREFIX)}
        counts = {key: len({int(segment['target_timerange'].get('start', 0)) for track in document['tracks'] if track.get('name', '').startswith(names) for segment in track['segments'] if segment['target_timerange']['duration'] > 0}) for key, names in prefixes.items()}
        planned_resources = {resource for resource, _ in planned_effects if resource}
        native_resources = {item['id']: resource for item in document['materials'].get('video_effects', []) if (resource := expressive_effect_resource(item)) in planned_resources}
        counts['effects'] = count_expressive_effect_landings(((native_resources.get(segment.get('material_id')), int(segment['target_timerange']['start'])) for track in document['tracks'] if track.get('name', '').startswith(DEFAULT_TRACKS['effects']) for segment in track['segments'] if segment['target_timerange']['duration'] > 0))
    missing = [f'{key}={counts[key]}/{target}' for key, target in targets.items() if counts[key] < target]
    if missing:
        raise ProjectControlError('REDACTED_88' + 'REDACTED_89'.join(missing))

def locked_caption_count(plan):
    nodes = plan.get('nodes', [])
    if not plan.get('project', {}).get('cloud_cut_operation_id') or len(nodes) != 1 or (not 0 < nodes[0]['voice']['duration_us'] < 10000000) or (nodes[0]['voice']['mode'] != 'tts'):
        return None
    if not _validated_cloud_cut_locked_copy(plan, nodes):
        return None
    pkg = plan['package']
    source = Path(pkg['root']) / 'REDACTED_90' / (pkg['slot'] + '_copy.json')
    beats = json.loads(source.read_text(encoding='utf8'))['beats']
    if len(beats) != 1 or beats[0]['text'] != nodes[0]['text']:
        return None
    units = beats[0].get('caption_units') or []
    if not units or any((not isinstance(x, str) or not x.strip() for x in units)):
        return None
    if ''.join(''.join(units).split()) != ''.join(beats[0]['text'].split()):
        return None
    return len(units)

def minimum_content_for_profile(one_take_original_only: bool, conversion_mode: str | None=None, expression_method: str='', expression_timing_policy: str='', locked_units: int | None=None) -> dict[str, int]:
    if conversion_mode == 'no_narration_reference':
        return {**MINIMUM_CONTENT, 'voice': 0, 'captions': 0, 'templates': 0, 'effects': 0, 'sfx': 0, 'broll': 0}
    if one_take_original_only:
        minimum = ONE_TAKE_QUICK_MINIMUM_CONTENT
    elif conversion_mode == 'real_voice_short_conversion':
        minimum = REAL_VOICE_SHORT_MINIMUM_CONTENT
    else:
        minimum = MINIMUM_CONTENT
    if type(locked_units) is int and locked_units > 0:
        minimum = {**minimum, 'captions': min(minimum['captions'], locked_units)}
    if expression_timing_policy == 'reference_context_v1':
        return {**minimum, 'templates': 0, 'effects': 0, 'sfx': 0}
    if expression_method == 'reference_cut_sheet_v1':
        return {**minimum, 'templates': 0, 'effects': 0, 'sfx': 1}
    if expression_method == 'reiyo_expression_v1':
        return {**minimum, 'templates': 0, 'effects': 0, 'sfx': 1}
    return minimum

def readable_template_minimum(nodes: list[dict[str, Any]], configured: int) -> int:
    capacity = sum((int(node.get('voice', {}).get('duration_us', 0)) // VIP_MIN_READABLE_US for node in nodes if node.get('voice', {}).get('mode') != 'location_sound'))
    return min(int(configured), capacity)

def _production_gate(package_root: Path, operation: str) -> Any:
    try:
        from scripts.content_package_gate import guard_package_path
    except ImportError:
        from content_package_gate import guard_package_path
    return guard_package_path(package_root, operation)

def _production_register(package: str, slot: str, draft_dir: Path, transaction_dir: Path) -> Any:
    try:
        from scripts.content_package_gate import register_jianying_project
    except ImportError:
        from content_package_gate import register_jianying_project
    return register_jianying_project(package, slot, draft_dir, transaction_dir=transaction_dir)

def _require_object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ProjectControlError(f'{label}REDACTED_91')
    return value

def _require_list(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise ProjectControlError(f'{label}REDACTED_92')
    return value

def _positive_int(value: Any, label: str, *, allow_zero: bool=False) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < (0 if allow_zero else 1):
        qualifier = 'REDACTED_93' if allow_zero else 'positive'
        raise ProjectControlError(f'{label}REDACTED_94{qualifier}REDACTED_95')
    return value

def _validate_package_brand_and_outro(plan: dict[str, Any], package: dict[str, Any], *, validated_story: dict[str, Any] | None=None, validated_copy: dict[str, Any] | None=None, validated_materials: dict[str, Any] | None=None, copy_receipt_prevalidated: bool=False) -> None:
    package_name = str(package['name']).strip()
    package_root = Path(str(package['root'])).expanduser()
    if not package_root.is_absolute():
        raise ProjectControlError('REDACTED_96')
    package_root = package_root.resolve()
    if package_root.name != package_name:
        raise ProjectControlError('REDACTED_97')
    slot = str(package['slot']).strip().upper()
    story_path = package_root / 'REDACTED_98' / f'{slot}_story.json'
    copy_path = package_root / 'REDACTED_90' / f'{slot}_copy.json'
    materials_path = package_root / 'REDACTED_98' / 'materials.json'
    try:
        copy = validated_copy if isinstance(validated_copy, dict) else json.loads(copy_path.read_text(encoding='utf-8-sig'))
        try:
            from scripts.aheng_stage_contracts import locked_script_source, assert_current_stage
        except ImportError:
            from aheng_stage_contracts import locked_script_source, assert_current_stage
        if locked_script_source(copy):
            if not copy_receipt_prevalidated:
                assert_current_stage(package_root, 'copy', slot)
            story = {'package_name': package_name}
        else:
            story = validated_story if isinstance(validated_story, dict) else json.loads(story_path.read_text(encoding='utf-8-sig'))
        materials = validated_materials if isinstance(validated_materials, dict) else json.loads(materials_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ProjectControlError(f'REDACTED_99{exc}') from exc
    story_package_name = str(story.get('package_name') or story.get('brand', '')).strip() if isinstance(story, dict) else ''
    if not isinstance(story, dict) or story_package_name != package_name:
        raise ProjectControlError('REDACTED_100')
    if not isinstance(copy, dict):
        raise ProjectControlError('REDACTED_101')
    if not isinstance(materials, dict) or str(materials.get('package', '')).strip() != package_name:
        raise ProjectControlError('REDACTED_102')
    packaging = _require_object(plan.get('packaging'), 'packaging')
    cover = _require_object(packaging.get('cover'), 'packaging.cover')
    brand_label = package_name if cover.get('mode') == 'standalone_asset' or cover.get('enabled') is False else str(cover.get('brand_label', '')).strip()
    if not brand_label and cover.get('mode') != 'observed_subject_v1':
        raise ProjectControlError('REDACTED_103')
    if cover.get('mode') == 'standalone_asset':
        pass
    elif cover.get('enabled') is False:
        try:
            from scripts.aheng_cover import validate_cover_omission
        except ImportError:
            from aheng_cover import validate_cover_omission
        validate_cover_omission(package_root, slot, cover)
    elif cover.get('mode') in {'eyewear_product_v1', 'observed_subject_v1'}:
        try:
            from scripts.aheng_product_cover import validate
        except ImportError:
            from aheng_product_cover import validate
        validate(package_root, slot, cover)
    elif cover.get('mode') == 'user_selected_image':
        try:
            from scripts.aheng_cover import validate_selected_cover
        except ImportError:
            from aheng_cover import validate_selected_cover
        validate_selected_cover(package_root, slot, cover)
    else:
        layout_reference = _require_object(cover.get('layout_reference'), 'packaging.cover.layout_reference')
        expected_layout_reference = (Path(__file__).resolve().parents[2] / 'assets' / 'cover' / 'REDACTED_104').resolve()
        actual_layout_reference = Path(str(layout_reference.get('path', ''))).expanduser().resolve()
        if actual_layout_reference != expected_layout_reference:
            raise ProjectControlError(f'REDACTED_105{expected_layout_reference}')
        if not actual_layout_reference.is_file():
            raise ProjectControlError(f'REDACTED_106{actual_layout_reference}')
        layout_state = actual_layout_reference.stat()
        if int(layout_reference.get('bytes', -1)) != int(layout_state.st_size) or int(layout_reference.get('modified_ns', -1)) != int(layout_state.st_mtime_ns):
            raise ProjectControlError('REDACTED_107')
        if layout_reference.get('composition') != 'a_cover_left_text_right_person_bottom_food_spread' or layout_reference.get('required_as_imagegen_input') is not True:
            raise ProjectControlError('REDACTED_108')
        series_template = _require_object(cover.get('series_template'), 'packaging.cover.series_template')
        expected_series_template = (Path(__file__).resolve().parents[2] / 'assets' / 'cover' / 'REDACTED_109').resolve()
        actual_series_template = Path(str(series_template.get('path', ''))).expanduser().resolve()
        if actual_series_template != expected_series_template:
            raise ProjectControlError('REDACTED_110')
        if not actual_series_template.is_file():
            raise ProjectControlError(f'REDACTED_111{actual_series_template}')
        series_state = actual_series_template.stat()
        if int(series_template.get('bytes', -1)) != int(series_state.st_size) or int(series_template.get('modified_ns', -1)) != int(series_state.st_mtime_ns) or series_template.get('series_id') != COVER_SERIES_ID:
            raise ProjectControlError('REDACTED_112')
        try:
            current_series = json.loads(actual_series_template.read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ProjectControlError('REDACTED_113') from exc
        if not isinstance(current_series, dict) or current_series.get('schema_version') != 1 or current_series.get('series_id') != COVER_SERIES_ID:
            raise ProjectControlError('REDACTED_114')
        expected_series_contract = {key: current_series[key] for key in ('canvas', 'locked_style', 'variable_slots', 'qa')}
        if cover.get('series_contract') != expected_series_contract:
            raise ProjectControlError('REDACTED_115')
        if cover.get('generation_scope') != current_series.get('generation_prompt'):
            raise ProjectControlError('REDACTED_116')
        template_text = _require_object(cover.get('template_text'), 'packaging.cover.template_text')
        expected_template_text = {'value_kicker': str(cover.get('headline', '')), 'main_headline': str(cover.get('subtitle', '')), 'store_label': brand_label}
        if template_text != expected_template_text or not str(template_text.get('store_label', '')).strip():
            raise ProjectControlError('REDACTED_117')

    def all_strings(value: Any) -> list[str]:
        if isinstance(value, str):
            return [value]
        if isinstance(value, dict):
            return [text for child in value.values() for text in all_strings(child)]
        if isinstance(value, list):
            return [text for child in value for text in all_strings(child)]
        return []

    def normalized_identity(value: str) -> str:
        return ''.join(re.findall('REDACTED_118', value)).casefold()
    normalized_label = normalized_identity(brand_label)
    current_brand_evidence = [str(story.get('brand', '')), *all_strings(story.get('facts', {})), str(copy.get('script', '')), *all_strings(copy.get('beats', [])), *all_strings(copy.get('overlays', [])), *[str(candidate.get('store_identity_review', {}).get('visible_store_name', '')) for candidate in materials.get('visual_candidates', []) if isinstance(candidate, dict) and isinstance(candidate.get('store_identity_review'), dict)]]
    supported_joint_brand = bool(normalized_label) and any((normalized_label in normalized_identity(text) for text in current_brand_evidence))
    if cover.get('mode') != 'observed_subject_v1' and brand_label != package_name and (not supported_joint_brand):
        try:
            from scripts.aheng_cover import _cover_text, fixed_cover_text_matches_current, CoverError
        except ImportError:
            from aheng_cover import _cover_text, fixed_cover_text_matches_current, CoverError
        try:
            supported_joint_brand = fixed_cover_text_matches_current(package_root, slot, materials, _cover_text(story, copy, materials), plan_cover=cover)
        except (CoverError, OSError, ValueError, KeyError) as exc:
            raise ProjectControlError(f'REDACTED_119{exc}') from exc
    if cover.get('mode') != 'observed_subject_v1' and brand_label != package_name and (not supported_joint_brand):
        raise ProjectControlError('REDACTED_120')
    if outro_omitted(plan):
        return
    outro = _require_object(packaging.get('outro'), 'packaging.outro')
    outro_path = Path(str(outro.get('path', ''))).expanduser()
    if not outro_path.is_absolute():
        raise ProjectControlError('REDACTED_121')
    outro_path = outro_path.resolve()
    standard_brand_outro = (Path(__file__).resolve().parents[2] / 'assets' / 'brand' / 'REDACTED_122').resolve()
    try:
        relative_outro = outro_path.relative_to(package_root).as_posix().casefold()
    except ValueError:
        if outro_path != standard_brand_outro and normalized_label not in normalized_identity(outro_path.stem):
            raise ProjectControlError('REDACTED_123')
    else:
        reviewed_sources = {str(item.get('file') or item.get('path') or '').strip().replace('\\', '/').casefold() for item in materials.get('materials', []) if isinstance(item, dict) and item.get('reviewed_full_normal_speed') is True}
        if relative_outro not in reviewed_sources:
            raise ProjectControlError('REDACTED_124')

def _rhythm_grid_us(rhythm: dict[str, Any]) -> float:
    bpm = rhythm.get('bpm')
    if isinstance(bpm, bool) or not isinstance(bpm, (int, float)) or float(bpm) <= 0:
        raise ProjectControlError('REDACTED_125')
    subdivision = rhythm.get('subdivision')
    if isinstance(subdivision, bool) or not isinstance(subdivision, int) or subdivision <= 0:
        raise ProjectControlError('REDACTED_126')
    return 60000000 / float(bpm) / int(subdivision)

def _duration_for_rhythm_units(rhythm: dict[str, Any], units: int) -> int:
    _positive_int(units, 'voice.target_units')
    return round(_rhythm_grid_us(rhythm) * units)

def _silent_node_duration(voice: dict[str, Any], rhythm: dict[str, Any]) -> int:
    if voice.get('duration_source') == 'authored_visual_segment':
        return _positive_int(voice.get('duration_us'), 'REDACTED_127')
    return _duration_for_rhythm_units(rhythm, int(voice.get('target_units', 0)))

def _next_spoken_node_start(node_end_us: int, rhythm: dict[str, Any]) -> int:
    return node_end_us + int(rhythm.get('min_gap_us', 0))

def _probe_media_duration_us(path: Path) -> int:
    path = path.expanduser().resolve()
    stat = path.stat()
    return _cached_media_duration_us(path, stat.st_size, stat.st_mtime_ns)

@lru_cache(maxsize=512)
def _cached_media_duration_us(path: Path, size: int, modified_ns: int) -> int:
    ffprobe = shutil.which('ffprobe')
    if not ffprobe:
        raise ProjectControlError('REDACTED_128')
    completed = subprocess.run([ffprobe, 'REDACTED_129', 'error', 'REDACTED_130', 'REDACTED_131', 'REDACTED_132', 'json', str(path)], capture_output=True, text=True, encoding='utf-8', errors='replace', check=False)
    if completed.returncode != 0:
        raise ProjectControlError(f'REDACTED_133{path}: {completed.stderr.strip()}')
    try:
        payload = json.loads(completed.stdout)
        values = [payload.get('format', {}).get('duration')]
        values.extend((stream.get('duration') for stream in payload.get('streams', [])))
        durations = [float(value) for value in values if value not in (None, 'REDACTED_134')]
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ProjectControlError(f'REDACTED_135{path}') from exc
    if not durations or max(durations) <= 0:
        raise ProjectControlError(f'REDACTED_136{path}')
    current = path.stat()
    if (current.st_size, current.st_mtime_ns) != (size, modified_ns):
        raise ProjectControlError(f'REDACTED_137{path}')
    return seconds_to_us(max(durations))

def _probe_max_internal_silence_us(path: Path, duration_us: int) -> int:
    path = path.expanduser().resolve()
    stat = path.stat()
    return _cached_max_internal_silence_us(path, stat.st_size, stat.st_mtime_ns, duration_us)

@lru_cache(maxsize=512)
def _cached_max_internal_silence_us(path: Path, size: int, modified_ns: int, duration_us: int) -> int:
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise ProjectControlError('REDACTED_138')
    try:
        from scripts.content_package_gate import guard_ffmpeg_output
    except ImportError:
        from content_package_gate import guard_ffmpeg_output
    null_output = guard_ffmpeg_output(Path.cwd() / 'REDACTED_139', 'qa_proxy')
    completed = subprocess.run([ffmpeg, 'REDACTED_140', 'REDACTED_141', 'REDACTED_142', str(path), 'REDACTED_143', 'REDACTED_144', 'REDACTED_145', 'null', str(null_output)], capture_output=True, text=True, encoding='utf-8', errors='replace', check=False)
    if completed.returncode != 0:
        raise ProjectControlError(f'REDACTED_146{path}: {completed.stderr.strip()}')
    intervals: list[tuple[float, float]] = []
    start: float | None = None
    for line in completed.stderr.splitlines():
        match_start = re.search('REDACTED_147', line)
        if match_start:
            start = float(match_start.group(1))
        match_end = re.search('REDACTED_148', line)
        if match_end and start is not None:
            intervals.append((start, float(match_end.group(1))))
            start = None
    duration_seconds = duration_us / 1000000
    internal = [max(0.0, end - begin) for begin, end in intervals if begin > 0.05 and end < duration_seconds - 0.05]
    current = path.stat()
    if (current.st_size, current.st_mtime_ns) != (size, modified_ns):
        raise ProjectControlError(f'REDACTED_149{path}')
    return seconds_to_us(max(internal, default=0.0))

def _measure_tts_delivery(text: str, actual_duration_us: int, max_internal_pause_us: int, minimum_chars_per_second: float=MIN_TTS_CHARS_PER_SECOND) -> dict[str, Any]:
    spoken_chars = len(re.findall('REDACTED_118', text))
    actual_chars_per_second = spoken_chars / (actual_duration_us / 1000000)
    if actual_chars_per_second < minimum_chars_per_second:
        raise ProjectControlError(f'REDACTED_150{minimum_chars_per_second}REDACTED_151{actual_chars_per_second:.3f}')
    return {'spoken_chars': spoken_chars, 'actual_chars_per_second': round(actual_chars_per_second, 3), 'minimum_chars_per_second': minimum_chars_per_second, 'max_internal_pause_us': max_internal_pause_us}

def _tts_minimum_chars_per_second(speaker: str, backend: str='') -> float:
    if backend == 'REDACTED_152':
        return 0.0
    if str(speaker).strip() in SLOW_NARRATIVE_TTS_SPEAKERS:
        return SLOW_NARRATIVE_TTS_MIN_CHARS_PER_SECOND
    return MIN_TTS_CHARS_PER_SECOND

def _thought_group_filtergraph(group_count: int, inter_group_pause_us: int) -> str:
    if group_count <= 0:
        raise ProjectControlError('REDACTED_153')
    if inter_group_pause_us < 0:
        raise ProjectControlError('REDACTED_154')
    if group_count == 1:
        return 'REDACTED_155'
    pause_seconds = inter_group_pause_us / 1000000
    filters: list[str] = []
    labels: list[str] = []
    for group_index in range(group_count):
        label = f'g{group_index}'
        operation = f'REDACTED_156{pause_seconds:.6f}' if group_index + 1 < group_count else 'anull'
        filters.append(f'[{group_index}REDACTED_157{operation}[{label}]')
        labels.append(f'[{label}]')
    filters.append(f"{''.join(labels)}REDACTED_158{group_count}REDACTED_159")
    return ';'.join(filters)

def _assemble_pre_generated_tts_groups(group_paths: list[Path], output_path: Path, inter_group_pause_us: int, node_index: int) -> list[Path]:
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise ProjectControlError('REDACTED_160')
    try:
        from scripts.content_package_gate import guard_ffmpeg_output
    except ImportError:
        from content_package_gate import guard_ffmpeg_output
    output_path = guard_ffmpeg_output(output_path, 'audio_preprocess')
    output_path.parent.mkdir(parents=True, exist_ok=True)
    normalized_paths: list[Path] = []
    trim = 'REDACTED_161'
    for group_index, source in enumerate(group_paths):
        normalized = output_path.with_name(f'.{output_path.stem}REDACTED_162{group_index:02d}REDACTED_163')
        normalized = guard_ffmpeg_output(normalized, 'audio_preprocess')
        completed = subprocess.run([ffmpeg, 'REDACTED_140', 'REDACTED_164', 'error', 'REDACTED_165', 'REDACTED_142', str(source), 'REDACTED_143', trim, 'REDACTED_166', 'pcm_s16le', str(normalized)], capture_output=True, text=True, encoding='utf-8', errors='replace', check=False)
        if completed.returncode != 0 or not normalized.is_file():
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_168{group_index}REDACTED_169{completed.stderr.strip()}')
        normalized_paths.append(normalized)
    command = [ffmpeg, 'REDACTED_140', 'REDACTED_164', 'error', 'REDACTED_165']
    for path in normalized_paths:
        command.extend(['REDACTED_142', str(path)])
    filtergraph = _thought_group_filtergraph(len(normalized_paths), inter_group_pause_us)
    command.extend(['REDACTED_170', filtergraph, 'REDACTED_171', 'REDACTED_172', 'REDACTED_166', 'pcm_s16le', str(output_path)])
    completed = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace', check=False)
    if completed.returncode != 0 or not output_path.is_file():
        raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_173{completed.stderr.strip()}')
    return normalized_paths
_STREAM_BOUNDS_CACHE: dict[tuple[str, int, int], dict[str, tuple[int, int]]] = {}

def _probe_media_stream_bounds_us(path: Path, *, require_audio: bool=True) -> dict[str, tuple[int, int]]:
    path = path.resolve()
    stat = path.stat()
    identity = (str(path), stat.st_size, stat.st_mtime_ns)
    cached = _STREAM_BOUNDS_CACHE.get(identity)
    if cached is not None and (not require_audio or 'audio' in cached):
        return dict(cached)
    ffprobe = shutil.which('ffprobe')
    if not ffprobe:
        raise ProjectControlError('REDACTED_174')
    completed = subprocess.run([ffprobe, 'REDACTED_129', 'error', 'REDACTED_130', 'REDACTED_175', 'REDACTED_132', 'json', str(path)], capture_output=True, text=True, encoding='utf-8', errors='replace', check=False)
    if completed.returncode != 0:
        raise ProjectControlError(f'REDACTED_176{path}: {completed.stderr.strip()}')
    try:
        payload = json.loads(completed.stdout)
        bounds: dict[str, tuple[int, int]] = {}
        for stream in payload.get('streams', []):
            codec_type = str(stream.get('codec_type', ''))
            if codec_type not in {'video', 'audio'} or codec_type in bounds:
                continue
            start_pts = stream.get('start_pts')
            duration_ts = stream.get('duration_ts')
            time_base = str(stream.get('time_base', ''))
            if start_pts not in (None, 'REDACTED_134') and duration_ts not in (None, 'REDACTED_134') and ('/' in time_base):
                numerator_text, denominator_text = time_base.split('/', 1)
                native_start = int(start_pts)
                native_end = native_start + int(duration_ts)
                start_us = time_base_units_to_us(native_start, int(numerator_text), int(denominator_text))
                end_us = time_base_units_to_us(native_end, int(numerator_text), int(denominator_text))
            else:
                start_seconds = Decimal(str(stream.get('start_time', 0) or 0))
                duration_seconds = Decimal(str(stream.get('duration', 0)))
                start_us = seconds_to_us(start_seconds)
                end_us = seconds_to_us(start_seconds + duration_seconds)
            if end_us > start_us:
                bounds[codec_type] = (start_us, end_us)
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ProjectControlError(f'REDACTED_177{path}') from exc
    if 'video' not in bounds or (require_audio and 'audio' not in bounds):
        raise ProjectControlError(f'REDACTED_178{path}')
    _STREAM_BOUNDS_CACHE[identity] = dict(bounds)
    return bounds

def validate_picture_stream_range(path: Path, start_us: int, end_us: int, label: str) -> None:
    start, end = _probe_media_stream_bounds_us(path, require_audio=False)['video']
    if start_us < start - MEDIA_BOUNDARY_TOLERANCE_US or end_us > end + MEDIA_BOUNDARY_TOLERANCE_US:
        raise ProjectControlError(f'{label}REDACTED_179')

def _original_voice_extract_window(source_start_us: int, duration_us: int, stream_bounds: dict[str, tuple[int, int]]) -> tuple[int, int, int]:
    source_end_us = source_start_us + duration_us
    audio_start_us, audio_end_us = stream_bounds['audio']
    if source_start_us < 0 or duration_us <= 0:
        raise ProjectControlError('REDACTED_180')
    if source_end_us > audio_end_us:
        tail_shortfall_us = source_end_us - audio_end_us
        if tail_shortfall_us > ORIGINAL_VOICE_TAIL_ROUNDING_TOLERANCE_US:
            raise ProjectControlError('REDACTED_181')
        source_end_us = audio_end_us
    leading_silence_us = max(0, min(audio_start_us, source_end_us) - source_start_us)
    audible_start_us = source_start_us + leading_silence_us
    audible_duration_us = source_end_us - audible_start_us
    if audible_duration_us <= 0:
        raise ProjectControlError('REDACTED_182')
    return (audible_start_us, audible_duration_us, leading_silence_us)

def _new_tts_asset(temp_dir: Path, before: set[Path], node_index: int) -> Path:
    after = {path.resolve() for path in temp_dir.glob('REDACTED_183') if path.is_file()}
    created = sorted(after - before, key=lambda path: path.stat().st_mtime_ns)
    if len(created) != 1:
        raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_184')
    return created[0]

def _finalize_original_voice_duration(voice_path: Path, planned_duration_us: int) -> None:
    actual_duration_us = _probe_media_duration_us(voice_path)
    shortfall_us = planned_duration_us - actual_duration_us
    if shortfall_us <= 0:
        return
    if shortfall_us > ORIGINAL_VOICE_TAIL_ROUNDING_TOLERANCE_US:
        raise ProjectControlError(f'REDACTED_185{actual_duration_us}REDACTED_186{planned_duration_us}REDACTED_187{shortfall_us}us')
    try:
        try:
            from scripts.content_package_gate import guard_ffmpeg_output
        except ImportError:
            from content_package_gate import guard_ffmpeg_output
        padded_path = guard_ffmpeg_output(voice_path.with_name(f'.{voice_path.stem}.{uuid.uuid4().hex}REDACTED_188{voice_path.suffix}'), 'audio_preprocess')
        completed = subprocess.run(['ffmpeg', 'REDACTED_140', 'REDACTED_164', 'error', 'REDACTED_165', 'REDACTED_142', str(voice_path), 'REDACTED_143', f'REDACTED_156{shortfall_us / 1000000:.6f}', 'REDACTED_189', f'{planned_duration_us / 1000000:.6f}', *(['REDACTED_166', 'pcm_s24le', 'REDACTED_190', '48000'] if voice_path.suffix.lower() == 'REDACTED_163' else ['REDACTED_166', 'aac', 'REDACTED_191', 'REDACTED_192']), str(padded_path)], capture_output=True, text=True)
        if completed.returncode != 0 or not padded_path.is_file() or padded_path.stat().st_size <= 0:
            detail = completed.stderr.strip() or 'REDACTED_193'
            raise ProjectControlError(detail)
        padded_duration_us = _probe_media_duration_us(padded_path)
        if padded_duration_us + 1000 < planned_duration_us:
            raise ProjectControlError(f'REDACTED_194{padded_duration_us}REDACTED_195{planned_duration_us}us')
        padded_path.replace(voice_path)
    except Exception as exc:
        raise ProjectControlError(f'REDACTED_196{exc}') from exc
    finally:
        if 'padded_path' in locals():
            padded_path.unlink(missing_ok=True)

def _process_final_voice_audio(source_path: Path, output_path: Path, duration_us: int) -> Path:
    if not source_path.is_file():
        raise ProjectControlError(f'REDACTED_197{source_path}')
    try:
        from scripts.content_package_gate import guard_ffmpeg_output
        from scripts.aheng_smart_edit import FINAL_VOICE_PCM_RESAMPLING
    except ImportError:
        from content_package_gate import guard_ffmpeg_output
        from aheng_smart_edit import FINAL_VOICE_PCM_RESAMPLING
    target = guard_ffmpeg_output(output_path, 'audio_preprocess')
    if target == source_path.resolve():
        raise ProjectControlError('REDACTED_198')
    target.parent.mkdir(parents=True, exist_ok=True)
    voice_format = 'REDACTED_199'
    measured = subprocess.run(['ffmpeg', 'REDACTED_140', 'REDACTED_141', 'REDACTED_142', str(source_path), 'REDACTED_200', 'REDACTED_143', f'{voice_format}REDACTED_201{duration_us / 1000000:.6f}REDACTED_202', 'REDACTED_145', 'null', '-'], capture_output=True, text=True, timeout=60)
    reports = re.findall('REDACTED_203', measured.stderr, flags=re.S)
    if measured.returncode != 0 or not reports:
        raise ProjectControlError(f'REDACTED_204{source_path}')
    input_lufs = float(json.loads(reports[-1])['input_i'])
    if not math.isfinite(input_lufs):
        raise ProjectControlError(f'REDACTED_205{source_path}')
    gain_db = -16.0 - input_lufs
    filters = [voice_format, f'REDACTED_206{gain_db:.6f}dB', FINAL_VOICE_PCM_RESAMPLING[0], 'REDACTED_207', FINAL_VOICE_PCM_RESAMPLING[1], 'apad', f'REDACTED_208{duration_us / 1000000:.6f}']
    completed = subprocess.run(['ffmpeg', 'REDACTED_140', 'REDACTED_164', 'error', 'REDACTED_165', 'REDACTED_142', str(source_path), 'REDACTED_200', 'REDACTED_143', ','.join(filters), 'REDACTED_189', f'{duration_us / 1000000:.6f}', 'REDACTED_190', '48000', 'REDACTED_209', '1', 'REDACTED_166', 'pcm_s24le', str(target)], capture_output=True, text=True)
    if completed.returncode != 0 or not target.is_file() or target.stat().st_size <= 0:
        target.unlink(missing_ok=True)
        detail = completed.stderr.strip() or 'REDACTED_210'
        raise ProjectControlError(detail)
    _finalize_original_voice_duration(target, duration_us)
    return target

def _playback_rate(value: Any, label: str) -> float:
    if value is None:
        return 1.0
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ProjectControlError(f'{label}REDACTED_21')
    rate = float(value)
    if rate < 0.5 or rate > 2.0:
        raise ProjectControlError(f'{label}REDACTED_211')
    return rate

def _proxy_buffer_options():
    import os
    if os.environ.get('AHENG_LOW_MEMORY_PROXY') == '1':
        return ['REDACTED_212', '1', 'REDACTED_213', 'REDACTED_214']
    return ['REDACTED_212', str(PROJECT_BUILD_MEDIA_THREADS)]

def _finalize_silent_video_proxy_duration(proxy_path: Path, planned_duration_us: int) -> None:
    actual_duration_us = _probe_media_duration_us(proxy_path)
    shortfall_us = planned_duration_us - actual_duration_us
    if shortfall_us > MEDIA_BOUNDARY_TOLERANCE_US:
        raise ProjectControlError(f'REDACTED_215{actual_duration_us}REDACTED_186{planned_duration_us}REDACTED_187{shortfall_us}us')
    required_duration_us = planned_duration_us + VIDEO_PROXY_IMPORT_TAIL_MARGIN_US
    if actual_duration_us >= required_duration_us:
        return
    try:
        try:
            from scripts.content_package_gate import guard_ffmpeg_output
        except ImportError:
            from content_package_gate import guard_ffmpeg_output
        padded_path = guard_ffmpeg_output(proxy_path.with_name(f'.{proxy_path.stem}.{uuid.uuid4().hex}.tailpad.mp4'), 'visual_proxy')
        completed = subprocess.run(['ffmpeg', 'REDACTED_140', 'REDACTED_164', 'error', 'REDACTED_165', 'REDACTED_212', str(PROJECT_BUILD_MEDIA_THREADS), 'REDACTED_216', str(PROJECT_BUILD_MEDIA_THREADS), 'REDACTED_142', str(proxy_path), 'REDACTED_217', f'REDACTED_218{(required_duration_us - actual_duration_us + 50000) / 1000000:.6f}', 'REDACTED_219', 'REDACTED_220', 'libx264', 'REDACTED_221', 'medium', 'REDACTED_222', '18', *_proxy_buffer_options(), 'REDACTED_223', 'yuv420p', 'REDACTED_224', 'REDACTED_225', 'REDACTED_189', f'{required_duration_us / 1000000:.6f}', str(padded_path)], capture_output=True, text=True)
        if completed.returncode != 0 or not padded_path.is_file() or padded_path.stat().st_size <= 0:
            detail = completed.stderr.strip() or 'REDACTED_226'
            raise ProjectControlError(detail)
        padded_duration_us = _probe_media_duration_us(padded_path)
        if padded_duration_us + VIDEO_PROXY_OUTPUT_FRAME_TOLERANCE_US < required_duration_us:
            raise ProjectControlError(f'REDACTED_227{padded_duration_us}REDACTED_195{required_duration_us}us')
        padded_path.replace(proxy_path)
    except Exception as exc:
        raise ProjectControlError(f'REDACTED_228{exc}') from exc
    finally:
        if 'padded_path' in locals():
            padded_path.unlink(missing_ok=True)

def _validated_controlled_short_duration(plan: dict[str, Any]) -> bool:
    receipt = plan.get('project', {}).get('REDACTED_229', {})
    if not isinstance(receipt, dict) or receipt.get('contract_version') not in (3, 4) or (not re.fullmatch('REDACTED_230', str(receipt.get('operation_id', '')))):
        return False
    package_root = Path(str(plan.get('package', {}).get('root', ''))).expanduser().resolve()
    slot = str(plan.get('package', {}).get('slot', '')).strip().upper()
    identity = receipt.get('baseline')
    if not isinstance(identity, dict):
        return False
    baseline_path = Path(str(identity.get('path', ''))).expanduser().resolve()
    revision_root = (package_root / 'REDACTED_231' / 'REDACTED_232').resolve()
    if not baseline_path.is_relative_to(revision_root):
        return False
    try:
        state = baseline_path.stat()
        baseline = json.loads(baseline_path.read_text(encoding='utf-8'))
        identity_matches = int(identity.get('bytes', -1)) == state.st_size and int(identity.get('modified_ns', -1)) == state.st_mtime_ns
    except (OSError, ValueError, TypeError):
        return False
    operation_id = str(receipt['operation_id'])
    if not identity_matches or baseline.get('operation_id') != operation_id:
        return False
    original = baseline.get('copies', {}).get(slot)
    if not isinstance(original, dict):
        return False
    rejected = original.get('workflow_rejection', {})
    if rejected.get('operation_id') == operation_id and str(rejected.get('source', '')).startswith(f'REDACTED_233{operation_id}:') and (rejected.get('copy_revision_instruction') == receipt.get('instruction')):
        return True
    if receipt.get('contract_version') != 4:
        return False
    try:
        from scripts.content_package_gate import _registered_package, load_state
    except ImportError:
        from content_package_gate import _registered_package, load_state
    try:
        record = _registered_package(load_state(), package_root)
        operation = record.get('current_operation', {})
        if operation.get('operation_id') != operation_id:
            operation = record.get('saved_operations', {}).get(operation_id, {}).get('current_operation', {})
    except (OSError, ValueError, RuntimeError, KeyError):
        return False
    revision = operation.get('revision_context', {}).get('copy_rework', {})
    return bool(operation.get('operation_id') == operation_id and operation.get('kind') == 'copy' and (slot in operation.get('scope_slots', [])) and (slot in baseline.get('slots', [])) and (baseline.get('contract_version') == receipt.get('contract_version')) and (revision.get('mode') == 'text_revision') and (revision.get('operation_id') == operation_id) and (revision.get('baseline') == identity) and (baseline.get('instruction') == receipt.get('instruction') == operation.get('user_text')))

def _validate_conversion_runtime_profile(conversion_mode: str, nodes: list[dict[str, Any]], *, preserve_prepared_take_continuity: bool=False, duration_requirement: dict[str, Any] | None=None, controlled_short_duration: bool=False, complete_original_natural_duration: bool=False, complete_reference_natural_duration: bool=False) -> int:
    body_duration_us = sum((int(node.get('voice', {}).get('duration_us', 0)) for node in nodes))
    if preserve_prepared_take_continuity:
        return body_duration_us
    if conversion_mode in {'long_conversion', 'real_voice_short_conversion'}:
        in_range = _conversion_duration_contract(conversion_mode)
        duration_seconds = body_duration_us / 1000000
        if in_range(conversion_mode, duration_seconds, duration_requirement):
            return body_duration_us
        explicit_duration = bool(duration_requirement and duration_requirement.get('kind') not in (None, '', 'none'))
        if controlled_short_duration and (not explicit_duration):
            try:
                from scripts.commercial_copy import conversion_duration_bounds
            except ImportError:
                from commercial_copy import conversion_duration_bounds
            minimum, _maximum, _inclusive = conversion_duration_bounds(conversion_mode, duration_requirement)
            if duration_seconds < minimum:
                return body_duration_us
        if (complete_original_natural_duration or complete_reference_natural_duration) and (not explicit_duration):
            return body_duration_us
        raise ProjectControlError(f'{conversion_mode}REDACTED_234{duration_seconds:.3f}REDACTED_235')
    return body_duration_us

def _validated_complete_reference_natural_duration(plan, story, copy_document):
    package = plan.get('package', {})
    root = Path(str(package.get('root', ''))).expanduser().resolve()
    slot = str(package.get('slot', '')).strip().upper()
    try:
        if not isinstance(story, dict):
            story = json.loads((root / 'REDACTED_98' / f'{slot}_story.json').read_text(encoding='utf-8'))
        if not isinstance(copy_document, dict):
            copy_document = json.loads((root / 'REDACTED_90' / f'{slot}_copy.json').read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return False
    try:
        from scripts.commercial_copy import complete_reference_natural_duration_allowed
    except ImportError:
        from commercial_copy import complete_reference_natural_duration_allowed
    return complete_reference_natural_duration_allowed(root, story, copy_document, story.get('duration_requirement'))

def _validated_complete_original_natural_duration(plan: dict[str, Any], story: dict[str, Any] | None, copy_document: dict[str, Any] | None) -> bool:
    if not isinstance(story, dict) or not isinstance(copy_document, dict):
        package = plan.get('package', {})
        package_root = Path(str(package.get('root', ''))).expanduser().resolve()
        slot = str(package.get('slot', '')).strip().upper()
        try:
            if not isinstance(story, dict):
                story = json.loads((package_root / 'REDACTED_98' / f'{slot}_story.json').read_text(encoding='utf-8'))
            if not isinstance(copy_document, dict):
                copy_document = json.loads((package_root / 'REDACTED_90' / f'{slot}_copy.json').read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            return False
    if not isinstance(story, dict) or not isinstance(copy_document, dict):
        return False
    delivery_story = story.get('delivery_story', {})
    if story.get('conversion_mode') != 'real_voice_short_conversion' or story.get('minimum_non_cta_original_events') != 1 or (not isinstance(delivery_story, dict)) or (delivery_story.get('voice_route') != 'original_only') or (copy_document.get('voice_route') != 'original_only'):
        return False
    beats = delivery_story.get('beats', [])
    source_event_ids = {str(beat.get('source_event_id', '')).strip() for beat in beats if isinstance(beat, dict) and beat.get('origin') == 'original'}
    if not source_event_ids or any((not isinstance(beat, dict) or beat.get('origin') != 'original' for beat in beats)):
        return False
    decisions = copy_document.get('resolved_voice_sequence', [])
    if not isinstance(decisions, list) or not decisions:
        return False
    resolved_ids: set[str] = set()
    for decision in decisions:
        if not isinstance(decision, dict):
            return False
        source_event_id = str(decision.get('source_event_id', '')).strip()
        if decision.get('voice_mode') != 'original' or decision.get('decision') != 'keep_original' or decision.get('position_status') != 'materialized' or (not decision.get('selected_text_unit_ids')) or (not decision.get('source_ranges')):
            return False
        resolved_ids.add(source_event_id)
    return resolved_ids == source_event_ids

def _validate_materialized_duration(project_spec: dict[str, Any], duration_us: int) -> None:
    requirement = project_spec.get('duration_requirement') or {}
    if not any((key in requirement for key in ('minimum_seconds', 'maximum_seconds'))):
        return
    mode = str(project_spec.get('conversion_mode', 'long_conversion'))
    if not _conversion_duration_contract(mode)(mode, duration_us / 1000000, requirement):
        raise ProjectControlError(f'REDACTED_236{duration_us / 1000000:.6f}REDACTED_235')

def _validated_cloud_cut_locked_copy(plan: dict[str, Any], nodes: list[dict[str, Any]]) -> bool:
    project = plan.get('project', {})
    operation_id = str(project.get('cloud_cut_operation_id', '')).strip()
    if not operation_id:
        return False
    package = plan.get('package', {})
    package_root = Path(str(package.get('root', ''))).expanduser().resolve()
    slot = str(package.get('slot', '')).strip().upper()
    receipt_path = package_root / 'REDACTED_231' / 'operations' / operation_id / 'cloud-cut.json'
    try:
        receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise ProjectControlError('REDACTED_237') from exc
    if receipt.get('operation_id') != operation_id or receipt.get('operation_kind') != 'cloud_cut_tts' or str(receipt.get('target_slot', '')).strip().upper() != slot:
        raise ProjectControlError('REDACTED_238')
    copy_path = (package_root / 'REDACTED_90' / f'{slot}_copy.json').resolve()
    identity = receipt.get('locked_copy_identity', {})
    try:
        copy_stat = copy_path.stat()
        identity_matches = Path(str(identity.get('path', ''))).expanduser().resolve() == copy_path and int(identity.get('bytes', -1)) == copy_stat.st_size and (int(identity.get('modified_ns', -1)) == copy_stat.st_mtime_ns)
        locked_copy = json.loads(copy_path.read_text(encoding='utf-8'))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise ProjectControlError('REDACTED_239') from exc
    if not identity_matches:
        raise ProjectControlError('REDACTED_240')
    beats = locked_copy.get('beats', [])
    voice_route = str(locked_copy.get('voice_route', '')).strip()
    expected_mode = 'tts' if voice_route == 'tts_only' else 'original'
    if voice_route not in {'tts_only', 'original_only'} or not isinstance(beats, list) or (not beats) or any((not isinstance(beat, dict) or beat.get('voice_mode') != expected_mode for beat in beats)) or any((not isinstance(node, dict) or not isinstance(node.get('voice'), dict) or node['voice'].get('mode') != expected_mode for node in nodes)):
        raise ProjectControlError('REDACTED_241')
    return True

def validate_plan(plan: dict[str, Any], *, validated_story: dict[str, Any] | None=None, validated_copy: dict[str, Any] | None=None, validated_materials: dict[str, Any] | None=None, programs_prevalidated: bool=False, copy_receipt_prevalidated: bool=False) -> dict[str, Any]:
    if plan.get('schema_version') != PLAN_SCHEMA_VERSION:
        raise ProjectControlError(f'REDACTED_242{PLAN_SCHEMA_VERSION}')
    if plan.get('execution_compile_contract_version') != EXECUTION_PLAN_CONTRACT_VERSION:
        raise ProjectControlError(f'REDACTED_243{EXECUTION_PLAN_CONTRACT_VERSION}')
    has_audio_program = isinstance(plan.get('audio_program'), dict)
    has_visual_program = isinstance(plan.get('visual_program'), dict)
    if has_audio_program != has_visual_program:
        raise ProjectControlError('REDACTED_244')
    if has_audio_program:
        try:
            validate_plan_program_projection(plan, programs_prevalidated=programs_prevalidated)
        except ProgramModelError as exc:
            raise ProjectControlError(str(exc)) from exc
        for span in plan['visual_program'].get('spans', []):
            if span.get('canonical_lower_carrier') is not True:
                continue
            validate_picture_stream_range(Path(span['source_path']), int(span['source_start_us']), int(span['source_end_us']), str(span['visual_span_id']))
    package = _require_object(plan.get('package'), 'package')
    for field in ('name', 'root', 'slot'):
        if not str(package.get(field, '')).strip():
            raise ProjectControlError(f'REDACTED_245{field}REDACTED_17')
    _validate_package_brand_and_outro(plan, package, validated_story=validated_story, validated_copy=validated_copy, validated_materials=validated_materials, copy_receipt_prevalidated=copy_receipt_prevalidated)
    project = _require_object(plan.get('project'), 'project')
    visual_layout = resolve_visual_layout(project.get('visual_layout'), default=DUAL_TRACK)
    if has_visual_program and resolve_visual_layout(plan['visual_program'].get('visual_layout'), default=DUAL_TRACK) != visual_layout:
        raise ProjectControlError('REDACTED_246')
    for field in ('name', 'drafts_root', 'execution_revision'):
        if not str(project.get(field, '')).strip():
            raise ProjectControlError(f'REDACTED_247{field}REDACTED_17')
    project_name = str(project['name']).strip()
    package_slot = str(package['slot']).strip().upper()
    slot_tokens = re.findall('REDACTED_248', project_name)
    slot_tokens = [token for token in slot_tokens if re.fullmatch('REDACTED_249', token) is None]
    if slot_tokens != [package_slot]:
        raise ProjectControlError(f'REDACTED_250{package_slot}REDACTED_251{slot_tokens}REDACTED_252{project_name!r}')
    if len(project_name) > 32:
        raise ProjectControlError('REDACTED_253')
    _positive_int(project.get('width', 1080), 'project.width')
    _positive_int(project.get('height', 1920), 'project.height')
    one_take_original_only = project.get('one_take_original_only') is True
    conversion_mode = str(project.get('conversion_mode', '')).strip()
    supported_conversion_modes = {'long_conversion', 'real_voice_short_conversion', 'one_take_quick', 'no_narration_reference'}
    if conversion_mode not in supported_conversion_modes:
        raise ProjectControlError(f'REDACTED_254{conversion_mode!r}')
    minimum_content = minimum_content_for_profile(one_take_original_only, conversion_mode, plan.get('packaging', {}).get('performance', {}).get('method', ''), plan.get('packaging', {}).get('REDACTED_255', {}).get('expression_timing_policy', ''), locked_units=locked_caption_count(plan))
    no_narration = project.get('no_narration') is True
    if no_narration:
        minimum_content = {**minimum_content, 'voice': 0, 'captions': 0}
    if visual_layout == SINGLE_TRACK:
        minimum_content = dict(minimum_content)
        minimum_content['broll'] = 0
    preserve_prepared_take_continuity = project.get('preserve_prepared_take_continuity') is True
    if preserve_prepared_take_continuity:
        authorization = project.get('continuity_authorization')
        if not isinstance(authorization, dict) or not str(authorization.get('user_quote', '')).strip() or (not str(authorization.get('source', '')).strip()):
            raise ProjectControlError('REDACTED_256')
        minimum_content = dict(minimum_content)
        minimum_content['broll'] = 0
    rhythm = _require_object(plan.get('rhythm'), 'rhythm')
    if rhythm.get('timing_source') == 'authored_visual_action_and_measured_music':
        if not all((node.get('voice', {}).get('mode') == 'silent' and node['voice'].get('duration_source') == 'authored_visual_segment' for node in plan.get('nodes', []))):
            raise ProjectControlError('REDACTED_257')
    else:
        _rhythm_grid_us(rhythm)
    _positive_int(rhythm.get('beat_offset_us', 0), 'rhythm.beat_offset_us', allow_zero=True)
    _positive_int(rhythm.get('min_gap_us', 0), 'rhythm.min_gap_us', allow_zero=True)
    nodes = _require_list(plan.get('nodes'), 'nodes')
    if not nodes:
        raise ProjectControlError('REDACTED_258')
    try:
        validate_plan_aroll_broll_separation(plan, label='plan')
    except VisualDiversityError as exc:
        raise ProjectControlError(str(exc)) from exc
    planned_captions = 0
    for node_index, raw_node in enumerate(nodes):
        node = _require_object(raw_node, f'REDACTED_167{node_index}]')
        voice = _require_object(node.get('voice'), f'REDACTED_167{node_index}REDACTED_259')
        mode = str(voice.get('mode', ''))
        if mode == 'location_sound' and (not has_audio_program):
            raise ProjectControlError('REDACTED_260')
        if no_narration and mode in {'tts', 'original'}:
            raise ProjectControlError('REDACTED_261')
        if mode not in {'location_sound', 'silent'} and (not str(node.get('text', '')).replace('REDACTED_262', '').strip()):
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_263')
        if mode not in {'tts', 'original', 'silent', 'location_sound'}:
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_264{mode}')
        playback_rate = _playback_rate(voice.get('playback_rate'), f'REDACTED_167{node_index}REDACTED_265')
        if mode in {'original', 'location_sound'}:
            if not str(voice.get('path', '')).strip():
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_266')
            _positive_int(voice.get('duration_us'), f'REDACTED_167{node_index}REDACTED_267')
        if mode in {'original', 'location_sound'}:
            _positive_int(voice.get('source_start_us', 0), f'REDACTED_167{node_index}REDACTED_268', allow_zero=True)
        if mode == 'tts' or (mode == 'silent' and voice.get('duration_source') != 'authored_visual_segment'):
            _positive_int(voice.get('target_units'), f'REDACTED_167{node_index}REDACTED_269')
        elif mode == 'silent':
            _silent_node_duration(voice, rhythm)
        if one_take_original_only and mode != 'original':
            raise ProjectControlError('REDACTED_270')
        if mode == 'tts':
            if not str(voice.get('speaker', '')).strip() or not str(voice.get('backend', '')).strip():
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_271')
            if voice.get('duration_us') is not None:
                _positive_int(voice.get('duration_us'), f'REDACTED_167{node_index}REDACTED_267')
            if playback_rate != 1.0 and int(voice.get('rate_percent', 0)) != 0:
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_272')
        processing = _require_object(voice.get('processing'), f'REDACTED_167{node_index}REDACTED_273')
        if mode == 'location_sound':
            _validate_location_sound_processing(processing)
        elif processing.get('loudness_normalization') is not True:
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_274')
        expected_denoise = mode == 'original'
        if processing.get('denoise') is not expected_denoise:
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_275')
        if mode in {'original', 'location_sound'} and processing.get('separate_from_picture') is not True:
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_276')
        if mode in {'tts', 'original'} and processing.get('jianying_native_noise_reduction') is not True:
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_277')
        if mode in {'tts', 'original'} and processing.get('jianying_native_voice_enhance') is not True:
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_278')
        if has_visual_program:
            if node.get('visuals') not in (None, []):
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_279')
            planned_captions += len(_validated_node_caption_pieces(node, preserve_punctuation=bool(plan.get('captions', {}).get('preserve_punctuation', False))))
            continue
        visuals = _require_list(node.get('visuals'), f'REDACTED_167{node_index}REDACTED_280')
        if not visuals:
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_281')
        for visual_index, raw_visual in enumerate(visuals):
            visual = _require_object(raw_visual, f'REDACTED_167{node_index}REDACTED_282{visual_index}]')
            if not str(visual.get('path', '')).strip():
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_283')
            role = str(visual.get('role', ''))
            if role not in {'speaker_base', 'aroll', 'proof'}:
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_284')
            if visual.get('duration_us') is None and visual.get('units') is None:
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_285')
            if not str(visual.get('visual_candidate_id', '')).strip():
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_286')
            proof_tags = visual.get('proof_tags')
            if not isinstance(proof_tags, list) or (role == 'proof' and (not proof_tags)) or any((not str(item).strip() for item in proof_tags)) or (len({str(item).strip() for item in proof_tags}) != len(proof_tags)):
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_287')
            if not str(visual.get('selection_reason', '')).strip():
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_288')
            framing = _require_object(visual.get('framing'), f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_289')
            face_policy = str(framing.get('face_policy', '')).strip()
            if face_policy and face_policy not in {'allow', 'forbid', 'speaker_only'}:
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_290')
            _validate_quality_enhancement(visual.get('quality_enhancement'), f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_291', visual.get('path'), visual.get('source_path'))
            _validate_color_grade(visual.get('color_grade'), f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_292')
        speaker_bases = sum((1 for visual in visuals if visual.get('role') == 'speaker_base'))
        if mode == 'original':
            if speaker_bases != 1:
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_293')
        elif speaker_bases:
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_294')
        try:
            carrier_only_visual_indices(node, label=f'REDACTED_167{node_index}]')
        except VisualDiversityError as exc:
            raise ProjectControlError(str(exc)) from exc
        planned_captions += len(_validated_node_caption_pieces(node, preserve_punctuation=bool(plan.get('captions', {}).get('preserve_punctuation', False))))
    if has_visual_program:
        program_spans = plan['visual_program']['spans']
        for span_index, span in enumerate(program_spans):
            label = f'REDACTED_295{span_index}]'
            if not str(span.get('path', '')).strip():
                raise ProjectControlError(f'{label}REDACTED_296')
            proof_tags = span.get('proof_tags')
            if not isinstance(proof_tags, list) or (span.get('role') == 'proof' and (not proof_tags)) or any((not str(item).strip() for item in proof_tags)) or (len({str(item).strip() for item in proof_tags}) != len(proof_tags)):
                raise ProjectControlError(f'{label}REDACTED_297')
            if not str(span.get('selection_reason', '')).strip():
                raise ProjectControlError(f'{label}REDACTED_298')
            framing = _require_object(span.get('framing'), f'{label}REDACTED_299')
            face_policy = str(framing.get('face_policy', '')).strip()
            if face_policy and face_policy not in {'allow', 'forbid', 'speaker_only'}:
                raise ProjectControlError(f'{label}REDACTED_300')
            _validate_quality_enhancement(span.get('quality_enhancement'), f'{label}REDACTED_301', span.get('path'), span.get('source_path'))
            _validate_color_grade(span.get('color_grade'), f'{label}REDACTED_302')
    if not _validated_cloud_cut_locked_copy(plan, nodes):
        _validate_conversion_runtime_profile(conversion_mode, nodes, preserve_prepared_take_continuity=preserve_prepared_take_continuity, duration_requirement=project.get('duration_requirement'), controlled_short_duration=_validated_controlled_short_duration(plan), complete_original_natural_duration=_validated_complete_original_natural_duration(plan, validated_story, validated_copy), complete_reference_natural_duration=_validated_complete_reference_natural_duration(plan, validated_story, validated_copy))
    exposure = visible_roll_exposure(plan)
    planned_aroll = int(exposure['aroll_count'])
    planned_broll = int(exposure['broll_count'])
    planned_minimums = {'aroll': planned_aroll, 'broll': planned_broll, 'voice': len(nodes), 'captions': planned_captions}
    for key, count in planned_minimums.items():
        if count < minimum_content[key]:
            raise ProjectControlError(f'REDACTED_303{key}REDACTED_304{count}/{minimum_content[key]}')
    plan.setdefault('captions', {})
    packaging = plan.setdefault('packaging', {})
    packaging.setdefault('bgm', [])
    packaging.setdefault('sfx', [])
    if len(packaging['bgm']) < minimum_content['bgm'] and (not (plan['project'].get('no_narration') and packaging.get('bgm_omission', {}).get('source') == 'authored_visual_clock')):
        raise ProjectControlError('REDACTED_305')
    performance = packaging.get('performance', {})
    decision = performance.get('decision', {}) if isinstance(performance, dict) else {}
    if not isinstance(decision, dict):
        decision = {}
    packaging_profile = performance.get('packaging_profile', decision.get('packaging_profile', 'dense')) if isinstance(performance, dict) else 'dense'
    visibility_normalized = bool(isinstance(performance, dict) and performance.get('final_visibility_normalizations'))
    minimum_sfx = 0 if packaging_profile == 'simple' or visibility_normalized else minimum_content['sfx']
    if len(packaging['sfx']) < minimum_sfx:
        raise ProjectControlError('REDACTED_306')
    for bgm_index, bgm in enumerate(packaging['bgm']):
        bgm = _require_object(bgm, f'REDACTED_307{bgm_index}]')
        _validate_bgm_mix_contract(bgm, f'REDACTED_307{bgm_index}]')
    if len(packaging.get('effects', [])) < minimum_content['effects']:
        raise ProjectControlError('REDACTED_308')
    stickers = packaging.get('stickers', [])
    if len(stickers) < minimum_content.get('stickers', 0):
        raise ProjectControlError('REDACTED_309')
    for sticker_index, sticker in enumerate(stickers):
        sticker = _require_object(sticker, f'REDACTED_310{sticker_index}]')
        if not sticker.get('media_path') and (not str(sticker.get('resource_id') or '').strip()):
            raise ProjectControlError(f'REDACTED_310{sticker_index}REDACTED_311')
        if not str(sticker.get('name', '')).strip():
            raise ProjectControlError(f'REDACTED_310{sticker_index}REDACTED_312')
        _positive_int(sticker.get('duration_us'), f'REDACTED_310{sticker_index}REDACTED_313')
    if packaging.get('voice_treatments'):
        from .voice_treatment import voice_treatment_windows
        voice_node_ranges = []
        cursor = 0
        for node in nodes:
            voice = node.get('voice', {})
            duration = int(voice.get('duration_us', 0))
            voice_node_ranges.append({'start_us': cursor, 'voice_duration_us': duration if voice.get('mode') in ('tts', 'original', 'audio') else 0})
            cursor += duration + int(node.get('information_hold_us', 0))
        voice_treatment_windows(packaging, voice_node_ranges)
    native_templates = packaging.get('native_templates', {}).get('items', [])
    validate_packaging_landings(plan)
    required_templates = readable_template_minimum(nodes, minimum_content['templates'])
    registered_capacity = packaging.get('readable_template_capacity')
    actual_capacity = sum((int(node.get('voice', {}).get('duration_us', 0)) // VIP_MIN_READABLE_US for node in nodes if node.get('voice', {}).get('mode') != 'location_sound'))
    if registered_capacity is not None and registered_capacity != actual_capacity:
        raise ProjectControlError('REDACTED_314')
    if len(native_templates) < required_templates:
        raise ProjectControlError('REDACTED_315')
    for template_index, raw_template in enumerate(native_templates):
        template = _require_object(raw_template, f'REDACTED_316{template_index}]')
        node_index = int(template.get('node', -1))
        if node_index < 0 or node_index >= len(nodes):
            raise ProjectControlError(f'REDACTED_316{template_index}REDACTED_317')
        offset_us = int(template.get('offset_us', 0))
        duration_us = int(template.get('duration_us', 0))
        minimum_duration_us = _native_text_minimum_duration_us(template)
        if duration_us < minimum_duration_us:
            raise ProjectControlError(f'REDACTED_318{template_index}REDACTED_319{minimum_duration_us}us')
        node_duration_us = int(nodes[node_index]['voice'].get('duration_us', 0))
        allowed_duration_us = node_duration_us
        if template.get('text_display_scope') == 'full_video':
            if node_index != 0 or offset_us != 0:
                raise ProjectControlError('REDACTED_320')
            allowed_duration_us = sum((int(node['voice'].get('duration_us', 0)) for node in nodes))
        if offset_us < 0 or offset_us + duration_us > allowed_duration_us:
            raise ProjectControlError(f'REDACTED_321{template_index}REDACTED_322')
    template_ranges_by_node: dict[int, list[tuple[int, int, int]]] = {}
    for template_index, template in enumerate(native_templates):
        if template.get('text_display_scope') == 'full_video' or template.get('render_mode') == 'styled_text':
            continue
        node_index = int(template['node'])
        start_us = int(template.get('offset_us', 0))
        end_us = start_us + int(template['duration_us'])
        template_ranges_by_node.setdefault(node_index, []).append((start_us, end_us, template_index))
    for node_index, ranges in template_ranges_by_node.items():
        ranges.sort()
        for previous, current in zip(ranges, ranges[1:]):
            if current[0] < previous[1]:
                raise ProjectControlError(f'REDACTED_323{previous[2]}REDACTED_324{current[2]}REDACTED_325{node_index}')
    if not outro_omitted(plan) and (not isinstance(packaging.get('outro'), dict) or not packaging['outro'].get('path')):
        raise ProjectControlError('REDACTED_326')
    if native_templates:
        _validate_native_caption_timing(plan)
    return plan

def _preflight_asset_paths(plan: dict[str, Any], base_dir: Path) -> None:
    files: list[tuple[str, object]] = []
    directories: list[tuple[str, object]] = []
    for node_index, node in enumerate(plan['nodes']):
        voice = node['voice']
        if voice['mode'] in {'original', 'audio', 'location_sound'}:
            files.append((f'REDACTED_167{node_index}REDACTED_327', voice['path']))
        if voice.get('pre_generated_path'):
            files.append((f'REDACTED_167{node_index}REDACTED_328', voice['pre_generated_path']))
        for group_index, value in enumerate(voice.get('pre_generated_group_paths', [])):
            files.append((f'REDACTED_167{node_index}REDACTED_329{group_index}]', value))
        for visual_index, visual in enumerate(node.get('visuals', [])):
            files.append((f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_330', visual['path']))
    if isinstance(plan.get('visual_program'), dict):
        for span_index, span in enumerate(plan['visual_program'].get('spans', [])):
            files.append((f'REDACTED_295{span_index}REDACTED_330', span.get('path')))
    packaging = plan.get('packaging', {})
    for audio_kind in ('bgm', 'sfx'):
        for item_index, item in enumerate(packaging.get(audio_kind, [])):
            files.append((f'REDACTED_331{audio_kind}[{item_index}REDACTED_330', item['path']))
    for item_index, item in enumerate(packaging.get('stickers', [])):
        if item.get('media_path'):
            files.append((f'REDACTED_310{item_index}REDACTED_332', item['media_path']))
    outro = packaging.get('outro')
    if isinstance(outro, dict) and outro.get('path'):
        files.append(('packaging.outro.path', outro['path']))
    captions = plan.get('captions', {})
    if captions.get('resource_root'):
        directories.append(('captions.resource_root', captions['resource_root']))
    native_templates = packaging.get('native_templates')
    if isinstance(native_templates, dict) and native_templates.get('donor_draft'):
        directories.append(('packaging.native_templates.donor_draft', native_templates['donor_draft']))
    missing: list[str] = []
    for label, raw_path in files:
        candidate = Path(str(raw_path)).expanduser()
        candidate = candidate if candidate.is_absolute() else base_dir / candidate
        if not candidate.resolve().is_file():
            missing.append(f'{label}: {candidate.resolve()}')
    for label, raw_path in directories:
        candidate = Path(str(raw_path)).expanduser()
        candidate = candidate if candidate.is_absolute() else base_dir / candidate
        if not candidate.resolve().is_dir():
            missing.append(f'{label}: {candidate.resolve()}')
    if missing:
        raise ProjectControlError('REDACTED_333' + '\n- '.join(missing))

def _read_plan(path: str | Path) -> tuple[dict[str, Any], Path]:
    plan_path = Path(path).resolve()
    try:
        plan = json.loads(plan_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ProjectControlError(f'REDACTED_334{plan_path}: {exc}') from exc
    return (_require_object(plan, 'plan'), plan_path.parent)

def load_plan(path: str | Path) -> tuple[dict[str, Any], Path]:
    plan, base_dir = _read_plan(path)
    validate_plan(plan)
    return (plan, base_dir)

def _current_file_identity(path: Path) -> dict[str, Any]:
    state = path.stat()
    return {'path': str(path.resolve()), 'bytes': state.st_size, 'modified_ns': state.st_mtime_ns}

def _load_parent_audited_plan(path: str | Path, parent_audit: dict[str, Any]) -> tuple[dict[str, Any], Path]:
    plan_path = Path(path).resolve()
    if not isinstance(parent_audit, dict) or parent_audit.get('schema_version') != 1:
        raise ProjectControlError('REDACTED_335')
    package = _require_object(parent_audit.get('package'), 'parent_audit.package')
    package_root = Path(str(package.get('root', ''))).expanduser().resolve()
    package_name = str(package.get('name', '')).strip()
    slot = str(package.get('slot', '')).strip().upper()
    if not package_name or package_root.name != package_name or (not slot) or (plan_path != (package_root / 'REDACTED_336' / f'{slot}REDACTED_337').resolve()):
        raise ProjectControlError('REDACTED_338')
    recorded_plan = _require_object(parent_audit.get('plan'), 'parent_audit.plan')
    try:
        if _current_file_identity(plan_path) != recorded_plan:
            raise ProjectControlError('REDACTED_339')
        raw_inputs = _require_list(parent_audit.get('content_inputs'), 'parent_audit.content_inputs')
        expected_paths = {(package_root / 'REDACTED_98' / 'materials.json').resolve(), (package_root / 'REDACTED_90' / f'{slot}_copy.json').resolve()}
        optional_story = (package_root / 'REDACTED_98' / f'{slot}_story.json').resolve()
        recorded_inputs: dict[Path, dict[str, Any]] = {}
        for index, raw_identity in enumerate(raw_inputs):
            identity = _require_object(raw_identity, f'REDACTED_340{index}]')
            input_path = Path(str(identity.get('path', ''))).expanduser().resolve()
            if input_path not in expected_paths and input_path != optional_story:
                raise ProjectControlError(f'REDACTED_341{input_path}')
            if input_path in recorded_inputs:
                raise ProjectControlError(f'REDACTED_342{input_path}')
            recorded_inputs[input_path] = identity
        if not expected_paths.issubset(recorded_inputs):
            raise ProjectControlError('REDACTED_343')
        for input_path, identity in recorded_inputs.items():
            if _current_file_identity(input_path) != identity:
                raise ProjectControlError(f'REDACTED_344{input_path}')
        plan = json.loads(plan_path.read_text(encoding='utf-8-sig'))
        if _current_file_identity(plan_path) != recorded_plan:
            raise ProjectControlError('REDACTED_345')
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ProjectControlError(f'REDACTED_346{plan_path}: {exc}') from exc
    plan = _require_object(plan, 'plan')
    plan_package = _require_object(plan.get('package'), 'plan.package')
    if Path(str(plan_package.get('root', ''))).expanduser().resolve() != package_root or str(plan_package.get('name', '')).strip() != package_name or str(plan_package.get('slot', '')).strip().upper() != slot:
        raise ProjectControlError('REDACTED_347')
    return (plan, plan_path.parent)

def _read_required_json(path: Path, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ProjectControlError(f'REDACTED_348{label}: {path}: {exc}') from exc
    return _require_object(value, label)

def _compiled_story_category(story: dict[str, Any]) -> str:
    try:
        from scripts.aheng_stage_contracts import compile_task_category
    except ImportError:
        from aheng_stage_contracts import compile_task_category
    provided = str(story.get('category', '')).strip()
    if provided:
        return provided
    return compile_task_category(str(story.get('conversion_mode', '')))

def validate_assisted_original_plan_audio(plan: dict[str, Any]) -> None:
    original_nodes = 0
    for node_index, node in enumerate(plan.get('nodes', [])):
        if not isinstance(node, dict):
            continue
        if str(node.get('voice', {}).get('mode', '')).strip() == 'original':
            original_nodes += 1
        for visual_index, visual in enumerate(node.get('visuals', [])):
            if not isinstance(visual, dict):
                continue
            if str(visual.get('audio_policy', '')).strip() == 'visible_ambience':
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_349')
    for span_index, span in enumerate(plan.get('visual_program', {}).get('spans', [])):
        if str(span.get('audio_policy', '')).strip() == 'visible_ambience':
            raise ProjectControlError(f'REDACTED_295{span_index}REDACTED_349')
    if not original_nodes:
        raise ProjectControlError('REDACTED_350')

def _validate_current_content_chain(plan: dict[str, Any], package_root: Path, *, validated_materials: dict[str, Any] | None=None, validated_story: dict[str, Any] | None=None, validated_copy: dict[str, Any] | None=None, upstream_documents: dict[tuple[str, str], dict[str, Any]] | None=None, copy_chain_prevalidated: bool=False) -> None:
    slot = str(plan['package']['slot']).strip().upper()
    try:
        from scripts.content_package_gate import current_operation_for_package
        from scripts.aheng_program_model import original_speech_rate_authorization, validate_registered_original_speech_rate
    except ImportError:
        from content_package_gate import current_operation_for_package
        from aheng_program_model import original_speech_rate_authorization, validate_registered_original_speech_rate
    operation = current_operation_for_package(package_root)
    try:
        from scripts.aheng_stage_contracts import is_bgm_refresh_operation, assert_bgm_refresh_plan
    except ImportError:
        from aheng_stage_contracts import is_bgm_refresh_operation, assert_bgm_refresh_plan
    if is_bgm_refresh_operation(operation, [slot]):
        current_path = package_root / 'REDACTED_336' / f'{slot}REDACTED_337'
        current = _read_required_json(current_path, 'execution')
        rejection = current.get('workflow_rejection')
        full_reauthor = bool(isinstance(rejection, dict) and rejection.get('scope_kind') != 'packaging' and (rejection.get('operation_id') == operation.get('operation_id')))
        if not full_reauthor:
            if assert_bgm_refresh_plan(package_root, slot) != plan:
                raise ProjectControlError(f'{slot}REDACTED_351')
            return
    if plan.get('audio_program', {}).get('original_rate_authorization') or original_speech_rate_authorization(operation, slot):
        validate_registered_original_speech_rate(plan['audio_program'], plan['visual_program'], operation, slot)
    try:
        from scripts.aheng_stage_contracts import assert_current_stage
    except ImportError:
        from aheng_stage_contracts import assert_current_stage
    if not copy_chain_prevalidated:
        assert_current_stage(package_root, 'copy', slot, upstream_documents=upstream_documents)
    story_path = package_root / 'REDACTED_98' / f'{slot}_story.json'
    copy_path = package_root / 'REDACTED_90' / f'{slot}_copy.json'
    materials_path = package_root / 'REDACTED_98' / 'materials.json'
    copy = validated_copy if isinstance(validated_copy, dict) else _read_required_json(copy_path, 'copy')
    try:
        from scripts.aheng_stage_contracts import locked_script_source
        from scripts.aheng_copy import locked_copy_execution_context
    except ImportError:
        from aheng_stage_contracts import locked_script_source
        from aheng_copy import locked_copy_execution_context
    story = locked_copy_execution_context(copy) if locked_script_source(copy) else validated_story if isinstance(validated_story, dict) else _read_required_json(story_path, 'story')
    materials = validated_materials if validated_materials is not None else _read_required_json(materials_path, 'materials')
    try:
        from scripts.commercial_copy import lint_copy, validate_audio_candidates
        from scripts.aheng_stage_contracts import StageContractError, assert_story_voice_spine
        from scripts.material_source import MaterialSourceError, validate_voice_policy, validate_visual_evidence_support, validate_visual_selections, visual_candidate_map, visible_program_evidence_selections
        from scripts.aheng_source_cleanup import cleanup_proxy_evidence_view
    except ImportError:
        from commercial_copy import lint_copy, validate_audio_candidates
        from aheng_stage_contracts import StageContractError, assert_story_voice_spine
        from material_source import MaterialSourceError, validate_voice_policy, validate_visual_evidence_support, validate_visual_selections, visual_candidate_map, visible_program_evidence_selections
        from aheng_source_cleanup import cleanup_proxy_evidence_view
    locked_cloud_cut = _validated_cloud_cut_locked_copy(plan, plan.get('nodes', []))
    if not locked_cloud_cut and (not copy_chain_prevalidated):
        brief = story
        lint = lint_copy(brief, copy)
        if not lint['passed']:
            raise ProjectControlError('REDACTED_352' + 'REDACTED_353'.join(lint['hard_errors']))
        validate_audio_candidates(story_path, copy_path, brief, copy_document=copy)
    voice_policy_mode = validate_voice_policy(materials.get('voice_policy'))['mode']
    if voice_policy_mode == 'assisted_original_required' and plan.get('project', {}).get('conversion_mode') != 'no_narration_reference' and (story.get('delivery_story', {}).get('source_voice_override', {}).get('mode') != 'replace_unintelligible_original_with_tts'):
        validate_assisted_original_plan_audio(plan)
    copy = packaging_copy_view(copy, plan.get('packaging', {}))
    beats = copy['beats']
    nodes = plan['nodes']
    copy_node_indices = _copy_node_indices(plan, len(beats))
    events = {str(item['event_id']): item for item in story['writing_context']['event_spine']}
    source_paths = {(package_root / str(item.get('file') or item.get('path'))).resolve() for item in materials['materials']}
    source_paths.update((Path(str(item.get('path', ''))).expanduser().resolve() for item in materials.get('material_authoring_inputs', {}).get('material_image_plan', {}).get('reference_images', []) if isinstance(item, dict) and str(item.get('path', '')).strip()))
    visual_candidates = visual_candidate_map(materials)
    one_take_quick = plan.get('project', {}).get('one_take_original_only') is True
    story_category = _compiled_story_category(story)
    if story_category == 'REDACTED_354' and (not outro_omitted(plan)):
        expected_outro = (Path(__file__).resolve().parents[2] / 'assets' / 'brand' / 'REDACTED_122').resolve()
        actual_outro = Path(str(plan.get('packaging', {}).get('outro', {}).get('path', ''))).resolve()
        if actual_outro != expected_outro:
            raise ProjectControlError('REDACTED_355')
    try:
        if isinstance(plan.get('visual_program'), dict):
            visual_selections = visible_program_evidence_selections(materials, plan['visual_program'])
        else:
            visual_selections = [visual for node in nodes for visual in node['visuals']]
        validate_visual_selections(package_root, materials, visual_selections, label=f'REDACTED_356{slot}REDACTED_357')
        if not isinstance(plan.get('visual_program'), dict):
            validate_visual_evidence_support(materials, nodes, beats, label=f'REDACTED_356{slot}REDACTED_358')
    except MaterialSourceError as exc:
        raise ProjectControlError(str(exc)) from exc
    for node_index, beat in zip(copy_node_indices, beats, strict=True):
        node = nodes[node_index]
        if _normalized_spoken_text(node.get('text')) != _normalized_spoken_text(beat.get('text')):
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_359')
        if str(node.get('voice', {}).get('mode')) != str(beat.get('voice_mode')):
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_360')
        spoken_caption_units = [str(item).strip() for item in beat.get('caption_units', [])]
        display_caption_units = [str(item).strip() for item in beat.get('subtitle_units', beat.get('caption_units', []))]
        caption_text = str(node.get('caption_text', ''))
        rendered_caption_units = [part.strip() for part in caption_text.split('REDACTED_262')] if caption_text else []
        if rendered_caption_units != display_caption_units:
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_361')
        spoken_caption_text = node.get('spoken_caption_text')
        if spoken_caption_text is not None and ([part.strip() for part in str(spoken_caption_text).split('REDACTED_262')] if spoken_caption_text else []) != spoken_caption_units:
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_362')
        event = events[str(beat['event_id'])]
        if beat['voice_mode'] == 'original':
            voice_path = Path(str(node['voice']['path'])).expanduser().resolve()
            expected_source = (package_root / str(event['source_id'])).resolve()
            source_duration = int(event['source_end_us']) - int(event['source_start_us'])
            source_ranges = node['voice'].get('source_ranges')
            if source_ranges is not None:
                source_duration = sum((int(item['source_end_us']) - int(item['source_start_us']) for item in source_ranges))
            expected_duration = source_duration
            if isinstance(plan.get('audio_program'), dict):
                expected_duration = round(source_duration / _playback_rate(node['voice'].get('playback_rate'), f'REDACTED_167{node_index}REDACTED_265'))
            expected_source_start = int(event['source_start_us'])
            if isinstance(source_ranges, list) and source_ranges:
                expected_source_start = int(source_ranges[0]['source_start_us'])
            if voice_path != expected_source or int(node['voice'].get('source_start_us', -1)) != expected_source_start or int(node['voice'].get('duration_us', -1)) != expected_duration:
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_363')
        for visual_index, visual in enumerate(node.get('visuals', [])):
            candidate = visual_candidates.get(str(visual.get('visual_candidate_id', '')).strip(), {})
            evidence_visual = cleanup_proxy_evidence_view(visual, candidate=candidate, package_root=package_root) or visual
            visual_path = Path(str(evidence_visual['path'])).expanduser().resolve()
            if visual_path not in source_paths:
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_364')
    for span_index, span in enumerate(plan.get('visual_program', {}).get('spans', [])):
        candidate = visual_candidates.get(str(span.get('visual_candidate_id', '')).strip(), {})
        evidence_span = cleanup_proxy_evidence_view(span, candidate=candidate, package_root=package_root) or span
        visual_path = Path(str(evidence_span['path'])).expanduser().resolve()
        if visual_path not in source_paths:
            raise ProjectControlError(f'REDACTED_295{span_index}REDACTED_364')
    if not locked_cloud_cut and story.get('conversion_mode') == 'real_voice_short_conversion':
        try:
            assert_story_voice_spine(story, materials=materials)
        except StageContractError as exc:
            raise ProjectControlError(str(exc)) from exc
    _validate_compiled_overlay_timing(plan, copy)

def load_plan_with_current_content(path: str | Path, *, copy_chain_prevalidated: bool=False, validated_materials: dict[str, Any] | None=None, validated_story: dict[str, Any] | None=None, validated_copy: dict[str, Any] | None=None) -> tuple[dict[str, Any], Path, dict[str, Any]]:
    plan, base_dir = _read_plan(path)
    package = _require_object(plan.get('package'), 'package')
    slot = str(package.get('slot', '')).strip().upper()
    package_root = Path(str(package.get('root', ''))).expanduser()
    if not package_root.is_absolute():
        package_root = (base_dir / package_root).resolve()
    else:
        package_root = package_root.resolve()
    if not package_root.is_dir():
        raise ProjectControlError(f'REDACTED_365{package_root}')
    plan_path = Path(path).resolve()
    expected_plan = (package_root / 'REDACTED_336' / f'{slot}REDACTED_337').resolve()
    if not slot or plan_path != expected_plan:
        raise ProjectControlError(f'REDACTED_366{expected_plan}REDACTED_367{plan_path}')
    try:
        from scripts.aheng_stage_contracts import locked_script_source
    except ImportError:
        from aheng_stage_contracts import locked_script_source
    materials = validated_materials if isinstance(validated_materials, dict) else _read_required_json(package_root / 'REDACTED_98' / 'materials.json', 'materials')
    current_copy = validated_copy if isinstance(validated_copy, dict) else _read_required_json(package_root / 'REDACTED_90' / f'{slot}_copy.json', 'copy')
    story = None
    if not locked_script_source(current_copy):
        story = validated_story if isinstance(validated_story, dict) else _read_required_json(package_root / 'REDACTED_98' / f'{slot}_story.json', 'story')
    upstream_documents: dict[tuple[str, str], dict[str, Any]] = {('materials_raw', 'A'): materials, ('materials', 'A'): materials, ('copy', slot): current_copy, ('execution', slot): plan}
    if story is not None:
        upstream_documents['direction', slot] = story
    validate_plan(plan, validated_story=story, validated_copy=current_copy, validated_materials=materials, copy_receipt_prevalidated=True)
    _validate_current_content_chain(plan, package_root, validated_materials=materials, validated_story=story, validated_copy=current_copy, upstream_documents=upstream_documents, copy_chain_prevalidated=copy_chain_prevalidated)
    return (plan, base_dir, {'package_root': package_root, 'materials': materials, 'story': story, 'copy': current_copy, 'upstream_documents': upstream_documents})

def _normalized_spoken_text(value: Any) -> str:
    return ''.join(re.findall('REDACTED_118', str(value))).casefold()

def _semantic_group_partitions(units: list[str], groups: list[str], *, label: str) -> list[tuple[int, int]]:
    normalized_units = [_normalized_spoken_text(item) for item in units]
    normalized_groups = [_normalized_spoken_text(item) for item in groups]
    if not normalized_units or any((not item for item in normalized_units)):
        raise ProjectControlError(f'{label}REDACTED_368')
    if not normalized_groups or any((not item for item in normalized_groups)):
        raise ProjectControlError(f'{label}REDACTED_369')
    partitions: list[tuple[int, int]] = []
    group_cursor = 0
    for unit_index, unit in enumerate(normalized_units):
        start = group_cursor
        combined = ''
        while group_cursor < len(normalized_groups) and len(combined) < len(unit):
            combined += normalized_groups[group_cursor]
            group_cursor += 1
        if combined != unit:
            raise ProjectControlError(f'{label}[{unit_index}REDACTED_370')
        partitions.append((start, group_cursor))
    if group_cursor != len(normalized_groups):
        raise ProjectControlError(f'{label}REDACTED_371')
    return partitions

def _group_aligned_unit_durations(units: list[str], groups: list[str], group_audio_durations_us: list[int], inter_group_pause_us: int, total_duration_us: int, *, label: str) -> list[int]:
    if len(groups) != len(group_audio_durations_us):
        raise ProjectControlError(f'{label}REDACTED_372')
    partitions = _semantic_group_partitions(units, groups, label=label)
    group_spans = [int(value) for value in group_audio_durations_us]
    if any((value <= 0 for value in group_spans)):
        raise ProjectControlError(f'{label}REDACTED_373')
    for index in range(len(group_spans) - 1):
        group_spans[index] += int(inter_group_pause_us)
    residual = int(total_duration_us) - sum(group_spans)
    group_spans[-1] += residual
    if group_spans[-1] <= 0 or sum(group_spans) != int(total_duration_us):
        raise ProjectControlError(f'{label}REDACTED_374')
    return [sum(group_spans[start:end]) for start, end in partitions]

def _group_aligned_caption_durations(pieces: list[str], groups: list[str], group_audio_durations_us: list[int], inter_group_pause_us: int, total_duration_us: int, *, label: str) -> list[int]:
    normalized_pieces = [_normalized_spoken_text(item) for item in pieces]
    normalized_groups = [_normalized_spoken_text(item) for item in groups]
    if ''.join(normalized_pieces) != ''.join(normalized_groups):
        raise ProjectControlError(f'{label}REDACTED_375')
    if len(normalized_groups) != len(group_audio_durations_us):
        raise ProjectControlError(f'{label}REDACTED_372')
    character_spans: list[int] = []
    for group_index, (group, raw_duration) in enumerate(zip(normalized_groups, group_audio_durations_us, strict=True)):
        if not group or int(raw_duration) <= 0:
            raise ProjectControlError(f'{label}REDACTED_373')
        group_spans = [round(int(raw_duration) * (index + 1) / len(group)) - round(int(raw_duration) * index / len(group)) for index in range(len(group))]
        if group_index + 1 < len(normalized_groups):
            group_spans[-1] += int(inter_group_pause_us)
        character_spans.extend(group_spans)
    residual = int(total_duration_us) - sum(character_spans)
    character_spans[-1] += residual
    if character_spans[-1] <= 0 or sum(character_spans) != int(total_duration_us):
        raise ProjectControlError(f'{label}REDACTED_374')
    durations: list[int] = []
    cursor = 0
    for piece in normalized_pieces:
        end = cursor + len(piece)
        durations.append(sum(character_spans[cursor:end]))
        cursor = end
    return durations

def _resolve_path(value: Any, base_dir: Path, label: str) -> Path:
    path = Path(str(value)).expanduser()
    if not path.is_absolute():
        path = base_dir / path
    path = path.resolve()
    if not path.is_file():
        raise ProjectControlError(f'{label}REDACTED_376{path}')
    return path

def _resolve_dir(value: Any, base_dir: Path, label: str) -> Path:
    path = Path(str(value)).expanduser()
    if not path.is_absolute():
        path = base_dir / path
    path = path.resolve()
    if not path.is_dir():
        raise ProjectControlError(f'{label}REDACTED_376{path}')
    return path

def ordinary_caption_text_issues(text: str) -> list[str]:
    issues = []
    if '\n' in text or '\r' in text:
        issues.append('REDACTED_377')
    if len(re.findall('REDACTED_118', text)) > CAPTION_MAX_CHARS:
        issues.append(f'REDACTED_378{CAPTION_MAX_CHARS}REDACTED_379{text}')
    return issues

def _caption_pieces(marked_text: str, *, preserve_punctuation: bool=False, spoken_text: str | None=None) -> list[str]:
    weak_prefixes = ('REDACTED_380', 'REDACTED_381', 'REDACTED_382', 'REDACTED_383', 'REDACTED_384', 'REDACTED_385', 'REDACTED_386', 'REDACTED_387', 'REDACTED_388', 'REDACTED_389')
    dangling_suffixes = ('REDACTED_380', 'REDACTED_381', 'REDACTED_382', 'REDACTED_383', 'REDACTED_384', 'REDACTED_385', 'REDACTED_386', 'REDACTED_387', 'REDACTED_388', 'REDACTED_389')
    display_punctuation = 'REDACTED_390'
    pieces: list[str] = []
    for raw_piece in marked_text.split('REDACTED_262'):
        raw_piece = raw_piece.strip()
        if '\n' in raw_piece or '\r' in raw_piece:
            semantic_lines = [line.strip() for line in re.split('REDACTED_391', raw_piece) if re.sub(display_punctuation, '', line).strip()]
            if len(semantic_lines) != 1:
                raise ProjectControlError('REDACTED_392')
            raw_piece = semantic_lines[0]
        if preserve_punctuation:
            cleaned = raw_piece.strip()
        else:
            decimal_safe = re.sub('REDACTED_393', 'REDACTED_394', raw_piece)
            cleaned = re.sub(display_punctuation, '', decimal_safe).replace('REDACTED_394', '.').strip()
        cleaned = cleaned.translate(str.maketrans('', '', 'REDACTED_395')).strip()
        cleaned = re.sub('REDACTED_396', '', cleaned)
        if not cleaned:
            raise ProjectControlError(f'REDACTED_397{marked_text}')
        visible_for_limit = re.sub(display_punctuation, '', cleaned).strip()
        issues = ordinary_caption_text_issues(cleaned)
        if issues:
            raise ProjectControlError('; '.join(issues))
        short_edge_limit = 2 if visible_for_limit[:1] in ('REDACTED_386', 'REDACTED_387', 'REDACTED_388', 'REDACTED_389') else 4
        if len(visible_for_limit) <= short_edge_limit and (visible_for_limit.startswith(weak_prefixes) or visible_for_limit.endswith(dangling_suffixes)):
            try:
                from scripts.commercial_copy import caption_text_boundaries
            except ImportError:
                from commercial_copy import caption_text_boundaries
            boundaries = caption_text_boundaries(visible_for_limit)
            if visible_for_limit.startswith(weak_prefixes) and 1 in boundaries:
                raise ProjectControlError(f'REDACTED_398{cleaned}')
            if visible_for_limit.endswith(dangling_suffixes) and len(visible_for_limit) - 1 in boundaries:
                raise ProjectControlError(f'REDACTED_399{cleaned}')
        pieces.append(cleaned)
    if spoken_text is not None:
        normalized_spoken = re.sub('REDACTED_400', '', spoken_text)
        normalized_caption = re.sub('REDACTED_400', '', ''.join(pieces))
        if normalized_caption != normalized_spoken:
            raise ProjectControlError('REDACTED_401')
    return pieces

def _validated_node_caption_pieces(node: dict[str, Any], *, preserve_punctuation: bool) -> list[str]:
    if node.get('voice', {}).get('mode') == 'silent' and node.get('show_caption') is False:
        return []
    if node.get('voice', {}).get('mode') == 'location_sound':
        if any((node.get(field) not in (None, '', []) for field in ('text', 'caption_text', 'spoken_caption_text', 'caption_units'))):
            raise ProjectControlError('REDACTED_402')
        return []
    spoken_caption_text = node.get('spoken_caption_text')
    if spoken_caption_text is None:
        return _caption_pieces(str(node.get('caption_text', node.get('text', ''))), preserve_punctuation=preserve_punctuation, spoken_text=str(node.get('text', '')))
    spoken_pieces = _caption_pieces(str(spoken_caption_text), preserve_punctuation=preserve_punctuation, spoken_text=str(node.get('text', '')))
    display_pieces = _caption_pieces(str(node.get('caption_text', '')), preserve_punctuation=preserve_punctuation)
    _caption_display_partition(spoken_pieces, display_pieces, node.get('caption_unit_groups'))
    return display_pieces

def _caption_display_partition(spoken, displayed, groups):
    from difflib import SequenceMatcher
    physical = grouped_caption_units(spoken, groups)
    normalize = lambda text: re.sub('REDACTED_403', '', text)
    if [normalize(x) for x in spoken] == [normalize(x) for x in displayed]:
        groups = groups if groups is not None else [[i] for i in range(len(spoken))]
        return [(i, i + 1, group[0], group[-1] + 1) for i, group in enumerate(groups)]
    left, right = ([normalize(x) for x in physical], [normalize(x) for x in displayed])
    left_ends, right_ends = ([0], [0])
    for text in left:
        left_ends.append(left_ends[-1] + len(text))
    for text in right:
        right_ends.append(right_ends[-1] + len(text))
    blocks = SequenceMatcher(None, ''.join(left), ''.join(right), autojunk=False).get_matching_blocks()
    cuts = [(0, 0)]
    for index, offset in enumerate(left_ends[1:-1], 1):
        mapped = next((block.b + offset - block.a for block in blocks if block.size and block.a <= offset <= block.a + block.size), None)
        if mapped in right_ends[1:-1]:
            display_index = right_ends.index(mapped)
            if display_index > cuts[-1][1]:
                cuts.append((index, display_index))
    cuts.append((len(left), len(right)))
    return [(a, b, c, d) for (a, c), (b, d) in zip(cuts, cuts[1:])]

def _display_caption_unit_ranges(node, duration_us, *, preserve_punctuation, **kwargs):
    ranges = _caption_unit_ranges(node, duration_us, preserve_punctuation=preserve_punctuation, **kwargs)
    if not ranges:
        return []
    spoken = _caption_pieces(str(node.get('spoken_caption_text', node.get('caption_text', node.get('text', '')))), preserve_punctuation=preserve_punctuation)
    displayed = _caption_pieces(str(node.get('caption_text', node.get('text', ''))), preserve_punctuation=preserve_punctuation)
    partitions = _caption_display_partition(spoken, displayed, node.get('caption_unit_groups'))
    display_ranges = []
    physical = grouped_caption_units(spoken, node.get('caption_unit_groups'))
    for a, b, c, d in partitions:
        start, end = (ranges[a][0], ranges[b - 1][1])
        if d - c == 1:
            display_ranges.append((start, end))
            continue
        pieces = displayed[c:d]
        groups = physical[a:b]
        durations = [right - left for left, right in ranges[a:b]]
        if _normalized_spoken_text(''.join(pieces)) != _normalized_spoken_text(''.join(groups)):
            groups, durations = ([''.join(pieces)], [end - start])
        spans = _group_aligned_caption_durations(pieces, groups, durations, 0, end - start, label='REDACTED_404')
        for span in spans:
            if span <= 0:
                raise ProjectControlError('REDACTED_405')
            display_ranges.append((start, start + span))
            start += span
    spec = (kwargs.get('plan') or {}).get('packaging', {}).get('dialogue_repair')
    return _recovered_ranges(display_ranges, displayed, spec, node.get('voice', {}).get('playback_rate', 1))

def _planned_caption_unit_ranges(plan: dict[str, Any], node_index: int, beat: dict[str, Any]) -> list[tuple[int, int]]:
    nodes = _require_list(plan.get('nodes'), 'nodes')
    if not 0 <= node_index < len(nodes):
        raise ProjectControlError(f'REDACTED_406{node_index}')
    node = _require_object(nodes[node_index], f'REDACTED_167{node_index}]')
    voice = _require_object(node.get('voice'), f'REDACTED_167{node_index}REDACTED_259')
    if voice.get('mode') == 'silent':
        duration_us = _silent_node_duration(voice, _require_object(plan.get('rhythm'), 'rhythm'))
    else:
        duration_us = _positive_int(voice.get('duration_us'), f'REDACTED_167{node_index}REDACTED_267')
    caption_spec = {**plan.get('captions', {}), **node.get('caption', {})}
    preserve_punctuation = bool(caption_spec.get('preserve_punctuation', False))
    pieces = _caption_pieces(str(node.get('caption_text', node.get('text', ''))), preserve_punctuation=preserve_punctuation)
    display_units = _caption_pieces('REDACTED_262'.join((str(item) for item in beat.get('subtitle_units', beat.get('caption_units', [])))), preserve_punctuation=preserve_punctuation)
    if pieces != display_units:
        raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_407')
    spoken_units = _caption_pieces('REDACTED_262'.join((str(item) for item in beat.get('caption_units', []))), preserve_punctuation=preserve_punctuation, spoken_text=str(node.get('text', '')))
    return _caption_unit_ranges(node, duration_us, preserve_punctuation=preserve_punctuation, base_dir=Path(plan['package']['root']) / 'REDACTED_336', plan=plan, node_index=node_index)

def _caption_unit_ranges(node: dict[str, Any], duration_us: int, *, preserve_punctuation: bool, base_dir: Path | None=None, plan: dict[str, Any] | None=None, node_index: int | None=None) -> list[tuple[int, int]]:
    pieces = _validated_node_caption_pieces(node, preserve_punctuation=preserve_punctuation)
    if not pieces:
        return []
    spoken_units = _caption_pieces(str(node.get('spoken_caption_text', node.get('caption_text', node.get('text', '')))), preserve_punctuation=preserve_punctuation, spoken_text=str(node.get('text', '')))
    try:
        spoken_units = grouped_caption_units(spoken_units, node.get('caption_unit_groups'))
    except ValueError as exc:
        raise ProjectControlError(str(exc)) from exc
    voice = node.get('voice', {})
    program = (plan or {}).get('audio_program', {})
    anchors = program.get('semantic_time_anchors', [])
    if anchors and voice.get('mode') == 'tts':
        segments = program.get('segments', [])
        if node_index is None or not 0 <= node_index < len(segments):
            raise ProjectControlError('REDACTED_408')
        segment = segments[node_index]
        origin = int(segment['timeline_start_us'])
        if segment.get('text') != node.get('text') or int(segment['timeline_end_us']) - origin != duration_us:
            raise ProjectControlError('REDACTED_409')
        by_id = {row['anchor_id']: row for row in anchors}
        ids = segment.get('semantic_time_anchor_ids', [])
        if not ids or any((identity not in by_id for identity in ids)):
            raise ProjectControlError('REDACTED_410')
        selected = [by_id[identity] for identity in ids]
        groups = node.get('caption_unit_groups')
        if groups is not None:
            literal = str(node.get('spoken_caption_text', '')).split('REDACTED_262')
            if [str(row.get('text', '')) for row in selected] != grouped_caption_units(literal, groups):
                raise ProjectControlError('REDACTED_411')
            anchor_units = [[unit] for unit in spoken_units]
        else:
            anchor_units = [_caption_pieces(str(row.get('text', '')), preserve_punctuation=preserve_punctuation) for row in selected]
        if any((len(units) != 1 for units in anchor_units)) or [units[0] for units in anchor_units] != spoken_units:
            raise ProjectControlError('REDACTED_412')
        ranges = [(int(row['timeline_start_us']) - origin, int(row['timeline_end_us']) - origin) for row in selected]
        previous_end = 0
        for start, end in ranges:
            if start != previous_end or end <= start or end > duration_us:
                raise ProjectControlError('REDACTED_413')
            previous_end = end
        if previous_end != duration_us:
            raise ProjectControlError('REDACTED_414')
        return ranges
    group_paths = voice.get('pre_generated_group_paths', [])
    if voice.get('mode') == 'tts' and group_paths:
        raw_durations = [_probe_media_duration_us(_resolve_path(path, base_dir or Path.cwd(), 'REDACTED_415')) for path in group_paths]
        pause = int(voice.get('inter_group_pause_us', 100000))
        source_duration = sum(raw_durations) + pause * (len(raw_durations) - 1)
        durations = _group_aligned_caption_durations(spoken_units, [str(item) for item in voice['thought_groups']], raw_durations, pause, source_duration, label='REDACTED_416')
        boundaries = [0]
        elapsed = 0
        for duration in durations:
            elapsed += duration
            boundaries.append(round(duration_us * elapsed / source_duration))
        return list(zip(boundaries, boundaries[1:]))
    weights = [max(1, len(piece)) for piece in spoken_units]
    total_weight = sum(weights)
    ranges: list[tuple[int, int]] = []
    start_us = 0
    cumulative_weight = 0
    for weight in weights:
        cumulative_weight += weight
        end_us = round(duration_us * cumulative_weight / total_weight)
        ranges.append((start_us, end_us))
        start_us = end_us
    return ranges

def packaging_copy_view(document: dict[str, Any], packaging: dict[str, Any]) -> dict[str, Any]:
    if packaging.get('performance', {}).get('method') == 'reiyo_expression_v1':
        return {**document, 'overlays': []}
    if packaging.get('performance', {}).get('method') == 'reference_cut_sheet_v1':
        if not packaging['performance'].get('reference', {}).get('url') or not packaging['performance'].get('shots'):
            raise ProjectControlError('REDACTED_417')
        return {**document, 'overlays': []}
    if document.get('packaging_owner') != 'execution':
        return document
    try:
        from scripts.commercial_copy import packaging_copy_view as resolve_packaging
    except ImportError:
        from commercial_copy import packaging_copy_view as resolve_packaging
    return resolve_packaging(document, packaging)

def _copy_node_indices(plan: dict[str, Any], beat_count: int) -> list[int]:
    nodes = _require_list(plan.get('nodes'), 'nodes')
    indices = [index for index, node in enumerate(nodes) if node.get('voice', {}).get('mode') != 'location_sound']
    if len(indices) != beat_count:
        raise ProjectControlError('REDACTED_418')
    return indices

def _compiled_copy_overlay_fields(plan: dict[str, Any], copy_document: dict[str, Any], overlay_index: int) -> dict[str, Any]:
    copy_document = packaging_copy_view(copy_document, plan.get('packaging', {}))
    overlays = _require_list(copy_document.get('overlays'), 'copy.overlays')
    overlay = _require_object(overlays[overlay_index], f'REDACTED_419{overlay_index}]')
    beat_index = int(overlay.get('beat_index', -1))
    beats = _require_list(copy_document.get('beats'), 'copy.beats')
    if not 0 <= beat_index < len(beats):
        raise ProjectControlError(f'REDACTED_420{overlay_index}REDACTED_421')
    copy_node_indices = _copy_node_indices(plan, len(beats))
    node_index = copy_node_indices[beat_index]
    fields: dict[str, Any] = {'node': node_index, 'text': str(overlay.get('text', ''))}
    if 'purpose' in overlay:
        fields['purpose'] = str(overlay['purpose'])
    has_start = 'caption_unit_start' in overlay
    has_end = 'caption_unit_end' in overlay
    if has_start != has_end:
        raise ProjectControlError(f'REDACTED_420{overlay_index}REDACTED_422')
    if not has_start:
        return fields
    start = int(overlay['caption_unit_start'])
    end = int(overlay['caption_unit_end'])
    ranges = _planned_caption_unit_ranges(plan, node_index, beats[beat_index])
    groups = plan['nodes'][node_index].get('caption_unit_groups')
    if groups is not None:
        authored_count = sum((len(group) for group in groups))
        if not 0 <= start < end <= authored_count:
            raise ProjectControlError('REDACTED_423')
        start = next((i for i, group in enumerate(groups) if start in group))
        end = next((i + 1 for i, group in enumerate(groups) if end - 1 in group))
    if start < 0 or end <= start or end > len(ranges):
        raise ProjectControlError(f'REDACTED_420{overlay_index}REDACTED_424')
    duration_us = ranges[end - 1][1] - ranges[start][0]
    node_duration_us = int(plan['nodes'][node_index]['voice']['duration_us'])
    if node_duration_us < VIP_MIN_READABLE_US:
        nodes = _require_list(plan.get('nodes'), 'nodes')
        fallback: tuple[int, int] | None = None
        if beat_index + 1 < len(copy_node_indices):
            next_index = copy_node_indices[beat_index + 1]
            next_voice = _require_object(_require_object(nodes[next_index], f'REDACTED_167{next_index}]').get('voice'), f'REDACTED_167{next_index}REDACTED_259')
            next_duration = int(next_voice.get('duration_us', 0))
            if next_duration >= VIP_MIN_READABLE_US:
                fallback = (next_index, 0)
        if fallback is None and beat_index > 0:
            previous_index = copy_node_indices[beat_index - 1]
            previous_voice = _require_object(_require_object(nodes[previous_index], f'REDACTED_167{previous_index}]').get('voice'), f'REDACTED_167{previous_index}REDACTED_259')
            previous_duration = int(previous_voice.get('duration_us', 0))
            if previous_duration >= VIP_MIN_READABLE_US:
                fallback = (previous_index, previous_duration - VIP_MIN_READABLE_US)
        if fallback is None:
            raise ProjectControlError(f'REDACTED_420{overlay_index}REDACTED_425{duration_us / 1000000:.3f}REDACTED_426')
        fields.update({'node': fallback[0], 'offset_us': fallback[1], 'duration_us': VIP_MIN_READABLE_US})
        return fields
    fields.update({'caption_unit_start': start, 'caption_unit_end': end, 'offset_us': min(ranges[start][0], node_duration_us - max(duration_us, VIP_MIN_READABLE_US)), 'duration_us': max(duration_us, VIP_MIN_READABLE_US)})
    return fields

def copy_overlay_timing_contract(plan: dict[str, Any], document: dict[str, Any]) -> dict[str, Any]:
    beats = document.get('beats', [])
    indices = _copy_node_indices(plan, len(beats))
    rows = []
    for beat_index, node_index in enumerate(indices):
        beat, node = (beats[beat_index], plan['nodes'][node_index])
        ranges = _planned_caption_unit_ranges(plan, node_index, beat)
        groups = node.get('caption_unit_groups') or [[i] for i in range(len(ranges))]
        if len(groups) != len(ranges):
            raise ProjectControlError('REDACTED_427')
        duration = int(node['voice']['duration_us'])
        rows.append({'beat_index': beat_index, 'voice_duration_us': duration, 'maximum_readable_count': duration // VIP_MIN_READABLE_US, 'caption_units': copy.deepcopy(beat.get('caption_units', [])), 'caption_windows': [{'caption_unit_indices': list(group), 'start_us': start, 'end_us': end, 'preferred_offset_us': min(start, max(0, duration - max(end - start, VIP_MIN_READABLE_US))), 'minimum_display_duration_us': max(end - start, VIP_MIN_READABLE_US)} for group, (start, end) in zip(groups, ranges, strict=True)]})
    return {'placement_contract_version': 1, 'minimum_readable_duration_us': VIP_MIN_READABLE_US, 'clock_basis': 'current_caption_display_clock_not_individual_word_timestamps', 'readable_template_capacity': sum((row['maximum_readable_count'] for row in rows)), 'placement_rule': 'REDACTED_428', 'beats': rows}

def _native_caption_resource_identity(items):
    result = copy.deepcopy(items)
    if not isinstance(result, list):
        return result
    for item in result:
        if not isinstance(item, dict):
            continue
        resources = [(item, 'resource_root')]
        if isinstance(item.get('font_resource'), dict):
            resources.append((item['font_resource'], 'path'))
        for parent, key in resources:
            value = parent.get(key)
            if isinstance(value, str) and value and Path(value).exists():
                parent[key] = Path(value).resolve()
    return result

def compile_copy_overlays(plan: dict[str, Any], copy_document: dict[str, Any]) -> dict[str, Any]:
    if plan.get('packaging', {}).get('performance', {}).get('method') == 'reiyo_expression_v1':
        _validate_reiyo_expression_compilation(plan, copy_document)
        return plan
    copy_document = packaging_copy_view(copy_document, plan.get('packaging', {}))
    if plan.get('project', {}).get('no_narration') is True:
        if copy_document.get('editing_route') != 'music_led' or copy_document.get('overlays') or any((node.get('voice', {}).get('mode') != 'silent' or node.get('text') for node in plan.get('nodes', []))):
            raise ProjectControlError('REDACTED_429')
        from scripts.aheng_execution import _production_config, resolve_explicit_editing_cues
        expected_items = resolve_explicit_editing_cues(_production_config(), plan['nodes'])['effect_captions']
        actual_items = plan.get('packaging', {}).get('native_templates', {}).get('items', [])
        if _native_caption_resource_identity(actual_items) != _native_caption_resource_identity(expected_items):
            raise ProjectControlError('REDACTED_430')
        if actual_items:
            _validate_native_caption_timing(plan)
        return plan
    overlays = _require_list(copy_document.get('overlays'), 'copy.overlays')
    raw_native_templates = plan.get('packaging', {}).get('native_templates')
    if raw_native_templates is None and (not overlays):
        return plan
    native_templates = _require_object(raw_native_templates, 'packaging.native_templates')
    items = _require_list(native_templates.get('items'), 'native_templates.items')
    if not items and overlays:
        items.extend(({'donor_index': overlay_index} for overlay_index in range(len(overlays))))
    if len(items) != len(overlays):
        raise ProjectControlError('REDACTED_431')
    for overlay_index, raw_item in enumerate(items):
        item = _require_object(raw_item, f'REDACTED_432{overlay_index}]')
        fields = _compiled_copy_overlay_fields(plan, copy_document, overlay_index)
        item.update(fields)
        item['font_size'] = 40
        if 'purpose' not in fields:
            item.pop('purpose', None)
        if 'offset_us' in fields:
            item.pop('start_us', None)
            item.pop('align_to_caption', None)
        if 'caption_unit_start' not in fields:
            item.pop('caption_unit_start', None)
            item.pop('caption_unit_end', None)
    items_by_node: dict[int, list[dict[str, Any]]] = {}
    for item in items:
        items_by_node.setdefault(int(item['node']), []).append(item)
    for node_index, node_items in items_by_node.items():
        node_items.sort(key=lambda row: (int(row.get('offset_us', 0)), int(row.get('donor_index', 0))))
        node_duration_us = int(plan['nodes'][node_index]['voice']['duration_us'])
        required_us = VIP_MIN_READABLE_US * len(node_items)
        if node_duration_us < required_us:
            raise ProjectControlError(f'REDACTED_433{node_index}REDACTED_434{len(node_items)}REDACTED_435')
        original = [(int(item.get('offset_us', 0)), int(item.get('duration_us', 0))) for item in node_items]
        starts = []
        for offset, _duration in original:
            starts.append(max(offset, starts[-1] + VIP_MIN_READABLE_US if starts else 0))
        starts[-1] = min(starts[-1], node_duration_us - VIP_MIN_READABLE_US)
        for index in range(len(starts) - 2, -1, -1):
            starts[index] = min(starts[index], starts[index + 1] - VIP_MIN_READABLE_US)
        for index, item in enumerate(node_items):
            start_us = starts[index]
            limit = starts[index + 1] if index + 1 < len(starts) else node_duration_us
            offset, duration = original[index]
            end_us = min(limit, max(start_us + VIP_MIN_READABLE_US, offset + duration))
            if end_us <= offset or start_us >= offset + duration:
                raise ProjectControlError(f"REDACTED_321{item.get('text')!r}REDACTED_436")
            item.update(offset_us=start_us, duration_us=end_us - start_us)
    return plan

def _validate_compiled_overlay_timing(plan: dict[str, Any], document: dict[str, Any]) -> None:
    if plan.get('packaging', {}).get('performance', {}).get('method') == 'reiyo_expression_v1':
        _validate_reiyo_expression_compilation(plan, document)
        return
    expected = compile_copy_overlays(copy.deepcopy(plan), document)
    actual_items = plan.get('packaging', {}).get('native_templates', {}).get('items', [])
    expected_items = expected.get('packaging', {}).get('native_templates', {}).get('items', [])
    fields = ('node', 'text', 'purpose', 'offset_us', 'duration_us', 'caption_unit_start', 'caption_unit_end', 'start_us', 'align_to_caption')
    if len(actual_items) != len(expected_items) or any((any((actual.get(key) != compiled.get(key) for key in fields)) for actual, compiled in zip(actual_items, expected_items))):
        raise ProjectControlError('REDACTED_437')

def reiyo_expression_context(plan, document):
    nodes = _copy_node_indices(plan, len(document.get('beats', [])))
    offsets, cursor = ([], 0)
    for node in plan['nodes']:
        offsets.append(cursor)
        cursor += int(node['voice']['duration_us'])
    anchors = []
    for bi, ni in enumerate(nodes):
        node = plan['nodes'][ni]
        preserve = bool({**plan.get('captions', {}), **node.get('caption', {})}.get('preserve_punctuation', False))
        pieces = _validated_node_caption_pieces(node, preserve_punctuation=preserve)
        spoken_pieces = str(node.get('spoken_caption_text', node.get('caption_text', node.get('text', '')))).split('REDACTED_262')
        ranges = _display_caption_unit_ranges(node, int(node['voice']['duration_us']), preserve_punctuation=preserve, base_dir=Path(plan.get('package', {}).get('root', Path.cwd())) / 'REDACTED_336', plan=plan, node_index=ni)
        for ci, (piece, (start, end)) in enumerate(zip(pieces, ranges, strict=True)):
            anchors.append({'id': f'b{bi}REDACTED_438{ci}', 'node': ni, 'beat_index': bi, 'caption_index': ci, 'text': piece, 'start_us': offsets[ni] + start, 'end_us': offsets[ni] + end, 'spoken_text': spoken_pieces[ci] if len(spoken_pieces) == len(pieces) else None})
    sound_anchors = [{'id': 'REDACTED_439' + a['id'], 'time_us': a['start_us'], 'text': a['text'], 'kind': 'visual_landing', 'requires_expression_change': True} for a in anchors]
    for i, anchor in enumerate(plan.get('audio_program', {}).get('semantic_time_anchors', [])):
        precision = str(anchor.get('timing_source', ''))
        if not precision or any((marker in precision for marker in ('whole_event', 'source_range_only', 'edge_bounded', 'confirmed_prefix'))):
            continue
        if isinstance(anchor.get('spoken_start_us'), int):
            sound_anchors.append({'id': 'REDACTED_440' + str(anchor.get('anchor_id', i)), 'time_us': anchor['spoken_start_us'], 'text': anchor.get('text', ''), 'kind': 'spoken_phrase', 'timing_source': precision, 'actual_listening': False})
    evidence = []
    for bi, ni in enumerate(nodes):
        node = plan['nodes'][ni]
        segment = next((s for s in plan.get('audio_program', {}).get('segments', []) if s.get('timeline_start_us') == offsets[ni]), {})
        source = segment.get('source_id')
        mappings = []
        if source:
            source = str((Path(plan.get('package', {}).get('root', '.')) / source).resolve())
            mappings = [{'timeline_start_us': offsets[ni] + int(m['playback_start_us']), 'timeline_end_us': offsets[ni] + int(m['playback_end_us']), 'source_start_us': int(m['source_start_us']), 'source_end_us': int(m['source_end_us'])} for m in segment.get('playback_mapping', [])]
        elif node.get('voice', {}).get('mode') == 'tts' and node['voice'].get('path'):
            source = str(Path(node['voice']['path']).resolve())
            duration = int(node['voice']['duration_us'])
            mappings = [{'timeline_start_us': offsets[ni], 'timeline_end_us': offsets[ni] + duration, 'source_start_us': 0, 'source_end_us': round(duration * float(node['voice'].get('playback_rate', 1)))}]
        voice = node.get('voice', {}) if isinstance(node.get('voice'), dict) else {}
        evidence.append({'id': f'REDACTED_441{bi}', 'kind': 'spoken_text_and_source_mapping', 'beat_index': bi, 'text': str(node.get('text', '')), 'source': source, 'mappings': mappings, 'actual_listening': False, **({'voice_identity': {'mode': 'tts', 'speaker': str(voice.get('speaker', '')), 'backend': str(voice.get('backend', ''))}} if voice.get('mode') == 'tts' else {}), **({'speaker_identity': copy.deepcopy(voice['speaker_identity'])} if voice.get('mode') == 'original' and isinstance(voice.get('speaker_identity'), dict) else {})})
    for i, visual in enumerate(plan.get('visual_program', {}).get('spans', [])):
        if visual.get('carrier_only') or not visual.get('visible_evidence'):
            continue
        evidence.append({'id': 'REDACTED_442' + str(visual.get('visual_span_id', i)), 'kind': 'saved_visual_observation', 'observation': visual['visible_evidence'], 'source': visual.get('source_path', visual.get('path')), 'start_us': visual['timeline_start_us'], 'end_us': visual['timeline_end_us'], 'continuous_playback_verified': False})
    time_points = {0, cursor, *[a[key] for a in anchors for key in ('start_us', 'end_us')], *[a['time_us'] for a in sound_anchors]}
    for visual in plan.get('visual_program', {}).get('spans', []):
        time_points.update((int(visual[k]) for k in ('timeline_start_us', 'timeline_end_us') if k in visual))
    times = [{'id': f'REDACTED_443{t}', 'time_us': t} for t in sorted(time_points) if 0 <= t <= cursor]
    return {'anchors': anchors, 'sound_anchors': sound_anchors, 'body_duration_us': cursor, 'time_anchors': times, 'evidence': evidence, 'selected_visuals': [{k: copy.deepcopy(v.get(k)) for k in ('visual_candidate_id', 'visual_span_id', 'source_path', 'source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us', 'visible_evidence', 'coverage_mode', 'carrier_only')} for v in plan.get('visual_program', {}).get('spans', [])], 'copy_requested_overlays': copy.deepcopy(document.get('overlays', [])), 'method': 'reiyo_expression_with_aheng_caption_clock', 'native_capabilities': {'food_showcase': 'REDACTED_444', 'cooking_action': 'REDACTED_445', 'emphasis': 'REDACTED_446', 'framing': 'REDACTED_447', 'megaphone': {'available': True, 'implementation': 'REDACTED_448', 'activation': 'REDACTED_449', 'coverage': 'REDACTED_450', 'resource_selection': 'REDACTED_451'}, 'short_cue': 'REDACTED_452', 'sound_gain': 'REDACTED_453', 'titles_and_attempts': 'REDACTED_454', 'demonstration': 'REDACTED_455', 'acceptance_scope': 'REDACTED_456'}, 'instructions': 'REDACTED_457'}

def reiyo_expression_schema(context, sound_ids, *, ref_prefix='REDACTED_458', allow_legacy_sounds=False):
    ids = [a['id'] for a in context['anchors']]
    definitions = {'caption_anchor': {'type': 'string', 'enum': ids}, 'time_anchor': {'type': 'string', 'enum': [a['id'] for a in context['time_anchors']]}, 'sound_anchor': {'type': 'string', 'enum': ['none', *[a['id'] for a in context['sound_anchors']]]}, 'sound_id': {'type': 'string', 'enum': ['none', *sound_ids]}, 'catalog_sound_id': {'type': 'string', 'enum': sound_ids}}
    anchor = {'REDACTED_459': ref_prefix + 'REDACTED_460'}
    time_anchor = {'REDACTED_459': ref_prefix + 'REDACTED_461'}
    text_style = {'type': 'object', 'properties': {'size': {'type': 'number', 'minimum': 12, 'maximum': 24}, 'x': {'type': 'number', 'minimum': -0.8, 'maximum': 0.8}, 'y': {'type': 'number', 'minimum': -0.75, 'maximum': 0.75}}, 'required': ['size', 'x', 'y'], 'REDACTED_462': False}
    scene_window = {'type': 'object', 'properties': {'start': time_anchor, 'end': time_anchor}, 'required': ['start', 'end'], 'REDACTED_462': False}
    punchline = {'type': 'object', 'properties': {'candidate_id': {'type': 'string', 'minLength': 1}, **{key: time_anchor for key in ('normal_start', 'shrink_at', 'restore_at', 'normal_end')}}, 'required': ['candidate_id', 'normal_start', 'shrink_at', 'restore_at', 'normal_end'], 'REDACTED_462': False}
    bound_sound_selection = {'type': 'object', 'properties': {'gain_db': {'type': 'number', 'minimum': -24, 'maximum': 6, 'description': 'REDACTED_463'}}, 'required': ['gain_db'], 'REDACTED_462': False}
    bound_sound_selection['properties']['trigger'] = {'type': 'object', 'properties': {'kind': {'type': 'string', 'enum': ['fast_motion', 'reveal', 'technology_cue', 'slap_action', 'comic_reversal', 'completion', 'boiling', 'grilling', 'stir_frying', 'tasting_reaction', 'champagne_pour', 'ice_drop', 'playful_reaction', 'launch', 'short_cue', 'money_cue', 'dish_reveal', 'chopping']}, 'quote': {'type': 'string', 'minLength': 1, 'description': 'REDACTED_464'}, 'visual_candidate_id': {'type': ['string', 'null'], 'description': 'REDACTED_465'}}, 'required': ['kind', 'quote', 'visual_candidate_id'], 'REDACTED_462': False}
    bound_sound_selection['required'].append('trigger')
    visual_trigger_kinds = {'fast_motion', 'slap_action', 'boiling', 'grilling', 'stir_frying', 'champagne_pour', 'ice_drop', 'launch', 'dish_reveal', 'chopping'}
    voice_sound_selection = copy.deepcopy(bound_sound_selection)
    voice_trigger = voice_sound_selection['properties']['trigger']['properties']
    voice_trigger['kind']['enum'] = [value for value in voice_trigger['kind']['enum'] if value not in visual_trigger_kinds]
    voice_trigger['visual_candidate_id'] = {'type': 'null'}
    if allow_legacy_sounds:
        legacy_selection = copy.deepcopy(bound_sound_selection)
        legacy_selection['required'] = []
        legacy_selection['properties'].update({'considered': {'type': 'array', 'items': {'type': 'object', 'properties': {'sound_id': {'type': 'string'}, 'comparison': {'type': 'string'}}, 'REDACTED_462': False}}, **{key: {'type': 'string'} for key in ('choice_reason', 'resource_scope', 'reuse_reason')}})
        definitions['sound_selection'] = legacy_selection
        definitions['voice_sound_selection'] = legacy_selection
    else:
        definitions['sound_selection'] = bound_sound_selection
        definitions['voice_sound_selection'] = voice_sound_selection
    event = {'type': 'object', 'properties': {'start_anchor': anchor, 'end_anchor': anchor, 'kind': {'type': 'string', 'enum': ['emphasis', 'parallel', 'push', 'shrink', 'punchline', 'sound']}, 'promote_captions': {'type': 'boolean'}, 'scale': {'type': 'number', 'minimum': 0.4, 'maximum': 1.5}, 'sound_id': {'REDACTED_459': ref_prefix + 'REDACTED_466'}, 'sound_anchor_id': {'REDACTED_459': ref_prefix + 'REDACTED_467'}, 'sound_selection': {'anyOf': [{'type': 'null'}, {'REDACTED_459': ref_prefix + 'REDACTED_468'}]}, 'reason': {'type': 'string', 'minLength': 1}, 'scene_window': {'anyOf': [{'type': 'null'}, scene_window]}, 'caption_style': {'anyOf': [{'type': 'null'}, text_style]}, 'emphasis_text': {'anyOf': [{'type': 'null'}, {'type': 'string', 'minLength': 2, 'maxLength': 8}], 'description': 'REDACTED_469'}, 'punchline': {'anyOf': [{'type': 'null'}, punchline]}}, 'required': ['start_anchor', 'end_anchor', 'kind', 'promote_captions', 'scale', 'sound_id', 'sound_anchor_id', 'sound_selection', 'reason', 'scene_window', 'caption_style', 'emphasis_text', 'punchline'], 'REDACTED_462': False}
    event['properties']['sound_selection'] = {'anyOf': [{'type': 'null'}, {'REDACTED_459': ref_prefix + 'REDACTED_470'}]}
    punchline_event = copy.deepcopy(event)
    punchline_event['properties']['kind']['enum'] = ['punchline']
    punchline_event['properties']['scale']['maximum'] = 0.8
    punchline_event['properties']['scene_window'] = {'type': 'null'}
    punchline_event['properties']['punchline'] = copy.deepcopy(punchline)
    shrink_event = copy.deepcopy(event)
    shrink_event['properties']['kind']['enum'] = ['shrink']
    shrink_event['properties']['scale']['maximum'] = 0.8
    shrink_event['properties']['punchline'] = {'type': 'null'}
    ordinary_event = copy.deepcopy(event)
    ordinary_event['properties']['kind']['enum'] = ['emphasis', 'sound']
    ordinary_event['properties']['punchline'] = {'type': 'null'}
    push_event = copy.deepcopy(event)
    push_event['properties']['kind']['enum'] = ['parallel', 'push']
    push_event['properties']['scale']['REDACTED_471'] = 1.0
    push_event['properties']['punchline'] = {'type': 'null'}
    visual_events = []
    for kind, minimum, maximum in (('food_showcase', 0.4, 0.8), ('cooking_action', 1.0, 1.5)):
        visual_event = copy.deepcopy(event)
        visual_event['properties']['kind']['enum'] = [kind]
        visual_event['properties']['scale'].update(minimum=minimum, maximum=maximum)
        visual_event['properties']['scene_window'] = {'type': 'null'}
        visual_event['properties']['punchline'] = {'type': 'null'}
        visual_event['properties']['visual_candidate_id'] = {'type': 'string', 'minLength': 1}
        visual_event['required'].append('visual_candidate_id')
        visual_event['properties']['sound_anchor_id'] = {'type': 'string', 'enum': ['none', 'visual_action']}
        visual_event['properties']['sound_selection'] = {'anyOf': [{'type': 'null'}, {'REDACTED_459': ref_prefix + 'REDACTED_468'}]}
        visual_events.append(visual_event)
    event = {'anyOf': [punchline_event, shrink_event, ordinary_event, push_event, *visual_events]}
    sentence = {'type': 'object', 'properties': {'start_anchor': anchor, 'end_anchor': anchor}, 'required': ['start_anchor', 'end_anchor'], 'REDACTED_462': False}
    candidate = {'type': 'object', 'properties': {'id': {'type': 'string', 'minLength': 1}, 'start_anchor': anchor, 'end_anchor': anchor, 'quote': {'type': 'string', 'minLength': 1}, 'evidence_ids': {'type': 'array', 'minItems': 1, 'items': {'type': 'string', 'enum': [e['id'] for e in context['evidence']]}}, 'selected': {'type': 'boolean'}, 'reason': {'type': 'string', 'minLength': 1}}, 'required': ['id', 'start_anchor', 'end_anchor', 'quote', 'evidence_ids', 'selected', 'reason'], 'REDACTED_462': False}
    review = {'type': 'object', 'properties': {'reason': {'type': 'string', 'minLength': 1}, 'candidates': {'type': 'array', 'items': candidate}}, 'required': ['reason', 'candidates'], 'REDACTED_462': False}
    title = {'type': 'object', 'properties': {'text': {'type': 'string', 'minLength': 1}, 'start': time_anchor, 'end': time_anchor, 'style': text_style, 'reason': {'type': 'string', 'minLength': 1}}, 'required': ['text', 'start', 'end', 'style', 'reason'], 'REDACTED_462': False}
    actual_visual = {'type': 'object', 'properties': {'visual_candidate_id': {'type': 'string', 'minLength': 1}, 'start': time_anchor, 'end': time_anchor, 'reason': {'type': 'string', 'minLength': 1}}, 'required': ['visual_candidate_id', 'start', 'end', 'reason'], 'REDACTED_462': False}
    attempt = {'type': 'object', 'properties': {'id': {'type': 'string', 'minLength': 1}, 'reason': {'type': 'string', 'minLength': 1}, 'presentation': {'type': 'string', 'enum': ['sequential_cards', 'growing_counter']}, 'label': {'type': 'string', 'minLength': 1}, 'style': text_style, 'items': {'type': 'array', 'minItems': 2, 'items': actual_visual}}, 'required': ['id', 'reason', 'presentation', 'label', 'style', 'items'], 'REDACTED_462': False}
    return {'type': 'object', 'REDACTED_472': definitions, 'properties': {'method': {'type': 'string', 'const': 'reiyo_expression_v1'}, 'sentences': {'type': 'array', 'items': sentence, 'minItems': 1}, 'events': {'type': 'array', 'items': event}, 'punchline_review': review, 'titles': {'type': 'array', 'items': title}, 'attempt_sequences': {'type': 'array', 'items': attempt}, 'demonstrations': {'type': 'array', 'items': actual_visual}, 'material_queries': {'type': 'array', 'items': {'type': 'string', 'minLength': 1}, 'description': 'REDACTED_473'}, 'missing_resources': {'type': 'array', 'items': {'type': 'string'}, 'description': 'REDACTED_474'}}, 'required': ['method', 'sentences', 'events', 'punchline_review', 'titles', 'attempt_sequences', 'demonstrations', 'material_queries', 'missing_resources'], 'REDACTED_462': False}

def _reiyo_text_style(value, *, default_y=-0.34):
    style = copy.deepcopy(value) if value is not None else {'size': 16, 'x': 0, 'y': default_y}
    for key, low, high in (('size', 12, 24), ('x', -0.8, 0.8), ('y', -0.75, 0.75)):
        number = style.get(key)
        if type(number) not in (int, float) or not math.isfinite(number) or (not low <= number <= high):
            raise ProjectControlError('REDACTED_475' + key)
    return style

def _reiyo_sound_resource(resource, sound_id):
    if not isinstance(resource, dict) or not Path(str(resource.get('path', ''))).is_file():
        raise ProjectControlError('REDACTED_476' + sound_id)
    stat = Path(resource['path']).stat()
    identity = {'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
    if identity != resource.get('file_identity'):
        raise ProjectControlError('REDACTED_477' + sound_id)
    measured = resource.get('measurement', {})
    start, duration = (int(resource.get('source_start_us', 0)), int(resource['duration_us']))
    available = measured.get('file_duration_us')
    tail = measured.get('tail_estimate_us')
    volume = float(resource.get('volume', 1))
    if not isinstance(available, int) or not isinstance(tail, int) or start < 0 or (duration <= 0) or (start + duration > available) or (start + duration < min(tail, available)) or (not math.isfinite(volume)) or (volume <= 0):
        raise ProjectControlError('REDACTED_478' + sound_id)
    return identity

class _ReiyoUnavailableVisual(ProjectControlError):
    pass

def _reiyo_additional_packaging(plan, context, decision, *, reconcile_demonstrations=False):
    points = {a['id']: a['time_us'] for a in context['time_anchors']}

    def window(row):
        try:
            start, end = (points[row['start']], points[row['end']])
        except KeyError as exc:
            raise ProjectControlError('REDACTED_479') from exc
        if start >= end or not str(row.get('reason', '')).strip():
            raise ProjectControlError('REDACTED_480')
        return (start, end)
    titles = []

    def title(text, start, end, style, reason, **extra):
        if not isinstance(text, str) or not text.strip():
            raise ProjectControlError('REDACTED_481')
        normalized = re.sub('REDACTED_482', '', text)
        spoken = ''.join((re.sub('REDACTED_482', '', anchor['text']) for anchor in context['anchors'] if max(start, anchor['start_us']) < min(end, anchor['end_us'])))
        title_parts = [part for piece in re.split('REDACTED_483', text) if (part := re.sub('REDACTED_482', '', piece))]
        repeated_information = normalized in spoken or (len(title_parts) > 1 and all((part in spoken for part in title_parts)))
        if extra.get('kind') == 'title' and normalized and repeated_information:
            return
        titles.append({'text': text, 'start_us': start, 'end_us': end, 'style': _reiyo_text_style(style, default_y=0.55), 'reason': reason, **extra})
    for row in decision.get('titles', []):
        start, end = window(row)
        title(row['text'], start, end, row['style'], row['reason'], kind='title')
    visual_events = [(i, row) for i, row in enumerate(decision.get('events', [])) if row['kind'] in {'food_showcase', 'cooking_action'}]
    wanted = decision.get('demonstrations', []) or decision.get('attempt_sequences', []) or visual_events
    exposed = visible_roll_exposure(plan)['visible_intervals'] if wanted else []
    spans = plan.get('visual_program', {}).get('spans', [])

    def same_visual(span, candidate_id):
        if span.get('visual_candidate_id') == candidate_id:
            return True
        for binding in plan.get('packaging', {}).get('visual_alias_bindings', []):
            if binding.get('requested_candidate_id') != candidate_id or binding.get('visual_span_id') != span['visual_span_id']:
                continue
            source = str(Path(span.get('source_path', span.get('path', ''))).resolve()).casefold()
            fields = ('source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us')
            left, right = binding['inspected_source_range']
            if binding['selected_candidate_id'] != span.get('visual_candidate_id') or binding['source_path'] != source or any((binding[key] != span[key] for key in fields)) or (not left <= span['source_start_us'] < span['source_end_us'] <= right):
                raise ProjectControlError('REDACTED_484')
            return True
        return False

    def actual_visual(row):
        start, end = window(row)
        pieces = []
        for span in spans:
            if not same_visual(span, row['visual_candidate_id']) or span.get('carrier_only'):
                continue
            if span.get('coverage_mode', 'full_frame') == 'partial_overlay':
                continue
            if not str(span.get('visible_evidence', '')).strip():
                raise ProjectControlError('REDACTED_485')
            source = str(span.get('source_path', span.get('path', '')))
            if not source or not Path(source).is_file():
                raise ProjectControlError('REDACTED_486' + source)
            for exposure in exposed:
                if span['visual_span_id'] not in exposure.get('visual_span_ids', [exposure['visual_id']]):
                    continue
                left = max(start, span['timeline_start_us'], exposure['timeline_start_us'])
                right = min(end, span['timeline_end_us'], exposure['timeline_end_us'])
                if right <= left:
                    continue
                mapping = slice_source_timeline_mapping(span, left, right)
                pieces.append({'visual_span_id': span['visual_span_id'], 'source': source, 'timeline_start_us': left, 'timeline_end_us': right, 'source_start_us': mapping['source_start_us'], 'source_end_us': mapping['source_end_us'], 'observation': span['visible_evidence']})
        pieces.sort(key=lambda p: p['timeline_start_us'])
        cursor = start
        for piece in pieces:
            if piece['timeline_start_us'] != cursor:
                raise _ReiyoUnavailableVisual('REDACTED_487')
            cursor = piece['timeline_end_us']
        if not pieces or cursor != end:
            raise _ReiyoUnavailableVisual('REDACTED_488')
        return {**copy.deepcopy(row), 'start_us': start, 'end_us': end, 'source_spans': pieces, 'actual_playback_verified': False}
    demonstrations = []
    retained_demonstrations = []
    for row in decision.get('demonstrations', []):
        try:
            demonstrations.append(actual_visual(row))
        except _ReiyoUnavailableVisual:
            if not reconcile_demonstrations:
                raise
        else:
            retained_demonstrations.append(row)
    if reconcile_demonstrations:
        decision['demonstrations'] = retained_demonstrations
    visual_actions = {}
    skipped_visual_actions = {}
    final_visibility_normalizations = []
    caption_by_id = {a['id']: a for a in context['anchors']}
    for index, row in visual_events:
        left = caption_by_id[row['start_anchor']]['start_us']
        right = caption_by_id[row['end_anchor']]['end_us']
        hits = []
        for segment in spans:
            if not same_visual(segment, row['visual_candidate_id']) or segment.get('carrier_only') or segment.get('coverage_mode') == 'partial_overlay':
                continue
            for exposure in exposed:
                if segment['visual_span_id'] not in exposure.get('visual_span_ids', [exposure['visual_id']]):
                    continue
                a = max(left, segment['timeline_start_us'], exposure['timeline_start_us'])
                b = min(right, segment['timeline_end_us'], exposure['timeline_end_us'])
                if a < b:
                    hits.append((a, b, segment))
        if len(hits) != 1:
            outcome = 'caption_emphasis_only' if row.get('promote_captions') else 'removed'
            skipped_visual_actions[index] = outcome
            final_visibility_normalizations.append({'event_index': index, 'source_kind': row.get('kind'), 'start_anchor': row.get('start_anchor'), 'end_anchor': row.get('end_anchor'), 'requested_candidate_id': row.get('visual_candidate_id'), 'visible_hit_count': len(hits), 'outcome': outcome, 'reason': 'REDACTED_489'})
            continue
        a, b, segment = hits[0]
        action = actual_visual({'visual_candidate_id': row['visual_candidate_id'], 'start': f'REDACTED_443{a}', 'end': f'REDACTED_443{b}', 'reason': row['reason']})
        visual_actions[index] = {**action, 'selected_candidate_id': segment['visual_candidate_id'], 'kind': row['kind']}
    sequences, sequence_ids = ([], set())
    for row in decision.get('attempt_sequences', []):
        if not row.get('id') or row['id'] in sequence_ids or len(row.get('items', [])) < 2 or (not str(row.get('reason', '')).strip()):
            raise ProjectControlError('REDACTED_490')
        sequence_ids.add(row['id'])
        items = [actual_visual(item) for item in row['items']]
        if any((a['end_us'] > b['start_us'] for a, b in zip(items, items[1:]))):
            raise ProjectControlError('REDACTED_491')
        last_source_ends = {}
        for item in items:
            for source in item['source_spans']:
                path = str(Path(source['source']).resolve()).casefold()
                if source['source_start_us'] < last_source_ends.get(path, 0):
                    raise ProjectControlError('REDACTED_492')
                last_source_ends[path] = source['source_end_us']
        for i, item in enumerate(items):
            end = (items[i + 1]['start_us'] if i + 1 < len(items) else item['end_us']) if row['presentation'] == 'growing_counter' else item['end_us']
            title(f"{row['label']} {i + 1}", item['start_us'], end, row['style'], row['reason'], kind='attempt_counter', sequence_id=row['id'], attempt_index=i + 1)
        sequences.append({**copy.deepcopy(row), 'items': items, 'ordering': 'same_source_monotonic_and_final_timeline_preserved', 'cross_source_chronology_verified': len(last_source_ends) == 1})
    for i, left in enumerate(titles):
        for right in titles[i + 1:]:
            if max(left['start_us'], right['start_us']) < min(left['end_us'], right['end_us']) and (abs(left['style']['x'] - right['style']['x']) < 0.05 and abs(left['style']['y'] - right['style']['y']) < 0.05):
                raise ProjectControlError('REDACTED_493')
    return (titles, sequences, demonstrations, visual_actions, skipped_visual_actions, final_visibility_normalizations)

def reiyo_project_promotions(promotions, caption_clock):
    result = []
    for caption in caption_clock:
        left, right = (caption['start_us'], caption['end_us'])
        hits = sorted((p for p in promotions if p['beat_index'] == caption['beat_index'] and max(left, p['start_us']) < min(right, p['end_us'])), key=lambda p: p['start_us'])
        if not hits:
            continue
        cursor = left
        for hit in hits:
            if max(left, hit['start_us']) != cursor or hit['style'] != hits[0]['style']:
                raise ProjectControlError('REDACTED_494' + caption['id'])
            cursor = min(right, hit['end_us'])
        if cursor != right:
            raise ProjectControlError('REDACTED_495' + caption['id'])
        result.append({**copy.deepcopy(caption), 'style': copy.deepcopy(hits[0]['style'])})
    for old in promotions:
        cursor = old['start_us']
        for new in result:
            if new['beat_index'] != old['beat_index'] or max(cursor, new['start_us']) >= min(old['end_us'], new['end_us']):
                continue
            if max(old['start_us'], new['start_us']) != cursor:
                break
            cursor = min(old['end_us'], new['end_us'])
        if cursor != old['end_us']:
            raise ProjectControlError('REDACTED_496')
    return result

def _validate_reiyo_sound_trigger(selection, resource, row, context, sound_anchor, start, end, sound_start, *, fitted_duration_us=None):
    trigger = selection.get('trigger')
    if trigger is None:
        return
    kind = trigger['kind']
    allowed = resource.get('selection_guidance', {}).get('permitted_trigger_kinds')
    if allowed is not None and kind not in allowed:
        raise ProjectControlError(f"REDACTED_497{resource.get('name', '')}REDACTED_498{kind}REDACTED_499")
    if kind == 'comic_reversal' and row['kind'] != 'punchline':
        raise ProjectControlError('REDACTED_500')
    if kind == 'dish_reveal' and row['kind'] != 'food_showcase':
        raise ProjectControlError('REDACTED_501')
    if kind == 'chopping' and row['kind'] != 'cooking_action':
        raise ProjectControlError('REDACTED_502')
    quote = ''.join((c for c in trigger['quote'] if c.isalnum()))
    if not quote:
        raise ProjectControlError('REDACTED_503')
    candidate = trigger.get('visual_candidate_id')
    visual_required = kind in {'fast_motion', 'slap_action', 'boiling', 'grilling', 'stir_frying', 'champagne_pour', 'ice_drop', 'launch', 'dish_reveal', 'chopping'}
    if visual_required and (not candidate):
        raise ProjectControlError('REDACTED_504')
    if candidate:
        visible = [v for v in context['selected_visuals'] if v.get('visual_candidate_id') == candidate and (not v.get('carrier_only')) and (int(v['timeline_start_us']) <= sound_anchor['time_us'] < int(v['timeline_end_us']))]
        matching = [v for v in visible if quote in ''.join((c for c in str(v.get('visible_evidence', '')) if c.isalnum()))]
        if not matching:
            raise ProjectControlError('REDACTED_505')
        if kind in {'boiling', 'grilling', 'stir_frying', 'champagne_pour', 'chopping'}:
            audible_end = sound_start + (fitted_duration_us if fitted_duration_us is not None else int(resource['measurement']['tail_estimate_us']) - int(resource.get('source_start_us', 0)))
            if not any((sound_start >= int(v['timeline_start_us']) and audible_end <= int(v['timeline_end_us']) for v in matching)):
                raise ProjectControlError('REDACTED_506')
    else:
        spoken = ''.join((c for a in context['anchors'] if start <= a['start_us'] < end for c in a.get('spoken_text') or a['text'] if c.isalnum()))
        if quote not in spoken:
            raise ProjectControlError('REDACTED_507')
        anchor_quote = ''.join((c for c in sound_anchor.get('text', '') if c.isalnum()))
        if not anchor_quote or not (quote in anchor_quote or anchor_quote in quote):
            raise ProjectControlError('REDACTED_508')

def _reiyo_frame_sequence(frames):
    result = copy.deepcopy(frames)
    ordered = sorted(result, key=lambda frame: (frame['start_us'], frame['end_us']))
    for earlier, later in zip(ordered, ordered[1:]):
        if earlier['end_us'] <= later['start_us']:
            continue
        first, second = (earlier['scale'], later['scale'])
        progressive = 1 < first < second or 1 > first > second
        if earlier['start_us'] < later['start_us'] and earlier['end_us'] == later['end_us'] and progressive and (earlier['kind'] in {'parallel', 'push', 'emphasis', 'shrink'}) and (later['kind'] in {'parallel', 'push', 'emphasis', 'shrink'}) and (not earlier.get('punchline_id')) and (not later.get('punchline_id')):
            earlier['end_us'] = later['start_us']
        else:
            raise ProjectControlError(f"REDACTED_509{earlier['start_us']}REDACTED_510{earlier['end_us']}REDACTED_511{first}REDACTED_512{later['start_us']}REDACTED_510{later['end_us']}REDACTED_511{second}REDACTED_513")
    return result

def bind_measured_take_sound(plan, item):
    from .reiyo_sound_media import measure_sound_resource
    selection = item['selection']
    spans = [s for s in plan['visual_program']['spans'] if s['visual_span_id'] == selection['visual_span_id']]
    if len(spans) != 1:
        raise ProjectControlError('REDACTED_514')
    span = spans[0]
    source = Path(span['path']).resolve()
    audio = Path(item['path']).resolve()
    if span.get('audio_policy') != 'mute' or span.get('volume', 0) != 0 or span.get('speed_curve') or span.get('carrier_only') or (source != Path(selection['source_path']).resolve()) or (hashlib.sha256(source.read_bytes()).hexdigest() != selection['source_sha256']) or (hashlib.sha256(audio.read_bytes()).hexdigest() != selection['sha256']):
        raise ProjectControlError('REDACTED_515')
    lo, hi = selection['source_us']
    rate = span['playback_rate']
    start = item['start_us']
    duration = item['duration_us']
    if not (0 < rate and span['source_start_us'] <= lo < hi <= span['source_end_us'] and (start == span['timeline_start_us'] + round((lo - span['source_start_us']) / rate)) and (0 < duration <= round((hi - lo) / rate) + 1) and (start + duration <= span['timeline_end_us']) and (item.get('source_start_us', 0) == 0) and (0 < item['volume'] <= 1)):
        raise ProjectControlError('REDACTED_516')
    measured = measure_sound_resource(str(audio))
    if duration != measured['measurement']['file_duration_us'] or any((k in selection and selection[k] != v for k, v in measured.items())):
        raise ProjectControlError('REDACTED_517')
    anchor = {'time_us': start, 'visual_span_id': span['visual_span_id'], 'source_timestamp_us': lo, 'visual_sample_id': selection.get('visual_sample_id')}
    return {**item, 'selection': {**selection, **measured, 'anchor': anchor, 'window_fit': {'mode': 'short_cue', 'timeline_end_us': span['timeline_end_us']}}}

def _normal_restore_limit(context, candidate, restore):
    end = candidate['end_us']
    if restore != end:
        return end
    tails = [v['timeline_end_us'] for v in context.get('selected_visuals', []) if v['timeline_start_us'] < restore < v['timeline_end_us']]
    return min([context['body_duration_us'], *tails]) if tails else end

def compile_reiyo_expression(plan, document, decision, sound_catalog, *, reconcile_demonstrations=False):
    if decision.get('method') != 'reiyo_expression_v1':
        raise ProjectControlError('REDACTED_518')
    if decision.get('missing_resources'):
        raise ProjectControlError('REDACTED_519' + '; '.join(decision['missing_resources']))
    incoming_packaging = plan.get('packaging', {})
    reviewed = incoming_packaging.get('sentence_accents', {})
    if reviewed.get('expression_model'):
        incoming_packaging = dict(incoming_packaging, native_templates=reviewed['source_templates'], sfx=reviewed['source_sfx'])

    def creator_recipe_item(item):
        selection = item.get('selection', {}) if isinstance(item, dict) else {}
        return isinstance(selection, dict) and selection.get('catalog_id') == 'aheng_editing_materials_v1'
    creator_recipe_sfx = [copy.deepcopy(item) for item in incoming_packaging.get('sfx', []) if creator_recipe_item(item)]
    creator_recipe_effects = [copy.deepcopy(item) for item in incoming_packaging.get('effects', []) if creator_recipe_item(item)]
    supplemental_effects = [copy.deepcopy(item) for item in incoming_packaging.get('effects', []) if not creator_recipe_item(item)]
    native_template_spec = copy.deepcopy(incoming_packaging.get('native_templates', {}))
    creator_recipe_templates = [copy.deepcopy(item) for item in native_template_spec.get('items', []) if creator_recipe_item(item)]
    prior_performance = incoming_packaging.get('performance', {})
    prior_reiyo_output = prior_performance.get('method') == 'reiyo_expression_v1' and prior_performance.get('decision') == decision
    supplemental_templates = [] if prior_reiyo_output else [copy.deepcopy(item) for item in native_template_spec.get('items', []) if not creator_recipe_item(item)]
    context = reiyo_expression_context(plan, document)
    display_clock = copy.deepcopy(context['anchors'])
    previous = plan.get('packaging', {}).get('performance', {})
    author_clock = previous.get('authoring_caption_clock', previous.get('caption_clock'))
    if author_clock and previous.get('decision') == decision:

        def beat_extents(clock):
            extents = {}
            for row in clock:
                key = (row['beat_index'], row['node'])
                span = extents.setdefault(key, [row['start_us'], row['end_us']])
                span[0], span[1] = (min(span[0], row['start_us']), max(span[1], row['end_us']))
            return extents
        if beat_extents(author_clock) != beat_extents(display_clock):
            raise ProjectControlError('REDACTED_520')
        context['anchors'] = copy.deepcopy(author_clock)
        current_at = {(a['beat_index'], a['start_us']): a for a in display_clock}
        context['sound_anchors'] = [a for a in context['sound_anchors'] if a['kind'] != 'visual_landing'] + [{'id': 'REDACTED_439' + a['id'], 'time_us': a['start_us'], 'text': current_at.get((a['beat_index'], a['start_us']), a)['text'], 'kind': 'visual_landing', 'requires_expression_change': True} for a in author_clock]
        known_times = {a['time_us'] for a in context['time_anchors']}
        known_times.update((a[k] for a in author_clock for k in ('start_us', 'end_us')))
        context['time_anchors'] = [{'id': f'REDACTED_443{t}', 'time_us': t} for t in sorted(known_times)]
    titles, attempt_sequences, demonstrations, visual_actions, skipped_visual_actions, final_visibility_normalizations = _reiyo_additional_packaging(plan, context, decision, reconcile_demonstrations=reconcile_demonstrations)
    anchors = context['anchors']
    by_id = {a['id']: (i, a) for i, a in enumerate(anchors)}

    def span(row):
        try:
            first, last = (by_id[row['start_anchor']][0], by_id[row['end_anchor']][0])
        except KeyError as exc:
            raise ProjectControlError('REDACTED_521') from exc
        if last < first:
            raise ProjectControlError('REDACTED_522')
        return (first, last, anchors[first]['start_us'], anchors[last]['end_us'])
    covered = []
    sentences = []
    for row in decision['sentences']:
        first, last, start, end = span(row)
        covered.extend(range(first, last + 1))
        sentences.append((start, end))
    if covered != list(range(len(anchors))):
        raise ProjectControlError('REDACTED_523')
    times = {a['id']: a['time_us'] for a in context['time_anchors']}

    def at(identifier):
        if identifier not in times:
            raise ProjectControlError('REDACTED_524' + str(identifier))
        return times[identifier]
    review = decision.get('punchline_review')
    if not isinstance(review, dict) or not str(review.get('reason', '')).strip() or (not isinstance(review.get('candidates'), list)):
        raise ProjectControlError('REDACTED_525')
    evidence = {e['id']: e for e in context['evidence']}
    candidates = {}
    for row in review['candidates']:
        first, last, start, end = span(row)
        identifier = str(row.get('id', '')).strip()
        if not identifier or identifier in candidates or type(row.get('selected')) is not bool:
            raise ProjectControlError('REDACTED_526')
        spoken = [a['spoken_text'] for a in anchors[first:last + 1]]
        quote = re.sub('REDACTED_482', '', str(row.get('quote', '')))
        if not quote or any((text is None for text in spoken)) or quote not in re.sub('REDACTED_482', '', ''.join(spoken)):
            raise ProjectControlError('REDACTED_527')
        ids = row.get('evidence_ids', [])
        beats = {a['beat_index'] for a in anchors[first:last + 1]}
        if not ids or any((identifier not in evidence for identifier in ids)) or (not str(row.get('reason', '')).strip()):
            raise ProjectControlError('REDACTED_528')
        local_evidence, context_evidence = ([], [])
        for evidence_id in ids:
            item = evidence[evidence_id]
            if item['kind'] == 'spoken_text_and_source_mapping' and item['beat_index'] not in beats or (item['kind'] == 'saved_visual_observation' and (not max(start, item['start_us']) < min(end, item['end_us']))):
                context_evidence.append(evidence_id)
            else:
                local_evidence.append(evidence_id)
        if not local_evidence:
            raise ProjectControlError('REDACTED_529')
        source_spans = []
        for item in evidence.values():
            if item['kind'] != 'spoken_text_and_source_mapping' or item['beat_index'] not in beats:
                continue
            for mapping in item['mappings']:
                left, right = (max(start, mapping['timeline_start_us']), min(end, mapping['timeline_end_us']))
                if right <= left:
                    continue
                ratio = (mapping['source_end_us'] - mapping['source_start_us']) / (mapping['timeline_end_us'] - mapping['timeline_start_us'])
                source_spans.append({'source': item['source'], 'timeline_start_us': left, 'timeline_end_us': right, 'source_start_us': mapping['source_start_us'] + round((left - mapping['timeline_start_us']) * ratio), 'source_end_us': mapping['source_start_us'] + round((right - mapping['timeline_start_us']) * ratio)})
        source_spans.sort(key=lambda r: r['timeline_start_us'])
        cursor = start
        for source_span in source_spans:
            if source_span['timeline_start_us'] != cursor:
                raise ProjectControlError('REDACTED_530')
            cursor = source_span['timeline_end_us']
        if row['selected'] and (not source_spans or cursor != end):
            raise ProjectControlError('REDACTED_531')
        candidates[identifier] = {**copy.deepcopy(row), 'start_us': start, 'end_us': end, 'source_spans': source_spans, 'actual_listening': False, 'evidence_scope': {'within_expression': local_evidence, 'context_only': context_evidence}}
    events, sounds, promotions, emphasis_templates, frames, voice_effects, punchlines = ([], [], {}, [], [], [], [])
    explicit_emphasis_contract = any(('emphasis_text' in event for event in decision['events']))
    for event_index, row in enumerate(decision['events']):
        emphasis_template_start_us = None
        normalization = skipped_visual_actions.get(event_index)
        if normalization == 'removed':
            continue
        if normalization == 'caption_emphasis_only':
            row = copy.deepcopy(row)
            row.pop('visual_candidate_id', None)
            row.update({'kind': 'emphasis', 'scale': 1.0, 'sound_id': 'none', 'sound_anchor_id': 'none', 'sound_selection': None, 'scene_window': None, 'punchline': None})
        first, last, start, end = span(row)
        scale = float(row['scale'])
        if not math.isfinite(scale) or not 0.4 <= scale <= 1.5:
            raise ProjectControlError('REDACTED_532')
        kind = row['kind']
        scene_start, scene_end = (start, end)
        visual_action = visual_actions.get(event_index)
        if visual_action is not None:
            if row.get('scene_window') is not None or row.get('punchline') is not None:
                raise ProjectControlError('REDACTED_533')
            scene_start, scene_end = (visual_action['start_us'], visual_action['end_us'])
            if kind == 'food_showcase':
                if not 0.4 <= scale <= 0.8:
                    raise ProjectControlError('REDACTED_534')
                padding = (scene_end - scene_start) // 5
                scene_start, scene_end = (scene_start + padding, scene_end - padding)
            elif not 1 <= scale <= 1.5:
                raise ProjectControlError('REDACTED_535')
            visual_action.update(effect_start_us=scene_start, effect_end_us=scene_end)
        if row.get('scene_window') is not None:
            scene_start, scene_end = (at(row['scene_window']['start']), at(row['scene_window']['end']))
            if not scene_start < scene_end or not max(scene_start, start) < min(scene_end, end):
                raise ProjectControlError('REDACTED_536')
        linked = row.get('punchline')
        punchline_event = None
        if kind == 'punchline':
            if not isinstance(linked, dict) or row.get('scene_window') is not None:
                raise ProjectControlError('REDACTED_537')
            candidate = candidates.get(linked['candidate_id'])
            if candidate is None or not candidate['selected']:
                raise ProjectControlError('REDACTED_538')
            phase_times = [at(linked[k]) for k in ('normal_start', 'shrink_at', 'restore_at', 'normal_end')]
            a, b, c, d = phase_times
            if not (candidate['start_us'] <= a < b < c <= candidate['end_us'] and c < d <= _normal_restore_limit(context, candidate, c) and (start <= b < c <= end)):
                raise ProjectControlError('REDACTED_539')
            if any((p['candidate_id'] == linked['candidate_id'] or max(a, p['normal_start_us']) < min(d, p['normal_end_us']) for p in punchlines)):
                raise ProjectControlError('REDACTED_540')
            scene_start, scene_end = (b, c)
            punchline_event = {'candidate_id': linked['candidate_id'], 'normal_start_us': a, 'shrink_at_us': b, 'restore_at_us': c, 'normal_end_us': d, 'scale': scale, 'sound_id': row['sound_id']}
            punchlines.append(punchline_event)
        elif linked is not None:
            raise ProjectControlError('REDACTED_541')
        if kind in {'shrink', 'punchline'} and scale > 0.8:
            raise ProjectControlError('REDACTED_542')
        if kind in {'push', 'parallel'} and scale <= 1.0:
            raise ProjectControlError('REDACTED_543')
        if kind == 'sound' and (scale != 1.0 or row['promote_captions']):
            raise ProjectControlError('REDACTED_544')
        if row['promote_captions']:
            selected = [copy.deepcopy(a) for a in anchors[first:last + 1]]
            phrase = str(row.get('emphasis_text') or '').strip()
            if not phrase:
                reason = str(row.get('reason', ''))
                quoted = re.search('REDACTED_545', reason)
                named = re.search('REDACTED_546', reason)
                phrase = (quoted or named).group(1).strip() if quoted or named else ''
            if not phrase:
                promoted_text = ''.join((str(anchor.get('spoken_text') or anchor.get('text', '')) for anchor in selected))
                offer = re.search('REDACTED_547', promoted_text)
                phrase = offer.group(0) if offer is not None else ''
            if explicit_emphasis_contract and (not phrase):
                raise ProjectControlError('REDACTED_548')
            if phrase:
                compact_phrase = ''.join((c for c in phrase if c.isalnum() or c == '.'))
                spoken = ''.join((c for anchor in selected for c in str(anchor.get('spoken_text') or anchor.get('text', '')) if c.isalnum() or c == '.'))
                if not 2 <= len(compact_phrase) <= 8 or compact_phrase not in spoken:
                    grounded = ''
                    requested = compact_phrase
                    for length in range(min(8, len(requested)), 1, -1):
                        grounded = next((requested[index:index + length] for index in range(len(requested) - length + 1) if requested[index:index + length] in spoken), '')
                        if grounded:
                            break
                    if not grounded:
                        trigger_quote = str((row.get('sound_selection') or {}).get('trigger', {}).get('quote', ''))
                        trigger = ''.join((c for c in trigger_quote if c.isalnum() or c == '.'))
                        for length in range(min(8, len(trigger)), 1, -1):
                            grounded = next((trigger[index:index + length] for index in range(len(trigger) - length + 1) if trigger[index:index + length] in spoken), '')
                            if grounded:
                                break
                    if not grounded:
                        optional_text_only_emphasis = kind == 'emphasis' and scale == 1.0 and (str(row.get('sound_id') or 'none') == 'none') and (row.get('sound_selection') is None) and (row.get('scene_window') is None) and (row.get('punchline') is None) and (row.get('caption_style') is None) and (visual_action is None) and ('required_emphasis' not in str(row.get('reason', '')))
                        if optional_text_only_emphasis:
                            continue
                        raise ProjectControlError(f'REDACTED_549{phrase!r}REDACTED_550{spoken!r}')
                    phrase = grounded
                    compact_phrase = grounded
                node = int(selected[0]['node'])
                if any((int(anchor['node']) != node for anchor in selected)):
                    raise ProjectControlError('REDACTED_551')
                node_start = sum((int(item['voice']['duration_us']) for item in plan['nodes'][:node]))
                node_duration = int(plan['nodes'][node]['voice']['duration_us'])
                absolute_start = int(selected[0]['start_us'])
                absolute_end = int(selected[-1]['end_us'])
                duration = max(VIP_MIN_READABLE_US, absolute_end - absolute_start)
                offset = min(max(0, absolute_start - node_start), node_duration - duration)
                if offset < 0 or duration > node_duration:
                    ordered_nodes: list[int] = []
                    for anchor in anchors:
                        anchor_node = int(anchor['node'])
                        if anchor_node not in ordered_nodes:
                            ordered_nodes.append(anchor_node)
                    try:
                        node_position = ordered_nodes.index(node)
                    except ValueError as exc:
                        raise ProjectControlError('REDACTED_552') from exc
                    fallback: tuple[int, int] | None = None
                    for candidate_position in range(node_position + 1, len(ordered_nodes)):
                        candidate_node = ordered_nodes[candidate_position]
                        candidate_duration = int(plan['nodes'][candidate_node]['voice']['duration_us'])
                        if candidate_duration >= VIP_MIN_READABLE_US:
                            fallback = (candidate_node, 0)
                            break
                    if fallback is None:
                        for candidate_position in range(node_position - 1, -1, -1):
                            candidate_node = ordered_nodes[candidate_position]
                            candidate_duration = int(plan['nodes'][candidate_node]['voice']['duration_us'])
                            if candidate_duration >= VIP_MIN_READABLE_US:
                                fallback = (candidate_node, candidate_duration - VIP_MIN_READABLE_US)
                                break
                    if fallback is None:
                        raise ProjectControlError('REDACTED_553')
                    node, offset = fallback
                    duration = VIP_MIN_READABLE_US
                emphasis_templates.append({'donor_index': len(emphasis_templates), 'node': node, 'text': phrase, 'offset_us': offset, 'duration_us': duration, 'semantic_anchor_start_us': absolute_start, 'font_size': 40})
                emphasis_template_start_us = absolute_start
        elif row.get('caption_style') is not None:
            raise ProjectControlError('REDACTED_554')
        elif row.get('emphasis_text') not in (None, ''):
            raise ProjectControlError('REDACTED_555')
        if scale != 1.0:
            frames.append({'start_us': scene_start, 'end_us': scene_end, 'scale': scale, 'kind': kind, 'punchline_id': linked['candidate_id'] if linked else None})
        if kind == 'punchline':
            voice_effects.append({'start_us': scene_start, 'end_us': scene_end, 'name': 'REDACTED_556'})
        sound_id = row['sound_id']
        if sound_id != 'none':
            selection = row.get('sound_selection')
            if not isinstance(selection, dict):
                raise ProjectControlError('REDACTED_557')
            if sound_id not in sound_catalog:
                raise ProjectControlError('REDACTED_558')
            sound_anchor = next((a for a in context['sound_anchors'] if a['id'] == row['sound_anchor_id']), None)
            if visual_action is not None:
                if row['sound_anchor_id'] != 'visual_action' or selection.get('trigger', {}).get('visual_candidate_id') != row['visual_candidate_id']:
                    raise ProjectControlError('REDACTED_559')
                sound_anchor = {'id': 'visual_action', 'kind': 'selected_visual_action', 'time_us': scene_start, 'text': selection['trigger']['quote'], 'visual_span_id': visual_action['source_spans'][0]['visual_span_id']}
            elif sound_anchor is not None and (sound_anchor['time_us'] < start and start - sound_anchor['time_us'] <= MEDIA_BOUNDARY_TOLERANCE_US):
                sound_anchor = copy.deepcopy(sound_anchor)
                sound_anchor['time_us'] = start
            if sound_anchor is None or not start <= sound_anchor['time_us'] < end:
                raise ProjectControlError('REDACTED_560')
            if sound_anchor['kind'] == 'visual_landing' and (not (any((a['start_us'] == sound_anchor['time_us'] for a in promotions.values())) or emphasis_template_start_us == sound_anchor['time_us'] or row['promote_captions'] or (scale != 1 and sound_anchor['time_us'] == scene_start) or any((t['start_us'] == sound_anchor['time_us'] for t in titles)))):
                raise ProjectControlError('REDACTED_561')
            resource = sound_catalog.get(sound_id)
            file_identity = _reiyo_sound_resource(resource, sound_id)
            duration = int(resource['duration_us'])
            offset = int(resource.get('anchor_offset_us', 0))
            sound_start = int(sound_anchor['time_us']) - offset
            window_fit = None
            if resource.get('playback_mode') == 'short_cue':
                window_end = min(end, context['body_duration_us'])
                for anchor in anchors:
                    if anchor['start_us'] <= sound_anchor['time_us'] < anchor['end_us']:
                        window_end = min(window_end, anchor['end_us'])
                for visual in context['selected_visuals']:
                    if not visual.get('carrier_only') and visual['timeline_start_us'] <= sound_anchor['time_us'] < visual['timeline_end_us']:
                        window_end = min(window_end, visual['timeline_end_us'])
                duration = min(duration, window_end - sound_start)
                window_fit = {'mode': 'short_cue', 'timeline_end_us': window_end, 'fade_us': min(5000, max(0, duration // 2))}
            elif kind == 'cooking_action' and selection.get('trigger', {}).get('kind') in {'boiling', 'grilling', 'stir_frying', 'chopping'}:
                duration = min(duration, visual_action['end_us'] - sound_start)
                window_fit = {'mode': 'continuous_action', 'timeline_end_us': visual_action['end_us'], 'fade_us': min(20000, duration // 2)}
            if duration <= 0 or offset < 0 or offset >= duration or (sound_start < 0) or (sound_start + duration > context['body_duration_us']):
                raise ProjectControlError('REDACTED_562')
            if punchline_event is not None and (sound_anchor['time_us'] != scene_start or sound_start + duration > punchline_event['normal_end_us']):
                raise ProjectControlError('REDACTED_563')
            trigger_selection = selection
            if visual_action is not None:
                trigger_selection = copy.deepcopy(selection)
                trigger_selection['trigger']['visual_candidate_id'] = visual_action['selected_candidate_id']
            _validate_reiyo_sound_trigger(trigger_selection, resource, row, context, sound_anchor, start, end, sound_start, fitted_duration_us=duration if window_fit else None)
            gain_db = selection.get('gain_db', 0)
            if type(gain_db) not in (int, float) or not math.isfinite(gain_db) or (not -24 <= gain_db <= 6):
                raise ProjectControlError('REDACTED_564')
            sounds.append({'path': resource['path'], 'start_us': sound_start, 'duration_us': duration, 'source_start_us': int(resource.get('source_start_us', 0)), 'volume': float(resource.get('volume', 1.0)) * 10 ** (gain_db / 20), 'selection': {'resource_id': sound_id, 'reason': row['reason'], 'expression_event_index': event_index, 'anchor': copy.deepcopy(sound_anchor), 'sound_offset_us': offset, 'comparison': copy.deepcopy(selection), 'file_identity': file_identity, 'measurement': copy.deepcopy(resource['measurement']), 'basis': 'actual_listening' if resource.get('actual_listening') else 'catalog_metadata', 'actual_listening': bool(resource.get('actual_listening'))}})
            if window_fit:
                sounds[-1]['selection']['window_fit'] = window_fit
        elif row['sound_anchor_id'] != 'none':
            raise ProjectControlError('REDACTED_565')
        elif row.get('sound_selection') is not None:
            raise ProjectControlError('REDACTED_566')
        events.append({**copy.deepcopy(row), 'start_us': start, 'end_us': end})
    frames = _reiyo_frame_sequence(frames)
    if {p['candidate_id'] for p in punchlines} != {identifier for identifier, c in candidates.items() if c['selected']}:
        raise ProjectControlError('REDACTED_567')
    for punchline in punchlines:
        if any((f.get('punchline_id') != punchline['candidate_id'] and max(punchline['normal_start_us'], f['start_us']) < min(punchline['normal_end_us'], f['end_us']) for f in frames)):
            raise ProjectControlError('REDACTED_568')
    for demonstration in demonstrations:
        if any((f['scale'] < 1 and max(f['start_us'], demonstration['start_us']) < min(f['end_us'], demonstration['end_us']) for f in frames)):
            raise ProjectControlError('REDACTED_569')
    for requested in document.get('overlays', []):
        beat = requested.get('beat_index')
        phrase = re.sub('REDACTED_482', '', str(requested.get('text', '')))
        beat_anchors = [a for a in display_clock if a['beat_index'] == beat]
        if not phrase or not beat_anchors:
            raise ProjectControlError('REDACTED_570')
        runs, current = ([], '')
        for a in beat_anchors:
            if a['id'] in promotions:
                current += a['text']
            elif current:
                runs.append(current)
                current = ''
        runs.append(current)
        matched_promotion = any((phrase in re.sub('REDACTED_482', '', text) for text in runs))
        matched_template = any((phrase == re.sub('REDACTED_482', '', item['text']) for item in emphasis_templates))
        matched_title = any((phrase == re.sub('REDACTED_482', '', t['text']) and beat_anchors[0]['start_us'] <= t['start_us'] < t['end_us'] <= beat_anchors[-1]['end_us'] for t in titles))
        if not matched_promotion and (not matched_template) and (not matched_title):
            raise ProjectControlError('REDACTED_571' + str(requested['text']))
    node_starts = []
    node_cursor = 0
    for node in plan.get('nodes', []):
        node_starts.append(node_cursor)
        node_cursor += int(node.get('voice', {}).get('duration_us', 0))

    def timeline_start(item):
        if 'start_us' in item:
            return int(item['start_us'])
        return node_starts[int(item['node'])] + int(item.get('offset_us', 0))
    if creator_recipe_sfx:

        def sound_landing(item):
            return timeline_start(item) + int(item.get('selection', {}).get('sound_offset_us', 0))
        expression_indices = {item['selection']['expression_event_index'] for item in sounds}
        suppressed_sound_indices = {index for index in skipped_visual_actions if decision['events'][index].get('sound_id') not in (None, '', 'none')}
        replaceable_indices = expression_indices | suppressed_sound_indices
        replacements, explicit, legacy = (set(), [], [])
        for item in creator_recipe_sfx:
            cue = item.get('selection', {}).get('model_cue', {})
            if 'replaces_expression_sound_index' not in cue:
                legacy.append(item)
                continue
            replaced = cue['replaces_expression_sound_index']
            if replaced is not None:
                if type(replaced) is not int or replaced not in replaceable_indices or replaced in replacements:
                    raise ProjectControlError('REDACTED_572')
                replacements.add(replaced)
            explicit.append(item)
        remaining = [item for item in sounds if item['selection']['expression_event_index'] not in replacements]
        retained_landings = {sound_landing(item) for item in remaining}
        explicit = [item for item in explicit if item['selection']['model_cue']['replaces_expression_sound_index'] is not None or sound_landing(item) not in retained_landings]
        legacy_landings = {sound_landing(item) for item in legacy}
        sounds = [*legacy, *explicit, *[item for item in remaining if sound_landing(item) not in legacy_landings]]
    for item in incoming_packaging.get('sfx', []):
        if item.get('selection', {}).get('source') == 'same_take_local_review':
            sounds.append(bind_measured_take_sound(plan, item))
    sound_starts = [timeline_start(sound) + int(sound.get('selection', {}).get('sound_offset_us', 0)) for sound in sounds if float(sound.get('volume', 0)) > 0]
    if len(sound_starts) != len(set(sound_starts)):
        raise ProjectControlError('REDACTED_573')
    packaging = plan.setdefault('packaging', {})
    packaging['sfx'] = sounds
    creator_effect_starts = {timeline_start(item) for item in creator_recipe_effects}
    packaging['effects'] = [*creator_recipe_effects, *[item for item in supplemental_effects if timeline_start(item) not in creator_effect_starts]]
    if creator_recipe_templates:

        def template_semantic_start(item):
            if 'semantic_anchor_start_us' in item:
                return int(item['semantic_anchor_start_us'])
            if 'semantic_anchor_offset_us' in item:
                return node_starts[int(item['node'])] + int(item['semantic_anchor_offset_us'])
            return timeline_start(item)

        def normalized_template_text(item):
            return re.sub('REDACTED_482', '', str(item.get('text', '')))
        required_template_texts = {re.sub('REDACTED_482', '', str(item.get('text', ''))) for item in document.get('overlays', []) if re.sub('REDACTED_482', '', str(item.get('text', '')))}
        required_expression_by_start = {}
        for item in emphasis_templates:
            text = normalized_template_text(item)
            if text in required_template_texts:
                required_expression_by_start.setdefault(template_semantic_start(item), set()).add(text)
        creator_recipe_templates = [item for item in creator_recipe_templates if template_semantic_start(item) not in required_expression_by_start or normalized_template_text(item) in required_expression_by_start[template_semantic_start(item)]]
        creator_template_keys = {(template_semantic_start(item), normalized_template_text(item)) for item in creator_recipe_templates}
        creator_template_starts = {template_semantic_start(item) for item in creator_recipe_templates}

        def has_native_text_at_event(item):
            start = timeline_start(item)
            end = start + int(item['duration_us'])
            return any((int(native['node']) == int(item['node']) and normalized_template_text(native) == normalized_template_text(item) and (max(start, timeline_start(native)) < min(end, timeline_start(native) + int(native['duration_us']))) for native in creator_recipe_templates))
        emphasis_templates = [*creator_recipe_templates, *[item for item in emphasis_templates if not has_native_text_at_event(item) and (normalized_template_text(item) in required_template_texts and (template_semantic_start(item), normalized_template_text(item)) not in creator_template_keys or template_semantic_start(item) not in creator_template_starts)]]
    compiled_template_starts = {timeline_start(item) for item in emphasis_templates}
    for item in supplemental_templates:
        start = timeline_start(item)
        if start not in compiled_template_starts:
            emphasis_templates.append(item)
            compiled_template_starts.add(start)
    items_by_node = {}
    for item in emphasis_templates:
        if item.get('text_display_scope') == 'full_video':
            if int(item['node']) != 0 or int(item.get('offset_us', 0)) != 0:
                raise ProjectControlError('REDACTED_320')
            continue
        items_by_node.setdefault(int(item['node']), []).append(item)
    for node, items in items_by_node.items():
        items.sort(key=lambda item: (int(item['offset_us']), int(item['donor_index'])))
        duration = int(plan['nodes'][node]['voice']['duration_us'])
        minimums = [_native_text_minimum_duration_us(item) for item in items]
        if duration < sum(minimums):
            raise ProjectControlError('REDACTED_574')
        starts = []
        for index, item in enumerate(items):
            starts.append(max(int(item['offset_us']), starts[-1] + minimums[index - 1] if starts else 0))
        starts[-1] = min(starts[-1], duration - minimums[-1])
        for index in range(len(starts) - 2, -1, -1):
            starts[index] = min(starts[index], starts[index + 1] - minimums[index])
        for index, item in enumerate(items):
            if starts[index] < 0:
                raise ProjectControlError('REDACTED_575')
            limit = starts[index + 1] if index + 1 < len(starts) else duration
            original_end = int(item['offset_us']) + int(item['duration_us'])
            item['offset_us'] = starts[index]
            item['duration_us'] = min(limit, max(starts[index] + minimums[index], original_end)) - starts[index]
    if incoming_packaging.get('sentence_accents', {}).get('caption_locked_titles') and len(plan['nodes']) == 1:
        donors = [x for x in emphasis_templates if x.get('render_mode') == 'styled_text' and x.get('font_resource') and (x.get('text_display_scope') != 'full_video')]
        fixed = []
        seen = set()
        for item in emphasis_templates:
            onset = item.get('semantic_anchor_start_us', item.get('semantic_anchor_offset_us'))
            if onset is None or item.get('text_display_scope') == 'full_video':
                fixed.append(item)
                continue
            cap = next((c for c in display_clock if c['start_us'] <= onset < c['end_us']), None)
            if cap is None:
                raise ProjectControlError('REDACTED_576')
            start, end = (cap['start_us'], cap['end_us'])
            reviewed_lines = incoming_packaging['sentence_accents'].get('spoken_layers', {})
            if any((row['node'] == cap['node'] and row['offset_us'] == start and (row['duration_us'] == end - start) for row in reviewed_lines.get('items', []))):
                continue
            name = item['text']
            if start in seen and item not in donors:
                continue
            if 'REDACTED_577' in cap['text'] and name in cap['text'] and (len(cap['text'].strip('REDACTED_578')) <= 10):
                name = cap['text'].strip('REDACTED_578')
            row = copy.deepcopy(item)
            if end - start < _native_text_minimum_duration_us(row) and item not in donors:
                choices = [x for x in donors if _native_text_minimum_duration_us(x) <= end - start]
                if not choices:
                    if name not in cap['text']:
                        raise ProjectControlError('REDACTED_579')
                    continue
                row = copy.deepcopy(min(choices, key=lambda x: abs(x['offset_us'] - onset)))
                row.pop('selection', None)
                row['semantic_anchor_start_us'] = start
                row['semantic_anchor_offset_us'] = start
                row['text'] = name
                row['font_size'] = min(row['font_size'], 110 / max(4, len(name)))
                row['visible_width_fraction'] = min(0.86, max(0.24, len(name) * 0.108))
            if end - start < _native_text_minimum_duration_us(row):
                raise ProjectControlError('REDACTED_580')
            row['offset_us'] = start
            row['duration_us'] = min(end - start, max(item['duration_us'], _native_text_minimum_duration_us(row)))
            fixed.append(row)
            seen.add(start)
        emphasis_templates = fixed
    native_title_keys = {(timeline_start(item), re.sub('REDACTED_482', '', str(item.get('text', '')))) for item in emphasis_templates}
    titles = [row for row in titles if (int(row['start_us']), re.sub('REDACTED_482', '', str(row.get('text', '')))) not in native_title_keys]
    packaging['native_templates'] = {'donor_draft': str(native_template_spec.get('donor_draft') or Path(__file__).resolve().parents[2] / 'assets' / 'jianying' / 'REDACTED_581'), 'items': emphasis_templates}
    packaging['text_overlays'] = []
    packaging['performance'] = {'method': 'reiyo_expression_v1', 'decision': copy.deepcopy(decision), 'packaging_profile': decision.get('packaging_profile', 'simple'), 'sound_catalog': copy.deepcopy(sound_catalog), 'events': events, 'frames': frames, 'punchline_review': {'reason': review['reason'], 'candidates': list(candidates.values())}, 'punchlines': punchlines, 'titles': titles, 'attempt_sequences': attempt_sequences, 'demonstrations': demonstrations, 'promotions': [], 'voice_effects': voice_effects, 'caption_clock': display_clock, 'authoring_caption_clock': copy.deepcopy(anchors), 'actual_listening': False, 'native_playback_verified': False}
    if reviewed.get('retained_titles') is not None:
        if reviewed['retained_clock'] != display_clock:
            raise ProjectControlError('REDACTED_582')
        packaging['native_templates'] = copy.deepcopy(reviewed['retained_titles'])
    _compose_reviewed_beats(packaging)
    _project_reference_titles(packaging)
    if final_visibility_normalizations:
        packaging['performance']['final_visibility_normalizations'] = final_visibility_normalizations
    if visual_actions:
        packaging['performance']['visual_actions'] = list(visual_actions.values())
    return plan

def _validate_reiyo_expression_compilation(plan, document):
    performance = plan['packaging']['performance']
    expected = compile_reiyo_expression(copy.deepcopy(plan), document, performance['decision'], performance['sound_catalog'])
    for field in ('performance', 'sfx', 'native_templates', 'text_overlays', 'effects'):
        actual_value = plan['packaging'].get(field)
        expected_value = expected['packaging'].get(field)
        if field == 'native_templates' and isinstance(actual_value, dict):
            fallback = actual_value.get('member_free_export_fallback')
            if isinstance(fallback, dict):
                compiled_items = expected_value.get('items', []) if isinstance(expected_value, dict) else []
                omitted = fallback.get('omitted_paid_emphasis')
                keys = ('text', 'node', 'offset_us', 'duration_us')
                if actual_value.get('items') != [] or not isinstance(omitted, list) or len(omitted) != len(compiled_items) or any((any((left.get(key) != right.get(key) for key in keys)) for left, right in zip(omitted, compiled_items, strict=True))) or (fallback.get('reason') != 'verified_export_dialog_requires_membership') or (fallback.get('display_preservation') != 'complete_copy_remains_in_ordinary_editable_captions'):
                    raise ProjectControlError('REDACTED_583')
                expected_value = copy.deepcopy(expected_value)
                expected_value['items'] = []
                expected_value['member_free_export_fallback'] = copy.deepcopy(fallback)
        if actual_value != expected_value:
            raise ProjectControlError('REDACTED_584' + field)

def refresh_reiyo_caption_display(plan, document, *, reconcile_demonstrations=False):
    performance = plan.get('packaging', {}).get('performance', {})
    if performance.get('method') != 'reiyo_expression_v1':
        return
    compiled = compile_reiyo_expression(copy.deepcopy(plan), document, copy.deepcopy(performance['decision']), performance['sound_catalog'], reconcile_demonstrations=reconcile_demonstrations)
    plan['packaging'] = compiled['packaging']

def reiyo_voice_effect_intervals(plan, start_us, end_us):
    effects = plan.get('packaging', {}).get('performance', {}).get('voice_effects', [])
    hits = [f for f in effects if max(start_us, f['start_us']) < min(end_us, f['end_us'])]
    boundaries = sorted({start_us, end_us, *[max(start_us, f['start_us']) for f in hits], *[min(end_us, f['end_us']) for f in hits]})
    return [{'start_us': left, 'end_us': right, 'effect': 'REDACTED_556' if any((f['start_us'] <= left and right <= f['end_us'] for f in hits)) else None} for left, right in zip(boundaries, boundaries[1:])]

def _reiyo_source_keyframe_time(segment, local_us, *, speed_curve=None):
    source = segment.source_timerange
    duration = segment.target_timerange.duration
    if duration <= 0 or source is None or source.duration <= 0:
        raise ProjectControlError('REDACTED_585')
    if speed_curve:
        from scripts.aheng_action_retime import target_offset_to_source_us
        return source.start + target_offset_to_source_us(speed_curve, int(local_us), source.duration, duration)
    return source.start + round(int(local_us) * source.duration / duration)

def _dialogue_repair_path(plan, original):
    import hashlib
    import subprocess
    import wave
    import numpy as np
    pk = plan.get('packaging', {})
    spec = pk.get('dialogue_repair')
    if not spec:
        return original
    voice = plan['nodes'][0]['voice']
    digest = spec['audio_sha256']
    base = Path(plan['package']['root']).resolve()
    path = (base / 'QA' / 'REDACTED_893' / (digest + 'REDACTED_894')).resolve()
    if not (len(plan['nodes']) == 1 and voice['mode'] == 'tts' and (voice['backend'] == 'multi_voice_dialogue') and (voice['speaker'] == spec['speaker']) and (Path(voice['pre_generated_path']).resolve() == Path(original).resolve()) and re.fullmatch('REDACTED_895', digest) and path.is_relative_to(base) and path.is_file() and spec['phrases'] and spec['windows_us']):
        raise ProjectControlError('REDACTED_896')
    for file, key in ((original, spec['original_sha256']), (path, digest)):
        with Path(file).open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != key:
                raise ProjectControlError('REDACTED_897')
    with wave.open(str(path), 'rb') as inp:
        if inp.getparams()[:3] != (1, 3, 48000):
            raise ProjectControlError('REDACTED_898')

    def pcm(file):
        data = subprocess.check_output(['ffmpeg', 'REDACTED_899', 'error', 'REDACTED_900', str(file), 'REDACTED_901', '48000', 'REDACTED_902', '1', 'REDACTED_903', 'f32le', '-'])
        return np.frombuffer(data, 'REDACTED_904')
    old, current = (pcm(original), pcm(path))
    if len(old) != len(current) or not np.isfinite(current).all():
        raise ProjectControlError('REDACTED_905')
    old = np.clip(old, -1.0, 1.0 - 2 ** (-23))
    cursor = 0

    def unchanged(stop):
        if not np.allclose(old[cursor:stop], current[cursor:stop], atol=2 ** (-22), rtol=0):
            raise ProjectControlError('REDACTED_906')
    for start, end in spec['windows_us']:
        a, b = (round(start * 0.048), round(end * 0.048))
        if not cursor <= a < b <= len(old):
            raise ProjectControlError('REDACTED_907')
        unchanged(a)
        cursor = b
    unchanged(len(old))
    return path

def _recovered_ranges(ranges, pieces, spec, rate):
    if not spec:
        return ranges
    boundaries = [a for a, b in ranges] + [ranges[-1][1]]
    cleaned = lambda t: re.sub('REDACTED_908', '', t)
    seen = set()
    for patch in spec['phrases']:
        i, words = (patch['index'], patch['words'])
        if not (type(i) is int and 0 <= i < len(pieces) and (i not in seen) and words and (cleaned(pieces[i]) == ''.join((w[0] for w in words))) and all((0 <= a < b for _, a, b in words)) and all((a[2] <= b[1] for a, b in zip(words, words[1:]))) and any((l <= words[0][1] < words[-1][2] <= h for l, h in spec['windows_us']))):
            raise ProjectControlError('REDACTED_909')
        seen.add(i)
        if i:
            boundaries[i] = round(words[0][1] / rate)
    result = list(zip(boundaries, boundaries[1:]))
    if any((a >= b for a, b in result)):
        raise ProjectControlError('REDACTED_910')
    return result

def _recovered_words(plan, words):
    spec = plan.get('packaging', {}).get('dialogue_repair')
    if not spec:
        return words
    clock = plan['packaging']['performance']['caption_clock']
    phrases = [re.sub('REDACTED_908', '', c.get('spoken_text') or c['text']) for c in clock]
    offsets = {0: 0}
    at = 0
    for i, w in enumerate(words):
        at += len(w['text'])
        offsets[at] = i + 1
    if ''.join(phrases) != ''.join((w['text'] for w in words)):
        raise ProjectControlError('REDACTED_911')
    result = list(words)
    for patch in sorted(spec['phrases'], key=lambda x: -x['index']):
        i = patch['index']
        a = len(''.join(phrases[:i]))
        b = a + len(phrases[i])
        if a not in offsets or b not in offsets:
            raise ProjectControlError('REDACTED_912')
        result[offsets[a]:offsets[b]] = [dict(text=t, source_start_us=l, source_end_us=h) for t, l, h in patch['words']]
    return result

def _reviewed_tts_edit(plan, spec):
    import hashlib
    fields = spec.split(':')
    if len(fields) != 8 or fields[0] != 'trim_tts_pickup' or (not all((x.isdecimal() for x in fields[3:]))) or (len(plan['nodes']) != 1) or plan['packaging']['performance']['voice_effects']:
        raise ProjectControlError('REDACTED_586')
    voice = plan['nodes'][0]['voice']
    if voice.get('mode') != 'tts' or voice.get('backend') != 'multi_voice_dialogue':
        raise ProjectControlError('REDACTED_587')
    with Path(voice['pre_generated_path']).open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != fields[1]:
            raise ProjectControlError('REDACTED_588')
    found = [x for x in plan['audio_program']['semantic_time_anchors'] if x['anchor_id'] == fields[2]]
    if len(found) != 1 or found[0]['voice_mode'] != 'tts':
        raise ProjectControlError('REDACTED_589')
    cut, clean, tail, begin, end = map(int, fields[3:])
    rate = voice['playback_rate']
    stop, resume = (round(cut / rate), round(tail / rate))
    anchor = found[0]
    if not (0 < cut < clean < tail and 0 < stop <= begin < end <= resume < voice['duration_us'] and (abs(stop - anchor['timeline_start_us']) < 50000) and (abs(resume - anchor['timeline_end_us']) < 150000) and (0.7 <= (tail - clean) / (end - begin) <= 1.3) and (begin - stop <= 350000) and (resume - end <= 350000)):
        raise ProjectControlError('REDACTED_590')
    return (stop, begin, end, resume, cut, clean, tail)

def _padded_tts_window(plan):
    stop, begin, end, resume, cut, clean, tail = _reviewed_tts_edit(plan, plan['packaging']['trim_tts_pickup'])
    speed = (tail - clean) / (end - begin)
    left = tail - round((resume - stop) * speed)
    start = left + round((begin - stop) * speed)
    if not cut <= left <= start <= clean:
        raise ProjectControlError('REDACTED_591')
    return (stop, resume, cut, left, start, clean, tail)

def _pad_reviewed_tts(plan, path):
    import hashlib
    import wave
    spec = plan['packaging'].get('trim_tts_pickup')
    if not spec:
        return path
    _, _, cut, left, start, clean, tail = _padded_tts_window(plan)
    with wave.open(str(path), 'rb') as source:
        params = source.getparams()
        raw = source.readframes(params.nframes)

    def byte(t):
        return round(t * params.framerate / 1000000) * params.sampwidth * params.nchannels
    if params.sampwidth != 3 or params.nchannels != 1 or byte(tail) > len(raw):
        raise ProjectControlError('REDACTED_592')
    part = raw[byte(clean):byte(tail)]
    ends = byte(start) + len(part)
    if ends > byte(tail):
        raise ProjectControlError('REDACTED_593')
    pcm = raw[:byte(cut)] + bytes(byte(start) - byte(cut)) + part + bytes(byte(tail) - ends) + raw[byte(tail):]
    name = hashlib.sha256(pcm).hexdigest()[:20] + FINAL_VOICE_CLEAN_SUFFIX
    dest = path.with_name(name)
    with wave.open(str(dest), 'wb') as out:
        out.setparams(params)
        out.writeframes(pcm)
    return dest

def _apply_tts_pickup_trim(plan, track, sdk, materials, fps):
    spec = plan['packaging'].get('trim_tts_pickup')
    if not spec:
        return
    if not track or len(track.segments) != 1:
        raise ProjectControlError('REDACTED_594')
    stop, resume, cut, left_pad, _, _, tail = _padded_tts_window(plan)
    seg = track.segments[0]
    if seg.source_timerange.start or seg.target_timerange.start or seg.common_keyframes or (seg.target_timerange.end != plan['nodes'][0]['voice']['duration_us']) or (seg.source_timerange.end <= tail):
        raise ProjectControlError('REDACTED_595')
    parts = []
    for left, right, x, y in [(0, stop, 0, cut), (stop, resume, left_pad, tail), (resume, seg.target_timerange.end, tail, seg.source_timerange.end)]:
        child = copy.deepcopy(seg)
        child.segment_id = uuid.uuid4().hex
        child.target_timerange = sdk.Timerange(left, right - left)
        child.source_timerange = sdk.Timerange(x, y - x)
        _reiyo_split_audio_automation(seg, child, left, right, materials)
        if left == stop:
            from scripts.jianying.reiyo_frame_clock import FrameClock
            clock = FrameClock(fps)
            available = clock.time(clock.index(right)) - clock.time(clock.index(left))
            if available <= 0:
                raise ProjectControlError('REDACTED_596')
            speed = type(seg.speed)(max((y - x) / (right - left), (y - x + 1000000 / 48000) / available))
            if seg.speed.global_id not in child.extra_material_refs:
                raise ProjectControlError('REDACTED_597')
            child.extra_material_refs = [speed.global_id if ref == seg.speed.global_id else ref for ref in child.extra_material_refs]
            child.speed = speed
            materials.speeds.append(speed)
        parts.append(child)
    track.segments = parts

def _reiyo_split_audio_automation(segment, child, left_us, right_us, materials):
    duration = segment.target_timerange.duration
    if left_us == 0 and right_us == duration:
        return
    child.common_keyframes = []
    for original in segment.common_keyframes:
        points = sorted(original.keyframes, key=lambda p: p.time_offset)
        if not points or len({p.time_offset for p in points}) != len(points):
            raise ProjectControlError('REDACTED_598')

        def boundary(at):
            exact = next((p for p in points if p.time_offset == at), None)
            if exact is not None:
                return copy.deepcopy(exact)
            before = next((p for p in reversed(points) if p.time_offset < at), None)
            after = next((p for p in points if p.time_offset > at), None)
            point = copy.deepcopy(before or after)
            point.time_offset = at
            if before is not None and after is not None:
                if before.curve_type != 'Line' or after.curve_type != 'Line':
                    raise ProjectControlError('REDACTED_599')
                ratio = (at - before.time_offset) / (after.time_offset - before.time_offset)
                if len(before.values) != len(after.values):
                    raise ProjectControlError('REDACTED_600')
                point.values = [a + (b - a) * ratio for a, b in zip(before.values, after.values)]
            else:
                point.curve_type = 'Line'
                point.left_control = point.right_control = (0.0, 0.0)
            return point
        source_left = _reiyo_source_keyframe_time(segment, left_us)
        source_right = _reiyo_source_keyframe_time(segment, right_us)
        selected = [boundary(source_left), *[copy.deepcopy(p) for p in points if source_left < p.time_offset < source_right], boundary(source_right)]
        group = copy.deepcopy(original)
        group.list_id = uuid.uuid4().hex
        for point in selected:
            point.kf_id = uuid.uuid4().hex
        group.keyframes = selected
        child.common_keyframes.append(group)
    if segment.fade is not None:
        fade = segment.fade
        if 0 < left_us < fade.in_duration or 0 < right_us < fade.in_duration or duration - fade.out_duration < left_us < duration or (duration - fade.out_duration < right_us < duration):
            raise ProjectControlError('REDACTED_601')
        child.extra_material_refs = [ref for ref in child.extra_material_refs if ref != fade.fade_id]
        child.fade = None
        fade_in = fade.in_duration if left_us == 0 else 0
        fade_out = fade.out_duration if right_us == duration else 0
        if fade_in or fade_out:
            child.add_fade(fade_in, fade_out)
            materials.audio_fades.append(child.fade)

def _reiyo_native_float32(value):
    import struct
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ProjectControlError('REDACTED_602')
        return struct.unpack('REDACTED_603', struct.pack('REDACTED_603', value))[0]
    if isinstance(value, dict):
        return {key: _reiyo_native_float32(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_reiyo_native_float32(item) for item in value]
    return value

def _reiyo_native_text(content):
    result = copy.deepcopy(content)
    for style in result.get('styles', []):
        for key in ('bold', 'italic', 'underline'):
            style.setdefault(key, False)
        for key in ('strokes', 'shadows'):
            style.setdefault(key, [])
        fill = style.get('fill')
        if isinstance(fill, dict):
            fill.setdefault('alpha', 1.0)
            solid = fill.get('content', {}).get('solid')
            if isinstance(solid, dict):
                solid.setdefault('alpha', 1.0)
    return result

def reiyo_native_state(document):
    materials = document.get('materials', {})
    media = {m['id']: m for kind in ('videos', 'audios', 'texts') for m in materials.get(kind, [])}
    audio_effects = {m['id']: m for m in materials.get('audio_effects', [])}
    audio_fades = {m['id']: m for m in materials.get('audio_fades', [])}
    speeds = {m['id']: m for m in materials.get('speeds', [])}
    properties = {'REDACTED_604', 'REDACTED_605', 'REDACTED_606', 'REDACTED_607', 'UNIFORM_SCALE', 'REDACTED_608'}
    rows = []
    for track in document.get('tracks', []):
        if track.get('name') == DEFAULT_TRACKS['templates']:
            continue
        if track.get('type') not in {'video', 'audio', 'text'}:
            continue
        for segment in track.get('segments', []):
            material = media.get(segment.get('material_id'))
            if material is None:
                raise ProjectControlError('REDACTED_609')

            def timerange(value):
                if value is None:
                    return None
                if not isinstance(value, dict) or 'duration' not in value:
                    raise ProjectControlError('REDACTED_610')
                return {**copy.deepcopy(value), 'start': value.get('start', 0)}
            clip = copy.deepcopy(segment.get('clip'))
            if isinstance(clip, dict):
                clip.setdefault('alpha', 1.0)
                clip.setdefault('rotation', 0.0)
                for key, default in (('scale', 1.0), ('transform', 0.0)):
                    clip.setdefault(key, {})
                    for axis in ('x', 'y'):
                        clip[key].setdefault(axis, default)
                clip.setdefault('flip', {})
                for axis in ('horizontal', 'vertical'):
                    clip['flip'].setdefault(axis, False)
            row = {'track': track.get('name'), 'type': track['type'], 'target': timerange(segment.get('target_timerange')), 'source': timerange(segment.get('source_timerange')), 'speed': segment.get('speed', 1), 'volume': segment.get('volume', 1), 'visible': segment.get('visible', True), 'reverse': segment.get('reverse', False), 'clip': clip, 'keyframes': [], 'fades': [{'fade_in_duration': fade.get('fade_in_duration', 0), 'fade_out_duration': fade.get('fade_out_duration', 0), 'type': fade.get('type')} for ref in segment.get('extra_material_refs', []) if (fade := audio_fades.get(ref)) is not None], 'megaphone': sorted(([e.get('name'), e.get('resource_id')] for ref in segment.get('extra_material_refs', []) if (e := audio_effects.get(ref, {})).get('name') == 'REDACTED_556'))}
            curves = [copy.deepcopy(speeds[ref]['curve_speed']) for ref in segment.get('extra_material_refs', []) if ref in speeds and speeds[ref].get('curve_speed')]
            if curves:
                row['speed_curves'] = curves
            for keyframes in segment.get('common_keyframes', []):
                if keyframes.get('property_type') in properties:
                    points = []
                    for point in keyframes.get('keyframe_list', []):
                        value = {k: copy.deepcopy(point.get(k)) for k in ('values', 'curveType')}
                        if 'curveType' not in point:
                            value['curveType'] = 'Line'
                        value['time_offset'] = point.get('time_offset', 0)
                        for key in ('left_control', 'right_control'):
                            control = point.get(key, {})
                            value[key] = {axis: control.get(axis, 0.0) for axis in ('x', 'y')}
                        points.append(value)
                    row['keyframes'].append({'property': keyframes['property_type'], 'points': points})
            row['keyframes'].sort(key=lambda k: k['property'])
            if track['type'] == 'text':
                row['text'] = _reiyo_native_text(json.loads(material['content']))
                row['alignment'] = material.get('alignment', 1)
                row['alpha'] = material.get('global_alpha', 1)
            else:
                row['path'] = str(Path(material.get('path', '')).resolve()).casefold()
            rows.append(row)
    rows.sort(key=lambda row: (str(row['track']), row['target']['start'], row['target']['duration'], json.dumps(row, sort_keys=True)))
    return _reiyo_native_float32({'fps': document.get('fps'), 'duration_us': document.get('duration'), 'segments': rows})

def verify_reiyo_native_state(document, expected):
    actual = reiyo_native_state(document)
    if actual != expected:
        raise ProjectControlError('REDACTED_611')
    return {'status': 'passed', 'segments': len(actual['segments']), 'structural_readback_only': True, 'actual_listening': False, 'native_playback_verified': False}

def reiyo_native_build_state(project):
    document = json.loads(project.script.dumps())
    patches = getattr(project, '_cloud_text_patches', {})
    active_texts = {segment.get('material_id') for track in document.get('tracks', []) if track.get('type') == 'text' for segment in track.get('segments', [])}
    for material in document.get('materials', {}).get('texts', []):
        if material.get('id') not in active_texts:
            continue
        patch = patches.get(str(material.get('id') or ''))
        if patch is None:
            continue
        if not isinstance(patch, dict) or not patch.get('id') or (not patch.get('path')):
            raise ProjectControlError('REDACTED_612')
        resource = Path(patch['path'])
        if not resource.is_dir():
            raise ProjectControlError('REDACTED_613' + str(resource))
        content = json.loads(material['content'])
        styles = content.get('styles')
        if not isinstance(styles, list) or not styles:
            raise ProjectControlError('REDACTED_614')
        styles[0]['REDACTED_615'] = {'id': patch['id'], 'path': patch['path']}
        material['content'] = json.dumps(content, ensure_ascii=False)
    return reiyo_native_state(document)

def _reiyo_existing_framing_carries_frame(segment, frame, built_visuals):
    built = next((row for row in built_visuals.values() if row.get('segment_id') == segment.segment_id), None)
    points = built.get('framing_keyframes', []) if built else []
    if len(points) < 2:
        return False
    start = int(segment.target_timerange.start)
    duration = int(segment.target_timerange.duration)
    end = start + duration
    frame_start = int(frame['start_us'])
    frame_end = int(frame['end_us'])
    target = float(frame['scale'])
    is_push = frame.get('kind') == 'push' and target > 1
    if is_push:
        if frame_start > start or frame_end < end:
            return False
    elif (frame_start != start or frame_end != end) and (not (target > 1 and start <= frame_start < frame_end == end)):
        return False
    ordered = sorted(points, key=lambda point: int(point.get('offset_us', -1)))
    if int(ordered[0].get('offset_us', -1)) != 0 or int(ordered[-1].get('offset_us', -1)) != duration:
        return False
    scales = []
    for point in ordered:
        settings = point.get('clip_settings', {})
        scale_x, scale_y = (settings.get('scale_x'), settings.get('scale_y'))
        if type(scale_x) not in (int, float) or type(scale_y) not in (int, float) or (not math.isclose(float(scale_x), float(scale_y), abs_tol=1e-06)):
            return False
        scales.append(float(scale_x))
    if frame.get('kind') == 'push' and target > 1:
        return scales[-1] > scales[0] + 1e-06 and all((right >= left - 1e-06 for left, right in zip(scales, scales[1:])))
    low, high = sorted((1.0, target))
    return math.isclose(scales[0], 1.0, abs_tol=1e-06) and math.isclose(scales[-1], target, abs_tol=1e-06) and all((low - 1e-06 <= scale <= high + 1e-06 for scale in scales)) and all((right >= left - 1e-06 if target >= 1 else right <= left + 1e-06 for left, right in zip(scales, scales[1:])))

def _reiyo_compose_existing_framing(segment, draft_module, frames, built, *, privacy_center=None):
    framing_points = built.get('framing_keyframes', []) if isinstance(built, dict) else []
    if len(framing_points) < 2:
        return False
    start = int(segment.target_timerange.start)
    duration = int(segment.target_timerange.duration)
    if duration <= 0:
        raise ProjectControlError('REDACTED_616')
    property_names = 'REDACTED'
    protected = {*property_names.values(), 'UNIFORM_SCALE'}
    groups = {getattr(getattr(group, 'keyframe_property', None), 'value', None): group for group in segment.common_keyframes}
    if any((name not in groups for name in property_names.values())):
        return False
    speed_curve = built.get('speed_curve')

    def source_time(offset):
        return _reiyo_source_keyframe_time(segment, offset, speed_curve=speed_curve)

    def native_value(group, at):
        points = sorted(group.keyframes, key=lambda point: point.time_offset)
        if not points or any((len(point.values) != 1 for point in points)):
            raise ProjectControlError('REDACTED_617')
        exact = next((point for point in points if point.time_offset == at), None)
        if exact is not None:
            return float(exact.values[0])
        before = next((point for point in reversed(points) if point.time_offset < at), None)
        after = next((point for point in points if point.time_offset > at), None)
        if before is None:
            return float(points[0].values[0])
        if after is None:
            return float(points[-1].values[0])
        if before.curve_type != 'Line' or after.curve_type != 'Line':
            raise ProjectControlError('REDACTED_618')
        ratio = (at - before.time_offset) / (after.time_offset - before.time_offset)
        return float(before.values[0]) + (float(after.values[0]) - float(before.values[0])) * ratio
    offsets = {0, duration}
    for point in framing_points:
        offset = point.get('offset_us')
        if type(offset) is not int or not 0 <= offset <= duration:
            raise ProjectControlError('REDACTED_619')
        offsets.add(offset)
    for frame in frames:
        left = max(start, int(frame['start_us'])) - start
        right = min(start + duration, int(frame['end_us'])) - start
        if left >= right:
            continue
        if left > 0:
            offsets.add(left - 1)
        offsets.update((left, max(left, right - 1), right))

    def expression_factor(offset):
        absolute = start + offset
        return next((float(frame['scale']) for frame in frames if int(frame['start_us']) <= absolute < int(frame['end_us'])), 1.0)
    values = {prop: [] for prop in property_names}
    for offset in sorted(offsets):
        at = source_time(offset)
        factor = expression_factor(offset)
        for prop, native_name in property_names.items():
            base = native_value(groups[native_name], at)
            if prop.startswith('scale_'):
                value = base * factor
            elif privacy_center is not None:
                center = float(privacy_center.get(prop, 0))
                value = center + (base - center) * factor
            else:
                value = base
            values[prop].append((offset, value))
    segment.common_keyframes = [group for group in segment.common_keyframes if getattr(getattr(group, 'keyframe_property', None), 'value', None) not in protected]
    for prop, points in values.items():
        keyframe_property = getattr(draft_module.KeyframeProperty, prop.replace('transform_', 'position_'))
        for offset, value in points:
            segment.add_keyframe(keyframe_property, source_time(offset), value)
    return True

def apply_reiyo_native_performance(project, draft_module, plan, tracks, *, privacy_overlays=(), built_visuals=None):
    performance = plan.get('packaging', {}).get('performance')
    if not performance:
        return
    script = project.script
    fps = float(script.fps)
    if not math.isfinite(fps) or fps <= 0:
        raise ProjectControlError('REDACTED_620')
    for event in performance.get('punchlines', []):
        frame_times = [round(event[k] * fps / 1000000) for k in ('normal_start_us', 'shrink_at_us', 'restore_at_us', 'normal_end_us')]
        if any((a >= b for a, b in zip(frame_times, frame_times[1:]))):
            raise ProjectControlError('REDACTED_621')
    privacy_centers = {str(row['material_id']): row['parent_clip_settings'] for row in privacy_overlays}
    caption_track = script.tracks.get(tracks['captions'])
    if caption_track:
        caption_track.segments.sort(key=lambda seg: seg.target_timerange.start)
    for i, row in enumerate(performance.get('titles', [])):
        style = _reiyo_text_style(row['style'], default_y=0.55)
        project.add_text_simple(row['text'], start_time=row['start_us'], duration=row['end_us'] - row['start_us'], track_name=f'{EXPRESSION_TITLE_TRACK_PREFIX}{i + 1:02d}', style=draft_module.TextStyle(size=style['size'], bold=True, color=(1.0, 0.86, 0), align=1), border=draft_module.TextBorder(alpha=0, width=0), shadow=draft_module.TextShadow(color=(0.02, 0.08, 0.3), alpha=1, diffuse=8, distance=5), clip_settings=draft_module.ClipSettings(transform_x=style['x'], transform_y=style['y']))
    for track in script.tracks.values():
        for seg in track.segments:
            if not isinstance(seg, draft_module.VideoSegment):
                continue
            a, b = (seg.target_timerange.start, seg.target_timerange.end)
            hits = [f for f in performance['frames'] if max(a, f['start_us']) < min(b, f['end_us'])]
            if not hits:
                continue
            protected_properties = {'REDACTED_604', 'REDACTED_605', 'REDACTED_606', 'REDACTED_607', 'UNIFORM_SCALE'}
            if any((getattr(getattr(k, 'keyframe_property', None), 'value', None) in protected_properties for k in seg.common_keyframes)):
                carried = [frame for frame in hits if built_visuals and _reiyo_existing_framing_carries_frame(seg, frame, built_visuals)]
                if len(carried) == len(hits):
                    continue
                built = next((row for row in (built_visuals or {}).values() if row.get('segment_id') == seg.segment_id), None)
                pending = [frame for frame in hits if frame not in carried]
                if not _reiyo_compose_existing_framing(seg, draft_module, pending, built, privacy_center=privacy_centers.get(str(seg.material_id))):
                    raise ProjectControlError('REDACTED_622')
                continue
            times = {0, b - a}
            for f in hits:
                lo, hi = (max(a, f['start_us']) - a, min(b, f['end_us']) - a)
                if lo > 0:
                    times.add(lo - 1)
                times.update((lo, max(lo, hi - 1), hi))
            points = {at: next((f['scale'] for f in hits if f['start_us'] <= a + at < f['end_us']), 1.0) for at in times}
            for prop in ('scale_x', 'scale_y', 'transform_x', 'transform_y'):
                original = float(getattr(seg.clip_settings, prop))
                for at, factor in sorted(points.items()):
                    value = original * factor
                    if prop.startswith('transform_'):
                        parent = privacy_centers.get(str(seg.material_id))
                        center = float(parent.get(prop, 0)) if parent is not None else original
                        value = center + (original - center) * factor
                    seg.add_keyframe(getattr(draft_module.KeyframeProperty, prop.replace('transform_', 'position_')), _reiyo_source_keyframe_time(seg, at), value)
    voice_track = script.tracks.get(tracks['voice'])
    if performance['voice_effects'] and voice_track is None:
        raise ProjectControlError('REDACTED_623')
    if voice_track:
        rebuilt = []
        for seg in voice_track.segments:
            a, b = (seg.target_timerange.start, seg.target_timerange.end)
            hits = [f for f in performance['voice_effects'] if max(a, f['start_us']) < min(b, f['end_us'])]
            if not hits:
                rebuilt.append(seg)
                continue
            source = seg.source_timerange
            for interval in reiyo_voice_effect_intervals(plan, a, b):
                left, right = (interval['start_us'], interval['end_us'])
                child = copy.deepcopy(seg)
                child.segment_id = uuid.uuid4().hex
                child.target_timerange = draft_module.Timerange(left, right - left)
                source_start = source.start + round((left - a) * source.duration / (b - a))
                source_end = source.start + round((right - a) * source.duration / (b - a))
                child.source_timerange = draft_module.Timerange(source_start, source_end - source_start)
                _reiyo_split_audio_automation(seg, child, left - a, right - a, script.materials)
                if interval['effect']:
                    child.add_effect(draft_module.AudioSceneEffectType.REDACTED_556)
                    effect = child.effects[-1]
                    script.materials.audio_effects.append(effect)
                rebuilt.append(child)
        voice_track.segments = rebuilt
    _apply_tts_pickup_trim(plan, voice_track, draft_module, script.materials, script.fps)

def _assign_native_fields(obj, attrs, json_data):
    from inspect import get_annotations
    hints = {}
    for cls in type(obj).__mro__:
        hints.update(get_annotations(cls))
    for name in attrs:
        field = hints[name]
        decode = getattr(field, 'import_json', field)
        setattr(obj, name, decode(json_data[name]))

def _resolve_runtime() -> tuple[Any, Any]:
    skill_root = Path.home() / 'REDACTED_624' / 'skills' / 'REDACTED_625'
    for entry in (skill_root / 'scripts', skill_root / 'scripts' / 'vendor'):
        if str(entry) not in sys.path:
            sys.path.insert(0, str(entry))
    try:
        import pyJianYingDraft as draft
        from jy_wrapper import JyProject
    except ImportError as exc:
        raise ProjectControlError(f'REDACTED_626{exc}') from exc
    if sys.version_info >= (3, 14) and '__annotations__' not in vars(draft.ScriptFile):
        from pyJianYingDraft import util
        if util.assign_attr_with_json is not _assign_native_fields:
            probe = object.__new__(draft.ScriptFile)
            try:
                util.assign_attr_with_json(probe, ['fps'], {'fps': 30})
            except KeyError as exc:
                if exc.args != ('fps',):
                    raise
                util.assign_attr_with_json = _assign_native_fields
    return (JyProject, draft)

def _ensure_native_transition_resource(project: Any, transition: dict[str, Any]) -> Path:
    source = Path(str(transition.get('resource_root', ''))).resolve()
    if not source.is_dir() or not (source / 'config.json').is_file():
        raise ProjectControlError(f'REDACTED_627{source}')
    drafts_root = Path(str(project.root)).resolve()
    if drafts_root.parent.name.casefold() != 'projects':
        raise ProjectControlError(f'REDACTED_628{drafts_root}')
    cache_root = (drafts_root.parent.parent / 'Cache' / 'effect').resolve()
    destination = (cache_root / str(transition['resource_id']) / str(transition['md5'])).resolve()
    if not destination.is_relative_to(cache_root):
        raise ProjectControlError('REDACTED_629')
    if destination.exists():
        if not (destination / 'config.json').is_file():
            raise ProjectControlError(f'REDACTED_630{destination}')
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination)
    if not (destination / 'config.json').is_file():
        raise ProjectControlError(f'REDACTED_631{destination}')
    return destination

def _apply_native_transitions(project: Any, draft_module: Any, transitions: list[dict[str, Any]], built_visuals: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    if not transitions:
        return []
    segment_by_id = {str(segment.segment_id): segment for track in project.script.tracks.values() for segment in track.segments}
    receipts: list[dict[str, Any]] = []
    seen_spans: set[str] = set()
    for raw in transitions:
        transition = _require_object(raw, 'REDACTED_632')
        span_id = str(transition.get('visual_span_id', '')).strip()
        if not span_id or span_id in seen_spans:
            raise ProjectControlError(f'REDACTED_633{span_id}')
        seen_spans.add(span_id)
        built = built_visuals.get(span_id)
        if not isinstance(built, dict):
            raise ProjectControlError(f'REDACTED_634{span_id}')
        segment = segment_by_id.get(str(built.get('segment_id', '')))
        track_name = str(built.get('track_name', ''))
        track = project.script.tracks.get(track_name)
        if segment is None or track is None:
            raise ProjectControlError(f'REDACTED_635{span_id}')
        ordered = sorted(track.segments, key=lambda item: item.target_timerange.start)
        position = next((index for index, item in enumerate(ordered) if str(item.segment_id) == str(segment.segment_id)), -1)
        if position < 0 or position + 1 >= len(ordered):
            raise ProjectControlError(f'REDACTED_636{span_id}')
        following = ordered[position + 1]
        if segment.target_timerange.end != following.target_timerange.start:
            raise ProjectControlError(f'REDACTED_637{span_id}')
        duration_us = _positive_int(transition.get('duration_us'), f'REDACTED_638{span_id}REDACTED_313')
        if duration_us > min(segment.target_timerange.duration, following.target_timerange.duration):
            raise ProjectControlError(f'REDACTED_639{span_id}')
        _ensure_native_transition_resource(project, transition)
        transition_type = next((item for item in draft_module.TransitionType if str(item.value.resource_id) == str(transition['resource_id']) and str(item.value.effect_id) == str(transition['effect_id'])), None)
        if transition_type is None:
            transition_type = SimpleNamespace(value=SimpleNamespace(name=str(transition['name']), is_vip=False, resource_id=str(transition['resource_id']), effect_id=str(transition['effect_id']), md5=str(transition['md5']), default_duration=duration_us, is_overlap=bool(transition['is_overlap'])))
        segment.add_transition(transition_type, duration=duration_us)
        receipts.append({'visual_span_id': span_id, 'outgoing_segment_id': str(segment.segment_id), 'following_segment_id': str(following.segment_id), 'track_name': track_name, 'name': str(transition['name']), 'resource_id': str(transition['resource_id']), 'effect_id': str(transition['effect_id']), 'duration_us': duration_us})
    return receipts

def _relative_time(item: dict[str, Any], node_ranges: list[dict[str, int]]) -> int:
    if 'start_us' in item:
        return _positive_int(item['start_us'], 'start_us', allow_zero=True)
    node_index = item.get('node')
    if isinstance(node_index, bool) or not isinstance(node_index, int) or (not 0 <= node_index < len(node_ranges)):
        raise ProjectControlError(f'REDACTED_640{node_index}')
    offset = _positive_int(item.get('offset_us', 0), 'offset_us', allow_zero=True)
    return node_ranges[node_index]['start_us'] + offset

def _node_range(start_us: int, duration_us: int, voice_duration_us: int, *, voice_mode: str | None=None) -> dict[str, Any]:
    row: dict[str, Any] = {'start_us': int(start_us), 'end_us': int(start_us) + int(voice_duration_us), 'duration_us': int(duration_us), 'voice_duration_us': int(voice_duration_us)}
    if voice_mode is not None:
        row['voice_mode'] = str(voice_mode)
    return row

class _NativeFontSpan:

    def __init__(self, font_resource, *, start=None, end=None, color=None, size=None):
        self.font_resource = dict(font_resource)
        self.start, self.end, self.color, self.size = (start, end, color, size)

    def apply_to_style(self, base_style):
        result = {**copy.deepcopy(base_style), 'font': dict(self.font_resource)}
        if self.start is not None:
            result['range'] = [self.start, self.end]
        if self.color is not None:
            result['fill']['content']['solid']['color'] = list(self.color)
        if self.size is not None:
            result['size'] = self.size
        return result

def ordinary_caption_piece_spec(spec, node_index, start_us, end_us, text=None):
    matches = [(max(0, min(end_us, b['node_offset_end_us']) - max(start_us, b['node_offset_start_us'])), b) for b in spec.get('animation_bindings', []) if b['node'] == node_index]
    overlap, binding = max(matches, key=lambda pair: pair[0], default=(0, None))
    result = spec
    if overlap:
        style = binding['style']
        result = copy.deepcopy(spec)
        for key in ('intro_animation', 'text_animations', 'shadow', 'border'):
            result.pop(key, None)
        result.update({key: copy.deepcopy(style[key]) for key in ('font_resource', 'shadow', 'border', 'clip_settings', 'intro_animation', 'text_animations') if key in style})
        result['style'] = {'size': style['font_size'], **style.get('text_style', {})}
    phrases = [(max(0, min(end_us, b['node_offset_end_us']) - max(start_us, b['node_offset_start_us'])), b) for b in spec.get('phrase_bindings', []) if b['node'] == node_index]
    coverage, phrase = max(phrases, key=lambda pair: pair[0], default=(0, None))
    if coverage:
        result = copy.deepcopy(result)
        style = phrase['style']
        for key in ('font_resource', 'shadow', 'border', 'clip_settings'):
            if key in style:
                result[key] = copy.deepcopy(style[key])
            elif key in ('shadow', 'border'):
                result.pop(key, None)
        result['style'] = {'size': style['font_size'], **style.get('text_style', {})}
        focus = phrase.get('emphasis_text')
        if focus and text is not None and (focus in text):
            result['emphasis_range'] = {'start': text.index(focus), 'end': text.index(focus) + len(focus), 'text_length': len(text), 'color': phrase.get('emphasis_color'), 'scale': phrase.get('emphasis_scale') or 1}
    result = copy.deepcopy(result)
    result.setdefault('style', {}).setdefault('auto_wrapping', True)
    result['style'].setdefault('max_line_width', 0.82)
    return result

def ordinary_caption_native_kwargs(spec, base_dir, draft_module):
    kwargs = {}
    if spec.get('font_resource'):
        font = dict(spec['font_resource'])
        font['path'] = str(_resolve_path(font['path'], base_dir, 'captions.font_resource.path'))
        if not str(font.get('id', '')).strip():
            raise ProjectControlError('REDACTED_641')
        focus = spec.get('emphasis_range')
        if focus:
            spans = []
            if focus['start']:
                spans.append(_NativeFontSpan(font, start=0, end=focus['start']))
            spans.append(_NativeFontSpan(font, start=focus['start'], end=focus['end'], color=focus.get('color'), size=float(spec.get('style', {}).get('size', 15)) * focus['scale']))
            if focus['end'] < focus['text_length']:
                spans.append(_NativeFontSpan(font, start=focus['end'], end=focus['text_length']))
            kwargs['rich_spans'] = spans
        else:
            kwargs['rich_spans'] = [_NativeFontSpan(font)]
    if spec.get('shadow'):
        kwargs['shadow'] = draft_module.TextShadow(**spec['shadow'])
    return kwargs

def _is_spoken_layer(item):
    return item.get('render_mode') == 'styled_text' and 'layers' in (item.get('joint_presentation') or {})

def prepare_spoken_layers(plan, *, reference_manifest, bank, samples, catalog, names=()):
    from scripts.aheng_title_transfer import _spoken_list_display, plan_spoken_line, spoken_name_runs
    from scripts.reference_color import _reference
    import numpy as np
    reference, _, identity = _reference({'reference_manifest': reference_manifest})
    if not reference.get('video_path') or not reference.get('complete_original_script') or reference.get('source_video_sha256') != bank['reference_sha']:
        raise ProjectControlError('REDACTED_936')
    clocks = plan['packaging']['performance']['caption_clock']
    spans = plan['visual_program']['spans']
    prepared, crop_frames, groups = ([], [], [])
    for i, (line, sample) in enumerate(zip(clocks, samples, strict=True)):
        a, b = (line['start_us'], line['end_us'])
        shots = [s for s in spans if not s.get('carrier_only') and (not s.get('canonical_lower_carrier')) and (s['timeline_start_us'] < b) and (s['timeline_end_us'] > a)]
        pts = np.asarray(sample['pts'])
        frames, mono = (sample['frames'], sample['mono'])
        if sample['range_us'] != [a, b] or len(frames) != len(pts) or len(pts) < 3 or (not np.isfinite(pts).all()) or (np.min(np.diff(pts)) <= 0) or (pts[0] < 0) or (pts[-1] >= (b - a) / 1000000.0) or (abs(len(mono) - (b - a) * 0.024) > 480) or (not np.isfinite(mono).all()) or (not shots) or (sample['shot_ids'] != [s['visual_span_id'] for s in shots]):
            raise ProjectControlError('REDACTED_937')
        view = dict(sample['observations'])
        listed, mode = _spoken_list_display(line, sample['timing'], names, shots)
        if mode == 'shown':
            view['runs'] = {}
            for run in spoken_name_runs(line['text'], sample['timing'], listed, end_us=b):
                lo, hi = (run['start_us'] - a, run['end_us'] - a)
                local = np.flatnonzero((pts * 1000000.0 >= lo) & (pts * 1000000.0 < hi))
                if not len(local):
                    raise ProjectControlError('REDACTED_938')
                subset = local[np.rint(np.linspace(0, len(local) - 1, min(4, len(local)))).astype(int)]
                first = len(crop_frames)
                crop_frames.extend((frames[j, :, :, ::-1].copy() for j in subset))
                groups.append((view, run['start_us'], first, len(crop_frames)))
        prepared.append((line, sample, shots, view))
    if groups:
        from scripts.aheng_caption_focus import observe
        import cv2
        maps = observe([cv2.resize(img, (216, 384), interpolation=cv2.INTER_LINEAR) for img in crop_frames])
        for view, key, left, right in groups:
            view['runs'][key] = dict(faces=view.get('faces', []), maps=maps[left:right])
    rows = []
    for i, (line, sample, shots, view) in enumerate(prepared):
        row = plan_spoken_line(i, line, sample['timing'], bank, sample['frames'], np.asarray(sample['pts']), sample['mono'], catalog['native_styled_texts'], view, names=names, previous=rows, context_lines=clocks, visual_spans=shots)
        rows.append(row)
    request = dict(reference_id=identity, spoken_layers=rows)
    _bind_spoken_layers(plan, request, catalog, reference_manifest)
    return request

def _bind_spoken_layers(plan, req, catalog, reference_manifest):
    import hashlib
    from scripts.reference_color import _reference
    ref, _, identity = _reference({'reference_manifest': reference_manifest})
    if not (reference_manifest and ref.get('video_path') and ref.get('complete_original_script') and (req.get('reference_id') == identity)):
        raise ProjectControlError('REDACTED_939')
    with Path(ref['video_path']).open('rb') as media:
        digest = hashlib.file_digest(media, 'sha256').hexdigest()
    clocks = plan['packaging']['performance']['caption_clock']
    segments = plan['audio_program']['segments']
    styles = catalog['native_styled_texts']
    fonts = {str(f['id']): f for v in styles.values() if v.get('selectable_by_exact_id') and v.get('production_selectable') is not False and (f := v.get('font_resource'))}
    selected = []
    seen = set()
    for row in req['spoken_layers']:
        i = row['index']
        if type(i) is not int or not 0 <= i < len(clocks) or i in seen:
            raise ProjectControlError('REDACTED_940')
        seen.add(i)
        clock = clocks[i]
        node = clock['node']
        local = clock['start_us'] - segments[node]['timeline_start_us']
        span = clock['end_us'] - clock['start_us']
        shape = row['joint_presentation']
        layers = shape['layers']
        if not layers or not row['focus'] or row['focus'] not in clock['text'] or (''.join((k['text'] for k in layers)) != clock['text']) or (not any((k['focus'] for k in layers))) or ([clock['start_us'], clock['end_us']] != row['range_us']) or (not shape.get('source_text')) or (shape.get('source_sha256') != digest) or (not 0 <= shape['source_pts'] < ref['duration_seconds']):
            raise ProjectControlError('REDACTED_941')
        for source in shape.get('sources', []):
            if source.get('source_sha256') != digest or not source.get('source_text') or (not 0 <= source.get('source_pts', -1) < ref['duration_seconds']) or (not source.get('focus')) or (source['focus'] not in clock['text']) or (not clock['start_us'] <= source['start_us'] < source['end_us'] <= clock['end_us']):
                raise ProjectControlError('REDACTED_942')
        for k in layers:
            font = k['font_resource']
            if fonts.get(str(font['id'])) != font or not 0 <= k['offset_us'] < k['end_us'] <= span or (not 1 / 3 <= k['y'] <= 2 / 3):
                raise ProjectControlError('REDACTED_943')
        main = next((k for k in layers if k['focus']))
        selected.append(dict(render_mode='styled_text', node=node, offset_us=local, duration_us=span, text=row['focus'], font_resource=main['font_resource'], joint_presentation=copy.deepcopy(shape)))
    if not selected:
        raise ProjectControlError('REDACTED_944')
    return dict(reference_id=identity, source_sha256=digest, items=selected)

def _superseded_by_spoken_line(item, packaging):
    if item.get('render_mode') != 'styled_text' or item.get('text_display_scope') == 'full_video':
        return False
    reviewed = packaging.get('sentence_accents', {}).get('spoken_layers', {})
    return any((row['node'] == item['node'] and row['offset_us'] < item['offset_us'] + item['duration_us'] and (item['offset_us'] < row['offset_us'] + row['duration_us']) for row in reviewed.get('items', [])))

def spoken_layer_items(plan, node_index):
    packaging = plan.get('packaging', {})
    prior = packaging.get('native_templates', {}).get('items', [])
    reviewed = packaging.get('sentence_accents', {}).get('spoken_layers', {})
    items = [x for x in prior if _is_spoken_layer(x) and (not _superseded_by_spoken_line(x, packaging))]
    rows = {}
    for item in [*items, *reviewed.get('items', [])]:
        if not _is_spoken_layer(item) or item['node'] != node_index:
            continue
        key = (item['offset_us'], item['offset_us'] + item['duration_us'])
        if key in rows:
            raise ProjectControlError('REDACTED_918')
        rows[key] = item
    return rows

def _layered_spoken_caption(project, draft_module, item, caption, base_dir, track_name):
    layers = item['joint_presentation']['layers']
    text = caption['text']
    start, end = (int(caption['start_us']), int(caption['end_us']))
    if not layers or ''.join((a['text'] for a in layers)) != text:
        raise ProjectControlError('REDACTED_874')
    script = project.script
    built = []
    for index, run in enumerate(layers):
        name = track_name if not index else f'{track_name}REDACTED_875{index:02d}'
        left = start + int(run.get('offset_us', 0))
        right = start + int(run.get('end_us', end - start))
        duration = right - left
        if not (start <= left < right <= end and run['text'].strip()):
            raise ProjectControlError('REDACTED_876')
        size, x, y, angle = (float(run[k]) for k in ('size', 'x', 'y', 'rotation'))
        if not (4 <= size <= 34 and 0.04 <= x <= 0.96 and (1 / 3 <= y <= 2 / 3) and (abs(angle) <= 45)):
            raise ProjectControlError('REDACTED_877')
        font = run.get('font_resource', item['font_resource'])
        if not font.get('id') or not _resolve_path(font['path'], base_dir, 'REDACTED_878').is_file() or 'REDACTED_879' in str(font) or ('native_banner_red_warmwhite' in str(font)):
            raise ProjectControlError('REDACTED_880')
        spec = dict(font_resource=font, shadow=dict(color=(0.028, 0.018, 0.012), alpha=0.88, distance=float(run.get('shadow', 5.0)), diffuse=9.0, angle=-55.0))
        style = draft_module.TextStyle(size=size, color=tuple(run['ink']), bold=bool(run.get('bold')), align=1, letter_spacing=int(run.get('spacing', 0)))
        segment = draft_module.TextSegment(run['text'], draft_module.trange(left, duration), style=style, border=draft_module.TextBorder(width=float(run['stroke']), color=tuple(run['edge'])), clip_settings=draft_module.ClipSettings(transform_x=2 * x - 1, transform_y=1 - 2 * y, rotation=angle), **ordinary_caption_native_kwargs(spec, base_dir, draft_module))
        if run.get('intro'):
            segment.add_animation(getattr(draft_module.TextIntro, run['intro']), min(int(run.get('intro_us', 155000)), duration // 4))
        for prop, frames in run.get('keyframes', {}).items():
            if prop not in ('uniform_scale', 'position_x', 'position_y', 'rotation'):
                raise ProjectControlError('REDACTED_881')
            previous = -1
            for offset, value in frames:
                if not previous < offset <= duration:
                    raise ProjectControlError('REDACTED_882')
                if prop == 'uniform_scale' and (not 0.35 <= value <= 1.34) or (prop == 'position_x' and (not -0.92 <= value <= 0.92)) or (prop == 'position_y' and (not -1 / 3 <= value <= 1 / 3)) or (prop == 'rotation' and (not -45 <= value <= 45)):
                    raise ProjectControlError('REDACTED_883')
                segment.add_keyframe(getattr(draft_module.KeyframeProperty, prop), int(offset), float(value))
                previous = offset
        built.append((name, segment))
    for name, segment in built:
        if name not in script.tracks:
            script.add_track(draft_module.TrackType.text, name)
        script.add_segment(segment, name)
    return [s for _, s in built]

def add_joint_caption(project, draft_module, item, caption, *, base_dir, track_name):
    text, key = (caption['text'], item['text'])
    if not text or not key or key not in text:
        raise ProjectControlError('REDACTED_884')
    shape = item['joint_presentation']
    if 'layers' in shape:
        return _layered_spoken_caption(project, draft_module, item, caption, base_dir, track_name)
    start, end = (int(caption['start_us']), int(caption['end_us']))
    at = int(shape.get('reveal_us', start))
    if not start <= at < end:
        raise ProjectControlError('REDACTED_885')
    begin = text.index(key)
    if not begin:
        at = start
    ratio = float(shape['ratio'])
    if not 1 <= ratio <= 2.4:
        raise ProjectControlError('REDACTED_886')
    layout = dict(item['clip_settings'])
    y = (1.0 - float(layout.get('transform_y', 0.0))) / 2.0
    if not 1 / 3 <= y <= 2 / 3:
        raise ProjectControlError('REDACTED_887')
    split = int(shape.get('line_break', 0))
    if split and (not 0 < split < len(text) or begin < split < begin + len(key)):
        raise ProjectControlError('REDACTED_888')
    lines = [text[:split], text[split:]] if split else [text]
    width = max((len(row) + (ratio - 1.0) * (len(key) if key in row else 0) for row in lines))
    size = min(float(shape.get('size', 12.6)), 95.0 / width)
    if not 4 <= size <= 18 or abs(float(layout.get('transform_x', 0))) > 0.52:
        raise ProjectControlError('REDACTED_889')
    spec = dict(font_resource=item['font_resource'], style=dict(size=size), shadow=dict(color=(0.025, 0.018, 0.012), alpha=0.88, distance=5.0, diffuse=10.0, angle=-55.0))
    emitted = []
    for lo, hi, line, focus in ((start, at, text[:begin], False), (at, end, text, True)):
        if lo >= hi:
            continue
        if focus:
            if split:
                line = line[:split] + '\n' + line[split:]
            index = begin + int(bool(split and begin >= split))
            spec['emphasis_range'] = dict(start=index, end=index + len(key), text_length=len(line), color=tuple(item['text_style']['color']), scale=ratio)
        elif split and split < len(line):
            line = line[:split] + '\n' + line[split:]
        bindings = ordinary_caption_native_kwargs(spec, base_dir, draft_module)
        style = draft_module.TextStyle(size=size, color=tuple(shape['base_color']), bold=bool(shape.get('bold', False)), align=1)
        segment = draft_module.TextSegment(line, draft_module.trange(lo, hi - lo), style=style, border=draft_module.TextBorder(width=float(shape.get('stroke', 31)), color=(0.032, 0.023, 0.02)), clip_settings=draft_module.ClipSettings(**layout), **bindings)
        if focus:
            intro = item.get('intro_animation')
            if intro:
                segment.add_animation(getattr(draft_module.TextIntro, intro['name']), min(int(intro['duration_us']), int((hi - lo) * 0.32)))
        project.script.add_segment(segment, track_name)
        emitted.append(segment)
    return emitted

def apply_native_text_animations(segment, item, duration, draft_module, *, base_dir=None, fit_caption_window=False):
    fades = item.get('text_fades')
    if fades is not None:
        fade_in, fade_out = (fades['fade_in_us'], fades['fade_out_us'])
        if type(fade_in) is not int or type(fade_out) is not int or min(fade_in, fade_out) < 0 or (fade_in + fade_out > duration):
            raise ProjectControlError('REDACTED_642')
        points = {0: 1.0}
        if fade_in:
            points.update({0: 0.0, fade_in: 1.0})
        if fade_out:
            points.update({duration - fade_out: 1.0, duration: 0.0})
        for at, value in sorted(points.items()):
            segment.add_keyframe(draft_module.KeyframeProperty.alpha, at, value)
    animations = list(item.get('text_animations', []))
    if item.get('intro_animation'):
        animations.append({**item['intro_animation'], 'kind': 'intro'})
    for spec in animations:
        kind = spec.get('kind', 'intro')
        animation_type = {'intro': draft_module.TextIntro, 'outro': draft_module.TextOutro, 'loop': draft_module.TextLoopAnim}[kind]
        animation = animation_type[str(spec['name'])]
        if animation.value.resource_id != str(spec['resource_id']) or animation.value.effect_id != str(spec['effect_id']):
            raise ProjectControlError('REDACTED_643' + str(spec['name']))
        path = Path(spec['path'])
        if not path.is_absolute() and base_dir is not None:
            path = Path(base_dir) / path
        path = path.resolve()
        animation_duration = int(spec['duration_us'])
        if fit_caption_window:
            animation_duration = duration if kind == 'loop' else min(animation_duration, duration)
        if not (path / 'config.json').is_file() or not 0 < animation_duration <= duration:
            raise ProjectControlError('REDACTED_644' + str(spec['name']))
        segment.add_animation(animation, duration=animation_duration)
        instance = segment.animations_instance.animations[-1]
        original_export = instance.export_json

        def export_bound_animation(original_export=original_export, path=path):
            return {**original_export(), 'path': path.as_posix()}
        instance.export_json = export_bound_animation

def _native_styled_text_runs(items, node_ranges, existing_titles=()):
    runs = []
    title_windows = [({_normalized_spoken_text(line) for line in row['text'].splitlines()}, row['start_us'], row['end_us']) for row in existing_titles]
    metadata = {'node', 'offset_us', 'start_us', 'duration_us', 'minimum_duration_us', 'semantic_anchor_offset_us', 'selection'}
    for item in items:
        start = _relative_time(item, node_ranges)
        duration = int(item['duration_us'])
        node_end = int(node_ranges[int(item['node'])]['end_us'])
        if item.get('text_display_scope') == 'full_video':
            if int(item['node']) != 0 or int(item.get('offset_us', 0)) != 0:
                raise ProjectControlError('REDACTED_320')
            node_end = int(node_ranges[-1]['end_us'])
            duration = node_end - start
        text = str(item['text']).strip()
        if not text or duration <= 0 or start + duration > node_end:
            raise ProjectControlError('REDACTED_645')
        text_key = _normalized_spoken_text(text)
        if text_key and any((text_key in lines and title_end - title_start >= duration and (max(start, title_start) < min(start + duration, title_end)) for lines, title_start, title_end in title_windows)):
            continue
        static = bool(item.get('font_resource')) and (not any((item.get(key) for key in ('text_animations', 'intro_animation', 'animation_resource', 'text_fades'))))
        identity = {k: v for k, v in item.items() if k not in metadata}
        previous = runs[-1] if runs else None
        if static and previous and previous['static'] and (previous['start_us'] + previous['duration_us'] == start) and (previous['identity'] == identity):
            previous['duration_us'] += duration
            previous.setdefault('continuations', []).append(item)
        else:
            runs.append({'item': item, 'start_us': start, 'duration_us': duration, 'static': static, 'identity': identity})
    return runs

def fit_native_font_placement(item, canvas_width, canvas_height, *, measured_half=None, fixed_ink=False):
    from PIL import ImageFont
    clip = dict(item.get('clip_settings', {'transform_y': 0.4}))
    font_resource = item.get('font_resource')
    if not font_resource:
        return clip
    width, height = (float(canvas_width), float(canvas_height))
    style = item.get('text_style', {})
    em = max(1, round(float(item.get('font_size', 15)) * height / 300))
    font = ImageFont.truetype(str(font_resource['path']), em)
    lines = str(item['text']).split('\n')
    gap = max(0, float(style.get('letter_spacing', 0))) * height / 300
    line_gap = max(0, float(style.get('line_spacing', 0))) * height / 300
    if style.get('vertical'):
        ink_w = len(lines) * (em + line_gap)
        ink_h = max((len(line) for line in lines)) * (em + gap)
    else:
        ink_w = max((max(font.getlength(line), font.getbbox(line)[2] - font.getbbox(line)[0]) + max(0, len(line) - 1) * gap for line in lines))
        ink_h = len(lines) * (em + line_gap)
    pad = em * (0.16 if style.get('italic') else 0.1)
    shadow = item.get('shadow') or {}
    pad += abs(float(shadow.get('distance', 0))) + max(0, float(shadow.get('diffuse', 0)))
    ink_w, ink_h = (ink_w + 2 * pad, ink_h + 2 * pad)
    target_width = item.get('visible_width_fraction')
    if target_width is not None:
        if type(target_width) not in (int, float) or not 0 < target_width <= 1:
            raise ProjectControlError('REDACTED_646')
        scale = target_width * width / ink_w
        clip.update(scale_x=scale, scale_y=scale)
    sx, sy = (float(clip.get('scale_x', 1)), float(clip.get('scale_y', 1)))
    theta = math.radians(float(clip.get('rotation', 0)))
    a, b = (abs(math.cos(theta)), abs(math.sin(theta)))
    box_w = a * ink_w * abs(sx) + b * ink_h * abs(sy)
    box_h = b * ink_w * abs(sx) + a * ink_h * abs(sy)
    if fixed_ink:
        measured_half.extend((box_w / width, box_h / height))
        return clip
    ratio = min(1.0, 0.92 * width / box_w, 0.92 * height / box_h)
    if ratio < 1:
        clip.update(scale_x=sx * ratio, scale_y=sy * ratio)
    half_x, half_y = (box_w * ratio / width, box_h * ratio / height)
    if measured_half is not None:
        measured_half.extend((half_x, half_y))
    for key, half in [('transform_x', half_x), ('transform_y', half_y)]:
        value = float(clip.get(key, 0))
        fitted = max(-0.92 + half, min(0.92 - half, value))
        if fitted != value:
            clip[key] = fitted
    return clip

def native_arc_glyphs(item, width, height):
    from PIL import ImageFont
    text = str(item['text']).strip()
    if not item.get('font_resource') or not 2 <= len(text) <= 14 or '\n' in text or item.get('intro_animation') or item.get('text_animations') or item.get('line_colors'):
        raise ProjectControlError('REDACTED_647')
    fitted = fit_native_font_placement(item, width, height)
    em = max(1, round(float(item.get('font_size', 15)) * height / 300))
    font = ImageFont.truetype(str(item['font_resource']['path']), em)
    advances = [max(font.getlength(glyph), em * 0.3) + em * 0.07 for glyph in text]
    span = sum(advances)
    sx, sy = (fitted.get('scale_x', 1), fitted.get('scale_y', 1))
    scale = min(1.0, 0.84 * width / (span * sx + em))
    sx, sy = (sx * scale, sy * scale)
    half_x = (span * sx + em) / width
    rise = min(span * sx * 0.19, height * 0.09)
    direction = 1 if item['text_layout'] == 'arc_up' else -1
    half_y = (rise + em * sy * 1.35) / height
    center_x = max(-0.92 + half_x, min(0.92 - half_x, fitted.get('transform_x', 0)))
    center_y = max(-0.92 + half_y, min(0.92 - half_y, fitted.get('transform_y', 0)))
    cursor = -span / 2
    for glyph, advance in zip(text, advances):
        x = cursor + advance / 2
        position = 2 * x / span
        cursor += advance
        if glyph.isspace():
            continue
        yield (glyph, {**fitted, 'scale_x': sx, 'scale_y': sy, 'transform_x': center_x + 2 * x * sx / width, 'transform_y': center_y + direction * 2 * rise * (0.5 - position ** 2) / height, 'rotation': float(fitted.get('rotation', 0)) + direction * 26 * position})

def _apply_native_arc(project, draft_module, item, start, duration, track_index):
    glyphs = []
    font = item['font_resource']
    for glyph_index, (glyph, placement) in enumerate(native_arc_glyphs(item, project.script.width, project.script.height)):
        segment = project.add_text_simple(glyph, start_time=start, duration=duration, track_name=f'{NATIVE_TEMPLATE_TRACK_PREFIX}{track_index:02d}REDACTED_648{glyph_index + 1:02d}', style=draft_module.TextStyle(size=float(item.get('font_size', 15)), **item.get('text_style', {})), border=draft_module.TextBorder(**item.get('border', {'alpha': 0, 'width': 0})), **{'shadow': draft_module.TextShadow(**item['shadow'])} if item.get('shadow') else {}, clip_settings=draft_module.ClipSettings(**placement), rich_spans=[_NativeFontSpan(font)])
        if segment is None:
            raise ProjectControlError(f'REDACTED_649{glyph}')
        apply_native_text_animations(segment, item, duration, draft_module)
        glyphs.append(str(segment.material_id))
    return glyphs

def _timed_title_sounds(packaging, node_ranges, accents):
    titles = packaging.get('native_templates', {}).get('items', [])
    actions = [(t, t['title_demo']['sound']) for t in titles if t.get('title_demo', {}).get('sound')]
    if not actions:
        return []
    catalog = json.loads(Path(packaging['material_catalog']['path']).read_bytes())
    resources = {v['material_id']: v for v in catalog['sound_effects'].values()}
    sounds = []
    ranges = [(r['sound']['start_us'], r['sound']['start_us'] + r['sound']['duration_us']) for r in accents]
    for row in packaging.get('sfx', []):
        at = _relative_time(row, node_ranges)
        ranges.append((at, at + row['duration_us']))
    for card, edit in actions:
        asset = resources[edit['material_id']]
        source, peak, length = (edit[k] for k in ('source_start_us', 'peak_us', 'duration_us'))
        if not (0 <= source <= peak < source + length and 0 < edit['volume'] <= 1 and (source + length <= asset['measurement']['decoded_duration_us']) and (length >= 100000)):
            raise ProjectControlError('REDACTED_650')
        left = _relative_time(card, node_ranges)
        at = left + card['title_peak_us'] - (peak - source)
        stop = at + length
        if at < left or stop > left + card['duration_us'] or any((a < stop + 80000 and b > at - 80000 for a, b in ranges)):
            continue
        ranges.append((at, stop))
        sounds.append(dict(path=asset['path'], start_us=at, duration_us=length, source_start_us=source, peak_us=peak, volume=edit['volume'], selection=dict(catalog_id=catalog['catalog_id'], material_id=asset['material_id'])))
    return sounds

def _title_sound_anchor(item, start, duration, accents):
    text = _normalized_spoken_text(item['text'])
    if not text:
        return
    for mark in accents:
        word = _normalized_spoken_text(mark['word'])
        if not word or (word not in text and text not in word):
            continue
        sound = mark['sound']
        attack = sound.get('peak_us')
        if attack is None:
            continue
        delta = attack - sound.get('source_start_us', 0)
        if 0 <= delta < sound['duration_us'] and start <= sound['start_us'] + delta < start + duration:
            return (sound['start_us'], delta)

def _pulse_titles_on_realized_audio(draft_module, fps, pending, receipt, track):
    from .reiyo_frame_clock import FrameClock
    clock = FrameClock(fps)
    sounds = {r['authored_target']['start']: r['native_target']['start'] for r in receipt['segments'] if r['track'] == track}
    for seg, anchor, scale, d in pending:
        onset, delta = anchor
        peak = sounds[onset] + delta
        start = seg.target_timerange.start
        duration = seg.target_timerange.duration
        first = clock.index(start)
        last = clock.index(start + duration) - first - 1
        if last < 2:
            continue
        hit = max(0, min(last - 1, round((peak - start) * float(clock.fps) / 1000000.0)))
        rise = max(1, round(0.1 * float(clock.fps)))
        points = {0: d['initial']}
        if hit > 2 * rise:
            points[0] = max(0.92, d['initial'])
            points[hit - rise] = 0.985
        points[hit] = max(1.025, d['crest'])
        points[min(last, hit + rise)] = 1.0
        for index, value in sorted(points.items()):
            seg.add_keyframe(draft_module.KeyframeProperty.uniform_scale, clock.time(first + index) - start, scale * value)

def apply_native_styled_texts(project, draft_module, items, node_ranges, existing_titles=(), *, accents=(), pending_pulses=None):
    applied = []
    for index, run in enumerate(_native_styled_text_runs(items, node_ranges, existing_titles)):
        item, start, duration = (run['item'], run['start_us'], run['duration_us'])
        text = str(item['text']).strip()
        style_id = str(item['style_id'])
        resource_root = Path(item['resource_root']).resolve()
        font_resource = item.get('font_resource')
        if font_resource is not None:
            font_path = Path(font_resource['path']).resolve()
            if not str(font_resource.get('id', '')).strip() or not font_path.is_file():
                raise ProjectControlError('REDACTED_651' + style_id)
            font_resource = {'id': str(font_resource['id']), 'path': font_path.as_posix()}
        elif not (resource_root / style_id).is_dir():
            raise ProjectControlError('REDACTED_652' + style_id)
        source = resource_root / style_id
        resources = sorted((child for child in source.iterdir() if child.is_dir() and (child / 'config.json').is_file())) if font_resource is None else []
        effect_path = resources[0] if resources else source
        if font_resource is None and (not (effect_path / 'config.json').is_file()):
            raise ProjectControlError('REDACTED_653' + str(effect_path))
        spans = [_NativeFontSpan(font_resource)] if font_resource is not None else []
        if item.get('title_demo'):
            d = item['title_demo']
            split = d['split']
            spans = [_NativeFontSpan(font_resource, start=a, end=b, color=ink, size=item['font_size'] * scale) for a, b, ink, scale in ((0, split, d['ink'], 1.0), (split, len(text), d['second'], d['ratio'])) if a < b]
        if item.get('line_colors'):
            lines = text.split('\n')
            colors = item['line_colors']
            if font_resource is None or len(lines) != len(colors) or any((not line.strip() for line in lines)):
                raise ProjectControlError('REDACTED_654')
            spans, cursor = ([], 0)
            for index, (line, color) in enumerate(zip(lines, colors)):
                end = cursor + len(line) + (1 if index < len(lines) - 1 else 0)
                spans.append(_NativeFontSpan(font_resource, start=cursor, end=end, color=color))
                cursor = end
        if item.get('text_layout') in ('arc_up', 'arc_down'):
            glyphs = _apply_native_arc(project, draft_module, item, start, duration, index + 1)
            applied.append({'material_id': glyphs[0], 'glyph_material_ids': glyphs, 'style_id': style_id, 'layout': item['text_layout'], 'start_us': start, 'duration_us': duration, 'text': text})
            continue
        with _caption_resource_lock(style_id):
            segment = project.add_text_simple(text, start_time=start, duration=duration, track_name=f'{NATIVE_TEMPLATE_TRACK_PREFIX}{index + 1:02d}', style=draft_module.TextStyle(size=float(item.get('font_size', 15)), **item.get('text_style', {})), border=draft_module.TextBorder(**item.get('border', {'alpha': 0, 'width': 0})), **{'shadow': draft_module.TextShadow(**item['shadow'])} if item.get('shadow') else {}, **{'background': draft_module.TextBackground(**item['text_background'])} if item.get('text_background') else {}, clip_settings=draft_module.ClipSettings(**fit_native_font_placement(item, project.script.width, project.script.height)), **{'rich_spans': spans} if spans else {})
            if segment is not None:
                if font_resource is None:
                    segment.add_effect(style_id)
                    project._cloud_text_patches[str(segment.material_id)] = {'id': style_id, 'path': effect_path.as_posix()}
        if segment is None:
            raise ProjectControlError('REDACTED_655' + style_id)
        apply_native_text_animations(segment, item, duration, draft_module)
        if item.get('title_demo') and duration >= 180000:
            d = item['title_demo']
            scale = fit_native_font_placement(item, project.script.width, project.script.height).get('scale_x', 1.0)
            anchor = _title_sound_anchor(item, start, duration, accents)
            if anchor is not None and pending_pulses is not None:
                pending_pulses.append((segment, anchor, scale, d))
            else:
                at = min(duration // 3, item['title_peak_us'])
                for dt, value in ((0, d['initial']), (at, d['crest']), (min(at + 110000, duration - 1), 1.0)):
                    segment.add_keyframe(draft_module.KeyframeProperty.uniform_scale, dt, scale * value)
        applied.append({'material_id': str(segment.material_id), 'style_id': style_id, 'start_us': start, 'duration_us': duration, 'text': text})
    return applied

def _prepare_native_template_items(native_spec: dict[str, Any], node_ranges: list[dict[str, int]], caption_timeline: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for raw_item in _require_list(native_spec.get('items'), 'native_templates.items'):
        item = dict(_require_object(raw_item, 'REDACTED_656'))
        item['start_us'] = _relative_time(item, node_ranges)
        if item.get('text_display_scope') == 'full_video':
            item['duration_us'] = int(node_ranges[-1]['end_us']) - item['start_us']
        has_anchor_start = 'caption_unit_start' in item
        has_anchor_end = 'caption_unit_end' in item
        if has_anchor_start != has_anchor_end:
            raise ProjectControlError('REDACTED_657')
        if not has_anchor_start and item.get('align_to_caption') is True:
            template_key = _normalized_spoken_text(item.get('text', ''))
            matching_caption = next((point for point in caption_timeline if point.get('node') == item.get('node') and _normalized_spoken_text(point.get('text', '')) == template_key), None)
            if matching_caption is not None:
                item['start_us'] = int(matching_caption['start_us'])
        items.append(item)
    return items

def _validate_native_caption_timing(plan: dict[str, Any]) -> None:
    if isinstance(plan.get('packaging', {}).get('text_overlays'), list) and plan.get('project', {}).get('no_narration') is not True:
        document = {'packaging_owner': 'execution', 'beats': [{'caption_units': str(node.get('spoken_caption_text', node.get('caption_text', node['text']))).split('REDACTED_262'), 'subtitle_units': str(node.get('caption_text', node['text'])).split('REDACTED_262')} for node in plan['nodes'] if node.get('voice', {}).get('mode') != 'location_sound']}
        _validate_compiled_overlay_timing(plan, document)
    cursor = 0
    node_ranges: list[dict[str, int]] = []
    captions: list[dict[str, Any]] = []
    for index, node in enumerate(plan['nodes']):
        voice = node['voice']
        duration = _silent_node_duration(voice, plan['rhythm']) if voice.get('mode') == 'silent' else int(voice['duration_us'])
        caption_spec = {**plan.get('captions', {}), **node.get('caption', {})}
        preserve = bool(caption_spec.get('preserve_punctuation', False))
        pieces = _validated_node_caption_pieces(node, preserve_punctuation=preserve)
        ranges = _display_caption_unit_ranges(node, duration, preserve_punctuation=preserve, base_dir=Path(plan['package']['root']) / 'REDACTED_336', plan=plan, node_index=index)
        node_duration = duration + int(node.get('information_hold_us', 0))
        node_ranges.append(_node_range(cursor, node_duration, duration))
        captions.extend(({'node': index, 'piece_index': piece_index, 'text': piece, 'start_us': cursor + start, 'end_us': cursor + end} for piece_index, (piece, (start, end)) in enumerate(zip(pieces, ranges, strict=True))))
        cursor = _next_spoken_node_start(cursor + node_duration, plan['rhythm'])
    items = _prepare_native_template_items(plan['packaging']['native_templates'], node_ranges, captions)
    ranges_by_node: dict[int, list[tuple[int, int]]] = {}
    for item in items:
        node_index = int(item['node'])
        start, duration = (int(item['start_us']), int(item['duration_us']))
        if item.get('text_display_scope') == 'full_video':
            if node_index != 0 or start != node_ranges[0]['start_us'] or start + duration != node_ranges[-1]['end_us']:
                raise ProjectControlError('REDACTED_658')
            continue
        node = node_ranges[node_index]
        if duration < _native_text_minimum_duration_us(item) or start < node['start_us'] or start + duration > node['start_us'] + node['voice_duration_us']:
            raise ProjectControlError('REDACTED_659')
        if item.get('render_mode') != 'styled_text':
            ranges_by_node.setdefault(node_index, []).append((start, start + duration))
    for ranges in ranges_by_node.values():
        ranges.sort()
        if any((right[0] < left[1] for left, right in zip(ranges, ranges[1:]))):
            raise ProjectControlError('REDACTED_660')

def _add_packaging_effect(project: Any, item: dict[str, Any], *, start_us: int, track_name: str):
    resource = item.get('effect_resource')
    if resource and resource.get('category') == 'face_effect':
        _, native_sdk = _resolve_runtime()
        metadata = next((row for row in native_sdk.VideoCharacterEffectType if row.value.resource_id == str(resource['id']) and row.value.effect_id == str(resource['effect_id'])), None)
        if metadata is None:
            raise ProjectControlError('REDACTED_661')
        project._ensure_track(native_sdk.TrackType.effect, track_name)
        effect = native_sdk.EffectSegment(metadata, native_sdk.trange(start_us, int(item['duration_us'])))
        project.script.add_segment(effect, track_name)
    else:
        effect = project.add_effect_simple(str(item['name']), start_time=start_us, duration=int(item['duration_us']), track_name=track_name)
    if effect is None:
        raise ProjectControlError(f"REDACTED_662{item['name']}")
    parameters = item.get('effect_parameters')
    if parameters is not None:
        _, native_sdk = _resolve_runtime()
        enum = native_sdk.VideoCharacterEffectType if effect.effect_inst.effect_type == 'face_effect' else native_sdk.VideoSceneEffectType
        metadata = next((row.value for row in enum if row.value.resource_id == effect.effect_inst.resource_id and row.value.effect_id == effect.effect_inst.effect_id), None)
        if metadata is None or not isinstance(parameters, list):
            raise ProjectControlError('REDACTED_663')
        selected = {}
        available = {param.name for param in metadata.params}
        for parameter in parameters:
            name = parameter.get('name') if isinstance(parameter, dict) else None
            value = parameter.get('value') if isinstance(parameter, dict) else None
            if name not in available or name in selected or isinstance(value, bool) or (not isinstance(value, (int, float))) or (not 0 <= value <= 100):
                raise ProjectControlError(f'REDACTED_664{name}')
            selected[name] = value
        effect.effect_inst.adjust_params = metadata.parse_params([selected.get(param.name) for param in metadata.params])
    if resource:
        path = Path(resource['path']).resolve()
        if not (path / 'config.json').is_file():
            raise ProjectControlError(f'REDACTED_665{path}')
        instance = effect.effect_inst
        instance.effect_id = str(resource['effect_id'])
        instance.resource_id = str(resource['id'])
        original_export = instance.export_json

        def export_bound_resource():
            value = original_export()
            value['path'] = str(path)
            return value
        instance.export_json = export_bound_resource
    _register_global_effect_material(project, effect)
    return effect

def sticker_lane_name(base: str, lane: int) -> str:
    return base if lane == 1 else f'{base}_{lane}'

def packaging_sticker_track_type(name: str) -> str | None:
    base = DEFAULT_TRACKS['stickers']
    for stem, kind in [(base, 'sticker'), *[(base + suffix, 'video') for suffix in LOCAL_STICKER_TRACK_SUFFIXES.values()]]:
        if name == stem:
            return kind
        if name.startswith(stem + '_'):
            suffix = name[len(stem) + 1:]
            if suffix.isdigit() and int(suffix) >= 2 and (name == sticker_lane_name(stem, int(suffix))):
                return kind
    return None

def local_sticker_ink_geometry(item, canvas_width, canvas_height):
    mw, mh = (float(item['media_width']), float(item['media_height']))
    if min(mw, mh, canvas_width, canvas_height) <= 0:
        raise ProjectControlError('REDACTED_666')
    boxes = []
    for preview in item.get('visual_previews', []):
        for frame in preview.get('sampled_frames', []):
            size, box = (frame.get('canvas_size_px'), frame.get('visible_bounds_px'))
            if size and box and (len(box) == 4) and (len(size) == 2) and (min(size) > 0) and (0 <= box[0] < box[2] <= size[0]) and (0 <= box[1] < box[3] <= size[1]):
                boxes.append([box[0] * mw / size[0], box[1] * mh / size[1], box[2] * mw / size[0], box[3] * mh / size[1]])
    box = [min((b[0] for b in boxes)), min((b[1] for b in boxes)), max((b[2] for b in boxes)), max((b[3] for b in boxes))] if boxes else [0.0, 0.0, mw, mh]
    fit = min(canvas_width / mw, canvas_height / mh)
    return {'fit': fit, 'visible_bounds_px': box, 'visible_width_px_at_scale_one': (box[2] - box[0]) * fit, 'visible_height_px_at_scale_one': (box[3] - box[1]) * fit, 'basis': 'cached_sampled_alpha_bounds' if boxes else 'full_resource_canvas'}

def local_sticker_width_placement(item, canvas_width, canvas_height):
    clip = dict(item.get('clip_settings', {}))
    target = item.get('visible_width_fraction')
    if target is None:
        return clip
    if type(target) not in (int, float) or not 0 < target <= 1:
        raise ProjectControlError('REDACTED_667')
    if not item.get('media_path') or item.get('motion_keyframes'):
        raise ProjectControlError('REDACTED_668')
    geometry = local_sticker_ink_geometry(item, canvas_width, canvas_height)
    theta = math.radians(float(clip.get('rotation', 0)))
    c, s = (math.cos(theta), math.sin(theta))
    w, h = (geometry['visible_width_px_at_scale_one'], geometry['visible_height_px_at_scale_one'])
    scale = target * canvas_width / (abs(c) * w + abs(s) * h)
    box, fit = (geometry['visible_bounds_px'], geometry['fit'])
    dx = ((box[0] + box[2]) / 2 - float(item['media_width']) / 2) * fit * scale
    dy = ((box[1] + box[3]) / 2 - float(item['media_height']) / 2) * fit * scale
    if clip.get('flip_horizontal'):
        dx = -dx
    clip.update(scale_x=scale, scale_y=scale, transform_x=float(clip.get('transform_x', 0)) - 2 * (c * dx - s * dy) / canvas_width, transform_y=float(clip.get('transform_y', 0)) + 2 * (s * dx + c * dy) / canvas_height)
    return clip

def _measure_sticker_frames(item):
    path = Path(item['media_path'])
    if path.suffix.lower() not in {'REDACTED_669', 'REDACTED_670', 'REDACTED_671'} or not path.is_file():
        return False
    from PIL import Image, ImageSequence
    boxes = set()
    with Image.open(path) as image:
        size = image.size
        if size != (item['media_width'], item['media_height']):
            raise ProjectControlError('REDACTED_672')
        for frame in ImageSequence.Iterator(image):
            bounds = frame.convert('RGBA').getchannel('A').getbbox()
            if bounds:
                boxes.add(bounds)
    if not boxes:
        raise ProjectControlError('REDACTED_673')
    union = [min((b[0] for b in boxes)), min((b[1] for b in boxes)), max((b[2] for b in boxes)), max((b[3] for b in boxes))]
    item['visual_previews'] = [{'kind': 'decoded_alpha_union', 'sampled_frames': [{'canvas_size_px': list(size), 'visible_bounds_px': union}]}]
    return True

def _subject_ink_bounds(span, built, width, height):
    framing = span.get('framing') or {}
    region = (framing.get('food_framing') or {}).get('region')
    dims = span.get('source_dimensions') or framing.get('source_dimensions')
    if not region or not dims or framing.get('mode') != 'smart_portrait_reframe' or span.get('picture_windows') or (span.get('coverage_mode', 'full_frame') != 'full_frame'):
        return None
    box = food_region(region, dims)
    sw, sh = (dims['width'], dims['height'])
    contain = min(width / sw, height / sh)
    native = built['clip_settings']
    if native.get('rotation') or native.get('flip_horizontal') or native.get('flip_vertical'):
        return None
    transforms = [native]
    for frame in built.get('framing_keyframes', []):
        spec = {**span.get('clip_settings', {}), **frame['clip_settings']}
        transforms.append(full_canvas_geometry(sw, sh, width, height, spec))
    xs, ys = ([], [])
    for spec in transforms:
        for edge in (0, 1):
            xs.append(spec.get('transform_x', 0) + (2 * (box['x'] + edge * box['width']) - 1) * sw * contain * spec.get('scale_x', 1) / width)
            ys.append(spec.get('transform_y', 0) + (1 - 2 * (box['y'] + edge * box['height'])) * sh * contain * spec.get('scale_y', 1) / height)
    left, right = (max(-1, min(xs)), min(1, max(xs)))
    bottom, top = (max(-1, min(ys)), min(1, max(ys)))
    if left < right and bottom < top:
        return ((left + right) / 2, (bottom + top) / 2, (right - left) / 2, (top - bottom) / 2)
    return None

def _moving_sticker_ink(item, start, width, height):
    points = item['motion_keyframes']
    if not item.get('media_path') or len(points) < 2 or points[0]['offset_us'] != 0 or (points[-1]['offset_us'] != item['duration_us']) or any((set(p['clip_settings']) != set(points[0]['clip_settings']) for p in points)) or (not _measure_sticker_frames(item)):
        return []
    geometry = local_sticker_ink_geometry(item, width, height)
    x0, y0, x1, y1 = geometry['visible_bounds_px']
    base = item.get('clip_settings', {})
    xs = [(x - item['media_width'] / 2) * geometry['fit'] for x in (x0, x1)]
    ys = [(y - item['media_height'] / 2) * geometry['fit'] for y in (y0, y1)]
    intervals = []
    for left, right in zip(points, points[1:]):
        if left['offset_us'] >= right['offset_us']:
            return []
        pair = [{**base, **p['clip_settings']} for p in (left, right)]
        rotating = pair[0].get('rotation', 0) != pair[1].get('rotation', 0)
        xx, yy = ([], [])
        for spec in pair:
            tx, ty = (spec.get('transform_x', 0), spec.get('transform_y', 0))
            angle = math.radians(spec.get('rotation', 0))
            c, s = (math.cos(angle), math.sin(angle))
            for x in xs:
                for y in ys:
                    dx = x * spec.get('scale_x', 1) * (-1 if base.get('flip_horizontal') else 1)
                    dy = y * spec.get('scale_y', 1) * (-1 if base.get('flip_vertical') else 1)
                    if rotating:
                        r = math.hypot(dx, dy)
                        xx.extend((tx - 2 * r / width, tx + 2 * r / width))
                        yy.extend((ty - 2 * r / height, ty + 2 * r / height))
                    else:
                        xx.append(tx + 2 * (c * dx - s * dy) / width)
                        yy.append(ty - 2 * (s * dx + c * dy) / height)
        intervals.append((start + left['offset_us'], start + right['offset_us'], (min(xx) + max(xx)) / 2, (min(yy) + max(yy)) / 2, (max(xx) - min(xx)) / 2, (max(yy) - min(yy)) / 2))
    return intervals

def _caption_costs(samples, start, end, x, y, hx, hy, blocked, height):
    import numpy as np
    import cv2
    if abs(x) + hx > 0.96 or hx <= 0 or (not 0 < hy < 1 / 3) or (end <= start):
        return None
    rows = 1 - (np.arange(128) + 0.5) / 64
    clear = np.ones(len(rows), dtype=bool)
    for u, v, w, h in blocked:
        if abs(x - u) < hx + w:
            clear &= np.abs(rows - v) >= hy + h + 12 / height
    valid = clear & (np.abs(rows) + hy + 12 / height <= 1 / 3)
    if not valid.any():
        valid = clear & (rows > 0) & (rows + hy <= 0.8)
        if not valid.any():
            return None
    seen = [(min(end, b) - max(start, a), frame) for a, b, frame in samples if a < end and start < b]
    if not seen:
        return None
    durations, maps = zip(*seen)
    mean = np.average(np.asarray(maps, dtype=float), weights=durations, axis=0) / 255
    field = cv2.resize(mean, (72, 128))
    edges = np.linspace(-1, 1, 73)
    weights = np.maximum(0, np.minimum(edges[1:], x + hx) - np.maximum(edges[:-1], x - hx))
    band = np.average(field, axis=1, weights=weights)
    integral = np.r_[0, np.cumsum(band)]

    def area(pos):
        return np.interp(64 * (1 - pos), np.arange(129), integral)
    risk = (area(rows - hy) - area(rows + hy)) / (128 * hy)
    return np.where(valid, (risk + 0.035 * np.abs(rows - y)) * sum(durations) / 1000000.0, np.inf)

def _caption_path(costs, connected):
    import numpy as np
    if not costs:
        return []
    score = costs[0]
    parents = []
    for current, inside in zip(costs[1:], connected):
        best = score.copy()
        origin = np.arange(len(best))
        for step in (1, -1):
            for j in range(1, len(best)) if step == 1 else range(len(best) - 2, -1, -1):
                value = best[j - step] + 0.35 / 64
                if value < best[j]:
                    best[j], origin[j] = (value, origin[j - step])
        toll = 0.16 if inside else 0.035
        keep = score <= best + toll
        parents.append(np.where(keep, np.arange(len(best)), origin))
        score = current + np.where(keep, score, best + toll)
    j = int(np.argmin(score))
    path = [j]
    for parent in reversed(parents):
        j = int(parent[j])
        path.append(j)
    return [1 - (j + 0.5) / 64 for j in reversed(path)]

def _caption_at_cut(start, end, x, y, hx, hy, height, faces, reserved, focus):
    outgoing = {s['end_us'] for s in faces if s['start_us'] < end and start < s['end_us']}
    incoming = {s['start_us'] for s in faces if s['start_us'] < end and start < s['end_us']}
    cuts = [t for t in incoming & outgoing if start + 250000 <= t <= end - 250000]
    if len(cuts) != 1:
        return
    cut = cuts[0]
    costs = []
    for lo, hi in ((start, cut), (cut, end)):
        blocked = [s['sampled_bounds'] for s in faces if s['start_us'] < hi and lo < s['end_us']]
        blocked.extend((r[2:] for r in reserved if r[0] < hi and lo < r[1]))
        cost = _caption_costs(focus, lo, hi, x, y, hx, hy, blocked, height)
        if cost is None:
            return
        costs.append(cost)
    before, after = _caption_path(costs, [True])
    return (cut, before, after)

def _place_caption(seg, change, draft_module):
    seg.clip_settings = copy.deepcopy(seg.clip_settings)
    seg.clip_settings.transform_y = change['after'][1]
    seg.clip_settings.scale_x *= change['scale']
    seg.clip_settings.scale_y *= change['scale']
    if 'cut_offset_us' in change:
        offset = change['cut_offset_us']
        for t, pos in ((offset - 1, change['after'][1]), (offset, change['after_cut_y'])):
            seg.add_keyframe(draft_module.KeyframeProperty.position_y, t, pos)

def fit_joint_native_ink(packaging, node_ranges, width, height, *, caption_cards=(), visual_program=None, built_visuals=None, face_samples=None, focus_samples=()):
    result = copy.deepcopy(packaging)
    titles = result.get('performance', {}).get('titles', ())
    texts = [x for x in result.get('native_templates', {}).get('items', []) if x.get('render_mode') == 'styled_text' and not _is_spoken_layer(x) and not _superseded_by_spoken_line(x, result)]
    runs = _native_styled_text_runs(texts, node_ranges, titles)
    items = [(run['item'], run['start_us'], run['duration_us'], 'text') for run in runs]
    items.extend(((x, _relative_time(x, node_ranges), x['duration_us'], 'sticker') for x in result.get('stickers', [])))
    occupied, changes, review = ([], [], [])
    subjects = []

    def active(start, end):
        return any((lo < end and start < lo + duration for _, lo, duration, _ in items)) or any((lo < end and start < hi for lo, hi, _, spec in caption_cards if spec.get('auto_clear_subjects')))
    for span in (visual_program or {}).get('spans', []):
        sid = span['visual_span_id']
        built = (built_visuals or {}).get(sid)
        if not built:
            continue
        start, end = (built['timeline_start_us'], built['timeline_end_us'])
        if not active(start, end):
            continue
        key = dict(kind='subject', visual_span_id=sid, start_us=start, end_us=end)
        detected = False
        if not span.get('picture_windows'):
            for sample in (face_samples or {}).get(sid, []):
                lo, hi = (max(start, sample['start_us']), min(end, sample['end_us']))
                if lo >= hi or not active(lo, hi):
                    continue
                x, y, w, h = sample['REDACTED_674']
                face = ((2 * x + w) / width - 1, 1 - (2 * y + h) / height, w / width, h / height)
                subjects.append(dict(key, kind='face', start_us=lo, end_us=hi, source_us=sample['source_us'], sampled_bounds=list(face)))
                occupied.append((lo, hi, *face))
                detected = True
        bounds = _subject_ink_bounds(span, built, width, height)
        if bounds is None:
            if not detected:
                review.append(dict(key, reason='subject_extent_unknown'))
            continue
        subjects.append(dict(key, sampled_bounds=list(bounds)))
        occupied.append((start, end, *bounds))
    reserved = []
    for item, t, duration, kind in items:
        if focus_samples and kind == 'text' and item.get('font_resource'):
            extent = []
            position = fit_native_font_placement(item, width, height, measured_half=extent)
            reserved.append((t, t + duration, position.get('transform_x', 0), position.get('transform_y', 0), *extent))
    first_caption = len(occupied)
    pending = []

    def settle():
        if not pending:
            return
        import numpy as np
        for edge, step in ((pending[0], -1), (pending[-1], 1)):
            slot, key, _, cost = edge
            adjacent = slot + step
            if 0 <= adjacent < len(occupied) and adjacent >= first_caption:
                a, b, _, pos, _, _ = occupied[adjacent]
                gap = key['start_us'] - b if step < 0 else a - key['end_us']
                if 0 <= gap < 250000:
                    cost += 0.35 * np.abs(1 - (np.arange(128) + 0.5) / 64 - pos)
        stops = tuple('REDACTED_675')
        connected = [not caption_cards[row[1]['index']][2].rstrip().endswith(stops) for row in pending[:-1]]
        for (slot, key, scale, _), target in zip(pending, _caption_path([v[3] for v in pending], connected)):
            start, end, x, y, hx, hy = occupied[slot]
            if abs(y - target) > 1e-07 or scale < 1:
                changes.append(dict(key, before=[x, y], after=[x, target], scale=scale))
                occupied[slot] = (start, end, x, target, hx * scale, hy * scale)
        pending.clear()
    for index, (start, end, text, spec) in enumerate(caption_cards):
        if not spec.get('auto_clear_subjects') and (not active(start, end)):
            continue
        key = dict(kind='ordinary_caption', index=index, start_us=start, end_us=end)
        if not spec.get('font_resource') or not text.strip():
            review.append(dict(key, reason='caption_font_unknown'))
            continue
        style = spec.get('style', {})
        half = []
        clip = fit_native_font_placement({**spec, 'text': text, 'clip_settings': spec.get('clip_settings', {}), 'font_size': style.get('size', 10.8), 'text_style': style}, width, height, measured_half=half, fixed_ink=True)
        x, y = (float(clip.get('transform_x', 0)), float(clip.get('transform_y', 0)))
        hx, hy = half
        focus = spec.get('emphasis_range') or {}
        if focus and spec.get('auto_clear_subjects'):
            extra = max(0.0, focus.get('scale', 1) - 1)
            hy *= 1 + extra
            hx *= 1 + extra * (focus['end'] - focus['start']) / max(1, len(text))
        moving = any((spec.get(k) for k in ('intro_animation', 'text_animations', 'anim_in', 'anim_out', 'motion_keyframes', 'animation_resource', 'text_layout')))
        if moving:
            review.append(dict(key, reason='caption_motion_extent_unknown'))
        elif spec.get('auto_clear_subjects') and (not spec.get('allow_overlap')) and (not spec.get('intentional_overlap')) and (not spec.get('position_locked')) and (not clip.get('rotation')) and (not style.get('vertical')):
            obstacles = [s['sampled_bounds'] for s in subjects if s['kind'] == 'face' and s['start_us'] < end and (start < s['end_us'])]
            obstacles.extend((v[2:] for v in reserved if start < v[1] and end > v[0]))
            width_fit = min(1.0, (0.95 - abs(x)) / max(hx, 1e-06))
            em = style.get('size', 10.8) * abs(clip.get('scale_y', 1.0))
            scale = width_fit if width_fit >= 0.88 or em * width_fit >= 10.8 else 1.0
            cost = _caption_costs(focus_samples, start, end, x, y, hx * scale, hy * scale, obstacles, height)
            if cost is None:
                cut_fit = _caption_at_cut(start, end, x, y, hx * scale, hy * scale, height, [s for s in subjects if s['kind'] == 'face'], reserved, focus_samples)
                if cut_fit:
                    cut, first, last = cut_fit
                    occupied.append((start, cut, x, first, hx * scale, hy * scale))
                    settle()
                    occupied.append((cut, end, x, last, hx * scale, hy * scale))
                    changes.append(dict(key, before=[x, y], after=[x, first], scale=scale, cut_offset_us=cut - start, after_cut_y=last))
                    continue
                review.append(dict(key, reason='no_clear_caption_band'))
            else:
                if pending:
                    last = pending[-1][1]
                    if index != last['index'] + 1 or not 0 <= start - last['end_us'] < 250000:
                        settle()
                pending.append((len(occupied), key, scale, cost))
        occupied.append((start, end, x, y, hx, hy))
    settle()
    motion_bounds = []
    for index, (item, start, duration, kind) in enumerate(items):
        if kind != 'sticker' or not item.get('motion_keyframes') or any((item.get(k) for k in ('allow_overlap', 'intentional_overlap', 'intro_animation', 'text_animations', 'animation_resource'))):
            continue
        for lo, hi, x, y, hx, hy in _moving_sticker_ink(item, start, width, height):
            key = dict(kind=kind, index=index, start_us=lo, end_us=hi)
            motion_bounds.append(dict(key, bounds=[x, y, hx, hy]))
            if abs(x) + hx > 1 or abs(y) + hy > 1 or any((a < hi and lo < b and (abs(u - x) < du + hx) and (abs(v - y) < dv + hy) for a, b, u, v, du, dv in occupied)):
                review.append(dict(key, reason='motion_path_needs_preview'))
            occupied.append((lo, hi, x, y, hx, hy))
    for index, (item, start, duration, kind) in enumerate(items):
        end = start + duration
        key = 'REDACTED'
        if kind == 'sticker' and any((m['index'] == index for m in motion_bounds)):
            continue
        if any((item.get(k) for k in ('allow_overlap', 'intentional_overlap', 'motion_keyframes', 'intro_animation', 'text_animations', 'animation_resource', 'text_background', 'text_layout'))):
            review.append(dict(key, reason='authored_layer_or_dynamic_geometry'))
            continue
        if kind == 'text':
            if not item.get('font_resource'):
                review.append(dict(key, reason='native_effect_bounds_unknown'))
                continue
            half = []
            clip = fit_native_font_placement(item, width, height, measured_half=half)
            hx, hy = half
            if item.get('title_demo'):
                d = item['title_demo']
                growth = max(1.025, float(d['crest'])) * max(1.0, float(d['ratio']))
                hx *= growth
                hy *= growth
        else:
            if not item.get('media_path') or not item.get('visible_width_fraction'):
                review.append(dict(key, reason='sticker_center_unknown'))
                continue
            if not _measure_sticker_frames(item) and item.get('frame_count', 1) > 1:
                review.append(dict(key, reason='animation_extent_unknown'))
                continue
            geom = local_sticker_ink_geometry(item, width, height)
            if geom['basis'] != 'cached_sampled_alpha_bounds':
                review.append(dict(key, reason='alpha_unknown'))
                continue
            clip = dict(item.get('clip_settings', {}))
            theta = math.radians(float(clip.get('rotation', 0)))
            a, b = (abs(math.cos(theta)), abs(math.sin(theta)))
            w, h = (geom['visible_width_px_at_scale_one'], geom['visible_height_px_at_scale_one'])
            hx = float(item['visible_width_fraction'])
            hy = hx * width / height * (b * w + a * h) / (a * w + b * h)
        x0, y0 = (float(clip.get(k, 0)) for k in ('transform_x', 'transform_y'))
        others = [v[2:] for v in occupied if start < v[1] and end > v[0]]

        def feasible(x, y, w, h):
            if kind == 'text' and item.get('title_demo') and (y - h < 0.01):
                return False
            if packaging.get('sentence_accents', {}).get('expression_model'):
                if kind == 'text' and (not item.get('title_demo')) and (y - h < 0.01 or y + h > 1 / 3):
                    return False
                if kind == 'sticker' and y - h < 1 / 3:
                    return False
            return abs(x) + w <= 0.92000001 and abs(y) + h <= 0.92000001 and all((abs(x - u) >= w + du or abs(y - v) >= h + dv for u, v, du, dv in others))
        prefer_middle = kind == 'text' and bool(item.get('title_demo'))
        if feasible(x0, y0, hx, hy) and (not prefer_middle or y0 + hy <= 1 / 3):
            occupied.append((start, end, x0, y0, hx, hy))
            continue
        best = None
        for scale in (1.0, 0.96, 0.92, 0.88):
            w, h = (hx * scale, hy * scale)
            xs, ys = ({x0, w - 0.92, 0.92 - w}, {y0, h - 0.92, 0.92 - h})
            if kind == 'text' and item.get('title_demo'):
                ys.update((0.011 + h, 1 / 3 - h - 0.001, 0.17))
            for u, v, du, dv in others:
                for sign in (-1, 1):
                    xs.add(u + sign * (du + w + 8 / width))
                    ys.add(v + sign * (dv + h + 8 / height))
            best = min(((((x - x0) * width) ** 2 + ((y - y0) * height) ** 2 + (height ** 2 if prefer_middle and y + h > 1 / 3 else 0), x, y) for x in xs for y in ys if feasible(x, y, w, h)), default=None)
            if best is not None:
                break
        if best is None:
            review.append(dict(key, reason='no_safe_local_position'))
            occupied.append((start, end, x0, y0, hx, hy))
            continue
        _, x, y = best
        clip.update(transform_x=x, transform_y=y)
        if scale != 1.0:
            if item.get('visible_width_fraction') is not None:
                item['visible_width_fraction'] *= scale
            else:
                for axis in ('scale_x', 'scale_y'):
                    clip[axis] = clip.get(axis, 1.0) * scale
        item['clip_settings'] = clip
        if kind == 'text':
            for continuation in runs[index].get('continuations', []):
                continuation['clip_settings'] = dict(clip)
                if 'visible_width_fraction' in item:
                    continuation['visible_width_fraction'] = item['visible_width_fraction']
        occupied.append((start, end, x, y, w, h))
        changes.append(dict(key, before=[x0, y0], after=[x, y], scale=scale))
    return (result, {'changes': changes, 'local_review': review, 'subjects': subjects, 'motion_bounds': motion_bounds})

def _add_packaging_sticker(project: Any, draft_module: Any, item: dict[str, Any], *, start_us: int, track_name: str):
    clip_settings = item.get('clip_settings')
    if item.get('visible_width_fraction') is not None:
        clip_settings = local_sticker_width_placement(item, project.script.width, project.script.height)
    options = {'clip_settings': draft_module.ClipSettings(**clip_settings)} if isinstance(clip_settings, dict) else {}
    local_animation = bool(item.get('media_path'))
    if local_animation:
        material = draft_module.VideoMaterial(item['media_path'])
        static_image = item.get('media_kind') == 'static_image'
        if static_image and material.material_type != 'photo':
            raise ProjectControlError('REDACTED_676')
        material.duration = int(item['duration_us'] if static_image else item['media_duration_us'])
        material.width, material.height = (int(item['media_width']), int(item['media_height']))
        source_start = item.get('source_start_us', 0)
        if type(source_start) is not int or source_start < 0:
            raise ProjectControlError('REDACTED_677')
        if static_image and source_start:
            raise ProjectControlError('REDACTED_678')
        if source_start + int(item['duration_us']) > material.duration:
            raise ProjectControlError('REDACTED_679')
        sticker = draft_module.VideoSegment(material, draft_module.trange(start_us, int(item['duration_us'])), source_timerange=draft_module.trange(source_start, int(item['duration_us'])), volume=0, **options)
        track_name += LOCAL_STICKER_TRACK_SUFFIXES['static_image' if static_image else 'animated']
    else:
        sticker = draft_module.StickerSegment(str(item['resource_id']), draft_module.trange(start_us, int(item['duration_us'])), **options)
    properties = {'transform_x': 'position_x', 'transform_y': 'position_y', 'scale_x': 'scale_x', 'scale_y': 'scale_y', 'rotation': 'rotation'}
    for point in item.get('motion_keyframes', []):
        offset = int(point['offset_us'])
        if not 0 <= offset <= int(item['duration_us']):
            raise ProjectControlError('REDACTED_680')
        for field, value in point['clip_settings'].items():
            sticker.add_keyframe(getattr(draft_module.KeyframeProperty, properties[field]), offset, float(value))
    if item.get('resource_path'):
        root = Path(item['resource_path']).resolve()
        if not (root / 'config.json').is_file():
            raise ProjectControlError(f'REDACTED_681{root}')
        original_export = sticker.export_material

        def export_bound_resource():
            value = original_export()
            value.update(path=str(root), name=str(item.get('name', '')))
            return value
        sticker.export_material = export_bound_resource
    base_track, lane = (track_name, 1)
    while track_name in project.script.tracks and any((segment.start < sticker.end and sticker.start < segment.end for segment in project.script.tracks[track_name].segments)):
        lane += 1
        track_name = sticker_lane_name(base_track, lane)
    project._ensure_track(draft_module.TrackType.video if local_animation else draft_module.TrackType.sticker, track_name)
    project.script.add_segment(sticker, track_name)
    project.script.tracks[track_name].render_index = 3
    sticker.render_index = 3
    return sticker

def _register_global_effect_material(project: Any, effect: Any) -> None:
    effect_inst = getattr(effect, 'effect_inst', None)
    materials = getattr(getattr(project, 'script', None), 'materials', None)
    video_effects = getattr(materials, 'video_effects', None)
    if effect_inst is None:
        return
    if video_effects is None or not hasattr(video_effects, 'append'):
        raise ProjectControlError('REDACTED_682')
    if effect_inst not in video_effects:
        video_effects.append(effect_inst)

def _native_picture_window_settings(source_crop, canvas_box, *, source_width, source_height, project_width, project_height, pixels_per_source_pixel=None):
    _privacy_crop_settings(source_crop)
    _privacy_crop_settings(canvas_box)
    dimensions = (source_width, source_height, project_width, project_height)
    if any((not math.isfinite(float(v)) or v <= 0 for v in dimensions)):
        raise ProjectControlError('REDACTED_683')
    crop_width = source_width * source_crop['width']
    crop_height = source_height * source_crop['height']
    fit = min(project_width * canvas_box['width'] / crop_width, project_height * canvas_box['height'] / crop_height)
    pixel_scale = fit if pixels_per_source_pixel is None else pixels_per_source_pixel
    if not math.isfinite(pixel_scale) or not 0 < pixel_scale <= fit + 1e-09:
        raise ProjectControlError('REDACTED_684')
    native_fit = min(project_width / crop_width, project_height / crop_height)
    scale = pixel_scale / native_fit
    return ({'scale_x': scale, 'scale_y': scale, 'transform_x': 2 * (canvas_box['x'] + canvas_box['width'] / 2 - 0.5), 'transform_y': 2 * (0.5 - canvas_box['y'] - canvas_box['height'] / 2)}, pixel_scale)

def _add_native_picture_windows(project, draft_module, visual_program, *, built_visuals, project_width, project_height, execution_assets_dir):
    from scripts.aheng_action_retime import extract_native_freeze, apply_native_curve, fit_curve_duration
    actual = {s.segment_id: s for t in project.script.tracks.values() for s in t.segments}
    written = []
    for span in visual_program.get('spans', []):
        windows = span.get('picture_windows', [])
        if not windows:
            continue
        built = built_visuals[span['visual_span_id']]
        parent = actual[built['segment_id']]
        path = built['display_path']
        width, height = parent.material_size
        if _video_rotation_degrees(Path(path)) % 180:
            width, height = (height, width)
        fits = [_native_picture_window_settings(w['source_crop'], w['canvas_box'], source_width=width, source_height=height, project_width=project_width, project_height=project_height)[1] for w in windows]
        common_scale = min(fits)
        for index, window in enumerate(windows):
            settings, _ = _native_picture_window_settings(window['source_crop'], window['canvas_box'], source_width=width, source_height=height, project_width=project_width, project_height=project_height, pixels_per_source_pixel=common_scale)
            target = copy.deepcopy(parent.target_timerange)
            selected = copy.deepcopy(parent.source_timerange)
            playback_rate = float(parent.speed.speed)
            panel_path = path
            freeze = window.get('freeze_frame')
            if freeze is not None:
                panel_path, _ = extract_native_freeze(span['source_path'], freeze, execution_assets_dir / 'REDACTED_685')
                selected = draft_module.trange(0, target.duration)
                playback_rate = 1.0
            material = draft_module.VideoMaterial(str(panel_path), crop_settings=draft_module.CropSettings(**_privacy_crop_settings(window['source_crop'])))
            panel = draft_module.VideoSegment(material, target, source_timerange=selected, speed=playback_rate, volume=0.0, clip_settings=draft_module.ClipSettings(**settings))
            panel.target_timerange = copy.deepcopy(parent.target_timerange)
            panel.source_timerange = selected
            panel.render_index = 2
            if span.get('color_grade'):
                _apply_native_color_adjustments(panel, span['color_grade'], draft_module, speed_curve=None if freeze else span.get('speed_curve'))
            track_name = f'{PICTURE_WINDOW_TRACK_PREFIX}{index + 1:02d}'
            project._ensure_track(draft_module.TrackType.video, track_name)
            project.script.tracks[track_name].render_index = 2
            project.script.add_segment(panel, track_name)
            if span.get('speed_curve') and freeze is None:
                apply_native_curve(project, panel, fit_curve_duration(span['speed_curve'], panel.source_timerange.duration, panel.target_timerange.duration))
            written.append({'visual_span_id': span['visual_span_id'], 'segment_id': panel.segment_id, 'track_name': track_name, 'source_crop': copy.deepcopy(window['source_crop']), 'canvas_box': copy.deepcopy(window['canvas_box']), 'clip_settings': settings, 'pixel_scale': common_scale, 'timeline_start_us': target.start, 'timeline_end_us': target.start + target.duration, 'freeze_frame': copy.deepcopy(freeze)})
    return written

def _privacy_crop_settings(region: dict[str, Any]) -> dict[str, float]:
    x = float(region['x'])
    y = float(region['y'])
    width = float(region['width'])
    height = float(region['height'])
    if not (0.0 <= x < 1.0 and 0.0 <= y < 1.0 and (width > 0) and (height > 0)):
        raise ProjectControlError('REDACTED_686')
    if x + width > 1.0 or y + height > 1.0:
        raise ProjectControlError('REDACTED_687')
    return {'upper_left_x': x, 'upper_left_y': y, 'upper_right_x': x + width, 'upper_right_y': y, 'lower_left_x': x, 'lower_left_y': y + height, 'lower_right_x': x + width, 'lower_right_y': y + height}

def _privacy_overlay_clip_settings(region: dict[str, Any], base_settings: dict[str, Any] | None, *, source_width: float, source_height: float, project_width: int, project_height: int) -> dict[str, Any]:
    _privacy_crop_settings(region)
    dimensions = (source_width, source_height, project_width, project_height)
    if any((not math.isfinite(value) or value <= 0 for value in dimensions)):
        raise ProjectControlError('REDACTED_688')
    settings = base_settings or {}
    x, y, width, height = (float(region[key]) for key in ('x', 'y', 'width', 'height'))
    scale_x = float(settings.get('scale_x', 1.0))
    scale_y = float(settings.get('scale_y', 1.0))
    source_fit = min(project_width / source_width, project_height / source_height)
    crop_fit = min(project_width / (source_width * width), project_height / (source_height * height))
    relative_fit = source_fit / crop_fit
    flip_horizontal = bool(settings.get('flip_horizontal', False))
    flip_vertical = bool(settings.get('flip_vertical', False))
    offset_x = (x + width / 2 - 0.5) * source_width * source_fit * scale_x
    offset_y = (0.5 - y - height / 2) * source_height * source_fit * scale_y
    if flip_horizontal:
        offset_x = -offset_x
    if flip_vertical:
        offset_y = -offset_y
    rotation = float(settings.get('rotation', 0.0))
    radians = math.radians(rotation)
    rotated_x = offset_x * math.cos(radians) + offset_y * math.sin(radians)
    rotated_y = -offset_x * math.sin(radians) + offset_y * math.cos(radians)
    return {'alpha': float(settings.get('alpha', 1.0)), 'flip_horizontal': flip_horizontal, 'flip_vertical': flip_vertical, 'rotation': rotation, 'scale_x': scale_x * relative_fit, 'scale_y': scale_y * relative_fit, 'transform_x': float(settings.get('transform_x', 0.0)) + 2 * rotated_x / project_width, 'transform_y': float(settings.get('transform_y', 0.0)) + 2 * rotated_y / project_height}

def _realized_privacy_visuals(project, built_visuals, frame_receipt):
    serialized = json.loads(project.script.dumps())
    native = {row['id']: row for track in serialized['tracks'] for row in track['segments']}
    sdk = {segment.segment_id: segment for track in project.script.tracks.values() for segment in track.segments}
    receipts = {row['segment_id']: row for row in frame_receipt['segments']}
    result = copy.deepcopy(built_visuals)
    for built in result.values():
        identifier = built['segment_id']
        parent, segment, receipt = (native[identifier], sdk[identifier], receipts[identifier])
        selected = receipt.get('selected_source', receipt['authored_source'])
        built['native_parent'] = parent
        built['selected_source_start_us'] = int(built['source_start_us']) + int(selected['start']) - int(built['display_source_start_us'])
        built['selected_source_end_us'] = built['selected_source_start_us'] + int(selected['duration'])
        built['display_path'] = str(segment.material_instance.path)
        built['playback_rate'] = float(parent.get('speed', 1))
    return result

def _privacy_parent_settings_at_frame(built, start_us):
    parent = built['native_parent']
    target, source = (parent['target_timerange'], parent['source_timerange'])
    at = source['start'] + round((start_us - target['start']) * source['duration'] / target['duration'])
    settings = copy.deepcopy(built.get('clip_settings') or {})
    properties = {'REDACTED_604': 'scale_x', 'REDACTED_605': 'scale_y', 'REDACTED_606': 'transform_x', 'REDACTED_607': 'transform_y', 'UNIFORM_SCALE': 'scale_x'}
    for group in parent.get('common_keyframes', []):
        key = properties.get(group.get('property_type'))
        points = group.get('keyframe_list', [])
        if key is None or not points:
            continue
        left = next((point for point in reversed(points) if point['time_offset'] <= at), points[0])
        right = next((point for point in points if point['time_offset'] >= at), points[-1])
        value = float(left['values'][0])
        if right['time_offset'] > left['time_offset']:
            weight = (at - left['time_offset']) / (right['time_offset'] - left['time_offset'])
            value += (float(right['values'][0]) - value) * weight
        settings[key] = value
        if group.get('property_type') == 'UNIFORM_SCALE':
            settings['scale_y'] = value
    return settings

def _privacy_effects_on_native_frames(effects: list[dict[str, Any]], built_visuals: dict[str, dict[str, Any]], fps: float) -> list[dict[str, Any]]:
    from .reiyo_frame_clock import FrameClock
    frame_clock = FrameClock(fps)
    cells = {}
    for item in effects:
        span_id = str(item['visual_span_id'])
        if span_id not in built_visuals:
            raise ProjectControlError(f'REDACTED_689{span_id}')
        mapping = built_visuals[span_id]['source_timeline_mapping']
        slice_source_timeline_mapping(mapping, int(item['timeline_start_us']), int(item['timeline_end_us']))
        parent = built_visuals[span_id].get('native_parent')
        if parent is not None:
            from fractions import Fraction
            built = built_visuals[span_id]
            observed = slice_source_timeline_mapping(mapping, int(item['timeline_start_us']), int(item['timeline_end_us']))
            source_start, source_end = (built['selected_source_start_us'], built['selected_source_end_us'])
            left, right = (max(source_start, observed['source_start_us']), min(source_end, observed['source_end_us']))
            if left >= right:
                continue
            target = parent['target_timerange']
            rate = Fraction(str(built['playback_rate']))
            begin = target['start'] + Fraction(left - source_start, 1) / rate
            finish = target['start'] + target['duration'] if right == source_end else target['start'] + Fraction(right - source_start, 1) / rate
            first = max(frame_clock.index(target['start']), math.floor(begin / frame_clock.frame_us))
            last = min(frame_clock.index(target['start'] + target['duration']), math.ceil(finish / frame_clock.frame_us))
        else:
            parent_frame = round(mapping['timeline_start_us'] * fps / 1000000)
            offset = frame_clock.time(parent_frame) - mapping['timeline_start_us']
            first = max(parent_frame, math.floor((item['timeline_start_us'] + offset) * fps / 1000000))
            last = min(round(mapping['timeline_end_us'] * fps / 1000000), math.ceil((item['timeline_end_us'] + offset) * fps / 1000000))
        for frame in range(first, last):
            cells.setdefault((span_id, frame), []).append(item)
    frame_rows = []
    for (span_id, frame), rows in sorted(cells.items(), key=lambda pair: pair[0][1]):
        merged = []
        for item in rows:
            region = copy.deepcopy(item['region'])
            _privacy_crop_settings(region)
            ids = [str(item.get('privacy_effect_id', ''))]
            for other in list(merged):
                r = other['region']
                left, top = (min(region['x'], r['x']), min(region['y'], r['y']))
                right = max(region['x'] + region['width'], r['x'] + r['width'])
                bottom = max(region['y'] + region['height'], r['y'] + r['height'])
                if max(region['x'], r['x']) <= min(region['x'] + region['width'], r['x'] + r['width']) and max(region['y'], r['y']) <= min(region['y'] + region['height'], r['y'] + r['height']):
                    region.update(x=left, y=top, width=right - left, height=bottom - top)
                    ids.extend(other['observed_privacy_effect_ids'])
                    merged.remove(other)
            merged.append({**item, 'region': region, 'observed_privacy_effect_ids': sorted(set(ids)), 'timeline_start_us': frame_clock.time(frame), 'timeline_end_us': frame_clock.time(frame + 1)})
        frame_rows.extend(merged)

    def union_region(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
        x = min(float(left['x']), float(right['x']))
        y = min(float(left['y']), float(right['y']))
        edge_x = max(float(left['x']) + float(left['width']), float(right['x']) + float(right['width']))
        edge_y = max(float(left['y']) + float(left['height']), float(right['y']) + float(right['height']))
        return {'label': str(left.get('label') or right.get('label') or ''), 'x': x, 'y': y, 'width': edge_x - x, 'height': edge_y - y}
    max_union_width = 0.55
    max_union_height = 0.2
    max_union_area = 0.06
    max_frame_center_shift = 0.08
    coalesced: list[dict[str, Any]] = []
    for item in sorted(frame_rows, key=lambda row: (str(row.get('visual_span_id', '')), int(row['timeline_start_us']), str(row.get('region', {}).get('label', '')), float(row.get('region', {}).get('x', 0.0)))):
        region = item['region']
        label = str(region.get('label', ''))
        center = (float(region['x']) + float(region['width']) / 2, float(region['y']) + float(region['height']) / 2)
        candidates: list[tuple[float, dict[str, Any], dict[str, Any]]] = []
        for previous in coalesced:
            if str(previous.get('visual_span_id', '')) != str(item.get('visual_span_id', '')) or int(previous['timeline_end_us']) != int(item['timeline_start_us']) or str(previous['region'].get('label', '')) != label:
                continue
            last_region = previous['last_observed_region']
            last_center = (float(last_region['x']) + float(last_region['width']) / 2, float(last_region['y']) + float(last_region['height']) / 2)
            center_shift = math.dist(center, last_center)
            combined = union_region(previous['region'], region)
            if center_shift <= max_frame_center_shift and combined['width'] <= max_union_width and (combined['height'] <= max_union_height) and (combined['width'] * combined['height'] <= max_union_area):
                candidates.append((center_shift, previous, combined))
        if not candidates:
            coalesced.append({**item, 'last_observed_region': copy.deepcopy(region), 'coalesced_native_frames': 1})
            continue
        _, previous, combined = min(candidates, key=lambda row: row[0])
        previous['timeline_end_us'] = int(item['timeline_end_us'])
        previous['source_end_us'] = int(item.get('source_end_us', previous['source_end_us']))
        previous['region'] = combined
        previous['last_observed_region'] = copy.deepcopy(region)
        previous['observed_privacy_effect_ids'] = sorted(set(previous['observed_privacy_effect_ids']) | set(item['observed_privacy_effect_ids']))
        previous['coalesced_native_frames'] += 1
    for item in coalesced:
        item.pop('last_observed_region', None)
    return sorted(coalesced, key=lambda row: int(row['timeline_start_us']))

def _add_native_privacy_effects(project: Any, draft_module: Any, visual_program: dict[str, Any], *, track_name: str, built_visuals: dict[str, dict[str, Any]], project_width: int, project_height: int) -> list[dict[str, Any]]:
    effect_type = getattr(draft_module.VideoSceneEffectType, 'REDACTED_690', None)
    if effect_type is None:
        raise ProjectControlError('REDACTED_691')
    from .reiyo_frame_clock import FrameClock
    frame_clock = FrameClock(float(project.script.fps))
    written: list[dict[str, Any]] = []
    effects = [_require_object(raw, 'REDACTED_692') for raw in _require_list(visual_program.get('privacy_effects', []), 'visual_program.privacy_effects')]
    effects = _privacy_effects_on_native_frames(effects, built_visuals, float(project.script.fps))
    track_ends: list[int] = []
    for item in sorted(effects, key=lambda row: int(row['timeline_start_us'])):
        start = int(item['timeline_start_us'])
        duration = int(item['timeline_end_us']) - start
        if duration <= 0:
            raise ProjectControlError('REDACTED_693')
        visual_span_id = str(item.get('visual_span_id', ''))
        built = built_visuals.get(visual_span_id)
        if built is None:
            raise ProjectControlError(f'REDACTED_689{visual_span_id}')
        region = _require_object(item.get('region'), 'REDACTED_694')
        _privacy_crop_settings(region)
        source_rect = built.get('REDACTED_695')
        if source_rect is not None:
            region = {**region, 'x': source_rect['x'] + region['x'] * source_rect['width'], 'y': source_rect['y'] + region['y'] * source_rect['height'], 'width': region['width'] * source_rect['width'], 'height': region['height'] * source_rect['height']}
        crop_settings = _privacy_crop_settings(region)
        strength = NATIVE_PRIVACY_MOSAIC_STRENGTH
        playback_rate = float(built['playback_rate'])
        mapping = built['source_timeline_mapping']
        fps = float(project.script.fps)
        parent = built.get('native_parent')
        if parent is not None:
            from fractions import Fraction
            target, selected = (parent['target_timerange'], parent['source_timerange'])
            rate = Fraction(str(playback_rate))
            left = math.floor((start - target['start']) * rate)
            right = math.ceil((start + duration - target['start']) * rate)
            source_duration = min(selected['duration'], right) - min(selected['duration'] - 1, left)
            display_source_start = selected['start'] + min(selected['duration'] - 1, left)
            source_origin, source_limit = (built['selected_source_start_us'], built['selected_source_end_us'])
            source_slice = {'source_start_us': min(source_limit - 1, source_origin + left), 'source_end_us': min(source_limit, source_origin + right)}
            parent_settings = _privacy_parent_settings_at_frame(built, start)
        else:
            parent_frame = round(mapping['timeline_start_us'] * fps / 1000000)
            offset = frame_clock.time(parent_frame) - mapping['timeline_start_us']
            source_slice = slice_source_timeline_mapping(mapping, max(start - offset, mapping['timeline_start_us']), min(start + duration - offset, mapping['timeline_end_us']))
            source_offset = int(source_slice['source_start_us']) - int(built['source_start_us'])
            source_duration = int(source_slice['source_end_us']) - int(source_slice['source_start_us'])
            display_source_start = int(built['display_source_start_us']) + source_offset
            parent_settings = built.get('clip_settings') if isinstance(built.get('clip_settings'), dict) else None
        crop_material = draft_module.VideoMaterial(str(built['display_path']), crop_settings=draft_module.CropSettings(**crop_settings))
        source_width, source_height = (crop_material.width, crop_material.height)
        if _video_rotation_degrees(Path(built['display_path'])) % 180:
            source_width, source_height = (source_height, source_width)
        overlay_clip_settings = _privacy_overlay_clip_settings(region, parent_settings, source_width=source_width, source_height=source_height, project_width=project_width, project_height=project_height)
        overlay = draft_module.VideoSegment(crop_material, draft_module.trange(start, duration), source_timerange=draft_module.trange(display_source_start, source_duration), speed=playback_rate, volume=0.0, clip_settings=draft_module.ClipSettings(**overlay_clip_settings))
        overlay.target_timerange.duration = duration
        overlay.render_index = 2
        overlay.add_effect(effect_type, [strength * 100])
        track_index = next((index for index, end in enumerate(track_ends) if end <= start), len(track_ends))
        if track_index == len(track_ends):
            track_ends.append(start + duration)
        else:
            track_ends[track_index] = start + duration
        privacy_track = f'{track_name}_{track_index + 1:02d}'
        project._ensure_track(draft_module.TrackType.video, privacy_track)
        project.script.tracks[privacy_track].render_index = 2
        project.script.add_segment(overlay, privacy_track)
        written.append({'privacy_effect_id': str(item.get('privacy_effect_id', '')), 'observed_privacy_effect_ids': item['observed_privacy_effect_ids'], 'visual_span_id': visual_span_id, 'material_id': str(overlay.material_id), 'track_name': privacy_track, 'timeline_start_us': start, 'timeline_end_us': start + duration, 'source_start_us': int(source_slice['source_start_us']), 'source_end_us': int(source_slice['source_end_us']), 'crop_region': copy.deepcopy(region), 'crop_settings': crop_settings, 'clip_settings': overlay_clip_settings, 'parent_clip_settings': copy.deepcopy(parent_settings or {}), 'strength': strength, 'effect_id': str(effect_type.value.effect_id), 'resource_id': str(effect_type.value.resource_id)})
    return written

def _realized_visual_durations(visuals: list[dict[str, Any]], node_duration_us: int, node_index: int, *, allow_tail_extension: bool=False, source_capacities_us: list[int] | None=None) -> list[int]:
    durations = [int(visual['duration_us']) for visual in visuals]
    if source_capacities_us is not None and len(source_capacities_us) != len(durations):
        raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_696')
    total = sum(durations)
    rounding_gap = node_duration_us - total
    if 0 < rounding_gap <= len(durations):
        durations[-1] += rounding_gap
        total = node_duration_us
    if total < node_duration_us and allow_tail_extension:
        remaining = node_duration_us - total
        if source_capacities_us is None:
            durations[-1] += remaining
            remaining = 0
        else:
            for visual_index in range(len(durations) - 1, -1, -1):
                capacity = max(0, int(source_capacities_us[visual_index]) - durations[visual_index])
                addition = min(remaining, capacity)
                durations[visual_index] += addition
                remaining -= addition
                if remaining == 0:
                    break
        total = sum(durations)
        if remaining:
            raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_697')
    if total < node_duration_us:
        raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_698{(node_duration_us - total) / 1000000:.3f}REDACTED_699')
    if total == node_duration_us:
        return durations
    before_last = sum(durations[:-1])
    if before_last >= node_duration_us:
        raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_700')
    return [*durations[:-1], node_duration_us - before_last]

def _mark_aroll_materials(draft_dir: Path, material_ids: set[str]) -> None:
    document = json.loads((draft_dir / 'draft_info.json').read_text(encoding='utf-8-sig'))
    found: set[str] = set()
    for material in document.get('materials', {}).get('videos', []):
        material_id = material.get('id')
        if material_id in material_ids:
            found.add(material_id)
            name = str(material.get('name', ''))
            if not name.startswith('REDACTED_701'):
                material['name'] = f'REDACTED_701{name}'
    missing = material_ids - found
    if missing:
        raise ProjectControlError(f'REDACTED_702{sorted(missing)}')
    write_mirrored_project(draft_dir, document)

def _mark_outro_materials(draft_dir: Path, material_ids: set[str]) -> None:
    document = json.loads((draft_dir / 'draft_info.json').read_text(encoding='utf-8-sig'))
    found: set[str] = set()
    for material in document.get('materials', {}).get('videos', []):
        material_id = material.get('id')
        if material_id in material_ids:
            found.add(material_id)
            name = str(material.get('name', ''))
            if not name.startswith('REDACTED_703'):
                material['name'] = f'REDACTED_703{name}'
    missing = material_ids - found
    if missing:
        raise ProjectControlError(f'REDACTED_704{sorted(missing)}')
    write_mirrored_project(draft_dir, document)

def _disable_maintrack_adsorb(draft_dir: Path, *, no_narration: bool=False, one_take_original_only: bool=False, conversion_mode: str='long_conversion', native_voice_processing_required: bool=False, preserve_prepared_take_continuity: bool=False, visual_layout: str=DUAL_TRACK, expression_method: str='', expression_timing_policy: str='', locked_units: int | None=None, sentence_accents: tuple=(), spoken_caption_layers: tuple=(), title_sounds: tuple=(), packaging_profile: str='dense', outro_omission: dict[str, Any] | None=None) -> None:
    document = json.loads((draft_dir / 'draft_info.json').read_text(encoding='utf-8-sig'))
    config = document.setdefault('config', {})
    if not isinstance(config, dict):
        raise ProjectControlError('REDACTED_705')
    config['maintrack_adsorb'] = False
    config['aheng_no_narration'] = bool(no_narration)
    config['aheng_one_take_original_only'] = bool(one_take_original_only)
    config['aheng_conversion_mode'] = str(conversion_mode)
    config['aheng_expression_method'] = expression_method
    config['aheng_expression_timing_policy'] = expression_timing_policy
    if locked_units is not None:
        config['aheng_locked_caption_units'] = locked_units
    else:
        config.pop('aheng_locked_caption_units', None)
    if packaging_profile not in {'dense', 'simple'}:
        raise ProjectControlError('REDACTED_706')
    config['aheng_packaging_profile'] = packaging_profile
    if sentence_accents:
        config['aheng_sentence_accents'] = list(sentence_accents)
    if spoken_caption_layers:
        config['aheng_spoken_caption_layers'] = list(spoken_caption_layers)
    if title_sounds:
        config['aheng_title_sounds'] = list(title_sounds)
    config['aheng_native_voice_processing_required'] = bool(native_voice_processing_required)
    config['aheng_preserve_prepared_take_continuity'] = bool(preserve_prepared_take_continuity)
    config['aheng_visual_layout'] = resolve_visual_layout(visual_layout, default=DUAL_TRACK)
    if outro_omission is None:
        config.pop('aheng_outro_omission', None)
    else:
        config['aheng_outro_omission'] = copy.deepcopy(outro_omission)
    write_mirrored_project(draft_dir, document)

def _finalized_update_time_ms(create_time_ms: int, update_time_ms: int, now_ms: int) -> int:
    return max(int(create_time_ms) + 1, int(update_time_ms), int(now_ms))

def _finalize_plain_draft_index_metadata(draft_dir: Path) -> dict[str, int | str]:
    draft_dir = draft_dir.resolve()
    info_path = draft_dir / 'draft_info.json'
    meta_path = draft_dir / 'draft_meta_info.json'
    info = json.loads(info_path.read_text(encoding='utf-8-sig'))
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding='utf-8-sig'))
        except (UnicodeError, json.JSONDecodeError):
            meta = {}
    else:
        meta = {}
    draft_id = str(uuid.uuid4()).upper()
    duration_us = max((int(segment.get('target_timerange', {}).get('start', 0)) + int(segment.get('target_timerange', {}).get('duration', 0)) for track in info.get('tracks', []) for segment in track.get('segments', [])), default=0)
    if duration_us <= 0 or info_path.stat().st_size <= 0:
        raise ProjectControlError('REDACTED_707')
    native_paths = (draft_dir / 'draft_content.json', draft_dir / 'REDACTED_708', draft_dir / 'Timelines' / 'project.json')
    native_presence = tuple((path.is_file() for path in native_paths))
    if any(native_presence) and (not all(native_presence)):
        raise ProjectControlError('REDACTED_709')
    media_paths: set[Path] = set()
    for group in info.get('materials', {}).values():
        if not isinstance(group, list):
            continue
        for material in group:
            if not isinstance(material, dict):
                continue
            raw_path = str(material.get('path', '')).strip()
            if raw_path:
                media_paths.add(Path(raw_path).expanduser().resolve())
    timeline_bytes = sum((int(path.stat().st_size) for path in media_paths if path.is_file()))
    create_time_ms = int(info.get('create_time') or info.get('update_time') or 0)
    update_time_ms = _finalized_update_time_ms(create_time_ms, int(info.get('update_time') or create_time_ms), int(time.time() * 1000))
    info_changed = int(info.get('duration') or 0) != duration_us
    info['duration'] = duration_us
    if str(info.get('id') or '').strip() != draft_id:
        info['id'] = draft_id
        info_changed = True
    if int(info.get('update_time') or 0) != update_time_ms:
        info['update_time'] = update_time_ms
        info_changed = True
    if info_changed:
        write_mirrored_project(draft_dir, info)
    draft_info_bytes = int(info_path.stat().st_size)
    meta.update({'draft_cover': 'draft_cover.jpg', 'draft_fold_path': str(draft_dir).replace('\\', '/'), 'draft_name': draft_dir.name, 'draft_root_path': str(draft_dir.parent).replace('\\', '/'), 'draft_id': draft_id, 'draft_is_invisible': False, 'draft_need_rename_folder': False, 'draft_timeline_materials_size_': timeline_bytes, 'tm_duration': duration_us, 'tm_draft_modified': update_time_ms * 1000, 'tm_draft_create': create_time_ms * 1000})
    temp_path = meta_path.with_suffix('REDACTED_710')
    temp_path.write_text(json.dumps(meta, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    temp_path.replace(meta_path)
    return {'duration_us': duration_us, 'timeline_materials_size': timeline_bytes, 'draft_info_bytes': draft_info_bytes, 'draft_id': draft_id, 'draft': str(draft_dir)}

def _write_draft_index_cover(draft_dir: Path, plan: dict[str, Any], base_dir: Path) -> Path:
    packaging = _require_object(plan.get('packaging', {}), 'packaging')
    cover_spec = _require_object(packaging.get('cover', {}), 'packaging.cover')
    formal_cover = None if cover_spec.get('mode') == 'standalone_asset' or cover_spec.get('enabled') is False else _resolve_path(cover_spec.get('output_path'), base_dir, 'packaging.cover.output_path')
    if formal_cover is None or not formal_cover.is_file():
        visuals = plan.get('visual_program', {}).get('spans', [])
        if not visuals:
            visuals = [visual for node in plan.get('nodes', []) for visual in node.get('visuals', [])]
        if not visuals:
            raise ProjectControlError('REDACTED_711')
        first_visual = _require_object(visuals[0], 'REDACTED_712')
        formal_cover = _resolve_path(first_visual['path'], base_dir, 'REDACTED_713')
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise ProjectControlError('REDACTED_714')
    target = draft_dir / 'draft_cover.jpg'
    completed = subprocess.run([ffmpeg, 'REDACTED_140', 'REDACTED_164', 'error', 'REDACTED_165', 'REDACTED_142', str(formal_cover), 'REDACTED_715', '1', 'REDACTED_217', 'REDACTED_716', 'REDACTED_717', '2', str(target)], check=False, capture_output=True, text=True)
    if completed.returncode != 0 or not target.is_file() or target.stat().st_size <= 0:
        raise ProjectControlError('REDACTED_718' + (completed.stderr.strip() or str(target)))
    return target

def _set_visual_track_layers(project: Any, tracks: dict[str, str]) -> None:
    script = getattr(project, 'script', None)
    project_tracks = getattr(script, 'tracks', None)
    if not isinstance(project_tracks, dict):
        return
    for track_key, render_index in (('aroll', 0), ('broll', 1)):
        track = project_tracks.get(tracks[track_key])
        if track is None:
            continue
        track.render_index = render_index
        for segment in getattr(track, 'segments', []):
            segment.render_index = render_index
    privacy_prefix = tracks.get('privacy', '')
    for name, track in project_tracks.items():
        if privacy_prefix and str(name).startswith(f'{privacy_prefix}_'):
            track.render_index = 2
            for segment in getattr(track, 'segments', []):
                segment.render_index = 2
    sticker_track = project_tracks.get(tracks['stickers'])
    if sticker_track is not None:
        sticker_track.render_index = 3
        for segment in getattr(sticker_track, 'segments', []):
            segment.render_index = 3

def _apply_visual_clip_settings(segment: Any, visual: dict[str, Any], draft_module: Any, *, project_width: int=1080, project_height: int=1920, imported_path: Path | None=None) -> dict[str, Any]:
    raw_spec = visual.get('clip_settings')
    clip_spec = copy.deepcopy(_require_object(raw_spec or {}, 'visual.clip_settings'))
    framing = _require_object(visual.get('framing', {}), 'visual.framing')
    if str(visual.get('coverage_mode', 'full_frame')) == 'full_frame' and str(framing.get('mode', 'smart_portrait_reframe')) == 'smart_portrait_reframe':
        source_width, source_height = getattr(segment, 'material_size', (0, 0))
        source_path = imported_path or Path(str(visual.get('path') or visual.get('source_path') or ''))
        if source_path.is_file() and _video_rotation_degrees(source_path) % 180:
            source_width, source_height = (source_height, source_width)
        if min(source_width, source_height, project_width, project_height) <= 0:
            raise ProjectControlError('REDACTED_719')
        geometry = full_canvas_geometry(source_width, source_height, project_width, project_height, clip_spec)
        clip_spec['scale_x'] = geometry['scale_x']
        clip_spec['scale_y'] = geometry['scale_y']
        clip_spec['transform_x'] = geometry['transform_x']
        clip_spec['transform_y'] = geometry['transform_y']
    segment.clip_settings = draft_module.ClipSettings(**clip_spec)
    points = visual.get('framing_keyframes', [])
    if points:
        if str(visual.get('coverage_mode', 'full_frame')) != 'full_frame' or str(framing.get('mode', 'smart_portrait_reframe')) != 'smart_portrait_reframe':
            raise ProjectControlError('REDACTED_720')
        values_by_time = {0: clip_spec}
        for point in points:
            offset = point['offset_us']
            if type(offset) is not int or offset < 0:
                raise ProjectControlError('REDACTED_721')
            settings = {**raw_spec, **point['clip_settings']} if raw_spec else point['clip_settings']
            geometry = full_canvas_geometry(source_width, source_height, project_width, project_height, settings)
            if geometry['left'] > 0.5 or geometry['top'] > 0.5 or geometry['left'] + source_width * geometry['pixel_x'] < project_width - 0.5 or (geometry['top'] + source_height * geometry['pixel_y'] < project_height - 0.5):
                raise ProjectControlError('REDACTED_722')
            offset = min(offset, int(segment.target_timerange.duration))
            values_by_time[offset] = geometry
        for offset, values in sorted(values_by_time.items()):
            for prop in ('scale_x', 'scale_y', 'transform_x', 'transform_y'):
                segment.add_keyframe(getattr(draft_module.KeyframeProperty, prop.replace('transform_', 'position_')), _reiyo_source_keyframe_time(segment, offset, speed_curve=visual.get('speed_curve')), values[prop])
    for point in visual.get('opacity_keyframes', []):
        offset, alpha = (point['offset_us'], point['value'])
        if type(offset) is not int or not 0 <= offset <= int(segment.target_timerange.duration) or type(alpha) not in (int, float) or (not 0 <= alpha <= 1):
            raise ProjectControlError('REDACTED_723')
        segment.add_keyframe(draft_module.KeyframeProperty.alpha, _reiyo_source_keyframe_time(segment, offset, speed_curve=visual.get('speed_curve')), alpha)
    return clip_spec

def _video_rotation_degrees(source_path: Path) -> int:
    source_path = source_path.resolve()
    stat = source_path.stat()
    return _video_rotation_metadata(source_path, stat.st_size, stat.st_mtime_ns)

@lru_cache(maxsize=512)
def _video_rotation_metadata(source_path: Path, source_bytes: int, modified_ns: int) -> int:
    completed = subprocess.run(['ffprobe', 'REDACTED_129', 'error', 'REDACTED_724', 'REDACTED_725', 'REDACTED_130', 'REDACTED_726', 'REDACTED_132', 'json', str(source_path)], capture_output=True, text=True)
    if completed.returncode != 0:
        raise ProjectControlError(f'REDACTED_727{source_path}: {completed.stderr.strip()}')
    try:
        payload = json.loads(completed.stdout or 'REDACTED_728')
        streams = payload.get('streams', [])
        side_data = streams[0].get('side_data_list', []) if streams else []
        return int(next((row['rotation'] for row in side_data if isinstance(row, dict) and 'rotation' in row), 0))
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ProjectControlError(f'REDACTED_729{source_path}') from exc

def _prepare_visual_proxy(source_path: Path, visual: dict[str, Any], *, package_root: Path, project_width: int, project_height: int, source_start_us: int, duration_us: int, tag: str) -> tuple[Path, int, dict[str, Any] | None]:
    framing = _require_object(visual.get('framing'), 'visual.framing')
    framing_mode = str(framing.get('mode', 'cover'))
    text_safety = visual.get('text_safety')
    needs_native_privacy = isinstance(text_safety, dict) and text_safety.get('contact_result') == 'native_editable_mosaic'
    rotation = _video_rotation_degrees(source_path) if needs_native_privacy else 0
    needs_rotation_compatibility = needs_native_privacy and rotation % 360 != 0
    if framing_mode != 'contain_with_blurred_background' and (not needs_rotation_compatibility):
        return (source_path, source_start_us, None)
    try:
        try:
            from scripts.content_package_gate import guard_ffmpeg_output
        except ImportError:
            from content_package_gate import guard_ffmpeg_output
        proxy_dir = (package_root / 'QA' / 'REDACTED_730').resolve()
        proxy_dir.mkdir(parents=True, exist_ok=True)
        safe_tag = re.sub('REDACTED_731', '_', tag).strip('_') or 'visual'
        filters: list[str] = []
        if framing_mode == 'contain_with_blurred_background':
            filters.extend(['REDACTED_732', f'REDACTED_733{project_width}:{project_height}REDACTED_734{project_width}:{project_height}REDACTED_735', f'REDACTED_736{project_width}:{project_height}REDACTED_737', 'REDACTED_738'])
        elif needs_rotation_compatibility:
            filters.append(f'REDACTED_739{project_width}:{project_height}REDACTED_740')
        else:
            raise ProjectControlError(f'REDACTED_741{framing_mode}')
        source_stat = source_path.stat()
        identity = {'schema_version': 1, 'source': {'path': str(source_path.resolve()), 'bytes': source_stat.st_size, 'modified_ns': source_stat.st_mtime_ns}, 'source_start_us': source_start_us, 'duration_us': duration_us, 'width': project_width, 'height': project_height, 'filters': filters, 'rotation': rotation, 'import_tail_margin_us': VIDEO_PROXY_IMPORT_TAIL_MARGIN_US, 'encoder': {'codec': 'libx264', 'preset': 'medium', 'crf': 18, 'pix_fmt': 'yuv420p'}}
        cache_key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode('utf-8')).hexdigest()[:20]
        proxy_path = guard_ffmpeg_output(proxy_dir / f'{source_path.stem}_{safe_tag}_{cache_key}REDACTED_742', 'visual_proxy')
        receipt_path = proxy_path.with_suffix('.proxy.json')
        for cached_path in dict.fromkeys([proxy_path, *sorted(proxy_dir.glob(f'REDACTED_743{cache_key}REDACTED_742'))]):
            try:
                saved = json.loads(cached_path.with_suffix('.proxy.json').read_text(encoding='utf-8'))
                evidence = saved['evidence']
                stat = cached_path.stat()
                if isinstance(evidence, dict) and saved.get('input') == identity and (evidence.get('proxy') == str(cached_path)) and ((evidence.get('proxy_bytes'), evidence.get('proxy_modified_ns')) == (stat.st_size, stat.st_mtime_ns)):
                    return (cached_path, 0, evidence)
            except (OSError, ValueError, KeyError, TypeError):
                pass
        pending_path = guard_ffmpeg_output(proxy_path.with_name(f'.{proxy_path.stem}.{uuid.uuid4().hex}.pending.mp4'), 'visual_proxy')
        pending_receipt = receipt_path.with_name(f'.{receipt_path.name}.{uuid.uuid4().hex}REDACTED_744')
        try:
            completed = subprocess.run(['ffmpeg', 'REDACTED_140', 'REDACTED_164', 'error', 'REDACTED_165', 'REDACTED_212', str(PROJECT_BUILD_MEDIA_THREADS), 'REDACTED_745', str(PROJECT_BUILD_MEDIA_THREADS), 'REDACTED_746', f'{source_start_us / 1000000:.6f}', 'REDACTED_142', str(source_path), 'REDACTED_189', f'{duration_us / 1000000:.6f}', 'REDACTED_170', ';'.join(filters), 'REDACTED_171', 'REDACTED_747', 'REDACTED_219', 'REDACTED_220', 'libx264', 'REDACTED_221', 'medium', 'REDACTED_222', '18', 'REDACTED_223', 'yuv420p', *_proxy_buffer_options(), 'REDACTED_224', 'REDACTED_225', str(pending_path)], capture_output=True, text=True)
            if completed.returncode != 0 or not pending_path.is_file() or pending_path.stat().st_size <= 0:
                detail = completed.stderr.strip() or 'REDACTED_748'
                raise ProjectControlError(detail)
            _finalize_silent_video_proxy_duration(pending_path, duration_us)
            measured_duration = _probe_media_duration_us(pending_path)
            pending_path.replace(proxy_path)
            evidence = {'source': str(source_path), 'source_start_us': source_start_us, 'duration_us': duration_us, 'proxy': str(proxy_path), 'proxy_bytes': proxy_path.stat().st_size, 'proxy_modified_ns': proxy_path.stat().st_mtime_ns, 'proxy_duration_us': measured_duration, 'encoder_buffer_options': _proxy_buffer_options(), 'import_tail_margin_us': VIDEO_PROXY_IMPORT_TAIL_MARGIN_US, 'framing_mode': 'rotation_compatibility' if needs_rotation_compatibility else framing_mode, 'source_rotation_degrees': rotation, 'privacy_regions': []}
            pending_receipt.write_text(json.dumps({'input': identity, 'evidence': evidence}, ensure_ascii=False, indent=2), encoding='utf-8')
            pending_receipt.replace(receipt_path)
            return (proxy_path, 0, evidence)
        finally:
            pending_path.unlink(missing_ok=True)
            pending_receipt.unlink(missing_ok=True)
    except Exception as exc:
        raise ProjectControlError(f'REDACTED_749{source_path}: {exc}') from exc

def _validate_location_sound_processing(processing: dict[str, Any]) -> None:
    for field in ('loudness_normalization', 'denoise', 'jianying_native_noise_reduction', 'jianying_native_voice_enhance'):
        if processing.get(field) is not False:
            raise ProjectControlError(f'REDACTED_750{field}REDACTED_751')
    if processing.get('separate_from_picture') is not True:
        raise ProjectControlError('REDACTED_752')

def _add_location_sound_to_fixed_track(project: Any, draft_module: Any, media_path: Path, *, audio_root: Path, node_index: int, source_start_us: int, duration_us: int, target_start_us: int, track_name: str) -> Any:
    try:
        from scripts.content_package_gate import guard_ffmpeg_output
    except ImportError:
        from content_package_gate import guard_ffmpeg_output
    start, end = _probe_media_stream_bounds_us(media_path)['audio']
    if source_start_us < start or duration_us <= 0 or source_start_us + duration_us > end:
        raise ProjectControlError('REDACTED_753')
    audio_root.mkdir(parents=True, exist_ok=True)
    target = guard_ffmpeg_output(audio_root / f'location_{node_index:03d}REDACTED_163', 'audio_preprocess')
    command = ['ffmpeg', 'REDACTED_140', 'REDACTED_164', 'error', 'REDACTED_165', 'REDACTED_142', str(media_path), 'REDACTED_171', 'REDACTED_754', 'REDACTED_200', 'REDACTED_143', f'REDACTED_755{source_start_us / 1000000:.6f}REDACTED_756{duration_us / 1000000:.6f}REDACTED_757', 'REDACTED_166', 'pcm_s16le', str(target)]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode or not target.is_file() or target.stat().st_size == 0:
        raise ProjectControlError(f'REDACTED_758{result.stderr.strip()}')
    material = draft_module.AudioMaterial(str(target))
    if abs(int(material.duration) - duration_us) > 100:
        raise ProjectControlError('REDACTED_759')
    segment = draft_module.AudioSegment(material, draft_module.trange(target_start_us, duration_us), source_timerange=draft_module.trange(0, duration_us))
    segment.speed.speed = 1.0
    segment.change_pitch = False
    project._ensure_track(draft_module.TrackType.audio, track_name)
    project.script.add_segment(segment, track_name)
    return segment

def _original_voice_audit_end(voice_resolution, source_ranges):
    try:
        from scripts.aheng_smart_edit import _alignment_characters
    except ImportError:
        from aheng_smart_edit import _alignment_characters
    characters = _alignment_characters(str((voice_resolution or {}).get('final_text', '')))
    if len(characters) <= 32:
        return None
    context_end = characters[31][0] + 1
    mappings = (voice_resolution or {}).get('text_to_source_mapping', [])
    for row in mappings:
        if int(row.get('final_text_end', -1)) < context_end or row.get('position_precision') != 'continuous_range_boundary_words':
            continue
        source_end = int(row.get('source_end_us', -1))
        elapsed = 0
        for span in source_ranges:
            start, end = (int(span['source_start_us']), int(span['source_end_us']))
            if start < source_end <= end:
                analysis_end = elapsed + source_end - start
                total = sum((int(r['source_end_us']) - int(r['source_start_us']) for r in source_ranges))
                return analysis_end if analysis_end < total else None
            elapsed += end - start
    return None

def prepared_original_voice_is_current(path: Path) -> bool:
    try:
        if not path.is_file() or path.stat().st_size <= 0:
            return False
        receipt = json.loads((path.parent / 'voice.json').read_text(encoding='utf-8'))
        identity = _preserved_file_identity(path)
        processed = receipt.get('processing') == {'method': FINAL_VOICE_PROCESSING_METHOD}
        if 'processing' not in receipt:
            processed = FINAL_VOICE_PROCESSING_METHOD == 'REDACTED_3' and receipt.get('input', {}).get('processing') == 'REDACTED_760'
        current = bool(processed and receipt.get('audio') == identity and (receipt.get('audit_input', {}).get('audio') == identity) and (receipt.get('audit', {}).get('passed') is True) and ('audit_failure' not in receipt))
        if current:
            return True
        from .preserved_voice import completed_voice_asset_is_current
        return completed_voice_asset_is_current(path)
    except (OSError, ValueError, TypeError, AttributeError):
        return False

def _prepare_fixed_original_voice(media_path, audio_root, source_start_us, source_duration_us, source_ranges, expected_text, onset_protection, *, opening_end_us=None, voice_resolution=None, pause_cleanup=None):
    try:
        from scripts.content_package_gate import guard_ffmpeg_output
        from scripts.aheng_smart_edit import audit_materialized_original_voice_onset, validate_materialized_original_voice_source, MATERIALIZED_ORIGINAL_ONSET_AUDIT_VERSION, _alignment_characters, FINAL_VOICE_PCM_RESAMPLING
    except ImportError:
        from content_package_gate import guard_ffmpeg_output
        from aheng_smart_edit import audit_materialized_original_voice_onset, validate_materialized_original_voice_source, MATERIALIZED_ORIGINAL_ONSET_AUDIT_VERSION, _alignment_characters, FINAL_VOICE_PCM_RESAMPLING
    ranges = source_ranges or [{'source_start_us': source_start_us, 'source_end_us': source_start_us + source_duration_us}]
    validate_materialized_original_voice_source(media_path, ranges, expected_text, onset_protection, voice_resolution)
    if int(source_start_us) != int(ranges[0]['source_start_us']) or int(source_duration_us) != sum((int(row['source_end_us']) - int(row['source_start_us']) for row in ranges)):
        raise ProjectControlError('REDACTED_761')
    identity = {'extraction': 'pcm48k_mono_s24_v1', 'source': _preserved_file_identity(media_path), 'duration_us': source_duration_us, 'ranges': [{key: int(row[key]) for key in ('source_start_us', 'source_end_us')} for row in ranges]}
    processing = {'method': FINAL_VOICE_PROCESSING_METHOD}
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:24]
    directory = audio_root.parent / 'REDACTED_762' / key
    try:
        from scripts.aheng_tts_checkpoints import lease
    except ImportError:
        from aheng_tts_checkpoints import lease
    with lease(directory):
        processing_key = hashlib.sha256(json.dumps(processing, sort_keys=True).encode()).hexdigest()[:12]
        target = directory / f'voice_{processing_key}_clean.wav'
        receipt_path = directory / 'voice.json'
        receipt = {}
        if receipt_path.is_file():
            try:
                receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
            except (ValueError, OSError):
                pass
        if not receipt:
            old_input = {key: value for key, value in identity.items() if key != 'extraction'}
            old_input['processing'] = 'REDACTED_760'
            old_key = hashlib.sha256(json.dumps(old_input, sort_keys=True).encode()).hexdigest()[:24]
            old_receipt = audio_root.parent / 'REDACTED_762' / old_key / 'voice.json'
            if old_receipt.is_file():
                old = json.loads(old_receipt.read_text(encoding='utf-8'))
                old_audio = Path(str(old.get('audio', {}).get('path', '')))
                if processing['method'] == 'REDACTED_3' and old.get('input') == old_input and old_audio.is_file() and (old.get('audio') == _preserved_file_identity(old_audio)):
                    receipt = {**old, 'input': identity, 'processing': processing}
        if receipt.get('processing') == processing and receipt.get('audio'):
            target = Path(receipt['audio']['path'])

        def save_receipt():
            pending_receipt = receipt_path.with_suffix('.pending.json')
            pending_receipt.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
            pending_receipt.replace(receipt_path)
        if not (receipt.get('input') == identity and receipt.get('processing') == processing and target.is_file() and (receipt.get('audio') == _preserved_file_identity(target))):
            directory.mkdir(parents=True, exist_ok=True)
            raw_target = directory / 'voice_raw.wav'
            if not (receipt.get('input') == identity and raw_target.is_file() and (receipt.get('raw') == _preserved_file_identity(raw_target))):
                raw_voice_path = guard_ffmpeg_output(directory / f'REDACTED_763{uuid.uuid4().hex}REDACTED_163', 'audio_preprocess')
                stream_bounds = _probe_media_stream_bounds_us(media_path)
                ranges = source_ranges or [{'source_start_us': source_start_us, 'source_end_us': source_start_us + source_duration_us}]
                realized_ranges: list[tuple[int, int, int]] = []
                for row in ranges:
                    range_start = int(row['source_start_us'])
                    range_end = int(row['source_end_us'])
                    audible_start, audible_duration, leading_silence = _original_voice_extract_window(range_start, range_end - range_start, stream_bounds)
                    realized_ranges.append((audible_start, audible_duration, leading_silence))
                command = ['ffmpeg', 'REDACTED_140', 'REDACTED_164', 'error', 'REDACTED_165', 'REDACTED_142', str(media_path), 'REDACTED_200']
                if len(realized_ranges) == 1:
                    audible_start_us, audible_duration_us, leading_silence_us = realized_ranges[0]
                    audio_filter = f'REDACTED_755{audible_start_us / 1000000:.6f}REDACTED_756{audible_duration_us / 1000000:.6f}REDACTED_757'
                    if leading_silence_us:
                        audio_filter += f'REDACTED_764{leading_silence_us / 1000:.3f}REDACTED_765{source_duration_us / 1000000:.6f}'
                    command.extend(['REDACTED_143', audio_filter])
                else:
                    filters: list[str] = []
                    labels: list[str] = []
                    for index, (audible_start_us, audible_duration_us, leading_silence_us) in enumerate(realized_ranges):
                        piece_duration_us = audible_duration_us + leading_silence_us
                        chain = f'REDACTED_766{audible_start_us / 1000000:.6f}REDACTED_756{audible_duration_us / 1000000:.6f}REDACTED_757'
                        if leading_silence_us:
                            chain += f'REDACTED_764{leading_silence_us / 1000:.3f}REDACTED_765{piece_duration_us / 1000000:.6f}'
                        label_name = f'pause_piece_{index}'
                        filters.append(f'{chain}[{label_name}]')
                        labels.append(f'[{label_name}]')
                    filters.append(f"{''.join(labels)}REDACTED_158{len(labels)}REDACTED_767")
                    command.extend(['REDACTED_170', ';'.join(filters), 'REDACTED_171', 'REDACTED_768'])
                command.extend(['REDACTED_189', f'{source_duration_us / 1000000:.6f}', 'REDACTED_190', '48000', 'REDACTED_209', '1', 'REDACTED_166', 'pcm_s24le', str(raw_voice_path)])
                completed = subprocess.run(command, capture_output=True, text=True)
                if completed.returncode != 0 or not raw_voice_path.is_file() or raw_voice_path.stat().st_size <= 0:
                    detail = completed.stderr.strip() or 'REDACTED_769'
                    raise ProjectControlError(detail)
                actual = _probe_media_duration_us(raw_voice_path)
                if source_duration_us - actual > ORIGINAL_VOICE_TAIL_ROUNDING_TOLERANCE_US:
                    raise ProjectControlError(f'REDACTED_770{actual} < {source_duration_us}')
                if _preserved_file_identity(media_path) != identity['source']:
                    raise ProjectControlError('REDACTED_771')
                raw_voice_path.replace(raw_target)
                receipt = {'input': identity, 'raw': _preserved_file_identity(raw_target)}
                save_receipt()
            raw_voice_path = raw_target
            pending = target.with_name(f'.{target.stem}.{uuid.uuid4().hex}REDACTED_163')
            try:
                _process_final_voice_audio(raw_voice_path, pending, source_duration_us)
                if _preserved_file_identity(media_path) != identity['source']:
                    raise ProjectControlError('REDACTED_772')
                pending.replace(target)
            finally:
                pending.unlink(missing_ok=True)
            receipt.update(processing=processing, audio=_preserved_file_identity(target))
            save_receipt()
        opening_text = ''.join((character for _, character in _alignment_characters(expected_text)[:16]))
        acoustic_identity = lambda: hashlib.sha256(json.dumps(receipt.get('acoustic_evidence'), sort_keys=True).encode()).hexdigest()
        audit_input = {'audio': receipt['audio'], 'opening_text': opening_text, 'opening_end_us': opening_end_us, 'acoustic_evidence': acoustic_identity(), 'version': MATERIALIZED_ORIGINAL_ONSET_AUDIT_VERSION, 'onset': {key: onset_protection.get(key) for key in ('status', 'source_start_us', 'protected_until_us', 'retained_word_start_us', 'retained_preroll_us', 'available_start_us', 'excluded_end_us')}}
        source_onset_context = None
        source_onset_input = {}
        raw_audio_path = Path(str(receipt.get('raw', {}).get('path', '')))
        if pause_cleanup and raw_audio_path.is_file() and (receipt.get('raw') == _preserved_file_identity(raw_audio_path)):

            def detection_input(cleanup):
                if cleanup.get('method') == 'per_resolved_source_range':
                    return {'method': cleanup['method'], 'ranges': [detection_input(row) for row in cleanup.get('ranges', [])]}
                keys = ('method', 'input_identity', 'vad_evidence')
                if cleanup.get('method') == 'reiyo_sound_edges_v1':
                    keys += ('signal_report', 'pcm_sha256', 'removed_ranges', 'decisions', 'final_cut_audit')
                return {key: cleanup.get(key) for key in keys}
            source_onset_context = {'source': identity['source'], 'ranges': identity['ranges'], 'transfer_version': 2, 'pause_cleanup': detection_input(pause_cleanup), 'onset_protection': {key: onset_protection.get(key) for key in ('status', 'source_start_us', 'protected_until_us', 'retained_word_start_us', 'retained_preroll_us', 'available_start_us', 'excluded_end_us')}, 'pcm_resample_filters': list(FINAL_VOICE_PCM_RESAMPLING)}
            source_onset_input['source_onset_context'] = hashlib.sha256(json.dumps(source_onset_context, sort_keys=True).encode()).hexdigest()
            source_onset_input['source_onset_raw'] = receipt['raw']
        if receipt.get('audit', {}).get('source_onset_transfer') or receipt.get('audit', {}).get('source_prefix_preservation'):
            audit_input.update(source_onset_input)
        old_audit_input = receipt.get('audit_input', {})
        if 'text' in old_audit_input and opening_end_us is None and receipt.get('audit', {}).get('passed'):
            legacy_view = {key: value for key, value in old_audit_input.items() if key != 'text'}
            current_view = {key: value for key, value in audit_input.items() if key not in {'opening_text', 'opening_end_us', 'acoustic_evidence'}}
            old_opening = ''.join((c for _, c in _alignment_characters(old_audit_input['text'])[:16]))
            if legacy_view == current_view and old_opening == opening_text:
                receipt['audit_input'] = audit_input
                save_receipt()
        if receipt.get('audit_input') != audit_input or not receipt.get('audit', {}).get('passed'):

            def save_acoustic(evidence):
                receipt['acoustic_evidence'] = evidence
                save_receipt()
            try:
                audit = audit_materialized_original_voice_onset(target, expected_text, onset_protection, acoustic_evidence=receipt.get('acoustic_evidence'), save_acoustic_evidence=save_acoustic, analysis_end_us=opening_end_us, source_onset_context=source_onset_context, raw_audio_path=raw_audio_path if source_onset_context else None)
            except Exception as exc:
                receipt['audit_failure'] = {'input': {**audit_input, **source_onset_input}, 'error': str(exc)}
                save_receipt()
                raise
            receipt.pop('audit_failure', None)
            if receipt['audio'] != _preserved_file_identity(target):
                raise ProjectControlError('REDACTED_773')
            audit_input['acoustic_evidence'] = acoustic_identity()
            if audit.get('source_onset_transfer') or audit.get('source_prefix_preservation'):
                audit_input.update(source_onset_input)
            receipt.update(audit_input=audit_input, audit=audit)
            save_receipt()
        return (target.resolve(), copy.deepcopy(receipt['audit']))

def _add_original_voice_to_fixed_track(project: Any, draft_module: Any, media_path: Path, *, audio_root: Path, node_index: int, source_start_us: int, source_duration_us: int, source_ranges: list[dict[str, Any]] | None=None, timeline_duration_us: int, playback_rate: float, target_start_us: int, track_name: str, expected_text: str, onset_protection: dict[str, Any], onset_audits: list[dict[str, Any]], voice_resolution: dict[str, Any] | None=None, pause_cleanup: dict[str, Any] | None=None, preserved_voice: dict[str, Any] | None=None) -> Any:
    try:
        if preserved_voice is None:
            raw_voice_path, onset_audit = _prepare_fixed_original_voice(media_path, audio_root, source_start_us, source_duration_us, source_ranges, expected_text, onset_protection, opening_end_us=_original_voice_audit_end(voice_resolution, source_ranges or []), voice_resolution=voice_resolution, pause_cleanup=pause_cleanup)
        else:
            raw_voice_path = Path(preserved_voice['audio']['path'])
            if _preserved_file_identity(raw_voice_path) != preserved_voice['audio']:
                raise ProjectControlError('REDACTED_774')
            source_duration_us = int(preserved_voice['source_duration_us'])
            onset_audit = copy.deepcopy(preserved_voice['audit'])
        onset_audit['node'] = node_index
        onset_audits.append(onset_audit)
        material = draft_module.AudioMaterial(str(raw_voice_path))
        imported_duration_us = int(material.duration)
        if source_duration_us > imported_duration_us:
            if source_duration_us - imported_duration_us > MEDIA_BOUNDARY_TOLERANCE_US:
                raise ProjectControlError(f'REDACTED_775{imported_duration_us}REDACTED_776{source_duration_us}us')
            source_duration_us = imported_duration_us
        timerange = draft_module.trange
        segment = draft_module.AudioSegment(material, timerange(target_start_us, timeline_duration_us), source_timerange=timerange(0, source_duration_us))
        segment.speed.speed = playback_rate
        segment.change_pitch = False
        project._ensure_track(draft_module.TrackType.audio, track_name)
        project.script.add_segment(segment, track_name)
    except Exception as exc:
        raise ProjectControlError(f'REDACTED_777{track_name}: {media_path}: {exc}') from exc
    return segment

def _preserved_file_identity(path: Path) -> dict[str, Any]:
    stat = path.stat()
    return {'path': str(path.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}

def capture_preserved_outro_source(package_root: Path, slot: str, previous: dict[str, Any]) -> dict[str, Any]:
    try:
        from scripts import content_package_gate as gate
    except ImportError:
        import content_package_gate as gate
    from .project_control import _jianying_draft_is_open, _tree_state
    record = gate._registered_package(gate.load_state(), package_root)
    registered = record.get('evidence', {}).get('jianying_projects', {}).get(slot, {})
    draft = Path(str(registered.get('path', ''))).resolve()
    if registered.get('name') != previous['project']['name'] or draft != Path(previous['project']['drafts_root']).resolve() / previous['project']['name']:
        raise ProjectControlError('REDACTED_778')
    if _jianying_draft_is_open(draft) is not False:
        raise ProjectControlError('REDACTED_779')
    transaction = registered.get('transaction', {})
    manifest_path = Path(str(transaction.get('path', ''))) / 'manifest.json'
    manifest_identity = _preserved_file_identity(manifest_path)
    if manifest_identity['bytes'] != transaction.get('manifest_bytes') or manifest_identity['modified_ns'] != transaction.get('manifest_modified_ns'):
        raise ProjectControlError('REDACTED_780')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    if manifest.get('status') != 'committed' or Path(str(manifest.get('draft_dir', ''))).resolve() != draft or manifest.get('after_tree') != _tree_state(draft):
        raise ProjectControlError('REDACTED_781')
    info = _preserved_file_identity(draft / 'draft_info.json')
    if info != registered.get('artifacts', {}).get('draft_info.json'):
        raise ProjectControlError('REDACTED_782')
    return {'draft': str(draft), 'draft_info': info, 'manifest': manifest_identity, 'build_result': _preserved_file_identity(manifest_path.parent / 'build_result.json')}

def load_preserved_outro_document(plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    from .project_control import _jianying_draft_is_open, _tree_state
    source = plan['project']['preserved_outro_source']
    draft = Path(source['draft'])
    if _jianying_draft_is_open(draft) is not False:
        raise ProjectControlError('REDACTED_783')
    for key in ('draft_info', 'manifest', 'build_result'):
        identity = source[key]
        if _preserved_file_identity(Path(identity['path'])) != identity:
            raise ProjectControlError(f'REDACTED_784{key}REDACTED_785')
    manifest = json.loads(Path(source['manifest']['path']).read_text(encoding='utf-8-sig'))
    if manifest.get('after_tree') != _tree_state(draft):
        raise ProjectControlError('REDACTED_786')
    document = json.loads(Path(source['draft_info']['path']).read_text(encoding='utf-8-sig'))
    result = json.loads(Path(source['build_result']['path']).read_text(encoding='utf-8-sig'))
    frame_receipt = result.get('native_frame_realization')
    body_end = None
    if frame_receipt:
        from .reiyo_frame_clock import FrameClock
        clock = FrameClock(frame_receipt['fps'], frame_receipt.get('frame_extensions', ()))
        body_end = clock.at(int(plan['visual_program']['duration_us']))
    trimmed = remove_outro_from_document(document, plan, native_body_end=body_end)
    body_end = int(trimmed['duration'])
    expression = result.get('expression_native_build')
    if expression:
        expected = expression['expected_native_state']
        verify_reiyo_native_state(document, expected)
        expected['duration_us'] = body_end
        expected['segments'] = [row for row in expected['segments'] if row['target']['start'] < body_end]
        expression['readback'] = verify_reiyo_native_state(trimmed, expected)
        expression['native_app_saved_readback_verified'] = False
    if frame_receipt:
        active_segment_ids = {row['id'] for track in trimmed['tracks'] for row in track['segments']}
        frame_receipt['segments'] = [row for row in frame_receipt['segments'] if row['segment_id'] in active_segment_ids]
    return (trimmed, result)

def _read_spoken_groups(document, plan, frame_receipt, track_name):
    rows = (plan or {}).get('packaging', {}).get('sentence_accents', {}).get('spoken_layers', {}).get('items', [])
    if not rows:
        return {}
    segments = {(track['name'], seg['id']): seg for track in document['tracks'] if track.get('type') == 'text' for seg in track['segments']}
    text = {t['id']: json.loads(t['content']) for t in document['materials']['texts']}
    projected = {(s['track'], s['authored_target']['start']): s for s in frame_receipt['segments']}
    captions = plan['packaging']['performance']['caption_clock']
    expected = {(c['start_us'], c['end_us']): c['text'] for c in captions}
    prop = {'position_x': 'REDACTED_921', 'position_y': 'REDACTED_922', 'uniform_scale': 'REDACTED_923', 'rotation': 'REDACTED_924'}
    groups = {}
    for item in rows:
        origin = plan['audio_program']['segments'][item['node']]['timeline_start_us']
        a = origin + item['offset_us']
        b = a + item['duration_us']
        chars, times = ([], [])
        for n, layer in enumerate(item['joint_presentation']['layers']):
            lane = track_name if not n else f'{track_name}REDACTED_875{n:02d}'
            anchor = projected.get((lane, a + layer['offset_us']))
            if not anchor or anchor['authored_target']['duration'] != layer['end_us'] - layer['offset_us']:
                raise ProjectControlError('REDACTED_926')
            seg = segments.get((lane, anchor['segment_id']))
            if not seg or seg['target_timerange'] != anchor['native_target']:
                raise ProjectControlError('REDACTED_927')
            body = text.get(seg['material_id'], {})
            styles = body.get('styles', [])
            font = layer.get('font_resource', item['font_resource'])
            if body.get('text') != layer['text'] or len(styles) != 1 or styles[0]['range'] != [0, len(layer['text'])] or (styles[0].get('fill', {}).get('content', {}).get('solid', {}).get('color') != layer['ink']) or (styles[0].get('font') != {'id': str(font['id']), 'path': str(font['path'])}) or (styles[0].get('size') != layer['size']):
                raise ProjectControlError('REDACTED_928')
            clip = seg['clip']
            if clip['rotation'] != layer['rotation'] or clip['transform'] != {'x': 2 * layer['x'] - 1, 'y': 1 - 2 * layer['y']}:
                raise ProjectControlError('REDACTED_929')
            keys = {k['property_type']: [q['values'][0] for q in k['keyframe_list']] for k in seg.get('common_keyframes', [])}
            if keys != {prop[t]: [v for _, v in seq] for t, seq in layer.get('keyframes', {}).items()}:
                raise ProjectControlError('REDACTED_930')
            chars.append(body['text'])
            times.append(seg['target_timerange']['start'])
        if not times or a in groups or ''.join(chars) != expected.get((a, b)):
            raise ProjectControlError('REDACTED_931')
        groups[a] = (''.join(chars), times)
    return groups


def _read_sentence_tracks(document, marks, frame_receipt, tracks, *, plan=None):
    native = {(s['track'], s['authored_target']['start']): s['native_target']['start'] for s in frame_receipt['segments']}

    def read_track(track):
        return {s['target_timerange']['start']: s['material_id'] for t in document['tracks'] if t.get('name') == track for s in t['segments'] if s['target_timerange']['duration'] > 0}

    def material(kind):
        return {m['id']: m for m in document['materials'][kind]}
    spec = {'caption': (tracks['captions'], material('texts')), 'sound': (tracks['sfx'] + 'REDACTED_787', material('audios')), 'effect': (tracks['effects'] + 'REDACTED_787', material('video_effects'))}
    actual = {k: read_track(t) for k, (t, _) in spec.items()}
    groups = _read_spoken_groups(document, plan, frame_receipt, tracks['captions'])
    checks = []
    for mark in marks:
        starts = dict(caption=mark['caption_start'], sound=mark['sound']['start_us'], effect=mark['land_us'])
        row = {'word': mark['word']}
        for k, start in starts.items():
            if k == 'caption' and start in groups:
                line, times = groups[start]
                if mark['word'] not in line:
                    raise ProjectControlError('REDACTED_933')
                row[k] = min(times)
                row['caption_layers'] = times
                continue
            name, index = spec[k]
            at = native.get((name, start))
            entry = index.get(actual[k].get(at))
            if not entry:
                raise ProjectControlError(f"REDACTED_788{mark['word']}REDACTED_789{name}REDACTED_790")
            if k == 'caption':
                content = json.loads(entry['content'])
                if not any((content['text'][slice(*part['range'])] == mark['word'] and part['fill']['content'].get('solid', {}).get('color') == mark['color'] for part in content['styles'])):
                    raise ProjectControlError('REDACTED_791')
            elif k == 'sound':
                if Path(entry['path']).resolve() != Path(mark['sound']['path']).resolve():
                    raise ProjectControlError('REDACTED_792')
            elif str(entry['resource_id']) != str(mark['effect']['effect_resource']['id']):
                raise ProjectControlError('REDACTED_793')
            row[k] = at
        checks.append(row)
    return checks

def _apply_title_demonstration(out, demo, beat):
    font = demo['font_resource']
    source = demo['reference']
    if not source['sample_id'] or not 0 <= source['start_us'] < source['end_us'] or (not Path(font['path']).is_file()) or (str(font['id']) not in Path(font['path']).parts):
        raise ProjectControlError('REDACTED_794')
    text = out['text']
    split = demo['split']
    if not 0 <= split <= len(text):
        raise ProjectControlError('REDACTED_795')
    out.pop('intro_animation', None)
    out.update(font_resource=copy.deepcopy(font), title_demo=copy.deepcopy(demo), style_id='reference_title_' + str(font['id']), font_size=min(demo['size'], 121 / max(3, len(text))), text_style=dict(color=demo['ink'], bold=False, vertical=False), border=dict(alpha=0.98, width=demo['outline'], color=demo['edge']), shadow=dict(color=demo['edge'], alpha=0.86, diffuse=7, distance=4, angle=-45))
    out['clip_settings']['rotation'] = demo['tilt']
    duration = out['duration_us']
    peak = min(duration // 3, max(min(90000, duration // 5), beat)) if 0 <= beat < duration else min(90000, duration // 5)
    out['title_peak_us'] = peak

def select_reference_titles(plan):
    pk = plan.get('packaging', {})
    if pk.get('performance', {}).get('method') != 'reiyo_expression_v1' or pk.get('title_transfer'):
        return
    titles = pk.get('native_templates', {}).get('items', [])
    eligible = [item for item in titles if item.get('render_mode') == 'styled_text' and item.get('font_resource') and (not item.get('title_demo')) and (item.get('text_display_scope') != 'full_video') and (not any((item.get(k) for k in ('text_layout', 'text_animations', 'line_colors', 'text_background', 'text_fades')))) and (not item.get('text_style', {}).get('vertical')) and (item.get('duration_us', 0) >= 300000) and item.get('resource_root') and (str(item.get('style_id', '')).split('__')[0] == 'REDACTED_796')]
    if not eligible:
        return
    from scripts.aheng_title_transfer import decide
    assets = next((p for p in Path(eligible[0]['resource_root']).parents if p.name == 'assets'), None)
    if not assets:
        return
    rows = decide(plan, eligible, assets.parent)
    if rows:
        plan['project']['joint_ink_layout'] = 'measured_v1'
        pk['title_transfer'] = rows
        _project_reference_titles(pk)

def _project_reference_titles(pk):
    rows = pk.get('title_transfer', [])
    if not rows:
        return
    keys = ('node', 'offset_us', 'duration_us', 'text')
    index = {tuple((r[k] for k in keys)): r for r in rows}
    for item in pk['native_templates']['items']:
        r = index.get(tuple((item.get(k) for k in keys)))
        if not r or item.get('title_demo') or str(item.get('style_id', '')).split('__')[0] != 'REDACTED_796':
            continue
        onset = r['observed']['start_us']
        beat = next((m['land_us'] - onset for m in pk.get('sentence_accents', {}).get('rows', []) if onset <= m['land_us'] < onset + item['duration_us']), 0)
        _apply_title_demonstration(item, r['demonstration'], beat)

def _compose_reviewed_beats(packaging):
    accents = packaging.get('sentence_accents') or {}
    if not accents.get('expression_model'):
        return
    marks = accents['rows']

    def absolute_time(item):
        if 'node_ranges' in accents:
            return _relative_time(item, accents['node_ranges'])
        return item.get('start_us', item.get('offset_us', -1))

    def covered(item):
        t = absolute_time(item)
        return any((r['left'] <= t < r['right'] for r in marks))
    packaging['sfx'] = [x for x in packaging.get('sfx', []) if not covered(x)]
    items = packaging['native_templates']['items']
    for mark in marks:
        if mark['expression'].get('caption_only_callout'):
            items[:] = [x for x in items if x.get('text_display_scope') == 'full_video' or not mark['left'] <= absolute_time(x) < mark['right']]
    if packaging.get('stickers'):
        packaging['stickers'] = [x for x in packaging.get('stickers', []) if not ('REDACTED_797' in x.get('name', '') and any((m['left'] <= absolute_time(x) < m['right'] and (m['expression'].get('caption_only_callout') or m['expression'].get('omit_pointer')) for m in marks)))]

    def usable(item):
        style = str(item.get('style_id', ''))
        return item.get('font_resource') and (not item.get('text_style', {}).get('vertical')) and ('native_banner_red_warmwhite' not in style) and ('REDACTED_798' not in style)
    donor = next((v for v in items if usable(v)), None)
    per_card = accents.get('title_binding_version') == 2 or any((row.get('expression', {}).get('title_demonstrations') for row in marks))
    if not per_card:
        donor = next((v for v in items if usable(v) and v.get('style_id', '').startswith('REDACTED_796')), donor)
    if donor:
        for item in items:
            base = copy.deepcopy(item if per_card and usable(item) else donor)
            t = absolute_time(item)
            mark = next((r for r in marks if r['left'] <= t < r['right']), None)
            if mark is None or item.get('text_display_scope') == 'full_video':
                continue
            text = item['text']
            keep = {k: item[k] for k in ('node', 'offset_us', 'semantic_anchor_offset_us', 'semantic_anchor_start_us', 'duration_us', 'text') if k in item}
            out = {k: copy.deepcopy(base[k]) for k in ('render_mode', 'donor_index', 'resource_root', 'font_resource', 'shadow', 'border', 'text_style') if k in base}
            out.update(keep)
            out.update(style_id=base['style_id'].split('__')[0], minimum_duration_us=1, font_size=min(24, 120 / max(4, len(text))), visible_width_fraction=min(0.78, max(0.26, 0.115 * len(text))), clip_settings={'transform_x': 0.0, 'transform_y': 0.205})
            position = mark['expression'].get('title_positions', {}).get(text)
            if position is not None:
                x, y = position
                if not (abs(x) + out['visible_width_fraction'] <= 0.965 and 0.065 <= y <= 0.25):
                    raise ProjectControlError('REDACTED_799')
                out['clip_settings'].update(transform_x=x, transform_y=y)
            if mark['expression']['entrance'] == 'pop' and base.get('intro_animation') and (base['intro_animation']['duration_us'] <= out['duration_us']):
                out['intro_animation'] = copy.deepcopy(base['intro_animation'])
                out['style_id'] = base['style_id']
            demo = mark['expression'].get('title_demonstrations', {}).get(text)
            if demo:
                _apply_title_demonstration(out, demo, mark['land_us'] - t)
            item.clear()
            item.update(out)
    for item in packaging.get('stickers', []):
        if not covered(item):
            continue
        clip = item.setdefault('clip_settings', {})
        clip['transform_y'] = max(0.52, min(0.7, abs(clip.get('transform_y', 0))))
        if 'REDACTED_797' in item.get('name', ''):
            t = absolute_time(item)
            context = next((r['expression'] for r in marks if r['left'] <= t < r['right']))
            key = str(t)
            position = context.get('arrow_positions', {}).get(key, [0.52, 0.485])
            x, y = position
            if not (abs(x) + float(item.get('visible_width_fraction') or 0) <= 0.96 and 0.42 <= y <= 0.8):
                raise ProjectControlError('REDACTED_800')
            clip['transform_x'] = x
            clip['transform_y'] = y
            clip['rotation'] = 0
            clip['flip_horizontal'] = False
        for movement in item.get('motion_keyframes') or []:
            if 'transform_y' in movement:
                movement['transform_y'] = max(0.45, min(0.72, abs(movement['transform_y'])))

def _accent_voice_words(plan, index, package_root=None):
    locating = False
    try:
        voice = plan['nodes'][index]['voice']
        segment = plan['audio_program']['segments'][index]
        if segment.get('mode') != 'tts' or voice.get('mode') != 'tts' or voice.get('source_start_us', 0):
            return ()
        path = Path(voice['path']).resolve()
        stat = path.stat()
        rate = float(voice.get('playback_rate', 1))
        origin = segment['timeline_start_us']
        duration = segment['timeline_end_us'] - origin
        if rate <= 0 or rate != float(segment.get('playback_rate', 1)) or duration != voice['duration_us'] or (not segment['text']):
            return ()
        sidecar = path.with_suffix('.alignment-evidence.json')
        if sidecar.is_file():
            evidence = json.loads(sidecar.read_bytes())
            identity = evidence['identity']
            file = identity['audio']
            if Path(file['path']).resolve() != path or file['bytes'] != stat.st_size or file['modified_ns'] != stat.st_mtime_ns or (identity['text'] != segment['text']) or (abs(round(identity['duration_us'] / rate) - duration) > 1):
                return ()
            clock = evidence.get('REDACTED_801', {}).get('map_key') or ('local_forced_voice_clock' if 'local_forced_voice_clock' in evidence['attempts'] else 'local_forced_turn_clock')
            words = evidence['attempts'][clock]['words']
        elif package_root and path.is_relative_to((Path(package_root) / 'QA' / 'REDACTED_802').resolve()) and (segment.get('tts_backend') != 'multi_voice_dialogue'):
            from scripts.aheng_smart_edit import _local_audio_word_timing, release_local_timing_model
            event = dict(source_event_id='REDACTED_803' + path.stem, source_id=path.name, text=segment['text'], source_range=dict(source_start_us=0, source_end_us=round(duration * rate)))
            locating = True
            try:
                words = _local_audio_word_timing(path.parent, event)
            finally:
                release_local_timing_model('medium')
        else:
            return ()
        if ''.join((w['text'] for w in words)) != re.sub('REDACTED_804', '', segment['text']):
            return ()
        words = _recovered_words(plan, words)
        return tuple(((w['text'], origin + round(w['source_start_us'] / rate), origin + round(w['source_end_us'] / rate)) for w in words))
    except (OSError, ValueError, KeyError, IndexError, TypeError, OverflowError):
        if locating:
            raise
        return ()

def _accent_word_target(words, cue, word):
    lo, hi = (cue['start_us'], cue['end_us'])
    spoken = re.sub('REDACTED_804', '', cue.get('spoken_text') or cue['text'])
    if not word or word not in spoken or word not in cue['text']:
        return None
    text = ''.join((w[0] for w in words))
    hits = []
    cursor = 0
    while (pos := text.find(spoken, cursor)) >= 0:
        cursor = pos + 1
        focus = pos + spoken.index(word)
        start = 0
        for token, onset, end in words:
            if start <= focus < start + len(token):
                if lo <= onset < end <= hi:
                    hits.append((onset, token))
                break
            start += len(token)
    return hits[0] if len(hits) == 1 else None

def _audible_accent(voice, sound, gain):
    import numpy as np
    if min(len(voice), len(sound)) < 800 or not 0 < gain < 1:
        return gain

    def level(signal):
        sums = np.cumsum(np.r_[0.0, np.asarray(signal, dtype=float) ** 2])
        return float(np.sqrt(max(0.0, (sums[800:] - sums[:-800]).max() / 800)))
    speech, hit = (level(voice), level(sound))
    if speech < 0.005 or hit < 0.0001 or hit * gain >= speech * 0.1:
        return gain
    headroom = 10 ** (-15 / 20) / float(np.max(np.abs(sound)))
    return max(gain, min(1.0, headroom, speech * 10 ** (-15 / 20) / hit))

def _apply_quiet_caption_style(spec, clock, mark, node_ranges):
    expression = mark.get('expression', {})
    name = expression.get('quiet_style_id')
    if name is None:
        return
    if not (expression.get('quiet_caption') and expression.get('caption_only_callout') and expression.get('reviewed') and isinstance(name, str)):
        raise ProjectControlError('REDACTED_QUIET')
    from scripts.aheng_editing_model import native_ordinary_caption_styles
    style = native_ordinary_caption_styles().get(name)
    if not style or style.get('text_animations') or style.get('intro_animation'):
        raise ProjectControlError('REDACTED_QUIET')
    units = [c for c in clock if c['start_us'] == mark['caption_start'] and c['text'] == mark['word'] and (c['end_us'] <= mark['right'])]
    if len(units) != 1:
        raise ProjectControlError('REDACTED_QUIET')
    c = units[0]
    origin = node_ranges[c['node']]['start_us'] if node_ranges else 0
    left, right = (c['start_us'] - origin, c['end_us'] - origin)
    choices = [b for b in spec.get('phrase_bindings', []) if b['node'] == c['node'] and b['node_offset_start_us'] == left and (b['node_offset_end_us'] == right)]
    if len(choices) != 1:
        raise ProjectControlError('REDACTED_QUIET')
    binding = choices[0]
    selected = {k: copy.deepcopy(style[k]) for k in ('font_resource', 'text_style', 'font_size', 'shadow', 'border') if k in style}
    selected['clip_settings'] = copy.deepcopy(binding['style']['clip_settings'])
    binding.update(native_style_id=name, style=selected, emphasis_text='', emphasis_color=copy.deepcopy(mark['color']), emphasis_scale=1.0)

def bind_sentence_accents(plan, package_root, key, *, reference_manifest=None):
    import hashlib
    import av
    import numpy as np
    if not re.fullmatch('REDACTED_805', key):
        raise ProjectControlError('REDACTED_806')
    raw = (Path(package_root) / 'QA' / 'REDACTED_807' / (key + 'REDACTED_337')).read_bytes()
    if hashlib.sha256(raw).hexdigest() != key:
        raise ProjectControlError('REDACTED_808')
    req = json.loads(raw)
    pk = plan['packaging']
    clock = pk['performance']['caption_clock']
    repair = req.get('dialogue_repair') or pk.get('dialogue_repair')
    heard = None
    if repair:
        pk['dialogue_repair'] = repair
        voice = plan['nodes'][0]['voice']
        heard = _dialogue_repair_path(plan, voice['pre_generated_path'])
        ranges = _recovered_ranges([(c['start_us'], c['end_us']) for c in clock], [c['text'] for c in clock], repair, voice['playback_rate'])
        for c, (a, b) in zip(clock, ranges, strict=True):
            c.update(start_us=a, end_us=b)
    spans = plan['visual_program']['spans']
    for view in req.get('frame_choices', []):
        matches = [s for s in spans if s['visual_span_id'] == view['span'] and s['visual_candidate_id'] == view['candidate']]
        if len(matches) != 1 or matches[0].get('framing_keyframes'):
            raise ProjectControlError('REDACTED_809')
        span = matches[0]
        from scripts.visual_framing import composition_covers_source
        clip = view['clip']
        if span['framing']['subject'] != 'food_or_preparation_action' or set(clip) != {'scale_x', 'scale_y', 'transform_x', 'transform_y'} or clip['scale_x'] != clip['scale_y'] or (not composition_covers_source(dict(clip, scale=clip['scale_x']), span['source_dimensions'])):
            raise ProjectControlError('REDACTED_810')
        span['clip_settings'] = clip
    catalog = json.loads(Path(pk['material_catalog']['path']).read_text('utf-8-sig'))

    def boundary(span, end):
        pts = int(span['source_end_us' if end else 'source_start_us'])
        with av.open(span['source_path']) as c:
            c.streams.video[0].thread_count = 2
            c.seek(max(0, pts - 160000))
            last = None
            for f in c.decode(video=0):
                now = round(f.time * 1000000.0)
                if end and now >= pts:
                    break
                last = f
                if not end and now >= pts:
                    break
            if last is None:
                raise ProjectControlError('REDACTED_811')
            return np.rot90(last.reformat(width=54 if last.width < last.height else 96, height=96 if last.width < last.height else 54, format='rgb24').to_ndarray(), last.rotation // 90).astype('f')
    rows = []
    lo = 0
    voice_words = {}
    voices = {}
    for item in req['cues']:
        stop = item['stop']
        group = clock[lo:stop]
        if not group or ''.join((c['text'] for c in group)) != item['sentence']:
            raise ProjectControlError('REDACTED_812')
        lo = stop
        left, right = (group[0]['start_us'], group[-1]['end_us'])
        cue = next((c for c in group if item.get('word') and item['word'] in c['text']), None)
        if cue is None:
            raise ProjectControlError('REDACTED_813')
        caption_start = cue['start_us']
        node = cue.get('node', 0)
        if node not in voice_words:
            voice_words[node] = _accent_voice_words(plan, node, package_root)
        target = _accent_word_target(voice_words[node], cue, item['word'])
        anchor = target[0] if target else caption_start
        reserve = item.get('effect_duration_us', 100000)
        if type(reserve) is not int or reserve < 100000 or reserve > right - left:
            raise ProjectControlError('REDACTED_814')
        latest = right - reserve
        when = min(anchor, latest) if target and latest >= left else caption_start
        best = req['model']['threshold']
        for a, b in zip(spans, spans[1:]):
            t = b['timeline_start_us']
            if left <= t <= latest and abs(t - anchor) <= req['model']['radius']:
                x, y = (boundary(a, True), boundary(b, False))
                if x.shape == y.shape:
                    score = float(abs(x - y).mean())
                    if score >= best:
                        best, when = (score, t)
        sound = catalog['sound_effects'][item['sound']]
        effect = catalog['native_effects'][item['effect']]
        resource = effect['effect_resource']
        if not expressive_effect_resource(effect) or resource['category'] != 'video_effect' or (not (Path(resource['path']) / 'config.json').is_file()):
            raise ProjectControlError('REDACTED_815')
        with av.open(sound['path'], metadata_errors='replace') as c:
            res = av.AudioResampler(format='flt', layout='mono', rate=16000)
            w = np.concatenate([s.to_ndarray().ravel() for f in c.decode(audio=0) for s in res.resample(f)])
        energy = np.sqrt(np.convolve(w ** 2, np.ones(160) / 160, 'valid'))
        peak = int((np.argmax(energy - np.r_[np.zeros(160), energy[:-160]]) + 80) * 62.5)
        start = max(left, when - min(peak, 140000))
        trim = max(0, peak - max(when - start, 5000))
        length = int(min(right - start, len(w) * 62.5 - trim - 3000, item['length']))
        if length < 70000 or start + length <= when:
            raise ProjectControlError('REDACTED_816' + item['word'])
        volume = item['volume']
        if req.get('balance_with_voice') and (not item.get('volume_locked')):
            voice = plan['nodes'][node]['voice']
            segment = plan['audio_program']['segments'][node]
            if voice.get('mode') == 'tts' and segment.get('mode') == 'tts' and (segment['timeline_start_us'] <= start < start + length <= segment['timeline_end_us']):
                from scripts.aheng_expression_probe import _audio
                if node not in voices:
                    voice_input = dict(voice, path=str(heard)) if heard else voice
                    voices[node] = _audio(voice_input) * float(voice.get('volume', 1.0))
                relative = start - segment['timeline_start_us']
                scale = 0.016 * float(voice.get('playback_rate', 1.0))
                speech = voices[node][round(relative * scale):round((relative + length) * scale)]
                clip = w[round(trim * 0.016):round((trim + length) * 0.016)]
                volume = _audible_accent(speech, clip, volume)
        rows.append(dict(word=item['word'], left=left, right=right, caption_start=caption_start, **{'spoken_word_us': target[0], 'spoken_token': target[1]} if target else {}, color=item['color'], land_us=when, sound=dict(path=sound['path'], start_us=start, source_start_us=trim, duration_us=length, volume=volume, peak_us=peak, selection={'catalog_id': catalog['catalog_id'], 'material_id': sound['material_id']}), effect=dict(name=effect['name'], start_us=when, duration_us=min(right - when, item['length']), effect_resource=resource)))
    if lo != len(clock):
        raise ProjectControlError('REDACTED_817')
    previous = pk.get('sentence_accents', {})
    pk['sentence_accents'] = dict(identity=key, rows=rows, title_binding_version=2, caption_locked_titles=req.get('caption_locked_titles', False))
    if req.get('expression_model'):
        if len(plan['nodes']) != 1:
            segments = plan['audio_program']['segments']
            if len(segments) != len(plan['nodes']) or not segments or segments[0]['timeline_start_us'] != 0 or any((a['timeline_end_us'] != b['timeline_start_us'] for a, b in zip(segments, segments[1:]))):
                raise ProjectControlError('REDACTED_818')
            for c in clock:
                i = c['node']
                if not (0 <= i < len(segments) and segments[i]['timeline_start_us'] <= c['start_us'] < c['end_us'] <= segments[i]['timeline_end_us']):
                    raise ProjectControlError('REDACTED_819')
            pk['sentence_accents']['node_ranges'] = [{'start_us': x['timeline_start_us'], 'end_us': x['timeline_end_us']} for x in segments]
        for row, cue in zip(rows, req['cues'], strict=True):
            row['expression'] = cue['expression']
            if 'effect_parameters' in cue:
                row['effect']['effect_parameters'] = copy.deepcopy(cue['effect_parameters'])
            if 'effect_duration_us' in cue:
                duration = cue['effect_duration_us']
                if type(duration) is not int or not 100000 <= duration <= row['right'] - row['land_us']:
                    raise ProjectControlError('REDACTED_814')
                row['effect']['duration_us'] = duration
            if not row['expression'].get('aim') or not row['expression'].get('reference'):
                raise ProjectControlError('REDACTED_820')
        pk['sentence_accents']['expression_model'] = req['expression_model']
        if 'spoken_layers' in req:
            pk['sentence_accents']['spoken_layers'] = _bind_spoken_layers(plan, req, catalog, reference_manifest)
        elif previous.get('spoken_layers') and (not req.get('restore_title_snapshot_sha256')):
            pk['sentence_accents']['spoken_layers'] = copy.deepcopy(previous['spoken_layers'])
        if previous.get('expression_model'):
            retained = pk['native_templates']
            recovery = req.get('restore_title_snapshot_sha256')
            if recovery:
                retained = previous['source_templates']
                digest = hashlib.sha256(json.dumps(retained, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
                if digest != recovery:
                    raise ProjectControlError('REDACTED_821')
            pk['sentence_accents'].update(retained_titles=copy.deepcopy(retained), retained_clock=copy.deepcopy(clock))
            pk['sentence_accents']['source_templates'] = copy.deepcopy(previous['source_templates'])
            pk['sentence_accents']['source_sfx'] = copy.deepcopy(previous['source_sfx'])
        else:
            pk['sentence_accents']['source_templates'] = copy.deepcopy(pk['native_templates'])
            pk['sentence_accents']['source_sfx'] = copy.deepcopy(pk['sfx'])
        if req.get('caption_contrast'):
            pk['sentence_accents']['fit_caption_width'] = True
        spec = plan['captions']
        for style in [spec] + [z['style'] for k in ('phrase_bindings', 'animation_bindings') for z in spec.get(k, [])]:
            style.setdefault('clip_settings', {}).update(transform_x=0.0, transform_y=-0.209)
            style.pop('text_animations', None)
            if req.get('caption_contrast'):
                style['clip_settings']['transform_y'] = -0.266
                style['border'] = dict(alpha=0.94, width=24, color=[0.06, 0.035, 0.015])
                style.setdefault('style', {})['size'] = min(style.get('style', {}).get('size', 13.5), 13.5)
        for mark in rows:
            _apply_quiet_caption_style(spec, clock, mark, pk['sentence_accents'].get('node_ranges'))

def build_from_plan(plan_path: str | Path, *, history_root: str | Path, project_factory: Callable[..., Any] | None=None, draft_module: Any=None, package_gate: Callable[[Path, str], Any] | None=None, project_registrar: Callable[[str, str, Path, Path], Any] | None=None, parent_audit: dict[str, Any] | None=None) -> tuple[DraftTransaction, dict[str, Any]]:
    parent_validated = isinstance(parent_audit, dict)
    plan, base_dir = _load_parent_audited_plan(plan_path, parent_audit) if parent_validated else _read_plan(plan_path)
    package_spec = plan['package']
    package_root = Path(str(package_spec['root'])).expanduser()
    if not package_root.is_absolute():
        package_root = (base_dir / package_root).resolve()
    else:
        package_root = package_root.resolve()
    if not package_root.is_dir():
        raise ProjectControlError(f'REDACTED_365{package_root}')
    plan_file = Path(plan_path).resolve()
    expected_plan = (package_root / 'REDACTED_336' / f"{package_spec['slot']}REDACTED_337").resolve()
    if plan_file != expected_plan:
        raise ProjectControlError(f'REDACTED_366{expected_plan}REDACTED_367{plan_file}')
    validated_materials: dict[str, Any] | None = None
    validated_story: dict[str, Any] | None = None
    validated_copy: dict[str, Any] | None = None
    upstream_documents: dict[tuple[str, str], dict[str, Any]] | None = None
    if not parent_validated:
        try:
            from scripts.aheng_stage_contracts import assert_current_stage, locked_script_source
        except ImportError:
            from aheng_stage_contracts import assert_current_stage, locked_script_source
        slot = str(package_spec['slot']).strip().upper()
        validated_materials = _read_required_json(package_root / 'REDACTED_98' / 'materials.json', 'materials')
        validated_copy = _read_required_json(package_root / 'REDACTED_90' / f'{slot}_copy.json', 'copy')
        if not locked_script_source(validated_copy):
            validated_story = _read_required_json(package_root / 'REDACTED_98' / f'{slot}_story.json', 'story')
        upstream_documents = {('materials_raw', 'A'): validated_materials, ('materials', 'A'): validated_materials, ('copy', slot): validated_copy, ('execution', slot): plan}
        if validated_story is not None:
            upstream_documents['direction', slot] = validated_story
        validate_plan(plan, validated_story=validated_story, validated_copy=validated_copy, validated_materials=validated_materials, copy_receipt_prevalidated=True)
        assert_current_stage(package_root, 'execution', slot, upstream_documents=upstream_documents)
    gate = package_gate or _production_gate
    try:
        active_package = gate(package_root, 'build')
    except Exception as exc:
        raise ProjectControlError(f'REDACTED_822{exc}') from exc
    if isinstance(active_package, dict):
        active_name = str(active_package.get('name', '')).strip()
        if active_name and active_name != str(package_spec['name']).strip():
            raise ProjectControlError(f"REDACTED_823{package_spec['name']} != {active_name}")
    if not parent_validated:
        _validate_current_content_chain(plan, package_root, validated_materials=validated_materials, validated_story=validated_story, validated_copy=validated_copy, upstream_documents=upstream_documents)
    _preflight_asset_paths(plan, base_dir)
    from .preserved_voice import completed_original_voice_assets
    preserved_original_voices = completed_original_voice_assets(plan, record=active_package)
    project_spec = plan['project']
    visual_layout = resolve_visual_layout(project_spec.get('visual_layout'), default=DUAL_TRACK)
    drafts_root = Path(str(project_spec['drafts_root'])).expanduser()
    if not drafts_root.is_absolute():
        drafts_root = (base_dir / drafts_root).resolve()
    else:
        drafts_root = drafts_root.resolve()
    project_name = str(project_spec['name']).strip()
    draft_dir = drafts_root / project_name
    recovered = recover_interrupted_new_project(draft_dir, history_root=history_root, label=f'REDACTED_824{project_name}')
    if draft_dir.exists():
        raise ProjectControlError(f'REDACTED_825{draft_dir}')
    if project_factory is None or draft_module is None:
        resolved_factory, resolved_draft = _resolve_runtime()
        project_factory = project_factory or resolved_factory
        draft_module = draft_module or resolved_draft
    tracks = dict(DEFAULT_TRACKS)
    result: dict[str, Any] = {}
    if recovered is not None:
        result['REDACTED_826'] = {'transaction_id': recovered.transaction_id, 'transaction_dir': str(recovered.directory)}
    caption_timeline: list[dict[str, Any]] = []
    caption_cards = []
    caption_segments = []
    visual_proxies: list[dict[str, Any]] = []
    expression_sound_media: list[dict[str, Any]] = []
    synchronized_visual_segments: set[str] = set()

    def build() -> None:
        native_privacy_effects: list[dict[str, Any]] = []
        project = project_factory(project_name, width=int(project_spec.get('width', 1080)), height=int(project_spec.get('height', 1920)), drafts_root=str(drafts_root), overwrite=False)
        if project_spec.get('preserved_outro_source') is not None:
            document, prior_result = load_preserved_outro_document(plan)
            saved = project.save()
            if Path(str(saved['draft_path'])).resolve() != draft_dir.resolve():
                raise ProjectControlError('REDACTED_827')
            write_mirrored_project(draft_dir, document)
            _write_draft_index_cover(draft_dir, plan, base_dir)
            draft_index = _finalize_plain_draft_index_metadata(draft_dir)
            result.update(copy.deepcopy(prior_result))
            for key in ('transaction_dir', 'build_result_path', 'inspection', 'plan', 'registered'):
                result.pop(key, None)
            result.update(project=project_name, draft_path=str(draft_dir), draft_index=draft_index, body_duration_us=int(document['duration']), total_duration_us=int(document['duration']), preserved_body_from=str(project_spec['preserved_outro_source']['draft']))
            return
        execution_assets_dir = package_root / 'REDACTED_231' / 'REDACTED_828' / project_name
        cursor = 0
        body_duration = 0
        node_ranges: list[dict[str, Any]] = []
        aroll_ids: set[str] = set()
        outro_ids: set[str] = set()
        caption_count = 0
        visual_count = 0
        planned_visual_count = 0
        original_voice_nodes = 0
        tts_backends: set[str] = set()
        tts_delivery: list[dict[str, Any]] = []
        original_voice_onset_audits: list[dict[str, Any]] = []
        realized_source_ranges: dict[str, list[tuple[int, int, str]]] = {}
        built_visuals: dict[str, dict[str, Any]] = {}
        native_visual_program = plan.get('visual_program') if isinstance(plan.get('visual_program'), dict) else None
        rhythm = _require_object(plan['rhythm'], 'rhythm')
        caption_spec = _require_object(plan.get('captions', {}), 'captions')
        for node_index, node in enumerate(plan['nodes']):
            node_caption_override = _require_object(node.get('caption', {}), f'REDACTED_167{node_index}REDACTED_829')
            node_caption_spec = {**caption_spec, **node_caption_override}
            caption_mode = str(node_caption_spec.get('mode', 'plain'))
            voice_spec = node['voice']
            playback_rate = _playback_rate(voice_spec.get('playback_rate'), f'REDACTED_167{node_index}REDACTED_265')
            information_hold_us = int(node.get('information_hold_us', 0))
            if voice_spec['mode'] == 'tts':
                minimum_tts_chars_per_second = _tts_minimum_chars_per_second(str(voice_spec.get('speaker', '')), str(voice_spec.get('backend', '')))
                temp_dir = execution_assets_dir
                pre_generated = str(voice_spec.get('pre_generated_path', '')).strip()
                pre_generated_groups = [str(item).strip() for item in voice_spec.get('pre_generated_group_paths', [])]
                group_delivery_metrics: list[dict[str, Any]] = []
                target_units = int(voice_spec['target_units'])
                rhythm_target_duration_us = _duration_for_rhythm_units(rhythm, target_units)
                planned_duration_us = int(voice_spec.get('duration_us', rhythm_target_duration_us))
                if pre_generated_groups:
                    group_assets = [_resolve_path(item, base_dir, f'REDACTED_167{node_index}REDACTED_329{group_index}]') for group_index, item in enumerate(pre_generated_groups)]
                    tts_asset = temp_dir / f'tts_grouped_{node_index:03d}REDACTED_163'
                    normalized_groups = _assemble_pre_generated_tts_groups(group_assets, tts_asset, int(voice_spec.get('inter_group_pause_us', 100000)), node_index)
                    for group_index, (group_text, group_asset) in enumerate(zip(voice_spec['thought_groups'], normalized_groups)):
                        group_duration_us = _probe_media_duration_us(group_asset)
                        group_delivery_metrics.append({'group': group_index, 'path': str(group_asset), 'duration_us': group_duration_us, **_measure_tts_delivery(str(group_text), group_duration_us, _probe_max_internal_silence_us(group_asset, group_duration_us), minimum_tts_chars_per_second)})
                    actual_duration_us = _probe_media_duration_us(tts_asset)
                    voice = project.add_audio_safe(str(tts_asset), start_time=cursor, duration=actual_duration_us, track_name=tracks['voice'])
                    backend = str(voice_spec['backend'])
                elif pre_generated:
                    tts_asset = _resolve_path(pre_generated, base_dir, f'REDACTED_167{node_index}REDACTED_328')
                    actual_duration_us = _probe_media_duration_us(tts_asset)
                    voice = project.add_audio_safe(str(tts_asset), start_time=cursor, duration=actual_duration_us, track_name=tracks['voice'])
                    backend = str(voice_spec['backend'])
                else:
                    before_tts = {path.resolve() for path in temp_dir.glob('REDACTED_183') if path.is_file()}
                    voice, backend = project.add_tts_intelligent(str(node['text']).replace('REDACTED_262', 'REDACTED_89'), speaker=str(voice_spec['speaker']), start_time=cursor, track_name=tracks['voice'], tts_backend=str(voice_spec['backend']), allow_fallback=False, return_backend=True, rate_percent=int(voice_spec.get('rate_percent', 0)), thought_groups=voice_spec.get('thought_groups'), inter_group_pause_us=int(voice_spec.get('inter_group_pause_us', 100000)))
                if voice is None or voice.source_timerange is None:
                    raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_830')
                if not pre_generated and (not pre_generated_groups):
                    tts_asset = _new_tts_asset(temp_dir, before_tts, node_index)
                    actual_duration_us = _probe_media_duration_us(tts_asset)
                temp_dir.mkdir(parents=True, exist_ok=True)
                tts_asset = _process_final_voice_audio(_dialogue_repair_path(plan, tts_asset), temp_dir / f'tts_{node_index:03d}{FINAL_VOICE_CLEAN_SUFFIX}', round(planned_duration_us * playback_rate) if native_visual_program is not None else actual_duration_us)
                tts_asset = _pad_reviewed_tts(plan, tts_asset)
                actual_duration_us = _probe_media_duration_us(tts_asset)
                voice.material_instance.path = str(tts_asset)
                voice.material_instance.material_name = tts_asset.name
                voice.material_instance.duration = actual_duration_us
                delivery_metrics = _measure_tts_delivery(str(node['text']), actual_duration_us, _probe_max_internal_silence_us(tts_asset, actual_duration_us), minimum_tts_chars_per_second)
                duration_us = planned_duration_us if native_visual_program is not None else round(actual_duration_us / playback_rate)
                voice.speed.speed = playback_rate
                voice.source_timerange.duration = actual_duration_us
                voice.target_timerange.duration = duration_us
                voice.change_pitch = False
                tts_backends.add(str(backend))
                tts_delivery.append({'node': node_index, 'path': str(tts_asset), 'planned_duration_us': planned_duration_us, 'rhythm_target_duration_us': rhythm_target_duration_us, 'actual_duration_us': actual_duration_us, 'timeline_duration_us': duration_us, 'speed': playback_rate, 'generation_rate_percent': int(voice_spec.get('rate_percent', 0)), 'thought_group_metrics': group_delivery_metrics, **delivery_metrics, 'passed': True})
            elif voice_spec['mode'] == 'location_sound':
                duration_us = int(voice_spec['duration_us'])
                voice = _add_location_sound_to_fixed_track(project, draft_module, _resolve_path(voice_spec['path'], base_dir, f'REDACTED_167{node_index}REDACTED_327'), audio_root=execution_assets_dir, node_index=node_index, source_start_us=int(voice_spec['source_start_us']), duration_us=duration_us, target_start_us=cursor, track_name=tracks['voice'])
            elif voice_spec['mode'] == 'silent':
                duration_us = _silent_node_duration(voice_spec, rhythm)
                voice = None
            elif voice_spec['mode'] == 'audio':
                voice_path = _resolve_path(voice_spec['path'], base_dir, f'REDACTED_167{node_index}REDACTED_327')
                duration_us = int(voice_spec['duration_us'])
                voice = project.add_audio_safe(str(voice_path), start_time=cursor, duration=duration_us, track_name=tracks['voice'])
                if voice is None:
                    raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_831{voice_path}')
            else:
                duration_us = int(voice_spec['duration_us'])
                original_voice_nodes += 1
                source_ranges = voice_spec.get('source_ranges') or []
                first_source_range = source_ranges[0] if source_ranges else {}
                onset_protection = first_source_range.get('onset_protection')
                if not isinstance(onset_protection, dict):
                    raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_832')
                carrier_path = _resolve_path(voice_spec['path'], base_dir, f'REDACTED_167{node_index}REDACTED_327')
                voice = _add_original_voice_to_fixed_track(project, draft_module, carrier_path, audio_root=execution_assets_dir, node_index=node_index, source_start_us=int(voice_spec['source_start_us']), source_duration_us=sum((int(item['source_end_us']) - int(item['source_start_us']) for item in voice_spec['source_ranges'])) if voice_spec.get('source_ranges') else round(duration_us * playback_rate), source_ranges=source_ranges, timeline_duration_us=duration_us, playback_rate=playback_rate, target_start_us=cursor, track_name=tracks['voice'], expected_text=str(node['text']), onset_protection=onset_protection, onset_audits=original_voice_onset_audits, voice_resolution=voice_spec.get('voice_resolution'), pause_cleanup=voice_spec.get('pause_cleanup'), preserved_voice=preserved_original_voices.get(node_index))
                if native_visual_program is None:
                    carrier_visual = next((visual for visual in node['visuals'] if visual['role'] == 'speaker_base'))
                    carrier_duration_us = duration_us
                    carrier_display_path, carrier_display_start, carrier_proxy = _prepare_visual_proxy(carrier_path, carrier_visual, package_root=package_root, project_width=int(project_spec.get('width', 1080)), project_height=int(project_spec.get('height', 1920)), source_start_us=int(voice_spec['source_start_us']), duration_us=carrier_duration_us, tag=f"{package_spec['slot']}_node{node_index}_speaker")
                    if carrier_proxy is not None:
                        visual_proxies.append(carrier_proxy)
                    carrier = project.add_clip(str(carrier_display_path), source_start=carrier_display_start, duration=carrier_duration_us, target_start=cursor, track_name=tracks['aroll'])
                    if carrier is None:
                        raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_833{carrier_path}')
                    carrier.volume = 0.0
                    _apply_visual_clip_settings(carrier, carrier_visual, draft_module, imported_path=carrier_display_path, project_width=int(project_spec.get('width', 1080)), project_height=int(project_spec.get('height', 1920)))
                    carrier.render_index = 0
                    aroll_ids.add(str(carrier.material_id))
                    _apply_native_color_adjustments(carrier, _require_object(carrier_visual.get('color_grade'), 'visual.color_grade'), draft_module, speed_curve=carrier_visual.get('speed_curve'))
            if voice is not None:
                voice.volume = float(voice_spec.get('volume', 1.0))
            voice_duration_us = duration_us
            node_duration_us = voice_duration_us + information_hold_us
            node_ranges.append(_node_range(cursor, node_duration_us, voice_duration_us, voice_mode=str(voice_spec['mode'])))
            if voice_spec['mode'] in {'tts', 'original'} and node.get('show_caption', True) is False:
                raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_834')
            pieces = _validated_node_caption_pieces(node, preserve_punctuation=bool(node_caption_spec.get('preserve_punctuation', False)))
            joint_rows = spoken_layer_items(plan, node_index)
            caption_ranges = _display_caption_unit_ranges(node, duration_us, preserve_punctuation=bool(node_caption_spec.get('preserve_punctuation', False)), base_dir=base_dir, plan=plan, node_index=node_index) if pieces else []
            for piece_index, (piece, (start_us, end_us)) in enumerate(zip(pieces, caption_ranges, strict=True)):
                piece_start = cursor + start_us
                piece_end = cursor + end_us
                if (start_us, end_us) in joint_rows:
                    item = joint_rows.pop((start_us, end_us))
                    clock = dict(start_us=piece_start, end_us=piece_end, text=piece, node=node_index, piece_index=piece_index)
                    add_joint_caption(project, draft_module, item, clock, base_dir=base_dir, track_name=tracks['captions'])
                    caption_timeline.append(clock)
                    caption_count += 1
                    continue
                piece_caption_spec = ordinary_caption_piece_spec(node_caption_spec, node_index, start_us, end_us, piece)
                for mark in plan.get('packaging', {}).get('sentence_accents', {}).get('rows', []):
                    word = mark['word']
                    if piece_start <= mark['caption_start'] < piece_end and word in piece:
                        piece_caption_spec = copy.deepcopy(piece_caption_spec)
                        piece_caption_spec['emphasis_range'] = dict(start=piece.index(word), end=piece.index(word) + len(word), text_length=len(piece), color=mark['color'], scale=1.0 if mark.get('expression', {}).get('quiet_caption') else 1.12)
                if plan.get('packaging', {}).get('sentence_accents', {}).get('fit_caption_width'):
                    piece_caption_spec = copy.deepcopy(piece_caption_spec)
                    focus = piece_caption_spec.get('emphasis_range') or {}
                    width = len(piece) + (focus.get('end', 0) - focus.get('start', 0)) * (focus.get('scale', 1) - 1)
                    style = piece_caption_spec.setdefault('style', {})
                    style['size'] = min(style.get('size', 13.5), 125 / max(1, width))
                kwargs = ordinary_caption_native_kwargs(piece_caption_spec, base_dir, draft_module)
                if 'font' in piece_caption_spec:
                    font_value = project._resolve_enum(draft_module.FontType, str(piece_caption_spec['font']))
                    if font_value is None:
                        raise ProjectControlError(f"REDACTED_835{node_caption_spec['font']}")
                    kwargs['font'] = font_value
                if 'style' in piece_caption_spec:
                    style_spec = _require_object(piece_caption_spec['style'], 'captions.style')
                    kwargs['style'] = draft_module.TextStyle(**style_spec)
                if 'border' in piece_caption_spec:
                    border_spec = _require_object(piece_caption_spec['border'], 'captions.border')
                    kwargs['border'] = draft_module.TextBorder(**border_spec)
                if 'clip_settings' in piece_caption_spec:
                    clip_spec = _require_object(piece_caption_spec['clip_settings'], 'captions.clip_settings')
                    kwargs['clip_settings'] = draft_module.ClipSettings(**clip_spec)
                if 'anim_in' in node_caption_spec:
                    kwargs['anim_in'] = str(node_caption_spec['anim_in'])
                    if 'anim_in_duration_us' in node_caption_spec:
                        kwargs['anim_in_duration'] = int(node_caption_spec['anim_in_duration_us'])
                if 'anim_out' in node_caption_spec:
                    kwargs['anim_out'] = str(node_caption_spec['anim_out'])
                    if 'anim_out_duration_us' in node_caption_spec:
                        kwargs['anim_out_duration'] = int(node_caption_spec['anim_out_duration_us'])
                if caption_mode == 'styled':
                    style_id = str(node_caption_spec.get('style_id', '')).strip()
                    resource_root = _resolve_dir(node_caption_spec.get('resource_root', ''), base_dir, 'captions.resource_root')
                    if not (resource_root / style_id).is_dir():
                        raise ProjectControlError(f'REDACTED_836{resource_root / style_id}')
                    with _caption_resource_lock(style_id):
                        caption_segment = project.add_styled_text(piece, style_id=style_id, resource_root=resource_root, start_time=piece_start, duration=piece_end - piece_start, track_name=tracks['captions'], **kwargs)
                elif caption_mode == 'plain':
                    caption_segment = project.add_text_simple(piece, start_time=piece_start, duration=piece_end - piece_start, track_name=tracks['captions'], **kwargs)
                else:
                    raise ProjectControlError('REDACTED_837')
                apply_native_text_animations(caption_segment, piece_caption_spec, piece_end - piece_start, draft_module, base_dir=base_dir, fit_caption_window=True)
                if project_spec.get('joint_ink_layout') == 'measured_v1':
                    movable = caption_mode == 'plain' and project_spec.get('caption_clearance') == 'sampled_v1' and (not project_spec.get('no_narration')) and (not node_caption_spec.get('anim_in')) and (not node_caption_spec.get('anim_out'))
                    caption_cards.append((piece_start, piece_end, piece, dict(piece_caption_spec, auto_clear_subjects=movable)))
                    caption_segments.append(caption_segment)
                caption_timeline.append({'start_us': piece_start, 'end_us': piece_end, 'text': piece, 'node': node_index, 'piece_index': piece_index})
                caption_count += 1
            if joint_rows:
                raise ProjectControlError('REDACTED_890')
            node_end = cursor + node_duration_us
            if native_visual_program is not None:
                visual_items = []
            elif voice_spec['mode'] == 'original':
                planned_visual_count += len(node['visuals'])
                visual_count += 1
                visual_items = [(visual, int(visual['duration_us']), cursor + int(visual.get('offset_us', 0))) for visual in node['visuals'] if visual['role'] == 'proof']
            else:
                planned_visual_count += len(node['visuals'])
                source_capacities_us = None
                if voice_spec['mode'] == 'tts':
                    source_capacities_us = [_probe_media_duration_us(_resolve_path(visual['path'], base_dir, f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_330')) - int(visual.get('source_start_us', 0)) for visual_index, visual in enumerate(node['visuals'])]
                if voice_spec['mode'] == 'tts' and group_delivery_metrics:
                    realized_durations = _group_aligned_unit_durations([str(visual['semantic_unit']) for visual in node['visuals']], [str(item) for item in voice_spec['thought_groups']], [int(item['duration_us']) for item in group_delivery_metrics], int(voice_spec.get('inter_group_pause_us', 100000)), duration_us, label=f'REDACTED_167{node_index}REDACTED_838')
                    realized_durations[-1] += information_hold_us
                    if any((realized > capacity for realized, capacity in zip(realized_durations, source_capacities_us or [], strict=True))):
                        raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_839')
                else:
                    realized_durations = _realized_visual_durations(node['visuals'], node_duration_us, node_index, allow_tail_extension=voice_spec['mode'] == 'tts', source_capacities_us=source_capacities_us)
                visual_items = []
                running_start = cursor
                for visual, clip_duration in zip(node['visuals'], realized_durations, strict=True):
                    visual_items.append((visual, clip_duration, running_start))
                    running_start += clip_duration
                if running_start != node_end:
                    raise ProjectControlError(f'REDACTED_167{node_index}REDACTED_840')
            for visual_index, (visual, clip_duration, target_start) in enumerate(visual_items):
                source_path = _resolve_path(visual['path'], base_dir, f'REDACTED_167{node_index}REDACTED_282{visual_index}REDACTED_330')
                source_start = int(visual.get('display_source_start_us', visual.get('source_start_us', 0)))
                display_path, display_source_start, proxy_evidence = _prepare_visual_proxy(source_path, visual, package_root=package_root, project_width=int(project_spec.get('width', 1080)), project_height=int(project_spec.get('height', 1920)), source_start_us=source_start, duration_us=clip_duration, tag=f"{package_spec['slot']}_node{node_index}_visual{visual_index}")
                if proxy_evidence is not None:
                    visual_proxies.append(proxy_evidence)
                visual_role = str(visual['role'])
                target_track = tracks['aroll'] if visual_layout == SINGLE_TRACK or visual_role == 'aroll' else tracks['broll']
                segment = project.add_clip(str(display_path), source_start=display_source_start, duration=clip_duration, target_start=target_start, track_name=target_track)
                if segment is None:
                    raise ProjectControlError(f'REDACTED_841{source_path}')
                segment.volume = float(visual.get('volume', 0.0)) if visual.get('audio_policy') == 'visible_ambience' else 0.0
                if visual_role == 'aroll' and voice_spec.get('mode') == 'original':
                    synchronized_visual_segments.add(segment.segment_id)
                _apply_visual_clip_settings(segment, visual, draft_module, imported_path=display_path, project_width=int(project_spec.get('width', 1080)), project_height=int(project_spec.get('height', 1920)))
                segment.render_index = 0 if visual_layout == SINGLE_TRACK or visual_role == 'aroll' else 1
                if visual_layout == SINGLE_TRACK or visual_role == 'aroll':
                    aroll_ids.add(str(segment.material_id))
                _apply_native_color_adjustments(segment, _require_object(visual.get('color_grade'), 'visual.color_grade'), draft_module, speed_curve=visual.get('speed_curve'))
                visual_count += 1
            body_duration = node_end
            if node_index < len(plan['nodes']) - 1:
                cursor = _next_spoken_node_start(node_end, rhythm)
        if native_visual_program is not None:
            if int(native_visual_program.get('duration_us', -1)) != body_duration:
                raise ProjectControlError('REDACTED_842')
            native_schedule = compile_visual_runtime_schedule(plan)
            if visual_layout == SINGLE_TRACK:
                from .reiyo_frame_clock import omit_zero_frame_speaker_fragments
                protected_span_ids = {binding.get('visual_span_id') for binding in (*native_visual_program.get('privacy_effects', []), *plan.get('packaging', {}).get('transitions', []), *[binding for node in plan['nodes'] for field in ('editing_material_bindings', 'REDACTED_843', 'editing_picture_fades', 'editing_framing_curves', 'editing_color_curves') for binding in node.get(field, [])]) if isinstance(binding, dict) and binding.get('visual_span_id')}
                native_schedule, omitted = omit_zero_frame_speaker_fragments(native_schedule, project.script.fps, protected_span_ids)
                if omitted:
                    result['zero_frame_visual_omissions'] = omitted
            planned_visual_count = len(native_schedule)
            for span_index, runtime_item in enumerate(native_schedule):
                span = runtime_item['span']
                target_start = int(runtime_item['target_start_us'])
                clip_duration = int(runtime_item['duration_us'])
                source_duration = int(runtime_item['source_duration_us'])
                visual_playback_rate = float(runtime_item['playback_rate'])
                source_path = _resolve_path(span['path'], base_dir, f'REDACTED_295{span_index}REDACTED_330')
                source_start = int(runtime_item['source_start_us'])
                if span.get('freeze_frame') is not None:
                    from scripts.aheng_action_retime import extract_native_freeze
                    display_path, proxy_evidence = extract_native_freeze(source_path, span['freeze_frame'], execution_assets_dir / 'REDACTED_685')
                    display_source_start = 0
                else:
                    display_path, display_source_start, proxy_evidence = _prepare_visual_proxy(source_path, span, package_root=package_root, project_width=int(project_spec.get('width', 1080)), project_height=int(project_spec.get('height', 1920)), source_start_us=source_start, duration_us=source_duration, tag=f"{package_spec['slot']}_program_visual{span_index}")
                if proxy_evidence is not None:
                    visual_proxies.append(proxy_evidence)
                segment = project.add_clip(str(display_path), source_start=display_source_start, duration=clip_duration if span.get('freeze_frame') else source_duration, target_start=target_start, track_name=tracks['aroll'] if visual_layout == SINGLE_TRACK or span.get('role') == 'speaker_anchor' else tracks['broll'])
                if segment is None:
                    raise ProjectControlError(f'REDACTED_844{source_path}')
                segment.speed.speed = 1.0 if span.get('freeze_frame') else visual_playback_rate
                if span.get('role') == 'speaker_anchor':
                    synchronized_visual_segments.add(segment.segment_id)
                segment.source_timerange.duration = clip_duration if span.get('freeze_frame') else source_duration
                segment.target_timerange.duration = clip_duration
                if span.get('speed_curve') is not None or span.get('freeze_frame') is not None:
                    synchronized_visual_segments.add(segment.segment_id)
                segment.volume = float(span.get('volume', 0.0)) if span.get('audio_policy') == 'visible_ambience' else 0.0
                applied_clip_settings = _apply_visual_clip_settings(segment, span, draft_module, imported_path=display_path, project_width=int(project_spec.get('width', 1080)), project_height=int(project_spec.get('height', 1920)))
                segment.render_index = 0 if visual_layout == SINGLE_TRACK or span.get('role') == 'speaker_anchor' else 1
                if visual_layout == SINGLE_TRACK or span.get('role') == 'speaker_anchor':
                    aroll_ids.add(str(segment.material_id))
                _apply_native_color_adjustments(segment, _require_object(span.get('color_grade'), 'REDACTED_845'), draft_module, speed_curve=span.get('speed_curve'))
                visual_span_id = str(span.get('visual_span_id', '')).strip()
                if not visual_span_id:
                    raise ProjectControlError(f'REDACTED_295{span_index}REDACTED_846')
                if visual_span_id in built_visuals:
                    raise ProjectControlError(f'REDACTED_847{visual_span_id}')
                privacy_source_rect = None
                if proxy_evidence is not None and proxy_evidence.get('framing_mode') == 'contain_with_blurred_background':
                    original_material = draft_module.VideoMaterial(str(source_path))
                    original_width, original_height = (original_material.width, original_material.height)
                    if _video_rotation_degrees(source_path) % 180:
                        original_width, original_height = (original_height, original_width)
                    canvas_width = int(project_spec.get('width', 1080))
                    canvas_height = int(project_spec.get('height', 1920))
                    fit = min(canvas_width / original_width, canvas_height / original_height)
                    content_width, content_height = (original_width * fit, original_height * fit)
                    privacy_source_rect = {'x': (canvas_width - content_width) / (2 * canvas_width), 'y': (canvas_height - content_height) / (2 * canvas_height), 'width': content_width / canvas_width, 'height': content_height / canvas_height}
                built_visuals[visual_span_id] = {'segment_id': segment.segment_id, 'track_name': tracks['aroll'] if visual_layout == SINGLE_TRACK or span.get('role') == 'speaker_anchor' else tracks['broll'], 'REDACTED_695': privacy_source_rect, 'display_path': str(display_path), 'display_source_start_us': display_source_start, 'timeline_start_us': target_start, 'timeline_end_us': target_start + clip_duration, 'playback_rate': visual_playback_rate, 'source_start_us': source_start, 'source_timeline_mapping': build_source_timeline_mapping({'timeline_start_us': target_start, 'timeline_end_us': target_start + clip_duration, 'source_start_us': source_start, 'source_end_us': source_start + source_duration, **({'speed_curve': copy.deepcopy(span['speed_curve'])} if span.get('speed_curve') else {})}), 'clip_settings': applied_clip_settings, 'framing_keyframes': copy.deepcopy(span.get('framing_keyframes', [])), 'speed_curve': copy.deepcopy(span.get('speed_curve'))}
                visual_count += 1
        packaging = plan.get('packaging', {})
        bilingual_serif_title_count = 0
        for item_index, item in enumerate(_require_list(packaging.get('bilingual_serif_titles', []), 'packaging.bilingual_serif_titles')):
            item = _require_object(item, f'REDACTED_848{item_index}]')
            node_index = item.get('node')
            if isinstance(node_index, bool) or not isinstance(node_index, int) or (not 0 <= node_index < len(node_ranges)):
                raise ProjectControlError(f'REDACTED_848{item_index}REDACTED_317')
            zh = str(item.get('zh', '')).strip()
            en = str(item.get('en', '')).strip()
            if not zh or not en:
                raise ProjectControlError(f'REDACTED_848{item_index}REDACTED_849')
            node_range = node_ranges[node_index]
            offset_us = max(0, int(item.get('offset_us', 0)))
            available_us = int(node_range['duration_us']) - offset_us
            duration_us = min(int(item.get('duration_us', 1800000)), available_us)
            if duration_us <= 0:
                raise ProjectControlError(f'REDACTED_848{item_index}REDACTED_850')
            font_name = str(item.get('font', 'REDACTED_851'))
            font_value = project._resolve_enum(draft_module.FontType, font_name)
            if font_value is None:
                raise ProjectControlError(f'REDACTED_852{font_name}')
            segment = project.add_text_simple(f'{zh}\n{en}', start_time=int(node_range['start_us']) + offset_us, duration=duration_us, track_name=tracks['bilingual_titles'], font=font_value, style=draft_module.TextStyle(size=float(item.get('size', 8.8)), bold=False, color=(1.0, 1.0, 1.0), align=1), border=draft_module.TextBorder(alpha=0.0, width=0.0), shadow=draft_module.TextShadow(color=(0.0, 0.0, 0.0), alpha=0.58, diffuse=5, distance=2), clip_settings=draft_module.ClipSettings(transform_x=float(item.get('transform_x', 0.0)), transform_y=float(item.get('transform_y', -0.43))))
            if segment is None:
                raise ProjectControlError(f'REDACTED_853{item_index}')
            bilingual_serif_title_count += 1
        accents = packaging.get('sentence_accents', {}).get('rows', [])
        title_sounds = _timed_title_sounds(packaging, node_ranges, accents)
        if packaging.get('action_foley'):
            from scripts.aheng_action_foley import action_sound
            title_sounds.extend(action_sound(plan))
        for audio_kind in ('bgm', 'sfx'):
            sounds = _require_list(packaging.get(audio_kind, []), f'REDACTED_331{audio_kind}')
            if audio_kind == 'sfx' and accents:
                sounds = sounds + [a['sound'] for a in accents]
            if audio_kind == 'sfx' and title_sounds:
                sounds = sounds + title_sounds
            for item in sounds:
                item = _require_object(item, f'REDACTED_331{audio_kind}REDACTED_854')
                media_path = _resolve_path(item['path'], base_dir, f'REDACTED_331{audio_kind}REDACTED_855')
                start_us = _relative_time(item, node_ranges)
                duration_us = int(item.get('duration_us', body_duration - start_us))
                track = tracks['bgm'] if audio_kind == 'bgm' else tracks['sfx']
                accent_sound = audio_kind == 'sfx' and any((item is a['sound'] for a in accents))
                if accent_sound:
                    track += 'REDACTED_787'
                title_sound = audio_kind == 'sfx' and any((item is hit for hit in title_sounds))
                if title_sound:
                    track += 'REDACTED_856'
                sound_media = None
                sfx_selection = item.get('selection', {}) if audio_kind == 'sfx' else {}
                creator_recipe_sfx = isinstance(sfx_selection, dict) and sfx_selection.get('catalog_id') == 'aheng_editing_materials_v1'
                source_start_us = int(item.get('source_start_us', 0))
                if creator_recipe_sfx:
                    available_duration_us = _probe_media_duration_us(media_path) - source_start_us
                    if source_start_us < 0 or available_duration_us <= 0:
                        raise ProjectControlError(f'REDACTED_857{media_path}')
                    duration_us = min(duration_us, available_duration_us)
                if audio_kind == 'sfx' and packaging.get('performance', {}).get('method') == 'reiyo_expression_v1' and (not creator_recipe_sfx):
                    from .reiyo_sound_media import add_sound
                    try:
                        segment, sound_media = add_sound(project, draft_module, {**item, 'path': str(media_path), 'start_us': start_us}, body_duration, execution_assets_dir, track, native_frame_clock=True)
                    except (ValueError, KeyError) as exc:
                        raise ProjectControlError('REDACTED_858' + str(exc)) from exc
                    media_path = Path(sound_media['path'])
                    start_us, duration_us = (sound_media['start_us'], sound_media['duration_us'])
                    expression_sound_media.append(sound_media['provenance'])
                else:
                    segment = project.add_audio_safe(str(media_path), start_time=start_us, duration=duration_us, track_name=track)
                if segment is None:
                    raise ProjectControlError(f'{audio_kind}REDACTED_859{media_path}')
                if sound_media is None and source_start_us:
                    source_start = source_start_us
                    if source_start < 0 or source_start + duration_us > _probe_media_duration_us(media_path):
                        raise ProjectControlError(f'{audio_kind}REDACTED_860{media_path}')
                    segment.source_timerange = draft_module.Timerange(source_start, duration_us)
                segment.volume = float(item.get('volume', 1.0))
                if title_sound:
                    segment.add_fade('0.004s', '0.042s')
                if audio_kind == 'sfx' and (not accent_sound) and any((start_us - 80000 <= a['land_us'] < start_us + duration_us + 80000 for a in accents)):
                    segment.volume *= 0.45
                if audio_kind == 'bgm':
                    _apply_bgm_ducking(segment, item, node_ranges, start_us=start_us, duration_us=duration_us)
                if audio_kind == 'bgm' and item.get('fade'):
                    fade = _require_object(item['fade'], 'bgm.fade')
                    segment.add_fade(str(fade.get('in', '0s')), str(fade.get('out', '0s')))
        for accent in accents:
            _add_packaging_effect(project, accent['effect'], start_us=accent['land_us'], track_name=tracks['effects'] + 'REDACTED_787')
        for item in _require_list(packaging.get('effects', []), 'packaging.effects'):
            item = _require_object(item, 'REDACTED_861')
            start_us = _relative_time(item, node_ranges)
            _add_packaging_effect(project, item, start_us=start_us, track_name=tracks['effects'])
        if native_visual_program is not None and visual_layout != SINGLE_TRACK:
            native_privacy_effects = _add_native_privacy_effects(project, draft_module, native_visual_program, track_name=tracks['privacy'], built_visuals=built_visuals, project_width=int(project_spec.get('width', 1080)), project_height=int(project_spec.get('height', 1920)))
        if project_spec.get('joint_ink_layout') == 'measured_v1':
            from scripts.edit_plan_preflight import sampled_layout_faces
            focus_samples = [] if project_spec.get('caption_clearance') == 'sampled_v1' else None
            faces = sampled_layout_faces(plan, package_root, focus=focus_samples)
            packaging, result['joint_ink_layout'] = fit_joint_native_ink(packaging, node_ranges, project.script.width, project.script.height, caption_cards=caption_cards, visual_program=native_visual_program, built_visuals=built_visuals, face_samples=faces, focus_samples=focus_samples or ())
            for change in result['joint_ink_layout']['changes']:
                if change['kind'] == 'ordinary_caption':
                    _place_caption(caption_segments[change['index']], change, draft_module)
        for item in _require_list(packaging.get('stickers', []), 'packaging.stickers'):
            item = _require_object(item, 'REDACTED_862')
            start_us = _relative_time(item, node_ranges)
            _add_packaging_sticker(project, draft_module, item, start_us=start_us, track_name=tracks['stickers'])
        outro_spec = packaging.get('outro')
        outro_duration = 0
        if outro_spec:
            outro_spec = _require_object(outro_spec, 'packaging.outro')
            outro_path = _resolve_path(outro_spec['path'], base_dir, 'packaging.outro.path')
            outro_duration = int(outro_spec['duration_us'])
            duration_requirement = project_spec.get('duration_requirement') or {}
            if 'maximum_seconds' in duration_requirement:
                maximum_duration_us = int(float(duration_requirement['maximum_seconds']) * 1000000)
                outro_duration = min(outro_duration, max(0, maximum_duration_us - body_duration))
            outro_source_start = int(outro_spec.get('source_start_us', 0))
            outro_source_duration = _probe_media_duration_us(outro_path)
            outro_available = outro_source_duration - outro_source_start
            if outro_available <= 0:
                raise ProjectControlError(f'REDACTED_863{outro_source_start / 1000000:.3f}s')
            remaining_outro = outro_duration
            target_cursor = body_duration
            while remaining_outro > 0:
                clip_duration = min(remaining_outro, outro_available)
                source_start = outro_source_start if target_cursor == body_duration else outro_source_start + outro_available - clip_duration
                outro = project.add_clip(str(outro_path), source_start=source_start, duration=clip_duration, target_start=target_cursor, track_name=tracks['aroll'] if visual_layout == SINGLE_TRACK else tracks['broll'])
                if outro is None:
                    raise ProjectControlError(f'REDACTED_864{outro_path}')
                outro.volume = float(outro_spec.get('volume', 1.0))
                outro_ids.add(str(outro.material_id))
                remaining_outro -= clip_duration
                target_cursor += clip_duration
        pending_pulses = []
        result['native_styled_texts'] = apply_native_styled_texts(project, draft_module, [item for item in packaging.get('native_templates', {}).get('items', []) if item.get('render_mode') == 'styled_text' and not _is_spoken_layer(item) and not _superseded_by_spoken_line(item, packaging)], node_ranges, packaging.get('performance', {}).get('titles', ()), accents=accents, pending_pulses=pending_pulses if packaging.get('performance') else None)
        if packaging.get('voice_treatments'):
            from .voice_treatment import apply_voice_treatments, voice_treatment_windows
            result['voice_treatments'] = apply_voice_treatments(project, draft_module, tracks['voice'], voice_treatment_windows(packaging, node_ranges), execution_assets_dir / 'REDACTED_865')
        _set_visual_track_layers(project, tracks)
        apply_reiyo_native_performance(project, draft_module, plan, tracks, privacy_overlays=native_privacy_effects, built_visuals=built_visuals)
        if packaging.get('performance') or visual_layout == SINGLE_TRACK:
            from .reiyo_frame_clock import realize_project
            result['native_frame_realization'] = realize_project(project, draft_module, voice_track=tracks['voice'], output_dir=execution_assets_dir / 'REDACTED_866', picture_tracks=(tracks['aroll'],) if visual_layout == SINGLE_TRACK else (), synchronized_segments=synchronized_visual_segments)
            if pending_pulses:
                _pulse_titles_on_realized_audio(draft_module, project.script.fps, pending_pulses, result['native_frame_realization'], tracks['sfx'] + 'REDACTED_787')
        if visual_layout == SINGLE_TRACK and native_visual_program is not None and native_visual_program.get('privacy_effects'):
            native_privacy_effects = _add_native_privacy_effects(project, draft_module, native_visual_program, track_name=tracks['privacy'], built_visuals=_realized_privacy_visuals(project, built_visuals, result['native_frame_realization']), project_width=int(project_spec.get('width', 1080)), project_height=int(project_spec.get('height', 1920)))
        if native_visual_program is not None:
            from scripts.aheng_action_retime import apply_native_curve, fit_curve_duration
            actual_segments = {s.segment_id: s for track in project.script.tracks.values() for s in track.segments}
            for span in native_visual_program['spans']:
                if span.get('speed_curve') is None:
                    continue
                segment = actual_segments[built_visuals[span['visual_span_id']]['segment_id']]
                curve = fit_curve_duration(span['speed_curve'], segment.source_timerange.duration, segment.target_timerange.duration)
                apply_native_curve(project, segment, curve)
        if native_visual_program is not None:
            result['native_picture_windows'] = _add_native_picture_windows(project, draft_module, native_visual_program, built_visuals=built_visuals, project_width=int(project_spec.get('width', 1080)), project_height=int(project_spec.get('height', 1920)), execution_assets_dir=execution_assets_dir)
        result['native_transitions'] = _apply_native_transitions(project, draft_module, _require_list(packaging.get('transitions', []), 'packaging.transitions'), built_visuals)
        expression_expected = reiyo_native_build_state(project) if any((result.get(key) for key in ('native_frame_realization', 'native_styled_texts', 'voice_treatments'))) else None
        _validate_materialized_duration(project_spec, int(project.script.duration))
        saved = project.save()
        saved_path = Path(str(saved['draft_path'])).resolve()
        if saved_path != draft_dir.resolve():
            raise ProjectControlError(f'REDACTED_867{saved_path}')
        realized_marks = {(seg['track'], seg['authored_target']['start']): seg['native_target']['start'] for seg in result.get('native_frame_realization', {}).get('segments', []) if seg['track'].endswith('REDACTED_787')}
        title_targets = {s['authored_target']['start']: s['native_target'] for s in result.get('native_frame_realization', {}).get('segments', []) if s['track'] == tracks['sfx'] + 'REDACTED_856'}
        _disable_maintrack_adsorb(draft_dir, spoken_caption_layers=tuple(dict(track=seg['track'], segment_id=seg['segment_id'], **seg['native_target']) for seg in result.get('native_frame_realization', {}).get('segments', []) if seg['track'].startswith(tracks['captions'] + 'REDACTED_875')), title_sounds=tuple((dict(path=row['path'], source_us=row['source_start_us'], length_us=row['duration_us'], **title_targets[row['start_us']]) for row in title_sounds)), no_narration=bool(project_spec.get('no_narration', False)), one_take_original_only=bool(project_spec.get('one_take_original_only', False)), conversion_mode=str(project_spec.get('conversion_mode', 'long_conversion')), native_voice_processing_required=any((isinstance(node.get('voice'), dict) and node['voice'].get('mode') in {'tts', 'original'} for node in plan['nodes'])), preserve_prepared_take_continuity=bool(project_spec.get('preserve_prepared_take_continuity', False)), visual_layout=visual_layout, expression_method=packaging.get('performance', {}).get('method', ''), expression_timing_policy=packaging.get('REDACTED_255', {}).get('expression_timing_policy', ''), locked_units=locked_caption_count(plan), sentence_accents=tuple((dict(sfx=realized_marks[tracks['sfx'] + 'REDACTED_787', r['sound']['start_us']], effects=realized_marks[tracks['effects'] + 'REDACTED_787', r['land_us']]) for r in accents)), packaging_profile=packaging.get('performance', {}).get('packaging_profile', packaging.get('performance', {}).get('decision', {}).get('packaging_profile', 'dense')), outro_omission=packaging.get('outro_omission') if outro_omitted(plan) else None)
        _mark_aroll_materials(draft_dir, aroll_ids)
        _mark_outro_materials(draft_dir, outro_ids)
        native_result = {'template_count': 0, 'texts': []}
        native_spec = packaging.get('native_templates')
        if native_spec and native_spec.get('items'):
            native_spec = _require_object(native_spec, 'packaging.native_templates')
            donor = _resolve_dir(native_spec['donor_draft'], base_dir, 'native_templates.donor_draft')
            if not (donor / 'draft_info.json').is_file():
                raise ProjectControlError(f'REDACTED_868{donor}')
            items = _prepare_native_template_items(native_spec, node_ranges, caption_timeline)
            items = [item for item in items if item.get('render_mode') != 'styled_text']
            if result.get('native_frame_realization'):
                from .reiyo_frame_clock import FrameClock
                frame_receipt = result['native_frame_realization']
                native_clock = FrameClock(frame_receipt['fps'], frame_receipt.get('frame_extensions', ()))
                for item in items:
                    native_range = native_clock.span({'start': item['start_us'], 'duration': item['duration_us']})
                    item.update(start_us=native_range['start'], duration_us=native_range['duration'])
            native_result = inject_native_templates(draft_dir, donor, items, track_name=str(native_spec.get('track_name', tracks['templates'])))
        _write_draft_index_cover(draft_dir, plan, base_dir)
        draft_index = _finalize_plain_draft_index_metadata(draft_dir)
        if expression_expected is not None:
            expression_readback = json.loads((draft_dir / 'draft_info.json').read_text(encoding='utf-8-sig'))
            if accents:
                result['sentence_track_readback'] = _read_sentence_tracks(expression_readback, accents, result['native_frame_realization'], tracks, plan=plan)
            result['expression_native_build'] = {'readback': verify_reiyo_native_state(expression_readback, expression_expected), 'expected_native_state': expression_expected, 'native_app_saved_readback_verified': False}
        native_body_duration, native_total_duration = (body_duration, body_duration + outro_duration)
        if result.get('native_frame_realization'):
            from .reiyo_frame_clock import FrameClock
            frame_receipt = result['native_frame_realization']
            native_clock = FrameClock(frame_receipt['fps'], frame_receipt.get('frame_extensions', ()))
            native_body_duration = native_clock.at(body_duration)
            native_total_duration = native_clock.at(body_duration + outro_duration)
        result.update({'project': project_name, 'package': {'name': str(package_spec['name']), 'root': str(package_root), 'slot': str(package_spec['slot'])}, 'draft_path': str(draft_dir), 'body_duration_us': native_body_duration, 'total_duration_us': native_total_duration, 'nodes': len(node_ranges), 'captions': caption_count, 'visuals': visual_count, 'planned_visuals': planned_visual_count, 'aroll_materials': len(aroll_ids), 'original_voice_nodes': original_voice_nodes, 'original_voice_onset_audits': original_voice_onset_audits, 'tts_backends': sorted(tts_backends), 'tts_delivery': tts_delivery, 'rhythm': dict(rhythm), 'bilingual_serif_titles': bilingual_serif_title_count, 'native_templates': native_result, 'draft_index': draft_index, 'visual_proxies': visual_proxies, 'expression_sound_media': expression_sound_media, 'native_privacy_effects': native_privacy_effects, 'node_ranges': [{**node_range, 'node': index, 'text': str(plan['nodes'][index]['text'])} for index, node_range in enumerate(node_ranges)]})
    transaction = execute_mutation(draft_dir, build, history_root=history_root, label=f'REDACTED_824{project_name}')
    try:
        result['transaction_dir'] = str(transaction.directory)
        result['inspection'] = inspect_project(draft_dir)
        if project_spec.get('packaging_landing_targets') is not None:
            saved_document = json.loads((draft_dir / 'draft_info.json').read_text(encoding='utf-8-sig'))
            validate_packaging_landings(plan, saved_document)
        build_result_path = transaction.directory / 'build_result.json'
        result['build_result_path'] = str(build_result_path)
        result['plan'] = {'path': str(plan_file), 'bytes': plan_file.stat().st_size, 'modified_ns': plan_file.stat().st_mtime_ns}
        build_result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        registrar = project_registrar or _production_register
        registrar(str(package_spec['name']), str(package_spec['slot']), draft_dir, transaction.directory)
        result['registered'] = True
    except Exception as exc:
        try:
            from .project_control import rollback_transaction
            rollback_transaction(transaction.directory)
        except Exception as rollback_exc:
            raise ProjectControlError(f'REDACTED_869{exc}; {rollback_exc}') from rollback_exc
        raise ProjectControlError(f'REDACTED_870{exc}') from exc
    return (transaction, result)
