from __future__ import annotations
if __name__ == '__main__' and (not globals().get('_AHENG_LOCKED_ENTRY')):
    try:
        from scripts.aheng_code_identity import run_locked_entry
    except ImportError:
        from aheng_code_identity import run_locked_entry
    run_locked_entry(__file__)
    raise SystemExit(0)
try:
    from scripts.aheng_media_reuse import initial_batch_reuse_allowed, media_reuse_allowed, permitted_slots
except ImportError:
    from aheng_media_reuse import initial_batch_reuse_allowed, media_reuse_allowed, permitted_slots
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any
try:
    from scripts.aheng_story_model import STORY_MODEL_CONTRACT_VERSION, StoryModelError, apply_delivery_story_projection, validate_delivery_story, validate_delivery_story_projection, validate_reference_harness, validate_source_story
    from scripts.aheng_program_model import PROGRAM_MODEL_CONTRACT_VERSION
    from scripts.aheng_shot_allocator import ShotAllocationError, available_original_event_ids, independent_original_sources, load_reservation_plans
    from scripts.aheng_visual_layout import DUAL_TRACK
    from scripts.visual_selection_policy import explicit_complete_story_slots, explicit_slot_roles, is_complete_group_buy_cta_text, separate_character_genders, source_character_genders
    from scripts.aheng_stage_contracts import StageContractError, assert_story_set_distinct, assert_story_voice_spine, assert_current_stage, bind_stage_inputs, compile_task_category, original_voice_spine_contract, stage_input_identities, normalize_slots, read_json, resolve_dynamic_slots, resolve_package, stage_bundle_template, write_json_batch
    from scripts.commercial_copy import CAPTION_MAX_CHARS, _overlay_text_supported_by_context, caption_text_boundaries, caption_visible_text, caption_layout_context, caption_layout_issues, caption_context_for_package, load_zigou_corpus, duration_requirement_from_text, validate_story_inputs
    from scripts.jianying.plan_builder import _caption_pieces, ProjectControlError
    from scripts.material_source import MaterialSourceError, SPEECH_STORY_CONTRACT_VERSION, publish_material_validation_proof, validate_material_source
    from scripts import aheng_copy_authoring as model_authoring
    from scripts import aheng_creative_authoring as creative_authoring
    from scripts.content_package_gate import current_operation_for_package, current_requirement_for_package, direction_task_binding_for_package, registration_recompile_allowed, renew_rejected_direction_task_binding, renew_stale_direction_task_binding
except ImportError:
    from aheng_story_model import STORY_MODEL_CONTRACT_VERSION, StoryModelError, apply_delivery_story_projection, validate_delivery_story, validate_delivery_story_projection, validate_reference_harness, validate_source_story
    from aheng_program_model import PROGRAM_MODEL_CONTRACT_VERSION
    from aheng_shot_allocator import ShotAllocationError, available_original_event_ids, independent_original_sources, load_reservation_plans
    from aheng_visual_layout import DUAL_TRACK
    from visual_selection_policy import explicit_complete_story_slots, explicit_slot_roles, is_complete_group_buy_cta_text, separate_character_genders, source_character_genders
    from aheng_stage_contracts import StageContractError, assert_story_set_distinct, assert_story_voice_spine, assert_current_stage, bind_stage_inputs, compile_task_category, original_voice_spine_contract, stage_input_identities, normalize_slots, read_json, resolve_dynamic_slots, resolve_package, stage_bundle_template, write_json_batch
    from commercial_copy import CAPTION_MAX_CHARS, _overlay_text_supported_by_context, caption_text_boundaries, caption_visible_text, caption_layout_context, caption_layout_issues, caption_context_for_package, load_zigou_corpus, duration_requirement_from_text, validate_story_inputs
    from jianying.plan_builder import _caption_pieces, ProjectControlError
    from material_source import MaterialSourceError, SPEECH_STORY_CONTRACT_VERSION, publish_material_validation_proof, validate_material_source
    import aheng_copy_authoring as model_authoring
    import aheng_creative_authoring as creative_authoring
    from content_package_gate import current_operation_for_package, current_requirement_for_package, direction_task_binding_for_package, registration_recompile_allowed, renew_rejected_direction_task_binding, renew_stale_direction_task_binding
PHASE = 'direction'

def script_origin_for_authoring_path(authoring_path: str) -> dict[str, str]:
    if str(authoring_path).strip() == 'locked_copy_entry':
        return {'kind': 'current_requirement_locked', 'path': 'locked_copy_entry'}
    return {'kind': 'creative_model_result', 'path': str(authoring_path).strip()}
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]

def _creative_failure(exc: Exception, *, function: str, result_path: Path | str, slot: str | None=None) -> StageContractError:
    if isinstance(exc, (StageContractError, StoryModelError, MaterialSourceError)):
        code = 'creative_contract_violation'
        recovery = 'REDACTED_2180'
    else:
        code = 'creative_compilation_failure'
        recovery = 'REDACTED_2181'
    error = {'code': code, 'stage': PHASE, 'repairable': False, 'function': function, 'result_path': str(result_path), 'message': str(exc), 'REDACTED_1266': recovery, **({'slot': slot} if slot else {})}
    return StageContractError(json.dumps({'error': error}, ensure_ascii=False))

def _normalize_caption_units(caption_units: list[str], *, protected_names=()) -> tuple[list[str], list[tuple[int, int]]]:
    normalized: list[str] = []
    full_text = ''.join(caption_units)
    full_boundaries = caption_text_boundaries(full_text, protected_names=protected_names)
    groups: list[str] = []
    pending = ''
    offset = 0
    for raw_piece in caption_units:
        pending += raw_piece
        offset += len(raw_piece)
        if offset in full_boundaries:
            groups.append(pending)
            pending = ''
    for raw_piece in groups:
        piece = str(raw_piece)
        caption_visible = caption_visible_text
        start = len(normalized)
        visible = [0]
        for character in piece:
            visible.append(visible[-1] + bool(caption_visible(character)))
        boundaries = sorted((offset for offset in caption_text_boundaries(piece, protected_names=protected_names) if offset == len(piece) or caption_visible(piece[offset])))
        clause_ends = [offset for offset in boundaries if offset and (offset == len(piece) or (bool(piece[:offset].rstrip()) and piece[:offset].rstrip()[-1:] in 'REDACTED_2182'))]
        text_ends: list[int] = []
        for offset in clause_ends:
            previous = text_ends[-1] if text_ends else 0
            if visible[offset] > visible[previous]:
                text_ends.append(offset)
            elif offset == len(piece) and text_ends:
                text_ends[-1] = offset
        clause_ends = text_ends
        clause_start = 0
        for clause_end in clause_ends:
            frontier: dict[int, tuple[int, int]] = {clause_start: (0, 0)}
            parents: dict[int, int] = {}
            for end in boundaries:
                if not clause_start < end <= clause_end:
                    continue
                for left, score in list(frontier.items()):
                    length = visible[end] - visible[left]
                    if not 1 <= length <= CAPTION_MAX_CHARS:
                        continue
                    raw = piece[left:end]
                    try:
                        _caption_pieces(raw, preserve_punctuation=True)
                        _caption_pieces(raw, preserve_punctuation=False)
                    except ProjectControlError:
                        continue
                    cost = (score[0] + 1, score[1] + length * length)
                    if end not in frontier or cost < frontier[end]:
                        frontier[end], parents[end] = (cost, left)
            if clause_end not in frontier:
                raise StageContractError(f'REDACTED_2183{CAPTION_MAX_CHARS}REDACTED_2184{piece[clause_start:clause_end]}')
            slices = []
            end = clause_end
            while end > clause_start:
                left = parents[end]
                slices.append(piece[left:end])
                end = left
            normalized.extend(reversed(slices))
            clause_start = clause_end
        if len(normalized) == start:
            raise StageContractError('REDACTED_2185')
    if ''.join(normalized) != ''.join(caption_units):
        raise StageContractError('REDACTED_2186')
    spans = []
    offset = 0
    for piece in normalized:
        spans.append((offset, offset + len(piece)))
        offset += len(piece)
    index_map = []
    offset = 0
    for piece in caption_units:
        matches = [index for index, (left, right) in enumerate(spans) if left < offset + len(piece) and offset < right]
        if not matches:
            raise StageContractError('REDACTED_2187')
        index_map.append((matches[0], matches[-1] + 1))
        offset += len(piece)
    issues = caption_layout_issues({'beats': [{'event_id': 'layout', 'caption_units': normalized}]}, names=protected_names)
    if issues:
        raise StageContractError('; '.join(issues))
    return (normalized, index_map)

def _remap_overlay_caption_indices(overlays: list[dict[str, Any]], index_maps: list[list[tuple[int, int]]]) -> list[dict[str, Any]]:
    remapped = copy.deepcopy(overlays)
    for overlay in remapped:
        beat_index = overlay.get('beat_index')
        start = overlay.get('caption_unit_start')
        end = overlay.get('caption_unit_end')
        if not isinstance(beat_index, int) or isinstance(beat_index, bool) or (not 0 <= beat_index < len(index_maps)) or (not isinstance(start, int)) or isinstance(start, bool) or (not isinstance(end, int)) or isinstance(end, bool) or (not 0 <= start < end <= len(index_maps[beat_index])):
            continue
        mapping = index_maps[beat_index]
        overlay['caption_unit_start'] = mapping[start][0]
        overlay['caption_unit_end'] = mapping[end - 1][1]
    return remapped

def _normalize_authored_overlays(overlays: list[dict[str, Any]], voice_sequence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    previous_end: dict[int, int] = {}
    for raw in overlays:
        if not isinstance(raw, dict):
            continue
        beat_index = raw.get('beat_index')
        if not isinstance(beat_index, int) or isinstance(beat_index, bool) or (not 0 <= beat_index < len(voice_sequence)):
            continue
        pieces = voice_sequence[beat_index].get('caption_units', [])
        if not isinstance(pieces, list) or not pieces:
            continue
        start = raw.get('caption_unit_start')
        end = raw.get('caption_unit_end')
        text = str(raw.get('text', '')).strip()
        valid = isinstance(start, int) and (not isinstance(start, bool)) and isinstance(end, int) and (not isinstance(end, bool)) and (previous_end.get(beat_index, 0) <= start < end <= len(pieces)) and (2 <= len(model_authoring.visible_text(text)) <= 8)
        if valid and (not _overlay_text_supported_by_context(''.join((str(piece) for piece in pieces[start:end])), text)):
            valid = False
        if not valid and 2 <= len(model_authoring.visible_text(text)) <= 8:
            first = previous_end.get(beat_index, 0)
            supported_ranges = [(candidate_end - candidate_start, candidate_start, candidate_end) for candidate_start in range(first, len(pieces)) for candidate_end in range(candidate_start + 1, len(pieces) + 1) if _overlay_text_supported_by_context(''.join((str(piece) for piece in pieces[candidate_start:candidate_end])), text)]
            if supported_ranges:
                _width, start, end = min(supported_ranges)
                valid = True
        if not valid:
            start = previous_end.get(beat_index, 0)
            replacement = ''
            while start < len(pieces):
                piece = str(pieces[start]).lstrip('REDACTED_2188')
                if len(model_authoring.visible_text(piece)) >= 2:
                    visible_count = 0
                    stop = 0
                    for stop, character in enumerate(piece, start=1):
                        if model_authoring.visible_text(character):
                            visible_count += 1
                        if visible_count == 8:
                            break
                    replacement = piece[:stop].rstrip('REDACTED_2188')
                    if len(model_authoring.visible_text(replacement)) >= 2:
                        break
                start += 1
            if not replacement:
                continue
            end = start + 1
            text = replacement
        normalized.append({'beat_index': beat_index, 'caption_unit_start': start, 'caption_unit_end': end, 'text': text})
        previous_end[beat_index] = int(end)
    return normalized

def _write_runtime_json(package_root: Path, name: str, value: dict[str, Any]) -> Path:
    output = package_root / 'REDACTED_1301' / name
    write_json_batch({output: value}, allowed_root=package_root / 'REDACTED_1301')
    return output

def _story_paths(package_root: Path, slots: list[str]) -> dict[str, Path]:
    return {slot: package_root / 'REDACTED_1297' / f'{slot}_story.json' for slot in slots}

def _source_story_path(package_root: Path) -> Path:
    return package_root / 'REDACTED_1297' / 'source_story.json'

def assert_selected_speech_story_coverage(stories: dict[str, dict[str, Any]], materials: dict[str, Any], *, source_story: dict[str, Any] | None=None) -> None:
    story_uses: dict[str, list[str]] = {}
    event_uses: dict[str, list[dict[str, Any]]] = {}
    source_rows = {str(row.get('story_id', '')): row for row in (source_story or {}).get('stories', []) if isinstance(row, dict) and str(row.get('story_id', ''))}
    for slot, story in stories.items():
        delivery_story = story.get('delivery_story', {})
        source_story_id = str(delivery_story.get('source_story_id', '')).strip()
        if not source_story_id:
            raise StageContractError(f'{slot}REDACTED_2189')
        story_uses.setdefault(source_story_id, []).append(slot)
        source_row = source_rows.get(source_story_id, {})
        span_rows = source_row.get('original_adoption_spans')
        spans_by_event: dict[str, list[dict[str, Any]]] = {}
        if isinstance(span_rows, list):
            for span in span_rows:
                if isinstance(span, dict) and str(span.get('source_event_id', '')):
                    spans_by_event.setdefault(str(span['source_event_id']), []).append(span)
        for beat in delivery_story.get('beats', []):
            if not isinstance(beat, dict) or beat.get('origin') != 'original' or (not beat.get('source_event_id')):
                continue
            event_id = str(beat['source_event_id'])
            adopted = spans_by_event.get(event_id, [])
            if adopted:
                event_uses.setdefault(event_id, []).extend(({'slot': slot, 'start': int(span['transcript_character_start']), 'end': int(span['transcript_character_end'])} for span in adopted))
            else:
                event_uses.setdefault(event_id, []).append({'slot': slot, 'start': None, 'end': None})
    repeated_stories = {story_id: used_slots for story_id, used_slots in story_uses.items() if len(used_slots) > 1}
    repeated_events: dict[str, list[str]] = {}
    for event_id, adoptions in event_uses.items():
        conflicting_slots: set[str] = set()
        for index, left in enumerate(adoptions):
            for right in adoptions[index + 1:]:
                if left['slot'] == right['slot']:
                    continue
                disjoint = left['start'] is not None and left['end'] is not None and (right['start'] is not None) and (right['end'] is not None) and (left['end'] <= right['start'] or right['end'] <= left['start'])
                if not disjoint:
                    conflicting_slots.update((left['slot'], right['slot']))
        if conflicting_slots:
            repeated_events[event_id] = sorted(conflicting_slots)
    if repeated_stories or repeated_events:
        details = [f"REDACTED_2190{story_id}REDACTED_2191{','.join(used_slots)}REDACTED_2192" for story_id, used_slots in repeated_stories.items()] + [f"REDACTED_2193{event_id}REDACTED_2191{','.join(used_slots)}REDACTED_2192" for event_id, used_slots in repeated_events.items()]
        raise StageContractError('REDACTED_2194' + '\n- '.join(details))

def validate_materials(package_root: Path) -> dict[str, Any]:
    return validate_material_source(package_root, package_root / 'REDACTED_1297' / 'materials.json')

def validate_source_story_artifact(package_root: Path, *, story: dict[str, Any] | None=None, validated_materials: dict[str, Any] | None=None) -> dict[str, Any]:
    if isinstance(validated_materials, dict):
        materials = validated_materials
    else:
        validate_materials(package_root)
        materials = read_json(package_root / 'REDACTED_1297' / 'materials.json')
    authored = story if story is not None else assert_current_stage(package_root, 'source_story')
    dialogue_events = creative_authoring.compile_dialogue_registry(package_root, materials) if authored.get('dialogue_registry_contract_version') in {1, 2} else None
    return validate_source_story(authored, materials, dialogue_events)

def commit_source_story(package_root: Path, package_name: str, input_path: Path, *, validated_source: dict[str, Any] | None=None) -> dict[str, Any]:
    source = copy.deepcopy(validated_source) if isinstance(validated_source, dict) else read_json(input_path.expanduser().resolve())
    if str(source.get('package_name', '')).strip() != package_name:
        raise StageContractError('REDACTED_2195')
    bind_stage_inputs(package_root, 'source_story', source, expected=source.get('workflow_inputs'))
    if validated_source is None:
        validate_source_story_artifact(package_root, story=source)
    output = _source_story_path(package_root)
    write_json_batch({output: source}, allowed_root=package_root / 'REDACTED_1297', after_write=(lambda: _verify_published_stories({'source_story': output}, {'source_story': source})) if validated_source is not None else lambda: validate_source_story_artifact(package_root))
    capacity_sync: dict[str, Any] = {'registered': False, 'reason': 'operation_slots_are_authoritative', 'story_count': len(source.get('stories', []))}
    return {'ok': True, 'phase': 'source_story', 'output': str(output), 'capacity_sync': capacity_sync}

def commit_materials(package_root: Path, input_path: Path) -> dict[str, Any]:
    source = input_path.expanduser().resolve()
    materials = read_json(source)
    input_snapshot = stage_input_identities(package_root, 'materials')
    output = package_root / 'REDACTED_1297' / 'materials.json'
    if source == output.resolve():
        materials.pop('REDACTED_1349', None)
        materials.pop('workflow_rejection', None)
    materials['speech_story_contract_version'] = SPEECH_STORY_CONTRACT_VERSION
    materials['story_model_contract_version'] = STORY_MODEL_CONTRACT_VERSION
    materials['program_model_contract_version'] = PROGRAM_MODEL_CONTRACT_VERSION
    bind_stage_inputs(package_root, 'materials', materials, expected=input_snapshot)
    validation_source = package_root / 'REDACTED_1301' / 'REDACTED_2196'
    validation_proof: dict[str, Any] = {}
    write_json_batch({validation_source: materials}, allowed_root=package_root / 'REDACTED_1301')
    try:
        validate_material_source(package_root, validation_source, require_speech_story_contract=True, proof_out=validation_proof)
        proof_published = False

        def publish_proof() -> None:
            nonlocal proof_published
            publish_material_validation_proof(package_root, output, materials, validation_proof)
            proof_published = True
        write_json_batch({output: materials}, allowed_root=package_root / 'REDACTED_1297', after_write=publish_proof)
        if not proof_published:
            publish_proof()
    finally:
        validation_source.unlink(missing_ok=True)
    return {'ok': True, 'phase': 'materials', 'output': str(output)}

def _story_model_required(materials: dict[str, Any]) -> bool:
    return int(materials.get('story_model_contract_version', 0)) >= 2

def _reference_sequence_for_story(story: dict[str, Any], *, creative_input: dict[str, Any] | None=None) -> list[dict[str, Any]]:
    delivery_story = story.get('delivery_story')
    if not isinstance(delivery_story, dict):
        raise StoryModelError('REDACTED_2197')
    sample_id = str(delivery_story.get('reference_sample_id', '')).strip()
    if creative_input is not None:
        samples = {str(sample.get('sample_id', '')): sample for sample in creative_input.get('zigou_samples', []) if isinstance(sample, dict) and str(sample.get('sample_id', ''))}
        if delivery_story.get('reference_binding') == 'provided_context':
            identities = delivery_story.get('reference_sample_ids', [])
            if identities != list(samples):
                raise StoryModelError('REDACTED_2198')
            lines = [{'sample_id': identity, 'source_line': line} for identity in identities for line in str(samples[identity].get('full_text', '')).splitlines() if line.strip()]
            return [{**line, 'source_position': index} for index, line in enumerate(lines, start=1)]
        sample = samples.get(sample_id)
        if not isinstance(sample, dict):
            raise StoryModelError(f'REDACTED_2199{sample_id}')
        lines = [line for line in str(sample.get('full_text', '')).splitlines() if line.strip()]
        if not lines:
            raise StoryModelError(f'REDACTED_2200{sample_id}')
        return [{'source_position': position, 'source_line': line} for position, line in enumerate(lines, start=1)]
    corpus = load_zigou_corpus()
    if sample_id in corpus and delivery_story.get('reference_binding') != 'provided_context':
        return [{'source_position': position, 'source_line': line} for position, line in sorted(corpus[sample_id].items())]
    saved_model = story.get('writing_context', {}).get('reference_story_model', {})
    saved_source = saved_model.get('source', {}) if isinstance(saved_model, dict) else {}
    saved_sequence = saved_model.get('full_sequence', []) if isinstance(saved_model, dict) else []
    if not isinstance(saved_source, dict) or str(saved_source.get('sample_id', '')) != sample_id or (delivery_story.get('reference_binding') == 'provided_context' and saved_source.get('sample_ids') != delivery_story.get('reference_sample_ids')) or (not isinstance(saved_sequence, list)) or (not saved_sequence):
        raise StoryModelError(f'REDACTED_2201{sample_id}')
    try:
        sequence = [{'source_position': int(row.get('source_position', 0)), 'source_line': str(row.get('source_line', '')), **({'sample_id': str(row['sample_id'])} if 'sample_id' in row else {})} for row in saved_sequence if isinstance(row, dict)]
    except (TypeError, ValueError) as exc:
        raise StoryModelError(f'REDACTED_2202{sample_id}') from exc
    if [row['source_position'] for row in sequence] != list(range(1, len(sequence) + 1)) or any((not row['source_line'].strip() for row in sequence)):
        raise StoryModelError(f'REDACTED_2202{sample_id}')
    return sequence

def _validate_story_model_set(package_root: Path, slots: list[str], stories: dict[str, dict[str, Any]], materials: dict[str, Any], *, source_story_override: dict[str, Any] | None=None, creative_input: dict[str, Any] | None=None) -> None:
    slots = [slot for slot in slots if stories[slot].get('editing_route') != 'music_led']
    if not slots:
        return
    if not _story_model_required(materials):
        return
    source_story = validate_source_story_artifact(package_root, story=source_story_override, validated_materials=materials) if source_story_override is not None else validate_source_story_artifact(package_root, validated_materials=materials)
    for slot in slots:
        assert_story_voice_spine(stories[slot], materials=materials)
        delivery_story = stories[slot].get('delivery_story')
        if not isinstance(delivery_story, dict):
            raise StageContractError(f'{slot}REDACTED_2203')
        if str(delivery_story.get('slot', '')).strip().upper() != slot:
            raise StageContractError(f'{slot}REDACTED_2204')
        reference_sequence = _reference_sequence_for_story(stories[slot], creative_input=creative_input)
        validate_delivery_story_projection(stories[slot], source_story, reference_sequence)
        validate_reference_harness(delivery_story, reference_sequence)

def _compile_story_model_set(package_root: Path, slots: list[str], stories: dict[str, dict[str, Any]], materials: dict[str, Any], *, source_story_override: dict[str, Any] | None=None, creative_input: dict[str, Any] | None=None) -> None:
    source_story = validate_source_story_artifact(package_root, story=source_story_override, validated_materials=materials) if source_story_override is not None else validate_source_story_artifact(package_root, validated_materials=materials)
    if not _story_model_required(materials):
        return
    for slot in slots:
        assert_story_voice_spine(stories[slot], materials=materials)
        delivery_story = stories[slot].get('delivery_story')
        if not isinstance(delivery_story, dict):
            raise StageContractError(f'{slot}REDACTED_2203')
        reference_sequence = _reference_sequence_for_story(stories[slot], creative_input=creative_input)
        validate_delivery_story(delivery_story, source_story, reference_sequence)
        validate_reference_harness(delivery_story, reference_sequence)
        apply_delivery_story_projection(stories[slot], source_story, reference_sequence)

def build_continuous_creative_context(package_root: Path, package_name: str, slots: list[str], *, instruction: str) -> dict[str, Any]:
    validate_materials(package_root)
    materials = read_json(package_root / 'REDACTED_1297' / 'materials.json')
    creative_input = creative_authoring.build_creative_input(package_root, instruction=instruction, validated_materials=materials)
    output_scope = _creative_output_scope(package_root, slots, creative_input=creative_input, validated_materials=materials)
    request = creative_authoring.build_creative_model_request(creative_input, output_scope, package_root=package_root, validated_materials=materials)
    return request

def _gender_split_required_event_ids(registered_required_event_ids: list[str], eligible_event_ids: list[str]) -> list[str]:
    eligible = set(eligible_event_ids)
    return list(dict.fromkeys((event_id for event_id in registered_required_event_ids if event_id in eligible)))

def _exact_original_capacity_assignments(slots: list[str], original_event_ids_by_slot: dict[str, list[str]], required_original_ids_by_slot: dict[str, list[str]], current_event_by_id: dict[str, dict[str, Any]], *, optional_slots: set[str] | None=None) -> dict[str, str]:
    optional = optional_slots or set()
    active_slots = [slot for slot in slots if slot not in optional and (not required_original_ids_by_slot.get(slot)) and original_event_ids_by_slot.get(slot)]
    if len(active_slots) < 2:
        return {}
    pools = {slot: set(original_event_ids_by_slot[slot]) for slot in active_slots}
    common_pool = pools[active_slots[0]]
    if len(active_slots) != len(slots) or len(common_pool) != len(active_slots) or any((pool != common_pool for pool in pools.values())):
        return {}
    ordered_events = sorted(common_pool, key=lambda event_id: int(current_event_by_id[event_id].get('event_order', current_event_by_id[event_id].get('source_order', 1 << 30))))
    return dict(zip(active_slots, ordered_events, strict=True))

def _required_original_event_ids(current_event_by_id: dict[str, dict[str, Any]], original_allowed_ids: set[str], required_quotes: set[str]) -> list[str]:
    return list(dict.fromkeys((event_id for event_id, event in current_event_by_id.items() if event_id in original_allowed_ids and any((quote in str(event.get('text', '')).strip() for quote in required_quotes)))))

def _explicit_service_reply_event_ids(requirement_text: str, slot: str, current_event_by_id: dict[str, dict[str, Any]], original_allowed_ids: set[str], already_required_ids: list[str], validated_materials: dict[str, Any] | None) -> list[str]:
    if not re.search('REDACTED_2205', requirement_text):
        return []
    scoped_slots = {value.upper() for value in re.findall('REDACTED_2206', requirement_text)}
    if scoped_slots and slot.upper() not in scoped_slots:
        return []
    source_descriptions: dict[str, str] = {}
    if isinstance(validated_materials, dict):
        for material in validated_materials.get('materials', []):
            if not isinstance(material, dict):
                continue
            source_id = str(material.get('file') or material.get('source_id') or material.get('relative_path') or '').strip()
            if source_id:
                source_descriptions[source_id] = str(material.get('content', ''))

    def event_order(event_id: str) -> int:
        event = current_event_by_id.get(event_id, {})
        return int(event.get('event_order', event.get('source_order', 1 << 30)))
    question_ids = [event_id for event_id in already_required_ids if event_id in current_event_by_id and re.search('REDACTED_2207', str(current_event_by_id[event_id].get('text', '')))]
    if not question_ids:
        return []
    anchor_order = max((event_order(event_id) for event_id in question_ids))
    candidates: list[str] = []
    for event_id, event in current_event_by_id.items():
        if event_id not in original_allowed_ids:
            continue
        order = event_order(event_id)
        if order <= anchor_order or order > anchor_order + 3:
            continue
        text = str(event.get('text', ''))
        description = source_descriptions.get(str(event.get('source_id', '')), '')
        described_reply = bool(re.search('REDACTED_2208', description) and re.search('REDACTED_2209', description))
        spoken_reply = bool(re.search('REDACTED_2210', text))
        if described_reply or spoken_reply:
            candidates.append(event_id)
    return sorted(candidates, key=event_order)[:1]

def _source_event_duration_us(event: dict[str, Any]) -> int:
    source_range = event.get('source_range', {})
    if not isinstance(source_range, dict):
        source_range = {}
    start_us = int(event.get('source_start_us', source_range.get('source_start_us', 0)))
    end_us = int(event.get('source_end_us', source_range.get('source_end_us', 0)))
    return max(0, end_us - start_us)

def _creative_output_scope(package_root: Path, requested_slots: list[str], *, creative_input: dict[str, Any] | None=None, validated_materials: dict[str, Any] | None=None) -> dict[str, Any]:
    slots = resolve_dynamic_slots(package_root, requested_slots)
    operation = current_operation_for_package(package_root)
    operation_scope_slots = operation.get('scope_slots') or slots
    explicit_role_by_slot = {slot: role for slot, role in explicit_slot_roles(operation, operation_scope_slots).items() if slot in slots}
    explicit_tts_voice_by_slot = {slot: {'liangliang': 'REDACTED_1451', 'xiebrorou': 'REDACTED_1452'}[role] for slot, role in explicit_role_by_slot.items() if role in {'liangliang', 'xiebrorou'}}
    explicit_tts_only_slots = set(explicit_tts_voice_by_slot)
    complete_original_spine_slots = set(explicit_complete_story_slots(operation, operation_scope_slots)).intersection(slots)
    slots = [slot for slot in slots if operation.get('editing_routes_by_slot', {}).get(slot) != 'music_led']
    requested_voice_route = str(operation.get('requested_voice_route', '') if isinstance(operation, dict) else '').strip()
    current_events = [event for event in (creative_input or {}).get('dialogue_events', []) if isinstance(event, dict) and str(event.get('source_event_id', ''))]
    current_event_by_id = {str(event['source_event_id']): event for event in current_events}
    quick_take_bindings = {str(slot).upper(): copy.deepcopy(binding) for slot, binding in (operation.get('quick_take_bindings') or {}).items() if str(slot).upper() in slots and str(slot).upper() not in explicit_tts_only_slots and isinstance(binding, dict)}
    quick_take_event_ids = {str(binding.get('source_event_id', '')) for binding in quick_take_bindings.values() if str(binding.get('source_event_id', ''))}
    character_gender_by_slot = {slot: gender for slot, gender in separate_character_genders(operation, operation.get('scope_slots') or slots).items() if slot in slots}
    from scripts.visual_selection_policy import preferred_character_genders
    preferred_gender_by_slot = preferred_character_genders(operation, slots)
    source_gender_by_id = source_character_genders(validated_materials) if (character_gender_by_slot or preferred_gender_by_slot) and isinstance(validated_materials, dict) else {}
    reuse_permitted = len(slots) == 1 and media_reuse_allowed(operation, slots[0])
    reserved_by_other_slots: set[str] = set()
    for story_path in (package_root / 'REDACTED_1297').glob('REDACTED_2211'):
        other_slot = story_path.stem.removesuffix('_story').upper()
        if other_slot in slots or other_slot == 'SOURCE' or all((initial_batch_reuse_allowed(slot, other_slot) for slot in slots)):
            continue
        try:
            other_story = assert_current_stage(package_root, 'direction', other_slot)
        except (OSError, UnicodeError, ValueError, StageContractError):
            continue
        for beat in other_story.get('delivery_story', {}).get('beats', []):
            if not isinstance(beat, dict):
                continue
            event_id = str(beat.get('source_event_id', '')).strip()
            if event_id:
                reserved_by_other_slots.add(event_id)
    if reuse_permitted:
        reserved_by_other_slots.clear()
    context_allowed_ids = set(current_event_by_id) - reserved_by_other_slots
    original_allowed_ids = {event_id for event_id in context_allowed_ids if current_event_by_id[event_id].get('original_voice_available') is True and current_event_by_id[event_id].get('speech_role') != 'production_direction'}
    source_story_original_ids_by_slot: dict[str, list[str]] = {}
    source_story_voice_routes: dict[str, str] = {}
    try:
        source_story = assert_current_stage(package_root, 'source_story')
    except (OSError, UnicodeError, ValueError, StageContractError):
        source_story = {}
    source_stories = source_story.get('stories', []) if isinstance(source_story, dict) and operation.get('kind') == 'copy' else []
    for story in source_stories:
        if not isinstance(story, dict):
            continue
        slot = str(story.get('slot', '')).strip().upper()
        if slot not in slots:
            continue
        prior_voice_route = str(story.get('voice_route', '')).strip()
        if requested_voice_route and prior_voice_route and ((requested_voice_route == 'tts_only') != (prior_voice_route == 'tts_only')):
            continue
        source_story_original_ids_by_slot[slot] = [str(value) for value in story.get('ordered_event_ids', []) if str(value) in current_event_by_id]
        source_story_voice_routes[slot] = str(story.get('voice_route', '')).strip()
    current_requirement = (creative_input or {}).get('current_requirement', {}) if isinstance(creative_input, dict) else {}
    required_quotes_by_slot = current_requirement.get('required_original_quotes', {}) if isinstance(current_requirement, dict) else {}
    requirement_text = (str(current_requirement.get('text', '')) if isinstance(current_requirement, dict) else str(current_requirement or '')).strip()
    if not requirement_text and isinstance(operation, dict):
        requirement_text = str(operation.get('user_text', '')).strip()
    mandatory_cta_ids = {event_id for event_id, event in current_event_by_id.items() if event_id in original_allowed_ids and is_complete_group_buy_cta_text(event.get('text', ''))} if is_complete_group_buy_cta_text(requirement_text) else set()
    complete_gender_split = bool(requested_voice_route in {'original_only', 'mixed_original_tts'} and operation.get('visual_layout') == 'single_track' and character_gender_by_slot and re.search('REDACTED_2212', requirement_text))
    complete_gender_spine = bool(complete_gender_split and re.search('REDACTED_2213', requirement_text))
    preserve_confirmed_originals = requested_voice_route == 'original_only' and bool(re.search('REDACTED_2214', requirement_text))
    source_led_original_spine = bool(len(slots) == 1 and requested_voice_route in {'original_only', 'mixed_original_tts'} and re.search('REDACTED_2215', requirement_text))
    confirmed_original_ids = {event_id for event_id, event in current_event_by_id.items() if event_id in original_allowed_ids and event.get('speech_role') == 'story_dialogue' and isinstance(event.get('transcription_correction'), dict) and (event['transcription_correction'].get('take_status') == 'successful') and isinstance(event.get('speech_role_correction'), dict) and (event['speech_role_correction'].get('corrected_speech_role') == 'story_dialogue')}
    story_seeds: list[dict[str, Any]] = []
    required_original_ids_by_slot: dict[str, list[str]] = {}
    for slot in slots:
        quick_binding = quick_take_bindings.get(slot)
        required_quotes = {str(value).strip() for value in required_quotes_by_slot.get(slot, []) if str(value).strip()}
        required_event_ids = _required_original_event_ids(current_event_by_id, original_allowed_ids, required_quotes)
        prior_spine_ids = [event_id for event_id in source_story_original_ids_by_slot.get(slot, []) if not character_gender_by_slot or source_gender_by_id.get(str(current_event_by_id[event_id].get('source_id', ''))) == character_gender_by_slot.get(slot) or event_id in mandatory_cta_ids]
        required_event_ids = list(dict.fromkeys([*prior_spine_ids, *required_event_ids, *mandatory_cta_ids]))
        explicit_reply_event_ids = _explicit_service_reply_event_ids(requirement_text, slot, current_event_by_id, original_allowed_ids, required_event_ids, validated_materials)
        required_event_ids = list(dict.fromkeys([*required_event_ids, *explicit_reply_event_ids]))
        required_event_ids.sort(key=lambda event_id: int(current_event_by_id[event_id].get('event_order', current_event_by_id[event_id].get('source_order', 1 << 30))))
        if slot in explicit_tts_only_slots:
            required_event_ids = []
        if preserve_confirmed_originals or complete_gender_split:
            required_event_ids = list(dict.fromkeys([*required_event_ids, *(event_id for event_id in current_event_by_id if event_id in confirmed_original_ids and (not complete_gender_split or source_gender_by_id.get(str(current_event_by_id[event_id].get('source_id', ''))) == character_gender_by_slot.get(slot)))]))
        required_original_ids_by_slot[slot] = [str(quick_binding['source_event_id'])] if isinstance(quick_binding, dict) else list(required_event_ids)
        story_seeds.append({'slot': slot, 'story_id': f'REDACTED_2175{slot}', 'required_event_ids': list(required_original_ids_by_slot[slot]), **({'conversion_mode': 'one_take_quick'} if isinstance(quick_binding, dict) else {}), **({'program_owned_complete_original_spine': True} if explicit_reply_event_ids else {})})
    quick_original_event_ids = {event_id for values in source_story_original_ids_by_slot.values() for event_id in values} or confirmed_original_ids
    original_only_single_event = requested_voice_route == 'original_only' and len(quick_original_event_ids) == 1
    ordinary_conversion_mode = 'real_voice_short_conversion' if any((marker in requirement_text for marker in ('REDACTED_2216', 'REDACTED_2217', 'REDACTED_2218', 'REDACTED_2219'))) or requested_voice_route == 'original_only' or complete_gender_split else 'long_conversion'
    if requested_voice_route != 'tts_only' and isinstance(validated_materials, dict):
        try:
            predecessor_plans = {} if reuse_permitted else load_reservation_plans(package_root, slots)
            independent_sources = independent_original_sources(validated_materials, {'REDACTED_1427': {'current_requirement': {'text': requirement_text}}})
            physically_available_ids = available_original_event_ids(validated_materials, current_events, predecessor_plans, independent_source_ids=independent_sources, allow_voiceover_without_carrier=isinstance(operation, dict) and operation.get('visual_layout') == DUAL_TRACK)
        except ShotAllocationError as exc:
            raise StageContractError(str(exc)) from exc
        original_allowed_ids &= physically_available_ids
        context_allowed_ids -= {event_id for event_id, event in current_event_by_id.items() if event.get('original_voice_available') is True and event_id not in original_allowed_ids}

    def spoken_key(event_id: str) -> str:
        return ''.join((character for character in str(current_event_by_id.get(event_id, {}).get('text', '')) if character.isalnum()))
    available_by_spoken: dict[str, list[str]] = {}
    for event_id in original_allowed_ids:
        key = spoken_key(event_id)
        if key:
            available_by_spoken.setdefault(key, []).append(event_id)
    for values in available_by_spoken.values():
        values.sort(key=lambda event_id: int(current_event_by_id[event_id].get('event_order', current_event_by_id[event_id].get('source_order', 1 << 30))))
    for slot in slots:
        resolved_required_ids: list[str] = []
        for event_id in required_original_ids_by_slot.get(slot, []):
            resolved_event_id = event_id
            if event_id not in original_allowed_ids:
                replacements = available_by_spoken.get(spoken_key(event_id), [])
                if replacements:
                    resolved_event_id = replacements[0]
            if resolved_event_id not in resolved_required_ids:
                resolved_required_ids.append(resolved_event_id)
        required_original_ids_by_slot[slot] = resolved_required_ids
        for seed in story_seeds:
            if str(seed.get('slot', '')).strip().upper() == slot:
                seed['required_event_ids'] = list(resolved_required_ids)
    if not requested_voice_route:
        spoken_groups: dict[str, list[str]] = {}
        for event_id in original_allowed_ids:
            spoken = ''.join((character for character in str(current_event_by_id[event_id].get('text', '')) if character.isalnum()))
            if spoken:
                spoken_groups.setdefault(spoken, []).append(event_id)
        required_priority = list(dict.fromkeys((event_id for slot in slots for event_id in required_original_ids_by_slot.get(slot, []) if event_id in original_allowed_ids)))
        ambiguous_ids: set[str] = set()
        for values in spoken_groups.values():
            if len(values) <= 1:
                continue
            required_event_id = next((event_id for event_id in required_priority if event_id in values), '')
            retained_ids = quick_take_event_ids.intersection(values)
            if required_event_id:
                retained_ids.add(required_event_id)
            if retained_ids:
                ambiguous_ids.update((event_id for event_id in values if event_id not in retained_ids))
            else:
                ambiguous_ids.update(values)
        original_allowed_ids -= ambiguous_ids
    automatic_restatement_ids = [event_id for event_id, event in current_event_by_id.items() if event_id in context_allowed_ids and event.get('source_voice_route') == 'tts_restatement_only']
    restatement_ids_by_slot: dict[str, list[str]] = {slot: list(automatic_restatement_ids) for slot in slots}
    if isinstance(operation, dict):
        revision_context = operation.get('revision_context', {})
        overrides = operation.get('source_voice_overrides')
        if not isinstance(overrides, dict) and isinstance(revision_context, dict):
            overrides = revision_context.get('source_voice_overrides', {})
        if isinstance(overrides, dict):
            for slot, override in overrides.items():
                if slot not in slots or not isinstance(override, dict):
                    continue
                if override.get('mode') != 'replace_unintelligible_original_with_tts' or not str(override.get('user_quote', '')).strip() or (not str(override.get('source', '')).strip()):
                    continue
                event_ids = [str(value) for value in override.get('source_event_ids', []) if str(value) in current_event_by_id]
                if event_ids:
                    restatement_ids_by_slot[str(slot)] = list(dict.fromkeys([*restatement_ids_by_slot.get(str(slot), []), *event_ids]))
    for seed in story_seeds:
        slot = str(seed.get('slot', '')).strip().upper()
        restated = set(restatement_ids_by_slot.get(slot, []))
        if restated:
            seed['required_event_ids'] = [event_id for event_id in seed.get('required_event_ids', []) if event_id not in restated]
    autonomous_voice_slots = []
    if character_gender_by_slot or preferred_gender_by_slot:
        desired_gender_by_slot = {**preferred_gender_by_slot, **character_gender_by_slot}
        original_event_ids_by_slot = {slot: list(dict.fromkeys([*(event_id for event_id, event in current_event_by_id.items() if event_id in original_allowed_ids and slot in desired_gender_by_slot and (event_id not in set(restatement_ids_by_slot.get(slot, []))) and (source_gender_by_id.get(str(event.get('source_id', ''))) == desired_gender_by_slot.get(slot))), *(event_id for event_id in required_original_ids_by_slot.get(slot, []) if event_id in original_allowed_ids and event_id not in set(restatement_ids_by_slot.get(slot, [])))])) for slot in slots}
        for slot in slots:
            if slot in preferred_gender_by_slot and (not original_event_ids_by_slot[slot]):
                original_event_ids_by_slot[slot] = [event_id for event_id in current_event_by_id if event_id in original_allowed_ids and event_id not in set(restatement_ids_by_slot.get(slot, []))]
                if requested_voice_route != 'original_only':
                    autonomous_voice_slots.append(slot)
    else:
        original_event_ids_by_slot = {slot: [event_id for event_id in source_story_original_ids_by_slot.get(slot, original_allowed_ids) if event_id in original_allowed_ids and event_id not in set(restatement_ids_by_slot.get(slot, []))] for slot in slots}
    for slot in slots:
        original_event_ids_by_slot[slot] = sorted(dict.fromkeys([*original_event_ids_by_slot.get(slot, []), *(event_id for event_id in required_original_ids_by_slot.get(slot, []) if event_id in original_allowed_ids and event_id not in set(restatement_ids_by_slot.get(slot, [])))]), key=lambda event_id: int(current_event_by_id[event_id].get('event_order', current_event_by_id[event_id].get('source_order', 1 << 30))))
    seed_by_slot = {str(seed['slot']): seed for seed in story_seeds}
    complete_story_event_ids_by_slot: dict[str, list[str]] = {}
    for slot in complete_original_spine_slots:
        event_ids = list(original_event_ids_by_slot.get(slot, []))
        if not event_ids:
            raise StageContractError(f'{slot}REDACTED_2220')
        complete_story_event_ids_by_slot[slot] = event_ids
        required_original_ids_by_slot[slot] = list(event_ids)
        seed_by_slot[slot]['required_event_ids'] = list(event_ids)
        seed_by_slot[slot]['program_owned_complete_original_spine'] = True
    exact_capacity_assignments = _exact_original_capacity_assignments(slots, original_event_ids_by_slot, required_original_ids_by_slot, current_event_by_id, optional_slots=set(autonomous_voice_slots))
    for slot, event_id in exact_capacity_assignments.items():
        original_event_ids_by_slot[slot] = [event_id]
    for slot in slots:
        if slot in quick_take_bindings:
            event_id = str(quick_take_bindings[slot]['source_event_id'])
            if event_id not in original_allowed_ids:
                raise StageContractError(f'{slot}REDACTED_2221')
            original_event_ids_by_slot[slot] = [event_id]
        else:
            original_event_ids_by_slot[slot] = [event_id for event_id in original_event_ids_by_slot.get(slot, [str(event.get('source_event_id', '')) for event in current_events if str(event.get('source_event_id', '')) in original_allowed_ids]) if event_id not in quick_take_event_ids]
        if preserve_confirmed_originals:
            original_event_ids_by_slot[slot] = [event_id for event_id in current_event_by_id if event_id in confirmed_original_ids and event_id in original_allowed_ids and (event_id not in set(restatement_ids_by_slot.get(slot, [])))]
    if source_led_original_spine:
        slot = slots[0]
        event_ids = sorted((event_id for event_id in original_allowed_ids if event_id not in set(restatement_ids_by_slot.get(slot, [])) and event_id not in quick_take_event_ids), key=lambda event_id: int(current_event_by_id[event_id].get('event_order', current_event_by_id[event_id].get('source_order', 1 << 30))))
        if not event_ids:
            raise StageContractError('REDACTED_2222')
        original_event_ids_by_slot[slot] = event_ids
        seed = next((row for row in story_seeds if row['slot'] == slot))
        seed['required_event_ids'] = list(event_ids)
        seed['program_owned_complete_original_spine'] = True
    if complete_gender_split:
        minimum_originals = 1
        minimum_original_duration_us = 8000000
        seed_by_slot = {str(seed['slot']): seed for seed in story_seeds}
        for slot in slots:
            event_ids = list(dict.fromkeys(original_event_ids_by_slot.get(slot, [])))
            original_duration_us = sum((_source_event_duration_us(current_event_by_id[event_id]) for event_id in event_ids if event_id in current_event_by_id))
            if requested_voice_route == 'mixed_original_tts' and (len(event_ids) < minimum_originals or original_duration_us < minimum_original_duration_us):
                original_event_ids_by_slot[slot] = []
                seed_by_slot[slot]['required_event_ids'] = []
            else:
                original_event_ids_by_slot[slot] = event_ids
                if complete_gender_spine:
                    seed_by_slot[slot]['required_event_ids'] = event_ids
                    seed_by_slot[slot]['program_owned_complete_original_spine'] = True
                else:
                    seed_by_slot[slot]['required_event_ids'] = _gender_split_required_event_ids(seed_by_slot[slot].get('required_event_ids', []), event_ids)
                    if seed_by_slot[slot]['required_event_ids']:
                        seed_by_slot[slot]['program_owned_complete_original_spine'] = True
    for slot, event_ids in complete_story_event_ids_by_slot.items():
        original_event_ids_by_slot[slot] = list(event_ids)
        seed_by_slot[slot]['required_event_ids'] = list(event_ids)
        seed_by_slot[slot]['program_owned_complete_original_spine'] = True
    for slot in explicit_tts_only_slots:
        original_event_ids_by_slot[slot] = []
        required_original_ids_by_slot[slot] = []
        seed_by_slot[slot]['required_event_ids'] = []
        seed_by_slot[slot].pop('program_owned_complete_original_spine', None)
    automatic_tts_only_slots = [slot for slot in slots if slot in explicit_tts_only_slots or (slot in character_gender_by_slot and (not original_event_ids_by_slot.get(slot))) or (source_story_original_ids_by_slot and (not original_event_ids_by_slot.get(slot)) and (bool(source_story_original_ids_by_slot.get(slot)) or source_story_voice_routes.get(slot) == 'tts_only')) or (not source_story_original_ids_by_slot and (not original_allowed_ids - set(restatement_ids_by_slot.get(slot, []))) and (restatement_ids_by_slot.get(slot) or not requested_voice_route))]
    fact_only_without_speech = not current_events and isinstance(operation, dict) and bool(operation.get('creative_facts_quotes')) and isinstance(validated_materials, dict) and all((row.get('has_human_speech') is False for row in validated_materials.get('materials', []) if isinstance(row, dict)))
    if fact_only_without_speech:
        automatic_tts_only_slots = list(slots)
    confirmed_article = _confirmed_local_script_articles(package_root, operation, slots)
    if confirmed_article is not None and confirmed_article[1].get('source_kind') == 'confirmed_conversation_article' and (len(slots) == 1) and (not requested_voice_route) and (not operation.get('required_original_quotes')):
        slot = slots[0]
        compact_article = ''.join((ch for ch in confirmed_article[0][slot] if ch.isalnum()))
        matching_ids = [event_id for event_id in original_event_ids_by_slot.get(slot, []) if (spoken := spoken_key(event_id)) and spoken in compact_article]
        original_event_ids_by_slot[slot] = matching_ids
        for seed in story_seeds:
            if str(seed.get('slot', '')).strip().upper() == slot:
                seed['required_event_ids'] = matching_ids
                seed.pop('program_owned_complete_original_spine', None)
        if not matching_ids:
            automatic_tts_only_slots = list(dict.fromkeys([*automatic_tts_only_slots, slot]))
    if requested_voice_route == 'original_only':
        missing_original_slots = [slot for slot in slots if not original_event_ids_by_slot.get(slot)]
        if missing_original_slots:
            raise StageContractError('REDACTED_2223' + ', '.join(missing_original_slots) + 'REDACTED_2224')
        automatic_tts_only_slots = [slot for slot in automatic_tts_only_slots if not original_event_ids_by_slot.get(slot)]
    preferred_complete_takes = {}
    if requested_voice_route != 'tts_only':
        try:
            from scripts.aheng_creative_authoring import select_quick_take_bindings
        except ImportError:
            from aheng_creative_authoring import select_quick_take_bindings
        for slot, gender in {**preferred_gender_by_slot, **character_gender_by_slot}.items():
            if slot in quick_take_bindings or slot in automatic_tts_only_slots:
                continue
            allowed = set(original_event_ids_by_slot.get(slot, []))
            candidates = []
            for event in current_events:
                if event['source_event_id'] not in allowed:
                    continue
                selected = select_quick_take_bindings([event], slot_genders={slot: gender}, source_genders=source_gender_by_id, required_quotes_by_slot=required_quotes_by_slot)
                if slot in selected:
                    candidates.append(selected[slot])
            if candidates:
                preferred_complete_takes[slot] = candidates
    return {'mode': 'final_stories_only', 'preferred_complete_takes_by_slot': preferred_complete_takes, 'requested_slots': slots, 'ordinary_conversion_mode': ordinary_conversion_mode, **({'requested_voice_route': 'original_only' if complete_gender_split and (not automatic_tts_only_slots) else requested_voice_route} if requested_voice_route else {}), 'shared_allowed_context_event_ids': [str(event['source_event_id']) for event in current_events if str(event['source_event_id']) in context_allowed_ids], 'shared_allowed_original_event_ids': [str(event['source_event_id']) for event in current_events if str(event['source_event_id']) in original_allowed_ids], **({'original_event_ids_by_slot': original_event_ids_by_slot} if source_story_original_ids_by_slot or character_gender_by_slot or preferred_gender_by_slot or quick_take_bindings or preserve_confirmed_originals or (confirmed_article is not None) or exact_capacity_assignments else {}), 'tts_restatement_event_ids_by_slot': restatement_ids_by_slot, 'cross_presenter_cta_event_ids': sorted(mandatory_cta_ids), 'automatic_tts_only_slots': automatic_tts_only_slots, 'voice_resolution_by_slot': {slot: {'slot': slot, 'requested_person': explicit_role_by_slot.get(slot, character_gender_by_slot.get(slot, 'unspecified')), **({'requested_tts_voice': explicit_tts_voice_by_slot[slot]} if slot in explicit_tts_voice_by_slot else {}), **({'preferred_person': preferred_gender_by_slot[slot]} if slot in preferred_gender_by_slot else {}), 'material_decision': 'no_eligible_original_spine' if slot in automatic_tts_only_slots else 'eligible_original_spine', 'eligible_original_event_ids': list(original_event_ids_by_slot.get(slot, sorted(original_allowed_ids))), 'automatic_tts': slot in automatic_tts_only_slots, 'authorization': {'operation_id': str(operation.get('operation_id', '')), 'user_quote': str(operation.get('user_text', ''))}} for slot in slots}, 'optional_original_slots': [slot for slot in dict.fromkeys([*operation.get('optional_original_slots', []), *autonomous_voice_slots]) if slot in slots], 'story_seeds': story_seeds, 'quick_take_bindings': quick_take_bindings, 'quick_take_slots': [slot for slot in slots if slot in quick_take_bindings], **({'minimum_non_cta_original_events': 1} if original_only_single_event or complete_gender_split else {})}

def _standard_writing_scope(output_scope: dict[str, Any]) -> dict[str, Any]:
    scope = copy.deepcopy(output_scope)
    quick_slots = {str(value).upper() for value in scope.get('quick_take_slots', [])}
    if not quick_slots:
        return scope
    quick_event_ids = {str(binding.get('source_event_id', '')) for slot, binding in scope.get('quick_take_bindings', {}).items() if str(slot).upper() in quick_slots and isinstance(binding, dict)}
    scope['requested_slots'] = [slot for slot in scope.get('requested_slots', []) if slot not in quick_slots]
    scope['story_seeds'] = [row for row in scope.get('story_seeds', []) if isinstance(row, dict) and str(row.get('slot', '')).upper() not in quick_slots]
    scope['shared_allowed_context_event_ids'] = [value for value in scope.get('shared_allowed_context_event_ids', []) if str(value) not in quick_event_ids]
    scope['shared_allowed_original_event_ids'] = [value for value in scope.get('shared_allowed_original_event_ids', []) if str(value) not in quick_event_ids]
    for key in ('original_event_ids_by_slot', 'tts_restatement_event_ids_by_slot', 'preferred_complete_takes_by_slot', 'voice_resolution_by_slot'):
        mapping = scope.get(key)
        if isinstance(mapping, dict):
            scope[key] = {slot: values for slot, values in mapping.items() if str(slot).upper() not in quick_slots}
    for key in ('automatic_tts_only_slots', 'optional_original_slots'):
        scope[key] = [slot for slot in scope.get(key, []) if str(slot).upper() not in quick_slots]
    scope.pop('quick_take_bindings', None)
    scope.pop('quick_take_slots', None)
    return scope

def _active_direction_task_slots(operation: dict[str, Any], direction_binding: dict[str, Any], requested_slots: list[str]) -> list[str]:
    operation_slots = operation.get('scope_slots')
    if isinstance(operation_slots, list) and operation_slots:
        return normalize_slots(operation_slots)
    registered_slots = direction_binding.get('scope_slots')
    if isinstance(registered_slots, list) and registered_slots:
        return normalize_slots(registered_slots)
    return normalize_slots(requested_slots)

def validate_stories(package_root: Path, slots: list[str]) -> dict[str, dict[str, Any]]:
    validate_materials(package_root)
    materials = read_json(package_root / 'REDACTED_1297' / 'materials.json')
    paths = _story_paths(package_root, slots)
    stories = {slot: assert_current_stage(package_root, 'direction', slot) for slot in slots}
    _validate_story_model_set(package_root, slots, stories, materials)
    errors: list[str] = []
    for slot in slots:
        errors.extend((f'{slot}: {item}' for item in validate_story_inputs(paths[slot], stories[slot], validated_ledger=materials)))
    if errors:
        raise StageContractError('REDACTED_2225' + '\n- '.join(errors))
    voice_stories = {slot: story for slot, story in stories.items() if story.get('editing_route') != 'music_led'}
    if voice_stories:
        assert_selected_speech_story_coverage(voice_stories, materials, source_story=assert_current_stage(package_root, 'source_story'))
    assert_story_set_distinct(stories)
    return stories

def _compile_story_documents(package_root: Path, slots: list[str], stories: dict[str, dict[str, Any]], materials: dict[str, Any], *, source_story_override: dict[str, Any] | None=None, creative_input: dict[str, Any] | None=None) -> dict[str, dict[str, Any]]:
    stories = copy.deepcopy(stories)
    requirement = (creative_input or {}).get('current_requirement', {})
    for slot, story in stories.items():
        if media_reuse_allowed(requirement, slot):
            story['media_reuse_permission'] = copy.deepcopy(requirement['media_reuse_permission'])
    _compile_story_model_set(package_root, slots, stories, materials, source_story_override=source_story_override, creative_input=creative_input)
    paths = _story_paths(package_root, slots)
    errors: list[str] = []
    for slot, story in stories.items():
        errors.extend((f'{slot}: {item}' for item in validate_story_inputs(paths[slot], story, validated_ledger=materials)))
    if errors:
        raise StageContractError('REDACTED_2226' + '\n- '.join(errors))
    assert_selected_speech_story_coverage(stories, materials, source_story=source_story_override)
    assert_story_set_distinct(stories)
    return stories

def _bind_compiled_stories_for_publish(package_root: Path, package_name: str, slots: list[str], stories: dict[str, dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    bound = copy.deepcopy(stories)
    bundle = stage_bundle_template(phase=PHASE, package_root=package_root, package_name=package_name, slots=slots, artifacts=bound)
    for slot in slots:
        bind_stage_inputs(package_root, PHASE, bound[slot], slot, expected=bundle['workflow_inputs'][slot])
    bundle['artifacts'] = bound
    return (bound, bundle)

def _without_commit_stamp(document: dict[str, Any]) -> dict[str, Any]:
    value = copy.deepcopy(document)
    receipt = value.get('REDACTED_1349')
    if isinstance(receipt, dict):
        receipt.pop('committed_modified_ns', None)
    return value

def _verify_published_stories(paths: dict[str, Path], stories: dict[str, dict[str, Any]]) -> None:
    for slot, path in paths.items():
        written = read_json(path)
        if _without_commit_stamp(written) != _without_commit_stamp(stories[slot]):
            raise StageContractError(f'{slot}REDACTED_2227')

def _publish_compiled_stories(package_root: Path, slots: list[str], stories: dict[str, dict[str, Any]]) -> dict[str, Any]:
    paths = _story_paths(package_root, slots)
    write_json_batch({paths[slot]: stories[slot] for slot in slots}, allowed_root=package_root / 'REDACTED_1297', after_write=lambda: _verify_published_stories(paths, stories))
    return {'ok': True, 'phase': PHASE, 'slots': slots, 'outputs': [str(paths[slot]) for slot in slots]}

def _compile_creative_story(package_root: Path, package_name: str, slot: str, authored: dict[str, Any], source_story: dict[str, Any], source_story_id: str, instruction: str, dialogue_events: list[creative_authoring.DialogueEvent], duration_requirement_override: dict[str, Any] | None=None, caption_context: dict[str, Any] | None=None) -> tuple[dict[str, Any], list[creative_authoring.ResolvedVoiceNode], dict[str, Any]]:
    caption_context = caption_context or caption_context_for_package(package_root)
    all_source_events = {str(row.get('source_event_id', '')): row for row in source_story.get('events', []) if isinstance(row, dict) and str(row.get('source_event_id', ''))}
    source_story_row = next((row for row in source_story['stories'] if row.get('story_id') == source_story_id))
    context_ids = [str(value) for value in source_story_row.get('context_turn_ids', [])]
    selected_ids = [str(value) for value in source_story_row.get('ordered_event_ids', [])]
    fact_only_story = not context_ids and str(source_story_row.get('voice_route', '')) == 'tts_only' and bool(current_requirement_for_package(package_root).get('creative_facts_quotes', []))
    context_events = {event_id: all_source_events[event_id] for event_id in context_ids if event_id in all_source_events}
    source_events = {event_id: context_events[event_id] for event_id in selected_ids if event_id in context_events}
    if list(context_events) != context_ids or list(source_events) != selected_ids:
        raise StageContractError(f'{slot}REDACTED_2228')
    beats: list[dict[str, Any]] = []
    resolved_sequence = creative_authoring.resolve_voice_sequence(authored.get('voice_sequence', []), dialogue_events, package_root=package_root)
    resolved_nodes: list[creative_authoring.ResolvedVoiceNode] = []
    layout_beats: list[dict[str, Any]] = []
    caption_index_maps: list[list[tuple[int, int]]] = []
    restated_source_ids: list[str] = []
    for index, unit in enumerate(resolved_sequence, start=1):
        if not isinstance(unit, dict):
            raise StageContractError(f'{slot}REDACTED_2140{index - 1}REDACTED_2117')
        event_id = f'{slot}-{index:02d}'
        kind = str(unit.get('kind', '')).strip()
        caption_units, caption_index_map = _normalize_caption_units(list(unit['caption_units']), protected_names=caption_context['names'])
        unit['caption_units'] = caption_units
        unit['final_text'] = ''.join(caption_units)
        caption_index_maps.append(caption_index_map)
        text = ''.join((str(piece) for piece in caption_units))
        layout_beats.append({'event_id': event_id, 'caption_units': list(caption_units)})
        if kind in {'original', 'tts_restatement'}:
            source_event_id = str(unit.get('source_event_id', '')).strip()
            source = (source_events if kind == 'original' else context_events).get(source_event_id)
            if source is None:
                raise StageContractError(f'{slot}: {event_id}REDACTED_2229')
            origin = 'original' if kind == 'original' else 'transcript_tts'
            beat = {'delivery_event_id': event_id, 'origin': origin, 'source_event_id': source_event_id, 'statement': text if kind == 'original' else source['statement'], 'evidence_refs': [f"REDACTED_2230{source['material_candidate_id']}"]}
            if kind == 'original':
                decision = str(unit['decision'])
                character_references = unit.get('transcript_character_references', [])
                if not isinstance(character_references, list) or not character_references:
                    raise StageContractError(f'{slot}: {event_id}REDACTED_2231')
                starts = [int(reference['transcript_character_start']) for reference in character_references if isinstance(reference, dict)]
                ends = [int(reference['transcript_character_end']) for reference in character_references if isinstance(reference, dict)]
                if len(starts) != len(character_references) or len(ends) != len(character_references):
                    raise StageContractError(f'{slot}: {event_id}REDACTED_2232')
                beat['original_adoption_span'] = {'transcript_character_start': min(starts), 'transcript_character_end': max(ends)}
            else:
                restated_source_ids.append(source_event_id)
            beats.append(beat)
        elif kind == 'tts_bridge':
            raw_supports = unit.get('supports_source_event_ids', [])
            if not isinstance(raw_supports, list):
                raise StageContractError(f'{slot}: {event_id}REDACTED_2233')
            supports = [str(value) for value in raw_supports]
            unknown_supports = [source_id for source_id in supports if source_id not in context_events]
            if unknown_supports:
                raise StageContractError(f'{slot}: {event_id}REDACTED_2234{unknown_supports}')
            evidence_refs = [f"REDACTED_2230{context_events[source_id]['material_candidate_id']}" for source_id in supports]
            if unit.get('supports_current_requirement') is True:
                evidence_refs.append('REDACTED_2235')
            context_binding = unit.get('context_source_event_ids')
            if context_binding is not None:
                if set(context_binding) != set(context_ids) or supports:
                    raise StageContractError(f'{slot}: {event_id}REDACTED_2236')
                evidence_refs.extend((f"REDACTED_2230{context_events[source_id]['material_candidate_id']}" for source_id in context_ids))
            if not evidence_refs and fact_only_story:
                evidence_refs.append('REDACTED_2235')
            if not evidence_refs:
                raise StageContractError(f'{slot}REDACTED_2237')
            beats.append({'delivery_event_id': event_id, 'origin': 'tts_bridge', 'statement': text, 'supports_source_event_ids': supports, **({'context_source_event_ids': list(context_binding)} if context_binding is not None else {}), 'evidence_refs': list(dict.fromkeys(evidence_refs))})
        else:
            raise StageContractError(f'{slot}: {event_id}REDACTED_2238{kind}')
        resolved_node = copy.deepcopy(unit)
        resolved_node['event_id'] = event_id
        resolved_node['source_event_ids'] = [str(unit.get('source_event_id', ''))] if str(unit.get('source_event_id', '')) else list(unit.get('supports_source_event_ids', []))
        resolved_node['evidence_refs'] = copy.deepcopy(beats[-1].get('evidence_refs', []))
        resolved_nodes.append(resolved_node)
    used_source_ids = [str(beat.get('source_event_id', '')) for beat in beats if beat.get('origin') == 'original']
    if set(used_source_ids) != set(selected_ids):
        raise StageContractError(f'{slot}REDACTED_2239{used_source_ids}REDACTED_2240{selected_ids}')
    conversion_mode = str(authored.get('conversion_mode', 'long_conversion'))
    duration_requirement = duration_requirement_override or duration_requirement_from_text(instruction)
    delivery_story: dict[str, Any] = {'schema_version': 1, 'story_type': 'delivery_story', 'delivery_story_id': f'REDACTED_2241{slot}', 'slot': slot, 'source_story_id': source_story_id, 'reference_sample_id': str(authored['reference_sample_ids'][0]), 'reference_sample_ids': copy.deepcopy(authored['reference_sample_ids']), **({'reference_binding': 'provided_context'} if authored.get('reference_binding') == 'provided_context' else {}), 'conversion_mode': conversion_mode, 'voice_route': creative_authoring.derive_voice_route(resolved_sequence), 'duration_requirement': copy.deepcopy(duration_requirement), 'speaker_line_id': source_story_row['speaker_line_id'], 'participant_speaker_line_ids': source_story_row['participant_speaker_line_ids'], 'beats': beats}
    if restated_source_ids:
        automatic_ids = {str(event.get('source_event_id', '')) for event in dialogue_events if isinstance(event, dict) and event.get('source_voice_route') == 'tts_restatement_only'}
        operation = current_operation_for_package(package_root)
        revision_context = operation.get('revision_context', {}) if isinstance(operation, dict) else {}
        overrides = operation.get('source_voice_overrides') if isinstance(operation, dict) else None
        if not isinstance(overrides, dict) and isinstance(revision_context, dict):
            overrides = revision_context.get('source_voice_overrides', {})
        override = overrides.get(slot, {}) if isinstance(overrides, dict) else {}
        authorized_ids = [str(value) for value in override.get('source_event_ids', [])] if isinstance(override, dict) else []
        explicit_ids = set(authorized_ids) if isinstance(override, dict) and override.get('mode') == 'replace_unintelligible_original_with_tts' and str(override.get('user_quote', '')).strip() and str(override.get('source', '')).strip() else set()
        restated_ids = set(restated_source_ids)
        if not restated_ids <= automatic_ids | explicit_ids:
            raise StageContractError(f'{slot}REDACTED_2242')
        if restated_ids == explicit_ids and (not restated_ids.intersection(automatic_ids)):
            delivery_story['source_voice_override'] = {'mode': 'replace_unintelligible_original_with_tts', 'user_quote': str(override['user_quote']), 'source': str(override['source']), 'source_event_ids': list(dict.fromkeys(restated_source_ids))}
        else:
            delivery_story['source_voice_override'] = {'mode': 'confirmed_original_meaning_tts_restatement', 'policy_ref': 'adaptive_three_route.normal_editing_operations', 'source_event_ids': list(dict.fromkeys(restated_source_ids)), **({'explicit_authorization': {'user_quote': str(override['user_quote']), 'source': str(override['source']), 'source_event_ids': [value for value in dict.fromkeys(restated_source_ids) if value in explicit_ids]}} if explicit_ids.intersection(restated_ids) else {})}
    story = {'schema_version': 8, 'story_id': f'REDACTED_2243{slot}', 'package_name': package_name, 'brand': package_name, 'category': compile_task_category(conversion_mode), 'conversion_mode': conversion_mode, 'duration_requirement': copy.deepcopy(duration_requirement), 'material_source': 'REDACTED_2244', 'writing_context': {}, 'delivery_story': delivery_story}
    if authored.get('minimum_non_cta_original_events') is not None:
        story['minimum_non_cta_original_events'] = int(authored['minimum_non_cta_original_events'])
    if authored.get('packaging_owner') == 'execution':
        story['packaging_owner'] = 'execution'
    authored_overlays = _normalize_authored_overlays(list(authored.get('overlays') or []), [row for row in authored.get('voice_sequence', []) if isinstance(row, dict)])
    return (story, resolved_nodes, {'beats': layout_beats, 'overlays': _remap_overlay_caption_indices(authored_overlays, caption_index_maps)})

def _reuse_matching_saved_copy_layout(package_root: Path, slot: str, resolved_nodes: list[creative_authoring.ResolvedVoiceNode], fallback_layout: dict[str, Any], *, protected_names=()) -> dict[str, Any]:
    copy_path = package_root / 'REDACTED_1325' / f'{slot}_copy.json'
    if not copy_path.is_file():
        return fallback_layout
    try:
        saved = read_json(copy_path)
    except (OSError, UnicodeError, ValueError, StageContractError):
        return fallback_layout
    expected_texts = [str(node.get('final_text', '')) for node in resolved_nodes]
    saved_beats = saved.get('beats')
    if str(saved.get('script', '')) != ''.join(expected_texts) or not isinstance(saved_beats, list) or len(saved_beats) != len(expected_texts) or any((not isinstance(beat, dict) or str(beat.get('event_id', '')) != f'{slot}-{index + 1:02d}' or str(beat.get('text', '')) != expected_texts[index] or (not isinstance(beat.get('caption_units'), list)) for index, beat in enumerate(saved_beats))) or (not isinstance(saved.get('overlays'), list)):
        return fallback_layout
    if caption_layout_issues({'beats': [{'event_id': beat['event_id'], 'caption_units': beat['caption_units']} for beat in saved_beats]}, names=protected_names):
        return fallback_layout
    return {'beats': [{'event_id': str(beat['event_id']), 'caption_units': copy.deepcopy(beat['caption_units'])} for beat in saved_beats], 'overlays': copy.deepcopy(saved['overlays'])}

def _reuse_existing_delivery_documents(package_root: Path, package_name: str, slots: list[str], *, creative_input: dict[str, Any], materials: dict[str, Any]) -> dict[str, Any] | None:
    if not slots:
        return None
    try:
        source_story = assert_current_stage(package_root, 'source_story')
    except (StageContractError, StoryModelError, MaterialSourceError):
        return None
    source_events = {str(row.get('source_event_id', '')): row for row in source_story.get('events', []) if isinstance(row, dict) and str(row.get('source_event_id', ''))}
    source_candidates = {str(row.get('story_id', '')): row for row in source_story.get('stories', []) if isinstance(row, dict) and str(row.get('story_id', ''))}
    operation = current_operation_for_package(package_root)
    revision_context = operation.get('revision_context', {}) if isinstance(operation, dict) else {}
    source_voice_overrides = operation.get('source_voice_overrides') if isinstance(operation, dict) else None
    if not isinstance(source_voice_overrides, dict) and isinstance(revision_context, dict):
        source_voice_overrides = revision_context.get('source_voice_overrides', {})
    if not isinstance(source_voice_overrides, dict):
        source_voice_overrides = {}
    story_documents: dict[str, dict[str, Any]] = {}
    saved_copies: dict[str, dict[str, Any]] = {}
    for slot in slots:
        story_path = package_root / 'REDACTED_1297' / f'{slot}_story.json'
        copy_path = package_root / 'REDACTED_1325' / f'{slot}_copy.json'
        if not story_path.is_file() or not copy_path.is_file():
            return None
        story = read_json(story_path)
        saved_copy = read_json(copy_path)
        if story.get('workflow_rejection') or saved_copy.get('workflow_rejection'):
            return None
        override = source_voice_overrides.get(slot, {})
        if isinstance(override, dict) and override.get('mode') == 'replace_unintelligible_original_with_tts' and str(override.get('user_quote', '')).strip() and str(override.get('source', '')).strip():
            replaced_event_ids = {str(value) for value in override.get('source_event_ids', []) if str(value).strip()}
            still_original = {str(node.get('source_event_id', '')) for node in saved_copy.get('resolved_voice_sequence', []) if isinstance(node, dict) and node.get('voice_mode') == 'original'}
            if replaced_event_ids & still_original:
                return None
        receipt = saved_copy.get('REDACTED_1427')
        if not isinstance(receipt, dict) or receipt.get('current_requirement') != creative_input.get('current_requirement'):
            return None
        if receipt.get('dialogue_event_count') != len(creative_input.get('dialogue_events', [])) or receipt.get('reference_sample_count') != len(creative_input.get('zigou_samples', [])):
            return None
        saved_reference_ids = receipt.get('reference_sample_ids')
        current_reference_ids = [str(sample.get('sample_id', '')) for sample in creative_input.get('zigou_samples', []) if isinstance(sample, dict)]
        if saved_reference_ids is not None and saved_reference_ids != current_reference_ids:
            return None
        delivery_story = story.get('delivery_story')
        if not isinstance(delivery_story, dict):
            return None
        candidate_id = str(delivery_story.get('source_story_id', '')).strip()
        candidate = source_candidates.get(candidate_id)
        if not isinstance(candidate, dict):
            return None
        candidate_event_ids = {str(value) for value in candidate.get('ordered_event_ids', [])}
        for beat in delivery_story.get('beats', []):
            if not isinstance(beat, dict) or not beat.get('source_event_id'):
                continue
            event_id = str(beat.get('source_event_id', ''))
            if event_id not in candidate_event_ids or event_id not in source_events:
                return None
        story.pop('REDACTED_1349', None)
        story_documents[slot] = story
        saved_copies[slot] = saved_copy
    stories = _compile_story_documents(package_root, slots, story_documents, materials, source_story_override=source_story, creative_input=creative_input)
    prepared_requests: dict[str, dict[str, Any]] = {}
    prepared_documents: dict[str, dict[str, Any]] = {}
    for slot in slots:
        saved_copy = saved_copies[slot]
        resolved_sequence = saved_copy.get('resolved_voice_sequence')
        saved_beats = saved_copy.get('beats')
        if not isinstance(resolved_sequence, list) or not isinstance(saved_beats, list):
            return None
        request = model_authoring.request_from_story(stories[slot], model_authoring.primary_reference(stories[slot], load_zigou_corpus), creative_input=creative_input)
        request['user_instruction'] = str(creative_input.get('current_requirement', {}).get('text', ''))
        layout = {'beats': [{'event_id': str(beat.get('event_id', '')), 'caption_units': copy.deepcopy(beat.get('caption_units', []))} for beat in saved_beats if isinstance(beat, dict)], 'overlays': copy.deepcopy(saved_copy.get('overlays', []))}
        prepared_request = creative_authoring.apply_resolved_voice_sequence_to_request(request, resolved_sequence)
        document = model_authoring.compile_copy(prepared_request, str(saved_copy.get('script', '')), layout, resolved_voice_sequence=resolved_sequence)
        document['REDACTED_1427'] = {'contract_version': creative_authoring.CREATIVE_CONTRACT_VERSION, 'current_requirement': creative_input['current_requirement'], 'dialogue_event_count': len(creative_input['dialogue_events']), 'reference_sample_count': len(creative_input['zigou_samples']), 'reference_sample_ids': [str(sample.get('sample_id', '')) for sample in creative_input['zigou_samples']]}
        prepared_requests[slot] = prepared_request
        prepared_documents[slot] = document
    stories, direction_bundle = _bind_compiled_stories_for_publish(package_root, package_name, slots, stories)
    direction_bundle['output_scope'] = {'requested_slots': list(slots), 'understanding_scope': 'reused_current_delivery_content'}
    direction_draft = _write_runtime_json(package_root, 'direction-draft.json', direction_bundle)
    commit = _publish_compiled_stories(package_root, slots, stories)
    copy_bundle = stage_bundle_template(phase='copy', package_root=package_root, package_name=package_name, slots=slots, artifacts=prepared_documents)
    copy_bundle['output_scope'] = copy.deepcopy(direction_bundle['output_scope'])
    copy_bundle['authoring_inputs'] = prepared_requests
    copy_bundle['creative_input'] = creative_input
    copy_draft = _write_runtime_json(package_root, 'copy-draft.json', copy_bundle)
    rebind_record = _write_runtime_json(package_root, 'REDACTED_2245' + '-'.join(slots) + 'REDACTED_454', {'contract_version': creative_authoring.CREATIVE_CONTRACT_VERSION, 'creative_input': creative_input, 'compiled_source_story': str(package_root / 'REDACTED_1297' / 'source_story.json'), 'compiled_slots': slots, 'REDACTED_1266': 'REDACTED_2246'})
    return {'ok': True, 'phase': PHASE, 'slots': slots, 'draft': str(direction_draft), 'commit': commit, 'source_story_commit': {'ok': True, 'phase': 'source_story', 'output': str(package_root / 'REDACTED_1297' / 'source_story.json'), 'reused': True}, 'creative_input': str(rebind_record), 'prepared_copy_bundle': str(copy_draft), 'model_call_count': 0, 'REDACTED_1266': 'REDACTED_2246'}

def _returned_creative_result(package_root: Path, direction_binding: dict[str, Any], requested_slots: list[str]) -> tuple[dict[str, Any], dict[str, Any], Path] | None:
    task_id = str(direction_binding['direction_task_id'])
    bound_path = str(direction_binding.get('direction_result_path', '')).strip()
    ambiguous_paths = direction_binding.get('direction_result_candidates')
    if not bound_path and isinstance(ambiguous_paths, list) and ambiguous_paths:
        compatible: list[tuple[tuple[int, int], dict[str, Any], Path]] = []
        seen_payloads: list[dict[str, Any]] = []
        requested = normalize_slots(requested_slots)
        for value in ambiguous_paths:
            candidate_path = Path(str(value)).expanduser().resolve()
            if not candidate_path.is_file():
                continue
            candidate = read_json(candidate_path)
            request = candidate.get('request')
            result = candidate.get('result')
            if candidate.get('schema_version') != 1 or not isinstance(request, dict) or (not isinstance(result, dict)):
                continue
            payload = {'request': request, 'result': result}
            if any((payload == previous for previous in seen_payloads)):
                continue
            seen_payloads.append(payload)
            scope = request.get('output_scope')
            scope_slots = normalize_slots(scope.get('requested_slots', [])) if isinstance(scope, dict) else []
            if not set(requested) <= set(scope_slots):
                continue
            score = (0 if scope_slots == requested else 1, len(scope_slots))
            compatible.append((score, candidate, candidate_path))
        if compatible:
            best_score = min((row[0] for row in compatible))
            best = [row for row in compatible if row[0] == best_score]
            if len(best) != 1:
                raise StageContractError('REDACTED_2247' + ','.join((str(row[2]) for row in best)))
            bound_path = str(best[0][2])
        else:
            raise StageContractError('REDACTED_2248' + ','.join((str(value) for value in ambiguous_paths)))
    path = Path(bound_path).expanduser().resolve() if bound_path else package_root / 'REDACTED_1301' / f'REDACTED_2249{task_id}REDACTED_454'
    if not path.is_file():
        return None
    current = path.parent
    within_package = False
    while current != current.parent:
        try:
            if current.samefile(package_root):
                within_package = True
                break
        except OSError:
            pass
        current = current.parent
    if not within_package:
        raise StageContractError(f'REDACTED_2250{path}')
    saved = read_json(path)
    if saved.get('workflow_rejection') and (not registration_recompile_allowed(package_root, path)):
        raise StageContractError(f'REDACTED_2251{path}REDACTED_2252')
    saved_binding = saved.get('direction_task_binding')
    saved_task_id = str(saved_binding.get('direction_task_id', '')).strip() if isinstance(saved_binding, dict) else ''
    if saved_task_id and saved_task_id != task_id:
        raise StageContractError(f'REDACTED_2253{path}')
    if saved.get('result_source') == 'deterministic_complete_takes':
        request = saved.get('request', {})
        if saved.get('schema_version') != 1 or saved.get('result') != {} or request.get('writing_contract') != 'complete_original_only' or (request.get('output_scope', {}).get('requested_slots') != []):
            raise StageContractError('REDACTED_2254')
        return (request, {}, path)
    if saved.get('schema_version') == 2:
        if saved.get('result_source') != 'paired_direction_model_response':
            raise StageContractError(f'REDACTED_2255{path}REDACTED_2256')
        returned_call = _returned_call_record(package_root, direction_binding)
        if returned_call is None:
            raise StageContractError(f'REDACTED_2257{path}REDACTED_2258')
        return returned_call
    saved_request = saved.get('request')
    saved_result = saved.get('result')
    if saved.get('schema_version') != 1 or not isinstance(saved_request, dict):
        raise StageContractError(f'REDACTED_2259{path}REDACTED_2260')
    if not isinstance(saved_result, dict):
        raise StageContractError(f'REDACTED_2259{path}REDACTED_2261')
    returned_call = _returned_call_record(package_root, direction_binding)
    if returned_call is None:
        raise StageContractError(f'REDACTED_2262{path}REDACTED_2263')
    original_request, original_result, response_path = returned_call
    changed = [key for key, cached, original in (('request', saved_request, original_request), ('result', saved_result, original_result)) if cached != original]
    if changed:
        raise StageContractError(f'REDACTED_2264{changed}REDACTED_2265{path}REDACTED_2266{response_path}REDACTED_2267')
    return (original_request, original_result, response_path)

def _existing_direction_call_records(package_root: Path) -> list[Path]:
    return sorted(package_root.joinpath('REDACTED_1301').glob('REDACTED_2268'), key=lambda path: path.name)

def _prompt_json_section(prompt: str, marker: str) -> Any:
    start = prompt.find(marker)
    if start < 0:
        raise StageContractError(f'REDACTED_2269{marker}')
    remainder = prompt[start + len(marker):].lstrip()
    try:
        value, _end = json.JSONDecoder().raw_decode(remainder)
    except json.JSONDecodeError as exc:
        raise StageContractError(f'REDACTED_2270{marker}') from exc
    return value

def _model_request_from_response_record(response_record: dict[str, Any], response_path: Path) -> dict[str, Any]:
    requests = response_record.get('requests')
    if not isinstance(requests, list) or not requests or (not isinstance(requests[0], dict)):
        raise StageContractError(f'REDACTED_2271{response_path}')
    prompt = str(requests[0].get('prompt', ''))
    if not prompt:
        raise StageContractError(f'REDACTED_2272{response_path}')
    if 'REDACTED_2273' in prompt:
        raise StageContractError(f'REDACTED_2274{response_path}')
    recovered = {'contract_version': 'REDACTED_2275', 'output_scope': _prompt_json_section(prompt, 'REDACTED_2276'), 'creative_input': _prompt_json_section(prompt, 'REDACTED_2277'), 'production_parameters': _prompt_json_section(prompt, 'REDACTED_2278'), 'professional_guidance': _prompt_json_section(prompt, 'REDACTED_2279'), 'revision_context': _prompt_json_section(prompt, 'REDACTED_2280'), 'prompt': prompt}
    if not isinstance(recovered['output_scope'], dict) or not isinstance(recovered['creative_input'], dict):
        raise StageContractError(f'REDACTED_2281{response_path}')
    return recovered

def _returned_call_record(package_root: Path, direction_binding: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], Path] | None:
    task_id = str(direction_binding['direction_task_id'])
    bound_request_path = str(direction_binding.get('direction_request_path', '')).strip()
    request_path = Path(bound_request_path).expanduser().resolve() if bound_request_path else package_root / 'REDACTED_1301' / f'REDACTED_2282{task_id}REDACTED_454'
    matches: list[tuple[dict[str, Any], Path]] = []
    bound_response_path = str(direction_binding.get('direction_response_path', '')).strip()
    ambiguous_responses = direction_binding.get('direction_response_candidates')
    if not bound_response_path and isinstance(ambiguous_responses, list) and ambiguous_responses:
        raise StageContractError('REDACTED_2283' + ','.join((str(value) for value in ambiguous_responses)))
    response_paths = [Path(bound_response_path).expanduser().resolve()] if bound_response_path else _existing_direction_call_records(package_root)
    launch_recorded = False
    for path in response_paths:
        if not path.is_file():
            if bound_response_path:
                raise StageContractError(f'REDACTED_2284{path}')
            continue
        saved = read_json(path)
        work = saved.get('work_identity')
        saved_task_id = str(work.get('direction_task_id', '')) if isinstance(work, dict) else ''
        if not bound_response_path and saved_task_id != task_id:
            continue
        if bound_response_path and saved_task_id and (saved_task_id != task_id):
            raise StageContractError(f'REDACTED_2285{path}')
        saved, call_status = model_authoring.recover_model_call(path)
        response_text = saved.get('response_text')
        if not isinstance(response_text, str) or not response_text.strip():
            if call_status.get('state') in {'ended_without_response', 'interrupted_without_response'}:
                continue
            launch_recorded = True
            raise StageContractError(f"REDACTED_2286{call_status['state']}REDACTED_2287{path}REDACTED_2288")
        launch_recorded = True
        try:
            parsed = model_authoring._parse_response_object(response_text)
        except Exception as exc:
            raise StageContractError(f'REDACTED_2289{path}REDACTED_2290{exc}') from exc
        if isinstance(work, dict) and work.get('kind') not in {None, 'continuous_creative_authoring'}:
            raise StageContractError(f'REDACTED_2291{path}REDACTED_2292')
        matches.append((parsed, path))
    if len(matches) > 1:
        raise StageContractError('REDACTED_2293' + ','.join((str(path) for _result, path in matches)))
    if not matches:
        if not request_path.is_file():
            return None
        if not launch_recorded:
            return None
        raise StageContractError(f'REDACTED_2294{request_path}REDACTED_2295')
    if request_path.is_file():
        request_record = read_json(request_path)
        if str(request_record.get('direction_task_id', '')) != task_id:
            raise StageContractError(f'REDACTED_2296{request_path}')
        original_request = request_record.get('request')
        if not isinstance(original_request, dict):
            raise StageContractError(f'REDACTED_2297{request_path}')
    else:
        parsed, response_path = matches[0]
        response_record = read_json(response_path)
        original_request = _model_request_from_response_record(response_record, response_path)
    parsed, response_path = matches[0]
    response_record = read_json(response_path)
    requests = response_record.get('requests')
    original_prompt = str(requests[0].get('prompt', '')) if isinstance(requests, list) and requests and isinstance(requests[0], dict) else ''
    if not original_prompt or original_prompt != str(original_request.get('prompt', '')):
        raise StageContractError(f'REDACTED_2298{request_path} <> {response_path}')
    if 'output_schema' in original_request and requests[0].get('schema') != original_request['output_schema']:
        raise StageContractError(f'REDACTED_2299{request_path} <> {response_path}')
    return (original_request, parsed, response_path)

def _consume_formal_direction(package_root: Path, package_name: str, requested_slots: list[str], direction_binding: dict[str, Any], *, operation: dict[str, Any] | None=None) -> dict[str, Any] | None:
    if not requested_slots:
        return None
    operation = operation or {}
    if operation.get('delivery_target') == 'script':
        try:
            from scripts.aheng_copy import script_delivery_evidence
        except ImportError:
            from aheng_copy import script_delivery_evidence
        try:
            script_delivery_evidence(package_root, requested_slots, operation)
        except (StageContractError, OSError, ValueError, KeyError):
            return None
    task_id = str(direction_binding['direction_task_id'])
    story_paths: dict[str, str] = {}
    copy_paths: dict[str, str] = {}
    completed_copy_slots: list[str] = []
    pending_copy_slots: list[str] = []
    expected_text = str(direction_binding.get('identity', {}).get('requirement_text', '')).strip()
    for slot in requested_slots:
        story_path = package_root / 'REDACTED_1297' / f'{slot}_story.json'
        copy_path = package_root / 'REDACTED_1325' / f'{slot}_copy.json'
        if not story_path.is_file():
            return None
        story = read_json(story_path)
        saved_copy = read_json(copy_path) if copy_path.is_file() else None
        recorded_task_id = str(story.get('direction_task_id', '')).strip()
        if recorded_task_id and recorded_task_id != task_id:
            return None
        if not recorded_task_id:
            receipt = saved_copy.get('REDACTED_1427') if isinstance(saved_copy, dict) else None
            saved_requirement = receipt.get('current_requirement') if isinstance(receipt, dict) else None
            saved_text = str(saved_requirement.get('text', '')).strip() if isinstance(saved_requirement, dict) else ''
            if not saved_text or saved_text != expected_text:
                return None
        if story.get('workflow_rejection') or (isinstance(saved_copy, dict) and saved_copy.get('workflow_rejection')):
            if not (isinstance(saved_copy, dict) and saved_copy.get('workflow_rejection')) and registration_recompile_allowed(package_root, story_path):
                return None
            if recorded_task_id:
                raise StageContractError(f'{slot}REDACTED_2300')
            return None
        try:
            assert_current_stage(package_root, 'source_story')
        except Exception:
            return None
        try:
            assert_current_stage(package_root, 'direction', slot)
        except Exception:
            return None
        story_paths[slot] = str(story_path)
        if not copy_path.is_file():
            pending_copy_slots.append(slot)
            continue
        try:
            assert_current_stage(package_root, 'copy', slot)
        except Exception:
            return None
        completed_copy_slots.append(slot)
        copy_paths[slot] = str(copy_path)
    copy_draft = package_root / 'REDACTED_1301' / 'copy-draft.json'
    if pending_copy_slots and (not copy_draft.is_file()):
        return None
    if pending_copy_slots:
        saved_draft = read_json(copy_draft)
        draft_slots = saved_draft.get('slots')
        if not isinstance(draft_slots, list) or normalize_slots(draft_slots) != pending_copy_slots:
            return None
        draft_binding = saved_draft.get('direction_task_binding')
        draft_task_id = str(draft_binding.get('direction_task_id', '')).strip() if isinstance(draft_binding, dict) else ''
        if draft_task_id and draft_task_id != task_id:
            return None
        if not draft_task_id:
            draft_input = saved_draft.get('creative_input')
            draft_requirement = draft_input.get('current_requirement') if isinstance(draft_input, dict) else None
            if not isinstance(draft_requirement, dict) or str(draft_requirement.get('text', '')).strip() != expected_text:
                return None
    return {'ok': True, 'phase': PHASE, 'slots': requested_slots, 'direction_task_id': task_id, 'formal_direction_reused': True, 'direct_consumption': 'published_direction_and_copy_to_next_stage' if not pending_copy_slots else 'published_direction_to_original_copy_draft', 'completed_stages': ['direction', 'copy'] if not pending_copy_slots else ['direction'], 'completed_copy_slots': completed_copy_slots, 'copy_commit_slots': pending_copy_slots, 'copy_complete': not pending_copy_slots, 'artifacts': {'direction': story_paths, 'copy': copy_paths}, 'prepared_copy_bundle': str(copy_draft) if pending_copy_slots else '', 'model_call_count': 0}

def _formal_direction_needs_fresh_task(package_root: Path, requested_slots: list[str], direction_binding: dict[str, Any]) -> bool:
    task_id = str(direction_binding.get('direction_task_id', '')).strip()
    if not task_id:
        return False
    configured_result = str(direction_binding.get('direction_result_path', '')).strip()
    result_path = Path(configured_result).expanduser().resolve() if configured_result else package_root / 'REDACTED_1301' / f'REDACTED_2249{task_id}REDACTED_454'
    if result_path.resolve().is_relative_to(package_root.resolve()) and result_path.is_file():
        saved_result = read_json(result_path)
        saved_binding = saved_result.get('direction_task_binding', {})
        saved_task_id = str(saved_binding.get('direction_task_id', '')).strip() if isinstance(saved_binding, dict) else ''
        if isinstance(saved_result.get('workflow_rejection'), dict) and (not saved_task_id or saved_task_id == task_id):
            return True
    for slot in requested_slots:
        story_path = package_root / 'REDACTED_1297' / f'{slot}_story.json'
        if not story_path.is_file():
            continue
        story = read_json(story_path)
        if str(story.get('direction_task_id', '')).strip() != task_id:
            continue
        if not isinstance(story.get('workflow_rejection'), dict):
            continue
        copy_path = package_root / 'REDACTED_1325' / f'{slot}_copy.json'
        saved_copy = read_json(copy_path) if copy_path.is_file() else None
        if not (isinstance(saved_copy, dict) and saved_copy.get('workflow_rejection')) and registration_recompile_allowed(package_root, story_path):
            continue
        return True
    return False

def _creative_business_projection(value: dict[str, Any]) -> dict[str, Any]:

    def dialogue_row(row: dict[str, Any]) -> dict[str, Any]:
        text = str(row.get('text', ''))
        leading = creative_authoring.leading_production_direction_prefix(text)
        if isinstance(leading, dict) and leading.get('disposition') == 'confirmed_exclude_from_original':
            text = text[int(leading['transcript_character_end']):].lstrip('REDACTED_1979')
        projected = {'source_event_id': copy.deepcopy(row.get('source_event_id')), 'text': text, 'text_status': copy.deepcopy(row.get('text_status')), 'event_order': copy.deepcopy(row.get('event_order')), 'complete_source_transcript_ref': copy.deepcopy(row.get('complete_source_transcript_ref'))}
        if text:
            projected.update({'speech_role': copy.deepcopy(row.get('speech_role')), 'speaker_line_id': copy.deepcopy(row.get('speaker_line_id')), 'speaker_gender': copy.deepcopy(row.get('speaker_gender')), 'availability': copy.deepcopy(row.get('availability')), 'question_event_id': copy.deepcopy(row.get('question_event_id')), 'answer_event_id': copy.deepcopy(row.get('answer_event_id'))})
        return projected
    return {'dialogue_events': [dialogue_row(row) for row in value.get('dialogue_events', []) if isinstance(row, dict)], 'zigou_samples': copy.deepcopy(value.get('zigou_samples', [])), 'current_requirement': copy.deepcopy(value.get('current_requirement')), **({'current_story_scripts': copy.deepcopy(value['current_story_scripts'])} if isinstance(value.get('current_story_scripts'), dict) else {})}

def _recordable_creative_model_request(request: dict[str, Any]) -> dict[str, Any]:
    recorded = copy.deepcopy(request)
    creative_input = recorded.get('creative_input')
    if isinstance(creative_input, dict):
        recorded['creative_input'] = _creative_business_projection(creative_input)
    return recorded

def _direction_request_record_identity(record: dict[str, Any]) -> dict[str, Any]:
    projected = copy.deepcopy(record)
    request = projected.get('request')
    metrics = request.get('prompt_metrics') if isinstance(request, dict) else None
    if isinstance(metrics, dict):
        for key in ('fact_preparation_model_call_count', 'dish_research_model_call_count', 'reference_routing_model_call_count'):
            metrics.pop(key, None)
    return projected

def _saved_direction_writing_contract_is_stale(request_record: dict[str, Any]) -> bool:
    request = request_record.get('request')
    previous_version = request.get('contract_version') if isinstance(request, dict) else None
    return isinstance(previous_version, int) and (not isinstance(previous_version, bool)) and (previous_version != creative_authoring.CREATIVE_CONTRACT_VERSION)

def _assert_saved_writing_sources_current(saved_request: dict[str, Any], current_request: dict[str, Any]) -> None:
    if saved_request.get('writing_contract') != 'article_v1':
        return

    def payload(request):
        try:
            value = json.loads(request['prompt'].split('\n', 1)[1])
            if not isinstance(value, dict) or not isinstance(value['dialogue_events'], str):
                raise ValueError('REDACTED_2301')
            if 'REDACTED_2302' in value and (not isinstance(value['REDACTED_2302'], dict)):
                raise ValueError('REDACTED_2303')
            return value
        except (KeyError, ValueError, IndexError, TypeError, AttributeError) as exc:
            raise StageContractError('REDACTED_2304') from exc
    before, after = (payload(saved_request), payload(current_request))
    changed = []
    if before['dialogue_events'] != after['dialogue_events']:
        changed.append('REDACTED_2305')
    slots = current_request['output_scope']['requested_slots']
    if 'REDACTED_2302' in before:
        old_rights = saved_request.get('production_contract', {}).get('allowed_original_event_ids_by_slot', {})
        new_rights = current_request.get('production_contract', {}).get('allowed_original_event_ids_by_slot', {})
        for slot in slots:
            if before['REDACTED_2302'].get(slot) == after.get('REDACTED_2302', {}).get(slot):
                continue
            if slot in old_rights and slot in new_rights and (set(old_rights[slot]) <= set(new_rights[slot])):
                continue
            changed.append('REDACTED_2306')
            break
    if any((before.get('REDACTED_2307', {}).get(slot, []) != after.get('REDACTED_2307', {}).get(slot, []) for slot in slots)):
        changed.append('REDACTED_2308')
    if changed:
        raise StageContractError('REDACTED_2309' + 'REDACTED_191'.join(changed) + 'REDACTED_2310')

def _direction_material_identity(package_root: Path) -> dict[str, Any]:
    path = (package_root / 'REDACTED_1297' / 'materials.json').resolve()
    stat = path.stat()
    return {'path': str(path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}

def _direction_result_marker(direction_binding: dict[str, Any]) -> dict[str, Any]:
    return {'schema_version': 2, 'direction_task_binding': copy.deepcopy(direction_binding), 'result_source': 'paired_direction_model_response'}

def _confirmed_local_script_articles(package_root: Path, operation: dict[str, Any], slots: list[str]) -> tuple[dict[str, str], dict[str, Any]] | None:
    root = package_root.resolve()
    for evidence in reversed(operation.get('user_instruction_evidence', [])):
        if not isinstance(evidence, dict):
            continue
        proposal = evidence.get('confirmed_proposal')
        if not isinstance(proposal, dict):
            continue
        if len(slots) == 1:
            try:
                source = Path(str(evidence['session_path']))
                line_number = int(proposal['line_number'])
                with source.open('r', encoding='utf-8') as handle:
                    raw = next((line for number, line in enumerate(handle, 1) if number == line_number))
                if hashlib.sha256(raw.rstrip('\r\n').encode('utf-8')).hexdigest() != proposal.get('REDACTED_2311'):
                    raise ValueError('REDACTED_2312')
                record = json.loads(raw)
                payload = record['payload']
                if payload.get('id') != proposal.get('assistant_message_id'):
                    raise ValueError('REDACTED_2313')
                message = '\n'.join((item.get('text', '') for item in payload.get('content', []) if item.get('type') == 'output_text'))
                compact = lambda value: ''.join((ch for ch in value if ch.isalnum()))
                expected = compact(''.join((str(q) for q in proposal.get('quotes', []))))
                for block in re.findall('REDACTED_2314', message):
                    article = '\n'.join((re.sub('REDACTED_2315', '', line) for line in block.splitlines())).strip().replace('**', '')
                    if expected and len(re.findall('REDACTED_2316', article)) >= 2 and (compact(article) == expected):
                        return ({slots[0]: article}, {'path': str(source), 'assistant_message_id': proposal.get('assistant_message_id'), 'reference_sample_ids_by_slot': {}, 'source_kind': 'confirmed_conversation_article'})
            except (OSError, KeyError, ValueError, StopIteration, json.JSONDecodeError):
                pass
        confirmed_at = datetime.fromisoformat(str(evidence.get('timestamp', '')).replace('Z', 'REDACTED_1663')).astimezone(timezone.utc)
        for quote in proposal.get('quotes', []):
            match = re.search('REDACTED_2317', str(quote))
            if not match:
                continue
            path = Path(match.group('path')).resolve()
            if not path.is_relative_to(root) or not path.is_file():
                raise StageContractError('REDACTED_2318')
            stat = path.stat()
            modified_at = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
            if modified_at > confirmed_at:
                raise StageContractError('REDACTED_2319')
            text = path.read_text(encoding='utf-8-sig')
            articles: dict[str, str] = {}
            reference_ids: dict[str, str] = {}
            for section in re.finditer('REDACTED_2320', text):
                slot = section.group('slot')
                if slot not in slots:
                    continue
                reference_match = re.search('REDACTED_2321', section.group('body'))
                if reference_match:
                    reference_ids[slot] = reference_match.group('sample_id')
                paragraphs = [value.strip() for value in re.split('REDACTED_2322', section.group('body')) if value.strip() and (not value.strip().startswith('REDACTED_2323')) and (not value.strip().startswith('REDACTED_2324'))]
                if len(paragraphs) != 1:
                    raise StageContractError(f'{slot}REDACTED_2325')
                articles[slot] = paragraphs[0]
            missing = [slot for slot in slots if not articles.get(slot)]
            if missing:
                raise StageContractError(f'REDACTED_2326{missing}')
            return (articles, {'path': str(path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'confirmed_at': confirmed_at.isoformat(), 'assistant_message_id': proposal.get('assistant_message_id'), 'reference_sample_ids_by_slot': reference_ids})
    return None

def author_stories(package_root: Path, package_name: str, slots: list[str], *, model: str | None=None, timeout_seconds: int=900, instruction: str='') -> dict[str, Any]:
    requested_slots = normalize_slots(slots) if slots else []
    operation = current_operation_for_package(package_root)
    recovery = operation.get('REDACTED_1389', {})
    retained_projections: dict[str, dict[str, Any]] = {}
    if isinstance(recovery, dict) and recovery.get('kind') == 'retained_copy_direction':
        if not requested_slots:
            requested_slots = normalize_slots(operation.get('scope_slots', []))
        recovery_slots = recovery.get('scope_slots', [])

        def retained_copy_is_current(slot: str) -> bool:
            identity = recovery.get('retained_copies', {}).get(slot)
            if not isinstance(identity, dict) or not identity.get('path'):
                return False
            path = Path(identity['path'])
            try:
                stat = path.stat()
                if stat.st_size != identity.get('bytes') or stat.st_mtime_ns != identity.get('modified_ns'):
                    return False
                return not bool(read_json(path).get('workflow_rejection'))
            except (OSError, StageContractError):
                return False
        retained_slots = [slot for slot in requested_slots if slot in recovery_slots and retained_copy_is_current(slot)]
        current_slots = [slot for slot in requested_slots if slot not in retained_slots]
        if retained_slots and current_slots:
            retained_result = author_stories(package_root, package_name, retained_slots, model=model, timeout_seconds=timeout_seconds, instruction=instruction)
            current_result = author_stories(package_root, package_name, current_slots, model=model, timeout_seconds=timeout_seconds, instruction=instruction)
            return {**current_result, 'slots': requested_slots, 'retained_slots': retained_slots, 'retained_direction': retained_result, 'model_call_count': retained_result.get('model_call_count', 0) + current_result.get('model_call_count', 0)}
        if retained_slots:
            if recovery.get('restored_operation_id') != operation.get('operation_id') or not set(recovery_slots) <= set(operation.get('scope_slots', [])):
                raise StageContractError('REDACTED_2327')
            identities = [*recovery.get('evidence_files', []), *(recovery['retained_copies'][slot] for slot in retained_slots)]
            for identity in identities:
                path = Path(identity['path'])
                stat = path.stat()
                if stat.st_size != identity['bytes'] or stat.st_mtime_ns != identity['modified_ns']:
                    raise StageContractError(f'REDACTED_2328{path}')
            for slot in retained_slots:
                retained = read_json(Path(recovery['retained_copies'][slot]['path']))
                projections = [row.get('projection') for row in retained['REDACTED_1349']['inputs'] if row.get('consumes') == 'direction']
                if retained.get('workflow_rejection') or len(projections) != 1 or (not isinstance(projections[0], dict)) or (projections[0].get('direction_task_id') != recovery.get('direction_task_id')) or (projections[0].get('delivery_story', {}).get('slot') != slot):
                    raise StageContractError(f'{slot}REDACTED_2329')
                retained_projections[slot] = projections[0]
    direction_binding = direction_task_binding_for_package(package_root, slot=requested_slots[0] if requested_slots else None)
    if operation.get('delivery_target') == 'script':
        try:
            from scripts.tts_writing_facts import direction_facts_need_refresh
        except ImportError:
            from tts_writing_facts import direction_facts_need_refresh
        if direction_facts_need_refresh(package_root, direction_binding['direction_task_id']):
            renew_stale_direction_task_binding(package_root, expected_task_id=direction_binding['direction_task_id'], scope_slots=direction_binding['scope_slots'], changed_business_inputs=['store_facts'])
            direction_binding = direction_task_binding_for_package(package_root, slot=requested_slots[0] if requested_slots else None)
    if _formal_direction_needs_fresh_task(package_root, requested_slots, direction_binding):
        operation = current_operation_for_package(package_root)
        if not operation.get('REDACTED_1389'):
            registered_slots = direction_binding.get('scope_slots')
            restart_slots = normalize_slots(registered_slots) if isinstance(registered_slots, list) and registered_slots else requested_slots
            renew_rejected_direction_task_binding(package_root, expected_task_id=str(direction_binding['direction_task_id']), scope_slots=restart_slots)
            if current_operation_for_package(package_root).get('REDACTED_1389', {}).get('kind') == 'retained_copy_direction':
                return author_stories(package_root, package_name, requested_slots, model=model, timeout_seconds=timeout_seconds, instruction=instruction)
            direction_binding = direction_task_binding_for_package(package_root, slot=requested_slots[0] if requested_slots else None)
    task_id = str(direction_binding['direction_task_id'])
    scoped_model_result_path = package_root / 'REDACTED_1301' / f'REDACTED_2249{task_id}REDACTED_454'
    request_record_path = package_root / 'REDACTED_1301' / f'REDACTED_2282{task_id}REDACTED_454'
    direct = _consume_formal_direction(package_root, package_name, requested_slots, direction_binding, operation=operation)
    if direct is not None:
        return direct
    saved_return = _returned_creative_result(package_root, direction_binding, requested_slots)
    raw_result: dict[str, Any] | None = None
    model_request: dict[str, Any] | None = None
    creative_input: dict[str, Any] | None = None
    output_scope: dict[str, Any] | None = None
    materials: dict[str, Any] | None = None
    compiled_from_path: Path | None = None
    launched_new_call = False
    if saved_return is not None:
        model_request, raw_result, compiled_from_path = saved_return
    else:
        returned_call = _returned_call_record(package_root, direction_binding)
        if returned_call is not None:
            model_request, raw_result, compiled_from_path = returned_call
            _write_runtime_json(package_root, scoped_model_result_path.name, _direction_result_marker(direction_binding))
    if raw_result is None and request_record_path.is_file():
        saved_request_record = read_json(request_record_path)
        saved_model_request = saved_request_record.get('request', {})
        saved_creative_input = saved_model_request.get('creative_input') if isinstance(saved_model_request, dict) else None
        if isinstance(saved_creative_input, dict):
            validate_materials(package_root)
            current_materials = read_json(package_root / 'REDACTED_1297' / 'materials.json')
            current_creative_input = creative_authoring.build_creative_input(package_root, instruction='', validated_materials=current_materials, reference_sample_ids=[str(sample['sample_id']) for sample in saved_creative_input.get('zigou_samples', []) if isinstance(sample, dict) and sample.get('sample_id')])
            saved_business = _creative_business_projection(saved_creative_input)
            current_business = _creative_business_projection(current_creative_input)
            if saved_business != current_business:
                changed_parts = [key for key in ('dialogue_events', 'zigou_samples', 'current_requirement', 'current_story_scripts') if saved_business.get(key) != current_business.get(key)]
                registered_slots = direction_binding.get('scope_slots')
                restart_slots = normalize_slots(registered_slots) if isinstance(registered_slots, list) and registered_slots else requested_slots
                renew_stale_direction_task_binding(package_root, expected_task_id=task_id, scope_slots=restart_slots, changed_business_inputs=changed_parts)
                return author_stories(package_root, package_name, requested_slots, model=model, timeout_seconds=timeout_seconds, instruction=instruction)
        if _saved_direction_writing_contract_is_stale(saved_request_record):
            registered_slots = direction_binding.get('scope_slots')
            restart_slots = normalize_slots(registered_slots) if isinstance(registered_slots, list) and registered_slots else requested_slots
            renew_stale_direction_task_binding(package_root, expected_task_id=task_id, scope_slots=restart_slots, changed_business_inputs=['writing_contract'])
            return author_stories(package_root, package_name, requested_slots, model=model, timeout_seconds=timeout_seconds, instruction=instruction)
    if model_request is not None:
        saved_creative_input = model_request.get('creative_input')
        saved_output_scope = model_request.get('output_scope')
        if not isinstance(saved_creative_input, dict) or not isinstance(saved_output_scope, dict):
            raise StageContractError(f'REDACTED_2330{compiled_from_path or scoped_model_result_path}REDACTED_2256')
        creative_input = copy.deepcopy(saved_creative_input)
        output_scope = copy.deepcopy(saved_output_scope)
        confirmed_local = _confirmed_local_script_articles(package_root, operation, list(output_scope.get('requested_slots', [])))
        if confirmed_local is not None:
            validate_materials(package_root)
            materials = read_json(package_root / 'REDACTED_1297' / 'materials.json')
            reference_ids = confirmed_local[1].get('reference_sample_ids_by_slot', {})
            if not reference_ids:
                reference_ids = model_request.get('source_bindings', {}).get('reference_sample_ids_by_slot', {})
            creative_input = creative_authoring.build_creative_input(package_root, instruction='', validated_materials=materials, reference_sample_ids=list(dict.fromkeys(reference_ids.values())))
            model_request = copy.deepcopy(model_request)
            model_request['creative_input'] = copy.deepcopy(creative_input)
            model_request.setdefault('source_bindings', {})['reference_sample_ids_by_slot'] = copy.deepcopy(reference_ids)
            raw_result = confirmed_local[0]
            compiled_from_path = Path(confirmed_local[1]['path'])
            launched_new_call = True
    if raw_result is None:
        if current_operation_for_package(package_root).get('REDACTED_1389'):
            raise StageContractError('REDACTED_2331')
        validate_materials(package_root)
        materials = read_json(package_root / 'REDACTED_1297' / 'materials.json')
        creative_input = creative_authoring.build_creative_input(package_root, instruction='', validated_materials=materials)
        task_slots = _active_direction_task_slots(operation, direction_binding, requested_slots)
        complete_output_scope = _creative_output_scope(package_root, task_slots, creative_input=creative_input, validated_materials=materials)
        output_scope = _standard_writing_scope(complete_output_scope)
        try:
            from scripts.tts_writing_facts import needs_fact_preparation
        except ImportError:
            from tts_writing_facts import needs_fact_preparation
        response_record_path = package_root / 'REDACTED_1301' / f'REDACTED_2332{task_id}REDACTED_454'
        fact_only_scope = bool(task_slots) and set(task_slots) <= {str(value) for value in output_scope.get('automatic_tts_only_slots', [])}
        fact_runner = model_authoring.CodexRunner(model=model, timeout_seconds=timeout_seconds) if (output_scope.get('requested_voice_route') == 'tts_only' or fact_only_scope) and needs_fact_preparation(response_record_path, {'kind': 'continuous_creative_authoring', 'direction_task_id': task_id}) else None
        registered_fact_quotes = current_requirement_for_package(package_root).get('creative_facts_quotes', [])
        research_runner = model_authoring.CodexRunner(model=model, timeout_seconds=timeout_seconds, allow_web_search=True) if output_scope.get('requested_voice_route') != 'original_only' else None
        reference_router_model = model_authoring.CodexRunner(model=model, timeout_seconds=timeout_seconds)

        def reference_runner(prompt, schema):
            return reference_router_model(prompt, schema, response_record_path=package_root / 'REDACTED_1301' / f'REDACTED_2333{task_id}REDACTED_454', work_identity={'kind': 'writer_reference_routing', 'direction_task_id': task_id})
        model_request = creative_authoring.build_creative_model_request(creative_input, output_scope, package_root=package_root, validated_materials=materials, fact_runner=fact_runner, research_runner=research_runner, reference_runner=reference_runner)
        creative_input = copy.deepcopy(model_request['creative_input'])
        output_scope = copy.deepcopy(model_request['output_scope'])
        recorded_request = _recordable_creative_model_request(model_request)
        confirmed_local = _confirmed_local_script_articles(package_root, current_operation_for_package(package_root), list(output_scope.get('requested_slots', [])))
        request_record = {'schema_version': 1, 'direction_task_id': task_id, 'direction_task_binding': copy.deepcopy(direction_binding), 'operation_id': current_operation_for_package(package_root).get('operation_id'), 'material_input_identity': _direction_material_identity(package_root), 'request': recorded_request, **({'confirmed_local_script': confirmed_local[1]} if confirmed_local is not None else {})}
        if request_record_path.is_file():
            if _direction_request_record_identity(read_json(request_record_path)) != _direction_request_record_identity(request_record):
                raise StageContractError(f'REDACTED_2334{request_record_path}')
        else:
            _write_runtime_json(package_root, request_record_path.name, request_record)
        launched_new_call = True
        if model_request.get('writing_contract') == 'complete_original_only':
            raw_result = {}
        elif confirmed_local is not None:
            raw_result = confirmed_local[0]
        else:
            runner = model_authoring.CodexRunner(model=model, timeout_seconds=timeout_seconds)
            raw_result = runner(str(model_request['prompt']), model_request['output_schema'], writing_boundary=model_request.writing_boundary, response_record_path=response_record_path, work_identity={'kind': 'continuous_creative_authoring', 'direction_task_id': task_id})
        _write_runtime_json(package_root, scoped_model_result_path.name, {'schema_version': 1, 'result_source': 'deterministic_complete_takes', 'direction_task_binding': copy.deepcopy(direction_binding), 'request': recorded_request, 'result': {}} if model_request.get('writing_contract') == 'complete_original_only' else _direction_result_marker(direction_binding))
    if not isinstance(creative_input, dict) or not isinstance(output_scope, dict):
        raise StageContractError('REDACTED_2335')
    if materials is None:
        validate_materials(package_root)
        materials = read_json(package_root / 'REDACTED_1297' / 'materials.json')
    if not launched_new_call:
        current_creative_input = creative_authoring.build_creative_input(package_root, instruction='', validated_materials=materials, reference_sample_ids=[str(sample['sample_id']) for sample in creative_input.get('zigou_samples', []) if isinstance(sample, dict) and sample.get('sample_id')])
        saved_business = _creative_business_projection(creative_input)
        current_business = _creative_business_projection(current_creative_input)
        if saved_business != current_business:
            changed_parts = [key for key in ('dialogue_events', 'zigou_samples', 'current_requirement', 'current_story_scripts') if saved_business.get(key) != current_business.get(key)]
            if current_operation_for_package(package_root).get('REDACTED_1389'):
                raise StageContractError(f'REDACTED_2336{changed_parts}REDACTED_2337')
            registered_slots = direction_binding.get('scope_slots')
            restart_slots = normalize_slots(registered_slots) if isinstance(registered_slots, list) and registered_slots else requested_slots
            renew_stale_direction_task_binding(package_root, expected_task_id=task_id, scope_slots=restart_slots, changed_business_inputs=changed_parts)
            return author_stories(package_root, package_name, requested_slots, model=model, timeout_seconds=timeout_seconds, instruction=instruction)
        creative_input = current_creative_input
    current_requirement_text = str(creative_input.get('current_requirement', {}).get('text', '')).strip()
    existing_source_path = _source_story_path(package_root)
    try:
        compile_request = copy.deepcopy(model_request)
        compile_request['creative_input'] = creative_input
        if not launched_new_call and int(compile_request.get('contract_version', 0)) >= 97:
            comparison_slots = output_scope['requested_slots'] if compile_request.get('writing_contract') == 'article_v1' else requested_slots or output_scope['requested_slots']
            current_scope = _standard_writing_scope(_creative_output_scope(package_root, comparison_slots, creative_input=creative_input, validated_materials=materials))
            if not retained_projections and (current_scope != output_scope or compile_request.get('writing_contract') == 'article_v1'):
                current_bindings = creative_authoring.build_creative_model_request(creative_input, current_scope, package_root=package_root, validated_materials=materials)
                _assert_saved_writing_sources_current(compile_request, current_bindings)
            if not retained_projections and current_scope != output_scope:
                saved_rights = compile_request.get('production_contract', {}).get('allowed_original_event_ids_by_slot', {})
                current_rights = current_bindings['production_contract']['allowed_original_event_ids_by_slot']
                for slot in current_scope['requested_slots']:
                    if slot in saved_rights:
                        current_rights[slot] = [identity for identity in current_rights[slot] if identity in saved_rights[slot]]
                eligible_ids = set().union(*(set(values) for values in current_rights.values()))
                current_bindings['source_bindings']['dialogue_turns'] = [turn for turn in current_bindings['source_bindings']['dialogue_turns'] if turn['source_event_id'] in eligible_ids]
                for key in ('output_scope', 'production_contract', 'source_bindings'):
                    compile_request[key] = current_bindings[key]
                output_scope = copy.deepcopy(compile_request['output_scope'])
        compile_result = raw_result
        if not launched_new_call and int(compile_request.get('contract_version', 0)) >= 97:
            compile_result = {slot: raw_result[slot] for slot in output_scope['requested_slots'] if slot in raw_result}
        result_for_compile = creative_authoring.compile_writing_result(compile_result, compile_request)
        if retained_projections:
            output_scope = copy.deepcopy(output_scope)
            output_scope['requested_slots'] = list(retained_projections)
            result_for_compile['stories'] = [row for row in result_for_compile.get('stories', []) if str(row.get('story_key', '')).upper() in retained_projections]
        complete_output_scope = _creative_output_scope(package_root, requested_slots or current_operation_for_package(package_root).get('scope_slots', []), creative_input=creative_input, validated_materials=materials)
        compiled_automatic_tts_slots = {str(value) for value in compile_request.get('output_scope', {}).get('automatic_tts_only_slots', [])}
        if compiled_automatic_tts_slots:
            complete_output_scope['automatic_tts_only_slots'] = list(dict.fromkeys([*complete_output_scope.get('automatic_tts_only_slots', []), *(slot for slot in complete_output_scope.get('requested_slots', []) if slot in compiled_automatic_tts_slots)]))
        quick_bindings = complete_output_scope.get('quick_take_bindings', {})
        for quick_slot in complete_output_scope.get('quick_take_slots', []):
            if any((isinstance(row, dict) and str(row.get('story_key', '')).upper() == quick_slot for row in result_for_compile.get('stories', []))):
                raise StageContractError(f'{quick_slot}REDACTED_2338')
            result_for_compile.setdefault('stories', []).append(creative_authoring.deterministic_quick_take_story(quick_slot, quick_bindings[quick_slot], creative_input))
        if not retained_projections:
            output_scope = complete_output_scope
        creative_events = {str(row.get('source_event_id', '')): row for row in creative_input.get('dialogue_events', []) if isinstance(row, dict) and str(row.get('source_event_id', ''))}
        for returned_story in result_for_compile.get('stories', []):
            if not isinstance(returned_story, dict):
                continue
            for node in returned_story.get('voice_sequence', []) or []:
                if not isinstance(node, dict) or str(node.get('kind', '')) != 'original' or str(node.get('decision', '')).strip() or isinstance(node.get('selected_text_character_span'), dict):
                    continue
                event = creative_events.get(str(node.get('source_event_id', '')))
                caption_units = node.get('caption_units')
                if not isinstance(event, dict) or not isinstance(caption_units, list) or (not caption_units):
                    continue
                event_text = str(event.get('text', ''))
                pieces = [str(value) for value in caption_units]
                start = event_text.find(pieces[0])
                if start < 0:
                    continue
                cursor = start + len(pieces[0])
                rebuilt_units = [pieces[0]]
                deterministic = True
                for piece in pieces[1:]:
                    position = event_text.find(piece, cursor)
                    if position < 0 or event_text[cursor:position].strip():
                        deterministic = False
                        break
                    rebuilt_units.append(event_text[cursor:position] + piece)
                    cursor = position + len(piece)
                if not deterministic:
                    continue
                boundary_unit = next((unit for unit in event.get('dialogue_units', []) if isinstance(unit, dict) and int(unit.get('transcript_character_start', -1)) < cursor < int(unit.get('transcript_character_end', -1))), None)
                if isinstance(boundary_unit, dict):
                    boundary_end = int(boundary_unit.get('transcript_character_end', cursor))
                    suffix = event_text[cursor:boundary_end]
                    if suffix and (not re.search('REDACTED_2339', suffix, flags=re.UNICODE)):
                        rebuilt_units[-1] += suffix
                        cursor = boundary_end
                selected_text = event_text[start:cursor]
                if selected_text == event_text:
                    node['caption_units'] = rebuilt_units
                    position_basis = event.get('semantic_binding', {}).get('position_basis', {})
                    if isinstance(position_basis, dict) and position_basis.get('supports_keep_original') is True:
                        node['decision'] = 'keep_original'
                    else:
                        selected_units = [unit for unit in event.get('dialogue_units', []) if isinstance(unit, dict) and str(unit.get('unit_id', ''))]
                        if not selected_units:
                            continue
                        node['decision'] = 'trim_original'
                        node['selected_text_unit_ids'] = [str(unit['unit_id']) for unit in selected_units]
                    continue
                selected_units = [unit for unit in event.get('dialogue_units', []) if isinstance(unit, dict) and int(unit.get('transcript_character_start', -1)) >= start and (int(unit.get('transcript_character_end', -1)) <= cursor)]
                if ''.join((str(unit.get('text', '')) for unit in selected_units)) != selected_text:
                    continue
                node['decision'] = 'trim_original'
                node['caption_units'] = rebuilt_units
                node['selected_text_unit_ids'] = [str(unit.get('unit_id', '')) for unit in selected_units if str(unit.get('unit_id', ''))]
        validation_scope = copy.deepcopy(output_scope)
        blocker_text = str(result_for_compile.get('blocker') or '').strip()
        if blocker_text and requested_slots:
            seeds = [row for row in output_scope.get('story_seeds', []) if isinstance(row, dict)]
            seed_key_by_slot = {str(row.get('slot', '')).upper(): str(row.get('story_id', '')) for row in seeds}
            returned_by_key = {str(row.get('story_key', '')): row for row in result_for_compile.get('stories', []) if isinstance(row, dict)}
            requested_complete = all((isinstance(returned_by_key.get(seed_key_by_slot.get(slot, '')), dict) and isinstance(returned_by_key[seed_key_by_slot[slot]].get('voice_sequence'), list) and bool(returned_by_key[seed_key_by_slot[slot]]['voice_sequence']) for slot in requested_slots))
            if requested_complete:
                result_for_compile['blocker'] = None
                validation_scope['requested_slots'] = list(requested_slots)
                validation_scope['story_seeds'] = [row for row in seeds if str(row.get('slot', '')).upper() in requested_slots]
        for returned_story in result_for_compile.get('stories', []):
            if not isinstance(returned_story, dict):
                continue
            returned_sequence = returned_story.get('voice_sequence')
            returned_overlays = returned_story.get('overlays')
            if not isinstance(returned_sequence, list) or not isinstance(returned_overlays, list):
                continue
            if str(returned_story.get('conversion_mode', '')) == 'one_take_quick':
                continue
            returned_story['overlays'] = _normalize_authored_overlays(returned_overlays, [row for row in returned_sequence if isinstance(row, dict)])
        authored_stories = creative_authoring.validate_creative_result(result_for_compile, creative_input, validation_scope, package_root=package_root)
    except Exception as exc:
        raise _creative_failure(exc, function='validate_creative_result', result_path=compiled_from_path or scoped_model_result_path) from exc
    resolution_dialogue_events = copy.deepcopy(creative_input['dialogue_events'])
    source_registry_events = creative_authoring.compile_dialogue_registry(package_root, materials)
    source_story, story_id_by_key = creative_authoring.compile_source_story(source_registry_events, package_name, authored_stories, voice_policy_mode=str(materials.get('voice_policy', {}).get('mode', '')))
    for row in source_story.get('stories', []):
        slot = str(row.get('slot', ''))
        resolution = copy.deepcopy(output_scope.get('voice_resolution_by_slot', {}).get(slot))
        if resolution:
            try:
                from scripts import aheng_phase_common as voice_settings
            except ImportError:
                import aheng_phase_common as voice_settings
            resolution['voice_route'] = row.get('voice_route')
            if resolution['automatic_tts'] and resolution['voice_route'] != 'tts_only':
                raise StageContractError(f'{slot}REDACTED_2340')
            if resolution['voice_route'] != 'original_only':
                requested_tts_voice = str(resolution.get('requested_tts_voice', '') or operation.get('requested_tts_voice', '')).strip()
                if requested_tts_voice:
                    voice_settings.configure_tts_voice(requested_tts_voice)
                else:
                    voice_settings.configure_tts_voice_from_text(str(creative_input.get('current_requirement', {}).get('text', '')))
                resolution['replacement_voice'] = {'display_name': voice_settings.PODCAST_DISPLAY_NAME, 'resource_id': voice_settings.PODCAST_RESOURCE_ID}
            row['voice_resolution'] = resolution
        requirement = creative_input.get('current_requirement', {})
        if media_reuse_allowed(requirement, slot):
            row['media_reuse_permission'] = copy.deepcopy(requirement['media_reuse_permission'])
    if requested_slots and existing_source_path.is_file():
        try:
            existing_source = assert_current_stage(package_root, 'source_story')
        except (StageContractError, StoryModelError, MaterialSourceError):
            existing_source = None
        if isinstance(existing_source, dict):
            targeted_story_ids = {str(value) for value in story_id_by_key.values() if str(value)}
            untouched_rows = [copy.deepcopy(row) for row in existing_source.get('stories', []) if isinstance(row, dict) and str(row.get('story_id', '')) not in targeted_story_ids]
            new_rows = [copy.deepcopy(row) for row in source_story.get('stories', []) if isinstance(row, dict)]
            rows_by_id = {str(row.get('story_id', '')): row for row in [*untouched_rows, *new_rows] if str(row.get('story_id', ''))}
            planned_ids = [str(value) for value in existing_source.get('planned_output_story_ids', []) if str(value) and str(value) not in targeted_story_ids]
            planned_ids.extend((str(value) for value in source_story.get('planned_output_story_ids', []) if str(value) and str(value) not in planned_ids))
            source_story['stories'] = [rows_by_id[story_id] for story_id in planned_ids if story_id in rows_by_id]
            source_story['planned_output_story_ids'] = planned_ids
    source_story['workflow_inputs'] = stage_input_identities(package_root, 'source_story', consumer_document=source_story)
    source_requires_commit = True
    source_draft_name = 'source-story-draft.json'
    source_commit: dict[str, Any] | None = None
    if existing_source_path.is_file():
        try:
            existing_source = assert_current_stage(package_root, 'source_story')
            previous = copy.deepcopy(existing_source)
            current = copy.deepcopy(source_story)
            for document in (previous, current):
                document.pop('workflow_inputs', None)
                document.pop('REDACTED_1349', None)
                document.pop('workflow_rejection', None)
            if previous == current:
                source_story = existing_source
                source_requires_commit = False
                source_commit = {'ok': True, 'phase': 'source_story', 'output': str(existing_source_path), 'reused': True}
        except (StageContractError, StoryModelError, MaterialSourceError):
            pass
    slots = [str(value).upper() for value in output_scope.get('requested_slots', []) if str(value).strip()]
    authored_by_slot = {str(authored.get('story_key', '')).upper(): authored for authored in authored_stories if isinstance(authored, dict)}
    missing_targets = [slot for slot in slots if slot not in authored_by_slot]
    if missing_targets:
        raise StageContractError(f'REDACTED_2341{missing_targets}')
    selected_authored = [authored_by_slot[slot] for slot in slots]
    output_metadata = {'requested_slots': list(slots), 'understanding_scope': 'full_package_dialogue'}
    story_documents: dict[str, dict[str, Any]] = {}
    compiled_by_slot: dict[str, tuple[list[creative_authoring.ResolvedVoiceNode], dict[str, Any]]] = {}
    caption_context = caption_layout_context(names=[package_name], materials=materials)
    for slot, authored in zip(slots, selected_authored, strict=True):
        try:
            story, voice_edits, layout = _compile_creative_story(package_root, package_name, slot, authored, source_story, story_id_by_key[str(authored['story_key'])], current_requirement_text, resolution_dialogue_events, creative_input['current_requirement'].get('duration_requirement'), caption_context)
        except Exception as exc:
            raise _creative_failure(exc, function='_compile_creative_story', slot=slot, result_path=compiled_from_path or scoped_model_result_path) from exc
        if story.get('packaging_owner') != 'execution':
            layout = _reuse_matching_saved_copy_layout(package_root, slot, voice_edits, layout, protected_names=caption_context['names'])
        story_documents[slot] = story
        compiled_by_slot[slot] = (voice_edits, layout)
    stories = _compile_story_documents(package_root, slots, story_documents, materials, source_story_override=source_story, creative_input=creative_input)
    for slot in slots:
        stories[slot]['direction_task_id'] = task_id
        if compile_request.get('contract_version', 0) >= 97:
            stories[slot]['prose_original_binding_version'] = creative_authoring.PROSE_ORIGINAL_BINDING_VERSION
    for slot, projection in retained_projections.items():
        if stories.get(slot) != projection:
            raise StageContractError(f'{slot}REDACTED_2342')
    prepared_requests: dict[str, dict[str, Any]] = {}
    prepared_documents: dict[str, dict[str, Any]] = {}
    for slot, authored in zip(slots, selected_authored, strict=True):
        request = model_authoring.request_from_story(stories[slot], model_authoring.primary_reference(stories[slot], load_zigou_corpus), creative_input=creative_input)
        request['user_instruction'] = current_requirement_text
        resolved_sequence, layout = compiled_by_slot[slot]
        prepared_request = creative_authoring.apply_resolved_voice_sequence_to_request(request, resolved_sequence)
        document = model_authoring.compile_copy(prepared_request, ''.join((str(node.get('final_text', '')) for node in resolved_sequence)), layout, resolved_voice_sequence=resolved_sequence)
        document['REDACTED_1427'] = {'contract_version': creative_authoring.CREATIVE_CONTRACT_VERSION, 'current_requirement': creative_input['current_requirement'], 'dialogue_event_count': len(creative_input['dialogue_events']), 'reference_sample_count': len(creative_input['zigou_samples']), 'reference_sample_ids': [str(sample.get('sample_id', '')) for sample in creative_input['zigou_samples']]}
        document['caption_layout'] = copy.deepcopy(caption_context)
        prepared_requests[slot] = prepared_request
        prepared_documents[slot] = document
    if source_requires_commit:
        source_draft_path = _write_runtime_json(package_root, source_draft_name, source_story)
        source_commit = commit_source_story(package_root, package_name, source_draft_path, validated_source=source_story)
    stories, direction_bundle = _bind_compiled_stories_for_publish(package_root, package_name, slots, stories)
    direction_bundle['output_scope'] = copy.deepcopy(output_metadata)
    draft_path = _write_runtime_json(package_root, 'direction-draft.json', direction_bundle)
    commit = _publish_compiled_stories(package_root, slots, stories)
    copy_bundle = stage_bundle_template(phase='copy', package_root=package_root, package_name=package_name, slots=slots, artifacts=prepared_documents)
    copy_bundle['output_scope'] = copy.deepcopy(output_metadata)
    copy_bundle['authoring_inputs'] = prepared_requests
    copy_bundle['creative_input'] = creative_input
    copy_bundle['operation_id'] = current_operation_for_package(package_root).get('operation_id')
    copy_bundle['direction_task_id'] = task_id
    _write_runtime_json(package_root, 'copy-draft.json', copy_bundle)
    _write_runtime_json(package_root, 'creative-authoring-draft.json', {'contract_version': creative_authoring.CREATIVE_CONTRACT_VERSION, 'creative_input': creative_input, 'creative_result': raw_result, 'compiled_source_story': str(package_root / 'REDACTED_1297' / 'source_story.json'), 'compiled_slots': slots, 'output_scope': output_scope})
    return {'ok': True, 'phase': PHASE, 'slots': slots, 'direction_task_id': task_id, 'draft': str(draft_path), 'commit': commit, 'source_story_commit': source_commit, 'creative_input': str(package_root / 'REDACTED_1301' / 'creative-authoring-draft.json'), 'prepared_copy_bundle': str(package_root / 'REDACTED_1301' / 'copy-draft.json'), 'compiled_model_result': str(compiled_from_path or scoped_model_result_path), 'model_call_count': (len(output_scope.get('requested_slots', [])) if launched_new_call and len(output_scope.get('requested_slots', [])) > 1 and (output_scope.get('requested_voice_route') != 'tts_only') else 1 + int(model_request.get('prompt_metrics', {}).get('fact_preparation_model_call_count', 0)) + int(model_request.get('prompt_metrics', {}).get('dish_research_model_call_count', 0))) if launched_new_call and model_request.get('writing_contract') != 'complete_original_only' else 0}

def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='REDACTED_2343')
    parser.add_argument('command', choices=('REDACTED_2344', 'REDACTED_2345', 'REDACTED_2346', 'context', 'REDACTED_2347', 'author', 'validate'))
    parser.add_argument('REDACTED_1549', required=True)
    parser.add_argument('REDACTED_1550')
    parser.add_argument('REDACTED_1551', action='append', default=[])
    parser.add_argument('REDACTED_1552', help='REDACTED_2348')
    parser.add_argument('REDACTED_820', help='REDACTED_2349')
    parser.add_argument('REDACTED_1554')
    parser.add_argument('REDACTED_1555', type=int, default=900)
    parser.add_argument('REDACTED_2350', default='')
    return parser

def main(argv: list[str] | None=None) -> int:
    args = _parser().parse_args(argv)
    package_root, package_name = resolve_package(args.package_root, args.package_name)
    if args.command == 'REDACTED_2344':
        result = validate_materials(package_root)
    elif args.command == 'REDACTED_2345':
        if not args.input:
            raise StageContractError('REDACTED_2351')
        result = commit_materials(package_root, Path(args.input))
    elif args.command == 'REDACTED_2346':
        result = {'ok': True, 'phase': 'source_story', 'story': validate_source_story_artifact(package_root)}
    elif args.command == 'context':
        result = build_continuous_creative_context(package_root, package_name, resolve_dynamic_slots(package_root, args.slot), instruction=args.instruction)
    elif args.command == 'REDACTED_2347':
        slots = normalize_slots(args.slot) if args.slot else []
        result = build_continuous_creative_context(package_root, package_name, slots, instruction=args.instruction)
        if args.output:
            output = Path(args.output).expanduser().resolve()
            write_json_batch({output: result}, allowed_root=output.parent)
    elif args.command == 'author':
        slots = normalize_slots(args.slot) if args.slot else []
        result = author_stories(package_root, package_name, slots, model=args.model, timeout_seconds=args.timeout_seconds, instruction=args.instruction)
    elif args.command == 'validate':
        slots = resolve_dynamic_slots(package_root, args.slot)
        result = {'ok': True, 'phase': PHASE, 'slots': list(validate_stories(package_root, slots))}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (StageContractError, StoryModelError, MaterialSourceError, ValueError, OSError, KeyError) as exc:
        raise SystemExit(str(exc)) from exc
