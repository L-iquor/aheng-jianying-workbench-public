from __future__ import annotations
from fractions import Fraction
from collections import Counter
import copy
import math
from typing import Any
try:
    from scripts.visual_diversity import MAXIMUM_VISIBLE_SHOT_DURATION_US
except ImportError:
    from visual_diversity import MAXIMUM_VISIBLE_SHOT_DURATION_US
PROGRAM_SCHEMA_VERSION = 1
PROGRAM_MODEL_CONTRACT_VERSION = 4
DEFAULT_SPEECH_PLAYBACK_RATE = 1.1
DEFAULT_TTS_PLAYBACK_RATE = 1.0
DEFAULT_TTS_TARGET_CPS = 4.7
NATIVE_PRIVACY_MOSAIC_STRENGTH = 1.0

def grouped_caption_units(units: list[str], groups: list[list[int]] | None, *, separator: str='') -> list[str]:
    if groups is None:
        return list(units)
    if not groups or any((not group for group in groups)) or [i for group in groups for i in group] != list(range(len(units))):
        raise ValueError('REDACTED_4391')
    return [separator.join((units[i] for i in group)) for group in groups]

def required_speech_rate(mode: str, backend: str='') -> float:
    return DEFAULT_TTS_PLAYBACK_RATE if mode == 'tts' and backend == 'REDACTED_1361' else DEFAULT_SPEECH_PLAYBACK_RATE

def original_speech_rate_authorization(operation: dict[str, Any], slot: str) -> dict[str, Any] | None:
    value = operation.get('original_speech_rates', {}).get(slot)
    if value is None:
        return None
    if not isinstance(value, dict) or value.get('operation_id') != operation.get('operation_id') or value.get('slot') != slot or (slot not in operation.get('scope_slots', [])) or (not str(value.get('user_quote', '')).strip()):
        raise ProgramModelError('REDACTED_4392')
    import math
    rate = value.get('rate')
    if isinstance(rate, bool) or not isinstance(rate, (int, float)) or (not math.isfinite(rate)):
        raise ProgramModelError('REDACTED_4393')
    _playback_rate(rate, 'REDACTED_4394')
    return copy.deepcopy(value)

def visual_playback_rate_authorization(operation: dict[str, Any], slot: str) -> dict[str, Any] | None:
    value = operation.get('visual_playback_rate_multipliers', {}).get(slot)
    if value is None:
        return None
    if not isinstance(value, dict) or value.get('operation_id') != operation.get('operation_id') or value.get('slot') != slot or (slot not in operation.get('scope_slots', [])) or (not str(value.get('user_quote', '')).strip()):
        raise ProgramModelError('REDACTED_4395')
    multiplier = value.get('multiplier')
    if isinstance(multiplier, bool) or not isinstance(multiplier, (int, float)) or (not math.isfinite(float(multiplier))) or (not 0.5 <= float(multiplier) <= 2.0):
        raise ProgramModelError('REDACTED_4396')
    return copy.deepcopy(value)

def apply_visual_playback_rate_multiplier(rows: list[dict[str, Any]], authorization: dict[str, Any] | None) -> list[dict[str, Any]]:
    if authorization is None:
        return copy.deepcopy(rows)
    multiplier = float(authorization['multiplier'])
    result = copy.deepcopy(rows)
    for row in result:
        if not isinstance(row, dict):
            raise ProgramModelError('REDACTED_4397')
        preserved_spans = row.get('preserved_spans')
        if isinstance(preserved_spans, list) and preserved_spans:
            timeline_start = int(row.get('timeline_start_us', -1))
            timeline_end = int(row.get('timeline_end_us', -1))
            if timeline_start < 0 or timeline_end <= timeline_start:
                raise ProgramModelError('REDACTED_4398')
            for preserved in preserved_spans:
                if not isinstance(preserved, dict):
                    raise ProgramModelError('REDACTED_4399')
                preserved_timeline_start = int(preserved.get('timeline_start_us', -1))
                preserved_timeline_end = int(preserved.get('timeline_end_us', -1))
                preserved_source_start = int(preserved.get('source_start_us', -1))
                preserved_source_end = int(preserved.get('source_end_us', -1))
                if preserved_timeline_start < timeline_start or preserved_timeline_end > timeline_end or preserved_timeline_end <= preserved_timeline_start or (preserved_source_start < 0) or (preserved_source_end <= preserved_source_start):
                    raise ProgramModelError('REDACTED_4400')
                _visual_playback_rate(preserved)
            continue
        lower_parts = row.get('canonical_lower_parts', [])
        synchronous_original = str(row.get('boundary_review', '')) == 'original_event_carrier' or str(row.get('role', '')) == 'speaker_anchor' or any((isinstance(part, dict) and part.get('carrier_kind') == 'original_event_carrier' for part in lower_parts))
        if synchronous_original:
            continue
        if row.get('speed_curve') is not None or row.get('freeze_frame') is not None:
            raise ProgramModelError('REDACTED_4401')
        timeline_start = int(row.get('timeline_start_us', -1))
        timeline_end = int(row.get('timeline_end_us', -1))
        source_start = int(row.get('source_start_us', -1))
        source_end = int(row.get('source_end_us', -1))
        if timeline_start < 0 or timeline_end <= timeline_start or source_start < 0 or (source_end <= source_start):
            raise ProgramModelError('REDACTED_4402')
        previous_adjustment = row.get('playback_rate_adjustment')
        if isinstance(previous_adjustment, dict):
            if previous_adjustment.get('operation_id') == authorization.get('operation_id') and previous_adjustment.get('slot') == authorization.get('slot') and (abs(float(previous_adjustment.get('multiplier', 0)) - multiplier) <= 1e-09):
                continue
            base_source_duration = max(1, round((timeline_end - timeline_start) * float(previous_adjustment.get('base_playback_rate', 0))))
        else:
            base_source_duration = source_end - source_start
        adjusted_source_duration = max(1, round(base_source_duration * multiplier))
        if multiplier <= 1.0:
            adjusted_source_duration = min(base_source_duration, adjusted_source_duration)
            if timeline_end - timeline_start > picture_display_capacity_us(adjusted_source_duration):
                continue
        row['source_end_us'] = source_start + adjusted_source_duration
        base_rate = base_source_duration / (timeline_end - timeline_start)
        row['playback_rate'] = adjusted_source_duration / (timeline_end - timeline_start)
        row['playback_rate_adjustment'] = {'kind': 'user_authorized_picture_multiplier', 'operation_id': str(authorization['operation_id']), 'slot': str(authorization['slot']), 'multiplier': multiplier, 'base_playback_rate': base_rate, 'user_quote': str(authorization['user_quote'])}
        for part in lower_parts:
            if not isinstance(part, dict) or part.get('carrier_kind') == 'original_event_carrier':
                continue
            part_start = int(part.get('source_start_us', -1))
            part_end = int(part.get('source_end_us', -1))
            part_timeline_start = int(part.get('timeline_start_us', -1))
            part_timeline_end = int(part.get('timeline_end_us', -1))
            if part_start < 0 or part_end <= part_start or part_timeline_end <= part_timeline_start:
                raise ProgramModelError('REDACTED_4403')
            part_duration = max(1, round((part_end - part_start) * multiplier))
            if multiplier <= 1.0:
                part_duration = min(part_end - part_start, part_duration)
            part['source_end_us'] = part_start + part_duration
            part['playback_rate'] = part_duration / (part_timeline_end - part_timeline_start)
        _visual_playback_rate(row)
    return result
PLAYBACK_RATE_TOLERANCE = 0.0001
MEDIA_BOUNDARY_TOLERANCE_US = 100000
AUDIO_MODES = {'original', 'tts'}
LOCATION_SOUND_MODE = 'location_sound'
VISUAL_ROLES = {'speaker_anchor', 'proof', 'establishing', 'reaction'}
BROLL_PLAYBACK_RATE_MIN = 0.3
BROLL_PLAYBACK_RATE_MAX = 1.1
BROLL_QUICK_RECOVERY_RATE_MIN = BROLL_PLAYBACK_RATE_MIN

def picture_display_capacity_us(source_duration_us: int, *, minimum_rate: float=BROLL_PLAYBACK_RATE_MIN) -> int:
    rate = Fraction(str(minimum_rate))
    if not 0 < rate <= Fraction(str(BROLL_PLAYBACK_RATE_MAX)):
        raise ProgramModelError('REDACTED_4404')
    source = max(0, int(source_duration_us))
    return source * rate.denominator // rate.numerator + MEDIA_BOUNDARY_TOLERANCE_US if source else 0

def picture_source_duration_bounds_us(display_duration_us: int, *, minimum_rate: float=BROLL_PLAYBACK_RATE_MIN) -> tuple[int, int]:
    duration = max(0, int(display_duration_us))
    low, high = (Fraction(str(minimum_rate)), Fraction(str(BROLL_PLAYBACK_RATE_MAX)))
    if not 0 < low <= high:
        raise ProgramModelError('REDACTED_4404')
    minimum = (max(0, duration - MEDIA_BOUNDARY_TOLERANCE_US) * low.numerator + low.denominator - 1) // low.denominator
    return (max(1, minimum) if duration else 0, duration * high.numerator // high.denominator)

def fit_picture_durations(target_us, minimums, capacities, preferred=None):
    minimums = [int(value) for value in minimums]
    capacities = [int(value) for value in capacities]
    target_us = int(target_us)
    if len(minimums) != len(capacities) or any((a < 0 or b < a for a, b in zip(minimums, capacities))):
        raise ValueError('REDACTED_4405')
    if not sum(minimums) <= target_us <= sum(capacities):
        raise ValueError(f'REDACTED_4406{sum(minimums)},{sum(capacities)}REDACTED_4407{target_us}us')
    if not minimums:
        return []
    if preferred is None:
        base, extra = divmod(target_us, len(minimums))
        preferred = [base + int(i < extra) for i in range(len(minimums))]
    if len(preferred) != len(minimums):
        raise ValueError('REDACTED_4408')
    durations = [min(hi, max(lo, int(value))) for lo, hi, value in zip(minimums, capacities, preferred)]
    difference = target_us - sum(durations)
    if difference:
        sign = 1 if difference > 0 else -1
        room = [hi - value if sign > 0 else value - lo for value, lo, hi in zip(durations, minimums, capacities)]
        amount, total = (abs(difference), sum(room))
        shares = [amount * value // total for value in room]
        residual = amount - sum(shares)
        for index, available in enumerate(room):
            if residual and shares[index] < available:
                shares[index] += 1
                residual -= 1
        durations = [value + sign * share for value, share in zip(durations, shares)]
    return durations

def fit_picture_sources(shots, durations, occupied=None):
    shots = [dict(shot) for shot in shots]
    for shot in shots:
        if shot.get('flexible', True):
            continue
        preferred = int(shot.get('preferred', shot['left']))
        following = [int(other.get('preferred', other['left'])) for other in shots if other is not shot and other['source_id'] == shot['source_id'] and (not other.get('flexible', True)) and (int(other.get('preferred', other['left'])) > preferred)]
        shot['left'] = max(int(shot['left']), preferred)
        shot['right'] = min([int(shot['right']), *following])
    occupied = {source: [tuple(pair) for pair in rows] for source, rows in (occupied or {}).items()}

    def free_ranges(shot):
        cursor, end = (int(shot['left']), int(shot['right']))
        free = []
        for left, right in sorted(occupied.get(shot['source_id'], [])):
            if right <= cursor or left >= end:
                continue
            if left > cursor:
                free.append((cursor, min(left, end)))
            cursor = max(cursor, right)
        if cursor < end:
            free.append((cursor, end))
        return free
    quotas = {}
    for source in dict.fromkeys((shot['source_id'] for shot in shots)):
        indexes = [i for i, shot in enumerate(shots) if shot['source_id'] == source]
        ranges = sorted((pair for i in indexes for pair in free_ranges(shots[i])))
        merged = []
        for left, right in ranges:
            if merged and left <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], right))
            else:
                merged.append((left, right))
        available = sum((right - left for left, right in merged))
        minimums = [picture_source_duration_bounds_us(durations[i], minimum_rate=shots[i].get('minimum_playback_rate', BROLL_PLAYBACK_RATE_MIN))[0] for i in indexes]
        maximums = [min(picture_source_duration_bounds_us(durations[i], minimum_rate=shots[i].get('minimum_playback_rate', BROLL_PLAYBACK_RATE_MIN))[1], max((b - a for a, b in free_ranges(shots[i])), default=0)) for i in indexes]
        target = sum(minimums)
        lengths = fit_picture_durations(target, minimums, maximums, [durations[i] for i in indexes])
        quotas.update(zip(indexes, lengths))
    fitted = {}
    order = sorted(range(len(shots)), key=lambda i: (bool(shots[i].get('flexible', True)), int(shots[i]['right']), int(shots[i]['left']), i))
    for index in order:
        shot = shots[index]
        needed = quotas[index]
        preferred = int(shot.get('preferred', shot['left']))
        choices = []
        for left, right in free_ranges(shot):
            start = left if shot.get('flexible', True) else preferred
            if left <= start and start + needed <= right:
                choices.append((left, right, start))
        if not choices:
            raise ValueError(f"REDACTED_4409{index}REDACTED_4410{shot['source_id']}REDACTED_4411{needed}REDACTED_4412")
        left, right, start = min(choices, key=lambda row: (row[0], row[1]))
        fitted[index] = (start, start + needed)
        occupied.setdefault(shot['source_id'], []).append(fitted[index])
    for index, shot in enumerate(shots):
        old = fitted[index]
        occupied[shot['source_id']].remove(old)
        region = next((pair for pair in free_ranges(shot) if pair[0] <= old[0] and old[1] <= pair[1]), None)
        if region is None:
            raise ValueError('REDACTED_4413')
        left, right = region
        minimum, maximum = picture_source_duration_bounds_us(durations[index], minimum_rate=shot.get('minimum_playback_rate', BROLL_PLAYBACK_RATE_MIN))
        start = old[0]
        tail = right - start
        desired = minimum if shot.get('prefer_minimum_source_duration') else tail if minimum <= tail <= maximum else int(durations[index])
        length = max(minimum, min(maximum, desired, right - left if shot.get('flexible', True) else tail))
        if shot.get('flexible', True):
            start = min(start, right - length)
        fitted[index] = (start, start + length)
        occupied[shot['source_id']].append(fitted[index])
    return [fitted[index] for index in range(len(shots))]
LEGACY_VISUAL_ROLE_MAP = {'speaker_base': 'speaker_anchor', 'proof': 'proof', 'aroll': 'establishing', 'broll': 'proof', 'carrier_only': 'establishing', 'reaction': 'reaction'}

class ProgramModelError(ValueError):
    pass

def _round_nonnegative_ratio(numerator: int, denominator: int) -> int:
    if numerator < 0 or denominator <= 0:
        raise ProgramModelError('REDACTED_4414')
    return (numerator + denominator // 2) // denominator

def build_source_timeline_mapping(value: dict[str, Any]) -> dict[str, Any]:
    timeline_start = _time(value.get('timeline_start_us'), 'source_timeline_mapping.timeline_start_us')
    timeline_end = _time(value.get('timeline_end_us'), 'source_timeline_mapping.timeline_end_us')
    source_start = _time(value.get('source_start_us'), 'source_timeline_mapping.source_start_us')
    source_end = _time(value.get('source_end_us'), 'source_timeline_mapping.source_end_us')
    if timeline_end <= timeline_start or source_end <= source_start:
        raise ProgramModelError('REDACTED_4415')
    result = {'timeline_start_us': timeline_start, 'timeline_end_us': timeline_end, 'source_start_us': source_start, 'source_end_us': source_end, 'playback_rate': round((source_end - source_start) / (timeline_end - timeline_start), 9)}
    if value.get('speed_curve') is not None:
        from scripts.aheng_action_retime import curve_average
        if abs(curve_average(value['speed_curve']) - result['playback_rate']) > PLAYBACK_RATE_TOLERANCE:
            raise ProgramModelError('REDACTED_4416')
        result['speed_curve'] = copy.deepcopy(value['speed_curve'])
    return result

def slice_source_timeline_mapping(mapping: dict[str, Any], timeline_start: int, timeline_end: int) -> dict[str, Any]:
    parent = build_source_timeline_mapping(mapping)
    parent_timeline_start = parent['timeline_start_us']
    parent_timeline_end = parent['timeline_end_us']
    if timeline_start < parent_timeline_start or timeline_end > parent_timeline_end or timeline_end <= timeline_start:
        raise ProgramModelError('REDACTED_4417')
    timeline_duration = parent_timeline_end - parent_timeline_start
    source_duration = parent['source_end_us'] - parent['source_start_us']

    def project(point: int) -> int:
        if point == parent_timeline_start:
            return parent['source_start_us']
        if point == parent_timeline_end:
            return parent['source_end_us']
        offset = point - parent_timeline_start
        if parent.get('speed_curve') is not None:
            from scripts.aheng_action_retime import target_offset_to_source_us
            return parent['source_start_us'] + target_offset_to_source_us(parent['speed_curve'], offset, source_duration, timeline_duration)
        return parent['source_start_us'] + _round_nonnegative_ratio(offset * source_duration, timeline_duration)
    child = {'timeline_start_us': timeline_start, 'timeline_end_us': timeline_end, 'source_start_us': project(timeline_start), 'source_end_us': project(timeline_end)}
    if parent.get('speed_curve') is not None:
        from scripts.aheng_action_retime import slice_native_curve
        child['speed_curve'] = slice_native_curve(parent['speed_curve'], (child['source_start_us'] - parent['source_start_us']) / source_duration, (child['source_end_us'] - parent['source_start_us']) / source_duration, child['source_end_us'] - child['source_start_us'], timeline_end - timeline_start)
    return build_source_timeline_mapping(child)

def _text(value: Any, label: str) -> str:
    result = str(value or '').strip()
    if not result:
        raise ProgramModelError(f'{label}REDACTED_4418')
    return result

def _time(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ProgramModelError(f'{label}REDACTED_4419')
    return value

def _playback_rate(value: Any, label: str, *, default: float=1.0) -> float:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ProgramModelError(f'{label}REDACTED_4420')
    rate = float(value)
    if rate < 0.5 - 1e-06 or rate > 2.0 + 1e-06:
        raise ProgramModelError(f'{label}REDACTED_4421')
    return min(2.0, max(0.5, rate))

def _visual_playback_rate(span: dict[str, Any]) -> float:
    if span.get('freeze_frame') is None and span.get('speed_curve') is None:
        rate = span.get('playback_rate')
        if (span.get('role') != 'speaker_anchor' or span.get('character_speaker_carrier') is True) and (not isinstance(rate, bool)) and isinstance(rate, (int, float)) and math.isfinite(rate) and (0 < rate < 0.5):
            source = int(span.get('source_end_us', 0)) - int(span.get('source_start_us', 0))
            visible = int(span.get('timeline_end_us', 0)) - int(span.get('timeline_start_us', 0))
            if source > 0 and 0 < visible <= picture_display_capacity_us(source):
                return float(rate)
        return _playback_rate(rate, 'REDACTED_4422')
    rate = span.get('playback_rate')
    if isinstance(rate, bool) or not isinstance(rate, (int, float)) or (not math.isfinite(rate)) or (rate <= 0):
        raise ProgramModelError('REDACTED_4423')
    return float(rate)

def _source_range_duration(segment: dict[str, Any], *, source_start: int, source_end: int, label: str) -> int:
    rows = segment.get('source_ranges')
    if rows is None:
        return source_end - source_start
    if not isinstance(rows, list) or not rows:
        raise ProgramModelError(f'{label}REDACTED_4424')
    cursor = source_start
    duration = 0
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ProgramModelError(f'{label}REDACTED_4425{index}REDACTED_4426')
        start = _time(row.get('source_start_us'), f'{label}REDACTED_4425{index}REDACTED_4427')
        end = _time(row.get('source_end_us'), f'{label}REDACTED_4425{index}REDACTED_4428')
        if start < cursor or end <= start or end > source_end:
            raise ProgramModelError(f'{label}REDACTED_4425{index}REDACTED_4429')
        duration += end - start
        cursor = end
    if rows[0]['source_start_us'] != source_start or cursor != source_end:
        raise ProgramModelError(f'{label}REDACTED_4430')
    if not isinstance(segment.get('pause_cleanup'), dict):
        raise ProgramModelError(f'{label}REDACTED_4431')
    return duration

def _ordered_contiguous_ranges(rows: list[dict[str, Any]], *, duration_us: int, label: str) -> None:
    cursor = 0
    for index, row in enumerate(rows):
        start = _time(row.get('timeline_start_us'), f'{label}[{index}REDACTED_4432')
        end = _time(row.get('timeline_end_us'), f'{label}[{index}REDACTED_4433')
        if end <= start:
            raise ProgramModelError(f'{label}[{index}REDACTED_4434')
        if start != cursor:
            raise ProgramModelError(f'{label}REDACTED_4435')
        cursor = end
    if cursor != duration_us:
        raise ProgramModelError(f'{label}REDACTED_4436{duration_us}')

def validate_audio_program(audio_program: dict[str, Any], delivery_story: dict[str, Any]) -> dict[str, Any]:
    validate_audio_program_structure(audio_program)
    segments = audio_program['segments']
    delivery_beats = {str(item.get('delivery_event_id', '')): item for item in delivery_story.get('beats', []) if isinstance(item, dict)}
    for segment in segments:
        segment_id = str(segment['audio_segment_id'])
        if segment.get('mode') == LOCATION_SOUND_MODE:
            continue
        delivery_event_id = str(segment['delivery_event_id'])
        beat = delivery_beats.get(delivery_event_id)
        if beat is None:
            raise ProgramModelError(f'REDACTED_4437{segment_id}REDACTED_4438')
        if segment.get('mode') == 'silent':
            if audio_program.get('editing_route') != 'music_led' or beat.get('origin') != 'visual':
                raise ProgramModelError(f'REDACTED_4439{segment_id}REDACTED_4440')
            continue
        expected_mode = 'original' if beat.get('origin') == 'original' else 'tts'
        if segment['mode'] != expected_mode:
            raise ProgramModelError(f'REDACTED_4437{segment_id}REDACTED_4441')
        if beat.get('origin') == 'original':
            voice_resolution = segment.get('voice_resolution')
            decision = str(voice_resolution.get('decision', '')) if isinstance(voice_resolution, dict) else ''
            if decision == 'trim_original':
                resolved_text = voice_resolution.get('final_text')
                text_mapping = voice_resolution.get('text_to_source_mapping')
                source_ranges = voice_resolution.get('source_ranges')
                if segment.get('text') != resolved_text or not isinstance(text_mapping, list) or (not text_mapping) or (not isinstance(source_ranges, list)) or (not source_ranges):
                    raise ProgramModelError(f'REDACTED_4437{segment_id}REDACTED_4442')
            elif segment.get('text') != beat.get('statement'):
                raise ProgramModelError(f'REDACTED_4437{segment_id}REDACTED_4443')
    return audio_program

def validate_location_sound_segment(segment: dict[str, Any], authorization: Any) -> None:
    if not isinstance(authorization, dict) or authorization.get('allowed') is not True:
        raise ProgramModelError('REDACTED_4444')
    for field in ('operation_id', 'slot', 'user_quote'):
        _text(authorization.get(field), f'REDACTED_4445{field}')
    if segment.get('delivery_event_id') not in (None, '') or segment.get('text') not in (None, ''):
        raise ProgramModelError('REDACTED_4446')
    source_id = _text(segment.get('source_id'), 'location_sound.source_id')
    start = _time(segment.get('source_start_us'), 'location_sound.source_start_us')
    end = _time(segment.get('source_end_us'), 'location_sound.source_end_us')
    timeline_start = _time(segment.get('timeline_start_us'), 'location_sound.timeline_start_us')
    timeline_end = _time(segment.get('timeline_end_us'), 'location_sound.timeline_end_us')
    if end <= start or timeline_end <= timeline_start:
        raise ProgramModelError('REDACTED_4447')
    if segment.get('playback_rate') != 1.0:
        raise ProgramModelError('REDACTED_4448')
    if abs(end - start - (timeline_end - timeline_start)) > MEDIA_BOUNDARY_TOLERANCE_US:
        raise ProgramModelError('REDACTED_4449')
    if segment.get('source_ranges') or segment.get('voice_resolution'):
        raise ProgramModelError('REDACTED_4450')
    evidence = segment.get('location_sound_evidence')
    if not isinstance(evidence, dict) or evidence.get('source_id') != source_id:
        raise ProgramModelError('REDACTED_4451')
    for field in ('visual_candidate_id', 'visual_support_id'):
        _text(evidence.get(field), f'REDACTED_4452{field}')
    evidence_start = _time(evidence.get('source_start_us'), 'location_sound_evidence.source_start_us')
    evidence_end = _time(evidence.get('source_end_us'), 'location_sound_evidence.source_end_us')
    if not evidence_start <= start < end <= evidence_end:
        raise ProgramModelError('REDACTED_4453')
    if evidence.get('has_audio') is not True or evidence.get('speech_status') != 'no_speech':
        raise ProgramModelError('REDACTED_4454')

def validate_audio_program_structure(audio_program: dict[str, Any]) -> dict[str, Any]:
    if audio_program.get('schema_version') != PROGRAM_SCHEMA_VERSION:
        raise ProgramModelError('REDACTED_4455')
    if audio_program.get('program_type') != 'audio_program':
        raise ProgramModelError('REDACTED_4456')
    duration_us = _time(audio_program.get('duration_us'), 'audio_program.duration_us')
    if duration_us <= 0:
        raise ProgramModelError('REDACTED_4457')
    segments = audio_program.get('segments')
    if not isinstance(segments, list) or not segments:
        raise ProgramModelError('REDACTED_4458')
    _ordered_contiguous_ranges(segments, duration_us=duration_us, label='audio_program.segments')
    segment_ids: list[str] = []
    for index, segment in enumerate(segments):
        segment_id = _text(segment.get('audio_segment_id'), f'REDACTED_4459{index}REDACTED_4460')
        segment_ids.append(segment_id)
        if audio_program.get('editing_route') == 'music_led' and segment.get('mode') != 'silent':
            raise ProgramModelError(f'REDACTED_4461{segment_id}REDACTED_4462')
        if segment.get('mode') == LOCATION_SOUND_MODE:
            validate_location_sound_segment(segment, audio_program.get('location_sound_authorization'))
            continue
        delivery_event_id = _text(segment.get('delivery_event_id'), f'REDACTED_4459{index}REDACTED_4463')
        mode = str(segment.get('mode', '')).strip()
        if mode == 'silent':
            if audio_program.get('editing_route') != 'music_led':
                raise ProgramModelError(f'REDACTED_4439{segment_id}REDACTED_4464')
            if segment.get('text') not in (None, '') or any((field in segment for field in ('source_id', 'source_start_us', 'source_end_us', 'voice_resolution'))):
                raise ProgramModelError(f'REDACTED_4439{segment_id}REDACTED_4465')
            if _playback_rate(segment.get('playback_rate'), f'REDACTED_4437{segment_id}REDACTED_4466') != 1.0:
                raise ProgramModelError(f'REDACTED_4439{segment_id}REDACTED_4467')
            continue
        if mode not in AUDIO_MODES:
            raise ProgramModelError(f'REDACTED_4437{segment_id}REDACTED_4468')
        _text(segment.get('text'), f'REDACTED_4437{segment_id}REDACTED_4469')
        rate = _playback_rate(segment.get('playback_rate'), f'REDACTED_4437{segment_id}REDACTED_4466')
        if mode == 'original':
            for field in ('source_id', 'source_start_us', 'source_end_us'):
                if field not in segment:
                    raise ProgramModelError(f'REDACTED_4470{segment_id}REDACTED_4471{field}')
            _text(segment.get('source_id'), f'REDACTED_4470{segment_id}REDACTED_4472')
            source_start = _time(segment.get('source_start_us'), f'REDACTED_4470{segment_id}REDACTED_4473')
            source_end = _time(segment.get('source_end_us'), f'REDACTED_4470{segment_id}REDACTED_4474')
            if source_end <= source_start:
                raise ProgramModelError(f'REDACTED_4470{segment_id}REDACTED_4475')
            timeline_duration = int(segment['timeline_end_us']) - int(segment['timeline_start_us'])
            retained_source_duration = _source_range_duration(segment, source_start=source_start, source_end=source_end, label=f'REDACTED_4470{segment_id}')
            expected_source_duration = round(timeline_duration * rate)
            if abs(retained_source_duration - expected_source_duration) > MEDIA_BOUNDARY_TOLERANCE_US:
                raise ProgramModelError(f'REDACTED_4470{segment_id}REDACTED_4476')
        elif any((field in segment for field in ('source_id', 'source_start_us', 'source_end_us'))):
            raise ProgramModelError(f'REDACTED_4477{segment_id}REDACTED_4478')
    duplicates = [item for item, count in Counter(segment_ids).items() if count > 1]
    if duplicates:
        raise ProgramModelError('REDACTED_4479' + ', '.join(sorted(duplicates)))
    return audio_program

def insert_location_sound_interludes(audio_program: dict[str, Any], interludes: list[dict[str, Any]], authorization: dict[str, Any]) -> dict[str, Any]:
    validate_audio_program_structure(audio_program)
    result = copy.deepcopy(audio_program)
    if not interludes:
        return result
    if any((row.get('mode') == LOCATION_SOUND_MODE for row in result['segments'])):
        raise ProgramModelError('REDACTED_4480')
    by_boundary: dict[str, list[dict[str, Any]]] = {}
    known_ids = {row['audio_segment_id'] for row in result['segments']}
    for item in interludes:
        boundary = item.get('before_audio_segment_id')
        if boundary not in known_ids:
            raise ProgramModelError('REDACTED_4481')
        by_boundary.setdefault(boundary, []).append(copy.deepcopy(item['segment']))
    result['location_sound_authorization'] = copy.deepcopy(authorization)
    assembled: list[dict[str, Any]] = []
    shifts: dict[str, int] = {}
    cursor = 0
    for speech in result['segments']:
        identity = speech['audio_segment_id']
        for segment in by_boundary.get(identity, []):
            if segment.get('mode') != LOCATION_SOUND_MODE:
                raise ProgramModelError('REDACTED_4482')
            duration = _time(segment.get('source_end_us'), 'source_end_us') - _time(segment.get('source_start_us'), 'source_start_us')
            segment['timeline_start_us'] = cursor
            segment['timeline_end_us'] = cursor + duration
            validate_location_sound_segment(segment, authorization)
            assembled.append(segment)
            cursor += duration
        shift = cursor - int(speech['timeline_start_us'])
        for anchor_id in speech.get('semantic_time_anchor_ids', []):
            shifts[anchor_id] = shift
        duration = int(speech['timeline_end_us']) - int(speech['timeline_start_us'])
        speech['timeline_start_us'] = cursor
        speech['timeline_end_us'] = cursor + duration
        assembled.append(speech)
        cursor += duration
    for anchor in result.get('semantic_time_anchors', []):
        identity = anchor.get('anchor_id')
        if identity not in shifts:
            raise ProgramModelError('REDACTED_4483')
        for field in ('timeline_start_us', 'timeline_end_us', 'spoken_start_us', 'spoken_end_us'):
            if field in anchor:
                anchor[field] = int(anchor[field]) + shifts[identity]
        for span in anchor.get('spoken_ranges', []):
            for field in ('timeline_start_us', 'timeline_end_us'):
                span[field] = int(span[field]) + shifts[identity]
    result['segments'] = assembled
    result['duration_us'] = cursor
    validate_audio_program_structure(result)
    return result

def _overlaps(left: dict[str, Any], right: dict[str, Any]) -> bool:
    return int(left['timeline_start_us']) < int(right['timeline_end_us']) and int(right['timeline_start_us']) < int(left['timeline_end_us'])

def _covered_duration_us(start_us: int, end_us: int, covers: list[tuple[int, int]]) -> int:
    clipped = sorted(((max(start_us, left), min(end_us, right)) for left, right in covers if left < end_us and right > start_us))
    cursor = start_us
    covered = 0
    for left, right in clipped:
        if right <= cursor:
            continue
        left = max(left, cursor)
        covered += right - left
        cursor = right
    return covered

def _legacy_visual_identity(visual: dict[str, Any], field: str, *, index: int) -> str:
    value = str(visual.get(field, '')).strip()
    if value:
        return value
    candidate_id = str(visual.get('visual_candidate_id', '')).strip()
    if field == 'shot_family_id' and candidate_id:
        return f'REDACTED_4484{candidate_id}'
    raise ProgramModelError(f'REDACTED_4485{index}REDACTED_4486{field}')

def compile_legacy_plan_programs(plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    nodes = plan.get('nodes')
    if not isinstance(nodes, list) or not nodes:
        raise ProgramModelError('REDACTED_4487')
    audio_segments: list[dict[str, Any]] = []
    visual_spans: list[dict[str, Any]] = []
    timeline_cursor = 0
    for node_index, node in enumerate(nodes):
        if not isinstance(node, dict):
            raise ProgramModelError(f'REDACTED_4488{node_index}REDACTED_2117')
        voice = node.get('voice')
        if not isinstance(voice, dict):
            raise ProgramModelError(f'REDACTED_4488{node_index}REDACTED_4489')
        duration_us = _time(voice.get('duration_us'), f'REDACTED_4490{node_index}REDACTED_4491')
        if duration_us <= 0:
            raise ProgramModelError(f'REDACTED_4490{node_index}REDACTED_4492')
        mode = str(voice.get('mode', '')).strip()
        if mode not in AUDIO_MODES:
            raise ProgramModelError(f'REDACTED_4490{node_index}REDACTED_4493')
        segment_id = f'REDACTED_4494{node_index + 1}'
        segment: dict[str, Any] = {'audio_segment_id': segment_id, 'delivery_event_id': f'REDACTED_4495{node_index + 1}', 'mode': mode, 'text': str(node.get('text') or node.get('caption_text') or '').strip(), 'timeline_start_us': timeline_cursor, 'timeline_end_us': timeline_cursor + duration_us}
        if mode == 'original':
            segment.update({'source_id': str(voice.get('candidate_id') or voice.get('path') or '').strip(), 'source_start_us': _time(voice.get('source_start_us', 0), f'REDACTED_4490{node_index}REDACTED_4496'), 'source_end_us': _time(voice.get('source_start_us', 0), f'REDACTED_4490{node_index}REDACTED_4496') + duration_us, 'playback_rate': 1.0})
        visuals = node.get('visuals')
        if not isinstance(visuals, list) or not visuals:
            raise ProgramModelError(f'REDACTED_4490{node_index}REDACTED_4497')
        layers: list[dict[str, Any]] = []
        for visual_index, visual in enumerate(visuals):
            if not isinstance(visual, dict):
                raise ProgramModelError(f'REDACTED_4490{node_index}REDACTED_2952{visual_index}REDACTED_2117')
            start = _time(visual.get('offset_us', 0), f'REDACTED_4485{visual_index}REDACTED_4498')
            visual_duration = _time(visual.get('duration_us'), f'REDACTED_4485{visual_index}REDACTED_4499')
            end = min(start + visual_duration, duration_us)
            if start >= duration_us or end <= start:
                raise ProgramModelError(f'REDACTED_4490{node_index}REDACTED_2952{visual_index}REDACTED_4500')
            layer = {'visual': visual, 'index': visual_index, 'start': start, 'end': end}
            layers.append(layer)
        segment['requires_visual_proof'] = any((str(layer['visual'].get('role', '')).strip() in {'proof', 'broll'} for layer in layers))
        audio_segments.append(segment)
        for layer_index, layer in enumerate(layers):
            start = int(layer['start'])
            end = int(layer['end'])
            visual = layer['visual']
            legacy_role = str(visual.get('role', '')).strip()
            role = LEGACY_VISUAL_ROLE_MAP.get(legacy_role)
            if role is None:
                raise ProgramModelError(f'REDACTED_4501{legacy_role}')
            source_start = _time(visual.get('display_source_start_us', visual.get('source_start_us', 0)), f"REDACTED_4485{layer['index']}REDACTED_4427")
            span = {'visual_span_id': f'REDACTED_4502{node_index + 1}-{layer_index + 1}', 'timeline_start_us': timeline_cursor + start, 'timeline_end_us': timeline_cursor + end, 'role': role, 'visual_candidate_id': _legacy_visual_identity(visual, 'visual_candidate_id', index=int(layer['index'])), 'visual_support_id': _legacy_visual_identity(visual, 'visual_support_id', index=int(layer['index'])), 'shot_family_id': _legacy_visual_identity(visual, 'shot_family_id', index=int(layer['index'])), 'source_path': str(visual.get('source_path') or visual.get('path') or '').strip(), 'source_start_us': source_start, 'source_end_us': source_start + (end - start), 'supports_audio_segment_ids': [segment_id], 'playback_rate': 1.0}
            visual_spans.append(span)
        timeline_cursor += duration_us
    audio_program = {'schema_version': PROGRAM_SCHEMA_VERSION, 'program_type': 'audio_program', 'duration_us': timeline_cursor, 'segments': audio_segments, 'migration_source': 'legacy_plan_nodes'}
    visual_program = {'schema_version': PROGRAM_SCHEMA_VERSION, 'program_type': 'visual_program', 'duration_us': timeline_cursor, 'spans': visual_spans, 'migration_source': 'legacy_plan_nodes'}
    return (audio_program, visual_program)

def audit_legacy_plan_structure(plan: dict[str, Any]) -> dict[str, Any]:
    audio_program, visual_program = compile_legacy_plan_programs(plan)
    result = analyze_program_structure(audio_program, visual_program)
    try:
        validate_visual_program(visual_program, audio_program)
    except ProgramModelError as exc:
        result['risks'].append(str(exc))
        result['passed'] = False
    result.update({'audio_program': audio_program, 'visual_program': visual_program, 'migration_only': True})
    return result

def validate_visual_program(visual_program: dict[str, Any], audio_program: dict[str, Any]) -> dict[str, Any]:
    if visual_program.get('schema_version') != PROGRAM_SCHEMA_VERSION:
        raise ProgramModelError('REDACTED_4503')
    if visual_program.get('program_type') != 'visual_program':
        raise ProgramModelError('REDACTED_4504')
    duration_us = _time(visual_program.get('duration_us'), 'visual_program.duration_us')
    if duration_us != audio_program.get('duration_us'):
        raise ProgramModelError('REDACTED_4505')
    spans = visual_program.get('spans')
    if not isinstance(spans, list) or not spans:
        raise ProgramModelError('REDACTED_4506')
    audio_segments = {str(item.get('audio_segment_id', '')): item for item in audio_program.get('segments', []) if isinstance(item, dict)}
    span_ids: list[str] = []
    speaker_spans: list[dict[str, Any]] = []
    broll_spans: list[dict[str, Any]] = []
    for index, span in enumerate(spans):
        span_id = _text(span.get('visual_span_id'), f'REDACTED_4507{index}REDACTED_4508')
        span_ids.append(span_id)
        timeline_start = _time(span.get('timeline_start_us'), f'REDACTED_4509{span_id}REDACTED_4510')
        timeline_end = _time(span.get('timeline_end_us'), f'REDACTED_4509{span_id}REDACTED_4511')
        if timeline_end <= timeline_start or timeline_end > duration_us:
            raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4512')
        role = str(span.get('role', '')).strip()
        if role not in VISUAL_ROLES:
            raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4513')
        if 'carrier_only' in span and (not isinstance(span['carrier_only'], bool)):
            raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4514')
        if span.get('carrier_only') is True and role != 'speaker_anchor':
            raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4515')
        for forbidden in ('voice_mode', 'audio_path', 'audio_segment_id', 'spoken_text'):
            if forbidden in span:
                raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4516{forbidden}REDACTED_4517')
        span_rate = _visual_playback_rate(span)
        adjustment = span.get('playback_rate_adjustment')
        if adjustment is not None:
            if not isinstance(adjustment, dict) or adjustment.get('kind') != 'user_authorized_picture_multiplier' or (not str(adjustment.get('operation_id', '')).strip()) or (not str(adjustment.get('slot', '')).strip()) or (not str(adjustment.get('user_quote', '')).strip()):
                raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4518')
            multiplier = adjustment.get('multiplier')
            base_rate = adjustment.get('base_playback_rate')
            if isinstance(multiplier, bool) or not isinstance(multiplier, (int, float)) or (not 0.5 <= float(multiplier) <= 2.0) or isinstance(base_rate, bool) or (not isinstance(base_rate, (int, float))) or (float(base_rate) <= 0) or (abs(float(base_rate) * float(multiplier) - span_rate) > max(PLAYBACK_RATE_TOLERANCE, 1e-06)):
                raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4519')
        action_curve = span.get('speed_curve')
        freeze = span.get('freeze_frame')
        if freeze is not None:
            if role == 'speaker_anchor' or action_curve is not None or freeze.get('source_time_us') != span.get('source_start_us') or (freeze.get('source_end_us') != span.get('source_end_us')):
                raise ProgramModelError('REDACTED_4520')
        if action_curve is not None:
            if role == 'speaker_anchor':
                raise ProgramModelError('REDACTED_4521')
            from scripts.aheng_action_retime import curve_average
            if abs(curve_average(action_curve) - span_rate) > PLAYBACK_RATE_TOLERANCE:
                raise ProgramModelError('REDACTED_4522')
        candidate_id = _text(span.get('visual_candidate_id'), f'REDACTED_4509{span_id}REDACTED_4523')
        support_id = _text(span.get('visual_support_id'), f'REDACTED_4509{span_id}REDACTED_4524')
        family_id = _text(span.get('shot_family_id'), f'REDACTED_4509{span_id}REDACTED_4525')
        supported = span.get('supports_audio_segment_ids')
        if not isinstance(supported, list) or not supported:
            raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4526')
        for audio_segment_id in supported:
            audio_segment = audio_segments.get(str(audio_segment_id))
            if audio_segment is None:
                raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4527')
            if not _overlaps(span, audio_segment):
                raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4528{audio_segment_id}REDACTED_4529')
        actual_overlaps = {audio_segment_id for audio_segment_id, audio_segment in audio_segments.items() if _overlaps(span, audio_segment)}
        if {str(item) for item in supported} != actual_overlaps:
            raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4530')
        if role == 'speaker_anchor':
            speaker_spans.append(span)
            original_rates = {_playback_rate(audio_segments[str(item)].get('playback_rate'), 'REDACTED_4531') for item in supported if audio_segments[str(item)].get('mode') == 'original' and audio_segments[str(item)].get('visual_binding') != 'independent_voiceover'}
            if original_rates and any((abs(span_rate - rate) > PLAYBACK_RATE_TOLERANCE for rate in original_rates)):
                raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4532')
        else:
            quick_recovery_slow_motion = span.get('REDACTED_2810') is True
            minimum_rate = BROLL_QUICK_RECOVERY_RATE_MIN if quick_recovery_slow_motion else BROLL_PLAYBACK_RATE_MIN
            if quick_recovery_slow_motion and (span.get('multi_dish_fast_cut') is not True or int(span['timeline_end_us']) - int(span['timeline_start_us']) > 1000000):
                raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4533')
            if not (0 < span_rate <= BROLL_PLAYBACK_RATE_MAX + PLAYBACK_RATE_TOLERANCE and timeline_end - timeline_start <= picture_display_capacity_us(int(span['source_end_us']) - int(span['source_start_us']), minimum_rate=minimum_rate)) and action_curve is None and (freeze is None):
                raise ProgramModelError(f'REDACTED_4509{span_id}REDACTED_4534{minimum_rate:.1f}REDACTED_2134{BROLL_PLAYBACK_RATE_MAX:.1f}REDACTED_4535')
            broll_spans.append(span)
    duplicates = [item for item, count in Counter(span_ids).items() if count > 1]
    if duplicates:
        raise ProgramModelError('REDACTED_4536' + ', '.join(sorted(duplicates)))
    if visual_program.get('visual_layout') == 'single_track':
        ordered = sorted(spans, key=lambda item: int(item['timeline_start_us']))
        _ordered_contiguous_ranges(ordered, duration_us=duration_us, label='REDACTED_4537')
        if any((span.get('carrier_only') is True for span in ordered)):
            raise ProgramModelError('REDACTED_4538')
        return visual_program
    ordered_speaker_spans = sorted(speaker_spans, key=lambda item: (int(item['timeline_start_us']), int(item['timeline_end_us'])))
    if not ordered_speaker_spans:
        raise ProgramModelError('REDACTED_4539')
    _ordered_contiguous_ranges(ordered_speaker_spans, duration_us=duration_us, label='REDACTED_4540')
    upper_spans = sorted([span for span in spans if span.get('role') != 'speaker_anchor'], key=lambda item: (int(item['timeline_start_us']), int(item['timeline_end_us'])))
    upper_cursor = 0
    for span in upper_spans:
        start = int(span['timeline_start_us'])
        end = int(span['timeline_end_us'])
        if start < upper_cursor:
            raise ProgramModelError('REDACTED_4541')
        if end > duration_us:
            raise ProgramModelError('REDACTED_4542')
        upper_cursor = end
    upper_ranges = [(int(span['timeline_start_us']), int(span['timeline_end_us'])) for span in upper_spans]
    for speaker in speaker_spans:
        if speaker.get('carrier_only') is not True:
            continue
        start = int(speaker['timeline_start_us'])
        end = int(speaker['timeline_end_us'])
        if _covered_duration_us(start, end, upper_ranges) != end - start:
            raise ProgramModelError(f"REDACTED_4543{speaker.get('visual_span_id')} {start}-{end}")
    for audio_segment_id, audio_segment in audio_segments.items():
        if audio_segment.get('mode') != 'original':
            continue
        overlapping = [span for span in spans if _overlaps(span, audio_segment)]
        roles = {str(span.get('role', '')) for span in overlapping}
        proof_required = audio_segment.get('requires_visual_proof') is True
        if proof_required and 'proof' not in roles:
            raise ProgramModelError(f'REDACTED_4470{audio_segment_id}REDACTED_4544')
        if proof_required and len(overlapping) < 2:
            raise ProgramModelError(f'REDACTED_4470{audio_segment_id}REDACTED_4545')
    return visual_program

def validate_plan_program_projection(plan: dict[str, Any], *, programs_prevalidated: bool=False) -> dict[str, Any]:
    audio_program = plan.get('audio_program')
    visual_program = plan.get('visual_program')
    if not isinstance(audio_program, dict) or not isinstance(visual_program, dict):
        raise ProgramModelError('REDACTED_4546')
    if not programs_prevalidated:
        validate_audio_program_structure(audio_program)
        validate_visual_program(visual_program, audio_program)
    nodes = plan.get('nodes')
    segments = audio_program['segments']
    if not isinstance(nodes, list) or len(nodes) != len(segments):
        raise ProgramModelError('REDACTED_4547')
    for index, (node, segment) in enumerate(zip(nodes, segments, strict=True)):
        if int(node.get('information_hold_us', 0)) != 0:
            raise ProgramModelError('REDACTED_4548')
        voice = node.get('voice')
        if not isinstance(voice, dict):
            raise ProgramModelError(f'REDACTED_4549{index}REDACTED_4489')
        if node.get('visuals') not in (None, []):
            raise ProgramModelError(f'REDACTED_4549{index}REDACTED_4550')
        duration = int(segment['timeline_end_us']) - int(segment['timeline_start_us'])
        if voice.get('duration_us') != duration:
            raise ProgramModelError(f'REDACTED_4549{index}REDACTED_4551')
        if node.get('text') != segment.get('text'):
            raise ProgramModelError(f'REDACTED_4549{index}REDACTED_4552')
        if voice.get('mode') != segment.get('mode'):
            raise ProgramModelError(f'REDACTED_4549{index}REDACTED_4553')
        segment_rate = _playback_rate(segment.get('playback_rate'), 'REDACTED_4531')
        if abs(_playback_rate(voice.get('playback_rate'), 'REDACTED_4554') - segment_rate) > PLAYBACK_RATE_TOLERANCE:
            raise ProgramModelError(f'REDACTED_4549{index}REDACTED_4555')
        if segment.get('mode') in {'original', LOCATION_SOUND_MODE}:
            if voice.get('source_start_us') != segment.get('source_start_us'):
                raise ProgramModelError(f'REDACTED_4549{index}REDACTED_4556')
            if voice.get('source_ranges') != segment.get('source_ranges'):
                raise ProgramModelError(f'REDACTED_4549{index}REDACTED_4557')
            if voice.get('pause_cleanup') != segment.get('pause_cleanup'):
                raise ProgramModelError(f'REDACTED_4549{index}REDACTED_4558')
            source_id = str(segment.get('source_id', '')).replace('\\', '/').casefold()
            voice_path = str(voice.get('path', '')).replace('\\', '/').casefold()
            if not voice_path or not voice_path.endswith(source_id):
                raise ProgramModelError(f'REDACTED_4549{index}REDACTED_4559')
    for index, span in enumerate(visual_program['spans']):
        for field in ('path', 'framing', 'color_grade', 'audio_policy'):
            if field not in span:
                raise ProgramModelError(f'REDACTED_4507{index}REDACTED_4560{field}')
        if span.get('audio_policy') != 'mute' and (not (span.get('audio_policy') == 'visible_ambience' and 0 < float(span.get('volume', 0)) <= 2)):
            raise ProgramModelError('REDACTED_4561')
        clip_duration = int(span['timeline_end_us']) - int(span['timeline_start_us'])
        rate = _visual_playback_rate(span)
        source_start = int(span.get('display_source_start_us', span.get('source_start_us', 0)))
        source_end = span.get('source_end_us')
        required_source_duration = round(clip_duration * rate)
        if isinstance(source_end, int) and source_end - source_start + MEDIA_BOUNDARY_TOLERANCE_US < required_source_duration:
            raise ProgramModelError(f'REDACTED_4507{index}REDACTED_4562')
    if int(plan.get('rhythm', {}).get('min_gap_us', 0)) != 0:
        raise ProgramModelError('REDACTED_4563')
    return plan

def compile_visual_runtime_schedule(plan: dict[str, Any]) -> list[dict[str, Any]]:
    validate_plan_program_projection(plan)
    schedule: list[dict[str, Any]] = []
    for span in plan['visual_program']['spans']:
        start = int(span['timeline_start_us'])
        end = int(span['timeline_end_us'])
        mapping = span.get('source_timeline_mapping')
        if isinstance(mapping, dict):
            canonical_mapping = build_source_timeline_mapping(mapping)
            canonical_span_mapping = build_source_timeline_mapping(span)
            if canonical_mapping != canonical_span_mapping:
                raise ProgramModelError(f"REDACTED_4509{span.get('visual_span_id')}REDACTED_4564")
            source_start = canonical_mapping['source_start_us']
            source_end = canonical_mapping['source_end_us']
            playback_rate = canonical_mapping['playback_rate']
            if abs(playback_rate - _visual_playback_rate(span)) > PLAYBACK_RATE_TOLERANCE:
                raise ProgramModelError(f"REDACTED_4509{span.get('visual_span_id')}REDACTED_4565")
        else:
            playback_rate = _visual_playback_rate(span)
            source_start = int(span.get('display_source_start_us', span.get('source_start_us', 0)))
            source_end = source_start + round((end - start) * playback_rate)
        schedule.append({'visual_span_id': str(span['visual_span_id']), 'target_start_us': start, 'duration_us': end - start, 'source_duration_us': source_end - source_start, 'playback_rate': playback_rate, 'source_start_us': source_start, 'span': span})
    return schedule

def validate_registered_original_speech_rate(audio_program: dict[str, Any], visual_program: dict[str, Any], operation: dict[str, Any], slot: str) -> None:
    authorization = original_speech_rate_authorization(operation, slot)
    if audio_program.get('original_rate_authorization') != authorization:
        raise ProgramModelError('REDACTED_4566')
    validate_required_speech_playback_rate(audio_program, visual_program, required_rate=float((authorization or {}).get('rate', DEFAULT_SPEECH_PLAYBACK_RATE)))

def validate_required_speech_playback_rate(audio_program: dict[str, Any], visual_program: dict[str, Any], *, required_rate: float=DEFAULT_SPEECH_PLAYBACK_RATE) -> None:
    for segment in audio_program.get('segments', []):
        if not isinstance(segment, dict):
            continue
        if segment.get('mode') == LOCATION_SOUND_MODE:
            validate_location_sound_segment(segment, audio_program.get('location_sound_authorization'))
            continue
        if segment.get('mode') == 'silent':
            continue
        segment_required_rate = required_speech_rate('tts', str(segment.get('tts_backend', ''))) if segment.get('mode') == 'tts' else required_rate
        if 'playback_rate' not in segment or abs(_playback_rate(segment.get('playback_rate'), 'REDACTED_4531') - segment_required_rate) > PLAYBACK_RATE_TOLERANCE:
            raise ProgramModelError(f"REDACTED_4437{segment.get('audio_segment_id')}REDACTED_4567{segment_required_rate}REDACTED_4568")
    for span in visual_program.get('spans', []):
        if not isinstance(span, dict) or span.get('role') != 'speaker_anchor':
            continue
        overlapping_original = any((isinstance(segment, dict) and segment.get('mode') == 'original' and (segment.get('visual_binding') != 'independent_voiceover') and _overlaps(span, segment) for segment in audio_program.get('segments', [])))
        if overlapping_original and ('playback_rate' not in span or abs(_playback_rate(span.get('playback_rate'), 'REDACTED_4569') - required_rate) > PLAYBACK_RATE_TOLERANCE):
            raise ProgramModelError(f"REDACTED_4509{span.get('visual_span_id')}REDACTED_4570{required_rate}REDACTED_4568")

def analyze_program_structure(audio_program: dict[str, Any], visual_program: dict[str, Any], *, preserve_prepared_take_continuity: bool=False) -> dict[str, Any]:
    audio_segments = audio_program.get('segments', [])
    spans = visual_program.get('spans', [])
    pure_one_take = audio_program.get('program_profile') == 'one_take_quick' and visual_program.get('program_profile') == 'one_take_quick' and (len(audio_segments) == 1) and (len(spans) == 1) and isinstance(audio_segments[0], dict) and (audio_segments[0].get('mode') == 'original') and isinstance(spans[0], dict) and (spans[0].get('role') == 'speaker_anchor')
    risks: list[str] = []
    for segment in audio_segments:
        if not isinstance(segment, dict) or segment.get('mode') != 'original':
            continue
        segment_id = str(segment.get('audio_segment_id', ''))
        overlapping = [span for span in spans if isinstance(span, dict) and _overlaps(span, segment)]
        roles = [str(span.get('role', '')) for span in overlapping]
        if len(set(roles)) == 1 and (not pure_one_take) and (not preserve_prepared_take_continuity) and (int(segment.get('timeline_end_us', 0)) - int(segment.get('timeline_start_us', 0)) > MAXIMUM_VISIBLE_SHOT_DURATION_US):
            risks.append(f'{segment_id}REDACTED_4571')
    visual_boundaries = {int(span.get('timeline_end_us', -1)) for span in spans if isinstance(span, dict) and span.get('role') != 'speaker_anchor'}
    audio_boundaries = {int(segment.get('timeline_end_us', -1)) for segment in audio_segments[:-1] if isinstance(segment, dict)}
    if visual_boundaries and visual_boundaries <= audio_boundaries:
        risks.append('REDACTED_4572')
    return {'passed': not risks, 'risks': risks}
