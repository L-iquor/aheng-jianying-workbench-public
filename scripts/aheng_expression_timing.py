from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
STAGE = 'content_package_expression_planning'
CONSUMER = 'scripts.aheng_expression_timing.author_native_timing_plan'
KINDS = ('screen_text', 'graphic', 'picture_effect', 'sound_effect')
from scripts.aheng_spoken_presentation import SPOKEN_PHRASE_TASK
INSTRUCTION = 'REDACTED_3442'

def timing_task(nodes, evidence, anchors, *, components=KINDS, requirements='', complete_script=None, picture_clock=None):
    components = list(components)
    if not components or set(components) - set(KINDS):
        raise ValueError('REDACTED_3443')
    current = []
    properties = {}
    cursor = 0
    for i, node in enumerate(nodes):
        duration = round(node['voice']['duration_us'] / 1000)
        clock = []
        for anchor in anchors[i]:
            key = f'm{cursor}'
            cursor += 1
            clock.append({'moment': key, 'id': str(anchor['anchor_id']), 'text': anchor.get('text', ''), 'start_ms': round(anchor['node_offset_start_us'] / 1000), 'end_ms': round(anchor['node_offset_end_us'] / 1000)})
            properties[key] = {'type': 'array', 'items': {'type': 'boolean'}, 'minItems': len(components), 'maxItems': len(components)}
        current.append({'node': i, 'text': node.get('text', ''), 'duration_ms': duration, 'speech_clock': clock, 'source_picture_observations': [{key: s[key] for key in ('visual_span_id', 'visible_evidence', 'timeline_start_us', 'timeline_end_us') if key in s} for s in evidence[i].get('selected_visual_spans', [])]})
    request = {'task': SPOKEN_PHRASE_TASK + INSTRUCTION, 'requirements': requirements, 'complete_script': complete_script if complete_script is not None else '\n'.join((n.get('text', '') for n in nodes)), 'components': components, 'current_nodes': current, 'picture_clock': picture_clock or []}
    schema = {'type': 'object', 'properties': {'moments': {'type': 'object', 'properties': properties, 'required': list(properties), 'REDACTED_11': False}}, 'required': ['moments'], 'REDACTED_11': False}
    return {'model_input': request, 'output_schema': schema, 'decision_stage': STAGE, 'production_consumer': CONSUMER}

def material_component(material_id):
    if material_id.startswith('REDACTED_2392'):
        return 'screen_text'
    if material_id.startswith('REDACTED_2489'):
        return 'graphic'
    if material_id.startswith('REDACTED_3052'):
        return 'picture_effect'
    if material_id.startswith(('REDACTED_2507', 'REDACTED_3045')):
        return 'sound_effect'
    return None

def timing_anchors(plan, nodes, existing):
    by_kind = {kind: [] for kind in plan['components']}
    for event in plan['events']:
        node = event['node']
        anchor = next((a for a in existing[node] if a['anchor_id'] == event['anchor_id']))
        if not 0 <= anchor['node_offset_start_us'] < anchor['node_offset_end_us'] <= nodes[node]['voice']['duration_us']:
            raise ValueError('REDACTED_3444')
        by_kind[event['component']].append(str(anchor['anchor_id']))
    return (copy.deepcopy(existing), {k: list(dict.fromkeys(v)) for k, v in by_kind.items()})

def constrain_native_bindings(schema, by_kind, original_anchor_ids):
    result = copy.deepcopy(schema)
    decision = result['properties']['decisions']['items']['properties']
    atomic = decision.get('editing_material_bindings', {}).get('items')
    if atomic:
        ids = atomic['properties']['material_id']['enum']
        groups = {}
        for mid in ids:
            kind = material_component(mid)
            allowed = by_kind[kind] if kind in by_kind else list(dict.fromkeys([*original_anchor_ids, *[a for v in by_kind.values() for a in v]]))
            if allowed:
                groups.setdefault(tuple(allowed), []).append(mid)
        choices = []
        for allowed, mids in groups.items():
            branch = copy.deepcopy(atomic)
            branch['properties']['material_id'] = {'type': 'string', 'enum': mids}
            branch['properties']['semantic_anchor_id'] = {'type': 'string', 'enum': list(allowed)}
            choices.append(branch)
        if choices:
            decision['editing_material_bindings']['items'] = choices[0] if len(choices) == 1 else {'anyOf': choices}
        else:
            decision['editing_material_bindings']['maxItems'] = 0
    if 'REDACTED_2422' in decision:
        decision['REDACTED_2422']['maxItems'] = 0
    return result

def native_timing_enabled():
    config = json.loads((ROOT / 'REDACTED_2619').read_text(encoding='utf-8-sig'))
    return config.get('editing_decision_adapters', {}).get(STAGE, {}).get('production_consumer') == CONSUMER

def author_native_timing_plan(nodes, evidence, anchors, *, images=(), requirements='', response_record_path=None, picture_clock=None):
    config = json.loads((ROOT / 'REDACTED_2619').read_text(encoding='utf-8-sig'))
    binding = config.get('editing_decision_adapters', {}).get(STAGE, {})
    if binding.get('production_consumer') != CONSUMER:
        return None
    if binding.get('backend') in {'context_window_classifier', 'binary_window_lora'}:
        from scripts.aheng_expression_timing_classifier import author_opportunity_plan
        return author_opportunity_plan(binding, nodes, evidence, anchors, requirements=requirements, response_record_path=response_record_path)
    components = binding.get('components', list(KINDS))
    controlled = binding.get('validated_components', components)
    if not controlled or set(controlled) - set(components):
        raise ValueError('REDACTED_3445')
    task = timing_task(nodes, evidence, anchors, components=components, requirements=requirements, picture_clock=picture_clock)
    from scripts.aheng_copy_authoring import CodexRunner
    from scripts.aheng_trained_editing import production_editing_runner
    runner = production_editing_runner(CodexRunner(timeout_seconds=600))
    identity = {'decision_stage': STAGE, 'production_consumer': CONSUMER, 'kind': 'native_expression_timing', 'input': task['model_input']}
    path = Path(response_record_path) if response_record_path is not None else None
    if path:
        path = path.with_name(path.stem + 'REDACTED_3446' + path.suffix)
    answer = runner(json.dumps(task['model_input'], ensure_ascii=False), task['output_schema'], images=images, response_record_path=path, work_identity=identity)
    from jsonschema import Draft202012Validator
    Draft202012Validator(task['output_schema']).validate(answer)
    events = []
    cursor = 0
    for node, group in enumerate(anchors):
        for anchor in group:
            flags = answer['moments'][f'm{cursor}']
            cursor += 1
            for component, enabled in zip(components, flags):
                if enabled and component in controlled:
                    events.append({'node': node, 'component': component, 'anchor_id': str(anchor['anchor_id']), 'start_ms': round(anchor['node_offset_start_us'] / 1000), 'end_ms': round(anchor['node_offset_end_us'] / 1000)})
    result = {'events': events, 'moment_decisions': answer['moments'], 'components': list(controlled), 'model_components': list(components), 'REDACTED_2849': str(path) if path else None}
    timing_anchors(result, nodes, anchors)
    result['answer_sha256'] = hashlib.sha256(json.dumps(answer, sort_keys=True).encode()).hexdigest()
    return result
