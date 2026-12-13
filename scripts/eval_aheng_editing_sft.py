from __future__ import annotations
import argparse
from contextlib import nullcontext
import copy
import hashlib
import json
import os
from pathlib import Path
try:
    from scripts.train_aheng_editing_sft import FAMILIES, family_split, configure_training_sdpa, production_modality_split, visual_generation_inputs, decision_task_subset
except ImportError:
    from train_aheng_editing_sft import FAMILIES, family_split, configure_training_sdpa, production_modality_split, visual_generation_inputs, decision_task_subset
try:
    from scripts.build_aheng_editing_training import semantic_editing_output_contract, current_observed_shot_event, CURRENT_EVENT_READING
except ImportError:
    from build_aheng_editing_training import semantic_editing_output_contract, current_observed_shot_event, CURRENT_EVENT_READING

def save_evaluation(path, manifest):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + 'REDACTED_927')
    temporary.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temporary, path)

def retained_results(path, manifest, resume):
    if not path.exists():
        if resume:
            raise ValueError('REDACTED_9010')
        return []
    if not resume:
        raise ValueError('REDACTED_9011')
    previous = json.loads(path.read_text(encoding='utf-8'))
    transient = {'results', 'evaluation_status', 'error'}
    if {k: v for k, v in previous.items() if k not in transient} != manifest:
        raise ValueError('REDACTED_9012')
    results = previous.get('results', [])
    ids = [row['sample_id'] for row in results]
    if len(ids) != len(set(ids)) or not set(ids) <= set(manifest['held_out_works']):
        raise ValueError('REDACTED_9013')
    return results

def reference_input(row):
    content = row['messages'][1]['content']
    if isinstance(content, list):
        content = next((part['text'] for part in content if part['type'] == 'text'))
    return json.loads(content)

def generation_messages(row, visual_observations=None, *, intent_mode=None, bind_current_event=False, frame_events=None):
    messages = copy.deepcopy(row['messages'][:-1])
    if row.get('editing_family') == 'goal_directed' or isinstance(messages[1]['content'], list):
        return messages
    given = json.loads(messages[1]['content'])
    original_anchor = copy.deepcopy(given['current_observed_semantic_anchor'])
    given.setdefault('output_contract', semantic_editing_output_contract())
    if intent_mode is not None:
        given['output_contract'] = semantic_editing_output_contract(intent_mode=intent_mode)
    observations = visual_observations or {}

    def observed_text(text, visual):
        if isinstance(visual, dict):
            return visual['visual']
        return text.split('REDACTED_9014', 1)[0] + 'REDACTED_9014' + visual
    anchor = given['current_observed_semantic_anchor']
    visual = observations.get(str(anchor['source_frame']).replace('\\', '/'))
    if visual is not None:
        anchor['source_event_text_or_visual'] = observed_text(anchor['source_event_text_or_visual'], visual)
    for neighbour in given.get('adjacent_observed_frames', []):
        visual = observations.get(str(neighbour['source_frame']).replace('\\', '/'))
        if visual is not None:
            neighbour['script_or_visual'] = observed_text(neighbour['script_or_visual'], visual)
    if bind_current_event and 'complete_observed_work' in given:
        prefix = 'REDACTED_6950' + row['sample_id'] + ':'
        anchor_id = anchor['anchor_id']
        if anchor_id.startswith(prefix):
            event_id = anchor_id[len(prefix):]
            frame = (frame_events or {}).get((row['sample_id'], event_id))
            if frame is not None and (str(frame.get('source_frame', '')).replace('\\', '/') != str(original_anchor.get('source_frame', '')).replace('\\', '/') or float(frame.get('time_seconds', -1)) != float(original_anchor['observed_at_seconds']) or frame.get('script_or_visual') != original_anchor.get('source_event_text_or_visual')):
                raise ValueError('REDACTED_9015')
            event = current_observed_shot_event(given['complete_observed_work'], event_id, frame)
            if event is not None:
                given['current_observed_shot_event'] = event
                given['current_event_reading'] = CURRENT_EVENT_READING
    messages[1]['content'] = json.dumps(given, ensure_ascii=False)
    messages[0]['content'] += 'REDACTED_9016'
    return messages
SOURCE_VISUAL_NOTES = set('REDACTED_9017'.splitlines())
NO_CONFIRMED_POST_EFFECT = {'none_confirmed_post_effect', 'none_confirmed_independent_post_effect'}

def post_effect_identity(value):
    if not isinstance(value, list) or any((not isinstance(item, str) for item in value)):
        return None
    return sorted((item for item in value if item not in SOURCE_VISUAL_NOTES | NO_CONFIRMED_POST_EFFECT))

def held_out_intent_targets(rows, family, review_paths, seed=2333):
    train, held = family_split(rows, family, seed)
    train_ids = {row['sample_id'] for row in train}
    targets, receipts, observations = ({}, [], {})
    for path in review_paths:
        raw = path.read_bytes()
        review = json.loads(raw.decode('utf-8-sig'))
        sample_id = review['sample_id']
        if review['role'] != 'whole_work_held_out_evaluation_only' or sample_id in train_ids:
            raise ValueError('REDACTED_9018')
        work = [row for row in held if row['sample_id'] == sample_id]
        if not work:
            raise ValueError('REDACTED_9019')
        by_frame = {str(reference_input(row)['current_observed_semantic_anchor']['source_frame']).replace('\\', '/'): row for row in work}
        for number, primary, secondary, evidence, treatment in review['reviewed']:
            frame = review.get('frame_paths', {}).get(str(number))
            if frame is None:
                frame = f"{review['frame_directory'].rstrip('/')}/frame_{number:04d}REDACTED_2633"
            frame = str(frame).replace('\\', '/')
            row = by_frame.get(frame)
            if row is None or row['semantic_anchor_id'] in targets:
                raise ValueError('REDACTED_9020')
            target = json.loads(row['messages'][-1]['content'])
            target['editing_decision']['shot_intent'] = {'primary_task': primary, 'secondary_tasks': secondary, 'visible_evidence': evidence, 'treatment': treatment}
            from jsonschema import Draft202012Validator
            Draft202012Validator(semantic_editing_output_contract()['json_schema']).validate(target)
            targets[row['semantic_anchor_id']] = target
        for number in review.get('confirmed_empty_frames', []):
            frame = review.get('frame_paths', {}).get(str(number))
            if frame is None:
                frame = f"{review['frame_directory'].rstrip('/')}/frame_{number:04d}REDACTED_2633"
            frame = str(frame).replace('\\', '/')
            row = by_frame.get(frame)
            if row is None or row['semantic_anchor_id'] in targets:
                raise ValueError('REDACTED_9021')
            target = json.loads(row['messages'][-1]['content'])
            target['editing_decision']['shot_intent'] = None
            from jsonschema import Draft202012Validator
            Draft202012Validator(semantic_editing_output_contract(intent_mode='required')['json_schema']).validate(target)
            targets[row['semantic_anchor_id']] = target
        visuals = review.get('visual_observations', [])
        if isinstance(visuals, dict):
            visual_items = visuals.items()
        else:
            visual_items = ((f"{review['frame_directory'].rstrip('/')}/frame_{number:04d}REDACTED_2633", visual) for number, visual in enumerate(visuals, 1))
        for frame, visual in visual_items:
            frame = str(frame).replace('\\', '/')
            if isinstance(visual, dict):
                if set(visual) != {'visual', 'replace_source_visual'} or visual['replace_source_visual'] is not True:
                    raise ValueError('REDACTED_9022')
                description = visual['visual']
            else:
                description = visual
            if frame not in by_frame or not isinstance(description, str) or (not description.strip()):
                raise ValueError('REDACTED_9023')
            observations[frame] = visual
        receipts.append({'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(), 'sample_id': sample_id, 'reviewed_targets': len(review['reviewed']) + len(review.get('confirmed_empty_frames', [])), 'intent_answers_used_as_model_input': False, 'factual_visual_input_frames': len(review.get('visual_observations', []))})
    return (targets, receipts, observations)

def review_rows(rows, family, seed=2333, reviewed_targets=None, work_type=None):
    train, held = family_split(rows, family, seed, work_type)
    if family == 'goal_directed':
        return held
    train_ids = {r['sample_id'] for r in train}
    selected = []
    for sample_id in sorted({r['sample_id'] for r in held}):
        work = [r for r in held if r['sample_id'] == sample_id]
        work.sort(key=lambda r: reference_input(r)['current_observed_semantic_anchor']['observed_at_seconds'])
        indices = {0, len(work) // 2, len(work) - 1}
        represented = set()
        for index, row in enumerate(work):
            target = (reviewed_targets or {}).get(row['semantic_anchor_id'])
            if target is None:
                target = json.loads(row['messages'][-1]['content'])
            intent = target['editing_decision'].get('shot_intent')
            if isinstance(intent, dict):
                case = (intent['primary_task'], intent['treatment'])
                if case not in represented:
                    indices.add(index)
                    represented.add(case)
        selected.extend((work[i] for i in sorted(indices)))
    assert not train_ids & {r['sample_id'] for r in selected}
    return selected

def score_timing_events(answer, target, tolerance_ms=200):
    gold, actual = (target['events'], answer['events'])
    used, errors = (set(), [])
    on_time = 0
    for event in gold:
        choices = [i for i, e in enumerate(actual) if i not in used and (e['node'], e['component']) == (event['node'], event['component'])]
        if not choices:
            continue
        i = min(choices, key=lambda i: abs(actual[i]['start_ms'] - event['start_ms']))
        if abs(actual[i]['start_ms'] - event['start_ms']) > 1000:
            continue
        used.add(i)
        delta = actual[i]['start_ms'] - event['start_ms']
        errors.append(delta)
        on_time += int(abs(delta) <= tolerance_ms and abs(actual[i]['end_ms'] - event['end_ms']) <= tolerance_ms)
    return {'expected_events': len(gold), 'predicted_events': len(actual), 'matched_events': len(used), 'on_time_events': on_time, 'missed_events': len(gold) - len(used), 'unnecessary_events': len(actual) - len(used), 'early_events': sum((d < -tolerance_ms for d in errors)), 'late_events': sum((d > tolerance_ms for d in errors)), 'mean_absolute_onset_error_ms': sum((abs(d) for d in errors)) / len(errors) if errors else None, 'clean_window_correct': not actual if not gold else None, 'actual_render_or_listening_approved': False}

def score_output(raw, target, output_contract=None, *, production_task=False, supervised_fields=None, timing_task=False, boolean_components=None):
    try:
        answer = json.loads(raw)
    except (ValueError, TypeError):
        return {'json_valid': False, 'schema_valid': False, 'anchor_preserved': False, 'fields': {}}
    if production_task:
        from jsonschema import Draft202012Validator
        from scripts.train_aheng_editing_sft import decision_execution_value
        checks = {'json_valid': True, 'schema_valid': Draft202012Validator(output_contract).is_valid(answer), 'visual_audio_quality_verified': False}
        if timing_task and checks['schema_valid']:
            if 'accent_opportunity' in target:
                gold = target['accent_opportunity']
                actual = answer['accent_opportunity']
                checks['timing'] = {'true_positive': int(gold and actual), 'false_positive': int(not gold and actual), 'false_negative': int(gold and (not actual)), 'true_negative': int(not gold and (not actual)), 'scope': 'context_opportunity_before_fine_landing', 'fine_onset_or_actual_render_verified': False}
            elif 'moments' in target:
                from scripts.train_aheng_editing_sft import decision_scope_value
                counts = {k: 0 for k in ('true_positive', 'false_positive', 'false_negative', 'true_negative')}
                by_component = {}
                for scope in supervised_fields or []:
                    actual, gold = (decision_scope_value(answer, scope), decision_scope_value(target, scope))
                    key = ('true_positive' if actual else 'false_negative') if gold else 'false_positive' if actual else 'true_negative'
                    counts[key] += 1
                    component = (boolean_components or [])[int(scope.rsplit('/', 1)[1])] if boolean_components else scope.rsplit('/', 1)[1]
                    by_component.setdefault(component, {k: 0 for k in counts})[key] += 1
                counts['per_component'] = by_component
                counts['unknown_fields_scored'] = 0
                counts['fine_onset_or_actual_render_verified'] = False
                checks['timing'] = counts
            else:
                checks['timing'] = score_timing_events(answer, target)
        if supervised_fields:
            from scripts.train_aheng_editing_sft import decision_scope_value

            def matches(scope):
                try:
                    return decision_execution_value(decision_scope_value(answer, scope)) == decision_execution_value(decision_scope_value(target, scope))
                except (KeyError, IndexError, TypeError, ValueError):
                    return False
            checks['supervised_output_fields'] = list(supervised_fields)
            checks['REDACTED_9024'] = {key: matches(key) for key in supervised_fields}
        else:
            checks['REDACTED_9025'] = answer == target
            checks['REDACTED_9026'] = decision_execution_value(answer) == decision_execution_value(target)
        return checks
    if not isinstance(answer, dict) or not isinstance(answer.get('editing_decision'), dict):
        return {'json_valid': True, 'schema_valid': False, 'anchor_preserved': False, 'fields': {}}
    from jsonschema import Draft202012Validator
    schema_valid = Draft202012Validator((output_contract or semantic_editing_output_contract())['json_schema']).is_valid(answer)
    actual, expected = (answer['editing_decision'], target['editing_decision'])
    fields = {key: actual.get(key) == expected.get(key) for key in ('caption_track', 'transition_effect', 'visual_effects') if key in expected}
    if 'visual_effects' in expected:
        observed = post_effect_identity(actual.get('visual_effects'))
        fields['visual_effects_post_effect_identity'] = observed is not None and observed == post_effect_identity(expected['visual_effects'])
    if 'shot_intent' in expected and expected['shot_intent'] is None:
        fields['shot_intent.confirmed_empty'] = 'shot_intent' in actual and actual['shot_intent'] is None
    if isinstance(expected.get('shot_intent'), dict):
        intent = actual.get('shot_intent')
        for key in ('primary_task', 'treatment'):
            fields['REDACTED_9027' + key] = isinstance(intent, dict) and intent.get(key) == expected['shot_intent'].get(key)
        secondary = intent.get('secondary_tasks') if isinstance(intent, dict) else None
        fields['shot_intent.secondary_tasks'] = isinstance(secondary, list) and all((isinstance(value, str) for value in secondary)) and (len(secondary) == len(set(secondary))) and (set(secondary) == set(expected['shot_intent']['secondary_tasks']))
        evidence = intent.get('visible_evidence') if isinstance(intent, dict) else None
        fields['shot_intent.evidence_present'] = isinstance(evidence, str) and bool(evidence.strip())
    if isinstance(expected.get('effect_caption'), dict):
        effect = actual.get('effect_caption')
        for key in ('status', 'style', 'text'):
            if key in expected['effect_caption']:
                fields['REDACTED_9028' + key] = isinstance(effect, dict) and effect.get(key) == expected['effect_caption'][key]
    return {'json_valid': True, 'schema_valid': schema_valid, 'anchor_preserved': answer.get('semantic_anchor_id') == target['semantic_anchor_id'], 'fields': fields}

def independent_reference_tasks(path, trained_rows, modality):
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.decode('utf-8-sig').splitlines() if line.strip()]
    if not rows or len({row['sample_id'] for row in rows}) != len(rows):
        raise ValueError('REDACTED_9029')
    trained_ids = {row['sample_id'] for row in trained_rows}
    trained_packages = {row['package_id'] for row in trained_rows}

    def source_identity(row):
        if row.get('status') != 'published_reference_decision':
            raise ValueError('REDACTED_9030')
        source = row['reference_source_identity']
        media = Path(source['path']).resolve(strict=True)
        digest = hashlib.sha256(media.read_bytes()).hexdigest()
        if digest != source['sha256']:
            raise ValueError('REDACTED_9031')
        return (str(media).casefold(), digest)
    trained_sources = [source_identity(row) for row in trained_rows]
    paths, hashes = ({x[0] for x in trained_sources}, {x[1] for x in trained_sources})
    for row in rows:
        source_path, digest = source_identity(row)
        if row['sample_id'] in trained_ids or row['package_id'] in trained_packages or source_path in paths or (digest in hashes):
            raise ValueError('REDACTED_9032')
        if bool(row['stage_training_task'].get('original_images')) != (modality == 'image'):
            raise ValueError('REDACTED_9033')
    validated_train, validated_held = family_split([*trained_rows, *rows], 'goal_directed', allow_image_inputs=True)
    if {row['sample_id'] for row in validated_train + validated_held} != trained_ids | {row['sample_id'] for row in rows}:
        raise ValueError('REDACTED_9034')
    return (rows, {'path': str(path.resolve()), 'sha256': hashlib.sha256(raw).hexdigest(), 'source_overlap_with_training': False, 'training_package_ids': sorted(trained_packages), 'evaluation_package_ids': sorted({row['package_id'] for row in rows})})

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('REDACTED_9035', required=True, choices=sorted(FAMILIES))
    parser.add_argument('REDACTED_9036', choices=('text', 'image'), help='REDACTED_9037')
    parser.add_argument('REDACTED_5855', type=Path, required=True)
    parser.add_argument('REDACTED_5856', type=Path, required=True)
    parser.add_argument('REDACTED_5866', type=Path, required=True)
    parser.add_argument('REDACTED_9038', type=Path, help='REDACTED_9039')
    parser.add_argument('REDACTED_820', type=Path, required=True)
    parser.add_argument('REDACTED_9040', type=int, default=2333)
    parser.add_argument('REDACTED_9041', action='store_true')
    parser.add_argument('REDACTED_9042', action='store_true', help='REDACTED_9043')
    parser.add_argument('REDACTED_5867', type=int, help='REDACTED_9044')
    parser.add_argument('REDACTED_5859', choices=('dynamic', 'offloaded'), help='REDACTED_9045')
    parser.add_argument('REDACTED_9046', action='store_true', help='REDACTED_9047')
    parser.add_argument('REDACTED_5860', action='store_true', help='REDACTED_9048')
    parser.add_argument('REDACTED_9049', action='store_true', help='REDACTED_9050')
    parser.add_argument('REDACTED_9051', type=Path, help='REDACTED_9052')
    parser.add_argument('REDACTED_9053', type=Path, action='append', default=[])
    parser.add_argument('REDACTED_9054', action='append', default=[], help='REDACTED_9055')
    args = parser.parse_args()
    training_path = args.adapter / 'training-report.json'
    training = None if args.prepare_only and (not training_path.is_file()) else json.loads(training_path.read_text(encoding='utf-8-sig'))
    raw = args.data.read_bytes()
    rows = [json.loads(line) for line in raw.decode('utf-8-sig').splitlines() if line.strip()]
    production_task = args.family == 'goal_directed'
    if args.reference_evaluation_data and (not production_task or not training):
        parser.error('REDACTED_9056')
    modality = args.modality or (training.get('modality', 'text') if training else 'text')
    if training and modality != training.get('modality', 'text'):
        raise ValueError('REDACTED_9057')
    if production_task and (args.held_out_intent_review or args.frame_event_evidence or args.bind_current_observed_event or args.anchor):
        parser.error('REDACTED_9058')
    frame_events = {}
    if args.frame_event_evidence:
        frame_raw = args.frame_event_evidence.read_bytes()
        for line in frame_raw.decode('utf-8-sig').splitlines():
            if line.strip():
                frame = json.loads(line)
                key = (frame['sample_id'], frame['event_id'])
                if key in frame_events:
                    raise ValueError('REDACTED_9059')
                frame_events[key] = frame
    selected_work_type = training.get('selected_work_type') if training else None
    if production_task:
        trained_rows, selected, split_sources = production_modality_split(args.data, rows, modality, args.seed, selected_work_type, held_out_packages=training.get('fixed_held_out_packages') if training else None)

        def project_partition(partition):
            if training and training.get('component_packaging'):
                from scripts.build_aheng_editing_training import component_packaging_training_rows
                partition = component_packaging_training_rows(partition, sound_event_windows=training.get('component_sound_binding_contract', 1) >= 2)
            partition = decision_task_subset(partition, decision_stage=training.get('selected_decision_stage') if training else None, production_consumer=training.get('selected_production_consumer') if training else None)
            if training and training.get('independent_packaging'):
                from scripts.build_aheng_editing_training import independent_packaging_training_rows
                partition = independent_packaging_training_rows(partition)
            return partition
        trained_rows, selected = (project_partition(trained_rows), project_partition(selected))
        reviewed_targets, review_receipts, visual_observations = ({}, [], {})
    else:
        reviewed_targets, review_receipts, visual_observations = held_out_intent_targets(rows, args.family, args.held_out_intent_review, args.seed)
        selected = review_rows(rows, args.family, args.seed, reviewed_targets, selected_work_type)
        split_sources = {}
    generation_budget = args.max_new_tokens if args.max_new_tokens is not None else 8192 if production_task else 1536
    if production_task and training is not None:
        if {row['sample_id'] for row in selected} != set(training['held_out_sample_ids']):
            raise ValueError('REDACTED_9060')
    independent_reference = None
    if args.reference_evaluation_data:
        if training['data_sha256'] != hashlib.sha256(raw).hexdigest() or training.get('partition_source_sha256', split_sources) != split_sources or {row['sample_id'] for row in trained_rows} != set(training['training_sample_ids']):
            raise ValueError('REDACTED_9061')
        selected, independent_reference = independent_reference_tasks(args.reference_evaluation_data, trained_rows, modality)
        projected = project_partition(selected)
        if {row['sample_id'] for row in projected} != {row['sample_id'] for row in selected}:
            raise ValueError('REDACTED_9062')
        selected = projected
    if args.anchor:
        requested = set(args.anchor)
        selected = [row for row in selected if row['semantic_anchor_id'] in requested]
        if {row['semantic_anchor_id'] for row in selected} != requested:
            raise ValueError('REDACTED_9063')
    intent_mode = 'required' if not production_task and any((reference_input(row).get('output_contract', {}).get('version', 0) >= 4 for row in rows)) else None
    expected_decisions = [] if production_task else [reviewed_targets.get(row['semantic_anchor_id'], json.loads(row['messages'][-1]['content']))['editing_decision'] for row in selected]
    manifest = {'family': args.family, 'data_sha256': hashlib.sha256(raw).hexdigest(), 'modality': modality, 'partition_source_sha256': split_sources, 'response_contract_version': semantic_editing_output_contract(intent_mode=intent_mode or 'optional')['version'], 'intent_requirement': intent_mode or 'legacy_optional', 'held_out_works': sorted({r['sample_id'] for r in selected}), 'review_events': len(selected), 'whole_work_split': True, 'full_prompts_retained': True, 'visual_audio_quality_verified': False, 'production_activation': False, 'training_backend': training.get('backend', 'transformers') if training else None, 'evaluation_backend': 'transformers', 'generation_budget_tokens': generation_budget, 'generation_budget_source': 'explicit' if args.max_new_tokens is not None else 'task_kind_default', 'cache_implementation': args.cache_implementation or 'model_default', 'cache_transfer_mode': 'synchronous_pageable' if args.cache_implementation == 'offloaded' else 'model_default', 'decoding': 'lm_format_enforcer_original_producer_schema' if args.schema_guided else 'unconstrained', 'sdpa_kv_mode': 'expanded_kv' if args.expand_sdpa_kv or (training and training.get('sdpa_kv_mode') == 'expanded_kv') else 'native_gqa', 'held_out_intent_reviews': review_receipts, 'supplemental_factual_visual_inputs': bool(visual_observations), 'reviewed_intent_events': sum((isinstance(d.get('shot_intent'), dict) for d in expected_decisions)), 'confirmed_empty_events': sum(('shot_intent' in d and d['shot_intent'] is None for d in expected_decisions))}
    if production_task:
        try:
            from scripts.train_aheng_editing_sft import packaging_timing_coverage
        except ImportError:
            from train_aheng_editing_sft import packaging_timing_coverage
        trained_consumers = {row['stage_training_task']['production_consumer'] for row in trained_rows if training and row['sample_id'] in training['training_sample_ids']}
        held_consumers = {row['stage_training_task']['production_consumer'] for row in selected}
        manifest.update({'packaging_timing_coverage': packaging_timing_coverage(selected), 'production_consumers': {'trained': sorted(trained_consumers), 'held_out': sorted(held_consumers), 'held_out_seen_in_training': bool(trained_consumers) and held_consumers <= trained_consumers}, 'response_contract_version': 'original_producer_schema_per_task', 'intent_requirement': 'original_production_request', 'split_unit': 'whole_material_package', 'held_out_packages': sorted({row['package_id'] for row in selected}), 'decision_stages': sorted({row['decision_stage'] for row in selected}), 'input_projection_methods': sorted({row.get('input_projection', {}).get('method', 'original_request') for row in selected}), 'comparison_scope': 'REDACTED_9064', 'selected_work_type': selected_work_type})
    if args.anchor:
        manifest['diagnostic_subset'] = list(args.anchor)
    if independent_reference:
        manifest['independent_reference_evaluation'] = independent_reference
    if args.frame_event_evidence:
        manifest['frame_event_evidence'] = {'path': str(args.frame_event_evidence), 'sha256': hashlib.sha256(frame_raw).hexdigest(), 'is_shot_change_is_observed_input_not_independent_score': True}
    if args.bind_current_observed_event:
        prepared = [generation_messages(row, visual_observations, intent_mode=intent_mode, bind_current_event=True, frame_events=frame_events) for row in selected]
        manifest['current_event_input_projection'] = {'version': 2 if args.frame_event_evidence else 1, 'bound_events': sum(('current_observed_shot_event' in json.loads(m[1]['content']) for m in prepared)), 'messages_sha256': hashlib.sha256(json.dumps(prepared, ensure_ascii=False).encode('utf-8')).hexdigest(), 'source_data_unchanged': True}
    if args.prepare_only:
        if modality == 'image':
            from transformers import AutoProcessor
            processor = AutoProcessor.from_pretrained(args.base_model, local_files_only=True, **{'max_pixels': training['image_max_pixels']} if training and training.get('image_max_pixels') else {})
            manifest['visual_inputs'] = []
            for row in selected:
                inputs = visual_generation_inputs(processor, generation_messages(row), row['stage_training_task']['original_images'])
                manifest['visual_inputs'].append({'sample_id': row['sample_id'], 'shapes': {key: list(value.shape) for key, value in inputs.items() if hasattr(value, 'shape')}})
        print(json.dumps(manifest, ensure_ascii=False))
        return
    if training['editing_family'] != args.family or training['data_sha256'] != manifest['data_sha256']:
        raise ValueError('REDACTED_9065')
    if training.get('partition_source_sha256', split_sources) != split_sources:
        raise ValueError('REDACTED_9066')
    manifest['sdpa_kv_mode'] = configure_training_sdpa(manifest['sdpa_kv_mode'] == 'expanded_kv')
    manifest['base_model'] = str(args.base_model.resolve())
    manifest['adapter'] = str(args.adapter.resolve())
    manifest['adapter_sha256'] = hashlib.sha256((args.adapter / 'adapter_model.safetensors').read_bytes()).hexdigest()
    manifest['training_report_sha256'] = hashlib.sha256(training_path.read_bytes()).hexdigest()
    results = retained_results(args.output, manifest, args.resume)
    previous_by_id = {item['sample_id']: item for item in results}
    manifest['results'] = results
    if len(results) == len(selected) and all(('base' in item and 'adapter' in item for item in results)):
        print(json.dumps({'reused_complete_comparison': str(args.output)}, ensure_ascii=False))
        return
    manifest['evaluation_status'] = 'running'
    save_evaluation(args.output, manifest)
    import torch
    from peft import PeftModel
    from scripts.aheng_trained_editing import synchronous_cache_transfers
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    processor = None
    if modality == 'image':
        from transformers import AutoProcessor, AutoModelForImageTextToText
        processor = AutoProcessor.from_pretrained(args.base_model, local_files_only=True, **{'max_pixels': training['image_max_pixels']} if training and training.get('image_max_pixels') else {})
    tokenizer = processor.tokenizer if processor is not None else AutoTokenizer.from_pretrained(args.base_model, local_files_only=True)
    model_class = AutoModelForImageTextToText if processor is not None else AutoModelForCausalLM
    base = model_class.from_pretrained(args.base_model, local_files_only=True, torch_dtype=torch.float16, device_map={'': 0}, quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16), attn_implementation='sdpa')
    model = PeftModel.from_pretrained(base, args.adapter, local_files_only=True).eval()
    cache_options = {'cache_implementation': args.cache_implementation} if args.cache_implementation else {}
    for row in selected:
        previous = previous_by_id.get(row['sample_id'])
        if previous and 'base' in previous and ('adapter' in previous):
            continue
        messages = generation_messages(row, visual_observations, intent_mode=intent_mode, bind_current_event=args.bind_current_observed_event, frame_events=frame_events)
        if processor is not None:
            inputs = {key: value.to(model.device) for key, value in visual_generation_inputs(processor, messages, row['stage_training_task']['original_images']).items()}
        else:
            prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            inputs = tokenizer(prompt, return_tensors='pt', add_special_tokens=False).to(model.device)
        anchor = row['sample_id'] if production_task else row['semantic_anchor_id']
        item = {'sample_id': row['sample_id'], 'anchor': anchor, 'messages': messages, 'reference_target': reviewed_targets.get(anchor, json.loads(row['messages'][-1]['content']))}
        if previous:
            for mode in ('base', 'adapter'):
                if mode in previous:
                    item[mode] = previous[mode]
            results[results.index(previous)] = item
        else:
            results.append(item)
        item['reference_target_tokens'] = len(tokenizer(json.dumps(item['reference_target'], ensure_ascii=False), add_special_tokens=False)['input_ids'])
        reference_content = messages[1]['content']
        if isinstance(reference_content, list):
            reference_content = next((part['text'] for part in reference_content if part['type'] == 'text'))
        contract = row['stage_training_task']['output_schema'] if production_task else json.loads(reference_content)['output_contract']
        for mode in ('base', 'adapter'):
            if mode in item:
                continue
            if args.schema_guided:
                from scripts.aheng_trained_editing import schema_generation_options
                guided = schema_generation_options(tokenizer, contract)
            else:
                guided = {}
            with model.disable_adapter() if mode == 'base' else nullcontext(), synchronous_cache_transfers(args.cache_implementation == 'offloaded'), torch.inference_mode():
                generated = model.generate(**inputs, max_new_tokens=generation_budget, do_sample=False, pad_token_id=tokenizer.eos_token_id, eos_token_id=tokenizer.eos_token_id, **cache_options, **guided)
            output_ids = generated[0, inputs['input_ids'].shape[1]:]
            output = tokenizer.decode(output_ids, skip_special_tokens=True)
            eos_ids = tokenizer.eos_token_id
            eos_ids = eos_ids if isinstance(eos_ids, (list, tuple)) else [eos_ids]
            ended_with_eos = bool(len(output_ids) and int(output_ids[-1]) in eos_ids)
            item[mode] = {'raw_output': output, 'checks': score_output(output, item['reference_target'], contract, production_task=production_task, supervised_fields=row.get('stage_training_task', {}).get('supervised_output_fields'), boolean_components=row.get('stage_training_task', {}).get('boolean_decision_components'), timing_task=row.get('stage_training_task', {}).get('production_consumer') == 'scripts.aheng_expression_timing.author_native_timing_plan'), 'generation': {'budget_tokens': generation_budget, 'generated_tokens': len(output_ids), 'ended_with_eos': ended_with_eos, 'length_limit_reached': len(output_ids) >= generation_budget and (not ended_with_eos)}}
            save_evaluation(args.output, manifest)
            print(json.dumps({'sample_id': row['sample_id'], 'completed_mode': mode, 'checks': item[mode]['checks']}, ensure_ascii=False), flush=True)
        print(json.dumps({'evaluated_anchor': item['anchor'], 'base': item['base']['checks'], 'adapter': item['adapter']['checks']}, ensure_ascii=False), flush=True)
    manifest['evaluation_status'] = 'complete'
    save_evaluation(args.output, manifest)
if __name__ == '__main__':
    main()
