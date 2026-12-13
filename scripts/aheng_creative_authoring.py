from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Literal, TypedDict
try:
    from scripts.aheng_program_model import DEFAULT_SPEECH_PLAYBACK_RATE, DEFAULT_TTS_PLAYBACK_RATE, DEFAULT_TTS_TARGET_CPS
    from scripts.commercial_copy import consumer_language_issues, load_zigou_corpus, resolve_zigou_reference_ids, tts_self_indulgence_issues
    from scripts.material_source import STORY_SPEECH_ROLES, validate_assisted_audio_edit_review
    from scripts.aheng_smart_edit import POSITION_MAPPING_BASIS, POSITION_MAPPING_VERSION, SmartEditError, build_dialogue_text_units, complete_selected_successful_event_range, dialogue_audio_bounds, dialogue_trim_runs, full_event_alignment_inputs_match, leading_production_direction_prefix, resolve_dialogue_units, reuse_existing_word_positions, saved_source_alignment_quality, protect_original_voice_onsets
    from scripts.aheng_stage_contracts import PROSE_ORIGINAL_BINDING_VERSION, StageContractError, assert_original_event_minimum, assert_required_original_quotes, assert_current_stage, complete_original_event_ids, original_voice_spine_contract, read_json, write_json_batch
    from scripts.content_package_gate import creative_requirement_from_quotes, creative_reference_samples_from_quotes, current_requirement_for_package, current_operation_for_package
    from scripts.aheng_speech_events import bind_saved_segment_semantics, event_semantic_binding, pending_transcription_questions, resolve_segment_text
    from scripts.commercial_copy import CONVERSION_DURATION_SECONDS, duration_requirement_from_text, conversion_duration_bounds
except ImportError:
    from aheng_program_model import DEFAULT_SPEECH_PLAYBACK_RATE, DEFAULT_TTS_PLAYBACK_RATE, DEFAULT_TTS_TARGET_CPS
    from commercial_copy import consumer_language_issues, load_zigou_corpus, resolve_zigou_reference_ids, tts_self_indulgence_issues
    from material_source import STORY_SPEECH_ROLES, validate_assisted_audio_edit_review
    from aheng_smart_edit import POSITION_MAPPING_BASIS, POSITION_MAPPING_VERSION, SmartEditError, build_dialogue_text_units, complete_selected_successful_event_range, dialogue_audio_bounds, dialogue_trim_runs, full_event_alignment_inputs_match, leading_production_direction_prefix, resolve_dialogue_units, reuse_existing_word_positions, saved_source_alignment_quality, protect_original_voice_onsets
    from aheng_stage_contracts import PROSE_ORIGINAL_BINDING_VERSION, StageContractError, assert_original_event_minimum, assert_required_original_quotes, assert_current_stage, complete_original_event_ids, original_voice_spine_contract, read_json, write_json_batch
    from content_package_gate import creative_requirement_from_quotes, creative_reference_samples_from_quotes, current_requirement_for_package, current_operation_for_package
    from aheng_speech_events import bind_saved_segment_semantics, event_semantic_binding, pending_transcription_questions, resolve_segment_text
    from commercial_copy import CONVERSION_DURATION_SECONDS, duration_requirement_from_text, conversion_duration_bounds
CREATIVE_CONTRACT_VERSION = 155
ORIGINAL_EVENT_USAGE = {'maximum_story_owners': 1, 'context_sharing': 'full_dialogue'}
QUICK_TAKE_MINIMUM_EFFECTIVE_VOICE_US = 15000000
QUICK_TAKE_SLOTS = ('C', 'D')
try:
    from scripts.aheng_writing_contract import ARTICLE_TASK as WRITING_ARTICLE_OBJECT, WritingRequest, article_boundary
except ImportError:
    from aheng_writing_contract import ARTICLE_TASK as WRITING_ARTICLE_OBJECT, WritingRequest, article_boundary
WRITING_VOICE_KINDS = {'REDACTED_1921': 'original', 'REDACTED_1922': 'tts_bridge', 'REDACTED_1923': 'tts_restatement'}
REFERENCE_VOICE_LABEL = re.compile('REDACTED_1924')

class VoiceBoundaryError(StageContractError):

    def __init__(self, issues: list[str]) -> None:
        self.issues = issues
        super().__init__('REDACTED_1925' + '\n'.join(issues))
DEFAULT_ZIGOU_REFERENCE_SAMPLE_IDS = ('REDACTED_1926',)
WRITER_EXPERT_SAMPLE_PREFIXES = ('liangliang_', 'user_', 'xiaomu_', 'xiebrorou_', 'dingdingdang_')
CREATIVE_INPUT_FIELDS = frozenset({'dialogue_events', 'zigou_samples', 'current_requirement'})
ROOT = Path(__file__).resolve().parents[1]

def writer_reference_candidate_ids(samples_by_id: dict[str, Any]) -> list[str]:
    candidates = [sample_id for sample_id in samples_by_id if sample_id.startswith(WRITER_EXPERT_SAMPLE_PREFIXES)]
    return candidates or [sample_id for sample_id in DEFAULT_ZIGOU_REFERENCE_SAMPLE_IDS if sample_id in samples_by_id]

class DialogueWord(TypedDict):
    text: str
    source_start_us: int
    source_end_us: int

class DialogueRange(TypedDict):
    source_start_us: int
    source_end_us: int

class DialogueUnit(TypedDict, total=False):
    unit_id: str
    source_event_id: str
    source_event_ids: list[str]
    text: str
    transcript_character_start: int
    transcript_character_end: int
    source_start_us: int
    source_end_us: int
    alignment_method: str

class DialogueEventBase(TypedDict):
    source_event_id: str
    material_candidate_id: str
    source_id: str
    source_order: int
    event_order: int
    text: str
    text_status: Literal['human_listened_verbatim', 'provisional_requires_listening_review']
    speech_role: str
    speaker_line_id: str
    speaker_gender: str
    availability: str
    complete_source_transcript: str
    source_range: DialogueRange

class DialogueEvent(DialogueEventBase, total=False):
    take_id: str
    take_relation: str
    question_event_id: str
    answer_event_id: str
    relationship_source: str
    word_timing: list[DialogueWord]
    timing_model: str
    dialogue_units: list[DialogueUnit]
    trim_original_available: bool
    trim_original_unavailable_reason: str
    source_voice_route: str
    source_voice_route_reason: str
    original_voice_available: bool
    allowed_voice_decisions: list[str]
    successful_take_range: DialogueRange
    effective_voice_duration_us: int
    reserved_for_quick_take: bool
    quick_take_slot: str

class ZigouSample(TypedDict):
    sample_id: str
    full_text: str

class ContentModification(TypedDict):
    kind: Literal['replace_content']
    user_quote: str
    target_text: str

class CurrentRequirementBase(TypedDict):
    text: str

class CurrentRequirement(CurrentRequirementBase, total=False):
    required_original_quotes: dict[str, list[str]]
    modification: list[ContentModification]
    duration_requirement: dict[str, Any]

class CreativeInput(TypedDict):
    dialogue_events: list[DialogueEvent]
    zigou_samples: list[ZigouSample]
    current_requirement: CurrentRequirement

def _source_labeled_reference_voice_contract(full_text: str) -> dict[str, Any] | None:
    labeled_lines: list[tuple[str, str]] = []
    for raw_line in str(full_text).splitlines():
        if not raw_line.strip():
            continue
        match = REFERENCE_VOICE_LABEL.fullmatch(raw_line)
        if match is None:
            return None
        label, text = match.groups()
        normalized_label = label.upper()
        if 'REDACTED_1927' in label:
            kind = 'original'
        elif 'REDACTED_1928' in label or 'TTS' in normalized_label:
            kind = 'tts'
        else:
            return None
        if not text.strip():
            raise StageContractError('REDACTED_1929')
        labeled_lines.append((kind, text.strip()))
    if not labeled_lines or not any((kind == 'tts' for kind, _ in labeled_lines)):
        return None
    blocks: list[dict[str, Any]] = []
    for kind, text in labeled_lines:
        visible_characters = _visible_character_count(text)
        if blocks and blocks[-1]['kind'] == kind:
            blocks[-1]['visible_characters'] += visible_characters
            blocks[-1]['line_count'] += 1
        else:
            blocks.append({'kind': kind, 'visible_characters': visible_characters, 'line_count': 1})
    return {'blocks': blocks, 'pattern': [str(block['kind']) for block in blocks]}

def _validate_source_labeled_reference_voice_contract(story_key: str, sequence: list[dict[str, Any]], reference_text: str) -> None:
    contract = _source_labeled_reference_voice_contract(reference_text)
    if contract is None:
        return
    actual_blocks: list[dict[str, Any]] = []
    for node in sequence:
        if not isinstance(node, dict):
            continue
        kind = 'original' if str(node.get('kind', '')) == 'original' else 'tts'
        text = ''.join((str(value) for value in node.get('caption_units', [])))
        visible_characters = _visible_character_count(text)
        if actual_blocks and actual_blocks[-1]['kind'] == kind:
            actual_blocks[-1]['visible_characters'] += visible_characters
        else:
            actual_blocks.append({'kind': kind, 'visible_characters': visible_characters})
    actual_pattern = [str(block['kind']) for block in actual_blocks]
    expected_pattern = list(contract['pattern'])
    if actual_pattern != expected_pattern:
        raise StageContractError(f'{story_key}REDACTED_1930{expected_pattern}REDACTED_1931{actual_pattern}REDACTED_1932')
    expected_tts_blocks = [block for block in contract['blocks'] if block['kind'] == 'tts']
    actual_tts_blocks = [block for block in actual_blocks if block['kind'] == 'tts']
    for index, (expected, actual) in enumerate(zip(expected_tts_blocks, actual_tts_blocks, strict=True), start=1):
        expected_characters = int(expected['visible_characters'])
        maximum_characters = max(expected_characters + 4, round(expected_characters * 1.5))
        if int(actual['visible_characters']) > maximum_characters:
            raise StageContractError(f"{story_key}REDACTED_1933{index}REDACTED_1934{actual['visible_characters']}REDACTED_1935{expected_characters}REDACTED_1936")

def normalize_creative_input(value: Any) -> CreativeInput:
    if not isinstance(value, dict):
        raise StageContractError('REDACTED_1937')
    keys = set(value)
    optional_fields = {'visual_observations', 'visual_groups', 'current_story_scripts'}
    if not set(CREATIVE_INPUT_FIELDS) <= keys or keys - set(CREATIVE_INPUT_FIELDS) - optional_fields:
        raise StageContractError('REDACTED_1938')
    dialogue_events = value.get('dialogue_events')
    zigou_samples = value.get('zigou_samples')
    current_requirement = value.get('current_requirement')
    if not isinstance(dialogue_events, list):
        raise StageContractError('REDACTED_1939')
    if not isinstance(zigou_samples, list):
        raise StageContractError('REDACTED_1940')
    if any((not isinstance(sample, dict) or set(sample) != {'sample_id', 'full_text'} or (not isinstance(sample.get('sample_id'), str)) or (not sample['sample_id'].strip()) or (not isinstance(sample.get('full_text'), str)) or (not sample['full_text'].strip()) for sample in zigou_samples)):
        raise StageContractError('REDACTED_1941')
    sample_ids = [sample['sample_id'] for sample in zigou_samples]
    if len(set(sample_ids)) != len(sample_ids):
        raise StageContractError('REDACTED_1942')
    if not isinstance(current_requirement, dict) or not {'text'} <= set(current_requirement) or set(current_requirement) - {'text', 'modification', 'duration_requirement', 'media_reuse_permission', 'required_original_quotes'}:
        raise StageContractError('REDACTED_1943')
    if not isinstance(current_requirement.get('text'), str):
        raise StageContractError('REDACTED_1944')
    required = current_requirement.get('required_original_quotes', {})
    if not isinstance(required, dict) or any((not isinstance(slot, str) or not isinstance(quotes, list) or (not quotes) or any((not isinstance(q, str) or not any((c.isalnum() for c in q)) for q in quotes)) for slot, quotes in required.items())):
        raise StageContractError('REDACTED_1945')
    modifications = current_requirement.get('modification', [])
    if not isinstance(modifications, list):
        raise StageContractError('REDACTED_1946')
    for row in modifications:
        if not isinstance(row, dict) or set(row) != {'kind', 'user_quote', 'target_text'} or row.get('kind') != 'replace_content':
            raise StageContractError('REDACTED_1947')
        if not isinstance(row['user_quote'], str) or not row['user_quote'].strip() or row['user_quote'] not in current_requirement['text']:
            raise StageContractError('REDACTED_1948')
        if not isinstance(row['target_text'], str) or not row['target_text'].strip() or (not any((row['target_text'] in str(event.get('text', '')) for event in dialogue_events if isinstance(event, dict)))):
            raise StageContractError('REDACTED_1949')
    observations = value.get('visual_observations')
    if observations is not None and (not isinstance(observations, list) or any((not isinstance(row, str) or not row.strip() for row in observations))):
        raise StageContractError('REDACTED_1950')
    current_story_scripts = value.get('current_story_scripts')
    if current_story_scripts is not None and (not isinstance(current_story_scripts, dict) or not current_story_scripts or any((not isinstance(slot, str) or not slot.strip() or (not isinstance(script, str)) or (not script.strip()) for slot, script in current_story_scripts.items()))):
        raise StageContractError('REDACTED_1951')
    return {'dialogue_events': copy.deepcopy(dialogue_events), 'zigou_samples': copy.deepcopy(zigou_samples), 'current_requirement': copy.deepcopy(current_requirement), **({'visual_groups': copy.deepcopy(value['visual_groups'])} if 'visual_groups' in value else {}), **({'visual_observations': copy.deepcopy(observations)} if observations is not None else {}), **({'current_story_scripts': copy.deepcopy(current_story_scripts)} if current_story_scripts is not None else {})}

def _normal_source_id(value: Any) -> str:
    return str(value or '').strip().replace('\\', '/')

def _source_file_identity(package_root: Path, source_id: str) -> dict[str, Any]:
    direct = (package_root / source_id).resolve()
    if direct.is_file():
        source = direct
    else:
        matches = sorted((path.resolve() for path in package_root.rglob(Path(source_id).name) if path.is_file()))
        if len(matches) != 1:
            raise StageContractError(f'REDACTED_1952{source_id}')
        source = matches[0]
    stat = source.stat()
    return {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}

def _derived_dialogue_event_id(source_id: str, segment_id: str) -> str:
    return f'REDACTED_1953{_normal_source_id(source_id)}::{segment_id.strip()}'

def _absolute_timing_rows(index_item: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for segment_index, segment in enumerate(index_item.get('segments', [])):
        if not isinstance(segment, dict):
            continue
        start_us = round(float(segment.get('start', 0)) * 1000000)
        end_us = round(float(segment.get('end', 0)) * 1000000)
        words = []
        for word in segment.get('words', []):
            if not isinstance(word, dict):
                continue
            words.append({'text': str(word.get('word', '')), 'source_start_us': round(float(word.get('start', 0)) * 1000000), 'source_end_us': round(float(word.get('end', 0)) * 1000000)})
        rows.append({'timing_segment_index': segment_index, 'source_start_us': start_us, 'source_end_us': end_us, 'provisional_text': str(segment.get('text', '')).strip(), 'words': words})
    return rows

def _source_timing_words(timing_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    words = [copy.deepcopy(word) for row in timing_rows if isinstance(row, dict) for word in row.get('words', []) if isinstance(word, dict)]
    words.sort(key=lambda row: (int(row.get('source_start_us', -1)), int(row.get('source_end_us', -1))))
    return words

def compile_dialogue_registry(package_root: Path, materials: dict[str, Any]) -> list[DialogueEvent]:
    index_path = package_root / 'REDACTED_1301' / 'REDACTED_1954' / 'material_index.json'
    if not index_path.is_file():
        raise StageContractError(f'REDACTED_1955{index_path}')
    material_index = read_json(index_path)
    index_by_source = {_normal_source_id(item.get('relative_path')).casefold(): item for item in material_index.get('materials', []) if isinstance(item, dict) and _normal_source_id(item.get('relative_path'))}
    try:
        from scripts.aheng_speech_events import pending_transcription_questions
    except ImportError:
        from aheng_speech_events import pending_transcription_questions
    claims_by_segment: dict[str, list[dict[str, Any]]] = {}
    for claim in materials.get('story_claims', []):
        if not isinstance(claim, dict):
            continue
        segment_id = str(claim.get('speech_segment_id', '')).strip()
        if segment_id:
            claims_by_segment.setdefault(segment_id, []).append(claim)
    sources: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    for source_order, material in enumerate(materials.get('materials', []), start=1):
        if not isinstance(material, dict):
            continue
        source_id = _normal_source_id(material.get('file'))
        index_item = index_by_source.get(source_id.casefold(), {})
        timing_rows = _absolute_timing_rows(index_item) if isinstance(index_item, dict) else []
        complete_binding = event_semantic_binding(index_item) if isinstance(index_item, dict) else {}
        complete_fun_text = str(complete_binding.get('raw_fun_asr', {}).get('text', '') if isinstance(complete_binding.get('raw_fun_asr'), dict) else '').strip()
        if material.get('has_human_speech') is True and (not complete_fun_text):
            raise StageContractError(f'{source_id}REDACTED_1956')
        timing_words = _source_timing_words(timing_rows)
        boundaries: list[dict[str, Any]] = []
        human_correction_boundary_ids: list[str] = []
        source_record = {'source_id': source_id, 'source_order': source_order, 'complete_fun_asr_text': complete_fun_text, 'fun_asr_semantic_binding': copy.deepcopy(complete_binding), 'human_correction_boundary_ids': human_correction_boundary_ids, 'timing_source': 'faster_whisper_word_timestamps' if timing_words else 'source_ranges_only_word_timing_unavailable', 'timing_model': str(index_item.get('REDACTED_1957', {}).get('applied_model', 'medium') if isinstance(index_item, dict) and isinstance(index_item.get('REDACTED_1957'), dict) else 'medium'), 'word_timing': timing_words, 'editable_boundaries': boundaries}
        sources.append(source_record)
        review = material.get('speech_extraction_review', {})
        segments = review.get('segments', []) if isinstance(review, dict) else []
        for segment_order, segment in enumerate(segments, start=1):
            if not isinstance(segment, dict):
                continue
            if isinstance(index_item, dict):
                segment = bind_saved_segment_semantics(index_item, segment)
            segment_id = str(segment.get('speech_segment_id', '')).strip()
            start_us = int(segment.get('source_start_us', -1))
            end_us = int(segment.get('source_end_us', -1))
            claims = claims_by_segment.get(segment_id, [])
            locator_text = str(segment.get('provisional_text') or '').strip()
            human_corrected_text = str(segment.get('heard_text') or segment.get('human_corrected_text') or '').strip() if review.get('human_listened') is True else ''
            user_corrections: list[dict[str, Any]] = []
            for claim in claims:
                audio_review = claim.get('audio_edit_review')
                if not isinstance(audio_review, dict) or audio_review.get('review_method') != 'user_listening_correction':
                    continue
                user_corrections.append(validate_assisted_audio_edit_review(audio_review, f"REDACTED_1958{claim.get('candidate_id', segment_id)}REDACTED_1959", segment=segment))
            if len(user_corrections) > 1:
                raise StageContractError(f'{source_id}:{segment_id}REDACTED_1960')
            if user_corrections:
                retained_ranges = user_corrections[0]['retained_ranges']
                if len(retained_ranges) != 1:
                    raise StageContractError(f'{source_id}:{segment_id}REDACTED_1961')
                retained_range = retained_ranges[0]
                human_corrected_text = str(retained_range['spoken_text']).strip()
                start_us = int(retained_range['source_start_us'])
                end_us = int(retained_range['source_end_us'])
            boundary_id = f'REDACTED_1962{segment_id}'
            resolved_text = resolve_segment_text(segment, review=review, explicit_review_text=human_corrected_text)
            current_text = str(resolved_text['current_text']).strip()
            if not current_text:
                raw_fun = resolved_text.get('semantic_binding', {}).get('raw_fun_asr', {})
                resolved_binding = resolved_text.get('semantic_binding', {})
                has_source_context = bool(isinstance(raw_fun, dict) and str(raw_fun.get('text', '')).strip()) or bool(isinstance(resolved_binding, dict) and str(resolved_binding.get('source_context_ref') or '').strip())
                if not has_source_context and (not claims and str(segment.get('speech_role', '')) not in STORY_SPEECH_ROLES):
                    continue
                if not has_source_context:
                    raise StageContractError(f'{source_id}:{segment_id}REDACTED_1963')
            segment_boundary = {'boundary_id': boundary_id, 'speech_segment_id': segment_id, 'source_start_us': start_us, 'source_end_us': end_us, 'current_text': current_text, 'text_status': resolved_text['authority'], 'text_version': resolved_text['text_version'], 'raw_fun_asr_text': resolved_text['raw_fun_asr_text'], 'correction': copy.deepcopy(resolved_text['correction']), 'semantic_binding': copy.deepcopy(resolved_text['semantic_binding']), 'semantic_availability': str(resolved_text.get('semantic_availability', '')), 'review_issue': str(segment.get('review_issue') or segment.get('listening_review_issue') or ''), 'pending_transcription_questions': pending_transcription_questions(segment, resolved=resolved_text)}
            boundaries.append(segment_boundary)
            if human_corrected_text:
                human_correction_boundary_ids.append(boundary_id)
            claim_relations = {key: copy.deepcopy(claims[0][key]) for key in ('take_id', 'take_relation', 'question_event_id', 'answer_event_id', 'relationship_source') if claims and key in claims[0]}
            if claims and any((key in claim_relations for key in ('take_id', 'take_relation', 'question_event_id', 'answer_event_id'))):
                claim_relations.setdefault('relationship_source', 'materials.story_claims')
            rows.append({'speech_segment_id': segment_id, 'source_id': source_id, 'source_order': source_order, 'segment_order': segment_order, 'boundary_id': boundary_id, 'text_status': 'human_listened_verbatim' if review.get('human_listened') is True else 'provisional_requires_listening_review', 'speech_role': segment.get('speech_role'), 'speech_role_corrections': copy.deepcopy(segment.get('speech_role_corrections', [])), 'speaker_line_id': segment.get('speaker_line_id'), 'speaker_gender': segment.get('speaker_gender', 'unknown'), 'availability': str(segment.get('availability', 'usable')), 'material_candidate_id': str(claims[0].get('candidate_id', '') if claims else '').strip(), 'claim_relations': claim_relations})
    source_by_id = {_normal_source_id(source.get('source_id')).casefold(): source for source in sources if _normal_source_id(source.get('source_id'))}
    result: list[DialogueEvent] = []
    seen_event_ids: set[str] = set()
    event_order = 0
    for speech_segment in rows:
        source_id = _normal_source_id(speech_segment.get('source_id'))
        source = source_by_id.get(source_id.casefold(), {})
        boundaries = {str(boundary.get('boundary_id', '')): boundary for boundary in source.get('editable_boundaries', []) if isinstance(boundary, dict)}
        segment_id = str(speech_segment.get('speech_segment_id', '')).strip()
        boundary = boundaries.get(str(speech_segment.get('boundary_id', '')), {})
        text = str(boundary.get('current_text', '')).strip()
        start_us = int(boundary.get('source_start_us', -1))
        end_us = int(boundary.get('source_end_us', -1))
        semantic_binding = boundary.get('semantic_binding', {})
        has_source_semantics = bool(isinstance(semantic_binding, dict) and (isinstance(semantic_binding.get('raw_fun_asr'), dict) and str(semantic_binding['raw_fun_asr'].get('text', '')).strip() or str(semantic_binding.get('source_context_ref') or '').strip()))
        if not segment_id or (text and (not any((character.isalnum() or character == '_' for character in text)))) or (not text and (not has_source_semantics)) or (start_us < 0) or (end_us <= start_us):
            continue
        source_event_id = _derived_dialogue_event_id(source_id, segment_id)
        if source_event_id in seen_event_ids:
            raise StageContractError(f'REDACTED_1964{source_event_id}')
        words = [{'text': str(word.get('text', '')), 'source_start_us': int(word.get('source_start_us', -1)), 'source_end_us': int(word.get('source_end_us', -1))} for word in source.get('word_timing', []) if isinstance(word, dict) and int(word.get('source_end_us', -1)) > start_us and (int(word.get('source_start_us', -1)) < end_us)]
        event_reference = semantic_binding.get('event_text_reference', {}) if isinstance(semantic_binding, dict) else {}
        owns_source_context = bool(isinstance(event_reference, dict) and event_reference.get('context_owner') is True)
        source_context_ref = str(semantic_binding.get('source_context_ref') or '' if isinstance(semantic_binding, dict) else '')
        event_order += 1
        seen_event_ids.add(source_event_id)
        result.append({'source_event_id': source_event_id, 'material_candidate_id': str(speech_segment.get('material_candidate_id') or source_event_id), 'source_id': source_id, 'source_order': int(speech_segment.get('source_order', 0)), 'event_order': event_order, 'text': text, 'text_status': str(boundary.get('text_status', speech_segment.get('text_status', ''))), 'speech_role': str(speech_segment.get('speech_role', '')), 'speaker_line_id': str(speech_segment.get('speaker_line_id', '')), 'speaker_gender': str(speech_segment.get('speaker_gender', 'unknown')), 'availability': str(speech_segment.get('availability', 'usable')), 'complete_source_transcript': str(source.get('complete_fun_asr_text', '') if owns_source_context else ''), 'complete_source_transcript_ref': source_context_ref, 'text_version': str(boundary.get('text_version', '')), 'transcription_correction': copy.deepcopy(boundary.get('correction')), 'speech_role_correction': copy.deepcopy((speech_segment.get('speech_role_corrections') or [None])[-1]), 'speech_role_corrections': copy.deepcopy(speech_segment.get('speech_role_corrections', [])), 'event_fun_asr_text': str(boundary.get('raw_fun_asr_text', '')), 'semantic_binding': copy.deepcopy(semantic_binding), 'semantic_availability': str(boundary.get('semantic_availability', '')), 'review_issue': str(boundary.get('review_issue', '')), 'pending_transcription_questions': copy.deepcopy(boundary.get('pending_transcription_questions', [])), 'source_range': {'source_start_us': start_us, 'source_end_us': end_us}, 'word_timing': words, 'timing_model': str(source.get('timing_model', 'medium')), **copy.deepcopy(speech_segment.get('claim_relations', {})), 'take_id': str(speech_segment.get('claim_relations', {}).get('take_id') or source_id), 'take_relation': str(speech_segment.get('claim_relations', {}).get('take_relation') or 'same_source_take')})
    text_events = [event for event in result if str(event.get('text', '')).strip()]
    try:
        selectable_units = build_dialogue_text_units(text_events)
    except SmartEditError as exc:
        raise StageContractError(str(exc)) from exc
    for event in result:
        event_id = str(event.get('source_event_id', ''))
        event['dialogue_units'] = copy.deepcopy(selectable_units.get(event_id, []))
        leading_direction = leading_production_direction_prefix(str(event.get('text', '')))
        if leading_direction is not None:
            try:
                from scripts.aheng_smart_edit import saved_prestory_prefix_position, saved_prestory_prefix_confirmation
            except ImportError:
                from aheng_smart_edit import saved_prestory_prefix_position, saved_prestory_prefix_confirmation
            index_item = index_by_source.get(str(event.get('source_id', '')).casefold(), {})
            leading_direction = saved_prestory_prefix_confirmation(index_item, event) or leading_direction
            saved_prefix = saved_prestory_prefix_position(index_item, event)
            prefix_end = int(leading_direction['transcript_character_end'])
            event['original_prefix_exclusion'] = {**leading_direction, **(saved_prefix or {}), 'authoritative_text_ref': {'source_event_id': event_id, 'text_version': str(event.get('text_version', '')), 'transcript_character_start': 0, 'transcript_character_end': len(str(event.get('text', '')))}, 'excluded_text_unit_ids': [str(unit.get('unit_id', '')) for unit in event['dialogue_units'] if isinstance(unit, dict) and int(unit.get('transcript_character_start', -1)) < prefix_end and str(unit.get('unit_id', ''))]}
    return result

def _registered_complete_successful_take(event: DialogueEvent) -> bool:
    if event.get('complete_successful_event_range_available') is not True or isinstance(event.get('original_prefix_exclusion'), dict):
        return False
    successful_range = event.get('successful_take_range')
    if not isinstance(successful_range, dict):
        return False
    try:
        event_start, event_end = dialogue_audio_bounds(event)
        return int(successful_range['source_start_us']) == event_start and int(successful_range['source_end_us']) == event_end
    except (KeyError, TypeError, ValueError, SmartEditError):
        return False

def _source_voice_route(event: DialogueEvent, *, acoustic_alignment_ready: bool=False, selected_text_localization_pending: bool=False) -> tuple[str, str, list[str]]:
    text = str(event.get('text', '')).strip()
    if str(event.get('availability', 'usable')) == 'reject':
        return ('context_only', 'material_event_rejected_for_audio', [])
    if not text:
        return ('context_only', 'source_context_without_event_text', [])
    if event.get('pending_transcription_questions') or (event.get('text_status') not in {'human_listened_verbatim', 'explicit_human_correction'} and 'REDACTED_1965' in str(event.get('review_issue', ''))):
        return ('context_only', 'transcription_requires_user_correction', [])
    binding = event.get('semantic_binding', {})
    position = binding.get('position_basis', {}) if isinstance(binding, dict) else {}
    if not isinstance(position, dict):
        position = {}
    method = str(position.get('method', '')).strip()
    supports_keep = position.get('supports_keep_original') is True
    complete_successful_take = _registered_complete_successful_take(event)
    has_text_units = bool(event.get('dialogue_units'))
    if method == 'locator_only_semantic_localization_pending' and (not acoustic_alignment_ready) and (not selected_text_localization_pending):
        return ('context_only', 'acoustic_alignment_quality_unproven', [])
    if has_text_units and isinstance(event.get('original_prefix_exclusion'), dict):
        if event['original_prefix_exclusion'].get('disposition') != 'confirmed_exclude_from_original':
            return ('context_only', 'unresolved_prefix_requires_material_context', [])
        return ('trim_original_only', 'confirmed_prefix_requires_retained_body_boundary', ['trim_original'])
    if supports_keep:
        decisions = ['keep_original']
        if has_text_units:
            decisions.append('trim_original')
        return ('original_ready', 'verified_event_audio_position', decisions)
    if complete_successful_take:
        decisions = ['keep_original']
        if has_text_units:
            decisions.append('trim_original')
        return ('original_ready', 'registered_complete_successful_take', decisions)
    if method == 'natural_event_locator_range' and has_text_units:
        return ('trim_original_only', 'event_requires_selected_text_localization', ['trim_original'])
    if method == 'locator_only_semantic_localization_pending':
        if has_text_units and acoustic_alignment_ready:
            return ('trim_original_only', 'verified_saved_acoustic_alignment', ['trim_original'])
        if has_text_units and selected_text_localization_pending:
            return ('trim_original_only', 'successful_take_requires_selected_text_localization', ['trim_original'])
        return ('context_only', 'acoustic_alignment_quality_unproven', [])
    if method in {'whole_event_locator_range', 'whole_source_context_range'}:
        if has_text_units and selected_text_localization_pending:
            return ('trim_original_only', 'successful_take_requires_selected_text_localization', ['trim_original'])
        return ('tts_restatement_only', 'coarse_window_is_not_an_editable_utterance', ['tts_restatement'])
    if has_text_units and event.get('source_range'):
        return ('trim_original_only', 'event_requires_selected_text_localization', ['trim_original'])
    return ('tts_restatement_only', 'semantic_event_has_no_reliable_audio_position', ['tts_restatement'])

def _merged_intersection_duration_us(ranges: list[tuple[int, int]], start_us: int, end_us: int) -> int:
    intersections = sorted(((max(start_us, left), min(end_us, right)) for left, right in ranges if max(start_us, left) < min(end_us, right)))
    merged: list[list[int]] = []
    for left, right in intersections:
        if merged and left <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], right)
        else:
            merged.append([left, right])
    return sum((right - left for left, right in merged))

def _effective_voice_duration_us(index_item: dict[str, Any], successful_take_range: dict[str, int] | None) -> int:
    if not isinstance(successful_take_range, dict):
        return 0
    start_us = successful_take_range.get('source_start_us')
    end_us = successful_take_range.get('source_end_us')
    if type(start_us) is not int or type(end_us) is not int or (not 0 <= start_us < end_us):
        return 0
    review = index_item.get('speech_activity_review', {})
    if not isinstance(review, dict):
        return 0
    measured: list[tuple[int, int]] = []
    for row in review.get('time_map', []):
        if not isinstance(row, dict):
            continue
        left, right = (row.get('source_start_us'), row.get('source_end_us'))
        if type(left) is int and type(right) is int and (0 <= left < right):
            measured.append((left, right))
    if not measured:
        for row in review.get('REDACTED_1966', []):
            if not isinstance(row, dict):
                continue
            try:
                left = round(float(row['source_start']) * 1000000)
                right = round(float(row['source_end']) * 1000000)
            except (KeyError, TypeError, ValueError):
                continue
            if 0 <= left < right:
                measured.append((left, right))
    return _merged_intersection_duration_us(measured, start_us, end_us)

def select_quick_take_bindings(dialogue_events: list[DialogueEvent], *, minimum_effective_voice_us: int=QUICK_TAKE_MINIMUM_EFFECTIVE_VOICE_US, slot_genders: dict[str, str] | None=None, required_quotes_by_slot: dict[str, list[str]] | None=None, source_genders: dict[str, str] | None=None) -> dict[str, dict[str, Any]]:
    if isinstance(minimum_effective_voice_us, bool) or not isinstance(minimum_effective_voice_us, int) or minimum_effective_voice_us < 1:
        raise StageContractError('REDACTED_1967')

    def presenter_gender(event: DialogueEvent) -> str:
        gender = str(event.get('speaker_gender', '')).strip()
        if slot_genders is not None and gender in {'', 'unknown'}:
            observed = (source_genders or {}).get(str(event.get('source_id', '')))
            if observed in {'male', 'female'}:
                return observed
        return gender
    eligible: list[DialogueEvent] = []
    for event in dialogue_events:
        if not isinstance(event, dict):
            continue
        if str(event.get('availability', 'usable')) != 'usable' or str(event.get('speech_role', '')) == 'production_direction' or event.get('original_voice_available') is not True or (event.get('complete_successful_event_range_available') is not True) or (event.get('pending_transcription_questions') and event.get('text_status') not in {'human_listened_verbatim', 'explicit_human_correction'}) or (int(event.get('effective_voice_duration_us', 0) or 0) < minimum_effective_voice_us) or (not isinstance(event.get('successful_take_range'), dict)):
            continue
        allowed = {str(value) for value in event.get('allowed_voice_decisions', [])}
        if not allowed.intersection({'keep_original', 'trim_original'}):
            continue
        eligible.append(event)
    best_by_speaker: dict[str, DialogueEvent] = {}
    for event in eligible:
        speaker = str(event.get('speaker_line_id', '')).strip() or 'REDACTED_1968'
        current = best_by_speaker.get(speaker)
        ranking = (-int(event.get('effective_voice_duration_us', 0)), int(event.get('source_order', 0)), int(event.get('event_order', 0)), str(event.get('source_event_id', '')))
        current_ranking = (-int(current.get('effective_voice_duration_us', 0)), int(current.get('source_order', 0)), int(current.get('event_order', 0)), str(current.get('source_event_id', ''))) if isinstance(current, dict) else None
        if current_ranking is None or ranking < current_ranking:
            best_by_speaker[speaker] = event
    selected = sorted(best_by_speaker.values(), key=lambda event: (int(event.get('source_order', 0)), int(event.get('event_order', 0)), str(event.get('source_event_id', ''))))[:len(QUICK_TAKE_SLOTS)]
    if slot_genders is not None:
        assignments = []
        for slot, gender in slot_genders.items():
            choices = [event for event in eligible if presenter_gender(event) == gender and event.get('speech_role') == 'host_delivery' and all((''.join(quote.split()) in ''.join(event.get('text', '').split()) for quote in (required_quotes_by_slot or {}).get(slot, [])))]
            if choices:
                event = min(choices, key=lambda row: (-int(row.get('effective_voice_duration_us', 0)), int(row.get('source_order', 0)), int(row.get('event_order', 0)), str(row.get('source_event_id', ''))))
                assignments.append((slot, event))
    else:
        assignments = list(zip(QUICK_TAKE_SLOTS, selected, strict=False))
    bindings: dict[str, dict[str, Any]] = {}
    for slot, event in assignments:
        gender = presenter_gender(event)
        bindings[slot] = {'slot': slot, 'source_event_id': str(event['source_event_id']), 'source_id': str(event['source_id']), 'successful_take_range': copy.deepcopy(event['successful_take_range']), 'effective_voice_duration_us': int(event['effective_voice_duration_us']), 'speaker_line_id': str(event.get('speaker_line_id', '')), 'speaker_gender': gender, 'cover_person_role': 'male_host' if gender == 'male' else 'female_host' if gender == 'female' else 'actual_speaker'}
    return bindings

def deterministic_quick_take_story(slot: str, binding: dict[str, Any], creative_input: CreativeInput) -> dict[str, Any]:
    events = {str(event.get('source_event_id', '')): event for event in creative_input.get('dialogue_events', []) if isinstance(event, dict)}
    event_id = str(binding.get('source_event_id', ''))
    event = events.get(event_id)
    if not isinstance(event, dict) or event.get('reserved_for_quick_take') is not True:
        raise StageContractError(f'{slot}REDACTED_1969')
    if str(event.get('quick_take_slot', '')) != slot:
        raise StageContractError(f'{slot}REDACTED_1970')
    caption_units = [str(unit.get('text', '')) for unit in event.get('dialogue_units', []) if isinstance(unit, dict) and str(unit.get('text', ''))]
    if not caption_units:
        caption_units = [str(event.get('text', ''))]
    if not caption_units or ''.join(caption_units) != str(event.get('text', '')):
        raise StageContractError(f'{slot}REDACTED_1971')
    caption_units = [str(event['text'])]
    sample_ids = [str(sample.get('sample_id', '')) for sample in creative_input.get('zigou_samples', []) if isinstance(sample, dict) and str(sample.get('sample_id', ''))]
    if not sample_ids:
        raise StageContractError(f'{slot}REDACTED_1972')
    return {'story_key': slot, 'context_turn_ids': [event_id], 'selected_voice_sequence': [event_id], 'reference_binding': 'provided_context', 'reference_sample_id': sample_ids[0], 'reference_sample_ids': sample_ids, 'conversion_mode': 'one_take_quick', 'voice_sequence': [{'kind': 'original', 'source_event_id': event_id, 'caption_units': caption_units}], 'overlays': [], 'packaging_owner': 'execution'}

def build_creative_input(package_root: Path, *, instruction: str='', validated_materials: dict[str, Any] | None=None, reference_sample_ids: list[str] | None=None, retain_timing: bool=False) -> CreativeInput:
    materials = validated_materials if isinstance(validated_materials, dict) else read_json(package_root / 'REDACTED_1297' / 'materials.json')
    samples_by_id = {identity: {'lines': [{'text': text} for _, text in sorted(lines.items())]} for identity, lines in load_zigou_corpus().items()}
    try:
        from scripts.aheng_editorial_profile import apply_profile_materials
    except ImportError:
        from aheng_editorial_profile import apply_profile_materials
    materials = apply_profile_materials(package_root, materials)
    requirement = current_requirement_for_package(package_root)
    requirement_text = str(requirement.get('text', '')).strip()
    try:
        operation = current_operation_for_package(package_root) or {}
    except RuntimeError:
        operation = {}
    retained_reference_ids: list[str] = []
    if operation.get('kind') in {'story', 'copy'}:
        for slot in operation.get('scope_slots', []):
            story_path = package_root / 'REDACTED_1297' / f'{str(slot).strip().upper()}_story.json'
            if not story_path.is_file():
                continue
            story = read_json(story_path)
            model = story.get('writing_context', {}).get('reference_story_model', {})
            source = model.get('source', {}) if isinstance(model, dict) else {}
            sample_id = str(source.get('sample_id', '')).strip()
            sequence = model.get('full_sequence') if isinstance(model, dict) else None
            lines = [str(row.get('source_line', '')).strip() for row in sequence or [] if isinstance(row, dict)]
            positions = [row.get('source_position') for row in sequence or [] if isinstance(row, dict)]
            expected_id = 'user_reference_' + hashlib.sha256('\n'.join(lines).encode('utf-8')).hexdigest()[:24] if lines else ''
            if not sample_id.startswith('user_reference_') or not isinstance(sequence, list) or (not lines) or (len(lines) != len(sequence)) or any((not line for line in lines)) or (positions != list(range(1, len(sequence) + 1))) or (expected_id != sample_id):
                continue
            samples_by_id[sample_id] = {'lines': [{'text': line} for line in lines]}
            if sample_id not in retained_reference_ids:
                retained_reference_ids.append(sample_id)
    custom_reference_quotes = list(requirement.get('creative_reference_quotes', []))
    external_reference_media = list(requirement.get('creative_reference_media', []))
    if str(requirement.get('change_kind', 'production')) in {'subtitle', 'visual'}:
        raise StageContractError('REDACTED_1973')
    if instruction.strip() and instruction.strip() != requirement_text:
        raise StageContractError('REDACTED_1974')
    if custom_reference_quotes:
        if external_reference_media:
            try:
                from scripts.aheng_external_reference import validate_external_references
            except ImportError:
                from aheng_external_reference import validate_external_references
            if validate_external_references(external_reference_media) != custom_reference_quotes:
                raise StageContractError('REDACTED_1975')
        reference_samples = creative_reference_samples_from_quotes('\n'.join(custom_reference_quotes), custom_reference_quotes)
    else:
        selected_sample_ids = requirement.get('creative_reference_selection', {}).get('sample_ids', []) or resolve_zigou_reference_ids(requirement_text, samples_by_id)
        reference_sample_ids = selected_sample_ids or reference_sample_ids or retained_reference_ids or writer_reference_candidate_ids(samples_by_id)
        if not reference_sample_ids:
            raise StageContractError('REDACTED_1976')
        missing_reference_ids = [sample_id for sample_id in reference_sample_ids if sample_id not in samples_by_id]
        if missing_reference_ids:
            raise StageContractError(f'REDACTED_1977{missing_reference_ids}')
        reference_samples = [{'sample_id': sample_id, 'full_text': '\n'.join((str(line.get('text', '')) for line in samples_by_id[sample_id].get('lines', []) if isinstance(line, dict)))} for sample_id in reference_sample_ids]
    if operation.get('kind') in {'full_production', 'story', 'copy'}:
        requirement_text = creative_requirement_from_quotes(operation.get('user_text', ''), operation.get('creative_user_quotes', []), fallback_to_operation=False)
        try:
            from scripts.aheng_user_evidence import confirmed_requirement_from_evidence
        except ImportError:
            from aheng_user_evidence import confirmed_requirement_from_evidence
        approved = confirmed_requirement_from_evidence(operation.get('user_instruction_evidence', []))
        if approved:
            requirement_text = '\n'.join(filter(None, (requirement_text, approved)))
    tts_only = operation.get('requested_voice_route') == 'tts_only'
    dialogue_events = compile_dialogue_registry(package_root, materials)
    material_index = read_json(package_root / 'REDACTED_1301' / 'REDACTED_1954' / 'material_index.json')
    index_by_source = {_normal_source_id(item.get('relative_path')).casefold(): item for item in material_index.get('materials', []) if isinstance(item, dict) and _normal_source_id(item.get('relative_path'))}
    fact_quotes = operation.get('creative_facts_quotes', []) if isinstance(operation, dict) else []
    material_rows = [row for row in materials.get('materials', []) if isinstance(row, dict)]
    observed_no_human_speech = bool(material_rows) and all((row.get('has_human_speech') is False for row in material_rows))
    fact_only_without_speech = bool(fact_quotes) and (not dialogue_events) and observed_no_human_speech
    automatic_visual_tts = bool(not dialogue_events and observed_no_human_speech and (not str(operation.get('requested_voice_route', '')).strip()))
    if not dialogue_events and (not tts_only) and (not fact_only_without_speech) and (not automatic_visual_tts):
        raise StageContractError('REDACTED_1978')
    for event in dialogue_events:
        event_id = str(event.get('source_event_id', ''))
        unresolved_trim_mapping = any((str(unit.get('alignment_method', '')) == 'unresolved_text_only' for unit in event['dialogue_units'] if isinstance(unit, dict)))
        event['trim_original_available'] = bool(event['dialogue_units'])
        event['trim_original_requires_localization'] = unresolved_trim_mapping
        leading_direction = copy.deepcopy(event.get('original_prefix_exclusion'))
        if leading_direction is not None:
            prefix_end = int(leading_direction['transcript_character_end'])
            if leading_direction.get('disposition') == 'confirmed_exclude_from_original':
                original_text = str(event.get('text', ''))
                event['original_context_text'] = original_text
                event['text'] = original_text[prefix_end:].lstrip('REDACTED_1979')
                prefix_end = len(original_text) - len(event['text'])
                event['effective_text_character_start'] = prefix_end
                event['dialogue_units'] = [unit for unit in event['dialogue_units'] if int(unit.get('transcript_character_end', -1)) > prefix_end]
        alignment_quality: dict[str, Any] = {'passed': False, 'status': 'not_required'}
        position_basis = event.get('semantic_binding', {}).get('position_basis', {})
        complete_event_range = complete_selected_successful_event_range(package_root, event, [str(unit.get('unit_id', '')) for unit in event['dialogue_units']])
        complete_event_range_available = bool(complete_event_range)
        event['complete_successful_event_range_available'] = complete_event_range_available
        if complete_event_range_available:
            event['successful_take_range'] = copy.deepcopy(complete_event_range)
        event['effective_voice_duration_us'] = _effective_voice_duration_us(index_by_source.get(_normal_source_id(event.get('source_id')).casefold(), {}), complete_event_range)
        if isinstance(position_basis, dict) and position_basis.get('method') == 'locator_only_semantic_localization_pending':
            try:
                alignment_quality = saved_source_alignment_quality(package_root, event)
            except (OSError, ValueError, SmartEditError) as exc:
                alignment_quality = {'passed': False, 'status': 'invalid', 'error': str(exc)}
        event['source_alignment_quality'] = copy.deepcopy(alignment_quality)
        alignment_not_attempted = alignment_quality.get('status') == 'missing'
        source_material = next((row for row in materials.get('materials', []) if isinstance(row, dict) and row.get('file') == event.get('source_id')), {})
        registered_successful_excerpt_available = bool(isinstance(source_material, dict) and any((isinstance(take, dict) and take.get('status') == 'successful' for take in (source_material.get('contextual_take_review', {}) or {}).get('takes', []))) and _writing_dialogue_turns(event, materials))
        if registered_successful_excerpt_available:
            event['registered_successful_excerpt_available'] = True
        route, route_reason, allowed_voice_decisions = _source_voice_route(event, acoustic_alignment_ready=alignment_quality.get('passed') is True, selected_text_localization_pending=registered_successful_excerpt_available or (alignment_not_attempted and (complete_event_range_available or alignment_quality.get('selected_text_localization_pending') is True)))
        event['source_voice_route'] = route
        event['source_voice_route_reason'] = route_reason
        event['allowed_voice_decisions'] = allowed_voice_decisions
        event['original_voice_available'] = route in {'original_ready', 'trim_original_only'}
        event['original_voice_localization_ready'] = route == 'original_ready'
        event['requires_voice_localization'] = route == 'trim_original_only'
        event['trim_original_available'] = 'trim_original' in allowed_voice_decisions
        event['original_voice_unavailable_reason'] = '' if event['original_voice_available'] else route_reason
        event['reserved_for_quick_take'] = False
        if not retain_timing:
            event.pop('word_timing', None)
            event.pop('timing_model', None)
        binding = event.get('semantic_binding')
        if isinstance(binding, dict):
            position = binding.get('position_basis')
            if isinstance(position, dict) and (not retain_timing):
                reference_words = position.pop('reference_words', [])
                position['reference_word_count'] = len(reference_words) if isinstance(reference_words, list) else 0
    quick_bindings = operation.get('quick_take_bindings', {}) if isinstance(operation, dict) else {}
    if isinstance(quick_bindings, dict):
        event_by_id = {str(event.get('source_event_id', '')): event for event in dialogue_events if isinstance(event, dict)}
        for slot, binding in quick_bindings.items():
            if not isinstance(binding, dict):
                continue
            event = event_by_id.get(str(binding.get('source_event_id', '')))
            if isinstance(event, dict):
                event['reserved_for_quick_take'] = True
                event['quick_take_slot'] = str(slot).upper()
    current_requirement: CurrentRequirement = {'text': requirement_text}
    if requirement.get('required_original_quotes'):
        current_requirement['required_original_quotes'] = copy.deepcopy(requirement['required_original_quotes'])
    if requirement.get('media_reuse_permission'):
        current_requirement['media_reuse_permission'] = copy.deepcopy(requirement['media_reuse_permission'])
    duration_requirement = duration_requirement_from_text(str(operation.get('user_text') or requirement_text))
    if duration_requirement.get('kind') == 'unbounded':
        current_requirement['duration_requirement'] = duration_requirement
    if requirement.get('modification'):
        current_requirement['modification'] = copy.deepcopy(requirement['modification'])
    creative_input: CreativeInput = {'dialogue_events': dialogue_events, 'zigou_samples': reference_samples, 'current_requirement': current_requirement}
    return normalize_creative_input(creative_input)

def _dialogue_authoring_constraints(event: dict[str, Any]) -> dict[str, Any]:
    fields = ('source_event_id', 'text', 'speech_role', 'speaker_line_id', 'speaker_gender', 'availability')
    missing = [key for key in fields if not isinstance(event.get(key), str)]
    identity = str(event.get('source_event_id', ''))
    if missing or not identity:
        raise StageContractError(f"REDACTED_1980{identity or 'REDACTED_1981'}: {missing or ['source_event_id']}")
    gender = event['speaker_gender']
    if gender not in {'male', 'female', 'unknown', ''}:
        raise StageContractError(f'{identity}REDACTED_1982{gender}')
    return {**{key: event[key] for key in fields}, 'original_selectable': event['availability'] == 'usable' and event['speech_role'] != 'production_direction' and (event.get('original_voice_available') is True) and bool({'keep_original', 'trim_original'}.intersection((str(value) for value in event.get('allowed_voice_decisions', [])))), 'allowed_voice_decisions': [str(value) for value in event.get('allowed_voice_decisions', [])], 'question_event_id': str(event.get('question_event_id') or ''), 'answer_event_id': str(event.get('answer_event_id') or ''), 'host_gender': gender if event['speech_role'] == 'host_delivery' and gender in {'male', 'female'} else None}

def _model_visible_dialogue_events(events: list[DialogueEvent], *, original_ids_by_slot: dict[str, set[str]], restatement_ids_by_slot: dict[str, set[str]]) -> list[DialogueEvent]:
    visible: list[DialogueEvent] = []
    group_index: dict[tuple[str, tuple[str, ...], tuple[str, ...]], int] = {}

    def route_rank(event: DialogueEvent) -> tuple[int, int]:
        route = str(event.get('source_voice_route', ''))
        return ({'original_ready': 3, 'trim_original_only': 2, 'tts_restatement_only': 1}.get(route, 0), 1 if event.get('availability') == 'usable' else 0)
    for event in events:
        identity = str(event.get('source_event_id', ''))
        text = str(event.get('text', '')).strip()
        if not text or str(event.get('availability', 'usable')) == 'reject' or event.get('speech_role') == 'production_direction' or event.get('pending_transcription_questions') or ('REDACTED_1965' in str(event.get('review_issue', '')) and event.get('text_status') not in {'human_listened_verbatim', 'explicit_human_correction'}):
            continue
        original_slots = tuple((slot for slot, values in original_ids_by_slot.items() if identity in values))
        restatement_slots = tuple((slot for slot, values in restatement_ids_by_slot.items() if identity in values))
        key = (''.join(text.split()), original_slots, restatement_slots)
        previous_index = group_index.get(key)
        if previous_index is None:
            group_index[key] = len(visible)
            visible.append(event)
            continue
        if route_rank(event) > route_rank(visible[previous_index]):
            visible[previous_index] = event
    return visible

def _writing_dialogue_turn(event: DialogueEvent, materials: dict[str, Any]) -> dict[str, Any]:
    turn = _model_dialogue_turn(event)
    full_text = str(event.get('complete_source_transcript', ''))
    if not full_text or turn['text'] != full_text:
        return turn
    source = next((row for row in materials.get('materials', []) if row.get('file') == event.get('source_id')), {})
    if source.get('semantic_transcript', {}).get('text') != full_text:
        return turn
    prefix_end = 0
    for take in (source.get('contextual_take_review') or {}).get('takes', []):
        if take.get('status') != 'context' or take.get('transcript_character_start') != prefix_end or take.get('body_character_start') is not None:
            break
        end = take.get('transcript_character_end')
        if not isinstance(end, int) or not prefix_end < end <= len(full_text):
            break
        prefix_end = end
    if prefix_end:
        turn['text'] = full_text[prefix_end:]
        turn['transcript_character_start'] += prefix_end
        if turn['source_context_character_start'] is not None:
            turn['source_context_character_start'] += prefix_end
    return turn

def _model_dialogue_turn(event: DialogueEvent) -> dict[str, Any]:
    text = str(event.get('text', ''))
    offset = int(event.get('effective_text_character_start', 0) or 0)
    semantic = event.get('semantic_binding', {})
    reference = semantic.get('event_text_reference', {})
    context_start = None
    reference_text = str(reference.get('text', ''))
    if reference_text == text or (offset and reference_text == event.get('original_context_text')):
        if reference.get('mode') == 'transcript_character_range':
            context_start = int(reference['transcript_character_start'])
        elif reference.get('mode') == 'source_context' and reference.get('context_owner') is True:
            context_start = 0
        if context_start is not None and reference_text != text:
            context_start += offset
    return {'source_event_id': str(event['source_event_id']), 'source_id': str(event.get('source_id', '')), 'source_order': int(event.get('source_order', 0)), 'event_order': int(event.get('event_order', 0)), 'text': text, 'transcript_character_start': offset, 'transcript_character_end': offset + len(text), 'source_context_ref': str(semantic.get('source_context_ref', '')), 'source_context_character_start': context_start}

def _writing_dialogue_turns(event: DialogueEvent, materials: dict[str, Any]) -> list[dict[str, Any]]:
    turn = _model_dialogue_turn(event)
    role_correction = event.get('speech_role_correction')
    role_authorization = role_correction.get('authorization', {}) if isinstance(role_correction, dict) else {}
    if isinstance(role_correction, dict) and isinstance(role_authorization, dict) and (role_correction.get('corrected_speech_role') == 'story_dialogue') and (role_authorization.get('character_start') == 0) and (role_authorization.get('character_end') == len(turn['text'])) and (role_authorization.get('corrected_text') == turn['text']):
        return [turn]
    source = next((row for row in materials.get('materials', []) if row.get('file') == event.get('source_id')), {})
    full_text = str(source.get('semantic_transcript', {}).get('text', ''))
    segment = next((s for s in source.get('speech_extraction_review', {}).get('segments', []) if _derived_dialogue_event_id(str(source.get('file', '')), str(s.get('speech_segment_id', ''))) == event.get('source_event_id')), {})
    if segment:
        if pending_transcription_questions(segment):
            return []
    if segment.get('transcription_corrections'):
        try:
            from scripts.aheng_speech_events import corrected_writing_ranges
        except ImportError:
            from aheng_speech_events import corrected_writing_ranges
        try:
            ranges = corrected_writing_ranges(segment, source)
        except ValueError as exc:
            raise StageContractError(str(exc)) from exc
        offset = int(turn['transcript_character_start'])
        return [{**turn, 'text': turn['text'][max(left, offset) - offset:min(right, offset + len(turn['text'])) - offset], 'transcript_character_start': max(left, offset), 'transcript_character_end': min(right, offset + len(turn['text'])), 'source_context_character_start': None} for left, right in ranges if min(right, offset + len(turn['text'])) > max(left, offset)]
    start = turn.get('source_context_character_start')
    if start is None and full_text == turn['text']:
        start = 0
    review = source.get('contextual_take_review') or {}
    takes = review.get('takes', [])
    if not takes:
        return [_writing_dialogue_turn(event, materials)]
    if not isinstance(start, int) or full_text[start:start + len(turn['text'])] != turn['text']:
        raise StageContractError(f"REDACTED_1983{turn['source_event_id']}REDACTED_1984")
    spans = []
    for take in takes:
        if take.get('status') != 'successful':
            continue
        left = max(start, int(take.get('body_character_start') or take['transcript_character_start']))
        right = min(start + len(turn['text']), int(take['transcript_character_end']))
        if right <= left:
            continue
        spans.append({**turn, 'text': full_text[left:right], 'transcript_character_start': turn['transcript_character_start'] + left - start, 'transcript_character_end': turn['transcript_character_start'] + right - start, 'source_context_character_start': left})
    return spans

def writing_dialogue_spans(events: list[DialogueEvent], materials: dict[str, Any], *, original_ids_by_slot: dict[str, set[str]] | None=None, restatement_ids_by_slot: dict[str, set[str]] | None=None) -> list[dict[str, Any]]:
    visible = _model_visible_dialogue_events(events, original_ids_by_slot=original_ids_by_slot or {}, restatement_ids_by_slot=restatement_ids_by_slot or {})
    reviewed_visible: list[DialogueEvent] = []
    for event in visible:
        source = next((s for s in materials.get('materials', []) if any((_derived_dialogue_event_id(s['file'], seg['speech_segment_id']) == event.get('source_event_id') for seg in s.get('speech_extraction_review', {}).get('segments', [])))), {})
        if not source:
            reviewed_visible.append(event)
            continue
        if source.get('writing_replaced_by') or event.get('speech_role') == 'production_direction':
            continue
        role_correction = event.get('speech_role_correction')
        role_authorization = role_correction.get('authorization', {}) if isinstance(role_correction, dict) else {}
        transcription_correction = event.get('transcription_correction')
        transcription_authorization = transcription_correction.get('authorization', {}) if isinstance(transcription_correction, dict) else {}
        whole_text_confirmed = isinstance(transcription_correction, dict) and isinstance(transcription_authorization, dict) and (transcription_correction.get('take_status') == 'successful') and (transcription_correction.get('character_start') == 0) and (transcription_correction.get('character_end') == len(str(event.get('text', '')))) and (transcription_correction.get('corrected_text') == event.get('text')) and bool(transcription_authorization.get('operation_id'))
        whole_event_confirmed = whole_text_confirmed or (isinstance(role_correction, dict) and isinstance(role_authorization, dict) and (role_correction.get('corrected_speech_role') == 'story_dialogue') and (role_authorization.get('character_start') == 0) and (role_authorization.get('character_end') == len(str(event.get('text', '')))) and (role_authorization.get('corrected_text') == event.get('text')))
        takes = (source.get('contextual_take_review') or {}).get('takes', [])
        if takes and (not whole_event_confirmed) and (not any((t.get('status') == 'successful' for t in takes))):
            continue
        review = source.get('speech_extraction_review', {})
        segment = next((s for s in review.get('segments', []) if _derived_dialogue_event_id(source['file'], s['speech_segment_id']) == event.get('source_event_id')), None)
        if segment is None:
            raise StageContractError('REDACTED_1985' + event['source_event_id'])
        if not whole_event_confirmed and pending_transcription_questions(segment, resolved=resolve_segment_text(segment, review=review)):
            continue
        reviewed_visible.append(event)
    replaced = {str(row['file']) for row in materials.get('materials', []) if row.get('writing_replaced_by')}
    return [span for event in reviewed_visible if event.get('source_id') not in replaced for span in _writing_dialogue_turns(event, materials) if span['text'].strip()]

def _continuous_dialogue_text(spans: list[dict[str, Any]]) -> str:
    groups: list[list[str]] = []
    previous_source = None
    for span in spans:
        source = span.get('source_id') or span['source_event_id']
        if not groups or source != previous_source:
            groups.append([])
        groups[-1].append(str(span['text']))
        previous_source = source
    return '\n\n'.join(('\n'.join(group) for group in groups))

def merge_required_original_event_quotes(registered_quotes: list[str], event_quotes: list[str]) -> list[str]:
    merged = list(dict.fromkeys(registered_quotes))
    registered_words = [''.join((character for character in quote if character.isalnum())) for quote in merged]
    for event_quote in event_quotes:
        event_words = ''.join((character for character in event_quote if character.isalnum()))
        if registered_words and any((words in event_words for words in registered_words)):
            continue
        if event_quote not in merged:
            merged.append(event_quote)
    return merged

def build_creative_model_request(creative_input: CreativeInput, output_scope: dict[str, Any], *, package_root: Path, validated_materials: dict[str, Any] | None=None, fact_runner=None, research_runner=None, reference_runner=None) -> dict[str, Any]:
    creative_input = normalize_creative_input(creative_input)
    if not output_scope.get('requested_slots'):
        return {'contract_version': CREATIVE_CONTRACT_VERSION, 'writing_contract': 'complete_original_only', 'creative_input': copy.deepcopy(creative_input), 'output_scope': copy.deepcopy(output_scope), 'source_bindings': {'dialogue_turns': [], 'reference_sample_ids_by_slot': {}}, 'production_contract': {'slots': [], 'allowed_original_event_ids_by_slot': {}}, 'prompt_metrics': {}}
    events = creative_input['dialogue_events']
    constraints = {}
    for event in events:
        if not isinstance(event, dict):
            raise StageContractError('REDACTED_1986')
        rule = _dialogue_authoring_constraints(event)
        identity = rule['source_event_id']
        if identity in constraints:
            raise StageContractError(f'REDACTED_1987{identity}')
        constraints[identity] = rule
    for identity, rule in constraints.items():
        for key in ('question_event_id', 'answer_event_id'):
            target = rule[key]
            if target and (target not in constraints or not constraints[target]['text'].strip()):
                raise StageContractError(f'REDACTED_1988{identity}.{key} -> {target}')
    allowed_context_ids = {str(value) for value in output_scope.get('shared_allowed_context_event_ids', constraints)}
    allowed_original_ids = {str(value) for value in output_scope.get('shared_allowed_original_event_ids', allowed_context_ids)}
    slots = list(output_scope.get('requested_slots', []))
    requested_voice_route = str(output_scope.get('requested_voice_route', '')).strip()
    base_original_ids = set() if requested_voice_route == 'tts_only' else {identity for identity in allowed_original_ids if constraints.get(identity, {}).get('original_selectable') is True}
    raw_restatement_ids_by_slot = output_scope.get('tts_restatement_event_ids_by_slot', {})
    if not isinstance(raw_restatement_ids_by_slot, dict):
        raise StageContractError('REDACTED_1989')
    restatement_ids_by_slot = {str(slot): {str(value) for value in values if str(value) in constraints} for slot, values in raw_restatement_ids_by_slot.items() if str(slot) in slots and isinstance(values, list)}
    if requested_voice_route == 'tts_only':
        explicitly_restated_ids = {identity for identity in allowed_context_ids if identity in constraints and str(next((event.get('source_voice_route', '') for event in events if str(event.get('source_event_id', '')) == identity))) != 'context_only'}
        restatement_ids_by_slot = {slot: set(explicitly_restated_ids) for slot in slots}
    registered_original_ids_by_slot = output_scope.get('original_event_ids_by_slot', {})
    if not isinstance(registered_original_ids_by_slot, dict):
        raise StageContractError('REDACTED_1990')
    if registered_original_ids_by_slot:
        original_ids_by_slot = {slot: set() if requested_voice_route == 'tts_only' else {str(value) for value in registered_original_ids_by_slot.get(slot, []) if str(value) in base_original_ids} - restatement_ids_by_slot.get(slot, set()) for slot in slots}
    else:
        original_ids_by_slot = {slot: set() if requested_voice_route == 'tts_only' else base_original_ids - restatement_ids_by_slot.get(slot, set()) for slot in slots}
    conversion_mode = str(output_scope.get('ordinary_conversion_mode', 'long_conversion'))
    voice_spine = original_voice_spine_contract(conversion_mode)
    minimum_original_events = output_scope.get('minimum_non_cta_original_events')
    if voice_spine and minimum_original_events is not None:
        voice_spine = {**voice_spine, 'minimum_non_cta_original_events': int(minimum_original_events)}
    if voice_spine:
        materials = validated_materials if isinstance(validated_materials, dict) else read_json(package_root / 'REDACTED_1297' / 'materials.json')
        complete_ids = complete_original_event_ids(materials)
        for slot in slots:
            original_ids_by_slot[slot] &= complete_ids
    writing_materials = validated_materials if isinstance(validated_materials, dict) else read_json(package_root / 'REDACTED_1297' / 'materials.json')
    replaced_sources = {str(row['file']) for row in writing_materials.get('materials', []) if row.get('writing_replaced_by')}
    for slot in original_ids_by_slot:
        original_ids_by_slot[slot] -= {str(event['source_event_id']) for event in events if event.get('source_id') in replaced_sources}
    writing_spans = writing_dialogue_spans(events, writing_materials, original_ids_by_slot=original_ids_by_slot, restatement_ids_by_slot=restatement_ids_by_slot)
    try:
        from scripts.aheng_editorial_profile import current_profile
    except ImportError:
        from aheng_editorial_profile import current_profile
    editorial_profile = current_profile(package_root)
    try:
        from scripts.material_source import observed_store_name_text
    except ImportError:
        from material_source import observed_store_name_text
    observed_names = {name['name'] for candidate in writing_materials.get('visual_candidates', []) if candidate.get('allowed_roles') and (name := observed_store_name_text(candidate)) and name['name']}
    store_name = editorial_profile.get('store_name') or (next(iter(observed_names)) if len(observed_names) == 1 else package_root.name)
    store_identity_required = bool(editorial_profile.get('store_reference')) or any((isinstance(candidate, dict) and isinstance(candidate.get('store_identity_review'), dict) and (str(candidate['store_identity_review'].get('visible_store_name', '')).strip() == store_name) for candidate in writing_materials.get('visual_candidates', [])))
    for modification in creative_input['current_requirement'].get('modification', []):
        revised = []
        target = modification['target_text']
        for span in writing_spans:
            cursor = 0
            cuts = [(m.start(), m.end()) for m in re.finditer(re.escape(target), span['text'])]
            for left, right in [*cuts, (len(span['text']), len(span['text']))]:
                if left > cursor:
                    revised.append({**span, 'text': span['text'][cursor:left], 'transcript_character_start': span['transcript_character_start'] + cursor, 'transcript_character_end': span['transcript_character_start'] + left, 'source_context_character_start': span['source_context_character_start'] + cursor if span.get('source_context_character_start') is not None else None})
                cursor = right
        writing_spans = revised
    writing_spans = [span for span in writing_spans if span['text'].strip()]
    automatic_tts_only_slots = {str(value) for value in output_scope.get('automatic_tts_only_slots', [])}
    automatic_fact_only = bool(slots) and set(slots) <= automatic_tts_only_slots
    effective_tts_only = requested_voice_route == 'tts_only' or automatic_fact_only
    if not writing_spans and (not effective_tts_only):
        raise StageContractError('REDACTED_1991')
    projected_ids = {span['source_event_id'] for span in writing_spans}
    for slot in slots:
        original_ids_by_slot[slot] &= projected_ids
        restatement_ids_by_slot.setdefault(slot, set())
        restatement_ids_by_slot[slot] &= projected_ids
        if voice_spine and slot not in automatic_tts_only_slots:
            try:
                assert_original_event_minimum(original_ids_by_slot[slot], conversion_mode, minimum_original_events)
            except StageContractError as exc:
                raise StageContractError(f'{slot}REDACTED_1992{exc}') from exc
    if automatic_tts_only_slots:
        output_scope = copy.deepcopy(output_scope)
        output_scope['automatic_tts_only_slots'] = [slot for slot in slots if slot in automatic_tts_only_slots]
    optional_original_slots = set(output_scope.get('optional_original_slots', []))
    if requested_voice_route != 'tts_only':
        missing_original_slots = [slot for slot in slots if not original_ids_by_slot[slot] and slot not in automatic_tts_only_slots and (slot not in optional_original_slots)]
        if missing_original_slots:
            raise StageContractError('REDACTED_1993' + 'REDACTED_191'.join(missing_original_slots))
    required_original_quotes = {slot: creative_input['current_requirement'].get('required_original_quotes', {})[slot] for slot in slots if creative_input['current_requirement'].get('required_original_quotes', {}).get(slot)}
    required_event_texts_by_slot: dict[str, list[str]] = {}
    if requested_voice_route != 'tts_only':
        for seed in output_scope.get('story_seeds', []):
            if not isinstance(seed, dict):
                continue
            slot = str(seed.get('slot', '')).strip().upper()
            if slot not in slots:
                continue
            required_event_texts_by_slot[slot] = list(dict.fromkeys((''.join((str(span.get('text', '')) for span in writing_spans if span.get('source_event_id') == event_id)) for event_id in seed.get('required_event_ids', []) if event_id in constraints and any((span.get('source_event_id') == event_id and str(span.get('text', '')).strip() for span in writing_spans)))))
    merged_required_original_quotes: dict[str, list[str]] = {}
    for slot in slots:
        merged = merge_required_original_event_quotes(required_original_quotes.get(slot, []), required_event_texts_by_slot.get(slot, []))
        if merged:
            merged_required_original_quotes[slot] = merged
    required_original_quotes = merged_required_original_quotes
    if required_original_quotes and requested_voice_route == 'tts_only':
        raise StageContractError('REDACTED_1994')
    for slot, quotes in required_original_quotes.items():
        try:
            assert_required_original_quotes(quotes, (span['text'] for span in writing_spans if span['source_event_id'] in original_ids_by_slot[slot]), slot)
        except StageContractError as exc:
            raise StageContractError(f'REDACTED_1995{exc}') from exc
    original_dialogue_by_slot = {slot: _continuous_dialogue_text([span for span in writing_spans if span['source_event_id'] in original_ids_by_slot[slot]]) for slot in slots}
    preferred_complete_originals = {}
    for slot in slots:
        for candidate in output_scope.get('preferred_complete_takes_by_slot', {}).get(slot, []):
            identity = candidate['source_event_id']
            if identity not in original_ids_by_slot[slot] or identity not in constraints:
                continue
            full_text = constraints[identity]['text']
            visible_text = ''.join((span['text'] for span in writing_spans if span['source_event_id'] == identity))
            if ''.join(visible_text.split()) == ''.join(full_text.split()):
                preferred_complete_originals.setdefault(slot, []).append(full_text)
    spoken_store_identity_required = bool(store_identity_required and (requested_voice_route != 'original_only' or all((store_name in original_dialogue_by_slot[slot] for slot in slots))))
    eligible_ids = set().union(*original_ids_by_slot.values())
    source_turns = [span for span in writing_spans if span['source_event_id'] in eligible_ids]
    duration_contract = _creative_duration_contract(conversion_mode, creative_input['current_requirement'])
    duration_budget = writing_duration_budget(duration_contract)
    word_budgets = {slot: duration_budget['REDACTED_1376'] for slot in slots} if 'REDACTED_1376' in duration_budget else {}
    enforce_floor_budget = bool(word_budgets and requested_voice_route != 'original_only' and (conversion_mode == 'long_conversion' or ('target' in duration_contract and float(duration_contract['target']) <= float(duration_contract['minimum']) + 1e-09 and (float(duration_contract['maximum']) > float(duration_contract['target'])))))
    explicit_duration = creative_input['current_requirement'].get('duration_requirement') or duration_requirement_from_text(creative_input['current_requirement']['text'])
    if explicit_duration.get('kind', 'none') == 'none':
        word_budgets = {slot: budget for slot, budget in word_budgets.items() if not any((all((''.join(quote.split()) in ''.join(take.split()) for quote in required_original_quotes.get(slot, []))) for take in preferred_complete_originals.get(slot, [])))}
    store_facts = None
    fact_model_call_count = 0
    fact_contract = None
    try:
        fact_quotes = current_requirement_for_package(package_root).get('creative_facts_quotes', [])
    except RuntimeError:
        fact_quotes = []
    if effective_tts_only and fact_runner is not None:
        try:
            from scripts.tts_writing_facts import prepare_facts, sources_from_turns, CONTRACT_VERSION as fact_contract
        except ImportError:
            from tts_writing_facts import prepare_facts, sources_from_turns, CONTRACT_VERSION as fact_contract
        fact_turns = writing_spans
        store_facts, fact_model_call_count = prepare_facts(package_root, sources_from_turns(fact_turns, fact_quotes), fact_runner)
    dish_research = []
    research_model_call_count = 0
    research_contract = None
    if requested_voice_route != 'original_only' and research_runner is not None:
        try:
            from scripts.dish_writing_research import prepare_dish_research, CONTRACT_VERSION as research_contract
        except ImportError:
            from dish_writing_research import prepare_dish_research, CONTRACT_VERSION as research_contract
        dish_research, research_model_call_count = prepare_dish_research(package_root, store_name, store_facts, [], research_runner, user_fact_quotes=[*fact_quotes, _continuous_dialogue_text(writing_spans)])
    reference_routing_model_call_count = 0
    samples = creative_input.get('zigou_samples', [])
    assigned_user_references = len(slots) > 1 and all((str(sample.get('sample_id', '')).startswith('user_reference_') for sample in samples))
    if len(samples) > 1 and reference_runner is not None and (not assigned_user_references):
        try:
            from scripts.aheng_writer_model import route_reference_candidates
        except ImportError:
            from aheng_writer_model import route_reference_candidates
        routing_facts = {'store_name': store_name if store_identity_required else '', 'editorial_domain': editorial_profile.get('domain', ''), 'registered_dialogue': _continuous_dialogue_text(writing_spans), 'user_fact_quotes': list(fact_quotes), 'store_facts': store_facts, 'dish_research': dish_research}
        selected_reference_id = route_reference_candidates(str(creative_input['current_requirement']['text']), routing_facts, list(creative_input['zigou_samples']), runner=reference_runner)
        creative_input['zigou_samples'] = [sample for sample in creative_input['zigou_samples'] if str(sample.get('sample_id', '')) == selected_reference_id]
        if len(creative_input['zigou_samples']) != 1:
            raise StageContractError('REDACTED_1996')
        reference_routing_model_call_count = 1
    try:
        from scripts.aheng_writer_model import matching_universal_promotional_hooks
    except ImportError:
        from aheng_writer_model import matching_universal_promotional_hooks
    promotional_hooks = matching_universal_promotional_hooks(str(creative_input['current_requirement']['text']), store_facts if store_facts is not None else {'dialogue': _continuous_dialogue_text(writing_spans), 'user_fact_quotes': list(fact_quotes)})
    boundary = article_boundary(creative_input, _continuous_dialogue_text(writing_spans), slots, word_budgets, voice_route='tts_only' if effective_tts_only else requested_voice_route, original_dialogue_by_slot=original_dialogue_by_slot, required_original_quotes=required_original_quotes, preferred_complete_originals=preferred_complete_originals, optional_original_slots=optional_original_slots, store_facts=store_facts, needs_facts=effective_tts_only and bool(writing_spans or fact_quotes), store_name=store_name, store_identity_required=spoken_store_identity_required, editorial_domain=editorial_profile.get('domain', ''), user_fact_quotes=fact_quotes, dish_research=dish_research, promotional_hooks=promotional_hooks, enforce_spoken_minimum=enforce_floor_budget, tight_spoken_target=enforce_floor_budget and explicit_duration.get('kind', 'none') != 'none')
    references_by_slot = {slot: str(creative_input['zigou_samples'][index % len(creative_input['zigou_samples'])]['sample_id']) for index, slot in enumerate(slots)}
    prompt = boundary.prompt
    return WritingRequest({'contract_version': CREATIVE_CONTRACT_VERSION, 'writing_contract': boundary.mode, 'fact_projection_contract': fact_contract, 'dish_research_contract': research_contract, 'creative_input': copy.deepcopy(creative_input), 'output_scope': copy.deepcopy(output_scope), 'output_schema': boundary.schema, 'production_contract': {'slots': slots, 'store_name': store_name, 'store_identity_required': spoken_store_identity_required, 'duration_seconds': _creative_duration_contract(conversion_mode, creative_input['current_requirement']), **({'required_original_quotes': required_original_quotes} if required_original_quotes else {}), 'allowed_original_event_ids_by_slot': {slot: sorted(values) for slot, values in original_ids_by_slot.items()}}, 'source_bindings': {'dialogue_turns': source_turns, **({'user_fact_quotes': fact_quotes} if fact_quotes else {}), 'reference_sample_ids_by_slot': references_by_slot}, 'prompt_metrics': {'fact_preparation_model_call_count': fact_model_call_count, 'dish_research_model_call_count': research_model_call_count, 'reference_routing_model_call_count': reference_routing_model_call_count, 'registered_dialogue_event_count': len(events), 'model_dialogue_event_count': 0 if effective_tts_only else len({span['source_event_id'] for span in writing_spans}), 'model_dialogue_character_count': 0 if effective_tts_only else sum((len(str(span['text'])) for span in writing_spans)), 'reference_count': len(set(references_by_slot.values())), 'prompt_character_count': len(prompt), 'prompt_utf8_bytes': len(prompt.encode('utf-8'))}, 'prompt': prompt}, boundary)

def _restore_original_excerpt(text: str, event: DialogueEvent) -> str:
    source = str(event.get('text', ''))
    if text == source:
        return source
    words = ''.join((character for character in text if character.isalnum()))
    if not words:
        raise StageContractError('REDACTED_1997')
    units = [row for row in event.get('dialogue_units', []) if isinstance(row, dict)]
    matches: list[str] = []
    for start in range(len(units)):
        if not any((character.isalnum() for character in str(units[start].get('text', '')))):
            continue
        excerpt = ''
        for end in range(start, len(units)):
            excerpt += str(units[end].get('text', ''))
            candidate_words = ''.join((character for character in excerpt if character.isalnum()))
            if candidate_words == words:
                matches.append(excerpt)
                break
            if len(candidate_words) >= len(words):
                break
    if len(matches) == 1:
        return matches[0]
    event_id = str(event.get('source_event_id', ''))
    if matches:
        raise StageContractError(f'{event_id}REDACTED_1998')
    if not units and text in source and (source.find(text, source.find(text) + 1) < 0):
        return text
    raise StageContractError(f'{event_id}REDACTED_1999')

def _restore_original_span_excerpt(text: str, event: DialogueEvent, span: dict[str, Any]) -> tuple[str, int, int]:
    event_id = str(event.get('source_event_id', ''))
    if str(span.get('source_event_id', '')) != event_id:
        raise StageContractError(f'{event_id}REDACTED_2000')
    source = str(span.get('text', ''))
    span_start = int(span.get('transcript_character_start', -1))
    span_end = int(span.get('transcript_character_end', -1))
    if not source or span_start < 0 or span_end <= span_start:
        raise StageContractError(f'{event_id}REDACTED_2001')
    units = [unit for unit in event.get('dialogue_units', []) if isinstance(unit, dict) and str(unit.get('unit_id', '')) and (int(unit.get('transcript_character_start', -1)) >= span_start) and (int(unit.get('transcript_character_end', -1)) <= span_end)]
    words = ''.join((character for character in text if character.isalnum()))
    if not words:
        raise StageContractError(f'{event_id}REDACTED_2002')
    matches: list[tuple[str, int, int]] = []
    for start in range(len(units)):
        if not any((character.isalnum() for character in str(units[start].get('text', '')))):
            continue
        excerpt = ''
        for end in range(start, len(units)):
            excerpt += str(units[end].get('text', ''))
            candidate_words = ''.join((character for character in excerpt if character.isalnum()))
            if candidate_words == words:
                matches.append((excerpt.rstrip(), int(units[start]['transcript_character_start']), int(units[end]['transcript_character_end'])))
                break
            if len(candidate_words) >= len(words):
                break
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise StageContractError(f'{event_id}REDACTED_2003')
    if not units:
        relative_start = source.find(text)
        if relative_start >= 0 and source.find(text, relative_start + 1) < 0:
            absolute_start = span_start + relative_start
            return (text, absolute_start, absolute_start + len(text))
    raise StageContractError(f'{event_id}REDACTED_2004')

def _plain_original_matches(text: str, turns: list[dict[str, Any]], required_quotes: list[str] | None=None) -> list[dict[str, Any]]:
    authored_text = text
    layout_positions = [index for index, character in enumerate(text) if not character.isspace()]
    layout_index_by_position = {position: index for index, position in enumerate(layout_positions)}
    text = ''.join((text[index] for index in layout_positions))
    candidates: list[dict[str, Any]] = []
    standalone_turn_starts: set[int] = set()
    standalone_turn_ends: set[int] = set()
    boundaries = 'REDACTED_2005'

    def source_sentence_boundary(source: str, start: int, end: int, *, authored_as_unit: bool=False) -> bool:
        if authored_as_unit:
            return True
        left = start - 1
        while left >= 0 and source[left].isspace():
            left -= 1
        right = end
        while right < len(source) and source[right].isspace():
            right += 1
        return (left < 0 or source[left] in boundaries) and (right == len(source) or source[end - 1] in boundaries or source[right] in boundaries)
    authored_sentences = list(re.finditer('REDACTED_2006', text))
    authored_ranges = [(m.start(), m.group()) for m in authored_sentences]
    quoted_starts: set[int] = set()
    quoted_ends: set[int] = set()
    for opening, closing in (('REDACTED_2007', 'REDACTED_2008'), ('REDACTED_2009', 'REDACTED_2010'), ('REDACTED_2011', 'REDACTED_2012'), ('REDACTED_2013', 'REDACTED_372'), ('REDACTED_2014', 'REDACTED_2015')):
        for wrapped in re.finditer(re.escape(opening) + '([^' + opening + closing + ']+)' + re.escape(closing), text):
            quoted_starts.add(wrapped.start(1))
            quoted_ends.add(wrapped.end(1))
            authored_ranges.extend(((wrapped.start(1) + m.start(), m.group()) for m in re.finditer('REDACTED_2006', wrapped.group(1))))
    authored_positions = [i for i, char in enumerate(text) if char.isalnum()]
    authored_words = ''.join((text[i] for i in authored_positions))
    continuous_contexts = []
    for turn in turns:
        source_text = str(turn['text'])
        offset = int(turn['transcript_character_start'])
        if not source_text.strip():
            continue
        spans = [(found.start(), 0, len(source_text), found.start() + len(source_text), True) for found in re.finditer('(?=' + re.escape(source_text) + ')', text)]
        source_positions = [i for i, char in enumerate(source_text) if char.isalnum()]
        source_words = ''.join((source_text[i] for i in source_positions))
        if source_words:
            for found in re.finditer('(?=' + re.escape(source_words) + ')', authored_words):
                spoken_end = authored_positions[found.start() + len(source_words) - 1] + 1
                context_end = spoken_end
                while context_end < len(text) and text[context_end] in 'REDACTED_2005':
                    context_end += 1
                continuous_contexts.append({'start': authored_positions[found.start()], 'end': context_end, 'match_end': context_end if source_text.rstrip().endswith(tuple(boundaries)) else spoken_end, 'source_event_id': str(turn['source_event_id']), 'source_text': source_text, 'source_offset': offset, 'source_context_ref': str(turn.get('source_context_ref', ''))})
        for sentence_start, sentence_text in authored_ranges:
            quote = sentence_text.strip()
            if not quote:
                continue
            target_start = sentence_start + len(sentence_text) - len(sentence_text.lstrip())
            authored_as_unit = bool(target_start == 0 or text[target_start - 1] in boundaries)
            target_end = target_start + len(quote)
            for found in re.finditer('(?=' + re.escape(quote) + ')', source_text):
                start, end = (found.start(), found.start() + len(quote))
                if source_sentence_boundary(source_text, start, end, authored_as_unit=authored_as_unit):
                    spans.append((target_start, start, end, target_start + len(quote), True))
            if any((char in quote for char in 'REDACTED_2016')):
                continue
            quote_words = ''.join((char for char in quote if char.isalnum()))
            if not quote_words:
                continue
            for found in re.finditer('(?=' + re.escape(quote_words) + ')', source_words):
                start = source_positions[found.start()]
                end = source_positions[found.start() + len(quote_words) - 1] + 1
                while end < len(source_text) and (not source_text[end].isalnum()):
                    end += 1
                if source_sentence_boundary(source_text, start, end, authored_as_unit=authored_as_unit):
                    spans.append((target_start, start, end, target_start + len(quote), False))
        for target_start, start, end, target_end, exact_typography in spans:
            candidates.append({'start': target_start, 'end': target_end, 'source_event_id': str(turn['source_event_id']), 'source_start': offset + start, 'source_end': offset + end, 'source_context_ref': str(turn.get('source_context_ref', '')), 'source_sentence_complete': source_sentence_boundary(source_text, start, end), 'exact_typography': exact_typography, 'context_delta': int(turn['source_context_character_start']) + start - target_start if turn.get('source_context_character_start') is not None else None})
        source_line = source_text.strip(' \t\r\n')
        if source_line and '\n' not in source_line and ('\r' not in source_line):
            source_line_start = source_text.find(source_line)
            source_line_end = source_line_start + len(source_line)
            line_pattern = re.compile('REDACTED_2017' + re.escape(source_line) + 'REDACTED_2018')
            for found in line_pattern.finditer(authored_text):
                projected = [layout_index_by_position[position] for position in range(found.start('quote'), found.end('quote')) if position in layout_index_by_position]
                if not projected:
                    continue
                standalone_turn_starts.add(projected[0])
                standalone_turn_ends.add(projected[-1] + 1)
                candidates.append({'start': projected[0], 'end': projected[-1] + 1, 'source_event_id': str(turn['source_event_id']), 'source_start': offset + source_line_start, 'source_end': offset + source_line_end, 'source_context_ref': str(turn.get('source_context_ref', '')), 'context_delta': None, 'source_sentence_complete': True, 'exact_typography': True})
    complete_targets = {(row['start'], row['end']) for row in candidates if row['source_sentence_complete']}
    candidates = [row for row in candidates if row['source_sentence_complete'] or (row['start'], row['end']) not in complete_targets]
    exact_targets = {(row['start'], row['end']) for row in candidates if row['exact_typography']}
    candidates = [row for row in candidates if row['exact_typography'] or (row['start'], row['end']) not in exact_targets]
    for row in candidates:
        row.pop('source_sentence_complete')
        row.pop('exact_typography')
    context_starts = {row['start'] for row in continuous_contexts}
    context_ends = {row['end'] for row in continuous_contexts}
    while True:
        starts = {row['start'] for row in candidates} | context_starts
        ends = {row['end'] for row in candidates} | context_ends
        retained = [row for row in candidates if (row['start'] == 0 or text[row['start'] - 1] in boundaries or row['start'] in quoted_starts or (row['start'] in standalone_turn_starts) or (row['start'] in ends)) and (row['end'] == len(text) or text[row['end'] - 1] in boundaries or row['end'] in quoted_ends or (row['end'] in standalone_turn_ends) or (text[row['end']] in boundaries) or (row['end'] in starts))]
        if len(retained) == len(candidates):
            break
        candidates = retained
    starts = {row['start'] for row in candidates} | context_starts
    ends = {row['end'] for row in candidates} | context_ends
    continuous_contexts = [context for context in continuous_contexts if (context['start'] == 0 or text[context['start'] - 1] in boundaries or context['start'] in quoted_starts or (context['start'] in ends)) and (context['end'] == len(text) or text[context['end'] - 1] in boundaries or context['end'] in quoted_ends or (text[context['end']] in boundaries) or (context['end'] in starts))]
    candidates.extend(({'start': context['start'], 'end': context['match_end'], 'source_event_id': context['source_event_id'], 'source_start': context['source_offset'], 'source_end': context['source_offset'] + len(context['source_text']), 'source_context_ref': context['source_context_ref'], 'context_delta': None} for context in continuous_contexts))
    candidates = list({(row['start'], row['end'], row['source_event_id'], row['source_start'], row['source_end']): row for row in candidates}.values())

    def agrees_with_continuous_context(row):
        spoken_end = row['end']
        while spoken_end > row['start'] and (not text[spoken_end - 1].isalnum()):
            spoken_end -= 1
        contexts = [context for context in continuous_contexts if context['source_event_id'] == row['source_event_id'] and context['start'] <= row['start'] and (context['end'] >= spoken_end) and (context['start'] < row['start'] or context['end'] > spoken_end)]
        return not contexts or any((0 <= row['source_start'] - context['source_offset'] < len(context['source_text']) and sum((c.isalnum() for c in context['source_text'][:row['source_start'] - context['source_offset']])) == sum((c.isalnum() for c in text[context['start']:row['start']])) for context in contexts))
    candidates = [row for row in candidates if agrees_with_continuous_context(row)]
    required = {str(value) for value in required_quotes or [] if str(value)}
    for turn in turns:
        source_text = str(turn['text'])
        if source_text not in required:
            continue
        projected_quote = ''.join((char for char in source_text if not char.isspace()))
        if not projected_quote:
            continue
        offset = int(turn['transcript_character_start'])
        for found in re.finditer('(?=' + re.escape(projected_quote) + ')', text):
            candidates.append({'start': found.start(), 'end': found.start() + len(projected_quote), 'source_event_id': str(turn['source_event_id']), 'source_start': offset, 'source_end': offset + len(source_text), 'source_context_ref': str(turn.get('source_context_ref', '')), 'context_delta': None})
    candidates = list({(row['start'], row['end'], row['source_event_id'], row['source_start'], row['source_end']): row for row in candidates}.values())
    matches: list[dict[str, Any]] = []
    for row in sorted(candidates, key=lambda item: (item['start'], -item['end'])):
        if matches and row['start'] < matches[-1]['end']:
            previous = matches[-1]
            if row['source_event_id'] == previous['source_event_id'] and previous['start'] <= row['start'] and (row['start'] < previous['end']) and (previous['source_start'] <= row['source_start']) and (row['source_end'] <= previous['source_end']):
                if row['source_end'] > previous['source_end']:
                    previous['end'] = max(previous['end'], row['end'])
                continue
            if row['source_event_id'] == previous['source_event_id'] and row['start'] == previous['start'] and (row['end'] == previous['end']) and (max(row['source_start'], previous['source_start']) < min(row['source_end'], previous['source_end'])):
                previous['source_start'] = min(previous['source_start'], row['source_start'])
                previous['source_end'] = max(previous['source_end'], row['source_end'])
                continue
            if row['start'] == previous['start'] and row['end'] < previous['end']:
                continue
            same_context_position = bool(row['source_context_ref']) and row['source_context_ref'] == previous['source_context_ref'] and (row['context_delta'] is not None) and (row['context_delta'] == previous['context_delta'])
            if not same_context_position and (row['source_event_id'] != previous['source_event_id'] or row['source_start'] - row['start'] != previous['source_start'] - previous['start']):
                raise StageContractError('REDACTED_2019' + text[row['start']:row['end']] + f"REDACTED_1689{previous['source_event_id']} / {row['source_event_id']}")
            if row['end'] > previous['end']:
                if row['source_event_id'] != previous['source_event_id']:
                    raise StageContractError('REDACTED_2020')
                previous['end'], previous['source_end'] = (row['end'], row['source_end'])
            elif row['end'] == previous['end'] and row['source_event_id'] == previous['source_event_id'] and (row['source_start'] == previous['source_start']) and (row['source_end'] > previous['source_end']):
                previous['source_end'] = row['source_end']
            continue
        matches.append(dict(row))
    for row in matches:
        row['start'] = layout_positions[row['start']]
        row['end'] = layout_positions[row['end'] - 1] + 1
    return matches

def _explicitly_rejects_opening_tts(requirement_text: str) -> bool:
    normalized = re.sub('REDACTED_111', '', str(requirement_text)).casefold()
    return 'REDACTED_2021' in normalized and any((label in normalized for label in ('REDACTED_1451', 'REDACTED_1928', 'REDACTED_1620', 'tts'))) and any((rejection in normalized for rejection in ('REDACTED_2022', 'REDACTED_2023', 'REDACTED_2024', 'REDACTED_2025', 'REDACTED_2026', 'REDACTED_2027', 'REDACTED_2028')))

def _compile_plain_writing_result(value: Any, request: dict[str, Any]) -> dict[str, Any]:
    slots = request['output_scope']['requested_slots']
    if request.get('writing_contract') == 'reference_direct_article_v1':
        try:
            from scripts.aheng_writing_contract import project_reference_articles
        except ImportError:
            from aheng_writing_contract import project_reference_articles
        try:
            value = project_reference_articles(value, request['output_schema'])
        except ValueError as exc:
            raise StageContractError(str(exc)) from exc
    if not isinstance(value, dict) or set(value) != set(slots):
        raise StageContractError('REDACTED_2029')
    events = request['creative_input']['dialogue_events']
    registry = {str(event['source_event_id']): event for event in events}
    binding = request['source_bindings']
    turns = binding['dialogue_turns']
    context_ids = list(registry)
    references_by_slot = binding.get('reference_sample_ids_by_slot')
    if references_by_slot is None:
        legacy = binding['reference_sample_ids']
        references_by_slot = {slot: legacy[0] for slot in slots}
    mode = request['output_scope'].get('ordinary_conversion_mode', 'long_conversion')
    stories = []
    owned_original_event_ids: set[str] = set()
    for slot in slots:
        automatic_tts_only = slot in {str(value) for value in request['output_scope'].get('automatic_tts_only_slots', [])}
        text = value[slot]
        if not isinstance(text, str) or not text.strip():
            raise StageContractError(f'{slot}REDACTED_2030')
        allowed = set(request['production_contract']['allowed_original_event_ids_by_slot'][slot])
        allowed_turns = [turn for turn in turns if turn['source_event_id'] in allowed]
        production_seed = next((seed for seed in request['output_scope'].get('story_seeds', []) if isinstance(seed, dict) and str(seed.get('slot', '')).strip().upper() == slot.upper()), {})
        program_spine_ids = [str(event_id) for event_id in production_seed.get('required_event_ids', []) if str(event_id)] if production_seed.get('program_owned_complete_original_spine') is True else []
        unavailable_program_ids = [event_id for event_id in program_spine_ids if event_id not in allowed or event_id not in registry]
        if unavailable_program_ids:
            raise StageContractError(f'{slot}REDACTED_2031{unavailable_program_ids}')
        matches = _plain_original_matches(text, allowed_turns, request['production_contract'].get('required_original_quotes', {}).get(slot, []))
        matched_original_ids = {str(row.get('source_event_id', '')) for row in matches if isinstance(row, dict) and str(row.get('source_event_id', ''))}
        required_original_quotes = request['production_contract'].get('required_original_quotes', {}).get(slot, [])
        if not automatic_tts_only and (not matched_original_ids) and (not program_spine_ids) and (not required_original_quotes) and (not request['output_scope'].get('requested_voice_route')) and (not allowed - owned_original_event_ids):
            automatic_tts_only = True
            automatic_slots = request['output_scope'].setdefault('automatic_tts_only_slots', [])
            if slot not in automatic_slots:
                automatic_slots.append(slot)
        owned_original_event_ids.update(matched_original_ids)
        program_spine_fully_authored = bool(program_spine_ids and set(program_spine_ids) <= matched_original_ids)
        language_issues = consumer_language_issues(text)
        if request.get('writing_contract') in {'tts_article_v2', 'visual_tts_article_v2', 'eyewear_visual_tts_v1'}:
            language_issues.extend(tts_self_indulgence_issues(text))
        if language_issues:
            raise StageContractError(f'{slot}REDACTED_2032{language_issues}')
        stripped_text = text.rstrip()
        final_original = any((matched['end'] <= len(stripped_text) and (not stripped_text[matched['end']:].strip('REDACTED_2033')) for matched in matches))
        if re.search('REDACTED_1435', stripped_text) is None and (not final_original):
            raise StageContractError(f'{slot}REDACTED_1436')
        store_name = str(request.get('production_contract', {}).get('store_name', '')).strip()
        if request.get('production_contract', {}).get('store_identity_required') is True and store_name and (store_name not in text):
            raise StageContractError(f'{slot}REDACTED_2034{store_name}')
        sequence: list[dict[str, Any]] = []
        original_opening_required = _explicitly_rejects_opening_tts(request['creative_input']['current_requirement']['text'])

        def append_tts(prose: str) -> None:
            if request['output_scope'].get('requested_voice_route') == 'original_only' and (not automatic_tts_only):
                return
            if original_opening_required and (not sequence):
                return
            if not any((character.isalnum() for character in prose)):
                return
            sequence.append({'kind': 'tts_bridge', 'caption_units': [prose.strip()], 'supports_source_event_ids': [], 'context_source_event_ids': list(context_ids), **({'supports_current_requirement': True} if request['output_scope'].get('requested_voice_route') == 'tts_only' or automatic_tts_only else {})})
        if program_spine_ids and (not program_spine_fully_authored):
            for identity in program_spine_ids:
                event = registry[identity]
                source_caption = str(event['text'])
                offset = int(event.get('effective_text_character_start', 0) or 0)
                node = {'kind': 'original', 'source_event_id': identity, 'caption_units': [source_caption], 'selected_text_character_span': {'transcript_character_start': offset, 'transcript_character_end': offset + len(source_caption)}}
                _apply_original_text_decision(copy.deepcopy(node), event, source_caption)
                sequence.append(node)
        else:
            continuous_matches: list[dict[str, Any]] = []
            for matched in matches:
                matched = {**matched, 'caption_text': text[matched['start']:matched['end']]}
                if continuous_matches:
                    previous = continuous_matches[-1]
                    if previous['source_event_id'] == matched['source_event_id'] and previous['source_end'] == matched['source_start'] and (not any((char.isalnum() for char in text[previous['end']:matched['start']]))):
                        previous['end'] = matched['end']
                        previous['source_end'] = matched['source_end']
                        previous['caption_text'] += matched['caption_text']
                        continue
                continuous_matches.append(matched)
            cursor = 0
            for matched in continuous_matches:
                append_tts(text[cursor:matched['start']])
                identity = matched['source_event_id']
                if identity not in allowed:
                    raise StageContractError(f'{slot}REDACTED_2035{identity}')
                event = registry[identity]
                source_text = str(event['text'])
                offset = int(event.get('effective_text_character_start', 0) or 0)
                source_caption = source_text[matched['source_start'] - offset:matched['source_end'] - offset]
                if ''.join((c for c in source_caption if c.isalnum())) == ''.join((c for c in matched['caption_text'] if c.isalnum())):
                    matched['caption_text'] = source_caption
                for modification in request['creative_input']['current_requirement'].get('modification', []):
                    if any((matched['source_start'] < offset + changed.end() and offset + changed.start() < matched['source_end'] for changed in re.finditer(re.escape(modification['target_text']), source_text))):
                        raise StageContractError(f'{slot}REDACTED_2036{identity}')
                node = {'kind': 'original', 'source_event_id': identity, 'caption_units': [matched['caption_text']], 'selected_text_character_span': {'transcript_character_start': matched['source_start'], 'transcript_character_end': matched['source_end']}}
                _apply_original_text_decision(copy.deepcopy(node), event, node['caption_units'][0])
                sequence.append(node)
                cursor = matched['end']
            append_tts(text[cursor:])
        assert_required_original_quotes(request['production_contract'].get('required_original_quotes', {}).get(slot, []), (''.join(node['caption_units']) for node in sequence if node['kind'] == 'original'), slot)
        slot_mode = mode
        if len(sequence) == 1 and sequence[0]['kind'] == 'original':
            identity = sequence[0]['source_event_id']
            preferred_ids = {row['source_event_id'] for row in request['output_scope'].get('preferred_complete_takes_by_slot', {}).get(slot, [])}
            event = registry[identity]
            offset = int(event.get('effective_text_character_start', 0) or 0)
            if identity in preferred_ids and sequence[0].get('selected_text_character_span') == {'transcript_character_start': offset, 'transcript_character_end': offset + len(event['text'])}:
                slot_mode = 'one_take_quick'
        if not automatic_tts_only:
            assert_original_event_minimum((node['source_event_id'] for node in sequence if node['kind'] == 'original'), slot_mode, request['output_scope'].get('minimum_non_cta_original_events'))
        selected_reference = references_by_slot[slot]
        stories.append({'story_key': slot, 'reference_sample_ids': [selected_reference], 'reference_sample_id': selected_reference, 'reference_binding': 'provided_single_reference', 'conversion_mode': slot_mode, 'context_turn_ids': list(context_ids), **({'minimum_non_cta_original_events': request['output_scope']['minimum_non_cta_original_events']} if request['output_scope'].get('minimum_non_cta_original_events') is not None else {}), 'voice_sequence': sequence, 'overlays': [], 'packaging_owner': 'execution'})
    return {'stories': stories, 'blocker': None}

def _voice_context_binding(node: dict[str, Any], registry: dict[str, Any]) -> dict[str, Any]:
    if 'context_source_event_ids' not in node:
        return {}
    identities = node['context_source_event_ids']
    if not isinstance(identities, list) or identities != list(registry) or node.get('supports_source_event_ids') or node.get('supports_source_text_spans'):
        raise StageContractError('REDACTED_2037')
    return {'context_source_event_ids': list(identities)}

def compile_writing_result(value: Any, request: dict[str, Any]) -> dict[str, Any]:
    version = request.get('contract_version', 0)
    if isinstance(version, int) and version >= 97:
        return _compile_plain_writing_result(value, request)
    if not isinstance(version, int) or version < 36:
        return copy.deepcopy(value)
    if not isinstance(value, dict) or set(value) != {'stories'}:
        raise StageContractError('REDACTED_2038')
    slots = request['output_scope']['requested_slots']
    if not isinstance(value['stories'], list) or len(value['stories']) != len(slots):
        raise StageContractError('REDACTED_2039')
    binding = request['source_bindings']
    dialogue_spans = binding.get('dialogue_spans', {})
    if version >= 89 and (not isinstance(dialogue_spans, dict)):
        raise StageContractError('REDACTED_2040')
    events = request['creative_input']['dialogue_events']
    by_id = {str(e['source_event_id']): e for e in events}
    compiled = []
    if version >= 65:
        articles_by_slot = {str(article.get('slot', '')): article for article in value['stories'] if isinstance(article, dict)}
        if set(articles_by_slot) != set(slots) or len(articles_by_slot) != len(slots):
            raise StageContractError('REDACTED_2041')
        articles = [(slot, articles_by_slot[slot]) for slot in slots]
    else:
        articles = list(zip(slots, value['stories'], strict=True))
    for slot, article in articles:
        expected_keys = {'slot', 'reference', 'lines'} if version >= 65 else {'reference', 'lines'}
        if not isinstance(article, dict) or set(article) != expected_keys:
            raise StageContractError(f'{slot}REDACTED_2042')
        reference = binding['references'].get(str(article['reference']))
        if not reference:
            raise StageContractError(f'{slot}REDACTED_2043')
        sequence: list[dict[str, Any]] = []
        context_ids: set[str] = set(by_id) if version >= 73 else set()
        if not isinstance(article['lines'], list) or not article['lines']:
            raise StageContractError(f'{slot}REDACTED_2044')
        writing_lines = article['lines']
        production_contract = request.get('production_contract', {})
        if not isinstance(production_contract, dict):
            production_contract = {}
        allowed_original_refs_by_slot = production_contract.get('allowed_original_dialogue_refs_by_slot', {})
        allowed_original_refs = set((str(item) for item in (allowed_original_refs_by_slot.get(slot, []) if version >= 65 and isinstance(allowed_original_refs_by_slot, dict) else production_contract.get('allowed_original_dialogue_refs', []))))
        allowed_restatement_refs_by_slot = production_contract.get('allowed_restatement_dialogue_refs_by_slot', {})
        allowed_restatement_refs = set((str(item) for item in (allowed_restatement_refs_by_slot.get(slot, production_contract.get('allowed_restatement_dialogue_refs', [])) if isinstance(allowed_restatement_refs_by_slot, dict) else production_contract.get('allowed_restatement_dialogue_refs', []))))
        if version >= 73:
            writing_lines = []
            story_refs = list(dict.fromkeys((str(line.get('source', '')).removeprefix('REDACTED_2045') for line in article['lines'] if isinstance(line, dict) and str(line.get('source', '')).startswith('REDACTED_2045'))))
            for line in article['lines']:
                if not isinstance(line, dict) or set(line) != {'source', 'text'}:
                    raise StageContractError(f'{slot}REDACTED_2046')
                label = str(line['source'])
                if label.startswith('REDACTED_2045'):
                    voice, refs = ('REDACTED_1921', [label.removeprefix('REDACTED_2045')])
                elif label.startswith('REDACTED_2047'):
                    ref = label.removeprefix('REDACTED_2047')
                    if version < 89 or ref in allowed_restatement_refs:
                        voice, refs = ('REDACTED_1923', [ref])
                    elif ref in allowed_original_refs:
                        voice, refs = ('REDACTED_1922', [ref])
                    else:
                        raise StageContractError(f'{slot}: {label}REDACTED_2048')
                elif label == 'REDACTED_1928':
                    if version >= 89:
                        raise StageContractError(f'{slot}REDACTED_2049')
                    voice, refs = ('REDACTED_1922', story_refs or ['REDACTED_2050'])
                else:
                    raise StageContractError(f'{slot}REDACTED_2051{label}')
                writing_lines.append({'voice': voice, 'from': refs, 'text': line['text']})
        for line in writing_lines:
            if not isinstance(line, dict) or set(line) != {'voice', 'from', 'text'}:
                raise StageContractError(f'{slot}REDACTED_2052')
            if not isinstance(line['text'], str) or not line['text'].strip():
                raise StageContractError(f'{slot}REDACTED_2053')
            refs = line['from']
            requirement_text = request['creative_input']['current_requirement']['text']
            correction_refs = []
            if isinstance(refs, list):
                for ref in refs:
                    if not isinstance(ref, str) or ref in binding['dialogue']:
                        continue
                    quoted = ref.removeprefix('REDACTED_2054')
                    if line['voice'] != 'REDACTED_1921' and requirement_text.strip() and (ref == 'REDACTED_2050' or (ref.startswith('REDACTED_2054') and quoted.strip() and (quoted in requirement_text))):
                        correction_refs.append(ref)
            if not isinstance(refs, list) or not refs or any((not isinstance(ref, str) or (ref not in binding['dialogue'] and ref not in correction_refs) for ref in refs)):
                raise StageContractError(f'{slot}REDACTED_2055')
            ids = list(dict.fromkeys((binding['dialogue'][ref] for ref in refs if ref in binding['dialogue'])))
            if not ids and (not correction_refs):
                raise StageContractError(f'{slot}REDACTED_2056')
            bound_dialogue_span: dict[str, Any] | None = None
            if version >= 89:
                if len(refs) != 1:
                    raise StageContractError(f'{slot}REDACTED_2057')
                candidate_span = dialogue_spans.get(refs[0])
                if not isinstance(candidate_span, dict) or len(ids) != 1 or str(candidate_span.get('source_event_id', '')) != ids[0]:
                    raise StageContractError(f'{slot}: {refs[0]}REDACTED_2058')
                bound_dialogue_span = candidate_span
            context_ids.update(ids)
            voice_kind = WRITING_VOICE_KINDS.get(line['voice'])
            if version < 38 and line['voice'] == 'REDACTED_1928':
                voice_kind = 'tts_bridge'
            if version >= 64 and isinstance(production_contract, dict):
                if line['voice'] == 'REDACTED_1921' and refs[0] not in allowed_original_refs:
                    raise StageContractError(f'{slot}: {refs[0]}REDACTED_2059')
                if line['voice'] == 'REDACTED_1923' and refs[0] not in allowed_restatement_refs:
                    raise StageContractError(f'{slot}: {refs[0]}REDACTED_2060')
                if version >= 89 and line['voice'] == 'REDACTED_1922' and (refs[0] not in allowed_original_refs):
                    raise StageContractError(f'{slot}: {refs[0]}REDACTED_2061')
            if line['voice'] == 'REDACTED_1921':
                if len(ids) != 1:
                    raise StageContractError(f'{slot}REDACTED_2062')
                if version >= 41:
                    rule = _dialogue_authoring_constraints(by_id[ids[0]])
                    allowed = request['output_scope'].get('shared_allowed_original_event_ids', request['output_scope'].get('shared_allowed_context_event_ids', by_id))
                    if not rule['original_selectable'] or ids[0] not in allowed:
                        raise StageContractError(f'{slot}: {refs[0]}REDACTED_2063')
                caption_text = line['text']
                event_text = str(by_id[ids[0]].get('text', ''))
                selected_character_span: dict[str, int] | None = None
                if version >= 89:
                    caption_text, character_start, character_end = _restore_original_span_excerpt(caption_text, by_id[ids[0]], bound_dialogue_span)
                    selected_character_span = {'transcript_character_start': character_start, 'transcript_character_end': character_end}
                elif version >= 71:
                    caption_text = _restore_original_excerpt(caption_text, by_id[ids[0]])
                if caption_text not in event_text:
                    source_words = caption_text.rstrip('REDACTED_2064')
                    added_suffix = caption_text[len(source_words):]
                    if source_words and added_suffix and (not added_suffix.strip('REDACTED_2064')) and (source_words in event_text):
                        start = event_text.find(source_words)
                        caption_text = event_text[start:start + len(source_words)]
                for modification in request['creative_input']['current_requirement'].get('modification', []):
                    target = modification['target_text']
                    targets = list(re.finditer(re.escape(target), event_text))
                    if selected_character_span is not None:
                        event_offset = int(by_id[ids[0]].get('effective_text_character_start', 0) or 0)
                        overlaps_modification = any((selected_character_span['transcript_character_start'] < event_offset + changed.end() and event_offset + changed.start() < selected_character_span['transcript_character_end'] for changed in targets))
                    else:
                        selections = list(re.finditer(re.escape(caption_text), event_text))
                        overlaps_modification = any((selected.start() < changed.end() and changed.start() < selected.end() for selected in selections for changed in targets))
                    if overlaps_modification:
                        raise StageContractError(f"{slot}: {refs[0]}REDACTED_2065{modification['user_quote']}")
                node = {'kind': voice_kind, 'source_event_id': ids[0], 'caption_units': [caption_text]}
                if selected_character_span is not None:
                    node['selected_text_character_span'] = selected_character_span
            elif line['voice'] == 'REDACTED_1923':
                if len(ids) == 1:
                    node = {'kind': voice_kind, 'source_event_id': ids[0], 'caption_units': [line['text']]}
                    if bound_dialogue_span is not None:
                        node['source_text_character_span'] = {'transcript_character_start': int(bound_dialogue_span['transcript_character_start']), 'transcript_character_end': int(bound_dialogue_span['transcript_character_end'])}
                else:
                    node = {'kind': 'tts_bridge', 'supports_source_event_ids': ids, 'caption_units': [line['text']]}
                    if correction_refs:
                        node['supports_current_requirement'] = True
            elif line['voice'] == 'REDACTED_1922' or (version < 38 and line['voice'] == 'REDACTED_1928'):
                node = {'kind': voice_kind, 'supports_source_event_ids': ids, 'caption_units': [line['text']]}
                if bound_dialogue_span is not None:
                    node['supports_source_text_spans'] = [{'source_event_id': ids[0], 'transcript_character_start': int(bound_dialogue_span['transcript_character_start']), 'transcript_character_end': int(bound_dialogue_span['transcript_character_end'])}]
                if correction_refs:
                    node['supports_current_requirement'] = True
            else:
                raise StageContractError(f'{slot}REDACTED_2066')
            sequence.append(node)
        normalized_sequence: list[dict[str, Any]] = []
        for node in sequence:
            if node.get('kind') == 'tts_bridge' and normalized_sequence and (normalized_sequence[-1].get('kind') == 'tts_bridge'):
                previous = normalized_sequence[-1]
                previous['caption_units'] = [*previous.get('caption_units', []), *node.get('caption_units', [])]
                previous['supports_source_event_ids'] = list(dict.fromkeys([*previous.get('supports_source_event_ids', []), *node.get('supports_source_event_ids', [])]))
                previous['supports_source_text_spans'] = [*previous.get('supports_source_text_spans', []), *node.get('supports_source_text_spans', [])]
                previous['supports_current_requirement'] = bool(previous.get('supports_current_requirement') or node.get('supports_current_requirement'))
                continue
            normalized_sequence.append(node)
        sequence = normalized_sequence
        assert_original_event_minimum((str(node.get('source_event_id', '')) for node in sequence if node.get('kind') == 'original'), str(request['output_scope'].get('ordinary_conversion_mode', 'long_conversion')), request['output_scope'].get('minimum_non_cta_original_events'))
        changed = True
        while changed:
            before = set(context_ids)
            sources = {str(by_id[e].get('complete_source_transcript_ref', '')) for e in context_ids} - {''}
            for event in events:
                identity = str(event['source_event_id'])
                if str(event.get('complete_source_transcript_ref', '')) in sources:
                    context_ids.add(identity)
                if identity in context_ids:
                    for key in ('question_event_id', 'answer_event_id'):
                        related = str(event.get(key, ''))
                        if related in by_id:
                            context_ids.add(related)
            changed = before != context_ids
        compiled.append({'story_key': slot, 'reference_sample_id': reference, 'conversion_mode': request['output_scope'].get('ordinary_conversion_mode', 'long_conversion'), **({'minimum_non_cta_original_events': request['output_scope']['minimum_non_cta_original_events']} if request['output_scope'].get('minimum_non_cta_original_events') is not None else {}), 'context_turn_ids': [str(e['source_event_id']) for e in events if str(e['source_event_id']) in context_ids], 'voice_sequence': sequence, 'overlays': [], 'packaging_owner': 'execution'})
    return {'stories': compiled, 'blocker': None}

def derive_voice_route(resolved_voice_sequence: list[dict[str, Any]]) -> str:
    modes = {str(node.get('voice_mode') or ('original' if str(node.get('decision', '')) in {'keep_original', 'trim_original'} else 'tts')) for node in resolved_voice_sequence if isinstance(node, dict)}
    if modes == {'original'}:
        return 'original_only'
    if modes == {'original', 'tts'}:
        return 'mixed_original_tts'
    if modes == {'tts'}:
        return 'tts_only'
    raise StageContractError(f'REDACTED_2067{sorted(modes)}')

def _voice_route_matches_request(actual: str, requested: str, *, automatic_tts_only: bool, optional_original: bool) -> bool:
    return not requested or actual == requested or (requested == 'mixed_original_tts' and actual == 'original_only') or (actual == 'tts_only' and (automatic_tts_only or optional_original))

def _visible_character_count(text: str) -> int:
    return sum((1 for character in text if character.isalnum()))

def _spoken_character_count(text: str) -> int:
    digits = 'REDACTED_2068'

    def integer(value: str, leading: bool=True) -> str:
        if len(value) > 8 or (len(value) > 1 and value.startswith('0')):
            return ''.join((digits[int(c)] for c in value))
        number = int(value)
        if number < 10:
            return digits[number]
        for power, unit in ((100000000, 'REDACTED_2069'), (10000, 'REDACTED_2070'), (1000, 'REDACTED_2071'), (100, 'REDACTED_2072'), (10, 'REDACTED_2073')):
            if number >= power:
                head, tail = divmod(number, power)
                prefix = '' if power == 10 and head == 1 and leading else integer(str(head))
                return prefix + unit + (('REDACTED_2074' if tail < power // 10 else '') + integer(str(tail), False) if tail else '')
        return ''

    def expand(match: re.Match[str]) -> str:
        whole, dot, fraction = match.group(0).partition('.')
        return integer(whole) + ('REDACTED_2075' + ''.join((digits[int(c)] for c in fraction)) if dot else '')
    return _visible_character_count(re.sub('REDACTED_2076', expand, text))

def _resolve_selected_trim_units(package_root: Path, event: DialogueEvent, selected_ids: list[str]) -> list[dict[str, Any]]:
    event_id = str(event.get('source_event_id', ''))
    complete_event_range = complete_selected_successful_event_range(package_root, event, selected_ids)
    if complete_event_range is not None:
        event['_runtime_complete_successful_event_range'] = complete_event_range
    cache_path = package_root / 'REDACTED_1301' / 'REDACTED_2077' / 'dialogue-units.json'
    alignment_input = {'mapping_version': POSITION_MAPPING_VERSION, 'mapping_basis': POSITION_MAPPING_BASIS, 'source_event_id': event_id, 'source_file': _source_file_identity(package_root, str(event.get('source_id', ''))), 'text': event.get('text'), 'source_range': copy.deepcopy(event.get('source_range')), 'semantic_binding': copy.deepcopy(event.get('semantic_binding', {})), 'timing_model': event.get('timing_model'), 'full_event_alignment_model': 'medium', 'word_timing': copy.deepcopy(event.get('word_timing', []))}
    cache = read_json(cache_path) if cache_path.is_file() else {}
    cached_events = {str(row.get('source_event_id', '')): row for row in cache.get('events', []) if isinstance(row, dict) and str(row.get('source_event_id', ''))} if cache.get('schema_version') == 4 else {}
    cached = cached_events.get(event_id)
    full_event_mapping = None
    if cache.get('schema_version') == 4 and isinstance(cached, dict) and full_event_alignment_inputs_match(cached.get('alignment_input', {}), alignment_input) and isinstance(cached.get('full_event_mapping'), dict) and (cached['full_event_mapping'].get('mapping_basis') == POSITION_MAPPING_BASIS):
        full_event_mapping = copy.deepcopy(cached['full_event_mapping'])
        if full_event_mapping.get('alignment_method') == 'existing_faster_whisper_word_timing':
            try:
                dialogue_trim_runs(event, full_event_mapping.get('units', []), selected_ids)
            except SmartEditError:
                full_event_mapping = None
    if full_event_mapping is None:
        try:
            full_event_mapping = resolve_dialogue_units([event], selected_unit_ids_by_event={event_id: selected_ids}, package_root=package_root)[event_id]
        except SmartEditError as exc:
            selected_ranges = [(int(unit.get('transcript_character_start', -1)), int(unit.get('transcript_character_end', -1))) for unit in event.get('dialogue_units', []) if isinstance(unit, dict) and str(unit.get('unit_id', '')) in set(selected_ids)]
            raise StageContractError(f'{event_id}REDACTED_2078{selected_ranges}REDACTED_2079{exc}') from exc
    full_event_mapping = reuse_existing_word_positions(event, full_event_mapping)
    if cached is None or cached.get('alignment_input') != alignment_input or cached.get('full_event_mapping') != full_event_mapping:
        cached_events[event_id] = {'source_event_id': event_id, 'alignment_input': alignment_input, 'mapping_basis': POSITION_MAPPING_BASIS, 'full_event_mapping': copy.deepcopy(full_event_mapping)}
        write_json_batch({cache_path: {'schema_version': 4, 'scope': 'affected_trim_events_full_position_map', 'events': list(cached_events.values())}}, allowed_root=package_root / 'REDACTED_1301')
    units = full_event_mapping.get('units', [])
    if not isinstance(units, list):
        raise StageContractError(f'{event_id}REDACTED_2080')
    by_id = {str(unit.get('unit_id', '')): unit for unit in units if isinstance(unit, dict) and str(unit.get('unit_id', ''))}
    missing = [unit_id for unit_id in selected_ids if unit_id not in by_id]
    if missing:
        raise StageContractError(f'{event_id}REDACTED_2081{missing}')
    return [copy.deepcopy(unit) for unit in units]

def _apply_original_text_decision(node: dict[str, Any], event: DialogueEvent, final_text: str) -> None:
    node.pop('decision', None)
    node.pop('selected_text_unit_ids', None)
    selected_character_span = node.pop('selected_text_character_span', None)
    span_start: int | None = None
    span_end: int | None = None
    if isinstance(selected_character_span, dict):
        try:
            span_start = int(selected_character_span['transcript_character_start'])
            span_end = int(selected_character_span['transcript_character_end'])
        except (KeyError, TypeError, ValueError) as exc:
            raise StageContractError(f"{event.get('source_event_id', '')}REDACTED_2082") from exc
        if span_start < 0 or span_end <= span_start:
            raise StageContractError(f"{event.get('source_event_id', '')}REDACTED_2082")
    event_text = str(event.get('text', ''))
    position_basis = event.get('semantic_binding', {}).get('position_basis', {})
    allowed_decisions = {str(value) for value in event.get('allowed_voice_decisions', [])}
    if not isinstance(event.get('original_prefix_exclusion'), dict) and final_text == event_text and (isinstance(position_basis, dict) and position_basis.get('supports_keep_original') is True or _registered_complete_successful_take(event)) and ('keep_original' in allowed_decisions):
        node['decision'] = 'keep_original'
        return
    if 'trim_original' not in allowed_decisions:
        raise StageContractError(f"{event.get('source_event_id', '')}REDACTED_2083")
    units = [unit for unit in event.get('dialogue_units', []) if isinstance(unit, dict) and str(unit.get('unit_id', ''))]
    edit = node.get('original_text_edit')
    if isinstance(edit, dict):
        ordered = [str(unit['unit_id']) for unit in units]
        by_id = {str(unit['unit_id']): unit for unit in units}
        selected = edit.get('selected_text_unit_ids', [])
        original = edit.get('original_text_unit_ids', [])
        if edit.get('source_event_id') != event.get('source_event_id') or edit.get('final_text') != final_text or (not edit.get('user_quote')) or (not isinstance(selected, list)) or (not selected) or (not isinstance(original, list)) or (not original) or (original != [value for value in ordered if value in set(original)]) or (selected != [value for value in original if value in set(selected)]) or (''.join((by_id[value]['text'] for value in original)).rstrip() != edit.get('original_text')) or (''.join((by_id[value]['text'] for value in selected)).rstrip() != final_text):
            raise StageContractError('REDACTED_2084')
        node['decision'] = 'trim_original'
        node['selected_text_unit_ids'] = list(selected)
        return
    expected_ids = [str(unit['unit_id']) for unit in units]
    expected_texts = [str(unit.get('text', '')) for unit in units]
    matched_ids: list[str] = []
    onset_edit = node.get('original_onset_edit')
    for start in range(len(expected_texts)):
        unit_start = int(units[start].get('transcript_character_start', -1))
        if span_start is not None and unit_start != span_start:
            continue
        if isinstance(onset_edit, dict) and int(units[start]['transcript_character_start']) != int(onset_edit['transcript_character_start']):
            continue
        joined = ''
        for end in range(start, len(expected_texts)):
            unit_end = int(units[end].get('transcript_character_end', -1))
            if span_end is not None and unit_end > span_end and event_text[span_end:unit_end].strip():
                break
            joined += expected_texts[end]
            if joined == final_text or joined.rstrip() == final_text:
                if span_end is not None and unit_end != span_end and (unit_end < span_end or event_text[span_end:unit_end].strip()):
                    continue
                matched_ids = expected_ids[start:end + 1]
                break
            if len(joined) >= len(final_text):
                break
        if matched_ids:
            break
    event_id = str(event.get('source_event_id', ''))
    if not matched_ids:
        raise StageContractError(f'{event_id}REDACTED_2085')
    if 'trim_original' not in allowed_decisions:
        raise StageContractError(f'{event_id}REDACTED_2086')
    node['decision'] = 'trim_original'
    node['selected_text_unit_ids'] = matched_ids

def resolve_voice_sequence(creative_voice_sequence: list[dict[str, Any]], complete_dialogue_registry: list[DialogueEvent], *, package_root: Path | None=None) -> list[ResolvedVoiceNode]:
    del package_root
    registry = {str(event.get('source_event_id', '')): event for event in complete_dialogue_registry if isinstance(event, dict) and str(event.get('source_event_id', ''))}
    resolved: list[ResolvedVoiceNode] = []
    for sequence_index, source_node in enumerate(creative_voice_sequence, start=1):
        if not isinstance(source_node, dict):
            raise StageContractError('REDACTED_2087')
        node = copy.deepcopy(source_node)
        kind = str(node.get('kind', '')).strip()
        caption_units = node.get('caption_units')
        if not isinstance(caption_units, list) or not caption_units or any((not isinstance(unit, str) or not unit for unit in caption_units)):
            raise StageContractError(f'REDACTED_2088{sequence_index}REDACTED_2089')
        final_text = ''.join(caption_units)
        source_event_ids: list[str] = []
        character_references: list[dict[str, int]] = []
        voice_mode = 'tts'
        if kind in {'original', 'tts_restatement'}:
            source_event_id = str(node.get('source_event_id', '')).strip()
            event = registry.get(source_event_id)
            if event is None:
                raise StageContractError(f'REDACTED_2088{sequence_index}REDACTED_2090{source_event_id}')
            if str(event.get('availability', 'usable')) == 'reject':
                raise StageContractError(f'{source_event_id}REDACTED_2091')
            source_event_ids = [source_event_id]
            if kind == 'original':
                if event.get('original_voice_available') is False:
                    raise StageContractError(f'{source_event_id}REDACTED_2092')
                _apply_original_text_decision(node, event, final_text)
                selected_ids = [str(value) for value in node.get('selected_text_unit_ids', [])]
                if node.get('decision') == 'keep_original':
                    selected_ids = [str(unit.get('unit_id', '')) for unit in event.get('dialogue_units', []) if isinstance(unit, dict) and str(unit.get('unit_id', ''))]
                by_id = {str(unit.get('unit_id', '')): unit for unit in event.get('dialogue_units', []) if isinstance(unit, dict) and str(unit.get('unit_id', ''))}
                if not selected_ids or any((value not in by_id for value in selected_ids)):
                    raise StageContractError(f'{source_event_id}REDACTED_2093')
                selected_text = ''.join((str(by_id[value].get('text', '')) for value in selected_ids))
                if selected_text != final_text and selected_text.rstrip() != final_text:
                    raise StageContractError(f'{source_event_id}REDACTED_2094')
                character_references = [{'transcript_character_start': int(by_id[value].get('transcript_character_start', 0)), 'transcript_character_end': int(by_id[value].get('transcript_character_end', 0))} for value in selected_ids]
                node['selected_text_unit_ids'] = selected_ids
                voice_mode = 'original'
        elif kind == 'tts_bridge':
            source_event_ids = [str(value) for value in node.get('supports_source_event_ids', [])]
            unknown = sorted(set(source_event_ids) - set(registry))
            if unknown:
                raise StageContractError(f'REDACTED_2095{unknown}')
        else:
            raise StageContractError(f'REDACTED_2088{sequence_index}REDACTED_2096{kind}')
        resolved.append({'sequence_index': sequence_index, 'voice_mode': voice_mode, 'kind': kind, 'decision': str(node.get('decision', kind)), **({'source_event_id': source_event_ids[0]} if kind in {'original', 'tts_restatement'} and source_event_ids else {}), **({'supports_source_event_ids': source_event_ids} if kind == 'tts_bridge' else {}), **({'source_text_character_span': copy.deepcopy(node['source_text_character_span'])} if kind == 'tts_restatement' and isinstance(node.get('source_text_character_span'), dict) else {}), **({'supports_source_text_spans': copy.deepcopy(node['supports_source_text_spans'])} if kind == 'tts_bridge' and isinstance(node.get('supports_source_text_spans'), list) else {}), **({'supports_current_requirement': bool(node.get('supports_current_requirement'))} if kind == 'tts_bridge' else {}), 'source_event_ids': source_event_ids, **(_voice_context_binding(node, registry) if kind == 'tts_bridge' else {}), 'final_text': final_text, 'caption_units': list(caption_units), 'selected_text_unit_ids': list(node.get('selected_text_unit_ids', [])), 'transcript_character_references': character_references, **({'original_text_edit': copy.deepcopy(node['original_text_edit'])} if isinstance(node.get('original_text_edit'), dict) else {}), 'source_ranges': [], 'text_to_source_mapping': [], 'position_status': 'pending_sound_preparation' if voice_mode == 'original' else 'REDACTED_1430'})
    return resolved

def materialize_voice_sequence(creative_voice_sequence: list[dict[str, Any]], complete_dialogue_registry: list[DialogueEvent], *, package_root: Path | None=None) -> list[ResolvedVoiceNode]:
    registry = {str(event.get('source_event_id', '')): {**event, 'text': event.get('original_context_text', event.get('text', ''))} for event in complete_dialogue_registry if isinstance(event, dict) and str(event.get('source_event_id', ''))}
    resolved: list[ResolvedVoiceNode] = []
    boundary_issues: list[str] = []
    for sequence_index, raw in enumerate(creative_voice_sequence, start=1):
        if not isinstance(raw, dict):
            raise StageContractError('REDACTED_2087')
        kind = str(raw.get('kind', '')).strip()
        caption_units = raw.get('caption_units')
        if not isinstance(caption_units, list) or not caption_units or any((not isinstance(unit, str) or not unit for unit in caption_units)):
            raise StageContractError(f'REDACTED_2088{sequence_index}REDACTED_2089')
        final_text = ''.join(caption_units)
        if kind in {'original', 'tts_restatement'}:
            source_event_id = str(raw.get('source_event_id', '')).strip()
            event = registry.get(source_event_id)
            if event is None:
                raise StageContractError(f'REDACTED_2088{sequence_index}REDACTED_2090{source_event_id}')
            if str(event.get('availability', 'usable')) == 'reject':
                raise StageContractError(f'{source_event_id}REDACTED_2097')
            if kind == 'tts_restatement':
                resolved.append({'sequence_index': sequence_index, 'voice_mode': 'tts', 'kind': 'tts_restatement', 'decision': 'tts_restatement', 'source_event_id': source_event_id, 'source_event_ids': [source_event_id], **({'source_text_character_span': copy.deepcopy(raw['source_text_character_span'])} if isinstance(raw.get('source_text_character_span'), dict) else {}), 'final_text': final_text, 'caption_units': list(caption_units), 'source_ranges': [], 'text_to_source_mapping': [{'final_text_start': 0, 'final_text_end': len(final_text), 'source_event_ids': [source_event_id], 'source_ranges': []}]})
                continue
            if event.get('original_voice_available') is False:
                raise StageContractError(f'{source_event_id}REDACTED_2098')
            _apply_original_text_decision(raw, event, final_text)
            onset_edit = raw.get('original_onset_edit')
            if isinstance(onset_edit, dict):
                if onset_edit.get('source_event_id') != source_event_id or onset_edit.get('final_text') != final_text or (not onset_edit.get('user_quote')):
                    raise StageContractError('REDACTED_2099')
                event = {**event, 'original_onset_edit': onset_edit}
            decision = str(raw.get('decision', '')).strip()
            if decision not in {'keep_original', 'trim_original'}:
                raise StageContractError(f'{source_event_id}REDACTED_2100')
            prefix_exclusion = event.get('original_prefix_exclusion')
            if decision == 'keep_original' and isinstance(prefix_exclusion, dict):
                raise StageContractError(f'{source_event_id}REDACTED_2101')
            position_basis = event.get('semantic_binding', {}).get('position_basis', {})
            if decision == 'keep_original' and ((not isinstance(position_basis, dict) or position_basis.get('supports_keep_original') is not True) and (not _registered_complete_successful_take(event))):
                raise StageContractError(f'{source_event_id}REDACTED_2102')
            units = copy.deepcopy(event.get('dialogue_units', []))
            if decision == 'trim_original' and (not units):
                raise StageContractError(f'{source_event_id}REDACTED_2103')
            unit_by_id = {str(unit.get('unit_id', '')): unit for unit in units if isinstance(unit, dict) and str(unit.get('unit_id', ''))}
            expected_order = [str(unit['unit_id']) for unit in units]
            if decision == 'keep_original':
                selected_ids = expected_order
            else:
                selected_ids = raw.get('selected_text_unit_ids')
                if selected_ids is None:
                    selected_ids = raw.get('aligned_unit_ids')
            if decision == 'trim_original' and (not isinstance(selected_ids, list) or not selected_ids):
                raise StageContractError(f'{source_event_id}REDACTED_2104')
            selected_ids = [str(value) for value in selected_ids]
            if len(selected_ids) != len(set(selected_ids)) or any((value not in unit_by_id for value in selected_ids)):
                raise StageContractError(f'{source_event_id}REDACTED_2105')
            if selected_ids != [value for value in expected_order if value in set(selected_ids)]:
                raise StageContractError(f'{source_event_id}REDACTED_2106')
            if decision == 'trim_original' and isinstance(prefix_exclusion, dict):
                excluded_ids = {str(value) for value in prefix_exclusion.get('excluded_text_unit_ids', [])}
                selected_excluded_ids = [value for value in selected_ids if value in excluded_ids]
                if selected_excluded_ids:
                    raise StageContractError(f'{source_event_id}REDACTED_2107{selected_excluded_ids}')
            if decision == 'trim_original':
                if package_root is None:
                    raise StageContractError(f'{source_event_id}REDACTED_2108')
                units = _resolve_selected_trim_units(package_root, event, selected_ids)
                unit_by_id = {str(unit['unit_id']): unit for unit in units}
            selected_units = [unit_by_id[value] for value in selected_ids]
            selected_text = ''.join((str(unit.get('text', '')) for unit in selected_units))
            if selected_units and selected_text != final_text and (selected_text.rstrip() != final_text):
                raise StageContractError(f'{source_event_id}REDACTED_2109')
            source_ranges: list[dict[str, Any]] = []
            text_to_source_mapping: list[dict[str, Any]] = []
            selected_runs: list[dict[str, Any]] = []
            if decision == 'keep_original':
                if isinstance(position_basis, dict) and position_basis.get('method') == 'whole_source_context_range':
                    semantic_ranges = [row for row in event.get('semantic_binding', {}).get('source_ranges', []) if isinstance(row, dict)]
                    if not semantic_ranges:
                        raise StageContractError(f'{source_event_id}REDACTED_2110')
                    event_range = {'source_start_us': min((int(row['source_start_us']) for row in semantic_ranges)), 'source_end_us': max((int(row['source_end_us']) for row in semantic_ranges)), 'position_precision': 'source_level_range', 'timing_authority': False}
                else:
                    event_range = copy.deepcopy(event['source_range'])
                event_range['text'] = final_text
                event_range['aligned_unit_ids'] = list(selected_ids)
                event_range['transcript_character_ranges'] = [{'transcript_character_start': 0, 'transcript_character_end': len(str(event.get('text', '')))}]
                source_ranges = [event_range]
                text_to_source_mapping = [{'source_event_id': source_event_id, 'transcript_character_start': 0, 'transcript_character_end': len(str(event.get('text', ''))), 'final_text_start': 0, 'final_text_end': len(final_text), 'source_start_us': int(event_range['source_start_us']), 'source_end_us': int(event_range['source_end_us']), 'position_precision': str(position_basis.get('precision', 'whole_event_range')), 'timing_authority': bool(position_basis.get('timing_authority', False))}]
            boundary_range_only = bool(decision == 'trim_original' and selected_units and any(('source_start_us' not in unit or 'source_end_us' not in unit for unit in selected_units)))
            if decision == 'trim_original':
                try:
                    selected_runs = dialogue_trim_runs(event, units, selected_ids)
                except SmartEditError as exc:
                    selected_character_ranges = []
                    for unit in selected_units:
                        left = int(unit['transcript_character_start'])
                        right = int(unit['transcript_character_end'])
                        if selected_character_ranges and selected_character_ranges[-1][1] == left:
                            selected_character_ranges[-1][1] = right
                        else:
                            selected_character_ranges.append([left, right])
                    boundary_issues.append(f'REDACTED_2088{sequence_index}REDACTED_2111{source_event_id}REDACTED_2112{selected_character_ranges}REDACTED_2113{final_text!r}REDACTED_257{exc}')
                    continue
            if boundary_range_only:
                final_offset = 0
                for positioned_run in selected_runs:
                    run = positioned_run['units']
                    first_unit, last_unit = (run[0], run[-1])
                    raw_start = int(first_unit['transcript_character_start'])
                    raw_end = int(last_unit['transcript_character_end'])
                    boundary_start_us = positioned_run['source_start_us']
                    boundary_end_us = positioned_run['source_end_us']
                    run_text = ''.join((str(unit['text']) for unit in run))
                    display_run_text = run_text
                    if final_offset + len(run_text) > len(final_text):
                        display_run_text = run_text.rstrip()
                    if final_text[final_offset:final_offset + len(display_run_text)] != display_run_text:
                        raise StageContractError(f'{source_event_id}REDACTED_2114')
                    character_range = {'transcript_character_start': raw_start, 'transcript_character_end': raw_end}
                    position_precision = str(positioned_run.get('position_precision', 'continuous_range_boundary_words'))
                    source_ranges.append({'source_start_us': boundary_start_us, 'source_end_us': boundary_end_us, 'text': run_text, 'aligned_unit_ids': [str(unit['unit_id']) for unit in run], 'transcript_character_ranges': [character_range], 'position_precision': position_precision, 'timing_authority': False, **({'semantic_chunk_start_us': int(positioned_run['semantic_chunk_start_us']), 'preceding_semantic_end_us': int(positioned_run['preceding_semantic_end_us'])} if position_precision == 'whole_semantic_source_range' else {})})
                    text_to_source_mapping.append({'source_event_id': source_event_id, **character_range, 'final_text_start': final_offset, 'final_text_end': final_offset + len(display_run_text), 'source_start_us': boundary_start_us, 'source_end_us': boundary_end_us, 'position_precision': position_precision, 'timing_authority': False})
                    final_offset += len(display_run_text)
            elif decision == 'trim_original':
                for positioned_run in selected_runs:
                    run = positioned_run['units']
                    run_text = ''.join((str(unit['text']) for unit in run))
                    position_precision = str(positioned_run.get('position_precision', 'word_aligned_character_interpolation'))
                    source_ranges.append({'source_start_us': int(positioned_run['source_start_us']), 'source_end_us': int(positioned_run['source_end_us']), 'text': run_text, 'aligned_unit_ids': [str(unit['unit_id']) for unit in run], 'transcript_character_ranges': [{'transcript_character_start': int(unit['transcript_character_start']), 'transcript_character_end': int(unit['transcript_character_end'])} for unit in run], 'position_precision': position_precision, 'timing_authority': False})
            final_cursor = 0
            for unit in selected_units if decision == 'trim_original' and (not boundary_range_only) else []:
                start_us = int(unit['source_start_us'])
                end_us = int(unit['source_end_us'])
                text = str(unit['text'])
                text_to_source_mapping.append({'aligned_unit_id': str(unit['unit_id']), 'source_event_id': source_event_id, 'transcript_character_start': int(unit.get('transcript_character_start', 0)), 'transcript_character_end': int(unit.get('transcript_character_end', 0)), 'final_text_start': final_cursor, 'final_text_end': final_cursor + len(text), 'source_start_us': start_us, 'source_end_us': end_us, 'position_precision': str(unit.get('position_precision', 'word_aligned_character_interpolation')), 'timing_authority': False})
                final_cursor += len(text)
            resolved_original = {'sequence_index': sequence_index, 'voice_mode': 'original', 'kind': 'original', 'decision': decision, 'source_event_id': source_event_id, 'source_event_ids': [source_event_id], 'aligned_unit_ids': selected_ids, 'selected_text_unit_ids': selected_ids, 'final_text': final_text, 'caption_units': list(caption_units), 'source_ranges': source_ranges, 'text_to_source_mapping': text_to_source_mapping}
            if decision == 'trim_original' and isinstance(prefix_exclusion, dict):
                selected_character_starts = [int(unit.get('transcript_character_start', -1)) for unit in selected_units if isinstance(unit, dict)]
                if selected_character_starts and min(selected_character_starts) == int(prefix_exclusion.get('transcript_character_end', -2)):
                    confirmed_prefix = copy.deepcopy(prefix_exclusion)
                    confirmed_prefix['disposition'] = 'confirmed_exclude_from_original'
                    confirmed_prefix['confirmation_source'] = 'voice_sequence_selected_character_range'
                    resolved_original['confirmed_prefix_exclusion'] = confirmed_prefix
            if package_root is None:
                raise StageContractError(f'{source_event_id}REDACTED_2115')
            if isinstance(onset_edit, dict):
                resolved_original['original_onset_edit'] = copy.deepcopy(onset_edit)
            if isinstance(raw.get('original_text_edit'), dict):
                resolved_original['original_text_edit'] = copy.deepcopy(raw['original_text_edit'])
            try:
                resolved_original = protect_original_voice_onsets(package_root, event, resolved_original, positioned_units=units)
            except SmartEditError as exc:
                raise StageContractError(f'{source_event_id}: {exc}') from exc
            resolved.append(resolved_original)
            continue
        if kind != 'tts_bridge':
            raise StageContractError(f'REDACTED_2088{sequence_index}REDACTED_2096{kind}')
        supports = [str(value) for value in raw.get('supports_source_event_ids', [])]
        unknown = sorted(set(supports) - set(registry))
        if unknown:
            raise StageContractError(f'REDACTED_2095{unknown}')
        resolved.append({'sequence_index': sequence_index, 'voice_mode': 'tts', 'kind': 'tts_bridge', 'decision': 'tts_bridge', 'supports_source_event_ids': supports, **({'supports_source_text_spans': copy.deepcopy(raw['supports_source_text_spans'])} if isinstance(raw.get('supports_source_text_spans'), list) else {}), 'supports_current_requirement': bool(raw.get('supports_current_requirement')), 'source_event_ids': supports, **_voice_context_binding(raw, registry), 'final_text': final_text, 'caption_units': list(caption_units), 'source_ranges': [], 'text_to_source_mapping': [{'final_text_start': 0, 'final_text_end': len(final_text), 'source_event_ids': supports, 'source_ranges': []}]})
    if boundary_issues:
        raise VoiceBoundaryError(boundary_issues)
    return resolved

def _validate_voice_editorial_sequence(sequence: list[dict[str, Any]], dialogue_events: list[DialogueEvent]) -> None:
    registry = {str(event.get('source_event_id', '')): event for event in dialogue_events if isinstance(event, dict)}
    for index, row in enumerate(sequence):
        if not isinstance(row, dict):
            raise StageContractError(f'REDACTED_2116{index}REDACTED_2117')
        kind = str(row.get('kind', ''))
        captions = row.get('caption_units')
        if not isinstance(captions, list) or not captions or any((not isinstance(value, str) or not value for value in captions)):
            raise StageContractError(f'REDACTED_2116{index}REDACTED_2118')
        final_text = ''.join(captions)
        if kind in {'original', 'tts_restatement'}:
            event_id = str(row.get('source_event_id', ''))
            event = registry.get(event_id)
            if event is None:
                raise StageContractError(f'REDACTED_2116{index}REDACTED_2119')
            if kind == 'tts_restatement':
                continue
            _apply_original_text_decision(row, event, final_text)
            decision = str(row.get('decision', ''))
            if decision == 'keep_original':
                if final_text != str(event.get('text', '')):
                    raise StageContractError(f'{event_id}REDACTED_2120')
                if event.get('original_voice_available') is False:
                    raise StageContractError(f'{event_id}REDACTED_2121')
                if isinstance(event.get('original_prefix_exclusion'), dict):
                    raise StageContractError(f'{event_id}REDACTED_2122')
                continue
            if decision != 'trim_original':
                raise StageContractError(f'{event_id}REDACTED_2123')
            if event.get('trim_original_available') is False:
                raise StageContractError(f'{event_id}REDACTED_2124')
            selected = row.get('selected_text_unit_ids')
            if selected is None:
                selected = row.get('aligned_unit_ids')
            units = [unit for unit in event.get('dialogue_units', []) if isinstance(unit, dict)]
            ordered_ids = [str(unit.get('unit_id', '')) for unit in units]
            if not isinstance(selected, list) or not selected:
                raise StageContractError(f'{event_id}REDACTED_2125')
            selected_ids = [str(value) for value in selected]
            if len(selected_ids) != len(set(selected_ids)) or selected_ids != [value for value in ordered_ids if value in set(selected_ids)]:
                raise StageContractError(f'{event_id}REDACTED_2126')
            unit_by_id = {str(unit.get('unit_id', '')): unit for unit in units}
            if any((value not in unit_by_id for value in selected_ids)):
                raise StageContractError(f'{event_id}REDACTED_2127')
            prefix_exclusion = event.get('original_prefix_exclusion')
            excluded_ids = {str(value) for value in prefix_exclusion.get('excluded_text_unit_ids', [])} if isinstance(prefix_exclusion, dict) else set()
            selected_excluded = [value for value in selected_ids if value in excluded_ids]
            if selected_excluded:
                raise StageContractError(f'{event_id}REDACTED_2128{selected_excluded}')
            selected_text = ''.join((str(unit_by_id[value].get('text', '')) for value in selected_ids))
            if selected_text != final_text and selected_text.rstrip() != final_text:
                raise StageContractError(f'{event_id}REDACTED_2129')
            continue
        if kind != 'tts_bridge':
            raise StageContractError(f'REDACTED_2116{index}REDACTED_2130')
        supports = row.get('supports_source_event_ids', [])
        _voice_context_binding(row, registry)
        if not isinstance(supports, list) or any((str(value) not in registry for value in supports)):
            raise StageContractError(f'REDACTED_2116{index}REDACTED_2131')

def _creative_duration_contract(mode: str, requirement: Any) -> dict[str, float | bool]:
    text = requirement.get('text', '') if isinstance(requirement, dict) else requirement
    explicit = duration_requirement_from_text(str(text))
    if isinstance(requirement, dict) and requirement.get('duration_requirement'):
        explicit = requirement['duration_requirement']
    try:
        low, high, high_inclusive = conversion_duration_bounds(mode, explicit)
    except ValueError as exc:
        raise StageContractError(str(exc)) from exc
    if explicit.get('kind') == 'unbounded':
        return {'minimum': 0.0, 'maximum': None, 'maximum_inclusive': True, 'unbounded': True}
    contract: dict[str, float | bool] = {'minimum': float(low), 'maximum': float(high), 'maximum_inclusive': bool(high_inclusive)}
    if 'target_seconds' in explicit:
        target = float(explicit['target_seconds'])
        if target < low or target > high or (target == high and (not high_inclusive)):
            raise StageContractError(f'REDACTED_2132{target}REDACTED_2133{low}REDACTED_2134{high}REDACTED_2135')
        contract['target'] = target
    return contract

def _creative_duration_bounds(mode: str, requirement: Any) -> tuple[float, float]:
    contract = _creative_duration_contract(mode, requirement)
    return (float(contract['minimum']), float('inf') if contract.get('unbounded') else float(contract['maximum']))

def writing_duration_budget(contract: dict[str, Any]) -> dict[str, Any]:
    if contract.get('unbounded'):
        return {}
    if 'target' not in contract and float(contract['minimum']) >= 30.0 and (float(contract['maximum']) <= 35.0):
        return {'REDACTED_1376': 295}
    if 'target' not in contract and (float(contract['minimum']), float(contract['maximum'])) == (30.0, 50.0):
        return {'REDACTED_1376': 250}
    if 'target' not in contract and (float(contract['minimum']), float(contract['maximum'])) == (20.0, 30.0):
        return {'REDACTED_1376': 150}
    target = float(contract.get('target', (float(contract['minimum']) + float(contract['maximum'])) / 2))
    cps = DEFAULT_TTS_TARGET_CPS * DEFAULT_TTS_PLAYBACK_RATE
    if 'target' in contract and target <= float(contract['minimum']) + 1e-09 and (float(contract['maximum']) > target):
        target *= 1.4
    return {'REDACTED_1376': round(target * cps)}

def _budget_retained_source_ranges(package_root: Path | None, events: list[DialogueEvent], stories: list[dict[str, Any]]) -> dict[str, list[dict[str, int]]]:
    if package_root is None:
        return {}
    index_path = package_root / 'REDACTED_2136'
    if not index_path.is_file():
        return {}
    adopted_ids = {str(node.get('source_event_id', '')) for story in stories if isinstance(story, dict) for node in story.get('voice_sequence', []) if isinstance(node, dict) and node.get('kind') == 'original'}
    sources = {_normal_source_id(event.get('source_id')).casefold() for event in events if event.get('source_event_id') in adopted_ids}
    retained_by_source = {}
    for item in read_json(index_path).get('materials', []):
        source_id = _normal_source_id(item.get('relative_path'))
        key = source_id.casefold()
        if key not in sources:
            continue
        evidence = item.get('prestory_roughcut', {})
        if evidence.get('status') != 'ready':
            continue
        source = package_root / source_id
        stat = source.stat()
        identity = {'relative_path': item['relative_path'], 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'duration_us': item['duration_us']}
        if evidence.get('source_identity') != identity or evidence.get('proxy', {}).get('has_audio') is not True:
            raise StageContractError(f'{source_id}REDACTED_2137')
        retained = evidence.get('retained_source_ranges', [])
        cursor = 0
        mapping = []
        previous_end = 0
        for row in retained:
            start, end = (int(row['source_start_us']), int(row['source_end_us']))
            if not previous_end <= start < end <= int(item['duration_us']):
                raise StageContractError(f'{source_id}REDACTED_2138')
            mapping.append({'roughcut_start_us': cursor, 'roughcut_end_us': cursor + end - start, 'source_start_us': start, 'source_end_us': end})
            cursor += end - start
            previous_end = end
        if not mapping or mapping != evidence.get('timeline_map'):
            raise StageContractError(f'{source_id}REDACTED_2139')
        retained_by_source[key] = retained
    return retained_by_source

def _budget_range_duration_us(start: int, end: int, retained: list[dict[str, int]] | None) -> int:
    if retained is None:
        return max(0, end - start)
    return sum((max(0, min(end, row['source_end_us']) - max(start, row['source_start_us'])) for row in retained))

def _original_seconds_per_character(event: DialogueEvent, retained: list[dict[str, int]] | None=None) -> float:
    start_us, end_us = dialogue_audio_bounds(event)
    full_text = str(event.get('original_context_text') or event.get('text', ''))
    characters = _visible_character_count(full_text)
    return _budget_range_duration_us(start_us, end_us, retained) / 1000000 / DEFAULT_SPEECH_PLAYBACK_RATE / characters if characters else 0.0

def _planned_voice_duration_breakdown_seconds(sequence: list[dict[str, Any]], dialogue_event_by_id: dict[str, DialogueEvent], *, retained_by_source: dict[str, list[dict[str, int]]] | None=None) -> dict[str, float]:
    original_characters_by_event: dict[str, int] = {}
    resolved_original_seconds = 0.0
    tts_characters = 0
    for node in sequence:
        if not isinstance(node, dict):
            continue
        text = ''.join((str(value) for value in node.get('caption_units', [])))
        visible = _visible_character_count(text)
        kind = str(node.get('kind', ''))
        if kind == 'original':
            event_id = str(node.get('source_event_id', ''))
            event = dialogue_event_by_id.get(event_id, {})
            retained = (retained_by_source or {}).get(_normal_source_id(event.get('source_id')).casefold())
            source_ranges = node.get('source_ranges')
            if isinstance(source_ranges, list) and source_ranges:
                resolved_original_seconds += sum((_budget_range_duration_us(int(row.get('source_start_us', 0)), int(row.get('source_end_us', 0)), retained) / 1000000 for row in source_ranges if isinstance(row, dict))) / DEFAULT_SPEECH_PLAYBACK_RATE
            else:
                original_characters_by_event[event_id] = original_characters_by_event.get(event_id, 0) + visible
        elif kind in {'tts_bridge', 'tts_restatement'}:
            tts_characters += _spoken_character_count(text)
    tts_seconds = tts_characters / (DEFAULT_TTS_TARGET_CPS * DEFAULT_TTS_PLAYBACK_RATE)
    for event_id, selected_characters in original_characters_by_event.items():
        event = dialogue_event_by_id.get(event_id, {})
        available_characters = _visible_character_count(str(event.get('text', '')))
        resolved_original_seconds += min(selected_characters, available_characters) * _original_seconds_per_character(event, (retained_by_source or {}).get(_normal_source_id(event.get('source_id')).casefold()))
    return {'original': resolved_original_seconds, 'tts': tts_seconds, 'total': resolved_original_seconds + tts_seconds}

def _planned_voice_duration_seconds(sequence: list[dict[str, Any]], dialogue_event_by_id: dict[str, DialogueEvent]) -> float:
    return _planned_voice_duration_breakdown_seconds(sequence, dialogue_event_by_id)['total']

def _validate_mixed_voice_gap_structure(story_key: str, sequence: list[dict[str, Any]], *, voice_route: str) -> None:
    if voice_route != 'mixed_original_tts':
        return
    previous_was_bridge = False
    for index, row in enumerate(sequence):
        kind = str(row.get('kind', '')) if isinstance(row, dict) else ''
        current_is_bridge = kind == 'tts_bridge'
        if current_is_bridge and previous_was_bridge:
            raise StageContractError(f'{story_key}REDACTED_2140{index - 1}:{index + 1}REDACTED_2141')
        previous_was_bridge = current_is_bridge

def _missing_required_originals(required_ids: set[str], selected_ids: set[str], event_by_id: dict[str, dict[str, Any]], *, exact_identity: bool=False) -> list[str]:
    if exact_identity:
        return sorted(required_ids - selected_ids)
    selected_spoken = {''.join((character for character in str(event_by_id.get(event_id, {}).get('text', '')) if character.isalnum())) for event_id in selected_ids}
    return sorted((event_id for event_id in required_ids if ''.join((character for character in str(event_by_id.get(event_id, {}).get('text', '')) if character.isalnum())) not in selected_spoken))

def validate_creative_result(value: Any, creative_input: CreativeInput, output_scope: dict[str, Any] | None=None, *, package_root: Path | None=None) -> list[dict[str, Any]]:
    creative_input = normalize_creative_input(creative_input)
    if not isinstance(value, dict) or set(value) != {'stories', 'blocker'}:
        raise StageContractError('REDACTED_2142')
    blocker = value.get('blocker')
    if blocker is not None and (not isinstance(blocker, str)):
        raise StageContractError('REDACTED_2143')
    if isinstance(blocker, str) and blocker.strip():
        raise StageContractError(f'REDACTED_2144{blocker.strip()}')
    stories = copy.deepcopy(value.get('stories'))
    if not isinstance(stories, list) or not stories:
        raise StageContractError('REDACTED_2145')
    for story in stories:
        if not isinstance(story, dict):
            continue
        if not isinstance(story.get('selected_voice_sequence'), list):
            story['selected_voice_sequence'] = list(dict.fromkeys((str(node.get('source_event_id', '')) for node in story.get('voice_sequence', []) if isinstance(node, dict) and node.get('kind') in {'original', 'tts_restatement'} and str(node.get('source_event_id', '')))))
        selected_sequence = story.get('selected_voice_sequence')
        if isinstance(selected_sequence, list) and any((isinstance(value, dict) for value in selected_sequence)):
            story['selected_voice_sequence'] = list(dict.fromkeys((str(node.get('source_event_id', '')) for node in selected_sequence if isinstance(node, dict) and node.get('kind') in {'original', 'tts_restatement'} and str(node.get('source_event_id', '')))))
        elif isinstance(selected_sequence, list):
            story['selected_voice_sequence'] = list(dict.fromkeys((str(value) for value in selected_sequence if str(value))))
        for legacy_field in ('audience_question', 'story_promise', 'completion', 'hook_source_event_id', 'source_event_functions'):
            story.pop(legacy_field, None)
        for node in story.get('voice_sequence', []):
            if not isinstance(node, dict):
                continue
            for explanation_field in ('reason', 'bridge_purpose', 'story_function_id', 'current_requirement_quote'):
                node.pop(explanation_field, None)
    sample_ids = {str(row.get('sample_id', '')) for row in creative_input.get('zigou_samples', []) if isinstance(row, dict)}
    sample_by_id = {str(row.get('sample_id', '')): row for row in creative_input.get('zigou_samples', []) if isinstance(row, dict) and str(row.get('sample_id', ''))}
    dialogue_event_ids = {str(row.get('source_event_id', '')) for row in creative_input.get('dialogue_events', []) if isinstance(row, dict)}
    dialogue_event_by_id = {str(row.get('source_event_id', '')): row for row in creative_input.get('dialogue_events', []) if isinstance(row, dict) and str(row.get('source_event_id', ''))}
    seen_keys: set[str] = set()
    requested_story_keys = [str(value).strip() for value in (output_scope or {}).get('requested_slots', []) if str(value).strip()]
    shared_allowed_context_event_ids = [str(event_id) for event_id in (output_scope or {}).get('shared_allowed_context_event_ids', []) if str(event_id)]
    production_seed_rows = [{'slot': str(row.get('slot', '')).strip().upper(), 'story_key': str(row.get('story_id', '')).strip(), 'required': {str(event_id) for event_id in row.get('required_event_ids', []) if str(event_id)}, 'allowed': [str(event_id) for event_id in row.get('allowed_context_event_ids', []) if str(event_id)] if isinstance(row.get('allowed_context_event_ids'), list) else list(shared_allowed_context_event_ids)} for row in (output_scope or {}).get('story_seeds', []) if isinstance(row, dict) and isinstance(row.get('required_event_ids'), list)]
    seed_story_key_by_slot = {row['slot']: row['story_key'] for row in production_seed_rows if row['slot'] and row['story_key']}
    if requested_story_keys:
        returned_by_key = {str(story.get('story_key', '')).strip(): story for story in stories if isinstance(story, dict) and str(story.get('story_key', '')).strip()}
        final_stories: list[dict[str, Any]] = []
        used_object_ids: set[int] = set()
        for ordinal, slot in enumerate(requested_story_keys):
            story = returned_by_key.get(slot)
            if story is None:
                seeded_key = seed_story_key_by_slot.get(slot, '')
                story = returned_by_key.get(seeded_key)
            if story is None and ordinal < len(stories):
                story = stories[ordinal] if isinstance(stories[ordinal], dict) else None
            if story is None or id(story) in used_object_ids:
                raise StageContractError(f'{slot}REDACTED_2146')
            used_object_ids.add(id(story))
            story['story_key'] = slot
            story.pop('status', None)
            final_stories.append(story)
        stories = final_stories
    elif len(stories) > 1:
        raise StageContractError('REDACTED_2147')
    ownership_stories = [{'story_key': str(story.get('story_key', '')), 'voice_sequence': copy.deepcopy(story.get('voice_sequence', []))} for story in stories if isinstance(story, dict)]
    budget_retained_ranges = _budget_retained_source_ranges(package_root, creative_input['dialogue_events'], stories)
    for index, story in enumerate(stories, start=1):
        if not isinstance(story, dict):
            raise StageContractError(f'REDACTED_2148{index - 1}REDACTED_2117')
        story_key = str(story.get('story_key', '')).strip()
        if not story_key or story_key in seen_keys:
            raise StageContractError('REDACTED_2149')
        seen_keys.add(story_key)
        context_ids = story.get('context_turn_ids')
        automatic_tts_only = story_key in {str(value) for value in (output_scope or {}).get('automatic_tts_only_slots', [])}
        if not isinstance(context_ids, list) or (not context_ids and (output_scope or {}).get('requested_voice_route') != 'tts_only' and (not automatic_tts_only)) or len(context_ids) != len(set(context_ids)):
            raise StageContractError(f'{story_key}REDACTED_2150')
        event_ids = story.get('selected_voice_sequence')
        if not isinstance(event_ids, list) or len(event_ids) != len(set(event_ids)):
            raise StageContractError(f'{story_key}REDACTED_2151')
        context_ids = [str(value) for value in context_ids]
        event_ids = [str(value) for value in event_ids]
        unknown_event_ids = sorted(set(context_ids) - dialogue_event_ids)
        if unknown_event_ids:
            raise StageContractError(f'{story_key}REDACTED_2152{unknown_event_ids}')
        context_ids.sort(key=lambda event_id: int(dialogue_event_by_id[event_id].get('event_order', dialogue_event_by_id[event_id].get('source_order', 0))))
        story['context_turn_ids'] = list(context_ids)
        if not set(event_ids) <= set(context_ids):
            raise StageContractError(f'{story_key}REDACTED_2153')
        rejected_selected_ids = [event_id for event_id in event_ids if str(dialogue_event_by_id.get(event_id, {}).get('availability', 'usable')) == 'reject']
        if rejected_selected_ids:
            raise StageContractError(f'{story_key}REDACTED_2154{rejected_selected_ids}')
        story['ordered_source_event_ids'] = list(event_ids)
        matched_seed = next((row for row in production_seed_rows if row['slot'] == story_key.upper()), None)
        if not event_ids and story_key not in output_scope.get('optional_original_slots', []) and (output_scope.get('requested_voice_route') != 'tts_only') and (story_key not in output_scope.get('automatic_tts_only_slots', [])):
            raise StageContractError(f'{story_key}REDACTED_2155')
        story['_production_target'] = True
        story['status'] = 'complete'
        original_voice_event_ids = {str(node.get('source_event_id', '')) for node in story.get('voice_sequence', []) if isinstance(node, dict) and node.get('kind') == 'original' and str(node.get('source_event_id', ''))}
        if matched_seed and output_scope.get('requested_voice_route') != 'tts_only':
            missing_required_originals = _missing_required_originals(matched_seed['required'], original_voice_event_ids, dialogue_event_by_id, exact_identity=story_key.upper() in {str(slot).upper() for slot in output_scope.get('quick_take_bindings', {})})
            if missing_required_originals:
                raise StageContractError(f'{story_key}REDACTED_2156{missing_required_originals}')
        cross_presenter_cta_event_ids = {str(event_id) for event_id in output_scope.get('cross_presenter_cta_event_ids', []) if str(event_id)}
        host_genders = {rule['host_gender'] for event_id in original_voice_event_ids if event_id not in cross_presenter_cta_event_ids for rule in [_dialogue_authoring_constraints(dialogue_event_by_id[event_id])] if rule['host_gender'] is not None}
        if len(host_genders) > 1:
            raise StageContractError(f'{story_key}REDACTED_2157')
        selected_reference_id = str(story.get('reference_sample_id', '')).strip()
        if story.get('reference_binding') == 'provided_context':
            provided = [str(row['sample_id']) for row in creative_input['zigou_samples']]
            if story.get('reference_sample_ids') != provided or not provided:
                raise StageContractError(f'{story_key}REDACTED_2158')
            selected_reference_id = provided[0]
        elif selected_reference_id not in sample_ids:
            raise StageContractError(f'{story_key}REDACTED_2159')
        story['reference_sample_id'] = selected_reference_id
        if story.get('reference_binding') != 'provided_context':
            story['reference_sample_ids'] = [selected_reference_id]
        if story.get('conversion_mode') not in {'long_conversion', 'real_voice_short_conversion', 'one_take_quick'}:
            raise StageContractError(f'{story_key}REDACTED_2160')
        conversion_mode = str(story['conversion_mode'])
        minimum_original_events = output_scope.get('minimum_non_cta_original_events')
        if minimum_original_events is not None:
            story['minimum_non_cta_original_events'] = int(minimum_original_events)
        story.pop('duration_seconds', None)
        sequence = story.get('voice_sequence')
        if not isinstance(sequence, list) or not sequence:
            raise StageContractError(f'{story_key}REDACTED_2161')
        if story.get('reference_binding') != 'provided_context':
            _validate_source_labeled_reference_voice_contract(story_key, sequence, str(sample_by_id[selected_reference_id].get('full_text', '')))
        sequence_source_ids = [str(row.get('source_event_id', '')).strip() for row in sequence if isinstance(row, dict) and row.get('kind') in {'original', 'tts_restatement'}]
        if list(dict.fromkeys(sequence_source_ids)) != event_ids:
            raise StageContractError(f'{story_key}REDACTED_2162')
        _validate_voice_editorial_sequence(sequence, creative_input['dialogue_events'])
        for row in sequence:
            if not isinstance(row, dict):
                continue
            row.pop('visual_sequence', None)
            row.pop('visual_purpose', None)
            row.pop('selected_visual_candidate_id', None)
        story['voice_route'] = derive_voice_route(sequence)
        requested_voice_route = str(output_scope.get('requested_voice_route', '')).strip()
        automatic_tts_only = story_key in {str(value) for value in output_scope.get('automatic_tts_only_slots', [])}
        optional_original = story_key in output_scope.get('optional_original_slots', [])
        if story['voice_route'] == 'tts_only' and requested_voice_route != 'tts_only' and (not optional_original) and (not automatic_tts_only):
            raise StageContractError(f'{story_key}REDACTED_2163')
        if not _voice_route_matches_request(story['voice_route'], requested_voice_route, automatic_tts_only=automatic_tts_only, optional_original=optional_original):
            raise StageContractError(f"{story_key}REDACTED_2164{story['voice_route']}REDACTED_2165{requested_voice_route}REDACTED_2166")
        _validate_mixed_voice_gap_structure(story_key, sequence, voice_route=str(story['voice_route']))
        story['script'] = ''.join((''.join((str(piece) for piece in row.get('caption_units', []))) for row in sequence if isinstance(row, dict)))
        if not story['script'].strip():
            raise StageContractError(f'{story_key}REDACTED_2167')
        if conversion_mode in CONVERSION_DURATION_SECONDS:
            duration_sequence = resolve_voice_sequence(sequence, creative_input['dialogue_events'], package_root=package_root) if package_root is not None else sequence
            duration_breakdown = _planned_voice_duration_breakdown_seconds(duration_sequence, dialogue_event_by_id, retained_by_source=budget_retained_ranges)
            planned_duration = duration_breakdown['total']
            story['duration_estimate_seconds'] = round(planned_duration, 3)
        overlays = story.get('overlays')
        if conversion_mode == 'one_take_quick' and overlays is None:
            overlays = []
        if not isinstance(overlays, list) or (conversion_mode != 'one_take_quick' and story.get('packaging_owner') != 'execution' and (len(overlays) < 4)):
            raise StageContractError(f'{story_key}REDACTED_2168')
        previous_end_by_beat: dict[int, int] = {}
        for overlay in overlays:
            if not isinstance(overlay, dict):
                raise StageContractError(f'{story_key}REDACTED_2169')
            beat_index = overlay.get('beat_index')
            start = overlay.get('caption_unit_start')
            end = overlay.get('caption_unit_end')
            if not isinstance(beat_index, int) or isinstance(beat_index, bool) or (not 0 <= beat_index < len(sequence)) or (not isinstance(start, int)) or isinstance(start, bool) or (not isinstance(end, int)) or isinstance(end, bool):
                raise StageContractError(f'{story_key}REDACTED_2170')
            caption_units = sequence[beat_index].get('caption_units', [])
            if not previous_end_by_beat.get(beat_index, 0) <= start < end <= len(caption_units):
                raise StageContractError(f'{story_key}REDACTED_2171')
            text = str(overlay.get('text', '')).strip()
            if not 2 <= _visible_character_count(text) <= 8:
                raise StageContractError(f'{story_key}REDACTED_2172')
            previous_end_by_beat[beat_index] = end
    _validate_original_story_ownership(ownership_stories, creative_input['dialogue_events'])
    return stories

def _original_adoption_character_span(identity: str, node: dict[str, Any], event_by_id: dict[str, DialogueEvent]) -> tuple[int | None, int | None]:
    span = node.get('selected_text_character_span')
    start = span.get('transcript_character_start') if isinstance(span, dict) else None
    end = span.get('transcript_character_end') if isinstance(span, dict) else None
    if isinstance(start, int) and (not isinstance(start, bool)) and isinstance(end, int) and (not isinstance(end, bool)) and (0 <= start < end):
        return (start, end)
    event = event_by_id.get(identity, {})
    selected_ids = node.get('selected_text_unit_ids')
    unit_by_id = {str(unit.get('unit_id', '')): unit for unit in event.get('dialogue_units', []) if isinstance(unit, dict) and str(unit.get('unit_id', ''))}
    if isinstance(selected_ids, list) and selected_ids and all((str(value) in unit_by_id for value in selected_ids)):
        selected_units = [unit_by_id[str(value)] for value in selected_ids]
        unit_start = min((int(unit['transcript_character_start']) for unit in selected_units))
        unit_end = max((int(unit['transcript_character_end']) for unit in selected_units))
        if 0 <= unit_start < unit_end:
            return (unit_start, unit_end)
    if node.get('decision') == 'keep_original' and identity in event_by_id:
        event_text = str(event.get('text', ''))
        if event_text:
            return (0, len(event_text))
    return (None, None)

def _validate_original_story_ownership(stories: list[dict[str, Any]], dialogue_events: list[DialogueEvent] | None=None) -> set[str]:
    event_by_id = {str(event.get('source_event_id', '')): event for event in dialogue_events or [] if isinstance(event, dict) and str(event.get('source_event_id', ''))}
    adoptions: dict[str, list[tuple[str, int | None, int | None]]] = {}
    for index, story in enumerate(stories):
        owner = str(story.get('story_key', '')) or str(index)
        for node in story.get('voice_sequence', []):
            if isinstance(node, dict) and node.get('kind') == 'original':
                identity = str(node.get('source_event_id', ''))
                start, end = _original_adoption_character_span(identity, node, event_by_id)
                adoptions.setdefault(identity, []).append((owner, start, end))
    conflicts: dict[str, list[str]] = {}
    for identity, rows in adoptions.items():
        owners = sorted({owner for owner, _, _ in rows})
        if len(owners) <= ORIGINAL_EVENT_USAGE['maximum_story_owners']:
            continue
        if any((start is None or end is None for _, start, end in rows)):
            conflicts[identity] = owners
            continue
        overlapping_owners: set[str] = set()
        for left_index, (left_owner, left_start, left_end) in enumerate(rows):
            for right_owner, right_start, right_end in rows[left_index + 1:]:
                if left_owner == right_owner:
                    continue
                assert left_start is not None and left_end is not None
                assert right_start is not None and right_end is not None
                if left_start < right_end and right_start < left_end:
                    overlapping_owners.update((left_owner, right_owner))
        if len(overlapping_owners) > ORIGINAL_EVENT_USAGE['maximum_story_owners']:
            conflicts[identity] = sorted(overlapping_owners)
    if conflicts:
        raise StageContractError(f'REDACTED_2173{conflicts}')
    return set(adoptions)

def compile_source_story(dialogue_events: list[DialogueEvent], package_name: str, stories: list[dict[str, Any]], *, voice_policy_mode: str) -> tuple[dict[str, Any], dict[str, str]]:
    required_events = {str(row['source_event_id']): {'source_event_id': str(row['source_event_id']), 'material_candidate_id': str(row['material_candidate_id']), 'event_type': 'speech_action', 'statement': str(row['text']), 'text_status': str(row['text_status']), 'source_id': str(row['source_id']), 'source_start_us': int(row['source_range']['source_start_us']), 'source_end_us': int(row['source_range']['source_end_us']), 'speaker_line_id': str(row['speaker_line_id']), 'speaker_gender': str(row['speaker_gender']), 'speech_role': str(row['speech_role']), 'source_order': int(row['event_order'])} for row in dialogue_events}
    assigned = _validate_original_story_ownership(stories, dialogue_events)
    unknown = sorted(set(assigned) - set(required_events))
    if unknown:
        raise StageContractError(f'REDACTED_2174{unknown}')
    final_stories: list[dict[str, Any]] = []
    story_id_by_key: dict[str, str] = {}
    event_by_id = {str(event.get('source_event_id', '')): event for event in dialogue_events if isinstance(event, dict) and str(event.get('source_event_id', ''))}
    for story in stories:
        story_key = str(story['story_key'])
        story_id = f'REDACTED_2175{story_key}'
        story_id_by_key[story_key] = story_id
        ordered_ids = list(dict.fromkeys((str(node['source_event_id']) for node in story['voice_sequence'] if node.get('kind') == 'original')))
        context_ids = [str(value) for value in story['context_turn_ids']]
        source_rows = [required_events[event_id] for event_id in ordered_ids]
        context_rows = [required_events[event_id] for event_id in context_ids]
        original_adoption_spans: list[dict[str, Any]] = []
        for node in story['voice_sequence']:
            if not isinstance(node, dict) or node.get('kind') != 'original':
                continue
            event_id = str(node.get('source_event_id', ''))
            start, end = _original_adoption_character_span(event_id, node, event_by_id)
            if start is None or end is None:
                continue
            original_adoption_spans.append({'source_event_id': event_id, 'transcript_character_start': start, 'transcript_character_end': end})
        participant_rows = source_rows or context_rows
        host = next((row for row in participant_rows if row.get('speech_role') == 'host_delivery'), participant_rows[0] if participant_rows else {})
        final_stories.append({'story_id': story_id, 'slot': story_key, 'speaker_line_id': str(host.get('speaker_line_id', '')).strip(), 'speaker_gender': str(host.get('speaker_gender', 'unknown')), 'participant_speaker_line_ids': list(dict.fromkeys((str(row.get('speaker_line_id', '')).strip() for row in source_rows or [host] if str(row.get('speaker_line_id', '')).strip()))), 'context_turn_ids': context_ids, 'ordered_event_ids': ordered_ids, 'original_adoption_spans': original_adoption_spans, 'voice_route': str(story.get('voice_route', '')).strip()})
    return ({'schema_version': 4, 'dialogue_registry_contract_version': 2, 'story_type': 'source_story', 'source_story_id': f'REDACTED_2176{package_name}', 'package_name': package_name, 'voice_policy_mode': voice_policy_mode, 'events': sorted(required_events.values(), key=lambda row: int(row['source_order'])), 'stories': final_stories, 'planned_output_story_ids': [row['story_id'] for row in final_stories]}, story_id_by_key)

def apply_resolved_voice_sequence_to_request(request: dict[str, Any], resolved_voice_sequence: list[ResolvedVoiceNode]) -> dict[str, Any]:
    prepared = copy.deepcopy(request)
    by_id = {str(node.get('event_id', '')): node for node in resolved_voice_sequence if isinstance(node, dict) and str(node.get('event_id', ''))}
    for node in prepared.get('voice_events', []):
        if not isinstance(node, dict):
            raise StageContractError('REDACTED_2177')
        event_id = str(node.get('event_id', ''))
        resolved = by_id.get(event_id)
        if resolved is None:
            raise StageContractError(f'{event_id}REDACTED_2178')
        final_text = str(resolved.get('final_text', ''))
        if not final_text:
            raise StageContractError(f'{event_id}REDACTED_2179')
        if node.get('voice_mode') == 'original':
            node['source_verbatim_text'] = str(node.get('verbatim_text', ''))
            node['verbatim_text'] = final_text
            node['source_ranges'] = copy.deepcopy(resolved.get('source_ranges', []))
        else:
            node['corresponding_text'] = final_text
    return prepared
