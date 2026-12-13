from __future__ import annotations
import copy
from pathlib import Path
import re
from typing import Any
NON_FOOD_OUTRO_POLICY = 'observed_subject_non_food_v1'

def explicit_outro_removal(instruction: str) -> bool:
    return bool(re.search('REDACTED_4064', str(instruction)))

def preserved_plan_body(plan: dict[str, Any]) -> dict[str, Any]:
    body = copy.deepcopy(plan)
    for key in ('REDACTED_1349', 'workflow_rejection', 'program_structure_audit'):
        body.pop(key, None)
    for key in ('name', 'execution_revision', 'preserved_outro_source'):
        body.setdefault('project', {}).pop(key, None)
    packaging = body.setdefault('packaging', {})
    packaging.pop('outro', None)
    packaging.pop('outro_omission', None)
    return body

def outro_omitted(plan: dict[str, Any]) -> bool:
    packaging = plan.get('packaging', {})
    decision = packaging.get('outro_omission')
    if decision is None:
        return False
    package = plan.get('package', {})
    explicitly_removed = bool(isinstance(decision, dict) and explicit_outro_removal(str(decision.get('user_quote', ''))))
    non_food_not_applicable = bool(isinstance(decision, dict) and decision.get('policy') == NON_FOOD_OUTRO_POLICY and (decision.get('classification') == 'observed_subject_v1') and (decision.get('basis') == 'material_visual_candidates'))
    if not isinstance(decision, dict) or decision.get('enabled') is not False or (not decision.get('operation_id')) or (decision.get('slot') != package.get('slot')) or (Path(str(decision.get('package_root', ''))).resolve() != Path(str(package.get('root', ''))).resolve()) or (not (explicitly_removed or non_food_not_applicable)) or (packaging.get('outro') is not None):
        raise ValueError('REDACTED_4065')
    return True

def non_food_outro_decision(package: dict[str, Any], operation: dict[str, Any]) -> dict[str, Any]:
    slot = str(package.get('slot', ''))
    if not slot or slot not in operation.get('scope_slots', []) or (not operation.get('operation_id')):
        raise ValueError('REDACTED_4066')
    return {'enabled': False, 'operation_id': operation['operation_id'], 'package_root': str(package['root']), 'slot': slot, 'policy': NON_FOOD_OUTRO_POLICY, 'classification': 'observed_subject_v1', 'basis': 'material_visual_candidates'}

def compile_non_food_outro_omission(previous: dict[str, Any], operation: dict[str, Any], source: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(previous.get('packaging', {}).get('outro'), dict):
        raise ValueError('REDACTED_4067')
    plan = copy.deepcopy(previous)
    plan['packaging']['outro'] = None
    plan['packaging']['outro_omission'] = non_food_outro_decision(plan['package'], operation)
    plan['project']['preserved_outro_source'] = {**copy.deepcopy(source), 'body_plan': preserved_plan_body(previous), 'outro': copy.deepcopy(previous['packaging']['outro'])}
    if preserved_plan_body(plan) != preserved_plan_body(previous):
        raise ValueError('REDACTED_4068')
    outro_omitted(plan)
    return plan

def compile_outro_removal(previous: dict[str, Any], operation: dict[str, Any], source: dict[str, Any]) -> dict[str, Any]:
    package = previous['package']
    slot = str(package['slot'])
    quote = str(operation.get('user_text', ''))
    if operation.get('kind') != 'visual' or slot not in operation.get('scope_slots', []) or (not operation.get('operation_id')) or (not explicit_outro_removal(quote)):
        raise ValueError('REDACTED_4069')
    if not isinstance(previous.get('packaging', {}).get('outro'), dict):
        raise ValueError('REDACTED_4070')
    plan = copy.deepcopy(previous)
    plan['packaging']['outro'] = None
    plan['packaging']['outro_omission'] = {'enabled': False, 'operation_id': operation['operation_id'], 'package_root': str(package['root']), 'slot': slot, 'user_quote': quote}
    plan['project']['preserved_outro_source'] = {**copy.deepcopy(source), 'body_plan': preserved_plan_body(previous), 'outro': copy.deepcopy(previous['packaging']['outro'])}
    if preserved_plan_body(plan) != preserved_plan_body(previous):
        raise ValueError('REDACTED_4071')
    outro_omitted(plan)
    return plan

def remove_outro_from_document(document: dict[str, Any], plan: dict[str, Any], *, native_body_end: int | None=None) -> dict[str, Any]:
    if not outro_omitted(plan):
        raise ValueError('REDACTED_4072')
    source = plan['project']['preserved_outro_source']
    if source['body_plan'] != preserved_plan_body(plan):
        raise ValueError('REDACTED_4073')
    body_end = native_body_end if native_body_end is not None else int(plan['visual_program']['duration_us'])
    outro_path = Path(source['outro']['path']).resolve()
    result = copy.deepcopy(document)
    ids = {str(row['id']) for row in result.get('materials', {}).get('videos', []) if str(row.get('name', '')).startswith('REDACTED_4074') and Path(str(row.get('path', ''))).resolve() == outro_path}
    if not ids:
        raise ValueError('REDACTED_4075')
    removed = []
    for track in result.get('tracks', []):
        kept = []
        for segment in track.get('segments', []):
            time = segment.get('target_timerange', {})
            start, duration = (int(time.get('start', 0)), int(time.get('duration', 0)))
            if segment.get('material_id') in ids:
                if start < body_end:
                    raise ValueError('REDACTED_4076')
                removed.append((start, start + duration))
            else:
                if start + duration > body_end:
                    raise ValueError('REDACTED_4077')
                kept.append(segment)
        track['segments'] = kept
    if not removed or min((start for start, _ in removed)) != body_end:
        raise ValueError('REDACTED_4078')
    cursor = body_end
    for start, end in sorted(removed):
        if start != cursor or end <= start:
            raise ValueError('REDACTED_4079')
        cursor = end
    result['duration'] = body_end
    result.setdefault('config', {})['aheng_outro_omission'] = copy.deepcopy(plan['packaging']['outro_omission'])
    return result
