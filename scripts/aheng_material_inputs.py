from __future__ import annotations
'REDACTED_3833'
from pathlib import Path
import json
import copy
import re
import hashlib
from typing import Any
VIDEO_EXTENSIONS = {'REDACTED_1051', 'REDACTED_1177', 'REDACTED_3543', 'REDACTED_3544', 'REDACTED_3545'}
GENERATED_VISUAL_USAGES = {'emotional_completion_broll_only', 'user_authorized_reference_montage'}
GENERATED_DIRECTORIES = {'REDACTED_1287', 'REDACTED_1301', 'QA', 'deliverables', 'REDACTED_2897', 'REDACTED_3225', 'REDACTED_3783', 'REDACTED_1749', 'REDACTED_1325', 'REDACTED_1297', 'REDACTED_3834'}

def source_video_paths(root: Path) -> list[Path]:
    return sorted(set(package_input_paths(root, VIDEO_EXTENSIONS)) | {root.resolve() / row['relative_path'] for row in approved_generated_visuals(root)}, key=lambda path: str(path).casefold())

def normalized_visual_text(value: str) -> str:
    return re.sub('REDACTED_3724', '', value).casefold()

def validate_generated_visual_approval(root: Path, row: dict[str, Any]) -> Path:
    root = root.resolve()
    path = (root / str(row.get('relative_path', ''))).resolve()
    enhanced = (root / 'REDACTED_3783').resolve()
    if not enhanced.is_relative_to(root) or not path.is_relative_to(enhanced) or (not path.is_file()) or (path.suffix.casefold() not in VIDEO_EXTENSIONS):
        raise ValueError('REDACTED_3835')
    if row.get('package_root') != str(root) or row.get('package_name') != root.name:
        raise ValueError('REDACTED_3836')
    if row.get('origin') != 'user_approved_generated_visual' or row.get('usage') not in GENERATED_VISUAL_USAGES or (not str(row.get('user_quote', '')).strip()) or (not str(row.get('operation_id', '')).strip()) or (not re.fullmatch('REDACTED_1720', str(row.get('slot', '')))) or (not normalized_visual_text(str(row.get('target_text', '')))):
        raise ValueError('REDACTED_3837')
    if (row.get('bytes'), row.get('modified_ns')) != (path.stat().st_size, path.stat().st_mtime_ns):
        raise ValueError(f'REDACTED_3838{path}')
    start, end, duration = (row.get(key) for key in ('source_start_us', 'source_end_us', 'duration_us'))
    if any((type(value) is not int for value in (start, end, duration))) or not 0 <= start < end <= duration or row.get('has_audio') is not False:
        raise ValueError('REDACTED_3839')
    return path

def approved_generated_visuals(root: Path, materials: dict[str, Any] | None=None) -> list[dict[str, Any]]:
    path = root / 'REDACTED_1297' / 'materials.json'
    if materials is None:
        materials = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    rows = materials.get('approved_generated_visuals', [])
    if not isinstance(rows, list):
        raise ValueError('REDACTED_3840')
    by_source: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('REDACTED_3841')
        validate_generated_visual_approval(root, row)
        key = str(row['relative_path']).replace('\\', '/').casefold()
        for previous in by_source.setdefault(key, []):
            if previous['slot'] != row['slot']:
                raise ValueError('REDACTED_3842')
            if row['source_start_us'] < previous['source_end_us'] and previous['source_start_us'] < row['source_end_us']:
                raise ValueError('REDACTED_3843')
        by_source[key].append(row)
    return rows

def generated_approvals_by_source(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        result.setdefault(str(row['relative_path']).replace('\\', '/').casefold(), []).append(row)
    return result

def generated_approval_for_interval(rows: list[dict[str, Any]], start: int, end: int) -> dict[str, Any] | None:
    matches = [row for row in rows if row['source_start_us'] <= start < end <= row['source_end_us']]
    if len(matches) != 1:
        if rows:
            raise ValueError('REDACTED_3844')
        return None
    return matches[0]

def validate_generated_candidate_bindings(root: Path, materials: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    grouped = generated_approvals_by_source(approved_generated_visuals(root, materials))
    observed: list[dict[str, Any]] = []
    for candidate in materials.get('visual_candidates', []):
        if not isinstance(candidate, dict):
            continue
        rows = grouped.get(str(candidate.get('source_id', '')).replace('\\', '/').casefold(), [])
        approval = candidate.get('generated_visual_approval')
        if rows and approval not in rows or (not rows and approval):
            raise ValueError('REDACTED_3845')
        if approval:
            start, end = (candidate.get('source_start_us', -1), candidate.get('source_end_us', -1))
            if not approval['source_start_us'] <= start < end <= approval['source_end_us']:
                raise ValueError('REDACTED_3846')
            observed.append(approval)
    missing = [row for rows in grouped.values() for row in rows if row not in observed]
    if missing:
        raise ValueError('REDACTED_3847' + ', '.join((f"{r['relative_path']}[{r['source_start_us']},{r['source_end_us']})" for r in missing)))
    return grouped

def generated_visual_for_slot(candidate: dict[str, Any], slot: str) -> bool:
    approval = candidate.get('generated_visual_approval')
    return not approval or approval.get('slot') == slot

def validate_generated_visual_use(candidate: dict[str, Any], slot: str, span: dict[str, Any]) -> None:
    approval = candidate.get('generated_visual_approval')
    if not approval:
        return
    target_matches = approval.get('usage') == 'user_authorized_reference_montage' and bool(normalized_visual_text(str(span.get('semantic_unit', '')))) or normalized_visual_text(approval['target_text']) in normalized_visual_text(str(span.get('semantic_unit', '')))
    if not generated_visual_for_slot(candidate, slot) or span.get('role') != 'proof' or (not approval['source_start_us'] <= span.get('source_start_us', -1) < span.get('source_end_us', -1) <= approval['source_end_us']) or (not target_matches):
        raise ValueError('REDACTED_3848')

def selected_source_video_paths(root: Path, requested: list[Path]) -> list[Path]:
    root = root.resolve()
    selected: list[Path] = []
    for value in requested:
        path = (value if value.is_absolute() else root / value).resolve()
        if not path.is_relative_to(root):
            raise ValueError(f'REDACTED_3849{path}')
        relative = path.relative_to(root)
        if any((part in GENERATED_DIRECTORIES for part in relative.parts[:-1])) or path.suffix.casefold() not in VIDEO_EXTENSIONS or (not path.is_file()):
            raise ValueError(f'REDACTED_3850{path}')
        if path not in selected:
            selected.append(path)
    if not selected:
        raise ValueError('REDACTED_3851')
    return selected

def package_input_paths(root: Path, suffixes: set[str] | None=None) -> list[Path]:
    root = root.resolve()
    normalized = {value.casefold() for value in suffixes} if suffixes is not None else None
    pending = [root]
    found: list[Path] = []
    while pending:
        directory = pending.pop()
        for item in directory.iterdir():
            if item.is_dir():
                if item.name not in GENERATED_DIRECTORIES:
                    pending.append(item)
            elif item.is_file() and (normalized is None or item.suffix.casefold() in normalized):
                found.append(item)
    return sorted(found, key=lambda item: item.relative_to(root).as_posix().casefold())

def source_identities(root: Path, files: list[Path] | None=None) -> list[dict[str, Any]]:
    root = root.resolve()
    return [{'relative_path': path.relative_to(root).as_posix(), 'bytes': path.stat().st_size, 'modified_ns': path.stat().st_mtime_ns} for path in (files if files is not None else source_video_paths(root))]

def indexed_video_duration_us(item: dict[str, Any]) -> int | None:
    span = item.get('source_time_range')
    duration = item.get('duration_us')
    if not isinstance(span, dict) or span.get('basis') not in {'video_stream', 'container_fallback'}:
        return None
    start, end = (span.get('start_us'), span.get('end_us'))
    if any((type(value) is not int for value in (start, end, duration))) or start < 0 or end <= start or (duration != end - start):
        return None
    return duration

def indexed_audio_range_us(item: dict[str, Any]) -> tuple[int, int]:
    span = item.get('audio_stream_range')
    if span is None:
        start, end = (0, item.get('duration_us'))
    elif isinstance(span, dict):
        start, end = (span.get('start_us'), span.get('end_us'))
    else:
        raise ValueError('REDACTED_3852')
    if type(start) is not int or type(end) is not int or (not 0 <= start < end):
        raise ValueError('REDACTED_3853')
    return (start, end)

def index_request_identity(root: Path, *, semantic_keywords: list[str], model: str, speech_guard_ms: int, dialect_lexicon: Path, files: list[Path] | None=None) -> dict[str, Any]:
    lexicon = dialect_lexicon.resolve()
    lexicon_identity = None
    if lexicon.is_file():
        lexicon_identity = {'path': str(lexicon), 'bytes': lexicon.stat().st_size, 'modified_ns': lexicon.stat().st_mtime_ns}
    return {'schema_version': 1, 'root': str(root.resolve()), 'sources': source_identities(root, files), 'semantic_keywords': sorted({str(value).strip() for value in semantic_keywords if str(value).strip()}), 'model': str(model), 'speech_guard_ms': int(speech_guard_ms), 'dialect_lexicon': lexicon_identity}

def frame_cache_identity(source: dict[str, Any], *, source_time_us: int, frame_spec: dict[str, Any], frame_pts: int | None=None, time_base_num: int | None=None, time_base_den: int | None=None) -> dict[str, Any]:
    return {'source': {key: source.get(key) for key in ('relative_path', 'bytes', 'modified_ns')}, 'source_time_us': int(source_time_us), 'actual_frame': {'pts': int(frame_pts), 'time_base_num': int(time_base_num), 'time_base_den': int(time_base_den)} if frame_pts is not None and time_base_num is not None and (time_base_den is not None) else None, 'frame_spec': dict(frame_spec)}

def transcription_cache_identity(source: dict[str, Any], *, model: str, vocabulary: list[str]) -> dict[str, Any]:
    return {'source_audio': {key: source.get(key) for key in ('relative_path', 'bytes', 'modified_ns', 'duration_us')}, 'model': str(model), 'vocabulary': list(vocabulary)}

def observation_cache_identity(*, sources: dict[str, Any], frames: list[dict[str, Any]], transcript_units: dict[str, Any], contract_version: int) -> dict[str, Any]:
    return {'sources': sources, 'frames': frames, 'transcript_units': transcript_units, 'observation_contract_version': int(contract_version)}

def ledger_cache_identity(*, observation_identity: Any, compile_contract_version: int) -> dict[str, Any]:
    return {'observation_identity': observation_identity, 'compile_contract_version': int(compile_contract_version)}

def task_selection_identity(*, current_requirement: str, available_object_ids: list[str]) -> dict[str, Any]:
    return {'current_requirement': str(current_requirement), 'available_object_ids': sorted((str(value) for value in available_object_ids))}

def observed_generated_windows(root: Path, materials: dict, source: Path) -> list[dict]:
    result = []
    source = source.resolve()
    observations = materials.get('material_observation_objects', {}).get('visual_interval_observations', {})
    candidates = []
    for candidate in materials.get('visual_candidates', []):
        components = candidate.get('observation_components')
        if components:
            candidates.extend(({**candidate, 'material_interval_id': part['interval_id'], 'source_start_us': part['source_start_us'], 'source_end_us': part['source_end_us']} for part in components))
        else:
            candidates.append(candidate)
    for candidate in candidates:
        approval = candidate.get('generated_visual_approval')
        interval_id = candidate.get('material_interval_id')
        observation = observations.get(interval_id)
        if not isinstance(approval, dict) or not isinstance(observation, dict):
            continue
        old_path = (root / str(candidate.get('source_id', ''))).resolve()
        if old_path != source:
            continue
        try:
            stat = old_path.stat()
            if (stat.st_size, stat.st_mtime_ns) != (approval['bytes'], approval['modified_ns']):
                continue
            start, end = (candidate['source_start_us'], candidate['source_end_us'])
            if not approval['source_start_us'] <= start < end <= approval['source_end_us']:
                continue
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if not observation.get('evidence_support'):
            continue
        if any((s.get('interval_id') != interval_id for s in observation['evidence_support'])):
            continue
        result.append({'start_us': start, 'end_us': end, 'observation': copy.deepcopy(observation), 'original_interval_id': interval_id, 'provenance': {'source': str(old_path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'source_range_us': [start, end], 'original_interval_id': interval_id, 'image_refs_namespace': 'original_observation_not_current_batch'}})
    return result

def combine_generated_candidates(candidates: list[dict]) -> list[dict]:
    grouped = {}
    for candidate in candidates:
        approval = candidate.get('generated_visual_approval')
        if approval:
            grouped.setdefault(json.dumps(approval, sort_keys=True), []).append(candidate)
    replacements = {}
    removed = set()
    for group in grouped.values():
        group = sorted(group, key=lambda c: c['source_start_us'])
        approval = group[0]['generated_visual_approval']
        if len(group) < 2 or group[0]['source_start_us'] != approval['source_start_us'] or group[-1]['source_end_us'] != approval['source_end_us'] or any((a['source_end_us'] != b['source_start_us'] for a, b in zip(group, group[1:]))) or (len({c['content_focus'] for c in group}) != 1) or any((c['usability'] not in {'primary', 'supporting'} or c['allowed_roles'] != ['proof'] or c['privacy_review'].get('contact_result') != 'clear' or (not c.get('evidence_support')) for c in group)):
            continue
        result = copy.deepcopy(group[0])
        result['source_end_us'] = group[-1]['source_end_us']
        result['visual_statement'] = 'REDACTED_1689'.join(dict.fromkeys((c['visual_statement'] for c in group)))
        result['limitations'] = list(dict.fromkeys((s for c in group for s in c['limitations'])))
        result['limitations'].append('REDACTED_3854')
        result['observation_components'] = [{'interval_id': c['material_interval_id'], 'source_start_us': c['source_start_us'], 'source_end_us': c['source_end_us']} for c in group]
        result['face_visibility'] = 'visible' if any((c.get('face_visibility') == 'visible' for c in group)) else 'not_visible_in_observation' if all((c.get('face_visibility') == 'not_visible_in_observation' for c in group)) else 'unknown'
        supports = [s for c in group for s in c['evidence_support']]
        if any((not any((s['source_start_us'] <= c['source_start_us'] < c['source_end_us'] <= s['source_end_us'] for s in c['evidence_support'])) for c in group)):
            continue
        result['evidence_support'] = [{**copy.deepcopy(supports[0]), 'interval_id': 'REDACTED_3855' + '+'.join((c['material_interval_id'] for c in group)), 'source_end_us': result['source_end_us'], 'visible_evidence': 'REDACTED_1689'.join(dict.fromkeys((s['visible_evidence'] for s in supports))), 'level': 'direct' if all((s['level'] == 'direct' for s in supports)) else 'context', 'observation_components': copy.deepcopy(result['observation_components'])}]
        replacements[id(group[0])] = result
        removed.update((id(c) for c in group[1:]))
    return [replacements.get(id(c), c) for c in candidates if id(c) not in removed]

def combine_observed_action_candidates(candidates: list[dict], action_records: dict) -> list[dict]:
    result = list(candidates)
    for source, record in action_records.items():
        groups = {}
        for candidate in candidates:
            if candidate.get('source_id') != source or candidate.get('generated_visual_approval') or candidate.get('action_observation') or (candidate.get('usability') not in {'usable', 'primary', 'supporting'}) or (candidate.get('privacy_review', {}).get('contact_result') != 'clear') or candidate.get('store_identity_review') or (not set(candidate.get('allowed_roles', [])).intersection({'aroll', 'proof'})):
                continue
            key = (tuple(sorted(candidate['allowed_roles'])), candidate.get('content_focus'), json.dumps(candidate.get('source_dimensions'), sort_keys=True))
            groups.setdefault(key, []).append(candidate)
        for action in record.get('actions', []):
            if action.get('complete_action') is not True or action.get('clear_subject') is not True:
                continue
            start, end = (action['source_start_us'], action['source_end_us'])
            for group in groups.values():
                supports = [(c, s, max(start, c['source_start_us'], s['source_start_us']), min(end, c['source_end_us'], s['source_end_us'])) for c in group for s in c.get('evidence_support', []) if s.get('level') == 'direct']
                if any((left <= start < end <= right for _, _, left, right in supports)):
                    continue
                cursor, chain = (start, [])
                while cursor < end:
                    choices = [row for row in supports if row[2] <= cursor < row[3]]
                    if not choices:
                        break
                    chosen = max(choices, key=lambda row: (row[3], row[0]['candidate_id']))
                    chain.append(chosen)
                    cursor = chosen[3]
                if cursor != end or len(chain) < 2:
                    continue
                components = [{'candidate_id': c['candidate_id'], 'interval_id': c['material_interval_id'], 'support_id': s['support_id'], 'source_start_us': left, 'source_end_us': right} for c, s, left, right in chain]
                identity = {'source_identity': record['source_identity'], 'action': action, 'components': components}
                digest = hashlib.sha256(json.dumps(identity, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]
                cid = 'REDACTED_3856' + digest
                if any((c['candidate_id'] == cid for c in result)):
                    continue
                item = copy.deepcopy(chain[0][0])
                interval_id = 'REDACTED_3855' + '+'.join(dict.fromkeys((row['interval_id'] for row in components)))
                statements = list(dict.fromkeys((s['visible_evidence'] for _, s, _, _ in chain)))
                item.update(candidate_id=cid, source_start_us=start, source_end_us=end, material_interval_id=interval_id, shot_family_id='REDACTED_3857' + digest, visual_statement=action['visible_action'], observation_components=components, action_observation=copy.deepcopy(identity), food_framing=None, limitations=list(dict.fromkeys((v for c, _, _, _ in chain for v in c.get('limitations', [])))))
                item['limitations'].append('REDACTED_3858')
                item['allowed_roles'] = [role for role in item['allowed_roles'] if role in {'aroll', 'proof'}]
                item['proof_tags'] = list(dict.fromkeys((v for c, _, _, _ in chain for v in c.get('proof_tags', []))))
                faces = {c.get('face_visibility', 'unknown') for c, _, _, _ in chain}
                item['face_visibility'] = 'visible' if 'visible' in faces else 'not_visible_in_observation' if faces == {'not_visible_in_observation'} else 'unknown'
                item['evidence_support'] = [{'support_id': 'REDACTED_3691' + cid, 'interval_id': interval_id, 'source_start_us': start, 'source_end_us': end, 'level': 'direct', 'visible_evidence': 'REDACTED_1689'.join(statements), 'observation_components': copy.deepcopy(components), 'evidence_refs': list(dict.fromkeys((ref for _, s, _, _ in chain for ref in s.get('evidence_refs', []))))}]
                result.append(item)
    return result

def partition_generated_window(start: int, end: int, observed: list[dict]) -> list[tuple[int, int, dict | None]]:
    available = sorted((r for r in observed if start <= r['start_us'] < r['end_us'] <= end), key=lambda r: (r['start_us'], -r['end_us']))
    cursor, result = (start, [])
    for row in available:
        left, right = (row['start_us'], row['end_us'])
        if left < cursor:
            continue
        if cursor < left:
            result.append((cursor, left, None))
        result.append((left, right, row))
        cursor = right
    if cursor < end:
        result.append((cursor, end, None))
    return result
