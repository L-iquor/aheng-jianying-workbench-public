from __future__ import annotations
try:
    from scripts.aheng_speech_events import project_registered_whole_take_range
except ImportError:
    from aheng_speech_events import project_registered_whole_take_range
try:
    from scripts.aheng_media_reuse import initial_batch_reuse_allowed, media_reuse_allowed
except ImportError:
    from aheng_media_reuse import initial_batch_reuse_allowed, media_reuse_allowed
from collections import Counter
import copy
from typing import Any
SOURCE_STORY_SCHEMA_VERSION = 4
LEGACY_SOURCE_STORY_SCHEMA_VERSION = 2
DELIVERY_STORY_SCHEMA_VERSION = 1
SOURCE_STORY_CONTRACT_VERSION = 4
STORY_MODEL_CONTRACT_VERSION = 5
SOURCE_STORY_TYPE = 'source_story'
DELIVERY_STORY_TYPE = 'delivery_story'
DELIVERY_ORIGINS = {'original', 'transcript_tts', 'tts_bridge'}
SOURCE_VOICE_OVERRIDE_MODE = 'replace_unintelligible_original_with_tts'
NORMAL_RESTATEMENT_POLICY_MODE = 'confirmed_original_meaning_tts_restatement'
DELIVERY_VOICE_ROUTES = {'original_only', 'mixed_original_tts', 'tts_only'}

class StoryModelError(ValueError):
    pass

def _required_text(value: Any, label: str) -> str:
    text = str(value or '').strip()
    if not text:
        raise StoryModelError(f'{label}REDACTED_4418')
    return text

def _required_int(value: Any, label: str, *, minimum: int=0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise StoryModelError(f'{label}REDACTED_5666{minimum}REDACTED_1599')
    return value

def _source_event_rows(materials: dict[str, Any]) -> list[dict[str, Any]]:
    material_order = {str(item.get('source_id') or item.get('relative_path') or item.get('file') or '').replace('\\', '/').casefold(): index for index, item in enumerate(materials.get('materials', [])) if isinstance(item, dict)}
    policy_mode = str(materials.get('voice_policy', {}).get('mode', '')).strip()
    text_status = 'provisional_requires_listening_review' if policy_mode in {'adaptive_three_route', 'assisted_original_required'} else 'human_listened_verbatim'
    rows: list[dict[str, Any]] = []
    for claim in materials.get('story_claims', []):
        if not isinstance(claim, dict):
            continue
        candidate_id = str(claim.get('candidate_id', '')).strip()
        source_id = str(claim.get('source_id', '')).strip().replace('\\', '/')
        event_type = str(claim.get('event_type', '')).strip()
        if not candidate_id or not source_id or event_type != 'speech_action':
            continue
        semantic_events = claim.get('semantic_events')
        event_inputs = semantic_events if isinstance(semantic_events, list) and semantic_events else [{'source_event_id': candidate_id, 'spoken_text': claim.get('spoken_text'), 'source_start_us': claim.get('source_start_us'), 'source_end_us': claim.get('source_end_us')}]
        for semantic_index, semantic_event in enumerate(event_inputs, start=1):
            if not isinstance(semantic_event, dict):
                continue
            source_event_id = str(semantic_event.get('source_event_id', '')).strip()
            event_start_us = semantic_event.get('source_start_us')
            row = {'source_event_id': source_event_id, 'material_candidate_id': candidate_id, 'event_type': event_type, 'statement': str(semantic_event.get('spoken_text', '')).strip(), 'text_status': text_status, 'source_id': source_id, 'source_start_us': event_start_us, 'source_end_us': semantic_event.get('source_end_us'), '_source_sort': (material_order.get(source_id.casefold(), len(material_order)), int(event_start_us or 0), semantic_index, source_event_id)}
            for field in ('speaker_line_id', 'speaker_gender', 'speech_role'):
                if str(claim.get(field, '')).strip():
                    row[field] = claim.get(field)
            rows.append(row)
    rows.sort(key=lambda item: item['_source_sort'])
    for index, row in enumerate(rows, start=1):
        row.pop('_source_sort', None)
        row['source_order'] = index
    return rows

def build_source_story_context(materials: dict[str, Any]) -> dict[str, Any]:
    schema_version = SOURCE_STORY_SCHEMA_VERSION
    required_top_level = ['source_story_id', 'package_name', 'voice_policy_mode', 'events']
    event_author_fields: list[str] = []
    adaptive_routes = int(materials.get('story_model_contract_version', 0)) >= 5
    if schema_version == SOURCE_STORY_SCHEMA_VERSION:
        required_top_level.insert(-1, 'stories')
    story_author_fields = ['story_id', 'slot', 'speaker_line_id', 'speaker_gender', 'participant_speaker_line_ids', 'context_turn_ids', 'ordered_event_ids', 'voice_route'] if schema_version == SOURCE_STORY_SCHEMA_VERSION else []
    return {'schema_version': schema_version, 'story_type': SOURCE_STORY_TYPE, 'package_name': str(materials.get('package', '')).strip(), 'voice_policy_mode': str(materials.get('voice_policy', {}).get('mode', '')).strip(), 'required_events': _source_event_rows(materials), 'output_contract': {'schema_version': schema_version, 'story_type': SOURCE_STORY_TYPE, 'required_top_level': required_top_level, 'event_author_fields': event_author_fields, 'story_author_fields': story_author_fields, 'production_voice_route_options': {'original_only': 'REDACTED_5667', 'mixed_original_tts': 'REDACTED_5668'} if adaptive_routes else None, 'event_copy_rule': 'REDACTED_5669'}, 'authoring_rule': 'REDACTED_5670' + ('REDACTED_5671' if schema_version == SOURCE_STORY_SCHEMA_VERSION else 'REDACTED_5672') + ('REDACTED_5673' if adaptive_routes else '') + 'REDACTED_5674' + 'REDACTED_5675'}

def validate_source_story(source_story: dict[str, Any], materials: dict[str, Any], dialogue_events: list[dict[str, Any]] | None=None) -> dict[str, Any]:
    schema_version = source_story.get('schema_version')
    if schema_version != SOURCE_STORY_SCHEMA_VERSION:
        raise StoryModelError('REDACTED_5676')
    if source_story.get('story_type') != SOURCE_STORY_TYPE:
        raise StoryModelError('REDACTED_5677')
    package_name = _required_text(source_story.get('package_name'), 'source_story.package_name')
    _required_text(source_story.get('source_story_id'), 'source_story.source_story_id')
    expected_package = str(materials.get('package', '')).strip()
    if expected_package and package_name != expected_package:
        raise StoryModelError('REDACTED_5678')
    if 'slot' in source_story or 'slots' in source_story:
        raise StoryModelError('REDACTED_5679')
    expected_policy = str(materials.get('voice_policy', {}).get('mode', '')).strip()
    if source_story.get('voice_policy_mode') != expected_policy:
        raise StoryModelError('REDACTED_5680')
    for forbidden in ('facts', 'fact_functions', 'visual_support_functions', 'visual_supports'):
        if forbidden in source_story:
            raise StoryModelError(f'REDACTED_5681{forbidden}')
    registry_contract = source_story.get('dialogue_registry_contract_version') in {1, 2}
    if registry_contract:
        if not isinstance(dialogue_events, list):
            raise StoryModelError('REDACTED_5682')
        expected_rows = [{'source_event_id': str(row.get('source_event_id', '')), 'material_candidate_id': str(row.get('material_candidate_id', '')), 'event_type': 'speech_action', 'statement': str(row.get('text', '')), 'text_status': str(row.get('text_status', '')), 'source_id': str(row.get('source_id', '')), 'source_start_us': int(row.get('source_range', {}).get('source_start_us', -1)), 'source_end_us': int(row.get('source_range', {}).get('source_end_us', -1)), 'source_order': int(row.get('event_order', index)), 'speaker_line_id': str(row.get('speaker_line_id', '')), 'speaker_gender': str(row.get('speaker_gender', 'unknown')), 'speech_role': str(row.get('speech_role', ''))} for index, row in enumerate(dialogue_events, start=1) if isinstance(row, dict)]
    else:
        expected_rows = _source_event_rows(materials)
    expected = {row['source_event_id']: row for row in expected_rows}
    current_events = {row['source_event_id']: row for row in dialogue_events or []}
    adaptive_routes = int(materials.get('story_model_contract_version', 0)) >= 5
    events = source_story.get('events')
    if not isinstance(events, list) or (not events and (not adaptive_routes)):
        raise StoryModelError('REDACTED_5683')
    ids = [_required_text(item.get('source_event_id'), 'REDACTED_5684') for item in events if isinstance(item, dict)]
    if len(ids) != len(events):
        raise StoryModelError('REDACTED_5685')
    counts = Counter(ids)
    duplicated = sorted((event_id for event_id, count in counts.items() if count > 1))
    if duplicated:
        raise StoryModelError('REDACTED_5686' + ', '.join(duplicated))
    missing = sorted(set(expected) - set(ids))
    unknown = sorted(set(ids) - set(expected))
    if missing:
        raise StoryModelError('REDACTED_5687' + ', '.join(missing))
    if unknown:
        raise StoryModelError('REDACTED_5688' + ', '.join(unknown))
    copy_fields = ['material_candidate_id', 'event_type', 'statement', 'text_status', 'source_id', 'source_start_us', 'source_end_us']
    if schema_version >= SOURCE_STORY_SCHEMA_VERSION:
        copy_fields.extend(('speaker_line_id', 'speaker_gender', 'speech_role'))
    for index, event in enumerate(events, start=1):
        event_id = ids[index - 1]
        source = expected[event_id]
        event = project_registered_whole_take_range(event, current_events.get(event_id, {}), materials)
        source_order = _required_int(event.get('source_order'), f'REDACTED_5689{index - 1}REDACTED_5690', minimum=1)
        if source_order != int(source['source_order']):
            raise StoryModelError('REDACTED_5691')
        for field in copy_fields:
            if event.get(field) != source.get(field):
                raise StoryModelError(f'REDACTED_5692{event_id}.{field}REDACTED_5693')
        forbidden_event_fields = {'story_id', 'story_ids', 'selection_status', 'selection_status_by_candidate'} & set(event)
        if forbidden_event_fields:
            raise StoryModelError(f'REDACTED_5692{event_id}REDACTED_5694{sorted(forbidden_event_fields)}')
    stories = source_story.get('stories')
    if not isinstance(stories, list) or not stories:
        raise StoryModelError('REDACTED_5695')
    event_by_id = {str(item['source_event_id']): item for item in events}
    story_ids: set[str] = set()
    slots: set[str] = set()
    assigned_selected: dict[str, list[dict[str, Any]]] = {}
    for story_index, story in enumerate(stories):
        label = f'REDACTED_5696{story_index}]'
        if not isinstance(story, dict):
            raise StoryModelError(f'{label}REDACTED_5697')
        story_id = _required_text(story.get('story_id'), f'{label}REDACTED_5698')
        slot = _required_text(story.get('slot'), f'{label}REDACTED_5699')
        if story_id in story_ids or slot in slots:
            raise StoryModelError('REDACTED_5700')
        story_ids.add(story_id)
        slots.add(slot)
        voice_route = _required_text(story.get('voice_route'), f'{label}REDACTED_5701')
        if voice_route not in DELIVERY_VOICE_ROUTES:
            raise StoryModelError(f'{label}REDACTED_5702')
        context_turn_ids = story.get('context_turn_ids')
        ordered_event_ids = story.get('ordered_event_ids')
        no_dialogue_tts = voice_route == 'tts_only' and isinstance(context_turn_ids, list) and (not context_turn_ids) and isinstance(ordered_event_ids, list) and (not ordered_event_ids)
        speaker_line_id = str(story.get('speaker_line_id', '')) if no_dialogue_tts else _required_text(story.get('speaker_line_id'), f'{label}REDACTED_5703')
        participant_line_ids = story.get('participant_speaker_line_ids')
        if not isinstance(participant_line_ids, list) or (not no_dialogue_tts and (not participant_line_ids or speaker_line_id not in participant_line_ids)) or (no_dialogue_tts and (speaker_line_id or participant_line_ids)) or (len(participant_line_ids) != len(set(participant_line_ids))):
            raise StoryModelError(f'{label}REDACTED_5704')
        if not isinstance(context_turn_ids, list) or (not context_turn_ids and (not no_dialogue_tts)):
            raise StoryModelError(f'{label}REDACTED_5705')
        if not isinstance(ordered_event_ids, list) or (voice_route != 'tts_only' and (not ordered_event_ids)):
            raise StoryModelError(f'{label}REDACTED_5706')
        if len(context_turn_ids) != len(set(context_turn_ids)) or len(ordered_event_ids) != len(set(ordered_event_ids)):
            raise StoryModelError(f'{label}REDACTED_5707')
        if not set(ordered_event_ids) <= set(context_turn_ids):
            raise StoryModelError(f'{label}REDACTED_5708')
        unknown_ids = sorted(set(context_turn_ids) - set(event_by_id))
        if unknown_ids:
            raise StoryModelError(f'{label}REDACTED_5709{unknown_ids}')
        source_orders = [int(event_by_id[event_id]['source_order']) for event_id in context_turn_ids]
        if source_orders != sorted(source_orders):
            raise StoryModelError(f'{label}REDACTED_5710')
        adoption_spans = story.get('original_adoption_spans')
        span_contract = isinstance(adoption_spans, list)
        if span_contract:
            normalized_spans: list[dict[str, Any]] = []
            for span_index, span in enumerate(adoption_spans):
                span_label = f'{label}REDACTED_5711{span_index}]'
                if not isinstance(span, dict):
                    raise StoryModelError(f'{span_label}REDACTED_5697')
                event_id = _required_text(span.get('source_event_id'), f'{span_label}REDACTED_5712')
                start = _required_int(span.get('transcript_character_start'), f'{span_label}REDACTED_5713')
                end = _required_int(span.get('transcript_character_end'), f'{span_label}REDACTED_5714', minimum=1)
                if event_id not in ordered_event_ids or end <= start:
                    raise StoryModelError(f'{span_label}REDACTED_5715')
                normalized_spans.append({'source_event_id': event_id, 'transcript_character_start': start, 'transcript_character_end': end})
            if voice_route != 'tts_only' and {row['source_event_id'] for row in normalized_spans} != set(ordered_event_ids):
                raise StoryModelError(f'{label}REDACTED_5716')
        if not media_reuse_allowed(story, slot):
            if span_contract:
                for span in normalized_spans:
                    assigned_selected.setdefault(span['source_event_id'], []).append({'slot': slot, 'start': span['transcript_character_start'], 'end': span['transcript_character_end']})
            else:
                for value in ordered_event_ids:
                    assigned_selected.setdefault(str(value), []).append({'slot': slot, 'start': None, 'end': None})
    planned_ids = source_story.get('planned_output_story_ids')
    if planned_ids != [str(story['story_id']) for story in stories]:
        raise StoryModelError('REDACTED_5717')
    for adoptions in assigned_selected.values():
        for index, left in enumerate(adoptions):
            for right in adoptions[index + 1:]:
                if initial_batch_reuse_allowed(left['slot'], right['slot']):
                    continue
                disjoint = left['start'] is not None and left['end'] is not None and (right['start'] is not None) and (right['end'] is not None) and (left['end'] <= right['start'] or right['end'] <= left['start'])
                if not disjoint:
                    raise StoryModelError('REDACTED_5718')
    return source_story

def validate_delivery_story(delivery_story: dict[str, Any], source_story: dict[str, Any], reference_sequence: list[dict[str, Any]]) -> dict[str, Any]:
    if delivery_story.get('schema_version') != DELIVERY_STORY_SCHEMA_VERSION:
        raise StoryModelError('REDACTED_5719')
    if delivery_story.get('story_type') != DELIVERY_STORY_TYPE:
        raise StoryModelError('REDACTED_5720')
    _required_text(delivery_story.get('delivery_story_id'), 'delivery_story.delivery_story_id')
    _required_text(delivery_story.get('slot'), 'delivery_story.slot')
    _required_text(delivery_story.get('reference_sample_id'), 'delivery_story.reference_sample_id')
    all_source_events = {str(item.get('source_event_id', '')): item for item in source_story.get('events', []) if isinstance(item, dict)}
    source_events = all_source_events
    context_events = all_source_events
    selected_story_id = ''
    voice_route = str(delivery_story.get('voice_route', '')).strip()
    if voice_route not in DELIVERY_VOICE_ROUTES:
        raise StoryModelError('REDACTED_5721')
    if source_story.get('schema_version') == SOURCE_STORY_SCHEMA_VERSION:
        selected_story_id = _required_text(delivery_story.get('source_story_id'), 'delivery_story.source_story_id')
        source_story_row = next((item for item in source_story.get('stories', []) if isinstance(item, dict) and item.get('story_id') == selected_story_id), None)
        if source_story_row is None:
            raise StoryModelError('REDACTED_5722')
        if voice_route != str(source_story_row.get('voice_route', '')).strip():
            raise StoryModelError('REDACTED_5723')
        context_event_ids = list(source_story_row.get('context_turn_ids', []))
        story_event_ids = list(source_story_row.get('ordered_event_ids', []))
        context_events = {event_id: all_source_events[event_id] for event_id in context_event_ids if event_id in all_source_events}
        source_events = {event_id: all_source_events[event_id] for event_id in story_event_ids if event_id in all_source_events}
        if voice_route == 'tts_only':
            source_events = context_events
    beats = delivery_story.get('beats')
    if not isinstance(beats, list) or not beats:
        raise StoryModelError('REDACTED_5563')
    beat_by_id: dict[str, dict[str, Any]] = {}
    used_source_event_ids: list[str] = []
    used_original_event_ids: list[str] = []
    override = delivery_story.get('source_voice_override')
    if override is not None and (not isinstance(override, dict)):
        raise StoryModelError('REDACTED_5724')
    override_event_ids: set[str] = set()
    original_spans_by_event: dict[str, set[tuple[int, int]]] = {}
    if source_story.get('schema_version') == SOURCE_STORY_SCHEMA_VERSION:
        for span in source_story_row.get('original_adoption_spans', []):
            if not isinstance(span, dict):
                continue
            event_id = str(span.get('source_event_id', ''))
            start = span.get('transcript_character_start')
            end = span.get('transcript_character_end')
            if event_id and isinstance(start, int) and (not isinstance(start, bool)) and isinstance(end, int) and (not isinstance(end, bool)):
                original_spans_by_event.setdefault(event_id, set()).add((start, end))
    if isinstance(override, dict):
        override_mode = override.get('mode')
        if override_mode not in {SOURCE_VOICE_OVERRIDE_MODE, NORMAL_RESTATEMENT_POLICY_MODE}:
            raise StoryModelError('REDACTED_5725')
        if override_mode == SOURCE_VOICE_OVERRIDE_MODE:
            _required_text(override.get('user_quote'), 'source_voice_override.user_quote')
            _required_text(override.get('source'), 'source_voice_override.source')
        elif override.get('policy_ref') != 'adaptive_three_route.normal_editing_operations':
            raise StoryModelError('REDACTED_5726')
        rows = override.get('source_event_ids')
        if not isinstance(rows, list) or not rows:
            raise StoryModelError('REDACTED_5727')
        override_event_ids = {_required_text(item, 'REDACTED_5728') for item in rows}
        if len(override_event_ids) != len(rows):
            raise StoryModelError('REDACTED_5729')
    for index, beat in enumerate(beats):
        if not isinstance(beat, dict):
            raise StoryModelError(f'REDACTED_5730{index}REDACTED_4426')
        beat_id = _required_text(beat.get('delivery_event_id'), f'REDACTED_5730{index}REDACTED_4463')
        if beat_id in beat_by_id:
            raise StoryModelError(f'REDACTED_5731{beat_id}')
        beat_by_id[beat_id] = beat
        origin = str(beat.get('origin', '')).strip()
        if origin not in DELIVERY_ORIGINS:
            raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5733')
        evidence_refs = beat.get('evidence_refs')
        if not isinstance(evidence_refs, list) or not evidence_refs:
            raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5734')
        if origin == 'original':
            source_event_id = _required_text(beat.get('source_event_id'), f'REDACTED_5732{beat_id}REDACTED_5712')
            source_event = source_events.get(source_event_id)
            if source_event is None:
                raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5735')
            source_statement = str(source_event.get('statement', ''))
            adoption_span = beat.get('original_adoption_span')
            if adoption_span is None:
                if beat.get('statement') != source_statement:
                    raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5736')
            else:
                if not isinstance(adoption_span, dict):
                    raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5737')
                start = _required_int(adoption_span.get('transcript_character_start'), f'REDACTED_5732{beat_id}REDACTED_5738')
                end = _required_int(adoption_span.get('transcript_character_end'), f'REDACTED_5732{beat_id}REDACTED_5739', minimum=1)
                if end <= start or end > len(source_statement):
                    raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5740')
                if (start, end) not in original_spans_by_event.get(source_event_id, set()):
                    raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5741')
                adopted_source_text = source_statement[start:end]
                if beat.get('statement') != adopted_source_text and beat.get('statement') != adopted_source_text.rstrip():
                    raise StoryModelError(f"REDACTED_5732{beat_id}REDACTED_5742{start}:{end}REDACTED_5743{beat.get('statement')!r}REDACTED_5744{source_statement[start:end]!r}")
            material_ref = f"REDACTED_2230{source_event.get('material_candidate_id')}"
            if material_ref not in {str(ref) for ref in evidence_refs}:
                raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5745')
            used_source_event_ids.append(source_event_id)
            used_original_event_ids.append(source_event_id)
        elif origin == 'transcript_tts':
            if not isinstance(override, dict):
                raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5746')
            source_event_id = _required_text(beat.get('source_event_id'), f'REDACTED_5732{beat_id}REDACTED_5712')
            source_event = context_events.get(source_event_id)
            if source_event is None or source_event_id not in override_event_ids:
                raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5747')
            if beat.get('statement') != source_event.get('statement'):
                raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5748')
            material_ref = f"REDACTED_2230{source_event.get('material_candidate_id')}"
            if material_ref not in {str(ref) for ref in evidence_refs}:
                raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5749')
            if any((str(ref).startswith('REDACTED_3493') for ref in evidence_refs)):
                raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5750')
            used_source_event_ids.append(source_event_id)
        elif origin == 'tts_bridge':
            if 'source_event_id' in beat:
                raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5751')
            supports = beat.get('supports_source_event_ids', [])
            if not isinstance(supports, list) or any((not isinstance(value, str) or value not in context_events for value in supports)):
                raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5752')
            allowed_material_refs = {f"REDACTED_2230{event.get('material_candidate_id')}" for event in context_events.values()}
            if 'context_source_event_ids' in beat:
                context_binding = beat['context_source_event_ids']
                if not isinstance(context_binding, list) or len(context_binding) != len(context_events) or set(context_binding) != set(context_events) or supports:
                    raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5753')
                allowed_material_refs.add('REDACTED_5754')
            invalid_refs = [str(ref) for ref in evidence_refs if str(ref) not in allowed_material_refs and str(ref) != 'REDACTED_2235']
            if invalid_refs:
                raise StoryModelError(f'REDACTED_5732{beat_id}REDACTED_5755{invalid_refs}')
    original_beat_ids = [str(beat.get('delivery_event_id', '')) for beat in beats if isinstance(beat, dict) and beat.get('origin') == 'original']
    tts_beat_ids = [str(beat.get('delivery_event_id', '')) for beat in beats if isinstance(beat, dict) and beat.get('origin') in {'tts_bridge', 'transcript_tts'}]
    if voice_route == 'original_only' and (not original_beat_ids or tts_beat_ids):
        raise StoryModelError('REDACTED_5756')
    if voice_route == 'mixed_original_tts' and (not original_beat_ids or not tts_beat_ids):
        raise StoryModelError('REDACTED_5757')
    if voice_route == 'tts_only' and (original_beat_ids or not tts_beat_ids):
        raise StoryModelError('REDACTED_5758')
    if not used_source_event_ids and voice_route != 'tts_only':
        raise StoryModelError('REDACTED_5759')
    transcript_tts_ids = {str(beat.get('source_event_id', '')).strip() for beat in beats if isinstance(beat, dict) and beat.get('origin') == 'transcript_tts'}
    if override_event_ids != transcript_tts_ids:
        raise StoryModelError('REDACTED_5760')
    if selected_story_id and voice_route != 'tts_only' and (set(used_original_event_ids) != set(source_events)):
        raise StoryModelError('REDACTED_5761')
    if delivery_story.get('conversion_mode') == 'one_take_quick':
        if len(beats) != 1 or beats[0].get('origin') != 'original':
            raise StoryModelError('REDACTED_5762')
    if not reference_sequence:
        raise StoryModelError('REDACTED_5763')
    return delivery_story

def validate_reference_harness(delivery_story: dict[str, Any], reference_sequence: list[dict[str, Any]]) -> dict[str, Any]:
    harness = delivery_story.get('reference_harness')
    if not reference_sequence or any((not str(row.get('source_line', '')).strip() for row in reference_sequence)):
        raise StoryModelError('REDACTED_5764')
    if delivery_story.get('preserve_prepared_take_continuity') is True:
        authorization = delivery_story.get('continuity_authorization', {})
        if delivery_story.get('voice_route') != 'original_only' or not isinstance(authorization, dict) or (not str(authorization.get('user_quote', '')).strip()) or (not str(authorization.get('source', '')).strip()):
            raise StoryModelError('REDACTED_5765')
    return harness if isinstance(harness, dict) else {}

def compile_delivery_event_spine(delivery_story: dict[str, Any], source_story: dict[str, Any]) -> list[dict[str, Any]]:
    source_events = {str(item.get('source_event_id', '')): item for item in source_story.get('events', []) if isinstance(item, dict)}
    if source_story.get('schema_version') == SOURCE_STORY_SCHEMA_VERSION:
        selected_story_id = str(delivery_story.get('source_story_id', '')).strip()
        source_story_row = next((row for row in source_story.get('stories', []) if isinstance(row, dict) and row.get('story_id') == selected_story_id), {})
        selected_event_ids = {str(value) for value in source_story_row.get('context_turn_ids', [])}
        source_events = {event_id: event for event_id, event in source_events.items() if event_id in selected_event_ids}
    result: list[dict[str, Any]] = []
    for beat in delivery_story.get('beats', []):
        origin = str(beat.get('origin', '')).strip()
        event_id = str(beat.get('delivery_event_id', '')).strip()
        event = {'event_id': event_id, 'event_type': 'speech_action' if origin == 'original' else 'information', 'evidence_mode': 'original_event' if origin == 'original' else 'verified_fact', 'statement': beat.get('statement'), 'evidence_refs': list(beat.get('evidence_refs', [])), 'delivery_origin': origin, **({'original_adoption_span': copy.deepcopy(beat['original_adoption_span'])} if origin == 'original' and isinstance(beat.get('original_adoption_span'), dict) else {})}
        if origin in {'original', 'transcript_tts'}:
            source = source_events.get(str(beat.get('source_event_id', '')), {})
            if source.get('event_type') != 'speech_action':
                raise StoryModelError(f'REDACTED_5766{event_id}REDACTED_5767')
            event.update({'candidate_id': source.get('material_candidate_id'), 'source_id': source.get('source_id'), 'source_start_us': source.get('source_start_us'), 'source_end_us': source.get('source_end_us'), 'speaker_line_id': source.get('speaker_line_id'), 'speaker_gender': source.get('speaker_gender'), 'speech_role': source.get('speech_role')})
        result.append(event)
    return result

def apply_delivery_story_projection(story: dict[str, Any], source_story: dict[str, Any], reference_sequence: list[dict[str, Any]]) -> dict[str, Any]:
    delivery_story = story.get('delivery_story')
    if not isinstance(delivery_story, dict):
        raise StoryModelError('REDACTED_2197')
    writing_context = story.setdefault('writing_context', {})
    if not isinstance(writing_context, dict):
        raise StoryModelError('REDACTED_5768')
    writing_context['event_spine'] = compile_delivery_event_spine(delivery_story, source_story)
    writing_context['reference_story_model'] = compile_reference_story_model(delivery_story, reference_sequence)
    return story

def compile_reference_story_model(delivery_story: dict[str, Any], reference_sequence: list[dict[str, Any]]) -> dict[str, Any]:
    return {'source': {'kind': 'zigou', **({'binding': 'provided_context'} if delivery_story.get('reference_binding') == 'provided_context' else {}), 'sample_id': str(delivery_story['reference_sample_id']), 'sample_ids': [str(value) for value in delivery_story.get('reference_sample_ids', [delivery_story['reference_sample_id']])]}, 'full_sequence': [{'source_position': int(item['source_position']), 'source_line': str(item['source_line']), **({'sample_id': str(item['sample_id'])} if 'sample_id' in item else {})} for item in reference_sequence if isinstance(item, dict)]}

def validate_delivery_story_projection(story: dict[str, Any], source_story: dict[str, Any], reference_sequence: list[dict[str, Any]]) -> dict[str, Any]:
    delivery_story = story.get('delivery_story')
    if not isinstance(delivery_story, dict):
        raise StoryModelError('REDACTED_2197')
    validate_delivery_story(delivery_story, source_story, reference_sequence)
    actual = story.get('writing_context', {}).get('event_spine')
    expected = compile_delivery_event_spine(delivery_story, source_story)
    if actual != expected:
        raise StoryModelError('REDACTED_5769')
    expected_reference = compile_reference_story_model(delivery_story, reference_sequence)
    actual_reference = copy.deepcopy(story.get('writing_context', {}).get('reference_story_model'))
    if isinstance(actual_reference, dict):
        for row in actual_reference.get('full_sequence', []):
            if isinstance(row, dict):
                row.pop('function_id', None)
    if actual_reference != expected_reference:
        raise StoryModelError('REDACTED_5770')
    return story
