from __future__ import annotations
'REDACTED_3492'
import copy
import hashlib
import json
from typing import Any, Iterable
WORK_KINDS = ('prepare_material_index', 'reuse_existing_results', 'deterministic_conversion', 'rebuild_media_derivatives', 'locate_missing_speech', 'observe_missing_visuals', 'author_new_deliveries', 'select_and_build_new_deliveries', 'cover_work')

def _stable_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))

def source_semantic_identity(row: dict[str, Any]) -> dict[str, Any]:
    return {'source': str(row.get('source_path') or row.get('relative_path') or row.get('source_id') or '').replace('\\', '/').casefold(), 'bytes': int(row.get('bytes', -1)), 'modified_ns': int(row.get('modified_ns', row.get('mtime_ns', -1))), 'duration_us': int(row.get('duration_us', -1))}

def observation_identity_matches(saved: Any, current: Any) -> bool:
    if saved == current:
        return True
    if not isinstance(current, dict):
        return False
    legacy = {key: copy.deepcopy(value) for key, value in current.items() if key not in {'bytes', 'modified_ns', 'source_bytes', 'source_modified_ns'}}
    if isinstance(saved, dict):
        return saved == legacy
    if not isinstance(saved, str):
        return False
    return any((saved == hashlib.sha256(_stable_json(identity).encode('utf-8')).hexdigest() for identity in (current, legacy)))

def _catalog_map(catalog: dict[str, Any], key: str, id_key: str) -> dict[str, dict[str, Any]]:
    value = catalog.get(key, {})
    if isinstance(value, dict):
        return {str(object_id): copy.deepcopy(row) for object_id, row in value.items() if isinstance(row, dict)}
    if isinstance(value, list):
        return {str(row[id_key]): copy.deepcopy(row) for row in value if isinstance(row, dict) and row.get(id_key)}
    return {}

def _rows(value: Any, id_keys: tuple[str, ...]) -> Iterable[tuple[str, dict[str, Any]]]:
    if isinstance(value, dict):
        for key, row in value.items():
            if isinstance(row, dict):
                yield (str(key), row)
    elif isinstance(value, list):
        for row in value:
            if not isinstance(row, dict):
                continue
            object_id = next((str(row.get(key)) for key in id_keys if row.get(key)), '')
            if object_id:
                yield (object_id, row)

def _fact_valid(fact: dict[str, Any], known: set[str]) -> bool:
    fact_id = str(fact.get('fact_ref') or fact.get('id') or '').strip()
    statement = str(fact.get('statement') or fact.get('value') or '').strip()
    refs = fact.get('object_refs', fact.get('source_refs', []))
    return bool(fact_id and statement and isinstance(refs, list) and refs and all((str(ref) in known for ref in refs)))

def adapt_saved_observations(catalog: dict[str, Any], saved: Any, *, current_object_identities: dict[str, Any] | None=None) -> dict[str, Any]:
    catalog_groups = {'source_observations': _catalog_map(catalog, 'sources', 'source_id'), 'speech_locator_observations': _catalog_map(catalog, 'speech_locators', 'locator_id'), 'visual_interval_observations': _catalog_map(catalog, 'visual_intervals', 'interval_id')}
    known = {object_id for group in catalog_groups.values() for object_id in group}
    root = saved if isinstance(saved, dict) else {}
    payload = root.get('result', root.get('raw_result', root))
    if isinstance(root.get('material_observation_objects'), dict):
        payload = {'artifact': copy.deepcopy(root['material_observation_objects']), 'blocker': copy.deepcopy(root.get('material_result_uncertainties', []))}
    if isinstance(payload, dict) and isinstance(payload.get('artifact'), dict):
        payload = payload['artifact']
    if not isinstance(payload, dict):
        payload = {}
    saved_ids = root.get('object_identities', {})
    if not isinstance(saved_ids, dict):
        saved_ids = {}
    if not saved_ids and isinstance(root.get('material_authoring_inputs'), dict):
        nested_ids = root['material_authoring_inputs'].get('object_identities', {})
        if isinstance(nested_ids, dict):
            saved_ids = nested_ids
    current_ids = current_object_identities or catalog.get('object_identities', {})
    specs = {'source_observations': ('source_observations', ('source_id', 'id')), 'speech_locator_observations': ('speech_locator_observations' if 'speech_locator_observations' in payload else 'locator_decisions', ('locator_id', 'id')), 'visual_interval_observations': ('visual_interval_observations' if 'visual_interval_observations' in payload else 'visual_candidates', ('interval_id', 'id'))}
    records: dict[str, dict[str, Any]] = {}
    for group, (payload_key, id_keys) in specs.items():
        for object_id, row in _rows(payload.get(payload_key), id_keys):
            if object_id not in catalog_groups[group]:
                if group == 'source_observations':
                    matching_sources = [source_id for source_id, source in catalog_groups[group].items() if str(source.get('source_path', '')).replace('\\', '/').casefold() == object_id.replace('\\', '/').casefold()]
                    if len(matching_sources) == 1:
                        object_id = matching_sources[0]
                if group == 'visual_interval_observations' and row.get('candidate_id'):
                    matching_intervals = [interval_id for interval_id, interval in catalog_groups[group].items() if str(interval.get('candidate_id', '')) == str(row.get('candidate_id', ''))]
                    for interval_id in matching_intervals:
                        records[interval_id] = {'object_id': interval_id, 'group': group, 'state': 'usable', 'observation': copy.deepcopy(row)}
                if object_id not in catalog_groups[group]:
                    continue
            if isinstance(saved_ids, dict) and object_id in saved_ids and isinstance(current_ids, dict) and (object_id in current_ids) and (not observation_identity_matches(saved_ids[object_id], current_ids[object_id])):
                state = 'source_changed'
            elif group == 'source_observations' and (not str(row.get('content') or '').strip() or not isinstance(row.get('has_person_action'), bool)):
                state = 'missing'
            elif row.get('parse_error') or row.get('compile_error'):
                state = 'returned_uncompiled'
            elif row.get('contract_version') not in (None, 1, '1', 'current'):
                state = 'convertible'
            else:
                state = 'usable'
            records[object_id] = {'object_id': object_id, 'group': group, 'state': state, 'observation': copy.deepcopy(row)}
    for group, objects in catalog_groups.items():
        for object_id in objects:
            records.setdefault(object_id, {'object_id': object_id, 'group': group, 'state': 'missing', 'observation': None})
    facts = payload.get('facts', {})
    if isinstance(facts, list):
        grouped = {group: [] for group in ('offer', 'products', 'proofs', 'convenience', 'location', 'audience')}
        for fact in facts:
            if not isinstance(fact, dict) or not _fact_valid(fact, known):
                continue
            group = str(fact.get('group', 'proofs'))
            if group in grouped:
                grouped[group].append(str(fact.get('text') or fact.get('statement') or fact.get('value')))
        facts = grouped
    if not isinstance(facts, dict):
        facts = {}
    normalized_facts = {group: [str(value) for value in facts.get(group, []) if str(value).strip()] for group in ('offer', 'products', 'proofs', 'convenience', 'location', 'audience')}
    valid_fact_refs = {f'REDACTED_3493{group}[{index}]' for group, values in normalized_facts.items() for index in range(len(values))}
    fact_sources = [copy.deepcopy(row) for row in payload.get('fact_sources', []) if isinstance(row, dict) and str(row.get('fact_ref', '')) in valid_fact_refs and isinstance(row.get('source_refs'), list)]
    return {'schema_version': 1, 'REDACTED_3494': records, 'facts': normalized_facts, 'fact_sources': fact_sources, 'blocker': copy.deepcopy(payload.get('blocker', root.get('material_result_uncertainties', [])))}

def _required(operation: dict[str, Any], catalog: dict[str, Any]) -> dict[str, set[str]]:
    value = operation.get('required_material_information', {})
    if not isinstance(value, dict) or not any((isinstance(value.get(key), list) for key in ('source_observations', 'speech_locator_observations', 'visual_interval_observations'))):
        value = {'source_observations': list(catalog.get('sources', {})), 'speech_locator_observations': list(catalog.get('speech_locators', {})), 'visual_interval_observations': list(catalog.get('visual_intervals', {}))}
    return {key: {str(item) for item in value.get(key, []) if str(item).strip()} for key in ('source_observations', 'speech_locator_observations', 'visual_interval_observations')}

def resolve_required_material_information(operation: dict[str, Any], catalog: dict[str, Any], adapted_observations: dict[str, Any]) -> dict[str, set[str]]:
    required = _required(operation, catalog)
    records = adapted_observations.get('REDACTED_3494', {})
    declared_need = operation.get('required_material_information')
    has_declared_need = isinstance(declared_need, dict) and any((isinstance(declared_need.get(key), list) for key in ('source_observations', 'speech_locator_observations', 'visual_interval_observations')))
    if not has_declared_need and operation.get('committed_materials_available') is True:
        groups = ('source_observations', 'speech_locator_observations', 'visual_interval_observations')
        required = {group: {object_id for object_id, row in records.items() if row.get('group') == group and row.get('state') in {'usable', 'source_changed', 'missing_for_current_use'}} for group in groups}
    return required

def _unit(items: list[tuple[str, str]], sources: dict[str, dict[str, Any]], inputs: dict[str, list[dict[str, Any]]], contexts: dict[str, Any]) -> dict[str, Any]:
    questions: dict[str, list[str]] = {}
    source_rows: list[dict[str, Any]] = []
    media_inputs: list[dict[str, Any]] = []
    readonly_context_by_source: dict[str, Any] = {}
    for group, object_id in items:
        questions.setdefault(group, []).append(object_id)
        if object_id in sources:
            source_rows.append(sources[object_id])
        media_inputs.extend(inputs.get(object_id, []))
        if object_id in contexts:
            row = contexts[object_id]
            source_id = str(row.get('source_id', '')).strip() if isinstance(row, dict) else ''
            readonly_context_by_source[source_id or _stable_json(row)] = row
    source_rows = list({_stable_json(row): row for row in source_rows}.values())
    media_inputs = list({_stable_json(row): row for row in media_inputs}.values())
    image_rows = [row for row in media_inputs if row.get('kind') == 'image']
    readonly_context = [copy.deepcopy(readonly_context_by_source[key]) for key in sorted(readonly_context_by_source)]
    object_rows = {object_id: {'group': group, 'source': copy.deepcopy(sources.get(object_id, {})), 'actual_inputs': copy.deepcopy(inputs.get(object_id, [])), 'readonly_source_context': copy.deepcopy(contexts.get(object_id))} for group, object_id in items}
    return {'object_ids': sorted((object_id for _, object_id in items)), 'questions': questions, 'sources': source_rows, 'actual_inputs': media_inputs, 'readonly_source_context': readonly_context, '_object_rows': object_rows, 'budget': {'image_count': len(image_rows), 'image_pixels': sum((int(row.get('width', 0)) * int(row.get('height', 0)) for row in image_rows)), 'text_characters': len(_stable_json(readonly_context)), 'output_object_count': len(items)}, 'status': 'pending'}

def subset_observation_work_unit(unit: dict[str, Any], object_ids: Iterable[str]) -> dict[str, Any]:
    wanted = {str(value) for value in object_ids}
    object_rows = unit.get('_object_rows', {})
    if not isinstance(object_rows, dict) or not wanted.issubset(object_rows):
        raise ValueError('REDACTED_3495')
    items = [(str(row.get('group', '')), object_id) for object_id, row in object_rows.items() if object_id in wanted and isinstance(row, dict)]
    items.sort(key=lambda item: (item[0], item[1]))
    child = _unit(items, {object_id: copy.deepcopy(object_rows[object_id].get('source', {})) for _, object_id in items}, {object_id: copy.deepcopy(object_rows[object_id].get('actual_inputs', [])) for _, object_id in items}, {object_id: copy.deepcopy(object_rows[object_id].get('readonly_source_context')) for _, object_id in items if object_rows[object_id].get('readonly_source_context') is not None})
    if 'include_package_references' in unit:
        child['include_package_references'] = bool(unit['include_package_references'])
    return child

def build_observation_work_units(*, adapted: dict[str, Any], required: dict[str, set[str]], sources: dict[str, dict[str, Any]], actual_inputs_by_object: dict[str, list[dict[str, Any]]], context_by_object: dict[str, Any] | None=None) -> list[dict[str, Any]]:
    pending = [(group, object_id) for group in sorted(required) for object_id in sorted(required[group]) if adapted.get('REDACTED_3494', {}).get(object_id, {}).get('state', 'missing') in {'missing', 'source_changed', 'missing_for_current_use'}]
    pending.sort(key=lambda item: (_stable_json(source_semantic_identity(sources.get(item[1], {}))), item[0], item[1]))
    contexts = context_by_object or {}
    if not pending:
        return []
    max_images = 40
    max_image_pixels = 80000000

    def image_budget(items: list[tuple[str, str]]) -> dict[str, int]:
        values: dict[str, int] = {}
        for item in items:
            for row in actual_inputs_by_object.get(item[1], []):
                if row.get('kind') != 'image':
                    continue
                values[_stable_json({'source_id': row.get('source_id'), 'path': row.get('path'), 'actual_at_us': row.get('actual_at_us')})] = int(row.get('width', 0)) * int(row.get('height', 0))
        return values
    source_groups: list[list[tuple[str, str]]] = []
    for item in pending:
        identity = _stable_json(source_semantic_identity(sources.get(item[1], {})))
        if not source_groups:
            source_groups.append([item])
            continue
        previous = source_groups[-1][-1]
        previous_identity = _stable_json(source_semantic_identity(sources.get(previous[1], {})))
        if identity == previous_identity:
            source_groups[-1].append(item)
        else:
            source_groups.append([item])
    units: list[dict[str, Any]] = []
    current: list[tuple[str, str]] = []
    current_image_pixels: dict[str, int] = {}

    def flush_current() -> None:
        nonlocal current, current_image_pixels
        if current:
            units.append(_unit(current, sources, actual_inputs_by_object, contexts))
        current = []
        current_image_pixels = {}
    for source_group in source_groups:
        group_image_pixels = image_budget(source_group)
        prospective_pixels = {**current_image_pixels, **group_image_pixels}
        if current and (len(prospective_pixels) > max_images or sum(prospective_pixels.values()) > max_image_pixels):
            flush_current()
        if len(group_image_pixels) <= max_images and sum(group_image_pixels.values()) <= max_image_pixels:
            current.extend(source_group)
            current_image_pixels.update(group_image_pixels)
            continue
        flush_current()
        for item in source_group:
            item_image_pixels = image_budget([item])
            prospective_pixels = {**current_image_pixels, **item_image_pixels}
            if current and (len(prospective_pixels) > max_images or sum(prospective_pixels.values()) > max_image_pixels):
                flush_current()
            current.append(item)
            current_image_pixels.update(item_image_pixels)
    flush_current()
    return units

def parse_incremental_work(*, operation: dict[str, Any], requested_slots: Iterable[str], existing_slots: Iterable[str], catalog: dict[str, Any], adapted_observations: dict[str, Any], derivative_state: dict[str, dict[str, Any]] | None=None, speech_need: str='auto', sources_by_object: dict[str, dict[str, Any]] | None=None, actual_inputs_by_object: dict[str, list[dict[str, Any]]] | None=None, context_by_object: dict[str, Any] | None=None, index_preparation: list[dict[str, Any]] | None=None) -> dict[str, Any]:
    target_slots = [str(value).upper() for value in requested_slots]
    existing = {str(value).upper() for value in existing_slots}
    new_slots = [slot for slot in target_slots if slot not in existing]
    required = resolve_required_material_information(operation, catalog, adapted_observations)
    records = adapted_observations.get('REDACTED_3494', {})
    conversions = sorted((key for key, row in records.items() if row.get('state') in {'convertible', 'returned_uncompiled'}))
    derivatives = derivative_state or {}
    rebuilds = sorted((str(value) for value in operation.get('required_proxy_object_ids', []) if derivatives.get(str(value), {}).get('proxy_ready') is not True))
    speech = sorted((object_id for object_id in required['speech_locator_observations'] if records.get(object_id, {}).get('state') in {'missing', 'source_changed', 'missing_for_current_use'})) if speech_need not in {'reuse_only', 'visual_only'} else []
    units = build_observation_work_units(adapted=adapted_observations, required=required, sources=sources_by_object or {}, actual_inputs_by_object=actual_inputs_by_object or {}, context_by_object=context_by_object)
    work = {kind: [] for kind in WORK_KINDS}
    work['prepare_material_index'] = copy.deepcopy(index_preparation or [])
    work['reuse_existing_results'] = sorted((key for key, row in records.items() if row.get('state') == 'usable'))
    work['deterministic_conversion'] = conversions
    work['rebuild_media_derivatives'] = rebuilds
    work['locate_missing_speech'] = speech
    work['observe_missing_visuals'] = units
    work['author_new_deliveries'] = new_slots
    work['select_and_build_new_deliveries'] = new_slots
    if operation.get('cover_requirement'):
        work['cover_work'] = new_slots or target_slots
    counts = {'index_preparations': int(bool(index_preparation)), 'asr_calls': None if index_preparation else len(speech), 'material_model_calls': None if index_preparation else len(units), 'deterministic_conversions': len(conversions), 'derivative_rebuilds': len(rebuilds), 'new_delivery_count': len(new_slots), 'cover_task_count': len(work['cover_work'])}
    deterministic_compile_required = operation.get('committed_materials_available') is False and bool(records) and all((row.get('state') in {'usable', 'convertible', 'returned_uncompiled'} for row in records.values()))
    required_ids = set().union(*required.values()) if required else set()
    missing_objects = [{'object_id': str(object_id), 'group': str(row.get('group', '')), 'state': str(row.get('state', 'missing')), 'required_for_current_operation': object_id in required_ids, 'consumer_relations': ['current_operation.required_material_information'] if object_id in required_ids else [], 'disposition': 'scheduled' if object_id in required_ids else 'not_consumed_by_current_operation'} for object_id, row in sorted(records.items()) if row.get('state') in {'missing', 'source_changed', 'missing_for_current_use'}]
    return {'schema_version': 1, 'requested_slots': target_slots, 'existing_slots': sorted(existing), 'new_slots': new_slots, 'speech_need': speech_need, 'work': work, 'counts': counts, 'required_material_information': {key: sorted(values) for key, values in required.items()}, 'missing_objects': missing_objects, 'deterministic_compile_required': deterministic_compile_required, 'materials_authoring_required': bool(index_preparation or conversions or rebuilds or speech or units or deterministic_compile_required), 'model_authorization_source': 'explicit_information_gaps_only'}

def merge_completed_work_units(planned: Iterable[dict[str, Any]], saved: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    saved_units = saved.get('work_units', {}) if isinstance(saved, dict) else {}
    completed, pending = ([], [])
    for unit in planned:
        row = saved_units.get(unit.get('work_id'), {}) if isinstance(saved_units, dict) else {}
        if isinstance(row, dict) and row.get('raw_return_saved') is True:
            completed.append({**copy.deepcopy(unit), 'status': 'completed', 'saved': copy.deepcopy(row)})
        else:
            pending.append(copy.deepcopy(unit))
    return (completed, pending)
