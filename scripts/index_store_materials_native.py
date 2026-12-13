from __future__ import annotations
import argparse
import copy
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import nullcontext
from datetime import datetime, timezone
import importlib.metadata
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Callable
import wave
import zlib
import av
from faster_whisper import WhisperModel
try:
    from .aheng_runtime import HEAVY_ASR_THREADS, adaptive_worker_count, heavy_asr_lease, process_failure_detail, native_machine_step as _index_machine_step
    from .aheng_speech_index import logical_artifact_path, map_recognition_time, map_recognition_time_us, map_recognition_range, prepare_speech_input, semantic_supplement_decision, semantic_recognition_chunks, semantic_recognition_preparation, speech_processing_decision
    from .aheng_time import canonical_range, guarded_range, seconds_to_us, time_base_units_to_us, us_to_seconds
    from .aheng_smart_edit import get_local_timing_model, local_timing_model_lease, plan_speech_edit
    from .aheng_media_inputs import batch_cached_media_frames
    from .aheng_prestory_roughcut import prepare_prestory_roughcuts
    from .aheng_material_inputs import index_request_identity, indexed_audio_range_us, source_video_paths, selected_source_video_paths, transcription_cache_identity
    from .visual_diversity import visible_shot_duration_contract
    from .aheng_visual_classifier import classify_indexed_materials, source_shot_ranges
except ImportError:
    from aheng_runtime import HEAVY_ASR_THREADS, adaptive_worker_count, heavy_asr_lease, process_failure_detail, native_machine_step as _index_machine_step
    from aheng_speech_index import logical_artifact_path, map_recognition_time, map_recognition_time_us, map_recognition_range, prepare_speech_input, semantic_supplement_decision, semantic_recognition_chunks, semantic_recognition_preparation, speech_processing_decision
    from aheng_time import canonical_range, guarded_range, seconds_to_us, time_base_units_to_us, us_to_seconds
    from aheng_smart_edit import get_local_timing_model, local_timing_model_lease, plan_speech_edit
    from aheng_media_inputs import batch_cached_media_frames
    from aheng_prestory_roughcut import prepare_prestory_roughcuts
    from aheng_material_inputs import index_request_identity, indexed_audio_range_us, source_video_paths, selected_source_video_paths, transcription_cache_identity
    from visual_diversity import visible_shot_duration_contract
    from aheng_visual_classifier import classify_indexed_materials, source_shot_ranges
INDEX_SCHEMA_VERSION = 5
ASR_INTEGRITY_SCHEMA_VERSION = 2
ASR_RECEIPT_SCHEMA_VERSION = 1
ASR_POLICY_VERSION = 4
SEMANTIC_ASR_SCHEMA_VERSION = 1
SEMANTIC_ASR_POLICY_VERSION = 2
FUN_ASR_MODEL_ID = 'REDACTED_9158'
FUN_ASR_MODEL_REVISION = 'REDACTED_9159'
DEFAULT_FUN_ASR_PYTHON = Path('REDACTED_9182')
DEFAULT_FUN_ASR_MODEL_DIR = Path('REDACTED_9183')
SEMANTIC_ASR_PROMPT = 'REDACTED_9184'
SEMANTIC_CHUNK_SECONDS = 15.0
TIMING_RETRY_CHUNK_SECONDS = 15.0
TIMING_FINE_RETRY_CHUNK_SECONDS = 5.0
DIALECT_LEXICON_PATH = Path(__file__).resolve().parents[1] / 'config' / 'aheng_dialect_lexicon.json'
MINIMUM_PRODUCTION_MODEL = 'medium'
LOW_CAPACITY_MODEL_NAMES = {'tiny', 'tiny.en', 'base', 'base.en', 'small', 'small.en'}
MODEL_QUALITY_RANKS = {'tiny': 1, 'tiny.en': 1, 'base': 2, 'base.en': 2, 'small': 3, 'small.en': 3, 'medium': 4, 'medium.en': 4, 'REDACTED_9185': 5, 'REDACTED_9186': 6, 'REDACTED_9187': 7}
GENERIC_SOURCE_FOLDER_NAMES = {'source', 'sources', 'video', 'videos', 'raw', 'REDACTED_7526', 'REDACTED_5486', 'REDACTED_5004', 'REDACTED_9188'}

def production_model_name(requested: str) -> str:
    value = str(requested).strip()
    return MINIMUM_PRODUCTION_MODEL if value.casefold() in LOW_CAPACITY_MODEL_NAMES else value

def model_meets_requirement(applied: str, required: str) -> bool:
    applied_name = str(applied).strip().casefold()
    required_name = str(required).strip().casefold()
    if applied_name in MODEL_QUALITY_RANKS and required_name in MODEL_QUALITY_RANKS:
        return MODEL_QUALITY_RANKS[applied_name] >= MODEL_QUALITY_RANKS[required_name]
    return applied_name == required_name

def dialect_lexicon_terms(path: Path=DIALECT_LEXICON_PATH) -> list[str]:
    try:
        value = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f'REDACTED_9189{path}: {exc}') from exc
    if not isinstance(value, dict) or value.get('schema') != 'aheng_dialect_lexicon_v1':
        raise RuntimeError(f'REDACTED_9190{path}')
    terms = value.get('global_terms')
    if not isinstance(terms, list) or any((not isinstance(item, str) or not item.strip() for item in terms)):
        raise RuntimeError(f'REDACTED_9191{path}')
    unique: list[str] = []
    for term in terms:
        normalized = term.strip()
        if normalized not in unique:
            unique.append(normalized)
    return unique

def automatic_initial_prompt(root: Path, explicit_prompt: str | None=None) -> tuple[str, str]:
    if explicit_prompt and explicit_prompt.strip():
        return (explicit_prompt.strip(), 'explicit_override')
    return ('REDACTED_9192', 'task_context')

def automatic_semantic_keywords(root: Path, explicit_keywords: list[str] | None=None) -> list[str]:
    package_name = root.name.strip()
    if package_name.casefold() in GENERIC_SOURCE_FOLDER_NAMES:
        package_name = root.parent.name.strip()
    try:
        from scripts.aheng_speech_events import learned_dialect_terms
    except ImportError:
        from aheng_speech_events import learned_dialect_terms
    values = ['REDACTED_5256', 'REDACTED_5258', 'REDACTED_9193', 'REDACTED_4226', package_name, *dialect_lexicon_terms(), *learned_dialect_terms(package_root=root), *(explicit_keywords or [])]
    unique: list[str] = []
    for value in values:
        for keyword in re.split('REDACTED_9194', str(value)):
            normalized = keyword.strip()
            if normalized and normalized not in unique:
                unique.append(normalized)
    return unique

def semantic_transcription_is_current(review: object, *, keywords: list[str]) -> bool:
    if not isinstance(review, dict):
        return False
    _ = keywords
    chunks = review.get('chunks')
    audio_input = str(review.get('audio_input', ''))
    mapped_input = audio_input in {'REDACTED_9195', 'full_source_semantic_audio'}

    def complete_source_range(chunk: object) -> bool:
        if not isinstance(chunk, dict) or not isinstance(chunk.get('text'), str):
            return False
        start_us, end_us = (chunk.get('source_start_us'), chunk.get('source_end_us'))
        if type(start_us) is int and type(end_us) is int:
            return 0 <= start_us < end_us
        try:
            return float(chunk.get('source_end', 0.0)) > float(chunk.get('source_start', -1.0))
        except (TypeError, ValueError):
            return False
    return bool(review.get('schema_version') == SEMANTIC_ASR_SCHEMA_VERSION and review.get('status') == 'accepted' and (review.get('model') == FUN_ASR_MODEL_ID) and (audio_input in {'source_audio_track', 'REDACTED_9195', 'full_source_semantic_audio'}) and (not mapped_input or isinstance(review.get('REDACTED_9196'), list)) and (review.get('audio_stage') == 'original_speed_before_timeline_playback_rate') and (review.get('timing_authority') is False) and isinstance(chunks, list) and bool(chunks) and all((complete_source_range(chunk) for chunk in chunks)))

def cached_semantic_review(out_dir: Path, relative: str, *, keywords: list[str], source: Path) -> dict[str, object] | None:
    identity = f"{zlib.crc32(relative.encode('utf-8')):REDACTED_3585}"
    path = out_dir / 'REDACTED_9197' / f'{identity}REDACTED_454'
    if not path.is_file():
        return None
    try:
        review = json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(review, dict):
            return None
        source_stat = source.stat()
        source_identity = {'path': str(source.resolve()), 'bytes': source_stat.st_size, 'modified_ns': source_stat.st_mtime_ns}
        saved_identity = review.get('source_identity')
        if isinstance(saved_identity, dict):
            if any((saved_identity.get(key) != value for key, value in source_identity.items())):
                return None
        else:
            prepared_path = out_dir / 'REDACTED_9198' / f'{identity}.speech.json'
            prepared = json.loads(prepared_path.read_text(encoding='utf-8-sig'))
            if any((prepared.get('source_identity', {}).get(key) != value for key, value in source_identity.items())):
                return None
            audio = prepared.get('REDACTED_5544') or {}
            audio_stat = Path(str(audio.get('path', ''))).stat()
            if audio.get('bytes') != audio_stat.st_size or audio.get('modified_ns') != audio_stat.st_mtime_ns or path.stat().st_mtime_ns < prepared_path.stat().st_mtime_ns or (review.get('REDACTED_9196') != prepared.get('time_map')):
                return None
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return review if semantic_transcription_is_current(review, keywords=keywords) else None

def _slice_recognition_pcm(recognition_audio: Path, speech_range: dict[str, object], output: Path) -> None:
    with wave.open(str(recognition_audio), 'rb') as source:
        rate = source.getframerate()
        if source.getnchannels() != 1 or source.getsampwidth() != 2:
            raise RuntimeError('REDACTED_9199')
        start = speech_range.get('input_start_sample')
        end = speech_range.get('input_end_sample')
        if not isinstance(start, int) or not isinstance(end, int):
            try:
                from scripts.aheng_program_model import _round_nonnegative_ratio
            except ImportError:
                from aheng_program_model import _round_nonnegative_ratio
            start = _round_nonnegative_ratio(int(speech_range['input_start_us']) * rate, 1000000)
            end = _round_nonnegative_ratio(int(speech_range['input_end_us']) * rate, 1000000)
            speech_range['input_start_sample'] = start
            speech_range['input_end_sample'] = end
            speech_range['timing_precision'] = 'quantized_legacy_pcm_boundary'
        if start < 0 or end <= start or end > source.getnframes():
            raise RuntimeError('REDACTED_9200')
        source.setpos(start)
        payload = source.readframes(end - start)
        with wave.open(str(output), 'wb') as target:
            target.setnchannels(1)
            target.setsampwidth(2)
            target.setframerate(rate)
            target.writeframes(payload)

def _cached_semantic_chunk(path: Path, input_identity: dict, *, keywords: list[str], model_dir: Path) -> dict | None:
    try:
        saved = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(saved, dict):
        return None
    expected = {'schema_version': 1, 'input_identity': input_identity, 'model': FUN_ASR_MODEL_ID, 'revision': FUN_ASR_MODEL_REVISION, 'model_dir': str(model_dir.resolve()), 'keywords': keywords, 'prompt': SEMANTIC_ASR_PROMPT, 'robust_decode': False}
    result = saved.get('result')
    if any((saved.get(key) != value for key, value in expected.items())) or not isinstance(result, dict) or result.get('reached_eos') is not True or (not isinstance(result.get('text'), str)) or (not result['text'].strip()):
        return None
    return saved

def _semantic_recognition_identity(audio: Path, preparation: dict) -> dict:
    registered = preparation.get('REDACTED_5544') or {}
    state = audio.stat()
    identity = {'path': logical_artifact_path(audio), 'bytes': state.st_size, 'modified_ns': state.st_mtime_ns}
    if any((registered.get(key) != value for key, value in identity.items())):
        raise ValueError(f'REDACTED_9201{audio}')
    source_identity = preparation.get('source_identity') or {}
    source = Path(str(source_identity.get('path', '')))
    source_state = source.stat()
    current_source = {'path': str(source.resolve()), 'bytes': source_state.st_size, 'modified_ns': source_state.st_mtime_ns}
    if any((source_identity.get(key) != value for key, value in current_source.items())):
        raise ValueError(f'REDACTED_9202{source}')
    return identity

def run_fun_asr_semantic_review_batch(requests: list[tuple[Path, float, str, dict[str, object]]], *, out_dir: Path, keywords: list[str], python_executable: Path=DEFAULT_FUN_ASR_PYTHON, model_dir: Path=DEFAULT_FUN_ASR_MODEL_DIR, batch_id: str='single', timeout_seconds: float=1800.0) -> dict[str, dict[str, object]]:
    if not requests:
        return {}
    label = f'REDACTED_9203{batch_id}'
    with heavy_asr_lease(label, timeout_seconds=timeout_seconds, wait_for_resource=False) as lease:
        return _run_fun_asr_semantic_review_batch(requests, out_dir=out_dir, keywords=keywords, python_executable=python_executable, model_dir=model_dir, batch_id=batch_id, timeout_seconds=timeout_seconds, lease=lease)

def _run_fun_asr_semantic_review_batch(requests: list[tuple[Path, float, str, dict[str, object]]], *, out_dir: Path, keywords: list[str], python_executable: Path, model_dir: Path, batch_id: str, timeout_seconds: float, lease) -> dict[str, dict[str, object]]:
    if not requests:
        return {}
    review_dir = out_dir / 'REDACTED_9197'
    audio_dir = review_dir / 'audio'
    audio_dir.mkdir(parents=True, exist_ok=True)
    chunk_paths: list[Path] = []
    source_chunks: list[tuple[str, str, list[dict], dict]] = []
    pending: list[dict] = []
    reviews: dict[str, dict[str, object]] = {}
    safe_batch_id = re.sub('REDACTED_9204', '_', batch_id)
    batch_token = f'{safe_batch_id}.{os.getpid()}.{time.time_ns()}'
    try:
        for recognition_audio, _duration_seconds, relative, preparation in requests:
            identity = f"{zlib.crc32(relative.encode('utf-8')):REDACTED_3585}"
            entries: list[dict] = []
            source_paths: list[Path] = []
            source_pending: list[dict] = []
            try:
                recognition_identity = _semantic_recognition_identity(recognition_audio, preparation)
                for index, speech_range in enumerate(semantic_recognition_chunks(preparation, SEMANTIC_CHUNK_SECONDS)):
                    input_identity = {'schema_version': 1, 'policy_version': SEMANTIC_ASR_POLICY_VERSION, 'source_identity': preparation['source_identity'], 'REDACTED_5544': recognition_identity, 'range': {key: int(speech_range[key]) for key in ('input_start_us', 'input_end_us', 'source_start_us', 'source_end_us')}}
                    cache_path = review_dir / 'chunks' / f"{identity}_{speech_range['input_start_us']}_{speech_range['input_end_us']}REDACTED_454"
                    cached = _cached_semantic_chunk(cache_path, input_identity, keywords=keywords, model_dir=model_dir)
                    entry = {'range': speech_range, 'input_identity': input_identity, 'cache_path': cache_path, 'cached': cached}
                    entries.append(entry)
                    if cached is not None:
                        continue
                    chunk_path = audio_dir / f'{batch_token}_{identity}_{index + 1:04d}REDACTED_558'
                    source_paths.append(chunk_path)
                    _slice_recognition_pcm(recognition_audio, speech_range, chunk_path)
                    state = chunk_path.stat()
                    source_pending.append({'audio_identity': {'path': logical_artifact_path(chunk_path), 'bytes': state.st_size, 'modified_ns': state.st_mtime_ns}, 'input_identity': input_identity, 'result_path': logical_artifact_path(cache_path)})
            except (subprocess.SubprocessError, OSError, ValueError, RuntimeError) as exc:
                for source_path in source_paths:
                    source_path.unlink(missing_ok=True)
                reviews[relative] = {'schema_version': SEMANTIC_ASR_SCHEMA_VERSION, 'policy_version': SEMANTIC_ASR_POLICY_VERSION, 'status': 'failed_preserved', 'role': 'restaurant_semantic_second_pass', 'timing_authority': False, 'audio_stage': 'original_speed_before_timeline_playback_rate', 'error': f'REDACTED_9205{exc}'}
                continue
            chunk_paths.extend(source_paths)
            pending.extend(source_pending)
            source_chunks.append((relative, identity, entries, preparation))
        if not source_chunks:
            return reviews
        raw_path = review_dir / f'REDACTED_9206{batch_token}.raw.json'
        request_path = review_dir / f'REDACTED_9206{batch_token}.request.json'
        batch_runtime = {}
        batch_error = ''
        previous_runtime_stamp = raw_path.stat().st_mtime_ns if raw_path.is_file() else None
        if pending:
            try:
                if not python_executable.is_file():
                    raise RuntimeError(f'REDACTED_9207{python_executable}')
                if not model_dir.is_dir():
                    raise RuntimeError(f'REDACTED_9208{model_dir}')
                save(request_path, {'schema_version': 1, 'items': pending})
                command = [str(python_executable), str(Path(__file__).with_name('fun_asr_nano_probe.py')), 'REDACTED_9161', str(request_path), 'REDACTED_9165', str(model_dir), 'REDACTED_9167', SEMANTIC_ASR_PROMPT, 'REDACTED_9166', *keywords, 'REDACTED_820', str(raw_path), 'REDACTED_9162', str(timeout_seconds), 'REDACTED_9163', 'immediate']
                label = f'REDACTED_9209{batch_id}REDACTED_193{len(requests)}REDACTED_9210{len(pending)}REDACTED_9211'
                print(f'REDACTED_3417{label}REDACTED_3194', flush=True)
                completed = subprocess.run(command, check=False, capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, **lease.child_environment()}, timeout=None)
                if completed.returncode:
                    batch_error = f'REDACTED_9212{completed.returncode}: ' + process_failure_detail(completed.stdout, completed.stderr)
            except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
                batch_error = str(exc)
            finally:
                if raw_path.is_file() and raw_path.stat().st_mtime_ns != previous_runtime_stamp:
                    batch_runtime = json.loads(raw_path.read_text(encoding='utf-8')).get('runtime', {})
        for relative, identity, entries, preparation in source_chunks:
            completed_chunks = []
            missing_ranges = []
            for entry in entries:
                saved = entry['cached'] or _cached_semantic_chunk(entry['cache_path'], entry['input_identity'], keywords=keywords, model_dir=model_dir)
                if saved is None:
                    missing_ranges.append(entry['input_identity']['range'])
                else:
                    completed_chunks.append((entry['range'], saved))
            chunks = [{'source_start_us': int(speech_range['source_start_us']), 'source_end_us': int(speech_range['source_end_us']), 'REDACTED_9213': int(speech_range['input_start_us']), 'REDACTED_9214': int(speech_range['input_end_us']), 'source_start': us_to_seconds(int(speech_range['source_start_us'])), 'source_end': us_to_seconds(int(speech_range['source_end_us'])), 'REDACTED_9215': us_to_seconds(int(speech_range['input_start_us'])), 'REDACTED_9216': us_to_seconds(int(speech_range['input_end_us'])), 'text': saved['result']['text'].strip(), 'reached_eos': True} for speech_range, saved in completed_chunks]
            complete = bool(entries) and (not missing_ranges)
            review: dict[str, object] = {'schema_version': SEMANTIC_ASR_SCHEMA_VERSION, 'policy_version': SEMANTIC_ASR_POLICY_VERSION, 'status': 'accepted' if complete else 'failed_preserved', 'role': 'restaurant_semantic_second_pass', 'model': FUN_ASR_MODEL_ID, 'revision': FUN_ASR_MODEL_REVISION, 'keywords': keywords, 'prompt': SEMANTIC_ASR_PROMPT, 'audio_input': str(preparation.get('semantic_audio_input') or 'REDACTED_9195'), 'source_identity': preparation.get('source_identity'), 'REDACTED_9196': preparation.get('time_map', []), 'audio_stage': 'original_speed_before_timeline_playback_rate', 'timing_authority': False, 'may_create_word_internal_cuts': False, 'semantic_accuracy': 'provisional_requires_listening_review', 'text_use': 'caption_semantic_review_only', 'transcript': ' '.join((chunk['text'] for chunk in chunks if chunk['text'])), 'chunks': chunks, 'expected_chunk_count': len(entries), 'missing_chunk_ranges': missing_ranges, 'runtime': {**(completed_chunks[0][1].get('runtime', {}) if completed_chunks else {}), 'source_batch_size': len(requests), 'source_chunk_cache_hits': sum((entry['cached'] is not None for entry in entries)), 'source_chunk_requests': sum((entry['cached'] is None for entry in entries)), 'resource_queue_seconds': batch_runtime.get('resource_queue_seconds', 0.0), 'model_compute_seconds': batch_runtime.get('model_compute_seconds', 0.0), 'machine_heavy_asr_budget': batch_runtime.get('machine_heavy_asr_budget')}}
            if not complete:
                review['error'] = f'{relative}: {len(chunks)}/{len(entries)}REDACTED_9217' + (batch_error or 'REDACTED_9218')
            save(review_dir / f'{identity}REDACTED_454', review)
            reviews[relative] = review
        return reviews
    finally:
        for chunk_path in chunk_paths:
            chunk_path.unlink(missing_ok=True)

def completed_semantic_batches(requests: list[tuple[Path, float, str, dict[str, object]]], *, batch_size: int, max_parallel_batches: int, out_dir: Path, keywords: list[str], python_executable: Path, model_dir: Path, timeout_seconds: float, batch_prefix: str):
    batches = [requests[start:start + batch_size] for start in range(0, len(requests), batch_size)]
    worker_count = adaptive_worker_count('semantic_asr', len(batches), max_parallel_batches)
    if not batches:
        return
    print(f'REDACTED_9219{len(requests)}REDACTED_9220{len(batches)}REDACTED_9221{worker_count}', flush=True)
    with ThreadPoolExecutor(max_workers=worker_count, thread_name_prefix='REDACTED_9222') as executor:
        for wave_start in range(0, len(batches), worker_count):
            futures = {}
            for batch_index in range(wave_start + 1, min(wave_start + worker_count, len(batches)) + 1):
                batch = batches[batch_index - 1]
                batch_id = f'{batch_prefix}-{batch_index:04d}'
                future = executor.submit(run_fun_asr_semantic_review_batch, batch, out_dir=out_dir, keywords=keywords, python_executable=python_executable, model_dir=model_dir, batch_id=batch_id, timeout_seconds=timeout_seconds)
                futures[future] = (batch_index, batch)
            for future in as_completed(futures):
                batch_index, batch = futures[future]
                try:
                    reviews = future.result()
                except Exception as exc:
                    reviews = {relative: {'schema_version': SEMANTIC_ASR_SCHEMA_VERSION, 'policy_version': SEMANTIC_ASR_POLICY_VERSION, 'status': 'failed_preserved', 'role': 'restaurant_semantic_second_pass', 'timing_authority': False, 'audio_stage': 'original_speed_before_timeline_playback_rate', 'error': str(exc)} for _video, _duration, relative, _preparation in batch}
                yield (batch_index, len(batches), batch, reviews, worker_count)

def _visible_text_length(text: str) -> int:
    return len(re.sub('REDACTED_9223', '', text))

def assess_asr_integrity(rows: list[dict[str, object]], duration_seconds: float) -> dict[str, object]:
    issues: list[str] = []
    text = ''.join((str(row.get('text', '')) for row in rows))
    replacement_character_count = text.count('REDACTED_5828')
    if replacement_character_count:
        issues.append('unicode_replacement_characters')
    repeated_sequence = re.search('REDACTED_9224', text)
    if repeated_sequence:
        issues.append('repeated_decoder_loop')
    encoded = text.encode('utf-8')
    compressed_ratio = round(len(zlib.compress(encoded)) / len(encoded), 4) if encoded else 1.0
    if len(encoded) >= 180 and compressed_ratio < 0.34:
        issues.append('abnormally_compressible_transcript')
    invalid_timestamps = 0
    invalid_word_timestamps = 0
    abnormally_long_word_durations = 0
    zero_length_word_timestamps = 0
    segment_text_word_mismatches = 0
    impossible_character_rates = 0
    for row in rows:
        try:
            start = float(row.get('start', 0.0))
            end = float(row.get('end', 0.0))
        except (TypeError, ValueError):
            invalid_timestamps += 1
            continue
        if start < 0 or end <= start or end > duration_seconds + 0.75:
            invalid_timestamps += 1
            continue
        visible_length = _visible_text_length(str(row.get('text', '')))
        words = row.get('words', []) or []
        word_count = len(words)
        previous_word_end = start
        for word in words:
            try:
                word_start = float(word.get('start', 0.0))
                word_end = float(word.get('end', 0.0))
            except (TypeError, ValueError, AttributeError):
                invalid_word_timestamps += 1
                continue
            if word_start < start - 0.1 or word_end > end + 0.1 or word_end < word_start or (word_start + 0.1 < previous_word_end):
                invalid_word_timestamps += 1
            word_duration = word_end - word_start
            if word_duration > 4.0:
                abnormally_long_word_durations += 1
            if word_duration <= 0.001 and _visible_text_length(str(word.get('word', ''))):
                zero_length_word_timestamps += 1
            previous_word_end = max(previous_word_end, word_end)
        segment_duration = end - start
        if visible_length >= 24 and visible_length / segment_duration > 18:
            impossible_character_rates += 1
        if visible_length >= 24 and word_count and (visible_length > word_count * 2.5):
            segment_text_word_mismatches += 1
    if invalid_timestamps:
        issues.append('invalid_segment_timestamps')
    if invalid_word_timestamps:
        issues.append('invalid_word_timestamps')
    if abnormally_long_word_durations:
        issues.append('abnormally_long_word_duration')
    if zero_length_word_timestamps >= 3 and (invalid_word_timestamps or abnormally_long_word_durations):
        issues.append('repeated_zero_length_word_timestamps')
    if impossible_character_rates:
        issues.append('impossible_segment_character_rate')
    if segment_text_word_mismatches:
        issues.append('segment_text_word_timestamp_mismatch')
    return {'schema_version': ASR_INTEGRITY_SCHEMA_VERSION, 'passed': not issues, 'issues': issues, 'replacement_character_count': replacement_character_count, 'compressed_ratio': compressed_ratio, 'segment_count': len(rows), 'invalid_timestamp_count': invalid_timestamps, 'invalid_word_timestamp_count': invalid_word_timestamps, 'abnormally_long_word_duration_count': abnormally_long_word_durations, 'zero_length_word_timestamp_count': zero_length_word_timestamps, 'impossible_character_rate_count': impossible_character_rates, 'text_word_mismatch_count': segment_text_word_mismatches}

def add_prompt_echo_integrity_issue(integrity: dict[str, object], rows: list[dict[str, object]], prompt: str) -> dict[str, object]:
    prompt_text = re.sub('REDACTED_111', '', prompt)
    prompt_text = re.sub('REDACTED_9225', '', prompt_text)
    transcript_text = ''.join((str(row.get('text', '')) for row in rows))
    transcript_text = re.sub('REDACTED_111', '', transcript_text)
    transcript_text = re.sub('REDACTED_9225', '', transcript_text)
    if len(prompt_text) >= 4 and transcript_text:
        remainder = transcript_text.replace(prompt_text, '')
        prompt_echo_count = transcript_text.count(prompt_text)
        if prompt_echo_count >= 2 or (prompt_echo_count == 1 and len(remainder) <= max(2, len(transcript_text) // 5)):
            issues = list(integrity.get('issues', []) or [])
            if 'prompt_echo_collapse' not in issues:
                issues.append('prompt_echo_collapse')
            integrity = {**integrity, 'passed': False, 'issues': issues}
    return integrity

def _runtime_version(package: str) -> str:
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return 'unknown'

def _transcribe_attempt(model: WhisperModel, recognition_audio: Path, *, model_name: str, prompt: str, prompt_source: str, hotwords: str, duration_seconds: float, preparation: dict[str, object], on_progress: Callable[[], None] | None=None) -> tuple[list[dict[str, object]], dict[str, object]]:
    segments, info = model.transcribe(str(recognition_audio), language='zh', vad_filter=False, beam_size=5, condition_on_previous_text=False, initial_prompt=prompt, hotwords=hotwords, word_timestamps=True)
    if on_progress is not None:
        on_progress()
    rows: list[dict[str, object]] = []
    last_segment_end = 0.0
    for segment in segments:
        if segment.end > last_segment_end:
            last_segment_end = segment.end
            if on_progress is not None:
                on_progress()
        value = segment.text.strip()
        if value:
            segment_start_us = seconds_to_us(segment.start)
            segment_end_us = seconds_to_us(segment.end)
            if segment_end_us <= segment_start_us:
                continue
            source_ranges = map_recognition_range(preparation, segment_start_us, segment_end_us)
            if not source_ranges:
                continue
            start_us = source_ranges[0]['source_start_us']
            end_us = source_ranges[-1]['source_end_us']
            words = []
            for word in segment.words or []:
                if word.start is None or word.end is None:
                    continue
                word_start_us = seconds_to_us(word.start)
                word_end_us = seconds_to_us(word.end)
                if word_end_us <= word_start_us:
                    continue
                word_ranges = map_recognition_range(preparation, word_start_us, word_end_us)
                if not word_ranges:
                    continue
                words.append({'start_us': word_ranges[0]['source_start_us'], 'end_us': word_ranges[-1]['source_end_us'], 'source_ranges': word_ranges, 'start': us_to_seconds(word_ranges[0]['source_start_us']), 'end': us_to_seconds(word_ranges[-1]['source_end_us']), 'word': word.word, 'probability': round(word.probability, 4)})
            rows.append({'start_us': start_us, 'end_us': end_us, 'source_ranges': source_ranges, 'start': us_to_seconds(start_us), 'end': us_to_seconds(end_us), 'text': value, 'words': words})
    integrity = add_prompt_echo_integrity_issue(assess_asr_integrity(rows, duration_seconds), rows, prompt)
    return (rows, {'model': model_name, 'device': 'cpu', 'compute_type': 'int8', 'language': str(info.language), 'language_probability': round(float(info.language_probability), 4), 'vad_filter': False, 'condition_on_previous_text': False, 'beam_size': 5, 'initial_prompt': prompt, 'initial_prompt_source': prompt_source, 'hotwords': hotwords, 'hotwords_source': 'verified_store_dish_dialect_terms', 'REDACTED_9196': preparation.get('time_map', []), 'integrity': integrity})

def _chunked_timing_retry(model: WhisperModel, recognition_audio: Path, *, model_name: str, prompt: str, prompt_source: str, hotwords: str, duration_seconds: float, preparation: dict[str, object], on_progress: Callable[[], None] | None=None) -> tuple[list[dict[str, object]], dict[str, object]] | None:
    chunks = semantic_recognition_chunks(preparation, TIMING_RETRY_CHUNK_SECONDS)
    if len(chunks) <= 1:
        return None
    merged_rows: list[dict[str, object]] = []
    chunk_attempts: list[dict[str, object]] = []
    with tempfile.TemporaryDirectory(prefix='REDACTED_9226') as directory:
        chunk_dir = Path(directory)
        for index, speech_range in enumerate(chunks):
            chunk_path = chunk_dir / f'REDACTED_9227{index + 1:04d}REDACTED_558'
            _slice_recognition_pcm(recognition_audio, speech_range, chunk_path)
            chunk_input_duration_us = int(speech_range['input_end_us']) - int(speech_range['input_start_us'])
            local_preparation = {'time_map': [{'input_start_us': 0, 'input_end_us': chunk_input_duration_us, 'source_start_us': int(speech_range['source_start_us']), 'source_end_us': int(speech_range['source_end_us'])}]}
            chunk_rows, chunk_attempt = _transcribe_attempt(model, chunk_path, model_name=model_name, prompt=prompt, prompt_source=prompt_source, hotwords=hotwords, duration_seconds=duration_seconds, preparation=local_preparation, on_progress=on_progress)
            chunk_issues = set(chunk_attempt['integrity'].get('issues', []))
            if chunk_issues == {'abnormally_long_word_duration'}:
                fine_rows: list[dict[str, object]] = []
                fine_attempts: list[dict[str, object]] = []
                fine_chunks = semantic_recognition_chunks(local_preparation, TIMING_FINE_RETRY_CHUNK_SECONDS)
                if len(fine_chunks) > 1:
                    for fine_index, fine_range in enumerate(fine_chunks):
                        fine_path = chunk_dir / f'REDACTED_9227{index + 1:04d}REDACTED_9228{fine_index + 1:04d}REDACTED_558'
                        _slice_recognition_pcm(chunk_path, fine_range, fine_path)
                        fine_duration_us = int(fine_range['input_end_us']) - int(fine_range['input_start_us'])
                        fine_preparation = {'time_map': [{'input_start_us': 0, 'input_end_us': fine_duration_us, 'source_start_us': int(fine_range['source_start_us']), 'source_end_us': int(fine_range['source_end_us'])}]}
                        rows_part, attempt_part = _transcribe_attempt(model, fine_path, model_name=model_name, prompt=prompt, prompt_source=prompt_source, hotwords=hotwords, duration_seconds=duration_seconds, preparation=fine_preparation, on_progress=on_progress)
                        attempt_part['fine_chunk_index'] = fine_index + 1
                        attempt_part['fine_chunk_count'] = len(fine_chunks)
                        attempt_part['source_range'] = {'start_us': int(fine_range['source_start_us']), 'end_us': int(fine_range['source_end_us'])}
                        fine_attempts.append(attempt_part)
                        fine_rows.extend(rows_part)
                    fine_rows.sort(key=lambda row: (int(row['start_us']), int(row['end_us'])))
                    fine_failures = [part for part in fine_attempts if not bool((part.get('integrity') or {}).get('passed'))]
                    fine_integrity = assess_asr_integrity(fine_rows, duration_seconds)
                    fine_issues = [issue for issue in fine_integrity.get('issues', []) if issue not in {'repeated_decoder_loop', 'abnormally_compressible_transcript'}]
                    if fine_failures:
                        fine_issues.append('fine_chunk_integrity_failure')
                    fine_integrity = add_prompt_echo_integrity_issue({**fine_integrity, 'passed': not fine_issues, 'issues': fine_issues, 'decoder_loop_checks': 'per_fine_chunk', 'fine_chunk_count': len(fine_chunks), 'failed_fine_chunk_count': len(fine_failures)}, fine_rows, prompt)
                    if fine_integrity['passed']:
                        chunk_rows = fine_rows
                        chunk_attempt = {**chunk_attempt, 'retry_profile': 'fine_bounded_real_audio_chunks', 'fine_chunk_seconds': TIMING_FINE_RETRY_CHUNK_SECONDS, 'fine_chunk_attempts': fine_attempts, 'integrity': fine_integrity}
            chunk_attempt['chunk_index'] = index + 1
            chunk_attempt['chunk_count'] = len(chunks)
            chunk_attempt['source_range'] = {'start_us': int(speech_range['source_start_us']), 'end_us': int(speech_range['source_end_us'])}
            chunk_attempts.append(chunk_attempt)
            merged_rows.extend(chunk_rows)
    merged_rows.sort(key=lambda row: (int(row['start_us']), int(row['end_us'])))
    failed_chunks = [attempt for attempt in chunk_attempts if not bool((attempt.get('integrity') or {}).get('passed'))]
    aggregate_integrity = assess_asr_integrity(merged_rows, duration_seconds)
    aggregate_issues = [issue for issue in aggregate_integrity.get('issues', []) if issue not in {'repeated_decoder_loop', 'abnormally_compressible_transcript'}]
    if failed_chunks:
        aggregate_issues.append('chunk_integrity_failure')
    aggregate_integrity = {**aggregate_integrity, 'passed': not aggregate_issues, 'issues': aggregate_issues, 'decoder_loop_checks': 'per_chunk', 'chunk_count': len(chunks), 'failed_chunk_count': len(failed_chunks)}
    aggregate_integrity = add_prompt_echo_integrity_issue(aggregate_integrity, merged_rows, prompt)
    languages = [str(attempt.get('language', '')) for attempt in chunk_attempts]
    probabilities = [float(attempt.get('language_probability', 0.0)) for attempt in chunk_attempts]
    return (merged_rows, {'model': model_name, 'device': 'cpu', 'compute_type': 'int8', 'language': max(set(languages), key=languages.count) if languages else 'zh', 'language_probability': round(sum(probabilities) / len(probabilities), 4) if probabilities else 0.0, 'vad_filter': False, 'condition_on_previous_text': False, 'beam_size': 5, 'initial_prompt': prompt, 'initial_prompt_source': prompt_source, 'hotwords': hotwords, 'hotwords_source': 'verified_store_dish_dialect_terms', 'REDACTED_9196': preparation.get('time_map', []), 'retry_profile': 'bounded_real_audio_chunks', 'chunk_seconds': TIMING_RETRY_CHUNK_SECONDS, 'chunk_attempts': chunk_attempts, 'integrity': aggregate_integrity})

def transcribe_timing(video: Path, *, model_name: str, prompt: str, prompt_source: str, duration_seconds: float, model_cache: dict, hotwords: str | None=None, preparation: dict[str, object] | None=None, progress_timeout_seconds: float | None=None) -> tuple:
    name = production_model_name(model_name)
    preparation = preparation or {'time_map': [{'input_start': 0.0, 'input_end': duration_seconds, 'source_start': 0.0, 'source_end': duration_seconds}]}
    recognition = preparation.get('REDACTED_5544')
    recognition_audio = Path(str(recognition.get('path'))) if isinstance(recognition, dict) and recognition.get('path') else video
    hotword_text = hotwords if hotwords is not None else prompt
    with local_timing_model_lease(f'REDACTED_9229{video.name}', name) as lease:
        compute_started = time.perf_counter()
        deadline = _index_machine_step(f'REDACTED_9229{video}', progress_timeout_seconds) if progress_timeout_seconds is not None else nullcontext()
        with deadline as progress:
            if name not in model_cache:
                model_cache[name] = get_local_timing_model(name)
            if progress is not None:
                progress()
            rows, attempt = _transcribe_attempt(model_cache[name], recognition_audio, model_name=name, prompt=prompt, prompt_source=prompt_source, hotwords=hotword_text, duration_seconds=duration_seconds, preparation=preparation, on_progress=progress)
            attempts = [attempt]
            retryable_issues = set(attempt['integrity'].get('issues', []))
            if not attempt['integrity']['passed'] and retryable_issues.intersection({'repeated_decoder_loop', 'abnormally_compressible_transcript', 'abnormally_long_word_duration', 'repeated_zero_length_word_timestamps'}) and (recognition_audio != video):
                retried = _chunked_timing_retry(model_cache[name], recognition_audio, model_name=name, prompt=prompt, prompt_source=prompt_source, hotwords=hotword_text, duration_seconds=duration_seconds, preparation=preparation, on_progress=progress)
                if retried is not None:
                    rows, attempt = retried
                    attempts.append(attempt)
        compute_seconds = time.perf_counter() - compute_started
    passed = attempt['integrity']['passed']
    receipt = {'schema_version': ASR_RECEIPT_SCHEMA_VERSION, 'policy_version': ASR_POLICY_VERSION, 'status': 'accepted' if passed else 'failed_preserved', 'requested_model': name, 'minimum_production_model': MINIMUM_PRODUCTION_MODEL, 'applied_model': name, 'audio_input': 'REDACTED_9195', 'ocr_dependency': False, 'semantic_accuracy': 'provisional_requires_listening_review', 'text_use': 'timing_only', 'runtime': {'faster_whisper': _runtime_version('REDACTED_9230'), 'ctranslate2': _runtime_version('ctranslate2'), 'resource_queue_seconds': round(lease.queue_seconds, 3), 'model_compute_seconds': round(compute_seconds, 3), 'model_threads': HEAVY_ASR_THREADS, 'machine_heavy_asr_budget': lease.parallel_limit}, 'attempts': attempts}
    if not passed:
        receipt['error'] = f'REDACTED_9231{video.name}: ' + ', '.join(attempt['integrity'].get('issues', []))
        receipt['failed_timing_rows'] = rows
        receipt['text_use'] = 'segment_boundaries_only_pending_selected_text_localization' if rows else 'none'
    return (rows if passed else [], receipt)

def guarded_locator_rows(rows: list[dict[str, object]], duration_seconds: float, guard_ms: int) -> list[dict[str, object]]:
    duration_us = seconds_to_us(duration_seconds)
    guard_us = int(guard_ms) * 1000
    guarded: list[dict[str, object]] = []
    for row in rows:
        source_ranges = row.get('source_ranges')
        if not isinstance(source_ranges, list) or not source_ranges:
            source_ranges = [{'source_start_us': int(row['start_us']) if isinstance(row.get('start_us'), int) else seconds_to_us(row['start']), 'source_end_us': int(row['end_us']) if isinstance(row.get('end_us'), int) else seconds_to_us(row['end']), 'parent_source_start_us': 0, 'parent_source_end_us': duration_us}]
        for source_range in source_ranges:
            detected_start_us = min(duration_us, int(source_range['source_start_us']))
            detected_end_us = min(duration_us, int(source_range['source_end_us']))
            if detected_end_us <= detected_start_us:
                continue
            ranges = guarded_range(detected_start_us, detected_end_us, guard_us=guard_us, source_start_us=max(0, int(source_range.get('parent_source_start_us', 0))), source_end_us=min(duration_us, int(source_range.get('parent_source_end_us', duration_us))))
            candidate = {'detected_speech_start_us': ranges['detected_start_us'], 'detected_speech_end_us': ranges['detected_end_us'], 'suggested_source_start_us': ranges['start_us'], 'suggested_source_end_us': ranges['end_us'], 'detected_speech_start': us_to_seconds(ranges['detected_start_us']), 'detected_speech_end': us_to_seconds(ranges['detected_end_us']), 'suggested_source_start': us_to_seconds(ranges['start_us']), 'suggested_source_end': us_to_seconds(ranges['end_us']), 'provisional_text': str(row['text']), 'mapping_segment': (int(source_range.get('parent_source_start_us', 0)), int(source_range.get('parent_source_end_us', duration_us)))}
            if guarded and guarded[-1].get('mapping_segment') == candidate['mapping_segment'] and (int(candidate['suggested_source_start_us']) <= int(guarded[-1]['suggested_source_end_us'])):
                guarded[-1]['detected_speech_end_us'] = candidate['detected_speech_end_us']
                guarded[-1]['suggested_source_end_us'] = max(int(guarded[-1]['suggested_source_end_us']), int(candidate['suggested_source_end_us']))
                guarded[-1]['detected_speech_end'] = candidate['detected_speech_end']
                guarded[-1]['suggested_source_end'] = us_to_seconds(int(guarded[-1]['suggested_source_end_us']))
                guarded[-1]['provisional_text'] = f"{guarded[-1]['provisional_text']} {candidate['provisional_text']}".strip()
            else:
                guarded.append(candidate)
    for candidate in guarded:
        candidate.pop('mapping_segment', None)
    return guarded

def semantic_coarse_timing_view(item: dict[str, object]) -> dict[str, object] | None:
    review = item.get('semantic_transcription_review', {})
    receipt = item.get('REDACTED_1957', {})
    if not isinstance(review, dict) or not isinstance(receipt, dict) or receipt.get('status') not in {'failed_preserved', 'deferred_until_edit'} or (not semantic_transcription_is_current(review, keywords=review.get('keywords', []))):
        return None
    duration_us = item.get('duration_us')
    if not isinstance(duration_us, int):
        return None
    try:
        source_start_us, source_end_us = indexed_audio_range_us(item)
    except ValueError:
        return None
    rows: list[dict[str, object]] = []
    failed_rows = receipt.get('failed_timing_rows')
    if isinstance(failed_rows, list):
        for failed in failed_rows:
            if not isinstance(failed, dict):
                rows = []
                break
            start, end = (failed.get('start_us'), failed.get('end_us'))
            text = str(failed.get('text', '')).strip()
            source_ranges = failed.get('source_ranges')
            if not isinstance(start, int) or not isinstance(end, int) or (not source_start_us <= start < end <= source_end_us) or (not text) or (not isinstance(source_ranges, list)) or (not source_ranges):
                rows = []
                break
            rows.append({'start_us': start, 'end_us': end, 'text': text, 'source_ranges': copy.deepcopy(source_ranges)})
    if rows:
        precision = 'segment_range_pending_word_location'
        review_method = 'faster_whisper_sentence_range_precision_gap'
    else:
        chunks = review.get('chunks')
        if not isinstance(chunks, list) or not chunks:
            return None
        for chunk in chunks:
            if not isinstance(chunk, dict):
                return None
            start, end = (chunk.get('source_start_us'), chunk.get('source_end_us'))
            if not isinstance(start, int) or not isinstance(end, int) or (not source_start_us <= start < end <= source_end_us):
                return None
            text = str(chunk.get('text', '')).strip()
            if text:
                rows.append({'start_us': start, 'end_us': end, 'text': text, 'source_ranges': [{'source_start_us': start, 'source_end_us': end, 'parent_source_start_us': start, 'parent_source_end_us': end}]})
        if not rows or ' '.join((row['text'] for row in rows)) != str(review.get('transcript', '')).strip():
            return None
        precision = 'source_range_pending_precise_location'
        review_method = 'fun_asr_coarse_fragment_precision_gap'
        if receipt.get('status') == 'deferred_until_edit':
            rows = [{'start_us': min((row['start_us'] for row in rows)), 'end_us': max((row['end_us'] for row in rows)), 'text': str(review['transcript']).strip()}]
            review_method = 'fun_asr_full_source_timing_deferred'
    locators = guarded_locator_rows(rows, source_end_us / 1000000, 0)
    for row in locators:
        row['timing_precision'] = precision
    segments = [{'start': row['detected_speech_start'], 'end': row['detected_speech_end'], 'text': row['provisional_text'], 'words': [], 'timing_precision': precision} for row in locators]
    return {'segments': segments, 'transcript': str(review.get('transcript', '')).strip(), 'locators': locators, 'review_method': review_method, 'timing_precision': precision}

def cached_coarse_speech_is_current(item: dict[str, object]) -> bool:
    view = semantic_coarse_timing_view(item)
    locator = item.get('speech_locator_review', {})
    cleanup = item.get('speech_cleanup_review', {})
    return bool(view and isinstance(locator, dict) and isinstance(cleanup, dict) and (locator.get('review_method') == view['review_method']) and (locator.get('timing_precision') == view['timing_precision']) and (locator.get('segments') == view['locators']) and (item.get('segments') == view['segments']) and (item.get('transcript') == view['transcript']) and (cleanup == plan_speech_edit([{**row, 'file': item['relative_path']} for row in view['segments']], human_reviewed=False)))

def apply_semantic_timing_view(item: dict[str, object]) -> bool:
    review = item.get('semantic_transcription_review')
    receipt = item.get('REDACTED_1957')
    if not isinstance(review, dict) or not isinstance(receipt, dict):
        return False
    failed = receipt.get('status') == 'failed_preserved'
    review['source_timing_status'] = 'precision_gap_preserved' if failed else 'deferred_until_edit' if receipt.get('status') == 'deferred_until_edit' else 'word_timing_available' if receipt.get('status') == 'accepted' else 'unavailable'
    review['timing_error'] = receipt.get('error', '') if failed else ''
    view = semantic_coarse_timing_view(item)
    if view is None:
        return False
    changed = not cached_coarse_speech_is_current(item)
    item['segments'] = view['segments']
    item['transcript'] = view['transcript']
    item.setdefault('speech_locator_review', {}).update({'schema_version': INDEX_SCHEMA_VERSION, 'human_listened': False, 'user_listening_required_at_acceptance': True, 'review_method': view['review_method'], 'timing_precision': view['timing_precision'], 'segments': view['locators']})
    item['speech_cleanup_review'] = plan_speech_edit([{**row, 'file': item['relative_path']} for row in view['segments']], human_reviewed=False)
    return changed

def should_reuse_preserved_timing_failure(cached: dict[str, object] | None, *, identity_matches: bool, speech_need: str) -> bool:
    if not isinstance(cached, dict) or not identity_matches:
        return False
    receipt = cached.get('REDACTED_1957')
    return bool(identity_matches and isinstance(receipt, dict) and (receipt.get('status') in {'failed_preserved', 'deferred_until_edit'}) and (str(speech_need).strip().casefold() not in {'full_dialogue', 'fact_source'} or cached_coarse_speech_is_current(cached)))

def refresh_cached_speech_reviews(cached: dict[str, object], relative: str, speech_guard_ms: int, *, required_model: str | None=None, required_prompt: str | None=None, required_hotwords: str | None=None) -> bool:
    segments = cached.get('segments')
    duration_us = cached.get('duration_us')
    if not isinstance(segments, list) or not isinstance(duration_us, int):
        return False
    integrity = assess_asr_integrity(segments, duration_us / 1000000)
    if not integrity['passed']:
        return False
    if (required_model or required_prompt or required_hotwords) and (not cached_transcription_is_current(cached, required_model=required_model, required_prompt=required_prompt, required_hotwords=required_hotwords)):
        return False
    changed = False
    receipt = cached.get('REDACTED_1957')
    if cached.get('has_audio') is True and isinstance(receipt, dict) and (receipt.get('status') == 'skipped'):
        return False
    if not isinstance(receipt, dict) or receipt.get('status') != 'accepted':
        cached['REDACTED_1957'] = {'schema_version': ASR_RECEIPT_SCHEMA_VERSION, 'policy_version': 0, 'status': 'accepted', 'requested_model': 'legacy_unknown', 'minimum_production_model': MINIMUM_PRODUCTION_MODEL, 'applied_model': 'legacy_unknown', 'audio_input': 'source_audio_track', 'ocr_dependency': False, 'semantic_accuracy': 'provisional_requires_listening_review', 'text_use': 'locator_and_caption_draft_only', 'runtime': {'faster_whisper': 'legacy_unknown', 'ctranslate2': 'legacy_unknown'}, 'attempts': [{'model': 'legacy_unknown', 'integrity': integrity, 'migration': 'cached_transcript_integrity_checked'}]}
        changed = True
    locator_current = cached.get('speech_locator_review', {}).get('schema_version') == INDEX_SCHEMA_VERSION
    cleanup_current = cached.get('speech_cleanup_review', {}).get('schema_version') == 2
    if locator_current and cleanup_current:
        return changed
    cached['speech_locator_review'] = {'schema_version': INDEX_SCHEMA_VERSION, 'review_method': 'asr_vad_provisional', 'human_listened': False, 'user_listening_required_at_acceptance': True, 'guard_ms': speech_guard_ms, 'segments': guarded_locator_rows(segments, indexed_audio_range_us(cached)[1] / 1000000, speech_guard_ms)}
    cached['speech_cleanup_review'] = plan_speech_edit([{**row, 'file': relative} for row in segments], human_reviewed=False)
    return True

def cached_transcription_is_current(cached: dict[str, object], *, required_model: str | None=None, required_prompt: str | None=None, required_hotwords: str | None=None) -> bool:
    segments = cached.get('segments')
    duration_us = cached.get('duration_us')
    receipt = cached.get('REDACTED_1957')
    accepted_attempt: dict[str, object] | None = None
    if not isinstance(segments, list) or not isinstance(duration_us, int):
        return False
    if cached.get('has_audio') is False:
        return isinstance(receipt, dict) and receipt.get('status') in {'accepted', 'no_audio'}
    if isinstance(receipt, dict) and receipt.get('status') == 'no_speech_activity' and (cached.get('speech_activity_review', {}).get('status') in {'no_speech_activity', 'ambient_audio_possible'}):
        return True
    if not isinstance(receipt, dict) or receipt.get('status') != 'accepted':
        return False
    if required_model or required_prompt or required_hotwords:
        receipt_policy = receipt.get('policy_version')
        if receipt_policy not in {3, ASR_POLICY_VERSION}:
            return False
        if required_model and (not model_meets_requirement(str(receipt.get('applied_model', '')), required_model)):
            return False
        attempts = receipt.get('attempts')
        if not isinstance(attempts, list) or not attempts:
            return False
        accepted_attempt = next((attempt for attempt in reversed(attempts) if isinstance(attempt, dict) and isinstance(attempt.get('integrity'), dict) and (attempt['integrity'].get('passed') is True)), None)
        if not isinstance(accepted_attempt, dict):
            return False
    integrity = add_prompt_echo_integrity_issue(assess_asr_integrity(segments, duration_us / 1000000), segments, str((accepted_attempt or {}).get('initial_prompt', required_prompt or '')))
    return bool(integrity['passed'])

def _observation_ratios(duration: float) -> list[float]:
    duration_us = max(1, round(duration * 1000000))
    maximum_us = int(visible_shot_duration_contract()['target_max_us'])
    part_count = min(6, max(1, (duration_us + maximum_us - 1) // maximum_us))
    boundaries = [round(duration_us * value / part_count) for value in range(part_count + 1)]
    return [(left + round((right - left) * fraction)) / duration_us for left, right in zip(boundaries, boundaries[1:]) for fraction in (1 / 3, 2 / 3)]

def inspect_media_metadata(video: Path) -> dict[str, object]:
    with av.open(str(video)) as container:
        video_stream = next((stream for stream in container.streams if stream.type == 'video'))
        audio_stream = next((stream for stream in container.streams if stream.type == 'audio'), None)
        container_duration_us = time_base_units_to_us(int(container.duration or 0), 1, int(av.time_base))

        def stream_range(stream) -> dict[str, object] | None:
            if stream is None or stream.duration is None or stream.time_base is None:
                return None
            numerator = int(stream.time_base.numerator)
            denominator = int(stream.time_base.denominator)
            start_tick = max(0, int(stream.start_time or 0))
            end_tick = start_tick + max(0, int(stream.duration))
            start_us = time_base_units_to_us(start_tick, numerator, denominator)
            end_us = time_base_units_to_us(end_tick, numerator, denominator)
            if end_us <= start_us:
                return None
            return {'start_tick': start_tick, 'end_tick': end_tick, 'time_base_num': numerator, 'time_base_den': denominator, 'start_us': start_us, 'end_us': end_us, 'duration_us': end_us - start_us}
        video_range = stream_range(video_stream)
        audio_range = stream_range(audio_stream)
        source_start_us = int(video_range['start_us']) if video_range else 0
        source_end_us = int(video_range['end_us']) if video_range else container_duration_us
        canonical_range(source_start_us, source_end_us)
        duration_us = source_end_us - source_start_us
        duration = us_to_seconds(duration_us)
        width = int(video_stream.codec_context.width or 0)
        height = int(video_stream.codec_context.height or 0)
        has_audio = audio_stream is not None
    return {'duration_seconds': duration, 'duration_us': duration_us, 'source_time_range': {'start_us': source_start_us, 'end_us': source_end_us, 'basis': 'video_stream' if video_range else 'container_fallback'}, 'video_stream_range': video_range, 'audio_stream_range': audio_range, 'container_duration_us': container_duration_us, 'width': width, 'height': height, 'has_audio': has_audio}

def inspect_and_frame(video: Path, frame_path: Path, *, reusable: dict[str, object] | None=None, sample_frames: bool=True, package_root: Path | None=None, on_progress: Callable[[], None] | None=None) -> dict[str, object]:
    metadata = inspect_media_metadata(video)
    if on_progress is not None:
        on_progress()
    if not sample_frames:
        return {**metadata, **{key: reusable[key] for key in ('frame', 'frames', 'frame_sampling') if isinstance(reusable, dict) and key in reusable}, '_frames_decoded': 0}
    duration = float(metadata['duration_seconds'])
    if not isinstance(reusable, dict) or not reusable.get('frame_sampling'):
        metadata['visual_classification'] = source_shot_ranges(video, metadata)
        if on_progress is not None:
            on_progress()
    elif isinstance(reusable.get('visual_classification'), dict):
        metadata['visual_classification'] = reusable['visual_classification']
    frame_path.parent.mkdir(parents=True, exist_ok=True)
    ratios = _observation_ratios(duration)
    existing_by_ratio = {round(float(record['ratio']), 9): record for record in (reusable.get('frame_sampling', {}).get('REDACTED_3494', []) if isinstance(reusable, dict) else []) if isinstance(record, dict) and record.get('pts') is not None and (record.get('actual_at_us') is not None) and (record.get('time_base_num') is not None) and (record.get('time_base_den') is not None) and Path(str(record.get('path', ''))).is_file()}
    samples: list[str] = []
    sample_ratios: list[float] = []
    frame_records: list[dict[str, object]] = []
    paths_by_actual: dict[tuple[int, int, int], str] = {}
    root = (package_root or video.parent).resolve()
    source_id = video.resolve().relative_to(root).as_posix()
    requested_by_ratio = {ratio: seconds_to_us(min(max(0.05, duration * ratio), max(0.05, duration - 0.05))) for ratio in ratios}
    missing = [(source_id, at_us) for ratio, at_us in requested_by_ratio.items() if round(float(ratio), 9) not in existing_by_ratio]
    batch = batch_cached_media_frames(root, missing, thumbnail_size=(540, 960), jpeg_quality=90, on_progress=on_progress)
    reused_records = 0
    for ratio in ratios:
        requested_at_us = requested_by_ratio[ratio]
        reusable_record = existing_by_ratio.get(round(float(ratio), 9))
        if reusable_record:
            record = dict(reusable_record)
            reused_records += 1
        else:
            observation = batch['frames'][source_id, requested_at_us]
            record = {'ratio': ratio, **{key: observation[key] for key in ('requested_at_us', 'actual_at_us', 'pts', 'time_base_num', 'time_base_den')}, 'path': str(observation['path'])}
        native_key = (int(record['pts']), int(record['time_base_num']), int(record['time_base_den']))
        path = paths_by_actual.get(native_key)
        if path is None:
            path = str(record['path'])
            paths_by_actual[native_key] = path
            samples.append(path)
            sample_ratios.append(ratio)
        if not reusable_record:
            record['path'] = path
        frame_records.append(record)
    current_ratios = {round(float(value['ratio']), 9) for value in frame_records}
    for ratio, record in existing_by_ratio.items():
        if round(float(ratio), 9) in current_ratios:
            continue
        frame_records.append(dict(record))
        actual_at_us = int(record['actual_at_us'])
        native_key = (int(record['pts']), int(record['time_base_num']), int(record['time_base_den']))
        if native_key not in paths_by_actual:
            path = str(record['path'])
            paths_by_actual[native_key] = path
            samples.append(path)
            sample_ratios.append(float(ratio))
    middle = Path(samples[len(samples) // 2])
    if frame_path != middle:
        middle_bytes = middle.read_bytes()
        if not frame_path.is_file() or frame_path.read_bytes() != middle_bytes:
            frame_path.write_bytes(middle_bytes)
    return {**metadata, 'frame': str(frame_path), 'frames': samples, 'frame_sampling': {'method': 'source_multi_time_samples', 'coverage_contract': 'program_playable_interval_multi_time', 'ratios': sample_ratios, 'REDACTED_3494': frame_records}, '_frames_decoded': batch['requested_frame_count'] - batch['frame_cache_hit_count'], '_frame_cache_hits': reused_records + batch['frame_cache_hit_count']}

def frame_cache_path(out_dir: Path, relative_path: str) -> Path:
    token = zlib.crc32(relative_path.replace('\\', '/').casefold().encode('utf-8')) & 4294967295
    return out_dir / 'frames' / f'{token:REDACTED_3585}_{Path(relative_path).stem}REDACTED_2633'

def save(path: Path, payload: dict[str, object]) -> None:
    if Path(path).is_file():
        try:
            if json.loads(Path(path).read_text(encoding='utf-8-sig')) == payload:
                return
        except (OSError, UnicodeError, json.JSONDecodeError):
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, prefix=f'.{path.name}.', suffix='REDACTED_927', delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(payload, stream, ensure_ascii=False, indent=2)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

def startup_provenance(args: argparse.Namespace) -> dict[str, object]:
    script = Path(__file__).resolve()
    workspace = script.parents[1]
    try:
        git_sha = subprocess.run(['git', 'REDACTED_6241', 'HEAD'], cwd=workspace, check=True, capture_output=True, text=True, encoding='utf-8', timeout=10).stdout.strip()
        dirty = bool(subprocess.run(['git', 'status', 'REDACTED_9232', 'REDACTED_9233'], cwd=workspace, check=True, capture_output=True, text=True, encoding='utf-8', timeout=10).stdout.strip())
        code_identity: dict[str, object] = {'git_sha': git_sha, 'tracked_files_dirty': dirty}
    except (OSError, subprocess.SubprocessError) as exc:
        code_identity = {'status': 'unconfirmed', 'error': str(exc)[-300:]}
    return {'schema_version': 1, 'REDACTED_9234': datetime.now(timezone.utc).isoformat(), 'operation': 'material_index', 'package_root': str(args.root.resolve()), 'script': str(script), 'script_bytes': script.stat().st_size, 'script_modified_ns': script.stat().st_mtime_ns, 'python': str(Path(sys.executable).resolve()), 'pid': os.getpid(), 'parent_pid': os.getppid(), 'argv': [str(value) for value in sys.argv], 'speech_need': args.speech_need, 'proxy_request': {'prepare_prestory_roughcuts': bool(args.prepare_prestory_roughcuts), 'skip_prestory_roughcuts': bool(args.skip_prestory_roughcuts)}, 'visual_classification_requested': bool(args.derive_visual_classification), 'machine_progress_timeout_seconds': args.machine_progress_timeout_seconds, 'semantic_chunk_timeout_seconds': args.semantic_timeout_seconds, 'code_identity': code_identity}

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('REDACTED_3568', type=Path, required=True)
    parser.add_argument('REDACTED_3569', type=Path, required=True)
    parser.add_argument('REDACTED_9235', type=Path, action='append', default=[], help='REDACTED_9236')
    parser.add_argument('REDACTED_1554', default=MINIMUM_PRODUCTION_MODEL, help='REDACTED_9237')
    parser.add_argument('REDACTED_9238', action='store_true')
    parser.add_argument('REDACTED_9239', action='store_true', help='REDACTED_9240')
    parser.add_argument('REDACTED_9241', type=int, default=8, help='REDACTED_9242')
    parser.add_argument('REDACTED_3570', type=int, default=0, help='REDACTED_9243')
    parser.add_argument('REDACTED_3571', type=float, default=1800.0, help='REDACTED_9244')
    parser.add_argument('REDACTED_9245', type=float, default=1200.0, help='REDACTED_9246')
    parser.add_argument('REDACTED_3573', action='append', default=[], help='REDACTED_9247')
    parser.add_argument('REDACTED_9248', type=Path, default=DEFAULT_FUN_ASR_PYTHON)
    parser.add_argument('REDACTED_9249', type=Path, default=DEFAULT_FUN_ASR_MODEL_DIR)
    parser.add_argument('REDACTED_9250', type=int, default=250, help='REDACTED_9251')
    parser.add_argument('REDACTED_9252', help='REDACTED_9253')
    parser.add_argument('REDACTED_9254', action='store_true', help='REDACTED_9255')
    parser.add_argument('REDACTED_9256', action='store_true', help='REDACTED_9257')
    parser.add_argument('REDACTED_9258', action='store_true', help='REDACTED_9259')
    parser.add_argument('REDACTED_3572', choices=('auto', 'full_dialogue', 'fact_source', 'reuse_only', 'visual_only'), default='auto', help='REDACTED_9260')
    args = parser.parse_args()
    speech_only = bool(args.speech_source)
    if speech_only and (args.derive_visual_classification or args.prepare_prestory_roughcuts):
        parser.error('REDACTED_9261')
    if speech_only and args.speech_need != 'full_dialogue':
        parser.error('REDACTED_9262')
    if args.speech_guard_ms < 250:
        parser.error('REDACTED_9263')
    if not 1 <= args.semantic_batch_size <= 16:
        parser.error('REDACTED_9264')
    if args.max_parallel_semantic_batches < 0:
        parser.error('REDACTED_9265')
    if not 60 <= args.semantic_timeout_seconds <= 7200:
        parser.error('REDACTED_9266')
    if not 60 <= args.machine_progress_timeout_seconds <= 7200:
        parser.error('REDACTED_9267')
    index_started = time.perf_counter()
    root = args.root.resolve()
    out_dir = Path(logical_artifact_path(args.out_dir))
    initial_prompt, prompt_source = automatic_initial_prompt(root, args.initial_prompt)
    semantic_keywords = automatic_semantic_keywords(root, args.semantic_keyword)
    whisper_hotwords = semantic_keywords[0] if semantic_keywords else ''
    required_model = production_model_name(args.model)
    run_provenance = startup_provenance(args)
    index_path = out_dir / 'material_index.json'
    existing = json.loads(index_path.read_text(encoding='utf-8')) if index_path.exists() else {}
    if speech_only and existing.get('root') and (Path(str(existing['root'])).resolve() != root):
        raise ValueError('REDACTED_9268')
    indexed = {item['relative_path']: item for item in existing.get('materials', [])}
    files = selected_source_video_paths(root, args.speech_source) if speech_only else source_video_paths(root)
    request_identity = index_request_identity(root, semantic_keywords=args.semantic_keyword, model=required_model, speech_guard_ms=args.speech_guard_ms, dialect_lexicon=DIALECT_LEXICON_PATH, files=files)
    if speech_only:
        request_identity['scope'] = 'selected_speech_sources'
    current_relatives = {item.relative_to(root).as_posix() for item in files}
    if not speech_only:
        indexed = {key: value for key, value in indexed.items() if key in current_relatives}
    run_metrics = {'sources_prepared': 0, 'sources_reused': 0, 'whisper_sources': 0, 'word_timing_deferred_sources': 0, 'fun_asr_sources': 0, 'fun_asr_chunk_cache_hits': 0, 'fun_asr_chunk_requests': 0, 'new_proxies': 0, 'frames_decoded': 0, 'frame_cache_hits': 0, 'audio_decodes': 0, 'vad_calls': 0, 'speech_input_cache_hits': 0, 'resource_queue_seconds': 0.0, 'model_compute_seconds': 0.0}
    deferred_semantic: dict[str, tuple[Path, float, str, dict[str, object]]] = {}
    model_cache: dict[str, WhisperModel] = {}

    def current_index_payload() -> dict[str, object]:
        run_metrics['index_elapsed_seconds'] = round(time.perf_counter() - index_started, 3)
        return {**existing, 'index_schema_version': INDEX_SCHEMA_VERSION, 'root': str(root), 'index_request': request_identity, 'run_provenance': run_provenance, 'complete_mp4_count': 0 if speech_only else len(files), 'materials': [indexed[key] for key in sorted(indexed)], 'run_metrics': run_metrics}
    save(index_path, current_index_payload())
    for position, video in enumerate(files, 1):
        relative = video.relative_to(root).as_posix()
        cached = indexed.get(relative)
        identity_matches = bool(cached and cached.get('bytes') == video.stat().st_size and (cached.get('modified_ns') == video.stat().st_mtime_ns) and isinstance(cached.get('duration_us'), int))
        frame_path = frame_cache_path(out_dir, relative)
        with _index_machine_step(f'REDACTED_9269{relative}', args.machine_progress_timeout_seconds) as progress:
            metadata = inspect_and_frame(video, frame_path, reusable=cached if identity_matches else None, sample_frames=not speech_only, package_root=root, on_progress=progress)
        run_metrics['frames_decoded'] += int(metadata.pop('_frames_decoded', 0))
        run_metrics['frame_cache_hits'] += int(metadata.pop('_frame_cache_hits', 0))
        prepared_source = {**(cached if identity_matches else {}), 'relative_path': relative, 'bytes': video.stat().st_size, 'modified_ns': video.stat().st_mtime_ns, **metadata}
        if prepared_source != cached:
            indexed[relative] = prepared_source
            save(index_path, current_index_payload())
        if identity_matches:
            cached = prepared_source
        with _index_machine_step(f'REDACTED_9270{relative}', args.machine_progress_timeout_seconds) as progress:
            activity_review = prepare_speech_input(video, has_audio=bool(metadata['has_audio']), duration_seconds=float(metadata['duration_seconds']), cache_dir=out_dir / 'REDACTED_9198', relative=relative, on_progress=progress, source_audio_start_us=int(metadata['audio_stream_range']['start_us']) - int(metadata['source_time_range']['start_us']) if isinstance(metadata.get('audio_stream_range'), dict) else 0, source_audio_end_us=int(metadata['audio_stream_range']['end_us']) - int(metadata['source_time_range']['start_us']) if isinstance(metadata.get('audio_stream_range'), dict) else None)
        run_metrics['audio_decodes'] += int(activity_review.get('decode_count', 0))
        run_metrics['vad_calls'] += int(activity_review.get('vad_count', 0))
        run_metrics['speech_input_cache_hits'] += int(activity_review.get('cache_hit') is True)
        cached_timing_current = bool(identity_matches and cached_transcription_is_current(cached, required_model=required_model, required_prompt=initial_prompt, required_hotwords=whisper_hotwords))
        semantic_current = bool(identity_matches and semantic_transcription_is_current(cached.get('semantic_transcription_review'), keywords=semantic_keywords))
        if identity_matches and (not semantic_current):
            saved_semantic = cached_semantic_review(out_dir, relative, keywords=semantic_keywords, source=video)
            if saved_semantic is not None:
                cached['semantic_transcription_review'] = saved_semantic
                semantic_current = True
        if identity_matches and semantic_current:
            apply_semantic_timing_view(cached)
        speech_decision, supplement_semantic = semantic_supplement_decision(activity_review, args.speech_need, cached_timing_available=cached_timing_current, semantic_current=semantic_current)
        recognition = activity_review.get('REDACTED_5544')
        recognition_path = Path(str(recognition.get('path'))) if isinstance(recognition, dict) and recognition.get('path') else None
        semantic_preparation = semantic_recognition_preparation(activity_review)
        semantic_recognition = semantic_preparation.get('REDACTED_5544')
        semantic_recognition_path = Path(str(semantic_recognition.get('path'))) if isinstance(semantic_recognition, dict) and semantic_recognition.get('path') else None
        preserved_timing_failure = should_reuse_preserved_timing_failure(cached, identity_matches=identity_matches, speech_need=args.speech_need)
        if cached and cached.get('REDACTED_1957', {}).get('status') == 'deferred_until_edit' and (speech_only or args.skip_semantic_asr):
            preserved_timing_failure = False
        if cached_timing_current or preserved_timing_failure:
            cached['speech_activity_review'] = activity_review
            cached['speech_processing_decision'] = 'reuse' if preserved_timing_failure else speech_decision
            if cached_timing_current:
                refresh_cached_speech_reviews(cached, relative, args.speech_guard_ms, required_model=required_model, required_prompt=initial_prompt, required_hotwords=whisper_hotwords)
            needs_semantic = supplement_semantic and (not args.skip_semantic_asr) and (semantic_recognition_path is not None)
            if needs_semantic:
                deferred_semantic[relative] = (semantic_recognition_path, float(semantic_recognition.get('duration_seconds', 0.0)), relative, semantic_preparation)
                cached['semantic_transcription_review'] = {'schema_version': SEMANTIC_ASR_SCHEMA_VERSION, 'policy_version': SEMANTIC_ASR_POLICY_VERSION, 'status': 'deferred_batch', 'role': 'restaurant_semantic_second_pass', 'timing_authority': False, 'audio_stage': 'original_speed_before_timeline_playback_rate'}
            indexed[relative] = cached
            run_metrics['sources_reused'] += 1
            print(f"[{position}/{len(files)}] {('REDACTED_9271' if needs_semantic else 'resume')} {video.name}", flush=True)
            continue
        if identity_matches and speech_decision in {'pending_observation', 'skip'}:
            cached.update(metadata)
            cached['speech_activity_review'] = activity_review
            cached['speech_processing_decision'] = speech_decision
            if speech_decision == 'skip' and activity_review.get('status') in {'no_speech_activity', 'ambient_audio_possible'}:
                cached['REDACTED_1957'] = {'schema_version': ASR_RECEIPT_SCHEMA_VERSION, 'policy_version': ASR_POLICY_VERSION, 'status': 'no_speech_activity', 'audio_input': 'REDACTED_9195', 'text_use': 'none'}
                cached['semantic_transcription_review'] = {'schema_version': SEMANTIC_ASR_SCHEMA_VERSION, 'policy_version': SEMANTIC_ASR_POLICY_VERSION, 'status': 'no_speech_activity', 'role': 'restaurant_semantic_second_pass', 'timing_authority': False}
            indexed[relative] = cached
            run_metrics['sources_reused'] += 1
            print(f'[{position}/{len(files)}REDACTED_9272{video.name}', flush=True)
            continue
        segments_payload = []
        transcription_receipt: dict[str, object]
        if speech_decision == 'transcribe' and (not args.skip_transcription) and (not args.skip_semantic_asr) and (not speech_only) and (recognition_path is not None):
            run_metrics['word_timing_deferred_sources'] += 1
            transcription_receipt = {'schema_version': ASR_RECEIPT_SCHEMA_VERSION, 'policy_version': ASR_POLICY_VERSION, 'status': 'deferred_until_edit', 'requested_model': args.model, 'minimum_production_model': MINIMUM_PRODUCTION_MODEL, 'audio_input': 'REDACTED_9195', 'ocr_dependency': False, 'timing_authority': False, 'text_use': 'none'}
        elif speech_decision == 'transcribe' and (not args.skip_transcription) and (recognition_path is not None):
            run_metrics['whisper_sources'] += 1
            try:
                segments_payload, transcription_receipt = transcribe_timing(video, model_name=args.model, prompt=initial_prompt, prompt_source=prompt_source, duration_seconds=float(metadata['duration_seconds']), model_cache=model_cache, hotwords=whisper_hotwords, preparation=activity_review, progress_timeout_seconds=args.machine_progress_timeout_seconds)
                runtime = transcription_receipt.get('runtime', {})
                run_metrics['resource_queue_seconds'] += float(runtime.get('resource_queue_seconds', 0.0))
                run_metrics['model_compute_seconds'] += float(runtime.get('model_compute_seconds', 0.0))
            except RuntimeError as exc:
                segments_payload = []
                transcription_receipt = {'schema_version': ASR_RECEIPT_SCHEMA_VERSION, 'policy_version': ASR_POLICY_VERSION, 'status': 'failed_preserved', 'requested_model': args.model, 'minimum_production_model': MINIMUM_PRODUCTION_MODEL, 'audio_input': 'REDACTED_9195', 'ocr_dependency': False, 'semantic_accuracy': 'unavailable', 'text_use': 'none', 'error': str(exc)}
        elif metadata['has_audio']:
            transcription_receipt = {'schema_version': ASR_RECEIPT_SCHEMA_VERSION, 'policy_version': ASR_POLICY_VERSION, 'status': 'pending_speech_activity' if speech_decision == 'pending_observation' else 'no_speech_activity' if activity_review.get('status') in {'no_speech_activity', 'ambient_audio_possible'} else 'skipped', 'requested_model': args.model, 'minimum_production_model': MINIMUM_PRODUCTION_MODEL, 'audio_input': 'REDACTED_9195', 'ocr_dependency': False, 'semantic_accuracy': 'not_transcribed', 'text_use': 'none'}
        else:
            transcription_receipt = {'schema_version': ASR_RECEIPT_SCHEMA_VERSION, 'policy_version': ASR_POLICY_VERSION, 'status': 'no_audio', 'requested_model': args.model, 'minimum_production_model': MINIMUM_PRODUCTION_MODEL, 'audio_input': 'none', 'ocr_dependency': False, 'semantic_accuracy': 'REDACTED_1430', 'text_use': 'none'}
        locator_rows = guarded_locator_rows(segments_payload, indexed_audio_range_us(metadata)[1] / 1000000, args.speech_guard_ms)
        semantic_review: dict[str, object]
        timing_failed = transcription_receipt.get('status') == 'failed_preserved'
        if semantic_current:
            semantic_review = dict(cached['semantic_transcription_review'])
        elif speech_decision == 'transcribe' and (not args.skip_transcription) and (not args.skip_semantic_asr):
            semantic_review = {'schema_version': SEMANTIC_ASR_SCHEMA_VERSION, 'policy_version': SEMANTIC_ASR_POLICY_VERSION, 'status': 'deferred_batch', 'role': 'restaurant_semantic_second_pass', 'timing_authority': False, 'audio_stage': 'original_speed_before_timeline_playback_rate', 'source_timing_status': 'precision_gap_preserved' if timing_failed else 'deferred_until_edit' if transcription_receipt.get('status') == 'deferred_until_edit' else 'word_timing_available', 'timing_error': transcription_receipt.get('error', '') if timing_failed else ''}
            if semantic_recognition_path is not None:
                deferred_semantic[relative] = (semantic_recognition_path, float(semantic_recognition.get('duration_seconds', 0.0)), relative, semantic_preparation)
        else:
            semantic_review = {'schema_version': SEMANTIC_ASR_SCHEMA_VERSION, 'policy_version': SEMANTIC_ASR_POLICY_VERSION, 'status': 'no_speech_activity' if activity_review.get('status') in {'no_speech_activity', 'ambient_audio_possible'} else 'skipped' if metadata['has_audio'] else 'no_audio', 'role': 'restaurant_semantic_second_pass', 'timing_authority': False, 'audio_stage': 'original_speed_before_timeline_playback_rate'}
        indexed[relative] = {'relative_path': relative, 'bytes': video.stat().st_size, 'modified_ns': video.stat().st_mtime_ns, **metadata, 'speech_activity_review': activity_review, 'speech_processing_decision': speech_decision, 'transcription_cache_identity': transcription_cache_identity({'relative_path': relative, 'bytes': video.stat().st_size, 'modified_ns': video.stat().st_mtime_ns, 'duration_us': metadata['duration_us']}, model=required_model, vocabulary=[whisper_hotwords] if whisper_hotwords else []), 'transcript': ' '.join((row['text'] for row in segments_payload)), 'segments': segments_payload, 'REDACTED_1957': transcription_receipt, 'semantic_transcription_review': semantic_review, 'speech_locator_review': {'schema_version': INDEX_SCHEMA_VERSION, 'review_method': 'asr_vad_provisional', 'human_listened': False, 'user_listening_required_at_acceptance': True, 'guard_ms': args.speech_guard_ms, 'segments': locator_rows}, 'speech_cleanup_review': plan_speech_edit([{**row, 'file': relative} for row in segments_payload], human_reviewed=False)}
        apply_semantic_timing_view(indexed[relative])
        run_metrics['sources_prepared'] += 1
        save(index_path, current_index_payload())
        print(f'[{position}/{len(files)}REDACTED_9273{video.name}', flush=True)
    deferred_requests = list(deferred_semantic.values())
    for batch_index, total_deferred_batches, batch, reviews, _ in completed_semantic_batches(deferred_requests, batch_size=args.semantic_batch_size, max_parallel_batches=args.max_parallel_semantic_batches, out_dir=out_dir, keywords=semantic_keywords, python_executable=args.fun_asr_python, model_dir=args.fun_asr_model_dir, timeout_seconds=args.semantic_timeout_seconds, batch_prefix='deferred'):
        batch_runtime = next((review.get('runtime', {}) for review in reviews.values() if isinstance(review, dict) and isinstance(review.get('runtime'), dict) and review['runtime']), {})
        run_metrics['resource_queue_seconds'] += float(batch_runtime.get('resource_queue_seconds', 0.0))
        run_metrics['model_compute_seconds'] += float(batch_runtime.get('model_compute_seconds', 0.0))
        for relative, review in reviews.items():
            runtime = review.get('runtime', {})
            requested_chunks = int(runtime.get('source_chunk_requests', 0))
            run_metrics['fun_asr_sources'] += int(requested_chunks > 0)
            run_metrics['fun_asr_chunk_requests'] += requested_chunks
            run_metrics['fun_asr_chunk_cache_hits'] += int(runtime.get('source_chunk_cache_hits', 0))
            indexed[relative]['semantic_transcription_review'] = review
            apply_semantic_timing_view(indexed[relative])
        save(index_path, current_index_payload())
        print(f'REDACTED_9274{batch_index}/{total_deferred_batches}REDACTED_9275{len(batch)}REDACTED_9276', flush=True)
    materials = [indexed[key] for key in sorted(indexed)]
    if args.derive_visual_classification:
        visual_classification = classify_indexed_materials(root, materials, timeout_seconds=args.machine_progress_timeout_seconds)
        for material in materials:
            source_id = str(material.get('relative_path', '')).replace('\\', '/')
            classification = visual_classification.get('sources', {}).get(source_id)
            if isinstance(classification, dict):
                material['visual_classification'] = classification
        run_metrics['visual_classifier_frames'] = int(visual_classification.get('frame_count', 0))
        run_metrics['visual_classifier_new_classifications'] = int(visual_classification.get('new_classification_count', 0))
    else:
        run_metrics['visual_classifier_frames'] = 0
        run_metrics['visual_classifier_new_classifications'] = 0
    if args.prepare_prestory_roughcuts and (not args.skip_prestory_roughcuts):
        proxy_report = prepare_prestory_roughcuts(root, materials, out_dir / 'REDACTED_3564')
        run_metrics['new_proxies'] = len(proxy_report.get('proxy_rendered', []))
    payload = {**current_index_payload(), 'materials': materials, 'prestory_roughcut_count': sum((1 for item in materials if item.get('prestory_roughcut', {}).get('status') == 'ready')), 'story_viewing_ready': not speech_only and bool(materials) and all((item.get('prestory_roughcut', {}).get('status') == 'ready' for item in materials)), 'run_metrics': run_metrics}
    payload.pop('contact_sheets', None)
    save(index_path, payload)
if __name__ == '__main__':
    main()
