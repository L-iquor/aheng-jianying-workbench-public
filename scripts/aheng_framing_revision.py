from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path
try:
    from scripts.aheng_stage_contracts import StageContractError, assert_current_stage, read_json, stage_path, stage_bundle_template, write_json_batch
    from scripts.visual_framing import display_source_dimensions, food_crop, apply_food_crop, food_framing_receipt
except ImportError:
    from aheng_stage_contracts import StageContractError, assert_current_stage, read_json, stage_path, stage_bundle_template, write_json_batch
    from visual_framing import display_source_dimensions, food_crop, apply_food_crop, food_framing_receipt

def plan_digest(plan):
    return hashlib.sha256(json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()

def failed_framing_motion(package_root, slot, plan):
    from scripts.edit_plan_preflight import _composition_sample_fractions, _visible_plan_visuals, _visual_identity
    path = package_root / 'REDACTED_1301' / 'REDACTED_3483' / slot / 'report.json'
    if not path.is_file():
        return []
    report = read_json(path)
    if report.get('passed') is not False:
        return []
    identities = [_visual_identity({**visual, 'sample_fraction': fraction}, package_root, node, index) for node, index, visual in _visible_plan_visuals(plan) for fraction in _composition_sample_fractions(visual)]
    if identities != report.get('identities'):
        return []
    return sorted({row['visual_span_id'] for identity, row in zip(identities, report.get('visuals', []), strict=True) if row.get('visual_span_id') and row.get('face_policy') == 'forbid' and row.get('large_faces') and identity.get('framing_motion', {}).get('framing_keyframes')})

def capture_framing_revision(package_root, slots):
    plans = {slot: assert_current_stage(package_root, 'execution', slot) for slot in slots}
    return {'framing_only': True, 'framing_baselines': {slot: {'project_name': plan['project']['name'], 'sha256': plan_digest(plan), 'failed_motion_spans': failed_framing_motion(package_root, slot, plan)} for slot, plan in plans.items()}}

def framing_compile_pending(package_root, operation):
    baselines = operation.get('revision_context', {}).get('framing_baselines', {})
    slots = operation.get('scope_slots', [])
    if not slots or set(baselines) != set(slots):
        raise StageContractError('REDACTED_3484')
    pending = []
    for slot in slots:
        plan = read_json(stage_path(package_root, 'execution', slot))
        if plan['project']['name'] == baselines[slot]['project_name']:
            if plan_digest(plan) != baselines[slot]['sha256']:
                raise StageContractError(f'{slot}REDACTED_3485')
            pending.append(slot)
        else:
            if plan.get('project', {}).get('framing_revision_operation_id') != operation['operation_id']:
                raise StageContractError(f'{slot}REDACTED_3486')
            assert_current_stage(package_root, 'execution', slot)
    if pending and len(pending) != len(slots):
        raise StageContractError('REDACTED_3487')
    return bool(pending)

def repair_saved_framing(span):
    result = copy.deepcopy(span)
    framing = result.get('framing', {})
    old_crop = food_crop(framing)
    settings = result.get('clip_settings', {})
    owned = old_crop is not None and all((abs(float(settings.get(native, 0)) - old_crop[key]) < 1e-09 for native, key in (('scale_x', 'scale'), ('scale_y', 'scale'), ('transform_x', 'transform_x'), ('transform_y', 'transform_y'))))
    if not owned:
        return result
    candidate = {'food_framing': framing['food_framing'], 'source_dimensions': display_source_dimensions(result.get('source_path'), framing['source_dimensions'])}
    composition = apply_food_crop({'subject': framing.get('subject'), 'scale': 1.0, 'transform_x': 0.0, 'transform_y': 0.0}, candidate)
    if framing.get('subject') not in {'food_or_preparation_action', 'question_answer_or_real_reaction', 'current_store_identity_or_environment'}:
        return result
    settings.update(scale_x=composition['scale'], scale_y=composition['scale'], transform_x=composition['transform_x'], transform_y=composition['transform_y'])
    framing.pop('food_framing', None)
    framing.pop('source_dimensions', None)
    framing.update(food_framing_receipt(candidate, composition))
    if result.get('framing_keyframes'):
        try:
            from scripts.aheng_execution import _protect_food_framing_curve
        except ImportError:
            from aheng_execution import _protect_food_framing_curve
        points = {int(point['offset_us']): {'scale': float(point['clip_settings']['scale_x']), 'transform_x': float(point['clip_settings']['transform_x']), 'transform_y': float(point['clip_settings']['transform_y'])} for point in result['framing_keyframes']}
        points = _protect_food_framing_curve(result, points)
        result['framing_keyframes'] = [{'offset_us': offset, 'clip_settings': {'scale_x': values['scale'], 'scale_y': values['scale'], 'transform_x': values['transform_x'], 'transform_y': values['transform_y']}} for offset, values in sorted(points.items())]
    return result

def compile_framing_plan(previous, package_name, slot, operation_id, *, materials=None, failed_motion_spans=()):
    try:
        from scripts.aheng_execution import _next_jianying_project_identity
    except ImportError:
        from aheng_execution import _next_jianying_project_identity
    plan = copy.deepcopy(previous)
    if failed_motion_spans:
        for span in plan['visual_program']['spans']:
            if span['visual_span_id'] in failed_motion_spans:
                span.pop('framing_keyframes', None)
    else:
        plan['visual_program']['spans'] = [repair_saved_framing(span) for span in previous['visual_program']['spans']]
    if materials is not None:
        try:
            from scripts.aheng_execution import refresh_plan_privacy
        except ImportError:
            from aheng_execution import refresh_plan_privacy
        refresh_plan_privacy(plan, materials)
    project = plan['project']
    project['name'], project['execution_revision'] = _next_jianying_project_identity(package_name, slot, project['drafts_root'], reserved_names={previous['project']['name']})
    if project['name'] == previous['project']['name']:
        raise StageContractError(f'{slot}REDACTED_3488')
    project['framing_revision_operation_id'] = operation_id
    return plan

def recompile_framing(package_root: Path, package_name: str, slots: list[str]):
    try:
        from scripts import aheng_execution as execution
    except ImportError:
        import aheng_execution as execution
    operation = execution.current_operation_for_package(package_root)
    if operation.get('kind') != 'visual' or operation.get('revision_context', {}).get('framing_only') is not True or set(operation.get('scope_slots', [])) != set(slots):
        raise StageContractError('REDACTED_3489')
    execution.assert_operation_running(package_root, operation['operation_id'])
    if not framing_compile_pending(package_root, operation):
        return {'ok': True, 'reused_current_plans': True, 'slots': slots}
    materials_path = package_root / 'REDACTED_1297' / 'materials.json'
    execution.validate_material_source(package_root, materials_path)
    materials = read_json(materials_path)
    stories, copies = execution.load_formal_copy_chain_for_mechanical_update(package_root, slots)
    previous = {slot: read_json(stage_path(package_root, 'execution', slot)) for slot in slots}
    baselines = operation['revision_context']['framing_baselines']

    def compile_slot(slot):
        return compile_framing_plan(previous[slot], package_name, slot, operation['operation_id'], materials=materials, failed_motion_spans=baselines[slot].get('failed_motion_spans', ()))
    plans = {slot: compile_slot(slot) for slot in slots}
    bundle = stage_bundle_template(phase='execution', package_root=package_root, package_name=package_name, slots=slots, artifacts=plans)
    execution._validate_plan_documents(package_root, package_name, slots, plans, content_chain=(read_json(materials_path), stories, copies))
    for slot in slots:
        if plans[slot] != compile_slot(slot):
            raise StageContractError(f'{slot}REDACTED_3490')
    draft_path = package_root / 'REDACTED_1301' / 'REDACTED_3491'
    write_json_batch({draft_path: bundle}, allowed_root=package_root / 'REDACTED_1301')
    committed = execution.commit_plans(package_root, package_name, slots, draft_path, validated_bundle=bundle)
    return {'ok': True, 'slots': slots, 'commit': committed, 'projects': {s: plans[s]['project']['name'] for s in slots}}
