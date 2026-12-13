from __future__ import annotations
'REDACTED_4204'
import argparse
import copy
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any
try:
    from scripts.aheng_smart_edit import SmartEditError, RetainedOnsetUnavailable, _local_audio_word_timing, leading_production_direction_prefix, locate_retained_prefix_boundary, prefix_excluded_audio_end, plan_authorized_pause_cleanup, reiyo_final_cut_audit, ORIGINAL_ONSET_PREROLL_US, protected_original_onset_start, _alignment_characters, _character_to_word_indexes
    from scripts.aheng_time import seconds_to_us
except ImportError:
    from aheng_smart_edit import SmartEditError, RetainedOnsetUnavailable, _local_audio_word_timing, leading_production_direction_prefix, locate_retained_prefix_boundary, prefix_excluded_audio_end, plan_authorized_pause_cleanup, reiyo_final_cut_audit, ORIGINAL_ONSET_PREROLL_US, protected_original_onset_start, _alignment_characters, _character_to_word_indexes
    from aheng_time import seconds_to_us
PRESTORY_ROUGHCUT_SCHEMA_VERSION = 6
SAFE_AUTOMATIC_KINDS = {'filler_candidate': 'unambiguous_filler'}
MIN_RANGE_US = 20000
PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION = 'discard_production_direction_only'
PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY = 'food_or_preparation_action_only_no_face'
UNSTABLE_ALIGNMENT_AUDIO_DISPOSITION = 'discard_unstable_acoustic_alignment'
ABORTED_TAKE_VISUAL_POLICY = 'discard_entire_explicitly_aborted_take'
FINAL_TAKE_PREFIX_CLASSIFICATION = 'confirmed_prior_failed_takes_before_final_complete_take'
MATERIAL_BODY_PREFIX_CLASSIFICATION = 'confirmed_material_body_prefix'
CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS = frozenset({FINAL_TAKE_PREFIX_CLASSIFICATION, MATERIAL_BODY_PREFIX_CLASSIFICATION})
TAKE_STRUCTURE_VERSION = 3
SEMANTIC_CHUNK_SEPARATION_US = 300000
RETAINED_TAKE_CLASSIFICATIONS = frozenset({'final_complete_take_after_restarts', 'complete_take_with_failed_surroundings', 'complete_take_with_uncertain_tail', 'complete_take_with_context_tail', 'complete_take_with_excluded_prefix'})
_DIRECTION_ONLY_PARTICLE = 'REDACTED_4205'
_DIRECTION_ONLY_TRAILING_PARTICLES = re.compile(f'^(?:{_DIRECTION_ONLY_PARTICLE}REDACTED_4206{_DIRECTION_ONLY_PARTICLE}REDACTED_4207', flags=re.IGNORECASE)

class PrestoryRoughcutError(RuntimeError):
    pass

def _merge_removals(rows: list[dict[str, Any]], duration_us: int) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for row in rows:
        start = max(0, min(duration_us, int(row['source_start_us'])))
        end = max(0, min(duration_us, int(row['source_end_us'])))
        if end - start < MIN_RANGE_US:
            continue
        normalized.append({'source_start_us': start, 'source_end_us': end, 'reason_codes': sorted({str(value) for value in row.get('reason_codes', [])})})
    normalized.sort(key=lambda item: (item['source_start_us'], item['source_end_us']))
    merged: list[dict[str, Any]] = []
    for row in normalized:
        if merged and row['source_start_us'] <= merged[-1]['source_end_us']:
            merged[-1]['source_end_us'] = max(merged[-1]['source_end_us'], row['source_end_us'])
            merged[-1]['reason_codes'] = sorted(set(merged[-1]['reason_codes']) | set(row['reason_codes']))
        else:
            merged.append(dict(row))
    return merged

def _subtract_protected(removals: list[dict[str, Any]], protected: list[tuple[int, int]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for row in removals:
        pieces = [(int(row['source_start_us']), int(row['source_end_us']))]
        for protect_start, protect_end in protected:
            next_pieces: list[tuple[int, int]] = []
            for start, end in pieces:
                if protect_end <= start or protect_start >= end:
                    next_pieces.append((start, end))
                    continue
                if protect_start > start:
                    next_pieces.append((start, protect_start))
                if protect_end < end:
                    next_pieces.append((protect_end, end))
            pieces = next_pieces
        for start, end in pieces:
            if end - start >= MIN_RANGE_US:
                result.append({'source_start_us': start, 'source_end_us': end, 'reason_codes': list(row['reason_codes'])})
    return result

def complement_ranges(duration_us: int, removals: list[dict[str, Any]]) -> list[dict[str, int]]:
    retained: list[dict[str, int]] = []
    cursor = 0
    for row in removals:
        start = int(row['source_start_us'])
        end = int(row['source_end_us'])
        if start > cursor:
            retained.append({'source_start_us': cursor, 'source_end_us': start})
        cursor = max(cursor, end)
    if cursor < duration_us:
        retained.append({'source_start_us': cursor, 'source_end_us': duration_us})
    return [row for row in retained if row['source_end_us'] - row['source_start_us'] >= MIN_RANGE_US]

def automatic_roughcut_ranges(duration_us: int, cleanup_review: dict[str, Any], pause_removed_ranges: list[dict[str, Any]], confirmed_prefix_removal: dict[str, Any] | None=None) -> tuple[list[dict[str, int]], list[dict[str, Any]], list[str]]:
    removals: list[dict[str, Any]] = []
    protected: list[tuple[int, int]] = []
    decisions: list[str] = []
    operations = cleanup_review.get('operations', [])
    if not isinstance(operations, list):
        operations = []
    for operation in operations:
        if not isinstance(operation, dict):
            continue
        kind = str(operation.get('kind', ''))
        start = seconds_to_us(operation.get('source_start', 0))
        end = seconds_to_us(operation.get('source_end', 0))
        if kind == 'protected_vocal_event':
            protected.append((start, end))
            continue
        reason = SAFE_AUTOMATIC_KINDS.get(kind)
        if reason is not None:
            removals.append({'source_start_us': start, 'source_end_us': end, 'reason_codes': [reason]})
            decisions.append(kind)
            continue
    for row in pause_removed_ranges:
        if not isinstance(row, dict):
            continue
        removals.append({'source_start_us': int(row['source_start_us']), 'source_end_us': int(row['source_end_us']), 'reason_codes': ['compressed_detected_silence']})
    if isinstance(confirmed_prefix_removal, dict):
        protected.append((int(confirmed_prefix_removal['source_end_us']), int(confirmed_prefix_removal['useful_source_start_us']) + ORIGINAL_ONSET_PREROLL_US))
        removals.append({'source_start_us': int(confirmed_prefix_removal['source_start_us']), 'source_end_us': int(confirmed_prefix_removal['source_end_us']), 'reason_codes': ['confirmed_leading_production_direction']})
        decisions.append('leading_production_direction_prefix')
    removals = _merge_removals(_subtract_protected(_merge_removals(removals, duration_us), protected), duration_us)
    retained = complement_ranges(duration_us, removals)
    warnings: list[str] = []
    if not retained:
        retained = [{'source_start_us': 0, 'source_end_us': duration_us}]
        removals = []
        warnings.append('REDACTED_4208')
    return (retained, removals, sorted(set(decisions)))

def _normalized_speech(text: str) -> str:
    return re.sub('REDACTED_3724', '', str(text or ''), flags=re.UNICODE)

def _project_complete_take_coordinates(takes: list[dict[str, Any]], text_length: int) -> list[dict[str, Any]]:
    if text_length <= 0 or not takes:
        return takes
    cursor = 0
    for take in takes:
        if not isinstance(take, dict):
            return takes
        start = take.get('transcript_character_start')
        end = take.get('transcript_character_end')
        body = take.get('body_character_start')
        if type(start) is not int or type(end) is not int or start != cursor or (end <= start) or (body is not None and (type(body) is not int or not start <= body < end)):
            return takes
        cursor = end
    coordinate_length = cursor
    if coordinate_length == text_length:
        return takes
    projected = copy.deepcopy(takes)
    boundaries = [0]
    for take in takes[:-1]:
        boundaries.append(round(int(take['transcript_character_end']) * text_length / coordinate_length))
    boundaries.append(text_length)
    if any((right <= left for left, right in zip(boundaries, boundaries[1:]))):
        return takes
    for index, take in enumerate(projected):
        old_start = int(takes[index]['transcript_character_start'])
        old_end = int(takes[index]['transcript_character_end'])
        start, end = (boundaries[index], boundaries[index + 1])
        take['transcript_character_start'] = start
        take['transcript_character_end'] = end
        body = takes[index].get('body_character_start')
        if type(body) is int:
            relative = (body - old_start) / (old_end - old_start)
            take['body_character_start'] = min(end - 1, max(start, round(start + relative * (end - start))))
    return projected

def bind_contextual_take_review(item: dict[str, Any], decision: dict[str, Any] | None) -> dict[str, Any] | None:
    if decision is None:
        return None
    semantic = item.get('semantic_transcription_review', {})
    text = str(semantic.get('transcript', '')) if isinstance(semantic, dict) else ''
    if not text or not isinstance(decision, dict):
        raise PrestoryRoughcutError('REDACTED_4209')
    takes = decision.get('takes')
    if not isinstance(takes, list) or not takes:
        raise PrestoryRoughcutError('REDACTED_4210')
    decision = copy.deepcopy(decision)
    decision['takes'] = _project_complete_take_coordinates(decision['takes'], len(text))
    takes = decision['takes']
    tail = takes[-1]
    if isinstance(tail, dict) and type(tail.get('transcript_character_start')) is int and (type(tail.get('transcript_character_end')) is int) and (tail['transcript_character_start'] < tail['transcript_character_end']):
        tail['transcript_character_end'] = len(text)
    cursor = 0
    for take in takes:
        if not isinstance(take, dict):
            raise PrestoryRoughcutError('REDACTED_4211')
        start, end = (take.get('transcript_character_start'), take.get('transcript_character_end'))
        if type(start) is not int or type(end) is not int or (not start == cursor < end <= len(text)):
            raise PrestoryRoughcutError(f"{item.get('relative_path')}REDACTED_4212{cursor}REDACTED_4213{start},{end}REDACTED_4214{len(text)}")
        if take.get('status') not in {'successful', 'failed', 'unusable', 'uncertain', 'context'}:
            raise PrestoryRoughcutError('REDACTED_4215')
        body = take.get('body_character_start')
        if len(takes) == 1 and take.get('status') == 'successful' and (start == 0) and (end == len(text)) and (body is None):
            take['body_character_start'] = start
            body = start
        if take['status'] == 'successful' and (type(body) is not int or not start <= body < end):
            raise PrestoryRoughcutError('REDACTED_4216')
        cursor = end
    if cursor != len(text):
        raise PrestoryRoughcutError('REDACTED_4217')
    if decision.get('visual_disposition') not in {'usable', 'unusable', 'uncertain'}:
        raise PrestoryRoughcutError('REDACTED_4218')
    return {**decision, 'schema_version': TAKE_STRUCTURE_VERSION, 'semantic_text': text, 'source_identity': {'relative_path': item.get('relative_path'), 'bytes': item.get('bytes'), 'modified_ns': item.get('modified_ns', item.get('mtime_ns'))}}

def _optional_body_prefix(item: dict[str, Any], review: dict[str, Any]) -> bool:
    takes = review.get('takes', [])
    return len(takes) == 1 and takes[0].get('status') == 'successful' and (takes[0].get('transcript_character_start') == 0) and (int(takes[0].get('body_character_start') or 0) > 0) and (_confirmed_opening_prefix(item, review=review) is None)

def _body_prefix_retention_input(item: dict[str, Any], review: dict[str, Any]) -> dict[str, Any]:
    return {'source': _source_position_identity(item), 'take_review': copy.deepcopy(review)}

def source_start_retention_input(item: dict[str, Any]) -> dict[str, Any]:
    return {'source': {key: item.get(key) for key in ('relative_path', 'bytes', 'modified_ns', 'duration_us')}, 'semantic_text': item.get('semantic_transcription_review', {}).get('transcript', '')}

def source_start_retention(item: dict[str, Any]) -> dict[str, Any] | None:
    retained = (item.get('prestory_roughcut') or {}).get('source_start_retention')
    if not retained:
        return None
    if retained.get('input') != source_start_retention_input(item) or retained.get('mode') != 'retain_source_start' or (not str(retained.get('user_quote', '')).strip()) or (not retained.get('operation_id')):
        raise PrestoryRoughcutError(f"{item.get('relative_path')}REDACTED_4219")
    return retained

def _retains_unlocated_body_prefix(item: dict[str, Any]) -> bool:
    bound = bind_contextual_take_review(item, item.get('contextual_take_review'))
    retained = (item.get('prestory_roughcut') or {}).get('retained_body_prefix', {})
    return bool(bound is not None and _optional_body_prefix(item, bound) and (retained.get('input') == _body_prefix_retention_input(item, bound)))

def resolved_contextual_take_review(item: dict[str, Any], decision: dict[str, Any] | None) -> dict[str, Any] | None:
    bound = bind_contextual_take_review(item, decision)
    explicit = source_start_retention(item)
    if explicit is not None:
        if bound is None:
            raise PrestoryRoughcutError('REDACTED_4220')
        takes = bound['takes']
        first = next((n for n, take in enumerate(takes) if take['status'] == 'successful'), None)
        if first is None or any((take['status'] != 'context' for take in takes[:first])):
            raise PrestoryRoughcutError('REDACTED_4221')
        kept = {**takes[first], 'transcript_character_start': 0, 'body_character_start': 0}
        bound['takes'] = [kept, *takes[first + 1:]]
        bound['source_start_retention'] = copy.deepcopy(explicit)
        return bound
    retained = (item.get('prestory_roughcut') or {}).get('retained_body_prefix', {})
    if bound is not None and _optional_body_prefix(item, bound) and (retained.get('input') == _body_prefix_retention_input(item, bound)):
        bound['takes'][0]['body_character_start'] = 0
    return bound

def take_structure_review(item: dict[str, Any]) -> dict[str, Any] | None:
    semantic = item.get('semantic_transcription_review', {})
    review = item.get('contextual_take_review')
    if not isinstance(semantic, dict) or not isinstance(review, dict):
        return None
    text = str(semantic.get('transcript', ''))
    if review.get('schema_version') != TAKE_STRUCTURE_VERSION or not text or review.get('semantic_text') != text:
        return None
    try:
        current = bind_contextual_take_review(item, review)
    except PrestoryRoughcutError:
        return None
    if current != review:
        return None
    review = resolved_contextual_take_review(item, review)
    takes = review.get('takes')
    if not isinstance(takes, list) or not takes:
        return None
    successful = [t for t in takes if t['status'] == 'successful']
    result = dict(review)
    result['decision_basis'] = 'user_retained_source_start' if source_start_retention(item) else 'full_context_material_decision'
    result['physical_deletion_eligible'] = False
    if any((t['status'] == 'uncertain' for t in takes)):
        if len(successful) == 1:
            kept = successful[0]
            preceding = takes[:takes.index(kept)]
            if preceding and all((t['status'] in {'failed', 'unusable', 'context'} for t in preceding)) and any((t['status'] in {'failed', 'unusable'} for t in preceding)):
                start = kept['body_character_start']
                result.update(classification='complete_take_with_uncertain_tail', retained_transcript_character_start=start, retained_transcript_character_end=len(text), retained_text=text[start:])
                return result
        result['classification'] = 'uncertain_take_structure'
        return result
    if not successful:
        if not any((t['status'] in {'failed', 'unusable'} for t in takes)):
            result['classification'] = 'context_only_source'
            return result
        if not any((t['status'] == 'failed' for t in takes)) and review.get('visual_disposition') == 'usable':
            result['classification'] = 'failed_speech_visual_retained'
            return result
        if not any((t['status'] == 'failed' for t in takes)) and review.get('visual_disposition') not in {'usable', 'unusable'}:
            result['classification'] = 'uncertain_take_structure'
            return result
        result['classification'] = 'explicitly_aborted_source'
        result['physical_deletion_eligible'] = True
    else:
        final = takes[-1]
        if len(successful) == 1 and final is successful[0] and (not any((t['status'] in {'failed', 'unusable'} for t in takes))) and (final['body_character_start'] > 0):
            start = final['body_character_start']
            result.update(classification='complete_take_with_excluded_prefix', retained_transcript_character_start=start, retained_text=text[start:])
            return result
        if len(successful) == 1:
            kept = successful[0]
            kept_index = takes.index(kept)
            preceding = takes[:kept_index]
            following = takes[kept_index + 1:]
            if following and all((t['status'] == 'context' for t in following)) and all((t['status'] in {'failed', 'unusable', 'context'} for t in preceding)) and any((t['status'] in {'failed', 'unusable'} for t in preceding)):
                start = kept['body_character_start']
                result.update(classification='complete_take_with_context_tail', retained_transcript_character_start=start, retained_transcript_character_end=len(text), retained_text=text[start:])
                return result
        if len(successful) == 1 and final['status'] != 'successful' and any((t['status'] in {'failed', 'unusable'} for t in takes)):
            kept = successful[0]
            start, end = (kept['body_character_start'], kept['transcript_character_end'])
            result.update(classification='complete_take_with_failed_surroundings', retained_transcript_character_start=start, retained_transcript_character_end=end, retained_text=text[start:end])
            return result
        if len(successful) != 1 or final['status'] != 'successful' or (not any((t['status'] in {'failed', 'unusable'} for t in takes[:-1]))):
            result['classification'] = 'successful_and_failed_takes' if any((t['status'] in {'failed', 'unusable'} for t in takes)) else 'successful_source'
            return result
        start = final.get('body_character_start')
        if type(start) is not int or not final['transcript_character_start'] <= start < len(text):
            return None
        result['classification'] = 'final_complete_take_after_restarts'
        result['retained_transcript_character_start'] = start
        result['retained_text'] = text[start:]
    return result

def _confirmed_prestory_prefix(item: dict[str, Any]) -> dict[str, Any] | None:
    review = take_structure_review(item)
    if source_start_retention(item) is not None:
        return None
    if isinstance(review, dict) and review.get('classification') in RETAINED_TAKE_CLASSIFICATIONS and (review['retained_transcript_character_start'] > 0):
        start = int(review['retained_transcript_character_start'])
        text = str(review['semantic_text'])
        return {'transcript_character_start': 0, 'transcript_character_end': start, 'text': text[:start], 'classification': MATERIAL_BODY_PREFIX_CLASSIFICATION if review['classification'] == 'complete_take_with_excluded_prefix' else FINAL_TAKE_PREFIX_CLASSIFICATION, 'confidence': 'strong_structural', 'disposition': 'confirmed_exclude_from_prestory_proxy'}
    return _confirmed_opening_prefix(item)

def _complete_semantic_chunk_take_end(item: dict[str, Any], review: dict[str, Any]) -> dict[str, Any] | None:
    semantic = item.get('semantic_transcription_review', {})
    chunks = semantic.get('chunks') if isinstance(semantic, dict) else None
    text = str(review.get('semantic_text', ''))
    if not isinstance(chunks, list) or len(chunks) < 2 or (not text):
        return None
    duration_us = int(item.get('duration_us') or 0)
    normalized_chunks: list[tuple[int, int, str]] = []
    previous_end = 0
    for chunk in chunks:
        if not isinstance(chunk, dict):
            return None
        start = chunk.get('source_start_us')
        end = chunk.get('source_end_us')
        normalized = _normalized_speech(str(chunk.get('text', '')))
        if type(start) is not int or type(end) is not int or (not normalized) or (not 0 <= start < end <= duration_us) or (start < previous_end):
            return None
        normalized_chunks.append((start, end, normalized))
        previous_end = end
    full_normalized = _normalized_speech(text)
    if ''.join((row[2] for row in normalized_chunks)) != full_normalized:
        return None
    retained_start = int(review['retained_transcript_character_start'])
    retained_end = int(review['retained_transcript_character_end'])
    start_count = len(_normalized_speech(text[:retained_start]))
    end_count = len(_normalized_speech(text[:retained_end]))
    cumulative = [0]
    for _start, _end, normalized in normalized_chunks:
        cumulative.append(cumulative[-1] + len(normalized))
    if start_count not in cumulative or end_count not in cumulative:
        return None
    first_kept = cumulative.index(start_count)
    after_kept = cumulative.index(end_count)
    if not first_kept < after_kept or after_kept >= len(normalized_chunks):
        return None
    boundary = normalized_chunks[after_kept - 1][1]
    next_start = normalized_chunks[after_kept][0]
    if next_start - boundary < SEMANTIC_CHUNK_SEPARATION_US:
        return None
    return {'source_end_us': boundary, 'transcript_character_end': retained_end, 'timing_authority': 'existing_semantic_chunk_end_after_complete_successful_take'}

def _context_tail_chunk_onset_position(item: dict[str, Any], prefix: dict[str, Any]) -> dict[str, Any] | None:
    review = take_structure_review(item)
    if not review or review.get('classification') != 'complete_take_with_context_tail':
        return None
    semantic = item.get('semantic_transcription_review', {})
    chunks = semantic.get('chunks') if isinstance(semantic, dict) else None
    text = str(review.get('semantic_text', ''))
    if not isinstance(chunks, list) or len(chunks) < 2 or (not text):
        return None
    normalized_chunks: list[tuple[int, int, str]] = []
    for chunk in chunks:
        if not isinstance(chunk, dict):
            return None
        start = chunk.get('source_start_us')
        end = chunk.get('source_end_us')
        normalized = _normalized_speech(str(chunk.get('text', '')))
        if type(start) is not int or type(end) is not int or (not normalized) or (not 0 <= start < end):
            return None
        normalized_chunks.append((start, end, normalized))
    if ''.join((row[2] for row in normalized_chunks)) != _normalized_speech(text):
        return None
    retained_start = int(review['retained_transcript_character_start'])
    start_count = len(_normalized_speech(text[:retained_start]))
    cumulative = [0]
    for _start, _end, normalized in normalized_chunks:
        cumulative.append(cumulative[-1] + len(normalized))
    if start_count not in cumulative:
        return None
    chunk_index = cumulative.index(start_count)
    if not 0 < chunk_index < len(normalized_chunks):
        return None
    previous_end = normalized_chunks[chunk_index - 1][1]
    onset = normalized_chunks[chunk_index][0]
    if onset - previous_end < SEMANTIC_CHUNK_SEPARATION_US:
        return None
    protected_start = protected_original_onset_start(onset, 0, previous_end)
    return {'source_event_id': f"REDACTED_4222{item['relative_path']}", 'excluded_transcript_character_start': 0, 'excluded_transcript_character_end': int(prefix['transcript_character_end']), 'excluded_text': text[:int(prefix['transcript_character_end'])], 'locator_input_source_range': {'source_start_us': 0, 'source_end_us': int(item['duration_us'])}, 'excluded_source_range': {'source_start_us': 0, 'source_end_us': protected_start}, 'retained_word_start_us': onset, 'retained_source_range': {'source_start_us': protected_start, 'source_end_us': int(item['duration_us'])}, 'preroll_us': ORIGINAL_ONSET_PREROLL_US, 'position_precision': 'semantic_reaction_context_chunk_onset', 'timing_authority': False, 'semantic_authority': 'full_context_material_decision', 'locator_invocation_count': 0, 'acoustic_scan_invocation_count': 0, 'locator_evidence': [{'source': 'separated_semantic_reaction_context_chunk', 'previous_chunk_source_end_us': previous_end, 'source_start_us': onset}]}

def confirmed_take_end(item: dict[str, Any]) -> dict[str, Any] | None:
    review = take_structure_review(item)
    if not review or review.get('classification') != 'complete_take_with_failed_surroundings':
        return None
    chunk_end = _complete_semantic_chunk_take_end(item, review)
    if chunk_end is not None:
        return chunk_end
    text = review['semantic_text']
    end = review['retained_transcript_character_end']
    words = _boundary_word_positions(item)
    chars = _alignment_characters(text)
    try:
        indexes = _character_to_word_indexes(str(item['relative_path']), text, words)
    except SmartEditError as exc:
        raise PrestoryRoughcutError(str(exc)) from exc
    kept = [n for n, (offset, _) in enumerate(chars) if review['retained_transcript_character_start'] <= offset < end]
    word_index = indexes[kept[-1]] if kept else None
    authority = 'existing_full_transcript_word_end'
    if word_index is None:
        semantic_characters = [character for _offset, character in chars]
        timing_characters: list[tuple[int, str]] = []
        for index, word in enumerate(words):
            timing_characters.extend(((index, character) for _offset, character in _alignment_characters(str(word.get('text', '')))))
        cut_character = sum((1 for offset, _character in chars if offset < end))
        next_word_index = timing_characters[cut_character][0] if timing_characters and [character for _index, character in timing_characters] == semantic_characters and (0 < cut_character < len(timing_characters)) else None
        last_retained_word_index = timing_characters[cut_character - 1][0] if isinstance(next_word_index, int) else None
        previous_positive_index = next((index for index in range(int(last_retained_word_index or 0), -1, -1) if int(words[index].get('source_end_us', -1)) > int(words[index].get('source_start_us', -1))), None)
        if not isinstance(next_word_index, int) or not isinstance(last_retained_word_index, int) or next_word_index == last_retained_word_index or (previous_positive_index is None):
            raise PrestoryRoughcutError(f"{item['relative_path']}REDACTED_4223")
        boundary = int(words[next_word_index]['source_start_us'])
        zero_tail = words[previous_positive_index + 1:last_retained_word_index + 1]
        if int(words[previous_positive_index]['source_end_us']) != boundary or int(words[next_word_index]['source_end_us']) <= boundary or (not zero_tail) or any((int(word.get('source_start_us', -1)) != boundary or int(word.get('source_end_us', -1)) != boundary for word in zero_tail)):
            raise PrestoryRoughcutError(f"{item['relative_path']}REDACTED_4223")
        authority = 'existing_full_transcript_next_take_onset_after_zero_tail'
    else:
        if any((indexes[n] == word_index for n, (offset, _) in enumerate(chars) if offset >= end)):
            raise PrestoryRoughcutError(f"{item['relative_path']}REDACTED_4223")
        boundary = int(words[word_index]['source_end_us'])
    if authority == 'existing_full_transcript_word_end' and (not 0 <= int(words[word_index]['source_start_us']) < boundary <= int(item['duration_us'])):
        raise PrestoryRoughcutError(f"{item['relative_path']}REDACTED_4224")
    if not 0 < boundary <= int(item['duration_us']):
        raise PrestoryRoughcutError(f"{item['relative_path']}REDACTED_4224")
    return {'source_end_us': boundary, 'transcript_character_end': end, 'timing_authority': authority}

def explicitly_aborted_take_disposition(item: dict[str, Any]) -> dict[str, Any] | None:
    review = take_structure_review(item)
    if not isinstance(review, dict) or review.get('classification') != 'explicitly_aborted_source':
        return None
    return {'classification': 'explicitly_aborted_source', 'semantic_text': str(review.get('semantic_text', '')), 'audio_disposition': PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION, 'visual_eligibility_policy': ABORTED_TAKE_VISUAL_POLICY, 'take_structure_review': review}

def _confirmed_direction_prefix(item: dict[str, Any]) -> dict[str, Any] | None:
    semantic_review = item.get('semantic_transcription_review', {})
    if not isinstance(semantic_review, dict):
        return None
    semantic_text = str(semantic_review.get('transcript', ''))
    prefix = leading_production_direction_prefix(semantic_text)
    if not isinstance(prefix, dict):
        return None
    prefix_text = _normalized_speech(str(prefix.get('text', '')))
    confidence = str(prefix.get('confidence', ''))
    confirmed_contextual = bool(re.fullmatch('REDACTED_4225', prefix_text))
    if confidence != 'strong' and (not confirmed_contextual):
        return None
    return prefix

def _confirmed_opening_prefix(item: dict[str, Any], *, review: dict[str, Any] | None=None) -> dict[str, Any] | None:
    prefix = _confirmed_direction_prefix(item)
    if prefix is None:
        return None
    if review is None:
        review = take_structure_review(item)
    if review is not None:
        takes = review.get('takes', [])
        if not any((take.get('status') == 'successful' for take in takes)):
            return None
        prefix_end = int(prefix.get('transcript_character_end', 0))
        if any((take.get('status') == 'successful' and take.get('transcript_character_start') == 0 and (take.get('body_character_start') == 0) and (int(take.get('transcript_character_end', 0)) > prefix_end) for take in takes)):
            return None
    semantic_text = str(item.get('semantic_transcription_review', {}).get('transcript', ''))
    suffix = _normalized_speech(semantic_text[int(prefix.get('transcript_character_end', 0)):])
    if not suffix:
        return None
    return prefix

def production_direction_only_disposition(item: dict[str, Any]) -> dict[str, Any] | None:
    review = take_structure_review(item)
    if review and review.get('classification') in {'failed_speech_visual_retained', 'context_only_source'}:
        return {'classification': review['classification'], 'semantic_text': review['semantic_text'], 'audio_disposition': PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION, 'visual_eligibility_policy': PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY}
    prefix = _confirmed_direction_prefix(item)
    if prefix is None:
        return None
    semantic_text = str(item.get('semantic_transcription_review', {}).get('transcript', ''))
    suffix = _normalized_speech(semantic_text[int(prefix.get('transcript_character_end', 0)):])
    if _DIRECTION_ONLY_TRAILING_PARTICLES.fullmatch(suffix) is None:
        return None
    return {'classification': 'production_direction_only', 'semantic_text': semantic_text, 'semantic_prefix': str(prefix.get('text', '')), 'audio_disposition': PRODUCTION_DIRECTION_ONLY_AUDIO_DISPOSITION, 'visual_eligibility_policy': PRODUCTION_DIRECTION_ONLY_VISUAL_POLICY}

def _indexed_word_positions(item: dict[str, Any]) -> list[dict[str, Any]]:
    words: list[dict[str, Any]] = []
    for segment in item.get('segments', []):
        if not isinstance(segment, dict):
            continue
        for word in segment.get('words', []):
            if not isinstance(word, dict):
                continue
            start = word.get('start_us')
            end = word.get('end_us')
            if start is None:
                start = seconds_to_us(word.get('start', -1))
            if end is None:
                end = seconds_to_us(word.get('end', -1))
            text = str(word.get('word', word.get('text', ''))).strip()
            if text and type(start) is int and (type(end) is int) and (0 <= start < end):
                words.append({'text': text, 'source_start_us': start, 'source_end_us': end})
    return words

def _source_position_identity(item: dict[str, Any]) -> dict[str, Any]:
    return {'locator_version': 1, 'source_path': item.get('speech_activity_review', {}).get('source_identity', {}).get('path'), 'source': {key: item.get(key) for key in ('relative_path', 'bytes', 'modified_ns', 'duration_us')}, 'complete_semantic_text': item.get('semantic_transcription_review', {}).get('transcript', ''), 'reference_words': _indexed_word_positions(item)}

def _boundary_word_positions(item: dict[str, Any]) -> list[dict[str, Any]]:
    saved = (item.get('prestory_roughcut') or {}).get('source_word_timing', {})
    if saved.get('input') == _source_position_identity(item):
        return saved['words']
    return _indexed_word_positions(item)

def _prefix_position_identity(item: dict[str, Any]) -> dict[str, Any]:
    identity = _source_position_identity(item)
    prefix = _confirmed_prestory_prefix(item)
    if isinstance(prefix, dict) and prefix.get('classification') in CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS:
        identity['take_structure_version'] = TAKE_STRUCTURE_VERSION
        identity['selected_prefix'] = {key: prefix.get(key) for key in ('transcript_character_start', 'transcript_character_end', 'classification')}
    return identity

def confirmed_leading_production_direction_removal(item: dict[str, Any]) -> dict[str, Any] | None:
    zero_audio = explicitly_aborted_take_disposition(item) or production_direction_only_disposition(item)
    prefix = None if zero_audio is not None else _confirmed_prestory_prefix(item)
    if prefix is None:
        return None
    saved = (item.get('prestory_roughcut') or {}).get('prefix_position')
    if isinstance(saved, dict) and saved.get('input') == _prefix_position_identity(item):
        point = saved.get('result') or {}
        useful = point.get('retained_word_start_us')
        end = protected_original_onset_start(useful, 0, prefix_excluded_audio_end(point)) if isinstance(useful, int) and point.get('locator_evidence') else None
        if isinstance(useful, int) and isinstance(end, int) and (0 < end <= useful < item['duration_us']) and (point.get('preroll_us') == ORIGINAL_ONSET_PREROLL_US) and point.get('locator_evidence'):
            return {'source_start_us': 0, 'source_end_us': end, 'useful_source_start_us': useful, 'preroll_us': ORIGINAL_ONSET_PREROLL_US, 'semantic_prefix': str(prefix.get('text', '')), 'classification': str(prefix.get('classification')), 'timing_authority': point['position_precision']}
    semantic_text = str(item['semantic_transcription_review'].get('transcript', ''))
    confirmed_take_prefix = prefix.get('classification') in CONFIRMED_TAKE_PREFIX_CLASSIFICATIONS
    suffix = _normalized_speech(semantic_text[int(prefix['transcript_character_end']):])
    useful_start_us: int | None = None
    timed_words: list[tuple[str, int]] = []
    for segment in item.get('segments', []):
        if not isinstance(segment, dict):
            continue
        words = segment.get('words', [])
        if not isinstance(words, list):
            words = []
        for word in words:
            if not isinstance(word, dict):
                continue
            word_text = _normalized_speech(str(word.get('word', word.get('text', ''))))
            if not word_text or not (suffix.startswith(word_text) or word_text.startswith(suffix[:1])):
                continue
            raw_start = word.get('start_us')
            if raw_start is None:
                raw_start = seconds_to_us(word.get('start', 0))
            timed_words.append((word_text, int(raw_start)))
            useful_start_us = int(raw_start)
            break
        if useful_start_us is None:
            for word in words:
                if not isinstance(word, dict):
                    continue
                word_text = _normalized_speech(str(word.get('word', word.get('text', ''))))
                if not word_text:
                    continue
                raw_start = word.get('start_us')
                if raw_start is None:
                    raw_start = seconds_to_us(word.get('start', 0))
                timed_words.append((word_text, int(raw_start)))
        if useful_start_us is not None:
            break
        segment_text = _normalized_speech(str(segment.get('text', '')))
        if segment.get('timing_precision') != 'source_range_pending_precise_location' and segment_text and (suffix.startswith(segment_text) or segment_text.startswith(suffix[:1])):
            raw_start = segment.get('start_us')
            if raw_start is None:
                raw_start = seconds_to_us(segment.get('start', 0))
            useful_start_us = int(raw_start)
            break
    if useful_start_us is None:
        for index, (word_text, _word_start_us) in enumerate(timed_words[:-1]):
            if word_text == 'REDACTED_4226' or word_text.endswith('REDACTED_4226'):
                useful_start_us = timed_words[index + 1][1]
                break
    if useful_start_us is None:
        return None
    if confirmed_take_prefix:
        return None
    removal_end_us = protected_original_onset_start(useful_start_us, 0)
    if removal_end_us < MIN_RANGE_US:
        return None
    return {'source_start_us': 0, 'source_end_us': removal_end_us, 'useful_source_start_us': useful_start_us, 'preroll_us': ORIGINAL_ONSET_PREROLL_US, 'semantic_prefix': str(prefix.get('text', '')), 'classification': str(prefix.get('classification')), 'timing_authority': 'faster_whisper_first_equal_useful_word'}

def _roughcut_plan_inputs(item: dict[str, Any], source_path: Path) -> dict[str, Any]:
    result = {'version': 1, 'source_path': str(source_path.resolve()), 'pacing_profile': 'natural_dialogue', 'has_audio': item.get('has_audio'), 'segments': item.get('segments', []), 'speech_cleanup_review': item.get('speech_cleanup_review', {})}
    review = take_structure_review(item)
    if review is not None:
        result['take_structure_review'] = review
    if _retains_unlocated_body_prefix(item):
        result['source_retention'] = 'complete_successful_source_without_word_cut'
    if source_start_retention(item) is not None:
        result['source_start_retention'] = source_start_retention(item)
    failure = source_audio_alignment_failure(item)
    if failure is not None:
        result['source_audio_alignment_failure'] = failure
    return result

def source_audio_alignment_failure(item: dict[str, Any]) -> dict[str, Any] | None:
    failure = (item.get('prestory_roughcut') or {}).get('source_audio_alignment_failure')
    if isinstance(failure, dict) and failure.get('code') in {'unstable_acoustic_alignment', 'unlocatable_required_prefix_boundary'} and (failure.get('input') == _prefix_position_identity(item)) and str(failure.get('error', '')).strip():
        return copy.deepcopy(failure)
    return None

def has_prestory_speech_text(item: dict[str, Any]) -> bool:
    return bool(str(item.get('semantic_transcription_review', {}).get('transcript') or '').strip() or any((str(row.get('text') or '').strip() for row in item.get('segments', []))))

def speech_preparation_receipt(pause_cleanup: dict[str, Any] | None) -> dict[str, str]:
    return {'mode': 'reiyo_reviewed_reversible_preview' if pause_cleanup else 'mechanical_reversible_preview', 'semantic_edit_owner': 'creative_voice_sequence'}

def prestory_roughcut_plan(item: dict[str, Any], *, source_path: Path) -> dict[str, Any]:
    duration_us = int(item['duration_us'])
    aborted = explicitly_aborted_take_disposition(item)
    direction_only = production_direction_only_disposition(item)
    alignment_failure = source_audio_alignment_failure(item)
    if alignment_failure is not None:
        return {'retained_source_ranges': [{'source_start_us': 0, 'source_end_us': duration_us}], 'removed_source_ranges': [], 'automatic_cleanup_decisions': ['unstable_acoustic_alignment_audio_discarded'], 'confirmed_prefix_exclusion': None, 'take_structure_review': take_structure_review(item), 'source_audio_disposition': UNSTABLE_ALIGNMENT_AUDIO_DISPOSITION, 'visual_eligibility_policy': 'standard_material_observation', 'proxy_has_audio': False, 'REDACTED_3769': {'mode': 'visual_only_silent_preview', 'semantic_edit_owner': 'acoustic_alignment_quality_gate'}}
    zero_audio = aborted or direction_only
    if zero_audio is not None:
        return {'retained_source_ranges': [{'source_start_us': 0, 'source_end_us': duration_us}], 'removed_source_ranges': [], 'automatic_cleanup_decisions': ['explicitly_aborted_source_discarded' if aborted is not None else 'production_direction_only_audio_discarded'], 'confirmed_prefix_exclusion': None, 'take_structure_review': take_structure_review(item), 'source_audio_disposition': zero_audio['audio_disposition'], 'visual_eligibility_policy': zero_audio['visual_eligibility_policy'], 'proxy_has_audio': False, 'REDACTED_3769': {'mode': 'visual_only_silent_preview', 'semantic_edit_owner': 'explicit_take_structure_policy' if aborted is not None else 'production_direction_only_policy'}}
    pause_removed: list[dict[str, Any]] = []
    pause_review = None
    if item.get('has_audio') is True and has_prestory_speech_text(item) and (take_structure_review(item) is not None) and (not _retains_unlocated_body_prefix(item)) and (source_start_retention(item) is None):
        pause_plan = plan_authorized_pause_cleanup([{'id': str(item.get('relative_path', '')), 'path': str(source_path.expanduser().resolve()), 'source_start_us': 0, 'source_end_us': duration_us, 'transcript_segments': item.get('segments', []), 'semantic_text': str(item.get('semantic_transcription_review', {}).get('transcript', ''))}], pacing_profile='reiyo')
        pause_review = pause_plan['segments'][0]['pause_cleanup']
        pause_removed = pause_review['removed_ranges']
    prefix_removal = confirmed_leading_production_direction_removal(item)
    if _confirmed_prestory_prefix(item) is not None and prefix_removal is None:
        raise PrestoryRoughcutError(f"{item.get('relative_path')}REDACTED_4227")
    retained, removed, decisions = automatic_roughcut_ranges(duration_us, {} if source_start_retention(item) else item.get('speech_cleanup_review', {}), pause_removed, prefix_removal)
    take_end = confirmed_take_end(item)
    if take_end is not None:
        end_us = take_end['source_end_us']
        retained = [{'source_start_us': row['source_start_us'], 'source_end_us': min(row['source_end_us'], end_us)} for row in retained if row['source_start_us'] < end_us]
        if not retained:
            raise PrestoryRoughcutError(f"{item['relative_path']}REDACTED_4228")
        removed = _merge_removals([*removed, {'source_start_us': end_us, 'source_end_us': duration_us, 'reason_codes': ['confirmed_failed_take_tail']}], duration_us)
        decisions.append('confirmed_failed_take_tail')
    if pause_review:
        pause_review['final_cut_audit'] = reiyo_final_cut_audit(retained, [pause_review])
    return {'retained_source_ranges': retained, 'removed_source_ranges': removed, 'pause_cleanup': pause_review, 'automatic_cleanup_decisions': decisions, 'confirmed_prefix_exclusion': prefix_removal, 'confirmed_take_end': take_end, 'take_structure_review': take_structure_review(item), 'source_audio_disposition': 'reviewed_source_ranges', 'visual_eligibility_policy': 'standard_material_observation', 'proxy_has_audio': item.get('has_audio') is True, 'REDACTED_3769': speech_preparation_receipt(pause_review)}

def prestory_roughcut_is_current(item: dict[str, Any], *, source_path: Path) -> bool:
    manifest = item.get('prestory_roughcut', {})
    if not isinstance(manifest, dict) or manifest.get('status') != 'ready':
        return False
    if int(manifest.get('schema_version', 0) or 0) not in {3, 4, 5, PRESTORY_ROUGHCUT_SCHEMA_VERSION}:
        return False
    try:
        source_stat = source_path.stat()
        if manifest.get('source_identity') != {'relative_path': str(item['relative_path']), 'bytes': source_stat.st_size, 'modified_ns': source_stat.st_mtime_ns, 'duration_us': int(item['duration_us'])}:
            return False
        if int(item['bytes']) != source_stat.st_size or int(item['modified_ns']) != source_stat.st_mtime_ns:
            return False
        proxy = manifest.get('proxy', {})
        proxy_path = Path(str(proxy.get('path', ''))).expanduser().resolve()
        if not proxy_path.is_file():
            return False
        if int(proxy.get('bytes', -1)) != proxy_path.stat().st_size:
            return False
        if int(proxy.get('modified_ns', -1)) != proxy_path.stat().st_mtime_ns:
            return False
    except (KeyError, OSError, TypeError, ValueError):
        return False
    aborted = explicitly_aborted_take_disposition(item)
    direction_only = production_direction_only_disposition(item)
    alignment_failure = source_audio_alignment_failure(item)
    zero_audio = aborted or direction_only or ({'audio_disposition': UNSTABLE_ALIGNMENT_AUDIO_DISPOSITION, 'visual_eligibility_policy': 'standard_material_observation'} if alignment_failure is not None else None)
    if zero_audio is None and (take_structure_review(item) is None or not has_prestory_speech_text(item)) and any(('compressed_detected_silence' in row.get('reason_codes', []) for row in manifest.get('removed_source_ranges', []))):
        return False
    boundary = confirmed_leading_production_direction_removal(item)
    if zero_audio is None and _confirmed_prestory_prefix(item) is not None and (boundary is None):
        return False
    try:
        take_end = confirmed_take_end(item)
    except PrestoryRoughcutError:
        return False
    expected_receipt = {'mode': 'visual_only_silent_preview', 'semantic_edit_owner': 'explicit_take_structure_policy' if aborted is not None else 'production_direction_only_policy' if direction_only is not None else 'acoustic_alignment_quality_gate'} if zero_audio is not None else speech_preparation_receipt(manifest.get('pause_cleanup'))
    expected_audio_disposition = str(zero_audio['audio_disposition']) if zero_audio is not None else 'reviewed_source_ranges'
    expected_visual_policy = str(zero_audio['visual_eligibility_policy']) if zero_audio is not None else 'standard_material_observation'
    return manifest.get('confirmed_prefix_exclusion') == boundary and manifest.get('take_structure_review') == take_structure_review(item) and (manifest.get('confirmed_take_end') == take_end) and (manifest.get('source_audio_disposition') == expected_audio_disposition or (zero_audio is None and manifest.get('source_audio_disposition') is None)) and (manifest.get('visual_eligibility_policy') == expected_visual_policy or (zero_audio is None and manifest.get('visual_eligibility_policy') is None)) and (manifest.get('REDACTED_3769') == expected_receipt) and (manifest.get('proxy', {}).get('has_audio') is (item.get('has_audio') is True and zero_audio is None)) and ('source_preparation_inputs' not in manifest or manifest['source_preparation_inputs'] == _roughcut_plan_inputs(item, source_path))

def timeline_map(retained: list[dict[str, int]]) -> list[dict[str, int]]:
    cursor = 0
    rows: list[dict[str, int]] = []
    for row in retained:
        duration = row['source_end_us'] - row['source_start_us']
        rows.append({'roughcut_start_us': cursor, 'roughcut_end_us': cursor + duration, **row})
        cursor += duration
    return rows

def _probe_proxy(path: Path) -> dict[str, Any]:
    completed = subprocess.run(['ffprobe', 'REDACTED_998', 'error', 'REDACTED_1002', 'REDACTED_4229', 'REDACTED_1004', 'json', str(path)], capture_output=True, text=True, errors='replace', check=False)
    if completed.returncode != 0:
        raise PrestoryRoughcutError(f'REDACTED_4230{path}')
    payload = json.loads(completed.stdout)
    stream_types = [str(row.get('codec_type')) for row in payload.get('streams', []) if isinstance(row, dict)]
    return {'duration_us': seconds_to_us(payload.get('format', {}).get('duration', 0)), 'has_video': 'video' in stream_types, 'has_audio': 'audio' in stream_types}

def _render_proxy(source: Path, output: Path, retained: list[dict[str, int]], *, has_audio: bool) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(f'.{output.stem}.{os.getpid()}.tmp.mp4')
    filter_path = output.with_name(f'.{output.stem}.{os.getpid()}.filter.txt')
    chains: list[str] = []
    video_labels: list[str] = []
    audio_labels: list[str] = []
    for index, row in enumerate(retained):
        start = row['source_start_us'] / 1000000
        end = row['source_end_us'] / 1000000
        duration = end - start
        chains.append(f'REDACTED_4231{start:.6f}REDACTED_4158{end:.6f}REDACTED_4232{index}]')
        video_labels.append(f'REDACTED_4233{index}]')
        if has_audio:
            audio_filters = [f'REDACTED_4164{start:.6f}REDACTED_4158{end:.6f}', 'REDACTED_4165']
            chains.append(f"REDACTED_4234{','.join(audio_filters)}REDACTED_4235{index}]")
            audio_labels.append(f'REDACTED_4235{index}]')
    if len(retained) == 1:
        chains.append(f'{video_labels[0]}REDACTED_4236')
        if has_audio:
            chains.append(f'{audio_labels[0]}REDACTED_4237')
    elif has_audio:
        pairs = ''.join((f'{video_labels[index]}{audio_labels[index]}' for index in range(len(retained))))
        chains.append(f'{pairs}REDACTED_1465{len(retained)}REDACTED_4238')
    else:
        chains.append(f"{''.join(video_labels)}REDACTED_1465{len(retained)}REDACTED_4239")
    filter_path.write_text(';\n'.join(chains), encoding='utf-8')
    command_prefix = ['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_1021', 'REDACTED_1015', str(source), 'REDACTED_4240', str(filter_path), 'REDACTED_1057', 'REDACTED_4241']
    if has_audio:
        command_prefix.extend(['REDACTED_1057', 'REDACTED_4242', 'REDACTED_1063', 'aac', 'REDACTED_1468', 'REDACTED_1469'])
    encoder_attempts = [['REDACTED_1059', 'libx264', 'REDACTED_1060', 'ultrafast', 'REDACTED_1061', '27']]
    try:
        completed = None
        for encoder_args in encoder_attempts:
            temporary.unlink(missing_ok=True)
            command = command_prefix + encoder_args + ['REDACTED_1090', 'REDACTED_1091', str(temporary)]
            completed = subprocess.run(command, capture_output=True, text=True, errors='replace', check=False)
            if completed.returncode == 0 and temporary.is_file() and (temporary.stat().st_size > 0):
                break
        if completed is None or completed.returncode != 0 or (not temporary.is_file()) or (temporary.stat().st_size <= 0):
            raise PrestoryRoughcutError(f'REDACTED_4243{source}: {completed.stderr.strip()}')
        temporary.replace(output)
    finally:
        filter_path.unlink(missing_ok=True)
        temporary.unlink(missing_ok=True)

def seam_audit(retained: list[dict[str, int]], *, has_audio: bool) -> dict[str, Any]:
    seams = []
    for index in range(len(retained) - 1):
        left, right = (retained[index], retained[index + 1])
        seams.append({'seam_index': index, 'left_source_end_us': int(left['source_end_us']), 'right_source_start_us': int(right['source_start_us']), 'removed_gap_us': int(right['source_start_us']) - int(left['source_end_us']), 'audio_treatment': 'source_edge_cut_without_gain_envelope' if has_audio else 'none', 'requires_normal_speed_listening': has_audio})
    return {'schema_version': 1, 'join_count': len(seams), 'all_joins_mapped': True, 'structural_checks_passed': True, 'normal_speed_listening_still_required': bool(seams and has_audio), 'seams': seams}

def _save_roughcut_manifest(path: Path, manifest: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('REDACTED_3876')
    temporary.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(temporary, path)

def restore_prestory_manifest(root: Path, output_dir: Path, item: dict[str, Any]) -> None:
    relative = str(item['relative_path'])
    manifest_path = (output_dir / Path(relative).parent / f'{Path(relative).name}_roughcut.mp4').with_suffix('REDACTED_454')
    if not manifest_path.is_file():
        return
    try:
        cached = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
        stat = (root / relative).stat()
    except (OSError, ValueError, UnicodeError):
        return
    identity = {'relative_path': relative, 'bytes': int(item['bytes']), 'modified_ns': int(item['modified_ns']), 'duration_us': int(item['duration_us'])}
    if cached.get('source_identity') == identity and stat.st_size == identity['bytes'] and (stat.st_mtime_ns == identity['modified_ns']):
        item['prestory_roughcut'] = cached

def needs_material_body_review(item: dict[str, Any]) -> bool:
    return take_structure_review(item) is None and production_direction_only_disposition(item) is None and (_confirmed_prestory_prefix(item) is not None)

def source_alignment_event(item: dict[str, Any]) -> dict[str, Any]:
    relative = str(item['relative_path'])
    duration_us = int(item['duration_us'])
    review = item.get('semantic_transcription_review', {})
    return {'source_event_id': f'REDACTED_4222{relative}', 'source_id': relative, 'source_range': {'source_start_us': 0, 'source_end_us': duration_us}, 'text': review.get('transcript', ''), 'word_timing': _boundary_word_positions(item), 'semantic_binding': {'text': review.get('transcript', ''), 'source_ranges': review.get('chunks', [])}}

def _prepare_prestory_roughcut(root: Path, output_dir: Path, item: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    relative = str(item['relative_path'])
    source = (root / relative).resolve()
    duration_us = int(item['duration_us'])
    output = output_dir / Path(relative).parent / f'{source.name}_roughcut.mp4'
    manifest_path = output.with_suffix('REDACTED_454')
    identity = {'relative_path': relative, 'bytes': int(item['bytes']), 'modified_ns': int(item['modified_ns']), 'duration_us': duration_us}
    source_stat = source.stat()
    if source_stat.st_size != identity['bytes'] or source_stat.st_mtime_ns != identity['modified_ns']:
        raise PrestoryRoughcutError(f'{relative}REDACTED_4244')
    restore_prestory_manifest(root, output_dir, item)
    cached = item.get('prestory_roughcut') or {}
    inputs = _roughcut_plan_inputs(item, source)
    existing = item.get('prestory_roughcut') or {}
    if existing.get('source_identity') == identity and existing.get('source_preparation_inputs') == inputs and prestory_roughcut_is_current(item, source_path=source):
        return (existing, {'source': relative, 'manifest_reused': True, 'proxy_reused': True})
    zero_audio = explicitly_aborted_take_disposition(item) or production_direction_only_disposition(item)
    prefix = None if zero_audio is not None else _confirmed_prestory_prefix(item)
    review = item.get('semantic_transcription_review', {})
    event = source_alignment_event(item)
    try:
        confirmed_take_end(item)
    except PrestoryRoughcutError:

        def saved_tail_usable(words: list[dict[str, Any]]) -> bool:
            saved_item = copy.deepcopy(item)
            saved_item['prestory_roughcut'] = {**(saved_item.get('prestory_roughcut') or {}), 'source_word_timing': {'input': _source_position_identity(item), 'words': words}}
            try:
                confirmed_take_end(saved_item)
            except PrestoryRoughcutError:
                return False
            return True
        words = _local_audio_word_timing(root, event, saved_words_usable=saved_tail_usable)
        saved = {**(item.get('prestory_roughcut') or {}), 'source_identity': identity, 'source_word_timing': {'input': _source_position_identity(item), 'words': words}}
        item['prestory_roughcut'] = saved
        _save_roughcut_manifest(manifest_path, saved)
        confirmed_take_end(item)
        event['word_timing'] = words
        cached = saved
    if prefix is not None and confirmed_leading_production_direction_removal(item) is None:
        bound = bind_contextual_take_review(item, item.get('contextual_take_review'))
        try:
            point = _context_tail_chunk_onset_position(item, prefix)
            if point is None:
                point = locate_retained_prefix_boundary(root, event, prefix, optional_body_prefix=bound is not None and _optional_body_prefix(item, bound))
        except SmartEditError as exc:
            optional_prefix = bound is not None and _optional_body_prefix(item, bound)
            optional_unlocated = optional_prefix and isinstance(exc, RetainedOnsetUnavailable)
            unstable_alignment = 'REDACTED_4245' in str(exc)
            required_prefix_unlocated = not optional_prefix and isinstance(exc, RetainedOnsetUnavailable)
            if not optional_unlocated and (not unstable_alignment) and (not required_prefix_unlocated):
                raise
            saved = {**(item.get('prestory_roughcut') or {}), 'source_identity': identity, 'retained_body_prefix': {'input': _body_prefix_retention_input(item, bound)}}
            saved.pop('prefix_position', None)
            if unstable_alignment or required_prefix_unlocated:
                saved.pop('retained_body_prefix', None)
                saved['source_audio_alignment_failure'] = {'code': 'unstable_acoustic_alignment' if unstable_alignment else 'unlocatable_required_prefix_boundary', 'input': _prefix_position_identity(item), 'error': str(exc)}
        else:
            saved = {**(item.get('prestory_roughcut') or {}), 'source_identity': identity, 'prefix_position': {'input': _prefix_position_identity(item), 'result': point}}
        item['prestory_roughcut'] = saved
        _save_roughcut_manifest(manifest_path, saved)
        cached = saved
        inputs = _roughcut_plan_inputs(item, source)
    plan = prestory_roughcut_plan(item, source_path=source)
    preparation_receipt = plan['REDACTED_3769']
    retained = plan['retained_source_ranges']
    removed = plan['removed_source_ranges']
    decisions = plan['automatic_cleanup_decisions']
    confirmed_prefix_exclusion = plan['confirmed_prefix_exclusion']
    current_take_structure_review = plan['take_structure_review']
    source_audio_disposition = plan['source_audio_disposition']
    visual_eligibility_policy = plan['visual_eligibility_policy']
    expected_audio = bool(plan['proxy_has_audio'])
    existing = item.get('prestory_roughcut', {})
    if isinstance(existing, dict) and (existing.get('schema_version') == PRESTORY_ROUGHCUT_SCHEMA_VERSION and existing.get('source_identity') == identity and (existing.get('REDACTED_3769') == preparation_receipt) and (existing.get('retained_source_ranges') == retained) and (existing.get('removed_source_ranges') == removed) and (existing.get('confirmed_prefix_exclusion') == confirmed_prefix_exclusion) and (existing.get('take_structure_review') == current_take_structure_review) and (existing.get('source_audio_disposition') == source_audio_disposition) and (existing.get('visual_eligibility_policy') == visual_eligibility_policy) and (existing.get('source_preparation_inputs') == inputs) and prestory_roughcut_is_current(item, source_path=source)):
        return (existing, {'source': relative, 'manifest_reused': True, 'proxy_reused': True})
    if cached and output.is_file():
        if cached.get('schema_version') == PRESTORY_ROUGHCUT_SCHEMA_VERSION and cached.get('source_identity') == identity and (cached.get('REDACTED_3769') == preparation_receipt) and (cached.get('retained_source_ranges') == retained) and (cached.get('removed_source_ranges') == removed) and (cached.get('confirmed_prefix_exclusion') == confirmed_prefix_exclusion) and (cached.get('take_structure_review') == current_take_structure_review) and (cached.get('source_audio_disposition') == source_audio_disposition) and (cached.get('visual_eligibility_policy') == visual_eligibility_policy) and (cached.get('source_preparation_inputs') == inputs) and (cached.get('proxy', {}).get('has_audio') is expected_audio) and (int(cached.get('proxy', {}).get('bytes', -1)) == output.stat().st_size) and (int(cached.get('proxy', {}).get('modified_ns', -1)) == output.stat().st_mtime_ns):
            return (cached, {'source': relative, 'manifest_reused': True, 'proxy_reused': True})
    reusable_existing_proxy = output.is_file() and cached.get('source_identity') == identity and (cached.get('retained_source_ranges') == retained) and (cached.get('proxy', {}).get('has_audio') is expected_audio) and (int(cached.get('proxy', {}).get('bytes', -1)) == output.stat().st_size) and (int(cached.get('proxy', {}).get('modified_ns', -1)) == output.stat().st_mtime_ns)
    if not reusable_existing_proxy:
        _render_proxy(source, output, retained, has_audio=expected_audio)
    proxy_probe = _probe_proxy(output)
    if not proxy_probe['has_video'] or proxy_probe['has_audio'] is not expected_audio:
        raise PrestoryRoughcutError(f'{relative}REDACTED_4246')
    mapped_duration_us = sum((row['source_end_us'] - row['source_start_us'] for row in retained))
    if abs(proxy_probe['duration_us'] - mapped_duration_us) > 200000:
        raise PrestoryRoughcutError(f'{relative}REDACTED_4247')
    proxy_seams = seam_audit(retained, has_audio=expected_audio)
    if reusable_existing_proxy:
        if isinstance(cached.get('seam_audit'), dict):
            proxy_seams = copy.deepcopy(cached['seam_audit'])
        elif expected_audio:
            for seam in proxy_seams['seams']:
                seam['audio_treatment'] = 'historical_proxy_gain_envelope_unverified'
    manifest = {'schema_version': PRESTORY_ROUGHCUT_SCHEMA_VERSION, 'status': 'ready', 'source_identity': identity, 'review_policy': 'automatic_no_manual_gate', 'story_viewing_source': 'prestory_roughcut_proxy', 'source_files_untouched': True, 'retained_source_ranges': retained, 'removed_source_ranges': removed, 'automatic_cleanup_decisions': decisions, 'confirmed_prefix_exclusion': confirmed_prefix_exclusion, 'confirmed_take_end': plan.get('confirmed_take_end'), 'take_structure_review': current_take_structure_review, 'source_audio_disposition': source_audio_disposition, 'visual_eligibility_policy': visual_eligibility_policy, 'REDACTED_3769': preparation_receipt, 'source_preparation_inputs': inputs, 'pause_cleanup': plan.get('pause_cleanup'), 'retained_body_prefix': (item.get('prestory_roughcut') or {}).get('retained_body_prefix', {}), 'source_start_retention': (item.get('prestory_roughcut') or {}).get('source_start_retention'), 'prefix_position': (item.get('prestory_roughcut') or {}).get('prefix_position', {}), 'source_word_timing': (item.get('prestory_roughcut') or {}).get('source_word_timing', {}), 'source_audio_alignment_failure': source_audio_alignment_failure(item), 'timeline_map': timeline_map(retained), 'seam_audit': proxy_seams, 'proxy': {'path': str(output), 'bytes': output.stat().st_size, 'modified_ns': output.stat().st_mtime_ns, 'duration_us': proxy_probe['duration_us'], 'has_video': proxy_probe['has_video'], 'has_audio': proxy_probe['has_audio']}}
    _save_roughcut_manifest(manifest_path, manifest)
    return (manifest, {'source': relative, 'manifest_reused': False, 'proxy_reused': reusable_existing_proxy})

def prepare_prestory_roughcuts(root: Path, materials: list[dict[str, Any]], output_dir: Path, *, max_workers: int=4, consumer_source_ids: set[str] | None=None) -> dict[str, Any]:
    root = root.resolve()
    output_dir = output_dir.resolve()
    requested = {value.replace('\\', '/').casefold() for value in consumer_source_ids or set() if str(value).strip()}
    selected = [item for item in materials if not requested or str(item.get('relative_path', '')).replace('\\', '/').casefold() in requested]
    workers = max(1, min(int(max_workers), 4, len(selected) or 1))

    def prepare(item: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        return _prepare_prestory_roughcut(root, output_dir, item)
    entries = selected
    if workers == 1:
        prepared = [prepare(entry) for entry in entries]
    else:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            prepared = list(executor.map(prepare, entries))
    manifests = [row[0] for row in prepared]
    reuse = [row[1] for row in prepared]
    for item, manifest in zip(selected, manifests, strict=True):
        item['prestory_roughcut'] = manifest
    return {'source_count': len(selected), 'manifest_reused': [row['source'] for row in reuse if row['manifest_reused']], 'proxy_reused': [row['source'] for row in reuse if row['proxy_reused']], 'proxy_rendered': [row['source'] for row in reuse if not row['proxy_reused']]}

def main() -> None:
    parser = argparse.ArgumentParser(description='REDACTED_4248')
    parser.add_argument('REDACTED_4249', type=Path, required=True)
    parser.add_argument('REDACTED_1185', type=Path)
    parser.add_argument('REDACTED_4250', type=int, default=4)
    args = parser.parse_args()
    index_path = args.index.expanduser().resolve()
    data = json.loads(index_path.read_text(encoding='utf-8-sig'))
    root = Path(str(data['root'])).resolve()
    output_dir = args.output_dir.expanduser().resolve() if args.output_dir else index_path.parent / 'REDACTED_3564'
    materials = data.get('materials')
    if not isinstance(materials, list):
        raise PrestoryRoughcutError('REDACTED_4251')
    prepare_prestory_roughcuts(root, materials, output_dir, max_workers=args.max_workers)
    data['prestory_roughcut_count'] = sum((1 for item in materials if item.get('prestory_roughcut', {}).get('status') == 'ready'))
    data['story_viewing_ready'] = bool(materials) and all((item.get('prestory_roughcut', {}).get('status') == 'ready' for item in materials))
    index_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'ok': True, 'count': len(materials), 'output_dir': str(output_dir)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    try:
        main()
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as exc:
        raise SystemExit(str(exc)) from exc
