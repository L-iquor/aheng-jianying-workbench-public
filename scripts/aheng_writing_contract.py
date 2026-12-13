from dataclasses import dataclass
import json
import re
from jsonschema import Draft202012Validator, ValidationError
CATEGORY_SELLING_TASK = 'REDACTED_6692'
STORY_NARRATION_TASK = 'REDACTED_6693'
BATCH_CONTENT_TASK = 'REDACTED_2'
COMPLETE_TAKE_PREFERENCE = 'REDACTED_6694'
ARTICLE_TASK = BATCH_CONTENT_TASK + STORY_NARRATION_TASK + COMPLETE_TAKE_PREFERENCE + 'REDACTED_6695' + CATEGORY_SELLING_TASK
ORIGINAL_ONLY_TASK = BATCH_CONTENT_TASK + COMPLETE_TAKE_PREFERENCE + 'REDACTED_6696'
TTS_TASK = BATCH_CONTENT_TASK + 'REDACTED_6697' + CATEGORY_SELLING_TASK + 'REDACTED_6698'
REFERENCE_DIRECT_TASK = BATCH_CONTENT_TASK + CATEGORY_SELLING_TASK + 'REDACTED_6699' + 'REDACTED_6700'
TTS_DIALOGUE_TASK = BATCH_CONTENT_TASK + 'REDACTED_6701' + CATEGORY_SELLING_TASK + 'REDACTED_6702'
REVISION_EDIT_TASK = 'REDACTED_6703'
REVISION_TASK = STORY_NARRATION_TASK + CATEGORY_SELLING_TASK + REVISION_EDIT_TASK
TASKS = {'article_v1': ARTICLE_TASK, 'original_article_v1': ORIGINAL_ONLY_TASK, 'tts_article_v2': TTS_TASK, 'reference_direct_article_v1': REFERENCE_DIRECT_TASK, 'tts_dialogue_v1': TTS_DIALOGUE_TASK, 'revision_v1': REVISION_TASK, 'tts_revision_v2': CATEGORY_SELLING_TASK + REVISION_EDIT_TASK + 'REDACTED_6704'}

def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))

def _schema_literal_originals(payload):
    originals = payload.get('REDACTED_2302')
    if not isinstance(originals, dict):
        return None
    optional = set(payload.get('REDACTED_6705') or ())
    return {slot: text for slot, text in originals.items() if slot not in optional}

def reference_article_schema(references):
    properties = {}
    for slot, text in references.items():
        sentences = [part.strip() for part in re.findall('REDACTED_6706', text) if part.strip()]
        parts = {}
        for index, sentence in enumerate(sentences, 1):
            ending = re.search('REDACTED_6707', sentence)
            suffix = re.escape(ending.group(0)) if ending else 'REDACTED_6708'
            parts[f'{index:02d} {sentence}'] = {'type': 'string', 'pattern': 'REDACTED_6709' + suffix + '$'}
        properties[slot] = {'type': 'object', 'REDACTED_11': False, 'properties': parts, 'required': list(parts)}
    return {'type': 'object', 'REDACTED_11': False, 'properties': properties, 'required': list(references)}

def project_reference_articles(value, schema):
    rules = schema.get('properties', {})
    if not rules or any((rule.get('type') != 'object' for rule in rules.values())):
        return value
    try:
        Draft202012Validator(schema).validate(value)
    except ValidationError as exc:
        raise ValueError('REDACTED_6710') from exc
    return {slot: ''.join((value[slot][key] for key in rule['required'])) for slot, rule in rules.items()}

def article_schema(slots, word_budgets=None, *, enforce_spoken_minimum=False, tight_spoken_target=False, literal_originals=None):
    budgets = word_budgets or {}
    properties = {}
    for slot in slots:
        rule = {'type': 'string', 'minLength': 1}
        budget = int(budgets.get(slot, 0) or 0)
        if enforce_spoken_minimum and budget >= 100:
            rule['minLength'] = max(1, budget * 24 // 25)
            rule['maxLength'] = budget * 2
        properties[slot] = rule
    return {'type': 'object', 'REDACTED_11': False, 'properties': properties, 'required': list(slots)}

def revision_schema(slots):
    edit = {'type': 'object', 'REDACTED_11': False, 'properties': {'before': {'type': 'string', 'minLength': 1}, 'after': {'type': 'string'}}, 'required': ['before', 'after']}
    return {'type': 'object', 'REDACTED_11': False, 'properties': {'slots': {'type': 'object', 'REDACTED_11': False, 'properties': {slot: {'type': 'array', 'items': edit} for slot in slots}, 'required': list(slots)}}, 'required': ['slots']}

def _matches_program_article_schema(mode, payload, output_schema, slots, word_budgets):
    schema_properties = output_schema.get('properties', {})
    if mode == 'reference_direct_article_v1' and all((rule.get('type') == 'object' for rule in schema_properties.values())):
        return output_schema == reference_article_schema(payload['REDACTED_899'])
    literal_originals = _schema_literal_originals(payload)
    requested_ranges = payload.get('REDACTED_6711')
    minimum_options = (True,) if requested_ranges is not None else (False, True)
    return any((output_schema == article_schema(slots, word_budgets, enforce_spoken_minimum=enforce_minimum, tight_spoken_target=False, literal_originals=literal_originals) for enforce_minimum in minimum_options))

def validate_payload(mode, payload, output_schema):
    if mode not in TASKS:
        raise ValueError('REDACTED_6712')
    if not isinstance(output_schema, dict):
        raise ValueError('REDACTED_6713')
    text = {'type': 'string'}
    texts = {'type': 'array', 'items': text}
    facts = {'type': 'array', 'items': {'type': 'object', 'REDACTED_11': False, 'properties': {key: text for key in ('REDACTED_6660', 'REDACTED_6661', 'REDACTED_6662')}, 'required': ['REDACTED_6660', 'REDACTED_6661', 'REDACTED_6662']}}
    budgets = {'type': 'object', 'REDACTED_11': {'type': 'integer', 'minimum': 0}}
    strict_ranges = {'type': 'object', 'REDACTED_11': {'type': 'object', 'REDACTED_11': False, 'properties': {'REDACTED_6714': {'type': 'integer', 'minimum': 1}, 'REDACTED_6715': {'type': 'integer', 'minimum': 1}}, 'required': ['REDACTED_6714', 'REDACTED_6715']}}
    research = {'type': 'array', 'items': {'type': 'object', 'REDACTED_11': False, 'properties': {'REDACTED_6716': text, 'REDACTED_6717': texts, 'REDACTED_6718': text, 'REDACTED_6719': text}, 'required': ['REDACTED_6716', 'REDACTED_6717', 'REDACTED_6718', 'REDACTED_6719']}}
    revision = mode in {'revision_v1', 'tts_revision_v2'}
    if revision:
        source_key = 'REDACTED_9' if mode == 'tts_revision_v2' else 'REDACTED_6720'
        properties = {'REDACTED_899': {'type': 'object', 'REDACTED_6723': 1, 'REDACTED_11': text}, 'REDACTED_8': text, 'REDACTED_6721': budgets, 'REDACTED_6722': {'type': 'object', 'REDACTED_6723': 1, 'REDACTED_11': {'anyOf': [text, texts]}}, source_key: facts if mode == 'tts_revision_v2' else text}
        required = list(properties)
        properties['REDACTED_6724'] = texts
        properties['REDACTED_6668'] = research
    else:
        source_key = 'dialogue_events' if mode == 'article_v1' else 'REDACTED_2302' if mode == 'original_article_v1' else 'store_facts'
        properties = {'REDACTED_899': {'type': 'object', 'REDACTED_6723': 1, 'REDACTED_11': text}, 'current_requirement': text, 'REDACTED_6725': text, 'REDACTED_6726': text, 'REDACTED_6670': budgets, 'REDACTED_6711': strict_ranges, source_key: text if mode == 'article_v1' else {'type': 'object', 'REDACTED_6723': 1, 'REDACTED_11': text} if mode == 'original_article_v1' else facts}
        required = ['REDACTED_899', 'current_requirement', source_key]
        properties['REDACTED_6727'] = {'type': 'object', 'REDACTED_11': text}
        if mode in {'article_v1', 'original_article_v1'}:
            properties['REDACTED_2302'] = {'type': 'object', 'REDACTED_6723': 1, 'REDACTED_11': text}
            properties['REDACTED_2307'] = {'type': 'object', 'REDACTED_11': texts}
            properties['REDACTED_6728'] = {'type': 'object', 'REDACTED_11': texts}
            properties['REDACTED_6705'] = texts
            properties['REDACTED_6724'] = texts
            properties['REDACTED_6668'] = research
        elif mode in {'tts_article_v2', 'tts_dialogue_v1', 'reference_direct_article_v1'}:
            properties['REDACTED_6729'] = texts
            properties['REDACTED_6668'] = research
        properties['REDACTED_6730'] = texts
    try:
        Draft202012Validator({'type': 'object', 'REDACTED_11': False, 'properties': properties, 'required': required}).validate(payload)
    except ValidationError as exc:
        raise ValueError('REDACTED_6731') from exc
    if revision:
        slots = list(payload['REDACTED_6722'])
        word_budgets = payload['REDACTED_6721']
        expected = revision_schema(slots)
    else:
        slots = output_schema.get('required', [])
        word_budgets = payload.get('REDACTED_6670', {})
        if not isinstance(slots, list) or not slots or any((not isinstance(slot, str) or not slot for slot in slots)) or (len(set(slots)) != len(slots)):
            raise ValueError('REDACTED_6732')
        schema_properties = output_schema.get('properties', {})
        requested_ranges = payload.get('REDACTED_6711')
        schema_enforces_minimum = bool(requested_ranges is not None or (isinstance(schema_properties, dict) and any((isinstance(rule, dict) and int(rule.get('minLength', 1) or 1) > 1 for rule in schema_properties.values()))))
        schema_tight_target = bool(schema_enforces_minimum and any((isinstance(rule, dict) and int(rule.get('maxLength', 0) or 0) < int(word_budgets.get(slot, 0) or 0) * 2 for slot, rule in schema_properties.items() if slot in word_budgets)))
        expected = reference_article_schema(payload['REDACTED_899']) if mode == 'reference_direct_article_v1' and all((rule.get('type') == 'object' for rule in schema_properties.values())) else article_schema(slots, word_budgets, enforce_spoken_minimum=schema_enforces_minimum, tight_spoken_target=schema_tight_target, literal_originals=_schema_literal_originals(payload))
        if requested_ranges is not None:
            expected_ranges = {slot: {'REDACTED_6714': max(1, int(word_budgets[slot]) * 24 // 25), 'REDACTED_6715': max(1, int(word_budgets[slot]) * 21 // 20)} for slot in slots}
            if requested_ranges != expected_ranges:
                raise ValueError('REDACTED_6733')
    if set(payload['REDACTED_899']) != set(slots):
        raise ValueError('REDACTED_6734')
    if set(word_budgets) - set(slots) or (output_schema != expected and (not _matches_program_article_schema(mode, payload, output_schema, slots, word_budgets))):
        raise ValueError('REDACTED_6735')

@dataclass(frozen=True)
class WritingBoundary:
    mode: str
    payload_json: str
    schema_json: str
    facts_ready: bool = True

    def __post_init__(self):
        validate_payload(self.mode, json.loads(self.payload_json), json.loads(self.schema_json))

    @property
    def prompt(self):
        return TASKS[self.mode] + '\n' + self.payload_json

    @property
    def schema(self):
        return json.loads(self.schema_json)

    def validate(self, prompt, schema, *, images=(), web_search=False):
        if not self.facts_ready:
            raise ValueError('REDACTED_6736')
        if prompt != self.prompt or schema != self.schema or images or web_search:
            raise ValueError('REDACTED_6737')

    def validate_response(self, response):
        if self.mode == 'reference_direct_article_v1':
            response = project_reference_articles(response, self.schema)
        try:
            Draft202012Validator(self.schema).validate(response)
        except ValidationError as exc:
            raise ValueError('REDACTED_6738') from exc
        ranges = json.loads(self.payload_json).get('REDACTED_6711')
        if ranges is None:
            return
        if not isinstance(response, dict) or set(response) != set(ranges):
            raise ValueError('REDACTED_6739')
        for slot, limits in ranges.items():
            text = response.get(slot)
            if not isinstance(text, str):
                raise ValueError(f'{slot}REDACTED_6740')
            length = len(text)
            minimum = int(limits['REDACTED_6714'])
            maximum = int(limits['REDACTED_6715'])
            complete_sentence_overflow = 3
            if not minimum <= length <= maximum + complete_sentence_overflow:
                raise ValueError(f'{slot}REDACTED_6741{length}REDACTED_6742{minimum}REDACTED_2134{maximum}REDACTED_6743')
            if not re.search('REDACTED_6744', text.strip()):
                raise ValueError(f'{slot}REDACTED_6745')

class WritingRequest(dict):

    def __init__(self, values, boundary):
        super().__init__(values)
        self.writing_boundary = boundary

def article_boundary(creative_input, dialogue_text, slots, word_budgets, *, voice_route, original_dialogue_by_slot=None, required_original_quotes=None, preferred_complete_originals=None, optional_original_slots=(), store_facts=None, needs_facts=False, store_name='', store_identity_required=False, user_fact_quotes=(), editorial_domain='', dish_research=(), promotional_hooks=(), enforce_spoken_minimum=False, tight_spoken_target=False, retained_scripts=None):
    samples = creative_input['zigou_samples']
    if not samples:
        raise ValueError('REDACTED_6746')
    payload = {'REDACTED_899': {slot: samples[index % len(samples)]['full_text'] for index, slot in enumerate(slots)}, 'current_requirement': creative_input['current_requirement']['text']}
    if not isinstance(store_name, str):
        raise ValueError('REDACTED_6747')
    if store_name.strip():
        payload['REDACTED_6725'] = store_name.strip()
        if store_identity_required:
            payload['REDACTED_6726'] = f'REDACTED_6748{store_name.strip()}REDACTED_6749'
    if user_fact_quotes and voice_route != 'tts_only':
        payload['REDACTED_6724'] = list(user_fact_quotes)
    if voice_route == 'tts_only':
        payload['store_facts'] = [] if store_facts is None else store_facts
        if user_fact_quotes:
            payload['REDACTED_6729'] = list(user_fact_quotes)
    elif voice_route == 'original_only':
        original_by_slot = original_dialogue_by_slot or {}
        if set(original_by_slot) != set(slots) or any((not str(original_by_slot.get(slot, '')).strip() for slot in slots)):
            raise ValueError('REDACTED_6750')
        payload['REDACTED_2302'] = {slot: str(original_by_slot[slot]) for slot in slots}
    else:
        payload['dialogue_events'] = dialogue_text
        original_by_slot = {slot: str(text) for slot, text in (original_dialogue_by_slot or {}).items() if slot in slots and str(text).strip()}
        if original_by_slot:
            payload['REDACTED_2302'] = original_by_slot
    if dish_research:
        payload['REDACTED_6668'] = list(dish_research)
    if promotional_hooks and editorial_domain == 'eyewear':
        payload['REDACTED_6730'] = list(promotional_hooks)
    if required_original_quotes:
        if voice_route == 'tts_only':
            raise ValueError('REDACTED_6751')
        payload['REDACTED_2307'] = {slot: list(required_original_quotes[slot]) for slot in slots if required_original_quotes.get(slot)}
    if preferred_complete_originals and voice_route != 'tts_only':
        payload['REDACTED_6728'] = {slot: list(preferred_complete_originals[slot]) for slot in slots if preferred_complete_originals.get(slot)}
    if optional_original_slots and voice_route not in {'tts_only', 'original_only'}:
        payload['REDACTED_6705'] = [slot for slot in slots if slot in optional_original_slots]
    if retained_scripts:
        payload['REDACTED_6727'] = dict(retained_scripts)
    if word_budgets:
        payload['REDACTED_6670'] = word_budgets
        if tight_spoken_target:
            payload['REDACTED_6711'] = {slot: {'REDACTED_6714': max(1, int(word_budgets[slot]) * 24 // 25), 'REDACTED_6715': max(1, int(word_budgets[slot]) * 21 // 20)} for slot in slots}
    requirement_text = str(creative_input['current_requirement']['text'])
    two_voice_dialogue = bool(re.search('REDACTED_1457', requirement_text))
    mode = 'tts_dialogue_v1' if voice_route == 'tts_only' and two_voice_dialogue else 'reference_direct_article_v1' if voice_route == 'tts_only' else 'original_article_v1' if voice_route == 'original_only' else 'article_v1'
    if mode == 'reference_direct_article_v1' and (not tight_spoken_target) and all((str(sample.get('sample_id', '')).startswith('user_reference_') for sample in samples)):
        payload.pop('REDACTED_6670', None)
    return WritingBoundary(mode, _json(payload), _json(article_schema(slots, payload.get('REDACTED_6670', {}), enforce_spoken_minimum=enforce_spoken_minimum, tight_spoken_target=False, literal_originals=_schema_literal_originals(payload))), not needs_facts or store_facts is not None)

def revision_boundary(references, dialogue_text, scripts, requirement, word_budgets, *, tts_only=False, store_facts=None, needs_facts=False, user_fact_quotes=(), dish_research=()):
    if not references:
        raise ValueError('REDACTED_6752')
    payload = {'REDACTED_899': {slot: references[slot] for slot in scripts} if isinstance(references, dict) else {slot: references[index % len(references)] for index, slot in enumerate(scripts)}, 'REDACTED_6722': scripts, 'REDACTED_8': requirement, 'REDACTED_6721': word_budgets}
    payload['REDACTED_9' if tts_only else 'REDACTED_6720'] = ([] if store_facts is None else store_facts) if tts_only else dialogue_text
    if user_fact_quotes:
        payload['REDACTED_6724'] = list(user_fact_quotes)
    if dish_research:
        payload['REDACTED_6668'] = list(dish_research)
    return WritingBoundary('tts_revision_v2' if tts_only else 'revision_v1', _json(payload), _json(revision_schema(scripts)), not needs_facts or store_facts is not None)

def is_writing_work(identity):
    return isinstance(identity, dict) and (identity.get('kind') == 'continuous_creative_authoring' or identity.get('stage') == 'copy_revision')
