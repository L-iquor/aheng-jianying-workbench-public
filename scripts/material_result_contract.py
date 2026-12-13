from __future__ import annotations
'REDACTED_9926'
import copy
import hashlib
from pathlib import Path
from typing import Any
from PIL import Image
try:
    from scripts.visual_framing import food_framing_schema, display_source_dimensions
    from scripts.reference_color import lighting_schema
except ImportError:
    from visual_framing import food_framing_schema, display_source_dimensions
    from reference_color import lighting_schema
try:
    from scripts.aheng_speech_events import bind_saved_segment_semantics, resolve_segment_text
except ImportError:
    from aheng_speech_events import bind_saved_segment_semantics, resolve_segment_text

def candidate_face_visibility(candidate: dict[str, Any]) -> str:
    if candidate.get('content_focus') == 'person_or_face' or 'speaker_base' in candidate.get('allowed_roles', []):
        return 'visible'
    value = candidate.get('face_visibility', 'unknown')
    return value if value in {'visible', 'not_visible_in_observation'} else 'unknown'

def reference_image_visual_candidates(materials: dict[str, Any]) -> list[dict[str, Any]]:
    rows = materials.get('material_authoring_inputs', {}).get('material_image_plan', {}).get('reference_images', [])
    result: list[dict[str, Any]] = []
    for index, raw in enumerate(rows, start=1):
        if not isinstance(raw, dict):
            continue
        relative = str(raw.get('relative_path', '')).strip().replace('\\', '/')
        path = Path(str(raw.get('path', ''))).expanduser()
        if not relative or path.suffix.casefold() not in {'REDACTED_2633', 'REDACTED_3523', 'REDACTED_1010', 'REDACTED_3524'}:
            continue
        try:
            with Image.open(path) as opened:
                width, height = opened.size
        except (OSError, ValueError):
            continue
        reference_id = str(raw.get('reference_id', f'REDACTED_3581{index:03d}'))
        digest = hashlib.sha256(relative.casefold().encode('utf-8')).hexdigest()[:8]
        candidate_id = 'REDACTED_9927' + digest
        support_id = 'REDACTED_9928' + digest
        result.append({'candidate_id': candidate_id, 'shot_family_id': 'REDACTED_9929' + reference_id, 'material_interval_id': 'REDACTED_9929' + reference_id, 'source_id': relative, 'source_start_us': 0, 'source_end_us': 60000000, 'usability': 'primary', 'content_focus': 'other', 'allowed_roles': ['proof'], 'face_visibility': 'unknown', 'observed_subjects': ['REDACTED_9930'], 'visual_statement': 'REDACTED_9931', 'proof_tags': ['REDACTED_9932'], 'source_dimensions': {'width': int(width), 'height': int(height)}, 'reference_image': {'reference_id': reference_id, 'relative_path': relative, 'bytes': raw.get('bytes'), 'modified_ns': raw.get('modified_ns')}, 'evidence_support': [{'support_id': support_id, 'level': 'direct', 'source_start_us': 0, 'source_end_us': 60000000, 'visible_evidence': 'REDACTED_9933', 'evidence_refs': [reference_id]}]})
    return result

def observed_visual_candidates(materials: dict[str, Any]) -> list[dict[str, Any]]:
    sources = {_source_id(row).casefold(): row for row in materials.get('materials', []) if isinstance(row, dict)}
    intervals = materials.get('material_observation_objects', {}).get('visual_interval_observations', {})
    index_path = Path(materials.get('material_authoring_inputs', {}).get('index', {}).get('path', ''))
    package_root = index_path.parent.parent.parent if index_path.name == 'material_index.json' and index_path.parent.name == 'REDACTED_1954' and (index_path.parent.parent.name == 'REDACTED_1301') else None
    result = []
    for raw in materials.get('visual_candidates', []):
        if not isinstance(raw, dict) or raw.get('usability') == 'reject':
            continue
        source = sources.get(str(raw.get('source_id', '')).replace('\\', '/').casefold(), {})
        review = source.get('contextual_take_review') or {}
        if source.get('visual_disposition') == 'discard_zero_audio_zero_visual' or source.get('visual_eligibility_policy') == 'discard_entire_explicitly_aborted_take' or review.get('visual_disposition') == 'unusable':
            continue
        candidate = copy.deepcopy(raw)
        observation = intervals.get(str(raw.get('material_interval_id', '')), {})
        if 'food_framing' in observation:
            candidate['food_framing'] = copy.deepcopy(observation['food_framing'])
        if 'lighting' in observation:
            candidate['lighting'] = copy.deepcopy(observation['lighting'])
        if not candidate.get('source_dimensions') and source.get('width') and source.get('height'):
            candidate['source_dimensions'] = {'width': source['width'], 'height': source['height']}
        if package_root is not None:
            candidate['source_dimensions'] = display_source_dimensions(package_root / str(candidate.get('source_id', '')), candidate.get('source_dimensions'))
        for field, observed in (('subjects', 'observed_subjects'), ('actions', 'observed_actions'), ('scenes', 'observed_scenes')):
            if field in observation:
                candidate[observed] = [str(value) for value in observation[field] if value]
        if observation.get('semantic_group'):
            candidate['semantic_group'] = observation['semantic_group']
        root = str(source.get('writing_replaced_by') or candidate.get('source_id', ''))
        candidate['visual_repetition_source'] = root.replace('\\', '/').casefold()
        result.append(candidate)
    return result

def _source_id(value: Any) -> str:
    if not isinstance(value, dict):
        return ''
    return str(value.get('file') or value.get('relative_path') or value.get('source_id') or '').replace('\\', '/')

def _index_by_source(index_data: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(index_data, dict):
        return {}
    return {_source_id(row).casefold(): row for row in index_data.get('materials', []) if isinstance(row, dict) and _source_id(row)}

def _human_event_text(claims_by_segment: dict[str, list[dict[str, Any]]], segment_id: str) -> str:
    texts: list[str] = []
    for claim in claims_by_segment.get(segment_id, []):
        review = claim.get('audio_edit_review')
        if not isinstance(review, dict) or review.get('review_method') != 'user_listening_correction':
            continue
        retained = review.get('retained_ranges')
        if not isinstance(retained, list) or len(retained) != 1:
            continue
        text = str(retained[0].get('spoken_text', '')).strip()
        if text:
            texts.append(text)
    return texts[0] if len(set(texts)) == 1 else ''

def _speech_event_projection(source_id: str, review: dict[str, Any], segment: dict[str, Any], index_item: dict[str, Any] | None, claims_by_segment: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    segment_id = str(segment.get('speech_segment_id', '')).strip()
    projected = copy.deepcopy(segment)
    if isinstance(index_item, dict):
        projected = bind_saved_segment_semantics(index_item, projected)
        resolved = resolve_segment_text(projected, review=review, explicit_review_text=_human_event_text(claims_by_segment, segment_id))
        current_text = str(resolved.get('current_text', '')).strip()
        authority = str(resolved.get('authority', ''))
        binding = copy.deepcopy(resolved.get('semantic_binding', {}))
        availability = str(resolved.get('semantic_availability', ''))
        text_version = str(resolved.get('text_version', ''))
    else:
        current_text = str(projected.get('human_corrected_text') or projected.get('heard_text') or projected.get('semantic_primary_text') or '').strip()
        authority = 'REDACTED_9934' if projected.get('human_corrected_text') or projected.get('heard_text') else 'REDACTED_9935' if current_text else 'unresolved'
        binding = copy.deepcopy(projected.get('semantic_binding', {}))
        if not isinstance(binding, dict):
            binding = {}
        availability = 'REDACTED_9936' if current_text and isinstance(projected.get('locator_range'), dict) else 'semantic_with_source_level_position' if current_text else 'no_event_semantics'
        try:
            from scripts.aheng_speech_events import text_version as make_text_version
        except ImportError:
            from aheng_speech_events import text_version as make_text_version
        text_version = make_text_version(current_text)
    return {'source_event_id': f'REDACTED_1953{source_id}::{segment_id}', 'speech_segment_id': segment_id, 'locator_index': projected.get('locator_index'), 'current_text': current_text, 'text_version': text_version, 'text_authority': authority, 'semantic_availability': availability, 'source_range': {'source_start_us': int(projected.get('source_start_us', -1)), 'source_end_us': int(projected.get('source_end_us', -1))}, 'semantic_binding': binding, 'speech_role': projected.get('speech_role'), 'speaker_line_id': projected.get('speaker_line_id'), 'speaker_gender': projected.get('speaker_gender', 'unknown'), 'availability': projected.get('availability', 'usable'), 'transcription_corrections': copy.deepcopy(projected.get('transcription_corrections', [])), **({'transcription_questions': copy.deepcopy(projected['transcription_questions'])} if projected.get('transcription_questions') else {}), 'speech_role_corrections': copy.deepcopy(projected.get('speech_role_corrections', []))}

def material_contract_projection(value: Any, *, index_data: dict[str, Any] | None=None) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    materials = [row for row in value.get('materials', []) if isinstance(row, dict)]
    if not materials and isinstance(value.get('material_contract'), dict):
        return {'material_contract': copy.deepcopy(value['material_contract'])}
    claims = [row for row in value.get('story_claims', []) if isinstance(row, dict)]
    claims_by_segment: dict[str, list[dict[str, Any]]] = {}
    for claim in claims:
        segment_id = str(claim.get('speech_segment_id', '')).strip()
        if segment_id:
            claims_by_segment.setdefault(segment_id, []).append(claim)
    indexed = _index_by_source(index_data)
    sources: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    for material in materials:
        source_id = _source_id(material)
        review = material.get('speech_extraction_review', {})
        if not isinstance(review, dict):
            review = {}
        if not source_id:
            segment_ids = {str(row.get('speech_segment_id', '')) for row in review.get('segments', []) if isinstance(row, dict) and str(row.get('speech_segment_id', ''))}
            claim_sources = {str(claim.get('source_id', '')).replace('\\', '/') for claim in claims if str(claim.get('speech_segment_id', '')) in segment_ids and str(claim.get('source_id', '')).strip()}
            if len(claim_sources) == 1:
                source_id = next(iter(claim_sources))
        source_events = [_speech_event_projection(source_id, review, segment, indexed.get(source_id.casefold()), claims_by_segment) for segment in review.get('segments', []) if isinstance(segment, dict)]
        events.extend(source_events)
        source_projection = {'source_id': source_id, 'bytes': material.get('bytes'), 'duration_us': material.get('duration_us'), 'content': material.get('content'), 'has_human_speech': material.get('has_human_speech'), 'has_person_action': material.get('has_person_action'), 'selection_review': copy.deepcopy(material.get('selection_review')), 'speech_cleanup_review': copy.deepcopy(material.get('speech_cleanup_review')), 'speech_event_ids': [row['source_event_id'] for row in source_events]}
        for field in ('generated_visual_approval', 'REDACTED_1786', 'contextual_take_review', 'writing_replaced_by', 'source_audio_disposition', 'visual_eligibility_policy', 'visual_disposition'):
            if material.get(field) is not None:
                source_projection[field] = copy.deepcopy(material[field])
        sources.append(source_projection)
    contract = {'voice_policy': copy.deepcopy(value.get('voice_policy')), 'sources': sources, 'speech_events': events, 'story_claims': copy.deepcopy(claims), 'facts': copy.deepcopy(value.get('facts', {})), 'fact_sources': copy.deepcopy(value.get('fact_sources', [])), 'visual_candidates': copy.deepcopy(value.get('visual_candidates', []))}
    return {'material_contract': contract}
MATERIAL_RESULT_CONTRACT_VERSION = 11
SPEECH_ROLES = ('host_delivery', 'merchant_answer', 'customer_dialogue', 'story_dialogue', 'production_direction', 'ambient_speech', 'failed_take')
SPEAKER_GENDERS = ('male', 'female', 'unknown')
SPEECH_CONTENT_CATEGORIES = ('story_dialogue', 'fact_source', 'production_direction', 'ambient_speech', 'failed_take', 'unknown')
SPEECH_USABILITY = ('usable', 'context_only', 'reject', 'unknown')
VISUAL_USABILITY = ('primary', 'supporting', 'transition', 'reject', 'unknown')
VISUAL_CONTENT_FOCUS = ('food_or_preparation_action', 'person_or_face', 'other', 'unknown')
VISUAL_ROLE_CONTRACT = {'selection': 'REDACTED_9937', 'roles': {'speaker_base': 'REDACTED_9938', 'aroll': 'REDACTED_9939', 'proof': 'REDACTED_9940'}, 'boundary': 'REDACTED_9941'}
VISUAL_ROLES = tuple(VISUAL_ROLE_CONTRACT['roles'])
FACT_GROUPS = ('offer', 'products', 'proofs', 'convenience', 'location', 'audience')

def _nullable(schema: dict[str, Any]) -> dict[str, Any]:
    return {'anyOf': [schema, {'type': 'null'}]}

def _object(properties: dict[str, Any], required: list[str] | None=None) -> dict[str, Any]:
    return {'type': 'object', 'properties': properties, 'required': required if required is not None else list(properties), 'REDACTED_11': False}

def _array(items: dict[str, Any], *, min_items: int=0) -> dict[str, Any]:
    result: dict[str, Any] = {'type': 'array', 'items': items}
    if min_items:
        result['minItems'] = min_items
    return result

def _semantic_schemas() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    text = {'type': 'string', 'minLength': 1}
    nullable_text = _nullable(text)
    string_array = _array(text)
    take = _object({'transcript_character_start': {'type': 'integer', 'minimum': 0}, 'transcript_character_end': {'type': 'integer', 'minimum': 1}, 'body_character_start': _nullable({'type': 'integer', 'minimum': 0}), 'status': {'type': 'string', 'enum': ['successful', 'failed', 'unusable', 'uncertain', 'context']}, 'context_reason': text}, required=['transcript_character_start', 'transcript_character_end', 'body_character_start', 'status'])
    take_review = _nullable(_object({'context_reason': text, 'takes': _array(take, min_items=1), 'visual_disposition': {'type': 'string', 'enum': ['usable', 'unusable', 'uncertain']}, 'visual_reason': text}, required=['takes', 'visual_disposition']))
    take_review['description'] = 'REDACTED_9942'
    source = _object({'content': nullable_text, 'subjects': string_array, 'actions': string_array, 'scenes': string_array, 'has_person_action': _nullable({'type': 'boolean'}), 'selection_summary': nullable_text, 'dialogue_relationships': string_array, 'contextual_take_review': take_review, 'writing_replaced_by': {'anyOf': [text, {'type': 'null'}], 'description': 'REDACTED_9943'}})
    correction = _nullable(_object({'transcript_unit_id': text, 'corrected_text': text, 'reason': text}))
    locator = _object({'content_category': _nullable({'type': 'string', 'enum': list(SPEECH_CONTENT_CATEGORIES)}), 'usability': _nullable({'type': 'string', 'enum': list(SPEECH_USABILITY)}), 'speech_role': _nullable({'type': 'string', 'enum': list(SPEECH_ROLES)}), 'speaker_line_id': nullable_text, 'speaker_gender': {'type': 'string', 'enum': list(SPEAKER_GENDERS)}, 'speaker_visible': _nullable({'type': 'boolean'}), 'gender_determined_from_visible_person': _nullable({'type': 'boolean'}), 'relationship_notes': nullable_text, 'transcript_correction': correction, 'transcription_questions': {**_array(text), 'description': 'REDACTED_9944'}})
    locator['required'].remove('relationship_notes')
    locator['required'].remove('transcription_questions')
    region = _object({'label': text, 'start_us': {'type': 'integer', 'minimum': 0}, 'end_us': {'type': 'integer', 'REDACTED_2476': 0}, 'x': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'y': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'width': {'type': 'number', 'REDACTED_2476': 0, 'maximum': 1}, 'height': {'type': 'number', 'REDACTED_2476': 0, 'maximum': 1}})
    region['required'].remove('start_us')
    region['required'].remove('end_us')
    region['description'] = 'REDACTED_9945'
    privacy_review = _object({'contact_result': _nullable({'type': 'string', 'enum': ['clear', 'mosaic_required']}), 'finding': nullable_text, 'regions': _array(region)})
    region['properties']['frame_id'] = {'type': 'string', 'minLength': 1}
    privacy_review['properties']['frame_ids'] = _array({'type': 'string', 'minLength': 1})
    store_identity = _nullable(_object({'evidence_type': {'type': 'string', 'enum': ['storefront_sign', 'interior_store_sign', 'merchant_name_board']}, 'visible_store_name': {**text, 'description': 'REDACTED_9946'}, 'finding': text, 'coverage_limitations': nullable_text}))
    evidence_support = _object({'interval_id': text, 'level': {'type': 'string', 'enum': ['direct', 'context']}, 'visible_evidence': text, 'evidence_refs': string_array})
    interval = _object({'visible_evidence': nullable_text, 'food_framing': food_framing_schema(), 'lighting': lighting_schema(), 'subjects': string_array, 'actions': string_array, 'scenes': string_array, 'content_focus': {'type': 'string', 'enum': list(VISUAL_CONTENT_FOCUS), 'description': 'REDACTED_9947'}, 'face_visibility': {'type': 'string', 'enum': ['visible', 'not_visible_in_observation', 'unknown'], 'description': 'REDACTED_9948'}, 'usability': {'type': 'string', 'enum': list(VISUAL_USABILITY)}, 'proof_tags': string_array, 'allowed_roles': {**_array({'type': 'string', 'enum': list(VISUAL_ROLES)}), 'description': VISUAL_ROLE_CONTRACT['selection']}, 'limitations': string_array, 'shot_relation': nullable_text, 'privacy_review': privacy_review, 'store_identity': store_identity, 'evidence_support': _array(evidence_support)})
    return (source, locator, interval)

def _keyed_objects(object_ids: list[str] | None, value_schema: dict[str, Any]) -> dict[str, Any]:
    if object_ids is None:
        return {'type': 'object', 'REDACTED_11': value_schema}
    properties = {object_id: copy.deepcopy(value_schema) for object_id in object_ids}
    return {'type': 'object', 'properties': properties, 'required': list(object_ids), 'REDACTED_11': False}

def build_material_result_schema(object_catalog: dict[str, Any] | None=None, *, required_take_review_source_ids: list[str] | None=None, for_model: bool=False) -> dict[str, Any]:
    source_schema, locator_schema, interval_schema = _semantic_schemas()
    if for_model:
        locator_schema['required'].append('transcription_questions')
        region = interval_schema['properties']['privacy_review']['properties']['regions']['items']
        region['required'].extend(['start_us', 'end_us'])
        region['properties'].pop('frame_id', None)
        interval_schema['properties']['privacy_review']['properties'].pop('frame_ids', None)
        review = source_schema['properties']['contextual_take_review']['anyOf'][0]
        for field in ('context_reason', 'visual_reason'):
            review['properties'].pop(field)
        review['properties']['takes']['items']['properties'].pop('context_reason')
        for schema, fields in ((source_schema, ('subjects', 'actions', 'scenes', 'selection_summary', 'dialogue_relationships')), (locator_schema, ('transcript_correction', 'relationship_notes')), (interval_schema, ('evidence_support', 'shot_relation'))):
            for field in fields:
                schema['properties'].pop(field)
                if field in schema['required']:
                    schema['required'].remove(field)
        interval_schema['properties']['privacy_review'] = _nullable(interval_schema['properties']['privacy_review'])
        interval_schema['description'] = 'REDACTED_9949'
        rejected_interval = _object({'visible_evidence': copy.deepcopy(interval_schema['properties']['visible_evidence']), 'usability': {'type': 'string', 'enum': ['reject', 'unknown']}, 'limitations': copy.deepcopy(interval_schema['properties']['limitations'])})
        rejected_interval['description'] = 'REDACTED_9950'
        interval_schema['properties']['usability']['enum'] = [value for value in VISUAL_USABILITY if value not in {'reject', 'unknown'}]
        interval_schema = {'anyOf': [interval_schema, rejected_interval]}
    source_ids = locator_ids = interval_ids = None
    sources_without_transcript: list[str] = []
    if isinstance(object_catalog, dict):
        source_ids = sorted((str(value) for value in object_catalog.get('sources', {})))
        locator_ids = sorted((str(value) for value in object_catalog.get('speech_locators', {})))
        interval_ids = sorted((str(value) for value in object_catalog.get('visual_intervals', {})))
        if for_model:
            source_context = object_catalog.get('source_context', {})
            sources_without_transcript = sorted((source_id for source_id in source_ids if not str(source_context.get(source_id, {}).get('semantic_transcript', {}).get('transcript', '')).strip()))
    text = {'type': 'string', 'minLength': 1}
    facts = _object({group: _array(text) for group in FACT_GROUPS})
    fact_source = _object({'fact_ref': text, 'source_refs': _array(text, min_items=1)})
    blocker = _object({'object_type': {'type': 'string', 'enum': ['source', 'speech_locator', 'visual_interval', 'package']}, 'object_id': text, 'fields': _array(text, min_items=1), 'detail': text, 'required_for_current_task': {'type': 'boolean'}})
    artifact = _object({'source_observations': _keyed_objects(source_ids, {'REDACTED_1573': 'REDACTED_9951'}), 'speech_locator_observations': _keyed_objects(locator_ids, {'REDACTED_1573': 'REDACTED_9952'}), 'visual_interval_observations': _keyed_objects(interval_ids, {'REDACTED_1573': 'REDACTED_9953'}), 'facts': facts, 'fact_sources': _array(fact_source)})
    source_properties = artifact['properties']['source_observations'].get('properties', {})
    required_source = copy.deepcopy(source_schema)
    nullable_review = required_source['properties']['contextual_take_review']
    required_source['properties']['contextual_take_review'] = {**nullable_review['anyOf'][0], 'description': nullable_review['description']}
    source_without_take_review = copy.deepcopy(source_schema)
    source_without_take_review['properties']['contextual_take_review'] = {'type': 'null', 'description': 'REDACTED_9954'}
    for source_id in sources_without_transcript:
        source_properties[source_id] = {'REDACTED_1573': 'REDACTED_9955'}
    for source_id in required_take_review_source_ids or []:
        if source_id not in source_properties:
            raise ValueError(f'REDACTED_9956{source_id}')
        source_properties[source_id] = {'REDACTED_1573': 'REDACTED_9957'}
    return {'REDACTED_2819': 'REDACTED_2820', **({'REDACTED_3577': 'material_observations_model_v2'} if for_model else {}), 'REDACTED_1579': {'REDACTED_9958': source_schema, 'REDACTED_9959': locator_schema, 'REDACTED_3576': interval_schema, **({'REDACTED_9960': source_without_take_review} if sources_without_transcript else {}), **({'REDACTED_9961': required_source} if required_take_review_source_ids else {})}, 'type': 'object', 'properties': {'artifact': artifact, 'blocker': _array(blocker)}, 'required': ['artifact', 'blocker'], 'REDACTED_11': False}

def material_result_from_model(result: dict[str, Any], schema: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(result)
    if schema.get('REDACTED_3577') != 'material_observations_model_v2':
        return result
    defaults = {'source_observations': {'subjects': [], 'actions': [], 'scenes': [], 'selection_summary': None, 'dialogue_relationships': []}, 'speech_locator_observations': {'transcript_correction': None}, 'visual_interval_observations': {'evidence_support': [], 'shot_relation': None}}
    projected = copy.deepcopy(result)
    locator_fields = schema.get('REDACTED_1579', {}).get('REDACTED_9959', {}).get('properties', {})
    if 'relationship_notes' not in locator_fields:
        for row in projected.get('artifact', {}).get('speech_locator_observations', {}).values():
            row.pop('relationship_notes', None)
    for group, fields in defaults.items():
        for row in projected.get('artifact', {}).get(group, {}).values():
            for field in fields:
                row.pop(field, None)
    validate_material_result(projected, schema)
    for row in result.get('artifact', {}).get('speech_locator_observations', {}).values():
        row.pop('relationship_notes', None)
    for group, fields in defaults.items():
        for row in result.get('artifact', {}).get(group, {}).values():
            for field, value in fields.items():
                row.setdefault(field, copy.deepcopy(value))
    for row in result.get('artifact', {}).get('visual_interval_observations', {}).values():
        for field, default in {'subjects': [], 'actions': [], 'scenes': [], 'content_focus': 'unknown', 'face_visibility': 'unknown', 'proof_tags': [], 'allowed_roles': []}.items():
            row.setdefault(field, copy.deepcopy(default))
        if row.get('privacy_review') is None:
            row['privacy_review'] = {'contact_result': None, 'finding': None, 'regions': []}
        row.setdefault('store_identity', None)
        row.setdefault('food_framing', None)
        row.setdefault('lighting', None)
    return result
MATERIAL_RESULT_SCHEMA = build_material_result_schema()

class MaterialResultContractError(ValueError):
    pass

def _matches_type(value: Any, expected: str) -> bool:
    if expected == 'null':
        return value is None
    if expected == 'object':
        return isinstance(value, dict)
    if expected == 'array':
        return isinstance(value, list)
    if expected == 'string':
        return isinstance(value, str)
    if expected == 'boolean':
        return isinstance(value, bool)
    if expected == 'integer':
        return isinstance(value, int) and (not isinstance(value, bool))
    if expected == 'number':
        return isinstance(value, (int, float)) and (not isinstance(value, bool))
    return False

def _validate(value: Any, schema: dict[str, Any], label: str, root_schema: dict[str, Any] | None=None) -> None:
    root = schema if root_schema is None else root_schema
    reference = schema.get('REDACTED_1573')
    if isinstance(reference, str):
        prefix = 'REDACTED_2376'
        name = reference.removeprefix(prefix)
        definitions = root.get('REDACTED_1579', {})
        target = definitions.get(name) if reference.startswith(prefix) else None
        if not isinstance(target, dict):
            raise MaterialResultContractError(f'{label}REDACTED_9962{reference}')
        _validate(value, target, label, root)
        return
    alternatives = schema.get('anyOf')
    if isinstance(alternatives, list):
        failures: list[str] = []
        for alternative in alternatives:
            try:
                _validate(value, alternative, label, root)
                return
            except MaterialResultContractError as exc:
                failures.append(str(exc))
        raise MaterialResultContractError(f"{label}REDACTED_9963{'; '.join(failures)}")
    expected = schema.get('type')
    if isinstance(expected, str) and (not _matches_type(value, expected)):
        raise MaterialResultContractError(f'{label}REDACTED_9964{expected}REDACTED_9965{type(value).__name__}')
    if 'enum' in schema and value not in schema['enum']:
        raise MaterialResultContractError(f"{label}REDACTED_9966{schema['enum']}REDACTED_9967{value!r}")
    if isinstance(value, str) and len(value) < int(schema.get('minLength', 0)):
        raise MaterialResultContractError(f'{label}REDACTED_4418')
    if isinstance(value, (int, float)) and (not isinstance(value, bool)):
        if 'minimum' in schema and value < schema['minimum']:
            raise MaterialResultContractError(f'{label}REDACTED_9968')
        if 'REDACTED_2476' in schema and value <= schema['REDACTED_2476']:
            raise MaterialResultContractError(f'{label}REDACTED_9969')
        if 'maximum' in schema and value > schema['maximum']:
            raise MaterialResultContractError(f'{label}REDACTED_9970')
    if isinstance(value, list):
        if len(value) < int(schema.get('minItems', 0)):
            raise MaterialResultContractError(f'{label}REDACTED_9971')
        if isinstance(schema.get('items'), dict):
            for index, item in enumerate(value):
                _validate(item, schema['items'], f'{label}[{index}]', root)
    if isinstance(value, dict):
        properties = schema.get('properties', {})
        missing = sorted(set(schema.get('required', [])) - set(value))
        if missing:
            raise MaterialResultContractError(f'{label}REDACTED_9972{missing}')
        additional = schema.get('REDACTED_11')
        if additional is False:
            extra = sorted(set(value) - set(properties))
            if extra:
                raise MaterialResultContractError(f'{label}REDACTED_9973{extra}')
        for key, child in properties.items():
            if key in value:
                _validate(value[key], child, f'{label}.{key}', root)
        if isinstance(additional, dict):
            for key in set(value) - set(properties):
                _validate(value[key], additional, f'{label}.{key}', root)

def validate_material_result(value: Any, schema: dict[str, Any] | None=None) -> dict[str, Any]:
    _validate(value, schema or MATERIAL_RESULT_SCHEMA, 'material_result')
    assert isinstance(value, dict)
    return copy.deepcopy(value)
