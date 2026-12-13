from __future__ import annotations
from fractions import Fraction
from pathlib import Path
from typing import Any, Iterable

def merged_ranges(ranges: Iterable[tuple[int, int]]) -> list[tuple[int, int]]:
    result: list[tuple[int, int]] = []
    for left, right in sorted(ranges):
        if right <= left:
            continue
        if result and left <= result[-1][1]:
            result[-1] = (result[-1][0], max(right, result[-1][1]))
        else:
            result.append((left, right))
    return result

def uncovered_ranges(left: int, right: int, covers: Iterable[tuple[int, int]]) -> list[tuple[int, int]]:
    result = []
    cursor = left
    for a, b in merged_ranges(covers):
        if b <= cursor or a >= right:
            continue
        if a > cursor:
            result.append((cursor, min(a, right)))
        cursor = max(cursor, b)
    if cursor < right:
        result.append((cursor, right))
    return result

def map_boundary(value: int, left: int, right: int, target_left: int, target_right: int) -> int:
    if right <= left or target_right <= target_left:
        raise ValueError('REDACTED_6192')
    return target_left + round(Fraction((value - left) * (target_right - target_left), right - left))

def source_key(row: dict[str, Any], package_root: Path | None=None) -> str:
    raw = str(row.get('source_id') or row.get('source_path') or row.get('path') or row.get('source') or '')
    if not raw:
        raise ValueError('REDACTED_6193')
    if package_root is not None:
        raw = str((package_root / raw).resolve())
    return raw.replace('\\', '/').casefold()

def _plan_spans(plan: dict[str, Any]) -> list[dict[str, Any]]:
    program = plan.get('visual_program')
    if isinstance(program, dict) and isinstance(program.get('spans'), list):
        return [{**row, '_lower': row.get('role') == 'speaker_anchor'} for row in program['spans']]
    rows = []
    cursor = 0
    for node in plan.get('nodes', []):
        node_start = int(node.get('timeline_start_us', cursor))
        duration = int(node.get('voice', {}).get('duration_us', node.get('duration_us', 0)))
        node_end = node_start + duration
        for visual in node.get('visuals', []):
            left = node_start + int(visual.get('offset_us', 0))
            length = visual.get('duration_us')
            if length is None and 'units' in visual:
                rhythm = plan.get('rhythm', {})
                length = round(Fraction(60000000 * visual['units'], 1) / Fraction(str(rhythm['bpm'])) / rhythm['subdivision'])
            length = int(length if length is not None else duration)
            row = {**visual, 'timeline_start_us': left, 'timeline_end_us': left + length, '_lower': visual.get('role') in {'speaker_base', 'aroll'}}
            if 'source_end_us' not in row:
                row['source_end_us'] = int(row['source_start_us']) + round(length * Fraction(str(row.get('playback_rate', 1))))
            rows.append(row)
            node_end = max(node_end, left + length)
        cursor = node_end
    return rows

def visible_source_uses(plan: dict[str, Any], *, package_root: Path | None=None) -> list[dict[str, Any]]:
    spans = _plan_spans(plan)
    covers = [(int(row['timeline_start_us']), int(row['timeline_end_us'])) for row in spans if not row['_lower'] and row.get('coverage_mode', 'full_frame') != 'partial_overlay']
    uses = []
    for index, span in enumerate(spans):
        left, right = (int(span['timeline_start_us']), int(span['timeline_end_us']))
        if right <= left:
            raise ValueError('REDACTED_6194')
        visible = uncovered_ranges(left, right, covers) if span['_lower'] else [(left, right)]
        parts = span.get('canonical_lower_parts') or [span]
        for part in parts:
            a, b = (int(part.get('timeline_start_us', left)), int(part.get('timeline_end_us', right)))
            s, e = (int(part['source_start_us']), int(part['source_end_us']))
            for visible_left, visible_right in visible:
                start, end = (max(a, visible_left), min(b, visible_right))
                if start >= end:
                    continue
                uses.append({'source_id': source_key({**span, **part}, package_root), 'timeline_start_us': start, 'timeline_end_us': end, 'source_start_us': map_boundary(start, a, b, s, e), 'source_end_us': map_boundary(end, a, b, s, e), 'mapping': (a, b, s, e), 'visual_index': index, 'visual_span_id': span.get('visual_span_id'), 'visual_candidate_id': span.get('visual_candidate_id'), 'semantic_anchor_ids': span.get('semantic_anchor_ids', [])})
    return sorted(uses, key=lambda row: (row['timeline_start_us'], row['visual_index']))

def repetition_report(plan: dict[str, Any], *, package_root: Path | None=None) -> dict[str, Any]:
    uses = visible_source_uses(plan, package_root=package_root)
    seen: dict[str, list[tuple[int, int]]] = {}
    repeated = []
    details = []
    for use in uses:
        s, e = (use['source_start_us'], use['source_end_us'])
        a, b, map_s, map_e = use['mapping']
        repeated_here = []
        repeated_source = []
        for previous_start, previous_end in seen.get(use['source_id'], []):
            overlap_start, overlap_end = (max(s, previous_start), min(e, previous_end))
            if overlap_start >= overlap_end:
                continue
            repeated_source.append((overlap_start, overlap_end))
            start = max(use['timeline_start_us'], map_boundary(overlap_start, map_s, map_e, a, b))
            end = min(use['timeline_end_us'], map_boundary(overlap_end, map_s, map_e, a, b))
            if start < end:
                repeated_here.append((start, end))
        if repeated_source:
            repeated.extend(repeated_here)
            details.append({k: v for k, v in use.items() if k != 'mapping'} | {'repeated_timeline_ranges_us': merged_ranges(repeated_here), 'repeated_source_ranges_us': merged_ranges(repeated_source), 'repeated_duration_us': sum((b - a for a, b in merged_ranges(repeated_here)))})
        seen[use['source_id']] = merged_ranges([*seen.get(use['source_id'], []), (s, e)])
    visible_ranges = merged_ranges(((row['timeline_start_us'], row['timeline_end_us']) for row in uses))
    repeated_ranges = merged_ranges(repeated)
    visible_us = sum((b - a for a, b in visible_ranges))
    repeated_us = sum((b - a for a, b in repeated_ranges))
    return {'method': 'repeated_visible_source_time', 'visible_duration_us': visible_us, 'repeated_duration_us': repeated_us, 'repeated_ratio': repeated_us / visible_us if visible_us else 0.0, 'maximum_ratio': 0.0, 'passed': not details, 'repeated_timeline_ranges_us': repeated_ranges, 'repeated_uses': details}

def assert_repetition_budget(plan: dict[str, Any], *, label: str='plan') -> dict[str, Any]:
    try:
        result = repetition_report(plan)
    except (KeyError, TypeError, ZeroDivisionError) as exc:
        raise ValueError(f'{label}REDACTED_6195{exc})') from exc
    if not result['passed']:
        raise ValueError(f"{label}REDACTED_6104{result['maximum_ratio']:REDACTED_6105}REDACTED_257{result['repeated_duration_us']}/{result['visible_duration_us']}REDACTED_6106{result['repeated_timeline_ranges_us']}")
    return result
