from __future__ import annotations
import copy
import hashlib
import json
import os
import subprocess
from pathlib import Path
from jsonschema import Draft202012Validator
ROOT = Path(__file__).resolve().parents[1]
CONTROLS = ('brightness', 'contrast', 'highlights', 'shadows', 'temperature', 'tint', 'saturation', 'sharpen', 'vignette', 'grain')
NEW_PACKAGE_POLICY = {'mode': 'reference_lighting_groups_v1'}

def lighting_schema():
    properties = {'scene': {'type': 'string', 'minLength': 1, 'description': 'REDACTED_1'}, 'illumination': {'type': 'string', 'enum': ['daylight', 'artificial_soft', 'direct_hard', 'mixed']}, 'white_balance': {'type': 'string', 'enum': ['neutral', 'warm', 'cool', 'green', 'magenta', 'mixed']}, 'exposure': {'type': 'string', 'enum': ['dark', 'balanced', 'bright']}}
    return {'anyOf': [{'type': 'null'}, {'type': 'object', 'properties': properties, 'required': list(properties), 'REDACTED_2': False}], 'description': 'REDACTED_3'}

def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:24]

def _file(path):
    path = Path(path).resolve()
    st = path.stat()
    return {'path': str(path), 'bytes': st.st_size, 'modified_ns': st.st_mtime_ns}

def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('REDACTED_4')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(tmp, path)

def _reference(policy):
    if not policy.get('reference_manifest'):
        reference = {'source': 'current_work_goal', 'target_look': 'REDACTED_5', 'frames': []}
        return (reference, [], _digest(reference))
    path = (ROOT / policy['reference_manifest']).resolve()
    reference = json.loads(path.read_text(encoding='utf-8'))
    images = [(ROOT / row['path']).resolve() for row in reference['frames']]
    identity = {'manifest': reference, 'images': [{'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in images]}
    if not images:
        raise ValueError('REDACTED_6')
    return (reference, images, _digest(identity))

def _equivalent_legacy_references(directory, reference, images, reference_ids):
    remaining = set(reference_ids)
    equivalent = set()
    if not remaining or not images:
        return equivalent
    hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in images]
    for path in sorted(directory.glob('REDACTED_7')):
        record = json.loads(path.read_text(encoding='utf-8-sig'))
        old_id = record.get('work_identity', {}).get('reference_id')
        if old_id not in remaining or not record.get('response_text'):
            continue
        requests = record.get('requests', [])
        binding = record.get('response_request_identity')
        paired = [r for r in requests if r.get('request_identity') == binding] if binding else requests if len(requests) == 1 else []
        if len(paired) != 1:
            continue
        frames = paired[0].get('images', [])[:len(images)]
        if len(frames) != len(images) or any((not isinstance(r, dict) or not r.get('path') for r in frames)):
            continue
        old_identity = {'manifest': reference, 'images': [{'path': row['path'], 'sha256': sha} for row, sha in zip(frames, hashes, strict=True)]}
        if _digest(old_identity) == old_id:
            equivalent.add(old_id)
            remaining.remove(old_id)
            if not remaining:
                break
    return equivalent

def _group(candidate):
    lighting = candidate.get('lighting')
    if lighting:
        Draft202012Validator(lighting_schema()).validate(lighting)
        return {'lighting': lighting}
    return {'unknown_lighting_interval': [candidate['source_id'], candidate.get('source_start_us'), candidate.get('source_end_us')]}

def _representative_rank(candidate):
    framing = candidate.get('food_framing') or {}
    clarity = {'clear': 2, 'soft': 0}.get(framing.get('clarity'), 1)
    subject = candidate.get('content_focus') in {'food_or_preparation_action', 'person_or_face'} or candidate.get('face_visibility') == 'visible'
    primary = candidate.get('usability') == 'primary'
    return (-clarity, -int(primary), -int(subject), str(candidate['source_id']), int(candidate['source_start_us']), int(candidate['source_end_us']), str(candidate.get('candidate_id', '')))

def _frame(root, candidate, destination):
    source = Path(candidate['source_id'])
    if not source.is_absolute():
        source = root / source
    identity = _file(source)
    still = source.suffix.casefold() in {'REDACTED_8', 'REDACTED_9', 'REDACTED_10', 'REDACTED_11'}
    at = 0 if still else (int(candidate['source_start_us']) + int(candidate['source_end_us'])) // 2
    frame = destination / f'REDACTED_12{_digest([identity, at])}REDACTED_8'
    if not frame.is_file():
        frame.parent.mkdir(parents=True, exist_ok=True)
        command = ['ffmpeg', 'REDACTED_13', 'error', 'REDACTED_14']
        if not still:
            command.extend(['REDACTED_15', str(at / 1000000.0)])
        command.extend(['REDACTED_16', str(source), 'REDACTED_17', '1', 'REDACTED_18', 'REDACTED_19', str(frame)])
        subprocess.run(command, check=True, capture_output=True, timeout=60)
        if not frame.is_file() or frame.stat().st_size <= 0:
            raise RuntimeError(f'REDACTED_20{frame}')
    return (frame, {'source': identity, 'timestamp_us': at})

def cached_filter_candidates():
    from scripts.jianying.plan_builder import _resolve_runtime
    _, sdk = _resolve_runtime()
    cache = Path.home() / 'REDACTED_21'
    result = {}
    for item in sdk.FilterType:
        folder = cache / item.value.resource_id / item.value.md5
        if not (folder / 'config.json').is_file():
            continue
        result[item.name] = {'resource_id': item.value.resource_id, 'effect_id': item.value.effect_id, 'path': str(folder.resolve())}
    return result

def _result_schema(keys, filters=None):
    text = {'type': 'string', 'minLength': 1}
    diagnosis = {name: text for name in ('exposure', 'white_balance', 'tonal_range', 'subject')}
    controls = {name: {'type': 'number', 'minimum': -100, 'maximum': 100} for name in CONTROLS}

    def obj(props):
        return {'type': 'object', 'properties': props, 'required': list(props), 'REDACTED_2': False}
    fields = {'diagnosis': obj(diagnosis), 'adjustments': obj(controls)}
    if filters:
        fields['filter'] = {'anyOf': [{'type': 'null'}, obj({'name': {'type': 'string', 'enum': list(filters)}, 'intensity': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'reason': text})]}
    return obj({'groups': obj({key: obj(copy.deepcopy(fields)) for key in keys})})

def prepare_color_programs(root, programs, materials, policy, *, runner=None, revision_instruction='', revision_span_ids=None, revision_identity=None, creative_goals=None):
    if not policy:
        return programs
    try:
        from scripts.aheng_copy_authoring import CodexRunner
        from scripts.aheng_stage_contracts import StageContractError
    except ImportError:
        from aheng_copy_authoring import CodexRunner
        from aheng_stage_contracts import StageContractError
    if policy.get('mode') != NEW_PACKAGE_POLICY['mode']:
        raise StageContractError('REDACTED_22')
    try:
        from scripts.material_result_contract import reference_image_visual_candidates
    except ImportError:
        from material_result_contract import reference_image_visual_candidates
    root = Path(root)
    reference, reference_images, reference_id = _reference(policy)
    candidates = {row['candidate_id']: row for row in [*materials['visual_candidates'], *reference_image_visual_candidates(materials)]}
    directory = root / 'REDACTED_23' / 'REDACTED_24'
    cache_path = directory / 'grades.json'
    cache = None

    def read_cache():
        nonlocal cache
        if cache is None:
            cache = json.loads(cache_path.read_text(encoding='utf-8')) if cache_path.is_file() else {}
        return cache
    pending, span_groups = ({}, {})
    for slot, program in programs.items():
        goal = {key: copy.deepcopy(value) for key, value in ((creative_goals or {}).get(slot) or {}).items() if key in ('content_subject', 'audience_goal', 'editing_methods')}
        for span in program.get('spans', []):
            if revision_span_ids is not None and span['visual_span_id'] not in revision_span_ids.get(slot, []):
                span_groups[id(span)] = span.get('color_grade', {}).get('lighting_group')
                continue
            treatment = span.get('creative_treatment', {}).get('color', '')
            prior = span.get('color_grade', {})
            prior_key = prior.get('lighting_group')
            same_reference = prior_key and prior.get('reference', {}).get('reference_id') == reference_id
            if same_reference and (not treatment) and (not revision_instruction) and (prior.get('creative_goal', goal) == goal) and (span['visual_candidate_id'] not in candidates):
                span_groups[id(span)] = prior_key
                continue
            candidate = candidates[span['visual_candidate_id']]
            group = _group(candidate)
            if goal:
                group = {**group, 'creative_goal': goal}
            if treatment:
                group = {**group, 'creative_color_intent': treatment}
            revision = {'revision_instruction': revision_instruction}
            if revision_identity is not None:
                revision['input_identity'] = revision_identity
            key = _digest([reference_id, group, revision] if revision_instruction else [reference_id, group])
            span_groups[id(span)] = key
            if same_reference and (prior_key == key or not revision_instruction):
                entry = read_cache().get(prior_key)
                valid = entry is None and prior_key == key
                expected = group
                if not revision_instruction and (not treatment) and ('creative_goal' not in prior):
                    expected = {k: v for k, v in group.items() if k != 'creative_goal'}
                if entry and entry.get('group') == expected:
                    representative = entry['representative']['source']
                    try:
                        valid = _file(representative['path']) == representative
                    except FileNotFoundError:
                        valid = False
                if valid:
                    span_groups[id(span)] = prior_key
                    continue
            pending.setdefault(key, {'group': group, 'spans': []})['spans'].append(span)
    if not pending:
        return programs
    directory.mkdir(parents=True, exist_ok=True)
    cache = read_cache()
    relocated = False
    if not revision_instruction:
        candidates_by_key = {key: [row for row in cache.values() if row.get('group') == item['group'] and row['grade'].get('lighting_group') == _digest([row['grade']['reference']['reference_id'], row['group']])] for key, item in pending.items() if key not in cache}
        legacy_ids = {row['grade']['reference']['reference_id'] for rows in candidates_by_key.values() for row in rows}
        equivalent = _equivalent_legacy_references(directory, reference, reference_images, legacy_ids)
        for key, rows in candidates_by_key.items():
            prior_ids = {span.get('color_grade', {}).get('lighting_group') for span in pending[key]['spans']}
            rows.sort(key=lambda row: row['grade'].get('lighting_group') not in prior_ids)
            for row in rows:
                if row['grade']['reference']['reference_id'] not in equivalent:
                    continue
                try:
                    unchanged = _file(row['representative']['source']['path']) == row['representative']['source']
                except FileNotFoundError:
                    unchanged = False
                if unchanged:
                    cache[key] = copy.deepcopy(row)
                    relocated = True
                    break
    ready, missing, images = ({}, {}, list(reference_images))
    for key, item in sorted(pending.items()):
        cached = cache.get(key)
        try:
            valid = cached and _file(cached['representative']['source']['path']) == cached['representative']['source']
        except FileNotFoundError:
            valid = False
        if valid:
            ready[key] = cached['grade']
            continue
        members = [{**candidates[span['visual_candidate_id']], **{field: span[field] for field in ('source_start_us', 'source_end_us') if field in span}} for span in item['spans']]
        representative = min(members, key=_representative_rank)
        frame, evidence = _frame(root, representative, directory)
        missing[key] = {'group': item['group'], 'representative': evidence, 'image_number': len(images) + 1, 'visible_evidence': representative.get('visual_statement', ''), 'observation_limitations': representative.get('limitations', [])}
        images.append(frame)
    if missing:
        sequence_by_slot = {}
        for slot, program in programs.items():
            sequence_by_slot[slot] = []
            for span in sorted(program.get('spans', []), key=lambda row: row['timeline_start_us']):
                key = span_groups[id(span)]
                previous = span.get('color_grade', {})
                effective = ready.get(key, previous)
                sequence_by_slot[slot].append({'lighting_group': key, 'timeline_start_us': span['timeline_start_us'], 'timeline_end_us': span['timeline_end_us'], 'visual_candidate_id': span['visual_candidate_id'], 'visible_evidence': span.get('visible_evidence', ''), 'creative_color_intent': span.get('creative_treatment', {}).get('color', ''), 'current_adjustments': copy.deepcopy(effective.get('adjustments', {})), 'current_keyframes': copy.deepcopy(previous.get('keyframes', {})), 'current_filter': copy.deepcopy(effective.get('filter')), 'grade_requested': key in missing})
        reference_sequence = None
        if reference.get('video_path'):
            try:
                from scripts.aheng_edit_intent import analyze_reference_visual
            except ImportError:
                from aheng_edit_intent import analyze_reference_visual
            analysis = analyze_reference_visual(ROOT / reference['video_path'])
            reference_sequence = copy.deepcopy(analysis.get('reference_frame_sheets'))
            if reference_sequence:
                for sheet in reference_sequence.get('sheets', []):
                    path = Path(sheet['path'])
                    if not path.is_file():
                        raise FileNotFoundError(f'REDACTED_25{path}')
                    images.append(path)
                    sheet['image_number'] = len(images)
                    sheet['file_identity'] = _file(path)
        filters = cached_filter_candidates()
        schema = _result_schema(sorted(missing), filters)
        work = {'kind': 'reference_lighting_grade', 'version': 4, 'filter_candidates': filters, 'reference_id': reference_id, 'groups': missing, 'sequence_by_slot': sequence_by_slot, **({'revision_instruction': revision_instruction} if revision_instruction else {}), **({'reference_frame_sheets': reference_sequence} if reference_sequence else {})}
        reference_instruction = 'REDACTED_26' if reference_images else 'REDACTED_27'
        prompt = 'REDACTED_28' + reference_instruction + 'REDACTED_29' + json.dumps({'reference': reference, 'groups': missing, 'filter_candidates': filters, 'sequence_by_slot': sequence_by_slot, **({'revision_instruction': revision_instruction} if revision_instruction else {}), **({'reference_frame_sheets': reference_sequence} if reference_sequence else {})}, ensure_ascii=False)
        from scripts.aheng_trained_editing import production_editing_runner
        color_runner = production_editing_runner(runner or CodexRunner())
        returned = color_runner(prompt, schema, images=images, response_record_path=directory / 'model-response.json', work_identity=work)
        Draft202012Validator(schema).validate(returned)
        for key, result in returned['groups'].items():
            grade = {'reference': {'source': reference['source'], 'timestamp_us': None, 'target_look': reference['target_look'], 'reference_id': reference_id}, 'diagnosis': result['diagnosis'], 'adjustments': {'exposure': 0, 'fade': 0, **result['adjustments']}, 'filter': copy.deepcopy(result.get('filter')), 'lighting_group': key, **({'creative_goal': copy.deepcopy(pending[key]['group']['creative_goal'])} if pending[key]['group'].get('creative_goal') else {})}
            cache[key] = {'group': pending[key]['group'], 'representative': missing[key]['representative'], 'grade': grade}
            ready[key] = grade
    if missing or relocated:
        _write(cache_path, cache)
    for key, item in pending.items():
        for span in item['spans']:
            curves = span.get('color_grade', {}).get('keyframes')
            grade = copy.deepcopy(ready[key])
            if curves:
                grade['keyframes'] = copy.deepcopy(curves)
            span['color_grade'] = grade
    return programs
