from __future__ import annotations
import copy
import math
import json
import hashlib
import subprocess
from pathlib import Path
CUSTOM_CURVE_ID = 'REDACTED_985'

def points_of(curve):
    points = curve.get('speed_points', [])
    if len(points) < 2:
        raise ValueError('REDACTED_986')
    previous = -1.0
    for point in points:
        x, y = (float(point['x']), float(point['y']))
        if not math.isfinite(x) or not math.isfinite(y) or (not previous < x <= 1) or (not 0.1 <= y <= 10):
            raise ValueError('REDACTED_987')
        previous = x
    if float(points[0]['x']) != 0 or float(points[-1]['x']) != 1:
        raise ValueError('REDACTED_988')
    return points

def curve_average(curve):
    points = points_of(curve)
    return 1 / sum(((b['x'] - a['x']) / ((a['y'] + b['y']) / 2) for a, b in zip(points, points[1:])))

def action_speed_curve(action, source_start_us, source_end_us, target_duration_us):
    start, end = (int(source_start_us), int(source_end_us))
    p, q = (int(action['apex_start_us']), int(action['apex_end_us']))
    if not start < p <= q < end or target_duration_us <= 0:
        raise ValueError('REDACTED_989')
    if action.get('treatment') == 'freeze_accent':
        raise ValueError('REDACTED_990')
    duration = end - start
    left, right = ((p - start) / duration, (q - start) / duration)
    guard = min(0.1, left / 2, (1 - right) / 2)
    shape = action.get('speed_shape')
    if shape is None:
        before, apex, after = (1.8, 0.35, 1.5)
    else:
        before, apex, after = (float(shape[name]) for name in ('before', 'apex', 'after'))
        if not all((math.isfinite(rate) and 0.1 <= rate <= 10 for rate in (before, apex, after))):
            raise ValueError('REDACTED_991')
    pairs = [(0.0, before), (left - guard, before), (left, apex)]
    if right > left:
        pairs.append((right, apex))
    pairs.extend([(right + guard, after), (1.0, after)])
    curve = {'id': CUSTOM_CURVE_ID, 'source_platform': 0, 'name': 'REDACTED_992', 'speed_points': [{'x': x, 'y': y} for x, y in pairs]}
    scale = duration / target_duration_us / curve_average(curve)
    for point in curve['speed_points']:
        point['y'] *= scale
    points_of(curve)
    return curve

def fit_curve_duration(curve, source_duration_us, target_duration_us):
    fitted = copy.deepcopy(curve)
    scale = source_duration_us / target_duration_us / curve_average(curve)
    for point in fitted['speed_points']:
        point['y'] *= scale
    points_of(fitted)
    return fitted

def source_offset_to_target_us(curve, source_offset_us, source_duration_us, target_duration_us):
    x = source_offset_us / source_duration_us
    if not 0 <= x <= 1:
        raise ValueError('REDACTED_993')
    points = points_of(curve)
    elapsed = 0.0
    total = 1 / curve_average(curve)
    for a, b in zip(points, points[1:]):
        width = max(0.0, min(x, b['x']) - a['x'])
        elapsed += width / ((a['y'] + b['y']) / 2)
        if x <= b['x']:
            break
    return round(target_duration_us * elapsed / total)

def target_offset_to_source_us(curve, target_offset_us, source_duration_us, target_duration_us):
    if not 0 <= target_offset_us <= target_duration_us:
        raise ValueError('REDACTED_994')
    if target_offset_us == target_duration_us:
        return source_duration_us
    points = points_of(curve)
    remaining = target_offset_us / target_duration_us / curve_average(curve)
    for a, b in zip(points, points[1:]):
        average = (a['y'] + b['y']) / 2
        duration = (b['x'] - a['x']) / average
        if remaining <= duration:
            return round(source_duration_us * (a['x'] + remaining * average))
        remaining -= duration
    return source_duration_us

def slice_native_curve(curve, left_fraction, right_fraction, source_duration_us, target_duration_us):
    points = points_of(curve)

    def speed_at(x):
        for a, b in zip(points, points[1:]):
            if a['x'] <= x <= b['x']:
                return a['y'] + (b['y'] - a['y']) * (x - a['x']) / (b['x'] - a['x'])
        raise ValueError('REDACTED_995')
    selected = [{'x': left_fraction, 'y': speed_at(left_fraction)}, *[copy.deepcopy(p) for p in points if left_fraction < p['x'] < right_fraction], {'x': right_fraction, 'y': speed_at(right_fraction)}]
    for point in selected:
        point['x'] = (point['x'] - left_fraction) / (right_fraction - left_fraction)
    selected[0]['x'], selected[-1]['x'] = (0.0, 1.0)
    child = {**copy.deepcopy(curve), 'speed_points': selected}
    return fit_curve_duration(child, source_duration_us, target_duration_us)

class NativeCurveSpeed:

    def __init__(self, original, curve, average):
        self.global_id = original.global_id
        self.speed = average
        self.curve = copy.deepcopy(curve)

    def export_json(self):
        return {'id': self.global_id, 'type': 'speed', 'mode': 1, 'speed': self.speed, 'curve_speed': copy.deepcopy(self.curve)}

def apply_native_curve(project, segment, curve):
    average = curve_average(curve)
    source_duration = int(segment.source_timerange.duration)
    target_duration = int(segment.target_timerange.duration)
    if abs(source_duration / average - target_duration) > 1000:
        raise ValueError('REDACTED_996')
    old = segment.speed
    speed = NativeCurveSpeed(old, curve, source_duration / target_duration)
    materials = project.script.materials.speeds
    matches = [i for i, item in enumerate(materials) if item.global_id == old.global_id]
    if len(matches) != 1:
        raise ValueError('REDACTED_997')
    materials[matches[0]] = speed
    segment.speed = speed
    return speed.export_json()

def probe_freeze_frame(source, requested_us):
    start, end = (requested_us / 1000000.0, requested_us / 1000000.0 + 1)
    command = ['ffprobe', 'REDACTED_998', 'error', 'REDACTED_999', 'REDACTED_1000', 'REDACTED_1001', f'{start:.6f}%{end:.6f}', 'REDACTED_1002', 'REDACTED_1003', 'REDACTED_1004', 'json', str(source)]
    result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', check=True)
    times = sorted({round(float(row['best_effort_timestamp_time']) * 1000000.0) for row in json.loads(result.stdout).get('frames', []) if row.get('best_effort_timestamp_time') is not None})
    candidates = [i for i, t in enumerate(times[:-1]) if t >= requested_us - 1]
    if not candidates:
        raise ValueError('REDACTED_1005')
    index = candidates[0]
    return {'source_time_us': times[index], 'source_end_us': times[index + 1]}

def native_end_freeze_frame(source, start_us, end_us):
    command = ['ffprobe', 'REDACTED_998', 'error', 'REDACTED_999', 'REDACTED_1000', 'REDACTED_1001', f'{max(start_us, end_us - 1000000) / 1000000.0:.6f}%{(end_us + 1000000) / 1000000.0:.6f}', 'REDACTED_1002', 'REDACTED_1003', 'REDACTED_1004', 'json', str(source)]
    result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', check=True)
    times = sorted({round(float(row['best_effort_timestamp_time']) * 1000000.0) for row in json.loads(result.stdout).get('frames', []) if row.get('best_effort_timestamp_time') is not None})
    frames = [(a, b) for a, b in zip(times, times[1:]) if start_us < a < b <= end_us]
    if not frames:
        raise ValueError('REDACTED_1006')
    a, b = frames[-1]
    return {'source_time_us': a, 'source_end_us': b}

def native_freeze_spans(span, action):
    from scripts.aheng_program_model import build_source_timeline_mapping
    a, b = (action['legal_start_us'], action['legal_end_us'])
    position = action.get('freeze_position') or 'apex'
    if position not in {'apex', 'end'}:
        raise ValueError('REDACTED_1007')
    frame = native_end_freeze_frame(span['source_path'], a, b) if position == 'end' else probe_freeze_frame(span['source_path'], action['apex_start_us'])
    f, g = (frame['source_time_us'], frame['source_end_us'])
    t0, t1 = (span['timeline_start_us'], span['timeline_end_us'])
    hold = action.get('freeze_duration_us')
    if not (a < f < g <= b if position == 'end' else a < f < g < b) or not isinstance(hold, int) or isinstance(hold, bool) or (not 0 < hold < t1 - t0):
        raise ValueError('REDACTED_1008')
    moving = t1 - t0 - hold
    pre = moving if position == 'end' else round(moving * (f - a) / (f - a + (b - g)))
    if not 0 < pre <= moving or (position == 'apex' and pre == moving):
        raise ValueError('REDACTED_1009')
    parts = [('approach', a, f, t0, t0 + pre), ('hold', f, g, t0 + pre, t0 + pre + hold)]
    if position == 'apex':
        parts.append(('release', g, b, t0 + pre + hold, t1))
    children = []
    for name, s0, s1, u, v in parts:
        child = copy.deepcopy(span)
        child.update(visual_span_id=f"{span['visual_span_id']}-{name}", timeline_start_us=u, timeline_end_us=v, source_start_us=s0, source_end_us=s1, playback_rate=round((s1 - s0) / (v - u), 9), action_parent_span_id=span['visual_span_id'], action_execution='native_frame_hold')
        child.pop('speed_curve', None)
        if 'display_source_start_us' in child:
            child['display_source_start_us'] = s0
        if name == 'hold':
            child['freeze_frame'] = frame
            child['action_highlight'] = copy.deepcopy(action)
            child['action_apex_timeline_us'] = u
            child['action_apex_timing_source'] = 'actual_source_frame_hold_start'
        else:
            rate = (s1 - s0) / (v - u)
            child['speed_curve'] = {'id': CUSTOM_CURVE_ID, 'source_platform': 0, 'name': 'REDACTED_992', 'speed_points': [{'x': 0.0, 'y': rate}, {'x': 1.0, 'y': rate}]}
            points_of(child['speed_curve'])
        child['source_timeline_mapping'] = build_source_timeline_mapping(child)
        children.append(child)
    return children

def extract_native_freeze(source, frame, directory):
    source = Path(source).resolve()
    stat = source.stat()
    identity = {'source': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, **frame}
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:24]
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f'{key}REDACTED_1010'
    timestamp = frame['source_time_us'] / 1000000.0
    if not (target.is_file() and target.with_suffix('REDACTED_454').is_file()):
        command = ['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'info', 'REDACTED_1013', f'{timestamp:.6f}', 'REDACTED_1014', 'REDACTED_1015', str(source), 'REDACTED_1016', 'REDACTED_1017', f'REDACTED_1018{timestamp - 1e-06:.6f}REDACTED_1019', 'REDACTED_1020', '1', 'REDACTED_1021', str(target)]
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace', check=True)
        import re
        times = re.findall('REDACTED_1022', result.stderr)
        if not times or abs(round(float(times[0]) * 1000000.0) - frame['source_time_us']) > 2:
            raise ValueError('REDACTED_1023')
        target.with_suffix('REDACTED_454').write_text(json.dumps({**identity, 'actual_pts_us': round(float(times[0]) * 1000000.0)}, ensure_ascii=False), encoding='utf-8')
    return (target, {'kind': 'native_freeze_frame', 'source_path': str(source), 'source_start_us': frame['source_time_us'], 'source_end_us': frame['source_end_us'], 'proxy_path': str(target), 'original_resolution': True})

def _fit_normal_action_start(earliest, latest, duration, preferred, occupied):
    available = [(earliest, latest)]
    for start, end in occupied:
        next_available = []
        for low, high in available:
            if low <= min(high, start - duration):
                next_available.append((low, min(high, start - duration)))
            if max(low, end) <= high:
                next_available.append((max(low, end), high))
        available = next_available
    if not available:
        return None
    options = [min(max(preferred, low), high) for low, high in available]
    return min(options, key=lambda value: abs(value - preferred))

def apply_story_actions(visual_program, story, materials, audio_program):
    if not any((beat.get('action_highlight') is not None for beat in story.get('delivery_story', {}).get('beats', []))):
        return visual_program
    from scripts.aheng_program_model import build_source_timeline_mapping, validate_visual_program
    result = copy.deepcopy(visual_program)
    candidates = {row['candidate_id']: row for row in materials['visual_candidates']}
    action_by_event = {beat['delivery_event_id']: beat.get('action_highlight') for beat in story.get('delivery_story', {}).get('beats', [])}
    completed_events = set()
    for beat in story.get('delivery_story', {}).get('beats', []):
        action = beat.get('action_highlight')
        if action is None:
            continue
        event_id = beat['delivery_event_id']
        spans = [s for s in result['spans'] if event_id in s.get('supports_delivery_event_ids', [])]
        if len(spans) != 1:
            holds = [s for s in spans if s.get('freeze_frame')]
            expected_parts = 2 if action.get('freeze_position') == 'end' else 3
            if len(spans) == expected_parts and all((s.get('action_execution') == 'native_frame_hold' for s in spans)) and (len(holds) == 1) and (holds[0].get('action_highlight') == action) and (holds[0]['timeline_end_us'] - holds[0]['timeline_start_us'] == action.get('freeze_duration_us')):
                continue
            raise ValueError('REDACTED_1024')
        span = spans[0]
        if span['visual_candidate_id'] not in beat['visual_candidate_ids']:
            raise ValueError('REDACTED_1025')
        candidate = candidates[span['visual_candidate_id']]
        start, end = (action['legal_start_us'], action['legal_end_us'])
        if not candidate['source_start_us'] <= start < end <= candidate['source_end_us']:
            raise ValueError('REDACTED_1026')
        if not action['complete_action'] or not action['complete_in_candidate']:
            raise ValueError('REDACTED_1027')
        if action['treatment'] == 'freeze_accent':
            index = result['spans'].index(span)
            result['spans'][index:index + 1] = native_freeze_spans(span, action)
            continue
        if action['treatment'] == 'normal':
            duration = span['timeline_end_us'] - span['timeline_start_us']
            earliest = max(candidate['source_start_us'], end - duration)
            latest = min(start, candidate['source_end_us'] - duration)
            if earliest > latest:
                raise ValueError('REDACTED_1028')
            occupied = []
            for other in result['spans']:
                if other is span or other['source_path'] != span['source_path']:
                    continue
                other_events = other.get('supports_delivery_event_ids', [])
                other_action = next((action_by_event.get(event) for event in other_events if action_by_event.get(event)), None)
                if other_action and (not any((event in completed_events for event in other_events))):
                    occupied.append((other_action['legal_start_us'], other_action['legal_end_us']))
                else:
                    occupied.append((other['source_start_us'], other['source_end_us']))
            fitted_start = _fit_normal_action_start(earliest, latest, duration, span['source_start_us'], occupied)
            if fitted_start is None:
                raise ValueError('REDACTED_1029')
            span.update(source_start_us=fitted_start, source_end_us=fitted_start + duration, playback_rate=1.0)
            span.pop('speed_curve', None)
            span['action_apex_timeline_us'] = span['timeline_start_us'] + action['apex_start_us'] - fitted_start
            span['action_apex_timing_source'] = 'observed_source_pts_at_normal_speed'
            if 'display_source_start_us' in span:
                span['display_source_start_us'] = fitted_start
            span['source_timeline_mapping'] = build_source_timeline_mapping(span)
            span['action_highlight'] = copy.deepcopy(action)
            completed_events.add(event_id)
            continue
        curve = action_speed_curve(action, start, end, span['timeline_end_us'] - span['timeline_start_us'])
        span.update(source_start_us=start, source_end_us=end, playback_rate=round((end - start) / (span['timeline_end_us'] - span['timeline_start_us']), 9), speed_curve=curve, action_highlight=copy.deepcopy(action))
        span['action_apex_timeline_us'] = span['timeline_start_us'] + source_offset_to_target_us(curve, action['apex_start_us'] - start, end - start, span['timeline_end_us'] - span['timeline_start_us'])
        span['action_apex_timing_source'] = 'sampled_source_pts_and_native_section_mean_estimate'
        if 'display_source_start_us' in span:
            span['display_source_start_us'] = start
        span['source_timeline_mapping'] = build_source_timeline_mapping(span)
        completed_events.add(event_id)
    validate_visual_program(result, audio_program)
    for index, span in enumerate(result['spans']):
        for previous in result['spans'][:index]:
            if span['source_path'] == previous['source_path'] and max(span['source_start_us'], previous['source_start_us']) < min(span['source_end_us'], previous['source_end_us']):
                raise ValueError('REDACTED_1030')
    return result
