from __future__ import annotations
import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Callable
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.build_aheng_editing_training import material_catalog_path
CATALOG = material_catalog_path()

def _load_catalog() -> dict[str, Any]:
    return json.loads(CATALOG.read_text(encoding='utf-8-sig'))

def compile_capcut_material_operations(editing_decision: dict[str, Any], node_timeline: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if editing_decision.get('editing_runtime') != 'capcut_stdraft':
        raise ValueError('REDACTED_1219')
    decisions = editing_decision.get('decisions')
    if not isinstance(decisions, list):
        raise ValueError('REDACTED_1220')
    timeline_by_node = {int(row['node']): row for row in node_timeline}
    if set(timeline_by_node) != set(range(len(decisions))):
        raise ValueError('REDACTED_1221')
    catalog = _load_catalog()
    sound_catalog = catalog.get('capcut_sound_effects', {})
    effect_catalog = catalog.get('capcut_video_effects', {})
    compiled_nodes = {index: row for index, row in enumerate(editing_decision.get('nodes', [])) if isinstance(row, dict)}
    operations: list[dict[str, Any]] = []
    for decision in decisions:
        node = int(decision['node'])
        timing = timeline_by_node[node]
        node_start_us = int(timing['start_us'])
        end_us = int(timing['end_us'])
        compiled_node = compiled_nodes.get(node, {})

        def material_bindings(field: str, asset_ids: list[str]) -> list[dict[str, Any]]:
            if field in compiled_node:
                return compiled_node[field]
            return [{'asset_id': asset_id, 'anchor_offset_us': int(compiled_node.get('editing_anchor_offset_us', 0))} for asset_id in asset_ids]
        for binding in material_bindings('capcut_sound_effect_bindings', decision.get('capcut_sound_effect_ids', [])):
            asset_id = str(binding['asset_id'])
            anchor_offset_us = int(binding['anchor_offset_us'])
            start_us = node_start_us + anchor_offset_us
            if node_start_us < 0 or anchor_offset_us < 0 or end_us <= start_us:
                raise ValueError(f'REDACTED_1222{node}REDACTED_1223{asset_id}')
            node_duration_ms = max(1, (end_us - start_us) // 1000)
            start_ms = start_us // 1000
            material = sound_catalog.get(str(asset_id))
            if material is None:
                raise ValueError(f'REDACTED_1222{node}REDACTED_1224{asset_id}')
            duration_ms = min(node_duration_ms, int(material['duration_ms']))
            operations.append({'node': node, 'operation': 'apply_audio', 'material_id': material['material_id'], 'trigger': material['trigger'], **{key: binding[key] for key in ('semantic_anchor_id', 'visual_span_id', 'timing_basis', 'shot_intent') if key in binding}, 'arguments': {'meta_type': 'SOUND', 'source': material['stdraft_uri'], 'start_ms': start_ms, 'duration_ms': duration_ms, 'source_start_ms': 0, 'volume': 0.5}})
        for binding in material_bindings('capcut_video_effect_bindings', decision.get('capcut_video_effect_ids', [])):
            asset_id = str(binding['asset_id'])
            anchor_offset_us = int(binding['anchor_offset_us'])
            start_us = node_start_us + anchor_offset_us
            if node_start_us < 0 or anchor_offset_us < 0 or end_us <= start_us:
                raise ValueError(f'REDACTED_1222{node}REDACTED_1225{asset_id}')
            node_duration_ms = max(1, (end_us - start_us) // 1000)
            start_ms = start_us // 1000
            material = effect_catalog.get(str(asset_id))
            if material is None:
                raise ValueError(f'REDACTED_1222{node}REDACTED_1226{asset_id}')
            duration_ms = min(node_duration_ms, int(material['duration_ms']))
            operations.append({'node': node, 'operation': 'apply_video_effect', 'material_id': material['material_id'], 'trigger': material['trigger'], **{key: binding[key] for key in ('semantic_anchor_id', 'visual_span_id', 'timing_basis', 'shot_intent') if key in binding}, 'arguments': {'source': material['stdraft_uri'], 'start_ms': start_ms, 'duration_ms': duration_ms}})
    return operations

def _load_apply_function(builder_scripts_dir: Path, module_name: str, function_name: str) -> Callable:
    module_path = builder_scripts_dir / f'{module_name}REDACTED_31'
    if not module_path.is_file():
        raise ValueError(f'REDACTED_1227{module_path}')
    spec = importlib.util.spec_from_file_location(f'aheng_{module_name}', module_path)
    if spec is None or spec.loader is None:
        raise ValueError(f'REDACTED_1228{module_path}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, function_name)

def apply_capcut_material_operations(draft: dict[str, Any], operations: list[dict[str, Any]], *, builder_scripts_dir: Path) -> dict[str, Any]:
    import sys
    scripts_dir = builder_scripts_dir.resolve(strict=True)
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    apply_audio = _load_apply_function(scripts_dir, 'apply_materials', 'apply_audio')
    apply_video_effect = _load_apply_function(scripts_dir, 'apply_materials', 'apply_video_effect')
    current = draft
    added_segment_ids: list[str] = []
    warnings: list[str] = []
    for operation in operations:
        name = operation['operation']
        if name == 'apply_audio':
            result = apply_audio(current, **operation['arguments'])
        elif name == 'apply_video_effect':
            result = apply_video_effect(current, **operation['arguments'])
        else:
            raise ValueError(f'REDACTED_1229{name}')
        current = result['draft']
        added_segment_ids.extend(result['added_segment_ids'])
        warnings.extend(result['warnings'])
    return {'draft': current, 'operations': operations, 'added_segment_ids': added_segment_ids, 'warnings': warnings}

def main() -> int:
    parser = argparse.ArgumentParser(description='REDACTED_1230')
    parser.add_argument('REDACTED_1231', type=Path, required=True)
    parser.add_argument('REDACTED_1232', type=Path, required=True)
    parser.add_argument('REDACTED_820', type=Path, required=True)
    parser.add_argument('REDACTED_1233', type=Path)
    parser.add_argument('REDACTED_1234', type=Path)
    parser.add_argument('REDACTED_1235', type=Path)
    args = parser.parse_args()
    decision = json.loads(args.decision.read_text(encoding='utf-8-sig'))
    timeline = json.loads(args.timeline.read_text(encoding='utf-8-sig'))
    operations = compile_capcut_material_operations(decision, timeline)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(operations, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if any((value is not None for value in (args.draft, args.builder_scripts, args.output_draft))):
        if not all((value is not None for value in (args.draft, args.builder_scripts, args.output_draft))):
            parser.error('REDACTED_1236')
        result = apply_capcut_material_operations(json.loads(args.draft.read_text(encoding='utf-8-sig')), operations, builder_scripts_dir=args.builder_scripts)
        args.output_draft.parent.mkdir(parents=True, exist_ok=True)
        args.output_draft.write_text(json.dumps(result['draft'], ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'operation_count': len(operations)}, ensure_ascii=False))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
