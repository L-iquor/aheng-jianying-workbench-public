from __future__ import annotations
import copy
from decimal import Decimal
from pathlib import Path
import re
from typing import Any
try:
    from scripts.aheng_stage_contracts import StageContractError
    from scripts.visual_diversity import visible_roll_exposure, visible_interval_members, visible_shot_duration_contract, MULTI_DISH_FAST_CUT_MIN_US, food_list_visual_context
except ImportError:
    from aheng_stage_contracts import StageContractError
    from visual_diversity import visible_roll_exposure, visible_interval_members, visible_shot_duration_contract, MULTI_DISH_FAST_CUT_MIN_US, food_list_visual_context

def capture_visual_revision(plans: dict[str, dict[str, Any]]) -> dict[str, Any]:
    programs: dict[str, Any] = {}
    for slot, plan in plans.items():
        program = plan.get('visual_program')
        if not isinstance(program, dict) or not program.get('spans'):
            raise StageContractError(f'{slot}REDACTED_6196')
        if int(program.get('duration_us', 0)) <= 0:
            raise StageContractError(f'{slot}REDACTED_6197')
        programs[slot] = copy.deepcopy(program)
    return {'kind': 'visual_rework', 'prior_visual_programs': programs, 'prior_text_overlays': {slot: copy.deepcopy(plan.get('packaging', {}).get('text_overlays', [])) for slot, plan in plans.items()}, 'rule': 'REDACTED_6198'}

def visual_revision_sequence(program: dict[str, Any]) -> list[dict[str, Any]]:
    spans = program.get('spans', [])
    by_id = {str(row['visual_span_id']): row for row in spans}
    if len(by_id) != len(spans):
        raise StageContractError('REDACTED_6199')
    exposure = visible_roll_exposure({'visual_program': program})
    sequence: list[dict[str, Any]] = []
    for interval in sorted(exposure['visible_intervals'], key=lambda row: (int(row['timeline_start_us']), int(row['timeline_end_us']), row['visual_id'])):
        start, end = (int(interval['timeline_start_us']), int(interval['timeline_end_us']))
        members = visible_interval_members(interval, by_id)
        first = members[0]
        sequence.append({'visible_id': f"{interval['visual_id']}REDACTED_3265{interval['interval_index']}", 'visual_span_ids': [str(row['visual_span_id']) for row in members], 'visual_candidate_ids': list(dict.fromkeys((str(row['visual_candidate_id']) for row in members))), 'visual_support_ids': list(dict.fromkeys((str(row['visual_support_id']) for row in members))), 'source_files': list(dict.fromkeys((str(row.get('source_path', row.get('path', ''))).replace('\\', '/').rsplit('/', 1)[-1] for row in members))), 'timeline_start_us': start, 'timeline_end_us': end, 'role': str(first['role']), 'text': 'REDACTED_1689'.join(dict.fromkeys((str(row.get('semantic_unit', '')) for row in members))), 'visible_evidence': 'REDACTED_1689'.join(dict.fromkeys((str(row.get('visible_evidence', '')) for row in members))), 'framing': copy.deepcopy(first.get('framing', {}))})
    return sequence

def revision_color_span_ids(program: dict[str, Any], revision: dict[str, Any]) -> list[str]:
    windows = [(row['timeline_start_us'], row['timeline_end_us']) for row in revision['editable_anchors']]
    spans = {row['visual_span_id']: row for row in program['spans']}
    edited, preserved = (set(), set())
    for visible in visual_revision_sequence(program):
        for identity in visible['visual_span_ids']:
            span = spans[identity]
            left = max(visible['timeline_start_us'], span['timeline_start_us'])
            right = min(visible['timeline_end_us'], span['timeline_end_us'])
            coverage = sum((max(0, min(right, end) - max(left, start)) for start, end in windows))
            if coverage:
                edited.add(identity)
            if coverage < right - left:
                preserved.add(identity)
    if edited & preserved:
        raise StageContractError('REDACTED_6200' + ', '.join(sorted(edited & preserved)))
    return [row['visual_span_id'] for row in program['spans'] if row['visual_span_id'] in edited]

def _time_us(text: str) -> int:
    seconds = Decimal(0)
    for part in text.split(':'):
        seconds = seconds * 60 + Decimal(part)
    return int(seconds * 1000000)

def explicit_visual_edit_target(instruction: str, sequence: list[dict[str, Any]], duration_us: int) -> dict[str, Any] | None:

    def direct_command(locators: list[str]) -> bool:
        reduced = instruction.strip()
        for locator in sorted(set(locators), key=len, reverse=True):
            reduced = reduced.replace(locator, 'TARGET')
        if re.fullmatch('REDACTED_6201', reduced):
            return True
        edit = re.compile('REDACTED_6202')
        protected_before = re.compile('REDACTED_6203')
        protected_after = re.compile('REDACTED_6204')
        target_sentences = [sentence for sentence in re.split('REDACTED_6205', reduced) if 'TARGET' in sentence]
        return bool(target_sentences) and all((edit.search(sentence) and (not protected_before.search(sentence)) and (not protected_after.search(sentence)) for sentence in target_sentences))
    referenced, locators = ([], [])
    for row in sequence:
        identifiers = [row['visible_id'], *row['visual_candidate_ids'], *row['visual_span_ids'], *row['visual_support_ids'], *row['source_files']]
        found = [value for value in identifiers if value and re.search('REDACTED_6206' + re.escape(value) + 'REDACTED_6207', instruction)]
        if found:
            referenced.append(row['visible_id'])
            locators.extend(found)
    if referenced:
        if not direct_command(locators):
            return None
        return {'status': 'resolved', 'method': 'explicit_identifier', 'visible_ids': referenced, 'reason': 'REDACTED_6208'}
    patterns = ('REDACTED_6209', 'REDACTED_6210')
    matches = [match for pattern in patterns for match in re.finditer(pattern, instruction)]
    ranges = [(_time_us(match['start']), _time_us(match['end'])) for match in matches]
    if not ranges:
        return None
    if not direct_command([match.group(0).strip() for match in matches]):
        return None
    if any((not 0 <= start < end <= duration_us for start, end in ranges)):
        raise StageContractError('REDACTED_6211')
    ids = [row['visible_id'] for row in sequence if any((int(row['timeline_start_us']) < end and int(row['timeline_end_us']) > start for start, end in ranges))]
    if not ids:
        raise StageContractError('REDACTED_6212')
    return {'status': 'resolved', 'method': 'explicit_timeline', 'visible_ids': ids, 'requested_ranges': [list(pair) for pair in ranges], 'reason': 'REDACTED_6213'}

def visual_edit_target_request(instruction: str, sequence_by_slot: dict[str, list[dict[str, Any]]], spoken_text: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    slots = list(sequence_by_slot)
    properties = {}
    for slot, sequence in sequence_by_slot.items():
        properties[slot] = {'type': 'object', 'REDACTED_11': False, 'properties': {'status': {'type': 'string', 'enum': ['resolved', 'unchanged', 'unresolved']}, 'visible_ids': {'type': 'array', 'items': {'type': 'string', 'enum': [row['visible_id'] for row in sequence]}}, 'reason': {'type': 'string', 'minLength': 1}}, 'required': ['status', 'visible_ids', 'reason']}
    return ({'instruction': instruction, 'current_visible_sequence': copy.deepcopy(sequence_by_slot), 'final_spoken_text': copy.deepcopy(spoken_text), 'scope_contract': 'REDACTED_6214'}, {'type': 'object', 'REDACTED_11': False, 'properties': properties, 'required': slots})

def validate_visual_edit_target(target: dict[str, Any], sequence: list[dict[str, Any]]) -> set[str]:
    ids = target.get('visible_ids')
    known = {row['visible_id'] for row in sequence}
    if not isinstance(ids, list) or len(ids) != len(set(ids)) or (not set(ids) <= known):
        raise StageContractError('REDACTED_6215')
    if target.get('status') == 'unresolved':
        raise StageContractError('REDACTED_6216' + str(target.get('reason', '')))
    if target.get('status') == 'unchanged' and (not ids):
        return set()
    if target.get('status') != 'resolved' or not ids:
        raise StageContractError('REDACTED_6217')
    return set(ids)

def current_lower_track(slot: str, program: dict[str, Any], candidates: dict[str, dict[str, Any]], *, package_root: Path | None=None, audio_program: dict[str, Any] | None=None) -> list[dict[str, Any]]:
    lower = []
    for row in program['spans']:
        if row['role'] != 'speaker_anchor':
            continue
        candidate = candidates.get(row['visual_candidate_id'])
        if candidate is None:
            start, end = (int(row['timeline_start_us']), int(row['timeline_end_us']))
            exposed = {identity for interval in visual_revision_sequence(program) for identity in interval['visual_span_ids']}
            audio = [segment for segment in (audio_program or {}).get('segments', []) if int(segment['timeline_start_us']) < end and int(segment['timeline_end_us']) > start]
            if package_root is None or row['visual_span_id'] in exposed or row.get('carrier_only') is not True or (row.get('audio_policy') != 'mute') or (float(row.get('volume', 1)) != 0) or (not audio) or any((segment.get('mode') != 'tts' for segment in audio)):
                raise StageContractError(f'{slot}REDACTED_6218')
            try:
                from scripts.aheng_visual_options import _allocate_lower_track, _privacy_complete
            except ImportError:
                from aheng_visual_options import _allocate_lower_track, _privacy_complete
            clipped_audio = [{**segment, 'timeline_start_us': max(start, int(segment['timeline_start_us'])) - start, 'timeline_end_us': min(end, int(segment['timeline_end_us'])) - start, 'visual_binding': 'independent_voiceover'} for segment in audio]
            renewed = _allocate_lower_track(package_root, [slot], {slot: {'duration_us': end - start, 'segments': clipped_audio}}, {'eligible_supports': {slot: []}}, candidates={key: value for key, value in candidates.items() if value.get('usability') != 'reject' and _privacy_complete(value)})['slots'][slot]
            for index, item in enumerate(renewed, 1):
                left, right = (start + item['timeline_start_us'], start + item['timeline_end_us'])
                identity = f"{row['visual_span_id']}REDACTED_6219{index:02d}"
                source_path = str(package_root / item['source_id'])
                lower.append({**item, 'lower_track_id': identity, 'visual_span_id': identity, 'timeline_start_us': left, 'timeline_end_us': right, 'visual_purpose': 'speaker', 'source_path': source_path, 'path': source_path, 'source_timeline_mapping': {'timeline_start_us': left, 'timeline_end_us': right, 'source_start_us': item['source_start_us'], 'source_end_us': item['source_end_us'], 'playback_rate': item['playback_rate']}, 'supports_delivery_event_ids': list(item['audio_event_ids']), 'audio_policy': 'mute', 'volume': 0.0, 'carrier_only': True, 'canonical_lower_carrier': True, 'boundary_review': 'voiceover_hidden_carrier', 'replaces_hidden_span_id': row['visual_span_id'], 'selection_reason': 'REDACTED_6220'})
            continue
        lower.append({**copy.deepcopy(row), 'lower_track_id': row['visual_span_id'], 'source_id': candidate['source_id'], 'audio_event_ids': copy.deepcopy(row['supports_delivery_event_ids']), 'carrier_kind': row.get('boundary_review', 'canonical_lower_track'), 'hidden_lower_track': True})
    return lower

def project_visual_revision(slot: str, program: dict[str, Any], target: dict[str, Any], audio_program: dict[str, Any], candidates: dict[str, dict[str, Any]], *, package_root: Path | None=None) -> dict[str, Any]:
    sequence = visual_revision_sequence(program)
    selected = validate_visual_edit_target(target, sequence)
    if int(program['duration_us']) != int(audio_program['duration_us']):
        raise StageContractError(f'{slot}REDACTED_6221')
    by_id = {row['visual_span_id']: row for row in program['spans']}
    lower = current_lower_track(slot, program, candidates, package_root=package_root, audio_program=audio_program)
    editable, preserved = ([], [])
    speech_anchors = audio_program.get('semantic_time_anchors', [])
    sentence_by_phrase = {}
    sentence_start_by_event = {}
    for phrase in speech_anchors:
        event = str(phrase.get('event_id', ''))
        sentence_by_phrase[phrase['anchor_id']] = sentence_start_by_event.setdefault(event, int(phrase['timeline_start_us']))
        if re.search('REDACTED_6222', str(phrase.get('text', '')).strip()):
            sentence_start_by_event[event] = int(phrase['timeline_end_us'])
    transition_starts = sorted({int(phrase['timeline_start_us']) for phrase in speech_anchors if re.match('REDACTED_6223', str(phrase.get('text', '')).strip())})
    minimum = int(visible_shot_duration_contract()['hard_min_us'])
    editable_windows = []
    for index, visible in enumerate(sequence):
        if visible['visible_id'] not in selected:
            preserved.append(copy.deepcopy(visible))
            continue
        start, end = (visible['timeline_start_us'], visible['timeline_end_us'])
        cuts = [start]
        if target.get('preserve_visual_source') is not True:
            for split in transition_starts:
                if split - cuts[-1] >= minimum and end - split >= minimum:
                    cuts.append(split)
        cuts.append(end)
        for piece, (left, right) in enumerate(zip(cuts, cuts[1:]), start=1):
            suffix = f'REDACTED_3199{piece:02d}' if len(cuts) > 2 else ''
            editable_windows.append((f'{slot}REDACTED_6224{index + 1:03d}{suffix}', visible, left, right))
    for anchor_id, visible, start, end in editable_windows:
        members = [by_id[identity] for identity in visible['visual_span_ids']]
        speech_overlap = []
        for phrase in speech_anchors:
            phrase_start, phrase_end = (int(phrase['timeline_start_us']), int(phrase['timeline_end_us']))
            overlap = min(phrase_end, end) - max(phrase_start, start)
            if overlap > 0:
                speech_overlap.append((phrase, overlap, phrase_end - phrase_start))
        spoken = [phrase for phrase, overlap, length in speech_overlap if 2 * overlap >= min(length, end - start)]
        if not spoken and speech_overlap:
            spoken = [max(speech_overlap, key=lambda item: item[1])[0]]
        sentence_starts = {sentence_by_phrase[row['anchor_id']] for row in spoken}
        rejected_ranges = []
        if target.get('method') == 'qa_visible_spans':
            for member in members:
                left = max(start, int(member['timeline_start_us']))
                right = min(end, int(member['timeline_end_us']))
                if left >= right:
                    continue
                duration = int(member['timeline_end_us']) - int(member['timeline_start_us'])
                source_start = int(member['source_start_us'])
                source_duration = int(member['source_end_us']) - source_start
                source_path = Path(member.get('source_path', member.get('path', '')))
                if package_root is None:
                    raise StageContractError('REDACTED_6225')
                try:
                    source_id = str(source_path.relative_to(package_root))
                except ValueError as exc:
                    raise StageContractError('REDACTED_6226') from exc
                source_range = [source_start + (left - int(member['timeline_start_us'])) * source_duration // duration, source_start + ((right - int(member['timeline_start_us'])) * source_duration + duration - 1) // duration]
                preserved_mapping = None
                if target.get('preserve_visual_source') is True:
                    from scripts.aheng_program_model import slice_source_timeline_mapping
                    preserved_mapping = slice_source_timeline_mapping(member, left, right)
                    source_range = [preserved_mapping['source_start_us'], preserved_mapping['source_end_us']]
                rejected_ranges.append({'source_id': source_id, **({'visual_candidate_id': member['visual_candidate_id']} if target.get('preserve_visual_source') is True else {}), 'source_range_us': source_range, **({'source_timeline_mapping': preserved_mapping} if preserved_mapping else {})})
        editable.append({'anchor_id': anchor_id, 'event_id': str(spoken[0].get('event_id', '')) if spoken else '', 'text': ''.join(dict.fromkeys((str(row.get('text', '')) for row in spoken))), 'timeline_start_us': start, 'timeline_end_us': end, 'source_anchor_ids': [row['anchor_id'] for row in spoken], 'spoken_sentence_start_us': next(iter(sentence_starts)) if len(sentence_starts) == 1 else None, 'timing_source': 'current_final_visible_interval', 'revision_visible_id': visible['visible_id'], 'revision_fast_cut': all((row.get('multi_dish_fast_cut') is True for row in members)), **({'preserved_visible_source_ranges' if target.get('preserve_visual_source') is True else 'rejected_visible_source_ranges': rejected_ranges} if rejected_ranges else {})})
    editable = _group_contiguous_multi_dish_revision_anchors(editable, {phrase['anchor_id']: str(phrase.get('text', '')) for phrase in speech_anchors})
    return {'prior_program': copy.deepcopy(program), 'target': copy.deepcopy(target), 'canonical_lower_track': lower, 'editable_anchors': editable, 'preserved_intervals': preserved, 'full_visual_reedit': bool(selected) and len(selected) == len(sequence)}

def _group_contiguous_multi_dish_revision_anchors(anchors: list[dict[str, Any]], phrase_text: dict[str, str]) -> list[dict[str, Any]]:
    if len(anchors) < 2:
        return anchors
    runs: list[list[dict[str, Any]]] = []
    for anchor in anchors:
        if runs and anchor.get('event_id') and (runs[-1][-1].get('event_id') == anchor['event_id']) and (anchor.get('spoken_sentence_start_us') is not None) and (runs[-1][-1].get('spoken_sentence_start_us') == anchor['spoken_sentence_start_us']) and (int(runs[-1][-1]['timeline_end_us']) == int(anchor['timeline_start_us'])):
            runs[-1].append(anchor)
        else:
            runs.append([anchor])

    def spoken_text(run):
        phrase_ids = dict.fromkeys((phrase_id for anchor in run for phrase_id in anchor['source_anchor_ids']))
        return ''.join((phrase_text[phrase_id] for phrase_id in phrase_ids))
    grouped: list[dict[str, Any]] = []
    for run in runs:
        combined_text = spoken_text(run)
        requirement = food_list_visual_context(combined_text)
        food_indexes = [index for index, anchor in enumerate(run) if requirement and any((item in str(anchor.get('text', '')) for item in requirement['named_food_items']))]
        if not requirement or len(food_indexes) < 2:
            grouped.extend(run)
            continue
        first, last = (min(food_indexes), max(food_indexes))
        members = run[first:last + 1]
        if len(members) < 2:
            grouped.extend(run)
            continue
        grouped.extend(run[:first])
        merged = copy.deepcopy(members[0])
        merged.update({'anchor_id': f"{members[0]['anchor_id']}REDACTED_6227", 'event_id': str(members[0].get('event_id', '')), 'text': spoken_text(members), 'timeline_start_us': min((int(member['timeline_start_us']) for member in members)), 'timeline_end_us': max((int(member['timeline_end_us']) for member in members)), 'source_anchor_ids': list(dict.fromkeys((source_id for member in members for source_id in member.get('source_anchor_ids', [])))), 'timing_source': 'multi_dish_visual_revision_group', 'revision_visible_ids': [str(member['revision_visible_id']) for member in members if member.get('revision_visible_id')], 'revision_fast_cut': True, 'multi_dish_broll_requirement': requirement})
        merged.pop('revision_visible_id', None)
        for key in ('rejected_visible_source_ranges', 'preserved_visible_source_ranges'):
            ranges = [copy.deepcopy(item) for member in members for item in member.get(key, [])]
            if ranges:
                merged[key] = ranges
            else:
                merged.pop(key, None)
        grouped.append(merged)
        grouped.extend(run[last + 1:])
    return grouped

def preserved_visual_runs(revision: dict[str, Any]) -> list[dict[str, Any]]:
    by_id = {row['visual_span_id']: row for row in revision['prior_program']['spans']}
    return [{'start': row['timeline_start_us'], 'end': row['timeline_end_us'], 'anchor_ids': [], 'preserved_interval': copy.deepcopy(row), 'preserved_spans': [copy.deepcopy(by_id[identity]) for identity in row['visual_span_ids']], 'minimum_visible_us': row['timeline_end_us'] - row['timeline_start_us']} for row in revision['preserved_intervals']]

def retained_visual_spans(revision: dict[str, Any]) -> list[dict[str, Any]]:
    frozen_ids = {identity for row in revision['preserved_intervals'] for identity in row['visual_span_ids']}
    renewed = [copy.deepcopy(row) for row in revision.get('canonical_lower_track', []) if row.get('replaces_hidden_span_id')]
    retired = {row['replaces_hidden_span_id'] for row in renewed}
    return [copy.deepcopy(row) for row in revision['prior_program']['spans'] if row['visual_span_id'] not in retired and (row['role'] == 'speaker_anchor' or row['visual_span_id'] in frozen_ids)] + renewed

def revision_anchor_food_requirement(anchor: dict[str, Any]) -> dict[str, Any] | None:
    if 'semantic_visual_coverage' in anchor:
        demands = anchor['semantic_visual_coverage']
        return {'named_food_items': [d['subject'] for d in demands], 'target_min_us': MULTI_DISH_FAST_CUT_MIN_US} if len(demands) >= 2 else None
    if anchor.get('revision_visible_id'):
        return None
    return food_list_visual_context(anchor.get('text'))

def anchor_allows_food_fast_cut(anchor: dict[str, Any]) -> bool:
    if anchor.get('deterministic_quick_cut') is True:
        return True
    if anchor.get('revision_visible_id'):
        return anchor.get('revision_fast_cut') is True
    return bool(food_list_visual_context(anchor.get('text')))

def preserved_playback_capacity_us(anchor: dict[str, Any], source_id: str, candidate_id: str, left: int, right: int) -> int:
    source_key = str(source_id).replace('\\', '/').casefold()
    for item in anchor.get('preserved_visible_source_ranges', []):
        mapping = item.get('source_timeline_mapping')
        if isinstance(mapping, dict) and str(item.get('source_id', '')).replace('\\', '/').casefold() == source_key and (item.get('visual_candidate_id') == candidate_id) and (left <= mapping['source_start_us'] < mapping['source_end_us'] <= right):
            return mapping['timeline_end_us'] - mapping['timeline_start_us']
    return 0

def visual_anchor_minimum_us(anchor: dict[str, Any]) -> int:
    preserved = anchor.get('preserved_visible_source_ranges') or []
    mappings = [item.get('source_timeline_mapping') for item in preserved]
    if mappings and all((isinstance(row, dict) and int(row['timeline_end_us']) > int(row['timeline_start_us']) for row in mappings)):
        return min((int(row['timeline_end_us']) - int(row['timeline_start_us']) for row in mappings))
    if anchor_allows_food_fast_cut(anchor):
        return MULTI_DISH_FAST_CUT_MIN_US
    if anchor.get('revision_visible_id'):
        if anchor.get('character_carrier_fallback') is True:
            return int(visible_shot_duration_contract()['target_min_us'])
        return int(anchor['timeline_end_us']) - int(anchor['timeline_start_us'])
    return MULTI_DISH_FAST_CUT_MIN_US if anchor_allows_food_fast_cut(anchor) else int(visible_shot_duration_contract()['target_min_us'])
