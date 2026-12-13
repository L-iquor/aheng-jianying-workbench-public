import hashlib
import json
import re
from pathlib import Path
from jsonschema import Draft202012Validator, ValidationError
RELATIONS = ['REDACTED_464', 'REDACTED_10507', 'REDACTED_4709', 'REDACTED_8958', 'REDACTED_8959', 'REDACTED_10508', 'REDACTED_10509', 'REDACTED_7615', 'REDACTED_10510', 'REDACTED_79', 'REDACTED_10511']
CONTRACT_VERSION = 3
TASK = 'REDACTED_10512'

def sources_from_turns(turns, user_fact_quotes=()):
    dialogue = list(dict.fromkeys((str(turn.get('text', '')).strip() for turn in turns if str(turn.get('text', '')).strip())))
    user_facts = list(dict.fromkeys((str(text).strip() for text in user_fact_quotes if str(text).strip())))
    fact_texts = set(user_facts)
    return [{'id': f'REDACTED_10513{index}', 'text': text, 'kind': 'dialogue'} for index, text in enumerate(dialogue) if text not in fact_texts] + [{'id': f'REDACTED_10514{index}', 'text': text, 'kind': 'user_fact'} for index, text in enumerate(user_facts)]

def fragment_catalog(sources):
    catalog = []
    for source in sources:
        original = source['text']
        sentences = re.split('REDACTED_10515', original)
        parts = [original, *sentences]
        parts.extend((part for sentence in sentences for part in re.split('REDACTED_10516', sentence)))
        texts = list(dict.fromkeys((part.strip() for part in parts if part.strip())))
        catalog.append({'id': source['id'], 'text': original, 'fragments': [{'id': f"{source['id']}.f{i}", 'text': text} for i, text in enumerate(texts)]})
    return catalog

def schema(sources):
    text = {'type': 'string', 'minLength': 1}
    fragment = {**text, 'enum': [f['id'] for s in fragment_catalog(sources) for f in s['fragments']]}
    row = {'type': 'object', 'REDACTED_11': False, 'properties': {'subject': fragment, 'relation': {'type': 'string', 'enum': RELATIONS}, 'value': fragment, 'source': {**text, 'enum': [row['id'] for row in sources]}}, 'required': ['subject', 'relation', 'value', 'source']}
    return {'type': 'object', 'REDACTED_11': False, 'properties': {'facts': {'type': 'array', 'items': row}}, 'required': ['facts']}

def project_facts(result, sources):
    Draft202012Validator(schema(sources)).validate(result)
    by_id = {row['id']: {f['id']: f['text'] for f in row['fragments']} for row in fragment_catalog(sources)}
    projected = []
    seen = set()
    for row in result['facts']:
        source = by_id[row['source']]
        values = {}
        for field in ('subject', 'value'):
            if row[field] not in source:
                raise ValueError('REDACTED_10517')
            values[field] = source[row[field]]
        key = (values['subject'], row['relation'], values['value'])
        if key not in seen:
            seen.add(key)
            projected.append(dict(zip(('REDACTED_6660', 'REDACTED_6661', 'REDACTED_6662'), key)))
    required_user_facts = {row['id'] for row in sources if row.get('kind') == 'user_fact'}
    used_sources = {row['source'] for row in result['facts']}
    missing_user_facts = sorted(required_user_facts - used_sources)
    if missing_user_facts:
        raise ValueError('REDACTED_10518' + 'REDACTED_191'.join(missing_user_facts))
    return projected

def prepare_facts(package_root, sources, runner):
    if not sources:
        return ([], 0)
    serialized = json.dumps(sources, ensure_ascii=False, separators=(',', ':'))
    digest = hashlib.sha256(serialized.encode('utf-8')).hexdigest()
    runtime = Path(package_root) / 'REDACTED_1301'
    runtime.mkdir(parents=True, exist_ok=True)
    identity = {'kind': 'tts_fact_projection', 'contract': CONTRACT_VERSION, 'sources_sha256': digest}
    response_path = runtime / 'tts-facts-response.json'
    prior = _saved_record(response_path, identity)
    reused = isinstance(prior.get('response_text'), str)
    result = runner(TASK + '\n' + json.dumps(fragment_catalog(sources), ensure_ascii=False, separators=(',', ':')), schema(sources), response_record_path=response_path, work_identity=identity)
    try:
        return (project_facts(result, sources), 0 if reused else 1)
    except (ValueError, ValidationError) as exc:
        try:
            from scripts.aheng_copy_authoring import AuthoringError
        except ImportError:
            from aheng_copy_authoring import AuthoringError
        raise AuthoringError(f'REDACTED_10519{exc}') from exc

def _saved_record(response_path, work_identity):
    try:
        from scripts.aheng_copy_authoring import saved_response_record_for_work
    except ImportError:
        from aheng_copy_authoring import saved_response_record_for_work
    saved = saved_response_record_for_work(Path(response_path), work_identity)
    return json.loads(saved.read_text(encoding='utf-8')) if saved is not None else {}

def needs_fact_preparation(response_path, work_identity):
    record = _saved_record(response_path, work_identity)
    if not record:
        return True
    return not isinstance(record.get('response_text'), str) and any((row.get('writing_contract') in {'tts_article_v2', 'visual_tts_article_v2', 'eyewear_visual_tts_v1', 'tts_revision_v2'} for row in record.get('requests', [])))

def direction_facts_need_refresh(package_root, task_id):
    path = Path(package_root) / 'REDACTED_1301' / f'REDACTED_2282{task_id}REDACTED_454'
    if not path.is_file():
        return False
    record = json.loads(path.read_text(encoding='utf-8'))
    if record.get('direction_task_id') != task_id:
        return False
    request = record.get('request', {})
    if request.get('output_scope', {}).get('requested_voice_route') != 'tts_only':
        return False
    payload = json.loads(request.get('prompt', '').split('\n', 1)[1])
    return 'store_facts' in payload and request.get('fact_projection_contract') != CONTRACT_VERSION
