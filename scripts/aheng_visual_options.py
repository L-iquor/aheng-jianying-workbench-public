from __future__ import annotations
try:
    from scripts.aheng_media_reuse import media_reuse_allowed, permitted_slots
except ImportError:
    from aheng_media_reuse import media_reuse_allowed, permitted_slots
import copy
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any
try:
    from scripts.visual_framing import apply_food_crop, food_framing_rank, composition_covers_source
    from scripts.aheng_material_inputs import generated_visual_for_slot, normalized_visual_text, validate_generated_visual_approval
    from scripts.aheng_forward_contracts import fail
    from scripts.material_result_contract import candidate_face_visibility, observed_visual_candidates
    from scripts.aheng_program_model import BROLL_PLAYBACK_RATE_MIN, BROLL_QUICK_RECOVERY_RATE_MIN, MEDIA_BOUNDARY_TOLERANCE_US, fit_picture_durations, picture_display_capacity_us, picture_source_duration_bounds_us, slice_source_timeline_mapping
    from scripts.aheng_shot_allocator import catalog_food_reuse_candidates, unique_food_reuse_candidates, candidate_broll_content_priority, visual_uses_conflict, independent_visual_allowed, visual_repetition_key
    from scripts.visual_diversity import continuous_visual_pair, cross_slot_aroll_reuse_allowed
    from scripts.visual_diversity import MULTI_DISH_FAST_CUT_MIN_US, food_list_visual_context, multi_dish_food_spans, visible_shot_duration_contract, visual_occupancy_parts, visual_source_interval
    from scripts.aheng_visual_layout import DUAL_TRACK, SINGLE_TRACK, resolve_visual_layout
    from scripts.material_source import requires_storefront_contact_review, has_observed_store_identity, visual_support_source_ranges
    from scripts.aheng_visual_revision import preserved_visual_runs, retained_visual_spans, revision_anchor_food_requirement, anchor_allows_food_fast_cut, visual_anchor_minimum_us, preserved_playback_capacity_us
    from scripts.aheng_shot_allocator import candidate_matches_visual_intent, candidate_retrieval_rank, candidate_visual_groups, text_requests_food_visual
    from scripts.visual_diversity import visual_content_groups
    from scripts.visual_selection_policy import character_speaker_candidate_allowed, observed_requirement_matches, separate_character_genders
    from scripts.aheng_interval_binding import remaining_group_choices
except ImportError:
    from visual_framing import apply_food_crop, food_framing_rank, composition_covers_source
    from aheng_material_inputs import generated_visual_for_slot, normalized_visual_text, validate_generated_visual_approval
    from aheng_forward_contracts import fail
    from material_result_contract import candidate_face_visibility, observed_visual_candidates
    from aheng_program_model import BROLL_PLAYBACK_RATE_MIN, BROLL_QUICK_RECOVERY_RATE_MIN, MEDIA_BOUNDARY_TOLERANCE_US, fit_picture_durations, picture_display_capacity_us, picture_source_duration_bounds_us, slice_source_timeline_mapping
    from aheng_shot_allocator import catalog_food_reuse_candidates, unique_food_reuse_candidates, candidate_broll_content_priority, visual_uses_conflict, independent_visual_allowed, visual_repetition_key
    from visual_diversity import continuous_visual_pair, cross_slot_aroll_reuse_allowed
    from visual_diversity import MULTI_DISH_FAST_CUT_MIN_US, food_list_visual_context, multi_dish_food_spans, visible_shot_duration_contract, visual_occupancy_parts, visual_source_interval
    from aheng_visual_layout import DUAL_TRACK, SINGLE_TRACK, resolve_visual_layout
    from material_source import requires_storefront_contact_review, has_observed_store_identity, visual_support_source_ranges
    from aheng_visual_revision import preserved_visual_runs, retained_visual_spans, revision_anchor_food_requirement, anchor_allows_food_fast_cut, visual_anchor_minimum_us, preserved_playback_capacity_us
    from aheng_shot_allocator import candidate_matches_visual_intent, candidate_retrieval_rank, candidate_visual_groups, text_requests_food_visual
    from visual_diversity import visual_content_groups
    from visual_selection_policy import character_speaker_candidate_allowed, observed_requirement_matches, separate_character_genders
    from aheng_interval_binding import remaining_group_choices
VISUAL_OPTIONS_SCHEMA_VERSION = 66

class VisualSelectionGap(ValueError):

    def __init__(self, slot: str, anchor_ids: list[str], reason: str):
        super().__init__(reason)
        self.slot = slot
        self.anchor_ids = list(dict.fromkeys(anchor_ids))
        self.gaps = {slot: {anchor_id: reason for anchor_id in self.anchor_ids}}
        self.requirements: dict[str, dict[str, dict[str, Any]]] = {}

def _requested_character_genders_from_direction(stories: dict[str, dict[str, Any]], slots: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for slot in slots:
        story = stories.get(slot, {})
        for source in story.get('REDACTED_1', {}).get('inputs', []):
            if not isinstance(source, dict) or source.get('consumes') != 'source_story':
                continue
            projected = source.get('projection', {}).get('story', {})
            resolution = projected.get('voice_resolution', {})
            requested = str(resolution.get('requested_person', '')).strip().lower()
            if projected.get('slot', slot) == slot and resolution.get('slot', slot) == slot and (requested in {'male', 'female'}):
                result[slot] = requested
            break
    return result

def _event_ids_for_window(audio_program: dict[str, Any], start_us: int, end_us: int) -> list[str]:
    return [str(segment.get('delivery_event_id', '')) for segment in audio_program.get('segments', []) if isinstance(segment, dict) and start_us < int(segment.get('timeline_end_us', -1)) and (end_us > int(segment.get('timeline_start_us', -1))) and str(segment.get('delivery_event_id', ''))]

def _privacy_complete(candidate: dict[str, Any]) -> bool:
    if not requires_storefront_contact_review(candidate):
        return True
    review = candidate.get('privacy_review')
    if not isinstance(review, dict):
        return False
    result, regions = (review.get('contact_result'), review.get('regions'))
    if result == 'clear':
        return regions in (None, [])
    required = {'label', 'start_us', 'end_us', 'x', 'y', 'width', 'height'}
    return result == 'mosaic_required' and isinstance(regions, list) and bool(regions) and all((isinstance(region, dict) and required <= set(region) and (int(region['end_us']) > int(region['start_us'])) and all((isinstance(region[field], (int, float)) and (not isinstance(region[field], bool)) and (0 <= float(region[field]) <= 1) for field in ('x', 'y', 'width', 'height'))) and (float(region['width']) > 0) and (float(region['height']) > 0) for region in regions))

def _store_identity_current(candidate: dict[str, Any]) -> bool:
    return has_observed_store_identity(candidate)

def _reviewed_store_environment(candidate: dict[str, Any]) -> bool:
    if str(candidate.get('content_focus', '')) != 'other':
        return False
    picture = 'REDACTED_2'.join((str(candidate.get('visual_statement', '')), str(candidate.get('visible_evidence', '')), 'REDACTED_2'.join((str(value) for value in candidate.get('observed_scenes', [])))))
    return bool(re.search('REDACTED_3', picture))

def _supports_by_event(allocation: dict[str, Any], slot: str) -> dict[str, list[dict[str, Any]]]:
    return {str(row.get('event_id', '')): [support for support in row.get('supports', []) if isinstance(support, dict) and support.get('eligible_roles')] for row in allocation.get('eligible_supports', {}).get(slot, []) if isinstance(row, dict)}

def _private_lower_supports(candidates: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for candidate_id, candidate in sorted(candidates.items()):
        if candidate.get('generated_visual_approval'):
            continue
        allowed_roles = {str(value) for value in candidate.get('allowed_roles', []) if str(value)}
        if not allowed_roles.intersection({'aroll', 'speaker_base', 'proof'}):
            continue
        direct_supports = [support for support in candidate.get('evidence_support', []) if isinstance(support, dict) and str(support.get('support_id', '')).strip() and (str(support.get('level', '')).strip() == 'direct') and visual_support_source_ranges(support)]
        if not direct_supports:
            continue
        support = min(direct_supports, key=lambda row: (-sum((end - start for start, end in visual_support_source_ranges(row))), int(row.get('source_start_us', 0)), int(row.get('source_end_us', 0)), str(row.get('support_id', '')).casefold()))
        result.append({'visual_candidate_id': candidate_id, 'visual_support_id': str(support['support_id']), 'source_id': str(candidate.get('source_id', '')), 'source_start_us': support.get('source_start_us'), 'source_end_us': support.get('source_end_us'), 'source_ranges': [{'source_start_us': left, 'source_end_us': right} for left, right in visual_support_source_ranges(support)], 'support_level': support.get('level'), 'visible_evidence': support.get('visible_evidence'), 'evidence_refs': [str(value) for value in support.get('evidence_refs', []) if str(value)], 'allowed_roles': sorted(allowed_roles), 'eligible_roles': sorted(allowed_roles.intersection({'aroll', 'speaker_base', 'proof'})), 'purpose': 'deterministic_hidden_carrier'})
    return result

def _privacy_projection(candidate: dict[str, Any], source_start: int, source_end: int) -> dict[str, Any]:
    if not requires_storefront_contact_review(candidate):
        return {'contact_result': 'clear', 'regions': []}
    privacy = candidate['privacy_review']
    if privacy.get('contact_result') not in {'clear', 'mosaic_required'}:
        return {'contact_result': 'unknown', 'regions': []}
    regions = [copy.deepcopy(region) for region in privacy.get('regions', []) if isinstance(region, dict) and source_end > int(region.get('start_us', 0)) and (source_start < int(region.get('end_us', 10 ** 18)))]
    if privacy.get('contact_result') == 'mosaic_required':
        return {'contact_result': 'native_editable_mosaic' if regions else 'unknown', 'regions': regions}
    return {'contact_result': 'clear', 'regions': []}

def _allocate_lower_track(package_root: Path, slots: list[str], audio_programs: dict[str, dict[str, Any]], allocation: dict[str, Any], *, candidates: dict[str, dict[str, Any]], privacy_complete_candidate_ids: set[str] | None=None, _video_bounds: dict[str, tuple[int, int]] | None=None, synchronous_only: bool=False) -> dict[str, Any] | None:
    fixed: dict[str, list[dict[str, Any]]] = {slot: [] for slot in slots}
    fixed_uses: list[dict[str, Any]] = []
    tts_segments: list[tuple[str, int, dict[str, Any], dict[str, Any]]] = []
    selected_supports: dict[str, list[dict[str, Any]]] = {slot: [] for slot in slots}
    private_supports = _private_lower_supports(candidates)
    reservations = [row for row in allocation.get('predecessor_visual_reservations', []) if isinstance(row, dict)]
    lower_avoidance_reservations = reservations
    try:
        from scripts.jianying.plan_builder import _probe_media_stream_bounds_us
    except ImportError:
        from jianying.plan_builder import _probe_media_stream_bounds_us
    video_bounds = _video_bounds if _video_bounds is not None else {}

    def picture_bounds(source_id: str) -> tuple[int, int]:
        if source_id not in video_bounds:
            video_bounds[source_id] = _probe_media_stream_bounds_us(package_root / source_id, require_audio=False)['video']
        return video_bounds[source_id]

    def candidate_is_allowed(support: dict[str, Any]) -> bool:
        return privacy_complete_candidate_ids is None or str(support.get('visual_candidate_id', '')) in privacy_complete_candidate_ids
    for slot in slots:
        rows = {str(row.get('event_id', '')): row for row in allocation.get('eligible_supports', {}).get(slot, []) if isinstance(row, dict)}
        for segment_index, segment in enumerate(audio_programs[slot].get('segments', []), start=1):
            if not isinstance(segment, dict):
                continue
            event_id = str(segment.get('delivery_event_id', ''))
            row = rows.get(event_id, {})
            timeline_start, timeline_end = (int(segment['timeline_start_us']), int(segment['timeline_end_us']))
            duration = timeline_end - timeline_start
            if segment.get('mode') != 'original' or segment.get('visual_binding') == 'independent_voiceover':
                tts_segments.append((slot, segment_index, segment, row))
                continue
            if segment.get('mode') == 'original':
                carriers = [support for support in row.get('supports', []) if isinstance(support, dict) and candidate_is_allowed(support) and (support.get('purpose') == 'original_event_carrier') and ('speaker_base' in support.get('eligible_roles', []))]
                if len(carriers) != 1:
                    fail('original_event_carrier_invalid', 'visual_option_compile', slot, package_root / 'REDACTED_4' / f'{slot}REDACTED_5', f'REDACTED_6{event_id}', 'REDACTED_7')
                carrier = carriers[0]
                source_ranges = segment.get('source_ranges', [])
                cursor = timeline_start
                speech_rate = float(segment['playback_rate'])
                playback_mapping = segment.get('playback_mapping', [])
                video_start, video_end = picture_bounds(str(carrier['source_id']))
                for range_index, source_range in enumerate(source_ranges, start=1):
                    source_start, source_end = (int(source_range['source_start_us']), int(source_range['source_end_us']))
                    if playback_mapping:
                        mapping = playback_mapping[range_index - 1]
                        cursor = timeline_start + int(mapping['playback_start_us'])
                        end = timeline_start + int(mapping['playback_end_us'])
                    else:
                        end = timeline_end if range_index == len(source_ranges) else cursor + round((source_end - source_start) / speech_rate)
                    audio_range_start, audio_range_end = (cursor, end)
                    picture_start, picture_end = (max(source_start, video_start), min(source_end, video_end))
                    for missing_start, missing_end in ((cursor, cursor + round(max(0, picture_start - source_start) / speech_rate)), (end - round(max(0, source_end - picture_end) / speech_rate), end)) if picture_end > picture_start else ((cursor, end),):
                        if missing_end > missing_start:
                            gap = {**segment, 'timeline_start_us': missing_start, 'timeline_end_us': missing_end, 'picture_stream_gap': True}
                            tts_segments.append((slot, segment_index, gap, row))
                    if picture_end <= picture_start:
                        cursor = audio_range_end
                        continue
                    cursor = audio_range_start + round((picture_start - source_start) / speech_rate)
                    end = audio_range_end - round((source_end - picture_end) / speech_rate)
                    source_start, source_end = (picture_start, picture_end)
                    source_event_id = str(segment.get('voice_resolution', {}).get('source_event_id', ''))
                    item = {'lower_track_id': f'{slot}REDACTED_8{segment_index:02d}-{range_index:02d}', 'carrier_kind': 'original_event_carrier', 'timeline_start_us': cursor, 'timeline_end_us': end, 'visual_candidate_id': str(carrier['visual_candidate_id']), 'visual_support_id': str(carrier['visual_support_id']), 'source_id': str(carrier.get('source_id', segment.get('source_id', ''))), 'source_start_us': source_start, 'source_end_us': source_end, 'playback_rate': (source_end - source_start) / (end - cursor), 'audio_event_ids': [event_id], 'source_event_id': source_event_id, 'playback_instance_id': f'{slot}REDACTED_9{source_event_id}' if source_event_id else f'{slot}REDACTED_10{event_id}', 'hidden_lower_track': True}
                    item.update(slot=slot, role='speaker_anchor')
                    fixed[slot].append(item)
                    fixed_uses.append(item)
                    cursor = audio_range_end
                if cursor != timeline_end:
                    fail('original_carrier_mapping_incomplete', 'visual_option_compile', slot, package_root / 'REDACTED_4' / f'{slot}REDACTED_5', f'REDACTED_6{event_id}', 'REDACTED_11')
                continue
    selected: list[dict[str, Any]] = []
    selected_candidate_counts: Counter[tuple[str, str]] = Counter()
    selected_source_counts: Counter[tuple[str, str]] = Counter(((str(row.get('slot', '')), str(row.get('source_id', '')).casefold()) for row in fixed_uses))
    visible_minimum = int(visible_shot_duration_contract()['target_min_us'])
    for slot, segment_index, segment, row in sorted([] if synchronous_only else tts_segments, key=lambda item: bool(item[2].get('picture_stream_gap'))):
        unavailable_lower_candidate_ids = {str(use['visual_candidate_id']) for use in lower_avoidance_reservations if not cross_slot_aroll_reuse_allowed({'slot': slot, 'role': 'speaker_anchor'}, use) and str(use.get('role', '')) not in {'speaker_anchor', 'speaker_base', 'aroll'}}
        cursor = int(segment['timeline_start_us'])
        end = int(segment['timeline_end_us'])
        part_index = 0
        while cursor < end:
            remaining = end - cursor
            carrier_rate = float(segment['playback_rate']) if segment.get('picture_stream_gap') else 1.0
            choice: dict[str, Any] | None = None
            choice_rank: tuple[Any, ...] | None = None
            event_supports = [support for support in row.get('supports', []) if isinstance(support, dict)]
            support_pool = [*event_supports, *private_supports]
            for support in support_pool:
                candidate_id = str(support.get('visual_candidate_id', ''))
                if not candidate_is_allowed(support) or candidate_id in unavailable_lower_candidate_ids or (not {'aroll', 'speaker_base'}.intersection(support.get('eligible_roles', []))):
                    continue
                for source_start, source_end in visual_support_source_ranges(support):
                    video_start, video_end = picture_bounds(str(support['source_id']))
                    source_start, source_end = (max(source_start, video_start), min(source_end, video_end))
                    if source_end <= source_start:
                        continue
                    blocking_uses = [occupied for occupied in [*lower_avoidance_reservations, *fixed_uses, *selected] if not cross_slot_aroll_reuse_allowed({'slot': slot, 'role': 'speaker_anchor'}, occupied) and (not (not segment.get('picture_stream_gap') and occupied.get('slot') == slot and (occupied in [*fixed_uses, *selected])))]
                    free_ranges = _free_source_ranges(str(support['source_id']), [(source_start, source_end)], blocking_uses)
                    for a, b in free_ranges:
                        duration = min(remaining, int((b - a) / carrier_rate))
                        if 0 < remaining - duration < visible_minimum and remaining >= 2 * visible_minimum:
                            duration = remaining - visible_minimum
                        if duration <= 0:
                            continue
                        candidate_choice = {'lower_track_id': f'{slot}REDACTED_12{segment_index:02d}-{part_index + 1:02d}-{candidate_id}', 'carrier_kind': 'original_picture_gap_carrier' if segment.get('picture_stream_gap') else 'voiceover_hidden_carrier' if segment.get('visual_binding') == 'independent_voiceover' else 'tts_hidden_carrier', 'timeline_start_us': cursor, 'timeline_end_us': cursor + duration, 'visual_candidate_id': candidate_id, 'visual_support_id': str(support['visual_support_id']), 'source_id': str(support.get('source_id', '')), 'source_start_us': a, 'source_end_us': a + round(duration * carrier_rate), 'playback_rate': carrier_rate, 'audio_event_ids': [str(segment.get('delivery_event_id', ''))], 'hidden_lower_track': True, 'slot': slot, 'role': 'speaker_anchor', 'playback_instance_id': f'{slot}REDACTED_13{segment_index:02d}-{part_index + 1:02d}', 'reserve_for_proof': 'proof' in support.get('allowed_roles', []), '_selected_support': support}
                        rank = (selected_source_counts[slot, str(candidate_choice['source_id']).casefold()], selected_candidate_counts[slot, candidate_id], bool(candidate_choice['reserve_for_proof']), -(int(candidate_choice['timeline_end_us']) - int(candidate_choice['timeline_start_us'])), str(candidate_choice['source_id']).casefold(), int(candidate_choice['source_start_us']), str(candidate_choice['visual_candidate_id']))
                        if choice_rank is None or rank < choice_rank:
                            choice = candidate_choice
                            choice_rank = rank
            if choice is None:
                affected = [str(anchor['anchor_id']) for anchor in audio_programs[slot].get('semantic_time_anchors', []) if int(anchor['timeline_start_us']) < end and int(anchor['timeline_end_us']) > cursor]
                fail('tts_aroll_carrier_missing', 'visual_option_compile', slot, package_root / 'REDACTED_4' / f'{slot}REDACTED_5', f"REDACTED_6{segment.get('delivery_event_id')}REDACTED_14{cursor}", 'REDACTED_15' + json.dumps({'event_id': str(segment.get('delivery_event_id', '')), 'timeline_start_us': cursor, 'timeline_end_us': end, 'missing_duration_us': end - cursor, 'material_set_infeasible_proven': False}, ensure_ascii=False), *(affected or [str(segment.get('delivery_event_id', ''))]))
            choice.pop('reserve_for_proof')
            chosen_support = copy.deepcopy(choice.pop('_selected_support'))
            selected.append(choice)
            selected_candidate_counts[slot, str(choice['visual_candidate_id'])] += 1
            selected_source_counts[slot, str(choice['source_id']).casefold()] += 1
            selected_supports[slot].append({'event_id': str(segment.get('delivery_event_id', '')), 'support': chosen_support})
            cursor = int(choice['timeline_end_us'])
            part_index += 1
    for slot in slots:
        actual = sorted([*fixed[slot], *(row for row in selected if row['slot'] == slot)], key=lambda row: int(row['timeline_start_us']))
        cursor = 0
        for index, row in enumerate(actual):
            if not synchronous_only and int(row['timeline_start_us']) != cursor:
                fail('canonical_lower_coverage_gap', 'visual_option_compile', slot, package_root / 'REDACTED_4' / f'{slot}REDACTED_5', row['lower_track_id'], 'REDACTED_16', *row.get('audio_event_ids', []))
            cursor = int(row['timeline_end_us'])
            source, left, right = visual_source_interval(row)
            for prior in actual[:index]:
                other, a, b = visual_source_interval(prior)
                if source == other and max(left, a) < min(right, b):
                    replay_carriers = {'tts_hidden_carrier', 'voiceover_hidden_carrier'}
                    if not (str(row.get('carrier_kind', '')) in replay_carriers or str(prior.get('carrier_kind', '')) in replay_carriers):
                        fail('canonical_lower_source_overlap', 'visual_option_compile', slot, package_root / 'REDACTED_4' / f'{slot}REDACTED_5', row['lower_track_id'], 'REDACTED_17' + json.dumps({'source_id': row['source_id'], 'source_overlap_us': [max(left, a), min(right, b)], 'lower_track_ids': [prior['lower_track_id'], row['lower_track_id']]}, ensure_ascii=False), *prior.get('audio_event_ids', []), *row.get('audio_event_ids', []))
        if not synchronous_only and cursor != int(audio_programs[slot]['duration_us']):
            fail('canonical_lower_coverage_gap', 'visual_option_compile', slot, package_root / 'REDACTED_4' / f'{slot}REDACTED_5', 'canonical_lower_track', 'REDACTED_18')
    return {'lower_track_id': 'REDACTED_19', 'slots': {slot: sorted([*fixed[slot], *(row for row in selected if row['slot'] == slot)], key=lambda row: int(row['timeline_start_us'])) for slot in slots}, 'selected_supports': selected_supports}

def _map_window_to_lower(lower: dict[str, Any], start_us: int, end_us: int) -> tuple[str, int, int, float]:
    mapping = slice_source_timeline_mapping(lower, start_us, end_us)
    return ('REDACTED_20', int(mapping['source_start_us']), int(mapping['source_end_us']), float(mapping['playback_rate']))

def _lower_parts_for_window(lower_tracks: list[dict[str, Any]], candidate_id: str, support_id: str, start_us: int, end_us: int) -> list[dict[str, Any]]:
    cursor = start_us
    playback_instance_id: str | None = None
    parts: list[dict[str, Any]] = []
    for lower in sorted(lower_tracks, key=lambda row: int(row.get('timeline_start_us', -1))):
        if str(lower.get('visual_candidate_id', '')) != candidate_id or str(lower.get('visual_support_id', '')) != support_id:
            continue
        lower_start = int(lower.get('timeline_start_us', -1))
        lower_end = int(lower.get('timeline_end_us', -1))
        part_start = max(start_us, lower_start)
        part_end = min(end_us, lower_end)
        if part_end <= part_start or part_start != cursor:
            continue
        events = {str(value) for value in lower.get('audio_event_ids', []) if str(value)}
        current_instance = str(lower.get('playback_instance_id', '')).strip()
        if playback_instance_id is None:
            playback_instance_id = current_instance
        elif not current_instance or current_instance != playback_instance_id:
            return []
        _label, source_start, source_end, playback_rate = _map_window_to_lower(lower, part_start, part_end)
        parts.append({'lower_track_id': str(lower.get('lower_track_id', '')), 'timeline_start_us': part_start, 'timeline_end_us': part_end, 'source_start_us': source_start, 'source_end_us': source_end, 'playback_rate': playback_rate, 'audio_event_ids': sorted(events), 'lower_track_id': str(lower.get('lower_track_id', '')), 'carrier_kind': str(lower.get('carrier_kind', '')), 'source_event_id': str(lower.get('source_event_id', '')), 'playback_instance_id': str(lower.get('playback_instance_id', '')), 'visual_candidate_id': str(lower.get('visual_candidate_id', '')), 'visual_support_id': str(lower.get('visual_support_id', '')), 'source_id': str(lower.get('source_id', ''))})
        cursor = part_end
        if cursor == end_us:
            break
    return parts if cursor == end_us else []

def _broll_content_priority(candidate: dict[str, Any]) -> tuple[int, str]:
    return candidate_broll_content_priority(candidate)

def _option_for_slice(slot: str, partition_index: int, window_index: int, start_us: int, end_us: int, event_ids: list[str], support: dict[str, Any], candidate: dict[str, Any], source_slice: tuple[str, int, int, float], lower_tracks: list[dict[str, Any]], semantic_anchors: list[dict[str, Any]], *, lower_parts_override: list[dict[str, Any]] | None=None) -> dict[str, Any] | None:
    support_roles = {str(value) for value in support.get('eligible_roles', [])}
    candidate_roles = {str(value) for value in candidate.get('allowed_roles', [])}
    roles = support_roles & candidate_roles
    lower_parts = copy.deepcopy(lower_parts_override) if lower_parts_override is not None else _lower_parts_for_window(lower_tracks, str(candidate.get('candidate_id', '')), str(support.get('visual_support_id', '')), start_us, end_us)
    if lower_parts:
        purpose, role = ('speaker', 'speaker_base')
    elif support.get('character_speaker_carrier') and 'speaker_base' in support_roles and candidate_roles.intersection({'speaker_base', 'aroll'}):
        purpose, role = ('speaker', 'speaker_base')
    elif 'proof' in roles:
        purpose, role = ('fact_proof', 'proof')
    elif 'aroll' in roles:
        purpose, role = ('establishing', 'aroll')
    elif 'speaker_base' in roles:
        return None
    else:
        return None
    if lower_parts:
        slice_label = 'REDACTED_20' if len(lower_parts) == 1 else 'REDACTED_21'
        id_source_start = int(lower_parts[0]['source_start_us'])
        id_source_end = int(lower_parts[-1]['source_end_us'])
        source_start = min((int(part['source_start_us']) for part in lower_parts))
        source_end = max((int(part['source_end_us']) for part in lower_parts))
        playback_rate = sum((int(part['source_end_us']) - int(part['source_start_us']) for part in lower_parts)) / (end_us - start_us)
    else:
        slice_label, source_start, source_end, playback_rate = source_slice
        id_source_start, id_source_end = (source_start, source_end)
    overlapping_anchors = [anchor for anchor in semantic_anchors if isinstance(anchor, dict) and start_us < int(anchor.get('timeline_end_us', -1)) and (end_us > int(anchor.get('timeline_start_us', -1)))]
    priority, priority_name = _broll_content_priority(candidate)
    playback_instance_id = str(lower_parts[0].get('playback_instance_id', '')) if lower_parts else ''
    source_event_id = str(lower_parts[0].get('source_event_id', '')) if lower_parts else ''
    evidence_start = int(support.get('source_start_us', -1))
    evidence_end = int(support.get('source_end_us', -1))
    visible_parts = lower_parts or [{'source_start_us': source_start, 'source_end_us': source_end}]
    if not lower_parts and any((not any((left <= int(part['source_start_us']) < int(part['source_end_us']) <= right for left, right in visual_support_source_ranges(support))) for part in visible_parts)):
        return None
    return {'visual_option_id': f"{slot}REDACTED_22{partition_index + 1:04d}REDACTED_23{window_index + 1:02d}-{candidate['candidate_id']}-{support['visual_support_id']}-{slice_label}-{id_source_start}-{id_source_end}", 'timeline_start_us': start_us, 'timeline_end_us': end_us, 'source_start_us': source_start, 'source_end_us': source_end, 'evidence_source_start_us': evidence_start, 'evidence_source_end_us': evidence_end, 'playback_rate': playback_rate, 'candidate_id': str(candidate['candidate_id']), 'support_id': str(support['visual_support_id']), 'visual_candidate_id': str(candidate['candidate_id']), 'visual_support_id': str(support['visual_support_id']), 'source_id': str(candidate.get('source_id', '')), 'audio_event_ids': event_ids, 'source_event_id': source_event_id, 'semantic_anchor_ids': [str(anchor.get('anchor_id', '')) for anchor in overlapping_anchors], 'semantic_text': ''.join((str(anchor.get('text', '')) for anchor in overlapping_anchors)), 'multi_dish_fast_cut': role != 'speaker_anchor' and bool(overlapping_anchors) and all((anchor_allows_food_fast_cut(anchor) for anchor in overlapping_anchors)), 'visible_evidence': str(support.get('visible_evidence', '')), 'semantic_support': str(support.get('visible_evidence', '')), 'visual_purpose': purpose, 'visual_role': role, 'character_speaker_carrier': support.get('character_speaker_carrier') is True, 'privacy_projection': _privacy_projection(candidate, source_start, source_end), 'proof_tags': copy.deepcopy(candidate.get('proof_tags', [])), 'broll_content_priority': priority, 'broll_content_class': priority_name, 'classifier_content_class': str(candidate.get('classifier_content_class', '')), 'store_identity_status': 'current' if _store_identity_current(candidate) else 'not_store_identity', 'shot_family_id': str(candidate.get('shot_family_id', '')), 'source_slice_basis': slice_label, 'playback_instance_id': playback_instance_id, 'canonical_lower_parts': copy.deepcopy(lower_parts), 'visible_duration_validity': True, 'density_contribution': 1, 'join_compatibility': 'hard_contract_valid'}

def _merge_ranges(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(ranges):
        if end < start:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged

def _free_source_ranges(source_id: str, ranges: list[tuple[int, int]], occupied: list[dict[str, Any]]) -> list[tuple[int, int]]:
    source = source_id.replace('\\', '/').casefold()
    free = list(ranges)
    for use in occupied:
        for part in visual_occupancy_parts(use):
            other_source, left, right = visual_source_interval(part)
            if other_source != source:
                continue
            remaining = []
            for start, end in free:
                if end <= left or start >= right:
                    remaining.append((start, end))
                else:
                    if start < left:
                        remaining.append((start, left))
                    if right < end:
                        remaining.append((right, end))
            free = remaining
    return free

def _canonical_visible_source_ranges(support: dict[str, Any], carrier_parts: list[dict[str, Any]], occupied: list[dict[str, Any]], *, stream_bounds: dict[str, tuple[int, int]] | None=None) -> list[tuple[int, int]]:
    ranges = []
    observed_ranges = visual_support_source_ranges(support)
    observed_head = min((left for left, _ in observed_ranges), default=-1)
    for carrier in carrier_parts:
        carrier_start = int(carrier['source_start_us'])
        carrier_end = int(carrier['source_end_us'])
        video = (stream_bounds or {}).get('video')
        audio = (stream_bounds or {}).get('audio')
        normalize_stream_head = carrier.get('carrier_kind') == 'original_event_carrier' and video is not None and (audio is not None) and (carrier_start == video[0]) and (0 < audio[0] - video[0] <= MEDIA_BOUNDARY_TOLERANCE_US)
        normalize_observed_head = carrier.get('carrier_kind') == 'original_event_carrier' and video is not None and (carrier_start == video[0])
        observed = [(max(video[0] if normalize_stream_head and left == audio[0] or (normalize_observed_head and left == observed_head and (0 < left - carrier_start <= MEDIA_BOUNDARY_TOLERANCE_US)) else left, carrier_start), min(right, carrier_end)) for left, right in observed_ranges]
        instance = str(carrier.get('playback_instance_id', ''))
        others = [part for use in occupied if not bool(use.get('hidden_lower_track')) and (not cross_slot_aroll_reuse_allowed(carrier, use)) for part in visual_occupancy_parts(use) if not (instance and instance == str(part.get('playback_instance_id', '')))]
        ranges.extend(_free_source_ranges(str(carrier['source_id']), [(left, right) for left, right in observed if left < right], others))
    return _merge_ranges(ranges)

def _canonical_timeline_ranges(lower_tracks: list[dict[str, Any]], candidate_id: str, support_id: str, source_ranges: list[tuple[int, int]], *, source_id: str='', event_ids: list[str] | None=None) -> list[tuple[int, int]]:
    ranges_by_instance: dict[str, list[tuple[int, int]]] = {}
    normalized_source = str(source_id).replace('\\', '/').casefold()
    normalized_events = {str(value) for value in event_ids or [] if str(value)}
    for lower in lower_tracks:
        exact_identity = lower['visual_candidate_id'] == candidate_id and lower['visual_support_id'] == support_id
        same_original_playback = bool(normalized_source and str(lower.get('source_id', '')).replace('\\', '/').casefold() == normalized_source and normalized_events.intersection((str(value) for value in lower.get('audio_event_ids', []))) and (lower.get('carrier_kind') == 'original_event_carrier'))
        if not exact_identity and (not same_original_playback):
            continue
        t0, t1 = (int(lower['timeline_start_us']), int(lower['timeline_end_us']))
        if t0 >= t1:
            continue
        s0, s1 = (int(lower['source_start_us']), int(lower['source_end_us']))
        if s0 >= s1:
            continue
        instance_id = str(lower.get('playback_instance_id') or lower.get('lower_track_id', ''))
        for left, right in source_ranges:
            left, right = (max(s0, left), min(s1, right))
            if left >= right:
                continue
            start = t0 + ((left - s0) * (t1 - t0) + (s1 - s0) - 1) // (s1 - s0)
            end = t0 + (right - s0) * (t1 - t0) // (s1 - s0)
            if start < end:
                ranges_by_instance.setdefault(instance_id, []).append((start, end))
    return sorted((pair for ranges in ranges_by_instance.values() for pair in _merge_ranges(ranges)))

def _project_visual_windows(windows, source_anchors):
    for window in windows:
        left, right = (int(window['timeline_start_us']), int(window['timeline_end_us']))
        source_ids = set(window.get('source_anchor_ids', []))
        overlaps = [row for row in source_anchors if int(row['timeline_start_us']) < right and int(row['timeline_end_us']) > left]
        selected = [row for row in overlaps if row.get('anchor_id') in source_ids]
        rows = selected if (window.get('revision_visible_id') or window.get('revision_visible_ids')) and selected else [row for row in overlaps if row.get('event_id') == window.get('event_id') or row.get('anchor_id') in source_ids]
        if not rows:
            raise ValueError('REDACTED_24')
        window['text'] = ''.join((str(row.get('text', '')) for row in rows))
        window['source_anchor_ids'] = [row['anchor_id'] for row in rows]
        window['caption_unit_indices'] = list(dict.fromkeys((index for row in rows for index in row.get('caption_unit_indices', [row.get('caption_unit_index')]) if index is not None)))
        for key in ('spoken_start_us', 'spoken_end_us'):
            values = [int(row[key]) for row in rows if key in row]
            if values:
                window[key] = max(left, min(values)) if key == 'spoken_start_us' else min(right, max(values))
            else:
                window.pop(key, None)
        if all((row.get('timing_source') == 'estimated_caption_display_for_visual_selection' for row in rows)):
            window['timing_source'] = 'estimated_caption_display_for_visual_selection'
    return windows

def _single_track_visual_anchors(anchors: list[dict[str, Any]], *, maximum_by_event: dict[str, int] | None=None) -> list[dict[str, Any]]:
    grouped: list[dict[str, Any]] = []
    for original in anchors:
        anchor = copy.deepcopy(original)
        previous = grouped[-1] if grouped else None
        if previous and previous.get('event_id') == anchor.get('event_id') and (int(previous['timeline_end_us']) - int(previous['timeline_start_us']) < 1200000 or int(anchor['timeline_end_us']) - int(anchor['timeline_start_us']) < 1200000) and (int(anchor['timeline_end_us']) - int(previous['timeline_start_us']) <= 2500000):
            previous.setdefault('source_anchor_ids', [previous['anchor_id']]).append(anchor['anchor_id'])
            previous['text'] += anchor['text']
            previous['timeline_end_us'] = anchor['timeline_end_us']
            previous['spoken_end_us'] = anchor.get('spoken_end_us', anchor['timeline_end_us'])
            previous.setdefault('spoken_ranges', []).extend(anchor.get('spoken_ranges', []))
        else:
            grouped.append(anchor)
    bounded = _cloud_visual_anchor_ranges(grouped)
    if maximum_by_event is None:
        return _project_visual_windows(bounded, anchors)
    result: list[dict[str, Any]] = []
    groups: list[list[dict[str, Any]]] = []
    for anchor in bounded:
        if groups and groups[-1][-1].get('event_id') == anchor.get('event_id') and (groups[-1][-1]['timeline_end_us'] == anchor['timeline_start_us']):
            groups[-1].append(anchor)
        else:
            groups.append([anchor])
    minimum = int(visible_shot_duration_contract()['target_min_us'])
    for rows in groups:
        maximum = min(int(visible_shot_duration_contract()['target_max_us']), maximum_by_event.get(str(rows[0].get('event_id', '')), 0))
        if maximum < minimum or all((int(visible_shot_duration_contract()['hard_min_us']) <= int(row['timeline_end_us']) - int(row['timeline_start_us']) <= maximum for row in rows)):
            result.extend(rows)
            continue
        start, end = (int(rows[0]['timeline_start_us']), int(rows[-1]['timeline_end_us']))
        count = (end - start + maximum - 1) // maximum
        if (end - start) // count < minimum:
            result.extend(rows)
            continue
        for index in range(count):
            left = start + (end - start) * index // count
            right = start + (end - start) * (index + 1) // count
            overlapping = [row for row in rows if int(row['timeline_start_us']) < right and int(row['timeline_end_us']) > left]
            part = copy.deepcopy(overlapping[0])
            part.update({'anchor_id': f"{rows[0]['anchor_id']}REDACTED_25{index + 1:02d}", 'timeline_start_us': left, 'timeline_end_us': right, 'text': ''.join(dict.fromkeys((str(row.get('text', '')) for row in overlapping))), 'source_anchor_ids': list(dict.fromkeys((aid for row in overlapping for aid in row.get('source_anchor_ids', [row['anchor_id']])))), 'spoken_start_us': max(left, int(overlapping[0].get('spoken_start_us', left))), 'spoken_end_us': min(right, int(overlapping[-1].get('spoken_end_us', right))), 'spoken_ranges': [copy.deepcopy(value) for row in overlapping for value in row.get('spoken_ranges', []) if int(value.get('timeline_start_us', -1)) < right and int(value.get('timeline_end_us', -1)) > left], 'timing_source': 'evidence_bounded_visual_partition'})
            result.append(part)
    return _project_visual_windows(result, anchors)

def _capacity_fitted_cloud_quick_anchors(anchors: list[dict[str, Any]], capacities: list[int]) -> list[dict[str, Any]] | None:
    if not anchors or len({str(row.get('event_id', '')) for row in anchors}) != 1:
        return None
    start = min((int(row['timeline_start_us']) for row in anchors))
    end = max((int(row['timeline_end_us']) for row in anchors))
    duration = end - start
    minimum = MULTI_DISH_FAST_CUT_MIN_US
    maximum = int(visible_shot_duration_contract()['target_max_us'])
    usable = sorted((min(maximum, int(value)) for value in capacities if int(value) >= minimum), reverse=True)
    selected: list[int] = []
    for capacity in usable:
        selected.append(capacity)
        if sum(selected) >= duration and len(selected) * minimum <= duration:
            break
    if not selected or sum(selected) < duration or len(selected) * minimum > duration:
        return None
    durations = fit_picture_durations(duration, [minimum] * len(selected), selected, [min(capacity, 1500000) for capacity in selected])
    result: list[dict[str, Any]] = []
    cursor = start
    event_id = str(anchors[0].get('event_id', ''))
    for index, shot_duration in enumerate(durations):
        right = cursor + int(shot_duration)
        overlapping = [row for row in anchors if int(row['timeline_start_us']) < right and int(row['timeline_end_us']) > cursor]
        part = copy.deepcopy(overlapping[0] if overlapping else anchors[0])
        part.update({'anchor_id': f'{event_id}REDACTED_26{index + 1:03d}', 'timeline_start_us': cursor, 'timeline_end_us': right, 'timing_source': 'reviewed_capacity_fitted_quick_cut', 'deterministic_quick_cut': True})
        result.append(part)
        cursor = right
    if cursor != end:
        raise ValueError('REDACTED_27')
    return _project_visual_windows(result, anchors)

def _cloud_support_view(candidate, support):
    view = copy.deepcopy(candidate)
    description = str(support.get('visible_evidence', candidate.get('visual_statement', '')))
    if description != str(candidate.get('visual_statement', '')):
        for key in ('content_focus', 'classifier_content_class', 'broll_content_class', 'semantic_group', 'candidate_visual_observations', 'retrieval_observations', 'proof_tags'):
            view.pop(key, None)
        for key in ('observed_subjects', 'observed_actions', 'observed_scenes'):
            view[key] = [value for value in candidate.get(key, []) if str(value) in description]
    view.update(visual_statement=description, visible_evidence=description, evidence_support=[copy.deepcopy(support)])
    return view

def _visible_subject_fit(text, view, established):
    evidence = str(view.get('visible_evidence', ''))
    if 'REDACTED_28' in text and re.search('REDACTED_29', text):
        if re.search('REDACTED_30', evidence):
            return -1
        if any((tag in evidence for tag in established)):
            if re.search('REDACTED_31', evidence):
                return 0
            if candidate_face_visibility(view) != 'not_visible_in_observation':
                return 1
            return 2 + int(any((re.search(re.escape(tag) + 'REDACTED_32', evidence) for tag in established)))
    if 'REDACTED_33' not in text and re.search('REDACTED_34', evidence):
        return -1
    return 0

def _cloud_relevance(text, view):
    groups = visual_content_groups(text)
    specific = groups - {'REDACTED_35', 'REDACTED_36'}
    group_match = int(bool(specific & candidate_visual_groups(view)))
    normalized = re.sub('REDACTED_37', '', str(text))
    observed = str(view.get('visible_evidence', ''))
    lexical = sum((normalized[i:i + 2] in observed for i in range(len(normalized) - 1) if re.fullmatch('REDACTED_38', normalized[i:i + 2])))
    return (group_match, *candidate_retrieval_rank(text, view), lexical)

def validate_cloud_required_visuals(slot, materials, program, visual_contract):
    required = (visual_contract or {}).get('required_visuals', [])
    if not required:
        return
    candidates = {row['candidate_id']: row for row in observed_visual_candidates(materials) if row.get('usability') != 'reject'}
    views = []
    for span in program.get('spans', []):
        candidate = candidates.get(span.get('visual_candidate_id'))
        if candidate is None:
            continue
        for support in candidate.get('evidence_support', []):
            if support.get('support_id') == span.get('visual_support_id') and support.get('level') == 'direct' and any((start <= int(span['source_start_us']) < int(span['source_end_us']) <= end for start, end in visual_support_source_ranges(support))):
                views.append(_cloud_support_view(candidate, support))
    try:
        from scripts.visual_selection_policy import required_visual_clauses
    except ImportError:
        from visual_selection_policy import required_visual_clauses
    missing = [text for text in required if not all((any((observed_requirement_matches(clause, view) for view in views)) for clause in required_visual_clauses(text)))]
    if missing:
        fail('cloud_cut_visual_gap', 'cloud_quick_match', slot, Path('REDACTED_39') / f'{slot}REDACTED_5', 'visual_contract.required_visuals', 'REDACTED_40' + 'REDACTED_41'.join(missing) + 'REDACTED_42', *missing)

def _cloud_required_bindings(slot, required, anchors, pool, views, preserved):
    assigned = {}
    missing = []
    try:
        from scripts.visual_selection_policy import required_visual_clauses
    except ImportError:
        from visual_selection_policy import required_visual_clauses
    clauses = [(text, clause) for text in required for clause in required_visual_clauses(text)]
    for original, requirement in clauses:
        matching = {key for key, view in views.items() if observed_requirement_matches(requirement, view)}
        if any(((str(row.get('visual_candidate_id')), str(row.get('visual_support_id'))) in matching for row in preserved.values())):
            continue
        reused = next((aid for aid, keys in assigned.items() if keys & matching), None)
        if reused is not None:
            assigned[reused] &= matching
            continue
        choices = []
        for anchor in anchors:
            aid = str(anchor['anchor_id'])
            if aid in preserved or aid in assigned:
                continue
            needed = int(anchor['timeline_end_us']) - int(anchor['timeline_start_us'])
            legal = {key for key in matching if candidate_matches_visual_intent(str(anchor.get('text', '')), views[key]) and any((end - start >= needed for start, end in pool[key].get('available_ranges_by_anchor', {}).get(aid, pool[key]['available_ranges'])))}
            if legal:
                relevance = max((_cloud_relevance(str(anchor.get('text', '')), views[key]) for key in legal))
                choices.append((tuple((-value for value in relevance)), int(anchor['timeline_start_us']), aid, legal))
        if choices:
            _rank, _start, aid, legal = min(choices, key=lambda row: row[:3])
            assigned[aid] = legal
        elif original not in missing:
            missing.append(original)
    if missing:
        fail('cloud_cut_visual_gap', 'cloud_quick_match', slot, Path('REDACTED_39') / f'{slot}REDACTED_5', 'visual_contract.required_visuals', 'REDACTED_43' + 'REDACTED_41'.join(missing) + 'REDACTED_44', *missing)
    return assigned

def compile_cloud_visual_selection(slot: str, materials: dict[str, Any], audio_program: dict[str, Any], allocation: dict[str, Any], packaging: list[dict[str, Any]], *, prior_program: dict[str, Any] | None=None, forbid_person_visuals: bool=False, rejected_spans: list[dict[str, Any]] | None=None, package_root: Path | None=None, operation_id: str | None=None, previous_selection: tuple[dict[str, Any], dict[str, Any]] | None=None, _legacy_replay_for_recovery: bool=False, visual_contract: dict[str, Any] | None=None) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    original_sources = {str(segment.get('source_id', '')).replace('\\', '/').casefold() for segment in audio_program.get('segments', []) if segment.get('mode') == 'original'}
    candidates = {str(row['candidate_id']): row for row in observed_visual_candidates(materials) if isinstance(row, dict) and row.get('usability') != 'reject' and _privacy_complete(row) and (not forbid_person_visuals or candidate_face_visibility(row) == 'not_visible_in_observation') and (previous_selection is not None or prior_program is not None or independent_visual_allowed(row) or (str(row.get('source_id', '')).replace('\\', '/').casefold() in original_sources))}
    for cid, candidate in list(candidates.items()) if not _legacy_replay_for_recovery else []:
        approval = candidate.get('generated_visual_approval')
        if not approval:
            continue
        if approval.get('slot') != slot or not operation_id or approval.get('operation_id') != operation_id or (package_root is None):
            del candidates[cid]
            continue
        validate_generated_visual_approval(package_root, approval)
    support_pool = {}
    support_views = {}
    for candidate_id, candidate in candidates.items():
        roles = sorted({'aroll', 'proof'}.intersection(candidate.get('allowed_roles', [])))
        if not roles:
            continue
        for support in candidate.get('evidence_support', []):
            if not isinstance(support, dict) or support.get('level') != 'direct' or (not support.get('support_id')):
                continue
            key = (candidate_id, str(support['support_id']))
            support_pool[key] = {**copy.deepcopy(support), 'visual_candidate_id': candidate_id, 'visual_support_id': key[1], 'source_id': candidate['source_id'], 'support_level': 'direct', 'allowed_roles': candidate.get('allowed_roles', []), 'eligible_roles': roles}
            support_views[key] = _cloud_support_view(candidate, support)
    audio_events = list(dict.fromkeys((str(segment.get('delivery_event_id', '')) for segment in audio_program.get('segments', []) if isinstance(segment, dict) and str(segment.get('delivery_event_id', '')))))
    supports_by_event = {event_id: [support for key, support in support_pool.items() if any((candidate_matches_visual_intent(str(anchor.get('text', '')), support_views[key]) for anchor in audio_program.get('semantic_time_anchors', []) if anchor.get('event_id') == event_id))] for event_id in audio_events}
    history = allocation.get('predecessor_visual_history', allocation.get('predecessor_visual_reservations', []))
    reservations = []
    relevant_reservations = []
    relevant_reservations.extend(copy.deepcopy(rejected_spans or []))
    shareable = unique_food_reuse_candidates(candidates)

    def exclusive_reservations(cid, anchor=None):
        return [row for row in relevant_reservations if (prior_program is None or anchor is None or (int(row['timeline_start_us']) < int(anchor['timeline_end_us']) and int(row['timeline_end_us']) > int(anchor['timeline_start_us']))) and (row in (rejected_spans or []) or not cross_slot_aroll_reuse_allowed({'slot': slot, 'visual_candidate_id': cid}, row, shareable))]
    maximum_by_event = {event_id: max((picture_display_capacity_us(end - start) for support in supports if str(support.get('visual_candidate_id', '')) in candidates and {'aroll', 'proof'}.intersection(support.get('eligible_roles', [])) for start, end in _free_source_ranges(str(candidates[str(support['visual_candidate_id'])]['source_id']), visual_support_source_ranges(support), exclusive_reservations(str(support['visual_candidate_id'])))), default=0) for event_id, supports in supports_by_event.items()} if prior_program is None else None
    quick_capacities = [picture_display_capacity_us(end - start) for support in support_pool.values() for start, end in _free_source_ranges(str(support['source_id']), visual_support_source_ranges(support), relevant_reservations)] if prior_program is None else []
    anchors = _capacity_fitted_cloud_quick_anchors(audio_program.get('semantic_time_anchors', []), quick_capacities) or _single_track_visual_anchors(audio_program.get('semantic_time_anchors', []), maximum_by_event=maximum_by_event)
    preserved: dict[str, dict[str, Any]] = {}
    if previous_selection is not None:
        previous_options, previous_result = previous_selection
        anchors = copy.deepcopy(previous_options[slot]['semantic_time_anchors'])
        old_pool = {row['visual_option_id']: row for row in visual_candidate_pool([slot], previous_options)[slot]}
        for anchor in anchors:
            shots = previous_result['slot_visual_decisions'][slot][anchor['anchor_id']]['selected_shots']
            if len(shots) != 1:
                raise ValueError('REDACTED_45')
            shot = shots[0]
            option = old_pool[shot['visual_option_id']]
            cid = option['visual_candidate_id']
            candidate = candidates.get(cid)
            if candidate is None:
                continue
            approval = candidate.get('generated_visual_approval')
            start = int(shot['source_start_us'])
            prior_matches = [span for span in (prior_program or {}).get('spans', []) if span.get('visual_candidate_id') == cid and int(span.get('timeline_start_us', -1)) == int(anchor['timeline_start_us']) and (int(span.get('timeline_end_us', -1)) == int(anchor['timeline_end_us']))]
            source_duration = int(prior_matches[0]['source_end_us']) - int(prior_matches[0]['source_start_us']) if len(prior_matches) == 1 else picture_source_duration_bounds_us(int(anchor['timeline_end_us']) - int(anchor['timeline_start_us']))[0]
            end = start + source_duration
            if approval and (normalized_visual_text(approval['target_text']) not in normalized_visual_text(anchor['text']) or not approval['source_start_us'] <= start < end <= approval['source_end_us']):
                continue
            preserved[anchor['anchor_id']] = {'visual_candidate_id': cid, 'visual_support_id': option['visual_support_id'], 'source_id': candidate['source_id'], 'source_start_us': start, 'source_end_us': end, 'timeline_start_us': int(anchor['timeline_start_us']), 'timeline_end_us': int(anchor['timeline_end_us']), 'composition': copy.deepcopy(shot.get('composition', {})), 'retained_catalog_source_end_us': option['source_end_us']}
    if prior_program is not None:
        saved_semantic_preserved = list(preserved.values())
        preserved = {}
        anchors = []
        for index, span in enumerate(prior_program.get('spans', [])):
            events = span.get('supports_delivery_event_ids', [])
            if len(events) != 1:
                fail('cloud_cut_visual_gap', 'cloud_quick_match', slot, Path('REDACTED_39') / f'{slot}REDACTED_5', str(span.get('visual_span_id', '')), 'REDACTED_46')
            anchor_id = f'{slot}REDACTED_47{index + 1:03d}'
            spoken = list(dict.fromkeys((str(row.get('text', '')) for row in audio_program.get('semantic_time_anchors', []) if row.get('event_id') == events[0] and int(row['timeline_start_us']) < int(span['timeline_end_us']) and (int(row['timeline_end_us']) > int(span['timeline_start_us'])))))
            if not spoken or not ''.join(spoken).strip():
                fail('cloud_cut_visual_gap', 'cloud_quick_match', slot, Path('REDACTED_39') / f'{slot}REDACTED_5', str(span.get('visual_span_id', '')), 'REDACTED_48')
            anchors.append({'anchor_id': anchor_id, 'event_id': events[0], 'text': ''.join(spoken), 'timeline_start_us': int(span['timeline_start_us']), 'timeline_end_us': int(span['timeline_end_us']), 'revision_visible_id': str(span['visual_span_id']), 'revision_fast_cut': span.get('multi_dish_fast_cut') is True})
            if span.get('visual_candidate_id') in candidates and span.get('visual_span_id') not in {row.get('visual_span_id') for row in rejected_spans or []}:
                semantic_match = next((row for row in saved_semantic_preserved if row.get('visual_candidate_id') == span.get('visual_candidate_id') and int(row.get('timeline_start_us', -1)) == int(span['timeline_start_us']) and (int(row.get('timeline_end_us', -1)) == int(span['timeline_end_us']))), None)
                proxy_original = None
                if semantic_match is None and package_root is not None:
                    try:
                        from scripts.aheng_source_cleanup import original_source_interval_from_cleanup_proxy
                    except ImportError:
                        from aheng_source_cleanup import original_source_interval_from_cleanup_proxy
                    proxy_original = original_source_interval_from_cleanup_proxy(span, package_root=package_root, candidate=candidates[span['visual_candidate_id']])
                preserved[anchor_id] = {**copy.deepcopy(span), **({'source_id': candidates[span['visual_candidate_id']]['source_id'], 'source_start_us': semantic_match['source_start_us'], 'source_end_us': semantic_match['source_end_us'], 'composition': copy.deepcopy(semantic_match.get('composition', {})), 'retained_catalog_source_end_us': semantic_match.get('retained_catalog_source_end_us', semantic_match['source_end_us'])} if semantic_match is not None else {}), **({'source_id': candidates[span['visual_candidate_id']]['source_id'], 'source_start_us': proxy_original[0], 'source_end_us': proxy_original[1], 'retained_catalog_source_end_us': max([end for support in candidates[span['visual_candidate_id']].get('evidence_support', []) for _start, end in visual_support_source_ranges(support) if _start <= proxy_original[0] < proxy_original[1] <= end], default=proxy_original[1])} if proxy_original is not None else {})}
    if materials.get('_source_examples') and (not (prior_program or previous_selection or _legacy_replay_for_recovery)):
        from scripts.aheng_food_view import phrase_views
        anchors = phrase_views(anchors, audio_program['semantic_time_anchors'], materials['_source_examples'])
    anchors = _project_visual_windows(anchors, audio_program.get('semantic_time_anchors', []))
    used_ids: set[str] = set()
    used_ranges: list[dict[str, Any]] = []
    evidence: dict[str, Any] = {}
    refs: list[dict[str, Any]] = []
    decisions: dict[str, Any] = {}
    available_pool = {key: {**row, 'available_ranges': _free_source_ranges(row['source_id'], visual_support_source_ranges(row), relevant_reservations), **({'available_ranges_by_anchor': {str(anchor['anchor_id']): _free_source_ranges(row['source_id'], visual_support_source_ranges(row), exclusive_reservations(key[0], anchor)) for anchor in anchors}} if prior_program is not None else {})} for key, row in support_pool.items()}
    required_bindings = _cloud_required_bindings(slot, (visual_contract or {}).get('required_visuals', []), anchors, available_pool, support_views, preserved)
    repetition_counts: Counter = Counter()
    previous_context = {}
    examples = materials.get('_source_examples') if not (prior_program or previous_selection or _legacy_replay_for_recovery) else None
    if examples:
        from scripts.aheng_food_view import example_match, measured_start, demonstrated_crop, opening_view, illustrated_span
    food_views = []
    preferred_windows = []
    detail_sources = set()
    seen_subjects = []
    chronological = not prior_program and previous_selection is None and (not _legacy_replay_for_recovery) and anchors and (anchors[0].get('deterministic_quick_cut') is True)
    scheduled_sources = {}
    preceding_context = {}
    if chronological:
        by_event = {}
        for i, unit in enumerate(anchors):
            event = unit.get('event_id')
            preceding_context[i] = by_event.get(event, '')
            text = str(unit.get('text', ''))
            if any((any(_cloud_relevance(text, v)) for v in support_views.values())):
                by_event[event] = text
            else:
                by_event.pop(event, None)
    ordered_anchors = sorted(enumerate(anchors), key=lambda item: -(int(item[1]['timeline_end_us']) - int(item[1]['timeline_start_us']))) if anchors and anchors[0].get('deterministic_quick_cut') is True else enumerate(anchors)
    for index, anchor in ordered_anchors:
        retained = preserved.get(str(anchor['anchor_id']))
        future_preserved = [row for key, row in preserved.items() if key != str(anchor['anchor_id'])]
        future_ids = {str(row['visual_candidate_id']) for row in future_preserved}
        needed = int(anchor['timeline_end_us']) - int(anchor['timeline_start_us'])
        quick_recovery_slow_motion = prior_program is not None and needed <= 1000000 and (not retained) and anchor_allows_food_fast_cut(anchor)
        if quick_recovery_slow_motion:
            anchor['REDACTED_49'] = True
        if not retained and (not quick_recovery_slow_motion):
            needed = max(visual_anchor_minimum_us(anchor), needed)
        source_needed = picture_source_duration_bounds_us(needed)[0]
        anchor_text = str(anchor.get('text', ''))
        intro = opening_view(examples, anchors, index) if examples else None
        view_text = anchor_text
        if examples:
            view_text = ''.join((r['text'] for r in audio_program['semantic_time_anchors'] if min(r['timeline_end_us'], anchor['timeline_end_us']) - max(r['timeline_start_us'], anchor['timeline_start_us']) >= 400000))
        preferences = [source for when, source in materials.get('reviewed_source_preferences', ()) if int(anchor['timeline_start_us']) <= when < int(anchor['timeline_end_us'])]
        food_context = text_requests_food_visual(anchor_text)
        pots = Counter((tag for event, time, tags in seen_subjects if event == anchor.get('event_id') and time <= anchor['timeline_start_us'] for tag in tags if isinstance(tag, str) and len(tag) > 1 and tag.endswith('REDACTED_50')))
        established = [tag for tag, count in pots.items() if count >= 2]
        context_text = preceding_context[index] if chronological else previous_context.get(str(anchor.get('event_id', '')), '')
        group_choices = []
        group_windows = []
        for support in support_pool.values():
            cid = str(support.get('visual_candidate_id', ''))
            key = (cid, str(support.get('visual_support_id', '')))
            view = support_views[key]
            if retained and (cid != retained.get('visual_candidate_id') or support.get('visual_support_id') != retained.get('visual_support_id')):
                continue
            if not retained and (not candidate_matches_visual_intent(anchor_text, view)) and (not _reviewed_store_environment(view)):
                continue
            if str(anchor['anchor_id']) in required_bindings and key not in required_bindings[str(anchor['anchor_id'])]:
                continue
            candidate = candidates.get(cid)
            roles = set(support.get('eligible_roles', [])) & set((candidate or {}).get('allowed_roles', []))
            if candidate is None or not roles.intersection({'proof', 'aroll'}):
                continue
            if not retained and (not independent_visual_allowed(candidate)):
                if not any((segment.get('mode') == 'original' and segment.get('delivery_event_id') == anchor.get('event_id') and (str(segment.get('source_id', '')).replace('\\', '/').casefold() == str(candidate.get('source_id', '')).replace('\\', '/').casefold()) for segment in audio_program.get('segments', []))):
                    continue
            approval = candidate.get('generated_visual_approval')
            if approval and (not _legacy_replay_for_recovery) and ('proof' not in roles or normalized_visual_text(approval['target_text']) not in normalized_visual_text(str(anchor.get('text', '')))):
                continue
            source_id = str(candidate['source_id'])
            priority, _ = _broll_content_priority(view)
            subject_rank = _cloud_relevance(anchor_text, view)
            if not _legacy_replay_for_recovery and (not retained) and (previous_selection is None):
                subject_rank = (_visible_subject_fit(anchor_text, view, established), *subject_rank)
            context_rank = _cloud_relevance(context_text, view)
            candidate_reservations = exclusive_reservations(cid, anchor)
            occupancy = [*candidate_reservations, *([] if retained and previous_selection is not None else [*used_ranges, *future_preserved])]
            group_windows.extend(((source_id, int(a), int(b)) for a, b in visual_support_source_ranges(support) if picture_display_capacity_us(int(b) - int(a), minimum_rate=BROLL_QUICK_RECOVERY_RATE_MIN if quick_recovery_slow_motion else BROLL_PLAYBACK_RATE_MIN) >= needed))
            source_domains = list(dict.fromkeys([*_free_source_ranges(source_id, visual_support_source_ranges(support), [*occupancy, *history]), *_free_source_ranges(source_id, visual_support_source_ranges(support), occupancy)]))
            demo_span = illustrated_span(examples, view_text, source_id, intro) if examples and (not retained) and (not approval) else None
            for start, end in source_domains:
                illustrated = bool(demo_span and start <= demo_span['start_us'] and (end >= demo_span['end_us']) and (demo_span['end_us'] - demo_span['start_us'] >= source_needed))
                if illustrated:
                    start, end = (demo_span['start_us'], demo_span['end_us'])
                if approval and (not _legacy_replay_for_recovery):
                    start = max(start, int(approval['source_start_us']))
                    end = min(end, int(approval['source_end_us']))
                if retained:
                    actual_start = int(retained['source_start_us'])
                    actual_end = int(retained['source_end_us'])
                    if not start <= actual_start < actual_end <= end:
                        continue
                    start = actual_start
                    if 'retained_catalog_source_end_us' in retained:
                        end = min(end, int(retained['retained_catalog_source_end_us']))
                selected_minimum_rate = BROLL_PLAYBACK_RATE_MIN
                selected_source_needed = source_needed
                if picture_display_capacity_us(end - start) < needed:
                    if not quick_recovery_slow_motion or picture_display_capacity_us(end - start, minimum_rate=BROLL_QUICK_RECOVERY_RATE_MIN) < needed:
                        continue
                    selected_minimum_rate = BROLL_QUICK_RECOVERY_RATE_MIN
                    selected_source_needed = picture_source_duration_bounds_us(needed, minimum_rate=BROLL_QUICK_RECOVERY_RATE_MIN)[0]
                selected_source_duration = selected_source_needed if anchor.get('deterministic_quick_cut') is True else max(selected_source_needed, min(needed, end - start))
                if examples and (not retained) and (not approval) and (not illustrated):
                    start = measured_start(examples, source_id, start, end, selected_source_duration)
                try:
                    from scripts.aheng_visual_repetition import merged_ranges
                except ImportError:
                    from aheng_visual_repetition import merged_ranges
                repeated_us = sum((b - a for a, b in merged_ranges(((max(start, int(row['source_start_us'])), min(start + selected_source_duration, int(row['source_end_us']))) for row in [*used_ranges, *future_preserved] if str(row.get('source_id', '')).replace('\\', '/').casefold() == source_id.replace('\\', '/').casefold()))))
                history_overlap_us = sum((b - a for a, b in merged_ranges(((max(start, int(row['source_start_us'])), min(start + selected_source_duration, int(row['source_end_us']))) for row in history if str(row.get('source_id', '')).replace('\\', '/').casefold() == source_id.replace('\\', '/').casefold()))))
                preference = preferences.index(source_id) if source_id in preferences else len(preferences)
                match, example = ((0, 0), None)
                if examples and (not retained):
                    match, example = example_match(examples, view_text, source_id, start, start + selected_source_duration)
                    if illustrated and match[0] >= 0:
                        match = (3, 0)
                rank = (-int(bool(approval)), preference, *(-v for v in match), *(-value for value in subject_rank), *(-value for value in context_rank), priority if food_context else 0, *(food_framing_rank(candidate) if food_context else ()), int(selected_minimum_rate < BROLL_PLAYBACK_RATE_MIN), repeated_us, repetition_counts[visual_repetition_key(candidate)], history_overlap_us, source_id.replace('\\', '/').casefold(), start, cid, str(support.get('visual_support_id', '')))
                own_window = next(((a, b) for a, b in _free_source_ranges(source_id, visual_support_source_ranges(support), occupancy) if a <= start and start + selected_source_duration <= b))
                if not history_overlap_us:
                    end = min(end, next((b for a, b in _free_source_ranges(source_id, [(start, end)], history) if a <= start < b)))
                group_choices.append((rank, {'source_id': source_id, 'example': example, 'illustrated': illustrated, 'menu_only': match == (1, 0), 'group_window_start_us': own_window[0], 'group_window_end_us': own_window[1], 'cross_slot_overlap_us': history_overlap_us, 'choice': (candidate, support, start, end, roles, selected_source_duration)}))
        if group_choices and (not retained):
            semantic_width = 4 + len(subject_rank) + len(context_rank) + 1
            best = min((rank[:semantic_width] for rank, _ in group_choices))
            group_choices = [(rank, row) for rank, row in group_choices if rank[:semantic_width] == best]
            group_windows = [(row['source_id'], row['group_window_start_us'], row['group_window_end_us']) for _, row in group_choices]
        eligible = group_choices if retained else remaining_group_choices(group_choices, group_windows=group_windows, history=history, slot=slot)
        if chronological and (not retained) and eligible:

            def reverses(item):
                candidate, _, start, _, _, used = item[1]['choice']
                src = candidate['source_id']
                before, after = (scheduled_sources.get(index - 1), scheduled_sources.get(index + 1))
                return bool(before and before[0] == src and (start < before[2]) or (after and after[0] == src and (start + used > after[1])))
            preferred = [item for item in eligible if not reverses(item)]
            if preferred:
                eligible = preferred
        if chronological and examples and eligible and (not retained) and (not food_context):
            overview = examples.get('overview', {})
            nearby = {overview[scheduled_sources[i][0]] for i in (index - 1, index + 1) if i in scheduled_sources and scheduled_sources[i][0] in overview}
            if nearby and all((item[1]['menu_only'] for item in eligible)):
                alternatives = [item for item in eligible if item[1]['source_id'] in overview and overview[item[1]['source_id']] not in nearby and ((item[1]['choice'][0].get('food_framing') or {}).get('clarity') == 'clear') and (_broll_content_priority(item[1]['choice'][0])[0] == 0)]
                if alternatives:
                    eligible = alternatives
        selected = min(eligible, key=lambda item: item[0], default=None)
        if selected is None:
            fail('cloud_cut_visual_gap', 'cloud_quick_match', slot, Path('REDACTED_39') / f'{slot}REDACTED_5', str(anchor.get('anchor_id', '')), 'REDACTED_51' if group_choices else 'REDACTED_52')
        detail_score = None
        if package_root and (not retained) and (not _legacy_replay_for_recovery) and (not previous_selection) and (_broll_content_priority(selected[1]['choice'][0])[0] == 0):
            try:
                from scripts import aheng_food_view
            except ImportError:
                import aheng_food_view
            selected, detail_score = aheng_food_view.choose([z for z in eligible if _broll_content_priority(z[1]['choice'][0])[0] == 0], package_root, food_views, candidate_face_visibility, ranked_food=food_context, duration_us=needed, taken=preferred_windows, following_us=anchors[index + 1]['timeline_end_us'] - anchors[index + 1]['timeline_start_us'] if index + 1 < len(anchors) and anchors[index + 1].get('deterministic_quick_cut') else 0, wide=bool(re.search('REDACTED_53', anchor_text)))
        chosen = selected[1]['choice']
        candidate, support, start, end, roles, selected_source_duration = chosen
        preferred_windows.append((candidate['source_id'], start, min(end, start + needed)))
        if chronological:
            scheduled_sources[index] = (candidate['source_id'], start, start + selected_source_duration)
        elif any((any(_cloud_relevance(anchor_text, view)) for view in support_views.values())):
            previous_context[str(anchor.get('event_id', ''))] = anchor_text
        repetition_counts[visual_repetition_key(candidate)] += 1
        cid, sid = (str(candidate['candidate_id']), str(support['visual_support_id']))
        key = cid + '/' + sid
        used_ids.add(cid)
        selected_source_end = int(retained['source_end_us']) if retained else start + selected_source_duration
        used_ranges.append({'source_id': candidate['source_id'], 'source_start_us': start, 'source_end_us': selected_source_end})
        evidence[key] = {'candidate_id': cid, 'support': {name: copy.deepcopy(value) for name, value in support.items() if name not in {'eligible_roles', 'allowed_roles'}}, 'source_ranges': [[start, end]]}
        refs.append({'evidence_id': key, 'event_ids': [str(anchor['event_id'])], 'source_ranges': [[start, end]], 'eligible_roles': sorted(roles), 'canonical_aroll': False, 'timeline_ranges': [[int(anchor['timeline_start_us']), int(anchor['timeline_end_us'])]], 'anchor_ids': [str(anchor['anchor_id'])]})
        region_key = json.dumps([slot, 'REDACTED_54', key, start, end], ensure_ascii=False)
        option_id = 'REDACTED_55' + hashlib.sha256(region_key.encode()).hexdigest()[:16]
        decisions[str(anchor['anchor_id'])] = {'selected_shots': [{'visual_option_id': option_id, 'source_start_us': start, 'composition': apply_food_crop({'scale': 1.0, 'transform_x': 0.0, 'transform_y': 0.0, 'subject': 'current_store_identity_or_environment' if _store_identity_current(candidate) else 'food_or_preparation_action' if _broll_content_priority(candidate)[0] == 0 else 'question_answer_or_real_reaction', 'face_policy': 'forbid' if forbid_person_visuals else 'allow'}, candidate)}], 'selection_reason': 'REDACTED_56', 'transition_intent': 'opening' if index == 0 else 'advance_detail'}
        seen_subjects.append((anchor.get('event_id'), anchor['timeline_end_us'], set(support_views[cid, sid].get('observed_subjects') or ())))
        if detail_score is not None:
            entry = decisions[str(anchor['anchor_id'])]
            shot = entry['selected_shots'][0]
            if candidate['source_id'] not in detail_sources and (not re.search('REDACTED_53', anchor_text)):
                original_scale = shot['composition']['scale']
                shot['composition'] = aheng_food_view.tighten(shot['composition'], candidate, detail_score)
                if shot['composition']['scale'] > original_scale:
                    detail_sources.add(candidate['source_id'])
            entry['selection_reason'] = 'REDACTED_57'
        if selected[1].get('illustrated'):
            decisions[str(anchor['anchor_id'])]['selection_reason'] += 'REDACTED_58' + examples['sha256'][:12]
        if examples and selected[1].get('example') is not None:
            sample = examples['examples'][selected[1]['example']]
            decisions[str(anchor['anchor_id'])]['selection_reason'] += 'REDACTED_59' + sample['source'] + ' ' + sample['title'] + ' ' + examples['sha256'][:12]
        if retained and retained.get('composition'):
            decisions[str(anchor['anchor_id'])]['selected_shots'][0]['composition'] = copy.deepcopy(retained['composition'])
    selected = {slot: {'schema_version': VISUAL_OPTIONS_SCHEMA_VERSION, 'slot': slot, 'visual_layout': SINGLE_TRACK, 'audio_duration_us': int(audio_program['duration_us']), 'editing_profile': 'deterministic_quick_cut_v1', 'visible_duration_contract': visible_shot_duration_contract(), 'semantic_time_anchors': anchors, 'audio_segments': [{key: row[key] for key in ('delivery_event_id', 'timeline_start_us', 'timeline_end_us', 'mode')} for row in audio_program['segments']], 'candidate_refs': refs, 'canonical_lower_track': []}, '__joint__': {'schema_version': VISUAL_OPTIONS_SCHEMA_VERSION, 'slots': [slot], 'visual_layout': SINGLE_TRACK, 'selection_mode': 'selected_cuts', 'editing_profile': 'deterministic_quick_cut_v1', 'unique_food_reuse_candidate_ids': sorted(shareable), 'candidate_catalog': {cid: candidates[cid] for cid in sorted(used_ids)}, 'evidence_catalog': evidence, 'predecessor_visual_reservations': reservations}}
    if examples and examples.get('framing'):
        from scripts.aheng_visible_arrangement import arrange_deterministic_quick_cut, ArrangementInfeasible, ArrangementUnresolved
        try:
            fitted = arrange_deterministic_quick_cut([slot], selected, {slot: decisions}, visual_candidate_pool([slot], selected))[slot]
        except (ArrangementInfeasible, ArrangementUnresolved):
            fitted = []
        owners = Counter((aid for row in fitted for aid in row['semantic_anchor_ids']))
        for row in fitted:
            if len(row['semantic_anchor_ids']) != 1:
                continue
            aid = row['semantic_anchor_ids'][0]
            candidate = candidates[row['visual_candidate_id']]
            if owners[aid] != 1 or candidate_face_visibility(candidate) != 'not_visible_in_observation' or re.search('REDACTED_53', row.get('semantic_text', '')):
                continue
            entry = decisions[aid]
            shot = entry['selected_shots'][0]
            crop = demonstrated_crop(examples, candidate, row['source_start_us'], row['source_end_us'], shot['composition'])
            if crop:
                shot['composition'] = crop
                entry['selection_reason'] += 'REDACTED_60' + examples['sha256'][:12]
    return (selected, {**({'REDACTED_61': True} if _legacy_replay_for_recovery else {}), 'slot_visual_decisions': {slot: decisions}, 'slot_selection_summaries': {slot: 'REDACTED_62'}, 'slot_packaging': {slot: copy.deepcopy(packaging)}})

def compile_visual_candidate_catalog(package_root: Path, slots: list[str], materials: dict[str, Any], stories: dict[str, dict[str, Any]], copies: dict[str, dict[str, Any]], audio_programs: dict[str, dict[str, Any]], allocation: dict[str, Any], *, visual_layout: str=DUAL_TRACK, visual_revisions: dict[str, dict[str, Any]] | None=None) -> dict[str, dict[str, Any]]:
    visual_layout = resolve_visual_layout(visual_layout, default=DUAL_TRACK)
    candidates: dict[str, dict[str, Any]] = {}
    try:
        from scripts.content_package_gate import current_operation_for_package
        from scripts.visual_selection_policy import visual_contract_for_operation
    except ImportError:
        from content_package_gate import current_operation_for_package
        from visual_selection_policy import visual_contract_for_operation
    current_operation = current_operation_for_package(package_root)
    required_reference_images = set(visual_contract_for_operation(current_operation).get('required_reference_images', []))
    generated_operation_id: str | None = None
    try:
        from scripts.material_result_contract import reference_image_visual_candidates
    except ImportError:
        from material_result_contract import reference_image_visual_candidates
    for row in [*observed_visual_candidates(materials), *reference_image_visual_candidates(materials)]:
        if not isinstance(row, dict) or row.get('usability') == 'reject' or (not _privacy_complete(row)):
            continue
        candidate = copy.deepcopy(row)
        reference = candidate.get('reference_image')
        if isinstance(reference, dict):
            identities = {str(reference.get('reference_id', '')), str(reference.get('relative_path', '')), Path(str(reference.get('relative_path', ''))).name}
            if not required_reference_images.intersection(identities):
                continue
        approval = candidate.get('generated_visual_approval')
        if approval:
            if approval['slot'] not in slots:
                continue
            if generated_operation_id is None:
                try:
                    from scripts.content_package_gate import current_operation_for_package
                except ImportError:
                    from content_package_gate import current_operation_for_package
                generated_operation_id = str(current_operation_for_package(package_root).get('operation_id', ''))
            if generated_operation_id != approval['operation_id']:
                continue
            validate_generated_visual_approval(package_root, approval)
        candidates[str(candidate['candidate_id'])] = candidate
    matched_reference_images = {identity for candidate in candidates.values() for identity in (str(candidate.get('reference_image', {}).get('reference_id', '')), str(candidate.get('reference_image', {}).get('relative_path', '')), Path(str(candidate.get('reference_image', {}).get('relative_path', ''))).name) if candidate.get('reference_image') and identity in required_reference_images}
    missing_reference_images = required_reference_images - matched_reference_images
    if missing_reference_images:
        raise VisualSelectionGap(slots[0] if slots else '', [], 'REDACTED_63' + 'REDACTED_64'.join(sorted(missing_reference_images)))
    character_operation: dict[str, Any] = {}
    character_gender_by_slot: dict[str, str] = {}
    if visual_layout == SINGLE_TRACK:
        try:
            from scripts.content_package_gate import current_operation_for_package
        except ImportError:
            from content_package_gate import current_operation_for_package
        character_operation = current_operation_for_package(package_root)
        character_gender_by_slot = separate_character_genders(character_operation, slots)
        character_gender_by_slot.update(_requested_character_genders_from_direction(stories, slots))
    normal_slots = [slot for slot in slots if slot not in (visual_revisions or {})]
    lower_result = _allocate_lower_track(package_root, normal_slots, audio_programs, allocation, candidates=candidates, privacy_complete_candidate_ids=set(candidates), synchronous_only=visual_layout == SINGLE_TRACK) if normal_slots else {'slots': {}, 'selected_supports': {}}
    lower = lower_result['slots']
    lower.update({slot: copy.deepcopy(revision['canonical_lower_track']) for slot, revision in (visual_revisions or {}).items()})
    for slot, rows in lower.items():
        for row in rows:
            row.update(slot=slot, role='speaker_anchor')
    shareable = unique_food_reuse_candidates(candidates)
    reservations = copy.deepcopy(allocation.get('predecessor_visual_reservations', []))
    for revision_slot, revision in (visual_revisions or {}).items():
        for row in retained_visual_spans(revision):
            if row['role'] != 'speaker_anchor':
                candidate = candidates.get(row['visual_candidate_id'])
                if candidate is None:
                    raise ValueError('REDACTED_65')
                reservations.append({**row, 'slot': revision_slot, 'source_id': candidate['source_id']})
    lower_uses = [row for slot in slots for row in lower[slot]]
    minimum = MULTI_DISH_FAST_CUT_MIN_US
    evidence: dict[str, dict[str, Any]] = {}
    artifacts: dict[str, dict[str, Any]] = {}
    for slot in slots:
        lower_ids = {str(row['visual_candidate_id']) for row in lower[slot]}
        lower_supports = {str(row['visual_support_id']) for row in lower[slot]}
        proof_occupancy = [use for use in [*lower_uses, *reservations] if use.get('slot') != slot and (not cross_slot_aroll_reuse_allowed({'slot': slot, 'role': 'proof'}, use))]
        by_event = _supports_by_event(allocation, slot)
        refs: dict[str, dict[str, Any]] = {}
        for event_id, supports in by_event.items():
            for support in supports:
                cid, sid = (str(support['visual_candidate_id']), str(support['visual_support_id']))
                candidate = candidates.get(cid)
                if candidate is None or not generated_visual_for_slot(candidate, slot):
                    continue
                carrier_parts = [row for row in lower[slot] if row['visual_candidate_id'] == cid and row['visual_support_id'] == sid]
                same_event_carrier_evidence = support.get('purpose') == 'original_event_carrier_evidence'
                if not carrier_parts and same_event_carrier_evidence:
                    carrier_parts = [row for row in lower[slot] if str(row.get('source_id', '')).replace('\\', '/').casefold() == str(support.get('source_id', '')).replace('\\', '/').casefold() and event_id in row.get('audio_event_ids', []) and (row.get('carrier_kind') == 'original_event_carrier')]
                canonical = bool(carrier_parts)
                if not canonical and (cid in lower_ids or sid in lower_supports) and ('proof' not in candidate.get('allowed_roles', [])):
                    continue
                roles = set(support.get('eligible_roles', [])) & set(candidate.get('allowed_roles', []))
                if canonical and (not set(candidate.get('allowed_roles', [])).intersection({'speaker_base', 'aroll'})):
                    continue
                if not canonical and (not roles.intersection({'proof', 'aroll'})):
                    continue
                if not canonical and (not independent_visual_allowed(candidate)):
                    continue
                if canonical:
                    try:
                        from scripts.jianying.plan_builder import _probe_media_stream_bounds_us
                    except ImportError:
                        from jianying.plan_builder import _probe_media_stream_bounds_us
                    ranges = _canonical_visible_source_ranges(support, carrier_parts, [*lower_uses, *reservations], stream_bounds=_probe_media_stream_bounds_us(package_root / str(candidate['source_id']), require_audio=False))
                else:
                    ranges = _free_source_ranges(str(candidate['source_id']), visual_support_source_ranges(support), [use for use in proof_occupancy if not cross_slot_aroll_reuse_allowed({'slot': slot, 'visual_candidate_id': cid}, use, shareable)])
                    ranges = [(a, b) for a, b in ranges if b - a >= minimum]
                if not ranges:
                    continue
                key = cid + '/' + sid
                evidence.setdefault(key, {'candidate_id': cid, 'support': {name: copy.deepcopy(value) for name, value in support.items() if name not in {'eligible_roles', 'allowed_roles'}}, 'source_ranges': [list(pair) for pair in ranges]})
                ref = refs.setdefault(key, {'evidence_id': key, 'event_ids': [], 'eligible_roles': [], 'canonical_aroll': canonical})
                if same_event_carrier_evidence:
                    ref['canonical_source_id'] = str(support.get('source_id', ''))
                    ref['canonical_event_ids'] = list(dict.fromkeys([*ref.get('canonical_event_ids', []), event_id]))
                ref['source_ranges'] = [list(pair) for pair in _merge_ranges([*(tuple(pair) for pair in ref.get('source_ranges', [])), *ranges])]
                if event_id not in ref['event_ids']:
                    ref['event_ids'].append(event_id)
                ref['eligible_roles'] = sorted(set(ref['eligible_roles']) | roles)
        package_event_ids = list(dict.fromkeys((str(row.get('delivery_event_id', '')) for row in audio_programs[slot].get('segments', []) if isinstance(row, dict) and str(row.get('delivery_event_id', '')) and (row.get('mode') != 'silent'))))
        for cid, candidate in candidates.items() if package_event_ids else []:
            if not generated_visual_for_slot(candidate, slot):
                continue
            if not independent_visual_allowed(candidate):
                continue
            if cid in lower_ids and 'proof' not in candidate.get('allowed_roles', []):
                continue
            roles = set(candidate.get('allowed_roles', [])) & {'proof', 'aroll'}
            if not roles:
                continue
            for raw_support in candidate.get('evidence_support', []):
                if not isinstance(raw_support, dict) or str(raw_support.get('level', '')) != 'direct' or (not str(raw_support.get('support_id', ''))) or (not visual_support_source_ranges(raw_support)):
                    continue
                sid = str(raw_support['support_id'])
                if sid in lower_supports and 'proof' not in candidate.get('allowed_roles', []):
                    continue
                ranges = _free_source_ranges(str(candidate['source_id']), visual_support_source_ranges(raw_support), [use for use in proof_occupancy if not cross_slot_aroll_reuse_allowed({'slot': slot, 'visual_candidate_id': cid}, use, shareable)])
                ranges = [(a, b) for a, b in ranges if b - a >= minimum]
                if not ranges:
                    continue
                support = {**copy.deepcopy(raw_support), 'visual_candidate_id': cid, 'visual_support_id': sid, 'source_id': str(candidate.get('source_id', ''))}
                key = cid + '/' + sid
                if cid in lower_ids or sid in lower_supports:
                    key += '/independent'
                    roles = {'proof'}
                evidence.setdefault(key, {'candidate_id': cid, 'support': support, 'source_ranges': [list(pair) for pair in ranges]})
                ref = refs.setdefault(key, {'evidence_id': key, 'event_ids': [], 'eligible_roles': [], 'canonical_aroll': False})
                ref['source_ranges'] = [list(pair) for pair in _merge_ranges([*(tuple(pair) for pair in ref.get('source_ranges', [])), *ranges])]
                ref['event_ids'] = list(dict.fromkeys([*ref['event_ids'], *package_event_ids]))
                ref['eligible_roles'] = sorted(set(ref['eligible_roles']) | roles)
        tts_event_ids = list(dict.fromkeys((str(row.get('delivery_event_id', '')) for row in audio_programs[slot].get('segments', []) if isinstance(row, dict) and row.get('mode') == 'tts' and str(row.get('delivery_event_id', '')))))
        if slot in character_gender_by_slot and tts_event_ids:
            character_occupancy = [*proof_occupancy, *lower[slot]]
            for cid, candidate in candidates.items():
                if candidate.get('generated_visual_approval') or not generated_visual_for_slot(candidate, slot) or (not character_speaker_candidate_allowed(character_operation, slots, slot, candidate, requested_gender=character_gender_by_slot.get(slot))):
                    continue
                for raw_support in candidate.get('evidence_support', []):
                    if not isinstance(raw_support, dict) or str(raw_support.get('level', '')) != 'direct' or (not str(raw_support.get('support_id', ''))) or (not visual_support_source_ranges(raw_support)):
                        continue
                    sid = str(raw_support['support_id'])
                    ranges = _free_source_ranges(str(candidate['source_id']), visual_support_source_ranges(raw_support), character_occupancy)
                    ranges = [(a, b) for a, b in ranges if b - a >= minimum]
                    if not ranges:
                        continue
                    support = {**copy.deepcopy(raw_support), 'visual_candidate_id': cid, 'visual_support_id': sid, 'source_id': str(candidate.get('source_id', '')), 'character_speaker_carrier': True}
                    key = cid + '/' + sid + '/character'
                    evidence.setdefault(key, {'candidate_id': cid, 'support': support, 'source_ranges': [list(pair) for pair in ranges]})
                    ref = refs.setdefault(key, {'evidence_id': key, 'event_ids': [], 'eligible_roles': [], 'canonical_aroll': False})
                    ref['source_ranges'] = [list(pair) for pair in _merge_ranges([*(tuple(pair) for pair in ref.get('source_ranges', [])), *ranges])]
                    ref['event_ids'] = list(dict.fromkeys([*ref['event_ids'], *tts_event_ids]))
                    ref['eligible_roles'] = ['speaker_base']
        anchors = copy.deepcopy(audio_programs[slot].get('semantic_time_anchors', []))
        revision = (visual_revisions or {}).get(slot)
        if revision:
            anchors = _group_multi_dish_anchors(anchors, copies.get(slot, {}), slot) if revision.get('full_visual_reedit') else _project_visual_windows(copy.deepcopy(revision['editable_anchors']), anchors)
        else:
            anchors = _group_multi_dish_anchors(anchors, copies.get(slot, {}), slot)
        if revision and slot in character_gender_by_slot and tts_event_ids:
            tts_segments = [row for row in audio_programs[slot].get('segments', []) if isinstance(row, dict) and row.get('mode') == 'tts']
            for anchor in anchors:
                if any((str(segment.get('delivery_event_id', '')) == str(anchor.get('event_id', '')) and int(segment.get('timeline_start_us', 0)) < int(anchor.get('timeline_end_us', 0)) and (int(segment.get('timeline_end_us', 0)) > int(anchor.get('timeline_start_us', 0))) for segment in tts_segments)):
                    anchor['character_carrier_fallback'] = True
        for anchor in anchors:
            requirement = revision_anchor_food_requirement(anchor)
            if requirement:
                anchor['multi_dish_broll_requirement'] = requirement
        required_image_candidates = sorted((candidate_id for candidate_id, candidate in candidates.items() if candidate.get('reference_image')))
        for image_index, candidate_id in enumerate(required_image_candidates):
            if not anchors:
                raise VisualSelectionGap(slot, [], 'REDACTED_66')
            anchor_index = min(len(anchors) - 1, max(0, round((image_index + 1) * len(anchors) / (len(required_image_candidates) + 1)) - 1))
            anchor = anchors[anchor_index]
            required = anchor.setdefault('required_visual_candidate_ids', [])
            if candidate_id not in required:
                required.append(candidate_id)
            for ref in refs.values():
                if evidence[ref['evidence_id']]['candidate_id'] != candidate_id:
                    continue
                ref['anchor_ids'] = [str(anchor['anchor_id'])]
                ref['event_ids'] = [str(anchor.get('event_id', ''))]
                ref['timeline_ranges'] = [[int(anchor['timeline_start_us']), int(anchor['timeline_end_us'])]]
        segments = [{key: row[key] for key in ('delivery_event_id', 'timeline_start_us', 'timeline_end_us', 'mode')} for row in audio_programs[slot]['segments']]
        for ref in refs.values():
            if ref['canonical_aroll']:
                item = evidence[ref['evidence_id']]
                ref['timeline_ranges'] = [list(pair) for pair in _canonical_timeline_ranges(lower[slot], item['candidate_id'], item['support']['visual_support_id'], ref['source_ranges'], source_id=str(ref.get('canonical_source_id', '')), event_ids=list(ref.get('canonical_event_ids', [])))]
            else:
                ref['timeline_ranges'] = [list(pair) for pair in _merge_ranges([(int(row['timeline_start_us']), int(row['timeline_end_us'])) for row in segments if row['delivery_event_id'] in ref['event_ids']])]
            ref['anchor_ids'] = [str(anchor['anchor_id']) for anchor in anchors if any((int(anchor['timeline_start_us']) < b and int(anchor['timeline_end_us']) > a for a, b in ref['timeline_ranges']))]
            candidate = candidates[evidence[ref['evidence_id']]['candidate_id']]
            approval = candidate.get('generated_visual_approval')
            if approval:
                if approval.get('usage') == 'user_authorized_reference_montage':
                    target = normalized_visual_text(approval['target_text'])
                    complete_anchor_text = normalized_visual_text(''.join((str(anchor.get('text', '')) for anchor in anchors)))
                    if not anchors or target != complete_anchor_text:
                        raise VisualSelectionGap(slot, [], 'REDACTED_67')
                    ref['anchor_ids'] = [str(anchor['anchor_id']) for anchor in anchors]
                    ref['timeline_ranges'] = [[int(anchors[0]['timeline_start_us']), int(anchors[-1]['timeline_end_us'])]]
                    for anchor in anchors:
                        required = anchor.setdefault('required_visual_candidate_ids', [])
                        if candidate['candidate_id'] not in required:
                            required.append(candidate['candidate_id'])
                else:
                    matching = [anchor for anchor in anchors if normalized_visual_text(approval['target_text']) in normalized_visual_text(str(anchor.get('text', '')))]
                    if len(matching) != 1:
                        raise VisualSelectionGap(slot, [], 'REDACTED_68')
                    anchor = matching[0]
                    ref['anchor_ids'] = [anchor['anchor_id']]
                    ref['timeline_ranges'] = [[anchor['timeline_start_us'], anchor['timeline_end_us']]]
                    required = anchor.setdefault('required_visual_candidate_ids', [])
                    if candidate['candidate_id'] not in required:
                        required.append(candidate['candidate_id'])
        artifacts[slot] = {**({'media_reuse_permission': copy.deepcopy(stories[slot]['media_reuse_permission'])} if media_reuse_allowed(stories[slot], slot) else {}), 'schema_version': VISUAL_OPTIONS_SCHEMA_VERSION, 'slot': slot, 'visual_layout': visual_layout, 'audio_duration_us': int(audio_programs[slot]['duration_us']), 'visible_duration_contract': visible_shot_duration_contract(), 'semantic_time_anchors': anchors, 'audio_segments': segments, 'candidate_refs': list(refs.values()), 'canonical_lower_track': lower[slot]}
        if revision:
            artifacts[slot]['visual_revision'] = copy.deepcopy(revision)
    used_ids = {row['candidate_id'] for row in evidence.values()}
    used_ids.update((row['visual_candidate_id'] for revision in (visual_revisions or {}).values() for row in retained_visual_spans(revision)))
    artifacts['__joint__'] = {'schema_version': VISUAL_OPTIONS_SCHEMA_VERSION, 'slots': slots, 'visual_layout': visual_layout, 'selection_mode': 'candidates_then_selected_cuts', 'unique_food_reuse_candidate_ids': sorted(shareable), 'candidate_catalog': {cid: copy.deepcopy(candidates[cid]) for cid in sorted(used_ids)}, 'evidence_catalog': evidence, 'predecessor_visual_reservations': copy.deepcopy(reservations), 'predecessor_visual_history': copy.deepcopy(allocation.get('predecessor_visual_history', []))}
    return artifacts

def _cloud_visual_anchor_ranges(anchors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    maximum = int(visible_shot_duration_contract()['target_max_us'])
    result: list[dict[str, Any]] = []
    for anchor in anchors:
        start = int(anchor['timeline_start_us'])
        end = int(anchor['timeline_end_us'])
        duration = end - start
        part_count = max(1, (duration + maximum - 1) // maximum)
        if part_count == 1 or anchor.get('multi_dish_broll_requirement'):
            result.append(anchor)
            continue
        text = str(anchor.get('text', ''))
        source_anchor_ids = list(dict.fromkeys(anchor.get('source_anchor_ids', [str(anchor.get('anchor_id', ''))])))
        for index in range(part_count):
            left = start + duration * index // part_count
            right = start + duration * (index + 1) // part_count
            part = copy.deepcopy(anchor)
            part['anchor_id'] = f"{anchor['anchor_id']}REDACTED_69{index + 1:02d}"
            part['text'] = text
            part['timeline_start_us'] = left
            part['timeline_end_us'] = right
            part['spoken_start_us'] = max(left, int(anchor.get('spoken_start_us', left)))
            part['spoken_end_us'] = min(right, int(anchor.get('spoken_end_us', right)))
            part['spoken_ranges'] = [copy.deepcopy(row) for row in anchor.get('spoken_ranges', []) if isinstance(row, dict) and int(row.get('timeline_start_us', -1)) < right and (int(row.get('timeline_end_us', -1)) > left)]
            part['timing_source'] = 'long_visual_anchor_split'
            part['source_anchor_ids'] = source_anchor_ids
            result.append(part)
    return result

def _group_multi_dish_anchors(anchors: list[dict[str, Any]], copy_document: dict[str, Any], slot: str) -> list[dict[str, Any]]:
    beat_text = {str(beat.get('event_id', '')): str(beat.get('text', '')) for beat in copy_document.get('beats', []) if isinstance(beat, dict) and beat.get('event_id')}
    grouped: list[dict[str, Any]] = []
    consumed_events: set[str] = set()
    anchors_by_event: dict[str, list[dict[str, Any]]] = {}
    for anchor in anchors:
        anchors_by_event.setdefault(str(anchor.get('event_id', '')), []).append(anchor)
    for anchor in anchors:
        event_id = str(anchor.get('event_id', ''))
        if event_id in consumed_events:
            continue
        event_anchors = anchors_by_event[event_id]
        consumed_events.add(event_id)
        text = beat_text.get(event_id, '')
        sentence_groups: list[tuple[int, int, str, dict[str, Any]]] = []
        for match in re.finditer('REDACTED_70', text):
            sentence = match.group(0)
            requirement = food_list_visual_context(sentence)
            if requirement:
                food_spans = [(start, end) for _name, start, end in multi_dish_food_spans(sentence)]
                left = min((start for start, _ in food_spans))
                right = max((end for _, end in food_spans))
                sentence_groups.append((match.start() + left, match.start() + right, sentence[left:right], requirement))
        if not sentence_groups:
            grouped.extend(event_anchors)
            continue
        positioned: list[tuple[dict[str, Any], int, int]] = []
        cursor = 0
        for row in event_anchors:
            anchor_text = str(row.get('text', ''))
            start = text.find(anchor_text, cursor)
            if start < 0:
                start = cursor
            end = start + len(anchor_text)
            cursor = end
            positioned.append((row, start, end))
        membership: dict[str, tuple[int, str, dict[str, Any]]] = {}
        for group_index, (left, right, sentence, requirement) in enumerate(sentence_groups, 1):
            for row, start, end in positioned:
                if start < right and end > left:
                    membership[str(row.get('anchor_id', ''))] = (group_index, sentence, requirement)
        emitted_groups: set[int] = set()
        for row, _start, _end in positioned:
            member = membership.get(str(row.get('anchor_id', '')))
            if member is None:
                grouped.append(row)
                continue
            group_index, sentence, requirement = member
            if group_index in emitted_groups:
                continue
            emitted_groups.add(group_index)
            member_rows = [candidate for candidate, __start, __end in positioned if membership.get(str(candidate.get('anchor_id', '')), (None,))[0] == group_index]
            combined_ranges = [copy.deepcopy(item) for candidate in member_rows for item in candidate.get('spoken_ranges', []) if isinstance(item, dict)]
            grouped.append({'anchor_id': f'{slot}-{event_id}REDACTED_71{group_index:02d}', 'event_id': event_id, 'voice_mode': str(member_rows[0].get('voice_mode', '')), 'caption_unit_index': int(member_rows[0].get('caption_unit_index', 0)), 'text': ''.join((str(candidate.get('text', '')) for candidate in member_rows)), 'timeline_start_us': min((int(candidate['timeline_start_us']) for candidate in member_rows)), 'timeline_end_us': max((int(candidate['timeline_end_us']) for candidate in member_rows)), 'spoken_start_us': min((int(candidate.get('spoken_start_us', candidate['timeline_start_us'])) for candidate in member_rows)), 'spoken_end_us': max((int(candidate.get('spoken_end_us', candidate['timeline_end_us'])) for candidate in member_rows)), 'spoken_ranges': combined_ranges, 'timing_source': 'multi_dish_spoken_sentence_group', 'source_anchor_ids': [str(candidate.get('anchor_id', '')) for candidate in member_rows], 'multi_dish_broll_requirement': requirement})
    ordered = sorted(grouped, key=lambda row: (int(row['timeline_start_us']), str(row['anchor_id'])))
    visual_units: list[dict[str, Any]] = []
    for row in ordered:
        previous = visual_units[-1] if visual_units else None
        previous_voice_modes = {str(value) for value in (previous.get('voice_modes', [previous.get('voice_mode')]) if previous else []) if str(value)}
        row_voice_modes = {str(value) for value in row.get('voice_modes', [row.get('voice_mode')]) if str(value)}
        row_duration = int(row['timeline_end_us']) - int(row['timeline_start_us'])
        previous_duration = int(previous['timeline_end_us']) - int(previous['timeline_start_us']) if previous else 0
        can_merge = bool(previous and (not previous.get('multi_dish_broll_requirement')) and (not row.get('multi_dish_broll_requirement')) and (previous_voice_modes == row_voice_modes) and ('silent' not in row_voice_modes) and (not (previous_duration >= 1200000 and re.search('REDACTED_72', str(previous.get('text', ''))))) and (not (previous_duration >= 1200000 and re.match('REDACTED_73', str(row.get('text', ''))))) and (not (re.search('REDACTED_72', str(previous.get('text', ''))) and re.search('REDACTED_74', str(row.get('text', ''))) and (len(re.sub('REDACTED_37', '', str(row.get('text', '')))) <= 7))) and (not visual_content_groups(str(previous.get('text', ''))) or not visual_content_groups(str(row.get('text', ''))) or visual_content_groups(str(previous.get('text', ''))) == visual_content_groups(str(row.get('text', '')))) and (previous_duration < 1200000 or row_duration < 1200000 or previous.get('event_id') == row.get('event_id')) and (int(row['timeline_end_us']) - int(previous['timeline_start_us']) <= 2500000 or previous_duration < 1000000 or row_duration < 1000000))
        if not can_merge:
            visual_units.append(copy.deepcopy(row))
            continue
        source_anchor_ids = list(dict.fromkeys([*previous.get('source_anchor_ids', [str(previous.get('anchor_id', ''))]), *row.get('source_anchor_ids', [str(row.get('anchor_id', ''))])]))
        voice_modes = list(dict.fromkeys((value for item in (previous, row) for value in (item.get('voice_modes') if isinstance(item.get('voice_modes'), list) else [item.get('voice_mode')]) if str(value))))
        previous.update({'anchor_id': f"{slot}-{previous.get('event_id', '')}REDACTED_75" + hashlib.sha256(json.dumps(source_anchor_ids, ensure_ascii=False).encode('utf-8')).hexdigest()[:8], 'text': str(previous.get('text', '')) + str(row.get('text', '')), 'timeline_end_us': int(row['timeline_end_us']), 'spoken_end_us': int(row.get('spoken_end_us', row['timeline_end_us'])), 'spoken_ranges': [*copy.deepcopy(previous.get('spoken_ranges', [])), *copy.deepcopy(row.get('spoken_ranges', []))], 'source_anchor_ids': source_anchor_ids, 'voice_modes': voice_modes, 'voice_mode': voice_modes[0] if len(voice_modes) == 1 else 'mixed', 'timing_source': 'adjacent_short_phrase_visual_unit'})
    return _project_visual_windows(visual_units, anchors)

def visual_option_region_id(slot, canonical, evidence_id, start, end):
    region_key = json.dumps([slot, 'REDACTED_20' if canonical else 'REDACTED_54', evidence_id, start, end], ensure_ascii=False)
    return 'REDACTED_55' + hashlib.sha256(region_key.encode()).hexdigest()[:16]

def visual_candidate_pool(slots: list[str], artifacts: dict[str, dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    try:
        from scripts.aheng_interval_binding import _subtract
    except ImportError:
        from aheng_interval_binding import _subtract
    joint = artifacts['__joint__']
    pools: dict[str, list[dict[str, Any]]] = {}
    for slot in slots:
        rows = []
        anchors_by_id = {str(anchor.get('anchor_id', '')): anchor for anchor in artifacts[slot].get('semantic_time_anchors', []) if isinstance(anchor, dict) and str(anchor.get('anchor_id', ''))}
        original_carrier_candidate_ids = {str(lower.get('visual_candidate_id', '')) for lower in artifacts[slot].get('canonical_lower_track', []) if lower.get('carrier_kind') == 'original_event_carrier' and lower.get('visual_candidate_id')}
        for ref in artifacts[slot]['candidate_refs']:
            evidence = joint['evidence_catalog'][ref['evidence_id']]
            candidate = joint['candidate_catalog'][evidence['candidate_id']]
            support = evidence['support']
            canonical = ref['canonical_aroll']
            picture = str(support.get('visible_evidence', ''))
            local_candidate = candidate
            if picture and picture != str(candidate.get('visual_statement', '')):
                local_candidate = {**candidate, 'visual_statement': picture, 'proof_tags': [], 'semantic_group': '', 'content_focus': 'unknown', 'classifier_content_class': '', 'observed_subjects': [], 'observed_actions': [], 'observed_scenes': [], 'evidence_support': [support]}
            priority, content_class = _broll_content_priority(local_candidate)
            if candidate.get('generated_visual_approval', {}).get('usage') == 'user_authorized_reference_montage' and candidate.get('content_focus') == 'food_or_preparation_action':
                priority, content_class = (2, 'food_or_dish_action')
            source_key = str(candidate['source_id']).replace('\\', '/').casefold()
            excluded_ranges = [] if canonical and evidence['candidate_id'] in original_carrier_candidate_ids else [row['source_range_us'] for row in artifacts[slot].get('rejected_visual_source_ranges', []) if str(row['source_id']).replace('\\', '/').casefold() == source_key]
            ranges = [part for left, right in ref.get('source_ranges', evidence['source_ranges']) for part in _subtract(left, right, excluded_ranges)]
            by_range = {}
            for aid in ref['anchor_ids']:
                anchor = anchors_by_id.get(aid, {})
                local_exclusions = [item['source_range_us'] for item in anchor.get('rejected_visible_source_ranges', []) if str(item.get('source_id', '')).replace('\\', '/').casefold() == source_key]
                for left, right in ranges:
                    local_ranges = _subtract(left, right, local_exclusions)
                    if anchor.get('preserved_visible_source_ranges'):
                        locked = [item['source_range_us'] for item in anchor['preserved_visible_source_ranges'] if str(item.get('source_id', '')).replace('\\', '/').casefold() == source_key and item.get('visual_candidate_id') == evidence['candidate_id']]
                        local_ranges = [(max(a, x), min(b, y)) for a, b in local_ranges for x, y in locked if max(a, x) < min(b, y)]
                    for part in local_ranges:
                        by_range.setdefault(tuple(part), []).append(aid)
            for (start, end), available_anchor_ids in by_range.items():
                if not canonical and picture_display_capacity_us(end - start) < MULTI_DISH_FAST_CUT_MIN_US:
                    continue
                anchor_ids = list(available_anchor_ids)
                projected_ranges = []
                if not canonical:
                    anchor_ids = [aid for aid in anchor_ids if aid in anchors_by_id and max(picture_display_capacity_us(end - start, minimum_rate=BROLL_QUICK_RECOVERY_RATE_MIN if anchors_by_id[aid].get('REDACTED_49') is True else BROLL_PLAYBACK_RATE_MIN), preserved_playback_capacity_us(anchors_by_id[aid], source_key, evidence['candidate_id'], start, end)) >= (int(anchors_by_id[aid]['timeline_end_us']) - int(anchors_by_id[aid]['timeline_start_us']) if anchors_by_id[aid].get('REDACTED_49') is True else visual_anchor_minimum_us(anchors_by_id[aid]))]
                    if not anchor_ids:
                        continue
                if canonical:
                    projected_ranges = _canonical_timeline_ranges(artifacts[slot].get('canonical_lower_track', []), evidence['candidate_id'], support['visual_support_id'], [(start, end)], source_id=str(ref.get('canonical_source_id', '')), event_ids=list(ref.get('canonical_event_ids', [])))
                    continuous_ranges = _canonical_timeline_ranges(artifacts[slot].get('canonical_lower_track', []), evidence['candidate_id'], support['visual_support_id'], ranges, source_id=str(ref.get('canonical_source_id', '')), event_ids=list(ref.get('canonical_event_ids', [])))
                    eligible_anchor_ids: list[str] = []
                    for anchor_id in anchor_ids:
                        anchor = anchors_by_id.get(str(anchor_id))
                        if not anchor:
                            continue
                        required_visible_us = int(visible_shot_duration_contract()['hard_min_us'])
                        anchor_start = int(anchor['timeline_start_us'])
                        anchor_end = int(anchor['timeline_end_us'])
                        if any((right - left >= required_visible_us and min(anchor_end, right) > max(anchor_start, left) and any((min(right, b) > max(left, a) for a, b in projected_ranges)) for left, right in continuous_ranges)):
                            eligible_anchor_ids.append(str(anchor_id))
                    anchor_ids = eligible_anchor_ids
                    if not anchor_ids:
                        continue
                rows.append({'visual_option_id': visual_option_region_id(slot, canonical, ref['evidence_id'], start, end), 'evidence_id': ref['evidence_id'], 'visual_candidate_id': evidence['candidate_id'], 'visual_support_id': str(support['visual_support_id']), 'source_id': str(candidate['source_id']), 'source_start_us': start, 'source_end_us': end, 'evidence_source_start_us': start, 'evidence_source_end_us': end, 'visible_evidence': str(support.get('visible_evidence', candidate.get('visual_statement', ''))), 'proof_tags': local_candidate.get('proof_tags', []), 'visual_purpose': 'proof' if candidate.get('generated_visual_approval') else 'speaker' if canonical or 'speaker_base' in ref['eligible_roles'] else 'fact_proof' if 'proof' in ref['eligible_roles'] else 'establishing', 'character_speaker_carrier': support.get('character_speaker_carrier') is True, 'source_slice_basis': 'REDACTED_76' if canonical else 'REDACTED_77', **({'visible_timeline_ranges_us': [list(pair) for pair in projected_ranges]} if canonical else {}), **({'canonical_playback_source_id': str(ref.get('canonical_source_id', '')), 'canonical_playback_event_ids': list(ref.get('canonical_event_ids', []))} if canonical and ref.get('canonical_source_id') else {}), 'semantic_anchor_ids': anchor_ids, 'broll_content_priority': priority, 'broll_content_class': content_class, 'food_framing': copy.deepcopy(candidate.get('food_framing')), 'source_dimensions': copy.deepcopy(candidate.get('source_dimensions')), 'visual_repetition_key': list(visual_repetition_key(candidate)), 'classifier_content_class': local_candidate.get('classifier_content_class', ''), 'store_identity_status': 'current' if _store_identity_current(candidate) else 'not_store_identity'})
        rejected = set(artifacts[slot].get('rejected_visual_option_ids', []))
        original_anchor_ids_by_candidate: dict[str, set[str]] = {}
        original_events = {str(row.get('event_id', '')): str(row.get('anchor_id', '')) for row in artifacts[slot].get('semantic_time_anchors', []) if row.get('voice_mode') == 'original' and row.get('anchor_id')}
        for lower in artifacts[slot].get('canonical_lower_track', []):
            if lower.get('carrier_kind') != 'original_event_carrier':
                continue
            candidate_id = str(lower.get('visual_candidate_id', ''))
            for event_id in lower.get('audio_event_ids', []):
                anchor_id = original_events.get(str(event_id), '')
                if candidate_id and anchor_id:
                    original_anchor_ids_by_candidate.setdefault(candidate_id, set()).add(anchor_id)
        joined = {}
        for row in rows:
            identity = row['visual_option_id']
            if identity in rejected:
                protected = original_anchor_ids_by_candidate.get(str(row.get('visual_candidate_id', '')), set())
                retained_anchor_ids = [anchor_id for anchor_id in row.get('semantic_anchor_ids', []) if anchor_id in protected]
                if not retained_anchor_ids:
                    continue
                row = {**row, 'semantic_anchor_ids': retained_anchor_ids}
            if identity in joined:
                joined[identity]['semantic_anchor_ids'] = list(dict.fromkeys([*joined[identity]['semantic_anchor_ids'], *row['semantic_anchor_ids']]))
            else:
                joined[identity] = row
        pools[slot] = list(joined.values())
    return pools

def _authored_runs(artifact: dict[str, Any], decisions: dict[str, Any], options: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    runs: list[dict[str, Any]] = []
    ordered_anchors = sorted(artifact['semantic_time_anchors'], key=lambda row: int(row['timeline_start_us']))
    anchors_by_id = {str(anchor['anchor_id']): anchor for anchor in ordered_anchors}
    followers_by_owner: dict[str, list[dict[str, Any]]] = {}
    for anchor in ordered_anchors:
        anchor_id = str(anchor['anchor_id'])
        owner_id = str(decisions.get(anchor_id, {}).get('playback_owner_anchor_id', ''))
        if owner_id in anchors_by_id:
            followers_by_owner.setdefault(owner_id, []).append(anchor)
    playback_end_by_owner: dict[str, int] = {}
    for owner_id, followers in followers_by_owner.items():
        cursor = int(anchors_by_id[owner_id]['timeline_end_us'])
        for follower in sorted(followers, key=lambda row: int(row['timeline_start_us'])):
            if int(follower['timeline_start_us']) != cursor:
                break
            cursor = int(follower['timeline_end_us'])
        playback_end_by_owner[owner_id] = cursor
    for anchor in ordered_anchors:
        aid = str(anchor['anchor_id'])
        decision = decisions.get(aid, {})
        if decision.get('playback_owner_anchor_id') and (not decision.get('selected_shots')):
            continue
        selected = decision.get('selected_shots')
        if not isinstance(selected, list) or not selected:
            raise VisualSelectionGap(str(artifact['slot']), [aid], f'{aid}REDACTED_78')
        start = int(anchor['timeline_start_us'])
        end = max(int(anchor['timeline_end_us']), int(playback_end_by_owner.get(aid, 0)))
        for index, shot in enumerate(selected):
            option_id = shot['visual_option_id']
            option = options.get(option_id)
            if option is None or aid not in option.get('semantic_anchor_ids', []):
                raise VisualSelectionGap(str(artifact['slot']), [aid], f'{aid}REDACTED_79{option_id}REDACTED_80')
            source_start = shot['source_start_us']
            canonical = option['source_slice_basis'].startswith('REDACTED_20')
            fast_cut = not canonical and anchor_allows_food_fast_cut(anchor)
            revision = artifact.get('visual_revision')
            if not fast_cut and anchor.get('REDACTED_49') is True and isinstance(revision, dict):
                fast_cut = any((row.get('multi_dish_fast_cut') is True and int(row.get('timeline_start_us', -1)) == start and (int(row.get('timeline_end_us', -1)) == end) for row in revision.get('prior_program', {}).get('spans', [])))
            composition = shot.get('composition')
            if not canonical and (not isinstance(composition, dict)):
                raise VisualSelectionGap(str(artifact['slot']), [aid], f'{aid}REDACTED_81')
            if isinstance(composition, dict):
                if not composition_covers_source(composition, option.get('source_dimensions')):
                    raise VisualSelectionGap(str(artifact['slot']), [aid], f'{aid}REDACTED_82')
            if canonical and composition is not None:
                raise VisualSelectionGap(str(artifact['slot']), [aid], f'{aid}REDACTED_83')
            source_ranges = [[row['source_start_us'], row['source_end_us']] for row in options.values() if row['evidence_id'] == option['evidence_id'] and row['source_slice_basis'].startswith('REDACTED_20')] if canonical else [[option['source_start_us'], option['source_end_us']]]
            if canonical and source_start is not None or (not canonical and (type(source_start) is not int or not option['source_start_us'] <= source_start < option['source_end_us'])):
                raise VisualSelectionGap(str(artifact['slot']), [aid], f'{aid}REDACTED_84')
            cid = option['visual_candidate_id']
            left = start + (end - start) * index // len(selected)
            right = start + (end - start) * (index + 1) // len(selected)
            if runs and (not artifact.get('visual_revision')) and (runs[-1]['selected_option_id'] == option_id or (canonical and runs[-1]['evidence_id'] == option['evidence_id'])) and (runs[-1]['selected_source_start_us'] == source_start) and (bool(runs[-1].get('REDACTED_49')) == bool(anchor.get('REDACTED_49'))) and (canonical or right - runs[-1]['start'] <= min(int(visible_shot_duration_contract()['target_max_us']), int(option['source_end_us']) - int(source_start))) and (runs[-1].get('composition') == composition):
                runs[-1]['end'] = right
                runs[-1]['semantic_end'] = end
                runs[-1]['minimum_visible_us'] = max(int(runs[-1]['minimum_visible_us']), int(visible_shot_duration_contract()['hard_min_us']))
                runs[-1]['multi_dish_fast_cut'] = bool(runs[-1].get('multi_dish_fast_cut') and fast_cut)
                if aid not in runs[-1]['anchor_ids']:
                    runs[-1]['anchor_ids'].append(aid)
            else:
                runs.append({'candidate': cid, 'selected_option_id': option_id, 'composition': copy.deepcopy(composition), 'selected_source_start_us': source_start, 'evidence_id': option['evidence_id'], 'selected_source_range': [option['source_start_us'], option['source_end_us']], 'selected_source_ranges': source_ranges, 'start': left, 'end': right, 'anchor_ids': [aid], 'semantic_start': start, 'semantic_end': end, 'multi_dish_fast_cut': fast_cut, 'REDACTED_49': anchor.get('REDACTED_49') is True and fast_cut, 'minimum_visible_us': int(visible_shot_duration_contract()['hard_min_us'])})
    revision = artifact.get('visual_revision')
    if revision:
        runs.extend(preserved_visual_runs(revision))
        runs.sort(key=lambda row: row['start'])
    return runs

def independent_source_capacity_us(start: int, end: int, selected_start: int | None=None) -> int:
    selected_start = start if selected_start is None else selected_start
    return picture_display_capacity_us(max(0, end - max(start, selected_start)))

def solve_semantic_visual_selection(slots: list[str], artifacts: dict[str, dict[str, Any]], decisions: dict[str, dict[str, dict[str, Any]]], *, options_by_slot: dict[str, list[dict[str, Any]]] | None=None) -> dict[str, Any]:
    try:
        from .aheng_visible_arrangement import solve_overlay_arrangement
    except ImportError:
        from aheng_visible_arrangement import solve_overlay_arrangement
    pools = options_by_slot or visual_candidate_pool(slots, artifacts)
    actual = solve_overlay_arrangement(slots, artifacts, decisions, pools)
    selected = {slot: {'visual_sequence_id': f'{slot}REDACTED_85', 'visual_option_ids': [row['visual_option_id'] for row in actual[slot]]} for slot in slots}
    for slot in slots:
        artifacts[slot]['options'] = actual[slot]
    identity = hashlib.sha256(json.dumps(selected, sort_keys=True).encode()).hexdigest()[:16]
    return {'semantic_projection_id': 'REDACTED_86' + identity, 'slots': selected}

def visual_option_artifact_paths(package_root: Path, slots: list[str]) -> dict[str, Path]:
    return {**{slot: package_root / 'REDACTED_4' / f'{slot}REDACTED_5' for slot in slots}, '__joint__': package_root / 'REDACTED_4' / 'joint.json'}

def selected_visual_option_artifacts(slots: list[str], artifacts: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    joint = artifacts.get('__joint__')
    if not isinstance(joint, dict):
        raise ValueError('REDACTED_87')
    candidate_catalog = joint.get('candidate_catalog')
    evidence_catalog = joint.get('evidence_catalog')
    if not isinstance(candidate_catalog, dict) or not isinstance(evidence_catalog, dict):
        raise ValueError('REDACTED_88')
    used_candidate_ids: set[str] = set()
    used_support_ids: set[str] = set()

    def collect(value: Any) -> None:
        if isinstance(value, dict):
            candidate_id = str(value.get('visual_candidate_id', value.get('candidate_id', ''))).strip()
            support_id = str(value.get('visual_support_id', value.get('support_id', ''))).strip()
            if candidate_id:
                used_candidate_ids.add(candidate_id)
            if support_id:
                used_support_ids.add(support_id)
            for key in ('canonical_lower_parts', 'preserved_spans'):
                collect(value.get(key))
        elif isinstance(value, list):
            for row in value:
                collect(row)
    for slot in slots:
        artifact = artifacts.get(slot)
        if not isinstance(artifact, dict):
            raise ValueError(f'{slot}REDACTED_89')
        options = artifact.get('options')
        if not isinstance(options, list) or (artifact.get('semantic_time_anchors') and (not options)):
            raise ValueError(f'{slot}REDACTED_90')
        collect(options)
        collect(artifact.get('canonical_lower_track', []))
        collect(artifact.get('visual_revision', {}).get('preserved_intervals', []))
    selected_evidence_ids = {str(evidence_id) for evidence_id, evidence in evidence_catalog.items() if isinstance(evidence, dict) and str(evidence.get('candidate_id', '')) in used_candidate_ids and (str(evidence.get('support', {}).get('visual_support_id', '')) in used_support_ids)}
    selected: dict[str, dict[str, Any]] = {}
    for slot in slots:
        artifact = artifacts[slot]
        compact = {key: copy.deepcopy(value) for key, value in artifact.items() if key != 'candidate_refs'}
        compact['candidate_refs'] = [copy.deepcopy(row) for row in artifact.get('candidate_refs', []) if isinstance(row, dict) and str(row.get('evidence_id', '')) in selected_evidence_ids]
        selected[slot] = compact
    selected['__joint__'] = {**{key: copy.deepcopy(value) for key, value in joint.items() if key not in {'candidate_catalog', 'evidence_catalog', 'selection_mode', 'lower_track_selection_gaps'}}, 'selection_mode': 'selected_cuts', 'unique_food_reuse_candidate_ids': sorted(catalog_food_reuse_candidates(joint)), 'selected_candidate_ids': sorted(used_candidate_ids), 'selected_support_ids': sorted(used_support_ids), 'candidate_catalog': {candidate_id: copy.deepcopy(candidate_catalog[candidate_id]) for candidate_id in sorted(used_candidate_ids & set(candidate_catalog))}, 'evidence_catalog': {evidence_id: copy.deepcopy(evidence_catalog[evidence_id]) for evidence_id in sorted(selected_evidence_ids)}}
    return selected
