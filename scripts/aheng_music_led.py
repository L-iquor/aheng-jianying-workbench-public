from __future__ import annotations
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys
from typing import Any
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if __name__ == '__main__' and (not globals().get('_AHENG_LOCKED_ENTRY')):
    from scripts.aheng_code_identity import run_locked_entry
    run_locked_entry(__file__)
    raise SystemExit(0)
from scripts.aheng_bgm_database import compile_music_beat_windows, model_bgm_catalog
from scripts.aheng_stage_contracts import StageContractError

def require_music_route(operation: dict, slot: str) -> None:
    if slot not in operation.get('scope_slots', []) or operation.get('editing_routes_by_slot', {}).get(slot) != 'music_led':
        raise StageContractError(f'{slot}REDACTED_1')
    if operation.get('required_original_quotes', {}).get(slot):
        raise StageContractError(f'{slot}REDACTED_2')

def bound_music_reference(operation, family_context):
    manifest = operation.get('execution_config', {}).get('editing_reference_manifest')
    policy = {'reference_manifest': manifest} if manifest else {}
    if not policy.get('reference_manifest'):
        return (family_context, [])
    from scripts.reference_color import _reference
    from scripts.aheng_edit_intent import analyze_reference
    reference, images, reference_id = _reference(policy)
    if not reference.get('video_path'):
        return (family_context, [])
    analysis = analyze_reference(ROOT / reference['video_path'])
    analysis = {**analysis, 'sample_id': reference_id}
    images = list(images)
    for sheet in analysis.get('reference_frame_sheets', {}).get('sheets', []):
        path = Path(sheet['path'])
        if not path.is_file():
            raise FileNotFoundError(f'REDACTED_3{path}')
        if path not in images:
            images.append(path)
        sheet['image_number'] = images.index(path) + 1
    context = {**copy.deepcopy(family_context), 'reference_binding_method': 'registered_complete_video_reference', 'registered_reference': {**reference, 'reference_id': reference_id}, 'complete_observed_timelines': [analysis]}
    return (context, images)

def other_work_goals(package_root, slot):
    result = []
    for path in sorted((package_root / 'REDACTED_4').glob('REDACTED_5')):
        other_slot = path.name[:-len('_story.json')]
        if other_slot == slot:
            continue
        story = json.loads(path.read_text(encoding='utf-8-sig'))
        goal = story.get('creative_goal')
        if not goal or story.get('package_name') != package_root.name:
            continue
        result.append({'slot': other_slot, 'story_path': str(path), 'creative_goal': copy.deepcopy(goal), 'duration_us': story.get('music_clock', {}).get('duration_us')})
    return result

def existing_visual_work(package_root, operation, slot):
    if operation.get('kind') != 'story':
        return None
    path = package_root / 'REDACTED_6' / f'{slot}REDACTED_7'
    if not path.is_file():
        return None
    plan = json.loads(path.read_text(encoding='utf-8-sig'))
    if plan.get('package', {}).get('slot') != slot or Path(plan.get('package', {}).get('root', '')).resolve() != package_root.resolve():
        raise StageContractError('REDACTED_8')
    fields = ('visual_span_id', 'visual_candidate_id', 'source_path', 'source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us', 'source_timeline_mapping', 'playback_rate', 'speed_curve', 'freeze_frame', 'clip_settings', 'framing_keyframes', 'color_grade', 'creative_treatment', 'audio_policy', 'volume', 'action_highlight', 'action_apex_timeline_us')
    packaging = plan.get('packaging', {})
    return {'slot': slot, 'duration_us': plan.get('visual_program', {}).get('duration_us'), 'duration_requirement': plan.get('project', {}).get('duration_requirement'), 'visual_spans': [{key: copy.deepcopy(span[key]) for key in fields if key in span} for span in plan.get('visual_program', {}).get('spans', [])], 'packaging': {key: copy.deepcopy(packaging[key]) for key in ('bgm', 'sfx', 'effects', 'stickers', 'transitions', 'native_templates', 'bilingual_serif_titles') if key in packaging}}

def native_revision_parameters(draft):
    from scripts.build_aheng_editing_training import read_recorded_native_draft
    current, identity = read_recorded_native_draft(draft / 'draft_content.json')
    segment_fields = ('id', 'material_id', 'source_timerange', 'target_timerange', 'clip', 'speed', 'volume', 'extra_material_refs', 'uniform_scale')
    segments = []
    for track in current['tracks']:
        for segment in track.get('segments', []):
            row = {'track_type': track.get('type'), **{key: copy.deepcopy(segment[key]) for key in segment_fields if key in segment}}
            for field in ('source_timerange', 'target_timerange'):
                if isinstance(row.get(field), dict):
                    row[field].setdefault('start', 0)
            if track.get('type') in ('video', 'audio'):
                row.setdefault('speed', 1)
            row['common_keyframes'] = [{'property_type': group['property_type'], 'keyframe_list': [{'time_offset': point.get('time_offset', 0), 'curveType': point.get('curveType', 'Line'), **{key: copy.deepcopy(point[key]) for key in ('values', 'left_control', 'right_control') if key in point and (key not in ('left_control', 'right_control') or any(point[key].values()))}} for point in group.get('keyframe_list', [])]} for group in segment.get('common_keyframes', [])]
            segments.append(row)
    materials = []
    material_fields = ('id', 'type', 'name', 'path', 'resource_id', 'effect_id', 'content', 'curve_speed', 'speed', 'mode', 'adjust_params', 'intensity', 'value', 'line_spacing', 'letter_spacing', 'alignment', 'font_path')
    referenced = {ref for segment in segments for ref in [segment['material_id'], *segment.get('extra_material_refs', [])]}
    for kind, rows in current['materials'].items():
        if kind not in ('videos', 'audios', 'texts', 'effects', 'stickers', 'speeds', 'video_effects', 'material_animations', 'transitions', 'material_colors', 'audio_fades'):
            continue
        if not isinstance(rows, list):
            continue
        for material in rows:
            if not isinstance(material, dict) or material.get('id') not in referenced:
                continue
            if kind in ('material_animations', 'transitions', 'audio_fades'):
                materials.append({'kind': kind, **copy.deepcopy(material)})
                continue
            materials.append({'kind': kind, **{key: copy.deepcopy(material[key]) for key in material_fields if key in material and (key != 'path' or kind in ('videos', 'audios', 'stickers'))}})
    return {'source': identity, 'draft_id': current['id'], 'parameter_space': 'jianying_native', 'segments': segments, 'materials': materials}

def selected_action(part: dict, action: dict) -> dict:
    selected = copy.deepcopy(action)
    window = part.get('action_source_range')
    if window is None:
        return selected
    start, end = (window.get('source_start_us'), window.get('source_end_us'))
    if type(start) is not int or type(end) is not int or (not action['legal_start_us'] <= start < action['apex_start_us'] <= action['apex_end_us'] < end <= action['legal_end_us']):
        raise StageContractError('REDACTED_9')
    for landmark in ('takeoff_us', 'contact_or_landing_us'):
        point = action.get(landmark)
        if point is not None and (not start <= point < end):
            raise StageContractError('REDACTED_10')
    selected['action_source_range'] = copy.deepcopy(window)
    selected['legal_start_us'], selected['legal_end_us'] = (start, end)
    return selected

def reviewed_local_edit(package_root, prior_story, rejection, operation, slot):
    source = Path(str(rejection.get('source', '')))
    if not source.is_file() or source.suffix.lower() != 'REDACTED_7':
        return None
    review = json.loads(source.read_text(encoding='utf-8-sig'))
    repair = review.get('repair', {})
    scope = repair.get('scope')
    if not scope:
        return None
    decision = copy.deepcopy(prior_story.get('music_authoring_decision', {}))
    record_path = repair.get('REDACTED_11')
    if record_path:
        path = Path(record_path).resolve()
        if not path.is_relative_to((package_root / 'REDACTED_12').resolve()):
            raise StageContractError('REDACTED_13')
        record = json.loads(path.read_text(encoding='utf-8-sig'))
        work = record.get('work_identity', {})
        if work.get('operation_id') != operation['operation_id'] or work.get('slot') != slot:
            raise StageContractError('REDACTED_14')
        decision = json.loads(record['response_text'])
        if decision.get('replacements') and (not decision.get('visual_beats')):
            prior = work.get('editing_evidence', {}).get('prior_visual_edit')
            indices = work.get('local_repair_indices')
            if not isinstance(prior, dict) or not indices:
                raise StageContractError('REDACTED_15')
            decision = merge_local_visual_repair({'decision': prior, 'indices': indices}, decision)
        decision['original_source_actions'] = copy.deepcopy(work['original_source_actions'])
        evidence = work['editing_evidence']
        decision['creative_goal'] = copy.deepcopy(evidence['creative_goal'])
        decision['source_audio_observations'] = copy.deepcopy(evidence.get('current_source_audio', {}))
    scopes = [scope] if isinstance(scope, str) else scope
    event_indices = {f'{slot}REDACTED_16{i + 1:02d}': i for i in range(len(decision.get('visual_beats', [])))}
    if not isinstance(scopes, list) or not scopes or any((s not in event_indices for s in scopes)):
        raise StageContractError('REDACTED_17')
    result = {'decision': decision, 'indices': sorted({event_indices[s] for s in scopes}), 'reviewed_reason': str(repair.get('reason', '')).strip(), 'review_source': str(source)}
    plan_path = Path(review.get('baseline_plan_path') or package_root / 'REDACTED_6' / f'{slot}REDACTED_7')
    if plan_path.is_file():
        content = plan_path.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        if review.get('baseline_plan_path') and digest != review.get('baseline_plan_sha256'):
            raise StageContractError('REDACTED_18')
        plan = json.loads(content.decode('utf-8-sig'))
        if plan.get('package', {}).get('slot') != slot or Path(plan.get('package', {}).get('root', '')).resolve() != package_root.resolve():
            raise StageContractError('REDACTED_19')
        result['baseline_plan'] = plan
        result['baseline_plan_digest'] = digest
    return result

def local_visual_repair_schema(candidates, indices):
    part = copy.deepcopy(visual_decision_schema({}, candidates)['properties']['visual_beats']['items'])
    part['properties']['beat_index'] = {'type': 'integer', 'enum': indices}
    part['required'].append('beat_index')
    return {'type': 'object', 'REDACTED_20': False, 'properties': {'replacements': {'type': 'array', 'minItems': len(indices), 'maxItems': len(indices), 'items': part}}, 'required': ['replacements']}

def merge_local_visual_repair(local_edit, response):
    rows = response.get('replacements', [])
    if sorted((row.get('beat_index', -1) for row in rows)) != local_edit['indices']:
        raise StageContractError('REDACTED_21')
    result = copy.deepcopy(local_edit['decision'])
    for row in rows:
        result['visual_beats'][row['beat_index']] = {key: copy.deepcopy(value) for key, value in row.items() if key != 'beat_index'}
    result['local_visual_repair_indices'] = list(local_edit['indices'])
    return result

def compile_visual_clock(decision: dict, candidates: dict) -> dict:
    parts = decision.get('visual_beats', [])
    upstream_music = decision.get('upstream_music')
    if not parts or (upstream_music is None and all((part.get('timing_basis', 'music') == 'music' for part in parts))):
        return compile_music_beat_windows(str(decision.get('bgm_id', '')), [part.get('beat_count') for part in parts], start_beat=decision.get('start_beat', 0))
    from scripts.aheng_bgm_database import load_xiuming_rhythm_model, load_bgm_database
    bgm_id = str(decision.get('bgm_id') or '')
    track = load_bgm_database().get(bgm_id) if bgm_id else None
    if bgm_id and track is None:
        raise StageContractError('REDACTED_22')
    measured = next((r for r in load_xiuming_rhythm_model()['candidate_music_rankings'] if r['bgm_id'] == bgm_id), None) if bgm_id else None
    start_beat = decision.get('start_beat', 0)
    if type(start_beat) is not int or start_beat < 0:
        raise StageContractError('REDACTED_23')
    beats = measured['beat_times_us'] if measured else []
    if upstream_music is not None and 'beat_times_us' in upstream_music:
        beats = upstream_music['beat_times_us']
    if start_beat and start_beat >= len(beats):
        raise StageContractError('REDACTED_24')
    origin = int(beats[start_beat]) if beats else 0
    if upstream_music is not None:
        if upstream_music['bgm_id'] != bgm_id or start_beat != 0:
            raise StageContractError('REDACTED_25')
        origin = upstream_music['source_start_us']
    cursor, windows = (0, [])
    for index, part in enumerate(parts):
        basis = part.get('timing_basis', 'music')
        duration = part.get('duration_us')
        if basis == 'music':
            count = part.get('beat_count')
            if type(count) is not int or count < 1:
                raise StageContractError('REDACTED_26')
            future = [int(t) for t in beats if int(t) > origin + cursor]
            if len(future) < count:
                raise StageContractError('REDACTED_27')
            duration = future[count - 1] - origin - cursor
        elif basis == 'action' and part.get('action_treatment') == 'normal':
            choices = decision.get('original_source_actions', {}).get(part['candidate_id'], [])
            action_index = part.get('action_index')
            if type(action_index) is not int or not 0 <= action_index < len(choices):
                raise StageContractError('REDACTED_28')
            action = selected_action(part, choices[action_index])
            duration = action['legal_end_us'] - action['legal_start_us']
        elif basis not in {'action', 'visual'}:
            raise StageContractError('REDACTED_29' + str(basis))
        if type(duration) is not int or duration <= 0:
            raise StageContractError('REDACTED_30')
        windows.append({'beat_index': index, 'timing_basis': basis, 'timeline_start_us': cursor, 'timeline_end_us': cursor + duration, 'duration_us': duration})
        cursor += duration
    if upstream_music is None and measured and (origin + cursor > round(measured['analyzed_duration_seconds'] * 1000000)):
        raise StageContractError('REDACTED_31')
    upstream_limit = int(upstream_music['source_end_us']) if upstream_music is not None else None
    if upstream_music is not None and decision.get('local_visual_repair_indices') and (type(upstream_music.get('analyzed_duration_us')) is int):
        upstream_limit = max(upstream_limit, upstream_music['analyzed_duration_us'])
    if upstream_limit is not None and origin + cursor > upstream_limit:
        overflow = origin + cursor - upstream_limit
        edge_tolerance_us = 100000
        tail = windows[-1]
        if overflow <= edge_tolerance_us and tail['timing_basis'] == 'visual' and (tail['duration_us'] - overflow >= 500000):
            tail['duration_us'] -= overflow
            tail['timeline_end_us'] -= overflow
            cursor -= overflow
        elif type(upstream_music.get('suggested_duration_us')) is int and upstream_music['suggested_duration_us'] > 0 and (type(upstream_music.get('analyzed_duration_us')) is int) and (origin + cursor <= upstream_music['analyzed_duration_us']):
            pass
        elif tail['timing_basis'] == 'music' and overflow <= edge_tolerance_us and (origin + cursor in beats) and (type(upstream_music.get('analyzed_duration_us')) is int) and (origin + cursor <= upstream_music['analyzed_duration_us']):
            pass
        elif overflow <= 33334 and type(upstream_music.get('analyzed_duration_us')) is int and (origin + cursor <= upstream_music['analyzed_duration_us']):
            pass
        else:
            raise StageContractError('REDACTED_32')
    return {'schema_version': 1, 'bgm_id': bgm_id, 'start_beat': start_beat, 'timing_source': 'authored_visual_action_and_measured_music', 'music_source_start_us': origin, 'duration_us': cursor, 'visual_windows': windows}

def editing_learning_projection(context: dict) -> dict:
    samples = [str(row.get('sample_id', '')).strip() for row in context.get('complete_observed_timelines', []) if str(row.get('sample_id', '')).strip()]
    identity = {'editing_model_id': context.get('editing_model_id'), 'editing_family': context.get('editing_family'), 'work_type': copy.deepcopy(context.get('work_type')), 'reference_binding_method': context.get('reference_binding_method'), 'complete_sample_ids': samples, 'registered_reference_id': context.get('registered_reference', {}).get('reference_id')}
    return {'schema': 'REDACTED_33', **identity, 'evidence_digest': hashlib.sha256(json.dumps(context, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest(), 'consumer': 'scripts.aheng_music_led.author_music_artifacts'}

def action_picture_evidence(candidates, actions, records, existing_images):
    from bisect import bisect_left
    from PIL import Image, ImageDraw, ImageOps
    groups = {}
    for candidate_id, choices in actions.items():
        source = str(candidates[candidate_id]['source_id'])
        for action_index, action in enumerate(choices):
            key = (source, *(int(action[x]) for x in ('source_start_us', 'apex_start_us', 'apex_end_us', 'source_end_us')))
            groups.setdefault(key, []).append({'candidate_id': candidate_id, 'action_index': action_index})
    if not groups:
        return ([], list(existing_images))
    identity = {'sample_interval_us': 500000, 'layout': 'source_sequence_6_columns_v1', 'groups': [(list(k), v) for k, v in groups.items()], 'sources': {k: records[k]['source_identity'] for k in sorted({k[0] for k in groups})}}
    digest = hashlib.sha256(json.dumps(identity, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    directory = ROOT / 'REDACTED_34' / digest
    directory.mkdir(parents=True, exist_ok=True)
    frame_sets = {}
    for source in identity['sources']:
        frame_manifest = Path(records[source]['frames'])
        frames = json.loads(frame_manifest.read_text(encoding='utf-8'))
        frame_sets[source] = (frames, [int(row['source_time_us']) for row in frames])
    entries = []
    for number, (key, bindings) in enumerate(groups.items(), 1):
        source, start, apex_start, apex_end, end = key
        frames, times = frame_sets[source]
        selected = []
        targets = sorted({*range(start, end, 500000), apex_start, (apex_start + apex_end) // 2, apex_end, end - 1})
        for target in targets:
            position = bisect_left(times, target)
            neighbors = [i for i in (position - 1, position) if 0 <= i < len(times) and start <= times[i] < end]
            if not neighbors:
                raise ValueError(f'REDACTED_35{source} {start}-{end}')
            frame = frames[min(neighbors, key=lambda i: abs(times[i] - target))]
            if not Path(frame['path']).is_file():
                raise FileNotFoundError(f"REDACTED_36{frame['path']}")
            if not selected or frame['source_time_us'] != selected[-1]['source_time_us']:
                selected.append(frame)
        entries.append({'evidence_id': f'A{number:04d}', 'source_id': source, 'source_range_us': [start, end], 'bindings': bindings, 'sample_pts_us': [int(x['source_time_us']) for x in selected], '_frame_paths': [x['path'] for x in selected]})
    images = list(existing_images)
    for row in entries:
        row['sequence_pages'] = []
        for offset in range(0, len(row['_frame_paths']), 24):
            paths = row['_frame_paths'][offset:offset + 24]
            path = directory / f"{row['evidence_id']}-{offset // 24 + 1:03}REDACTED_37"
            if not path.is_file():
                page = Image.new('RGB', (1080, 24 + (len(paths) + 5) // 6 * 340), 'black')
                draw = ImageDraw.Draw(page)
                draw.text((2, 2), row['evidence_id'] + 'REDACTED_38', fill='white')
                for cell, frame_path in enumerate(paths):
                    x, y = (cell % 6 * 180, 24 + cell // 6 * 340)
                    stamp = row['sample_pts_us'][offset + cell]
                    draw.text((x + 2, y + 2), f'{offset + cell + 1}: {stamp / 1000000:.3f}s', fill='white')
                    with Image.open(frame_path) as frame:
                        picture = ImageOps.contain(frame.convert('RGB'), (178, 316))
                        page.paste(picture, (x + (180 - picture.width) // 2, y + 22))
                page.save(path, quality=90)
            images.append(path)
            row['sequence_pages'].append({'image_number': len(images), 'first_sample_index': offset, 'sample_count': len(paths)})
        row['image_number'] = row['sequence_pages'][0]['image_number']
        row['cell'] = 1
        del row['_frame_paths']
    return (entries, images)

def non_action_picture_evidence(candidates, actions, records, existing_images, *, package_root=None):
    from bisect import bisect_left
    from PIL import Image, ImageDraw, ImageOps
    sources = {str(candidates[key]['source_id']) for key, choices in actions.items() if not choices}
    frame_sets = {}
    for source in sources:
        if source not in records:
            continue
        frames = json.loads(Path(records[source]['frames']).read_text(encoding='utf-8'))
        frame_sets[source] = (frames, [int(frame['source_time_us']) for frame in frames])
    fallback = {}
    identities = {key: records[key]['source_identity'] for key in sources if key in records}
    unobserved = [key for key, choices in actions.items() if not choices and str(candidates[key]['source_id']) not in frame_sets]
    if unobserved and package_root is not None:
        from scripts.aheng_media_inputs import batch_cached_media_frames
        requests = [(str(candidates[key]['source_id']), (int(candidates[key]['source_start_us']) + int(candidates[key]['source_end_us'])) // 2) for key in unobserved]
        ranges = {request: (int(candidates[key]['source_start_us']), int(candidates[key]['source_end_us'])) for key, request in zip(unobserved, requests, strict=True)}
        fallback = batch_cached_media_frames(Path(package_root), requests, allowed_ranges=ranges)['frames']
        for source, _ in requests:
            path = (Path(package_root) / source).resolve()
            stat = path.stat()
            identities[source] = {'path': str(path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
    groups, missing = ({}, [])
    for candidate_id, choices in actions.items():
        if choices:
            continue
        candidate = candidates[candidate_id]
        source = str(candidate['source_id'])
        start, end = (int(candidate['source_start_us']), int(candidate['source_end_us']))
        if source not in frame_sets:
            record = fallback.get((source, (start + end) // 2))
            if record is None or not start <= int(record['actual_at_us']) < end:
                missing.append(candidate_id)
                continue
            key = (source, str(record['path']), int(record['actual_at_us']))
            groups.setdefault(key, []).append(candidate_id)
            continue
        frames, times = frame_sets[source]
        position = bisect_left(times, (start + end) // 2)
        valid = [i for i in (position - 1, position) if 0 <= i < len(times) and start <= times[i] < end]
        if not valid:
            missing.append(candidate_id)
            continue
        frame = frames[min(valid, key=lambda i: abs(times[i] - (start + end) // 2))]
        if not Path(frame['path']).is_file():
            raise FileNotFoundError(f"REDACTED_39{frame['path']}")
        key = (source, str(frame['path']), int(frame['source_time_us']))
        groups.setdefault(key, []).append(candidate_id)
    identity = {'groups': [(list(key), value) for key, value in groups.items()], 'sources': identities}
    digest = hashlib.sha256(json.dumps(identity, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    directory = ROOT / 'REDACTED_40' / digest
    if groups:
        directory.mkdir(parents=True, exist_ok=True)
    entries = [{'evidence_id': f'F{index:04d}', 'source_id': source, 'sample_pts_us': pts, 'candidate_ids': ids, '_frame_path': path} for index, ((source, path, pts), ids) in enumerate(groups.items(), 1)]
    images = list(existing_images)
    for offset in range(0, len(entries), 24):
        group = entries[offset:offset + 24]
        path = directory / f'REDACTED_41{offset // 24 + 1:03}REDACTED_37'
        if not path.is_file():
            page = Image.new('RGB', (1020, 1280), 'black')
            draw = ImageDraw.Draw(page)
            for cell, row in enumerate(group):
                x, y = (cell % 6 * 170, cell // 6 * 320)
                draw.text((x + 2, y + 2), row['evidence_id'], fill='white')
                with Image.open(row['_frame_path']) as frame:
                    picture = ImageOps.contain(frame.convert('RGB'), (166, 294))
                    page.paste(picture, (x + (170 - picture.width) // 2, y + 22))
            page.save(path, quality=90)
        images.append(path)
        for cell, row in enumerate(group):
            row['image_number'] = len(images)
            row['cell'] = cell + 1
            del row['_frame_path']
    return (entries, missing, images)

def usable_visuals(materials: dict, operation: dict | None=None) -> dict[str, dict]:
    from scripts.aheng_shot_allocator import independent_visual_allowed
    constraints = (operation or {}).get('visual_constraints', [])
    if constraints:
        from scripts.aheng_execution import _apply_cloud_visual_constraints
        materials, _ = _apply_cloud_visual_constraints(materials, constraints)
    return {str(row['candidate_id']): row for row in materials.get('visual_candidates', []) if isinstance(row, dict) and row.get('candidate_id') and (row.get('usability') == 'usable' or (row.get('usability') in {'primary', 'supporting', 'transition'} and independent_visual_allowed(row))) and (int(row.get('source_end_us', 0)) > int(row.get('source_start_us', 0)))}

def normal_action_window_conflicts(decision, candidates):
    parts = decision.get('visual_beats', [])
    clock = compile_visual_clock(decision, candidates)
    conflicts = []
    for index, (part, window) in enumerate(zip(parts, clock['visual_windows'], strict=True)):
        candidate = candidates.get(part.get('candidate_id'))
        if not candidate or part.get('action_index') is None or part.get('action_treatment') != 'normal':
            continue
        capacity = int(candidate['source_end_us']) - int(candidate['source_start_us'])
        choices = decision.get('original_source_actions', {}).get(part['candidate_id'], [])
        action_index = part.get('action_index')
        action = selected_action(part, choices[action_index]) if isinstance(action_index, int) and (not isinstance(action_index, bool)) and (0 <= action_index < len(choices)) else None
        action_duration = int(action['legal_end_us']) - int(action['legal_start_us']) if action else None
        if window['duration_us'] > capacity or (action_duration is not None and action_duration > window['duration_us']):
            conflicts.append({'beat_index': index, 'candidate_id': part['candidate_id'], 'window_duration_us': window['duration_us'], 'candidate_duration_us': capacity, 'action_duration_us': action_duration})
    return conflicts

def repair_overlapping_actions(decision, candidates, actions, runner, record_path, work, *, reference_context=None, reference_images=()):
    occupied, conflicts = ([], [])
    range_errors = {}
    clock_decision = copy.deepcopy(decision)
    for index, part in enumerate(decision.get('visual_beats', [])):
        options = actions.get(part.get('candidate_id'), [])
        action_index = part.get('action_index')
        if type(action_index) is not int or not 0 <= action_index < len(options):
            continue
        try:
            selected_action(part, options[action_index])
        except StageContractError as error:
            range_errors[index] = str(error)
            clock_decision['visual_beats'][index]['action_source_range'] = None
    capacity_gaps = {row['beat_index']: row for row in normal_action_window_conflicts(clock_decision, candidates)}
    for index, part in enumerate(decision.get('visual_beats', [])):
        candidate = candidates.get(part.get('candidate_id'))
        action_index = part.get('action_index')
        options = actions.get(part.get('candidate_id'), [])
        if not candidate or isinstance(action_index, bool) or (not isinstance(action_index, int)) or (not 0 <= action_index < len(options)):
            continue
        action = copy.deepcopy(options[action_index]) if index in range_errors else selected_action(part, options[action_index])
        interval = (candidate['source_id'], action['legal_start_us'], action['legal_end_us'])
        collisions = [prev for prev in occupied if prev[1] == interval[0] and max(prev[2], interval[1]) < min(prev[3], interval[2])]
        if collisions or index in capacity_gaps or index in range_errors:
            conflicts.append({'beat_index': index, 'current': copy.deepcopy(part), 'action': copy.deepcopy(action), 'conflicts_with': collisions, 'normal_window_gap': capacity_gaps.get(index), 'source_range_error': range_errors.get(index)})
        else:
            occupied.append([index, *interval])
    if not conflicts:
        return (decision, 0)
    indices = [row['beat_index'] for row in conflicts]
    original_windows = compile_visual_clock(clock_decision, candidates)['visual_windows']
    repair_fields = copy.deepcopy(visual_decision_schema({}, candidates)['properties']['visual_beats']['items'])
    repair_fields['properties']['beat_index'] = {'type': 'integer', 'enum': indices}
    repair_fields['required'].append('beat_index')
    schema = {'type': 'object', 'REDACTED_20': False, 'properties': {'replacements': {'type': 'array', 'minItems': len(indices), 'maxItems': len(indices), 'items': repair_fields}}, 'required': ['replacements']}
    prompt = 'REDACTED_42' + json.dumps({'conflicts': conflicts, 'occupied': occupied, 'original_windows': original_windows, 'visual_candidates': visual_authoring_projection(candidates, actions), 'authored_beats': decision['visual_beats'], 'music_choice': {'bgm_id': decision.get('bgm_id'), 'start_beat': decision.get('start_beat'), 'measured_music': work.get('music_catalog', {}).get(decision.get('bgm_id'))}, 'complete_editing_evidence': reference_context, 'current_action_pictures': work.get('current_action_pictures', []), 'current_candidate_pictures': work.get('current_candidate_pictures', [])}, ensure_ascii=False)
    replacement = runner(prompt, schema, response_record_path=record_path, work_identity={'kind': 'music_led_action_overlap_repair', 'original_work': work, 'original_decision': decision, 'conflicts': conflicts, 'required_replacement_fields': repair_fields['required']}, **{'images': reference_images} if reference_images else {})
    rows = replacement.get('replacements', [])
    if sorted((row.get('beat_index') for row in rows)) != indices:
        raise StageContractError('REDACTED_43')
    repaired = copy.deepcopy(decision)
    for row in rows:
        beat = repaired['visual_beats'][row['beat_index']]
        if row['timing_basis'] != beat.get('timing_basis', 'music'):
            raise StageContractError('REDACTED_44')
        if row['timing_basis'] == 'music' and row['beat_count'] != beat.get('beat_count'):
            raise StageContractError('REDACTED_45')
        if row['timing_basis'] == 'visual' and row['duration_us'] != beat.get('duration_us'):
            raise StageContractError('REDACTED_46')
        beat.update({key: value for key, value in row.items() if key != 'beat_index'})
    return (repaired, 1)

def visual_authoring_projection(candidates: dict[str, dict], action_catalog=None) -> dict[str, dict]:
    return {candidate_id: {**{key: copy.deepcopy(row[key]) for key in ('source_id', 'source_start_us', 'source_end_us', 'visual_statement', 'limitations') if key in row}, **({'original_source_actions': copy.deepcopy(action_catalog[candidate_id])} if action_catalog is not None else {})} for candidate_id, row in candidates.items()}

def compile_music_artifacts(package_name: str, slot: str, decision: dict, materials: dict, operation: dict, editing_learning: dict | None=None) -> tuple[dict, dict]:
    require_music_route(operation, slot)
    if not package_name:
        raise StageContractError('REDACTED_47')
    parts = decision.get('visual_beats')
    if not isinstance(parts, list) or not parts:
        raise StageContractError('REDACTED_48')
    candidates = usable_visuals(materials, operation)
    clock = compile_visual_clock(decision, candidates)
    beats, events, used_action_ranges = ([], [], [])
    for i, (part, window) in enumerate(zip(parts, clock['visual_windows'], strict=True)):
        candidate_id = str(part.get('candidate_id', ''))
        candidate = candidates.get(candidate_id)
        intent = str(part.get('visual_intent', '')).strip()
        if candidate is None or not intent:
            raise StageContractError('REDACTED_49')
        if 'source_audio' in part:
            mode, volume = (part['source_audio'], part.get('source_volume'))
            if mode not in {'mute', 'visible_ambience'} or type(volume) not in {int, float} or (not 0 <= volume <= 2) or (mode == 'mute' and volume != 0) or (mode == 'visible_ambience' and volume <= 0):
                raise StageContractError('REDACTED_50')
        highlight = None
        action_index = part.get('action_index')
        source_window = part.get('source_window')
        if source_window is not None:
            if action_index is not None:
                raise StageContractError('REDACTED_51')
            if not isinstance(source_window, dict) or any((type(source_window.get(k)) is not int for k in ('source_start_us', 'source_end_us'))) or (not int(candidate['source_start_us']) <= source_window['source_start_us'] < source_window['source_end_us'] <= int(candidate['source_end_us'])):
                raise StageContractError('REDACTED_52')
            source_window = {**source_window, 'candidate_id': candidate_id, 'source_id': candidate['source_id']}
        if action_index is None and part.get('action_source_range') is not None:
            raise StageContractError('REDACTED_53')
        if action_index is not None:
            choices = decision.get('original_source_actions', {}).get(candidate_id, [])
            if isinstance(action_index, bool) or not isinstance(action_index, int) or (not 0 <= action_index < len(choices)):
                raise StageContractError('REDACTED_54')
            highlight = selected_action(part, choices[action_index])
            if not highlight['complete_action'] or not highlight['complete_in_candidate']:
                raise StageContractError('REDACTED_55')
            treatment = part.get('action_treatment') or highlight['treatment']
            if treatment not in {'normal', 'speed_ramp', 'freeze_accent'}:
                raise StageContractError('REDACTED_56')
            highlight['treatment'] = treatment
            if part.get('speed_shape') is not None and treatment == 'speed_ramp':
                highlight['speed_shape'] = copy.deepcopy(part['speed_shape'])
            else:
                highlight.pop('speed_shape', None)
            if treatment == 'freeze_accent':
                hold = part.get('freeze_duration_us')
                if isinstance(hold, bool) or not isinstance(hold, int) or (not 0 < hold < window['duration_us']):
                    raise StageContractError('REDACTED_57')
                highlight['freeze_duration_us'] = hold
                position = part.get('freeze_position') or 'apex'
                if position not in {'apex', 'end'}:
                    raise StageContractError('REDACTED_58')
                highlight['freeze_position'] = position
            if not int(candidate['source_start_us']) <= highlight['legal_start_us'] <= highlight['apex_start_us'] <= highlight['apex_end_us'] <= highlight['legal_end_us'] <= int(candidate['source_end_us']):
                raise StageContractError('REDACTED_59')
            action_range = (candidate['source_id'], highlight['legal_start_us'], highlight['legal_end_us'])
            if any((source == action_range[0] and max(a, action_range[1]) < min(b, action_range[2]) for source, a, b in used_action_ranges)):
                raise StageContractError('REDACTED_60')
            used_action_ranges.append(action_range)
        event_id = f'{slot}REDACTED_16{i + 1:02d}'
        beats.append({'delivery_event_id': event_id, 'origin': 'visual', 'statement': intent, 'duration_us': window['duration_us'], 'visual_candidate_ids': [candidate_id], **({'creative_treatment': copy.deepcopy(part['creative_treatment'])} if part.get('creative_treatment') is not None else {}), **({'timing_basis': part['timing_basis']} if part.get('timing_basis') else {}), **({'source_window': copy.deepcopy(source_window)} if source_window else {}), **({'source_audio': part['source_audio'], 'source_volume': part['source_volume']} if 'source_audio' in part else {}), **({'action_highlight': highlight} if highlight else {})})
        events.append({'event_id': event_id, 'delivery_origin': 'visual', 'statement': intent, 'event_type': 'visual_action', 'evidence_mode': 'observed_visual', 'candidate_id': candidate_id, 'evidence_refs': [candidate_id], **{key: copy.deepcopy(candidate.get(key)) for key in ('source_id', 'source_start_us', 'source_end_us', 'proof_tags')}, **({'action_highlight': highlight} if highlight else {})})
    story = {'schema_version': 1, 'story_id': f'{package_name}_{slot}_music', 'package_name': package_name, 'brand': package_name, 'editing_route': 'music_led', 'editing_family': 'atmosphere_bgm', 'conversion_mode': 'no_narration_reference', 'packaging_owner': 'execution', 'material_source': {'file': 'materials.json'}, 'music_clock': clock, 'music_authoring_decision': copy.deepcopy(decision), **({'creative_goal': copy.deepcopy(decision['creative_goal']), 'editing_family': 'goal_directed'} if decision.get('creative_goal') else {}), **({'editing_learning': copy.deepcopy(editing_learning)} if editing_learning else {}), 'delivery_story': {'schema_version': 1, 'story_type': 'delivery_story', 'delivery_story_id': f'REDACTED_61{slot}REDACTED_62', 'slot': slot, 'voice_route': 'silent', 'beats': beats}, 'writing_context': {'event_spine': events}}
    document = {'schema_version': 4, 'title': package_name, 'slot': slot, 'story_id': story['story_id'], 'editing_route': 'music_led', 'editing_family': 'atmosphere_bgm', 'conversion_mode': 'no_narration_reference', 'packaging_owner': 'execution', 'voice_route': 'silent', 'script': '', 'music_clock': copy.deepcopy(clock), **({'creative_goal': copy.deepcopy(decision['creative_goal']), 'editing_family': 'goal_directed'} if decision.get('creative_goal') else {}), **({'editing_learning': copy.deepcopy(editing_learning)} if editing_learning else {}), 'resolved_voice_sequence': [], 'overlays': [], 'beats': [{'beat_index': i, 'event_id': beat['delivery_event_id'], 'voice_mode': 'silent', 'text': '', 'caption_units': [], 'duration_us': beat['duration_us']} for i, beat in enumerate(beats)]}
    return (story, document)

def visual_decision_prompt(requirement, candidates, actions, music, current_context, action_pictures, candidate_pictures, missing_pictures):
    return 'REDACTED_63' + json.dumps({'requirements': requirement, 'visual_candidates': visual_authoring_projection(candidates, actions), 'music': music, 'complete_editing_evidence': current_context, 'current_action_pictures': action_pictures, 'current_candidate_pictures': candidate_pictures, 'candidates_without_sample_picture': missing_pictures}, ensure_ascii=False)

def visual_decision_schema(music, candidates, *, actions=None):
    nullable = lambda value: {'anyOf': [value, {'type': 'null'}]}
    treatment_keys = ('framing', 'color', 'text', 'visual_effects', 'sound_effects', 'source_sound')
    part = {'candidate_id': {'type': 'string', 'enum': list(candidates)} if len(candidates) + len(music) <= 1000 else {'type': 'string'}, 'visual_intent': {'type': 'string', 'minLength': 1}, 'action_index': nullable({'type': 'integer', 'minimum': 0}), 'source_window': nullable({'type': 'object', 'REDACTED_20': False, 'properties': {key: {'type': 'integer', 'minimum': 0} for key in ('source_start_us', 'source_end_us')}, 'required': ['source_start_us', 'source_end_us']}), 'action_source_range': nullable({'type': 'object', 'REDACTED_20': False, 'properties': {key: {'type': 'integer', 'minimum': 0} for key in ('source_start_us', 'source_end_us')}, 'required': ['source_start_us', 'source_end_us']}), 'action_treatment': {'type': 'string', 'enum': ['normal', 'speed_ramp', 'freeze_accent']}, 'freeze_duration_us': nullable({'type': 'integer', 'minimum': 1}), 'freeze_position': nullable({'type': 'string', 'enum': ['apex', 'end']}), 'speed_shape': nullable({'type': 'object', 'REDACTED_20': False, 'properties': {k: {'type': 'number', 'minimum': 0.1, 'maximum': 10} for k in ('before', 'apex', 'after')}, 'required': ['before', 'apex', 'after']}), 'timing_basis': {'type': 'string', 'enum': ['music', 'action', 'visual'] if music else ['action', 'visual']}, 'duration_us': nullable({'type': 'integer', 'minimum': 1}), 'beat_count': nullable({'type': 'integer', 'minimum': 1}), 'source_audio': {'type': 'string', 'enum': ['mute', 'visible_ambience']}, 'source_volume': {'type': 'number', 'minimum': 0, 'maximum': 2}, 'creative_treatment': {'type': 'object', 'REDACTED_20': False, 'properties': {k: {'type': 'string'} for k in treatment_keys}, 'required': list(treatment_keys)}}
    if actions is not None and (not any((actions.get(key) for key in candidates))):
        for key in ('action_index', 'action_source_range', 'speed_shape', 'freeze_duration_us', 'freeze_position'):
            part[key] = {'type': 'null'}
        part['action_treatment'] = {'type': 'string', 'enum': ['normal']}
        part['timing_basis']['enum'] = [basis for basis in part['timing_basis']['enum'] if basis != 'action']
    properties = {'bgm_id': {'type': 'string', 'enum': ['', *music]}, 'start_beat': {'type': 'integer', 'minimum': 0}, 'visual_beats': {'type': 'array', 'minItems': 1, 'items': {'type': 'object', 'REDACTED_20': False, 'properties': part, 'required': list(part)}}}
    return {'type': 'object', 'REDACTED_20': False, 'properties': properties, 'required': list(properties)}

def validate_music_story(story: dict, materials: dict, operation: dict, slot: str) -> None:
    require_music_route(operation, slot)
    expected, _ = compile_music_artifacts(str(story.get('package_name', '')), slot, story.get('music_authoring_decision', {}), materials, operation, story.get('editing_learning'))
    for field in ('editing_route', 'editing_family', 'conversion_mode', 'music_clock', 'creative_goal', 'delivery_story', 'writing_context'):
        if story.get(field) != expected.get(field):
            raise StageContractError(f'{slot}REDACTED_64{field}REDACTED_65')

def validate_music_copy(story: dict, document: dict) -> None:
    slot = str(story.get('delivery_story', {}).get('slot', ''))
    if document.get('editing_route') != 'music_led' or document.get('voice_route') != 'silent' or document.get('story_id') != story.get('story_id') or (document.get('script') != '') or (document.get('resolved_voice_sequence') != []) or (document.get('music_clock') != story.get('music_clock')) or (document.get('creative_goal') != story.get('creative_goal')):
        raise StageContractError(f'{slot}REDACTED_66')
    expected = story.get('delivery_story', {}).get('beats', [])
    actual = document.get('beats', [])
    if len(actual) != len(expected) or not actual:
        raise StageContractError(f'{slot}REDACTED_67')
    for part, beat in zip(actual, expected, strict=True):
        if part.get('event_id') != beat['delivery_event_id'] or part.get('voice_mode') != 'silent' or part.get('text') != '' or (part.get('caption_units') != []) or (part.get('duration_us') != beat['duration_us']) or any((key in part for key in ('audio_path', 'speaker', 'original_audio'))):
            raise StageContractError(f'{slot}REDACTED_68')

def repair_existing_music_story(package_name, slot, story, materials, operation, runner, record_path, work, *, reference_context=None, reference_images=()):
    decision = copy.deepcopy(story['music_authoring_decision'])
    actions = decision['original_source_actions']
    available = usable_visuals(materials, operation)
    candidates = {key: available[key] for key in actions}
    fixed, calls = repair_overlapping_actions(decision, candidates, actions, runner, record_path, work, reference_context=reference_context, reference_images=reference_images)
    if not calls:
        return (story, None, 0)
    if normal_action_window_conflicts(fixed, candidates):
        raise StageContractError('REDACTED_69')
    rebuilt, document = compile_music_artifacts(package_name, slot, fixed, materials, operation, story.get('editing_learning'))
    rebuilt['direction_task_id'] = story['direction_task_id']
    return (rebuilt, document, calls)

def saved_uncommitted_music_decision(package_root, operation, slot, candidates=None):
    from scripts.content_package_gate import direction_task_binding_for_package
    from scripts.aheng_stage_contracts import stage_input_identities
    records = sorted((package_root / 'REDACTED_12').glob(f"REDACTED_70{operation['operation_id']}-{slot}REDACTED_71"), key=lambda path: path.stat().st_mtime_ns, reverse=True)
    if not records:
        return None
    task = direction_task_binding_for_package(package_root, slot=slot)
    inputs = stage_input_identities(package_root, 'direction', slot, consumer_document={'editing_route': 'music_led'})
    for path in records:
        record = json.loads(path.read_text(encoding='utf-8-sig'))
        work = record.get('work_identity', {})
        if record.get('exit_code') != 0 or record.get('error') or work.get('kind') != 'music_led_direction' or (work.get('operation_id') != operation['operation_id']) or (work.get('direction_task_id') != task['direction_task_id']) or (work.get('slot') != slot) or (work.get('requirements') != operation.get('user_text', '')) or (work.get('materials') != inputs) or (work.get('visual_authoring_projection_version') != 2):
            continue
        evidence = work.get('editing_evidence', {})
        if not evidence.get('creative_goal') or not evidence.get('material_observation_scope'):
            continue
        scope = evidence['material_observation_scope']
        if candidates is not None and any((key not in candidates for field in ('candidate_ids', 'action_candidate_ids') for key in scope.get(field, []))):
            continue
        answer = json.loads(record['response_text'])
        if candidates is not None and any((part.get('candidate_id') not in candidates for part in answer.get('visual_beats', []))):
            continue
        if not answer.get('visual_beats') or 'replacements' in answer:
            continue
        return {'work': work, 'decision': answer}
    return None

def publish_music_pair(package_root, slot, story, document, materials, operation):
    from scripts.aheng_stage_contracts import assert_current_stage, bind_stage_inputs, read_json, stage_input_identities, write_json_batch
    outputs = []
    for stage, artifact, path in (('direction', story, package_root / f'REDACTED_72{slot}_story.json'), ('copy', document, package_root / f'REDACTED_73{slot}_copy.json')):
        expected = stage_input_identities(package_root, stage, slot, consumer_document=artifact)
        bind_stage_inputs(package_root, stage, artifact, slot, expected=expected)
        write_json_batch({path: artifact}, allowed_root=package_root)
        saved = assert_current_stage(package_root, stage, slot)
        if stage == 'direction':
            validate_music_story(saved, materials, operation, slot)
        else:
            validate_music_copy(story, saved)
        outputs.append(str(path))
    return outputs

def author_music_artifacts(package_root: Path, package_name: str, slots: list[str], *, runner=None, timeout_seconds=900, model=None, upstream_selections=None) -> dict[str, Any]:
    from scripts.content_package_gate import current_operation_for_package, direction_task_binding_for_package
    from scripts.aheng_stage_contracts import assert_current_stage, bind_stage_inputs, read_json, stage_input_identities, write_json_batch
    from scripts.aheng_direction import validate_materials
    from scripts.aheng_editing_model import production_editing_context, select_goal_context
    from scripts.aheng_copy_authoring import CodexRunner
    if package_root.name != package_name:
        raise StageContractError('REDACTED_74')
    operation = current_operation_for_package(package_root)
    for slot in slots:
        require_music_route(operation, slot)
    validate_materials(package_root)
    materials = read_json(package_root / 'REDACTED_75')
    candidates = usable_visuals(materials, operation)
    if not candidates:
        raise StageContractError('REDACTED_76')
    outputs, calls = ([], 0)
    if runner is None:
        runner = CodexRunner(timeout_seconds=timeout_seconds, **{'model': model} if model else {})
    from scripts.aheng_trained_editing import production_editing_runner
    runner = production_editing_runner(runner)
    for slot in slots:
        context = production_editing_context('music_led', operation=operation, slot=slot)
        upstream_selection = (upstream_selections or {}).get(slot)
        existing_work = existing_visual_work(package_root, operation, slot)
        story = None
        try:
            story = assert_current_stage(package_root, 'direction', slot)
            validate_music_story(story, materials, operation, slot)
        except (StageContractError, OSError):
            story = None
        music_key = f"{operation['operation_id']}:{slot}"
        prior_tracks = set()
        if story is None and existing_work is None and (not any((package_root / 'REDACTED_12').glob(f"REDACTED_77{operation['operation_id']}-{slot}REDACTED_71"))):
            for sibling in operation.get('scope_slots', []):
                sibling_path = package_root / 'REDACTED_4' / f'{sibling}_story.json'
                if sibling != slot and sibling_path.is_file():
                    other = read_json(sibling_path)
                    if not other.get('workflow_rejection') and other.get('music_clock', {}).get('bgm_id'):
                        prior_tracks.add(other['music_clock']['bgm_id'])
            if prior_tracks:
                from scripts.aheng_bgm_database import load_bgm_database
                if not set(load_bgm_database()).difference(prior_tracks):
                    prior_tracks.clear()
        music = model_bgm_catalog(selection_key=music_key, excluded_ids=prior_tracks, selected_id=str((story or {}).get('music_authoring_decision', {}).get('bgm_id') or ''), retained_ids=[row['selection']['bgm_id'] for row in (existing_work or {}).get('packaging', {}).get('bgm', []) if row.get('selection', {}).get('bgm_id')])
        if story is not None:
            if normal_action_window_conflicts(story['music_authoring_decision'], candidates):
                current_context, reference_images = bound_music_reference(operation, context)
                from scripts.aheng_edit_intent import source_action_catalog
                if story.get('creative_goal', {}).get('selected_work'):
                    from scripts.aheng_editing_model import context_for_goal, attach_selected_reference_evidence
                    current_context = context_for_goal(current_context, story['creative_goal'])
                    reference_images = attach_selected_reference_evidence(current_context, reference_images)
                original_actions = story['music_authoring_decision']['original_source_actions']
                scoped_candidates = {key: candidates[key] for key in original_actions}
                action_candidates = {key: row for key, row in scoped_candidates.items() if original_actions[key]}
                _, action_records = source_action_catalog(package_root, action_candidates, runner=runner, include_records=True)
                action_pictures, reference_images = action_picture_evidence(scoped_candidates, original_actions, action_records, reference_images)
                candidate_pictures, _, reference_images = non_action_picture_evidence(scoped_candidates, original_actions, action_records, reference_images, package_root=package_root)
                repair_work = {'operation_id': operation['operation_id'], 'slot': slot, 'music_catalog': music, 'editing_evidence': current_context, 'current_action_pictures': action_pictures, 'current_candidate_pictures': candidate_pictures}
                story, repaired_copy, repair_calls = repair_existing_music_story(package_name, slot, story, materials, operation, runner, package_root / f"REDACTED_78{operation['operation_id']}-{slot}REDACTED_7", repair_work, reference_context=current_context, reference_images=reference_images)
                calls += repair_calls
                if repair_calls:
                    for stage, artifact, path in (('direction', story, package_root / f'REDACTED_72{slot}_story.json'), ('copy', repaired_copy, package_root / f'REDACTED_73{slot}_copy.json')):
                        expected = stage_input_identities(package_root, stage, slot, consumer_document=artifact)
                        bind_stage_inputs(package_root, stage, artifact, slot, expected=expected)
                        write_json_batch({path: artifact}, allowed_root=package_root)
                        saved = assert_current_stage(package_root, stage, slot)
                        if stage == 'direction':
                            validate_music_story(saved, materials, operation, slot)
                        else:
                            validate_music_copy(story, saved)
            _, document = compile_music_artifacts(package_name, slot, story['music_authoring_decision'], materials, operation, story.get('editing_learning'))
            try:
                saved_copy = assert_current_stage(package_root, 'copy', slot)
                validate_music_copy(story, saved_copy)
            except (StageContractError, OSError):
                expected = stage_input_identities(package_root, 'copy', slot, consumer_document=document)
                bind_stage_inputs(package_root, 'copy', document, slot, expected=expected)
                write_json_batch({package_root / f'REDACTED_73{slot}_copy.json': document}, allowed_root=package_root)
                validate_music_copy(story, assert_current_stage(package_root, 'copy', slot))
            outputs.extend([str(package_root / f'REDACTED_72{slot}_story.json'), str(package_root / f'REDACTED_73{slot}_copy.json')])
            continue
        current_context, reference_images = bound_music_reference(operation, context)
        current_context['other_work_goals'] = other_work_goals(package_root, slot)
        local_edit = None
        if existing_work is not None:
            from scripts.content_package_gate import guard_package, verified_story_revision_project
            active = guard_package(package_name, 'build')
            project = active.get('evidence', {}).get('jianying_projects', {}).get(slot)
            if project and Path(project['plan']['path']).resolve() == (package_root / 'REDACTED_6' / f'{slot}REDACTED_7').resolve():
                draft = Path(project['path'])
                if (draft / 'draft_content.json').is_file():
                    project = verified_story_revision_project(active, slot)
                    changes = native_revision_parameters(draft)
                    if changes:
                        existing_work['saved_native_timeline'] = changes
            current_context['existing_visual_work'] = existing_work
        prior_story_path = package_root / f'REDACTED_72{slot}_story.json'
        if prior_story_path.is_file():
            prior_story = read_json(prior_story_path)
            rejection = prior_story.get('workflow_rejection', {})
            if rejection.get('operation_id') == operation['operation_id']:
                current_context['repair_requirement'] = {'reason': rejection.get('reason', ''), 'source': rejection.get('source', '')}
                prior_decision = prior_story.get('music_authoring_decision', {})
                local_edit = reviewed_local_edit(package_root, prior_story, rejection, operation, slot)
                if local_edit:
                    prior_decision = local_edit['decision']
                    current_context['repair_requirement']['reviewed_detail'] = local_edit['reviewed_reason']
                current_context['prior_visual_edit'] = {key: copy.deepcopy(prior_decision[key]) for key in ('bgm_id', 'start_beat', 'visual_beats') if key in prior_decision}
        resumed = saved_uncommitted_music_decision(package_root, operation, slot, candidates) if not local_edit and (not prior_story_path.is_file()) and (not current_context.get('repair_requirement')) else None
        if local_edit:
            from scripts.aheng_editing_model import context_for_goal
            fixed_music = str(local_edit['decision'].get('bgm_id') or '')
            music = model_bgm_catalog(selection_key=music_key, selected_id=fixed_music) if fixed_music else {}
            current_context = context_for_goal(current_context, local_edit['decision']['creative_goal'])
            parts = local_edit['decision']['visual_beats']
            observed_pool = local_edit['decision'].get('original_source_actions', {})
            current_context['material_observation_scope'] = {'candidate_ids': list(dict.fromkeys([p['candidate_id'] for p in parts] + [key for key in observed_pool if key in candidates])), 'action_candidate_ids': list(dict.fromkeys([p['candidate_id'] for p in parts if p.get('action_index') is not None] + [key for key, values in observed_pool.items() if values and key in candidates]))}
        elif resumed:
            from scripts.aheng_editing_model import context_for_goal
            evidence = resumed['work']['editing_evidence']
            current_context = context_for_goal(current_context, evidence['creative_goal'])
            current_context['material_observation_scope'] = copy.deepcopy(evidence['material_observation_scope'])
            for key in ('upstream_shot_candidates', 'upstream_music'):
                if key in evidence:
                    current_context[key] = copy.deepcopy(evidence[key])
            music = model_bgm_catalog(selection_key=music_key, selected_id=resumed['decision']['bgm_id'])
        else:
            current_context = select_goal_context(current_context, visual_authoring_projection(candidates), operation.get('user_text', ''), runner=runner, response_record_path=package_root / f"REDACTED_79{operation['operation_id']}-{slot}REDACTED_7", images=reference_images, select_materials=True, music_candidates=music if existing_work is None and upstream_selection is None else None)
        scope = current_context['material_observation_scope']
        upstream_request = current_context.get('upstream_editing_request')
        if upstream_selection is None and upstream_request and upstream_request['bgm_id']:
            from scripts.aheng_edit_intent import select_with_cutclaw
            multi = sum((route == 'music_led' for route in operation.get('editing_routes_by_slot', {}).values())) > 1
            pool_candidates = dict(sorted(candidates.items())) if multi else {key: candidates[key] for key in scope['candidate_ids']}
            upstream_selection = select_with_cutclaw(package_root, pool_candidates, music, upstream_request, json.dumps({'user_requirement': operation.get('user_text', ''), 'creative_goal': current_context['creative_goal'], 'registered_user_content': current_context.get('registered_user_content', []), **({'preferred_source_windows': [[candidates[cid][k] for k in ('source_id', 'source_start_us', 'source_end_us')] for cid in scope['candidate_ids']], 'previous_subjects': [r['creative_goal'].get('content_subject', '') for r in current_context.get('other_work_goals', [])]} if multi else {})}, ensure_ascii=False), **{'shared_library': True} if multi else {})
        if upstream_selection is not None:
            if local_edit or existing_work is not None:
                raise StageContractError('REDACTED_80')
            from scripts.aheng_edit_intent import bind_cutclaw_selection, bind_cutclaw_music
            music_binding = bind_cutclaw_music(upstream_selection, music)
            music = {music_binding['bgm_id']: music[music_binding['bgm_id']]}
            current_context['upstream_music'] = music_binding
            selected = bind_cutclaw_selection(upstream_selection, candidates, {row['source_id']: package_root / row['source_id'] for row in candidates.values()})
            current_context['upstream_shot_candidates'] = selected
            scope['candidate_ids'] = list(dict.fromkeys([*scope['candidate_ids'], *(shot['candidate_id'] for shot in selected)]))
        selected_candidates = {key: candidates[key] for key in scope['candidate_ids']}
        action_candidates = {key: candidates[key] for key in scope['action_candidate_ids']}
        from scripts.aheng_edit_intent import source_action_catalog
        observed_actions, action_records = source_action_catalog(package_root, action_candidates, runner=runner, include_records=True)
        from scripts.aheng_materials import refresh_observed_action_materials
        from scripts.aheng_edit_intent import project_source_actions
        materials = refresh_observed_action_materials(package_root, materials, action_records)
        candidates = usable_visuals(materials, operation)
        for key, candidate in candidates.items():
            observed = candidate.get('action_observation')
            if not observed:
                continue
            source = candidate['source_id']
            action = observed['action']
            if any((c['source_id'] == source and any((a['source_start_us'] == action['source_start_us'] and a['source_end_us'] == action['source_end_us'] for a in observed_actions.get(cid, []))) for cid, c in action_candidates.items())):
                selected_candidates[key] = candidate
                action_candidates[key] = candidate
        observed_actions = project_source_actions(action_candidates, action_records)
        actions = {key: observed_actions.get(key, []) for key in selected_candidates}
        if local_edit:
            actions.update({key: copy.deepcopy(value) for key, value in local_edit['decision']['original_source_actions'].items() if key in action_candidates})
        from scripts.aheng_edit_intent import source_audio_catalog
        current_context['current_source_audio'] = source_audio_catalog(package_root, selected_candidates, actions)
        action_pictures, reference_images = action_picture_evidence(selected_candidates, actions, action_records, reference_images)
        candidate_pictures, missing_pictures, reference_images = non_action_picture_evidence(selected_candidates, actions, action_records, reference_images, package_root=package_root)
        current_context['candidates_without_continuous_action_observation'] = [key for key in selected_candidates if key not in observed_actions]
        from scripts.aheng_editing_model import attach_selected_reference_evidence
        reference_images = attach_selected_reference_evidence(current_context, reference_images)
        task = direction_task_binding_for_package(package_root, slot=slot)
        work = {'kind': 'music_led_direction', 'operation_id': operation['operation_id'], 'direction_task_id': task['direction_task_id'], 'slot': slot, 'visual_authoring_projection_version': 2, 'materials': stage_input_identities(package_root, 'direction', slot, consumer_document={'editing_route': 'music_led'}), 'requirements': operation.get('user_text', ''), 'candidate_ids': list(selected_candidates), 'editing_evidence': current_context, 'music_catalog': music, 'original_source_actions': actions, 'current_action_pictures': action_pictures, 'current_candidate_pictures': candidate_pictures, 'candidates_without_sample_picture': missing_pictures}
        prompt = visual_decision_prompt(operation.get('user_text', ''), selected_candidates, actions, music, current_context, action_pictures, candidate_pictures, missing_pictures)
        schema = visual_decision_schema(music, selected_candidates, actions=actions)
        if current_context.get('upstream_shot_candidates'):
            prompt += 'REDACTED_81'
        if local_edit:
            schema = local_visual_repair_schema(selected_candidates, local_edit['indices'])
            work['local_repair_indices'] = local_edit['indices']
            prompt += 'REDACTED_82' + json.dumps(local_edit['indices']) + 'REDACTED_83'
        if resumed and resumed['work']['materials'] == work['materials'] and (resumed['work']['editing_evidence'].get('upstream_shot_candidates') == current_context.get('upstream_shot_candidates')) and (resumed['work']['editing_evidence'].get('upstream_music') == current_context.get('upstream_music')) and (resumed['work']['original_source_actions'] == actions) and (resumed['work']['candidate_ids'] == work['candidate_ids']):
            decision = copy.deepcopy(resumed['decision'])
        else:
            decision = runner(prompt, schema, response_record_path=package_root / f"REDACTED_84{operation['operation_id']}-{slot}REDACTED_7", work_identity=work, **{'images': reference_images} if reference_images else {})
            calls += 1
        if local_edit:
            decision = merge_local_visual_repair(local_edit, decision)
        decision['creative_goal'] = copy.deepcopy(current_context['creative_goal'])
        decision['original_source_actions'] = actions
        if current_context.get('upstream_shot_candidates'):
            decision['upstream_music'] = copy.deepcopy(current_context['upstream_music'])
            suggestion = (resumed['work']['editing_evidence'] if resumed else current_context).get('upstream_editing_request')
            if suggestion and suggestion.get('bgm_id') == decision['bgm_id']:
                decision['upstream_music']['suggested_duration_us'] = suggestion['target_duration_us']
        decision['source_audio_observations'] = copy.deepcopy(current_context['current_source_audio'])
        decision, repair_calls = repair_overlapping_actions(decision, selected_candidates, actions, runner, package_root / f"REDACTED_85{operation['operation_id']}-{slot}REDACTED_7", work, reference_context=current_context, reference_images=reference_images)
        calls += repair_calls
        story, document = compile_music_artifacts(package_name, slot, decision, materials, operation, editing_learning_projection(current_context))
        story['direction_task_id'] = task['direction_task_id']
        if local_edit and local_edit.get('baseline_plan'):
            baseline_path = package_root / 'REDACTED_12' / 'operations' / operation['operation_id'] / f"{slot}REDACTED_86{local_edit['baseline_plan_digest'][:24]}REDACTED_7"
            if not baseline_path.is_file():
                write_json_batch({baseline_path: local_edit['baseline_plan']}, allowed_root=package_root)
            else:
                existing, expected = (read_json(baseline_path), copy.deepcopy(local_edit['baseline_plan']))
                for plan in (existing, expected):
                    plan.get('REDACTED_87', {}).pop('committed_modified_ns', None)
                if existing != expected:
                    raise StageContractError('REDACTED_88')
            story['local_visual_repair'] = {'operation_id': operation['operation_id'], 'review_source': local_edit['review_source'], 'reviewed_reason': local_edit['reviewed_reason'], 'indices': local_edit['indices'], 'baseline_plan_path': str(baseline_path), 'baseline_plan_sha256': hashlib.sha256(baseline_path.read_bytes()).hexdigest()}
        outputs.extend(publish_music_pair(package_root, slot, story, document, materials, operation))
    return {'ok': True, 'slots': slots, 'completed_stages': ['direction', 'copy'], 'model_call_count': calls, 'outputs': outputs, 'editing_route': 'music_led'}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('author', choices=['author'])
    parser.add_argument('REDACTED_89', type=Path, required=True)
    parser.add_argument('REDACTED_90', required=True)
    parser.add_argument('REDACTED_91', action='append', required=True)
    parser.add_argument('REDACTED_92', type=int, default=900)
    parser.add_argument('REDACTED_93')
    args = parser.parse_args()
    result = author_music_artifacts(args.package_root.resolve(), args.package_name, args.slot, timeout_seconds=args.timeout_seconds, model=args.model)
    print(json.dumps(result, ensure_ascii=False))
if __name__ == '__main__':
    main()
