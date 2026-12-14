from __future__ import annotations
try:
    from scripts.aheng_stage_contracts import optional_saved_object
except ImportError:
    from aheng_stage_contracts import optional_saved_object
import copy
import hashlib
import json
import math
import re
import time
from pathlib import Path
MATCH_ALTERNATIVES_PER_RUN = 3
REPAIR_ALTERNATIVES_PER_RUN = 10
SEMANTIC_OBSERVATION_POLICY_VERSION = 41

def _stale_observed_mismatch_scope(saved, paired_failure):
    previous_version = int(saved.get('request_input', {}).get('semantic_observation_policy_version', 0) or 0)
    if previous_version >= SEMANTIC_OBSERVATION_POLICY_VERSION or not isinstance(paired_failure, dict) or paired_failure.get('failure_kind') != 'observed_visual_mismatch':
        return {}
    return {str(slot): sorted((str(anchor_id) for anchor_id in rows)) for slot, rows in paired_failure.get('local_visual_gaps', {}).items() if isinstance(rows, dict) and rows}

def _semantic_review_requires_refresh(saved, repair_requirements, paired_failure=None):
    previous_version = int(saved.get('request_input', {}).get('semantic_observation_policy_version', 0) or 0)
    if previous_version >= SEMANTIC_OBSERVATION_POLICY_VERSION:
        return False
    explicit_review = any((requirement.get('kind') == 'semantic_review' for rows in repair_requirements.values() for requirement in rows.values()))
    observed_mismatch = bool(_stale_observed_mismatch_scope(saved, paired_failure))
    return explicit_review or observed_mismatch

def _apply_empty_rejection_review(requirement, rejection):
    if requirement.get('kind') in {'direct_binding_physical_gap', 'selected_picture_capacity_insufficient'}:
        return requirement
    requirement.update({'kind': 'semantic_review', 'review_reason': rejection['reason'], 'review_source': rejection['source']})
    return requirement
FOOD_ACTION_MAJORITY_MATCHING_VERSION = 10

def _food_action_majority_requested(requirement):
    contract = requirement.get('visual_contract', {}) if isinstance(requirement, dict) else {}
    return isinstance(contract, dict) and contract.get('food_action_scene_majority') is True

def _matches_required_broll_content_class(row, required_content_class):
    actual = str(row.get('broll_content_class', '')).strip()
    required = str(required_content_class).strip()
    if not required or actual == required:
        return True
    return required == 'food_or_dish_action' and actual in {'food_table_or_presenter', 'food_presentation_with_person'}

def _identity(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

def _attach_picture_edit_context(slots, artifacts, pool):
    for slot in slots:
        prior_spans = artifacts.get(slot, {}).get('visual_revision', {}).get('prior_program', {}).get('spans', [])
        action_anchors = artifacts.get(slot, {}).get('semantic_time_anchors', [])
        for row in pool[slot]:
            actions = [anchor['action_highlight'] for anchor in action_anchors if anchor.get('action_highlight') and anchor['anchor_id'] in row.get('semantic_anchor_ids', []) and (row.get('visual_candidate_id') in anchor.get('required_visual_candidate_ids', []))]
            if actions and all((action == actions[0] for action in actions)):
                row['action_highlight'] = copy.deepcopy(actions[0])
            prior = [span for span in prior_spans if span.get('visual_candidate_id') == row.get('visual_candidate_id') and span.get('source_start_us') == row.get('source_start_us') and (span.get('source_end_us') == row.get('source_end_us'))]
            if len(prior) == 1:
                row['previous_clip_settings'] = copy.deepcopy(prior[0].get('clip_settings', {}))
                if not row.get('action_highlight') and prior[0].get('action_highlight'):
                    row['action_highlight'] = copy.deepcopy(prior[0]['action_highlight'])

def _picture_input(e, row, candidate, images):
    observation = row['visible_evidence']
    details = list(dict.fromkeys((value for field in ('observed_subjects', 'observed_actions', 'observed_scenes') for value in candidate.get(field, []) if value and value not in observation)))
    crop = e.food_crop(row)
    detail = e.food_crop(row, detail=True) if candidate.get('face_visibility') == 'visible' else None
    return {'observation': observation, **({'interval_context': candidate['visual_statement']} if candidate.get('visual_statement') and candidate['visual_statement'] != observation else {}), **({'additional_observations': details} if details else {}), 'face_visibility': candidate.get('face_visibility'), 'suggested_crop': {key: crop[key] for key in ('scale', 'transform_x', 'transform_y')} if crop else None, **({'food_detail_crop': {key: detail[key] for key in ('scale', 'transform_x', 'transform_y')}} if detail else {}), **({'action_highlight': copy.deepcopy(row['action_highlight'])} if row.get('action_highlight') else {}), 'frames': {key: value for key, value in images.get(row['visual_option_id'], {}).items() if key in ('image_page_index', 'image_page_row', 'frame_times_us', 'comparison_layout', 'previous_clip_settings')}}

def _attach_transnet_evidence(package_root, request_input, option_to_picture, rows, *, limit):
    try:
        from scripts.aheng_transnet_shots import MODEL, predict_cached, searaft_cached
    except (ImportError, ModuleNotFoundError):
        return {}
    if not MODEL.is_file():
        return {}
    result, intervals = ({}, [])
    pictures = request_input.get('pictures', {})
    for row in rows:
        option_id = str(row.get('visual_option_id', ''))
        pid = option_to_picture.get(option_id)
        if pid not in pictures or pid in result:
            continue
        start, end = (int(row['source_start_us']), int(row['source_end_us']))
        source = (package_root / str(row['source_id'])).resolve()
        if not source.is_file() or end <= start:
            continue
        end = min(end, start + 4000000)
        observation = predict_cached(source, start, end, package_root / 'REDACTED_1' / 'REDACTED_2', model_path=MODEL)
        pictures[pid]['shot_boundary_evidence'] = observation
        result[pid] = observation
        intervals.append({'id': pid, 'source': str(source), 'start_us': start, 'end_us': end})
        if len(result) >= limit:
            break
    try:
        measured = searaft_cached(intervals, package_root / 'REDACTED_1' / 'REDACTED_3') if intervals else {}
    except RuntimeError:
        measured = {}
    for pid, motion in measured.items():
        cuts = [x['estimated_source_time_us'] for x in result[pid].get('cuts', [])]
        for sample in motion.get('samples', []):
            sample_start = int(sample['estimated_source_time_us'])
            sample['overlaps_predicted_cut'] = any((sample_start <= t <= sample_start + 250000 for t in cuts))
        pictures[pid]['dense_motion_evidence'] = motion
        result[pid] = {'shot_boundary_evidence': result[pid], 'dense_motion_evidence': motion}
    return result

def _attach_reference_motion(workspace_root, request_input):
    try:
        from scripts.aheng_editing_model import learned_reference_motion
    except ModuleNotFoundError as exc:
        if exc.name != 'scripts':
            raise
        from aheng_editing_model import learned_reference_motion
    attached = {}
    for slot, context in request_input.get('creator_editing_models_by_slot', {}).items():
        if not isinstance(context, dict):
            continue
        sample = str(context.get('editing_reference_sample_id', ''))
        evidence = learned_reference_motion(sample, workspace_root=workspace_root)
        if evidence is None:
            context.pop('measured_reference_motion', None)
            continue
        context['measured_reference_motion'] = evidence
        attached[slot] = evidence
    return attached

def _attach_bound_creator_references(request_input, bound_references):
    try:
        from scripts.aheng_editing_model import creator_editing_training_context
    except ModuleNotFoundError as exc:
        if exc.name != 'scripts':
            raise
        from aheng_editing_model import creator_editing_training_context
    contexts = request_input.setdefault('creator_editing_models_by_slot', {})
    added = {}
    for slot, sample_id in bound_references.items():
        if slot in contexts or not sample_id:
            continue
        context = creator_editing_training_context(str(sample_id))
        if context is not None:
            contexts[slot] = context
            added[slot] = context
    return added

def _picture_catalog(e, slots, artifacts, pool, images):
    pictures, option_to_picture, representatives, physical = ({}, {}, {}, {})
    for slot in slots:
        for row in pool[slot]:
            if row['source_slice_basis'].startswith('REDACTED_4'):
                continue
            key = (row['source_id'].replace('\\', '/').casefold(), row['source_start_us'], row['source_end_us'])
            pid = physical.setdefault(key, f'P{len(physical) + 1}')
            option_to_picture[row['visual_option_id']] = pid
            candidate = artifacts['__joint__']['candidate_catalog'][row['visual_candidate_id']]
            item = _picture_input(e, row, candidate, images)
            item['packaging_candidate_ids_by_slot'] = {slot: [row['visual_candidate_id']]}
            representatives.setdefault(pid, row)
            if pid not in pictures:
                pictures[pid] = item
                continue
            target = pictures[pid]
            candidate_ids = target['packaging_candidate_ids_by_slot'].setdefault(slot, [])
            if row['visual_candidate_id'] not in candidate_ids:
                candidate_ids.append(row['visual_candidate_id'])
                candidate_ids.sort()
            for field in ('observation', 'interval_context'):
                values = {part for value in (target.get(field, ''), item.get(field, '')) for part in value.split('\n') if part}
                if values:
                    target[field] = '\n'.join(sorted(values))
            details = sorted(set(target.get('additional_observations', [])) | set(item.get('additional_observations', [])))
            if details:
                target['additional_observations'] = details
            if target['suggested_crop'] != item['suggested_crop']:
                target['suggested_crop'] = None
            if target.get('food_detail_crop') != item.get('food_detail_crop'):
                target.pop('food_detail_crop', None)
            visibility = {target.get('face_visibility'), item.get('face_visibility')}
            if len(visibility) > 1:
                target['face_visibility'] = 'visible' if 'visible' in visibility else 'unknown'
            if not target['frames']:
                target['frames'] = item['frames']
    return (pictures, option_to_picture, representatives)

def _picture_content(picture):
    result = {key: copy.deepcopy(value) for key, value in picture.items() if key not in {'frames', 'shot_boundary_evidence', 'dense_motion_evidence', 'repair_visible_capacity_us_by_slot', 'repair_capacity_satisfies_by_slot', 'food_detail_crop'}}
    if 'additional_observations' in result:
        result['additional_observations'] = sorted(set(result['additional_observations']))
    for field in ('observation', 'interval_context'):
        if field in result:
            result[field] = '\n'.join(sorted(set(result[field].split('\n'))))
    return result

def compact_response_schema(schema):
    occurrences = {}

    def candidate(node):
        if not isinstance(node, dict):
            return None
        closed_strings = set(node) == {'type', 'enum'} and node['type'] == 'string' and node['enum'] and all((isinstance(value, str) for value in node['enum']))
        if not closed_strings and (not {'type', 'anyOf'} & node.keys()):
            return None
        key = json.dumps(node, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        return key if closed_strings or len(key) >= 180 else None

    def collect(node):
        if isinstance(node, dict):
            key = candidate(node)
            if key is not None:
                occurrences[key] = occurrences.get(key, 0) + 1
            for child in node.values():
                collect(child)
        elif isinstance(node, list):
            for child in node:
                collect(child)
    collect(schema)
    repeated = [key for key, count in occurrences.items() if count > 1]
    if not repeated:
        return copy.deepcopy(schema)
    schema = copy.deepcopy(schema)
    definitions = schema.setdefault('REDACTED_5', {})
    names = {}
    suffix = 1
    for key in repeated:
        while f'shared_schema_{suffix}' in definitions:
            suffix += 1
        names[key] = f'shared_schema_{suffix}'
        suffix += 1

    def replace(node, *, root=False):
        if isinstance(node, dict):
            key = candidate(node)
            if not root and key in names:
                return {'REDACTED_6': f'REDACTED_7{names[key]}'}
            return {key: replace(value) for key, value in node.items()}
        if isinstance(node, list):
            return [replace(value) for value in node]
        return node
    schema = replace(schema)
    definitions = schema['REDACTED_5']
    for key, name in names.items():
        definitions[name] = replace(json.loads(key), root=True)
    return schema

def response_contract(base, request, *, compact):
    sparse = bool(request.get('sparse_annotations_version'))
    fields, definitions = ({}, {'composition': base['output_contract']['REDACTED_5']['composition']})
    for slot, paragraphs in request['script'].items():
        choices = {}
        for paragraph in paragraphs:
            if paragraph['fixed']:
                continue
            sid = paragraph['eligible_set']
            allowed = request['eligible_sets'][sid]
            if not compact:
                definitions[sid] = {'type': 'array', 'REDACTED_8': True, 'items': {'type': 'string', **({'enum': allowed} if allowed else {})}, **({} if allowed else {'maxItems': 0})}
            choices[paragraph['id']] = {'type': 'string', 'minLength': 1} if compact else {'REDACTED_6': f'REDACTED_7{sid}'}
        if choices:
            fields[slot] = {'type': 'object', 'properties': choices, 'required': list(choices), 'REDACTED_9': False}
    pictures = list(request['pictures'])
    picture_id_schema = {'type': 'string', **({'enum': pictures} if pictures else {})}
    definitions['REDACTED_10'] = picture_id_schema
    picture_id = {'REDACTED_6': 'REDACTED_11'}
    framing = {'type': 'array', 'items': {'type': 'object', 'properties': {'picture_id': picture_id, 'composition': {'REDACTED_6': 'REDACTED_12'}}, 'required': ['picture_id', 'composition'], 'REDACTED_9': False}, **({} if pictures else {'maxItems': 0})}
    properties = {'paragraph_matches': {'type': 'object', 'properties': fields, 'required': list(fields), 'REDACTED_9': False}, 'picture_framing': framing}
    required = list(properties)
    context_definitions = {f'context_{slot}': {'type': 'array', 'REDACTED_8': True, 'items': {'type': 'string', 'enum': [p['id'] for p in request['script'][slot]]}} for slot in fields}
    properties['paragraph_context'] = {'type': 'object', 'REDACTED_9': False, 'properties': {slot: {'type': 'object', 'REDACTED_13': {'enum': list(field['properties'])}, 'REDACTED_9': {'REDACTED_6': f'REDACTED_14{slot}'}, **({} if sparse else {'required': list(field['properties'])})} for slot, field in fields.items()}, **({} if sparse else {'required': list(fields)})}
    if request.get('paragraph_context_version'):
        required.append('paragraph_context')
    coverage_defs = {}
    for slot in fields:
        for p in request['script'][slot]:
            if p['fixed']:
                continue
            name = 'coverage' if compact else 'coverage_' + p['eligible_set']
            coverage_defs[name] = {'type': 'array', 'items': {'type': 'object', 'REDACTED_9': False, 'properties': {'subject': {'type': 'string', 'minLength': 1}, 'match_set' if compact else 'picture_ids': {'type': 'string', 'minLength': 1} if compact else {'REDACTED_6': f"REDACTED_7{p['eligible_set']}"}}, 'required': ['subject', 'match_set' if compact else 'picture_ids']}}
    properties['paragraph_coverage'] = {'type': 'object', 'REDACTED_9': False, 'properties': {slot: {'type': 'object', 'REDACTED_9': False, 'properties': {aid: {'REDACTED_6': 'REDACTED_7' + ('coverage' if compact else 'coverage_' + p['eligible_set'])} for p in request['script'][slot] if not p['fixed'] for aid in [p['id']]}, **({} if sparse else {'required': list(field['properties'])})} for slot, field in fields.items()}, **({} if sparse else {'required': list(fields)})}
    if compact:
        for slot, field in fields.items():
            shape = properties['paragraph_coverage']['properties'][slot]
            shape.pop('properties')
            shape['REDACTED_13'] = {'enum': list(field['properties'])}
            shape['REDACTED_9'] = {'REDACTED_6': 'REDACTED_15'}
    if request.get('coverage_version'):
        required.append('paragraph_coverage')
    if compact:
        composition_fields = definitions['composition']['properties']
        delta = {'type': 'object', 'properties': {key: composition_fields[key] for key in ('scale', 'transform_x', 'transform_y')}, 'REDACTED_9': False, 'REDACTED_16': 1}
        definitions = {'REDACTED_10': picture_id_schema, 'framing': {'type': 'object', 'properties': {'subject': composition_fields['subject'], 'face_policy': composition_fields['face_policy'], 'crop': {'anyOf': [{'type': 'string', 'const': 'suggested'}, delta]}}, 'required': ['subject', 'face_policy', 'crop'], 'REDACTED_9': False}}
        properties['picture_framing'] = {'type': 'object', 'properties': {pid: {'REDACTED_6': 'REDACTED_17'} for pid in pictures}, 'REDACTED_9': False}
        properties['match_sets'] = {'type': 'object', 'REDACTED_9': {'type': 'array', 'items': picture_id, 'REDACTED_8': True, **({} if pictures else {'maxItems': 0})}}
        required.append('match_sets')
    packaging = base['output_contract']['properties'].get('slot_packaging')
    if packaging and request.get('packaging'):
        packaging = copy.deepcopy(packaging)
        packaging['properties'] = {s: v for s, v in packaging['properties'].items() if s in request['packaging']}
        packaging['required'] = list(packaging['properties'])
        properties['slot_packaging'] = packaging
        required.append('slot_packaging')
        prefixes = tuple((f'packaging_{slot}_' for slot in packaging['properties']))
        definitions.update({key: copy.deepcopy(value) for key, value in base['output_contract']['REDACTED_5'].items() if key.startswith(prefixes)})
    schema = {'type': 'object', 'REDACTED_5': {**definitions, **context_definitions, **coverage_defs}, 'properties': properties, 'required': required, 'REDACTED_9': False}
    if compact and request.get('response_transport_version') == 2:

        def record(values):
            return {'type': 'object', 'properties': values, 'required': list(values), 'REDACTED_9': False}
        frame = definitions['framing']
        delta['required'] = list(delta['properties'])
        delta.pop('REDACTED_16', None)
        properties['picture_framing'] = {'type': 'array', 'items': record({'picture_id': picture_id, **frame['properties']}), **({} if pictures else {'maxItems': 0})}
        properties['match_sets'] = {'type': 'array', 'items': record({'id': {'type': 'string', 'minLength': 1}, 'picture_ids': {'type': 'array', 'items': picture_id, **({} if pictures else {'maxItems': 0})}})}
        for name, value_name, value_schema in (('paragraph_context', 'context_ids', lambda slot: {'REDACTED_6': f'REDACTED_14{slot}'}), ('paragraph_coverage', 'subjects', lambda slot: {'REDACTED_6': 'REDACTED_15'})):
            properties[name] = record({slot: {'type': 'array', 'items': record({'paragraph_id': {'type': 'string', 'enum': list(field['properties'])}, value_name: value_schema(slot)})} for slot, field in fields.items()})

        def remove_unsupported_uniqueness(node):
            if isinstance(node, dict):
                node.pop('REDACTED_8', None)
                for child in node.values():
                    remove_unsupported_uniqueness(child)
            elif isinstance(node, list):
                for child in node:
                    remove_unsupported_uniqueness(child)
        remove_unsupported_uniqueness(schema)
    schema = compact_response_schema(schema)
    return schema

def _project_unrequested_packaging(returned, request):
    projected = copy.deepcopy(returned)
    if not request.get('packaging'):
        projected.pop('slot_packaging', None)
    return projected

def _framing_only_request(request):
    pending = [row for rows in request.get('script', {}).values() for row in rows if not row.get('fixed')]
    return bool(pending) and (not request.get('packaging')) and all((row.get('framing_only_picture_ids') for row in pending))

def _saved_matching_scope_covers(request, needed):
    offered = {slot: {row['id'] for row in rows if not row.get('fixed')} for slot, rows in request.get('script', {}).items()}
    return all((set(ids) <= offered.get(slot, set()) for slot, ids in needed.items()))

def _framing_source_option_groups(anchor, rows):
    groups = []
    for item in anchor.get('preserved_visible_source_ranges') or []:
        source = str(item['source_id']).replace('\\', '/').casefold()
        groups.append([row for row in rows if row['visual_candidate_id'] == item['visual_candidate_id'] and str(row['source_id']).replace('\\', '/').casefold() == source and (int(row['source_start_us']) <= int(item['source_range_us'][0]) < int(item['source_range_us'][1]) <= int(row['source_end_us']))])
    return groups

def _retain_framing_only_source_matches(returned, request):
    result = copy.deepcopy(returned)
    framed = {row['picture_id'] for row in result.get('picture_framing', [])}
    for slot, paragraphs in request.get('script', {}).items():
        for paragraph in paragraphs:
            if paragraph.get('fixed') or 'framing_only_picture_ids' not in paragraph:
                continue
            ids = paragraph['framing_only_picture_ids']
            allowed = set(request['eligible_sets'][paragraph['eligible_set']])
            if not ids or not set(ids) <= allowed or (not set(ids) <= framed):
                raise ValueError('REDACTED_18')
            aid = paragraph['id']
            result.setdefault('paragraph_matches', {}).setdefault(slot, {})[aid] = list(ids)
            result.setdefault('paragraph_context', {}).setdefault(slot, {})[aid] = []
            result.setdefault('paragraph_coverage', {}).setdefault(slot, {})[aid] = []
    return result

def expand_response(returned, request, base):
    from jsonschema import Draft202012Validator
    fixed_ids = {slot: {row['id'] for row in rows if row.get('fixed')} for slot, rows in request.get('script', {}).items()}
    returned = copy.deepcopy(returned)
    for field in ('paragraph_matches', 'paragraph_context', 'paragraph_coverage'):
        if not isinstance(returned.get(field), dict):
            continue
        for slot, rows in returned[field].items():
            excluded = fixed_ids.get(slot, set())
            if isinstance(rows, dict):
                returned[field][slot] = {key: value for key, value in rows.items() if key not in excluded}
            elif isinstance(rows, list):
                returned[field][slot] = [row for row in rows if row.get('paragraph_id') not in excluded]
    if isinstance(returned.get('match_sets'), list):
        requested_slots = {slot for slot, paragraphs in request.get('script', {}).items() if any((not paragraph.get('fixed') for paragraph in paragraphs))}
        returned = copy.deepcopy(returned)
        for field in ('paragraph_matches', 'paragraph_context', 'paragraph_coverage'):
            if isinstance(returned.get(field), dict):
                returned[field] = {slot: rows for slot, rows in returned[field].items() if slot in requested_slots}
        current_pictures = request.get('pictures', {})
        current_picture_ids = set(current_pictures if isinstance(current_pictures, dict) else [row.get('picture_id') for row in current_pictures if isinstance(row, dict) and row.get('picture_id')])
        if current_picture_ids:
            returned['picture_framing'] = [row for row in returned.get('picture_framing', []) if row.get('picture_id') in current_picture_ids]
            filtered_match_sets = []
            for row in returned.get('match_sets', []):
                current_ids = [picture_id for picture_id in row.get('picture_ids', []) if picture_id in current_picture_ids]
                filtered_match_sets.append({**row, 'picture_ids': current_ids})
            returned['match_sets'] = filtered_match_sets
        contract = copy.deepcopy(response_contract(base, request, compact=True))

        def accept_saved_query_absence(schema):
            if isinstance(schema, dict):
                if 'material_queries' in schema.get('properties', {}):
                    schema['required'] = [key for key in schema.get('required', []) if key != 'material_queries']
                for value in schema.values():
                    accept_saved_query_absence(value)
            elif isinstance(schema, list):
                for value in schema:
                    accept_saved_query_absence(value)
        accept_saved_query_absence(contract)
        errors = list(Draft202012Validator(contract).iter_errors(returned))
        if errors:
            raise ValueError('REDACTED_19' + errors[0].message)

        def keyed(rows, key, value=None):
            result = {}
            for row in rows:
                identity = row[key]
                if identity in result:
                    raise ValueError('REDACTED_20' + identity)
                result[identity] = copy.deepcopy(row[value]) if value else {k: copy.deepcopy(v) for k, v in row.items() if k != key}
            return result
        returned = copy.deepcopy(returned)
        returned['match_sets'] = keyed(returned['match_sets'], 'id', 'picture_ids')
        returned['picture_framing'] = keyed(returned['picture_framing'], 'picture_id')
        for field, value in (('paragraph_context', 'context_ids'), ('paragraph_coverage', 'subjects')):
            returned[field] = {slot: keyed(rows, 'paragraph_id', value) for slot, rows in returned[field].items()}
    request = {key: value for key, value in request.items() if key != 'response_transport_version'}
    compact = 'match_sets' in returned
    schema = response_contract(base, request, compact=compact)
    errors = list(Draft202012Validator(schema).iter_errors(returned))
    if errors:
        raise ValueError('REDACTED_21' + errors[0].message)
    result = copy.deepcopy(returned)
    if compact:
        groups = result.pop('match_sets')
        allowed_by_paragraph = {(slot, paragraph['id']): set(request['eligible_sets'][paragraph['eligible_set']]) for slot, paragraphs in request['script'].items() for paragraph in paragraphs}
        for slot, rows in result['paragraph_matches'].items():
            for aid, name in rows.items():
                allowed = allowed_by_paragraph[slot, aid]
                if name not in groups:
                    demands = result.get('paragraph_coverage', {}).get(slot, {}).get(aid, [])
                    demand_names = [d.get('match_set') for d in demands if isinstance(d, dict)]
                    if demand_names and all((group in groups for group in demand_names)):
                        seen, combined = (set(), [])
                        for group in demand_names:
                            for picture_id in groups[group]:
                                if picture_id in allowed and picture_id not in seen:
                                    seen.add(picture_id)
                                    combined.append(picture_id)
                        rows[aid] = combined
                        continue
                    raise ValueError(f'{slot}/{aid}REDACTED_22{name}')
                rows[aid] = [picture_id for picture_id in groups[name] if picture_id in allowed]
        for slot, rows in result.get('paragraph_coverage', {}).items():
            for aid, demands in rows.items():
                allowed = allowed_by_paragraph[slot, aid]
                for demand in demands:
                    name = demand.pop('match_set')
                    if name not in groups:
                        raise ValueError('REDACTED_23' + name)
                    demand['picture_ids'] = [picture_id for picture_id in groups[name] if picture_id in allowed]
        framing = []
        for pid, decision in result['picture_framing'].items():
            suggestion = request['pictures'][pid].get('suggested_crop')
            crop = {k: suggestion[k] for k in ('scale', 'transform_x', 'transform_y')} if suggestion else {}
            if decision['crop'] == 'suggested':
                if not crop:
                    raise ValueError(f'{pid}REDACTED_24')
            else:
                crop.update(decision['crop'])
            framing.append({'picture_id': pid, 'composition': {**crop, 'subject': decision['subject'], 'face_policy': decision['face_policy']}})
        result['picture_framing'] = framing
    errors = list(Draft202012Validator(response_contract(base, request, compact=False)).iter_errors(result))
    if errors:
        raise ValueError('REDACTED_25' + errors[0].message)
    if request.get('sparse_annotations_version'):
        for field in ('paragraph_context', 'paragraph_coverage'):
            for slot, rows in result['paragraph_matches'].items():
                target = result.setdefault(field, {}).setdefault(slot, {})
                for aid in rows:
                    target.setdefault(aid, [])
    return result

def selection_context(e, slots, artifacts, current, pool):
    catalog = {}
    for slot in slots:
        candidates = {}
        for row in pool[slot]:
            cid = row['visual_candidate_id']
            candidate = candidates.setdefault(cid, {'visual_candidate_id': cid, 'source_ref': e._visual_source_ref(row['source_id']), 'proof_tags': copy.deepcopy(row.get('proof_tags', [])), 'visible_evidence': row.get('visible_evidence', ''), 'canonical_aroll': False, 'regions': []})
            candidate['canonical_aroll'] |= row['source_slice_basis'].startswith('REDACTED_4')
            candidate['regions'].append({'visual_option_id': row['visual_option_id'], 'source_range_us': [row['source_start_us'], row['source_end_us']], 'visible_evidence': row.get('visible_evidence', ''), **({'visible_timeline_ranges_us': copy.deepcopy(row['visible_timeline_ranges_us'])} if 'visible_timeline_ranges_us' in row else {})})
        catalog[slot] = {'semantic_time_anchors': [{key: copy.deepcopy(a[key]) for key in ('anchor_id', 'event_id', 'voice_mode', 'text', 'timeline_start_us', 'timeline_end_us', 'revision_visible_id', 'revision_fast_cut', 'creative_treatment', 'source_window', 'required_visual_candidate_ids') if key in a} for a in artifacts[slot]['semantic_time_anchors']], 'candidates': list(candidates.values()), 'anchor_candidate_ids': {a['anchor_id']: sorted({r['visual_candidate_id'] for r in pool[slot] if a['anchor_id'] in r['semantic_anchor_ids']}) for a in artifacts[slot]['semantic_time_anchors']}}
    shared, sets = e.share_visual_catalog(catalog, {}, {})
    model_input = {**e.visual_selection_shared_input(slots, current['current_text'], current['measured_audio_timeline'], current['current_operation'], current.get('packaging_timing_plans', {})), 'slots': list(slots), 'frame_decode_version': e.FRAME_DECODE_VERSION, 'semantic_observation_policy_version': SEMANTIC_OBSERVATION_POLICY_VERSION, 'visual_image_layout_version': e.VISUAL_OPTION_LAYOUT_VERSION, 'visual_retrieval_contract_version': e.VISUAL_RETRIEVAL_CONTRACT_VERSION, 'visible_shot_contract': e.visible_shot_duration_contract(), 'selection_contract': {'subject_availability': e.VISUAL_SUBJECT_AVAILABILITY}, 'legal_visual_candidate_catalog': catalog, 'shared_visual_candidates': shared, 'candidate_sets': sets}
    schema = e.visual_selection_output_contract(slots, artifacts, pool)
    e.add_visual_packaging_contract(schema, slots, current['current_text'], {}, model_input['packaging_conditions_by_slot'])
    return {'model_input': model_input, 'output_contract': schema}

def _direct_visual_condition_fit(text, candidate):
    observed = 'REDACTED_26'.join(map(str, [candidate.get('visual_statement', ''), candidate.get('visible_evidence', ''), *candidate.get('observed_subjects', []), *candidate.get('observed_actions', []), *candidate.get('observed_scenes', [])]))
    fit = 0
    if re.search('REDACTED_27', str(text)):
        fit += int(bool(re.search('REDACTED_28', observed)))
    if re.search('REDACTED_29', str(text)):
        fit += int(bool(re.search('REDACTED_30', observed)))
    if re.search('REDACTED_31', str(text)):
        same_scene_person = bool(re.search('REDACTED_32', observed)) and bool(re.search('REDACTED_33', observed))
        fit += int(same_scene_person)
        if re.search('REDACTED_34', str(text)) and re.search('REDACTED_34', observed):
            fit += 2
        if re.search('REDACTED_35', str(text)) and re.search('REDACTED_36', observed):
            fit += 2
    return fit

def _complete_direct_binding_support_matches(returned, request, repair_requirements):
    framing = {str(row.get('picture_id', '')): row for row in returned.get('picture_framing', []) if isinstance(row, dict)}
    scripts = {str(slot): {str(row.get('id', '')): row for row in rows if isinstance(row, dict)} for slot, rows in request.get('script', {}).items()}
    effective_requirements = copy.deepcopy(repair_requirements or {})
    runtime_direct_binding_slots = {str(slot) for slot, rows in (repair_requirements or {}).items() if any((isinstance(requirement, dict) and requirement.get('kind') == 'direct_binding_physical_gap' for requirement in rows.values()))}
    for slot, rows in scripts.items():
        for anchor_id, row in rows.items():
            requirement = row.get('repair_requirement')
            if not isinstance(requirement, dict):
                continue
            effective_requirements.setdefault(slot, {}).setdefault(anchor_id, {}).update(copy.deepcopy(requirement))
    direct_binding_slots = runtime_direct_binding_slots | {str(slot) for slot, rows in effective_requirements.items() if any((isinstance(requirement, dict) and requirement.get('kind') == 'direct_binding_physical_gap' for requirement in rows.values()))}
    for slot in direct_binding_slots:
        for anchor_id, row in scripts.get(slot, {}).items():
            if str(row.get('voice', '')) == 'tts' and re.search('REDACTED_37', str(row.get('text', ''))) and (anchor_id in returned.get('paragraph_matches', {}).get(slot, {})):
                effective_requirements.setdefault(slot, {}).setdefault(anchor_id, {'kind': 'direct_binding_physical_gap', 'derived_operational_bridge': True})
    for slot, requirements in effective_requirements.items():
        for anchor_id, requirement in requirements.items():
            if requirement.get('kind') != 'direct_binding_physical_gap':
                continue
            paragraph = scripts.get(str(slot), {}).get(str(anchor_id), {})
            selected = returned.get('paragraph_matches', {}).get(str(slot), {}).get(str(anchor_id), [])
            if not isinstance(selected, list) or not selected:
                continue
            text = str(paragraph.get('text', ''))
            direct_selected = any((_direct_visual_condition_fit(text, {'visual_statement': str(request.get('pictures', {}).get(str(selected_id), {}).get('observation', '')), 'observed_subjects': list(request.get('pictures', {}).get(str(selected_id), {}).get('additional_observations', []))}) > 0 for selected_id in selected))
            operational_field_bridge = bool(str(paragraph.get('voice', '')) == 'tts' and re.search('REDACTED_37', text))
            allow_tts_main_track_bridge = str(paragraph.get('voice', '')) == 'tts' and direct_selected
            eligible = request.get('eligible_sets', {}).get(str(paragraph.get('eligible_set', '')), [])
            for picture_id in eligible:
                picture_id = str(picture_id)
                picture = request.get('pictures', {}).get(picture_id, {})
                observed = {'visual_statement': str(picture.get('observation', '')), 'observed_subjects': list(picture.get('additional_observations', []))}
                direct_fit = _direct_visual_condition_fit(text, observed)
                main_track_environment = allow_tts_main_track_bridge and bool(re.search('REDACTED_38', str(picture.get('observation', ''))))
                if direct_fit <= 0 and (not main_track_environment) and (not operational_field_bridge):
                    continue
                if picture_id not in selected:
                    selected.append(picture_id)
                if picture_id in framing:
                    continue
                crop = picture.get('suggested_crop')
                if not isinstance(crop, dict) or not {'scale', 'transform_x', 'transform_y'} <= set(crop):
                    crop = {'scale': 1, 'transform_x': 0, 'transform_y': 0}
                row = {'picture_id': picture_id, 'composition': {**{key: crop[key] for key in ('scale', 'transform_x', 'transform_y')}, 'subject': 'current_store_identity_or_environment' if operational_field_bridge else 'question_answer_or_real_reaction', 'face_policy': 'forbid' if operational_field_bridge else 'allow'}}
                returned.setdefault('picture_framing', []).append(row)
                framing[picture_id] = row
            if operational_field_bridge:
                fresh_carriers = [str(picture_id) for picture_id in eligible if str(picture_id) in selected]
                selected[:] = [*fresh_carriers, *(picture_id for picture_id in selected if picture_id not in set(fresh_carriers))]
    return returned

def observation_pool(e, slots, artifacts, pool, needed, repair_requirements=None, food_action_majority=False):
    try:
        from .aheng_visual_repetition import uncovered_ranges
    except ImportError:
        from aheng_visual_repetition import uncovered_ranges
    contract = e.visible_shot_duration_contract()
    maximum = int(contract['target_max_us'])
    offered_ranges, used_sources = (set(), {})
    for slot in slots:
        anchors = artifacts[slot]['semantic_time_anchors']
        context = {a['event_id']: ''.join((x['text'] for x in anchors if x['event_id'] == a['event_id'])) for a in anchors}
        for anchor in anchors:
            aid = anchor['anchor_id']
            required_candidate_ids = {str(value) for value in anchor.get('required_visual_candidate_ids', []) if str(value)}
            if aid not in needed[slot]:
                continue
            if anchor.get('preserved_visible_source_ranges'):
                source_groups = _framing_source_option_groups(anchor, pool[slot])
                if any((not group for group in source_groups)):
                    raise e.StageContractError(f'{slot}/{aid}REDACTED_39')
                for group in source_groups:
                    for row in group:
                        offered_ranges.add((str(row['source_id']).replace('\\', '/').casefold(), row['source_start_us'], row['source_end_us']))
                continue
            minimum_visible = int(contract['hard_min_us'])
            repair_requirement = (repair_requirements or {}).get(slot, {}).get(aid, {})
            required_content_class = str(repair_requirement.get('required_broll_content_class', '')).strip()
            semantic_review_sources = set()
            if repair_requirement.get('kind') == 'semantic_review':
                event_id = str(anchor.get('event_id', '')).strip()
                semantic_review_sources = {str(carrier.get('source_id', '')).replace('\\', '/').casefold() for carrier in artifacts[slot].get('canonical_lower_track', []) if carrier.get('carrier_kind') == 'original_event_carrier' and event_id and (event_id in {str(value).strip() for value in carrier.get('audio_event_ids', [])})}
            rows = [r for r in pool[slot] if aid in r['semantic_anchor_ids'] and (not r['source_slice_basis'].startswith('REDACTED_4')) and _matches_required_broll_content_class(r, required_content_class)]
            if repair_requirement.get('kind') == 'direct_binding_physical_gap':
                rows = [r for r in pool[slot] if not r['source_slice_basis'].startswith('REDACTED_4') and _matches_required_broll_content_class(r, required_content_class)]
            if food_action_majority and str(anchor.get('voice_mode', '')) != 'original' and (repair_requirement.get('kind') != 'direct_binding_physical_gap'):
                rows = [r for r in pool[slot] if not r['source_slice_basis'].startswith('REDACTED_4') and _matches_required_broll_content_class(r, 'food_or_dish_action')]
            if repair_requirement.get('kind') == 'semantic_review' and (not rows):
                rows = [r for r in pool[slot] if not r['source_slice_basis'].startswith('REDACTED_4') and _matches_required_broll_content_class(r, required_content_class)]
            if anchor.get('voice_mode') == 'silent':
                rows = [row for row in rows if aid in row['semantic_anchor_ids']]
            required_repair_duration_us = int(repair_requirement.get('required_duration_us', 0) or 0)
            maximum_repair_play_count = int(repair_requirement.get('maximum_play_count', 0) or 0)
            if repair_requirement.get('capacity_proof') == 'approved_play_count_visible_upper_bound' and maximum_repair_play_count == 1 and (required_repair_duration_us > 0):
                capacity_ready_rows = [row for row in rows if e.picture_display_capacity_us(int(row['source_end_us']) - int(row['source_start_us'])) >= required_repair_duration_us]
                if capacity_ready_rows:
                    rows = capacity_ready_rows

            def rank(row):
                candidate = artifacts['__joint__']['candidate_catalog'][row['visual_candidate_id']]
                observed = {**candidate, **row}
                location_language = any((term in anchor['text'] for term in ('REDACTED_40', 'REDACTED_41', 'REDACTED_42', 'REDACTED_43', 'REDACTED_44', 'REDACTED_45')))
                observed_location = any((term in str(candidate.get('visual_statement', '')) for term in ('REDACTED_40', 'REDACTED_41', 'REDACTED_42', 'REDACTED_46', 'REDACTED_47', 'REDACTED_48')))
                store_identity = candidate.get('store_identity_review') or {}
                storefront_proof = bool('proof' in candidate.get('allowed_roles', []) and store_identity.get('evidence_type') == 'storefront_sign' and str(store_identity.get('visible_store_name', '')).strip())
                location_fit = int(location_language and observed_location and (str(row.get('broll_content_class', '')) == 'explicit_environment_bridge' or storefront_proof))
                condition_fit = _direct_visual_condition_fit(anchor['text'], observed) if repair_requirement.get('kind') == 'direct_binding_physical_gap' else 0
                food_detail_rank = (len(e.observed_named_food_matches(anchor['text'], observed)), int(row.get('broll_content_class') == 'food_or_dish_action' and candidate.get('face_visibility') == 'not_visible_in_observation')) if food_action_majority else ()
                return ((condition_fit, *food_detail_rank), e._anchor_candidate_binding_rank(anchor['text'], observed), (location_fit,), e._anchor_candidate_binding_rank(context[anchor['event_id']], observed))
            ranks = {r['visual_option_id']: rank(r) for r in rows}
            repair_candidate_ids = set(repair_requirement.get('visual_candidate_ids', []))
            occupied_repair_sources = {str(occupied.get('source_id', '')).replace('\\', '/').casefold() for occupied in repair_requirement.get('occupied_source_ranges', []) if isinstance(occupied, dict) and occupied.get('source_id')}
            entire_source_exclusions = {str(occupied.get('source_id', '')).replace('\\', '/').casefold() for occupied in repair_requirement.get('occupied_source_ranges', []) if isinstance(occupied, dict) and occupied.get('source_id') and (occupied.get('exclusion_scope') == 'entire_source')}
            if entire_source_exclusions:
                fresh_source_rows = [row for row in rows if row['source_id'].replace('\\', '/').casefold() not in entire_source_exclusions]
                if fresh_source_rows:
                    rows = fresh_source_rows
            repair_classes = {str(r.get('broll_content_class', '')) for r in rows if r['visual_candidate_id'] in repair_candidate_ids and r.get('broll_content_class')} if repair_requirement.get('kind') == 'direct_binding_physical_gap' else set()
            if repair_classes:
                ranks = {r['visual_option_id']: ((int(r.get('broll_content_class') in repair_classes),), *ranks[r['visual_option_id']]) for r in rows}
            revision = artifacts[slot].get('visual_revision') or {}
            review_text = str((revision.get('target') or {}).get('reason', ''))
            mentioned_candidate_ids = {str(row['visual_candidate_id']) for row in rows if re.search('REDACTED_49' + re.escape(str(row['visual_candidate_id'])) + 'REDACTED_50', review_text)}
            rows.sort(key=lambda r: (0 if str(r.get('visual_candidate_id', '')) in required_candidate_ids else 1, 0 if required_repair_duration_us <= 0 or e.picture_display_capacity_us(int(r['source_end_us']) - int(r['source_start_us'])) >= required_repair_duration_us else 1, 0 if r['source_id'].replace('\\', '/').casefold() in semantic_review_sources else 1, 0 if r['source_id'].replace('\\', '/').casefold() not in occupied_repair_sources else 1, tuple((-v for group in ranks[r['visual_option_id']] for v in group)), r['source_end_us'] - r['source_start_us'] > maximum, used_sources.get(r['source_id'], 0), r['source_end_us'] - r['source_start_us'], r['visual_option_id']))
            runs = max(1, (anchor['timeline_end_us'] - anchor['timeline_start_us'] + maximum - 1) // maximum)
            limit = runs * MATCH_ALTERNATIVES_PER_RUN
            if repair_requirement:
                limit = max(limit, runs * REPAIR_ALTERNATIVES_PER_RUN)
            chosen, deferred, chosen_sources, ranges = ([], [], set(), [])
            for row in rows:
                source = row['source_id'].replace('\\', '/').casefold()
                fresh = uncovered_ranges(row['source_start_us'], row['source_end_us'], [(a, b) for old_source, a, b in ranges if source == old_source])
                from scripts.aheng_visual_revision import preserved_playback_capacity_us
                if not any((max(e.picture_display_capacity_us(b - a), preserved_playback_capacity_us(anchor, row['source_id'], row['visual_candidate_id'], a, b)) >= minimum_visible for a, b in fresh)):
                    continue
                ranges.append((source, row['source_start_us'], row['source_end_us']))
                if source in chosen_sources:
                    deferred.append(row)
                    continue
                chosen.append(row)
                chosen_sources.add(source)
                if len(chosen) == limit:
                    break
            chosen.extend(deferred[:max(0, limit - len(chosen))])
            if repair_requirement.get('kind') == 'direct_binding_physical_gap':
                chosen_option_ids = {row['visual_option_id'] for row in chosen}
                alias_sources = set()
                for row in rows:
                    source = row['source_id'].replace('\\', '/').casefold()
                    if source not in chosen_sources or source in alias_sources or row['visual_option_id'] in chosen_option_ids:
                        continue
                    chosen.append(row)
                    chosen_option_ids.add(row['visual_option_id'])
                    alias_sources.add(source)
            chosen_option_ids = {r['visual_option_id'] for r in chosen}
            for row in rows:
                if row['visual_candidate_id'] not in mentioned_candidate_ids or row['visual_option_id'] in chosen_option_ids:
                    continue
                source = row['source_id'].replace('\\', '/').casefold()
                fresh = uncovered_ranges(row['source_start_us'], row['source_end_us'], [(a, b) for old_source, a, b in ranges if source == old_source])
                if not any((max(e.picture_display_capacity_us(b - a), preserved_playback_capacity_us(anchor, row['source_id'], row['visual_candidate_id'], a, b)) >= minimum_visible for a, b in fresh)):
                    continue
                chosen.append(row)
                chosen_option_ids.add(row['visual_option_id'])
                ranges.append((source, row['source_start_us'], row['source_end_us']))
            if repair_requirement.get('kind') == 'direct_binding_physical_gap':
                repair_sources = {r['source_id'].replace('\\', '/').casefold() for r in rows if r['visual_candidate_id'] in repair_candidate_ids}
                chosen_option_ids = {r['visual_option_id'] for r in chosen}
                same_source_alternatives = [r for r in rows if r['source_id'].replace('\\', '/').casefold() in repair_sources and r['visual_option_id'] not in chosen_option_ids]
                chosen.extend(same_source_alternatives[:REPAIR_ALTERNATIVES_PER_RUN])
            for row in chosen:
                offered_ranges.add((row['source_id'].replace('\\', '/').casefold(), row['source_start_us'], row['source_end_us']))
                used_sources[row['source_id']] = used_sources.get(row['source_id'], 0) + 1
    return {slot: [row for row in pool[slot] if not row['source_slice_basis'].startswith('REDACTED_4') and (row['source_id'].replace('\\', '/').casefold(), row['source_start_us'], row['source_end_us']) in offered_ranges] for slot in slots}

def _project_repair_anchor_eligibility(offered_pool, repair_requirements, artifacts=None):
    for slot, anchors in (repair_requirements or {}).items():
        for anchor_id, requirement in anchors.items():
            if any((anchor.get('anchor_id') == anchor_id and anchor.get('voice_mode') == 'silent' for anchor in (artifacts or {}).get(slot, {}).get('semantic_time_anchors', []))):
                continue
            if requirement.get('kind') not in {'semantic_review', 'direct_binding_physical_gap'}:
                continue
            required_class = str(requirement.get('required_broll_content_class', '')).strip()
            for row in offered_pool.get(slot, []):
                if _matches_required_broll_content_class(row, required_class) and anchor_id not in row.get('semantic_anchor_ids', []):
                    row.setdefault('semantic_anchor_ids', []).append(anchor_id)

def _exclude_rejected_visual_options(offered_pool, rejections):
    for slot, rejection in rejections.items():
        if rejection.get('scope_kind') != 'uncommitted_visual_options':
            continue
        excluded = {str(option_id) for option_id in rejection.get('visual_option_ids', []) if str(option_id)}
        if excluded:
            offered_pool[slot] = [row for row in offered_pool.get(slot, []) if str(row.get('visual_option_id', '')) not in excluded]

def _deduplicate_creator_editing_models_for_request(models_by_slot):
    bindings = {}
    pools = {}
    for slot, source in (models_by_slot or {}).items():
        context = copy.deepcopy(source)
        timelines = context.pop('complete_observed_timelines', [])
        if context.get('reference_binding_method') == 'system_goal_selection':
            from scripts.aheng_editing_model import _system_binding
            goal = context.get('creative_goal', {})
            if len(timelines) != 1 or context['selection_scope']['slot'] != slot or goal.get('main_reference_id') != timelines[0]['sample_id'] or (goal.get('selected_work') != _system_binding(context, timelines[0])):
                raise ValueError('REDACTED_51')
        elif not context.get('registered_reference'):
            timelines = []
            context['creator_ids'] = []
            context.pop('editing_reference_sample_id', None)
            goal = context.get('creative_goal')
            if isinstance(goal, dict):
                goal.pop('main_reference_id', None)
                goal.pop('technique_reference_ids', None)
            context['reference_binding_method'] = 'current_work_goal_selection_without_online_reference' if goal else 'current_work_without_online_reference'
        encoded = json.dumps(timelines, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
        pool_id = str(context.get('editing_model_id') or 'creator_editing_model') + '-' + hashlib.sha256(encoded.encode('utf-8')).hexdigest()[:16]
        existing = pools.get(pool_id)
        if existing is not None and existing != timelines:
            raise ValueError('REDACTED_52')
        pools[pool_id] = timelines
        context['complete_observed_timeline_pool_id'] = pool_id
        bindings[slot] = context
    return (bindings, pools)

def _restore_registered_reference_timelines(context, pools):
    if 'complete_observed_timelines' in context:
        return context
    if context.get('registered_reference') or context.get('reference_binding_method') == 'system_goal_selection':
        pool_id = context.get('complete_observed_timeline_pool_id')
        context['complete_observed_timelines'] = copy.deepcopy(pools.get(pool_id, []))
    else:
        context['complete_observed_timelines'] = []
    return context

def _visual_review_input(paragraphs, rejections):
    reviews = {}
    for slot, rows in paragraphs.items():
        rejection = (rejections or {}).get(slot, {})
        reason = str(rejection.get('reason', '')).strip()
        requested = set(rejection.get('anchor_ids', []))
        targets = [row['id'] for row in rows if not row['fixed'] and (not requested or row['id'] in requested)]
        if reason and targets:
            reviews[slot] = {'paragraph_ids': targets, 'reason': reason, 'source': str(rejection.get('source', ''))}
    return reviews

def matching_request(e, slots, artifacts, current, pool, images, fixed, *, context=None, fixed_packaging=None, semantic_fixed=None, repair_requirements=None, visual_reviews=None):
    try:
        from scripts.aheng_editing_model import SHOT_TASKS
    except ImportError:
        from aheng_editing_model import SHOT_TASKS
    base = copy.deepcopy(context) if context is not None else selection_context(e, slots, artifacts, current, pool)
    base['output_contract']['properties'].pop('slot_packaging', None)
    base['output_contract']['required'] = [k for k in base['output_contract']['required'] if k != 'slot_packaging']
    e.add_visual_packaging_contract(base['output_contract'], slots, current['current_text'], fixed_packaging or {}, base['model_input']['packaging_conditions_by_slot'])
    pictures, option_to_picture, _ = _picture_catalog(e, slots, artifacts, pool, images)
    food_action_majority = _food_action_majority_requested(base['model_input']['current_visual_requirement'])
    paragraphs = {}
    eligible_sets = {}
    set_ids = {}
    pending_pictures = set()
    for slot in slots:
        paragraphs[slot] = []
        for anchor in artifacts[slot]['semantic_time_anchors']:
            aid = anchor['anchor_id']
            repair_requirement = copy.deepcopy((repair_requirements or {}).get(slot, {}).get(aid, {}))
            required_content_class = str(repair_requirement.get('required_broll_content_class', '')).strip()
            allowed = sorted(set((option_to_picture[row['visual_option_id']] for row in pool[slot] if aid in row['semantic_anchor_ids'] and row['visual_option_id'] in option_to_picture and _matches_required_broll_content_class(row, required_content_class))), key=lambda pid: int(pid[1:]))
            if repair_requirement.get('kind') == 'semantic_review' and (not allowed):
                allowed = sorted(set((option_to_picture[row['visual_option_id']] for row in pool[slot] if row['visual_option_id'] in option_to_picture and _matches_required_broll_content_class(row, required_content_class))), key=lambda pid: int(pid[1:]))
            if food_action_majority and str(anchor.get('voice_mode', '')) != 'original':
                allowed = sorted(set(allowed) | {option_to_picture[row['visual_option_id']] for row in pool[slot] if row['visual_option_id'] in option_to_picture and _matches_required_broll_content_class(row, 'food_or_dish_action')}, key=lambda pid: int(pid[1:]))
            if repair_requirement.get('capacity_proof') in {'approved_play_count_visible_upper_bound', 'approved_source_union_visible_upper_bound'}:
                capacity_by_picture = {}
                for row in pool[slot]:
                    option_id = row.get('visual_option_id')
                    if option_id not in option_to_picture:
                        continue
                    picture_id = option_to_picture[option_id]
                    if picture_id not in allowed:
                        continue
                    capacity_by_picture[picture_id] = max(int(capacity_by_picture.get(picture_id, 0)), int(e.picture_display_capacity_us(int(row['source_end_us']) - int(row['source_start_us']))))
                for picture_id, capacity_us in capacity_by_picture.items():
                    pictures[picture_id].setdefault('repair_visible_capacity_us_by_slot', {})[slot] = capacity_us
                    pictures[picture_id].setdefault('repair_capacity_satisfies_by_slot', {})[slot] = capacity_us >= int(repair_requirement.get('required_duration_us', 0) or 0)
            set_id = set_ids.setdefault(tuple(allowed), f'S{len(set_ids) + 1}')
            eligible_sets.setdefault(set_id, allowed)
            paragraph = {'id': aid, 'text': anchor['text'], **({'creative_treatment': copy.deepcopy(anchor['creative_treatment'])} if anchor.get('creative_treatment') else {}), **({'source_window': copy.deepcopy(anchor['source_window'])} if anchor.get('source_window') else {}), 'voice': anchor.get('voice_mode'), 'eligible_set': set_id, 'fixed': aid in fixed.get(slot, {}) or aid in (semantic_fixed or {}).get(slot, {}) or (not allowed and anchor.get('voice_mode') == 'original')}
            required_candidate_ids = {str(value) for value in anchor.get('required_visual_candidate_ids', []) if str(value)}
            required_picture_ids = sorted({option_to_picture[row['visual_option_id']] for row in pool[slot] if row.get('visual_candidate_id') in required_candidate_ids and aid in row.get('semantic_anchor_ids', []) and (row['visual_option_id'] in option_to_picture)}, key=lambda pid: int(pid[1:]))
            if required_picture_ids:
                paragraph['required_picture_ids'] = required_picture_ids
            preserved = anchor.get('preserved_visible_source_ranges') or []
            if preserved and (not paragraph['fixed']):
                source_groups = _framing_source_option_groups(anchor, pool[slot])
                if any((not any((row['visual_option_id'] in option_to_picture for row in group)) for group in source_groups)):
                    raise e.StageContractError(f'{slot}/{aid}REDACTED_53')
                framing_ids = sorted({option_to_picture[row['visual_option_id']] for group in source_groups for row in group if row['visual_option_id'] in option_to_picture}, key=lambda pid: int(pid[1:]))
                paragraph['framing_only_picture_ids'] = framing_ids
                allowed = sorted(set(allowed) | set(framing_ids), key=lambda pid: int(pid[1:]))
                set_id = set_ids.setdefault(tuple(allowed), f'S{len(set_ids) + 1}')
                eligible_sets.setdefault(set_id, allowed)
                paragraph['eligible_set'] = set_id
            if repair_requirement:
                paragraph['repair_requirement'] = repair_requirement
            paragraphs[slot].append(paragraph)
            if not paragraphs[slot][-1]['fixed']:
                pending_pictures.update(allowed)
    pictures = {pid: picture for pid, picture in pictures.items() if pid in pending_pictures}
    creator_model_bindings, creator_model_pools = _deduplicate_creator_editing_models_for_request(base['model_input'].get('creator_editing_models_by_slot', {}))
    payload = {'script': paragraphs, 'semantic_observation_policy_version': SEMANTIC_OBSERVATION_POLICY_VERSION, 'paragraph_context_version': 1, 'coverage_version': 1, 'sparse_annotations_version': 1, 'response_transport_version': 2, 'food_action_majority_matching_version': FOOD_ACTION_MAJORITY_MATCHING_VERSION if food_action_majority else 0, 'pictures': pictures, 'eligible_sets': eligible_sets, 'expression_sound_usage_reference': base['model_input'].get('expression_sound_usage_reference', {}), 'creator_editing_models_by_slot': creator_model_bindings, 'creator_editing_model_timeline_pools': creator_model_pools, 'creator_editing_rule': base['model_input'].get('creator_editing_rule', ''), 'shot_task_definitions': copy.deepcopy(SHOT_TASKS), 'visual_requirement': base['model_input']['current_visual_requirement'], 'user_requirements': copy.deepcopy(base['model_input'].get('user_requirements', {})), 'packaging': {s: row for s, row in base['model_input'].get('packaging_conditions_by_slot', {}).items() if s not in (fixed_packaging or {})}, 'task': 'REDACTED_54' + ('REDACTED_55' if food_action_majority else '')}
    reviews = _visual_review_input(paragraphs, visual_reviews)
    if reviews:
        payload['visual_reviews'] = reviews
        payload['task'] += 'REDACTED_56'
    return (base, response_contract(base, payload, compact=True), payload, option_to_picture)

def _slot_requirement(requirement, slot):
    result = copy.deepcopy(requirement)
    if 'visual_revision_scope' in result:
        result['visual_revision_scope'] = {slot: result['visual_revision_scope'][slot]} if slot in result['visual_revision_scope'] else {}
    return result

def _paragraphs(request, slot):
    return [{'id': p['id'], 'text': p['text'], 'voice': p.get('voice')} for p in request['script'].get(slot, [])]

def _pack_semantics(paragraphs):
    groups, rows = ({}, copy.deepcopy(paragraphs))
    for matches in rows.values():
        for approval in matches.values():
            pictures = approval.pop('pictures')
            key = _identity(pictures)
            groups.setdefault(key, pictures)
            approval['picture_set'] = key
    return {'paragraphs': rows, 'picture_sets': groups}

def _unpack_semantics(value):
    if 'paragraphs' not in value:
        return copy.deepcopy(value)
    rows = copy.deepcopy(value['paragraphs'])
    for matches in rows.values():
        for approval in matches.values():
            approval['pictures'] = copy.deepcopy(value['picture_sets'][approval.pop('picture_set')])
    return rows

def _evidence(e, row, sources, picture, frame_version=None):
    return _identity({'source': sources['sources'].get(e._visual_source_ref(row['source_id'])), 'range': [row['source_start_us'], row['source_end_us']], 'picture': _picture_content(picture), 'frame_decode_version': e.FRAME_DECODE_VERSION if frame_version is None else frame_version})

def _picture_evidence(e, slots, pool, artifacts, sources):
    pictures, mapping, representatives = _picture_catalog(e, slots, artifacts, pool, {})
    signatures = {pid: _evidence(e, row, sources, pictures[pid]) for pid, row in representatives.items()}
    return {oid: signatures[pid] for oid, pid in mapping.items()}

def _paired_picture_evidence(e, saved, record):
    request = saved.get('request_input', {})
    paired = optional_saved_object(record, 'pending_arrangement_input') or optional_saved_object(record, 'arrangement_input')
    sources = paired.get('source_identities')
    if not sources:
        return None
    result = {}
    frame_version = (paired.get('semantic_request') or record.get('semantic_request', {})).get('frame_decode_version', 0)
    for rows in paired.get('binding_options', {}).values():
        for row in rows:
            pid = saved.get('option_to_picture', {}).get(row['visual_option_id'])
            if pid in request.get('pictures', {}):
                result.setdefault(pid, _evidence(e, row, sources, request['pictures'][pid], frame_version))
    return result if set(result) == set(request.get('pictures', {})) else None

def _shot_framing_task(paragraph):
    treatment = copy.deepcopy(paragraph.get('creative_treatment') or {})
    treatment.pop('text', None)
    return {'text': paragraph.get('text'), 'voice': paragraph.get('voice', paragraph.get('voice_mode')), 'creative_treatment': treatment, 'source_window': paragraph.get('source_window')}

def _framing_input_identity(request, slot, anchor_id):
    paragraph = next((row for row in request.get('script', {}).get(slot, []) if row.get('id') == anchor_id), None)
    if paragraph is None:
        return None
    paragraph = copy.deepcopy(paragraph)
    for field in ('eligible_set', 'required_picture_ids', 'fixed'):
        paragraph.pop(field, None)
    if isinstance(paragraph.get('creative_treatment'), dict):
        paragraph['creative_treatment'].pop('text', None)
    reference = request.get('creator_editing_models_by_slot', {}).get(slot, {})
    return _identity({'paragraph': paragraph, 'requirement': _slot_requirement(request.get('visual_requirement', {}), slot), 'user_requirements': {key: {field: value for field, value in row.items() if field != 'scope_slots'} for key, row in request.get('user_requirements', {}).items() if not row.get('scope_slots') or slot in row['scope_slots']}, 'reference': reference, 'reference_timeline': request.get('creator_editing_model_timeline_pools', {}).get(reference.get('complete_observed_timeline_pool_id'))})

def _retained_picture_framing(e, saved, previous, request, rejections, *, previous_operation_id, operation_id):
    if not operation_id or previous_operation_id != operation_id:
        return {}
    prior_request = saved.get('request_input', {})
    retained = {}
    for slot, rows in previous.items():
        for aid, approval in rows.items():
            if e._visual_anchor_rejected(rejections, slot, aid) and rejections.get(slot) != saved.get('reviewed_rejections', {}).get(slot):
                continue
            prior_identity = approval.get('framing_input_identity')
            if prior_identity is None:
                prior_row = next((row for row in prior_request.get('script', {}).get(slot, []) if row.get('id') == aid and row.get('fixed') is False), None)
                if prior_row is None:
                    continue
                prior_identity = _framing_input_identity(prior_request, slot, aid)
            if prior_identity and prior_identity == _framing_input_identity(request, slot, aid):
                retained.setdefault(slot, {})[aid] = copy.deepcopy(approval['pictures'])
    return retained

def _apply_retained_picture_framing(approvals, retained):
    for slot, rows in approvals.items():
        for aid, approval in rows.items():
            for signature, composition in retained.get(slot, {}).get(aid, {}).items():
                if signature in approval['pictures']:
                    approval['pictures'][signature] = copy.deepcopy(composition)

def _capture_semantics(e, expanded, request, option_map, pool, artifacts, sources, *, frame_version=None, known_context=None):
    pictures = {}
    for rows in pool.values():
        for row in rows:
            pid = option_map.get(row['visual_option_id'])
            if pid and pid in request['pictures']:
                pictures.setdefault(pid, _evidence(e, row, sources, request['pictures'][pid], frame_version))
    crops = {r['picture_id']: r['composition'] for r in expanded['picture_framing']}
    result = {}
    for slot, matches in expanded['paragraph_matches'].items():
        script = _paragraphs(request, slot)
        all_ids = {p['id'] for p in script}
        graph = {aid: row['context_ids'] for aid, row in (known_context or {}).get(slot, {}).items()}
        graph.update(expanded.get('paragraph_context', {}).get(slot, {}))
        for aid, paragraph_ids in matches.items():
            dependencies = expanded.get('paragraph_context', {}).get(slot, {}).get(aid)
            coverage = expanded.get('paragraph_coverage', {}).get(slot, {}).get(aid)
            ids = list(dict.fromkeys([*paragraph_ids, *(pid for demand in coverage or [] for pid in demand['picture_ids'])]))
            context_ids, pending = ({aid}, list(dependencies or []))
            while pending:
                reference = pending.pop()
                if reference in context_ids:
                    continue
                context_ids.add(reference)
                ancestors = graph.get(reference)
                pending.extend((all_ids if ancestors is None else set(ancestors)) - context_ids)
            context = script if dependencies is None else [p for p in script if p['id'] in context_ids]
            if any((pid not in crops or pid not in pictures for pid in ids)):
                raise e.StageContractError('REDACTED_57')
            result.setdefault(slot, {})[aid] = {'context': context, 'context_ids': None if dependencies is None else [p['id'] for p in context], 'framing_input_identity': _framing_input_identity(request, slot, aid), 'framing_task': _shot_framing_task(next((row for row in request['script'][slot] if row['id'] == aid))), 'requirement': _slot_requirement(request['visual_requirement'], slot), **({'user_requirements': copy.deepcopy(request['user_requirements'])} if 'user_requirements' in request else {}), 'observation_policy_version': int(request.get('semantic_observation_policy_version', 0)), 'food_action_majority_matching_version': int(request.get('food_action_majority_matching_version', 0)), 'paragraph_pictures': [pictures[pid] for pid in paragraph_ids], **({'picture_priority_version': 1} if request.get('picture_priority_version') == 1 else {}), 'coverage': None if coverage is None else [{'subject': demand['subject'], 'pictures': [pictures[pid] for pid in demand['picture_ids']]} for demand in coverage], 'pictures': {pictures[pid]: copy.deepcopy(crops[pid]) for pid in ids}}
    return result

def _merge_direct_binding_repair_approval(previous, current):
    merged = copy.deepcopy(current)
    merged['pictures'] = {**copy.deepcopy(previous.get('pictures', {})), **copy.deepcopy(current.get('pictures', {}))}
    picture_orders = (current, previous) if current.get('picture_priority_version') == 1 else (previous, current)
    merged['paragraph_pictures'] = list(dict.fromkeys((picture for item in picture_orders for picture in item.get('paragraph_pictures', []))))
    previous_coverage = previous.get('coverage')
    current_coverage = current.get('coverage')
    if previous_coverage is None or current_coverage is None:
        merged['coverage'] = copy.deepcopy(current_coverage) if current_coverage is not None else copy.deepcopy(previous_coverage)
    else:
        coverage = {}
        for demand in [*previous_coverage, *current_coverage]:
            subject = str(demand.get('subject', ''))
            row = coverage.setdefault(subject, {'subject': subject, 'pictures': []})
            row['pictures'] = list(dict.fromkeys([*row['pictures'], *demand.get('pictures', [])]))
        merged['coverage'] = list(coverage.values())
    return merged

def _normalize_reuse_picture_evidence(e, approved, saved, old, sources):
    request = saved.get('request_input', {})
    paired = optional_saved_object(old, 'pending_arrangement_input') or optional_saved_object(old, 'arrangement_input')
    prior_sources = (paired.get('source_identities') or {}).get('sources', {})
    current_sources = sources.get('sources', {})
    version = (paired.get('semantic_request') or old.get('semantic_request', {})).get('frame_decode_version', 0)
    aliases = {}
    for rows in paired.get('binding_options', {}).values():
        for row in rows:
            ref = e._visual_source_ref(row['source_id'])
            if ref not in prior_sources or current_sources.get(ref) != prior_sources[ref]:
                continue
            pid = saved.get('option_to_picture', {}).get(row['visual_option_id'])
            picture = request.get('pictures', {}).get(pid)
            if picture is None:
                continue
            legacy_picture = _picture_content(picture)
            for field in ('repair_visible_capacity_us_by_slot', 'repair_capacity_satisfies_by_slot'):
                if field in picture:
                    legacy_picture[field] = copy.deepcopy(picture[field])
            legacy = _identity({'source': prior_sources[ref], 'range': [row['source_start_us'], row['source_end_us']], 'picture': legacy_picture, 'frame_decode_version': version})
            aliases[legacy] = _evidence(e, row, sources, picture, version)
    for rows in approved.values():
        for approval in rows.values():
            approval['pictures'] = {aliases.get(key, key): value for key, value in approval['pictures'].items()}
            approval['paragraph_pictures'] = list(dict.fromkeys((aliases.get(key, key) for key in approval.get('paragraph_pictures', []))))
            for demand in approval.get('coverage') or []:
                demand['pictures'] = list(dict.fromkeys((aliases.get(key, key) for key in demand['pictures'])))
    return approved

def _reusable_semantics(e, saved, old, slots, pool, artifacts, sources, base, rejections, *, evidence=None):
    approved = saved.get('resolved_semantics')
    if saved.get('evidence_contract') != 3 and saved.get('raw_result'):
        approved = None
    if approved is not None:
        approved = _unpack_semantics(approved)
    if approved is None and saved.get('raw_result'):
        paired = optional_saved_object(old, 'pending_arrangement_input') or optional_saved_object(old, 'arrangement_input')
        if paired.get('visual_options') and paired.get('source_identities'):
            semantic_base = copy.deepcopy(base)
            semantic_base['output_contract']['properties'].pop('slot_packaging', None)
            semantic_raw = {k: v for k, v in saved['raw_result'].items() if k != 'slot_packaging'}
            expanded = expand_response(semantic_raw, saved['request_input'], semantic_base)
            approved = _unpack_semantics(saved.get('retained_semantics', {}))
            recovered = _capture_semantics(e, expanded, saved['request_input'], saved['option_to_picture'], paired['binding_options'], paired['visual_options'], paired['source_identities'], frame_version=(paired.get('semantic_request') or old.get('semantic_request', {})).get('frame_decode_version', 0))
            for slot, rows in recovered.items():
                approved.setdefault(slot, {}).update(rows)
    approved = _normalize_reuse_picture_evidence(e, approved or {}, saved, old, sources)
    retained = {}
    eligible = {}
    required_majority_matching_version = FOOD_ACTION_MAJORITY_MATCHING_VERSION if _food_action_majority_requested(base['model_input']['current_visual_requirement']) else 0
    evidence = _picture_evidence(e, slots, pool, artifacts, sources) if evidence is None else evidence
    for slot in slots:
        for row in pool[slot]:
            if row['source_slice_basis'].startswith('REDACTED_4'):
                continue
            signature = evidence[row['visual_option_id']]
            for aid in row['semantic_anchor_ids']:
                eligible.setdefault(slot, {}).setdefault(aid, set()).add(signature)
        script = [{'id': a['anchor_id'], 'text': a['text'], 'voice': a.get('voice_mode')} for a in artifacts[slot]['semantic_time_anchors']]
        for aid, approval in (approved or {}).get(slot, {}).items():
            prior_request = saved.get('request_input', {})
            prior_anchor = next((row for row in prior_request.get('script', {}).get(slot, []) if row.get('id') == aid), None)
            current_anchor = next((row for row in artifacts[slot]['semantic_time_anchors'] if row['anchor_id'] == aid), None)
            if current_anchor and current_anchor.get('preserved_visible_source_ranges'):
                source_groups = _framing_source_option_groups(current_anchor, pool[slot])
                if any((not any((evidence[row['visual_option_id']] in approval['pictures'] for row in group)) for group in source_groups)):
                    continue
            prior_framing_task = approval.get('framing_task')
            if prior_framing_task is None and prior_anchor is not None:
                prior_framing_task = _shot_framing_task(prior_anchor)
            if current_anchor is not None and prior_framing_task is not None and (prior_framing_task != _shot_framing_task(current_anchor)):
                continue
            ids = approval['context_ids']
            context = script if ids is None else [p for p in script if p['id'] in ids]
            if context != approval['context'] or not e.same_execution_user_requirements(approval, base['model_input'], slot, previous_operation_id=old.get('operation_id', '')) or approval['requirement'] != _slot_requirement(base['model_input']['current_visual_requirement'], slot) or (int(approval.get('food_action_majority_matching_version', 0)) != required_majority_matching_version) or (e._visual_anchor_rejected(rejections, slot, aid) and rejections.get(slot) != saved.get('reviewed_rejections', {}).get(slot) and (rejections.get(slot, {}).get('scope_kind') != 'uncommitted_selected_visual_anchors')):
                continue
            current_picture_evidence = {evidence[row['visual_option_id']] for row in pool[slot] if not row['source_slice_basis'].startswith('REDACTED_4')}
            pictures = {key: value for key, value in approval['pictures'].items() if key in current_picture_evidence}
            prior_sets = prior_request.get('eligible_sets', {})
            prior_set = prior_anchor.get('eligible_set') if prior_anchor else None
            if not approval['pictures'] and (not approval.get('coverage')) and eligible.get(slot, {}).get(aid) and (prior_set in prior_sets) and (prior_sets[prior_set] == []):
                continue
            coverage = approval.get('coverage')
            if coverage is not None:
                if any((demand['pictures'] and (not any((p in pictures for p in demand['pictures']))) for demand in coverage)):
                    continue
                coverage = [{**demand, 'pictures': [p for p in demand['pictures'] if p in pictures]} for demand in coverage]
            if pictures or coverage or (not approval['pictures']):
                retained.setdefault(slot, {})[aid] = {**copy.deepcopy(approval), 'pictures': pictures, 'paragraph_pictures': [p for p in approval.get('paragraph_pictures', []) if p in pictures], 'coverage': coverage}
    return (retained, approved or {})

def _project_coverage(e, slots, artifacts, pool, sources, approvals, *, evidence=None, evidence_aliases=None):
    evidence = _picture_evidence(e, slots, pool, artifacts, sources) if evidence is None else evidence
    for slot in slots:
        options = {}
        for row in pool[slot]:
            if not row['source_slice_basis'].startswith('REDACTED_4'):
                option_id = row['visual_option_id']
                for signature in {evidence[option_id], *(evidence_aliases or {}).get(option_id, [])}:
                    options.setdefault(signature, []).append(option_id)
        for anchor in artifacts[slot]['semantic_time_anchors']:
            anchor.pop('semantic_visual_coverage', None)
            anchor.pop('semantic_paragraph_options', None)
            anchor.pop('semantic_preferred_picture_options', None)
            anchor.pop('named_food_picture_options', None)
            approval = approvals.get(slot, {}).get(anchor['anchor_id'])
            if approval is not None:
                anchor['semantic_paragraph_options'] = sorted({oid for picture in approval.get('paragraph_pictures', []) for oid in options.get(picture, [])})
                if approval.get('picture_priority_version') == 1:
                    anchor['semantic_preferred_picture_options'] = list(dict.fromkeys((oid for picture in approval.get('paragraph_pictures', []) for oid in sorted(options.get(picture, [])))))
            coverage = (approval or {}).get('coverage')
            if coverage:
                named_options = {oid for dish in coverage if e.observed_named_food_matches(anchor['text'], {'visual_statement': dish['subject']}) for signature in dish['pictures'] for oid in options.get(signature, [])}
                if named_options:
                    anchor['named_food_picture_options'] = sorted(named_options)
            if anchor.get('revision_visible_id'):
                continue
            if coverage is not None:
                anchor['semantic_visual_coverage'] = [{'subject': d['subject'], 'visual_option_ids': sorted({oid for evidence in d['pictures'] for oid in options.get(evidence, [])})} for d in coverage]

def _upgrade_direct_binding_failure_from_saved_arrangement(e, failure, pending):
    if not isinstance(failure, dict) or failure.get('failure_kind') not in {'direct_binding_physical_gap', 'selected_picture_capacity_insufficient'} or failure.get('physical_failure') or (not isinstance(pending, dict)):
        return failure
    required = ('slots', 'visual_options', 'binding_decisions', 'matched_binding_options')
    if any((not pending.get(key) for key in required)):
        return failure
    try:
        from scripts.aheng_visible_arrangement import ArrangementInfeasible, check_bound_overlay, solve_overlay_arrangement
    except ImportError:
        from aheng_visible_arrangement import ArrangementInfeasible, check_bound_overlay, solve_overlay_arrangement
    try:
        if pending.get('duration_hints'):
            all_options = {row['visual_option_id']: row for rows in pending.get('binding_options', {}).values() for row in rows}
            check_bound_overlay(list(pending['slots']), pending['visual_options'], pending['binding_decisions'], pending['matched_binding_options'], all_options, pending.get('playback_continuations', {}), explain=False, duration_hints=pending['duration_hints'])
        else:
            solve_overlay_arrangement(list(pending['slots']), pending['visual_options'], pending['binding_decisions'], pending['matched_binding_options'])
    except ArrangementInfeasible as exc:
        certificate = copy.deepcopy(exc.certificate)
        if not e._arrangement_repair_scope(certificate):
            return failure
        upgraded = copy.deepcopy(failure)
        upgraded['physical_failure'] = certificate
        upgraded['message'] = str(certificate.get('message') or failure.get('message') or '')
        return upgraded
    except ValueError:
        return failure
    return {}

def _physical_rebind_anchors(record, paired_failure, current_contract, current_semantic_identity=''):
    pending = optional_saved_object(record, 'pending_arrangement_input')
    binding = pending.get('input_binding', {})
    prior = binding.get('physical_binding_contract_version')
    if prior is None:
        prior = optional_saved_object(record, 'arrangement_input').get('physical_binding_contract_version')
    attempt = max(0, int(binding.get('physical_rebind_attempt', 0) or 0)) if prior == current_contract else 0
    attempted_semantic_identity = str(binding.get('physical_rebind_semantic_identity', '') or '')
    affected = copy.deepcopy(paired_failure.get('physical_failure', {}).get('affected_anchors', {}))
    for failed_slot, rows in paired_failure.get('local_visual_gaps', {}).items():
        affected.setdefault(failed_slot, [])
        if not isinstance(rows, dict):
            continue
        affected[failed_slot].extend(rows)
        for gap in rows.values():
            if not isinstance(gap, dict):
                continue
            for occupied in gap.get('occupied_source_ranges', []):
                if isinstance(occupied, dict) and str(occupied.get('slot', '')) == str(failed_slot):
                    affected[failed_slot].extend((str(anchor_id) for anchor_id in occupied.get('selection_anchor_ids', []) if anchor_id))
    affected = {str(slot): sorted(set((str(anchor_id) for anchor_id in anchor_ids))) for slot, anchor_ids in affected.items() if anchor_ids}
    current_scope_identity = _identity(affected) if affected else ''
    attempted_scope_identity = str(binding.get('physical_rebind_scope_identity', '') or '')
    if paired_failure.get('failure_kind') in {'direct_binding_physical_gap', 'selected_picture_capacity_insufficient'} and (prior != current_contract or attempt == 0 or (current_semantic_identity and attempted_semantic_identity != current_semantic_identity) or (current_scope_identity and attempted_scope_identity and (attempted_scope_identity != current_scope_identity))):
        return affected
    return {}

def _clear_repaired_selection_gaps(record, repaired):
    for slot, anchor_ids in repaired.items():
        for key in ('selection_gaps', 'selection_gap_requirements'):
            rows = record.get(key, {}).get(slot, {})
            for anchor_id in anchor_ids:
                rows.pop(anchor_id, None)
            if not rows:
                record.get(key, {}).pop(slot, None)
            if not record.get(key):
                record.pop(key, None)

def _direct_binding_repair_state(failure):
    if failure.get('failure_kind') not in {'direct_binding_physical_gap', 'selected_picture_capacity_insufficient'}:
        return {}
    projected = {}
    source_fit_by_anchor = {}
    physical = failure.get('physical_failure', {})
    if physical.get('failure_kind') == 'fixed_selection_source_fit_gap':
        for constraint in physical.get('constraint_core', []):
            if not isinstance(constraint, dict) or constraint.get('kind') != 'selected_source_fit':
                continue
            slot = str(constraint.get('slot', ''))
            candidate_id = str(constraint.get('candidate_id', ''))
            remaining = max(0, int(constraint.get('minimum_source_duration_us', 0) or 0) - int(constraint.get('maximum_free_source_duration_us', 0) or 0))
            for anchor_id in constraint.get('anchor_ids', []):
                if slot and anchor_id:
                    source_fit_by_anchor[slot, str(anchor_id)] = {'remaining_duration_us': remaining, 'visual_candidate_ids': [candidate_id] if candidate_id else [], 'occupied_source_ranges': []}
    if physical.get('failure_kind') == 'selected_shared_source_capacity_gap':
        for constraint in physical.get('constraint_core', []):
            if not isinstance(constraint, dict) or constraint.get('kind') != 'selected_shared_source_capacity':
                continue
            slot = str(constraint.get('slot', ''))
            source_id = str(constraint.get('source_id', ''))
            anchor_ids = [str(anchor_id) for anchor_id in constraint.get('anchor_ids', []) if str(anchor_id)]
            remaining = max(0, int(constraint.get('minimum_source_duration_us', 0) or 0) - int(constraint.get('maximum_free_source_duration_us', 0) or 0))
            occupied = [{'slot': slot, 'source_id': source_id, 'selection_anchor_ids': anchor_ids, 'exclusion_scope': 'shared_source_conflict'}] if source_id else []
            for anchor_id in anchor_ids:
                if slot:
                    source_fit_by_anchor[slot, anchor_id] = {'remaining_duration_us': remaining, 'visual_candidate_ids': [], 'occupied_source_ranges': copy.deepcopy(occupied)}
    for slot, rows in failure.get('local_visual_gaps', {}).items():
        if not isinstance(rows, dict):
            continue
        for anchor_id, gap in rows.items():
            if not isinstance(gap, dict):
                gap = {}
            source_fit = source_fit_by_anchor.get((str(slot), str(anchor_id)), {})
            if not any((key in gap for key in ('remaining_duration_us', 'visual_candidate_ids', 'occupied_source_ranges'))):
                if source_fit:
                    gap = source_fit
                else:
                    continue
            occupancy = []
            for occupied in gap.get('occupied_source_ranges', []):
                if not isinstance(occupied, dict):
                    continue
                occupancy.append({key: occupied.get(key) for key in ('slot', 'source_id', 'source_start_us', 'source_end_us', 'visual_candidate_id', 'exclusion_scope') if occupied.get(key) is not None})
            projected.setdefault(str(slot), {})[str(anchor_id)] = {'remaining_duration_us': int(gap.get('remaining_duration_us', 0) or 0), 'visual_candidate_ids': sorted((str(value) for value in gap.get('visual_candidate_ids', []))), 'occupied_source_ranges': sorted(occupancy, key=lambda row: (str(row.get('slot', '')), str(row.get('source_id', '')), int(row.get('source_start_us', 0) or 0), int(row.get('source_end_us', 0) or 0), str(row.get('visual_candidate_id', ''))))}
    return {slot: projected[slot] for slot in sorted(projected)}

def _expand_selected_capacity_slot_repair(failure, artifacts, repair_state, repair_requirements):
    if failure.get('failure_kind') != 'selected_picture_capacity_insufficient':
        return
    if failure.get('proof') in {'approved_play_count_visible_upper_bound', 'approved_source_union_visible_upper_bound'}:
        for slot, gaps in failure.get('local_visual_gaps', {}).items():
            if not isinstance(gaps, dict):
                continue
            for anchor_id, gap in gaps.items():
                if not isinstance(gap, dict):
                    continue
                projected_gap = {'remaining_duration_us': int(gap.get('remaining_duration_us', 0) or 0), 'visual_candidate_ids': sorted((str(value) for value in gap.get('visual_candidate_ids', []))), 'occupied_source_ranges': copy.deepcopy(gap.get('occupied_source_ranges', [])), 'required_duration_us': int(gap.get('required_duration_us', 0) or 0), 'approved_visible_upper_bound_us': int(gap.get('approved_visible_upper_bound_us', 0) or 0), 'maximum_play_count': int(gap.get('maximum_play_count', 0) or 0), 'capacity_proof': failure.get('proof')}
                repair_state.setdefault(str(slot), {})[str(anchor_id)] = copy.deepcopy(projected_gap)
                repair_requirements.setdefault(str(slot), {}).setdefault(str(anchor_id), {}).update({'kind': 'direct_binding_physical_gap', **copy.deepcopy(projected_gap)})
        return
    if failure.get('proof') == 'approved_shared_source_union_visible_upper_bound':
        shared = copy.deepcopy(failure.get('shared_capacity', {}))
        slot = str(shared.get('slot', ''))
        anchors = shared.get('anchor_ids', [])
        if anchors and anchors[0] in repair_state.get(slot, {}):
            anchor_id = anchors[0]
            repair_state[slot][anchor_id]['shared_capacity'] = shared
            repair_requirements.setdefault(slot, {}).setdefault(anchor_id, {}).update({'kind': 'direct_binding_physical_gap', 'shared_capacity': shared})
        return
    for slot, gaps in failure.get('local_visual_gaps', {}).items():
        if not isinstance(gaps, dict) or not gaps:
            continue
        gap = next((row for row in gaps.values() if isinstance(row, dict)), {})
        slot_shortfall_us = max(0, int(gap.get('required_slot_duration_us', 0) or 0) - int(gap.get('approved_slot_visible_upper_bound_us', 0) or 0))
        projected_gap = {'remaining_duration_us': max(int(gap.get('remaining_duration_us', 0) or 0), slot_shortfall_us), 'visual_candidate_ids': sorted((str(value) for value in gap.get('visual_candidate_ids', []))), 'occupied_source_ranges': copy.deepcopy(gap.get('occupied_source_ranges', []))}
        for anchor in artifacts.get(slot, {}).get('semantic_time_anchors', []):
            if str(anchor.get('voice_mode', '')) == 'original':
                continue
            anchor_id = str(anchor.get('anchor_id', '')).strip()
            if not anchor_id:
                continue
            repair_state.setdefault(str(slot), {})[anchor_id] = copy.deepcopy(projected_gap)
            repair_requirements.setdefault(str(slot), {}).setdefault(anchor_id, {}).update({'kind': 'direct_binding_physical_gap', **copy.deepcopy(projected_gap)})

def _direct_binding_observation_pool_identity(repair_state, pool, picture_evidence):
    affected_slots = {str(slot) for slot in repair_state or {}}
    rows = []
    for slot in sorted(affected_slots):
        for row in pool.get(slot, []):
            if row.get('source_slice_basis', '').startswith('REDACTED_4'):
                continue
            option_id = str(row.get('visual_option_id', ''))
            rows.append({'slot': slot, 'visual_option_id': option_id, 'visual_candidate_id': str(row.get('visual_candidate_id', '')), 'source_id': str(row.get('source_id', '')), 'source_start_us': int(row.get('source_start_us', 0) or 0), 'source_end_us': int(row.get('source_end_us', 0) or 0), 'picture_evidence': str(picture_evidence.get(option_id, ''))})
    return rows

def _reviewed_direct_binding_exhaustion(failure, saved, direct_binding_repair_identity):
    return failure.get('failure_kind') == 'direct_binding_physical_gap' and bool(direct_binding_repair_identity) and (saved.get('reviewed_direct_binding_repair_identity') == direct_binding_repair_identity) and (int(saved.get('request_input', {}).get('semantic_observation_policy_version', 0) or 0) >= SEMANTIC_OBSERVATION_POLICY_VERSION)

def _expand_direct_binding_conflict_component(repair_state, repair_requirements, failure):
    if failure.get('proof') in {'approved_play_count_visible_upper_bound', 'approved_source_union_visible_upper_bound'}:
        return
    for slot, anchors in repair_state.items():
        for anchor_id, state in anchors.items():
            repair_requirements.setdefault(str(slot), {}).setdefault(str(anchor_id), {}).update({'kind': 'direct_binding_physical_gap', 'remaining_duration_us': int(state.get('remaining_duration_us', 0) or 0), 'visual_candidate_ids': list(state.get('visual_candidate_ids', [])), 'occupied_source_ranges': copy.deepcopy(state.get('occupied_source_ranges', []))})
    for slot, rows in failure.get('local_visual_gaps', {}).items():
        if not isinstance(rows, dict):
            continue
        for failed_anchor, gap in rows.items():
            if not isinstance(gap, dict):
                continue
            candidate_ids = sorted({str(value) for value in gap.get('visual_candidate_ids', []) if str(value)})
            occupants = {str(anchor_id) for occupied in gap.get('occupied_source_ranges', []) if isinstance(occupied, dict) for anchor_id in occupied.get('selection_anchor_ids', []) if str(anchor_id)}
            occupants.add(str(failed_anchor))
            structured_gap = any((key in gap for key in ('remaining_duration_us', 'visual_candidate_ids', 'occupied_source_ranges')))
            for anchor_id in occupants:
                repair_state.setdefault(str(slot), {}).setdefault(anchor_id, {'remaining_duration_us': int(gap.get('remaining_duration_us', 0) or 0) if anchor_id == str(failed_anchor) else 0, 'visual_candidate_ids': candidate_ids, 'occupied_source_ranges': []})
                if not structured_gap:
                    continue
                repair_requirements.setdefault(str(slot), {}).setdefault(anchor_id, {}).update({'kind': 'direct_binding_physical_gap', 'remaining_duration_us': int(gap.get('remaining_duration_us', 0) or 0) if anchor_id == str(failed_anchor) else 0, 'visual_candidate_ids': candidate_ids, 'occupied_source_ranges': copy.deepcopy(gap.get('occupied_source_ranges', []))})

def _can_reuse_semantic_response_for_rebind(saved, semantic_fixed, physical_rebind_anchors, direct_binding_repair):
    if not physical_rebind_anchors or direct_binding_repair or (not saved.get('identity')) or (not isinstance(saved.get('raw_result'), dict)):
        return False
    return all((anchor_id in semantic_fixed.get(slot, {}) for slot, anchor_ids in physical_rebind_anchors.items() for anchor_id in anchor_ids))

def _packaging_arrangement(e, package_root, slots, artifacts, current_input, record, operation_id, *, downstream_only=False):
    request = record.get('semantic_matching', {}).get('request_input', {})
    script = [row for rows in request.get('script', {}).values() for row in rows]
    paired_record = record.get('arrangement_input', {})
    if paired_record and (not ((record.get('packaging_rejection') or downstream_only) and paired_record.get('physical_feasibility', {}).get('proof') == 'compiled_visible_timeline' and (not record.get('arrangement_failure')) and (not record.get('selection_gaps')))) and (paired_record.get('physical_binding_contract_version') != e.PHYSICAL_BINDING_CONTRACT_VERSION) and (not all(((Path(package_root) / 'REDACTED_58' / f'{slot}REDACTED_59').is_file() for slot in slots))):
        return None
    saved_audio = paired_record.get('input_binding', {}).get('audio_programs', {})
    current_audio = artifacts['__joint__'].get('input_binding', {}).get('audio_programs', {})
    if any((saved_audio.get(slot) != current_audio.get(slot) for slot in slots)):
        return None
    paired_slots = set(paired_record.get('slots', []))
    current_decisions = record.get('result', {}).get('slot_visual_decisions', {})
    paired_decisions = paired_record.get('binding_decisions', {})
    scoped_completed_timeline = set(slots) == set(current_decisions) and set(slots) < paired_slots and all((current_decisions.get(slot) == paired_decisions.get(slot) for slot in slots))
    unchanged_completed_timeline = set(slots) == paired_slots == set(current_decisions) and all((current_decisions.get(slot) == paired_decisions.get(slot) for slot in slots)) and (paired_record.get('physical_feasibility', {}).get('proof') == 'compiled_visible_timeline') and bool(e._restore_visual_arrangement_input(package_root, slots, artifacts['__joint__'].get('input_binding', {}), {k: v for k, v in record.items() if k != 'pending_arrangement_input'}, operation_id=operation_id, reuse_completed_timeline=True))
    if not (record.get('packaging_rejection') or (script and all((row.get('fixed') for row in script)) and (not request.get('pictures'))) or scoped_completed_timeline or unchanged_completed_timeline):
        return None
    previous = record.get('semantic_request', {})
    if e._visual_content_rejections(package_root, record, slots) or record.get('selection_gaps') or (record.get('arrangement_failure') and (not scoped_completed_timeline)) or any((previous.get('final_spoken_text_by_slot', {}).get(slot) != current_input.get('final_spoken_text_by_slot', {}).get(slot) for slot in slots)) or (previous.get('current_visual_requirement') != current_input.get('current_visual_requirement')) or any((not e.same_execution_user_requirements(previous, current_input, slot, previous_operation_id=record.get('operation_id', '')) for slot in slots)):
        return None
    paired = e._restore_visual_arrangement_input(package_root, slots, artifacts['__joint__'].get('input_binding', {}), {k: v for k, v in record.items() if k != 'pending_arrangement_input'}, operation_id=operation_id, allow_slot_subset=True, diagnose_mismatch=bool(record.get('packaging_rejection')), reuse_completed_timeline=True)
    recovery_mismatches = []
    if not paired:
        recovery_mismatches.append('snapshot')
    else:
        if paired.get('physical_feasibility', {}).get('proof') != 'compiled_visible_timeline':
            recovery_mismatches.append('compiled_timeline')
        if any((paired.get('binding_decisions', {}).get(slot) != record.get('result', {}).get('slot_visual_decisions', {}).get(slot) for slot in slots)):
            recovery_mismatches.append('slot_binding')
    if recovery_mismatches:
        if record.get('packaging_rejection'):
            raise e.StageContractError('REDACTED_60' + ', '.join(recovery_mismatches))
        return None
    return paired

def _attach_current_editing_reference(e, request_input, pages):
    reference = request_input.get('visual_requirement', {}).get('editing_reference')
    if not reference:
        return pages
    images = [(e.WORKSPACE_ROOT / row['path']).resolve() for row in reference['frames']]
    from scripts.aheng_edit_intent import attach_reference
    all_images = attach_reference(request_input, e.WORKSPACE_ROOT, images=[*pages, *images])
    request_input['current_editing_reference_images'] = [{'image_number': len(pages) + index + 1, **row} for index, row in enumerate(reference['frames'])]
    request_input['task'] += 'REDACTED_61'
    return all_images

def _retain_selected_references(e, package_root, operation_id, request, previous_request, *, local_repair=False):
    if not local_repair and (request.get('pictures') or request.get('packaging')):
        return False
    from scripts.aheng_editing_model import context_for_goal
    from scripts.aheng_music_led import bound_music_reference
    contexts = copy.deepcopy(request.get('creator_editing_models_by_slot', {}))
    changed = False
    for slot, context in contexts.items():
        if context.get('creative_goal'):
            continue
        script = request.get('script', {}).get(slot, [])
        if not script or (not local_repair and (not all((row.get('fixed') for row in script)))):
            continue
        previous = previous_request.get('creator_editing_models_by_slot', {}).get(slot, {})
        if local_repair:
            speech = lambda rows: [{key: row.get(key) for key in ('id', 'text', 'voice')} for row in rows]
            if speech(script) != speech(previous_request.get('script', {}).get(slot, [])) or e.execution_user_requirements_for_slot(request, slot) != e.execution_user_requirements_for_slot(previous_request, slot) or any((previous.get(key) != context.get(key) for key in ('work_type', 'voice_policy', 'registered_reference', 'registered_user_content'))):
                continue
        goal = previous.get('creative_goal')
        if local_repair and (not goal):
            continue
        recovery_path = None
        if not goal:

            def speech(rows):
                return [{key: row.get(key) for key in ('id', 'text', 'voice')} for row in rows]
            candidates = []
            for path in (package_root / 'REDACTED_1').glob(f'REDACTED_62{operation_id}-{slot}REDACTED_63'):
                record = e.read_json(path)
                work = record.get('work_identity', {})
                payload = work.get('input', {})
                if work.get('kind') != 'goal_and_complete_reference_selection' or record.get('exit_code') != 0 or speech(payload.get('current_content', {}).get('script', [])) != speech(script) or (payload.get('requirement') != e.execution_user_requirements_for_slot(request, slot)) or any((payload.get(key) != context.get(key) for key in ('work_type', 'voice_policy', 'registered_reference', 'registered_user_content'))):
                    continue
                from scripts.aheng_editing_model import recover_goal_answer
                result = recover_goal_answer(context, payload, json.loads(record['response_text']))
                if result is None:
                    continue
                candidates.append((result, str(path)))
            if not candidates or any((item[0] != candidates[0][0] for item in candidates)):
                continue
            goal, recovery_path = candidates[0]
        _restore_registered_reference_timelines(context, request.get('creator_editing_model_timeline_pools', {}))
        context, _ = bound_music_reference(e.current_operation_for_package(package_root), context)
        contexts[slot] = context_for_goal(context, goal)
        if recovery_path:
            contexts[slot]['goal_selection_response'] = recovery_path
        elif previous.get('goal_selection_response'):
            contexts[slot]['goal_selection_response'] = previous['goal_selection_response']
        changed = True
    if changed:
        request['creator_editing_models_by_slot'], request['creator_editing_model_timeline_pools'] = _deduplicate_creator_editing_models_for_request(contexts)
    return changed

def _retain_bound_source_placements(shortlist, previous, fixed, artifacts, options):
    by_option = {row['visual_option_id']: row for rows in options.values() for row in rows}
    for slot, decisions in fixed.items():
        anchors = {row['anchor_id']: row for row in artifacts[slot]['semantic_time_anchors']}
        for anchor_id, decision in decisions.items():
            current = shortlist.get('slots', {}).get(slot, {}).get(anchor_id, {})
            prior = previous.get('slots', {}).get(slot, {}).get(anchor_id, {})
            plays = prior.get('bound_source_placements', [])
            shots = decision.get('selected_shots', [])
            anchor = anchors.get(anchor_id)
            if current.get('bound_source_placements') or not plays or len(plays) != len(shots) or (anchor is None):
                continue
            duration = int(anchor['timeline_end_us']) - int(anchor['timeline_start_us'])
            if sum((int(play['duration_us']) for play in plays)) != duration:
                continue
            for play, shot in zip(plays, shots):
                option = by_option.get(shot['visual_option_id'])
                if option is None or play['visual_option_id'] != shot['visual_option_id'] or play['source_id'] != option['source_id'] or (play['source_start_us'] != shot.get('source_start_us')) or (not int(option['source_start_us']) <= int(play['source_start_us']) < int(play['source_start_us']) + int(play['source_duration_us']) <= int(option['source_end_us'])):
                    break
            else:
                current['bound_source_placements'] = copy.deepcopy(plays)
                if 'capacity_duration_hints_us' in prior:
                    current['capacity_duration_hints_us'] = copy.deepcopy(prior['capacity_duration_hints_us'])

def author(e, package_root, package_name, slots, artifacts, current, *, model_result_path, response_record_path, model, timeout_seconds, permit_model_call=True, **_):
    try:
        from .aheng_visible_arrangement import check_bound_overlay, arrange_deterministic_quick_cut, ArrangementInfeasible, ArrangementUnresolved
    except ImportError:
        from aheng_visible_arrangement import check_bound_overlay, arrange_deterministic_quick_cut, ArrangementInfeasible, ArrangementUnresolved
    pool = e.visual_candidate_pool(slots, artifacts)
    _attach_picture_edit_context(slots, artifacts, pool)
    try:
        from scripts.visual_selection_policy import allowed_semantic_anchor_ids, character_separated_candidate_allowed, is_complete_group_buy_cta_text, original_voice_semantic_broll_only, separate_character_genders
    except ImportError:
        from visual_selection_policy import allowed_semantic_anchor_ids, character_separated_candidate_allowed, is_complete_group_buy_cta_text, original_voice_semantic_broll_only, separate_character_genders
    character_gender_by_slot = separate_character_genders(current.get('current_operation', {}), slots)
    candidate_catalog = artifacts.get('__joint__', {}).get('candidate_catalog', {})
    if character_gender_by_slot:
        for slot in slots:
            anchors_by_id = {str(anchor.get('anchor_id', '')): anchor for anchor in artifacts.get(slot, {}).get('semantic_time_anchors', []) if isinstance(anchor, dict) and str(anchor.get('anchor_id', ''))}

            def complete_original_cta_carrier(row):
                if not str(row.get('source_slice_basis', '')).startswith('REDACTED_4'):
                    return False
                linked = [anchors_by_id[anchor_id] for anchor_id in row.get('semantic_anchor_ids', []) if anchor_id in anchors_by_id]
                return bool(linked and all((str(anchor.get('voice_mode', '')) == 'original' for anchor in linked)) and is_complete_group_buy_cta_text(''.join((str(anchor.get('text', '')) for anchor in linked))))
            pool[slot] = [row for row in pool[slot] if character_separated_candidate_allowed(current.get('current_operation', {}), slots, slot, candidate_catalog.get(row.get('visual_candidate_id'), {})) or complete_original_cta_carrier(row)]
    if original_voice_semantic_broll_only(current.get('current_operation', {})):
        for slot in slots:
            voice_by_anchor = {str(anchor.get('anchor_id', '')): str(anchor.get('voice_mode', '')) for anchor in artifacts.get(slot, {}).get('semantic_time_anchors', []) if isinstance(anchor, dict) and str(anchor.get('anchor_id', ''))}
            restricted_rows = []
            for row in pool[slot]:
                candidate = candidate_catalog.get(row.get('visual_candidate_id'), {})
                if candidate.get('content_focus') != 'food_or_preparation_action':
                    restricted_rows.append(row)
                    continue
                anchor_ids = allowed_semantic_anchor_ids(current.get('current_operation', {}), candidate, row.get('semantic_anchor_ids', []), voice_by_anchor)
                if anchor_ids:
                    restricted_rows.append({**row, 'semantic_anchor_ids': anchor_ids})
            pool[slot] = restricted_rows
    sources = e._visual_source_identities(package_root, artifacts, pool)
    stored_record = e.read_json(model_result_path) if model_result_path.is_file() else {}
    operation_id = current['current_operation'].get('operation_id', '')
    old = e._scoped_visual_selection_record(stored_record, slots, operation_id)
    old['content_exclusions'] = copy.deepcopy(artifacts['__joint__'].get('input_binding', {}).get('content_exclusions', {}))
    if operation_id and stored_record.get('operation_id') not in (None, '', operation_id):
        if not current['current_operation'].get('audio_only_revision'):
            old.pop('semantic_matching', None)
        old.pop('pending_arrangement_input', None)
    base = selection_context(e, slots, artifacts, current, pool)
    packaging_arrangement = _packaging_arrangement(e, package_root, slots, artifacts, base['model_input'], old, operation_id, downstream_only=bool(operation_id and stored_record.get('operation_id') == operation_id and all((slot in stored_record.get('packaging_rejection', {}) and (not stored_record['packaging_rejection'][slot].get('operation_id')) for slot in slots))))
    if packaging_arrangement:
        old.pop('pending_arrangement_input', None)
    fixed = copy.deepcopy({slot: packaging_arrangement['binding_decisions'][slot] for slot in slots}) if packaging_arrangement else e._reusable_visual_decisions(package_root, old, base['model_input'], sources, output_contract=base['output_contract'])
    current_gaps = e._current_selection_gaps(old, base['model_input'], sources)
    current_gap_requirements = e._current_selection_gap_requirements(old, current_gaps)
    paired_pending = optional_saved_object(old, 'pending_arrangement_input')
    paired_failure = paired_pending.get('binding_failure', {})
    upgraded_failure = _upgrade_direct_binding_failure_from_saved_arrangement(e, paired_failure, paired_pending)
    if upgraded_failure != paired_failure:
        paired_failure = upgraded_failure
        paired_pending['binding_failure'] = copy.deepcopy(paired_failure)
        old['pending_arrangement_input'] = paired_pending
    physical_compiler_changed = paired_pending.get('input_binding', {}).get('physical_binding_contract_version') != e.PHYSICAL_BINDING_CONTRACT_VERSION
    direct_binding_repair = {} if physical_compiler_changed else _direct_binding_repair_state(paired_failure)
    physical_failure = paired_failure.get('physical_failure', {})
    if direct_binding_repair and physical_failure.get('failure_kind') == 'selected_shared_source_capacity_gap':
        voice_modes = {(str(slot), str(anchor.get('anchor_id', ''))): str(anchor.get('voice_mode', '')) for slot in slots for anchor in artifacts.get(slot, {}).get('semantic_time_anchors', [])}
        for constraint in physical_failure.get('constraint_core', []):
            if not isinstance(constraint, dict) or constraint.get('kind') != 'selected_shared_source_capacity':
                continue
            slot = str(constraint.get('slot', ''))
            source_id = str(constraint.get('source_id', '')).replace('\\', '/').casefold()
            anchor_ids = [str(anchor_id) for anchor_id in constraint.get('anchor_ids', []) if str(anchor_id)]
            original_owners = {anchor_id for anchor_id in anchor_ids if voice_modes.get((slot, anchor_id)) == 'original'}
            keepers = original_owners or set(anchor_ids[:1])
            for anchor_id in anchor_ids:
                state = direct_binding_repair.get(slot, {}).get(anchor_id, {})
                for occupied in state.get('occupied_source_ranges', []):
                    if not isinstance(occupied, dict) or str(occupied.get('source_id', '')).replace('\\', '/').casefold() != source_id or occupied.get('exclusion_scope') != 'shared_source_conflict':
                        continue
                    occupied['exclusion_scope'] = 'rank_only' if anchor_id in keepers else 'entire_source'
    direct_binding_repair_identity = ''
    repair_observation_requirements = copy.deepcopy(current_gap_requirements)
    if paired_failure.get('failure_kind') in {'direct_binding_physical_gap', 'selected_picture_capacity_insufficient'}:
        for failed_slot, rows in paired_failure.get('local_visual_gaps', {}).items():
            for anchor_id, gap in rows.items():
                repair_observation_requirements.setdefault(failed_slot, {}).setdefault(anchor_id, {}).update({'kind': 'direct_binding_physical_gap', 'remaining_duration_us': int(gap.get('remaining_duration_us', 0) or 0), 'visual_candidate_ids': list(gap.get('visual_candidate_ids', [])), 'occupied_source_ranges': copy.deepcopy(gap.get('occupied_source_ranges', []))})
    _expand_selected_capacity_slot_repair(paired_failure, artifacts, direct_binding_repair, repair_observation_requirements)
    if direct_binding_repair:
        _expand_direct_binding_conflict_component(direct_binding_repair, repair_observation_requirements, paired_failure)
    e._expand_source_blocker_gap_scope(current_gaps, current_gap_requirements, artifacts)
    reopened_gap_anchors = {slot: e._selection_gap_authoring_scope(gaps, current_gap_requirements.get(slot, {})) for slot, gaps in current_gaps.items()}
    for slot, anchor_ids in reopened_gap_anchors.items():
        for anchor_id in anchor_ids:
            fixed.get(slot, {}).pop(anchor_id, None)
    rejections = e._visual_content_rejections(package_root, old, slots)
    for rejected_slot, rejection in rejections.items():
        if rejection.get('scope_kind') != 'uncommitted_empty_visual_anchors':
            continue
        for anchor_id in rejection.get('anchor_ids', []):
            requirement = repair_observation_requirements.setdefault(rejected_slot, {}).setdefault(anchor_id, {})
            _apply_empty_rejection_review(requirement, rejection)
    fixed = {s: {a: row for a, row in rows.items() if not e._visual_anchor_rejected(rejections, s, a)} for s, rows in fixed.items()}
    saved = old.get('semantic_matching', {})
    semantic_review_needs_refresh = _semantic_review_requires_refresh(saved, repair_observation_requirements, paired_failure)
    semantic_review_needs_refresh = semantic_review_needs_refresh or saved.get('request_input', {}).get('visual_requirement', {}).get('editing_reference') != current.get('current_operation', {}).get('editing_reference')
    picture_evidence = _picture_evidence(e, slots, pool, artifacts, sources)
    if direct_binding_repair:
        direct_binding_repair_identity = _identity({'gap': direct_binding_repair, 'observed_pool': _direct_binding_observation_pool_identity(direct_binding_repair, pool, picture_evidence)})
    if packaging_arrangement and saved.get('retained_semantics'):
        semantic_fixed = _unpack_semantics(saved['retained_semantics'])
        previous_approvals = copy.deepcopy(semantic_fixed)
    else:
        semantic_fixed, previous_approvals = _reusable_semantics(e, saved, stored_record, slots, pool, artifacts, sources, base, rejections, evidence=picture_evidence)
    for required_slot in slots:
        for required_anchor in artifacts[required_slot].get('semantic_time_anchors', []):
            required_anchor_id = str(required_anchor.get('anchor_id', ''))
            required_candidate_ids = {str(value) for value in required_anchor.get('required_visual_candidate_ids', []) if str(value)}
            if not required_anchor_id or not required_candidate_ids:
                continue
            required_evidence = {picture_evidence[row['visual_option_id']] for row in pool.get(required_slot, []) if row.get('visual_candidate_id') in required_candidate_ids and required_anchor_id in row.get('semantic_anchor_ids', []) and (row.get('visual_option_id') in picture_evidence)}
            approved = set(semantic_fixed.get(required_slot, {}).get(required_anchor_id, {}).get('pictures', {}))
            if required_evidence and required_evidence <= approved:
                continue
            semantic_fixed.get(required_slot, {}).pop(required_anchor_id, None)
            fixed.get(required_slot, {}).pop(required_anchor_id, None)
    direct_binding_policy_refresh = bool(direct_binding_repair) and int(saved.get('request_input', {}).get('semantic_observation_policy_version', 0) or 0) < SEMANTIC_OBSERVATION_POLICY_VERSION
    if direct_binding_repair and (direct_binding_policy_refresh or saved.get('reviewed_direct_binding_repair_identity') != direct_binding_repair_identity):
        for failed_slot, rows in direct_binding_repair.items():
            for anchor_id in rows:
                semantic_fixed.get(failed_slot, {}).pop(anchor_id, None)
            for anchor in artifacts.get(failed_slot, {}).get('semantic_time_anchors', []):
                anchor_id = str(anchor.get('anchor_id', ''))
                if anchor_id and str(anchor.get('voice_mode', '')) == 'tts' and re.search('REDACTED_37', str(anchor.get('text', ''))):
                    semantic_fixed.get(failed_slot, {}).pop(anchor_id, None)
                    fixed.get(failed_slot, {}).pop(anchor_id, None)
    for rejected_slot, rejection in rejections.items():
        if rejection.get('scope_kind') != 'uncommitted_selected_visual_anchors':
            continue
        for anchor_id, option_ids in rejection.get('rejected_anchor_visual_options', {}).items():
            approval = semantic_fixed.get(rejected_slot, {}).get(anchor_id)
            if not isinstance(approval, dict):
                continue
            rejected_pictures = {picture_evidence[option_id] for option_id in option_ids if option_id in picture_evidence}
            approval['pictures'] = {picture: value for picture, value in approval.get('pictures', {}).items() if picture not in rejected_pictures}
            approval['paragraph_pictures'] = [picture for picture in approval.get('paragraph_pictures', []) if picture not in rejected_pictures]
            if approval.get('coverage') is not None:
                approval['coverage'] = [{**demand, 'pictures': [picture for picture in demand.get('pictures', []) if picture not in rejected_pictures]} for demand in approval['coverage']]
    for slot, anchor_ids in reopened_gap_anchors.items():
        for anchor_id in anchor_ids:
            semantic_fixed.get(slot, {}).pop(anchor_id, None)
    physical_rebind_anchors = _physical_rebind_anchors(old, paired_failure, e.PHYSICAL_BINDING_CONTRACT_VERSION, str(saved.get('identity', '') or ''))
    reuse_semantic_response_for_rebind = _can_reuse_semantic_response_for_rebind(saved, semantic_fixed, physical_rebind_anchors, direct_binding_repair)
    prior_binding = paired_pending.get('input_binding', {})
    prior_rebind_attempt = max(0, int(prior_binding.get('physical_rebind_attempt', 0) or 0)) if prior_binding.get('physical_binding_contract_version') == e.PHYSICAL_BINDING_CONTRACT_VERSION else 0
    prior_rebind_semantic_identity = str(prior_binding.get('physical_rebind_semantic_identity', '') or '')
    prior_rebind_scope_identity = str(prior_binding.get('physical_rebind_scope_identity', '') or '')

    def reopen_changed_physical_bindings(rows):
        rows = copy.deepcopy(rows)
        for failed_slot, anchor_ids in physical_rebind_anchors.items():
            for anchor_id in anchor_ids:
                rows.get(failed_slot, {}).pop(anchor_id, None)
        return rows
    fixed = reopen_changed_physical_bindings(fixed)
    if not reuse_semantic_response_for_rebind:
        semantic_fixed = reopen_changed_physical_bindings(semantic_fixed)
    reopened_stale_approvals = []
    for stale_slot, anchor_ids in _stale_observed_mismatch_scope(saved, paired_failure).items():
        for anchor_id in anchor_ids:
            semantic_fixed.get(stale_slot, {}).pop(anchor_id, None)
            fixed.get(stale_slot, {}).pop(anchor_id, None)
            requirement = repair_observation_requirements.setdefault(stale_slot, {}).setdefault(anchor_id, {})
            requirement['kind'] = 'semantic_review'
            reopened_stale_approvals.append([stale_slot, anchor_id])
    if paired_failure.get('failure_kind') == 'direct_binding_physical_gap' and (not physical_rebind_anchors):
        for slot, gaps in paired_failure.get('local_visual_gaps', {}).items():
            for aid in gaps:
                approval = semantic_fixed.get(slot, {}).get(aid, {})
                if approval and aid not in fixed.get(slot, {}) and (int(approval.get('observation_policy_version', 0)) < SEMANTIC_OBSERVATION_POLICY_VERSION):
                    semantic_fixed.get(slot, {}).pop(aid, None)
                    reopened_stale_approvals.append([slot, aid])
    _project_coverage(e, slots, artifacts, pool, sources, semantic_fixed, evidence=picture_evidence)
    for slot, rows in fixed.items():
        for aid in list(rows):
            if aid in previous_approvals.get(slot, {}) and aid not in semantic_fixed.get(slot, {}):
                del rows[aid]
    fixed_packaging = e.reusable_visual_packaging(stored_record, base['model_input'], current['current_text'], artifacts, slots, current.get('packaging_timing_plans', {}), packaging_rejections=old.get('packaging_rejection', {}))
    for slot in slots:
        if slot in fixed_packaging:
            continue
        retained = []
        for row in pool[slot]:
            if row['source_slice_basis'].startswith('REDACTED_4'):
                continue
            evidence = picture_evidence[row['visual_option_id']]
            anchors = [aid for aid, approval in semantic_fixed.get(slot, {}).items() if aid in row['semantic_anchor_ids'] and evidence in approval['pictures']]
            if anchors:
                retained.append({'visual_candidate_id': row['visual_candidate_id'], 'source_id': row['source_id'], 'source_range_us': [row['source_start_us'], row['source_end_us']], 'visible_evidence': row['visible_evidence'], 'anchor_ids': anchors})
        if retained and slot in base['model_input']['packaging_conditions_by_slot']:
            base['model_input']['packaging_conditions_by_slot'][slot]['retained_visual_evidence'] = retained
    for slot, rejection in old.get('packaging_rejection', {}).items():
        if slot in base['model_input']['packaging_conditions_by_slot']:
            final_visible_timeline = stored_record.get('arrangement_input', {}).get('physical_feasibility', {}).get('slots', {}).get(slot, [])
            if final_visible_timeline:
                base['model_input']['packaging_conditions_by_slot'][slot]['final_visible_timeline'] = [{'timeline_start_us': int(row['timeline_start_us']), 'timeline_end_us': int(row['timeline_end_us']), 'visual_candidate_id': str(row['visual_candidate_id']), 'visible_evidence': str(row.get('visible_evidence', ''))} for row in final_visible_timeline if isinstance(row, dict) and isinstance(row.get('timeline_start_us'), int) and isinstance(row.get('timeline_end_us'), int) and str(row.get('visual_candidate_id', '')).strip()]
            base['model_input']['packaging_conditions_by_slot'][slot]['revision'] = {'reason': rejection['reason'], 'prior_decision': copy.deepcopy(rejection['choices']), 'scope': 'REDACTED_64'}
    semantic_facts = {'sources': sources, 'current_text': current['current_text'], 'requirements': base['model_input']['current_visual_requirement'], 'pool': {s: [r for r in rows if not r['source_slice_basis'].startswith('REDACTED_4')] for s, rows in pool.items()}, 'rejections': rejections, 'semantic_observation_policy_version': SEMANTIC_OBSERVATION_POLICY_VERSION, 'food_action_majority_matching_version': FOOD_ACTION_MAJORITY_MATCHING_VERSION if _food_action_majority_requested(base['model_input']['current_visual_requirement']) else 0, 'active_selection_repair': {slot: {anchor_id: copy.deepcopy(current_gap_requirements.get(slot, {}).get(anchor_id, {})) for anchor_id in sorted(anchor_ids)} for slot, anchor_ids in sorted(reopened_gap_anchors.items()) if anchor_ids}, 'active_physical_rebind': {slot: sorted(anchor_ids) for slot, anchor_ids in sorted(physical_rebind_anchors.items()) if anchor_ids}, 'active_direct_binding_repair': copy.deepcopy(direct_binding_repair), 'REDACTED_65': sorted(reopened_stale_approvals), 'packaging_conditions': base['model_input']['packaging_conditions_by_slot'], 'creator_editing_models_by_slot': copy.deepcopy(base['model_input'].get('creator_editing_models_by_slot', {})), 'packaging_rejections': copy.deepcopy(old.get('packaging_rejection', {}))}
    legacy_identity = _identity(semantic_facts)
    semantic_facts['frame_decode_version'] = e.FRAME_DECODE_VERSION
    prior_identity = _identity(semantic_facts)
    semantic_facts['picture_evidence'] = sorted(set(picture_evidence.values()))
    legacy_requirement_identity = _identity(semantic_facts)
    semantic_facts['user_requirements'] = {slot: e.execution_user_requirements_for_slot(base['model_input'], slot) for slot in slots}
    semantic_identity = _identity(semantic_facts)
    same_user_requirements = all((e.same_execution_user_requirements(saved.get('request_input', {}), base['model_input'], slot, previous_operation_id=old.get('operation_id', '')) for slot in slots))
    if 'user_requirements' not in saved.get('request_input', {}) and (not semantic_review_needs_refresh) and (saved.get('identity') == legacy_requirement_identity) and same_user_requirements:
        semantic_identity = saved['identity']
    if reuse_semantic_response_for_rebind and (not old.get('packaging_rejection')) and (not semantic_review_needs_refresh) and same_user_requirements:
        semantic_identity = saved['identity']
    paired_request = optional_saved_object(old, 'pending_arrangement_input').get('semantic_request') or old.get('semantic_request', {})
    if saved.get('identity') in {legacy_identity, prior_identity} and (not semantic_review_needs_refresh) and same_user_requirements and (paired_request.get('frame_decode_version') == e.FRAME_DECODE_VERSION):
        previous_pictures = _paired_picture_evidence(e, saved, stored_record)
        if previous_pictures is not None and set(previous_pictures.values()) <= set(picture_evidence.values()):
            semantic_identity = saved['identity']
    physical_facts = {'semantic': semantic_identity, 'input_binding': artifacts['__joint__'].get('input_binding'), 'audio': {s: {k: [{key: value for key, value in anchor.items() if key != 'semantic_visual_coverage'} for anchor in artifacts[s].get(k, [])] if k == 'semantic_time_anchors' else artifacts[s].get(k) for k in ('audio_duration_us', 'semantic_time_anchors', 'canonical_lower_track', 'visual_revision')} for s in slots}, 'compiler': e.EXECUTION_COMPILE_CONTRACT_VERSION, 'physical_binding_contract': e.PHYSICAL_BINDING_CONTRACT_VERSION, 'semantic_projection': 5, 'editing_profile': str(artifacts.get('__joint__', {}).get('editing_profile', '')), 'visible_repetition_maximum_ratio': 0.0}
    physical_identity = _identity(physical_facts)

    def pending_input():
        input_binding = copy.deepcopy(artifacts['__joint__'].get('input_binding', {}))
        input_binding['physical_binding_contract_version'] = e.PHYSICAL_BINDING_CONTRACT_VERSION
        input_binding['physical_rebind_attempt'] = prior_rebind_attempt + (1 if physical_rebind_anchors else 0)
        if physical_rebind_anchors:
            input_binding['physical_rebind_semantic_identity'] = semantic_identity
            input_binding['physical_rebind_scope_identity'] = _identity({str(slot): sorted(set((str(anchor_id) for anchor_id in anchor_ids))) for slot, anchor_ids in physical_rebind_anchors.items() if anchor_ids})
        elif prior_rebind_semantic_identity:
            input_binding['physical_rebind_semantic_identity'] = prior_rebind_semantic_identity
        if not physical_rebind_anchors and prior_rebind_scope_identity:
            input_binding['physical_rebind_scope_identity'] = prior_rebind_scope_identity
        return {'operation_id': operation_id, 'slots': list(slots), 'input_binding': input_binding, 'visual_options': copy.deepcopy(artifacts), 'source_identities': copy.deepcopy(sources), 'semantic_request': copy.deepcopy(base['model_input']), 'binding_options': copy.deepcopy(pool), 'retained_packaging': copy.deepcopy(fixed_packaging)}

    def stop(certificate, *, binding_options=None, decisions=None, duration_hints=None, playback_continuations=None):
        old['pending_arrangement_input'] = {**pending_input(), 'matched_binding_options': copy.deepcopy(binding_options), 'binding_decisions': copy.deepcopy(decisions or fixed), 'duration_hints': copy.deepcopy(duration_hints), 'playback_continuations': copy.deepcopy(playback_continuations or {}), 'fixed_visual_decisions': copy.deepcopy(fixed), 'binding_failure': {**copy.deepcopy(certificate), 'input_identity': physical_identity}}
        old['semantic_matching'].pop('physical_failure', None)
        old['semantic_matching'].pop('compiled_input_identity', None)
        checkpoint = json.loads(json.dumps(old, ensure_ascii=False))
        e.write_json_batch({model_result_path: checkpoint}, allowed_root=package_root / 'REDACTED_1')
        failure = e.JointBindingGap(checkpoint['pending_arrangement_input']['binding_failure'])
        failure.checkpoint = checkpoint
        failure.model_call_count = calls
        raise failure
    calls = 0
    model_seconds = image_seconds = 0.0
    image_input = e._empty_visual_image_input()
    deterministic_quick_cut = str(artifacts.get('__joint__', {}).get('editing_profile', '')) == 'deterministic_quick_cut_v1'

    def check_content_boundary(approvals, *, complete=False):
        gaps = e._observed_semantic_gaps(slots, artifacts, pool, approvals, fixed, complete=complete)
        if not gaps:
            return
        stop({'failure_kind': 'observed_visual_mismatch', 'message': 'REDACTED_66', 'material_set_infeasible_proven': False, 'local_visual_gaps': gaps})
    recovered_reference = False
    if same_user_requirements and (not semantic_review_needs_refresh) and (old.get('operation_id') == operation_id):
        recovered_reference = _retain_selected_references(e, package_root, operation_id, saved.get('request_input', {}), old.get('semantic_request', {}))
        if recovered_reference:
            old['semantic_matching'] = saved
            old['semantic_request']['creator_editing_models_by_slot'] = copy.deepcopy(saved['request_input']['creator_editing_models_by_slot'])
            for context in old['semantic_request']['creator_editing_models_by_slot'].values():
                _restore_registered_reference_timelines(context, saved['request_input'].get('creator_editing_model_timeline_pools', {}))
    if saved.get('compiled_input_identity') == physical_identity and old.get('result') and (not any(reopened_gap_anchors.values())) and (set(base['model_input']['packaging_conditions_by_slot']) <= set(fixed_packaging)):
        check_content_boundary(semantic_fixed)
        if recovered_reference:
            e.write_json_batch({model_result_path: old}, allowed_root=package_root)
        return {'result': copy.deepcopy(old['result']), 'shortlist': copy.deepcopy(old['arrangement_input']['shortlist']), 'model_call_count': 0, 'model_seconds': 0, 'image_seconds': 0, 'image_input': e._empty_visual_image_input()}
    failure = optional_saved_object(old, 'pending_arrangement_input').get('binding_failure', {})
    pending_direct_binding_review = failure.get('failure_kind') in {'direct_binding_physical_gap', 'selected_picture_capacity_insufficient'} and bool(direct_binding_repair_identity) and (saved.get('reviewed_direct_binding_repair_identity') != direct_binding_repair_identity)
    if failure.get('input_identity') == physical_identity and (not physical_rebind_anchors) and (not pending_direct_binding_review) and (not (deterministic_quick_cut and failure.get('failure_kind') == 'observed_visual_mismatch')):
        reviewed_direct_gap = _reviewed_direct_binding_exhaustion(failure, saved, direct_binding_repair_identity)
        if reviewed_direct_gap:
            failure = copy.deepcopy(failure)
            failure.update({'failure_kind': 'observed_visual_candidates_exhausted', 'message': 'REDACTED_67', 'material_set_infeasible_proven': False, 'scope_basis': 'reviewed_direct_binding_observation_pool'})
            stop(failure)
        error = e.JointBindingGap(failure)
        error.checkpoint = stored_record
        raise error
    legacy_failure = saved.get('physical_failure', {})
    if legacy_failure.get('input_identity') == physical_identity:
        stop({'failure_kind': 'direct_binding_physical_gap', 'message': legacy_failure['message'], 'local_visual_gaps': {}, 'material_set_infeasible_proven': False, 'scope_basis': 'legacy_failure_without_structured_local_scope'})
    check_content_boundary(semantic_fixed)
    needed = {slot: {a['anchor_id'] for a in artifacts[slot]['semantic_time_anchors'] if a['anchor_id'] not in fixed.get(slot, {}) and a['anchor_id'] not in semantic_fixed.get(slot, {})} for slot in slots}
    saved_scope_covers_needed = _saved_matching_scope_covers(saved.get('request_input', {}), needed)
    if saved.get('identity') == semantic_identity and saved_scope_covers_needed:
        returned = copy.deepcopy(saved['raw_result'])
        option_to_picture = saved['option_to_picture']
        request_input = saved['request_input']
        returned = _project_unrequested_packaging(returned, request_input)
        fixed = reopen_changed_physical_bindings(saved.get('fixed', fixed))
        semantic_fixed = _unpack_semantics(saved.get('retained_semantics', {}))
    else:
        offered_pool = observation_pool(e, slots, artifacts, pool, needed, repair_requirements=repair_observation_requirements, food_action_majority=_food_action_majority_requested(base['model_input']['current_visual_requirement']))
        if _food_action_majority_requested(base['model_input']['current_visual_requirement']):
            for majority_slot in slots:
                for majority_anchor in artifacts[majority_slot]['semantic_time_anchors']:
                    majority_anchor_id = majority_anchor['anchor_id']
                    if majority_anchor_id not in needed[majority_slot] or str(majority_anchor.get('voice_mode', '')) in {'original', 'silent'}:
                        continue
                    for row in offered_pool.get(majority_slot, []):
                        if _matches_required_broll_content_class(row, 'food_or_dish_action') and majority_anchor_id not in row.get('semantic_anchor_ids', []):
                            row.setdefault('semantic_anchor_ids', []).append(majority_anchor_id)
        _project_repair_anchor_eligibility(offered_pool, repair_observation_requirements, artifacts)
        _exclude_rejected_visual_options(offered_pool, rejections)
        for rejected_slot, rejection in rejections.items():
            if rejection.get('scope_kind') != 'uncommitted_selected_visual_anchors':
                continue
            excluded_by_anchor = {anchor_id: set(option_ids) for anchor_id, option_ids in rejection.get('rejected_anchor_visual_options', {}).items()}
            revised_rows = []
            for row in offered_pool.get(rejected_slot, []):
                row = copy.deepcopy(row)
                row['semantic_anchor_ids'] = [anchor_id for anchor_id in row.get('semantic_anchor_ids', []) if row.get('visual_option_id') not in excluded_by_anchor.get(anchor_id, set())]
                if row['semantic_anchor_ids']:
                    revised_rows.append(row)
            offered_pool[rejected_slot] = revised_rows
        to_observe = [row for slot in slots for row in offered_pool[slot]]
        image_input = e._empty_visual_image_input()
        if to_observe:
            if not permit_model_call:
                raise e.StageContractError('REDACTED_68')
            started = time.perf_counter()
            image_input = e.visual_option_contact_sheets(package_root, to_observe)
            image_seconds = time.perf_counter() - started
        base, schema, request_input, option_to_picture = matching_request(e, slots, artifacts, current, offered_pool, image_input.get('option_to_image_page_mapping', {}), fixed, context=base, fixed_packaging=fixed_packaging, semantic_fixed=semantic_fixed, repair_requirements=repair_observation_requirements, visual_reviews=rejections)
        if same_user_requirements and (not semantic_review_needs_refresh or direct_binding_repair) and (old.get('operation_id') == operation_id):
            _retain_selected_references(e, package_root, operation_id, request_input, saved.get('request_input', {}) if direct_binding_repair else old.get('semantic_request', {}), local_repair=bool(direct_binding_repair))
        old_work_identity = {'kind': 'semantic_visual_matching', 'input': semantic_identity}
        if saved.get('identity') == semantic_identity and (not saved_scope_covers_needed):
            old_work_identity['requested_anchor_ids'] = {slot: sorted(ids) for slot, ids in needed.items() if ids}
        old_response = e.model_authoring.saved_response_record_for_work(response_record_path, old_work_identity)
        shot_evidence, reference_motion = ({}, {})
        framing_only = _framing_only_request(request_input)
        if old_response is None and request_input['pictures'] and (not framing_only):
            reference_motion = _attach_reference_motion(e.WORKSPACE_ROOT, request_input)
            routes = current.get('current_operation', {}).get('editing_routes_by_slot', {})
            limit = 16 if any((routes.get(slot) == 'music_led' for slot in slots)) else 3
            shot_evidence = _attach_transnet_evidence(package_root, request_input, option_to_picture, to_observe, limit=limit)
            if shot_evidence:
                request_input['task'] += 'REDACTED_69'
        work_identity = old_work_identity if not shot_evidence and (not reference_motion) else {**old_work_identity, 'shot_boundary_evidence': shot_evidence, 'reference_motion_evidence': reference_motion}
        previous_enriched = e.model_authoring.saved_response_record_for_work(response_record_path, work_identity) if work_identity != old_work_identity else None
        previous_ranked = e.model_authoring.saved_response_record_for_work(response_record_path, {**work_identity, 'picture_priority_version': 1}) if shot_evidence else None
        if old_response is None and previous_enriched is None and (previous_ranked is None):
            added_references = _attach_bound_creator_references(request_input, current.get('bound_reference_sample_ids_by_slot', {}))
            music_slots = [slot for slot in slots if current.get('current_operation', {}).get('editing_routes_by_slot', {}).get(slot) == 'music_led']
            if music_slots:
                request_input['music_led_slots'] = music_slots
                request_input['task'] += 'REDACTED_70'
            if added_references and (not framing_only):
                reference_motion = _attach_reference_motion(e.WORKSPACE_ROOT, request_input)
            if added_references or music_slots:
                work_identity = {**old_work_identity, 'shot_boundary_evidence': shot_evidence, 'reference_motion_evidence': reference_motion, 'bound_creator_references': added_references, 'music_led_slots': music_slots}
        if shot_evidence and previous_enriched is None:
            request_input['picture_priority_version'] = 1
            request_input['task'] += 'REDACTED_71'
            work_identity = {**work_identity, 'picture_priority_version': 1}
        if request_input['pictures'] or request_input['packaging']:
            if not permit_model_call:
                raise e.StageContractError('REDACTED_72')
            runner = e.model_authoring.CodexRunner(model=model, timeout_seconds=timeout_seconds)
            from scripts.aheng_trained_editing import production_editing_runner
            runner = production_editing_runner(runner)
            from scripts.aheng_editing_model import select_goal_context, context_for_goal, attach_selected_reference_evidence
            from scripts.aheng_music_led import bound_music_reference
            contexts = request_input.get('creator_editing_models_by_slot', {})
            goal_images = list(image_input['pages'])
            for goal_slot, goal_context in list(contexts.items()):
                goal_context = copy.deepcopy(goal_context)
                _restore_registered_reference_timelines(goal_context, request_input.get('creator_editing_model_timeline_pools', {}))
                story_path = package_root / 'REDACTED_73' / f'{goal_slot}_story.json'
                story = e.read_json(story_path)
                operation = e.current_operation_for_package(package_root)
                goal_context, _ = bound_music_reference(operation, goal_context)
                if story.get('creative_goal'):
                    goal_context = context_for_goal(goal_context, story['creative_goal'])
                elif not goal_context.get('creative_goal'):
                    goal_context = select_goal_context(goal_context, {'script': request_input.get('script', {}).get(goal_slot), 'pictures': request_input.get('pictures', {})}, e.execution_user_requirements_for_slot(base['model_input'], goal_slot), runner=runner, response_record_path=package_root / 'REDACTED_1' / f"REDACTED_62{operation['operation_id']}-{goal_slot}REDACTED_59", images=image_input['pages'])
                contexts[goal_slot] = goal_context
                goal_images = attach_selected_reference_evidence(goal_context, goal_images)
            base['model_input']['creator_editing_models_by_slot'] = copy.deepcopy(contexts)
            request_input['creator_editing_models_by_slot'], request_input['creator_editing_model_timeline_pools'] = _deduplicate_creator_editing_models_for_request(contexts)
            request_input['task'] += 'REDACTED_74'
            work_identity = {**work_identity, 'goal_reference_selection': contexts}
            started = time.perf_counter()
            reference_pages = _attach_current_editing_reference(e, request_input, goal_images)
            from scripts.aheng_editing_model import model_packaging_request, component_packaging_tasks, run_independent_packaging
            packaging_tasks = component_packaging_tasks(request_input, schema)
            if packaging_tasks:
                returned, decision_calls = run_independent_packaging(packaging_tasks, runner, images=reference_pages, response_record_path=response_record_path, work_identity=work_identity, component_steps=True)
            else:
                prompt = json.dumps(model_packaging_request(request_input), ensure_ascii=False, separators=(',', ':'))
                returned = runner(prompt, schema, images=reference_pages, response_record_path=response_record_path, work_identity=work_identity)
                decision_calls = 1
            model_seconds = time.perf_counter() - started
            calls = decision_calls + int(request_input.get('direct_upstream_guidance', {}).get('current_model_calls', 0))
        else:
            returned = {'paragraph_matches': {s: {a['id']: [] for a in rows if not a['fixed']} for s, rows in request_input['script'].items() if any((not a['fixed'] for a in rows))}, 'picture_framing': [], 'paragraph_context': {s: {a['id']: [] for a in rows if not a['fixed']} for s, rows in request_input['script'].items() if any((not a['fixed'] for a in rows))}, 'paragraph_coverage': {s: {a['id']: [] for a in rows if not a['fixed']} for s, rows in request_input['script'].items() if any((not a['fixed'] for a in rows))}}
        retained_framing = _retained_picture_framing(e, saved, previous_approvals, request_input, rejections, previous_operation_id=old.get('operation_id'), operation_id=operation_id)
        saved = {'identity': semantic_identity, 'raw_result': copy.deepcopy(returned), 'retained_picture_framing': retained_framing, 'option_to_picture': option_to_picture, 'request_input': request_input, 'fixed': copy.deepcopy(fixed), 'retained_semantics': _pack_semantics(semantic_fixed), 'reviewed_direct_binding_repair_identity': direct_binding_repair_identity, 'reviewed_rejections': copy.deepcopy(rejections), 'reviewed_packaging_rejections': {**copy.deepcopy(saved.get('reviewed_packaging_rejections', {})), **{slot: revision for slot in slots if (revision := e._packaging_rejection_for_native(old, slot, operation_id)).get('scope_kind') == 'packaging'}, **copy.deepcopy(old.get('packaging_rejection', {}))}}
        old.update(operation_id=operation_id, schema_version=11, semantic_matching=saved, package={'root': str(package_root), 'name': package_name}, slots=slots, pending_arrangement_input=pending_input())
        e.write_json_batch({model_result_path: old}, allowed_root=package_root / 'REDACTED_1')
    if request_input and (not packaging_arrangement):
        returned = _project_unrequested_packaging(returned, request_input)
        try:
            returned = expand_response(returned, request_input, base)
        except ValueError as exc:
            raise e.StageContractError(str(exc)) from exc
        returned = _complete_direct_binding_support_matches(returned, request_input, repair_observation_requirements)
        returned = _retain_framing_only_source_matches(returned, request_input)
    chosen_packaging = {**returned.get('slot_packaging', {}), **fixed_packaging}
    for slot in base['model_input']['packaging_conditions_by_slot']:
        e.validate_execution_packaging(current['current_text'][slot], chosen_packaging.get(slot), current['packaging_timing_plans'][slot], final_visual_binding=False, enforce_count=not bool(artifacts[slot].get('visual_revision')))
    if packaging_arrangement:

        def visual_windows(decision):
            if not isinstance(decision, dict):
                return []
            rows = [*decision.get('demonstrations', []), *(item for sequence in decision.get('attempt_sequences', []) for item in sequence.get('items', []))]
            return [(row['visual_candidate_id'], row['start'], row['end']) for row in rows]
        changed_visual_slots = [slot for slot in slots if visual_windows(chosen_packaging.get(slot)) != visual_windows(old.get('result', {}).get('slot_packaging', {}).get(slot))]
        if changed_visual_slots:
            for slot in changed_visual_slots:
                visible_candidates = {str(row.get('visual_candidate_id', '')).strip() for row in packaging_arrangement.get('physical_feasibility', {}).get('slots', {}).get(slot, []) if isinstance(row, dict) and str(row.get('visual_candidate_id', '')).strip()}
                requested_candidates = {candidate_id for candidate_id, _start, _end in visual_windows(chosen_packaging.get(slot))}
                outside = sorted(requested_candidates - visible_candidates)
                if outside:
                    raise e.StageContractError(f'{slot}REDACTED_75' + ', '.join(outside))
    if packaging_arrangement:
        result = copy.deepcopy(old['result'])
        result['slot_packaging'] = copy.deepcopy(chosen_packaging)
        old['result'] = result
        paired = copy.deepcopy(packaging_arrangement)
        paired['input_binding'] = copy.deepcopy(artifacts['__joint__'].get('input_binding', {}))
        old['arrangement_input'] = paired
        old.pop('arrangement_failure', None)
        for slot in chosen_packaging:
            old.get('packaging_rejection', {}).pop(slot, None)
        if not old.get('packaging_rejection'):
            old.pop('packaging_rejection', None)
        old.pop('pending_arrangement_input', None)
        e.write_json_batch({model_result_path: old}, allowed_root=package_root / 'REDACTED_1')
        return {'result': result, 'shortlist': copy.deepcopy(packaging_arrangement['shortlist']), 'model_call_count': calls, 'model_seconds': model_seconds, 'image_seconds': image_seconds, 'image_input': image_input}
    framing = {}
    for row in returned['picture_framing']:
        pid = row['picture_id']
        if pid in framing:
            raise e.StageContractError('REDACTED_76' + pid)
        framing[pid] = row['composition']
    approvals = _capture_semantics(e, returned, request_input, option_to_picture, pool, artifacts, sources, known_context=semantic_fixed)
    _apply_retained_picture_framing(approvals, saved.get('retained_picture_framing', {}))
    for repair_slot, repair_rows in direct_binding_repair.items():
        for repair_anchor in repair_rows:
            previous = previous_approvals.get(repair_slot, {}).get(repair_anchor)
            current_approval = approvals.get(repair_slot, {}).get(repair_anchor)
            if previous and current_approval:
                approvals[repair_slot][repair_anchor] = _merge_direct_binding_repair_approval(previous, current_approval)
    resolved = copy.deepcopy(semantic_fixed)
    for slot, rows in approvals.items():
        resolved.setdefault(slot, {}).update(rows)
    saved['resolved_semantics'] = _pack_semantics(resolved)
    saved['evidence_contract'] = 3
    paired_request_picture_evidence = _paired_picture_evidence(e, saved, old) or {}
    projection_evidence = dict(picture_evidence)
    for option_id, picture_id in saved.get('option_to_picture', {}).items():
        if picture_id in paired_request_picture_evidence:
            projection_evidence[option_id] = paired_request_picture_evidence[picture_id]
    _project_coverage(e, slots, artifacts, pool, sources, resolved, evidence=projection_evidence, evidence_aliases={oid: [signature] for oid, signature in picture_evidence.items()})
    e.write_json_batch({model_result_path: old}, allowed_root=package_root / 'REDACTED_1')
    composition_by_anchor = {}
    matched_candidates = {}
    selected_pool = {}
    request_input = saved.get('request_input', {})
    request_eligible_sets = request_input.get('eligible_sets', {})
    offered_picture_ids_by_anchor = {}
    for request_slot, script_rows in request_input.get('script', {}).items():
        for script_row in script_rows:
            eligible_set = str(script_row.get('eligible_set', ''))
            if not eligible_set:
                continue
            offered_picture_ids_by_anchor[str(request_slot), str(script_row.get('id', ''))] = {str(picture_id) for picture_id in request_eligible_sets.get(eligible_set, []) if str(picture_id)}
    option_to_picture = saved.get('option_to_picture', {})
    durable_option_ids_by_anchor = {(str(slot), str(anchor.get('anchor_id', ''))): {str(option_id) for option_id in [*anchor.get('semantic_paragraph_options', []), *[option_id for coverage in anchor.get('semantic_visual_coverage', []) for option_id in coverage.get('visual_option_ids', [])]] if str(option_id)} for slot in slots for anchor in artifacts.get(slot, {}).get('semantic_time_anchors', [])}
    repair_excluded_sources_by_anchor = {(str(slot), str(anchor_id)): {str(occupied.get('source_id', '')).replace('\\', '/').casefold() for occupied in state.get('occupied_source_ranges', []) if isinstance(occupied, dict) and occupied.get('source_id') and (occupied.get('exclusion_scope') == 'entire_source')} for slot, anchors in direct_binding_repair.items() for anchor_id, state in anchors.items()}
    _exclude_rejected_visual_options(pool, rejections)
    for slot in slots:
        selected_pool[slot] = []
        fixed_ids = {s['visual_option_id'] for d in fixed.get(slot, {}).values() for s in d.get('selected_shots', [])}
        for row in pool[slot]:
            anchors = []
            canonical = row['source_slice_basis'].startswith('REDACTED_4')
            character_carrier = row.get('character_speaker_carrier') is True
            if not canonical:
                current_signature = projection_evidence[row['visual_option_id']]
                picture_id = str(option_to_picture.get(row['visual_option_id'], ''))
                for aid, approval in resolved.get(slot, {}).items():
                    if row['source_id'].replace('\\', '/').casefold() in repair_excluded_sources_by_anchor.get((str(slot), str(aid)), set()):
                        continue
                    offered_to_anchor = picture_id in offered_picture_ids_by_anchor.get((str(slot), str(aid)), set())
                    durably_approved = row['visual_option_id'] in durable_option_ids_by_anchor.get((str(slot), str(aid)), set())
                    signature = next((value for value in (current_signature, picture_evidence[row['visual_option_id']]) if value in approval['pictures']), current_signature)
                    if offered_to_anchor and paired_request_picture_evidence.get(picture_id) in approval['pictures']:
                        signature = paired_request_picture_evidence[picture_id]
                    if (aid in row['semantic_anchor_ids'] or offered_to_anchor or durably_approved) and signature in approval['pictures']:
                        anchors.append(aid)
                        composition_by_anchor[slot, aid, row['visual_option_id']] = approval['pictures'][signature]
            if anchors:
                for aid in anchors:
                    matched_candidates.setdefault(slot, {}).setdefault(aid, []).append(row['visual_candidate_id'])
            if canonical or character_carrier or row['visual_option_id'] in fixed_ids or anchors:
                selected_pool[slot].append({**row, 'semantic_anchor_ids': row['semantic_anchor_ids'] if canonical or character_carrier or row['visual_option_id'] in fixed_ids else anchors})
    check_content_boundary(resolved, complete=True)
    fixed_sources = []
    for slot, spans in e._accepted_visual_occupancy(old).items():
        for span in spans:
            owners = span.get('selection_anchor_ids', [])
            if owners and all((aid in fixed.get(slot, {}) for aid in owners)):
                fixed_sources.append(span)
    e._project_packaging_visual_windows(slots, artifacts, chosen_packaging, base['model_input']['packaging_conditions_by_slot'], pool, selected_pool)
    all_options = {r['visual_option_id']: r for rows in selected_pool.values() for r in rows}
    minimum_independent = {(slot, anchor_id): 1 for slot, rows in current_gap_requirements.items() for anchor_id, requirement in rows.items() if requirement.get('required_broll_content_class')}
    for slot in slots:
        for anchor in artifacts[slot].get('semantic_time_anchors', []):
            if str(anchor.get('voice_mode', '')) != 'original':
                continue
            anchor_id = str(anchor.get('anchor_id', ''))
            options = [row for row in selected_pool.get(slot, []) if anchor_id in row.get('semantic_anchor_ids', [])]
            edge_requirement = e._visual_edge_coverage_requirement(anchor, options)
            if edge_requirement:
                key = (slot, anchor_id)
                minimum_independent[key] = max(int(minimum_independent.get(key, 0)), len(edge_requirement))
    try:
        shortlist = e._bind_semantic_picture_sources(slots, artifacts, fixed, options_by_slot=selected_pool, semantic_matches=matched_candidates, reserved_sources=fixed_sources, minimum_independent_by_anchor=minimum_independent, prefer_food_closeups=_food_action_majority_requested(base['model_input']['current_visual_requirement']))
    except e.StageContractError as exc:
        if not getattr(exc, 'certificate', None):
            raise
        stop(exc.certificate, binding_options=selected_pool)
    if same_user_requirements and old.get('operation_id') == operation_id and (old.get('arrangement_input', {}).get('physical_binding_contract_version') == e.PHYSICAL_BINDING_CONTRACT_VERSION):
        _retain_bound_source_placements(shortlist, old.get('arrangement_input', {}).get('shortlist', {}), fixed, artifacts, selected_pool)
    decisions = copy.deepcopy(fixed)
    for slot in slots:
        for aid, ids in shortlist['allowlist'][slot].items():
            if aid in fixed.get(slot, {}):
                continue
            shots = []
            manifest = shortlist['slots'][slot].get(aid, {})
            placements = list(manifest.get('bound_source_placements', []))
            for _cid, option in e._bound_candidate_options(aid, ids, selected_pool[slot], manifest):
                canonical = option['source_slice_basis'].startswith('REDACTED_4')
                character_composition = None
                if option.get('character_speaker_carrier') is True:
                    suggested = e.food_crop(option) or {}
                    character_composition = {'scale': float(suggested.get('scale', 1.0)), 'transform_x': float(suggested.get('transform_x', 0.0)), 'transform_y': float(suggested.get('transform_y', 0.0)), 'subject': 'question_answer_or_real_reaction', 'face_policy': 'allow'}
                play = next((p for p in placements if p.get('visual_option_id') == option['visual_option_id']), None)
                if play is not None:
                    placements.remove(play)
                shots.append({'visual_option_id': option['visual_option_id'], 'source_start_us': None if canonical else play['source_start_us'] if play else option['source_start_us'], 'composition': None if canonical else character_composition if character_composition is not None else composition_by_anchor[slot, aid, option['visual_option_id']]})
            decisions.setdefault(slot, {})[aid] = {'selected_shots': shots}
    try:
        if deterministic_quick_cut:
            actual = arrange_deterministic_quick_cut(slots, artifacts, decisions, selected_pool, duration_hints=shortlist['slots'])
            witness = {'proof': 'deterministic_quick_cut_positive_binding', 'slots': actual}
        else:
            witness = check_bound_overlay(slots, artifacts, decisions, selected_pool, all_options, shortlist.get('playback_continuation_owner_by_slot', {}), explain=False, duration_hints=shortlist['slots'])
    except (ArrangementInfeasible, ArrangementUnresolved) as exc:
        physical = copy.deepcopy(getattr(exc, 'certificate', {}))
        stop({'failure_kind': 'direct_binding_physical_gap', 'message': str(exc), 'material_set_infeasible_proven': False, 'physical_failure': physical, 'local_visual_gaps': {s: {aid: {'reason': str(exc)} for aid in ids} for s, ids in physical.get('affected_anchors', {}).items()}}, binding_options=selected_pool, decisions=decisions, duration_hints=shortlist['slots'], playback_continuations=shortlist.get('playback_continuation_owner_by_slot', {}))
    result = {'slot_visual_decisions': decisions}
    packaging = chosen_packaging
    if packaging:
        result['slot_packaging'] = packaging
    semantic_request = copy.deepcopy(base['model_input'])
    if saved.get('request_input', {}).get('creator_editing_models_by_slot'):
        semantic_request['creator_editing_models_by_slot'] = copy.deepcopy(saved['request_input']['creator_editing_models_by_slot'])
        for context in semantic_request['creator_editing_models_by_slot'].values():
            _restore_registered_reference_timelines(context, saved['request_input'].get('creator_editing_model_timeline_pools', {}))
    semantic_request['playback_continuation_owner_by_slot'] = copy.deepcopy(shortlist.get('playback_continuation_owner_by_slot', {}))
    semantic_request['candidate_sets'] = {}
    set_ids = {}
    for slot in slots:
        bindings = {}
        for aid, ids in shortlist['allowlist'][slot].items():
            sid = set_ids.setdefault(tuple(ids), f'REDACTED_77{len(set_ids) + 1}')
            semantic_request['candidate_sets'][sid] = list(ids)
            bindings[aid] = sid
        semantic_request['legal_visual_candidate_catalog'][slot]['anchor_candidate_set_ids'] = bindings
    old.update(result=result, semantic_request=semantic_request, source_identities=sources, arrangement_input={'operation_id': operation_id, 'slots': slots, 'input_binding': artifacts['__joint__'].get('input_binding'), 'visual_options': artifacts, 'shortlist': shortlist, 'binding_options': selected_pool, 'binding_decisions': decisions, 'physical_feasibility': witness, 'physical_compile_contract_version': e.EXECUTION_COMPILE_CONTRACT_VERSION, 'physical_binding_contract_version': e.PHYSICAL_BINDING_CONTRACT_VERSION, 'binding_identity': e._arrangement_binding_identity(decisions, all_options), 'physical_feasibility_scope': 'compiled_visible_timeline', 'source_identities': sources}, model_call={'actual_request_count': calls, 'elapsed_seconds': model_seconds, 'input_text_characters': len(json.dumps(request_input, ensure_ascii=False)), 'reused_anchor_count': sum(map(len, fixed.values()))})
    remaining_rejections = copy.deepcopy(rejections)
    for slot, rows in decisions.items():
        rejection = remaining_rejections.get(slot)
        if rejection:
            pending = [aid for aid in rejection.get('anchor_ids', list(rows)) if aid not in rows]
            if pending:
                rejection['anchor_ids'] = pending
            else:
                del remaining_rejections[slot]
    if remaining_rejections:
        old['workflow_rejection'] = remaining_rejections
    else:
        old.pop('workflow_rejection', None)
    for slot in chosen_packaging:
        old.get('packaging_rejection', {}).pop(slot, None)
    if not old.get('packaging_rejection'):
        old.pop('packaging_rejection', None)
    semantic_facts['packaging_rejections'] = copy.deepcopy(old.get('packaging_rejection', {}))
    semantic_facts['rejections'] = remaining_rejections
    semantic_facts['active_direct_binding_repair'] = {}
    old['semantic_matching']['identity'] = _identity(semantic_facts)
    old['semantic_matching'].pop('reviewed_direct_binding_repair_identity', None)
    physical_facts['semantic'] = old['semantic_matching']['identity']
    old['semantic_matching']['compiled_input_identity'] = _identity(physical_facts)
    old['semantic_matching'].pop('physical_failure', None)
    old.pop('pending_arrangement_input', None)
    _clear_repaired_selection_gaps(old, reopened_gap_anchors)
    e.write_json_batch({model_result_path: old}, allowed_root=package_root / 'REDACTED_1')
    return {'result': result, 'shortlist': shortlist, 'model_call_count': calls, 'model_seconds': model_seconds, 'image_seconds': image_seconds, 'image_input': image_input}
