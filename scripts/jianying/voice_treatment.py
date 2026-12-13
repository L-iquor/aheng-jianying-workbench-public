from array import array
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import wave
from .project_control import ProjectControlError
VOICE_FILTERS = {'high_pitch': 'REDACTED_11739', 'low_pitch': 'REDACTED_11740', 'electronic': 'REDACTED_11741'}
VOICE_BOUNDARY_FADE_MS = 10

def voice_treatment_range(start_us, end_us):
    return 0 <= start_us and 180000 <= end_us - start_us <= 2500000

def voice_treatment_windows(packaging, node_ranges):
    windows = []
    for item in packaging.get('voice_treatments', []):
        node = item.get('node')
        offset, duration = (item.get('offset_us'), item.get('duration_us'))
        if type(node) is not int or not 0 <= node < len(node_ranges) or type(offset) is not int or (type(duration) is not int) or (not voice_treatment_range(offset, offset + duration)) or (offset + duration > node_ranges[node]['voice_duration_us']) or (item.get('preset') not in VOICE_FILTERS):
            raise ProjectControlError('REDACTED_11742')
        start = node_ranges[node]['start_us'] + offset
        windows.append((start, start + duration, item['preset']))
    windows.sort()
    if any((a[1] > b[0] for a, b in zip(windows, windows[1:]))):
        raise ProjectControlError('REDACTED_11743')
    return windows

def _ffmpeg(args, **kwargs):
    result = subprocess.run(['ffmpeg', 'REDACTED_7721', 'REDACTED_998', 'error', *args], capture_output=True, timeout=120, **kwargs)
    if result.returncode:
        raise ProjectControlError('REDACTED_11744' + result.stderr.decode('utf-8', 'replace').strip())
    return result.stdout

def _file_identity(path):
    stat = path.stat()
    return {'path': str(path.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}

def treated_voice_source(path):
    try:
        receipt = json.loads(path.with_suffix('REDACTED_454').read_text(encoding='utf-8'))
        source = Path(receipt['source']['path'])
        if receipt['schema'] == 1 and receipt['output'] == _file_identity(path) and (receipt['source'] == _file_identity(source)):
            return source
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None

def _render_source(source, ranges, output_dir):
    stat = source.stat()
    identity = (str(source), stat.st_size, stat.st_mtime_ns, ranges, tuple(VOICE_FILTERS.items()), VOICE_BOUNDARY_FADE_MS)
    digest = hashlib.sha256(repr(identity).encode('utf-8')).hexdigest()[:24]
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / ('REDACTED_11745' + digest + 'REDACTED_558')
    if treated_voice_source(output) == source.resolve():
        return output
    with TemporaryDirectory(dir=output_dir) as temp:
        decoded = Path(temp) / 'source.wav'
        _ffmpeg(['REDACTED_1015', str(source), 'REDACTED_1057', 'REDACTED_1463', 'REDACTED_1064', '48000', 'REDACTED_1063', 'pcm_s16le', str(decoded)])
        with wave.open(str(decoded), 'rb') as reader:
            params = reader.getparams()
            samples = array('h', reader.readframes(params.nframes))
        channels, rate = (params.nchannels, params.framerate)
        for start, end, preset in ranges:
            left, right = (round(start * rate / 1000000.0), round(end * rate / 1000000.0))
            if not 0 <= left < right <= params.nframes:
                raise ProjectControlError('REDACTED_11746')
            original = samples[left * channels:right * channels]
            filters = VOICE_FILTERS[preset] + 'REDACTED_11747'
            format_args = ['REDACTED_1068', 's16le', 'REDACTED_1064', str(rate), 'REDACTED_1072', str(channels)]
            changed = array('h', _ffmpeg([*format_args, 'REDACTED_1015', 'REDACTED_4143', 'REDACTED_4147', filters, 'REDACTED_1056', f'{(right - left) / rate:.9f}', *format_args, 'REDACTED_2406'], input=original.tobytes()))
            if len(changed) != len(original):
                raise ProjectControlError('REDACTED_11748')
            fade_frames = min((right - left) // 2, rate * VOICE_BOUNDARY_FADE_MS // 1000)
            for frame in range(fade_frames):
                wet = frame / fade_frames
                for position in (frame, right - left - 1 - frame):
                    for channel in range(channels):
                        i = position * channels + channel
                        changed[i] = round(changed[i] * wet + original[i] * (1 - wet))
            samples[left * channels:right * channels] = changed
        pending = Path(temp) / 'treated.wav'
        with wave.open(str(pending), 'wb') as writer:
            writer.setparams(params)
            writer.writeframes(samples.tobytes())
        pending.replace(output)
        receipt = Path(temp) / 'REDACTED_11749'
        receipt.write_text(json.dumps({'schema': 1, 'source': _file_identity(source), 'output': _file_identity(output), 'source_ranges': ranges}), encoding='utf-8')
        receipt.replace(output.with_suffix('REDACTED_454'))
    return output

def apply_voice_treatments(project, draft_module, track_name, windows, output_dir):
    if not windows:
        return []
    track = project.script.tracks.get(track_name)
    if track is None:
        raise ProjectControlError('REDACTED_11750')
    covered = [0] * len(windows)
    results = []
    for segment in track.segments:
        target = segment.target_timerange
        source = segment.source_timerange
        ranges = []
        for i, (start, end, preset) in enumerate(windows):
            left, right = (max(target.start, start), min(target.end, end))
            if left >= right:
                continue
            covered[i] += right - left
            ranges.append((source.start + round((left - target.start) * source.duration / target.duration), source.start + round((right - target.start) * source.duration / target.duration), preset))
        if ranges:
            original = Path(segment.material_instance.path)
            treated = _render_source(original, ranges, output_dir)
            material = draft_module.AudioMaterial(str(treated))
            if source.end > material.duration + 25:
                raise ProjectControlError('REDACTED_11751')
            project.script.materials.audios.append(material)
            segment.material_id = material.material_id
            segment.material_instance = material
            results.append({'segment_id': segment.segment_id, 'source': str(original), 'path': str(treated), 'source_ranges': ranges})
    if any((duration != end - start for duration, (start, end, _) in zip(covered, windows))):
        raise ProjectControlError('REDACTED_11752')
    return results
