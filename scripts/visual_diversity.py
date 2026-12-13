from __future__ import annotations
try:
    from scripts.aheng_media_reuse import initial_batch_reuse_allowed, media_reuse_allowed, permitted_slots
except ImportError:
    from aheng_media_reuse import initial_batch_reuse_allowed, media_reuse_allowed, permitted_slots
import json
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable
try:
    from scripts.aheng_visual_layout import DUAL_TRACK, SINGLE_TRACK, resolve_visual_layout
except ImportError:
    from aheng_visual_layout import DUAL_TRACK, SINGLE_TRACK, resolve_visual_layout

class VisualDiversityError(RuntimeError):
    pass

def deterministic_quick_cut_plan(document: dict[str, Any]) -> bool:
    return str(document.get('project', {}).get('editing_profile', '')).strip() == 'deterministic_quick_cut_v1'
MULTI_DISH_FAST_CUT_MIN_US = 800000
FOOD_MENTION_CONTRACT_VERSION = 5
_FOOD_NAME_HINTS = ('REDACTED_4721', 'REDACTED_339', 'REDACTED_298', 'REDACTED_4722', 'REDACTED_140', 'REDACTED_4723', 'REDACTED_4724', 'REDACTED_4726', 'REDACTED_4718', 'REDACTED_10520', 'REDACTED_10521', 'REDACTED_10522', 'REDACTED_10523', 'REDACTED_10524', 'REDACTED_160', 'REDACTED_10525', 'REDACTED_145', 'REDACTED_146', 'REDACTED_144', 'REDACTED_10526', 'REDACTED_139', 'REDACTED_10527', 'REDACTED_10528', 'REDACTED_4725', 'REDACTED_10529', 'REDACTED_97', 'REDACTED_157', 'REDACTED_4752', 'REDACTED_10530', 'REDACTED_10531', 'REDACTED_4727', 'REDACTED_148', 'REDACTED_10532', 'REDACTED_10533', 'REDACTED_10534', 'REDACTED_10535')
_GENERIC_FOOD_CATEGORIES = re.compile('REDACTED_10536')
_FOOD_NOUN_HEAD = re.compile('(?:' + 'REDACTED_401'.join((re.escape(head) for head in _FOOD_NAME_HINTS)) + 'REDACTED_10537')

@lru_cache(maxsize=2048)
def food_noun_spans(sentence: str) -> tuple[tuple[str, int, int], ...]:
    import logging
    import jieba
    import jieba.posseg
    jieba.setLogLevel(logging.WARNING)
    names: list[tuple[str, int, int]] = []
    nouns: list[str] = []
    noun_start = 0
    offset = 0

    def flush() -> None:
        name = ''.join(nouns)
        surface = re.search('REDACTED_10538', name)
        if name and (not surface) and _FOOD_NOUN_HEAD.search(name) and (not _GENERIC_FOOD_CATEGORIES.fullmatch(name)):
            names.append((name, noun_start, noun_start + len(name)))
        nouns.clear()
    tokens = list(jieba.posseg.cut(sentence))
    for index, token in enumerate(tokens):
        if _GENERIC_FOOD_CATEGORIES.fullmatch(token.word):
            flush()
        elif token.flag.startswith('n') or (token.word == 'REDACTED_10539' and token.flag == 'q' and (index + 1 < len(tokens)) and tokens[index + 1].flag.startswith('n') and _FOOD_NOUN_HEAD.search(tokens[index + 1].word)):
            if not nouns:
                noun_start = offset
            nouns.append(token.word)
            if _FOOD_NOUN_HEAD.search(token.word):
                flush()
        elif token.flag == 'v' and len(token.word) > 1 and _FOOD_NOUN_HEAD.search(token.word):
            flush()
            names.append((token.word, offset, offset + len(token.word)))
        else:
            flush()
        offset += len(token.word)
    flush()
    return tuple(names)

def multi_dish_food_spans(text: Any) -> tuple[tuple[str, int, int], ...]:
    import jieba.posseg
    if not isinstance(text, str) or not text.strip():
        return ()
    if re.search('REDACTED_10540', text):
        return ()
    best: list[tuple[str, int, int]] = []
    connectors = {'REDACTED_191', ',', 'REDACTED_254', 'REDACTED_10541', 'REDACTED_10542', 'REDACTED_10543', 'REDACTED_10544', 'REDACTED_10545', 'REDACTED_10546', 'REDACTED_10547', 'REDACTED_10548', 'REDACTED_10549', 'REDACTED_10550', 'REDACTED_248'}
    for match in re.finditer('REDACTED_10551', text):
        sentence = match.group(0)
        list_signal = bool(re.search('REDACTED_10552', sentence))
        groups: list[list[tuple[str, int, int]]] = []
        previous_end: int | None = None
        for name, start, end in food_noun_spans(sentence):
            bridge = list(jieba.posseg.cut(sentence[previous_end:start])) if previous_end is not None else []
            linked = previous_end is not None and previous_end == start and list_signal or (bool(bridge) and any((token.word in connectors for token in bridge)) and all((token.word.isspace() or token.word in connectors or token.flag in {'a', 'ad', 'an', 'd', 'm', 'q', 'uj'} for token in bridge)))
            if not linked:
                groups.append([])
            groups[-1].append((name, match.start() + start, match.start() + end))
            previous_end = end
        for group in groups:
            distinct: list[tuple[str, tuple[str, int, int]]] = []
            for span in group:
                name = span[0]
                identity = re.sub('REDACTED_10553', '', name)
                if any((identity.endswith(old_id) or old_id.endswith(identity) for old_id, _ in distinct)):
                    continue
                distinct.append((identity, span))
            if len(distinct) > len(best):
                best = [span for _, span in distinct]
    return tuple(best) if len(best) >= 2 else ()

@lru_cache(maxsize=4096)
def visual_content_groups(text: str) -> frozenset[str]:
    groups = {'REDACTED_4713'} if str(text).strip() in {'REDACTED_4713', 'REDACTED_10554'} else set()
    if re.search('REDACTED_10555', str(text)):
        groups.add('REDACTED_158')
    if re.search('REDACTED_10556', str(text)):
        groups.add('REDACTED_10557')
    if re.search('REDACTED_10558', str(text)):
        groups.add('REDACTED_4717')
    foods = food_noun_spans(str(text))
    for name, _start, _end in foods:
        if name != str(text):
            groups.update(visual_content_groups(name))
    if not groups and foods:
        groups.add('REDACTED_4713')
    return frozenset(groups)

def visual_subject_text(text: str) -> str:
    for clause in re.split('REDACTED_10559', str(text)):
        if visual_content_groups(clause):
            return clause if re.search('REDACTED_10560', clause) else str(text)
    return str(text)

def food_list_visual_context(text: Any) -> dict[str, Any] | None:
    foods = [name for name, _start, _end in multi_dish_food_spans(text)]
    if len(foods) < 2:
        return None
    if re.search('REDACTED_10561', str(text)):
        return None
    return {'named_food_items': foods, 'target_min_us': MULTI_DISH_FAST_CUT_MIN_US}

def visual_source_interval(visual: dict[str, Any]) -> tuple[str, int, int]:
    source = str(visual.get('source_id') or visual.get('source_path') or visual.get('path') or visual.get('source', '')).strip().replace('\\', '/').casefold()
    start_us = int(visual.get('source_start_us', visual.get('display_source_start_us', -1)))
    raw_end = visual.get('source_end_us')
    if raw_end is None:
        raw_end = start_us + int(visual.get('duration_us', 0))
    return (source, start_us, int(raw_end))

def visual_occupancy_parts(visual: dict[str, Any]) -> list[dict[str, Any]]:
    parts = visual.get('canonical_lower_parts')
    if isinstance(parts, list):
        concrete = [part for part in parts if isinstance(part, dict)]
        if concrete:
            return concrete
    return [visual]

def _visual_playback_instance(visual: dict[str, Any]) -> str:
    return str(visual.get('playback_instance_id') or visual.get('lower_track_id', '')).strip()

def cross_slot_aroll_reuse_allowed(left: dict[str, Any], right: dict[str, Any], shareable_candidates: frozenset[str]=frozenset()) -> bool:
    left_slot, right_slot = (str(left.get('slot', '')), str(right.get('slot', '')))
    return bool(left_slot and right_slot and (left_slot != right_slot))

def visual_uses_conflict(left: dict[str, Any], right: dict[str, Any], shareable_candidates: frozenset[str]=frozenset()) -> bool:
    if left.get('slot') and left.get('slot') == right.get('slot'):
        return False
    if cross_slot_aroll_reuse_allowed(left, right, shareable_candidates):
        return False
    for left_part in visual_occupancy_parts(left):
        for right_part in visual_occupancy_parts(right):
            left_instance = _visual_playback_instance(left_part)
            right_instance = _visual_playback_instance(right_part)
            if left_instance and left_instance == right_instance:
                continue
            left_source, left_start, left_end = visual_source_interval(left_part)
            right_source, right_start, right_end = visual_source_interval(right_part)
            if left_source and left_source == right_source and (left_start < right_end) and (right_start < left_end):
                return True
    return False

def _visual_source_id(visual: dict[str, Any]) -> str:
    return visual_source_interval(visual)[0]

def _visual_source_interval(visual: dict[str, Any]) -> tuple[int, int]:
    _source, start_us, end_us = visual_source_interval(visual)
    return (start_us, end_us)

def _aroll_broll_conflicts(base: dict[str, Any], proof: dict[str, Any], candidates: dict[str, dict[str, Any]] | None) -> list[str]:
    base_candidate_id = str(base.get('visual_candidate_id', '')).strip()
    proof_candidate_id = str(proof.get('visual_candidate_id', '')).strip()
    base_support_id = str(base.get('visual_support_id', '')).strip()
    proof_support_id = str(proof.get('visual_support_id', '')).strip()
    base_source = _visual_source_id(base)
    proof_source = _visual_source_id(proof)
    base_start, base_end = _visual_source_interval(base)
    proof_start, proof_end = _visual_source_interval(proof)
    conflicts: list[str] = []
    if base_candidate_id and base_candidate_id == proof_candidate_id:
        conflicts.append(f'REDACTED_10562{base_candidate_id}')
    if base_support_id and base_support_id == proof_support_id:
        conflicts.append(f'REDACTED_10563{base_support_id}')
    if base_source and base_source == proof_source and (base_start < proof_end) and (proof_start < base_end):
        conflicts.append(f'REDACTED_10564{Path(base_source).name}:{base_start}-{base_end}/{proof_start}-{proof_end}')
    return conflicts

def _validate_aroll_broll_rows(base_rows: list[tuple[str, dict[str, Any]]], proof_rows: list[tuple[str, dict[str, Any]]], *, label: str, candidates: dict[str, dict[str, Any]] | None) -> None:
    return None

def validate_aroll_broll_separation(node: dict[str, Any], *, label: str='node', candidates: dict[str, dict[str, Any]] | None=None) -> None:
    visuals = node.get('visuals', [])
    if not isinstance(visuals, list):
        raise VisualDiversityError(f'{label}REDACTED_10565')
    base_rows = [(str(index), visual) for index, visual in enumerate(visuals) if isinstance(visual, dict) and visual.get('role') in {'speaker_base', 'aroll'}]
    proof_rows = [(str(index), visual) for index, visual in enumerate(visuals) if isinstance(visual, dict) and visual.get('role') == 'proof']
    _validate_aroll_broll_rows(base_rows, proof_rows, label=label, candidates=candidates)

def validate_plan_aroll_broll_separation(plan: dict[str, Any], *, label: str='plan', candidates: dict[str, dict[str, Any]] | None=None) -> None:
    validate_visible_shot_duration(plan, label=label)
    try:
        from scripts.aheng_visual_repetition import assert_repetition_budget
    except ImportError:
        from aheng_visual_repetition import assert_repetition_budget
    try:
        assert_repetition_budget(plan, label=label)
    except ValueError as exc:
        raise VisualDiversityError(str(exc)) from exc

def carrier_only_visual_indices(node: dict[str, Any], *, label: str='node') -> set[int]:
    visuals = node.get('visuals', [])
    if not isinstance(visuals, list):
        raise VisualDiversityError(f'{label}REDACTED_10565')
    validate_aroll_broll_separation(node, label=label)
    for visual_index, visual in enumerate(visuals):
        if not isinstance(visual, dict):
            continue
        if 'carrier_only' in visual and (not isinstance(visual['carrier_only'], bool)):
            raise VisualDiversityError(f'{label}REDACTED_10566{visual_index}REDACTED_10567')
    hidden = {visual_index for visual_index, visual in enumerate(visuals) if isinstance(visual, dict) and visual.get('carrier_only') is True}
    if not hidden:
        return set()
    if len(hidden) != 1:
        raise VisualDiversityError(f'{label}REDACTED_10568')
    voice = node.get('voice')
    if not isinstance(voice, dict) or str(voice.get('mode', '')) != 'original':
        raise VisualDiversityError(f'{label}REDACTED_10569')
    carrier_index = next(iter(hidden))
    carrier = visuals[carrier_index]
    if carrier.get('role') != 'speaker_base':
        raise VisualDiversityError(f'{label}REDACTED_10566{carrier_index}REDACTED_10570')
    try:
        voice_duration_us = int(voice.get('duration_us', 0))
    except (TypeError, ValueError) as exc:
        raise VisualDiversityError(f'{label}REDACTED_10571') from exc
    if voice_duration_us <= 0:
        raise VisualDiversityError(f'{label}REDACTED_10571')
    intervals: list[tuple[int, int, int]] = []
    for visual_index, visual in enumerate(visuals):
        if not isinstance(visual, dict) or visual.get('role') != 'proof':
            continue
        if visual.get('duration_us') is None:
            raise VisualDiversityError(f'{label}REDACTED_10566{visual_index}REDACTED_10572')
        try:
            start_us = int(visual.get('offset_us', 0))
            duration_us = int(visual['duration_us'])
        except (TypeError, ValueError) as exc:
            raise VisualDiversityError(f'{label}REDACTED_10566{visual_index}REDACTED_10573') from exc
        end_us = start_us + duration_us
        if start_us < 0 or duration_us <= 0 or end_us > voice_duration_us:
            raise VisualDiversityError(f'{label}REDACTED_10566{visual_index}REDACTED_10574')
        intervals.append((start_us, end_us, visual_index))
    intervals.sort()
    cursor_us = 0
    for start_us, end_us, _visual_index in intervals:
        if start_us > cursor_us:
            raise VisualDiversityError(f'{label}REDACTED_10575{cursor_us},{start_us})')
        cursor_us = max(cursor_us, end_us)
    if cursor_us != voice_duration_us:
        raise VisualDiversityError(f'{label}REDACTED_10576{cursor_us}REDACTED_10577{voice_duration_us}')
    return hidden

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
MINIMUM_VISIBLE_SHOT_DURATION_US = 1200000
MAXIMUM_VISIBLE_SHOT_DURATION_US = 2500000
VISIBLE_SHOT_BOUNDARY_TOLERANCE_US = 0

def visible_shot_duration_contract() -> dict:
    return {'target_min_us': MINIMUM_VISIBLE_SHOT_DURATION_US, 'target_max_us': MAXIMUM_VISIBLE_SHOT_DURATION_US, 'hard_min_us': 1, 'hard_max_us': None, 'boundary_tolerance_us': 0}

def visible_shot_duration_allowed(duration_us: int) -> bool:
    contract = visible_shot_duration_contract()
    return int(duration_us) >= contract['hard_min_us'] and (contract['hard_max_us'] is None or int(duration_us) <= contract['hard_max_us'])

def _uncovered_intervals(start_us: int, end_us: int, covers: list[tuple[int, int]]) -> list[tuple[int, int]]:
    visible: list[tuple[int, int]] = []
    cursor = start_us
    for left, right in sorted(covers):
        if right <= start_us or left >= end_us:
            continue
        left = max(start_us, left)
        right = min(end_us, right)
        if right <= cursor:
            continue
        if left > cursor:
            visible.append((cursor, left))
        cursor = max(cursor, right)
        if cursor >= end_us:
            break
    if cursor < end_us:
        visible.append((cursor, end_us))
    return visible

def continuous_visual_pair(prior: dict[str, Any], item: dict[str, Any]) -> bool:
    same_instance = bool(item.get('playback_instance_id')) and item.get('playback_instance_id') == prior.get('playback_instance_id')
    source = visual_source_interval(item)[0]
    source_continues = bool(source) and source == visual_source_interval(prior)[0] and (abs(int(prior.get('source_end_us', -10)) - int(item.get('source_start_us', -20))) <= 1)
    return prior['timeline_end_us'] == item['timeline_start_us'] and prior.get('role') == item.get('role') and (prior.get('clip_settings', {}) == item.get('clip_settings', {})) and (source_continues or (same_instance and item.get('role') == 'speaker_anchor'))

def _continuous_visible_spans(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for item in sorted(rows, key=lambda row: int(row['timeline_start_us'])):
        prior = result[-1] if result else None
        if prior is not None and continuous_visual_pair(prior, item):
            prior['timeline_end_us'] = item['timeline_end_us']
            prior['source_end_us'] = item.get('source_end_us')
            prior['visual_span_id'] = f"{prior.get('visual_span_id', '')}+{item.get('visual_span_id', '')}"
            prior['member_visual_span_ids'].append(str(item.get('visual_span_id', '')))
        else:
            result.append({**item, 'member_visual_span_ids': [str(item.get('visual_span_id', ''))]})
    return result

def visible_interval_members(interval: dict[str, Any], spans: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    identities = interval.get('visual_span_ids', [])
    if not identities or len(identities) != len(set(identities)) or any((identity not in spans for identity in identities)):
        raise VisualDiversityError('REDACTED_10578')
    start, end = (int(interval['timeline_start_us']), int(interval['timeline_end_us']))
    members = sorted((spans[identity] for identity in identities if int(spans[identity]['timeline_start_us']) < end and int(spans[identity]['timeline_end_us']) > start), key=lambda row: int(row['timeline_start_us']))
    if not members:
        raise VisualDiversityError('REDACTED_10579')
    return members

def visible_roll_exposure(plan: dict[str, Any]) -> dict[str, Any]:
    visual_program = plan.get('visual_program')
    if isinstance(visual_program, dict):
        rows = [item for item in visual_program.get('spans', []) if isinstance(item, dict)]
        if resolve_visual_layout(visual_program.get('visual_layout'), default=DUAL_TRACK) == SINGLE_TRACK:
            rows = _continuous_visible_spans(rows)
            intervals = [{'visual_id': str(item.get('visual_span_id') or index), 'visual_span_ids': list(item['member_visual_span_ids']), 'role': str(item.get('role') or 'proof'), 'interval_index': 0, 'timeline_start_us': int(item['timeline_start_us']), 'timeline_end_us': int(item['timeline_end_us']), 'duration_us': int(item['timeline_end_us']) - int(item['timeline_start_us'])} for index, item in enumerate(rows)]
            return {'method': 'single_track_sequence', 'aroll_count': len(rows), 'broll_count': 0, 'visible_shot_count': len(rows), 'aroll_visible_duration_us': sum((item['duration_us'] for item in intervals)), 'broll_visible_duration_us': 0, 'fully_hidden_aroll': [], 'visible_intervals': intervals}
        raw_a_rows = sorted([item for item in rows if item.get('role') == 'speaker_anchor'], key=lambda item: int(item.get('timeline_start_us', -1)))
        a_rows = _continuous_visible_spans(raw_a_rows)
        upper_rows = [item for item in rows if item.get('role') != 'speaker_anchor']
        b_rows = _continuous_visible_spans(upper_rows)
        full_frame_covers = [(int(item['timeline_start_us']), int(item['timeline_end_us'])) for item in upper_rows if str(item.get('coverage_mode', 'full_frame')) != 'partial_overlay']
        hidden_aroll: list[str] = []
        visible_intervals_detail: list[dict[str, Any]] = []
        aroll_count = 0
        aroll_visible_duration_us = 0
        for index, item in enumerate(a_rows):
            start = int(item['timeline_start_us'])
            end = int(item['timeline_end_us'])
            exposed = _uncovered_intervals(start, end, full_frame_covers)
            if exposed:
                aroll_count += len(exposed)
                aroll_visible_duration_us += sum((right - left for left, right in exposed))
                for interval_index, (left, right) in enumerate(exposed):
                    visible_intervals_detail.append({'visual_id': str(item.get('visual_span_id') or index), 'visual_span_ids': list(item['member_visual_span_ids']), 'role': 'speaker_anchor', 'interval_index': interval_index, 'timeline_start_us': left, 'timeline_end_us': right, 'duration_us': right - left})
            else:
                hidden_aroll.append(str(item.get('visual_span_id') or index))
        for index, item in enumerate(b_rows):
            left = int(item['timeline_start_us'])
            right = int(item['timeline_end_us'])
            visible_intervals_detail.append({'visual_id': str(item.get('visual_span_id') or index), 'visual_span_ids': list(item['member_visual_span_ids']), 'role': str(item.get('role') or 'proof'), 'interval_index': 0, 'timeline_start_us': left, 'timeline_end_us': right, 'duration_us': right - left})
        return {'method': 'physical_track_overlap', 'aroll_count': aroll_count, 'aroll_playback_instance_count': len({str(item.get('playback_instance_id', '')) for item in a_rows if str(item.get('playback_instance_id', ''))}), 'broll_count': len(b_rows), 'visible_shot_count': aroll_count + len(b_rows), 'aroll_visible_duration_us': aroll_visible_duration_us, 'broll_visible_duration_us': sum((int(item['timeline_end_us']) - int(item['timeline_start_us']) for item in b_rows)), 'fully_hidden_aroll': hidden_aroll, 'visible_intervals': visible_intervals_detail}
    aroll_count = 0
    broll_count = 0
    aroll_visible_duration_us = 0
    broll_visible_duration_us = 0
    hidden_aroll: list[str] = []
    visible_intervals_detail: list[dict[str, Any]] = []
    rhythm = plan.get('rhythm', {})
    bpm = rhythm.get('bpm') if isinstance(rhythm, dict) else None
    subdivision = rhythm.get('subdivision') if isinstance(rhythm, dict) else None

    def visual_duration(visual: dict[str, Any], fallback: int) -> int:
        if visual.get('duration_us') is not None:
            return int(visual['duration_us'])
        units = visual.get('units')
        if isinstance(units, int) and (not isinstance(units, bool)) and isinstance(bpm, (int, float)) and (not isinstance(bpm, bool)) and isinstance(subdivision, int) and (not isinstance(subdivision, bool)) and (float(bpm) > 0) and (subdivision > 0):
            return round(60000000 / float(bpm) / subdivision * units)
        return fallback
    for node_index, node in enumerate(plan.get('nodes', [])):
        if not isinstance(node, dict):
            continue
        voice_duration = int(node.get('voice', {}).get('duration_us', 0))
        visuals = node.get('visuals', [])
        proof_covers: list[tuple[int, int]] = []
        for visual_index, visual in enumerate(visuals):
            if not isinstance(visual, dict) or visual.get('role') != 'proof':
                continue
            start = int(visual.get('offset_us', 0))
            duration = visual_duration(visual, 0)
            if duration <= 0:
                continue
            broll_count += 1
            broll_visible_duration_us += duration
            visible_intervals_detail.append({'visual_id': f'{node_index}/{visual_index}', 'role': 'proof', 'interval_index': 0, 'timeline_start_us': start, 'timeline_end_us': start + duration, 'duration_us': duration})
            if str(visual.get('coverage_mode', 'full_frame')) != 'partial_overlay':
                proof_covers.append((start, start + duration))
        for visual_index, visual in enumerate(visuals):
            if not isinstance(visual, dict) or visual.get('role') not in {'speaker_base', 'aroll'}:
                continue
            start = int(visual.get('offset_us', 0))
            duration = visual_duration(visual, voice_duration)
            end = start + duration
            visible_intervals = _uncovered_intervals(start, end, proof_covers)
            if visible_intervals and visual.get('carrier_only') is not True:
                aroll_count += len(visible_intervals)
                aroll_visible_duration_us += sum((right - left for left, right in visible_intervals))
                for interval_index, (left, right) in enumerate(visible_intervals):
                    visible_intervals_detail.append({'visual_id': f'{node_index}/{visual_index}', 'role': str(visual.get('role') or 'speaker_base'), 'interval_index': interval_index, 'timeline_start_us': left, 'timeline_end_us': right, 'duration_us': right - left})
            else:
                hidden_aroll.append(f'{node_index}/{visual_index}')
    return {'method': 'physical_track_overlap', 'aroll_count': aroll_count, 'broll_count': broll_count, 'visible_shot_count': aroll_count + broll_count, 'aroll_visible_duration_us': aroll_visible_duration_us, 'broll_visible_duration_us': broll_visible_duration_us, 'fully_hidden_aroll': hidden_aroll, 'visible_intervals': visible_intervals_detail}

def validate_visible_shot_duration(plan: dict[str, Any], *, label: str) -> None:
    exposure = visible_roll_exposure(plan)
    contract = visible_shot_duration_contract()
    too_short = [item for item in exposure.get('visible_intervals', []) if int(item.get('duration_us', 0)) < contract['hard_min_us']]
    too_long = [item for item in exposure.get('visible_intervals', []) if contract['hard_max_us'] is not None and int(item.get('duration_us', 0)) > contract['hard_max_us']]

    def describe(items: list[dict[str, Any]]) -> str:
        details = 'REDACTED_749'.join((f"{item.get('role')} {item.get('visual_id')} [{int(item.get('timeline_start_us', 0))},{int(item.get('timeline_end_us', 0))}) {int(item.get('duration_us', 0)) / 1000000:.3f}REDACTED_2754" for item in items[:8]))
        return details + (f'REDACTED_10580{len(items)}REDACTED_10089' if len(items) > 8 else '')
    if too_short:
        raise VisualDiversityError(f'{label}REDACTED_10581{describe(too_short)}')
    if too_long:
        raise VisualDiversityError(f'{label}REDACTED_10582{describe(too_long)}')

def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(value, dict):
        raise VisualDiversityError(f'REDACTED_10583{path}')
    return value

def _slot_key(slot: str) -> tuple[str, int, str]:
    match = re.fullmatch('REDACTED_4804', slot.upper())
    if not match:
        return (slot.upper(), -1, slot.upper())
    return (match.group(1), int(match.group(2) or 0), slot.upper())

def _manifest_slots(package_root: Path) -> list[str]:
    slots: set[str] = set()
    manifest_path = package_root / 'production-manifest.json'
    if manifest_path.is_file():
        try:
            versions = _read_json(manifest_path).get('versions', [])
            slots.update((str(item.get('slot', '')).strip().upper() for item in versions if isinstance(item, dict) and str(item.get('slot', '')).strip()))
        except (OSError, UnicodeError, json.JSONDecodeError, VisualDiversityError):
            pass
    plan_root = package_root / 'REDACTED_2897'
    if plan_root.is_dir():
        slots.update((path.stem.upper() for path in plan_root.glob('REDACTED_1264')))
    return sorted(slots, key=_slot_key)

def _source_key(value: str, package_root: Path) -> str:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = package_root / path
    return str(path.resolve()).casefold()

def visual_source_sequence(rows: Iterable[dict[str, Any]], root: Path | None=None) -> tuple:
    sequence = []
    for row in sorted(rows, key=lambda r: int(r.get('visible_timeline_start_us', r.get('timeline_start_us', 0)))):
        source = str(row.get('source_id') or row.get('source_path') or row.get('source') or '')
        source = _source_key(source, root) if root is not None else source.replace('\\', '/').casefold()
        start, end = (int(row['source_start_us']), int(row['source_end_us']))
        if sequence and sequence[-1][0] == source and (start <= sequence[-1][2]) and (end >= sequence[-1][1]):
            previous = sequence.pop()
            sequence.append((source, min(previous[1], start), max(previous[2], end)))
        else:
            sequence.append((source, start, end))
    return tuple(sequence)

def visual_sequences_match(left: tuple, right: tuple, *, prefix: bool=False) -> bool:
    return bool(left and right and (len(left) <= len(right) if prefix else len(left) == len(right)) and all((a[0] == b[0] and max(a[1], b[1]) < min(a[2], b[2]) for a, b in zip(left, right))))

def single_track_plan(plan: dict[str, Any]) -> bool:
    return plan.get('visual_program', {}).get('visual_layout', plan.get('project', {}).get('visual_layout')) == SINGLE_TRACK

def _format_ids(values: Iterable[str], limit: int=8) -> str:
    ordered = sorted({str(item) for item in values}, key=str.casefold)
    head = ordered[:limit]
    suffix = f'REDACTED_10580{len(ordered)}REDACTED_10584' if len(ordered) > limit else ''
    return 'REDACTED_191'.join(head) + suffix

def _normalized_text(value: Any) -> str:
    return re.sub('REDACTED_5498', '', str(value or ''), flags=re.UNICODE).casefold()

def _event_spine_signature(story: dict[str, Any]) -> str:
    rows: list[dict[str, Any]] = []
    for event in story.get('writing_context', {}).get('event_spine', []):
        if not isinstance(event, dict):
            continue
        rows.append({'story_function_id': str(event.get('story_function_id', '')).strip(), 'event_type': str(event.get('event_type', '')).strip(), 'evidence_mode': str(event.get('evidence_mode', '')).strip(), 'statement': _normalized_text(event.get('statement')), 'candidate_id': str(event.get('candidate_id', '')).strip(), 'source_id': str(event.get('source_id', '')).strip().replace('\\', '/').casefold(), 'source_start_us': event.get('source_start_us'), 'source_end_us': event.get('source_end_us'), 'evidence_refs': sorted((str(item).strip() for item in event.get('evidence_refs', []) if str(item).strip()))})
    if not rows:
        return ''
    return json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(',', ':'))

def _content_diversity_errors(root: Path, regular_slots: list[str]) -> dict[str, list[str]]:
    try:
        from scripts.aheng_stage_contracts import BATCH_CONTENT_TASK, stories_are_near_duplicates
    except ImportError:
        from aheng_stage_contracts import BATCH_CONTENT_TASK, stories_are_near_duplicates
    documents: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    errors: dict[str, list[str]] = defaultdict(list)
    for slot in regular_slots:
        story_path = root / 'REDACTED_1297' / f'{slot}_story.json'
        copy_path = root / 'REDACTED_1325' / f'{slot}_copy.json'
        if not story_path.is_file() or not copy_path.is_file():
            continue
        try:
            documents[slot] = (_read_json(story_path), _read_json(copy_path))
        except (OSError, UnicodeError, json.JSONDecodeError, VisualDiversityError) as exc:
            errors[slot].append(f'REDACTED_10585{exc}')
    fields: dict[str, dict[str, list[str]]] = {'REDACTED_10586': defaultdict(list), 'REDACTED_10587': defaultdict(list)}
    for slot, (story, copy) in documents.items():
        signatures = {'REDACTED_10586': _normalized_text(copy.get('script')), 'REDACTED_10587': _event_spine_signature(story)}
        for label, signature in signatures.items():
            if media_reuse_allowed(story, slot) and label == 'REDACTED_10587':
                continue
            if signature:
                fields[label][signature].append(slot)
    for label, groups in fields.items():
        for slots in groups.values():
            if len(slots) < 2:
                continue
            ordered = sorted(slots, key=_slot_key)
            if label == 'REDACTED_10587':
                ordered = sorted({slot for i, left in enumerate(ordered) for right in ordered[i + 1:] if not initial_batch_reuse_allowed(left, right) for slot in (left, right)}, key=_slot_key)
                if not ordered:
                    continue
            message = f"REDACTED_10588{','.join(ordered)}REDACTED_5661{label}REDACTED_10589"
            for slot in ordered:
                errors[slot].append(message)
    ordered = sorted(documents, key=_slot_key)
    for index, left_slot in enumerate(ordered):
        for right_slot in ordered[index + 1:]:
            left_story, left_copy = documents[left_slot]
            right_story, right_copy = documents[right_slot]
            if stories_are_near_duplicates({**left_story, **left_copy}, {**right_story, **right_copy}):
                message = f'REDACTED_10588{left_slot},{right_slot}REDACTED_10590' + BATCH_CONTENT_TASK
                errors[left_slot].append(message)
                errors[right_slot].append(message)
    return errors

def audit_visual_diversity(package_root: str | Path, *, focus_slots: Iterable[str] | None=None, plan_overrides: dict[str, dict[str, Any]] | None=None, materials_override: dict[str, Any] | None=None) -> dict[str, Any]:
    root = Path(package_root).expanduser().resolve()
    materials_path = root / 'REDACTED_1297' / 'materials.json'
    if not materials_path.is_file():
        raise VisualDiversityError(f'REDACTED_10591{materials_path}')
    materials = materials_override if isinstance(materials_override, dict) else _read_json(materials_path)
    try:
        from scripts.aheng_shot_allocator import unique_food_reuse_candidates
        from scripts.material_result_contract import observed_visual_candidates
    except ImportError:
        from aheng_shot_allocator import unique_food_reuse_candidates
        from material_result_contract import observed_visual_candidates
    candidates = {str(item['candidate_id']): item for item in observed_visual_candidates(materials) if str(item.get('candidate_id', '')).strip()}
    shareable = unique_food_reuse_candidates(candidates)
    requested = {str(item).strip().upper() for item in focus_slots or [] if str(item).strip()}
    overrides = {str(slot).strip().upper(): plan for slot, plan in (plan_overrides or {}).items() if str(slot).strip() and isinstance(plan, dict)}
    plan_slots = sorted(set(_manifest_slots(root)) | set(overrides), key=_slot_key)
    plans: dict[str, dict[str, Any]] = {}
    plan_errors: dict[str, list[str]] = defaultdict(list)
    for slot in plan_slots:
        if slot in overrides:
            plan = overrides[slot]
            package = plan.get('package', {})
            if str(package.get('slot', '')).strip().upper() != slot:
                plan_errors[slot].append('REDACTED_10592')
                continue
            plans[slot] = plan
            continue
        plan_path = root / 'REDACTED_2897' / f'{slot}REDACTED_454'
        if not plan_path.is_file():
            continue
        try:
            plan = _read_json(plan_path)
        except (OSError, UnicodeError, json.JSONDecodeError, VisualDiversityError) as exc:
            plan_errors[slot].append(f'REDACTED_10593{exc}')
            continue
        package = plan.get('package', {})
        if str(package.get('slot', '')).strip().upper() != slot:
            plan_errors[slot].append('REDACTED_10594')
            continue
        plans[slot] = plan
    regular_slots = [slot for slot in sorted(plans, key=_slot_key) if plans[slot].get('project', {}).get('one_take_original_only') is not True]
    one_take_slots = [slot for slot in sorted(plans, key=_slot_key) if slot not in regular_slots]
    if not requested:
        requested = set(plans)
    errors_by_slot: dict[str, list[str]] = {slot: list(plan_errors.get(slot, [])) for slot in sorted(plans, key=_slot_key)}
    separation_failed_slots: set[str] = set()
    for slot, plan in plans.items():
        try:
            validate_plan_aroll_broll_separation(plan, label=f'{slot}REDACTED_10595', candidates=candidates)
        except VisualDiversityError as exc:
            errors_by_slot.setdefault(slot, []).append(str(exc))
            separation_failed_slots.add(slot)
    uses: list[dict[str, Any]] = []
    one_take_uses: list[dict[str, Any]] = []
    used_candidate_ids: set[str] = set()
    for slot in regular_slots:
        copy_path = root / 'REDACTED_1325' / f'{slot}_copy.json'
        try:
            copy_beats = _read_json(copy_path).get('beats', [])
        except (OSError, UnicodeError, json.JSONDecodeError, VisualDiversityError):
            copy_beats = []
        visual_program = plans[slot].get('visual_program')
        if isinstance(visual_program, dict):
            audio_segments = {str(item.get('audio_segment_id', '')): item for item in plans[slot].get('audio_program', {}).get('segments', []) if isinstance(item, dict)}
            beat_indices = {str(item.get('event_id', '')): index for index, item in enumerate(copy_beats) if isinstance(item, dict)}
            for visual_index, visual in enumerate(visual_program.get('spans', [])):
                if not isinstance(visual, dict):
                    continue
                if visual.get('role') == 'speaker_anchor' and visual.get('carrier_only') is True:
                    continue
                candidate_id = str(visual.get('visual_candidate_id', '')).strip()
                source_value = str(visual.get('source_path') or visual.get('path') or '').strip()
                if not candidate_id or not source_value:
                    continue
                supported_ids = visual.get('supports_audio_segment_ids', [])
                supported_segments = [audio_segments[str(item)] for item in supported_ids if str(item) in audio_segments]
                event_id = str(supported_segments[0].get('delivery_event_id', '') if supported_segments else '').strip()
                candidate = candidates.get(candidate_id, {})
                source_start_us = int(visual.get('display_source_start_us', visual.get('source_start_us', 0)))
                source_end_us = int(visual.get('source_end_us', source_start_us + int(visual.get('timeline_end_us', 0)) - int(visual.get('timeline_start_us', 0))))
                uses.append({'slot': slot, 'node': beat_indices.get(event_id, 0), 'visual_index': visual_index, 'candidate_id': candidate_id, 'source': _source_key(source_value, root), 'source_name': Path(source_value).name, 'source_start_us': source_start_us, 'source_end_us': source_end_us, 'shot_family_id': str(visual.get('shot_family_id') or candidate.get('shot_family_id', '')).strip(), 'event_id': event_id, 'role': str(visual.get('role', '')).strip(), 'continuity_group_id': str(visual.get('continuity_group_id', '')).strip(), 'playback_instance_id': str(visual.get('playback_instance_id', '')).strip(), 'canonical_lower_parts': visual.get('canonical_lower_parts', []), 'visual': visual})
                used_candidate_ids.add(candidate_id)
            continue
        for node_index, node in enumerate(plans[slot].get('nodes', [])):
            if not isinstance(node, dict):
                continue
            if slot in separation_failed_slots:
                hidden_visual_indices = {index for index, visual in enumerate(node.get('visuals', [])) if isinstance(visual, dict) and visual.get('carrier_only') is True}
            else:
                try:
                    hidden_visual_indices = carrier_only_visual_indices(node, label=f'{slot}REDACTED_2951{node_index}]')
                except VisualDiversityError as exc:
                    errors_by_slot.setdefault(slot, []).append(str(exc))
                    hidden_visual_indices = set()
            for visual_index, visual in enumerate(node.get('visuals', [])):
                if not isinstance(visual, dict):
                    continue
                if visual_index in hidden_visual_indices:
                    continue
                candidate_id = str(visual.get('visual_candidate_id', '')).strip()
                source_value = str(visual.get('source_path') or visual.get('path') or '').strip()
                if not candidate_id or not source_value:
                    continue
                candidate = candidates.get(candidate_id, {})
                shot_family_id = str(candidate.get('shot_family_id', '')).strip()
                source_start_us = int(visual.get('source_start_us', 0))
                duration_us = int(visual.get('duration_us', 0))
                use = {'slot': slot, 'node': node_index, 'visual_index': visual_index, 'candidate_id': candidate_id, 'source': _source_key(source_value, root), 'source_name': Path(source_value).name, 'source_start_us': source_start_us, 'source_end_us': source_start_us + duration_us, 'shot_family_id': shot_family_id, 'event_id': str(copy_beats[node_index].get('event_id', '')).strip() if node_index < len(copy_beats) and isinstance(copy_beats[node_index], dict) else '', 'playback_instance_id': str(visual.get('playback_instance_id', '')).strip(), 'canonical_lower_parts': visual.get('canonical_lower_parts', []), 'visual': visual, 'role': str(visual.get('role', '')).strip()}
                uses.append(use)
                used_candidate_ids.add(candidate_id)
    for slot in one_take_slots:
        for node_index, node in enumerate(plans[slot].get('nodes', [])):
            if not isinstance(node, dict):
                continue
            if slot in separation_failed_slots:
                hidden_visual_indices = {index for index, visual in enumerate(node.get('visuals', [])) if isinstance(visual, dict) and visual.get('carrier_only') is True}
            else:
                try:
                    hidden_visual_indices = carrier_only_visual_indices(node, label=f'{slot}REDACTED_2951{node_index}]')
                except VisualDiversityError as exc:
                    errors_by_slot.setdefault(slot, []).append(str(exc))
                    hidden_visual_indices = set()
            for visual_index, visual in enumerate(node.get('visuals', [])):
                if not isinstance(visual, dict) or visual_index in hidden_visual_indices:
                    continue
                candidate_id = str(visual.get('visual_candidate_id', '')).strip()
                source_value = str(visual.get('source_path') or visual.get('path') or '').strip()
                if not candidate_id or not source_value:
                    continue
                candidate = candidates.get(candidate_id, {})
                source_start_us = int(visual.get('source_start_us', 0))
                duration_us = int(visual.get('duration_us', 0))
                one_take_uses.append({'slot': slot, 'node': node_index, 'visual_index': visual_index, 'candidate_id': candidate_id, 'source': _source_key(source_value, root), 'source_name': Path(source_value).name, 'source_start_us': source_start_us, 'source_end_us': source_start_us + duration_us, 'shot_family_id': str(candidate.get('shot_family_id', '')).strip(), 'playback_instance_id': str(visual.get('playback_instance_id', '')).strip(), 'canonical_lower_parts': visual.get('canonical_lower_parts', [])})
                used_candidate_ids.add(candidate_id)
    reported_one_take_conflicts: set[tuple[str, str, str]] = set()
    for regular_use in uses:
        for one_take_use in one_take_uses:
            if single_track_plan(plans[regular_use['slot']]) or media_reuse_allowed(plans[regular_use['slot']], regular_use['slot']):
                continue
            if not visual_uses_conflict(regular_use, one_take_use):
                continue
            kind = 'REDACTED_10596'
            label = f"{regular_use['source_name']}[{regular_use['source_start_us']},{regular_use['source_end_us']})"
            key = (regular_use['slot'], one_take_use['slot'], f'{kind}:{label}')
            if key in reported_one_take_conflicts:
                continue
            reported_one_take_conflicts.add(key)
            message = f"REDACTED_5660{regular_use['slot']}REDACTED_10597{one_take_use['slot']}REDACTED_10598{kind} {label}REDACTED_10599"
            errors_by_slot.setdefault(regular_use['slot'], []).append(message)
            errors_by_slot.setdefault(one_take_use['slot'], []).append(message)
    if len(regular_slots) > 1:
        missing_families = [candidate_id for candidate_id, candidate in candidates.items() if str(candidate.get('usability', '')).strip() != 'reject' and (not str(candidate.get('shot_family_id', '')).strip())]
        if missing_families:
            message = 'REDACTED_10600' + _format_ids(missing_families)
            for slot in regular_slots:
                errors_by_slot.setdefault(slot, []).append(message)

    def is_aroll_use(use: dict[str, Any]) -> bool:
        return str(use.get('role', '')).strip() in {'speaker_anchor', 'speaker_base', 'aroll'}
    by_source: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for use in uses:
        by_source[use['source']].append(use)

    def reject_cross_slot_reuse(kind: str, label: str, grouped_uses: list[dict[str, Any]]) -> None:
        slots = sorted({item['slot'] for item in grouped_uses}, key=_slot_key)
        if len(slots) < 2:
            return
        for slot_index, slot in enumerate(slots[1:], start=1):
            repeated = [item for item in grouped_uses if item['slot'] == slot]
            if not repeated:
                continue
            predecessor_slots = slots[:slot_index]
            locations = ', '.join((f"{item['slot']}:{item['node']}/{item['visual_index']}" for item in sorted(repeated, key=lambda value: (value['node'], value['visual_index']))))
            message = f"REDACTED_10601{kind} {label}REDACTED_257{slot}REDACTED_10602{','.join(predecessor_slots)}REDACTED_10603{locations}REDACTED_10604"
            errors_by_slot.setdefault(slot, []).append(message)
    for source, grouped_uses in sorted(by_source.items()):
        ordered = sorted([use for use in grouped_uses if not is_aroll_use(use)], key=lambda item: (item['source_start_us'], item['source_end_us']))
        for index, use in enumerate(ordered):
            for other in ordered[index + 1:]:
                if other['source_start_us'] >= use['source_end_us']:
                    break
                if media_reuse_allowed(plans[use['slot']], use['slot']) or media_reuse_allowed(plans[other['slot']], other['slot']) or deterministic_quick_cut_plan(plans[use['slot']]) or deterministic_quick_cut_plan(plans[other['slot']]) or single_track_plan(plans[use['slot']]) or single_track_plan(plans[other['slot']]):
                    continue
                if not visual_uses_conflict(use, other, shareable):
                    continue
                reject_cross_slot_reuse('REDACTED_10605', f"{Path(source).name}[{max(use['source_start_us'], other['source_start_us'])},{min(use['source_end_us'], other['source_end_us'])})", [use, other])
    if any((single_track_plan(plans[s]) for s in requested if s in plans)):
        try:
            from scripts.aheng_shot_allocator import collect_visual_reservations
        except ImportError:
            from aheng_shot_allocator import collect_visual_reservations
        history = collect_visual_reservations(materials, plans)
        sequences = {s: visual_source_sequence((r for r in history if r['slot'] == s), root) for s in plans}
        ordered_slots = sorted(plans, key=_slot_key)
        for position, slot in enumerate(ordered_slots):
            if slot not in requested or not single_track_plan(plans[slot]) or media_reuse_allowed(plans[slot], slot):
                continue
            duplicates = [old for old in ordered_slots if old != slot and (old not in requested or old in ordered_slots[:position]) if visual_sequences_match(sequences[slot], sequences[old])]
            if duplicates:
                errors_by_slot.setdefault(slot, []).append(f"REDACTED_10606{slot}REDACTED_10607{','.join(duplicates)}REDACTED_10608")
    exact_ranges: dict[tuple[str, int, int], set[str]] = defaultdict(set)
    for use in uses:
        exact_ranges[use['source'], use['source_start_us'], use['source_end_us']].add(use['slot'])
    repeated_exact_ranges = [{'source': Path(source).name, 'source_start_us': start, 'source_end_us': end, 'slots': sorted(slots, key=_slot_key)} for (source, start, end), slots in exact_ranges.items() if len(slots) > 1]
    unused_candidates = sorted(set(candidates) - used_candidate_ids, key=str.casefold)
    focus_errors = {slot: errors_by_slot.get(slot, []) for slot in sorted(requested, key=_slot_key) if slot in errors_by_slot and errors_by_slot.get(slot)}
    return {'passed': not focus_errors, 'regular_slots': regular_slots, 'one_take_slots': one_take_slots, 'focus_slots': sorted(requested, key=_slot_key), 'errors_by_slot': focus_errors, 'usage': {'visual_count': len(uses), 'source_count': len({item['source'] for item in uses}), 'shot_family_count': len({item['shot_family_id'] for item in uses if item['shot_family_id']}), 'repeated_exact_ranges': repeated_exact_ranges, 'unused_candidate_ids': unused_candidates, 'one_take_reserved_source_count': len({item['source'] for item in one_take_uses})}}

def audit_delivery_diversity(package_root: str | Path, *, focus_slots: Iterable[str] | None=None, plan_overrides: dict[str, dict[str, Any]] | None=None, materials_override: dict[str, Any] | None=None) -> dict[str, Any]:
    visual = audit_visual_diversity(package_root, focus_slots=focus_slots, plan_overrides=plan_overrides, materials_override=materials_override)
    root = Path(package_root).expanduser().resolve()
    content_errors = _content_diversity_errors(root, visual['regular_slots'])
    requested = set(visual['focus_slots'])
    errors_by_slot: dict[str, list[str]] = {slot: list(errors) for slot, errors in visual.get('errors_by_slot', {}).items()}
    for slot, errors in content_errors.items():
        if slot not in requested:
            continue
        errors_by_slot.setdefault(slot, []).extend((error for error in errors if error not in errors_by_slot.get(slot, [])))
    return {'passed': not errors_by_slot, 'regular_slots': visual['regular_slots'], 'one_take_slots': visual['one_take_slots'], 'focus_slots': visual['focus_slots'], 'errors_by_slot': errors_by_slot, 'content': {'errors_by_slot': {slot: errors for slot, errors in content_errors.items() if slot in requested}}, 'visual': visual}

def assert_plan_delivery_diversity(plan_path: str | Path) -> dict[str, Any]:
    path = Path(plan_path).expanduser().resolve()
    plan = _read_json(path)
    package = plan.get('package', {})
    slot = str(package.get('slot', '')).strip().upper()
    root_value = str(package.get('root', '')).strip()
    if not slot or not root_value:
        raise VisualDiversityError('REDACTED_10609')
    audit = audit_delivery_diversity(root_value, focus_slots=[slot])
    errors = audit.get('errors_by_slot', {}).get(slot, [])
    if errors:
        raise VisualDiversityError('REDACTED_10610' + '\n'.join(errors))
    return audit
