from __future__ import annotations
import argparse
import asyncio
import copy as copy_module
from difflib import SequenceMatcher
import json
import hashlib
import math
import re
import subprocess
import time
from pathlib import Path
from typing import Any
try:
    from scripts.aheng_stage_contracts import StageContractError, assert_required_original_quotes, load_stage_bundle, assert_story_voice_spine, assert_current_stage, bind_stage_inputs, stage_input_identities, normalize_slots, read_json, resolve_dynamic_slots, resolve_package, stage_bundle_template, write_json_batch
    from scripts.commercial_copy import CAPTION_MAX_CHARS, CONVERSION_DURATION_SECONDS, bind_adapted_line, consumer_language_contract, duration_requirement_from_text, conversion_duration_bounds, lint_copy_set, caption_context_for_package, caption_layout_issues, load_zigou_corpus, validate_audio_candidates
    from scripts.aheng_program_model import DEFAULT_SPEECH_PLAYBACK_RATE, DEFAULT_TTS_PLAYBACK_RATE
    from scripts.aheng_smart_edit import _alignment_characters, original_onset_boundary_mode, release_local_timing_model
    from scripts.aheng_user_evidence import confirmed_requirement_from_evidence
    from scripts.content_package_gate import current_operation_for_package, creative_requirement_from_quotes
    from scripts import aheng_creative_authoring as creative_authoring
except ImportError:
    from aheng_stage_contracts import StageContractError, assert_required_original_quotes, load_stage_bundle, assert_story_voice_spine, assert_current_stage, bind_stage_inputs, stage_input_identities, normalize_slots, read_json, resolve_dynamic_slots, resolve_package, stage_bundle_template, write_json_batch
    from commercial_copy import CAPTION_MAX_CHARS, CONVERSION_DURATION_SECONDS, bind_adapted_line, consumer_language_contract, duration_requirement_from_text, conversion_duration_bounds, lint_copy_set, caption_context_for_package, caption_layout_issues, load_zigou_corpus, validate_audio_candidates
    from aheng_program_model import DEFAULT_SPEECH_PLAYBACK_RATE, DEFAULT_TTS_PLAYBACK_RATE
    from aheng_smart_edit import _alignment_characters, original_onset_boundary_mode, release_local_timing_model
    from aheng_user_evidence import confirmed_requirement_from_evidence
    from content_package_gate import current_operation_for_package, creative_requirement_from_quotes
    import aheng_creative_authoring as creative_authoring
TTS_ALIGNMENT_VERSION = 8

def _tts_alignment_identity(audio_path: Path, text: str, units: list[str], duration_us: int) -> dict[str, Any]:
    return {'version': TTS_ALIGNMENT_VERSION, 'audio': _file_state(audio_path), 'text': text, 'units': list(units), 'duration_us': duration_us, 'coordinate_clock': 'generated_audio_before_timeline_playback'}

def _checkpoint_tts_alignment(package_root: Path, row: dict[str, Any]) -> None:
    path = package_root / TTS_DIRECTORY / 'podcast_tts_generation.json'
    receipt = read_json(path) if path.is_file() else {'nodes': []}
    nodes = receipt.setdefault('nodes', [])
    key = (str(row['slot']).upper(), int(row['node']))
    for index, previous in enumerate(nodes):
        if (str(previous.get('slot', '')).upper(), int(previous.get('node', -1))) == key:
            updated = {**previous, **copy_module.deepcopy(row)}
            if updated == previous:
                return
            nodes[index] = updated
            break
    else:
        nodes.append(copy_module.deepcopy(row))
    nodes.sort(key=lambda item: (str(item.get('slot', '')), int(item.get('node', -1))))
    write_json_batch({path: receipt}, allowed_root=package_root)

def _semantic_units_for_beat(document: dict[str, Any], beat: dict[str, Any]) -> list[str]:
    event_id = str(beat.get('event_id', ''))
    resolved = next((row for row in document.get('resolved_voice_sequence', []) if isinstance(row, dict) and str(row.get('event_id', '')) == event_id), {})
    units = [str(value) for value in resolved.get('caption_units', []) if str(value).strip()]
    return units or [str(value) for value in beat.get('caption_units', []) if str(value).strip()] or [str(beat.get('text', ''))]

def _merge_unspoken_caption_units(units: list[str]) -> tuple[list[str], list[list[int]]]:
    merged: list[str] = []
    groups: list[list[int]] = []
    pending_prefix = ''
    pending_indexes: list[int] = []
    for index, raw_unit in enumerate(units):
        unit = str(raw_unit)
        if _alignment_characters(unit):
            if pending_prefix:
                merged.append(pending_prefix + unit)
                groups.append([*pending_indexes, index])
                pending_prefix = ''
                pending_indexes = []
            else:
                merged.append(unit)
                groups.append([index])
            continue
        if merged:
            merged[-1] += unit
            groups[-1].append(index)
        else:
            pending_prefix += unit
            pending_indexes.append(index)
    if pending_prefix:
        if not merged:
            raise StageContractError('REDACTED_1303')
        merged[-1] += pending_prefix
        groups[-1].extend(pending_indexes)
    if ''.join(merged) != ''.join((str(value) for value in units)):
        raise StageContractError('REDACTED_1304')
    return (merged, groups)

def _normalize_tts_caption_boundaries(document: dict[str, Any]) -> None:
    canonical = _canonical_voice_nodes(document)
    for beat in document.get('beats', []):
        if not isinstance(beat, dict) or beat.get('voice_mode') != 'tts':
            continue
        event_id = str(beat.get('event_id', ''))
        node = canonical[event_id]
        beat_units = [str(value) for value in beat.get('caption_units', [])]
        node_units = [str(value) for value in node.get('caption_units', [])]
        if beat_units != node_units:
            raise StageContractError(f'{event_id}REDACTED_1305')
        merged, groups = _merge_unspoken_caption_units(beat_units)
        for owner in (beat, node):
            owner['caption_units'] = list(merged)

def _tts_semantic_anchors_from_character_map(text: str, units: list[str], duration_us: int, character_map: list[dict[str, Any]], *, vad_filter: bool, audio_edges: bool=False) -> list[dict[str, Any]]:
    ranges: list[tuple[int, int] | None] = []
    authored_characters = _alignment_characters(text)
    authored_values = [character for _raw_index, character in authored_characters]
    cursor = 0
    for unit in units:
        unit_values = [character for _raw_index, character in _alignment_characters(unit)]
        match = next((index for index in range(cursor, len(authored_values) - len(unit_values) + 1) if authored_values[index:index + len(unit_values)] == unit_values), -1)
        if match < 0 or not unit_values:
            raise StageContractError('REDACTED_1306')
        start = authored_characters[match][0]
        end = authored_characters[match + len(unit_values) - 1][0] + 1
        cursor = match + len(unit_values)
        mapped = [row for row in character_map if start <= int(row['transcript_character_start']) < end]
        mapped_indexes = {int(row['transcript_character_start']) for row in mapped}
        last_character = authored_characters[match + len(unit_values) - 1][0]
        if start not in mapped_indexes and (not (audio_edges and (not ranges))) or (last_character not in mapped_indexes and (not (audio_edges and cursor == len(authored_values)))):
            raise StageContractError(f'REDACTED_1307{unit}')
        ranges.append((min((int(row['source_start_us']) for row in mapped), default=0), max((int(row['source_end_us']) for row in mapped), default=duration_us)))
    located_ranges = [value for value in ranges if value is not None]
    boundaries = [0]
    for left, right in zip(located_ranges, located_ranges[1:]):
        boundary = (left[1] + right[0]) // 2
        if boundary <= boundaries[-1] or boundary >= duration_us:
            raise StageContractError('REDACTED_1308')
        boundaries.append(boundary)
    boundaries.append(duration_us)
    if any((right <= left for left, right in zip(boundaries, boundaries[1:]))):
        raise StageContractError('REDACTED_1309')
    return [{'text': unit, 'audio_start_us': boundaries[index], 'audio_end_us': boundaries[index + 1], 'spoken_start_us': located_ranges[index][0], 'spoken_end_us': located_ranges[index][1], 'timing_source': 'local_faster_whisper_vad_word_position_with_character_interpolation' if vad_filter else 'local_faster_whisper_word_position_with_character_interpolation'} for index, unit in enumerate(units)]

def _merge_tts_internal_boundaries(text, units, duration_us, character_map, *, vad_filter):
    authored = _alignment_characters(text)
    if [c for _, c in authored] != [c for unit in units for _, c in _alignment_characters(unit)]:
        raise StageContractError('REDACTED_1310')
    positions = {int(row['transcript_character_start']): row for row in character_map}
    ordered = [positions[raw] for raw, _ in authored if raw in positions]
    previous = None
    for row in ordered:
        interval = (int(row['source_start_us']), int(row['source_end_us']))
        if not 0 <= interval[0] < interval[1] <= duration_us:
            raise StageContractError('REDACTED_1311')
        if previous and interval != previous and (interval[0] < previous[1]):
            raise StageContractError('REDACTED_1312')
        previous = interval
    if not authored or not units or duration_us <= 0:
        raise StageContractError('REDACTED_1313')
    groups, cursor = ([[0]], len(_alignment_characters(units[0])))
    for index in range(1, len(units)):
        left = positions.get(authored[cursor - 1][0])
        right = positions.get(authored[cursor][0])
        if left is not None and right is not None and (int(left['source_end_us']) <= int(right['source_start_us'])):
            groups.append([index])
        else:
            groups[-1].append(index)
        cursor += len(_alignment_characters(units[index]))
    merged = [''.join((units[i] for i in group)) for group in groups]
    anchors = _tts_semantic_anchors_from_character_map(text, merged, duration_us, character_map, vad_filter=vad_filter, audio_edges=True)
    for anchor, group in zip(anchors, groups, strict=True):
        anchor['caption_unit_indices'] = group
        anchor['timing_source'] += '_merged_internal_boundaries'
    if authored[0][0] not in positions:
        anchors[0].pop('spoken_start_us', None)
        anchors[0]['start_boundary_source'] = 'audio_extent_not_word_position'
    if authored[-1][0] not in positions:
        anchors[-1].pop('spoken_end_us', None)
        anchors[-1]['end_boundary_source'] = 'audio_extent_not_word_position'
    return anchors

def _align_existing_tts_semantic_units(audio_path: Path, text: str, units: list[str], duration_us: int) -> list[dict[str, Any]]:
    audio_path = Path(audio_path)
    evidence_path = audio_path.with_suffix('.alignment-evidence.json')
    identity = {'version': 1, 'audio': _file_state(audio_path), 'text': text, 'duration_us': duration_us, 'model': 'local_faster_whisper_medium'}
    evidence = read_json(evidence_path) if evidence_path.is_file() else {}
    if evidence.get('identity') != identity:
        evidence = {'identity': identity, 'attempts': {}}

    def remember(key: str, value: dict[str, Any]) -> None:
        if _file_state(audio_path) != identity['audio']:
            raise OSError('REDACTED_1314')
        evidence['attempts'][key] = value
        write_json_batch({evidence_path: evidence}, allowed_root=audio_path.parent)

    def solve_saved():
        candidates = []
        attempts = evidence['attempts']
        for key, attempt in list(attempts.items()):
            if not isinstance(attempt, dict) or 'character_map' not in attempt:
                continue
            if key.endswith('_word_rescue'):
                continue
            mapping = attempt['character_map']
            try:
                anchors = _merge_tts_internal_boundaries(text, units, duration_us, mapping, vad_filter=key.startswith('vad'))
            except StageContractError:
                continue
            candidates.append((key, anchors))
        if not candidates:
            return None
        key, anchors = max(candidates, key=lambda item: len(item[1]))
        if len(anchors) < len(units) or any(('boundary_source' in name for a in anchors for name in a)):
            recovery = {'method': 'merge_internal_caption_boundaries_v1', 'map_key': key, 'original_caption_units': units, 'anchors': anchors}
            if evidence.get('REDACTED_1315') != recovery:
                evidence['REDACTED_1315'] = recovery
                remember(key, attempts[key])
        return anchors
    ready = solve_saved()
    if ready is not None:
        return ready
    authored = [character for _, character in _alignment_characters(text)]
    supplied = [character for unit in units for _, character in _alignment_characters(unit)]
    if not authored or authored != supplied or duration_us <= 0:
        raise StageContractError('REDACTED_1316')
    if len(units) > 1 and _looks_like_two_voice_dialogue(text) and ('local_forced_turn_clock' not in evidence['attempts']):
        from scripts.aheng_smart_edit import _local_audio_word_timing, _full_character_audio_map, release_local_timing_model
        event = {'source_event_id': 'REDACTED_1317', 'source_id': audio_path.name, 'text': text, 'source_range': {'source_start_us': 0, 'source_end_us': duration_us}}
        if len(_dialogue_turn_lines(text)) > 1:
            import numpy as np
            turns = _dialogue_turn_lines(text)
            sources = []
            for turn in turns:
                matches = []
                for prepared in (audio_path.parent / 'REDACTED_1318').glob('REDACTED_1319'):
                    binding = read_json(prepared).get('binding', {})
                    if binding.get('text') == turn:
                        output = Path(str(binding.get('output', '')))
                        clip = output.with_name(output.stem.removesuffix('_trained') + 'REDACTED_560')
                        if clip.is_file() and clip.parent.resolve() == audio_path.parent.resolve():
                            matches.append(clip.resolve())
                matches = list(dict.fromkeys(matches))
                if len(matches) != 1:
                    raise StageContractError('REDACTED_1320')
                sources.append(matches[0])

            def decode(path):
                return np.frombuffer(subprocess.check_output(['ffmpeg', 'REDACTED_998', 'error', 'REDACTED_1015', str(path), 'REDACTED_1068', 'f32le', 'REDACTED_1072', '1', 'REDACTED_1064', '16000', '-']), dtype='REDACTED_1321')
            waveforms = [decode(path) for path in sources]
            merged, actual = (np.concatenate(waveforms), decode(audio_path))
            count = min(len(merged), len(actual))
            energy = float(np.dot(merged[:count], merged[:count]) * np.dot(actual[:count], actual[:count]))
            similarity = float(np.dot(merged[:count], actual[:count]) / energy ** 0.5) if energy else 0.0
            if abs(len(merged) - len(actual)) > 160 or similarity < 0.9:
                raise StageContractError('REDACTED_1322')
            blocks, cursor = ([], 0)
            for index, (turn, waveform) in enumerate(zip(turns, waveforms, strict=True)):
                end = duration_us if index == len(turns) - 1 else cursor + round(len(waveform) / 16000 * 1000000)
                blocks.append({'text': turn, 'source_start_us': cursor, 'source_end_us': end})
                cursor = end
            event['semantic_binding'] = {'text': text, 'source_ranges': blocks}
            evidence['synthesis_partition'] = {'clips': [_file_state(path) for path in sources], 'waveform_similarity': similarity, 'sample_rate': 16000, 'blocks': blocks}
        words = []
        try:
            for source, block in zip(sources, blocks, strict=True):
                source_event = {'source_event_id': 'REDACTED_1323' + source.stem, 'source_id': source.name, 'text': block['text'], 'source_range': {'source_start_us': 0, 'source_end_us': block['source_end_us'] - block['source_start_us']}}
                located = _local_audio_word_timing(audio_path.parent, source_event)
                for word in located:
                    words.append({**word, 'source_start_us': word['source_start_us'] + block['source_start_us'], 'source_end_us': word['source_end_us'] + block['source_start_us']})
        finally:
            release_local_timing_model('medium')
        remember('local_forced_turn_clock', {'words': words})
    attempt = evidence['attempts'].get('local_forced_turn_clock', {})
    if attempt.get('words') and 'character_map' not in attempt:
        mapping = _full_character_audio_map('REDACTED_1317', text, attempt['words'], tts_phonetic_equivalence=True)
        remember('local_forced_turn_clock', {**attempt, 'character_map': mapping})
    ready = solve_saved()
    if ready is not None:
        return ready
    return [{'text': text, 'audio_start_us': 0, 'audio_end_us': duration_us, 'caption_unit_indices': list(range(len(units))), 'timing_source': 'generated_audio_extent_without_word_position', 'start_boundary_source': 'audio_extent_not_word_position', 'end_boundary_source': 'audio_extent_not_word_position'}]
try:
    from scripts import aheng_copy_authoring as authoring
except ImportError:
    import aheng_copy_authoring as authoring
PHASE = 'copy'
CURRENT_COPY_SCHEMA_VERSION = 6
TTS_DIRECTORY = Path('QA') / 'REDACTED_1324'
COPY_REVISION_CONTRACT_VERSION = 4

def _file_state(path: Path) -> dict[str, Any]:
    state = path.stat()
    return {'path': str(path.resolve()), 'bytes': state.st_size, 'modified_ns': state.st_mtime_ns}

def _story_paths(package_root: Path, slots: list[str]) -> dict[str, Path]:
    return {slot: package_root / 'REDACTED_1297' / f'{slot}_story.json' for slot in slots}

def _copy_paths(package_root: Path, slots: list[str]) -> dict[str, Path]:
    return {slot: package_root / 'REDACTED_1325' / f'{slot}_copy.json' for slot in slots}

def _previous_tts_voice_name(package_root: Path, slots: list[str], registered_names: set[str]) -> str | None:
    names: set[str] = set()
    for path in _copy_paths(package_root, slots).values():
        if not path.is_file():
            continue
        document = read_json(path)
        names.update((str(beat.get('speaker', '')).strip() for beat in document.get('beats', []) if isinstance(beat, dict) and beat.get('voice_mode') == 'tts' and (str(beat.get('speaker', '')).strip() in registered_names)))
    return next(iter(names)) if len(names) == 1 else None

def _load_ready_stories(package_root: Path, slots: list[str]) -> dict[str, dict[str, Any]]:
    stories = {slot: assert_current_stage(package_root, 'direction', slot) for slot in slots}
    for story in stories.values():
        assert_story_voice_spine(story)
    return stories

def _copy_schema_version(story: dict[str, Any]) -> int:
    return 4 if story.get('conversion_mode') == 'no_narration_reference' else 6

def build_copy_context(package_root: Path, package_name: str, slots: list[str]) -> dict[str, Any]:
    _load_ready_stories(package_root, slots)
    context = stage_bundle_template(phase=PHASE, package_root=package_root, package_name=package_name, slots=slots)
    context.pop('artifacts')
    prepared = package_root / 'REDACTED_1301' / 'copy-draft.json'
    context['inputs'] = {slot: str(path) for slot, path in _story_paths(package_root, slots).items()}
    context['outputs'] = {slot: str(path) for slot, path in _copy_paths(package_root, slots).items()}
    context['prepared_copy_bundle'] = {'path': str(prepared), 'exists': prepared.is_file()}
    context['operation'] = {'entry': 'commit', 'method': 'REDACTED_1326'}
    return context

def _bind_draft_sources(document: dict[str, Any]) -> dict[str, Any]:
    if document.get('schema_version') == 6:
        prepared = copy_module.deepcopy(document)
        forbidden = {'REDACTED_1327', 'corpus_usage', 'REDACTED_1328', 'quality_review'}
        if forbidden.intersection(prepared):
            raise StageContractError('REDACTED_1329')
        for beat in prepared.get('beats', []):
            if {'language_source', 'language_reference'}.intersection(beat):
                raise StageContractError('REDACTED_1330')
        _normalize_tts_caption_boundaries(prepared)
        return prepared
    prepared = copy_module.deepcopy(document)
    for beat in prepared.get('beats', []):
        if not isinstance(beat, dict) or beat.get('voice_mode') != 'tts':
            continue
        if 'language_reference' in beat:
            raise StageContractError('REDACTED_1331')
        source = beat.pop('language_source', None)
        if not isinstance(source, dict) or 'adapted_line' in source:
            raise StageContractError('REDACTED_1332')
        beat['language_reference'] = bind_adapted_line(source, str(beat.get('text', '')))
    return prepared

def _provisional_copy(document: dict[str, Any]) -> dict[str, Any]:
    if document.get('schema_version') == 6:
        prepared = _bind_draft_sources(document)
        if any(('audio_path' in b or 'audio_duration_us' in b for b in prepared.get('beats', []))):
            raise StageContractError('REDACTED_1333')
        return prepared
    provisional = _bind_draft_sources(document)
    for beat in provisional.get('beats', []):
        if isinstance(beat, dict) and beat.get('voice_mode') == 'tts':
            if 'audio_path' in beat or 'audio_duration_us' in beat:
                raise StageContractError('REDACTED_1334')
            beat['audio_path'] = 'REDACTED_1335'
            beat['audio_duration_us'] = 1
    return provisional

def _canonical_voice_nodes(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    sequence = document.get('resolved_voice_sequence')
    if not isinstance(sequence, list) or not sequence:
        raise StageContractError('REDACTED_1336')
    by_event: dict[str, dict[str, Any]] = {}
    for index, node in enumerate(sequence, start=1):
        if not isinstance(node, dict) or int(node.get('sequence_index', -1)) != index:
            raise StageContractError('REDACTED_1337')
        event_id = str(node.get('event_id', '')).strip()
        if not event_id or event_id in by_event:
            raise StageContractError('REDACTED_1338')
        by_event[event_id] = node
    beats = document.get('beats', [])
    if [str(beat.get('event_id', '')) for beat in beats] != list(by_event):
        raise StageContractError('REDACTED_1339')
    if ''.join((str(node.get('final_text', '')) for node in sequence)) != str(document.get('script', '')):
        raise StageContractError('REDACTED_1340')
    for beat in beats:
        node = by_event[str(beat['event_id'])]
        if str(beat.get('text', '')) != str(node.get('final_text', '')):
            raise StageContractError(f"{beat['event_id']}REDACTED_1341")
        expected_mode = str(node.get('voice_mode') or ('original' if node.get('kind') == 'original' else 'tts'))
        if beat.get('voice_mode') != expected_mode:
            raise StageContractError(f"{beat['event_id']}REDACTED_1342")
    return by_event

def _copy_revision_baseline_path(package_root: Path, operation_id: str, recovery_key: str='') -> Path:
    if not re.fullmatch('REDACTED_1343', operation_id):
        raise StageContractError('REDACTED_1344')
    if recovery_key and (not re.fullmatch('REDACTED_1345', recovery_key)):
        raise StageContractError('REDACTED_1346')
    suffix = f'-{recovery_key}' if recovery_key else ''
    return package_root / 'REDACTED_1301' / 'REDACTED_1347' / f'{operation_id}{suffix}REDACTED_454'

def prepare_copy_revision(package_root: Path, package_name: str, slots: list[str], operation_id: str, instruction: str, *, creative_user_quotes: list[str] | None=None, creative_reference_quotes: list[str] | None=None, creative_reference_selection: dict[str, Any] | None=None, creative_facts_quotes: list[str] | None=None, audio_only: bool=False, regenerate_tts: list[str] | None=None, recovery_key: str='') -> dict[str, Any]:
    slots = normalize_slots(slots)
    stories = _load_ready_stories(package_root, slots)
    copies = {}
    draft_path = package_root / 'REDACTED_1301' / 'copy-draft.json'
    draft_baseline = not all((path.is_file() for path in _copy_paths(package_root, slots).values()))
    draft_copies = load_stage_bundle(draft_path, phase=PHASE, package_root=package_root, package_name=package_name, slots=slots, allow_slot_superset=True) if draft_baseline else {}
    for slot, path in _copy_paths(package_root, slots).items():
        if draft_baseline:
            document = draft_copies.get(slot)
            if not isinstance(document, dict):
                raise StageContractError(f'{slot}REDACTED_1348')
            copies[slot] = document
            continue
        document = read_json(path)
        validation_view = copy_module.deepcopy(document)
        validation_view.pop('workflow_rejection', None)
        assert_current_stage(package_root, 'copy', slot, upstream_documents={('copy', slot): validation_view})
        copies[slot] = document
    text_only = draft_baseline or all((document.get('REDACTED_1349', {}).get('script_delivery') for document in copies.values()))
    _validate_copy_content(package_root, slots, stories, copies, draft=text_only, enforce_current_schema=True)
    if not text_only:
        _validate_materialized_sound_outputs(package_root, slots, copies)
    for slot, document in copies.items():
        if document.get('schema_version') != CURRENT_COPY_SCHEMA_VERSION:
            raise StageContractError(f'{slot}REDACTED_1350')
        if document.get('packaging_owner') != 'execution':
            raise StageContractError(f'{slot}REDACTED_1351')
        if document.get('overlays'):
            raise StageContractError(f'{slot}REDACTED_1352')
        nodes = list(_canonical_voice_nodes(document).values())
        if not any((node.get('voice_mode') == 'tts' for node in nodes)):
            raise StageContractError(f'{slot}REDACTED_1353')
    regeneration = _audio_regeneration_targets(copies, regenerate_tts or [], package_root=package_root, draft_baseline=draft_baseline)
    if regeneration and (not audio_only):
        raise StageContractError('REDACTED_1354')
    baseline_path = _copy_revision_baseline_path(package_root, operation_id, recovery_key)
    baseline = {'schema_version': 1, 'contract_version': COPY_REVISION_CONTRACT_VERSION, 'operation_id': operation_id, 'package': {'root': str(package_root), 'name': package_name}, 'slots': slots, 'instruction': str(instruction).strip(), 'creative_user_quotes': list(creative_user_quotes or []), 'creative_reference_quotes': list(creative_reference_quotes or []), 'creative_reference_selection': copy_module.deepcopy(creative_reference_selection or {}), 'creative_facts_quotes': list(creative_facts_quotes or []), 'story_identities': {slot: _file_state(_story_paths(package_root, slots)[slot]) for slot in slots}, 'copy_identities': {slot: _file_state(draft_path if draft_baseline else _copy_paths(package_root, slots)[slot]) for slot in slots}, 'copies': copy_module.deepcopy(copies), 'draft_baseline': draft_baseline}
    if recovery_key and baseline_path.is_file():
        if read_json(baseline_path) != baseline:
            raise StageContractError('REDACTED_1355')
    else:
        write_json_batch({baseline_path: baseline}, allowed_root=package_root)
    return {'contract_version': COPY_REVISION_CONTRACT_VERSION, 'operation_id': operation_id, 'baseline': _file_state(baseline_path), 'mode': 'audio_only' if audio_only else 'text_revision', 'regenerate_tts': regeneration, **({'REDACTED_1356': recovery_key} if recovery_key else {})}

def _audio_regeneration_targets(copies: dict[str, dict], targets: list[str], *, package_root: Path | None=None, draft_baseline: bool=False) -> list[dict]:
    normalized = []
    receipt = None
    for target in targets:
        slot, separator, number = str(target).partition(':')
        slot = slot.upper()
        if not separator or not number.isdecimal() or slot not in copies:
            raise StageContractError('REDACTED_1357')
        index = int(number)
        beats = copies[slot].get('beats', [])
        if index >= len(beats) or beats[index].get('voice_mode') != 'tts':
            raise StageContractError(f'{target}REDACTED_1358')
        beat = beats[index]
        if draft_baseline:
            if package_root is None:
                raise StageContractError(f'{target}REDACTED_1359')
            if receipt is None:
                receipt_path = package_root / TTS_DIRECTORY / 'podcast_tts_generation.json'
                receipt = read_json(receipt_path) if receipt_path.is_file() else {}
            matches = [r for r in receipt.get('nodes', []) if isinstance(r, dict) and r.get('slot') == slot and (r.get('node') == index)]
            if len(matches) != 1:
                raise StageContractError(f'{target}REDACTED_1360')
            saved = matches[0]
            try:
                from scripts.aheng_phase_common import TTS_VOICE_PROFILES
            except ImportError:
                from aheng_phase_common import TTS_VOICE_PROFILES
            profile = TTS_VOICE_PROFILES.get(saved.get('speaker'), {})
            voice = receipt.get('voice', {})
            path = (package_root / str(saved.get('path', ''))).resolve()
            if saved.get('backend') != 'REDACTED_1361' or profile.get('backend') != 'REDACTED_1361' or voice.get('backend') != 'REDACTED_1361' or (voice.get('display_name') != saved.get('speaker')) or (voice.get('speaker') != profile.get('speaker')) or (voice.get('resource_id') != profile.get('resource_id')) or (beat.get('tts_backend') not in (None, '', 'REDACTED_1361')) or (saved.get('authored_text') != beat['text']) or (not path.is_relative_to((package_root / TTS_DIRECTORY / slot).resolve())) or (not path.is_file()):
                raise StageContractError(f'{target}REDACTED_1362')
            stat = path.stat()
            if saved.get('bytes') != stat.st_size or saved.get('modified_ns') != stat.st_mtime_ns:
                raise StageContractError(f'{target}REDACTED_1363')
        elif beat.get('tts_backend') != 'REDACTED_1361':
            raise StageContractError(f'{target}REDACTED_1364')
        row = {'slot': slot, 'node': index, 'text': str(beats[index]['text'])}
        if row not in normalized:
            normalized.append(row)
    return normalized

def configure_audio_copy_revision(revision: dict, targets: list[str]) -> dict:
    identity = revision.get('baseline', {})
    path = Path(str(identity.get('path', '')))
    if not path.is_file() or _file_state(path) != identity:
        raise StageContractError('REDACTED_1365')
    baseline = read_json(path)
    if baseline.get('operation_id') != revision.get('operation_id'):
        raise StageContractError('REDACTED_1366')
    if not targets and revision.get('mode') == 'audio_only':
        targets = [f"{row['slot']}:{row['node']}" for row in revision.get('regenerate_tts', [])]
    return {**copy_module.deepcopy(revision), 'mode': 'audio_only', 'regenerate_tts': _audio_regeneration_targets(baseline['copies'], targets, package_root=Path(baseline['package']['root']) if baseline.get('draft_baseline') else None, draft_baseline=bool(baseline.get('draft_baseline')))}

def _copy_revision_duration_budget(story: dict[str, Any], document: dict[str, Any], instruction: str) -> dict[str, Any]:
    requirement = duration_requirement_from_text(instruction) or story.get('duration_requirement', story.get('delivery_story', {}).get('duration_requirement', {}))
    return creative_authoring.writing_duration_budget(creative_authoring._creative_duration_contract(str(story.get('conversion_mode', '')), {'text': instruction, 'duration_requirement': requirement}))

def _copy_revision_narration_limit(instruction: str) -> int | None:
    matches = re.findall('REDACTED_1367', str(instruction))
    return min(map(int, matches)) if matches else None

def _tts_revision_runs(nodes: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    runs: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    for node in nodes:
        if node.get('voice_mode') == 'tts':
            current.append(node)
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    return runs

def _tts_revision_text_runs(document: dict[str, Any]) -> list[str]:
    return [''.join((str(node['final_text']) for node in run)) for run in _tts_revision_runs(list(_canonical_voice_nodes(document).values()))]

def _exact_tts_replacements(runs: list[str], before: str, after: str, slot: str) -> list[dict[str, str]]:
    edits: list[dict[str, str]] = []
    for run in runs:
        offsets = [match.start() for match in re.finditer(re.escape(before), run)]
        for index, offset in enumerate(offsets):
            lower = offsets[index - 1] + len(before) if index else 0
            upper = offsets[index + 1] if index + 1 < len(offsets) else len(run)
            left, right = (offset, offset + len(before))
            while sum((text.count(run[left:right]) for text in runs)) != 1:
                if left > lower:
                    left -= 1
                    if sum((text.count(run[left:right]) for text in runs)) == 1:
                        break
                if right < upper:
                    right += 1
                    continue
                if left <= lower:
                    raise authoring.AuthoringError(f'{slot}REDACTED_1368')
            edits.append({'before': run[left:right], 'after': run[left:offset] + after + run[offset + len(before):right]})
    return edits

def _exact_price_revision_response(instruction: str, slots: list[str], copies: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    text = str(instruction).strip()
    if not re.search('REDACTED_1369', text):
        return None
    target_match = re.search('REDACTED_1370', text)
    if not target_match:
        target_match = re.search('REDACTED_1371', text)
    if not target_match:
        return None
    target = target_match.group(1)
    result: dict[str, list[dict[str, str]]] = {}
    for slot in slots:
        runs = _tts_revision_text_runs(copies[slot])
        candidates = list(dict.fromkeys(re.findall('REDACTED_1372', ''.join(runs))))
        if len(candidates) != 1:
            raise authoring.AuthoringError(f'{slot}REDACTED_1373')
        current = candidates[0]
        if current == target:
            raise authoring.AuthoringError(f'{slot}REDACTED_1374{target}')
        result[slot] = _exact_tts_replacements(runs, current, target, slot)
    return {'slots': result}

def _copy_revision_response_schema(slots: list[str], budgets: dict[str, dict[str, Any]]) -> dict[str, Any]:
    try:
        from scripts.aheng_writing_contract import revision_schema
    except ImportError:
        from aheng_writing_contract import revision_schema
    return revision_schema(slots)

def _copy_revision_review_requirements(package_root: Path, slots: list[str], operation: dict[str, Any], *, selected_requirement: str='') -> list[str]:
    review_requirements = []
    for slot in slots:
        path = _copy_paths(package_root, [slot])[slot]
        if not path.is_file():
            continue
        rejection = read_json(path).get('workflow_rejection', {})
        reason = str(rejection.get('reason', '')).strip()
        source = str(rejection.get('source', '')).strip()
        if rejection.get('operation_id') == operation.get('operation_id') and reason and (not (source == 'REDACTED_1375' and reason == selected_requirement)) and (reason not in review_requirements):
            review_requirements.append(reason)
    return review_requirements

def _copy_revision_boundary(package_root: Path, operation: dict[str, Any], slots: list[str], stories: dict[str, dict[str, Any]], copies: dict[str, dict[str, Any]], budgets: dict[str, dict[str, Any]], *, dialogue_events: list[dict[str, Any]], store_facts=None, dish_research=()):
    try:
        from scripts.aheng_writing_contract import revision_boundary
    except ImportError:
        from aheng_writing_contract import revision_boundary
    references = list(dict.fromkeys(operation.get('creative_reference_quotes', [])))
    selection = operation.get('creative_reference_selection', {})
    if selection:
        corpus = load_zigou_corpus()
        references = ['\n'.join((text for _, text in sorted(corpus[identity].items()))) for identity in selection['sample_ids']]
    if not references:
        per_slot_references = {}
        for slot in slots:
            reference = copies[slot].get('reference_input', {})
            if isinstance(reference, dict):
                text = '\n'.join((str(line) for line in reference.get('lines', [])))
            else:
                text = str(reference)
            if text.strip() and text not in references:
                references.append(text)
            if text.strip():
                per_slot_references[slot] = text
        if len(per_slot_references) == len(slots):
            references = per_slot_references
    tts_only = all((copies[slot].get('voice_route') == 'tts_only' for slot in slots))
    editable = {}
    narration_budgets = {}
    for slot in slots:
        paragraphs = []
        current = []
        retained_characters = 0
        for node in _canonical_voice_nodes(copies[slot]).values():
            if node.get('voice_mode') == 'tts':
                current.append(str(node['final_text']))
            else:
                retained_characters += creative_authoring._spoken_character_count(str(node['final_text']))
                if current:
                    paragraphs.append(''.join(current))
                    current = []
        if current:
            paragraphs.append(''.join(current))
        editable[slot] = paragraphs
        if 'REDACTED_1376' in budgets[slot]:
            narration_budgets[slot] = max(0, budgets[slot]['REDACTED_1376'] - retained_characters)
    selected_requirement = creative_requirement_from_quotes(str(operation.get('user_text', '')), operation.get('creative_user_quotes', []), fallback_to_operation=False)
    controlled_recovery = operation.get('revision_context', {}).get('copy_rework', {}).get('REDACTED_1356')
    if controlled_recovery:
        selected_requirement = str(operation.get('user_text', '')).strip()
        limit = _copy_revision_narration_limit(selected_requirement)
        if limit is not None:
            for slot in slots:
                narration_budgets[slot] = min(narration_budgets.get(slot, limit), limit)
    confirmed_requirement = confirmed_requirement_from_evidence(operation.get('user_instruction_evidence', []))
    review_requirements = _copy_revision_review_requirements(package_root, slots, operation, selected_requirement=selected_requirement)
    revision_requirement = '\n'.join(dict.fromkeys(filter(None, (selected_requirement, confirmed_requirement, *review_requirements))))
    selected_spoken = [dict(row) for row in dialogue_events]
    for slot in slots:
        for node in _canonical_voice_nodes(copies[slot]).values():
            onset = node.get('original_onset_edit') or {}
            prefix = str(onset.get('removed_prefix', ''))
            if not prefix or not onset.get('source_event_id'):
                continue
            for row in selected_spoken:
                if row.get('source_event_id') == onset['source_event_id'] and row['text'].startswith(prefix):
                    row['text'] = row['text'][len(prefix):].lstrip()
    return revision_boundary(references, creative_authoring._continuous_dialogue_text([row for row in selected_spoken if row['text']]), editable, revision_requirement, narration_budgets, tts_only=tts_only, store_facts=store_facts, needs_facts=tts_only and bool(dialogue_events or operation.get('creative_facts_quotes')), user_fact_quotes=operation.get('creative_facts_quotes', []), dish_research=dish_research)

def _retired_original_prefixes(document: dict[str, Any]) -> list[str]:
    prefixes = []
    for node in _canonical_voice_nodes(document).values():
        onset = node.get('original_onset_edit')
        prefix = str(onset.get('removed_prefix', '')) if isinstance(onset, dict) else ''
        if prefix and prefix not in prefixes:
            prefixes.append(prefix)
    return prefixes

def _copy_revision_prompt(operation, slots, stories, copies, budgets, *, dialogue_events):
    package_root = Path(str(operation.get('package_root', '.'))).resolve()
    return _copy_revision_boundary(package_root, operation, slots, stories, copies, budgets, dialogue_events=dialogue_events).prompt

def _apply_literal_copy_edits(document: dict[str, Any], edits: Any, *, sources: dict[str, list[str]] | None=None) -> dict[str, str]:
    nodes = list(_canonical_voice_nodes(document).values())
    runs = _tts_revision_runs(nodes)
    if not isinstance(edits, list):
        raise authoring.AuthoringError('REDACTED_1377')
    spans: dict[str, list[tuple[int, int, str]]] = {}
    for edit in edits:
        if not isinstance(edit, dict) or set(edit) != {'before', 'after'} or (not isinstance(edit['before'], str)) or (not edit['before']) or (not isinstance(edit['after'], str)):
            raise authoring.AuthoringError('REDACTED_1378')
        before, after = (edit['before'], edit['after'])
        hits = []
        for run in runs:
            text = ''.join((str(node['final_text']) for node in run))
            offset = text.find(before)
            while offset >= 0:
                hits.append((run, offset, offset + len(before)))
                offset = text.find(before, offset + 1)
        if len(hits) != 1:
            raise authoring.AuthoringError('REDACTED_1379')
        run, left, right = hits[0]
        touched = []
        cursor = 0
        for node in run:
            end = cursor + len(str(node['final_text']))
            if cursor < right and left < end:
                touched.append(str(node['event_id']))
            cursor = end
        if sources is not None and after:
            inherited = [item for identity in touched for item in sources.get(identity, [identity])]
            sources[touched[0]] = list(dict.fromkeys(inherited))
        cursor = 0
        for node in run:
            end = cursor + len(str(node['final_text']))
            if cursor < right and left < end:
                identity = str(node['event_id'])
                a, b = (max(0, left - cursor), min(end, right) - cursor)
                if any((a < y and x < b for x, y, _ in spans.get(identity, []))):
                    raise authoring.AuthoringError('REDACTED_1380')
                spans.setdefault(identity, []).append((a, b, after if cursor <= left else ''))
            cursor = end
    result = {}
    for node in nodes:
        if node.get('voice_mode') != 'tts':
            continue
        identity, text = (str(node['event_id']), str(node['final_text']))
        for left, right, after in sorted(spans.get(identity, []), reverse=True):
            text = text[:left] + after + text[right:]
        result[identity] = text
    return result

def _compile_copy_revision(package_root: Path, slots: list[str], stories: dict[str, dict[str, Any]], baseline: dict[str, Any], response: dict[str, Any], operation: dict[str, Any], revision: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    if not isinstance(response, dict) or set(response) != {'slots'}:
        raise authoring.AuthoringError('REDACTED_1381')
    returned_slots = response.get('slots')
    if not isinstance(returned_slots, dict) or set(returned_slots) != set(slots):
        raise authoring.AuthoringError('REDACTED_1382')
    source_copies = baseline.get('copies')
    if not isinstance(source_copies, dict) or not set(slots) <= set(source_copies):
        raise StageContractError('REDACTED_1383')
    prepared = {slot: copy_module.deepcopy(source_copies[slot]) for slot in slots}
    budgets = {slot: _copy_revision_duration_budget(stories[slot], prepared[slot], str(operation.get('user_text', ''))) for slot in slots}
    for slot in slots:
        slot_result = returned_slots[slot]
        document = prepared[slot]
        caption_context = caption_context_for_package(package_root)
        caption_names = sorted(set(caption_context['names'] + document.get('caption_layout', {}).get('names', [])))
        changed_caption_events = set()
        previous = document.get('REDACTED_1384', {})
        sources = copy_module.deepcopy(previous.get('tts_event_sources', {}))
        edited_texts = _apply_literal_copy_edits(document, slot_result, sources=sources)
        retired_prefixes = _retired_original_prefixes(document)
        revised_narration = ''.join(edited_texts.values())
        repeated_prefixes = [prefix for prefix in retired_prefixes if prefix in revised_narration]
        if repeated_prefixes:
            raise authoring.AuthoringError(f'{slot}REDACTED_1385' + 'REDACTED_191'.join(repeated_prefixes))
        try:
            from scripts.aheng_direction import _normalize_caption_units
        except ImportError:
            from aheng_direction import _normalize_caption_units
        sequence = list(_canonical_voice_nodes(document).values())
        beats = {str(beat['event_id']): beat for beat in document['beats']}
        omitted = set(previous.get('omitted_tts_event_ids', []))
        event_refs = {str(event['event_id']): event.get('evidence_refs', []) for event in stories[slot].get('writing_context', {}).get('event_spine', [])}
        retained = []
        for node in sequence:
            identity = str(node['event_id'])
            beat = beats[identity]
            if node.get('voice_mode') == 'tts':
                text = edited_texts[identity]
                if not text.strip():
                    omitted.add(identity)
                    continue
                if identity in sources:
                    source_ids = set(sources[identity])
                    contributors = [row for row in source_copies[slot]['resolved_voice_sequence'] if set(previous.get('tts_event_sources', {}).get(str(row['event_id']), [str(row['event_id'])])) <= source_ids]
                    for field in ('source_event_ids', 'supports_source_event_ids', 'context_source_event_ids'):
                        if any((field in row for row in contributors)):
                            node[field] = list(dict.fromkeys((value for row in contributors for value in row.get(field, []))))
                if text != node['final_text']:
                    captions = _normalize_caption_units([text], protected_names=caption_names)[0]
                    changed_caption_events.add(identity)
                    node['final_text'], node['caption_units'] = (text, captions)
                    node['text_to_source_mapping'] = [{'final_text_start': 0, 'final_text_end': len(text), 'source_event_ids': list(node.get('source_event_ids', [])), 'source_ranges': []}]
                    beat['text'], beat['caption_units'] = (text, list(captions))
                    beat.pop('subtitle_units', None)
                if identity in sources:
                    beat['evidence_refs'] = list(dict.fromkeys((ref for source in sources[identity] for ref in event_refs.get(source, []))))
                beat.pop('audio_path', None)
                beat.pop('audio_duration_us', None)
            retained.append(node)
        if not retained:
            raise authoring.AuthoringError(f'{slot}REDACTED_1386')
        for index, node in enumerate(retained, 1):
            node['sequence_index'] = index
        old_indices = {str(beat['event_id']): index for index, beat in enumerate(document['beats'])}
        new_indices = {str(node['event_id']): index for index, node in enumerate(retained)}
        document['overlays'] = [{**overlay, 'beat_index': new_indices[identity]} for identity, index in old_indices.items() if identity in new_indices for overlay in document.get('overlays', []) if overlay.get('beat_index') == index and beats[identity]['text'] == source_copies[slot]['beats'][index]['text']]
        document['resolved_voice_sequence'] = retained
        document['beats'] = [beats[str(node['event_id'])] for node in retained]
        document['script'] = ''.join((str(node['final_text']) for node in retained))
        document['reference_input'] = authoring.primary_reference(stories[slot], load_zigou_corpus)
        document['REDACTED_1384'] = {'omitted_tts_event_ids': sorted(omitted), 'tts_event_sources': {key: value for key, value in sources.items() if key in new_indices}, 'contract_version': COPY_REVISION_CONTRACT_VERSION, 'operation_id': str(operation.get('operation_id', '')), 'instruction': str(operation.get('user_text', '')), 'baseline': copy_module.deepcopy(revision['baseline']), 'creative_user_quotes': list(operation.get('creative_user_quotes', [])), 'creative_reference_quotes': list(operation.get('creative_reference_quotes', []))}
        if operation.get('revision_context', {}).get('copy_rework', {}).get('REDACTED_1356'):
            limit = _copy_revision_narration_limit(str(operation.get('user_text', '')))
            narration_characters = sum((creative_authoring._spoken_character_count(str(node.get('final_text', ''))) for node in retained if node.get('voice_mode') == 'tts'))
            if limit is not None and narration_characters > limit:
                raise authoring.AuthoringError(f'{slot}REDACTED_1387{narration_characters}REDACTED_1388{limit}')
        issues = caption_layout_issues(document, names=caption_names, event_ids=changed_caption_events)
        if issues:
            raise StageContractError('; '.join(issues))
        if document.get('caption_layout'):
            document['caption_layout']['names'] = caption_names
    _validate_copy_content(package_root, slots, stories, prepared, draft=True)
    return (prepared, budgets)

def _retained_copy_after_direction_restore(package_root: Path, slots: list[str], *, operation: dict[str, Any] | None=None) -> dict[str, Any] | None:
    operation = operation if operation is not None else current_operation_for_package(package_root)
    recovery = operation.get('REDACTED_1389', {})
    if recovery.get('kind') != 'retained_copy_direction':
        return None
    if slots and set(slots).isdisjoint(recovery.get('scope_slots', [])):
        return None
    operation_id = operation.get('operation_id')
    revision = operation.get('revision_context', {}).get('copy_rework', {})
    original_production = operation.get('kind') == 'full_production' and (not revision)
    if operation.get('kind') != 'copy' and (not original_production) or not operation_id or recovery.get('restored_operation_id') != operation_id or (not original_production and revision.get('operation_id') != operation_id) or (not slots) or (not set(slots) <= set(operation.get('scope_slots', []))) or (not set(slots) <= set(recovery.get('scope_slots', []))):
        raise StageContractError('REDACTED_1390')
    copies = {}
    paths = _copy_paths(package_root, slots)
    for slot, path in paths.items():
        if _file_state(path) != recovery.get('retained_copies', {}).get(slot):
            raise StageContractError(f'{slot}REDACTED_1391')
        document = assert_current_stage(package_root, 'copy', slot)
        receipt = document.get('REDACTED_1384', {})
        parents = [row.get('projection', {}) for row in document['REDACTED_1349']['inputs'] if row.get('consumes') == 'direction']
        if not original_production and (receipt.get('operation_id') != operation_id or receipt.get('baseline') != revision.get('baseline') or receipt.get('mode') != revision.get('mode')) or len(parents) != 1 or parents[0].get('direction_task_id') != recovery.get('direction_task_id'):
            raise StageContractError(f'{slot}REDACTED_1392')
        copies[slot] = document
    _validate_materialized_sound_outputs(package_root, slots, copies)
    return {'ok': True, 'phase': PHASE, 'slots': slots, 'operation': 'retained_copy_reused', 'reused': True, 'outputs': [str(paths[slot]) for slot in slots], 'model_call_count': 0, 'materialization_count': 0}

def visual_gap_copy_revisions(package_root: Path, slots: list[str], operation: dict[str, Any]) -> dict[str, dict[str, Any]]:
    result = {}
    for slot in slots:
        path = _copy_paths(package_root, [slot])[slot]
        if not path.is_file():
            continue
        rejection = read_json(path).get('workflow_rejection', {})
        if rejection.get('operation_id') == operation.get('operation_id') and str(rejection.get('source', '')).startswith('REDACTED_1393') and rejection.get('copy_revision_instruction'):
            result[slot] = rejection
    return result

def author_copy_revision(package_root: Path, package_name: str, slots: list[str], *, model: str | None=None, timeout_seconds: int=1200) -> dict[str, Any]:
    requested_slots = normalize_slots(slots)
    operation = current_operation_for_package(package_root)
    revision = operation.get('revision_context', {}).get('copy_rework')
    recovery = visual_gap_copy_revisions(package_root, requested_slots, operation)
    if recovery and (not isinstance(revision, dict)):
        if len(requested_slots) != 1 or set(recovery) != set(requested_slots):
            raise StageContractError('REDACTED_1394')
        import hashlib
        slot = requested_slots[0]
        feedback = recovery[slot]
        instruction = feedback['copy_revision_instruction']
        key = hashlib.sha256(json.dumps({'slot': slot, 'rejection': feedback, 'copy': _file_state(_copy_paths(package_root, [slot])[slot])}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
        revision = prepare_copy_revision(package_root, package_name, [slot], str(operation['operation_id']), instruction, recovery_key=key, creative_reference_selection=operation.get('creative_reference_selection'), creative_facts_quotes=operation.get('creative_facts_quotes'))
        operation = {**operation, 'kind': 'copy', 'scope_slots': [slot], 'user_text': instruction, 'creative_user_quotes': [], 'creative_reference_quotes': [], 'revision_context': {'copy_rework': revision}}
    if operation.get('kind') != 'copy' or not isinstance(revision, dict):
        raise StageContractError('REDACTED_1395')
    operation_id = str(operation.get('operation_id', ''))
    if revision.get('operation_id') != operation_id:
        raise StageContractError('REDACTED_1396')
    baseline_identity = revision.get('baseline')
    if not isinstance(baseline_identity, dict):
        raise StageContractError('REDACTED_1397')
    baseline_path = Path(str(baseline_identity.get('path', ''))).resolve()
    if baseline_path != _copy_revision_baseline_path(package_root, operation_id, revision.get('REDACTED_1356', '')).resolve():
        raise StageContractError('REDACTED_1398')
    if _file_state(baseline_path) != baseline_identity:
        raise StageContractError('REDACTED_1399')
    baseline = read_json(baseline_path)
    baseline_slots = normalize_slots(baseline.get('slots', []))
    if baseline.get('contract_version') != COPY_REVISION_CONTRACT_VERSION or baseline.get('operation_id') != operation_id or baseline.get('package') != {'root': str(package_root), 'name': package_name} or (normalize_slots(operation.get('scope_slots', [])) != baseline_slots) or (not set(requested_slots) <= set(baseline_slots)) or (baseline.get('instruction') != str(operation.get('user_text', '')).strip()) or (baseline.get('creative_user_quotes', []) != operation.get('creative_user_quotes', [])) or (baseline.get('creative_reference_quotes', []) != operation.get('creative_reference_quotes', [])) or (baseline.get('creative_reference_selection', {}) != operation.get('creative_reference_selection', {})) or (baseline.get('creative_facts_quotes', []) != operation.get('creative_facts_quotes', [])):
        raise StageContractError('REDACTED_1400')
    slots = baseline_slots
    stories = _load_ready_stories(package_root, slots)
    retained = _retained_copy_after_direction_restore(package_root, slots, operation=operation)
    if retained is not None:
        return retained
    story_paths = _story_paths(package_root, slots)
    changed_story_slots = [slot for slot in slots if _file_state(story_paths[slot]) != baseline.get('story_identities', {}).get(slot)]
    if changed_story_slots:
        source_voice_overrides = operation.get('source_voice_overrides', {})
        draft_path = package_root / 'REDACTED_1301' / 'copy-draft.json'
        direction_task_ids = {str(stories[slot].get('direction_task_id', '')) for slot in slots}
        draft = read_json(draft_path) if draft_path.is_file() else {}
        registered_voice_recompile = isinstance(source_voice_overrides, dict) and any((isinstance(value, dict) and value.get('mode') == 'replace_unintelligible_original_with_tts' and str(value.get('user_quote', '')).strip() and str(value.get('source', '')).strip() and value.get('source_event_ids') for value in source_voice_overrides.values())) and (draft.get('operation_id') == operation_id) and (len(direction_task_ids) == 1) and (next(iter(direction_task_ids), '') == str(draft.get('direction_task_id', '')))
        if registered_voice_recompile:
            prepared = load_stage_bundle(draft_path, phase=PHASE, package_root=package_root, package_name=package_name, slots=slots, allow_slot_superset=True)
            _validate_copy_content(package_root, slots, stories, prepared, draft=True)
            return {'ok': True, 'phase': PHASE, 'slots': slots, 'prepared_copy_bundle': str(draft_path), 'model_call_count': 0, 'operation': 'registered_source_voice_override_direction_draft', 'changed_story_slots': changed_story_slots}
    if any((_file_state(story_paths[slot]) != baseline.get('story_identities', {}).get(slot) for slot in slots)):
        raise StageContractError('REDACTED_1401')
    source_copies = baseline.get('copies', {})
    if not isinstance(source_copies, dict):
        raise StageContractError('REDACTED_1402')
    audio_only = revision.get('mode') == 'audio_only'
    if audio_only:
        copies = {slot: copy_module.deepcopy(source_copies[slot]) for slot in slots}
        for document in copies.values():
            for beat in document.get('beats', []):
                if beat.get('voice_mode') == 'tts':
                    beat.pop('audio_path', None)
                    beat.pop('audio_duration_us', None)
            document['REDACTED_1384'] = {**{key: copy_module.deepcopy(document.get('REDACTED_1384', {})[key]) for key in ('omitted_tts_event_ids', 'tts_event_sources') if key in document.get('REDACTED_1384', {})}, 'contract_version': COPY_REVISION_CONTRACT_VERSION, 'operation_id': operation_id, 'instruction': str(operation.get('user_text', '')), 'baseline': copy_module.deepcopy(baseline_identity), 'mode': 'audio_only', 'model_call_count': 0, 'creative_user_quotes': list(operation.get('creative_user_quotes', [])), 'creative_reference_quotes': list(operation.get('creative_reference_quotes', []))}
        _validate_copy_content(package_root, slots, stories, copies, draft=True)
        compiled_budgets = {}
    else:
        budgets = {slot: _copy_revision_duration_budget(stories[slot], source_copies[slot], str(operation.get('user_text', ''))) for slot in slots}
        instruction = str(operation.get('user_text', ''))
        exact_response = _exact_price_revision_response(instruction, slots, source_copies)
        dialogue_events = []
        if exact_response is None:
            writing_materials = read_json(package_root / 'REDACTED_1297' / 'materials.json')
            dialogue_events = creative_authoring.writing_dialogue_spans(creative_authoring.compile_dialogue_registry(package_root, writing_materials), writing_materials)
        runner = authoring.CodexRunner(model=model, timeout_seconds=timeout_seconds)
        identity = {'stage': 'copy_revision', 'contract_version': COPY_REVISION_CONTRACT_VERSION, 'writing_input_contract': 'revision_source_roles_v6', 'operation_id': operation_id, 'baseline': baseline_identity, 'slots': slots, 'review_requirements': _copy_revision_review_requirements(package_root, slots, operation)}
        response_path = package_root / 'REDACTED_1301' / f'REDACTED_1403{baseline_path.stem}REDACTED_454'
        store_facts = None
        fact_model_call_count = 0
        dish_research = []
        research_model_call_count = 0
        try:
            from scripts.tts_writing_facts import prepare_facts, sources_from_turns, needs_fact_preparation
        except ImportError:
            from tts_writing_facts import prepare_facts, sources_from_turns, needs_fact_preparation
        tts_only = all((source_copies[slot].get('voice_route') == 'tts_only' for slot in slots))
        if exact_response is None and needs_fact_preparation(response_path, identity):
            if tts_only:
                store_facts, fact_model_call_count = prepare_facts(package_root, sources_from_turns(dialogue_events, operation.get('creative_facts_quotes', [])), runner)
            try:
                from scripts.dish_writing_research import prepare_dish_research
                from scripts.aheng_editorial_profile import current_profile
            except ImportError:
                from dish_writing_research import prepare_dish_research
                from aheng_editorial_profile import current_profile
            profile = current_profile(package_root)
            research_runner = authoring.CodexRunner(model=model, timeout_seconds=timeout_seconds, allow_web_search=True)
            dish_research, research_model_call_count = prepare_dish_research(package_root, profile.get('store_name') or package_root.name, store_facts, [], research_runner, user_fact_quotes=[*operation.get('creative_facts_quotes', []), creative_authoring._continuous_dialogue_text(dialogue_events)])
        response = exact_response
        if response is None:
            boundary = _copy_revision_boundary(package_root, operation, slots, stories, source_copies, budgets, dialogue_events=dialogue_events, store_facts=store_facts, dish_research=dish_research)
            response = runner(boundary.prompt, boundary.schema, writing_boundary=boundary, response_record_path=response_path, work_identity=identity)
        copies, compiled_budgets = _compile_copy_revision(package_root, slots, stories, baseline, response, operation, revision)
    draft_path = package_root / 'REDACTED_1301' / 'copy-draft.json'
    saved_bundle = read_json(draft_path) if draft_path.is_file() else {}
    saved_slots = normalize_slots(saved_bundle.get('slots', slots))
    if set(slots) < set(saved_slots):
        preserved = load_stage_bundle(draft_path, phase=PHASE, package_root=package_root, package_name=package_name, slots=saved_slots)
        preserved.update(copies)
        copies = preserved
    bundle = stage_bundle_template(phase=PHASE, package_root=package_root, package_name=package_name, slots=normalize_slots(list(copies)), artifacts=copies)
    write_json_batch({draft_path: bundle}, allowed_root=package_root)
    return {'ok': True, 'phase': PHASE, 'operation': 'audio_rematerialization_only' if audio_only else 'tts_text_revision_only', 'fact_preparation_model_call_count': 0 if audio_only else fact_model_call_count, 'dish_research_model_call_count': 0 if audio_only else research_model_call_count, 'slots': slots, 'output': str(draft_path), 'duration_budgets': compiled_budgets, 'preserved': ['materials', 'source_story', 'direction', 'voice_route', 'original_voice_nodes', 'event_order', 'source_ranges']}

def prepare_original_deletion_modification(package_root: Path, package_name: str, slots: list[str], operation_id: str, targets: list[str], user_quote: str) -> dict[str, Any]:
    stories = _load_ready_stories(package_root, slots)
    copies = {slot: read_json(path) for slot, path in _copy_paths(package_root, slots).items()}
    for slot, document in copies.items():
        view = copy_module.deepcopy(document)
        view.pop('workflow_rejection', None)
        assert_current_stage(package_root, 'copy', slot, upstream_documents={('copy', slot): view})
    _validate_copy_content(package_root, slots, stories, copies, draft=False)
    materials_path = package_root / 'REDACTED_1297' / 'materials.json'
    registry = {row['source_event_id']: row for row in creative_authoring.compile_dialogue_registry(package_root, read_json(materials_path))}
    grouped = {}
    for target in targets:
        parts = target.split(':')
        if len(parts) != 4 or not all((value.isdecimal() for value in parts[2:])):
            raise StageContractError('REDACTED_1404')
        slot, event_id = parts[:2]
        if slot not in copies:
            raise StageContractError('REDACTED_1405')
        grouped.setdefault((slot, event_id), []).append((int(parts[2]), int(parts[3])))
    changes = []
    for (slot, event_id), ranges in grouped.items():
        node = _canonical_voice_nodes(copies[slot]).get(event_id, {})
        text = str(node.get('final_text', ''))
        ranges.sort()
        if node.get('kind') != 'original' or not ranges or any((not 0 <= start < end <= len(text) for start, end in ranges)) or any((left[1] > right[0] for left, right in zip(ranges, ranges[1:]))):
            raise StageContractError('REDACTED_1406')
        event = registry.get(node.get('source_event_id'), {})
        selected = node.get('selected_text_unit_ids', [])
        if not isinstance(selected, list) or not selected or any((not isinstance(value, str) for value in selected)):
            raise StageContractError('REDACTED_1407')
        selected_set = set(selected)
        units = [row for row in event.get('dialogue_units', []) if row['unit_id'] in selected_set]
        if [row['unit_id'] for row in units] != selected or ''.join((row['text'] for row in units)).rstrip() != text:
            raise StageContractError('REDACTED_1407')
        cursor, addressed = (0, [])
        for unit in units:
            end = min(cursor + len(unit['text']), len(text))
            addressed.append((cursor, end, unit))
            cursor = end
        boundaries = {0, len(text)} | {start for start, _, _ in addressed} | {end for _, end, _ in addressed}
        if any((start not in boundaries or end not in boundaries for start, end in ranges)):
            raise StageContractError('REDACTED_1408')
        kept = [(start, end, unit) for start, end, unit in addressed if not any((left <= start and end <= right for left, right in ranges))]
        final_text = ''.join((text[start:end] for start, end, _ in kept))
        if len(kept) == len(units):
            raise StageContractError('REDACTED_1409')
        if not kept and len(_canonical_voice_nodes(copies[slot])) <= 1:
            raise StageContractError('REDACTED_1410')
        if ''.join(node.get('caption_units', [])) != text:
            raise StageContractError('REDACTED_1411')
        changes.append({'slot': slot, 'event_id': event_id, 'source_event_id': node['source_event_id'], 'original_text': text, 'final_text': final_text, 'operation_id': operation_id, 'original_text_unit_ids': selected, 'selected_text_unit_ids': [unit['unit_id'] for _, _, unit in kept], 'delete_ranges': [{'start': start, 'end': end, 'text': text[start:end]} for start, end in ranges], 'retained_character_start': kept[0][0] if kept else None, 'transcript_character_start': kept[0][2]['transcript_character_start'] if kept else None, 'user_quote': user_quote})
    if {row['slot'] for row in changes} != set(slots):
        raise StageContractError('REDACTED_1412')
    baseline_path = _copy_revision_baseline_path(package_root, operation_id)
    baseline = {'operation_id': operation_id, 'package_root': str(package_root.resolve()), 'copies': copies, 'changes': changes, 'retained_audio_identities': {str((package_root / beat['audio_path']).resolve()): _file_state(package_root / beat['audio_path']) for document in copies.values() for beat in document.get('beats', []) if beat.get('voice_mode') == 'tts'}, 'materials_identity': _file_state(materials_path), 'story_identities': {slot: _file_state(path) for slot, path in _story_paths(package_root, slots).items()}}
    if baseline_path.exists() and read_json(baseline_path) != baseline:
        raise StageContractError('REDACTED_1413')
    write_json_batch({baseline_path: baseline}, allowed_root=package_root / 'REDACTED_1301')
    return {'targets': list(targets), 'operation_id': operation_id, 'baseline_path': str(baseline_path), 'baseline_identity': _file_state(baseline_path)}

def _apply_original_deletion_modification(package_root, slots):
    operation = current_operation_for_package(package_root)
    revision = operation.get('revision_context', {}).get('original_deletions')
    if operation.get('kind') != 'copy' or not isinstance(revision, dict):
        return None
    if not set(slots) <= set(operation.get('scope_slots', [])):
        raise StageContractError('REDACTED_1414')
    operation_id = str(operation['operation_id'])
    path = _copy_revision_baseline_path(package_root, operation_id)
    if revision.get('operation_id') != operation_id or Path(revision.get('baseline_path', '')).resolve() != path.resolve() or _file_state(path) != revision.get('baseline_identity'):
        raise StageContractError('REDACTED_1415')
    baseline = read_json(path)
    if baseline.get('operation_id') != operation_id or baseline.get('package_root') != str(package_root.resolve()) or baseline.get('materials_identity') != _file_state(package_root / 'REDACTED_1297' / 'materials.json') or any((_file_state(Path(audio_path)) != identity for audio_path, identity in baseline['retained_audio_identities'].items())) or any((_file_state(_story_paths(package_root, [slot])[slot]) != identity for slot, identity in baseline['story_identities'].items())):
        raise StageContractError('REDACTED_1416')
    prepared = {slot: copy_module.deepcopy(baseline['copies'][slot]) for slot in slots}
    omitted_original_by_slot = {slot: set() for slot in slots}
    for change in baseline['changes']:
        slot = change['slot']
        if slot not in prepared:
            continue
        document = prepared[slot]
        node = _canonical_voice_nodes(document)[change['event_id']]
        if node['final_text'] != change['original_text'] or node.get('source_event_id') != change['source_event_id']:
            raise StageContractError('REDACTED_1417')
        captions, cursor = ([], 0)
        for caption in node['caption_units']:
            kept = ''.join((char for offset, char in enumerate(caption, start=cursor) if not any((row['start'] <= offset < row['end'] for row in change['delete_ranges']))))
            cursor += len(caption)
            if kept:
                captions.append(kept)
        if ''.join(captions) != change['final_text']:
            raise StageContractError('REDACTED_1418')
        if not change['final_text']:
            omitted_original_by_slot[slot].add(change['event_id'])
            old_beat_indices = {row.get('event_id'): index for index, row in enumerate(document['beats'])}
            document['resolved_voice_sequence'] = [row for row in document['resolved_voice_sequence'] if row.get('event_id') != change['event_id']]
            document['beats'] = [row for row in document['beats'] if row.get('event_id') != change['event_id']]
            if not document['resolved_voice_sequence']:
                raise StageContractError('REDACTED_1419')
            for index, row in enumerate(document['resolved_voice_sequence'], 1):
                row['sequence_index'] = index
            new_beat_indices = {row.get('event_id'): index for index, row in enumerate(document['beats'])}
            document['overlays'] = [{**overlay, 'beat_index': new_beat_indices[event_id]} for event_id, old_index in old_beat_indices.items() if event_id in new_beat_indices for overlay in document.get('overlays', []) if overlay.get('beat_index') == old_index]
            document['script'] = ''.join((row['final_text'] for row in document['resolved_voice_sequence']))
            document.pop('workflow_rejection', None)
            continue
        previous_onset = node.pop('original_onset_edit', None)
        if change['retained_character_start']:
            node['original_onset_edit'] = {'slot': slot, 'event_id': change['event_id'], 'source_event_id': change['source_event_id'], 'original_text': change['original_text'], 'final_text': change['final_text'], 'user_quote': change['user_quote'], 'removed_prefix': change['original_text'][:change['retained_character_start']], 'transcript_character_start': change['transcript_character_start']}
        elif previous_onset:
            node['original_onset_edit'] = {**previous_onset, 'final_text': change['final_text']}
        node.update(final_text=change['final_text'], caption_units=captions, decision='trim_original', selected_text_unit_ids=list(change['selected_text_unit_ids']), original_text_edit=copy_module.deepcopy(change))
        node.pop('selected_text_character_span', None)
        beat = next((row for row in document['beats'] if row['event_id'] == change['event_id']))
        beat.update(text=node['final_text'], caption_units=list(captions))
        beat.pop('subtitle_units', None)
        document.pop('workflow_rejection', None)
        document['script'] = ''.join((row['final_text'] for row in document['resolved_voice_sequence']))
    for slot, omitted_original in omitted_original_by_slot.items():
        if not omitted_original:
            continue
        document = prepared[slot]
        previous = document.get('REDACTED_1384', {})
        document['REDACTED_1384'] = {'omitted_tts_event_ids': list(previous.get('omitted_tts_event_ids', [])), 'omitted_original_event_ids': sorted(set(previous.get('omitted_original_event_ids', [])) | omitted_original), 'tts_event_sources': copy_module.deepcopy(previous.get('tts_event_sources', {})), 'contract_version': COPY_REVISION_CONTRACT_VERSION, 'operation_id': operation_id, 'instruction': str(operation.get('user_text', '')).strip(), 'baseline': copy_module.deepcopy(revision['baseline_identity']), 'creative_user_quotes': list(operation.get('creative_user_quotes', [])), 'creative_reference_quotes': list(operation.get('creative_reference_quotes', []))}
    return prepared

def prepare_original_onset_modification(package_root: Path, package_name: str, slots: list[str], targets: list[str], user_quote: str) -> dict[str, Any]:
    draft_path = package_root / 'REDACTED_1301' / 'copy-draft.json'
    copies = load_stage_bundle(draft_path, phase=PHASE, package_root=package_root, package_name=package_name, slots=slots, allow_slot_superset=True)
    materials = read_json(package_root / 'REDACTED_1297' / 'materials.json')
    registry = {row['source_event_id']: row for row in creative_authoring.compile_dialogue_registry(package_root, materials)}
    changes = []
    seen = set()
    for target in targets:
        parts = target.split(':')
        if len(parts) != 3 or not parts[2].isdigit():
            raise StageContractError('REDACTED_1420')
        slot, event_id, count_text = parts
        count = int(count_text)
        if slot not in copies or (slot, event_id) in seen:
            raise StageContractError('REDACTED_1421')
        seen.add((slot, event_id))
        node = _canonical_voice_nodes(copies[slot]).get(event_id, {})
        text = str(node.get('final_text', ''))
        boundary_mode = original_onset_boundary_mode(user_quote) if count == 0 else None
        effective_start_only = bool(count == 0 and boundary_mode)
        if node.get('kind') != 'original' or not 0 <= count < len(text) or (count == 0 and (not effective_start_only)):
            raise StageContractError('REDACTED_1422')
        event = registry.get(node.get('source_event_id'), {})
        selected = set(node.get('selected_text_unit_ids', []))
        units = [row for row in event.get('dialogue_units', []) if row['unit_id'] in selected]
        if not units or ''.join((row['text'] for row in units)).rstrip() != text:
            raise StageContractError('REDACTED_1423')
        body_start = int(units[0]['transcript_character_start']) + count
        if not any((row['transcript_character_start'] == body_start for row in units)):
            raise StageContractError('REDACTED_1424')
        changes.append({'slot': slot, 'event_id': event_id, 'source_event_id': node['source_event_id'], 'original_text': text, 'removed_prefix': text[:count], 'final_text': text[count:], 'transcript_character_start': body_start, 'user_quote': user_quote, **({'boundary_mode': boundary_mode} if effective_start_only else {})})
    return {'targets': list(targets), 'draft_identity': _file_state(draft_path), 'changes': changes}

def _apply_original_onset_modification(package_root: Path, bundle_path: Path, copies: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    operation = current_operation_for_package(package_root)
    revision = operation.get('revision_context', {}).get('original_onsets')
    if operation.get('kind') != 'copy' or not isinstance(revision, dict):
        return copies
    if _file_state(bundle_path) != revision.get('draft_identity'):
        raise StageContractError('REDACTED_1425')
    prepared = copy_module.deepcopy(copies)
    for change in revision['changes']:
        slot = change['slot']
        if slot not in prepared:
            continue
        document = prepared[slot]
        node = _canonical_voice_nodes(document).get(change['event_id'], {})
        if node.get('final_text') != change['original_text'] or node.get('source_event_id') != change['source_event_id']:
            raise StageContractError('REDACTED_1426')
        remaining = len(change['removed_prefix'])
        captions = []
        for caption in node['caption_units']:
            kept = caption[remaining:]
            remaining = max(0, remaining - len(caption))
            if kept:
                captions.append(kept)
        node.update(final_text=change['final_text'], caption_units=captions, decision='trim_original', original_onset_edit=copy_module.deepcopy(change))
        beat = next((row for row in document['beats'] if row['event_id'] == change['event_id']))
        beat.update(text=node['final_text'], caption_units=list(captions))
        beat.pop('subtitle_units', None)
        requirement = document.get('REDACTED_1427', {}).get('current_requirement', {})
        required_by_slot = requirement.get('required_original_quotes', {})
        if isinstance(required_by_slot, dict):
            original_words = ''.join((character for character in change['original_text'] if character.isalnum()))
            required_by_slot[slot] = [change['final_text'] if ''.join((character for character in quote if character.isalnum())) == original_words else quote for quote in required_by_slot.get(slot, [])]
        document['script'] = ''.join((row['final_text'] for row in document['resolved_voice_sequence']))
    return prepared

def _materialize_original_voice_positions(package_root: Path, copies: dict[str, dict[str, Any]], *, event_ids_by_slot: dict[str, set[str]] | None=None) -> dict[str, dict[str, Any]]:
    materials = read_json(package_root / 'REDACTED_1297' / 'materials.json')
    registry = creative_authoring.build_creative_input(package_root, validated_materials=materials, retain_timing=True)['dialogue_events']
    prepared = copy_module.deepcopy(copies)
    boundary_issues: list[str] = []
    for slot, document in prepared.items():
        text_sequence = document.get('resolved_voice_sequence')
        if not isinstance(text_sequence, list) or not text_sequence:
            raise StageContractError('REDACTED_1428')
        requested_events = None if event_ids_by_slot is None else event_ids_by_slot.get(slot, set())
        if requested_events == set():
            continue
        selected_sequence = text_sequence if requested_events is None else [node for node in text_sequence if node.get('event_id') in requested_events]
        if not selected_sequence:
            raise StageContractError('REDACTED_1429')
        try:
            materialized = creative_authoring.materialize_voice_sequence(selected_sequence, registry, package_root=package_root)
        except creative_authoring.VoiceBoundaryError as exc:
            boundary_issues.extend((f'{slot}: {issue}' for issue in exc.issues))
            continue
        for source, target in zip(selected_sequence, materialized, strict=True):
            for field in ('event_id', 'evidence_refs', 'sequence_index'):
                if field in source:
                    target[field] = copy_module.deepcopy(source[field])
            target['position_status'] = 'materialized' if target.get('voice_mode') == 'original' else 'REDACTED_1430'
        if event_ids_by_slot is None:
            document['resolved_voice_sequence'] = materialized
        else:
            resolved = {node['event_id']: node for node in materialized}
            document['resolved_voice_sequence'] = [resolved.get(node['event_id'], node) for node in text_sequence]
    if boundary_issues:
        raise creative_authoring.VoiceBoundaryError(boundary_issues)
    return prepared

def _validate_copy_content(package_root: Path, slots: list[str], stories: dict[str, dict[str, Any]], copies: dict[str, dict[str, Any]], *, draft: bool=True, enforce_current_schema: bool=True) -> None:
    operation = current_operation_for_package(package_root)
    music_slots = [slot for slot in slots if stories[slot].get('editing_route') == 'music_led']
    if music_slots:
        from scripts.aheng_music_led import require_music_route, validate_music_copy
        for slot in music_slots:
            require_music_route(operation, slot)
            validate_music_copy(stories[slot], copies[slot])
        slots = [slot for slot in slots if slot not in music_slots]
        if not slots:
            return
    onset_revision = operation.get('revision_context', {}).get('original_onsets', {})
    onset_changes = onset_revision.get('changes', []) if isinstance(onset_revision, dict) else []
    wrong_schema_slots = [slot for slot in slots if copies[slot].get('schema_version') != _copy_schema_version(stories[slot])]
    if wrong_schema_slots and enforce_current_schema:
        expected_versions = ', '.join((f'{slot}REDACTED_1431{_copy_schema_version(stories[slot])}' for slot in wrong_schema_slots))
        raise StageContractError(f'REDACTED_1432{expected_versions}')
    for slot in slots:
        if copies[slot].get('schema_version') != 6:
            continue
        expected_route = str(stories[slot].get('delivery_story', {}).get('voice_route', '')).strip()
        if copies[slot].get('voice_route') != expected_route:
            raise StageContractError(f'REDACTED_1433{slot}REDACTED_1434')
        if 'REDACTED_1427' in copies[slot]:
            _canonical_voice_nodes(copies[slot])
        required = copies[slot].get('REDACTED_1427', {}).get('current_requirement', {}).get('required_original_quotes', {})
        required_quotes = list(required.get(slot, []))
        for change in onset_changes:
            if not isinstance(change, dict) or change.get('slot') != slot:
                continue
            original_words = ''.join((character for character in str(change.get('original_text', '')) if character.isalnum()))
            required_quotes = [str(change.get('final_text', '')) if ''.join((character for character in quote if character.isalnum())) == original_words else quote for quote in required_quotes]
        assert_required_original_quotes(required_quotes, (node.get('final_text', '') for node in copies[slot].get('resolved_voice_sequence', []) if node.get('kind') == 'original' and node.get('voice_mode') == 'original'), slot)
        script = str(copies[slot].get('script', '')).rstrip()
        sequence = copies[slot].get('resolved_voice_sequence', [])
        final_node = sequence[-1] if isinstance(sequence, list) and sequence else {}
        if re.search('REDACTED_1435', script) is None and (not (isinstance(final_node, dict) and final_node.get('kind') == 'original' and str(final_node.get('final_text', '')).strip() and script.endswith(str(final_node['final_text']).strip()))):
            raise StageContractError(f'{slot}REDACTED_1436')
    for slot in slots:
        if copies[slot].get('schema_version') == 6:
            reference = authoring.primary_reference(stories[slot], load_zigou_corpus)
            if copies[slot].get('reference_input') != reference:
                raise StageContractError('REDACTED_1437')
    provisional = {slot: _provisional_copy(copies[slot]) for slot in slots} if draft else copies
    lint = lint_copy_set([(slot, stories[slot], provisional[slot]) for slot in slots], package_root=package_root)
    if not lint['passed']:
        raise StageContractError('REDACTED_1438' + '\n- '.join(lint['hard_errors']))

def _validate_materialized_sound_outputs(package_root: Path, slots: list[str], copies: dict[str, dict[str, Any]]) -> None:
    for slot in slots:
        document = copies[slot]
        for node in document.get('resolved_voice_sequence', []):
            if not isinstance(node, dict):
                continue
            if node.get('voice_mode') == 'original' and node.get('position_status') != 'materialized':
                raise StageContractError(f'{slot}REDACTED_1439')
            if node.get('voice_mode') == 'original':
                ranges = node.get('source_ranges', [])
                if not ranges or any((int(row.get('source_start_us', -1)) < 0 or int(row.get('source_end_us', -1)) <= int(row.get('source_start_us', -1)) for row in ranges)):
                    raise StageContractError(f'{slot}REDACTED_1440')
                if any((int(row.get('source_end_us', -1)) <= int(row.get('source_start_us', -1)) for row in node.get('text_to_source_mapping', []))):
                    raise StageContractError(f'{slot}REDACTED_1441')
        for beat in document.get('beats', []):
            if not isinstance(beat, dict) or beat.get('voice_mode') != 'tts':
                continue
            audio_path = package_root / str(beat.get('audio_path', ''))
            duration_us = beat.get('audio_duration_us')
            if not audio_path.is_file() or not isinstance(duration_us, int) or duration_us <= 0:
                raise StageContractError(f'{slot}REDACTED_1442')

def _reindex_retained_tts_receipt(package_root: Path, slots: list[str], copies: dict[str, dict[str, Any]]) -> dict[str, Any]:
    receipt_path = package_root / TTS_DIRECTORY / 'podcast_tts_generation.json'
    receipt = read_json(receipt_path) if receipt_path.is_file() else {'nodes': []}
    saved_nodes = [copy_module.deepcopy(row) for row in receipt.get('nodes', []) if isinstance(row, dict)]
    prepared = [row for row in saved_nodes if str(row.get('slot', '')).upper() not in slots]
    for slot in slots:
        slot_nodes = [row for row in saved_nodes if str(row.get('slot', '')).upper() == slot]
        for index, beat in enumerate(copies[slot].get('beats', [])):
            if not isinstance(beat, dict) or beat.get('voice_mode') != 'tts':
                continue
            relative_path = str(beat.get('audio_path', ''))
            audio_path = (package_root / relative_path).resolve()
            duration_us = int(beat.get('audio_duration_us', 0) or 0)
            if not audio_path.is_file() or duration_us <= 0:
                raise StageContractError(f'{slot}REDACTED_1443')
            stat = audio_path.stat()
            matches = [row for row in slot_nodes if str(row.get('path', '')) == relative_path and str(row.get('authored_text', '')) == str(beat.get('text', '')) and (int(row.get('duration_us', -1)) == duration_us) and (int(row.get('bytes', -1)) == stat.st_size) and (int(row.get('modified_ns', -1)) == stat.st_mtime_ns)]
            if len(matches) != 1:
                raise StageContractError(f'{slot}REDACTED_1444')
            prepared.append({**matches[0], 'node': index})
    prepared.sort(key=lambda row: (str(row.get('slot', '')), int(row.get('node', -1))))
    return {**receipt, 'nodes': prepared}

def _without_commit_stamp(document: dict[str, Any]) -> dict[str, Any]:
    value = copy_module.deepcopy(document)
    receipt = value.get('REDACTED_1349')
    if isinstance(receipt, dict):
        receipt.pop('committed_modified_ns', None)
    return value

def _verify_published_copy_documents(paths: dict[str, Path], copies: dict[str, dict[str, Any]]) -> None:
    for slot, path in paths.items():
        written = read_json(path)
        if _without_commit_stamp(written) != _without_commit_stamp(copies[slot]):
            raise StageContractError(f'{slot}REDACTED_1445')

def _verify_published_copies(paths: dict[str, Path], copies: dict[str, dict[str, Any]], receipt_path: Path, receipt: dict[str, Any]) -> None:
    _verify_published_copy_documents(paths, copies)
    if read_json(receipt_path) != receipt:
        raise StageContractError('REDACTED_1446')

def _copy_preview_projection(slots: list[str], stories: dict[str, dict[str, Any]], copies: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for slot in slots:
        source_events = {str(e.get('event_id')): e for e in stories[slot]['writing_context']['event_spine']}
        voice_nodes = {str(node.get('event_id')): node for node in copies[slot].get('resolved_voice_sequence', [])}
        lines = []
        for beat in copies[slot]['beats']:
            event = source_events[str(beat['event_id'])]
            voice_node = voice_nodes.get(str(beat['event_id']), {})
            source_trace = {key: event[key] for key in ('source_id', 'text_status') if key in event}
            if beat['voice_mode'] == 'original':
                source_trace['position_status'] = voice_node.get('position_status', 'pending')
                source_trace['source_ranges'] = copy_module.deepcopy(voice_node.get('source_ranges', []))
            lines.append({'event_id': beat['event_id'], 'voice_mode': beat['voice_mode'], 'text': beat['text'], 'source_trace': source_trace, 'evidence_refs': list(beat['evidence_refs'])})
        result.append({'slot': slot, 'voice_route': copies[slot].get('voice_route'), 'primary_selling_point': str(copies[slot].get('overlays', [{}])[0].get('text', '')) if copies[slot].get('overlays') else '', 'reference_input': copies[slot].get('reference_input'), 'script': copies[slot]['script'], 'lines': lines, 'review_text': '\n'.join(({'original': 'REDACTED_1447', 'tts': 'REDACTED_1448', 'silent': 'REDACTED_1449'}[line['voice_mode']] + line['text'] for line in lines)), 'quality_status': 'REDACTED_1450'})
    return result

def preview_copies(package_root: Path, package_name: str, slots: list[str], bundle_path: Path) -> dict[str, Any]:
    stories = _load_ready_stories(package_root, slots)
    copies = load_stage_bundle(bundle_path, phase=PHASE, package_root=package_root, package_name=package_name, slots=slots, allow_slot_superset=True)
    _validate_copy_content(package_root, slots, stories, copies)
    return {'ok': True, 'phase': PHASE, 'mode': 'validated_read_only_preview', 'items': _copy_preview_projection(slots, stories, copies)}

async def _materialize_tts(package_root: Path, slots: list[str], copies: dict[str, dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    try:
        from scripts import aheng_phase_common as common
    except ImportError:
        import aheng_phase_common as common
    operation = current_operation_for_package(package_root)
    previous_voice = _previous_tts_voice_name(package_root, slots, set(common.TTS_VOICE_PROFILES))
    requirement_text = str(operation.get('user_text', operation.get('instruction', '')))
    existing_dialogue_copy = any((_looks_like_two_voice_dialogue(str(beat.get('text', ''))) for document in copies.values() for beat in document.get('beats', []) if isinstance(beat, dict)))
    requested_dialogue_voices = {name for name in ('REDACTED_1451', 'REDACTED_1452') if name in requirement_text}
    requested_tts_voice = str(operation.get('requested_tts_voice', '')).strip()
    explicit_requirement_voice = None if requested_tts_voice else common._explicit_tts_voice_from_text(requirement_text)
    reference_voice_by_slot: dict[str, str | None] = {}
    for slot in slots:
        reference_sample_id = str(copies[slot].get('reference_sample_id', '')).strip()
        if not reference_sample_id and operation.get('kind') != 'cloud_cut_tts':
            story_path = _story_paths(package_root, [slot])[slot]
            story = read_json(story_path)
            reference_sample_id = str(story.get('delivery_story', {}).get('reference_sample_id', '') or story.get('writing_context', {}).get('reference_story_model', {}).get('source', {}).get('sample_id', '')).strip()
        reference_voice_by_slot[slot] = common.tts_voice_name_for_reference_sample(reference_sample_id)
    routed_voice_by_slot = {slot: reference_voice_by_slot[slot] or common.DEFAULT_TTS_VOICE_NAME for slot in slots}
    global_voice_name: str | None = None
    if requested_tts_voice:
        common.configure_tts_voice(requested_tts_voice)
        global_voice_name = requested_tts_voice
    elif existing_dialogue_copy and requested_dialogue_voices == {'REDACTED_1451', 'REDACTED_1452'}:
        common.configure_tts_voice('REDACTED_1451')
        global_voice_name = 'REDACTED_1451'
    elif explicit_requirement_voice:
        common.configure_tts_voice(explicit_requirement_voice)
        global_voice_name = explicit_requirement_voice
    elif previous_voice and (not any(reference_voice_by_slot.values())):
        common.configure_tts_voice(previous_voice)
        global_voice_name = previous_voice
    else:
        common.configure_tts_voice(routed_voice_by_slot[slots[0]])
    tts_root = package_root / TTS_DIRECTORY
    common.PACKAGE = package_root
    common.TTS_ROOT = tts_root
    receipt_path = tts_root / 'podcast_tts_generation.json'
    existing = read_json(receipt_path) if receipt_path.is_file() else {}
    prior_nodes = {(str(row.get('slot', '')).upper(), int(row.get('node', -1))): row for row in existing.get('nodes', []) if isinstance(row, dict)}
    records = [row for row in existing.get('nodes', []) if isinstance(row, dict) and str(row.get('slot', '')).upper() not in slots]
    prepared = {slot: _bind_draft_sources(copies[slot]) for slot in slots}
    jobs: list[tuple[str, int, str]] = []
    for slot in slots:
        canonical = _canonical_voice_nodes(prepared[slot]) if 'REDACTED_1427' in prepared[slot] else {}
        for index, beat in enumerate(prepared[slot].get('beats', [])):
            if beat.get('voice_mode') != 'tts':
                continue
            node = canonical.get(str(beat.get('event_id', '')))
            text = str(node.get('final_text', '')) if node else str(beat.get('text', ''))
            jobs.append((slot, index, text))
    revision = operation.get('revision_context', {}).get('copy_rework', {})
    requested_regeneration = revision.get('regenerate_tts', []) if revision.get('mode') == 'audio_only' else []
    regeneration = {'operation_id': str(operation.get('operation_id', '')), 'targets': [row for row in requested_regeneration if row.get('slot') in slots]}
    dialogue_tts = _two_voice_dialogue_requested(requirement_text) or any((_looks_like_two_voice_dialogue(text) for _slot, _index, text in jobs))
    if dialogue_tts and regeneration['targets']:
        raise StageContractError('REDACTED_1453')
    if dialogue_tts:
        generated, dialogue_metadata = await _generate_two_voice_dialogue_jobs(common, jobs)
    elif global_voice_name is None:
        generated_by_job: dict[tuple[str, int], tuple[str, int, float]] = {}
        dialogue_metadata = {}
        for voice_name in dict.fromkeys((routed_voice_by_slot[slot] for slot in slots)):
            common.configure_tts_voice(voice_name)
            voice_jobs = [job for job in jobs if routed_voice_by_slot[job[0]] == voice_name]
            voice_generated = await _generate_tts_jobs_serially(common, voice_jobs, **{'regeneration': regeneration} if regeneration['targets'] else {})
            profile = common.TTS_VOICE_PROFILES[voice_name]
            for job, result in zip(voice_jobs, voice_generated, strict=True):
                generated_by_job[job[0], job[1]] = result
                dialogue_metadata[job[0], job[1]] = {'speaker': voice_name, 'backend': profile['backend']}
        generated = [generated_by_job[slot, index] for slot, index, _text in jobs]
    else:
        generated = await _generate_tts_jobs_serially(common, jobs, **{'regeneration': regeneration} if regeneration['targets'] else {})
        dialogue_metadata = {}
    generated_receipt = read_json(receipt_path) if receipt_path.is_file() else {}
    generated_records = {(str(row.get('slot', '')).upper(), int(row.get('node', -1))): row for row in generated_receipt.get('nodes', []) if isinstance(row, dict)}
    for (slot, index, text), (audio_path, duration_us, speed) in zip(jobs, generated, strict=True):
        beat = prepared[slot]['beats'][index]
        beat['audio_path'] = audio_path
        beat['audio_duration_us'] = duration_us
        metadata = dialogue_metadata.get((slot, index), {})
        beat['speaker'] = str(metadata.get('speaker', common.PODCAST_DISPLAY_NAME))
        beat['tts_backend'] = str(metadata.get('backend', common.PODCAST_BACKEND))
        stat = (package_root / audio_path).stat()
        units = _semantic_units_for_beat(prepared[slot], beat)
        alignment_identity = _tts_alignment_identity((package_root / audio_path).resolve(), text, units, duration_us)
        prior = next((row for (saved_slot, _), row in prior_nodes.items() if saved_slot == slot and row.get('alignment_identity') == alignment_identity), {})
        anchors = copy_module.deepcopy(prior['semantic_time_anchors']) if prior.get('alignment_identity') == alignment_identity and isinstance(prior.get('semantic_time_anchors'), list) and prior['semantic_time_anchors'] else _align_existing_tts_semantic_units((package_root / audio_path).resolve(), text, units, duration_us)
        records.append({'slot': slot, 'node': index, 'speaker': str(metadata.get('speaker', common.PODCAST_DISPLAY_NAME)), 'backend': str(metadata.get('backend', common.PODCAST_BACKEND)), 'authored_text': text, 'visible_chars': common.visible_chars(text), 'duration_us': duration_us, 'chars_per_second': round(speed, 3), 'thought_groups': [text], 'path': audio_path, 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'semantic_time_anchors': anchors, 'alignment_identity': alignment_identity, **({'tts_audio_cleanup': copy_module.deepcopy(generated_records[slot, index]['tts_audio_cleanup'])} if isinstance(generated_records.get((slot, index), {}).get('tts_audio_cleanup'), dict) else {}), **{key: copy_module.deepcopy(generated_records[slot, index][key]) for key in ('regeneration_operation_id', 'superseded_audio', 'generation') if key in generated_records.get((slot, index), {})}})
        _checkpoint_tts_alignment(package_root, records[-1])
    records.sort(key=lambda row: (str(row.get('slot', '')), int(row.get('node', -1))))
    routed_voice_names = list(dict.fromkeys((routed_voice_by_slot[slot] for slot in slots)))
    receipt_voice = {'display_name': 'REDACTED_1454', 'backend': 'multi_voice_dialogue', 'voices': ['REDACTED_1451', 'REDACTED_1452'], 'turn_order': 'alternating_by_line'} if dialogue_tts else {'display_name': common.PODCAST_DISPLAY_NAME, 'speaker': common.PODCAST_SPEAKER, 'resource_id': common.PODCAST_RESOURCE_ID, 'backend': common.PODCAST_BACKEND, 'target_chars_per_second': None if common.PODCAST_BACKEND == 'REDACTED_1361' else common.TARGET_CPS, 'speed_policy': 'natural_trained_voice' if common.PODCAST_BACKEND == 'REDACTED_1361' else 'target_cps'} if global_voice_name is not None or len(routed_voice_names) == 1 else {'display_name': 'REDACTED_1455', 'backend': 'creator_voice_by_slot', 'voices_by_slot': {slot: {'display_name': routed_voice_by_slot[slot], 'speaker': common.TTS_VOICE_PROFILES[routed_voice_by_slot[slot]]['speaker'], 'resource_id': common.TTS_VOICE_PROFILES[routed_voice_by_slot[slot]].get('resource_id', ''), 'backend': common.TTS_VOICE_PROFILES[routed_voice_by_slot[slot]]['backend']} for slot in slots}}
    receipt = {'voice': receipt_voice, 'nodes': records}
    return (prepared, receipt)

async def _generate_tts_jobs_serially(common: Any, jobs: list[tuple[str, int, str]], *, regeneration: dict | None=None) -> list[tuple[str, int, float]]:
    if getattr(common, 'PODCAST_BACKEND', 'sami') == 'REDACTED_1361':
        if jobs:
            release_local_timing_model('medium')
        return await common.make_tts_batch(jobs, **{'regeneration': regeneration} if regeneration else {})
    if regeneration:
        raise StageContractError('REDACTED_1456')
    generated: list[tuple[str, int, float]] = []
    for slot, index, text in jobs:
        generated.append(await common.make_tts(slot, index, text))
    return generated

def _two_voice_dialogue_requested(requirement_text: str) -> bool:
    return bool(re.search('REDACTED_1457', str(requirement_text)))

def _dialogue_turn_lines(text: str) -> list[str]:
    turns = [line.strip() for line in str(text).splitlines() if line.strip()]
    if not turns:
        return []
    if not _looks_like_two_voice_dialogue(text):
        raise StageContractError('REDACTED_1458')
    return turns

def _looks_like_two_voice_dialogue(text: str) -> bool:
    turns = [line.strip() for line in str(text).splitlines() if line.strip()]
    return len(turns) >= 2 and all((re.fullmatch('REDACTED_1459', line) for line in turns))

async def _generate_two_voice_dialogue_jobs(common: Any, jobs: list[tuple[str, int, str]]) -> tuple[list[tuple[str, int, float]], dict[tuple[str, int], dict[str, Any]]]:
    if not jobs:
        return ([], {})
    expanded: list[dict[str, Any]] = []
    turn_number = 0
    for slot, beat, text in jobs:
        for local_index, turn_text in enumerate(_dialogue_turn_lines(text)):
            expanded.append({'slot': slot, 'beat': beat, 'local_index': local_index, 'turn_number': turn_number, 'text': turn_text, 'voice': 'REDACTED_1451' if turn_number % 2 == 0 else 'REDACTED_1452', 'temporary_node': 1000 + turn_number})
            turn_number += 1
    if turn_number < 2:
        raise StageContractError('REDACTED_1460')
    generated_by_turn: dict[int, tuple[str, int, float]] = {}
    for voice_name in ('REDACTED_1451', 'REDACTED_1452'):
        rows = [row for row in expanded if row['voice'] == voice_name]
        common.configure_tts_voice(voice_name)
        generated = await common.make_tts_batch([(row['slot'], row['temporary_node'], row['text']) for row in rows])
        for row, result in zip(rows, generated, strict=True):
            generated_by_turn[row['turn_number']] = result
    outputs: list[tuple[str, int, float]] = []
    metadata: dict[tuple[str, int], dict[str, Any]] = {}
    for slot, beat, text in jobs:
        rows = [row for row in expanded if row['slot'] == slot and row['beat'] == beat]
        inputs = [(common.PACKAGE / generated_by_turn[row['turn_number']][0]).resolve() for row in rows]
        digest = hashlib.sha256(('REDACTED_1461' + text).encode()).hexdigest()[:16]
        target = common.TTS_ROOT / slot / f'{beat:02d}REDACTED_1462{digest}REDACTED_560'
        target.parent.mkdir(parents=True, exist_ok=True)
        command = ['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_1021']
        for path in inputs:
            command.extend(['REDACTED_1015', str(path)])
        if len(inputs) == 1:
            command.extend(['REDACTED_1057', 'REDACTED_1463'])
        else:
            command.extend(['REDACTED_1085', ''.join((f'[{index}REDACTED_1464' for index in range(len(inputs)))) + f'REDACTED_1465{len(inputs)}REDACTED_1466', 'REDACTED_1057', 'REDACTED_1467'])
        command.extend(['REDACTED_1063', 'libopus', 'REDACTED_1468', 'REDACTED_1469', str(target)])
        subprocess.run(command, check=True)
        duration_us = common.probe_duration_us(target)
        speed = common.visible_chars(text) * 1000000 / duration_us
        relative = target.relative_to(common.PACKAGE).as_posix()
        stat = target.stat()
        common._write_tts_receipt([{'slot': slot, 'node': beat, 'authored_text': text, 'path': relative, 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'duration_us': duration_us, 'backend': 'multi_voice_dialogue', 'speaker': 'REDACTED_1454', 'dialogue_turns': [{'index': row['local_index'], 'voice': row['voice'], 'text': row['text']} for row in rows]}])
        outputs.append((relative, duration_us, speed))
        metadata[slot, beat] = {'speaker': 'REDACTED_1454', 'backend': 'multi_voice_dialogue'}
    return (outputs, metadata)

def ensure_existing_tts_alignments(package_root: Path, slot: str, document: dict[str, Any]) -> dict[str, Any]:
    receipt_path = package_root / TTS_DIRECTORY / 'podcast_tts_generation.json'
    receipt = read_json(receipt_path) if receipt_path.is_file() else {'nodes': []}
    records = [copy_module.deepcopy(row) for row in receipt.get('nodes', []) if isinstance(row, dict)]
    changed = False
    for index, beat in enumerate(document.get('beats', [])):
        if not isinstance(beat, dict) or beat.get('voice_mode') != 'tts':
            continue
        audio_path = (package_root / str(beat.get('audio_path', ''))).resolve()
        duration_us = int(beat.get('audio_duration_us', 0) or 0)
        if not audio_path.is_file() or duration_us <= 0:
            raise StageContractError(f'{slot}REDACTED_1470')
        text = str(beat.get('text', ''))
        units = _semantic_units_for_beat(document, beat)
        identity = _tts_alignment_identity(audio_path, text, units, duration_us)
        row = next((value for value in records if str(value.get('slot', '')).upper() == slot and int(value.get('node', -1)) == index), None)
        if row is None:
            row = {'slot': slot, 'node': index}
            records.append(row)
            changed = True
        if row.get('alignment_identity') == identity and row.get('semantic_time_anchors'):
            continue
        row.update({'authored_text': text, 'duration_us': duration_us, 'path': str(beat.get('audio_path', '')), 'bytes': audio_path.stat().st_size, 'modified_ns': audio_path.stat().st_mtime_ns, 'alignment_identity': identity, 'semantic_time_anchors': _align_existing_tts_semantic_units(audio_path, text, units, duration_us)})
        _checkpoint_tts_alignment(package_root, row)
        changed = True
    if changed:
        receipt['nodes'] = records
        write_json_batch({receipt_path: receipt}, allowed_root=package_root)
    return receipt

def prepare_locked_audio_cleanup(package_root: Path, operation: dict[str, Any], slots: list[str], *, regenerate_tts: list[str] | None=None, user_text: str='') -> dict[str, Any]:
    try:
        from scripts import aheng_phase_common as common
        from scripts.content_package_gate import locked_cloud_script_source
        from scripts.aheng_stage_contracts import locked_script_source
    except ImportError:
        import aheng_phase_common as common
        from content_package_gate import locked_cloud_script_source
        from aheng_stage_contracts import locked_script_source
    slot = str(operation.get('target_slot', ''))
    presentation_followup = operation.get('kind') == 'subtitle' and operation.get('revision_context', {}).get('presentation_only') is True
    if operation.get('kind') != 'cloud_cut_tts' and (not presentation_followup) or operation.get('visual_layout') != 'single_track' or operation.get('scope_slots') != [slot] or (slots != [slot]):
        raise StageContractError('REDACTED_1471')
    output = _copy_paths(package_root, [slot])[slot]
    document = assert_current_stage(package_root, 'copy', slot)
    current_identity = _file_state(output)
    locked_identity = operation.get('locked_copy_identity', {})
    presentation_identity_handoff = presentation_followup and str(locked_identity.get('path', '')) == str(current_identity.get('path', ''))
    if locked_identity != current_identity and (not presentation_identity_handoff) or document.get('voice_route') != 'tts_only':
        raise StageContractError('REDACTED_1472')
    source = locked_cloud_script_source(operation)
    if source is not None and locked_script_source(document) != source:
        raise StageContractError('REDACTED_1473')
    regeneration_targets = _audio_regeneration_targets({slot: document}, regenerate_tts or [])
    regenerated_nodes = {row['node'] for row in regeneration_targets}
    receipt = read_json(package_root / TTS_DIRECTORY / 'podcast_tts_generation.json')
    rows = [row for row in receipt.get('nodes', []) if str(row.get('slot', '')).upper() == slot]
    speakers = {row.get('speaker') for row in rows}
    if len(speakers) != 1 or not rows:
        raise StageContractError('REDACTED_1474')
    common.configure_tts_voice(str(next(iter(speakers))))
    if regeneration_targets:
        common.configure_tts_voice_from_text(user_text, fallback_name=common.PODCAST_DISPLAY_NAME)
    if common.PODCAST_BACKEND != 'REDACTED_1361':
        raise StageContractError('REDACTED_1475')
    raw_identities = []
    for index, beat in enumerate(document.get('beats', [])):
        target = (package_root / str(beat.get('audio_path', ''))).resolve()
        if target.parent != (package_root / TTS_DIRECTORY / slot).resolve() or target.suffix != 'REDACTED_560' or (not (target.name == f'{index:02d}REDACTED_560' or any(((package_root / str(row.get('path', ''))).resolve() == target and row.get('authored_text') == beat.get('text') for row in rows)))):
            raise StageContractError('REDACTED_1476')
        raw = target.with_name(target.stem + '_trained.wav')
        if index in regenerated_nodes:
            continue
        if beat.get('voice_mode') != 'tts' or common._reusable_tts_raw({'slot': slot, 'beat': index, 'text': str(beat.get('text', '')), 'raw': raw}, rows) is None:
            raise StageContractError(f'{slot}:{index}REDACTED_1477')
        raw_identities.append(_file_state(raw))
    if not raw_identities and (not regeneration_targets):
        raise StageContractError('REDACTED_1478')
    binding = {'operation_id': operation['operation_id'], 'slot': slot, 'baseline_copy_identity': current_identity, 'speaker': common.PODCAST_DISPLAY_NAME, 'raw_identities': raw_identities, 'cleanup_version': common.TRAINED_TTS_AUDIO_CLEANUP_VERSION}
    if regeneration_targets:
        import uuid
        binding['regeneration'] = {'operation_id': uuid.uuid4().hex, 'targets': regeneration_targets}
        binding['voice_profile'] = copy_module.deepcopy(common.TTS_VOICE_PROFILES[common.PODCAST_DISPLAY_NAME])
    return binding

async def commit_locked_audio_cleanup(package_root: Path, operation: dict[str, Any]) -> dict[str, Any]:
    binding = operation['audio_cleanup_rework']['binding']
    slot = binding['slot']
    output = _copy_paths(package_root, [slot])[slot]
    document = assert_current_stage(package_root, 'copy', slot)
    for identity in binding['raw_identities']:
        if _file_state(Path(identity['path'])) != identity:
            raise StageContractError('REDACTED_1479')
    if _file_state(output) != binding['baseline_copy_identity']:
        if document.get('REDACTED_1480') != binding:
            raise StageContractError('REDACTED_1481')
        _validate_materialized_sound_outputs(package_root, [slot], {slot: document})
        return {'locked_copy_identity': _file_state(output), 'tts_identity': [_file_state((package_root / beat['audio_path']).resolve()) for beat in document['beats']], 'materialization_count': 0, 'audio_cleanup_count': 0, 'reused': True}
    result = await ensure_locked_tts_materialized(package_root, slot, cleanup_rework=binding)
    result['locked_copy_identity'] = _file_state(output)
    return result

async def ensure_locked_tts_materialized(package_root: Path, slot: str, *, cleanup_rework: dict[str, Any] | None=None) -> dict[str, Any]:
    try:
        from scripts import aheng_phase_common as common
    except ImportError:
        import aheng_phase_common as common
    operation = current_operation_for_package(package_root)
    requested_tts_voice = str(operation.get('requested_tts_voice', '')).strip()
    if requested_tts_voice:
        common.configure_tts_voice(requested_tts_voice)
    else:
        common.configure_tts_voice_from_text(str(operation.get('user_text', operation.get('instruction', ''))))
    slot = str(slot).strip().upper()
    copy_path = _copy_paths(package_root, [slot])[slot]
    document = assert_current_stage(package_root, 'copy', slot)
    if cleanup_rework:
        common.configure_tts_voice(str(cleanup_rework['speaker']))
        expected_profile = cleanup_rework.get('voice_profile')
        if expected_profile and common.TTS_VOICE_PROFILES[common.PODCAST_DISPLAY_NAME] != expected_profile:
            raise StageContractError('REDACTED_1482')
    beats = document.get('beats', [])
    if document.get('voice_route') != 'tts_only' or not isinstance(beats, list) or (not beats):
        raise StageContractError(f'{slot}REDACTED_1483')
    missing: list[tuple[int, str]] = []
    for index, beat in enumerate(beats):
        if not isinstance(beat, dict) or beat.get('voice_mode') != 'tts':
            raise StageContractError(f'{slot}REDACTED_1484')
        path = (package_root / str(beat.get('audio_path', ''))).resolve()
        duration = int(beat.get('audio_duration_us', 0) or 0)
        if cleanup_rework or not path.is_file() or duration <= 0:
            missing.append((index, str(beat.get('text', ''))))
    common.PACKAGE = package_root
    common.TTS_ROOT = package_root / TTS_DIRECTORY
    jobs = [(slot, index, text) for index, text in missing]
    if cleanup_rework:
        regeneration = cleanup_rework.get('regeneration')
        generated = await common.make_tts_batch(jobs, **{'regeneration': regeneration} if regeneration else {'reuse_raw_only': True})
    else:
        generated = await _generate_tts_jobs_serially(common, jobs) if jobs else []
    receipt_path = package_root / TTS_DIRECTORY / 'podcast_tts_generation.json'
    existing = read_json(receipt_path) if receipt_path.is_file() else {}
    records = [copy_module.deepcopy(row) for row in existing.get('nodes', []) if isinstance(row, dict) and (not (str(row.get('slot', '')).upper() == slot and int(row.get('node', -1)) in {index for index, _text in missing}))]
    for (index, text), (audio_path, duration_us, speed) in zip(missing, generated, strict=True):
        beat = beats[index]
        beat['audio_path'] = audio_path
        beat['audio_duration_us'] = duration_us
        beat['speaker'] = common.PODCAST_DISPLAY_NAME
        beat['tts_backend'] = common.PODCAST_BACKEND
        state = _file_state((package_root / audio_path).resolve())
        prepared_row = next((value for value in existing.get('nodes', []) if str(value.get('slot', '')).upper() == slot and int(value.get('node', -1)) == index), {})
        records.append({**copy_module.deepcopy(prepared_row), 'slot': slot, 'node': index, 'speaker': common.PODCAST_DISPLAY_NAME, 'backend': common.PODCAST_BACKEND, 'authored_text': text, 'visible_chars': common.visible_chars(text), 'duration_us': duration_us, 'chars_per_second': round(speed, 3), 'thought_groups': [text], 'path': audio_path, 'bytes': state['bytes'], 'modified_ns': state['modified_ns'], **({'tts_audio_cleanup': copy_module.deepcopy(row['tts_audio_cleanup'])} if (row := next((value for value in existing.get('nodes', []) if str(value.get('slot', '')).upper() == slot and int(value.get('node', -1)) == index and (value.get('path') == audio_path) and (value.get('bytes') == state['bytes']) and (value.get('modified_ns') == state['modified_ns'])), {})) and isinstance(row.get('tts_audio_cleanup'), dict) else {})})
    by_node = {int(row.get('node', -1)): row for row in records if str(row.get('slot', '')).upper() == slot}
    for index, beat in enumerate(beats):
        row = by_node.get(index)
        if row is None:
            state = _file_state((package_root / str(beat['audio_path'])).resolve())
            row = {'slot': slot, 'node': index, 'speaker': str(beat.get('speaker', '')), 'backend': str(beat.get('tts_backend', '')), 'authored_text': str(beat.get('text', '')), 'duration_us': int(beat['audio_duration_us']), 'path': str(beat['audio_path']), 'bytes': state['bytes'], 'modified_ns': state['modified_ns']}
            records.append(row)
            by_node[index] = row
        alignment_current = str(row.get('authored_text', '')) == str(beat.get('text', '')) and int(row.get('duration_us', -1)) == int(beat['audio_duration_us']) and (str(row.get('path', '')) == str(beat['audio_path'])) and isinstance(row.get('semantic_time_anchors'), list) and bool(row['semantic_time_anchors']) and (row.get('alignment_identity') == _tts_alignment_identity((package_root / str(beat['audio_path'])).resolve(), str(beat.get('text', '')), _semantic_units_for_beat(document, beat), int(beat['audio_duration_us'])))
        if not alignment_current:
            row.update({'authored_text': str(beat.get('text', '')), 'duration_us': int(beat['audio_duration_us']), 'path': str(beat['audio_path'])})
            row['semantic_time_anchors'] = _align_existing_tts_semantic_units((package_root / str(beat['audio_path'])).resolve(), str(beat.get('text', '')), _semantic_units_for_beat(document, beat), int(beat['audio_duration_us']))
            row['alignment_identity'] = _tts_alignment_identity((package_root / str(beat['audio_path'])).resolve(), str(beat.get('text', '')), _semantic_units_for_beat(document, beat), int(beat['audio_duration_us']))
            _checkpoint_tts_alignment(package_root, row)
    records.sort(key=lambda row: (str(row.get('slot', '')), int(row.get('node', -1))))
    receipt = {'voice': {'display_name': common.PODCAST_DISPLAY_NAME, 'speaker': common.PODCAST_SPEAKER, 'resource_id': common.PODCAST_RESOURCE_ID, 'backend': common.PODCAST_BACKEND, 'target_chars_per_second': None if common.PODCAST_BACKEND == 'REDACTED_1361' else common.TARGET_CPS, 'speed_policy': 'natural_trained_voice' if common.PODCAST_BACKEND == 'REDACTED_1361' else 'target_cps'}, 'nodes': records}
    writes = {receipt_path: receipt}
    if missing:
        if cleanup_rework:
            document['REDACTED_1480'] = copy_module.deepcopy(cleanup_rework)
        writes[copy_path] = document
    write_json_batch(writes, allowed_root=package_root, after_write=(lambda: _verify_published_copies({slot: copy_path}, {slot: document}, receipt_path, receipt)) if missing else None)
    return {'materialization_count': 0 if cleanup_rework else len(missing), 'audio_cleanup_count': len(missing) if cleanup_rework else 0, 'tts_identity': [_file_state((package_root / str(beat['audio_path'])).resolve()) for beat in beats]}

def validate_copies(package_root: Path, slots: list[str], *, prepared_copies: dict[str, dict[str, Any]] | None=None) -> dict[str, dict[str, Any]]:
    try:
        from scripts.aheng_stage_contracts import locked_script_source
    except ImportError:
        from aheng_stage_contracts import locked_script_source
    current = prepared_copies if prepared_copies is not None else {slot: assert_current_stage(package_root, 'copy', slot) for slot in slots}
    if set(current) != set(slots):
        raise StageContractError('REDACTED_1485')
    if all((locked_script_source(document) for document in current.values())):
        for slot, document in current.items():
            locked_copy_execution_context(document)
            for beat in document['beats']:
                if not (package_root / str(beat.get('audio_path', ''))).is_file() or int(beat.get('audio_duration_us', 0)) <= 0:
                    raise StageContractError(f'{slot}REDACTED_1486')
        return current
    stories = _load_ready_stories(package_root, slots)
    paths = _copy_paths(package_root, slots)
    copies = current
    _validate_copy_content(package_root, slots, stories, copies, draft=False, enforce_current_schema=False)
    lint = lint_copy_set([(slot, stories[slot], copies[slot]) for slot in slots], package_root=package_root)
    if not lint['passed']:
        raise StageContractError('REDACTED_1487' + '\n- '.join(lint['hard_errors']))
    for slot in slots:
        validate_audio_candidates(_story_paths(package_root, slots)[slot], paths[slot], stories[slot], copy_document=copies[slot])
    return copies

def load_formal_copy_chain_for_mechanical_update(package_root: Path, slots: list[str], *, prepared_copies: dict[str, dict[str, Any]] | None=None) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    try:
        from scripts.aheng_stage_contracts import locked_script_source
    except ImportError:
        from aheng_stage_contracts import locked_script_source
    copies = prepared_copies if prepared_copies is not None else {slot: assert_current_stage(package_root, 'copy', slot) for slot in slots}
    if set(copies) != set(slots):
        raise StageContractError('REDACTED_1488')
    locked = {slot for slot in slots if locked_script_source(copies[slot])}
    if locked:
        ordinary_slots = [slot for slot in slots if slot not in locked]
        stories, ordinary = load_formal_copy_chain_for_mechanical_update(package_root, ordinary_slots, prepared_copies={slot: copies[slot] for slot in ordinary_slots}) if ordinary_slots else ({}, {})
        validate_copies(package_root, sorted(locked), prepared_copies={slot: copies[slot] for slot in locked})
        stories.update({slot: locked_copy_execution_context(copies[slot]) for slot in locked})
        return (stories, {**ordinary, **{slot: copies[slot] for slot in locked}})
    story_paths = _story_paths(package_root, slots)
    stories: dict[str, dict[str, Any]] = {}
    for slot, path in story_paths.items():
        if not path.is_file():
            raise StageContractError(f'{slot}REDACTED_1489')
        story = read_json(path)
        if story.get('workflow_rejection'):
            raise StageContractError(f'{slot}REDACTED_1490')
        assert_story_voice_spine(story)
        stories[slot] = story
    _validate_copy_content(package_root, slots, stories, copies, draft=False, enforce_current_schema=False)
    copy_paths = _copy_paths(package_root, slots)
    for slot in slots:
        validate_audio_candidates(story_paths[slot], copy_paths[slot], stories[slot])
    return (stories, copies)

def _complete_subtitle_text(instruction: str) -> str | None:
    text = instruction.strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        value = None
    if isinstance(value, dict) and 'subtitle_text' in value:
        if set(value) != {'subtitle_text'} or not isinstance(value['subtitle_text'], str):
            raise StageContractError('REDACTED_1491')
        body = value['subtitle_text']
    else:
        match = re.fullmatch('REDACTED_1492', text)
        if match is None:
            return None
        body = match.group('body')
    body = ''.join((line.strip() for line in body.splitlines())).strip()
    if not body or 'REDACTED_401' in body:
        raise StageContractError('REDACTED_1493')
    return body

def _distribute_subtitle_text(document: dict[str, Any], text: str, *, protected_names=None) -> dict[str, list[str]]:
    try:
        from scripts.commercial_copy import _normalize_text, caption_text_boundaries
    except ImportError:
        from commercial_copy import _normalize_text, caption_text_boundaries
    beats = document.get('beats', [])
    units = [(str(beat['event_id']), str(unit)) for beat in beats for unit in [''.join(beat.get('subtitle_units', beat.get('caption_units', [])))]]
    if not units or len({str(beat['event_id']) for beat in beats}) != len(beats):
        raise StageContractError('REDACTED_1494')
    positions = [index for index, character in enumerate(text) if _normalize_text(character)]
    target = ''.join((text[index] for index in positions))
    count = len(units)
    if len(target) < count:
        raise StageContractError('REDACTED_1495')
    max_chars = len(target)
    boundaries = [0, *positions[1:], len(text)]
    names = list(protected_names if protected_names is not None else document.get('caption_layout', {}).get('names', []))
    word_boundaries = caption_text_boundaries(text, protected_names=names)
    allowed = {index for index, offset in enumerate(boundaries) if offset in word_boundaries}
    source_text = ''.join((_normalize_text(unit) for _event_id, unit in units))
    matches = SequenceMatcher(None, source_text, target, autojunk=False).get_matching_blocks()
    required_ends: dict[int, int] = {}
    source_end = 0
    for index, (event_id, unit) in enumerate(units, start=1):
        source_end += len(_normalize_text(unit))
        if index == count or event_id == units[index][0]:
            continue
        match = next((block for block in matches if block.size >= 2 and block.a <= source_end < block.a + block.size), None)
        if match is not None:
            required_ends[index] = match.b + source_end - match.a
    chunks: dict[tuple[int, int], str | None] = {}

    def valid_chunk(start: int, end: int) -> str | None:
        key = (start, end)
        if key not in chunks:
            raw = text[boundaries[start]:boundaries[end]].strip()
            chunks[key] = raw if _normalize_text(raw) else None
        return chunks[key]
    frontier: dict[int, tuple[int, int, int]] = {0: (0, 0, 0)}
    parents: list[dict[int, int]] = []
    for unit_index, (_event_id, old_text) in enumerate(units):
        source = _normalize_text(old_text)
        next_frontier: dict[int, tuple[int, int, int]] = {}
        parent: dict[int, int] = {}
        remaining = count - unit_index - 1
        for start, score in frontier.items():
            row = list(range(len(source) + 1))
            for end in range(start + 1, min(start + max_chars, len(target)) + 1):
                character = target[end - 1]
                next_row = [end - start]
                for index, old_character in enumerate(source, start=1):
                    next_row.append(min(row[index] + 1, next_row[index - 1] + 1, row[index - 1] + (old_character != character)))
                row = next_row
                if unit_index + 1 in required_ends and end != required_ends[unit_index + 1]:
                    continue
                if end not in allowed or not remaining <= len(target) - end <= remaining * max_chars:
                    continue
                chunk = valid_chunk(start, end)
                if chunk is None:
                    continue
                boundary_penalty = int(end < len(target) and chunk[-1] not in 'REDACTED_1496')
                candidate = (score[0] + row[-1], score[1] + boundary_penalty, score[2] + abs(len(source) - (end - start)))
                if end not in next_frontier or candidate < next_frontier[end]:
                    next_frontier[end], parent[end] = (candidate, start)
        frontier = next_frontier
        parents.append(parent)
    if len(target) not in frontier:
        raise StageContractError('REDACTED_1497')
    assigned: list[str] = []
    end = len(target)
    for parent in reversed(parents):
        start = parent[end]
        assigned.append(str(chunks[start, end]))
        end = start
    assigned.reverse()
    if re.sub('REDACTED_1498', '', ''.join(assigned)) != re.sub('REDACTED_1498', '', text):
        raise StageContractError('REDACTED_1499')
    result: dict[str, list[str]] = {}
    for (event_id, _old), unit in zip(units, assigned, strict=True):
        try:
            from scripts.aheng_direction import _normalize_caption_units
        except ImportError:
            from aheng_direction import _normalize_caption_units
        result[event_id] = _normalize_caption_units([unit], protected_names=names)[0]
    return result

def _subtitle_changes(instruction: str) -> tuple[dict[str, list[str]], list[tuple[str, str]], bool, int | None]:
    text = instruction.strip()
    by_event: dict[str, list[str]] = {}
    replacements: list[tuple[str, str]] = []
    replace_all = any((token in text for token in ('REDACTED_1500', 'REDACTED_1501', 'REDACTED_1502')))
    ordinal_match = re.search('REDACTED_1503', text)
    occurrence_ordinal = int(ordinal_match.group(1)) if ordinal_match else None
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        value = None
    if isinstance(value, dict):
        source = value.get('subtitle_units', value)
        if isinstance(source, dict):
            for event_id, units in source.items():
                if isinstance(units, list) and units and all((isinstance(unit, str) and unit.strip() for unit in units)):
                    by_event[str(event_id).strip()] = [str(unit) for unit in units]
    if not by_event:
        for line in text.splitlines():
            if '=>' not in line:
                continue
            old, new = (part.strip() for part in line.split('=>', 1))
            if old and new:
                replacements.append((old, new))
    if not by_event and (not replacements):
        natural_text = re.sub('REDACTED_1504', '', text).strip()
        natural = re.search('REDACTED_1505', natural_text)
        if natural:
            old = natural.group(1).strip('REDACTED_1506')
            new = natural.group(2).strip('REDACTED_1506')
            if old and new:
                replacements.append((old, new))
    if not by_event and (not replacements):
        raise StageContractError('REDACTED_1507')
    return (by_event, replacements, replace_all, occurrence_ordinal)

def prepare_subtitle_modification(package_root: Path, package_name: str, slots: list[str], instruction: str, *, presentation_only: bool=False) -> dict[str, Any]:
    try:
        from scripts.aheng_stage_contracts import locked_script_source
    except ImportError:
        from aheng_stage_contracts import locked_script_source
    copies = {slot: read_json(_copy_paths(package_root, [slot])[slot]) for slot in slots}
    caption_context = caption_context_for_package(package_root)
    ordinary_slots = [slot for slot in slots if not locked_script_source(copies[slot])]
    stories = _load_ready_stories(package_root, ordinary_slots) if ordinary_slots else {}
    stories.update({slot: locked_copy_execution_context(copies[slot]) for slot in slots if slot not in ordinary_slots})
    complete_text = _complete_subtitle_text(instruction)
    if presentation_only:
        by_event, replacements, replace_all, occurrence_ordinal = ({}, [], False, None)
    elif complete_text is not None:
        if len(slots) != 1:
            raise StageContractError('REDACTED_1508')
        by_event = _distribute_subtitle_text(copies[slots[0]], complete_text, protected_names=caption_context['names'])
        replacements, replace_all, occurrence_ordinal = ([], False, None)
    else:
        by_event, replacements, replace_all, occurrence_ordinal = _subtitle_changes(instruction)
    changed: list[dict[str, Any]] = []
    known_events = {str(beat.get('event_id', '')) for document in copies.values() for beat in document.get('beats', []) if isinstance(beat, dict)}
    unknown_events = sorted(set(by_event) - known_events)
    if unknown_events:
        raise StageContractError(f'REDACTED_1509{unknown_events}')
    occurrences: dict[tuple[str, str], list[tuple[str, str, int, int]]] = {}
    for old, new in replacements:
        matches: list[tuple[str, str, int, int]] = []
        for slot, document in copies.items():
            for beat in document.get('beats', []):
                if not isinstance(beat, dict):
                    continue
                event_id = str(beat.get('event_id', ''))
                spoken_units = [str(value) for value in beat.get('caption_units', [])]
                display_units = [str(value) for value in beat.get('subtitle_units', spoken_units)]
                for index, unit in enumerate(display_units):
                    start = 0
                    while True:
                        position = unit.find(old, start)
                        if position < 0:
                            break
                        matches.append((slot, event_id, index, position))
                        start = position + len(old)
        if not matches:
            raise StageContractError(f'REDACTED_1510{old}')
        if occurrence_ordinal is not None:
            if occurrence_ordinal < 1 or occurrence_ordinal > len(matches):
                raise StageContractError(f'REDACTED_1511{old}REDACTED_1512{len(matches)}REDACTED_1513{occurrence_ordinal}REDACTED_1514')
            matches = [matches[occurrence_ordinal - 1]]
        elif len(matches) > 1 and (not replace_all):
            raise StageContractError(f'REDACTED_1511{old}REDACTED_1515{len(matches)}REDACTED_1516')
        occurrences[old, new] = matches
    for slot, document in copies.items():
        for beat in document.get('beats', []):
            if not isinstance(beat, dict):
                continue
            event_id = str(beat.get('event_id', ''))
            spoken_units = [str(value) for value in beat.get('caption_units', [])]
            display_units = [str(value) for value in beat.get('subtitle_units', spoken_units)]
            if event_id in by_event:
                replacement_units = by_event[event_id]
                display_units = replacement_units
                changed.append({'slot': slot, 'event_id': event_id})
            for old, new in replacements:
                positions_by_index: dict[int, list[int]] = {}
                for match_slot, match_event, index, position in occurrences[old, new]:
                    if match_slot == slot and match_event == event_id:
                        positions_by_index.setdefault(index, []).append(position)
                for index, positions in positions_by_index.items():
                    unit = display_units[index]
                    for position in sorted(positions, reverse=True):
                        if unit[position:position + len(old)] != old:
                            raise StageContractError(f'{slot}/{event_id}REDACTED_1517')
                        unit = unit[:position] + new + unit[position + len(old):]
                    display_units[index] = unit
                    changed.append({'slot': slot, 'event_id': event_id, 'unit_index': index, 'occurrence_positions': sorted(positions), 'from': old, 'to': new})
            if not presentation_only:
                beat['subtitle_units'] = display_units
        if not presentation_only:
            changed_events = {row['event_id'] for row in changed if row['slot'] == slot}
            try:
                from scripts.aheng_direction import _normalize_caption_units
            except ImportError:
                from aheng_direction import _normalize_caption_units
            names = sorted(set(caption_context['names'] + document.get('caption_layout', {}).get('names', [])))
            for beat in document.get('beats', []):
                if beat['event_id'] in changed_events:
                    beat['subtitle_units'] = _normalize_caption_units(beat['subtitle_units'], protected_names=names)[0]
            issues = caption_layout_issues(document, names=names, event_ids=changed_events)
            if issues:
                raise StageContractError('; '.join(issues))
            if document.get('caption_layout') or changed_events == {beat['event_id'] for beat in document['beats']}:
                document['caption_layout'] = {'version': 1, 'names': names}
    if not changed and (not presentation_only):
        raise StageContractError('REDACTED_1518')
    try:
        from scripts.aheng_stage_contracts import locked_script_source
    except ImportError:
        from aheng_stage_contracts import locked_script_source
    ordinary_slots = [slot for slot in slots if not locked_script_source(copies[slot])]
    if ordinary_slots:
        _validate_copy_content(package_root, ordinary_slots, stories, copies, draft=False, enforce_current_schema=False)
    for slot in set(slots) - set(ordinary_slots):
        locked_copy_execution_context(copies[slot])
        for beat in copies[slot]['beats']:
            displayed = beat.get('subtitle_units', beat['caption_units'])
            if not displayed or any((not str(unit).strip() for unit in displayed)):
                raise StageContractError(f'{slot}REDACTED_1519')
    bundle = stage_bundle_template(phase=PHASE, package_root=package_root, package_name=package_name, slots=slots, artifacts=copies)
    for slot in slots:
        bind_stage_inputs(package_root, PHASE, bundle['artifacts'][slot], slot, expected=bundle['workflow_inputs'][slot])
    return {'bundle': bundle, 'changed': changed, 'slots': slots}

def publish_subtitle_modification(package_root: Path, package_name: str, prepared: dict[str, Any]) -> dict[str, Any]:
    slots = normalize_slots(prepared.get('slots', []))
    bundle = prepared.get('bundle')
    if not isinstance(bundle, dict) or not isinstance(bundle.get('artifacts'), dict):
        raise StageContractError('REDACTED_1520')
    paths = _copy_paths(package_root, slots)
    write_json_batch({paths[slot]: bundle['artifacts'][slot] for slot in slots}, allowed_root=package_root / 'REDACTED_1325', after_write=lambda: _verify_published_copy_documents(paths, {slot: bundle['artifacts'][slot] for slot in slots}))
    return {'ok': True, 'phase': PHASE, 'operation': 'subtitle_display_only', 'slots': slots, 'changed': list(prepared.get('changed', [])), 'preserved': ['script', 'spoken_text', 'audio', 'visual_program']}

def _script_delivery_documents(package_root, slots, operation, bundle_path=None):
    try:
        from scripts.content_package_gate import direction_task_binding_for_package
        from scripts.tts_writing_facts import direction_facts_need_refresh
    except ImportError:
        from content_package_gate import direction_task_binding_for_package
        from tts_writing_facts import direction_facts_need_refresh
    if operation.get('delivery_target') != 'script' or not operation.get('operation_id') or (not slots) or (not set(slots) <= set(operation.get('scope_slots', []))):
        raise StageContractError('REDACTED_1521')
    binding = direction_task_binding_for_package(package_root, slot=slots[0])
    task_id = binding['direction_task_id']
    if direction_facts_need_refresh(package_root, task_id):
        raise StageContractError('REDACTED_1522')
    draft_path = bundle_path or package_root / 'REDACTED_1523'
    bundle = read_json(draft_path)
    if operation.get('kind') == 'copy':
        owned = all((bundle.get('artifacts', {}).get(slot, {}).get('REDACTED_1384', {}).get('operation_id') == operation['operation_id'] for slot in slots))
    else:
        owned = bundle.get('operation_id') == operation['operation_id'] and bundle.get('direction_task_id') == task_id
    if not owned:
        raise StageContractError('REDACTED_1524')
    stories = _load_ready_stories(package_root, slots)
    if any((stories[slot].get('direction_task_id') != task_id for slot in slots)):
        raise StageContractError('REDACTED_1525')
    copies = load_stage_bundle(draft_path, phase=PHASE, package_root=package_root, package_name=package_root.name, slots=slots, allow_slot_superset=True)
    _validate_copy_content(package_root, slots, stories, copies)
    draft_identity = {**_file_state(draft_path), 'sha256': hashlib.sha256(draft_path.read_bytes()).hexdigest()}
    for slot, document in copies.items():
        body = {k: v for k, v in document.items() if k != 'REDACTED_1349'}
        document['REDACTED_1349']['script_delivery'] = {'operation_id': operation['operation_id'], 'direction_task_id': task_id, 'draft': draft_identity, 'slot': slot, 'content_sha256': hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()}
    return copies

def script_delivery_evidence(package_root, slots, operation=None):
    operation = operation or current_operation_for_package(package_root)
    copies = _script_delivery_documents(package_root, slots, operation)
    return _script_delivery_readback(package_root, slots, copies)

def _script_delivery_readback(package_root, slots, copies):
    paths = _copy_paths(package_root, slots)
    _verify_published_copy_documents(paths, copies)
    evidence = {}
    for slot, path in paths.items():
        document = assert_current_stage(package_root, 'copy', slot)
        if document['REDACTED_1349'].get('committed_modified_ns') != path.stat().st_mtime_ns:
            raise StageContractError(f'{slot}REDACTED_1526')
        evidence[slot] = {**_file_state(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'REDACTED_1527': document['REDACTED_1349']['script_delivery']}
    return evidence

async def commit_copies(package_root: Path, package_name: str, slots: list[str], bundle_path: Path) -> dict[str, Any]:
    operation = current_operation_for_package(package_root)
    if operation.get('delivery_target') == 'script':
        prepared = _script_delivery_documents(package_root, slots, operation, bundle_path)
        paths = _copy_paths(package_root, slots)
        evidence = {}
        write_json_batch({paths[slot]: prepared[slot] for slot in slots}, allowed_root=package_root, after_write=lambda: evidence.update(_script_delivery_readback(package_root, slots, prepared)))
        if not evidence:
            evidence = _script_delivery_readback(package_root, slots, prepared)
        return {'ok': True, 'phase': PHASE, 'slots': slots, 'delivery_target': 'script', 'outputs': [evidence[slot]['path'] for slot in slots], 'script_delivery': evidence, 'tts_nodes': 0}
    stories = _load_ready_stories(package_root, slots)
    retained = _retained_copy_after_direction_restore(package_root, slots)
    if retained is not None:
        return retained
    copies = _apply_original_deletion_modification(package_root, slots)
    if copies is not None:
        edited_events = {slot: {node['event_id'] for node in document['resolved_voice_sequence'] if node.get('original_text_edit', {}).get('operation_id') == operation['operation_id']} for slot, document in copies.items()}
        copies = _materialize_original_voice_positions(package_root, copies, event_ids_by_slot=edited_events)
        _validate_copy_content(package_root, slots, stories, copies, draft=False)
        _validate_materialized_sound_outputs(package_root, slots, copies)
        paths = _copy_paths(package_root, slots)
        receipt_path = package_root / TTS_DIRECTORY / 'podcast_tts_generation.json'
        receipt = _reindex_retained_tts_receipt(package_root, slots, copies)
        documents = {paths[slot]: copies[slot] for slot in slots}
        documents[receipt_path] = receipt
        write_json_batch(documents, allowed_root=package_root, after_write=lambda: _verify_published_copies(paths, copies, receipt_path, receipt))
        return {'ok': True, 'phase': PHASE, 'slots': slots, 'outputs': [str(paths[slot]) for slot in slots], 'tts_nodes': 0, 'operation': 'registered_original_deletion', 'reused_existing_tts': True}
    copies = load_stage_bundle(bundle_path, phase=PHASE, package_root=package_root, package_name=package_name, slots=slots, allow_slot_superset=True)
    copies = _apply_original_onset_modification(package_root, bundle_path, copies)
    _validate_copy_content(package_root, slots, stories, copies)
    copies = _materialize_original_voice_positions(package_root, copies)
    prepared, receipt = await _materialize_tts(package_root, slots, copies)
    _validate_materialized_sound_outputs(package_root, slots, prepared)
    paths = _copy_paths(package_root, slots)
    receipt_path = package_root / TTS_DIRECTORY / 'podcast_tts_generation.json'
    documents = {paths[slot]: prepared[slot] for slot in slots}
    documents[receipt_path] = receipt
    write_json_batch(documents, allowed_root=package_root, after_write=lambda: _verify_published_copies(paths, prepared, receipt_path, receipt))
    return {'ok': True, 'phase': PHASE, 'slots': slots, 'outputs': [str(paths[slot]) for slot in slots], 'tts_nodes': len(receipt['nodes'])}

def locked_copy_execution_context(document: dict[str, Any]) -> dict[str, Any]:
    issues = caption_layout_issues(document)
    if issues:
        raise StageContractError('; '.join(issues))
    beats = document.get('beats', [])
    voices = document.get('resolved_voice_sequence', [])
    if not beats or len(beats) != len(voices) or document.get('voice_route') != 'tts_only':
        raise StageContractError('REDACTED_1528')
    for beat, voice in zip(beats, voices, strict=True):
        if beat.get('voice_mode') != 'tts' or voice.get('voice_mode') != 'tts' or beat.get('event_id') != voice.get('event_id') or (beat.get('text') != voice.get('final_text')) or (''.join(beat.get('caption_units', [])) != beat.get('text')):
            raise StageContractError('REDACTED_1529')
    if ''.join((row['text'] for row in beats)) != document.get('script'):
        raise StageContractError('REDACTED_1530')
    return {'conversion_mode': 'long_conversion', 'duration_requirement': {'kind': 'none'}, 'writing_context': {'event_spine': [{'event_id': row['event_id'], 'statement': row['text'], 'voice_mode': 'tts'} for row in beats]}, 'delivery_story': {'voice_route': 'tts_only', 'beats': [{'delivery_event_id': row['event_id'], 'origin': 'tts_bridge', 'statement': row['text']} for row in beats]}}

def prepare_locked_script(package_root: Path, slot: str, source: Path, *, replace_existing: bool=False) -> tuple[dict[str, Any], dict[str, Any]]:
    try:
        from scripts.aheng_direction import _normalize_caption_units, script_origin_for_authoring_path
    except ImportError:
        from aheng_direction import _normalize_caption_units, script_origin_for_authoring_path
    source = source.expanduser().resolve()
    output = _copy_paths(package_root, [slot])[slot]
    source_identity = _file_state(source)
    if source.suffix.casefold() in {'REDACTED_535', 'REDACTED_1255'}:
        text = source.read_text(encoding='utf-8-sig').strip()
        if not text:
            raise StageContractError('REDACTED_1531')
        sequence = [{'kind': 'tts_bridge', 'caption_units': [text]}]
        reference_sample_id = None
    else:
        saved = read_json(source)
        if saved.get('workflow_rejection'):
            raise StageContractError('REDACTED_1532')
        request = saved.get('request', {})
        if request.get('output_scope', {}).get('requested_slots') != [slot]:
            raise StageContractError('REDACTED_1533')
        compiled = creative_authoring.compile_writing_result(saved.get('result'), request)
        article = compiled['stories'][0]
        sequence = article['voice_sequence']
        reference_sample_id = article['reference_sample_id']
    if not sequence or any((row.get('kind') != 'tts_bridge' for row in sequence)):
        raise StageContractError('REDACTED_1534')
    if output.is_file():
        saved_current = read_json(output)
        same_source = saved_current.get('script_origin', {}).get('source_path') == str(source)
        source_is_current = any((isinstance(row, dict) and row.get('path') == source_identity['path'] and (row.get('bytes') == source_identity['bytes']) and (row.get('modified_ns') == source_identity['modified_ns']) for row in saved_current.get('REDACTED_1349', {}).get('inputs', [])))
        if same_source and source_is_current:
            current = assert_current_stage(package_root, 'copy', slot)
            validate_copies(package_root, [slot], prepared_copies={slot: current})
            if _file_state(source) != source_identity:
                raise StageContractError('REDACTED_1535')
            return (current, source_identity)
        if same_source and (not replace_existing):
            raise StageContractError('REDACTED_1536')
        if not replace_existing:
            raise StageContractError('REDACTED_1537')
    beats, voices = ([], [])
    caption_context = caption_context_for_package(package_root)
    for index, row in enumerate(sequence):
        captions, _ = _normalize_caption_units(row['caption_units'], protected_names=caption_context['names'])
        text = ''.join(captions)
        if _looks_like_two_voice_dialogue(str(row.get('caption_units', [''])[0])):
            text = str(row['caption_units'][0]).strip()
        event_id = f'{slot}REDACTED_1538{index + 1:02d}'
        beats.append({'beat_index': index, 'event_id': event_id, 'voice_mode': 'tts', 'text': text, 'caption_units': captions, 'evidence_refs': []})
        voices.append({'sequence_index': index + 1, 'event_id': event_id, 'kind': 'tts_bridge', 'voice_mode': 'tts', 'final_text': text, 'caption_units': captions, 'source_event_ids': row.get('supports_source_event_ids', []), 'source_ranges': [], 'text_to_source_mapping': []})
    document = {'schema_version': 6, 'slot': slot, 'voice_route': 'tts_only', 'script': ''.join((row['text'] for row in beats)), 'beats': beats, 'resolved_voice_sequence': voices, 'packaging_owner': 'execution', 'caption_layout': caption_context, 'script_origin': {**script_origin_for_authoring_path('locked_copy_entry'), 'source_path': str(source)}}
    if reference_sample_id is not None:
        document['reference_sample_id'] = reference_sample_id
    _canonical_voice_nodes(document)
    locked_copy_execution_context(document)
    if _file_state(source) != source_identity:
        raise StageContractError('REDACTED_1535')
    return (document, source_identity)

async def commit_locked_script(package_root: Path, slot: str, source: Path, *, expected_source_identity: dict[str, Any] | None=None, existing_tts_identities: list[dict[str, Any]] | None=None, replace_existing: bool=False, operation_id: str='') -> Path:
    source = source.expanduser().resolve()
    document, source_identity = prepare_locked_script(package_root, slot, source, replace_existing=replace_existing)
    if expected_source_identity is not None and source_identity != expected_source_identity:
        raise StageContractError('REDACTED_1539')
    output = _copy_paths(package_root, [slot])[slot]
    current_source = None
    current_document: dict[str, Any] | None = None
    current_document_is_valid = False
    if output.is_file():
        try:
            current_document = assert_current_stage(package_root, 'copy', slot)
            current_document_is_valid = True
        except StageContractError:
            if not replace_existing:
                raise
            current_document = read_json(output)
        current_source = current_document.get('script_origin', {}).get('source_path')
    registered_tts = [dict(value) for value in existing_tts_identities or [] if isinstance(value, dict)]
    if output.is_file() and current_document_is_valid and (current_source == str(source)):
        if not registered_tts:
            return output
        current_tts = [_file_state((package_root / str(beat.get('audio_path', ''))).resolve()) for beat in (current_document or {}).get('beats', []) if isinstance(beat, dict) and beat.get('voice_mode') == 'tts']
        if current_tts == registered_tts:
            return output
    if output.is_file() and (not replace_existing):
        raise StageContractError('REDACTED_1540')
    if registered_tts:
        beats = [row for row in document.get('beats', []) if isinstance(row, dict)]
        if len(registered_tts) != len(beats):
            raise StageContractError('REDACTED_1541')
        package_root = package_root.expanduser().resolve()
        receipt_path = package_root / TTS_DIRECTORY / 'podcast_tts_generation.json'
        receipt = read_json(receipt_path) if receipt_path.is_file() else {'nodes': []}
        previous_slot_nodes = [copy_module.deepcopy(row) for row in receipt.get('nodes', []) if isinstance(row, dict) and str(row.get('slot', '')).upper() == slot]
        nodes = [copy_module.deepcopy(row) for row in receipt.get('nodes', []) if isinstance(row, dict) and str(row.get('slot', '')).upper() != slot]
        try:
            from scripts import aheng_phase_common as common
        except ImportError:
            import aheng_phase_common as common
        for index, (beat, expected_tts) in enumerate(zip(beats, registered_tts, strict=True)):
            audio_path = Path(str(expected_tts.get('path', ''))).expanduser().resolve()
            try:
                relative_audio = audio_path.relative_to(package_root).as_posix()
            except ValueError as exc:
                raise StageContractError('REDACTED_1542') from exc
            if not audio_path.is_file() or _file_state(audio_path) != expected_tts:
                raise StageContractError('REDACTED_1543')
            duration_us = common.probe_duration_us(audio_path)
            if duration_us <= 0:
                raise StageContractError('REDACTED_1544')
            beat['audio_path'] = relative_audio
            beat['audio_duration_us'] = duration_us
            nodes.append({'slot': slot, 'node': index, 'speaker': 'REDACTED_1545', 'backend': 'existing_tts', 'authored_text': str(beat.get('text', '')), 'visible_chars': common.visible_chars(str(beat.get('text', ''))), 'duration_us': duration_us, 'path': relative_audio, 'bytes': expected_tts['bytes'], 'modified_ns': expected_tts['modified_ns']})
        receipt['nodes'] = nodes
        expected = stage_input_identities(package_root, 'copy', slot, consumer_document=document)
        prepared = copy_module.deepcopy(document)
        bind_stage_inputs(package_root, 'copy', prepared, slot, expected=expected)
        _validate_materialized_sound_outputs(package_root, [slot], {slot: prepared})
        writes: dict[Path, Any] = {output: prepared, receipt_path: receipt}
        if output.is_file():
            if not operation_id.strip():
                raise StageContractError('REDACTED_1546')
            writes[package_root / 'REDACTED_1301' / 'operations' / operation_id / 'replaced-copy.json'] = {'schema_version': 1, 'operation_id': operation_id, 'slot': slot, 'copy_identity': _file_state(output), 'copy': read_json(output), 'tts_nodes': previous_slot_nodes}
        write_json_batch(writes, allowed_root=package_root, after_write=lambda: _verify_published_copies({slot: output}, {slot: prepared}, receipt_path, receipt))
        return output
    expected = stage_input_identities(package_root, 'copy', slot, consumer_document=document)
    prepared, tts_receipt = await _materialize_tts(package_root, [slot], {slot: document})
    _validate_materialized_sound_outputs(package_root, [slot], prepared)
    if _file_state(source) != source_identity:
        raise StageContractError('REDACTED_1547')
    bind_stage_inputs(package_root, 'copy', prepared[slot], slot, expected=expected)
    receipt_path = package_root / TTS_DIRECTORY / 'podcast_tts_generation.json'
    write_json_batch({output: prepared[slot], receipt_path: tts_receipt}, allowed_root=package_root, after_write=lambda: _verify_published_copies({slot: output}, prepared, receipt_path, tts_receipt))
    return output

def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='REDACTED_1548')
    parser.add_argument('command', choices=('context', 'preview', 'validate', 'revise', 'commit'))
    parser.add_argument('REDACTED_1549', required=True)
    parser.add_argument('REDACTED_1550')
    parser.add_argument('REDACTED_1551', action='append', default=[])
    parser.add_argument('REDACTED_1552', help='REDACTED_1553')
    parser.add_argument('REDACTED_1554')
    parser.add_argument('REDACTED_1555', type=int, default=1200)
    return parser

async def async_main(argv: list[str] | None=None) -> int:
    args = _parser().parse_args(argv)
    package_root, package_name = resolve_package(args.package_root, args.package_name)
    slots = resolve_dynamic_slots(package_root, args.slot)
    if args.command == 'context':
        result = build_copy_context(package_root, package_name, slots)
    elif args.command == 'preview':
        if not args.input:
            raise StageContractError('REDACTED_1556')
        result = preview_copies(package_root, package_name, slots, Path(args.input))
    elif args.command == 'validate':
        result = {'ok': True, 'phase': PHASE, 'slots': list(validate_copies(package_root, slots))}
    elif args.command == 'revise':
        result = author_copy_revision(package_root, package_name, slots, model=args.model, timeout_seconds=args.timeout_seconds)
    else:
        if not args.input:
            raise StageContractError('REDACTED_1557')
        result = await commit_copies(package_root, package_name, slots, Path(args.input))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0

def main(argv: list[str] | None=None) -> int:
    return asyncio.run(async_main(argv))
if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except creative_authoring.VoiceBoundaryError as exc:
        raise SystemExit(json.dumps({'error': {'code': 'original_voice_boundary_unresolved', 'stage': PHASE, 'repairable': False, 'message': str(exc), 'issues': exc.issues, 'REDACTED_1266': 'REDACTED_1558'}}, ensure_ascii=False)) from exc
    except (StageContractError, ValueError, OSError, KeyError) as exc:
        raise SystemExit(str(exc)) from exc
