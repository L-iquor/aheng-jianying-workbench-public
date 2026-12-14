from __future__ import annotations
import asyncio
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import struct
import shutil
import wave
from contextlib import nullcontext
from pathlib import Path
try:
    from scripts.aheng_time import seconds_to_us
    from scripts.aheng_program_model import DEFAULT_TTS_TARGET_CPS
except ImportError:
    from aheng_time import seconds_to_us
    from aheng_program_model import DEFAULT_TTS_TARGET_CPS
PACKAGE = Path()
TTS_ROOT = Path()
PROBE_ROOT = Path()
TTS_SCRIPTS = Path('REDACTED_4080')
PODCAST_SPEAKER = 'liangliang_v8_clean_e1'
PODCAST_DISPLAY_NAME = 'REDACTED_1451'
PODCAST_RESOURCE_ID = 'liangliang_v8_clean_e1_s96'
PODCAST_BACKEND = 'REDACTED_1361'
TARGET_CPS = DEFAULT_TTS_TARGET_CPS
TTS_AUDIO_CLEANUP_VERSION = 2
TRAINED_TTS_AUDIO_CLEANUP_VERSION = 9
TRAINED_TTS_SYNTHESIS_FRAGMENT_VERSION = 4
TTS_VOICE_PROFILES = {'REDACTED_1451': {'backend': 'REDACTED_1361', 'speaker': 'liangliang_v8_clean_e1', 'resource_id': 'liangliang_v8_clean_e1_s96', 'model_id': 'liangliang_v8_clean_e1_s96_resemble_clarity_v1', 'production_status': 'approved', 'REDACTED_4085': 'REDACTED_4086', 'postprocess': 'REDACTED_4087', 'text_split_method': 'cut3', 'python': 'REDACTED_4088', 'gpt_root': 'REDACTED_4089', 'gpt_weight': 'REDACTED_4090', 'sovits_weight': 'REDACTED_4091', 'reference_audio': 'REDACTED_4092', 'reference_text': 'REDACTED_4093', 'resemble_runtime': 'REDACTED_4094', 'resemble_run_dir': 'REDACTED_4095', 'version': 'REDACTED_4096', 'device': 'cuda', 'is_half': True, 'top_k': 5, 'top_p': 0.85, 'temperature': 0.65, 'seed': 2333}, 'REDACTED_1452': {'backend': 'REDACTED_1361', 'speaker': 'xiebrorou_v3_g1_s2', 'resource_id': 'xiebrorou_v3_clearfix_g1_s2', 'model_id': 'REDACTED_4097', 'production_status': 'technical_qa_pass_user_listening_pending', 'REDACTED_4085': 'REDACTED_4098', 'postprocess': 'REDACTED_4099', 'playback_rate': 1.2, 'text_split_method': 'cut3', 'python': 'REDACTED_4088', 'gpt_root': 'REDACTED_4089', 'gpt_weight': 'REDACTED_4100', 'sovits_weight': 'REDACTED_4101', 'reference_audio': 'REDACTED_4102', 'reference_text': 'REDACTED_4103', 'resemble_runtime': 'REDACTED_4094', 'resemble_run_dir': 'REDACTED_4095', 'version': 'REDACTED_4096', 'device': 'cuda', 'is_half': True, 'top_k': 5, 'top_p': 0.85, 'temperature': 0.65, 'seed': 2333}, 'REDACTED_4081': {'backend': 'REDACTED_1361', 'speaker': 'xiaomu_tebieku_v1_v2', 'resource_id': 'xiaomu_tebieku_v1_v2_e2_s114', 'model_id': 'xiaomu_tebieku_v1_v2_e2_s114_spectral_clear_v2', 'production_status': 'approved', 'REDACTED_4085': 'REDACTED_4104', 'postprocess': 'REDACTED_4099', 'text_split_method': 'cut3', 'python': 'REDACTED_4088', 'gpt_root': 'REDACTED_4089', 'gpt_weight': 'REDACTED_4105', 'sovits_weight': 'REDACTED_4106', 'reference_audio': 'REDACTED_4107', 'reference_text': 'REDACTED_4108', 'resemble_runtime': 'REDACTED_4094', 'resemble_run_dir': 'REDACTED_4095', 'version': 'v2', 'device': 'cuda', 'is_half': True, 'top_k': 5, 'top_p': 0.85, 'temperature': 0.65, 'seed': 2333}, 'REDACTED_4082': {'backend': 'REDACTED_1361', 'speaker': 'dingdingdang_ganfanle_v1_v2', 'resource_id': 'dingdingdang_ganfanle_v1_v2_e2_s87', 'model_id': 'dingdingdang_ganfanle_v1_v2_e2_s87_spectral_clear_v2', 'production_status': 'approved', 'REDACTED_4085': 'REDACTED_4104', 'postprocess': 'REDACTED_4099', 'text_split_method': 'cut3', 'python': 'REDACTED_4088', 'gpt_root': 'REDACTED_4089', 'gpt_weight': 'REDACTED_4109', 'sovits_weight': 'REDACTED_4110', 'reference_audio': 'REDACTED_4111', 'reference_text': 'REDACTED_4112', 'resemble_runtime': 'REDACTED_4094', 'resemble_run_dir': 'REDACTED_4095', 'version': 'v2', 'device': 'cuda', 'is_half': True, 'top_k': 5, 'top_p': 0.85, 'temperature': 0.65, 'seed': 2333}, 'REDACTED_4083': {'backend': 'sami', 'speaker': 'zh_female_mizai_saturn_bigtts', 'resource_id': 'REDACTED_4113'}, 'REDACTED_4084': {'backend': 'sami', 'speaker': 'REDACTED_4114', 'resource_id': ''}}
DEFAULT_TTS_VOICE_NAME = 'REDACTED_1451'
REFERENCE_SAMPLE_VOICE_PREFIXES = {'liangliang_': 'REDACTED_1451', 'xiaomu_': 'REDACTED_4081', 'xiebrorou_': 'REDACTED_1452', 'dingding_': 'REDACTED_4082', 'dingdingdang_': 'REDACTED_4082'}
sys.path.insert(0, str(TTS_SCRIPTS))
from universal_tts import generate_voice_with_meta

def configure_tts_voice(display_name: str) -> None:
    global PODCAST_SPEAKER, PODCAST_DISPLAY_NAME, PODCAST_RESOURCE_ID, PODCAST_BACKEND
    name = str(display_name).strip()
    profile = TTS_VOICE_PROFILES.get(name)
    if profile is None:
        raise ValueError(f'REDACTED_4115{name}')
    PODCAST_DISPLAY_NAME = name
    PODCAST_SPEAKER = str(profile['speaker'])
    PODCAST_RESOURCE_ID = str(profile.get('resource_id', ''))
    PODCAST_BACKEND = str(profile.get('backend', 'sami'))

def tts_voice_name_for_reference_sample(reference_sample_id: str) -> str | None:
    sample_id = str(reference_sample_id).strip()
    for prefix, display_name in REFERENCE_SAMPLE_VOICE_PREFIXES.items():
        if sample_id.startswith(prefix):
            return display_name
    return None

def _explicit_tts_voice_from_text(requirement_text: str) -> str | None:
    text = str(requirement_text)
    clauses = re.split('REDACTED_4116', text)
    mentions: dict[str, bool] = {}
    commands = re.compile('REDACTED_4117')
    names = re.compile('REDACTED_401'.join((re.escape(name) for name in TTS_VOICE_PROFILES)))
    for clause in clauses:
        previous_end = 0
        for occurrence in names.finditer(clause):
            suffix = clause[occurrence.end():occurrence.end() + 12]
            if re.match('REDACTED_4118', suffix) and (not re.search('REDACTED_4119', clause)):
                previous_end = occurrence.end()
                continue
            prefix = clause[previous_end:occurrence.start()]
            instructions = list(commands.finditer(prefix))
            directive = instructions[-1] if instructions else None
            positive = directive is None or directive.lastgroup == 'positive'
            exclusive = positive and (bool(re.search('REDACTED_4120', prefix)) or (directive is not None and directive.group() in {'REDACTED_4121', 'REDACTED_4122'}))
            if exclusive:
                for name in tuple(mentions):
                    mentions[name] = False
            mentions[occurrence.group()] = positive
            previous_end = occurrence.end()
    matches = [name for name, positive in mentions.items() if positive]
    if len(matches) > 1:
        raise ValueError('REDACTED_4123')
    if not matches and mentions.get(DEFAULT_TTS_VOICE_NAME) is False:
        raise ValueError('REDACTED_4124')
    return matches[0] if matches else None

def configure_tts_voice_from_text(requirement_text: str, *, fallback_name: str | None=None) -> str:
    explicit = _explicit_tts_voice_from_text(requirement_text)
    fallback = str(fallback_name or '').strip()
    if fallback and fallback not in TTS_VOICE_PROFILES:
        raise ValueError(f'REDACTED_4125{fallback}')
    selected = explicit if explicit else fallback if fallback else DEFAULT_TTS_VOICE_NAME
    configure_tts_voice(selected)
    return PODCAST_DISPLAY_NAME

def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def probe_duration_us(path: Path) -> int:
    raw = subprocess.check_output(['ffprobe', 'REDACTED_998', 'error', 'REDACTED_1002', 'REDACTED_4126', 'REDACTED_1004', 'REDACTED_4127', str(path)], text=True, encoding='utf-8').strip()
    return seconds_to_us(raw)

def visible_chars(text: str) -> int:
    return len(re.sub('REDACTED_4128', '', text))

def caption_units(text: str, preferred: list[str] | None=None) -> list[str]:
    if preferred:
        return preferred
    clauses = [part for part in re.split('REDACTED_4129', text) if part]
    result: list[str] = []
    for clause in clauses:
        count = max(1, math.ceil(len(clause) / 10))
        base, extra = divmod(len(clause), count)
        cursor = 0
        for index in range(count):
            size = base + (1 if index < extra else 0)
            result.append(clause[cursor:cursor + size])
            cursor += size
    return result

def _current_tts_duration_us(slot: str, beat: int, text: str, target: Path, relative_target: str, *, measurement: dict | None=None, receipt_row: dict | None=None) -> int | None:
    if receipt_row is None:
        receipt_path = TTS_ROOT / 'podcast_tts_generation.json'
        if not receipt_path.is_file():
            return None
        try:
            receipt = read_json(receipt_path)
        except (OSError, UnicodeError, json.JSONDecodeError):
            return None
        matches = [row for row in receipt.get('nodes', []) if isinstance(row, dict) and row.get('slot') == slot and (row.get('node') == beat) and (row.get('path') == relative_target)]
        if len(matches) != 1:
            return None
        receipt_row = matches[0]
    row = receipt_row
    if row.get('path') != relative_target or row.get('slot') != slot:
        return None
    stat = target.stat()
    if not (row.get('authored_text') == text and row.get('backend') == PODCAST_BACKEND and (row.get('speaker') == PODCAST_DISPLAY_NAME) and (int(row.get('bytes', -1)) == stat.st_size) and (int(row.get('modified_ns', -1)) == stat.st_mtime_ns)):
        return None
    duration = row.get('duration_us')
    cleanup = row.get('tts_audio_cleanup', {})
    if not (isinstance(cleanup, dict) and cleanup.get('version') == (TRAINED_TTS_AUDIO_CLEANUP_VERSION if PODCAST_BACKEND == 'REDACTED_1361' else TTS_AUDIO_CLEANUP_VERSION) and (cleanup.get('output_duration_us') == duration) and (cleanup.get('synthesis_fragment_version') == TRAINED_TTS_SYNTHESIS_FRAGMENT_VERSION) and isinstance(cleanup.get('spoken_chars_per_second'), (int, float))):
        return None
    if measurement is not None:
        measurement['spoken_chars_per_second'] = cleanup['spoken_chars_per_second']
    return duration if type(duration) is int and duration > 0 else probe_duration_us(target)

async def make_tts(slot: str, beat: int, text: str) -> tuple[str, int, float]:
    return (await make_tts_batch([(slot, beat, text)]))[0]

def _reusable_tts_raw(row: dict, receipts: list[dict]) -> dict | None:
    raw = row['raw']
    if not raw.is_file():
        return None
    stat = raw.stat()
    identity = {'path': str(raw.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
    return next((saved for saved in receipts if isinstance(saved, dict) and str(saved.get('slot', '')).upper() == str(row['slot']).upper() and (saved.get('authored_text') == row['text']) and (saved.get('backend') == PODCAST_BACKEND) and (saved.get('speaker') == PODCAST_DISPLAY_NAME) and ((saved.get('tts_audio_cleanup') or {}).get('source_identity') == identity) and ((saved.get('tts_audio_cleanup') or {}).get('synthesis_fragment_version') == TRAINED_TTS_SYNTHESIS_FRAGMENT_VERSION)), None)

def _tts_job_target(slot: str, beat: int, text: str, receipts: list[dict]) -> tuple[Path, dict]:
    matches = [row for row in receipts if row.get('slot') == slot and row.get('authored_text') == text and (row.get('backend') == PODCAST_BACKEND) and (row.get('speaker') == PODCAST_DISPLAY_NAME) and ((row.get('tts_audio_cleanup') or {}).get('synthesis_fragment_version') == TRAINED_TTS_SYNTHESIS_FRAGMENT_VERSION)]
    matches.sort(key=lambda row: row.get('node') != beat)
    for row in matches:
        target = PACKAGE / str(row.get('path', ''))
        if row.get('path') and target.is_file():
            stat = target.stat()
            if row.get('bytes') == stat.st_size and row.get('modified_ns') == stat.st_mtime_ns:
                return (target, row)
        raw_identity = (row.get('tts_audio_cleanup') or {}).get('source_identity', {})
        raw = Path(str(raw_identity.get('path', '')))
        if raw.is_file() and raw.name.endswith('_trained.wav'):
            target = raw.with_name(raw.name[:-len('_trained.wav')] + 'REDACTED_560')
            if _reusable_tts_raw({'slot': slot, 'beat': beat, 'text': text, 'raw': raw}, [row]):
                return (target, row)
    target = TTS_ROOT / slot / f'{beat:02d}REDACTED_560'
    if target.exists() or any((row.get('path') == target.relative_to(PACKAGE).as_posix() for row in receipts)):
        identity = hashlib.sha256(f'{PODCAST_BACKEND}REDACTED_4130{PODCAST_DISPLAY_NAME}REDACTED_4131{TRAINED_TTS_SYNTHESIS_FRAGMENT_VERSION}REDACTED_4130{text}'.encode()).hexdigest()[:16]
        target = target.with_name(f'{beat:02d}-{identity}REDACTED_560')
    return (target, {})

def _normalize_chained_ogg(raw: Path, target: Path) -> bool:
    data = raw.read_bytes()
    if not data.startswith(b'REDACTED'):
        return False
    streams: list[bytes] = []
    offset = start = 0
    serial = None
    sequence = 0
    channels = None
    while offset < len(data):
        if data[offset:offset + 4] != b'REDACTED' or offset + 27 > len(data):
            raise RuntimeError('REDACTED_4132')
        count = data[offset + 26]
        header_end = offset + 27 + count
        if header_end > len(data):
            raise RuntimeError('REDACTED_4133')
        end = header_end + sum(data[offset + 27:header_end])
        if end > len(data) or data[offset + 4] != 0:
            raise RuntimeError('REDACTED_4134')
        flags = data[offset + 5]
        current, page = struct.unpack_from('REDACTED_4135', data, offset + 14)
        if serial is None:
            if not flags & 2 or page != 0:
                raise RuntimeError('REDACTED_4136')
            payload = data[header_end:end]
            if not payload.startswith(b'REDACTED') or len(payload) < 19:
                raise RuntimeError('REDACTED_4137')
            channel_count = payload[9]
            if channel_count not in (1, 2) or channels not in (None, channel_count):
                raise RuntimeError('REDACTED_4138')
            channels = channel_count
            serial, sequence, start = (current, 0, offset)
        elif flags & 2:
            raise RuntimeError('REDACTED_4139')
        if current != serial or page != sequence:
            raise RuntimeError('REDACTED_4140')
        sequence += 1
        if flags & 4:
            streams.append(data[start:end])
            serial = None
        offset = end
    if serial is not None or not streams:
        raise RuntimeError('REDACTED_4141')
    if len(streams) == 1:
        return False
    with wave.open(str(target), 'wb') as output:
        output.setnchannels(channels)
        output.setsampwidth(4)
        output.setframerate(48000)
        for stream in streams:
            decoded = subprocess.run(['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_4142', 'REDACTED_1068', 'ogg', 'REDACTED_1015', 'REDACTED_4143', 'REDACTED_1057', 'REDACTED_1463', 'REDACTED_1064', '48000', 'REDACTED_1072', str(channels), 'REDACTED_1063', 'pcm_s32le', 'REDACTED_1068', 's32le', 'REDACTED_2406'], input=stream, capture_output=True, check=True, timeout=120).stdout
            if not decoded or len(decoded) % (4 * channels):
                raise RuntimeError('REDACTED_4144')
            output.writeframesraw(decoded)
    return True

def _tempo_convert(raw: Path, target: Path, text: str, *, cleanup: dict | None=None) -> tuple[int, float]:
    with tempfile.TemporaryDirectory(prefix='REDACTED_4145') as directory:
        normalized = Path(directory) / 'continuous.wav'
        source = normalized if _normalize_chained_ogg(raw, normalized) else raw
        result = _tempo_convert_continuous(source, target, text, cleanup=cleanup)
    if cleanup is not None:
        stat = raw.stat()
        cleanup['source_identity'] = {'path': str(raw.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
        cleanup['source_clock'] = 'continuous_decoded_audio'
    return result

def _tts_silence_intervals(raw: Path, duration_us: int) -> list[tuple[int, int]]:
    stat = raw.stat()
    completed = subprocess.run(['ffmpeg', 'REDACTED_1011', 'REDACTED_4146', 'REDACTED_1015', str(raw), 'REDACTED_4147', 'REDACTED_4148', 'REDACTED_1068', 'null', '-'], capture_output=True, text=True, encoding='utf-8', errors='replace', check=True)
    intervals = []
    begin = None
    for line in completed.stderr.splitlines():
        match = re.search('REDACTED_4149', line)
        if match:
            begin = seconds_to_us(float(match.group(1)))
        match = re.search('REDACTED_4150', line)
        if match and begin is not None:
            intervals.append((begin, seconds_to_us(float(match.group(1)))))
            begin = None
    if begin is not None:
        intervals.append((begin, duration_us))
    current = raw.stat()
    if (stat.st_size, stat.st_mtime_ns) != (current.st_size, current.st_mtime_ns):
        raise RuntimeError('REDACTED_4151')
    return [(max(0, start), min(duration_us, end)) for start, end in intervals if min(duration_us, end) > max(0, start)]

def _spoken_bounds_from_silences(intervals: list[tuple[int, int]], duration_us: int) -> tuple[int, int]:
    start = max((end for begin, end in intervals if begin == 0), default=0)
    end = min((begin for begin, end in intervals if end >= duration_us - 1000), default=duration_us)
    if not 0 <= start < end <= duration_us:
        raise RuntimeError('REDACTED_4152')
    return (start, end)

def _tts_spoken_bounds(raw: Path, duration_us: int) -> tuple[int, int]:
    return _spoken_bounds_from_silences(_tts_silence_intervals(raw, duration_us), duration_us)

def _trained_tts_pause_plan(raw: Path, text: str, *, playback_rate: float=1.0) -> dict:
    before = probe_duration_us(raw)
    if visible_chars(text) <= 0:
        raise RuntimeError('REDACTED_4153')
    if not 0.5 <= playback_rate <= 2.0:
        raise RuntimeError(f'REDACTED_4154{playback_rate}')
    try:
        from scripts.aheng_smart_edit import plan_authorized_pause_cleanup
    except ImportError:
        from aheng_smart_edit import plan_authorized_pause_cleanup
    quiet = _tts_silence_intervals(raw, before)
    left, right = _spoken_bounds_from_silences(quiet, before)
    middle = [(a, b) for a, b in quiet if left < a < b < right]
    edges = [(max(0, left - 40000), min(right, left + 600000)), (max(left, right - 400000), min(before, right + 40000))]
    if middle:
        edges[0] = (edges[0][0], min(middle[0][0], edges[0][1]))
        edges[1] = (max(middle[-1][1], edges[1][0]), edges[1][1])
    if edges[0][1] >= edges[1][0]:
        edges = [(edges[0][0], edges[1][1])]
    protected = [{'source_start_us': a, 'source_end_us': b} for a, b in edges]
    result = plan_authorized_pause_cleanup([{'protected_source_ranges': protected, 'id': 'REDACTED_4155', 'path': str(raw.resolve()), 'source_start_us': 0, 'source_end_us': before, 'text': text, 'semantic_text': text, 'transcript_segments': [], 'pause_analysis_root': str(raw.parent / 'REDACTED_4156')}])['segments'][0]
    cursor = 0
    mapping = []
    for interval in result['source_ranges']:
        length = interval['source_end_us'] - interval['source_start_us']
        mapping.append({**interval, 'playback_start_us': round(cursor / playback_rate), 'playback_end_us': round((cursor + length) / playback_rate)})
        cursor += length
    return {'input_duration_us': before, 'source_start_us': mapping[0]['source_start_us'], 'source_end_us': mapping[-1]['source_end_us'], 'tempo_factor': playback_rate, 'playback_mapping': mapping, 'removed_ranges': result['pause_cleanup']['removed_ranges'], 'expected_output_duration_us': round(cursor / playback_rate), 'pause_cleanup': result['pause_cleanup'], 'final_pause_audit': result['pause_cleanup']['final_cut_audit'], 'human_listened': False}

def _convert_trained_tts(raw: Path, target: Path, text: str, *, cleanup: dict | None) -> tuple[int, float]:
    playback_rate = float(TTS_VOICE_PROFILES.get(PODCAST_DISPLAY_NAME, {}).get('playback_rate', 1.0))
    plan = _trained_tts_pause_plan(raw, text, playback_rate=playback_rate)
    filters = []
    labels = []
    for index, row in enumerate(plan['playback_mapping']):
        label = f'kept{index}'
        filters.append(f"REDACTED_4157{row['source_start_us'] / 1000000:.6f}REDACTED_4158{row['source_end_us'] / 1000000:.6f}REDACTED_4159{label}]")
        labels.append(f'[{label}]')
    joined = 'joined' if playback_rate != 1.0 else 'out'
    filters.append(f"{''.join(labels)}REDACTED_1465{len(labels)}REDACTED_4160{joined}]")
    if playback_rate != 1.0:
        filters.append(f'[{joined}REDACTED_4161{playback_rate:.8f}REDACTED_1467')
    pending = target.with_name(target.stem + 'REDACTED_4162' + target.suffix)
    subprocess.run(['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_1021', 'REDACTED_1015', str(raw), 'REDACTED_1085', ';'.join(filters), 'REDACTED_1057', 'REDACTED_1467', 'REDACTED_1063', 'libopus', 'REDACTED_1468', 'REDACTED_1469', str(pending)], check=True)
    duration = probe_duration_us(pending)
    if abs(duration - plan['expected_output_duration_us']) > 50000:
        raise RuntimeError('REDACTED_4163')
    pending.replace(target)
    speed = visible_chars(text) * 1000000 / duration
    if cleanup is not None:
        cleanup.update({**plan, 'version': TRAINED_TTS_AUDIO_CLEANUP_VERSION, 'method': 'trained_voice_reiyo_sound_edge_pause_cleanup_and_profile_tempo', 'playback_rate': playback_rate, 'output_duration_us': duration, 'spoken_chars_per_second': speed, 'speed_measurement': 'authored_characters_per_complete_cleaned_audio_second'})
    return (duration, speed)

def _tts_tempo_plan(raw: Path, text: str) -> dict:
    before = probe_duration_us(raw)
    chars = visible_chars(text)
    if chars <= 0:
        raise RuntimeError('REDACTED_4153')
    spoken_start, spoken_end = _tts_spoken_bounds(raw, before)
    desired = round(chars / TARGET_CPS * 1000000)
    factor = (spoken_end - spoken_start) / desired
    guard = round(100000 * factor)
    start = max(0, spoken_start - guard)
    end = min(before, spoken_end + guard)
    return {'source_start_us': start, 'source_end_us': end, 'spoken_start_us': spoken_start, 'spoken_end_us': spoken_end, 'tempo_factor': factor, 'input_duration_us': before, 'input_spoken_chars_per_second': chars * 1000000 / (spoken_end - spoken_start)}

def _tempo_convert_continuous(raw: Path, target: Path, text: str, *, cleanup: dict | None=None) -> tuple[int, float]:
    if PODCAST_BACKEND == 'REDACTED_1361':
        return _convert_trained_tts(raw, target, text, cleanup=cleanup)
    plan = _tts_tempo_plan(raw, text)
    chars = visible_chars(text)
    factor = plan['tempo_factor']
    filters: list[str] = [f"REDACTED_4164{plan['source_start_us'] / 1000000:.6f}REDACTED_4158{plan['source_end_us'] / 1000000:.6f}", 'REDACTED_4165']
    while factor > 2.0:
        filters.append('REDACTED_4166')
        factor /= 2.0
    while factor < 0.5:
        filters.append('REDACTED_4167')
        factor /= 0.5
    filters.append(f'REDACTED_4168{factor:.8f}')
    subprocess.run(['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_1021', 'REDACTED_1015', str(raw), 'REDACTED_4169', ','.join(filters), 'REDACTED_1063', 'libopus', 'REDACTED_1468', 'REDACTED_1469', str(target)], check=True)
    duration = probe_duration_us(target)
    spoken_start, spoken_end = _tts_spoken_bounds(target, duration)
    speed = chars * 1000000 / (spoken_end - spoken_start)
    if not 4.2 <= speed <= 5.0:
        raise RuntimeError(f'REDACTED_4170{speed:.3f}REDACTED_4171')
    if cleanup is not None:
        cleanup.update({'version': TTS_AUDIO_CLEANUP_VERSION, 'method': 'tts_edge_silence_then_spoken_interval_tempo', **plan, 'output_duration_us': duration, 'output_spoken_start_us': spoken_start, 'output_spoken_end_us': spoken_end, 'spoken_chars_per_second': speed, 'playback_mapping': [{'source_start_us': plan['source_start_us'], 'source_end_us': plan['source_end_us'], 'playback_start_us': 0, 'playback_end_us': duration}]})
    return (duration, speed)

def _write_tts_receipt(rows: list[dict]) -> None:
    try:
        from scripts.aheng_stage_contracts import write_json_batch
    except ImportError:
        from aheng_stage_contracts import write_json_batch
    receipt_path = TTS_ROOT / 'podcast_tts_generation.json'
    receipt = read_json(receipt_path) if receipt_path.is_file() else {}
    replaced = {(str(row.get('slot', '')).upper(), int(row.get('node', -1))) for row in rows}
    nodes = [row for row in receipt.get('nodes', []) if (str(row.get('slot', '')).upper(), int(row.get('node', -1))) not in replaced]
    nodes.extend(rows)
    nodes.sort(key=lambda row: (str(row.get('slot', '')), int(row.get('node', -1))))
    receipt['voice'] = {'display_name': PODCAST_DISPLAY_NAME, 'speaker': PODCAST_SPEAKER, 'resource_id': PODCAST_RESOURCE_ID, 'backend': PODCAST_BACKEND, 'target_chars_per_second': None if PODCAST_BACKEND == 'REDACTED_1361' else TARGET_CPS, 'speed_policy': 'natural_trained_voice' if PODCAST_BACKEND == 'REDACTED_1361' else 'target_cps'}
    receipt['nodes'] = nodes
    write_json_batch({receipt_path: receipt}, allowed_root=PACKAGE)

async def make_tts_batch(jobs: list[tuple[str, int, str]], *, regeneration: dict | None=None, reuse_raw_only: bool=False) -> list[tuple[str, int, float]]:
    if not PACKAGE.name or not TTS_ROOT.name:
        raise RuntimeError('REDACTED_4172')
    if not jobs:
        return []
    results: list[tuple[str, int, float] | None] = [None] * len(jobs)
    pending: list[dict] = []
    receipt_path = TTS_ROOT / 'podcast_tts_generation.json'
    saved_nodes = read_json(receipt_path).get('nodes', []) if receipt_path.is_file() else []
    targets = [_tts_job_target(slot, beat, text, saved_nodes) for slot, beat, text in jobs]
    if reuse_raw_only:
        if regeneration or PODCAST_BACKEND != 'REDACTED_1361':
            raise RuntimeError('REDACTED_4173')
        for (slot, beat, text), (target, _) in zip(jobs, targets, strict=True):
            raw_row = {'slot': slot, 'beat': beat, 'text': text, 'raw': target.with_name(target.stem + '_trained.wav')}
            if _reusable_tts_raw(raw_row, saved_nodes) is None:
                raise RuntimeError(f'{slot}:{beat}REDACTED_4174')
    requested_regeneration = {}
    regeneration_id = str((regeneration or {}).get('operation_id', ''))
    if regeneration:
        if PODCAST_BACKEND != 'REDACTED_1361' or not re.fullmatch('REDACTED_1343', regeneration_id):
            raise RuntimeError('REDACTED_4175')
        current_jobs = {(slot, beat): text for slot, beat, text in jobs}
        for target in regeneration.get('targets', []):
            identity = (target['slot'], target['node'])
            if current_jobs.get(identity) != target.get('text'):
                raise RuntimeError('REDACTED_4176')
            requested_regeneration[identity] = target

    def finish_node(row: dict) -> None:
        if not row['raw'].is_file():
            raise RuntimeError(f"{row['slot']}REDACTED_4177{row['beat']}REDACTED_4178")
        cleanup: dict = {}
        duration, speed = _tempo_convert(row['raw'], row['target'], row['text'], cleanup=cleanup)
        if PODCAST_BACKEND == 'REDACTED_1361':
            cleanup['synthesis_fragment_version'] = TRAINED_TTS_SYNTHESIS_FRAGMENT_VERSION
            if row.get('REDACTED_4179'):
                previous_split = row['REDACTED_4179'].get('tts_audio_cleanup', {}).get('text_split_method')
                if previous_split:
                    cleanup['text_split_method'] = previous_split
                cleanup['reused_generated_audio'] = True
            else:
                cleanup['text_split_method'] = TTS_VOICE_PROFILES[PODCAST_DISPLAY_NAME]['text_split_method']
        stat = row['target'].stat()
        _write_tts_receipt([{'slot': row['slot'], 'node': row['beat'], 'authored_text': row['text'], 'path': row['relative_target'], 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'duration_us': duration, 'backend': PODCAST_BACKEND, 'speaker': PODCAST_DISPLAY_NAME, 'tts_audio_cleanup': cleanup, **({'generation': row['generation']} if row.get('generation') else {}), **({'regeneration_operation_id': row['regeneration_operation_id'], 'superseded_audio': row['superseded_audio']} if row.get('regeneration_operation_id') else {})}])
        results[row['job_index']] = (row['relative_target'], duration, speed)
    for job_index, (slot, beat, text) in enumerate(jobs):
        target, prior = targets[job_index]
        if (slot, beat) in requested_regeneration and (not prior):
            target = TTS_ROOT / slot / f'{beat:02d}REDACTED_560'
        target.parent.mkdir(parents=True, exist_ok=True)
        relative_target = target.resolve().relative_to(PACKAGE.resolve()).as_posix()
        measurement: dict = {}
        regenerate = (slot, beat) in requested_regeneration and prior.get('regeneration_operation_id') != regeneration_id
        duration = _current_tts_duration_us(slot, beat, text, target, relative_target, measurement=measurement, receipt_row=prior or None) if target.is_file() and (not regenerate) else None
        if duration is not None:
            speed = measurement.get('spoken_chars_per_second', visible_chars(text) / (duration / 1000000))
            if PODCAST_BACKEND == 'REDACTED_1361' and speed > 0 or 4.2 <= speed <= 5.0:
                results[job_index] = (relative_target, duration, speed)
                if prior and prior.get('node') != beat:
                    _write_tts_receipt([{**prior, 'node': beat}])
                continue
        row = {'job_index': job_index, 'slot': slot, 'beat': beat, 'text': text, 'target': target, 'relative_target': relative_target, 'raw': target.with_name(target.stem + ('_trained.wav' if PODCAST_BACKEND == 'REDACTED_1361' else '_raw.ogg'))}
        row['REDACTED_4179'] = None if regenerate else _reusable_tts_raw(row, saved_nodes)
        if regenerate:
            row['regeneration_operation_id'] = regeneration_id
            row['superseded_audio'] = []
            for previous in (row['raw'], target):
                if previous.is_file():
                    backup = previous.with_name(f'{previous.stem}REDACTED_4180{regeneration_id}{previous.suffix}')
                    if not backup.exists():
                        shutil.copy2(previous, backup)
                    stat = backup.stat()
                    row['superseded_audio'].append({'path': str(backup.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns})
        if row['REDACTED_4179'] is not None:
            for key in ('regeneration_operation_id', 'superseded_audio', 'generation'):
                if key in row['REDACTED_4179']:
                    row[key] = row['REDACTED_4179'][key]
            finish_node(row)
        else:
            pending.append(row)
    if pending and PODCAST_BACKEND == 'REDACTED_1361':
        if reuse_raw_only:
            raise RuntimeError('REDACTED_4181')
        profile = dict(TTS_VOICE_PROFILES[PODCAST_DISPLAY_NAME])
        profile['synthesis_fragment_version'] = TRAINED_TTS_SYNTHESIS_FRAGMENT_VERSION
        python = Path(str(profile.pop('python'))).resolve()
        if not python.is_file():
            raise RuntimeError(f'REDACTED_4182{python}')
        runner = Path(__file__).with_name('aheng_trained_tts.py').resolve()
        run_root = PACKAGE / 'REDACTED_1301' / 'REDACTED_4183'
        run_root.mkdir(parents=True, exist_ok=True)
        with nullcontext(tempfile.mkdtemp(prefix='REDACTED_4184', dir=run_root)) as directory:
            temp = Path(directory)
            request_path = temp / 'request.json'
            result_path = temp / 'result.json'
            request_path.write_text(json.dumps({'profile': profile, 'jobs': [{'text': row['text'], 'output': str(row['raw']), 'generation_id': row.get('regeneration_operation_id', '')} for row in pending]}, ensure_ascii=False, indent=2), encoding='utf-8')

            def run_local() -> subprocess.CompletedProcess[str]:
                return subprocess.run([str(python), str(runner), 'REDACTED_4185', str(request_path), 'REDACTED_4186', str(result_path)], capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'REDACTED_4187': '1', 'PYTHONUNBUFFERED': '1'}, check=False)
            completed = await asyncio.to_thread(run_local)
            (temp / 'stdout.log').write_text(completed.stdout, encoding='utf-8')
            (temp / 'stderr.log').write_text(completed.stderr, encoding='utf-8')
            generated = read_json(result_path) if result_path.is_file() else {}
            if generated and generated.get('model_id') != profile['model_id']:
                raise RuntimeError('REDACTED_4188')
            completed_indices: set[int] = set()
            for result in generated.get('jobs', []):
                index = result.get('index')
                if type(index) is not int or index in completed_indices or (not 0 <= index < len(pending)):
                    raise RuntimeError('REDACTED_4189')
                row = pending[index]
                raw = row['raw']
                if Path(str(result.get('output', ''))).resolve() != raw.resolve() or result.get('text') != row['text'] or (not raw.is_file()) or (result.get('bytes') != raw.stat().st_size) or (result.get('modified_ns') != raw.stat().st_mtime_ns):
                    raise RuntimeError('REDACTED_4190')
                row['generation'] = {'model_id': generated['model_id'], 'speaker': profile['speaker'], 'resource_id': profile['resource_id'], 'request_path': str(request_path), 'result_path': str(result_path), 'preparation_path': str(result.get('preparation', '')), 'source_identity': {'path': str(raw.resolve()), 'bytes': result['bytes'], 'modified_ns': result['modified_ns']}}
                finish_node(row)
                completed_indices.add(index)
            retry_recovered = False
            retry_required = generated.get('retry_required', [])
            if retry_required:
                failed_indices = []
                for failure in retry_required:
                    index = failure.get('index') if isinstance(failure, dict) else None
                    if type(index) is not int or index in failed_indices or index in completed_indices or (not 0 <= index < len(pending)):
                        raise RuntimeError('REDACTED_4191')
                    failed_indices.append(index)
                retry_rows = [(index, pending[index]) for index in failed_indices]
                retry_directory = temp / 'REDACTED_4192'
                retry_directory.mkdir()
                retry_request_path = retry_directory / 'request.json'
                retry_result_path = retry_directory / 'result.json'
                retry_request_path.write_text(json.dumps({'profile': profile, 'jobs': [{'text': row['text'], 'output': str(row['raw']), 'generation_id': hashlib.sha256(('REDACTED_4193' + profile['model_id'] + 'REDACTED_4130' + str(row['raw'].resolve()) + 'REDACTED_4130' + row['text']).encode('utf-8')).hexdigest()[:32]} for _index, row in retry_rows]}, ensure_ascii=False, indent=2), encoding='utf-8')

                def run_local_retry() -> subprocess.CompletedProcess[str]:
                    return subprocess.run([str(python), str(runner), 'REDACTED_4185', str(retry_request_path), 'REDACTED_4186', str(retry_result_path)], capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'REDACTED_4187': '1', 'PYTHONUNBUFFERED': '1'}, check=False)
                retry_completed = await asyncio.to_thread(run_local_retry)
                (retry_directory / 'stdout.log').write_text(retry_completed.stdout, encoding='utf-8')
                (retry_directory / 'stderr.log').write_text(retry_completed.stderr, encoding='utf-8')
                retry_generated = read_json(retry_result_path) if retry_result_path.is_file() else {}
                if retry_generated and retry_generated.get('model_id') != profile['model_id']:
                    raise RuntimeError('REDACTED_4194')
                retry_indices: set[int] = set()
                for result in retry_generated.get('jobs', []):
                    retry_index = result.get('index')
                    if type(retry_index) is not int or retry_index in retry_indices or (not 0 <= retry_index < len(retry_rows)):
                        raise RuntimeError('REDACTED_4195')
                    original_index, row = retry_rows[retry_index]
                    raw = row['raw']
                    if Path(str(result.get('output', ''))).resolve() != raw.resolve() or result.get('text') != row['text'] or (not raw.is_file()) or (result.get('bytes') != raw.stat().st_size) or (result.get('modified_ns') != raw.stat().st_mtime_ns):
                        raise RuntimeError('REDACTED_4196')
                    row['generation'] = {'model_id': retry_generated['model_id'], 'speaker': profile['speaker'], 'resource_id': profile['resource_id'], 'request_path': str(retry_request_path), 'result_path': str(retry_result_path), 'preparation_path': str(result.get('preparation', '')), 'source_identity': {'path': str(raw.resolve()), 'bytes': result['bytes'], 'modified_ns': result['modified_ns']}, 'quality_repair': 'batch_consistency_single_retry_v1'}
                    finish_node(row)
                    completed_indices.add(original_index)
                    retry_indices.add(retry_index)
                if retry_completed.returncode or retry_generated.get('ok') is not True or len(retry_indices) != len(retry_rows):
                    raise RuntimeError(f'REDACTED_4197{retry_directory}REDACTED_4198{retry_completed.stdout}REDACTED_4199{retry_completed.stderr}')
                retry_recovered = True
            if completed.returncode or (generated.get('ok') is not True and (not retry_recovered)) or len(completed_indices) != len(pending):
                raise RuntimeError(f'REDACTED_4200{completed.returncode}REDACTED_4201{temp}REDACTED_4198{completed.stdout}REDACTED_4199{completed.stderr}')
    elif pending:
        for row in pending:
            generated, backend = await generate_voice_with_meta(row['text'], str(row['raw']), PODCAST_SPEAKER, backend='sami', allow_fallback=False, sami_retries=3)
            if generated is None or backend != 'sami' or (not row['raw'].is_file()):
                raise RuntimeError(f"{row['slot']}REDACTED_4177{row['beat']} {PODCAST_DISPLAY_NAME}REDACTED_4202")
            finish_node(row)
    if any((row is None for row in results)):
        raise RuntimeError('REDACTED_4203')
    return [row for row in results if row is not None]
