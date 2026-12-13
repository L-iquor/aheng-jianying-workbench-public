from __future__ import annotations
try:
    from scripts.aheng_media_reuse import media_reuse_allowed, permitted_slots
    from scripts.aheng_writing_contract import BATCH_CONTENT_TASK
except ImportError:
    from aheng_media_reuse import media_reuse_allowed, permitted_slots
    from aheng_writing_contract import BATCH_CONTENT_TASK
import copy
import json
import os
import re
import tempfile
import time
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Callable, Iterable
try:
    from scripts.material_result_contract import material_contract_projection
except ImportError:
    from material_result_contract import material_contract_projection
STAGE_BUNDLE_VERSION = 1
PROSE_ORIGINAL_BINDING_VERSION = 2
STAGES = ('direction', 'copy', 'execution')
SLOT_PATTERN = re.compile('REDACTED_5552')

class StageContractError(RuntimeError):
    pass

def assert_required_original_quotes(quotes: Iterable[str], original_texts: Iterable[str], slot: str) -> None:
    if not quotes:
        return
    texts = [''.join((char for char in text if char.isalnum())) for text in original_texts]
    missing = [quote for quote in quotes if not any((''.join((char for char in quote if char.isalnum())) in text for text in texts))]
    if missing:
        raise StageContractError(f"{slot}REDACTED_5553{'REDACTED_191'.join(missing)}REDACTED_5554")

def optional_saved_object(record: dict[str, Any], key: str) -> dict[str, Any]:
    value = record.get(key)
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise StageContractError(f'REDACTED_5555{key}REDACTED_5556{type(value).__name__}')
    return value

def saved_visual_packaging_pairs(record):
    pending = optional_saved_object(record, 'pending_arrangement_input')
    return [(record.get('semantic_request', {}), record.get('result', {}).get('slot_packaging', {})), (pending.get('semantic_request', {}), pending.get('retained_packaging', {})), (pending.get('semantic_request', {}), record.get('semantic_matching', {}).get('raw_result', {}).get('slot_packaging', {}))]
WORKFLOW_STAGES = ('materials', 'source_story', 'direction', 'copy', 'execution')

def compile_task_category(conversion_mode: str) -> str:
    mode = str(conversion_mode).strip()
    if mode in {'long_conversion', 'real_voice_short_conversion', 'one_take_quick', 'no_narration_reference'}:
        return 'REDACTED_5557'
    raise StageContractError(f"REDACTED_5558{mode or 'REDACTED_2799'}")

def original_voice_spine_contract(conversion_mode: str) -> dict[str, Any]:
    if conversion_mode != 'real_voice_short_conversion':
        return {}
    return {'minimum_non_cta_original_events': 2, 'counting_unit': 'source_event_id'}

def assert_original_event_minimum(source_event_ids: Iterable[str], conversion_mode: str, minimum_override: int | None=None) -> None:
    contract = original_voice_spine_contract(conversion_mode)
    default_minimum = contract.get('minimum_non_cta_original_events', 0)
    minimum = default_minimum if minimum_override is None else minimum_override
    if isinstance(minimum, bool) or not isinstance(minimum, int) or minimum < 0 or (minimum > default_minimum):
        raise StageContractError('REDACTED_5559')
    actual = len({str(value).strip() for value in source_event_ids if str(value).strip()})
    if actual < minimum:
        raise StageContractError(f'{conversion_mode}REDACTED_5560{minimum}REDACTED_5561{actual}REDACTED_5562')

def complete_original_event_ids(materials: dict[str, Any]) -> set[str]:
    try:
        from scripts.aheng_speech_events import resolve_segment_text
    except ImportError:
        from aheng_speech_events import resolve_segment_text
    result: set[str] = set()
    for material in materials.get('materials', []):
        review = material.get('speech_extraction_review', {})
        if not (review.get('extraction_complete') is True and review.get('semantic_review_scope') == 'complete' and (review.get('user_listening_required_at_acceptance') is True)):
            continue
        source = str(material.get('file', '')).replace('\\', '/')
        for segment in review.get('segments', []):
            resolved = resolve_segment_text(segment, review=review)
            if segment.get('availability') == 'usable' and resolved['current_text']:
                result.add(f"REDACTED_1953{source}::{segment['speech_segment_id']}")
    for claim in materials.get('story_claims', []):
        if claim.get('event_type') != 'speech_action':
            continue
        review = claim.get('audio_edit_review', {})
        if not isinstance(review, dict):
            continue
        complete = review.get('spoken_content_complete') is True or (review.get('review_method') == 'asr_vad_guarded' and review.get('editing_policy') == 'whole_guarded_segment_only' and (review.get('removed_ranges') in (None, [])) and (review.get('user_listening_required_at_acceptance') is True)) or (review.get('review_method') == 'user_listening_correction' and review.get('user_listened') is True and (review.get('editing_policy') == 'user_corrected_range') and isinstance(review.get('retained_ranges'), list) and bool(review['retained_ranges']))
        if complete:
            semantic_events = claim.get('semantic_events')
            if isinstance(semantic_events, list) and semantic_events:
                result.update((str(row.get('source_event_id', '')) for row in semantic_events))
            else:
                result.add(str(claim.get('candidate_id', '')))
    return result - {''}

def assert_story_voice_spine(story: dict[str, Any], *, materials: dict[str, Any] | None=None) -> None:
    delivery_story = story.get('delivery_story', {})
    beats = delivery_story.get('beats', [])
    if not isinstance(beats, list) or not beats:
        raise StageContractError('REDACTED_5563')
    if str(delivery_story.get('voice_route', '')) == 'tts_only':
        if any((beat.get('origin') == 'original' for beat in beats)):
            raise StageContractError('REDACTED_5564')
        return
    mode = str(story.get('conversion_mode', ''))
    if not original_voice_spine_contract(mode):
        return
    if story.get('category', compile_task_category(mode)) != 'REDACTED_5565':
        raise StageContractError('REDACTED_5566')
    original_ids: set[str] = set()
    for beat in beats:
        if beat.get('origin') != 'original':
            continue
        function = str(beat.get('story_function_id', ''))
        if function in {'cta', 'original_cta', 'tts_cta'} or function.startswith('cta_'):
            continue
        identity = str(beat.get('source_event_id', '')).strip()
        if not identity:
            raise StageContractError('REDACTED_5567')
        original_ids.add(identity)
    minimum_override = story.get('minimum_non_cta_original_events')
    assert_original_event_minimum(original_ids, mode, minimum_override)
    if materials is not None:
        eligible = original_ids & complete_original_event_ids(materials)
        try:
            assert_original_event_minimum(eligible, mode, minimum_override)
        except StageContractError as exc:
            raise StageContractError(f'{exc}REDACTED_5568{sorted(original_ids - eligible)}') from exc

def stage_path(root: Path, stage: str, slot: str='A') -> Path:
    if stage not in WORKFLOW_STAGES:
        raise StageContractError(f'REDACTED_5569{stage}')
    slot = normalize_slots([slot])[0]
    return root / {'materials': 'REDACTED_2244', 'source_story': 'REDACTED_5570', 'direction': f'REDACTED_3991{slot}_story.json', 'copy': f'REDACTED_3992{slot}_copy.json', 'execution': f'REDACTED_5571{slot}REDACTED_454'}[stage]

def _without_workflow_metadata(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _without_workflow_metadata(item) for key, item in value.items() if key not in {'REDACTED_1349', 'workflow_inputs', 'workflow_rejection'}}
    if isinstance(value, list):
        return [_without_workflow_metadata(item) for item in value]
    return value

def _slot_ordinal(slot: str) -> int:
    value = 0
    for char in slot:
        if not char.isalpha():
            return 0
        value = value * 26 + ord(char.upper()) - ord('A') + 1
    return max(0, value - 1)

def _material_contract_for(document: dict[str, Any], root: Path | None, *, upstream_documents: dict[tuple[str, str], dict[str, Any]] | None=None, slot: str='A') -> dict[str, Any]:
    explicit = document if isinstance(document, dict) and document else None
    if explicit is None and isinstance(upstream_documents, dict):
        explicit = upstream_documents.get(('materials', slot)) or upstream_documents.get(('materials', 'A'))
    if isinstance(explicit, dict):
        projected = explicit.get('material_contract')
        if isinstance(projected, dict) and (not explicit.get('materials')):
            return projected
        index_data = None
        if isinstance(upstream_documents, dict):
            index_data = upstream_documents.get(('material_index', slot)) or upstream_documents.get(('material_index', 'A'))
        return material_contract_projection(explicit, index_data=index_data if isinstance(index_data, dict) else None).get('material_contract', {})
    if root is None:
        return {}
    try:
        from scripts.material_source import material_consumption_view
    except ImportError:
        from material_source import material_consumption_view
    return material_consumption_view(root).get('material_contract', {})

def _story_material_projection(contract: dict[str, Any], *, event_ids: set[str] | None=None) -> dict[str, Any]:
    events = [row for row in contract.get('speech_events', []) if isinstance(row, dict) and (event_ids is None or str(row.get('source_event_id', '')) in event_ids)]
    source_ids = {str(row.get('source_event_id', '')).removeprefix('REDACTED_1953').split('::', 1)[0] for row in events}
    segment_ids = {str(row.get('speech_segment_id', '')) for row in events}
    return {'voice_policy': copy.deepcopy(contract.get('voice_policy')), 'sources': [{key: copy.deepcopy(row.get(key)) for key in ('source_id', 'content', 'has_human_speech', 'has_person_action')} for row in contract.get('sources', []) if isinstance(row, dict) and (not row.get('generated_visual_approval')) and (not row.get('REDACTED_1786')) and (event_ids is None or str(row.get('source_id', '')) in source_ids)], 'speech_events': [{**{key: copy.deepcopy(row.get(key)) for key in ('source_event_id', 'speech_segment_id', 'current_text', 'text_version', 'speech_role', 'speaker_line_id', 'speaker_gender', 'availability', 'transcription_corrections', 'speech_role_corrections')}, 'text_authority': 'human' if any((token in str(row.get('text_authority', '')) for token in ('human', 'correction'))) else 'machine' if str(row.get('current_text', '')).strip() else 'unresolved', 'semantic_state': 'event_text' if str(row.get('current_text', '')).strip() else 'none'} for row in events], 'story_claims': [{key: copy.deepcopy(row.get(key)) for key in ('candidate_id', 'source_id', 'event_type', 'speech_segment_id', 'spoken_text', 'speech_role', 'speaker_line_id', 'speaker_gender') if key in row} for row in contract.get('story_claims', []) if isinstance(row, dict) and (event_ids is None or str(row.get('speech_segment_id', '')) in segment_ids)]}

def _music_material_projection(value: dict[str, Any], consumer: dict[str, Any] | None) -> dict[str, Any]:
    observed = (consumer or {}).get('music_authoring_decision', {}).get('original_source_actions')
    if not isinstance(observed, dict) or not observed:
        return value
    candidates = [row for row in value.get('visual_candidates', []) if row.get('candidate_id') in observed]
    sources = {row['source_id'] for row in candidates}
    return {**value, 'visual_candidates': candidates, 'sources': [row for row in value.get('sources', []) if row.get('source_id') in sources]}

def _selected_material_projection(value: dict[str, Any], consumer: dict[str, Any] | None) -> dict[str, Any]:
    value = {key: item for key, item in value.items() if key != 'shot_families'}
    selected: set[str] = set()

    def collect(item: Any) -> None:
        if isinstance(item, dict):
            if item.get('visual_candidate_id'):
                selected.add(str(item['visual_candidate_id']))
            for child in item.values():
                collect(child)
        elif isinstance(item, list):
            for child in item:
                collect(child)
    collect((consumer or {}).get('visual_program', {}))
    collect((consumer or {}).get('packaging', {}).get('cover', {}))
    if not selected:
        return value
    candidates = [row for row in value.get('visual_candidates', []) if str(row.get('candidate_id', '')) in selected]
    sources = {str(row.get('source_id', '')).replace('\\', '/').casefold() for row in candidates}
    return {'materials': [row for row in value.get('materials', []) if str(row.get('source_id', '')).replace('\\', '/').casefold() in sources], 'visual_candidates': candidates}

def _time_value_us(row: dict[str, Any], stem: str) -> int | None:
    value = row.get(f'{stem}_us')
    if isinstance(value, int):
        return value
    try:
        return round(float(row.get(stem)) * 1000000)
    except (TypeError, ValueError):
        return None

def _material_index_consumption_projection(value: dict[str, Any]) -> dict[str, Any]:
    relationship_fields = ('speech_role', 'speaker_line_id', 'speaker_gender', 'question_event_id', 'answer_event_id', 'take_id', 'take_relation', 'retake_of', 'repeat_of', 'timing_precision')
    projected: list[dict[str, Any]] = []
    for source in value.get('materials', []):
        if not isinstance(source, dict):
            continue
        semantic = source.get('semantic_transcription_review', {})
        semantic = semantic if isinstance(semantic, dict) else {}
        chunks: list[dict[str, Any]] = []
        for chunk in semantic.get('chunks', []):
            if not isinstance(chunk, dict):
                continue
            start_us = _time_value_us(chunk, 'source_start')
            end_us = _time_value_us(chunk, 'source_end')
            chunks.append({'source_start_us': start_us, 'source_end_us': end_us, 'text': str(chunk.get('text', '')).strip()})
        semantic_projection: dict[str, Any] = {'status': str(semantic.get('status', '')), 'chunks': chunks}
        transcript = str(semantic.get('transcript', '')).strip()
        joined_chunks = ' '.join((str(chunk.get('text', '')).strip() for chunk in chunks if str(chunk.get('text', '')).strip()))
        if not chunks or ' '.join(transcript.split()) != ' '.join(joined_chunks.split()):
            semantic_projection['transcript'] = transcript
        locator = source.get('speech_locator_review', {})
        locator = locator if isinstance(locator, dict) else {}
        locator_rows: list[dict[str, Any]] = []
        for segment in locator.get('segments', []):
            if not isinstance(segment, dict):
                continue
            row = {f'{stem}_us': _time_value_us(segment, stem) for stem in ('detected_speech_start', 'detected_speech_end', 'suggested_source_start', 'suggested_source_end')}
            row['provisional_text'] = str(segment.get('provisional_text', '')).strip()
            row.update({field: copy.deepcopy(segment.get(field)) for field in relationship_fields if segment.get(field) not in (None, '', [])})
            locator_rows.append(row)
        projected.append({'relative_path': str(source.get('relative_path', '')).replace('\\', '/'), 'bytes': source.get('bytes'), 'modified_ns': source.get('modified_ns'), 'duration_us': source.get('duration_us'), 'semantic_transcription': semantic_projection, 'speech_locators': locator_rows})
    projected.sort(key=lambda row: str(row.get('relative_path', '')).casefold())
    return {'materials': projected}

def execution_voice_node_projection(value: Any) -> Any:
    if not isinstance(value, dict):
        return value
    projected = {key: copy.deepcopy(item) for key, item in value.items() if key not in {'aligned_unit_ids', 'selected_text_unit_ids', 'source_ranges', 'text_to_source_mapping'}}
    source_ranges: list[dict[str, Any]] = []
    for source_range in value.get('source_ranges', []):
        if not isinstance(source_range, dict):
            continue
        character_starts = [int(row['transcript_character_start']) for row in source_range.get('transcript_character_ranges', []) if isinstance(row, dict) and isinstance(row.get('transcript_character_start'), int)]
        source_ranges.append({key: copy.deepcopy(source_range.get(key)) for key in ('source_start_us', 'source_end_us', 'text', 'onset_protection', 'first_transcript_character_start') if key in source_range} | ({'first_transcript_character_start': min(character_starts)} if character_starts else {}))
    projected['source_ranges'] = source_ranges
    projected['text_to_source_mapping'] = [{key: copy.deepcopy(row.get(key)) for key in ('transcript_character_start', 'transcript_character_end', 'final_text_start', 'final_text_end', 'source_start_us', 'source_end_us', 'position_precision') if key in row} for row in value.get('text_to_source_mapping', []) if isinstance(row, dict)]
    return projected

def execution_copy_consumption_projection(value: dict[str, Any]) -> dict[str, Any]:
    projected = {key: copy.deepcopy(item) for key, item in value.items() if key not in {'REDACTED_1349', 'workflow_inputs', 'workflow_rejection', 'reference_input', 'REDACTED_1427', 'caption_layout', 'resolved_voice_sequence'}}
    projected['resolved_voice_sequence'] = [execution_voice_node_projection(row) for row in value.get('resolved_voice_sequence', [])]
    return projected

def _consumed_projection(stage: str, parent: str, document: dict[str, Any], slot: str, *, root: Path | None=None, consumer_document: dict[str, Any] | None=None, upstream_documents: dict[tuple[str, str], dict[str, Any]] | None=None) -> Any:
    projected_material_view = parent == 'materials' and isinstance(document, dict) and isinstance(document.get('material_contract'), dict) and (not document.get('materials'))
    clean = document if projected_material_view else _without_workflow_metadata(document)
    if parent == 'source_story' and stage == 'direction':
        stories = [row for row in clean.get('stories', []) if isinstance(row, dict)]
        bound_story_id = ''
        if isinstance(consumer_document, dict):
            delivery_story = consumer_document.get('delivery_story')
            if isinstance(delivery_story, dict):
                bound_story_id = str(delivery_story.get('source_story_id', '')).strip()
        story = next((row for row in stories if bound_story_id and str(row.get('story_id', '')) == bound_story_id), None)
        if bound_story_id and story is None:
            raise StageContractError(f'REDACTED_5572{slot}REDACTED_5573{bound_story_id}')
        if not bound_story_id:
            ordinal = _slot_ordinal(slot)
            story = stories[ordinal] if ordinal < len(stories) else None
        story_id = str(story.get('story_id', '')) if isinstance(story, dict) else ''
        event_ids = {str(value) for value in story.get('ordered_event_ids', [])} if isinstance(story, dict) else set()
        events = [copy.deepcopy(row) for row in clean.get('events', []) if isinstance(row, dict) and str(row.get('source_event_id', '')) in event_ids]
        return {'schema_version': clean.get('schema_version'), 'voice_policy_mode': clean.get('voice_policy_mode'), 'story': copy.deepcopy(story), 'events': events}
    if parent == 'materials' and stage == 'direction':
        contract = _material_contract_for(clean, root, upstream_documents=upstream_documents, slot=slot)
        if (consumer_document or {}).get('editing_route') == 'music_led':
            return _music_material_projection({'sources': [{key: copy.deepcopy(row[key]) for key in ('source_id', 'bytes', 'duration_us', 'modified_ns') if key in row} for row in contract.get('sources', [])], 'visual_candidates': copy.deepcopy(contract.get('visual_candidates', []))}, consumer_document)
        return {'voice_policy': copy.deepcopy(contract.get('voice_policy'))}
    if parent == 'materials' and stage == 'source_story':
        event_ids: set[str] | None = None
        if isinstance(consumer_document, dict):
            candidates = [row for row in consumer_document.get('stories', []) if isinstance(row, dict)]
            event_ids = {str(value) for candidate in candidates for key in ('context_turn_ids', 'ordered_event_ids') for value in candidate.get(key, []) if str(value)}
        return _story_material_projection(_material_contract_for(clean, root, upstream_documents=upstream_documents, slot=slot), event_ids=event_ids)
    if parent == 'materials' and stage == 'execution':
        contract = _material_contract_for(clean, root, upstream_documents=upstream_documents, slot=slot)
        evidence_refs: set[str] = set()
        if root is not None:
            copy_path = stage_path(root, 'copy', slot)
            if copy_path.is_file():
                copy_document = _without_workflow_metadata(read_json(copy_path))
                evidence_refs = {str(ref) for beat in copy_document.get('beats', []) if isinstance(beat, dict) for ref in beat.get('evidence_refs', []) if str(ref)}
        all_candidates = [row for row in contract.get('visual_candidates', []) if isinstance(row, dict)]
        relevant_candidates = [copy.deepcopy(row) for row in all_candidates if not evidence_refs or any((evidence_refs.intersection((str(ref) for ref in support.get('evidence_refs', []) if str(ref))) for support in row.get('evidence_support', []) if isinstance(support, dict)))]
        source_ids = {str(row.get('source_id', '')).replace('\\', '/').casefold() for row in relevant_candidates if str(row.get('source_id', ''))}
        return {'materials': [{key: copy.deepcopy(row.get(key)) for key in ('source_id', 'bytes', 'duration_us') if key in row} for row in contract.get('sources', []) if isinstance(row, dict) and str(row.get('source_id', '')).replace('\\', '/').casefold() in source_ids], 'visual_candidates': relevant_candidates} if not consumer_document else _selected_material_projection({'materials': [{key: copy.deepcopy(row.get(key)) for key in ('source_id', 'bytes', 'duration_us') if key in row} for row in contract.get('sources', []) if isinstance(row, dict)], 'visual_candidates': relevant_candidates}, consumer_document)
    if stage == 'materials' and parent == 'material_index':
        return _material_index_consumption_projection(clean)
    if stage == 'execution' and parent == 'copy':
        return execution_copy_consumption_projection(clean)
    return clean

def _stage_parents(stage: str) -> list[str]:
    return {'materials': ['material_index'], 'source_story': ['materials'], 'direction': ['materials', 'source_story'], 'copy': ['direction'], 'execution': ['copy', 'materials']}[stage]

def _legacy_stage_input_identities(root: Path, stage: str, slot: str='A') -> list[dict[str, Any]]:
    parents = _stage_parents(stage)
    if stage == 'execution':
        parents = ['copy']
    paths = [root / 'REDACTED_2136' if parent == 'material_index' else stage_path(root, parent, slot) for parent in parents]
    identities = []
    for path in paths:
        if not path.is_file():
            raise StageContractError(f'{stage}REDACTED_5574{path}')
        stat = path.stat()
        identities.append({'path': str(path.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns})
    return identities

def locked_script_source(document: dict[str, Any]) -> Path | None:
    origin = document.get('script_origin', {})
    if origin.get('kind') != 'current_requirement_locked' or origin.get('path') != 'locked_copy_entry':
        return None
    if document.get('voice_route') != 'tts_only':
        raise StageContractError('REDACTED_5575')
    source = str(origin.get('source_path', '')).strip()
    if not source:
        raise StageContractError('REDACTED_5576')
    path = Path(source).expanduser().resolve()
    if not path.is_file():
        raise StageContractError(f'REDACTED_5577{path}')
    return path

def stage_input_identities(root: Path, stage: str, slot: str='A', *, consumer_document: dict[str, Any] | None=None, upstream_documents: dict[tuple[str, str], dict[str, Any]] | None=None) -> list[dict[str, Any]]:
    if stage not in WORKFLOW_STAGES:
        raise StageContractError(f'REDACTED_5569{stage}')
    locked_source = locked_script_source(consumer_document or {}) if stage == 'copy' else None
    parents = [] if locked_source else _stage_parents(stage)
    if stage == 'direction' and (consumer_document or {}).get('editing_route') == 'music_led':
        parents = ['materials']
    paths = [root / 'REDACTED_2136' if parent == 'material_index' else stage_path(root, parent, slot) for parent in parents]
    resolved_documents = dict(upstream_documents or {})
    for parent, path in zip(parents, paths, strict=True):
        document = resolved_documents.get((parent, slot))
        if document is None and parent in {'materials', 'material_index', 'source_story'}:
            document = resolved_documents.get((parent, 'A'))
        if document is None and (not path.is_file()):
            raise StageContractError(f'{stage}REDACTED_5574{path}')
        if document is None:
            document = read_json(path)
        resolved_documents[parent, slot] = document
        if parent in {'materials', 'material_index', 'source_story'}:
            resolved_documents.setdefault((parent, 'A'), document)
    if 'materials' in parents and (not any((key[0] == 'material_index' for key in resolved_documents))):
        index_path = root / 'REDACTED_2136'
        if index_path.is_file():
            resolved_documents['material_index', 'A'] = read_json(index_path)
    identities = []
    for parent, path in zip(parents, paths, strict=True):
        document = resolved_documents.get((parent, slot))
        if document is None and parent in {'materials', 'material_index', 'source_story'}:
            document = resolved_documents.get((parent, 'A'))
        identities.append({'path': str(path.resolve()), 'consumes': parent, 'projection': _consumed_projection(stage, parent, document, slot, root=root, consumer_document=consumer_document, upstream_documents=resolved_documents)})
    if locked_source:
        stat = locked_source.stat()
        identities.append({'path': str(locked_source), 'consumes': 'locked_script', 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns})
    return identities

def bind_stage_inputs(root: Path, stage: str, document: dict[str, Any], slot: str='A', *, expected: Any, upstream_documents: dict[tuple[str, str], dict[str, Any]] | None=None) -> None:
    current = stage_input_identities(root, stage, slot, consumer_document=document, upstream_documents=upstream_documents)
    if expected != current and _canonical_recorded_inputs(root, stage, slot, expected, consumer_document=document) != current:
        raise StageContractError(f'{stage}REDACTED_5578')
    document.pop('workflow_rejection', None)
    document['REDACTED_1349'] = {'stage': stage, 'inputs': current}

def _canonical_recorded_inputs(root: Path, stage: str, slot: str, value: Any, *, consumer_document: dict[str, Any] | None=None) -> Any:
    if not isinstance(value, list):
        return value
    normalized: list[Any] = []
    if stage == 'copy' and consumer_document and locked_script_source(consumer_document):
        return [row for row in value if isinstance(row, dict) and row.get('consumes') == 'locked_script']
    for row in value:
        if not isinstance(row, dict) or 'projection' not in row:
            normalized.append(row)
            continue
        parent = str(row.get('consumes', ''))
        projection = row.get('projection')
        if stage == 'direction' and parent == 'materials' and isinstance(projection, dict) and ((consumer_document or {}).get('editing_route') == 'music_led') and ('visual_candidates' in projection) and ('sources' in projection):
            normalized.append({**row, 'projection': _music_material_projection(projection, consumer_document)})
            continue
        if stage == 'execution' and parent == 'materials' and isinstance(projection, dict) and ('visual_candidates' in projection) and ('schema_version' not in projection) and ('material_contract' not in projection):
            normalized.append({**row, 'projection': _selected_material_projection(projection, consumer_document)})
            continue
        if stage == 'direction' and parent == 'source_story' and isinstance(projection, dict):
            semantic_projection = copy.deepcopy(projection)
            for event in semantic_projection.get('events', []):
                if isinstance(event, dict):
                    event.pop('source_start_us', None)
                    event.pop('source_end_us', None)
            normalized.append({'path': row.get('path'), 'consumes': parent, 'projection': semantic_projection})
            continue
        if stage == 'execution' and parent == 'copy' and isinstance(projection, dict):
            normalized.append({'path': row.get('path'), 'consumes': parent, 'projection': execution_copy_consumption_projection(projection)})
            continue
        if not isinstance(projection, dict) or parent not in _stage_parents(stage) or parent not in {'materials', 'material_index'}:
            normalized.append(row)
            continue
        if parent == 'materials' and 'speech_events' in projection and ('sources' in projection) and ('materials' not in projection) and ('material_contract' not in projection):
            if stage == 'source_story':
                event_ids: set[str] | None = None
                if isinstance(consumer_document, dict):
                    event_ids = {str(value) for candidate in consumer_document.get('stories', []) if isinstance(candidate, dict) for key in ('context_turn_ids', 'ordered_event_ids') for value in candidate.get(key, []) if str(value)}
                normalized.append({'path': row.get('path'), 'consumes': parent, 'projection': _story_material_projection(projection, event_ids=event_ids)})
            else:
                normalized.append(row)
            continue
        normalized.append({'path': row.get('path'), 'consumes': parent, 'projection': _consumed_projection(stage, parent, projection, slot, root=None, consumer_document=consumer_document)})
    return normalized

def _consumed_change_details(recorded: Any, current: Any) -> list[str]:

    def event_texts(value: Any) -> dict[str, str]:
        found: dict[str, str] = {}
        if isinstance(value, dict):
            event_id = str(value.get('source_event_id', '')).strip()
            if event_id and ('current_text' in value or 'statement' in value):
                found[event_id] = str(value.get('current_text', value.get('statement', '')))
            for child in value.values():
                found.update(event_texts(child))
        elif isinstance(value, list):
            for child in value:
                found.update(event_texts(child))
        return found
    old_events = event_texts(recorded)
    new_events = event_texts(current)
    changed_events = sorted((event_id for event_id in set(old_events) | set(new_events) if old_events.get(event_id) != new_events.get(event_id)))
    details: list[str] = []
    if changed_events:
        details.append('REDACTED_5579' + ','.join(changed_events))
    return details

def assert_current_stage(root: Path, stage: str, slot: str='A', *, upstream_documents: dict[tuple[str, str], dict[str, Any]] | None=None, allow_packaging_rejection: bool=False) -> dict[str, Any]:
    if stage not in WORKFLOW_STAGES:
        raise StageContractError(f'REDACTED_5569{stage}')

    def supplied_document(name: str) -> dict[str, Any] | None:
        if not isinstance(upstream_documents, dict):
            return None
        keys = [(f'{name}_raw', slot), (name, slot)]
        if name in {'materials', 'material_index', 'source_story'}:
            keys.extend(((f'{name}_raw', 'A'), (name, 'A')))
        return next((value for key in keys if isinstance((value := upstream_documents.get(key)), dict)), None)
    copy_path = stage_path(root, 'copy', slot)
    supplied_copy = supplied_document('copy')
    locked_copy = stage in {'copy', 'execution'} and copy_path.is_file() and bool(locked_script_source(supplied_copy or read_json(copy_path)))
    index = WORKFLOW_STAGES.index(stage)
    for ancestor in WORKFLOW_STAGES[:index]:
        if locked_copy and stage == 'copy':
            continue
        if locked_copy and ancestor in {'source_story', 'direction'}:
            continue
        ancestor_path = stage_path(root, ancestor, slot)
        if not ancestor_path.is_file():
            continue
        ancestor_document = supplied_document(ancestor) or read_json(ancestor_path)
        if ancestor_document.get('workflow_rejection'):
            raise StageContractError(f'{ancestor}REDACTED_5580{stage}REDACTED_5581')
    path = stage_path(root, stage, slot)
    document = supplied_document(stage) or read_json(path)
    rejection = document.get('workflow_rejection')
    allowed_packaging_rejection = bool(allow_packaging_rejection and stage == 'execution' and isinstance(rejection, dict) and (rejection.get('scope_kind') == 'packaging'))
    if rejection and (not allowed_packaging_rejection):
        raise StageContractError(f'{stage}REDACTED_5582{rejection}')
    if stage == 'direction' and document.get('direction_task_id'):
        task_id = str(document['direction_task_id'])
        request_path = root / 'REDACTED_1301' / f'REDACTED_2282{task_id}REDACTED_454'
        if document.get('editing_route') != 'music_led' and document.get('prose_original_binding_version') != PROSE_ORIGINAL_BINDING_VERSION and request_path.is_file():
            request_version = read_json(request_path).get('request', {}).get('contract_version', 0)
            if isinstance(request_version, int) and request_version >= 97:
                raise StageContractError('REDACTED_5583')
    receipt = document.get('REDACTED_1349', {})
    if not isinstance(receipt, dict):
        raise StageContractError(f'{stage}REDACTED_5584')
    if not allowed_packaging_rejection and receipt.get('committed_modified_ns') != path.stat().st_mtime_ns:
        raise StageContractError(f'{stage}REDACTED_5585')
    if 'script_delivery' in receipt:
        from jsonschema import Draft202012Validator
        schema = read_json(Path(__file__).resolve().parents[1] / 'REDACTED_5586')
        errors = [error.message for error in Draft202012Validator(schema['properties']['REDACTED_1349']).iter_errors(receipt)]
        if stage != 'copy':
            errors.append('REDACTED_5587')
        if errors:
            raise StageContractError(f'{slot}REDACTED_5588' + '; '.join(errors))
        delivered = receipt['script_delivery']
        tasks = [row.get('projection', {}).get('direction_task_id') for row in receipt['inputs'] if row.get('consumes') == 'direction']
        if delivered['slot'] != slot or tasks != [delivered['direction_task_id']]:
            raise StageContractError(f'{slot}REDACTED_5589')
    current_inputs = stage_input_identities(root, stage, slot, consumer_document=document, upstream_documents=upstream_documents)
    recorded_inputs = receipt.get('inputs')
    recorded_json = json.dumps(recorded_inputs, ensure_ascii=False, sort_keys=True)
    current_json = json.dumps(current_inputs, ensure_ascii=False, sort_keys=True)
    matching_stage = receipt.get('stage') == stage
    if matching_stage and recorded_json == current_json:
        return document
    canonical_recorded = _canonical_recorded_inputs(root, stage, slot, recorded_inputs, consumer_document=document)
    canonical_json = json.dumps(canonical_recorded, ensure_ascii=False, sort_keys=True)
    if matching_stage and canonical_json == current_json:
        return document
    if matching_stage and (not locked_copy) and (recorded_json == json.dumps(_legacy_stage_input_identities(root, stage, slot), ensure_ascii=False, sort_keys=True)):
        return document
    detail = _consumed_change_details(canonical_recorded, current_inputs)
    suffix = 'REDACTED_1689' + 'REDACTED_1689'.join(detail) if detail else ''
    raise StageContractError(f'{stage}REDACTED_5590{suffix}REDACTED_5591')

def _recorded_inputs_match_current_artifacts(root: Path, stage: str, slot: str, recorded_inputs: Any, current_inputs: list[dict[str, Any]], *, consumer_document: dict[str, Any] | None=None) -> bool:

    def relocated_value(value: Any, old_root: Path, current_root: Path) -> Any:
        if isinstance(value, dict):
            return {key: relocated_value(item, old_root, current_root) for key, item in value.items()}
        if isinstance(value, list):
            return [relocated_value(item, old_root, current_root) for item in value]
        if not isinstance(value, str):
            return value
        normalized = value.replace('\\', '/')
        old_prefix = str(old_root).replace('\\', '/').rstrip('/')
        current_prefix = str(current_root).replace('\\', '/').rstrip('/')
        if normalized.casefold() == old_prefix.casefold():
            return current_prefix
        if normalized.casefold().startswith((old_prefix + '/').casefold()):
            return current_prefix + normalized[len(old_prefix):]
        return value

    def recorded_package_root(recorded: dict[str, Any], current: dict[str, Any]) -> Path:
        recorded_path = Path(str(recorded.get('path', ''))).expanduser()
        current_path = Path(str(current.get('path', ''))).expanduser().resolve()
        try:
            relative = current_path.relative_to(root.resolve())
        except ValueError:
            return root.resolve()
        result = recorded_path
        for _part in relative.parts:
            result = result.parent
        return result
    if not isinstance(recorded_inputs, list):
        return False
    canonical_recorded = _canonical_recorded_inputs(root, stage, slot, recorded_inputs, consumer_document=consumer_document)
    if len(canonical_recorded) != len(current_inputs):
        return False
    for recorded, current in zip(canonical_recorded, current_inputs, strict=True):
        if not isinstance(recorded, dict) or not isinstance(current, dict):
            return False
        if 'projection' in recorded:
            if recorded.get('consumes') != current.get('consumes'):
                return False
            if recorded.get('projection') == current.get('projection'):
                continue
            old_root = recorded_package_root(recorded, current)
            relocated_projection = relocated_value(recorded.get('projection'), old_root, root.resolve())
            if relocated_projection != current.get('projection'):
                return False
            continue
        current_path = Path(str(current.get('path', '')))
        if not current_path.is_file():
            return False
        stat = current_path.stat()
        if recorded.get('bytes') != stat.st_size or recorded.get('modified_ns') != stat.st_mtime_ns:
            return False
    return True

def is_bgm_refresh_operation(operation: dict[str, Any], slots: Iterable[str]) -> bool:
    requested = set(slots)
    return bool(requested and operation.get('kind') == 'finish_delivery' and (operation.get('refresh_bgm') is True) and (requested <= set(operation.get('scope_slots', []))))

def assert_bgm_refresh_plan(root: Path, slot: str, *, require_current_mix: bool=True) -> dict[str, Any]:
    try:
        from scripts.content_package_gate import current_operation_for_package
        from scripts.jianying.plan_builder import _validate_bgm_mix_contract
    except ImportError:
        from content_package_gate import current_operation_for_package
        from jianying.plan_builder import _validate_bgm_mix_contract
    if not is_bgm_refresh_operation(current_operation_for_package(root), [slot]):
        raise StageContractError('REDACTED_3279')
    plan = assert_current_stage(root, 'execution', slot, allow_packaging_rejection=True)
    package = plan.get('package', {})
    if Path(str(package.get('root', ''))).resolve() != root.resolve() or package.get('name') != root.name or package.get('slot') != slot:
        raise StageContractError(f'{slot}REDACTED_5592')
    tracks = plan.get('packaging', {}).get('bgm', [])
    if not tracks:
        raise StageContractError(f'{slot}REDACTED_3280')
    if require_current_mix:
        for track in tracks:
            _validate_bgm_mix_contract(track)
    return plan

def _resolve_bgm_refresh_artifacts(root: Path, slots: list[str], projects: dict[str, Any]) -> dict[str, Any]:
    validated, unfinished = ([], [])
    for slot in slots:
        path = stage_path(root, 'execution', slot)
        try:
            assert_bgm_refresh_plan(root, slot)
            validated.append({'stage': 'execution', 'slot': slot, 'artifact': str(path)})
        except Exception as exc:
            unfinished.append({'stage': 'execution', 'slot': slot, 'artifact': str(path), 'failure': str(exc)})
            continue
        project = projects.get(slot)
        if isinstance(project, dict):
            stat = path.stat()
            expected = {'path': str(path.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
            if project.get('plan') != expected:
                unfinished.append({'stage': 'project_registration', 'slot': slot, 'artifact': str(path), 'reason_code': 'registered_project_plan_changed', 'failure': 'REDACTED_5593'})
    return {'package_root': str(root), 'slots': slots, 'validated_stage_artifacts': validated, 'rebound_stage_artifacts': [], 'rebound_project_artifacts': [], 'registered_projects': copy.deepcopy(projects), 'unfinished': unfinished}

def resolve_current_artifacts(root: Path, slots: Iterable[str], *, registered_projects: dict[str, Any] | None=None) -> dict[str, Any]:
    package_root = Path(root).expanduser().resolve()
    normalized_slots = normalize_slots(slots)
    try:
        from scripts.content_package_gate import current_operation_for_package
    except ImportError:
        from content_package_gate import current_operation_for_package
    try:
        operation = current_operation_for_package(package_root)
    except Exception:
        operation = {}
    if is_bgm_refresh_operation(operation, normalized_slots):
        return _resolve_bgm_refresh_artifacts(package_root, normalized_slots, registered_projects or {})
    rebound: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    validated: list[dict[str, str]] = []
    prior_file_states: dict[Path, dict[str, int]] = {}
    seen_paths: set[Path] = set()
    upstream_documents: dict[tuple[str, str], dict[str, Any]] = {}
    index_path = package_root / 'REDACTED_1301' / 'REDACTED_1954' / 'material_index.json'
    index_document = read_json(index_path) if index_path.is_file() else None
    if isinstance(index_document, dict):
        upstream_documents['material_index', 'A'] = index_document
    materials_path = stage_path(package_root, 'materials', 'A')
    materials_document = read_json(materials_path) if materials_path.is_file() else None
    if isinstance(materials_document, dict):
        upstream_documents['materials_raw', 'A'] = materials_document
        try:
            try:
                from scripts.material_source import material_consumption_view
            except ImportError:
                from material_source import material_consumption_view
            upstream_documents['materials', 'A'] = material_consumption_view(package_root, source_data=materials_document, index_data=index_document)
        except Exception:
            pass
    copy_documents: dict[str, dict[str, Any]] = {}
    for slot in normalized_slots:
        copy_path = stage_path(package_root, 'copy', slot)
        if not copy_path.is_file():
            continue
        document = read_json(copy_path)
        copy_documents[slot] = document
        upstream_documents['copy', slot] = document
    locked_slots = {slot for slot, document in copy_documents.items() if locked_script_source(document)}

    def remember_document(stage: str, slot: str, document: dict[str, Any]) -> None:
        if stage == 'materials':
            upstream_documents['materials_raw', 'A'] = document
            return
        upstream_documents[stage, slot] = document
        if stage == 'source_story':
            upstream_documents[stage, 'A'] = document

    def material_content_current(stage: str, slot: str, path: Path) -> bool:
        if stage != 'materials':
            return True
        try:
            try:
                from scripts.material_source import validate_material_source
            except ImportError:
                from material_source import validate_material_source
            validate_material_source(package_root, path, stage_upstream_documents=upstream_documents)
        except Exception as exc:
            unresolved.append({'stage': stage, 'slot': slot, 'artifact': str(path), 'failure': str(exc)})
            return False
        return True
    for stage in WORKFLOW_STAGES:
        consumers = [slot for slot in normalized_slots if slot not in locked_slots] if stage in {'source_story', 'direction'} else normalized_slots
        stage_slots = consumers[:1] if stage in {'materials', 'source_story'} else consumers
        for slot in stage_slots:
            path = stage_path(package_root, stage, slot)
            if path in seen_paths or not path.is_file():
                continue
            seen_paths.add(path)
            path_stat = path.stat()
            prior_file_states[path] = {'bytes': path_stat.st_size, 'modified_ns': path_stat.st_mtime_ns}
            if stage == 'execution':
                if not (any((row['stage'] == 'materials' for row in validated)) and any((row['stage'] == 'copy' and row['slot'] == slot for row in validated))):
                    unresolved.append({'stage': stage, 'slot': slot, 'artifact': str(path), 'failure': 'REDACTED_5594'})
                    continue
                try:
                    try:
                        from scripts.jianying.plan_builder import load_plan
                    except ImportError:
                        from jianying.plan_builder import load_plan
                    load_plan(path)
                except Exception as exc:
                    unresolved.append({'stage': stage, 'slot': slot, 'artifact': str(path), 'failure': str(exc)})
                    continue
            try:
                current_document = assert_current_stage(package_root, stage, slot, upstream_documents=upstream_documents)
                if stage == 'execution':
                    try:
                        from scripts.aheng_cover import localize_borrowed_cover
                    except ImportError:
                        from aheng_cover import localize_borrowed_cover
                    migrated = copy.deepcopy(current_document)
                    cover_writes = localize_borrowed_cover(package_root, slot, migrated)
                    if cover_writes:
                        cover_writes[path] = migrated
                        write_json_batch(cover_writes, allowed_root=package_root, preserve_modified_ns=True)
                        current_document = migrated
                        remember_document(stage, slot, current_document)
                        assert_current_stage(package_root, stage, slot, upstream_documents=upstream_documents)
                        rebound.append({'stage': stage, 'slot': slot, 'artifact': str(path), 'reason': 'borrowed_cover_location_only'})
                remember_document(stage, slot, current_document)
                if not material_content_current(stage, slot, path):
                    continue
                validated.append({'stage': stage, 'slot': slot, 'artifact': str(path)})
                continue
            except Exception as original_error:
                original_failure = str(original_error)
            try:
                document = upstream_documents.get((stage, slot)) or read_json(path)
                receipt = document.get('REDACTED_1349')
                if document.get('workflow_rejection') or not isinstance(receipt, dict):
                    raise StageContractError('REDACTED_5595')
                if receipt.get('stage') != stage:
                    raise StageContractError('REDACTED_5596')
                if receipt.get('committed_modified_ns') != path.stat().st_mtime_ns:
                    raise StageContractError('REDACTED_5597')
                current_inputs = stage_input_identities(package_root, stage, slot, consumer_document=document, upstream_documents=upstream_documents)
                if not _recorded_inputs_match_current_artifacts(package_root, stage, slot, receipt.get('inputs'), current_inputs, consumer_document=document):
                    raise StageContractError('REDACTED_5598')
                migrated = copy.deepcopy(document)
                migrated['REDACTED_1349']['inputs'] = current_inputs
                write_json_batch({path: migrated}, allowed_root=package_root, preserve_modified_ns=True)
                remember_document(stage, slot, migrated)
                assert_current_stage(package_root, stage, slot, upstream_documents=upstream_documents)
                rebound.append({'stage': stage, 'slot': slot, 'artifact': str(path)})
                if not material_content_current(stage, slot, path):
                    continue
                validated.append({'stage': stage, 'slot': slot, 'artifact': str(path)})
            except Exception as exc:
                unresolved.append({'stage': stage, 'slot': slot, 'artifact': str(path), 'failure': str(exc) or original_failure})
    projects = copy.deepcopy(registered_projects or {})
    project_rebindings: list[dict[str, Any]] = []
    for slot in normalized_slots:
        project = projects.get(slot)
        if not isinstance(project, dict):
            continue
        recorded_plan = project.get('plan')
        current_plan_path = stage_path(package_root, 'execution', slot)
        if not isinstance(recorded_plan, dict) or not current_plan_path.is_file():
            unresolved.append({'stage': 'project_registration', 'slot': slot, 'artifact': str(current_plan_path), 'failure': 'REDACTED_5599'})
            continue
        stat = current_plan_path.stat()
        prior_state = prior_file_states.get(current_plan_path)
        matches_current = recorded_plan.get('bytes') == stat.st_size and recorded_plan.get('modified_ns') == stat.st_mtime_ns
        matches_pre_rebind = bool(prior_state and recorded_plan.get('bytes') == prior_state['bytes'] and (recorded_plan.get('modified_ns') == prior_state['modified_ns']))
        if not (matches_current or matches_pre_rebind):
            unresolved.append({'stage': 'project_registration', 'slot': slot, 'artifact': str(current_plan_path), 'failure': 'REDACTED_5593', 'reason_code': 'registered_project_plan_changed'})
            continue
        current_plan_state = {'path': str(current_plan_path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
        if recorded_plan != current_plan_state:
            project['plan'] = current_plan_state
            project_rebindings.append({'stage': 'project_registration', 'slot': slot, 'artifact': str(current_plan_path)})
    return {'package_root': str(package_root), 'slots': normalized_slots, 'rebound_stage_artifacts': rebound, 'validated_stage_artifacts': validated, 'rebound_project_artifacts': project_rebindings, 'registered_projects': projects, 'unfinished': unresolved}

def rejected_execution_options(record: dict[str, Any], slot: str, rejection: dict[str, Any]) -> dict[str, Any]:
    if rejection.get('scope_kind') == 'packaging':
        return {}
    named = set(rejection.get('visual_option_ids', []))
    if not named:
        named = set(re.findall('REDACTED_5600', str(rejection.get('reason', ''))))
    saved = record.get('content_exclusions', {}).get(slot, {})
    options = copy.deepcopy(saved.get('options', {})) if saved.get('operation_id') == rejection.get('operation_id') else {}
    options.update(copy.deepcopy(rejection.get('excluded_visual_options', {})))
    pending = optional_saved_object(record, 'pending_arrangement_input') or optional_saved_object(record, 'arrangement_input')
    requests = [(pending.get('semantic_request', {}), pending.get('source_identities', {})), (record.get('semantic_request', {}), record.get('source_identities', {}))]
    requests.extend(((row.get('request', {}).get('input', {}), row.get('request', {}).get('sources', {})) for row in record.get('unavailable_requests', [])))
    resolved = set()
    matched_binding_options = optional_saved_object(pending, 'matched_binding_options') or optional_saved_object(pending, 'binding_options')
    source_identities = pending.get('source_identities') or {}
    for row in matched_binding_options.get(slot, []):
        oid = row.get('visual_option_id')
        source_ref = 'REDACTED_3229' + str(row.get('source_id', '')).replace('\\', '/').casefold()
        identity = (source_identities.get('sources') or {}).get(source_ref)
        if oid in named and identity:
            resolved.add(oid)
            options[oid] = {'visual_candidate_id': row['visual_candidate_id'], 'source_identity': copy.deepcopy(identity), 'source_range_us': [row['source_start_us'], row['source_end_us']]}
    for request, identities in requests:
        catalog = request.get('legal_visual_candidate_catalog', {}).get(slot, {})
        candidates = catalog.get('candidates', [])
        if 'candidate_ids' in catalog:
            candidates = [{**request.get('shared_visual_candidates', {}).get(cid, {}), **catalog.get('candidate_overrides', {}).get(cid, {})} for cid in catalog['candidate_ids']]
        for candidate in candidates:
            source_id = candidate.get('source_ref')
            identity = identities.get('sources', {}).get(source_id)
            if not identity:
                continue
            for region in candidate.get('regions', []):
                oid = region.get('visual_option_id')
                if oid in named and oid not in resolved:
                    resolved.add(oid)
                    options[oid] = {'visual_candidate_id': candidate['visual_candidate_id'], 'source_identity': copy.deepcopy(identity), 'source_range_us': copy.deepcopy(region['source_range_us'])}
    return options

def uncommitted_visual_rejection_scope(record, slot, option_ids, operation_id):
    snapshot = optional_saved_object(record, 'pending_arrangement_input') or optional_saved_object(record, 'arrangement_input')
    if record.get('operation_id') not in (None, '', operation_id) or snapshot.get('operation_id') not in (None, '', operation_id):
        raise StageContractError('REDACTED_5601')
    decisions = dict(optional_saved_object(snapshot, 'binding_decisions').get(slot, {}))
    completed = {} if optional_saved_object(record, 'pending_arrangement_input') else record.get('result', {})
    for aid, value in completed.get('slot_visual_decisions', {}).get(slot, {}).items():
        if value.get('selected_shots'):
            decisions[aid] = value
    if optional_saved_object(record, 'pending_arrangement_input') and (not decisions) and (snapshot.get('binding_failure', {}).get('failure_kind') == 'direct_binding_physical_gap'):
        for row in optional_saved_object(snapshot, 'matched_binding_options').get(slot, []):
            if row.get('source_slice_basis', '').startswith('REDACTED_2773'):
                continue
            for aid in row.get('semantic_anchor_ids', []):
                decisions.setdefault(aid, {'selected_shots': []})['selected_shots'].append({'visual_option_id': row['visual_option_id']})
    used = {shot['visual_option_id'] for row in decisions.values() for shot in row.get('selected_shots', [])}
    requested = set(option_ids)
    if not requested or requested - used:
        raise StageContractError('REDACTED_5602' + str(sorted(requested - used)))
    resolved = rejected_execution_options(record, slot, {'operation_id': operation_id, 'visual_option_ids': sorted(used), 'reason': ''})
    if used - resolved.keys():
        raise StageContractError('REDACTED_5603')
    targets = {oid: resolved[oid] for oid in requested}

    def overlaps(a, b):
        return a['source_identity'] == b['source_identity'] and max(a['source_range_us'][0], b['source_range_us'][0]) < min(a['source_range_us'][1], b['source_range_us'][1])
    anchors = [aid for aid, row in decisions.items() if any((overlaps(resolved[shot['visual_option_id']], target) for shot in row.get('selected_shots', []) for target in targets.values()))]
    return {'scope_kind': 'uncommitted_visual_options', 'anchor_ids': sorted(anchors), 'visual_option_ids': sorted(requested), 'excluded_visual_options': targets}

def uncommitted_empty_visual_anchor_scope(record, slot, anchor_ids, operation_id):
    pending = optional_saved_object(record, 'pending_arrangement_input')
    if record.get('operation_id') not in (None, '', operation_id) or pending.get('operation_id') not in (None, '', operation_id):
        raise StageContractError('REDACTED_5604')
    requested = {str(value).strip() for value in anchor_ids if str(value).strip()}
    if not requested:
        raise StageContractError('REDACTED_5605')
    failure = optional_saved_object(pending, 'binding_failure')
    gaps = optional_saved_object(optional_saved_object(failure, 'local_visual_gaps'), slot)
    if requested - gaps.keys():
        raise StageContractError('REDACTED_5606' + str(sorted(requested - gaps.keys())))
    decisions = optional_saved_object(pending, 'binding_decisions').get(slot, {})
    selected = {aid for aid, value in decisions.items() if isinstance(value, dict) and value.get('selected_shots')}
    if requested & selected:
        raise StageContractError('REDACTED_5607' + str(sorted(requested & selected)))
    return {'scope_kind': 'uncommitted_empty_visual_anchors', 'anchor_ids': sorted(requested), 'visual_option_ids': [], 'excluded_visual_options': {}}

def uncommitted_selected_visual_anchor_scope(record, slot, anchor_ids, operation_id):
    pending = optional_saved_object(record, 'pending_arrangement_input')
    if record.get('operation_id') not in (None, '', operation_id) or pending.get('operation_id') not in (None, '', operation_id):
        raise StageContractError('REDACTED_5608')
    requested = {str(value).strip() for value in anchor_ids if str(value).strip()}
    if not requested:
        raise StageContractError('REDACTED_5609')
    decisions = optional_saved_object(optional_saved_object(record, 'result'), 'slot_visual_decisions').get(slot, {})
    selected = {aid: [str(shot.get('visual_option_id', '')).strip() for shot in value.get('selected_shots', []) if str(shot.get('visual_option_id', '')).strip()] for aid, value in decisions.items() if isinstance(value, dict) and value.get('selected_shots')}
    if requested - selected.keys():
        raise StageContractError('REDACTED_5610' + str(sorted(requested - selected.keys())))
    return {'scope_kind': 'uncommitted_selected_visual_anchors', 'anchor_ids': sorted(requested), 'visual_option_ids': [], 'excluded_visual_options': {}, 'rejected_anchor_visual_options': {aid: selected[aid] for aid in sorted(requested)}}

def has_execution_rejection_target(root: Path, slot: str, *, result=None) -> bool:
    if stage_path(root, 'execution', slot).is_file():
        return True
    if result is None:
        path = root / 'REDACTED_1301' / 'execution-model-result.json'
        result = read_json(path) if path.is_file() else None
    if isinstance(result, dict) and Path(str(result.get('package', {}).get('root', ''))).resolve() == root.resolve() and (slot in result.get('slots', [])) and optional_saved_object(optional_saved_object(result, 'pending_arrangement_input'), 'matched_binding_options').get(slot):
        return True
    if isinstance(result, dict):
        pending = optional_saved_object(result, 'pending_arrangement_input')
        failure = optional_saved_object(pending, 'binding_failure')
        local_gaps = optional_saved_object(optional_saved_object(failure, 'local_visual_gaps'), slot)
        if Path(str(result.get('package', {}).get('root', ''))).resolve() == root.resolve() and slot in result.get('slots', []) and (slot in pending.get('slots', [])) and (pending.get('operation_id') in (None, '', result.get('operation_id'))) and optional_saved_object(pending, 'semantic_request') and (failure.get('failure_kind') == 'observed_visual_mismatch') and local_gaps:
            return True
    if isinstance(result, dict):
        pending = optional_saved_object(result, 'pending_arrangement_input')
        semantics = optional_saved_object(optional_saved_object(result, 'semantic_matching'), 'resolved_semantics')
        paragraphs = optional_saved_object(semantics, 'paragraphs') if 'paragraphs' in semantics else semantics
        if Path(str(result.get('package', {}).get('root', ''))).resolve() == root.resolve() and slot in result.get('slots', []) and (slot in pending.get('slots', [])) and optional_saved_object(pending, 'semantic_request') and optional_saved_object(paragraphs, slot):
            return True
    return bool(isinstance(result, dict) and Path(str(result.get('package', {}).get('root', ''))).resolve() == root.resolve() and (slot in result.get('slots', [])) and isinstance(result.get('semantic_request'), dict) and isinstance(result.get('result', {}).get('slot_visual_decisions', {}).get(slot), dict) and result['result']['slot_visual_decisions'][slot])

def material_rejection_path(root: Path) -> Path:
    formal = stage_path(root, 'materials', 'A')
    return formal if formal.is_file() else root / 'REDACTED_1301' / 'material-model-result.json'

def _material_review_sources(root: Path, document: dict[str, Any]) -> dict[str, str]:
    rows = document.get('materials', [])
    if rows:
        return {str(r['file']).replace('\\', '/').casefold(): str(r['file']) for r in rows if isinstance(r, dict) and r.get('file')}
    observations = document.get('result', {}).get('artifact', {}).get('source_observations', {})
    sources = {}
    for unit in document.get('work_units', {}).values():
        for oid, binding in unit.get('validated_observation_inputs', {}).items():
            if oid not in observations or binding.get('group') != 'source_observations':
                continue
            identity = binding['source']
            name = identity['source']
            path = (root / name).resolve()
            if not path.is_relative_to(root.resolve()) or not path.is_file():
                continue
            stat = path.stat()
            if (stat.st_size, stat.st_mtime_ns) == (identity['bytes'], identity['modified_ns']):
                sources[name.replace('\\', '/').casefold()] = name
    return sources

def packaging_component_scopes(plan, choices, span_ids, material_kinds):
    spans = {row['visual_span_id']: row for row in plan['visual_program']['spans']}
    missing = set(span_ids) - spans.keys()
    if missing:
        raise StageContractError('REDACTED_5611' + ', '.join(sorted(missing)))
    windows = [(spans[key]['timeline_start_us'], spans[key]['timeline_end_us']) for key in span_ids]
    scopes = {}
    matched = set()
    for decision in choices['decisions']:
        index = decision['node']
        selected = False
        for intent in plan['nodes'][index].get('editing_shot_intents', []):
            window = intent.get('visible_window')
            if window and any((max(start, window['timeline_start_us']) < min(end, window['timeline_end_us']) for start, end in windows)):
                selected = True
                matched.update((key for key in span_ids if max(spans[key]['timeline_start_us'], window['timeline_start_us']) < min(spans[key]['timeline_end_us'], window['timeline_end_us'])))
        scopes[str(index)] = sorted(set(material_kinds or ['sound', 'effect', 'sticker', 'text'])) if selected else []
    if matched != set(span_ids):
        raise StageContractError('REDACTED_5612' + ', '.join(sorted(set(span_ids) - matched)))
    return scopes

def reject_stage(root: Path, stage: str, slots: list[str], *, reason: str, source: str, visual_span_ids: list[str] | None=None, preserve_visual_source: bool=False, visual_option_ids: list[str] | None=None, visual_anchor_ids: list[str] | None=None, visual_source_files: list[str] | None=None, take_source_files: list[str] | None=None, operation_id: str='', copy_revision_instruction: str='', packaging_only: bool=False, packaging_material_kinds: list[str] | None=None, user_message_ids: list[str] | None=None, user_quotes: list[str] | None=None) -> list[str]:
    if not reason.strip() or not source.strip():
        raise StageContractError('REDACTED_5613')
    slots = normalize_slots(slots)
    if packaging_material_kinds and (not packaging_only or set(packaging_material_kinds) - {'sound', 'effect', 'sticker', 'text', 'framing'}):
        raise StageContractError('REDACTED_5614')
    spans = set(visual_span_ids or [])
    if preserve_visual_source and (stage != 'execution' or not spans or len(slots) != 1):
        raise StageContractError('REDACTED_5615')
    visual_sources: list[str] = []
    take_sources: list[str] = []
    if take_source_files:
        if stage != 'materials':
            raise StageContractError('REDACTED_5616')
        materials = read_json(material_rejection_path(root))
        known_sources = _material_review_sources(root, materials)
        requested = {str(value).replace('\\', '/').casefold() for value in take_source_files}
        if requested - known_sources.keys():
            raise StageContractError(f'REDACTED_5617{sorted(requested - known_sources.keys())}')
        previous = materials.get('workflow_rejection', {})
        if previous and (not (previous.get('take_source_files') or previous.get('visual_source_files'))) and (not operation_id or previous.get('operation_id') != operation_id):
            raise StageContractError('REDACTED_5618')
        take_sources = list(dict.fromkeys([*previous.get('take_source_files', []), *(known_sources[key] for key in sorted(requested))]))
        visual_sources = list(previous.get('visual_source_files', []))
    if visual_source_files:
        if stage != 'materials':
            raise StageContractError('REDACTED_5619')
        materials = read_json(material_rejection_path(root))
        known_sources = _material_review_sources(root, materials)
        requested_sources = {str(value).replace('\\', '/').casefold() for value in visual_source_files}
        if requested_sources - known_sources.keys():
            raise StageContractError(f'REDACTED_5620{sorted(requested_sources - known_sources.keys())}')
        previous = materials.get('workflow_rejection', {})
        if previous and (not (previous.get('visual_source_files') or previous.get('take_source_files'))):
            raise StageContractError('REDACTED_5621')
        visual_sources = list(dict.fromkeys([*previous.get('visual_source_files', []), *(known_sources[key] for key in sorted(requested_sources))]))
        take_sources = list(dict.fromkeys([*previous.get('take_source_files', []), *take_sources]))
    result_path = root / 'REDACTED_1301' / 'execution-model-result.json'
    result = read_json(result_path) if stage == 'execution' and result_path.is_file() else None
    if packaging_only and operation_id:
        result_operation_id = (str(result.get('operation_id', '')).strip() if isinstance(result, dict) else '') or (str(result.get('identity', {}).get('operation_id', '')).strip() if isinstance(result, dict) and isinstance(result.get('identity'), dict) else '')
        if result_operation_id != operation_id and Path(operation_id).name == operation_id:
            scoped_result_path = root / 'REDACTED_1301' / 'operations' / operation_id / 'cloud-visual-selection.json'
            if scoped_result_path.is_file():
                scoped_result = read_json(scoped_result_path)
                scoped_operation_id = str(scoped_result.get('identity', {}).get('operation_id', '')).strip() if isinstance(scoped_result.get('identity'), dict) else ''
                if scoped_operation_id == operation_id:
                    result_path = scoped_result_path
                    result = scoped_result
    if packaging_only:
        result_operation_id = (str(result.get('operation_id', '')).strip() if isinstance(result, dict) else '') or (str(result.get('identity', {}).get('operation_id', '')).strip() if isinstance(result, dict) and isinstance(result.get('identity'), dict) else '')
        if stage != 'execution' or visual_option_ids or visual_anchor_ids or visual_source_files or take_source_files or (not operation_id):
            raise StageContractError('REDACTED_5622')
        matching_result = isinstance(result, dict) and result_operation_id == operation_id
        documents = {}
        for slot in slots:
            choices = next((values[slot] for _request, values in reversed(saved_visual_packaging_pairs(result if matching_result else {})) if isinstance(values.get(slot), list) or (isinstance(values.get(slot), dict) and values[slot].get('method') == 'reiyo_expression_v1')), None)
            current_plan = None
            if choices is None or packaging_material_kinds or spans:
                candidate_plan = read_json(stage_path(root, 'execution', slot))
                marker = candidate_plan.get('workflow_rejection', {})
                registered_change = marker.get('operation_id') == operation_id and marker.get('source') == 'REDACTED_1375' and (not marker.get('visual_target')) and (not marker.get('excluded_visual_options'))
                if registered_change:
                    candidate_plan = copy.deepcopy(candidate_plan)
                    candidate_plan.pop('workflow_rejection', None)
                current_plan = assert_current_stage(root, 'execution', slot, allow_packaging_rejection=True, upstream_documents={('execution', slot): candidate_plan})
                receipt = current_plan.get('packaging', {}).get('REDACTED_2832', {})
                decisions = receipt.get('decisions') if isinstance(receipt, dict) else None
                if isinstance(decisions, list):
                    choices = {'method': 'editing_model_v1', 'decisions': copy.deepcopy(decisions), 'REDACTED_2426': receipt.get('REDACTED_2426', ''), **{key: copy.deepcopy(receipt[key]) for key in ('bgm_id', 'ordinary_captions') if key in receipt}}
            if choices is None:
                raise StageContractError(f'{slot}REDACTED_5623')
            if (packaging_material_kinds or spans) and (not isinstance(choices, dict) or choices.get('method') != 'editing_model_v1'):
                raise StageContractError(f'{slot}REDACTED_5624')
            rejection = {'scope_kind': 'packaging', 'operation_id': operation_id, 'reason': reason.strip(), 'source': source.strip(), 'choices': copy.deepcopy(choices)}
            if packaging_material_kinds:
                rejection['material_kinds'] = sorted(set(packaging_material_kinds))
            if spans:
                if len(slots) != 1:
                    raise StageContractError('REDACTED_5625')
                rejection['visual_span_ids'] = sorted(set(spans))
                rejection['component_changes_by_node'] = packaging_component_scopes(current_plan, choices, spans, packaging_material_kinds)
            previous = result.get('packaging_rejection', {}).get(slot, {}) if matching_result else current_plan.get('workflow_rejection', {})
            same_rejection = isinstance(previous, dict) and {k: v for k, v in previous.items() if k != 'REDACTED_3001'} == rejection
            rejection['REDACTED_3001'] = (previous.get('REDACTED_3001') if same_rejection else None) or time.time_ns()
            if matching_result:
                result.setdefault('packaging_rejection', {})[slot] = rejection
            plan_path = stage_path(root, 'execution', slot)
            if plan_path.is_file():
                plan = read_json(plan_path)
                try:
                    assert_current_stage(root, 'execution', slot)
                except StageContractError:
                    previous = plan.get('workflow_rejection', {})
                    registered_change = current_plan is not None and previous.get('operation_id') == operation_id and (previous.get('source') == 'REDACTED_1375') and (not previous.get('visual_target')) and (not previous.get('excluded_visual_options'))
                    if not registered_change and (previous.get('scope_kind') != 'packaging' or previous.get('operation_id') != operation_id):
                        continue
                if not plan.get('workflow_rejection') or plan['workflow_rejection'].get('scope_kind') == 'packaging' or (current_plan is not None and plan['workflow_rejection'].get('source') == 'REDACTED_1375' and (plan['workflow_rejection'].get('operation_id') == operation_id)):
                    plan['workflow_rejection'] = copy.deepcopy(rejection)
                    documents[plan_path] = plan
        if matching_result:
            documents[result_path] = result
        changed = {path: value for path, value in documents.items() if read_json(path) != value}
        if changed:
            write_json_batch(changed, allowed_root=root)
        return [str(path) for path in sorted(documents)]
    option_scope = None
    if visual_option_ids:
        if stage != 'execution' or len(slots) != 1 or spans:
            raise StageContractError('REDACTED_5626')
        if not isinstance(result, dict) or not operation_id:
            raise StageContractError('REDACTED_5627')
        if stage_path(root, stage, slots[0]).is_file():
            try:
                assert_current_stage(root, stage, slots[0])
            except StageContractError:
                pending = optional_saved_object(result, 'pending_arrangement_input') or optional_saved_object(result, 'arrangement_input')
                if pending.get('operation_id') != operation_id:
                    raise StageContractError('REDACTED_5628')
                try:
                    from scripts.aheng_execution import _file_identity
                except ImportError:
                    from aheng_execution import _file_identity
                identities = pending.get('input_binding', {}).get('formal_files', [])
                if not identities or any((_file_identity(Path(i['path'])) != i for i in identities)):
                    raise StageContractError('REDACTED_5629')
            else:
                raise StageContractError('REDACTED_5630')
        previous = result.get('workflow_rejection', {}).get(slots[0], {})
        option_scope = uncommitted_visual_rejection_scope(result, slots[0], visual_option_ids, operation_id)
    if visual_anchor_ids:
        if stage != 'execution' or len(slots) != 1 or spans or visual_option_ids:
            raise StageContractError('REDACTED_5631')
        if not isinstance(result, dict) or not operation_id:
            raise StageContractError('REDACTED_5632')
        if stage_path(root, stage, slots[0]).is_file():
            try:
                assert_current_stage(root, stage, slots[0])
            except StageContractError:
                pass
            else:
                raise StageContractError('REDACTED_5630')
        try:
            option_scope = uncommitted_empty_visual_anchor_scope(result, slots[0], visual_anchor_ids, operation_id)
        except StageContractError as empty_error:
            if not user_message_ids or not user_quotes:
                raise empty_error
            option_scope = uncommitted_selected_visual_anchor_scope(result, slots[0], visual_anchor_ids, operation_id)
    visual_target = None
    if spans:
        if stage != 'execution' or len(slots) != 1:
            raise StageContractError('REDACTED_5633')
        try:
            from scripts.aheng_visual_revision import visual_revision_sequence
        except ImportError:
            from aheng_visual_revision import visual_revision_sequence
        plan = read_json(stage_path(root, stage, slots[0]))
        sequence = visual_revision_sequence(plan['visual_program'])
        known = {identity for row in sequence for identity in row['visual_span_ids']}
        unknown = spans - known
        if unknown:
            raise StageContractError(f'REDACTED_5634{sorted(unknown)}')
        visual_target = {'status': 'resolved', 'method': 'qa_visible_spans', 'reason': reason.strip(), 'visible_ids': [row['visible_id'] for row in sequence if spans.intersection(row['visual_span_ids'])], **({'preserve_visual_source': True} if preserve_visual_source else {})}
    paths = {stage_path(root, stage, slot) for slot in slots}
    if option_scope:
        paths = set()
    if stage == 'materials' and (take_sources or visual_sources) and (not any((path.is_file() for path in paths))):
        paths = {material_rejection_path(root)}
    if stage == 'execution':
        for slot in slots:
            if not has_execution_rejection_target(root, slot, result=result):
                raise StageContractError(f'{slot}REDACTED_5635')
        paths = {path for path in paths if path.is_file()}
    rejection = {'reason': reason.strip(), 'source': source.strip()}
    if option_scope:
        rejection.update(option_scope)
        if option_scope.get('scope_kind') == 'uncommitted_selected_visual_anchors':
            if not user_message_ids or not user_quotes or len(user_message_ids) != len(user_quotes):
                raise StageContractError('REDACTED_5636')
            rejection['user_message_ids'] = list(user_message_ids)
            rejection['user_quotes'] = list(user_quotes)
    if copy_revision_instruction:
        if stage != 'copy' or len(slots) != 1 or (not operation_id):
            raise StageContractError('REDACTED_5637')
        rejection['copy_revision_instruction'] = copy_revision_instruction.strip()
    if visual_sources or take_sources:
        try:
            from scripts.aheng_material_feedback import merge_source_feedback
        except ImportError:
            from aheng_material_feedback import merge_source_feedback
        rejection['source_feedback'] = merge_source_feedback(materials.get('workflow_rejection', {}), reason=reason, source=source, take=take_source_files or [], visual=visual_source_files or [])
    if operation_id:
        rejection['operation_id'] = str(operation_id)
    if visual_sources:
        rejection.update(visual_source_files=visual_sources, recorded_at_ns=time.time_ns())
    if take_sources:
        rejection.update(take_source_files=take_sources, recorded_at_ns=time.time_ns())
    if stage == 'execution':
        rejection['REDACTED_3001'] = time.time_ns()
        if visual_target:
            rejection['visual_target'] = visual_target
    documents = {}
    previous_rejections = {}
    for path in paths:
        value = read_json(path)
        previous_rejections[path] = value.get('workflow_rejection')
        if (visual_sources or take_sources) and value.get('workflow_rejection'):
            previous = value['workflow_rejection']
            for key in ('reason', 'source'):
                rejection[key] = 'REDACTED_1689'.join(dict.fromkeys((value for value in [previous.get(key, ''), rejection[key]] if value)))
        value['workflow_rejection'] = copy.deepcopy(rejection)
        documents[path] = value
    if stage == 'execution':
        rejected = result.setdefault('workflow_rejection', {}) if result is not None else {}
        for slot in slots:
            combined = copy.deepcopy(rejection)
            current_path = stage_path(root, stage, slot)
            previous = previous_rejections.get(current_path)
            if isinstance(previous, dict) and previous.get('scope_kind') == 'packaging':
                previous = None
            if not previous:
                historical = rejected.get(slot)
                committed_ns = documents.get(current_path, {}).get('REDACTED_1349', {}).get('committed_modified_ns', 0)
                if not (isinstance(historical, dict) and committed_ns and (0 < historical.get('REDACTED_3001', 0) < committed_ns)):
                    previous = historical
            previous_same_operation = not (previous and operation_id and previous.get('operation_id') and (previous.get('operation_id') != operation_id))
            if previous and previous_same_operation:
                for key in ('reason', 'source'):
                    prior, incoming = (previous.get(key, ''), rejection.get(key, ''))
                    combined[key] = prior if not incoming or f'REDACTED_1689{incoming}REDACTED_1689' in f'REDACTED_1689{prior}REDACTED_1689' else 'REDACTED_1689'.join((value for value in (prior, incoming) if value))
                if option_scope and previous.get('anchor_ids'):
                    for key in ('anchor_ids', 'visual_option_ids'):
                        combined[key] = sorted(set(previous.get(key, [])) | set(combined.get(key, [])))
                elif option_scope and (not previous.get('visual_target')):
                    for key in ('scope_kind', 'anchor_ids', 'visual_option_ids'):
                        combined.pop(key, None)
                    combined['excluded_visual_options'] = {**copy.deepcopy(previous.get('excluded_visual_options', {})), **copy.deepcopy(option_scope.get('excluded_visual_options', {}))}
                if option_scope and previous.get('visual_target'):
                    combined['visual_target'] = copy.deepcopy(previous['visual_target'])
                if visual_target and previous.get('visual_target'):
                    combined['visual_target']['visible_ids'] = list(dict.fromkeys([*previous['visual_target']['visible_ids'], *visual_target['visible_ids']]))
                elif not option_scope and (not previous.get('anchor_ids')) and (str(previous.get('source', '')).strip() != 'REDACTED_1375'):
                    combined.pop('visual_target', None)
            if result is not None:
                combined['excluded_visual_options'] = rejected_execution_options(result, slot, combined)
            if previous and {k: v for k, v in previous.items() if k != 'REDACTED_3001'} == {k: v for k, v in combined.items() if k != 'REDACTED_3001'}:
                combined['REDACTED_3001'] = previous.get('REDACTED_3001', combined['REDACTED_3001'])
            rejected[slot] = combined
            if current_path in documents:
                documents[current_path]['workflow_rejection'] = copy.deepcopy(combined)
        if result is not None:
            documents[result_path] = result
    changed = {path: value for path, value in documents.items() if read_json(path) != value}
    if changed:
        write_json_batch(changed, allowed_root=root)
    return [str(path) for path in sorted(documents)]

def read_json(path: str | Path) -> dict[str, Any]:
    target = Path(path)
    try:
        value = json.loads(target.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise StageContractError(f'REDACTED_5638{target}: {exc}') from exc
    if not isinstance(value, dict):
        raise StageContractError(f'REDACTED_5639{target}')
    return value

def normalize_slots(values: Iterable[str]) -> list[str]:
    slots: list[str] = []
    for value in values:
        slot = str(value).strip().upper()
        if not SLOT_PATTERN.fullmatch(slot):
            raise StageContractError(f'REDACTED_5640{value!r}')
        if slot not in slots:
            slots.append(slot)
    if not slots:
        raise StageContractError('REDACTED_5641')
    return slots

def resolve_package(package_root: str | Path, package_name: str | None=None) -> tuple[Path, str]:
    root = Path(package_root).expanduser().resolve()
    if not root.is_dir():
        raise StageContractError(f'REDACTED_5642{root}')
    name = str(package_name or root.name).strip()
    if not name or root.name != name:
        raise StageContractError(f'REDACTED_5643{root.name!r} != {name!r}')
    return (root, name)

def discover_slots(package_root: Path) -> list[str]:
    slots: set[str] = set()
    for directory, suffix in (('REDACTED_1297', '_story.json'), ('REDACTED_1325', '_copy.json')):
        root = package_root / directory
        if root.is_dir():
            slots.update((path.name[:-len(suffix)].upper() for path in root.glob(f'*{suffix}') if path.name.casefold() != 'source_story.json'))
    plan_root = package_root / 'REDACTED_2897'
    if plan_root.is_dir():
        slots.update((path.stem.upper() for path in plan_root.glob('REDACTED_1264')))
    return sorted((slot for slot in slots if SLOT_PATTERN.fullmatch(slot)), key=lambda slot: (0, sum(((ord(char) - ord('A') + 1) * 26 ** power for power, char in enumerate(reversed(slot)))) - 1) if slot.isalpha() else (1, slot))

def slot_name(index: int) -> str:
    if isinstance(index, bool) or not isinstance(index, int) or index < 0:
        raise StageContractError('REDACTED_5644')
    value = index + 1
    letters: list[str] = []
    while value:
        value, remainder = divmod(value - 1, 26)
        letters.append(chr(ord('A') + remainder))
    return ''.join(reversed(letters))

def slots_for_count(count: int) -> list[str]:
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise StageContractError('REDACTED_5645')
    return [slot_name(index) for index in range(count)]

def source_story_capacity(package_root: Path) -> dict[str, Any]:
    path = package_root / 'REDACTED_1297' / 'source_story.json'
    if not path.is_file():
        return {'status': 'pending_source_story', 'story_count': None, 'scheduled_story_ids': []}
    source_story = read_json(path)
    stories = source_story.get('stories')
    if not isinstance(stories, list):
        return {'status': 'obsolete_story_contract', 'story_count': None, 'scheduled_story_ids': []}
    story_ids = [str(story.get('story_id', '')).strip() for story in stories if isinstance(story, dict) and str(story.get('story_id', '')).strip()]
    planned_ids = source_story.get('planned_output_story_ids')
    if planned_ids != story_ids:
        raise StageContractError('REDACTED_5646')
    return {'status': 'authored', 'story_count': len(story_ids), 'scheduled_story_ids': story_ids}

def resolve_dynamic_slots(package_root: Path, explicit_slots: Iterable[str] | None=None, saved_slots: Iterable[str] | None=None) -> list[str]:
    explicit = list(explicit_slots or [])
    if explicit:
        return normalize_slots(explicit)
    saved = list(saved_slots or [])
    if saved:
        return normalize_slots(saved)
    try:
        from scripts.content_package_gate import current_operation_for_package
    except ImportError:
        from content_package_gate import current_operation_for_package
    operation = current_operation_for_package(package_root)
    if operation.get('scope_slots'):
        return normalize_slots(operation['scope_slots'])
    return ['A', 'B']

def load_stage_bundle(path: str | Path, *, phase: str, package_root: Path, package_name: str, slots: list[str], allow_slot_superset: bool=False) -> dict[str, dict[str, Any]]:
    if phase not in STAGES:
        raise StageContractError(f'REDACTED_5647{phase}')
    package_root = package_root.expanduser().resolve()
    bundle = read_json(path)
    if bundle.get('schema_version') != STAGE_BUNDLE_VERSION:
        raise StageContractError(f'{phase}REDACTED_5648{STAGE_BUNDLE_VERSION}')
    if bundle.get('phase') != phase:
        raise StageContractError(f'REDACTED_5649{phase}')
    package = bundle.get('package')
    if not isinstance(package, dict):
        raise StageContractError('REDACTED_5650')
    bundle_root = Path(str(package.get('root', ''))).expanduser().resolve()
    if bundle_root != package_root or str(package.get('name', '')).strip() != package_name:
        raise StageContractError('REDACTED_5651')
    bundle_slots = normalize_slots(bundle.get('slots', []))
    if bundle_slots != slots and (not (allow_slot_superset and set(slots).issubset(bundle_slots))):
        raise StageContractError(f'REDACTED_5652{slots}')
    artifacts = bundle.get('artifacts')
    expected_artifact_slots = set(bundle_slots) if allow_slot_superset else set(slots)
    if not isinstance(artifacts, dict) or set(artifacts) != expected_artifact_slots:
        raise StageContractError(f'REDACTED_5653{bundle_slots}')
    if not all((isinstance(artifacts[slot], dict) for slot in slots)):
        raise StageContractError('REDACTED_5654')
    snapshots = bundle.get('workflow_inputs', {})
    for slot in slots:
        expected = snapshots.get(slot) if isinstance(snapshots, dict) else None
        bind_stage_inputs(package_root, phase, artifacts[slot], slot, expected=expected)
    return {slot: artifacts[slot] for slot in slots}

def stage_bundle_template(*, phase: str, package_root: Path, package_name: str, slots: list[str], artifacts: dict[str, Any] | None=None) -> dict[str, Any]:
    return {'schema_version': STAGE_BUNDLE_VERSION, 'phase': phase, 'package': {'root': str(package_root), 'name': package_name}, 'slots': slots, 'artifacts': artifacts or {slot: {} for slot in slots}, 'workflow_inputs': {slot: stage_input_identities(package_root, phase, slot, consumer_document=(artifacts or {}).get(slot)) for slot in slots}}

def assert_within(target: Path, allowed_root: Path) -> None:
    resolved = target.resolve()
    root = allowed_root.resolve()
    try:
        resolved.relative_to(root)
        return
    except ValueError:
        pass
    logical_root = Path(os.path.abspath(os.fspath(allowed_root.expanduser())))
    logical_target = Path(os.path.abspath(os.fspath(target.expanduser())))
    try:
        relative = logical_target.relative_to(logical_root)
    except ValueError as exc:
        raise StageContractError(f'REDACTED_5655{resolved}') from exc
    cursor = logical_root
    for part in relative.parts:
        cursor /= part
        is_junction = getattr(cursor, 'is_junction', lambda: False)()
        if not (cursor.is_symlink() or is_junction):
            continue
        junction_root = cursor.resolve()
        try:
            resolved.relative_to(junction_root)
            return
        except ValueError as exc:
            raise StageContractError(f'REDACTED_5656{resolved}') from exc
    raise StageContractError(f'REDACTED_5655{resolved}')

def write_json_batch(documents: dict[Path, dict[str, Any]], *, allowed_root: Path, after_write: Callable[[], None] | None=None, preserve_modified_ns: bool=False) -> None:
    try:
        from scripts.aheng_code_identity import assert_bound_code_identity
    except ImportError:
        from aheng_code_identity import assert_bound_code_identity
    assert_bound_code_identity()
    pending = {}
    for target, document in documents.items():
        unchanged = False
        if target.is_file():
            try:
                old = read_json(target)
                candidate = copy.deepcopy(document)
                old_cmp = copy.deepcopy(old)
                receipt = old.get('REDACTED_1349', {})
                own_stamp_ok = not receipt or receipt.get('committed_modified_ns') == target.stat().st_mtime_ns
                for item in (old_cmp, candidate):
                    if isinstance(item.get('REDACTED_1349'), dict):
                        item['REDACTED_1349'].pop('committed_modified_ns', None)
                unchanged = own_stamp_ok and old_cmp == candidate
            except (OSError, ValueError, StageContractError):
                pass
        if not unchanged:
            pending[target] = document
    if documents and (not pending):
        return
    documents = pending
    if not documents:
        raise StageContractError('REDACTED_5657')
    temporary_paths: dict[Path, Path] = {}
    previous: dict[Path, tuple[bytes, int, int] | None] = {}
    try:
        for target, document in documents.items():
            document = copy.deepcopy(document)
            commit_ns = None
            receipt = document.get('REDACTED_1349')
            if isinstance(receipt, dict) and receipt.get('stage') in WORKFLOW_STAGES:
                commit_ns = target.stat().st_mtime_ns if preserve_modified_ns and target.is_file() else time.time_ns() // 100 * 100
                receipt['committed_modified_ns'] = commit_ns
            assert_within(target, allowed_root)
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.is_file():
                stat = target.stat()
                previous[target] = (target.read_bytes(), stat.st_atime_ns, stat.st_mtime_ns)
            else:
                previous[target] = None
            handle, raw_temp = tempfile.mkstemp(prefix=f'.{target.name}.', suffix='REDACTED_927', dir=str(target.parent))
            temp_path = Path(raw_temp)
            with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
                json.dump(document, stream, ensure_ascii=False, indent=2)
                stream.write('\n')
                stream.flush()
                os.fsync(stream.fileno())
            if commit_ns is not None:
                os.utime(temp_path, ns=(commit_ns, commit_ns))
            temporary_paths[target] = temp_path
        assert_bound_code_identity()
        for target, temp_path in temporary_paths.items():
            temp_path.replace(target)
        if after_write is not None:
            after_write()
    except Exception:
        for target, old in previous.items():
            if old is None:
                target.unlink(missing_ok=True)
            else:
                old_bytes, old_atime_ns, old_mtime_ns = old
                target.write_bytes(old_bytes)
                os.utime(target, ns=(old_atime_ns, old_mtime_ns))
        raise
    finally:
        for temp_path in temporary_paths.values():
            temp_path.unlink(missing_ok=True)

def canonical_text(value: Any) -> str:
    return re.sub('REDACTED_5498', '', str(value), flags=re.UNICODE).casefold()

def _character_ngrams(value: Any, size: int=2) -> set[str]:
    text = canonical_text(value)
    if not text:
        return set()
    if len(text) < size:
        return {text}
    return {text[index:index + size] for index in range(len(text) - size + 1)}

def text_near_duplicate(left: Any, right: Any, *, threshold: float=0.76) -> bool:
    left_text = canonical_text(left)
    right_text = canonical_text(right)
    if not left_text or not right_text:
        return False
    if left_text == right_text:
        return True
    shorter = min(len(left_text), len(right_text))
    longer = max(len(left_text), len(right_text))
    if shorter / longer < 0.6:
        return False
    left_grams = _character_ngrams(left_text)
    right_grams = _character_ngrams(right_text)
    union = left_grams | right_grams
    jaccard = len(left_grams & right_grams) / len(union) if union else 0.0
    sequence = SequenceMatcher(None, left_text, right_text, autojunk=False).ratio()
    return max(jaccard, sequence) >= threshold

def story_progression_events(story: dict[str, Any]):
    beats = {str(beat.get('delivery_event_id', '')): beat for beat in story.get('delivery_story', {}).get('beats', []) if isinstance(beat, dict) and beat.get('delivery_event_id')}
    for event in story.get('writing_context', {}).get('event_spine', []):
        if not isinstance(event, dict):
            continue
        binding = beats.get(str(event.get('event_id', '')), event)
        if event.get('delivery_origin') == 'tts_bridge' and isinstance(binding.get('context_source_event_ids'), list) and (not binding.get('supports_source_event_ids')) and (not binding.get('supports_source_text_spans')):
            continue
        yield event

def _event_chain_features(story: dict[str, Any]) -> tuple[list[str], set[str]]:
    functions: list[str] = []
    evidence: set[str] = set()
    for event in story_progression_events(story):
        raw_function_id = event.get('story_function_id')
        function_id = canonical_text(raw_function_id) if raw_function_id is not None else ''
        if function_id:
            functions.append(function_id)
        adoption_span = event.get('original_adoption_span')
        if event.get('evidence_mode') == 'original_event' and isinstance(adoption_span, dict) and isinstance(adoption_span.get('transcript_character_start'), int) and isinstance(adoption_span.get('transcript_character_end'), int):
            evidence.add('REDACTED_5658' + str(event.get('source_id', '')).replace('\\', '/').casefold() + f":{adoption_span['transcript_character_start']}" + f":{adoption_span['transcript_character_end']}")
            material_ref = f"REDACTED_2230{str(event.get('candidate_id', '')).strip()}"
            evidence.update((str(ref).strip() for ref in event.get('evidence_refs', []) if str(ref).strip() and str(ref).strip() != material_ref))
        else:
            candidate_id = str(event.get('candidate_id', '')).strip()
            if candidate_id:
                evidence.add(f'REDACTED_2230{candidate_id}')
            evidence.update((str(ref).strip() for ref in event.get('evidence_refs', []) if str(ref).strip()))
    return (functions, evidence)

def stories_are_near_duplicates(left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_text, left_narration = spoken_story_content(left)
    right_text, right_narration = spoken_story_content(right)
    if text_near_duplicate(left_text, right_text, threshold=0.72):
        return True
    if len(left_narration) * 2 > len(left_text) and len(right_narration) * 2 > len(right_text) and (min(len(left_narration), len(right_narration)) >= 18):
        left_grams = _character_ngrams(left_narration)
        right_grams = _character_ngrams(right_narration)
        smaller = min(len(left_grams), len(right_grams))
        if smaller and len(left_grams & right_grams) / smaller >= 0.67:
            return True
    _left_functions, left_evidence = _event_chain_features(left)
    _right_functions, right_evidence = _event_chain_features(right)
    evidence_union = left_evidence | right_evidence
    evidence_close = bool(evidence_union) and len(left_evidence & right_evidence) / len(evidence_union) >= 0.67
    return evidence_close and text_near_duplicate(left_text, right_text, threshold=0.58)

def spoken_story_content(document: dict[str, Any]) -> tuple[str, str]:
    delivery = document.get('delivery_story') or {}
    beats = document.get('beats') if 'beats' in document else delivery.get('beats', [])
    full: list[str] = []
    narration: list[str] = []
    for beat in beats or []:
        if not isinstance(beat, dict):
            continue
        text = str(beat.get('text') or beat.get('statement') or '')
        full.append(text)
        if beat.get('voice_mode') == 'tts' or beat.get('origin') in {'tts_bridge', 'transcript_tts'}:
            narration.append(text)
    script = document.get('script')
    return (canonical_text(script if isinstance(script, str) else ''.join(full)), canonical_text(''.join(narration)))

def story_event_signature(story: dict[str, Any]) -> str:
    rows: list[dict[str, Any]] = []
    for event in story_progression_events(story):
        rows.append({'story_function_id': event.get('story_function_id'), 'event_type': event.get('event_type'), 'evidence_mode': event.get('evidence_mode'), 'candidate_id': event.get('candidate_id'), 'source_id': str(event.get('source_id', '')).replace('\\', '/').casefold(), 'source_start_us': event.get('source_start_us'), 'source_end_us': event.get('source_end_us'), 'original_adoption_span': event.get('original_adoption_span'), 'evidence_refs': sorted(map(str, event.get('evidence_refs', [])))})
    return json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(',', ':')) if rows else ''

def assert_story_set_distinct(stories: dict[str, dict[str, Any]]) -> None:
    ordinary = {slot: story for slot, story in stories.items() if story.get('conversion_mode') != 'one_take_quick'}
    if len(ordinary) < 2:
        return
    checks = {'story_id': {slot: str(story.get('story_id', '')).strip() for slot, story in ordinary.items()}, 'REDACTED_5659': {slot: story_event_signature(story) for slot, story in ordinary.items()}}
    errors: list[str] = []
    for label, values in checks.items():
        reverse: dict[str, list[str]] = {}
        for slot, value in values.items():
            reverse.setdefault(value, []).append(slot)
        for value, duplicate_slots in reverse.items():
            if value and len(duplicate_slots) > 1:
                errors.append(f"REDACTED_5660{','.join(sorted(duplicate_slots))}REDACTED_5661{label}REDACTED_5662")
    original_voice_uses: dict[str, list[dict[str, Any]]] = {}
    for slot, story in ordinary.items():
        if media_reuse_allowed(story, slot):
            continue
        for event in story.get('writing_context', {}).get('event_spine', []):
            if not isinstance(event, dict) or event.get('evidence_mode') != 'original_event' or event.get('event_type') != 'speech_action':
                continue
            source_id = str(event.get('source_id', '')).replace('\\', '/').casefold()
            span = event.get('original_adoption_span')
            original_voice_uses.setdefault(source_id, []).append({'slot': slot, 'character_start': int(span['transcript_character_start']) if isinstance(span, dict) and isinstance(span.get('transcript_character_start'), int) else None, 'character_end': int(span['transcript_character_end']) if isinstance(span, dict) and isinstance(span.get('transcript_character_end'), int) else None, 'source_start_us': int(event.get('source_start_us', -1)), 'source_end_us': int(event.get('source_end_us', -1))})
    for source_id, uses in original_voice_uses.items():
        conflicting_slots: set[str] = set()
        for index, left in enumerate(uses):
            for right in uses[index + 1:]:
                if left['slot'] == right['slot']:
                    continue
                if left['character_start'] is not None and left['character_end'] is not None and (right['character_start'] is not None) and (right['character_end'] is not None):
                    conflicts = left['character_start'] < right['character_end'] and right['character_start'] < left['character_end']
                else:
                    conflicts = left['source_start_us'] == right['source_start_us'] and left['source_end_us'] == right['source_end_us']
                if conflicts:
                    conflicting_slots.update((left['slot'], right['slot']))
        if source_id and conflicting_slots:
            errors.append(f"REDACTED_5660{','.join(sorted(conflicting_slots))}REDACTED_5663{source_id}")
    ordered = sorted(ordinary)
    for index, left_slot in enumerate(ordered):
        for right_slot in ordered[index + 1:]:
            if stories_are_near_duplicates(ordinary[left_slot], ordinary[right_slot]):
                errors.append(f'REDACTED_5660{left_slot},{right_slot}REDACTED_5664' + BATCH_CONTENT_TASK)
    if errors:
        raise StageContractError('REDACTED_5665' + '\n- '.join(errors))
