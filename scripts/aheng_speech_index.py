from __future__ import annotations
'REDACTED_5540'
import json
import math
import os
from pathlib import Path
import wave
import zlib
from typing import Any, Callable
try:
    from scripts.aheng_time import TIME_CONTRACT_VERSION, canonical_range, seconds_to_us, units_to_us, us_to_seconds
    from scripts.aheng_program_model import build_source_timeline_mapping, slice_source_timeline_mapping
except ImportError:
    from aheng_time import TIME_CONTRACT_VERSION, canonical_range, seconds_to_us, units_to_us, us_to_seconds
    from aheng_program_model import build_source_timeline_mapping, slice_source_timeline_mapping
SAMPLE_RATE = 16000
VAD_CONTRACT = {'schema_version': 2, 'engine': 'silero_vad', 'threshold': 0.5, 'min_speech_duration_ms': 80, 'min_silence_duration_ms': 300, 'merge_gap_ms': 600, 'guard_ms': 250, 'separator_ms': 300, 'sample_rate': SAMPLE_RATE}

def logical_artifact_path(path: Path) -> str:
    return os.path.abspath(os.fspath(path))

def speech_processing_decision(activity: dict[str, object], information_need: str, *, cached_transcript_available: bool) -> str:
    need = str(information_need).strip().casefold()
    status = str(activity.get('status', 'uncertain'))
    if status in {'no_audio', 'no_speech_activity', 'ambient_audio_possible'}:
        return 'skip'
    if cached_transcript_available:
        return 'reuse'
    if need in {'reuse_only', 'visual_only', 'auto'}:
        return 'pending_observation'
    if need in {'full_dialogue', 'fact_source'}:
        return 'transcribe' if status in {'speech_possible', 'uncertain'} else 'skip'
    raise ValueError(f'REDACTED_5541{information_need}')

def semantic_supplement_decision(activity: dict[str, object], information_need: str, *, cached_timing_available: bool, semantic_current: bool) -> tuple[str, bool]:
    decision = speech_processing_decision(activity, information_need, cached_transcript_available=cached_timing_available)
    need = str(information_need).strip().casefold()
    supplement = need in {'full_dialogue', 'fact_source'} and decision in {'reuse', 'transcribe'} and (not semantic_current)
    return (decision, supplement)

def _source_identity(video: Path, duration_seconds: float, source_audio_start_us: int, source_audio_end_us: int | None) -> dict[str, object]:
    state = video.stat()
    return {'path': str(video.resolve()), 'bytes': state.st_size, 'modified_ns': state.st_mtime_ns, 'duration_us': seconds_to_us(duration_seconds), 'source_audio_start_us': source_audio_start_us, 'source_audio_end_us': source_audio_end_us}

def _merge_ranges(ranges: list[tuple[int, int]], total_samples: int) -> list[tuple[int, int]]:
    guard = round(VAD_CONTRACT['guard_ms'] * SAMPLE_RATE / 1000)
    merge_gap = round(VAD_CONTRACT['merge_gap_ms'] * SAMPLE_RATE / 1000)
    guarded = sorted(((max(0, start - guard), min(total_samples, end + guard)) for start, end in ranges if end > start))
    merged: list[tuple[int, int]] = []
    for start, end in guarded:
        if merged and start <= merged[-1][1] + merge_gap:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged

def _write_pcm16(path: Path, audio: Any) -> None:
    import numpy as np
    clipped = np.clip(np.asarray(audio, dtype=np.float32), -1.0, 1.0)
    pcm = (clipped * 32767.0).astype('REDACTED_5461', copy=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + 'REDACTED_927')
    with wave.open(str(temporary), 'wb') as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(SAMPLE_RATE)
        output.writeframes(pcm.tobytes())
    temporary.replace(path)

def _write_manifest(path: Path, value: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + 'REDACTED_927')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)

def prepare_speech_input(video: Path, *, has_audio: bool, duration_seconds: float, cache_dir: Path, relative: str, source_audio_start_us: int=0, source_audio_end_us: int | None=None, decode_audio_fn: Callable[..., Any] | None=None, vad_fn: Callable[..., list[dict[str, int]]] | None=None, on_progress: Callable[[], None] | None=None) -> dict[str, object]:
    if source_audio_start_us < 0:
        if source_audio_start_us >= -100000:
            source_audio_start_us = 0
        else:
            raise ValueError('REDACTED_5542')
    if source_audio_end_us is not None and source_audio_end_us <= source_audio_start_us:
        raise ValueError('REDACTED_5543')
    identity = _source_identity(video, duration_seconds, source_audio_start_us, source_audio_end_us)

    def source_sample_us(sample: int) -> int:
        projected = source_audio_start_us + units_to_us(sample, SAMPLE_RATE)
        return min(projected, source_audio_end_us) if source_audio_end_us is not None else projected
    token = f"{zlib.crc32(relative.encode('utf-8')) & 4294967295:REDACTED_3585}"
    manifest_path = cache_dir / f'{token}.speech.json'
    audio_path = cache_dir / f'{token}.speech.wav'
    semantic_audio_path = cache_dir / f'{token}.semantic.wav'
    if manifest_path.is_file():
        try:
            cached = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError, json.JSONDecodeError):
            cached = None
        if isinstance(cached, dict) and cached.get('source_identity') == identity and (cached.get('schema_version') == 5) and (cached.get('vad_contract') == VAD_CONTRACT) and (cached.get('REDACTED_5544') is None or (audio_path.is_file() and cached.get('REDACTED_5544', {}).get('bytes') == audio_path.stat().st_size and (cached.get('REDACTED_5544', {}).get('modified_ns') == audio_path.stat().st_mtime_ns))) and (cached.get('REDACTED_5545') is None or (semantic_audio_path.is_file() and cached.get('REDACTED_5545', {}).get('bytes') == semantic_audio_path.stat().st_size and (cached.get('REDACTED_5545', {}).get('modified_ns') == semantic_audio_path.stat().st_mtime_ns))):
            return {**cached, 'cache_hit': True, 'decode_count': 0, 'vad_count': 0}
    base: dict[str, object] = {'schema_version': 5, 'time_contract_version': TIME_CONTRACT_VERSION, 'source_identity': identity, 'vad_contract': VAD_CONTRACT, 'REDACTED_5544': None, 'REDACTED_1966': [], 'time_map': [], 'REDACTED_5545': None, 'semantic_time_map': [], 'cache_hit': False, 'decode_count': 0, 'vad_count': 0}
    if not has_audio:
        audio_path.unlink(missing_ok=True)
        semantic_audio_path.unlink(missing_ok=True)
        result = {**base, 'method': 'stream_probe', 'status': 'no_audio'}
        _write_manifest(manifest_path, result)
        return result
    audio = None
    try:
        if decode_audio_fn is None:
            from faster_whisper.audio import decode_audio as decode_audio_fn
        audio = decode_audio_fn(str(video), sampling_rate=SAMPLE_RATE)
        base['decode_count'] = 1
        if on_progress is not None:
            on_progress()
        if audio is not None and len(audio):
            _write_pcm16(semantic_audio_path, audio)
            semantic_end_us = units_to_us(len(audio), SAMPLE_RATE)
            base['REDACTED_5545'] = {'path': logical_artifact_path(semantic_audio_path), 'bytes': semantic_audio_path.stat().st_size, 'modified_ns': semantic_audio_path.stat().st_mtime_ns, 'duration_us': semantic_end_us, 'duration_seconds': us_to_seconds(semantic_end_us)}
            base['semantic_time_map'] = [{'input_start_sample': 0, 'input_end_sample': len(audio), 'source_start_sample': 0, 'source_end_sample': len(audio), 'input_start_us': 0, 'input_end_us': semantic_end_us, 'source_start_us': source_audio_start_us, 'source_end_us': source_sample_us(len(audio)), 'input_start': 0.0, 'input_end': us_to_seconds(semantic_end_us), 'source_start': us_to_seconds(source_audio_start_us), 'source_end': us_to_seconds(source_sample_us(len(audio)))}]
        if vad_fn is None:
            from faster_whisper.vad import VadOptions, get_speech_timestamps

            def vad_fn(value, *, sampling_rate: int):
                return get_speech_timestamps(value, VadOptions(threshold=float(VAD_CONTRACT['threshold']), min_speech_duration_ms=int(VAD_CONTRACT['min_speech_duration_ms']), min_silence_duration_ms=int(VAD_CONTRACT['min_silence_duration_ms'])), sampling_rate=sampling_rate)
        raw_ranges = vad_fn(audio, sampling_rate=SAMPLE_RATE)
        base['vad_count'] = 1
        if on_progress is not None:
            on_progress()
    except Exception as exc:
        recognition_audio = None
        time_map: list[dict[str, object]] = []
        if audio is not None and len(audio):
            _write_pcm16(audio_path, audio)
            end_us = units_to_us(len(audio), SAMPLE_RATE)
            time_map = [{'input_start_sample': 0, 'input_end_sample': len(audio), 'source_start_sample': 0, 'source_end_sample': len(audio), 'input_start_us': 0, 'input_end_us': end_us, 'source_start_us': source_audio_start_us, 'source_end_us': source_sample_us(len(audio)), 'input_start': 0.0, 'input_end': us_to_seconds(end_us), 'source_start': us_to_seconds(source_audio_start_us), 'source_end': us_to_seconds(source_sample_us(len(audio)))}]
            recognition_audio = {'path': logical_artifact_path(audio_path), 'bytes': audio_path.stat().st_size, 'modified_ns': audio_path.stat().st_mtime_ns, 'duration_us': end_us, 'duration_seconds': us_to_seconds(end_us)}
        else:
            semantic_audio_path.unlink(missing_ok=True)
        result = {**base, 'method': 'silero_vad_shared_audio', 'status': 'uncertain', 'detail': str(exc)[-500:], 'REDACTED_5544': recognition_audio, 'REDACTED_1966': [{'source_start': time_map[0]['source_start'], 'source_end': time_map[0]['source_end']}] if time_map else [], 'time_map': time_map}
        _write_manifest(manifest_path, result)
        return result
    total_samples = len(audio)
    merged = _merge_ranges([(int(row.get('start', 0)), int(row.get('end', 0))) for row in raw_ranges], total_samples)
    if not merged:
        import numpy as np
        rms = float(np.sqrt(np.mean(np.square(audio)))) if total_samples else 0.0
        status = 'ambient_audio_possible' if rms >= 0.01 else 'no_speech_activity'
        audio_path.unlink(missing_ok=True)
        result = {**base, 'method': 'silero_vad_shared_audio', 'status': status, 'active_audio_ratio': 0.0, 'rms': round(rms, 8)}
    else:
        import numpy as np
        pieces = []
        time_map = []
        cursor = 0
        separator_samples = round(VAD_CONTRACT['separator_ms'] * SAMPLE_RATE / 1000)
        for range_index, (start, end) in enumerate(merged):
            if range_index:
                pieces.append(np.zeros(separator_samples, dtype=np.float32))
                cursor += separator_samples
            pieces.append(audio[start:end])
            length = end - start
            input_start_us = units_to_us(cursor, SAMPLE_RATE)
            input_end_us = units_to_us(cursor + length, SAMPLE_RATE)
            source_start_us = source_sample_us(start)
            source_end_us = source_sample_us(end)
            if source_end_us <= source_start_us:
                raise ValueError('REDACTED_5546')
            time_map.append({'input_start_sample': cursor, 'input_end_sample': cursor + length, 'source_start_sample': start, 'source_end_sample': end, 'input_start_us': input_start_us, 'input_end_us': input_end_us, 'source_start_us': source_start_us, 'source_end_us': source_end_us, 'input_start': us_to_seconds(input_start_us), 'input_end': us_to_seconds(input_end_us), 'source_start': us_to_seconds(source_start_us), 'source_end': us_to_seconds(source_end_us)})
            cursor += length
        joined = np.concatenate(pieces)
        _write_pcm16(audio_path, joined)
        active_samples = sum((end - start for start, end in merged))
        result = {**base, 'method': 'silero_vad_shared_audio', 'status': 'speech_possible', 'speech_confirmed': False, 'active_audio_ratio': round(active_samples / max(1, total_samples), 6), 'REDACTED_1966': [{'source_start': row['source_start'], 'source_end': row['source_end']} for row in time_map], 'time_map': time_map, 'REDACTED_5544': {'path': logical_artifact_path(audio_path), 'bytes': audio_path.stat().st_size, 'modified_ns': audio_path.stat().st_mtime_ns, 'duration_us': units_to_us(len(joined), SAMPLE_RATE), 'duration_seconds': us_to_seconds(units_to_us(len(joined), SAMPLE_RATE))}}
    persisted = {key: value for key, value in result.items() if key not in {'cache_hit', 'decode_count', 'vad_count'}}
    _write_manifest(manifest_path, persisted)
    return result

def semantic_recognition_preparation(preparation: dict[str, object]) -> dict[str, object]:
    semantic_audio = preparation.get('REDACTED_5545')
    semantic_time_map = preparation.get('semantic_time_map')
    if not isinstance(semantic_audio, dict) or not semantic_audio.get('path'):
        return preparation
    if not isinstance(semantic_time_map, list) or not semantic_time_map:
        raise ValueError('REDACTED_5547')
    return {**preparation, 'REDACTED_5544': semantic_audio, 'time_map': semantic_time_map, 'REDACTED_1966': [{'source_start': row['source_start'], 'source_end': row['source_end']} for row in semantic_time_map if isinstance(row, dict)], 'semantic_audio_input': 'full_source_semantic_audio'}

def map_recognition_time(preparation: dict[str, object], value: float, *, prefer_next: bool=False) -> float:
    return us_to_seconds(map_recognition_time_us(preparation, seconds_to_us(value), prefer_next=prefer_next))

def _row_boundary_us(row: dict[str, object], name: str) -> int:
    value = row.get(f'{name}_us')
    if isinstance(value, int) and (not isinstance(value, bool)):
        return value
    return seconds_to_us(row[name])

def map_recognition_time_us(preparation: dict[str, object], value_us: int, *, prefer_next: bool=False) -> int:
    rows = preparation.get('time_map', [])
    if not isinstance(rows, list) or not rows:
        return max(0, int(value_us))
    moment = max(0, int(value_us))
    for raw_row in rows:
        if not isinstance(raw_row, dict):
            continue
        input_start = _row_boundary_us(raw_row, 'input_start')
        input_end = _row_boundary_us(raw_row, 'input_end')
        if input_start <= moment < input_end or (not prefer_next and moment == input_end):
            source_start = _row_boundary_us(raw_row, 'source_start')
            source_end = _row_boundary_us(raw_row, 'source_end')
            if moment == input_end:
                return source_end
            parent = build_source_timeline_mapping({'timeline_start_us': input_start, 'timeline_end_us': input_end, 'source_start_us': source_start, 'source_end_us': source_end})
            return int(slice_source_timeline_mapping(parent, moment, moment + 1)['source_start_us'])
    raise ValueError('REDACTED_5548')

def map_recognition_range(preparation: dict[str, object], start_us: int, end_us: int) -> list[dict[str, int]]:
    canonical_range(start_us, end_us)
    rows = preparation.get('time_map', [])
    if not isinstance(rows, list) or not rows:
        return [{'source_start_us': start_us, 'source_end_us': end_us, 'input_start_us': start_us, 'input_end_us': end_us}]
    mapped: list[dict[str, int]] = []
    for raw in rows:
        if not isinstance(raw, dict):
            continue
        input_start = _row_boundary_us(raw, 'input_start')
        input_end = _row_boundary_us(raw, 'input_end')
        left, right = (max(start_us, input_start), min(end_us, input_end))
        if right <= left:
            continue
        source_start = _row_boundary_us(raw, 'source_start')
        source_end = _row_boundary_us(raw, 'source_end')
        parent = build_source_timeline_mapping({'timeline_start_us': input_start, 'timeline_end_us': input_end, 'source_start_us': source_start, 'source_end_us': source_end})
        child = slice_source_timeline_mapping(parent, left, right)
        mapped.append({'input_start_us': left, 'input_end_us': right, 'source_start_us': child['source_start_us'], 'source_end_us': child['source_end_us'], 'parent_source_start_us': source_start, 'parent_source_end_us': source_end})
    return mapped

def semantic_recognition_chunks(preparation: dict[str, object], chunk_seconds: float) -> list[dict[str, float]]:
    chunks: list[dict[str, float | int]] = []
    chunk_us = seconds_to_us(chunk_seconds)
    for row in preparation.get('time_map', []):
        if all((isinstance(row.get(key), int) for key in ('input_start_sample', 'input_end_sample', 'source_start_sample', 'source_end_sample'))):
            input_start_sample = int(row['input_start_sample'])
            input_end_sample = int(row['input_end_sample'])
            source_start_sample = int(row['source_start_sample'])
            chunk_samples = max(1, chunk_us * SAMPLE_RATE // 1000000)
            cursor_sample = input_start_sample
            while cursor_sample < input_end_sample:
                end_sample = min(input_end_sample, cursor_sample + chunk_samples)
                source_left = source_start_sample + cursor_sample - input_start_sample
                source_right = source_start_sample + end_sample - input_start_sample
                input_start_us = units_to_us(cursor_sample, SAMPLE_RATE)
                input_end_us = units_to_us(end_sample, SAMPLE_RATE)
                source_range = map_recognition_range(preparation, input_start_us, input_end_us)[0]
                source_start_us = source_range['source_start_us']
                source_end_us = source_range['source_end_us']
                chunks.append({'input_start_sample': cursor_sample, 'input_end_sample': end_sample, 'source_start_sample': source_left, 'source_end_sample': source_right, 'input_start_us': input_start_us, 'input_end_us': input_end_us, 'source_start_us': source_start_us, 'source_end_us': source_end_us, 'input_start': us_to_seconds(input_start_us), 'input_end': us_to_seconds(input_end_us), 'source_start': us_to_seconds(source_start_us), 'source_end': us_to_seconds(source_end_us)})
                cursor_sample = end_sample
            continue
        input_start_us = _row_boundary_us(row, 'input_start')
        input_end_us = _row_boundary_us(row, 'input_end')
        source_start_us = _row_boundary_us(row, 'source_start')
        source_end_us = _row_boundary_us(row, 'source_end')
        cursor_us = input_start_us
        while cursor_us < input_end_us:
            end_us = min(input_end_us, cursor_us + chunk_us)
            mapped_start_us = source_start_us + (cursor_us - input_start_us)
            mapped_end_us = min(source_end_us, source_start_us + (end_us - input_start_us))
            canonical_range(cursor_us, end_us)
            chunks.append({'input_start_us': cursor_us, 'input_end_us': end_us, 'source_start_us': mapped_start_us, 'source_end_us': mapped_end_us, 'input_start': us_to_seconds(cursor_us), 'input_end': us_to_seconds(end_us), 'source_start': us_to_seconds(mapped_start_us), 'source_end': us_to_seconds(mapped_end_us)})
            cursor_us = end_us
    if len(chunks) > 1 and int(chunks[-1]['input_end_us']) - int(chunks[-1]['input_start_us']) < 1000000:
        previous = chunks[-2]
        final = chunks[-1]
        if previous['input_end_us'] == final['input_start_us']:
            previous['input_end_us'] = final['input_end_us']
            previous['source_end_us'] = final['source_end_us']
            if 'input_end_sample' in final:
                previous['input_end_sample'] = final['input_end_sample']
                previous['source_end_sample'] = final['source_end_sample']
            previous['input_end'] = final['input_end']
            previous['source_end'] = final['source_end']
            chunks.pop()
    return chunks
