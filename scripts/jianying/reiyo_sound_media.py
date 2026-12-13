from fractions import Fraction
from pathlib import Path
import hashlib
import json
import math
import os
import subprocess
import uuid
import wave
from array import array

def measure_sound_resource(path):
    source = Path(path).resolve()
    stat = source.stat()
    probe = json.loads(subprocess.run(['ffprobe', 'REDACTED_998', 'error', 'REDACTED_999', 'REDACTED_7719', 'REDACTED_1002', 'REDACTED_11713', 'REDACTED_1004', 'json', str(source)], capture_output=True, check=True, timeout=30).stdout)
    rate, channels = (int(probe['streams'][0][key]) for key in ('sample_rate', 'channels'))
    raw = subprocess.run(['ffmpeg', 'REDACTED_998', 'error', 'REDACTED_1015', str(source), 'REDACTED_1057', 'REDACTED_1463', 'REDACTED_1071', 'REDACTED_1063', 'pcm_s16le', 'REDACTED_1068', 's16le', 'REDACTED_2406'], capture_output=True, check=True, timeout=60).stdout
    samples = array('h', raw)
    if not samples or rate <= 0 or channels <= 0 or len(samples) % channels:
        raise ValueError('REDACTED_11714' + str(source))
    peak = max((abs(value) for value in samples)) / 32768
    block = max(1, round(rate * 0.005)) * channels
    threshold = max(0.003, peak * 0.025)
    active = [index for index in range(0, len(samples), block) if math.sqrt(sum(((value / 32768) ** 2 for value in samples[index:index + block])) / len(samples[index:index + block])) >= threshold]
    decoded = round(len(samples) * 1000000 / (rate * channels))
    available = min(decoded, round(float(probe['format']['duration']) * 1000000))
    after = source.stat()
    identity = {'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
    if identity != {'bytes': after.st_size, 'modified_ns': after.st_mtime_ns}:
        raise ValueError('REDACTED_11715' + str(source))
    return {'file_identity': identity, 'measurement': {'file_duration_us': available, 'decoded_duration_us': decoded, 'onset_estimate_us': round(active[0] * 1000000 / (rate * channels)) if active else 0, 'tail_estimate_us': min(available, round(min(len(samples), active[-1] + block) * 1000000 / (rate * channels))) if active else 0, 'peak': peak, 'basis': 'REDACTED_11716', 'is_listening_approval': False}}

def sound_frame_layout(start_us, duration_us, fps):
    rate = Fraction(str(fps))
    if rate <= 0 or start_us < 0 or duration_us <= 0:
        raise ValueError('REDACTED_11717')
    frame_us = Fraction(1000000, 1) / rate
    first = math.floor(Fraction(start_us, 1) / frame_us)
    if int((first + 1) * frame_us) == start_us:
        first += 1
    last = math.ceil(Fraction(start_us + duration_us, 1) / frame_us)
    begin, end = (int(first * frame_us), int(last * frame_us))
    return {'start_us': begin, 'duration_us': end - begin, 'source_duration_us': int((last - first) * frame_us), 'leading_pad_us': start_us - begin, 'frame_count': last - first, 'fps': str(rate)}

def materialize_sound(item, fps, body_duration_us, output_dir):
    source = Path(item['path']).resolve()
    stat = source.stat()
    identity = {'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
    selection = item['selection']
    if identity != selection['file_identity']:
        raise ValueError('REDACTED_11718')
    start, duration = (int(item['start_us']), int(item['duration_us']))
    source_start = int(item.get('source_start_us', 0))
    measured = selection['measurement']
    fit = selection.get('window_fit')
    continuous = isinstance(fit, dict) and fit.get('mode') == 'continuous_action' and (selection.get('comparison', {}).get('trigger', {}).get('kind') in {'boiling', 'grilling', 'stir_frying', 'chopping'})
    short_cue = isinstance(fit, dict) and fit.get('mode') == 'short_cue'
    if fit and (not (continuous or short_cue)):
        raise ValueError('REDACTED_11719')
    if source_start < 0 or source_start > int(measured['onset_estimate_us']) or (not (continuous or short_cue) and source_start + duration < int(measured['tail_estimate_us'])) or (source_start + duration > int(measured['file_duration_us'])):
        raise ValueError('REDACTED_11720')
    if (continuous or short_cue) and start + duration > int(fit['timeline_end_us']):
        raise ValueError('REDACTED_11721')
    layout = sound_frame_layout(start, duration, fps)
    if layout['start_us'] + layout['duration_us'] > body_duration_us:
        raise ValueError('REDACTED_11722')
    probe = subprocess.run(['ffprobe', 'REDACTED_998', 'error', 'REDACTED_999', 'REDACTED_7719', 'REDACTED_1002', 'REDACTED_11723', 'REDACTED_1004', 'json', str(source)], capture_output=True, check=True)
    stream = json.loads(probe.stdout)['streams'][0]
    rate, channels = (int(stream['sample_rate']), int(stream['channels']))
    if rate <= 0 or not 1 <= channels <= 8:
        raise ValueError('REDACTED_11724')
    raw = subprocess.run(['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_1015', str(source), 'REDACTED_1057', 'REDACTED_1463', 'REDACTED_1071', 'REDACTED_1063', 'pcm_s16le', 'REDACTED_1068', 's16le', 'REDACTED_2406'], capture_output=True, check=True).stdout
    frame_bytes = channels * 2
    if len(raw) % frame_bytes:
        raise ValueError('REDACTED_11725')
    left = source_start * rate // 1000000
    right = math.ceil(Fraction((source_start + duration) * rate, 1000000))
    if int(measured['tail_estimate_us']) * rate // 1000000 > len(raw) // frame_bytes:
        raise ValueError('REDACTED_11726')
    selected = raw[left * frame_bytes:min(right * frame_bytes, len(raw))]
    fade_samples = 0
    if continuous:
        samples = array('h', selected)
        frames = len(samples) // channels
        fade_samples = min(frames // 2, round(int(fit['fade_us']) * rate / 1000000))
        for i in range(fade_samples):
            gain = i / max(1, fade_samples - 1)
            for channel in range(channels):
                for frame in (i, frames - 1 - i):
                    at = frame * channels + channel
                    samples[at] = round(samples[at] * gain)
        selected = samples.tobytes()
    prefix = round(Fraction(layout['leading_pad_us'] * rate, 1000000))
    count = math.ceil(Fraction(layout['frame_count'] * rate, 1) / Fraction(layout['fps']))
    required_samples = prefix + len(selected) // frame_bytes
    body_tail_trim_samples = 0
    if required_samples > count and short_cue and (layout['start_us'] + layout['duration_us'] == body_duration_us):
        available = count - prefix
        onset_sample = int(measured['onset_estimate_us']) * rate // 1000000
        if available <= 0 or left + available <= onset_sample or int(selection.get('sound_offset_us', 0)) >= duration:
            raise ValueError('REDACTED_11722')
        body_tail_trim_samples = len(selected) // frame_bytes - available
        selected = selected[:available * frame_bytes]
        duration = int(Fraction((left + available) * 1000000, rate)) - source_start
        if duration <= int(selection.get('sound_offset_us', 0)):
            raise ValueError('REDACTED_11722')
        required_samples = prefix + len(selected) // frame_bytes
    if short_cue and source_start + duration < int(measured['file_duration_us']):
        samples = array('h', selected)
        frames = len(samples) // channels
        fade_samples = min(frames // 2, round(int(fit['fade_us']) * rate / 1000000))
        for i in range(fade_samples):
            gain = i / max(1, fade_samples - 1)
            for channel in range(channels):
                at = (frames - 1 - i) * channels + channel
                samples[at] = round(samples[at] * gain)
        selected = samples.tobytes()
    if required_samples > count:
        from .reiyo_frame_clock import FrameClock
        clock = FrameClock(fps)
        first = clock.index(layout['start_us'])
        frames = math.ceil(Fraction(required_samples, rate) * clock.fps)
        layout.update(frame_count=frames, duration_us=clock.time(first + frames) - layout['start_us'], source_duration_us=clock.time(frames))
        count = math.ceil(Fraction(frames * rate, 1) / clock.fps)
        if layout['start_us'] + layout['duration_us'] > body_duration_us:
            raise ValueError('REDACTED_11722')
    pcm = bytes(prefix * frame_bytes) + selected
    pcm += bytes(count * frame_bytes - len(pcm))
    if {'bytes': source.stat().st_size, 'modified_ns': source.stat().st_mtime_ns} != identity:
        raise ValueError('REDACTED_11727')
    provenance = {'source': str(source), 'source_identity': identity, 'selected_source_start_us': source_start, 'selected_duration_us': duration, 'desired_timeline_start_us': start, 'layout': layout, 'sample_rate': rate, 'channels': channels, 'prefix_samples': prefix, 'selected_sample_count': len(selected) // frame_bytes, 'native_body_tail_trim_samples': body_tail_trim_samples, 'selected_pcm_sha256': hashlib.sha256(selected).hexdigest(), 'alignment_error_us': float(Fraction(prefix * 1000000, rate) - layout['leading_pad_us']), 'actual_listening': False}
    if continuous or short_cue:
        provenance['window_fit'] = {**fit, 'selected_source_end_us': source_start + duration, 'fade_samples_per_edge': fade_samples if continuous else 0, 'tail_fade_samples': fade_samples, 'original_measurement_preserved': True}
    if item.get('native_anchor_realization'):
        provenance['native_anchor_realization'] = item['native_anchor_realization']
    output_dir = Path(output_dir).resolve()
    unique = uuid.uuid4().hex
    target = output_dir / ('reiyo_sfx_' + unique + 'REDACTED_558')
    if os.name == 'nt' and len(str(target).encode('REDACTED_11728')) // 2 >= 260:
        target = output_dir / (unique + 'REDACTED_558')
        if len(str(target).encode('REDACTED_11728')) // 2 >= 260:
            raise ValueError('REDACTED_11729')
    try:
        from scripts.content_package_gate import guard_ffmpeg_output
    except ImportError:
        from content_package_gate import guard_ffmpeg_output
    target = guard_ffmpeg_output(target, 'audio_preprocess')
    target.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(target), 'wb') as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(pcm)
    provenance.update(path=str(target), sha256=hashlib.sha256(target.read_bytes()).hexdigest())
    target.with_suffix('REDACTED_454').write_text(json.dumps(provenance, ensure_ascii=False, indent=2), encoding='utf-8')
    return {**layout, 'path': str(target), 'source_start_us': 0, 'provenance': provenance}

def add_sound(project, draft_module, item, body_duration_us, output_dir, track, *, native_frame_clock=False):
    if native_frame_clock:
        from .reiyo_frame_clock import FrameClock, expression_sound_on_native_clock
        item = expression_sound_on_native_clock(item, project.script.fps)
        body_duration_us = FrameClock(project.script.fps).at(body_duration_us)
    media = materialize_sound(item, project.script.fps, body_duration_us, output_dir)
    segment = project.add_audio_safe(media['path'], media['start_us'], media['duration_us'], track)
    if segment is None:
        raise ValueError('REDACTED_11730')
    segment.target_timerange = draft_module.Timerange(media['start_us'], media['duration_us'])
    segment.source_timerange = draft_module.Timerange(0, media['source_duration_us'])
    segment.volume = float(item.get('volume', 1.0))
    return (segment, media)
