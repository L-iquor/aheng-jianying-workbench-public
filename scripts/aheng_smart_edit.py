from __future__ import annotations
'REDACTED_5232'
import argparse
from contextlib import contextmanager
from collections import Counter, defaultdict
import copy
import gc
import hashlib
from difflib import SequenceMatcher
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
from typing import Any, Callable
try:
    from scripts.aheng_runtime import HEAVY_ASR_THREADS, heavy_asr_lease, process_memory_bytes
    from scripts.aheng_time import seconds_to_us
    from scripts.aheng_program_model import MEDIA_BOUNDARY_TOLERANCE_US
except ImportError:
    from aheng_runtime import HEAVY_ASR_THREADS, heavy_asr_lease, process_memory_bytes
    from aheng_time import seconds_to_us
    from aheng_program_model import MEDIA_BOUNDARY_TOLERANCE_US
FINAL_VOICE_PCM_RESAMPLING = ('REDACTED_5233', 'REDACTED_5234')
_LOCAL_ALIGNMENT_MODELS: dict[str, Any] = {}
_LOCAL_ALIGNMENT_MEMORY: dict[str, tuple[int, int]] = {}
_LOCAL_ALIGNMENT_LOCKS: dict[str, Any] = {}
UNAMBIGUOUS_FILLERS = frozenset({'REDACTED_5235', 'REDACTED_5236', 'REDACTED_5237', 'um', 'uh', 'er'})
CONTEXT_FILLERS = frozenset({'REDACTED_5238', 'REDACTED_5239', 'REDACTED_5240', 'REDACTED_5241', 'REDACTED_5242', 'REDACTED_5243', 'REDACTED_5244', 'REDACTED_5245'})
PROTECTED_VOCAL_MARKERS = frozenset({'REDACTED_5246', 'REDACTED_5247', 'REDACTED_5248', 'REDACTED_5249', 'REDACTED_5250', 'REDACTED_5251', 'REDACTED_5252', 'REDACTED_5253', 'REDACTED_5254', 'laugh', 'sigh', 'gasp'})
PRODUCTION_DIRECTION_MARKERS = frozenset({'REDACTED_5255', 'REDACTED_5256', 'REDACTED_5257', 'REDACTED_5258', 'REDACTED_4226', 'REDACTED_5259', 'REDACTED_5260', 'REDACTED_5261', 'REDACTED_5262', 'REDACTED_5263', 'REDACTED_5264', 'REDACTED_5265', 'REDACTED_5266', 'REDACTED_5267', 'REDACTED_5268', 'cut', 'action', 'take2', 'taketwo'})
_STRONG_LEADING_DIRECTION_PATTERN = re.compile('REDACTED_5269', flags=re.IGNORECASE)
_NUMBERED_TAKE_LEADING_DIRECTION_PATTERN = re.compile('REDACTED_5270', flags=re.IGNORECASE)
_AMBIGUOUS_LEADING_WALK_PATTERN = re.compile('REDACTED_5271')
_POST_DIRECTION_LOW_RISK_FILLER_PATTERN = re.compile('REDACTED_5272')
PAUSE_PROFILE_NAMES = ('reiyo', 'natural_dialogue', 'aggressive', 'balanced', 'sentimental', 'documentary')
MIN_ENERGY_SEPARATION_DB = 7.5
HOOK_MARKERS = ('REDACTED_5273', 'REDACTED_5274', 'REDACTED_5275', 'REDACTED_5276', 'REDACTED_5277', 'REDACTED_5278', 'REDACTED_5279', 'REDACTED_5280', 'REDACTED_5281', 'REDACTED_5282')
POSITION_MAPPING_VERSION = 'stable_character_identity_source_range_v16'
POSITION_MAPPING_BASIS = 'equal_character_only_word_positions_v1'
LEGACY_ORIGINAL_ONSET_PREROLL_US = 100000
ORIGINAL_ONSET_PREROLL_US = 100000
ORIGINAL_ONSET_CONTRACT_VERSION = 17
ORIGINAL_ONSET_LOCATOR_VERSION = 'local_faster_whisper_body_vad_onset_v9'
MATERIALIZED_ORIGINAL_ONSET_AUDIT_VERSION = 7
PAUSE_CLEANUP_CONTRACT_VERSION = 9
SOURCE_ALIGNMENT_QUALITY_VERSION = 1
SOURCE_ALIGNMENT_MIN_MEDIAN_PROBABILITY = 0.05
SOURCE_ALIGNMENT_CONFIDENT_WORD_PROBABILITY = 0.1
SOURCE_ALIGNMENT_MIN_CONFIDENT_WORD_FRACTION = 0.4
SOURCE_ALIGNMENT_MIN_POSITIVE_DURATION_FRACTION = 0.6

def _is_short_reaction_text(text: str) -> bool:
    normalized = re.sub('REDACTED_5283', '', text).casefold()
    if not normalized or len(normalized) > 5:
        return False
    if normalized in PROTECTED_VOCAL_MARKERS:
        return True
    return bool(re.fullmatch('REDACTED_5284', normalized))

def protected_original_onset_start(word_start_us: int, available_start_us: int, excluded_end_us: int=0) -> int:
    start = max(available_start_us, excluded_end_us, word_start_us - ORIGINAL_ONSET_PREROLL_US)
    if start > word_start_us:
        raise SmartEditError('REDACTED_5285')
    return start

def original_onset_boundary_mode(user_quote: str) -> str | None:
    text = re.sub('REDACTED_111', '', str(user_quote)).replace('REDACTED_5286', '0.1').replace('REDACTED_5287', '0.1')
    if re.search('REDACTED_5288', text, re.IGNORECASE) and re.search('REDACTED_5289', text) and re.search('REDACTED_5290', text):
        return 'effective_speech_start'
    if re.search('REDACTED_5291', text, re.IGNORECASE) and re.search('REDACTED_5292', text):
        return 'effective_speech_start'
    return None

def original_onset_preroll_target(onset: dict[str, Any] | None=None) -> int:
    onset = onset if isinstance(onset, dict) else {}
    stored = onset.get('preroll_us')
    if type(stored) is int and stored >= 0:
        return stored
    version = onset.get('contract_version')
    if type(version) is int and version < ORIGINAL_ONSET_CONTRACT_VERSION:
        return LEGACY_ORIGINAL_ONSET_PREROLL_US
    return ORIGINAL_ONSET_PREROLL_US

class SmartEditError(ValueError):
    pass

class RetainedOnsetUnavailable(SmartEditError):
    pass

def _alignment_characters(text: str) -> list[tuple[int, str]]:
    return [(index, character.casefold()) for index, character in enumerate(text) if re.match('REDACTED_5293', character, flags=re.UNICODE)]

def _character_to_word_indexes(event_id: str, current_text: str, words: list[dict[str, Any]], *, tts_phonetic_equivalence: bool=False) -> list[int | None]:
    timing_characters: list[tuple[int, str]] = []
    for word_index, word in enumerate(words):
        if not isinstance(word, dict):
            continue
        start_us = int(word.get('source_start_us', -1))
        end_us = int(word.get('source_end_us', -1))
        if start_us < 0 or end_us < start_us:
            continue
        timing_characters.extend(((word_index, character) for _offset, character in _alignment_characters(str(word.get('text', '')))))
    current_characters = _alignment_characters(current_text)
    if not timing_characters or not current_characters:
        raise SmartEditError(f'{event_id}REDACTED_5294')
    timing_values = [row[1] for row in timing_characters]
    current_values = [row[1] for row in current_characters]
    if tts_phonetic_equivalence and timing_values != current_values:
        from pypinyin import Style, lazy_pinyin

        def pronunciation(values: list[str]) -> list[str]:
            syllables = lazy_pinyin(''.join(values), style=Style.TONE3, neutral_tone_with_five=True, errors=lambda value: list(value))
            if len(syllables) != len(values):
                return values
            numbers = set('REDACTED_5295')
            return ['REDACTED_5297' + syllable if re.fullmatch('REDACTED_5296', value) and value not in numbers else 'REDACTED_5298' + value for value, syllable in zip(values, syllables, strict=True)]
        timing_pronunciation = pronunciation(timing_values)
        current_pronunciation = pronunciation(current_values)
        if len(timing_values) == len(current_values) and timing_pronunciation == current_pronunciation:
            timing_values, current_values = (timing_pronunciation, current_pronunciation)
    matcher = SequenceMatcher(None, timing_values, current_values, autojunk=False)
    if matcher.ratio() < 0.35:
        raise SmartEditError(f'{event_id}REDACTED_5299')
    current_to_timing_character: dict[int, int] = {}
    for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes():
        if tag != 'equal':
            continue
        for new_index in range(new_start, new_end):
            old_index = old_start + (new_index - new_start)
            word_index = timing_characters[old_index][0]
            word = words[word_index]
            if int(word['source_end_us']) > int(word['source_start_us']):
                current_to_timing_character[new_index] = old_index
    used_timing_characters = set(current_to_timing_character.values())
    unmatched_current: dict[str, list[int]] = defaultdict(list)
    unused_timing: dict[str, list[int]] = defaultdict(list)
    for index, value in enumerate(current_values):
        if index not in current_to_timing_character:
            unmatched_current[value].append(index)
    for index, (_word_index, value) in enumerate(timing_characters):
        if index not in used_timing_characters:
            unused_timing[value].append(index)
    for value, current_indexes in unmatched_current.items():
        timing_indexes = unused_timing.get(value, [])
        if len(current_indexes) != 1 or len(timing_indexes) != 1 or current_values.count(value) != 1 or (sum((character == value for _word, character in timing_characters)) != 1):
            continue
        timing_index = timing_indexes[0]
        word_index = timing_characters[timing_index][0]
        word = words[word_index]
        if int(word['source_end_us']) > int(word['source_start_us']):
            current_to_timing_character[current_indexes[0]] = timing_index
    indexes = [timing_characters[current_to_timing_character[index]][0] if index in current_to_timing_character else None for index in range(len(current_characters))]
    return indexes

def _full_character_audio_map(event_id: str, current_text: str, words: list[dict[str, Any]], *, tts_phonetic_equivalence: bool=False) -> list[dict[str, Any]]:
    current_characters = _alignment_characters(current_text)
    mapped_word_indexes = _character_to_word_indexes(event_id, current_text, words, tts_phonetic_equivalence=tts_phonetic_equivalence)
    positions_by_word: dict[int, list[int]] = defaultdict(list)
    for character_index, word_index in enumerate(mapped_word_indexes):
        if word_index is None:
            continue
        positions_by_word[word_index].append(character_index)
    ordinal_by_character = {character_index: ordinal for word_indexes in positions_by_word.values() for ordinal, character_index in enumerate(word_indexes)}
    rows: list[dict[str, Any]] = []
    for character_index, ((raw_index, character), word_index) in enumerate(zip(current_characters, mapped_word_indexes, strict=True)):
        if word_index is None:
            continue
        word = words[word_index]
        word_start_us = int(word['source_start_us'])
        word_end_us = int(word['source_end_us'])
        assigned_positions = positions_by_word[word_index]
        ordinal = ordinal_by_character[character_index]
        assigned_count = len(assigned_positions)
        next_raw_index = current_characters[character_index + 1][0] if character_index + 1 < len(current_characters) else len(current_text)
        rows.append({'transcript_character_start': raw_index, 'transcript_character_end': next_raw_index, 'character': current_text[raw_index:next_raw_index], 'word_index': word_index, 'source_start_us': word_start_us + round((word_end_us - word_start_us) * ordinal / assigned_count), 'source_end_us': word_start_us + round((word_end_us - word_start_us) * (ordinal + 1) / assigned_count), 'position_precision': 'interpolated_within_word', 'timing_authority': False})
    return rows

def _positions_within_semantic_input(event: dict[str, Any], positions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ranges = event.get('semantic_binding', {}).get('source_ranges', [])
    ranges = [row for row in ranges if isinstance(row, dict) and isinstance(row.get('source_start_us'), int) and isinstance(row.get('source_end_us'), int)]
    if not ranges:
        return positions
    try:
        chunks = _event_alignment_chunks(event, min((row['source_start_us'] for row in ranges)), max((row['source_end_us'] for row in ranges)))
    except SmartEditError:
        return positions
    bounds = []
    cursor = 0
    for chunk in chunks:
        end = cursor + len(chunk['text'])
        audio_start, audio_end = (chunk['source_start_us'], chunk['source_end_us'])
        if bounds and cursor == bounds[-1][1] and (audio_start <= bounds[-1][3]):
            left, _right, prior_start, prior_end = bounds[-1]
            bounds[-1] = (left, end, min(prior_start, audio_start), max(prior_end, audio_end))
        else:
            bounds.append((cursor, end, audio_start, audio_end))
        cursor = end
    projected = []
    for row in positions:
        character_start = int(row['transcript_character_start'])
        for left, right, audio_start, audio_end in bounds:
            if not left <= character_start < right:
                continue
            source_start = max(int(row['source_start_us']), int(audio_start))
            source_end = min(int(row['source_end_us']), int(audio_end))
            if source_end > source_start:
                clipped = copy.deepcopy(row)
                clipped['source_start_us'] = source_start
                clipped['source_end_us'] = source_end
                projected.append(clipped)
            break
    return projected

def reuse_existing_word_positions(event: dict[str, Any], mapping: dict[str, Any]) -> dict[str, Any]:
    try:
        existing = _full_character_audio_map(str(event.get('source_event_id', '')), str(event.get('text', '')), event['word_timing']) if event.get('word_timing') else []
    except SmartEditError:
        existing = []
    existing = _positions_within_semantic_input(event, existing)
    incoming = _positions_within_semantic_input(event, mapping.get('character_map', []))
    binding = event.get('semantic_binding', {})
    reference = binding.get('event_text_reference', {})
    locator = event.get('source_range', {})
    complete_start, complete_end = dialogue_audio_bounds(event)
    corrected_full_window = reference.get('mode') == 'human_verified_event_text' and reference.get('text') == event.get('text') and (binding.get('text') != event.get('text')) and (complete_start < int(locator.get('source_start_us', complete_start)) or complete_end > int(locator.get('source_end_us', complete_end)))
    if corrected_full_window and incoming:
        existing, incoming = (incoming, existing)
    combined = {row['transcript_character_start']: copy.deepcopy(row) for row in existing}
    for row in incoming:
        start = int(row['transcript_character_start'])
        if start in combined:
            continue
        before = [item for item in existing if item['transcript_character_end'] <= start]
        after = [item for item in existing if item['transcript_character_start'] >= row['transcript_character_end']]
        if before and int(row['source_start_us']) < int(before[-1]['source_end_us']) or (after and int(row['source_end_us']) > int(after[0]['source_start_us'])):
            continue
        combined[start] = copy.deepcopy(row)
    projected = copy.deepcopy(mapping)
    projected['character_map'] = [combined[key] for key in sorted(combined)]
    for unit in projected.get('units', []):
        rows = [row for row in projected['character_map'] if unit['transcript_character_start'] <= row['transcript_character_start'] < unit['transcript_character_end']]
        if rows:
            unit.update({'source_start_us': min((row['source_start_us'] for row in rows)), 'source_end_us': max((row['source_end_us'] for row in rows)), 'alignment_method': 'existing_word_positions_with_local_gap_fill', 'position_precision': 'word_aligned_character_interpolation'})
        else:
            unit.pop('source_start_us', None)
            unit.pop('source_end_us', None)
            unit.update({'alignment_method': 'unmapped_text_context', 'position_precision': 'none'})
    projected['alignment_method'] = 'existing_faster_whisper_word_timing' if mapping.get('alignment_method') == 'existing_faster_whisper_word_timing' else 'existing_word_positions_with_local_gap_fill'
    projected['position_precision'] = 'continuous_range_boundary_words' if any(('source_start_us' not in row for row in projected.get('units', []))) else 'word_aligned_character_interpolation'
    return projected

def full_event_alignment_inputs_match(saved: dict[str, Any], current: dict[str, Any]) -> bool:

    def source_identity(value: dict[str, Any]) -> Any:
        return value.get('source_file', value.get('source'))

    def compatible_mapping_version(previous: Any, requested: Any) -> bool:
        return previous == requested or (previous == 'stable_character_identity_source_range_v12' and requested == 'stable_character_identity_source_range_v13') or (previous in {'stable_character_identity_source_range_v12', 'stable_character_identity_source_range_v13', 'stable_character_identity_source_range_v14'} and requested == 'stable_character_identity_source_range_v15' and (current.get('text') == current.get('semantic_binding', {}).get('text')) and (dialogue_audio_bounds(current) == (current.get('source_range', {}).get('source_start_us'), current.get('source_range', {}).get('source_end_us'))))

    def semantic_identity(value: Any) -> Any:
        if not isinstance(value, dict):
            return value
        identity = {key: copy.deepcopy(item) for key, item in value.items() if key != 'position_basis'}
        if identity.get('schema_version') in {2, 3, 4}:
            identity['schema_version'] = 4
            reference = identity.get('event_text_reference')
            if isinstance(reference, dict):
                reference.pop('projection_basis', None)
                reference.pop('projection_confidence', None)
        return identity
    return isinstance(saved, dict) and isinstance(current, dict) and compatible_mapping_version(saved.get('mapping_version'), current.get('mapping_version')) and (saved.get('mapping_basis') == current.get('mapping_basis')) and (source_identity(saved) == source_identity(current)) and (saved.get('text') == current.get('text')) and (saved.get('source_range') == current.get('source_range')) and (semantic_identity(saved.get('semantic_binding')) == semantic_identity(current.get('semantic_binding'))) and (saved.get('full_event_alignment_model') == current.get('full_event_alignment_model'))

def build_dialogue_text_units(dialogue_registry: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for event in dialogue_registry:
        event_id = str(event.get('source_event_id', '')).strip()
        current_text = str(event.get('text', ''))
        characters = _alignment_characters(current_text)
        if not event_id or not current_text or (not characters):
            raise SmartEditError('REDACTED_5300')
        position_basis = event.get('semantic_binding', {}).get('position_basis', {})
        groups = [(index, index + 1) for index in range(len(characters))]
        units: list[dict[str, Any]] = []
        raw_cursor = 0
        for _character_start, character_end in groups:
            next_raw_index = characters[character_end][0] if character_end < len(characters) else len(current_text)
            units.append({'unit_id': f'{event_id}REDACTED_5301{raw_cursor:05d}-{next_raw_index:05d}', 'source_event_id': event_id, 'text': current_text[raw_cursor:next_raw_index], 'transcript_character_start': raw_cursor, 'transcript_character_end': next_raw_index, 'alignment_method': 'stable_transcript_character', 'position_precision': str(position_basis.get('precision', 'none'))})
            raw_cursor = next_raw_index
        if ''.join((str(unit['text']) for unit in units)) != current_text:
            raise SmartEditError(f'{event_id}REDACTED_5302')
        result[event_id] = units
    return result

def _resolve_source_file(package_root: Path, source_id: str) -> Path:
    direct = (package_root / source_id).resolve()
    if direct.is_file():
        return direct
    matches = sorted((path.resolve() for path in package_root.rglob(Path(source_id).name) if path.is_file()))
    if len(matches) != 1:
        raise SmartEditError(f'REDACTED_5303{source_id}')
    return matches[0]

def resolve_local_timing_model(model_name: str='medium') -> str:
    root = Path(__file__).resolve().parents[1]
    config = json.loads((root / 'config' / 'aheng_production.json').read_text(encoding='utf-8-sig'))
    configured = config.get('timing_model_paths', {}).get(model_name)
    if configured is None:
        return model_name
    path = Path(str(configured)).expanduser()
    path = (root / path).resolve() if not path.is_absolute() else path.resolve()
    missing = [name for name in ('config.json', 'model.bin', 'tokenizer.json', 'vocabulary.txt') if not (path / name).is_file() or (path / name).stat().st_size == 0]
    if missing:
        raise SmartEditError(f'REDACTED_5304{path}REDACTED_5305{missing}REDACTED_5306')
    return str(path)

@contextmanager
def local_timing_model_lease(label: str, model_name: str='medium', *, timeout_seconds: float=1200.0):
    model_path = resolve_local_timing_model(model_name)
    lock = _LOCAL_ALIGNMENT_LOCKS.setdefault(model_path, threading.RLock())
    if not lock.acquire(timeout=timeout_seconds):
        raise RuntimeError(f'{label}REDACTED_5307{timeout_seconds:g}REDACTED_5308')
    try:
        retained = _LOCAL_ALIGNMENT_MEMORY.get(model_path, (0, 0)) if model_path in _LOCAL_ALIGNMENT_MODELS else (0, 0)
        with heavy_asr_lease(label, timeout_seconds=timeout_seconds, retained_memory=retained) as lease:
            before = process_memory_bytes()
            try:
                yield lease
            finally:
                after = process_memory_bytes()
                if before is not None and after is not None and (model_path in _LOCAL_ALIGNMENT_MODELS):
                    _LOCAL_ALIGNMENT_MEMORY[model_path] = tuple((max(0, retained[index] + after[index] - before[index]) for index in range(2)))
    finally:
        lock.release()

def get_local_timing_model(model_name: str='medium') -> Any:
    from faster_whisper import WhisperModel
    model_path = resolve_local_timing_model(model_name)
    model = _LOCAL_ALIGNMENT_MODELS.get(model_path)
    if model is None:
        model = WhisperModel(model_path, device='cpu', compute_type='int8', local_files_only=True, cpu_threads=HEAVY_ASR_THREADS, num_workers=1)
        _LOCAL_ALIGNMENT_MODELS[model_path] = model
    return model

def _trim_current_process_working_set() -> bool:
    if os.name != 'nt':
        return False
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        empty_working_set = ctypes.windll.psapi.EmptyWorkingSet
        empty_working_set.argtypes = [ctypes.c_void_p]
        empty_working_set.restype = ctypes.c_int
        return bool(empty_working_set(kernel32.GetCurrentProcess()))
    except (AttributeError, OSError, ctypes.ArgumentError):
        return False

def release_local_timing_model(model_name: str='medium', *, timeout_seconds: float=120.0) -> bool:
    if not _LOCAL_ALIGNMENT_MODELS:
        return False
    model_path = resolve_local_timing_model(model_name)
    lock = _LOCAL_ALIGNMENT_LOCKS.setdefault(model_path, threading.RLock())
    if not lock.acquire(timeout=timeout_seconds):
        raise RuntimeError(f'REDACTED_5309{model_name}REDACTED_5307{timeout_seconds:g}REDACTED_5308')
    try:
        model = _LOCAL_ALIGNMENT_MODELS.pop(model_path, None)
        _LOCAL_ALIGNMENT_MEMORY.pop(model_path, None)
        released = model is not None
        if model is not None:
            native_model = getattr(model, 'model', None)
            unload = getattr(native_model, 'unload_model', None)
            if callable(unload):
                unload()
            del native_model
            del model
        gc.collect()
        _trim_current_process_working_set()
        return released
    finally:
        lock.release()

def dialogue_audio_bounds(event: dict[str, Any]) -> tuple[int, int]:
    event_id = str(event.get('source_event_id', '')).strip()
    source_range = event.get('source_range')
    if not isinstance(source_range, dict):
        raise SmartEditError(f'{event_id}REDACTED_5310')
    start_us = int(source_range.get('source_start_us', -1))
    end_us = int(source_range.get('source_end_us', -1))
    current_text = str(event.get('text', ''))
    semantic_binding = event.get('semantic_binding', {})
    position = semantic_binding.get('position_basis', {}) if isinstance(semantic_binding, dict) else {}
    locator_range = semantic_binding.get('locator_range', {}) if isinstance(semantic_binding, dict) else {}
    event_reference = semantic_binding.get('event_text_reference', {}) if isinstance(semantic_binding, dict) else {}
    retained = position.get('retained_source_range', {})
    if position.get('method') in {'user_retained_source_start', 'complete_successful_source'} and position.get('retained_text') == current_text and (retained == source_range):
        return (start_us, end_us)
    semantic_ranges = semantic_binding.get('source_ranges', []) if isinstance(semantic_binding, dict) else []
    semantic_text = str(semantic_binding.get('text') or (semantic_binding.get('event_text_reference', {}).get('text', '') if isinstance(semantic_binding.get('event_text_reference'), dict) else ''))
    valid_semantic_ranges = [row for row in semantic_ranges if isinstance(row, dict) and int(row.get('source_start_us', -1)) >= 0 and (int(row.get('source_end_us', -1)) > int(row.get('source_start_us', -1)))]
    complete_chunk_text = ''.join((str(row.get('text', '')) for row in valid_semantic_ranges))
    corrected_complete_event = isinstance(event_reference, dict) and event_reference.get('mode') == 'human_verified_event_text' and (current_text == str(event_reference.get('text', ''))) and bool(semantic_text) and (_normalized(complete_chunk_text) == _normalized(semantic_text))
    if (current_text == semantic_text or corrected_complete_event) and valid_semantic_ranges and (_normalized(complete_chunk_text) == _normalized(current_text) or corrected_complete_event):
        start_us = min((int(row['source_start_us']) for row in valid_semantic_ranges))
        end_us = max((int(row['source_end_us']) for row in valid_semantic_ranges))
    if start_us < 0 or end_us <= start_us:
        raise SmartEditError(f'{event_id}REDACTED_5311')
    return (start_us, end_us)

def _event_alignment_chunks(event: dict[str, Any], start_us: int, end_us: int) -> list[dict[str, Any]]:
    event_id = str(event.get('source_event_id', ''))
    current_text = str(event.get('text', ''))
    characters = [(index, character) for index, folded in _alignment_characters(current_text) for character in folded]
    rows = [row for row in event.get('semantic_binding', {}).get('source_ranges', []) if isinstance(row, dict) and int(row.get('source_start_us', -1)) < end_us and (int(row.get('source_end_us', -1)) > start_us) and (int(row.get('source_start_us', -1)) >= 0) and (int(row.get('source_end_us', -1)) > int(row.get('source_start_us', -1)))]
    context_texts = [_normalized(str(row.get('text', ''))) for row in rows]
    context = ''.join(context_texts)
    target = _normalized(current_text)
    offset = context.find(target) if target else -1
    reference = target
    if offset < 0 or context.find(target, offset + 1) >= 0:
        binding = event.get('semantic_binding', {})
        event_reference = binding.get('event_text_reference', {}) if isinstance(binding, dict) else {}
        if not (isinstance(event_reference, dict) and event_reference.get('mode') == 'human_verified_event_text' and (str(event_reference.get('text', '')) == current_text)):
            raise SmartEditError(f'{event_id}REDACTED_5312')
        position_basis = binding.get('position_basis', {})
        correction = event.get('transcription_correction', {})
        candidates = [position_basis.get('reference_text', '') if isinstance(position_basis, dict) else '', correction.get('original_text', '') if isinstance(correction, dict) else '', binding.get('text', '')]
        reference = next((value for value in (_normalized(str(item)) for item in candidates) if value and context.find(value) >= 0 and (context.find(value, context.find(value) + 1) < 0)), '')
        if not reference:
            raise SmartEditError(f'{event_id}REDACTED_5312')
        offset = context.find(reference)
    boundaries = [0]
    cursor = 0
    for text in context_texts:
        left = max(cursor, offset)
        right = min(cursor + len(text), offset + len(reference))
        if left < right:
            boundaries.extend((left - offset, right - offset))
        cursor += len(text)
    boundaries.append(len(reference))
    boundaries = sorted(set(boundaries))
    mapped_boundaries: dict[int, int] = {}
    ambiguous_boundaries: set[int] = set()

    def record_boundary(source_index: int, target_index: int) -> None:
        if source_index not in boundaries:
            return
        previous = mapped_boundaries.get(source_index)
        if previous is not None and previous != target_index:
            ambiguous_boundaries.add(source_index)
        else:
            mapped_boundaries[source_index] = target_index
    for tag, source_left, source_right, target_left, target_right in SequenceMatcher(None, reference, target, autojunk=False).get_opcodes():
        if tag == 'equal':
            for boundary in boundaries:
                if source_left <= boundary <= source_right:
                    record_boundary(boundary, target_left + boundary - source_left)
        elif tag in {'replace', 'delete'}:
            record_boundary(source_left, target_left)
            record_boundary(source_right, target_right)
        else:
            record_boundary(source_left, target_left)
            record_boundary(source_right, target_right)
    if ambiguous_boundaries or any((boundary not in mapped_boundaries for boundary in boundaries)):
        raise SmartEditError(f'{event_id}REDACTED_5313')
    if list(mapped_boundaries.values()) != sorted(mapped_boundaries.values()):
        raise SmartEditError(f'{event_id}REDACTED_5314')
    chunks = []
    cursor = 0
    for row, text in zip(rows, context_texts, strict=True):
        left = max(cursor, offset)
        right = min(cursor + len(text), offset + len(reference))
        if left < right:
            first = mapped_boundaries[left - offset]
            last = mapped_boundaries[right - offset]
            if first == last:
                cursor += len(text)
                continue
            raw_start = 0 if first == 0 else characters[first][0]
            raw_end = characters[last][0] if last < len(characters) else len(current_text)
            if raw_start < raw_end:
                chunks.append({'source_start_us': max(start_us, int(row['source_start_us'])), 'source_end_us': min(end_us, int(row['source_end_us'])), 'text': current_text[raw_start:raw_end]})
        cursor += len(text)
    if ''.join((row['text'] for row in chunks)) != current_text:
        raise SmartEditError(f'{event_id}REDACTED_5315')
    return chunks

def _has_discontinuous_semantic_alignment(event: dict[str, Any], start_us: int, end_us: int) -> bool:
    rows = [row for row in event.get('semantic_binding', {}).get('source_ranges', []) if isinstance(row, dict) and int(row.get('source_start_us', -1)) < end_us and (int(row.get('source_end_us', -1)) > start_us) and (int(row.get('source_start_us', -1)) >= 0) and (int(row.get('source_end_us', -1)) > int(row.get('source_start_us', -1)))]
    return any((int(right['source_start_us']) - int(left['source_end_us']) >= 300000 for left, right in zip(rows, rows[1:])))

def _source_alignment_evidence_path(package_root: Path, identity: dict[str, Any]) -> Path:
    key = hashlib.sha256(json.dumps(identity, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()
    return package_root / 'REDACTED_1301' / 'REDACTED_2077' / 'REDACTED_5316' / f'{key}REDACTED_454'

def source_alignment_acoustic_quality(evidence: dict[str, Any]) -> dict[str, Any]:
    rows = [word for chunk in evidence.get('chunks', []) if isinstance(chunk, dict) for word in chunk.get('words', []) if isinstance(word, dict) and _alignment_characters(str(word.get('word', '')))]
    probabilities: list[float] = []
    positive_duration = 0
    for word in rows:
        probability = word.get('probability')
        if isinstance(probability, bool) or not isinstance(probability, (int, float)):
            continue
        probabilities.append(float(probability))
        try:
            positive_duration += float(word.get('end', 0)) > float(word.get('start', 0))
        except (TypeError, ValueError):
            pass
    ordered = sorted(probabilities)
    median = 0.0 if not ordered else ordered[len(ordered) // 2] if len(ordered) % 2 else (ordered[len(ordered) // 2 - 1] + ordered[len(ordered) // 2]) / 2
    confident_fraction = sum((value >= SOURCE_ALIGNMENT_CONFIDENT_WORD_PROBABILITY for value in probabilities)) / len(probabilities) if probabilities else 0.0
    positive_fraction = positive_duration / len(rows) if rows else 0.0
    passed = bool(evidence.get('complete') is True and len(probabilities) == len(rows) and rows and (median >= SOURCE_ALIGNMENT_MIN_MEDIAN_PROBABILITY) and (confident_fraction >= SOURCE_ALIGNMENT_MIN_CONFIDENT_WORD_FRACTION) and (positive_fraction >= SOURCE_ALIGNMENT_MIN_POSITIVE_DURATION_FRACTION))
    return {'version': SOURCE_ALIGNMENT_QUALITY_VERSION, 'passed': passed, 'word_count': len(rows), 'probability_count': len(probabilities), 'median_probability': median, 'confident_word_fraction': confident_fraction, 'positive_duration_fraction': positive_fraction}

def _source_alignment_identities(package_root: Path, event: dict[str, Any]) -> tuple[Path, int, int, dict[str, Any], dict[str, Any]]:
    source = _resolve_source_file(package_root, str(event.get('source_id', '')))
    start_us, end_us = dialogue_audio_bounds(event)
    source_stat = source.stat()
    identity = {'version': 1, 'model': 'medium', 'source': {'path': str(source), 'bytes': source_stat.st_size, 'modified_ns': source_stat.st_mtime_ns}, 'text': str(event.get('text', '')), 'source_start_us': start_us, 'source_end_us': end_us, 'semantic_source_ranges': event.get('semantic_binding', {}).get('source_ranges', [])}
    if _has_discontinuous_semantic_alignment(event, start_us, end_us):
        identity['alignment_partition'] = 'semantic_discontinuities_v1'
    legacy_identity = copy.deepcopy(identity)
    identity['alignment_text_policy'] = 'spoken_characters_v1'
    return (source, start_us, end_us, legacy_identity, identity)

def _source_alignment_parent_context(package_root: Path, event: dict[str, Any]) -> dict[str, Any] | None:
    index_path = package_root / 'REDACTED_1301' / 'REDACTED_1954' / 'material_index.json'
    if not index_path.is_file():
        return None
    reference = event.get('semantic_binding', {}).get('event_text_reference', {})
    left, right = (reference.get('transcript_character_start'), reference.get('transcript_character_end'))
    if type(left) is not int or type(right) is not int:
        return None
    source = _resolve_source_file(package_root, str(event.get('source_id', '')))
    stat = source.stat()
    indexed = json.loads(index_path.read_text(encoding='utf-8-sig'))
    try:
        from scripts.aheng_prestory_roughcut import source_alignment_event, take_structure_review
    except ImportError:
        from aheng_prestory_roughcut import source_alignment_event, take_structure_review
    for item in indexed.get('materials', []):
        if str(item.get('relative_path', '')).replace('\\', '/').casefold() != str(event.get('source_id', '')).replace('\\', '/').casefold():
            continue
        if item.get('bytes') != stat.st_size or item.get('modified_ns') != stat.st_mtime_ns:
            raise SmartEditError('REDACTED_5317')
        review = item.get('semantic_transcription_review', {})
        text = str(review.get('transcript', ''))
        current_text = str(event.get('text', ''))
        if not (0 <= left < right <= len(text) and text[left:right] == reference.get('text')):
            return None
        offset = int(event.get('effective_text_character_start', 0))
        left += offset
        if text[left:right] != current_text or review.get('status') != 'accepted':
            return None
        takes = take_structure_review(item) or {}
        successful_takes = [take for take in takes.get('takes', []) if take.get('status') == 'successful' and type(take.get('body_character_start')) is int and (take['body_character_start'] <= left < right <= take['transcript_character_end'])]
        if not successful_takes:
            return None
        parent = source_alignment_event(item)
        _, start, end, legacy, identity = _source_alignment_identities(package_root, parent)
        child_start, child_end = dialogue_audio_bounds(event)
        if not start <= child_start < child_end <= end:
            return None
        return {'event': parent, 'start_us': start, 'end_us': end, 'identities': (identity, legacy), 'character_start': left, 'character_end': right, 'complete_successful_take': any((take['body_character_start'] == left and take['transcript_character_end'] == right for take in successful_takes))}
    return None

def complete_selected_successful_event_range(package_root: Path, event: dict[str, Any], selected_ids: list[str]) -> dict[str, int] | None:
    if not selected_ids:
        return None
    units = build_dialogue_text_units([event]).get(str(event.get('source_event_id', '')), [])
    expected = [str(unit.get('unit_id', '')) for unit in units]
    if not expected or isinstance(event.get('original_prefix_exclusion'), dict):
        return None
    if selected_ids != expected:
        try:
            materials = json.loads((package_root / 'REDACTED_1297' / 'materials.json').read_text(encoding='utf-8-sig'))
            try:
                from scripts.aheng_prestory_roughcut import take_structure_review
            except ImportError:
                from aheng_prestory_roughcut import take_structure_review
        except (OSError, ValueError, TypeError):
            return None
        source_id = str(event.get('source_id', '')).replace('\\', '/').casefold()
        material = next((row for row in materials.get('materials', []) if isinstance(row, dict) and str(row.get('file', row.get('relative_path', ''))).replace('\\', '/').casefold() == source_id), None)
        review = None
        if isinstance(material, dict):
            direct_review = material.get('contextual_take_review')
            review = direct_review if isinstance(direct_review, dict) else take_structure_review(material)
        event_text = str(event.get('text', ''))
        semantic_ranges = event.get('semantic_binding', {}).get('source_ranges', [])
        for take in (review or {}).get('takes', []):
            if not isinstance(take, dict) or take.get('status') != 'successful':
                continue
            body_start = take.get('body_character_start')
            take_end = take.get('transcript_character_end')
            if type(body_start) is not int or type(take_end) is not int:
                continue
            if not 0 <= body_start < take_end <= len(event_text):
                continue
            take_units: list[dict[str, Any]] = []
            valid = True
            for unit in units:
                unit_start = unit.get('transcript_character_start')
                unit_end = unit.get('transcript_character_end')
                if type(unit_start) is not int or type(unit_end) is not int:
                    valid = False
                    break
                if unit_end <= body_start or unit_start >= take_end:
                    continue
                if unit_start < body_start and event_text[unit_start:body_start].strip() or (unit_end > take_end and event_text[take_end:unit_end].strip()):
                    valid = False
                    break
                take_units.append(unit)
            if not valid or selected_ids != [str(unit.get('unit_id', '')) for unit in take_units]:
                continue
            selected_text = ''.join((str(unit.get('text', '')) for unit in take_units))
            take_text = event_text[body_start:take_end]
            if selected_text.strip() != take_text.strip():
                continue
            physical = next((row for row in semantic_ranges if isinstance(row, dict) and str(row.get('text', '')).strip() == take_text.strip()), None)
            if not isinstance(physical, dict):
                continue
            try:
                start_us = int(physical['source_start_us'])
                end_us = int(physical['source_end_us'])
            except (KeyError, TypeError, ValueError):
                continue
            if 0 <= start_us < end_us:
                return {'source_start_us': start_us, 'source_end_us': end_us}
        return None
    correction = event.get('transcription_correction')
    event_text = str(event.get('text', ''))
    if isinstance(correction, dict) and correction.get('take_status') == 'successful' and (int(correction.get('character_start', -1)) == 0) and (int(correction.get('character_end', -1)) == len(event_text)) and (str(correction.get('corrected_text', '')) == event_text) and isinstance(correction.get('authorization'), dict) and (correction['authorization'].get('take_status') == 'successful'):
        start_us, end_us = dialogue_audio_bounds(event)
        return {'source_start_us': start_us, 'source_end_us': end_us}
    context = _source_alignment_parent_context(package_root, event)
    if context is None or context.get('complete_successful_take') is not True:
        return None
    start_us, end_us = dialogue_audio_bounds(event)
    return {'source_start_us': start_us, 'source_end_us': end_us}

def _saved_parent_source_alignment(package_root: Path, event: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None, Path | None]:
    context = _source_alignment_parent_context(package_root, event)
    if context is not None:
        for identity in context['identities']:
            path = _source_alignment_evidence_path(package_root, identity)
            if path.is_file():
                evidence = json.loads(path.read_text(encoding='utf-8-sig'))
                if evidence.get('identity') == identity:
                    return (context, evidence, path)
    return (context, None, None)

def _saved_parent_word_positions(package_root: Path, event: dict[str, Any]) -> list[dict[str, Any]] | None:
    context, evidence, _path = _saved_parent_source_alignment(package_root, event)
    if evidence is None:
        return None
    words = _source_alignment_words(evidence, str(event.get('source_event_id', '')), context['start_us'], context['end_us'])
    source_chars = _alignment_characters(context['event']['text'])
    if ''.join((c for _, c in source_chars)) != ''.join((c for word in words for _, c in _alignment_characters(word['text']))):
        return None
    selected = []
    cursor = 0
    start, end = dialogue_audio_bounds(event)
    for word in words:
        count = len(_alignment_characters(word['text']))
        positions = source_chars[cursor:cursor + count]
        cursor += count
        if not positions:
            continue
        overlaps = any((context['character_start'] <= p < context['character_end'] for p, _ in positions))
        if overlaps:
            if not all((context['character_start'] <= p < context['character_end'] for p, _ in positions)):
                return None
            if not start <= word['source_start_us'] <= word['source_end_us'] <= end:
                continue
            selected.append(copy.deepcopy(word))
    selected_text = _normalized(''.join((word['text'] for word in selected)))
    event_text = _normalized(str(event.get('text', '')))
    if not selected_text or selected_text not in event_text or event_text.count(selected_text) != 1:
        return None
    return selected

def saved_source_alignment_quality(package_root: Path, event: dict[str, Any]) -> dict[str, Any]:
    _source, start_us, end_us, legacy_identity, identity = _source_alignment_identities(package_root, event)
    for candidate_identity in (identity, legacy_identity):
        path = _source_alignment_evidence_path(package_root, candidate_identity)
        if not path.is_file():
            continue
        evidence = json.loads(path.read_text(encoding='utf-8-sig'))
        if evidence.get('identity') != candidate_identity:
            continue
        quality = source_alignment_acoustic_quality(evidence)
        if quality['passed']:
            _source_alignment_words(evidence, str(event.get('source_event_id', '')), start_us, end_us)
            return {**quality, 'path': str(path.resolve())}
        return {**quality, 'path': str(path.resolve())}
    context, evidence, path = _saved_parent_source_alignment(package_root, event)
    if evidence is not None:
        quality = source_alignment_acoustic_quality(evidence)
        if quality['passed']:
            _source_alignment_words(evidence, str(event.get('source_event_id', '')), context['start_us'], context['end_us'])
        return {**quality, 'path': str(path.resolve()), 'scope': 'current_source_successful_excerpt'}
    return {'version': SOURCE_ALIGNMENT_QUALITY_VERSION, 'passed': False, 'status': 'missing', 'selected_text_localization_pending': context is not None}

def saved_pause_word_segments(package_root: Path, event: dict[str, Any]) -> list[dict[str, Any]]:
    quality = saved_source_alignment_quality(package_root, event)
    if not quality.get('passed'):
        return []
    evidence = json.loads(Path(quality['path']).read_text(encoding='utf-8-sig'))
    identity = evidence['identity']
    words = _source_alignment_words(evidence, str(event.get('source_event_id', '')), identity['source_start_us'], identity['source_end_us'])
    return [{'words': [{'word': w['text'], 'start': w['source_start_us'] / 1000000.0, 'end': w['source_end_us'] / 1000000.0} for w in words]}]

def _source_alignment_words(evidence: dict[str, Any], event_id: str, start_us: int, end_us: int) -> list[dict[str, Any]]:
    quality = source_alignment_acoustic_quality(evidence)
    if quality['word_count'] == 0:
        raise SmartEditError(f'{event_id}REDACTED_5318')
    if not quality['passed']:
        raise SmartEditError(f"{event_id}REDACTED_5319{quality['median_probability']:.4f}REDACTED_5320{quality['confident_word_fraction']:.3f}REDACTED_5321{quality['positive_duration_fraction']:.3f}")
    words: list[dict[str, Any]] = []
    for chunk in evidence['chunks']:
        offset_us = chunk['input']['alignment_start_us']
        for word in chunk['words']:
            if not _alignment_characters(str(word['word'])):
                continue
            try:
                word_start_us = offset_us + seconds_to_us(word['start'])
                word_end_us = offset_us + seconds_to_us(word['end'])
            except (KeyError, TypeError, ValueError) as exc:
                raise SmartEditError(f'{event_id}REDACTED_5322{exc}') from exc
            if word_start_us < start_us - MEDIA_BOUNDARY_TOLERANCE_US or word_end_us < word_start_us or word_end_us > end_us + MEDIA_BOUNDARY_TOLERANCE_US:
                raise SmartEditError(f"{event_id}REDACTED_5323{word['word']!r}REDACTED_5324")
            words.append({'text': str(word['word']), 'source_start_us': min(end_us, max(start_us, word_start_us)), 'source_end_us': min(end_us, max(start_us, word_end_us))})
    if not words:
        raise RetainedOnsetUnavailable(f'{event_id}REDACTED_5318')
    return words

def _local_audio_word_timing(package_root: Path, event: dict[str, Any], *, saved_words_usable: Callable[[list[dict[str, Any]]], bool] | None=None) -> list[dict[str, Any]]:
    event_id = str(event.get('source_event_id', '')).strip()
    source, start_us, end_us, legacy_identity, identity = _source_alignment_identities(package_root, event)
    current_text = str(event.get('text', ''))
    model_name = 'medium'
    source_stat = source.stat()
    source_identity = {'path': str(source), 'bytes': source_stat.st_size, 'modified_ns': source_stat.st_mtime_ns}
    discontinuous_semantic_alignment = 'alignment_partition' in identity
    legacy_path = _source_alignment_evidence_path(package_root, legacy_identity)
    evidence_path = _source_alignment_evidence_path(package_root, identity)
    evidence = json.loads(evidence_path.read_text(encoding='utf-8-sig')) if evidence_path.is_file() else {}
    if evidence.get('identity') != identity:
        evidence = {'identity': identity, 'chunks': [], 'complete': False}
    if evidence.get('complete') is True:
        return _source_alignment_words(evidence, event_id, start_us, end_us)
    legacy = json.loads(legacy_path.read_text(encoding='utf-8-sig')) if legacy_path.is_file() else {}
    if legacy.get('identity') == legacy_identity and legacy.get('complete') is True:
        saved_words = _source_alignment_words(legacy, event_id, start_us, end_us)
        if saved_words_usable is None or saved_words_usable(saved_words):
            return saved_words
    parent_words = _saved_parent_word_positions(package_root, event)
    if parent_words is not None and (saved_words_usable is None or saved_words_usable(parent_words)):
        return parent_words

    def remember() -> None:
        stat = source.stat()
        if stat.st_size != source_identity['bytes'] or stat.st_mtime_ns != source_identity['modified_ns']:
            raise SmartEditError(f'{event_id}REDACTED_5325')
        try:
            from scripts.aheng_stage_contracts import write_json_batch
        except ImportError:
            from aheng_stage_contracts import write_json_batch
        write_json_batch({evidence_path: evidence}, allowed_root=evidence_path.parent)
    try:
        from faster_whisper import WhisperModel
        from faster_whisper.audio import decode_audio, pad_or_trim
        from faster_whisper.tokenizer import Tokenizer
    except ImportError as exc:
        raise SmartEditError(f'{event_id}REDACTED_5326') from exc
    with tempfile.TemporaryDirectory(prefix='REDACTED_5327') as directory:
        audio_path = Path(directory) / 'selected.wav'
        command = ['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_1021', 'REDACTED_1013', f'{start_us / 1000000:.6f}', 'REDACTED_1056', f'{(end_us - start_us) / 1000000:.6f}', 'REDACTED_1015', str(source), 'REDACTED_1071', 'REDACTED_1072', '1', 'REDACTED_1064', '16000', 'REDACTED_1063', 'pcm_s16le', str(audio_path)]
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
        if completed.returncode != 0 or not audio_path.is_file():
            raise SmartEditError(f'{event_id}REDACTED_5328{completed.stderr.strip()}')
        try:
            with local_timing_model_lease(f'REDACTED_5329{event_id}', model_name):
                model = get_local_timing_model(model_name)
                tokenizer = Tokenizer(model.hf_tokenizer, model.model.is_multilingual, task='transcribe', language='zh')
                complete_tokens = tokenizer.encode(re.sub('REDACTED_5330', '', current_text))
                if end_us - start_us <= 30000000 and len(complete_tokens) + len(tokenizer.sot_sequence) + 1 < model.max_length and (not discontinuous_semantic_alignment):
                    chunks = [{'source_start_us': start_us, 'source_end_us': end_us, 'text': current_text}]
                else:
                    chunks = _event_alignment_chunks(event, start_us, end_us)
                waveform = decode_audio(str(audio_path), sampling_rate=16000)
                for chunk_index, chunk in enumerate(chunks):
                    chunk_start = int(chunk['source_start_us'])
                    chunk_end = int(chunk['source_end_us'])
                    tokens = tokenizer.encode(re.sub('REDACTED_5330', '', str(chunk.get('text', ''))))
                    if not tokens:
                        continue
                    if chunk_end - chunk_start > 30000000 or len(tokens) + len(tokenizer.sot_sequence) + 1 >= model.max_length:
                        raise SmartEditError(f'{event_id}REDACTED_5331')
                    padding_us = min(1000000, (30000000 - (chunk_end - chunk_start)) // 2)
                    alignment_start = max(start_us, chunk_start - padding_us)
                    alignment_end = min(end_us, chunk_end + padding_us)
                    chunk_input = {'alignment_start_us': alignment_start, 'alignment_end_us': alignment_end, 'text': str(chunk.get('text', '')), 'tokens': tokens}
                    if chunk_index < len(evidence['chunks']):
                        if evidence['chunks'][chunk_index]['input'] != chunk_input:
                            raise SmartEditError(f'{event_id}REDACTED_5332')
                        continue
                    samples = waveform[round((alignment_start - start_us) * 16000 / 1000000):round((alignment_end - start_us) * 16000 / 1000000)]
                    features = model.feature_extractor(samples)
                    frame_count = min(features.shape[-1], model.feature_extractor.nb_max_frames)
                    alignment = model.find_alignment(tokenizer, [tokens], model.encode(pad_or_trim(features)), [frame_count])[0]
                    evidence['chunks'].append({'input': chunk_input, 'words': alignment})
                    evidence['complete'] = chunk_index == len(chunks) - 1
                    remember()
            if not evidence['complete']:
                evidence['complete'] = True
                remember()
        except Exception as exc:
            raise SmartEditError(f'{event_id}REDACTED_5333{exc}') from exc
    return _source_alignment_words(evidence, event_id, start_us, end_us)

def _repeated_leading_filler_vad_is_consistent(target_characters: list[str], *, match_mode: str, target_match_start: int, estimated_start_us: int, recognized_word_start_us: int, recognized_word_end_us: int, vad_onset_us: int | None, speech_segments: list[dict[str, Any]]) -> bool:
    if len(target_characters) < 2 or target_characters[0] != target_characters[1] or target_characters[0] not in CONTEXT_FILLERS | UNAMBIGUOUS_FILLERS or (match_mode != 'nearby_retained_first_character') or (target_match_start != 0) or (not isinstance(vad_onset_us, int)) or (not estimated_start_us <= vad_onset_us < recognized_word_start_us) or (recognized_word_start_us - vad_onset_us > 1500000):
        return False
    first_segment = next((segment for segment in speech_segments if int(segment.get('source_start_us', -1)) == vad_onset_us and int(segment.get('source_end_us', -1)) > vad_onset_us and (int(segment['source_end_us']) < recognized_word_start_us)), None)
    if first_segment is None:
        return False
    return any((int(segment.get('source_start_us', -1)) < recognized_word_end_us and int(segment.get('source_end_us', -1)) > recognized_word_start_us and (int(segment.get('source_start_us', -1)) > int(first_segment['source_end_us'])) for segment in speech_segments))

def locate_explicit_original_onset(package_root: Path, event: dict[str, Any], onset_edit: dict[str, Any], *, estimated_start_us: int) -> dict[str, Any]:
    event_start_us, _event_end_us = dialogue_audio_bounds(event)
    source_range = event.get('source_range', {})
    physical_start_us = int(source_range.get('source_start_us', -1)) if isinstance(source_range, dict) else -1
    if estimated_start_us == physical_start_us and physical_start_us >= 0 and (physical_start_us < event_start_us):
        estimated_start_us = event_start_us
    source = _resolve_source_file(package_root, str(event.get('source_id', '')))
    stat = source.stat()
    identity = {'method': 'REDACTED_5334', 'locator_version': ORIGINAL_ONSET_LOCATOR_VERSION, 'model_path': str(resolve_local_timing_model('medium')), 'source': {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}, 'text': event.get('text', ''), 'source_range': dialogue_audio_bounds(event), 'character_start': int(onset_edit['transcript_character_start']), 'boundary_mode': onset_edit.get('boundary_mode', 'retained_text_start'), 'estimated_start_us': estimated_start_us}
    path = _source_alignment_evidence_path(package_root, identity)
    if path.is_file():
        saved = json.loads(path.read_text(encoding='utf-8-sig'))
        if saved.get('error'):
            raise SmartEditError(saved['error'])
        return saved['result']
    try:
        result = _recognize_explicit_original_onset(package_root, event, onset_edit, estimated_start_us=estimated_start_us)
    except SmartEditError as exc:
        _reiyo_pause_write(path, {'input': identity, 'error': str(exc)})
        raise
    _reiyo_pause_write(path, {'input': identity, 'result': result})
    return result

def locate_registered_effective_speech_onset(package_root: Path, event: dict[str, Any], onset_edit: dict[str, Any]) -> dict[str, Any] | None:
    if onset_edit.get('boundary_mode') != 'effective_speech_start' or int(onset_edit.get('transcript_character_start', -1)) != 0:
        return None
    index_path = package_root / 'REDACTED_1301' / 'REDACTED_1954' / 'material_index.json'
    if not index_path.is_file():
        return None
    payload = json.loads(index_path.read_text(encoding='utf-8-sig'))
    source = _resolve_source_file(package_root, str(event.get('source_id', '')))
    relative = source.relative_to(package_root).as_posix().casefold()
    item = next((row for row in payload.get('materials', []) if isinstance(row, dict) and str(row.get('relative_path', '')).replace('\\', '/').casefold() == relative), None)
    if not isinstance(item, dict):
        return None
    review = item.get('speech_activity_review', {})
    identity = review.get('source_identity', {}) if isinstance(review, dict) else {}
    stat = source.stat()
    current_identity = {'path': str(source.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
    if any((identity.get(key) != value for key, value in current_identity.items())):
        return None
    if review.get('status') != 'speech_possible':
        return None
    contract = review.get('vad_contract', {})
    guard_ms = contract.get('guard_ms') if isinstance(contract, dict) else None
    if type(guard_ms) is not int or guard_ms <= 0:
        return None
    event_start_us, event_end_us = dialogue_audio_bounds(event)
    time_map = review.get('time_map', [])
    mapping = next((row for row in time_map if isinstance(row, dict) and type(row.get('source_start_us')) is int and (type(row.get('source_end_us')) is int) and (int(row['source_end_us']) > event_start_us) and (int(row['source_start_us']) < event_end_us)), None)
    if mapping is None:
        return None
    guarded_start_us = int(mapping['source_start_us'])
    source_audio_start_us = identity.get('source_audio_start_us')
    if type(source_audio_start_us) is not int or guarded_start_us <= source_audio_start_us:
        return None
    effective_start_us = guarded_start_us + guard_ms * 1000
    if not event_start_us <= effective_start_us < min(event_end_us, int(mapping['source_end_us'])):
        return None
    return {'locator_version': ORIGINAL_ONSET_LOCATOR_VERSION, 'retained_word_start_us': effective_start_us, 'matched_body_phrase': '', 'matched_body_target_offset': 0, 'match_mode': 'user_requested_effective_speech_index_vad_onset', 'REDACTED_5335': '', 'REDACTED_5336': None, 'vad_refined_onset_us': effective_start_us, 'guarded_vad_source_range': {'source_start_us': guarded_start_us, 'source_end_us': int(mapping['source_end_us'])}, 'material_index': str(index_path.resolve()), 'source_identity': current_identity, 'transcript_character_start': 0, 'position_precision': 'material_index_silero_vad_effective_start', 'timing_authority': True}

def _recognize_explicit_original_onset(package_root: Path, event: dict[str, Any], onset_edit: dict[str, Any], *, estimated_start_us: int) -> dict[str, Any]:
    event_id = str(event.get('source_event_id', '')).strip()
    full_text = str(event.get('text', ''))
    character_start = int(onset_edit.get('transcript_character_start', -1))
    target_characters = [character for raw_index, character in _alignment_characters(full_text) if raw_index >= character_start]
    if character_start < 0 or len(target_characters) < 4:
        raise SmartEditError(f'{event_id}REDACTED_5337')
    event_start_us, event_end_us = dialogue_audio_bounds(event)
    if not event_start_us <= estimated_start_us < event_end_us:
        raise SmartEditError(f'{event_id}REDACTED_5338')
    window_start_us = max(event_start_us, estimated_start_us - 3000000)
    window_end_us = min(event_end_us, estimated_start_us + 8000000)
    source = _resolve_source_file(package_root, str(event.get('source_id', '')))
    source_stat = source.stat()
    raw_identity = {'method': 'REDACTED_5339', 'model_path': str(resolve_local_timing_model('medium')), 'source': {'path': str(source), 'bytes': source_stat.st_size, 'modified_ns': source_stat.st_mtime_ns}, 'window_source_start_us': window_start_us, 'window_source_end_us': window_end_us, 'parameters': {'language': 'zh', 'vad_filter': True, 'beam_size': 5, 'min_silence_duration_ms': 120, 'speech_pad_ms': 0, 'condition_on_previous_text': False, 'word_timestamps': True}}
    raw_path = _source_alignment_evidence_path(package_root, raw_identity)
    saved_raw = json.loads(raw_path.read_text(encoding='utf-8-sig')) if raw_path.is_file() else {}
    if saved_raw.get('input') == raw_identity:
        words = saved_raw['words']
        speech_segments = saved_raw['speech_segments']
    else:
        with tempfile.TemporaryDirectory(prefix='REDACTED_5340') as directory:
            audio_path = Path(directory) / 'onset.wav'
            command = ['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_1021', 'REDACTED_1013', f'{window_start_us / 1000000:.6f}', 'REDACTED_1056', f'{(window_end_us - window_start_us) / 1000000:.6f}', 'REDACTED_1015', str(source), 'REDACTED_1071', 'REDACTED_1072', '1', 'REDACTED_1064', '16000', 'REDACTED_1063', 'pcm_s16le', str(audio_path)]
            completed = subprocess.run(command, capture_output=True, text=True, check=False)
            if completed.returncode != 0 or not audio_path.is_file():
                raise SmartEditError(f'{event_id}REDACTED_5341{completed.stderr.strip()}')
            try:
                from faster_whisper.audio import decode_audio
                from faster_whisper.vad import VadOptions, get_speech_timestamps
                with local_timing_model_lease(f'REDACTED_5342{event_id}'):
                    model = get_local_timing_model('medium')
                    segments, _info = model.transcribe(str(audio_path), language='zh', vad_filter=True, beam_size=5, vad_parameters={'min_silence_duration_ms': 120, 'speech_pad_ms': 0}, condition_on_previous_text=False, word_timestamps=True)
                    segments = list(segments)
                    waveform = decode_audio(str(audio_path), sampling_rate=16000)
                    speech_segments = [{'source_start_us': window_start_us + round(int(row['start']) * 1000000 / 16000), 'source_end_us': window_start_us + round(int(row['end']) * 1000000 / 16000)} for row in get_speech_timestamps(waveform, VadOptions(min_silence_duration_ms=120, speech_pad_ms=0), sampling_rate=16000)]
            except Exception as exc:
                raise SmartEditError(f'{event_id}REDACTED_5343{exc}') from exc
        words: list[dict[str, Any]] = []
        for segment in segments:
            for word in segment.words or []:
                if word.start is None or word.end is None or word.end <= word.start:
                    continue
                text = str(word.word)
                if not _alignment_characters(text):
                    continue
                words.append({'text': text, 'source_start_us': window_start_us + seconds_to_us(word.start), 'source_end_us': window_start_us + seconds_to_us(word.end)})
        _reiyo_pause_write(raw_path, {'input': raw_identity, 'words': words, 'speech_segments': speech_segments})
    if not words:
        raise SmartEditError(f'{event_id}REDACTED_5344')
    vad_onset_us = None
    effective_speech_start = onset_edit.get('boundary_mode') == 'effective_speech_start' and int(onset_edit.get('transcript_character_start', -1)) == 0
    corrected_onset_pending = event.get('semantic_binding', {}).get('position_basis', {}).get('method') == 'human_verified_text_onset_pending'
    containing_index = next((index for index, segment in enumerate(speech_segments) if int(segment['source_start_us']) <= estimated_start_us < int(segment['source_end_us'])), None)
    if effective_speech_start:
        first_effective_segment = next((segment for segment in speech_segments if int(segment['source_end_us']) > estimated_start_us and int(segment['source_start_us']) <= estimated_start_us + 1500000), None)
        if first_effective_segment is None:
            raise SmartEditError(f'{event_id}REDACTED_5345')
        vad_onset_us = int(first_effective_segment['source_start_us'])
    elif (character_start > 0 or corrected_onset_pending) and containing_index is not None and (containing_index + 1 < len(speech_segments)):
        containing = speech_segments[containing_index]
        following = speech_segments[containing_index + 1]
        gap_us = int(following['source_start_us']) - int(containing['source_end_us'])
        if estimated_start_us - int(containing['source_start_us']) >= 150000 and gap_us >= 60000 and (int(following['source_start_us']) <= estimated_start_us + 1500000):
            vad_onset_us = int(following['source_start_us'])
    elif (character_start > 0 or corrected_onset_pending) and containing_index is None:
        nearby = [segment for segment in speech_segments if estimated_start_us - 100000 <= int(segment['source_start_us']) <= estimated_start_us + 1500000]
        following = nearby[0] if nearby else None
        if corrected_onset_pending and len(nearby) >= 2:
            first, second = (nearby[0], nearby[1])
            first_duration = int(first['source_end_us']) - int(first['source_start_us'])
            gap_us = int(second['source_start_us']) - int(first['source_end_us'])
            if first_duration <= 500000 and gap_us >= 60000:
                following = second
        if following is not None:
            vad_onset_us = int(following['source_start_us'])
    recognized_characters: list[tuple[int, str]] = []
    for word_index, word in enumerate(words):
        recognized_characters.extend(((word_index, character) for _raw_index, character in _alignment_characters(str(word['text']))))
    haystack = ''.join((character for _word_index, character in recognized_characters))
    match_start = -1
    matched_text = ''
    match_mode = 'exact_body_prefix'
    target_match_start = 0
    for length in range(min(16, len(target_characters)), 3, -1):
        needle = ''.join(target_characters[:length])
        hits = [index for index in range(0, len(haystack) - len(needle) + 1) if haystack[index:index + len(needle)] == needle]
        if len(hits) == 1:
            match_start = hits[0]
            matched_text = needle
            break
    if match_start < 0:
        max_anchor_offset = min(8, len(target_characters) - 4)
        for offset in range(1, max_anchor_offset + 1):
            for length in range(min(16, len(target_characters) - offset), 3, -1):
                needle = ''.join(target_characters[offset:offset + length])
                hits = [index for index in range(0, len(haystack) - len(needle) + 1) if haystack[index:index + len(needle)] == needle]
                if len(hits) == 1:
                    target_match_start = offset
                    match_start = hits[0]
                    matched_text = needle
                    match_mode = 'unique_downstream_body_anchor'
                    break
            if match_start >= 0:
                break
    if match_start < 0:
        retained_first_character = target_characters[0]
        candidates = []
        for candidate_index, word in enumerate(words):
            normalized_word = ''.join((character for _raw_index, character in _alignment_characters(str(word['text']))))
            word_start_us = int(word['source_start_us'])
            if retained_first_character in normalized_word and estimated_start_us - 1500000 <= word_start_us <= estimated_start_us + 2000000:
                candidates.append((abs(word_start_us - estimated_start_us), candidate_index))
        if candidates:
            candidates.sort()
            word_index = candidates[0][1]
            matched_text = target_characters[0]
            match_mode = 'nearby_retained_first_character'
        elif vad_onset_us is not None:
            word_index = min(range(len(words)), key=lambda index: min(abs(int(words[index]['source_start_us']) - vad_onset_us), abs(int(words[index]['source_end_us']) - vad_onset_us)))
            matched_text = ''
            match_mode = 'vad_after_removed_filler_without_lexical_match'
        else:
            raise SmartEditError(f'{event_id}REDACTED_5346')
    else:
        anchor_word_index = recognized_characters[match_start][0]
        word_index = anchor_word_index
    recognized_onset_word = str(words[word_index]['text'])
    if match_start >= 0 and target_match_start:
        retained_first_character = target_characters[0]
        candidates = []
        for candidate_index, word in enumerate(words[:anchor_word_index + 1]):
            normalized_word = ''.join((character for _raw_index, character in _alignment_characters(str(word['text']))))
            if not normalized_word:
                continue
            if normalized_word in UNAMBIGUOUS_FILLERS or normalized_word in CONTEXT_FILLERS:
                continue
            word_start_us = int(word['source_start_us'])
            if word_start_us < estimated_start_us - 1500000:
                continue
            if word_start_us > estimated_start_us + 2000000:
                continue
            if retained_first_character not in normalized_word:
                continue
            candidates.append((abs(word_start_us - estimated_start_us), candidate_index))
        if not candidates:
            if vad_onset_us is None:
                raise SmartEditError(f'{event_id}REDACTED_5347')
            word_index = min(range(len(words)), key=lambda index: min(abs(int(words[index]['source_start_us']) - vad_onset_us), abs(int(words[index]['source_end_us']) - vad_onset_us)))
            recognized_onset_word = str(words[word_index]['text'])
            match_mode = 'vad_after_removed_filler_with_unique_downstream_anchor'
        else:
            candidates.sort()
            if len(candidates) > 1 and candidates[0][0] == candidates[1][0]:
                raise SmartEditError(f'{event_id}REDACTED_5348')
            word_index = candidates[0][1]
            recognized_onset_word = str(words[word_index]['text'])
    recognized_word_start_us = int(words[word_index]['source_start_us'])
    recognized_word_end_us = int(words[word_index]['source_end_us'])
    retained_word_start_us = recognized_word_start_us
    if corrected_onset_pending and match_mode == 'exact_body_prefix' and (vad_onset_us is not None) and (vad_onset_us < recognized_word_start_us - 300000):
        vad_onset_us = None
        match_mode = 'exact_corrected_body_after_contiguous_shooting_cue'
    if vad_onset_us is not None:
        if effective_speech_start:
            match_mode = 'user_requested_effective_speech_vad_onset'
            retained_word_start_us = vad_onset_us
        else:
            repeated_leading_filler_vad = _repeated_leading_filler_vad_is_consistent(target_characters, match_mode=match_mode, target_match_start=target_match_start, estimated_start_us=estimated_start_us, recognized_word_start_us=recognized_word_start_us, recognized_word_end_us=recognized_word_end_us, vad_onset_us=vad_onset_us, speech_segments=speech_segments)
            if match_mode != 'vad_after_removed_filler_without_lexical_match' and (not repeated_leading_filler_vad) and (not recognized_word_start_us - 300000 <= vad_onset_us <= recognized_word_end_us + 800000):
                raise SmartEditError(f'{event_id}REDACTED_5349{recognized_word_start_us},{recognized_word_end_us}REDACTED_5350{vad_onset_us}REDACTED_5351{match_mode}REDACTED_5352{target_match_start}REDACTED_5353{json.dumps(speech_segments, ensure_ascii=False)}')
            if repeated_leading_filler_vad:
                match_mode = 'repeated_leading_filler_first_vad_burst'
            retained_word_start_us = vad_onset_us
    if abs(retained_word_start_us - estimated_start_us) > 3000000:
        raise SmartEditError(f'{event_id}REDACTED_5354')
    return {'locator_version': ORIGINAL_ONSET_LOCATOR_VERSION, 'retained_word_start_us': retained_word_start_us, 'matched_body_phrase': matched_text, 'matched_body_target_offset': target_match_start, 'match_mode': match_mode, 'REDACTED_5335': recognized_onset_word, 'REDACTED_5336': {'source_start_us': recognized_word_start_us, 'source_end_us': recognized_word_end_us}, 'vad_refined_onset_us': vad_onset_us, 'nearby_vad_speech_segments': [segment for segment in speech_segments if estimated_start_us - 1500000 <= int(segment['source_end_us']) and int(segment['source_start_us']) <= estimated_start_us + 2000000], 'window_source_range': {'source_start_us': window_start_us, 'source_end_us': window_end_us}, 'estimated_start_us': estimated_start_us, 'position_precision': 'local_silero_user_effective_speech_onset' if effective_speech_start else 'local_silero_vad_after_removed_filler' if vad_onset_us is not None else 'REDACTED_5355', 'timing_authority': False}

def _locate_prefix_gap_from_audio(package_root: Path, event: dict[str, Any], *, retained_word_start_us: int) -> dict[str, Any] | None:
    event_id = str(event.get('source_event_id', '')).strip()
    source_range = event.get('source_range')
    if not isinstance(source_range, dict):
        raise SmartEditError(f'{event_id}REDACTED_5356')
    event_start_us = int(source_range.get('source_start_us', -1))
    event_end_us = int(source_range.get('source_end_us', -1))
    if event_start_us < 0 or event_end_us <= event_start_us:
        raise SmartEditError(f'{event_id}REDACTED_5357')
    if not event_start_us <= retained_word_start_us < event_end_us:
        raise SmartEditError(f'{event_id}REDACTED_5358')
    source = _resolve_source_file(package_root, str(event.get('source_id', '')))
    scan_duration_us = min(2500000, event_end_us - event_start_us)
    command = ['ffmpeg', 'REDACTED_1011', 'REDACTED_4146', 'REDACTED_1012', 'info', 'REDACTED_1013', f'{event_start_us / 1000000:.6f}', 'REDACTED_1056', f'{scan_duration_us / 1000000:.6f}', 'REDACTED_1015', str(source), 'REDACTED_1071', 'REDACTED_4147', 'REDACTED_5359', 'REDACTED_1068', 'null', '-']
    completed = subprocess.run(command, capture_output=True, text=True, errors='replace', check=False)
    if completed.returncode != 0:
        raise SmartEditError(f'{event_id}REDACTED_5360{completed.stderr.strip()}')
    frame_pattern = re.compile('REDACTED_5361')
    rms_pattern = re.compile('REDACTED_5362')
    pending_time: float | None = None
    frames: list[tuple[int, float]] = []
    for line in completed.stderr.splitlines():
        frame_match = frame_pattern.search(line)
        if frame_match:
            pending_time = float(frame_match.group(1))
            continue
        rms_match = rms_pattern.search(line)
        if rms_match and pending_time is not None:
            value = -96.0 if rms_match.group(1) == 'REDACTED_5363' else float(rms_match.group(1))
            frames.append((event_start_us + seconds_to_us(pending_time), value))
            pending_time = None
    if len(frames) < 20:
        raise SmartEditError(f'{event_id}REDACTED_5364')
    levels = sorted((value for _time_us, value in frames))
    floor = levels[round((len(levels) - 1) * 0.15)]
    speech = levels[round((len(levels) - 1) * 0.85)]
    if speech - floor < 4.0:
        return None
    threshold = floor + (speech - floor) * 0.45
    low = [value <= threshold for _time_us, value in frames]
    index = 0
    while index < len(low):
        if low[index]:
            index += 1
            continue
        run_start = index
        while index < len(low) and (not low[index]):
            index += 1
        if run_start > 0 and index < len(low) and (index - run_start <= 2):
            low[run_start:index] = [True] * (index - run_start)
    gaps: list[tuple[int, int]] = []
    index = 0
    while index < len(low):
        if not low[index]:
            index += 1
            continue
        start_index = index
        while index < len(low) and low[index]:
            index += 1
        start_us = frames[start_index][0]
        end_us = min(event_start_us + scan_duration_us, frames[index - 1][0] + 10000)
        if start_us >= event_start_us + 200000 and start_us <= event_start_us + 1800000 and (end_us - start_us >= 60000):
            before = [value for time_us, value in frames if start_us - 180000 <= time_us < start_us]
            after = [value for time_us, value in frames if end_us <= time_us < end_us + 180000]
            if before and after and (max(before) > threshold) and (max(after) > threshold):
                gaps.append((start_us, end_us))
    preceding_gaps = [row for row in gaps if row[1] <= retained_word_start_us + 80000 and retained_word_start_us - row[1] <= 400000]
    containing_gaps = [row for row in gaps if row[0] + 80000 <= retained_word_start_us <= row[1] - 80000]
    nearby_gaps = containing_gaps or preceding_gaps
    if not nearby_gaps:
        return None
    excluded_start_us, excluded_end_us = max(nearby_gaps, key=lambda row: (row[1], row[1] - row[0]))
    refined_retained_word_start_us = excluded_end_us if containing_gaps else retained_word_start_us
    return {'excluded_source_end_us': excluded_start_us, 'retained_word_start_us': refined_retained_word_start_us, 'forced_alignment_start_us': retained_word_start_us, 'retained_onset_refined_from_gap': bool(containing_gaps), 'acoustic_gap_source_start_us': excluded_start_us, 'acoustic_gap_source_end_us': excluded_end_us}

def prefix_excluded_audio_end(position: dict[str, Any]) -> int:
    for evidence in reversed(position.get('locator_evidence', [])):
        if isinstance(evidence, dict) and evidence.get('source') == 'saved_audio_acoustic_gap_near_known_word' and isinstance(evidence.get('acoustic_gap_source_start_us'), int):
            return evidence['acoustic_gap_source_start_us']
    return int(position['excluded_source_range']['source_end_us'])

def retained_prefix_position_input(event: dict[str, Any]) -> dict[str, Any]:
    words = event.get('word_timing')
    if not isinstance(words, list) or not words:
        position_basis = event.get('semantic_binding', {}).get('position_basis', {})
        words = position_basis.get('reference_words') if isinstance(position_basis, dict) else None
    return {'mapping_version': POSITION_MAPPING_VERSION, 'prefix_locator_version': 2, 'reference_words': copy.deepcopy(words) if isinstance(words, list) else [], 'timing_model': str(event.get('timing_model') or 'medium').strip(), 'local_audio_context': {key: copy.deepcopy(event.get('semantic_binding', {}).get(key)) for key in ('text', 'event_text_reference', 'source_ranges')}}

def saved_prestory_prefix_confirmation(item: dict[str, Any], event: dict[str, Any]) -> dict[str, Any] | None:
    roughcut = item.get('prestory_roughcut', {})
    prefix = roughcut.get('confirmed_prefix_exclusion', {})
    identity = roughcut.get('source_identity', {})
    text = str(event.get('text', ''))
    leading = leading_production_direction_prefix(text)
    reference = event.get('semantic_binding', {}).get('event_text_reference', {})
    semantic_text = str(item.get('semantic_transcription_review', {}).get('transcript', ''))
    saved_text = roughcut.get('prefix_position', {}).get('input', {}).get('complete_semantic_text')
    at_source_start = reference.get('text') == text and (reference.get('mode') == 'transcript_character_range' and reference.get('transcript_character_start') == 0 or (reference.get('mode') == 'source_context' and reference.get('context_owner') is True))
    if roughcut.get('status') != 'ready' or not leading or (not at_source_start) or (saved_text != semantic_text) or (not semantic_text.startswith(text)) or (prefix.get('classification') != 'leading_production_direction_prefix') or (prefix.get('semantic_prefix') != leading['text']) or any((identity.get(key) != item.get(key) for key in ('relative_path', 'bytes', 'modified_ns'))):
        return None
    return {**leading, 'disposition': 'confirmed_exclude_from_original', 'confirmation_source': 'current_prestory_same_text_occurrence'}

def saved_prestory_prefix_position(item: dict[str, Any], event: dict[str, Any]) -> dict[str, Any] | None:
    roughcut = item.get('prestory_roughcut', {})
    prefix = roughcut.get('confirmed_prefix_exclusion', {})
    identity = roughcut.get('source_identity', {})
    leading = leading_production_direction_prefix(str(event.get('text', '')))
    leading = saved_prestory_prefix_confirmation(item, event) or leading
    if roughcut.get('status') != 'ready' or not isinstance(prefix, dict) or leading is None or (leading.get('disposition') != 'confirmed_exclude_from_original') or (prefix.get('classification') != 'leading_production_direction_prefix') or (_normalized(prefix.get('semantic_prefix', '')) != _normalized(leading['text'])) or any((identity.get(key) != item.get(key) for key in ('relative_path', 'bytes', 'modified_ns'))):
        return None
    start = prefix.get('source_end_us')
    useful = prefix.get('useful_source_start_us')
    event_start_us, event_end_us = dialogue_audio_bounds(event)
    retained = roughcut.get('retained_source_ranges', [])
    if not isinstance(start, int) or not isinstance(useful, int) or (not event_start_us <= start <= useful < event_end_us) or (not retained) or (retained[0].get('source_start_us') != start):
        return None
    return {'retained_word_start_us': useful, 'excluded_source_end_us': start, 'position_precision': 'confirmed_prestory_retained_onset', 'prestory_source_identity': copy.deepcopy(identity)}

def locate_retained_prefix_boundary(package_root: Path, event: dict[str, Any], prefix_exclusion: dict[str, Any], *, preroll_us: int=ORIGINAL_ONSET_PREROLL_US, optional_body_prefix: bool=False) -> dict[str, Any]:
    event_id = str(event.get('source_event_id', '')).strip()
    full_text = str(event.get('text', ''))
    prefix_end = int(prefix_exclusion.get('transcript_character_end', -1))
    retained_text = full_text[prefix_end:].lstrip('REDACTED_1979')
    target = ''.join((character for _index, character in _alignment_characters(retained_text)))[:2]
    source_range = event.get('source_range')
    if not event_id or not target or (not isinstance(source_range, dict)):
        raise SmartEditError(f'{event_id}REDACTED_5365')
    event_start_us, event_end_us = dialogue_audio_bounds(event)
    indexed_boundary = None
    item = original_prefix_position_input(package_root, event)
    if item is not None:
        try:
            from scripts.aheng_prestory_roughcut import confirmed_leading_production_direction_removal
        except ImportError:
            from aheng_prestory_roughcut import confirmed_leading_production_direction_removal
        saved = saved_prestory_prefix_position(item, event)
        candidate = {'useful_source_start_us': saved['retained_word_start_us'], 'source_end_us': saved['excluded_source_end_us']} if saved is not None else confirmed_leading_production_direction_removal(item)
        if isinstance(candidate, dict) and event_start_us <= int(candidate['useful_source_start_us']) < event_end_us:
            indexed_boundary = candidate
    retained_word_start_us: int | None = None
    position_precision = ''
    locator_evidence: list[dict[str, Any]] = []
    locator_invocation_count = 0
    acoustic_scan_invocation_count = 0
    explicit_start = indexed_boundary['useful_source_start_us'] if indexed_boundary is not None else prefix_exclusion.get('retained_word_start_us')
    if isinstance(explicit_start, int) and event_start_us <= explicit_start < event_end_us:
        retained_word_start_us = explicit_start
        position_precision = 'faster_whisper_first_equal_useful_word' if indexed_boundary is not None else str(prefix_exclusion.get('position_precision', 'saved_retained_word_onset'))
        locator_evidence.append({'source': 'material_index_first_equal_useful_word' if indexed_boundary is not None else 'saved_edit_decision', 'source_start_us': explicit_start})
    words = retained_prefix_position_input(event)['reference_words']
    located_prefix_tail_us: int | None = None

    def locate_from_words(candidate_words: list[dict[str, Any]]) -> int | None:
        nonlocal located_prefix_tail_us
        try:
            indexes = _character_to_word_indexes(event_id, full_text, candidate_words)
        except (SmartEditError, KeyError, TypeError, ValueError):
            return None
        aligned_characters = _alignment_characters(full_text)
        first_retained = next((index for index, (raw_index, _character) in enumerate(aligned_characters) if raw_index >= prefix_end), None)
        word_index = indexes[first_retained] if first_retained is not None else None
        if word_index is not None:
            candidate_start_us = int(candidate_words[word_index]['source_start_us'])
            prefix_character_indexes = [index for index, (raw_index, _character) in enumerate(aligned_characters) if raw_index < prefix_end]
            prefix_has_position = any((indexes[index] is not None for index in prefix_character_indexes))
            if any((indexes[index] == word_index for index in prefix_character_indexes)):
                return None
            last_prefix_index = prefix_character_indexes[-1] if prefix_character_indexes else None
            tail_word_index = indexes[last_prefix_index] if last_prefix_index is not None else None
            if tail_word_index is not None:
                tail_us = int(candidate_words[tail_word_index]['source_end_us'])
                if tail_us > candidate_start_us:
                    return None
                located_prefix_tail_us = tail_us
            if candidate_start_us > event_start_us or prefix_has_position:
                return candidate_start_us
        return None
    if retained_word_start_us is None and isinstance(words, list) and words:
        retained_word_start_us = locate_from_words(words)
        if retained_word_start_us is not None:
            position_precision = 'existing_word_onset'
            locator_evidence.append({'source': 'saved_event_word_timing', 'source_start_us': retained_word_start_us})
    excluded_audio_end_us = indexed_boundary['source_end_us'] if indexed_boundary is not None else prefix_exclusion.get('excluded_source_end_us')
    if retained_word_start_us is None:
        located_words = _local_audio_word_timing(package_root, event, saved_words_usable=lambda candidate_words: locate_from_words(candidate_words) is not None)
        locator_invocation_count += 1
        retained_word_start_us = locate_from_words(located_words)
        if retained_word_start_us is None:
            if optional_body_prefix:
                raise RetainedOnsetUnavailable(f'{event_id}REDACTED_5366')
            semantic_estimate_us = None
            try:
                semantic_chunks = _event_alignment_chunks(event, event_start_us, event_end_us)
            except SmartEditError:
                semantic_chunks = []
            raw_cursor = 0
            for semantic_chunk in semantic_chunks:
                if raw_cursor == prefix_end:
                    semantic_estimate_us = int(semantic_chunk['source_start_us'])
                    break
                raw_cursor += len(str(semantic_chunk.get('text', '')))
            if semantic_estimate_us is None:
                raise RetainedOnsetUnavailable(f'{event_id}REDACTED_5367')
            onset = locate_explicit_original_onset(package_root, event, {'transcript_character_start': prefix_end}, estimated_start_us=semantic_estimate_us)
            locator_invocation_count += 1
            retained_word_start_us = int(onset['retained_word_start_us'])
            position_precision = str(onset['position_precision'])
            locator_evidence.append({'source': 'semantic_block_estimated_body_onset_locator', 'semantic_block_source_start_us': semantic_estimate_us, **copy.deepcopy(onset)})
        else:
            position_precision = 'single_event_locator_word_onset'
            locator_evidence.append({'source': 'single_event_locator', 'source_start_us': retained_word_start_us})
    if not isinstance(excluded_audio_end_us, int) and located_prefix_tail_us is not None:
        excluded_audio_end_us = located_prefix_tail_us
        locator_evidence.append({'source': 'same_occurrence_prefix_word_tail', 'excluded_source_end_us': excluded_audio_end_us, 'retained_word_start_us': retained_word_start_us})
    try:
        from scripts.aheng_prestory_roughcut import CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS
    except ImportError:
        from aheng_prestory_roughcut import CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS
    confirmed_take_prefix = prefix_exclusion.get('classification') in CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS
    if not isinstance(excluded_audio_end_us, int) and confirmed_take_prefix:
        excluded_audio_end_us = protected_original_onset_start(retained_word_start_us, event_start_us)
        locator_evidence.append({'source': 'confirmed_body_start_with_onset_preroll', 'source_start_us': excluded_audio_end_us, 'retained_word_start_us': retained_word_start_us})
    if not isinstance(excluded_audio_end_us, int):
        acoustic_boundary = _locate_prefix_gap_from_audio(package_root, event, retained_word_start_us=retained_word_start_us)
        acoustic_scan_invocation_count = 1
        if acoustic_boundary is not None:
            excluded_audio_end_us = int(acoustic_boundary['excluded_source_end_us'])
            retained_word_start_us = int(acoustic_boundary['retained_word_start_us'])
            locator_evidence.append({'source': 'saved_audio_acoustic_gap_near_known_word', **acoustic_boundary})
        else:
            excluded_audio_end_us = protected_original_onset_start(retained_word_start_us, event_start_us)
            locator_evidence.append({'source': 'located_word_onset_without_acoustic_gap', 'source_start_us': excluded_audio_end_us, 'retained_word_start_us': retained_word_start_us})
    if preroll_us != ORIGINAL_ONSET_PREROLL_US:
        raise SmartEditError('REDACTED_5368')
    try:
        protected_start_us = protected_original_onset_start(retained_word_start_us, event_start_us, excluded_audio_end_us if isinstance(excluded_audio_end_us, int) else 0)
    except SmartEditError as exc:
        raise SmartEditError(f'{event_id}: {exc}REDACTED_5369{retained_word_start_us}REDACTED_5370{excluded_audio_end_us}REDACTED_5371{json.dumps(locator_evidence, ensure_ascii=False)}') from exc
    if protected_start_us > retained_word_start_us:
        raise SmartEditError(f'{event_id}REDACTED_5372')
    return {'source_event_id': event_id, 'excluded_transcript_character_start': 0, 'excluded_transcript_character_end': prefix_end, 'excluded_text': full_text[:prefix_end], 'locator_input_source_range': {'source_start_us': event_start_us, 'source_end_us': event_end_us}, 'excluded_source_range': {'source_start_us': event_start_us, 'source_end_us': excluded_audio_end_us}, 'retained_word_start_us': retained_word_start_us, 'retained_source_range': {'source_start_us': protected_start_us, 'source_end_us': event_end_us}, 'preroll_us': preroll_us, 'position_precision': position_precision, 'timing_authority': False, 'semantic_authority': 'fun_asr', 'locator_invocation_count': locator_invocation_count, 'acoustic_scan_invocation_count': acoustic_scan_invocation_count, 'locator_evidence': locator_evidence}

def original_prefix_position_input(package_root: Path, event: dict[str, Any]) -> dict[str, Any] | None:
    if leading_production_direction_prefix(str(event.get('text', ''))) is None:
        return None
    index_path = package_root / 'REDACTED_1301' / 'REDACTED_1954' / 'material_index.json'
    if not index_path.is_file():
        return None
    indexed = json.loads(index_path.read_text(encoding='utf-8-sig'))
    source = _resolve_source_file(package_root, str(event.get('source_id', '')))
    stat = source.stat()
    for item in indexed.get('materials', []):
        if str(item.get('relative_path', '')).replace('\\', '/') == str(event.get('source_id', '')).replace('\\', '/') and item.get('bytes') == stat.st_size and (item.get('modified_ns') == stat.st_mtime_ns) and (_normalized(item.get('semantic_transcription_review', {}).get('transcript', '')) == _normalized(str(event.get('text', ''))) or (event.get('semantic_binding', {}).get('event_text_reference', {}).get('transcript_character_start') == 0 and _normalized(item.get('semantic_transcription_review', {}).get('transcript', '')).startswith(_normalized(str(event.get('text', '')))))):
            return {key: copy.deepcopy(item[key]) for key in ('relative_path', 'bytes', 'modified_ns', 'duration_us', 'semantic_transcription_review', 'segments', 'prestory_roughcut', 'speech_activity_review') if key in item}
    return None

def original_onset_position_units(package_root: Path, event: dict[str, Any]) -> list[dict[str, Any]]:
    positioned_units = None
    cache_path = package_root / 'REDACTED_1301' / 'REDACTED_2077' / 'dialogue-units.json'
    if cache_path.is_file():
        cache = json.loads(cache_path.read_text(encoding='utf-8-sig'))
        source = _resolve_source_file(package_root, str(event.get('source_id', '')))
        stat = source.stat()
        current_input = {'mapping_version': POSITION_MAPPING_VERSION, 'mapping_basis': POSITION_MAPPING_BASIS, 'source_file': {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}, 'text': event.get('text'), 'source_range': event.get('source_range'), 'semantic_binding': event.get('semantic_binding', {}), 'full_event_alignment_model': 'medium'}
        for saved in cache.get('events', []):
            inputs = saved.get('alignment_input', {})
            if cache.get('schema_version') == 4 and saved.get('source_event_id') == event.get('source_event_id') and full_event_alignment_inputs_match(inputs, current_input) and (saved.get('full_event_mapping', {}).get('mapping_basis') == POSITION_MAPPING_BASIS):
                positioned_units = reuse_existing_word_positions(event, saved['full_event_mapping']).get('units', [])
                break
    units = [row for row in positioned_units or event.get('dialogue_units', []) if isinstance(row, dict) and isinstance(row.get('source_start_us'), int)]
    if not units and event.get('word_timing'):
        units = _full_character_audio_map(str(event.get('source_event_id', '')), str(event.get('text', '')), event['word_timing'])
    return units

def _selected_body_reference_onset(event: dict[str, Any], units: list[dict[str, Any]], character_start: int, character_end: int, *, registered_cut_start_us: int | None=None) -> dict[str, Any]:
    event_id = str(event.get('source_event_id', '')).strip()
    full_text = str(event.get('text', ''))
    if not 0 <= character_start < character_end <= len(full_text):
        raise SmartEditError(f'{event_id}REDACTED_5373')
    characters = _alignment_characters(full_text)
    body_indexes = [index for index, (raw_index, _character) in enumerate(characters) if character_start <= raw_index < character_end]
    if not body_indexes:
        raise SmartEditError(f'{event_id}REDACTED_5374')
    first_body_index = body_indexes[0]
    normalized_full = ''.join((character for _raw, character in characters))
    normalized_body = ''.join((characters[index][1] for index in body_indexes))
    uniqueness_probe = normalized_body[:min(16, len(normalized_body))]
    whole_event_selected = character_start == 0 and character_end == len(full_text) and (normalized_body == normalized_full)
    unit_by_character: dict[int, dict[str, Any]] = {}
    for unit in units:
        if not isinstance(unit, dict):
            continue
        raw_start = unit.get('transcript_character_start')
        source_start = unit.get('source_start_us')
        source_end = unit.get('source_end_us')
        if not isinstance(raw_start, int) or not isinstance(source_start, int) or (not isinstance(source_end, int)) or (source_end <= source_start):
            continue
        unit_by_character.setdefault(raw_start, unit)
    first_position = unit_by_character.get(character_start, {})
    exact_registered_cut = registered_cut_start_us is not None and first_position.get('source_start_us') == registered_cut_start_us
    if not uniqueness_probe or (not whole_event_selected and (not exact_registered_cut) and (normalized_full.count(uniqueness_probe) != 1)):
        raise SmartEditError(f'{event_id}REDACTED_5375')
    initial_body = body_indexes[:min(16, len(body_indexes))]
    mapped = [(index, unit_by_character[characters[index][0]]) for index in initial_body if characters[index][0] in unit_by_character]
    minimum_matches = min(4, len(initial_body))
    if minimum_matches >= 3:
        positioned_prefix_matches = 0
        for index in initial_body[:minimum_matches]:
            if characters[index][0] not in unit_by_character:
                break
            positioned_prefix_matches += 1
        if positioned_prefix_matches == minimum_matches - 1:
            minimum_matches -= 1
    monotonic_mapped: list[tuple[int, dict[str, Any]]] = []
    last_source_start = -1
    for item in mapped:
        source_start = int(item[1]['source_start_us'])
        if source_start < last_source_start:
            break
        monotonic_mapped.append(item)
        last_source_start = source_start
    if len(monotonic_mapped) < minimum_matches and (not exact_registered_cut):
        raise SmartEditError(f'{event_id}REDACTED_5376')
    mapped = monotonic_mapped
    first_index, first_unit = mapped[0]
    target_offset = first_index - first_body_index
    if target_offset > 8:
        raise SmartEditError(f'{event_id}REDACTED_5377')
    word_start_us = int(first_unit['source_start_us'])
    reference_words = [row for row in event.get('word_timing', []) if isinstance(row, dict) and isinstance(row.get('source_start_us'), int) and isinstance(row.get('source_end_us'), int) and (int(row['source_end_us']) > int(row['source_start_us']))]
    anchor_word_index = first_unit.get('word_index')
    recognized_run_start_index = anchor_word_index
    if character_start == characters[first_body_index][0] and target_offset > 0 and isinstance(anchor_word_index, int) and (0 <= anchor_word_index < len(reference_words)):
        recognized_run_start_index = anchor_word_index
        recovered_prefix_characters = 0
        while recognized_run_start_index > 0:
            previous = reference_words[recognized_run_start_index - 1]
            current = reference_words[recognized_run_start_index]
            gap_us = int(current['source_start_us']) - int(previous['source_end_us'])
            normalized_previous = ''.join((character for _raw, character in _alignment_characters(str(previous.get('text', '')))))
            if gap_us > 300000 or int(first_unit['source_start_us']) - int(previous['source_start_us']) > 1500000 or normalized_previous in PRODUCTION_DIRECTION_MARKERS or (not normalized_previous) or (recovered_prefix_characters + len(normalized_previous) > target_offset):
                break
            recognized_run_start_index -= 1
            recovered_prefix_characters += len(normalized_previous)
            if recovered_prefix_characters >= target_offset:
                break
        word_start_us = int(reference_words[recognized_run_start_index]['source_start_us'])
    event_start_us, event_end_us = dialogue_audio_bounds(event)
    if not event_start_us <= word_start_us < event_end_us:
        raise SmartEditError(f'{event_id}REDACTED_5378')
    return {'locator_version': ORIGINAL_ONSET_LOCATOR_VERSION, 'retained_word_start_us': word_start_us, 'match_mode': 'registered_edit_exact_first_word' if exact_registered_cut else 'current_text_first_word' if target_offset == 0 else 'unique_downstream_reference_anchor', 'matched_body_target_offset': target_offset, 'matched_body_phrase': uniqueness_probe, 'transcript_character_start': character_start, 'transcript_character_end': character_end, 'reference_anchor_source_start_us': int(first_unit['source_start_us']), 'reference_anchor_word_index': anchor_word_index, 'REDACTED_5379': recognized_run_start_index, 'position_precision': 'current_event_reference_word_onset', 'timing_authority': False}

def protect_original_voice_onsets(package_root: Path, event: dict[str, Any], decision: dict[str, Any], *, positioned_units: list[dict[str, Any]] | None=None) -> dict[str, Any]:
    projected = copy.deepcopy(decision)
    onset_edit = projected.get('original_onset_edit')
    exact_user_preroll = False
    if isinstance(onset_edit, dict):
        user_quote = str(onset_edit.get('user_quote', ''))
        exact_user_preroll = bool(onset_edit.get('boundary_mode') in {'effective_speech_start', 'REDACTED_5380'} and original_onset_boundary_mode(user_quote) == onset_edit.get('boundary_mode'))
    ranges = projected.get('source_ranges', [])
    if not ranges:
        raise SmartEditError('REDACTED_5381')
    units = [row for row in positioned_units or [] if isinstance(row, dict) and isinstance(row.get('source_start_us'), int) and isinstance(row.get('source_end_us'), int)]
    if not units:
        units = original_onset_position_units(package_root, event)
    mappings = projected.get('text_to_source_mapping', [])
    event_start, _event_end = dialogue_audio_bounds(event)
    prefix = projected.get('confirmed_prefix_exclusion') or event.get('original_prefix_exclusion')
    full_text = str(event.get('text', ''))
    prefix_end = int(prefix.get('transcript_character_end', -1)) if isinstance(prefix, dict) else -1
    first_body_character = next((index for index, _char in _alignment_characters(full_text) if index >= prefix_end), -1)
    protected = []
    for index, row in enumerate(ranges):
        onset_locator = None
        refs = row.get('transcript_character_ranges', [])
        if not refs:
            refs = [ref for ref in mappings if isinstance(ref, dict) and int(ref.get('source_start_us', -1)) >= int(row['source_start_us']) and (int(ref.get('source_start_us', -1)) < int(row['source_end_us']))]
        character_start = min((int(ref['transcript_character_start']) for ref in refs if isinstance(ref, dict) and 'transcript_character_start' in ref), default=-1)
        character_end = max((int(ref['transcript_character_end']) for ref in refs if isinstance(ref, dict) and 'transcript_character_end' in ref), default=-1)
        if not 0 <= character_start < character_end <= len(full_text):
            raise SmartEditError('REDACTED_5382')
        previous_character_end = max((int(ref['transcript_character_end']) for ref in (ranges[index - 1].get('transcript_character_ranges', []) if index else []) if isinstance(ref, dict) and 'transcript_character_end' in ref), default=-1)
        first = next((unit for unit in units if int(unit.get('transcript_character_start', -1)) <= character_start < int(unit.get('transcript_character_end', -1))), None)
        original_start = int(row['source_start_us'])
        available_start = max(event_start, int(ranges[index - 1]['source_end_us']) if index else event_start)
        contiguous_selected_continuation = index > 0 and previous_character_end == character_start and (original_start == available_start)
        if index == 0 and character_start == 0 and (event_start < ORIGINAL_ONSET_PREROLL_US):
            available_start = 0
        excluded_end = 0
        position_basis = event.get('semantic_binding', {}).get('position_basis', {})
        retained_source_range = position_basis.get('retained_source_range', {}) if isinstance(position_basis, dict) else {}
        locator_range = event.get('semantic_binding', {}).get('locator_range', {})
        complete_retained_event = index == 0 and (not exact_user_preroll) and (len(ranges) == 1) and (character_start == 0) and (character_end == len(full_text)) and isinstance(position_basis, dict) and (position_basis.get('timing_authority') is True) and (position_basis.get('retained_text') == full_text) and (retained_source_range == event.get('source_range')) and (original_start == event_start) and (int(row.get('source_end_us', -1)) == int(retained_source_range.get('source_end_us', -2)))
        unlocated_input_edge = first is not None and int(first.get('source_start_us', -1)) == event_start and (not first.get('timing_authority', False)) and (first.get('word_index') is None) and (first.get('position_precision') in {'continuous_range_boundary_words', 'locator_range_only', 'whole_semantic_source_range', 'word_aligned_character_interpolation'})
        saved_onset = row.get('onset_protection', {})
        saved_onset_locator = saved_onset.get('locator_evidence', {}) if isinstance(saved_onset, dict) else {}
        saved_character_start = saved_onset_locator.get('transcript_character_start') if isinstance(saved_onset_locator, dict) else None
        saved_character_end = saved_onset_locator.get('transcript_character_end') if isinstance(saved_onset_locator, dict) else None
        saved_characters_match = type(saved_character_start) is int and type(saved_character_end) is int and (character_start == saved_character_start) and (character_end == saved_character_end) or (saved_character_start is None and saved_character_end is None and (character_start == 0) and (character_end == len(full_text)))
        registered_effective_onset = locate_registered_effective_speech_onset(package_root, event, onset_edit if isinstance(onset_edit, dict) else {'boundary_mode': 'effective_speech_start', 'transcript_character_start': 0}) if index == 0 and character_start == 0 and (original_start == event_start) else None
        saved_event_start = isinstance(saved_onset, dict) and (not exact_user_preroll) and (registered_effective_onset is None) and (saved_onset.get('status') == 'event_start_preserved_no_word_onset') and saved_characters_match and (original_start == int(saved_onset.get('source_start_us', -1))) and (int(saved_onset.get('protected_until_us', -1)) >= int(row.get('source_end_us', 0)))
        if registered_effective_onset is not None:
            word_start = int(registered_effective_onset['retained_word_start_us'])
            excluded_end = available_start
            onset_locator = registered_effective_onset
        elif saved_event_start:
            word_start = original_start
            available_start = original_start
            excluded_end = int(saved_onset.get('excluded_end_us', original_start))
            onset_locator = copy.deepcopy(saved_onset.get('locator_evidence', {}))
            onset_locator.setdefault('match_mode', 'event_start_preserved_no_word_onset')
            onset_locator.setdefault('protected_until_us', int(row['source_end_us']))
        elif complete_retained_event:
            available_start = event_start
            excluded_end = event_start
            word_start = event_start
            onset_locator = {'locator_version': ORIGINAL_ONSET_LOCATOR_VERSION, 'retained_word_start_us': word_start, 'match_mode': 'user_confirmed_complete_retained_source_start', 'transcript_character_start': character_start, 'transcript_character_end': character_end, 'position_precision': str(position_basis.get('precision', 'user_retained_source_start')), 'timing_authority': True}
        elif character_start == 0 and original_start == event_start and (not exact_user_preroll) and (unlocated_input_edge or first is None or int(first.get('source_end_us', 0)) <= int(first.get('source_start_us', 0))):
            onset_locator = locate_explicit_original_onset(package_root, event, {'transcript_character_start': character_start, 'boundary_mode': 'effective_speech_start'}, estimated_start_us=original_start)
            word_start = int(onset_locator['retained_word_start_us'])
            excluded_end = available_start
        elif isinstance(onset_edit, dict) and character_start == int(onset_edit['transcript_character_start']):
            if first is None and (not exact_user_preroll):
                raise SmartEditError('REDACTED_5383')
            try:
                onset_locator = (locate_registered_effective_speech_onset(package_root, event, onset_edit) if exact_user_preroll else None) or locate_explicit_original_onset(package_root, event, onset_edit, estimated_start_us=int(first['source_start_us']) if first is not None else original_start)
            except SmartEditError as exc:
                raise
            word_start = int(onset_locator['retained_word_start_us'])
            previous = [unit for unit in units if int(unit.get('transcript_character_end', -1)) <= character_start and int(unit.get('source_end_us', -1)) <= word_start and (int(unit.get('source_end_us', -1)) > int(unit.get('source_start_us', -1)))]
            if previous:
                excluded_end = max((int(unit['source_end_us']) for unit in previous))
            first_positive_end = min((int(mapping['source_end_us']) for mapping in mappings if isinstance(mapping.get('source_end_us'), int) and int(mapping['source_end_us']) > word_start), default=-1)
            for mapping in mappings:
                if isinstance(mapping.get('source_start_us'), int) and int(mapping['source_start_us']) < word_start:
                    mapping['source_start_us'] = word_start
                    if int(mapping.get('source_end_us', -1)) <= word_start:
                        if first_positive_end <= word_start:
                            raise SmartEditError('REDACTED_5384')
                        mapping['source_end_us'] = first_positive_end
                    mapping['position_precision'] = str(onset_locator['position_precision'])
        elif isinstance(prefix, dict) and character_start == first_body_character:
            prefix_position = copy.deepcopy(prefix)
            if first is not None:
                prefix_position['retained_word_start_us'] = int(first['source_start_us'])
                prefix_position['position_precision'] = str(first.get('position_precision', 'saved_retained_word_onset'))
                previous = [unit for unit in units if int(unit.get('transcript_character_end', -1)) <= character_start]
                if previous:
                    previous_word = max(previous, key=lambda unit: int(unit['transcript_character_end']))
                    previous_end = int(previous_word['source_end_us'])
                    if previous_end <= int(first['source_start_us']) and previous_end - int(previous_word['source_start_us']) > 1000:
                        prefix_position['excluded_source_end_us'] = previous_end
            boundary = locate_retained_prefix_boundary(package_root, event, prefix_position)
            word_start = int(boundary['retained_word_start_us'])
            excluded_end = int(boundary['excluded_source_range']['source_end_us'])
            projected['confirmed_prefix_exclusion'] = {**copy.deepcopy(prefix), **copy.deepcopy(boundary), 'disposition': 'confirmed_exclude_from_original'}
            for mapping in mappings:
                if int(mapping.get('transcript_character_start', -1)) == character_start:
                    mapping['source_start_us'] = word_start
                    mapping['position_precision'] = 'saved_retained_word_onset'
        elif first is None or unlocated_input_edge or int(first.get('source_end_us', 0)) <= int(first.get('source_start_us', 0)):
            estimate = int(first['source_start_us']) if first is not None else original_start
            onset_locator = locate_explicit_original_onset(package_root, event, {'transcript_character_start': character_start}, estimated_start_us=estimate)
            word_start = int(onset_locator['retained_word_start_us'])
            if onset_locator.get('match_mode') == 'vad_after_removed_filler_without_lexical_match':
                raise SmartEditError('REDACTED_5385')
            previous = [unit for unit in units if int(unit.get('transcript_character_end', -1)) <= character_start and int(unit.get('source_end_us', -1)) <= word_start and (int(unit.get('source_end_us', -1)) > int(unit.get('source_start_us', -1)))]
            if previous:
                excluded_end = max((int(unit['source_end_us']) for unit in previous))
        elif contiguous_selected_continuation:
            word_start = original_start
            excluded_end = available_start
            onset_locator = {'locator_version': ORIGINAL_ONSET_LOCATOR_VERSION, 'retained_word_start_us': word_start, 'match_mode': 'contiguous_selected_character_range', 'transcript_character_start': character_start, 'transcript_character_end': character_end, 'position_precision': str(row.get('position_precision', 'continuous_range_boundary_words')), 'timing_authority': False}
        else:
            text_edit = projected.get('original_text_edit')
            registered_cut = isinstance(text_edit, dict) and bool(text_edit.get('operation_id')) and (text_edit.get('source_event_id') == event.get('source_event_id')) and (first is not None) and (first.get('unit_id') in text_edit.get('selected_text_unit_ids', []))
            onset_locator = _selected_body_reference_onset(event, units, character_start, character_end, registered_cut_start_us=original_start if registered_cut else None)
            word_start = int(onset_locator['retained_word_start_us'])
            basis = event.get('semantic_binding', {}).get('position_basis', {})
            if character_start == 0 and word_start == event_start and (basis.get('precision') == 'source_level_range') and (not (first or {}).get('timing_authority', False)) and ((first or {}).get('position_precision') not in {'saved_retained_word_onset', 'existing_word_onset', 'single_event_locator_word_onset'}):
                source = _resolve_source_file(package_root, str(event.get('source_id', '')))
                stat = source.stat()
                locator_input = {'version': ORIGINAL_ONSET_LOCATOR_VERSION, 'source': {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}, 'text': full_text, 'source_range': event.get('source_range'), 'character_start': character_start, 'estimated_start_us': word_start}
                saved_locator = row.get('onset_protection', {}).get('locator_evidence', {})
                if saved_locator.get('input') == locator_input:
                    onset_locator = copy.deepcopy(saved_locator)
                else:
                    try:
                        onset_locator = locate_explicit_original_onset(package_root, event, {'transcript_character_start': character_start}, estimated_start_us=word_start)
                    except SmartEditError as exc:
                        raise
                    onset_locator['input'] = locator_input
                word_start = int(onset_locator['retained_word_start_us'])
            previous = [unit for unit in units if int(unit.get('transcript_character_end', -1)) <= character_start]
            if character_start > 0 and (not previous):
                preceding_semantic_end = row.get('preceding_semantic_end_us')
                if row.get('position_precision') == 'whole_semantic_source_range' and isinstance(preceding_semantic_end, int):
                    excluded_end = int(preceding_semantic_end)
                else:
                    raise SmartEditError('REDACTED_5386')
            if previous:
                excluded_end = int(max(previous, key=lambda unit: int(unit['transcript_character_end']))['source_end_us'])
            acoustic_previous = [unit for unit in units if isinstance(unit.get('source_start_us'), int) and isinstance(unit.get('source_end_us'), int) and (available_start <= int(unit['source_end_us']) <= word_start) and (int(unit['source_end_us']) > int(unit['source_start_us'])) and (not (int(unit.get('transcript_character_start', -1)) < character_end and int(unit.get('transcript_character_end', -1)) > character_start))]
            if acoustic_previous:
                excluded_end = max(excluded_end, max((int(unit['source_end_us']) for unit in acoustic_previous)))
        user_requested_exact_preroll = exact_user_preroll and index == 0
        cut_start = max(available_start, word_start - ORIGINAL_ONSET_PREROLL_US) if user_requested_exact_preroll else protected_original_onset_start(word_start, available_start, excluded_end)
        if cut_start >= int(row['source_end_us']):
            raise SmartEditError('REDACTED_5387')
        row['source_start_us'] = max(available_start, cut_start, *([] if user_requested_exact_preroll else [excluded_end]))
        if isinstance(onset_locator, dict) and onset_locator.get('match_mode') == 'event_start_preserved_no_word_onset':
            protected_until_us = int(onset_locator.get('protected_until_us', row['source_end_us']))
            row['onset_protection'] = {'contract_version': ORIGINAL_ONSET_CONTRACT_VERSION, 'status': 'event_start_preserved_no_word_onset', 'source_start_us': int(row['source_start_us']), 'available_start_us': available_start, 'excluded_end_us': excluded_end, 'protected_until_us': protected_until_us, 'locator_evidence': onset_locator}
            protected.append({'source_start_us': int(row['source_start_us']), 'source_end_us': protected_until_us})
            continue
        row['onset_protection'] = {'contract_version': ORIGINAL_ONSET_CONTRACT_VERSION, 'retained_word_start_us': word_start, 'preroll_us': ORIGINAL_ONSET_PREROLL_US, 'source_start_us': int(row['source_start_us']), 'available_start_us': available_start, 'excluded_end_us': excluded_end, 'retained_preroll_us': word_start - int(row['source_start_us'])}
        if user_requested_exact_preroll:
            row['onset_protection']['user_requested_exact_preroll'] = True
        if onset_locator is not None:
            row['onset_protection']['locator_evidence'] = onset_locator
        protected.append({'source_start_us': max(int(row['source_start_us']), word_start - ORIGINAL_ONSET_PREROLL_US), 'source_end_us': min(int(row['source_end_us']), word_start + ORIGINAL_ONSET_PREROLL_US)})
    projected['protected_source_ranges'] = protected
    return projected

def validate_materialized_original_voice_source(media_path: Path, source_ranges: list[dict[str, Any]], expected_text: str, onset_protection: dict[str, Any], voice_resolution: dict[str, Any] | None) -> None:
    resolution = voice_resolution or {}
    if not expected_text or resolution.get('final_text') != expected_text:
        raise SmartEditError('REDACTED_5388')
    event_ids = resolution.get('source_event_ids') or [resolution.get('source_event_id', '')]
    source = media_path.resolve().as_posix().casefold()
    for event_id in event_ids:
        relative = str(event_id).removeprefix('REDACTED_1953').split('::', 1)[0].replace('\\', '/').casefold()
        if not str(event_id).startswith('REDACTED_1953') or not source.endswith('/' + relative):
            raise SmartEditError('REDACTED_5389')

    def bounds(rows):
        return [(int(row['source_start_us']), int(row['source_end_us'])) for row in rows]
    actual = bounds(source_ranges)
    if not actual or actual != bounds(resolution.get('source_ranges', [])) or any((a < 0 or b <= a for a, b in actual)) or any((left[1] > right[0] for left, right in zip(actual, actual[1:]))):
        raise SmartEditError('REDACTED_5390')
    if source_ranges[0].get('onset_protection') != onset_protection or resolution['source_ranges'][0].get('onset_protection') != onset_protection:
        raise SmartEditError('REDACTED_5391')
    validate_original_onset_receipt(onset_protection)
    start, end = actual[0]
    if start != int(onset_protection.get('source_start_us', -1)):
        raise SmartEditError('REDACTED_5392')
    available = onset_protection.get('available_start_us')
    excluded = onset_protection.get('excluded_end_us')
    exact_preroll_crosses_deleted_tail = onset_protection.get('user_requested_exact_preroll') is True and excluded is not None and (int(excluded) == int(onset_protection.get('retained_word_start_us', -1))) and (start == int(excluded) - original_onset_preroll_target(onset_protection))
    if available is not None and start < int(available) or (excluded is not None and start < int(excluded) and (not exact_preroll_crosses_deleted_tail)):
        raise SmartEditError('REDACTED_5393')
    if onset_protection.get('status') == 'event_start_preserved_no_word_onset':
        protected_until = int(onset_protection.get('protected_until_us', -1))
        protected_cursor = start
        for left, right in actual:
            if left > protected_cursor:
                break
            protected_cursor = max(protected_cursor, right)
            if protected_cursor >= protected_until:
                break
        if protected_cursor < protected_until:
            raise SmartEditError('REDACTED_5394')
        return
    word = int(onset_protection.get('retained_word_start_us', -1))
    preroll = int(onset_protection.get('retained_preroll_us', -1))
    preroll_target = original_onset_preroll_target(onset_protection)
    if not (start <= word < end and word - start == preroll and (0 <= preroll <= preroll_target)):
        raise SmartEditError('REDACTED_5395')

def validate_materialized_original_voice_transcript(expected_text: str, recognized_words: list[dict[str, Any]], *, detected_speech_ranges: list[dict[str, Any]] | None=None, onset_protection: dict[str, Any] | None=None) -> dict[str, Any]:
    if not _alignment_characters(expected_text):
        raise SmartEditError('REDACTED_5396')
    if not detected_speech_ranges:
        raise SmartEditError('REDACTED_5397')
    first = min((int(row['source_start_us']) for row in detected_speech_ranges))
    first_speech_limit_us = original_onset_preroll_target(onset_protection) + 300000
    if first > first_speech_limit_us:
        raise SmartEditError(f'REDACTED_5398{first}REDACTED_5399')
    return {'REDACTED_5400': ''.join((word['text'] for word in recognized_words)), 'REDACTED_5401': copy.deepcopy(recognized_words), 'REDACTED_5402': min((word['source_start_us'] for word in recognized_words), default=None), 'first_speech_start_us': first, 'first_detected_speech_start_us': first, 'semantic_authority': 'bound_voice_resolution', 'onset_evidence': 'materialized_vad', 'human_listened': False}

def validate_original_onset_receipt(onset: dict[str, Any]) -> None:
    if onset.get('contract_version') not in range(7, ORIGINAL_ONSET_CONTRACT_VERSION + 1):
        raise SmartEditError('REDACTED_5403')
    if onset.get('status') == 'event_start_preserved_no_word_onset':
        start = onset.get('source_start_us')
        available = onset.get('available_start_us')
        excluded = onset.get('excluded_end_us')
        protected_until = onset.get('protected_until_us')
        if type(start) is not int or type(available) is not int or type(excluded) is not int or (type(protected_until) is not int) or (start < 0) or (not start == available == excluded) or (protected_until <= start):
            raise SmartEditError('REDACTED_5404')
        return
    if type(onset.get('retained_word_start_us')) is not int:
        raise SmartEditError('REDACTED_5405')
    word = onset['retained_word_start_us']
    start = onset.get('source_start_us')
    preroll = onset.get('retained_preroll_us')
    preroll_target = original_onset_preroll_target(onset)
    if type(start) is not int or type(preroll) is not int or start < 0 or (word - start != preroll) or (not 0 <= preroll <= preroll_target):
        raise SmartEditError('REDACTED_5406')
    user_requested_exact_preroll = onset.get('user_requested_exact_preroll') is True
    if user_requested_exact_preroll and preroll != preroll_target:
        raise SmartEditError('REDACTED_5407')
    for boundary in ('available_start_us', 'excluded_end_us'):
        value = onset.get(boundary)
        may_cross_deleted_tail = boundary == 'excluded_end_us' and user_requested_exact_preroll
        if value is not None and (type(value) is not int or (start < value and (not may_cross_deleted_tail))):
            raise SmartEditError('REDACTED_5408')

def original_onset_preparation_gaps(plan: dict[str, Any], *, require_current_pause_cleanup: bool=False) -> list[dict[str, Any]]:
    gaps = []
    for index, node in enumerate(plan.get('nodes', [])):
        voice = node.get('voice', {})
        if voice.get('mode') != 'original':
            continue
        cleanup = voice.get('pause_cleanup', {})
        cleanups = cleanup.get('ranges', []) if cleanup.get('method') == 'per_resolved_source_range' else [cleanup]
        if any((max(cut['source_start_us'], protected['source_start_us']) < min(cut['source_end_us'], protected['source_end_us']) for item in cleanups for cut in item.get('removed_ranges', []) for protected in item.get('input_identity', {}).get('context', {}).get('protected_source_ranges', []))):
            gaps.append({'node_index': index, 'event_id': voice.get('candidate_id', ''), 'kind': 'removed_protected_source_audio', 'reason': 'REDACTED_5409'})
            continue
        if require_current_pause_cleanup and (not cleanups or any((c.get('contract_version') != PAUSE_CLEANUP_CONTRACT_VERSION for c in cleanups))):
            gaps.append({'node_index': index, 'event_id': voice.get('candidate_id', ''), 'kind': 'registered_pause_cleanup_change', 'reason': 'REDACTED_5410'})
            continue
        ranges = voice.get('source_ranges', [])
        onset = ranges[0].get('onset_protection', {}) if ranges else {}
        try:
            validate_original_onset_receipt(onset)
        except SmartEditError as exc:
            gaps.append({'node_index': index, 'event_id': voice.get('candidate_id', ''), 'reason': str(exc)})
    return gaps

def _preserved_source_vad_onset(raw_path: Path, audio_path: Path, context: dict[str, Any]) -> dict[str, Any] | None:
    ranges = context.get('ranges') or []
    source = context.get('source') or {}
    if not ranges or not source.get('path'):
        return None
    path = Path(source['path'])
    stat = path.stat()
    if source != {'path': str(path.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}:
        raise SmartEditError('REDACTED_5411')

    def detections(cleanup):
        if cleanup.get('method') == 'per_resolved_source_range':
            for row in cleanup.get('ranges', []):
                yield from detections(row)
        else:
            yield cleanup
    speech, inputs = ([], [])
    for cleanup in detections(context.get('pause_cleanup') or {}):
        original, vad = (cleanup.get('input_identity', {}), cleanup.get('vad_evidence', {}))
        if cleanup.get('method') not in {'faster_whisper_vad_nonspeech', 'reiyo_sound_edges_v1'} or vad.get('status') != 'speech_detected' or (not isinstance(vad.get('ranges'), list)) or (original.get('path') != source['path']):
            continue
        if cleanup.get('method') == 'reiyo_sound_edges_v1':
            if any((original.get(k) != v for k, v in source.items())):
                return None
            saved_signal = json.loads(Path(cleanup['signal_report']).read_text(encoding='utf-8-sig'))
            if saved_signal.get('identity') != original or saved_signal['signal'].get('pcm_sha256') != cleanup.get('pcm_sha256') or saved_signal['signal'].get('vad_evidence') != vad:
                raise SmartEditError('REDACTED_5412')
        left, right = (int(original['source_start_us']), int(original['source_end_us']))
        if not 0 <= left < right:
            return None
        cursor, detected = (left, [])
        for gap in vad['ranges']:
            a, b = map(int, gap)
            if not cursor <= a < b <= right:
                return None
            if cursor < a:
                detected.append((cursor, a))
            cursor = b
        if cursor < right:
            detected.append((cursor, right))
        evidence_index = len(inputs)
        inputs.append({'input_identity': copy.deepcopy(original), 'vad_evidence': copy.deepcopy(vad)})
        speech.extend(((a, b, evidence_index) for a, b in detected))
    onset = context.get('onset_protection') or {}
    preroll_target = original_onset_preroll_target(onset)
    proof_window_us = preroll_target + 400000
    spans, prefix_mapping, used_inputs, offset, previous_end = ([], [], set(), 0, 0)
    for retained in ranges:
        start, end = (int(retained['source_start_us']), int(retained['source_end_us']))
        if not previous_end <= start < end:
            return None
        prefix_mapping.append({'source_start_us': start, 'source_end_us': end, 'pcm_start_us': offset})
        for a, b, evidence_index in speech:
            if max(a, start) < min(b, end):
                spans.append((offset + max(a, start) - start, offset + min(b, end) - start))
                used_inputs.add(evidence_index)
        offset += end - start
        previous_end = end
        if offset >= proof_window_us:
            break
    merged = []
    for a, b in sorted(spans):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    spans = merged
    if not spans or spans[0][0] > preroll_target + 300000 or spans[0][1] - spans[0][0] < 80000:
        return None
    pcm = _gain_only_original_prefix(raw_path, audio_path, min(spans[0][1], proof_window_us), resample_filters=context.get('pcm_resample_filters', ()))
    if not pcm:
        return None
    return {'source': copy.deepcopy(source), 'source_vad_inputs': [inputs[index] for index in sorted(used_inputs)], 'retained_prefix_mapping': prefix_mapping, 'first_speech_start_us': spans[0][0], 'first_speech_end_us': spans[0][1], **pcm, 'method': 'source_vad_gain_only_pcm_prefix_v1'}

def _gain_only_original_prefix(raw_path: Path, audio_path: Path, proof_end: int, *, resample_filters=()) -> dict[str, Any] | None:
    import wave
    import numpy as np
    samples = []
    identities = []
    if resample_filters and tuple(resample_filters) != FINAL_VOICE_PCM_RESAMPLING:
        raise SmartEditError('REDACTED_5413')
    for current in (raw_path, audio_path):
        before = current.stat()
        with wave.open(str(current), 'rb') as wav:
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 3, 48000):
                return None
            count = round(proof_end * 48000 / 1000000.0)
            decoded = wav.readframes(count)
            if current == raw_path and resample_filters:
                completed = subprocess.run(['ffmpeg', 'REDACTED_998', 'error', 'REDACTED_1015', str(current), 'REDACTED_4147', ','.join(resample_filters), 'REDACTED_1056', f'{proof_end / 1000000.0:.6f}', 'REDACTED_1064', '48000', 'REDACTED_1072', '1', 'REDACTED_1063', 'pcm_s24le', 'REDACTED_1068', 's24le', 'REDACTED_2406'], capture_output=True)
                if completed.returncode:
                    raise SmartEditError('REDACTED_5414')
                decoded = completed.stdout
            data = np.frombuffer(decoded, dtype=np.uint8)
            if data.size != count * 3:
                return None
            data = data.reshape(-1, 3).astype(np.int32)
            values = data[:, 0] | data[:, 1] << 8 | data[:, 2] << 16
            samples.append((values << 8 >> 8).astype(np.float64))
        after = current.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise SmartEditError('REDACTED_5415')
        identities.append({'path': str(current.resolve()), 'bytes': before.st_size, 'modified_ns': before.st_mtime_ns})
    raw, final = samples
    raw_energy, final_energy = (float(np.dot(raw, raw)), float(np.dot(final, final)))
    if raw_energy == 0 or final_energy == 0:
        return None
    gain = float(np.dot(raw, final) / raw_energy)
    residual = float(np.linalg.norm(final - gain * raw) / np.sqrt(final_energy))
    if gain <= 0 or residual > 0.001:
        return None
    return {'pcm': identities, 'compared_prefix_end_us': proof_end, 'gain': gain, 'relative_residual': residual, 'reference_resample_filters': list(resample_filters)}

def _preserved_reiyo_source_prefix(raw_path: Path, audio_path: Path, context: dict[str, Any]) -> dict[str, Any] | None:

    def leaves(cleanup):
        if cleanup.get('method') == 'per_resolved_source_range':
            for row in cleanup.get('ranges', []):
                yield from leaves(row)
        else:
            yield cleanup
    cleanups = list(leaves(context.get('pause_cleanup') or {}))
    if not cleanups or any((c.get('method') != 'reiyo_sound_edges_v1' for c in cleanups)):
        return None
    source = context.get('source') or {}
    path = Path(str(source.get('path', '')))
    stat = path.stat()
    if source != {'path': str(path.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}:
        raise SmartEditError('REDACTED_5416')
    adopted = []
    for cleanup in cleanups:
        original = cleanup.get('input_identity', {})
        if any((original.get(k) != v for k, v in source.items())):
            return None
        saved = cleanup.get('final_cut_audit') or {}
        intervals = saved.get('source_ranges') or []
        if not intervals or any((not original['source_start_us'] <= a < b <= original['source_end_us'] for a, b in intervals)):
            return None
        rows = [{'source_start_us': a, 'source_end_us': b} for a, b in intervals]
        if reiyo_final_cut_audit(rows, [cleanup]) != saved:
            raise SmartEditError('REDACTED_5417')
        adopted.extend(intervals)

    def merged(rows):
        result = []
        for a, b in sorted(rows):
            if result and a < result[-1][1]:
                return None
            if result and a == result[-1][1]:
                result[-1][1] = b
            else:
                result.append([a, b])
        return result
    ranges = context.get('ranges') or []
    adopted_ranges = merged(adopted)
    if not ranges or not adopted_ranges or adopted_ranges != merged([[r['source_start_us'], r['source_end_us']] for r in ranges]):
        return None
    first_duration = ranges[0]['source_end_us'] - ranges[0]['source_start_us']
    onset = context.get('onset_protection') or {}
    proof_limits = [original_onset_preroll_target(onset)]
    if onset.get('status') == 'event_start_preserved_no_word_onset':
        protected_duration = int(onset.get('protected_until_us', ranges[0]['source_start_us'])) - ranges[0]['source_start_us']
        proof_limits.extend((250000, 500000, 1000000))
        first_duration = min(first_duration, protected_duration)
    pcm = None
    for proof_end in sorted({min(limit, first_duration) for limit in proof_limits if min(limit, first_duration) > 0}):
        pcm = _gain_only_original_prefix(raw_path, audio_path, proof_end, resample_filters=context.get('pcm_resample_filters', ()))
        if pcm:
            break
    if not pcm:
        return None
    return {'method': 'reiyo_adopted_source_gain_only_pcm_prefix_v1', 'source': copy.deepcopy(source), 'retained_source_ranges': copy.deepcopy(ranges), 'signal_reports': [c['signal_report'] for c in cleanups], 'cut_signatures': [c['final_cut_audit']['cut_signature'] for c in cleanups], 'speech_onset_located': False, **pcm}

def audit_materialized_original_voice_onset(audio_path: Path, expected_text: str, onset_protection: dict[str, Any], *, acoustic_evidence: dict[str, Any] | None=None, save_acoustic_evidence=None, analysis_end_us: int | None=None, source_onset_context: dict[str, Any] | None=None, raw_audio_path: Path | None=None) -> dict[str, Any]:
    path = audio_path.expanduser().resolve()
    if not path.is_file() or path.stat().st_size <= 0:
        raise SmartEditError(f'REDACTED_5418{path}')
    validate_original_onset_receipt(onset_protection)
    retained_preroll_us = int(onset_protection.get('retained_preroll_us', -1))
    if retained_preroll_us == -1:
        retained_preroll_us = 0
    preroll_target = original_onset_preroll_target(onset_protection)
    if not 0 <= retained_preroll_us <= preroll_target:
        raise SmartEditError(f'REDACTED_5419{retained_preroll_us}REDACTED_5420{preroll_target}REDACTED_5421')
    stat = path.stat()
    audio_identity = {'path': str(path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
    evidence_input = {'audio': audio_identity, 'analysis_end_us': analysis_end_us, 'vad': {'threshold': 0.5, 'min_speech_duration_ms': 80, 'min_silence_duration_ms': 120, 'speech_pad_ms': 0}, 'vad_fallback': {'threshold': 0.3, 'min_speech_duration_ms': 80, 'min_silence_duration_ms': 120, 'speech_pad_ms': 0}}
    evidence = copy.deepcopy(acoustic_evidence or {})
    if {key: evidence.get('input', {}).get(key) for key in evidence_input} != evidence_input:
        evidence = {'input': evidence_input}

    def remember():
        current = path.stat()
        if (current.st_size, current.st_mtime_ns) != (stat.st_size, stat.st_mtime_ns):
            raise SmartEditError('REDACTED_5422')
        if save_acoustic_evidence is not None:
            save_acoustic_evidence(copy.deepcopy(evidence))
    waveform = None

    def decoded_audio():
        nonlocal waveform
        if waveform is None:
            if analysis_end_us is None:
                from faster_whisper.audio import decode_audio
                waveform = decode_audio(str(path), sampling_rate=16000)
            else:
                if analysis_end_us <= 0:
                    raise SmartEditError('REDACTED_5423')
                import numpy as np
                decoded = subprocess.run(['ffmpeg', 'REDACTED_998', 'error', 'REDACTED_2710', str(HEAVY_ASR_THREADS), 'REDACTED_1015', str(path), 'REDACTED_1056', f'{analysis_end_us / 1000000.0:.6f}', 'REDACTED_1071', 'REDACTED_1064', '16000', 'REDACTED_1072', '1', 'REDACTED_1068', 'f32le', 'REDACTED_2406'], capture_output=True)
                if decoded.returncode or not decoded.stdout:
                    raise SmartEditError('REDACTED_5424')
                waveform = np.frombuffer(decoded.stdout, dtype=np.float32)
        return waveform
    try:
        if 'detected_speech_ranges' not in evidence:
            from faster_whisper.vad import VadOptions, get_speech_timestamps
            detected = get_speech_timestamps(decoded_audio(), VadOptions(**evidence_input['vad']), sampling_rate=16000)
            threshold_used = evidence_input['vad']['threshold']
            if not detected:
                detected = get_speech_timestamps(decoded_audio(), VadOptions(**evidence_input['vad_fallback']), sampling_rate=16000)
                threshold_used = evidence_input['vad_fallback']['threshold']
            evidence['detected_speech_ranges'] = [{'source_start_us': round(int(row['start']) * 1000000.0 / 16000), 'source_end_us': round(int(row['end']) * 1000000.0 / 16000)} for row in detected]
            evidence['vad_threshold_used'] = threshold_used
            remember()
    except Exception as exc:
        raise SmartEditError(f'REDACTED_5425{path}: {exc}') from exc
    words = evidence.get('words', [])
    detected_speech_ranges = evidence['detected_speech_ranges']
    if not isinstance(words, list) or not isinstance(detected_speech_ranges, list) or any((not isinstance(row, dict) or not isinstance(row.get('text'), str) or (not isinstance(row.get('source_start_us'), int)) or (not isinstance(row.get('source_end_us'), int)) or (not 0 <= row['source_start_us'] < row['source_end_us']) or (analysis_end_us is not None and row['source_end_us'] > analysis_end_us) for row in words)) or any((not isinstance(row, dict) or not isinstance(row.get('source_start_us'), int) or (not isinstance(row.get('source_end_us'), int)) or (not 0 <= row['source_start_us'] < row['source_end_us']) for row in detected_speech_ranges)):
        raise SmartEditError('REDACTED_5426')
    transfer = None
    try:
        transcript_audit = validate_materialized_original_voice_transcript(expected_text, words, detected_speech_ranges=detected_speech_ranges, onset_protection=onset_protection)
    except SmartEditError:
        if not source_onset_context or not raw_audio_path:
            raise
        transfer = _preserved_source_vad_onset(raw_audio_path, path, source_onset_context)
        if transfer:
            transcript_audit = validate_materialized_original_voice_transcript(expected_text, words, onset_protection=onset_protection, detected_speech_ranges=[{'source_start_us': transfer['first_speech_start_us'], 'source_end_us': transfer['first_speech_end_us']}])
        else:
            preserved = _preserved_reiyo_source_prefix(raw_audio_path, path, source_onset_context) if detected_speech_ranges and _alignment_characters(expected_text) else None
            if not preserved:
                raise
            transcript_audit = {'REDACTED_5400': ''.join((word['text'] for word in words)), 'REDACTED_5401': copy.deepcopy(words), 'REDACTED_5402': min((word['source_start_us'] for word in words), default=None), 'first_speech_start_us': None, 'first_detected_speech_start_us': min((row['source_start_us'] for row in detected_speech_ranges)), 'semantic_authority': 'bound_voice_resolution', 'onset_evidence': 'reiyo_adopted_source_prefix_preserved', 'source_prefix_preservation': preserved, 'human_listened': False}
    if transfer:
        transcript_audit.update(source_onset_transfer=transfer, onset_evidence='source_vad_gain_only_pcm_prefix', first_detected_speech_start_us=min((row['source_start_us'] for row in detected_speech_ranges), default=None))
    stat = path.stat()
    return {'audit_version': MATERIALIZED_ORIGINAL_ONSET_AUDIT_VERSION, 'onset_contract_version': ORIGINAL_ONSET_CONTRACT_VERSION, 'path': str(path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'retained_preroll_us': retained_preroll_us, **transcript_audit, 'passed': True}

def dialogue_trim_runs(event: dict[str, Any], units: list[dict[str, Any]], selected_ids: list[str]) -> list[dict[str, Any]]:
    selected = set(selected_ids)
    meaningful_units = [unit for unit in units if _alignment_characters(str(unit.get('text', '')))]
    whole_event_selected = bool(meaningful_units) and all((str(unit.get('unit_id', '')) in selected for unit in meaningful_units)) and (not event.get('original_prefix_exclusion')) and (not event.get('original_onset_edit'))
    if whole_event_selected:
        audio_start, audio_end = dialogue_audio_bounds(event)
        return [{'units': [unit for unit in units if str(unit.get('unit_id', '')) in selected], 'source_start_us': audio_start, 'source_end_us': audio_end, 'position_precision': 'whole_event_source_range'}]
    first_selected = next((unit for unit in units if str(unit.get('unit_id')) in selected and _alignment_characters(str(unit.get('text', '')))), None)
    if first_selected is None or not isinstance(first_selected.get('source_start_us'), int) or (not isinstance(first_selected.get('source_end_us'), int)) or (first_selected['source_end_us'] <= first_selected['source_start_us']) or (first_selected.get('position_precision') in {'locator_range_only', 'source_level_range', 'whole_semantic_source_range'}):
        raise SmartEditError(f"{event.get('source_event_id', '')}REDACTED_5427")
    groups: list[list[dict[str, Any]]] = []
    previous_selected = False
    for unit in units:
        included = str(unit['unit_id']) in selected
        if included:
            if not previous_selected:
                groups.append([])
            groups[-1].append(unit)
        previous_selected = included
    split_groups: list[list[dict[str, Any]]] = []
    for group in groups:
        current_group: list[dict[str, Any]] = []
        previous_positioned: dict[str, Any] | None = None
        for unit in group:
            start_us = unit.get('source_start_us')
            end_us = unit.get('source_end_us')
            if isinstance(start_us, int) and isinstance(end_us, int):
                if end_us <= start_us:
                    raise SmartEditError(f"{event.get('source_event_id', '')}REDACTED_5428")
                if previous_positioned is not None:
                    previous_start = int(previous_positioned['source_start_us'])
                    previous_end = int(previous_positioned['source_end_us'])
                    if start_us < previous_start:
                        raise SmartEditError(f"{event.get('source_event_id', '')}REDACTED_5429")
                    interleaved_unselected = any((str(other.get('unit_id', '')) not in selected and isinstance(other.get('source_start_us'), int) and isinstance(other.get('source_end_us'), int) and (int(other['source_end_us']) > previous_end) and (int(other['source_start_us']) < start_us) for other in units))
                    if interleaved_unselected and current_group:
                        split_groups.append(current_group)
                        current_group = []
                previous_positioned = unit
            current_group.append(unit)
        if current_group:
            split_groups.append(current_group)
    groups = split_groups
    audio_start, audio_end = dialogue_audio_bounds(event)
    text = str(event.get('text', ''))
    prefix = event.get('original_prefix_exclusion')
    prefix_start = next((index for index, _ in _alignment_characters(text) if index >= int(prefix.get('transcript_character_end', -1))), -1) if isinstance(prefix, dict) else -1
    semantic_chunks: list[dict[str, Any]] = []
    try:
        event_audio_start, event_audio_end = dialogue_audio_bounds(event)
        chunk_cursor = 0
        for chunk in _event_alignment_chunks(event, event_audio_start, event_audio_end):
            chunk_text = str(chunk.get('text', ''))
            semantic_chunks.append({**copy.deepcopy(chunk), 'transcript_character_start': chunk_cursor, 'transcript_character_end': chunk_cursor + len(chunk_text)})
            chunk_cursor += len(chunk_text)
    except SmartEditError:
        semantic_chunks = []
    result = []
    for group in groups:
        first, last = (group[0], group[-1])
        start = int(first['transcript_character_start'])
        end = int(last['transcript_character_end'])
        exact_chunks = [(index, chunk) for index, chunk in enumerate(semantic_chunks) if int(chunk['transcript_character_start']) >= start and int(chunk['transcript_character_end']) <= end]
        if exact_chunks and int(exact_chunks[0][1]['transcript_character_start']) == start and (int(exact_chunks[-1][1]['transcript_character_end']) == end) and (''.join((str(chunk['text']) for _index, chunk in exact_chunks)) == ''.join((str(unit.get('text', '')) for unit in group))):
            first_index, first_chunk = exact_chunks[0]
            result.append({'units': group, 'source_start_us': int(first_chunk['source_start_us']), 'source_end_us': int(exact_chunks[-1][1]['source_end_us']), 'position_precision': 'whole_semantic_source_range', 'semantic_chunk_start_us': int(first_chunk['source_start_us']), 'preceding_semantic_end_us': int(semantic_chunks[first_index - 1]['source_end_us']) if first_index > 0 else event_audio_start})
            continue
        source_start = int(first.get('source_start_us', audio_start if start == 0 else -1))
        if start == prefix_start and isinstance(prefix, dict) and isinstance(prefix.get('retained_word_start_us'), int):
            source_start = prefix['retained_word_start_us']
        source_end = int(last.get('source_end_us', audio_end if end == len(text) else -1))
        if source_end <= source_start and end < len(text):
            following = [unit for unit in units if int(unit.get('transcript_character_start', -1)) >= end and isinstance(unit.get('source_start_us'), int) and (int(unit['source_start_us']) > source_start) and (not _alignment_characters(text[end:int(unit.get('transcript_character_start', end))]))]
            if following:
                source_end = min((int(unit['source_start_us']) for unit in following))
        if source_start < 0 or source_end <= source_start:
            raise SmartEditError(f"{event.get('source_event_id', '')}REDACTED_5430{start}:{end}REDACTED_5431")
        explicit_body = event.get('original_onset_edit', {}).get('transcript_character_start')
        if start > 0 and start != prefix_start and (start != explicit_body) and (not any((int(unit['transcript_character_end']) <= start and isinstance(unit.get('source_end_us'), int) for unit in units))):
            raise SmartEditError('REDACTED_5386')
        result.append({'units': group, 'source_start_us': source_start, 'source_end_us': source_end})
    return result

def _dialogue_position_map(event: dict[str, Any], words: list[dict[str, Any]], alignment_method: str) -> dict[str, Any]:
    event_id = str(event['source_event_id'])
    aligned = build_dialogue_text_units([event])[event_id]
    character_map = _positions_within_semantic_input(event, _full_character_audio_map(event_id, str(event['text']), words))
    for unit in aligned:
        rows = [row for row in character_map if unit['transcript_character_start'] <= row['transcript_character_start'] < unit['transcript_character_end']]
        if rows:
            unit.update({'source_start_us': min((row['source_start_us'] for row in rows)), 'source_end_us': max((row['source_end_us'] for row in rows)), 'alignment_method': alignment_method, 'position_precision': 'word_aligned_character_interpolation'})
        else:
            unit.update({'alignment_method': 'unmapped_text_context', 'position_precision': 'none'})
    mapping = {'source_event_id': event_id, 'mapping_version': POSITION_MAPPING_VERSION, 'mapping_basis': POSITION_MAPPING_BASIS, 'alignment_method': alignment_method, 'position_precision': 'continuous_range_boundary_words' if any(('source_start_us' not in unit for unit in aligned)) else 'word_aligned_character_interpolation', 'timing_authority': False, 'character_map': character_map, 'units': aligned}
    return mapping if alignment_method == 'existing_faster_whisper_word_timing' else reuse_existing_word_positions(event, mapping)

def resolve_dialogue_units(dialogue_registry: list[dict[str, Any]], *, selected_unit_ids_by_event: dict[str, list[str]], package_root: Path) -> dict[str, dict[str, Any]]:
    resolved: dict[str, dict[str, Any]] = {}
    events = {str(event.get('source_event_id', '')): event for event in dialogue_registry}
    for event_id, selected_ids in selected_unit_ids_by_event.items():
        event = events.get(event_id)
        if event is None:
            raise SmartEditError(f'{event_id}REDACTED_5432')
        available = build_dialogue_text_units([event])[event_id]
        available_ids = {str(unit['unit_id']) for unit in available}
        if not selected_ids or any((unit_id not in available_ids for unit_id in selected_ids)):
            raise SmartEditError(f'{event_id}REDACTED_5433')
        try:
            mapping = _dialogue_position_map(event, event.get('word_timing') or [], 'existing_faster_whisper_word_timing')
            dialogue_trim_runs(event, mapping['units'], selected_ids)
        except SmartEditError:

            def saved_selection_usable(words: list[dict[str, Any]]) -> bool:
                try:
                    saved_mapping = _dialogue_position_map(event, words, 'local_faster_whisper_full_event_forced_alignment')
                    dialogue_trim_runs(event, saved_mapping['units'], selected_ids)
                except SmartEditError:
                    return False
                return True
            mapping = _dialogue_position_map(event, _local_audio_word_timing(package_root, event, saved_words_usable=saved_selection_usable), 'local_faster_whisper_full_event_forced_alignment')
        resolved[event_id] = mapping
    return resolved

def _normalized(text: str) -> str:
    return re.sub('REDACTED_3724', '', text or '', flags=re.UNICODE).casefold()

def leading_production_direction_prefix(text: str) -> dict[str, Any] | None:
    value = str(text or '')
    match = _STRONG_LEADING_DIRECTION_PATTERN.match(value)
    confidence = 'strong'
    if match is None:
        match = _NUMBERED_TAKE_LEADING_DIRECTION_PATTERN.match(value)
    if match is None:
        match = _AMBIGUOUS_LEADING_WALK_PATTERN.match(value)
        confidence = 'contextual_leading_walk'
    if match is None or match.end() <= 0:
        return None
    prefix_end = match.end()
    filler = _POST_DIRECTION_LOW_RISK_FILLER_PATTERN.match(value, prefix_end)
    if filler is not None and _alignment_characters(value[filler.end():]):
        prefix_end = filler.end()
    return {'transcript_character_start': 0, 'transcript_character_end': prefix_end, 'text': value[:prefix_end], 'classification': 'leading_production_direction_prefix', 'confidence': confidence, 'disposition': 'confirmed_exclude_from_original' if confidence == 'strong' else 'review_before_excluding_from_original'}

def _bigrams(text: str) -> Counter[str]:
    return Counter((text[index:index + 2] for index in range(max(0, len(text) - 1))))

def _dice(left: str, right: str) -> float:
    if left == right:
        return 1.0
    a, b = (_bigrams(left), _bigrams(right))
    total = sum(a.values()) + sum(b.values())
    return 2 * sum((a & b).values()) / total if total else 0.0

def _looks_like_production_direction(text: str, start: float, end: float) -> bool:
    normalized = _normalized(text).strip('REDACTED_5434')
    if normalized in PRODUCTION_DIRECTION_MARKERS:
        return True
    if end - start > 3.0:
        return False
    if any((marker in normalized for marker in ('REDACTED_5255', 'REDACTED_5257', 'REDACTED_5263', 'REDACTED_5259', 'REDACTED_5435', 'REDACTED_5265', 'REDACTED_5266'))):
        return True
    return start <= 3.0 and len(normalized) <= 6 and normalized.endswith('REDACTED_4226')

def _looks_like_opening_context_candidate(text: str, start: float, end: float) -> bool:
    normalized = _normalized(text)
    return start <= 3.0 and 0 < end - start <= 2.5 and (0 < len(normalized) <= 12) and (not re.search('REDACTED_5436', normalized))

def plan_speech_edit(segments: list[dict[str, Any]], *, human_reviewed: bool=False, long_pause_seconds: float=0.8, retained_pause_seconds: float=0.3) -> dict[str, Any]:

    def source_name(row: dict[str, Any]) -> str:
        return str(row.get('file') or row.get('relative_path') or '__single_source__').strip()
    ordered = sorted(segments, key=lambda row: (source_name(row), float(row['start'])))
    operations: list[dict[str, Any]] = []
    previous_by_source: dict[str, dict[str, Any]] = {}
    history_by_source: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def append(kind: str, source: str, start: float, end: float, **extra: Any) -> None:
        operations.append({'kind': kind, 'source_file': source, 'source_start': round(start, 3), 'source_end': round(end, 3), **extra})
    for index, row in enumerate(ordered):
        start, end, text = (float(row['start']), float(row['end']), str(row.get('text', '')).strip())
        if end <= start:
            raise SmartEditError(f'REDACTED_5437{index}REDACTED_5438')
        source = source_name(row)
        previous = previous_by_source.get(source)
        if previous is not None:
            gap = start - float(previous['end'])
            if gap >= long_pause_seconds:
                append('compress_pause', source, float(previous['end']), start, anomaly='dead_air_or_long_pause', retain_seconds=retained_pause_seconds, executable=human_reviewed, reason='REDACTED_5439')
            if start < float(previous['end']):
                append('overlap_or_timestamp_review', source, start, min(end, float(previous['end'])), anomaly='overlap_or_bad_alignment', executable=False, reason='REDACTED_5440')
        normalized = _normalized(text)
        for earlier in reversed(history_by_source[source]):
            if start - float(earlier['start']) > 60:
                break
            earlier_text = _normalized(str(earlier.get('text', '')))
            if min(len(normalized), len(earlier_text)) < 6:
                continue
            similarity = _dice(earlier_text, normalized)
            if similarity >= 0.78:
                append('retake_candidate', source, float(earlier['start']), float(earlier['end']), anomaly='full_or_partial_retake', replacement_start=round(start, 3), replacement_end=round(end, 3), similarity=round(similarity, 3), executable=False, reason='REDACTED_5441')
                break
        marker_text = normalized.strip('REDACTED_5434')
        if marker_text in PROTECTED_VOCAL_MARKERS or str(row.get('event_type', '')).casefold() in {'laugh', 'sigh', 'gasp', 'reaction', 'breath'}:
            append('protected_vocal_event', source, start, end, anomaly='breath_laugh_or_reaction', text=text, executable=False, reason='REDACTED_5442')
        is_production_direction = _looks_like_production_direction(text, start, end)
        if is_production_direction:
            append('production_direction_candidate', source, start, end, anomaly='REDACTED_5443', text=text, executable=False, reason='REDACTED_5444')
        elif marker_text not in UNAMBIGUOUS_FILLERS and marker_text not in CONTEXT_FILLERS and (marker_text not in PROTECTED_VOCAL_MARKERS) and _looks_like_opening_context_candidate(text, start, end):
            append('opening_context_candidate', source, start, end, anomaly='short_opening_requires_story_function_review', text=text, executable=False, reason='REDACTED_5445')
        words = row.get('words')
        usable_words = [word for word in words if isinstance(word, dict)] if isinstance(words, list) else []
        previous_word: dict[str, Any] | None = None
        for word in usable_words:
            word_start = float(word.get('start', start))
            word_end = float(word.get('end', word_start))
            word_text = str(word.get('word', word.get('text', ''))).strip()
            word_normalized = _normalized(word_text)
            if word_end <= word_start or not word_normalized:
                continue
            if previous_word is not None:
                previous_word_end = float(previous_word.get('end', word_start))
                if word_start - previous_word_end >= long_pause_seconds:
                    append('compress_pause', source, previous_word_end, word_start, anomaly='dead_air_or_long_pause', retain_seconds=retained_pause_seconds, executable=False, reason='REDACTED_5446')
            if word_normalized in UNAMBIGUOUS_FILLERS:
                append('filler_candidate', source, word_start, word_end, anomaly='standalone_filler', text=word_text, executable=human_reviewed, reason='REDACTED_5447')
            elif word_normalized in CONTEXT_FILLERS:
                append('context_review', source, word_start, word_end, anomaly='context_sensitive_filler', text=word_text, executable=False, reason='REDACTED_5448')
            if previous_word is not None and _normalized(str(previous_word.get('word', ''))) == word_normalized:
                append('stutter_candidate', source, float(previous_word.get('start', word_start)), float(previous_word.get('end', word_start)), anomaly='immediate_word_repetition', text=word_text, executable=False, reason='REDACTED_5449')
            previous_word = word
        if usable_words:
            last_word_end = max((float(word.get('end', start)) for word in usable_words))
            if end - last_word_end > 0.35:
                append('asr_boundary_review', source, last_word_end, end, anomaly='stretched_word_or_embedded_pause', executable=False, reason='REDACTED_5450')
        elif normalized in UNAMBIGUOUS_FILLERS and row.get('timing_precision') != 'source_range_pending_precise_location':
            append('filler_candidate', source, start, end, anomaly='standalone_filler', text=text, executable=human_reviewed, reason='REDACTED_5451')
        elif normalized in CONTEXT_FILLERS:
            append('context_review', source, start, end, anomaly='context_sensitive_filler', text=text, executable=False, reason='REDACTED_5448')
        previous_by_source[source] = row
        history_by_source[source].append(row)
    return {'schema_version': 2, 'human_reviewed': human_reviewed, 'machine_output_is_locator_only': not human_reviewed, 'anomaly_counts': dict(sorted(Counter((row['anomaly'] for row in operations)).items())), 'operations': operations}

def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise SmartEditError('REDACTED_5452')
    return ordered[round((len(ordered) - 1) * fraction)]

def _measure_rms_profile(path: Path, source_start_us: int, duration_us: int) -> dict[str, Any]:
    completed = subprocess.run(['ffmpeg', 'REDACTED_1011', 'REDACTED_4146', 'REDACTED_1012', 'info', 'REDACTED_1013', f'{source_start_us / 1000000:.6f}', 'REDACTED_1056', f'{duration_us / 1000000:.6f}', 'REDACTED_1015', str(path), 'REDACTED_1071', 'REDACTED_4147', 'REDACTED_5453', 'REDACTED_1068', 'null', '-'], capture_output=True, text=True, errors='replace', check=False)
    if completed.returncode != 0:
        raise SmartEditError(f'REDACTED_5454{completed.stderr.strip()}')
    pattern = re.compile('REDACTED_5455')
    values = [-96.0 if match.group(1) == 'REDACTED_5363' else float(match.group(1)) for match in pattern.finditer(completed.stderr)]
    floor = _percentile(values, 0.1)
    speech = _percentile(values, 0.9)
    separation = speech - floor
    return {'noise_floor_dbfs': round(floor, 2), 'speech_level_dbfs': round(speech, 2), 'speech_noise_separation_db': round(separation, 2), 'energy_detection_reliable': separation >= MIN_ENERGY_SEPARATION_DB, 'minimum_energy_separation_db': MIN_ENERGY_SEPARATION_DB}

def _nonspeech_ranges_from_vad(path: Path, source_start_us: int, duration_us: int, *, decoded_pcm=None) -> dict[str, Any]:
    try:
        import numpy as np
        from faster_whisper.vad import VadOptions, get_speech_timestamps
    except ImportError:
        return {'status': 'backend_unavailable', 'ranges': []}
    if decoded_pcm is None:
        completed = subprocess.run(['ffmpeg', 'REDACTED_1011', 'REDACTED_4146', 'REDACTED_1012', 'error', 'REDACTED_1013', f'{source_start_us / 1000000:.6f}', 'REDACTED_1056', f'{duration_us / 1000000:.6f}', 'REDACTED_1015', str(path), 'REDACTED_1071', 'REDACTED_1072', '1', 'REDACTED_1064', '16000', 'REDACTED_1068', 's16le', '-'], capture_output=True, check=False)
        if completed.returncode != 0:
            return {'status': 'decode_failed', 'ranges': []}
        if not completed.stdout:
            return {'status': 'empty_audio', 'ranges': []}
        audio = np.frombuffer(completed.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    else:
        audio = decoded_pcm
    speech = get_speech_timestamps(audio, VadOptions(threshold=0.5, min_speech_duration_ms=80, min_silence_duration_ms=120, speech_pad_ms=0))
    if not speech:
        return {'status': 'no_speech_detected', 'ranges': []}
    sample_rate = 16000
    gaps: list[tuple[int, int]] = []
    cursor_us = 0
    for chunk in speech:
        start_us = round(int(chunk['start']) * 1000000 / sample_rate)
        end_us = round(int(chunk['end']) * 1000000 / sample_rate)
        if start_us > cursor_us:
            gaps.append((source_start_us + cursor_us, source_start_us + start_us))
        cursor_us = max(cursor_us, end_us)
    if cursor_us < duration_us:
        gaps.append((source_start_us + cursor_us, source_start_us + duration_us))
    return {'status': 'speech_detected', 'ranges': gaps}

def _subtract_time_ranges(candidates: list[tuple[int, int]], protected: list[tuple[int, int]]) -> list[tuple[int, int]]:
    remaining: list[tuple[int, int]] = []
    for candidate_start, candidate_end in candidates:
        pieces = [(candidate_start, candidate_end)]
        for protected_start, protected_end in protected:
            next_pieces: list[tuple[int, int]] = []
            for start_us, end_us in pieces:
                if protected_end <= start_us or protected_start >= end_us:
                    next_pieces.append((start_us, end_us))
                    continue
                if protected_start > start_us:
                    next_pieces.append((start_us, protected_start))
                if protected_end < end_us:
                    next_pieces.append((protected_end, end_us))
            pieces = next_pieces
        remaining.extend(((start_us, end_us) for start_us, end_us in pieces if end_us > start_us))
    return remaining

def _reiyo_pause_signal(path, start_us, end_us):
    import numpy as np
    probe = subprocess.run(['ffprobe', 'REDACTED_998', 'error', 'REDACTED_4857', 'REDACTED_4858', 'REDACTED_1004', 'json', str(path)], capture_output=True, check=False)
    if probe.returncode:
        raise SmartEditError('REDACTED_5456' + probe.stderr.decode(errors='replace'))
    media = json.loads(probe.stdout)
    if not any((s.get('codec_type') == 'audio' for s in media.get('streams', []))):
        raise SmartEditError('REDACTED_5457')
    audio_stream = next((s for s in media['streams'] if s.get('codec_type') == 'audio'))
    duration_value = audio_stream.get('duration') or media.get('format', {}).get('duration')
    pad = f'REDACTED_5458{end_us / 1000000.0:.6f},' if duration_value is not None else ''
    audio_filter = 'REDACTED_5459' + pad + f'REDACTED_4164{start_us / 1000000.0:.6f}REDACTED_4158{end_us / 1000000.0:.6f}'
    decoded = subprocess.run(['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_1015', str(path), 'REDACTED_1057', 'REDACTED_1463', 'REDACTED_1071', 'REDACTED_4147', audio_filter, 'REDACTED_1072', '1', 'REDACTED_1064', '16000', 'REDACTED_1068', 's16le', 'REDACTED_2406'], capture_output=True, check=False)
    if decoded.returncode:
        raise SmartEditError('REDACTED_5460' + decoded.stderr.decode(errors='replace'))
    pcm = np.frombuffer(decoded.stdout, dtype='REDACTED_5461').astype(np.float32) / 32768.0
    expected = round((end_us - start_us) * 16000 / 1000000.0)
    if abs(len(pcm) - expected) > 160:
        raise SmartEditError('REDACTED_5462')
    cells = []
    for offset in range(0, len(pcm), 160):
        chunk = pcm[offset:offset + 160]
        cells.append({'start_us': start_us + round(offset * 1000000.0 / 16000), 'end_us': min(end_us, start_us + round((offset + len(chunk)) * 1000000.0 / 16000)), 'peak': round(float(np.max(np.abs(chunk))), 6), 'rms': round(float(np.sqrt(np.mean(chunk * chunk))), 6)})
    vad = _nonspeech_ranges_from_vad(path, start_us, end_us - start_us, decoded_pcm=pcm)
    vad['ranges'] = [list(r) for r in vad['ranges']]
    if vad['status'] in {'backend_unavailable', 'decode_failed', 'empty_audio'}:
        raise SmartEditError('REDACTED_5463' + vad['status'])
    video = next((s for s in media.get('streams', []) if s.get('codec_type') == 'video'), None)
    return {'cells': cells, 'sample_rate': 16000, 'pcm_sha256': hashlib.sha256(decoded.stdout).hexdigest(), 'video': {'fps': video.get('avg_frame_rate') or video.get('r_frame_rate')} if video else None, 'vad_evidence': vad, 'locator': 'media_clock_vad_and_peak_candidates_v2'}

def _reiyo_pause_source_identity(path, start_us, end_us, row):
    stat = path.stat()
    return {'path': str(path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'source_start_us': start_us, 'source_end_us': end_us, 'method': 'reiyo_sound_edges_v1', 'locator_version': 2, 'context': {key: row.get(key) for key in ('text', 'semantic_text', 'transcript_segments', 'protected_source_ranges', 'onset_protection')}}

def _reiyo_pause_write(path, payload):
    try:
        from scripts.aheng_stage_contracts import write_json_batch
    except ImportError:
        from aheng_stage_contracts import write_json_batch
    write_json_batch({path: payload}, allowed_root=path.parent)

def plan_authorized_pause_cleanup(segments, *, pacing_profile='reiyo', noise_db=None):
    from fractions import Fraction
    results, total_removed = ([], 0)
    for index, source_row in enumerate(segments):
        row = copy.deepcopy(source_row)
        path = Path(str(row.get('path') or row.get('file') or '')).expanduser().resolve()
        a, b = (int(row.get('source_start_us', -1)), int(row.get('source_end_us', -1)))
        if not path.is_file() or a < 0 or b <= a:
            raise SmartEditError(f'REDACTED_5437{index}REDACTED_5464')
        identity = _reiyo_pause_source_identity(path, a, b, row)
        key = hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]
        analysis_root = Path(row.get('pause_analysis_root') or path.parent / 'REDACTED_3115')
        directory = analysis_root.resolve() / key
        directory.mkdir(parents=True, exist_ok=True)
        receipt_path = directory / 'compiled.json'
        if receipt_path.is_file():
            cached = json.loads(receipt_path.read_text(encoding='utf-8-sig'))
            if cached.get('identity') == identity and cached.get('result', {}).get('pause_cleanup', {}).get('contract_version') == PAUSE_CLEANUP_CONTRACT_VERSION:
                result = copy.deepcopy(cached['result'])
                result['id'] = str(row.get('id') or row.get('candidate_id') or f'REDACTED_5465{index + 1}')
                results.append(result)
                total_removed += result['removed_duration_us']
                continue
        signal_path = directory / 'signal.json'
        if signal_path.is_file():
            saved = json.loads(signal_path.read_text(encoding='utf-8-sig'))
            signal = saved['signal'] if saved.get('identity') == identity else None
        else:
            signal = None
        if signal is None:
            signal = _reiyo_pause_signal(path, a, b)
            _reiyo_pause_write(signal_path, {'identity': identity, 'signal': signal})
        vad = signal.get('vad_evidence', {})
        if vad.get('status') not in {'speech_detected', 'no_speech_detected'}:
            raise SmartEditError('REDACTED_5463' + str(vad.get('status')))
        decisions, speech, cursor = ([], [], a)
        protected = [(int(item['source_start_us']), int(item['source_end_us'])) for item in row.get('protected_source_ranges', [])]
        gaps = _subtract_time_ranges(vad['ranges'] if vad['status'] == 'speech_detected' else [], protected)
        for left, right in gaps:
            if not cursor <= left < right <= b:
                raise SmartEditError('REDACTED_5466')
            if cursor < left:
                speech.append({'start_us': cursor, 'end_us': left})
            decisions.append({'id': f'REDACTED_5467{len(decisions) + 1}', 'action': 'remove', 'disposition': 'excess_blank', 'remove_start_us': left, 'remove_end_us': right, 'reason': 'source_vad_nonspeech', 'decision_source': 'vad_nonspeech_auto_v1'})
            cursor = right
        if vad['status'] == 'speech_detected' and cursor < b:
            speech.append({'start_us': cursor, 'end_us': b})
        if vad['status'] == 'speech_detected' and (not speech):
            raise SmartEditError('REDACTED_5468')
        fps = Fraction(signal['video']['fps']) if signal['video'] else None
        if fps is not None and fps <= 0:
            raise SmartEditError('REDACTED_5469')
        removed = []
        for decision in decisions:
            left, right = (decision['remove_start_us'], decision['remove_end_us'])
            if fps:
                tick = Fraction(1000000, 1) / fps
                left = left if left == a else round(math.ceil(Fraction(left, 1) / tick) * tick)
                right = right if right == b else round(math.floor(Fraction(right, 1) / tick) * tick)
            if right <= left:
                decision['frame_result'] = 'kept_no_complete_deletable_frame'
                continue
            removed.append({'kind': 'leading_nonspeech' if left == a else 'trailing_nonspeech' if right == b else 'vad_nonspeech', 'source_start_us': left, 'source_end_us': right, 'detected_silence_start_us': decision['remove_start_us'], 'detected_silence_end_us': decision['remove_end_us'], 'retained_pause_us': decision['remove_end_us'] - decision['remove_start_us'] - (right - left), 'review_id': decision['id'], 'reason': decision['reason']})
        removed.sort(key=lambda r: r['source_start_us'])
        cursor, retained = (a, [])
        for removal in removed:
            left, right = (removal['source_start_us'], removal['source_end_us'])
            if left < cursor:
                raise SmartEditError('REDACTED_5470')
            if cursor < left:
                retained.append({'source_start_us': cursor, 'source_end_us': left})
            cursor = right
        if cursor < b:
            retained.append({'source_start_us': cursor, 'source_end_us': b})
        if not retained:
            raise SmartEditError('REDACTED_5471')
        if _reiyo_pause_source_identity(path, a, b, row) != identity:
            raise SmartEditError('REDACTED_5472')
        kept = sum((r['source_end_us'] - r['source_start_us'] for r in retained))
        cleanup = {'contract_version': PAUSE_CLEANUP_CONTRACT_VERSION, 'method': 'reiyo_sound_edges_v1', 'pacing_profile': 'source_vad_speech_join', 'legacy_profile_argument': pacing_profile, 'input_identity': identity, 'user_authorized': True, 'word_deletions': False, 'human_listened': False, 'final_user_listening_required': False, 'review_status': 'automatic_vad_applied', 'decision_source': 'vad_nonspeech_auto_v1', 'detection_status': 'deletable_pauses_found' if removed else 'no_positive_source_detection_retained' if vad['status'] == 'no_speech_detected' else 'no_deletable_vad_gaps', 'removed_ranges': removed, 'decisions': decisions, 'unresolved_ids': [], 'speech_protection_ranges': speech, 'signal_report': str(signal_path), 'pcm_sha256': signal['pcm_sha256'], 'vad_evidence': signal.get('vad_evidence', {}), 'frame_evidence': [], 'available_source_range': {'start_us': a, 'end_us': b}}
        result = {'id': str(row.get('id') or row.get('candidate_id') or f'REDACTED_5465{index + 1}'), 'path': str(path), 'source_start_us': a, 'source_end_us': b, 'source_ranges': retained, 'kept_source_duration_us': kept, 'removed_duration_us': b - a - kept, 'pause_cleanup': cleanup}
        cleanup['final_cut_audit'] = reiyo_final_cut_audit(retained, [cleanup])
        _reiyo_pause_write(receipt_path, {'identity': identity, 'result': result})
        results.append(result)
        total_removed += result['removed_duration_us']
    return {'schema_version': PAUSE_CLEANUP_CONTRACT_VERSION, 'operation': 'reiyo_sound_edge_pause_cleanup', 'pacing_profile': 'source_vad_speech_join', 'word_deletions': False, 'final_user_listening_required': False, 'total_removed_duration_us': total_removed, 'segments': results}

def reiyo_final_cut_audit(source_ranges, cleanups):
    intervals = [(int(r['source_start_us']), int(r['source_end_us'])) for r in source_ranges]
    if not intervals or any((b <= a for a, b in intervals)):
        raise SmartEditError('REDACTED_5473')
    reports, observations = ([], [])
    for cleanup in cleanups:
        if cleanup.get('method') != 'reiyo_sound_edges_v1':
            continue
        path = Path(cleanup['signal_report'])
        saved = json.loads(path.read_text(encoding='utf-8-sig'))
        if saved.get('identity') != cleanup['input_identity'] or saved['signal']['pcm_sha256'] != cleanup['pcm_sha256']:
            raise SmartEditError('REDACTED_5474')
        reports.append({'path': str(path), 'pcm_sha256': cleanup['pcm_sha256']})
        observations.extend(saved['signal']['cells'])
    unique = {(c['start_us'], c['end_us']): c for c in observations}
    cells = sorted(unique.values(), key=lambda c: c['start_us'])

    def context(left, right):
        return [c for c in cells if max(left, c['start_us']) < min(right, c['end_us'])]
    seams = []
    for index, ((la, lb), (ra, rb)) in enumerate(zip(intervals, intervals[1:])):
        left, right = (context(max(la, lb - 650000), lb), context(ra, min(rb, ra + 650000)))
        decisions = [copy.deepcopy(d) for cleanup in cleanups for d in cleanup.get('decisions', []) if any((r.get('review_id') == d['id'] and r['source_start_us'] == lb and (r['source_end_us'] == ra) for r in cleanup.get('removed_ranges', [])))]
        seams.append({'index': index, 'left_source_end_us': lb, 'right_source_start_us': ra, 'left_context': left, 'right_context': right, 'related_decisions': decisions, 'status': 'signal_context_available' if left and right else 'context_missing', 'human_listened': False})
    signature = hashlib.sha256(json.dumps({'ranges': intervals, 'reports': reports}, sort_keys=True).encode()).hexdigest()
    return {'cut_signature': signature, 'source_ranges': [list(r) for r in intervals], 'all_retained_spans': [{'start_us': a, 'end_us': b, 'head': context(a, min(b, a + 650000)), 'tail': context(max(a, b - 650000), b)} for a, b in intervals], 'all_seams': seams, 'signal_reports': reports, 'human_listened': False, 'native_playback_verified': False, 'final_acceptance': 'pending'}

def plan_caption_emphasis(segments: list[dict[str, Any]], *, max_chars: int=12) -> dict[str, Any]:
    cards = []
    for row in sorted(segments, key=lambda item: float(item['start'])):
        text = re.sub('REDACTED_111', '', str(row.get('text', '')))
        if not text:
            continue
        units = [text[index:index + max_chars] for index in range(0, len(text), max_chars)]
        span = (float(row['end']) - float(row['start'])) / len(units)
        for index, unit in enumerate(units):
            emphasis = []
            for match in re.finditer('REDACTED_5475', unit):
                emphasis.append({'text': match.group(0), 'kind': 'number', 'font_size_scale': 1.15})
            for marker in ('REDACTED_5244', 'REDACTED_5278', 'REDACTED_5277', 'REDACTED_5282', 'REDACTED_5476'):
                if marker in unit:
                    emphasis.append({'text': marker, 'kind': 'contrast_or_action', 'font_size_scale': 1.12})
            start = float(row['start']) + index * span
            cards.append({'start': round(start, 3), 'end': round(start + span, 3), 'text': unit, 'emphasis': emphasis})
    return {'schema_version': 1, 'pacing': 'phrase', 'cards': cards}

def plan_hooks(segments: list[dict[str, Any]], *, limit: int=5) -> list[dict[str, Any]]:
    candidates = []
    for row in segments:
        text = str(row.get('text', '')).strip()
        score = sum((2 for marker in HOOK_MARKERS if marker in text))
        score += 2 if re.search('REDACTED_5436', text) else 0
        score += 1 if 'REDACTED_4839' in text or '?' in text else 0
        if score:
            candidates.append({'source_start': float(row['start']), 'source_end': float(row['end']), 'text': text, 'score': score, 'requires_complete_context_review': True})
    return sorted(candidates, key=lambda row: (-row['score'], row['source_start']))[:limit]

def plan_ducking(anchor_ranges: list[dict[str, Any]], *, total_seconds: float, duck_db: float=-12.0, attack_seconds: float=0.15, release_seconds: float=0.25) -> dict[str, Any]:
    points = [{'time': 0.0, 'gain_db': 0.0}]
    for row in sorted(anchor_ranges, key=lambda item: float(item['start'])):
        start, end = (float(row['start']), float(row['end']))
        if end <= start:
            raise SmartEditError('REDACTED_5477')
        points.extend([{'time': round(max(0.0, start - attack_seconds), 3), 'gain_db': 0.0}, {'time': round(start, 3), 'gain_db': duck_db}, {'time': round(end, 3), 'gain_db': duck_db}, {'time': round(min(total_seconds, end + release_seconds), 3), 'gain_db': 0.0}])
    points.append({'time': round(total_seconds, 3), 'gain_db': 0.0})
    deduped = []
    for point in sorted(points, key=lambda item: item['time']):
        if deduped and point['time'] == deduped[-1]['time']:
            deduped[-1] = point
        else:
            deduped.append(point)
    return {'schema_version': 1, 'anchor_role': 'final_voice', 'follower_role': 'bgm', 'points': deduped}

def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def main(argv: list[str] | None=None) -> int:
    parser = argparse.ArgumentParser(description='REDACTED_5478')
    subparsers = parser.add_subparsers(dest='command', required=True)
    sync = subparsers.add_parser('REDACTED_2930')
    sync.add_argument('REDACTED_1552', type=Path, required=True)
    sync.add_argument('REDACTED_2741')
    sync.add_argument('REDACTED_5479', type=float)
    speech = subparsers.add_parser('REDACTED_2928')
    speech.add_argument('REDACTED_1552', type=Path, required=True)
    speech.add_argument('REDACTED_5480', action='store_true')
    speech.add_argument('REDACTED_5481', type=int, default=12)
    pause = subparsers.add_parser('REDACTED_2929')
    pause.add_argument('REDACTED_1552', type=Path, required=True)
    pause.add_argument('REDACTED_820', type=Path)
    pause.add_argument('REDACTED_5482', choices=PAUSE_PROFILE_NAMES, default='reiyo', help='REDACTED_5483')
    pause.add_argument('REDACTED_5484', type=float)
    duck = subparsers.add_parser('REDACTED_5485')
    duck.add_argument('REDACTED_1552', type=Path, required=True)
    duck.add_argument('REDACTED_2701', type=float, required=True)
    args = parser.parse_args(argv)
    payload = _read(args.input) if hasattr(args, 'input') else None
    if args.command == 'REDACTED_2930':
        try:
            from .aheng_multicam_sync import MulticamSyncError, transcript_offsets
        except ImportError:
            from aheng_multicam_sync import MulticamSyncError, transcript_offsets
        try:
            result = transcript_offsets(payload, reference=args.reference, fps=args.fps)
        except MulticamSyncError as exc:
            raise SmartEditError(str(exc)) from exc
    elif args.command == 'REDACTED_2928':
        segments = payload.get('segments', payload) if isinstance(payload, dict) else payload
        result = {'cleanup': plan_speech_edit(segments, human_reviewed=args.human_reviewed), 'hook_candidates': plan_hooks(segments), 'captions': plan_caption_emphasis(segments, max_chars=args.max_caption_chars)}
    elif args.command == 'REDACTED_2929':
        segments = payload.get('segments', payload) if isinstance(payload, dict) else payload
        result = plan_authorized_pause_cleanup(segments, pacing_profile=args.pacing_profile, noise_db=args.noise_db)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    else:
        ranges = payload.get('anchor_ranges', payload) if isinstance(payload, dict) else payload
        result = plan_ducking(ranges, total_seconds=args.duration)
    print(json.dumps({'ok': True, 'data': result}, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (SmartEditError, OSError, json.JSONDecodeError, KeyError) as exc:
        raise SystemExit(str(exc)) from exc
