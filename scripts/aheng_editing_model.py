from __future__ import annotations
import argparse
import copy
import hashlib
from functools import lru_cache
import json
import math
import re
import sys
from pathlib import Path
from typing import Any
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
BUILT = ROOT / 'training' / 'REDACTED_1' / 'built'
from scripts.build_aheng_editing_training import material_catalog_path, expression_component_inventory
from scripts.aheng_material_selection import selectable_material_catalog
from scripts.aheng_spoken_presentation import SPOKEN_PHRASE_TASK, spoken_presentation_contract
CATALOG = material_catalog_path()
TIMELINES = BUILT / 'REDACTED_2'
WRITER_SFT = ROOT / 'training' / 'REDACTED_3' / 'sft'
CREATOR_PREFIXES = {'liangliang_': 'ait_liangliang', 'xiaomu_': 'xiaomu_tebieku', 'xiebrorou_': 'xiebrorou', 'dingding_': 'dingdingdang_ganfanle', 'dingdingdang_': 'dingdingdang_ganfanle', 'xiuming_': 'xiuming', 'li_xiaopang_': 'li_xiaopang', 'ato_': 'ato'}
FOUR_CREATOR_IDS = ('ait_liangliang', 'xiaomu_tebieku', 'xiebrorou', 'dingdingdang_ganfanle')
VOICE_METHOD_POOL = 'voice_method_pool'
ATMOSPHERE_BGM = 'atmosphere_bgm'
GOAL_DIRECTED = 'goal_directed'
ATMOSPHERE_CREATOR_IDS = ('xiuming', 'li_xiaopang', 'ato')
SHOT_TASKS = {'establish_scene': 'REDACTED_4', 'provide_evidence': 'REDACTED_5', 'advance_action': 'REDACTED_6', 'amplify_reaction': 'REDACTED_7', 'contrast_reveal': 'REDACTED_8', 'build_atmosphere': 'REDACTED_9', 'bridge_transition': 'REDACTED_10'}

def sound_usage_reference_table(reference: dict) -> dict:
    items = reference.get('items') if isinstance(reference, dict) else None
    top = ('inventory_id', 'name', 'creator_visible', 'display_duration_seconds')
    if not isinstance(items, list) or len(items) < 2 or any((not isinstance(item, dict) or set(item) != {*top, 'reiyo_usage'} or (not isinstance(item['reiyo_usage'], dict)) for item in items)):
        return copy.deepcopy(reference)
    usages = [item['reiyo_usage'] for item in items]
    common_keys = [key for key in usages[0] if all((key in usage for usage in usages))]
    shared = {key: usages[0][key] for key in common_keys if all((usage[key] == usages[0][key] for usage in usages))}
    varying = [key for key in common_keys if key not in shared]
    result = copy.deepcopy(reference)
    result['items_format'] = 'columns_v1'
    result['items_reading'] = 'REDACTED_11'
    result['items_columns'] = [*top, *('REDACTED_12' + key for key in varying), 'reiyo_usage.extra_fields']
    result['shared_reiyo_usage'] = copy.deepcopy(shared)
    result['items'] = [[*(copy.deepcopy(item[key]) for key in top), *(copy.deepcopy(item['reiyo_usage'][key]) for key in varying), {key: copy.deepcopy(value) for key, value in item['reiyo_usage'].items() if key not in common_keys}] for item in items]
    return result
PACKAGING_PRESENTATION_CONTRACT = {'joint_expression': 'REDACTED_13', 'reference': 'REDACTED_14', 'text': SPOKEN_PHRASE_TASK + 'REDACTED_15', 'emoji': 'REDACTED_16', 'effects': 'REDACTED_17', 'sound': 'REDACTED_18', 'review': 'REDACTED_19'}

def model_packaging_request(request: dict) -> dict:
    result = copy.deepcopy(request)
    result['presentation_contract'] = copy.deepcopy(PACKAGING_PRESENTATION_CONTRACT)
    result['spoken_phrase_presentation'] = spoken_presentation_contract()
    reference = result.get('expression_sound_usage_reference')
    if isinstance(reference, dict):
        result['expression_sound_usage_reference'] = sound_usage_reference_table(reference)
    seen = {}
    shared = False
    for slot, conditions in result.get('packaging', {}).items():
        if not isinstance(conditions, dict):
            continue
        for sound in conditions.get('sound_catalog', {}).values():
            if isinstance(sound, dict) and sound.get('waveform_observation'):
                sound['waveform_observation'] = model_waveform_observation(sound['waveform_observation'])
        escaped_slot = str(slot).replace('REDACTED_20', 'REDACTED_21').replace('/', 'REDACTED_22')
        fields = [(conditions, 'sound_catalog', f'REDACTED_23{escaped_slot}/sound_catalog')]
        expression = conditions.get('expression')
        if isinstance(expression, dict):
            fields.extend(((expression, key, f'REDACTED_23{escaped_slot}/expression/{key}') for key in ('instructions', 'native_capabilities')))
        for parent, key, pointer in fields:
            if key not in parent or not parent[key] or (isinstance(parent[key], dict) and set(parent[key]) == {'same_as'}):
                continue
            identity = (key, json.dumps(parent[key], ensure_ascii=False, sort_keys=True))
            if identity in seen:
                parent[key] = {'same_as': seen[identity]}
                shared = True
            else:
                seen[identity] = pointer
    if shared:
        result['packaging_shared_fields_reading'] = 'REDACTED_24'
    return result

def independent_packaging_tasks(request: dict, schema: dict, *, include_single=False) -> list[dict]:
    packaging = request.get('packaging', {})
    if len(packaging) < (1 if include_single else 2) or request.get('pictures') or (not request.get('script')) or any(request.get('eligible_sets', {}).values()) or any((not anchor.get('fixed') for anchors in request.get('script', {}).values() for anchor in anchors)):
        return []
    output = schema.get('properties', {}).get('slot_packaging', {})
    if set(output.get('properties', {})) != set(packaging):
        return []

    def expand(value, active=()):
        if isinstance(value, dict) and set(value) == {'same_as'}:
            pointer = value['same_as']
            if not pointer.startswith('REDACTED_25') or pointer in active:
                raise ValueError('REDACTED_26' + pointer)
            target = request
            for part in pointer[2:].split('/'):
                target = target[part.replace('REDACTED_22', '/').replace('REDACTED_21', 'REDACTED_20')]
            return expand(target, (*active, pointer))
        if isinstance(value, dict):
            return {key: expand(item, active) for key, item in value.items()}
        if isinstance(value, list):
            return [expand(item, active) for item in value]
        return copy.deepcopy(value)
    tasks = []
    for slot, conditions in packaging.items():
        child = copy.deepcopy(request)
        child['packaging'] = {slot: expand(conditions)}
        child.pop('packaging_shared_fields_reading', None)
        child_schema = copy.deepcopy(schema)
        child_output = child_schema['properties']['slot_packaging']
        child_output['properties'] = {slot: child_output['properties'][slot]}
        child_output['required'] = [slot]
        definitions = child_schema.pop('REDACTED_27', {})
        reachable = set()

        def visit(value):
            if isinstance(value, dict):
                ref = value.get('REDACTED_28', '')
                if ref.startswith('REDACTED_29'):
                    key = ref[len('REDACTED_29'):].replace('REDACTED_22', '/').replace('REDACTED_21', 'REDACTED_20')
                    if key not in reachable:
                        reachable.add(key)
                        visit(definitions[key])
                for item in value.values():
                    visit(item)
            elif isinstance(value, list):
                for item in value:
                    visit(item)
        visit(child_schema)
        child_schema['REDACTED_27'] = {key: value for key, value in definitions.items() if key in reachable}
        tasks.append({'slot': slot, 'model_input': child, 'output_schema': child_schema})
    return tasks
PACKAGING_SOUND_FIELDS = ('sound_id', 'sound_anchor_id', 'sound_selection')

def _used_packaging_schema(schema):
    schema = copy.deepcopy(schema)
    definitions = schema.pop('REDACTED_27', {})
    used = set()

    def visit(value):
        if isinstance(value, dict):
            ref = value.get('REDACTED_28', '')
            if ref.startswith('REDACTED_29'):
                key = ref[len('REDACTED_29'):].replace('REDACTED_22', '/').replace('REDACTED_21', 'REDACTED_20')
                if key not in used:
                    used.add(key)
                    visit(definitions[key])
            for item in value.values():
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)
    visit(schema)
    schema['REDACTED_27'] = {key: value for key, value in definitions.items() if key in used}
    return schema

def select_joint_execution(options, *, binding):
    from scripts.aheng_trained_editing import load_joint_comparison
    from scripts.aheng_joint_transfer import rank_bundles
    model = load_joint_comparison(binding)
    for option in options:
        comparison = option['plan']['comparison']
        if comparison.get('comparison') is not True or comparison['spoken_sha'] != option['speech_sha'] or len(option['events']) != len(option['plan']['packaging']['performance']['caption_clock']):
            raise ValueError('REDACTED_300')
        for observation, line in zip(option['events'], option['plan']['packaging']['performance']['caption_clock']):
            if observation['inputs']['spoken'] != line['text'] or any((observation[k] != line[k] for k in ('start_us', 'end_us'))):
                raise ValueError('REDACTED_301')
    plan, trace = rank_bundles(options, model)
    trace.update(stage=model['stage'], production_consumer=model['production_consumer'], model_sha256=binding['sha256'], usage=model['usage'])
    return (plan, trace)

def demonstration_media(clip, *, start_us, end_us, role, rate=12, width=270, height=480):
    import av
    import numpy as np
    if role not in ('reference', 'source') or not 0 <= start_us < end_us or rate <= 0:
        raise ValueError('REDACTED_302')
    path = Path(clip).resolve(strict=True)
    frames, pts = ([], [])
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        stream.thread_count = 2
        if start_us:
            container.seek(int(start_us / 1000000.0 / stream.time_base), stream=stream)
        for frame in container.decode(stream):
            if frame.pts is None:
                continue
            time = round(frame.time * 1000000.0)
            if time >= end_us:
                break
            if time < start_us + round(len(pts) * 1000000.0 / rate):
                continue
            angle = int(frame.rotation)
            w, h = (height, width) if abs(angle) == 90 else (width, height)
            bgr = frame.to_ndarray(width=w, height=h, format='bgr24')
            frames.append(np.rot90(bgr, angle // 90) if angle else bgr)
            pts.append(time)
    if len(pts) < 2 or any((a >= b for a, b in zip(pts, pts[1:]))):
        raise ValueError('REDACTED_303')
    sr = 24000
    audio = np.empty(0, dtype=np.float32)
    samples = 0
    with av.open(str(path)) as container:
        if container.streams.audio:
            stream = container.streams.audio[0]
            stream.thread_count = 1
            if start_us > 100000:
                container.seek(int((start_us - 100000) / 1000000.0 / stream.time_base), stream=stream)
            res = av.AudioResampler(format='flt', layout='mono', rate=sr)
            audio = np.zeros(round((end_us - start_us) * sr / 1000000.0), np.float32)

            def copy_sample(chunk):
                if chunk.pts is None:
                    return 0
                pos = round((chunk.time - start_us / 1000000.0) * sr)
                z = chunk.to_ndarray().reshape(-1)
                a, b = (max(-pos, 0), min(len(z), len(audio) - pos))
                if b <= a:
                    return 0
                audio[pos + a:pos + b] = z[a:b]
                return b - a
            for frame in container.decode(stream):
                if frame.time is not None and frame.time > end_us / 1000000.0 + 0.05:
                    break
                for chunk in res.resample(frame):
                    samples += copy_sample(chunk)
            for chunk in res.resample(None):
                samples += copy_sample(chunk)
    if role == 'reference' and (not samples):
        raise ValueError('REDACTED_304')
    return dict(source=str(path), source_size=path.stat().st_size, role=role, frames=np.stack(frames), pts=np.array(pts, dtype=np.int64) / 1000000.0, audio=audio, samples=samples, sample_rate=sr, lo=start_us / 1000000.0, hi=end_us / 1000000.0)

def demonstration_inputs(reference, raw_clips, speech, words, *, reference_events, encoder):
    import numpy as np

    def evidence(m, role):
        f, p = (m['frames'], m['pts'])
        if len(f) < 2 or len(f) != len(p) or (not np.all(np.diff(p) > 0)) or (p[0] < m['lo'] - 1e-06) or (p[-1] >= m['hi']) or (m.get('role', role) != role):
            raise ValueError('REDACTED_305')
        x = m['audio']
        if role == 'reference' and (not m['samples'] or not len(x)):
            raise ValueError('REDACTED_306')
        return encoder(source=str(m['source']), frames=f, pts=p, audio=x, sample_rate=int(m['sample_rate']), start=float(m['lo']), end=float(m['hi']), role=role)
    if not words or not len(speech['audio']):
        raise ValueError('REDACTED_307')
    anchors = [{k: w[k] for k in ('id', 'text', 'start_us', 'end_us')} for w in words]
    if not all((0 <= w['start_us'] < w['end_us'] for w in anchors)):
        raise ValueError('REDACTED_308')
    observed = evidence(reference, 'reference')
    candidates = {}
    for key, raw in raw_clips:
        if Path(str(raw['source'])).resolve() == Path(str(reference['source'])).resolve() or key in candidates:
            raise ValueError('REDACTED_309')
        candidates[key] = evidence(raw, 'source')
    if not candidates:
        raise ValueError('REDACTED_310')
    return {'demonstration': observed, 'source_candidates': candidates, 'reference_events': reference_events, 'semantic_anchor_ids': [a['id'] for a in anchors], 'speech': {'clock': anchors, 'audio': speech['audio'], 'sample_rate': int(speech['sample_rate'])}}

def joint_sound_bindings(task, planned):
    if not task.get('joint_choice'):
        raise ValueError('REDACTED_311')
    events = planned['slot_packaging'][task['slot']]['events']
    answer = {'sound_bindings': {str(i): {k: e[k] for k in PACKAGING_SOUND_FIELDS} for i, e in enumerate(events) if _event_sound_schema(task, e['kind'])}}
    return apply_packaging_sound_bindings(task, planned, answer)

def expression_planning_task(task, *, joint_inputs=None):
    if joint_inputs is not None:
        slot = task['slot']
        request = copy.deepcopy(task['model_input'])
        expression = request['packaging'][slot]
        if not expression.get('sound_catalog') or not joint_inputs.get('semantic_anchor_ids'):
            raise ValueError('REDACTED_312')
        expression['joint_inputs'] = joint_inputs
        request['task'] = 'REDACTED_313'
        return {**task, 'model_input': request, 'joint_choice': True, 'decision_stage': 'content_package_expression_planning', 'production_consumer': 'scripts.aheng_editing_model.sound_binding_task'}
    slot = task['slot']
    request = copy.deepcopy(task['model_input'])
    request.pop('expression_sound_usage_reference', None)
    request['packaging'][slot].pop('sound_catalog', None)
    request['task'] = 'REDACTED_314'
    schema = copy.deepcopy(task['output_schema'])

    def without_sound(value):
        if isinstance(value, dict):
            properties = value.get('properties')
            if isinstance(properties, dict) and 'sound_id' in properties:
                for key in PACKAGING_SOUND_FIELDS:
                    properties.pop(key, None)
                value['required'] = [key for key in value.get('required', []) if key not in PACKAGING_SOUND_FIELDS]
            for item in value.values():
                without_sound(item)
        elif isinstance(value, list):
            for item in value:
                without_sound(item)
    without_sound(schema)
    return {**task, 'model_input': request, 'output_schema': _used_packaging_schema(schema), 'decision_stage': 'content_package_expression_planning', 'production_consumer': 'scripts.aheng_editing_model.sound_binding_task'}


def _event_sound_schema(task, kind):
    schema, slot = (task['output_schema'], task['slot'])

    def resolve(value):
        while 'REDACTED_28' in value:
            value = schema['REDACTED_27'][value['REDACTED_28'].split('/')[-1]]
        return value
    item = resolve(schema['properties']['slot_packaging']['properties'][slot]['properties']['events']['items'])
    for branch in item.get('anyOf', [item]):
        properties = resolve(branch).get('properties', {})
        kind_spec = resolve(properties.get('kind', {}))
        if kind in kind_spec.get('enum', [kind_spec.get('const')]):
            return {key: copy.deepcopy(properties[key]) for key in PACKAGING_SOUND_FIELDS if key in properties}
    raise ValueError('REDACTED_31' + str(kind))

def sound_binding_task(task, planned, *, event_windows=True):
    slot = task['slot']
    events = planned['slot_packaging'][slot].get('events', [])
    bindings, windows = ({}, {})
    definitions = copy.deepcopy(task['output_schema'].get('REDACTED_27', {}))
    expression = task['model_input']['packaging'][slot].get('expression', {})
    anchors = {row['id']: row for row in expression.get('anchors', [])}

    def resolve(value):
        while 'REDACTED_28' in value:
            value = definitions[value['REDACTED_28'].split('/')[-1]]
        return value
    for index, event in enumerate(events):
        fields = _event_sound_schema(task, event['kind'])
        if fields:
            bindings[str(index)] = {'type': 'object', 'properties': fields, 'required': list(fields), 'REDACTED_32': False}
            if event_windows:
                from scripts.aheng_program_model import MEDIA_BOUNDARY_TOLERANCE_US
                start = int(anchors[event['start_anchor']]['start_us'])
                end = int(anchors[event['end_anchor']]['end_us'])
                eligible = [row['id'] for row in expression.get('sound_anchors', []) if start - MEDIA_BOUNDARY_TOLERANCE_US <= int(row['time_us']) < end]
                declared = resolve(fields['sound_anchor_id'])['enum']
                eligible = [key for key in eligible if key in declared]
                if event.get('visual_candidate_id') and 'visual_action' in declared:
                    eligible.append('visual_action')
                eligible = list(dict.fromkeys(eligible))
                windows[str(index)] = {'start_us': start, 'end_us': end, 'sound_anchor_ids': eligible}
                empty = {**copy.deepcopy(fields), 'sound_id': {'type': 'string', 'const': 'none'}, 'sound_anchor_id': {'type': 'string', 'const': 'none'}, 'sound_selection': {'type': 'null'}}
                branches = [{'type': 'object', 'properties': empty, 'required': list(fields), 'REDACTED_32': False}]
                sound_ids = [key for key in resolve(fields['sound_id'])['enum'] if key != 'none']
                if eligible and sound_ids:
                    catalog = task['model_input']['packaging'][slot]['sound_catalog']
                    for option in fields['sound_selection']['anyOf']:
                        selection = copy.deepcopy(resolve(option))
                        if selection.get('type') == 'null':
                            continue
                        trigger = copy.deepcopy(resolve(selection['properties']['trigger']))
                        declared_kinds = resolve(trigger['properties']['kind'])['enum']
                        pairs = {}
                        for sound_id in sound_ids:
                            allowed = catalog[sound_id].get('selection_guidance', {}).get('permitted_trigger_kinds')
                            kinds = tuple((kind for kind in declared_kinds if allowed is None or kind in allowed))
                            if kinds:
                                pairs.setdefault(kinds, []).append(sound_id)
                        for kinds, ids in pairs.items():
                            concrete = copy.deepcopy(selection)
                            concrete['properties']['trigger'] = copy.deepcopy(trigger)
                            concrete['properties']['trigger']['properties']['kind'] = {'type': 'string', 'enum': list(kinds)}
                            nonempty = {**copy.deepcopy(fields), 'sound_id': {'type': 'string', 'enum': ids}, 'sound_anchor_id': {'type': 'string', 'enum': eligible}, 'sound_selection': concrete}
                            branches.append({'type': 'object', 'properties': nonempty, 'required': list(fields), 'REDACTED_32': False})
                bindings[str(index)] = {'anyOf': branches}
    request = copy.deepcopy(task['model_input'])
    expression = request['packaging'][slot].get('expression', {})
    expression.pop('instructions', None)
    expression.pop('native_capabilities', None)
    for sound in request['packaging'][slot].get('sound_catalog', {}).values():
        observation = sound.get('waveform_observation')
        if observation:
            sound['waveform_observation'] = model_waveform_observation(observation)
    request['expression_material_index'] = {key: {'reference_bindings': group['reference_bindings']} for key, group in request.get('expression_material_index', {}).items() if group.get('reference_bindings')}
    request['expression_plan'] = copy.deepcopy(planned)
    if event_windows:
        request['sound_event_windows'] = windows
    request['task'] = 'REDACTED_33'
    schema = {'type': 'object', 'properties': {'sound_bindings': {'type': 'object', 'properties': bindings, 'required': list(bindings), 'REDACTED_32': False}}, 'required': ['sound_bindings'], 'REDACTED_32': False, 'REDACTED_27': definitions}
    return {**task, 'model_input': request, 'output_schema': _used_packaging_schema(schema), 'decision_stage': 'content_package_sound_binding', 'production_consumer': 'scripts.aheng_editing_model.apply_packaging_sound_bindings'}

def component_packaging_tasks(request, schema):
    return independent_packaging_tasks(request, schema, include_single=True)

def apply_packaging_sound_bindings(task, planned, answer):
    from jsonschema import Draft202012Validator
    binding = sound_binding_task(task, planned)
    Draft202012Validator(binding['output_schema']).validate(answer)
    result = copy.deepcopy(planned)
    for index, fields in answer['sound_bindings'].items():
        if task.get('joint_choice'):
            event = planned['slot_packaging'][task['slot']]['events'][int(index)]
            if any((event.get(k) != fields.get(k) for k in PACKAGING_SOUND_FIELDS)):
                raise ValueError('REDACTED_315')
        result['slot_packaging'][task['slot']]['events'][int(index)].update(fields)
    Draft202012Validator(task['output_schema']).validate(result)
    return result

def cloud_expression_packaging_task(request, schema, slot, instructions):
    conditions = {key: copy.deepcopy(request[key]) for key in ('expression', 'sound_catalog')}
    model_input = {key: copy.deepcopy(value) for key, value in request.items() if key not in conditions}
    model_input['packaging'] = {slot: conditions}
    model_input['expression_requirements'] = instructions
    definitions = copy.deepcopy(schema.get('REDACTED_27', {}))
    expression_schema = {key: copy.deepcopy(value) for key, value in schema.items() if key != 'REDACTED_27'}
    output = {'type': 'object', 'properties': {'slot_packaging': {'type': 'object', 'properties': {slot: expression_schema}, 'required': [slot], 'REDACTED_32': False}}, 'required': ['slot_packaging'], 'REDACTED_32': False, 'REDACTED_27': definitions}
    return {'slot': slot, 'model_input': model_input, 'output_schema': output}

def _sound_transport_schema(schema):
    light = copy.deepcopy(schema)
    definitions = light.setdefault('REDACTED_27', {})
    shared = {}
    for event in light['properties']['sound_bindings']['properties'].values():
        if 'anyOf' not in event:
            continue
        alternatives = {}
        for branch in event['anyOf']:
            fields = branch['properties']
            if fields['sound_id'].get('const') != 'none':
                fields['sound_id'] = {'type': 'string'}
                fields['sound_anchor_id'] = {'type': 'string'}
                fields['sound_selection']['properties']['trigger']['properties']['kind'] = {'type': 'string'}
            key = json.dumps(branch, sort_keys=True)
            if key not in shared:
                name = 'binding_shape_' + str(len(shared))
                while name in definitions:
                    name += '_'
                shared[key] = name
                definitions[name] = branch
            alternatives[shared[key]] = {'REDACTED_28': 'REDACTED_29' + shared[key]}
        event['anyOf'] = list(alternatives.values())
    return _used_packaging_schema(light)

def run_independent_packaging(tasks, runner, *, images, response_record_path, work_identity, component_steps=False):
    from scripts.aheng_copy_authoring import saved_response_record_for_work
    answer, calls = (None, 0)
    for task in tasks:
        slot = task['slot']
        record = Path(response_record_path)
        record = record.with_name(record.stem + 'REDACTED_34' + slot + record.suffix)
        identity = {**work_identity, 'independent_packaging_slot': slot, 'packaging_task_boundary_version': 1, 'presentation_contract': copy.deepcopy(PACKAGING_PRESENTATION_CONTRACT)}
        cached = saved_response_record_for_work(record, identity)
        if not component_steps or cached is not None:
            result = runner(json.dumps(model_packaging_request(task['model_input']), ensure_ascii=False, separators=(',', ':')), task['output_schema'], images=images, response_record_path=record, work_identity=identity)
            calls += int(cached is None)
        else:
            planning = expression_planning_task(task)
            planning_record = record.with_name(record.stem + 'REDACTED_35' + record.suffix)
            planning_identity = {**identity, 'packaging_component': 'expression'}
            planning_cached = saved_response_record_for_work(planning_record, planning_identity)
            planned = runner(json.dumps(model_packaging_request(planning['model_input']), ensure_ascii=False, separators=(',', ':')), planning['output_schema'], images=images, response_record_path=planning_record, work_identity=planning_identity)
            from jsonschema import Draft202012Validator
            Draft202012Validator(planning['output_schema']).validate(planned)
            calls += int(planning_cached is None)
            binding = sound_binding_task(task, planned)
            if binding['output_schema']['properties']['sound_bindings']['required']:
                planning_saved = saved_response_record_for_work(planning_record, planning_identity)
                if planning_saved is None:
                    raise ValueError('REDACTED_36')
                binding_record = record.with_name(record.stem + 'REDACTED_37' + record.suffix)
                binding_identity = {**identity, 'packaging_component': 'sound', 'REDACTED_38': str(planning_saved), 'expression_plan_sha256': hashlib.sha256(json.dumps(planned, ensure_ascii=False, sort_keys=True).encode()).hexdigest()}
                binding_cached = saved_response_record_for_work(binding_record, binding_identity)
                sound_answer = runner(json.dumps(model_packaging_request(binding['model_input']), ensure_ascii=False, separators=(',', ':')), _sound_transport_schema(binding['output_schema']), images=images, response_record_path=binding_record, work_identity=binding_identity)
                calls += int(binding_cached is None)
            else:
                sound_answer = {'sound_bindings': {}}
            result = apply_packaging_sound_bindings(task, planned, sound_answer)
        if set(result.get('slot_packaging', {})) != {slot} or any((value for key, value in result.items() if key != 'slot_packaging')):
            raise ValueError('REDACTED_39')
        if answer is None:
            answer = copy.deepcopy(result)
            answer['slot_packaging'] = {}
        answer['slot_packaging'][slot] = result['slot_packaging'][slot]
    return (answer, calls)

def packaging_decision_input(payload: dict) -> str:
    import collections
    compact = lambda value: json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    plain = compact(payload)
    if len(plain) <= 900000:
        return plain

    def table(value):
        if isinstance(value, dict):
            return {key: table(item) for key, item in value.items()}
        if isinstance(value, list):
            converted = [table(item) for item in value]
            if len(converted) >= 3 and all((isinstance(item, dict) for item in converted)):
                keys = list(converted[0])
                if keys and all((set(item) == set(keys) for item in converted)):
                    candidate = {'REDACTED_40': {'columns': keys, 'rows': [[item[key] for key in keys] for item in converted]}}
                    if len(compact(candidate)) < len(compact(converted)):
                        return candidate
            return converted
        return value
    projected = table(payload)
    keys, strings = (collections.Counter(), collections.Counter())

    def count(value):
        if isinstance(value, dict):
            keys.update(value.keys())
            for item in value.values():
                count(item)
        elif isinstance(value, list):
            for item in value:
                count(item)
        elif isinstance(value, str):
            strings[value] += 1
    count(projected)
    field_names = sorted([key for key, n in keys.items() if n >= 3 and len(key) >= 9], key=lambda key: keys[key] * len(key), reverse=True)
    literals = sorted([text for text, n in strings.items() if n >= 3 and len(text) >= 30], key=lambda text: strings[text] * len(text), reverse=True)
    prefix = '@'
    while any((prefix + 'k' + str(i) in keys for i in range(len(field_names)))) or any((prefix + 's' + str(i) in strings for i in range(len(literals)))):
        prefix += '@'
    field_map = {key: prefix + 'k' + str(i) for i, key in enumerate(field_names)}
    string_map = {text: prefix + 's' + str(i) for i, text in enumerate(literals)}

    def encode(value):
        if isinstance(value, dict):
            return {field_map.get(key, key): encode(item) for key, item in value.items()}
        if isinstance(value, list):
            return [encode(item) for item in value]
        if isinstance(value, str):
            return string_map.get(value, value)
        return value
    document = {'field_names': {token: key for key, token in field_map.items()}, 'string_values': {token: text for text, token in string_map.items()}, 'complete_input': encode(projected)}
    return 'REDACTED_41' + compact(document)

def read_packaging_decision_input(prompt: str) -> dict | None:
    offset = prompt.rfind('REDACTED_42')
    try:
        document = json.loads(prompt[offset + 1:] if offset >= 0 else prompt)
    except (ValueError, TypeError):
        return None
    if isinstance(document, dict) and {'field_names', 'string_values', 'complete_input'} <= set(document):
        fields, strings = (document['field_names'], document['string_values'])

        def restore(value):
            if isinstance(value, dict):
                return {fields.get(key, key): restore(item) for key, item in value.items()}
            if isinstance(value, list):
                return [restore(item) for item in value]
            if isinstance(value, str):
                return strings.get(value, value)
            return value

        def records(value):
            if isinstance(value, dict):
                if set(value) == {'REDACTED_40'}:
                    table = value['REDACTED_40']
                    return [{key: records(item) for key, item in zip(table['columns'], row, strict=True)} for row in table['rows']]
                return {key: records(item) for key, item in value.items()}
            if isinstance(value, list):
                return [records(item) for item in value]
            return value
        document = records(restore(document['complete_input']))
    return document if isinstance(document, dict) and 'editing_model_id' in document else None

def share_identical_packaging_values(payload: dict) -> dict:
    payload = copy.deepcopy(payload)
    waveform_columns = ['windows', 'rms_dbfs', 'peak', 'analyzed_duration_us', 'actual_listening', 'limitation', 'model']
    waveform_rows = []
    for material in payload.get('REDACTED_43', {}).values():
        observation = material.get('waveform_observation')
        if not isinstance(observation, dict) or set(observation) != set(waveform_columns):
            continue
        windows = observation['windows']
        if any((set(window) != {'source_start_us', 'source_end_us', 'candidates'} or any((set(score) != {'class', 'score'} for score in window['candidates'])) for window in windows)):
            continue
        waveform_rows.append((material, observation))
    if waveform_rows:
        payload['sound_waveform_table_format'] = {'columns': waveform_columns, 'window_columns': ['source_start_us', 'source_end_us', 'candidates'], 'candidate_columns': ['class', 'score'], 'reading': 'REDACTED_44'}
        for material, observation in waveform_rows:
            material['waveform_observation'] = [[[window['source_start_us'], window['source_end_us'], [[score['class'], score['score']] for score in window['candidates']]] for window in observation['windows']], *(copy.deepcopy(observation[key]) for key in waveform_columns[1:])]
    full_styles = copy.deepcopy(payload.get('native_styled_texts', {}))
    for key, style in full_styles.items():
        base_key = key.split('__', 1)[0]
        base = full_styles.get(base_key)
        if key != base_key and base is not None:
            payload['native_styled_texts'][key] = {'same_as': 'REDACTED_45' + base_key, 'remove_inherited_fields': [field for field in base if field not in style], **{field: value for field, value in style.items() if field not in base or base[field] != value}}
    for key, material in payload.get('REDACTED_43', {}).items():
        style_key = key.removeprefix('REDACTED_46')
        style = full_styles.get(style_key)
        if style is not None and all((field in style and style[field] == value for field, value in material.items())):
            payload['REDACTED_43'][key] = {'same_as': 'REDACTED_45' + style_key, 'only_fields': list(material)}
    source_identities = {}

    def share_frame_source(value, pointer):
        if isinstance(value, dict):
            source = value.get('source_identity')
            if isinstance(source, dict) and 'same_as' not in source:
                common = {key: item for key, item in source.items() if key != 'sample_fraction'}
                identity = json.dumps(common, ensure_ascii=False, sort_keys=True)
                if identity in source_identities:
                    value['source_identity'] = {'same_as': source_identities[identity], **({'sample_fraction': source['sample_fraction']} if 'sample_fraction' in source else {}), **({'remove_inherited_fields': ['sample_fraction']} if 'sample_fraction' not in source else {})}
                else:
                    source_identities[identity] = pointer + '/source_identity'
            for key, item in value.items():
                share_frame_source(item, pointer + '/' + str(key).replace('REDACTED_20', 'REDACTED_21').replace('/', 'REDACTED_22'))
        elif isinstance(value, list):
            for index, item in enumerate(value):
                share_frame_source(item, pointer + '/' + str(index))
    share_frame_source(payload.get('current_canvas_pictures', {}), 'REDACTED_47')
    seen = {}

    def visit(value, pointer):
        if not isinstance(value, (dict, list, str)):
            return value
        if isinstance(value, dict) and 'same_as' in value:
            return copy.deepcopy(value)
        identity = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
        if len(identity) >= 128:
            previous = seen.get(identity)
            if previous is not None and len(previous) + 16 < len(identity):
                return {'same_as': previous}
            if previous is None:
                seen[identity] = pointer
        if isinstance(value, dict):
            return {key: visit(item, pointer + '/' + str(key).replace('REDACTED_20', 'REDACTED_21').replace('/', 'REDACTED_22')) for key, item in value.items()}
        if isinstance(value, list):
            return [visit(item, pointer + '/' + str(index)) for index, item in enumerate(value)]
        return value
    result = visit(payload, 'REDACTED_48')
    result['shared_value_reading'] = 'REDACTED_49'
    return result

def model_reference_examples(examples: list[dict]) -> list[dict]:
    result = copy.deepcopy(examples)
    for example_index, example in enumerate(result):
        evidence = example.get('source_reference_evidence', {})
        understanding = evidence.get('source_shot_understanding', {})
        shots = understanding.get('shots', [])
        shared = False
        for scene in understanding.get('scenes', []):
            for index, raw in enumerate(scene.get('shots_data', [])):
                if not isinstance(raw, dict) or 'same_as' in raw:
                    continue
                matches = [number for number, shot in enumerate(shots) if all((shot.get(key) == value for key, value in raw.items() if key not in {'duration', 'source_filename'})) and raw.get('duration') == shot.get('upstream_duration_rounded_seconds')]
                if len(matches) != 1:
                    continue
                scene['shots_data'][index] = {'same_as': f'REDACTED_50{example_index}REDACTED_51{matches[0]}', **{key: copy.deepcopy(raw[key]) for key in ('source_filename', 'duration') if key in raw}}
                shared = True
        if shared:
            understanding['scene_shot_reference_reading'] = 'REDACTED_52'
    return result

def model_package_reference_context(package_context: dict, examples: list[dict]) -> dict:
    context = copy.deepcopy(package_context)
    reference_context = context.get('editing_reference_context')
    if isinstance(reference_context, dict) and 'complete_observed_timelines' in reference_context:
        reference_context.pop('complete_observed_timelines')
        reference_context['complete_timelines_field'] = 'learned_complete_timeline_examples'

    def comparable(evidence):
        value = copy.deepcopy(evidence)
        value.pop('sample_id', None)
        for sheet in value.get('reference_frame_sheets', {}).get('sheets', []):
            sheet.pop('image_number', None)
        return value
    evidence = context.get('reference_edit_events')
    if isinstance(evidence, dict) and evidence:
        for index, example in enumerate(examples):
            candidates = [(example, '')]
            nested = example.get('source_reference_evidence')
            if isinstance(nested, dict):
                candidates.append((nested, 'REDACTED_53'))
            for candidate, suffix in candidates:
                if comparable(evidence) == comparable(candidate):
                    context['reference_edit_events'] = {'complete_reference_field': f'REDACTED_54{index}]{suffix}', 'sample_id': example.get('sample_id')}
                    return context
    return context

def sticker_visual_preview(sticker: dict[str, Any], sticker_id: str) -> dict[str, Any]:
    from PIL import Image, ImageDraw
    from contextlib import nullcontext
    from io import BytesIO
    import subprocess
    root = Path(sticker['media_path']).parent if sticker.get('media_path') else Path(sticker['resource_path'])
    if not root.is_absolute():
        root = ROOT / root
    descriptor = sticker['preview_frame']
    media = Path(sticker['media_path']) if sticker.get('media_path') else root / (descriptor.get('file') or descriptor['atlas'])
    atlas = None
    dependencies = [media]
    if not descriptor.get('file'):
        metadata = root / 'ani_info.json'
        atlas = json.loads(metadata.read_text(encoding='utf-8'))
        dependencies.append(metadata)
    identity = {'version': 3, 'descriptor': descriptor, 'frame_times_us': sticker.get('media_frame_times_us'), 'media_duration_us': sticker.get('media_duration_us'), 'sources': [{'path': str(p.resolve()), 'size': p.stat().st_size, 'mtime_ns': p.stat().st_mtime_ns} for p in dependencies]}
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:24]
    path = BUILT / 'REDACTED_55' / f'REDACTED_56{digest}REDACTED_57'
    geometry_path = path.with_suffix('REDACTED_58')
    alpha_video = media.suffix.lower() in {'REDACTED_59', 'REDACTED_60'}
    with nullcontext(None) if alpha_video else Image.open(media) as source:
        count = int(sticker['frame_count']) if alpha_video else len(atlas['frames']) if atlas else getattr(source, 'n_frames', 1)
        indices = sorted({int(descriptor['frame_index']), *(round(i * (count - 1) / 4) for i in range(5))})
        times, durations, cursor = ({}, [], 0)
        if alpha_video or sticker.get('media_frame_times_us'):
            times = {i: value / 1000 for i, value in enumerate(sticker['media_frame_times_us'])}
            cursor = sticker['media_duration_us'] / 1000
        elif not atlas:
            for index in range(count):
                source.seek(index)
                times[index] = cursor
                duration = source.info.get('duration')
                durations.append(duration)
                if isinstance(duration, (int, float)) and duration > 0:
                    cursor += duration
            if not all((isinstance(d, (int, float)) and d > 0 for d in durations)):
                times = {}
        frames = [{'frame_index': i, **({'source_time_ms': times[i]} if i in times else {})} for i in indices]
        if not path.is_file() or not geometry_path.is_file():
            columns = min(3, len(indices))
            sheet = Image.new('RGB', (columns * 320, (len(indices) + columns - 1) // columns * 352), 'REDACTED_61')
            draw = ImageDraw.Draw(sheet)
            for position, index in enumerate(indices):
                if alpha_video:
                    decoded = subprocess.run(['ffmpeg', 'REDACTED_62', 'error', 'REDACTED_63', str(media), 'REDACTED_64', f'REDACTED_65{index})', 'REDACTED_66', '1', 'REDACTED_67', 'rgba', 'REDACTED_68', 'image2pipe', 'REDACTED_69', 'png', 'REDACTED_70'], check=True, capture_output=True, timeout=60)
                    with Image.open(BytesIO(decoded.stdout)) as frame_image:
                        canvas = frame_image.convert('RGBA')
                elif atlas:
                    item = atlas['frames'][index]
                    frame = item['frame']
                    x, y, w, h = (int(frame[k]) for k in ('x', 'y', 'w', 'h'))
                    crop = source.crop((x, y, x + w, y + h)).convert('RGBA')
                    if str(item.get('rotated', False)).lower() == 'true':
                        crop = crop.transpose(Image.Transpose.ROTATE_90)
                    size = item.get('sourceSize', {'w': crop.width, 'h': crop.height})
                    offset = item.get('REDACTED_71', {'x': 0, 'y': 0})
                    canvas = Image.new('RGBA', (int(size['w']), int(size['h'])))
                    canvas.alpha_composite(crop, (int(offset['x']), int(offset['y'])))
                else:
                    source.seek(index)
                    canvas = source.convert('RGBA')
                bounds = canvas.getchannel('A').getbbox()
                frames[position]['canvas_size_px'] = list(canvas.size)
                frames[position]['visible_bounds_px'] = list(bounds) if bounds else None
                canvas.thumbnail((304, 304))
                left, top = (position % columns * 320, position // columns * 352)
                sheet.paste(canvas, (left + (320 - canvas.width) // 2, top + 28 + (304 - canvas.height) // 2), canvas)
                label = f'REDACTED_72{index}/{count - 1}'
                if index in times:
                    label += f'REDACTED_73{times[index]:g}REDACTED_74'
                draw.text((left + 8, top + 7), label, fill='white')
            path.parent.mkdir(parents=True, exist_ok=True)
            sheet.save(path)
            geometry_path.write_text(json.dumps(frames, ensure_ascii=False), encoding='utf-8')
        else:
            frames = json.loads(geometry_path.read_text(encoding='utf-8'))
    return {'material_id': sticker['material_id'], 'name': sticker.get('name', sticker_id), 'image_path': str(path.resolve()), 'kind': 'actual_sticker_sequence_contact_sheet' if count > 1 else 'actual_sticker_image', 'frame_count': count, 'sampled_frames': frames, 'source_cycle_duration_ms': cursor if times else None, 'limitation': 'REDACTED_75' if count > 1 else 'REDACTED_76'}

def material_visual_previews(catalog: dict[str, Any], material_ids: set[str], *, resource_only: bool=False) -> list[dict[str, Any]]:
    previews = []
    resource_preview_kinds = {'native_resource_catalogue_cover', 'native_resource_catalogue_animation_sequence', 'actual_sticker_image', 'actual_sticker_sequence_contact_sheet'}
    for style_id, style in catalog.get('native_styled_texts', {}).items():
        material_id = str(style.get('material_id', ''))
        if material_id not in material_ids:
            continue
        font = style.get('font_resource')
        if font:
            from PIL import Image, ImageDraw, ImageFont
            font_path = Path(font['path'])
            if not font_path.is_absolute():
                font_path = ROOT / font_path
            text = str(style.get('preview_text') or 'REDACTED_77')
            identity = hashlib.sha256(font_path.read_bytes() + json.dumps({'style': style, 'text': text, 'specimen_version': 1}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]
            path = BUILT / 'REDACTED_55' / f'{identity}REDACTED_57'
            if not path.is_file():
                path.parent.mkdir(parents=True, exist_ok=True)
                lines = text.split('\n')
                canvas = Image.new('RGB', (900, max(150, 40 + len(lines) * 85)), 'REDACTED_61')
                draw = ImageDraw.Draw(canvas)
                rgb = lambda color: tuple((round(255 * float(c)) for c in color))
                font = ImageFont.truetype(str(font_path), 66)
                for line_index, line in enumerate(lines):
                    colors = style.get('line_colors')
                    color = colors[line_index] if colors else style.get('text_style', {}).get('color', [1, 1, 1])
                    x = (900 - draw.textlength(line, font=font)) / 2 if colors else 22
                    draw.text((x, 24 + line_index * 85), line, font=font, fill=rgb(color), stroke_fill=rgb(style.get('border', {}).get('color', [0, 0, 0])), stroke_width=3)
                canvas.save(path)
            kind = 'actual_font_glyph_specimen_not_native_render'
            limitation = 'REDACTED_78'
        else:
            folder = Path(style['resource_root']) / style_id
            covers = sorted(folder.rglob('cover_icon.png'))
            if not covers:
                continue
            path = covers[0]
            kind = 'bundled_native_resource_cover'
            limitation = 'REDACTED_79'
        previews.append({'material_id': material_id, 'name': style.get('name', style_id), 'image_path': str(path.resolve()), 'kind': kind, 'limitation': limitation})
        animations = [*style.get('text_animations', []), *([{'kind': 'intro', **style['intro_animation']}] if style.get('intro_animation') else [])]
        for animation in animations:
            for example in animation.get('visual_previews', []):
                if example.get('kind') != 'native_resource_catalogue_animation_sequence':
                    continue
                motion_path = Path(example['image_path'])
                if motion_path.is_file():
                    previews.append({**example, 'material_id': material_id, 'name': style.get('name', style_id), 'animation_kind': animation['kind'], 'image_path': str(motion_path.resolve())})
    for sticker_id, sticker in catalog.get('stickers', {}).items():
        material_id = sticker.get('material_id')
        if material_id not in material_ids or not sticker.get('preview_frame'):
            continue
        previews.append(sticker_visual_preview(sticker, sticker_id))
        for example in sticker.get('visual_previews', []):
            if resource_only and example.get('kind') not in resource_preview_kinds:
                continue
            path = Path(example['image_path'])
            if not path.is_absolute():
                path = ROOT / path
            if path.is_file():
                previews.append({**example, 'material_id': material_id, 'name': sticker.get('name', sticker_id), 'image_path': str(path.resolve())})
    for effect_id, effect in catalog.get('native_effects', {}).items():
        material_id = effect.get('material_id')
        if material_id not in material_ids:
            continue
        for example in effect.get('visual_previews', []):
            if resource_only and example.get('kind') not in resource_preview_kinds:
                continue
            path = Path(example['image_path'])
            if not path.is_absolute():
                path = ROOT / path
            if not path.is_file():
                continue
            previews.append({'material_id': material_id, 'name': effect.get('name', effect_id), 'image_path': str(path.resolve()), 'kind': example.get('kind', 'actual_native_render_example'), **{key: example[key] for key in ('source_video', 'video_time_seconds', 'source_url', 'source_resource_id', 'sha256', 'source_media', 'frame_count', 'source_cycle_duration_ms', 'sampled_frames') if key in example}, 'limitation': example['limitation']})
    shared_images = {}
    for preview in previews:
        digest = hashlib.sha256(Path(preview['image_path']).read_bytes()).hexdigest()
        preview['image_path'] = shared_images.setdefault(digest, preview['image_path'])
    return previews

def project_observed_frame(span: dict[str, Any], point: dict[str, Any]) -> int:
    mapping = span.get('source_timeline_mapping', span)
    source_start = int(mapping['source_start_us'])
    source_end = int(mapping.get('source_end_us', source_start + int(mapping.get('duration_us', 0))))
    timestamp = int(point['source_timestamp_us'])
    if not source_start <= timestamp < source_end:
        raise ValueError('REDACTED_80')
    path = span.get('source_path') or span.get('path')
    if path and Path(path).resolve() != Path(point['source_path']).resolve():
        raise ValueError('REDACTED_81')
    start, end = (int(mapping['timeline_start_us']), int(mapping['timeline_end_us']))
    curve = span.get('speed_curve') or mapping.get('speed_curve')
    if curve is not None:
        from scripts.aheng_action_retime import source_offset_to_target_us
        return start + source_offset_to_target_us(curve, timestamp - source_start, source_end - source_start, end - start)
    numerator = (timestamp - source_start) * (end - start)
    denominator = source_end - source_start
    return start + (numerator + denominator // 2) // denominator
NATIVE_COLOR_CURVE_CONTROLS = ('brightness', 'contrast', 'saturation', 'highlights', 'shadows', 'temperature', 'tint', 'sharpen', 'vignette', 'grain')
ACTION_LANDMARK_FIELDS = {'action_takeoff': 'takeoff_us', 'action_apex': 'apex_start_us', 'action_apex_end': 'apex_end_us', 'action_contact': 'contact_or_landing_us'}

def project_action_landmarks(span: dict[str, Any]) -> dict[str, dict[str, Any]]:
    action = span.get('action_highlight') or {}
    mapping = span.get('source_timeline_mapping', span)
    path = span.get('source_path') or span.get('path')
    if not action or not path or (not all((key in mapping for key in ('source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us')))):
        return {}
    result = {}
    for basis, field in ACTION_LANDMARK_FIELDS.items():
        timestamp = action.get(field)
        if type(timestamp) is not int:
            continue
        if span.get('freeze_frame') and basis == 'action_apex':
            timestamp = int(mapping['source_start_us'])
        if not int(mapping['source_start_us']) <= timestamp < int(mapping['source_end_us']):
            continue
        point = {'source_path': str(path), 'source_timestamp_us': timestamp, 'source_action_field': field, 'timing_source': 'observed_source_action_and_current_playback_mapping'}
        point['timeline_us'] = project_observed_frame(span, point)
        if int(mapping['timeline_start_us']) <= point['timeline_us'] < int(mapping['timeline_end_us']):
            result[basis] = point
    return result

def expression_material_context(catalog, executable_ids, recipe_ids, *, reference_source_ids=()):
    from scripts.jianying.plan_builder import expressive_effect_resource
    framing_effect_ids = {row['material_id'] for row in catalog.get('native_effects', {}).values() if not expressive_effect_resource(row)}
    result = {}
    for context, group in catalog.get('expression_material_index', {}).items():
        uses = []
        for original in group['reference_bindings']:
            if original.get('source_id') not in reference_source_ids:
                continue
            row = copy.deepcopy(original)
            unavailable = set(row.get('unavailable_material_ids', []))
            unavailable.update(set(row['material_ids']) - executable_ids)
            row['material_ids'] = [key for key in row['material_ids'] if key in executable_ids]
            row['unavailable_material_ids'] = sorted(unavailable)
            uses.append(row)
        result[context] = {'reference_bindings': uses, 'REDACTED_82': [key for key in group['REDACTED_82'] if key in recipe_ids], 'REDACTED_83': [copy.deepcopy(row) for row in group.get('REDACTED_83', []) if row['REDACTED_84'] in recipe_ids and all((item['material_id'] in executable_ids for item in row['materials']))], 'materials_by_kind': {kind: [copy.deepcopy(row) for row in rows if row['material_id'] in executable_ids and (kind != 'video_effect' or row['material_id'] not in framing_effect_ids)] for kind, rows in group.get('materials_by_kind', {}).items()}}
        result[context]['component_inventory'] = expression_component_inventory(result[context]['materials_by_kind'])
    return result

def retain_local_packaging_intents(decisions, recovery, anchors_by_node, visible_by_node):
    previous = (recovery or {}).get('previous_choices', {})
    if previous.get('method') != 'editing_model_v1' or anchors_by_node is None:
        return decisions
    prior_by_node = {row['node']: row for row in previous.get('decisions', [])}
    result = copy.deepcopy(decisions)
    for decision in result:
        index = decision['node']
        current = decision.get('shot_intents', [])
        replaced = {(row['semantic_anchor_id'], row.get('visual_span_id')) for row in current}
        allowed = {str(row['anchor_id']) for row in anchors_by_node[index]}
        inherited = [copy.deepcopy(row) for row in prior_by_node.get(index, {}).get('shot_intents', []) if (row['semantic_anchor_id'], row.get('visual_span_id')) not in replaced and str(row['semantic_anchor_id']) in allowed and (row.get('visual_span_id') is None or row['visual_span_id'] in visible_by_node[index])]
        decision['shot_intents'] = inherited + current
    return result

def retain_saved_native_text_layout(previous, plan, native, frame_realization):
    from scripts.jianying.reiyo_frame_clock import FrameClock
    if not frame_realization:
        return copy.deepcopy(previous)
    clock = FrameClock(frame_realization['fps'], frame_realization.get('frame_extensions', ()))
    materials = {row['id']: row for row in native['materials'] if row['kind'] == 'texts'}
    texts = [(row, json.loads(materials[row['material_id']]['content'])) for row in native['segments'] if row['track_type'] == 'text' and row['material_id'] in materials]
    starts = {row.get('node', index): row['timeline_start_us'] for index, row in enumerate(plan.get('audio_program', {}).get('segments', []))}
    placements = {}
    for item in plan.get('packaging', {}).get('native_templates', {}).get('items', []):
        if item.get('render_mode') != 'styled_text' or item.get('node') not in starts:
            continue
        expected = clock.span({'start': starts[item['node']] + item.get('offset_us', 0), 'duration': item['duration_us']})
        font_id = item.get('font_resource', {}).get('id')
        matches = [row for row, content in texts if content.get('text') == item['text'] and row['target_timerange'] == expected and (not font_id or any((style.get('font', {}).get('id') == font_id for style in content.get('styles', []))))]
        if len(matches) != 1:
            continue
        cue = item.get('selection', {}).get('model_cue', {})
        key = (item['node'], cue.get('material_id'), cue.get('semantic_anchor_id'), cue.get('visual_span_id'), item['text'])
        placements[key] = matches[0]['clip']
    result = copy.deepcopy(previous)
    for decision in result.get('decisions', []):
        for binding in decision.get('editing_material_bindings', []):
            key = (decision['node'], binding.get('material_id'), binding.get('semantic_anchor_id'), binding.get('visual_span_id'), binding.get('effect_caption_text'))
            clip = placements.get(key)
            if clip is None:
                continue
            position = binding.setdefault('sticker_placement', {})
            position['center_x'] = (clip.get('transform', {}).get('x', 0) + 1) / 2
            position['center_y'] = (1 - clip.get('transform', {}).get('y', 0)) / 2
            scale = clip.get('scale', {})
            if scale.get('x', 1) == scale.get('y', 1):
                position['scale'] = scale.get('x', 1)
    return result

def preserved_material_binding(binding, node_index, recovery, execution_catalog):
    recovery = recovery or {}
    previous = recovery.get('previous_choices', {})
    if previous.get('method') != 'editing_model_v1':
        return False
    node_scopes = recovery.get('component_changes_by_node', {})
    if node_scopes:
        if str(node_index) not in node_scopes:
            return False
        scope = set(node_scopes[str(node_index)])
    elif recovery.get('material_kinds'):
        scope = set(recovery['material_kinds'])
    else:
        return False
    material_id = str(binding.get('material_id', ''))
    component = {'sfx': 'sound', 'learned_audio': 'sound', 'native_effect': 'effect', 'native_transition': 'effect', 'sticker': 'sticker', 'native_text_style': 'text', 'effect_caption_preset': 'text'}.get(material_id.split(':', 1)[0])
    target_spans = set(recovery.get('visual_span_ids', []))
    selected = component in scope and (not target_spans or binding.get('visual_span_id') in target_spans)
    if component is None or selected:
        return False
    prior = next((row for row in previous.get('decisions', []) if row.get('node') == node_index), {})
    if binding not in prior.get('editing_material_bindings', []):
        return False
    return any((row.get('material_id') == material_id for section in ('sound_effects', 'native_effects', 'native_transitions', 'stickers', 'effect_caption_presets', 'native_styled_texts') for row in execution_catalog.get(section, {}).values()))

def retain_unmodified_packaging_materials(decisions, recovery, recipes, visible_by_node=None):
    scope = set((recovery or {}).get('material_kinds', []))
    node_scopes = (recovery or {}).get('component_changes_by_node', {})
    target_spans = set((recovery or {}).get('visual_span_ids', []))
    if not scope and (not node_scopes):
        return decisions
    if scope - {'sound', 'effect', 'sticker', 'text', 'framing'}:
        raise ValueError('REDACTED_85')
    previous = (recovery or {}).get('previous_choices', {})
    if previous.get('method') != 'editing_model_v1':
        raise ValueError('REDACTED_86')
    by_node = {row['node']: copy.deepcopy(row) for row in previous['decisions']}
    if visible_by_node is not None:
        picture_fields = ('REDACTED_87', 'editing_material_bindings', 'shot_intents', 'picture_fades', 'framing_curves', 'picture_windows', 'color_adjustment_curves', 'capcut_sound_effect_bindings', 'capcut_video_effect_bindings')
        for node, prior in by_node.items():
            visible = visible_by_node[node]
            for field in picture_fields:
                if field in prior:
                    prior[field] = [item for item in prior[field] if item.get('visual_span_id') is None or item['visual_span_id'] in visible]
    prefixes = {'sfx': 'sound', 'learned_audio': 'sound', 'native_effect': 'effect', 'native_transition': 'effect', 'sticker': 'sticker', 'native_text_style': 'text', 'effect_caption_preset': 'text'}

    def component_ids(binding, field):
        if field == 'editing_material_bindings':
            return [binding['material_id']]
        return [item['material_id'] for item in recipes[binding['REDACTED_84']]['materials'] if 'component_material_ids' not in binding or item['material_id'] in binding['component_material_ids']]
    result = copy.deepcopy(decisions)
    for index, row in enumerate(result):
        if node_scopes:
            selected_scope = node_scopes.get(str(row['node']))
            if selected_scope is None:
                continue
            scope = set(selected_scope)
            if scope - {'sound', 'effect', 'sticker', 'text', 'framing', 'color', 'source_sound'}:
                raise ValueError('REDACTED_88')
            if not scope:
                result[index] = copy.deepcopy(by_node[row['node']])
                continue
        prior = by_node[row['node']]
        for field in ('REDACTED_87', 'editing_material_bindings'):
            merged = []
            for bindings, keep_scope in ((prior.get(field, []), False), (row.get(field, []), True)):
                for binding in bindings:
                    ids = component_ids(binding, field)
                    kept = [key for key in ids if (prefixes.get(key.split(':', 1)[0]) in scope and (not target_spans or binding.get('visual_span_id') in target_spans)) == keep_scope]
                    if kept:
                        item = copy.deepcopy(binding)
                        if kept != ids:
                            item['component_material_ids'] = kept
                        if not any((prefixes.get(key.split(':', 1)[0]) == 'sound' for key in kept)):
                            item.pop('replaces_expression_sound_index', None)
                        merged.append(item)
            row[field] = merged
        for field, component in (('picture_fades', 'effect'), ('framing_curves', 'framing'), ('picture_windows', 'effect'), ('color_adjustment_curves', 'color')):
            if component not in scope or not row.get(field):
                row[field] = copy.deepcopy(prior.get(field, []))
        if 'source_sound' not in scope:
            row['voice_treatments'] = copy.deepcopy(prior.get('voice_treatments', []))
        if 'text' not in scope:
            row['effect_caption_text'] = prior.get('effect_caption_text', '')
            if node_scopes:
                for field in ('bilingual_title_zh', 'bilingual_title_en'):
                    row[field] = prior.get(field, '')
        if node_scopes and (not scope.intersection({'sound', 'effect', 'sticker', 'text'})):
            row['shot_intents'] = copy.deepcopy(prior.get('shot_intents', []))
        if node_scopes:
            for field, component in (('capcut_sound_effect_bindings', 'sound'), ('capcut_sound_effect_ids', 'sound'), ('capcut_video_effect_bindings', 'effect'), ('capcut_video_effect_ids', 'effect')):
                if component not in scope and field in prior:
                    row[field] = copy.deepcopy(prior[field])
    return result

def registered_research_sources(catalog, context):
    reference = (context or {}).get('registered_reference') or {}
    if not reference:
        return set()

    def media_path(value):
        if not value:
            return None
        path = Path(value)
        return (path if path.is_absolute() else ROOT / path).resolve()
    selected_path = media_path(reference.get('video_path') or reference.get('local_path'))
    selected_id = reference.get('source_id')
    selected_url = reference.get('source_url')
    return {row['source_id'] for row in catalog.get('REDACTED_89', []) if row.get('source_id') and (selected_id and row['source_id'] == selected_id or (selected_path is not None and media_path(row.get('local_path')) == selected_path) or (selected_url and row.get('source_url') == selected_url))}

def research_material_context(catalog, executable_ids, model_images, *, reference_source_ids=()):
    sources = {row['source_id']: row for row in catalog.get('REDACTED_89', []) if row.get('source_id')}
    reviewed_frames = {}
    for group in catalog.get('expression_material_index', {}).values():
        for binding in group.get('reference_bindings', []):
            key = binding.get('reference_key')
            if key:
                reviewed_frames.setdefault(key, []).extend(binding.get('reviewed_frames', []))

    def attach_image(frame):
        path = Path(frame)
        if not path.is_absolute():
            path = ROOT / path
        if not path.is_file():
            return None
        path = str(path.resolve())
        if path not in [str(p) for p in model_images]:
            model_images.append(path)
        return {'path': path, 'image_number': [str(p) for p in model_images].index(path) + 1}
    result = []
    for observation in catalog.get('observed_combinations', []):
        if observation.get('source_id') not in reference_source_ids:
            continue
        row = dict(observation)
        selector = 'event_id' if row.get('event_id') else 'sequence'
        row['reference_key'] = f"{row['source_id']}:{selector}:{row.get(selector)}"
        declared = []

        def collect(value):
            if isinstance(value, dict):
                for key, item in value.items():
                    if key.endswith('executable_material_id') and isinstance(item, str):
                        declared.append(item)
                    elif isinstance(item, (dict, list)):
                        collect(item)
            elif isinstance(value, list):
                for item in value:
                    collect(item)
        collect(observation)
        row['executable_material_ids'] = sorted(set(declared) & executable_ids)
        row['unavailable_material_ids'] = sorted(set(declared) - executable_ids)
        row['execution_scope'] = 'REDACTED_90'
        frames = list(row.get('evidence_frames', []))
        if row.get('evidence_frame'):
            frames.append(row['evidence_frame'])
        row['reference_images'] = []
        for frame in frames:
            image = attach_image(frame)
            if image:
                row['reference_images'].append(image)
        for frame in reviewed_frames.get(row['reference_key'], []):
            image = attach_image(frame['path'])
            if image and (not any((item['path'] == image['path'] for item in row['reference_images']))):
                row['reference_images'].append({**image, **({'time_seconds': frame['time_seconds']} if 'time_seconds' in frame else {})})
        source = sources.get(row.get('source_id'), {})
        overview = source.get('analysis', {}).get('contact_sheet')
        overview_image = attach_image(overview) if overview else None
        if source:
            row['source_context'] = {'source_id': source['source_id'], 'source_kind': source.get('kind', 'unclassified_reference'), 'source_video': source.get('local_path', ''), 'source_url': source.get('source_url', ''), **({'overview_image': overview_image} if overview_image else {}), 'scope': 'cached_source_and_observations_not_new_continuous_playback'}
        result.append(row)
    return result

def rebase_previous_picture_bindings(previous: dict, pictures: dict) -> tuple[dict, dict]:
    result = copy.deepcopy(previous)
    record_path = Path(str(previous.get('REDACTED_91', '')))
    if not record_path.is_file():
        return (result, {})
    record = json.loads(record_path.read_text(encoding='utf-8-sig'))
    old_pictures = record.get('work_identity', {}).get('current_canvas_pictures', {})

    def keyed_samples(pages):
        for slot, page in (pages or {}).items():
            for sample in page.get('samples', []):
                source = sample.get('source_identity', {})
                stamp = sample.get('decoded_source_timestamp_us')
                if type(stamp) is not int or not source.get('path'):
                    continue
                identity = [slot, source.get('visual_span_id'), str(Path(source['path']).resolve()).casefold(), source.get('bytes'), source.get('modified_ns'), stamp, page.get('canvas'), sample.get('applied_clip_settings') or source.get('clip_settings')]
                yield (f"{slot}REDACTED_92{sample['preview_index']}", json.dumps(identity, sort_keys=True))
    current = {}
    for sample_id, identity in keyed_samples(pictures):
        current.setdefault(identity, sample_id)
    mapping = {sample_id: current.get(identity) for sample_id, identity in keyed_samples(old_pictures)}
    used = {}
    for decision in result.get('decisions', []):
        for field in ('editing_material_bindings', 'REDACTED_87'):
            for binding in decision.get(field, []):
                points = [binding, *((binding.get('sticker_placement') or {}).get('motion_points') or [])]
                for point in points:
                    old_id = point.get('visual_sample_id')
                    if old_id:
                        new_id = mapping.get(old_id)
                        used[old_id] = new_id
                        point['visual_sample_id'] = new_id or f'REDACTED_93{old_id}'
    return (result, used)

def resolve_material_only_review_scope(recovery):
    if not recovery or not recovery.get('operation_id'):
        return recovery
    previous = recovery.get('previous_choices', {})
    findings = (recovery.get('rendered_review') or {}).get('visual_findings', [])
    if not findings or not all((isinstance(row, dict) and row.get('material_id') and row.get('visual_span_id') for row in findings)):
        return recovery
    prefixes = {'sfx': 'sound', 'learned_audio': 'sound', 'native_effect': 'effect', 'native_transition': 'effect', 'sticker': 'sticker', 'native_text_style': 'text', 'effect_caption_preset': 'text'}
    available = set()
    for decision in previous.get('decisions', []):
        scope = recovery.get('component_changes_by_node', {}).get(str(decision['node']), []) if recovery.get('component_changes_by_node') else recovery.get('material_kinds', [])
        available.update(((binding.get('material_id'), binding.get('visual_span_id')) for binding in decision.get('editing_material_bindings', []) if prefixes.get(str(binding.get('material_id', '')).split(':', 1)[0]) in scope))
    targets = {(row['material_id'], row['visual_span_id']) for row in findings}
    if not targets <= available:
        return recovery
    result = copy.deepcopy(recovery)
    result.setdefault('visual_span_ids', sorted({span for _, span in targets}))
    retained = result['previous_choices']
    if 'ordinary_captions' not in retained:
        record_path = Path(str(previous.get('REDACTED_91', '')))
        if not record_path.is_file():
            raise ValueError('REDACTED_94')
        record = json.loads(record_path.read_text(encoding='utf-8-sig'))
        answer = json.loads(record['response_text'])
        if 'ordinary_captions' in answer:
            retained['ordinary_captions'] = copy.deepcopy(answer['ordinary_captions'])
    if 'ordinary_captions' in retained:
        result['preserve_ordinary_captions'] = True
    return result

def resolve_preserved_temporal_picture_bindings(recovery, pictures, execution_catalog):
    if not recovery:
        return recovery
    previous = recovery.get('previous_choices', {})
    record_path = Path(str(previous.get('REDACTED_91', '')))
    if not record_path.is_file():
        return recovery
    pending = [binding for decision in previous.get('decisions', []) for binding in decision.get('editing_material_bindings', []) if str(binding.get('visual_sample_id', '')).startswith('REDACTED_93')]
    if not pending:
        return recovery
    old_pictures = json.loads(record_path.read_text(encoding='utf-8-sig')).get('work_identity', {}).get('current_canvas_pictures', {})

    def temporal_samples(pages):
        for slot, page in (pages or {}).items():
            for sample in page.get('samples', []):
                source = sample.get('source_identity', {})
                stamp = sample.get('decoded_source_timestamp_us')
                clock = source.get('source_timeline_mapping', {})
                fields = ('source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us')
                if type(stamp) is not int or not source.get('path') or (not source.get('visual_span_id')) or (not all((type(clock.get(key)) is int for key in fields))) or (clock['timeline_start_us'] >= clock['timeline_end_us']) or (not clock['source_start_us'] <= stamp < clock['source_end_us']):
                    continue
                identity = [slot, source.get('visual_span_id'), str(Path(source['path']).resolve()).casefold(), source.get('bytes'), source.get('modified_ns'), stamp, page.get('canvas'), [clock[key] for key in fields]]
                yield (f"{slot}REDACTED_92{sample['preview_index']}", json.dumps(identity, sort_keys=True))
    old = dict(temporal_samples(old_pictures))
    current = {}
    for sample_id, identity in temporal_samples(pictures):
        current.setdefault(identity, sample_id)
    result = copy.deepcopy(recovery)
    for decision in result.get('previous_choices', {}).get('decisions', []):
        node = decision['node']
        changes = recovery.get('component_changes_by_node', {}).get(str(node)) if recovery.get('component_changes_by_node') else recovery.get('material_kinds')
        if changes is None or 'framing' in changes:
            continue
        for binding in decision.get('editing_material_bindings', []):
            sample_id = str(binding.get('visual_sample_id') or '')
            if not sample_id.startswith('REDACTED_93') or binding.get('timing_basis') != 'visual_sample' or str(binding.get('material_id', '')).split(':', 1)[0] not in {'sfx', 'learned_audio', 'native_effect', 'native_transition'} or (binding.get('sticker_placement') is not None) or (not preserved_material_binding(binding, node, recovery, execution_catalog)):
                continue
            historical_id = sample_id.removeprefix('REDACTED_93')
            current_id = current.get(old.get(historical_id))
            if current_id is not None:
                binding['visual_sample_id'] = current_id
    return result

def observed_sample_landings(pictures: dict[str, Any] | None) -> list[dict[str, Any]]:
    result = []
    for slot, page in (pictures or {}).items():
        for row in page.get('samples', []):
            timestamp = row.get('decoded_source_timestamp_us')
            source = row['source_identity']
            if type(timestamp) is not int or not source.get('visual_span_id'):
                continue
            point = {'visual_sample_id': f"{slot}REDACTED_92{row['preview_index']}", 'visual_span_id': source['visual_span_id'], 'image_number': row['image_number'], 'preview_index': row['preview_index'], 'source_path': source['path'], 'source_timestamp_us': timestamp}
            from scripts.edit_plan_preflight import _framing_at_source
            source_sample = next((sample for sample in page.get('uncropped_source_comparison', {}).get('samples', []) if sample['preview_index'] == row['preview_index'] and sample.get('decoded_source_timestamp_us') == timestamp), None)
            if source_sample:
                point['uncropped_source_image_number'] = source_sample['image_number']
                point['uncropped_source_preview_index'] = source_sample['preview_index']
            point['canvas_clip_settings'] = copy.deepcopy(row.get('applied_clip_settings') or _framing_at_source(source, timestamp))
            try:
                point['timeline_us'] = project_observed_frame(source, point)
            except (KeyError, ValueError):
                continue
            result.append(point)
    return result

def project_sticker_motion_point(point, span, node_start_us):
    from scripts.edit_plan_preflight import _framing_at_source
    observed = point['observed_visual_sample']
    at = project_observed_frame(span, observed)
    old = observed['canvas_clip_settings']
    new = _framing_at_source(span, observed['source_timestamp_us'])
    rx = float(new.get('scale_x', 1)) / float(old.get('scale_x', 1))
    ry = float(new.get('scale_y', 1)) / float(old.get('scale_y', 1))
    placement = point['observed_placement']
    x = (placement['center_x'] - 0.5 - old.get('transform_x', 0)) * rx + 0.5 + new.get('transform_x', 0)
    y = (placement['center_y'] - 0.5 + old.get('transform_y', 0)) * ry + 0.5 - new.get('transform_y', 0)
    return {**point, 'node_offset_us': at - node_start_us, 'clip_settings': {'transform_x': 2 * x - 1, 'transform_y': 1 - 2 * y, 'scale_x': placement['scale'] * rx, 'scale_y': placement['scale'] * ry, 'rotation': placement['rotation']}}

def editing_family_for_route(editing_route: str='voice_led') -> str:
    if editing_route not in {'voice_led', 'music_led', ''}:
        raise ValueError(f'REDACTED_95{editing_route}')
    return GOAL_DIRECTED

def family_editing_training_context(editing_route: str='voice_led', *, operation=None, slot=None) -> dict[str, Any]:
    family = editing_family_for_route(editing_route)
    creators = tuple(dict.fromkeys((str(row['creator_id']) for row in _jsonl(TIMELINES))))
    examples = [row for creator in creators for row in creator_training_examples(creator)]
    from scripts.visual_selection_policy import editing_work_type
    return {'editing_family': family, 'work_type': editing_work_type(operation, slot, editing_route), 'registered_user_content': copy.deepcopy((operation or {}).get('creative_facts_quotes', [])), 'editing_model_id': f'aheng_editing_{family}_v2', 'creator_id': family, 'creator_ids': list(creators), 'reference_binding_method': 'complete_evidence_pool_pending_goal_selection', 'complete_observed_timelines': examples, 'decision_scope': ['shot_selection_and_source_windows', 'shot_selection_and_order', 'cut_pacing', 'composition_and_motion', 'shot_color_matching_and_reference_grade', 'speed_mapping_and_freeze', 'ordinary_captions', 'effect_captions', 'sound_effects', 'visual_effects_and_stickers', 'source_audio', 'background_music', 'music_beats_and_phrases'], 'voice_policy': 'no_narration' if editing_route == 'music_led' else 'preserve_approved_voice', 'evidence_gaps': ['ato_effect_lifetimes_and_native_resources_not_fully_bound', 'li_xiaopang_caption_lifetimes_and_audio_identity_not_complete' if any((row.get('evidence', {}).get('coverage') == 'all_existing_scene_sampling_frames_reviewed_in_source_order' for row in examples if row['sample_id'].startswith('li_xiaopang_'))) else 'li_xiaopang_visual_anchors_are_sparse'] if any((row.get('sample_id', '').startswith(('ato_', 'li_xiaopang_')) for row in examples)) else [], 'compiler_rule': 'REDACTED_96'}

def production_editing_context(editing_route: str='voice_led', *, operation=None, slot=None) -> dict[str, Any]:
    operation = operation or {}
    automatic = operation.get('editorial_reference_policy') == 'verified_work_v1' and operation.get('operation_id') and slot and (not operation.get('creative_modification')) and (not operation.get('execution_config', {}).get('editing_reference_manifest'))
    family = editing_family_for_route(editing_route)
    from scripts.visual_selection_policy import editing_work_type
    return {**({'selection_scope': {'operation_id': operation['operation_id'], 'slot': slot, 'policy': operation['editorial_reference_policy']}} if automatic else {}), 'editing_family': family, 'work_type': editing_work_type(operation, slot, editing_route), 'registered_user_content': copy.deepcopy((operation or {}).get('creative_facts_quotes', [])), 'editing_model_id': f'aheng_editing_{family}_v2', 'creator_id': family, 'creator_ids': [], 'reference_binding_method': 'current_work_without_online_reference', 'complete_observed_timelines': [], 'decision_scope': ['shot_selection_and_source_windows', 'shot_selection_and_order', 'cut_pacing', 'composition_and_motion', 'shot_color_matching_and_reference_grade', 'speed_mapping_and_freeze', 'ordinary_captions', 'effect_captions', 'sound_effects', 'visual_effects_and_stickers', 'source_audio', 'background_music', 'music_beats_and_phrases'], 'voice_policy': 'no_narration' if editing_route == 'music_led' else 'preserve_approved_voice', 'evidence_gaps': [], 'compiler_rule': 'REDACTED_97'}

def requests_four_creator_editing(requirement: Any) -> bool:
    text = json.dumps(requirement, ensure_ascii=False) if not isinstance(requirement, str) else requirement
    compact = ''.join(text.split()).casefold()
    return 'REDACTED_98' in compact or 'REDACTED_99' in compact

def goal_selection_input(payload):
    original = json.dumps(payload, ensure_ascii=False)
    if len(original) <= 1000000:
        return (original, '')
    import os
    projected = copy.deepcopy(payload)
    for reference in projected['reference_catalogue']:
        events = reference.get('observed_frame_events', [])
        paths = [event.get('source_frame') for event in events]
        if paths and all((isinstance(path, str) and path for path in paths)):
            prefix = os.path.commonprefix(paths)
            prefix = prefix[:max(prefix.rfind('/'), prefix.rfind('\\')) + 1]
            if prefix:
                reference['source_frame_path_prefix'] = prefix
                for event in events:
                    event['source_frame'] = event['source_frame'][len(prefix):]

    def table(value):
        if isinstance(value, dict):
            return {key: table(item) for key, item in value.items()}
        if isinstance(value, list):
            if len(value) >= 3 and all((isinstance(item, dict) for item in value)):
                keys = list(value[0])
                if keys and all((set(item) == set(keys) for item in value)):
                    return {'columns': keys, 'rows': [[table(item[key]) for key in keys] for item in value]}
            return [table(item) for item in value]
        return value
    encoded = share_identical_packaging_values(table(projected))
    data = json.dumps(encoded, ensure_ascii=False, separators=(',', ':'))
    return (data, 'REDACTED_100')

def _work_digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

@lru_cache(maxsize=128)
def _original_digest(path, size, modified_ns):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def _reference_voice_mode(voice):
    status = voice.get('status')
    if status in {'music_plus_burned_text_no_spoken_narration', 'no_meaningful_spoken_narration_confirmed', 'music_lyric_detection_not_admitted_as_creator_narration'}:
        return 'music_led'
    if status in {'trained_voice_bound', 'source_mix_bound_pending_voice_separation', 'source_stem_bound', 'source_vocal_stem_bound', 'source_track_bound'} and voice.get('events'):
        return 'voice_led'
    return None

def verified_work_candidates(context, content, requirement, *, retained=None):
    if not TIMELINES.is_file():
        return []
    policy = Path(__file__).resolve().parents[1] / 'REDACTED_101'
    if not policy.is_file():
        return []
    eligible = json.loads(policy.read_text(encoding='utf-8-sig'))['training_source_sha256']
    rows = [r for r in _jsonl(TIMELINES) if r['sample_id'] in eligible]
    mode = 'music_led' if context.get('voice_policy') == 'no_narration' else 'voice_led'
    if retained:
        rows = [row for row in rows if row['sample_id'] == retained and (_reference_voice_mode(row.get('tracks', {}).get('voice_performance', {})) or 'music_led') == mode]
    else:
        rows = [row for row in rows if _reference_voice_mode(row.get('tracks', {}).get('voice_performance', {})) == mode]
    if not rows:
        return []
    frames, sounds = reference_event_evidence(rows)

    def terms(value):
        text = json.dumps(value, ensure_ascii=False)
        return {word[i:i + 2] for word in re.findall('REDACTED_102', text) for i in range(len(word) - 1)}
    goal = terms([requirement, context.get('work_type'), context.get('registered_user_content')])
    material = terms(content)
    script = terms(content.get('script', [])) if isinstance(content, dict) else set()
    from collections import Counter
    title_frequency = Counter((t for r in rows for t in terms(r.get('title'))))
    query_chars = set(''.join(goal | script))
    char_frequency = Counter((c for r in rows for c in set(r.get('title') or '')))
    observed = {}
    for item in content.values() if isinstance(content, dict) else ():
        if isinstance(item, dict) and item.get('source_id') and item.get('visual_statement'):
            observed.setdefault(item['source_id'], set()).update(terms(item['visual_statement']))
    occurrences = Counter((t for group in observed.values() for t in group))
    shots = {key: Counter((t for frame in events for t in terms(frame.get('script_or_visual')))) for key, events in frames.items()} if occurrences else {}
    frequency = Counter((t for group in shots.values() for t in group))

    def visual_match(key):
        group = shots.get(key)
        if not group:
            return 0.0

        def weight(t):
            return math.log((len(shots) + 1) / (1 + frequency[t]))
        norm = math.sqrt(sum((count * weight(t) ** 2 for t, count in group.items())))
        return sum((math.sqrt(count * occurrences[t]) * weight(t) ** 2 for t, count in group.items())) / max(1.0, norm)
    scores = []
    for row in rows:
        key = row['sample_id']
        events = frames.get(key, [])
        tracks = row.get('tracks', {})
        audio = sounds.get(key, [])
        if not events or not row.get('source_video') or (not (audio or tracks.get('background_music', {}).get('events'))):
            continue
        source = ROOT / row['source_video']
        if not source.is_file() or not source.stat().st_size:
            continue
        title = terms(row.get('title'))
        visual = terms([item.get('script_or_visual') for item in events])
        score = sum(((4 * len(goal & tokens) + len(material & tokens)) / math.sqrt(max(len(tokens), 1)) for tokens in (title, visual)))
        score += sum((6 / title_frequency[t] for t in (goal | script) & title)) + len(script & visual) / math.sqrt(max(len(visual), 1))
        overlap = query_chars & set(row.get('title') or '')
        tie = sum((1 / char_frequency[c] for c in sorted(overlap)))
        scores.append((score + visual_match(key), tie, key, row, events, audio))
    candidates = []
    for _, _, key, row, events, audio in sorted(scores, key=lambda x: (-x[0], -x[1], x[2])):
        paths = [ROOT / row['source_video']]
        stat = paths[0].stat()
        if _original_digest(paths[0], stat.st_size, stat.st_mtime_ns) != eligible[key]:
            continue
        paths.extend(dict.fromkeys((ROOT / e['source_frame'] for e in events if e.get('source_frame'))))
        if len(paths) < 2 or any((not p.is_file() or not p.stat().st_size for p in paths)):
            continue
        version = _work_digest([row, events, audio, [(p.stat().st_size, p.stat().st_mtime_ns) for p in paths]])
        candidates.append({**row, 'evidence_version': version})
        if len(candidates) == 4:
            break
    return candidates

def _system_binding(context, work):
    return {**context['selection_scope'], 'source': 'system_goal_selection', 'sample_id': work['sample_id'], 'evidence_version': work['evidence_version'], 'decision_scope': context['decision_scope']}

def recover_goal_answer(context, payload, result):
    scope = context.get('selection_scope')
    if not scope or context.get('registered_reference'):
        return result
    catalogue = payload.get('reference_catalogue') or []
    if not any(('evidence_version' in row for row in catalogue)):
        return result
    if payload.get('selection_scope', scope) != scope:
        return None
    matches = [row for row in catalogue if row.get('sample_id') == result.get('main_reference_id')]
    if len(matches) != 1 or not matches[0].get('evidence_version'):
        raise ValueError('REDACTED_103')
    return {**result, **_select_mix_event(matches[0], payload.get('current_content'), result), 'technique_reference_ids': [], 'selected_work': _system_binding(context, matches[0])}

def _restore_system_work(context, goal):
    binding = goal.get('selected_work')
    if not binding or not context.get('selection_scope') or context.get('registered_reference'):
        return context
    if binding.get('operation_id') != context['selection_scope']['operation_id']:
        return context
    if goal.get('main_reference_id') != binding['sample_id'] or goal.get('technique_reference_ids'):
        raise ValueError('REDACTED_104')
    rows = verified_work_candidates(context, {}, '', retained=binding['sample_id'])
    if len(rows) != 1 or _system_binding(context, rows[0]) != binding:
        raise ValueError('REDACTED_105')
    return {**context, 'complete_observed_timelines': rows}

def select_goal_context(context, current_content, requirement, *, runner, response_record_path, images=(), select_materials=False, music_candidates=None):
    from scripts.build_aheng_editing_training import concrete_reference_tracks, has_unbound_reference_annotations
    examples = context.get('complete_observed_timelines', [])
    automatic = bool(context.get('selection_scope') and (not examples) and (not context.get('registered_reference')) and (not context.get('existing_visual_work')) and (not context.get('repair_requirement')))
    if automatic:
        examples = verified_work_candidates(context, current_content, requirement)
        if not examples:
            context = {**context, 'evidence_gaps': [*context.get('evidence_gaps', []), 'no_verified_compatible_work']}
    frame_evidence = {} if automatic else reference_event_evidence(examples, include_audio=False)[0]
    by_id = {str(row['sample_id']): row for row in examples}
    catalogue = []
    for row in examples:
        if automatic:
            catalogue.append({**{k: row[k] for k in ('sample_id', 'title', 'duration_seconds', 'evidence_version')}, 'voice_evidence': row['tracks']['voice_performance'].get('status'), 'music_evidence': row['tracks'].get('background_music', {}).get('status')})
            continue
        tracks = row.get('tracks', {})
        entry = {'sample_id': row['sample_id'], 'title': row.get('title'), 'duration_seconds': row.get('duration_seconds'), 'ordered_shots': tracks.get('shot_decisions', {}), 'captions': tracks.get('ordinary_captions', {}), 'voice': tracks.get('voice_performance', {}), 'effect_captions': tracks.get('effect_captions', {}), 'sound_effects': tracks.get('sound_effects', {}), 'visual_effects': tracks.get('visual_effects', {}), 'music': tracks.get('background_music', {}), 'measured_reference_motion': tracks.get('measured_reference_motion', {}), 'continuous_source_observations': row.get('source_reference_evidence', {}).get('source_shot_understanding', {}), 'observation_limits': row.get('evidence', {}).get('visual_review_scope'), **({'reference_events': row} if not tracks else {})}
        if has_unbound_reference_annotations(row):
            bound = concrete_reference_tracks(row, [], [])
            for key in ('ordered_shots', 'captions', 'effect_captions', 'visual_effects'):
                entry.pop(key)
            entry['observed_frame_events'] = frame_evidence.get(str(row['sample_id']), [])
            for name, track in (('voice', 'voice_performance'), ('sound_effects', 'sound_effects'), ('music', 'background_music')):
                entry[name] = bound[track]
        catalogue.append(entry)
    properties = {'content_subject': {'type': 'string', 'minLength': 1}, 'audience_goal': {'type': 'string', 'minLength': 1}, 'editing_methods': {'type': 'array', 'minItems': 1, 'items': {'type': 'string'}}, 'sound_design': {'type': 'string', 'minLength': 1}}
    if by_id:
        properties.update({'main_reference_id': {'type': 'string', 'enum': list(by_id)}, 'technique_reference_ids': {'type': 'array', 'items': {'type': 'string', 'enum': list(by_id)}}})
    if automatic and by_id:
        properties.pop('technique_reference_ids')
    candidate_keys = list(current_content) if select_materials else []
    indexed_candidates = select_materials and 2 * (len(candidate_keys) + len(by_id)) > 1000
    if select_materials:
        candidate_id = {'type': 'integer', 'minimum': 0, 'maximum': len(candidate_keys) - 1} if indexed_candidates else {'type': 'string', 'enum': candidate_keys}
        properties['candidate_indices' if indexed_candidates else 'candidate_ids'] = {'type': 'array', 'minItems': 1, 'items': candidate_id}
        properties['action_candidate_indices' if indexed_candidates else 'action_candidate_ids'] = {'type': 'array', 'items': candidate_id}
    payload = {'requirement': requirement, 'current_content': current_content, 'registered_user_content': context.get('registered_user_content', []), 'work_type': context.get('work_type'), 'voice_policy': context.get('voice_policy'), 'registered_reference': context.get('registered_reference'), 'repair_requirement': context.get('repair_requirement'), 'existing_visual_work': context.get('existing_visual_work'), 'other_work_goals': context.get('other_work_goals', []), 'reference_catalogue': catalogue, 'select_materials': select_materials}
    if music_candidates is not None:
        properties['bgm_id'] = {'type': 'string', 'enum': ['', *music_candidates]}
        properties['target_duration_us'] = {'type': 'integer', 'minimum': 1}
        payload['music_candidates'] = music_candidates
    if indexed_candidates:
        payload['candidate_index_to_id'] = candidate_keys
    if automatic:
        payload['selection_scope'] = context['selection_scope']
    serialized_input, encoding_note = goal_selection_input(payload)
    if indexed_candidates:
        encoding_note += 'REDACTED_106'
    result = runner(('REDACTED_107' if automatic and by_id else 'REDACTED_108' if by_id else 'REDACTED_109') + 'REDACTED_110' + ('REDACTED_111' if by_id and (not automatic) else '') + 'REDACTED_112' + ('REDACTED_113' if select_materials else '') + ('REDACTED_114' if music_candidates is not None else '') + encoding_note + serialized_input, {'type': 'object', 'REDACTED_32': False, 'properties': properties, 'required': list(properties)}, response_record_path=response_record_path, work_identity={'kind': 'goal_and_complete_reference_selection', 'input': payload}, **{'images': list(images)} if images else {})
    scope = {}
    if music_candidates is not None:
        bgm_id, duration = (result.pop('bgm_id'), result.pop('target_duration_us'))
        if bgm_id not in {'', *music_candidates} or type(duration) is not int or duration <= 0:
            raise ValueError('REDACTED_115')
        scope['upstream_editing_request'] = {'bgm_id': bgm_id, 'target_duration_us': duration}
    if select_materials:
        if indexed_candidates:
            for field, target in (('candidate_indices', 'candidate_ids'), ('action_candidate_indices', 'action_candidate_ids')):
                indices = result.pop(field)
                if not isinstance(indices, list) or any((type(index) is not int or not 0 <= index < len(candidate_keys) for index in indices)):
                    raise ValueError('REDACTED_116')
                result[target] = [candidate_keys[index] for index in indices]
        selected = list(dict.fromkeys(result.pop('candidate_ids')))
        actions = list(dict.fromkeys(result.pop('action_candidate_ids')))
        if not selected or any((key not in current_content for key in selected)) or (not set(actions) <= set(selected)):
            raise ValueError('REDACTED_117')
        scope['material_observation_scope'] = {'candidate_ids': selected, 'action_candidate_ids': actions}
    if automatic and by_id:
        work = by_id[result['main_reference_id']]
        result = {**result, **_select_mix_event(work, current_content, result), 'technique_reference_ids': [], 'selected_work': _system_binding(context, work)}
        return {**copy.deepcopy(context), **scope, 'creative_goal': result, 'editing_reference_sample_id': work['sample_id'], 'reference_binding_method': 'system_goal_selection', 'complete_observed_timelines': [copy.deepcopy(work)]}
    if by_id:
        ids = list(dict.fromkeys([result['main_reference_id'], *result['technique_reference_ids']]))
        if any((sample_id not in by_id for sample_id in ids)):
            raise ValueError('REDACTED_118')
        if context.get('registered_reference') and result['main_reference_id'] != examples[0]['sample_id']:
            raise ValueError('REDACTED_119')
        return {**copy.deepcopy(context), 'creative_goal': result, **scope, 'editing_reference_sample_id': result['main_reference_id'], 'reference_binding_method': 'current_goal_and_registered_reference', 'complete_observed_timelines': [copy.deepcopy(by_id[sample_id]) for sample_id in ids]}
    return {**copy.deepcopy(context), 'creative_goal': result, **scope, 'reference_binding_method': 'current_work_goal_selection_without_online_reference', 'complete_observed_timelines': []}

def context_for_goal(context, goal):
    if not goal:
        return context
    if context.get('registered_reference') and goal.get('selected_work'):
        goal = {k: v for k, v in goal.items() if k not in {'selected_work', 'main_reference_id', 'technique_reference_ids'}}
    context = _restore_system_work(context, goal)
    current_goal = copy.deepcopy(goal)
    timelines = context.get('complete_observed_timelines', [])
    by_id = {str(row['sample_id']): row for row in timelines}
    if not by_id and (not context.get('registered_reference')):
        current_goal.pop('selected_work', None)
        current_goal.pop('main_reference_id', None)
        current_goal.pop('technique_reference_ids', None)
        result = {**copy.deepcopy(context), 'creative_goal': current_goal, 'reference_binding_method': 'current_work_goal_selection_without_online_reference', 'complete_observed_timelines': []}
        result.pop('editing_reference_sample_id', None)
        return result
    main_reference_id = current_goal.get('main_reference_id')
    technique_reference_ids = current_goal.get('technique_reference_ids', [])
    if not main_reference_id and context.get('registered_reference') and (len(by_id) == 1):
        main_reference_id = next(iter(by_id))
        current_goal['main_reference_id'] = main_reference_id
        current_goal['technique_reference_ids'] = []
    ids = list(dict.fromkeys([main_reference_id, *technique_reference_ids]))
    if any((sample_id not in by_id for sample_id in ids)):
        raise ValueError('REDACTED_120')
    return {**context, 'creative_goal': current_goal, 'editing_reference_sample_id': main_reference_id, 'reference_binding_method': 'system_goal_selection' if current_goal.get('selected_work') and (not context.get('registered_reference')) else 'current_goal_and_registered_reference', 'complete_observed_timelines': [copy.deepcopy(by_id[sample_id]) for sample_id in ids]}

def reference_event_evidence(examples, *, include_audio=True):
    from scripts.build_aheng_editing_training import REFERENCE_FRAME_FACTS
    path = BUILT / 'REDACTED_121'
    if not path.is_file():
        return ({}, {})
    selected = {str(example['sample_id']) for example in examples}
    by_work = {}
    fields = REFERENCE_FRAME_FACTS
    for frame in _jsonl(path):
        if str(frame['sample_id']) in selected:
            by_work.setdefault(str(frame['sample_id']), []).append({key: copy.deepcopy(frame[key]) for key in fields if key in frame})
    audio_by_work = {}
    audio_path = BUILT / 'REDACTED_122'
    if include_audio and audio_path.is_file():
        for event in _jsonl(audio_path):
            if str(event['sample_id']) in selected:
                audio_by_work.setdefault(str(event['sample_id']), []).append(event)
    return (by_work, audio_by_work)

def _select_mix_event(work, current_content, goal):
    from collections import Counter
    frames, sounds = reference_event_evidence([work])
    rows = frames.get(work['sample_id'], [])
    if not rows:
        return {}

    def terms(text):
        return {word[i:i + 2] for word in re.findall('REDACTED_102', text) for i in range(len(word) - 1)}

    def visible(r):
        return terms((r.get('script_or_visual') or '').split('REDACTED_123')[-1])
    frequency = Counter((t for row in rows for t in visible(row)))
    script = current_content.get('script') if isinstance(current_content, dict) else None
    words = terms(''.join((str(x.get('text', '')) for x in script or [] if isinstance(x, dict))))
    request = terms(json.dumps([goal.get(k) for k in ('content_subject', 'editing_methods', 'sound_design')], ensure_ascii=False))
    moments = [x['time_seconds'] for x in sounds.get(work['sample_id'], []) if isinstance(x.get('time_seconds'), (int, float))]

    def score(row):
        v = visible(row)
        return (sum(((3 * (t in words) + (t in request)) / frequency[t] for t in sorted(v))), any((abs(float(row['time_seconds']) - m) < 0.15 for m in moments)))
    chosen = max(rows, key=score)
    return {'mix_demonstration_event': chosen['event_id']} if chosen.get('event_id') and any(score(chosen)) else {}

def _mixed_demonstration(example, frames, audio, goal, cache, images, paths):
    import av
    import numpy as np
    from PIL import Image
    from tempfile import TemporaryDirectory
    if not frames or not goal or (not example.get('source_video')):
        return
    source = ROOT / example['source_video']
    duration = round(example.get('duration_seconds', 0) * 1000000.0)
    if not source.is_file() or duration < 2000000:
        return
    chosen = goal.get('mix_demonstration_event')
    selected = next((f for f in frames if chosen and f.get('event_id') == chosen), None)
    if selected is None:
        return
    start = max(0, min(duration - 2000000, round(float(selected['time_seconds']) * 1000000.0) - 500000))
    stop = start + 2000000
    cache.mkdir(parents=True, exist_ok=True)
    key = 'REDACTED_124' + str(start)
    sheet, record = (cache / (key + 'REDACTED_57'), cache / (key + 'REDACTED_58'))
    if not (sheet.is_file() and record.is_file()):
        with av.open(str(source)) as c:
            if not c.streams.audio or not c.streams.video:
                return
            c.streams.video[0].thread_count = 2
            c.seek(max(0, start - 250000))
            sound = av.AudioResampler(format='flt', layout='mono', rate=16000)
            w = np.zeros(32000, np.float32)
            filled = np.zeros(len(w), bool)
            pictures = []
            times = []
            passed = set()
            for packet in c.demux(c.streams.video[0], c.streams.audio[0]):
                for f in packet.decode():
                    if f.time is None:
                        continue
                    t = round(f.time * 1000000.0)
                    if isinstance(f, av.VideoFrame):
                        if start + len(times) * 250000 <= t < stop and len(times) < 8:
                            pictures.append(np.rot90(f.to_ndarray(width=160, height=284, format='rgb24') if f.width < f.height else f.to_ndarray(width=284, height=160, format='rgb24'), f.rotation // 90))
                            times.append(t)
                    else:
                        for chunk in sound.resample(f):
                            if chunk.time is None:
                                continue
                            offset = round((chunk.time - start / 1000000.0) * 16000)
                            v = chunk.to_ndarray().ravel()
                            a, b = (max(0, offset), min(len(w), offset + len(v)))
                            if b > a:
                                w[a:b] = v[a - offset:b - offset]
                                filled[a:b] = True
                if packet.dts is not None and float(packet.dts * packet.time_base) * 1000000.0 > stop + 300000:
                    passed.add(packet.stream.index)
                if len(passed) == 2 or (len(times) == 8 and filled[-1] and filled.all()):
                    break
        if len(times) != 8 or not filled.all():
            return
        fft = np.abs(np.fft.rfft(w.reshape(200, 160) * np.hanning(160)))[:, :80]
        db = 20 * np.log10((fft + 1e-08) / (fft.max() + 1e-08))
        spec = np.uint8(np.clip((db + 65) * 255 / 65, 0, 255)).T[::-1]
        panels = []
        for half in range(2):
            strip = Image.fromarray(np.concatenate(pictures[half * 4:half * 4 + 4], axis=1))
            mix = Image.fromarray(spec[:, half * 100:half * 100 + 100]).resize((strip.width, 80)).convert('RGB')
            panels.append(np.concatenate([np.asarray(strip), np.asarray(mix)], axis=0))
        measured = dict(source_video=example['source_video'], start_us=start, end_us=stop, frame_pts_us=times, source_audio_stream=0, event_id=selected.get('event_id'), spectrogram='REDACTED_125', samples_16k_sha256=hashlib.sha256(w.tobytes()).hexdigest())
        with TemporaryDirectory(dir=cache) as work:
            tmp = Path(work)
            Image.fromarray(np.vstack(panels)).save(tmp / sheet.name)
            (tmp / record.name).write_text(json.dumps(measured, ensure_ascii=False), 'utf8')
            (tmp / sheet.name).replace(sheet)
            (tmp / record.name).replace(record)
    evidence = json.loads(record.read_text('utf8'))
    path = str(sheet.resolve())
    if path not in paths:
        paths.append(path)
        images.append(path)
    example['tracks']['original_mix_window'] = {**evidence, 'image_number': paths.index(path) + 1}

def attach_reference_frame_events(examples, images, *, goal=None):
    from scripts.build_aheng_editing_training import concrete_reference_tracks
    images = list(images)
    by_work, audio_by_work = reference_event_evidence(examples)
    paths = [str(Path(image).resolve()) for image in images]
    for example in examples:
        frames = by_work.get(str(example['sample_id']))
        if not frames:
            continue
        frames.sort(key=lambda frame: float(frame['time_seconds']))
        original_voice = example.get('tracks', {}).get('voice_performance', {}).get('events', [])
        example['tracks'] = concrete_reference_tracks(example, frames, audio_by_work.get(str(example['sample_id']), []))
        example.setdefault('tracks', {})['observed_frame_events'] = frames
        if example.get('evidence_version') and original_voice:
            sources = [{'time_range': r['time_range'], 'source_mix': r['source_mix']} for r in original_voice if r.get('time_range') and r.get('source_mix') and (ROOT / r['source_mix']).is_file()]
            if sources:
                example['tracks']['original_mix_sources'] = sources
        if example.get('evidence_version'):
            from scripts.make_frame_contact_sheets import make_sheet
            from tempfile import TemporaryDirectory
            unique = list(dict.fromkeys((str((ROOT / x['source_frame']).resolve()) for x in frames)))
            cache = ROOT / 'REDACTED_126' / 'REDACTED_127' / example['evidence_version']
            for start in range(0, len(unique), 16):
                page = unique[start:start + 16]
                sheet = cache / f'{start:04d}REDACTED_128'
                if not sheet.is_file():
                    cache.mkdir(parents=True, exist_ok=True)
                    with TemporaryDirectory(dir=cache) as work:
                        temp = Path(work) / sheet.name
                        make_sheet([Path(p) for p in page], temp, 4, math.ceil(len(page) / 4))
                        temp.replace(sheet)
                path = str(sheet.resolve())
                if path not in paths:
                    images.append(path)
                    paths.append(path)
                for frame in frames:
                    source = str((ROOT / frame['source_frame']).resolve())
                    if source in page:
                        frame['image_number'] = paths.index(path) + 1
                        frame['cell_number_row_major'] = page.index(source) + 1
            if goal and (goal.get('selected_work') or {}).get('sample_id') == example['sample_id']:
                _mixed_demonstration(example, frames, audio_by_work.get(str(example['sample_id']), []), goal, cache, images, paths)
            continue
        for frame in frames:
            if frame.get('is_shot_change') is not False:
                continue
            source = Path(frame['source_frame'])
            source = (ROOT / source).resolve() if not source.is_absolute() else source.resolve()
            if not source.is_file():
                raise FileNotFoundError(f'REDACTED_129{source}')
            image = str(source)
            if image not in paths:
                images.append(image)
                paths.append(image)
            frame['image_number'] = paths.index(image) + 1
    return images

def attach_selected_reference_evidence(context, images):
    from scripts.aheng_edit_intent import analyze_reference
    images = attach_reference_frame_events(context['complete_observed_timelines'], images, goal=context.get('creative_goal'))
    for example in context['complete_observed_timelines']:
        motion = learned_reference_motion(example['sample_id'], example.get('source_video'))
        if motion:
            example.setdefault('tracks', {})['measured_reference_motion'] = motion
        else:
            example.get('tracks', {}).pop('measured_reference_motion', None)
        if example.get('source_video') and (not example.get('evidence_version')):
            source = Path(example['source_video'])
            if not source.is_absolute():
                source = ROOT / source
            example['source_reference_evidence'] = analyze_reference(source)
        evidence = example.get('source_reference_evidence', example)
        for sheet in evidence.get('reference_frame_sheets', {}).get('sheets', []):
            path = Path(sheet['path'])
            if not path.is_file():
                raise FileNotFoundError(f'REDACTED_130{path}')
            paths = [str(Path(p).resolve()) for p in images]
            if str(path.resolve()) not in paths:
                images.append(path)
            sheet['image_number'] = [str(Path(p).resolve()) for p in images].index(str(path.resolve())) + 1
    return images

def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines() if line.strip()]

def learned_reference_motion(sample_id: str, source_video: str | None=None, *, workspace_root: Path | None=None) -> dict | None:
    root = Path(workspace_root or ROOT)
    if not sample_id or any((c not in 'REDACTED_131' for c in sample_id)):
        return None
    path = root / 'REDACTED_132' / (sample_id + 'REDACTED_58')
    if not path.is_file():
        return None
    evidence = json.loads(path.read_text(encoding='utf-8-sig'))
    source = Path(evidence.get('source', ''))
    if not source.is_absolute():
        source = root / source
    if evidence.get('sample_id') != sample_id or not source.is_file():
        return None
    if source_video:
        expected = Path(source_video)
        if not expected.is_absolute():
            expected = root / expected
        if expected.resolve() != source.resolve():
            return None
    stat = source.stat()
    if (stat.st_size, stat.st_mtime_ns) != (evidence.get('source_bytes'), evidence.get('source_modified_ns')):
        return None
    return evidence

def learned_reference_observations(source_video: str) -> dict[str, Any] | None:
    source = Path(source_video)
    if not source.is_absolute():
        source = ROOT / source
    if not source.is_file():
        return None
    source = source.resolve()
    stat = source.stat()
    identity = {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
    key = hashlib.sha256(json.dumps(identity, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    directory = ROOT / 'REDACTED_133' / key
    result = {}
    raw_path = directory / 'analysis.json'
    if raw_path.is_file():
        raw = json.loads(raw_path.read_text(encoding='utf-8'))
        if raw.get('source_identity') == identity:
            normalized = directory / 'REDACTED_134'
            from scripts.aheng_edit_intent import concrete_source_observations
            result['source_shot_understanding'] = concrete_source_observations(json.loads(normalized.read_text(encoding='utf-8')) if normalized.is_file() else raw)
            manifest = directory / 'REDACTED_135'
            if manifest.is_file():
                saved = json.loads(manifest.read_text(encoding='utf-8'))
                if saved.get('source_identity') == identity and all((Path(s['path']).is_file() for s in saved.get('sheets', []))):
                    result['reference_frame_sheets'] = saved
    for filename, field in (('audio-analysis.json', 'source_audio_observations'), ('trained-edit-events.json', 'model_predicted_edit_observations')):
        path = directory / filename
        if path.is_file():
            value = json.loads(path.read_text(encoding='utf-8'))
            if value.get('source_identity') == identity:
                result[field] = value
    return result or None

def creator_training_examples(creator_id: str) -> list[dict[str, Any]]:
    values = []
    timeline_rows = _jsonl(TIMELINES)
    if creator_id == 'li_xiaopang' and (not any((row.get('creator_id') == creator_id for row in timeline_rows))):
        path = ROOT / 'QA' / 'REDACTED_136' / 'REDACTED_137'
        for row in _jsonl(path):
            sample = str(row.get('sample_id', ''))
            evidence = learned_reference_motion(sample) or {}
            values.append({'sample_id': sample, 'title': row.get('title', ''), 'duration_seconds': row.get('duration_seconds', 0), 'tracks': {'visual_story': row.get('anchors', []), 'visual_story_coverage': 'sparse_observed_anchors_not_a_complete_visual_transcript', 'voice_performance': {'status': row.get('speech_anchor_status', 'unknown')}, 'measured_reference_motion': evidence}})
        if not values:
            raise ValueError('REDACTED_138')
        return values
    for row in timeline_rows:
        if row.get('creator_id') != creator_id:
            continue
        example = {'sample_id': row['sample_id'], 'source_video': row.get('source_video'), 'title': row.get('title', ''), 'duration_seconds': row.get('duration_seconds', 0), 'evidence': row.get('evidence', {}), 'tracks': row.get('tracks', {})}
        if row.get('source_video'):
            observed = learned_reference_observations(str(row['source_video']))
            if observed:
                example['source_reference_evidence'] = observed
        motion = learned_reference_motion(str(row['sample_id']), row.get('source_video'))
        if motion:
            example['tracks'] = {**example['tracks'], 'measured_reference_motion': motion}
        values.append(example)
    if not values:
        raise ValueError(f'REDACTED_139{creator_id}')
    return values

def _related_complete_sample_ids(reference_sample_id: str) -> list[str]:
    related: list[str] = []
    if not WRITER_SFT.is_dir():
        return related
    for path in sorted(WRITER_SFT.glob('REDACTED_140')):
        for row in _jsonl(path):
            source_id = str(row.get('reference_sample_id', '')).strip()
            target_id = str(row.get('source', '')).rsplit('->', 1)[-1].strip()
            if source_id == reference_sample_id and target_id:
                related.append(target_id)
            elif target_id == reference_sample_id and source_id:
                related.append(source_id)
    return list(dict.fromkeys(related))

def bound_editing_example(reference_sample_id: str, creator_id: str) -> tuple[dict[str, Any], str]:
    examples = creator_training_examples(creator_id)
    by_id = {str(row['sample_id']): row for row in examples}
    if reference_sample_id in by_id:
        return (by_id[reference_sample_id], 'exact_reference_timeline')
    for related_id in _related_complete_sample_ids(reference_sample_id):
        if related_id in by_id:
            return (by_id[related_id], 'registered_full_reference_relation')
    raise ValueError('REDACTED_141' + reference_sample_id)

def creator_editing_training_context(reference_sample_id: str) -> dict[str, Any] | None:
    creator_id = creator_id_for_reference_sample(reference_sample_id)
    if creator_id is None:
        return None
    try:
        example, binding_method = bound_editing_example(reference_sample_id, creator_id)
    except ValueError:
        return None
    return {'editing_model_id': f'aheng_editing_{creator_id}_v1', 'creator_id': creator_id, 'reference_sample_id': reference_sample_id, 'editing_reference_sample_id': str(example['sample_id']), 'reference_binding_method': binding_method, 'complete_observed_timelines': [example], 'decision_scope': ['shot_selection_and_order', 'cut_pacing', 'voice_performance', 'ordinary_captions', 'effect_captions', 'sound_effects', 'visual_effects_and_stickers', 'background_music'], 'compiler_rule': 'REDACTED_142'}

def four_creator_editing_training_context() -> dict[str, Any]:
    examples = []
    for creator_id in FOUR_CREATOR_IDS:
        examples.extend(creator_training_examples(creator_id))
    return {'editing_model_id': 'aheng_editing_four_creator_ensemble_v1', 'creator_id': 'four_creator_ensemble', 'creator_ids': list(FOUR_CREATOR_IDS), 'complete_observed_timelines': examples, 'decision_scope': ['shot_selection_and_order', 'cut_pacing', 'voice_performance', 'ordinary_captions', 'effect_captions', 'sound_effects', 'visual_effects_and_stickers', 'background_music'], 'compiler_rule': 'REDACTED_143'}

def creator_id_for_reference_sample(reference_sample_id: str) -> str | None:
    sample_id = str(reference_sample_id).strip()
    for prefix, creator_id in CREATOR_PREFIXES.items():
        if sample_id.startswith(prefix):
            return creator_id
    return None

def native_ordinary_caption_styles() -> dict[str, Any]:
    config = json.loads((ROOT / 'REDACTED_144').read_text(encoding='utf-8'))
    result = {key: copy.deepcopy(value) for key, value in config['styles'].items() if value.get('ordinary_caption_eligible') and value.get('font_resource')}
    catalog = selectable_material_catalog(json.loads(CATALOG.read_text(encoding='utf-8-sig')))
    for key, value in catalog.get('native_styled_texts', {}).items():
        base = result.get(key.split('__', 1)[0])
        if base is None:
            continue
        animations = list(value.get('text_animations', []))
        if value.get('intro_animation'):
            animations.append(value['intro_animation'])
        if not animations:
            continue
        references = base.get('ordinary_caption_animations', {})
        if not all((str(animation['resource_id']) in references for animation in animations)):
            continue
        row = copy.deepcopy(value)
        row['ordinary_caption_eligible'] = True
        row['animation_references'] = [references[str(a['resource_id'])] for a in animations]
        row['apply_only_when'] = ' '.join((r['apply_only_when'] for r in row['animation_references']))
        result[key] = row
    for row in result.values():
        resource = row['font_resource']
        path = Path(str(resource['path'])).expanduser()
        if not path.is_absolute():
            path = ROOT / path
        resource['path'] = str(path.resolve())
    return result

def compile_ordinary_caption_animations(selection, anchors_by_node, styles):
    result = copy.deepcopy(selection)
    anchors = {str(anchor['anchor_id']): (index, anchor) for index, rows in enumerate(anchors_by_node or []) for anchor in rows}
    bindings = []
    for binding in selection.get('animation_bindings', []):
        index, anchor = anchors[str(binding['semantic_anchor_id'])]
        style = styles[binding['native_style_id']]
        if not style.get('animation_references'):
            raise ValueError('REDACTED_145')
        bindings.append({**binding, 'node': index, 'node_offset_start_us': int(anchor['node_offset_start_us']), 'node_offset_end_us': int(anchor['node_offset_end_us'])})
    result['animation_bindings'] = bindings
    phrases = []
    for binding in selection.get('phrase_bindings', []):
        index, anchor = anchors[str(binding['semantic_anchor_id'])]
        if binding['native_style_id'] not in styles:
            raise ValueError('REDACTED_146')
        focus = binding.get('emphasis_text')
        if focus and focus not in str(anchor.get('text', '')):
            raise ValueError('REDACTED_147')
        phrases.append({**binding, 'node': index, 'node_offset_start_us': int(anchor['node_offset_start_us']), 'node_offset_end_us': int(anchor['node_offset_end_us'])})
    if phrases:
        result['phrase_bindings'] = phrases
    return result

def shares_all_ordinary_caption_centers(material, ordinary_styles):
    if material.get('font_resource') or not ordinary_styles or (not material.get('clip_settings')):
        return False

    def center(style):
        clip = style.get('clip_settings', {})
        return (float(clip.get('transform_x', 0)), float(clip.get('transform_y', 0)))
    return all((center(material) == center(style) for style in ordinary_styles.values()))

def resembles_ordinary_caption(material, ordinary_styles):
    if not ordinary_styles or not material.get('font_resource'):
        return False
    text_style = material.get('text_style') or {}
    color = text_style.get('color', (1, 1, 1))
    if text_style.get('vertical') or min(color) < 0.9:
        return False
    ordinary_size = max((float(style.get('font_size', 0)) for style in ordinary_styles.values()))
    return float(material.get('font_size', 0)) <= ordinary_size * 1.2

def _decision_schema(node_count: int, recipe_ids: list[str], bgm_ids: list[str], *, capcut_sfx_ids: list[str] | None=None, capcut_vfx_ids: list[str] | None=None, semantic_anchor_ids: list[str] | None=None, visual_span_ids: list[str] | None=None, visual_sample_ids: list[str] | None=None, local_material_ids: list[str] | None=None, offer_bilingual_serif: bool=False, ordinary_native_style_ids: list[str] | None=None, ordinary_animation_style_ids: list[str] | None=None, expression_context_ids: list[str] | None=None, expression_resource_count: int=0, expression_sound_indices: list[int] | None=None, offer_voice_treatments: bool=False) -> dict[str, Any]:
    decision_properties: dict[str, Any] = {'node': {'type': 'integer', 'minimum': 0, 'maximum': max(0, node_count - 1)}, 'effect_caption_text': {'type': 'string'}, 'shot_intents': {'type': 'array', 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'semantic_anchor_id': {'type': 'string', 'enum': semantic_anchor_ids or ['']}, 'primary_task': {'type': 'string', 'enum': list(SHOT_TASKS)}, 'secondary_tasks': {'type': 'array', 'items': {'type': 'string', 'enum': list(SHOT_TASKS)}}, 'visible_evidence': {'type': 'string', 'minLength': 1}, 'treatment': {'type': 'string', 'enum': ['preserve', 'emphasize', 'restrain']}}, 'required': ['semantic_anchor_id', 'primary_task', 'secondary_tasks', 'visible_evidence', 'treatment']}}}
    decision_required = ['node', 'effect_caption_text', 'shot_intents']
    if offer_voice_treatments and semantic_anchor_ids:
        from scripts.jianying.voice_treatment import VOICE_FILTERS
        decision_properties['voice_treatments'] = {'type': 'array', 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'semantic_anchor_id': {'type': 'string', 'enum': semantic_anchor_ids}, 'preset': {'type': 'string', 'enum': list(VOICE_FILTERS)}}, 'required': ['semantic_anchor_id', 'preset']}}
        decision_required.append('voice_treatments')
    if expression_context_ids:
        intent = decision_properties['shot_intents']['items']
        intent['properties']['expression_contexts'] = {'type': 'array', 'items': {'type': 'string', 'enum': expression_context_ids}}
        intent['properties']['expression_evidence'] = {'type': 'string', 'minLength': 1}
        intent['required'].extend(['expression_contexts', 'expression_evidence'])
    if offer_bilingual_serif:
        decision_properties['bilingual_title_zh'] = {'anyOf': [{'type': 'null'}, {'type': 'string', 'minLength': 1, 'maxLength': 12}]}
        decision_properties['bilingual_title_en'] = {'anyOf': [{'type': 'null'}, {'type': 'string', 'minLength': 1, 'maxLength': 40}]}
        decision_required.extend(['bilingual_title_zh', 'bilingual_title_en'])
    if semantic_anchor_ids is not None:
        decision_properties['REDACTED_87'] = {'type': 'array', 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'REDACTED_84': {'type': 'string', 'enum': recipe_ids or ['']}, 'semantic_anchor_id': {'type': 'string', 'enum': semantic_anchor_ids}, 'effect_caption_text': {'anyOf': [{'type': 'string'}, {'type': 'null'}], 'description': 'REDACTED_148'}, 'effect_duration_us': {'type': ['integer', 'null'], 'minimum': 1, 'description': 'REDACTED_149'}, 'text_display_scope': {'anyOf': [{'type': 'null'}, {'type': 'string', 'enum': ['selected_shot', 'semantic_anchor', 'full_video']}], 'description': 'REDACTED_150'}, 'text_duration_us': {'anyOf': [{'type': 'null'}, {'type': 'integer', 'minimum': 1}], 'description': 'REDACTED_151'}, 'text_layout': {'anyOf': [{'type': 'null'}, {'type': 'string', 'enum': ['horizontal', 'vertical', 'arc_up', 'arc_down']}], 'description': 'REDACTED_152'}, 'sticker_placement': {'anyOf': [{'type': 'null'}, {'type': 'object', 'REDACTED_32': False, 'properties': {'center_x': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'center_y': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'scale': {'type': 'number', 'REDACTED_153': 0}, 'visible_width_fraction': {'type': ['number', 'null'], 'REDACTED_153': 0, 'maximum': 1, 'description': 'REDACTED_154'}, 'rotation': {'anyOf': [{'type': 'null'}, {'type': 'number', 'minimum': -360, 'maximum': 360}]}, 'flip_horizontal': {'anyOf': [{'type': 'null'}, {'type': 'boolean'}]}, 'source_start_us': {'type': ['integer', 'null'], 'minimum': 0, 'description': 'REDACTED_155'}, 'motion_points': {'type': ['array', 'null'], 'minItems': 2, 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'visual_sample_id': {'type': 'string', **({'enum': visual_sample_ids} if visual_sample_ids else {})}, 'center_x': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'center_y': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'scale': {'type': 'number', 'REDACTED_153': 0}, 'rotation': {'type': 'number', 'minimum': -360, 'maximum': 360}}, 'required': ['visual_sample_id', 'center_x', 'center_y', 'scale', 'rotation']}}, 'duration_us': {'type': 'integer', 'minimum': 1}}, 'required': ['center_x', 'center_y', 'scale', 'visible_width_fraction', 'rotation', 'flip_horizontal', 'source_start_us', 'motion_points', 'duration_us']}], 'description': 'REDACTED_156'}}, 'required': ['REDACTED_84', 'semantic_anchor_id', 'effect_caption_text', 'effect_duration_us', 'text_display_scope', 'text_duration_us', 'text_layout', 'sticker_placement']}}
        decision_required.append('REDACTED_87')
        if local_material_ids:
            import copy
            atomic = copy.deepcopy(decision_properties['REDACTED_87'])
            item = atomic['items']
            del item['properties']['REDACTED_84']
            item['properties']['material_id'] = {'type': 'string', 'enum': local_material_ids}
            item['required'].remove('REDACTED_84')
            item['required'].append('material_id')
            item['properties']['text_fades'] = {'anyOf': [{'type': 'null'}, {'type': 'object', 'REDACTED_32': False, 'properties': {key: {'type': 'integer', 'minimum': 0} for key in ('fade_in_us', 'fade_out_us')}, 'required': ['fade_in_us', 'fade_out_us']}]}
            item['required'].append('text_fades')
            item['properties']['effect_parameters'] = {'type': ['array', 'null'], 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'name': {'type': 'string'}, 'value': {'type': 'number', 'minimum': 0, 'maximum': 100}}, 'required': ['name', 'value']}, 'description': 'REDACTED_157'}
            item['required'].append('effect_parameters')
            item['properties']['sound_parameters'] = {'anyOf': [{'type': 'null'}, {'type': 'object', 'REDACTED_32': False, 'properties': {'volume': {'type': ['number', 'null'], 'minimum': 0}, 'source_offset_us': {'type': ['integer', 'null'], 'minimum': 0}, 'duration_us': {'type': ['integer', 'null'], 'minimum': 1}}, 'required': ['volume', 'source_offset_us', 'duration_us']}], 'description': 'REDACTED_158'}
            item['required'].append('sound_parameters')
            decision_properties['editing_material_bindings'] = atomic
            decision_required.append('editing_material_bindings')
    else:
        decision_properties['REDACTED_159'] = {'type': 'array', 'items': {'type': 'string', 'enum': recipe_ids or ['']}}
        decision_required.append('REDACTED_159')
    if capcut_sfx_ids is not None and capcut_vfx_ids is not None:
        if semantic_anchor_ids is not None:
            for field, asset_ids in (('capcut_sound_effect_bindings', capcut_sfx_ids), ('capcut_video_effect_bindings', capcut_vfx_ids)):
                decision_properties[field] = {'type': 'array', 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'asset_id': {'type': 'string', 'enum': asset_ids}, 'semantic_anchor_id': {'type': 'string', 'enum': semantic_anchor_ids}}, 'required': ['asset_id', 'semantic_anchor_id']}}
                decision_required.append(field)
        else:
            decision_properties.update({'capcut_sound_effect_ids': {'type': 'array', 'items': {'type': 'string', 'enum': capcut_sfx_ids}}, 'capcut_video_effect_ids': {'type': 'array', 'items': {'type': 'string', 'enum': capcut_vfx_ids}}})
            decision_required.extend(['capcut_sound_effect_ids', 'capcut_video_effect_ids'])
    if visual_span_ids:
        decision_properties['picture_fades'] = {'type': 'array', 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'visual_span_id': {'type': 'string', 'enum': visual_span_ids}, 'fade_in_us': {'type': 'integer', 'minimum': 0}, 'fade_out_us': {'type': 'integer', 'minimum': 0}}, 'required': ['visual_span_id', 'fade_in_us', 'fade_out_us']}, 'description': 'REDACTED_160'}
        decision_required.append('picture_fades')
        decision_properties['framing_curves'] = {'type': 'array', 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'visual_span_id': {'type': 'string', 'enum': visual_span_ids}, 'points': {'type': 'array', 'minItems': 2, 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'at': {'type': 'string', 'enum': ['span_start', 'span_end', *ACTION_LANDMARK_FIELDS]}, 'scale': {'type': 'number', 'minimum': 1, 'maximum': 3}, 'transform_x': {'type': 'number'}, 'transform_y': {'type': 'number'}}, 'required': ['at', 'scale', 'transform_x', 'transform_y']}}}, 'required': ['visual_span_id', 'points']}}
        decision_required.append('framing_curves')
        box_schema = {'type': 'object', 'REDACTED_32': False, 'properties': {key: {'type': 'number', 'minimum': 0, 'maximum': 1} for key in ('x', 'y', 'width', 'height')}, 'required': ['x', 'y', 'width', 'height']}
        decision_properties['picture_windows'] = {'type': 'array', 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'visual_span_id': {'type': 'string', 'enum': visual_span_ids}, 'panels': {'type': 'array', 'minItems': 2, 'maxItems': 4, 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'source_crop': dict(box_schema), 'canvas_box': dict(box_schema), 'freeze_source_time_us': {'type': ['integer', 'null'], 'minimum': 0}}, 'required': ['source_crop', 'canvas_box', 'freeze_source_time_us']}}}, 'required': ['visual_span_id', 'panels']}}
        decision_required.append('picture_windows')
        decision_properties['color_adjustment_curves'] = {'type': 'array', 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'visual_span_id': {'type': 'string', 'enum': visual_span_ids}, 'control': {'type': 'string', 'enum': list(NATIVE_COLOR_CURVE_CONTROLS)}, 'points': {'type': 'array', 'minItems': 2, 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'at': {'type': 'string', 'enum': ['span_start', 'span_end', *ACTION_LANDMARK_FIELDS]}, 'value': {'type': 'number', 'minimum': -100, 'maximum': 100}}, 'required': ['at', 'value']}}}, 'required': ['visual_span_id', 'control', 'points']}}
        decision_required.append('color_adjustment_curves')
        visual_reference = {'anyOf': [{'type': 'null'}, {'type': 'string', 'enum': visual_span_ids}]}
        intent_item = decision_properties['shot_intents']['items']
        intent_item['properties']['visual_span_id'] = visual_reference
        intent_item['required'].append('visual_span_id')
        for field in ('REDACTED_87', 'editing_material_bindings', 'capcut_sound_effect_bindings', 'capcut_video_effect_bindings'):
            if field not in decision_properties:
                continue
            item = decision_properties[field]['items']
            item['properties']['visual_span_id'] = visual_reference
            item['properties']['timing_basis'] = {'type': 'string', 'enum': ['semantic_anchor', 'visible_span_start', *ACTION_LANDMARK_FIELDS]}
            item['required'].extend(['visual_span_id', 'timing_basis'])
            if visual_sample_ids:
                item['properties']['timing_basis']['enum'].append('visual_sample')
                item['properties']['visual_sample_id'] = {'anyOf': [{'type': 'null'}, {'type': 'string', 'enum': visual_sample_ids}]}
                item['required'].append('visual_sample_id')
    if expression_resource_count:
        for field in ('editing_material_bindings', 'REDACTED_87'):
            if field in decision_properties:
                item = decision_properties[field]['items']
                item['properties']['expression_request_indices'] = {'type': 'array', 'items': {'type': 'integer', 'minimum': 0, 'maximum': expression_resource_count - 1}, 'description': 'REDACTED_161'}
                item['required'].append('expression_request_indices')
    if expression_sound_indices:
        for field in ('editing_material_bindings', 'REDACTED_87'):
            if field in decision_properties:
                item = decision_properties[field]['items']
                item['properties']['replaces_expression_sound_index'] = {'anyOf': [{'type': 'null'}, {'type': 'integer', 'enum': expression_sound_indices}], 'description': 'REDACTED_162'}
                item['required'].append('replaces_expression_sound_index')
    if not recipe_ids:
        field = 'REDACTED_87' if semantic_anchor_ids is not None else 'REDACTED_159'
        decision_properties[field]['maxItems'] = 0
    schema = {'type': 'object', 'REDACTED_32': False, 'properties': {'decisions': {'type': 'array', 'minItems': node_count, 'maxItems': node_count, 'items': {'type': 'object', 'REDACTED_32': False, 'properties': decision_properties, 'required': decision_required}}, 'bgm_id': {'type': 'string', 'enum': bgm_ids}, 'missing_material_requests': {'type': 'array', 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'node': {'type': 'integer', 'minimum': 0, 'maximum': node_count - 1}, 'kind': {'type': 'string', 'enum': ['sound_effect', 'video_effect', 'sticker', 'text_style']}, 'query': {'type': 'string', 'minLength': 1}, 'purpose_and_trigger': {'type': 'string', 'minLength': 1}}, 'required': ['node', 'kind', 'query', 'purpose_and_trigger']}}, 'ordinary_captions': {'type': 'object', 'REDACTED_32': False, 'properties': {'mode': {'type': 'string', 'enum': ['plain', 'styled']}, 'max_chars': {'type': 'integer', 'minimum': 8, 'maximum': 14}, 'native_style_id': {'type': 'string', 'enum': ordinary_native_style_ids or ['']}, 'phrase_bindings': {'type': 'array', 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'semantic_anchor_id': {'type': 'string', 'enum': semantic_anchor_ids or ['']}, 'native_style_id': {'type': 'string', 'enum': ordinary_native_style_ids or ['']}, 'center_x': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'center_y': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'scale': {'type': 'number', 'REDACTED_153': 0, 'maximum': 3}, 'emphasis_text': {'type': ['string', 'null'], 'minLength': 1, 'maxLength': 14}, 'emphasis_color': {'type': ['array', 'null'], 'items': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'minItems': 3, 'maxItems': 3}, 'emphasis_scale': {'type': ['number', 'null'], 'minimum': 1, 'maximum': 2}}, 'required': ['semantic_anchor_id', 'native_style_id', 'center_x', 'center_y', 'scale', 'emphasis_text', 'emphasis_color', 'emphasis_scale']}, 'description': 'REDACTED_163'}, 'animation_bindings': {'type': 'array', 'items': {'type': 'object', 'REDACTED_32': False, 'properties': {'semantic_anchor_id': {'type': 'string', 'enum': semantic_anchor_ids or ['']}, 'native_style_id': {'type': 'string', 'enum': ordinary_animation_style_ids or ['']}}, 'required': ['semantic_anchor_id', 'native_style_id']}, 'description': 'REDACTED_164'}}, 'required': ['mode', 'max_chars', 'native_style_id', 'animation_bindings', 'phrase_bindings']}}, 'required': ['decisions', 'bgm_id', 'ordinary_captions', 'missing_material_requests']}
    from scripts.semantic_visual_selection import compact_response_schema
    return compact_response_schema(schema)

def material_occurrence_key(material_id, binding, landing):
    key = (str(material_id), landing)
    if str(material_id).startswith(('REDACTED_46', 'REDACTED_165')):
        return (*key, str(binding.get('effect_caption_text') or ''), binding.get('text_layout'), json.dumps(binding.get('sticker_placement'), ensure_ascii=False, sort_keys=True))
    if str(material_id).startswith('REDACTED_166'):
        placement = binding.get('sticker_placement') or {}
        geometry = {field: placement[field] for field in ('center_x', 'center_y', 'scale', 'rotation', 'flip_horizontal', 'motion_points') if placement.get(field) is not None}
        return (*key, json.dumps(geometry, ensure_ascii=False, sort_keys=True))
    return key

def resolve_packaging_recovery(result, recovery, recipes, anchors_by_node, visible_by_node):
    decisions = retain_local_packaging_intents(result['decisions'], recovery, anchors_by_node, visible_by_node)
    decisions = retain_unmodified_packaging_materials(decisions, recovery, recipes, visible_by_node)
    result = {**copy.deepcopy(result), 'decisions': decisions}
    recovery = recovery or {}
    for field, flag in (('bgm_id', 'preserve_bgm'), ('ordinary_captions', 'preserve_ordinary_captions')):
        if recovery.get(flag):
            result[field] = copy.deepcopy(recovery['previous_choices'][field])
    scopes = recovery.get('component_changes_by_node', {})
    if scopes:
        kinds = {'sound_effect': 'sound', 'video_effect': 'effect', 'sticker': 'sticker', 'text_style': 'text'}
        result['missing_material_requests'] = [row for row in result.get('missing_material_requests', []) if str(row['node']) not in scopes or kinds[row['kind']] in scopes[str(row['node'])]]
    return result

def preserve_sound_arrangement_for_silent_same_take_requests(result, package_context):
    requests = result.get('missing_material_requests', [])
    source_audio = package_context.get('current_source_audio', [])
    if not isinstance(requests, list) or not requests or (not isinstance(source_audio, list)):
        return result

    def zero_level(row):
        if not isinstance(row, dict) or row.get('audio_policy') != 'mute':
            return False
        volume = row.get('volume')
        if isinstance(volume, bool) or not isinstance(volume, (int, float)) or float(volume) != 0.0:
            return False
        events = row.get('observation', {}).get('events', [])
        if not isinstance(events, list) or not events:
            return False
        return all((isinstance(event, dict) and isinstance(event.get('raw_peak'), (int, float)) and (not isinstance(event.get('raw_peak'), bool)) and (float(event['raw_peak']) <= 1e-09) and isinstance(event.get('raw_rms_dbfs'), (int, float)) and (not isinstance(event.get('raw_rms_dbfs'), bool)) and (float(event['raw_rms_dbfs']) <= -120.0) for event in events))
    silent_by_span = {str(row.get('visual_span_id')): zero_level(row) for row in source_audio if isinstance(row, dict) and str(row.get('visual_span_id', '')).strip()}
    same_take_terms = ('REDACTED_167', 'REDACTED_168', 'REDACTED_169', 'REDACTED_170', 'REDACTED_171', 'REDACTED_172')
    preserved = []
    for request in requests:
        if not isinstance(request, dict) or request.get('kind') != 'sound_effect':
            preserved.append(request)
            continue
        description = str(request.get('query', '')) + '\n' + str(request.get('purpose_and_trigger', ''))
        named_spans = [span_id for span_id in silent_by_span if span_id in description]
        if not any((term in description for term in same_take_terms)) or not named_spans or (not all((silent_by_span[span_id] for span_id in named_spans))):
            preserved.append(request)
    if len(preserved) == len(requests):
        return result
    resolved = copy.deepcopy(result)
    resolved['missing_material_requests'] = preserved
    return resolved

def _matches_comic_display_text(caption, spoken, visible_reaction=''):
    from scripts.commercial_copy import _canonical_consumer_text
    if re.fullmatch('REDACTED_173', caption):
        numeric = _canonical_consumer_text(spoken).replace('REDACTED_174', '+')
        return bool(re.search('REDACTED_175' + re.escape(caption) + 'REDACTED_176', numeric))
    reactions = {'WOW': 'REDACTED_177', 'OH': 'REDACTED_178', 'YUM': 'REDACTED_179', 'BIG': 'REDACTED_180', 'HOT': 'REDACTED_181'}
    cue = reactions.get(caption.rstrip('REDACTED_182').upper())
    return bool(cue and (re.search(cue, spoken) or re.search(cue, visible_reaction)))

def discard_invalid_unrequested_effect_captions(result, semantic_anchors_by_node, recipes, package_context, local_materials=None):
    if not isinstance(result, dict) or not isinstance(semantic_anchors_by_node, list):
        return result
    user_text = json.dumps(package_context.get('user_requirements', {}), ensure_ascii=False)
    text_prefixes = ('REDACTED_46', 'REDACTED_165')
    resolved = copy.deepcopy(result)
    changed = False
    for decision in resolved.get('decisions', []):
        node = decision.get('node')
        if isinstance(node, bool) or not isinstance(node, int) or (not 0 <= node < len(semantic_anchors_by_node)):
            continue
        anchor_text = {str(anchor.get('anchor_id')): str(anchor.get('text', '')) for anchor in semantic_anchors_by_node[node] if isinstance(anchor, dict) and str(anchor.get('anchor_id', '')).strip()}
        actual_reactions = {(intent.get('semantic_anchor_id'), intent.get('visual_span_id')): intent.get('visible_evidence', '') for intent in decision.get('shot_intents', []) if intent.get('primary_task') == 'amplify_reaction' and intent.get('visual_span_id')}
        for field in ('REDACTED_87', 'editing_material_bindings'):
            kept = []
            for binding in decision.get(field, []):
                caption = str(binding.get('effect_caption_text') or '').strip()
                current_text = anchor_text.get(str(binding.get('semantic_anchor_id')), '')
                if not caption or caption in current_text or caption in user_text:
                    kept.append(binding)
                    continue
                if field == 'REDACTED_87':
                    material_ids = [str(component.get('material_id', '')) for component in recipes.get(str(binding.get('REDACTED_84')), {}).get('materials', [])]
                else:
                    material_ids = [str(binding.get('material_id', ''))]
                if any(((local_materials or {}).get(key, {}).get('text_character_set') == 'latin_digits_symbols' for key in material_ids)) and _matches_comic_display_text(caption, current_text, actual_reactions.get((binding.get('semantic_anchor_id'), binding.get('visual_span_id')), '')):
                    kept.append(binding)
                    continue
                if material_ids and all((material_id.startswith(text_prefixes) for material_id in material_ids)):
                    changed = True
                    continue
                kept.append(binding)
            decision[field] = kept
    return resolved if changed else result

def selected_method_materials(catalog, examples, editing_runtime, recipes, executable_ids=()):
    ids = {str(row[key]) for row in examples for key in ('sample_id', 'reference_id') if row.get(key)}

    def source_path(value):
        path = Path(value)
        return str((ROOT / path if not path.is_absolute() else path).resolve()).casefold()
    sources = {source_path(value) for row in examples if (value := (row.get('source_video') or row.get('source_identity', {}).get('path')))}
    return [row for row in catalog.get('method_material_bindings', []) if row.get('runtime') == editing_runtime and (row.get('REDACTED_84') in recipes or (not row.get('REDACTED_84') and row.get('material_ids') and (set(row['material_ids']) <= set(executable_ids)))) and (str(row.get('sample_id')) in ids or str(row.get('reference_id')) in ids or (row.get('source_video') and source_path(row['source_video']) in sources))]

def model_waveform_observation(observation):
    result = {**{key: copy.deepcopy(observation[key]) for key in ('windows', 'rms_dbfs', 'peak', 'analyzed_duration_us', 'actual_listening', 'limitation') if key in observation}, 'model': observation.get('input_identity', {}).get('model', observation.get('model'))}
    for window in result.get('windows', []):
        window.pop('audio_embedding', None)
    return result

def model_executable_materials(catalog, material_ids):
    result = {str(row['material_id']): {key: value for key, value in row.items() if key in {'material_id', 'name', 'availability', 'duration_us', 'source_start_us', 'volume', 'measurement', 'waveform_observation', 'actual_listening', 'selection_basis', 'selection_guidance', 'apply_only_when', 'trigger', 'minimum_duration_us', 'native_license_label', 'commercial', 'usage_scope', 'resource_id', 'source_catalog', 'REDACTED_183', 'source_url', 'license', 'font_resource', 'text_style', 'text_background', 'template_text_property', 'adjustable_parameters', 'media_kind', 'media_duration_us', 'media_width', 'media_height', 'frame_count', 'attribution', 'collections', 'category', 'avoid_condition', 'media_role', 'source_asset_id', 'text_character_set'}} for section in ('sound_effects', 'native_effects', 'native_transitions', 'stickers', 'effect_caption_presets', 'native_styled_texts') for row in catalog.get(section, {}).values() if str(row.get('material_id', '')) in set(material_ids)}
    for material in result.values():
        material['visible_width_fraction_supported'] = bool(material.get('font_resource') or (material.get('availability') in {'executable_local_image', 'executable_local_animation'} and (not material.get('template_text_property'))))
        if material.get('material_id', '').startswith('REDACTED_184'):
            volume = material.get('volume', 1.0)
            if type(volume) in (int, float) and volume > 0:
                material['default_gain_db'] = 20 * math.log10(volume)
        if material.get('template_text_property'):
            for key in ('duration_us', 'media_duration_us', 'frame_count'):
                material.pop(key, None)
        observation = material.get('waveform_observation')
        if observation:
            material['waveform_observation'] = model_waveform_observation(observation)
    return result

def local_sticker_canvas_geometry(materials, canvas_pictures, previews=()):
    canvases = {tuple((row.get('canvas', {}).get(k, 0) for k in ('width', 'height'))) for row in (canvas_pictures or {}).values() if isinstance(row, dict)}
    canvases = {size for size in canvases if all(size)}
    if len(canvases) != 1:
        return {}
    width, height = next(iter(canvases))
    from scripts.jianying.plan_builder import local_sticker_ink_geometry
    result = {}
    for key, material in materials.items():
        if not key.startswith('REDACTED_166') or material.get('availability') not in {'executable_local_image', 'executable_local_animation'}:
            continue
        mw, mh = (material.get('media_width', 0), material.get('media_height', 0))
        if not mw or not mh:
            continue
        fit = min(width / mw, height / mh)
        geometry = local_sticker_ink_geometry({**material, 'visual_previews': [row for row in previews if row.get('material_id') == key]}, width, height)
        result[key] = {'canvas_px': [width, height], 'REDACTED_185': [round(mw * fit, 4), round(mh * fit, 4)], 'width_fraction_per_scale': mw * fit / width, 'height_fraction_per_scale': mh * fit / height, 'visible_width_fraction_per_scale': geometry['visible_width_px_at_scale_one'] / width, 'visible_height_fraction_per_scale': geometry['visible_height_px_at_scale_one'] / height, 'visible_bounds_px': geometry['visible_bounds_px'], 'visible_geometry_basis': geometry['basis']}
    return result

def _retained_packaging_after_catalog_additions(base_path, work_identity, prompt):
    inventory_identity = {'research_material_context_sha256', 'executable_material_context_sha256', 'executable_material_catalog_sha256', 'material_visual_previews'}
    inventory_fields = {'expression_material_index', 'REDACTED_43', 'executable_local_materials', 'material_visual_previews', 'REDACTED_186', 'native_styled_texts'}

    def payload(text):
        return read_packaging_decision_input(text)

    def contains(old, new):
        if isinstance(old, dict) and isinstance(new, dict):
            return all((key in new and contains(value, new[key]) for key, value in old.items() if key not in {'image_number', 'candidate_count'}))
        if isinstance(old, list) and isinstance(new, list):
            return all((any((contains(value, item) for item in new)) for value in old))
        return old == new
    current = payload(prompt)
    if current is None:
        return None
    semantic = {k: v for k, v in work_identity.items() if k not in inventory_identity}
    for path in sorted(Path(base_path).parent.glob(Path(base_path).stem + 'REDACTED_187'), key=lambda item: item.stat().st_mtime_ns, reverse=True):
        try:
            record = json.loads(path.read_text(encoding='utf-8'))
            previous_identity = record['work_identity']
            if {k: v for k, v in previous_identity.items() if k not in inventory_identity} != semantic:
                continue
            result = json.loads(record['response_text'])
            if record.get('exit_code') != 0 or result.get('missing_material_requests'):
                continue
            previous = payload(record['requests'][-1]['prompt'])
            if previous is None or set(previous) != set(current):
                continue
            if any((previous[k] != current[k] for k in current if k not in inventory_fields)):
                continue
            if not all((contains(previous[k], current[k]) for k in inventory_fields if k in current)):
                continue
            layouts = {row.get('material_id'): row.get('supported_text_layouts') for row in current.get('native_styled_texts', {}).values() if isinstance(row, dict) and row.get('supported_text_layouts')}
            if any((binding.get('text_layout') not in layouts[binding['material_id']] for decision in result.get('decisions', []) for binding in decision.get('editing_material_bindings', []) if binding.get('text_layout') is not None and binding.get('material_id') in layouts)):
                continue
            return (result, previous_identity)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return None

def _resource_decision_schema(schema):
    import copy
    light = copy.deepcopy(schema)
    resource_fields = {'material_id', 'REDACTED_84', 'bgm_id', 'native_style_id', 'REDACTED_159', 'animation_style_id'}

    def walk(node):
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            for name, child in node.get('properties', {}).items():
                if name in resource_fields:

                    def strip(value):
                        if 'REDACTED_28' in value:
                            target = light['REDACTED_27'][value['REDACTED_28'].split('/')[-1]]
                            value.clear()
                            value.update(copy.deepcopy(target))
                        if value.get('type') == 'string':
                            value.pop('enum', None)
                        if 'items' in value:
                            strip(value['items'])
                        for option in value.get('anyOf', []):
                            strip(option)
                    strip(child)
            for child in node.values():
                walk(child)
    walk(light)
    if 'REDACTED_27' in light:
        import json
        body = json.dumps({k: v for k, v in light.items() if k != 'REDACTED_27'})
        pending = set(light['REDACTED_27'])
        while pending:
            found = {k for k in pending if 'REDACTED_188' + k + 'REDACTED_189' in body}
            if not found:
                break
            pending -= found
            body += json.dumps([light['REDACTED_27'][k] for k in found])
        for k in pending:
            del light['REDACTED_27'][k]
    return light

def _decision_catalog_view(payload):
    result = dict(payload)
    materials = result.get('REDACTED_43', {})
    if not materials:
        return result
    local = set(result.pop('executable_local_materials', []))
    result['REDACTED_43'] = {key: {**{k: v for k, v in row.items() if k not in {'material_id', 'source_url', 'source_catalog', 'license', 'source_resource_id', 'resource_root', 'provenance', 'candidate_identity', 'md5', 'bundle_md5'}}, 'directly_selectable': key in local} for key, row in materials.items()}
    result['material_visual_previews'] = [{k: v for k, v in row.items() if k in {'material_id', 'image_number', 'kind', 'limitation'}} for row in payload.get('material_visual_previews', [])]
    result['native_styled_texts'] = {key: {k: v for k, v in row.items() if k in {'material_id', 'name', 'text_character_set', 'text_style', 'border', 'shadow', 'font_size', 'minimum_duration_us', 'clip_settings', 'intro_animation', 'text_animations', 'supported_text_layouts', 'apply_only_when'}} for key, row in payload.get('native_styled_texts', {}).items()}
    result['expression_material_index'] = {k: {key: value for key, value in group.items() if key in {'reference_bindings', 'REDACTED_82'}} for k, group in payload.get('expression_material_index', {}).items() if group.get('reference_bindings') or group.get('REDACTED_82')}
    return result

def _title_choices(searchable, needs, terms, selected, limit, windows=()):
    import re
    request = ' '.join([*needs, *(str(w.get('speech', '')) for w in windows)])
    latin = bool(re.search('REDACTED_190', request))
    reaction = any((r.get('frames', 0) >= 3 and r.get('samples', 0) > 0 and (r.get('reaction_margin', 0) > 0) for r in windows))
    ranked = []
    expressive = []
    for key, row in searchable.items():
        if row['kind'] != 'text' or row.get('production_selectable') is False:
            continue
        restricted = row.get('text_character_set') == 'latin_digits_symbols'
        if restricted and (not latin):
            continue
        animations = [*(row.get('text_animations') or []), row.get('intro_animation') or {}]
        motion = tuple((str(a.get('name') or '') for a in animations if a.get('name')))
        exact = any((name in request for name in motion))
        match = sum((term in str(row.get('name', '')) for term in terms))
        style = row.get('text_style') or {}
        native = bool(row.get('font_resource'))
        steady = native and (not restricted) and (not style.get('vertical')) and (not motion)
        intro = native and (not restricted) and (not style.get('vertical')) and bool(row.get('intro_animation'))
        if reaction and (not restricted) and (not style.get('vertical')) and motion:
            if set(row.get('expression_contexts') or ()) & {'comic_reversal', 'surprise', 'question'}:
                expressive.append((key in selected, match, key))
        if any(('REDACTED_191' in name for name in motion)) and (not (exact or match or key in selected)):
            continue
        priority = (exact, match, steady, key in selected, intro, not restricted, native, not style.get('vertical'))
        ranked.append((priority, key, motion, steady))
    result = []
    seen = set()
    ordered = sorted(ranked, key=lambda item: item[0], reverse=True)
    fixed = next((k for _, k, _, steady in ordered if steady), None)
    if fixed and limit > 1:
        result.append(fixed)
        seen.add(())
    if latin and len(result) < limit - 1:
        digit = next((k for _, k, _, _ in ordered if searchable[k].get('text_character_set') == 'latin_digits_symbols'), None)
        if digit:
            result.append(digit)
    if expressive and len(result) < limit - 1:
        cue = max(expressive, key=lambda r: r[:2])[2]
        if cue not in result:
            result.append(cue)

    def family(motion):
        return ('REDACTED_191',) if any(('REDACTED_191' in name for name in motion)) else motion
    seen.update((family(motion) for _, k, motion, _ in ordered if k in result))
    for _, key, motion, _ in ordered:
        if len(result) >= limit:
            break
        if searchable[key].get('text_character_set') == 'latin_digits_symbols' and (not any((name in request for name in motion))):
            continue
        if family(motion) not in seen and key not in result:
            result.append(key)
            seen.add(family(motion))
    for _, key, _, _ in ordered:
        if len(result) >= limit:
            break
        if key not in result:
            result.append(key)
    return result

def _title_review(windows, choices, searchable):
    steady, expressive = ([], [])
    for key in choices:
        row = searchable[key]
        if row.get('text_character_set') == 'latin_digits_symbols' or (row.get('text_style') or {}).get('vertical'):
            continue
        if not row.get('text_animations') and (not row.get('intro_animation')) and row.get('font_resource'):
            steady.append(key)
        elif (row.get('text_animations') or row.get('intro_animation')) and set(row.get('expression_contexts') or ()) & {'comic_reversal', 'surprise', 'question'}:
            expressive.append(key)
    if not steady or not expressive:
        return {}
    return dict(steady=steady[0], compare_motion=expressive[0], review_start_us=[w['start_us'] for w in windows if w.get('frames', 0) >= 3 and w.get('samples', 0) > 0 and (w.get('reaction_margin', 0) > 0) and ('start_us' in w)])

def decide_content_package_editing(creator_id: str | list[str] | tuple[str, ...], nodes: list[dict[str, Any]], visual_evidence: list[dict[str, Any]], *, reference_sample_id: str='', content_package_context: dict[str, Any] | None=None, semantic_anchors_by_node: list[list[dict[str, Any]]] | None=None, runner: Any | None=None, response_record_path: str | Path | None=None, work_identity: Any | None=None, editing_family: str | None=None, current_canvas_pictures: dict[str, Any] | None=None, images: list[str | Path] | None=None, timeout_seconds: int=600) -> dict[str, Any]:
    if not nodes:
        raise ValueError('REDACTED_192')
    if len(visual_evidence) != len(nodes):
        raise ValueError('REDACTED_193')
    visible_by_node = []
    cursor = 0
    for node, evidence in zip(nodes, visual_evidence, strict=True):
        node_start = int(evidence.get('timeline_start_us', cursor))
        node_end = int(evidence.get('timeline_end_us', node_start + int(node.get('voice', {}).get('duration_us', 0))))
        spans = {}
        for span in evidence.get('selected_visual_spans', []):
            span_id = str(span.get('visual_span_id') or '')
            if not span_id:
                continue
            item = {'visual_span_id': span_id}
            if span.get('action_highlight') is not None:
                item['action_highlight'] = copy.deepcopy(span['action_highlight'])
                item['action_landmarks'] = copy.deepcopy(span.get('action_landmarks', {}))
                if type(span.get('action_apex_timeline_us')) is int:
                    item['action_apex_timeline_us'] = span['action_apex_timeline_us']
            a, b = (span.get('timeline_start_us'), span.get('timeline_end_us'))
            if type(a) is int and type(b) is int:
                left, right = (max(a, node_start), min(b, node_end))
                if right <= left:
                    continue
                item.update({'timeline_start_us': left, 'timeline_end_us': right, 'node_offset_start_us': left - node_start, 'node_offset_end_us': right - node_start})
            spans[span_id] = item
        visible_by_node.append(spans)
        cursor = node_end
    all_visual_span_ids = list(dict.fromkeys((span_id for spans in visible_by_node for span_id in spans)))
    observed_samples = observed_sample_landings(current_canvas_pictures)
    sample_by_id = {row['visual_sample_id']: row for row in observed_samples}
    if semantic_anchors_by_node is not None:
        if len(semantic_anchors_by_node) != len(nodes):
            raise ValueError('REDACTED_194')
        if any((not rows for rows in semantic_anchors_by_node)):
            raise ValueError('REDACTED_195')
    creator_ids = [str(value) for value in creator_id] if isinstance(creator_id, (list, tuple)) else [str(creator_id)]
    family_context = None
    if editing_family is not None:
        if editing_family not in {VOICE_METHOD_POOL, ATMOSPHERE_BGM, GOAL_DIRECTED}:
            raise ValueError(f'REDACTED_196{editing_family}')
        family_context = production_editing_context('music_led' if editing_family == ATMOSPHERE_BGM else 'voice_led')
        creator_ids = family_context['creator_ids']
        if editing_family == ATMOSPHERE_BGM and any((node.get('voice', {}).get('mode') != 'silent' or node.get('text') for node in nodes)):
            raise ValueError('REDACTED_197')
    no_narration = all((node.get('voice', {}).get('mode') == 'silent' and (not node.get('text')) for node in nodes))
    model_creator_id = creator_ids[0] if len(creator_ids) == 1 else 'four_creator_ensemble'
    if family_context is not None:
        model_creator_id = editing_family
    execution_catalog = json.loads(CATALOG.read_text(encoding='utf-8-sig'))
    catalog = selectable_material_catalog(execution_catalog)
    recipes = catalog.get('REDACTED_198', {})
    package_context = copy.deepcopy(content_package_context or {})
    native_timing = None
    original_semantic_anchor_ids = [str(a['anchor_id']) for rows in semantic_anchors_by_node or [] for a in rows]
    if semantic_anchors_by_node is not None and (not no_narration) and (not package_context.get('REDACTED_199')):
        from scripts.aheng_expression_timing import author_native_timing_plan, timing_anchors
        native_timing = author_native_timing_plan(nodes, visual_evidence, semantic_anchors_by_node, images=images or (), requirements=str(package_context.get('current_editing_instruction') or ''), response_record_path=response_record_path, picture_clock=observed_samples)
        if native_timing is not None:
            semantic_anchors_by_node, timing_by_kind = timing_anchors(native_timing, nodes, semantic_anchors_by_node)
            package_context['native_expression_timing'] = native_timing
            if isinstance(work_identity, dict):
                work_identity['native_expression_timing_sha256'] = native_timing['answer_sha256']
    if package_context.get('editing_reference_context') is not None:
        family_context = copy.deepcopy(package_context['editing_reference_context'])
        creator_ids = list(family_context.get('creator_ids', []))
    runtime_reference_sample_id = reference_sample_id if family_context and family_context.get('registered_reference') else ''
    try:
        from scripts.aheng_bgm_database import model_bgm_catalog, creator_rhythm_plan
    except ImportError:
        from aheng_bgm_database import model_bgm_catalog, creator_rhythm_plan
    selected_music = str(package_context.get('bgm_id') or '').strip()
    recovery_music = package_context.get('REDACTED_199') or {}
    fixed_music = str(recovery_music.get('previous_choices', {}).get('bgm_id') or '') if recovery_music.get('preserve_bgm') else selected_music if no_narration else ''
    executable_bgm_catalog = model_bgm_catalog(reference_sample_id=runtime_reference_sample_id, creator_ids=creator_ids, excluded_ids=package_context.get('excluded_bgm_ids', []), editing_family=editing_family, selection_key=str(package_context.get('bgm_selection_key') or response_record_path or ''), selected_id=fixed_music)
    if no_narration and selected_music:
        if selected_music not in executable_bgm_catalog:
            raise ValueError('REDACTED_200' + selected_music)
        executable_bgm_catalog = {selected_music: executable_bgm_catalog[selected_music]}
    if no_narration and package_context.get('music_clock') and (not selected_music):
        executable_bgm_catalog = {'': {'name': 'REDACTED_201'}}
    editing_runtime = str(package_context.get('editing_runtime') or 'jianying_local')
    if editing_runtime not in {'jianying_local', 'capcut_stdraft'}:
        raise ValueError(f'REDACTED_202{editing_runtime}')
    recipes = {key: row for key, row in recipes.items() if not row.get('runtime') or row['runtime'] == editing_runtime}
    ordinary_styles = native_ordinary_caption_styles() if editing_runtime == 'jianying_local' and (not no_narration) else {}
    occupied_texts = {str(row['material_id']) for row in catalog.get('native_styled_texts', {}).values() if shares_all_ordinary_caption_centers(row, ordinary_styles) or resembles_ordinary_caption(row, ordinary_styles)}
    recipes = {key: row for key, row in recipes.items() if not any((str(part['material_id']) in occupied_texts for part in row.get('materials', [])))}
    referenced_material_ids = {str(component['material_id']) for recipe in recipes.values() for component in recipe.get('materials', [])}
    local_materials = {str(row['material_id']): row for section in ('sound_effects', 'native_effects', 'native_transitions', 'stickers', 'effect_caption_presets', 'native_styled_texts') for row in catalog.get(section, {}).values() if str(row['material_id']) not in occupied_texts} if editing_runtime == 'jianying_local' else {}
    needs = list(dict.fromkeys([*((package_context.get('expression_decision') or {}).get('material_queries') or []), *(package_context.get('expression_resource_requests') or [])]))
    previous = (package_context.get('REDACTED_199') or {}).get('previous_choices', {})
    picture_needs = [' '.join((str(span.get(field) or '') for field in ('semantic_unit', 'visible_evidence'))).strip() for node in visual_evidence if isinstance(node, dict) for span in node.get('selected_visual_spans', []) if span.get('visible_evidence')]
    title_review = {}
    large_local_pool = len(local_materials) > 500 and (not no_narration)
    if large_local_pool and (not needs):
        needs = [str(row.get('text') or '').strip() for row in nodes if row.get('text')]
    if needs or (no_narration and picture_needs and local_materials):
        from scripts.aheng_show_packaging import shortlist_materials
        kinds = {'sound_effects': 'sound', 'native_effects': 'effect', 'native_transitions': 'effect', 'stickers': 'sticker', 'effect_caption_presets': 'text', 'native_styled_texts': 'text'}
        searchable = {str(row['material_id']): {**row, 'kind': kinds[section]} for section in kinds for row in catalog.get(section, {}).values() if str(row['material_id']) in local_materials}
        retained = set()
        for decision in previous.get('decisions', []):
            retained.update((row['material_id'] for row in decision.get('editing_material_bindings', [])))
            for recipe_id in decision.get('REDACTED_159', []):
                retained.update((row['material_id'] for row in recipes.get(recipe_id, {}).get('materials', [])))
            for binding in decision.get('REDACTED_87', []):
                retained.update((row['material_id'] for row in recipes.get(binding['REDACTED_84'], {}).get('materials', [])))
        sources = registered_research_sources(catalog, family_context)
        previous_ids = set(retained)
        exact_ids = {key for group in catalog.get('expression_material_index', {}).values() for binding in group.get('reference_bindings', []) if binding.get('source_id') in sources for key in binding.get('material_ids', [])}
        from scripts.jianying.plan_builder import expressive_effect_resource
        for group in catalog.get('expression_material_index', {}).values():
            if package_context.get('packaging_landing_targets') or native_timing is not None or package_context.get('expression_timing_policy'):
                for entry in group.get('materials_by_kind', {}).get('video_effect', []):
                    key = entry['material_id']
                    material = local_materials.get(key)
                    if material and material.get('availability') == 'executable_native_effect' and expressive_effect_resource(material):
                        retained.add(key)
            for binding in group.get('reference_bindings', []):
                if binding.get('source_id') in sources:
                    retained.update(binding.get('material_ids', []))
        retained.update((str(row['material_id']) for key, row in catalog.get('native_styled_texts', {}).items() if key in ordinary_styles))
        retained.update((str(row['material_id']) for row in catalog.get('native_styled_texts', {}).values() if row.get('resource_root') and (not row.get('font_resource')) and row.get('selectable_by_exact_id') and (row.get('production_selectable') is not False)))
        retained.update((str(row['material_id']) for row in catalog.get('native_styled_texts', {}).values() if row.get('text_character_set') and '__' not in str(row.get('style_id', '')) and row.get('selectable_by_exact_id')))
        retained.update((key for key, row in searchable.items() if row['kind'] == 'sound'))
        if not large_local_pool:
            selected = shortlist_materials(searchable, [*needs, *picture_needs], retained & set(searchable), reaction_needs=needs)
        else:
            selected = shortlist_materials(searchable, [*needs, *picture_needs], (previous_ids | exact_ids) & set(searchable), reaction_needs=needs)
            terms = set()
            for phrase in [*needs, *picture_needs]:
                terms.update((phrase[j:j + 2] for j in range(len(phrase) - 1)))

            def relevant(key):
                row = searchable[key]
                evidence = ' '.join((str(row.get(field) or '') for field in ('name', 'usage_conditions', 'use_when', 'expression_contexts', 'selection_basis')))
                return (key in selected, sum((t in evidence for t in terms)), key in retained)
            batch = set(previous_ids) | exact_ids
            for kind, limit in [('effect', 6), ('sticker', 4), ('text', 6), ('sound', 14)]:
                if kind == 'text':
                    windows = (package_context.get('expression_evidence') or {}).get('windows', ())
                    choices = _title_choices(searchable, needs, terms, selected, limit, windows)
                    batch.update(choices)
                    if windows:
                        title_review = _title_review(windows, choices, searchable)
                    continue
                group = [key for key, row in searchable.items() if row['kind'] == kind and row.get('production_selectable') is not False]
                seen = set()
                for key in sorted(group, key=relevant, reverse=True):
                    row = searchable[key]
                    rid = row.get('reuse_key') or row.get('source_resource_id') or key
                    if str(rid) in seen:
                        continue
                    seen.add(str(rid))
                    batch.add(key)
                    if len(seen) >= limit:
                        break
            selected = batch
        if selected:
            local_materials = {key: row for key, row in local_materials.items() if key in selected}
            recipes = {key: row for key, row in recipes.items() if all((part['material_id'] in local_materials for part in row.get('materials', [])))}
            referenced_material_ids = {part['material_id'] for row in recipes.values() for part in row.get('materials', [])}
    ordinary_preview_ids = {str(row['material_id']) for key, row in catalog.get('native_styled_texts', {}).items() if key in ordinary_styles}
    material_previews = material_visual_previews(catalog, referenced_material_ids | set(local_materials) | ordinary_preview_ids, resource_only=True) if editing_runtime == 'jianying_local' else []
    model_images = list(images or [])
    for preview in material_previews:
        if preview['image_path'] not in [str(p) for p in model_images]:
            model_images.append(preview['image_path'])
        preview['image_number'] = [str(p) for p in model_images].index(preview['image_path']) + 1
    recipe_materials = model_executable_materials(catalog, referenced_material_ids | set(local_materials))
    capcut_sfx = catalog.get('capcut_sound_effects', {}) if editing_runtime == 'capcut_stdraft' else {}
    capcut_vfx = catalog.get('capcut_video_effects', {}) if editing_runtime == 'capcut_stdraft' else {}
    executable_ids = set(local_materials) | referenced_material_ids | ordinary_preview_ids | {str(row['material_id']) for row in capcut_sfx.values()} | {str(row['material_id']) for row in capcut_vfx.values()}
    reference_sources = registered_research_sources(catalog, family_context)
    observed_combinations = research_material_context(catalog, executable_ids, model_images, reference_source_ids=reference_sources)
    expression_index = expression_material_context(catalog, executable_ids, set(recipes), reference_source_ids=reference_sources)
    if isinstance(work_identity, dict):
        work_identity.update({'research_material_context_sha256': hashlib.sha256(json.dumps({'observations': observed_combinations, 'expression_contexts': catalog.get('expression_contexts', {}), 'expression_material_index': expression_index}, sort_keys=True, ensure_ascii=False).encode()).hexdigest(), 'executable_material_context_sha256': hashlib.sha256(json.dumps({'local_materials': {key: recipe_materials[key] for key in local_materials}, 'REDACTED_203': recipes, 'capcut_sound_effects': capcut_sfx, 'capcut_video_effects': capcut_vfx}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()})
    if family_context is not None:
        examples = family_context.get('complete_observed_timelines', [])
        binding_method = family_context.get('reference_binding_method', 'current_work_without_online_reference')
        if binding_method == 'complete_evidence_pool_pending_goal_selection':
            raise ValueError('REDACTED_204')
    else:
        examples = []
        binding_method = 'current_work_without_online_reference'
    examples = copy.deepcopy(examples)
    model_images = attach_reference_frame_events(examples, model_images, goal=(family_context or {}).get('creative_goal'))
    bound_methods = selected_method_materials(catalog, examples, editing_runtime, recipes, executable_ids)
    reference_pictures = []
    for binding in bound_methods:
        for frame in binding.get('reviewed_frames', []):
            path = Path(frame['path'])
            if not path.is_absolute():
                path = ROOT / path
            if not path.is_file():
                continue
            image_path = str(path.resolve())
            if image_path not in [str(p) for p in model_images]:
                model_images.append(image_path)
            reference_pictures.append({'method_event_id': binding['method_event_id'], 'sample_id': binding['sample_id'], **({'REDACTED_84': binding['REDACTED_84']} if binding.get('REDACTED_84') else {}), 'material_ids': binding['material_ids'], 'time_seconds': frame['time_seconds'], 'image_path': image_path, 'image_number': [str(p) for p in model_images].index(image_path) + 1})
    for example in examples:
        motion = learned_reference_motion(example['sample_id'], example.get('source_video'))
        if motion:
            example.setdefault('tracks', {})['measured_reference_motion'] = motion
        else:
            example.get('tracks', {}).pop('measured_reference_motion', None)
    reference_evidence = [example.get('source_reference_evidence', example) for example in examples]
    reference_evidence.append(package_context.get('reference_edit_events', {}))
    for evidence in reference_evidence:
        frame_evidence = evidence.get('reference_frame_sheets', {})
        for sheet in frame_evidence.get('sheets', []):
            path = Path(sheet['path'])
            if not path.is_file():
                raise FileNotFoundError(f'REDACTED_205{path}')
            image_path = str(path.resolve())
            if image_path not in [str(p) for p in model_images]:
                model_images.append(image_path)
            sheet['image_number'] = [str(p) for p in model_images].index(image_path) + 1
    if isinstance(work_identity, dict):
        work_identity['executable_material_catalog_sha256'] = hashlib.sha256(json.dumps({'materials': recipe_materials, 'previews': material_previews}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        work_identity['complete_reference_context_sha256'] = hashlib.sha256(json.dumps(examples, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    selected_sample_ids = {str(example['sample_id']) for example in examples}
    reference_audio_candidates = [{**{key: row[key] for key in ('sample_id', 'event_id', 'time_seconds', 'audio_event_class', 'semantic_identity_status', 'audio_embedding_type', 'audio_target_clip', 'machine_candidates', 'zero_shot_identity_candidates', 'audio_material_candidates', 'retrieval_model', 'retrieval_status') if key in row}, 'availability': 'reference_observation_only', 'automatic_rendering': False} for row in (_jsonl(BUILT / 'REDACTED_122') if selected_sample_ids else ()) if str(row['sample_id']) in selected_sample_ids and (row.get('machine_candidates') or row.get('zero_shot_identity_candidates') or row.get('audio_material_candidates'))]
    model_id = f'aheng_editing_{model_creator_id}_v1'
    if family_context is not None:
        model_id = family_context['editing_model_id']
    model_package_context = model_package_reference_context(package_context, examples)
    if title_review:
        model_package_context['title_review'] = title_review
    if native_timing is not None:
        model_package_context['native_expression_timing'] = native_timing
    prompt = ('REDACTED_206' if not examples else 'REDACTED_207') + ('REDACTED_208' if no_narration else 'REDACTED_209') + ('REDACTED_210' if package_context.get('reference_edit_events') else 'REDACTED_211') + (('REDACTED_212' if native_timing is not None else 'REDACTED_213') + 'REDACTED_214' if package_context.get('packaging_landing_targets') else '') + 'REDACTED_215' + 'REDACTED_216' + 'REDACTED_217' + 'REDACTED_218' + 'REDACTED_219' + 'REDACTED_220' + 'REDACTED_221' + 'REDACTED_222' + 'REDACTED_223' + 'REDACTED_224' + 'REDACTED_225' + 'REDACTED_226' + 'REDACTED_227' + 'REDACTED_228' + 'REDACTED_229' + 'REDACTED_230' + 'REDACTED_231' + 'REDACTED_232' + 'REDACTED_233' + (SPOKEN_PHRASE_TASK if not no_narration else '') + 'REDACTED_234' + ('REDACTED_235' if creator_ids == ['xiuming'] else '') + ('REDACTED_236' if no_narration or creator_ids == ['xiuming'] else '') + ('REDACTED_237' if images else '') + 'REDACTED_238' + ('REDACTED_239' if editing_runtime == 'jianying_local' and (not no_narration) else '') + 'REDACTED_240' + 'REDACTED_241' + 'REDACTED_242' + packaging_decision_input(share_identical_packaging_values(_decision_catalog_view({'expression_timing_policy': package_context.get('expression_timing_policy', ''), 'editing_model_id': model_id, 'presentation_contract': copy.deepcopy(PACKAGING_PRESENTATION_CONTRACT), 'editing_family': editing_family, 'reference_sample_id': runtime_reference_sample_id, 'editing_reference_sample_id': str(examples[0]['sample_id']) if len(examples) == 1 else '', 'reference_binding_method': binding_method, 'creator_ids': creator_ids, 'editing_runtime': editing_runtime, 'ordinary_caption_native_styles': native_ordinary_caption_styles() if editing_runtime == 'jianying_local' else {}, 'shot_task_definitions': SHOT_TASKS, 'expression_context_definitions': catalog.get('expression_contexts', {}), 'expression_material_index': expression_index, 'reference_audio_candidates': reference_audio_candidates, 'current_content_package': model_package_context, **({'current_canvas_pictures': current_canvas_pictures} if current_canvas_pictures is not None else {}), 'current_nodes': [{'node': index, 'text': node.get('text', ''), 'voice_duration_us': node.get('voice', {}).get('duration_us', 0), 'semantic_anchors': semantic_anchors_by_node[index] if semantic_anchors_by_node is not None else [], 'visual_evidence': visual_evidence[index], 'visible_span_bindings': [{**span, **({'full_visible_duration_us': span['node_offset_end_us'] - span['node_offset_start_us']} if 'node_offset_start_us' in span and 'node_offset_end_us' in span else {})} for span in visible_by_node[index].values()]} for index, node in enumerate(nodes)], 'learned_complete_timeline_examples': model_reference_examples(examples), 'REDACTED_186': recipes, 'REDACTED_43': recipe_materials, 'local_sticker_canvas_geometry': local_sticker_canvas_geometry(recipe_materials, current_canvas_pictures, material_previews), 'executable_local_materials': list(local_materials), 'bound_method_material_alternatives': bound_methods, 'reference_event_pictures': reference_pictures, 'native_styled_texts': {key: {**row, 'supported_text_layouts': ['horizontal', 'vertical', 'arc_up', 'arc_down'] if row.get('font_resource') and (not row.get('intro_animation')) and (not row.get('text_animations')) else ['horizontal', 'vertical'] if row.get('font_resource') else ['vertical' if row.get('text_style', {}).get('vertical') else 'horizontal']} for key, row in catalog.get('native_styled_texts', {}).items() if str(row['material_id']) in executable_ids} if editing_runtime == 'jianying_local' else {}, 'material_visual_previews': material_previews, 'observed_visual_samples': observed_samples, 'executable_background_music': executable_bgm_catalog, 'capcut_sound_effects': capcut_sfx, 'capcut_video_effects': capcut_vfx, 'observed_sound_visual_combinations': observed_combinations})))
    if runner is None:
        try:
            from scripts.aheng_copy_authoring import CodexRunner
        except ImportError:
            from aheng_copy_authoring import CodexRunner
        runner = CodexRunner(timeout_seconds=timeout_seconds)
    from scripts.aheng_trained_editing import production_editing_runner
    runner = production_editing_runner(runner)
    ordinary_native_styles = native_ordinary_caption_styles() if editing_runtime == 'jianying_local' else {}
    schema = _decision_schema(len(nodes), [key for key, row in recipes.items() if row.get('selection_contract') != 'independent_component_bindings'], list(executable_bgm_catalog), visual_span_ids=all_visual_span_ids, visual_sample_ids=list(sample_by_id), local_material_ids=list(local_materials), expression_context_ids=list(catalog.get('expression_contexts', {})), expression_resource_count=len(package_context.get('expression_resource_requests', [])), offer_voice_treatments=editing_runtime == 'jianying_local' and (not no_narration), expression_sound_indices=[index for index, event in enumerate((package_context.get('expression_decision') or {}).get('events', [])) if event.get('sound_selection') and event.get('sound_id') != 'none'] if editing_runtime == 'jianying_local' else None, ordinary_native_style_ids=[key for key, style in ordinary_native_styles.items() if not style.get('animation_references')] if not no_narration else [], ordinary_animation_style_ids=[key for key, style in ordinary_native_styles.items() if style.get('animation_references')] if not no_narration else [], **{'capcut_sfx_ids': list(capcut_sfx), 'capcut_vfx_ids': list(capcut_vfx)} if editing_runtime == 'capcut_stdraft' else {}, **{'semantic_anchor_ids': original_semantic_anchor_ids if native_timing is not None else [str(anchor['anchor_id']) for rows in semantic_anchors_by_node for anchor in rows]} if semantic_anchors_by_node is not None else {}, offer_bilingual_serif=no_narration)
    if native_timing is not None:
        from scripts.aheng_expression_timing import constrain_native_bindings
        schema = constrain_native_bindings(schema, timing_by_kind, original_semantic_anchor_ids)
        prompt = 'REDACTED_243' + prompt
    take_points = {}
    if editing_runtime == 'jianying_local' and package_context.get('take_audio_root') and (not package_context.get('REDACTED_199')):
        from scripts.aheng_edit_intent import same_take_points
        take_points = same_take_points(package_context.get('current_source_audio', []), observed_samples)
    if take_points:
        schema['properties']['same_take_sounds'] = {'type': 'array', 'items': {'type': 'object', 'REDACTED_32': False, 'required': ['visual_sample_id', 'volume'], 'properties': {'visual_sample_id': {'type': 'string', 'enum': list(take_points)}, 'volume': {'type': 'number', 'REDACTED_153': 0, 'maximum': 1}}}}
        schema['required'].append('same_take_sounds')
        prompt = 'REDACTED_244' + ','.join(take_points) + '\n' + prompt
        if work_identity is not None:
            work_identity['same_take_samples_v1'] = list(take_points)
    if (work_identity or {}).get('locked_excerpt'):
        excerpt_scope = 'REDACTED_245'
        work_identity['locked_excerpt_presentation'] = excerpt_scope
        prompt = excerpt_scope + '\n' + prompt + '\n' + excerpt_scope
    if no_narration and editing_runtime == 'jianying_local':
        picture_contract = 'REDACTED_246'
        prompt = picture_contract + '\n' + prompt
        if isinstance(work_identity, dict):
            work_identity['picture_packaging_scope'] = picture_contract
    validation_schema = schema
    schema = _resource_decision_schema(validation_schema)
    if response_record_path is None:
        result = runner(prompt, schema, **{'images': model_images} if model_images else {})
    else:
        if work_identity is None:
            raise ValueError('REDACTED_247')
        work_identity['material_visual_previews'] = [{key: copy.deepcopy(value) for key, value in preview.items() if key not in {'image_number', 'limitation'}} for preview in material_previews]
        work_identity['native_text_layout_capabilities'] = {str(row['material_id']): {'editable_font': bool(row.get('font_resource')), 'static': not bool(row.get('intro_animation') or row.get('text_animations'))} for row in catalog.get('native_styled_texts', {}).values() if str(row['material_id']) in executable_ids}
        work_identity['presentation_contract'] = copy.deepcopy(PACKAGING_PRESENTATION_CONTRACT)
        retained = _retained_packaging_after_catalog_additions(response_record_path, work_identity, prompt)
        if retained is not None:
            result, historical_identity = retained
            work_identity.clear()
            work_identity.update(copy.deepcopy(historical_identity))
        else:
            result = runner(prompt, schema, response_record_path=response_record_path, work_identity=work_identity, **{'images': model_images} if model_images else {})
    if not (response_record_path is not None and retained is not None):
        from jsonschema import Draft202012Validator
        Draft202012Validator(validation_schema).validate(result)
    decisions = result.get('decisions')
    if not isinstance(decisions, list) or [row.get('node') for row in decisions] != list(range(len(nodes))):
        raise ValueError('REDACTED_248')
    package_context['REDACTED_199'] = resolve_material_only_review_scope(package_context.get('REDACTED_199'))
    package_context['REDACTED_199'] = resolve_preserved_temporal_picture_bindings(package_context.get('REDACTED_199'), current_canvas_pictures, execution_catalog)
    result = resolve_packaging_recovery(result, package_context.get('REDACTED_199'), recipes, semantic_anchors_by_node, visible_by_node)
    result = preserve_sound_arrangement_for_silent_same_take_requests(result, package_context)
    if not no_narration:
        result = discard_invalid_unrequested_effect_captions(result, semantic_anchors_by_node, recipes, package_context, local_materials)
    decisions = result['decisions']
    if result.get('missing_material_requests'):
        from scripts.aheng_native_materials import find_missing_materials
        try:
            native_candidates = find_missing_materials(result['missing_material_requests'], decisions=result.get('decisions', []), expression_index=expression_index) if editing_runtime == 'jianying_local' else []
            discovery_error = None
        except (OSError, ValueError) as exc:
            native_candidates, discovery_error = ([], str(exc))
        raise ValueError('REDACTED_249' + json.dumps({'requests': result['missing_material_requests'], 'native_candidates': native_candidates, 'discovery_error': discovery_error, 'acquisition_entry': 'REDACTED_251' if editing_runtime == 'jianying_local' else None, 'REDACTED_250': 'acquire_actual_assets_then_refresh_existing_material_catalog', 'saved_decision_preserved': response_record_path is not None}, ensure_ascii=False))
    requests = package_context.get('expression_resource_requests', [])
    if requests:
        covered = {index for decision in decisions for field in ('editing_material_bindings', 'REDACTED_87') for binding in decision.get(field, []) for index in binding.get('expression_request_indices', []) if type(index) is int and 0 <= index < len(requests)}
        unresolved = [value for index, value in enumerate(requests) if index not in covered]
        if unresolved:
            raise ValueError('REDACTED_252' + json.dumps(unresolved, ensure_ascii=False))

    def landing_key(binding):
        if binding.get('timing_basis') in ACTION_LANDMARK_FIELDS:
            window = visible_by_node[node_index].get(binding.get('visual_span_id'), {})
            at = window.get('action_landmarks', {}).get(binding['timing_basis'], {}).get('timeline_us')
            if at is None and binding['timing_basis'] == 'action_apex':
                at = window.get('action_apex_timeline_us')
            return ('action', binding.get('visual_span_id'), at)
        if binding.get('timing_basis') == 'visual_sample':
            point = sample_by_id.get(binding.get('visual_sample_id'), {})
            return ('sample', binding.get('visual_span_id'), point.get('timeline_us'))
        if binding.get('timing_basis', 'semantic_anchor') == 'visible_span_start':
            return ('visual', binding.get('visual_span_id'))
        return ('semantic', str(binding['semantic_anchor_id']))

    def validate_visual_binding(binding, node_index):
        span_id = binding.get('visual_span_id')
        if span_id is not None and span_id not in visible_by_node[node_index]:
            raise ValueError(f'REDACTED_253{node_index}REDACTED_254{span_id}')
        basis = binding.get('timing_basis', 'semantic_anchor')
        text_scope = binding.get('text_display_scope')
        if text_scope not in (None, 'selected_shot', 'semantic_anchor', 'full_video'):
            raise ValueError('REDACTED_255')
        if text_scope == 'full_video' and (node_index != 0 or basis != 'semantic_anchor' or (not str(binding.get('material_id', '')).startswith('REDACTED_46'))):
            raise ValueError('REDACTED_256')
        if text_scope is not None and (not str(binding.get('effect_caption_text') or '').strip()):
            raise ValueError('REDACTED_257')
        if text_scope == 'semantic_anchor' and basis != 'semantic_anchor':
            raise ValueError('REDACTED_258')
        text_duration = binding.get('text_duration_us')
        if text_duration is not None:
            if text_scope not in ('semantic_anchor', 'selected_shot') or type(text_duration) is not int or text_duration <= 0:
                raise ValueError('REDACTED_259')
            if text_scope == 'semantic_anchor':
                anchor = next((row for row in semantic_anchors_by_node[node_index] if str(row['anchor_id']) == str(binding['semantic_anchor_id'])))
                if int(anchor['node_offset_start_us']) + text_duration > int(nodes[node_index]['voice']['duration_us']):
                    raise ValueError('REDACTED_260')
        if text_scope == 'selected_shot' and span_id is None:
            raise ValueError('REDACTED_261')
        if basis not in {'semantic_anchor', 'visible_span_start', 'visual_sample', *ACTION_LANDMARK_FIELDS}:
            raise ValueError(f'REDACTED_253{node_index}REDACTED_262')
        if basis == 'visible_span_start' and (span_id is None or 'node_offset_start_us' not in visible_by_node[node_index][span_id]):
            raise ValueError(f'REDACTED_253{node_index}REDACTED_263')
        if basis == 'visual_sample':
            point = sample_by_id.get(binding.get('visual_sample_id'))
            window = visible_by_node[node_index].get(span_id, {})
            if point is None or point['visual_span_id'] != span_id or (not window.get('timeline_start_us', 0) <= point['timeline_us'] < window.get('timeline_end_us', 0)):
                raise ValueError(f'REDACTED_253{node_index}REDACTED_264')
        elif basis in ACTION_LANDMARK_FIELDS:
            window = visible_by_node[node_index].get(span_id, {})
            peak = window.get('action_landmarks', {}).get(basis, {}).get('timeline_us')
            if peak is None and basis == 'action_apex':
                peak = window.get('action_apex_timeline_us')
            if type(peak) is not int or not window['timeline_start_us'] <= peak < window['timeline_end_us']:
                raise ValueError('REDACTED_265' + basis)
            if binding.get('visual_sample_id') is not None:
                raise ValueError('REDACTED_266')
        elif binding.get('visual_sample_id') is not None:
            raise ValueError('REDACTED_267')
        motion = (binding.get('sticker_placement') or {}).get('motion_points')
        if motion:
            materials = [binding['material_id']] if 'material_id' in binding else [part['material_id'] for part in recipes.get(binding.get('REDACTED_84'), {}).get('materials', []) if 'component_material_ids' not in binding or part['material_id'] in binding['component_material_ids']]
            if not any((value.startswith('REDACTED_166') for value in materials)) or span_id is None:
                raise ValueError('REDACTED_268')
            previous = None
            for point in motion:
                sample = sample_by_id.get(point['visual_sample_id'])
                if sample is None or sample['visual_span_id'] != span_id:
                    raise ValueError('REDACTED_269')
                stamp = sample['source_timestamp_us']
                if previous is not None and stamp <= previous:
                    raise ValueError('REDACTED_270')
                previous = stamp
            if len(motion) < 2:
                raise ValueError('REDACTED_271')
    for decision in decisions:
        node_index = int(decision['node'])
        allowed = {str(anchor['anchor_id']) for anchor in semantic_anchors_by_node[node_index]} if semantic_anchors_by_node is not None else set()
        if semantic_anchors_by_node is not None:
            recipe_bindings = list(decision.get('REDACTED_87', []))
            recipe_ids = [str(row['REDACTED_84']) for row in recipe_bindings]
            if any((str(row['semantic_anchor_id']) not in allowed for row in recipe_bindings)):
                raise ValueError(f'REDACTED_253{node_index}REDACTED_272')
            for binding in recipe_bindings:
                validate_visual_binding(binding, node_index)
                if any((str(component.get('material_id', '')).startswith('REDACTED_273') for component in recipes[binding['REDACTED_84']].get('materials', []) if 'component_material_ids' not in binding or component['material_id'] in binding['component_material_ids'])) and (not str(binding.get('visual_span_id') or '').strip()):
                    raise ValueError(f'REDACTED_253{node_index}REDACTED_274')
            decision['REDACTED_159'] = recipe_ids
        else:
            recipe_bindings = []
            recipe_ids = list(decision.get('REDACTED_159', []))
        if any((recipes.get(key, {}).get('selection_contract') == 'independent_component_bindings' for key in recipe_ids)):
            raise ValueError('REDACTED_275')
        intents = decision.get('shot_intents', [])
        intent_ids = [(str(row['semantic_anchor_id']), row.get('visual_span_id')) for row in intents]
        if len(intent_ids) != len(set(intent_ids)):
            raise ValueError(f'REDACTED_253{node_index}REDACTED_276')
        for intent in intents:
            validate_visual_binding(intent, node_index)
            if str(intent['semantic_anchor_id']) not in (allowed if semantic_anchors_by_node is not None else {''}):
                raise ValueError(f'REDACTED_253{node_index}REDACTED_277')
            if intent['primary_task'] not in SHOT_TASKS or any((x not in SHOT_TASKS for x in intent['secondary_tasks'])):
                raise ValueError(f'REDACTED_253{node_index}REDACTED_278')
        occurrences = [material_occurrence_key(component['material_id'], binding, landing_key(binding)) for binding in recipe_bindings for component in recipes[binding['REDACTED_84']]['materials'] if 'component_material_ids' not in binding or component['material_id'] in binding['component_material_ids']]
        if len(occurrences) != len(set(occurrences)):
            raise ValueError(f'REDACTED_253{node_index}REDACTED_279')
        occupied = set(occurrences)
        for binding in decision.get('editing_material_bindings', []):
            material_id = str(binding['material_id'])
            if material_id not in local_materials and (not preserved_material_binding(binding, node_index, package_context.get('REDACTED_199'), execution_catalog)):
                raise ValueError(f'REDACTED_253{node_index}REDACTED_280{material_id}')
            if str(binding['semantic_anchor_id']) not in allowed:
                raise ValueError(f'REDACTED_253{node_index}REDACTED_281')
            validate_visual_binding(binding, node_index)
            if material_id.startswith('REDACTED_273') and (not binding.get('visual_span_id')):
                raise ValueError('REDACTED_282')
            key = material_occurrence_key(material_id, binding, landing_key(binding))
            if key in occupied:
                raise ValueError(f'REDACTED_253{node_index}REDACTED_283{material_id}')
            occupied.add(key)
        if semantic_anchors_by_node is None and len(recipe_ids) != len(set(recipe_ids)):
            raise ValueError(f"REDACTED_253{decision.get('node')}REDACTED_284")
        if editing_runtime == 'capcut_stdraft':
            for field, binding_field, catalog_values in (('capcut_sound_effect_ids', 'capcut_sound_effect_bindings', capcut_sfx), ('capcut_video_effect_ids', 'capcut_video_effect_bindings', capcut_vfx)):
                if semantic_anchors_by_node is not None:
                    bindings = list(decision.get(binding_field, []))
                    values = [str(row['asset_id']) for row in bindings]
                    if any((str(row['semantic_anchor_id']) not in allowed for row in bindings)):
                        raise ValueError(f'REDACTED_253{node_index}REDACTED_285{binding_field}REDACTED_286')
                    decision[field] = values
                    for binding in bindings:
                        validate_visual_binding(binding, node_index)
                    occurrences = [(str(row['asset_id']), landing_key(row)) for row in bindings]
                else:
                    values = list(decision.get(field, []))
                    occurrences = values
                if len(occurrences) != len(set(occurrences)):
                    raise ValueError(f"REDACTED_253{decision.get('node')}REDACTED_287{field}")
                unknown = [value for value in values if value not in catalog_values]
                if unknown:
                    raise ValueError(f"REDACTED_253{decision.get('node')}REDACTED_288{field}: {unknown}")
    output_nodes = [dict(node) for node in nodes]
    for decision, node in zip(decisions, output_nodes, strict=True):
        node_index = int(decision['node'])
        node['editing_color_curves'] = copy.deepcopy(decision.get('color_adjustment_curves', []))
        node['editing_framing_curves'] = copy.deepcopy(decision.get('framing_curves', []))
        node['editing_picture_windows'] = copy.deepcopy(decision.get('picture_windows', []))
        node['editing_picture_fades'] = copy.deepcopy(decision.get('picture_fades', []))
        node['REDACTED_159'] = list(decision['REDACTED_159'])
        if 'shot_intents' in decision:
            node['editing_shot_intents'] = [{**row, **({'visible_window': dict(visible_by_node[node_index][row['visual_span_id']])} if row.get('visual_span_id') is not None else {})} for row in decision['shot_intents']]
        text = str(decision.get('effect_caption_text', '')).strip()
        if text:
            node['effect_caption_text'] = text
        else:
            node.pop('effect_caption_text', None)
        if (no_narration or creator_ids == ['xiuming']) and ('bilingual_title_zh' in decision or 'bilingual_title_en' in decision):
            title_zh = decision.get('bilingual_title_zh')
            title_en = decision.get('bilingual_title_en')
            if title_zh is None and title_en is None:
                node.pop('bilingual_serif_title', None)
            elif not isinstance(title_zh, str) or not isinstance(title_en, str) or (not title_zh.strip()) or (not title_en.strip()):
                raise ValueError('REDACTED_289')
            else:
                node['bilingual_serif_title'] = {'zh': title_zh.strip(), 'en': title_en.strip()}
        if semantic_anchors_by_node is not None:
            anchors_by_id = {str(anchor['anchor_id']): anchor for anchor in semantic_anchors_by_node[int(decision['node'])]}
            voice_treatments = []
            for treatment in decision.get('voice_treatments', []):
                from scripts.jianying.voice_treatment import VOICE_FILTERS, voice_treatment_range
                anchor = anchors_by_id.get(str(treatment['semantic_anchor_id']))
                if anchor is None or node.get('voice', {}).get('mode') not in ('tts', 'original', 'audio'):
                    raise ValueError('REDACTED_290')
                start = int(anchor['node_offset_start_us'])
                end = int(anchor['node_offset_end_us'])
                if treatment['preset'] not in VOICE_FILTERS or not voice_treatment_range(start, end):
                    raise ValueError('REDACTED_291')
                voice_treatments.append({**treatment, 'offset_us': start, 'duration_us': end - start})
            if voice_treatments:
                node['editing_voice_treatments'] = voice_treatments
            else:
                node.pop('editing_voice_treatments', None)
            intents_by_anchor = {(str(row['semantic_anchor_id']), row.get('visual_span_id')): dict(row) for row in node.get('editing_shot_intents', [])}

            def compile_binding(binding):
                intent = intents_by_anchor.get((str(binding['semantic_anchor_id']), binding.get('visual_span_id')))
                point = sample_by_id.get(binding.get('visual_sample_id'))
                landmark = None
                if binding.get('timing_basis') in ACTION_LANDMARK_FIELDS:
                    window = visible_by_node[node_index][binding['visual_span_id']]
                    node_start = window['timeline_start_us'] - window['node_offset_start_us']
                    landmark = window.get('action_landmarks', {}).get(binding['timing_basis'])
                    offset = (landmark['timeline_us'] if landmark else window['action_apex_timeline_us']) - node_start
                elif binding.get('timing_basis') == 'visual_sample':
                    window = visible_by_node[node_index][binding['visual_span_id']]
                    node_start = window['timeline_start_us'] - window['node_offset_start_us']
                    offset = point['timeline_us'] - node_start
                elif binding.get('timing_basis', 'semantic_anchor') == 'visible_span_start':
                    offset = visible_by_node[node_index][binding['visual_span_id']]['node_offset_start_us']
                else:
                    offset = anchors_by_id[str(binding['semantic_anchor_id'])]['node_offset_start_us']
                if binding.get('text_display_scope') == 'full_video':
                    offset = 0
                text_window = None
                if binding.get('text_display_scope') == 'semantic_anchor':
                    anchor = anchors_by_id[str(binding['semantic_anchor_id'])]
                    text_window = {key: int(anchor[key]) for key in ('node_offset_start_us', 'node_offset_end_us')}
                    if binding.get('text_duration_us') is not None:
                        text_window['node_offset_end_us'] = text_window['node_offset_start_us'] + binding['text_duration_us']
                elif binding.get('text_display_scope') == 'selected_shot':
                    text_window = dict(visible_by_node[node_index][binding['visual_span_id']])
                motion = (binding.get('sticker_placement') or {}).get('motion_points')
                motion_points = []
                if motion:
                    span = next((row for row in visual_evidence[node_index]['selected_visual_spans'] if row['visual_span_id'] == binding['visual_span_id']))
                    node_start = int(visual_evidence[node_index]['timeline_start_us'])
                    motion_points = [project_sticker_motion_point({'observed_visual_sample': copy.deepcopy(sample_by_id[row['visual_sample_id']]), 'observed_placement': {key: row[key] for key in ('center_x', 'center_y', 'scale', 'rotation')}}, span, node_start) for row in motion]
                    if not motion_points[0]['node_offset_us'] <= offset < motion_points[-1]['node_offset_us']:
                        raise ValueError('REDACTED_292')
                return {**binding, **({'observed_visual_sample': dict(point)} if point is not None else {}), **({'sticker_motion_points': motion_points} if motion else {}), **({'observed_action_landmark': dict(landmark)} if landmark is not None else {}), **({'text_window': text_window} if text_window is not None else {}), **({'visible_window': dict(visible_by_node[node_index][binding['visual_span_id']])} if binding.get('visual_span_id') is not None else {}), **({'shot_intent': intent} if intent is not None else {}), 'anchor_offset_us': int(offset)}
            node['REDACTED_87'] = [compile_binding(binding) for binding in decision['REDACTED_87']]
            node['editing_material_bindings'] = [compile_binding(binding) for binding in decision.get('editing_material_bindings', [])]
            selected_ids = [str(binding['semantic_anchor_id']) for binding in decision['REDACTED_87']]
            selected_ids.extend((str(binding['semantic_anchor_id']) for binding in decision.get('editing_material_bindings', [])))
            for binding_field in ('capcut_sound_effect_bindings', 'capcut_video_effect_bindings'):
                compiled = [compile_binding(binding) for binding in decision.get(binding_field, [])]
                node[binding_field] = compiled
                selected_ids.extend((str(binding['semantic_anchor_id']) for binding in compiled))
            selected_ids = list(dict.fromkeys(selected_ids))
            selected_anchors = [anchor for anchor in semantic_anchors_by_node[int(decision['node'])] if str(anchor['anchor_id']) in selected_ids]
            node['editing_semantic_anchor_ids'] = selected_ids
            node['editing_anchor_offset_us'] = min((int(anchor['node_offset_start_us']) for anchor in selected_anchors)) if selected_anchors else 0
        if editing_runtime == 'capcut_stdraft':
            node['capcut_sound_effect_ids'] = list(decision['capcut_sound_effect_ids'])
            node['capcut_video_effect_ids'] = list(decision['capcut_video_effect_ids'])
    selected_bgm_id = str(result['bgm_id'])
    rhythm_plan = creator_rhythm_plan(creator_ids, selected_bgm_id, sum((int(node.get('voice', {}).get('duration_us', 0)) for node in nodes)), editing_family=editing_family, source_start_us=int(package_context.get('music_source_start_us', 0)))
    return {'expression_timing_policy': package_context.get('expression_timing_policy', ''), 'editing_model_id': model_id, 'editing_family': editing_family, 'creator_id': model_creator_id, 'creator_ids': creator_ids, 'reference_sample_id': reference_sample_id, 'editing_reference_sample_id': str((family_context or {}).get('editing_reference_sample_id') or '') or (str(examples[0]['sample_id']) if len(examples) == 1 else ''), 'creative_goal': copy.deepcopy((family_context or {}).get('creative_goal')), **({'same_take_sounds': copy.deepcopy(result.get('same_take_sounds', []))} if take_points else {}), 'reference_binding_method': binding_method, 'editing_runtime': editing_runtime, 'training_sample_ids': [str(row['sample_id']) for row in examples], 'nodes': output_nodes, 'decisions': decisions, 'bgm_id': selected_bgm_id, 'ordinary_captions': compile_ordinary_caption_animations(result['ordinary_captions'], semantic_anchors_by_node, ordinary_native_styles), 'bgm_database_id': 'aheng_bgm_v1', 'rhythm_plan': rhythm_plan, 'caption_profile': {'font': rhythm_plan['caption_font'], 'layout': rhythm_plan['caption_layout'], 'mode': 'plain'} if rhythm_plan is not None and 'caption_font' in rhythm_plan else None}

def decide_editing_recipes(creator_id: str, nodes: list[dict[str, Any]], visual_evidence: list[dict[str, Any]], **kwargs: Any) -> dict[str, Any]:
    return decide_content_package_editing(creator_id, nodes, visual_evidence, **kwargs)

def main() -> int:
    parser = argparse.ArgumentParser(description='REDACTED_293')
    parser.add_argument('REDACTED_294', required=True)
    parser.add_argument('REDACTED_295', type=Path, required=True, help='REDACTED_296')
    parser.add_argument('REDACTED_297', type=Path)
    args = parser.parse_args()
    payload = json.loads(args.input.read_text(encoding='utf-8-sig'))
    result = decide_content_package_editing(args.creator, payload['nodes'], payload['visual_evidence'], content_package_context=payload.get('content_package_context', {}), semantic_anchors_by_node=payload.get('semantic_anchors_by_node'))
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding='utf-8')
    print(text)
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
