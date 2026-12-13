from __future__ import annotations
import argparse
import copy
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import json
import os
import re
import shutil
import sys
import time
import uuid
from _ctypes import COMError
from pathlib import Path
import uiautomation as auto
try:
    from scripts import jianying_ui_operator as jy
    from scripts.jianying.project_control import read_transaction, _tree_state, begin_native_readback, decode_native_json, decode_native_document, record_native_readback_open, record_native_readback_exit, record_native_readback_failure, finish_native_readback
    from scripts.aheng_runtime import inherited_package_operation, package_operation_lease
    from scripts.aheng_render_batch import register_export_and_submit_qa, record_batch_technical_qa
    from scripts.content_package_gate import assert_operation_running, NATIVE_FINISH_CHECKS, _verified_native_finish, NativeFinishRequired, _verified_registered_project, project_for_native_finish, pending_joint_native_finish, pending_native_processing, guard_package, record_native_finish, resolve_current_artifacts, verified_committed_same_session_export
except ModuleNotFoundError:
    import jianying_ui_operator as jy
    from jianying.project_control import read_transaction, _tree_state, begin_native_readback, decode_native_json, decode_native_document, record_native_readback_open, record_native_readback_exit, record_native_readback_failure, finish_native_readback
    from aheng_runtime import inherited_package_operation, package_operation_lease
    from aheng_render_batch import register_export_and_submit_qa, record_batch_technical_qa
    from content_package_gate import assert_operation_running, NATIVE_FINISH_CHECKS, _verified_native_finish, NativeFinishRequired, _verified_registered_project, project_for_native_finish, pending_joint_native_finish, pending_native_processing, guard_package, record_native_finish, resolve_current_artifacts, verified_committed_same_session_export

def main() -> None:
    parser = argparse.ArgumentParser(description='REDACTED_9281')
    parser.add_argument('REDACTED_4620', required=True)
    parser.add_argument('REDACTED_1551', action='append', required=True)
    parser.add_argument('REDACTED_6330', required=True)
    parser.add_argument('REDACTED_4626', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('REDACTED_6332', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('REDACTED_6333', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('REDACTED_9282', type=float, default=2.0, help=argparse.SUPPRESS)
    parser.add_argument('REDACTED_4624', type=float, default=0.1, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.stages_resolved_by_parent and (not inherited_package_operation(args.package)):
        parser.error('REDACTED_9283')
    if args.verified_projects_from_stdin and (not (args.stages_resolved_by_parent and inherited_package_operation(args.package))):
        parser.error('REDACTED_9284')
    verified_projects_by_parent = None
    if args.verified_projects_from_stdin:
        try:
            verified_projects_by_parent = json.loads(sys.stdin.read())
        except json.JSONDecodeError as exc:
            raise RuntimeError(f'REDACTED_9285{exc}') from exc
        if not isinstance(verified_projects_by_parent, dict):
            raise RuntimeError('REDACTED_9286')
    with package_operation_lease(args.package, 'REDACTED_9287'):
        result = run_batch(args.package, args.slot, Path(args.evidence_dir), stages_already_resolved=args.stages_resolved_by_parent, verified_projects_by_parent=verified_projects_by_parent, export_after_finish=args.export_after_finish, export_wait=args.export_wait, duration_tolerance=args.duration_tolerance)
    print(json.dumps(result, ensure_ascii=False, indent=2))

def _normalized_slots(values: list[str]) -> list[str]:
    slots = [value.strip().upper() for value in values if value.strip()]
    if not slots or len(set(slots)) != len(slots):
        raise RuntimeError('REDACTED_9288')
    return slots

def _close_home_for_index_update(package: str, draft: Path, evidence: Path) -> None:
    running = jy._jianying_is_running()
    if running is False:
        return
    if running is not True:
        raise RuntimeError('REDACTED_9289')
    try:
        jy.get_window(activate=False)
    except RuntimeError as exc:
        if 'REDACTED_9290' not in str(exc):
            raise
        if jy._jianying_draft_lock_proof(draft)['open_draft_locks']:
            raise RuntimeError('REDACTED_9291') from exc
        return
    jy._close_idle_home(draft, evidence / 'REDACTED_9292', timeout=30)

def _registered_materialization_recovery(registered: dict | None, draft: Path) -> bool:
    if not isinstance(registered, dict):
        return False
    transaction = registered.get('transaction')
    if not isinstance(transaction, dict):
        return False
    directory = Path(str(transaction.get('path', ''))).expanduser().resolve()
    manifest_path = directory / 'manifest.json'
    if not manifest_path.is_file():
        return False
    try:
        manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False
    return bool(isinstance(manifest, dict) and manifest.get('status') == 'committed' and (manifest.get('label') == 'REDACTED_9293') and (manifest.get('REDACTED_9294') is True) and (manifest.get('transaction_id') == transaction.get('transaction_id')) and (Path(str(manifest.get('draft_dir', ''))).expanduser().resolve() == draft.resolve()) and str(manifest.get('source_transaction_id') or '').strip())

def _generated_draft_index(draft: Path, *, recovered_materialization: bool=False) -> tuple[dict, str, bool]:
    info = json.loads((draft / 'draft_info.json').read_text(encoding='utf-8-sig'))
    draft_id = str(info.get('id') or '').strip()
    if not draft_id:
        raise RuntimeError(f'REDACTED_9295{draft}')
    meta = decode_native_json((draft / 'draft_meta_info.json').read_bytes())
    if isinstance(meta, dict) and str(meta.get('draft_id') or '').casefold() != draft_id.casefold():
        project_id = str(meta.get('draft_id') or '').strip()
        if not project_id or jy._draft_needs_native_materialization(draft) or meta.get('draft_name') != draft.name or (not meta.get('draft_fold_path')) or (Path(meta['draft_fold_path']).resolve() != draft):
            raise RuntimeError(f'REDACTED_9296{draft.name}')
        native = decode_native_document((draft / 'draft_content.json').read_bytes())
        timelines = json.loads((draft / 'Timelines' / 'project.json').read_text(encoding='utf-8-sig'))
        if str(native.get('id') or '').casefold() != draft_id.casefold() or str(timelines.get('main_timeline_id') or '').casefold() != draft_id.casefold():
            raise RuntimeError(f'REDACTED_9297{draft.name}')
        draft_id = project_id
    root_value = json.loads((draft.parent / 'root_meta_info.json').read_text(encoding='utf-8-sig'))
    entries = root_value.get('all_draft_store')
    if not isinstance(entries, list):
        raise RuntimeError('REDACTED_9298')
    exact_current_identity = any((isinstance(row, dict) and str(row.get('draft_name', '')) == draft.name and bool(str(row.get('draft_fold_path') or '').strip()) and (Path(str(row.get('draft_fold_path'))).resolve() == draft) and (str(row.get('draft_id') or '').casefold() == draft_id.casefold()) for row in entries))
    matched = []
    for row in entries:
        if not isinstance(row, dict):
            continue
        path_text = str(row.get('draft_fold_path') or '').strip()
        same_path = bool(path_text) and Path(path_text).resolve() == draft
        same_name = str(row.get('draft_name', '')) == draft.name
        same_id = str(row.get('draft_id') or '').casefold() == draft_id.casefold()
        if same_name or same_path or same_id:
            pending_placeholder = same_name and same_path and (not same_id) and (isinstance(meta, dict) and jy._draft_needs_native_materialization(draft) or recovered_materialization or exact_current_identity)
            if not (same_name and same_path and (same_id or pending_placeholder)):
                raise RuntimeError(f'REDACTED_9299{draft.name}')
            matched.append(row)
    if len(matched) > 1:
        resolved_paths = {Path(str(row.get('draft_fold_path', ''))).resolve() for row in matched if str(row.get('draft_fold_path', '')).strip()}
        exact_id_rows = [row for row in matched if str(row.get('draft_id') or '').casefold() == draft_id.casefold()]
        if resolved_paths != {draft} or len(exact_id_rows) != 1:
            raise RuntimeError(f'REDACTED_9300{draft.name}')
    indexed = bool(matched) and str(matched[0].get('draft_id') or '').casefold() == draft_id.casefold()
    if len(matched) > 1:
        indexed = any((str(row.get('draft_id') or '').casefold() == draft_id.casefold() for row in matched))
    return (root_value, draft_id, indexed)

def _index_generated_draft(draft: Path, *, recovered_materialization: bool=False) -> bool:
    root_index = draft.parent / 'root_meta_info.json'
    meta_path = draft / 'draft_meta_info.json'
    content_path = draft / 'draft_content.json'
    if not root_index.is_file() or not meta_path.is_file() or (not content_path.is_file()):
        raise RuntimeError(f'REDACTED_9301{draft}')
    root_value, draft_id, indexed = _generated_draft_index(draft, recovered_materialization=recovered_materialization)
    entries = root_value['all_draft_store']
    if indexed:
        return False
    base_name = re.sub('REDACTED_9302', '', draft.name, flags=re.IGNORECASE)
    siblings = [row for row in entries if isinstance(row, dict) and re.sub('REDACTED_9302', '', str(row.get('draft_name', '')), flags=re.IGNORECASE) == base_name]
    templates = siblings or [row for row in entries if isinstance(row, dict) and int(row.get('tm_draft_removed', 0)) == 0]
    if not templates:
        raise RuntimeError(f'REDACTED_9303{draft.name}')
    template = max(templates, key=lambda row: int(row.get('tm_draft_modified', 0)))
    try:
        meta = json.loads(meta_path.read_text(encoding='utf-8-sig'))
    except (UnicodeError, json.JSONDecodeError):
        if not recovered_materialization:
            raise
        meta = None
    if meta is not None and (not isinstance(meta, dict)):
        raise RuntimeError(f'REDACTED_9304{draft.name}')
    root_posix = draft.parent.as_posix()
    draft_posix = draft.as_posix()
    entry = copy.deepcopy(template)

    def metadata_value(meta_key: str, row_key: str) -> int:
        if isinstance(meta, dict) and meta.get(meta_key) is not None:
            return int(meta[meta_key])
        exact_rows = [row for row in entries if isinstance(row, dict) and row.get('draft_name') == draft.name and (Path(str(row.get('draft_fold_path', ''))).resolve() == draft.resolve())]
        if recovered_materialization and len(exact_rows) == 1 and (exact_rows[0].get(row_key) is not None):
            return int(exact_rows[0][row_key])
        raise RuntimeError(f'REDACTED_9305{meta_key}: {draft.name}')
    entry.update({'draft_cover': draft_posix + 'REDACTED_9306', 'draft_fold_path': draft_posix, 'draft_id': draft_id, 'draft_json_file': draft_posix + 'REDACTED_9307', 'draft_name': draft.name, 'draft_root_path': root_posix, 'draft_timeline_materials_size': metadata_value('draft_timeline_materials_size_', 'draft_timeline_materials_size'), 'tm_draft_create': metadata_value('tm_draft_create', 'tm_draft_create'), 'tm_draft_modified': metadata_value('tm_draft_modified', 'tm_draft_modified'), 'tm_draft_removed': 0, 'tm_duration': metadata_value('tm_duration', 'tm_duration')})
    root_value['all_draft_store'] = [entry, *(row for row in entries if not (isinstance(row, dict) and str(row.get('draft_name', '')) == draft.name and (Path(str(row.get('draft_fold_path', ''))).resolve() == draft)))]
    temporary = root_index.with_name(root_index.name + f'REDACTED_9308{uuid.uuid4().hex}REDACTED_927')
    temporary.write_text(json.dumps(root_value, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    os.replace(temporary, root_index)
    return True

def _prepare_generated_draft_index(package: str, slot: str, draft: Path, evidence: Path, *, verified_registered: dict | None=None) -> bool:
    registered = verified_registered or _verified_registered_project(guard_package(package, 'render'), slot)
    if Path(registered['path']).resolve() != draft:
        raise RuntimeError('REDACTED_9309')
    recovered_materialization = _registered_materialization_recovery(registered, draft)
    content_path = draft / 'draft_content.json'
    _root_value, _draft_id, indexed = _generated_draft_index(draft, recovered_materialization=recovered_materialization)
    if content_path.is_file() and indexed:
        return False
    _close_home_for_index_update(package, draft, evidence)
    if not content_path.is_file():
        transaction = jy.begin_external_edit(draft, history_root=Path(registered['transaction']['path']).resolve().parents[1], label=f'REDACTED_8607{slot.lower()}')
        try:
            shutil.copy2(draft / 'draft_info.json', content_path)
            committed = jy.finish_external_edit(transaction.directory)
            jy.register_jianying_project(package, slot, draft, transaction_dir=committed.directory)
        except Exception:
            jy.rollback_transaction(transaction.directory)
            raise
    _index_generated_draft(draft, recovered_materialization=recovered_materialization)
    return True

def _complete_short_original_clip_rows(detected_rows: list[dict], original_segments: list[dict]) -> list[dict]:
    indexed: dict[int, dict] = {}
    for row in detected_rows:
        match = re.search('REDACTED_9310', row['text'].casefold())
        if match:
            index = int(match.group(1))
            if index in indexed or index >= len(original_segments):
                return detected_rows
            indexed[index] = row
    missing = [index for index in range(len(original_segments)) if index not in indexed]
    if not missing:
        return [indexed[index] for index in range(len(original_segments))]
    if len(indexed) < 2:
        return detected_rows
    anchors = sorted(indexed.items())
    first_index, first_row = anchors[0]
    last_index, last_row = anchors[-1]
    first_start = int(original_segments[first_index]['timeline_start_us'])
    last_start = int(original_segments[last_index]['timeline_start_us'])
    if last_start <= first_start:
        return detected_rows
    first_x = int(first_row['REDACTED_8904'][0])
    last_x = int(last_row['REDACTED_8904'][0])
    pixels_per_us = (last_x - first_x) / (last_start - first_start)
    if pixels_per_us <= 0:
        return detected_rows
    y_centers = sorted((round((row['REDACTED_8904'][1] + row['REDACTED_8904'][3]) / 2) for row in indexed.values()))
    y = y_centers[len(y_centers) // 2]
    for index in missing:
        segment = original_segments[index]
        start = int(segment['timeline_start_us'])
        end = int(segment['timeline_end_us'])
        if end <= start:
            return detected_rows
        left_x = round(first_x + (start - first_start) * pixels_per_us)
        right_x = round(first_x + (end - first_start) * pixels_per_us)
        if not 150 <= left_x < right_x <= 1900:
            return detected_rows
        midpoint = start + (end - start) // 2
        x = round(first_x + (midpoint - first_start) * pixels_per_us)
        indexed[index] = {'text': f'voice_{index:03d}', 'confidence': 1.0, 'REDACTED_8904': [x - 1, y - 1, x + 1, y + 1], 'inferred_from_timeline': True}
    return [indexed[index] for index in range(len(original_segments))]

def _locate_original_clips_from_timeline(timeline_rows: list[dict], original_segments: list[dict]) -> list[dict]:
    ruler = _timeline_ruler(timeline_rows)
    if ruler is None:
        return []
    zero_x, pixels_per_second = ruler
    ruler_bottom = max((row['REDACTED_8904'][3] for row in timeline_rows if _timeline_tick(row) is not None))
    voice_centers = [(row['REDACTED_8904'][1] + row['REDACTED_8904'][3]) / 2 for row in timeline_rows if row['REDACTED_8904'][1] >= ruler_bottom and ('original' in str(row.get('text', '')).casefold() or re.search('REDACTED_9311', str(row.get('text', '')).casefold()) or re.search('REDACTED_9312', str(row.get('text', '')).casefold()))]
    if not voice_centers:
        return []
    voice_centers.sort()
    voice_y = voice_centers[len(voice_centers) // 2]
    located: list[dict] = []
    for index, segment in enumerate(original_segments):
        start = int(segment.get('timeline_start_us', -1))
        end = int(segment.get('timeline_end_us', -1))
        if start < 0 or end <= start:
            return []
        midpoint_seconds = (start + end) / 2 / 1000000
        center_x = zero_x + midpoint_seconds * pixels_per_second
        located.append({'text': f'planned_voice_{index:03}', 'confidence': 1.0, 'REDACTED_8904': [round(center_x - 4), round(voice_y - 5), round(center_x + 4), round(voice_y + 5)], 'location_method': 'fit_to_view_timeline_ruler'})
    return located

def _original_clip_rows(timeline_rows: list[dict], original_segments: list[dict]) -> list[dict]:
    if any((segment.get('expression_split') for segment in original_segments)):
        return _locate_original_clips_from_timeline(timeline_rows, original_segments)
    detected_originals = [row for row in timeline_rows if re.search('REDACTED_9313', str(row.get('text', '')).casefold()) or (int(row.get('REDACTED_8904', [0, 0, 0, 0])[1]) >= 700 and re.search('REDACTED_9314', str(row.get('text', '')).casefold()))]
    legacy_tts = [row for row in timeline_rows if re.search('REDACTED_9315', str(row.get('text', '')).casefold())]
    detected = sorted(detected_originals or legacy_tts, key=lambda row: (row['REDACTED_8904'][1], row['REDACTED_8904'][0]))
    located = _complete_short_original_clip_rows(detected, original_segments)
    merged_original_and_tts_label = any((re.search('REDACTED_9316', text) for row in detected for text in (str(row.get('text', '')).casefold(),)))
    if merged_original_and_tts_label or len(located) != len(original_segments):
        located = _locate_original_clips_from_timeline(timeline_rows, original_segments)
    return located

def _capture_stable_original_clip_rows(rect, evidence: Path, original_segments: list[dict], initial_rows: list[dict], *, attempts: int=4) -> list[dict]:
    previous = _original_clip_rows(initial_rows, original_segments)
    previous_geometry = [tuple(row['REDACTED_8904']) for row in previous] if len(previous) == len(original_segments) else None
    for attempt in range(attempts):
        time.sleep(0.35)
        frame = evidence / f'REDACTED_9317{attempt + 1}REDACTED_1010'
        jy.screenshot(rect, frame)
        current = _original_clip_rows(jy._ocr_rows(frame), original_segments)
        if len(current) != len(original_segments):
            previous_geometry = None
            continue
        geometry = [tuple(row['REDACTED_8904']) for row in current]
        if previous_geometry is not None and all((abs(current_value - previous_value) <= 2 for current_rect, previous_rect in zip(geometry, previous_geometry) for current_value, previous_value in zip(current_rect, previous_rect))):
            return current
        previous_geometry = geometry
    raise RuntimeError('REDACTED_9318')
_DRAFT_WRITABLE_COLOR_CONTROLS = {'brightness', 'contrast', 'highlights', 'shadows', 'temperature', 'tint', 'saturation', 'sharpen', 'vignette', 'grain'}
_NATIVE_COLOR_LABELS = {'exposure': ('REDACTED_3303',), 'highlights': ('REDACTED_9319',), 'shadows': ('REDACTED_9320',), 'temperature': ('REDACTED_3302',), 'tint': ('REDACTED_3301',), 'fade': ('REDACTED_9321',), 'sharpen': ('REDACTED_9322',), 'vignette': ('REDACTED_6984',), 'grain': ('REDACTED_9323',)}

def _planned_native_color_controls(plan: dict) -> dict[str, float]:
    grades = []
    for span in plan.get('visual_program', {}).get('spans', []):
        if not isinstance(span, dict):
            continue
        grade = span.get('color_grade')
        if isinstance(grade, dict) and isinstance(grade.get('adjustments'), dict):
            grades.append(grade['adjustments'])
    if not grades:
        raise RuntimeError('REDACTED_9324')
    native_rows = [{name: float(row.get(name, 0)) for name in _NATIVE_COLOR_LABELS if name not in _DRAFT_WRITABLE_COLOR_CONTROLS} for row in grades]
    if any((row != native_rows[0] for row in native_rows[1:])):
        raise RuntimeError('REDACTED_9325')
    return {name: value for name, value in native_rows[0].items() if value != 0}

def _native_voice_control_segments(plan: dict, *, frame_realization=None) -> list[dict]:
    originals = [segment for segment in plan.get('audio_program', {}).get('segments', []) if segment.get('mode') == 'original']
    if not plan.get('packaging', {}).get('performance'):
        return originals
    try:
        from scripts.jianying.plan_builder import reiyo_voice_effect_intervals
    except ImportError:
        from jianying.plan_builder import reiyo_voice_effect_intervals
    projected = []
    clock = None
    if frame_realization is not None:
        try:
            from scripts.jianying.reiyo_frame_clock import FrameClock
        except ImportError:
            from jianying.reiyo_frame_clock import FrameClock
        clock = FrameClock(frame_realization['fps'], frame_realization.get('frame_extensions', ()))
    for segment in originals:
        intervals = reiyo_voice_effect_intervals(plan, int(segment['timeline_start_us']), int(segment['timeline_end_us']))
        for interval in intervals:
            start = clock.at(interval['start_us']) if clock else interval['start_us']
            end = clock.at(interval['end_us']) if clock else interval['end_us']
            if end <= start:
                raise RuntimeError('REDACTED_9326')
            projected.append({**segment, 'timeline_start_us': start, 'timeline_end_us': end, 'expression_split': len(intervals) > 1})
    return projected

def _timeline_tick(row: dict) -> int | None:
    ruler_y = (int(row['REDACTED_8904'][1]) + int(row['REDACTED_8904'][3])) / 2
    if not 560 <= ruler_y <= 650:
        return None
    match = re.fullmatch('REDACTED_9327', str(row.get('text', '')).strip())
    return int(match.group(1)) if match else None

def _timeline_ruler(timeline_rows: list[dict]) -> tuple[float, float] | None:
    points = [(float(seconds), float(row['REDACTED_8904'][0])) for row in timeline_rows if (seconds := _timeline_tick(row))]
    if len(points) < 2:
        return None
    first_seconds, first_x = min(points)
    last_seconds, last_x = max(points)
    if last_seconds <= first_seconds or last_x <= first_x:
        return None
    pixels_per_second = (last_x - first_x) / (last_seconds - first_seconds)
    return (first_x - first_seconds * pixels_per_second, pixels_per_second)

def _locate_visual_clips_from_timeline(timeline_rows: list[dict], visual_spans: list[dict], *, visual_layout: str) -> list[dict]:
    ruler = _timeline_ruler(timeline_rows)
    if ruler is None:
        return []
    zero_x, pixels_per_second = ruler
    track_y: dict[str, float] = {}
    for role, marker in (('a', 'REDACTED_9328'), ('b', 'REDACTED_9329')):
        matches = [row for row in timeline_rows if marker in str(row.get('text', '')).casefold().replace('REDACTED_449', '-')]
        if matches:
            row = min(matches, key=lambda item: int(item['REDACTED_8904'][0]))
            track_y[role] = (row['REDACTED_8904'][1] + row['REDACTED_8904'][3]) / 2
    if 'a' not in track_y:
        ruler_centers = [(row['REDACTED_8904'][1] + row['REDACTED_8904'][3]) / 2 for row in timeline_rows if re.fullmatch('REDACTED_9330', str(row.get('text', '')).strip()) and 580 <= (row['REDACTED_8904'][1] + row['REDACTED_8904'][3]) / 2 <= 650]
        ruler_y = max(ruler_centers) if ruler_centers else 630.0
        audio_centers = [(row['REDACTED_8904'][1] + row['REDACTED_8904'][3]) / 2 for row in timeline_rows if (row['REDACTED_8904'][1] + row['REDACTED_8904'][3]) / 2 > ruler_y and re.search('REDACTED_9331', str(row.get('text', '')).casefold())]
        audio_y = min(audio_centers) if audio_centers else 845.0
        visual_top = ruler_y + 8
        visual_bottom = audio_y - 15
        centers = sorted(((row['REDACTED_8904'][1] + row['REDACTED_8904'][3]) / 2 for row in timeline_rows if visual_top <= (row['REDACTED_8904'][1] + row['REDACTED_8904'][3]) / 2 <= visual_bottom and re.search('REDACTED_9332', str(row.get('text', '')).casefold())))
        clusters: list[list[float]] = []
        for center in centers:
            if clusters and abs(center - sum(clusters[-1]) / len(clusters[-1])) <= 12:
                clusters[-1].append(center)
            else:
                clusters.append([center])
        visible_tracks = sorted(((sum(cluster) / len(cluster), len(cluster)) for cluster in clusters if len(cluster) >= 2), key=lambda item: item[0])
        if visual_layout == 'single_track' and visible_tracks:
            track_y['a'] = max(visible_tracks, key=lambda item: item[1])[0]
        elif len(visible_tracks) >= 2:
            track_y['b'] = visible_tracks[0][0]
            track_y['a'] = visible_tracks[1][0]
        elif len(visible_tracks) == 1:
            visible_y = visible_tracks[0][0]
            lane_gap = max(18.0, min(40.0, (audio_y - ruler_y) / 5.0))
            if visible_y - ruler_y < (audio_y - visible_y) * 0.45:
                track_y['b'] = visible_y
                track_y['a'] = min(audio_y - 18.0, visible_y + lane_gap * 2.0)
            else:
                track_y['a'] = visible_y
                track_y['b'] = max(ruler_y + 12.0, visible_y - lane_gap)
    if 'a' not in track_y:
        return []
    located: list[dict] = []
    for index, span in enumerate(visual_spans):
        start = int(span.get('timeline_start_us', -1))
        end = int(span.get('timeline_end_us', -1))
        if start < 0 or end <= start:
            return []
        purpose = str(span.get('visual_purpose', span.get('role', ''))).casefold()
        role = 'a' if visual_layout == 'single_track' or purpose in {'speaker', 'speaker_anchor', 'REDACTED_9328', 'aroll'} else 'b'
        if role not in track_y:
            return []
        center_x = zero_x + (start + end) / 2000000 * pixels_per_second
        located.append({'text': f'planned_visual_{index:03d}', 'REDACTED_8904': [round(center_x - 3), round(track_y[role] - 4), round(center_x + 3), round(track_y[role] + 4)]})
    return located

def _select_rows(rect, rows: list[dict], *, expected_draft: Path) -> None:
    if not rows:
        raise RuntimeError('REDACTED_9333')
    coordinates = lambda value: tuple((int(getattr(value, name)) for name in ('left', 'top', 'right', 'bottom')))
    for attempt in range(2):
        window, current_rect = jy.get_window()
        if coordinates(current_rect) != coordinates(rect):
            raise RuntimeError('REDACTED_9334')
        hwnd = int(window.NativeWindowHandle or 0) if window is not None else int(jy._native_click_user32().GetForegroundWindow() or 0)
        if not hwnd or not jy._jianying_draft_lock_proof(expected_draft).get('matched'):
            raise RuntimeError('REDACTED_9335')
        control_down = False
        try:
            for index, row in enumerate(rows):
                left, top, right, bottom = row['REDACTED_8904']
                x, y = jy.point(rect, round((left + right) / 2), round((top + bottom) / 2))
                jy._native_screen_click(x, y, expected_hwnd=hwnd)
                if index == 0:
                    auto.PressKey(auto.Keys.VK_CONTROL)
                    control_down = True
            return
        except RuntimeError as exc:
            if 'REDACTED_9336' not in str(exc) or attempt >= 1:
                raise
        finally:
            if control_down:
                auto.ReleaseKey(auto.Keys.VK_CONTROL)

def _basic_audio_inspector_tab(rows: list[dict], width: int, height: int) -> dict:
    inspector_rows = [row for row in rows if int(row['REDACTED_8904'][0]) >= width * 0.65 and int(row['REDACTED_8904'][3]) < height * 0.15]
    matches = [row for row in inspector_rows if str(row.get('text', '')).strip() == 'REDACTED_9337']
    audio_tabs = [row for row in inspector_rows if str(row.get('text', '')).strip() in {'REDACTED_9338', 'REDACTED_9339', 'REDACTED_9340'}]
    if audio_tabs:
        matches = [row for row in matches if any((row['REDACTED_8904'][2] < tab['REDACTED_8904'][0] and min(row['REDACTED_8904'][3], tab['REDACTED_8904'][3]) > max(row['REDACTED_8904'][1], tab['REDACTED_8904'][1]) for tab in audio_tabs))]
        if not matches:
            panel_rows = [row for row in rows if int(row['REDACTED_8904'][0]) >= width * 0.65 and int(row['REDACTED_8904'][3]) < height * 0.65]
            section_headers = [row for row in panel_rows if str(row.get('text', '')).strip() == 'REDACTED_9337' and int(row['REDACTED_8904'][1]) > max((int(tab['REDACTED_8904'][3]) for tab in audio_tabs))]
            control_labels = {str(row.get('text', '')).strip() for row in panel_rows}
            basic_controls_visible = 'REDACTED_9341' in control_labels and bool(control_labels.intersection({'REDACTED_2852', 'REDACTED_9342', 'REDACTED_2851', 'REDACTED_9343', 'REDACTED_9344', 'REDACTED_9345'}))
            if len(section_headers) == 1 and basic_controls_visible:
                return {**section_headers[0], 'basic_panel_already_active': True}
    if len(matches) != 1:
        raise RuntimeError(f'REDACTED_9346{matches}')
    return matches[0]

def _find_color_control(rows: list[dict], labels: tuple[str, ...]) -> tuple[dict, dict] | None:
    label_rows = [row for row in rows if str(row.get('text', '')).strip() in labels]
    if len(label_rows) != 1:
        return None
    label = label_rows[0]
    center_y = (label['REDACTED_8904'][1] + label['REDACTED_8904'][3]) / 2
    values = [row for row in rows if re.fullmatch('REDACTED_9347', str(row.get('text', '')).strip()) and row['REDACTED_8904'][0] > label['REDACTED_8904'][2] and (abs((row['REDACTED_8904'][1] + row['REDACTED_8904'][3]) / 2 - center_y) <= 12)]
    if not values:
        return None
    return (label, min(values, key=lambda row: row['REDACTED_8904'][0]))

def _apply_native_color_controls(rect, controls: dict[str, float], evidence: Path, *, read_only=False) -> dict[str, float]:
    if not controls:
        return {}
    tab_frame = evidence / 'native-color-tab-before.png'
    jy.screenshot(rect, tab_frame)
    tab_rows = jy._ocr_rows(tab_frame)
    tabs = [row for row in tab_rows if str(row.get('text', '')).strip() in {'REDACTED_9348', 'REDACTED_9349'} and int(row['REDACTED_8904'][0]) >= 1200]
    if len(tabs) != 1:
        raise RuntimeError(f'REDACTED_9350{tabs}')
    left, top, right, bottom = tabs[0]['REDACTED_8904']
    jy._native_screen_click(*jy.point(rect, round((left + right) / 2), round((top + bottom) / 2)))
    time.sleep(1)
    applied: dict[str, float] = {}
    for name, value in controls.items():
        match = None
        for attempt in range(8):
            frame = evidence / f'REDACTED_9351{name}-{attempt}REDACTED_1010'
            jy.screenshot(rect, frame)
            match = _find_color_control(jy._ocr_rows(frame), _NATIVE_COLOR_LABELS[name])
            if match is not None:
                break
            scroll_x, scroll_y = jy.point(rect, 1740, 500)
            auto.MoveTo(scroll_x, scroll_y)
            auto.WheelDown(4)
            time.sleep(0.35)
        if match is None:
            raise RuntimeError(f'REDACTED_9352{name}')
        label_row, value_row = match
        target = round(value)
        if abs(target - value) > 1e-06:
            raise RuntimeError(f'REDACTED_9353{name}={value}')
        if read_only:
            if float(str(value_row['text']).strip()) != value:
                raise RuntimeError(f'REDACTED_9354{name}={value}')
            applied[name] = value
            continue
        center_y = round((label_row['REDACTED_8904'][1] + label_row['REDACTED_8904'][3]) / 2)
        target_x = 1436 + round(target * 3.45) if name == 'sharpen' else 1606 + round(target * 3.5)
        jy._native_screen_click(*jy.point(rect, target_x, center_y))
        time.sleep(0.5)
        verify = evidence / f'REDACTED_9351{name}-applied.png'
        jy.screenshot(rect, verify)
        verified = _find_color_control(jy._ocr_rows(verify), _NATIVE_COLOR_LABELS[name])
        if verified is None or float(str(verified[1]['text']).strip()) != value:
            raise RuntimeError(f'REDACTED_9355{name}={value}')
        applied[name] = value
    return applied

def finish_slot(*args, **kwargs) -> dict:
    with jy.jianying_producer_budget(jy.JIANYING_SLOT_SECONDS - jy.JIANYING_EXIT_SECONDS):
        return _finish_slot(*args, **kwargs)

def _finish_slot(package: str, slot: str, evidence: Path, *, keep_open: bool, verified_registered: dict | None=None, draft_index_prepared: bool=False, export_after_finish: bool=False, export_wait: float=2.0, duration_tolerance: float=0.1) -> dict:
    active = guard_package(package, 'render')
    pending_processing = pending_native_processing(active, slot)
    pending_joint = pending_joint_native_finish(active, slot)
    registered = active.get('evidence', {}).get('jianying_projects', {}).get(slot)
    if not isinstance(registered, dict):
        raise RuntimeError(f'REDACTED_1433{slot}REDACTED_9356')
    if isinstance(verified_registered, dict) and verified_registered != registered:
        raise RuntimeError(f'REDACTED_1433{slot}REDACTED_9357')
    verified_registered = verified_registered if isinstance(verified_registered, dict) else project_for_native_finish(active, slot)
    draft = Path(str(registered['path'])).resolve()
    plan_path = Path(str(registered['plan']['path'])).resolve()
    plan = json.loads(plan_path.read_text(encoding='utf-8-sig'))
    project_name = str(plan['project']['name'])
    if draft.name != project_name:
        raise RuntimeError('REDACTED_9358')
    existing_finish = None
    try:
        existing_finish = _verified_native_finish(active, slot, verified_project=verified_registered)
    except NativeFinishRequired:
        pass
    if existing_finish is not None:
        return {'ok': True, 'slot': slot, 'project': project_name, 'reused': True, 'checks': copy.deepcopy(existing_finish['checks']), 'readiness': {'required': False, 'reason': 'current_native_finish_verified'}}
    evidence = evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    phase_started = time.perf_counter()
    phase_timings = []

    def mark_phase(name):
        nonlocal phase_started
        now = time.perf_counter()
        phase_timings.append({'phase': name, 'elapsed_seconds': round(now - phase_started, 3)})
        phase_started = now
    if not draft_index_prepared and pending_joint is None:
        _prepare_generated_draft_index(package, slot, draft, evidence, verified_registered=verified_registered)
    planned_color_controls = _planned_native_color_controls(plan)
    voice_segments = [segment for segment in plan.get('audio_program', {}).get('segments', []) if segment.get('mode') in {'original', 'tts'}]
    frame_realization = None
    if plan.get('packaging', {}).get('performance'):
        try:
            from scripts.jianying.reiyo_frame_clock import frame_realization_for_build
        except ImportError:
            from jianying.reiyo_frame_clock import frame_realization_for_build
        frame_realization = frame_realization_for_build(verified_registered)
    original_voice_segments = _native_voice_control_segments(plan, frame_realization=frame_realization)
    original_segment_count = len(original_voice_segments)
    needs_materialization = not jy._draft_has_complete_native_tree(draft)
    if not needs_materialization and (not planned_color_controls) and (not voice_segments) and (pending_joint is None) and (pending_processing is None):
        checks = {'configured_native_color_controls_applied': True, 'project_saved_and_reregistered': True, 'original_voice_intelligent_noise_reduction_applied': False, 'original_voice_enhancement_applied': False}
        record_native_finish(package, slot, checks, 'REDACTED_9359', no_original_voice=True, project_verified_by_current_operation=True)
        return {'ok': True, 'slot': slot, 'project': project_name, 'original_segments': 0, 'voice_segments': 0, 'native_color_controls': {}, 'transaction': str(guard_package(package, 'render')['evidence']['jianying_projects'][slot]['transaction']['path']), 'readiness': {'required': False, 'reason': 'no_native_controls'}}
    inline_export_contract = None
    if export_after_finish and (pending_joint is None or pending_processing is not None):
        inline_export_contract = jy._plan_export_contract(plan_path, guard_package(package, 'render'), stages_already_resolved=True, allow_pending_native_finish=True)
        inline_export_contract.pop('_native_finish_before', None)
        inline_export_contract.pop('_registered_project_before', None)
        inline_export_contract.pop('_plan_identity', None)
        inline_export_contract.pop('_build_result_identity', None)
    transaction = read_transaction(pending_joint) if pending_joint is not None else jy.begin_external_edit(draft, history_root=Path(registered['transaction']['path']).resolve().parents[1], label=f'REDACTED_8585{slot.lower()}' if needs_materialization else 'REDACTED_8584' if inline_export_contract is not None else f'REDACTED_2900{slot.lower()}')
    recovering_committed = pending_joint is not None and transaction.manifest.get('status') == 'committed'
    recovered_same_session_export = None
    if recovering_committed:
        recovered_same_session_export = verified_committed_same_session_export(active, slot, verified_project=verified_registered)
        transaction = begin_native_readback(transaction.directory, owner_exit_paths=[evidence / kind / 'registered_owner_before_exit.json' for kind in ('REDACTED_9360', 'REDACTED_9361')])
    owner_evidence = transaction.directory if recovering_committed else evidence
    owner_released = False
    native_processing_unconfirmed = pending_processing is not None
    native_controls_started = False
    native_controls_saved = False
    export_state: dict = {}
    inline_export_result = None
    committed = None
    actual_controls = {}
    applied_color_controls = {}
    no_original_voice = not bool(original_voice_segments)
    mark_phase('prepare_registered_input_and_transaction')
    try:
        if pending_joint is not None:
            proof = jy._jianying_draft_lock_proof(draft)
            if proof.get('open_draft_locks') and (not proof.get('matched')):
                raise NativeVoiceProcessingPending(draft, evidence, {}, 'REDACTED_9362')
            if proof.get('matched'):
                window, _rect = jy.get_window(activate=False)
                hwnd = int(window.NativeWindowHandle or 0) if window is not None else 0
                if not hwnd or int(jy.ctypes.windll.user32.GetForegroundWindow() or 0) != hwnd:
                    recovered_failed_export = pending_processing is None and hwnd and jy._release_failed_export_before_native_readback(draft, hwnd, evidence)
                    if not recovered_failed_export:
                        raise NativeVoiceProcessingPending(draft, evidence, {}, 'REDACTED_9363')
        jy._ensure_jianying_window(timeout=45)
        opened = jy._open_project_exact(project_name, evidence / 'REDACTED_5020', timeout=60, draft_path=draft)
        if not opened.get('draft_lock_proof', {}).get('matched'):
            raise RuntimeError('REDACTED_9364')
        if recovering_committed:
            record_native_readback_open(transaction.directory, opened)
        readiness = {key: opened[key] for key in ('draft_lock_proof', 'project_verification', 'opened_screenshot', 'REDACTED_9365') if key in opened}
        readiness['source'] = 'same_exact_open_observation'
        _, rect = jy.get_window()
        mark_phase('open_and_materialize_once')
        if planned_color_controls:
            jy._native_screen_click(*jy.point(rect, 1572, 597))
            time.sleep(1)
            color_timeline_frame = evidence / 'REDACTED_9366'
            jy.screenshot(rect, color_timeline_frame)
            visual_spans = [row for row in plan.get('visual_program', {}).get('spans', []) if isinstance(row, dict)]
            visual_clip_rows = _locate_visual_clips_from_timeline(jy._ocr_rows(color_timeline_frame), visual_spans, visual_layout=str(plan.get('project', {}).get('visual_layout', 'dual_track')))
            if len(visual_clip_rows) != len(visual_spans):
                raise RuntimeError(f'REDACTED_9367{len(visual_spans)}REDACTED_9368{len(visual_clip_rows)}')
            _select_rows(rect, visual_clip_rows, expected_draft=draft)
            time.sleep(1)
            native_controls_started = True
            applied_color_controls = _apply_native_color_controls(rect, planned_color_controls, evidence, read_only=pending_joint is not None and pending_processing is None)
            if applied_color_controls != planned_color_controls:
                raise RuntimeError('REDACTED_9369')
        if not original_voice_segments:
            no_original_voice = True
        else:
            no_original_voice = False
            native_processing_unconfirmed = True
            jy._native_screen_click(*jy.point(rect, 1572, 597))
            time.sleep(1)
            timeline_frame = evidence / 'voices-before-selection.png'
            jy.screenshot(rect, timeline_frame)
            timeline_rows = jy._ocr_rows(timeline_frame)
            original_clip_rows = _capture_stable_original_clip_rows(rect, evidence, original_voice_segments, timeline_rows)
            if len(original_clip_rows) != len(original_voice_segments):
                raise RuntimeError(f'REDACTED_9370{len(original_voice_segments)}REDACTED_9368{original_clip_rows}')
            _select_rows(rect, original_clip_rows, expected_draft=draft)
            inspector_frame = evidence / 'REDACTED_9371'
            jy.screenshot(rect, inspector_frame)
            width = rect.right - rect.left
            height = rect.bottom - rect.top
            basic_tab = _basic_audio_inspector_tab(jy._ocr_rows(inspector_frame), width, height)
            if not basic_tab.get('basic_panel_already_active'):
                left, top, right, bottom = basic_tab['REDACTED_8904']
                jy._native_screen_click(*jy.point(rect, round((left + right) / 2), round((top + bottom) / 2)))
                time.sleep(0.5)
            controls = (('original_voice_intelligent_noise_reduction_applied', ('REDACTED_2852', 'REDACTED_9342')), ('original_voice_enhancement_applied', ('REDACTED_2851', 'REDACTED_9343', 'REDACTED_9344', 'REDACTED_9345')))
            native_controls_started = True
            for index, (name, labels) in enumerate(controls):
                state_frame = evidence / f'REDACTED_9372{index + 1}-before.png'
                jy.screenshot(rect, state_frame)
                rows = jy._ocr_rows(state_frame)
                panel_rows = [row for row in rows if row['REDACTED_8904'][0] >= (rect.right - rect.left) * 0.65 and row['REDACTED_8904'][3] < (rect.bottom - rect.top) * 0.55]
                if any((str(row['text']).strip() == 'REDACTED_9373' for row in panel_rows)):
                    raise RuntimeError('REDACTED_9374')
                exact_matches = [row for row in panel_rows if str(row['text']).strip() in labels]
                matches = exact_matches or [row for row in panel_rows if any((label in row['text'] for label in labels)) and 'REDACTED_9375' not in row['text']]
                if len(matches) != 1:
                    width = rect.right - rect.left
                    height = rect.bottom - rect.top
                    focused_rows = jy._ocr_rows(state_frame, crop_rect=(round(width * 0.65), round(height * 0.25), width, round(height * 0.55)), scale=2.0)
                    focused_exact = [row for row in focused_rows if str(row['text']).strip() in labels]
                    matches = focused_exact or [row for row in focused_rows if any((label in row['text'] for label in labels)) and 'REDACTED_9375' not in row['text']]
                if len(matches) != 1:
                    raise RuntimeError(f'REDACTED_9376{name}={matches}')
                actual_controls[name] = _ensure_native_control_on(rect, matches[0], name, ui_labels=labels, read_only=pending_joint is not None and pending_processing is None)
        mark_phase('apply_native_controls')
        if original_voice_segments:
            _wait_native_voice_processing(draft, evidence)
        mark_phase('wait_native_processing')
        if not recovering_committed:
            jy.save_owned_registered_draft(draft)
        saved_native_frame = evidence / ('native-finish-readback.png' if recovering_committed else 'native-finish-saved.png')
        jy.screenshot(rect, saved_native_frame)
        native_controls_saved = not recovering_committed
        native_processing_unconfirmed = False
        mark_phase('committed_control_readback' if recovering_committed else 'request_save')
        if inline_export_contract is not None:
            transaction_saved_native_frame = transaction.directory / 'native-finish-saved.png'
            shutil.copy2(saved_native_frame, transaction_saved_native_frame)
            saved_native_stat = transaction_saved_native_frame.stat()
            inline_export_contract['native_finish_saved_evidence'] = {'path': str(transaction_saved_native_frame.resolve()), 'bytes': saved_native_stat.st_size, 'modified_ns': saved_native_stat.st_mtime_ns}
            inline_export_result = jy.export_open_project_session(inline_export_contract, Path(inline_export_contract['package_root']) / 'QA' / 'REDACTED_4619' / slot, transaction_dir=transaction.directory, wait=export_wait, duration_tolerance=duration_tolerance, session_state=export_state)
            mark_phase('native_export')
        jy.release_owned_registered_draft(draft, timeout=60, evidence_dir=owner_evidence / 'REDACTED_9360', keep_home_open=keep_open)
        owner_released = True
        if recovering_committed:
            record_native_readback_exit(transaction.directory)
        mark_phase('release_owned_editor')
        committed = finish_native_readback(transaction.directory) if recovering_committed else jy.finish_external_edit(transaction.directory)
        jy.register_jianying_project(package, slot, draft, transaction_dir=committed.directory)
        mark_phase('commit_and_register_saved_tree')
        checks = {'configured_native_color_controls_applied': True, 'project_saved_and_reregistered': True, 'original_voice_intelligent_noise_reduction_applied': actual_controls.get('original_voice_intelligent_noise_reduction_applied', False), 'original_voice_enhancement_applied': actual_controls.get('original_voice_enhancement_applied', False)}
        if no_original_voice:
            checks['original_voice_intelligent_noise_reduction_applied'] = False
            checks['original_voice_enhancement_applied'] = False
        same_session_export = inline_export_result['expected_export'] if isinstance(inline_export_result, dict) and inline_export_result.get('expected_export_exists') is True else None
        if same_session_export is None:
            same_session_export = recovered_same_session_export
        if same_session_export is None and pending_joint is not None:
            current = guard_package(package, 'render')
            same_session_export = verified_committed_same_session_export(current, slot, verified_project=current['evidence']['jianying_projects'][slot])
        record_native_finish(package, slot, checks, 'REDACTED_9377', no_original_voice=no_original_voice, project_verified_by_current_operation=True, same_session_export=same_session_export)
        if inline_export_result is not None:
            inline_export_result = jy.complete_committed_export(inline_export_contract, inline_export_result, duration_tolerance=duration_tolerance)
        return {'ok': True, 'slot': slot, 'project': project_name, 'original_segments': original_segment_count, 'voice_segments': len(voice_segments), 'native_color_controls': applied_color_controls, 'transaction': str(committed.directory), 'readiness': readiness, 'inline_export': inline_export_result, 'export_path': str(inline_export_result['expected_export']) if isinstance(inline_export_result, dict) and inline_export_result.get('output_state') == 'completed' else str(same_session_export) if same_session_export is not None else None}
    except BaseException as original_error:
        if recovering_committed and committed is None:
            try:
                record_native_readback_failure(transaction.directory, original_error)
            except Exception as recording_error:
                original_error.add_note(f'REDACTED_9378{recording_error}')
        if native_processing_unconfirmed or isinstance(original_error, NativeVoiceProcessingPending):
            raise
        if jy._is_owner_exit_failure(original_error):
            raise
        proof = jy._jianying_draft_lock_proof(draft)
        if proof['open_draft_locks'] and (not proof['matched']):
            raise RuntimeError('REDACTED_9379') from original_error
        try:
            if not owner_released:
                jy.release_owned_registered_draft(draft, timeout=60, evidence_dir=owner_evidence / 'REDACTED_9361', keep_home_open=False)
                owner_released = True
            if recovering_committed and committed is None:
                record_native_readback_exit(transaction.directory)
        except Exception as cleanup_error:
            raise RuntimeError(f'REDACTED_9380{cleanup_error}') from original_error
        if committed is not None:
            raise
        if pending_joint is not None:
            raise
        try:
            if native_controls_saved:
                committed = jy.finish_external_edit(transaction.directory)
                jy.register_jianying_project(package, slot, draft, transaction_dir=committed.directory)
                checks = {'configured_native_color_controls_applied': True, 'project_saved_and_reregistered': True, 'original_voice_intelligent_noise_reduction_applied': actual_controls.get('original_voice_intelligent_noise_reduction_applied', False), 'original_voice_enhancement_applied': actual_controls.get('original_voice_enhancement_applied', False)}
                if no_original_voice:
                    checks['original_voice_intelligent_noise_reduction_applied'] = False
                    checks['original_voice_enhancement_applied'] = False
                record_native_finish(package, slot, checks, 'REDACTED_9381', no_original_voice=no_original_voice, project_verified_by_current_operation=True, same_session_export=inline_export_contract['expected_export'] if isinstance(inline_export_contract, dict) and Path(inline_export_contract['expected_export']).is_file() else None)
            elif (needs_materialization or not native_controls_started) and jy._draft_has_complete_native_tree(draft):
                if _tree_state(draft) == transaction.manifest.get('before_tree'):
                    jy.rollback_transaction(transaction.directory)
                else:
                    committed = jy.finish_external_edit(transaction.directory)
                    jy.register_jianying_project(package, slot, draft, transaction_dir=committed.directory)
            else:
                jy.rollback_transaction(transaction.directory)
        except Exception as transaction_error:
            raise RuntimeError(f'REDACTED_9382{transaction_error}') from original_error
        raise
    finally:
        mark_phase('finalize_or_failure_cleanup')
        (evidence / 'native-session-timing.json').write_text(json.dumps({'project': project_name, 'first_materialization': needs_materialization, 'phases': phase_timings}, ensure_ascii=False, indent=2), encoding='utf-8')

def _retire_unchanged_native_attempts(verified: dict) -> None:
    prior = Path(verified['transaction']['path'])
    draft = Path(verified['path'])
    current_tree = _tree_state(draft)
    for path in prior.parent.glob('REDACTED_2899'):
        if path.parent.name <= prior.name:
            continue
        transaction = read_transaction(path.parent)
        manifest = transaction.manifest
        if manifest.get('status') == 'external_edit_prepared' and manifest.get('external_edit') is True and (manifest.get('label') == 'REDACTED_8584' or str(manifest.get('label', '')).startswith('REDACTED_8585')) and (manifest.get('draft_dir') == str(draft)) and (manifest.get('before_tree') == current_tree) and (not manifest.get('export_parameters_path')):
            jy.rollback_transaction(transaction.directory)

def run_batch(package: str, slots: list[str], evidence_root: Path, *, stages_already_resolved: bool=False, verified_projects_by_parent: dict[str, dict] | None=None, export_after_finish: bool=False, export_wait: float=2.0, duration_tolerance: float=0.1) -> dict:
    normalized = _normalized_slots(slots)
    if verified_projects_by_parent is not None and (not stages_already_resolved):
        raise RuntimeError('REDACTED_9383')
    if verified_projects_by_parent is not None:
        normalized_parent = {str(slot).strip().upper(): value for slot, value in verified_projects_by_parent.items()}
        if set(normalized_parent) != set(normalized) or any((not isinstance(value, dict) for value in normalized_parent.values())):
            raise RuntimeError('REDACTED_9384')
        verified_projects_by_parent = normalized_parent
    active = guard_package(package, 'render')
    if not stages_already_resolved:
        resolution = resolve_current_artifacts(package, normalized, package_root=active['root'])
        gaps = [row for row in resolution.get('unfinished', []) if isinstance(row, dict) and row.get('stage') in {'execution', 'project_registration'} and (row.get('slot') in normalized)]
        if gaps:
            raise RuntimeError('REDACTED_9385' + json.dumps(gaps, ensure_ascii=False))
        active = guard_package(package, 'render')
        if verified_projects_by_parent is None:
            verified_projects_by_parent = resolution.get('_verified_projects') or None
    projects = active.get('evidence', {}).get('jianying_projects', {})
    missing = [slot for slot in normalized if slot not in projects]
    if missing:
        raise RuntimeError(f'REDACTED_9386{missing}')
    evidence_root = evidence_root.resolve()
    evidence_root.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    results = []
    multiple = len(normalized) > 1
    verified_projects: dict[str, dict] = {}
    for slot in normalized:
        assert_operation_running(package)
        current = guard_package(package, 'render')
        if verified_projects_by_parent is not None and slot in verified_projects_by_parent:
            verified = copy.deepcopy(verified_projects_by_parent[slot])
            registered = current.get('evidence', {}).get('jianying_projects', {}).get(slot)
            if registered != verified:
                raise RuntimeError(f'REDACTED_1433{slot}REDACTED_9387')
        else:
            verified = project_for_native_finish(current, slot)
        _retire_unchanged_native_attempts(verified)
        current = guard_package(package, 'render')
        registration_changed = False if pending_joint_native_finish(current, slot) is not None else _prepare_generated_draft_index(package, slot, Path(verified['path']).resolve(), evidence_root / slot if multiple else evidence_root, verified_registered=verified)
        verified_projects[slot] = _verified_registered_project(guard_package(package, 'render'), slot) if registration_changed else verified
    qa_futures = {}
    qa_results = {}
    qa_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='REDACTED_9388') if export_after_finish else nullcontext(None)
    with qa_pool as executor:
        for slot in normalized:
            assert_operation_running(package)
            slot_started = time.perf_counter()
            result = finish_slot(package, slot, evidence_root / slot if multiple else evidence_root, keep_open=True, verified_registered=verified_projects[slot], draft_index_prepared=True, export_after_finish=export_after_finish, export_wait=export_wait, duration_tolerance=duration_tolerance)
            if export_after_finish and result.get('export_path'):
                qa_futures[slot] = register_export_and_submit_qa(package, slot, Path(result['export_path']), Path(active['root']), executor, stages_already_resolved=True)
            result['elapsed_seconds'] = round(time.perf_counter() - slot_started, 3)
            results.append(result)
        for slot, future in qa_futures.items():
            qa_results[slot] = future.result()
    package_qa_recorded = record_batch_technical_qa(package, qa_results, plans_already_resolved=True) if qa_results else False
    return {'ok': True, 'package': package, 'slots': normalized, 'results': results, 'technical_qa': qa_results, 'REDACTED_4632': package_qa_recorded, 'total_seconds': round(time.perf_counter() - started, 3), 'render_owner_reacquisitions': 0}

def _native_voice_processing_state(rows: list[dict]) -> dict:
    texts = [jy._normalize_text(row.get('text', '')) for row in rows]
    busy = [text for text in texts if any((token in text for token in ('REDACTED_9375', 'REDACTED_9389', 'REDACTED_9390', 'REDACTED_9391')))]
    panel_visible = any(('REDACTED_9342' in text or 'REDACTED_2852' in text for text in texts)) and any(('REDACTED_9344' in text or 'REDACTED_9345' in text or 'REDACTED_2851' in text or ('REDACTED_9343' in text) for text in texts))
    return {'busy': busy, 'panel_visible': panel_visible, 'settled': panel_visible and (not busy)}

class NativeVoiceProcessingPending(RuntimeError):

    def __init__(self, draft: Path, evidence: Path, observed_state: dict, reason: str):
        super().__init__(json.dumps({'error': {'code': 'native_voice_state_unobservable', 'stage': 'native_finish', 'repairable': False, 'REDACTED_1266': 'restore_same_project_audio_panel', 'message': reason + 'REDACTED_9392', 'project_path': str(draft), 'observed_state': observed_state, 'evidence': str(evidence / 'native-voice-processing.png')}}, ensure_ascii=False))

def _wait_native_voice_processing(draft: Path, evidence: Path, timeout=600.0) -> None:
    started = time.monotonic()
    last_state = {}
    window, rect = jy.get_window(activate=False)
    hwnd = int(window.NativeWindowHandle or 0) if window is not None else 0
    if not hwnd or not jy._jianying_draft_lock_proof(draft).get('matched'):
        raise RuntimeError('REDACTED_9393')
    pixels = None
    unobservable_since = None
    previous_state = None
    while time.monotonic() - started < timeout:
        jy.check_jianying_producer_deadline()
        now = time.monotonic()
        if unobservable_since is not None and now - unobservable_since >= min(30.0, timeout):
            raise NativeVoiceProcessingPending(draft, evidence, last_state, 'REDACTED_9394')
        if int(jy.ctypes.windll.user32.GetForegroundWindow() or 0) != hwnd:
            raise NativeVoiceProcessingPending(draft, evidence, last_state, 'REDACTED_9395')
        current_rect = jy.ctypes.wintypes.RECT()
        if not jy.ctypes.windll.user32.GetWindowRect(hwnd, jy.ctypes.byref(current_rect)):
            raise RuntimeError('REDACTED_9396')
        width, height = (current_rect.right - current_rect.left, current_rect.bottom - current_rect.top)
        region = (current_rect.left + round(width * 0.25), current_rect.top + round(height * 0.05), current_rect.right, current_rect.top + round(height * 0.78))
        image = jy.ImageGrab.grab(bbox=region, all_screens=True)
        if int(jy.ctypes.windll.user32.GetForegroundWindow() or 0) != hwnd:
            raise NativeVoiceProcessingPending(draft, evidence, last_state, 'REDACTED_9395')
        observed = (image.size, image.tobytes())
        if observed == pixels and unobservable_since is None:
            time.sleep(1)
            continue
        pixels = observed
        frame = evidence / 'native-voice-processing.png'
        image.save(frame)
        last_state = _native_voice_processing_state(jy._ocr_rows(frame))
        if last_state['panel_visible'] or last_state['busy']:
            unobservable_since = None
        elif unobservable_since is None:
            unobservable_since = now
        if last_state['settled']:
            if not jy._jianying_draft_lock_proof(draft).get('matched'):
                raise RuntimeError('REDACTED_9397')
            return
        if last_state != previous_state:
            jy._emit_progress('waiting_for_native_voice_processing', elapsed_seconds=round(time.monotonic() - started, 2), **last_state)
            previous_state = last_state
        time.sleep(1)
    raise NativeVoiceProcessingPending(draft, evidence, last_state, 'REDACTED_9398')

def _ensure_native_control_on(rect, row: dict, label: str, *, ui_labels: tuple[str, ...]=(), read_only=False) -> bool:
    left, top, right, bottom = row['REDACTED_8904']
    recognized = str(row.get('text', '')).strip()
    canonical = max((candidate for candidate in ui_labels if candidate.endswith(recognized)), key=len, default=recognized)
    if recognized and len(canonical) > len(recognized):
        glyph_width = max(1, round((right - left) / len(recognized)))
        left -= glyph_width * (len(canonical) - len(recognized))
    checkbox_left = max(8, left - 26)
    checkbox_right = max(checkbox_left + 1, left - 2)
    checkbox_center = max(8, left - 16)
    checkbox_y = round((top + bottom) / 2)
    x, y = jy.point(rect, checkbox_center, checkbox_y)
    try:
        control = auto.ControlFromPoint(x, y)
    except (OSError, COMError, RuntimeError, AttributeError):
        control = None
    pattern = None
    for _ in range(3):
        if control is None:
            break
        try:
            candidate = control.GetTogglePattern()
            if candidate is not None:
                _state = candidate.ToggleState
                pattern = candidate
                break
        except Exception:
            pass
        control = control.GetParentControl()
    if pattern is None:

        def rendered_on() -> bool:
            jy.get_window()
            scan_left, scan_top = jy.point(rect, checkbox_left, checkbox_y - 8)
            scan_right, scan_bottom = jy.point(rect, checkbox_right, checkbox_y + 9)
            crop = jy.ImageGrab.grab(bbox=(scan_left, scan_top, scan_right, scan_bottom)).convert('RGB')
            cyan_pixels = sum((1 for red, green, blue in crop.getdata() if green > 130 and blue > 130 and (green > red * 1.4)))
            return cyan_pixels >= 40
        if rendered_on():
            return True
        if read_only:
            raise RuntimeError(f'{label}REDACTED_9399')
        for click_offset in (0, 2, -2):
            jy.get_window()
            if rendered_on():
                return True
            jy._native_screen_click(x + click_offset, y)
            attempt_deadline = time.monotonic() + 8
            while time.monotonic() < attempt_deadline:
                if rendered_on():
                    return True
                time.sleep(0.25)
        raise RuntimeError(f'{label}REDACTED_9400')
    if read_only and pattern.ToggleState != auto.ToggleState.On:
        raise RuntimeError(f'{label}REDACTED_9399')
    if pattern.ToggleState != auto.ToggleState.On:
        pattern.Toggle()
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if pattern.ToggleState == auto.ToggleState.On:
            return True
        time.sleep(0.25)
    raise RuntimeError(f'{label}REDACTED_9401')
if __name__ == '__main__':
    try:
        main()
    except jy.JianYingUIAccessGap as exc:
        raise SystemExit(json.dumps({'status': 'stopped', 'error': {'code': 'jianying_ui_access_denied', 'stage': 'native_finish', **exc.details}}, ensure_ascii=False)) from exc
