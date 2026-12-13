from __future__ import annotations
import copy
from pathlib import Path
from scripts.aheng_framing_revision import plan_digest
from scripts.aheng_stage_contracts import StageContractError, assert_current_stage, read_json, stage_path, stage_bundle_template, write_json_batch
from scripts.reference_color import prepare_color_programs

def capture_color_revision(package_root, slots, span_ids=()):
    plans = {slot: assert_current_stage(package_root, 'execution', slot) for slot in slots}
    if span_ids and len(slots) != 1:
        raise StageContractError('REDACTED_1289')
    selected = {}
    for slot, plan in plans.items():
        known = [span['visual_span_id'] for span in plan['visual_program']['spans']]
        if span_ids and (not set(span_ids) <= set(known)):
            raise StageContractError(f'{slot}REDACTED_1290')
        selected[slot] = list(dict.fromkeys(span_ids or known))
    return {'color_only': True, 'color_span_ids_by_slot': selected, 'color_baselines': {slot: {'project_name': plan['project']['name'], 'sha256': plan_digest(plan)} for slot, plan in plans.items()}}

def color_compile_pending(package_root, operation):
    context = operation.get('revision_context', {})
    baselines, slots = (context.get('color_baselines', {}), operation.get('scope_slots', []))
    if not slots or set(baselines) != set(slots):
        raise StageContractError('REDACTED_1291')
    pending = []
    for slot in slots:
        plan = read_json(stage_path(package_root, 'execution', slot))
        if plan['project']['name'] == baselines[slot]['project_name']:
            if plan_digest(plan) != baselines[slot]['sha256']:
                raise StageContractError(f'{slot}REDACTED_1292')
            pending.append(slot)
        else:
            if plan['project'].get('color_revision_operation_id') != operation['operation_id']:
                raise StageContractError(f'{slot}REDACTED_1293')
            assert_current_stage(package_root, 'execution', slot)
    if pending and len(pending) != len(slots):
        raise StageContractError('REDACTED_1294')
    return bool(pending)

def recompile_color(package_root: Path, package_name: str, slots: list[str], *, model=None, timeout_seconds=900):
    from scripts import aheng_execution as execution
    from scripts.aheng_copy_authoring import CodexRunner
    operation = execution.current_operation_for_package(package_root)
    context = operation.get('revision_context', {})
    if operation.get('kind') != 'visual' or context.get('color_only') is not True or set(operation.get('scope_slots', [])) != set(slots):
        raise StageContractError('REDACTED_1295')
    execution.assert_operation_running(package_root, operation['operation_id'])
    if not color_compile_pending(package_root, operation):
        return {'ok': True, 'reused_current_plans': True, 'slots': slots}
    if not operation.get('color_policy'):
        raise StageContractError('REDACTED_1296')
    materials_path = package_root / 'REDACTED_1297' / 'materials.json'
    execution.validate_material_source(package_root, materials_path)
    materials = read_json(materials_path)
    stories, copies = execution.load_formal_copy_chain_for_mechanical_update(package_root, slots)
    previous = {slot: read_json(stage_path(package_root, 'execution', slot)) for slot in slots}
    plans = copy.deepcopy(previous)
    programs = {slot: plans[slot]['visual_program'] for slot in slots}
    feedback = context.get('color_revision_feedback', '')
    prepare_color_programs(package_root, programs, materials, operation['color_policy'], runner=CodexRunner(model=model, timeout_seconds=timeout_seconds), revision_instruction=operation['user_text'] + ('REDACTED_1298' + feedback if feedback else ''), revision_span_ids=context['color_span_ids_by_slot'], revision_identity=context['color_baselines'])
    for slot, plan in plans.items():
        project = plan['project']
        project['name'], project['execution_revision'] = execution._next_jianying_project_identity(package_name, slot, project['drafts_root'])
        if project['name'] == previous[slot]['project']['name']:
            raise StageContractError(f'{slot}REDACTED_1299')
        project['color_revision_operation_id'] = operation['operation_id']
    bundle = stage_bundle_template(phase='execution', package_root=package_root, package_name=package_name, slots=slots, artifacts=plans)
    execution._validate_plan_documents(package_root, package_name, slots, plans, content_chain=(materials, stories, copies))
    for slot, plan in plans.items():
        restored = copy.deepcopy(plan)
        restored['project'] = copy.deepcopy(previous[slot]['project'])
        for before, after in zip(previous[slot]['visual_program']['spans'], restored['visual_program']['spans'], strict=True):
            if before['visual_span_id'] in context['color_span_ids_by_slot'][slot]:
                after['color_grade'] = copy.deepcopy(before['color_grade'])
        if restored != previous[slot]:
            raise StageContractError(f'{slot}REDACTED_1300')
    draft_path = package_root / 'REDACTED_1301' / 'REDACTED_1302'
    write_json_batch({draft_path: bundle}, allowed_root=package_root / 'REDACTED_1301')
    committed = execution.commit_plans(package_root, package_name, slots, draft_path, validated_bundle=bundle)
    return {'ok': True, 'slots': slots, 'commit': committed, 'projects': {slot: plans[slot]['project']['name'] for slot in slots}}
