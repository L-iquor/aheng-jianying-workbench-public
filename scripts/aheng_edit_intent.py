from __future__ import annotations
import argparse
import copy
import hashlib
import importlib
import json
import sys
import types
from pathlib import Path
ROOT = next((p for p in Path(__file__).resolve().parents if (p / 'REDACTED_1').is_file()))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

def _dependencies():
    path = str(ROOT / 'REDACTED_2')
    if path not in sys.path:
        sys.path.insert(0, path)

def _package(name, source):
    if name not in sys.modules:
        package = types.ModuleType(name)
        package.__path__ = [str(ROOT / 'research' / source / 'src')]
        sys.modules[name] = package
    return name

def _cache(kind, identity):
    key = hashlib.sha256(json.dumps(identity, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    directory = ROOT / 'REDACTED_3' / kind / key
    directory.mkdir(parents=True, exist_ok=True)
    return directory

def _source_action_identity(source):
    source = Path(source).resolve()
    stat = source.stat()
    return {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'action_contract': 1, 'sample_interval_seconds': 0.125}

def cached_source_actions(source):
    identity = _source_action_identity(source)
    key = hashlib.sha256(json.dumps(identity, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    path = ROOT / 'REDACTED_4' / key / 'analysis.json'
    if not path.is_file():
        return None
    record = json.loads(path.read_text(encoding='utf-8'))
    return record if record.get('source_identity') == identity else None

def analyze_source_actions(source, *, runner=None):
    import re
    import subprocess
    from PIL import Image, ImageDraw, ImageFont
    source = Path(source).resolve()
    identity = _source_action_identity(source)
    directory = _cache('REDACTED_5', identity)
    output = directory / 'analysis.json'
    if output.is_file():
        return json.loads(output.read_text(encoding='utf-8'))
    frame_manifest = directory / 'frames.json'
    if frame_manifest.is_file():
        frames = json.loads(frame_manifest.read_text(encoding='utf-8'))
    else:
        command = ['ffmpeg', 'REDACTED_6', 'REDACTED_7', str(source), 'REDACTED_8', 'REDACTED_9', 'REDACTED_10', 'REDACTED_11', 'vfr', 'REDACTED_12', '3', 'REDACTED_13', str(directory / 'REDACTED_14')]
        decoded = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if decoded.returncode:
            raise RuntimeError('REDACTED_15' + decoded.stderr[-1800:])
        times = re.findall('REDACTED_16', decoded.stderr)
        paths = sorted(directory.glob('REDACTED_17'))
        if not times or len(paths) != len(times):
            raise RuntimeError('REDACTED_18')
        frames = [{'path': str(path), 'source_time_us': round(float(t) * 1000000)} for path, t in zip(paths, times, strict=True)]
        frame_manifest.write_text(json.dumps(frames, ensure_ascii=False), encoding='utf-8')
    pages = []
    font = ImageFont.truetype('REDACTED_19', 19)
    for start in range(0, len(frames), 16):
        page_path = directory / f'REDACTED_20{start // 16:03d}REDACTED_21'
        if not page_path.is_file():
            page = Image.new('RGB', (1280, 2400), 'REDACTED_22')
            draw = ImageDraw.Draw(page)
            for index, frame in enumerate(frames[start:start + 16]):
                x, y = (index % 4 * 320, index // 4 * 600)
                with Image.open(frame['path']) as picture:
                    page.paste(picture, (x + (320 - picture.width) // 2, y))
                draw.text((x + 5, y + 572), f"REDACTED_23{frame['source_time_us'] / 1000000.0:.6f}s", font=font, fill='white')
            page.save(page_path, quality=90)
        pages.append(page_path)
    integer = {'type': 'integer', 'minimum': 0}
    nullable_time = {'anyOf': [integer, {'type': 'null'}]}
    properties = {'action_name': {'type': 'string'}, 'name_status': {'type': 'string', 'enum': ['REDACTED_24', 'descriptive_only']}, 'source_start_us': integer, 'apex_start_us': integer, 'apex_end_us': integer, 'source_end_us': integer, 'takeoff_us': nullable_time, 'contact_or_landing_us': nullable_time, 'complete_action': {'type': 'boolean'}, 'clear_subject': {'type': 'boolean'}, 'treatment': {'type': 'string', 'enum': ['speed_ramp', 'freeze_accent', 'normal']}, 'visible_action': {'type': 'string'}}
    schema = {'type': 'object', 'REDACTED_25': False, 'properties': {'actions': {'type': 'array', 'items': {'type': 'object', 'REDACTED_25': False, 'properties': properties, 'required': list(properties)}}}, 'required': ['actions']}
    if runner is None:
        from scripts.aheng_copy_authoring import CodexRunner
        runner = CodexRunner(timeout_seconds=900)
    prompt = 'REDACTED_26' + json.dumps({'source': source.name, 'sampling': identity['sample_interval_seconds'], 'first_pts_us': frames[0]['source_time_us'], 'last_pts_us': frames[-1]['source_time_us']}, ensure_ascii=False)
    result = runner(prompt, schema, images=pages, response_record_path=directory / 'model-response.json', work_identity={'kind': 'original_source_action_highlights', **identity})
    last = frames[-1]['source_time_us']
    actions, excluded_actions = ([], [])
    for action in result['actions']:
        a, p, q, b = (action[key] for key in ('source_start_us', 'apex_start_us', 'apex_end_us', 'source_end_us'))
        if not 0 <= a <= p <= q <= b <= last or b <= a or (not action['action_name'].strip()):
            if action['complete_action'] is False:
                excluded_actions.append({'action': action, 'reason': 'incomplete_action_with_invalid_highlight_range'})
                continue
            raise ValueError('REDACTED_27')
        for key in ('takeoff_us', 'contact_or_landing_us'):
            if action[key] is not None and (not a <= action[key] <= b):
                raise ValueError('REDACTED_28')
        actions.append(action)
    record = {'source_identity': identity, 'actions': actions, 'excluded_actions': excluded_actions, 'frames': str(frame_manifest), 'pages': [str(p) for p in pages], 'scope': 'REDACTED_29'}
    output.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    return record

def action_fits_candidate(action, start, end, sample_interval_us):
    if action.get('complete_action') is not True:
        return False
    if start <= action['source_start_us'] and action['source_end_us'] <= end:
        return True
    takeoff, landing = (action.get('takeoff_us'), action.get('contact_or_landing_us'))
    return type(takeoff) is int and type(landing) is int and (start + sample_interval_us <= takeoff) and (takeoff <= action['apex_start_us'] <= action['apex_end_us'] <= landing) and (landing < action['source_end_us'] <= end)

def source_action_catalog(package_root, candidates, *, runner=None, include_records=False):
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from scripts.aheng_runtime import adaptive_worker_count
    sources = list(dict.fromkeys((str(row.get('source_id', '')) for row in candidates.values())))
    records, catalog = ({}, {})
    workers = adaptive_worker_count('frame_decode', len(sources))
    if sources:
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix='REDACTED_30') as executor:
            futures = {executor.submit(analyze_source_actions, Path(package_root) / source, runner=runner): source for source in sources}
            try:
                for future in as_completed(futures):
                    records[futures[future]] = future.result()
            except BaseException:
                for future in futures:
                    future.cancel()
                raise
    catalog = project_source_actions(candidates, records)
    return (catalog, records) if include_records else catalog

def project_source_actions(candidates, records):
    catalog = {}
    for candidate_id, row in candidates.items():
        source = str(row.get('source_id', ''))
        start, end = (int(row['source_start_us']), int(row['source_end_us']))
        matches = []
        for action in records[source]['actions']:
            if start <= action['apex_start_us'] <= action['apex_end_us'] <= end:
                matches.append({**action, 'legal_start_us': max(start, action['source_start_us']), 'legal_end_us': min(end, action['source_end_us']), 'complete_in_candidate': action_fits_candidate(action, start, end, round(records[source]['source_identity']['sample_interval_seconds'] * 1000000))})
        catalog[candidate_id] = matches
    return catalog

def _reference_audio_path(source_identity):
    key = hashlib.sha256(json.dumps(source_identity, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    return ROOT / 'REDACTED_31' / key / 'audio-analysis.json'

def source_audio_catalog(package_root, candidates, actions):
    import os
    import subprocess
    sources, candidate_times = ({}, {})
    for candidate_id, row in candidates.items():
        start, end = (int(row['source_start_us']), int(row['source_end_us']))
        times = {(start + end) // 2}
        for action in actions.get(candidate_id, []):
            times.add((int(action['apex_start_us']) + int(action['apex_end_us'])) // 2)
            contact = action.get('contact_or_landing_us')
            if isinstance(contact, int) and start <= contact < end:
                times.add(contact)
        candidate_times[candidate_id] = sorted((t for t in times if start <= t < end))
        sources.setdefault(row['source_id'], set()).update(candidate_times[candidate_id])
    jobs, records, window_caches = ([], {}, {})
    for source_id, times in sources.items():
        source = (Path(package_root) / source_id).resolve()
        stat = source.stat()
        identity = {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'source_audio_contract': 1, 'times_us': sorted(times), 'window_seconds': 1.5}
        source_identity = {key: value for key, value in identity.items() if key != 'times_us'}
        windows_path = _cache('REDACTED_32', source_identity) / 'analysis.json'
        cached = json.loads(windows_path.read_text(encoding='utf-8-sig')) if windows_path.is_file() else {}
        if cached.get('source_identity') != source_identity:
            cached = {}
        window_caches[source_id] = (source_identity, windows_path, cached)
        directory = _cache('REDACTED_32', identity)
        report = directory / 'analysis.json'
        records[source_id] = (identity, report)
        if report.is_file():
            continue
        cached_events = {event['event_id']: event for event in cached.get('events', [])}
        missing_times = [time_us for time_us in sorted(times) if f'REDACTED_33{time_us}' not in cached_events]
        if cached.get('has_audio') is False or not missing_times:
            report.write_text(json.dumps({**cached, 'events': [cached_events[f'REDACTED_33{t}'] for t in sorted(times) if f'REDACTED_33{t}' in cached_events]}, ensure_ascii=False), encoding='utf-8')
            continue
        if not cached:
            streams = subprocess.run(['ffprobe', 'REDACTED_34', 'error', 'REDACTED_35', 'a', 'REDACTED_36', 'REDACTED_37', 'REDACTED_38', 'json', str(source)], check=True, capture_output=True, text=True)
            if not json.loads(streams.stdout).get('streams'):
                report.write_text(json.dumps({'has_audio': False, 'events': []}), encoding='utf-8')
                continue
        cached_audio = Path(cached.get('input_audio', {}).get('path') or '')
        audio = cached_audio if cached_audio.is_file() else directory / 'source.wav'
        if not audio.is_file():
            subprocess.run(['ffmpeg', 'REDACTED_6', 'REDACTED_39', 'error', 'REDACTED_7', str(source), 'REDACTED_40', 'REDACTED_41', '1', 'REDACTED_42', '48000', 'REDACTED_13', str(audio)], check=True)
        events = []
        for time_us in missing_times:
            event_id = f'REDACTED_33{time_us}'
            clip = directory / f'{event_id}REDACTED_43'
            clip_start = max(0, time_us / 1000000.0 - 0.75)
            if not clip.is_file():
                subprocess.run(['ffmpeg', 'REDACTED_6', 'REDACTED_39', 'error', 'REDACTED_44', str(clip_start), 'REDACTED_7', str(audio), 'REDACTED_45', '1.5', 'REDACTED_13', str(clip)], check=True)
            events.append({'event_id': event_id, 'sample_id': source_id, 'time_seconds': time_us / 1000000.0, 'review_clip': str(clip)})
        events_path = directory / 'events.jsonl'
        events_path.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in events)), encoding='utf-8')
        jobs.append({'sample_id': source_id, 'audio': str(audio), 'events': str(events_path), 'output': str(report), 'events_output': str(directory / 'REDACTED_46'), 'embeddings_dir': str(directory / 'embeddings')})
    if jobs:
        batch = _cache('REDACTED_47', jobs) / 'jobs.json'
        batch.write_text(json.dumps(jobs, ensure_ascii=False), encoding='utf-8')
        command = [str(ROOT / 'REDACTED_48'), str(ROOT / 'REDACTED_49'), 'REDACTED_50', str(batch)]
        try:
            from scripts.aheng_runtime import HEAVY_ASR_THREADS
        except ImportError:
            from aheng_runtime import HEAVY_ASR_THREADS
        analysis_env = {**os.environ, 'HF_HUB_OFFLINE': '1', 'OMP_NUM_THREADS': str(HEAVY_ASR_THREADS), 'MKL_NUM_THREADS': str(HEAVY_ASR_THREADS), 'OPENBLAS_NUM_THREADS': '1'}
        try:
            subprocess.run(command, cwd=ROOT, env=analysis_env, check=True, capture_output=True, text=True, timeout=1200)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError('REDACTED_51' + (exc.stderr or exc.stdout or str(exc))[-2000:]) from exc
    reports = {source_id: json.loads(path.read_text(encoding='utf-8-sig')) for source_id, (_, path) in records.items()}
    for source_id, report in reports.items():
        identity, path, cached = window_caches[source_id]
        events = {event['event_id']: event for event in cached.get('events', [])}
        events.update({event['event_id']: event for event in report.get('events', [])})
        merged = {**cached, **report, 'source_identity': identity, 'events': sorted(events.values(), key=lambda event: event['time_seconds'])}
        if merged != cached:
            path.write_text(json.dumps(merged, ensure_ascii=False), encoding='utf-8')
        requested_ids = {f'REDACTED_33{t}' for t in records[source_id][0]['times_us']}
        requested = {**merged, 'events': [event for event in merged['events'] if event['event_id'] in requested_ids]}
        if report != requested:
            records[source_id][1].write_text(json.dumps(requested, ensure_ascii=False), encoding='utf-8')
        reports[source_id] = merged
    result = {}
    for candidate_id, row in candidates.items():
        source_id = row['source_id']
        report = reports[source_id]
        event_ids = {f'REDACTED_33{t}' for t in candidate_times[candidate_id]}
        result[candidate_id] = {'source_identity': records[source_id][0], 'has_audio': report.get('has_audio', True), 'events': [event for event in report['events'] if event['event_id'] in event_ids], 'limitation': 'REDACTED_52'}
    return result

def source_audio_observations(source, spans):
    source = Path(source).resolve(strict=True)
    spans = list(spans)
    candidates = {}
    for span in spans:
        start, end = (int(span['start_us']), int(span['end_us']))
        if start < 0 or end <= start:
            raise ValueError('REDACTED_53')
        candidates[f'{start}:{end}'] = {'source_id': str(source), 'source_start_us': start, 'source_end_us': end}
    if candidates:
        source_audio_catalog(source.parent, candidates, {})
    return cached_source_audio_observations(source, spans)

def cached_source_audio_observations(source, spans):
    source = Path(source).resolve(strict=True)
    stat = source.stat()
    identity = {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'source_audio_contract': 1, 'window_seconds': 1.5}
    path = _cache('REDACTED_32', identity) / 'analysis.json'
    if not path.is_file():
        return None
    cached = json.loads(path.read_text(encoding='utf-8-sig'))
    if cached.get('source_identity') != identity:
        raise ValueError('REDACTED_54')
    events = []
    for event in cached.get('events', []):
        at = round(float(event['time_seconds']) * 1000000.0)
        if any((span['start_us'] <= at < span['end_us'] for span in spans)):
            events.append({'event_id': event['event_id'], 'time_seconds': event['time_seconds'], 'raw_candidates': [[item['class'], item['score']] for item in event.get('raw_top5', [])[:3]], 'residual_candidates': [[item['class'], item['score']] for item in event.get('residual_top5', [])[:3]]})
    classes = sorted({candidate[0] for event in events for key in ('raw_candidates', 'residual_candidates') for candidate in event[key]})
    class_ids = {name: index for index, name in enumerate(classes)}
    compact = [[event['event_id'], event['time_seconds'], *[[[class_ids[name], score] for name, score in event[key]] for key in ('raw_candidates', 'residual_candidates')]] for event in events]
    return {'source_identity': identity, 'window_seconds': cached.get('window_seconds', 1.5), 'model': cached.get('model'), 'events': compact, 'event_columns': ['event_id', 'time_seconds', 'raw_candidates', 'residual_candidates'], 'candidate_columns': ['class_index', 'relative_score'], 'classes': classes, 'full_observations_path': str(path), 'interpretation': 'REDACTED_55'}

def same_take_points(source_audio, samples):
    by_span = {row['visual_span_id']: row for row in source_audio}
    points = {}
    for sample in samples:
        row = by_span.get(sample['visual_span_id'])
        if not row or row.get('speed_curve') or row.get('audio_policy') != 'mute' or (row.get('volume') != 0):
            continue
        obs = row.get('observation') or {}
        identity = obs.get('source_identity') or {}
        rate = row.get('playback_rate', 1)
        lo, hi = (sample.get('source_timestamp_us'), row['source_end_us'])
        if not obs.get('has_audio') or not identity.get('path') or (not sample.get('source_path')) or (Path(identity['path']).resolve() != Path(sample['source_path']).resolve()) or (not isinstance(lo, int)) or (not 0.5 <= rate <= 2) or (not row['source_start_us'] <= lo < hi) or (hi - lo < 100000) or (not any((event.get('decision') == 'independent_effect_candidate' and event.get('raw_peak', 0) > 0 for event in obs.get('events', [])))):
            continue
        start = row['timeline_start_us'] + round((lo - row['source_start_us']) / rate)
        if start != sample.get('timeline_us') or start >= row['timeline_end_us']:
            continue
        points[sample['visual_sample_id']] = (row, sample)
    return points

def compile_take_sounds(root, points, choices, *, rejected=None):
    import os, subprocess, tempfile, wave
    if not choices:
        return []
    import numpy as np
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    directory = Path(root) / 'REDACTED_56' / 'REDACTED_57'
    directory.mkdir(parents=True, exist_ok=True)
    output, seen = ([], set())
    for choice in choices:
        key = choice['visual_sample_id']
        volume = choice['volume']
        if key not in points or type(volume) not in (int, float) or (not 0 < volume <= 1):
            raise ValueError('REDACTED_58')
        row, sample = points[key]
        span = row['visual_span_id']
        if span in seen:
            raise ValueError('REDACTED_59')
        seen.add(span)
        identity = row['observation']['source_identity']
        src = Path(identity['path'])
        stat = src.stat()
        if (stat.st_size, stat.st_mtime_ns) != (identity['bytes'], identity['modified_ns']):
            raise ValueError('REDACTED_60')
        with src.open('rb') as stream:
            source_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
        start = sample['timeline_us']
        lo, hi = (sample['source_timestamp_us'], row['source_end_us'])
        rate = row.get('playback_rate', 1)
        limit = min(row['timeline_end_us'] - start, round((hi - lo) / rate))
        digest = hashlib.sha256(json.dumps(['take_v1', source_hash, lo, hi, rate, limit]).encode()).hexdigest()
        path = directory / (digest + 'REDACTED_43')
        receipt = path.with_suffix('REDACTED_61')
        prior = json.loads(receipt.read_bytes()) if receipt.is_file() else {}
        if rejected is not None and prior.get('excluded') in ('speech_detected', 'silent_range'):
            rejected.append({**choice, 'visual_span_id': span, 'source_us': [lo, hi], **prior})
            continue
        if not (path.is_file() and receipt.is_file() and (json.loads(receipt.read_bytes()).get('sha256') == hashlib.sha256(path.read_bytes()).hexdigest())):
            with tempfile.TemporaryDirectory(dir=directory) as tmp:
                audio = Path(tmp) / 'source.wav'
                filters = f'REDACTED_62{lo / 1000000.0}REDACTED_63{hi / 1000000.0}REDACTED_64{rate}REDACTED_65{limit / 1000000.0}REDACTED_66'
                subprocess.run(['ffmpeg', 'REDACTED_34', 'error', 'REDACTED_7', str(src), 'REDACTED_67', 'REDACTED_68', 'REDACTED_69', filters, 'REDACTED_42', '48000', 'REDACTED_41', '2', 'REDACTED_70', 'pcm_s16le', str(audio)], check=True, capture_output=True, timeout=90)
                raw = subprocess.check_output(['ffmpeg', 'REDACTED_34', 'error', 'REDACTED_7', str(src), 'REDACTED_44', str(lo / 1000000.0), 'REDACTED_45', str((hi - lo) / 1000000.0), 'REDACTED_41', '1', 'REDACTED_42', '16000', 'REDACTED_71', 'f32le', '-'], timeout=90)
                samples = np.frombuffer(raw, dtype=np.float32)
                if not samples.size:
                    raise ValueError('REDACTED_72')
                speech = get_speech_timestamps(samples, VadOptions(threshold=0.25, min_speech_duration_ms=80))
                if np.max(np.abs(samples)) < 0.003 or speech:
                    if rejected is None:
                        raise ValueError(f'{key}REDACTED_73')
                    exclusion = {'excluded': 'speech_detected' if speech else 'silent_range', 'source_sha256': source_hash, 'vad_samples_16khz': speech}
                    meta = Path(tmp) / 'exclusion.json'
                    meta.write_text(json.dumps(exclusion), encoding='utf8')
                    os.replace(meta, receipt)
                    rejected.append({**choice, 'visual_span_id': span, 'source_us': [lo, hi], **exclusion})
                    continue
                if (src.stat().st_size, src.stat().st_mtime_ns) != (stat.st_size, stat.st_mtime_ns):
                    raise ValueError('REDACTED_74')
                meta = Path(tmp) / 'measurement.json'
                meta.write_text(json.dumps({'sha256': hashlib.sha256(audio.read_bytes()).hexdigest(), 'vad_speech': []}), encoding='utf8')
                os.replace(audio, path)
                os.replace(meta, receipt)
        with wave.open(str(path)) as wav:
            duration = round(wav.getnframes() * 1000000.0 / wav.getframerate())
        if not 0 < duration <= limit + 1:
            raise ValueError('REDACTED_75')
        output.append({'path': str(path), 'start_us': start, 'duration_us': duration, 'volume': volume, 'source_start_us': 0, 'selection': {'source': 'same_take_local_review', 'source_path': str(src), 'source_sha256': source_hash, 'source_us': [lo, hi], 'visual_span_id': span, 'visual_sample_id': key, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}})
    return output

def planned_source_audio_observations(package_root, story, visual_program, *, analyze_missing=False):
    import copy
    observations = story.get('music_authoring_decision', {}).get('source_audio_observations')
    if observations is None and story.get('direction_task_id'):
        slot = story.get('delivery_story', {}).get('slot', '')
        matching = []
        for path in (Path(package_root) / 'REDACTED_56').glob(f'REDACTED_76{slot}REDACTED_77'):
            record = json.loads(path.read_text(encoding='utf-8-sig'))
            work = record.get('work_identity', {})
            audio = work.get('editing_evidence', {}).get('current_source_audio')
            if work.get('direction_task_id') == story['direction_task_id'] and work.get('slot') == slot and isinstance(audio, dict):
                matching.append(audio)
        if len(matching) == 1:
            observations = matching[0]
    observations = observations or {}
    result, identities, missing, actions = ([], {}, {}, {})
    for span in visual_program.get('spans', []):
        candidate_id = span.get('visual_candidate_id')
        observation = observations.get(candidate_id)
        if not isinstance(observation, dict) and (not analyze_missing):
            continue
        identity = observation.get('source_identity', {}) if isinstance(observation, dict) else {}
        source = Path(span.get('source_path') or span.get('path', '')).resolve()
        if source not in identities:
            stat = source.stat()
            identities[source] = (stat.st_size, stat.st_mtime_ns)
        valid = isinstance(observation, dict) and source == Path(identity.get('path', '')).resolve() and (identities[source] == (identity.get('bytes'), identity.get('modified_ns')))
        if not valid:
            if not analyze_missing:
                continue
            key = span['visual_span_id']
            missing[key] = {'source_id': str(source), 'source_start_us': span['source_start_us'], 'source_end_us': span['source_end_us']}
            actions[key] = [span['action_highlight']] if span.get('action_highlight') else []
        result.append({'visual_span_id': span['visual_span_id'], 'candidate_id': candidate_id, 'source_start_us': span['source_start_us'], 'source_end_us': span['source_end_us'], 'timeline_start_us': span['timeline_start_us'], 'timeline_end_us': span['timeline_end_us'], 'audio_policy': span.get('audio_policy', 'mute'), 'volume': span.get('volume', 0), 'playback_rate': span.get('playback_rate', 1), 'speed_curve': copy.deepcopy(span.get('speed_curve')), 'observation': copy.deepcopy(observation) if valid else None, 'observation_origin': 'saved_direction_input' if valid else 'current_packaging_source_analysis'})
    if missing:
        fresh = source_audio_catalog(package_root, missing, actions)
        for row in result:
            if row['observation'] is None:
                row['observation'] = fresh[row['visual_span_id']]
    return result

def register_reference_audio(source, report, audio):
    import subprocess
    import tempfile
    source, report, audio = (Path(source).resolve(), Path(report).resolve(), Path(audio).resolve())
    data = json.loads(report.read_text(encoding='utf-8-sig'))
    audio_hash = hashlib.sha256(audio.read_bytes()).hexdigest()
    if data.get('input_audio', {}).get('sha256') != audio_hash:
        raise ValueError('REDACTED_78')
    with tempfile.TemporaryDirectory() as temporary:
        decoded = Path(temporary) / 'reference.wav'
        subprocess.run(['ffmpeg', 'REDACTED_6', 'REDACTED_39', 'error', 'REDACTED_7', str(source), 'REDACTED_40', 'REDACTED_41', '1', 'REDACTED_42', '48000', 'REDACTED_13', str(decoded)], check=True)
        if hashlib.sha256(decoded.read_bytes()).hexdigest() != audio_hash:
            raise ValueError('REDACTED_79')
    stat = source.stat()
    identity = {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
    events = [{key: row[key] for key in ('event_id', 'time_seconds', 'raw_top5', 'residual_top5', 'identity_status', 'review_clip') if key in row} for row in data.get('events', [])]
    evidence = {'source_identity': identity, 'model': data.get('model'), 'window_seconds': data.get('window_seconds'), 'events': events, 'limitation': 'REDACTED_80'}
    target = _reference_audio_path(identity)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'path': str(target), 'source_identity': identity, 'event_count': len(evidence['events'])}

def analyze_reference_audio(source, source_identity, reference_record):
    import os
    import subprocess
    source = Path(source).resolve()
    edit = reference_record.get('edit', {})
    if edit.get('media', {}).get('has_audio') is not True:
        return None
    onsets = edit.get('music', {}).get('onsets', [])
    if not onsets:
        return None
    directory = _reference_audio_path(source_identity).parent / 'REDACTED_81'
    directory.mkdir(parents=True, exist_ok=True)
    audio = directory / 'source.wav'
    subprocess.run(['ffmpeg', 'REDACTED_6', 'REDACTED_39', 'error', 'REDACTED_7', str(source), 'REDACTED_40', 'REDACTED_41', '1', 'REDACTED_42', '48000', 'REDACTED_13', str(audio)], check=True)
    rows = []
    for index, onset in enumerate(onsets):
        event_id = f'REDACTED_82{index:04d}'
        clip = directory / f'{event_id}REDACTED_43'
        subprocess.run(['ffmpeg', 'REDACTED_6', 'REDACTED_39', 'error', 'REDACTED_44', str(max(0, float(onset) - 0.75)), 'REDACTED_7', str(audio), 'REDACTED_45', '1.5', 'REDACTED_13', str(clip)], check=True)
        rows.append({'event_id': event_id, 'sample_id': source.name, 'time_seconds': float(onset), 'review_clip': str(clip.resolve())})
    events = directory / 'onsets.jsonl'
    events.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf-8')
    report = directory / 'analysis.json'
    env = {**os.environ, 'HF_HUB_OFFLINE': '1'}
    command = [str(ROOT / 'REDACTED_48'), str(ROOT / 'REDACTED_49'), 'REDACTED_83', str(audio), 'REDACTED_84', str(events), 'REDACTED_85', str(report), 'REDACTED_86', str(directory / 'REDACTED_87'), 'REDACTED_88', str(directory / 'embeddings'), 'REDACTED_89', source.name]
    try:
        subprocess.run(command, cwd=ROOT, env=env, check=True, capture_output=True, text=True, timeout=1200)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError('REDACTED_90' + (exc.stderr or exc.stdout or str(exc))[-2000:]) from exc
    return register_reference_audio(source, report, audio)

def reference_frame_sheets(source, source_identity, understanding):
    import copy
    import cv2
    from PIL import Image, ImageDraw, ImageOps
    directory = _reference_audio_path(source_identity).parent
    manifest = directory / 'REDACTED_91'
    normalized_path = directory / 'REDACTED_92'
    if manifest.is_file() and normalized_path.is_file():
        saved = json.loads(manifest.read_text(encoding='utf-8'))
        if saved.get('source_identity') == source_identity and all((Path(x['path']).is_file() for x in saved.get('sheets', []))):
            return saved
    if understanding.get('source_identity') != source_identity:
        raise ValueError('REDACTED_93')
    capture = cv2.VideoCapture(str(source))
    fps = capture.get(cv2.CAP_PROP_FPS)
    if not capture.isOpened() or fps <= 0:
        raise RuntimeError(f'REDACTED_94{source}')
    shots = sorted(copy.deepcopy(understanding.get('shots', [])), key=lambda shot: shot['frame_range'][0])
    sampled_indices = []
    source_position = 0.0
    for _ in range(max((shot['frame_range'][1] for shot in shots), default=-1) + 1):
        sampled_indices.append(int(source_position))
        source_position += fps / 2.0
    samples = []
    wanted = set(sampled_indices)
    decoded = {}
    frame_number = 0
    try:
        while wanted and frame_number <= max(wanted):
            ok, frame = capture.read()
            if not ok:
                break
            if frame_number in wanted:
                decoded[frame_number] = frame
            frame_number += 1
        for index, shot in enumerate(shots, 1):
            start, end = shot['frame_range']
            if start < 0 or end < start:
                raise ValueError(f'REDACTED_95{index}REDACTED_96')
            shot['upstream_duration_rounded_seconds'] = shot.pop('duration', {})
            shot['observed_sample_range_seconds'] = [round(start / 2, 4), round(end / 2, 4)]
            shot['timing_scope'] = 'sampled_frames_only_not_exact_cut_boundaries'
            for sampled_index in range(start, end + 1):
                frame_index = sampled_indices[sampled_index]
                frame = decoded.get(frame_index)
                if frame is None:
                    raise RuntimeError(f'REDACTED_97{index}REDACTED_98{frame_index}REDACTED_99')
                at = sampled_index / 2
                samples.append((index, at, frame_index, Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))))
    finally:
        capture.release()
    sheets = []
    for offset in range(0, len(samples), 16):
        group = samples[offset:offset + 16]
        sheet = Image.new('RGB', (4 * 200, 4 * 270), 'black')
        draw = ImageDraw.Draw(sheet)
        frames = []
        for cell, (shot_index, at, frame_index, frame) in enumerate(group):
            x, y = (cell % 4 * 200, cell // 4 * 270)
            sheet.paste(ImageOps.contain(frame, (196, 244)), (x + 2, y + 22))
            draw.text((x + 3, y + 3), f'S{shot_index}REDACTED_100{at:.2f}s', fill='white')
            frames.append({'cell': cell + 1, 'shot_index': shot_index, 'sample_seconds_approx': round(at, 4), 'source_frame_index': frame_index})
        path = directory / f'REDACTED_101{offset // 16 + 1:02}REDACTED_21'
        sheet.save(path, quality=90)
        sheets.append({'path': str(path), 'frames': frames})
    result = {'source_identity': source_identity, 'sampling': 'all_upstream_2fps_sampled_frames_not_continuous_video', 'understanding_path': str(normalized_path), 'sheets': sheets}
    normalized = {**understanding, 'shots': shots, 'scope': 'REDACTED_102'}
    normalized_path.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding='utf-8')
    manifest.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result

def concrete_source_observations(understanding):
    result = copy.deepcopy(understanding)
    for shot in result.get('shots', []):
        shot.pop('narrative_analysis', None)
    for scene in result.get('scenes', []):
        for shot in scene.get('shots_data', []):
            shot.pop('narrative_analysis', None)
        caption = scene.get('video_analysis', {}).get('scene_caption', {})
        caption.pop('editing_potential', None)
        caption.get('journey_context', {}).pop('narrative', None)
    return result

def analyze_reference_visual(source):
    import subprocess
    source = Path(source).resolve()
    stat = source.stat()
    source_identity = {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
    evidence = _reference_audio_path(source_identity).parent / 'analysis.json'
    if not evidence.is_file():
        subprocess.run([str(ROOT / 'REDACTED_48'), 'REDACTED_103', str(ROOT / 'REDACTED_104'), 'REDACTED_105', str(source), 'REDACTED_106', 'REDACTED_85', str(evidence.parent / 'cutclaw')], cwd=ROOT, check=True)
    if not evidence.is_file():
        raise FileNotFoundError(f'REDACTED_107{evidence}')
    understanding = json.loads(evidence.read_text(encoding='utf-8'))
    frames = reference_frame_sheets(source, source_identity, understanding)
    normalized = json.loads(Path(frames['understanding_path']).read_text(encoding='utf-8'))
    result = {'source_shot_understanding': concrete_source_observations(normalized), 'reference_frame_sheets': frames}
    trained_path = evidence.parent / 'trained-edit-events.json'
    if trained_path.is_file():
        trained = json.loads(trained_path.read_text(encoding='utf-8'))
        if trained.get('source_identity') == source_identity:
            result['model_predicted_edit_observations'] = trained
    return result

def analyze_reference(source):
    _dependencies()
    sys.path.insert(0, str(ROOT / 'REDACTED_108'))
    from editast.pipeline import analyze
    from editast.context import AnalysisConfig
    from editast.media import probe
    source = Path(source).resolve()
    stat = source.stat()
    identity = {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'upstream_commit': 'REDACTED_109', 'ocr': True}
    output = _cache('reference', identity) / 'analysis.json'

    def with_understanding(record):
        source_identity = {k: identity[k] for k in ('path', 'bytes', 'modified_ns')}
        record = {**record, **analyze_reference_visual(source)}
        audio_path = _reference_audio_path(source_identity)
        if not audio_path.is_file():
            analyze_reference_audio(source, source_identity, record)
        if audio_path.is_file():
            audio_evidence = json.loads(audio_path.read_text(encoding='utf-8'))
            if audio_evidence.get('source_identity') == source_identity:
                record = {**record, 'source_audio_observations': audio_evidence}
        return record
    if output.is_file():
        return with_understanding(json.loads(output.read_text(encoding='utf-8')))
    config = AnalysisConfig(max_duration=probe(source).duration, max_fps=30)
    result = analyze(source, config=config, progress=lambda s: print(s, file=sys.stderr, flush=True))
    record = {'source_identity': identity, 'upstream': 'REDACTED_110', 'edit': result.edit.model_dump(mode='json'), 'warnings': result.warnings, 'timings': result.timings, 'cache_path': str(output)}
    output.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    return with_understanding(record)

def direct_guidance(context, *, runner=None, images=None):
    _dependencies()
    name = _package('aheng_direct_upstream', 'REDACTED_111')
    director = importlib.import_module(name + 'REDACTED_112')
    import yaml
    prompts = yaml.safe_load((ROOT / 'REDACTED_113').read_text(encoding='utf-8'))
    if runner is None:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from scripts.aheng_copy_authoring import CodexRunner
        runner = CodexRunner(timeout_seconds=600)
    image_identity = [{'path': str(Path(p).resolve()), 'bytes': Path(p).stat().st_size, 'modified_ns': Path(p).stat().st_mtime_ns} for p in images or []]
    cache = _cache('direct', {'context': context, 'images': image_identity, 'upstream_commit': 'REDACTED_114'})
    output = cache / 'guidance.json'
    if output.is_file():
        return {**json.loads(output.read_text(encoding='utf-8')), 'current_model_calls': 0}
    fields = [('retrieval_query', {'type': 'string'}), ('weight_profile', {'type': 'string'}), ('pacing_control', {'type': 'array', 'items': {'type': 'integer'}})]
    calls = []

    class Prompts:

        def get_prompt(self, group, key, **values):
            return prompts[group][key].format(**values)

    def chat(messages):
        index = len(calls)
        field, shape = fields[index]
        schema = {'type': 'object', 'REDACTED_25': False, 'required': [field], 'properties': {field: shape}}
        prompt = '\n'.join((m['content'] for m in messages))
        prompt += 'REDACTED_115'
        if context['footage'].get('reference_audio_observations'):
            prompt += 'REDACTED_116'
        result = runner(prompt, schema, response_record_path=cache / f'REDACTED_117{index}REDACTED_61', work_identity={'kind': 'direct_upstream_guidance', 'call': index, 'context': context, 'images': image_identity}, **{'images': images} if images else {})
        calls.append(result)
        return json.dumps(result, ensure_ascii=False)
    result = director.get_segment_guidance(context['instruction'], json.dumps(context['footage'], ensure_ascii=False), json.dumps(context['music'], ensure_ascii=False), types.SimpleNamespace(**context.get('section', {'label': 'current', 'energy_level': 'measured', 'visual_tags': [], 'rationale': 'REDACTED_118'})), int(context.get('beats_remaining', 8)), [], retry_count=1, chat=chat, prompts=Prompts(), guidance_factory=lambda **v: v)
    record = {'upstream': 'REDACTED_111', 'guidance': result, 'actual_model_calls': len(calls), 'context': context, 'cache_path': str(output), 'current_model_calls': len(calls)}
    output.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    return record

def review_plan(plan):
    _dependencies()
    name = _package('aheng_cutclaw_upstream', 'CutClaw')
    reviewer = importlib.import_module(name + 'REDACTED_119')
    used, results = ({}, [])

    def timecode(us):
        seconds = us / 1000000.0
        return f'{int(seconds // 3600):02d}:{int(seconds % 3600 // 60):02d}:{seconds % 60:09.6f}'
    for span in plan['visual_program']['spans']:
        source = span['source_path']
        start, end = (span['source_start_us'], span['source_end_us'])
        text = f'{timecode(start)}REDACTED_120{timecode(end)}'
        previous = used.setdefault(source, [])
        duplicate = reviewer.review_clip(text, previous)
        duration = reviewer.review_finish('REDACTED_121' + text + ']', (end - start) / 1000000.0)
        previous.append((start / 1000000.0, end / 1000000.0))
        results.append({'visual_span_id': span['visual_span_id'], 'source': source, 'source_range_us': [start, end], 'duplicate_review': duplicate, 'duration_review': duration})
    return {'upstream': 'CutClaw', 'checks': results, 'scope': 'REDACTED_122'}

def attach_reference(request, root=None, *, images=None):
    images = list(images or [])
    reference = request.get('visual_requirement', {}).get('editing_reference', {})
    if not reference.get('video_path'):
        return images
    record = analyze_reference(Path(root or ROOT) / reference['video_path'])
    record = copy.deepcopy(record)
    sequence = record.get('reference_frame_sheets', {})
    for sheet in sequence.get('sheets', []):
        path = Path(sheet['path'])
        if not path.is_file():
            raise FileNotFoundError(f'REDACTED_123{path}')
        existing = next((i for i, image in enumerate(images) if Path(image).resolve() == path.resolve()), None)
        if existing is None:
            images.append(path)
            existing = len(images) - 1
        sheet['image_number'] = existing + 1
    request['reference_edit_events'] = record
    context = {'instruction': json.dumps(request.get('user_requirements', {}), ensure_ascii=False), 'footage': {'script': request.get('script', {}), 'pictures': request.get('pictures', {}), 'reference_events': record['edit'], 'reference_frame_sheets': sequence}, 'music': record['edit'].get('music')}
    if record.get('source_audio_observations'):
        context['footage']['reference_audio_observations'] = record['source_audio_observations']
    guidance = direct_guidance(context, images=images)
    request['direct_upstream_guidance'] = {key: value for key, value in guidance.items() if key != 'context'}
    return images

def _prior_window_clips(windows):
    entries = {}
    needed = {json.dumps(row, sort_keys=True) for row in windows}
    for path in (ROOT / 'REDACTED_124').glob('REDACTED_125'):
        try:
            mapping = json.loads(path.read_text(encoding='utf8'))
            movie = path.parent / 'source-pool.mp4'
            stat = movie.stat()
            if {'path': str(movie.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns} != mapping['proxy_identity']:
                continue
            rows = [{k: row[k] for k in ('source_identity', 'source_start_us', 'source_end_us')} for row in mapping['windows']]
            digest = hashlib.sha256(json.dumps({'windows': rows, 'proxy': 'REDACTED_126'}, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
            if path.parent.name != digest:
                continue
            for i, row in enumerate(rows):
                key = json.dumps(row, sort_keys=True)
                if key not in needed:
                    continue
                segment = path.parent / f'{i:05d}REDACTED_127'
                if segment.is_file() and 0 < segment.stat().st_mtime_ns <= movie.stat().st_mtime_ns:
                    span = mapping['windows'][i]
                    entries[key] = (segment, round((span['proxy_end_us'] - span['proxy_start_us']) * 30 / 1000000.0))
        except (OSError, KeyError, ValueError, TypeError):
            continue
    return entries

def prepare_cutclaw_library(pool):
    import subprocess
    proxy = pool['proxy_identity']
    reader_paths = ['run_cutclaw_aheng.py', 'REDACTED_128', 'REDACTED_129', 'REDACTED_130', 'REDACTED_131', 'REDACTED_132', 'REDACTED_133']
    ident = {'video': proxy, 'readers': {p: hashlib.sha256((ROOT / 'research' / p).read_bytes()).hexdigest() for p in reader_paths}}
    base = _cache('REDACTED_134', ident)
    video = base / 'Video'
    receipt = base / 'analysis-files.json'

    def entries():
        return {f.relative_to(video).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in video.rglob('*') if f.is_file() and f.suffix in {'REDACTED_61', 'REDACTED_135'}}
    if receipt.is_file():
        saved = json.loads(receipt.read_text(encoding='utf8'))
        if saved and entries() == saved:
            return video
        raise ValueError('REDACTED_136')
    subprocess.run([str(ROOT / 'REDACTED_48'), 'REDACTED_103', str(ROOT / 'REDACTED_104'), 'REDACTED_105', proxy['path'], 'REDACTED_137', str(Path(proxy['path']).parent / 'source-map.json'), 'REDACTED_106', 'REDACTED_85', str(base)], cwd=ROOT, check=True)
    files = entries()
    if not all((any((part in key for key in files)) for part in ('REDACTED_138', 'REDACTED_139', 'REDACTED_140', 'REDACTED_141'))):
        raise RuntimeError('REDACTED_142')
    receipt.write_text(json.dumps(files, sort_keys=True), encoding='utf8')
    return video

def select_with_cutclaw(package_root, candidates, music, request, instruction, *, shared_library=False):
    import subprocess
    track = music[request['bgm_id']]
    audio = Path(track['path']).resolve()
    stat = audio.stat()
    pool = prepare_cutclaw_source_pool(package_root, candidates)
    library = prepare_cutclaw_library(pool) if shared_library else None
    directory = _cache('REDACTED_143', {'pool': pool['proxy_identity'], 'audio': {'path': str(audio), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}, 'request': request, 'instruction': instruction, 'adapter_version': 1, **({'library_key': library.parent.name} if library else {})})
    selected = directory / 'selection.json'
    if not selected.is_file():
        if library is not None and (not (directory / 'Video').exists()):
            import shutil, tempfile
            with tempfile.TemporaryDirectory(dir=directory) as tmp:
                staged = Path(tmp) / 'Video'
                shutil.copytree(library, staged)
                staged.rename(directory / 'Video')
        subprocess.run([str(ROOT / 'REDACTED_48'), 'REDACTED_103', str(ROOT / 'REDACTED_104'), 'REDACTED_105', pool['proxy_identity']['path'], 'REDACTED_137', str(Path(pool['proxy_identity']['path']).parent / 'source-map.json'), 'REDACTED_83', str(audio), 'REDACTED_144', instruction, 'REDACTED_145', str(request['target_duration_us'] / 1000000), 'REDACTED_85', str(directory), 'REDACTED_146'], cwd=ROOT, check=True)
    selection = json.loads(selected.read_text(encoding='utf-8'))
    plan = json.loads(Path(selection['shot_plan']).read_text(encoding='utf-8'))
    selection['planned_shots'] = [{'section_index': section_index, 'shot_index': shot_index, 'target_duration_us': round(shot['time_duration'] * 1000000)} for section_index, section in enumerate(plan['video_structure']) for shot_index, shot in enumerate(section['shot_plan']['shots'])]
    result = restore_cutclaw_source_ranges(selection, pool)
    bind_cutclaw_selection(result, candidates, {row['source_id']: Path(package_root) / row['source_id'] for row in candidates.values()})
    bind_cutclaw_music(result, music)
    return result

def cutclaw_proxy_input(source, start_us, source_start_times):
    import subprocess
    if start_us >= 3000000:
        if source not in source_start_times:
            probe = json.loads(subprocess.check_output(['ffprobe', 'REDACTED_34', 'error', 'REDACTED_35', 'REDACTED_147', 'REDACTED_36', 'REDACTED_148', 'REDACTED_38', 'json', source], text=True))
            source_start_times[source] = probe['streams'][0].get('start_time')
        start_time = source_start_times[source]
        if start_time is not None and start_time != 'REDACTED_149' and (float(start_time) == 0):
            return (['REDACTED_150', 'REDACTED_44', str(max(0, start_us // 1000000 - 2)), 'REDACTED_7', source], '')
    return (['REDACTED_7', source], 'REDACTED_151')

def prepare_cutclaw_source_pool(package_root, candidates):
    import subprocess
    root = Path(package_root).resolve()
    sources = {}
    for candidate in candidates.values():
        source = (root / candidate['source_id']).resolve()
        stat = source.stat()
        identity = {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
        entry = sources.setdefault(str(source), {'identity': identity, 'windows': []})
        start, end = (candidate['source_start_us'], candidate['source_end_us'])
        if type(start) is not int or type(end) is not int or (not 0 <= start < end):
            raise ValueError('REDACTED_152')
        entry['windows'].append((start, end))
    if not sources:
        raise ValueError('REDACTED_153')
    windows = []
    for entry in sources.values():
        merged = []
        for start, end in sorted(entry['windows']):
            if merged and start <= merged[-1][1]:
                merged[-1][1] = max(end, merged[-1][1])
            else:
                merged.append([start, end])
        windows.extend(({'source_identity': entry['identity'], 'source_start_us': start, 'source_end_us': end} for start, end in merged))
    directory = _cache('REDACTED_154', {'windows': windows, 'proxy': 'REDACTED_126'})
    output = directory / 'source-pool.mp4'
    mapping_path = directory / 'source-map.json'
    if output.is_file() and mapping_path.is_file():
        mapping = json.loads(mapping_path.read_text(encoding='utf-8'))
        stat = output.stat()
        saved_identity = copy.deepcopy(mapping['proxy_identity'])
        saved_identity['path'] = str(Path(saved_identity['path']).resolve())
        if saved_identity == {'path': str(output.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}:
            return mapping
    frame_cursor, mapped = (0, [])
    source_start_times = {}
    prior = _prior_window_clips(windows)
    for index, window in enumerate(windows):
        clip = directory / f'{index:05d}REDACTED_127'
        if not clip.is_file():
            match = prior.get(json.dumps(window, sort_keys=True))
            if match:
                import shutil
                prior_clip, expected_frames = match
                stats = subprocess.run(['ffprobe', 'REDACTED_34', 'error', 'REDACTED_35', 'REDACTED_147', 'REDACTED_36', 'REDACTED_155', 'REDACTED_38', 'json', str(prior_clip)], capture_output=True, text=True)
                streams = json.loads(stats.stdout).get('streams', []) if not stats.returncode else []
                if streams and all((streams[0].get(k) == v for k, v in {'nb_frames': str(expected_frames), 'width': 1280, 'height': 720, 'r_frame_rate': 'REDACTED_156'}.items())):
                    reused = directory / f'{index:05d}.reuse.mp4'
                    shutil.copyfile(prior_clip, reused)
                    reused.replace(clip)
        if not clip.is_file():
            pending = directory / f'{index:05d}.pending.mp4'
            input_args, timing_filter = cutclaw_proxy_input(window['source_identity']['path'], window['source_start_us'], source_start_times)
            subprocess.run(['ffmpeg', 'REDACTED_34', 'error', 'REDACTED_13', 'REDACTED_157', '1', 'REDACTED_158', '1', *input_args, 'REDACTED_44', str(window['source_start_us'] / 1000000.0), 'REDACTED_45', str((window['source_end_us'] - window['source_start_us']) / 1000000.0), 'REDACTED_67', 'REDACTED_159', 'REDACTED_8', 'REDACTED_9', timing_filter + 'REDACTED_160', 'REDACTED_161', 'libx264', 'REDACTED_157', '1', 'REDACTED_162', 'fast', 'REDACTED_163', '24', 'REDACTED_164', 'yuv420p', str(pending)], check=True)
            pending.replace(clip)
        probe = json.loads(subprocess.check_output(['ffprobe', 'REDACTED_34', 'error', 'REDACTED_35', 'REDACTED_147', 'REDACTED_36', 'REDACTED_165', 'REDACTED_38', 'json', str(clip)], text=True))
        frames = int(probe['streams'][0]['nb_frames'])
        if frames < 1:
            raise ValueError('REDACTED_166')
        mapped.append({**window, 'proxy_start_us': round(frame_cursor * 1000000 / 30), 'proxy_end_us': round((frame_cursor + frames) * 1000000 / 30)})
        frame_cursor += frames
    concat = directory / 'concat.txt'
    concat.write_text(''.join((f'REDACTED_167{i:05d}REDACTED_168' for i in range(len(mapped)))), encoding='utf-8')
    pending = directory / 'REDACTED_169'
    subprocess.run(['ffmpeg', 'REDACTED_34', 'error', 'REDACTED_13', 'REDACTED_71', 'concat', 'REDACTED_170', '1', 'REDACTED_7', str(concat), 'REDACTED_67', 'REDACTED_159', 'REDACTED_171', 'copy', str(pending)], check=True)
    pending.replace(output)
    stat = output.stat()
    mapping = {'proxy_identity': {'path': str(output.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}, 'windows': mapped}
    mapping_path.write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding='utf-8')
    return mapping

def restore_cutclaw_source_ranges(selection, mapping):
    selected_identity = copy.deepcopy(selection['source_identity'])
    mapped_identity = copy.deepcopy(mapping['proxy_identity'])
    selected_identity['path'] = str(Path(selected_identity['path']).resolve())
    mapped_identity['path'] = str(Path(mapped_identity['path']).resolve())
    if selected_identity != mapped_identity:
        raise ValueError('REDACTED_172')
    restored = []
    for segment in selection['segments']:
        start, end = (segment['source_start_us'], segment['source_end_us'])
        if not 0 <= start < end <= mapping['windows'][-1]['proxy_end_us']:
            raise ValueError('REDACTED_173')
        for window in mapping['windows']:
            left, right = (max(start, window['proxy_start_us']), min(end, window['proxy_end_us']))
            if left >= right:
                continue
            source_start = min(window['source_end_us'], window['source_start_us'] + left - window['proxy_start_us'])
            source_end = min(window['source_end_us'], window['source_start_us'] + right - window['proxy_start_us'])
            if source_start >= source_end:
                raise ValueError('REDACTED_174')
            restored.append({**segment, 'source_identity': window['source_identity'], 'source_start_us': source_start, 'source_end_us': source_end, 'observation_canvas': 'REDACTED_175'})
    return {**selection, 'segments': restored}

def bind_cutclaw_music(selection, music):
    binding = copy.deepcopy(selection['music'])
    identity = binding['source_identity']
    path = Path(identity['path']).resolve()
    stat = path.stat()
    if stat.st_size != identity['bytes'] or stat.st_mtime_ns != identity['modified_ns']:
        raise ValueError('REDACTED_176')
    matches = [key for key, row in music.items() if Path(row['path']).resolve() == path]
    if len(matches) != 1:
        raise ValueError('REDACTED_177')
    start, end = (binding['source_start_us'], binding['source_end_us'])
    if type(start) is not int or type(end) is not int or (not 0 <= start < end):
        raise ValueError('REDACTED_178')
    if 'beat_times_us' in binding:
        beats = binding['beat_times_us']
        duration = binding['analyzed_duration_us']
        if type(duration) is not int or duration < end or (not isinstance(beats, list)) or any((type(t) is not int or not 0 <= t <= duration for t in beats)) or (beats != sorted(set(beats))):
            raise ValueError('REDACTED_179')
    binding['bgm_id'] = matches[0]
    return binding

def bind_cutclaw_selection(selection, candidates, source_paths):
    if selection.get('upstream') != 'CutClaw':
        raise ValueError('REDACTED_180')
    bound = []
    used = []
    targets = {(row['section_index'], row['shot_index']): row['target_duration_us'] for row in selection.get('planned_shots', [])}
    for segment in selection['segments']:
        identity = segment.get('source_identity', selection['source_identity'])
        source = Path(identity['path']).resolve()
        stat = source.stat()
        if stat.st_size != identity['bytes'] or stat.st_mtime_ns != identity['modified_ns']:
            raise ValueError('REDACTED_181')
        source_ids = {key for key, path in source_paths.items() if Path(path).resolve() == source}
        if not source_ids:
            raise ValueError('REDACTED_182')
        start, end = (segment['source_start_us'], segment['source_end_us'])
        if type(start) is not int or type(end) is not int or (not 0 <= start < end):
            raise ValueError('REDACTED_183')
        if any((source == previous and max(start, a) < min(end, b) for previous, a, b in used)):
            raise ValueError('REDACTED_184')
        cursor = start
        while cursor < end:
            matches = [(key, row) for key, row in candidates.items() if row['source_id'] in source_ids and row['source_start_us'] <= cursor < row['source_end_us']]
            if not matches:
                raise ValueError(f'REDACTED_185{cursor}:{end}REDACTED_186')
            covering = [(key, row) for key, row in matches if end <= row['source_end_us']]
            if covering:
                key, candidate = min(covering, key=lambda item: (item[1]['source_end_us'] - item[1]['source_start_us'], item[0]))
            else:
                key, candidate = max(matches, key=lambda item: item[1]['source_end_us'])
            right = min(end, candidate['source_end_us'])
            bound.append({'candidate_id': key, 'source_id': candidate['source_id'], 'source_window': {'source_start_us': cursor, 'source_end_us': right}, 'duration_us': right - cursor, 'upstream_shot': {'section_index': segment['section_index'], 'shot_index': segment['shot_index'], **({'target_duration_us': targets[segment['section_index'], segment['shot_index']]} if (segment['section_index'], segment['shot_index']) in targets else {})}, 'crop_center': copy.deepcopy(segment.get('crop_center')), 'subject_detections': copy.deepcopy(segment.get('subject_detections')), **({'observation_canvas': segment['observation_canvas']} if segment.get('observation_canvas') else {})})
            cursor = right
        used.append((source, start, end))
    if not bound:
        raise ValueError('REDACTED_187')
    return bound

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['REDACTED_188', 'REDACTED_189', 'REDACTED_190', 'REDACTED_191', 'REDACTED_192', 'REDACTED_193', 'REDACTED_194', 'REDACTED_195'])
    parser.add_argument('REDACTED_196', type=Path, required=True)
    parser.add_argument('REDACTED_85', type=Path)
    parser.add_argument('REDACTED_197', type=Path)
    parser.add_argument('REDACTED_198', type=Path, action='append', default=[])
    parser.add_argument('REDACTED_83', type=Path)
    parser.add_argument('REDACTED_199', type=Path)
    parser.add_argument('REDACTED_144')
    parser.add_argument('REDACTED_145', type=float)
    parser.add_argument('REDACTED_146', action='store_true')
    parser.add_argument('REDACTED_200', type=float)
    parser.add_argument('REDACTED_201', type=float)
    parser.add_argument('REDACTED_202', type=Path)
    parser.add_argument('REDACTED_203', type=int, default=10)
    args = parser.parse_args()
    if args.selection_only and args.action != 'REDACTED_194':
        parser.error('REDACTED_204')
    if args.action == 'REDACTED_190':
        if not args.audio or not args.reference:
            parser.error('REDACTED_205')
        print(json.dumps(register_reference_audio(args.input, args.reference, args.audio), ensure_ascii=False))
        return
    if args.action == 'REDACTED_195':
        if args.output is None or args.start is None or args.end is None:
            parser.error('REDACTED_206')
        if args.start < 0 or args.end <= args.start or args.n_frames < 1:
            parser.error('REDACTED_207')
        from scripts.aheng_timeline_view import render_timeline
        render_timeline(args.input.resolve(), args.start, args.end, args.output.resolve(), args.n_frames, args.transcript)
        return
    if args.action in ('REDACTED_193', 'REDACTED_194'):
        import subprocess
        if not args.output:
            parser.error('REDACTED_208')
        command = [str(ROOT / 'REDACTED_48'), 'REDACTED_103', str(ROOT / 'research' / ('run_direct_aheng.py' if args.action == 'REDACTED_193' else 'run_cutclaw_aheng.py')), 'REDACTED_105', str(args.input), 'REDACTED_85', str(args.output)]
        if args.action == 'REDACTED_193':
            if not args.music_db:
                parser.error('REDACTED_209')
            if not args.instruction or args.duration is None:
                parser.error('REDACTED_210')
            command += ['REDACTED_199', str(args.music_db), 'REDACTED_144', args.instruction, 'REDACTED_145', str(args.duration)]
        else:
            if not args.audio or not args.instruction:
                parser.error('REDACTED_211')
            if args.duration is None:
                parser.error('REDACTED_212')
            command += ['REDACTED_83', str(args.audio), 'REDACTED_144', args.instruction, 'REDACTED_145', str(args.duration)]
            if args.selection_only:
                command.append('REDACTED_146')
        subprocess.run(command, cwd=ROOT, check=True)
        return
    if args.action == 'REDACTED_188':
        result = analyze_source_actions(args.input)
    elif args.action == 'REDACTED_189':
        result = analyze_reference(args.input)
    else:
        value = json.loads(args.input.read_text(encoding='utf-8-sig'))
        if args.action == 'REDACTED_191':
            if args.reference:
                measured = analyze_reference(args.reference)
                request = value['semantic_matching']['request_input']
                value = {'instruction': json.dumps(request.get('user_requirements', {}), ensure_ascii=False), 'footage': {'script': request['script'], 'pictures': request['pictures'], 'reference_events': measured['edit']}, 'music': measured['edit'].get('music')}
            result = direct_guidance(value, images=args.image)
        else:
            result = review_plan(value)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'output': str(args.output), 'upstream': result.get('upstream'), 'actions': len(result.get('actions', []))}, ensure_ascii=False))
    else:
        print(json.dumps(result, ensure_ascii=False))
if __name__ == '__main__':
    main()
