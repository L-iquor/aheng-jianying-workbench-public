from __future__ import annotations
import hashlib
import json
import re
from pathlib import Path
from jsonschema import Draft202012Validator, ValidationError
CONTRACT_VERSION = 8
QUERY_CONTRACT_VERSION = 9
GENERIC_VISUAL_WORDS = {'REDACTED_39', 'REDACTED_8905', 'REDACTED_4783', 'REDACTED_8906', 'REDACTED_8907', 'REDACTED_8908', 'REDACTED_4698', 'REDACTED_8909', 'REDACTED_4709', 'REDACTED_8910', 'REDACTED_8911', 'REDACTED_8912', 'REDACTED_8913', 'REDACTED_8914', 'REDACTED_133', 'REDACTED_4719', 'REDACTED_8915', 'REDACTED_8916', 'REDACTED_8917', 'REDACTED_8918', 'REDACTED_8919', 'REDACTED_8920', 'REDACTED_8921', 'REDACTED_8922', 'REDACTED_8923', 'REDACTED_8924'}
NON_DISH_PARTS = ('REDACTED_4709', 'REDACTED_8925', 'REDACTED_8914', 'REDACTED_133', 'REDACTED_4710', 'REDACTED_8926', 'REDACTED_8916', 'REDACTED_8915', 'REDACTED_8917', 'REDACTED_8927', 'REDACTED_8928', 'REDACTED_8929', 'REDACTED_8930', 'REDACTED_8931', 'REDACTED_8932', 'REDACTED_8933', 'REDACTED_8920', 'REDACTED_8934', 'REDACTED_8935', 'REDACTED_8936', 'REDACTED_8905', 'REDACTED_8937', 'REDACTED_8906', 'REDACTED_8908', 'REDACTED_8938', 'REDACTED_8939', 'REDACTED_8924', 'REDACTED_8921', 'REDACTED_8940')
NON_DISH_REMAINDERS = {'', 'REDACTED_8941', 'REDACTED_8942', 'REDACTED_8943', 'REDACTED_8912', 'REDACTED_8944', 'REDACTED_8945', 'REDACTED_8946', 'REDACTED_8947'}
TASK = 'REDACTED_8948'

def schema():
    text = {'type': 'string', 'minLength': 1}
    item = {'type': 'object', 'REDACTED_11': False, 'properties': {'topic': text, 'product_feature_keywords': {'type': 'array', 'minItems': 2, 'maxItems': 6, 'items': text}, 'source_title': text, 'source_url': text}, 'required': ['topic', 'product_feature_keywords', 'source_title', 'source_url']}
    return {'type': 'object', 'REDACTED_11': False, 'properties': {'findings': {'type': 'array', 'maxItems': 8, 'items': item}}, 'required': ['findings']}

def _topics(visual_groups):
    topics = []
    for group in visual_groups or []:
        for raw in group.get('REDACTED_8949', []) if isinstance(group, dict) else []:
            for value in re.split('REDACTED_8950', str(raw)):
                value = value.strip('REDACTED_8951')
                if value in GENERIC_VISUAL_WORDS:
                    continue
                for part in NON_DISH_PARTS:
                    value = value.replace(part, '')
                value = value.removesuffix('REDACTED_337').strip()
                if len(value) >= 2 and value not in NON_DISH_REMAINDERS:
                    topics.append(value)
    return list(dict.fromkeys(topics))[:12]

def _store_product_topics(store_name, user_fact_quotes):
    topics = []
    for raw in [store_name, *(user_fact_quotes or ())]:
        text = str(raw).strip()
        if not text:
            continue
        store_head = re.split('REDACTED_8952', text, maxsplit=1)[0]
        parts = re.split('REDACTED_8953', store_head)
        if len(parts) < 2:
            continue
        for value in parts[1:]:
            value = value.strip('REDACTED_8954')
            if len(value) >= 2 and value not in GENERIC_VISUAL_WORDS:
                topics.append(value)
    return list(dict.fromkeys(topics))

def _project(result):
    Draft202012Validator(schema()).validate(result)
    projected = []
    seen = set()
    for row in result['findings']:
        url = row['source_url'].strip()
        if not re.match('REDACTED_8955', url, flags=re.I):
            raise ValueError('REDACTED_8956')
        item = {'REDACTED_6716': row['topic'].strip(), 'REDACTED_6717': [str(value).strip().rstrip('REDACTED_255') for value in row['product_feature_keywords'] if str(value).strip()], 'REDACTED_6718': row['source_title'].strip(), 'REDACTED_6719': url}
        if not item['REDACTED_6717']:
            raise ValueError('REDACTED_8957')
        key = (item['REDACTED_6716'], tuple(item['REDACTED_6717']), item['REDACTED_6718'], item['REDACTED_6719'])
        if key not in seen:
            seen.add(key)
            projected.append(item)
    return projected

def prepare_dish_research(package_root, store_name, store_facts, visual_groups, runner, *, user_fact_quotes=()):
    topics = _topics(visual_groups)
    topics.extend((value for value in _store_product_topics(store_name, user_fact_quotes) if value not in topics))
    for fact in store_facts or []:
        if isinstance(fact, dict) and fact.get('REDACTED_6661') in {'REDACTED_4709', 'REDACTED_8958', 'REDACTED_8959'}:
            value = str(fact.get('REDACTED_6662', '')).strip()
            if value and value not in topics:
                topics.append(value)
    topics = topics[:12]
    user_material = list(dict.fromkeys((str(value).strip() for value in user_fact_quotes if str(value).strip())))
    registered_store_name = str(store_name).strip() if not topics and (not user_material) and str(store_name).strip() else ''
    if runner is None or not (topics or user_material or registered_store_name):
        return ([], 0)
    inputs = {'REDACTED_8960': topics}
    if user_material:
        inputs['REDACTED_8961'] = user_material
    if registered_store_name:
        inputs['REDACTED_8962'] = registered_store_name
    serialized = json.dumps(inputs, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    digest = hashlib.sha256(serialized.encode('utf-8')).hexdigest()
    runtime = Path(package_root) / 'REDACTED_1301'
    runtime.mkdir(parents=True, exist_ok=True)
    response_path = runtime / 'REDACTED_8963'
    try:
        from scripts.aheng_copy_authoring import saved_response_record_for_work
    except ImportError:
        from aheng_copy_authoring import saved_response_record_for_work
    old_identity = {'kind': 'dish_writing_research', 'contract': CONTRACT_VERSION, 'inputs_sha256': digest}
    old = saved_response_record_for_work(response_path, old_identity)
    if old is not None:
        try:
            old_response = json.loads(old.read_text(encoding='utf-8')).get('response_text')
            if isinstance(old_response, str):
                return (_project(json.loads(old_response)), 0)
        except (ValueError, ValidationError):
            pass
    identity = {'kind': 'dish_writing_research', 'contract': QUERY_CONTRACT_VERSION, 'inputs_sha256': digest}
    saved = saved_response_record_for_work(response_path, identity)
    reused = saved is not None and isinstance(json.loads(saved.read_text(encoding='utf-8')).get('response_text'), str)
    result = runner(TASK + '\n' + serialized, schema(), response_record_path=response_path, work_identity=identity)
    try:
        return (_project(result), 0 if reused else 1)
    except (ValueError, ValidationError) as exc:
        try:
            from scripts.aheng_copy_authoring import AuthoringError
        except ImportError:
            from aheng_copy_authoring import AuthoringError
        raise AuthoringError(f'REDACTED_8964{exc}') from exc
