from __future__ import annotations
import copy
from fractions import Fraction
import math
import json
from pathlib import Path
import struct
import wave

class NativeClockError(ValueError):
    pass

def frame_realization_for_build(project):
    path = Path(project['transaction']['path']) / 'build_result.json'
    build = json.loads(path.read_bytes())
    if build.get('plan') != project['plan']:
        raise NativeClockError('REDACTED_1')
    return build.get('native_frame_realization')

class FrameClock:

    def __init__(self, fps, frame_extensions=()):
        self.fps = Fraction(str(fps))
        if not 0 < self.fps <= 240:
            raise NativeClockError('REDACTED_2')
        self.frame_us = Fraction(1000000, 1) / self.fps
        self.frame_extensions = list(frame_extensions)

    def time(self, index):
        return int(index * self.frame_us)

    def index(self, microseconds):
        value = Fraction(microseconds)
        if value < 0:
            raise NativeClockError('REDACTED_3')
        index = math.ceil(value / self.frame_us)
        if index and self.time(index - 1) == value:
            return index - 1
        return index

    def at(self, microseconds):
        index = self.index(microseconds)
        return self.time(index + sum((row['frames'] for row in self.frame_extensions if row['at_frame'] <= index)))

    def count(self, timerange):
        start = int(timerange.get('start', 0))
        return self.index(start + int(timerange['duration'])) - self.index(start)

    def span(self, timerange):
        start = int(timerange.get('start', 0))
        end = start + int(timerange['duration'])
        first, last = (self.index(start), self.index(end))
        if last <= first:
            raise NativeClockError(f'REDACTED_4{self.fps}REDACTED_5{first}REDACTED_6{last}')
        begin, finish = (self.at(start), self.at(end))
        return {'start': begin, 'duration': finish - begin}

def omit_zero_frame_speaker_fragments(schedule, fps, protected_span_ids=()):
    clock = FrameClock(fps)
    retained, omitted = ([], [])
    for index, item in enumerate(schedule):
        span = item['span']
        start, duration = (item['target_start_us'], item['duration_us'])
        span_id = span['visual_span_id']
        if 0 < index < len(schedule) - 1 and duration > 0 and (span.get('role') == 'speaker_anchor') and (span.get('audio_policy') == 'mute') and (not span.get('picture_windows')) and (span.get('freeze_frame') is None) and (span.get('speed_curve') is None) and (span_id not in protected_span_ids) and (clock.index(start) == clock.index(start + duration)):
            previous, following = (schedule[index - 1], schedule[index + 1])
            next_span = following['span']
            if previous['target_start_us'] + previous['duration_us'] == start and following['target_start_us'] == start + duration and (next_span.get('role') == 'speaker_anchor') and (next_span.get('audio_policy') == 'mute') and (span.get('source_path') == next_span.get('source_path')) and (span.get('visual_candidate_id') == next_span.get('visual_candidate_id')) and (span.get('supports_audio_segment_ids') == next_span.get('supports_audio_segment_ids')) and (clock.count({'start': following['target_start_us'], 'duration': following['duration_us']}) > 0):
                omitted.append({'visual_span_id': span_id, 'target_start_us': start, 'duration_us': duration, 'frame': clock.index(start)})
                continue
        retained.append(item)
    return (retained, omitted)

def expression_sound_on_native_clock(item, fps):
    anchor = item.get('selection', {}).get('anchor', {})
    if not isinstance(anchor.get('time_us'), int) or isinstance(anchor.get('time_us'), bool):
        raise NativeClockError('REDACTED_7')
    clock = FrameClock(fps)
    realized = copy.deepcopy(item)
    native_anchor = clock.at(anchor['time_us'])
    shift = native_anchor - anchor['time_us']
    realized['start_us'] = int(item['start_us']) + shift
    fit = realized.get('selection', {}).get('window_fit')
    if fit and fit.get('mode') in {'continuous_action', 'short_cue'}:
        native_window_end = clock.at(fit['timeline_end_us'])
        if int(item.get('duration_us', 0)) > 0 and native_window_end <= realized['start_us']:
            native_window_end = clock.time(clock.index(realized['start_us']) + 1)
        fit['timeline_end_us'] = native_window_end
        realized['duration_us'] = min(int(item['duration_us']), fit['timeline_end_us'] - realized['start_us'])
    realized['native_anchor_realization'] = {'authored_anchor_us': anchor['time_us'], 'native_anchor_us': native_anchor, 'authored_start_us': int(item['start_us']), 'shift_us': shift, 'authored_sound_offset_us': item['selection'].get('sound_offset_us', 0), 'source_samples_unchanged': realized['duration_us'] == item['duration_us']}
    return realized

def _float32(value):
    return struct.unpack('REDACTED_8', struct.pack('REDACTED_8', float(value)))[0]

def _picture_speed(source_duration, target_duration):
    ratio = Fraction(source_duration, target_duration)
    speed = _float32(ratio)
    if Fraction(speed) > ratio:
        bits = struct.unpack('REDACTED_9', struct.pack('REDACTED_8', speed))[0]
        speed = struct.unpack('REDACTED_8', struct.pack('REDACTED_9', bits - 1))[0]
    return speed

def _coverage(document, track_name, materials, *, rendered):
    rows = {}
    for track in document['tracks']:
        if track.get('name') != track_name:
            continue
        for segment in track['segments']:
            material = materials[segment['material_id']]
            path = str(Path(material['path']).resolve())
            if path not in rows:
                try:
                    with wave.open(path, 'rb') as stream:
                        rate, count = (stream.getframerate(), stream.getnframes())
                except (OSError, wave.Error) as exc:
                    raise NativeClockError('REDACTED_10' + path) from exc
                rows[path] = {'sample_rate': rate, 'sample_count': count, 'events': {}}
            row = rows[path]
            source, target = (segment['source_timerange'], segment['target_timerange'])
            duration = Fraction(source['duration'])
            if rendered:
                duration = min(duration, Fraction(target['duration']) * Fraction(str(segment.get('speed', 1))))
            left = max(0, round(Fraction(source.get('start', 0) * row['sample_rate'], 1000000)))
            right = min(row['sample_count'], round((source.get('start', 0) + duration) * row['sample_rate'] / 1000000))
            if right <= left:
                raise NativeClockError('REDACTED_11')
            row['events'][left] = row['events'].get(left, 0) + 1
            row['events'][right] = row['events'].get(right, 0) - 1
    for row in rows.values():
        depth, previous, coverage = (0, None, [])
        for at, delta in sorted(row.pop('events').items()):
            if delta == 0:
                continue
            if previous is not None and depth:
                coverage.append([previous, at, depth])
            depth += delta
            previous = at
        if depth:
            raise NativeClockError('REDACTED_12')
        row['coverage_with_multiplicity'] = coverage
    return rows

def _geometry_points(original, realized, clock):
    properties = {'REDACTED_13', 'REDACTED_14', 'REDACTED_15', 'REDACTED_16', 'UNIFORM_SCALE'}
    old_target, old_source = (original['target_timerange'], original['source_timerange'])
    new_target, new_source = (realized['target_timerange'], realized['source_timerange'])
    for group in realized.get('common_keyframes', []):
        if group.get('property_type') not in properties:
            continue
        points = group.get('keyframe_list', [])
        old_times = [point.get('time_offset', 0) for point in points]
        if old_times != sorted(old_times):
            raise NativeClockError('REDACTED_17')
        for point, source_time in zip(points, old_times):
            global_time = old_target.get('start', 0) + Fraction((source_time - old_source.get('start', 0)) * old_target['duration'], old_source['duration'])
            global_time = round(global_time)
            target_time = clock.at(global_time)
            point['time_offset'] = new_source.get('start', 0) + round(Fraction((target_time - new_target.get('start', 0)) * new_source['duration'], new_target['duration']))
        clusters = []
        for point in points:
            if point.get('curveType', 'Line') != 'Line':
                raise NativeClockError('REDACTED_18')
            if clusters and clusters[-1][0]['time_offset'] == point['time_offset']:
                clusters[-1].append(point)
            else:
                clusters.append([point])
        resolved = []
        for cluster in clusters:
            last = cluster[-1]
            before = next((point for point in reversed(cluster[:-1]) if point['values'] != last['values']), None)
            if before is not None and last['time_offset'] > new_source.get('start', 0):
                before['time_offset'] = last['time_offset'] - 1
                resolved.append(before)
            resolved.append(last)
        group['keyframe_list'] = resolved

def _voice_frame_extensions(document, voice_track, materials, speech, clock):
    extensions = []
    segments = sorted((segment for track in document['tracks'] if track.get('name') == voice_track for segment in track['segments']), key=lambda row: row['target_timerange']['start'])
    for segment in segments:
        target, source = (segment['target_timerange'], segment['source_timerange'])
        path = str(Path(materials[segment['material_id']]['path']).resolve())
        pcm = speech[path]
        last_sample = min(pcm['sample_count'], round(Fraction((source.get('start', 0) + source['duration']) * pcm['sample_rate'], 1000000)))
        source_duration = Fraction(last_sample * 1000000, pcm['sample_rate']) - source.get('start', 0)
        rate = _float32(segment.get('speed', 1))
        if not math.isfinite(rate) or rate <= 0:
            raise NativeClockError('REDACTED_19')
        speed = Fraction(str(rate))
        required = math.ceil(source_duration / speed / clock.frame_us)
        first = clock.index(target['start'])
        last = clock.index(target['start'] + target['duration'])
        available = last - first + sum((row['frames'] for row in extensions if first < row['at_frame'] <= last))
        if required > available:
            extensions.append({'at_frame': last, 'frames': required - available})
    return extensions

def _fit_picture_frames(track, clock, synchronized_segments):
    from scripts.aheng_program_model import BROLL_PLAYBACK_RATE_MIN, BROLL_PLAYBACK_RATE_MAX, fit_picture_durations, picture_display_capacity_us
    minimum_rate = Fraction(str(BROLL_PLAYBACK_RATE_MIN))
    maximum_rate = Fraction(str(BROLL_PLAYBACK_RATE_MAX))
    ranges = {}
    runs = []
    for segment in sorted(track['segments'], key=lambda row: row['target_timerange']['start']):
        target = segment['target_timerange']
        if segment['id'] in synchronized_segments or float(segment.get('volume', 0)) != 0:
            continue
        if runs and runs[-1][-1]['target_timerange']['start'] + runs[-1][-1]['target_timerange']['duration'] == target['start']:
            runs[-1].append(segment)
        else:
            runs.append([segment])
    for run in runs:
        start = clock.index(run[0]['target_timerange']['start'])
        end = clock.index(run[-1]['target_timerange']['start'] + run[-1]['target_timerange']['duration'])
        source_frame_capacities = [math.floor(Fraction(row['source_timerange']['duration']) / minimum_rate / clock.frame_us) for row in run]
        capacities = [clock.index(row['target_timerange']['start'] + picture_display_capacity_us(row['source_timerange']['duration'], minimum_rate=minimum_rate)) - clock.index(row['target_timerange']['start']) if source_frame_capacity > 0 else 0 for row, source_frame_capacity in zip(run, source_frame_capacities)]
        preferred = [clock.index(row['target_timerange']['start'] + row['target_timerange']['duration']) - clock.index(row['target_timerange']['start']) for row in run]
        if any((capacity < 1 for capacity in capacities)) or not len(run) <= end - start <= sum(capacities):
            raise NativeClockError(f'REDACTED_20{clock.fps}REDACTED_21{len(run)}REDACTED_22{end - start}REDACTED_23{capacities}')
        durations = fit_picture_durations(end - start, [1] * len(run), capacities, preferred)
        cursor = start
        for segment, count in zip(run, durations):
            target = {'start': clock.time(cursor), 'duration': clock.time(cursor + count) - clock.time(cursor)}
            source = copy.deepcopy(segment['source_timerange'])
            source['duration'] = min(source['duration'], math.floor(target['duration'] * maximum_rate))
            ranges[segment['id']] = (target, source)
            cursor += count
    return ranges

def realize_document(document, *, voice_track='REDACTED_24', picture_tracks=(), synchronized_segments=()):
    result = copy.deepcopy(document)
    clock = FrameClock(document['fps'])
    materials = {row['id']: row for kind in ('videos', 'audios', 'texts') for row in document.get('materials', {}).get(kind, [])}
    speech_before = _coverage(document, voice_track, materials, rendered=False)
    if speech_before != _coverage(document, voice_track, materials, rendered=True):
        raise NativeClockError('REDACTED_25')
    source_clock = clock
    extensions = _voice_frame_extensions(document, voice_track, materials, speech_before, source_clock)
    clock = FrameClock(document['fps'], extensions)
    records = []
    for original_track, track in zip(document['tracks'], result['tracks']):
        preserve_picture = track.get('name') in picture_tracks and track['type'] == 'video'
        fitted = _fit_picture_frames(original_track, source_clock, synchronized_segments) if preserve_picture else {}
        for original, segment in zip(original_track['segments'], track['segments']):
            target = original.get('target_timerange')
            if not target:
                raise NativeClockError('REDACTED_26')
            fitted_picture = fitted.get(segment['id'])
            nominal_target = fitted_picture[0] if fitted_picture else target
            segment['target_timerange'] = clock.span(nominal_target)
            source = original.get('source_timerange')
            speed = _float32(original.get('speed', 1))
            if not math.isfinite(speed) or speed <= 0:
                raise NativeClockError('REDACTED_19')
            if source:
                if track['type'] == 'video':
                    if fitted_picture:
                        segment['source_timerange'] = copy.deepcopy(fitted_picture[1])
                        nominal_duration = fitted_picture[0]['duration']
                        added_frames = source_clock.count(segment['target_timerange']) - source_clock.count(fitted_picture[0])
                        speed = _picture_speed(segment['source_timerange']['duration'], nominal_duration if added_frames else segment['target_timerange']['duration'])
                        segment['speed'] = speed
                        if added_frames:
                            segment['source_timerange']['duration'] = int(segment['target_timerange']['duration'] * speed)
                    elif preserve_picture:
                        nominal = source_clock.span(target)
                        if source_clock.count(segment['target_timerange']) > source_clock.count(nominal):
                            segment['source_timerange']['duration'] = max(source['duration'], int(segment['target_timerange']['duration'] * speed))
                    elif speed == 1:
                        first = source_clock.index(source.get('start', 0))
                        native = segment['target_timerange']
                        count = source_clock.index(native['start'] + native['duration']) - source_clock.index(native['start'])
                        segment['source_timerange'] = {'start': source_clock.time(first), 'duration': source_clock.time(first + count) - source_clock.time(first)}
                    else:
                        segment['source_timerange']['duration'] = int(segment['target_timerange']['duration'] * speed)
                    _geometry_points(original, segment, clock)
            records.append({'segment_id': segment['id'], 'track': track.get('name'), 'authored_target': copy.deepcopy(target), 'native_target': copy.deepcopy(segment['target_timerange']), 'authored_source': copy.deepcopy(source), 'native_source': copy.deepcopy(segment.get('source_timerange')), **({'fitted_target': copy.deepcopy(fitted_picture[0]), 'selected_source': copy.deepcopy(fitted_picture[1]), 'native_speed': segment['speed']} if fitted_picture else {'selected_source': copy.deepcopy(source)} if preserve_picture else {})})
    result['duration'] = max((s['target_timerange'].get('start', 0) + s['target_timerange']['duration'] for t in result['tracks'] for s in t['segments']), default=0)
    speech_selected = _coverage(result, voice_track, materials, rendered=False)
    speech_renderable = _coverage(result, voice_track, materials, rendered=True)
    if speech_before != speech_selected:
        raise NativeClockError('REDACTED_27')
    if speech_before != speech_renderable:
        raise NativeClockError('REDACTED_28')
    return (result, {'version': 2 if extensions else 1, 'method': 'explicit_rational_ceiling_frame_boundaries', 'frame_extensions': extensions, 'fps': str(clock.fps), 'segments': records, 'speech_selected_samples_preserved': True, 'speech_renderable_samples_preserved': True, 'speech_sample_coverage': speech_before, 'actual_listening': False, 'final_join_review_required': True, 'native_app_save_verified': False})

def _extend_native_still(material, source_range):
    if getattr(material, 'material_type', None) != 'photo':
        return False
    from PIL import Image
    with Image.open(material.path) as image:
        if getattr(image, 'is_animated', False):
            return False
    material.duration = max(material.duration, source_range['start'] + source_range['duration'])
    return True

def _held_visual_tail(source, source_range, duration, output_dir):
    import hashlib
    import subprocess
    from .plan_builder import PROJECT_BUILD_MEDIA_THREADS, _finalize_silent_video_proxy_duration, _probe_media_duration_us
    try:
        from scripts.content_package_gate import guard_ffmpeg_output
    except ImportError:
        from content_package_gate import guard_ffmpeg_output
    source = Path(source).resolve()
    stat = source.stat()
    identity = {'source': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'selected_source': source_range, 'native_source_duration_us': duration}
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:24]
    target = guard_ffmpeg_output(Path(output_dir) / ('frame_tail_' + key + 'REDACTED_29'), 'visual_proxy')
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.is_file() or _probe_media_duration_us(target) < duration:
        pending = target.with_suffix('.pending.mp4')
        try:
            completed = subprocess.run(['ffmpeg', 'REDACTED_30', 'REDACTED_31', 'error', 'REDACTED_32', 'REDACTED_33', str(PROJECT_BUILD_MEDIA_THREADS), 'REDACTED_34', str(PROJECT_BUILD_MEDIA_THREADS), 'REDACTED_35', f"{source_range['start'] / 1000000:.6f}", 'REDACTED_36', str(source), 'REDACTED_37', f"REDACTED_38{source_range['duration'] / 1000000:.6f}REDACTED_39{(duration - source_range['duration'] + 100000) / 1000000:.6f}", 'REDACTED_40', f'{duration / 1000000:.6f}', 'REDACTED_41', 'REDACTED_42', 'libx264', 'REDACTED_43', 'medium', 'REDACTED_44', '18', 'REDACTED_33', str(PROJECT_BUILD_MEDIA_THREADS), 'REDACTED_45', 'yuv420p', 'REDACTED_46', 'REDACTED_47', str(pending)], capture_output=True, text=True)
            if completed.returncode != 0 or not pending.is_file() or pending.stat().st_size <= 0:
                detail = completed.stderr.strip() or 'REDACTED_48'
                raise NativeClockError(f'REDACTED_49{detail}')
            _finalize_silent_video_proxy_duration(pending, duration)
            pending.replace(target)
        finally:
            pending.unlink(missing_ok=True)
    return (target, {**identity, 'proxy': str(target), 'held_source_tail_us': duration - source_range['duration']})

def realize_project(project, draft_module, *, voice_track='REDACTED_24', output_dir=None, picture_tracks=(), synchronized_segments=()):
    document, receipt = realize_document(json.loads(project.script.dumps()), voice_track=voice_track, picture_tracks=picture_tracks, synchronized_segments=synchronized_segments)
    realized = {segment['id']: segment for track in document['tracks'] for segment in track['segments']}
    mappings = {row['segment_id']: row for row in receipt['segments']}
    source_clock = FrameClock(project.script.fps)
    pending = []
    for track in project.script.tracks.values():
        for segment in track.segments:
            row = realized.get(segment.segment_id)
            if row is None:
                raise NativeClockError('REDACTED_50')
            mapping = mappings[segment.segment_id]
            nominal = source_clock.span(mapping.get('fitted_target', mapping['authored_target']))
            if isinstance(segment, draft_module.VideoSegment) and source_clock.count(row['target_timerange']) > source_clock.count(nominal) and (not _extend_native_still(segment.material_instance, row['source_timerange'])):
                if output_dir is None:
                    raise NativeClockError('REDACTED_51')
                speed = _float32(row.get('speed', 1))
                source = mapping['authored_source']
                first = source_clock.index(source.get('start', 0))
                count = source_clock.index(nominal['start'] + nominal['duration']) - source_clock.index(nominal['start'])
                selected = mapping.get('selected_source') or ({'start': source_clock.time(first), 'duration': source_clock.time(first + count) - source_clock.time(first)} if speed == 1 else {'start': source['start'], 'duration': int(nominal['duration'] * speed)})
                proxy, evidence = _held_visual_tail(segment.material_instance.path, selected, row['source_timerange']['duration'], output_dir)
                material = draft_module.VideoMaterial(str(proxy), crop_settings=copy.deepcopy(segment.material_instance.crop_settings))
                origin = row['source_timerange']['start']
                row['source_timerange']['start'] = 0
                for group in row.get('common_keyframes', []):
                    for point in group.get('keyframe_list', []):
                        point['time_offset'] = point.get('time_offset', 0) - origin
                segment.material_instance = material
                segment.material_id = material.material_id
                segment.material_size = (material.width, material.height)
                project.script.add_material(material)
                mapping['native_source'] = copy.deepcopy(row['source_timerange'])
                mapping['visual_tail_hold'] = evidence
            groups = {group.list_id: group for group in getattr(segment, 'common_keyframes', [])}
            point_updates = []
            for group_row in row.get('common_keyframes', []):
                group = groups.get(group_row['id'])
                if group is None:
                    raise NativeClockError('REDACTED_52')
                points = {point.kf_id: point for point in group.keyframes}
                new_points = []
                for point_row in group_row['keyframe_list']:
                    point = copy.deepcopy(points[point_row['id']])
                    point.time_offset = point_row.get('time_offset', 0)
                    new_points.append(point)
                point_updates.append((group, new_points))
            pending.append((segment, row, point_updates))
    for segment, row, point_updates in pending:
        target = row['target_timerange']
        segment.target_timerange = draft_module.Timerange(target['start'], target['duration'])
        source = row.get('source_timerange')
        if source is not None:
            segment.source_timerange = draft_module.Timerange(source['start'], source['duration'])
        if 'native_speed' in mappings[segment.segment_id]:
            segment.speed.speed = row['speed']
        for group, points in point_updates:
            group.keyframes = points
    project.script.duration = document['duration']
    return receipt
