from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path

def _read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def _file_identity(path):
    path = Path(path).resolve(strict=True)
    stat = path.stat()
    return {'path': str(path), 'bytes': stat.st_size, 'mtime_ns': stat.st_mtime_ns, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}

def load(root, reference_id):
    if not reference_id:
        return None
    collections = []
    for index_path in sorted((Path(root) / 'REDACTED_5211').glob('REDACTED_5212')):
        index = _read(index_path)
        for item in index['references']:
            if item['id'] == reference_id:
                collections.append((index_path.parent, index, item))
    if not collections:
        raise ValueError('REDACTED_5213' + reference_id)
    if len(collections) != 1:
        raise ValueError('REDACTED_5214' + reference_id)
    collection, index, row = collections[0]
    folder = (collection / row['directory']).resolve(strict=True)
    timeline_path = folder / 'timeline.json'
    timeline = _read(timeline_path)
    if timeline['reference_id'] != reference_id:
        raise ValueError('REDACTED_5215')
    source = _file_identity(folder / timeline['source_file'])
    audio = _file_identity(folder / timeline['audio_file'])
    transcript = _file_identity(folder / timeline['machine_transcript'])
    contact_sheets = [_file_identity(folder / relative) for relative in timeline.get('contact_sheets', [timeline.get('contact_sheet')]) if relative]
    if not contact_sheets:
        raise ValueError('REDACTED_5216' + reference_id)
    previous_end = 0
    event_ids = set()
    for event in timeline['events']:
        if event['id'] in event_ids or event['start_us'] != previous_end or event['end_us'] <= event['start_us']:
            raise ValueError('REDACTED_5217' + event['id'])
        event_ids.add(event['id'])
        previous_end = event['end_us']
        event['replicable'] = not any((op.startswith('exclude_') for op in event['operations']))
        event['event_clip'] = _file_identity(folder / event['event_clip'])
        event['evidence_frames'] = [_file_identity(folder / relative) for relative in event['evidence_frames']]
    if previous_end != timeline['duration_us']:
        raise ValueError('REDACTED_5218')
    return {'collection_id': index['collection_id'], 'reference_id': reference_id, 'title': row['title'], 'public_locator': row.get('public_locator'), 'timeline_file': _file_identity(timeline_path), 'source': source, 'audio': audio, 'machine_transcript': transcript, 'contact_sheets': contact_sheets, 'duration_us': timeline['duration_us'], 'selection_contract': timeline['selection_contract'], 'events': timeline['events']}

def require_unchanged(reference):
    if not reference:
        return
    for key in ('source', 'audio', 'machine_transcript'):
        expected = reference[key]
        if _file_identity(expected['path']) != expected:
            raise ValueError('REDACTED_5219' + key)
    for expected in reference['contact_sheets']:
        if _file_identity(expected['path']) != expected:
            raise ValueError('REDACTED_5220')
    for event in reference['events']:
        expected_clip = event['event_clip']
        if _file_identity(expected_clip['path']) != expected_clip:
            raise ValueError('REDACTED_5221' + event['id'])
        for expected in event['evidence_frames']:
            if _file_identity(expected['path']) != expected:
                raise ValueError('REDACTED_5222' + event['id'])

def images(reference):
    if not reference:
        return ([], [])
    paths, labels = ([], [])
    for event in reference['events']:
        if not event['replicable']:
            continue
        for frame in event['evidence_frames']:
            paths.append(Path(frame['path']))
            labels.append({'reference_event_id': event['id'], 'source_range_us': [event['start_us'], event['end_us']], 'story_position': event['story_position'], 'operations': event['operations'], 'image': frame['path'], 'evidence': 'actual_cached_reference_frame'})
    return (paths, labels)

def extend_schema(base, reference, obj, array, string):
    if not reference:
        return base
    schema = copy.deepcopy(base)
    fields = schema['properties']['clips']['items']
    replicable = [event for event in reference['events'] if event['replicable']]
    event_ids = [event['id'] for event in replicable]
    operations = sorted({op for event in replicable for op in event['operations']})
    fields['properties']['reference_replication'] = array(obj({'reference_event_id': {'type': 'string', 'enum': event_ids}, 'current_anchor_id': string, 'replicated_operations': {'type': 'array', 'minItems': 1, 'items': {'type': 'string', 'enum': operations}}}))
    fields['required'] = list(fields['properties'])
    return schema

def prompt_payload(reference):
    if not reference:
        return None
    transcript_file = reference['machine_transcript']
    raw = Path(transcript_file['path']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != transcript_file['sha256']:
        raise ValueError('REDACTED_5223')
    transcript = json.loads(raw)
    return {'reference_id': reference['reference_id'], 'title': reference['title'], 'source': reference['source'], 'audio': reference['audio'], 'duration_us': reference['duration_us'], 'transcript': {'segments': transcript['segments'], 'human_verified': transcript.get('human_verified', False)}, 'selection_contract': reference['selection_contract'], 'events': reference['events']}

def validate_replication(edit, reference, anchor_ids, *, topic_title, cached_materials=None):
    if not reference:
        if edit.get('reference_replication'):
            raise ValueError('REDACTED_5224')
        return []
    mappings = edit.get('reference_replication', [])
    if not mappings:
        raise ValueError('REDACTED_5225')
    catalog = {event['id']: event for event in reference['events'] if event['replicable']}
    order = {event['id']: i for i, event in enumerate(reference['events']) if event['replicable']}
    seen, positions = (set(), [])
    for row in mappings:
        event_id = row['reference_event_id']
        if event_id not in catalog:
            raise ValueError('REDACTED_5226' + event_id)
        if event_id in seen or row['current_anchor_id'] not in anchor_ids:
            raise ValueError('REDACTED_5227')
        seen.add(event_id)
        positions.append(order[event_id])
        allowed = set(catalog[event_id]['operations'])
        if not set(row['replicated_operations']).issubset(allowed):
            raise ValueError('REDACTED_5228' + event_id)
        if 'cached_graphic_overlay' in row['replicated_operations']:
            choices = [choice for choice in edit.get('cached_materials', []) if choice['anchor_id'] == row['current_anchor_id']]
            if not any(((cached_materials or {}).get(choice['material_id'], {}).get('kind') == 'sticker' or ((cached_materials or {}).get(choice['material_id'], {}).get('kind') == 'text' and choice.get('text', '').strip()) for choice in choices)):
                raise ValueError('REDACTED_5229' + event_id)
    if positions != sorted(positions):
        raise ValueError('REDACTED_5230')
    present = {'hold_source_shot', 'ordinary_dialogue_caption', 'bilingual_dialogue_caption', 'preserve_reaction_pause', 'question_chain', 'participant_blocking', 'participant_entry', 'participant_action', 'prop_action', 'character_performance', 'rapid_punchline_chain', 'new_complete_question_block', 'audience_bridge', 'audience_reaction_hold', 'audience_applause_hold', 'resolution_caption', 'callback', 'cold_open_tease', 'reaction_cut'}
    if topic_title != 'none':
        present.add('persistent_topic_title')
    if any(('cached_graphic_overlay' in row['replicated_operations'] for row in mappings)):
        present.add('cached_graphic_overlay')
    if edit.get('keywords'):
        present.add('keyword_color_emphasis')
    sticker_kinds = {row['kind'] for row in edit.get('stickers', [])}
    present |= {'question_sticker' for _ in [0] if 'question' in sticker_kinds}
    present |= {'shock_sticker' for _ in [0] if 'shock' in sticker_kinds}
    present |= {'hearts_sticker' for _ in [0] if 'hearts' in sticker_kinds}
    present |= {'reaction_text_barrage' for _ in [0] if 'reaction_text' in sticker_kinds}
    effect_kinds = {row['kind'] for row in edit.get('effects', [])}
    if 'sfx' in effect_kinds:
        present.add('clean_punchline_sfx')
    if 'punch_in' in effect_kinds:
        present.add('punch_in')
    if effect_kinds.intersection({'emphasis', 'aside', 'reaction_text'}):
        present |= {'large_reveal_text', 'large_theme_text', 'large_diagonal_red_punchline', 'question_text_accent'}
    if any((row.get('presentation') == 'character_pip' for row in edit.get('reactions', []))):
        present.add('character_reaction_pip')
    requested = {op for row in mappings for op in row['replicated_operations']}
    missing = requested - present
    if missing:
        raise ValueError('REDACTED_5231' + ', '.join(sorted(missing)))
    return mappings
