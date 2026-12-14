from __future__ import annotations
if __name__ == '__main__' and (not globals().get('_AHENG_LOCKED_ENTRY')):
    try:
        from scripts.aheng_code_identity import run_locked_entry
    except ImportError:
        from aheng_code_identity import run_locked_entry
    run_locked_entry(__file__)
    raise SystemExit(0)
try:
    from scripts.aheng_stage_contracts import optional_saved_object, saved_visual_packaging_pairs
except ImportError:
    from aheng_stage_contracts import optional_saved_object, saved_visual_packaging_pairs
try:
    from scripts.visual_framing import FOOD_FRAMING_GUIDANCE, composition_covers_source, food_crop, food_crop_assessment, food_framing_rank, food_framing_receipt
    from scripts.aheng_media_reuse import media_reuse_allowed, permitted_slots
except ImportError:
    from visual_framing import FOOD_FRAMING_GUIDANCE, composition_covers_source, food_crop, food_crop_assessment, food_framing_rank, food_framing_receipt
    from aheng_media_reuse import media_reuse_allowed, permitted_slots
import argparse
import asyncio
import copy
import hashlib
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from difflib import SequenceMatcher
from itertools import combinations, product
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, TypedDict
from jsonschema import Draft202012Validator
try:
    from scripts.aheng_runtime import adaptive_worker_count, inherited_package_operation
    from scripts.aheng_cover import requested_cover_omission, CoverError, current_cover_render_identity, resolve_current_covers, reuse_current_cover_for_slot
    from scripts.aheng_copy import load_formal_copy_chain_for_mechanical_update, validate_copies
    from scripts.aheng_copy import ensure_locked_tts_materialized
    from scripts.aheng_copy import ensure_existing_tts_alignments
    from scripts.aheng_program_model import picture_display_capacity_us, BROLL_PLAYBACK_RATE_MIN, BROLL_QUICK_RECOVERY_RATE_MIN, grouped_caption_units, MEDIA_BOUNDARY_TOLERANCE_US, DEFAULT_TTS_PLAYBACK_RATE, PROGRAM_MODEL_CONTRACT_VERSION, NATIVE_PRIVACY_MOSAIC_STRENGTH, ProgramModelError, analyze_program_structure, audit_legacy_plan_structure, build_source_timeline_mapping, apply_visual_playback_rate_multiplier, insert_location_sound_interludes, slice_source_timeline_mapping, validate_audio_program, validate_required_speech_playback_rate, validate_visual_program, visual_playback_rate_authorization
    from scripts.aheng_shot_allocator import candidate_broll_content_priority, candidate_retrieval_rank, observed_named_food_matches, candidate_matches_visual_intent, candidate_visual_groups, catalog_food_reuse_candidates, visual_content_groups, visual_subject_text, text_requests_food_visual, independent_original_sources, original_carrier_source_ids, ShotAllocationError, allocate_shot_families, load_reservation_plans as load_shared_reservation_plans, slot_order_key, validate_plan_support_bindings
    from scripts.aheng_stage_contracts import StageContractError, load_stage_bundle, assert_current_stage, bind_stage_inputs, execution_voice_node_projection, normalize_slots, read_json, resolve_current_artifacts, resolve_dynamic_slots, resolve_package, stage_bundle_template, write_json_batch
    from scripts.jianying.plan_builder import VIP_MIN_READABLE_US, BGM_GAIN_DB, BGM_VOLUME, EXECUTION_PLAN_CONTRACT_VERSION, _validate_compiled_overlay_timing, _validate_current_content_chain, compile_copy_overlays, copy_overlay_timing_contract, reiyo_expression_context, refresh_reiyo_caption_display, reiyo_expression_schema, compile_reiyo_expression, load_plan_with_current_content, validate_plan
    from scripts.jianying.project_control import ProjectControlError
    from scripts.material_source import requires_storefront_contact_review, validate_material_source, observed_store_identity_anchor, visible_program_evidence_selections
    from scripts.visual_diversity import FOOD_MENTION_CONTRACT_VERSION, MULTI_DISH_FAST_CUT_MIN_US, audit_delivery_diversity, cross_slot_aroll_reuse_allowed, visual_occupancy_parts, visual_source_interval, visible_roll_exposure, visible_interval_members, visible_shot_duration_contract
    from scripts.aheng_smart_edit import leading_production_direction_prefix, ORIGINAL_ONSET_CONTRACT_VERSION, ORIGINAL_ONSET_PREROLL_US, PAUSE_CLEANUP_CONTRACT_VERSION, SmartEditError, protect_original_voice_onsets, original_onset_position_units, validate_original_onset_receipt, original_onset_preparation_gaps, original_prefix_position_input, retained_prefix_position_input, plan_authorized_pause_cleanup, reiyo_final_cut_audit, complete_selected_successful_event_range, saved_source_alignment_quality, saved_pause_word_segments
    from scripts.aheng_time import seconds_to_us
    from scripts import aheng_copy_authoring as model_authoring
    from scripts.commercial_copy import conversion_duration_bounds, complete_reference_natural_duration_allowed, conversion_duration_in_range, execution_packaging_contract, packaging_copy_view
    from scripts.aheng_media_inputs import FRAME_DECODE_VERSION, VISUAL_OPTION_LAYOUT_VERSION, MediaInputError, visual_option_contact_sheets
    from scripts.content_package_gate import GateError, assert_operation_running, is_cloud_operation, current_operation_for_package, visual_instruction_for_operation, current_requirement_for_package, load_state, update_cloud_cut_operation_status
    from scripts.aheng_forward_contracts import ForwardProductionError, assert_canonical_execution_inputs, structured_error
    from scripts.aheng_visual_options import VISUAL_OPTIONS_SCHEMA_VERSION, VisualSelectionGap, _broll_content_priority, _free_source_ranges, _merge_ranges, independent_source_capacity_us, compile_visual_candidate_catalog, compile_cloud_visual_selection, selected_visual_option_artifacts, visual_candidate_pool, solve_semantic_visual_selection, visual_option_artifact_paths
    from scripts.aheng_visual_layout import DUAL_TRACK, SINGLE_TRACK, resolve_visual_layout
    from scripts.aheng_visual_revision import visual_revision_sequence, explicit_visual_edit_target, visual_edit_target_request, validate_visual_edit_target, project_visual_revision, retained_visual_spans, revision_anchor_food_requirement, visual_anchor_minimum_us, preserved_playback_capacity_us, anchor_allows_food_fast_cut
except ImportError:
    from aheng_runtime import adaptive_worker_count, inherited_package_operation
    from aheng_cover import requested_cover_omission, CoverError, current_cover_render_identity, resolve_current_covers, reuse_current_cover_for_slot
    from aheng_copy import ensure_locked_tts_materialized, ensure_existing_tts_alignments, load_formal_copy_chain_for_mechanical_update, validate_copies
    from aheng_program_model import picture_display_capacity_us, BROLL_PLAYBACK_RATE_MIN, BROLL_QUICK_RECOVERY_RATE_MIN, grouped_caption_units, MEDIA_BOUNDARY_TOLERANCE_US, DEFAULT_TTS_PLAYBACK_RATE, PROGRAM_MODEL_CONTRACT_VERSION, NATIVE_PRIVACY_MOSAIC_STRENGTH, ProgramModelError, analyze_program_structure, audit_legacy_plan_structure, build_source_timeline_mapping, apply_visual_playback_rate_multiplier, insert_location_sound_interludes, slice_source_timeline_mapping, validate_audio_program, validate_required_speech_playback_rate, validate_visual_program, visual_playback_rate_authorization
    from aheng_shot_allocator import candidate_broll_content_priority, candidate_retrieval_rank, observed_named_food_matches, candidate_matches_visual_intent, candidate_visual_groups, catalog_food_reuse_candidates, visual_content_groups, visual_subject_text, text_requests_food_visual, independent_original_sources, original_carrier_source_ids, ShotAllocationError, allocate_shot_families, load_reservation_plans as load_shared_reservation_plans, slot_order_key, validate_plan_support_bindings
    from aheng_stage_contracts import StageContractError, load_stage_bundle, assert_current_stage, bind_stage_inputs, execution_voice_node_projection, normalize_slots, read_json, resolve_current_artifacts, resolve_dynamic_slots, resolve_package, stage_bundle_template, write_json_batch
    from jianying.plan_builder import VIP_MIN_READABLE_US, BGM_GAIN_DB, BGM_VOLUME, EXECUTION_PLAN_CONTRACT_VERSION, _validate_compiled_overlay_timing, _validate_current_content_chain, compile_copy_overlays, copy_overlay_timing_contract, reiyo_expression_context, refresh_reiyo_caption_display, reiyo_expression_schema, compile_reiyo_expression, load_plan_with_current_content, validate_plan
    from jianying.project_control import ProjectControlError
    from material_source import requires_storefront_contact_review, validate_material_source, observed_store_identity_anchor, visible_program_evidence_selections
    from visual_diversity import FOOD_MENTION_CONTRACT_VERSION, MULTI_DISH_FAST_CUT_MIN_US, audit_delivery_diversity, cross_slot_aroll_reuse_allowed, visual_occupancy_parts, visual_source_interval, visible_roll_exposure, visible_interval_members, visible_shot_duration_contract
    from aheng_smart_edit import leading_production_direction_prefix, ORIGINAL_ONSET_CONTRACT_VERSION, ORIGINAL_ONSET_PREROLL_US, PAUSE_CLEANUP_CONTRACT_VERSION, SmartEditError, protect_original_voice_onsets, original_onset_position_units, validate_original_onset_receipt, original_onset_preparation_gaps, original_prefix_position_input, retained_prefix_position_input, plan_authorized_pause_cleanup, reiyo_final_cut_audit, complete_selected_successful_event_range, saved_source_alignment_quality, saved_pause_word_segments
    from aheng_time import seconds_to_us
    import aheng_copy_authoring as model_authoring
    from commercial_copy import conversion_duration_bounds, complete_reference_natural_duration_allowed, conversion_duration_in_range, execution_packaging_contract, packaging_copy_view
    from aheng_media_inputs import FRAME_DECODE_VERSION, VISUAL_OPTION_LAYOUT_VERSION, MediaInputError, visual_option_contact_sheets
    from content_package_gate import GateError, assert_operation_running, is_cloud_operation, current_operation_for_package, visual_instruction_for_operation, current_requirement_for_package, load_state, update_cloud_cut_operation_status
    from aheng_forward_contracts import ForwardProductionError, assert_canonical_execution_inputs, structured_error
    from aheng_visual_options import VISUAL_OPTIONS_SCHEMA_VERSION, VisualSelectionGap, _broll_content_priority, _free_source_ranges, _merge_ranges, independent_source_capacity_us, compile_visual_candidate_catalog, compile_cloud_visual_selection, selected_visual_option_artifacts, visual_candidate_pool, solve_semantic_visual_selection, visual_option_artifact_paths
    from aheng_visual_layout import DUAL_TRACK, SINGLE_TRACK, resolve_visual_layout
    from aheng_visual_revision import visual_revision_sequence, explicit_visual_edit_target, visual_edit_target_request, validate_visual_edit_target, project_visual_revision, retained_visual_spans, revision_anchor_food_requirement, visual_anchor_minimum_us, preserved_playback_capacity_us, anchor_allows_food_fast_cut

class ExecutionCompileDefect(StageContractError):

    def __init__(self, defects: list[dict[str, Any]]):
        self.defects = copy.deepcopy(defects)
        details = 'REDACTED_1'.join((f"{row.get('slot')} {row.get('code')} [{row.get('timeline_start_us')},{row.get('timeline_end_us')}) {int(row.get('actual_duration_us', 0)) / 1000000:.3f}REDACTED_2" for row in defects))
        super().__init__(f'REDACTED_3{details}')
VISUAL_RETRIEVAL_CONTRACT_VERSION = 134
VISUAL_CHOICE_CONTRACT_VERSION = 100
NORMAL_VISUAL_CANDIDATES_PER_ANCHOR = 1
PHYSICAL_BINDING_CONTRACT_VERSION = 130

def _effective_visual_hard_minimum_us(duration_us: int, base_minimum_us: int) -> int:
    duration = max(0, int(duration_us))
    minimum = max(1, int(base_minimum_us))
    shortfall = minimum - duration
    if duration and 0 < shortfall <= MEDIA_BOUNDARY_TOLERANCE_US:
        return duration
    return minimum

def _cadence_feasible_lower_aroll_options(anchor: dict[str, Any], canonical_options: list[dict[str, Any]], independent_count: int, *, timeline_end_us: int | None=None) -> list[dict[str, Any]]:
    if not canonical_options:
        return []
    start = int(anchor['timeline_start_us'])
    end = max(int(anchor['timeline_end_us']), int(timeline_end_us or 0))
    duration = max(0, end - start)
    arroll_minimum = int(visible_shot_duration_contract()['target_min_us'])
    broll_minimum = MULTI_DISH_FAST_CUT_MIN_US if anchor_allows_food_fast_cut(anchor) else arroll_minimum
    remaining = duration - max(0, independent_count) * broll_minimum
    maximum_count = max(0, remaining // arroll_minimum)
    if maximum_count >= len(canonical_options):
        return canonical_options
    if maximum_count <= 0:
        return []
    if maximum_count == 1:
        return [max(canonical_options, key=lambda option: (sum((right - left for left, right in _canonical_group_ranges(option, start, end))), -min((left for left, _right in _canonical_group_ranges(option, start, end)), default=end)))]
    last = len(canonical_options) - 1
    indices = [round(index * last / (maximum_count - 1)) for index in range(maximum_count)]
    return [canonical_options[index] for index in dict.fromkeys(indices)]

def _canonical_group_ranges(option: dict[str, Any], start_us: int, end_us: int) -> list[tuple[int, int]]:
    return [(max(start_us, int(pair[0])), min(end_us, int(pair[1]))) for pair in option.get('visible_timeline_ranges_us', []) if isinstance(pair, list) and len(pair) == 2 and (max(start_us, int(pair[0])) < min(end_us, int(pair[1])))]

def _merge_program_owned_visible_sequence(anchor: dict[str, Any], canonical_options: list[dict[str, Any]], independent_shots: list[dict[str, Any]], *, timeline_end_us: int | None=None) -> list[dict[str, Any]]:
    start = int(anchor['timeline_start_us'])
    end = max(int(anchor['timeline_end_us']), int(timeline_end_us or 0))
    duration = max(1, end - start)
    positioned: list[tuple[int, int, int, dict[str, Any]]] = []
    for index, option in enumerate(canonical_options):
        ranges = _canonical_group_ranges(option, start, end)
        if not ranges:
            continue
        left, right = ranges[0]
        positioned.append((left + (right - left) // 2, 1, index, {'visual_option_id': option['visual_option_id'], 'source_start_us': None, 'composition': None}))
    count = len(independent_shots)
    canonical_ranges = [pair for option in canonical_options for pair in _canonical_group_ranges(option, start, end)]
    for index, shot in enumerate(independent_shots):
        target = start + duration * (index + 1) // (count + 1)
        if canonical_ranges:
            first_left = min((left for left, _right in canonical_ranges))
            last_right = max((right for _left, right in canonical_ranges))
            if index == 0 and start == 0 and (first_left > start):
                target = start + (first_left - start) // 2
            elif index == count - 1 and last_right < end:
                target = last_right + (end - last_right) // 2
        positioned.append((target, 0, index, shot))
    positioned.sort(key=lambda row: row[:3])
    return [row[3] for row in positioned]

def _program_owned_visible_sequences(anchor: dict[str, Any], canonical_options: list[dict[str, Any]], independent_shots: list[dict[str, Any]], *, timeline_end_us: int | None=None, maximum_sequences: int=512) -> list[list[dict[str, Any]]]:
    preferred = _merge_program_owned_visible_sequence(anchor, canonical_options, independent_shots, timeline_end_us=timeline_end_us)
    canonical_shots = [{'visual_option_id': option['visual_option_id'], 'source_start_us': None, 'composition': None} for option in canonical_options]
    sequences: list[list[dict[str, Any]]] = []
    seen: set[tuple[tuple[str, int | None], ...]] = set()

    def remember(sequence: list[dict[str, Any]]) -> None:
        key = tuple(((str(shot.get('visual_option_id', '')), int(shot['source_start_us']) if shot.get('source_start_us') is not None else None) for shot in sequence))
        if key not in seen and len(sequences) < max(1, maximum_sequences):
            seen.add(key)
            sequences.append(copy.deepcopy(sequence))
    remember(preferred)

    def enumerate_interleavings(canonical_index: int, independent_index: int, prefix: list[dict[str, Any]], reveals: list[dict[str, Any]]) -> None:
        if len(sequences) >= max(1, maximum_sequences):
            return
        if canonical_index == len(reveals) and independent_index == len(independent_shots):
            remember(prefix)
            return
        if canonical_index < len(reveals) and (not prefix or prefix[-1]['visual_option_id'] != reveals[canonical_index]['visual_option_id']):
            enumerate_interleavings(canonical_index + 1, independent_index, [*prefix, reveals[canonical_index]], reveals)
        if independent_index < len(independent_shots):
            enumerate_interleavings(canonical_index, independent_index + 1, [*prefix, independent_shots[independent_index]], reveals)
    minimum = int(visible_shot_duration_contract()['target_min_us'])
    start = int(anchor['timeline_start_us'])
    end = max(int(anchor['timeline_end_us']), int(timeline_end_us or 0))
    broll_minimum = MULTI_DISH_FAST_CUT_MIN_US if anchor_allows_food_fast_cut(anchor) else minimum
    limits = [min(len(independent_shots) + 1, sum((max(1, (right - left + broll_minimum) // (minimum + broll_minimum)) for left, right in _canonical_group_ranges(option, start, end)))) for option in canonical_options]
    budget = max(0, (end - start - len(independent_shots) * broll_minimum) // minimum)

    def repetition_counts(index: int, remaining: int):
        if index == len(limits):
            if remaining == 0:
                yield ()
            return
        left = len(limits) - index - 1
        for count in range(1, min(max(1, limits[index]), remaining - left) + 1):
            for tail in repetition_counts(index + 1, remaining - count):
                yield (count, *tail)
    for total in range(len(limits), min(budget, sum(limits)) + 1):
        for repetitions in repetition_counts(0, total):
            reveals = [shot for shot, count in zip(canonical_shots, repetitions) for _ in range(count)]
            enumerate_interleavings(0, 0, [], reveals)
            if len(sequences) >= max(1, maximum_sequences):
                return sequences
    return sequences

def _program_owned_sequence_trials(groups: list[tuple[str, str, list[list[dict[str, Any]]]]], *, preferred_anchor_ids: set[str] | None=None, maximum_trials: int=4096):
    preferred_anchor_ids = preferred_anchor_ids or set()
    variable = [index for index, (_slot, _anchor_id, sequences) in enumerate(groups) if len(sequences) > 1]
    variable.sort(key=lambda index: (groups[index][1] not in preferred_anchor_ids, index))
    yielded = 0
    for changed_count in range(1, len(variable) + 1):
        for changed in combinations(variable, changed_count):
            choices = [range(1, len(groups[index][2])) for index in changed]
            for alternatives in product(*choices):
                yield tuple(zip(changed, alternatives))
                yielded += 1
                if yielded >= max(1, maximum_trials):
                    return

class ExecutionModelInput(TypedDict):
    schema_version: int
    slots: list[str]
    stable_production_target: dict[str, Any]
    current_operation: dict[str, Any]
    current_text: dict[str, Any]
    measured_audio_timeline: dict[str, Any]
    packaging_timing_plans: dict[str, Any]
PHASE = 'execution'
EXECUTION_COMPILE_CONTRACT_VERSION = EXECUTION_PLAN_CONTRACT_VERSION
ORIGINAL_RANGE_POLICY_VERSION = 3
VISUAL_SELECTION_GAP_CONTRACT_VERSION = 56

class JointBindingGap(StageContractError):

    def __init__(self, certificate: dict[str, Any]):
        self.certificate = json.loads(json.dumps(certificate, ensure_ascii=False))
        summary = {k: v for k, v in self.certificate.items() if k not in {'physical_failure', 'binding_search_state', 'binding_scope'}}
        if isinstance(self.certificate.get('physical_failure'), dict):
            physical = self.certificate['physical_failure']
            summary['physical_failure_kind'] = physical.get('failure_kind')
            summary['constraint_core_count'] = len(physical.get('constraint_core', []))
            summary['complete_details_in_checkpoint'] = True
        super().__init__(json.dumps(summary, ensure_ascii=False))

    def recovery(self, checkpoint_path: Path, prior_search: dict[str, Any]) -> dict[str, Any]:
        certificate = self.certificate
        if certificate.get('failure_kind') in {'observed_visual_candidates_exhausted', 'observed_visual_mismatch'}:
            return {'kind': certificate['failure_kind'], 'next_action': 'inspect_local_visual_evidence', 'checkpoint_path': str(checkpoint_path), 'checkpoint_saved': True, 'material_set_infeasible_proven': False, 'local_visual_gaps': copy.deepcopy(certificate['local_visual_gaps']), 'message': certificate['message'], 'REDACTED_4': 'REDACTED_5'}
        if certificate.get('failure_kind') == 'selected_picture_capacity_insufficient':
            return {'kind': certificate['failure_kind'], 'next_action': 'inspect_local_visual_evidence', 'checkpoint_path': str(checkpoint_path), 'checkpoint_saved': True, 'current_selection_infeasible_proven': certificate.get('current_selection_infeasible_proven') is True, 'material_set_infeasible_proven': False, 'proof': certificate.get('proof'), 'shared_capacity': copy.deepcopy(certificate.get('shared_capacity', {})), 'local_visual_gaps': copy.deepcopy(certificate.get('local_visual_gaps', {})), 'message': certificate.get('message'), 'REDACTED_4': 'REDACTED_6'}
        if certificate.get('failure_kind') == 'direct_binding_physical_gap':
            return {'kind': 'direct_binding_physical_gap', 'next_action': certificate.get('next_action', 'inspect_local_visual_evidence'), 'search_exhausted_proven': False, 'solver_status': certificate.get('solver_status'), 'checkpoint_path': str(checkpoint_path), 'checkpoint_saved': True, 'material_set_infeasible_proven': certificate.get('material_set_infeasible_proven') is True, 'message': certificate.get('message'), 'local_visual_gaps': copy.deepcopy(certificate.get('local_visual_gaps', {}))}
        learned = certificate.get('binding_search_state', {})

        def exclusions(search):
            return {json.dumps(row, sort_keys=True, ensure_ascii=False) for row in search.get('no_goods', [])}
        prior_exclusions = exclusions(prior_search) if prior_search.get('fixed_choices') == learned.get('fixed_choices') else set()
        learned_exclusions = exclusions(learned)
        learned_count = len(learned_exclusions)
        new_count = len(learned_exclusions - prior_exclusions)
        exhausted = certificate.get('failure_kind') == 'observed_binding_graph_infeasible' and certificate.get('solver_status') == 2
        progressed = new_count > 0
        return {'kind': certificate.get('failure_kind'), 'next_action': 'inspect_local_visual_evidence' if exhausted else 'continue' if progressed else 'resolve_joint_binding_solver', 'search_exhausted_proven': exhausted, 'solver_status': certificate.get('solver_status'), 'checkpoint_path': str(checkpoint_path), 'checkpoint_saved': True, 'excluded_binding_count': learned_count, 'new_excluded_binding_count': new_count, 'material_set_infeasible_proven': certificate.get('material_set_infeasible_proven') is True, 'message': certificate.get('message') if not exhausted else 'REDACTED_7'}

def _original_event_broll_limits(anchors: list[dict[str, Any]], playback_continuations: dict[str, str], *, maximum_visible_us: int, voice_mode_by_event: dict[str, str] | None=None, maximum_independent_us_by_anchor: dict[str, int] | None=None) -> dict[str, int]:
    limits = {str(row.get('anchor_id', '')): 0 for row in anchors}
    groups: dict[str, list[dict[str, Any]]] = {}
    voice_mode_by_event = voice_mode_by_event or {}
    independent_capacity_is_known = maximum_independent_us_by_anchor is not None
    maximum_independent_us_by_anchor = maximum_independent_us_by_anchor or {}
    for anchor in anchors:
        event_id = str(anchor.get('event_id', ''))
        mode = str(anchor.get('voice_mode', '')) or str(voice_mode_by_event.get(event_id, ''))
        if mode != 'original':
            continue
        groups.setdefault(event_id, []).append(anchor)
    for rows in groups.values():
        rows.sort(key=lambda row: (int(row.get('timeline_start_us', -1)), str(row.get('anchor_id', ''))))
        event_start = min((int(row['timeline_start_us']) for row in rows))
        event_end = max((int(row['timeline_end_us']) for row in rows))
        duration = event_end - event_start
        eligible: list[dict[str, Any]] = []
        interruption_eligible: list[dict[str, Any]] = []
        for anchor in rows:
            anchor_id = str(anchor.get('anchor_id', ''))
            if anchor_id in playback_continuations:
                continue
            eligible.append(anchor)
            limits[anchor_id] = 0
            if not independent_capacity_is_known or int(maximum_independent_us_by_anchor.get(anchor_id, 0)) > 0:
                interruption_eligible.append(anchor)
        if not eligible or not interruption_eligible:
            continue
        maximum_independent_us = max((min(maximum_visible_us, max(0, int(maximum_independent_us_by_anchor.get(str(row.get('anchor_id', '')), maximum_visible_us)))) for row in interruption_eligible), default=maximum_visible_us)
        if maximum_independent_us <= 0:
            cadence_total = 0
        else:
            uncovered_after_first_lower = max(0, duration - maximum_visible_us)
            cadence_total = (uncovered_after_first_lower + maximum_visible_us + maximum_independent_us - 1) // (maximum_visible_us + maximum_independent_us)
        extras = cadence_total
        for index in range(extras):
            target = event_start + (index + 1) * duration / (extras + 1)
            chosen = min(interruption_eligible, key=lambda row: (limits[str(row.get('anchor_id', ''))], abs((int(row['timeline_start_us']) + int(row['timeline_end_us'])) / 2 - target), int(row['timeline_start_us']), str(row.get('anchor_id', ''))))
            limits[str(chosen.get('anchor_id', ''))] += 1
    return limits

def subtitle_units_for_beat(beat: dict[str, Any]) -> list[str]:
    values = beat.get('subtitle_units', beat.get('caption_units', []))
    return [str(value) for value in values] if isinstance(values, list) else []

def spoken_caption_units_for_beat(beat: dict[str, Any]) -> list[str]:
    values = beat.get('caption_units', [])
    return [str(value) for value in values] if isinstance(values, list) else []

def _visible_text_weight(value: str) -> int:
    return max(1, len(re.sub('REDACTED_8', '', value)))

def _semantic_time_anchors(slot: str, beat: dict[str, Any], resolved: dict[str, Any], *, timeline_start_us: int, timeline_end_us: int) -> list[dict[str, Any]]:
    event_id = str(beat.get('event_id', '')).strip()
    units = [str(value) for value in resolved.get('caption_units', []) if str(value).strip()]
    if not units:
        units = [str(value) for value in beat.get('caption_units', []) if str(value).strip()]
    if not units:
        units = [str(beat.get('text', '')).strip()]
    explicit = resolved.get('semantic_time_anchors') or beat.get('semantic_time_anchors')
    if isinstance(explicit, list) and any(('caption_unit_indices' in row for row in explicit)):
        try:
            units = grouped_caption_units(units, [row.get('caption_unit_indices', []) for row in explicit])
        except ValueError as exc:
            raise StageContractError(str(exc)) from exc
    if isinstance(explicit, list) and len(explicit) == len(units):
        anchors: list[dict[str, Any]] = []
        for index, (unit, row) in enumerate(zip(units, explicit, strict=True), start=1):
            if not isinstance(row, dict):
                raise StageContractError(f'{slot}: {event_id}REDACTED_9')
            if row.get('text') not in (None, '', unit):
                raise StageContractError(f'{slot}: {event_id}REDACTED_10')
            start = int(row.get('timeline_start_us', -1))
            end = int(row.get('timeline_end_us', -1))
            if start < timeline_start_us or end > timeline_end_us or end <= start:
                raise StageContractError(f'{slot}: {event_id}REDACTED_11')
            anchors.append({'anchor_id': f'{slot}-{event_id}REDACTED_12{index:02d}', 'event_id': event_id, 'voice_mode': str(beat.get('voice_mode', '')), 'caption_unit_index': index - 1, **({'caption_unit_indices': row['caption_unit_indices']} if 'caption_unit_indices' in row else {}), **{key: row[key] for key in ('start_boundary_source', 'end_boundary_source') if key in row}, 'text': unit, 'timeline_start_us': start, 'timeline_end_us': end, **{key: int(row[key]) for key in ('spoken_start_us', 'spoken_end_us') if key in row}, 'spoken_ranges': copy.deepcopy(row.get('spoken_ranges', [])), 'timing_source': str(row.get('timing_source', '')).strip() or 'existing_tts_or_caption_alignment'})
        if anchors[0]['timeline_start_us'] != timeline_start_us or anchors[-1]['timeline_end_us'] != timeline_end_us:
            raise StageContractError(f'{slot}: {event_id}REDACTED_13')
        if any((left['timeline_end_us'] != right['timeline_start_us'] for left, right in zip(anchors, anchors[1:]))):
            raise StageContractError(f'{slot}: {event_id}REDACTED_14')
        return anchors
    raise StageContractError(f'{slot}: {event_id}REDACTED_15')

def _estimated_semantic_time_anchors(slot: str, beat: dict[str, Any], resolved: dict[str, Any], *, timeline_start_us: int, timeline_end_us: int) -> list[dict[str, Any]]:
    event_id = str(beat.get('event_id', '')).strip()
    units = [str(value) for value in resolved.get('caption_units', []) if str(value).strip()]
    if not units:
        units = [str(beat.get('text', '')).strip()]
    duration = timeline_end_us - timeline_start_us
    weights = [_visible_text_weight(unit) for unit in units]
    total = sum(weights)
    cursor = timeline_start_us
    anchors = []
    consumed = 0
    for index, (unit, weight) in enumerate(zip(units, weights, strict=True), start=1):
        consumed += weight
        end = timeline_end_us if index == len(units) else timeline_start_us + round(duration * consumed / total)
        if end <= cursor:
            raise StageContractError(f'{slot}: {event_id}REDACTED_16')
        anchors.append({'anchor_id': f'{slot}-{event_id}REDACTED_12{index:02d}', 'event_id': event_id, 'caption_unit_index': index - 1, 'text': unit, 'timeline_start_us': cursor, 'timeline_end_us': end, 'timing_source': 'estimated_character_weight_not_for_selection'})
        cursor = end
    return anchors
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]

def _visual_audio_relationship(span: dict[str, Any], audio_program: dict[str, Any]) -> dict[str, list[str]]:
    try:
        timeline_start = int(span.get('timeline_start_us', -1))
        timeline_end = int(span.get('timeline_end_us', -1))
    except (TypeError, ValueError):
        return {'audio_segment_ids': [], 'delivery_event_ids': []}
    audio_segment_ids: list[str] = []
    delivery_event_ids: list[str] = []
    for segment in audio_program.get('segments', []):
        if not isinstance(segment, dict):
            continue
        try:
            segment_start = int(segment.get('timeline_start_us', -1))
            segment_end = int(segment.get('timeline_end_us', -1))
        except (TypeError, ValueError):
            continue
        if timeline_start >= segment_end or timeline_end <= segment_start:
            continue
        audio_id = str(segment.get('audio_segment_id', '')).strip()
        event_id = str(segment.get('delivery_event_id', '')).strip()
        if audio_id and audio_id not in audio_segment_ids:
            audio_segment_ids.append(audio_id)
        if event_id and event_id not in delivery_event_ids:
            delivery_event_ids.append(event_id)
    return {'audio_segment_ids': audio_segment_ids, 'delivery_event_ids': delivery_event_ids}

def _decision_matches_visual_eligibility(span: dict[str, Any], audio_program: dict[str, Any], eligibility: list[dict[str, Any]]) -> bool:
    relationship = _visual_audio_relationship(span, audio_program)
    event_ids = relationship['delivery_event_ids']
    if not event_ids:
        return False
    candidate_id = str(span.get('visual_candidate_id', ''))
    support_id = str(span.get('visual_support_id', ''))
    eligible = {(str(row.get('event_id', '')), str(option.get('visual_candidate_id', '')), str(option.get('visual_support_id', ''))) for row in eligibility if isinstance(row, dict) for option in row.get('options', []) if isinstance(option, dict)}
    return all(((event_id, candidate_id, support_id) in eligible for event_id in event_ids))

def _visible_source_time_mapping(span: dict[str, Any]) -> dict[str, Any]:
    try:
        return build_source_timeline_mapping(span)
    except ProgramModelError as exc:
        raise StageContractError('REDACTED_17') from exc

def _artifact_with_visible_time_mappings(artifact: dict[str, Any], audio_program: dict[str, Any] | None=None) -> dict[str, Any]:
    prepared = copy.deepcopy(artifact)
    spans = prepared.get('spans')
    if not isinstance(spans, list):
        raise StageContractError('REDACTED_18')
    for span in spans:
        if not isinstance(span, dict):
            raise StageContractError('REDACTED_19')
        purpose = str(span.get('visual_purpose', '')).strip()
        if purpose in {'speaker', 'speaker_anchor'} and (span.get('source_start_us') is None or span.get('source_end_us') is None):
            if audio_program is None:
                continue
            start = int(span.get('timeline_start_us', -1))
            end = int(span.get('timeline_end_us', -1))
            intersecting_audio = [segment for segment in audio_program.get('segments', []) if start < int(segment.get('timeline_end_us', -1)) and end > int(segment.get('timeline_start_us', -1))]
            if intersecting_audio and all((segment.get('mode') == 'original' for segment in intersecting_audio)):
                continue
        mapping = _visible_source_time_mapping(span)
        span['source_timeline_mapping'] = mapping
        span['playback_rate'] = mapping['playback_rate']
    return prepared

def _visual_option_eligibility(slots: list[str], visual_options: dict[str, dict[str, Any]], *, materials: dict[str, Any], audio_programs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    evidence_catalog = visual_options.get('__joint__', {}).get('evidence_catalog', {})
    result: dict[str, list[dict[str, Any]]] = {}
    material_candidates = {str(row.get('candidate_id', '')): row for row in materials.get('visual_candidates', []) if isinstance(row, dict)}
    for slot in slots:
        by_event: dict[str, dict[tuple[str, str], dict[str, Any]]] = {}
        for ref in visual_options.get(slot, {}).get('candidate_refs', []):
            if not isinstance(ref, dict):
                continue
            evidence = evidence_catalog.get(str(ref.get('evidence_id', '')))
            if not isinstance(evidence, dict):
                continue
            support = evidence.get('support')
            if not isinstance(support, dict):
                continue
            candidate_id = str(evidence.get('candidate_id', '')).strip()
            support_id = str(support.get('visual_support_id', support.get('support_id', ''))).strip()
            if not candidate_id or not support_id:
                continue
            option = {'visual_candidate_id': candidate_id, 'visual_support_id': support_id, 'eligible_roles': copy.deepcopy(ref.get('eligible_roles', [])), 'purpose': support.get('purpose'), 'character_speaker_carrier': support.get('character_speaker_carrier') is True}
            for raw_event_id in ref.get('event_ids', []):
                event_id = str(raw_event_id).strip()
                if event_id:
                    event_option = copy.deepcopy(option)
                    if option['character_speaker_carrier'] and 'speaker_base' in option['eligible_roles'] and ('aroll' in material_candidates.get(candidate_id, {}).get('allowed_roles', [])) and any((str(segment.get('delivery_event_id', '')) == event_id and segment.get('mode') == 'tts' for segment in audio_programs[slot].get('segments', []))):
                        event_option['eligible_roles'] = ['aroll']
                    by_event.setdefault(event_id, {})[candidate_id, support_id] = event_option
        for carrier in visual_options.get(slot, {}).get('canonical_lower_track', []):
            carrier_kind = str(carrier.get('carrier_kind', ''))
            if carrier_kind not in {'original_event_carrier', 'tts_hidden_carrier'}:
                continue
            candidate_id = str(carrier['visual_candidate_id'])
            support_id = str(carrier['visual_support_id'])
            candidate = material_candidates.get(candidate_id, {})
            support = next((row for row in candidate.get('evidence_support', []) if row.get('support_id') == support_id), None)
            if support is None:
                raise StageContractError(f'{slot}REDACTED_20{candidate_id}/{support_id}')
            if carrier_kind == 'tts_hidden_carrier' and 'speaker_base' not in candidate.get('allowed_roles', []):
                continue
            actual_events = _visual_audio_relationship(carrier, audio_programs[slot])['delivery_event_ids']
            if set(actual_events) != set(carrier.get('audio_event_ids', [])) or not actual_events:
                raise StageContractError(f'{slot}REDACTED_21{candidate_id}/{support_id}')
            for event_id in actual_events:
                by_event.setdefault(event_id, {}).setdefault((candidate_id, support_id), {'visual_candidate_id': candidate_id, 'visual_support_id': support_id, 'eligible_roles': copy.deepcopy(candidate.get('allowed_roles', [])), 'purpose': support.get('purpose')})
        revision = visual_options.get(slot, {}).get('visual_revision')
        if revision:
            for span in retained_visual_spans(revision):
                if span.get('replaces_hidden_span_id'):
                    continue
                candidate_id = str(span['visual_candidate_id'])
                support_id = str(span['visual_support_id'])
                candidate = material_candidates.get(candidate_id, {})
                support = next((row for row in candidate.get('evidence_support', []) if row.get('support_id') == support_id), {})
                option = {'visual_candidate_id': candidate_id, 'visual_support_id': support_id, 'eligible_roles': copy.deepcopy(candidate.get('allowed_roles', [])), 'purpose': support.get('purpose'), 'character_speaker_carrier': span.get('character_speaker_carrier') is True and 'speaker_base' in candidate.get('allowed_roles', [])}
                for event_id in _visual_audio_relationship(span, audio_programs[slot])['delivery_event_ids']:
                    by_event.setdefault(event_id, {})[candidate_id, support_id] = option
        result[slot] = [{'event_id': event_id, 'options': list(options.values())} for event_id, options in by_event.items()]
    return result

def _model_audio_timeline(audio_programs: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {slot: {'duration_us': program.get('duration_us'), 'segments': [{key: copy.deepcopy(segment.get(key)) for key in ('audio_segment_id', 'delivery_event_id', 'mode', 'timeline_start_us', 'timeline_end_us', 'requires_visual_proof') if key in segment} for segment in program.get('segments', []) if isinstance(segment, dict)], 'semantic_time_anchors': copy.deepcopy(program.get('semantic_time_anchors', []))} for slot, program in audio_programs.items() if isinstance(program, dict)}

def _choose_diverse_candidates(rows: list[dict[str, Any]], limit: int, *, relevance: dict[str, tuple[int, ...]]) -> list[dict[str, Any]]:
    chosen: list[dict[str, Any]] = []
    sources: set[tuple[str, ...]] = set()
    deferred: list[dict[str, Any]] = []
    previous_rank = None
    for row in rows:
        rank = relevance[row['visual_candidate_id']]
        if previous_rank is not None and rank != previous_rank:
            chosen.extend(deferred[:limit - len(chosen)])
            deferred.clear()
            if len(chosen) == limit:
                return chosen
        previous_rank = rank
        source = tuple(row.get('visual_repetition_key') or [str(row.get('source_id', ''))])
        if source and source in sources:
            deferred.append(row)
            continue
        chosen.append(row)
        if source:
            sources.add(source)
        if len(chosen) == limit:
            return chosen
    for row in deferred:
        chosen.append(row)
        if len(chosen) == limit:
            break
    return chosen

def _anchor_candidate_binding_rank(anchor_text: str, row: dict[str, Any]) -> tuple[int, int, int]:
    food_fit = 0
    if text_requests_food_visual(anchor_text):
        food_fit = {'food_or_dish_action': 3, 'food_table_or_presenter': 2, 'eating_reaction': 1, 'food_presentation_with_person': 1}.get(str(row.get('broll_content_class', '')), 0)
        if food_fit:
            food_fit = 2 * food_fit + int(row.get('face_visibility') == 'not_visible_in_observation')
    proof_fit, observed_fit = candidate_retrieval_rank(anchor_text, row)
    return (proof_fit, food_fit, observed_fit)

def _pending_anchor_order(key: tuple[str, str], anchors: dict[tuple[str, str], dict[str, Any]]) -> tuple[str, int, str]:
    return (key[0], int(anchors[key].get('timeline_start_us', -1)), key[1])

def _semantic_picture_binding_sort_key(row, relevance, preferred_options):
    preferred_rank = int(row.get('model_picture_priority', len(preferred_options))) if preferred_options else 0
    return (*(-value for value in relevance[row['visual_candidate_id']]), preferred_rank, 0 if row['canonical_aroll'] or row['broll_content_class'] == 'food_or_dish_action' else 1, int(row['broll_content_priority']), *food_framing_rank(row), -int(row['available_duration_us']), str(row['visual_candidate_id']))

def _is_formal_canonical_continuation(candidate_id: str, keys: list[tuple[str, str]], anchors: dict[tuple[str, str], dict[str, Any]], ranked: dict[tuple[str, str], list[dict[str, Any]]]) -> bool:
    ordered = sorted(keys, key=lambda key: _pending_anchor_order(key, anchors))
    if not ordered or len({key[0] for key in ordered}) != 1:
        return False
    if any((not any((str(row['visual_candidate_id']) == candidate_id and bool(row.get('canonical_aroll')) for row in ranked.get(key, []))) for key in ordered)):
        return False
    return all((int(anchors[left]['timeline_end_us']) == int(anchors[right]['timeline_start_us']) for left, right in zip(ordered, ordered[1:])))

def _project_packaging_visual_windows(slots, artifacts, packaging, conditions, pool, approved_pool):
    for slot in slots:
        anchors = artifacts[slot]['semantic_time_anchors']
        for anchor in anchors:
            anchor.pop('packaging_visual_windows', None)
        decision = packaging.get(slot)
        if not isinstance(decision, dict):
            continue
        points = {row['id']: int(row['time_us']) for row in conditions[slot]['expression']['time_anchors']}
        requested = list(decision.get('demonstrations', []))
        requested += [row for sequence in decision.get('attempt_sequences', []) for row in sequence.get('items', [])]
        for row in requested:
            left, right = (points[row['start']], points[row['end']])
            cid = row['visual_candidate_id']
            ranges = {(o['source_id'], o['source_start_us'], o['source_end_us']) for o in pool[slot] if o['visual_candidate_id'] == cid and (not o['source_slice_basis'].startswith('REDACTED_22'))}
            for anchor in anchors:
                if anchor.get('voice_mode') == 'original' and any((o['visual_candidate_id'] == cid and o['source_slice_basis'].startswith('REDACTED_22') for o in pool[slot])):
                    continue
                a, b = (max(left, anchor['timeline_start_us']), min(right, anchor['timeline_end_us']))
                if a >= b:
                    continue
                options = [o for o in approved_pool[slot] if anchor['anchor_id'] in o['semantic_anchor_ids'] and (not o['source_slice_basis'].startswith('REDACTED_22')) and (o['visual_candidate_id'] == cid or (o['source_id'], o['source_start_us'], o['source_end_us']) in ranges)]
                if not options:
                    raise StageContractError(f'{slot}REDACTED_23{cid}REDACTED_24{a}REDACTED_25{b}REDACTED_26')
                anchor.setdefault('packaging_visual_windows', []).append({'start_us': a, 'end_us': b, 'visual_candidate_id': cid, 'visual_option_ids': [o['visual_option_id'] for o in options]})

def _normalize_pending_candidate_ownership(anchors: dict[tuple[str, str], dict[str, Any]], allowlist: dict[str, dict[str, list[str]]], ranked: dict[tuple[str, str], list[dict[str, Any]]], manifests: dict[str, dict[str, dict[str, Any]]], maximum_independent_by_anchor: dict[tuple[str, str], int] | None=None, minimum_independent_by_anchor: dict[tuple[str, str], int] | None=None, preserved_candidate_ids_by_anchor: dict[tuple[str, str], list[str]] | None=None, canonical_playback_instances_by_anchor: dict[tuple[str, str], set[str]] | None=None, occupied_source_plays: list[dict[str, Any]] | None=None, original_source_plays: list[dict[str, Any]] | None=None, visual_history: list[dict[str, Any]] | None=None, minimum_visible_duration_by_slot: dict[str, int] | None=None, guaranteed_lower_ranges_by_slot: dict[str, list[tuple[int, int]]] | None=None, local_revision_slots: set[str] | None=None) -> dict[str, set[tuple[str, str]]]:
    ordered_keys = sorted(anchors, key=lambda key: _pending_anchor_order(key, anchors))
    for slot, aid in ordered_keys:
        manifests[slot][aid].pop('playback_owner_anchor_id', None)
    minimum_by_anchor = {key: min(visual_anchor_minimum_us(anchors[key]), 800000 if anchor_allows_food_fast_cut(anchors[key]) else 1000000) for key in ordered_keys}
    maximum_independent_by_anchor = maximum_independent_by_anchor or {}
    minimum_independent_by_anchor = minimum_independent_by_anchor or {}
    preserved_candidate_ids_by_anchor = preserved_candidate_ids_by_anchor or {}
    canonical_playback_instances_by_anchor = canonical_playback_instances_by_anchor or {}
    local_revision_slots = local_revision_slots or set()
    suggested = {key: list(dict.fromkeys(allowlist[key[0]][key[1]])) for key in ordered_keys}
    rows_by_key = {key: {str(row['visual_candidate_id']): row for row in ranked.get(key, [])} for key in ordered_keys}
    candidate_order: dict[tuple[str, str], list[str]] = {}
    for key in ordered_keys:
        candidate_order[key] = list(dict.fromkeys([*suggested[key], *(str(row['visual_candidate_id']) for row in ranked.get(key, []))]))
    original_candidate_order = copy.deepcopy(candidate_order)
    original_suggested = copy.deepcopy(suggested)
    minimum_visible = int(visible_shot_duration_contract()['target_min_us'])
    maximum_visible = int(visible_shot_duration_contract()['target_max_us'])
    maximum_shared_playback_visible = picture_display_capacity_us(maximum_visible)
    playback_followers: dict[tuple[str, str], tuple[str, str]] = {}
    for previous, current in zip(ordered_keys, ordered_keys[1:]):
        if current in playback_followers or preserved_candidate_ids_by_anchor.get(current):
            continue
        previous_anchor, current_anchor = (anchors[previous], anchors[current])
        previous_independent = {candidate_id for candidate_id in candidate_order[previous] if not rows_by_key[previous].get(candidate_id, {}).get('canonical_aroll')}
        current_independent = {candidate_id for candidate_id in candidate_order[current] if not rows_by_key[current].get(candidate_id, {}).get('canonical_aroll')}
        shared_canonical_instances = canonical_playback_instances_by_anchor.get(previous, set()) & canonical_playback_instances_by_anchor.get(current, set())
        program_owned_carrier_continuation = bool(shared_canonical_instances) and (str(previous_anchor.get('voice_mode', '')) == 'original' and str(current_anchor.get('voice_mode', '')) == 'original' and (int(maximum_independent_by_anchor.get(current, len(current_independent))) == 0) or (previous_independent and previous_independent == current_independent))
        previous_owner = playback_followers.get(previous, previous)
        shared_independent = previous_independent & current_independent
        previous_duration_us = int(previous_anchor['timeline_end_us']) - int(previous_anchor['timeline_start_us'])
        current_duration_us = int(current_anchor['timeline_end_us']) - int(current_anchor['timeline_start_us'])
        subminimum_shared_semantics = bool(shared_independent and (previous_duration_us < minimum_by_anchor[previous] or current_duration_us < minimum_by_anchor[current]))
        original_insert_window = str(previous_anchor.get('voice_mode', '')) == 'original' and str(current_anchor.get('voice_mode', '')) == 'original' and any((int(maximum_independent_by_anchor.get(member, 0)) > 0 or int(minimum_independent_by_anchor.get(member, 0)) > 0 for member in (previous_owner, previous, current)))
        if subminimum_shared_semantics and previous in playback_followers and (int(current_anchor['timeline_end_us']) - int(previous_anchor['timeline_start_us']) <= maximum_shared_playback_visible) and (int(current_anchor['timeline_end_us']) - int(anchors[previous_owner]['timeline_start_us']) > maximum_shared_playback_visible):
            old_owner = playback_followers.pop(previous)
            manifests[previous[0]][previous[1]].pop('playback_owner_anchor_id', None)
            remaining_members = [old_owner, *[follower for follower, owner in playback_followers.items() if owner == old_owner]]
            old_owner_candidates = set(original_candidate_order[old_owner])
            for member in remaining_members[1:]:
                old_owner_candidates &= set(original_candidate_order[member])
            candidate_order[old_owner] = [candidate_id for candidate_id in original_candidate_order[old_owner] if candidate_id in old_owner_candidates]
            suggested[old_owner] = [candidate_id for candidate_id in original_suggested[old_owner] if candidate_id in old_owner_candidates]
            previous_owner = previous
        merged_sources = {}
        merged_candidates = set(candidate_order[previous_owner]) & shared_independent
        for candidate_id in merged_candidates:
            row = rows_by_key[previous_owner].get(candidate_id, {})
            for source, left, right in row.get('physical_source_ranges', []):
                merged_sources.setdefault(str(source).replace('\\', '/').casefold(), []).append((int(left), int(right)))
        from scripts.aheng_visual_repetition import merged_ranges
        merged_capacity_us = sum((picture_display_capacity_us(right - left) for ranges in merged_sources.values() for left, right in merged_ranges(ranges)))
        merged_duration_us = int(current_anchor['timeline_end_us']) - int(anchors[previous_owner]['timeline_start_us'])
        if previous[0] == current[0] and (program_owned_carrier_continuation or merged_capacity_us >= merged_duration_us) and (int(previous_anchor['timeline_end_us']) == int(current_anchor['timeline_start_us'])) and (str(previous_anchor.get('event_id', '')) == str(current_anchor.get('event_id', ''))) and (not original_insert_window or subminimum_shared_semantics) and (program_owned_carrier_continuation or (previous_independent and (previous_independent == current_independent or previous_duration_us < minimum_by_anchor[previous]) and (current_duration_us < 2 * int(visual_anchor_minimum_us(current_anchor)) or previous_duration_us < minimum_by_anchor[previous]) and (int(current_anchor['timeline_end_us']) - int(anchors[previous_owner]['timeline_start_us']) <= maximum_shared_playback_visible))) and (not revision_anchor_food_requirement(current_anchor) or previous_duration_us < minimum_by_anchor[previous]) and (subminimum_shared_semantics or not visual_content_groups(str(current_anchor.get('text', ''))) or (not visual_content_groups(str(previous_anchor.get('text', '')))) or (visual_content_groups(str(current_anchor.get('text', ''))) == visual_content_groups(str(previous_anchor.get('text', ''))))):
            owner = previous_owner
            if subminimum_shared_semantics:
                owner_candidates = set(candidate_order[owner]) & shared_independent
                candidate_order[owner] = [candidate_id for candidate_id in candidate_order[owner] if candidate_id in owner_candidates]
                suggested[owner] = [candidate_id for candidate_id in suggested[owner] if candidate_id in owner_candidates]
            playback_followers[current] = owner
            manifests[current[0]][current[1]]['playback_owner_anchor_id'] = owner[1]
    followers_by_owner: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for follower, owner in playback_followers.items():
        followers_by_owner.setdefault(owner, []).append(follower)
    assigned: dict[tuple[str, str], list[str]] = {key: [] for key in ordered_keys}
    for key, candidate_ids in preserved_candidate_ids_by_anchor.items():
        if key not in assigned:
            continue
        for candidate_id in candidate_ids:
            if candidate_id not in rows_by_key[key]:
                raise StageContractError(f'{key[0]}: {key[1]}REDACTED_27{candidate_id}REDACTED_28')
            assigned[key].append(candidate_id)
    canonical_occurrences: dict[str, list[tuple[str, str]]] = {}
    for key in ordered_keys:
        if key in playback_followers:
            continue
        for candidate_id in suggested[key]:
            if rows_by_key[key].get(candidate_id, {}).get('canonical_aroll'):
                canonical_occurrences.setdefault(candidate_id, []).append(key)
    for candidate_id, keys in canonical_occurrences.items():
        if len(keys) == 1 or _is_formal_canonical_continuation(candidate_id, keys, anchors, ranked):
            for key in keys:
                assigned[key].append(candidate_id)
    try:
        from .aheng_interval_binding import bind_source_intervals
    except ImportError:
        from aheng_interval_binding import bind_source_intervals
    maximum = int(visible_shot_duration_contract()['target_max_us'])
    groups = []
    for key in ordered_keys:
        if key in playback_followers:
            continue
        anchor = anchors[key]
        end = max([int(anchor['timeline_end_us']), *[int(anchors[f]['timeline_end_us']) for f in followers_by_owner.get(key, [])]])
        duration = end - int(anchor['timeline_start_us'])
        original = str(anchor.get('voice_mode', '')) == 'original'
        program_owned_carrier = original and bool(canonical_playback_instances_by_anchor.get(key)) and any((int(left) < end and int(right) > int(anchor['timeline_start_us']) for left, right in (guaranteed_lower_ranges_by_slot or {}).get(key[0], [])))
        canonical = [cid for cid in assigned[key] if rows_by_key[key][cid].get('canonical_aroll')]
        required = [cid for cid in assigned[key] if cid not in canonical]
        hard_minimum_us = _effective_visual_hard_minimum_us(duration, 33334 if anchor.get('timing_source') == 'authored_visual_segment_not_speech' else 800000 if anchor_allows_food_fast_cut(anchor) else 1000000)
        if required and (not anchor.get('user_requirements')):
            required = []
        if program_owned_carrier:
            base_minimum_count = sum((int(minimum_independent_by_anchor.get(member, 0)) for member in [key, *followers_by_owner.get(key, [])]))
            minimum_count = sum((max(int(minimum_independent_by_anchor.get(member, 0)), int(maximum_independent_by_anchor.get(member, 0))) for member in [key, *followers_by_owner.get(key, [])]))
        else:
            base_minimum_count = max(int(minimum_independent_by_anchor.get(key, 0)), len(required), 1)
            if not anchor.get('user_requirements'):
                feasible_count = max(1, duration // hard_minimum_us)
                base_minimum_count = min(base_minimum_count, feasible_count)
            minimum_count = base_minimum_count
        paragraph_options = anchor.get('semantic_paragraph_options')
        character_carrier_option_ids = [str(option.get('visual_option_id', '')) for row in rows_by_key[key].values() if row.get('character_speaker_carrier') is True for option in row.get('physical_source_options', []) if str(option.get('visual_option_id', ''))]
        if paragraph_options is not None and character_carrier_option_ids:
            paragraph_options = list(dict.fromkeys([*paragraph_options, *character_carrier_option_ids]))
        groups.append({'key': key, 'start_us': int(anchor['timeline_start_us']), 'duration_us': duration, 'cover_full': not program_owned_carrier, 'action_highlight': copy.deepcopy(anchor.get('action_highlight')), 'action_candidate_ids': list(anchor.get('required_visual_candidate_ids', [])), 'preserved_visible_source_ranges': copy.deepcopy(anchor.get('preserved_visible_source_ranges', [])), 'carrier_backed': program_owned_carrier, 'local_revision_scope': key[0] in local_revision_slots, 'minimum_us': minimum_by_anchor[key], 'hard_minimum_us': hard_minimum_us, 'minimum_count': minimum_count, 'base_minimum_count': base_minimum_count, 'required': required, 'paragraph_options': paragraph_options, 'subject_options': [subject for member in [key, *followers_by_owner.get(key, [])] for subject in anchors[member].get('semantic_visual_coverage', [])], 'rows': [{**rows_by_key[key][cid], 'semantic_relevance': rows_by_key[key][cid].get('semantic_relevance') if 'semantic_relevance' in rows_by_key[key][cid] else _anchor_candidate_binding_rank(visual_subject_text(str(anchor.get('text', ''))), rows_by_key[key][cid])} for cid in candidate_order[key] if cid in rows_by_key[key] and (not rows_by_key[key][cid].get('canonical_aroll'))]})
        assigned[key] = canonical
    original_groups = groups
    groups = []
    packaging_groups = {}
    for group in original_groups:
        windows = sorted(anchors[group['key']].get('packaging_visual_windows', []), key=lambda row: (row['start_us'], row['end_us']))
        if not windows:
            groups.append(group)
            continue
        cursor = group['start_us']
        finish = cursor + group['duration_us']
        parts = []
        for window in windows:
            if window['start_us'] < cursor:
                raise StageContractError('REDACTED_29')
            if cursor < window['start_us']:
                parts.append((cursor, window['start_us'], None))
            parts.append((window['start_us'], window['end_us'], window))
            cursor = window['end_us']
        if cursor < finish:
            parts.append((cursor, finish, None))
        children = []
        for index, (left, right, window) in enumerate(parts):
            key = (group['key'][0], group['key'][1] + f'REDACTED_30{index}')
            child = {**group, 'key': key, 'start_us': left, 'duration_us': right - left, 'minimum_count': 1, 'base_minimum_count': 1, 'hard_minimum_us': min(int(group.get('hard_minimum_us', 1000000)), right - left), 'required': [], 'subject_options': [], 'packaging_window': window, 'parent_key': group['key']}
            if window is not None:
                child['cover_full'] = True
                child['carrier_backed'] = False
                allowed = set(window['visual_option_ids'])
                rows = []
                for row in group['rows']:
                    options = [o for o in row['physical_source_options'] if o['visual_option_id'] in allowed]
                    if options:
                        rows.append({**row, 'physical_source_options': options, 'physical_source_ranges': [o['source_range'] for o in options]})
                child['rows'] = rows
                child['paragraph_options'] = list(allowed)
                child['required'] = [rows[0]['visual_candidate_id']] if rows else []
            groups.append(child)
            children.append(child)
        demonstration_ids = {row['visual_candidate_id'] for child in children if child['packaging_window'] is not None for row in child['rows']}
        remaining_required = [cid for cid in group['required'] if cid not in demonstration_ids]
        free_child = next((child for child in children if child['packaging_window'] is None), None)
        if remaining_required and free_child is None:
            raise StageContractError('REDACTED_31')
        if free_child is not None:
            free_child['required'] = remaining_required
            free_child['subject_options'] = group['subject_options']
        packaging_groups[group['key']] = children
    try:
        placements = bind_source_intervals(groups, maximum, occupied_source_plays or (), original_source_plays or (), visual_history=visual_history or (), minimum_visible_duration_by_slot=minimum_visible_duration_by_slot or {}, guaranteed_lower_ranges_by_slot=guaranteed_lower_ranges_by_slot or {})
    except StageContractError as exc:
        certificate = getattr(exc, 'certificate', None)
        if certificate:
            for child in groups:
                slot, aid = child['key']
                gap = certificate.get('local_visual_gaps', {}).get(slot, {}).get(aid)
                if gap is None or child.get('parent_key') is None:
                    continue
                if child.get('packaging_window') is not None:
                    window = child['packaging_window']
                    raise StageContractError(f"{slot}REDACTED_32{window['visual_candidate_id']}REDACTED_33{window['start_us']}REDACTED_25{window['end_us']}REDACTED_34") from exc
                parent = child['parent_key'][1]
                gaps = certificate['local_visual_gaps'][slot]
                gaps[parent] = gaps.pop(aid)
                for occupied in gap.get('occupied_source_ranges', []):
                    occupied['selection_anchor_ids'] = list(dict.fromkeys((next((g['parent_key'][1] for g in groups if g['key'] == (slot, owner) and g.get('parent_key')), owner) for owner in occupied.get('selection_anchor_ids', []))))
        raise
    for parent, children in packaging_groups.items():
        plays = []
        for child in children:
            current = placements.pop(child['key'])
            for play in current:
                play['semantic_window_us'] = [child['start_us'], child['start_us'] + child['duration_us']]
            if child['packaging_window'] is not None and current:
                current[0]['required_start_before_us'] = child['start_us']
                current[-1]['required_end_after_us'] = child['start_us'] + child['duration_us']
            plays.extend(current)
        placements[parent] = plays
    normalized = {}
    for key in ordered_keys:
        if key in playback_followers:
            allowlist[key[0]][key[1]] = []
            continue
        plays = placements[key]
        assigned[key].extend((play['visual_candidate_id'] for play in plays))
        manifests[key[0]][key[1]]['bound_source_placements'] = plays
        durations = {}
        for play in plays:
            durations.setdefault(play['visual_candidate_id'], []).append(play['duration_us'])
        manifests[key[0]][key[1]]['capacity_duration_hints_us'] = durations
        allowlist[key[0]][key[1]] = assigned[key]
        for cid in assigned[key]:
            normalized.setdefault(cid, set()).add(key)
    return normalized

def _arrangement_binding_identity(decisions, options):
    return json.dumps([[slot, aid, [[shot['visual_option_id'], shot.get('source_start_us'), shot.get('composition'), options[shot['visual_option_id']]['source_start_us'], options[shot['visual_option_id']]['source_end_us']] for shot in row.get('selected_shots', []) if not str(options[shot['visual_option_id']]['source_slice_basis']).startswith('REDACTED_22')]] for slot, rows in sorted(decisions.items()) for aid, row in sorted(rows.items()) if any((not str(options[s['visual_option_id']]['source_slice_basis']).startswith('REDACTED_22') for s in row.get('selected_shots', [])))], sort_keys=True, ensure_ascii=False)

def _pending_options_without_fixed_prefixes(slots, artifacts, options_by_slot, fixed):
    try:
        from scripts.aheng_visible_arrangement import fixed_binding_source_prefixes
        from scripts.aheng_visual_options import visual_option_region_id
    except ImportError:
        from aheng_visible_arrangement import fixed_binding_source_prefixes
        from aheng_visual_options import visual_option_region_id
    by_id = {row['visual_option_id']: row for rows in options_by_slot.values() for row in rows}
    shareable = catalog_food_reuse_candidates(artifacts.get('__joint__', {}))
    prefixes = fixed_binding_source_prefixes(slots, artifacts, fixed, by_id)
    if not prefixes:
        return copy.deepcopy(options_by_slot)
    occupied = [{'slot': row['slot'], 'role': 'proof', 'source_id': row['source_id'], 'visual_candidate_id': row['run']['candidate'], 'source_start_us': row['run']['selected_source_start_us'], 'source_end_us': row['run']['selected_source_start_us'] + row['run']['minimum_visible_us']} for row in prefixes]
    result = {}
    for slot in slots:
        exclusive = [row for row in occupied if row['slot'] != slot]
        fixed_rows = fixed.get(slot, {})
        fixed_ids = {oid for decision in fixed_rows.values() for oid in _selected_option_ids(decision)}
        anchors = {row['anchor_id']: row for row in artifacts[slot]['semantic_time_anchors']}
        rows = []
        for option in options_by_slot[slot]:
            if option['visual_option_id'] in fixed_ids:
                rows.append(copy.deepcopy(option))
                continue
            if str(option.get('source_slice_basis', '')).startswith('REDACTED_22'):
                rows.append(copy.deepcopy(option))
                continue
            pending = [aid for aid in option.get('semantic_anchor_ids', []) if aid not in fixed_rows]
            if not pending:
                continue
            free = _free_source_ranges(option['source_id'], [(option['source_start_us'], option['source_end_us'])], [r for r in exclusive if not cross_slot_aroll_reuse_allowed({'slot': slot, 'visual_candidate_id': option['visual_candidate_id']}, r, shareable)])
            for start, end in free:
                eligible = [aid for aid in pending if max(end - start, preserved_playback_capacity_us(anchors[aid], option['source_id'], option['visual_candidate_id'], start, end)) >= visual_anchor_minimum_us(anchors[aid])]
                if not eligible:
                    continue
                row = copy.deepcopy(option)
                row.update(source_start_us=start, source_end_us=end, evidence_source_start_us=start, evidence_source_end_us=end, semantic_anchor_ids=eligible, visual_option_id=visual_option_region_id(slot, False, option['evidence_id'], start, end))
                rows.append(row)
        result[slot] = rows
    return result

def _bind_semantic_picture_sources(slots: list[str], visual_options: dict[str, dict[str, Any]], fixed_decisions: dict[str, dict[str, Any]] | None=None, *, options_by_slot: dict[str, list[dict[str, Any]]], semantic_matches: dict[str, dict[str, list[str]]], reserved_sources: list[dict[str, Any]] | None=None, minimum_independent_by_anchor: dict[tuple[str, str], int] | None=None, prefer_food_closeups: bool=False) -> dict[str, Any]:
    option_by_id = {row['visual_option_id']: row for rows in options_by_slot.values() for row in rows}

    def selected_candidates(decision: dict[str, Any]) -> list[str]:
        return [option_by_id[oid]['visual_candidate_id'] for oid in _selected_option_ids(decision) if oid in option_by_id]
    allowlist: dict[str, dict[str, list[str]]] = {}
    manifest_slots: dict[str, Any] = {}
    ranked_pending: dict[tuple[str, str], list[dict[str, Any]]] = {}
    pending_anchors: dict[tuple[str, str], dict[str, Any]] = {}
    original_binding_ceiling: dict[tuple[str, str], int] = {}
    local_physical_gaps: dict[str, dict[str, Any]] = {}
    fixed_decisions = fixed_decisions or {}
    minimum_independent_by_anchor = minimum_independent_by_anchor or {}
    preserved_candidate_ids_by_anchor: dict[tuple[str, str], list[str]] = {}
    for slot in slots:
        for anchor in visual_options[slot]['semantic_time_anchors']:
            required = anchor.get('required_visual_candidate_ids', [])
            if required and anchor['anchor_id'] not in fixed_decisions.get(slot, {}):
                key = (slot, anchor['anchor_id'])
                preserved_candidate_ids_by_anchor[key] = list(dict.fromkeys([*preserved_candidate_ids_by_anchor.get(key, []), *required]))
    observed_candidate_catalog = visual_options['__joint__']['candidate_catalog']
    shareable = catalog_food_reuse_candidates(visual_options['__joint__'])
    if reserved_sources is None:
        reserved_sources = []
    reserved_sources = [*reserved_sources, *visual_options['__joint__'].get('predecessor_visual_reservations', [])]
    for slot in slots:
        event_modes = {str(row.get('delivery_event_id', '')): str(row.get('mode', '')) for row in visual_options[slot].get('audio_segments', []) if isinstance(row, dict)}
        tts_event_ids = {event_id for event_id, mode in event_modes.items() if mode == 'tts'}
        candidate_rows: dict[str, dict[str, Any]] = {}
        for option in options_by_slot[slot]:
            if option['source_slice_basis'].startswith('REDACTED_22'):
                continue
            candidate_id = option['visual_candidate_id']
            priority, content_class = candidate_broll_content_priority(observed_candidate_catalog[candidate_id])
            row = candidate_rows.setdefault(candidate_id, {'visual_candidate_id': candidate_id, 'source_id': option['source_id'], 'cross_slot_food_reuse': candidate_id in shareable, 'broll_content_priority': priority, 'broll_content_class': content_class, 'face_visibility': observed_candidate_catalog[candidate_id].get('face_visibility'), 'food_framing': copy.deepcopy(option.get('food_framing')), 'source_dimensions': copy.deepcopy(option.get('source_dimensions')), 'visual_repetition_key': list(option.get('visual_repetition_key') or [option['source_id']]), 'canonical_aroll': False, 'character_speaker_carrier': option.get('character_speaker_carrier') is True})
            if option.get('character_speaker_carrier') is True:
                row['character_speaker_carrier'] = True
            option_priority = int(option.get('broll_content_priority', 99))
            if option_priority < row['broll_content_priority']:
                row['broll_content_priority'] = option_priority
                row['broll_content_class'] = option['broll_content_class']
        slot_allowlist: dict[str, list[str]] = {}
        slot_manifest: dict[str, Any] = {}
        anchors = sorted([row for row in visual_options[slot].get('semantic_time_anchors', []) if isinstance(row, dict)], key=lambda row: (int(row.get('timeline_start_us', -1)), str(row.get('anchor_id', ''))))
        maximum_visible_us = int(visible_shot_duration_contract()['target_max_us'])
        maximum_independent_us_by_anchor: dict[str, int] = {}
        for option in options_by_slot[slot]:
            if str(option.get('source_slice_basis', '')).startswith('REDACTED_22'):
                continue
            usable_us = min(maximum_visible_us, max(0, int(option.get('source_end_us', 0)) - int(option.get('source_start_us', 0))))
            for anchor_id in option.get('semantic_anchor_ids', []):
                anchor_id = str(anchor_id)
                if str(option.get('visual_candidate_id', '')) not in set(semantic_matches.get(slot, {}).get(anchor_id, [])):
                    continue
                maximum_independent_us_by_anchor[anchor_id] = max(maximum_independent_us_by_anchor.get(anchor_id, 0), usable_us)
        original_broll_limits = _original_event_broll_limits(anchors, {}, maximum_visible_us=maximum_visible_us, voice_mode_by_event=event_modes, maximum_independent_us_by_anchor=maximum_independent_us_by_anchor)
        for anchor in anchors:
            anchor_id = str(anchor.get('anchor_id', ''))
            anchor_text = str(anchor.get('text', ''))
            voice_mode = str(anchor.get('voice_mode', ''))
            if voice_mode not in {'original', 'tts', 'mixed'}:
                voice_mode = 'tts' if str(anchor.get('event_id', '')) in tts_event_ids else 'original'
            tts_anchor = voice_mode != 'original'
            fixed_ids = selected_candidates(fixed_decisions.get(slot, {}).get(anchor_id, {}))
            if fixed_ids:
                if set(anchor.get('required_visual_candidate_ids', [])) - set(fixed_ids):
                    raise VisualSelectionGap(slot, [anchor_id], 'REDACTED_35')
                slot_allowlist[anchor_id] = list(fixed_ids)
                slot_manifest[anchor_id] = {'reused': True, 'bound_candidate_ids': slot_allowlist[anchor_id]}
                continue
            duration = int(anchor['timeline_end_us']) - int(anchor['timeline_start_us'])
            minimum = visual_anchor_minimum_us(anchor)
            maximum = maximum_visible_us
            canonical_visible_ranges = _canonical_visible_ranges(anchor, options_by_slot[slot])
            canonical_visible_us = sum((right - left for left, right in canonical_visible_ranges)) if not tts_anchor else 0
            independent_coverage_anchor = tts_anchor or canonical_visible_us == 0
            program_owned_lower = not tts_anchor and resolve_visual_layout(visual_options[slot].get('visual_layout'), default=DUAL_TRACK) == DUAL_TRACK and bool(visual_options[slot].get('canonical_lower_track'))
            limit = original_broll_limits.get(anchor_id, 0) if not tts_anchor else max(NORMAL_VISUAL_CANDIDATES_PER_ANCHOR, (duration + maximum - 1) // maximum)
            if anchor.get('action_highlight'):
                limit = 1
            matched = set(semantic_matches.get(slot, {}).get(anchor_id, []))
            matched.update((str(value) for value in anchor.get('required_visual_candidate_ids', []) if str(value)))
            character_carriers = {str(option.get('visual_candidate_id', '')) for option in options_by_slot[slot] if tts_anchor and option.get('character_speaker_carrier') is True and (anchor_id in option.get('semantic_anchor_ids', []))}
            eligible = matched | character_carriers
            legal = []
            preferred_options = {option_id: index for index, option_id in enumerate(anchor.get('semantic_preferred_picture_options', []))}
            for row in candidate_rows.values():
                if row['visual_candidate_id'] not in eligible or row['canonical_aroll']:
                    continue
                approved_options = [option for option in options_by_slot[slot] if option['visual_candidate_id'] == row['visual_candidate_id'] and anchor_id in option['semantic_anchor_ids'] and (not option['source_slice_basis'].startswith('REDACTED_22')) and (option['source_end_us'] > option['source_start_us'])]
                if not approved_options:
                    continue
                source_window = anchor.get('source_window')
                if source_window:
                    if row['visual_candidate_id'] != source_window['candidate_id']:
                        continue
                    approved_options = [{**option, 'source_start_us': max(option['source_start_us'], source_window['source_start_us']), 'source_end_us': min(option['source_end_us'], source_window['source_end_us'])} for option in approved_options if option['source_id'] == source_window['source_id'] and max(option['source_start_us'], source_window['source_start_us']) < min(option['source_end_us'], source_window['source_end_us'])]
                    if not approved_options:
                        continue
                if preferred_options:
                    approved_options.sort(key=lambda option: preferred_options.get(option['visual_option_id'], len(preferred_options)))
                ranges = [[option['source_id'], option['source_start_us'], option['source_end_us']] for option in approved_options]
                exact_semantic_match = row['visual_candidate_id'] in matched
                legal.append({**row, 'semantic_anchor_ids': {anchor_id}, 'exact_semantic_match': exact_semantic_match, **({'model_picture_priority': min((preferred_options.get(option['visual_option_id'], len(preferred_options)) for option in approved_options))} if preferred_options else {}), 'available_duration_us': max((right - left for _, left, right in ranges)), 'physical_source_ranges': ranges, 'physical_source_options': [{'visual_option_id': option['visual_option_id'], 'source_range': source_range} for option, source_range in zip(approved_options, ranges)]})
            if limit and (not legal) and independent_coverage_anchor:
                local_physical_gaps.setdefault(slot, {})[anchor_id] = {'reason': 'REDACTED_36', 'text': anchor.get('text', ''), 'minimum_visible_us': minimum, 'approved_source_options': [{key: option[key] for key in ('visual_option_id', 'visual_candidate_id', 'source_id', 'source_start_us', 'source_end_us')} for option in options_by_slot[slot] if option['visual_candidate_id'] in matched and anchor_id in option['semantic_anchor_ids'] and (not option['source_slice_basis'].startswith('REDACTED_22'))]}
                continue
            named_food_matches = {row['visual_candidate_id']: observed_named_food_matches(anchor_text, observed_candidate_catalog[row['visual_candidate_id']]) for row in legal}
            if prefer_food_closeups:
                named_picture_options = set(anchor.get('named_food_picture_options', []))
                named = [row for row in legal if named_food_matches[row['visual_candidate_id']] or any((option['visual_option_id'] in named_picture_options for option in row['physical_source_options']))]
                if named:
                    legal = named
            relevance = {row['visual_candidate_id']: (1 if row.get('exact_semantic_match') else 0, len(named_food_matches[row['visual_candidate_id']]), *((int(row.get('broll_content_class') == 'food_or_dish_action' and row.get('face_visibility') == 'not_visible_in_observation'),) if prefer_food_closeups else ())) for row in legal}
            ranked = sorted(legal, key=lambda row: _semantic_picture_binding_sort_key(row, relevance, preferred_options))
            ranked_for_capacity = _choose_diverse_candidates(ranked, len(ranked), relevance=relevance)
            ranked_pending[slot, anchor_id] = [{**row, 'semantic_relevance': relevance[row['visual_candidate_id']]} for row in ranked_for_capacity]
            pending_anchors[slot, anchor_id] = anchor
            selected = _choose_diverse_candidates(ranked_for_capacity, limit, relevance=relevance) if limit else []

            def capacity(rows: list[dict[str, Any]]) -> int:
                return sum((picture_display_capacity_us(row['available_duration_us']) for row in rows))
            selected_ids_set = {row['visual_candidate_id'] for row in selected}
            for row in ranked_for_capacity:
                enough = capacity(selected) + canonical_visible_us >= duration
                if enough:
                    break
                if row['visual_candidate_id'] in selected_ids_set:
                    continue
                selected.append(row)
                selected_ids_set.add(row['visual_candidate_id'])
            if independent_coverage_anchor and (not selected):
                raise StageContractError(f'{slot}: {anchor_id}REDACTED_37')
            selected_ids = [str(row['visual_candidate_id']) for row in selected]
            if not independent_coverage_anchor or program_owned_lower:
                original_binding_ceiling[slot, anchor_id] = max(limit, len(selected_ids))
            slot_allowlist[anchor_id] = selected_ids
            slot_manifest[anchor_id] = {'bound_shot_count': len(selected_ids), 'bound_candidate_ids': selected_ids, 'available_first_use_duration_us': capacity(selected)}
        allowlist[slot] = slot_allowlist
        manifest_slots[slot] = slot_manifest
    initial_binding_requirement_by_anchor = dict(original_binding_ceiling)
    if local_physical_gaps:
        raise JointBindingGap({'failure_kind': 'direct_binding_physical_gap', 'message': 'REDACTED_38', 'material_set_infeasible_proven': False, 'local_visual_gaps': local_physical_gaps})
    if pending_anchors:
        try:
            from .aheng_visible_arrangement import allowed_lower_reveal_ranges
        except ImportError:
            from aheng_visible_arrangement import allowed_lower_reveal_ranges
        minimum_visible_duration_by_slot = {}
        guaranteed_lower_ranges_by_slot = {}
        try:
            from .aheng_visual_repetition import repetition_report, merged_ranges, uncovered_ranges
        except ImportError:
            from aheng_visual_repetition import repetition_report, merged_ranges, uncovered_ranges
        visible_lower_source_reservations = []
        for slot in slots:
            guaranteed_lower = allowed_lower_reveal_ranges(visual_options[slot], options_by_slot[slot], fixed_decisions.get(slot, {}), pending=False)
            preserved_ranges = [(int(row['timeline_start_us']), int(row['timeline_end_us'])) for row in visual_options[slot].get('visual_revision', {}).get('preserved_intervals', [])]
            guaranteed_covered = merged_ranges([*guaranteed_lower, *preserved_ranges])
            guaranteed_lower_ranges_by_slot[slot] = guaranteed_covered
            variable_lower_windows = [(int(anchor['timeline_start_us']), int(anchor['timeline_end_us'])) for (owner, aid), anchor in pending_anchors.items() if owner == slot and anchor.get('voice_mode') == 'original' and (original_binding_ceiling.get((owner, aid), 0) > 0) and any((not str(option.get('source_slice_basis', '')).startswith('REDACTED_22') and aid in option.get('semantic_anchor_ids', []) and (option.get('visual_candidate_id') in allowlist[slot].get(aid, [])) for option in options_by_slot[slot]))]
            for lower in visual_options[slot].get('canonical_lower_track', []):
                for visible_start, visible_end in guaranteed_covered:
                    left = max(visible_start, int(lower['timeline_start_us']))
                    right = min(visible_end, int(lower['timeline_end_us']))
                    if left >= right:
                        continue
                    for fixed_left, fixed_right in uncovered_ranges(left, right, variable_lower_windows):
                        mapping = slice_source_timeline_mapping(lower, fixed_left, fixed_right)
                        visible_lower_source_reservations.append({'slot': slot, 'role': 'speaker_anchor', 'source_id': str(lower['source_id']), 'source_start_us': int(mapping['source_start_us']), 'source_end_us': int(mapping['source_end_us']), 'visual_candidate_id': str(lower['visual_candidate_id'])})
            uncovered_lower_us = int(visual_options[slot]['audio_duration_us']) - sum((right - left for left, right in guaranteed_covered))
            lower_repetition = repetition_report({'visual_program': {'spans': [{**copy.deepcopy(row), 'role': 'speaker_anchor'} for row in visual_options[slot].get('canonical_lower_track', [])]}})
            repetition_relief_us = max(0, sum((b - a for left, right in lower_repetition['repeated_timeline_ranges_us'] for a, b in uncovered_ranges(left, right, preserved_ranges))))
            minimum_visible_duration_by_slot[slot] = max(uncovered_lower_us, repetition_relief_us)
        canonical_playback_instances_by_anchor: dict[tuple[str, str], set[str]] = {}
        for slot, options in options_by_slot.items():
            for option in options:
                if not str(option.get('source_slice_basis', '')).startswith('REDACTED_22'):
                    continue
                playback_instance_id = str(option.get('playback_instance_id', '')).strip()
                if not playback_instance_id:
                    visual_option_id = str(option.get('visual_option_id', '')).strip()
                    if not visual_option_id:
                        continue
                    playback_instance_id = 'REDACTED_39' + visual_option_id
                for anchor_id in option.get('semantic_anchor_ids', []):
                    key = (str(slot), str(anchor_id))
                    if key in pending_anchors:
                        canonical_playback_instances_by_anchor.setdefault(key, set()).add(playback_instance_id)
        _normalize_pending_candidate_ownership(pending_anchors, allowlist, ranked_pending, manifest_slots, original_source_plays=[row for slot in slots for row in visual_options[slot].get('canonical_lower_track', []) if row.get('carrier_kind') == 'original_event_carrier'], occupied_source_plays=[*reserved_sources, *visible_lower_source_reservations], visual_history=visual_options['__joint__'].get('predecessor_visual_history', []), maximum_independent_by_anchor=original_binding_ceiling, minimum_independent_by_anchor=minimum_independent_by_anchor, preserved_candidate_ids_by_anchor=preserved_candidate_ids_by_anchor, canonical_playback_instances_by_anchor=canonical_playback_instances_by_anchor, minimum_visible_duration_by_slot=minimum_visible_duration_by_slot, guaranteed_lower_ranges_by_slot=guaranteed_lower_ranges_by_slot, local_revision_slots={slot for slot in slots if visual_options[slot].get('visual_revision')})
        for key in original_binding_ceiling:
            original_binding_ceiling[key] = max(original_binding_ceiling[key], len(allowlist[key[0]][key[1]]))

        def required_bound_instances(key: tuple[str, str]) -> int:
            anchor = pending_anchors[key]
            if anchor.get('action_highlight'):
                return 1
            duration = int(anchor['timeline_end_us']) - int(anchor['timeline_start_us'])
            maximum_display_us = picture_display_capacity_us(maximum_visible_us)
            minimum_runs = (duration + maximum_display_us - 1) // maximum_display_us
            base = initial_binding_requirement_by_anchor.get(key)
            if str(anchor.get('voice_mode', '')) == 'original' and canonical_playback_instances_by_anchor.get(key):
                base = 0
            elif base is None:
                base = max(NORMAL_VISUAL_CANDIDATES_PER_ANCHOR, minimum_runs)
            return max(0, int(base), int(minimum_independent_by_anchor.get(key, 0)))
        assigned_duration = {}
        for key in pending_anchors:
            slot, aid = key
            current_ids = list(allowlist[slot][aid])
            independent_options_by_candidate = {candidate_id: [option for option in options_by_slot[slot] if str(option.get('visual_candidate_id', '')) == candidate_id and aid in option.get('semantic_anchor_ids', []) and (not str(option.get('source_slice_basis', '')).startswith('REDACTED_22'))] for candidate_id in current_ids}
            canonical_candidate_ids = {candidate_id for candidate_id in current_ids if any((str(option.get('visual_candidate_id', '')) == candidate_id and aid in option.get('semantic_anchor_ids', []) and str(option.get('source_slice_basis', '')).startswith('REDACTED_22') for option in options_by_slot[slot]))}
            missing_executable = {candidate_id for candidate_id in current_ids if not independent_options_by_candidate[candidate_id] and candidate_id not in canonical_candidate_ids}
            if missing_executable:
                raise StageContractError(f'{slot}: {aid}REDACTED_40{sorted(missing_executable)}')
            for candidate_id, option in _bound_candidate_options(aid, current_ids, options_by_slot[slot], manifest_slots[slot].get(aid, {})):
                if str(option.get('source_slice_basis', '')).startswith('REDACTED_22'):
                    continue
                assigned_duration.setdefault(key, {})[candidate_id] = max(assigned_duration.get(key, {}).get(candidate_id, 0), min(maximum_visible_us, int(option['source_end_us']) - int(option['source_start_us'])))
        for slot, aid in pending_anchors:
            current_ids = list(allowlist[slot][aid])
            final_ids = current_ids
            required_instances = required_bound_instances((slot, aid))
            if not manifest_slots[slot][aid].get('playback_owner_anchor_id') and len(final_ids) < required_instances:
                raise StageContractError(f'{slot}: {aid}REDACTED_41{required_instances}REDACTED_42{final_ids}REDACTED_43{manifest_slots[slot][aid]}REDACTED_44{sorted(canonical_playback_instances_by_anchor.get((slot, aid), set()))}REDACTED_45')
            allowlist[slot][aid] = final_ids
            original_ceiling = original_binding_ceiling.get((slot, aid))
            if original_ceiling is not None and len(final_ids) > original_ceiling:
                raise StageContractError(f'{slot}: {aid}REDACTED_46{original_ceiling}REDACTED_42{final_ids}')
        for slot, aid in pending_anchors:
            manifest_slots[slot][aid]['bound_shot_count'] = len(allowlist[slot][aid])
            manifest_slots[slot][aid]['bound_candidate_ids'] = allowlist[slot][aid]
            manifest_slots[slot][aid]['available_first_use_duration_us'] = sum((assigned_duration.get((slot, aid), {}).get(candidate_id, 0) for candidate_id in allowlist[slot][aid]))
    bound_relations = sum((len(candidate_ids) for slot_rows in allowlist.values() for candidate_ids in slot_rows.values()))
    return {'contract_version': VISUAL_RETRIEVAL_CONTRACT_VERSION, 'mode': 'model_approved_source_binding', 'normal_minimum_shots_per_anchor': NORMAL_VISUAL_CANDIDATES_PER_ANCHOR, 'bound_anchor_shot_relations': bound_relations, 'playback_continuation_owner_by_slot': {slot: {anchor_id: str(row['playback_owner_anchor_id']) for anchor_id, row in rows.items() if row.get('playback_owner_anchor_id')} for slot, rows in manifest_slots.items() if any((row.get('playback_owner_anchor_id') for row in rows.values()))}, 'allowlist': allowlist, 'slots': manifest_slots}

def _bound_candidate_options(anchor_id, candidate_ids, options, manifest):
    by_id = {str(row['visual_option_id']): row for row in options}
    placements = {}
    for play in manifest.get('bound_source_placements', []):
        placements.setdefault(play['visual_candidate_id'], []).append(play)
    occurrence = Counter()
    for cid in candidate_ids:
        index = occurrence[cid]
        occurrence[cid] += 1
        plays = placements.get(cid, [])
        placement = plays[index] if index < len(plays) else {}
        option_id = placement.get('visual_option_id')
        if option_id:
            option = by_id.get(option_id)
            if option is None or option['visual_candidate_id'] != cid or anchor_id not in option.get('semantic_anchor_ids', []):
                raise StageContractError(f'{anchor_id}REDACTED_47{option_id}')
            start = placement['source_start_us']
            if not (option['source_start_us'] <= start and start + placement.get('source_duration_us', placement['duration_us']) <= option['source_end_us']):
                raise StageContractError(f'{anchor_id}REDACTED_48{option_id}')
        else:
            matching = [o for o in options if o['visual_candidate_id'] == cid and anchor_id in o.get('semantic_anchor_ids', [])]
            independent = [o for o in matching if not str(o.get('source_slice_basis', '')).startswith('REDACTED_22')]
            if not independent:
                for option in matching:
                    yield (cid, option)
                continue
            option = min(independent, key=lambda o: (-(o['source_end_us'] - o['source_start_us']), str(o['visual_option_id'])), default=None)
        if option is not None:
            yield (cid, option)

def _shortlisted_visual_options(slots: list[str], visual_options: dict[str, dict[str, Any]], shortlist: dict[str, Any], *, options_by_slot: dict[str, list[dict[str, Any]]] | None=None) -> list[dict[str, Any]]:
    if options_by_slot is None:
        options_by_slot = visual_candidate_pool(slots, visual_options)
    selected = {}
    for slot in slots:
        for aid, candidate_ids in shortlist['allowlist'][slot].items():
            manifest = shortlist.get('slots', {}).get(slot, {}).get(aid, {})
            for _cid, option in _bound_candidate_options(aid, candidate_ids, options_by_slot[slot], manifest):
                oid = option['visual_option_id']
                selected.setdefault(oid, option)
    return list(selected.values())

def _selected_option_ids(decision: dict[str, Any]) -> list[str]:
    return [shot['visual_option_id'] for shot in decision.get('selected_shots', [])]

def _assert_bound_candidate_adoption(raw_decisions: dict[str, dict[str, dict[str, Any]]], candidate_allowlist: dict[str, dict[str, list[str]]], option_by_id: dict[str, dict[str, Any]], playback_continuation_owner_by_slot: dict[str, dict[str, str]] | None=None) -> None:
    playback_continuation_owner_by_slot = playback_continuation_owner_by_slot or {}
    for slot, anchors in candidate_allowlist.items():
        for anchor_id, values in anchors.items():
            if anchor_id in playback_continuation_owner_by_slot.get(slot, {}):
                continue
            decision = raw_decisions.get(slot, {}).get(anchor_id, {})
            if not isinstance(decision, dict) or 'unavailable_reason' in decision:
                continue
            expected = [str(value) for value in values]
            actual = [str(option_by_id.get(option_id, {}).get('visual_candidate_id', '')) for option_id in _selected_option_ids(decision)]
            if Counter(actual) != Counter(expected):
                raise StageContractError(f'{slot}: {anchor_id}REDACTED_49{expected}REDACTED_50{actual}')

def _normalized_independent_source_start(shot: dict[str, Any], option: dict[str, Any], anchor: dict[str, Any]) -> int:
    if 'source_start_us' in shot:
        return shot['source_start_us']
    lower = int(option.get('source_start_us', -1))
    minimum = int(visual_anchor_minimum_us(anchor))
    upper = int(option.get('source_end_us', -1)) - minimum
    if lower < 0 or upper < lower:
        raise StageContractError(f"{anchor.get('anchor_id', 'REDACTED_51')}REDACTED_52")
    return lower

def _visual_decision_schema_view(decision: dict[str, Any]) -> dict[str, Any]:
    if 'unavailable_reason' in decision:
        return {'invalid_visual_candidate_ids': copy.deepcopy(decision.get('invalid_visual_candidate_ids', [])), **{key: copy.deepcopy(decision[key]) for key in ('unavailable_reason', 'conflicting_fixed_anchor_ids') if key in decision}}
    return {'selected_shots': copy.deepcopy(decision.get('selected_shots'))}

def _visual_edge_coverage_requirement(anchor: dict[str, Any], options: list[dict[str, Any]]) -> dict[str, str]:
    canonical = [option for option in options if str(option.get('source_slice_basis', '')).startswith('REDACTED_22')]
    if not canonical:
        return {}
    start = int(anchor['timeline_start_us'])
    end = int(anchor['timeline_end_us'])
    ranges = [(int(left), int(right)) for option in canonical for left, right in option.get('visible_timeline_ranges_us', [])]
    requirement: dict[str, str] = {}
    if not any((left <= start < right for left, right in ranges)):
        requirement['first_selected_shot'] = 'independent_broll'
    if not any((left < end <= right for left, right in ranges)):
        requirement['last_selected_shot'] = 'independent_broll'
    return requirement
FOOD_CENTERED_COMPOSITION = 'REDACTED_53' + FOOD_FRAMING_GUIDANCE + 'REDACTED_54'
VISUAL_SUBJECT_AVAILABILITY = 'REDACTED_55'

def visual_composition_contract() -> dict[str, Any]:
    return {'type': 'object', 'description': FOOD_CENTERED_COMPOSITION, 'properties': {'scale': {'type': 'number', 'minimum': 1, 'maximum': 3}, 'transform_x': {'type': 'number'}, 'transform_y': {'type': 'number'}, 'subject': {'type': 'string', 'enum': ['food_or_preparation_action', 'person_or_physical_action', 'question_answer_or_real_reaction', 'current_store_identity_or_environment']}, 'face_policy': {'type': 'string', 'enum': ['allow', 'forbid']}}, 'required': ['scale', 'transform_x', 'transform_y', 'subject', 'face_policy'], 'REDACTED_56': False}

def visual_selection_output_contract(slots: list[str], visual_options: dict[str, dict[str, Any]], options_by_slot: dict[str, list[dict[str, Any]]], *, candidate_allowlist_by_anchor: dict[str, dict[str, list[str]]] | None=None, fixed_decisions: dict[str, dict[str, Any]] | None=None, fixed_conflict_anchor_ids: set[str] | None=None, allow_unavailable: bool | None=None, playback_continuation_owner_by_slot: dict[str, dict[str, str]] | None=None, bound_timeline: dict[str, Any] | None=None) -> dict[str, Any]:
    if allow_unavailable is None:
        allow_unavailable = True
    composition_schema = visual_composition_contract()
    fixed_anchor_ids = sorted(fixed_conflict_anchor_ids if fixed_conflict_anchor_ids is not None else {str(anchor_id) for slot in slots for anchor_id in (fixed_decisions or {}).get(slot, {})})
    conflicting_fixed_items: dict[str, Any] = {'type': 'string'}
    if fixed_anchor_ids:
        conflicting_fixed_items['enum'] = fixed_anchor_ids
    definitions: dict[str, Any] = {'composition': composition_schema, 'REDACTED_57': {'type': 'string', 'minLength': 1, 'description': VISUAL_SUBJECT_AVAILABILITY}, 'unavailable': {'type': 'object', 'properties': {'unavailable_reason': {'REDACTED_58': 'REDACTED_59'}, 'conflicting_fixed_anchor_ids': {'type': 'array', 'items': conflicting_fixed_items, 'maxItems': len(fixed_anchor_ids), 'description': 'REDACTED_60'}, 'invalid_visual_candidate_ids': {'type': 'array', 'items': {'type': 'string'}, 'description': 'REDACTED_61'}}, 'required': ['unavailable_reason', 'conflicting_fixed_anchor_ids', 'invalid_visual_candidate_ids'], 'REDACTED_56': False}}

    def shot_schema(kind: str, option_ids: list[str]) -> dict[str, Any]:
        canonical = kind == 'canonical'
        return {'type': 'object', 'properties': {'visual_option_id': {'type': 'string', 'enum': option_ids}, 'source_start_us': {'type': 'null'} if canonical else {'type': 'integer'}, 'composition': {'type': 'null'} if canonical else {'REDACTED_58': 'REDACTED_62'}}, 'required': ['visual_option_id', 'source_start_us', 'composition'], 'REDACTED_56': False}
    properties: dict[str, Any] = {}
    playback_continuation_owner_by_slot = playback_continuation_owner_by_slot or {}
    for slot in slots:
        event_modes = {str(row.get('delivery_event_id', '')): str(row.get('mode', '')) for row in visual_options[slot].get('audio_segments', []) if isinstance(row, dict)}
        anchors = sorted(visual_options[slot]['semantic_time_anchors'], key=lambda row: (int(row['timeline_start_us']), str(row['anchor_id'])))
        if not anchors and (not visual_options[slot].get('visual_revision')):
            raise StageContractError(f'{slot}REDACTED_63')
        choices = {}
        for anchor in anchors:
            aid = anchor['anchor_id']
            if aid in (fixed_decisions or {}).get(slot, {}) or aid in playback_continuation_owner_by_slot.get(slot, {}):
                continue
            candidate_ids = (candidate_allowlist_by_anchor or {}).get(slot, {}).get(aid)
            dual_track_anchor = bool(visual_options[slot].get('canonical_lower_track'))
            if dual_track_anchor and candidate_ids == []:
                continue
            if bound_timeline is not None:
                plays = bound_timeline.get(slot, {}).get(aid, [])
                framing = {f'shot_{i + 1}': {'REDACTED_58': 'REDACTED_62'} for i, _ in enumerate(plays)}
                choice = {'type': 'object', 'properties': {'shot_framing': {'type': 'object', 'properties': framing, 'required': list(framing), 'REDACTED_56': False}}, 'required': ['shot_framing'], 'REDACTED_56': False}
                unavailable = copy.deepcopy(definitions['unavailable'])
                unavailable['properties']['conflicting_fixed_anchor_ids']['maxItems'] = 0
                invalid = unavailable['properties']['invalid_visual_candidate_ids']
                ids = sorted({row['visual_candidate_id'] for row in plays})
                if ids:
                    invalid['items']['enum'] = ids
                else:
                    invalid['maxItems'] = 0
                choices[aid] = {'anyOf': [choice, unavailable]} if allow_unavailable else choice
                continue
            minimum = 1
            shot_min = int(anchor['timeline_end_us']) - int(anchor['timeline_start_us']) if anchor.get('REDACTED_64') is True else visual_anchor_minimum_us(anchor)
            allowed_options = [row for row in options_by_slot[slot] if aid in row['semantic_anchor_ids'] and (not (anchor.get('revision_fast_cut') is True and str(row.get('source_slice_basis', '')).startswith('REDACTED_22'))) and (candidate_ids is None or row['visual_candidate_id'] in candidate_ids) and (str(row.get('source_slice_basis', '')).startswith('REDACTED_22') or max(picture_display_capacity_us(int(row['source_end_us']) - int(row['source_start_us']), minimum_rate=BROLL_QUICK_RECOVERY_RATE_MIN if anchor.get('REDACTED_64') is True else BROLL_PLAYBACK_RATE_MIN), preserved_playback_capacity_us(anchor, row['source_id'], row['visual_candidate_id'], int(row['source_start_us']), int(row['source_end_us']))) >= shot_min)]
            edge_requirement = None if dual_track_anchor else _visual_edge_coverage_requirement(anchor, allowed_options)
            distinct_allowed_options: dict[tuple[str, ...], dict[str, Any]] = {}
            for option in allowed_options:
                canonical = str(option.get('source_slice_basis', '')).startswith('REDACTED_22')
                identity = ('canonical', str(option.get('playback_instance_id', '')) or str(option.get('evidence_id', ''))) if canonical else ('independent', str(option.get('visual_option_id', '')))
                distinct_allowed_options.setdefault(identity, option)
            allowed_options = list(distinct_allowed_options.values())
            duration = int(anchor['timeline_end_us'] - anchor['timeline_start_us'])
            shot_max = int(visible_shot_duration_contract()['target_max_us'])
            minimum = len(candidate_ids) if dual_track_anchor and candidate_ids is not None else minimum if dual_track_anchor and anchor.get('voice_mode') == 'original' else max(minimum, (duration + shot_max - 1) // shot_max)
            movable_edges = int(int(anchor['timeline_start_us']) > 0) + int(int(anchor['timeline_end_us']) < int(visual_options[slot]['audio_duration_us']))
            maximum = max(minimum, (duration + shot_min - 1) // shot_min + movable_edges - 1 if movable_edges else duration // shot_min)
            allowed = [row['visual_option_id'] for row in allowed_options]
            unavailable_schema = copy.deepcopy(definitions['unavailable'])
            invalid_schema = unavailable_schema['properties']['invalid_visual_candidate_ids']
            invalid_ids = sorted({str(row['visual_candidate_id']) for row in allowed_options})
            invalid_schema['maxItems'] = len(invalid_ids)
            if invalid_ids:
                invalid_schema['items']['enum'] = invalid_ids
            if not allowed:
                choices[aid] = unavailable_schema
                continue
            canonical_option_ids: list[str] = []
            independent_option_ids: list[str] = []
            option_ids_by_candidate: dict[str, list[str]] = {}
            for option in allowed_options:
                canonical = str(option.get('source_slice_basis', '')).startswith('REDACTED_22')
                if canonical:
                    canonical_option_ids.append(str(option['visual_option_id']))
                else:
                    independent_option_ids.append(str(option['visual_option_id']))
                option_ids_by_candidate.setdefault(str(option['visual_candidate_id']), []).append(str(option['visual_option_id']))
            shot_choices = [shot_schema(kind, option_ids) for kind, option_ids in (('canonical', canonical_option_ids), ('independent', independent_option_ids)) if option_ids]
            shot_choice_schema = shot_choices[0] if len(shot_choices) == 1 else {'anyOf': shot_choices}
            selected_shots_schema: dict[str, Any]
            bound_candidate_ids = [str(value) for value in candidate_ids or []]
            if candidate_ids is not None:
                if not anchor.get('user_requirements'):
                    minimum = min(minimum, len(bound_candidate_ids))
                missing_bound = [candidate_id for candidate_id in bound_candidate_ids if candidate_id not in option_ids_by_candidate]
                if missing_bound:
                    raise StageContractError(f'{slot}: {aid}REDACTED_65{missing_bound}')
                if len(bound_candidate_ids) < minimum:
                    raise StageContractError(f'{slot}: {aid}REDACTED_66{minimum}REDACTED_67{len(bound_candidate_ids)}REDACTED_68{bound_candidate_ids}')
                selected_shots_schema = {'type': 'array', 'items': shot_choice_schema, 'minItems': len(bound_candidate_ids), 'maxItems': len(bound_candidate_ids), 'description': 'REDACTED_69' + json.dumps(bound_candidate_ids, ensure_ascii=False)}
            else:
                selected_shots_schema = {'type': 'array', 'items': shot_choice_schema, 'minItems': minimum, 'maxItems': maximum}
            if edge_requirement:
                if not independent_option_ids:
                    raise StageContractError(f'{slot}: {aid}REDACTED_70')
                selected_shots_schema['description'] = 'REDACTED_71' + json.dumps(edge_requirement, ensure_ascii=False, separators=(',', ':')) + 'REDACTED_72'
            choice = {'type': 'object', 'properties': {'selected_shots': selected_shots_schema}, 'required': ['selected_shots'], 'REDACTED_56': False}
            choices[aid] = {'anyOf': [choice, unavailable_schema]} if allow_unavailable else choice
        if choices:
            properties[slot] = {'type': 'object', 'properties': choices, 'required': list(choices), 'REDACTED_56': False}
    return {'REDACTED_73': 'REDACTED_75', 'REDACTED_74': definitions, 'type': 'object', 'properties': {'slot_visual_decisions': {'type': 'object', 'properties': properties, 'required': list(properties), 'REDACTED_56': False}}, 'required': ['slot_visual_decisions'], 'REDACTED_56': False}

def _drop_program_owned_playback_validation_rows(schema_view: dict[str, Any], playback_continuation_owner_by_slot: dict[str, dict[str, str]]) -> None:
    decisions = schema_view.get('slot_visual_decisions', {})
    if not isinstance(decisions, dict):
        return
    for slot, owners in playback_continuation_owner_by_slot.items():
        rows = decisions.get(slot)
        if not isinstance(rows, dict) or not isinstance(owners, dict):
            continue
        for anchor_id in owners:
            rows.pop(anchor_id, None)

def _drop_unrequested_empty_visual_validation_rows(schema_view: dict[str, Any], schema: dict[str, Any]) -> None:
    decisions = schema_view.get('slot_visual_decisions', {})
    schema_slots = schema.get('properties', {}).get('slot_visual_decisions', {}).get('properties', {})
    if not isinstance(decisions, dict):
        return
    for slot, rows in decisions.items():
        if not isinstance(rows, dict):
            continue
        allowed = set(schema_slots.get(slot, {}).get('properties', {}))
        for anchor_id, decision in list(rows.items()):
            if anchor_id not in allowed and _visual_decision_schema_view(decision) == {'selected_shots': []}:
                del rows[anchor_id]

def _repair_invalid_food_composition(composition: dict[str, Any], option: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(composition, dict) or composition.get('subject') != 'food_or_preparation_action' or (not isinstance(option.get('food_framing'), dict)) or (not isinstance(option.get('source_dimensions'), dict)):
        return composition
    current = food_crop_assessment(option['food_framing'], option['source_dimensions'], composition)
    explicit_detail = composition.get('face_policy') == 'forbid' and float(composition['scale']) > 1.0 and (0.0 <= current['center_x'] <= 1.0) and (0.0 <= current['center_y'] <= 1.0) and composition_covers_source(composition, option['source_dimensions'])
    if current['clarity'] != 'unusable' and (current['centered'] or explicit_detail):
        return composition
    suggested = food_crop(option)
    if suggested is None:
        return composition
    assessment = suggested['assessment']
    if not assessment['centered'] or assessment['clarity'] == 'unusable':
        return composition
    return {**composition, **{key: suggested[key] for key in ('scale', 'transform_x', 'transform_y')}}

def _bound_visual_timeline(witness: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for slot, rows in witness['slots'].items():
        for row in sorted(rows, key=lambda r: r['timeline_start_us']):
            for aid in row.get('selection_anchor_ids', []):
                result.setdefault(slot, {}).setdefault(aid, []).append({'visual_option_id': row['selected_catalog_option_id'], 'image_option_id': row['visual_option_id'], **{key: copy.deepcopy(row[key]) for key in ('visual_candidate_id', 'source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us')}})
    return result

def _expand_bound_framing_result(returned, timeline, binding_decisions, option_by_id):
    result = copy.deepcopy(returned)
    for slot, rows in result['slot_visual_decisions'].items():
        for aid, decision in rows.items():
            if 'unavailable_reason' in decision:
                continue
            framing = decision.pop('shot_framing')
            shots = [{'visual_option_id': row['visual_option_id'], 'source_start_us': row['source_start_us'], 'composition': framing[f'shot_{i + 1}']} for i, row in enumerate(timeline.get(slot, {}).get(aid, []))]
            shots.extend(({**copy.deepcopy(shot), 'source_start_us': None, 'composition': None} for shot in binding_decisions.get(slot, {}).get(aid, {}).get('selected_shots', []) if option_by_id[shot['visual_option_id']]['source_slice_basis'].startswith('REDACTED_22')))
            decision['selected_shots'] = shots
    return result

def _materialize_bound_framing(witness, decisions, options_by_slot):
    missing = sorted(set(decisions) - set(witness.get('slots', {})))
    if missing:
        raise StageContractError('REDACTED_76' + ', '.join(missing))
    output = {slot: copy.deepcopy(witness['slots'][slot]) for slot in decisions}
    offered = {o['visual_option_id']: o for rows in options_by_slot.values() for o in rows}
    for slot, rows in output.items():
        groups: dict[str, list[dict[str, Any]]] = {}
        for row in rows:
            for aid in row.get('selection_anchor_ids', []):
                groups.setdefault(aid, []).append(row)
        for aid, plays in groups.items():
            shots = [shot for shot in decisions[slot][aid]['selected_shots'] if not offered[shot['visual_option_id']]['source_slice_basis'].startswith('REDACTED_22')]
            expected = [row['selected_catalog_option_id'] for row in plays]
            authored: dict[str, list[dict[str, Any]]] = {}
            for shot in shots:
                authored.setdefault(shot['visual_option_id'], []).append(shot)
            projected: list[dict[str, Any]] = []
            last_by_option: dict[str, dict[str, Any]] = {}
            for option_id in expected:
                queue = authored.get(option_id, [])
                if queue:
                    shot = queue.pop(0)
                    last_by_option[option_id] = shot
                else:
                    shot = last_by_option.get(option_id)
                if shot is None:
                    raise StageContractError(f'{slot}/{aid}REDACTED_77')
                projected.append(shot)
            for row, shot in zip(plays, projected):
                row['composition'] = copy.deepcopy(shot['composition'])
                if row.get('preserved_reframe'):
                    from scripts.visual_framing import composition_covers_source, apply_static_reframing
                    composition = row['composition']
                    if not isinstance(composition, dict) or len(row.get('preserved_spans', [])) != 1:
                        raise StageContractError(f'{slot}/{aid}REDACTED_78')
                    member = row['preserved_spans'][0]
                    fitted = apply_static_reframing(member, composition)
                    if not composition_covers_source(fitted, member.get('source_dimensions')):
                        raise StageContractError(f'{slot}/{aid}REDACTED_79')
    return output

def add_visual_packaging_contract(schema, slots, current_text, fixed_packaging, conditions):
    packaging_slots = [slot for slot in slots if slot not in fixed_packaging and slot in conditions]
    if not packaging_slots:
        return
    properties = {}
    for slot in packaging_slots:
        packaging = reiyo_expression_schema(conditions[slot]['expression'], list(conditions[slot]['sound_catalog']))
        definitions = packaging.pop('REDACTED_74')
        names = {key: f'packaging_{slot}_{key}' for key in definitions}

        def root_references(value):
            if isinstance(value, dict):
                return {key: 'REDACTED_80' + names[child.removeprefix('REDACTED_80')] if key == 'REDACTED_58' and child.startswith('REDACTED_80') else root_references(child) for key, child in value.items()}
            if isinstance(value, list):
                return [root_references(child) for child in value]
            return value
        packaging = root_references(packaging)
        definitions = root_references(definitions)
        schema.setdefault('REDACTED_74', {}).update({names[key]: value for key, value in definitions.items()})
        properties[slot] = packaging
    schema['properties']['slot_packaging'] = {'type': 'object', 'properties': properties, 'required': packaging_slots, 'REDACTED_56': False}
    schema['required'].append('slot_packaging')

def _source_voice_override_owned_upstream(operation):
    source_voice_overrides = operation.get('source_voice_overrides', {})
    return str(operation.get('kind', '')) in {'copy', 'story'} and isinstance(source_voice_overrides, dict) and any((isinstance(value, dict) and value.get('mode') == 'replace_unintelligible_original_with_tts' and value.get('source_event_ids') for value in source_voice_overrides.values())) and (not operation.get('visual_constraints')) and (not operation.get('visual_contract'))

def resolved_voice_decisions(package_root, stories, copies, slots, operation=None):
    result = {}
    for slot in slots:
        story = stories.get(slot, {})
        source = next((row.get('projection', {}).get('story', {}) for row in story.get('REDACTED_81', {}).get('inputs', []) if isinstance(row, dict) and row.get('consumes') == 'source_story'), {})
        resolution = copy.deepcopy(source.get('voice_resolution'))
        route = copies.get(slot, {}).get('voice_route')
        if not resolution and route == 'silent':
            continue
        if not resolution:
            task_id = str(story.get('direction_task_id', ''))
            if not task_id or Path(task_id).name != task_id:
                if (operation or {}).get('requested_voice_route') == 'mixed_original_tts' and copies.get(slot, {}).get('voice_route') == 'tts_only':
                    raise StageContractError(f'{slot}REDACTED_82')
                continue
            request_path = Path(package_root) / 'REDACTED_83' / f'REDACTED_84{task_id}REDACTED_85'
            if not request_path.is_file():
                if source.get('voice_route') == 'tts_only':
                    raise StageContractError(f'{slot}REDACTED_86{task_id}')
                continue
            saved = read_json(request_path)
            scope = saved.get('request', {}).get('output_scope', {})
            if saved.get('direction_task_id') != task_id or slot not in scope.get('requested_slots', []):
                raise StageContractError(f'{slot}REDACTED_87')
            automatic = slot in scope.get('automatic_tts_only_slots', [])
            resolution = {'slot': slot, 'requested_person': 'REDACTED_88', 'material_decision': 'no_eligible_original_spine' if automatic else 'registered_voice_route', 'eligible_original_event_ids': scope.get('original_event_ids_by_slot', {}).get(slot, []), 'automatic_tts': automatic, 'voice_route': source.get('voice_route'), 'authorization': {'operation_id': saved.get('operation_id'), 'user_quote': saved.get('request', {}).get('creative_input', {}).get('current_requirement', {}).get('text', '')}, 'legacy_request': str(request_path)}
            audio_path = Path(package_root) / 'REDACTED_83' / 'REDACTED_89' / f'{slot}REDACTED_85'
            if audio_path.is_file():
                audio = read_json(audio_path)
                voices = list(dict.fromkeys((str(beat['speaker']) for beat in audio.get('audio_inputs', {}).get('beats', []) if beat.get('voice_mode') == 'tts' and beat.get('speaker'))))
                if audio.get('slot') == slot and voices:
                    resolution['replacement_voice'] = {'display_names': voices, 'REDACTED_90': str(audio_path)}
        if resolution.get('slot') != slot or resolution.get('voice_route') != route or source.get('voice_route') != route or (resolution.get('automatic_tts') and route != 'tts_only'):
            raise StageContractError(f'{slot}REDACTED_91')
        result[slot] = resolution
    return result

def execution_user_requirements(production_requirement, operation, *, resolved_voice_fallback=False):
    production = str(production_requirement.get('text', '')).strip()
    current = str(operation.get('user_text', '')).strip()
    result = {}
    if production:
        result['production'] = {'text': production, 'scope_slots': list(production_requirement.get('scope_slots', []))}
    if current and current != production:
        result['current_operation'] = {'text': current, 'kind': str(operation.get('kind', '')), 'scope_slots': list(operation.get('scope_slots', []))}
    return result

def retain_packaging_global_settings(recovery, prior_plan):
    kinds = set((recovery or {}).get('material_kinds', []))
    if not kinds:
        return recovery
    receipt = prior_plan.get('packaging', {}).get('REDACTED_92', {})
    result = copy.deepcopy(recovery)
    previous = result.setdefault('previous_choices', {})
    for field, flag, changed_kind in (('bgm_id', 'preserve_bgm', 'bgm'), ('ordinary_captions', 'preserve_ordinary_captions', 'text')):
        if changed_kind not in kinds and field in receipt:
            previous[field] = copy.deepcopy(receipt[field])
            result[flag] = True
    return result

def execution_user_requirements_for_slot(model_input, slot):
    return {key: {field: value for field, value in row.items() if field != 'scope_slots'} for key, row in model_input.get('user_requirements', {}).items() if not row.get('scope_slots') or slot in row['scope_slots']}

def same_execution_user_requirements(previous, current, slot, *, previous_operation_id=''):
    if 'user_requirements' not in previous:
        if not execution_user_requirements_for_slot(current, slot):
            return True
        prior_id = previous.get('operation_id') or previous_operation_id
        return bool(prior_id and prior_id == current.get('operation_id'))
    return execution_user_requirements_for_slot(previous, slot) == execution_user_requirements_for_slot(current, slot)

def execution_packaging_conditions(document, plan):
    from scripts.aheng_editing_model import expression_material_context
    config = _production_config()
    catalog = config.get('material_catalog', {})
    return {'expression': reiyo_expression_context(plan, document), 'sound_catalog': config.get('expression_sounds', {}), 'expression_contexts': copy.deepcopy(catalog.get('expression_contexts', {})), 'expression_material_index': expression_material_context(catalog, set(config.get('material_index', {})), set(config.get('REDACTED_93', {}))), 'expression_material_usage': 'REDACTED_94'}

def _assert_expression_schema_repair_scope(previous, current, error_paths):
    affected = {path[1] for path in error_paths if len(path) >= 2 and path[0] == 'events' and isinstance(path[1], int)}
    if not affected or any((len(path) < 2 or path[0] != 'events' or (not isinstance(path[1], int)) for path in error_paths)):
        raise StageContractError('REDACTED_95')
    before, after = (copy.deepcopy(previous), copy.deepcopy(current))
    if len(before['events']) != len(after['events']):
        raise StageContractError('REDACTED_96')
    candidate_ids = set()
    for index in affected:
        old, new = (before['events'][index], after['events'][index])
        if old['kind'] != new['kind']:
            raise StageContractError('REDACTED_97')
        if isinstance(old.get('punchline'), dict):
            identifier = old['punchline']['candidate_id']
            if not isinstance(new.get('punchline'), dict) or new['punchline']['candidate_id'] != identifier:
                raise StageContractError('REDACTED_98')
            candidate_ids.add(identifier)
        before['events'][index] = after['events'][index] = None
    old_candidates = before['punchline_review']['candidates']
    new_candidates = after['punchline_review']['candidates']
    if [(r['id'], r['selected']) for r in old_candidates] != [(r['id'], r['selected']) for r in new_candidates]:
        raise StageContractError('REDACTED_99')
    for index, row in enumerate(old_candidates):
        if row['id'] in candidate_ids:
            old_candidates[index] = new_candidates[index] = None
    if before != after:
        raise StageContractError('REDACTED_100')

def _author_cloud_expression(package_root, operation_id, slot, plan, document, *, emphasis, model=None, timeout_seconds=1200, runner=None, picture_provider=None, visual_repair=None):
    try:
        from scripts import aheng_copy_authoring as authoring
        from scripts.edit_plan_preflight import composition_review_input
        from scripts.aheng_editing_model import sound_usage_reference_table
    except ImportError:
        import aheng_copy_authoring as authoring
        from edit_plan_preflight import composition_review_input
        from aheng_editing_model import sound_usage_reference_table
    conditions = execution_packaging_conditions(document, plan)
    pictures, images = (picture_provider or composition_review_input)({slot: plan}, package_root)
    request = {**conditions, 'slot': slot, 'final_copy': document, 'user_requirements': execution_user_requirements(current_requirement_for_package(package_root), current_operation_for_package(package_root)), 'expression_sound_usage_reference': sound_usage_reference_table(_production_config().get('expression_sound_usage_reference', {})), 'audio_program': plan.get('audio_program', {}), 'visible_program': plan.get('visual_program', {}), 'current_canvas_pictures': pictures, 'required_emphasis': copy.deepcopy(emphasis), 'intensity': 'REDACTED_101', 'evidence_limits': 'REDACTED_102'}
    if visual_repair is not None:
        request['visual_repair'] = copy.deepcopy(visual_repair)
    elif plan.get('nodes') and plan.get('audio_program') and plan.get('visual_program'):
        from scripts.aheng_expression_probe import evidence
        request['expression_evidence'] = evidence(plan['nodes'], plan['audio_program'], plan['visual_program'])
    from scripts.semantic_visual_selection import compact_response_schema
    schema = compact_response_schema(reiyo_expression_schema(conditions['expression'], list(conditions['sound_catalog'])))
    identity = {'kind': 'cloud_expression', 'implementation_version': 2, 'operation_id': operation_id, 'input': request, 'packaging_scope_version': 2}
    response_path = package_root / 'REDACTED_83' / 'operations' / operation_id / 'expression-response.json'
    cached = authoring.saved_response_record_for_work(response_path, identity)
    chosen_runner = runner or authoring.CodexRunner(model=model, timeout_seconds=timeout_seconds)
    instructions = 'REDACTED_103' + ('REDACTED_104' if visual_repair is not None else '') + 'REDACTED_105'
    component_records = []
    if cached is None:
        from scripts.aheng_editing_model import cloud_expression_packaging_task, run_independent_packaging
        from scripts.aheng_trained_editing import production_editing_runner
        component_runner = production_editing_runner(chosen_runner)

        def recorded_component(*args, **kwargs):
            answer = component_runner(*args, **kwargs)
            saved = authoring.saved_response_record_for_work(kwargs['REDACTED_106'], kwargs['work_identity'])
            if saved is None:
                raise StageContractError('REDACTED_107')
            component_records.append(saved)
            return answer
        task = cloud_expression_packaging_task(request, schema, slot, instructions)
        joined, model_call_count = run_independent_packaging([task], recorded_component, images=images, response_record_path=response_path, work_identity=identity, component_steps=True)
        result = joined['slot_packaging'][slot]
    else:
        result = chosen_runner(instructions + '\n' + json.dumps(request, ensure_ascii=False), schema, images=images, response_record_path=response_path, work_identity=identity)
        model_call_count = 0
    errors = list(Draft202012Validator(schema).iter_errors(result))
    repair_path = None
    if errors and (not result.get('missing_resources')):
        repair = {'prior_decision': copy.deepcopy(result), 'schema_errors': [{'path': list(error.absolute_path), 'message': error.message} for error in errors]}
        repair_identity = {'kind': 'cloud_expression_schema_repair', 'implementation_version': 1, 'parent_work': identity, 'repair': repair}
        repair_path = response_path.with_name('REDACTED_108')
        repaired_cached = authoring.saved_response_record_for_work(repair_path, repair_identity)
        result = chosen_runner('REDACTED_109' + json.dumps({'input': request, 'repair': repair}, ensure_ascii=False), schema, images=images, response_record_path=repair_path, work_identity=repair_identity)
        model_call_count += int(repaired_cached is None)
        errors = list(Draft202012Validator(schema).iter_errors(result))
        if not errors:
            _assert_expression_schema_repair_scope(repair['prior_decision'], result, [row['path'] for row in repair['schema_errors']])
    if errors:
        raise StageContractError('REDACTED_110' + errors[0].message)
    actual_response_path = component_records[-1] if component_records else authoring.saved_response_record_for_work(response_path, identity) or response_path
    actual_repair_path = authoring.saved_response_record_for_work(repair_path, repair_identity) or repair_path if repair_path is not None else None
    return (result, {'model_call_count': model_call_count, 'REDACTED_111': str(actual_response_path), 'REDACTED_112': str(actual_repair_path) if actual_repair_path is not None else None, 'method': result['method'], 'actual_listening': False})

def _actionable_packaging_missing_resources(packaging):
    if not isinstance(packaging, dict):
        return []
    actionable = []
    for value in packaging.get('missing_resources', []) or []:
        text = str(value)
        audio_stage_duty = any((term in text for term in ('REDACTED_113', 'REDACTED_114', 'REDACTED_115', 'REDACTED_116', 'REDACTED_117', 'REDACTED_118', 'REDACTED_119', 'REDACTED_120', 'REDACTED_121', 'REDACTED_122', 'REDACTED_123', 'REDACTED_124', 'REDACTED_125', 'REDACTED_126', 'REDACTED_127', 'REDACTED_128', 'REDACTED_129')))
        capability_comment = any((term in text for term in ('REDACTED_130', 'REDACTED_131', 'REDACTED_132', 'REDACTED_133', 'REDACTED_134', 'REDACTED_135', 'REDACTED_136')))
        if audio_stage_duty and capability_comment:
            continue
        bgm_stage_duty = any((term in text for term in ('REDACTED_137', 'BGM', 'bgm', 'REDACTED_138', 'REDACTED_139')))
        if bgm_stage_duty and capability_comment:
            continue
        story_stage_duty = any((term in text for term in ('REDACTED_140', 'REDACTED_141', 'REDACTED_142'))) and any((term in text for term in ('REDACTED_143', 'REDACTED_131', 'REDACTED_144', 'REDACTED_145')))
        if story_stage_duty:
            continue
        reference_binding_duty = any((term in text for term in ('REDACTED_146', 'REDACTED_147', 'REDACTED_148'))) and capability_comment
        if reference_binding_duty:
            continue
        actionable.append(value)
    return actionable

def validate_execution_packaging(document, packaging, plan, *, enforce_count=True, final_visual_binding=True):
    conditions = execution_packaging_conditions(document, plan)
    if isinstance(packaging, dict) and packaging.get('method') == 'reiyo_expression_v1':
        if not final_visual_binding:
            schema = reiyo_expression_schema(conditions['expression'], list(conditions['sound_catalog']), allow_legacy_sounds=True)
            compatible_packaging = copy.deepcopy(packaging)
            compatible_packaging.pop('packaging_profile', None)
            errors = list(Draft202012Validator(schema).iter_errors(compatible_packaging))
            if errors:
                raise StageContractError('REDACTED_149' + errors[0].message)
            return
        try:
            compatible_packaging = copy.deepcopy(packaging)
            compatible_packaging['missing_resources'] = _actionable_packaging_missing_resources(packaging)
            requests = compatible_packaging['missing_resources']
            if requests:
                receipt = plan.get('packaging', {}).get('REDACTED_92', {})
                if receipt.get('expression_resource_requests') == requests:
                    compiled = plan.get('packaging', {})
                    cues = [*compiled.get('sfx', []), *compiled.get('effects', []), *compiled.get('stickers', []), *compiled.get('native_templates', {}).get('items', [])]
                    covered = {index for cue in cues if cue.get('duration_us', 0) > 0 and cue.get('selection', {}).get('material_id') for index in cue.get('selection', {}).get('model_cue', {}).get('expression_request_indices', []) if type(index) is int and 0 <= index < len(requests)}
                    compatible_packaging['missing_resources'] = [value for index, value in enumerate(requests) if index not in covered]
            return compile_reiyo_expression(copy.deepcopy(plan), document, compatible_packaging, conditions['sound_catalog'])
        except (ProjectControlError, ValueError) as exc:
            raise StageContractError('REDACTED_150' + str(exc)) from exc
    clock = copy_overlay_timing_contract(plan, document)
    conditions = {**clock, 'minimum_count': min(execution_packaging_contract(document)['minimum_count'], clock['readable_template_capacity'])}
    if not isinstance(packaging, list) or (enforce_count and len(packaging) < conditions['minimum_count']):
        raise StageContractError(f"REDACTED_151{conditions['minimum_count']}REDACTED_152")
    probe = copy.deepcopy(plan)
    probe.setdefault('packaging', {}).update({'text_overlays': copy.deepcopy(packaging), 'readable_template_capacity': conditions['readable_template_capacity'], 'native_templates': {**probe.get('packaging', {}).get('native_templates', {}), 'items': []}})
    try:
        return compile_copy_overlays(probe, document)
    except (ProjectControlError, ValueError) as exc:
        raise StageContractError('REDACTED_153' + str(exc)) from exc

def visual_selection_shared_input(slots, current_text, measured_audio_timeline, current_operation, timing_plans):
    try:
        from scripts.aheng_editing_model import production_editing_context, sound_usage_reference_table
    except ImportError:
        from aheng_editing_model import production_editing_context, sound_usage_reference_table
    creator_editing_models = {}
    for slot in slots:
        route = current_operation.get('editing_routes_by_slot', {}).get(slot, 'voice_led')
        creator_editing_models[slot] = production_editing_context(route, operation=current_operation, slot=slot)
    return {'operation_id': str(current_operation.get('operation_id', '')), **({'audio_only_revision': True} if current_operation.get('audio_only_revision') else {}), 'user_requirements': copy.deepcopy(current_operation.get('user_requirements', {})), 'resolved_voice_decisions': {slot: copy.deepcopy(current_operation.get('resolved_voice_decisions', {}).get(slot)) for slot in slots if slot in current_operation.get('resolved_voice_decisions', {})}, 'voice_decision_rule': 'REDACTED_154', 'expression_sound_usage_reference': sound_usage_reference_table(_production_config().get('expression_sound_usage_reference', {})), 'creator_editing_models_by_slot': creator_editing_models, 'editing_families_by_slot': {slot: context['editing_family'] for slot, context in creator_editing_models.items()}, 'creator_editing_rule': 'REDACTED_155', 'final_spoken_text_by_slot': {slot: {'voice_route': current_text.get(slot, {}).get('voice_route'), 'packaging_owner': current_text.get(slot, {}).get('packaging_owner'), 'beats': [{'beat_index': beat.get('beat_index', index), 'voice_mode': beat.get('voice_mode'), 'text': str(beat.get('text') or ''.join(beat.get('caption_units', [])))} for index, beat in enumerate(current_text.get(slot, {}).get('beats', []))]} for slot in slots}, 'packaging_conditions_by_slot': {slot: execution_packaging_conditions(current_text[slot], timing_plans[slot]) for slot in slots if current_operation.get('editing_routes_by_slot', {}).get(slot) != 'music_led'}, 'current_visual_requirement': {key: copy.deepcopy(current_operation[key]) for key in ('instruction', 'visual_constraints', 'visual_contract', 'visual_revision_scope', 'editing_reference') if current_operation.get(key)}}

def _retime_saved_expression(packaging, previous, current):
    times = {0: 0, previous['body_duration_us']: current['body_duration_us']}
    for field, edges in [('anchors', ('start_us', 'end_us')), ('sound_anchors', ('time_us',))]:
        now = {a['id']: a for a in current[field]}
        for old in previous[field]:
            new = now.get(old['id'])
            if not new or new.get('text') != old.get('text'):
                continue
            for edge in edges:
                before, after = (old[edge], new[edge])
                if before in times and times[before] != after:
                    raise StageContractError('REDACTED_156')
                times[before] = after
    ordered = sorted(times)
    valid_current_times = sorted({int(row['time_us']) for row in current.get('time_anchors', []) if isinstance(row, dict) and isinstance(row.get('time_us'), int)})

    def remap_time(before):
        if before in times:
            return times[before]
        for left, right in zip(ordered, ordered[1:]):
            if left < before < right and right > left:
                ratio = (before - left) / (right - left)
                projected = round(times[left] + ratio * (times[right] - times[left]))
                if projected in valid_current_times:
                    return projected
                legal = [value for value in valid_current_times if times[left] <= value <= times[right]]
                if legal:
                    return min(legal, key=lambda value: (abs(value - projected), value))
                break
        raise StageContractError('REDACTED_157')

    def remap(value):
        if isinstance(value, dict):
            return {key: remap(item) for key, item in value.items()}
        if isinstance(value, list):
            return [remap(item) for item in value]
        if isinstance(value, str) and value.startswith('REDACTED_158') and value[2:].isdigit():
            before = int(value[2:])
            return 'REDACTED_158' + str(remap_time(before))
        return value
    return remap(packaging)

def reusable_visual_packaging(record, current_input, current_text, visual_options, slots, timing_plans, *, packaging_rejections=None):
    fixed = {}
    paired = saved_visual_packaging_pairs(record)
    for slot in slots:
        packaging = None
        for previous, values in paired:
            if previous and previous.get('final_spoken_text_by_slot', {}).get(slot) == current_input['final_spoken_text_by_slot'].get(slot) and (previous.get('current_visual_requirement') == current_input.get('current_visual_requirement')) and same_execution_user_requirements(previous, current_input, slot, previous_operation_id=record.get('operation_id', '')) and (slot in values):
                packaging = values[slot]
                if current_input.get('audio_only_revision') and isinstance(packaging, dict):
                    packaging = _retime_saved_expression(packaging, previous['packaging_conditions_by_slot'][slot]['expression'], current_input['packaging_conditions_by_slot'][slot]['expression'])
        revision = visual_options[slot].get('visual_revision')
        if revision:
            prior_packaging = revision['prior_packaging']
            packaging = prior_packaging.get('performance', {}).get('decision', prior_packaging.get('text_overlays', []))
        rejection = (packaging_rejections or {}).get(slot)
        if rejection and packaging == rejection.get('choices'):
            continue
        if timing_plans[slot].get('audio_program', {}).get('editing_route') == 'music_led':
            continue
        if isinstance(packaging, (list, dict)):
            try:
                validate_execution_packaging(current_text[slot], packaging, timing_plans[slot], enforce_count=not bool(revision), final_visual_binding=False)
            except (ValueError, StageContractError):
                continue
            fixed[slot] = copy.deepcopy(packaging)
    return fixed

def share_visual_catalog(compact_catalog, option_by_id, fixed_decisions):
    candidate_sets = {}
    candidate_set_ids = {}
    shared_candidates: dict[str, Any] = {}
    for slot, catalog in compact_catalog.items():
        for anchor_id, decision in fixed_decisions.get(slot, {}).items():
            if 'selected_shots' in decision:
                catalog['anchor_candidate_ids'][anchor_id] = list((option_by_id[oid]['visual_candidate_id'] for oid in _selected_option_ids(decision) if oid in option_by_id))
        used = {cid for allowed in catalog['anchor_candidate_ids'].values() for cid in allowed}
        candidate_rows = catalog.pop('candidates')
        candidate_rows = [row for row in candidate_rows if row['visual_candidate_id'] in used]
        catalog['candidate_ids'] = [row['visual_candidate_id'] for row in candidate_rows]
        overrides = {}
        for row in candidate_rows:
            identity = row['visual_candidate_id']
            shared = shared_candidates.setdefault(identity, row)
            differences = {key: value for key, value in row.items() if shared.get(key) != value}
            if differences:
                overrides[identity] = differences
        if overrides:
            catalog['candidate_overrides'] = overrides
        catalog['anchor_candidate_set_ids'] = {}
        for anchor, allowed in catalog.pop('anchor_candidate_ids').items():
            set_id = candidate_set_ids.setdefault(tuple(allowed), f'REDACTED_159{len(candidate_set_ids) + 1}')
            candidate_sets.setdefault(set_id, allowed)
            catalog['anchor_candidate_set_ids'][anchor] = set_id
    return (shared_candidates, candidate_sets)

def _story_paths(package_root: Path, slots: list[str]) -> dict[str, Path]:
    return {slot: package_root / 'REDACTED_160' / f'{slot}_story.json' for slot in slots}

def _copy_paths(package_root: Path, slots: list[str]) -> dict[str, Path]:
    return {slot: package_root / 'REDACTED_161' / f'{slot}_copy.json' for slot in slots}

def _plan_paths(package_root: Path, slots: list[str]) -> dict[str, Path]:
    return {slot: package_root / 'REDACTED_162' / f'{slot}REDACTED_85' for slot in slots}

def _tree_sizes(root: Path) -> dict[str, int]:
    if not root.is_dir():
        return {}
    return {path.relative_to(root).as_posix(): path.stat().st_size for path in root.rglob('*') if path.is_file()}

def _project_has_failed_native_finish(project_name: str) -> bool:
    if not project_name:
        return False
    project_history = WORKSPACE_ROOT / 'REDACTED_163' / project_name
    if not project_history.is_dir():
        return False
    for manifest_path in project_history.glob('REDACTED_164'):
        try:
            manifest = read_json(manifest_path)
        except (OSError, ValueError, StageContractError):
            continue
        if str(manifest.get('label', '')).startswith('REDACTED_165') and manifest.get('status') == 'rolled_back':
            return True
    return False

def _file_identity(path: Path) -> dict[str, Any]:
    state = path.stat()
    return {'path': str(path.resolve()), 'bytes': state.st_size, 'modified_ns': state.st_mtime_ns}

def _execution_compile_inputs(prepared_covers: dict[str, dict[str, str]]) -> dict[str, Any]:
    return {'execution_compile_contract_version': EXECUTION_COMPILE_CONTRACT_VERSION, 'production_config': _file_identity(WORKSPACE_ROOT / 'config' / 'aheng_production.json')}

def _visual_options_input_binding(package_root: Path, slots: list[str], *, audio_programs: dict[str, dict[str, Any]], reservation_plans: dict[str, dict[str, Any]], prior_plans: dict[str, dict[str, Any]], instruction: str, visual_layout: str, visual_revisions: dict[str, dict[str, Any]] | None=None, materials: dict[str, Any] | None=None, allocation: dict[str, Any] | None=None) -> dict[str, Any]:
    current_operation = current_operation_for_package(package_root)
    visual_rate_authorizations = {slot: authorization for slot in slots if (authorization := visual_playback_rate_authorization(current_operation, slot)) is not None}
    paths = {(package_root / 'REDACTED_160' / 'materials.json').resolve(), (WORKSPACE_ROOT / 'config' / 'aheng_production.json').resolve()}
    for slot in slots:
        paths.add((package_root / 'REDACTED_160' / f'{slot}_story.json').resolve())
        paths.add((package_root / 'REDACTED_161' / f'{slot}_copy.json').resolve())
        if slot in prior_plans:
            paths.add((package_root / 'REDACTED_162' / f'{slot}REDACTED_85').resolve())
    for slot in reservation_plans:
        paths.add((package_root / 'REDACTED_162' / f'{slot}REDACTED_85').resolve())
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise StageContractError('REDACTED_166' + json.dumps(missing, ensure_ascii=False))
    geometry_corrections = {}
    if materials is not None:
        try:
            from scripts.material_result_contract import observed_visual_candidates
        except ImportError:
            from material_result_contract import observed_visual_candidates
        raw_candidates = {row['candidate_id']: row for row in materials.get('visual_candidates', [])}
        for candidate in observed_visual_candidates(materials):
            old = raw_candidates[candidate['candidate_id']].get('source_dimensions') or {}
            current = candidate.get('source_dimensions') or {}
            if (old.get('width'), old.get('height')) != (current.get('width'), current.get('height')):
                geometry_corrections[candidate['candidate_id']] = current
    return {'schema_version': 1, 'visual_options_schema_version': VISUAL_OPTIONS_SCHEMA_VERSION, 'execution_compile_contract_version': EXECUTION_COMPILE_CONTRACT_VERSION, 'visual_retrieval_contract_version': VISUAL_RETRIEVAL_CONTRACT_VERSION, 'food_mention_contract_version': FOOD_MENTION_CONTRACT_VERSION, 'program_model_contract_version': PROGRAM_MODEL_CONTRACT_VERSION, 'formal_files': [_file_identity(path) for path in sorted(paths, key=lambda item: str(item))], 'audio_programs': copy.deepcopy(audio_programs), 'instruction': instruction.strip(), 'visual_layout': resolve_visual_layout(visual_layout, default=DUAL_TRACK), **({'visual_playback_rate_authorizations': visual_rate_authorizations} if visual_rate_authorizations else {}), 'reservation_slots': sorted(reservation_plans, key=slot_order_key), 'revision_slots': sorted(prior_plans, key=slot_order_key), **({'original_carrier_supports': {slot: [{key: copy.deepcopy(support.get(key)) for key in ('visual_candidate_id', 'visual_support_id', 'source_id', 'source_start_us', 'source_end_us', 'source_ranges', 'event_id', 'beat_index')} for row in allocation.get('eligible_supports', {}).get(slot, []) for support in row.get('supports', []) if support.get('purpose') == 'original_event_carrier'] for slot in slots}} if allocation is not None else {}), **({'display_geometry_corrections': geometry_corrections} if geometry_corrections else {}), **({'visual_revision_scope': {slot: {'target': revision['target'], 'editable_anchors': revision['editable_anchors'], 'preserved_intervals': revision['preserved_intervals']} for slot, revision in visual_revisions.items()}} if visual_revisions else {})}

def _next_jianying_project_identity(package_name: str, slot: str, drafts_root: str, *, reserved_names=()) -> tuple[str, str]:
    root = Path(drafts_root).expanduser().resolve()
    base = f'{package_name}_{slot}'
    reserved = {str(name) for name in reserved_names}
    if not (root / base).exists() and base not in reserved:
        return (base, 'REDACTED_167')
    revision = 2
    while (root / f'{base}_R{revision}').exists() or f'{base}_R{revision}' in reserved:
        revision += 1
    return (f'{base}_R{revision}', f'REDACTED_168{revision}')

def _restore_visual_arrangement_input(package_root: Path, slots: list[str], input_binding: dict[str, Any], record: dict[str, Any], *, operation_id: str='', review_boundary_only: bool=False, allow_slot_subset: bool=False, diagnose_mismatch: bool=False, reuse_completed_timeline: bool=False) -> dict[str, Any] | None:
    mismatch_reasons: list[str] = []
    for key in ('pending_arrangement_input', 'arrangement_input'):
        snapshot = optional_saved_object(record, key)
        if not snapshot:
            continue
        if reuse_completed_timeline and snapshot.get('physical_feasibility', {}).get('proof') != 'compiled_visible_timeline':
            mismatch_reasons.append(f'{key}REDACTED_169')
            continue
        allowed_operations = (None, '', operation_id) if review_boundary_only else (None, operation_id)
        if operation_id and snapshot.get('operation_id', record.get('operation_id')) not in allowed_operations:
            mismatch_reasons.append(f'{key}REDACTED_170')
            continue
        if not reuse_completed_timeline and snapshot.get('physical_binding_contract_version') != PHYSICAL_BINDING_CONTRACT_VERSION:
            mismatch_reasons.append(f'{key}REDACTED_171')
            continue
        ignored_metadata = {'visual_retrieval_contract_version'}
        if reuse_completed_timeline:
            ignored_metadata.update({'execution_compile_contract_version', 'physical_binding_contract_version', 'program_model_contract_version'})
        if review_boundary_only:
            ignored_metadata.add('visual_selection_policy')
        snapshot_slots = snapshot.get('slots')
        slot_scope_matches = snapshot_slots == slots or (allow_slot_subset and isinstance(snapshot_slots, list) and (set(slots) <= set(snapshot_slots)))
        saved_binding = {k: v for k, v in snapshot.get('input_binding', {}).items() if k not in ignored_metadata}
        current_binding = {k: v for k, v in input_binding.items() if k not in ignored_metadata}
        if reuse_completed_timeline:
            for binding in (saved_binding, current_binding):
                formal_files = binding.get('formal_files')
                if isinstance(formal_files, list):
                    binding['formal_files'] = [row for row in formal_files if not (isinstance(row, dict) and Path(str(row.get('path', ''))).name == 'aheng_production.json')]
        if allow_slot_subset and slot_scope_matches:
            projected_binding = copy.deepcopy(saved_binding)
            for binding_key in ('audio_programs', 'original_carrier_supports'):
                if isinstance(current_binding.get(binding_key), dict):
                    projected_binding[binding_key] = {slot: copy.deepcopy(saved_binding.get(binding_key, {}).get(slot)) for slot in slots}
            allowed_reservations = set(snapshot_slots) - set(slots)
            current_reservations = current_binding.get('reservation_slots', [])
            reservation_subset_valid = isinstance(current_reservations, list) and set(current_reservations) <= allowed_reservations
            if reservation_subset_valid:
                projected_binding['reservation_slots'] = copy.deepcopy(current_reservations)
            if isinstance(current_binding.get('formal_files'), list):
                saved_files = saved_binding.get('formal_files', [])
                extra_files = [row for row in current_binding['formal_files'] if row not in saved_files]
                reservation_files_valid = reservation_subset_valid and all((isinstance(row, dict) and Path(str(row.get('path', ''))).parent.name == 'REDACTED_162' and (Path(str(row.get('path', ''))).stem in current_reservations) for row in extra_files))
                projected_binding['formal_files'] = copy.deepcopy(current_binding['formal_files']) if reservation_files_valid else [copy.deepcopy(row) for row in current_binding['formal_files'] if row in saved_files]
            binding_matches = projected_binding == current_binding
        else:
            binding_matches = saved_binding == current_binding
        if not slot_scope_matches or not binding_matches:
            differing_keys = sorted({*saved_binding.keys(), *current_binding.keys()} - {name for name in {*saved_binding.keys(), *current_binding.keys()} if projected_binding.get(name) == current_binding.get(name)}) if allow_slot_subset and slot_scope_matches else []
            mismatch_reasons.append(f'{key}:' + ('slots' if not slot_scope_matches else 'REDACTED_172' + ','.join(differing_keys) + ']'))
            continue
        options = snapshot.get('visual_options', {})
        if any((k not in options or options[k].get('schema_version') != VISUAL_OPTIONS_SCHEMA_VERSION for k in [*slots, '__joint__'])):
            mismatch_reasons.append(f'{key}REDACTED_173')
            continue
        pool = visual_candidate_pool(slots, options)
        current_sources = _visual_source_identities(package_root, options, pool)
        source_identity_matches = _same_source_identity_set(current_sources, snapshot.get('source_identities')) if allow_slot_subset and snapshot_slots != slots else _same_source_identity_set(snapshot.get('source_identities'), current_sources)
        if not source_identity_matches:
            mismatch_reasons.append(f'{key}REDACTED_174')
            continue
        return copy.deepcopy(snapshot)
    if diagnose_mismatch and mismatch_reasons:
        raise StageContractError('REDACTED_175' + ', '.join(mismatch_reasons))
    return None

def _load_content_chain(package_root: Path, slots: list[str]) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    materials_path = package_root / 'REDACTED_160' / 'materials.json'
    validate_material_source(package_root, materials_path)
    materials = read_json(materials_path)
    try:
        from scripts.aheng_editorial_profile import apply_profile_materials
    except ImportError:
        from aheng_editorial_profile import apply_profile_materials
    materials = apply_profile_materials(package_root, materials)
    stories, copies = load_formal_copy_chain_for_mechanical_update(package_root, slots)
    return (materials, stories, copies)

def _load_locked_cloud_content_chain(package_root: Path, slots: list[str], *, prepare_voice_only: bool=False) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    materials_path = package_root / 'REDACTED_160' / 'materials.json'
    copies = {slot: assert_current_stage(package_root, 'copy', slot) for slot in slots}
    if prepare_voice_only and all((row.get('voice_route') == 'tts_only' for row in copies.values())):
        materials = {}
    else:
        validate_material_source(package_root, materials_path)
        materials = read_json(materials_path)
    try:
        from scripts.aheng_stage_contracts import locked_script_source
        from scripts.aheng_copy import locked_copy_execution_context
    except ImportError:
        from aheng_stage_contracts import locked_script_source
        from aheng_copy import locked_copy_execution_context
    stories = {slot: locked_copy_execution_context(copies[slot]) if locked_script_source(copies[slot]) else assert_current_stage(package_root, 'direction', slot) for slot in slots}
    for slot, document in copies.items():
        beats = document.get('beats')
        resolved = document.get('resolved_voice_sequence')
        voice_route = str(document.get('voice_route', '')).strip()
        expected_mode = 'tts' if voice_route == 'tts_only' else 'original'
        if voice_route not in {'tts_only', 'original_only'} or not isinstance(beats, list) or (not beats) or (not isinstance(resolved, list)) or any((not isinstance(row, dict) or row.get('voice_mode') != expected_mode for row in beats)):
            raise StageContractError(f'{slot}REDACTED_176')
        if ''.join((str(row.get('text', '')) for row in beats)) != str(document.get('script', '')):
            raise StageContractError(f'{slot}REDACTED_177')
        if voice_route == 'tts_only':
            for beat in beats:
                audio_path = (package_root / str(beat.get('audio_path', ''))).resolve()
                if not audio_path.is_file() or int(beat.get('audio_duration_us', 0) or 0) <= 0:
                    raise StageContractError(f'{slot}REDACTED_178')
    return (materials, stories, copies)

def _load_reservation_plans(package_root: Path, slots: list[str], include_slots: list[str] | None=None, *, include_reusable: bool=False) -> dict[str, dict[str, Any]]:
    try:
        return load_shared_reservation_plans(package_root, slots, include_slots, include_reusable=include_reusable)
    except ShotAllocationError as exc:
        raise StageContractError(str(exc)) from exc

def _current_spoken_text_identity(copy_document: dict[str, Any]) -> dict[str, Any]:
    return {'voice_route': copy_document.get('voice_route'), 'packaging_owner': copy_document.get('packaging_owner'), 'beats': [{'beat_index': beat.get('beat_index', index), 'voice_mode': beat.get('voice_mode'), 'text': str(beat.get('text') or ''.join(beat.get('caption_units', [])))} for index, beat in enumerate(copy_document.get('beats', [])) if isinstance(beat, dict)]}

def _accepted_visual_occupancy(record: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    occupancy = {}
    paired = optional_saved_object(record, 'arrangement_input')
    if (paired.get('physical_feasibility') or {}).get('proof') != 'compiled_visible_timeline':
        return occupancy
    for slot, spans in (paired.get('physical_feasibility') or {}).get('slots', {}).items():
        accepted = {(shot['visual_option_id'], shot.get('source_start_us')) for decision in record.get('result', {}).get('slot_visual_decisions', {}).get(slot, {}).values() if not decision.get('unavailable_reason') for shot in decision.get('selected_shots', [])}
        rows = []
        for span in spans:
            if (span.get('selected_catalog_option_id'), span.get('source_start_us')) not in accepted:
                continue
            rows.append({**copy.deepcopy(span), 'slot': slot, 'accepted_independent_selection': True})
        occupancy[slot] = rows
    return occupancy

def _reviewable_visual_domains(record, pending, slots):
    if 'fixed_visual_decisions' in pending:
        record = {**record, 'result': {**record.get('result', {}), 'slot_visual_decisions': pending['fixed_visual_decisions']}}
    occupancy = _accepted_visual_occupancy(record)
    joint = pending['visual_options']['__joint__']
    shareable = catalog_food_reuse_candidates(joint)
    reserved = [*joint.get('predecessor_visual_reservations', []), *[row for rows in occupancy.values() for row in rows]]
    domains = {}
    for slot in slots:
        anchors = {a['anchor_id']: a for a in pending['visual_options'].get(slot, {}).get('semantic_time_anchors', [])}
        rows = []
        for option in pending.get('binding_options', {}).get(slot, []):
            if str(option.get('source_slice_basis', '')).startswith('REDACTED_22'):
                continue
            blocked = [r for r in reserved if r.get('slot') != slot and (not cross_slot_aroll_reuse_allowed({'slot': slot, 'visual_candidate_id': option['visual_candidate_id']}, r, shareable))]
            for start, end in _free_source_ranges(option['source_id'], [(option['source_start_us'], option['source_end_us'])], blocked):
                eligible = [aid for aid in option.get('semantic_anchor_ids', []) if aid in anchors and end - start >= visual_anchor_minimum_us(anchors[aid])]
                if eligible:
                    rows.append({**{key: option.get(key) for key in ('visual_candidate_id', 'source_id')}, 'source_start_us': start, 'source_end_us': end, 'semantic_anchor_ids': eligible})
        domains[slot] = rows
    return (occupancy, domains)

def _canonical_visible_ranges(anchor, options):
    ranges = []
    for option in options:
        if anchor['anchor_id'] not in option.get('semantic_anchor_ids', []):
            continue
        if str(option.get('source_slice_basis', '')).startswith('REDACTED_22'):
            visible_ranges = option.get('visible_timeline_ranges_us', [])
        elif option.get('character_speaker_carrier') is True:
            visible_ranges = [[int(anchor['timeline_start_us']), int(anchor['timeline_end_us'])]]
        else:
            continue
        for left, right in visible_ranges:
            start = max(int(anchor['timeline_start_us']), int(left))
            end = min(int(anchor['timeline_end_us']), int(right))
            if start < end:
                ranges.append((start, end))
    return _merge_ranges(ranges)

def _observed_semantic_gaps(slots, artifacts, pool, approvals, fixed, *, complete=False):
    if artifacts.get('__joint__', {}).get('editing_profile') == 'deterministic_quick_cut_v1':
        return {}
    gaps = {}
    for slot in slots:
        for anchor in artifacts[slot]['semantic_time_anchors']:
            aid = anchor['anchor_id']
            if aid in fixed.get(slot, {}):
                continue
            visible = _canonical_visible_ranges(anchor, pool.get(slot, []))
            if visible:
                continue
            decision = approvals.get(slot, {}).get(aid)
            if decision is None and (not complete):
                continue
            decision = decision or {}
            omitted = [d['subject'] for d in decision.get('coverage') or [] if not d['pictures']]
            if decision.get('pictures') and (decision.get('paragraph_pictures') or not omitted):
                continue
            gaps.setdefault(slot, {})[aid] = {'reason': 'REDACTED_179', 'semantic_decision': 'empty' if not decision.get('pictures') else 'missing_subject_coverage', 'text': anchor.get('text', ''), 'voice_mode': anchor.get('voice_mode', ''), 'timeline_start_us': anchor['timeline_start_us'], 'timeline_end_us': anchor['timeline_end_us'], 'canonical_visible_ranges_us': visible, 'omitted_subjects': omitted, 'invalid_visual_candidate_ids': []}
    return gaps

def visual_recovery_evidence(package_root: Path, slots: list[str], operation_id: str) -> dict[str, Any]:
    import hashlib
    path = package_root / 'REDACTED_83' / 'execution-model-result.json'
    raw = path.read_bytes()
    record = json.loads(raw.decode('utf-8-sig'))
    pending = optional_saved_object(record, 'pending_arrangement_input')
    failure = pending.get('binding_failure', {})
    if failure.get('failure_kind') not in {'observed_visual_candidates_exhausted', 'observed_visual_mismatch', 'direct_binding_physical_gap', 'selected_picture_capacity_insufficient'}:
        if pending:
            try:
                from scripts.semantic_visual_selection import _unpack_semantics
            except ImportError:
                from semantic_visual_selection import _unpack_semantics
            saved = record.get('semantic_matching', {})
            gaps = _observed_semantic_gaps(slots, pending['visual_options'], pending['binding_options'], _unpack_semantics(saved.get('resolved_semantics', {})), saved.get('fixed', {})) if saved.get('evidence_contract') == 3 else {}
            if not gaps:
                raise StageContractError('REDACTED_180')
        else:
            pending = optional_saved_object(record, 'arrangement_input')
            gaps = {slot: {aid: {'reason': row['unavailable_reason'], 'invalid_visual_candidate_ids': copy.deepcopy(row.get('invalid_visual_candidate_ids', []))} for aid, row in rows.items() if row.get('unavailable_reason')} for slot, rows in record.get('result', {}).get('slot_visual_decisions', {}).items()}
        failure = {'failure_kind': 'observed_visual_mismatch', 'local_visual_gaps': {slot: rows for slot, rows in gaps.items() if rows}}
    if record.get('operation_id') not in ('', operation_id) or pending.get('operation_id') not in ('', operation_id) or (not pending):
        raise StageContractError('REDACTED_181')
    operation = current_operation_for_package(package_root)
    requirement = current_requirement_for_package(package_root)
    instruction = visual_instruction_for_operation(operation, str(requirement.get('text', '')), '')
    expected_requirement = {key: value for key, value in {'instruction': instruction, 'visual_constraints': operation.get('visual_constraints', []), 'visual_contract': operation.get('visual_contract', {}), 'editing_reference': _operation_editing_reference(operation)}.items() if value}
    failure_request = pending.get('semantic_request') or record.get('semantic_request', {})
    pending_slots = pending.get('slots', [])
    if operation.get('operation_id') != operation_id or not pending_slots or set(pending_slots) - set(slots) or (Path(record.get('package', {}).get('root', '')).resolve() != package_root.resolve()):
        raise StageContractError('REDACTED_182')
    gaps = failure.get('local_visual_gaps', {})
    if not gaps and failure['failure_kind'] != 'direct_binding_physical_gap' or set(gaps) - set(pending_slots):
        raise StageContractError('REDACTED_183')
    identities = [*pending['input_binding']['formal_files'], *pending.get('source_identities', {}).get('sources', {}).values()]
    for identity in identities:
        if _file_identity(Path(identity['path'])) != identity:
            raise StageContractError('REDACTED_184')
    scope = _recovery_visual_revision_scope(package_root, pending_slots, operation, instruction, pending)
    if scope:
        expected_requirement['visual_revision_scope'] = scope
    if failure_request.get('current_visual_requirement') != expected_requirement:
        raise StageContractError('REDACTED_182')
    copies = {}
    digest = hashlib.sha256(raw)
    review_slots = list(gaps) or pending_slots
    for slot in review_slots:
        copy_bytes = (package_root / 'REDACTED_161' / f'{slot}_copy.json').read_bytes()
        current = json.loads(copy_bytes.decode('utf-8-sig'))
        projected = _current_spoken_text_identity(current)
        if current.get('workflow_rejection') or projected != failure_request['final_spoken_text_by_slot'].get(slot):
            raise StageContractError(f'{slot}REDACTED_185')
        digest.update(copy_bytes)
        copies[slot] = projected
    artifacts = pending['visual_options']
    catalog = artifacts['__joint__']['candidate_catalog']
    observations = [{'visual_candidate_id': cid, **{key: row.get(key) for key in ('source_id', 'visual_statement', 'observed_actions', 'allowed_roles', 'evidence_support')}} for cid, row in catalog.items()]
    occupancy, domains = _reviewable_visual_domains(record, pending, review_slots)
    digest.update(json.dumps(domains, sort_keys=True, ensure_ascii=False).encode())
    return {'operation_id': operation_id, 'evidence_id': digest.hexdigest(), 'operation_binding_basis': 'registered_task_exact_inputs_and_visual_requirement', 'kind': failure['failure_kind'], 'local_visual_gaps': copy.deepcopy(gaps), 'physical_failure': copy.deepcopy(failure.get('physical_failure')), 'scope_basis': failure.get('scope_basis', 'producer_structured_scope' if gaps else 'physical_scope_unresolved'), 'current_copy': copies, 'observations': observations, 'compiled_occupancy': occupancy, 'occupancy_basis': 'accepted_choices_actual_played_ranges_not_formal_export', 'current_independent_domains': domains, 'availability_basis': 'cross_slot_accepted_occupancy_and_predecessors_subtracted', 'material_set_infeasible_proven': False, 'next_action': 'review_occupancy_and_content', **({'copy_rejection_tool': 'reject_copy_for_visual_gap'} if failure['failure_kind'] in {'observed_visual_candidates_exhausted', 'observed_visual_mismatch'} else {})}

def prepare_execution_snapshot(package_root: Path, slots: list[str], *, content_chain: tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]], audio_programs: dict[str, dict[str, Any]], nodes_by_slot: dict[str, list[dict[str, Any]]], covers: dict[str, dict[str, str]], visual_layout: str, prepared_reservation_plans: dict[str, dict[str, Any]] | None=None) -> dict[str, Any]:
    materials, stories, copies = content_chain
    reservation_plans = prepared_reservation_plans if prepared_reservation_plans is not None else _load_reservation_plans(package_root, slots, include_reusable=visual_layout == SINGLE_TRACK)
    allocation = allocate_shot_families(materials, stories, copies, predecessor_plans=reservation_plans, audio_programs=audio_programs, visual_layout=visual_layout, semantic_selection=current_operation_for_package(package_root).get('visual_selection_policy') == 'semantic_match_unique_source_v1')
    return {'content_chain': content_chain, 'materials': materials, 'stories': stories, 'copies': copies, 'audio_programs': audio_programs, 'nodes_by_slot': nodes_by_slot, 'slots': list(slots), 'reservation_plans': reservation_plans, 'allocation': allocation, 'production_config': _production_config(), 'covers': copy.deepcopy(covers), 'visual_layout': resolve_visual_layout(visual_layout, default=DUAL_TRACK), 'counters': {'allocation_compute_count': 1, 'reservation_read_count': int(prepared_reservation_plans is None)}}

def audit_plan_programs(package_root: Path, slots: list[str]) -> dict[str, dict[str, Any]]:
    audits: dict[str, dict[str, Any]] = {}
    for slot, path in _plan_paths(package_root, slots).items():
        plan = read_json(path)
        if isinstance(plan.get('audio_program'), dict) and isinstance(plan.get('visual_program'), dict):
            audio_program = plan['audio_program']
            visual_program = plan['visual_program']
            result = analyze_program_structure(audio_program, visual_program, preserve_prepared_take_continuity=plan.get('project', {}).get('preserve_prepared_take_continuity') is True)
            result['migration_only'] = False
        else:
            result = audit_legacy_plan_structure(plan)
            audio_program = result.pop('audio_program')
            visual_program = result.pop('visual_program')
        result['audio_segment_count'] = len(audio_program['segments'])
        result['visual_span_count'] = len(visual_program['spans'])
        result['duration_us'] = audio_program['duration_us']
        audits[slot] = result
    return audits

def _execution_resources(formal_covers: dict[str, Any]) -> dict[str, Any]:
    cover_layout_path = WORKSPACE_ROOT / 'assets' / 'cover' / 'REDACTED_186'
    cover_series_path = WORKSPACE_ROOT / 'assets' / 'cover' / 'REDACTED_187'
    cover_series_data = read_json(cover_series_path)
    return {'cover_layout_reference': str(WORKSPACE_ROOT / 'assets' / 'cover' / 'REDACTED_186'), 'cover_layout_notes': str(WORKSPACE_ROOT / 'assets' / 'cover' / 'REDACTED_188'), 'cover_series_template': str(WORKSPACE_ROOT / 'assets' / 'cover' / 'REDACTED_187'), 'brand_outro': str(WORKSPACE_ROOT / 'assets' / 'brand' / 'REDACTED_189'), 'caption_resource_root': str(WORKSPACE_ROOT / 'assets' / 'jianying' / 'caption_resources'), 'formal_covers': formal_covers, 'cover_contract_data': {'layout_reference': {'path': str(cover_layout_path), 'bytes': cover_layout_path.stat().st_size, 'modified_ns': cover_layout_path.stat().st_mtime_ns, 'composition': 'a_cover_left_text_right_person_bottom_food_spread', 'required_as_imagegen_input': True}, 'series_template': {'path': str(cover_series_path), 'bytes': cover_series_path.stat().st_size, 'modified_ns': cover_series_path.stat().st_mtime_ns, 'series_id': cover_series_data['series_id']}, 'series_contract': {key: cover_series_data[key] for key in ('canvas', 'locked_style', 'variable_slots', 'qa')}, 'generation_scope': cover_series_data['generation_prompt']}}

def build_execution_context(package_root: Path, package_name: str, slots: list[str], *, prepared_audio: dict[str, dict[str, Any]] | None=None, prepared_nodes: dict[str, list[dict[str, Any]]] | None=None, prepared_covers: dict[str, dict[str, str]] | None=None, prepared_content_chain: tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]] | None=None, instruction: str='', predecessor_slots: list[str] | None=None, prepared_reservation_plans: dict[str, dict[str, Any]] | None=None, prepared_allocation: dict[str, Any] | None=None, prepared_production_config: dict[str, Any] | None=None, visual_layout: str=DUAL_TRACK) -> dict[str, Any]:
    materials, stories, copies = prepared_content_chain if prepared_content_chain is not None else _load_content_chain(package_root, slots)
    story_pause_cleanup_path = package_root / 'REDACTED_83' / 'REDACTED_190' / 'story-pause-cleanup.json'
    story_pause_cleanup = read_json(story_pause_cleanup_path) if story_pause_cleanup_path.is_file() else None
    selected_source_ids = {str(beat.get('source_id', '')) for story in stories.values() for beat in story.get('delivery_story', {}).get('beats', []) if isinstance(beat, dict) and beat.get('origin') == 'original' and beat.get('source_id')}
    formal_covers: dict[str, Any] = copy.deepcopy(prepared_covers) if prepared_covers is not None else resolve_current_covers(package_root, slots)
    material_index_path = package_root / 'REDACTED_83' / 'REDACTED_191' / 'material_index.json'
    machine_timing_anchors: dict[str, Any] = {}
    if material_index_path.is_file() and selected_source_ids:
        material_index = read_json(material_index_path)
        for item in material_index.get('materials', []):
            if not isinstance(item, dict):
                continue
            source_id = str(item.get('relative_path', ''))
            if source_id not in selected_source_ids:
                continue
            machine_timing_anchors[source_id] = {'timing_authority': True, 'semantic_status': 'provisional_requires_listening_review', 'human_listened': False, 'segments': item.get('segments', []), 'speech_locator_review': item.get('speech_locator_review', {})}
    reservation_plans = prepared_reservation_plans if prepared_reservation_plans is not None else _load_reservation_plans(package_root, slots, include_slots=predecessor_slots, include_reusable=visual_layout == SINGLE_TRACK)
    allocation = prepared_allocation if prepared_allocation is not None else allocate_shot_families(materials, stories, copies, predecessor_plans=reservation_plans, audio_programs=prepared_audio, visual_layout=visual_layout, semantic_selection=current_operation_for_package(package_root).get('visual_selection_policy') == 'semantic_match_unique_source_v1')
    context = stage_bundle_template(phase=PHASE, package_root=package_root, package_name=package_name, slots=slots)
    context.pop('artifacts')
    context.update({'inputs': {'materials': str(package_root / 'REDACTED_160' / 'materials.json'), 'stories': {slot: str(path) for slot, path in _story_paths(package_root, slots).items()}, 'copies': {slot: str(path) for slot, path in _copy_paths(package_root, slots).items()}, 'visual_reservations': {slot: str(package_root / 'REDACTED_162' / f'{slot}REDACTED_85') for slot in reservation_plans}}, 'outputs': {slot: str(path) for slot, path in _plan_paths(package_root, slots).items()}, 'current_content': {'stories': stories, 'copies': copies}, 'prepared_audio_timeline': prepared_audio or {}, 'machine_timing_anchors': {'source': str(material_index_path) if machine_timing_anchors else None, 'usage': 'REDACTED_192', 'sources': machine_timing_anchors}, 'allocation': allocation, 'reservation_plans': reservation_plans, 'production_config': prepared_production_config or _production_config(), 'visual_layout': resolve_visual_layout(visual_layout, default=DUAL_TRACK), 'first_pass_execution_contract': {'version': 1, 'rule': 'REDACTED_193', 'visible_shot_duration': visible_shot_duration_contract(), 'slot_constraints': {slot: {'conversion_mode': stories[slot].get('conversion_mode'), 'voice_route': copies[slot].get('voice_route'), 'ordered_event_ids': [str(beat.get('event_id', '')) for beat in copies[slot].get('beats', []) if isinstance(beat, dict)], 'has_original_voice': any((isinstance(beat, dict) and beat.get('voice_mode') == 'original' for beat in copies[slot].get('beats', []))), 'visible_shot_equation': 'REDACTED_194'} for slot in slots}}, 'execution_resources': _execution_resources(formal_covers), 'smart_edit': {'entry': str(WORKSPACE_ROOT / 'scripts' / 'aheng_smart_edit.py'), 'required_skill': 'REDACTED_195', 'required_for_all_original_voice': True, 'jianying_native_processing_required_for_all_final_voice': True, 'story_pause_cleanup_source': str(story_pause_cleanup_path) if story_pause_cleanup is not None else None, 'story_pause_cleanup': story_pause_cleanup, 'commands': {'speech_plan': 'REDACTED_196', 'pause_cleanup_plan': 'REDACTED_197', 'multicam_sync': 'REDACTED_198'}, 'runtime_output_root': str(package_root / 'REDACTED_83' / 'REDACTED_190'), 'rules': ['REDACTED_199', 'REDACTED_200', 'REDACTED_201', 'REDACTED_202', 'REDACTED_203', 'REDACTED_204']}, 'program_model': {'required_shape': 'independent_audio_program_and_visual_program', 'audio_rule': 'REDACTED_205', 'visual_rule': 'REDACTED_206', 'default_original_speech_playback_rate': 1.1, 'trained_tts_playback_rate': DEFAULT_TTS_PLAYBACK_RATE, 'bgm_mix_contract': {'gain_db': BGM_GAIN_DB, 'volume': BGM_VOLUME, 'ducking': 'off', 'rule': f'REDACTED_207{BGM_GAIN_DB:g}REDACTED_208'}, 'speech_speed_rule': f'REDACTED_209{DEFAULT_TTS_PLAYBACK_RATE:g}REDACTED_210', 'track_visibility_rule': 'REDACTED_211', 'visible_sequence_basis': ['spoken_semantic_change', 'visible_action_change', 'subject_change'], 'minimum_visible_shot_rule': 'REDACTED_212', 'broll_playback_rate_rule': 'REDACTED_213', 'lower_track_continuation_rule': 'REDACTED_214'}})
    try:
        stable_requirement = current_requirement_for_package(package_root)
    except Exception:
        stable_requirement = {'text': '', 'scope_slots': list(slots)}
    try:
        saved_operation = current_operation_for_package(package_root)
    except Exception:
        saved_operation = {}
    voice_decisions = resolved_voice_decisions(package_root, stories, copies, slots, saved_operation)
    operation_text = instruction.strip() or str(saved_operation.get('user_text', '')).strip()
    operation_kind = str(saved_operation.get('kind', 'visual')).strip() or 'visual'
    if instruction.strip() and instruction.strip() not in {str(saved_operation.get('user_text', '')).strip(), str(stable_requirement.get('text', '')).strip()}:
        operation_kind = 'visual'
    operation_text = visual_instruction_for_operation({**saved_operation, 'kind': operation_kind}, str(stable_requirement.get('text', '')), instruction)
    current_text = execution_current_text(slots, stories, copies)
    try:
        from scripts.visual_selection_policy import editing_work_type
    except ImportError:
        from visual_selection_policy import editing_work_type
    model_input: ExecutionModelInput = {'schema_version': 1, 'slots': list(slots), 'stable_production_target': {'text': str(stable_requirement.get('text', '')).strip(), 'scope_slots': list(stable_requirement.get('scope_slots', []))}, 'current_operation': {'operation_id': str(saved_operation.get('operation_id', '')), 'kind': operation_kind, 'user_requirements': execution_user_requirements(stable_requirement, saved_operation), 'resolved_voice_decisions': voice_decisions, 'editing_work_types_by_slot': {slot: editing_work_type(saved_operation, slot, saved_operation.get('editing_routes_by_slot', {}).get(slot, 'voice_led')) for slot in slots}, **({'editing_routes_by_slot': {slot: 'music_led' for slot in slots if saved_operation.get('editing_routes_by_slot', {}).get(slot) == 'music_led'}} if any((saved_operation.get('editing_routes_by_slot', {}).get(slot) == 'music_led' for slot in slots)) else {}), 'visual_selection_policy': saved_operation.get('visual_selection_policy'), **({'editing_reference': _operation_editing_reference(saved_operation)} if saved_operation.get('execution_config', {}).get('editing_reference_manifest') else {}), 'instruction': operation_text, 'visual_constraints': [str(value).strip() for value in saved_operation.get('visual_constraints', []) if str(value).strip()] if isinstance(saved_operation, dict) else [], 'scope_slots': list(slots), 'visual_contract': copy.deepcopy(saved_operation.get('visual_contract', {})) if isinstance(saved_operation, dict) else {}, 'historical_visual_occupancy': {occupied_slot: [{key: copy.deepcopy(span.get(key)) for key in ('visual_candidate_id', 'visual_support_id', 'source_id', 'source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us') if key in span} for span in plan.get('visual_program', {}).get('spans', []) if isinstance(span, dict)] for occupied_slot, plan in reservation_plans.items() if isinstance(plan, dict)}}, 'current_text': current_text, 'bound_reference_sample_ids_by_slot': {slot: str(copies[slot].get('reference_sample_id') or (copies[slot]['reference_input'].get('sample_id') if isinstance(copies[slot].get('reference_input'), dict) else '') or stories[slot].get('reference_sample_id') or (stories[slot]['delivery_story'].get('reference_sample_id') if isinstance(stories[slot].get('delivery_story'), dict) else '') or '').strip() for slot in slots}, 'measured_audio_timeline': _model_audio_timeline(prepared_audio or {}), 'packaging_timing_plans': {slot: {'package': {'root': str(package_root)}, 'captions': {'preserve_punctuation': True}, 'nodes': copy.deepcopy(prepared_nodes[slot]), 'audio_program': copy.deepcopy(prepared_audio[slot])} for slot in slots if prepared_nodes and prepared_audio and (slot in prepared_nodes) and (slot in prepared_audio)}}
    revision = saved_operation.get('revision_context', {}).get('copy_rework', {})
    if saved_operation.get('kind') == 'copy' and revision.get('mode') == 'audio_only':
        baseline_path = Path(revision['baseline']['path'])
        if _file_identity(baseline_path) != revision['baseline']:
            raise StageContractError('REDACTED_215')
        baseline = read_json(baseline_path)
        if baseline.get('operation_id') != saved_operation.get('operation_id'):
            raise StageContractError('REDACTED_216')

        def authored_voice(document):
            return [(b.get('event_id'), b.get('voice_mode'), b.get('text')) for b in document.get('beats', [])]
        if any((authored_voice(copies[slot]) != authored_voice(baseline['copies'][slot]) for slot in slots)):
            raise StageContractError('REDACTED_217')
        previous_path = package_root / 'REDACTED_218'
        if previous_path.is_file():
            previous = read_json(previous_path).get('semantic_request', {})
            spoken = visual_selection_shared_input(slots, current_text, {}, model_input['current_operation'], model_input['packaging_timing_plans'])
            if all((previous.get('final_spoken_text_by_slot', {}).get(slot) == spoken['final_spoken_text_by_slot'][slot] for slot in slots)):
                model_input['current_operation']['audio_only_revision'] = True
                prior_requirement = previous.get('current_visual_requirement', {})
                for field in ('instruction', 'visual_constraints', 'visual_contract', 'visual_revision_scope'):
                    model_input['current_operation'].pop(field, None)
                    if field in prior_requirement:
                        model_input['current_operation'][field] = copy.deepcopy(prior_requirement[field])
                model_input['current_operation']['user_requirements'] = copy.deepcopy(previous.get('user_requirements', {}))
    return {'model_input': model_input, 'python_dependencies': context}

def public_execution_context(context: dict[str, Any]) -> dict[str, Any]:
    dependencies = context['python_dependencies']
    return {'model_input': {key: value for key, value in context['model_input'].items() if key != 'packaging_timing_plans'}, 'inputs': dependencies['inputs'], 'outputs': dependencies['outputs'], 'visual_layout': dependencies['visual_layout']}

def _assert_no_manual_reuse_escape(plan: dict[str, Any], slot: str) -> None:
    for node_index, node in enumerate(plan.get('nodes', [])):
        for visual_index, visual in enumerate(node.get('visuals', [])):
            if isinstance(visual, dict) and 'cross_slot_reuse_reason' in visual:
                raise StageContractError(f'{slot}REDACTED_219{node_index}REDACTED_220{visual_index}REDACTED_221')

def _validate_compiled_audio_semantics(plan: dict[str, Any], copy_document: dict[str, Any], slot: str, story: dict[str, Any] | None=None) -> None:
    audio_program = plan.get('audio_program')
    if not isinstance(audio_program, dict):
        return
    if isinstance(story, dict) and story.get('editing_route') == 'music_led':
        if plan.get('project', {}).get('no_narration') is not True:
            raise StageContractError(f'{slot}REDACTED_222')
        expected, _ = _compile_music_led_clock(slot, story, copy_document)
        fields = ('audio_segment_id', 'delivery_event_id', 'mode', 'text', 'playback_rate', 'timeline_start_us', 'timeline_end_us', 'requires_visual_proof')
        actual = audio_program.get('segments')
        if audio_program.get('editing_route') != 'music_led' or not isinstance(actual, list) or [{key: row.get(key) for key in fields} for row in actual if isinstance(row, dict)] != [{key: row.get(key) for key in fields} for row in expected['segments']] or (len(actual) != len(expected['segments'])):
            raise StageContractError(f'{slot}REDACTED_223')
        return
    segments = audio_program.get('segments')
    beats = copy_document.get('beats')
    if not isinstance(segments, list) or not isinstance(beats, list):
        raise StageContractError(f'{slot}REDACTED_224')
    if len(segments) != len(beats):
        raise StageContractError(f'{slot}REDACTED_225')
    for index, (segment, beat) in enumerate(zip(segments, beats, strict=True), start=1):
        if not isinstance(segment, dict) or not isinstance(beat, dict):
            raise StageContractError(f'{slot}REDACTED_226{index}REDACTED_227')
        event_id = str(beat.get('event_id', ''))
        mode = str(beat.get('voice_mode', ''))
        if str(segment.get('delivery_event_id', '')) != event_id:
            raise StageContractError(f'{slot}REDACTED_226{index}REDACTED_228')
        if str(segment.get('mode', '')) != mode:
            raise StageContractError(f'{slot}REDACTED_226{index}REDACTED_229')
        expected_proof = False
        if segment.get('requires_visual_proof') is not expected_proof:
            raise StageContractError(f'{slot}REDACTED_226{index}REDACTED_230')

def _project_cleanup_proxy_support_intervals(package_root: Path, materials: dict[str, Any], plans: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    try:
        from scripts.aheng_source_cleanup import original_source_interval_from_cleanup_proxy
    except ImportError:
        from aheng_source_cleanup import original_source_interval_from_cleanup_proxy
    candidates = {str(row.get('candidate_id') or row.get('visual_candidate_id') or ''): row for row in materials.get('visual_candidates', []) if isinstance(row, dict)}
    projected = copy.deepcopy(plans)
    for plan in projected.values():
        for span in plan.get('visual_program', {}).get('spans', []):
            candidate = candidates.get(str(span.get('visual_candidate_id', '')))
            if candidate is None:
                continue
            mapped = original_source_interval_from_cleanup_proxy(span, package_root=package_root, candidate=candidate)
            if mapped is None:
                continue
            proxy_start = int(span['source_start_us'])
            display_offset = int(span.get('display_source_start_us', proxy_start)) - proxy_start
            span['source_start_us'], span['source_end_us'] = mapped
            original_path = (package_root / str(candidate['source_id'])).resolve()
            span['source_path'] = str(original_path)
            if 'path' in span:
                span['path'] = str(original_path)
            privacy_review = candidate.get('privacy_review')
            if not isinstance(privacy_review, dict):
                privacy_review = {}
            reviewed_full_interval = privacy_review.get('reviewed_full_interval') is True
            span['text_safety'] = {'review_method': str(privacy_review.get('review_method') or 'sampled_frame_model_review'), 'reviewed_full_interval': reviewed_full_interval, 'final_mp4_privacy_qa_required': not reviewed_full_interval, 'contact_result': str(privacy_review.get('contact_result') or 'clear'), 'regions': copy.deepcopy(privacy_review.get('regions') or [])}
            if 'display_source_start_us' in span:
                span['display_source_start_us'] = mapped[0] + display_offset
            source_mapping = span.get('source_timeline_mapping')
            if isinstance(source_mapping, dict):
                source_mapping['source_start_us'] = mapped[0]
                source_mapping['source_end_us'] = mapped[1]
    return projected

def _validate_plan_documents(package_root: Path, package_name: str, slots: list[str], plans: dict[str, dict[str, Any]], *, content_chain: tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]] | None=None, reservation_plans: dict[str, dict[str, Any]] | None=None, allocation: dict[str, Any] | None=None, visual_eligibility: dict[str, list[dict[str, Any]]] | None=None, recover_committed_slots: set[str] | None=None) -> None:
    materials, stories, copies = content_chain or _load_content_chain(package_root, slots)
    if visual_eligibility is None:
        option_paths = visual_option_artifact_paths(package_root, slots)
        if all((path.is_file() for path in option_paths.values())):
            saved_options = {key: read_json(path) for key, path in option_paths.items()}
            visual_eligibility = _visual_option_eligibility(slots, saved_options, materials=materials, audio_programs={slot: plans[slot]['audio_program'] for slot in slots})
    reservation_plans = reservation_plans if reservation_plans is not None else _load_reservation_plans(package_root, slots)
    support_validation_plans = _project_cleanup_proxy_support_intervals(package_root, materials, plans)
    validate_plan_support_bindings(materials, stories, copies, support_validation_plans, predecessor_plans=reservation_plans, allocation=allocation, visual_eligibility=visual_eligibility, recover_committed_slots=recover_committed_slots)
    for slot, plan in plans.items():
        if plan.get('project', {}).get('media_reuse_permission') != stories[slot].get('media_reuse_permission'):
            raise StageContractError(f'{slot}REDACTED_231')
        package = plan.get('package', {})
        if Path(str(package.get('root', ''))).expanduser().resolve() != package_root:
            raise StageContractError(f'{slot}REDACTED_232')
        if str(package.get('name', '')).strip() != package_name:
            raise StageContractError(f'{slot}REDACTED_233')
        if str(package.get('slot', '')).strip().upper() != slot:
            raise StageContractError(f'{slot}REDACTED_234')
        _assert_no_manual_reuse_escape(plan, slot)
        _validate_compiled_audio_semantics(plan, copies[slot], slot, stories[slot])
        program_contract_version = int(materials.get('program_model_contract_version', 0))
        program_required = program_contract_version >= 1
        compact_speed_required = program_contract_version >= PROGRAM_MODEL_CONTRACT_VERSION
        if program_required and (not (isinstance(plan.get('audio_program'), dict) and isinstance(plan.get('visual_program'), dict))):
            raise StageContractError(f'{slot}REDACTED_235')
        if isinstance(plan.get('audio_program'), dict):
            delivery_story = stories[slot].get('delivery_story')
            if not isinstance(delivery_story, dict):
                raise StageContractError(f'{slot}REDACTED_236')
            try:
                if compact_speed_required:
                    for segment in plan['audio_program'].get('segments', []):
                        if segment.get('mode') == 'original' and (not isinstance(segment.get('source_ranges'), list) or not isinstance(segment.get('pause_cleanup'), dict)):
                            raise ProgramModelError('REDACTED_237')
                validate_audio_program(plan['audio_program'], delivery_story)
                current_events = {str(item.get('event_id', '')): item for item in stories[slot].get('writing_context', {}).get('event_spine', []) if isinstance(item, dict) and str(item.get('event_id', ''))}
                current_original_beats = {str(item.get('event_id', '')) for item in copies[slot].get('beats', []) if isinstance(item, dict) and item.get('voice_mode') == 'original' and str(item.get('event_id', ''))}
                for segment in plan['audio_program'].get('segments', []):
                    if segment.get('visual_binding') != 'independent_voiceover':
                        continue
                    event_id = str(segment.get('delivery_event_id', ''))
                    event = current_events.get(event_id)
                    segment_source = str(segment.get('source_id', '')).replace('\\', '/').casefold()
                    event_source = str(event.get('source_id', '')).replace('\\', '/').casefold() if isinstance(event, dict) else ''
                    if segment.get('mode') != 'original' or event_id not in current_original_beats or (not event_source) or (segment_source != event_source):
                        raise StageContractError(f'{slot}REDACTED_238')
                validate_visual_program(plan['visual_program'], plan['audio_program'])
                _validate_original_aroll_sync(plan['audio_program'], plan['visual_program'], slot, package_root)
                if compact_speed_required:
                    try:
                        from scripts.aheng_program_model import validate_registered_original_speech_rate
                    except ImportError:
                        from aheng_program_model import validate_registered_original_speech_rate
                    validate_registered_original_speech_rate(plan['audio_program'], plan['visual_program'], current_operation_for_package(package_root), slot)
            except ProgramModelError as exc:
                raise StageContractError(f'{slot}: {exc}') from exc
            plan['program_structure_audit'] = analyze_program_structure(plan['audio_program'], plan['visual_program'], preserve_prepared_take_continuity=plan.get('project', {}).get('preserve_prepared_take_continuity') is True)
        validate_plan(plan, validated_story=stories[slot], validated_copy=copies[slot], validated_materials=materials, programs_prevalidated=True, copy_receipt_prevalidated=True)
        content_validation_plan = support_validation_plans[slot]
        validation_performance = content_validation_plan.get('packaging', {}).get('performance', {})
        if validation_performance.get('method') == 'reiyo_expression_v1':
            content_validation_plan = compile_reiyo_expression(copy.deepcopy(content_validation_plan), copies[slot], copy.deepcopy(validation_performance['decision']), copy.deepcopy(validation_performance['sound_catalog']))
        _validate_current_content_chain(content_validation_plan, package_root, validated_materials=materials, validated_story=stories[slot], validated_copy=copies[slot], copy_chain_prevalidated=True)
        _validate_compiled_overlay_timing(plan, copies[slot])
    audit = audit_delivery_diversity(package_root, focus_slots=slots, plan_overrides=plans, materials_override=materials)
    errors = [f'{slot}: {error}' for slot in slots for error in audit.get('errors_by_slot', {}).get(slot, [])]
    if errors:
        raise StageContractError('REDACTED_239' + '\n- '.join(errors))

def _validate_original_aroll_sync(audio_program: dict[str, Any], visual_program: dict[str, Any], slot: str, package_root: Path) -> None:
    spans = [row for row in visual_program.get('spans', []) if isinstance(row, dict) and row.get('role') == 'speaker_anchor']
    for segment in audio_program.get('segments', []):
        if not isinstance(segment, dict) or segment.get('mode') != 'original':
            continue
        if segment.get('visual_binding') == 'independent_voiceover':
            continue
        event_id = str(segment.get('delivery_event_id', ''))
        start = int(segment.get('timeline_start_us', -1))
        end = int(segment.get('timeline_end_us', -1))
        source_id = str(segment.get('source_id', '')).replace('\\', '/').casefold()
        try:
            from scripts.jianying.plan_builder import _probe_media_stream_bounds_us
        except ImportError:
            from jianying.plan_builder import _probe_media_stream_bounds_us
        video_start, video_end = _probe_media_stream_bounds_us(package_root / str(segment['source_id']), require_audio=False)['video']
        expected_gaps = []
        expected_ranges = []
        for mapping in segment.get('playback_mapping', []):
            a, b = (int(mapping['source_start_us']), int(mapping['source_end_us']))
            left, right = (max(a, video_start), min(b, video_end))
            t0 = start + int(mapping['playback_start_us'])
            t1 = start + int(mapping['playback_end_us'])
            if right <= left:
                expected_gaps.append((t0, t1))
                continue
            expected_ranges.append({'source_start_us': left, 'source_end_us': right})
            if left > a:
                expected_gaps.append((t0, t0 + round((left - a) / float(segment['playback_rate']))))
            if right < b:
                expected_gaps.append((t1 - round((b - right) / float(segment['playback_rate'])), t1))
        carriers = sorted([row for row in spans if event_id in {str(value) for value in row.get('supports_delivery_event_ids', [])} and int(row.get('timeline_start_us', -1)) < end and (int(row.get('timeline_end_us', -1)) > start)], key=lambda row: int(row.get('timeline_start_us', -1)))
        if visual_program.get('visual_layout') == SINGLE_TRACK:
            mappings = [{**row, 'timeline_start_us': start + int(row['playback_start_us']), 'timeline_end_us': start + int(row['playback_end_us'])} for row in segment.get('playback_mapping', [])]
            for carrier in carriers:
                left, right = (int(carrier['timeline_start_us']), int(carrier['timeline_end_us']))
                mapping = next((row for row in mappings if row['timeline_start_us'] <= left < right <= row['timeline_end_us']), None)
                path = str(carrier.get('source_path', carrier.get('path', ''))).replace('\\', '/').casefold()
                if mapping is None or not source_id or (not path.endswith(source_id)):
                    raise StageContractError(f'{slot}: {event_id}REDACTED_240')
                expected = slice_source_timeline_mapping(mapping, left, right)
                if any((int(carrier[key]) != int(expected[key]) for key in ('source_start_us', 'source_end_us'))):
                    raise StageContractError(f'{slot}: {event_id}REDACTED_241')
            continue
        if not carriers:
            raise StageContractError(f'{slot}: {event_id}REDACTED_242')
        cursor = start
        actual_ranges: list[dict[str, int]] = []
        for carrier in carriers:
            carrier_start = int(carrier.get('timeline_start_us', -1))
            carrier_end = int(carrier.get('timeline_end_us', -1))
            if carrier_start != cursor or carrier_end > end:
                raise StageContractError(f'{slot}: {event_id}REDACTED_243')
            source_path = str(carrier.get('source_path', carrier.get('path', '')))
            normalized_path = source_path.replace('\\', '/').casefold()
            if any((left <= carrier_start < carrier_end <= right for left, right in expected_gaps)):
                if carrier.get('carrier_only') is not True:
                    raise StageContractError(f'{slot}: {event_id}REDACTED_244')
                cursor = carrier_end
                continue
            if not source_id or not normalized_path.endswith(source_id):
                raise StageContractError(f'{slot}: {event_id}REDACTED_245')
            source_range = {'source_start_us': int(carrier.get('source_start_us', -1)), 'source_end_us': int(carrier.get('source_end_us', -1))}
            if actual_ranges and actual_ranges[-1]['source_end_us'] == source_range['source_start_us']:
                actual_ranges[-1]['source_end_us'] = source_range['source_end_us']
            else:
                actual_ranges.append(source_range)
            cursor = carrier_end
        if cursor != end or actual_ranges != expected_ranges:
            raise StageContractError(f'{slot}: {event_id}REDACTED_246')

def validate_plans(package_root: Path, package_name: str, slots: list[str], *, content_chain: tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]] | None=None) -> dict[str, dict[str, Any]]:
    try:
        from scripts.aheng_stage_contracts import is_bgm_refresh_operation, assert_bgm_refresh_plan
    except ImportError:
        from aheng_stage_contracts import is_bgm_refresh_operation, assert_bgm_refresh_plan
    try:
        operation = current_operation_for_package(package_root)
    except Exception:
        operation = {}
    if is_bgm_refresh_operation(operation, slots):
        return {slot: assert_bgm_refresh_plan(package_root, slot) for slot in slots}
    paths = _plan_paths(package_root, slots)
    plans = {slot: assert_current_stage(package_root, 'execution', slot) for slot in slots}
    audio_only = operation.get('revision_context', {}).get('copy_rework', {}).get('mode') == 'audio_only'
    if audio_only:
        try:
            from scripts.content_package_gate import _registered_package
        except ImportError:
            from content_package_gate import _registered_package
        record = _registered_package(load_state(), package_root)
        audio_only = record.get('stage') not in {'exported', 'technical_qa_passed', 'visual_qa_passed'}
    gaps = {slot: original_onset_preparation_gaps(plan, require_current_pause_cleanup=audio_only) for slot, plan in plans.items()}
    gaps = {slot: rows for slot, rows in gaps.items() if rows}
    if gaps:
        raise StageContractError('REDACTED_247' + json.dumps(gaps, ensure_ascii=False))
    if content_chain is None and all((plan.get('project', {}).get('visual_layout') == SINGLE_TRACK and plan.get('project', {}).get('cloud_cut_operation_id') for plan in plans.values())):
        content_chain = _load_locked_cloud_content_chain(package_root, slots)
    layouts: dict[str, list[str]] = {}
    for slot, plan in plans.items():
        layout = resolve_visual_layout(plan.get('project', {}).get('visual_layout'), default=DUAL_TRACK)
        layouts.setdefault(layout, []).append(slot)
    for layout_slots in layouts.values():
        layout_chain = None
        if content_chain is not None:
            materials, stories, copies = content_chain
            layout_chain = (materials, {slot: stories[slot] for slot in layout_slots}, {slot: copies[slot] for slot in layout_slots})
        _validate_plan_documents(package_root, package_name, layout_slots, {slot: plans[slot] for slot in layout_slots}, content_chain=layout_chain)
    return plans

def _project_contact_result(candidate_result: str, risk_overlaps: bool) -> str | None:
    if candidate_result == 'mosaic_required' and risk_overlaps:
        return 'native_editable_mosaic'
    if candidate_result in {'clear', 'mosaic_required'}:
        return 'clear'
    return None

def refresh_plan_privacy(plan, materials):
    candidates = {str(row.get('candidate_id', '')): row for row in materials.get('visual_candidates', []) if isinstance(row, dict)}
    program = plan.get('visual_program', {})
    for span in program.get('spans', []):
        candidate = candidates.get(str(span.get('visual_candidate_id', '')))
        if not isinstance(candidate, dict):
            continue
        contact_review_required = requires_storefront_contact_review(candidate)
        privacy = candidate.get('privacy_review') if contact_review_required else {'review_method': 'sampled_frame_model_review', 'reviewed_full_interval': False, 'contact_result': 'clear', 'regions': []}
        if not isinstance(privacy, dict):
            continue
        source_start = int(span.get('source_start_us', -1))
        source_end = int(span.get('source_end_us', -1))
        privacy_regions = privacy.get('regions', []) if isinstance(privacy.get('regions'), list) else []
        overlapping_regions = [copy.deepcopy(region) for region in privacy_regions if isinstance(region, dict) and source_end > int(region.get('start_us', 0)) and (source_start < int(region.get('end_us', 10 ** 18)))]
        mosaic_required = privacy.get('contact_result') == 'mosaic_required'
        risk_overlaps = mosaic_required and (not privacy_regions or bool(overlapping_regions))
        current_safety = span.get('text_safety')
        final_qa_required = contact_review_required
        if isinstance(current_safety, dict):
            final_qa_required = contact_review_required and (current_safety.get('final_mp4_privacy_qa_required') is True or privacy.get('reviewed_full_interval') is not True)
        span['text_safety'] = {'review_method': privacy.get('review_method', 'sampled_frame_model_review'), 'reviewed_full_interval': privacy.get('reviewed_full_interval', False), 'final_mp4_privacy_qa_required': final_qa_required, 'contact_result': _project_contact_result(str(privacy.get('contact_result', '')), risk_overlaps), 'regions': overlapping_regions}
    program['privacy_effects'] = compile_native_privacy_effects(program.get('spans', []), visual_layout=program.get('visual_layout', DUAL_TRACK))

def _compile_plan_bundle(package_root: Path, package_name: str, slots: list[str], bundle_path: Path, *, content_chain: tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]] | None=None) -> dict[str, dict[str, Any]]:
    plans = load_stage_bundle(bundle_path, phase=PHASE, package_root=package_root, package_name=package_name, slots=slots)
    content_chain = content_chain or _load_content_chain(package_root, slots)
    if bundle_path.name == 'execution-draft.json' and read_json(bundle_path).get('authoring_request', {}).get('scope') == 'canonical_visual_choice':
        _validate_plan_documents(package_root, package_name, slots, plans, content_chain=content_chain)
        return plans
    materials, stories, copies = content_chain
    visual_candidates = {str(item.get('candidate_id', '')).strip(): item for item in materials.get('visual_candidates', []) if isinstance(item, dict) and str(item.get('candidate_id', '')).strip()}
    for slot in slots:
        events = {str(item.get('event_id', '')).strip(): item for item in stories[slot].get('writing_context', {}).get('event_spine', []) if isinstance(item, dict) and str(item.get('event_id', '')).strip()}
        segments = plans[slot].get('audio_program', {}).get('segments', [])
        nodes = plans[slot].get('nodes', [])
        for beat_index, (segment, node) in enumerate(zip(segments, nodes, strict=True)):
            beat = copies[slot].get('beats', [])[beat_index]
            node['text'] = str(beat.get('text', ''))
            node['spoken_caption_text'] = 'REDACTED_248'.join(spoken_caption_units_for_beat(beat))
            node['caption_text'] = 'REDACTED_248'.join((str(item).strip() for item in subtitle_units_for_beat(beat)))
            segment['text'] = node['text']
            voice = node.get('voice') if isinstance(node, dict) else None
            if segment.get('mode') == 'tts':
                if not isinstance(voice, dict):
                    raise StageContractError(f'{slot}REDACTED_249')
                voice['backend'] = str(beat.get('tts_backend', 'sami'))
                voice['speaker'] = str(beat.get('speaker', voice.get('speaker', '')))
                voice['target_units'] = max(1, round((int(segment['timeline_end_us']) - int(segment['timeline_start_us'])) / 125000))
                continue
            if segment.get('mode') != 'original':
                continue
            source_ranges = segment.get('source_ranges')
            if not isinstance(source_ranges, list) or not source_ranges:
                raise StageContractError(f'{slot}REDACTED_250')
            segment['source_start_us'] = int(source_ranges[0]['source_start_us'])
            segment['source_end_us'] = int(source_ranges[-1]['source_end_us'])
            event = events.get(str(segment.get('delivery_event_id', '')).strip())
            if not isinstance(event, dict) or not isinstance(voice, dict):
                raise StageContractError(f'{slot}REDACTED_251')
            voice['source_start_us'] = segment['source_start_us']
        for span in plans[slot].get('visual_program', {}).get('spans', []):
            if not isinstance(span, dict):
                continue
            candidate = visual_candidates.get(str(span.get('visual_candidate_id', '')).strip())
            if not isinstance(candidate, dict):
                continue
            proof_tags = candidate.get('proof_tags')
            span['proof_tags'] = copy.deepcopy(proof_tags) if isinstance(proof_tags, list) else []
            identity_anchor = observed_store_identity_anchor(candidate)
            if identity_anchor is not None:
                span['identity_anchor'] = identity_anchor
        refresh_plan_privacy(plans[slot], materials)
        compile_copy_overlays(plans[slot], copies[slot])
    for slot in slots:
        for span in plans[slot].get('visual_program', {}).get('spans', []):
            safety = span.get('text_safety') if isinstance(span, dict) else None
            if isinstance(safety, dict):
                safety.setdefault('final_mp4_privacy_qa_required', True)
    _validate_plan_documents(package_root, package_name, slots, plans, content_chain=content_chain)
    return plans

def _production_config() -> dict[str, Any]:
    path = WORKSPACE_ROOT / 'config' / 'aheng_production.json'
    value = read_json(path)
    if value.get('schema_version') != 1:
        raise StageContractError(f'REDACTED_252{path}')
    for field in ('jianying_drafts_root', 'native_template_donor', 'bgm', 'sfx'):
        target = Path(str(value.get(field, ''))).expanduser().resolve()
        if not target.exists():
            raise StageContractError(f'REDACTED_253{field}REDACTED_254{target}')
        value[field] = str(target)
    for field in ('color_preset', 'quality_preset'):
        if not isinstance(value.get(field), dict) or not value[field]:
            raise StageContractError(f'REDACTED_255{field}: {path}')
    try:
        from scripts.aheng_bgm_database import load_bgm_database
    except ImportError:
        from aheng_bgm_database import load_bgm_database
    try:
        value['food_bgm_catalog'] = load_bgm_database()
    except ValueError as exc:
        raise StageContractError(str(exc)) from exc
    for catalog_name in ('food_sticker_catalog', 'food_native_effect_catalog'):
        catalog = value.get(catalog_name)
        if not isinstance(catalog, dict) or not catalog:
            raise StageContractError(f'REDACTED_256{catalog_name}: {path}')
    material_catalog_path = Path(str(value.get('learned_material_catalog', ''))).expanduser().resolve()
    if not material_catalog_path.is_file():
        raise StageContractError(f'REDACTED_257{material_catalog_path}')
    material_catalog = read_json(material_catalog_path)
    if material_catalog.get('schema_version') != 1 or material_catalog.get('catalog_id') != 'aheng_editing_materials_v1':
        raise StageContractError(f'REDACTED_258{material_catalog_path}')
    catalog_bindings = {'sound_effects': 'expression_sounds', 'stickers': 'food_sticker_catalog', 'native_effects': 'food_native_effect_catalog', 'native_transitions': 'native_transition_catalog', 'effect_caption_presets': 'effect_caption_presets'}
    material_index: dict[str, dict[str, Any]] = {str(row['material_id']): row for row in value['food_bgm_catalog'].values() if isinstance(row, dict) and str(row.get('material_id', '')).strip()}
    for section, config_field in catalog_bindings.items():
        rows = material_catalog.get(section)
        if not isinstance(rows, dict) or not rows:
            raise StageContractError(f'REDACTED_259{section}: {material_catalog_path}')
        value[config_field] = copy.deepcopy(rows)
        for row in rows.values():
            if isinstance(row, dict) and str(row.get('material_id', '')).strip():
                material_index[str(row['material_id'])] = row
    for section in ('learned_audio_events', 'frame_style_references', 'effect_caption_references'):
        rows = material_catalog.get(section)
        if not isinstance(rows, list):
            raise StageContractError(f'REDACTED_260{section}: {material_catalog_path}')
        for row in rows:
            if isinstance(row, dict) and str(row.get('material_id', '')).strip():
                material_index[str(row['material_id'])] = row
    for row in material_catalog.get('native_styled_texts', {}).values():
        material_index[str(row['material_id'])] = row
    editing_recipes = material_catalog.get('REDACTED_93')
    if not isinstance(editing_recipes, dict) or not editing_recipes:
        raise StageContractError(f'REDACTED_261{material_catalog_path}')
    for recipe_id, recipe in editing_recipes.items():
        if not isinstance(recipe, dict) or recipe.get('availability') != 'REDACTED_262':
            raise StageContractError(f'REDACTED_263{recipe_id}')
        for component in recipe.get('materials', []):
            if str(component.get('material_id', '')) not in material_index:
                raise StageContractError(f'REDACTED_264{recipe_id}')
    value['learned_material_catalog'] = str(material_catalog_path)
    value['material_catalog'] = material_catalog
    value['material_index'] = material_index
    value['REDACTED_93'] = copy.deepcopy(editing_recipes)
    return value

def select_food_bgm(config: dict[str, Any], story: dict[str, Any], nodes: list[dict[str, Any]], *, reference_sample_id: str='', excluded_ids: list[str] | None=None, stable_key: str='') -> dict[str, Any]:
    text = ' '.join([str(story.get('current_requirement', '')), str(story.get('conversion_mode', '')), *(str(node.get('text', '')) for node in nodes)])
    try:
        from scripts.aheng_bgm_database import choose_bgm
    except ImportError:
        from aheng_bgm_database import choose_bgm
    creator_id = str(story.get('creator_id', ''))
    return choose_bgm(text, reference_sample_id=reference_sample_id, creator_ids=[creator_id] if creator_id else [], excluded_ids=excluded_ids or [], stable_key=stable_key)

def select_creator_bgm(config: dict[str, Any], creator_id: str, nodes: list[dict[str, Any]], *, reference_sample_id: str='', excluded_ids: list[str] | None=None, stable_key: str='') -> dict[str, Any] | None:
    try:
        from scripts.aheng_bgm_database import choose_bgm
    except ImportError:
        from aheng_bgm_database import choose_bgm
    return choose_bgm(' '.join((str(node.get('text', '')) for node in nodes)), reference_sample_id=reference_sample_id, creator_ids=[creator_id] if creator_id else [], excluded_ids=excluded_ids or [], stable_key=stable_key)

def _editing_visual_evidence_by_node(nodes: list[dict[str, Any]], audio_program: dict[str, Any], visual_program: dict[str, Any]) -> list[dict[str, Any]]:
    audio_segments = audio_program.get('segments', [])
    visual_spans = visual_program.get('spans', [])
    if not isinstance(audio_segments, list) or len(audio_segments) != len(nodes):
        raise StageContractError('REDACTED_265')
    if not isinstance(visual_spans, list):
        raise StageContractError('REDACTED_266')
    evidence: list[dict[str, Any]] = []
    for node_index, segment in enumerate(audio_segments):
        if not isinstance(segment, dict):
            raise StageContractError(f'REDACTED_267{node_index}REDACTED_268')
        start_us = int(segment.get('timeline_start_us', -1))
        end_us = int(segment.get('timeline_end_us', -1))
        audio_segment_id = str(segment.get('audio_segment_id', ''))
        delivery_event_id = str(segment.get('delivery_event_id', ''))
        matched: list[dict[str, Any]] = []
        for span in visual_spans:
            if not isinstance(span, dict):
                continue
            supported_audio = {str(value) for value in span.get('supports_audio_segment_ids', [])}
            supported_events = {str(value) for value in span.get('supports_delivery_event_ids', [])}
            span_start = int(span.get('timeline_start_us', -1))
            span_end = int(span.get('timeline_end_us', -1))
            overlaps = start_us < span_end and end_us > span_start
            if not (audio_segment_id in supported_audio or delivery_event_id in supported_events or overlaps):
                continue
            from scripts.aheng_editing_model import project_action_landmarks
            matched.append({'visual_span_id': str(span.get('visual_span_id', '')), 'timeline_start_us': span_start, 'timeline_end_us': span_end, 'role': str(span.get('role', '')), 'visible_evidence': str(span.get('visible_evidence', '')), 'semantic_unit': str(span.get('semantic_unit', '')), **({'creative_treatment': copy.deepcopy(span['creative_treatment'])} if span.get('creative_treatment') else {}), **({'color_grade': copy.deepcopy(span['color_grade'])} if span.get('color_grade') else {}), 'proof_tags': copy.deepcopy(span.get('proof_tags', [])), 'source_file': Path(str(span.get('source_path') or span.get('path') or '')).name, 'source_path': str(span.get('source_path') or span.get('path') or ''), **{key: span[key] for key in ('source_start_us', 'source_end_us') if key in span}, 'clip_settings': copy.deepcopy(span.get('clip_settings', {})), 'source_dimensions': copy.deepcopy(span.get('source_dimensions', {})), 'framing_keyframes': copy.deepcopy(span.get('framing_keyframes', [])), 'opacity_keyframes': copy.deepcopy(span.get('opacity_keyframes', [])), **({'speed_curve': copy.deepcopy(span['speed_curve'])} if span.get('speed_curve') else {}), 'source_timeline_mapping': copy.deepcopy(span.get('source_timeline_mapping', {})), 'action_landmarks': project_action_landmarks(span), **({key: copy.deepcopy(span[key]) for key in ('action_highlight', 'action_apex_timeline_us', 'action_apex_timing_source') if key in span} if span.get('action_highlight') else {})})
        evidence.append({'node': node_index, 'audio_segment_id': audio_segment_id, 'delivery_event_id': delivery_event_id, 'timeline_start_us': start_us, 'timeline_end_us': end_us, 'selected_visual_spans': matched})
    return evidence

def _operation_editing_reference(operation):
    if not operation.get('execution_config', {}).get('editing_reference_manifest'):
        return None
    from scripts.reference_color import _reference
    reference, _images, reference_id = _reference({'reference_manifest': operation['execution_config']['editing_reference_manifest']})
    return {**reference, 'reference_id': reference_id}

def _native_packaging_rejection(package_root: Path, slot: str, operation_id: str) -> dict[str, Any]:
    plan_path = package_root / 'REDACTED_162' / f'{slot}REDACTED_85'
    result_path = package_root / 'REDACTED_83' / 'execution-model-result.json'
    candidates = []
    plan = {}
    if plan_path.is_file():
        plan = read_json(plan_path)
        candidates.append(plan.get('workflow_rejection', {}))
    if result_path.is_file():
        record = read_json(result_path)
        candidates.append(record.get('packaging_rejection', {}).get(slot, {}))
        if record.get('operation_id') == operation_id:
            reviewed = record.get('semantic_matching', {}).get('reviewed_packaging_rejections', {}).get(slot, {})
            marker = plan.get('packaging', {}).get('REDACTED_92', {}).get('REDACTED_269', {})
            if reviewed and (not (marker.get('operation_id') == operation_id and marker.get('REDACTED_270') == reviewed.get('REDACTED_271') and (marker.get('review_feedback') == reviewed.get('reason')))):
                candidates.append(reviewed)
    return next((row for row in candidates if isinstance(row, dict) and row.get('operation_id') == operation_id and (row.get('scope_kind') == 'packaging') and (row.get('choices', {}).get('method') in {'editing_model_v1', 'reiyo_expression_v1'})), {})

def _rework_owns_current_visual(package_root, slot, operation, plan):
    operation_id = str(operation.get('operation_id', ''))
    rejection = plan.get('workflow_rejection', {})
    scoped_visual = rejection.get('operation_id') == operation_id and rejection.get('visual_target', {}).get('method') == 'qa_visible_spans'
    if not (scoped_visual or _native_packaging_rejection(package_root, slot, operation_id)):
        return False
    draft_path = package_root / 'REDACTED_83' / 'execution-draft.json'
    result_path = package_root / 'REDACTED_83' / 'execution-model-result.json'
    if not draft_path.is_file() or not result_path.is_file():
        return False
    draft, result = (read_json(draft_path), read_json(result_path))
    artifact = draft.get('artifacts', {}).get(slot, {})
    return bool(result.get('operation_id') == operation_id and draft.get('authoring_request', {}).get('instruction') == operation.get('user_text') and (artifact.get('project', {}).get('name') == plan.get('project', {}).get('name')) and (artifact.get('visual_program') == plan.get('visual_program')))

def packaging_review_pictures(rejection: dict[str, Any], images: list[str]) -> dict[str, Any]:
    source = Path(str(rejection.get('source', '')))
    if source.suffix.lower() != 'REDACTED_85' or not source.is_file():
        return {}
    review = read_json(source)
    if review.get('operation_id') != rejection.get('operation_id'):
        return {}
    frames = []
    for frame in review.get('frames', []):
        row = {'path': frame} if isinstance(frame, str) else dict(frame)
        path = Path(row['path'])
        if not path.is_absolute():
            path = source.parent / path
        if not path.is_file():
            continue
        image_path = str(path.resolve())
        if image_path not in images:
            images.append(image_path)
        frames.append({**row, 'path': image_path, 'image_number': images.index(image_path) + 1})
    if not frames:
        return {}
    return {key: copy.deepcopy(review[key]) for key in ('project', 'video', 'sha256', 'timeline_in', 'fps', 'visual_findings', 'audio_auditioned', 'whole_clip_accepted') if key in review} | {'frames': frames, 'meaning': 'REDACTED_272'}

def _packaging_source_validity(work):
    sources = {}
    for page in work.get('current_canvas_pictures', {}).values():
        for sample in page.get('samples', []):
            source = sample.get('source_identity', {})
            if source.get('path'):
                sources[str(Path(source['path']).resolve()).casefold()] = source
    valid = {}
    for key, source in sources.items():
        try:
            stat = Path(source['path']).stat()
            valid[key] = stat.st_size == source.get('bytes') and stat.st_mtime_ns == source.get('modified_ns')
        except FileNotFoundError:
            valid[key] = False
    return valid

def local_visual_repair_baseline(package_root, slot, story, operation_id):
    repair = story.get('local_visual_repair', {})
    if not repair:
        return {}
    if repair.get('operation_id') != operation_id:
        raise StageContractError('REDACTED_273')
    path = Path(repair['baseline_plan_path'])
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != repair['baseline_plan_sha256']:
        raise StageContractError('REDACTED_274')
    plan = json.loads(content.decode('utf-8-sig'))
    if plan.get('package', {}).get('slot') != slot or Path(plan.get('package', {}).get('root', '')).resolve() != package_root.resolve():
        raise StageContractError('REDACTED_275')
    record_path = Path(plan.get('packaging', {}).get('REDACTED_92', {}).get('REDACTED_106', ''))
    if record_path.is_file():
        plan['REDACTED_276'] = read_json(record_path)
        plan['_source_validity'] = _packaging_source_validity(plan['REDACTED_276'].get('work_identity', {}))
    return plan

def retain_local_framing_inputs(baseline, program):
    previous = {s['visual_span_id']: s for s in baseline.get('visual_program', {}).get('spans', [])}
    for span in program.get('spans', []):
        old = previous.get(span['visual_span_id'])
        if old and baseline.get('_source_validity', {}).get(str(Path(span.get('source_path', '')).resolve()).casefold()) and all((old.get(k) == span.get(k) for k in ('source_path', 'source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us', 'speed_curve', 'freeze_frame'))) and (old.get('creative_treatment', {}).get('framing') == span.get('creative_treatment', {}).get('framing')):
            for key in ('clip_settings', 'framing'):
                if key in old:
                    span[key] = copy.deepcopy(old[key])

def retain_local_color_inputs(baseline, program):
    retained = []
    previous = {s['visual_span_id']: s for s in baseline.get('visual_program', {}).get('spans', [])}
    for span in program.get('spans', []):
        old = previous.get(span['visual_span_id'])
        if old and baseline.get('_source_validity', {}).get(str(Path(span.get('source_path', '')).resolve()).casefold()) and all((old.get(k) == span.get(k) for k in ('source_path', 'source_start_us', 'source_end_us'))) and (old.get('creative_treatment', {}).get('color') == span.get('creative_treatment', {}).get('color')):
            span['color_grade'] = copy.deepcopy(old.get('color_grade', {}))
            if span['color_grade'].get('lighting_group'):
                retained.append(span['visual_span_id'])
    return retained

def retain_packaging_color_inputs(package_root, slot, operation, program):
    path = _plan_paths(package_root, [slot])[slot]
    if not path.is_file():
        return []
    baseline = read_json(path)
    rejection = baseline.get('workflow_rejection', {})
    kinds = set(rejection.get('material_kinds', []))
    if rejection.get('scope_kind') != 'packaging' or rejection.get('operation_id') != operation['operation_id'] or (not kinds) or kinds - {'sticker', 'sound', 'text', 'effect', 'transition'}:
        return []
    record = Path(baseline.get('packaging', {}).get('REDACTED_92', {}).get('REDACTED_106', ''))
    if not record.is_file():
        return []
    baseline['_source_validity'] = _packaging_source_validity(read_json(record).get('work_identity', {}))
    return retain_local_color_inputs(baseline, program)

def local_packaging_recovery(baseline, story, nodes, visual_evidence, anchors, editing_instruction, user_requirements):
    repair = story.get('local_visual_repair', {})
    receipt = baseline.get('packaging', {}).get('REDACTED_92', {})
    path = Path(receipt.get('REDACTED_106', ''))
    if not repair or not path.is_file():
        return None
    record = baseline.get('REDACTED_276') or read_json(path)
    work = record.get('work_identity', {})
    current_nodes = [{'text': str(n.get('text', '')), 'voice_duration_us': int(n.get('voice', {}).get('duration_us', 0))} for n in nodes]
    if work.get('editing_instruction') != editing_instruction or work.get('user_requirements') != user_requirements or work.get('creative_goal') != story.get('creative_goal') or (len(work.get('nodes', [])) != len(current_nodes)) or (len(work.get('semantic_anchors_by_node') or []) != len(current_nodes)):
        return None
    source_validity = baseline.get('_source_validity') or _packaging_source_validity(work)
    old_evidence = {row['node']: row for row in work.get('visual_evidence', [])}
    component_names = 'REDACTED'
    scopes = {}
    for row in visual_evidence:
        index = row['node']
        old = old_evidence.get(index)
        if old is None or work['nodes'][index] != current_nodes[index] or anchors is None or (work.get('semantic_anchors_by_node', [])[index] != anchors[index]):
            continue
        before, after = (copy.deepcopy(old), copy.deepcopy(row))
        old_spans, new_spans = (before.pop('selected_visual_spans'), after.pop('selected_visual_spans'))
        if before != after or len(old_spans) != len(new_spans):
            continue
        changed = set()
        compatible = True
        for previous, current in zip(old_spans, new_spans, strict=True):
            if not source_validity.get(str(Path(current.get('source_path', '')).resolve()).casefold()):
                compatible = False
                break
            old_treatment, new_treatment = (previous.pop('creative_treatment', {}), current.pop('creative_treatment', {}))
            for field in old_treatment.keys() | new_treatment.keys():
                if old_treatment.get(field) != new_treatment.get(field):
                    if field not in component_names:
                        compatible = False
                    else:
                        changed.update(component_names[field])
            for field, component in (('clip_settings', 'framing'), ('color_grade', 'color')):
                if previous.pop(field, {}) != current.pop(field, {}):
                    changed.add(component)
            if previous != current:
                compatible = False
        if compatible:
            scopes[str(index)] = sorted(changed)
    if not scopes:
        return None
    raw = json.loads(record['response_text'])
    return {'instruction': 'REDACTED_277', 'review_feedback': repair['reviewed_reason'], 'previous_choices': {**copy.deepcopy(receipt), 'method': 'editing_model_v1', 'ordinary_captions': copy.deepcopy(raw['ordinary_captions'])}, 'component_changes_by_node': scopes, 'preserve_bgm': story.get('music_clock', {}).get('bgm_id') == receipt.get('bgm_id'), 'preserve_ordinary_captions': work.get('nodes') == current_nodes and work.get('semantic_anchors_by_node') == anchors}

def _packaging_rejection_for_native(record, slot, operation_id, plan_rejection=None):
    if str(record.get('operation_id', '')) != str(operation_id):
        return {}
    rejection = plan_rejection or record.get('packaging_rejection', {}).get(slot)
    if not rejection:
        reviewed = record.get('semantic_matching', {}).get('reviewed_rejections', {}).get(slot)
        if reviewed and reviewed.get('scope_kind') == 'packaging':
            rejection = reviewed
    if rejection:
        return copy.deepcopy(rejection)
    consumed = record.get('semantic_matching', {}).get('reviewed_packaging_rejections', {}).get(slot)
    if consumed and str(consumed.get('operation_id', '')) == str(operation_id):
        return copy.deepcopy(consumed)
    revision = record.get('semantic_matching', {}).get('request_input', {}).get('packaging', {}).get(slot, {}).get('revision', {})
    if not str(revision.get('reason', '')).strip():
        return {}
    return {'scope_kind': 'packaging', 'operation_id': operation_id, 'reason': revision['reason'], 'choices': copy.deepcopy(revision.get('prior_decision', {}))}

def _native_packaging_recovery_baseline(rejection, prior_plan):
    choices = (rejection or {}).get('choices', {})
    if not isinstance(choices, dict):
        return copy.deepcopy(rejection or {})
    if choices.get('method') == 'editing_model_v1':
        return copy.deepcopy(rejection)
    if choices.get('method') != 'reiyo_expression_v1':
        return copy.deepcopy(rejection or {})
    receipt = (prior_plan or {}).get('packaging', {}).get('REDACTED_92', {})
    decisions = receipt.get('decisions')
    if not isinstance(decisions, list):
        return {}
    return {**copy.deepcopy(rejection), 'choices': {'method': 'editing_model_v1', 'decisions': copy.deepcopy(decisions), 'REDACTED_106': receipt.get('REDACTED_106', '')}}

def _native_packaging_layout_can_be_reused(prior_plan, audio_program, visual_program, reauthor):
    if prior_plan.get('audio_program') != audio_program:
        return False
    rejection = prior_plan.get('workflow_rejection', {})
    if reauthor and rejection.get('scope_kind') == 'packaging':
        return True
    return not rejection and prior_plan.get('visual_program') == visual_program

def apply_creator_editing_model(package_root: Path, slot: str, story: dict[str, Any], copy_document: dict[str, Any], nodes: list[dict[str, Any]], audio_program: dict[str, Any], visual_program: dict[str, Any], *, runner: Any | None=None, excluded_bgm_ids: list[str] | None=None, picture_provider: Any | None=None, repair_baseline: dict[str, Any] | None=None, timeout_seconds: int=600) -> dict[str, Any] | None:
    operation = current_operation_for_package(package_root)
    execution_record_path = package_root / 'REDACTED_83' / 'execution-model-result.json'
    reauthor_native_packaging = bool(_native_packaging_rejection(package_root, slot, str(operation.get('operation_id', ''))))
    if any(('REDACTED_278' in node or 'editing_cues' in node or 'editing_material_bindings' in node for node in nodes)):
        if not reauthor_native_packaging:
            return None
        nodes = copy.deepcopy(nodes)
        for node in nodes:
            for field in ('REDACTED_278', 'editing_cues', 'editing_material_bindings', 'REDACTED_279', 'editing_shot_intents'):
                node.pop(field, None)
    copy_reference = copy_document.get('reference_input')
    delivery_story = story.get('delivery_story')
    reference_sample_id = str(copy_document.get('reference_sample_id') or (copy_reference.get('sample_id') if isinstance(copy_reference, dict) else '') or story.get('reference_sample_id') or (delivery_story.get('reference_sample_id') if isinstance(delivery_story, dict) else '') or '').strip()
    try:
        from scripts.aheng_editing_model import production_editing_context, decide_content_package_editing, native_ordinary_caption_styles, select_goal_context
    except ImportError:
        from aheng_editing_model import production_editing_context, decide_content_package_editing, native_ordinary_caption_styles, select_goal_context
    packaging_recovery_requirement = None
    expression_revision_feedback = None
    rejection = {}
    expression_decision = None
    if execution_record_path.is_file():
        execution_record = read_json(execution_record_path)
        if str(execution_record.get('operation_id', '')) == str(operation.get('operation_id', '')):
            expression_decision = copy.deepcopy(execution_record.get('result', {}).get('slot_packaging', {}).get(slot))
            plan_path = package_root / 'REDACTED_162' / f'{slot}REDACTED_85'
            registered_plan = read_json(plan_path) if plan_path.is_file() else {}
            plan_rejection = registered_plan.get('workflow_rejection', {})
            if plan_rejection.get('scope_kind') != 'packaging':
                plan_rejection = {}
            rejection = _packaging_rejection_for_native(execution_record, slot, operation['operation_id'], plan_rejection)
            if isinstance(rejection.get('choices'), dict) and rejection['choices'].get('method') == 'reiyo_expression_v1':
                expression_revision_feedback = {key: copy.deepcopy(rejection[key]) for key in ('reason', 'source', 'operation_id', 'REDACTED_271') if key in rejection}
            rejection = _native_packaging_recovery_baseline(rejection, registered_plan)
            if isinstance(rejection, dict) and str(rejection.get('operation_id', '')) == str(operation.get('operation_id', '')) and str(rejection.get('reason', '')).strip():
                packaging_recovery_requirement = {'instruction': 'REDACTED_280', 'review_feedback': str(rejection['reason']).strip(), 'previous_choices': copy.deepcopy(rejection.get('choices', {})), 'operation_id': str(operation['operation_id']), 'REDACTED_270': rejection.get('REDACTED_271', 0), **({'material_kinds': copy.deepcopy(rejection['material_kinds'])} if rejection.get('material_kinds') else {}), **({'visual_span_ids': copy.deepcopy(rejection['visual_span_ids'])} if rejection.get('visual_span_ids') else {}), **({'component_changes_by_node': copy.deepcopy(rejection['component_changes_by_node'])} if rejection.get('component_changes_by_node') else {})}
    expression_resource_requests = _actionable_packaging_missing_resources(expression_decision)
    family_context = production_editing_context(story.get('editing_route') or operation.get('editing_routes_by_slot', {}).get(slot, 'voice_led'), operation=operation, slot=slot)
    creator_route = family_context['creator_ids']
    receipt_creator_id = family_context['editing_family']
    visual_evidence = _editing_visual_evidence_by_node(nodes, audio_program, visual_program)
    all_anchors = {str(anchor.get('anchor_id')): anchor for anchor in audio_program.get('semantic_time_anchors', []) if isinstance(anchor, dict) and anchor.get('anchor_id')}
    semantic_anchors_by_node: list[list[dict[str, Any]]] = []
    for node_index, segment in enumerate(audio_program.get('segments', [])):
        segment_start_us = int(segment.get('timeline_start_us', 0))
        rows = []
        for anchor_id in segment.get('semantic_time_anchor_ids', []):
            anchor = all_anchors.get(str(anchor_id))
            if not anchor:
                continue
            rows.append({'anchor_id': str(anchor_id), 'text': str(anchor.get('text', '')), 'node_offset_start_us': max(0, int(anchor.get('timeline_start_us', segment_start_us)) - segment_start_us), 'node_offset_end_us': max(0, int(anchor.get('timeline_end_us', segment_start_us)) - segment_start_us)})
        semantic_anchors_by_node.append(rows)
    measured_semantic_anchors = semantic_anchors_by_node if semantic_anchors_by_node and all(semantic_anchors_by_node) else None
    canvas_pictures, canvas_images = (None, [])
    prior_plan_path = package_root / 'REDACTED_162' / f'{slot}REDACTED_85'
    prior_plan = (repair_baseline if repair_baseline is not None else local_visual_repair_baseline(package_root, slot, story, operation['operation_id'])) or (read_json(prior_plan_path) if prior_plan_path.is_file() else {})
    editing_instruction = visual_instruction_for_operation(operation, str(story.get('current_requirement', '')))
    user_requirements = execution_user_requirements_for_slot({'user_requirements': execution_user_requirements(current_requirement_for_package(package_root), operation)}, slot)
    if packaging_recovery_requirement is None:
        packaging_recovery_requirement = local_packaging_recovery(prior_plan, story, nodes, visual_evidence, measured_semantic_anchors, editing_instruction, user_requirements)
    packaging_recovery_requirement = retain_packaging_global_settings(packaging_recovery_requirement, prior_plan)
    motion_review_packaging = {}
    prior_segments = prior_plan.get('audio_program', {}).get('segments', [])
    current_segments = audio_program.get('segments', [])
    prior_spans = {row['visual_span_id']: row for row in prior_plan.get('visual_program', {}).get('spans', [])}
    current_spans = {row['visual_span_id']: row for row in visual_program.get('spans', [])}
    motion_items = []
    for item in prior_plan.get('packaging', {}).get('stickers', []):
        node = int(item['node'])
        span_id = item.get('selection', {}).get('model_cue', {}).get('visual_span_id')
        previous, current = (prior_spans.get(span_id), current_spans.get(span_id))
        if previous is None or current is None or (not 0 <= node < min(len(prior_segments), len(current_segments))):
            continue
        if any((previous.get(key) != current.get(key) for key in ('source_path', 'source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us', 'speed_curve', 'freeze_frame'))):
            continue
        if any((prior_segments[node].get(key) != current_segments[node].get(key) for key in ('timeline_start_us', 'timeline_end_us'))):
            continue
        motion_items.append(copy.deepcopy(item))
    if motion_items:
        motion_review_packaging = {'stickers': motion_items}
    if runner is None or picture_provider is not None:
        if picture_provider is None:
            try:
                from scripts.edit_plan_preflight import composition_review_input
            except ImportError:
                from edit_plan_preflight import composition_review_input
            picture_provider = composition_review_input
        canvas_pictures, canvas_images = picture_provider({slot: {'package': {'slot': slot}, 'project': {'width': 1080, 'height': 1920}, 'nodes': nodes, 'audio_program': audio_program, 'visual_program': visual_program, 'packaging': motion_review_packaging}}, package_root)
    if packaging_recovery_requirement:
        from scripts.content_package_gate import load_state, _registered_package, _verified_registered_project, verified_packaging_revision_project
        active = _registered_package(load_state(), package_root)
        registered = active.get('evidence', {}).get('jianying_projects', {}).get(slot)
        if registered and registered.get('name') == prior_plan.get('project', {}).get('name') and _native_packaging_layout_can_be_reused(prior_plan, audio_program, visual_program, reauthor_native_packaging):
            draft = Path(registered['path'])
            if (draft / 'draft_content.json').is_file():
                if reauthor_native_packaging and prior_plan.get('workflow_rejection', {}).get('scope_kind') == 'packaging':
                    verified_packaging_revision_project(active, slot, prior_plan, operation['operation_id'])
                else:
                    _verified_registered_project(active, slot)
                from scripts.aheng_music_led import native_revision_parameters
                from scripts.aheng_editing_model import retain_saved_native_text_layout
                from scripts.jianying.reiyo_frame_clock import frame_realization_for_build
                native = native_revision_parameters(draft)
                packaging_recovery_requirement['saved_native_timeline'] = native
                packaging_recovery_requirement['previous_choices'] = retain_saved_native_text_layout(packaging_recovery_requirement['previous_choices'], prior_plan, native, frame_realization_for_build(registered))
        try:
            from scripts.aheng_editing_model import rebase_previous_picture_bindings
        except ImportError:
            from aheng_editing_model import rebase_previous_picture_bindings
        previous, sample_map = rebase_previous_picture_bindings(packaging_recovery_requirement['previous_choices'], canvas_pictures or {})
        packaging_recovery_requirement['previous_choices'] = previous
        packaging_recovery_requirement['previous_sample_id_map'] = sample_map
        rendered_review = packaging_review_pictures(rejection, canvas_images) if rejection else {}
        if rendered_review:
            packaging_recovery_requirement['rendered_review'] = rendered_review
    previous_screen_texts = []
    if prior_plan:
        previous_screen_texts = [{key: copy.deepcopy(item[key]) for key in ('text', 'text_display_scope') if key in item} for item in prior_plan.get('packaging', {}).get('native_templates', {}).get('items', []) if str(item.get('text', '')).strip()]
    expression_reference = operation.get('execution_config', {}).get('expression_reference_manifest')
    expression_operation = copy.deepcopy(operation)
    if expression_reference:
        expression_operation.setdefault('execution_config', {})['editing_reference_manifest'] = expression_reference
    current_editing_reference = None
    if expression_operation.get('execution_config', {}).get('editing_reference_manifest'):
        from scripts.reference_color import _reference
        reference, reference_images, reference_id = _reference({'reference_manifest': expression_operation['execution_config']['editing_reference_manifest']})
        current_editing_reference = {**reference, 'reference_id': reference_id, 'image_numbers': list(range(len(canvas_images) + 1, len(canvas_images) + len(reference_images) + 1))}
        canvas_images = [*canvas_images, *reference_images]
    upstream_editing_evidence = {}
    if current_editing_reference and current_editing_reference.get('video_path'):
        from scripts.aheng_edit_intent import analyze_reference, review_plan
        upstream_editing_evidence = {'reference_edit_events': analyze_reference(WORKSPACE_ROOT / current_editing_reference['video_path']), 'cutclaw_source_review': review_plan({'visual_program': visual_program})}
    from scripts.aheng_music_led import bound_music_reference
    from scripts.aheng_editing_model import context_for_goal
    family_context, reference_images = bound_music_reference(expression_operation, family_context)
    if expression_reference:
        reference_image_numbers = {}
        for index, image in enumerate(reference_images, 1):
            image = Path(image).resolve()
            existing = [Path(value).resolve() for value in canvas_images]
            if image not in existing:
                canvas_images.append(image)
                existing.append(image)
            reference_image_numbers[index] = existing.index(image) + 1
        for timeline in family_context.get('complete_observed_timelines', []):
            for sheet in timeline.get('reference_frame_sheets', {}).get('sheets', []):
                local_number = sheet.get('image_number')
                if local_number in reference_image_numbers:
                    sheet['image_number'] = reference_image_numbers[local_number]
    family_context = context_for_goal(family_context, story.get('creative_goal'))
    semantic_path = package_root / 'REDACTED_218'
    if not story.get('creative_goal') and semantic_path.is_file():
        semantic = read_json(semantic_path)
        if semantic.get('operation_id') == operation.get('operation_id'):
            bound = semantic.get('semantic_request', {}).get('creator_editing_models_by_slot', {}).get(slot)
            if bound and bound.get('creative_goal'):
                family_context = context_for_goal(family_context, bound['creative_goal']) if expression_reference else bound
    if not family_context.get('creative_goal'):
        selection_runner = runner
        if selection_runner is None:
            try:
                from scripts import aheng_copy_authoring as model_authoring
            except ImportError:
                import aheng_copy_authoring as model_authoring
            selection_runner = model_authoring.CodexRunner(timeout_seconds=timeout_seconds)
        goal_record_path = package_root / 'QA' / 'REDACTED_281' / f'{slot}-goal-response.json'
        from scripts.aheng_trained_editing import production_editing_runner
        selection_runner = production_editing_runner(selection_runner)
        family_context = select_goal_context(family_context, {'slot': slot, 'script': [{'node': index, 'text': str(node.get('text', '')), 'voice_duration_us': int(node.get('voice', {}).get('duration_us', 0))} for index, node in enumerate(nodes)], 'visual_evidence': visual_evidence}, {'current_requirement': str(story.get('current_requirement', '')), 'editing_instruction': editing_instruction, 'user_requirements': user_requirements, 'work_type': copy.deepcopy(family_context.get('work_type'))}, runner=selection_runner, response_record_path=goal_record_path, images=canvas_images, select_materials=False)
    system_reference = family_context.get('reference_binding_method') == 'system_goal_selection'
    if system_reference:
        from scripts.aheng_editing_model import attach_selected_reference_evidence
        canvas_images = attach_selected_reference_evidence(family_context, canvas_images)
    record_path = package_root / 'QA' / 'REDACTED_281' / f'{slot}REDACTED_282'
    from scripts.aheng_edit_intent import planned_source_audio_observations
    current_source_audio = planned_source_audio_observations(package_root, story, visual_program, analyze_missing=True)
    if story.get('editing_route') == 'music_led' and current_source_audio:
        blocked_audio = _discarded_speech_spans(package_root, read_json(package_root / 'REDACTED_283'), visual_program['spans'])
        current_source_audio = [row for row in current_source_audio if row['visual_span_id'] not in blocked_audio]
    applied_color_grades = [{'visual_span_id': span['visual_span_id'], 'color_grade': copy.deepcopy(span.get('color_grade', {}))} for span in (visual_program or {}).get('spans', [])]
    work_identity = {'stage': 'content_package_editing_model', 'applied_color_grades': applied_color_grades, 'current_source_audio': current_source_audio, 'work_type': copy.deepcopy(family_context.get('work_type')), 'ordinary_caption_native_styles': native_ordinary_caption_styles(), 'contract_version': 10, 'editing_instruction': editing_instruction, 'user_requirements': user_requirements, 'previous_plan_screen_texts': previous_screen_texts, 'expression_decision': expression_decision, 'expression_resource_requests': expression_resource_requests, **({'expression_revision_feedback': expression_revision_feedback} if expression_revision_feedback else {}), **({'REDACTED_269': packaging_recovery_requirement} if packaging_recovery_requirement else {}), 'current_editing_reference': current_editing_reference, **upstream_editing_evidence, 'package_root': str(package_root.resolve()), 'slot': slot, 'creator_id': receipt_creator_id, 'creator_ids': list(creator_route), 'editing_family': family_context['editing_family'], 'music_clock': copy.deepcopy(story.get('music_clock', {})), 'creative_goal': copy.deepcopy(family_context.get('creative_goal')), 'editing_runtime': str(story.get('editing_runtime') or 'jianying_local'), 'model_routing_sample_id': reference_sample_id, 'excluded_bgm_ids': list(excluded_bgm_ids or []), 'nodes': [{'text': str(node.get('text', '')), 'voice_duration_us': int(node.get('voice', {}).get('duration_us', 0))} for node in nodes], 'visual_evidence': visual_evidence, 'semantic_anchors_by_node': measured_semantic_anchors, **({'current_canvas_pictures': canvas_pictures} if canvas_pictures is not None else {})}
    from scripts.jianying.plan_builder import PACKAGING_LANDING_TARGET
    from scripts.aheng_product_cover import uses_subject_cover
    from scripts.aheng_expression_timing import native_timing_enabled
    learned_timing = native_timing_enabled() and (not packaging_recovery_requirement)
    scoped_kinds = set((packaging_recovery_requirement or {}).get('material_kinds', []))
    excerpt = operation.get('kind') == 'cloud_cut_tts' and operation.get('script_approval_evidence', {}).get('kind') == 'confirmed_voice_bundle' and (len(nodes) == 1) and (0 < int(nodes[0].get('voice', {}).get('duration_us', 0)) < 10000000) and (not (prior_plan or {}).get('project', {}).get('packaging_landing_targets'))
    if excerpt:
        work_identity['locked_excerpt'] = True
    require_packaging_landings = not excerpt and (not learned_timing) and (not (expression_reference or system_reference)) and (story.get('conversion_mode') in {'long_conversion', 'real_voice_short_conversion'}) and (story.get('editing_route') != 'music_led') and (not uses_subject_cover(package_root)) and (not prior_plan or {'sound', 'effect', 'sticker'} <= scoped_kinds or bool(prior_plan.get('project', {}).get('packaging_landing_targets')))
    if require_packaging_landings:
        work_identity['packaging_landing_targets'] = dict(PACKAGING_LANDING_TARGET)
    expression_evidence = {}
    if operation.get('editorial_reference_policy') == 'verified_work_v1' and (not prior_plan) and (story.get('editing_route') != 'music_led') and measured_semantic_anchors and visual_program:
        from scripts.aheng_expression_probe import evidence
        expression_evidence = evidence(nodes, audio_program, visual_program, motion=True)
        work_identity['expression_evidence'] = expression_evidence
    decision = decide_content_package_editing(creator_route, nodes, visual_evidence, editing_family=family_context['editing_family'], reference_sample_id=reference_sample_id, content_package_context={'slot': slot, 'bgm_selection_key': f"{operation['operation_id']}:{slot}", **({'expression_evidence': expression_evidence} if expression_evidence else {}), **({'take_audio_root': str(package_root)} if operation.get('editorial_reference_policy') == 'verified_work_v1' else {}), 'current_source_audio': current_source_audio, 'packaging_landing_targets': work_identity.get('packaging_landing_targets'), 'expression_timing_policy': 'reference_context_v1' if expression_reference or system_reference else '', 'applied_color_grades': applied_color_grades, 'editing_reference_context': family_context, 'creative_goal': copy.deepcopy(family_context.get('creative_goal')), 'creative_treatments': [{key: copy.deepcopy(beat[key]) for key in ('delivery_event_id', 'creative_treatment', 'timing_basis') if key in beat} for beat in story.get('delivery_story', {}).get('beats', [])], 'music_clock': copy.deepcopy(story.get('music_clock', {})), 'bgm_id': story.get('music_clock', {}).get('bgm_id', ''), 'music_source_start_us': story.get('music_clock', {}).get('music_source_start_us', 0), 'editing_runtime': str(story.get('editing_runtime') or 'jianying_local'), 'current_requirement': story.get('current_requirement', ''), 'current_editing_instruction': editing_instruction, 'user_requirements': user_requirements, 'previous_plan_screen_texts': previous_screen_texts, 'expression_decision': expression_decision, 'expression_resource_requests': expression_resource_requests, **({'expression_revision_feedback': expression_revision_feedback} if expression_revision_feedback else {}), **({'REDACTED_269': packaging_recovery_requirement} if packaging_recovery_requirement else {}), 'current_editing_reference': current_editing_reference, **upstream_editing_evidence, 'conversion_mode': story.get('conversion_mode', ''), 'approved_copy_title': copy_document.get('title', ''), 'approved_node_count': len(nodes), 'total_voice_duration_us': sum((int(node.get('voice', {}).get('duration_us', 0)) for node in nodes)), 'excluded_bgm_ids': list(excluded_bgm_ids or [])}, semantic_anchors_by_node=measured_semantic_anchors, current_canvas_pictures=canvas_pictures, images=canvas_images, runner=runner, **{} if runner is not None else {'REDACTED_106': record_path, 'work_identity': work_identity}, timeout_seconds=timeout_seconds)
    if decision.get('same_take_sounds'):
        from scripts.aheng_edit_intent import same_take_points, compile_take_sounds
        from scripts.aheng_editing_model import observed_sample_landings
        points = same_take_points(current_source_audio, observed_sample_landings(canvas_pictures))
        excluded = []
        decision['take_audio_items'] = compile_take_sounds(package_root, points, decision['same_take_sounds'], rejected=excluded)
        if excluded:
            decision['excluded_take_sounds'] = excluded
    actual_record_path: Path | None = None
    if runner is None:
        try:
            from scripts.aheng_copy_authoring import saved_response_record_for_work
        except ImportError:
            from aheng_copy_authoring import saved_response_record_for_work
        actual_record_path = saved_response_record_for_work(record_path, work_identity)
    decision['REDACTED_106'] = str(actual_record_path or record_path) if runner is None else ''
    if operation.get('editorial_reference_policy') == 'verified_work_v1':
        decision['measured_sticker_previews'] = {row['material_id']: {'sampled_frames': [{k: frame[k] for k in ('canvas_size_px', 'visible_bounds_px') if k in frame} for frame in row.get('sampled_frames', [])]} for row in work_identity.get('material_visual_previews', []) if str(row.get('material_id', '')).startswith('REDACTED_284') and row.get('sampled_frames')}
    if require_packaging_landings:
        decision['packaging_landing_targets'] = dict(PACKAGING_LANDING_TARGET)
    if packaging_recovery_requirement:
        decision['REDACTED_269'] = copy.deepcopy(packaging_recovery_requirement)
    if expression_resource_requests:
        decision['expression_resource_requests'] = copy.deepcopy(expression_resource_requests)
    return decision

def apply_reference_conditioned_editing_model(*args: Any, **kwargs: Any) -> dict[str, Any] | None:
    return apply_creator_editing_model(*args, **kwargs)

def clear_committed_native_packaging_rejections(package_root, slots, operation_id, model_result_path):
    if not model_result_path.is_file():
        return []
    record = read_json(model_result_path)
    pending = record.get('packaging_rejection', {})
    cleared = []
    for slot in slots:
        rejection = pending.get(slot) if isinstance(pending, dict) else None
        if not (isinstance(rejection, dict) and rejection.get('operation_id') == operation_id and isinstance(rejection.get('choices'), dict) and (rejection['choices'].get('method') == 'editing_model_v1')):
            continue
        saved_plan = assert_current_stage(package_root, 'execution', slot)
        marker = saved_plan.get('packaging', {}).get('REDACTED_92', {}).get('REDACTED_269', {})
        if marker.get('operation_id') == operation_id:
            pending.pop(slot)
            cleared.append(slot)
    if cleared:
        if not pending:
            record.pop('packaging_rejection', None)
        write_json_batch({model_result_path: record}, allowed_root=package_root / 'REDACTED_83')
    return cleared

def _protect_food_framing_curve(span, points):
    framing = span.get('framing') or {}
    food = framing.get('food_framing')
    dimensions = span.get('source_dimensions') or framing.get('source_dimensions') or {}
    if not isinstance(food, dict) or not dimensions.get('width') or (not dimensions.get('height')):
        return points
    base_settings = span.get('clip_settings') or {}
    scale_x = base_settings.get('scale_x', 1.0)
    scale_y = base_settings.get('scale_y', scale_x)
    if type(scale_x) in (int, float) and type(scale_y) in (int, float) and math.isclose(float(scale_x), float(scale_y), abs_tol=1e-09):
        protected_base = 'REDACTED'
    else:
        protected_base = 'REDACTED'

    def food_safe(composition):
        if not composition:
            return False
        assessment = food_crop_assessment(food, dimensions, composition)
        return assessment['centered'] and assessment['clarity'] != 'unusable'
    if not food_safe(protected_base):
        analytic = food_crop({'food_framing': food, 'source_dimensions': dimensions})
        if not analytic or not food_safe(analytic):
            raise StageContractError('REDACTED_285')
        protected_base = {key: analytic[key] for key in ('scale', 'transform_x', 'transform_y')}
    return {offset: values if food_safe(values) else dict(protected_base) for offset, values in points.items()}

def refresh_visual_editing_bindings(nodes, audio_program, visual_program):
    evidence = _editing_visual_evidence_by_node(nodes, audio_program, visual_program)
    spans_by_id = {span['visual_span_id']: span for span in visual_program.get('spans', [])}
    for node, item in zip(nodes, evidence, strict=True):
        start, end = (item['timeline_start_us'], item['timeline_end_us'])
        windows = {}
        for span in item['selected_visual_spans']:
            left, right = (max(start, span['timeline_start_us']), min(end, span['timeline_end_us']))
            if right > left:
                span_id = span['visual_span_id']
                windows[span_id] = {'visual_span_id': span_id, 'timeline_start_us': left, 'timeline_end_us': right, 'node_offset_start_us': left - start, 'node_offset_end_us': right - start}
        from scripts.aheng_editing_model import NATIVE_COLOR_CURVE_CONTROLS, project_action_landmarks
        for comparison in node.get('editing_picture_windows', []):
            span_id = comparison['visual_span_id']
            if span_id not in windows:
                raise StageContractError('REDACTED_286')
            span = spans_by_id[span_id]
            panels = comparison['panels']
            if not 2 <= len(panels) <= 4:
                raise StageContractError('REDACTED_287')
            converted = []
            for panel in panels:
                for key in ('source_crop', 'canvas_box'):
                    box = panel[key]
                    if any((type(box.get(k)) not in (int, float) or not 0 <= box[k] <= 1 for k in ('x', 'y', 'width', 'height'))) or box['width'] <= 0 or box['height'] <= 0 or (box['x'] + box['width'] > 1) or (box['y'] + box['height'] > 1):
                        raise StageContractError('REDACTED_288')
                item = {key: copy.deepcopy(panel[key]) for key in ('source_crop', 'canvas_box')}
                at = panel.get('freeze_source_time_us')
                if at is not None:
                    if type(at) is not int or not int(span['source_start_us']) <= at < int(span['source_end_us']):
                        raise StageContractError('REDACTED_289')
                    item['freeze_frame'] = {'source_time_us': at, 'source_end_us': int(span['source_end_us'])}
                converted.append(item)
            span['picture_windows'] = converted
        for fade in node.get('editing_picture_fades', []):
            span_id = fade['visual_span_id']
            if span_id not in windows:
                raise StageContractError('REDACTED_290')
            span = spans_by_id[span_id]
            duration = int(span['timeline_end_us']) - int(span['timeline_start_us'])
            fade_in, fade_out = (fade['fade_in_us'], fade['fade_out_us'])
            if any((type(value) is not int or value < 0 for value in (fade_in, fade_out))) or fade_in + fade_out > duration:
                raise StageContractError('REDACTED_291')
            alpha = float((span.get('clip_settings') or {}).get('alpha', 1.0))
            if not 0 <= alpha <= 1:
                raise StageContractError('REDACTED_292')
            points = {0: 0.0 if fade_in else alpha, duration: 0.0 if fade_out else alpha}
            if fade_in:
                points[fade_in] = alpha
            if fade_out:
                points[duration - fade_out] = alpha
            span['opacity_keyframes'] = [{'offset_us': offset, 'value': value} for offset, value in sorted(points.items())]
        for curve in node.get('editing_framing_curves', []):
            span_id = curve['visual_span_id']
            if span_id not in windows:
                raise StageContractError('REDACTED_293')
            span = spans_by_id[span_id]
            left, right = (int(span['timeline_start_us']), int(span['timeline_end_us']))
            landings = {'span_start': left, 'span_end': right, **{name: point['timeline_us'] for name, point in project_action_landmarks(span).items()}}
            points = {}
            for point in curve['points']:
                at = landings.get(point['at'])
                values = {key: point[key] for key in ('scale', 'transform_x', 'transform_y')}
                if at is None or not left <= at <= right or any((type(value) not in (int, float) or not -3 <= value <= 3 for value in values.values())) or (not 1 <= values['scale'] <= 3):
                    raise StageContractError('REDACTED_294')
                offset = at - left
                if offset in points and points[offset] != values:
                    raise StageContractError('REDACTED_295')
                points[offset] = values
            if len(points) < 2:
                raise StageContractError('REDACTED_296')
            from scripts.visual_framing import fit_composition_translation
            dimensions = span.get('source_dimensions') or {}
            if not dimensions.get('width') or not dimensions.get('height'):
                raise StageContractError('REDACTED_297')
            points = {offset: fit_composition_translation(values, dimensions) for offset, values in points.items()}
            points = _protect_food_framing_curve(span, points)
            span['framing_keyframes'] = [{'offset_us': offset, 'clip_settings': {'scale_x': values['scale'], 'scale_y': values['scale'], 'transform_x': values['transform_x'], 'transform_y': values['transform_y']}} for offset, values in sorted(points.items())]
        for curve in node.get('editing_color_curves', []):
            span_id, control = (curve['visual_span_id'], curve['control'])
            if span_id not in windows or control not in NATIVE_COLOR_CURVE_CONTROLS:
                raise StageContractError('REDACTED_298')
            span = spans_by_id[span_id]
            left, right = (int(span['timeline_start_us']), int(span['timeline_end_us']))
            landings = {'span_start': left, 'span_end': right, **{name: point['timeline_us'] for name, point in project_action_landmarks(span).items()}}
            points = {}
            for point in curve['points']:
                at, value = (landings.get(point['at']), point['value'])
                if at is None or not left <= at <= right or type(value) not in (int, float) or (not -100 <= value <= 100):
                    raise StageContractError('REDACTED_299')
                offset = at - left
                if offset in points and points[offset] != value:
                    raise StageContractError('REDACTED_300')
                points[offset] = value
            if len(points) < 2:
                raise StageContractError('REDACTED_301')
            span['color_grade'].setdefault('keyframes', {})[control] = [{'offset_us': offset, 'value': value} for offset, value in sorted(points.items())]
        for intent in node.get('editing_shot_intents', []):
            span_id = intent.get('visual_span_id')
            if span_id is not None:
                if span_id not in windows:
                    raise StageContractError(f'REDACTED_302{span_id}')
                intent['visible_window'] = copy.deepcopy(windows[span_id])
        for field in ('REDACTED_279', 'editing_material_bindings', 'capcut_sound_effect_bindings', 'capcut_video_effect_bindings'):
            for binding in node.get(field, []):
                span_id = binding.get('visual_span_id')
                if span_id is None:
                    continue
                if span_id not in windows:
                    raise StageContractError(f'REDACTED_303{span_id}')
                binding['visible_window'] = copy.deepcopy(windows[span_id])
                if binding.get('text_display_scope') == 'selected_shot':
                    binding['text_window'] = copy.deepcopy(windows[span_id])
                if binding.get('timing_basis') == 'visible_span_start':
                    binding['anchor_offset_us'] = windows[span_id]['node_offset_start_us']
                elif binding.get('timing_basis') in {'visual_sample', 'action_takeoff', 'action_apex', 'action_apex_end', 'action_contact'}:
                    try:
                        from scripts.aheng_editing_model import project_observed_frame
                    except ImportError:
                        from aheng_editing_model import project_observed_frame
                    try:
                        source_point = binding.get('observed_action_landmark') or binding.get('observed_visual_sample')
                        if source_point is None and binding.get('timing_basis') == 'action_apex':
                            from scripts.aheng_editing_model import project_action_landmarks
                            source_point = project_action_landmarks(spans_by_id[span_id]).get('action_apex')
                        if source_point is None:
                            raise ValueError('REDACTED_304')
                        point = project_observed_frame(spans_by_id[span_id], source_point)
                    except (KeyError, ValueError) as exc:
                        raise StageContractError(f'REDACTED_305{span_id}: {exc}') from exc
                    if not windows[span_id]['timeline_start_us'] <= point < windows[span_id]['timeline_end_us']:
                        raise StageContractError(f'REDACTED_306{span_id}')
                    binding['anchor_offset_us'] = point - start
                    if binding.get('observed_action_landmark'):
                        binding['observed_action_landmark']['timeline_us'] = point
                if binding.get('sticker_motion_points'):
                    from scripts.aheng_editing_model import project_sticker_motion_point
                    binding['sticker_motion_points'] = [project_sticker_motion_point(point, spans_by_id[span_id], start) for point in binding['sticker_motion_points']]
                if binding.get('shot_intent', {}).get('visual_span_id') == span_id:
                    binding['shot_intent']['visible_window'] = copy.deepcopy(windows[span_id])

def apply_native_ordinary_caption_style(caption_spec, selection):
    style_id = str(selection.get('native_style_id') or '')
    try:
        from scripts.aheng_editing_model import native_ordinary_caption_styles
    except ImportError:
        from aheng_editing_model import native_ordinary_caption_styles
    styles = native_ordinary_caption_styles()
    if not style_id:
        style_id = next((key for key, row in styles.items() if not row.get('animation_references')), '')
    if not style_id:
        return caption_spec
    style = styles.get(style_id)
    if style is None:
        raise StageContractError('REDACTED_307' + style_id)
    font = copy.deepcopy(style['font_resource'])
    path = Path(font['path'])
    if not path.is_absolute():
        path = WORKSPACE_ROOT / path
    if not path.is_file():
        raise StageContractError('REDACTED_308' + str(path))
    font['path'] = str(path.resolve())
    result = copy.deepcopy(caption_spec)
    anchor = copy.deepcopy(caption_spec.get('clip_settings', {}))
    anchor_x = float(anchor.get('transform_x', 0))
    anchor_y = float(anchor.get('transform_y', -0.16))
    for key in ('font', 'style_id', 'resource_root', 'anim_in', 'anim_out', 'anim_in_duration_us', 'anim_out_duration_us', 'intro_animation', 'text_animations', 'animation_references', 'animation_bindings'):
        result.pop(key, None)
    result.update({'mode': 'plain', 'native_style_id': style_id, 'font_resource': font, 'style': {'size': style['font_size'], **style.get('text_style', {})}, 'border': copy.deepcopy(style.get('border', {'alpha': 0, 'width': 0})), 'clip_settings': copy.deepcopy(style.get('clip_settings', {}))})
    result['clip_settings'].update(transform_x=anchor_x, transform_y=anchor_y)
    if style.get('shadow'):
        result['shadow'] = copy.deepcopy(style['shadow'])
    else:
        result.pop('shadow', None)
    for key in ('intro_animation', 'text_animations', 'animation_references'):
        if style.get(key):
            result[key] = copy.deepcopy(style[key])
    if selection.get('animation_bindings'):
        styles = native_ordinary_caption_styles()
        result['animation_bindings'] = []
        for binding in selection['animation_bindings']:
            bound = styles[binding['native_style_id']]
            bound_style = {key: copy.deepcopy(bound[key]) for key in ('font_resource', 'text_style', 'font_size', 'shadow', 'border', 'clip_settings', 'intro_animation', 'text_animations', 'animation_references') if key in bound}
            bound_style.setdefault('clip_settings', {}).update(transform_x=anchor_x, transform_y=anchor_y)
            result['animation_bindings'].append({**copy.deepcopy(binding), 'style': bound_style})
    if selection.get('phrase_bindings'):
        styles = native_ordinary_caption_styles()
        result['phrase_bindings'] = []
        for binding in selection['phrase_bindings']:
            bound = styles.get(binding['native_style_id'])
            if not bound or not bound.get('font_resource'):
                raise StageContractError('REDACTED_309')
            clip = copy.deepcopy(bound.get('clip_settings', {}))
            clip.update(transform_x=anchor_x, transform_y=anchor_y, scale_x=float(binding['scale']), scale_y=float(binding['scale']))
            result['phrase_bindings'].append({**copy.deepcopy(binding), 'center_x': (anchor_x + 1) / 2, 'center_y': (1 - anchor_y) / 2, 'style': {**{key: copy.deepcopy(bound[key]) for key in ('font_resource', 'text_style', 'font_size', 'shadow', 'border') if key in bound}, 'clip_settings': clip}})
    return result

def _sticker_motion_keyframes(points, start_us, end_us):
    times = [point['node_offset_us'] for point in points]
    if len(times) < 2 or any((b <= a for a, b in zip(times, times[1:]))) or (not times[0] <= start_us < end_us <= times[-1]):
        raise StageContractError('REDACTED_310')

    def at(time_us):
        for left, right in zip(points, points[1:]):
            a, b = (left['node_offset_us'], right['node_offset_us'])
            if a <= time_us <= b:
                ratio = (time_us - a) / (b - a)
                return {key: value + ratio * (right['clip_settings'][key] - value) for key, value in left['clip_settings'].items()}
        raise StageContractError('REDACTED_311')
    return [{'offset_us': stamp - start_us, 'clip_settings': at(stamp)} for stamp in sorted({start_us, end_us, *(t for t in times if start_us < t < end_us)})]

def resolve_explicit_editing_cues(config: dict[str, Any], nodes: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    index = config.get('material_index', {})
    if not isinstance(index, dict):
        raise StageContractError('REDACTED_312')
    recipes = config.get('REDACTED_93', {})
    if not isinstance(recipes, dict):
        raise StageContractError('REDACTED_313')
    resolved: dict[str, list[dict[str, Any]]] = {'sfx': [], 'effects': [], 'stickers': [], 'references': [], 'effect_captions': [], 'transitions': [], 'bgm_hints': [], 'REDACTED_314': []}
    for node_index, node in enumerate(nodes):
        cues = copy.deepcopy(node.get('editing_cues', []))
        for binding in node.get('editing_material_bindings', []):
            cue = copy.deepcopy(binding)
            cue['offset_us'] = int(binding['anchor_offset_us'])
            if binding.get('effect_caption_text') is not None:
                cue['text'] = str(binding['effect_caption_text']).strip()
            cues.append(cue)
        recipe_bindings = node.get('REDACTED_279', [])
        recipe_ids = node.get('REDACTED_278', [])
        if recipe_ids not in (None, []) and (not isinstance(recipe_ids, list)):
            raise StageContractError(f'REDACTED_315{node_index}REDACTED_316')
        if recipe_bindings not in (None, []) and (not isinstance(recipe_bindings, list)):
            raise StageContractError(f'REDACTED_315{node_index}REDACTED_317')
        resolved_recipe_bindings = recipe_bindings if recipe_bindings else [{'REDACTED_318': recipe_id} for recipe_id in recipe_ids or []]
        for binding in resolved_recipe_bindings:
            recipe_id = str(binding.get('REDACTED_318', ''))
            recipe = recipes.get(str(recipe_id))
            if not isinstance(recipe, dict):
                raise StageContractError(f'REDACTED_315{node_index}REDACTED_319{recipe_id}')
            component_ids = binding.get('component_material_ids')
            if component_ids is not None and (not isinstance(component_ids, list) or not component_ids or len(component_ids) != len(set(component_ids)) or set(component_ids) - {part['material_id'] for part in recipe.get('materials', [])}):
                raise StageContractError('REDACTED_320')
            if binding.get('replaces_expression_sound_index') is not None and (not any((str(component.get('material_id', '')).startswith(('REDACTED_321', 'REDACTED_322')) for component in recipe.get('materials', []) if component_ids is None or component['material_id'] in component_ids))):
                raise StageContractError('REDACTED_323')
            resolved['REDACTED_314'].append({'node': node_index, 'REDACTED_318': str(recipe_id), 'apply_only_when': recipe.get('apply_only_when'), **{key: copy.deepcopy(binding[key]) for key in ('semantic_anchor_id', 'visual_span_id', 'timing_basis', 'anchor_offset_us', 'visual_sample_id', 'observed_visual_sample', 'text_display_scope', 'text_window', 'component_material_ids') if key in binding}, **({'shot_intent': copy.deepcopy(binding['shot_intent'])} if 'shot_intent' in binding else {})})
            for component in recipe.get('materials', []):
                if 'component_material_ids' in binding and component['material_id'] not in binding['component_material_ids']:
                    continue
                cue = copy.deepcopy(component)
                cue['REDACTED_318'] = str(recipe_id)
                cue.update({key: copy.deepcopy(binding[key]) for key in ('semantic_anchor_id', 'visual_span_id', 'timing_basis', 'visual_sample_id', 'observed_visual_sample', 'visible_window', 'sticker_placement', 'sticker_motion_points', 'text_layout', 'text_display_scope', 'text_duration_us', 'text_window', 'expression_request_indices', 'effect_duration_us') if key in binding})
                if str(cue.get('material_id', '')).startswith(('REDACTED_321', 'REDACTED_322')):
                    if 'replaces_expression_sound_index' in binding:
                        cue['replaces_expression_sound_index'] = binding['replaces_expression_sound_index']
                if 'shot_intent' in binding:
                    cue['shot_intent'] = copy.deepcopy(binding['shot_intent'])
                if 'anchor_offset_us' in binding:
                    cue['offset_us'] = int(binding['anchor_offset_us'])
                if binding.get('effect_caption_text') is not None and str(cue.get('material_id', '')).startswith(('REDACTED_324', 'REDACTED_325')):
                    cue['text'] = str(binding['effect_caption_text']).strip()
                cues.append(cue)
        if cues in (None, []):
            continue
        if not isinstance(cues, list):
            raise StageContractError(f'REDACTED_315{node_index}REDACTED_326')
        for cue in cues:
            if not isinstance(cue, dict):
                raise StageContractError(f'REDACTED_315{node_index}REDACTED_327')
            material_id = str(cue.get('material_id', '')).strip()
            material = index.get(material_id)
            if not isinstance(material, dict):
                raise StageContractError(f'REDACTED_315{node_index}REDACTED_328{material_id}')
            effect_parameters = cue.get('effect_parameters')
            sound_parameters = cue.get('sound_parameters')
            if cue.get('replaces_expression_sound_index') is not None and (not material_id.startswith(('REDACTED_321', 'REDACTED_322')) or type(cue['replaces_expression_sound_index']) is not int):
                raise StageContractError('REDACTED_329')
            if sound_parameters is not None and (not material_id.startswith(('REDACTED_321', 'REDACTED_322')) or not isinstance(sound_parameters, dict)):
                raise StageContractError(f'REDACTED_330{material_id}')
            if effect_parameters is not None:
                controls = {row['name']: row for row in material.get('adjustable_parameters', [])}
                if not material_id.startswith('REDACTED_331') or not isinstance(effect_parameters, list):
                    raise StageContractError(f'REDACTED_332{material_id}')
                names = set()
                for parameter in effect_parameters:
                    name = parameter.get('name') if isinstance(parameter, dict) else None
                    value = parameter.get('value') if isinstance(parameter, dict) else None
                    if name not in controls or name in names or isinstance(value, bool) or (not isinstance(value, (int, float))) or (not 0 <= value <= 100):
                        raise StageContractError(f'REDACTED_333{material_id}/{name}')
                    names.add(name)
            offset_us = int(cue.get('offset_us', node.get('editing_anchor_offset_us', 0)))
            if offset_us < 0:
                raise StageContractError(f'REDACTED_315{node_index}REDACTED_334{material_id}')
            availability = str(material.get('availability', ''))
            selection = {'material_id': material_id, 'catalog_id': 'aheng_editing_materials_v1', 'model_cue': copy.deepcopy(cue)}
            if material_id.startswith(('REDACTED_321', 'REDACTED_322')):
                path = str(material.get('path') or material.get('audio_target_clip') or '')
                if availability not in {'executable_local_file', 'executable_local_file_by_exact_id'} or not Path(path).is_file():
                    raise StageContractError(f'REDACTED_335{material_id}')
                if material_id.startswith('REDACTED_322') and (not bool(cue.get('exact_reference_selection'))):
                    raise StageContractError(f'REDACTED_336{material_id}')
                material_duration_us = int(material.get('duration_us') or 0)
                source_offset_us = (sound_parameters or {}).get('source_offset_us')
                if source_offset_us is None:
                    source_offset_us = 0
                if type(source_offset_us) is not int or source_offset_us < 0 or (material_duration_us > 0 and source_offset_us >= material_duration_us) or (material_duration_us <= 0 and source_offset_us != 0):
                    raise StageContractError(f'REDACTED_337{material_id}')
                available_us = material_duration_us - source_offset_us
                requested_duration_us = int(cue.get('duration_us') or material_duration_us)
                explicit_duration_us = (sound_parameters or {}).get('duration_us')
                if explicit_duration_us is not None:
                    if type(explicit_duration_us) is not int or not 0 < explicit_duration_us <= available_us:
                        raise StageContractError(f'REDACTED_338{material_id}')
                    requested_duration_us = explicit_duration_us
                duration_us = min(requested_duration_us, available_us) if material_duration_us > 0 else requested_duration_us
                if duration_us <= 0:
                    raise StageContractError(f'REDACTED_339{material_id}')
                source_start_us = int(material.get('source_start_us', 0)) + source_offset_us
                volume = (sound_parameters or {}).get('volume')
                if volume is None:
                    volume = cue.get('volume', material.get('volume', 1.0))
                if type(volume) not in (int, float) or not math.isfinite(volume) or volume < 0:
                    raise StageContractError(f'REDACTED_340{material_id}')
                window = cue.get('visible_window')
                if isinstance(window, dict):
                    start = max(offset_us, int(window['node_offset_start_us']))
                    end = min(offset_us + duration_us, int(window['node_offset_end_us']))
                    if end <= start:
                        raise StageContractError(f'REDACTED_341{material_id}')
                    source_start_us += start - offset_us
                    offset_us, duration_us = (start, end - start)
                resolved['sfx'].append({'path': path, 'node': node_index, 'offset_us': offset_us, 'source_start_us': source_start_us, 'duration_us': duration_us, 'volume': float(volume), 'selection': selection})
            elif material_id.startswith('REDACTED_331'):
                if availability != 'executable_native_effect':
                    raise StageContractError(f'REDACTED_342{material_id}')
                duration = int(cue.get('effect_duration_us') or cue.get('duration_us') or material.get('duration_us') or 0)
                end = offset_us + duration
                window = cue.get('visible_window')
                if window and 'node_offset_start_us' in window and ('node_offset_end_us' in window):
                    offset_us = max(offset_us, int(window['node_offset_start_us']))
                    end = min(end, int(window['node_offset_end_us']))
                    if end <= offset_us:
                        raise StageContractError(f'REDACTED_343{material_id}')
                resolved['effects'].append({'name': material['name'], 'node': node_index, 'offset_us': offset_us, 'duration_us': end - offset_us, **({'effect_parameters': copy.deepcopy(effect_parameters)} if effect_parameters is not None else {}), **({'effect_resource': copy.deepcopy(material['effect_resource'])} if material.get('effect_resource') else {}), 'selection': selection})
            elif material_id.startswith('REDACTED_344'):
                if availability != 'executable_native_transition':
                    raise StageContractError(f'REDACTED_345{material_id}')
                visual_span_id = str(cue.get('visual_span_id') or '').strip()
                if not visual_span_id:
                    raise StageContractError(f'REDACTED_346{material_id}')
                default_duration_us = int(material.get('default_duration_us') or 0)
                requested_duration_us = int(cue.get('effect_duration_us') or cue.get('duration_us') or default_duration_us)
                duration_us = requested_duration_us
                if duration_us <= 0:
                    raise StageContractError(f'REDACTED_347{material_id}')
                resolved['transitions'].append({'name': str(material['name']), 'resource_id': str(material['resource_id']), 'effect_id': str(material['effect_id']), 'md5': str(material['md5']), 'is_overlap': bool(material['is_overlap']), 'resource_root': str(material['resource_root']), 'duration_us': duration_us, 'visual_span_id': visual_span_id, 'node': node_index, 'selection': selection})
            elif material_id.startswith('REDACTED_284'):
                if availability not in {'executable_resource_id', 'executable_local_animation', 'executable_local_image'}:
                    raise StageContractError(f'REDACTED_348{material_id}')
                sticker = copy.deepcopy(material)
                sticker.update({'node': node_index, 'offset_us': offset_us, 'selection': selection})
                placement = cue.get('sticker_placement')
                if placement is not None:
                    if placement.get('visible_width_fraction') is not None:
                        if not sticker.get('media_path') or placement.get('motion_points'):
                            raise StageContractError('REDACTED_349')
                        sticker['visible_width_fraction'] = placement['visible_width_fraction']
                    sticker['clip_settings'] = {**sticker.get('clip_settings', {}), 'transform_x': 2 * float(placement['center_x']) - 1, 'transform_y': 1 - 2 * float(placement['center_y']), 'scale_x': float(placement['scale']), 'scale_y': float(placement['scale'])}
                    for field in ('rotation', 'flip_horizontal'):
                        if placement.get(field) is not None:
                            sticker['clip_settings'][field] = placement[field]
                duration = int(placement['duration_us'] if placement is not None else cue.get('duration_us') or sticker['duration_us'])
                source_start = (placement or {}).get('source_start_us')
                if source_start is None:
                    source_start = material.get('source_start_us', 0)
                if type(source_start) is not int or source_start < 0:
                    raise StageContractError(f'REDACTED_350{material_id}')
                if source_start and (not material.get('media_path')):
                    raise StageContractError(f'REDACTED_351{material_id}')
                original_offset_us = offset_us
                motion = cue.get('sticker_motion_points')
                end = motion[-1]['node_offset_us'] if motion else offset_us + duration
                if material.get('media_kind') == 'static_image':
                    if source_start:
                        raise StageContractError(f'REDACTED_352{material_id}')
                elif material.get('media_path') and (not material.get('motion_template')):
                    if source_start >= int(material['media_duration_us']):
                        raise StageContractError(f'REDACTED_353{material_id}')
                    end = min(end, offset_us + int(material['media_duration_us']) - source_start)
                window = cue.get('visible_window')
                if window and 'node_offset_start_us' in window and ('node_offset_end_us' in window):
                    offset_us = max(offset_us, int(window['node_offset_start_us']))
                    end = min(end, int(window['node_offset_end_us']))
                node_duration = int(node.get('voice', {}).get('duration_us', 0))
                if node_duration > 0:
                    end = min(end, node_duration)
                if end <= offset_us:
                    raise StageContractError(f'REDACTED_354{material_id}')
                sticker.update(offset_us=offset_us, duration_us=end - offset_us)
                if material.get('motion_template'):
                    if source_start:
                        raise StageContractError('REDACTED_355')
                    from scripts.aheng_motion_templates import render_text_template
                    sticker = render_text_template(sticker, cue.get('text', ''), end - offset_us)
                    original_offset_us = offset_us
                if material.get('media_path'):
                    sticker['source_start_us'] = 0 if material.get('media_kind') == 'static_image' else source_start + offset_us - original_offset_us
                if motion:
                    sticker['motion_keyframes'] = _sticker_motion_keyframes(motion, offset_us, end)
                    sticker['clip_settings'].update(sticker['motion_keyframes'][0]['clip_settings'])
                resolved['stickers'].append(sticker)
            elif material_id.startswith('REDACTED_324'):
                if availability != 'executable_native_styled_text':
                    raise StageContractError(f'REDACTED_356{material_id}')
                text = str(cue.get('text') or node.get('effect_caption_text') or '').strip()
                full_video = cue.get('text_display_scope') == 'full_video'
                if full_video and (node_index != 0 or offset_us != 0):
                    raise StageContractError('REDACTED_357')
                duration = sum((int(item.get('voice', {}).get('duration_us', 0)) for item in nodes)) if full_video else int(node.get('voice', {}).get('duration_us', 0))
                minimum = int(material.get('minimum_duration_us', 0 if material.get('font_resource') else 1500000))
                short_comic_reaction = material.get('text_character_set') == 'latin_digits_symbols' and re.fullmatch('REDACTED_358', text) is not None and (cue.get('text_display_scope') == 'selected_shot')
                if short_comic_reaction:
                    minimum = min(minimum, 600000)
                if not text or duration < minimum:
                    raise StageContractError(f'REDACTED_359{material_id}')
                requested_anchor_offset_us = offset_us
                start = min(offset_us, duration - minimum)
                placement = cue.get('sticker_placement')
                text_duration = cue.get('text_duration_us')
                if text_duration is None and cue.get('text_display_scope') == 'selected_shot' and material.get('font_resource') and placement:
                    text_duration = placement.get('duration_us')
                requested_duration = int(text_duration or 2200000)
                end = duration if full_video else min(start + requested_duration, duration)
                window = cue.get('text_window') or cue.get('visible_window')
                if isinstance(window, dict) and (not full_video):
                    start = max(offset_us, int(window['node_offset_start_us']))
                    if text_duration is None and cue.get('text_display_scope') in {'selected_shot', 'semantic_anchor'}:
                        requested_duration = int(window['node_offset_end_us']) - start
                    end = min(start + requested_duration, duration, int(window['node_offset_end_us']))
                    if end <= start or end - start < minimum:
                        raise StageContractError(f'REDACTED_360{material_id}')
                text_style = copy.deepcopy(material.get('text_style', {}))
                layout = cue.get('text_layout')
                if layout is not None:
                    if layout not in ('horizontal', 'vertical', 'arc_up', 'arc_down'):
                        raise StageContractError(f'REDACTED_361{material_id}')
                    if layout.startswith('arc_') and (not material.get('font_resource') or material.get('intro_animation') or material.get('text_animations') or ('\n' in text) or (not 2 <= len(text.strip()) <= 14)):
                        raise StageContractError(f'REDACTED_362{material_id}')
                    requested_vertical = layout == 'vertical'
                    if material.get('font_resource'):
                        text_style['vertical'] = requested_vertical
                    elif requested_vertical != bool(text_style.get('vertical', False)):
                        raise StageContractError(f'REDACTED_363{material_id}')
                intro_animation = copy.deepcopy(material.get('intro_animation'))
                if intro_animation:
                    intro_animation['path'] = str((WORKSPACE_ROOT / intro_animation['path']).resolve())
                    if short_comic_reaction:
                        intro_animation['duration_us'] = min(int(intro_animation['duration_us']), (end - start) // 3)
                from scripts.aheng_spoken_presentation import caption_center_clip
                clip_settings = copy.deepcopy(material.get('clip_settings', {}))
                if node.get('text') and placement is None:
                    clip_settings.update(caption_center_clip())
                if (placement or {}).get('visible_width_fraction') is not None and (not material.get('font_resource')):
                    raise StageContractError('REDACTED_364')
                if placement is not None:
                    clip_settings.update({'transform_x': 2 * float(placement['center_x']) - 1, 'transform_y': 1 - 2 * float(placement['center_y']), 'scale_x': float(placement['scale']), 'scale_y': float(placement['scale'])})
                resolved['effect_captions'].append({'node': node_index, 'offset_us': start, 'semantic_anchor_offset_us': requested_anchor_offset_us, 'duration_us': end - start, 'minimum_duration_us': minimum, **({'text_display_scope': 'full_video'} if full_video else {}), 'text': text, 'style_id': material['style_id'], 'render_mode': 'styled_text', 'donor_index': 0, 'resource_root': material['resource_root'], 'font_size': float(material.get('font_size', 15)), **({'visible_width_fraction': placement['visible_width_fraction']} if (placement or {}).get('visible_width_fraction') is not None else {}), **{key: copy.deepcopy(material[key]) for key in ('font_resource', 'border', 'shadow', 'line_colors', 'text_animations', 'text_background') if key in material}, 'text_style': text_style, **({'text_layout': layout} if layout in ('arc_up', 'arc_down') else {}), **({'text_fades': copy.deepcopy(cue['text_fades'])} if cue.get('text_fades') is not None else {}), **({'intro_animation': intro_animation} if intro_animation else {}), 'clip_settings': clip_settings, 'selection': selection})
            elif material_id.startswith('REDACTED_325'):
                if availability != 'executable_native_template_preset':
                    raise StageContractError(f'REDACTED_365{material_id}')
                text = str(cue.get('text') or node.get('effect_caption_text') or '').strip()
                if not text:
                    raise StageContractError(f'REDACTED_315{node_index}REDACTED_366')
                node_duration_us = int(node.get('voice', {}).get('duration_us', 0))
                minimum_us = int(material.get('minimum_duration_us', 1500000))
                requested_anchor_offset_us = offset_us
                if node_duration_us >= minimum_us:
                    offset_us = min(offset_us, node_duration_us - minimum_us)
                duration_us = int(cue.get('text_duration_us') or cue.get('duration_us') or min(2200000, node_duration_us - offset_us))
                text_window = cue.get('text_window')
                if isinstance(text_window, dict):
                    offset_us = max(requested_anchor_offset_us, int(text_window['node_offset_start_us']))
                    if cue.get('text_duration_us') is None and (not cue.get('duration_us')) and (cue.get('text_display_scope') in {'selected_shot', 'semantic_anchor'}):
                        duration_us = int(text_window['node_offset_end_us']) - offset_us
                    duration_us = min(duration_us, int(text_window['node_offset_end_us']) - offset_us, node_duration_us - offset_us)
                if duration_us < minimum_us or offset_us + duration_us > node_duration_us:
                    raise StageContractError(f'REDACTED_315{node_index}REDACTED_367{material_id}')
                resolved['effect_captions'].append({'node': node_index, 'offset_us': offset_us, 'semantic_anchor_offset_us': requested_anchor_offset_us, 'duration_us': duration_us, 'text': text, 'donor_index': int(material.get('donor_index', 0)), 'font_size': float(material.get('font_size', 12.0)), 'fit_scale': float(material.get('fit_scale', 1.0)), 'selection': selection})
            elif material_id.startswith('REDACTED_368'):
                path = str(material.get('path', ''))
                if availability != 'executable_local_file' or not Path(path).is_file():
                    raise StageContractError(f'REDACTED_369{material_id}')
                resolved['bgm_hints'].append({'material_id': material_id, 'path': path, 'name': material.get('name'), 'selection': selection})
            else:
                resolved['references'].append({'node': node_index, 'offset_us': offset_us, 'material_id': material_id, 'availability': availability, 'source_frame': material.get('source_frame'), 'selection': selection})

    def unique(rows: list[dict[str, Any]], key) -> list[dict[str, Any]]:
        values, seen = ([], set())
        for row in rows:
            identity = key(row)
            if identity in seen:
                continue
            seen.add(identity)
            values.append(row)
        return values
    transition_spans = set()
    for transition in resolved['transitions']:
        span_id = transition['visual_span_id']
        if span_id in transition_spans:
            raise StageContractError(f'REDACTED_370{span_id}')
        transition_spans.add(span_id)
    resolved['sfx'] = unique(resolved['sfx'], lambda row: (int(row['node']), int(row.get('offset_us', 0)), row['path'], row['source_start_us'], row['duration_us'], row['volume']))
    resolved['effects'] = unique(resolved['effects'], lambda row: (int(row['node']), int(row.get('offset_us', 0)), str(row.get('name', ''))))
    resolved['stickers'] = unique(resolved['stickers'], lambda row: (int(row['node']), int(row.get('offset_us', 0)), row.get('media_path') or row.get('resource_id'), row['duration_us'], json.dumps(row.get('clip_settings', {}), sort_keys=True), json.dumps(row.get('motion_keyframes', []), sort_keys=True)))
    resolved['effect_captions'] = unique(resolved['effect_captions'], lambda row: (int(row['node']), int(row.get('offset_us', 0)), str(row['text']), str(row.get('style_id', row.get('donor_index', 0)))))
    return resolved

def _source_path(package_root: Path, source_id: str) -> Path:
    direct = (package_root / source_id).resolve()
    if direct.is_file():
        return direct
    by_name = sorted(package_root.rglob(Path(source_id).name))
    matches = [path.resolve() for path in by_name if path.is_file()]
    if len(matches) != 1:
        raise StageContractError(f'REDACTED_371{source_id}')
    return matches[0]

def _project_original_onset_protection(package_root: Path, dialogue: dict[str, Any], decision: dict[str, Any], boundary_cache: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    event_id = str(dialogue.get('source_event_id', ''))
    ranges = decision.get('source_ranges', [])
    reusable_versions = {7, ORIGINAL_ONSET_CONTRACT_VERSION}
    if ranges and all((row.get('onset_protection', {}).get('contract_version') in reusable_versions for row in ranges)):
        try:
            for row in ranges:
                validate_original_onset_receipt(row['onset_protection'])
        except SmartEditError:
            pass
        else:
            return (copy.deepcopy(decision), False)
    source_path = _source_path(package_root, str(dialogue.get('source_id', '')))
    identity = {'version': ORIGINAL_ONSET_CONTRACT_VERSION, 'source': _file_identity(source_path), 'source_range': copy.deepcopy(dialogue.get('source_range')), 'semantic_binding': copy.deepcopy(dialogue.get('semantic_binding')), 'text': str(dialogue.get('text', '')), 'position_input': retained_prefix_position_input(dialogue), 'positioned_units': original_onset_position_units(package_root, dialogue), 'prefix_index': original_prefix_position_input(package_root, dialogue), 'decision': copy.deepcopy(decision)}
    cached = boundary_cache.get(event_id)
    if isinstance(cached, dict) and cached.get('input') == identity:
        projected = copy.deepcopy(cached['result'])
    else:
        try:
            projected = protect_original_voice_onsets(package_root, dialogue, decision, positioned_units=identity['positioned_units'])
        except SmartEditError as exc:
            raise StageContractError(f'{event_id}: {exc}') from exc
        boundary_cache[event_id] = {'source_event_id': event_id, 'input': identity, 'result': copy.deepcopy(projected)}
    return (projected, projected != decision)

def _normalize_original_source_ranges(ranges: list[dict[str, Any]], *, owner: str) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for index, raw in enumerate(ranges):
        if not isinstance(raw, dict):
            raise StageContractError(f'{owner}REDACTED_372{index}REDACTED_373')
        row = copy.deepcopy(raw)
        start_us = int(row.get('source_start_us', -1))
        end_us = int(row.get('source_end_us', -1))
        if start_us < 0 or end_us <= start_us:
            raise StageContractError(f'{owner}REDACTED_372{index}REDACTED_374')
        if normalized and start_us < int(normalized[-1]['source_start_us']):
            raise StageContractError(f'{owner}REDACTED_372{index}REDACTED_375')
        if normalized and start_us <= int(normalized[-1]['source_end_us']):
            normalized[-1]['source_end_us'] = max(int(normalized[-1]['source_end_us']), end_us)
            if str(row.get('text', '')):
                normalized[-1]['text'] = str(normalized[-1].get('text', '')) + str(row['text'])
            continue
        normalized.append(row)
    if not normalized:
        raise StageContractError(f'{owner}REDACTED_376')
    return normalized

def _attach_original_onset_protection(resolved_voice_node: dict[str, Any], cleaned_ranges: list[dict[str, Any]], *, owner: str, pause_cleanup: dict[str, Any] | None=None) -> list[dict[str, Any]]:
    if not cleaned_ranges:
        raise StageContractError(f'{owner}REDACTED_377')
    adopted_ranges = resolved_voice_node.get('source_ranges')
    if not isinstance(adopted_ranges, list) or not adopted_ranges:
        raise StageContractError(f'{owner}REDACTED_378')
    adopted_first = adopted_ranges[0]
    onset = adopted_first.get('onset_protection') if isinstance(adopted_first, dict) else None
    if not isinstance(onset, dict):
        raise StageContractError(f'{owner}REDACTED_379')
    try:
        validate_original_onset_receipt(onset)
    except SmartEditError as exc:
        raise StageContractError(f'{owner}: {exc}') from exc
    if pause_cleanup and pause_cleanup.get('method') == 'reiyo_sound_edges_v1' and (pause_cleanup.get('decision_source') == 'vad_nonspeech_auto_v1' or onset.get('locator_evidence', {}).get('timing_authority') is False) and pause_cleanup.get('removed_ranges'):
        available = pause_cleanup.get('input_identity', {})
        expected = [(int(adopted_first['source_start_us']), int(adopted_first['source_end_us']))]
        decisions = {d['id']: d for d in pause_cleanup.get('decisions', [])}
        removed = []
        for cut in pause_cleanup['removed_ranges']:
            decision = decisions.get(cut.get('review_id'), {})
            left, right = (int(cut['source_start_us']), int(cut['source_end_us']))
            if decision.get('action') != 'remove' or decision.get('disposition') != 'excess_blank' or (not expected[0][0] <= left < right <= expected[0][1]) or (not int(decision.get('remove_start_us', -1)) <= left < right <= int(decision.get('remove_end_us', -1))):
                raise StageContractError(f'{owner}REDACTED_380')
            removed.append((left, right))
        try:
            from scripts.aheng_smart_edit import _subtract_time_ranges
        except ImportError:
            from aheng_smart_edit import _subtract_time_ranges
        actual = [(max(expected[0][0], r['source_start_us']), min(expected[0][1], r['source_end_us'])) for r in cleaned_ranges if r['source_start_us'] < expected[0][1] and r['source_end_us'] > expected[0][0]]
        if available.get('source_start_us') != expected[0][0] or available.get('source_end_us') != expected[0][1] or _subtract_time_ranges(expected, removed) != actual:
            raise StageContractError(f'{owner}REDACTED_381')
    actual_start_us = int(cleaned_ranges[0].get('source_start_us', -1))
    if onset.get('status') == 'event_start_preserved_no_word_onset':
        protected_until_us = int(onset.get('protected_until_us', -1))
        protected_cursor_us = actual_start_us
        for cleaned in cleaned_ranges:
            left = int(cleaned.get('source_start_us', -1))
            right = int(cleaned.get('source_end_us', -1))
            if left > protected_cursor_us or right <= left:
                break
            protected_cursor_us = max(protected_cursor_us, right)
            if protected_cursor_us >= protected_until_us:
                break
        if actual_start_us != int(onset.get('source_start_us', -1)) or protected_until_us <= actual_start_us or protected_cursor_us < protected_until_us:
            raise StageContractError(f'{owner}REDACTED_382')
        projected = copy.deepcopy(cleaned_ranges)
        projected_onset = copy.deepcopy(onset)
        projected_onset['range_policy_version'] = ORIGINAL_RANGE_POLICY_VERSION
        projected[0]['onset_protection'] = projected_onset
        return projected
    retained_word_start_us = int(onset.get('retained_word_start_us', -1))
    if retained_word_start_us < 0 or actual_start_us < 0:
        raise StageContractError(f'{owner}REDACTED_383')
    retained_preroll_us = retained_word_start_us - actual_start_us
    if not 0 <= retained_preroll_us <= ORIGINAL_ONSET_PREROLL_US:
        raise StageContractError(f'{owner}REDACTED_384{actual_start_us}REDACTED_385{retained_word_start_us}')
    projected = copy.deepcopy(cleaned_ranges)
    projected_onset = copy.deepcopy(onset)
    projected_onset['source_start_us'] = actual_start_us
    projected_onset['retained_preroll_us'] = retained_preroll_us
    projected_onset['range_policy_version'] = ORIGINAL_RANGE_POLICY_VERSION
    projected[0]['onset_protection'] = projected_onset
    return projected

def _registered_complete_original_coverage(package_root: Path, dialogue: dict[str, Any], decision: dict[str, Any]) -> bool:
    selected_ids = decision.get('selected_text_unit_ids')
    if not isinstance(selected_ids, list) or not selected_ids:
        selected_ids = decision.get('aligned_unit_ids')
    if not isinstance(selected_ids, list) or not selected_ids:
        return False
    complete_range = complete_selected_successful_event_range(package_root, dialogue, [str(value) for value in selected_ids])
    if not isinstance(complete_range, dict):
        units = [row for row in dialogue.get('dialogue_units', []) if isinstance(row, dict) and str(row.get('unit_id', ''))]
        all_ids = [str(row['unit_id']) for row in units]
        source_range = dialogue.get('source_range', {})
        if not all_ids or [str(value) for value in selected_ids] != all_ids or isinstance(dialogue.get('original_prefix_exclusion'), dict) or isinstance(decision.get('original_onset_edit'), dict) or (not isinstance(source_range, dict)):
            return False
        try:
            complete_start = int(source_range['source_start_us'])
            complete_end = int(source_range['source_end_us'])
        except (KeyError, TypeError, ValueError):
            return False
    else:
        try:
            complete_start = int(complete_range['source_start_us'])
            complete_end = int(complete_range['source_end_us'])
        except (KeyError, TypeError, ValueError):
            return False
    first_range = next((row for row in decision.get('source_ranges', []) if isinstance(row, dict)), None)
    if isinstance(first_range, dict):
        onset = first_range.get('onset_protection')
        selected_spoken_text = str(decision.get('final_text', '')).rstrip()
        if isinstance(onset, dict) and selected_spoken_text and (str(first_range.get('text', '')).rstrip() == selected_spoken_text):
            try:
                validate_original_onset_receipt(onset)
                protected_start = int(onset['source_start_us'])
                retained_word_start = int(onset['retained_word_start_us'])
                row_start = int(first_range['source_start_us'])
                row_end = int(first_range['source_end_us'])
            except (KeyError, TypeError, ValueError, SmartEditError):
                pass
            else:
                if protected_start == row_start and complete_start <= protected_start <= retained_word_start < complete_end and (row_end >= complete_end):
                    complete_start = protected_start
    for row in decision.get('source_ranges', []):
        if not isinstance(row, dict):
            continue
        try:
            if int(row['source_start_us']) <= complete_start and int(row['source_end_us']) >= complete_end:
                return True
        except (KeyError, TypeError, ValueError):
            continue
    return False

def _prepare_original_audio(package_root: Path, slots: list[str], materials: dict[str, Any], stories: dict[str, dict[str, Any]], copies: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    parents: dict[str, dict[str, Any]] = {}
    index_path = package_root / 'REDACTED_83' / 'REDACTED_191' / 'material_index.json'
    material_index = read_json(index_path) if index_path.is_file() else {'materials': []}
    indexed_sources = {str(item.get('relative_path', '')).replace('\\', '/').casefold(): item for item in material_index.get('materials', []) if isinstance(item, dict)}
    try:
        from scripts.aheng_creative_authoring import compile_dialogue_registry
    except ImportError:
        from aheng_creative_authoring import compile_dialogue_registry
    dialogue_by_id = {str(row.get('source_event_id', '')): row for row in compile_dialogue_registry(package_root, materials) if isinstance(row, dict) and str(row.get('source_event_id', ''))}
    boundary_cache_path = package_root / 'REDACTED_83' / 'REDACTED_386' / 'REDACTED_387'
    saved_boundary_cache = read_json(boundary_cache_path) if boundary_cache_path.is_file() else {}
    boundary_cache = {str(row.get('source_event_id', '')): row for row in saved_boundary_cache.get('events', []) if isinstance(row, dict) and str(row.get('source_event_id', ''))}
    original_boundary_cache = copy.deepcopy(boundary_cache)
    used_bgm_ids: list[str] = []
    for slot in slots:
        events = {str(item.get('event_id', '')): item for item in stories[slot].get('writing_context', {}).get('event_spine', []) if isinstance(item, dict)}
        canonical = {str(node.get('event_id', '')): node for node in copies[slot].get('resolved_voice_sequence', []) if isinstance(node, dict) and str(node.get('event_id', ''))}
        for beat in copies[slot].get('beats', []):
            if not isinstance(beat, dict) or beat.get('voice_mode') != 'original':
                continue
            event_id = str(beat.get('event_id', ''))
            event = events.get(event_id)
            if not isinstance(event, dict):
                raise StageContractError(f'{slot}REDACTED_388{event_id}REDACTED_389')
            parent_id = f'{slot}:{event_id}'
            decision = canonical.get(event_id)
            if not isinstance(decision, dict):
                raise StageContractError(f'{parent_id}REDACTED_390')
            dialogue = dialogue_by_id.get(str(decision.get('source_event_id', '')))
            if isinstance(dialogue, dict):
                position_basis = dialogue.get('semantic_binding', {}).get('position_basis', {})
                if decision.get('decision') == 'keep_original' and (not isinstance(position_basis, dict) or position_basis.get('supports_keep_original') is not True) and (not _registered_complete_original_coverage(package_root, dialogue, decision)):
                    raise StageContractError(f'{parent_id}REDACTED_391')
                if decision.get('decision') == 'trim_original' and (not isinstance(position_basis, dict) or position_basis.get('supports_trim_original') is not True):
                    try:
                        alignment_quality = saved_source_alignment_quality(package_root, dialogue)
                    except (OSError, ValueError, SmartEditError) as exc:
                        raise StageContractError(f'{parent_id}REDACTED_392{exc}') from exc
                    if alignment_quality.get('passed') is not True and (not _registered_complete_original_coverage(package_root, dialogue, decision)):
                        raise StageContractError(f'{parent_id}REDACTED_393{alignment_quality}')
                decision, _onset_projected = _project_original_onset_protection(package_root, dialogue, decision, boundary_cache)
            source_ranges = decision.get('source_ranges') if isinstance(decision, dict) else None
            if not isinstance(source_ranges, list) or not source_ranges:
                raise StageContractError(f'{parent_id}REDACTED_394')
            source_ranges = _normalize_original_source_ranges(source_ranges, owner=parent_id)
            parents[parent_id] = {'id': parent_id, 'text': str(beat.get('text', '')), 'resolved_voice_node': copy.deepcopy(decision), 'range_ids': []}
            source_id = str(event.get('source_id', ''))
            source_path = str(_source_path(package_root, source_id))
            indexed_source = indexed_sources.get(source_id.replace('\\', '/').casefold(), {})
            protected = [{'source_start_us': int(row['source_start_us']) if isinstance(row.get('source_start_us'), int) else seconds_to_us(row['source_start']), 'source_end_us': int(row['source_end_us']) if isinstance(row.get('source_end_us'), int) else seconds_to_us(row['source_end']), 'protection_kind': 'vocal_event'} for row in indexed_source.get('speech_cleanup_review', {}).get('operations', []) if isinstance(row, dict) and row.get('kind') == 'protected_vocal_event']
            for range_index, source_range in enumerate(source_ranges, start=1):
                if not isinstance(source_range, dict):
                    raise StageContractError(f'{parent_id}REDACTED_395')
                range_id = f'{parent_id}REDACTED_396{range_index}'
                parents[parent_id]['range_ids'].append(range_id)
                rows.append({'id': range_id, 'path': source_path, 'source_start_us': int(source_range.get('source_start_us', -1)), 'source_end_us': int(source_range.get('source_end_us', -1)), 'onset_protection': copy.deepcopy(source_range.get('onset_protection', {})), 'text': str(source_range.get('text', '')), 'source_duration_us': int(indexed_source.get('duration_us', 0)), 'semantic_text': str(indexed_source.get('semantic_transcription_review', {}).get('transcript', '')), 'pause_analysis_root': str(package_root / 'REDACTED_397'), 'transcript_segments': [*copy.deepcopy(indexed_source.get('segments', [])), *(saved_pause_word_segments(package_root, dialogue) if isinstance(dialogue, dict) else [])], 'protected_source_ranges': [*protected, *[{**copy.deepcopy(protected_range), 'protection_kind': 'original_onset'} for protected_range in decision.get('protected_source_ranges', []) if isinstance(protected_range, dict)]]})
    if boundary_cache != original_boundary_cache:
        write_json_batch({boundary_cache_path: {'schema_version': 1, 'scope': 'original_voice_onset_protection', 'events': list(boundary_cache.values())}}, allowed_root=package_root / 'REDACTED_83')
    if not rows:
        return {}
    saved_path = package_root / 'REDACTED_83' / 'REDACTED_190' / 'story-pause-cleanup.json'
    reused = {}
    saved_by_id = {}
    if saved_path.is_file():
        saved = read_json(saved_path)
        saved_by_id = {str(item.get('id', '')): item for item in saved.get('segments', [])}
        compatible_cleanup = saved.get('schema_version') == 4 and saved.get('pause_cleanup_contract_version') == PAUSE_CLEANUP_CONTRACT_VERSION and (saved.get('original_range_policy_version') == ORIGINAL_RANGE_POLICY_VERSION)
        if compatible_cleanup:
            for parent_id, parent in parents.items():
                item = saved_by_id.get(parent_id, {})
                if item.get('text') != parent['text'] or item.get('resolved_voice_node') != parent['resolved_voice_node'] or (not item.get('source_ranges')):
                    continue
                try:
                    if original_onset_preparation_gaps({'nodes': [{'voice': {'mode': 'original', 'source_ranges': item['source_ranges'], 'pause_cleanup': item.get('pause_cleanup', {})}}]}):
                        continue
                    adopted = _attach_original_onset_protection(parent['resolved_voice_node'], item['source_ranges'], owner=parent_id, pause_cleanup=item.get('pause_cleanup'))
                except StageContractError:
                    continue
                if adopted == item['source_ranges']:
                    reused[parent_id] = copy.deepcopy(item)
    missing_range_ids = {rid for pid, parent in parents.items() if pid not in reused for rid in parent['range_ids']}
    pending_rows = [row for row in rows if row['id'] in missing_range_ids]
    for parent_id, parent in parents.items():
        previous = saved_by_id.get(parent_id, {})
        if previous.get('resolved_voice_node') == parent['resolved_voice_node']:
            previous_cleanup = previous.get('pause_cleanup', {})
            per_range = previous_cleanup.get('ranges', []) if previous_cleanup.get('method') == 'per_resolved_source_range' else [previous_cleanup]
            receipts = dict(zip(parent['range_ids'], per_range))
            for row in pending_rows:
                if row['id'] in receipts:
                    row['pause_cleanup'] = copy.deepcopy(receipts[row['id']])
    if not pending_rows:
        return reused
    result = plan_authorized_pause_cleanup(pending_rows, pacing_profile='reiyo')
    cleaned_by_id = {str(item.get('id', '')): item for item in result.get('segments', []) if isinstance(item, dict)}
    compiled: dict[str, dict[str, Any]] = dict(reused)
    for parent_id, parent in parents.items():
        if parent_id in reused:
            continue
        range_results = [cleaned_by_id[range_id] for range_id in parent['range_ids'] if range_id in cleaned_by_id]
        cleaned_ranges = _normalize_original_source_ranges([copy.deepcopy(source_range) for range_result in range_results for source_range in range_result.get('source_ranges', []) if isinstance(source_range, dict)], owner=parent_id)
        cleaned_ranges = _attach_original_onset_protection(parent['resolved_voice_node'], cleaned_ranges, owner=parent_id, pause_cleanup=range_results[0].get('pause_cleanup') if range_results else None)
        playback_mapping = _retained_playback_mapping(cleaned_ranges)
        final_pause_audit = reiyo_final_cut_audit(cleaned_ranges, [r.get('pause_cleanup', {}) for r in range_results])
        compiled[parent_id] = {**parent, 'source_start_us': int(cleaned_ranges[0]['source_start_us']), 'source_end_us': int(cleaned_ranges[-1]['source_end_us']), 'source_ranges': cleaned_ranges, 'playback_mapping': playback_mapping, 'final_pause_audit': final_pause_audit, 'kept_source_duration_us': sum((int(row['source_end_us']) - int(row['source_start_us']) for row in cleaned_ranges)), 'voice_resolution': {'operation': 'resolved_voice_sequence_then_pause_cleanup', 'source_ranges': copy.deepcopy(cleaned_ranges), 'playback_mapping': copy.deepcopy(playback_mapping), 'final_text': parent['text'], **{key: copy.deepcopy(parent['resolved_voice_node'].get(key)) for key in ('event_id', 'voice_mode', 'kind', 'decision', 'source_event_id', 'source_event_ids', 'aligned_unit_ids', 'selected_text_unit_ids', 'text_to_source_mapping', 'confirmed_prefix_exclusion', 'protected_source_ranges') if key in parent['resolved_voice_node']}}, 'pause_cleanup': copy.deepcopy(range_results[0].get('pause_cleanup', {})) if len(range_results) == 1 else {'method': 'per_resolved_source_range', 'ranges': [copy.deepcopy(range_result.get('pause_cleanup', {})) for range_result in range_results], 'removed_ranges': [copy.deepcopy(removed) for range_result in range_results for removed in range_result.get('pause_cleanup', {}).get('removed_ranges', []) if isinstance(removed, dict)]}}
    output = package_root / 'REDACTED_83' / 'REDACTED_190' / 'story-pause-cleanup.json'
    write_json_batch({output: {'schema_version': 4, 'onset_contract_version': ORIGINAL_ONSET_CONTRACT_VERSION, 'pause_cleanup_contract_version': PAUSE_CLEANUP_CONTRACT_VERSION, 'original_range_policy_version': ORIGINAL_RANGE_POLICY_VERSION, 'segments': list({**saved_by_id, **compiled}.values())}}, allowed_root=package_root / 'REDACTED_83')
    return compiled

def _playback_duration_us(source_duration_us: int, playback_rate: float=1.1) -> int:
    try:
        from scripts.aheng_program_model import _round_nonnegative_ratio
    except ImportError:
        from aheng_program_model import _round_nonnegative_ratio
    if playback_rate == 1.0:
        return source_duration_us
    from fractions import Fraction
    rate = Fraction(str(playback_rate))
    return _round_nonnegative_ratio(source_duration_us * rate.denominator, rate.numerator)

def _retained_playback_mapping(source_ranges: list[dict[str, Any]], playback_rate: float=1.1) -> list[dict[str, int]]:
    result: list[dict[str, int]] = []
    cumulative_source_us = 0
    for row in source_ranges:
        source_start_us = int(row['source_start_us'])
        source_end_us = int(row['source_end_us'])
        if source_end_us <= source_start_us:
            raise StageContractError('REDACTED_398')
        playback_start_us = _playback_duration_us(cumulative_source_us, playback_rate)
        cumulative_source_us += source_end_us - source_start_us
        playback_end_us = _playback_duration_us(cumulative_source_us, playback_rate)
        result.append({'source_start_us': source_start_us, 'source_end_us': source_end_us, 'playback_start_us': playback_start_us, 'playback_end_us': playback_end_us})
    return result

def _original_semantic_anchors(package_root: Path, dialogue: dict[str, Any], resolved: dict[str, Any], retained_ranges: list[dict[str, Any]], playback_mapping: list[dict[str, Any]], *, timeline_start_us: int, timeline_end_us: int) -> list[dict[str, Any]]:
    try:
        from scripts.aheng_smart_edit import POSITION_MAPPING_BASIS, POSITION_MAPPING_VERSION, SmartEditError, _alignment_characters, _character_to_word_indexes, _full_character_audio_map, full_event_alignment_inputs_match
    except ImportError:
        from aheng_smart_edit import POSITION_MAPPING_BASIS, POSITION_MAPPING_VERSION, SmartEditError, _alignment_characters, _character_to_word_indexes, _full_character_audio_map, full_event_alignment_inputs_match
    event_id = str(dialogue.get('source_event_id', ''))
    source_file = _source_path(package_root, str(dialogue.get('source_id', '')))
    alignment_input = {'version': 2, 'mapping_basis': POSITION_MAPPING_BASIS, 'mapping_version': POSITION_MAPPING_VERSION, 'source': _file_identity(source_file), 'source_range': copy.deepcopy(dialogue.get('source_range')), 'semantic_binding': copy.deepcopy(dialogue.get('semantic_binding', {})), 'text': str(dialogue.get('text', '')), 'word_timing': copy.deepcopy(dialogue.get('word_timing', []))}
    alignment_cache_path = package_root / 'REDACTED_83' / 'REDACTED_386' / 'REDACTED_399'
    alignment_cache = read_json(alignment_cache_path) if alignment_cache_path.is_file() else {'events': {}}
    saved_alignment = alignment_cache.get('events', {}).get(event_id, {})

    def current_word_positions_are_complete() -> bool:
        words = [word for word in dialogue.get('word_timing', []) if isinstance(word, dict)]
        try:
            indexes = _character_to_word_indexes(event_id, str(dialogue.get('text', '')), words)
        except (SmartEditError, KeyError, TypeError, ValueError):
            return False
        return bool(indexes) and all((index is not None for index in indexes))
    saved_input_matches = saved_alignment.get('input') == alignment_input
    saved_mapping_is_safe = saved_alignment.get('mapping_basis') == POSITION_MAPPING_BASIS or current_word_positions_are_complete()
    anchor_timing_source = 'source_word_position_with_character_interpolation'
    coarse_whole_event = False
    mapping_rows = [row for row in resolved.get('text_to_source_mapping', []) if isinstance(row, dict)]
    mapping_precisions = {str(row.get('position_precision', '')) for row in resolved.get('text_to_source_mapping', []) if isinstance(row, dict)}
    final_text = str(resolved.get('final_text', ''))
    dialogue_text = str(dialogue.get('text', ''))
    whole_event_projection = bool(mapping_rows) and (min((int(row.get('transcript_character_start', -1)) for row in mapping_rows)) == 0 and max((int(row.get('transcript_character_end', -1)) for row in mapping_rows)) == len(dialogue_text) and (min((int(row.get('final_text_start', -1)) for row in mapping_rows)) == 0) and (max((int(row.get('final_text_end', -1)) for row in mapping_rows)) == len(final_text)) and (final_text == dialogue_text))
    bound_text_projection = bool(mapping_rows)
    projected_end = 0
    for projection in mapping_rows:
        original_start = int(projection.get('transcript_character_start', -1))
        original_end = int(projection.get('transcript_character_end', -1))
        final_end = int(projection.get('final_text_end', -1))
        bound_text_projection = bound_text_projection and (int(projection.get('final_text_start', -1)) == projected_end and projected_end < final_end <= len(final_text) and (0 <= original_start < original_end <= len(dialogue_text)) and (dialogue_text[original_start:original_end].rstrip() == final_text[projected_end:final_end]))
        projected_end = final_end
    bound_text_projection = bound_text_projection and projected_end == len(final_text)
    whole_event_decision = str(resolved.get('decision', '')) == 'keep_original' or whole_event_projection
    source_range_only_keep = whole_event_decision and mapping_precisions and mapping_precisions.issubset({'source_level_range', 'whole_event_range', 'human_verified_event_range'})
    if source_range_only_keep:
        characters = []
        coarse_whole_event = True
        anchor_timing_source = 'whole_event_source_range_only'
    elif whole_event_projection and (not current_word_positions_are_complete()):
        characters = []
        coarse_whole_event = True
        anchor_timing_source = 'whole_event_trim_playback_mapping'
    elif saved_input_matches and isinstance(saved_alignment.get('characters'), list) and saved_alignment['characters'] and saved_mapping_is_safe:
        characters = copy.deepcopy(saved_alignment['characters'])
        anchor_timing_source = str(saved_alignment.get('timing_source', anchor_timing_source))
    else:
        trim_cache_path = package_root / 'REDACTED_83' / 'REDACTED_386' / 'dialogue-units.json'
        trim_cache = read_json(trim_cache_path) if trim_cache_path.is_file() else {}
        current_trim_input = {'mapping_basis': POSITION_MAPPING_BASIS, 'mapping_version': POSITION_MAPPING_VERSION, 'source_file': alignment_input['source'], 'source_range': alignment_input['source_range'], 'semantic_binding': alignment_input['semantic_binding'], 'text': alignment_input['text'], 'full_event_alignment_model': 'medium'}
        trim_mapping = next((row for row in trim_cache.get('events', []) if isinstance(row, dict) and row.get('source_event_id') == event_id and isinstance(row.get('alignment_input'), dict) and full_event_alignment_inputs_match(row['alignment_input'], current_trim_input)), None)
        cached_characters = trim_mapping.get('full_event_mapping', {}).get('character_map') if isinstance(trim_mapping, dict) else None
        if not (isinstance(trim_mapping, dict) and (trim_mapping.get('mapping_basis') == POSITION_MAPPING_BASIS or trim_mapping.get('full_event_mapping', {}).get('mapping_basis') == POSITION_MAPPING_BASIS or current_word_positions_are_complete())):
            cached_characters = None
        words = list(dialogue.get('word_timing') or [])
        if isinstance(cached_characters, list) and cached_characters:
            characters = copy.deepcopy(cached_characters)
        else:
            try:
                characters = _full_character_audio_map(event_id, str(dialogue.get('text', '')), words)
            except (SmartEditError, KeyError, ValueError, TypeError) as exc:
                if not (whole_event_decision or bound_text_projection or isinstance(resolved.get('confirmed_prefix_exclusion'), dict)):
                    raise StageContractError(f'{event_id}REDACTED_400') from exc
                characters = []
                coarse_whole_event = True
                anchor_timing_source = 'confirmed_prefix_boundary_playback_mapping' if isinstance(resolved.get('confirmed_prefix_exclusion'), dict) else 'edge_bounded_trim_playback_mapping' if bound_text_projection else 'whole_event_playback_mapping'
    retained: list[dict[str, Any]] = []
    if len(playback_mapping) != len(retained_ranges):
        raise StageContractError(f'{event_id}REDACTED_401')
    for row, mapping in zip(retained_ranges, playback_mapping, strict=True):
        source_start = int(row['source_start_us'])
        source_end = int(row['source_end_us'])
        if source_end <= source_start:
            raise StageContractError(f'{event_id}REDACTED_402')
        if int(mapping.get('source_start_us', -1)) != source_start or int(mapping.get('source_end_us', -1)) != source_end:
            raise StageContractError(f'{event_id}REDACTED_403')
        local_start = int(mapping.get('playback_start_us', -1))
        local_end = int(mapping.get('playback_end_us', -1))
        retained.append(build_source_timeline_mapping({'timeline_start_us': source_start, 'timeline_end_us': source_end, 'source_start_us': timeline_start_us + local_start, 'source_end_us': timeline_start_us + local_end}))
    if not playback_mapping or timeline_start_us + int(playback_mapping[-1].get('playback_end_us', -1)) != timeline_end_us:
        raise StageContractError(f'{event_id}REDACTED_404')
    if isinstance(resolved.get('confirmed_prefix_exclusion'), dict):
        coarse_whole_event = True
        anchor_timing_source = 'confirmed_prefix_boundary_playback_mapping'
    if coarse_whole_event:
        return [{'text': str(resolved.get('final_text', '')), 'timeline_start_us': timeline_start_us, 'timeline_end_us': timeline_end_us, 'spoken_start_us': timeline_start_us, 'spoken_end_us': timeline_end_us, 'spoken_ranges': [{'timeline_start_us': timeline_start_us + int(row['playback_start_us']), 'timeline_end_us': timeline_start_us + int(row['playback_end_us'])} for row in playback_mapping], 'timing_source': anchor_timing_source}]
    units = [str(unit) for unit in resolved.get('caption_units', []) if str(unit).strip()]
    final_cursor = 0
    spoken: list[tuple[int, int]] = []
    spoken_parts: list[list[dict[str, int]]] = []
    retained_unmapped_tail = False
    for unit_index, unit in enumerate(units):
        final_end = final_cursor + len(unit)
        located: list[tuple[int, int]] = []
        for mapping in mapping_rows:
            map_final_start = int(mapping.get('final_text_start', -1))
            map_final_end = int(mapping.get('final_text_end', -1))
            if map_final_end <= final_cursor or map_final_start >= final_end:
                continue
            original_start = int(mapping.get('transcript_character_start', -1))
            original_end = int(mapping.get('transcript_character_end', -1))
            if original_start < 0 or original_end <= original_start:
                continue
            for character in characters:
                char_start = int(character['transcript_character_start'])
                if not original_start <= char_start < original_end:
                    continue
                final_position = map_final_start + char_start - original_start
                if not final_cursor <= final_position < final_end:
                    continue
                speech_start = int(character['source_start_us'])
                speech_end = int(character['source_end_us'])
                for segment in retained:
                    overlap_start = max(speech_start, int(segment['timeline_start_us']))
                    overlap_end = min(speech_end, int(segment['timeline_end_us']))
                    if overlap_end <= overlap_start:
                        continue
                    try:
                        child = slice_source_timeline_mapping(segment, overlap_start, overlap_end)
                    except ProgramModelError:
                        continue
                    located.append((int(child['source_start_us']), int(child['source_end_us'])))
        if not located and unit_index == len(units) - 1 and spoken and (spoken[-1][1] < timeline_end_us):
            located = [(spoken[-1][1], timeline_end_us)]
            retained_unmapped_tail = True
        if not located:
            if bound_text_projection:
                return [{'text': final_text, 'timeline_start_us': timeline_start_us, 'timeline_end_us': timeline_end_us, 'spoken_start_us': timeline_start_us, 'spoken_end_us': timeline_end_us, 'spoken_ranges': [{'timeline_start_us': timeline_start_us + int(row['playback_start_us']), 'timeline_end_us': timeline_start_us + int(row['playback_end_us'])} for row in playback_mapping], 'timing_source': 'edge_bounded_trim_playback_mapping'}]
            raise StageContractError(f'{event_id}REDACTED_405{unit}')
        spoken.append((min((left for left, _ in located)), max((right for _, right in located))))
        spoken_parts.append([{'timeline_start_us': left, 'timeline_end_us': right} for left, right in sorted(set(located))])
        final_cursor = final_end
    if final_cursor != len(str(resolved.get('final_text', ''))):
        raise StageContractError(f'{event_id}REDACTED_406')
    boundaries = [timeline_start_us]
    for previous, following in zip(spoken, spoken[1:]):
        boundary = (previous[1] + following[0]) // 2
        if boundary <= boundaries[-1] or boundary >= timeline_end_us:
            raise StageContractError(f'{event_id}REDACTED_407')
        boundaries.append(boundary)
    boundaries.append(timeline_end_us)
    unit_timing_source = 'locator_words_with_unmapped_retained_tail_range' if retained_unmapped_tail else anchor_timing_source
    return [{'text': unit, 'timeline_start_us': boundaries[index], 'timeline_end_us': boundaries[index + 1], 'spoken_start_us': spoken[index][0], 'spoken_end_us': spoken[index][1], 'spoken_ranges': spoken_parts[index], 'timing_source': unit_timing_source} for index, unit in enumerate(units)]

def _compile_location_sound_program(package_root: Path, slot: str, materials: dict[str, Any], audio_program: dict[str, Any], nodes: list[dict[str, Any]], selections: list[dict[str, Any]], authorization: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if authorization.get('slot') != slot:
        raise StageContractError(f'{slot}REDACTED_408')
    try:
        from scripts.jianying.plan_builder import _probe_media_stream_bounds_us
    except ImportError:
        from jianying.plan_builder import _probe_media_stream_bounds_us
    candidates = {row['candidate_id']: row for row in materials.get('visual_candidates', [])}
    sources = {row['file']: row for row in materials.get('materials', [])}
    interludes = []
    paths: dict[str, str] = {}
    for index, selection in enumerate(selections):
        candidate = candidates.get(selection.get('visual_candidate_id'))
        if not candidate or candidate.get('usability') == 'reject':
            raise StageContractError(f'{slot}REDACTED_409')
        source_id = candidate['source_id']
        source = sources.get(source_id, {})
        if source.get('generated_visual_approval'):
            raise StageContractError(f'{slot}REDACTED_410')
        if source.get('has_human_speech') is not False or source.get('selection_review', {}).get('disposition') != 'usable' or source.get('speech_extraction_review', {}).get('extraction_complete') is not True:
            raise StageContractError(f'{slot}: {source_id}REDACTED_411')
        support = next((row for row in candidate.get('evidence_support', []) if row.get('support_id') == selection.get('visual_support_id')), None)
        if not support:
            raise StageContractError(f'{slot}REDACTED_412')
        start, end = (int(selection['source_start_us']), int(selection['source_end_us']))
        lower = max(int(candidate['source_start_us']), int(support['source_start_us']))
        upper = min(int(candidate['source_end_us']), int(support['source_end_us']))
        if not lower <= start < end <= upper:
            raise StageContractError(f'{slot}REDACTED_413')
        path = (package_root / source_id).resolve()
        if not path.is_relative_to(package_root.resolve()) or not path.is_file():
            raise StageContractError(f'{slot}REDACTED_414')
        if path.stat().st_size != source.get('bytes'):
            raise StageContractError(f'{slot}REDACTED_415')
        audio_start, audio_end = _probe_media_stream_bounds_us(path)['audio']
        if not audio_start <= start < end <= audio_end:
            raise StageContractError(f'{slot}REDACTED_416')
        identity = f'{slot}REDACTED_417{index + 1:02d}'
        paths[identity] = str(path)
        interludes.append({'before_audio_segment_id': selection['before_audio_segment_id'], 'segment': {'audio_segment_id': identity, 'mode': 'location_sound', 'delivery_event_id': '', 'text': '', 'source_id': source_id, 'source_start_us': start, 'source_end_us': end, 'playback_rate': 1.0, 'location_sound_evidence': {'source_id': source_id, 'visual_candidate_id': candidate['candidate_id'], 'visual_support_id': support['support_id'], 'source_start_us': lower, 'source_end_us': upper, 'has_audio': True, 'speech_status': 'no_speech'}}})
    program = insert_location_sound_interludes(audio_program, interludes, authorization)
    old_nodes = {segment['audio_segment_id']: node for segment, node in zip(audio_program['segments'], nodes, strict=True)}
    projected = []
    for segment in program['segments']:
        identity = segment['audio_segment_id']
        if identity in old_nodes:
            projected.append(copy.deepcopy(old_nodes[identity]))
            continue
        projected.append({'text': '', 'show_caption': False, 'information_hold_us': 0, 'visuals': [], 'voice': {'mode': 'location_sound', 'path': paths[identity], 'source_start_us': segment['source_start_us'], 'duration_us': segment['timeline_end_us'] - segment['timeline_start_us'], 'playback_rate': 1.0, 'volume': 1.0, 'processing': {'separate_from_picture': True, 'denoise': False, 'loudness_normalization': False, 'jianying_native_noise_reduction': False, 'jianying_native_voice_enhance': False}}})
    return (program, projected)

def _display_visual_anchors(slot, event_id, segment, node, anchors):
    mode = str(segment.get('mode', ''))
    coarse_sources = {'tts': {'complete_tts_audio_extent_with_deterministic_caption_display', 'generated_audio_extent_without_word_position'}, 'original': {'whole_event_playback_mapping', 'whole_event_source_range_only', 'whole_event_trim_playback_mapping', 'edge_bounded_trim_playback_mapping', 'confirmed_prefix_boundary_playback_mapping'}}
    units = str(node.get('spoken_caption_text', '')).split('REDACTED_248')
    if len(anchors) != 1 or len(units) <= 1 or str(anchors[0].get('timing_source', '')) not in coarse_sources.get(mode, set()):
        return anchors
    try:
        from scripts.jianying.plan_builder import _display_caption_unit_ranges
    except ImportError:
        from jianying.plan_builder import _display_caption_unit_ranges
    origin = int(segment['timeline_start_us'])
    duration = int(segment['timeline_end_us']) - origin
    ranges = _display_caption_unit_ranges(node, duration, preserve_punctuation=True, plan={'audio_program': {'segments': [segment], 'semantic_time_anchors': anchors}}, node_index=0)
    if len(ranges) != len(units):
        raise StageContractError(f'{slot}: {event_id}REDACTED_418')
    return [{'anchor_id': f'{slot}-{event_id}REDACTED_12{index + 1:02d}', 'event_id': event_id, 'voice_mode': mode, 'caption_unit_index': index, 'caption_unit_indices': [index], 'text': text, 'timeline_start_us': origin + start, 'timeline_end_us': origin + end, 'spoken_ranges': [], 'timing_source': 'estimated_caption_display_for_visual_selection'} for index, (text, (start, end)) in enumerate(zip(units, ranges, strict=True))]

def _with_display_visual_clock(slot, plan):
    plan = copy.deepcopy(plan)
    audio = plan['audio_program']
    anchors = audio.get('semantic_time_anchors', [])
    for segment, node in zip(audio['segments'], plan['nodes'], strict=True):
        if segment.get('mode') not in {'tts', 'original'}:
            continue
        event_id = segment['delivery_event_id']
        original = [row for row in anchors if row.get('event_id') == event_id]
        projected = _display_visual_anchors(slot, event_id, segment, node, original)
        if projected is original:
            continue
        anchors = [row for row in anchors if row.get('event_id') != event_id] + projected
        segment['semantic_time_anchor_ids'] = [row['anchor_id'] for row in projected]
        node['caption_unit_groups'] = [[row['caption_unit_index']] for row in projected]
    audio['semantic_time_anchors'] = sorted(anchors, key=lambda row: int(row['timeline_start_us']))
    return plan

def _compile_music_led_clock(slot: str, story: dict[str, Any], copy_document: dict[str, Any]):
    if copy_document.get('editing_route') != 'music_led':
        raise StageContractError(f'{slot}REDACTED_419')
    if copy_document.get('resolved_voice_sequence') or any((row.get('voice_mode') in {'original', 'tts'} for row in copy_document.get('beats', []) if isinstance(row, dict))):
        raise StageContractError(f'{slot}REDACTED_420')
    beats = story.get('delivery_story', {}).get('beats', [])
    if not isinstance(beats, list) or not beats:
        raise StageContractError(f'{slot}REDACTED_421')
    segments, nodes, anchors = ([], [], [])
    cursor = 0
    seen = set()
    for index, beat in enumerate(beats, 1):
        if not isinstance(beat, dict) or beat.get('origin') != 'visual':
            raise StageContractError(f'{slot}REDACTED_422')
        event_id = str(beat.get('delivery_event_id', '')).strip()
        intent = str(beat.get('statement', '')).strip()
        duration = beat.get('duration_us')
        if not event_id or event_id in seen or (not intent) or isinstance(duration, bool) or (not isinstance(duration, int)) or (duration <= 0):
            raise StageContractError(f'{slot}REDACTED_423')
        seen.add(event_id)
        segment_id, anchor_id = (f'{slot}REDACTED_424{index:02d}', f'{slot}-{event_id}REDACTED_425')
        segments.append({'audio_segment_id': segment_id, 'delivery_event_id': event_id, 'mode': 'silent', 'text': '', 'playback_rate': 1.0, 'timeline_start_us': cursor, 'timeline_end_us': cursor + duration, 'semantic_time_anchor_ids': [anchor_id], 'requires_visual_proof': False})
        anchors.append({'anchor_id': anchor_id, 'event_id': event_id, 'voice_mode': 'silent', 'caption_unit_index': 0, 'text': intent, 'timeline_start_us': cursor, 'timeline_end_us': cursor + duration, 'timing_source': 'authored_visual_segment_not_speech'})
        if beat.get('visual_candidate_ids'):
            anchors[-1]['required_visual_candidate_ids'] = list(beat['visual_candidate_ids'])
        if beat.get('creative_treatment'):
            anchors[-1]['creative_treatment'] = copy.deepcopy(beat['creative_treatment'])
        if beat.get('source_window'):
            anchors[-1]['source_window'] = copy.deepcopy(beat['source_window'])
        if beat.get('action_highlight') is not None:
            anchors[-1]['action_highlight'] = copy.deepcopy(beat['action_highlight'])
            anchors[-1]['required_visual_candidate_ids'] = list(beat['visual_candidate_ids'])
        nodes.append({'text': '', 'show_caption': False, 'visuals': [], 'information_hold_us': 0, 'voice': {'mode': 'silent', 'duration_us': duration, 'duration_source': 'authored_visual_segment', 'playback_rate': 1.0, 'processing': {'denoise': False, 'loudness_normalization': True}}})
        cursor += duration
    return ({'schema_version': 1, 'program_type': 'audio_program', 'editing_route': 'music_led', 'program_profile': 'no_narration_reference', 'duration_us': cursor, 'segments': segments, 'semantic_time_anchors': anchors}, nodes)

def compile_audio_program(package_root: Path, slot: str, materials: dict[str, Any], story: dict[str, Any], copy_document: dict[str, Any], cleanup: dict[str, dict[str, Any]], *, location_sound_selections: list[dict[str, Any]] | None=None, location_sound_authorization: dict[str, Any] | None=None, original_rate_authorization: dict[str, Any] | None=None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if story.get('editing_route') == 'music_led':
        if location_sound_selections:
            raise StageContractError(f'{slot}REDACTED_426')
        return _compile_music_led_clock(slot, story, copy_document)
    original_rate = float((original_rate_authorization or {}).get('rate', 1.1))
    events = {str(item.get('event_id', '')): item for item in story.get('writing_context', {}).get('event_spine', []) if isinstance(item, dict)}
    canonical = {str(node.get('event_id', '')): node for node in copy_document.get('resolved_voice_sequence', []) if isinstance(node, dict) and str(node.get('event_id', ''))}
    segments: list[dict[str, Any]] = []
    nodes: list[dict[str, Any]] = []
    semantic_time_anchors: list[dict[str, Any]] = []
    tts_receipt_path = package_root / 'QA' / 'REDACTED_427' / 'podcast_tts_generation.json'
    tts_receipt = read_json(tts_receipt_path) if tts_receipt_path.is_file() else {}
    tts_alignment_by_identity = {json.dumps(row['alignment_identity'], ensure_ascii=False, sort_keys=True): row.get('semantic_time_anchors') for row in tts_receipt.get('nodes', []) if isinstance(row, dict) and str(row.get('slot', '')).upper() == slot and isinstance(row.get('alignment_identity'), dict) and isinstance(row.get('semantic_time_anchors'), list)}
    dialogue_by_id: dict[str, dict[str, Any]] | None = None
    cursor = 0
    for index, beat in enumerate(copy_document.get('beats', []), start=1):
        event_id = str(beat.get('event_id', ''))
        mode = str(beat.get('voice_mode', ''))
        resolved = canonical.get(event_id)
        if not isinstance(resolved, dict):
            raise StageContractError(f'{slot}: {event_id}REDACTED_428')
        expected_mode = str(resolved.get('voice_mode') or ('original' if resolved.get('kind') == 'original' else 'tts'))
        if mode != expected_mode or str(beat.get('text', '')) != str(resolved.get('final_text', '')):
            raise StageContractError(f'{slot}: {event_id}REDACTED_429')
        audio_id = f'{slot}REDACTED_430{index:02d}'
        base = {'audio_segment_id': audio_id, 'delivery_event_id': event_id, 'mode': mode, 'text': str(resolved.get('final_text', '')), 'timeline_start_us': cursor, 'playback_rate': 1.1, 'requires_visual_proof': False}
        if mode == 'tts':
            try:
                from scripts.aheng_program_model import required_speech_rate
            except ImportError:
                from aheng_program_model import required_speech_rate
            backend = str(beat.get('tts_backend', 'sami'))
            rate = required_speech_rate('tts', backend)
            base.update(playback_rate=rate, tts_backend=backend)
            raw_duration = int(beat.get('audio_duration_us', -1))
            if raw_duration <= 0:
                raise StageContractError(f'{slot}REDACTED_431{event_id}REDACTED_432')
            duration = _playback_duration_us(raw_duration, rate)
            path = (package_root / str(beat.get('audio_path', ''))).resolve()
            if not path.is_file():
                raise StageContractError(f'{slot}REDACTED_433{path}')
            voice = {'mode': 'tts', 'path': str(path), 'pre_generated_path': str(path), 'backend': backend, 'target_units': max(1, round(duration / 125000)), 'duration_us': duration, 'volume': 1.0, 'playback_rate': rate, 'speaker': str(beat.get('speaker', 'REDACTED_434')), 'processing': {'denoise': False, 'loudness_normalization': True, 'jianying_native_noise_reduction': True, 'jianying_native_voice_enhance': True}}
        elif mode == 'original':
            event = events.get(event_id)
            prepared = cleanup.get(f'{slot}:{event_id}')
            if not isinstance(event, dict) or not isinstance(prepared, dict):
                raise StageContractError(f'{slot}REDACTED_388{event_id}REDACTED_435')
            source_ranges = prepared.get('source_ranges', [])
            kept = sum((int(row['source_end_us']) - int(row['source_start_us']) for row in source_ranges))
            duration = _playback_duration_us(kept, original_rate)
            if original_rate != 1.1:
                prepared = copy.deepcopy(prepared)
                prepared['playback_mapping'] = _retained_playback_mapping(source_ranges, original_rate)
                if isinstance(prepared.get('voice_resolution'), dict):
                    prepared['voice_resolution']['playback_mapping'] = copy.deepcopy(prepared['playback_mapping'])
            base['playback_rate'] = original_rate
            path = _source_path(package_root, str(event.get('source_id', '')))
            base.update({'source_id': str(event.get('source_id', '')), 'source_start_us': int(source_ranges[0]['source_start_us']), 'source_end_us': int(source_ranges[-1]['source_end_us']), 'source_ranges': source_ranges, 'playback_mapping': copy.deepcopy(prepared.get('playback_mapping', [])), 'voice_resolution': prepared.get('voice_resolution'), 'pause_cleanup': prepared.get('pause_cleanup'), 'final_pause_audit': prepared.get('final_pause_audit')})
            voice = {'mode': 'original', 'path': str(path), 'candidate_id': event_id, 'source_start_us': int(source_ranges[0]['source_start_us']), 'duration_us': duration, 'volume': 1.0, 'playback_rate': original_rate, 'source_ranges': source_ranges, 'playback_mapping': copy.deepcopy(prepared.get('playback_mapping', [])), 'voice_resolution': base['voice_resolution'], 'pause_cleanup': base['pause_cleanup'], 'final_pause_audit': base['final_pause_audit'], 'processing': {'separate_from_picture': True, 'denoise': True, 'loudness_normalization': True, 'jianying_native_noise_reduction': True, 'jianying_native_voice_enhance': True}}
        else:
            raise StageContractError(f'{slot}REDACTED_436{mode}')
        base['timeline_end_us'] = cursor + duration
        aligned_resolved = resolved
        if mode == 'tts':
            try:
                from scripts.aheng_copy import _semantic_units_for_beat, _tts_alignment_identity
            except ImportError:
                from aheng_copy import _semantic_units_for_beat, _tts_alignment_identity
            alignment_key = json.dumps(_tts_alignment_identity(path, str(resolved.get('final_text', '')), _semantic_units_for_beat(copy_document, beat), raw_duration), ensure_ascii=False, sort_keys=True)
            tts_anchors = tts_alignment_by_identity.get(alignment_key)
            if not isinstance(tts_anchors, list) or not tts_anchors:
                raise StageContractError(f'{slot}REDACTED_431{event_id}REDACTED_437')
            aligned_resolved = copy.deepcopy(resolved)
            aligned_resolved['semantic_time_anchors'] = [{**({'caption_unit_indices': row['caption_unit_indices']} if 'caption_unit_indices' in row else {}), **{key: row[key] for key in ('start_boundary_source', 'end_boundary_source') if key in row}, 'text': str(row.get('text', '')), 'timeline_start_us': int(base['timeline_start_us']) + _playback_duration_us(int(row['audio_start_us']), rate), 'timeline_end_us': int(base['timeline_start_us']) + _playback_duration_us(int(row['audio_end_us']), rate), **{key: int(base['timeline_start_us']) + _playback_duration_us(int(row[key]), rate) for key in ('spoken_start_us', 'spoken_end_us') if key in row}, 'timing_source': str(row.get('timing_source', ''))} for row in tts_anchors if isinstance(row, dict)]
        elif mode == 'original':
            if dialogue_by_id is None:
                try:
                    from scripts.aheng_creative_authoring import compile_dialogue_registry
                except ImportError:
                    from aheng_creative_authoring import compile_dialogue_registry
                dialogue_by_id = {str(row.get('source_event_id', '')): row for row in compile_dialogue_registry(package_root, materials)}
            source_event_id = str(resolved.get('source_event_id', ''))
            dialogue = dialogue_by_id.get(source_event_id)
            if not isinstance(dialogue, dict):
                raise StageContractError(f'{slot}: {event_id}REDACTED_438')
            aligned_resolved = copy.deepcopy(prepared.get('voice_resolution', resolved))
            aligned_resolved['final_text'] = str(resolved.get('final_text', ''))
            aligned_resolved['caption_units'] = copy.deepcopy(resolved.get('caption_units', []))
            aligned_resolved['semantic_time_anchors'] = _original_semantic_anchors(package_root, dialogue, aligned_resolved, source_ranges, prepared.get('playback_mapping', []), timeline_start_us=cursor, timeline_end_us=cursor + duration)
            if len(aligned_resolved['semantic_time_anchors']) == 1 and aligned_resolved['semantic_time_anchors'][0].get('timing_source') in {'whole_event_playback_mapping', 'whole_event_source_range_only', 'whole_event_trim_playback_mapping', 'edge_bounded_trim_playback_mapping', 'confirmed_prefix_boundary_playback_mapping'}:
                aligned_resolved['caption_units'] = [str(resolved.get('final_text', ''))]
        anchors = _semantic_time_anchors(slot, beat, aligned_resolved, timeline_start_us=int(base['timeline_start_us']), timeline_end_us=int(base['timeline_end_us']))
        base['semantic_time_anchor_ids'] = [row['anchor_id'] for row in anchors]
        semantic_time_anchors.extend(anchors)
        cursor += duration
        segments.append(base)
        nodes.append({'text': base['text'], 'information_hold_us': 0, 'spoken_caption_text': 'REDACTED_248'.join(spoken_caption_units_for_beat(beat)), 'caption_text': 'REDACTED_248'.join(subtitle_units_for_beat(beat)), **({'caption_unit_groups': [row['caption_unit_indices'] for row in anchors]} if mode == 'tts' and all(('caption_unit_indices' in row for row in anchors)) else {}), 'voice': voice, 'visuals': []})
        display_anchors = _display_visual_anchors(slot, event_id, base, nodes[-1], anchors)
        if display_anchors is not anchors:
            semantic_time_anchors[-len(anchors):] = display_anchors
            base['semantic_time_anchor_ids'] = [row['anchor_id'] for row in display_anchors]
            nodes[-1]['caption_unit_groups'] = [row['caption_unit_indices'] for row in display_anchors]
    compiled = ({'schema_version': 1, 'program_type': 'audio_program', 'program_profile': story.get('conversion_mode'), 'duration_us': cursor, 'segments': segments, 'semantic_time_anchors': semantic_time_anchors, **({'original_rate_authorization': copy.deepcopy(original_rate_authorization)} if original_rate_authorization else {})}, nodes)
    if location_sound_selections:
        return _compile_location_sound_program(package_root, slot, materials, compiled[0], compiled[1], location_sound_selections, location_sound_authorization or {})
    return compiled

def _execution_audio_inputs(package_root: Path, slot: str, materials: dict[str, Any], story: dict[str, Any], copy_document: dict[str, Any], *, original_rate_authorization: dict[str, Any] | None=None) -> dict[str, Any]:
    if story.get('editing_route') == 'music_led':
        if copy_document.get('editing_route') != 'music_led':
            raise StageContractError(f'{slot}REDACTED_439')
        return {'schema_version': 3, 'slot': slot, 'editing_route': 'music_led', 'visual_beats': copy.deepcopy(story.get('delivery_story', {}).get('beats', []))}
    events = {str(item.get('event_id', '')): item for item in story.get('writing_context', {}).get('event_spine', []) if isinstance(item, dict)}
    canonical = {str(node.get('event_id', '')): node for node in copy_document.get('resolved_voice_sequence', []) if isinstance(node, dict) and str(node.get('event_id', ''))}
    try:
        from scripts.aheng_creative_authoring import compile_dialogue_registry
    except ImportError:
        from aheng_creative_authoring import compile_dialogue_registry
    dialogue_by_id = {str(item.get('source_event_id', '')): item for item in (compile_dialogue_registry(package_root, materials) if any((beat.get('voice_mode') == 'original' for beat in copy_document.get('beats', []))) else []) if isinstance(item, dict) and str(item.get('source_event_id', ''))}
    tts_receipt_path = package_root / 'QA' / 'REDACTED_427' / 'podcast_tts_generation.json'
    tts_receipt = read_json(tts_receipt_path) if tts_receipt_path.is_file() else {}
    tts_timings = {int(row.get('node', -1)): row.get('semantic_time_anchors', []) for row in tts_receipt.get('nodes', []) if isinstance(row, dict) and str(row.get('slot', '')).upper() == slot}
    beats: list[dict[str, Any]] = []
    for beat_index, beat in enumerate(copy_document.get('beats', [])):
        if not isinstance(beat, dict):
            continue
        event_id = str(beat.get('event_id', ''))
        row = {key: copy.deepcopy(beat.get(key)) for key in ('event_id', 'voice_mode', 'text', 'caption_units', 'audio_duration_us', 'speaker', 'tts_backend') if key in beat}
        if beat.get('voice_mode') == 'original':
            event = events.get(event_id, {})
            resolved = canonical.get(event_id)
            if not isinstance(resolved, dict):
                raise StageContractError(f'{slot}: {event_id}REDACTED_440')
            source_path = _source_path(package_root, str(event.get('source_id', '')))
            row['original_source'] = {'file': _file_identity(source_path), 'source_id': event.get('source_id'), 'source_start_us': event.get('source_start_us'), 'source_end_us': event.get('source_end_us'), 'candidate_id': event.get('candidate_id'), 'voice_resolution': copy.deepcopy(resolved)}
            dialogue = dialogue_by_id.get(str(resolved.get('source_event_id', '')))
            if isinstance(dialogue, dict):
                row['original_source']['onset_position_inputs'] = {'units': original_onset_position_units(package_root, dialogue), 'prefix_index': original_prefix_position_input(package_root, dialogue)}
            prefix = copy.deepcopy(resolved.get('confirmed_prefix_exclusion'))
            if not isinstance(prefix, dict):
                prefix = leading_production_direction_prefix(str(dialogue.get('text', ''))) if isinstance(dialogue, dict) else None
            if isinstance(prefix, dict) and prefix.get('disposition') == 'confirmed_exclude_from_original':
                row['original_source']['confirmed_prefix_exclusion'] = prefix
        elif beat.get('voice_mode') == 'tts':
            audio_path = (package_root / str(beat.get('audio_path', ''))).resolve()
            row['tts_file'] = _file_identity(audio_path) if audio_path.is_file() else {'path': str(audio_path), 'missing': True}
            row['tts_semantic_time_anchors'] = copy.deepcopy(tts_timings.get(beat_index, []))
        beats.append(row)
    materials_path = package_root / 'REDACTED_160' / 'materials.json'
    tts_receipt_path = package_root / 'QA' / 'REDACTED_427' / 'podcast_tts_generation.json'
    return {'schema_version': 3, 'slot': slot, 'beats': beats, 'alignment_inputs': {'materials': _file_identity(materials_path) if materials_path.is_file() else None, 'REDACTED_441': _file_identity(tts_receipt_path) if tts_receipt_path.is_file() else None, 'playback_rate': float((original_rate_authorization or {}).get('rate', 1.1)), 'tts_playback_rate': DEFAULT_TTS_PLAYBACK_RATE, 'program_model_contract_version': PROGRAM_MODEL_CONTRACT_VERSION, **({'original_rate_authorization': copy.deepcopy(original_rate_authorization)} if original_rate_authorization else {}), 'original_alignment_version': 2, 'tts_visual_display_clock_version': int(any((beat.get('voice_mode') == 'tts' for beat in copy_document.get('beats', [])))), 'original_range_policy_version': ORIGINAL_RANGE_POLICY_VERSION, 'onset_contract_version': ORIGINAL_ONSET_CONTRACT_VERSION, 'pause_cleanup_contract_version': PAUSE_CLEANUP_CONTRACT_VERSION}}

def _execution_audio_consumption_projection(value: dict[str, Any]) -> dict[str, Any]:
    if value.get('editing_route') == 'music_led':
        return {'slot': str(value.get('slot', '')), 'editing_route': 'music_led', 'visual_beats': copy.deepcopy(value.get('visual_beats', []))}
    projected_beats: list[dict[str, Any]] = []
    for beat in value.get('beats', []):
        if not isinstance(beat, dict):
            continue
        row = {key: copy.deepcopy(beat.get(key)) for key in ('event_id', 'voice_mode', 'text', 'caption_units', 'audio_duration_us', 'speaker', 'tts_file', 'tts_backend', 'tts_semantic_time_anchors') if key in beat}
        original = beat.get('original_source')
        if isinstance(original, dict):
            resolution = original.get('voice_resolution')
            row['original_source'] = {key: copy.deepcopy(original.get(key)) for key in ('file', 'source_id', 'confirmed_prefix_exclusion', 'onset_position_inputs') if key in original}
            if isinstance(resolution, dict):
                consumed_resolution = execution_voice_node_projection(resolution)
                row['original_source'].update({'final_text': str(consumed_resolution.get('final_text', '')), 'source_event_id': str(consumed_resolution.get('source_event_id', '')), 'source_ranges': copy.deepcopy(consumed_resolution.get('source_ranges', [])), 'text_to_source_mapping': copy.deepcopy(consumed_resolution.get('text_to_source_mapping', []))})
            else:
                row['original_source']['source_ranges'] = [{'source_start_us': original.get('source_start_us'), 'source_end_us': original.get('source_end_us')}]
        projected_beats.append(row)
    return {'slot': str(value.get('slot', '')), 'tts_visual_display_clock_version': value.get('alignment_inputs', {}).get('tts_visual_display_clock_version', 0), 'original_range_policy_version': value.get('alignment_inputs', {}).get('original_range_policy_version', 0), 'onset_contract_version': value.get('alignment_inputs', {}).get('onset_contract_version', 0), 'pause_cleanup_contract_version': value.get('alignment_inputs', {}).get('pause_cleanup_contract_version', 0), 'playback_rate': float(value.get('alignment_inputs', {}).get('playback_rate', 1.1)), 'tts_playback_rate': float(value.get('alignment_inputs', {}).get('tts_playback_rate', 1.0)), 'program_model_contract_version': int(value.get('alignment_inputs', {}).get('program_model_contract_version', 0)), **({'original_rate_authorization': value['alignment_inputs']['original_rate_authorization']} if value.get('alignment_inputs', {}).get('original_rate_authorization') else {}), 'beats': projected_beats}

def _prepare_execution_audio(package_root: Path, slots: list[str], prepared_content_chain: tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]] | None=None) -> tuple[tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]], dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]], dict[str, Any]]:
    content_chain = prepared_content_chain or _load_content_chain(package_root, slots)
    materials, stories, copies = content_chain
    try:
        from scripts.aheng_program_model import original_speech_rate_authorization
    except ImportError:
        from aheng_program_model import original_speech_rate_authorization
    original_slots = {slot for slot in slots if any((beat.get('voice_mode') == 'original' for beat in copies[slot].get('beats', [])))}
    music_slots = {slot for slot in slots if stories[slot].get('editing_route') == 'music_led'}
    operation = current_operation_for_package(package_root) if original_slots or music_slots else {}
    rate_authorizations = {slot: original_speech_rate_authorization(operation, slot) if slot in original_slots else None for slot in slots}
    for slot in slots:
        if slot not in music_slots:
            ensure_existing_tts_alignments(package_root, slot, copies[slot])
    audio_programs: dict[str, dict[str, Any]] = {}
    nodes: dict[str, list[dict[str, Any]]] = {}
    reused_slots: list[str] = []
    missing_slots: list[str] = []
    audio_inputs = {slot: _execution_audio_inputs(package_root, slot, materials, stories[slot], copies[slot], original_rate_authorization=rate_authorizations[slot]) for slot in slots}
    for slot in slots:
        cache_path = package_root / 'REDACTED_83' / 'REDACTED_89' / f'{slot}REDACTED_85'
        cached: dict[str, Any] | None = None
        if cache_path.is_file():
            try:
                candidate = read_json(cache_path)
                audio_program = candidate.get('audio_program')
                cached_nodes = candidate.get('nodes')
                if not isinstance(cached_nodes, list):
                    plan_path = package_root / 'REDACTED_162' / f'{slot}REDACTED_85'
                    if plan_path.is_file():
                        current_plan = read_json(plan_path)
                        if current_plan.get('audio_program') == audio_program:
                            cached_nodes = current_plan.get('nodes')
                expected_nodes = stories[slot].get('delivery_story', {}).get('beats', []) if slot in music_slots else copies[slot].get('beats', [])
                if _execution_audio_consumption_projection(candidate.get('audio_inputs', {})) == _execution_audio_consumption_projection(audio_inputs[slot]) and isinstance(audio_program, dict) and isinstance(cached_nodes, list) and (len(cached_nodes) == len(expected_nodes)):
                    validate_audio_program(audio_program, stories[slot].get('delivery_story', {}))
                    if original_onset_preparation_gaps({'nodes': cached_nodes}):
                        raise StageContractError('REDACTED_442')
                    comparison_beats = [{'text': ''} for _ in cached_nodes] if slot in music_slots else copies[slot].get('beats', [])
                    for segment, node, beat in zip(audio_program.get('segments', []), cached_nodes, comparison_beats, strict=True):
                        if str(segment.get('text', '')) != str(beat.get('text', '')) or str(node.get('text', '')) != str(beat.get('text', '')):
                            raise StageContractError(f'{slot}REDACTED_443')
                        voice = node.get('voice', {})
                        voice_path = Path(str(voice.get('path', ''))).expanduser()
                        if voice.get('mode') != 'silent' and (not voice_path.is_file()):
                            raise StageContractError(f'{slot}REDACTED_444')
                    normalized_nodes = compile_current_delivery_controls({'nodes': cached_nodes})['nodes']
                    for cached_node in normalized_nodes:
                        voice = cached_node.get('voice') if isinstance(cached_node, dict) else None
                        pause_cleanup = voice.get('pause_cleanup') if isinstance(voice, dict) else None
                        if isinstance(pause_cleanup, dict) and pause_cleanup.get('method') == 'per_resolved_source_range' and isinstance(pause_cleanup.get('ranges'), list) and (len(pause_cleanup['ranges']) == 1):
                            voice['pause_cleanup'] = copy.deepcopy(pause_cleanup['ranges'][0])
                    cached = {'audio_program': audio_program, 'nodes': normalized_nodes}
            except (OSError, ValueError, KeyError, TypeError, StageContractError, ProgramModelError):
                cached = None
        if cached is None:
            missing_slots.append(slot)
            continue
        audio_programs[slot] = cached['audio_program']
        nodes[slot] = cached['nodes']
        reused_slots.append(slot)
    original_slots = [slot for slot in missing_slots if any((isinstance(beat, dict) and beat.get('voice_mode') == 'original' for beat in copies[slot].get('beats', [])))]
    cleanup = _prepare_original_audio(package_root, original_slots, materials, stories, copies) if original_slots else {}
    outputs: dict[Path, dict[str, Any]] = {}
    for slot in missing_slots:
        audio_program, slot_nodes = compile_audio_program(package_root, slot, materials, stories[slot], copies[slot], cleanup, original_rate_authorization=rate_authorizations[slot])
        audio_programs[slot] = audio_program
        nodes[slot] = slot_nodes
        outputs[package_root / 'REDACTED_83' / 'REDACTED_89' / f'{slot}REDACTED_85'] = {'schema_version': 3, 'slot': slot, 'audio_inputs': audio_inputs[slot], 'audio_program': audio_program, 'nodes': slot_nodes}
    if original_slots:
        try:
            from scripts.visual_selection_policy import separate_character_genders, source_character_genders
        except ImportError:
            from visual_selection_policy import separate_character_genders, source_character_genders
        slot_genders = separate_character_genders(operation, slots)
        observed_genders = source_character_genders(materials)
        visual_candidates = [row for row in materials.get('visual_candidates', []) if isinstance(row, dict)]
        for slot in slots:
            expected_gender = slot_genders.get(slot)
            if expected_gender not in {'male', 'female'}:
                continue
            for segment, node in zip(audio_programs[slot].get('segments', []), nodes[slot], strict=True):
                voice = node.get('voice') if isinstance(node, dict) else None
                if not isinstance(voice, dict) or voice.get('mode') != 'original':
                    continue
                source_id = str(segment.get('source_id', '')).strip()
                if observed_genders.get(source_id) != expected_gender:
                    continue
                observations = list(dict.fromkeys((str(row.get('visual_statement', '')).strip() for row in visual_candidates if str(row.get('source_id', '')).strip() == source_id and str(row.get('content_focus', '')).strip() == 'person_or_face' and str(row.get('visual_statement', '')).strip())))[:3]
                voice['speaker_identity'] = {'gender': expected_gender, 'production_character_group': f'REDACTED_445{expected_gender}REDACTED_446', 'same_presenter_assignment': True, 'group_authority': 'registered_delivery_request', 'source_id': source_id, 'source_gender_authority': 'saved_direct_visual_observation', 'source_visual_observations': observations}
    if outputs:
        write_json_batch(outputs, allowed_root=package_root / 'REDACTED_83')
    carrier_sources = original_carrier_source_ids(materials)
    visual_layout = resolve_visual_layout(operation.get('visual_layout') if isinstance(operation, dict) else None, default=DUAL_TRACK)
    narration_pictures = ((operation or {}).get('visual_contract') or {}).get('narration_pictures') is True
    for slot in slots:
        independent = independent_original_sources(materials, copies[slot])
        for segment in audio_programs[slot].get('segments', []):
            segment.pop('visual_binding', None)
            source_id = str(segment.get('source_id', '')).replace('\\', '/')
            if segment.get('mode') == 'original' and (narration_pictures or source_id in independent or (visual_layout == DUAL_TRACK and source_id.casefold() not in carrier_sources)):
                segment['visual_binding'] = 'independent_voiceover'
        projected = _with_display_visual_clock(slot, {'audio_program': audio_programs[slot], 'nodes': nodes[slot]})
        audio_programs[slot] = projected['audio_program']
        nodes[slot] = projected['nodes']
    return (content_chain, audio_programs, nodes, {'reused_slots': reused_slots, 'generated_slots': missing_slots})

def project_canonical_audio_mappings(slots: list[str], content_chain: tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]], audio_programs: dict[str, dict[str, Any]], nodes_by_slot: dict[str, list[dict[str, Any]]]) -> None:
    _materials, stories, copies = content_chain
    for slot in slots:
        if audio_programs[slot].get('editing_route') == 'music_led':
            for segment, node in zip(audio_programs[slot].get('segments', []), nodes_by_slot[slot], strict=True):
                if segment.get('mode') != 'silent' or node.get('voice', {}).get('mode') != 'silent':
                    raise StageContractError(f'{slot}REDACTED_447')
            continue
        events = {str(item.get('event_id', '')): item for item in stories[slot].get('writing_context', {}).get('event_spine', []) if isinstance(item, dict)}
        pairs = list(zip(audio_programs[slot].get('segments', []), nodes_by_slot[slot], strict=True))
        speech_pairs = [(index, segment, node) for index, (segment, node) in enumerate(pairs) if segment.get('mode') != 'location_sound']
        beats = copies[slot].get('beats', [])
        if len(speech_pairs) != len(beats):
            raise StageContractError(f'{slot}REDACTED_448')
        for (_, segment, node), beat in zip(speech_pairs, beats, strict=True):
            if segment.get('delivery_event_id') != beat.get('event_id') or segment.get('mode') != beat.get('voice_mode') or node.get('voice', {}).get('mode') != segment.get('mode'):
                raise StageContractError(f'{slot}REDACTED_449')
        for (index, segment, node), beat in zip(speech_pairs, beats, strict=True):
            node['text'] = str(beat.get('text', ''))
            node['spoken_caption_text'] = 'REDACTED_248'.join(spoken_caption_units_for_beat(beat))
            node['caption_text'] = 'REDACTED_248'.join((str(item).strip() for item in subtitle_units_for_beat(beat)))
            segment['text'] = node['text']
            if segment.get('mode') != 'original':
                continue
            source_ranges = segment.get('source_ranges')
            event = events.get(str(segment.get('delivery_event_id', '')))
            voice = node.get('voice')
            if not isinstance(source_ranges, list) or not source_ranges or (not isinstance(event, dict)) or (not isinstance(voice, dict)):
                raise StageContractError(f'{slot}REDACTED_450{index}REDACTED_451')
            segment['source_start_us'] = int(source_ranges[0]['source_start_us'])
            segment['source_end_us'] = int(source_ranges[-1]['source_end_us'])
            voice['source_start_us'] = segment['source_start_us']

def compile_visual_program(package_root: Path, slot: str, decisions: dict[str, Any], materials: dict[str, Any], audio_program: dict[str, Any], color_preset: dict[str, Any], quality_preset: dict[str, Any], visual_eligibility: list[dict[str, Any]], *, visual_layout: str=DUAL_TRACK) -> dict[str, Any]:
    visual_layout = resolve_visual_layout(visual_layout, default=DUAL_TRACK)
    raw = decisions.get('spans')
    if not isinstance(raw, list) or not raw:
        raise StageContractError(f'{slot}REDACTED_452')
    try:
        from scripts.material_result_contract import reference_image_visual_candidates, observed_visual_candidates
        from scripts.visual_framing import display_source_dimensions, composition_covers_source, fit_composition_translation
    except ImportError:
        from material_result_contract import reference_image_visual_candidates, observed_visual_candidates
        from visual_framing import display_source_dimensions, composition_covers_source, fit_composition_translation
    candidates = {str(item.get('candidate_id', '')): item for item in [*observed_visual_candidates(materials), *reference_image_visual_candidates(materials)] if isinstance(item, dict)}
    source_rows = {str(item.get('file', item.get('relative_path', ''))).replace('\\', '/'): item for item in materials.get('materials', []) if isinstance(item, dict)}
    spans: list[dict[str, Any]] = []
    audio_segments = audio_program['segments']
    for index, decision in enumerate(raw, start=1):
        if not isinstance(decision, dict):
            raise StageContractError(f'{slot}REDACTED_453{index - 1}REDACTED_454')
        candidate_id = str(decision.get('visual_candidate_id', ''))
        candidate = candidates.get(candidate_id)
        if not isinstance(candidate, dict):
            raise StageContractError(f'{slot}REDACTED_455{candidate_id}')
        support_id = str(decision.get('visual_support_id', ''))
        support = next((item for item in candidate.get('evidence_support', []) if isinstance(item, dict) and item.get('support_id') == support_id), None)
        if not isinstance(support, dict):
            raise StageContractError(f'{slot}: {candidate_id}REDACTED_456{support_id}')
        timeline_start = int(decision.get('timeline_start_us', -1))
        timeline_end = int(decision.get('timeline_end_us', -1))
        source_start = int(decision.get('source_start_us', -1))
        source_end = int(decision.get('source_end_us', -1))
        try:
            from scripts.aheng_source_cleanup import original_source_interval_from_cleanup_proxy
        except ImportError:
            from aheng_source_cleanup import original_source_interval_from_cleanup_proxy
        cleanup_original_interval = original_source_interval_from_cleanup_proxy(decision, package_root=package_root, candidate=candidate)
        if cleanup_original_interval is not None:
            source_start, source_end = cleanup_original_interval
        computed_mapping = _visible_source_time_mapping({**decision, 'source_start_us': source_start, 'source_end_us': source_end})
        canonical_lower_carrier = decision.get('canonical_lower_carrier') is True or str(decision.get('boundary_review', '')) in {'original_event_carrier', 'tts_hidden_carrier', 'voiceover_hidden_carrier', 'original_picture_gap_carrier'}
        if timeline_start < 0 or timeline_end <= timeline_start or (not canonical_lower_carrier and source_start < int(support.get('source_start_us', -1))) or (not canonical_lower_carrier and source_end > int(support.get('source_end_us', -1))) or (source_end <= source_start):
            raise StageContractError(f'{slot}: {candidate_id}REDACTED_457')
        if not canonical_lower_carrier:
            for anchor in audio_program.get('semantic_time_anchors', []):
                source_window = anchor.get('source_window')
                if not source_window or max(timeline_start, anchor['timeline_start_us']) >= min(timeline_end, anchor['timeline_end_us']):
                    continue
                if candidate_id != source_window['candidate_id'] or candidate['source_id'] != source_window['source_id'] or source_start < source_window['source_start_us'] or (source_end > source_window['source_end_us']):
                    raise StageContractError(f"{slot}: {candidate_id}REDACTED_458{anchor['anchor_id']}")
        playback_rate = float(computed_mapping['playback_rate'])
        relationship = _visual_audio_relationship(decision, audio_program)
        intersects = relationship['audio_segment_ids']
        contact_review_required = requires_storefront_contact_review(candidate)
        privacy = candidate.get('privacy_review', {}) if contact_review_required else {'review_method': 'sampled_frame_model_review', 'reviewed_full_interval': False, 'contact_result': 'clear', 'regions': []}
        proposed_purpose = str(decision.get('visual_purpose', '')).strip()
        purpose_to_role = {'speaker': 'speaker_anchor', 'speaker_anchor': 'speaker_anchor', 'fact_proof': 'proof', 'proof': 'proof', 'establishing': 'establishing', 'reaction': 'reaction'}
        role = purpose_to_role.get(proposed_purpose)
        if role is None:
            raise StageContractError(f'{slot}: {candidate_id}REDACTED_459')
        candidate_roles = set(candidate.get('allowed_roles', []))
        if role == 'establishing' and 'aroll' not in candidate_roles and ('proof' in candidate_roles):
            proposed_purpose = 'fact_proof'
            role = 'proof'
        if role == 'proof' and 'proof' not in candidate_roles and ('aroll' in candidate_roles):
            proposed_purpose = 'establishing'
            role = 'aroll'
        intersecting_modes = {str(segment.get('mode', '')) for segment in audio_segments if str(segment.get('audio_segment_id', '')) in intersects}
        character_bindings = {(str(row.get('event_id', '')), str(option.get('visual_candidate_id', '')), str(option.get('visual_support_id', ''))) for row in visual_eligibility if isinstance(row, dict) for option in row.get('options', []) if isinstance(option, dict) and option.get('character_speaker_carrier') is True}
        character_speaker_carrier = role == 'speaker_anchor' and str(decision.get('boundary_review', '')) == 'direct_semantic_candidate_projection' and bool(intersecting_modes) and (intersecting_modes <= {'tts'}) and bool(candidate_roles.intersection({'speaker_base', 'aroll'})) and bool(relationship['delivery_event_ids']) and all(((event_id, candidate_id, support_id) in character_bindings for event_id in relationship['delivery_event_ids']))
        if role == 'speaker_anchor':
            allowed_role = 'speaker_base' if 'original' in intersecting_modes or character_speaker_carrier else 'aroll'
        elif role == 'proof':
            allowed_role = 'proof'
        else:
            allowed_role = 'aroll'
        if allowed_role not in candidate_roles and (not (role == 'speaker_anchor' and (canonical_lower_carrier or (character_speaker_carrier and 'aroll' in candidate_roles)))):
            raise StageContractError(f"{slot}: {candidate_id}REDACTED_460{role}REDACTED_461{allowed_role}REDACTED_462{sorted(candidate_roles)}REDACTED_463{decision.get('boundary_review')!r}REDACTED_464{canonical_lower_carrier}REDACTED_465{sorted(intersecting_modes)}")
        privacy_regions = privacy.get('regions', []) if isinstance(privacy.get('regions'), list) else []
        overlapping_privacy_regions = [copy.deepcopy(region) for region in privacy_regions if isinstance(region, dict) and source_end > int(region.get('start_us', 0)) and (source_start < int(region.get('end_us', 10 ** 18)))]
        privacy_risk_overlaps = privacy.get('contact_result') == 'mosaic_required' and (not privacy_regions or bool(overlapping_privacy_regions))
        framing_mode = str(decision.get('framing_mode', 'smart_portrait_reframe')).strip()
        if framing_mode != 'smart_portrait_reframe':
            raise StageContractError(f'{slot}: {candidate_id}REDACTED_466')
        source_dimensions = display_source_dimensions(_source_path(package_root, str(candidate.get('source_id', ''))), candidate.get('source_dimensions') or {'width': int(source_rows.get(str(candidate.get('source_id', '')), {}).get('width', 0)), 'height': int(source_rows.get(str(candidate.get('source_id', '')), {}).get('height', 0))})
        if not canonical_lower_carrier and isinstance(decision.get('composition'), dict):
            decision = copy.deepcopy(decision)
            fitted = fit_composition_translation(decision['composition'], source_dimensions)
            decision['composition'] = fitted
            decision.setdefault('clip_settings', {}).update(scale_x=fitted['scale'], scale_y=fitted['scale'], transform_x=fitted['transform_x'], transform_y=fitted['transform_y'])
        span = {'visual_span_id': (decision.get('visual_span_id').strip() if isinstance(decision.get('visual_span_id'), str) else '') or f'{slot}REDACTED_467{index:02d}', 'timeline_start_us': timeline_start, 'timeline_end_us': timeline_end, 'role': role, 'visual_purpose': proposed_purpose, 'visual_candidate_id': candidate_id, 'visual_support_id': support_id, 'shot_family_id': candidate.get('shot_family_id'), 'source_path': str(_source_path(package_root, str(candidate.get('source_id', '')))), 'source_start_us': source_start, 'source_end_us': source_end, 'source_dimensions': source_dimensions, 'source_timeline_mapping': copy.deepcopy(computed_mapping), 'supports_audio_segment_ids': intersects, 'supports_delivery_event_ids': relationship['delivery_event_ids'], 'playback_rate': playback_rate, **({'playback_rate_adjustment': copy.deepcopy(decision['playback_rate_adjustment'])} if isinstance(decision.get('playback_rate_adjustment'), dict) else {}), 'audio_policy': 'mute', 'volume': 0.0, 'proof_tags': candidate.get('proof_tags', []), 'semantic_unit': decision.get('semantic_unit') or candidate.get('visual_statement'), 'multi_dish_fast_cut': decision.get('multi_dish_fast_cut') is True, 'REDACTED_64': decision.get('REDACTED_64') is True and decision.get('multi_dish_fast_cut') is True and (timeline_end - timeline_start <= 1000000) and (timeline_end - timeline_start > picture_display_capacity_us(source_end - source_start)), 'visible_evidence': support.get('visible_evidence'), 'selection_reason': decision.get('selection_reason'), 'boundary_review': decision.get('boundary_review'), 'canonical_lower_carrier': canonical_lower_carrier, 'character_speaker_carrier': character_speaker_carrier, 'playback_instance_id': str(decision.get('playback_instance_id', '')), 'clip_settings': copy.deepcopy(decision.get('clip_settings', {})), 'framing': {'mode': framing_mode, 'full_subject_reviewed': False, 'review_method': 'sampled_frame_model_review', 'decision_reason': decision.get('framing_reason', 'REDACTED_468'), 'subject': candidate.get('visual_statement'), **({'subject': decision['composition']['subject'], 'face_policy': decision['composition']['face_policy'], **food_framing_receipt(candidate, decision['composition'])} if isinstance(decision.get('composition'), dict) else {})}, 'text_safety': {'review_method': privacy.get('review_method', 'sampled_frame_model_review'), 'reviewed_full_interval': privacy.get('reviewed_full_interval', False), 'final_mp4_privacy_qa_required': contact_review_required, 'contact_result': _project_contact_result(str(privacy.get('contact_result', '')), privacy_risk_overlaps), 'regions': overlapping_privacy_regions}, 'color_grade': copy.deepcopy(color_preset), 'quality_enhancement': copy.deepcopy(quality_preset), 'coverage_mode': 'full_frame'}
        if not canonical_lower_carrier and isinstance(decision.get('composition'), dict) and (not composition_covers_source(decision['composition'], span['source_dimensions'])):
            raise StageContractError(f"{slot}: {span['visual_span_id']}REDACTED_469")
        identity_anchor = observed_store_identity_anchor(candidate)
        if identity_anchor is not None:
            span['identity_anchor'] = identity_anchor
        if role == 'speaker_anchor':
            span['continuity_group_id'] = f'{slot}:{candidate_id}:{support_id}REDACTED_470'
        span['path'] = span['source_path']
        spans.append(span)
    upper_ranges = sorted(((int(span['timeline_start_us']), int(span['timeline_end_us'])) for span in spans if span.get('role') != 'speaker_anchor'))
    for span in spans:
        if span.get('role') != 'speaker_anchor':
            continue
        start = int(span['timeline_start_us'])
        end = int(span['timeline_end_us'])
        cursor = start
        for cover_start, cover_end in upper_ranges:
            if cover_end <= cursor:
                continue
            if cover_start > cursor:
                break
            cursor = max(cursor, cover_end)
            if cursor >= end:
                span['carrier_only'] = True
                break
    hidden_carrier_kinds = {'tts_hidden_carrier', 'voiceover_hidden_carrier', 'original_picture_gap_carrier'}
    for span in spans:
        if _decision_matches_visual_eligibility(span, audio_program, visual_eligibility):
            if span.get('role') == 'speaker_anchor' and span.get('canonical_lower_carrier') is True and (span.get('boundary_review') == 'tts_hidden_carrier') and (span.get('carrier_only') is not True):
                span['visible_tts_carrier_binding'] = {'contract_version': 1, 'audio_segment_ids': copy.deepcopy(span.get('supports_audio_segment_ids', [])), 'delivery_event_ids': copy.deepcopy(span.get('supports_delivery_event_ids', []))}
            continue
        if span.get('role') == 'speaker_anchor' and span.get('carrier_only') is True and (str(span.get('boundary_review', '')) in hidden_carrier_kinds):
            continue
        raise StageContractError(f"{slot}: {span.get('visual_candidate_id')}/{span.get('visual_support_id')}REDACTED_471")
    program = {'schema_version': 1, 'program_type': 'visual_program', 'visual_layout': visual_layout, 'program_profile': audio_program['program_profile'], 'duration_us': audio_program['duration_us'], 'spans': spans, 'privacy_effects': compile_native_privacy_effects(spans, visual_layout=visual_layout)}
    visible_program_evidence_selections(materials, program)
    return program

def _subtract_timeline_ranges(base: tuple[int, int], covers: list[tuple[int, int]]) -> list[tuple[int, int]]:
    remaining = [base]
    for cover_start, cover_end in sorted(covers):
        next_remaining: list[tuple[int, int]] = []
        for start, end in remaining:
            if cover_end <= start or cover_start >= end:
                next_remaining.append((start, end))
                continue
            if cover_start > start:
                next_remaining.append((start, min(end, cover_start)))
            if cover_end < end:
                next_remaining.append((max(start, cover_end), end))
        remaining = next_remaining
    return [(start, end) for start, end in remaining if end > start]

def compile_native_privacy_effects(spans: Any, *, visual_layout: str) -> list[dict[str, Any]]:
    if not isinstance(spans, list):
        return []
    layout = resolve_visual_layout(visual_layout, default=DUAL_TRACK)
    upper_ranges = [(int(item['timeline_start_us']), int(item['timeline_end_us'])) for item in spans if isinstance(item, dict) and item.get('role') != 'speaker_anchor'] if layout == DUAL_TRACK else []
    effects: list[dict[str, Any]] = []
    for span in spans:
        if not isinstance(span, dict):
            continue
        safety = span.get('text_safety')
        if not isinstance(safety, dict) or safety.get('contact_result') != 'native_editable_mosaic':
            continue
        span_start = int(span['timeline_start_us'])
        span_end = int(span['timeline_end_us'])
        source_start = int(span['source_start_us'])
        source_end = int(span['source_end_us'])
        rate = float(span.get('playback_rate', 1.0))
        visible_ranges = _subtract_timeline_ranges((span_start, span_end), upper_ranges) if layout == DUAL_TRACK and span.get('role') == 'speaker_anchor' else [(span_start, span_end)]
        for region_index, raw_region in enumerate(safety.get('regions', [])):
            if not isinstance(raw_region, dict):
                continue
            region_source_start = max(source_start, int(raw_region.get('start_us', source_start)))
            region_source_end = min(source_end, int(raw_region.get('end_us', source_end)))
            if region_source_end <= region_source_start:
                continue
            region_timeline_start = span_start + round((region_source_start - source_start) / rate)
            region_timeline_end = span_start + round((region_source_end - source_start) / rate)
            for visible_start, visible_end in visible_ranges:
                timeline_start = max(visible_start, region_timeline_start)
                timeline_end = min(visible_end, region_timeline_end)
                if timeline_end <= timeline_start:
                    continue
                projected_source_start = source_start + round((timeline_start - span_start) * rate)
                projected_source_end = min(source_end, source_start + round((timeline_end - span_start) * rate))
                span_token = re.sub('REDACTED_472', '-', str(span.get('visual_span_id', 'span'))).strip('-')[:48] or 'span'
                identity = f'{span_token}-{region_index}-{timeline_start}-{timeline_end}'
                region = {key: copy.deepcopy(raw_region[key]) for key in ('label', 'x', 'y', 'width', 'height') if key in raw_region}
                effects.append({'privacy_effect_id': f'REDACTED_473{identity}', 'native_effect_name': 'REDACTED_474', 'visual_span_id': str(span.get('visual_span_id', '')), 'visual_candidate_id': str(span.get('visual_candidate_id', '')), 'visual_support_id': str(span.get('visual_support_id', '')), 'target_role': str(span.get('role', '')), 'source_path': str(span.get('source_path', span.get('path', ''))), 'source_start_us': projected_source_start, 'source_end_us': projected_source_end, 'timeline_start_us': timeline_start, 'timeline_end_us': timeline_end, 'region': region, 'strength': NATIVE_PRIVACY_MOSAIC_STRENGTH, 'source_dimensions': copy.deepcopy(span.get('source_dimensions', {})), 'framing': copy.deepcopy(span.get('framing', {})), 'clip_settings': copy.deepcopy(span.get('clip_settings', {}))})
    return effects

def validate_visible_decisions(slots: list[str], decisions: dict[str, Any], audio_programs: dict[str, dict[str, Any]]) -> None:
    for slot in slots:
        spans = decisions.get(slot, {}).get('spans')
        if not isinstance(spans, list) or not spans:
            raise StageContractError(f'{slot}REDACTED_475')
        cursor = 0
        for index, span in enumerate(sorted(spans, key=lambda item: int(item.get('timeline_start_us', -1)))):
            start = int(span.get('timeline_start_us', -1))
            end = int(span.get('timeline_end_us', -1))
            if start != cursor or end <= start:
                raise StageContractError(f'{slot}REDACTED_476{index}]={start}-{end}REDACTED_477{cursor}REDACTED_478')
            cursor = end
        duration = int(audio_programs[slot]['duration_us'])
        if cursor != duration:
            raise StageContractError(f'{slot}REDACTED_479{cursor}REDACTED_480{duration}')

def _canonical_lower_track_decisions(slots: list[str], visual_options: dict[str, dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for slot in slots:
        rows = visual_options[slot].get('canonical_lower_track')
        if not isinstance(rows, list) or (not rows and visual_options[slot].get('visual_layout') != SINGLE_TRACK):
            raise StageContractError(f'{slot}REDACTED_481')
        result[slot] = []
        for row in rows:
            if not isinstance(row, dict):
                raise StageContractError(f'{slot}REDACTED_482')
            row_start, row_end = (int(row['timeline_start_us']), int(row['timeline_end_us']))
            ordered_cuts = [row_start, row_end]
            base_playback_id = str(row.get('playback_instance_id') or row.get('lower_track_id', ''))
            for part_index, (part_start, part_end) in enumerate(zip(ordered_cuts, ordered_cuts[1:]), start=1):
                source_start = int(row['source_start_us']) + round((part_start - row_start) * (int(row['source_end_us']) - int(row['source_start_us'])) / (row_end - row_start))
                source_end = int(row['source_start_us']) + round((part_end - row_start) * (int(row['source_end_us']) - int(row['source_start_us'])) / (row_end - row_start))
                result[slot].append({'visual_span_id': f"{row['lower_track_id']}REDACTED_483{part_index:02d}", 'timeline_start_us': part_start, 'timeline_end_us': part_end, 'visual_purpose': 'speaker', 'visual_candidate_id': str(row['visual_candidate_id']), 'visual_support_id': str(row['visual_support_id']), 'source_start_us': source_start, 'source_end_us': source_end, 'playback_rate': (source_end - source_start) / (part_end - part_start), 'semantic_unit': ','.join((str(value) for value in row.get('audio_event_ids', []))), 'selection_reason': 'REDACTED_484', 'framing_mode': 'smart_portrait_reframe', 'framing_reason': 'REDACTED_485', 'boundary_review': str(row.get('carrier_kind', 'canonical_lower_track')), 'playback_instance_id': base_playback_id, 'clip_settings': copy.deepcopy(row.get('clip_settings', {}))})
    return result

def _merge_canonical_original_aroll(slots: list[str], model_decisions: dict[str, Any], canonical: dict[str, list[dict[str, Any]]], audio_programs: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for slot in slots:
        raw_spans = model_decisions[slot].get('spans')
        if not isinstance(raw_spans, list):
            raise StageContractError(f'{slot}REDACTED_452')
        compiled_original = [span for span in canonical[slot] if str(span.get('semantic_unit', '')).strip()]
        retained_visible: list[dict[str, Any]] = []
        for span in raw_spans:
            if not isinstance(span, dict):
                continue
            purpose = str(span.get('visual_purpose', '')).strip()
            start = int(span.get('timeline_start_us', -1))
            end = int(span.get('timeline_end_us', -1))
            intersecting_audio = [segment for segment in audio_programs[slot].get('segments', []) if start < int(segment.get('timeline_end_us', -1)) and end > int(segment.get('timeline_start_us', -1))]
            matching = [carrier for carrier in compiled_original if start < int(carrier['timeline_end_us']) and end > int(carrier['timeline_start_us']) and (carrier.get('visual_candidate_id') == span.get('visual_candidate_id')) and (carrier.get('visual_support_id') == span.get('visual_support_id'))]
            if matching and purpose in {'speaker', 'speaker_anchor'}:
                continue
            if intersecting_audio and all((segment.get('mode') == 'original' and segment.get('visual_binding') != 'independent_voiceover' for segment in intersecting_audio)):
                if purpose in {'speaker', 'speaker_anchor'}:
                    raise StageContractError(f'{slot}REDACTED_486')
            retained_visible.append(span)
        spans = [*canonical[slot], *retained_visible]
        spans.sort(key=lambda item: (int(item.get('timeline_start_us', 0)), 0 if str(item.get('visual_purpose', '')) in {'speaker', 'speaker_anchor'} else 1, int(item.get('timeline_end_us', 0))))
        merged[slot] = {'spans': spans}
    return merged

def _compile_cover_packaging(package_root, slot, materials, config, cover_contract):
    omission = requested_cover_omission(package_root, slot)
    if omission is not None:
        return omission
    cover_info = cover_contract['formal_covers'].get(slot)
    if not isinstance(cover_info, dict):
        raise StageContractError(f'{slot}REDACTED_487')
    receipt = read_json(Path(str(cover_info['REDACTED_488'])))
    if receipt.get('cover_mode') in {'eyewear_product_v1', 'observed_subject_v1'}:
        try:
            from scripts.aheng_product_cover import packaging
        except ImportError:
            from aheng_product_cover import packaging
        return packaging(package_root, slot, receipt)
    if receipt.get('tool') == 'user_selected_image':
        try:
            from scripts.aheng_cover import selected_cover_packaging
        except ImportError:
            from aheng_cover import selected_cover_packaging
        return selected_cover_packaging(package_root, slot, receipt=receipt)
    text = receipt['template_text']
    candidate_by_id = {str(item.get('candidate_id', '')): item for item in materials.get('visual_candidates', []) if isinstance(item, dict)}
    try:
        from scripts.aheng_cover import resolve_cover_source_candidates, CoverError
    except ImportError:
        from aheng_cover import resolve_cover_source_candidates, CoverError
    try:
        cover_sources = resolve_cover_source_candidates(package_root, receipt, materials)
    except CoverError as exc:
        raise StageContractError(f'{slot}: {exc}') from exc
    person_candidate = candidate_by_id.get(str(cover_sources.get('person', '')))
    store_candidate = candidate_by_id.get(str(cover_sources.get('store_identity', '')))
    food_mode = str(cover_sources.get('food_mode', '')).strip()
    food_candidates = [candidate_by_id.get(str(candidate_id)) for candidate_id in cover_sources.get('food', [])]
    cover_identity = receipt.get('source_frames', {})
    if not isinstance(cover_identity, dict):
        cover_identity = {}

    def cover_source(candidate: dict[str, Any], role: str) -> dict[str, Any]:
        recorded = cover_identity.get(role, {})
        if not isinstance(recorded, dict):
            recorded = {}
        return {'visual_candidate_id': candidate['candidate_id'], 'source_media_path': str(_source_path(package_root, str(candidate.get('source_id', '')))), 'source_start_us': int(candidate.get('source_start_us', 0)), 'source_end_us': int(candidate.get('source_end_us', 0)), 'frame_at_us': int(recorded.get('frame_at_us', (int(candidate.get('source_start_us', 0)) + int(candidate.get('source_end_us', 0))) // 2))}
    person_source = {'source_image': copy.deepcopy(cover_sources['person_reference'])} if 'person_reference' in cover_sources else cover_source(person_candidate, 'person')
    store_source = cover_source(store_candidate, 'store_identity')
    food_sources = [cover_source(item, f'food_{index}') for index, item in enumerate(food_candidates, start=1) if isinstance(item, dict)]
    return {'canvas': {'orientation': 'portrait', 'width_ratio': 3, 'height_ratio': 4}, 'generator': config['cover_generator'], 'identity': {**person_source, 'subject_role': 'designated_person_reference' if 'person_reference' in cover_sources else 'current_package_person', 'subject_count': 1, 'composition_role': 'single_real_person', 'selection_reason': 'REDACTED_489'}, 'food': {'mode': food_mode, 'sources': food_sources, 'visual_priority': 'product_first', 'selection_reason': 'REDACTED_490'}, 'storefront': {**store_source, 'selection_reason': 'REDACTED_491'}, 'output_path': cover_info['output_path'], 'selection_reason': 'REDACTED_492', 'brand_label': text['store_label'], 'headline': text['value_kicker'], 'subtitle': text['main_headline'], 'layout_reference': cover_contract['cover_contract_data']['layout_reference'], 'series_template': cover_contract['cover_contract_data']['series_template'], 'series_contract': cover_contract['cover_contract_data']['series_contract'], 'template_text': text, 'generation_scope': cover_contract['cover_contract_data']['generation_scope']}

def _preserve_packaging_for_local_visual_revision(package_root: Path, slot: str, operation_id: str, resources: dict[str, Any]) -> bool:
    revision = resources.get('visual_revisions', {}).get(slot)
    return bool(isinstance(revision, dict) and (not revision.get('full_visual_reedit')) and (not _native_packaging_rejection(package_root, slot, operation_id)))

def bound_execution_goals(package_root, stories, operation_id):
    goals = {slot: copy.deepcopy(story.get('creative_goal')) for slot, story in stories.items()}
    if all(goals.values()):
        return goals
    path = Path(package_root) / 'REDACTED_218'
    if path.is_file():
        semantic = read_json(path)
        if semantic.get('operation_id') == operation_id:
            contexts = semantic.get('semantic_request', {}).get('creator_editing_models_by_slot', {})
            for slot in goals:
                if not goals[slot]:
                    goals[slot] = copy.deepcopy((contexts.get(slot) or {}).get('creative_goal'))
    return goals

def _discarded_speech_spans(package_root, materials, spans):
    discarded = {(package_root / m['file']).resolve() for m in materials.get('materials', []) if m.get('file') and str(m.get('source_audio_disposition', '')).startswith('discard_')}
    if not discarded:
        return set()
    index = package_root / 'REDACTED_493'
    indexed = read_json(index).get('materials', []) if index.is_file() else []
    ranges = {(package_root / row['relative_path']).resolve(): (row.get('speech_activity_review') or {}).get('REDACTED_494') for row in indexed if row.get('relative_path')}
    blocked = set()
    for span in spans:
        source = Path(span.get('source_path') or span.get('path', ''))
        source = (package_root / source).resolve()
        if source not in discarded:
            continue
        windows = ranges.get(source)
        if not windows or any((round(w['source_start'] * 1000000) < span['source_end_us'] and round(w['source_end'] * 1000000) > span['source_start_us'] for w in windows)):
            blocked.add(span['visual_span_id'])
    return blocked

def _compile_decision_bundle(package_root: Path, package_name: str, slots: list[str], template: dict[str, Any], decisions: dict[str, Any], *, content_chain: tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]], audio_programs: dict[str, dict[str, Any]], nodes_by_slot: dict[str, list[dict[str, Any]]], resources: dict[str, Any], selected_visual_programs: dict[str, dict[str, Any]] | None=None, packaging_timeout_seconds: int=600) -> dict[str, Any]:
    if set(decisions) != set(slots):
        raise StageContractError(f'REDACTED_495{slots}')
    materials, stories, copies = content_chain
    config = resources['production_config']
    visual_layout = resolve_visual_layout(template.get('authoring_request', {}).get('visual_layout'), default=DUAL_TRACK)
    cover_contract = resources['execution_resources']
    visual_programs = {slot: copy.deepcopy((selected_visual_programs or {}).get(slot)) for slot in slots}
    for slot in slots:
        if not isinstance(visual_programs[slot], dict):
            visual_programs[slot] = compile_visual_program(package_root, slot, decisions[slot], materials, audio_programs[slot], config['color_preset'], config['quality_preset'], resources['visual_eligibility'].get(slot, []), visual_layout=visual_layout)
        if stories[slot].get('editing_route') == 'music_led':
            from scripts.aheng_action_retime import apply_story_actions
            visual_programs[slot] = apply_story_actions(visual_programs[slot], stories[slot], materials, audio_programs[slot])
            beats_by_id = {beat['delivery_event_id']: beat for beat in stories[slot]['delivery_story']['beats']}
            blocked_audio = _discarded_speech_spans(package_root, materials, visual_programs[slot]['spans'])
            for span in visual_programs[slot]['spans']:
                authored = [beats_by_id[event] for event in span.get('supports_delivery_event_ids', []) if event in beats_by_id]
                if len(authored) == 1:
                    beat = authored[0]
                    if beat.get('creative_treatment'):
                        span['creative_treatment'] = copy.deepcopy(beat['creative_treatment'])
                    if span['visual_span_id'] in blocked_audio:
                        span['audio_policy'], span['volume'] = ('mute', 0.0)
                    elif beat.get('source_audio') == 'visible_ambience' and (not span.get('freeze_frame')):
                        span['audio_policy'] = 'visible_ambience'
                        span['volume'] = float(beat['source_volume'])
    try:
        from scripts.reference_color import prepare_color_programs
    except ImportError:
        from reference_color import prepare_color_programs
    color_request = template.get('authoring_request', {})
    operation = current_operation_for_package(package_root)
    repair_baselines = {slot: local_visual_repair_baseline(package_root, slot, stories[slot], operation['operation_id']) for slot in slots}
    for slot, baseline in repair_baselines.items():
        retain_local_framing_inputs(baseline, visual_programs[slot])
    color_span_ids = None
    if not color_request.get('color_revision_instruction'):
        retained_color_ids = {slot: retain_local_color_inputs(baseline, visual_programs[slot]) for slot, baseline in repair_baselines.items()}
        for slot, program in visual_programs.items():
            retained_color_ids[slot] = list(dict.fromkeys([*retained_color_ids.get(slot, []), *retain_packaging_color_inputs(package_root, slot, operation, program)]))
        if any(retained_color_ids.values()):
            color_span_ids = {slot: [span['visual_span_id'] for span in program['spans'] if span['visual_span_id'] not in retained_color_ids.get(slot, [])] for slot, program in visual_programs.items()}
    color_identity = color_request.get('color_revision_identity')
    if color_request.get('color_revision_instruction'):
        from scripts.aheng_visual_revision import revision_color_span_ids
        from scripts.aheng_framing_revision import plan_digest
        revisions = resources.get('visual_revisions', {})
        if revisions:
            color_span_ids = {slot: revision_color_span_ids(program, revisions[slot]) if slot in revisions else [row['visual_span_id'] for row in program['spans']] for slot, program in visual_programs.items()}
            color_identity = {'request': color_identity, 'baselines': {slot: plan_digest(revision['prior_program']) for slot, revision in revisions.items()}}
    prepare_color_programs(package_root, visual_programs, materials, color_request.get('color_policy'), revision_instruction=color_request.get('color_revision_instruction', ''), revision_span_ids=color_span_ids, revision_identity=color_identity, creative_goals=bound_execution_goals(package_root, {slot: stories[slot] for slot in slots}, operation['operation_id']))
    try:
        from scripts.aheng_product_cover import uses_subject_cover
        from scripts.aheng_outro import non_food_outro_decision
    except ImportError:
        from aheng_product_cover import uses_subject_cover
        from aheng_outro import non_food_outro_decision
    omit_restaurant_outro = uses_subject_cover(package_root)
    artifacts: dict[str, Any] = {}
    used_bgm_ids: list[str] = []
    reserved_music_ids = {str(story.get('music_clock', {}).get('bgm_id')) for story in stories.values() if story.get('editing_route') == 'music_led' and story.get('music_clock', {}).get('bgm_id')}
    for slot in slots:
        audio_program = audio_programs[slot]
        if audio_program.get('editing_route') == 'music_led' and operation.get('editing_routes_by_slot', {}).get(slot) != 'music_led':
            raise StageContractError(f'{slot}REDACTED_496')
        editing_learning = None
        if audio_program.get('editing_route') == 'music_led':
            editing_learning = stories[slot].get('editing_learning')
        nodes = nodes_by_slot[slot]
        visual_program = visual_programs[slot]
        fixed_track = stories[slot].get('music_clock', {}).get('bgm_id') if audio_program.get('editing_route') == 'music_led' else None
        excluded_slot_bgm_ids = list(dict.fromkeys([*(track for track in used_bgm_ids if track != fixed_track), *(sorted(reserved_music_ids) if audio_program.get('editing_route') != 'music_led' else [])]))
        if _preserve_packaging_for_local_visual_revision(package_root, slot, str(operation.get('operation_id', '')), resources):
            editing_model_decision = None
        else:
            editing_model_decision = apply_creator_editing_model(package_root, slot, stories[slot], copies[slot], nodes, audio_program, visual_program, excluded_bgm_ids=excluded_slot_bgm_ids, repair_baseline=repair_baselines[slot], timeout_seconds=packaging_timeout_seconds)
        if editing_model_decision is not None:
            nodes = editing_model_decision['nodes']
            rhythm_plan = editing_model_decision.get('rhythm_plan')
            if rhythm_plan is not None:
                try:
                    from scripts.aheng_bgm_database import align_visual_program_to_rhythm
                except ImportError:
                    from aheng_bgm_database import align_visual_program_to_rhythm
                visual_program = align_visual_program_to_rhythm(visual_program, audio_program, rhythm_plan)
            refresh_visual_editing_bindings(nodes, audio_program, visual_program)
            visual_programs[slot] = visual_program
        delivery_story = stories[slot].get('delivery_story')
        reference_sample_id = str(copies[slot].get('reference_sample_id') or stories[slot].get('reference_sample_id') or (delivery_story.get('reference_sample_id', '') if isinstance(delivery_story, dict) else '')).strip()
        selected_bgm = select_food_bgm(config, stories[slot], nodes, reference_sample_id=reference_sample_id, excluded_ids=excluded_slot_bgm_ids, stable_key=f'{package_root.resolve()}REDACTED_248{slot}')
        if editing_model_decision is not None:
            model_bgm_id = str(editing_model_decision['bgm_id'])
            model_bgm = config.get('food_bgm_catalog', {}).get(model_bgm_id)
            if model_bgm_id and (not isinstance(model_bgm, dict)):
                raise StageContractError(f'REDACTED_497{model_bgm_id}')
            selected_bgm = {'bgm_id': model_bgm_id, 'name': (model_bgm or {}).get('name', 'REDACTED_498'), 'path': (model_bgm or {}).get('path', ''), 'material_id': (model_bgm or {}).get('material_id', f'REDACTED_368{model_bgm_id}'), 'matched_terms': [], 'selection_source': 'creator_editing_model', 'bgm_database_id': editing_model_decision.get('bgm_database_id')}
        explicit_cues = resolve_explicit_editing_cues(config, nodes)
        if explicit_cues['bgm_hints'] and selected_bgm['bgm_id'] and ((editing_model_decision or {}).get('rhythm_plan') is None):
            selected_bgm = {**explicit_cues['bgm_hints'][-1], 'selection_source': 'REDACTED_499'}
        used_bgm_ids.append(str(selected_bgm['bgm_id']))
        cover_packaging = requested_cover_omission(package_root, slot) or {'mode': 'standalone_asset'}
        project_name, execution_revision = _next_jianying_project_identity(package_name, slot, str(config['jianying_drafts_root']))
        caption_profile = (editing_model_decision or {}).get('caption_profile') or {}
        caption_spec = {'mode': 'plain' if caption_profile else (editing_model_decision or {}).get('ordinary_captions', {}).get('mode', 'plain'), 'max_chars': int((editing_model_decision or {}).get('ordinary_captions', {}).get('max_chars', 11)), 'preserve_punctuation': True, 'style_id': config['caption_style_id'], 'resource_root': str(WORKSPACE_ROOT / 'assets' / 'jianying' / 'caption_resources'), 'style': {'size': 9.6 if caption_profile else 10.8, 'bold': False if caption_profile else True, 'align': 1}, 'clip_settings': {'scale_x': 1.0 if caption_profile else 1.1, 'scale_y': 1.0 if caption_profile else 1.1, 'transform_y': -0.16}}
        if caption_profile:
            caption_spec['font'] = str(caption_profile['font'])
            caption_spec['language_layout'] = str(caption_profile['layout'])
        if not caption_profile or (editing_model_decision or {}).get('ordinary_captions', {}).get('native_style_id') or (editing_model_decision or {}).get('ordinary_captions', {}).get('phrase_bindings'):
            caption_spec = apply_native_ordinary_caption_style(caption_spec, (editing_model_decision or {}).get('ordinary_captions', {}))
        bilingual_serif_titles = [{'node': index, 'offset_us': 0, 'duration_us': min(1800000, int(node.get('voice', {}).get('duration_us', 1800000))), 'zh': str(node['bilingual_serif_title']['zh']), 'en': str(node['bilingual_serif_title']['en']), 'font': str(caption_profile.get('font', 'REDACTED_500'))} for index, node in enumerate(nodes) if isinstance(node.get('bilingual_serif_title'), dict)]
        plan = {'schema_version': 10, 'execution_compile_contract_version': EXECUTION_COMPILE_CONTRACT_VERSION, 'package': {'name': package_name, 'root': str(package_root), 'slot': slot}, 'output_scope': {'requested_slots': list(slots), 'current_slot': slot, 'existing_result_slots': list(template.get('output_scope', {}).get('existing_result_slots', []))}, 'project': {'name': project_name, 'execution_revision': execution_revision, 'drafts_root': config['jianying_drafts_root'], 'width': 1080, 'height': 1920, 'conversion_mode': stories[slot].get('conversion_mode'), 'duration_requirement': copy.deepcopy(stories[slot].get('duration_requirement', {'kind': 'none'})), 'no_narration': audio_program.get('editing_route') == 'music_led', 'one_take_original_only': stories[slot].get('conversion_mode') == 'one_take_quick', 'preserve_prepared_take_continuity': False, 'visual_layout': visual_layout}, 'rhythm': copy.deepcopy(({**stories[slot]['music_clock'], 'min_gap_us': 0, 'timing_source': 'authored_visual_action_and_measured_music'} if stories[slot].get('creative_goal') and stories[slot].get('music_clock') else None) or (editing_model_decision or {}).get('rhythm_plan') or {'bpm': 120, 'beat_offset_us': 0, 'subdivision': 4, 'min_gap_us': 0}), 'captions': caption_spec, 'nodes': nodes, 'mix': {'voice_first': True, 'primary_voice_policy': 'one_at_a_time', 'proof_audio_policy': 'muted'}, 'packaging': {'cover': cover_packaging, **({'editing_learning': copy.deepcopy(editing_learning)} if editing_learning is not None else {}), 'bgm': [{'path': selected_bgm['path'], 'start_us': 0, 'source_start_us': int(stories[slot].get('music_clock', {}).get('music_source_start_us', 0)), 'gain_db': BGM_GAIN_DB, 'volume': BGM_VOLUME, 'fade': {'in': '0.25s', 'out': '0.65s'}, 'selection': selected_bgm}] if selected_bgm['bgm_id'] else [], **({'bgm_omission': {'source': 'authored_visual_clock', 'bgm_id': ''}} if not selected_bgm['bgm_id'] else {}), 'sfx': [*explicit_cues['sfx'], *(editing_model_decision or {}).get('take_audio_items', [])], 'effects': explicit_cues['effects'], **({'voice_treatments': voice_treatments} if (voice_treatments := [{**item, 'node': index} for index, node in enumerate(nodes) for item in node.get('editing_voice_treatments', [])]) else {}), 'transitions': explicit_cues['transitions'], 'stickers': explicit_cues['stickers'], 'learned_material_references': explicit_cues['references'], 'material_catalog': {'catalog_id': 'aheng_editing_materials_v1', 'path': config['learned_material_catalog']}, 'native_templates': {'donor_draft': config['native_template_donor'], 'items': explicit_cues['effect_captions']}, 'REDACTED_501': explicit_cues['REDACTED_314'], 'bilingual_serif_titles': bilingual_serif_titles, **({'REDACTED_92': {'expression_timing_policy': editing_model_decision.get('expression_timing_policy', ''), 'editing_model_id': editing_model_decision['editing_model_id'], 'editing_family': editing_model_decision.get('editing_family'), 'creator_id': editing_model_decision['creator_id'], 'training_sample_ids': copy.deepcopy(editing_model_decision['training_sample_ids']), 'reference_sample_id': editing_model_decision.get('reference_sample_id'), 'editing_reference_sample_id': editing_model_decision.get('editing_reference_sample_id'), 'creative_goal': copy.deepcopy(editing_model_decision.get('creative_goal')), **{key: copy.deepcopy(editing_model_decision[key]) for key in ('same_take_sounds', 'excluded_take_sounds') if key in editing_model_decision}, 'reference_binding_method': editing_model_decision.get('reference_binding_method'), 'decisions': copy.deepcopy(editing_model_decision['decisions']), **({'expression_resource_requests': copy.deepcopy(editing_model_decision['expression_resource_requests'])} if editing_model_decision.get('expression_resource_requests') else {}), **({'REDACTED_269': copy.deepcopy(editing_model_decision['REDACTED_269'])} if editing_model_decision.get('REDACTED_269') else {}), 'bgm_id': editing_model_decision['bgm_id'], 'ordinary_captions': copy.deepcopy(editing_model_decision['ordinary_captions']), 'REDACTED_106': editing_model_decision['REDACTED_106']}} if editing_model_decision is not None else {}), 'outro': None if omit_restaurant_outro else {'path': str(WORKSPACE_ROOT / 'assets' / 'brand' / 'REDACTED_189'), 'duration_us': 1800000, 'volume': 1.0}}, 'audio_program': audio_program, 'visual_program': visual_program}
        if operation.get('editorial_reference_policy') == 'verified_work_v1':
            plan['project']['joint_ink_layout'] = 'measured_v1'
            if operation.get('caption_clearance') == 'sampled_v1':
                plan['project']['caption_clearance'] = 'sampled_v1'
            previews = (editing_model_decision or {}).get('measured_sticker_previews', {})
            for sticker in plan['packaging'].get('stickers', []):
                preview = previews.get(sticker.get('material_id'))
                if preview and (not sticker.get('visual_previews')):
                    sticker['visual_previews'] = [copy.deepcopy(preview)]
        if (editing_model_decision or {}).get('packaging_landing_targets'):
            plan['project']['packaging_landing_targets'] = dict(editing_model_decision['packaging_landing_targets'])
        if omit_restaurant_outro:
            plan['packaging']['outro_omission'] = non_food_outro_decision(plan['package'], operation)
        if _controlled_visual_gap_copy_revision(package_root, slot, copies[slot]):
            plan['project']['REDACTED_502'] = copy.deepcopy(copies[slot]['REDACTED_503'])
        if media_reuse_allowed(stories[slot], slot):
            plan['project']['media_reuse_permission'] = copy.deepcopy(stories[slot]['media_reuse_permission'])
        if template.get('authoring_request', {}).get('visual_selection_policy'):
            plan['project']['visual_selection_policy'] = template['authoring_request']['visual_selection_policy']
        editing_profile = str(template.get('authoring_request', {}).get('editing_profile', '')).strip()
        if editing_profile:
            plan['project']['editing_profile'] = editing_profile
        cloud_cut_operation_id = str(template.get('authoring_request', {}).get('operation_id', '')).strip()
        if str(template.get('authoring_request', {}).get('scope', '')).startswith('cloud_cut_tts_') and cloud_cut_operation_id:
            plan['project']['cloud_cut_operation_id'] = cloud_cut_operation_id
        artifacts[slot] = plan
    bundle = dict(template)
    bundle['artifacts'] = artifacts
    return bundle

def _compile_selected_visual_programs(package_root: Path, slots: list[str], template: dict[str, Any], artifacts: dict[str, Any], visual_options: dict[str, dict[str, Any]], *, content_chain: tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]], audio_programs: dict[str, dict[str, Any]], python_dependencies: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, dict[str, Any]]]:
    validate_visible_decisions(slots, artifacts, audio_programs)
    mapped = {slot: _artifact_with_visible_time_mappings(artifacts[slot], audio_programs[slot]) for slot in slots}
    visual_layout = resolve_visual_layout(template.get('authoring_request', {}).get('visual_layout'), default=DUAL_TRACK)
    revision_slots = [slot for slot in slots if visual_options[slot].get('visual_revision')]
    normal_slots = [slot for slot in slots if slot not in revision_slots]
    if visual_layout == SINGLE_TRACK:
        merged = dict(mapped)
    else:
        canonical_original_aroll = _canonical_lower_track_decisions(normal_slots, visual_options)
        merged = _merge_canonical_original_aroll(normal_slots, mapped, canonical_original_aroll, audio_programs)
    if revision_slots:
        for slot in revision_slots:
            revision = visual_options[slot]['visual_revision']
            if visual_layout == SINGLE_TRACK:
                preserved_ids = {identity for interval in revision.get('preserved_intervals', []) for identity in interval.get('visual_span_ids', [])}
                retained = [copy.deepcopy(row) for row in revision['prior_program']['spans'] if row['visual_span_id'] in preserved_ids]
            else:
                retained = retained_visual_spans(revision)
            replacements = [row for row in mapped[slot]['spans'] if not row.get('preserved_visual') and (visual_layout == SINGLE_TRACK or row.get('visual_purpose') not in {'speaker', 'speaker_anchor'})]
            used_span_ids = {row['visual_span_id'] for row in retained}
            for row in replacements:
                span_id = row['visual_span_id']
                if span_id in used_span_ids:
                    index = 1
                    while f'{span_id}REDACTED_504{index:02d}' in used_span_ids:
                        index += 1
                    row['visual_span_id'] = f'{span_id}REDACTED_504{index:02d}'
                used_span_ids.add(row['visual_span_id'])
            merged[slot] = {'spans': sorted([*retained, *replacements], key=lambda row: (int(row['timeline_start_us']), row.get('visual_purpose') not in {'speaker', 'speaker_anchor'}, int(row['timeline_end_us'])))}
    production_config = python_dependencies.get('production_config') or _production_config()
    compile_resources = {'production_config': production_config, 'execution_resources': python_dependencies['execution_resources'], 'visual_eligibility': _visual_option_eligibility(slots, visual_options, materials=content_chain[0], audio_programs=audio_programs), 'visual_revisions': {slot: visual_options[slot]['visual_revision'] for slot in revision_slots}}
    materials = content_chain[0]
    for slot in revision_slots:
        prior = python_dependencies['prior_visual_plans'][slot]
        if audio_programs[slot] != prior['audio_program']:
            raise StageContractError(f'{slot}REDACTED_505')
    selected_visual_programs = {slot: compile_visual_program(package_root, slot, merged[slot], materials, audio_programs[slot], production_config['color_preset'], production_config['quality_preset'], compile_resources['visual_eligibility'].get(slot, []), visual_layout=visual_layout) for slot in slots}
    for slot in slots:
        revision = visual_options[slot].get('visual_revision')
        if not revision:
            continue
        retained = {row['visual_span_id']: row for row in retained_visual_spans(revision)}
        retained.update({row['visual_span_id']: row for row in mapped[slot]['spans'] if row.get('preserved_reframe')})
        for index, compiled in enumerate(selected_visual_programs[slot]['spans']):
            original = retained.get(compiled['visual_span_id'])
            if original is not None and original.get('replaces_hidden_span_id'):
                if compiled.get('carrier_only') is not True:
                    raise StageContractError(f'{slot}REDACTED_506')
                continue
            if original is not None:
                preserved = copy.deepcopy(original)
                preserved.pop('preserved_reframe', None)
                for field in ('shot_family_id', 'proof_tags', 'visible_evidence', 'text_safety'):
                    preserved[field] = copy.deepcopy(compiled[field])
                preserved.pop('identity_anchor', None)
                if 'identity_anchor' in compiled:
                    preserved['identity_anchor'] = compiled['identity_anchor']
                preserved.pop('carrier_only', None)
                if compiled.get('carrier_only') is True:
                    preserved['carrier_only'] = True
                selected_visual_programs[slot]['spans'][index] = preserved
    defects = _final_visibility_compile_defects(slots, selected_visual_programs, audio_programs, artifacts)
    if defects:
        raise ExecutionCompileDefect(defects)
    if _food_action_scene_majority_requested(template):
        for slot in slots:
            gap = _final_visibility_food_action_majority_gap(slot, selected_visual_programs[slot], artifacts[slot], visual_options, audio_programs[slot])
            if gap is not None:
                raise gap
    return (merged, compile_resources, selected_visual_programs)

def _compile_final_model_artifacts(package_root: Path, package_name: str, slots: list[str], template: dict[str, Any], artifacts: dict[str, Any], visual_options: dict[str, dict[str, Any]], *, content_chain: tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]], audio_programs: dict[str, dict[str, Any]], nodes_by_slot: dict[str, list[dict[str, Any]]], python_dependencies: dict[str, Any], packaging_timeout_seconds: int=600) -> dict[str, Any]:
    merged, compile_resources, selected_visual_programs = _compile_selected_visual_programs(package_root, slots, template, artifacts, visual_options, content_chain=content_chain, audio_programs=audio_programs, python_dependencies=python_dependencies)
    for slot in slots:
        prior = python_dependencies.get('prior_visual_plans', {}).get(slot)
        if prior and prior.get('audio_program') == audio_programs[slot] and (prior.get('packaging', {}).get('performance', {}).get('method') == 'reiyo_expression_v1') and any((str(v).startswith('REDACTED_507') for v in python_dependencies.get('reviewed_sentence_constraints', ()))):
            compile_resources['visual_revisions'].setdefault(slot, {'full_visual_reedit': False})
    return _compile_decision_bundle(package_root, package_name, slots, template, merged, content_chain=content_chain, audio_programs=audio_programs, nodes_by_slot=nodes_by_slot, resources=compile_resources, selected_visual_programs=selected_visual_programs, packaging_timeout_seconds=packaging_timeout_seconds)

def _expanded_visual_catalog(model_input: dict[str, Any], slot: str) -> dict[str, Any]:
    catalog = dict(model_input.get('legal_visual_candidate_catalog', {}).get(slot, {}))
    if 'candidate_ids' in catalog:
        shared = model_input['shared_visual_candidates']
        overrides = catalog.get('candidate_overrides', {})
        catalog['candidates'] = [{**shared[cid], **overrides.get(cid, {})} for cid in catalog['candidate_ids']]
        catalog['anchor_candidate_ids'] = {anchor: model_input['candidate_sets'][set_id] for anchor, set_id in catalog['anchor_candidate_set_ids'].items()}
    return catalog

def _saved_visual_source_inputs(record: dict[str, Any]) -> list[dict[str, Any]]:
    inputs: list[dict[str, Any]] = []
    manifests = {Path(row['path']).parent / 'manifest.json' for row in record.get('model_call', {}).get('attached_media_identity', []) if isinstance(row, dict) and row.get('path')}
    if not manifests:
        raise StageContractError('REDACTED_508')
    for path in manifests:
        try:
            manifest = read_json(path)
        except (OSError, ValueError, StageContractError) as exc:
            raise StageContractError(f'REDACTED_509{path}REDACTED_510') from exc
        manifest_inputs = manifest.get('inputs') if isinstance(manifest, dict) else None
        if not isinstance(manifest, dict) or manifest.get('purpose') != 'REDACTED_511' or (not isinstance(manifest_inputs, list)) or any((not isinstance(row, dict) for row in manifest_inputs)):
            raise StageContractError(f'REDACTED_512{path}REDACTED_510')
        inputs.extend((row for row in manifest_inputs if isinstance(row, dict)))
    if not inputs:
        raise StageContractError('REDACTED_513')
    return inputs

def _saved_legacy_visual_cuts(package_root: Path, slot: str) -> list[dict[str, Any]]:
    path = package_root / 'REDACTED_514' / f'{slot}REDACTED_85'
    if not path.is_file():
        raise StageContractError(f'{slot}REDACTED_515{path}REDACTED_510')
    try:
        document = read_json(path)
    except (OSError, ValueError, StageContractError) as exc:
        raise StageContractError(f'{slot}REDACTED_516{path}REDACTED_510') from exc
    cuts = document.get('options') if isinstance(document, dict) else None
    if not isinstance(cuts, list) or not cuts or any((not isinstance(row, dict) for row in cuts)):
        raise StageContractError(f'{slot}REDACTED_517{path}REDACTED_510')
    return cuts

def _visual_source_identities(package_root: Path, visual_options: dict[str, Any], options_by_slot: dict[str, Any]) -> dict[str, Any]:
    source_ids = sorted({visual_source_interval(option)[0] for options in options_by_slot.values() for option in options})
    return {'schema_version': 4, 'sources': {_visual_source_ref(source_id): _file_identity(package_root / source_id) for source_id in source_ids}}

def _visual_source_ref(source_id: str) -> str:
    return 'REDACTED_518' + str(source_id).replace('\\', '/')

def _candidate_source_identity(identities: dict[str, Any], candidate_id: str, candidate: dict[str, Any]) -> Any:
    if identities.get('schema_version') in {2, 3, 4}:
        sources = identities.get('sources', {})
        return sources.get(str(candidate.get('source_ref', '')))
    return identities.get(candidate_id)

def _same_source_identity(saved: Any, current: Any) -> bool:
    return isinstance(saved, dict) and isinstance(current, dict) and (saved == current)

def _same_source_identity_set(saved: Any, current: Any) -> bool:
    if saved == current:
        return True
    if not isinstance(saved, dict) or not isinstance(current, dict):
        return False
    if saved.get('schema_version') not in {2, 3, 4} or current.get('schema_version') not in {2, 3, 4}:
        return False
    saved_sources = saved.get('sources', {})
    current_sources = current.get('sources', {})
    if not isinstance(saved_sources, dict) or not isinstance(current_sources, dict):
        return False
    current_by_path = {str(row.get('path', '')).replace('\\', '/').casefold(): row for row in current_sources.values() if isinstance(row, dict) and str(row.get('path', ''))}
    return all((isinstance(row, dict) and _same_source_identity(row, current_by_path.get(str(row.get('path', '')).replace('\\', '/').casefold())) for row in saved_sources.values()))

def _current_selection_gaps(record: dict[str, Any], current_input: dict[str, Any], source_identities: dict[str, Any]) -> dict[str, dict[str, str]]:
    previous = record.get('semantic_request', {})
    saved_version = int(record.get('selection_gap_compiler_version', -1))
    if saved_version != VISUAL_SELECTION_GAP_CONTRACT_VERSION or previous.get('current_visual_requirement') != current_input.get('current_visual_requirement') or (not _same_source_identity_set(record.get('source_identities'), source_identities)):
        return {}
    current: dict[str, dict[str, str]] = {}
    for slot, rows in record.get('selection_gaps', {}).items():
        if slot not in current_input.get('slots', []) or not same_execution_user_requirements(previous, current_input, slot, previous_operation_id=record.get('operation_id', '')) or previous.get('final_spoken_text_by_slot', {}).get(slot) != current_input.get('final_spoken_text_by_slot', {}).get(slot):
            continue
        old_anchors = {row['anchor_id']: row for row in _expanded_visual_catalog(previous, slot).get('semantic_time_anchors', [])}
        new_anchors = {row['anchor_id']: row for row in _expanded_visual_catalog(current_input, slot).get('semantic_time_anchors', [])}
        applicable = {aid: reason for aid, reason in rows.items() if aid in new_anchors and old_anchors.get(aid) == new_anchors[aid]}
        if applicable:
            current[slot] = applicable
    return current

def _current_selection_gap_requirements(record: dict[str, Any], current_gaps: dict[str, dict[str, str]]) -> dict[str, dict[str, dict[str, Any]]]:
    saved = record.get('selection_gap_requirements', {})
    if not isinstance(saved, dict):
        return {}
    current: dict[str, dict[str, dict[str, Any]]] = {}
    for slot, gaps in current_gaps.items():
        rows = saved.get(slot, {})
        if not isinstance(rows, dict):
            continue
        applicable = {anchor_id: copy.deepcopy(rows[anchor_id]) for anchor_id in gaps if isinstance(rows.get(anchor_id), dict)}
        if applicable:
            current[slot] = applicable
    return current

def _selection_gap_authoring_scope(gaps: dict[str, str], requirements: dict[str, dict[str, Any]]) -> set[str]:
    capacity_owners = {str(anchor_id) for anchor_id, requirement in requirements.items() if isinstance(requirement, dict) and requirement.get('preserve_current_visual_selection') is True}
    capacity_only = bool(capacity_owners) and all((_is_capacity_join_gap_reason(reason) for reason in gaps.values()))
    if capacity_only:
        return capacity_owners
    capacity_reasons = {str(gaps[anchor_id]) for anchor_id in capacity_owners if anchor_id in gaps}
    return {str(anchor_id) for anchor_id, reason in gaps.items() if str(reason) not in capacity_reasons or anchor_id in capacity_owners}

def _is_capacity_join_gap_reason(reason: Any) -> bool:
    text = str(reason)
    return all((marker in text for marker in ('REDACTED_519', 'REDACTED_520', 'REDACTED_521', 'REDACTED_522')))

def _expand_source_blocker_gap_scope(gaps: dict[str, dict[str, str]], requirements: dict[str, dict[str, dict[str, Any]]], visual_options: dict[str, dict[str, Any]]) -> None:
    anchor_owners = {str(anchor.get('anchor_id', '')): slot for slot, artifact in visual_options.items() if slot != '__joint__' and isinstance(artifact, dict) for anchor in artifact.get('semantic_time_anchors', []) if isinstance(anchor, dict) and str(anchor.get('anchor_id', ''))}
    additions: list[tuple[str, str, str]] = []
    legacy_marker = 'REDACTED_523'
    for slot, rows in list(gaps.items()):
        if not isinstance(rows, dict):
            continue
        slot_requirements = requirements.get(slot, {})
        for anchor_id, reason in list(rows.items()):
            requirement = slot_requirements.get(anchor_id, {})
            blockers = [str(value) for value in requirement.get('conflicting_fixed_anchor_ids', []) if str(value)] if isinstance(requirement, dict) else []
            if not blockers and legacy_marker in str(reason):
                legacy_tail = str(reason).split(legacy_marker, 1)[1]
                legacy_tail = legacy_tail.split('REDACTED_524', 1)[0]
                blockers = [value.strip() for value in legacy_tail.split(',') if value.strip()]
            for blocker_id in dict.fromkeys(blockers):
                owner = anchor_owners.get(blocker_id)
                if owner is None:
                    continue
                additions.append((owner, blocker_id, f'{slot}/{anchor_id}REDACTED_525'))
    for owner, anchor_id, reason in additions:
        gaps.setdefault(owner, {}).setdefault(anchor_id, reason)

def _expand_playback_continuation_gap_scope(gaps: dict[str, dict[str, str]], playback_continuation_owner_by_slot: dict[str, dict[str, str]]) -> None:
    for slot, rows in playback_continuation_owner_by_slot.items():
        slot_gaps = gaps.get(slot, {})
        for follower_id, owner_id in rows.items():
            reason = slot_gaps.get(follower_id)
            if not reason:
                continue
            gaps.setdefault(slot, {}).setdefault(owner_id, f'REDACTED_526{follower_id}REDACTED_527{owner_id}REDACTED_528{reason}')

def _drop_program_owned_continuation_selection_gaps(gaps: dict[str, dict[str, str]], requirements: dict[str, dict[str, dict[str, Any]]], playback_continuation_owner_by_slot: dict[str, dict[str, str]]) -> None:
    suffix = 'REDACTED_529'
    for slot, continuations in playback_continuation_owner_by_slot.items():
        slot_gaps = gaps.get(slot)
        if not isinstance(slot_gaps, dict):
            continue
        slot_requirements = requirements.get(slot, {})
        for follower_id in continuations:
            reason = str(slot_gaps.get(follower_id, ''))
            if reason.endswith(suffix) and follower_id not in slot_requirements:
                slot_gaps.pop(follower_id, None)
        if not slot_gaps:
            gaps.pop(slot, None)

def _visual_content_rejections(package_root: Path, record: dict[str, Any], slots: list[str]) -> dict[str, Any]:
    rejections = copy.deepcopy(record.get('workflow_rejection', {}))
    operation_id = str(current_operation_for_package(package_root).get('operation_id', ''))
    reviewed = record.get('semantic_matching', {}).get('reviewed_rejections', {})
    for slot in slots:
        plan_path = package_root / 'REDACTED_162' / f'{slot}REDACTED_85'
        if not plan_path.is_file():
            continue
        rejection = read_json(plan_path).get('workflow_rejection')
        if not isinstance(rejection, dict):
            continue
        if rejection.get('scope_kind') == 'packaging' or (rejection.get('operation_id') and str(rejection['operation_id']) != operation_id):
            continue
        if int(record.get('schema_version', 0)) < 11:
            rejections.setdefault(slot, rejection)
        elif rejection.get('REDACTED_271', 0) > reviewed.get(slot, {}).get('REDACTED_271', 0) and rejection.get('REDACTED_271', 0) > rejections.get(slot, {}).get('REDACTED_271', 0):
            rejections[slot] = rejection
    rejections = {slot: rejection for slot, rejection in rejections.items() if isinstance(rejection, dict) and rejection.get('scope_kind') != 'packaging' and (not rejection.get('operation_id') or str(rejection.get('operation_id')) == operation_id)}
    return rejections

def _visual_anchor_rejected(rejections: dict[str, Any], slot: str, anchor_id: str) -> bool:
    rejection = rejections.get(slot)
    return bool(rejection and (not rejection.get('anchor_ids') or anchor_id in rejection['anchor_ids']))

def _visual_content_exclusions(package_root, record, slots):
    try:
        from scripts.aheng_stage_contracts import rejected_execution_options
    except ImportError:
        from aheng_stage_contracts import rejected_execution_options
    operation_id = str(current_operation_for_package(package_root).get('operation_id', ''))
    result = {}
    for slot in slots:
        saved = record.get('content_exclusions', {}).get(slot, {})
        options = copy.deepcopy(saved.get('options', {})) if saved.get('operation_id') == operation_id else {}
        rejections = [record.get('workflow_rejection', {}).get(slot, {})]
        path = package_root / 'REDACTED_162' / f'{slot}REDACTED_85'
        if path.is_file():
            rejections.append(read_json(path).get('workflow_rejection', {}))
        for rejection in rejections:
            if rejection.get('operation_id') == operation_id:
                options.update(rejected_execution_options(record, slot, rejection))
        current = {}
        for oid, value in options.items():
            identity = value['source_identity']
            path = Path(identity['path'])
            if path.is_file() and _file_identity(path) == identity:
                current[oid] = value
        if current:
            result[slot] = {'operation_id': operation_id, 'options': current}
    return result

def _reusable_visual_decisions(package_root: Path, record: dict[str, Any], current_input: dict[str, Any], source_identities: dict[str, Any], *, output_contract: dict[str, Any]) -> dict[str, dict[str, Any]]:
    arrangement_input = optional_saved_object(record, 'arrangement_input')
    if arrangement_input.get('physical_binding_contract_version') != PHYSICAL_BINDING_CONTRACT_VERSION:
        return {}
    previous = record.get('semantic_request')
    if not isinstance(previous, dict):
        return {}
    if previous.get('frame_decode_version') != current_input.get('frame_decode_version'):
        return {}
    requirement_keys = ('instruction', 'visual_constraints', 'visual_contract', 'visual_revision_scope', 'editing_reference')
    operation = current_operation_for_package(package_root)
    production_text = str(current_requirement_for_package(package_root).get('text', ''))

    def requirement_view(source: dict[str, Any]) -> dict[str, Any]:
        requirement = source.get('current_visual_requirement', {})
        view = {key: requirement.get(key) for key in requirement_keys}
        view['instruction'] = visual_instruction_for_operation(operation, production_text, str(requirement.get('instruction') or '')) or None
        return view
    if requirement_view(previous) != requirement_view(current_input):
        return {}
    legacy_slots = {slot for slot, rows in record.get('result', {}).get('slot_visual_decisions', {}).items() if isinstance(rows, dict) and any(('selected_shots' not in row and ('selected_visual_candidate_ids' in row or 'selected_visual_option_ids' in row) for row in rows.values() if isinstance(row, dict)))}
    historical_sources = _saved_visual_source_inputs(record) if legacy_slots else []
    reusable: dict[str, dict[str, Any]] = {}
    content_rejections = _visual_content_rejections(package_root, record, current_input['slots'])
    semantic_keys = ('proof_tags',)

    def candidate_view(row: dict[str, Any]) -> dict[str, Any]:
        return {key: row.get(key) for key in semantic_keys}

    def region_view(row: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
        return {**{key: value for key, value in row.items() if key not in {'visual_option_id', 'image_page_index', 'image_page_row', 'frame_times_us', 'maximum_visible_duration_us'}}, 'visible_evidence': row.get('visible_evidence', candidate.get('visible_evidence'))}
    for slot, decisions in record.get('result', {}).get('slot_visual_decisions', {}).items():
        if slot not in current_input['slots'] or not isinstance(decisions, dict) or (not same_execution_user_requirements(previous, current_input, slot, previous_operation_id=record.get('operation_id', ''))):
            continue
        old, new = (_expanded_visual_catalog(previous, slot), _expanded_visual_catalog(current_input, slot))
        old_anchors = {row['anchor_id']: row for row in old.get('semantic_time_anchors', [])}
        new_anchors = {row['anchor_id']: row for row in new.get('semantic_time_anchors', [])}
        old_candidates = {row['visual_candidate_id']: row for row in old.get('candidates', [])}
        new_candidates = {row['visual_candidate_id']: row for row in new.get('candidates', [])}
        new_regions = {region['visual_option_id']: (cid, region) for cid, row in new_candidates.items() for region in row.get('regions', [])}
        old_regions = {region['visual_option_id']: (cid, region) for cid, row in old_candidates.items() for region in row.get('regions', [])}
        slot_legacy = slot in legacy_slots
        cuts = _saved_legacy_visual_cuts(package_root, slot) if slot_legacy else []
        for anchor_id, original in decisions.items():
            if _visual_anchor_rejected(content_rejections, slot, anchor_id):
                continue
            if not isinstance(original, dict) or anchor_id not in new_anchors or anchor_id not in old_anchors:
                continue
            old_anchor, new_anchor = (old_anchors[anchor_id], new_anchors[anchor_id])
            same_text = old_anchor.get('text') == new_anchor.get('text')
            complete_phrase_restored = 'REDACTED_530' in anchor_id and bool(old_anchor.get('text')) and (str(old_anchor['text']) in str(new_anchor.get('text', ''))) and all((old_anchor.get(key) == new_anchor.get(key) for key in ('event_id', 'timeline_start_us', 'timeline_end_us'))) and (previous.get('final_spoken_text_by_slot', {}).get(slot) == current_input.get('final_spoken_text_by_slot', {}).get(slot))
            if not same_text and (not complete_phrase_restored):
                continue
            decision = copy.deepcopy(original)
            remapped_old_regions: dict[str, tuple[str, dict[str, Any]]] = {}
            anchor_schema = output_contract['properties']['slot_visual_decisions']['properties'].get(slot, {}).get('properties', {}).get(anchor_id)
            if anchor_schema is None:
                continue
            validator = Draft202012Validator({'REDACTED_74': output_contract['REDACTED_74'], **anchor_schema})
            if any(('composition' not in shot for shot in decision.get('selected_shots', []))):
                continue
            allowed = new.get('anchor_candidate_ids', {}).get(anchor_id, [])
            if 'unavailable_reason' in decision:
                if slot_legacy or previous.get('selection_contract', {}).get('subject_availability') != current_input.get('selection_contract', {}).get('subject_availability') or previous.get('visual_image_layout_version') != current_input.get('visual_image_layout_version') or (previous.get('visible_shot_contract') != current_input.get('visible_shot_contract')) or (previous.get('visual_retrieval_contract_version') != current_input.get('visual_retrieval_contract_version')) or (old_anchors[anchor_id] != new_anchors[anchor_id]) or (old.get('anchor_candidate_ids', {}).get(anchor_id) != allowed):
                    continue
                relevant = {oid for oid, (cid, _) in new_regions.items() if cid in allowed}
                if relevant != {oid for oid, (cid, _) in old_regions.items() if cid in allowed}:
                    continue
                if any((candidate_view(old_candidates.get(cid, {})) != candidate_view(new_candidates[cid]) or not _same_source_identity(_candidate_source_identity(record.get('source_identities', {}), cid, old_candidates.get(cid, {})), _candidate_source_identity(source_identities, cid, new_candidates[cid])) for cid in allowed)) or any((region_view(old_regions[oid][1], old_candidates[old_regions[oid][0]]) != region_view(new_regions[oid][1], new_candidates[new_regions[oid][0]]) for oid in relevant)):
                    continue
                if validator.is_valid(_visual_decision_schema_view(decision)):
                    reusable.setdefault(slot, {})[anchor_id] = decision
                continue
            if slot_legacy:
                old_ids = decision.get('selected_visual_option_ids', [])
                expected = decision.get('selected_visual_candidate_ids', []) or [old_regions[oid][0] for oid in old_ids if oid in old_regions]
                actual = sorted([row for row in cuts if anchor_id in row.get('semantic_anchor_ids', []) and row.get('visual_candidate_id') in expected], key=lambda row: int(row['timeline_start_us']))
                if not expected or [row.get('visual_candidate_id') for row in actual] != expected or (old_ids and len(old_ids) != len(expected)):
                    continue
                shots = []
                for cut_index, cut in enumerate(actual):
                    cid = cut['visual_candidate_id']
                    if cid not in new_candidates or cid not in old_candidates:
                        break
                    a, b = (int(cut['source_start_us']), int(cut['source_end_us']))
                    canonical = bool(new_candidates[cid].get('canonical_aroll'))
                    parts = cut.get('canonical_lower_parts') if canonical else None
                    source_ranges = [(int(part['source_start_us']), int(part['source_end_us'])) for part in parts] if parts else [(a, b)]
                    old_row = old_candidates[cid]
                    old_region = old_regions.get(old_ids[cut_index], (None, {}))[1] if old_ids else {}
                    ranges = [old_region['source_range_us']] if old_region else [r['source_range_us'] for r in old_row.get('regions', [])]
                    if old_ids and (not old_region):
                        break
                    if not ranges:
                        ranges = [r for values in old_row.get('available_source_regions_us', {}).values() for r in values]
                    if not all((any((left <= a0 < b0 <= right for left, right in ranges)) for a0, b0 in source_ranges)):
                        break
                    a0, b0 = source_ranges[0]
                    matches = [(oid, region) for oid, (owner, region) in new_regions.items() if owner == cid and region['source_range_us'][0] <= a0 < b0 <= region['source_range_us'][1]]
                    if len(matches) != 1:
                        break
                    source_path = str((package_root / cut['source_id']).resolve()).casefold()
                    saved = [row for row in historical_sources if str(Path(row.get('source_path', '')).resolve()).casefold() == source_path]
                    if not saved or any((not _same_source_identity({'path': str(Path(row['source_path']).resolve()), 'bytes': row['bytes'], 'modified_ns': row['modified_ns']}, _candidate_source_identity(source_identities, cid, new_candidates[cid])) for row in saved)):
                        break
                    oid, _ = matches[0]
                    old_evidence = old_region.get('visible_evidence', old_row.get('visible_evidence'))
                    if old_evidence != matches[0][1].get('visible_evidence', new_candidates[cid].get('visible_evidence')):
                        break
                    shots.append({'visual_option_id': oid, 'source_start_us': None if new_candidates[cid].get('canonical_aroll') else a})
                if len(shots) != len(expected):
                    continue
                decision = {key: decision[key] for key in ('selection_reason', 'transition_intent') if key in decision}
                decision['selected_shots'] = shots
            else:
                compatible = True
                for shot in decision.get('selected_shots', []):
                    old_option_id = str(shot.get('visual_option_id', ''))
                    if old_option_id in new_regions:
                        if old_option_id not in old_regions:
                            candidate_id, new_region = new_regions[old_option_id]
                            start = shot.get('source_start_us')
                            if start is None:
                                compatible = False
                                break
                            new_view = region_view(new_region, new_candidates[candidate_id])
                            new_view.pop('source_range_us', None)
                            old_matches = []
                            for candidate_option_id, (old_owner, old_region) in old_regions.items():
                                if old_owner != candidate_id:
                                    continue
                                old_view = region_view(old_region, old_candidates[candidate_id])
                                old_range = old_view.pop('source_range_us', None)
                                if old_view == new_view and isinstance(old_range, list) and (len(old_range) == 2) and (int(old_range[0]) <= int(start) < int(old_range[1])):
                                    old_matches.append((candidate_option_id, old_owner, old_region))
                            if len(old_matches) != 1:
                                compatible = False
                                break
                            _old_option_id, old_owner, old_region = old_matches[0]
                            remapped_old_regions[old_option_id] = (old_owner, old_region)
                        continue
                    old_match = old_regions.get(old_option_id)
                    start = shot.get('source_start_us')
                    if old_match is None or start is None:
                        compatible = False
                        break
                    candidate_id, old_region = old_match
                    if candidate_id not in new_candidates or candidate_id not in old_candidates:
                        compatible = False
                        break
                    old_view = region_view(old_region, old_candidates[candidate_id])
                    old_view.pop('source_range_us', None)
                    matches: list[tuple[str, dict[str, Any]]] = []
                    for new_option_id, (owner, new_region) in new_regions.items():
                        if owner != candidate_id:
                            continue
                        new_view = region_view(new_region, new_candidates[candidate_id])
                        new_range = new_view.pop('source_range_us', None)
                        if old_view == new_view and isinstance(new_range, list) and (len(new_range) == 2) and (int(new_range[0]) <= int(start) < int(new_range[1])):
                            matches.append((new_option_id, new_region))
                    if len(matches) != 1:
                        compatible = False
                        break
                    new_option_id, _new_region = matches[0]
                    shot['visual_option_id'] = new_option_id
                    remapped_old_regions[new_option_id] = old_match
                if not compatible:
                    continue
            selected_options = _selected_option_ids(decision)
            if not selected_options or any((oid not in new_regions for oid in selected_options)):
                continue
            selected = [new_regions[oid][0] for oid in selected_options]
            if any((cid not in allowed or cid not in old_candidates for cid in selected)):
                continue
            if any((candidate_view(old_candidates[cid]) != candidate_view(new_candidates[cid]) for cid in selected)):
                continue
            if not slot_legacy:
                if any((not _same_source_identity(_candidate_source_identity(record.get('source_identities', {}), cid, old_candidates[cid]), _candidate_source_identity(source_identities, cid, new_candidates[cid])) for cid in selected)):
                    continue
                compatible = True
                for shot in decision['selected_shots']:
                    oid = shot['visual_option_id']
                    old_match = old_regions.get(oid) or remapped_old_regions.get(oid)
                    if old_match is None:
                        compatible = False
                        break
                    old_view = region_view(old_match[1], old_candidates[old_match[0]])
                    new_view = region_view(new_regions[oid][1], new_candidates[new_regions[oid][0]])
                    old_view.pop('source_range_us')
                    new_range = new_view.pop('source_range_us')
                    start = shot.get('source_start_us')
                    if old_view != new_view or (start is not None and (not int(new_range[0]) <= int(start) < int(new_range[1]))):
                        compatible = False
                        break
                if not compatible:
                    continue
            if validator.is_valid(_visual_decision_schema_view(decision)):
                reusable.setdefault(slot, {})[anchor_id] = decision
    return reusable

def _empty_visual_image_input() -> dict[str, Any]:
    return {'pages': [], 'image_page_count': 0, 'requested_frame_count': 0, 'frame_cache_hit_count': 0, 'decoder_process_count': 0, 'option_to_image_page_mapping': {}}

def _scoped_visual_selection_record(record, slots, operation_id):
    scoped = copy.deepcopy(record)
    packaging_rejections = {slot: row for slot, row in scoped.get('packaging_rejection', {}).items() if slot in slots and row.get('operation_id') == operation_id}
    if packaging_rejections:
        scoped['packaging_rejection'] = packaging_rejections
    else:
        scoped.pop('packaging_rejection', None)
    previous = record.get('semantic_request', {})
    valid_slots = set(slots) & set(previous.get('slots', []))
    if operation_id and record.get('operation_id') != operation_id:
        valid_slots.clear()
    result = scoped.get('result', {})
    for key, value in list(result.items()):
        if isinstance(value, dict) and key.startswith('slot_'):
            result[key] = {s: rows for s, rows in value.items() if s in valid_slots}
    if not result.get('slot_visual_decisions'):
        for key in ('result', 'semantic_request', 'source_identities', 'model_call', 'selection_gaps', 'selection_gap_requirements', 'arrangement_failure', 'unavailable_requests', 'arrangement_input'):
            scoped.pop(key, None)
    certificate = scoped.get('arrangement_failure', {})
    if certificate and (not _arrangement_repair_scope(certificate)):
        diagnostic_ids = {row['constraint_id'] for row in certificate.get('constraint_core', [])}
        removed = set()
        for slot, rows in scoped.get('selection_gap_requirements', {}).items():
            for aid, requirement in list(rows.items()):
                if diagnostic_ids and set(requirement.get('constraint_ids', [])) == diagnostic_ids and (requirement.get('next_action') == certificate.get('next_action')):
                    rows.pop(aid)
                    scoped.get('selection_gaps', {}).get(slot, {}).pop(aid, None)
                    removed.add((slot, aid))
        for slot, rows in result.get('slot_visual_decisions', {}).items():
            for aid, decision in rows.items():
                if decision.get('unavailable_reason'):
                    scoped.setdefault('selection_gaps', {}).setdefault(slot, {})[aid] = decision['unavailable_reason']
                    removed.discard((slot, aid))
        pending = optional_saved_object(scoped, 'pending_arrangement_input')
        if any(((slot, aid) in removed for slot, ids in pending.get('repair_scope', {}).items() for aid in ids)):
            scoped.pop('pending_arrangement_input', None)
    return scoped

def _author_visual_selection(package_root: Path, package_name: str, slots: list[str], visual_options: dict[str, dict[str, Any]], model_input: dict[str, Any], *, model_result_path: Path, response_record_path: Path, model: str | None, timeout_seconds: int, permit_model_call: bool=True) -> dict[str, Any]:
    try:
        from scripts.semantic_visual_selection import author as semantic_author
    except ImportError:
        from semantic_visual_selection import author as semantic_author
    return semantic_author(sys.modules[__name__], package_root, package_name, slots, visual_options, model_input, model_result_path=model_result_path, response_record_path=response_record_path, model=model, timeout_seconds=timeout_seconds, permit_model_call=permit_model_call)

def _merge_current_visual_gaps(record: dict[str, Any], gaps_by_slot: dict[str, Any]) -> None:
    if record.get('selection_gap_compiler_version') != VISUAL_SELECTION_GAP_CONTRACT_VERSION:
        record['selection_gaps'] = {}
        record['selection_gap_requirements'] = {}
    record['selection_gap_compiler_version'] = VISUAL_SELECTION_GAP_CONTRACT_VERSION
    for slot, gaps in gaps_by_slot.items():
        rows = record.setdefault('selection_gaps', {}).setdefault(slot, {})
        current_reasons = {str(reason) for reason in gaps.values()}
        for anchor_id, reason in list(rows.items()):
            if str(reason) in current_reasons and anchor_id not in gaps:
                del rows[anchor_id]
        rows.update({str(aid): str(reason) for aid, reason in gaps.items()})

def _merge_current_visual_gap_requirements(record: dict[str, Any], gaps_by_slot: dict[str, Any], requirements_by_slot: dict[str, Any]) -> None:
    saved = record.setdefault('selection_gap_requirements', {})
    for slot, gaps in gaps_by_slot.items():
        rows = saved.setdefault(slot, {})
        current = requirements_by_slot.get(slot, {})
        for anchor_id in gaps:
            requirement = current.get(anchor_id)
            if isinstance(requirement, dict) and requirement:
                rows[str(anchor_id)] = copy.deepcopy(requirement)
            else:
                rows.pop(str(anchor_id), None)
        if not rows:
            saved.pop(slot, None)
    if not saved:
        record.pop('selection_gap_requirements', None)

def _arrangement_repair_scope(certificate: dict[str, Any]) -> dict[str, list[str]]:
    if certificate.get('core_minimization_complete') is not True:
        return {}
    scope = copy.deepcopy(certificate.get('affected_anchors', {}))
    core = certificate.get('constraint_core', [])
    collisions = [row for row in core if row.get('kind') == 'proof_source_exclusion']
    if certificate.get('core_scope') == 'mandatory_source_pair' and collisions and all((len(set(row.get('slots', []))) > 1 for row in collisions)):
        scope = {}
        for row in collisions:
            later = row['slots'][-1]
            scope.setdefault(later, set()).update((aid for owner in row['owners'] if owner['slot'] == later for aid in owner['anchor_ids']))
        scope = {slot: sorted(ids) for slot, ids in scope.items()}
    return scope

def _arrangement_selection_gap(exc: Any) -> VisualSelectionGap:
    scope = _arrangement_repair_scope(exc.certificate)
    if not scope:
        raise StageContractError('REDACTED_531' + str(exc)) from exc
    collisions = [row for row in exc.certificate['constraint_core'] if row.get('kind') == 'proof_source_exclusion']
    first = next(iter(scope))
    reason = 'REDACTED_532' + exc.certificate['next_action'] + 'REDACTED_533' + json.dumps(scope, ensure_ascii=False)
    gap = VisualSelectionGap(first, scope[first], reason)
    gap.certificate = exc.certificate
    gap.gaps = {slot: {aid: reason for aid in ids} for slot, ids in scope.items()}
    gap.requirements = {slot: {aid: {'next_action': exc.certificate['next_action'], 'constraint_ids': [row['constraint_id'] for row in exc.certificate['constraint_core']]} for aid in ids} for slot, ids in scope.items()}
    for slot, rows in gap.requirements.items():
        for aid, requirement in rows.items():
            exclusions = []
            for row in collisions:
                mandatory = row.get('mandatory_source_ranges', [])
                for own in mandatory:
                    if own['slot'] != slot or aid not in own['anchor_ids']:
                        continue
                    fixed_others = [other for other in mandatory if other is not own and (not any((anchor_id in scope.get(other['slot'], []) for anchor_id in other['anchor_ids'])))]
                    if not fixed_others:
                        continue
                    exclusions.append({'source_id': row['source_id'], 'candidate_id': own['candidate_id'], 'rejected_source_start_us': own['source_start_us'], 'minimum_visible_us': own['minimum_visible_us'], 'forbidden_source_ranges': [[other['source_start_us'], other['source_end_us']] for other in fixed_others]})
            if exclusions:
                requirement['source_exclusions'] = exclusions
    return gap

def _raise_visual_selection_gap(exc: VisualSelectionGap, model_result: dict[str, Any], result_record_path: Path | None) -> None:
    if result_record_path is not None and result_record_path.is_file():
        record = read_json(result_record_path)
        if record.get('result') != model_result:
            raise StageContractError('REDACTED_534')
        if getattr(exc, 'certificate', {}).get('conflict_owner') == 'current_selection':
            record['selection_gaps'] = {}
            record['selection_gap_requirements'] = {}
        _merge_current_visual_gaps(record, getattr(exc, 'gaps', {}))
        _merge_current_visual_gap_requirements(record, getattr(exc, 'gaps', {}), getattr(exc, 'requirements', {}))
        if getattr(exc, 'certificate', None):
            record['arrangement_failure'] = copy.deepcopy(exc.certificate)
        record = json.loads(json.dumps(record, ensure_ascii=False))
        write_json_batch({result_record_path: record}, allowed_root=result_record_path.parent)
        exc.recovery_record_saved = True
        exc.recovery_record = record
    raise StageContractError(str(exc)) from exc

def _unavailable_selection_recovery(record: dict[str, Any], path: Path, slots: list[str], *, current_subject_contract: str | None=None) -> dict[str, Any] | None:
    if current_subject_contract is not None and record.get('semantic_request', {}).get('selection_contract', {}).get('subject_availability') != current_subject_contract:
        return None
    gaps = {slot: {aid: decision['unavailable_reason'] for aid, decision in record.get('result', {}).get('slot_visual_decisions', {}).get(slot, {}).items() if decision.get('unavailable_reason') and (not decision.get('conflicting_fixed_anchor_ids'))} for slot in slots}
    gaps = {slot: rows for slot, rows in gaps.items() if rows}
    if not gaps:
        return None
    return {'kind': 'observed_visual_mismatch', 'next_action': 'inspect_local_visual_evidence', 'repair_action': 'review_observed_subjects', 'checkpoint_path': str(path), 'checkpoint_saved': True, 'repair_scope': {slot: sorted(rows) for slot, rows in gaps.items()}, 'repair_reasons': gaps, 'physical_feasibility_scope': 'selection_not_completed', 'material_set_infeasible_proven': False, 'message': 'REDACTED_535'}

def _saved_selection_recovery(gap: VisualSelectionGap, path: Path) -> dict[str, Any]:
    record = getattr(gap, 'REDACTED_536', None)
    if not getattr(gap, 'REDACTED_537', False) or not record or read_json(path) != record:
        raise StageContractError('REDACTED_538') from gap
    content_recovery = _unavailable_selection_recovery(record, path, list(gap.gaps))
    if content_recovery:
        return content_recovery
    unavailable = any(('unavailable_reason' in decision for rows in record.get('result', {}).get('slot_visual_decisions', {}).values() for decision in rows.values()))
    return {'kind': 'final_visual_selection_requires_repair', 'next_action': 'continue', 'repair_action': 'repair_local_visual_selection', 'checkpoint_path': str(path), 'checkpoint_saved': True, 'selection_gap_compiler_version': record['selection_gap_compiler_version'], 'repair_scope': {s: sorted(rows) for s, rows in gap.gaps.items()}, 'repair_reasons': copy.deepcopy(gap.gaps), 'repair_requirements': copy.deepcopy(gap.requirements), **({'constraint_certificate': copy.deepcopy(gap.certificate)} if getattr(gap, 'certificate', None) else {}), 'physical_feasibility_scope': 'selection_not_completed' if unavailable else 'authored_fixed_selection', 'material_set_infeasible_proven': False, 'message': 'REDACTED_539' + str(gap) + 'REDACTED_540'}

def resolve_semantic_visual_selection(slots: list[str], visual_options: dict[str, dict[str, Any]], model_result: dict[str, Any], *, result_record_path: Path | None=None, persist_gaps: bool=True, prepared_model_record: dict[str, Any] | None=None) -> tuple[dict[str, Any], dict[str, dict[str, dict[str, Any]]]]:
    if model_result.get('REDACTED_541'):
        raise StageContractError('REDACTED_542')
    gap_record_path = result_record_path if persist_gaps else None
    record = prepared_model_record if prepared_model_record is not None else read_json(result_record_path) if result_record_path is not None and result_record_path.is_file() else {}
    saved_input = _restore_visual_arrangement_input(result_record_path.parent.parent, slots, visual_options.get('__joint__', {}).get('input_binding', {}), record, operation_id=str(record.get('operation_id', '')), allow_slot_subset=True) if result_record_path is not None else None
    options_by_slot = copy.deepcopy(saved_input['binding_options']) if saved_input and saved_input.get('binding_options') else visual_candidate_pool(slots, visual_options)
    option_by_id = {row['visual_option_id']: row for rows in options_by_slot.values() for row in rows}
    candidate_allowlist = {slot: {anchor['anchor_id']: list(dict.fromkeys((str(option['visual_candidate_id']) for option in options_by_slot[slot] if anchor['anchor_id'] in option.get('semantic_anchor_ids', [])))) for anchor in visual_options[slot]['semantic_time_anchors']} for slot in slots}
    playback_continuations: dict[str, dict[str, str]] = {}
    fixed_decisions: dict[str, dict[str, Any]] = {}
    if result_record_path is not None and result_record_path.is_file():
        record = prepared_model_record if prepared_model_record is not None else read_json(result_record_path)
        request = record.get('semantic_request')
        if not isinstance(request, dict):
            raise StageContractError('REDACTED_543')
        playback_continuations = copy.deepcopy(request.get('playback_continuation_owner_by_slot', {}))
        fixed_decisions = copy.deepcopy(request.get('fixed_visual_decisions', {}))
        for slot in slots:
            catalog = _expanded_visual_catalog(request, slot)
            allowed_by_anchor = catalog.get('anchor_candidate_ids', {})
            candidate_allowlist[slot] = {anchor['anchor_id']: list(allowed_by_anchor.get(anchor['anchor_id'], [])) for anchor in visual_options[slot]['semantic_time_anchors']}
            regions = {candidate['visual_candidate_id']: {region['visual_option_id'] for region in candidate.get('regions', [])} for candidate in catalog.get('candidates', [])}
            for option in options_by_slot[slot]:
                candidate_id = option['visual_candidate_id']
                synchronous_anchors = list(option['semantic_anchor_ids']) if str(option.get('source_slice_basis', '')).startswith('REDACTED_22') else None
                if synchronous_anchors is not None:
                    option['semantic_anchor_ids'] = synchronous_anchors
                else:
                    option['semantic_anchor_ids'] = [anchor_id for anchor_id, allowed in candidate_allowlist[slot].items() if candidate_id in allowed and option['visual_option_id'] in regions.get(candidate_id, set())]
    schema = visual_selection_output_contract(slots, visual_options, options_by_slot, candidate_allowlist_by_anchor=candidate_allowlist, fixed_conflict_anchor_ids={str(anchor_id) for rows in fixed_decisions.values() for anchor_id in rows}, allow_unavailable=True, playback_continuation_owner_by_slot=playback_continuations)
    normalized_result = copy.deepcopy(model_result)
    for slot, rows in normalized_result.get('slot_visual_decisions', {}).items():
        if not isinstance(rows, dict):
            continue
        anchors_by_id = {str(anchor.get('anchor_id', '')): anchor for anchor in visual_options.get(slot, {}).get('semantic_time_anchors', []) if isinstance(anchor, dict)}
        for anchor_id, decision in rows.items():
            if not isinstance(decision, dict):
                continue
            for shot in decision.get('selected_shots', []):
                if not isinstance(shot, dict):
                    continue
                option = option_by_id.get(str(shot.get('visual_option_id', '')))
                if option and str(option.get('source_slice_basis', '')).startswith('REDACTED_22'):
                    shot['source_start_us'] = None
                    shot['composition'] = None
                elif option and anchor_id in anchors_by_id:
                    shot['source_start_us'] = _normalized_independent_source_start(shot, option, anchors_by_id[anchor_id])
                    if option.get('character_speaker_carrier') is True and (not isinstance(shot.get('composition'), dict)):
                        suggested = food_crop(option) or {}
                        shot['composition'] = {'scale': float(suggested.get('scale', 1.0)), 'transform_x': float(suggested.get('transform_x', 0.0)), 'transform_y': float(suggested.get('transform_y', 0.0)), 'subject': 'question_answer_or_real_reaction', 'face_policy': 'allow'}
                    if isinstance(shot.get('composition'), dict):
                        if shot['composition'].get('subject') == 'current_store_food_or_environment':
                            shot['composition']['subject'] = 'current_store_identity_or_environment'
                        if not anchors_by_id[anchor_id].get('preserved_visible_source_ranges'):
                            shot['composition'] = _repair_invalid_food_composition(shot['composition'], option)
    decision_view = {key: value for key, value in normalized_result.items() if key not in {'slot_packaging', 'slot_selection_summaries'}}
    schema_view = copy.deepcopy(decision_view)
    _drop_program_owned_playback_validation_rows(schema_view, playback_continuations)
    _drop_unrequested_empty_visual_validation_rows(schema_view, schema)
    schema_view['slot_visual_decisions'] = {slot: rows for slot, rows in schema_view.get('slot_visual_decisions', {}).items() if rows or slot not in visual_options or visual_options[slot]['semantic_time_anchors']}
    for slot, rows in list(schema_view.get('slot_visual_decisions', {}).items()):
        if not isinstance(rows, dict):
            continue
        artifact = visual_options.get(slot, {})
        program_anchors = {a['anchor_id']: a for a in artifact.get('semantic_time_anchors', [])}
        event_modes = {s.get('delivery_event_id'): s.get('mode') for s in artifact.get('audio_segments', [])}
        for anchor_id, decision in list(rows.items()):
            if not isinstance(decision, dict):
                continue
            anchor = program_anchors.get(anchor_id, {})
            if decision == {'selected_shots': []} and anchor and (candidate_allowlist.get(slot, {}).get(anchor_id) == []) and ((anchor.get('voice_mode') or event_modes.get(anchor.get('event_id'))) == 'original') and artifact.get('canonical_lower_track'):
                del rows[anchor_id]
                continue
            shots = decision.get('selected_shots')
            if isinstance(shots, dict):
                decision['selected_shots'] = [shots[key] for key in sorted(shots, key=lambda value: int(str(value).rsplit('_', 1)[-1]))]
            rows[anchor_id] = _visual_decision_schema_view(decision)
        if not rows and slot in visual_options and (slot not in schema['properties']['slot_visual_decisions']['properties']):
            del schema_view['slot_visual_decisions'][slot]
    errors = list(Draft202012Validator(schema).iter_errors(schema_view))
    if errors:
        raise StageContractError('REDACTED_544' + errors[0].message)
    raw_decisions = {slot: decision_view['slot_visual_decisions'].get(slot, {}) for slot in slots}
    gaps = {f'{slot}/{aid}': row['unavailable_reason'] for slot in slots for aid, row in raw_decisions[slot].items() if 'unavailable_reason' in row}
    deterministic_quick_cut = str(visual_options.get('__joint__', {}).get('editing_profile', '')) == 'deterministic_quick_cut_v1'
    if gaps and deterministic_quick_cut:
        for slot in slots:
            for anchor_id, row in list(raw_decisions[slot].items()):
                if 'unavailable_reason' not in row:
                    continue
                raw_decisions[slot][anchor_id] = {'selected_shots': [], 'quick_cut_lower_fallback': True}
                candidate_allowlist[slot][anchor_id] = []
    elif gaps:
        anchor_owners = {row['anchor_id']: slot for slot in slots for row in visual_options[slot]['semantic_time_anchors']}
        affected: dict[str, dict[str, str]] = {}
        for slot in slots:
            for aid, row in raw_decisions[slot].items():
                if 'unavailable_reason' not in row:
                    continue
                reason = f"{slot}/{aid}: {row['unavailable_reason']}"
                affected.setdefault(slot, {})[aid] = reason
                conflicts = row.get('conflicting_fixed_anchor_ids', [])
                if conflicts:
                    reason = f'{reason}REDACTED_545{conflicts}'
                    for target in [aid, *conflicts]:
                        affected.setdefault(anchor_owners[target], {})[target] = reason
        owner = next(iter(affected))
        gap = VisualSelectionGap(owner, list(affected[owner]), 'REDACTED_546' + json.dumps(gaps, ensure_ascii=False))
        gap.gaps = affected
        gap.requirements = {slot: {aid: {'invalid_visual_candidate_ids': copy.deepcopy(row['invalid_visual_candidate_ids'])} for aid, row in rows.items() if row.get('invalid_visual_candidate_ids')} for slot, rows in raw_decisions.items() if any((row.get('invalid_visual_candidate_ids') for row in rows.values()))}
        _raise_visual_selection_gap(gap, model_result, gap_record_path)
    _assert_bound_candidate_adoption(raw_decisions, candidate_allowlist, option_by_id, playback_continuation_owner_by_slot=playback_continuations)
    for slot in slots:
        resolve_visual_layout(visual_options[slot].get('visual_layout'), default=DUAL_TRACK)
    decisions: dict[str, dict[str, dict[str, Any]]] = {}
    for slot in slots:
        ordered_anchors = sorted([row for row in visual_options[slot].get('semantic_time_anchors', []) if isinstance(row, dict)], key=lambda row: (int(row.get('timeline_start_us', -1)), str(row.get('anchor_id', ''))))
        required_anchor_ids = [str(row.get('anchor_id', '')) for row in ordered_anchors]
        rows = raw_decisions[slot]
        decisions[slot] = {}
        for index, anchor_id in enumerate(required_anchor_ids):
            playback_owner = playback_continuations.get(slot, {}).get(anchor_id)
            if playback_owner:
                decisions[slot][anchor_id] = {'selected_shots': [], 'selected_visual_candidate_ids': [], 'selection_reason': 'REDACTED_547', 'transition_intent': 'continue_playback_group', 'playback_owner_anchor_id': playback_owner}
                continue
            anchor = ordered_anchors[index]
            event_mode = next((str(segment.get('mode', '')) for segment in visual_options[slot].get('audio_segments', []) if isinstance(segment, dict) and str(segment.get('delivery_event_id', '')) == str(anchor.get('event_id', ''))), '')
            mode = str(anchor.get('voice_mode', '')) or event_mode
            if mode == 'original' and candidate_allowlist.get(slot, {}).get(anchor_id) == []:
                decisions[slot][anchor_id] = {'selected_shots': [], 'selected_visual_candidate_ids': [], 'selection_reason': 'REDACTED_548', 'transition_intent': 'opening' if index == 0 else 'advance_detail'}
                continue
            if deterministic_quick_cut and anchor_id not in rows:
                decisions[slot][anchor_id] = {'selected_shots': [], 'selected_visual_candidate_ids': [], 'selection_reason': 'REDACTED_549', 'transition_intent': 'opening' if index == 0 else 'continue_lower_carrier'}
                continue
            decisions[slot][anchor_id] = {'selected_shots': copy.deepcopy(rows[anchor_id]['selected_shots']), 'selected_visual_candidate_ids': [option_by_id[oid]['visual_candidate_id'] for oid in _selected_option_ids(rows[anchor_id])], 'selection_reason': str(rows[anchor_id].get('selection_reason') or 'REDACTED_550'), 'transition_intent': str(rows[anchor_id].get('transition_intent') or ('opening' if index == 0 else 'advance_detail'))}
    try:
        from scripts.aheng_visible_arrangement import arrange_deterministic_quick_cut, solve_overlay_arrangement, ArrangementInfeasible
    except ImportError:
        from aheng_visible_arrangement import arrange_deterministic_quick_cut, solve_overlay_arrangement, ArrangementInfeasible
    try:
        editing_profile = str(visual_options.get('__joint__', {}).get('editing_profile', '')).strip()
        witness = (saved_input or {}).get('physical_feasibility')
        if editing_profile == 'deterministic_quick_cut_v1':
            actual = arrange_deterministic_quick_cut(slots, visual_options, decisions, options_by_slot, duration_hints=(saved_input or {}).get('shortlist', {}).get('slots'))
        elif isinstance(witness, dict) and witness.get('proof') == 'compiled_visible_timeline':
            actual = _materialize_bound_framing(witness, decisions, options_by_slot)
        else:
            actual = solve_overlay_arrangement(slots, visual_options, decisions, options_by_slot)
    except ArrangementInfeasible as exc:
        scope = exc.certificate.get('affected_anchors', {})
        if not scope:
            raise StageContractError(str(exc)) from exc
        if not _arrangement_repair_scope(exc.certificate) and gap_record_path is not None and gap_record_path.is_file():
            record = read_json(gap_record_path)
            if record.get('result') != model_result:
                raise StageContractError('REDACTED_551') from exc
            record['arrangement_failure'] = copy.deepcopy(exc.certificate)
            write_json_batch({gap_record_path: record}, allowed_root=gap_record_path.parent)
        _raise_visual_selection_gap(_arrangement_selection_gap(exc), model_result, gap_record_path)
    except ValueError as exc:
        raise StageContractError(str(exc)) from exc
    import hashlib
    selected_slots = {}
    visual_rate_authorizations = visual_options.get('__joint__', {}).get('input_binding', {}).get('visual_playback_rate_authorizations', {})
    for slot in slots:
        actual[slot] = apply_visual_playback_rate_multiplier(actual[slot], visual_rate_authorizations.get(slot))
        visual_options[slot]['options'] = actual[slot]
        selected_slots[slot] = {'visual_sequence_id': f'{slot}REDACTED_552', 'visual_option_ids': [row['visual_option_id'] for row in actual[slot]]}
        for anchor_id, decision in decisions[slot].items():
            selected_ids = list(decision.get('selected_visual_candidate_ids', []))
            selected_counts = Counter(selected_ids)
            actual_counts: Counter[str] = Counter()
            for row in actual[slot]:
                if anchor_id not in row.get('semantic_anchor_ids', []):
                    continue
                cid = row['visual_candidate_id']
                actual_counts[cid] += 1
                if actual_counts[cid] > selected_counts[cid]:
                    selected_ids.append(cid)
            decision['selected_visual_candidate_ids'] = selected_ids
    identity = hashlib.sha256(json.dumps(selected_slots, sort_keys=True).encode()).hexdigest()[:16]
    return ({'semantic_projection_id': 'REDACTED_553' + identity, 'slots': selected_slots}, decisions)

def compile_selected_visual_options(slots: list[str], visual_options: dict[str, dict[str, Any]], model_result: dict[str, Any], *, result_record_path: Path | None=None, resolved_selection: tuple[dict[str, Any], dict[str, dict[str, dict[str, Any]]]] | None=None) -> dict[str, dict[str, Any]]:
    summaries = model_result.get('slot_selection_summaries', {})
    selected_bundle, decisions = resolved_selection or resolve_semantic_visual_selection(slots, visual_options, model_result, result_record_path=result_record_path)
    artifacts: dict[str, dict[str, Any]] = {}
    for slot in slots:
        catalog = visual_options[slot]
        summary = str(summaries.get(slot, '')).strip()
        selected = selected_bundle.get('slots', {}).get(slot, {}).get('visual_option_ids')
        if not isinstance(selected, list) or not selected:
            raise StageContractError(f'{slot}REDACTED_554')
        option_by_id = {str(option.get('visual_option_id', '')): option for option in catalog.get('options', []) if isinstance(option, dict)}
        spans: list[dict[str, Any]] = []
        for index, option_id in enumerate(selected):
            option = option_by_id.get(str(option_id))
            if not isinstance(option, dict):
                raise StageContractError(f'{slot}REDACTED_555{option_id}')
            if option.get('preserved_spans'):
                for member in option['preserved_spans']:
                    left = max(int(option['timeline_start_us']), int(member['timeline_start_us']))
                    right = min(int(option['timeline_end_us']), int(member['timeline_end_us']))
                    if left < right:
                        mapping = slice_source_timeline_mapping(member, left, right)
                        spans.append({**copy.deepcopy(member), **mapping, 'visual_span_id': f"{member['visual_span_id']}REDACTED_556{index}", 'source_timeline_mapping': mapping, 'preserved_visual': not bool(option.get('preserved_reframe')), **({'preserved_reframe': True} if option.get('preserved_reframe') else {})})
                continue
            relations = [decisions[slot][anchor_id]['transition_intent'] for anchor_id in option.get('semantic_anchor_ids', []) if anchor_id in decisions[slot]]
            choice_reasons = [decisions[slot][anchor_id]['selection_reason'] for anchor_id in option.get('semantic_anchor_ids', []) if anchor_id in decisions[slot] and str(option.get('visual_candidate_id', '')) in decisions[slot][anchor_id]['selected_visual_candidate_ids']]
            lower_parts = option.get('canonical_lower_parts')
            span_parts = [part for part in lower_parts if isinstance(part, dict)] if isinstance(lower_parts, list) and lower_parts else [None]
            for part_index, part in enumerate(span_parts, start=1):
                spans.append({'visual_span_id': (f'{slot}REDACTED_557{index + 1:02d}' if catalog.get('visual_revision') else f'{slot}REDACTED_467{index + 1:02d}') + (f'REDACTED_483{part_index:02d}' if part is not None else ''), 'timeline_start_us': int(part['timeline_start_us'] if part is not None else option['timeline_start_us']), 'timeline_end_us': int(part['timeline_end_us'] if part is not None else option['timeline_end_us']), 'visual_purpose': str(option['visual_purpose']), 'visual_candidate_id': str(part.get('visual_candidate_id', option['visual_candidate_id']) if part is not None else option['visual_candidate_id']), 'visual_support_id': str(part.get('visual_support_id', option['visual_support_id']) if part is not None else option['visual_support_id']), 'source_start_us': int(part['source_start_us'] if part is not None else option['source_start_us']), 'source_end_us': int(part['source_end_us'] if part is not None else option['source_end_us']), 'canonical_lower_carrier': part is not None and str(part.get('carrier_kind', '')) in {'original_event_carrier', 'tts_hidden_carrier', 'voiceover_hidden_carrier', 'original_picture_gap_carrier'} or str(option.get('source_slice_basis', '')).startswith('REDACTED_22'), 'playback_instance_id': str(option.get('playback_instance_id', '')), 'broll_content_priority': int(option.get('broll_content_priority', 3)), 'broll_content_class': str(option.get('broll_content_class', '')), 'semantic_unit': str(option.get('semantic_text', '')), 'semantic_anchor_ids': copy.deepcopy(option.get('semantic_anchor_ids', [])), 'multi_dish_fast_cut': option.get('multi_dish_fast_cut') is True, 'REDACTED_64': option.get('REDACTED_64') is True, 'selection_reason': 'REDACTED_524'.join([*choice_reasons, *relations, summary]), 'framing_mode': 'smart_portrait_reframe', 'composition': copy.deepcopy(option.get('composition')), 'clip_settings': {'scale_x': option['composition']['scale'], 'scale_y': option['composition']['scale'], 'transform_x': option['composition']['transform_x'], 'transform_y': option['composition']['transform_y']} if isinstance(option.get('composition'), dict) else {}, 'framing_reason': option['composition']['subject'] if isinstance(option.get('composition'), dict) else 'REDACTED_558', 'boundary_review': str(part.get('carrier_kind', '')) if part is not None and str(part.get('carrier_kind', '')) in {'original_event_carrier', 'tts_hidden_carrier', 'voiceover_hidden_carrier', 'original_picture_gap_carrier'} else 'direct_semantic_candidate_projection'})
        artifacts[slot] = {'spans': spans}
    return artifacts

def _bind_reiyo_packaging_aliases(package_root, plan, decision, source_options):
    requested = list(decision.get('demonstrations', []))
    requested += [item for sequence in decision.get('attempt_sequences', []) for item in sequence.get('items', [])]
    requested += [row for row in decision.get('events', []) if row.get('kind') in {'food_showcase', 'cooking_action'}]
    ids = {row['visual_candidate_id'] for row in requested}
    groups = {}
    for option in source_options:
        if str(option.get('source_slice_basis', '')).startswith('REDACTED_22'):
            continue
        source_id = str(option.get('source_id', ''))
        if not source_id:
            continue
        path = str((package_root / source_id).resolve()).casefold()
        key = (path, int(option['source_start_us']), int(option['source_end_us']))
        groups.setdefault(key, set()).add(option['visual_candidate_id'])
    bindings = []
    for span in plan.get('visual_program', {}).get('spans', []):
        path = str(Path(span.get('source_path', span.get('path', ''))).resolve()).casefold()
        selected = span.get('visual_candidate_id')
        for (source, left, right), aliases in groups.items():
            if source != path or selected not in aliases or (not left <= span['source_start_us'] < span['source_end_us'] <= right):
                continue
            for requested_id in sorted((aliases & ids) - {selected}):
                bindings.append({'requested_candidate_id': requested_id, 'selected_candidate_id': selected, 'visual_span_id': span['visual_span_id'], 'source_path': path, 'source_start_us': span['source_start_us'], 'source_end_us': span['source_end_us'], 'timeline_start_us': span['timeline_start_us'], 'timeline_end_us': span['timeline_end_us'], 'inspected_source_range': [left, right]})
    plan.setdefault('packaging', {})['visual_alias_bindings'] = bindings

def _keep_showcase_full(plan, document, starts):
    perf = plan['packaging']['performance']
    prior = copy.deepcopy(perf['decision'])
    matched = [row for row in prior['events'] if row.get('kind') == 'food_showcase' and row.get('start_anchor') in starts]
    if sorted((row['start_anchor'] for row in matched)) != sorted(set(starts)) or any((row.get('sound_id') != 'none' or row.get('promote_captions') or row.get('punchline') for row in matched)):
        raise StageContractError('REDACTED_559')
    prior['events'] = [row for row in prior['events'] if row not in matched]
    revised = compile_reiyo_expression(copy.deepcopy(plan), document, prior, perf['sound_catalog'])
    current = revised['packaging']['performance']
    if current.get('final_visibility_normalizations') or any((current.get(key) != perf.get(key) for key in ('punchlines', 'voice_effects', 'caption_clock', 'promotions', 'titles'))):
        raise StageContractError('REDACTED_560')
    plan['packaging']['performance'] = current

def _insert_spoken_lead(plan, materials, package_root, request):
    from scripts.material_source import visual_support_source_ranges
    fields = request.split(':')
    if len(fields) != 6 or not all((x.isdecimal() for x in fields[4:])):
        raise StageContractError('REDACTED_561')
    _, target, anchor, donor, left, right = fields
    lo, hi = (int(left), int(right))
    prog, audio = (plan['visual_program'], plan['audio_program'])
    spans = prog['spans']

    def find_one(rows, key, value):
        matches = [x for x in rows if x.get(key) == value]
        if len(matches) != 1:
            raise StageContractError('REDACTED_562' + value)
        return matches[0]
    dst = find_one(spans, 'visual_span_id', target)
    src = copy.deepcopy(find_one(spans, 'visual_span_id', donor))
    words = audio['semantic_time_anchors']
    second = find_one(words, 'anchor_id', anchor)
    i = words.index(second)
    first = words[i - 1]
    a, b, c = (dst['timeline_start_us'], second['timeline_start_us'], dst['timeline_end_us'])
    if not (i and first['timeline_start_us'] <= a < first['timeline_end_us'] == b and (b < c <= second['timeline_end_us']) and (min(b - a, c - b) >= 800000) and (first['event_id'] == second['event_id']) and (second['voice_mode'] == 'tts') and (b == second['spoken_start_us']) and ('word_position' in second['timing_source']) and (prog.get('visual_layout') == 'single_track') and all((s['audio_policy'] == 'mute' and s['role'] == 'proof' and (s['supports_delivery_event_ids'] == [second['event_id']]) and (s['supports_audio_segment_ids'] == dst['supports_audio_segment_ids']) and (not s.get('picture_windows')) for s in (src, dst))) and (not prog.get('privacy_effects')) and (donor != target)):
        raise StageContractError('REDACTED_563')
    candidate = find_one(materials['visual_candidates'], 'candidate_id', src['visual_candidate_id'])
    support = find_one(candidate['evidence_support'], 'support_id', src['visual_support_id'])
    path = Path(src['source_path']).resolve()
    if not (path.is_relative_to(package_root.resolve()) and path == (package_root / candidate['source_id']).resolve() and (support['level'] == 'direct') and (candidate['source_start_us'] <= lo < hi <= candidate['source_end_us']) and any((x <= lo < hi <= y for x, y in visual_support_source_ranges(support))) and (not any((Path(s['source_path']).resolve() == path and s['source_start_us'] < hi and (lo < s['source_end_us']) for s in spans)))):
        raise StageContractError('REDACTED_564')

    def fit(s, start, end, x, y, phrase):
        rate = round((y - x) / (end - start), 9)
        if not 0.3 <= rate <= 2:
            raise StageContractError('REDACTED_565')
        s.update(timeline_start_us=start, timeline_end_us=end, source_start_us=x, source_end_us=y, playback_rate=rate, semantic_unit=phrase['text'])
        s['source_timeline_mapping'] = {k: s[k] for k in s['source_timeline_mapping']}
    fit(src, a, b, lo, hi, first)
    fit(dst, b, c, dst['source_start_us'], dst['source_end_us'], second)
    src['visual_span_id'] = target + 'REDACTED_566'
    src['selection_reason'] = 'REDACTED_567' + candidate['candidate_id']
    spans.insert(spans.index(dst), src)
    validate_visual_program(prog, audio)

def _reviewed_sequence(plan, package_root, materials, key):
    import hashlib
    import json
    from scripts.aheng_shot_allocator import independent_visual_allowed
    from scripts.material_source import visual_support_source_ranges
    from scripts.visual_framing import apply_static_reframing, composition_covers_source
    if len(key) != 64 or any((c not in 'REDACTED_568' for c in key)):
        raise StageContractError('REDACTED_569')
    raw = (package_root / 'QA' / 'REDACTED_570' / (key + 'REDACTED_85')).read_bytes()
    if hashlib.sha256(raw).hexdigest() != key:
        raise StageContractError('REDACTED_571')
    request = json.loads(raw).get('reviewed_sequence')
    if request is None:
        return
    v = plan['visual_program']
    old = v['spans']
    audio = plan['audio_program']
    digest = hashlib.sha256(json.dumps(old, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if not (request['baseline'] == digest and v['visual_layout'] == 'single_track' and (not v.get('privacy_effects')) and (len(audio['segments']) == 1) and all((s['role'] == 'proof' and s['audio_policy'] == 'mute' and (not s.get('picture_windows')) and (not s.get('canonical_lower_carrier')) and (s['source_path'] == s['path']) and (s['supports_audio_segment_ids'] == old[0]['supports_audio_segment_ids']) and (s['supports_delivery_event_ids'] == old[0]['supports_delivery_event_ids']) for s in old))):
        raise StageContractError('REDACTED_572')
    candidates = {c['candidate_id']: c for c in materials['visual_candidates']}
    new = []
    recolor = []
    start = 0
    for row in request['takes']:
        end = row['until_us']
        s = copy.deepcopy(old[row['base_index']])
        lo, hi = (row['in_us'], row['out_us'])
        c = candidates[row['candidate']]
        path = (package_root / c['source_id']).resolve()
        support = next((u for u in c['evidence_support'] if u['support_id'] == row['support'] and u['level'] == 'direct' and any((a <= lo < hi <= b for a, b in visual_support_source_ranges(u)))), None)
        if not (support and independent_visual_allowed(c) and path.is_relative_to(package_root.resolve()) and path.is_file() and (c['source_start_us'] <= lo < hi <= c['source_end_us']) and ('proof' in c['allowed_roles']) and (start < end <= v['duration_us']) and (0.3 <= (hi - lo) / (end - start) <= 1.1) and (not any((Path(t['source_path']).resolve() == path and t['source_start_us'] < hi and (t['source_end_us'] > lo) for t in new)))):
            raise StageContractError('REDACTED_573' + row['candidate'])
        if c['candidate_id'] != s['visual_candidate_id']:
            subject = s['framing']['subject']
            food = c['content_focus'] == 'food_or_preparation_action' and c['face_visibility'] == 'not_visible_in_observation' and (subject == 'food_or_preparation_action') and ('crop' in row)
            people = c['content_focus'] == 'person_or_face' and c['face_visibility'] == 'visible' and (subject == 'question_answer_or_real_reaction') and (s['framing']['face_policy'] == 'allow') and ('crop' not in row) and (not s.get('framing_keyframes'))
            if not ((people or food) and c['usability'] in ('primary', 'supporting') and (c['privacy_review']['contact_result'] == 'clear') and (not s['text_safety']['regions'])):
                raise StageContractError('REDACTED_574' + row['candidate'])
            s.update(source_path=str(path), path=str(path), visual_candidate_id=c['candidate_id'], visual_support_id=support['support_id'], shot_family_id=c['shot_family_id'], source_dimensions=copy.deepcopy(c['source_dimensions']), proof_tags=copy.deepcopy(c['proof_tags']), visible_evidence=support['visible_evidence'])
            s.pop('identity_anchor', None)
        elif not (Path(s['source_path']).resolve() == path and s['visual_support_id'] == support['support_id'] and (s['source_start_us'] <= lo < hi <= s['source_end_us'])):
            raise StageContractError('REDACTED_575')
        if 'crop' in row:
            s.pop('framing_keyframes', None)
            z, x, y = row['crop']
            comp = dict(scale=z, transform_x=x, transform_y=y, subject=s['framing']['subject'], face_policy=s['framing']['face_policy'])
            if not (1 <= z <= 1.6 and comp['subject'] == 'food_or_preparation_action' and composition_covers_source(comp, s['source_dimensions'])):
                raise StageContractError('REDACTED_576')
            apply_static_reframing(s, comp)
        elif s.get('framing_keyframes') and (start != s['timeline_start_us'] or end != s['timeline_end_us']):
            raise StageContractError('REDACTED_577')
        s.update(visual_span_id=s['visual_span_id'] if row.get('preserved') else old[0]['visual_span_id'] + 'REDACTED_578' + str(len(new) + 1), timeline_start_us=start, timeline_end_us=end, source_start_us=lo, source_end_us=hi, playback_rate=round((hi - lo) / (end - start), 9), selection_reason=row['reason'], semantic_unit=''.join((w['text'] for w in audio['semantic_time_anchors'] if w['timeline_start_us'] < end and w['timeline_end_us'] > start)))
        base = old[row['base_index']]
        if any((s.get(f) != base.get(f) for f in ('visual_candidate_id', 'source_path', 'source_start_us', 'source_end_us'))):
            recolor.append(s['visual_span_id'])
        s['source_timeline_mapping'] = {k: s[k] for k in s['source_timeline_mapping']}
        new.append(s)
        start = end
    if start != v['duration_us']:
        raise StageContractError('REDACTED_579')
    v['spans'] = new
    validate_visual_program(v, audio)
    ids = {s['visual_span_id'] for s in new}
    for node in plan['nodes']:
        if len(plan['nodes']) != 1:
            raise StageContractError('REDACTED_580')

        def at(t):
            return next((x for x in new if x['timeline_start_us'] <= t < x['timeline_end_us']))
        anchors = {w['anchor_id']: w for w in audio['semantic_time_anchors']}
        for intent in node.get('editing_shot_intents', []):
            w = anchors[intent['semantic_anchor_id']]
            view = at(w['timeline_start_us'])
            intent.update(visual_span_id=view['visual_span_id'], visible_evidence=view['visible_evidence'], expression_evidence=view['selection_reason'])
        for binding in node.get('editing_material_bindings', []):
            if binding['timing_basis'] in ('semantic_anchor', 'visible_span_start'):
                binding['visual_span_id'] = at(binding['anchor_offset_us'])['visual_span_id']
        for field in ('editing_framing_curves', 'editing_picture_fades', 'editing_color_curves'):
            if field in node:
                node[field] = [r for r in node[field] if r['visual_span_id'] in ids]
        for fade in node.get('editing_picture_fades', []):
            if fade['fade_out_us'] and fade['visual_span_id'] != new[-1]['visual_span_id']:
                raise StageContractError('REDACTED_581')
    review = plan['packaging']['performance']['decision'].get('punchline_review', {})
    for choice in review.get('candidates', []):
        links = choice['evidence_ids']
        for i, value in enumerate(links):
            if value.startswith('REDACTED_582') and value[8:] not in ids:
                original = next((t for t in old if t['visual_span_id'] == value[8:]))
                midpoint = (original['timeline_start_us'] + original['timeline_end_us']) // 2
                replacement = at(midpoint)
                if original['framing']['subject'] != replacement['framing']['subject']:
                    raise StageContractError('REDACTED_583')
                links[i] = 'REDACTED_582' + replacement['visual_span_id']
        choice['evidence_ids'] = list(dict.fromkeys(links))
    refresh_visual_editing_bindings(plan['nodes'], audio, v)
    return recolor

def _refresh_reviewed_color(root, slot, program, changed, materials, policy):
    if not changed or not policy:
        return
    from scripts.reference_color import prepare_color_programs
    selected = set(changed)
    before = [s for s in program['spans'] if s['visual_span_id'] in selected]
    goal = next((s['color_grade']['creative_goal'] for s in before if s.get('color_grade', {}).get('creative_goal')), {})
    for span in before:
        grade = span.get('color_grade', {})
        span['color_grade'] = {'keyframes': grade['keyframes']} if grade.get('keyframes') else {}
    prepare_color_programs(root, {slot: program}, materials, policy, revision_span_ids={slot: changed}, creative_goals={slot: goal})
    if any((not span.get('color_grade', {}).get('lighting_group') for span in before)):
        raise StageContractError('REDACTED_584')

def _covered_visual_repair(plan, package_root, constraints, windows):
    import hashlib
    keys = [str(v).split(':', 1)[1] for v in constraints if str(v).startswith('REDACTED_507')]
    if len(keys) != 1 or len(keys[0]) != 64 or any((c not in 'REDACTED_568' for c in keys[0])):
        return False
    raw = (Path(package_root) / 'QA' / 'REDACTED_570' / (keys[0] + 'REDACTED_85')).read_bytes()
    if hashlib.sha256(raw).hexdigest() != keys[0]:
        raise StageContractError('REDACTED_585')
    request = json.loads(raw)
    clock = plan['packaging']['performance']['caption_clock']
    start = 0
    reviewed = []
    for row in request['cues']:
        end = row['stop']
        if not start < end <= len(clock):
            return False
        if row.get('expression', {}).get('reviewed') and row.get('effect') and row.get('sound') and row.get('word') and (row['word'] in row['sentence']):
            reviewed.append((clock[start]['start_us'], clock[end - 1]['end_us']))
        start = end
    return bool(request.get('expression_model') and windows and (start == len(clock)) and all((any((a <= lo < hi <= b for a, b in reviewed)) for lo, hi in windows)))

def _repair_changed_visual_expression(plan, document, repair_author, *, reviewed=None):
    packaging = plan.get('packaging', {})
    performance = packaging.get('performance', {})
    prior = performance.get('decision') if isinstance(performance, dict) else None
    if not isinstance(prior, dict) or prior.get('method') != 'reiyo_expression_v1':
        return plan
    catalog = performance.get('sound_catalog', {})
    probe = compile_reiyo_expression(copy.deepcopy(plan), document, copy.deepcopy(prior), catalog)
    missing = probe.get('packaging', {}).get('performance', {}).get('final_visibility_normalizations', [])
    if not missing:
        return plan
    conditions = execution_packaging_conditions(document, plan)['expression']
    anchors = {row['id']: row for row in conditions['anchors']}

    def interval(row):
        return (int(anchors[row['start_anchor']]['start_us']), int(anchors[row['end_anchor']]['end_us']))
    old_events = prior.get('events', [])
    missing_indices = {int(row['event_index']) for row in missing}
    ordered_missing = sorted(missing_indices)
    windows = [interval(old_events[index]) for index in ordered_missing]
    kept = [copy.deepcopy(row) for index, row in enumerate(old_events) if index not in missing_indices]
    context = {'prior_decision': copy.deepcopy(prior), 'affected_events': copy.deepcopy(missing), 'affected_windows_us': [list(window) for window in windows]}
    covered = bool(reviewed and reviewed(windows))
    fresh = {'events': []} if covered else repair_author(plan, document, context)
    if not isinstance(fresh, dict) or not isinstance(fresh.get('events'), list):
        raise StageContractError('REDACTED_586')
    missing_resources = _actionable_packaging_missing_resources(fresh)
    if missing_resources:
        raise StageContractError('REDACTED_587' + str(missing_resources))
    replacements = {index: [] for index in ordered_missing}
    for row in fresh['events']:
        if row in kept:
            continue
        left, right = interval(row)
        for index, (a, b) in zip(ordered_missing, windows):
            if a <= left < right <= b:
                replacements[index].append(copy.deepcopy(row))
                break
    revised = copy.deepcopy(prior)
    revised['events'] = [replacement for index, row in enumerate(old_events) for replacement in (replacements[index] if index in missing_indices else [copy.deepcopy(row)])]
    compiled = compile_reiyo_expression(copy.deepcopy(plan), document, revised, catalog)
    still_missing = compiled.get('packaging', {}).get('performance', {}).get('final_visibility_normalizations', [])
    if still_missing:
        raise StageContractError('REDACTED_588')
    compiled['packaging']['visual_repair'] = {'affected_events': copy.deepcopy(missing), **({'replacement_track': 'sentence_accents'} if covered else {}), 'replacement_event_count': sum((len(rows) for rows in replacements.values())), 'preserved_event_count': len(kept), 'actual_listening': False}
    return compiled

def compile_forward_plan_bundle(package_root: Path, package_name: str, slots: list[str], template: dict[str, Any], visual_options: dict[str, dict[str, Any]], model_result: dict[str, Any], *, content_chain: tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]], audio_programs: dict[str, dict[str, Any]], nodes_by_slot: dict[str, list[dict[str, Any]]], python_dependencies: dict[str, Any], resolved_selection: tuple[dict[str, Any], dict[str, dict[str, dict[str, Any]]]] | None=None, expression_author=None, expression_repair_author=None, packaging_timeout_seconds: int=600) -> dict[str, Any]:
    model_record_path = package_root / 'REDACTED_83' / 'execution-model-result.json'
    model_record = {}
    if model_record_path.is_file():
        model_record = read_json(model_record_path)
        visual_requirement = model_record.get('semantic_request', {}).get('current_visual_requirement', {})
        if model_record.get('result') == model_result and isinstance(visual_requirement, dict):
            template = copy.deepcopy(template)
            template.setdefault('authoring_request', {})['visual_requirement'] = copy.deepcopy(visual_requirement)
            visual_contract = visual_requirement.get('visual_contract', {})
            template['authoring_request']['food_action_scene_majority'] = bool(visual_contract.get('food_action_scene_majority', False)) if isinstance(visual_contract, dict) else False
    needs_aliases = expression_author is None and any((isinstance(value, dict) and (value.get('demonstrations') or value.get('attempt_sequences') or any((row.get('kind') in {'food_showcase', 'cooking_action'} for row in value.get('events', [])))) for value in model_result.get('slot_packaging', {}).values()))
    packaging_source_options = {}
    if needs_aliases:
        paired = model_record
        arrangement = paired.get('arrangement_input', {})
        if paired.get('result') == model_result and arrangement.get('input_binding') == visual_options.get('__joint__', {}).get('input_binding') and arrangement.get('binding_options'):
            packaging_source_options = copy.deepcopy(arrangement['binding_options'])
        else:
            packaging_source_options = visual_candidate_pool(slots, visual_options)
    final_selection = resolved_selection or resolve_semantic_visual_selection(slots, visual_options, model_result, result_record_path=package_root / 'REDACTED_83' / 'execution-model-result.json')
    artifacts = compile_selected_visual_options(slots, visual_options, model_result, resolved_selection=final_selection, result_record_path=package_root / 'REDACTED_83' / 'execution-model-result.json')
    try:
        bundle = _compile_final_model_artifacts(package_root, package_name, slots, template, artifacts, visual_options, content_chain=content_chain, audio_programs=audio_programs, nodes_by_slot=nodes_by_slot, python_dependencies=python_dependencies, packaging_timeout_seconds=packaging_timeout_seconds)
    except VisualSelectionGap as exc:
        _raise_visual_selection_gap(exc, model_result, package_root / 'REDACTED_83' / 'execution-model-result.json')
    except ExecutionCompileDefect as exc:
        raise StageContractError('REDACTED_589' + str(exc)) from exc
    copies = content_chain[2]
    preserved_visual_slots: set[str] = set()
    for slot in slots:
        plan = bundle['artifacts'][slot]
        prior = python_dependencies.get('prior_visual_plans', {}).get(slot)
        if prior is not None:
            if plan['audio_program'] != prior['audio_program']:
                raise StageContractError(f'{slot}REDACTED_590')
            current_bgm = copy.deepcopy(plan.get('packaging', {}).get('bgm', []))
            operation_id = str(current_operation_for_package(package_root).get('operation_id', ''))
            reauthor_native_packaging = bool(_native_packaging_rejection(package_root, slot, operation_id))
            for field in ('rhythm', 'captions', 'nodes', 'mix', 'packaging', 'audio_program'):
                if reauthor_native_packaging and field in ('nodes', 'packaging'):
                    continue
                plan[field] = copy.deepcopy(prior[field])
            if reauthor_native_packaging:
                for key in ('cover', 'outro', 'outro_omission'):
                    if key in prior['packaging']:
                        plan['packaging'][key] = copy.deepcopy(prior['packaging'][key])
            plan.setdefault('packaging', {})['bgm'] = current_bgm
            project_identity = {key: plan['project'][key] for key in ('name', 'execution_revision', 'visual_layout')}
            if plan['project'].get('packaging_landing_targets'):
                project_identity['packaging_landing_targets'] = plan['project']['packaging_landing_targets']
            if plan['project'].get('cloud_cut_operation_id'):
                project_identity['cloud_cut_operation_id'] = plan['project']['cloud_cut_operation_id']
            plan['project'] = {**copy.deepcopy(prior['project']), **project_identity}
            if not visual_options[slot]['semantic_time_anchors']:
                if not reauthor_native_packaging:
                    plan['visual_program'] = copy.deepcopy(prior['visual_program'])
                preserved_visual_slots.add(slot)
            visual_changed = plan['visual_program'] != prior['visual_program']
            if visual_changed or reauthor_native_packaging:
                plan['project'].pop('preserved_outro_source', None)
            if visual_changed and (not reauthor_native_packaging):
                old_pictures = {'REDACTED_582' + r['visual_span_id']: r for r in prior['visual_program']['spans']}
                live_pictures = {'REDACTED_582' + r['visual_span_id']: r for r in plan['visual_program']['spans']}
                review = plan['packaging'].get('performance', {}).get('decision', {}).get('punchline_review', {})
                for candidate in review.get('candidates', []):
                    ids = candidate.get('evidence_ids', [])
                    if candidate.get('selected') is False and any((i.startswith('REDACTED_591') for i in ids)):
                        candidate['evidence_ids'] = [i for i in ids if i not in old_pictures or old_pictures[i] == live_pictures.get(i)]
            _project_subtitle_display(plan, copies[slot], slot, reconcile_demonstrations=visual_changed)
            prior_performance = prior.get('packaging', {}).get('performance', {})
            if reauthor_native_packaging and prior_performance.get('method') == 'reiyo_expression_v1':
                performance = copy.deepcopy(prior_performance)
                plan['packaging']['performance'] = performance
                decision = copy.deepcopy(model_result.get('slot_packaging', {}).get(slot) or performance['decision'])
                decision['packaging_profile'] = prior_performance.get('packaging_profile', prior_performance.get('decision', {}).get('packaging_profile', 'dense'))
                compile_reiyo_expression(plan, copies[slot], decision, performance['sound_catalog'])
            else:
                compile_copy_overlays(plan, copies[slot])
            if expression_repair_author is not None and plan['visual_program'] != prior['visual_program']:
                repaired = _repair_changed_visual_expression(plan, copies[slot], lambda repair_plan, document, context: expression_repair_author(slot, repair_plan, document, context))
                if repaired is not plan:
                    plan.clear()
                    plan.update(repaired)
            continue
        if prior is None:
            if plan.get('project', {}).get('no_narration') is True:
                continue
            packaging = expression_author(slot, plan, copies[slot]) if expression_author is not None else model_result.get('slot_packaging', {}).get(slot)
            if not isinstance(packaging, (list, dict)):
                raise StageContractError(f'{slot}REDACTED_592')
            if isinstance(packaging, dict):
                _bind_reiyo_packaging_aliases(package_root, plan, packaging, packaging_source_options.get(slot, []))
            compiled_packaging_plan = validate_execution_packaging(copies[slot], packaging, plan)
            if compiled_packaging_plan is not None:
                plan.clear()
                plan.update(compiled_packaging_plan)
            plan_packaging = plan.setdefault('packaging', {})
            plan_packaging['readable_template_capacity'] = sum((int(node.get('voice', {}).get('duration_us', 0)) // VIP_MIN_READABLE_US for node in plan.get('nodes', []) if node.get('voice', {}).get('mode') != 'location_sound'))
            from scripts.jianying.plan_builder import select_reference_titles
            select_reference_titles(plan)
            from scripts.aheng_action_foley import select_action_sound
            select_action_sound(plan)
    _validate_plan_documents(package_root, package_name, slots, bundle['artifacts'], content_chain=content_chain, allocation=python_dependencies.get('allocation'), visual_eligibility=_visual_option_eligibility(slots, visual_options, materials=content_chain[0], audio_programs=audio_programs), recover_committed_slots=preserved_visual_slots)
    return bundle

def _final_visibility_compile_defects(slots: list[str], visual_programs: dict[str, dict[str, Any]], audio_programs: dict[str, dict[str, Any]], saved_artifacts: dict[str, Any]) -> list[dict[str, Any]]:
    contract = visible_shot_duration_contract()
    defects: list[dict[str, Any]] = []
    for slot in slots:
        program = visual_programs[slot]
        spans = [row for row in program.get('spans', []) if isinstance(row, dict)]
        span_by_id = {str(row.get('visual_span_id', '')): row for row in spans if str(row.get('visual_span_id', ''))}
        exposure = visible_roll_exposure({'visual_program': program})
        for interval in exposure.get('visible_intervals', []):
            duration = int(interval.get('duration_us', 0))
            start = int(interval.get('timeline_start_us', -1))
            end = int(interval.get('timeline_end_us', -1))
            role = str(interval.get('role', ''))
            visual_id = str(interval.get('visual_id', ''))
            members = visible_interval_members(interval, span_by_id)
            accepted_minimum = contract['hard_min_us']
            if accepted_minimum <= duration and (contract['hard_max_us'] is None or duration <= contract['hard_max_us']):
                continue
            fixed = members if role == 'speaker_anchor' else []
            upper = [row for row in spans if row.get('role') != 'speaker_anchor']
            left = next((row for row in reversed(upper) if int(row.get('timeline_end_us', -1)) == start), None)
            right = next((row for row in upper if int(row.get('timeline_start_us', -1)) == end), None)
            editable = [str(row.get('visual_span_id', '')) for row in (left, right) if isinstance(row, dict) and str(row.get('visual_span_id', ''))]
            if role != 'speaker_anchor' and visual_id:
                editable = [row['visual_span_id'] for row in members]
            defects.append({'slot': slot, 'code': 'visible_aroll_below_accepted_min' if role == 'speaker_anchor' and duration < contract['hard_min_us'] else 'visible_aroll_above_accepted_max' if role == 'speaker_anchor' else 'visible_broll_below_accepted_min' if duration < accepted_minimum else 'visible_broll_above_accepted_max', 'timeline_start_us': start, 'timeline_end_us': end, 'actual_duration_us': duration, 'hard_min_us': accepted_minimum, 'hard_max_us': contract['hard_max_us'], 'affected_fixed_aroll_interval': {'visual_span_ids': [row['visual_span_id'] for row in fixed], 'timeline_start_us': start, 'timeline_end_us': end, 'delivery_event_ids': list(dict.fromkeys((event for row in fixed for event in row.get('supports_delivery_event_ids', []))))} if fixed else None, 'editable_visual_span_ids': editable, 'left_neighbor_visual_span_id': left.get('visual_span_id') if isinstance(left, dict) else None, 'right_neighbor_visual_span_id': right.get('visual_span_id') if isinstance(right, dict) else None, 'saved_artifact_identity': {'slot': slot, 'audio_duration_us': int(audio_programs[slot]['duration_us']), 'span_count': len(saved_artifacts.get(slot, {}).get('spans', [])), 'visual_span_ids': [str(row.get('visual_span_id', '')) for row in saved_artifacts.get(slot, {}).get('spans', []) if isinstance(row, dict)]}})
    return defects

def _food_action_scene_majority_requested(template: dict[str, Any]) -> bool:
    request = template.get('authoring_request', {})
    if not isinstance(request, dict):
        return False
    return request.get('food_action_scene_majority') is True

def _visible_food_action_subject(row: dict[str, Any]) -> bool:
    composition = row.get('composition') or row.get('framing') or {}
    if composition:
        return composition.get('subject') == 'food_or_preparation_action' and composition.get('face_policy') == 'forbid'
    return str(row.get('broll_content_class', '')) == 'food_or_dish_action'

def _final_visibility_food_action_majority_gap(slot: str, visual_program: dict[str, Any], selected_artifact: dict[str, Any], visual_options: dict[str, dict[str, Any]], audio_program: dict[str, Any]) -> VisualSelectionGap | None:
    selected_spans = {str(row.get('visual_span_id', '')): row for row in selected_artifact.get('spans', []) if isinstance(row, dict)}
    food_selected_anchor_ids = {str(anchor_id) for row in selected_artifact.get('spans', []) if isinstance(row, dict) and _visible_food_action_subject(row) for anchor_id in row.get('semantic_anchor_ids', []) if str(anchor_id)}
    intervals = sorted(visible_roll_exposure({'visual_program': visual_program}).get('visible_intervals', []), key=lambda row: (int(row.get('timeline_start_us', -1)), int(row.get('timeline_end_us', -1))))
    is_food_action = _visible_food_action_subject
    physical_spans = {row['visual_span_id']: row for row in visual_program['spans']}
    visible_rows = [(interval, visible_interval_members(interval, physical_spans)) for interval in intervals]

    def duration(interval):
        return max(0, int(interval['timeline_end_us']) - int(interval['timeline_start_us']))
    food_duration_us = sum((duration(interval) for interval, members in visible_rows if members and all((is_food_action(row) for row in members))))
    other_duration_us = sum((duration(interval) for interval, _members in visible_rows)) - food_duration_us
    if food_duration_us > other_duration_us:
        return None
    slot_options = visual_candidate_pool([slot], {slot: visual_options[slot], '__joint__': visual_options['__joint__']})[slot]
    food_available = {str(anchor_id) for option in slot_options if not str(option.get('source_slice_basis', '')).startswith('REDACTED_22') and str(option.get('broll_content_class', '')) in {'food_or_dish_action', 'food_table_or_presenter'} for anchor_id in option.get('semantic_anchor_ids', [])}
    current_identity_ids = {str(option.get('visual_candidate_id', '')) for option in slot_options if option.get('store_identity_status') == 'current'}
    anchors = {str(row.get('anchor_id', '')): row for row in visual_options[slot].get('semantic_time_anchors', []) if isinstance(row, dict)}
    tts_event_ids = {str(row.get('delivery_event_id', '')) for row in audio_program.get('segments', []) if isinstance(row, dict) and str(row.get('mode', '')) == 'tts'}
    needed_duration_us = (other_duration_us - food_duration_us) // 2 + 1

    def repairable_anchor_ids(*, tts_only: bool) -> list[str]:
        result: list[str] = []
        for interval, members in visible_rows:
            interval_start = int(interval.get('timeline_start_us', -1))
            interval_end = int(interval.get('timeline_end_us', -1))
            for member in members:
                row = selected_spans.get(member['visual_span_id'], {})
                if is_food_action(member) or str(member.get('visual_candidate_id', '')) in current_identity_ids:
                    continue
                anchor_ids = list(row.get('semantic_anchor_ids', []))
                if not anchor_ids:
                    anchor_ids = [anchor_id for anchor_id, anchor in anchors.items() if interval_start < int(anchor.get('timeline_end_us', -1)) and interval_end > int(anchor.get('timeline_start_us', -1))]
                for anchor_id in anchor_ids:
                    anchor_id = str(anchor_id)
                    anchor = anchors.get(anchor_id, {})
                    if not anchor_id or anchor_id in result or anchor_id in food_selected_anchor_ids or (anchor_id not in food_available) or (tts_only and str(anchor.get('event_id', '')) not in tts_event_ids):
                        continue
                    result.append(anchor_id)
        return result
    candidates = repairable_anchor_ids(tts_only=True)
    candidates.extend((anchor_id for anchor_id in repairable_anchor_ids(tts_only=False) if anchor_id not in candidates))
    affected, covered = ([], [])
    for anchor_id in candidates:
        affected.append(anchor_id)
        anchor = anchors[anchor_id]
        for interval, members in visible_rows:
            if members and all((is_food_action(row) for row in members)):
                continue
            left = max(int(interval['timeline_start_us']), int(anchor['timeline_start_us']))
            right = min(int(interval['timeline_end_us']), int(anchor['timeline_end_us']))
            if left < right:
                covered.append((left, right))
        merged = []
        for left, right in sorted(covered):
            if merged and left <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], right))
            else:
                merged.append((left, right))
        if sum((right - left for left, right in merged)) >= needed_duration_us:
            break
    if not affected:
        affected = [str(row.get('anchor_id', '')) for row in visual_options[slot].get('semantic_time_anchors', []) if isinstance(row, dict) and str(row.get('anchor_id', ''))][:1]
    gap = VisualSelectionGap(slot, affected, f'{slot}REDACTED_593{food_duration_us / 1000000.0:.3f}REDACTED_594{other_duration_us / 1000000.0:.3f}REDACTED_595{len(affected)}REDACTED_596')
    gap.requirements = {slot: {anchor_id: {'next_action': 'select_food_action_scene', 'required_broll_content_class': 'food_or_dish_action', 'reopen_semantics': True} for anchor_id in affected}}
    return gap

def commit_plans(package_root: Path, package_name: str, slots: list[str], bundle_path: Path, *, content_chain: tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]] | None=None, validated_bundle: dict[str, Any] | None=None) -> dict[str, Any]:
    if validated_bundle is not None:
        plans = copy.deepcopy(validated_bundle.get('artifacts', {}))
        if set(plans) != set(slots):
            raise StageContractError('REDACTED_597')
        snapshots = validated_bundle.get('workflow_inputs', {})
        for slot in slots:
            bind_stage_inputs(package_root, PHASE, plans[slot], slot, expected=snapshots.get(slot) if isinstance(snapshots, dict) else None)
    else:
        plans = _compile_plan_bundle(package_root, package_name, slots, bundle_path, content_chain=content_chain)
    paths = _plan_paths(package_root, slots)
    write_json_batch({paths[slot]: plans[slot] for slot in slots}, allowed_root=package_root / 'REDACTED_162')
    return {'ok': True, 'phase': PHASE, 'slots': slots, 'outputs': [str(paths[s]) for s in slots]}

def refresh_plan_bgm(package_root: Path, package_name: str, slots: list[str], *, before_commit=None) -> dict[str, Any]:
    try:
        from scripts.aheng_stage_contracts import assert_bgm_refresh_plan
        from scripts.jianying.plan_builder import _validate_bgm_mix_contract
    except ImportError:
        from aheng_stage_contracts import assert_bgm_refresh_plan
        from jianying.plan_builder import _validate_bgm_mix_contract
    operation = current_operation_for_package(package_root)
    if operation.get('kind') != 'finish_delivery' or operation.get('refresh_bgm') is not True or (not set(slots) <= set(operation.get('scope_slots', []))):
        raise StageContractError('REDACTED_598')
    assert_operation_running(package_root, str(operation.get('operation_id', '')))
    config = _production_config()
    plans, changed = ({}, [])
    for slot in slots:
        previous = assert_bgm_refresh_plan(package_root, slot, require_current_mix=False)
        plan = copy.deepcopy(previous)
        tracks = plan.get('packaging', {}).get('bgm', [])
        if not tracks:
            raise StageContractError(f'{slot}REDACTED_599')
        editing_receipt = plan.get('packaging', {}).get('REDACTED_92', {})
        creator_id = str(editing_receipt.get('creator_id', '')).strip()
        current_bgm_ids = [str(track.get('selection', {}).get('bgm_id', '')) for track in tracks if isinstance(track, dict)]
        creator_bgm = select_creator_bgm(config, creator_id, plan.get('nodes', []), reference_sample_id=str(editing_receipt.get('reference_sample_id', '')), excluded_ids=current_bgm_ids, stable_key=f'{package_root.resolve()}REDACTED_248{slot}REDACTED_600')
        for track in tracks:
            if creator_bgm is not None:
                track['path'] = creator_bgm['path']
                track['selection'] = copy.deepcopy(creator_bgm)
            track.update(gain_db=BGM_GAIN_DB, volume=BGM_VOLUME)
            track.pop('ducking', None)
            _validate_bgm_mix_contract(track)
        if creator_bgm is not None:
            editing_receipt['bgm_id'] = creator_bgm['bgm_id']
            rejection = plan.get('workflow_rejection')
            if isinstance(rejection, dict) and rejection.get('scope_kind') == 'packaging' and (rejection.get('operation_id') == operation.get('operation_id')):
                plan.pop('workflow_rejection', None)
        if plan != previous:
            project = plan['project']
            project['name'], project['execution_revision'] = _next_jianying_project_identity(package_name, slot, str(project['drafts_root']))
            changed.append(slot)
        plans[slot] = plan
    if changed:
        if before_commit is not None:
            before_commit(changed)
        write_json_batch({_plan_paths(package_root, [s])[s]: plans[s] for s in changed}, allowed_root=package_root / 'REDACTED_162')
    return {'ok': True, 'changed_slots': changed, 'gain_db': BGM_GAIN_DB, 'volume': BGM_VOLUME}

def compile_current_delivery_controls(previous: dict[str, Any]) -> dict[str, Any]:
    plan = copy.deepcopy(previous)
    for bgm in plan.get('packaging', {}).get('bgm', []):
        bgm.update(gain_db=BGM_GAIN_DB, volume=BGM_VOLUME)
    for node in plan.get('nodes', []):
        voice = node.get('voice', {})
        if voice.get('mode') in {'original', 'tts'}:
            voice.setdefault('processing', {}).update(jianying_native_noise_reduction=True, jianying_native_voice_enhance=True)
    return plan

def recompile_cloud_delivery_controls(package_root: Path, package_name: str, slots: list[str]) -> dict[str, Any]:
    operation = current_operation_for_package(package_root)
    if operation.get('kind') != 'finish_delivery' or not set(slots).issubset(set(operation.get('scope_slots', []))) or operation.get('visual_layout') != 'single_track':
        raise StageContractError('REDACTED_601')
    assert_operation_running(package_root, str(operation.get('operation_id', '')))
    content_chain = _load_locked_cloud_content_chain(package_root, slots)
    plans = {}
    for slot in slots:
        previous = assert_current_stage(package_root, 'execution', slot)
        if previous.get('project', {}).get('visual_layout') != SINGLE_TRACK or not previous.get('project', {}).get('cloud_cut_operation_id'):
            raise StageContractError(f'{slot}REDACTED_602')
        plan = compile_current_delivery_controls(previous)
        compile_copy_overlays(plan, content_chain[2][slot])
        if plan == previous:
            raise StageContractError(f'{slot}REDACTED_603')
        project = plan['project']
        project['name'], project['execution_revision'] = _next_jianying_project_identity(package_name, slot, str(project['drafts_root']))
        plans[slot] = plan
    bundle = stage_bundle_template(phase=PHASE, package_root=package_root, package_name=package_name, slots=slots, artifacts=plans)
    _validate_plan_documents(package_root, package_name, slots, plans, content_chain=content_chain)
    return commit_plans(package_root, package_name, slots, package_root / 'REDACTED_83' / 'REDACTED_604', validated_bundle=bundle)

def refresh_plan_covers(package_root: Path, package_name: str, slots: list[str]) -> dict[str, Any]:
    prepared_covers = resolve_current_covers(package_root, slots)
    template = stage_bundle_template(phase=PHASE, package_root=package_root, package_name=package_name, slots=slots)
    artifacts: dict[str, dict[str, Any]] = {}
    cover_materials = None
    for slot in slots:
        plan_path = package_root / 'REDACTED_162' / f'{slot}REDACTED_85'
        plan = read_json(plan_path)
        plan.pop('REDACTED_81', None)
        project = plan['project']
        project['name'], project['execution_revision'] = _next_jianying_project_identity(package_name, slot, str(project['drafts_root']))
        cover_info = prepared_covers[slot]
        receipt = read_json(Path(str(cover_info['REDACTED_488'])))
        if receipt.get('tool') == 'user_selected_image':
            try:
                from scripts.aheng_cover import selected_cover_packaging
            except ImportError:
                from aheng_cover import selected_cover_packaging
            plan.setdefault('packaging', {})['cover'] = selected_cover_packaging(package_root, slot)
            artifacts[slot] = plan
            continue
        text = receipt.get('template_text')
        if not isinstance(text, dict) or (receipt.get('cover_mode') != 'observed_subject_v1' and (not str(text.get('store_label', '')).strip())) or any((text.get(key) != '' for key in ('value_kicker', 'main_headline'))):
            raise StageContractError(f'{slot}REDACTED_605')
        cover = plan.get('packaging', {}).get('cover')
        if not isinstance(cover, dict):
            raise StageContractError(f'{slot}REDACTED_606')
        if cover_materials is None:
            cover_materials = read_json(package_root / 'REDACTED_160' / 'materials.json')
        plan['packaging']['cover'] = _compile_cover_packaging(package_root, slot, cover_materials, {'cover_generator': 'image_gen'}, _execution_resources(prepared_covers))
        artifacts[slot] = plan
    template['artifacts'] = artifacts
    template['authoring_request'] = {'instruction': 'REDACTED_607', 'scope': 'cover_refresh'}
    draft_path = package_root / 'REDACTED_83' / 'execution-cover-refresh.json'
    write_json_batch({draft_path: template}, allowed_root=package_root / 'REDACTED_83')
    result = commit_plans(package_root, package_name, slots, draft_path)
    result['cover_refresh'] = {slot: str(prepared_covers[slot]['output_path']) for slot in slots}
    return result

def assess_cloud_cut_applicability(package_root: Path, target_slot: str, locked_copy_path: Path, *, cover_source_slot: str | None=None, requested_voice_route: str | None=None) -> dict[str, Any]:
    missing: list[str] = []
    incompatible: list[str] = []
    requested_changes: list[str] = []
    try:
        materials = (package_root / 'REDACTED_160' / 'materials.json').is_file()
        if not materials:
            missing.append('REDACTED_608')
    except Exception as exc:
        materials = {}
        missing.append(f'REDACTED_609{exc}')
    expected_copy_path = (package_root / 'REDACTED_161' / f'{target_slot}_copy.json').resolve()
    locked_copy_path = locked_copy_path.expanduser().resolve()
    if locked_copy_path != expected_copy_path:
        requested_changes.append('locked_copy_identity_must_be_target_slot_current_copy')
    try:
        copy_document = assert_current_stage(package_root, 'copy', target_slot)
    except Exception as exc:
        copy_document = {}
        missing.append(f'REDACTED_610{exc}')
    if copy_document:
        beats = [row for row in copy_document.get('beats', []) if isinstance(row, dict)]
        voice_route = str(copy_document.get('voice_route', '')).strip()
        requested = str(requested_voice_route or '').strip()
        if voice_route not in {'tts_only', 'original_only'}:
            incompatible.append('cloud_cut_requires_tts_only_or_original_only')
        if requested and requested != voice_route:
            incompatible.append('requested_voice_route_differs_from_locked_copy')
        expected_mode = 'tts' if voice_route == 'tts_only' else 'original'
        if not beats or any((row.get('voice_mode') != expected_mode for row in beats)):
            incompatible.append('locked_copy_contains_mixed_or_wrong_voice_nodes')
        try:
            if _file_identity(locked_copy_path) != _file_identity(expected_copy_path):
                missing.append('locked_copy_identity_mismatch')
        except OSError as exc:
            missing.append(f'REDACTED_611{exc}')
    try:
        try:
            from scripts.aheng_stage_contracts import locked_script_source
            from scripts.aheng_copy import locked_copy_execution_context
        except ImportError:
            from aheng_stage_contracts import locked_script_source
            from aheng_copy import locked_copy_execution_context
        if locked_script_source(copy_document):
            locked_copy_execution_context(copy_document)
        else:
            assert_current_stage(package_root, 'direction', target_slot)
    except Exception as exc:
        missing.append(f'REDACTED_612{exc}')
    cover_missing = False if requested_cover_omission(package_root, target_slot) is not None else None
    visual_gap = [value for value in missing if value.startswith('REDACTED_609')]
    if copy_document.get('voice_route') == 'tts_only':
        missing = [value for value in missing if not value.startswith('REDACTED_609')]
    applicable = not (missing or incompatible or requested_changes)
    return {'ok': applicable, 'code': 'REDACTED_613' if applicable else 'REDACTED_614', 'missing_or_invalid_artifacts': missing, 'incompatible_voice_route': incompatible, 'requested_changes_requiring_authoring': requested_changes, 'missing_cover': cover_missing, 'cover_check': 'deferred_until_audio_ready' if cover_missing is None else 'omitted_by_user', 'visual_material_gap': visual_gap or None, 'materials_identity': _file_identity(package_root / 'REDACTED_160' / 'materials.json') if materials else None, 'locked_copy_identity': _file_identity(expected_copy_path) if expected_copy_path.is_file() else None, 'voice_route': str(copy_document.get('voice_route', '')).strip() if isinstance(copy_document, dict) else ''}

def _bind_cloud_visual_revision(slot, options, result, prior_program, audio_program, candidates, rejected_spans, *, package_root=None):
    if not isinstance(prior_program, dict):
        return (options, result)
    candidate_by_id = {row['candidate_id']: row for row in candidates}
    excluded = {row['visual_span_id'] for row in rejected_spans or []}
    editable = {row['visual_span_id'] for row in prior_program['spans'] if row['visual_candidate_id'] not in candidate_by_id or row['visual_span_id'] in excluded}
    sequence = visual_revision_sequence(prior_program)
    target_ids = [row['visible_id'] for row in sequence if editable.intersection(row['visual_span_ids'])]
    revision = project_visual_revision(slot, prior_program, {'status': 'resolved' if target_ids else 'unchanged', 'visible_ids': target_ids}, audio_program, candidate_by_id, package_root=package_root)
    artifact = options[slot]
    windows = {(row['timeline_start_us'], row['timeline_end_us']) for row in revision['editable_anchors']}
    anchors = []
    for left, right in sorted(windows):
        pieces = sorted((r for r in artifact['semantic_time_anchors'] if r['timeline_start_us'] < right and r['timeline_end_us'] > left), key=lambda r: r['timeline_start_us'])
        cursor = left
        for piece in pieces:
            if piece['timeline_start_us'] != cursor or not cursor < piece['timeline_end_us'] <= right:
                raise StageContractError('REDACTED_615')
            cursor = piece['timeline_end_us']
        if cursor != right or (anchors and anchors[-1]['timeline_end_us'] > left):
            raise StageContractError('REDACTED_615')
        anchors.extend(pieces)
    revision['editable_anchors'] = copy.deepcopy(anchors)
    artifact['semantic_time_anchors'] = anchors
    artifact['visual_revision'] = revision
    ids = {row['anchor_id'] for row in anchors}
    result['slot_visual_decisions'][slot] = {key: row for key, row in result['slot_visual_decisions'][slot].items() if key in ids}
    for ref in artifact['candidate_refs']:
        ref['anchor_ids'] = [aid for aid in ref['anchor_ids'] if aid in ids]
    artifact['candidate_refs'] = [ref for ref in artifact['candidate_refs'] if ref['anchor_ids']]
    options['__joint__']['candidate_catalog'].update({row['visual_candidate_id']: copy.deepcopy(candidate_by_id[row['visual_candidate_id']]) for row in retained_visual_spans(revision)})
    return (options, result)

def _preserve_cloud_visual_cuts(prior_program, current_program, excluded_candidate_ids, rejected_spans=None):
    for prior in prior_program['spans']:
        if prior['visual_candidate_id'] in excluded_candidate_ids or prior['visual_span_id'] in {row['visual_span_id'] for row in rejected_spans or []}:
            continue
        matches = [row for row in current_program['spans'] if all((row.get(key) == prior.get(key) for key in ('visual_candidate_id', 'timeline_start_us', 'timeline_end_us')))]
        if len(matches) != 1 or any((matches[0].get(key) != prior.get(key) for key in ('source_start_us', 'source_end_us', 'visual_support_id', 'playback_rate'))):
            raise StageContractError(f"REDACTED_616{prior['visual_span_id']}REDACTED_617")
        matches[0].clear()
        matches[0].update(copy.deepcopy(prior))

def _color_revision_request(operation: dict[str, Any]) -> dict[str, Any]:
    instruction = str(operation.get('user_text', ''))
    if operation.get('kind') not in ('visual', 'story') or not any((term in instruction for term in ('REDACTED_618', 'REDACTED_619', 'REDACTED_620', 'REDACTED_621', 'REDACTED_622', 'REDACTED_623', 'REDACTED_624', 'REDACTED_625'))):
        return {}
    return {'color_revision_instruction': instruction, 'color_revision_identity': {'operation_id': operation['operation_id']}}

def _cloud_visual_revision_scope(package_root, slot, operation, plan, excluded_candidate_ids):
    revision = operation.get('revision_context', {})
    prior = revision.get('prior_visual_programs', {}).get(slot)
    if not isinstance(plan, dict) or not plan.get('workflow_rejection'):
        return (prior, [])
    rejection = plan['workflow_rejection']
    program = plan['visual_program']
    target = rejection.get('visual_target')
    if target:
        sequence = visual_revision_sequence(program)
        visible_ids = validate_visual_edit_target(target, sequence)
        span_ids = {span_id for row in sequence if row['visible_id'] in visible_ids for span_id in row['visual_span_ids']}
        masked_candidate_ids = {value.split(':', 2)[1] for value in operation.get('visual_constraints', []) if str(value).startswith('REDACTED_626') and len(str(value).split(':', 2)) == 3}
        rejected = [row for row in program['spans'] if row['visual_span_id'] in span_ids and str(row.get('visual_candidate_id', '')) not in masked_candidate_ids]
        prior = program
    elif rejection.get('source') in {'REDACTED_627', 'REDACTED_628'} and operation.get('kind') == 'visual' and (rejection.get('operation_id') == operation.get('operation_id')) and (not revision.get('rebuild_visuals')):
        revision_constraints = revision.get('visual_constraints', [])
        proxy_only_revision = bool(revision_constraints) and all((str(value).startswith(('REDACTED_629', 'REDACTED_630', 'REDACTED_631', 'REDACTED_507', 'REDACTED_632', 'REDACTED_633', 'REDACTED_634', 'REDACTED_626')) for value in revision_constraints))
        if not isinstance(prior, dict) or prior != program or (not (revision_constraints or operation.get('visual_constraints'))):
            raise StageContractError('REDACTED_635')
        rejected = [row for row in program['spans'] if row['visual_candidate_id'] in excluded_candidate_ids]
        if not rejected and (not proxy_only_revision):
            raise StageContractError('REDACTED_636')
    else:
        prior, rejected = (None, program['spans'])
    rejected = copy.deepcopy(rejected)
    for span in rejected:
        source = Path(str(span['source_path'])).expanduser().resolve()
        try:
            span['source_id'] = source.relative_to(package_root.resolve()).as_posix()
        except ValueError as exc:
            raise StageContractError('REDACTED_637') from exc
    return (copy.deepcopy(prior), rejected)

def _saved_cloud_selection_catalog_valid(value: dict[str, Any], slot: str) -> bool:
    if not isinstance(value, dict):
        return False
    try:
        try:
            from scripts.aheng_visual_options import visual_candidate_pool
        except ImportError:
            from aheng_visual_options import visual_candidate_pool
        pool = {row['visual_option_id']: row for row in visual_candidate_pool([slot], value['visual_options'])[slot]}
        rows = value['result']['slot_visual_decisions'][slot]
        for anchor_id, decision in rows.items():
            for shot in decision.get('selected_shots', []):
                option = pool.get(shot.get('visual_option_id'))
                if option is None or anchor_id not in option.get('semantic_anchor_ids', []):
                    return False
        return True
    except (KeyError, TypeError, ValueError):
        return False

def _prepare_cloud_visual_selection(package_root: Path, operation_id: str, identity: dict[str, Any], slot: str, materials: dict[str, Any], audio_program: dict[str, Any], allocation: dict[str, Any], packaging: list[dict[str, Any]], previous_receipt: dict[str, Any] | None=None, **selection_options: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    try:
        from scripts.aheng_visual_options import compile_cloud_visual_selection
        from scripts.material_result_contract import observed_visual_candidates
    except ImportError:
        from aheng_visual_options import compile_cloud_visual_selection
        from material_result_contract import observed_visual_candidates
    candidates = observed_visual_candidates(materials)

    def bind_revision(options, result):
        return _bind_cloud_visual_revision(slot, options, result, selection_options.get('prior_program'), audio_program, candidates, selection_options.get('rejected_spans'), package_root=package_root)
    source_paths = sorted({str(row.get('source_id', '')) for row in candidates if row.get('source_id')})
    choice_inputs = copy.deepcopy({'contract_version': VISUAL_RETRIEVAL_CONTRACT_VERSION, 'quick_match_reuse_policy': 'current_support_relevance_before_diversity_v3', 'operation_id': operation_id, 'slot': slot, 'candidates': candidates, 'sources': {source: _file_identity(package_root / source) if (package_root / source).is_file() else None for source in source_paths}, 'audio_program': audio_program, 'eligible_supports': allocation.get('eligible_supports', {}).get(slot, []), 'predecessor_visual_reservations': allocation.get('predecessor_visual_reservations', []), 'predecessor_visual_history': allocation.get('predecessor_visual_history', []), 'selection_options': selection_options, 'requirements': {key: value for key, value in identity.items() if key not in {'materials_identity', 'predecessor_plan_identities', 'text_overlays'}}})
    path = package_root / 'REDACTED_83' / 'operations' / operation_id / 'cloud-visual-selection.json'
    saved = read_json(path) if path.is_file() else {}
    saved_catalog_valid = _saved_cloud_selection_catalog_valid(saved, slot)

    def actual_question(value):
        value = copy.deepcopy(value)
        if isinstance(value, dict):
            value.pop('contract_version', None)
            value.pop('quick_match_reuse_policy', None)
            value.pop('take_examples_sha256', None)
            for key in ('selection_options', 'requirements'):
                if not value.get(key, {}).get('visual_contract'):
                    value.get(key, {}).pop('visual_contract', None)
            if isinstance(value.get('selection_options', {}).get('prior_program'), dict):
                value.pop('predecessor_visual_history', None)
        return value
    if saved_catalog_valid and actual_question(saved.get('choice_inputs')) == actual_question(choice_inputs) and (not saved.get('needs_approval_repair')):
        if saved.get('identity') != identity or saved['result'].get('slot_packaging', {}).get(slot) != packaging:
            saved['identity'] = copy.deepcopy(identity)
            saved['result'].setdefault('slot_packaging', {})[slot] = copy.deepcopy(packaging)
            write_json_batch({path: saved}, allowed_root=package_root / 'REDACTED_83')
        return bind_revision(saved['visual_options'], saved['result'])
    if saved and 'choice_inputs' not in saved and (saved.get('identity') == identity) and (not saved.get('needs_approval_repair')):
        saved['choice_inputs'] = choice_inputs
        write_json_batch({path: saved}, allowed_root=package_root / 'REDACTED_83')
        return bind_revision(saved['visual_options'], saved['result'])
    previous = None
    reconstructed_previous = bool(saved.get('REDACTED_638'))
    legacy_question = actual_question(saved.get('choice_inputs'))
    current_question = actual_question(choice_inputs)
    if isinstance(legacy_question, dict):
        for key in ('selection_options', 'requirements'):
            current_question.get(key, {}).pop('visual_contract', None)
    if saved.get('identity') == identity and saved.get('needs_approval_repair'):
        previous = (saved['visual_options'], saved['result'])
    elif saved_catalog_valid and legacy_question == current_question and isinstance(legacy_question, dict):
        previous = (saved['visual_options'], saved['result'])
    elif not saved and previous_receipt and (previous_receipt.get('status') == 'structured_gap') and previous_receipt.get('visual_decision_summary', '').startswith('REDACTED_639') and (not selection_options.get('prior_program')) and (not selection_options.get('rejected_spans')) and all((previous_receipt.get(key) == identity.get(key) for key in ('operation_id', 'target_slot', 'materials_identity', 'locked_copy_identity', 'REDACTED_640', 'predecessor_plan_identities', 'visual_constraints'))):
        previous = compile_cloud_visual_selection(slot, materials, audio_program, copy.deepcopy(allocation), packaging, _legacy_replay_for_recovery=True, **selection_options)
        reconstructed_previous = True
        write_json_batch({path: {'identity': identity, 'visual_options': previous[0], 'result': previous[1], 'needs_approval_repair': True, 'REDACTED_638': True}}, allowed_root=package_root / 'REDACTED_83')
    if not previous and (not selection_options.get('prior_program')) and (not saved):
        try:
            from scripts.aheng_food_view import source_examples
        except ImportError:
            from aheng_food_view import source_examples
        examples = source_examples(package_root, audio_program, {c['candidate_id']: c for c in candidates})
        if examples:
            materials = {**materials, '_source_examples': examples}
            choice_inputs['take_examples_sha256'] = examples['sha256']
    options, result = compile_cloud_visual_selection(slot, materials, audio_program, copy.deepcopy(allocation), packaging, package_root=package_root, operation_id=operation_id, previous_selection=previous, **selection_options)
    options, result = bind_revision(options, result)
    write_json_batch({path: {'identity': identity, 'choice_inputs': choice_inputs, 'visual_options': options, 'result': result, **({'superseded_selection': {'visual_options': previous[0], 'result': previous[1]}, **({'REDACTED_638': True} if reconstructed_previous else {})} if previous else {})}}, allowed_root=package_root / 'REDACTED_83')
    return (options, result)

def _cloud_cut_receipt_path(package_root: Path, operation_id: str) -> Path:
    return package_root / 'REDACTED_83' / 'operations' / operation_id / 'cloud-cut.json'

def _write_cloud_cut_receipt(package_root: Path, receipt: dict[str, Any], status: str) -> Path:
    value = copy.deepcopy(receipt)
    value['status'] = status
    path = _cloud_cut_receipt_path(package_root, str(value['operation_id']))
    write_json_batch({path: value}, allowed_root=package_root / 'REDACTED_83')
    update_cloud_cut_operation_status(package_root, str(value['operation_id']), status)
    receipt.clear()
    receipt.update(value)
    return path

def _record_cloud_project_completion(package_root: Path, receipt: dict[str, Any], *, operation_id: str, target_slot: str, delivery_target: str, project: dict[str, Any], plan_path: Path) -> str:
    receipt.setdefault('schema_version', 1)
    receipt['operation_id'] = operation_id
    receipt['target_slot'] = target_slot
    receipt['delivery_target'] = delivery_target
    receipt['project'] = copy.deepcopy(project)
    if plan_path.is_file():
        receipt['plan_identity'] = _file_identity(plan_path)
    _write_cloud_cut_receipt(package_root, receipt, 'project_built')
    final_status = 'render_pending' if delivery_target == 'export' else 'export_not_requested'
    _write_cloud_cut_receipt(package_root, receipt, final_status)
    return final_status

def _cloud_cut_registered_project(package_root: Path, package_name: str, slot: str) -> dict[str, Any] | None:
    try:
        from scripts.content_package_gate import project_for_native_finish
    except ImportError:
        from content_package_gate import project_for_native_finish
    state = load_state()
    records = [state.get('active'), *state.get('suspended_packages', [])]
    record = next((row for row in records if isinstance(row, dict) and row.get('name') == package_name and (Path(str(row.get('root', ''))).expanduser().resolve() == package_root)), None)
    if not isinstance(record, dict):
        return None
    try:
        return project_for_native_finish(record, slot)
    except Exception:
        return None

def _resolve_cloud_cut_registered_project(package_root: Path, package_name: str, slot: str) -> dict[str, Any] | None:
    try:
        from scripts.content_package_gate import resolve_current_artifacts as resolve_registered_artifacts
    except ImportError:
        from content_package_gate import resolve_current_artifacts as resolve_registered_artifacts
    resolve_registered_artifacts(package_name, [slot], package_root=package_root)
    return _cloud_cut_registered_project(package_root, package_name, slot)

def _apply_cloud_visual_constraints(materials: dict[str, Any], constraints: list[str]) -> tuple[dict[str, Any], list[str]]:
    try:
        from scripts.material_result_contract import candidate_face_visibility
    except ImportError:
        from material_result_contract import candidate_face_visibility
    preferred = []
    excluded_sources: set[str] = set()
    excluded_candidates: set[str] = set()
    excluded_focus: set[str] = set()
    required_focus: str | None = None
    for raw in constraints:
        value = str(raw).strip()
        key, separator, payload = value.partition(':')
        if not separator or not payload.strip():
            continue
        if key.strip() == 'exclude_source':
            normalized = payload.strip().replace('\\', '/').casefold()
            excluded_sources.add(normalized)
            excluded_sources.add(Path(normalized).name.casefold())
        elif key.strip() == 'exclude_candidate':
            excluded_candidates.add(payload.strip())
        elif key.strip() == 'exclude_content_focus':
            if payload.strip() != 'person_or_face':
                raise StageContractError('REDACTED_641')
            excluded_focus.add(payload.strip())
        elif key.strip() == 'require_content_focus':
            if payload.strip() != 'food_or_preparation_action':
                raise StageContractError('REDACTED_642')
            required_focus = payload.strip()
        elif key.strip() == 'prefer_source_at_us':
            when, sep, source = payload.partition(':')
            if not sep or not when.isdecimal() or (not source.strip()):
                raise StageContractError('REDACTED_643')
            preferred.append((int(when), source.strip()))
    if not preferred and (not excluded_sources) and (not excluded_candidates) and (not excluded_focus) and (not required_focus):
        return (materials, [])
    filtered = copy.deepcopy(materials)
    removed: list[str] = []
    retained: list[dict[str, Any]] = []
    for candidate in filtered.get('visual_candidates', []):
        if not isinstance(candidate, dict):
            continue
        candidate_id = str(candidate.get('candidate_id', ''))
        source_id = str(candidate.get('source_id', '')).replace('\\', '/').casefold()
        if candidate_id in excluded_candidates or any((part.get('candidate_id') in excluded_candidates for part in candidate.get('observation_components', []))) or str(candidate.get('content_focus', '')).strip() in excluded_focus or ('person_or_face' in excluded_focus and candidate_face_visibility(candidate) != 'not_visible_in_observation') or (required_focus is not None and candidate.get('content_focus') != required_focus) or (source_id in excluded_sources) or (Path(source_id).name.casefold() in excluded_sources):
            removed.append(candidate_id)
            continue
        retained.append(candidate)
    if preferred:
        allowed = {str(r['source_id']) for r in retained}
        if any((name not in allowed for _, name in preferred)):
            raise StageContractError('REDACTED_644')
        filtered['reviewed_source_preferences'] = preferred
    filtered['visual_candidates'] = retained
    if not retained:
        raise StageContractError('REDACTED_645')
    return (filtered, removed)

def _apply_cloud_source_subtitle_masks(plan: dict[str, Any], constraints: list[str]) -> None:
    normalized = [str(value).strip() for value in constraints]
    fixed_source_bands = 'REDACTED_646' in normalized
    candidate_regions: list[tuple[str, str, float, float, float, float]] = []
    for value in normalized:
        parts = value.split(':')
        if len(parts) != 7 or parts[0] != 'mask_candidate_region':
            continue
        try:
            candidate_regions.append((parts[1], parts[2], *(float(item) for item in parts[3:])))
        except ValueError as exc:
            raise StageContractError(f'REDACTED_647{value}') from exc
    if not fixed_source_bands and (not candidate_regions):
        return
    program = plan.get('visual_program', {})
    spans = program.get('spans', [])
    for span in spans:
        if not isinstance(span, dict):
            continue
        source_start = int(span.get('source_start_us', 0))
        source_end = int(span.get('source_end_us', source_start))
        if source_end <= source_start:
            continue
        regions: list[dict[str, Any]] = []
        if fixed_source_bands:
            regions.extend([{'label': 'source_caption_band', 'start_us': source_start, 'end_us': source_end, 'x': 0.03, 'y': 0.42, 'width': 0.8, 'height': 0.26}, {'label': 'source_caption_tail', 'start_us': source_start, 'end_us': source_end, 'x': 0.84, 'y': 0.42, 'width': 0.15, 'height': 0.26}, {'label': 'source_ad_watermark', 'start_us': source_start, 'end_us': source_end, 'x': 0.72, 'y': 0.7, 'width': 0.26, 'height': 0.18}])
        candidate_id = str(span.get('visual_candidate_id', ''))
        for target_id, label, x, y, width, height in candidate_regions:
            if candidate_id == target_id:
                regions.append({'label': label, 'start_us': source_start, 'end_us': source_end, 'x': x, 'y': y, 'width': width, 'height': height})
        if not regions:
            continue
        span['text_safety'] = {'review_method': 'final_mp4_source_caption_review', 'reviewed_full_interval': True, 'final_mp4_privacy_qa_required': True, 'contact_result': 'native_editable_mosaic', 'regions': regions}
    program['privacy_effects'] = compile_native_privacy_effects(spans, visual_layout=program.get('visual_layout', SINGLE_TRACK))

def _apply_cloud_source_cleanup_proxies(plan: dict[str, Any], constraints: list[str], *, package_root: Path, slot: str) -> None:
    normalized = [str(value).strip() for value in constraints]
    if 'REDACTED_648' not in normalized:
        return
    crops: dict[str, tuple[float, float, float, float]] = {}
    for value in normalized:
        parts = value.split(':')
        if len(parts) != 6 or parts[0] != 'reframe_candidate_region':
            continue
        try:
            crop = tuple((float(item) for item in parts[2:]))
        except ValueError as exc:
            raise StageContractError(f'REDACTED_649{value}') from exc
        x, y, width, height = crop
        if min(x, y, width, height) < 0 or x + width > 1 or y + height > 1:
            raise StageContractError(f'REDACTED_650{value}')
        crops[parts[1]] = (x, y, width, height)
    try:
        from scripts.aheng_source_cleanup import prepare_clean_visual_proxies
    except ImportError:
        from aheng_source_cleanup import prepare_clean_visual_proxies
    cleaned = prepare_clean_visual_proxies(plan, package_root=package_root, slot=slot, candidate_crops=crops)
    plan.clear()
    plan.update(cleaned)

def project_visible_program_to_single_track(slot: str, existing_plan: dict[str, Any], *, target_duration_us: int | None=None) -> dict[str, Any]:
    program = existing_plan.get('visual_program')
    if not isinstance(program, dict):
        raise StageContractError(f'{slot}REDACTED_651')
    existing_duration_us = int(program.get('duration_us', -1))
    projected_duration_us = existing_duration_us if target_duration_us is None else int(target_duration_us)
    if projected_duration_us <= 0:
        raise StageContractError(f'{slot}REDACTED_652')
    if projected_duration_us > existing_duration_us:
        raise StageContractError(f'{slot}REDACTED_653')
    spans = {str(row.get('visual_span_id', '')): row for row in program.get('spans', []) if isinstance(row, dict) and str(row.get('visual_span_id', ''))}
    intervals = sorted([row for row in visible_roll_exposure({'visual_program': program}).get('visible_intervals', []) if isinstance(row, dict)], key=lambda row: (int(row.get('timeline_start_us', -1)), int(row.get('timeline_end_us', -1))))
    visible_parts: list[tuple[dict[str, Any], int, int]] = []
    cursor = 0
    for interval in intervals:
        start = int(interval['timeline_start_us'])
        if start >= projected_duration_us:
            break
        end = min(int(interval['timeline_end_us']), projected_duration_us)
        if start != cursor or end <= start:
            raise StageContractError(f'{slot}REDACTED_654')
        for source in visible_interval_members(interval, spans):
            left = max(start, int(source['timeline_start_us']))
            right = min(end, int(source['timeline_end_us']))
            if right <= left:
                continue
            if left != cursor:
                raise StageContractError(f'{slot}REDACTED_655')
            visible_parts.append((source, left, right))
            cursor = right
        if cursor != end:
            raise StageContractError(f'{slot}REDACTED_656')
    if cursor != projected_duration_us:
        raise StageContractError(f'{slot}REDACTED_657')
    projected_spans: list[dict[str, Any]] = []
    projected_effects: list[dict[str, Any]] = []
    effects = [row for row in program.get('privacy_effects', []) if isinstance(row, dict)]
    audio_segments = existing_plan.get('audio_program', {}).get('segments')
    for index, (source, start, end) in enumerate(visible_parts, start=1):
        mapping = slice_source_timeline_mapping(source.get('source_timeline_mapping', source), start, end)
        projected = copy.deepcopy(source)
        old_span_id = str(source.get('visual_span_id', ''))
        new_span_id = f'{slot}REDACTED_658{index:02d}'
        projected.update({'visual_span_id': new_span_id, 'timeline_start_us': start, 'timeline_end_us': end, 'source_start_us': int(mapping['source_start_us']), 'source_end_us': int(mapping['source_end_us']), 'source_timeline_mapping': copy.deepcopy(mapping), 'carrier_only': False, 'selection_reason': 'REDACTED_659', 'boundary_review': 'original_event_carrier' if source.get('canonical_lower_carrier') is True and source.get('boundary_review') == 'original_event_carrier' else 'existing_visible_program_projection'})
        if isinstance(audio_segments, list):
            overlaps = [row for row in audio_segments if int(row['timeline_start_us']) < end and int(row['timeline_end_us']) > start]
            projected['supports_audio_segment_ids'] = [row['audio_segment_id'] for row in overlaps]
            projected['supports_delivery_event_ids'] = list(dict.fromkeys((row['delivery_event_id'] for row in overlaps)))
        projected_spans.append(projected)
        for effect_index, effect in enumerate(effects, start=1):
            if str(effect.get('visual_span_id', '')) != old_span_id:
                continue
            effect_start = max(start, int(effect.get('timeline_start_us', start)))
            effect_end = min(end, int(effect.get('timeline_end_us', end)))
            if effect_end <= effect_start:
                continue
            effect_mapping = slice_source_timeline_mapping(mapping, effect_start, effect_end)
            projected_effect = copy.deepcopy(effect)
            projected_effect.update({'privacy_effect_id': f'{new_span_id}REDACTED_660{effect_index:02d}', 'visual_span_id': new_span_id, 'timeline_start_us': effect_start, 'timeline_end_us': effect_end, 'source_start_us': int(effect_mapping['source_start_us']), 'source_end_us': int(effect_mapping['source_end_us']), 'framing': copy.deepcopy(projected.get('framing', {})), 'clip_settings': copy.deepcopy(projected.get('clip_settings', {}))})
            projected_effects.append(projected_effect)
    return {**copy.deepcopy(program), 'visual_layout': SINGLE_TRACK, 'duration_us': projected_duration_us, 'spans': projected_spans, 'privacy_effects': projected_effects}

def resolve_reserved_cloud_visual_method(operation: dict[str, Any], requested_method: str) -> str:
    reserved = str(operation.get('visual_method', '')).strip() or ('deterministic_quick_match' if is_cloud_operation(operation) else '')
    requested = str(requested_method).strip()
    revision_constraints = operation.get('revision_context', {}).get('visual_constraints', [])
    proxy_only_revision = bool(revision_constraints) and all((str(value).startswith(('REDACTED_629', 'REDACTED_630', 'REDACTED_631', 'REDACTED_507', 'REDACTED_632', 'REDACTED_633', 'REDACTED_634', 'REDACTED_626')) for value in revision_constraints))
    if proxy_only_revision and requested == 'reuse_existing_visual_program':
        return requested
    if reserved != requested:
        raise StageContractError('REDACTED_661')
    return reserved

def assert_cloud_plan_write_authorized(plan_path: Path, *, operation_id: str, replace_existing_plan: bool, saved_receipt: dict[str, Any] | None=None) -> dict[str, Any] | None:
    if not plan_path.is_file():
        return None
    raw: dict[str, Any] | None
    try:
        candidate = read_json(plan_path)
        raw = candidate if isinstance(candidate, dict) else None
    except Exception:
        raw = None
    same_operation = bool(isinstance(raw, dict) and raw.get('project', {}).get('cloud_cut_operation_id') == operation_id)
    receipt_identity = (saved_receipt or {}).get('plan_identity')
    if isinstance(receipt_identity, dict):
        same_operation = same_operation or receipt_identity == _file_identity(plan_path)
    if not same_operation and (not replace_existing_plan):
        raise StageContractError('REDACTED_662')
    return raw

def _visual_content_gap_cause(error: BaseException) -> BaseException | None:
    while error is not None:
        if isinstance(error, VisualSelectionGap):
            return error
        if isinstance(error, ForwardProductionError) and error.gap.code == 'cloud_cut_visual_gap':
            return error
        error = error.__cause__
    return None

def _commercial_offer_emphasis(locked_copy_path: Path) -> dict[str, Any] | None:
    document = read_json(locked_copy_path)
    for beat_index, beat in enumerate(document.get('beats') or []):
        text = str(beat.get('text') or '')
        match = re.search('REDACTED_663', text)
        if match is not None and 2 <= len(match.group(0)) <= 8:
            return {'beat_index': beat_index, 'text': match.group(0)}
    return None

def cloud_cut_tts_forward_path(package_root: Path, package_name: str, target_slot: str, locked_copy_path: Path, *, operation_id: str, delivery_target: str='project', cover_source_slot: str | None=None, predecessor_slots: list[str] | None=None, visual_constraints: list[str] | None=None, visual_contract: dict[str, Any] | None=None, existing_tts_paths: list[Path] | None=None, max_parallel_builds: int=0, visual_layout: str, visual_method: str, requested_voice_route: str | None=None, replace_existing_plan: bool=False, emphasis: list[str] | None=None, model: str | None=None, timeout_seconds: int=1200) -> dict[str, Any]:
    assert_operation_running(package_root, operation_id)
    target_slot = str(target_slot).strip().upper()
    visual_layout = resolve_visual_layout(visual_layout)
    visual_method = str(visual_method).strip()
    allowed_visual_methods = {'reuse_existing_visual_program', 'deterministic_quick_match'}
    if visual_method not in allowed_visual_methods:
        raise StageContractError('REDACTED_664')
    receipt_path = _cloud_cut_receipt_path(package_root, operation_id)
    operation = current_operation_for_package(package_root)
    try:
        from scripts.visual_selection_policy import visual_contract_for_operation
        from scripts.aheng_visual_options import validate_cloud_required_visuals
    except ImportError:
        from visual_selection_policy import visual_contract_for_operation
        from aheng_visual_options import validate_cloud_required_visuals
    if visual_contract is None:
        visual_contract = visual_contract_for_operation(operation)
    saved = read_json(receipt_path) if receipt_path.is_file() else {}
    packaging = copy.deepcopy(saved.get('text_overlays', []))
    if emphasis:
        packaging = []
        for value in emphasis:
            beat, separator, phrase = value.partition(':')
            if not separator or not beat.isdecimal() or (not phrase):
                raise StageContractError('REDACTED_665')
            packaging.append({'beat_index': int(beat), 'text': phrase})
    elif (offer_emphasis := _commercial_offer_emphasis(locked_copy_path)):
        if not any((row.get('beat_index') == offer_emphasis['beat_index'] and row.get('text') == offer_emphasis['text'] for row in packaging)):
            packaging.insert(0, offer_emphasis)
    plan_path = package_root / 'REDACTED_162' / f'{target_slot}REDACTED_85'
    raw_existing_plan = assert_cloud_plan_write_authorized(plan_path, operation_id=operation_id, replace_existing_plan=replace_existing_plan, saved_receipt=saved)
    if replace_existing_plan and (not packaging) and (not emphasis) and isinstance(raw_existing_plan, dict):
        previous_overlays = raw_existing_plan.get('packaging', {}).get('text_overlays', [])
        if isinstance(previous_overlays, list):
            packaging = copy.deepcopy(previous_overlays)
    existing_plan: dict[str, Any] | None = None
    existing_plan_context: dict[str, Any] | None = None
    if plan_path.is_file() and (not raw_existing_plan.get('workflow_rejection')):
        try:
            existing_plan, _base_dir, existing_plan_context = load_plan_with_current_content(plan_path)
        except Exception:
            existing_plan = None
            existing_plan_context = None
    reserved_visual_method = resolve_reserved_cloud_visual_method(operation, visual_method)
    operation_matches = is_cloud_operation(operation) and str(operation.get('operation_id', '')) == operation_id and (reserved_visual_method == visual_method) and (not requested_voice_route or str(operation.get('requested_voice_route', '')) in {'', str(requested_voice_route).strip()}) and (bool(operation.get('replace_existing_plan', False)) == bool(replace_existing_plan))
    legacy_layout_recovery = 'visual_layout' not in operation
    if isinstance(existing_plan, dict) and operation_matches:
        try:
            validate_cloud_required_visuals(target_slot, existing_plan_context.get('materials', {}), existing_plan['visual_program'], visual_contract)
        except ForwardProductionError as exc:
            return {'ok': False, 'code': 'cloud_cut_visual_gap', 'requested_target': delivery_target, 'completed_stage': 'plan_committed', 'resume_from': 'execution', 'error': str(exc), 'project_status': 'preserved', 'export_status': 'not_started', 'requested_target_completed': False, 'required_visual_evidence': str(exc), 'visual_material_gap': exc.gap.to_dict(), 'exhausted_candidate_ids': [], 'conflicting_predecessor_slots': [], 'model_call_count': 0, 'render_gate_call_count': 0}
    project = _resolve_cloud_cut_registered_project(package_root, package_name, target_slot)
    if project is not None and operation_matches and isinstance(existing_plan, dict) and (existing_plan.get('project', {}).get('cloud_cut_operation_id') == operation_id) and (legacy_layout_recovery or resolve_visual_layout(existing_plan.get('project', {}).get('visual_layout'), default=DUAL_TRACK) == visual_layout):
        final_status = _record_cloud_project_completion(package_root, saved, operation_id=operation_id, target_slot=target_slot, delivery_target=delivery_target, project=project, plan_path=plan_path)
        export_status = 'pending' if delivery_target == 'export' else 'not_requested'
        return {'ok': delivery_target == 'project', 'code': 'cloud_cut_project_already_built', 'requested_target': delivery_target, 'completed_stage': 'project_built', 'project_status': 'built', 'export_status': export_status, 'requested_target_completed': delivery_target == 'project', 'checkpoint': 'project_built', 'render_status': export_status, 'operation_status': final_status, 'REDACTED_666': str(receipt_path), 'target_slot': target_slot, 'project': project, 'model_call_count': 0, 'render_gate_call_count': 0}
    if visual_layout != SINGLE_TRACK and (not legacy_layout_recovery):
        raise StageContractError('REDACTED_667')
    reusable_plan: dict[str, Any] | None = None
    if isinstance(existing_plan, dict) and (existing_plan.get('project', {}).get('cloud_cut_operation_id') == operation_id and (legacy_layout_recovery or resolve_visual_layout(existing_plan.get('project', {}).get('visual_layout'), default=DUAL_TRACK) == visual_layout)):
        reusable_plan = existing_plan
        sfx = reusable_plan.get('packaging', {}).get('sfx', [])
        if len(reusable_plan.get('nodes', [])) == 1 and len(sfx) == 2 and all((int(row.get('node', -1)) == 0 and int(row.get('offset_us', -1)) == 0 for row in sfx)):
            sfx[1]['offset_us'] = 3000000
            if not isinstance(existing_plan_context, dict):
                raise StageContractError('REDACTED_668')
            validate_plan(reusable_plan, validated_story=existing_plan_context.get('story'), validated_copy=existing_plan_context.get('copy'), validated_materials=existing_plan_context.get('materials'), copy_receipt_prevalidated=True)
            write_json_batch({plan_path: reusable_plan}, allowed_root=package_root)
            saved['plan_identity'] = _file_identity(plan_path)
            _write_cloud_cut_receipt(package_root, saved, 'plan_committed')
        visual_layout = resolve_visual_layout(existing_plan.get('project', {}).get('visual_layout'), default=DUAL_TRACK)
    if reusable_plan is None and visual_layout != SINGLE_TRACK:
        raise StageContractError('REDACTED_667')
    if reusable_plan is not None:
        try:
            builds = build_projects(package_root, package_name, [target_slot], already_validated=True, max_parallel_builds=max_parallel_builds)
            project = _cloud_cut_registered_project(package_root, package_name, target_slot)
            if project is None:
                raise StageContractError('REDACTED_669')
            final_status = _record_cloud_project_completion(package_root, saved, operation_id=operation_id, target_slot=target_slot, delivery_target=delivery_target, project=project, plan_path=plan_path)
            return {'ok': delivery_target == 'project', 'code': 'cloud_cut_project_built_from_existing_plan', 'requested_target': delivery_target, 'completed_stage': 'project_built', 'project_status': 'built', 'export_status': 'pending' if delivery_target == 'export' else 'not_requested', 'requested_target_completed': delivery_target == 'project', 'checkpoint': 'project_built', 'REDACTED_666': str(receipt_path), 'target_slot': target_slot, 'plan_path': str(plan_path), 'project': project, 'builds': builds, 'model_call_count': 0, 'render_gate_call_count': 0, 'operation_status': final_status}
        except Exception as exc:
            return {'ok': False, 'code': 'cloud_cut_external_failure', 'requested_target': delivery_target, 'completed_stage': 'plan_committed', 'project_status': 'failed', 'export_status': 'not_started', 'requested_target_completed': False, 'checkpoint': 'plan_committed', 'error': str(exc), 'REDACTED_666': str(receipt_path), 'model_call_count': 0, 'render_gate_call_count': 0}
    applicability = assess_cloud_cut_applicability(package_root, target_slot, locked_copy_path, cover_source_slot=cover_source_slot, requested_voice_route=requested_voice_route)
    if not applicability['ok']:
        applicability.update({'requested_target': delivery_target, 'completed_stage': 'not_started', 'project_status': 'not_started', 'export_status': 'not_started', 'requested_target_completed': False})
        return applicability
    reservation_errors: list[str] = []
    if not is_cloud_operation(operation):
        reservation_errors.append('explicit_operation_kind_is_not_cloud_cut_tts')
    if str(operation.get('operation_id', '')) != operation_id:
        reservation_errors.append('operation_id_is_not_the_reserved_operation')
    if str(operation.get('target_slot', '')).strip().upper() != target_slot:
        reservation_errors.append('requested_slot_is_not_reserved')
    if operation.get('delivery_target') != delivery_target:
        reservation_errors.append('delivery_target_differs_from_reserved_operation')
    if requested_voice_route and str(operation.get('requested_voice_route', '')) not in {'', str(requested_voice_route).strip()}:
        reservation_errors.append('requested_voice_route_differs_from_reserved_operation')
    if resolve_visual_layout(operation.get('visual_layout'), default=DUAL_TRACK) != visual_layout:
        reservation_errors.append('visual_layout_differs_from_reserved_operation')
    if bool(operation.get('replace_existing_plan', False)) != bool(replace_existing_plan):
        reservation_errors.append('replace_existing_plan_differs_from_reserved_operation')
    if operation.get('locked_copy_identity') != applicability['locked_copy_identity']:
        reservation_errors.append('locked_copy_identity_changed_after_reservation')
    if reservation_errors:
        return {'ok': False, 'code': 'REDACTED_614', 'requested_target': delivery_target, 'completed_stage': 'not_started', 'project_status': 'not_started', 'export_status': 'not_started', 'requested_target_completed': False, 'missing_or_invalid_artifacts': [], 'incompatible_voice_route': [], 'requested_changes_requiring_authoring': reservation_errors, 'missing_cover': False, 'visual_material_gap': None}
    predecessor_plans = _load_reservation_plans(package_root, [target_slot], include_slots=predecessor_slots, include_reusable=True)
    receipt: dict[str, Any] = {'schema_version': 1, 'operation_id': operation_id, 'operation_kind': 'cloud_cut_tts', 'package_name': package_name, 'target_slot': target_slot, 'delivery_target': delivery_target, 'visual_layout': visual_layout, 'visual_decision_mode': visual_method, 'voice_route': str(requested_voice_route or applicability.get('voice_route', '')).strip(), 'replace_existing_plan': bool(replace_existing_plan), 'script_origin': {'kind': 'current_requirement_locked', 'source': 'REDACTED_670', 'authorization_path': 'cloud_cut_tts_forward_path'}, 'materials_identity': applicability['materials_identity'], 'locked_copy_identity': applicability['locked_copy_identity'], 'REDACTED_640': None, 'cover_render_identity': None, 'predecessor_plan_identities': {slot: _file_identity(package_root / 'REDACTED_162' / f'{slot}REDACTED_85') for slot in predecessor_plans}, 'visual_constraints': list(visual_constraints or []), 'visual_contract': copy.deepcopy(visual_contract), 'text_overlays': packaging, 'status': 'prepared', 'model_call_count': 0, 'render_gate_call_count': 0, 'tts_materialization_count': 0}
    _write_cloud_cut_receipt(package_root, receipt, 'prepared')
    try:
        voice_route = str(applicability.get('voice_route', '')).strip()
        if voice_route == 'tts_only':
            tts_result = asyncio.run(ensure_locked_tts_materialized(package_root, target_slot))
            receipt['tts_materialization_count'] = int(tts_result.get('materialization_count', 0))
            receipt['REDACTED_640'] = copy.deepcopy(tts_result.get('tts_identity', []))
        else:
            receipt['tts_materialization_count'] = 0
            receipt['REDACTED_640'] = []
        if existing_tts_paths:
            requested_tts = [_file_identity(path.expanduser().resolve()) for path in existing_tts_paths]
            if requested_tts != receipt['REDACTED_640']:
                raise StageContractError('REDACTED_671')
        current_locked_identity = _file_identity(package_root / 'REDACTED_161' / f'{target_slot}_copy.json')
        if current_locked_identity != receipt['locked_copy_identity']:
            receipt['locked_copy_identity_before_tts'] = copy.deepcopy(receipt['locked_copy_identity'])
            receipt['locked_copy_identity'] = current_locked_identity
            update_cloud_cut_operation_status(package_root, operation_id, 'prepared', locked_copy_identity=current_locked_identity)
        locked_content_chain = _load_locked_cloud_content_chain(package_root, [target_slot], prepare_voice_only=True)
        content_chain, audio_programs, nodes_by_slot, audio_reuse = _prepare_execution_audio(package_root, [target_slot], prepared_content_chain=locked_content_chain)
        raw_materials, stories, copies = content_chain
        tts_paths = [(package_root / str(beat.get('audio_path', ''))).resolve() for beat in copies[target_slot].get('beats', []) if isinstance(beat, dict) and beat.get('voice_mode') == 'tts']
        receipt['REDACTED_640'] = [_file_identity(path) for path in tts_paths]
        receipt['voice_route'] = voice_route
        _write_cloud_cut_receipt(package_root, receipt, 'audio_ready')
        assert_operation_running(package_root, operation_id)
        if not raw_materials:
            materials_path = package_root / 'REDACTED_160' / 'materials.json'
            try:
                from scripts.aheng_materials import author_materials, committed_materials_available
            except ImportError:
                from aheng_materials import author_materials, committed_materials_available
            try:
                if not committed_materials_available(package_root):
                    preparation_started = time.perf_counter()
                    receipt['model_call_count'] = None
                    _write_cloud_cut_receipt(package_root, receipt, 'audio_ready')
                    preparation = author_materials(package_root, package_name, model=model, timeout_seconds=timeout_seconds, semantic_keywords=[], max_parallel_semantic_batches=max_parallel_builds, speech_need='visual_only')
                    receipt['material_preparation'] = {'elapsed_seconds': round(time.perf_counter() - preparation_started, 6), 'execution_counts': copy.deepcopy(preparation['execution_counts']), 'work_unit_execution': copy.deepcopy(preparation.get('work_unit_execution', {}))}
                    receipt['model_call_count'] = int(preparation['execution_counts']['material_model_calls'])
                    assert_operation_running(package_root, operation_id)
                validate_material_source(package_root, materials_path)
                raw_materials = read_json(materials_path)
                content_chain = (raw_materials, stories, copies)
                receipt['materials_identity'] = _file_identity(materials_path)
                _write_cloud_cut_receipt(package_root, receipt, 'audio_ready')
            except GateError:
                raise
            except Exception as exc:
                message = f'REDACTED_672{exc}'
                receipt['missing_or_invalid_artifacts'] = [message]
                _write_cloud_cut_receipt(package_root, receipt, 'structured_gap')
                return {'ok': False, 'code': 'cloud_cut_materials_gap', 'package_root': str(package_root), 'package_name': package_name, 'slots': [target_slot], 'requested_target': delivery_target, 'completed_stage': 'audio_ready', 'resume_from': 'materials', 'REDACTED_673': {target_slot: {'resume_from': 'materials', 'last_valid_stage': 'copy', 'ready_for_build': False}}, 'project_status': 'not_started', 'export_status': 'not_started', 'requested_target_completed': False, 'error': message, 'missing_or_invalid_artifacts': [message], 'visual_material_gap': None, 'REDACTED_666': str(receipt_path), 'model_call_count': receipt['model_call_count'], 'render_gate_call_count': 0, 'tts_materialization_count': int(receipt['tts_materialization_count'])}
        current_visual_constraints = list(visual_constraints or [])
        try:
            from scripts.aheng_editorial_profile import apply_profile_materials
        except ImportError:
            from aheng_editorial_profile import apply_profile_materials
        raw_materials = apply_profile_materials(package_root, raw_materials)
        constrained_materials, constrained_candidate_ids = _apply_cloud_visual_constraints(raw_materials, current_visual_constraints)
        prior_program, rejected_spans = _cloud_visual_revision_scope(package_root, target_slot, operation, raw_existing_plan, constrained_candidate_ids)
        if isinstance(prior_program, dict):
            raw_existing_plan = _with_display_visual_clock(target_slot, raw_existing_plan)
            if isinstance(existing_plan, dict):
                existing_plan = _with_display_visual_clock(target_slot, existing_plan)
        receipt['constrained_candidate_ids'] = constrained_candidate_ids
        if cover_source_slot:
            try:
                from scripts.aheng_runtime import package_operation_lease
            except ImportError:
                from aheng_runtime import package_operation_lease
            with package_operation_lease(f'{package_name}REDACTED_674', 'REDACTED_675'):
                reuse_current_cover_for_slot(package_root, package_name, str(cover_source_slot), target_slot)
        receipt['cover_render_identity'] = None
        template = stage_bundle_template(phase=PHASE, package_root=package_root, package_name=package_name, slots=[target_slot])
        prepared_covers = {}
        template['authoring_request'] = {'instruction': '', 'scope': f'cloud_cut_tts_{visual_method}', 'editing_profile': 'deterministic_quick_cut_v1', 'visual_contract': copy.deepcopy(visual_contract), 'operation_id': operation_id, 'color_policy': copy.deepcopy(current_operation_for_package(package_root).get('color_policy')), 'visual_layout': visual_layout}
        template['compile_inputs'] = _execution_compile_inputs(prepared_covers)
        template['output_scope'] = {'requested_slots': [target_slot], 'existing_result_slots': sorted(predecessor_plans, key=slot_order_key)}
        project_canonical_audio_mappings([target_slot], content_chain, audio_programs, nodes_by_slot)
        materials, stories, copies = content_chain
        assert_canonical_execution_inputs(package_root, [target_slot], materials, stories, copies, audio_programs)
        snapshot = prepare_execution_snapshot(package_root, [target_slot], content_chain=(constrained_materials, stories, copies), audio_programs=audio_programs, nodes_by_slot=nodes_by_slot, covers=prepared_covers, visual_layout=visual_layout, prepared_reservation_plans=predecessor_plans)
        python_dependencies = {'allocation': snapshot['allocation'], 'production_config': snapshot['production_config'], 'execution_resources': _execution_resources(prepared_covers)}
        canonical_expression_document = copy.deepcopy(copies[target_slot])
        if packaging:
            execution_copies = copy.deepcopy(copies)
            execution_document = execution_copies[target_slot]
            execution_overlays = copy.deepcopy(execution_document.get('overlays', []))
            for overlay in packaging:
                if not any((row.get('beat_index') == overlay.get('beat_index') and row.get('text') == overlay.get('text') for row in execution_overlays)):
                    execution_overlays.append(copy.deepcopy(overlay))
            execution_document['overlays'] = execution_overlays
            copies = execution_copies
            content_chain = (materials, stories, copies)

        def author_expression(slot, plan, document):
            assert_operation_running(package_root, operation_id)
            audio_rework = operation.get('audio_cleanup_rework', {})
            revision_constraints = operation.get('revision_context', {}).get('visual_constraints', [])
            proxy_only_visual_revision = bool(revision_constraints) and all((str(value).startswith(('REDACTED_629', 'REDACTED_630', 'REDACTED_631', 'REDACTED_507', 'REDACTED_632', 'REDACTED_633', 'REDACTED_634', 'REDACTED_626')) for value in revision_constraints))
            prior_expression = raw_existing_plan.get('packaging', {}).get('performance', {}).get('decision') if isinstance(raw_existing_plan, dict) else None
            if proxy_only_visual_revision and isinstance(prior_expression, dict):
                previous_conditions = execution_packaging_conditions(document, raw_existing_plan)['expression']
                current_conditions = execution_packaging_conditions(document, plan)['expression']
                decision = _retime_saved_expression(copy.deepcopy(prior_expression), previous_conditions, current_conditions)
                metrics = {'model_call_count': 0, 'REDACTED_111': None, 'REDACTED_112': None, 'method': decision.get('method'), 'actual_listening': False, 'reused_for_visual_proxy_revision': True}
                receipt['expression_authoring'] = metrics
                _write_cloud_cut_receipt(package_root, receipt, 'expression_reused_visual_proxy_revision')
                return decision
            if audio_rework.get('state') == 'completed' and isinstance(prior_expression, dict) and (not packaging):
                previous_conditions = execution_packaging_conditions(document, raw_existing_plan)['expression']
                current_conditions = execution_packaging_conditions(document, plan)['expression']
                decision = _retime_saved_expression(copy.deepcopy(prior_expression), previous_conditions, current_conditions)
                metrics = {'model_call_count': 0, 'REDACTED_111': None, 'REDACTED_112': None, 'method': decision.get('method'), 'actual_listening': False, 'reused_for_audio_only': True}
                receipt['expression_authoring'] = metrics
                _write_cloud_cut_receipt(package_root, receipt, 'expression_reused_audio_only')
                return decision
            prior_calls = int(receipt.get('model_call_count') or 0)
            receipt['model_call_count'] = None
            _write_cloud_cut_receipt(package_root, receipt, 'expression_requested')
            decision, metrics = _author_cloud_expression(package_root, operation_id, slot, plan, canonical_expression_document if packaging else document, emphasis=packaging, model=model, timeout_seconds=timeout_seconds)
            receipt['expression_authoring'] = metrics
            receipt['model_call_count'] = prior_calls + metrics['model_call_count']
            _write_cloud_cut_receipt(package_root, receipt, 'expression_ready')
            return decision
        selected_projection_id = ''
        if visual_method == 'reuse_existing_visual_program':
            reuse_source_plan = existing_plan if isinstance(existing_plan, dict) else raw_existing_plan
            if not isinstance(reuse_source_plan, dict):
                raise StageContractError('REDACTED_676')
            selection_constraints = [value for value in visual_constraints if not str(value).startswith(('REDACTED_634', 'REDACTED_626', 'REDACTED_629', 'REDACTED_630', 'REDACTED_631', 'REDACTED_507', 'REDACTED_632', 'REDACTED_633'))]
            if selection_constraints:
                raise StageContractError('REDACTED_677')
            projected_program = project_visible_program_to_single_track(target_slot, reuse_source_plan, target_duration_us=int(audio_programs[target_slot]['duration_us']))
            reused_decisions = {target_slot: {'spans': projected_program['spans']}}
            scoped_accents_only = bool(current_visual_constraints) and all((str(v).startswith(('REDACTED_507', 'REDACTED_631', 'REDACTED_630', 'REDACTED_629')) for v in current_visual_constraints))
            if scoped_accents_only and reuse_source_plan['visual_program'].get('visual_layout') == 'single_track':
                projected_program = copy.deepcopy(reuse_source_plan['visual_program'])
                validate_visual_program(projected_program, audio_programs[target_slot])
                reused_decisions[target_slot]['spans'] = projected_program['spans']
            if scoped_accents_only and reuse_source_plan['audio_program'] != audio_programs[target_slot]:
                raise StageContractError('REDACTED_678')
            bundle = _compile_decision_bundle(package_root, package_name, [target_slot], template, reused_decisions, content_chain=content_chain, audio_programs=audio_programs, nodes_by_slot=nodes_by_slot, resources={'production_config': python_dependencies['production_config'], 'execution_resources': python_dependencies['execution_resources'], 'visual_eligibility': {}, 'visual_revisions': {target_slot: {'full_visual_reedit': False}} if scoped_accents_only else {}}, selected_visual_programs={target_slot: projected_program}, packaging_timeout_seconds=timeout_seconds)
            expression_plan = bundle['artifacts'][target_slot]
            if scoped_accents_only:
                for field in ('rhythm', 'captions', 'nodes', 'mix'):
                    expression_plan[field] = copy.deepcopy(reuse_source_plan[field])
            revision_constraints = operation.get('revision_context', {}).get('visual_constraints', [])
            proxy_only_visual_revision = bool(revision_constraints) and all((str(value).startswith(('REDACTED_629', 'REDACTED_630', 'REDACTED_631', 'REDACTED_507', 'REDACTED_632', 'REDACTED_633', 'REDACTED_634', 'REDACTED_626')) for value in revision_constraints))
            if proxy_only_visual_revision and isinstance(raw_existing_plan, dict) and isinstance(raw_existing_plan.get('packaging'), dict):
                expression_plan['packaging'] = copy.deepcopy(raw_existing_plan['packaging'])
                receipt['expression_authoring'] = {'model_call_count': 0, 'method': 'reuse_complete_packaging_for_visual_proxy_revision', 'actual_listening': False, 'reused_for_visual_proxy_revision': True}
            else:
                expression = author_expression(target_slot, expression_plan, copies[target_slot])
                compile_reiyo_expression(expression_plan, copies[target_slot], expression, python_dependencies['production_config'].get('expression_sounds', {}))
            validate_visual_program(projected_program, bundle['artifacts'][target_slot]['audio_program'])
            receipt['visual_decision_summary'] = 'REDACTED_679'
        else:
            if isinstance(prior_program, dict):
                python_dependencies['prior_visual_plans'] = {target_slot: existing_plan or raw_existing_plan}
                python_dependencies['reviewed_sentence_constraints'] = current_visual_constraints
            selection_identity = {key: copy.deepcopy(receipt.get(key)) for key in ('operation_id', 'target_slot', 'materials_identity', 'locked_copy_identity', 'REDACTED_640', 'predecessor_plan_identities', 'visual_constraints', 'visual_contract', 'text_overlays')}
            selection_identity.update(prior_visual_program=prior_program, rejected_spans=rejected_spans)
            visual_options, model_result = _prepare_cloud_visual_selection(package_root, operation_id, selection_identity, target_slot, constrained_materials, audio_programs[target_slot], snapshot['allocation'], packaging, previous_receipt=saved, prior_program=prior_program, rejected_spans=rejected_spans, visual_contract=visual_contract, forbid_person_visuals=any((str(value).strip() == 'REDACTED_680' for value in visual_constraints or [])))
            receipt['visual_decision_summary'] = model_result['slot_selection_summaries'][target_slot]
            receipt['visual_selection_identity'] = _file_identity(package_root / 'REDACTED_83' / 'operations' / operation_id / 'cloud-visual-selection.json')
            _write_cloud_cut_receipt(package_root, receipt, 'visual_selection_ready')
            selected_bundle, selected_decisions = resolve_semantic_visual_selection([target_slot], visual_options, model_result)
            selected_projection_id = str(selected_bundle['semantic_projection_id'])

            def repair_cloud_expression(slot, plan, document, context):
                assert_operation_running(package_root, operation_id)
                decision, metrics = _author_cloud_expression(package_root, operation_id, slot, plan, document, emphasis=packaging, model=model, timeout_seconds=timeout_seconds, visual_repair=context)
                receipt['expression_repair'] = metrics
                return decision
            template['authoring_request'].update(_color_revision_request(operation))
            bundle = compile_forward_plan_bundle(package_root, package_name, [target_slot], template, visual_options, model_result, content_chain=content_chain, audio_programs=audio_programs, nodes_by_slot=nodes_by_slot, python_dependencies=python_dependencies, resolved_selection=(selected_bundle, selected_decisions), expression_author=author_expression, packaging_timeout_seconds=timeout_seconds)
            if isinstance(prior_program, dict):
                _preserve_cloud_visual_cuts(prior_program, bundle['artifacts'][target_slot]['visual_program'], constrained_candidate_ids, rejected_spans)
                validate_visual_program(bundle['artifacts'][target_slot]['visual_program'], audio_programs[target_slot])
                current_plan = bundle['artifacts'][target_slot]
                if current_plan['visual_program'] != prior_program:
                    bundle['artifacts'][target_slot] = _repair_changed_visual_expression(current_plan, copies[target_slot], lambda repair_plan, document, context: repair_cloud_expression(target_slot, repair_plan, document, context), reviewed=lambda windows: _covered_visual_repair(current_plan, package_root, current_visual_constraints, windows))
        final_plan = bundle['artifacts'][target_slot]
        leads = [str(x) for x in current_visual_constraints if str(x).startswith('REDACTED_631')]
        if leads:
            if len(leads) != 1 or visual_method != 'reuse_existing_visual_program' or (not scoped_accents_only) or (final_plan['visual_program'] != reuse_source_plan['visual_program']):
                raise StageContractError('REDACTED_681')
            _insert_spoken_lead(final_plan, constrained_materials, package_root, leads[0])
            receipt['visual_decision_summary'] = 'REDACTED_682'
        showcases = [str(x).partition(':')[2] for x in current_visual_constraints if str(x).startswith('REDACTED_630')]
        if showcases:
            if visual_method != 'reuse_existing_visual_program' or not scoped_accents_only or leads:
                raise StageContractError('REDACTED_683')
            _keep_showcase_full(final_plan, copies[target_slot], showcases)
            receipt['visual_decision_summary'] = 'REDACTED_684'
        trims = [str(x) for x in current_visual_constraints if str(x).startswith('REDACTED_629')]
        if trims:
            if visual_method != 'reuse_existing_visual_program' or not scoped_accents_only or len(current_visual_constraints) != 1:
                raise StageContractError('REDACTED_685')
            from scripts.jianying.plan_builder import _reviewed_tts_edit
            _reviewed_tts_edit(final_plan, trims[0])
            final_plan['packaging']['trim_tts_pickup'] = trims[0]
            receipt['voice_revision'] = 'REDACTED_686'
        _apply_cloud_source_subtitle_masks(final_plan, current_visual_constraints)
        _apply_cloud_source_cleanup_proxies(final_plan, current_visual_constraints, package_root=package_root, slot=target_slot)
        refresh_reiyo_caption_display(final_plan, copies[target_slot])
        for value in current_visual_constraints:
            if str(value).startswith('REDACTED_507'):
                from scripts.jianying.plan_builder import bind_sentence_accents
                changed_grades = _reviewed_sequence(final_plan, package_root, constrained_materials, str(value).split(':', 1)[1])
                _refresh_reviewed_color(package_root, target_slot, final_plan['visual_program'], changed_grades, constrained_materials, operation.get('color_policy'))
                if final_plan['visual_program'] != reuse_source_plan['visual_program']:
                    receipt['visual_decision_summary'] = 'REDACTED_687'
                bind_sentence_accents(final_plan, package_root, str(value).split(':', 1)[1], reference_manifest=operation.get('execution_config', {}).get('expression_reference_manifest'))
                refresh_reiyo_caption_display(final_plan, copies[target_slot])
        if visual_method != 'reuse_existing_visual_program' or any((str(v).startswith('REDACTED_507') for v in current_visual_constraints)):
            from scripts.jianying.plan_builder import select_reference_titles
            select_reference_titles(final_plan)
            from scripts.aheng_action_foley import select_action_sound
            select_action_sound(final_plan)
        if packaging:
            items = final_plan.get('packaging', {}).get('native_templates', {}).get('items', [])
            for requested in packaging:
                if not any((requested['text'] in str(item.get('text', '')) for item in items)):
                    raise StageContractError('REDACTED_688' + requested['text'])
        validate_cloud_required_visuals(target_slot, constrained_materials, bundle['artifacts'][target_slot]['visual_program'], visual_contract)
        draft_path = package_root / 'REDACTED_83' / 'operations' / operation_id / 'execution-draft.json'
        write_json_batch({draft_path: bundle}, allowed_root=package_root / 'REDACTED_83')
        commit = commit_plans(package_root, package_name, [target_slot], draft_path, content_chain=content_chain, validated_bundle=bundle)
        receipt['plan_identity'] = _file_identity(package_root / 'REDACTED_162' / f'{target_slot}REDACTED_85')
        if selected_projection_id:
            receipt['selected_semantic_projection_id'] = selected_projection_id
        _write_cloud_cut_receipt(package_root, receipt, 'plan_committed')
        assert_operation_running(package_root, operation_id)
        builds = build_projects(package_root, package_name, [target_slot], already_validated=True, max_parallel_builds=max_parallel_builds)
        project = _cloud_cut_registered_project(package_root, package_name, target_slot)
        if project is None:
            raise StageContractError('REDACTED_669')
        receipt['project'] = copy.deepcopy(project)
        receipt['audio_reuse'] = audio_reuse
        receipt['builds'] = builds
        final_status = _record_cloud_project_completion(package_root, receipt, operation_id=operation_id, target_slot=target_slot, delivery_target=delivery_target, project=project, plan_path=package_root / 'REDACTED_162' / f'{target_slot}REDACTED_85')
        return {'ok': delivery_target == 'project', 'code': 'cloud_cut_project_built', 'requested_target': delivery_target, 'completed_stage': 'project_built', 'project_status': 'built', 'export_status': 'pending' if delivery_target == 'export' else 'not_requested', 'requested_target_completed': delivery_target == 'project', 'checkpoint': 'project_built', 'render_status': 'pending' if delivery_target == 'export' else 'not_requested', 'operation_status': final_status, 'REDACTED_666': str(receipt_path), 'target_slot': target_slot, 'plan_path': str(package_root / 'REDACTED_162' / f'{target_slot}REDACTED_85'), 'project': project, 'reused_artifacts': {'materials': not bool(receipt.get('material_preparation', {}).get('execution_counts', {}).get('material_commits')), 'locked_copy': True, 'tts': not bool(audio_reuse.get('generated_slots')), 'cover': True}, 'model_call_count': receipt['model_call_count'], 'tts_materialization_count': int(receipt['tts_materialization_count']), 'render_gate_call_count': 0}
    except (StageContractError, ShotAllocationError, CoverError, ForwardProductionError) as exc:
        message = str(exc)
        if receipt.get('status') == 'plan_committed':
            receipt['external_failure'] = message
            _write_cloud_cut_receipt(package_root, receipt, 'external_failure')
            return {'ok': False, 'code': 'cloud_cut_external_failure', 'requested_target': delivery_target, 'completed_stage': 'plan_committed', 'project_status': 'failed', 'export_status': 'not_started', 'requested_target_completed': False, 'checkpoint': 'plan_committed', 'error': message, 'REDACTED_666': str(receipt_path), 'model_call_count': receipt.get('model_call_count', 0), 'render_gate_call_count': 0}
        if receipt.get('status') == 'prepared':
            receipt['missing_or_invalid_artifacts'] = [message]
            _write_cloud_cut_receipt(package_root, receipt, 'structured_gap')
            return {'ok': False, 'code': 'REDACTED_614', 'requested_target': delivery_target, 'completed_stage': 'prepared', 'project_status': 'not_started', 'export_status': 'not_started', 'requested_target_completed': False, 'missing_or_invalid_artifacts': [message], 'incompatible_voice_route': [], 'requested_changes_requiring_authoring': [], 'missing_cover': isinstance(exc, CoverError), 'visual_material_gap': None, 'REDACTED_666': str(receipt_path), 'model_call_count': receipt.get('model_call_count', 0), 'render_gate_call_count': 0}
        completed_stage = str(receipt.get('status', 'audio_ready'))
        if isinstance(exc, CoverError):
            receipt['missing_or_invalid_artifacts'] = [message]
            _write_cloud_cut_receipt(package_root, receipt, 'structured_gap')
            return {'ok': False, 'code': 'cloud_cut_cover_gap', 'requested_target': delivery_target, 'completed_stage': completed_stage, 'project_status': 'not_started', 'export_status': 'not_started', 'requested_target_completed': False, 'missing_cover': True, 'missing_or_invalid_artifacts': [message], 'visual_material_gap': None, 'REDACTED_666': str(receipt_path)}
        if _visual_content_gap_cause(exc) is None:
            receipt['external_failure'] = message
            _write_cloud_cut_receipt(package_root, receipt, completed_stage)
            return {'ok': False, 'code': 'cloud_cut_execution_failure', 'requested_target': delivery_target, 'completed_stage': completed_stage, 'resume_from': 'execution', 'error': message, 'project_status': 'not_started', 'export_status': 'not_started', 'requested_target_completed': False, 'REDACTED_666': str(receipt_path), 'model_call_count': receipt.get('model_call_count', 0), 'render_gate_call_count': 0}
        receipt['visual_gap'] = {'beat_or_event_id': None, 'required_visual_evidence': message, 'exhausted_candidate_ids': [], 'conflicting_predecessor_slots': []}
        failure = exc
        while failure is not None:
            certificate = getattr(failure, 'certificate', None)
            if isinstance(certificate, dict):
                receipt['visual_gap']['arrangement_failure'] = copy.deepcopy(certificate)
                receipt['visual_gap']['conflicting_predecessor_slots'] = sorted({str(slot) for row in certificate.get('constraint_core', []) if row.get('kind') == 'proof_source_exclusion' for slot in row.get('slots', []) if slot in predecessor_plans})
                break
            failure = failure.__cause__
        _write_cloud_cut_receipt(package_root, receipt, 'structured_gap')
        return {'ok': False, 'code': 'cloud_cut_visual_gap', 'requested_target': delivery_target, 'completed_stage': completed_stage, 'resume_from': 'execution', 'error': message, 'project_status': 'not_started', 'export_status': 'not_started', 'requested_target_completed': False, **receipt['visual_gap'], 'REDACTED_666': str(receipt_path), 'model_call_count': receipt.get('model_call_count', 0), 'render_gate_call_count': 0}

def execution_current_text(slots, stories, copies):
    current_text = {slot: {'story_context': {key: copy.deepcopy(stories[slot].get(key)) for key in ('story_id', 'conversion_mode', 'reference_sample_id')}, 'voice_route': copies[slot].get('voice_route'), 'conversion_mode': copies[slot].get('conversion_mode'), 'overlays': copy.deepcopy(copies[slot].get('overlays', [])), 'beats': [{key: copy.deepcopy(beat.get(key)) for key in ('beat_index', 'event_id', 'voice_mode', 'text', 'caption_units', 'subtitle_units') if key in beat} for beat in copies[slot].get('beats', []) if isinstance(beat, dict)]} for slot in slots}
    for slot in slots:
        if copies[slot].get('packaging_owner') == 'execution':
            current_text[slot]['packaging_owner'] = 'execution'
    return current_text

def visual_revision_requirement(plans, targets):
    return {slot: {'target': copy.deepcopy(targets[slot]), 'current_visible_sequence': visual_revision_sequence(plan['visual_program'])} for slot, plan in plans.items()}

def _recovery_visual_revision_scope(package_root, slots, operation, instruction, pending):
    binding = pending['input_binding']
    revision_slots = binding.get('revision_slots', [])
    expected_slots = []
    plans, targets = ({}, {})
    captured = operation.get('revision_context', {}).get('prior_visual_programs', {})
    rebuilding = operation.get('revision_context', {}).get('rebuild_visuals') is True
    for slot in slots:
        path = package_root / 'REDACTED_162' / f'{slot}REDACTED_85'
        plan = read_json(path) if path.is_file() else {}
        target = plan.get('workflow_rejection', {}).get('visual_target')
        if target or (not rebuilding and operation.get('kind') == 'visual'):
            expected_slots.append(slot)
            if not plan or _file_identity(path) not in binding['formal_files']:
                raise StageContractError(f'{slot}REDACTED_689')
            if not rebuilding and slot in captured and (captured[slot] != plan.get('visual_program')) and (not _native_packaging_rejection(package_root, slot, str(operation.get('operation_id', '')))) and (not _rework_owns_current_visual(package_root, slot, operation, plan)):
                raise StageContractError(f'{slot}REDACTED_690')
            plans[slot] = plan
            if target:
                validate_visual_edit_target(target, visual_revision_sequence(plan['visual_program']))
                targets[slot] = target
    if set(revision_slots) != set(expected_slots):
        raise StageContractError('REDACTED_691')
    missing = {s: p for s, p in plans.items() if s not in targets}
    if missing:
        text = execution_current_text(missing, {s: read_json(package_root / 'REDACTED_160' / f'{s}_story.json') for s in missing}, {s: read_json(package_root / 'REDACTED_161' / f'{s}_copy.json') for s in missing})
        resolved, _ = resolve_visual_edit_target(package_root, instruction, missing, text, model=None, timeout_seconds=0, read_only=True)
        targets.update(resolved)
    for slot, plan in plans.items():
        projected = project_visual_revision(slot, plan['visual_program'], targets[slot], plan['audio_program'], pending['visual_options']['__joint__']['candidate_catalog'], package_root=package_root)
        scope = {k: projected[k] for k in ('target', 'editable_anchors', 'preserved_intervals')}
        if scope != binding.get('visual_revision_scope', {}).get(slot):
            raise StageContractError(f'{slot}REDACTED_692')
    return visual_revision_requirement(plans, targets)

def resolve_visual_edit_target(package_root: Path, instruction: str, plans: dict[str, dict[str, Any]], current_text: dict[str, Any], *, model: str | None, timeout_seconds: int, read_only: bool=False) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    started = time.perf_counter()
    sequence = {slot: visual_revision_sequence(plan['visual_program']) for slot, plan in plans.items()}
    targets = {slot: explicit_visual_edit_target(instruction, sequence[slot], int(plan['visual_program']['duration_us'])) for slot, plan in plans.items()}
    missing = {slot: sequence[slot] for slot, target in targets.items() if target is None}
    call_count = 0
    if missing:
        request, schema = visual_edit_target_request(instruction, missing, {slot: current_text[slot] for slot in missing})
        if read_only:
            returned = None
            for path in sorted((package_root / 'REDACTED_83').glob('REDACTED_693')):
                record = read_json(path)
                work = record.get('work_identity', {})
                original = work.get('input', {})
                if work.get('kind') == 'visual_edit_target' and {k: v for k, v in original.items() if k != 'current_canvas_pictures'} == request and isinstance(record.get('response_text'), str):
                    answer = model_authoring._parse_response_object(record['response_text'])
                    if list(Draft202012Validator(schema).iter_errors(answer)):
                        raise StageContractError('REDACTED_694')
                    if returned is not None and returned != answer:
                        raise StageContractError('REDACTED_695')
                    returned = answer
            if returned is None:
                raise StageContractError('REDACTED_696')
            targets.update(returned)
            for slot, target in targets.items():
                validate_visual_edit_target(target, sequence[slot])
            return (targets, {'model_call_count': 0, 'elapsed_seconds': time.perf_counter() - started})
        try:
            from scripts.edit_plan_preflight import composition_review_input
        except ImportError:
            from edit_plan_preflight import composition_review_input
        pictures, images = composition_review_input({slot: plans[slot] for slot in missing}, package_root)
        request['current_canvas_pictures'] = pictures
        work_identity = {'kind': 'visual_edit_target', 'input': request, 'implementation_version': 1}
        response_path = package_root / 'REDACTED_83' / 'visual-model-response.json'
        cached = model_authoring.saved_response_record_for_work(response_path, work_identity)
        runner = model_authoring.CodexRunner(model=model, timeout_seconds=timeout_seconds)
        returned = runner('REDACTED_697' + json.dumps(request, ensure_ascii=False), schema, images=images, response_record_path=response_path, work_identity=work_identity)
        errors = list(Draft202012Validator(schema).iter_errors(returned))
        if errors:
            raise StageContractError('REDACTED_698' + errors[0].message)
        targets.update(returned)
        call_count = int(cached is None)
    for slot, target in targets.items():
        validate_visual_edit_target(target, sequence[slot])
    return (targets, {'model_call_count': call_count, 'elapsed_seconds': round(time.perf_counter() - started, 6)})

def _recompile_redundant_titles(package_root, package_name, slots, operation, *, build_after_commit, max_parallel_builds):
    operation_id = str(operation.get('operation_id', ''))
    rejections = {slot: _native_packaging_rejection(package_root, slot, operation_id) for slot in slots}
    if not all((row.get('material_kinds') == ['text'] and re.search('REDACTED_699', str(row.get('reason', ''))) for row in rejections.values())):
        return None
    stories, copies = load_formal_copy_chain_for_mechanical_update(package_root, slots)
    plans = {}
    for slot in slots:
        plan = read_json(_plan_paths(package_root, [slot])[slot])
        before = copy.deepcopy(plan['packaging'])
        refresh_reiyo_caption_display(plan, copies[slot])
        after = plan['packaging']
        old_titles = before.get('performance', {}).get('titles', [])
        new_titles = after.get('performance', {}).get('titles', [])
        expected = copy.deepcopy(before)
        expected['performance']['titles'] = new_titles
        if len(new_titles) >= len(old_titles) or after != expected:
            return None
        project = plan['project']
        project.pop('preserved_outro_source', None)
        project['name'], project['execution_revision'] = _next_jianying_project_identity(package_name, slot, str(project['drafts_root']))
        row = rejections[slot]
        after.setdefault('REDACTED_92', {})['REDACTED_269'] = {'operation_id': operation_id, 'REDACTED_270': row['REDACTED_271'], 'review_feedback': row['reason']}
        plans[slot] = plan
    materials_path = package_root / 'REDACTED_160' / 'materials.json'
    validate_material_source(package_root, materials_path)
    bundle = stage_bundle_template(phase=PHASE, package_root=package_root, package_name=package_name, slots=slots, artifacts=plans)
    _validate_plan_documents(package_root, package_name, slots, plans, content_chain=(read_json(materials_path), stories, copies))
    draft_path = package_root / 'REDACTED_83' / 'REDACTED_700'
    write_json_batch({draft_path: bundle}, allowed_root=package_root / 'REDACTED_83')
    commit = commit_plans(package_root, package_name, slots, draft_path, validated_bundle=bundle)
    clear_committed_native_packaging_rejections(package_root, slots, operation_id, package_root / 'REDACTED_83' / 'execution-model-result.json')
    result = {'ok': True, 'phase': PHASE, 'slots': slots, 'commit': commit, 'path': 'REDACTED_701'}
    if build_after_commit:
        result['project_builds'] = build_projects(package_root, package_name, slots, already_validated=True, max_parallel_builds=max_parallel_builds)
    return result

def _recompile_registered_outro(package_root: Path, package_name: str, slots: list[str], operation: dict[str, Any], *, build_after_commit: bool, max_parallel_builds: int) -> dict[str, Any] | None:
    try:
        from scripts.aheng_outro import explicit_outro_removal, compile_non_food_outro_omission, compile_outro_removal, outro_omitted
        from scripts.aheng_product_cover import uses_subject_cover
        from scripts.jianying.plan_builder import capture_preserved_outro_source
    except ImportError:
        from aheng_outro import explicit_outro_removal, compile_non_food_outro_omission, compile_outro_removal, outro_omitted
        from aheng_product_cover import uses_subject_cover
        from jianying.plan_builder import capture_preserved_outro_source
    explicit_removal = bool(operation.get('kind') == 'visual' and explicit_outro_removal(operation.get('user_text', '')))
    non_food_not_applicable = uses_subject_cover(package_root)
    if not explicit_removal and (not non_food_not_applicable):
        return None
    requested_slots = set(slots)
    operation_slots = set(operation.get('scope_slots', []))
    if not requested_slots or not requested_slots <= operation_slots:
        raise StageContractError('REDACTED_702')
    plan_paths = _plan_paths(package_root, slots)
    if not all((path.is_file() for path in plan_paths.values())):
        return None
    previous = {slot: read_json(path) for slot, path in plan_paths.items()}
    if all((outro_omitted(plan) for plan in previous.values())):
        if requested_slots == operation_slots and all((plan['packaging']['outro_omission']['operation_id'] == operation['operation_id'] for plan in previous.values())):
            clear_preserved_execution_visual_gaps(package_root, slots)
        return None
    materials_path = package_root / 'REDACTED_160' / 'materials.json'
    validate_material_source(package_root, materials_path)
    stories, copies = load_formal_copy_chain_for_mechanical_update(package_root, slots)
    materials = read_json(materials_path)
    plans = {}
    for slot in slots:
        if outro_omitted(previous[slot]):
            plans[slot] = copy.deepcopy(previous[slot])
            continue
        source = capture_preserved_outro_source(package_root, slot, previous[slot])
        plan = compile_outro_removal(previous[slot], operation, source) if explicit_removal else compile_non_food_outro_omission(previous[slot], operation, source)
        project = plan['project']
        project['name'], project['execution_revision'] = _next_jianying_project_identity(package_name, slot, str(project['drafts_root']))
        plans[slot] = plan
    bundle = stage_bundle_template(phase=PHASE, package_root=package_root, package_name=package_name, slots=slots, artifacts=plans)
    _validate_plan_documents(package_root, package_name, slots, plans, content_chain=(materials, stories, copies))
    draft_path = package_root / 'REDACTED_83' / 'REDACTED_700'
    write_json_batch({draft_path: bundle}, allowed_root=package_root / 'REDACTED_83')
    commit = commit_plans(package_root, package_name, slots, draft_path, validated_bundle=bundle)
    cleared = clear_preserved_execution_visual_gaps(package_root, slots)
    result = {'ok': True, 'phase': PHASE, 'path': 'REDACTED_703', 'slots': slots, 'commit': commit, 'cleared_visual_gaps': cleared, 'metrics': {'model_call_count': 0, 'final_status': 'plan_committed'}}
    if build_after_commit:
        result['project_builds'] = build_projects(package_root, package_name, slots, already_validated=True, max_parallel_builds=max_parallel_builds)
        result['metrics']['final_status'] = 'project_built'
    return result

def _controlled_visual_gap_copy_revision(package_root: Path, slot: str, document: dict[str, Any]) -> bool:
    try:
        from scripts.jianying.plan_builder import _validated_controlled_short_duration
    except ImportError:
        from jianying.plan_builder import _validated_controlled_short_duration
    return _validated_controlled_short_duration({'package': {'root': str(package_root), 'slot': slot}, 'project': {'REDACTED_502': document.get('REDACTED_503', {})}})

def _validate_measured_voice_duration(package_root: Path, slot: str, story: dict[str, Any], audio_program: dict[str, Any], copy_document: dict[str, Any]) -> None:
    duration = int(audio_program['duration_us']) / 1000000
    mode = str(story.get('conversion_mode', ''))
    requirement = story.get('duration_requirement')
    requirement = requirement if isinstance(requirement, dict) else None
    if conversion_duration_in_range(mode, duration, requirement):
        return
    if _complete_original_natural_duration_allowed(package_root, story, copy_document, requirement) or complete_reference_natural_duration_allowed(package_root, story, copy_document, requirement):
        return
    minimum, maximum, inclusive = conversion_duration_bounds(mode, requirement)
    explicit_duration = bool(requirement and requirement.get('kind') not in (None, '', 'none'))
    if duration < minimum and (not explicit_duration) and _controlled_visual_gap_copy_revision(package_root, slot, copy_document):
        return
    task_id = str(story.get('direction_task_id', ''))
    message = f'{slot}REDACTED_704{duration:.3f}REDACTED_705{mode}REDACTED_706'
    if not re.fullmatch('REDACTED_707', task_id):
        raise StageContractError(message + 'REDACTED_708')
    raise StageContractError(json.dumps({'error': {'code': 'creative_duration_out_of_range', 'stage': 'direction', 'repairable': False, 'function': '_validate_measured_voice_duration', 'result_path': str(package_root / 'REDACTED_83' / f'REDACTED_709{task_id}REDACTED_85'), 'message': message, 'measurement_kind': 'measured', 'issues': [{'slot': slot, 'total_seconds': duration, 'minimum': minimum, 'maximum': maximum, 'maximum_inclusive': inclusive}], 'REDACTED_4': 'REDACTED_710'}}, ensure_ascii=False))

def _complete_original_natural_duration_allowed(package_root: Path, story: dict[str, Any], copy_document: dict[str, Any], duration_requirement: dict[str, Any] | None) -> bool:
    if story.get('conversion_mode') != 'real_voice_short_conversion' or story.get('minimum_non_cta_original_events') != 1 or (duration_requirement or {}).get('kind') not in (None, '', 'none') or (story.get('delivery_story', {}).get('voice_route') != 'original_only') or (copy_document.get('voice_route') != 'original_only'):
        return False
    delivery_beats = story.get('delivery_story', {}).get('beats', [])
    source_event_ids = {str(beat.get('source_event_id', '')).strip() for beat in delivery_beats if isinstance(beat, dict) and beat.get('origin') == 'original'}
    if not source_event_ids or any((not isinstance(beat, dict) or beat.get('origin') != 'original' for beat in delivery_beats)):
        return False
    decisions = copy_document.get('resolved_voice_sequence', [])
    if not isinstance(decisions, list) or not decisions:
        return False
    try:
        materials = read_json(package_root / 'REDACTED_160' / 'materials.json')
        try:
            from scripts.aheng_creative_authoring import compile_dialogue_registry
        except ImportError:
            from aheng_creative_authoring import compile_dialogue_registry
        dialogue_by_id = {str(row.get('source_event_id', '')): row for row in compile_dialogue_registry(package_root, materials) if isinstance(row, dict) and str(row.get('source_event_id', ''))}
    except (OSError, ValueError, TypeError):
        return False
    resolved_ids: set[str] = set()
    for decision in decisions:
        if not isinstance(decision, dict):
            return False
        source_event_id = str(decision.get('source_event_id', '')).strip()
        dialogue = dialogue_by_id.get(source_event_id)
        if decision.get('voice_mode') != 'original' or decision.get('decision') not in {'keep_original', 'trim_original'} or (not isinstance(dialogue, dict)) or (not _registered_complete_original_coverage(package_root, dialogue, decision)):
            return False
        resolved_ids.add(source_event_id)
    return resolved_ids == source_event_ids

def author_single_success_path(package_root: Path, package_name: str, slots: list[str], *, model: str | None=None, timeout_seconds: int=1200, instruction: str='', build_after_commit: bool=False, max_parallel_builds: int=0, prepared_covers: dict[str, dict[str, Any]] | None=None) -> dict[str, Any]:
    started = time.perf_counter()
    operation = current_operation_for_package(package_root)
    operation_kind = str(operation.get('kind', '')).strip()
    title_result = _recompile_redundant_titles(package_root, package_name, slots, operation, build_after_commit=build_after_commit, max_parallel_builds=max_parallel_builds)
    if title_result is not None:
        return title_result
    packaging_result = _recompile_registered_outro(package_root, package_name, slots, operation, build_after_commit=build_after_commit, max_parallel_builds=max_parallel_builds)
    if packaging_result is not None:
        return packaging_result
    visual_layout = resolve_visual_layout(operation.get('visual_layout') or current_requirement_for_package(package_root).get('visual_layout'), default=DUAL_TRACK)
    if visual_layout == SINGLE_TRACK and is_cloud_operation(operation):
        raise StageContractError('REDACTED_711')
    try:
        recovered_plans = validate_plans(package_root, package_name, slots)
    except (StageContractError, ProjectControlError):
        for path in _plan_paths(package_root, slots).values():
            if path.is_file():
                read_json(path)
        recovered_plans = {}
    recovered_project_failed = any((_project_has_failed_native_finish(str(recovered_plans[slot].get('project', {}).get('name', ''))) for slot in slots if slot in recovered_plans))
    if set(recovered_plans) == set(slots) and (not (build_after_commit and recovered_project_failed)):
        recovered: dict[str, Any] = {'ok': True, 'phase': PHASE, 'path': 'REDACTED_712', 'slots': slots, 'commit': {'ok': True, 'phase': PHASE, 'slots': slots, 'outputs': [str(path) for path in _plan_paths(package_root, slots).values()]}, 'metrics': {'run_wall_seconds': 0.0, 'stage_wall_seconds': {'input_preparation': 0.0}, 'allocation_compute_count': 0, 'model_call_count': 0, 'requested_frame_count': 0, 'frame_cache_hit_count': 0, 'decoder_process_count': 0, 'REDACTED_713': 'plan_committed', 'final_status': 'plan_committed'}}
        if build_after_commit:
            build_started = time.perf_counter()
            recovered['project_builds'] = build_projects(package_root, package_name, slots, already_validated=True, max_parallel_builds=max_parallel_builds)
            recovered['metrics']['stage_wall_seconds']['project_build'] = round(time.perf_counter() - build_started, 6)
            recovered['metrics']['REDACTED_713'] = 'project_built'
            recovered['metrics']['final_status'] = 'project_built'
        recovered['metrics']['run_wall_seconds'] = round(time.perf_counter() - started, 6)
        return recovered
    input_started = time.perf_counter()
    rebuild_visuals = operation.get('revision_context', {}).get('rebuild_visuals') is True
    visual_baselines = {slot: _with_display_visual_clock(slot, read_json(path)) for slot, path in _plan_paths(package_root, slots).items() if path.is_file()} if operation_kind == 'visual' and (not rebuild_visuals) else {}
    prior_plans = {} if rebuild_visuals else visual_baselines
    if visual_baselines and len(visual_baselines) != len(slots):
        missing = sorted(set(slots) - set(visual_baselines))
        raise StageContractError('REDACTED_714' + ', '.join(missing))
    qa_targets = {}
    for slot, path in _plan_paths(package_root, slots).items():
        if path.is_file():
            prior = prior_plans.get(slot)
            if prior is None:
                prior = _with_display_visual_clock(slot, read_json(path))
            target = prior.get('workflow_rejection', {}).get('visual_target')
            if target:
                validate_visual_edit_target(target, visual_revision_sequence(prior['visual_program']))
                prior_plans[slot] = prior
                qa_targets[slot] = copy.deepcopy(target)
            elif prior.get('workflow_rejection', {}).get('scope_kind') == 'packaging' and prior['workflow_rejection'].get('operation_id') == operation.get('operation_id'):
                assert_current_stage(package_root, 'execution', slot, allow_packaging_rejection=True)
                prior_plans[slot] = prior
                qa_targets[slot] = {'status': 'unchanged', 'visible_ids': [], 'reason': 'REDACTED_715'}
    captured = operation.get('revision_context', {}).get('prior_visual_programs', {})
    for slot, plan in prior_plans.items():
        if not rebuild_visuals and slot in captured and (captured[slot] != plan.get('visual_program')) and (not _native_packaging_rejection(package_root, slot, str(operation.get('operation_id', '')))) and (not _rework_owns_current_visual(package_root, slot, operation, plan)):
            raise StageContractError(f'{slot}REDACTED_716')
    template = stage_bundle_template(phase=PHASE, package_root=package_root, package_name=package_name, slots=slots)
    prepared_covers = {}
    template['authoring_request'] = {'instruction': instruction.strip(), 'scope': 'canonical_visual_choice', **_color_revision_request(operation), 'visual_selection_policy': current_operation_for_package(package_root).get('visual_selection_policy'), 'editing_profile': current_operation_for_package(package_root).get('editing_profile'), 'color_policy': copy.deepcopy(current_operation_for_package(package_root).get('color_policy')), 'visual_layout': visual_layout}
    template['compile_inputs'] = _execution_compile_inputs(prepared_covers)
    if visual_baselines:
        content_chain = _load_content_chain(package_root, slots)
        audio_programs = {slot: copy.deepcopy(visual_baselines[slot]['audio_program']) for slot in slots}
        nodes_by_slot = {slot: copy.deepcopy(visual_baselines[slot]['nodes']) for slot in slots}
        audio_reuse = {'reused_slots': list(slots), 'reason': 'visual_only_current_plan'}
    else:
        content_chain, audio_programs, nodes_by_slot, audio_reuse = _prepare_execution_audio(package_root, slots)
        project_canonical_audio_mappings(slots, content_chain, audio_programs, nodes_by_slot)
    materials, stories, copies = content_chain
    assert_canonical_execution_inputs(package_root, slots, materials, stories, copies, audio_programs)
    for slot in slots:
        _validate_measured_voice_duration(package_root, slot, stories[slot], audio_programs[slot], copies[slot])
    snapshot = prepare_execution_snapshot(package_root, slots, content_chain=content_chain, audio_programs=audio_programs, nodes_by_slot=nodes_by_slot, covers=prepared_covers, visual_layout=visual_layout)
    reservation_plans = snapshot['reservation_plans']
    allocation = snapshot['allocation']
    production_config = snapshot['production_config']
    template['output_scope'] = {'requested_slots': list(slots), 'existing_result_slots': sorted(reservation_plans, key=slot_order_key)}
    context = build_execution_context(package_root, package_name, slots, prepared_audio=audio_programs, prepared_nodes=nodes_by_slot, prepared_covers=prepared_covers, prepared_content_chain=content_chain, instruction=instruction, prepared_reservation_plans=reservation_plans, prepared_allocation=allocation, prepared_production_config=production_config, visual_layout=visual_layout)
    input_seconds = time.perf_counter() - input_started
    model_input = context['model_input']
    python_dependencies = context['python_dependencies']
    if visual_baselines:
        python_dependencies['prior_visual_plans'] = visual_baselines
    visual_revisions = {}
    scope_metrics = {'model_call_count': 0, 'elapsed_seconds': 0.0}
    if prior_plans:
        targets = dict(qa_targets)
        user_plans = {slot: plan for slot, plan in prior_plans.items() if slot not in qa_targets}
        if user_plans:
            user_targets, scope_metrics = resolve_visual_edit_target(package_root, model_input['current_operation']['instruction'], user_plans, model_input['current_text'], model=model, timeout_seconds=timeout_seconds)
            targets.update(user_targets)
        candidates = {row['candidate_id']: row for row in materials['visual_candidates']}
        visual_revisions = {slot: project_visual_revision(slot, prior_plans[slot]['visual_program'], targets[slot], audio_programs[slot], candidates, package_root=package_root) for slot in prior_plans}
        for slot in prior_plans:
            visual_revisions[slot]['prior_packaging'] = copy.deepcopy(prior_plans[slot]['packaging'])
        model_input['current_operation']['visual_revision_scope'] = visual_revision_requirement(prior_plans, targets)
        python_dependencies['prior_visual_plans'] = prior_plans
    option_paths = visual_option_artifact_paths(package_root, slots)
    visual_options_binding = _visual_options_input_binding(package_root, slots, audio_programs=audio_programs, reservation_plans=reservation_plans, prior_plans=prior_plans, instruction=instruction, visual_layout=visual_layout, visual_revisions=visual_revisions, materials=materials, allocation=allocation)
    option_started = time.perf_counter()
    if template['authoring_request'].get('visual_selection_policy'):
        visual_options_binding['visual_selection_policy'] = template['authoring_request']['visual_selection_policy']
    model_result_path = package_root / 'REDACTED_83' / 'execution-model-result.json'
    saved_model_record = read_json(model_result_path) if model_result_path.is_file() else {}
    current_operation_id = str(model_input['current_operation'].get('operation_id', ''))
    content_exclusions = _visual_content_exclusions(package_root, saved_model_record, slots)
    if content_exclusions:
        visual_options_binding['content_exclusions'] = content_exclusions
    saved_arrangement = _restore_visual_arrangement_input(package_root, slots, visual_options_binding, _scoped_visual_selection_record(saved_model_record, slots, current_operation_id), operation_id=current_operation_id)
    content_recovery = _unavailable_selection_recovery(saved_model_record, model_result_path, slots, current_subject_contract=VISUAL_SUBJECT_AVAILABILITY)
    deterministic_quick_cut = str(template['authoring_request'].get('editing_profile', '')) == 'deterministic_quick_cut_v1'
    if content_recovery and (not deterministic_quick_cut) and _restore_visual_arrangement_input(package_root, slots, visual_options_binding, {key: value for key, value in saved_model_record.items() if key != 'pending_arrangement_input'}, operation_id=current_operation_id, review_boundary_only=True):
        return {'ok': False, 'phase': PHASE, 'slots': list(slots), 'resume_from': PHASE, 'requested_target_completed': False, 'REDACTED_717': content_recovery, 'metrics': {'run_wall_seconds': round(time.perf_counter() - started, 6), 'model_call_count': 0, 'allocation_compute_count': 0}}
    visual_options: dict[str, dict[str, Any]] | None = saved_arrangement['visual_options'] if saved_arrangement else None
    if visual_options is None and all((option_paths[key].is_file() for key in [*slots, '__joint__'])):
        cached_joint = read_json(option_paths['__joint__'])
        cached_options = {**{key: read_json(option_paths[key]) for key in slots}, '__joint__': cached_joint} if cached_joint.get('schema_version') == VISUAL_OPTIONS_SCHEMA_VERSION else {}
        if bool(cached_options) and all((cached_options[key].get('schema_version') == VISUAL_OPTIONS_SCHEMA_VERSION for key in [*slots, '__joint__'])) and (cached_options['__joint__'].get('input_binding') == visual_options_binding) and (cached_options['__joint__'].get('selection_mode') == 'candidates_then_selected_cuts'):
            visual_options = cached_options
    if visual_options is None:
        visual_options = compile_visual_candidate_catalog(package_root, slots, materials, stories, copies, audio_programs, python_dependencies['allocation'], visual_layout=visual_layout, visual_revisions=visual_revisions or None)
        visual_options['__joint__']['input_binding'] = visual_options_binding
    editing_profile = str(template['authoring_request'].get('editing_profile', '')).strip()
    if editing_profile:
        visual_options['__joint__']['editing_profile'] = editing_profile
        for slot in slots:
            visual_options[slot]['editing_profile'] = editing_profile
    for slot in slots:
        visual_options[slot]['rejected_visual_option_ids'] = sorted(content_exclusions.get(slot, {}).get('options', {}))
        visual_options[slot]['rejected_visual_source_ranges'] = [{'source_id': str(Path(value['source_identity']['path']).relative_to(package_root)), 'source_range_us': copy.deepcopy(value['source_range_us'])} for value in content_exclusions.get(slot, {}).get('options', {}).values()]
        if visual_options_binding.get('visual_selection_policy'):
            visual_options[slot]['visual_selection_policy'] = visual_options_binding['visual_selection_policy']
    option_seconds = time.perf_counter() - option_started
    model_result_path = package_root / 'REDACTED_83' / 'execution-model-result.json'
    bundle = None
    selection = None
    model_calls_this_run = 0
    compile_seconds = 0.0
    compile_started = None
    expression_repair_calls = []

    def repair_selected_expression(slot, plan, document, context):
        operation_id = str(model_input['current_operation'].get('operation_id', ''))
        assert_operation_running(package_root, operation_id)
        decision, metrics = _author_cloud_expression(package_root, operation_id, slot, plan, document, emphasis=[], model=model, timeout_seconds=timeout_seconds, visual_repair=context)
        expression_repair_calls.append(metrics)
        return decision
    assert_operation_running(package_root, str(model_input['current_operation'].get('operation_id', '')))
    try:
        selection = _author_visual_selection(package_root, package_name, slots, visual_options, model_input, model_result_path=model_result_path, response_record_path=model_result_path.with_name('visual-model-response.json'), model=model, timeout_seconds=timeout_seconds)
        model_calls_this_run = int(selection['model_call_count'])
        compile_started = time.perf_counter()
        bundle = compile_forward_plan_bundle(package_root, package_name, slots, template, visual_options, selection['result'], content_chain=content_chain, audio_programs=audio_programs, nodes_by_slot=nodes_by_slot, python_dependencies=python_dependencies, expression_repair_author=repair_selected_expression, packaging_timeout_seconds=timeout_seconds)
        model_calls_this_run += sum((int(row.get('model_call_count') or 0) for row in expression_repair_calls))
    except JointBindingGap as exc:
        checkpoint = getattr(exc, 'checkpoint', None)
        if not checkpoint or read_json(model_result_path) != checkpoint:
            raise
        return {'ok': False, 'phase': PHASE, 'slots': list(slots), 'resume_from': PHASE, 'requested_target_completed': False, 'REDACTED_717': exc.recovery(model_result_path, {}), 'metrics': {'run_wall_seconds': round(time.perf_counter() - started, 6), 'model_call_count': model_calls_this_run + getattr(exc, 'model_call_count', 0)}}
    except StageContractError as exc:
        if not isinstance(exc.__cause__, VisualSelectionGap):
            raise
        if selection is None and (not getattr(exc.__cause__, 'REDACTED_537', False)):
            raise
        return {'ok': False, 'phase': PHASE, 'slots': list(slots), 'resume_from': PHASE, 'requested_target_completed': False, 'REDACTED_717': _saved_selection_recovery(exc.__cause__, model_result_path), 'metrics': {'run_wall_seconds': round(time.perf_counter() - started, 6), 'model_call_count': model_calls_this_run}}
    finally:
        if compile_started is not None:
            compile_seconds += time.perf_counter() - compile_started
    model_call_count = model_calls_this_run + scope_metrics['model_call_count']
    model_seconds = selection['model_seconds']
    image_seconds = selection['image_seconds']
    image_input = selection['image_input']
    shortlist = selection['shortlist']
    compile_started = time.perf_counter()
    persisted_visual_options = selected_visual_option_artifacts(slots, visual_options)
    visual_option_writes: dict[Path, dict[str, Any]] = {}
    for key in [*slots, '__joint__']:
        path = option_paths[key]
        current = read_json(path) if path.is_file() else None
        if current != persisted_visual_options[key]:
            visual_option_writes[path] = persisted_visual_options[key]
    if visual_option_writes:
        write_json_batch(visual_option_writes, allowed_root=package_root / 'REDACTED_514')
    draft_path = package_root / 'REDACTED_83' / 'execution-draft.json'
    write_json_batch({draft_path: bundle}, allowed_root=package_root / 'REDACTED_83')
    commit = commit_plans(package_root, package_name, slots, draft_path, content_chain=content_chain, validated_bundle=bundle)
    cleared_native_packaging = clear_committed_native_packaging_rejections(package_root, slots, current_operation_id, model_result_path)
    assembly_seconds = time.perf_counter() - compile_started
    result: dict[str, Any] = {'ok': True, 'phase': PHASE, 'path': 'canonical_forward_only', 'slots': slots, 'visual_options': {key: str(option_paths[key]) for key in [*slots, '__joint__']}, 'model_result': str(model_result_path), 'draft': str(draft_path), 'commit': commit, 'audio_reuse': audio_reuse, 'metrics': {'run_wall_seconds': 0.0, 'stage_wall_seconds': {'input_preparation': round(input_seconds, 6), 'visual_option_compile': round(option_seconds, 6), 'image_preparation': round(image_seconds, 6), 'visual_choice': round(model_seconds, 6), 'visual_edit_scope': scope_metrics['elapsed_seconds'], 'plan_compile': round(compile_seconds, 6), 'final_assembly_and_commit': round(assembly_seconds, 6), 'composition_preflight': 0.0}, 'allocation_compute_count': 1, 'selected_candidate_count': len(persisted_visual_options['__joint__']['selected_candidate_ids']), 'preselection_placement_count': 0, 'selected_cut_count': sum((len(visual_options[slot].get('options', [])) for slot in slots)), 'model_call_count': model_call_count, 'model_elapsed_seconds': round(model_seconds, 6), 'cache_hits': len(audio_reuse.get('reused_slots', [])), 'manual_intervention_seconds': 0, 'final_status': 'plan_committed', 'requested_frame_count': int(image_input.get('requested_frame_count', 0)), 'frame_cache_hit_count': int(image_input.get('frame_cache_hit_count', 0)), 'decoder_process_count': int(image_input.get('decoder_process_count', 0)), 'visual_retrieval_contract_version': shortlist.get('contract_version'), 'bound_anchor_shot_relations': int(shortlist.get('bound_anchor_shot_relations', 0)), 'normal_minimum_shots_per_anchor': int(shortlist.get('normal_minimum_shots_per_anchor', 0)), 'REDACTED_713': 'none'}, 'exact_frame_page_count': int(image_input['image_page_count'])}
    if build_after_commit:
        build_started = time.perf_counter()
        result['project_builds'] = build_projects(package_root, package_name, slots, already_validated=True, max_parallel_builds=max_parallel_builds)
        result['metrics']['stage_wall_seconds']['composition_preflight'] = round(sum((float(row.get('composition_preflight_seconds', 0.0)) for row in result['project_builds'])), 6)
        result['metrics']['stage_wall_seconds']['project_build'] = round(time.perf_counter() - build_started, 6)
        result['metrics']['final_status'] = 'project_built'
    result['metrics']['run_wall_seconds'] = round(time.perf_counter() - started, 6)
    return result

def assert_subtitle_plan_preserved(previous: dict[str, Any], current: dict[str, Any]) -> None:
    prior_expression = previous.get('packaging', {}).get('performance', {})
    current_expression = current.get('packaging', {}).get('performance', {})
    if prior_expression.get('method') == 'reiyo_expression_v1':
        if current_expression.get('promotions') == []:
            if prior_expression.get('decision') != current_expression.get('decision'):
                raise StageContractError('REDACTED_718')
        else:
            try:
                from scripts.jianying.plan_builder import reiyo_project_promotions
            except ModuleNotFoundError:
                from jianying.plan_builder import reiyo_project_promotions
            projected = reiyo_project_promotions(prior_expression['promotions'], current_expression['caption_clock'])
            if projected != current_expression['promotions']:
                raise StageContractError('REDACTED_719')

    def protected(plan: dict[str, Any]) -> dict[str, Any]:
        value = copy.deepcopy(plan)
        for key in ('REDACTED_81', 'workflow_rejection', 'program_structure_audit'):
            value.pop(key, None)
        for key in ('name', 'execution_revision'):
            value.get('project', {}).pop(key, None)
        for node in value.get('nodes', []):
            node['spoken_caption_text'] = node.get('spoken_caption_text', node.get('caption_text', node.get('text', '')))
            node.pop('caption_text', None)
        performance = value.get('packaging', {}).get('performance', {})
        if performance.get('method') == 'reiyo_expression_v1':
            performance.setdefault('authoring_caption_clock', copy.deepcopy(performance['caption_clock']))
            performance.pop('promotions')
            performance.pop('caption_clock')
            value.get('packaging', {}).pop('native_templates', None)
            for sound in value['packaging']['sfx']:
                anchor = sound['selection']['anchor']
                if anchor['kind'] == 'visual_landing':
                    anchor.pop('text', None)
        return value
    if protected(previous) != protected(current):
        raise StageContractError('REDACTED_720')

def _assert_subtitle_copy_projection(previous: dict[str, Any], current_inputs: list[dict[str, Any]]) -> None:

    def spoken_copy(inputs: list[dict[str, Any]]) -> dict[str, Any]:
        matches = [row.get('projection') for row in inputs if row.get('consumes') == 'copy']
        if len(matches) != 1 or not isinstance(matches[0], dict):
            raise StageContractError('REDACTED_721')
        value = copy.deepcopy(matches[0])
        for beat in value.get('beats', []):
            beat.pop('subtitle_units', None)
        return value
    if spoken_copy(previous.get('REDACTED_81', {}).get('inputs', [])) != spoken_copy(current_inputs):
        raise StageContractError('REDACTED_722')

def _project_subtitle_display(plan: dict[str, Any], document: dict[str, Any], slot: str, *, reconcile_demonstrations=False) -> None:
    beats = document.get('beats', [])
    segments = plan.get('audio_program', {}).get('segments', [])
    nodes = plan.get('nodes', [])
    if not (isinstance(beats, list) and isinstance(segments, list) and isinstance(nodes, list) and (len(segments) == len(nodes))):
        raise StageContractError(f'{slot}REDACTED_723')
    pairs = list(zip(segments, nodes, strict=True))
    if any((not isinstance(segment, dict) or not isinstance(node, dict) for segment, node in pairs)):
        raise StageContractError(f'{slot}REDACTED_724')
    speech = [(segment, node) for segment, node in pairs if segment.get('mode') != 'location_sound']
    if len(beats) != len(speech):
        raise StageContractError(f'{slot}REDACTED_723')
    updates = []
    for index, (beat, (segment, node)) in enumerate(zip(beats, speech, strict=True), start=1):
        if not isinstance(beat, dict):
            raise StageContractError(f'{slot}REDACTED_725{index}REDACTED_726')
        if beat.get('event_id') != segment.get('delivery_event_id') or beat.get('voice_mode') != segment.get('mode') or beat.get('text') != segment.get('text') or (beat.get('text') != node.get('text')):
            raise StageContractError(f'{slot}REDACTED_727')
        spoken = 'REDACTED_248'.join(spoken_caption_units_for_beat(beat))
        if spoken != node.get('spoken_caption_text', node.get('caption_text', node.get('text', ''))):
            raise StageContractError(f'{slot}REDACTED_728')
        updates.append((node, spoken, 'REDACTED_248'.join(subtitle_units_for_beat(beat))))
    for node, spoken, displayed in updates:
        node['spoken_caption_text'] = spoken
        node['caption_text'] = displayed
    refresh_reiyo_caption_display(plan, document, reconcile_demonstrations=reconcile_demonstrations)

def compile_subtitle_plan(previous: dict[str, Any], document: dict[str, Any], package_name: str, slot: str) -> dict[str, Any]:
    plan = copy.deepcopy(previous)
    _project_subtitle_display(plan, document, slot)
    project = plan['project']
    project['name'], project['execution_revision'] = _next_jianying_project_identity(package_name, slot, str(project['drafts_root']))
    assert_subtitle_plan_preserved(previous, plan)
    return plan

def compile_member_free_export_plan(previous: dict[str, Any], package_name: str, slot: str) -> dict[str, Any]:
    plan = copy.deepcopy(previous)
    native_templates = plan.get('packaging', {}).get('native_templates')
    items = native_templates.get('items') if isinstance(native_templates, dict) else None
    existing_fallback = native_templates.get('member_free_export_fallback') if isinstance(native_templates, dict) else None
    already_member_free = items == [] and isinstance(existing_fallback, dict) and (existing_fallback.get('reason') == 'verified_export_dialog_requires_membership') and isinstance(existing_fallback.get('omitted_paid_emphasis'), list)
    if not isinstance(items, list) or (not items and (not already_member_free)):
        raise StageContractError(f'{slot}REDACTED_729')
    if not already_member_free:
        omitted = [{'text': str(item.get('text', '')), 'node': int(item.get('node', 0)), 'offset_us': int(item.get('offset_us', 0)), 'duration_us': int(item.get('duration_us', 0))} for item in items if isinstance(item, dict)]
        native_templates['items'] = []
        native_templates['member_free_export_fallback'] = {'schema_version': 1, 'reason': 'verified_export_dialog_requires_membership', 'display_preservation': 'complete_copy_remains_in_ordinary_editable_captions', 'omitted_paid_emphasis': omitted}
    project = plan['project']
    project['name'], project['execution_revision'] = _next_jianying_project_identity(package_name, slot, str(project['drafts_root']))
    expected = copy.deepcopy(previous)
    expected['project']['name'] = project['name']
    expected['project']['execution_revision'] = project['execution_revision']
    expected_native = expected['packaging']['native_templates']
    expected_native['items'] = []
    expected_native['member_free_export_fallback'] = copy.deepcopy(native_templates['member_free_export_fallback'])
    if plan != expected:
        raise StageContractError(f'{slot}REDACTED_730')
    return plan

def recompile_member_free_export(package_root: Path, package_name: str, slots: list[str]) -> dict[str, Any]:
    materials_path = package_root / 'REDACTED_160' / 'materials.json'
    validate_material_source(package_root, materials_path)
    stories, copies = load_formal_copy_chain_for_mechanical_update(package_root, slots)
    plans: dict[str, dict[str, Any]] = {}
    for slot in slots:
        previous = assert_current_stage(package_root, PHASE, slot)
        plans[slot] = compile_member_free_export_plan(previous, package_name, slot)
    bundle = stage_bundle_template(phase=PHASE, package_root=package_root, package_name=package_name, slots=slots, artifacts=plans)
    _validate_plan_documents(package_root, package_name, slots, plans, content_chain=(read_json(materials_path), stories, copies))
    draft_path = package_root / 'REDACTED_83' / 'REDACTED_731'
    write_json_batch({draft_path: bundle}, allowed_root=package_root / 'REDACTED_83')
    commit = commit_plans(package_root, package_name, slots, draft_path, validated_bundle=bundle)
    return {'ok': True, 'phase': PHASE, 'operation': 'REDACTED_732', 'slots': slots, 'commit': commit}

def recompile_subtitles(package_root: Path, package_name: str, slots: list[str]) -> dict[str, Any]:
    materials_path = package_root / 'REDACTED_160' / 'materials.json'
    validate_material_source(package_root, materials_path)
    stories, copies = load_formal_copy_chain_for_mechanical_update(package_root, slots)
    operation = current_operation_for_package(package_root)
    if operation.get('kind') != 'subtitle' or set(operation.get('scope_slots', [])) != set(slots):
        raise StageContractError('REDACTED_733')
    plans: dict[str, dict[str, Any]] = {}
    baselines: dict[str, dict[str, Any]] = {}
    cloud_receipts: dict[Path, dict[str, Any]] = {}
    for slot in slots:
        baseline_path = package_root / 'REDACTED_83' / 'REDACTED_734' / f'{slot}REDACTED_85'
        if not baseline_path.is_file():
            raise StageContractError(f'{slot}REDACTED_735')
        baseline = read_json(baseline_path)
        old_plan = baseline.get('plan')
        if not isinstance(old_plan, dict):
            raise StageContractError(f'{slot}REDACTED_736')
        if baseline.get('reason') != operation.get('user_text'):
            raise StageContractError(f'{slot}REDACTED_737')
        plan = compile_subtitle_plan(old_plan, copies[slot], package_name, slot)
        baselines[slot] = old_plan
        plans[slot] = plan
    bundle = stage_bundle_template(phase=PHASE, package_root=package_root, package_name=package_name, slots=slots, artifacts=plans)
    for slot in slots:
        _assert_subtitle_copy_projection(baselines[slot], bundle['workflow_inputs'][slot])
        cloud_id = str(plans[slot].get('project', {}).get('cloud_cut_operation_id', ''))
        if cloud_id:
            receipt_path = _cloud_cut_receipt_path(package_root, cloud_id)
            receipt = read_json(receipt_path)
            if receipt.get('operation_id') != cloud_id or receipt.get('operation_kind') != 'cloud_cut_tts' or receipt.get('target_slot') != slot:
                raise StageContractError(f'{slot}REDACTED_738')
            receipt['locked_copy_identity'] = _file_identity(package_root / 'REDACTED_161' / f'{slot}_copy.json')
            receipt['subtitle_operation_id'] = operation['operation_id']
            cloud_receipts[receipt_path] = receipt
    draft_path = package_root / 'REDACTED_83' / 'REDACTED_739'
    commit: dict[str, Any] = {}

    def validate_and_commit() -> None:
        _validate_plan_documents(package_root, package_name, slots, plans, content_chain=(read_json(materials_path), stories, copies))
        for slot in slots:
            assert_subtitle_plan_preserved(baselines[slot], plans[slot])
        write_json_batch({draft_path: bundle}, allowed_root=package_root / 'REDACTED_83')
        commit.update(commit_plans(package_root, package_name, slots, draft_path, validated_bundle=bundle))
    changed_receipts = {path: value for path, value in cloud_receipts.items() if read_json(path) != value}
    if changed_receipts:
        write_json_batch(changed_receipts, allowed_root=package_root / 'REDACTED_83', after_write=validate_and_commit)
    else:
        validate_and_commit()
    cleared_visual_gaps = clear_preserved_execution_visual_gaps(package_root, slots)
    return {'ok': True, 'phase': PHASE, 'operation': 'REDACTED_740', 'slots': slots, 'commit': commit, 'cleared_visual_gaps': cleared_visual_gaps}

def clear_preserved_execution_visual_gaps(package_root: Path, slots: list[str]) -> list[str]:
    result_path = package_root / 'REDACTED_83' / 'execution-model-result.json'
    if not result_path.is_file():
        return []
    record = read_json(result_path)
    changed: list[str] = []
    for key in ('workflow_rejection', 'selection_gaps', 'selection_gap_requirements'):
        rows = record.get(key)
        if not isinstance(rows, dict):
            continue
        removed = [slot for slot in slots if slot in rows]
        for slot in removed:
            rows.pop(slot, None)
        if removed:
            changed.extend((f'{key}:{slot}' for slot in removed))
        if not rows:
            record.pop(key, None)
    if changed:
        write_json_batch({result_path: record}, allowed_root=package_root / 'REDACTED_83')
    return changed

def project_revision_for_rebuild(plan: dict[str, Any], package_name: str, slot: str, registered_package: dict[str, Any]) -> dict[str, Any] | None:
    try:
        from scripts.content_package_gate import ExportAutosaveIdentityMismatch, NativeMaterializationIdentityMismatch, _pending_export_autosave, _pending_native_materialization
    except ImportError:
        from content_package_gate import ExportAutosaveIdentityMismatch, NativeMaterializationIdentityMismatch, _pending_export_autosave, _pending_native_materialization
    project = plan.get('project', {})
    name = str(project.get('name', '')).strip()
    needs_revision = _project_has_failed_native_finish(name)
    registered = registered_package.get('evidence', {}).get('jianying_projects', {}).get(slot, {})
    draft_path = (Path(str(project.get('drafts_root', ''))) / name).resolve()
    if not needs_revision and (not registered) and draft_path.is_dir() and name and (draft_path.name == name) and (registered_package.get('stage') == 'editing') and (not registered_package.get('evidence', {}).get('native_finishes', {}).get(slot)) and (not registered_package.get('evidence', {}).get('exports', {}).get(slot)):
        from scripts.jianying.project_control import _jianying_draft_is_open
        manifests = sorted((WORKSPACE_ROOT / 'REDACTED_163' / name).glob('REDACTED_164'))
        plan_path = Path(registered_package['root']) / 'REDACTED_162' / f'{slot}REDACTED_85'
        if manifests and plan_path.is_file() and (manifests[-1].parent / 'build_result.json').is_file():
            manifest = read_json(manifests[-1])
            build = read_json(manifests[-1].parent / 'build_result.json')
            info = draft_path / 'draft_info.json'
            meta = draft_path / 'draft_meta_info.json'
            mirror = draft_path / 'draft_content.json'
            after = manifest.get('after_tree', {})
            if manifest.get('status') == 'committed' and manifest.get('draft_existed') is False and (manifest.get('label') == 'REDACTED_741' + name) and (Path(manifest['draft_dir']).resolve() == draft_path) and (build.get('plan') == {'path': str(plan_path.resolve()), 'bytes': plan_path.stat().st_size, 'modified_ns': plan_path.stat().st_mtime_ns}) and (read_json(plan_path) == plan) and info.is_file() and meta.is_file() and mirror.is_file() and (_jianying_draft_is_open(draft_path) is False) and (set(_tree_sizes(draft_path)) == set(after) | {'draft_content.json'}) and all(((draft_path / k).stat().st_size == v['size'] and (draft_path / k).stat().st_mtime_ns == v['modified_ns'] for k, v in after.items() if k != 'draft_meta_info.json')) and (info.read_bytes() == mirror.read_bytes()):
                timeline = read_json(info)
                catalog = read_json(meta)
                needs_revision = bool(catalog.get('draft_name') == name and Path(catalog.get('draft_fold_path', '')).resolve() == draft_path and (catalog.get('tm_duration') == timeline.get('duration')) and (timeline.get('id') == build.get('draft_index', {}).get('draft_id')) and catalog.get('draft_id') and timeline.get('id') and (catalog['draft_id'] != timeline['id']))
    if not needs_revision and registered.get('name') == name and (Path(str(registered.get('path', ''))).resolve() == draft_path) and draft_path.is_dir():
        try:
            materialization = _pending_native_materialization(registered_package, slot)
            if materialization is not None:
                return None
            export_autosave = _pending_export_autosave(registered_package, slot)
            identity = registered.get('plan', {})
            source_plan = Path(str(identity.get('path', '')))
            if export_autosave is None and source_plan.is_file():
                stat = source_plan.stat()
                if (identity.get('bytes'), identity.get('modified_ns')) != (stat.st_size, stat.st_mtime_ns):
                    from scripts.jianying.project_control import _jianying_draft_is_open
                    if _jianying_draft_is_open(draft_path) is False:
                        needs_revision = True
        except ExportAutosaveIdentityMismatch:
            raise
        except NativeMaterializationIdentityMismatch:
            needs_revision = True
    if not needs_revision:
        return None
    revised = copy.deepcopy(plan)
    revised['project']['name'], revised['project']['execution_revision'] = _next_jianying_project_identity(package_name, slot, str(project.get('drafts_root', '')))
    return revised

def build_projects(package_root: Path, package_name: str, slots: list[str], *, already_validated: bool=False, max_parallel_builds: int=0) -> list[dict[str, Any]]:
    if max_parallel_builds < 0:
        raise StageContractError('REDACTED_742')
    if already_validated:
        plans = {slot: read_json(path) for slot, path in _plan_paths(package_root, slots).items()}
    else:
        artifact_resolution = resolve_current_artifacts(package_root, slots)
        execution_gaps = [row for row in artifact_resolution.get('unfinished', []) if isinstance(row, dict) and row.get('stage') == 'execution']
        if execution_gaps:
            raise StageContractError('REDACTED_743' + json.dumps(execution_gaps, ensure_ascii=False))
        plans = validate_plans(package_root, package_name, slots)
    revised_plan_paths: dict[Path, dict[str, Any]] = {}
    revised_slots: set[str] = set()
    try:
        from scripts.content_package_gate import load_state, _registered_package
    except ImportError:
        from content_package_gate import load_state, _registered_package
    registered_package = _registered_package(load_state(), package_root)
    for slot, plan in plans.items():
        revised = project_revision_for_rebuild(plan, package_name, slot, registered_package)
        if revised is None:
            continue
        plans[slot] = revised
        revised_plan_paths[_plan_paths(package_root, [slot])[slot]] = revised
        revised_slots.add(slot)
    if revised_plan_paths:
        write_json_batch(revised_plan_paths, allowed_root=package_root / 'REDACTED_162')
    forbidden_project_label = 'REDACTED_744'
    for slot, plan in plans.items():
        project_name = str(plan.get('project', {}).get('name', '')).strip()
        if forbidden_project_label in project_name:
            raise StageContractError(f'{slot}REDACTED_745{forbidden_project_label}REDACTED_746{project_name}')
    try:
        from scripts.edit_plan_preflight import CompositionPreflightError, preflight_plan_composition
    except ImportError:
        from edit_plan_preflight import CompositionPreflightError, preflight_plan_composition
    history_root = WORKSPACE_ROOT / 'REDACTED_163'

    def parent_build_audit(slot: str, plan_path: Path) -> dict[str, Any]:
        input_paths = [package_root / 'REDACTED_160' / 'materials.json', package_root / 'REDACTED_161' / f'{slot}_copy.json']
        story_path = package_root / 'REDACTED_160' / f'{slot}_story.json'
        if story_path.is_file():
            input_paths.append(story_path)
        missing = [str(path) for path in input_paths if not path.is_file()]
        if missing:
            raise StageContractError(f'{slot}REDACTED_747{missing}')
        return {'schema_version': 1, 'package': {'root': str(package_root), 'name': package_name, 'slot': slot}, 'plan': _file_identity(plan_path), 'content_inputs': [_file_identity(path) for path in input_paths]}

    def reusable_build(slot: str, plan_path: Path, plan: dict[str, Any]) -> dict[str, Any] | None:
        project_name = str(plan.get('project', {}).get('name', '')).strip()
        project_history = history_root / project_name
        if not project_name or not project_history.is_dir():
            return None
        plan_stat = plan_path.stat()
        expected_identity = {'path': str(plan_path.resolve()), 'bytes': plan_stat.st_size, 'modified_ns': plan_stat.st_mtime_ns}
        candidates = sorted(project_history.glob('REDACTED_748'), key=lambda path: path.stat().st_mtime_ns, reverse=True)
        for result_path in candidates:
            try:
                result = read_json(result_path)
                manifest = read_json(result_path.parent / 'manifest.json')
                draft_path = Path(str(result.get('draft_path', ''))).expanduser().resolve()
            except (OSError, ValueError, KeyError, StageContractError):
                continue
            after_tree = manifest.get('after_tree')
            expected_tree = {str(relative): int(state['size']) for relative, state in after_tree.items() if isinstance(state, dict) and 'size' in state} if isinstance(after_tree, dict) else {}
            if result.get('plan') != expected_identity or manifest.get('status') != 'committed' or _project_has_failed_native_finish(project_name) or (not (draft_path / 'draft_info.json').is_file()) or (not expected_tree) or (_tree_sizes(draft_path) != expected_tree):
                continue
            return {'slot': slot, 'composition_preflight': {'passed': True, 'reused': True, 'skipped_reason': 'registered_project_reused_before_composition_preflight'}, 'returncode': 0, 'stdout': '', 'stderr': '', 'skipped': True, 'reason': 'plan_and_registered_draft_unchanged', 'draft_path': str(draft_path), 'build_result_path': str(result_path), 'composition_preflight_seconds': 0.0, 'project_build_seconds': 0.0}
        return None

    def build_one(slot: str, plan_path: Path) -> dict[str, Any]:
        reused = reusable_build(slot, plan_path, plans[slot])
        if reused is not None:
            return reused
        preflight_started = time.perf_counter()
        try:
            preflight = preflight_plan_composition(plans[slot], package_root)
        except CompositionPreflightError as exc:
            raise StageContractError(f'{slot}REDACTED_749{exc}') from exc
        preflight_seconds = time.perf_counter() - preflight_started
        command = [sys.executable, str(WORKSPACE_ROOT / 'scripts' / 'jianying_project.py'), 'build', 'REDACTED_750', str(plan_path), 'REDACTED_751', str(history_root)]
        build_audit: dict[str, Any] | None = None
        if inherited_package_operation(package_name) and slot not in revised_slots:
            build_audit = parent_build_audit(slot, plan_path)
            command.extend(('REDACTED_752', package_name))
            command.append('REDACTED_753')
        print(f'REDACTED_754{slot}REDACTED_755', file=sys.stderr, flush=True)
        project_started = time.perf_counter()
        completed = subprocess.run(command, cwd=WORKSPACE_ROOT, capture_output=True, input=json.dumps(build_audit, ensure_ascii=False, separators=(',', ':')) if build_audit is not None else None, text=True, encoding='utf-8', errors='replace', check=False, timeout=3600)
        result = {'slot': slot, 'composition_preflight': preflight, 'returncode': completed.returncode, 'stdout': completed.stdout.strip(), 'stderr': completed.stderr.strip(), 'skipped': False, 'composition_preflight_seconds': round(preflight_seconds, 6), 'project_build_seconds': round(time.perf_counter() - project_started, 6)}
        if completed.returncode != 0:
            raise StageContractError(f'{slot}REDACTED_756{completed.stderr.strip() or completed.stdout.strip()}')
        return result
    paths = _plan_paths(package_root, slots)
    result_by_slot: dict[str, dict[str, Any]] = {}
    worker_count = adaptive_worker_count('project_build', len(slots), max_parallel_builds)
    print(f'REDACTED_757{len(slots)}REDACTED_758{worker_count}', file=sys.stderr, flush=True)
    with ThreadPoolExecutor(max_workers=worker_count, thread_name_prefix='REDACTED_759') as executor:
        futures = {executor.submit(build_one, slot, paths[slot]): slot for slot in slots}
        try:
            for future in as_completed(futures):
                slot = futures[future]
                result_by_slot[slot] = future.result()
        except Exception:
            for future in futures:
                future.cancel()
            raise
    return [result_by_slot[slot] for slot in slots]

def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='REDACTED_760')
    parser.add_argument('command', choices=('context', 'author', 'validate', 'commit', 'build', 'REDACTED_761', 'REDACTED_762', 'REDACTED_763', 'REDACTED_764'))
    parser.add_argument('REDACTED_765', required=True)
    parser.add_argument('REDACTED_766')
    parser.add_argument('REDACTED_767', action='append', default=[])
    parser.add_argument('REDACTED_768', help='REDACTED_769')
    parser.add_argument('REDACTED_770')
    parser.add_argument('REDACTED_771', type=int, default=1200)
    parser.add_argument('REDACTED_772', default='')
    parser.add_argument('REDACTED_773', action='store_true')
    parser.add_argument('REDACTED_774', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('REDACTED_775', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('REDACTED_776', type=int, default=0, help='REDACTED_777')
    return parser

def _read_parent_prepared_covers(package_root: Path, package_name: str, slots: list[str]) -> dict[str, dict[str, Any]]:
    if not inherited_package_operation(package_name):
        raise StageContractError('REDACTED_778')
    try:
        payload = json.loads(sys.stdin.read())
    except (json.JSONDecodeError, OSError) as exc:
        raise StageContractError('REDACTED_779') from exc
    if not isinstance(payload, dict) or payload.get('schema_version') != 1 or Path(str(payload.get('package_root', ''))).resolve() != package_root.resolve() or (str(payload.get('package_name', '')) != package_name) or (payload.get('slots') != slots):
        raise StageContractError('REDACTED_780')
    covers = payload.get('covers')
    if not isinstance(covers, dict):
        raise StageContractError('REDACTED_781')
    expected = {slot for slot in slots if requested_cover_omission(package_root, slot) is None}
    if not set(covers).issubset(expected):
        raise StageContractError('REDACTED_782')
    prepared: dict[str, dict[str, Any]] = {}
    for slot in slots:
        if slot not in covers:
            continue
        item = covers.get(slot)
        if not isinstance(item, dict) or not all((str(item.get(key, '')).strip() for key in ('output_path', 'REDACTED_488'))):
            raise StageContractError(f'{slot}REDACTED_783')
        prepared[slot] = {'output_path': str(Path(str(item['output_path'])).resolve()), 'REDACTED_488': str(Path(str(item['REDACTED_488'])).resolve()), 'cover_render_identity': copy.deepcopy(item.get('cover_render_identity'))}
    return prepared

def main(argv: list[str] | None=None) -> int:
    args = _parser().parse_args(argv)
    package_root, package_name = resolve_package(args.package_root, args.package_name)
    slots = resolve_dynamic_slots(package_root, args.slot)
    if args.resolved_by_parent_workflow and (args.command != 'build' or not inherited_package_operation(package_name)):
        raise StageContractError('REDACTED_784')
    if args.prepared_covers_from_stdin and args.command != 'author':
        raise StageContractError('REDACTED_785')
    prepared_covers = _read_parent_prepared_covers(package_root, package_name, slots) if args.prepared_covers_from_stdin else None
    if args.command == 'context':
        result: dict[str, Any] = public_execution_context(build_execution_context(package_root, package_name, slots))
    elif args.command == 'author':
        result = author_single_success_path(package_root, package_name, slots, model=args.model, timeout_seconds=args.timeout_seconds, instruction=args.instruction, build_after_commit=args.build_projects, max_parallel_builds=args.max_parallel_builds, prepared_covers=prepared_covers)
    elif args.command == 'REDACTED_761':
        result = {'ok': True, 'phase': PHASE, 'audits': audit_plan_programs(package_root, slots)}
    elif args.command == 'REDACTED_762':
        result = recompile_subtitles(package_root, package_name, slots)
    elif args.command == 'REDACTED_763':
        result = recompile_member_free_export(package_root, package_name, slots)
    elif args.command == 'REDACTED_764':
        result = refresh_plan_covers(package_root, package_name, slots)
    elif args.command == 'validate':
        result = {'ok': True, 'phase': PHASE, 'slots': list(validate_plans(package_root, package_name, slots))}
    elif args.command == 'commit':
        if not args.input:
            raise StageContractError('REDACTED_786')
        result = commit_plans(package_root, package_name, slots, Path(args.input))
    else:
        result = {'ok': True, 'phase': PHASE, 'slots': slots}
    if args.command == 'build' or (args.build_projects and args.command != 'author'):
        result['project_builds'] = build_projects(package_root, package_name, slots, already_validated=args.command == 'commit' or args.resolved_by_parent_workflow, max_parallel_builds=args.max_parallel_builds)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except ForwardProductionError as exc:
        raise SystemExit(json.dumps(structured_error(exc), ensure_ascii=False)) from exc
    except (CoverError, StageContractError, ShotAllocationError, MediaInputError, ValueError, OSError, KeyError) as exc:
        raise SystemExit(str(exc)) from exc
