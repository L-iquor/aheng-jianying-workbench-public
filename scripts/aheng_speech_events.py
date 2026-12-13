from __future__ import annotations
import copy
from difflib import SequenceMatcher
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Any
try:
    from scripts.aheng_material_inputs import indexed_audio_range_us
except ImportError:
    from aheng_material_inputs import indexed_audio_range_us
EVENT_SEMANTIC_BINDING_VERSION = 4

def _normalized_text_positions(text: str) -> tuple[str, list[int]]:
    characters: list[str] = []
    positions: list[int] = []
    for index, character in enumerate(str(text)):
        if re.match('REDACTED_5497', character):
            characters.append(character.casefold())
            positions.append(index)
    return (''.join(characters), positions)

def _unique_text_reference(source_text: str, selected_text: str) -> dict[str, Any] | None:
    exact_start = source_text.find(selected_text)
    if exact_start >= 0 and source_text.find(selected_text, exact_start + 1) < 0:
        return {'mode': 'transcript_character_range', 'transcript_character_start': exact_start, 'transcript_character_end': exact_start + len(selected_text), 'text': selected_text}
    source, positions = _normalized_text_positions(source_text)
    selected, _selected_positions = _normalized_text_positions(selected_text)
    if not source or not selected:
        return None
    start = source.find(selected)
    if start < 0 or source.find(selected, start + 1) >= 0:
        return None
    raw_start = positions[start]
    raw_end = positions[start + len(selected) - 1] + 1
    return {'mode': 'transcript_character_range', 'transcript_character_start': raw_start, 'transcript_character_end': raw_end, 'text': source_text[raw_start:raw_end]}

def _ordered_locator_text_references(source_text: str, locators: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    source, positions = _normalized_text_positions(source_text)
    if not source or len(locators) < 2:
        return {}
    spans: list[dict[str, Any]] = []
    for locator_index, locator in enumerate(locators):
        if not isinstance(locator, dict):
            return {}
        locator_text, _ = _normalized_text_positions(str(locator.get('provisional_text', '')))
        if not locator_text:
            return {}
        blocks = [block for block in SequenceMatcher(None, source, locator_text, autojunk=False).get_matching_blocks() if block.size >= 2]
        matched = sum((block.size for block in blocks))
        if matched < 2 or matched / len(locator_text) < 0.45:
            return {}
        start = min((block.a for block in blocks))
        end = max((block.a + block.size for block in blocks))
        spans.append({'locator_index': locator_index, 'start': start, 'end': end, 'confidence': round(matched / len(locator_text), 4), 'locator_length': len(locator_text), 'locator_text': locator_text})
    for previous, current in zip(spans, spans[1:]):
        previous_end = int(previous['end'])
        current_start = int(current['start'])
        overlap = previous_end - current_start
        if overlap > 3:
            return {}
        if overlap > 0:
            boundary = current_start
            if boundary <= int(previous['start']) or boundary >= int(current['end']):
                return {}
            previous['end'] = boundary
            current['start'] = boundary
            previous_end = boundary
            current_start = boundary
        gap = current_start - previous_end
        maximum_context_gap = max(12, round(max(int(previous['locator_length']), int(current['locator_length'])) * 0.5))
        if gap > maximum_context_gap:
            return {}
        if gap <= 2:
            gap_text = source[previous_end:current_start]
            previous_tail = str(previous['locator_text'])[-gap:]
            current_head = str(current['locator_text'])[:gap]
            previous_similarity = SequenceMatcher(None, gap_text, previous_tail, autojunk=False).ratio()
            current_similarity = SequenceMatcher(None, gap_text, current_head, autojunk=False).ratio()
            if current_similarity > previous_similarity:
                current['start'] = int(previous['end'])
            else:
                previous['end'] = int(current['start'])
        else:
            current['start'] = int(previous['end'])
    leading_gap = int(spans[0]['start'])
    trailing_gap = len(source) - int(spans[-1]['end'])
    if leading_gap > 12 or trailing_gap > 12:
        return {}
    spans[0]['start'] = 0
    spans[-1]['end'] = len(source)
    result: dict[int, dict[str, Any]] = {}
    for span in spans:
        normalized_start = int(span['start'])
        normalized_end = int(span['end'])
        raw_start = positions[normalized_start]
        raw_end = positions[normalized_end - 1] + 1
        result[int(span['locator_index'])] = {'mode': 'transcript_character_range', 'transcript_character_start': raw_start, 'transcript_character_end': raw_end, 'text': source_text[raw_start:raw_end], 'projection_basis': 'ordered_locator_text_alignment', 'projection_confidence': span['confidence']}
    return result

def _ordered_partial_locator_text_references(source_text: str, locators: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    source, positions = _normalized_text_positions(source_text)
    if not source or len(locators) < 2:
        return {}
    cursor = 0
    result: dict[int, dict[str, Any]] = {}
    for locator_index, locator in enumerate(locators):
        if not isinstance(locator, dict):
            continue
        locator_text, _ = _normalized_text_positions(str(locator.get('provisional_text', '')))
        if len(locator_text) < 2 or cursor >= len(source):
            continue
        exact_start = source.find(locator_text, cursor)
        if exact_start >= 0:
            start, end = (exact_start, exact_start + len(locator_text))
            confidence = 1.0
        else:
            remaining = source[cursor:]
            blocks = [block for block in SequenceMatcher(None, remaining, locator_text, autojunk=False).get_matching_blocks() if block.size >= 2]
            matched = sum((block.size for block in blocks))
            if matched < 2 or matched / len(locator_text) < 0.55:
                continue
            start = cursor + min((block.a for block in blocks))
            end = cursor + max((block.a + block.size for block in blocks))
            if end - start > max(12, round(len(locator_text) * 2.5)):
                continue
            confidence = round(matched / len(locator_text), 4)
        if end <= start:
            continue
        raw_start = positions[start]
        raw_end = positions[end - 1] + 1
        result[locator_index] = {'mode': 'transcript_character_range', 'transcript_character_start': raw_start, 'transcript_character_end': raw_end, 'text': source_text[raw_start:raw_end], 'projection_basis': 'ordered_partial_locator_text_alignment', 'projection_confidence': confidence}
        cursor = end
    return result

def _isolated_input_text_reference(source_text: str, chunks: list[dict[str, Any]], locators: list[dict[str, Any]], locator_index: int) -> dict[str, Any] | None:
    owners: list[list[int]] = []
    for locator in locators:
        if not isinstance(locator, dict) or locator.get('timing_precision') == 'source_range_pending_precise_location':
            return None
        try:
            start = min(float(locator['suggested_source_start']), float(locator['detected_speech_start'])) * 1000000
            end = max(float(locator['suggested_source_end']), float(locator['detected_speech_end'])) * 1000000
        except (KeyError, TypeError, ValueError):
            return None
        owners.append([i for i, chunk in enumerate(chunks) if chunk['input_range']['source_start_us'] < end and chunk['input_range']['source_end_us'] > start])
    if not 0 <= locator_index < len(owners) or len(owners[locator_index]) != 1:
        return None
    chunk_index = owners[locator_index][0]
    if sum((chunk_index in row for row in owners)) != 1:
        return None
    chunk = chunks[chunk_index]
    bounds = chunk['input_range']
    if any((i != chunk_index and other['input_range']['source_start_us'] < bounds['source_end_us'] and (other['input_range']['source_end_us'] > bounds['source_start_us']) for i, other in enumerate(chunks))):
        return None
    reference = _unique_text_reference(source_text, str(chunk['text']))
    if reference is None:
        return None
    return {**reference, 'projection_basis': 'isolated_input_single_locator_semantics'}

def event_semantic_binding(index_item: dict[str, Any], locator: dict[str, Any] | None=None, *, locator_index: int | None=None, selected_text: str='') -> dict[str, Any]:
    review = index_item.get('semantic_transcription_review', {})
    accepted = isinstance(review, dict) and review.get('status') == 'accepted'
    raw_chunks: list[dict[str, Any]] = []
    raw_texts: list[str] = []
    if accepted:
        for chunk_index, chunk in enumerate(review.get('chunks', [])):
            if not isinstance(chunk, dict):
                continue
            try:
                start_us = round(float(chunk.get('source_start', -1)) * 1000000)
                end_us = round(float(chunk.get('source_end', -1)) * 1000000)
            except (TypeError, ValueError):
                continue
            if start_us < 0 or end_us <= start_us:
                continue
            text = str(chunk.get('text', '')).strip()
            raw_chunks.append({'chunk_index': chunk_index, 'text': text, 'input_range': {'source_start_us': start_us, 'source_end_us': end_us}})
            if text:
                raw_texts.append(text)
    accepted_raw_text = str(review.get('transcript') or ' '.join(raw_texts)) if accepted else ''
    raw_text = accepted_raw_text if re.sub('REDACTED_5498', '', accepted_raw_text, flags=re.UNICODE) else ''
    locator_range: dict[str, Any] | None = None
    related_chunk_indices: list[int] = []
    if locator is not None:
        try:
            audio_start_us, audio_end_us = indexed_audio_range_us(index_item)
            suggested_start_us = round(float(locator.get('suggested_source_start')) * 1000000)
            suggested_end_us = round(float(locator.get('suggested_source_end')) * 1000000)
            detected_start_us = round(float(locator.get('detected_speech_start')) * 1000000)
            detected_end_us = round(float(locator.get('detected_speech_end')) * 1000000)
            locator_start_us = max(audio_start_us, min(suggested_start_us, detected_start_us))
            locator_end_us = min(audio_end_us, max(suggested_end_us, detected_end_us))
            if locator_end_us > locator_start_us:
                locator_range = {'source_start_us': locator_start_us, 'source_end_us': locator_end_us, 'timing_source': 'fun_asr_input_source_range_not_word_timing' if locator.get('timing_precision') == 'source_range_pending_precise_location' else 'faster_whisper_sentence_range_not_word_timing' if locator.get('timing_precision') == 'segment_range_pending_word_location' else 'faster_whisper_vad_guarded_locator'}
                related_chunk_indices = [int(chunk['chunk_index']) for chunk in raw_chunks if int(chunk['input_range']['source_end_us']) > locator_start_us and int(chunk['input_range']['source_start_us']) < locator_end_us]
        except (TypeError, ValueError):
            locator_range = None
    locators = index_item.get('speech_locator_review', {}).get('segments', [])
    locator_count = len(locators) if isinstance(locators, list) else 0
    chosen = str(selected_text).strip()
    chosen_is_complete_source = bool(chosen and raw_text) and _normalized_text_positions(chosen)[0] == _normalized_text_positions(raw_text)[0]
    text_reference = _unique_text_reference(raw_text, chosen) if chosen and (not (locator_count > 1 and chosen_is_complete_source)) else None
    if text_reference is None and locator is not None and isinstance(locator_index, int) and isinstance(locators, list) and (locator_count > 1):
        text_reference = _isolated_input_text_reference(raw_text, raw_chunks, locators, locator_index)
        if text_reference is None:
            ordered_references = _ordered_locator_text_references(raw_text, locators)
            if not ordered_references:
                ordered_references = _ordered_partial_locator_text_references(raw_text, locators)
            text_reference = ordered_references.get(locator_index)
    if text_reference is not None:
        text_reference['related_chunk_indices'] = related_chunk_indices
        text_reference['context_owner'] = locator_index in {None, 0}
    elif locator is None:
        text_reference = {'mode': 'complete_source', 'text': raw_text, 'related_chunk_indices': [int(row['chunk_index']) for row in raw_chunks]}
    elif raw_text and locator_count == 1:
        related_chunk_indices = [int(row['chunk_index']) for row in raw_chunks]
        text_reference = {'mode': 'source_context', 'text': raw_text, 'related_chunk_indices': related_chunk_indices, 'context_owner': True}
    else:
        text_reference = {'mode': 'source_context' if raw_text else 'none', 'text': raw_text if raw_text and locator_index == 0 else '', 'related_chunk_indices': related_chunk_indices, 'context_owner': bool(raw_text and locator_index == 0)}
    if (text_reference.get('mode') == 'source_context' or chosen_is_complete_source) and text_reference.get('context_owner') is True and (str(text_reference.get('text', '')) == raw_text):
        related_chunk_indices = [int(row['chunk_index']) for row in raw_chunks]
        text_reference['related_chunk_indices'] = related_chunk_indices
    if locator is not None and index_item.get('contextual_take_review'):
        try:
            from scripts.aheng_prestory_roughcut import take_structure_review, RETAINED_TAKE_CLASSIFICATIONS, CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS
        except ImportError:
            from aheng_prestory_roughcut import take_structure_review, RETAINED_TAKE_CLASSIFICATIONS, CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS
        take_review = take_structure_review(index_item)
        roughcut = index_item.get('prestory_roughcut', {})
        prefix = roughcut.get('confirmed_prefix_exclusion') if isinstance(roughcut, dict) else None
        if isinstance(take_review, dict) and take_review.get('classification') in RETAINED_TAKE_CLASSIFICATIONS and (roughcut.get('take_structure_review') == take_review) and (take_review.get('classification') != 'complete_take_with_failed_surroundings' or isinstance(roughcut.get('confirmed_take_end'), dict)) and (isinstance(prefix, dict) and prefix.get('classification') in CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS or take_review.get('retained_transcript_character_start') == 0):
            keep_start = int(take_review['retained_transcript_character_start'])
            keep_end = int(take_review.get('retained_transcript_character_end', len(raw_text)))
            reference_start = text_reference.get('transcript_character_start')
            reference_end = text_reference.get('transcript_character_end')
            if str(text_reference.get('text', '')) == raw_text:
                reference_start, reference_end = (0, len(raw_text))
            if isinstance(reference_start, int) and isinstance(reference_end, int):
                retained_start = max(keep_start, reference_start)
                retained_end = min(keep_end, reference_end)
                if retained_end > retained_start:
                    text_reference = {**text_reference, 'mode': 'transcript_character_range', 'transcript_character_start': retained_start, 'transcript_character_end': retained_end, 'text': raw_text[retained_start:retained_end], 'projection_basis': 'contextual_retained_take_character_range'}
                else:
                    text_reference = {'mode': 'none', 'text': '', 'related_chunk_indices': []}
                    related_chunk_indices = []
                chosen_is_complete_source = False
                if locator_range is not None:
                    retained_audio_start = max(int(locator_range['source_start_us']), int(prefix['source_end_us']) if isinstance(prefix, dict) else 0)
                    end_evidence = roughcut.get('confirmed_take_end') or {}
                    retained_audio_end = min(int(locator_range['source_end_us']), int(end_evidence.get('source_end_us', locator_range['source_end_us'])))
                    if retained_audio_start < retained_audio_end:
                        locator_range = {**locator_range, 'source_start_us': retained_audio_start, 'source_end_us': retained_audio_end}
                    else:
                        locator_range = None
                        text_reference = {'mode': 'none', 'text': '', 'related_chunk_indices': []}
                        related_chunk_indices = []
    transcript_ranges = [{'chunk_index': int(row['chunk_index']), 'source_start_us': int(row['input_range']['source_start_us']), 'source_end_us': int(row['input_range']['source_end_us']), 'text': str(row['text'])} for row in raw_chunks if locator is None or int(row['chunk_index']) in related_chunk_indices]
    coordinate_tolerance_us = 2000
    whole_event_covered = bool(locator_range and transcript_ranges) and all((int(row['source_start_us']) >= int(locator_range['source_start_us']) - coordinate_tolerance_us and int(row['source_end_us']) <= int(locator_range['source_end_us']) + coordinate_tolerance_us for row in transcript_ranges))
    timing_segments: list[dict[str, Any]] = []
    timing_words: list[dict[str, Any]] = []
    if locator_range is not None:
        for timing_segment in index_item.get('segments', []):
            if not isinstance(timing_segment, dict):
                continue
            try:
                timing_start_us = round(float(timing_segment.get('start', -1)) * 1000000)
                timing_end_us = round(float(timing_segment.get('end', -1)) * 1000000)
            except (TypeError, ValueError):
                continue
            if timing_end_us <= int(locator_range['source_start_us']) or timing_start_us >= int(locator_range['source_end_us']):
                continue
            timing_segments.append(timing_segment)
            for word in timing_segment.get('words', []):
                if not isinstance(word, dict):
                    continue
                try:
                    word_start_us = round(float(word.get('start', -1)) * 1000000)
                    word_end_us = round(float(word.get('end', -1)) * 1000000)
                except (TypeError, ValueError):
                    continue
                if word_end_us <= word_start_us:
                    continue
                timing_words.append({'text': str(word.get('word', '')), 'source_start_us': word_start_us, 'source_end_us': word_end_us})
    timing_text = ' '.join((str(row.get('text', '')).strip() for row in timing_segments if str(row.get('text', '')).strip())).strip()
    if not timing_text and locator is not None:
        timing_text = str(locator.get('provisional_text', '')).strip()
    event_text = str(text_reference.get('text', '')).strip()
    same_timing_text = bool(event_text and timing_text) and _normalized_text_positions(event_text)[0] == _normalized_text_positions(timing_text)[0]
    has_matched_word_positions = bool(same_timing_text and timing_words)
    owns_complete_input_text = bool(event_text and transcript_ranges) and _normalized_text_positions(event_text)[0] == _normalized_text_positions(''.join((str(row['text']) for row in transcript_ranges)))[0]
    supports_whole_event_audio = bool(locator is not None and (has_matched_word_positions or text_reference.get('projection_basis') == 'ordered_locator_text_alignment' or ((locator_count == 1 or owns_complete_input_text) and whole_event_covered)))
    supports_source_context_audio = bool(locator_count == 1 and (text_reference.get('mode') == 'source_context' or chosen_is_complete_source) and (text_reference.get('context_owner') is True) and event_text and transcript_ranges and ({int(row['chunk_index']) for row in transcript_ranges} == {int(row['chunk_index']) for row in raw_chunks}))
    supports_keep_original = bool(supports_whole_event_audio or supports_source_context_audio)
    locator_precision = str(locator.get('timing_precision', '') if isinstance(locator, dict) else '')
    position_basis = {'method': 'existing_faster_whisper_word_timing_text_match' if has_matched_word_positions else 'natural_event_locator_range' if supports_whole_event_audio and locator_precision == 'segment_range_pending_word_location' else 'whole_event_locator_range' if supports_whole_event_audio else 'whole_source_context_range' if supports_source_context_audio else 'locator_only_semantic_localization_pending' if locator is not None and event_text else 'source_context_only' if raw_text else 'unavailable', 'precision': 'REDACTED_5499' if has_matched_word_positions else 'natural_event_range' if supports_whole_event_audio and locator_precision == 'segment_range_pending_word_location' else 'whole_event_range' if supports_whole_event_audio else 'source_level_range' if supports_source_context_audio else 'locator_range_only' if locator is not None else 'source_range_only' if raw_text else 'none', 'semantic_timing_authority': False, 'audio_position_timing_authority': has_matched_word_positions, 'reference_text': timing_text, 'reference_words': timing_words, 'supports_keep_original': supports_keep_original, 'supports_trim_original': has_matched_word_positions}
    if index_item.get('REDACTED_1957', {}).get('status') == 'deferred_until_edit':
        try:
            from scripts.aheng_prestory_roughcut import take_structure_review
        except ImportError:
            from aheng_prestory_roughcut import take_structure_review
        take_review = take_structure_review(index_item)
        reference = text_reference if type(text_reference.get('transcript_character_start')) is int and type(text_reference.get('transcript_character_end')) is int else _unique_text_reference(raw_text, event_text) if event_text else None
        natural_take = bool(locator_range and reference and take_review and any((take['status'] == 'successful' and take['body_character_start'] <= reference['transcript_character_start'] and (reference['transcript_character_end'] <= take['transcript_character_end']) for take in take_review['takes'])))
        position_basis.update(method='locator_only_semantic_localization_pending' if natural_take else 'whole_source_context_range', precision='locator_range_only', audio_position_timing_authority=False, reference_words=[], supports_keep_original=False, supports_trim_original=False)
    try:
        from scripts.aheng_prestory_roughcut import source_start_retention, take_structure_review
    except ImportError:
        from aheng_prestory_roughcut import source_start_retention, take_structure_review
    retained_start = source_start_retention(index_item)
    if retained_start is not None and locator is not None:
        roughcut = index_item.get('prestory_roughcut', {})
        effective = take_structure_review(index_item)
        ranges = roughcut.get('retained_source_ranges', [])
        takes = (effective or {}).get('takes', [])
        kept_text = raw_text[:takes[0]['transcript_character_end']] if takes else ''
        if roughcut.get('status') == 'ready' and roughcut.get('take_structure_review') == effective and (len(ranges) == 1) and (ranges[0].get('source_start_us') == 0) and (event_text == kept_text):
            audio_start, audio_end = indexed_audio_range_us(index_item)
            retained_audio_range = {'source_start_us': max(audio_start, int(ranges[0]['source_start_us'])), 'source_end_us': min(audio_end, int(ranges[0]['source_end_us']))}
            if retained_audio_range['source_end_us'] <= retained_audio_range['source_start_us']:
                raise ValueError(f"{index_item.get('relative_path')}REDACTED_5500")
            locator_range = {**retained_audio_range, 'timing_source': 'user_retained_source_start'}
            position_basis.update(method='user_retained_source_start', precision='whole_event_range', timing_authority=True, audio_position_timing_authority=False, supports_keep_original=True, supports_trim_original=has_matched_word_positions, retained_source_range=copy.deepcopy(retained_audio_range), retained_text=event_text)
    if retained_start is None and locator is not None:
        effective = take_structure_review(index_item)
        takes = (effective or {}).get('takes', [])
        roughcut = index_item.get('prestory_roughcut') or {}
        audio_start, audio_end = indexed_audio_range_us(index_item)
        whole_range = {'source_start_us': 0, 'source_end_us': int(index_item.get('duration_us', 0))}
        identity = {key: index_item.get(key) for key in ('relative_path', 'bytes', 'modified_ns', 'duration_us')}
        if effective and effective.get('classification') == 'successful_source' and (len(takes) == 1) and (takes[0].get('status') == 'successful') and (takes[0].get('body_character_start') == 0) and (takes[0].get('transcript_character_end') == len(raw_text)) and (event_text == raw_text) and raw_text and (roughcut.get('status') == 'ready') and (roughcut.get('source_identity') == identity) and (audio_start <= 0 < whole_range['source_end_us'] <= audio_end) and (roughcut.get('retained_source_ranges') == [whole_range]) and (not roughcut.get('confirmed_prefix_exclusion')) and (not roughcut.get('confirmed_take_end')) and (roughcut.get('source_audio_disposition') == 'reviewed_source_ranges'):
            locator_range = {**whole_range, 'timing_source': 'complete_successful_source'}
            position_basis.update(method='complete_successful_source', precision='whole_event_range', supports_keep_original=True, retained_source_range=copy.deepcopy(whole_range), retained_text=event_text)
    source_context_id = 'REDACTED_5501' + str(index_item.get('relative_path') or index_item.get('file') or 'unknown').replace('\\', '/').casefold()
    original_review = index_item.get('raw_source_semantic_review')
    original_text, original_chunks = (accepted_raw_text, raw_chunks)
    if isinstance(original_review, dict):
        original_text = str(original_review.get('transcript', ''))
        original_chunks = [{'chunk_index': number, 'text': str(chunk.get('text', '')), 'input_range': {'source_start_us': round(float(chunk['source_start']) * 1000000), 'source_end_us': round(float(chunk['source_end']) * 1000000)}} for number, chunk in enumerate(original_review.get('chunks', []))]
    return {'schema_version': EVENT_SEMANTIC_BINDING_VERSION, 'semantic_text_source': 'fun_asr_nano' if accepted else None, 'timing_authority': False, 'scope': 'complete_source' if locator is None else 'event', 'raw_fun_asr': {'text': original_text if locator is None else '', 'chunks': original_chunks if locator is None else [], 'source_context_id': source_context_id}, 'source_context_ref': source_context_id if locator is not None else None, 'event_text_reference': text_reference, 'locator_range': locator_range, 'position_basis': position_basis, 'text': event_text, 'source_ranges': transcript_ranges}

def material_speech_source_range(index_item: dict[str, Any], locator: dict[str, Any], binding: dict[str, Any]) -> tuple[int, int]:
    try:
        from scripts.aheng_prestory_roughcut import CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS
    except ImportError:
        from aheng_prestory_roughcut import CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS
    audio_start, audio_end = indexed_audio_range_us(index_item)
    start = max(audio_start, round(float(locator['suggested_source_start']) * 1000000))
    end = min(audio_end, round(float(locator['suggested_source_end']) * 1000000))
    roughcut = index_item.get('prestory_roughcut') or {}
    prefix = roughcut.get('confirmed_prefix_exclusion') or {}
    if prefix.get('classification') in CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS and isinstance(prefix.get('source_end_us'), int):
        start = max(start, prefix['source_end_us'])
    tail = roughcut.get('confirmed_take_end') or {}
    if isinstance(tail.get('source_end_us'), int):
        end = min(end, tail['source_end_us'])
    if binding.get('position_basis', {}).get('method') in {'user_retained_source_start', 'complete_successful_source'}:
        retained = binding['locator_range']
        start, end = (int(retained['source_start_us']), int(retained['source_end_us']))
    if not audio_start <= start < end <= audio_end:
        raise ValueError(f"{index_item.get('relative_path')}REDACTED_5502")
    return (start, end)

def bind_saved_segment_semantics(index_item: dict[str, Any], segment: dict[str, Any]) -> dict[str, Any]:
    locator_index = segment.get('locator_index')
    locators = index_item.get('speech_locator_review', {}).get('segments', [])
    locator = locators[locator_index] if isinstance(locator_index, int) and (not isinstance(locator_index, bool)) and isinstance(locators, list) and (0 <= locator_index < len(locators)) and isinstance(locators[locator_index], dict) else None
    selected_text = ''
    if str(segment.get('semantic_text_source', '')) != 'faster_whisper_locator_fallback_nonlocal_fun_asr':
        selected_text = str(segment.get('semantic_primary_text') or '').strip()
    saved_binding = segment.get('semantic_binding', {})
    if selected_text and isinstance(locator_index, int) and (int(saved_binding.get('schema_version', 0)) < EVENT_SEMANTIC_BINDING_VERSION):
        source_text = str(index_item.get('semantic_transcription_review', {}).get('transcript', ''))
        old_refs = _ordered_locator_text_references(source_text, locators)
        if not old_refs:
            old_refs = _ordered_partial_locator_text_references(source_text, locators)
        old_text = str(old_refs.get(locator_index, {}).get('text', ''))
        if selected_text == old_text:
            selected_text = ''
    binding = event_semantic_binding(index_item, locator, locator_index=locator_index if isinstance(locator_index, int) else None, selected_text=selected_text)
    projected = copy.deepcopy(segment)
    projected['semantic_binding'] = binding
    projected['semantic_primary_text'] = str(binding.get('event_text_reference', {}).get('text', '')).strip()
    projected['semantic_text_source'] = binding.get('semantic_text_source')
    projected['semantic_source_ranges'] = copy.deepcopy(binding.get('source_ranges', []))
    projected['semantic_timing_authority'] = False
    if isinstance(binding.get('locator_range'), dict):
        projected['locator_range'] = copy.deepcopy(binding['locator_range'])
        if binding.get('position_basis', {}).get('method') == 'user_retained_source_start' or (binding.get('position_basis', {}).get('method') == 'complete_successful_source' and (not segment.get('transcription_corrections')) and (not segment.get('human_corrected_text'))):
            start, end = material_speech_source_range(index_item, locator, binding)
            projected.update(source_start_us=start, source_end_us=end)
    return projected

def project_registered_whole_take_range(saved: dict[str, Any], current: dict[str, Any], materials: dict[str, Any]) -> dict[str, Any]:
    position = (current.get('semantic_binding') or {}).get('position_basis') or {}
    current_range = current.get('source_range') or {}
    text = str(current.get('text', current.get('current_text', '')))
    if position.get('method') != 'complete_successful_source' or position.get('retained_source_range') != current_range or position.get('retained_text') != text:
        return saved
    event_id = str(current.get('source_event_id', ''))
    segment_id = str(current.get('speech_segment_id') or event_id.rpartition('::')[2])
    source_id = str(current.get('source_id') or event_id.removeprefix('REDACTED_1953').split('::', 1)[0])
    normalize = lambda value: str(value).replace('\\', '/').casefold()
    if normalize(saved.get('source_id', '')) != normalize(source_id):
        return saved
    reference = saved.get('source_event_id') or saved.get('candidate_id') or saved.get('material_candidate_id')
    claims = {str(row.get('candidate_id', '')) for row in materials.get('story_claims', []) if row.get('speech_segment_id') == segment_id and normalize(row.get('source_id', '')) == normalize(source_id)}
    if not segment_id or reference not in {event_id, *claims}:
        return saved
    span = saved.get('original_adoption_span')
    if span is not None:
        start, end = (span.get('transcript_character_start'), span.get('transcript_character_end'))
        if not (type(start) is int and type(end) is int and (0 <= start < end <= len(text))):
            return saved
        text = text[start:end]
    if str(saved.get('statement', '')) != text:
        return saved
    source = next((row for row in materials.get('materials', []) if normalize(row.get('file', '')) == normalize(source_id)), {})
    segment = next((row for row in source.get('speech_extraction_review', {}).get('segments', []) if row.get('speech_segment_id') == segment_id), {})
    if not segment or any((saved.get(key) != segment.get(key) for key in ('source_start_us', 'source_end_us'))):
        return saved
    return {**saved, **current_range}

def text_version(text: str) -> str:
    return hashlib.sha256(str(text).encode('utf-8')).hexdigest()[:20]

def transcription_correction_range_valid(current_text: str, character_start: int, character_end: int, replacement: str) -> bool:
    if not replacement.strip():
        return 0 <= character_start < character_end <= len(current_text)
    return 0 <= character_start <= character_end <= len(current_text)

def resolve_segment_text(segment: dict[str, Any], *, review: dict[str, Any] | None=None, explicit_review_text: str='') -> dict[str, Any]:
    review = review if isinstance(review, dict) else {}
    corrections = [row for row in segment.get('transcription_corrections', []) if isinstance(row, dict) and isinstance(row.get('corrected_text'), str)]
    correction = corrections[-1] if corrections else {}
    corrected = str(correction.get('corrected_text', '')).strip()
    listened = str(explicit_review_text).strip()
    if not listened:
        listened = str(segment.get('human_corrected_text') or '').strip()
    if not listened and review.get('human_listened') is True:
        listened = str(segment.get('heard_text') or segment.get('human_corrected_text') or '').strip()
    binding = segment.get('semantic_binding')
    if not isinstance(binding, dict):
        legacy_source = str(segment.get('semantic_text_source') or '').strip()
        legacy_fun_text = str(segment.get('semantic_primary_text') or '').strip() if legacy_source != 'faster_whisper_locator_fallback_nonlocal_fun_asr' else ''
        legacy_ranges = [row for row in segment.get('semantic_source_ranges', []) if isinstance(row, dict)]
        binding = {'schema_version': 0, 'semantic_text_source': 'fun_asr_nano' if legacy_fun_text else None, 'timing_authority': False, 'raw_fun_asr': {'text': legacy_fun_text, 'chunks': []}, 'event_text_reference': {'mode': 'legacy_event_text' if legacy_fun_text else 'none', 'text': legacy_fun_text}, 'locator_range': copy_locator_range(segment), 'position_basis': {'method': 'legacy_unverified', 'precision': 'locator_range_only', 'timing_authority': False, 'supports_keep_original': False, 'supports_trim_original': False}, 'text': legacy_fun_text, 'source_ranges': legacy_ranges}
    binding = copy.deepcopy(binding)
    if correction and (not corrected):
        binding['event_text_reference'] = {'mode': 'human_corrected_event_text', 'text': ''}
    elif corrected or listened:
        saved_position = binding.get('position_basis')
        binding['event_text_reference'] = {'mode': 'human_verified_event_text', 'text': corrected or listened}
        physically_registered = isinstance(saved_position, dict) and saved_position.get('method') in {'user_retained_source_start', 'complete_successful_source'} and (saved_position.get('timing_authority') is True)
        empty_event_insert = any((str(row.get('original_text', '')) == '' and int(row.get('character_start', -1)) == 0 and (int(row.get('character_end', -1)) == 0) for row in corrections)) and isinstance(saved_position, dict) and bool(saved_position.get('reference_words'))
        binding['position_basis'] = {**(saved_position if isinstance(saved_position, dict) else {}), **({'method': 'human_verified_event_range', 'precision': 'human_verified_event_range', 'timing_authority': True, 'supports_keep_original': True, 'supports_trim_original': False} if empty_event_insert else {'retained_text': corrected or listened} if physically_registered else {'method': 'human_verified_text_onset_pending', 'precision': 'locator_range_only', 'timing_authority': False, 'audio_position_timing_authority': False, 'supports_keep_original': False, 'supports_trim_original': True})}
    fun_text = str(binding.get('event_text_reference', {}).get('text') if isinstance(binding.get('event_text_reference'), dict) else binding.get('text', '')).strip()
    raw_fun = binding.get('raw_fun_asr', {})
    raw_fun_text = str(raw_fun.get('text', '') if isinstance(raw_fun, dict) else '').strip()
    has_source_context = bool(raw_fun_text or str(binding.get('source_context_ref') or '').strip())
    fun_ranges = [row for row in binding.get('source_ranges', []) if isinstance(row, dict)]
    current = corrected if correction else listened or fun_text
    authority = 'explicit_human_correction' if correction else 'human_listened_verbatim' if listened else 'fun_asr_semantic' if current else 'unresolved'
    locator = str(segment.get('provisional_text') or '').strip()
    position_basis = binding.get('position_basis', {})
    has_audio_position = bool(isinstance(position_basis, dict) and (position_basis.get('audio_position_timing_authority') is True or position_basis.get('timing_authority') is True))
    return {'current_text': current, 'text_version': text_version(current), 'authority': authority, 'correction': correction or None, 'raw_fun_asr_text': raw_fun_text or fun_text, 'raw_fun_asr_source_ranges': fun_ranges, 'semantic_binding': binding, 'semantic_availability': 'semantic_with_precise_position' if current and has_audio_position else 'semantic_with_source_level_position' if current or has_source_context else 'no_event_semantics', 'unresolved_candidates': [locator] if not current and locator else [], 'timing_text': locator, 'timing_authority': False}

def copy_locator_range(segment: dict[str, Any]) -> dict[str, Any] | None:
    locator = segment.get('locator_range')
    if isinstance(locator, dict):
        return dict(locator)
    start_us = int(segment.get('source_start_us', -1))
    end_us = int(segment.get('source_end_us', -1))
    if start_us < 0 or end_us <= start_us:
        return None
    return {'source_start_us': start_us, 'source_end_us': end_us, 'timing_source': 'saved_material_segment'}

def question_identity(event_id: str, current_text_version: str) -> str:
    payload = json.dumps({'event_id': str(event_id), 'text_version': str(current_text_version)}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()[:20]

def pending_transcription_questions(segment: dict[str, Any], *, resolved: dict[str, Any] | None=None) -> list[dict[str, Any]]:
    quotes = segment.get('transcription_questions') or []
    issue = str(segment.get('review_issue') or segment.get('listening_review_issue') or '')
    if not quotes and 'REDACTED_1965' not in issue:
        return []
    resolved = resolved if resolved is not None else resolve_segment_text(segment)
    current = str(resolved['current_text'])
    edits = segment.get('transcription_corrections') or []
    disposition = next((e.get('take_status') for e in reversed(edits) if e.get('take_status')), '')
    if segment.get('availability') == 'reject' or disposition in {'failed', 'visual_only'}:
        return []
    if not quotes:
        if 'REDACTED_1965' in issue and resolved.get('authority') not in {'human_listened_verbatim', 'explicit_human_correction'}:
            return [{'character_start': 0, 'character_end': len(current), 'text': current}]
        return []
    if resolved.get('authority') == 'human_listened_verbatim':
        return []
    original = str(edits[0]['original_text']) if edits else current
    ranges = []
    for quote in quotes:
        if not isinstance(quote, str) or not quote.strip() or quote not in original:
            raise ValueError('REDACTED_5503')
        start = original.find(quote)
        while start >= 0:
            ranges.append((start, start + len(quote)))
            start = original.find(quote, start + len(quote))
    for edit in edits:
        a, b = (int(edit['character_start']), int(edit['character_end']))
        replacement = str(edit['replacement_text'])
        if edit['original_text'] != original or edit['original_text_version'] != text_version(original) or (not 0 <= a <= b <= len(original)):
            raise ValueError('REDACTED_5504')
        updated = original[:a] + replacement + original[b:]
        if edit['corrected_text'] != updated:
            raise ValueError('REDACTED_5505')
        delta = len(replacement) - (b - a)
        projected = []
        for left, right in ranges:
            if a <= left and right <= b:
                continue
            if b <= left:
                projected.append((left + delta, right + delta))
            elif a >= right:
                projected.append((left, right))
            else:
                projected.append((min(left, a), right + delta if right > b else a + len(replacement)))
        ranges, original = (projected, updated)
    if original != current:
        raise ValueError('REDACTED_5506')
    return [{'character_start': a, 'character_end': b, 'text': current[a:b]} for a, b in sorted(set(ranges)) if b > a]

def unreviewed_transcription_ranges(segment: dict[str, Any], *, review=None) -> list[dict[str, Any]]:
    resolved = resolve_segment_text(segment, review=review)
    current = resolved['current_text']
    edits = segment.get('transcription_corrections') or []
    disposition = next((e.get('take_status') for e in reversed(edits) if e.get('take_status')), '')
    if disposition in {'failed', 'visual_only'} or segment.get('speech_role') == 'production_direction':
        return []
    if resolved['authority'] == 'human_listened_verbatim':
        return []
    original = edits[0]['original_text'] if edits else current
    verified = [False] * len(original)
    for edit in edits:
        a, b = (int(edit['character_start']), int(edit['character_end']))
        replacement = edit['replacement_text']
        if edit['original_text'] != original or edit['original_text_version'] != text_version(original):
            raise ValueError('REDACTED_5507')
        original = original[:a] + replacement + original[b:]
        if edit['corrected_text'] != original:
            raise ValueError('REDACTED_5508')
        verified[a:b] = [True] * len(replacement)
    if original != current:
        raise ValueError('REDACTED_5509')
    result = []
    start = None
    for i, done in enumerate([*verified, True]):
        if not done and start is None:
            start = i
        elif done and start is not None:
            result.append({'character_start': start, 'character_end': i, 'text': current[start:i]})
            start = None
    return result

def transcription_review_items(package_root: Path, materials: dict[str, Any], *, required_event_ids: set[str] | None=None) -> list[dict[str, Any]]:
    try:
        from scripts.aheng_editorial_profile import current_profile
    except ImportError:
        from aheng_editorial_profile import current_profile
    excluded = {str(Path(row['path']).resolve()).casefold() for row in current_profile(package_root).get('excluded_sources', [])}
    index_path = package_root / 'REDACTED_2136'
    saved_index = json.loads(index_path.read_text(encoding='utf-8-sig')) if index_path.is_file() else {}
    indexed_sources = {row.get('relative_path'): row for row in saved_index.get('materials', [])}
    result = []
    for source in materials.get('materials', []):
        source_path = (package_root / source['file']).resolve()
        if str(source_path).casefold() in excluded:
            continue
        if source.get('writing_replaced_by'):
            continue
        takes = (source.get('contextual_take_review') or {}).get('takes', [])
        if takes and (not any((t.get('status') == 'successful' for t in takes))):
            continue
        review = source.get('speech_extraction_review') or {}
        for segment in review.get('segments', []):
            resolved = resolve_segment_text(segment, review=review)
            indexed_source = indexed_sources.get(source['file'], source)
            source_confirmed = any((correction.get('confirmation_only') is True for correction in indexed_source.get('source_transcription_corrections', []) if isinstance(correction, dict)))
            if source_confirmed:
                continue
            review_segment = segment
            if segment.get('availability') == 'reject' and segment.get('transcription_questions'):
                review_segment = {**segment, 'availability': 'context_only'}
            questions = pending_transcription_questions(review_segment, resolved=resolved)
            if not questions:
                continue
            event_id = f"REDACTED_1953{source['file']}::{segment['speech_segment_id']}"
            source_event_id = f"REDACTED_3229{source['file']}"
            if required_event_ids is not None and event_id not in required_event_ids and (source_event_id not in required_event_ids):
                continue
            result.append({'event_id': event_id, 'current_text': resolved['current_text'], **speech_review_media_context(package_root, event_id, indexed_sources.get(source['file'], source), resolved['current_text'], bool(resolved.get('correction'))), 'text_version': resolved['text_version'], 'questions': questions, 'source_path': str(source_path), 'source_range': {'source_start_us': segment['source_start_us'], 'source_end_us': segment['source_end_us']}, 'question_identity': question_identity(event_id, resolved['text_version']), 'REDACTED_4300': 'transcription_correction', 'writing_disposition': 'await_user_listening_before_writing', 'suspected_words': segment.get('transcription_questions', [])})
    identities = materials.get('material_authoring_inputs', {}).get('object_identities', {})
    try:
        from scripts.content_package_gate import current_operation_for_package
    except ImportError:
        from content_package_gate import current_operation_for_package
    current_operation_id = str(current_operation_for_package(package_root).get('operation_id', ''))
    for blocker in materials.get('material_result_uncertainties', []):
        if required_event_ids is not None:
            continue
        fields = blocker.get('fields') or []
        if blocker.get('object_type') != 'source' or not fields or (not all((str(field).startswith(('contextual_take_review', 'transcription_questions')) for field in fields))):
            continue
        relative = identities.get(blocker.get('object_id'), {}).get('source_path')
        if not relative:
            continue
        indexed_source = indexed_sources.get(relative)
        if not isinstance(indexed_source, dict):
            normalized_relative = str(relative).replace('\\', '/').casefold()
            indexed_source = next((row for key, row in indexed_sources.items() if str(key).replace('\\', '/').casefold() == normalized_relative), None)
        disposition = indexed_source.get('user_take_status_decision', {}) if isinstance(indexed_source, dict) else {}
        if disposition.get('take_status') == 'visual_only' and str(disposition.get('operation_id', '')) == current_operation_id:
            continue
        pending = query_indexed_speech_source(package_root, event_id='REDACTED_3229' + relative.replace('\\', '/'))
        if pending.get('found'):
            pending['questions'] = [blocker.get('detail', 'REDACTED_5510')]
            pending['writing_disposition'] = 'exclude_pending_source'
            result.append(pending)
    return result

def corrected_writing_ranges(segment: dict[str, Any], source: dict[str, Any]):
    edits = segment.get('transcription_corrections') or []
    if not edits:
        return None
    status = next((e.get('take_status') for e in reversed(edits) if e.get('take_status')), '')
    current = str(edits[0]['original_text'])
    reference = (segment.get('semantic_binding') or {}).get('event_text_reference') or {}
    full = str((source.get('semantic_transcript') or {}).get('text', ''))
    start = reference.get('transcript_character_start')
    if start is None and full == current:
        start = 0
    takes = (source.get('contextual_take_review') or {}).get('takes') or []
    if status:
        ranges = []
    elif not takes:
        ranges = [(0, len(current))]
    else:
        if type(start) is not int or full[start:start + len(current)] != current:
            raise ValueError('REDACTED_5511')
        ranges = [(max(start, int(t.get('body_character_start') or t['transcript_character_start'])) - start, min(start + len(current), int(t['transcript_character_end'])) - start) for t in takes if t['status'] == 'successful']
        ranges = [(a, b) for a, b in ranges if b > a]
    for edit in edits:
        a, b = (int(edit['character_start']), int(edit['character_end']))
        replacement = str(edit['replacement_text'])
        if edit['original_text'] != current or edit['original_text_version'] != text_version(current) or (not 0 <= a <= b <= len(current)):
            raise ValueError('REDACTED_5512')
        updated = current[:a] + replacement + current[b:]
        if edit['corrected_text'] != updated:
            raise ValueError('REDACTED_5505')
        delta = len(replacement) - (b - a)
        projected = []
        for left, right in ranges:
            if b <= left:
                projected.append((left + delta, right + delta))
            elif a >= right:
                projected.append((left, right))
            elif left <= a and b <= right:
                projected.append((left, right + delta))
            else:
                raise ValueError('REDACTED_5513')
        ranges, current = (projected, updated)
    if status == 'successful':
        return [(0, len(current))]
    if status in {'failed', 'visual_only'}:
        return []
    return ranges

def original_sync_picture_range(source: dict[str, Any], segment: dict[str, Any]) -> tuple[int, int] | None:
    try:
        start = int(segment.get('source_start_us', -1))
        end = min(int(segment.get('source_end_us', -1)), int(source.get('duration_us', -1)))
    except (TypeError, ValueError):
        return None
    return (start, end) if 0 <= start < end else None

def _ensure_confirmed_original_sync_carrier(materials: dict[str, Any], source: dict[str, Any], segment: dict[str, Any]) -> None:
    source_id = str(source.get('file', '')).strip()
    segment_id = str(segment.get('speech_segment_id', '')).strip()
    picture_range = original_sync_picture_range(source, segment)
    if picture_range is None:
        return
    start_us, end_us = picture_range
    try:
        width = int(source.get('width', 0) or 0)
        height = int(source.get('height', 0) or 0)
    except (TypeError, ValueError):
        return
    review = source.get('contextual_take_review') or {}
    statement = str(source.get('content', '')).strip()
    visible_presenter_confirmed = bool(re.search('REDACTED_5514', statement))
    usable_sync_picture = review.get('visual_disposition') == 'usable' or (review.get('visual_disposition') == 'uncertain' and source.get('has_human_speech') is True and visible_presenter_confirmed)
    if not source_id or not segment_id or start_us < 0 or (end_us <= start_us) or (width <= 0) or (height <= 0) or (source.get('has_person_action') is not True) or (not usable_sync_picture) or (not re.search('REDACTED_5515', statement)):
        return
    source_key = source_id.replace('\\', '/').casefold()
    candidates = materials.setdefault('visual_candidates', [])
    if any((isinstance(row, dict) and str(row.get('source_id', '')).replace('\\', '/').casefold() == source_key and (row.get('usability') != 'reject') and {'speaker_base', 'aroll'}.intersection(row.get('allowed_roles', [])) and (int(row.get('source_start_us', -1)) <= start_us) and (int(row.get('source_end_us', -1)) >= end_us) for row in candidates)):
        return
    if re.search('REDACTED_3752', statement):
        return
    claim_id = next((str(claim.get('candidate_id', '')) for claim in materials.get('story_claims', []) if isinstance(claim, dict) and str(claim.get('source_id', '')).replace('\\', '/').casefold() == source_key and (str(claim.get('speech_segment_id', '')) == segment_id)), '')
    if not claim_id:
        return
    identity = hashlib.sha256(f'{source_key}:{segment_id}'.encode('utf-8')).hexdigest()[:12]
    candidate_id = f'REDACTED_3753{identity}'
    if any((isinstance(row, dict) and row.get('candidate_id') == candidate_id for row in candidates)):
        return
    candidates.append({'candidate_id': candidate_id, 'source_id': source_id, 'source_start_us': start_us, 'source_end_us': end_us, 'usability': 'primary', 'visual_statement': statement, 'quality_notes': 'REDACTED_5516', 'proof_tags': [], 'allowed_roles': ['speaker_base'], 'limitations': ['REDACTED_3755'], 'shot_family_id': f'REDACTED_3756{identity}', 'evidence_support': [{'support_id': f'REDACTED_3757{identity}', 'source_start_us': start_us, 'source_end_us': end_us, 'level': 'direct', 'visible_evidence': statement, 'evidence_refs': [f'REDACTED_2230{claim_id}']}], 'content_focus': 'visible_presenter_original_sync', 'source_dimensions': {'width': width, 'height': height}, 'privacy_review': {'review_method': 'inherited_source_observation', 'reviewed_full_interval': False, 'contact_result': 'clear', 'finding': 'REDACTED_3699', 'coverage_limitations': 'not_required_non_storefront', 'regions': []}})
    selection_review = source.get('selection_review')
    if isinstance(selection_review, dict):
        selection_review.setdefault('candidate_ids', []).append(candidate_id)
        if selection_review.get('disposition') in {'not_selected', 'no_story_value'}:
            selection_review['disposition'] = 'usable'

def apply_saved_speech_dispositions(materials: dict[str, Any]) -> dict[str, Any]:
    rejected = []
    for source in materials.get('materials', []):
        for segment in source.get('speech_extraction_review', {}).get('segments', []):
            edits = segment.get('transcription_corrections') or []
            decision = next((e for e in reversed(edits) if e.get('take_status')), None)
            if decision is None:
                take_review = source.get('contextual_take_review') or {}
                if segment.get('availability') == 'usable' and any((isinstance(take, dict) and take.get('status') == 'successful' for take in take_review.get('takes', []))):
                    _ensure_confirmed_original_sync_carrier(materials, source, segment)
                continue
            segment['availability'] = 'usable' if decision['take_status'] == 'successful' else 'reject'
            if decision['take_status'] == 'successful':
                _ensure_confirmed_original_sync_carrier(materials, source, segment)
            if decision['take_status'] == 'failed':
                rejected.append((source['file'], segment['source_start_us'], segment['source_end_us']))
    if rejected:
        materials['visual_candidates'] = [c for c in materials.get('visual_candidates', []) if not any((c.get('source_id') == name and int(c.get('source_start_us', 0)) < end and (int(c.get('source_end_us', 0)) > start) for name, start, end in rejected))]
        for source in materials.get('materials', []):
            if any((name == source.get('file') for name, _, _ in rejected)):
                review = source.get('selection_review')
                if isinstance(review, dict):
                    ids = [c['candidate_id'] for c in materials['visual_candidates'] if c.get('source_id') == source.get('file')]
                    review['candidate_ids'] = ids
                    review['disposition'] = 'mixed' if ids else 'no_story_value'
    return materials

def record_dialect_correction(package_root: Path, event: dict[str, Any], authorization: dict[str, Any], new_text: str, *, learning_root: Path | None=None) -> dict[str, Any]:
    terms = authorization.get('dialect_terms') or []
    if not terms and (not event['event_id'].startswith('REDACTED_3229')):
        return {'status': 'not_requested'}
    if any((t not in authorization['corrected_text'] for t in terms)):
        raise ValueError('REDACTED_5517')
    relative = event['event_id'].removeprefix('REDACTED_3229') if event['event_id'].startswith('REDACTED_3229') else event['event_id'].removeprefix('REDACTED_1953').rsplit('::', 1)[0]
    source = (package_root / relative).resolve()
    if not source.is_relative_to(package_root.resolve()):
        raise ValueError('REDACTED_5518')
    state = source.stat()
    record = {'schema': 'aheng_user_dialect_correction_v1', 'event_id': event['event_id'], 'source_identity': {'path': str(source), 'bytes': state.st_size, 'modified_ns': state.st_mtime_ns}, 'audio_context_range': event['source_range'], 'original_text': event['current_text'], 'corrected_event_text': new_text, 'verified_replacement': authorization['corrected_text'], 'character_start': authorization['character_start'], 'character_end': authorization['character_end'], 'dialect_terms': list(terms), 'authorization': authorization, 'training_status': 'partial_text_with_source_audio_context', 'model_weights_updated': False}
    root = learning_root or Path(__file__).resolve().parents[1] / 'REDACTED_1301' / 'REDACTED_5519'
    root.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(str(authorization['authorization_id']).encode()).hexdigest()
    target = root / (key + 'REDACTED_454')
    if target.exists():
        if json.loads(target.read_text(encoding='utf-8')) != record:
            raise ValueError('REDACTED_5520')
    else:
        temporary = target.with_suffix(f'.{os.getpid()}REDACTED_927')
        temporary.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
        os.replace(temporary, target)
    return {'status': 'saved', 'path': str(target), 'dialect_terms': terms, 'model_weights_updated': False}

def learned_dialect_terms(learning_root: Path | None=None, *, package_root: Path | None=None) -> list[str]:
    root = learning_root or Path(__file__).resolve().parents[1] / 'REDACTED_1301' / 'REDACTED_5519'
    terms = []
    for path in sorted(root.glob('REDACTED_1264')):
        row = json.loads(path.read_text(encoding='utf-8'))
        if row.get('schema') != 'aheng_user_dialect_correction_v1':
            continue
        authorization = row.get('authorization') or {}
        same_package = package_root is not None and authorization.get('package_root') and (Path(authorization['package_root']).resolve() == package_root.resolve())
        if not same_package and authorization.get('dialect_scope') != 'global':
            continue
        for term in row.get('dialect_terms', []):
            if term and term in row.get('verified_replacement', '') and (term not in terms):
                terms.append(term)
    return terms

def apply_indexed_source_correction(index: dict[str, Any], event: dict[str, Any], authorization: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(index)
    identity = event['source_identity']
    rows = [row for row in result.get('materials', []) if row.get('relative_path', '').replace('\\', '/') == identity['relative_path']]
    if len(rows) != 1:
        raise ValueError('REDACTED_5521')
    row = rows[0]
    if any((row.get(key) != identity[key] for key in ('bytes', 'modified_ns'))):
        raise ValueError('REDACTED_5522')
    review = row['semantic_transcription_review']
    old = str(review['transcript'])
    if text_version(old) != authorization['original_text_version'] or authorization['event_id'] != event['event_id']:
        raise ValueError('REDACTED_5523')
    left, right = (authorization['character_start'], authorization['character_end'])
    replacement = authorization['corrected_text']
    if not transcription_correction_range_valid(old, left, right, replacement):
        raise ValueError('REDACTED_5524')
    new = old[:left] + replacement + old[right:]
    confirmation_only = new == old and left == 0 and (right == len(old)) and (replacement == old)
    if new == old and (not confirmation_only):
        raise ValueError('REDACTED_5525')
    a, b, value = (left, right, replacement)
    while a < b and value and (old[a] == value[0]):
        a, value = (a + 1, value[1:])
    while a < b and value and (old[b - 1] == value[-1]):
        b, value = (b - 1, value[:-1])
    delta = len(value) - (b - a)

    def project(text: str, start: int, end: int) -> tuple[str, int, int]:
        if a == b and start <= a <= end and (a < end or end == len(old)):
            return (text[:a - start] + value + text[a - start:], start, end + delta)
        if b <= start:
            return (text, start + delta, end + delta)
        if a >= end:
            return (text, start, end)
        if start <= a and b <= end:
            return (text[:a - start] + value + text[b - start:], start, end + delta)
        if not value and a <= start and (end <= b):
            return ('', a, a)
        raise ValueError('REDACTED_5526')
    chunks, cursor = ([], 0)
    for chunk in review.get('chunks', []):
        original = str(chunk.get('text', ''))
        start = old.find(original, cursor) if original else cursor
        if start < 0:
            raise ValueError('REDACTED_5527')
        cursor = start + len(original)
        changed, _, _ = project(original, start, cursor)
        chunks.append({**chunk, 'text': changed})
    take_review = row.get('contextual_take_review')
    if take_review:
        if take_review.get('semantic_text') != old:
            raise ValueError('REDACTED_5528')
        takes = []
        for take in take_review.get('takes', []):
            start, end = (take['transcript_character_start'], take['transcript_character_end'])
            changed, x, y = project(old[start:end], start, end)
            if not changed:
                continue
            updated = {**take, 'transcript_character_start': x, 'transcript_character_end': y}
            body = take.get('body_character_start')
            if body is not None:
                if a < body < b:
                    raise ValueError('REDACTED_5529')
                updated['body_character_start'] = body + delta if b <= body and (not a == b == body) else body
            takes.append(updated)
        row['contextual_take_review'] = {**take_review, 'semantic_text': new, 'takes': takes}
    row.setdefault('raw_source_semantic_review', copy.deepcopy(review))
    row['semantic_transcription_review'] = {**review, 'transcript': new, 'chunks': chunks}
    row['transcript'] = new
    row.setdefault('source_transcription_corrections', []).append({'original_text': old, 'original_text_version': text_version(old), 'character_start': left, 'character_end': right, 'replacement_text': replacement, 'corrected_text': new, 'source_identity': identity, 'confirmation_only': confirmation_only, 'authorization': copy.deepcopy(authorization)})
    return result

def query_indexed_speech_source(package_root: Path, *, event_id: str='', text: str='') -> dict[str, Any]:
    index_path = package_root / 'REDACTED_2136'
    if not index_path.is_file():
        return {'found': False, 'event_id': event_id, 'candidate_events': []}
    index = json.loads(index_path.read_text(encoding='utf-8-sig'))
    matches = []
    for item in index.get('materials', []):
        relative = str(item.get('relative_path', '')).replace('\\', '/')
        identity = 'REDACTED_3229' + relative
        review = item.get('semantic_transcription_review') or {}
        current = str(review.get('transcript', ''))
        if not (event_id and identity == event_id or (not event_id and text and (text in current))):
            continue
        source = (package_root / relative).resolve()
        if not source.is_relative_to(package_root.resolve()) or not source.is_file():
            raise ValueError('REDACTED_5530')
        stat = source.stat()
        if (stat.st_size, stat.st_mtime_ns) != (item.get('bytes'), item.get('modified_ns')):
            raise ValueError('REDACTED_5531')
        duration = int(item['duration_us'])
        edits = item.get('source_transcription_corrections') or []
        raw = item.get('raw_source_semantic_review') or review
        matches.append({'found': True, 'event_id': identity, 'current_text': current, 'text_version': text_version(current), 'fun_asr_text': str(raw.get('transcript', '')), 'original_text_version': text_version(current), 'character_start': 0, 'character_end': len(current), 'source_path': str(source), 'source_identity': {'relative_path': relative, 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}, 'source_range': {'source_start_us': 0, 'source_end_us': duration}, 'context_range': {'source_start_us': 0, 'source_end_us': duration}, 'REDACTED_5532': copy.deepcopy(raw.get('chunks', [])), 'range_basis': 'full_source_context_not_word_timing', 'human_listened': False, 'confirmation_status': 'user_corrected_range' if edits else 'machine_provisional', 'transcription_correction': edits[-1] if edits else None, 'question': f'REDACTED_5533{current}REDACTED_5534', 'read_mode': 'indexed_source', 'REDACTED_4300': 'transcription_correction'})
    if len(matches) == 1:
        return matches[0]
    return {'found': False, 'event_id': event_id, 'candidate_events': matches, 'needs_user_decision': len(matches) > 1, 'read_mode': 'indexed_source'}

def speech_review_media_context(package_root: Path, event_id: str, indexed: dict[str, Any], current_text: str, corrected: bool) -> dict[str, Any]:
    relative = event_id.removeprefix('REDACTED_1953').rsplit('::', 1)[0]
    source = (package_root / relative).resolve()
    if not source.is_relative_to(package_root.resolve()):
        raise ValueError('REDACTED_5535')
    review = indexed.get('raw_source_semantic_review') or indexed.get('semantic_transcription_review') or {}
    duration = indexed.get('duration_us')
    return {'source_path': str(source), 'context_range': {'source_start_us': 0, 'source_end_us': duration} if isinstance(duration, int) and duration > 0 else None, 'REDACTED_5532': copy.deepcopy(review.get('chunks', [])), 'range_basis': 'full_source_context_not_word_timing', 'confirmation_status': 'user_corrected_range' if corrected else 'machine_provisional', 'question': f'REDACTED_5536{current_text}REDACTED_5537' if corrected else f'REDACTED_5533{current_text}REDACTED_5538'}

def query_saved_speech_event(package_root: Path, materials: dict[str, Any], *, event_id: str='', text: str='') -> dict[str, Any]:
    event_id = str(event_id).strip()
    text = str(text).strip()
    if event_id.startswith('REDACTED_3229') or not materials:
        return query_indexed_speech_source(package_root, event_id=event_id, text=text)
    index_path = package_root / 'REDACTED_1301' / 'REDACTED_1954' / 'material_index.json'
    index_by_source: dict[str, dict[str, Any]] = {}
    if index_path.is_file():
        index_data = json.loads(index_path.read_text(encoding='utf-8-sig'))
        index_by_source = {str(row.get('relative_path', '')).replace('\\', '/').casefold(): row for row in index_data.get('materials', []) if isinstance(row, dict) and str(row.get('relative_path', '')).strip()}
    if event_id.startswith('REDACTED_1953') and '::' in event_id:
        source_id, segment_id = event_id.removeprefix('REDACTED_1953').rsplit('::', 1)
        matches: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for material in materials.get('materials', []):
            if not isinstance(material, dict) or str(material.get('file', '')).replace('\\', '/').casefold() != source_id.replace('\\', '/').casefold():
                continue
            review = material.get('speech_extraction_review', {})
            for segment in review.get('segments', []) if isinstance(review, dict) else []:
                if isinstance(segment, dict) and str(segment.get('speech_segment_id', '')) == segment_id:
                    matches.append((review, segment))
        if len(matches) == 1:
            review, segment = matches[0]
            indexed = index_by_source.get(source_id.replace('\\', '/').casefold())
            if isinstance(indexed, dict):
                segment = bind_saved_segment_semantics(indexed, segment)
            resolved = resolve_segment_text(segment, review=review)
            current = str(resolved['current_text'])
            version = str(resolved['text_version'])
            correction = resolved.get('correction')
            confirmed = [correction] if isinstance(correction, dict) else []
            pending = pending_transcription_questions(segment, resolved=resolved)
            return {'found': True, 'event_id': event_id, **speech_review_media_context(package_root, event_id, indexed or {}, current, bool(correction)), 'current_text': current, 'text_version': version, 'fun_asr_text': resolved.get('raw_fun_asr_text', ''), 'semantic_binding': resolved.get('semantic_binding', {}), 'semantic_availability': resolved.get('semantic_availability', ''), 'transcription_correction': correction, 'speech_role': str(segment.get('speech_role', '')), 'speech_role_corrections': copy.deepcopy(segment.get('speech_role_corrections', [])), 'source_range': {'source_start_us': int(segment.get('source_start_us', -1)), 'source_end_us': int(segment.get('source_end_us', -1))}, 'adjacent_context': [], 'review': {'issue': str(segment.get('review_issue', '')), 'status': str(resolved.get('authority', ''))}, 'question_identity': question_identity(event_id, version), 'candidate_events': [] if confirmed else [{'event_id': event_id, 'current_text': current, 'text_version': version}], 'confirmed_events': confirmed, 'needs_user_decision': bool(pending), 'transcription_questions': pending, 'read_mode': 'targeted_saved_event'}
        if len(matches) > 1:
            raise ValueError(f'REDACTED_5539{event_id}')
        return {'found': False, 'event_id': event_id, 'query_text': text, 'candidate_events': [], 'confirmed_events': [], 'needs_user_decision': False, 'read_mode': 'targeted_saved_event'}
    try:
        from scripts.aheng_creative_authoring import compile_dialogue_registry
    except ImportError:
        from aheng_creative_authoring import compile_dialogue_registry
    events = compile_dialogue_registry(package_root, materials)
    matches = [row for row in events if event_id and row.get('source_event_id') == event_id or (not event_id and text and (text in str(row.get('text', ''))))]
    if not matches:
        return query_indexed_speech_source(package_root, event_id=event_id, text=text)
    if len(matches) > 1 and (not event_id):
        return {'found': False, 'event_id': '', 'query_text': text, 'candidate_events': [{'event_id': row['source_event_id'], 'current_text': row['text']} for row in matches], 'confirmed_events': [], 'needs_user_decision': True}
    row = matches[0]
    index = events.index(row)
    version = str(row.get('text_version') or text_version(str(row.get('text', ''))))
    correction = row.get('transcription_correction')
    confirmed = [correction] if isinstance(correction, dict) else []
    return {'found': True, 'event_id': row['source_event_id'], **speech_review_media_context(package_root, row['source_event_id'], index_by_source.get(row['source_event_id'].removeprefix('REDACTED_1953').rsplit('::', 1)[0].replace('\\', '/').casefold(), {}), row['text'], bool(correction)), 'current_text': row['text'], 'text_version': version, 'fun_asr_text': row.get('event_fun_asr_text', ''), 'transcription_correction': correction, 'speech_role': str(row.get('speech_role', '')), 'speech_role_corrections': copy.deepcopy(row.get('speech_role_corrections', [])), 'source_range': row.get('source_range', {}), 'adjacent_context': [{'event_id': item['source_event_id'], 'current_text': item['text']} for item in events[max(0, index - 1):index + 2] if item is not row], 'review': {'issue': str(row.get('review_issue', '')), 'status': str(row.get('text_status', ''))}, 'question_identity': question_identity(row['source_event_id'], version), 'candidate_events': [] if confirmed else [{'event_id': row['source_event_id'], 'current_text': row['text']}], 'confirmed_events': confirmed, 'needs_user_decision': bool(row.get('pending_transcription_questions')), 'transcription_questions': copy.deepcopy(row.get('pending_transcription_questions', []))}
