from __future__ import annotations
import copy
import hashlib
import json
import random
from pathlib import Path
from typing import Any, Iterable
ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / 'config' / 'aheng_bgm_database.json'
XIUMING_RHYTHM_MODEL = ROOT / 'training' / 'REDACTED_1198' / 'xiuming-rhythm-model.json'

def load_xiuming_rhythm_model(path: str | Path=XIUMING_RHYTHM_MODEL) -> dict[str, Any]:
    source = Path(path).expanduser().resolve()
    value = json.loads(source.read_text(encoding='utf-8-sig'))
    if value.get('schema_version') != 1 or value.get('model_id') != 'xiuming_music_cut_v1':
        raise ValueError(f'REDACTED_1199{source}')
    if len(value.get('source_samples', [])) != 7:
        raise ValueError(f'REDACTED_1200{source}')
    return value

def load_bgm_database(path: str | Path=DATABASE) -> dict[str, dict[str, Any]]:
    source = Path(path).expanduser().resolve()
    value = json.loads(source.read_text(encoding='utf-8-sig'))
    if value.get('schema_version') != 1 or value.get('database_id') != 'aheng_bgm_v1':
        raise ValueError(f'REDACTED_1201{source}')
    tracks = value.get('tracks')
    if not isinstance(tracks, dict) or len(tracks) < 12:
        raise ValueError(f'REDACTED_1202{source}')
    normalized: dict[str, dict[str, Any]] = {}
    for track_id, raw in tracks.items():
        if not isinstance(raw, dict):
            raise ValueError(f'REDACTED_1203{track_id}')
        target = Path(str(raw.get('path', ''))).expanduser().resolve()
        if not target.is_file():
            raise ValueError(f'REDACTED_1204{track_id}: {target}')
        tags = [str(value).strip() for value in raw.get('tags', []) if str(value).strip()]
        scene_tags = [str(value).strip() for value in raw.get('scene_tags', []) if str(value).strip()]
        row = dict(raw)
        row.update({'path': str(target), 'tags': tags, 'scene_tags': scene_tags, 'cue_terms': list(dict.fromkeys([*tags, *scene_tags])), 'material_id': f'REDACTED_1205{track_id}', 'availability': 'executable_local_file', 'selectable_by_exact_id': True})
        normalized[str(track_id)] = row
    return normalized

def model_bgm_catalog(*, reference_sample_id: str='', creator_ids: Iterable[str]=(), excluded_ids: Iterable[str]=(), editing_family: str | None=None, selection_key: str='', selected_id: str='', retained_ids: Iterable[str]=()) -> dict[str, dict[str, Any]]:
    excluded = {str(value) for value in excluded_ids}
    creators = {str(value) for value in creator_ids}
    atmosphere = editing_family == 'atmosphere_bgm'
    xiuming_model = load_xiuming_rhythm_model()
    xiuming_rankings = {str(row['bgm_id']): row for row in (xiuming_model or {}).get('candidate_music_rankings', [])}
    rows: dict[str, dict[str, Any]] = {}
    for track_id, raw in load_bgm_database().items():
        if track_id in excluded:
            continue
        row = dict(raw)
        row['reference_priority'] = reference_sample_id in {str(value) for value in raw.get('reference_sample_ids', [])}
        row['creator_affinity'] = bool(creators & {str(value) for value in raw.get('creator_ids', [])})
        if track_id in xiuming_rankings:
            measured = xiuming_rankings[track_id]
            row['creator_affinity'] = not atmosphere
            row['xiuming_music_fit_score'] = measured['fit_score']
            row['measured_tempo_bpm'] = measured['tempo_bpm']
            row['measured_onsets_per_minute'] = measured['onsets_per_minute']
            row['measured_music_duration_us'] = round(measured['analyzed_duration_seconds'] * 1000000)
            row['rhythm_evidence_model_id'] = xiuming_model['model_id']
            row['measured_beat_times_us'] = measured['beat_times_us']
        rows[track_id] = row
    if not rows:
        raise ValueError('REDACTED_1206')
    if selected_id:
        if selected_id not in rows:
            raise ValueError('REDACTED_1207' + selected_id)
        return {selected_id: rows[selected_id]}
    rng = random.Random(selection_key) if selection_key else random.SystemRandom()
    retained = list(dict.fromkeys((str(value) for value in retained_ids)))
    if any((track_id not in rows for track_id in retained)):
        raise ValueError('REDACTED_1208' + ','.join(retained))
    choices = retained[:3]
    pool = sorted(set(rows) - set(choices))
    choices.extend(rng.sample(pool, min(3 - len(choices), len(pool))))
    return {track_id: rows[track_id] for track_id in choices}

def creator_rhythm_plan(creator_ids: Iterable[str], bgm_id: str, total_duration_us: int, *, editing_family: str | None=None, source_start_us: int=0) -> dict[str, Any] | None:
    creators = {str(value) for value in creator_ids}
    atmosphere = editing_family == 'atmosphere_bgm'
    if not atmosphere and creators != {'xiuming'}:
        return None
    model = load_xiuming_rhythm_model()
    row = next((item for item in model['candidate_music_rankings'] if item['bgm_id'] == bgm_id), None)
    if row is None:
        raise ValueError(f'REDACTED_1209{bgm_id}')
    if source_start_us < 0 or total_duration_us <= 0:
        raise ValueError('REDACTED_1210')
    measured_duration_us = round(float(row['analyzed_duration_seconds']) * 1000000)
    if source_start_us + total_duration_us > measured_duration_us:
        raise ValueError(f'REDACTED_1211{bgm_id}REDACTED_1212')
    beat_times = [int(value) - source_start_us for value in row['beat_times_us'] if source_start_us <= int(value) <= source_start_us + int(total_duration_us)]
    if len(beat_times) < 2:
        raise ValueError(f'REDACTED_1213{bgm_id}')
    contract = model['runtime_contract']
    return {'model_id': 'aheng_atmosphere_music_clock_v1' if atmosphere else model['model_id'], 'evidence_model_id': model['model_id'], 'editing_family': editing_family, 'music_source_start_us': source_start_us, 'bgm_id': bgm_id, 'bpm': round(float(row['tempo_bpm']), 6), 'beat_offset_us': beat_times[0], 'beat_times_us': beat_times, 'subdivision': 1, 'min_gap_us': 0, 'cut_snap_tolerance_us': int(contract['cut_snap_tolerance_us']), 'minimum_visible_shot_us': int(contract['minimum_visible_shot_us']), **({'caption_font': str(contract['caption_font']), 'caption_layout': str(contract['caption_layout'])} if not atmosphere else {}), 'training_source_sample_count': len(model['source_samples']), 'measured_music_fit_score': float(row['fit_score'])}

def compile_music_beat_windows(bgm_id: str, beat_groups: list[int], *, start_beat: int=0) -> dict[str, Any]:
    if not beat_groups or type(start_beat) is not int or start_beat < 0 or any((type(value) is not int or value < 1 for value in beat_groups)):
        raise ValueError('REDACTED_1214')
    model = load_xiuming_rhythm_model()
    row = next((item for item in model['candidate_music_rankings'] if item['bgm_id'] == bgm_id), None)
    if row is None or bgm_id not in load_bgm_database():
        raise ValueError('REDACTED_1215' + bgm_id)
    beats = row['beat_times_us']
    last_beat = start_beat + sum(beat_groups)
    if last_beat >= len(beats):
        raise ValueError('REDACTED_1216')
    source_start = int(beats[start_beat])
    windows, cursor = ([], start_beat)
    for index, group in enumerate(beat_groups):
        stop = cursor + group
        a, b = (int(beats[cursor]) - source_start, int(beats[stop]) - source_start)
        if b <= a:
            raise ValueError('REDACTED_1217')
        windows.append({'beat_index': index, 'start_beat': cursor, 'end_beat': stop, 'timeline_start_us': a, 'timeline_end_us': b, 'duration_us': b - a})
        cursor = stop
    return {'schema_version': 1, 'bgm_id': bgm_id, 'start_beat': start_beat, 'beat_groups': list(beat_groups), 'timing_source': 'measured_music_beats', 'evidence_model_id': model['model_id'], 'music_source_start_us': source_start, 'duration_us': windows[-1]['timeline_end_us'], 'visual_windows': windows}

def align_visual_program_to_rhythm(visual_program: dict[str, Any], audio_program: dict[str, Any], rhythm_plan: dict[str, Any] | None) -> dict[str, Any]:
    if rhythm_plan is None:
        return visual_program
    result = copy.deepcopy(visual_program)
    spans = result.get('spans', [])
    if not isinstance(spans, list):
        raise ValueError('REDACTED_1218')
    protected = {0, int(result.get('duration_us', 0))}
    for segment in audio_program.get('segments', []):
        protected.add(int(segment.get('timeline_start_us', 0)))
        protected.add(int(segment.get('timeline_end_us', 0)))
    for anchor in audio_program.get('semantic_time_anchors', []):
        protected.add(int(anchor.get('timeline_start_us', 0)))
        protected.add(int(anchor.get('timeline_end_us', 0)))
    eligible = [span for span in spans if span.get('role') != 'speaker_anchor' and span.get('carrier_only') is not True and (span.get('coverage_mode', 'full_frame') != 'partial_overlay') and isinstance(span.get('source_start_us'), int) and isinstance(span.get('source_end_us'), int)]
    eligible.sort(key=lambda row: (int(row['timeline_start_us']), int(row['timeline_end_us'])))
    beats = [int(value) for value in rhythm_plan.get('beat_times_us', [])]
    tolerance = int(rhythm_plan.get('cut_snap_tolerance_us', 120000))
    minimum = int(rhythm_plan.get('minimum_visible_shot_us', 350000))
    changes = []

    def refresh_mapping(span: dict[str, Any]) -> None:
        duration = int(span['timeline_end_us']) - int(span['timeline_start_us'])
        source_duration = int(span['source_end_us']) - int(span['source_start_us'])
        rate = round(source_duration / duration, 9)
        span['playback_rate'] = rate
        span['source_timeline_mapping'] = {'timeline_start_us': int(span['timeline_start_us']), 'timeline_end_us': int(span['timeline_end_us']), 'source_start_us': int(span['source_start_us']), 'source_end_us': int(span['source_end_us']), 'playback_rate': rate}
    for left, right in zip(eligible, eligible[1:]):
        boundary = int(left['timeline_end_us'])
        if boundary != int(right['timeline_start_us']) or boundary in protected:
            continue
        nearest = None
        for candidate in sorted(beats, key=lambda value: (abs(value - boundary), value)):
            if abs(candidate - boundary) > tolerance:
                break
            if candidate == boundary:
                break
            if any((min(boundary, candidate) <= point <= max(boundary, candidate) for point in protected)):
                continue
            if candidate - int(left['timeline_start_us']) < minimum:
                continue
            if int(right['timeline_end_us']) - candidate < minimum:
                continue
            left_rate = (int(left['source_end_us']) - int(left['source_start_us'])) / (candidate - int(left['timeline_start_us']))
            right_rate = (int(right['source_end_us']) - int(right['source_start_us'])) / (int(right['timeline_end_us']) - candidate)
            if 0.5 <= left_rate <= 2.0 and 0.5 <= right_rate <= 2.0:
                nearest = candidate
                break
        if nearest is None:
            continue
        left['timeline_end_us'] = nearest
        right['timeline_start_us'] = nearest
        refresh_mapping(left)
        refresh_mapping(right)
        changes.append({'left_visual_span_id': str(left.get('visual_span_id', '')), 'right_visual_span_id': str(right.get('visual_span_id', '')), 'original_boundary_us': boundary, 'aligned_boundary_us': nearest, 'shift_us': nearest - boundary})
    result['rhythm_alignment'] = {'model_id': rhythm_plan.get('model_id'), 'bgm_id': rhythm_plan.get('bgm_id'), 'measured_bpm': rhythm_plan.get('bpm'), 'eligible_boundary_count': max(0, len(eligible) - 1), 'aligned_boundary_count': len(changes), 'protected_boundary_count': len(protected), 'changes': changes}
    return result

def choose_bgm(text: str, *, reference_sample_id: str='', creator_ids: Iterable[str]=(), excluded_ids: Iterable[str]=(), stable_key: str='') -> dict[str, Any]:
    catalog = model_bgm_catalog(reference_sample_id=reference_sample_id, creator_ids=creator_ids, excluded_ids=excluded_ids, selection_key=stable_key)
    lowered = str(text).casefold()
    ranked = []
    for track_id, row in catalog.items():
        matched = [term for term in row['cue_terms'] if term.casefold() in lowered]
        reference_score = 100 if row.get('reference_priority') else 0
        creator_score = 8 if row.get('creator_affinity') else 0
        semantic_score = 12 * len(matched)
        rotation = int(hashlib.sha256(f'{stable_key}REDACTED_401{track_id}'.encode()).hexdigest()[:8], 16)
        ranked.append((reference_score + creator_score + semantic_score, rotation, track_id, row, matched))
    _, _, track_id, row, matched = max(ranked, key=lambda value: (value[0], value[1]))
    return {'bgm_id': track_id, 'name': row['name'], 'path': row['path'], 'material_id': row['material_id'], 'matched_terms': matched, 'selection_source': 'aheng_bgm_database_v1', 'family': row.get('family', ''), 'energy': row.get('energy', ''), 'reference_priority': bool(row.get('reference_priority'))}
