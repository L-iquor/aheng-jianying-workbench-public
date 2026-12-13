from __future__ import annotations
import copy
import json
import re
import time
import uuid
from pathlib import Path
from typing import Any, Iterable
from .project_control import ProjectControlError, write_mirrored_project
UUID_LIKE = re.compile('REDACTED_10797')

def _iter_strings(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _iter_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _iter_strings(item)

def _material_index(materials: dict[str, Any]) -> dict[str, tuple[str, dict[str, Any]]]:
    result: dict[str, tuple[str, dict[str, Any]]] = {}
    for bucket, entries in materials.items():
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if isinstance(entry, dict) and isinstance(entry.get('id'), str):
                result[entry['id']] = (bucket, entry)
    return result

def _donor_templates(project: dict[str, Any]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    templates = {item['id']: item for item in project.get('materials', {}).get('text_templates', [])}
    result: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for track in project.get('tracks', []):
        for segment in track.get('segments', []):
            template = templates.get(segment.get('material_id'))
            if template:
                result.append((segment, template))
    result.sort(key=lambda pair: int(pair[0].get('target_timerange', {}).get('start', 0)))
    if not result:
        raise ProjectControlError('REDACTED_10798')
    return result

def _copy_bundle(materials: dict[str, Any], roots: list[dict[str, Any]], *, excluded_buckets: set[str]) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    index = _material_index(materials)
    selected: dict[str, tuple[str, dict[str, Any]]] = {}
    pending = {token for root in roots for token in _iter_strings(root) if UUID_LIKE.match(token)}
    while pending:
        token = pending.pop()
        found = index.get(token)
        if not found or token in selected or found[0] in excluded_buckets:
            continue
        selected[token] = found
        pending.update((item for item in _iter_strings(found[1]) if UUID_LIKE.match(item)))
    additions: dict[str, list[dict[str, Any]]] = {}
    for _material_id, (bucket, entry) in selected.items():
        additions.setdefault(bucket, []).append(copy.deepcopy(entry))
    return ([copy.deepcopy(root) for root in roots], additions)

def _remap_owned_ids(value: Any, replacements: dict[str, str]) -> Any:
    if isinstance(value, str):
        return replacements.get(value, value)
    if isinstance(value, dict):
        return {key: _remap_owned_ids(item, replacements) for key, item in value.items()}
    if isinstance(value, list):
        return [_remap_owned_ids(item, replacements) for item in value]
    return value

def _owned_graph_ids(segment: dict[str, Any], template: dict[str, Any], additions: dict[str, list[dict[str, Any]]]) -> set[str]:
    owned = {str(entry['id']) for entries in additions.values() for entry in entries if isinstance(entry, dict) and isinstance(entry.get('id'), str)}
    if isinstance(template.get('id'), str):
        owned.add(template['id'])
    if isinstance(segment.get('id'), str):
        owned.add(segment['id'])
    for resource in template.get('text_info_resources', []):
        if isinstance(resource, dict) and isinstance(resource.get('id'), str):
            owned.add(resource['id'])
    return owned
EMPHASIS_TEMPLATE_FONT_SIZE = 40.0

def _set_template_text(material: dict[str, Any], replacement: str, *, fit_scale: float=1.0, font_size: float | None=None) -> None:
    try:
        content = json.loads(material.get('content') or 'REDACTED_65')
    except json.JSONDecodeError as exc:
        raise ProjectControlError('REDACTED_10799') from exc
    if not 0.5 <= fit_scale <= 1.0:
        raise ProjectControlError(f'REDACTED_10800{fit_scale}')
    original = str(content.get('text', ''))
    content['text'] = replacement
    styles = content.get('styles') or []
    if styles:
        original_size = styles[0].get('size')
        styles[0]['range'] = [0, len(replacement)]
        original_units = sum((1.0 if ord(character) > 127 else 0.55 for character in original))
        replacement_units = sum((1.0 if ord(character) > 127 else 0.55 for character in replacement))
        requested_size = float(font_size) if font_size is not None else original_size
        if isinstance(requested_size, (int, float)):
            fitted_size = float(requested_size)
            if original_units > 0 and replacement_units > 0 and isinstance(original_size, (int, float)):
                width_capacity = float(original_size) * original_units
                fitted_size = min(fitted_size, width_capacity / replacement_units)
            styles[0]['size'] = fitted_size * fit_scale
        content['styles'] = styles[:1]
    material['content'] = json.dumps(content, ensure_ascii=False, separators=(',', ':'))

def inject_native_templates(draft_dir: str | Path, donor_draft: str | Path, items: list[dict[str, Any]], *, track_name: str='REDACTED_10801') -> dict[str, Any]:
    target_path = Path(draft_dir).resolve()
    donor_path = Path(donor_draft).resolve()
    try:
        target = json.loads((target_path / 'draft_info.json').read_text(encoding='utf-8-sig'))
        donor = json.loads((donor_path / 'draft_info.json').read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ProjectControlError(f'REDACTED_10802{exc}') from exc
    if not items:
        return {'template_count': 0, 'texts': []}
    bundles = _donor_templates(donor)
    segments: list[dict[str, Any]] = []
    rendered: list[str] = []
    for render_index, item in enumerate(items, start=1):
        donor_index = int(item.get('donor_index', render_index - 1))
        if donor_index < 0:
            raise ProjectControlError(f'REDACTED_10803{donor_index}')
        if donor_index >= len(bundles):
            donor_index %= len(bundles)
        start_us = int(item['start_us'])
        duration_us = int(item['duration_us'])
        text = str(item['text']).strip()
        if start_us < 0 or duration_us <= 0 or (not text):
            raise ProjectControlError(f'REDACTED_10804{item}')
        donor_segment, donor_template = bundles[donor_index]
        roots, additions = _copy_bundle(donor['materials'], [donor_segment, donor_template], excluded_buckets={'text_templates'})
        segment, template = roots
        for decoration in template.get('non_text_info_resources', []):
            clip = decoration.setdefault('attach_info', {}).setdefault('clip', {})
            clip['alpha'] = 0.0
            clip['scale'] = {'x': 0.001, 'y': 0.001}
        owned_ids = _owned_graph_ids(segment, template, additions)
        replacements = {owned_id: str(uuid.uuid4()).upper() for owned_id in owned_ids}
        segment = _remap_owned_ids(segment, replacements)
        template = _remap_owned_ids(template, replacements)
        additions = {bucket: [_remap_owned_ids(entry, replacements) for entry in entries] for bucket, entries in additions.items()}
        current_ids = set(_material_index(target['materials']))
        incoming_ids = {entry['id'] for entries in additions.values() for entry in entries if isinstance(entry, dict) and isinstance(entry.get('id'), str)}
        incoming_ids.add(template['id'])
        collisions = current_ids & incoming_ids
        if collisions:
            raise ProjectControlError(f'REDACTED_10805{sorted(collisions)}')
        target['materials'].setdefault('text_templates', []).append(template)
        for bucket, entries in additions.items():
            target['materials'].setdefault(bucket, []).extend(entries)
        text_resources = template.get('text_info_resources') or []
        if not text_resources:
            raise ProjectControlError('REDACTED_10806')
        material_index = _material_index(target['materials'])
        for text_index, text_resource in enumerate(text_resources):
            text_id = text_resource['text_material_id']
            bucket, text_material = material_index[text_id]
            if bucket != 'texts':
                raise ProjectControlError(f'REDACTED_10807{bucket}REDACTED_10808')
            _set_template_text(text_material, text if text_index == 0 else '', fit_scale=float(item.get('fit_scale', 1.0)), font_size=float(item.get('font_size', EMPHASIS_TEMPLATE_FONT_SIZE)) if text_index == 0 else None)
        segment['target_timerange'] = {'start': start_us, 'duration': duration_us}
        if segment.get('source_timerange'):
            segment['source_timerange']['duration'] = duration_us
        segment['render_index'] = 15000 + render_index
        segments.append(segment)
        rendered.append(text)
    ranges = [(int(segment['target_timerange']['start']), int(segment['target_timerange']['duration'])) for segment in segments]
    ranges.sort()
    if any((left + duration > right for (left, duration), (right, _next_duration) in zip(ranges, ranges[1:]))):
        raise ProjectControlError(f'REDACTED_10809{ranges}')
    target_index = _material_index(target['materials'])
    missing_refs = sorted({reference for segment in segments for reference in segment.get('extra_material_refs', []) if isinstance(reference, str) and UUID_LIKE.match(reference) and (reference not in target_index)})
    if missing_refs:
        raise ProjectControlError(f'REDACTED_10810{missing_refs}')
    segments.sort(key=lambda segment: int(segment['target_timerange']['start']))
    matching_tracks = [track for track in target['tracks'] if isinstance(track, dict) and track.get('name') == track_name]
    if matching_tracks:
        target_track = matching_tracks[0]
        target_track['segments'] = segments
        target['tracks'] = [track for track in target['tracks'] if track not in matching_tracks[1:]]
    else:
        target_track = {'attribute': 0, 'flag': 0, 'id': str(uuid.uuid4()).upper(), 'is_default_name': False, 'name': track_name, 'segments': segments, 'type': 'text'}
        target['tracks'].append(target_track)
    for track_index, track in enumerate(target['tracks']):
        for segment in track.get('segments', []):
            segment['track_render_index'] = track_index
    target['update_time'] = int(time.time() * 1000)
    write_mirrored_project(target_path, target)
    return {'template_count': len(segments), 'texts': rendered, 'ranges': ranges}
