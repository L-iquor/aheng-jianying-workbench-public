from __future__ import annotations
import argparse
import copy
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from jsonschema import validate
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.aheng_show_boundaries import boundary_kind, source_span
from scripts import aheng_show_packaging as show_packaging
from scripts import aheng_show_perception as show_perception
from scripts import aheng_show_comedy as show_comedy
from scripts import aheng_show_reference as show_reference

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + 'REDACTED_1')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)

def identity(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()

def file_identity(path):
    path = Path(path).resolve(strict=True)
    stat = path.stat()
    return {'path': str(path), 'bytes': stat.st_size, 'mtime_ns': stat.st_mtime_ns}

def probe(path, *, require_audio=True, stream_durations=False):
    result = subprocess.run(['ffprobe', 'REDACTED_2', 'error', 'REDACTED_3', 'REDACTED_4', 'REDACTED_5', 'json', str(path)], check=True, capture_output=True, encoding='utf-8')
    data = json.loads(result.stdout)
    video = next((s for s in data['streams'] if s['codec_type'] == 'video'))
    if require_audio and (not any((s['codec_type'] == 'audio' for s in data['streams']))):
        raise ValueError('REDACTED_6')
    rotation = int(next((row['rotation'] for row in video.get('side_data_list', []) if 'rotation' in row), 0))
    width, height = (video['width'], video['height'])
    if rotation % 180:
        width, height = (height, width)
    media = {'duration_us': round(float(data['format']['duration']) * 1000000.0), 'width': width, 'height': height}
    if stream_durations:
        for kind in ('video', 'audio'):
            stream = next((s for s in data['streams'] if s['codec_type'] == kind), None)
            if stream:
                media[kind + '_duration_us'] = round(float(stream.get('duration', data['format']['duration'])) * 1000000.0)
    return media

def load_transcript(path, duration_us):
    path = Path(path)
    if path.suffix.lower() == 'REDACTED_7':
        content = path.read_text(encoding='utf-8-sig').replace('\r\n', '\n')
        pattern = 'REDACTED_8'

        def seconds(value):
            h, m, s = value.replace(',', '.').split(':')
            return int(h) * 3600 + int(m) * 60 + float(s)
        source = [{'start': seconds(a), 'end': seconds(b), 'text': text.strip()} for a, b, text in re.findall(pattern, content, re.S)]
    elif path.name == 'draft_content.json':
        from scripts.jianying.project_control import decode_native_document
        draft = decode_native_document(path.read_bytes())
        texts = {item['id']: item for item in draft.get('materials', {}).get('texts', []) if item.get('type') == 'subtitle'}
        source = []
        for track in draft.get('tracks', []):
            for segment in track.get('segments', []):
                material = texts.get(segment.get('material_id'))
                if material is None:
                    continue
                timing = segment['target_timerange']
                start = timing.get('start', 0)
                content = json.loads(material['content'])
                source.append({'start': start / 1000000.0, 'end': (start + timing['duration']) / 1000000.0, 'text': content['text'], 'timing_precision': 'subtitle'})
        source.sort(key=lambda row: (row['start'], row['end']))
    else:
        payload = read(path)
        source = payload if isinstance(payload, list) else payload['segments']
    if not source:
        raise ValueError('REDACTED_9')
    rows = []
    for i, raw in enumerate(source):
        precision = str(raw.get('timing_precision', ''))
        if precision and precision not in {'word', 'word_level', 'sentence', 'segment', 'subtitle'}:
            raise ValueError(f'REDACTED_10{i + 1}REDACTED_11{precision}REDACTED_12')
        a, b = (float(raw['start']), float(raw['end']))
        start_us, end_us = (round(a * 1000000.0), round(b * 1000000.0))
        if not math.isfinite(a + b) or not 0 <= a < b or start_us >= duration_us or (end_us - duration_us > 100000):
            raise ValueError(f'REDACTED_10{i + 1}REDACTED_13')
        end_us = min(end_us, duration_us)
        text = str(raw['text']).strip()
        role = str(raw.get('role', 'unknown'))
        if role not in {'performer', 'partner', 'audience', 'unknown'}:
            raise ValueError('REDACTED_14')
        if not text or (rows and a * 1000000.0 < rows[-1]['start_us']):
            raise ValueError('REDACTED_15')
        rows.append({'id': f'L{i + 1:06d}', 'start_us': start_us, 'end_us': end_us, 'text': text, 'speaker': str(raw.get('speaker') or ''), 'kind': str(raw.get('kind', 'speech')), 'role': role})
        if raw.get('display_text') is not None:
            display = str(raw['display_text']).strip()
            authorization = str(raw.get('display_authorization', '')).strip()
            if not display or not authorization:
                raise ValueError('REDACTED_16')
            rows[-1].update(display_text=display, display_authorization=authorization)
    return rows

def obj(properties):
    return {'type': 'object', 'properties': properties, 'required': list(properties), 'REDACTED_17': False}
STRING = {'type': 'string'}

def array(item):
    return {'type': 'array', 'items': item}
SCOUT_SCHEMA = obj({'candidates': array(obj({'start_id': STRING, 'end_id': STRING, 'payoff_id': STRING, 'premise': STRING, 'payoff': STRING, 'reason': STRING, 'score': {'type': 'integer', 'minimum': 0, 'maximum': 100}}))})
EDIT_SCHEMA = obj({'clips': array(obj({'candidate_id': STRING, 'title': STRING, 'title_alternatives': array(STRING), 'ending': obj({'mode': {'type': 'string', 'enum': ['original', 'editorial', 'none']}, 'anchor_id': STRING, 'text': STRING}), 'translations': array(obj({'anchor_id': STRING, 'text': STRING})), 'effects': array(obj({'anchor_id': STRING, 'kind': {'type': 'string', 'enum': ['punch_in', 'shrink_restore', 'emphasis', 'aside', 'sfx']}, 'text': STRING, 'sound_id': STRING}))}))})
BRIEF = 'REDACTED_18'

def sound_library():
    config = read(ROOT / 'REDACTED_19')
    sounds = {key: row for key, row in config.get('expression_sounds', {}).items() if Path(row['path']).is_file()}
    from scripts.build_aheng_editing_training import material_catalog_path
    path = material_catalog_path()
    catalog = read(path) if path.is_file() else {}
    contexts = {}
    for context, group in catalog.get('expression_material_index', {}).items():
        for row in group.get('materials_by_kind', {}).get('sound_effect', []):
            contexts.setdefault(row['material_id'], []).append(context)

    def source_range(row):
        return (str(Path(row['path']).resolve()).casefold(), row.get('source_start_us', 0))
    used = {source_range(row) for row in sounds.values()}
    for row in catalog.get('sound_effects', {}).values():
        if row.get('media_role') == 'reaction_original_audio' or not Path(row['path']).is_file() or source_range(row) in used:
            continue
        sounds[row['material_id']] = {**row, 'expression_contexts': contexts.get(row['material_id'], row.get('expression_contexts', []))}
        used.add(source_range(row))
    shared = {row['material_id']: row for row in catalog.get('sound_effects', {}).values()}
    for key, row in sounds.items():
        material_id = row.get('material_id') or 'REDACTED_20' + key
        row['expression_contexts'] = list(dict.fromkeys([*row.get('expression_contexts', []), *contexts.get(material_id, [])]))
        cached = shared.get(material_id, {})
        if not cached:
            cached = next((item for item in shared.values() if source_range(item) == source_range(row) and item['duration_us'] == row['duration_us']), {})
        memberships = cached.get('collections')
        if memberships:
            row['collections'] = memberships
        observation = cached.get('waveform_observation')
        if observation and source_range(cached) == source_range(row) and (cached['duration_us'] == row['duration_us']):
            row['waveform_observation'] = observation
    return sounds

def sound_selection_context(sounds):
    return {key: {'name': row['name'], 'usage': row.get('selection_guidance') or row.get('apply_only_when', ''), 'duration_us': row['duration_us'], 'contexts': row.get('expression_contexts', []), 'collections': row.get('collections', []), 'audio_observations': {'rms_dbfs': row.get('waveform_observation', {}).get('rms_dbfs'), 'peak': row.get('waveform_observation', {}).get('peak'), 'windows': [{field: window[field] for field in ('source_start_us', 'source_end_us', 'candidates')} for window in row.get('waveform_observation', {}).get('windows', [])], 'basis': 'machine_audio_candidates', 'actual_listening': row.get('actual_listening', False)}} for key, row in sounds.items()}

def prepare(package_root, media, transcript, *, count=3, max_seconds=180, instruction='', cta='', topic_title='persistent', resources=None, speaker_map=None, brand_id=None, reference_video=None, reference_id=None, source_captions='none', repackage_embedded=False, compare_reaction_timing=False):
    if not 1 <= count <= 20 or not 15 <= max_seconds <= 600:
        raise ValueError('REDACTED_21')
    media = Path(media).resolve(strict=True)
    metadata = probe(media)
    rows = load_transcript(transcript, metadata['duration_us'])
    show_packaging.apply_speaker_map(rows, speaker_map)
    if topic_title not in {'none', 'opening', 'persistent'}:
        raise ValueError('REDACTED_22')
    if source_captions not in {'none', 'embedded'}:
        raise ValueError('REDACTED_23')
    data = {'mode': 'show_highlights', 'source': file_identity(media), 'media': metadata, 'packaging_version': 13, 'reference_color_decision': True, 'resources': show_packaging.load_resources(resources, rows), 'comedy_library': show_comedy.library_snapshot(ROOT), 'subtitle_style': show_packaging.subtitle_profile(), 'transcript': rows, 'transcript_file': file_identity(transcript), 'request': {'count': count, 'max_seconds': max_seconds, 'instruction': instruction, 'cta': cta, 'topic_title': topic_title, 'subtitle_mode': 'original_only'}, 'policy': {'original_speed': 1.0, 'remove_silence': False, 'preserve_reactions': True, 'invent_speech': False, 'formal_restaurant_export': False}}
    if source_captions == 'embedded':
        data['request']['source_captions'] = source_captions
        if repackage_embedded:
            data['request']['repackage_embedded'] = True
    if reference_video is not None:
        reference_video = Path(reference_video).resolve(strict=True)
        data['reference_video'] = {'source': file_identity(reference_video), 'media': probe(reference_video, require_audio=False)}
        data['reference_subtitle_style'] = True
    reference = show_reference.load(ROOT, reference_id)
    if reference:
        data['reference_edit'] = reference
    elif reference_video is None and (source_captions != 'embedded' or repackage_embedded) and (ROOT / 'REDACTED_24').is_file():
        voices = {r.get('speaker') for r in rows if r.get('speaker')}
        if len(voices) > 1 or any((r.get('role') == 'audience' for r in rows)) or any((t in instruction for t in ('REDACTED_25', 'REDACTED_26', 'REDACTED_27', 'REDACTED_28', 'REDACTED_29'))):
            demo = show_reference.load(ROOT, 'REDACTED_30')
            if show_reference.reaction_examples(demo) and Path(demo['source']['path']) != media:
                data['reaction_demonstration'] = demo
    if show_reference.reaction_examples(reference or data.get('reaction_demonstration')):
        data['reaction_version'] = 3
        if compare_reaction_timing:
            companion = ROOT / 'REDACTED_31'
            if not reference and companion.is_file() and ('REDACTED_32' in instruction):
                data['reaction_companion'] = dict(path=str(companion), sha256=hashlib.sha256(companion.read_bytes()).hexdigest())
            weights = Path(__file__).resolve().parents[1] / 'REDACTED_33'
            data['timing_comparison'] = dict(weights=file_identity(weights), sha256=hashlib.sha256(weights.read_bytes()).hexdigest())
            if data.get('reaction_companion'):
                data['timing_comparison']['follow_gesture'] = True
                data['timing_comparison']['reply_pairs'] = True
                data['timing_comparison']['compare_sound_gap'] = True
                data['timing_comparison']['scouted_turns'] = True
                data['timing_comparison']['clock_columns'] = True
    if data.get('reaction_version'):
        data['heard_reference_sounds'] = show_reference.heard_sound_identity(ROOT, data.get('reference_edit') or data.get('reaction_demonstration'))
    if (data.get('reaction_version') or any((word in instruction for word in ('REDACTED_34', 'REDACTED_26', 'REDACTED_35')))) and (not any((word in instruction for word in ('REDACTED_36', 'REDACTED_37', 'REDACTED_38', 'REDACTED_39')))):
        bank = show_comedy.room_library(ROOT, media, metadata['duration_us'])
        if bank:
            data['room_library'] = bank
            data['room_mix_version'] = 2
    branding = show_packaging.resolve_branding(ROOT, package_root, brand_id)
    if branding:
        data['branding'] = branding
    run = Path(package_root).resolve() / 'REDACTED_40' / identity(data)[:20]
    save(run / 'input.json', data)
    return run

def context_rows(rows):
    return [{'id': r['id'], 'text': r['text'], 'speaker': r['speaker'], 'kind': r['kind'], 'role': r.get('role', 'unknown'), **({'display_text': r['display_text']} if 'display_text' in r else {}), 'entry': boundary_kind(rows[i - 1] if i else None, r), 'exit': boundary_kind(r, rows[i + 1] if i + 1 < len(rows) else None)} for i, r in enumerate(rows)]

def validate_candidates(data, candidates):
    positions = {r['id']: i for i, r in enumerate(data['transcript'])}
    unique = {}
    for candidate in candidates:
        a, b, p = (positions[candidate[k]] for k in ('start_id', 'end_id', 'payoff_id'))
        if not a <= p <= b:
            raise ValueError('REDACTED_41')
        duration = data['transcript'][b]['end_us'] - data['transcript'][a]['start_us']
        if duration > data['request']['max_seconds'] * 1000000.0:
            continue
        span = source_span(data['transcript'], a, b, data['media']['duration_us'])
        if span['end_us'] - span['start_us'] > data['request']['max_seconds'] * 1000000.0:
            continue
        key = (a, b)
        if key not in unique or candidate['score'] > unique[key]['score']:
            unique[key] = dict(candidate, source_span=span)
    return [dict(c, id=f'H{i + 1:04d}') for i, c in enumerate(sorted(unique.values(), key=lambda c: -c['score']))]

def candidate_images(run, data, candidates, camera=None):
    from PIL import Image, ImageDraw
    root = Path(run) / 'visual'
    root.mkdir(exist_ok=True)
    by_id = {row['id']: row for row in data['transcript']}
    images, labels = ([], [])
    source = camera['source'] if camera else data['source']
    offset = camera['offset_us'] if camera else 0
    duration = camera['media']['duration_us'] if camera else data['media']['duration_us']
    camera_id = camera['id'] if camera else 'main'
    for candidate in candidates:
        sample_identity = {'source': source, 'span': candidate['source_span'], 'payoff': candidate['payoff_id']}
        if camera:
            sample_identity['offset_us'] = offset
        key = identity(sample_identity)[:20]
        contact = root / (key + 'REDACTED_42')
        span = candidate['source_span']
        times = [span['start_us'], (span['start_us'] + span['end_us']) // 2, by_id[candidate['payoff_id']]['start_us'], max(span['start_us'], span['end_us'] - 250000)]
        if not contact.is_file():
            sheet = Image.new('RGB', (768, 1408), 'REDACTED_43')
            draw = ImageDraw.Draw(sheet)
            for i, at in enumerate(times):
                x, y = (i % 2 * 384, i // 2 * 704)
                if not 0 <= at - offset < duration:
                    draw.text((x + 8, y + 8), f'{camera_id}REDACTED_44', fill='white')
                    continue
                path = root / f'{key}-{i}REDACTED_42'
                if not path.is_file():
                    subprocess.run(['ffmpeg', 'REDACTED_2', 'error', 'REDACTED_45', str((at - offset) / 1000000.0), 'REDACTED_46', source['path'], 'REDACTED_47', '1', 'REDACTED_48', 'REDACTED_49', 'REDACTED_50', str(path)], check=True, capture_output=True)
                with Image.open(path) as frame:
                    sheet.paste(frame, (x + (384 - frame.width) // 2, y + 32))
                draw.text((x + 8, y + 8), f"{candidate['id']}REDACTED_51{at / 1000000.0:.3f}s", fill='white')
            sheet.save(contact, quality=90)
        images.append(contact)
        labels.append({'candidate_id': candidate['id'], 'camera_id': camera_id, 'image': str(contact), 'requested_main_us': times, 'available_main_us': [offset, offset + duration], 'limitation': 'REDACTED_52'})
    return (images, labels)

def editorial_reference_images(data=None, run=None):
    selected = (data or {}).get('reference_video')
    if selected:
        from PIL import Image, ImageDraw, ImageOps
        source = Path(selected['source']['path'])
        if file_identity(source) != selected['source']:
            raise ValueError('REDACTED_53')
        if run is None:
            raise ValueError('REDACTED_54')
        directory = Path(run) / 'REDACTED_55' / (identity(selected)[:20] + 'REDACTED_56')
        directory.mkdir(parents=True, exist_ok=True)
        manifest = directory / 'frames.json'
        if manifest.is_file():
            frames = read(manifest)
        else:
            interval = max(2.0, selected['media']['duration_us'] / 1000000.0 / 120)
            command = ['ffmpeg', 'REDACTED_57', 'REDACTED_46', str(source), 'REDACTED_58', 'REDACTED_48', f'REDACTED_59{interval}REDACTED_60', 'REDACTED_61', 'vfr', 'REDACTED_62', '3', 'REDACTED_50', str(directory / 'REDACTED_63')]
            output = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace')
            if output.returncode:
                raise RuntimeError('REDACTED_64' + output.stderr[-1500:])
            times = re.findall('REDACTED_65', output.stderr)
            paths = sorted(directory.glob('REDACTED_66'))
            if not times or len(times) != len(paths):
                raise RuntimeError('REDACTED_67')
            frames = [{'path': str(path), 'pts_us': round(float(t) * 1000000)} for path, t in zip(paths, times, strict=True)]
            save(manifest, frames)
        sheets = []
        pages = []
        for offset in range(0, len(frames), 12):
            group = frames[offset:offset + 12]
            sheet = directory / f'REDACTED_68{offset // 12 + 1:03}REDACTED_42'
            if not sheet.is_file():
                tile_height = 420 if selected['media']['height'] >= selected['media']['width'] else 180
                stride = tile_height + 30
                page = Image.new('RGB', (960, 4 * stride), 'black')
                draw = ImageDraw.Draw(page)
                for index, frame in enumerate(group):
                    x, y = (index % 3 * 320, index // 3 * stride)
                    with Image.open(frame['path']) as picture:
                        picture = ImageOps.contain(picture.convert('RGB'), (316, tile_height))
                        page.paste(picture, (x + (320 - picture.width) // 2, y + 25))
                    draw.text((x + 3, y + 3), f"{frame['pts_us'] / 1000000.0:.3f}s", fill='white')
                page.save(sheet, quality=90)
            sheets.append(sheet)
            pages.append({'sheet': file_identity(sheet), 'source_pts_us': [frame['pts_us'] for frame in group]})
        return (sheets, {'source': selected['source'], 'scope': 'REDACTED_69', 'sheets': pages})
    return ([], {})

def editorial_schema(data, *, include_framing=False, cached_material_ids=None):
    schema = show_packaging.extend_schema(EDIT_SCHEMA, obj, array, STRING, cached_materials=data.get('resources', {}).get('native_materials')) if data.get('packaging_version', 1) >= 2 else copy.deepcopy(EDIT_SCHEMA)
    if cached_material_ids is not None:
        catalog = data.get('resources', {}).get('native_materials', {})
        if set(cached_material_ids) - set(catalog):
            raise ValueError('REDACTED_70')
        materials = schema['properties']['clips']['items']['properties'].get('cached_materials')
        if materials is not None:
            if cached_material_ids:
                materials['items']['properties']['material_id']['enum'] = list(cached_material_ids)
            else:
                materials['items']['properties']['material_id'].pop('enum', None)
                materials['maxItems'] = 0
    if data['request'].get('subtitle_mode') == 'original_only':
        schema['properties']['clips']['items']['properties']['translations']['maxItems'] = 0
    if data.get('packaging_version', 1) >= 3:
        schema = show_perception.extend_schema(schema)
    if data.get('packaging_version', 1) >= 4:
        schema = show_comedy.extend_schema(schema, obj, array, STRING)
    if data.get('reference_subtitle_style'):
        color = {'type': 'array', 'items': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'minItems': 3, 'maxItems': 3}
        schema['properties']['subtitle_style'] = obj({'size': {'type': 'number', 'minimum': 5, 'maximum': 20}, 'emphasis_size': {'type': 'number', 'minimum': 5, 'maximum': 24}, 'border_width': {'type': 'number', 'minimum': 0, 'maximum': 20}, 'y': {'type': 'number', 'minimum': -0.8, 'maximum': 0.4}, 'audience_x': {'type': 'number', 'minimum': -0.5, 'maximum': 0.5}, 'performer_color': copy.deepcopy(color), 'audience_color': copy.deepcopy(color), 'emphasis_color': copy.deepcopy(color), 'shadow_color': copy.deepcopy(color), 'shadow_distance': {'type': 'number', 'minimum': 0, 'maximum': 10}})
        schema['required'].append('subtitle_style')
    if data.get('reference_color_decision'):
        controls = ('brightness', 'contrast', 'saturation', 'highlights', 'shadows', 'temperature', 'tint', 'sharpen', 'vignette', 'grain')
        grade = obj({'camera_id': STRING, 'adjustments': obj({name: {'type': 'number', 'minimum': -100, 'maximum': 100} for name in controls})})
        clip_schema = schema['properties']['clips']['items']
        clip_schema['properties']['color_grades'] = array(grade)
        clip_schema['required'].append('color_grades')
    if include_framing:
        clip_schema = schema['properties']['clips']['items']
        clip_schema['properties']['compositions'] = array(obj({'camera_id': STRING, 'scale': {'type': 'number', 'minimum': 1, 'maximum': 3}, 'transform_x': {'type': 'number', 'minimum': -1, 'maximum': 1}, 'transform_y': {'type': 'number', 'minimum': -1, 'maximum': 1}}))
        clip_schema['required'].append('compositions')
    if data.get('packaging_version', 1) >= 8 and cached_material_ids:
        choice = schema['properties']['clips']['items']['properties']['cached_materials']['items']
        choice['properties']['source_start_us'] = {'type': 'integer', 'minimum': 0}
        choice['required'].append('source_start_us')
    schema = show_reference.extend_schema(schema, data.get('reference_edit'), obj, array, STRING)
    if data['request'].get('source_captions') == 'embedded':
        clip_properties = schema['properties']['clips']['items']['properties']
        kinds = clip_properties['effects']['items']['properties']['kind']['enum']
        kinds.remove('emphasis')
        clip_properties['translations']['maxItems'] = 0
        if 'keywords' in clip_properties:
            clip_properties['keywords']['maxItems'] = 0
    return schema

def editorial_brief(data):
    brief = BRIEF
    if data['request'].get('subtitle_mode') == 'original_only':
        brief = brief.replace('REDACTED_71', 'REDACTED_72')
    if data['request'].get('source_captions') == 'embedded':
        brief += 'REDACTED_73'
    return brief

def _editorial_reaction_identity(run, editorial):
    snapshot = read(run / 'REDACTED_74')
    binding = snapshot.get('editorial_binding', {})
    if binding.get('editorial_identity') == identity(editorial):
        return binding.get('reaction_resources_identity')
    identities = set()
    for path in run.glob('REDACTED_75'):
        record = read(path)
        try:
            result = json.loads(record.get('response_text', ''))
        except (TypeError, ValueError):
            continue
        if result == editorial and record.get('work_identity', {}).get('reaction_resources'):
            identities.add(record['work_identity']['reaction_resources'])
    if len(identities) != 1:
        raise ValueError('REDACTED_76')
    return identities.pop()

def _merge_reaction_refresh(previous, revised):
    previous_by_id = {clip['candidate_id']: clip for clip in previous['clips']}
    revised_by_id = {clip['candidate_id']: clip for clip in revised['clips']}
    if len(revised_by_id) != len(revised['clips']) or set(revised_by_id) != set(previous_by_id):
        raise ValueError('REDACTED_77')
    result = copy.deepcopy(previous)
    for clip in result['clips']:
        clip['reactions'] = copy.deepcopy(revised_by_id[clip['candidate_id']]['reactions'])
    return result

def _reaction_prompt_events(events):

    def name(asset):
        if isinstance(asset, dict) and asset.get('path'):
            return Path(asset['path']).name
        return asset
    for event in events:
        row = dict(event)
        if 'event_clip' in row:
            row['event_clip'] = name(row['event_clip'])
        if isinstance(row.get('evidence_frames'), list):
            row['evidence_frames'] = [name(frame) for frame in row['evidence_frames']]
        yield row

def _reply_correspondence(window, candidates, rows, samples):
    layers = window.get('layers', [])
    pivot = window.get('speech_correction', {}).get('near_us')
    if not pivot or len(layers) < 3 or (not layers[0][1] <= pivot < layers[-1][0]):
        return []
    indices = {row['id']: i for i, row in enumerate(rows)}
    sheets = {v['candidate_id']: v['samples'] for v in samples if 'samples' in v}
    pairs = []
    for c in candidates:
        i = indices[c['payoff_id']]
        if i <= indices[c['start_id']]:
            continue
        reply = rows[i]
        right = c['source_span']['end_us']
        if i + 1 < len(rows):
            right = min(right, rows[i + 1]['start_us'])
        gaps = [(rows[i - 1]['end_us'], reply['start_us']), (reply['end_us'], right)]
        if min((b - a for a, b in gaps)) < 600000:
            continue
        views = sheets.get(c['id'], [])
        turns = []
        for layer, (a, b) in zip((layers[0], layers[-1]), gaps):
            frames = [n for n, t in enumerate(window['sampled_pts_us'], 1) if layer[0] <= t < layer[1]]
            local = [v['event_id'] for v in views if a < v['main_us'] < b]
            if frames and len(local) >= 2:
                turns.append(dict(reference_cells=frames, original=layer[2], current_frames=local))
        if len(turns) == 2:
            pairs.append(dict(image=window['image_number'], reply=reply['id'], turns=turns))
    return pairs

def _editorial_evidence(payload, timing):
    if not timing.get('clock_columns'):
        return payload
    result = dict(payload)
    for section, fields in (('av_observations', ('audio_ranges', 'gap_mix_clock')), ('reference_work_pictures', ('mix_matches',)), ('complete_reference_timeline', ('mix_matches',))):
        context = payload.get(section)
        if not isinstance(context, dict):
            continue
        for field in fields:
            rows = context.get(field)
            if not isinstance(rows, list) or len(rows) < 8 or (not isinstance(rows[0], dict)):
                continue
            names = list(rows[0])
            if not names or any((not isinstance(r, dict) or list(r) != names for r in rows)):
                continue
            table = {'columns': names, 'rows': [list(r.values()) for r in rows]}
            result[section] = {**result[section], field: table}
    return result

def analyze(run, *, model=None, runner=None, repair_editorial='', review_images=()):
    from scripts.aheng_copy_authoring import CodexRunner
    run = Path(run)
    data = read(run / 'input.json')
    require_source(data)
    if review_images and (not repair_editorial):
        raise ValueError('REDACTED_78')
    runner = runner or CodexRunner(model=model, timeout_seconds=1200)
    rows, candidates = (data['transcript'], [])
    reaction_refresh = False
    resumed_resources = None
    if data.get('packaging_version', 1) >= 5 and (not repair_editorial) and (run / 'editorial.json').is_file():
        prior_editorial = read(run / 'editorial.json')
        if not prior_editorial.get('clips'):
            return compile_run(run)
        prior_identity = _editorial_reaction_identity(run, prior_editorial)
        candidates = read(run / 'candidates.json')
        candidates = candidates[:max(data['request']['count'], min(12, data['request']['count'] * 3))]
        try:
            resumed_resources = show_comedy.select_resources(run, data, candidates)
        except show_comedy.AssetsPending as pending:
            return pending.result
        if identity(resumed_resources) == prior_identity:
            return compile_run(run, reaction_resources=resumed_resources)
        reaction_refresh = True
        repair_editorial = 'REDACTED_79'
    if repair_editorial or (data.get('packaging_version', 1) >= 5 and (run / 'candidates.json').is_file()):
        candidates = read(run / 'candidates.json')
        previous_editorial = read(run / 'editorial.json') if repair_editorial else None
    else:
        window_us = max(480, data['request']['max_seconds'] * 2) * 1000000
        overlap = data['request']['max_seconds'] * 1000000
        for offset in range(0, data['media']['duration_us'], window_us):
            chunk = [r for r in rows if r['end_us'] > max(0, offset - overlap) and r['start_us'] < offset + window_us + overlap]
            if not chunk:
                continue
            prompt = editorial_brief(data) + 'REDACTED_80' + json.dumps({'request': data['request'], 'transcript': context_rows(chunk)}, ensure_ascii=False)
            scout_schema = copy.deepcopy(SCOUT_SCHEMA)
            if data.get('packaging_version', 1) >= 4:
                candidate_schema = scout_schema['properties']['candidates']['items']
                candidate_schema['properties']['reaction_needs'] = array(STRING)
                candidate_schema['required'].append('reaction_needs')
                if data.get('packaging_version', 1) >= 7:
                    contexts = show_packaging.expression_context_catalog()
                    candidate_schema['properties']['expression_contexts'] = array({'type': 'string', 'enum': list(contexts)})
                    candidate_schema['required'].append('expression_contexts')
                    prompt += 'REDACTED_81' + json.dumps({'expression_contexts': contexts}, ensure_ascii=False)
                if data.get('packaging_version', 1) >= 9:
                    candidate_schema['properties']['on_camera_beats'] = array(STRING)
                    candidate_schema['required'].append('on_camera_beats')
                    prompt += 'REDACTED_82'
                elif data.get('packaging_version', 1) >= 7:
                    prompt += 'REDACTED_83'
                else:
                    prompt += 'REDACTED_84'
            response = runner(prompt, scout_schema, response_record_path=run / f'REDACTED_85{offset}REDACTED_86', work_identity={'phase': 'show_highlight_scout', 'input': identity(data), 'window': offset})
            validate(response, scout_schema)
            allowed = {r['id'] for r in chunk}
            for candidate in response['candidates']:
                if any((candidate[k] not in allowed for k in ('start_id', 'end_id', 'payoff_id'))):
                    raise ValueError('REDACTED_87')
            candidates.extend(response['candidates'])
        candidates = validate_candidates(data, candidates)
        save(run / 'candidates.json', candidates)
    if not candidates:
        save(run / 'editorial.json', {'clips': []})
        return {'status': 'no_usable_highlight', 'run': str(run)}
    candidates = candidates[:max(data['request']['count'], min(12, data['request']['count'] * 3))]
    used = set()
    by_id = {r['id']: i for i, r in enumerate(rows)}
    for c in candidates:
        used.update(range(by_id[c['start_id']], by_id[c['end_id']] + 1))
    try:
        resources = resumed_resources if resumed_resources is not None else show_comedy.select_resources(run, data, candidates)
    except show_comedy.AssetsPending as pending:
        return pending.result
    observation = None
    if data.get('packaging_version', 1) >= 3:
        observation = show_perception.observe(run, data, candidates, root=ROOT)
        if 'timing_comparison' in observation:
            observation = {k: v for k, v in observation.items() if k != 'timing_comparison'}
        rows = show_perception.apply_roles(rows, observation)
        from scripts.aheng_edit_intent import source_audio_observations
        audio_ranges = [rows[index] for index in sorted(used)]
        if data.get('packaging_version', 1) >= 10:
            audio_ranges = show_perception.reaction_audio_ranges(rows, candidates)
            observation = {**observation, 'audio_ranges': audio_ranges}
        source_audio = source_audio_observations(data['source']['path'], audio_ranges)
        if source_audio and source_audio['events']:
            observation = {**observation, 'source_audio_observations': source_audio}
    sounds = sound_library()
    if 'heard_reference_sounds' in data:
        sounds = show_reference.bind_heard_sounds(ROOT, data, sounds)
    if data.get('room_library'):
        gaps = show_perception.reaction_mix_clock(source_audio, audio_ranges)
        room_sounds, room = show_comedy.room_choices(ROOT, data['room_library'], rows, gaps)
        available = {k for slot in room['after_line'].values() for k in slot['ids']}
        sounds.update({k: v for k, v in room_sounds.items() if k in available})
        saved = read(run / 'perception.json')
        saved['audience_clock'] = room
        save(run / 'perception.json', saved)
    images, visual_labels = candidate_images(run, data, candidates)
    material_needs = [need for candidate in candidates for need in candidate.get('reaction_needs', [])]
    insert_needs = list(material_needs) if data.get('packaging_version', 1) >= 9 else None
    material_needs.extend((beat for c in candidates for beat in c.get('on_camera_beats', [])))
    material_needs.extend((context for candidate in candidates for context in candidate.get('expression_contexts', [])))
    if data.get('packaging_version', 1) >= 11:
        material_needs = [' '.join([*c.get('on_camera_beats', []), *c.get('reaction_needs', []), *c.get('expression_contexts', [])]) for c in candidates]
    retained_ids = [item['material_id'] for clip in (previous_editorial or {}).get('clips', []) for item in clip.get('cached_materials', [])] if repair_editorial else []
    cached_materials = show_packaging.cached_material_context(data, images, needs=material_needs, retained_ids=retained_ids, reaction_needs=insert_needs)
    reaction_images, reaction_labels = show_packaging.reaction_images(run, dict(data, resources=resources))
    images.extend(reaction_images)
    visual_labels.extend(reaction_labels)
    if observation and observation.get('backend') == 'codex_evidence':
        images.extend((Path(path) for path in observation.get('images', [])))
        visual_labels.extend(observation.get('visual_samples', []))
    for camera in data.get('resources', {}).get('cameras', []):
        camera_images, camera_labels = candidate_images(run, data, candidates, camera)
        images.extend(camera_images)
        visual_labels.extend(camera_labels)
    if data.get('reference_edit'):
        reference_images, reference_labels = show_reference.images(data['reference_edit'])
        first_image = len(images) + 1
        images.extend(reference_images)
        for number, label in enumerate(reference_labels, first_image):
            label['image_number'] = number
        reference_evidence = show_reference.prompt_payload(data['reference_edit'])
        reference_evidence['evidence_frames'] = reference_labels
    elif data.get('reference_video'):
        reference_images, reference_evidence = editorial_reference_images(data, run)
        reference_evidence['image_numbers'] = list(range(len(images) + 1, len(images) + len(reference_images) + 1))
        images.extend(reference_images)
        from scripts.aheng_edit_intent import analyze_reference
        reference_analysis = analyze_reference(Path(reference_evidence['source']['path']))
        temporal_sheets = copy.deepcopy(reference_analysis.get('reference_frame_sheets', {}))
        for sheet in temporal_sheets.get('sheets', []):
            path = Path(sheet['path'])
            if not path.is_file():
                raise FileNotFoundError(f'REDACTED_88{path}')
            images.append(path)
            sheet['image_number'] = len(images)
        reference_evidence['temporal_reference_frame_sheets'] = temporal_sheets
        measured_edit = copy.deepcopy(reference_analysis['edit'])
        if isinstance(measured_edit.get('music'), dict):
            measured_edit['music'].pop('energy', None)
        reference_evidence['measured_edit'] = measured_edit
        shot_understanding = copy.deepcopy(reference_analysis.get('source_shot_understanding'))
        if shot_understanding:
            for scene in shot_understanding.get('scenes', []):
                scene.pop('shots_data', None)
        reference_evidence['source_shot_understanding'] = shot_understanding
        reference_evidence['source_audio_observations'] = reference_analysis.get('source_audio_observations')
    else:
        reference_evidence = {}
    if data.get('reaction_version'):
        demo = data.get('reference_edit') or data['reaction_demonstration']
        if not reference_evidence:
            reference_evidence = copy.deepcopy(show_reference.prompt_payload(demo))
        companion = show_reference.companion_cut(run, data, candidates) if data.get('reaction_companion') else None
        if companion:
            strips, windows = show_reference.reaction_context(run, demo, show_reference.reaction_examples(demo)[:1])
            windows[0]['reference_id'] = demo['reference_id']
            strips.append(companion[0])
            windows.append(companion[1])
        else:
            strips, windows = show_reference.reaction_context(run, demo)
        if data.get('reaction_version', 0) >= 2 and data.get('reaction_demonstration'):
            reference_evidence['events'] = list(_reaction_prompt_events(reference_evidence['events']))
            for event in reference_evidence['events']:
                if any((w['source_sha256'] == demo['source']['sha256'] and w['start_us'] < event['end_us'] and (event['start_us'] < w['end_us']) for w in windows)):
                    continue
                event['visible_text_observations'] = [{k: v for k, v in row.items() if k not in ('boxes', 'scores')} for row in event.get('visible_text_observations', [])]
        for item, path in zip(windows, strips):
            images.append(path)
            item['image_number'] = len(images)
        reference_evidence['reaction_windows'] = windows
        if data.get('packaging_version', 1) >= 10:
            matches = show_reference.compare_reaction_mix(demo, source_audio, audio_ranges)
            if companion:
                matches = [m for m in matches if m['reference_us'] < windows[0]['end_us']]
            if matches:
                reference_evidence['mix_matches'] = matches
                observation = {**observation, 'source_audio_observations': {k: source_audio[k] for k in ('source_identity', 'model', 'window_seconds', 'full_observations_path')}}
        if data.get('reaction_version', 0) >= 2:
            observation['gap_mix_clock'] = gaps if data.get('room_library') else show_perception.reaction_mix_clock(source_audio, audio_ranges)
        reference_evidence['current_gaps_us'] = [[rows[i]['id'], rows[i + 1]['id'], rows[i + 1]['start_us'] - rows[i]['end_us']] for i in sorted(used) if i + 1 in used]
    if data.get('reaction_version', 0) >= 2 and observation and (observation.get('backend') == 'codex_evidence'):
        observation = {**observation, 'candidates': [{**{k: v for k, v in c.items() if k != 'events'}, 'event_ids': [e['id'] for e in c['events']]} for c in observation['candidates']]}
    prompt = editorial_brief(data) + 'REDACTED_89' + (show_perception.EDITORIAL_METHOD + 'REDACTED_90' if observation else '') + json.dumps(_editorial_evidence({'request': data['request'], 'candidates': candidates, 'resources': {key: value for key, value in resources.items() if key != 'native_materials'}, 'native_effect_catalog': show_packaging.native_effect_catalog(), 'cached_materials': cached_materials, 'visual_samples': visual_labels, 'reference_work_pictures': None if data.get('reference_edit') else reference_evidence, 'complete_reference_timeline': reference_evidence if data.get('reference_edit') else None, 'av_observations': observation, 'transcript': context_rows([rows[i] for i in sorted(used)]), 'sounds': sound_selection_context(sounds)}, data.get('timing_comparison') or {}), ensure_ascii=False, separators=(',', ':'))
    if (data.get('timing_comparison') or {}).get('clock_columns'):
        prompt += 'REDACTED_91'
    if data.get('packaging_version', 1) >= 10:
        prompt += 'REDACTED_92'
    if data.get('packaging_version', 1) >= 9:
        prompt += 'REDACTED_93'
    preserve_embedded = data.get('packaging_version', 1) >= 13 and data['request'].get('source_captions') == 'embedded' and (not data['request'].get('repackage_embedded')) and (not data.get('reference_edit')) and (not data.get('reference_video'))
    if preserve_embedded:
        prompt += 'REDACTED_94'
    elif data.get('packaging_version', 1) >= 12:
        prompt += 'REDACTED_95' + ('REDACTED_96' if data.get('packaging_version', 1) >= 13 else 'REDACTED_97') + 'REDACTED_98'
    if data.get('reaction_version', 0) >= 2:
        prompt += 'REDACTED_99'
        prompt += 'REDACTED_100'
    if data.get('reaction_version') and companion:
        prompt += 'REDACTED_101'
    elif data.get('reaction_version', 0) >= 3:
        prompt += 'REDACTED_102'
    if data.get('reaction_version'):
        prompt += 'REDACTED_103'
    if data.get('reference_edit'):
        prompt += 'REDACTED_104'
    if data.get('reference_video'):
        prompt = prompt.replace('REDACTED_105', 'REDACTED_106')
    if data.get('reference_subtitle_style'):
        prompt = prompt.replace('REDACTED_107', 'REDACTED_108')
        prompt = prompt.replace('REDACTED_109', 'REDACTED_110')
        prompt += 'REDACTED_111'
    if data.get('reference_color_decision'):
        prompt += 'REDACTED_112'
    if data.get('packaging_version', 1) >= 4:
        prompt = prompt.replace('REDACTED_113', 'REDACTED_114')
        prompt = prompt.replace('REDACTED_115', 'REDACTED_116')
        prompt += 'REDACTED_117'
        prompt += json.dumps({'comedy_policy': data['comedy_library']['policy']}, ensure_ascii=False)
    if data.get('packaging_version', 1) >= 7:
        prompt += 'REDACTED_118'
    elif data.get('packaging_version', 1) >= 5:
        prompt += 'REDACTED_119'
    if data.get('packaging_version', 1) >= 6:
        prompt = prompt.replace('REDACTED_120', 'REDACTED_121')
        prompt += 'REDACTED_122'
    prompt += 'REDACTED_123'
    if show_reference.thought_font(data):
        prompt = prompt.replace('REDACTED_124', 'REDACTED_125')
        prompt += 'REDACTED_126'
    if data.get('timing_comparison', {}).get('reply_pairs') and companion:
        pairs = _reply_correspondence(windows[0], candidates, rows, observation.get('visual_samples', []))
        if pairs:
            prompt = prompt.replace('REDACTED_127', 'REDACTED_128')
            prompt += 'REDACTED_129' + json.dumps(pairs, ensure_ascii=False, separators=(',', ':'))
    if data.get('timing_comparison', {}).get('compare_sound_gap') and companion and observation:
        cues = show_reference.reply_sound_comparison(demo, windows[0], candidates, rows, observation.get('gap_mix_clock', []), sounds)
        if cues:
            prompt += 'REDACTED_130' + json.dumps(cues, ensure_ascii=False, separators=(',', ':'))
    if 'heard_reference_sounds' in data:
        prompt += 'REDACTED_131' + json.dumps(data['heard_reference_sounds'], ensure_ascii=False, separators=(',', ':'))
    if data.get('room_library'):
        prompt = prompt.replace('REDACTED_132', 'REDACTED_133')
        prompt += 'REDACTED_134' + json.dumps(room, ensure_ascii=False, separators=(',', ':'))
    schema = editorial_schema(data, include_framing=True, cached_material_ids=list(cached_materials))
    if cached_materials and data.get('packaging_version', 1) >= 8:
        prompt += 'REDACTED_135'
    if cached_materials:
        prompt += 'REDACTED_136'
    clip_schema = schema['properties']['clips']['items']
    clip_schema['required'] = list(clip_schema['properties'])
    work = {'phase': 'show_highlight_edit', 'input': identity(data), 'candidates': identity(candidates), 'cached_material_candidates': identity(cached_materials), 'visual_samples': identity(visual_labels), 'av_observations': identity(observation), 'reference_work_pictures': identity(reference_evidence)}
    work['framing_decision_version'] = 1
    if data.get('packaging_version', 1) >= 4:
        work['reaction_resources'] = identity(resources)
    record = run / 'edit-response.json'
    if repair_editorial:
        rendered_frames = []
        for image_path in review_images:
            actual = file_identity(image_path)
            images.append(Path(actual['path']))
            rendered_frames.append({**actual, 'image_number': len(images)})
        repair = {'compile_error': repair_editorial, 'previous_editorial': previous_editorial}
        if rendered_frames:
            repair['rendered_review_images'] = rendered_frames
        prompt += 'REDACTED_137' + json.dumps(repair, ensure_ascii=False)
        work['editorial_repair'] = identity(repair)
        work['editorial_repair_input'] = repair
        record = run / 'edit-repair-response.json'
    from scripts.aheng_trained_editing import production_editing_runner
    editorial_runner = production_editing_runner(runner)
    editorial = editorial_runner(prompt, schema, response_record_path=record, images=images, work_identity=work)
    if reaction_refresh:
        editorial = _merge_reaction_refresh(previous_editorial, editorial)
    save(run / 'editorial.json', editorial)
    if data.get('packaging_version', 1) >= 5:
        snapshot_path = run / 'REDACTED_74'
        snapshot = read(snapshot_path)
        snapshot['editorial_binding'] = {'editorial_identity': identity(editorial), 'reaction_resources_identity': identity(resources)}
        save(snapshot_path, snapshot)
    return compile_run(run, reaction_resources=resources)

def require_source(data):
    if file_identity(data['source']['path']) != data['source']:
        raise ValueError('REDACTED_138')
    for kind in ('music', 'cameras', 'reactions'):
        for row in data.get('resources', {}).get(kind, []):
            if file_identity(row['source']['path']) != row['source']:
                raise ValueError('REDACTED_139' + row['id'])
    show_reference.require_unchanged(data.get('reference_edit') or data.get('reaction_demonstration'))

def compile_run(run, *, reaction_resources=None):
    run = Path(run)
    data, editorial = (read(run / 'input.json'), read(run / 'editorial.json'))
    has_source_offset = any(('source_start_us' in row for clip in editorial.get('clips', []) for row in clip.get('cached_materials', [])))
    validate(editorial, editorial_schema(data, include_framing=any(('compositions' in clip for clip in editorial.get('clips', []))), cached_material_ids=list(data.get('resources', {}).get('native_materials', {})) if has_source_offset else None))
    require_source(data)
    candidate_rows = read(run / 'candidates.json')
    if data.get('packaging_version', 1) >= 5 and editorial.get('clips'):
        paired_identity = _editorial_reaction_identity(run, editorial)
        if reaction_resources is None:
            selected = candidate_rows[:max(data['request']['count'], min(12, data['request']['count'] * 3))]
            try:
                reaction_resources = show_comedy.select_resources(run, data, selected)
            except show_comedy.AssetsPending as pending:
                return pending.result
        if identity(reaction_resources) != paired_identity:
            return {'status': 'needs_editorial_refresh', 'run': str(run), 'reason': 'REDACTED_140'}
    candidates = {c['id']: c for c in candidate_rows}
    observation = None
    if data.get('packaging_version', 1) >= 3 and editorial['clips']:
        observation = read(run / 'perception.json')
        if observation['input_identity'] != identity(data):
            raise ValueError('REDACTED_141')
    rows = show_perception.apply_roles(data['transcript'], observation) if observation else data['transcript']
    sounds = sound_library()
    if 'heard_reference_sounds' in data:
        sounds = show_reference.bind_heard_sounds(ROOT, data, sounds)
    if data.get('room_library') and editorial['clips']:
        room = observation['audience_clock']
        room_sounds, _ = show_comedy.room_choices(ROOT, data['room_library'], [], [])
        sounds.update(room_sounds)
    subtitle_style = copy.deepcopy(data.get('subtitle_style'))
    if data.get('reference_subtitle_style'):
        subtitle_style.update(editorial['subtitle_style'])
        subtitle_style['name'] = 'selected_reference_visual_estimate'
        subtitle_style['font_match'] = 'local_substitute_not_identified_original'
    index = {r['id']: i for i, r in enumerate(rows)}
    clips, selected = ([], set())
    if len(editorial['clips']) > data['request']['count']:
        raise ValueError('REDACTED_142')
    for n, edit in enumerate(editorial['clips'], 1):
        cid = edit['candidate_id']
        if cid in selected:
            raise ValueError('REDACTED_143')
        selected.add(cid)
        candidate = candidates[cid]
        first, last = (index[candidate['start_id']], index[candidate['end_id']])
        span = source_span(rows, first, last, data['media']['duration_us'])
        captions = [dict(r, start_us=r['start_us'] - span['start_us'], end_us=r['end_us'] - span['start_us']) for r in rows[first:last + 1]]
        anchors = {r['id']: r for r in captions}
        translations = {}
        for row in edit['translations']:
            if row['anchor_id'] not in anchors or row['anchor_id'] in translations or (not row['text'].strip()):
                raise ValueError('REDACTED_144')
            translations[row['anchor_id']] = row['text'].strip()
        for row in captions:
            row['translation'] = translations.get(row['id'], '')
        caption_ends = []
        for row in captions:
            lane = next((i for i, end in enumerate(caption_ends) if end <= row['start_us']), len(caption_ends))
            if lane == len(caption_ends):
                caption_ends.append(row['end_us'])
            else:
                caption_ends[lane] = row['end_us']
            row['track'] = f'REDACTED_145{lane + 1:02d}'
            row['y'] = min(0.4, -0.18 + lane * 0.25)
            if subtitle_style:
                row['y'] = min(0.4, subtitle_style['y'] + lane * 0.25)
                row['x'] = subtitle_style['audience_x'] if row.get('role') == 'audience' else 0
            performer_color = subtitle_style.get('performer_color', (1, 1, 1)) if subtitle_style else (1, 1, 1)
            audience_color = subtitle_style.get('audience_color', (248 / 255, 196 / 255, 24 / 255)) if subtitle_style else (248 / 255, 196 / 255, 24 / 255)
            row['color'] = audience_color if row.get('role') == 'audience' else performer_color
            if subtitle_style:
                row['emphasis_color'] = subtitle_style.get('emphasis_color', (248 / 255, 196 / 255, 24 / 255))
        duration = span['end_us'] - span['start_us']
        events = next((c['events'] for c in observation['candidates'] if c['id'] == cid), []) if observation else []
        if not edit['title'].strip():
            raise ValueError('REDACTED_146')
        performance = {'promotions': [], 'titles': [], 'frames': [], 'voice_effects': [], 'punchlines': []}
        topic_title = data['request'].get('topic_title', 'opening')
        show_reference.validate_replication(edit, data.get('reference_edit'), set(anchors), topic_title=topic_title, cached_materials=data.get('resources', {}).get('native_materials', {}))
        if topic_title != 'none':
            performance['titles'].append({'text': edit['title'], 'start_us': 0, 'end_us': duration if topic_title == 'persistent' else min(duration, 3000000), 'style': {'x': 0, 'y': 0.7, 'size': 14}})
        sfx, framed, promoted = ([], set(), set())
        native_thoughts = []
        for effect in edit['effects']:
            anchor = anchors[effect['anchor_id']]
            kind = effect['kind']
            a, b = show_perception.interval(effect, (anchor['start_us'], anchor['end_us']), anchors, events, span)
            if kind in {'punch_in', 'shrink_restore'}:
                if anchor['id'] in framed or any((max(a, f['start_us']) < min(b, f['end_us']) for f in performance['frames'])):
                    raise ValueError('REDACTED_147')
                framed.add(anchor['id'])
                if kind == 'shrink_restore':
                    frame = 1000000 / 30
                    lo, hi = (round((a + (b - a) / 3) / frame) * frame, round((a + (b - a) * 2 / 3) / frame) * frame)
                    if hi - lo < frame or lo <= a or hi >= b:
                        raise ValueError('REDACTED_148')
                    a, b = (round(lo), round(hi))
                performance['frames'].append({'start_us': a, 'end_us': b, 'scale': 1.15 if kind == 'punch_in' else 0.82})
            elif kind == 'emphasis':
                if (a, b) != (anchor['start_us'], anchor['end_us']):
                    raise ValueError('REDACTED_149')
                if anchor['id'] in promoted:
                    raise ValueError('REDACTED_150')
                promoted.add(anchor['id'])
                anchor['emphasis'] = True
                performance['promotions'].append({'id': anchor['id'], 'text': caption_text(anchor), 'track': anchor['track'], 'start_us': a, 'end_us': b, 'style': {'x': 0, 'y': anchor['y'], 'size': 16}})
            elif kind in {'aside', 'inner_thought', 'reaction_text'}:
                if not effect['text'].strip():
                    raise ValueError('REDACTED_151')
                text = 'REDACTED_152' + effect['text'].strip('REDACTED_153') + 'REDACTED_154' if kind == 'inner_thought' else effect['text'] if kind == 'reaction_text' else 'REDACTED_155' + effect['text']
                if kind == 'inner_thought':
                    material = show_reference.native_inner_thought(data, text, a, b)
                    if material:
                        native_thoughts.append(material)
                        continue
                performance['titles'].append({'text': text, 'start_us': a, 'end_us': b, 'style': {'x': 0, 'y': 0.45, 'size': 16}, 'asset_kind': 'text_sticker'})
            elif kind == 'sfx':
                if data.get('room_library'):
                    key = effect['sound_id']
                    offset = span['start_us']
                    if key.startswith('room_'):
                        slot = room['after_line'].get(anchor['id'])
                        if not slot or key not in data['room_library']:
                            continue
                        line = next((r for r in rows if r['id'] == anchor['id']))
                        sound = show_comedy.adjust_room(sounds, slot, key, {x['id'] for x in sfx}, run, data['source']['path'], line)
                        if not sound:
                            continue
                        a = slot['start_us'] - offset
                        b = a + sound['duration_us']
                        if a < 0 or b > duration:
                            continue
                    if any((a + offset < hi and b + offset > lo for lo, hi in room['keep_original_us'])):
                        continue
                    if key.startswith('room_'):
                        sfx.append(dict(sound, start_us=a))
                        continue
                    if effect['sound_id'] not in sounds and any((t in effect['text'].lower() for t in ('REDACTED_156', 'REDACTED_157', 'REDACTED_158', 'REDACTED_159', 'laugh'))):
                        continue
                if data.get('packaging_version', 1) >= 6 and effect['sound_id'] not in sounds:
                    fallback = sounds.get(effect['sound_id'])
                    description = effect['text'].strip() or (fallback or {}).get('name', '')
                    if not description:
                        raise ValueError('REDACTED_160')
                    request = show_comedy.asset_request('sound_effect', description)
                    sfx.append(dict(id=request['id'], start_us=a, window_end_us=b if effect.get('timing', {}).get('start_id') else duration, fallback_sound=fallback, asset_request=request))
                    continue
                sound = sounds[effect['sound_id']]
                start = max(0, a + int(sound.get('anchor_offset_us', 0)))
                limit = b if effect.get('timing', {}).get('start_id') else duration
                if start >= limit:
                    raise ValueError('REDACTED_161')
                sfx.append({'id': effect['sound_id'], 'path': sound['path'], 'start_us': start, 'source_start_us': sound.get('source_start_us', 0), 'duration_us': min(sound['duration_us'], limit - start), 'volume': min(float(sound.get('volume', 1)), 0.45), 'source': file_identity(sound['path'])})
            else:
                raise ValueError('REDACTED_162' + kind)
        if data.get('room_library'):
            original = [x for x in sfx if x['id'] not in data['room_library']]
            for x in sfx:
                if x['id'] not in data['room_library']:
                    continue
                if not any((x['start_us'] < y.get('window_end_us', y['start_us'] + y.get('duration_us', 0)) and y['start_us'] < x['start_us'] + x['duration_us'] for y in original)):
                    original.append(x)
            sfx = sorted(original, key=lambda x: x['start_us'])
        ending = edit['ending']
        if ending['mode'] not in {'none', 'original', 'editorial'}:
            raise ValueError('REDACTED_163')
        if ending['mode'] != 'none':
            anchor = anchors[ending['anchor_id']]
            if anchor['id'] != captions[-1]['id']:
                raise ValueError('REDACTED_164')
            if ending['mode'] == 'original':
                if ending['text'] != anchor['text']:
                    raise ValueError('REDACTED_165')
            else:
                if not ending['text'].strip():
                    raise ValueError('REDACTED_166')
                performance['titles'].append({'text': 'REDACTED_167' + ending['text'], 'start_us': max(anchor['start_us'], duration - 4000000), 'end_us': duration, 'style': {'x': 0, 'y': 0.35, 'size': 16}, 'asset_kind': 'text_sticker'})
        if data['request']['cta']:
            performance['titles'].append({'text': data['request']['cta'], 'start_us': max(0, duration - 2000000), 'end_us': duration, 'style': {'x': 0, 'y': 0.7, 'size': 14}})
        clip = {'id': f'REDACTED_168{n:02d}', 'candidate': candidate, 'editorial': edit, 'source_span': span, 'duration_us': duration, 'captions': captions, 'packaging': {'performance': performance}, 'sfx': sfx}
        if data['request'].get('source_captions') == 'embedded':
            clip['source_captions'] = 'embedded'
        if 'compositions' in edit:
            selected_cameras = {'main'} | {shot['camera_id'] for shot in edit.get('shots', [])}
            compositions = edit['compositions']
            if len(compositions) != len(selected_cameras) or {c['camera_id'] for c in compositions} != selected_cameras:
                raise ValueError('REDACTED_169')
            clip['compositions'] = {c['camera_id']: {key: c[key] for key in ('scale', 'transform_x', 'transform_y')} for c in compositions}
        if data.get('reference_color_decision'):
            grades = edit['color_grades']
            selected_cameras = {'main'} | {shot['camera_id'] for shot in edit.get('shots', [])}
            if len(grades) != len(selected_cameras) or {g['camera_id'] for g in grades} != selected_cameras:
                raise ValueError('REDACTED_170')
            clip['color_grades'] = {g['camera_id']: {'adjustments': g['adjustments']} for g in grades}
        if data.get('packaging_version', 1) >= 2:
            packaging_data = data
            if data.get('packaging_version', 1) >= 4:
                packaging_data = dict(data, resources=read(run / 'REDACTED_74')['resources'])
            clip['show_packaging'] = show_packaging.compile_packaging(packaging_data, edit, captions, span, events=events)
            if data.get('packaging_version', 1) >= 4:
                clip['show_packaging']['comedy_audio_policy'] = data['comedy_library']['policy']
                if data.get('packaging_version', 1) < 6:
                    show_comedy.enforce_variety(clip, data['comedy_library']['policy'])
        if observation:
            clip['av_observation'] = next((c for c in observation['candidates'] if c['id'] == cid))
        if subtitle_style:
            clip['subtitle_style'] = subtitle_style
        if native_thoughts:
            clip['show_packaging'].setdefault('cached_materials', []).extend(native_thoughts)
        if data.get('packaging_version', 1) >= 9:
            show_packaging.fit_reaction_text(data, clip)
        if data.get('timing_comparison') and native_thoughts and (clip.get('source_captions') == 'embedded'):
            show_packaging.balance_pause_mix(data, clip)
        clips.append(clip)
    if data.get('packaging_version', 1) >= 5:
        try:
            show_comedy.bind_text_graphics(run, clips)
            if data.get('packaging_version', 1) >= 6:
                for clip in clips:
                    show_comedy.enforce_variety(clip, data['comedy_library']['policy'])
        except show_comedy.AssetsPending as pending:
            return pending.result
    result = {'status': 'compiled' if clips else 'no_usable_highlight', 'input_identity': identity(data), 'source': data['source'], 'media': data['media'], 'clips': clips, 'formal_export_ready': False, 'human_listened': False, 'reference_style_verified': False}
    if data.get('branding'):
        result['branding'] = data['branding']
    save(run / 'compiled.json', result)
    return {'status': result['status'], 'run': str(run), 'clips': len(clips)}

def caption_text(row):
    label = (row.get('speaker') or 'REDACTED_171') + 'REDACTED_172' if row.get('role') == 'audience' else ''
    return label + row.get('display_text', row['text']) + ('\n' + row['translation'] if row.get('translation') else '')

def _align_new_show_draft_identity(draft):
    from scripts.jianying.project_control import write_mirrored_project
    draft = Path(draft).resolve(strict=True)
    info = read(draft / 'draft_info.json')
    meta = read(draft / 'draft_meta_info.json')
    current_id, metadata_id = (str(info.get('id') or ''), str(meta.get('draft_id') or ''))
    if not current_id or not metadata_id or meta.get('draft_name') != draft.name:
        raise ValueError('REDACTED_173')
    if current_id.casefold() == metadata_id.casefold():
        return
    if json.dumps(info, ensure_ascii=False).count(current_id) != 1:
        raise ValueError('REDACTED_174')
    root_index = draft.parent / 'root_meta_info.json'
    if root_index.is_file():
        for row in read(root_index).get('all_draft_store', []):
            if isinstance(row, dict) and str(row.get('draft_id') or '').casefold() == metadata_id.casefold() and (Path(str(row.get('draft_fold_path') or '')).resolve() != draft):
                raise ValueError('REDACTED_175')
    info['id'] = metadata_id
    write_mirrored_project(draft, info)

def reconcile_draft_identity(run, clip_id):
    from scripts.jianying.plan_builder import verify_reiyo_native_state
    from scripts.jianying.project_control import execute_mutation, write_mirrored_project
    from scripts.jianying_ui_operator import _draft_needs_native_materialization
    run = Path(run).resolve(strict=True)
    data = read(run / 'input.json')
    require_source(data)
    if not re.fullmatch('REDACTED_176', str(clip_id or '')):
        raise ValueError('REDACTED_177')
    receipt = read(run / f'{clip_id}-draft.json')
    if receipt.get('clip') != clip_id or receipt.get('status') != 'editable_draft_only':
        raise ValueError('REDACTED_178')
    draft = Path(receipt['draft_path']).resolve(strict=True)
    if not draft.name.startswith('AHENG_SHOW_') or not _draft_needs_native_materialization(draft):
        raise ValueError('REDACTED_179')
    info_path, content_path = (draft / 'draft_info.json', draft / 'draft_content.json')
    if not content_path.is_file() or info_path.read_bytes() != content_path.read_bytes():
        raise ValueError('REDACTED_180')
    info, meta = (read(info_path), read(draft / 'draft_meta_info.json'))
    verify_reiyo_native_state(info, receipt['expected'])
    show_packaging.verify_native_effects(info, receipt.get('expected_native_effects', []))
    current_id, indexed_id = (str(info.get('id') or ''), str(meta.get('draft_id') or ''))
    if not current_id or not indexed_id or meta.get('draft_name') != draft.name:
        raise ValueError('REDACTED_181')
    root = read(draft.parent / 'root_meta_info.json')
    matching = [row for row in root.get('all_draft_store', []) if isinstance(row, dict) and str(row.get('draft_id') or '').casefold() == indexed_id.casefold()]
    if len(matching) != 1 or matching[0].get('draft_name') != draft.name or Path(str(matching[0].get('draft_fold_path') or '')).resolve() != draft:
        raise ValueError('REDACTED_182')
    if current_id.casefold() == indexed_id.casefold():
        return {'status': 'draft_identity_already_consistent', 'draft': str(draft)}
    if json.dumps(info, ensure_ascii=False).count(current_id) != 1:
        raise ValueError('REDACTED_183')

    def mutate():
        updated = copy.deepcopy(info)
        updated['id'] = indexed_id
        write_mirrored_project(draft, updated)
        verify_reiyo_native_state(read(info_path), receipt['expected'])
        show_packaging.verify_native_effects(read(info_path), receipt.get('expected_native_effects', []))
    transaction = execute_mutation(draft, mutate, history_root=ROOT / 'REDACTED_184', label='REDACTED_185')
    return {'status': 'REDACTED_186', 'draft': str(draft), 'draft_id': indexed_id, 'transaction': str(transaction.directory), 'formal_export_ready': False}

def build(run, drafts_root):
    from scripts.jianying.plan_builder import _resolve_runtime, apply_reiyo_native_performance, reiyo_native_build_state, verify_reiyo_native_state
    run, drafts_root = (Path(run), Path(drafts_root).resolve())
    compiled = analyze(run)
    if compiled['status'] != 'compiled':
        return compiled
    plan = read(run / 'compiled.json')
    JyProject, draft = _resolve_runtime()
    results = []
    for clip in plan['clips']:
        subtitle_style = clip.get('subtitle_style')
        if subtitle_style and file_identity(subtitle_style['font']['path']) != subtitle_style['font']:
            raise ValueError('REDACTED_187')
        cover = show_packaging.current_cover(run, clip, plan['source'])
        draft_identity = {'source': plan['source'], 'clip': clip}
        if plan.get('branding'):
            draft_identity['branding'] = plan['branding']
        if cover:
            draft_identity['cover'] = cover
        name = 'AHENG_SHOW_' + identity(draft_identity)[:16]
        target = drafts_root / name
        receipt_path = run / (clip['id'] + '-draft.json')
        if target.exists():
            if not receipt_path.is_file():
                raise ValueError('REDACTED_188' + str(target))
            receipt = read(receipt_path)
            if Path(receipt['draft_path']).resolve() != target:
                raise ValueError('REDACTED_189')
            receipt['readback'] = verify_reiyo_native_state(read(target / 'draft_info.json'), receipt['expected'])
            receipt['native_effect_readback'] = show_packaging.verify_native_effects(read(target / 'draft_info.json'), receipt.get('expected_native_effects', []))
            results.append(receipt)
            continue
        drafts_root.mkdir(parents=True, exist_ok=True)
        project = JyProject(name, width=plan['media']['width'], height=plan['media']['height'], drafts_root=str(drafts_root), overwrite=False)
        project.script.fps = 30
        span = clip['source_span']
        segment = project.add_clip(plan['source']['path'], span['start_us'], clip['duration_us'], target_start=0, track_name='REDACTED_190', volume=1.0)
        if segment is None:
            raise ValueError('REDACTED_191')
        apply_camera_composition(segment, clip, 'main', draft, plan['media'], plan['source']['path'])
        if clip.get('color_grades'):
            from scripts.jianying.plan_builder import _apply_native_color_adjustments
            _apply_native_color_adjustments(segment, clip['color_grades']['main'], draft)
        for row in [] if clip.get('source_captions') == 'embedded' else clip['captions']:
            text = caption_text(row)
            size = subtitle_style['emphasis_size' if row.get('emphasis') else 'size'] if subtitle_style else 16 if row.get('emphasis') else 14
            segment = project.add_text_simple(text, rich_spans=show_packaging.caption_spans(text, row, draft), start_time=row['start_us'], duration=row['end_us'] - row['start_us'], track_name=row['track'], style=draft.TextStyle(size=size, bold=True, color=tuple(row['color']), align=1, auto_wrapping=bool(subtitle_style), max_line_width=0.82 if row.get('role') != 'audience' else 0.5), border=draft.TextBorder(color=(0, 0, 0), width=subtitle_style['border_width'] if subtitle_style else 12), shadow=draft.TextShadow(color=tuple(subtitle_style['shadow_color']), alpha=1, diffuse=0, distance=subtitle_style['shadow_distance'], angle=-45) if subtitle_style and subtitle_style.get('shadow_color') else draft.TextShadow(color=(0.65, 0, 0), alpha=1, diffuse=0, distance=3) if subtitle_style and row.get('role') == 'audience' else None, clip_settings=draft.ClipSettings(transform_x=row.get('x', 0), transform_y=row['y']))
            if subtitle_style:
                show_packaging.bind_caption_font(project, segment, subtitle_style)
        show_packaging.materialize(project, draft, clip)
        native_plan = copy.deepcopy(clip)
        native_plan['packaging']['performance']['promotions'] = []
        show_titles = bool(subtitle_style and subtitle_style.get('shadow_color'))
        if show_titles:
            native_plan['packaging']['performance']['titles'] = []
        apply_reiyo_native_performance(project, draft, native_plan, {'captions': 'REDACTED_192', 'voice': 'REDACTED_190'})
        if show_titles:
            show_packaging.materialize_titles(project, draft, clip['packaging']['performance'], subtitle_style)
        show_comedy.materialize_text_graphics(project, draft, clip)
        show_comedy.balance_added_audio(clip, plan['source'], run / 'REDACTED_193')
        show_packaging.materialize_reactions(project, draft, clip, run / 'REDACTED_193')
        for i, sound in enumerate(clip['sfx']):
            if file_identity(sound['path']) != sound['source']:
                raise ValueError('REDACTED_194')
            track = f'ShowSound{i + 1:02d}'
            project.script.add_track(draft.TrackType.audio, track)
            audio = draft.AudioSegment(draft.AudioMaterial(sound['path']), draft.Timerange(sound['start_us'], sound['duration_us']), source_timerange=draft.Timerange(sound['source_start_us'], sound['duration_us']), volume=sound['volume'])
            project.script.add_segment(audio, track)
        branding_receipt = show_packaging.materialize_branding(project, draft, plan.get('branding'), clip['duration_us'])
        expected = reiyo_native_build_state(project)
        expected_native_effects = show_packaging.expected_native_effects(clip)
        project.save()
        _align_new_show_draft_identity(target)
        if cover:
            show_packaging.write_cover(target, cover)
        result = {'clip': clip['id'], 'draft_path': str(target), 'expected': expected, 'readback': verify_reiyo_native_state(read(target / 'draft_info.json'), expected), 'expected_native_effects': expected_native_effects, 'native_effect_readback': show_packaging.verify_native_effects(read(target / 'draft_info.json'), expected_native_effects), 'status': 'editable_draft_only', 'formal_export_ready': False}
        if branding_receipt:
            result['branding'] = branding_receipt
        if 'comedy_audio_policy' in clip.get('show_packaging', {}):
            result['comedy_readback'] = {'reactions_written': len(clip['show_packaging']['reactions']), 'variety_omissions': clip['show_packaging']['variety_omissions'], 'audio': clip['show_packaging']['audio_readback'], 'native_playback_verified': False}
        if cover:
            result['cover'] = cover
        save(receipt_path, result)
        results.append(result)
    return {'status': 'editable_drafts' if results else 'no_usable_highlight', 'drafts': [{k: v for k, v in r.items() if k != 'expected'} for r in results], 'remaining': 'REDACTED_195'}

def show_output_slot(root, run, clip_id, draft, state):
    records = [state.get('active'), *state.get('suspended_packages', [])]
    projects = {}
    for record in records:
        if not isinstance(record, dict) or Path(record.get('root', '')).resolve() != root:
            continue
        if record.get('production_type') != 'show_highlights':
            raise ValueError('REDACTED_196')
        projects.update(record.get('evidence', {}).get('jianying_projects', {}))
    for slot, project in projects.items():
        if Path(project.get('run', '')).resolve() == run and project.get('clip') == clip_id and (Path(project.get('path', '')).resolve() == draft):
            return slot
    base = clip_id.replace('-', '')
    slot, revision = (base, 1)
    while slot in projects or (root / 'REDACTED_197' / 'REDACTED_198' / (root.name + slot + 'REDACTED_199')).exists():
        revision += 1
        slot = f'{base}_R{revision}'
    return slot

def show_export_contract(run, clip_id):
    from scripts.jianying.plan_builder import verify_reiyo_native_state
    from scripts.jianying.project_control import _tree_state
    run = Path(run).resolve(strict=True)
    if run.parent.name != 'REDACTED_200' or run.parent.parent.name != 'REDACTED_201':
        raise ValueError('REDACTED_202')
    if not re.fullmatch('REDACTED_176', str(clip_id or '')):
        raise ValueError('REDACTED_203')
    data, plan = (read(run / 'input.json'), read(run / 'compiled.json'))
    require_source(data)
    clips = [row for row in plan['clips'] if row['id'] == clip_id]
    if len(clips) != 1 or plan['source'] != data['source']:
        raise ValueError('REDACTED_204')
    clip = clips[0]
    receipt = read(run / f'{clip_id}-draft.json')
    draft = Path(receipt['draft_path']).resolve(strict=True)
    bound = {'source': plan['source'], 'clip': clip}
    if plan.get('branding'):
        bound['branding'] = plan['branding']
    cover = show_packaging.current_cover(run, clip, plan['source'])
    if cover:
        bound['cover'] = cover
    if receipt.get('clip') != clip_id or draft.name != 'AHENG_SHOW_' + identity(bound)[:16]:
        raise ValueError('REDACTED_205')
    prior_path = run / f'{clip_id}-export.json'
    prior = read(prior_path) if prior_path.is_file() else None
    compiled_identity = file_identity(run / 'compiled.json')
    if prior and prior.get('compiled_identity') != compiled_identity:
        previous_transaction = prior.get('transaction')
        if not previous_transaction or read(Path(previous_transaction) / 'manifest.json').get('status') != 'committed':
            raise ValueError('REDACTED_206')
        previous_manifest = read(Path(previous_transaction) / 'manifest.json')
        if Path(previous_manifest['draft_dir']).resolve() == draft:
            raise ValueError('REDACTED_207')
        prior_path = run / f'{clip_id}-{draft.name}-export.json'
        prior = read(prior_path) if prior_path.is_file() else None
        if prior and prior.get('compiled_identity') != compiled_identity:
            raise ValueError('REDACTED_208')
    transaction = prior.get('transaction') if prior else None
    if transaction:
        manifest = read(Path(transaction) / 'manifest.json')
        if Path(manifest['draft_dir']).resolve() != draft:
            raise ValueError('REDACTED_209')
        expected_tree = manifest.get('after_tree') if manifest['status'] == 'committed' else manifest.get('before_tree')
        if _tree_state(draft) != expected_tree:
            raise ValueError('REDACTED_210')
        snapshot = Path(transaction) / 'before_project' / 'draft_info.json'
    else:
        snapshot = draft / 'draft_info.json'
    info = read(snapshot)
    verify_reiyo_native_state(info, receipt['expected'])
    show_packaging.verify_native_effects(info, receipt.get('expected_native_effects', []))
    root = run.parents[2]
    from scripts.content_package_gate import load_state
    slot = show_output_slot(root, run, clip_id, draft, load_state())
    title = root.name + slot
    width, height = (plan['media']['width'], plan['media']['height'])
    hd_scale = min(1.0, 1080 / min(width, height))
    output_dimensions = [[width, height], [round(width * hd_scale / 2) * 2, round(height * hd_scale / 2) * 2]]
    return {'production_type': 'show_highlights', 'run': str(run), 'clip': clip_id, 'package': root.name, 'package_root': str(root), 'slot': slot, 'project': draft.name, 'draft': str(draft), 'plan': str(run / 'compiled.json'), 'compiled_identity': compiled_identity, 'title': title, 'folder': str(root / 'REDACTED_197' / 'REDACTED_198'), 'expected_export': str(root / 'REDACTED_197' / 'REDACTED_198' / (title + 'REDACTED_199')), 'expected_duration': receipt['expected']['duration_us'] / 1000000.0, 'width': width, 'height': height, 'output_dimensions': output_dimensions, 'transaction_history': str(ROOT / 'REDACTED_184'), 'registered_transaction': transaction, 'previous_export': prior, 'REDACTED_211': str(prior_path)}

def export_show(run, clip_id):
    from scripts import content_package_gate as gate
    from scripts import jianying_ui_operator as ui
    from scripts.aheng_runtime import package_operation_lease, jianying_producer_budget
    from scripts.jianying.project_control import finish_external_edit, _tree_state, _ensure_editor_closed
    from scripts.technical_qa_cache import run_and_cache
    contract = show_export_contract(run, clip_id)
    with package_operation_lease(contract['package'], 'REDACTED_212'), jianying_producer_budget(1800):
        gate.register_show_project(run, clip_id)
        gate.promote_render_owner(contract['package'])
        output = Path(contract['expected_export'])
        run = Path(contract['run'])
        record_path = Path(contract['REDACTED_211'])
        record = contract.pop('previous_export') or {'production_type': 'show_highlights', 'compiled_identity': contract['compiled_identity'], 'clip': clip_id, 'content_review': 'not_performed', 'user_accepted': False}
        evidence = Path(contract['package_root']) / 'QA' / 'REDACTED_212' / contract['slot']
        transaction = record.get('transaction')
        prepared = False
        if transaction:
            manifest = read(Path(transaction) / 'manifest.json')
            prepared = manifest['status'] == 'external_edit_prepared'
            params = read(manifest['export_parameters_path']) if Path(manifest.get('export_parameters_path', '')).is_file() else {}
            if prepared:
                _ensure_editor_closed(Path(contract['draft']))
                if params.get('submission', {}).get('submitted'):
                    raise RuntimeError('REDACTED_213')
            elif manifest['status'] != 'committed':
                raise RuntimeError('REDACTED_214')
            if not prepared and (not output.is_file()):
                recovered = ui._recover_native_staging_export(contract, 0.1)
                if recovered is not None:
                    record['result'] = recovered
                else:
                    params = read(manifest['export_parameters_path']) if Path(manifest.get('export_parameters_path', '')).is_file() else {}
                    if params.get('submission', {}).get('submitted'):
                        raise RuntimeError('REDACTED_215')
                    transaction = None
        if not output.is_file():
            ui._ensure_jianying_window()
            if not prepared:
                transaction = str(ui._prepare_export_autosave_transaction(contract, evidence))
            record.update(transaction=transaction, status='prepared')
            save(record_path, record)
            contract['registered_transaction'] = transaction
            session = {}
            failed = False
            ui._track_owned_registered_draft(contract['draft'], evidence_dir=Path(transaction))
            try:
                ui._open_project_exact(contract['project'], evidence / 'REDACTED_216', draft_path=contract['draft'])
                record['result'] = ui.export_open_project_session(contract, evidence, transaction_dir=transaction, session_state=session, same_editor_session_as_native_finish=False)
                record['status'] = record['result']['output_state']
            except Exception as exc:
                failed = True
                record.update(status='failed', error=str(exc), session=session)
                raise
            finally:
                save(record_path, record)
                ui.release_owned_registered_draft(contract['draft'], evidence_dir=Path(transaction))
                ui._clear_owned_registered_draft(contract['draft'])
                if not failed or _tree_state(Path(contract['draft'])) != read(Path(transaction) / 'manifest.json')['before_tree']:
                    finish_external_edit(transaction)
            if record['status'] == 'needs_placement':
                recovered = ui._recover_native_staging_export(contract, 0.1)
                if recovered is None:
                    raise RuntimeError('REDACTED_217')
                record['result'] = recovered
        elif not transaction:
            raise RuntimeError('REDACTED_218')
        manifest = read(Path(transaction) / 'manifest.json')
        parameters = read(manifest['export_parameters_path'])
        if manifest.get('status') != 'committed' or parameters.get('submission', {}).get('submitted') is not True or Path(parameters.get('expected_export', '')).resolve() != output.resolve():
            raise RuntimeError('REDACTED_219')
        media = probe(output)
        if abs(media['duration_us'] / 1000000.0 - contract['expected_duration']) > 0.1 or [media['width'], media['height']] not in contract['output_dimensions']:
            raise RuntimeError('REDACTED_220')
        record['technical_qa'] = run_and_cache(output, Path(contract['plan']), evidence / 'technical-qa.json')
        record.update(status='technical_qa_passed', video=file_identity(output))
        save(record_path, record)
        gate.register_show_project(run, clip_id, exported=True)
        return {'status': record['status'], 'video': record['video'], 'REDACTED_221': str(record_path), 'content_review': record['content_review'], 'user_accepted': False}

def apply_camera_composition(segment, clip, camera_id, draft, canvas, path):
    composition = clip.get('compositions', {}).get(camera_id)
    if composition is None:
        return
    from scripts.jianying.plan_builder import _apply_visual_clip_settings
    settings = {'scale_x': composition['scale'], 'scale_y': composition['scale'], 'transform_x': composition['transform_x'], 'transform_y': composition['transform_y']}
    _apply_visual_clip_settings(segment, {'clip_settings': settings}, draft, project_width=canvas['width'], project_height=canvas['height'], imported_path=Path(path))

def correct_transcript(media, transcript, output, corrections, user_quote):
    media = Path(media).resolve(strict=True)
    transcript = Path(transcript).resolve(strict=True)
    output = Path(output).resolve()
    if output == transcript:
        raise ValueError('REDACTED_222')
    if not user_quote.strip():
        raise ValueError('REDACTED_223')
    payload = read(transcript)
    if not isinstance(payload, dict) or not isinstance(payload.get('segments'), list):
        raise ValueError('REDACTED_224')
    source = file_identity(media)
    if payload.get('source') != source:
        raise ValueError('REDACTED_225')
    normalized = []
    seen = set()
    for raw in corrections:
        if len(raw) != 3:
            raise ValueError('REDACTED_226')
        try:
            index = int(raw[0])
        except ValueError as exc:
            raise ValueError('REDACTED_227') from exc
        if index in seen or not 0 <= index < len(payload['segments']):
            raise ValueError('REDACTED_228' + str(index))
        seen.add(index)
        old_text, new_text = (raw[1].strip(), raw[2].strip())
        actual = str(payload['segments'][index].get('text', '')).strip()
        if actual != old_text:
            raise ValueError(f'REDACTED_229{index}REDACTED_230{old_text}REDACTED_231{actual}REDACTED_232')
        if not new_text or new_text == old_text:
            raise ValueError('REDACTED_233')
        normalized.append({'segment_index': index, 'old_text': old_text, 'new_text': new_text})
    if not normalized:
        raise ValueError('REDACTED_234')
    binding = identity({'source_transcript': file_identity(transcript), 'media': source, 'corrections': normalized, 'user_quote': user_quote})
    if output.is_file():
        previous = read(output)
        if previous.get('correction_binding') != binding:
            raise ValueError('REDACTED_235')
        load_transcript(output, probe(media)['duration_us'])
        return {'status': 'reused', 'transcript': str(output), 'corrections': len(normalized)}
    corrected = copy.deepcopy(payload)
    for item in normalized:
        row = corrected['segments'][item['segment_index']]
        row['text'] = item['new_text']
        row['human_corrected'] = True
    corrected['source_transcript'] = file_identity(transcript)
    corrected['correction_binding'] = binding
    corrected['user_corrections'] = normalized
    corrected['user_quote'] = user_quote
    save(output, corrected)
    load_transcript(output, probe(media)['duration_us'])
    return {'status': 'corrected', 'transcript': str(output), 'corrections': len(normalized), 'raw_transcript_preserved': str(transcript)}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'analyze', 'compile', 'build', 'export', 'REDACTED_236', 'REDACTED_237', 'REDACTED_238', 'doctor', 'transcribe', 'REDACTED_239', 'REDACTED_240', 'REDACTED_241'])
    parser.add_argument('REDACTED_242', type=Path)
    parser.add_argument('REDACTED_243', type=Path)
    parser.add_argument('REDACTED_244', type=Path, help='REDACTED_245')
    parser.add_argument('REDACTED_246', type=Path, help='REDACTED_247')
    parser.add_argument('REDACTED_248', dest='reference_id', help='REDACTED_249')
    parser.add_argument('REDACTED_250', type=Path)
    parser.add_argument('REDACTED_251', type=Path)
    parser.add_argument('REDACTED_252', dest='brand_id', help='REDACTED_253')
    parser.add_argument('REDACTED_254')
    parser.add_argument('REDACTED_255', type=Path)
    parser.add_argument('REDACTED_256', type=Path)
    parser.add_argument('REDACTED_257', type=Path)
    parser.add_argument('REDACTED_258', type=int, default=3)
    parser.add_argument('REDACTED_259', type=int, default=180)
    parser.add_argument('REDACTED_260', default='')
    parser.add_argument('REDACTED_261', default='')
    parser.add_argument('REDACTED_262', choices=['none', 'opening', 'persistent'], default='persistent')
    parser.add_argument('REDACTED_263', action='store_true', help='REDACTED_264')
    parser.add_argument('REDACTED_265', action='store_true', help='REDACTED_266')
    parser.add_argument('REDACTED_267', choices=['none', 'embedded'], default='none', help='REDACTED_268')
    parser.add_argument('REDACTED_269')
    parser.add_argument('REDACTED_270', type=Path)
    parser.add_argument('REDACTED_271', default=None)
    parser.add_argument('REDACTED_272', default='', help='REDACTED_273')
    parser.add_argument('REDACTED_274', action='append', type=Path, default=[], help='REDACTED_275')
    parser.add_argument('REDACTED_276', action='append', nargs=3, default=[], metavar=('INDEX', 'OLD', 'NEW'))
    parser.add_argument('REDACTED_277', default='')
    args = parser.parse_args(argv)
    from scripts.aheng_code_identity import production_code_scope
    with production_code_scope():
        if args.action == 'doctor':
            result = show_perception.doctor(ROOT)
        elif args.action == 'transcribe':
            if not args.media or not args.output:
                parser.error('REDACTED_278')
            result = show_perception.transcribe(ROOT, args.media, args.output, language=args.language)
        elif args.action == 'REDACTED_239':
            if not all([args.media, args.transcript, args.output]):
                parser.error('REDACTED_279')
            result = correct_transcript(args.media, args.transcript, args.output, args.correction, args.user_quote)
        elif args.action == 'prepare':
            if not all([args.package_root, args.media, args.transcript]):
                parser.error('REDACTED_280')
            result = {'status': 'prepared', 'run': str(prepare(args.package_root, args.media, args.transcript, count=args.count, max_seconds=args.max_seconds, instruction=args.instruction, cta=args.cta, topic_title=args.topic_title, resources=args.resources, speaker_map=args.speaker_map, brand_id=args.brand_id, reference_video=args.reference_video, reference_id=args.reference_id, source_captions=args.source_captions, repackage_embedded=args.repackage_embedded, compare_reaction_timing=args.compare_reaction_timing))}
        else:
            if not args.run:
                parser.error('REDACTED_281')
            if args.action == 'build' and (not args.drafts_root):
                parser.error('REDACTED_282')
            if args.action in {'export', 'REDACTED_236'}:
                if not args.clip:
                    parser.error('REDACTED_283')
                result = export_show(args.run, args.clip) if args.action == 'export' else show_export_contract(args.run, args.clip)
            elif args.action == 'REDACTED_241':
                if not args.clip:
                    parser.error('REDACTED_284')
                result = reconcile_draft_identity(args.run, args.clip)
            elif args.action == 'REDACTED_240':
                if not args.resources:
                    parser.error('REDACTED_285')
                result = show_comedy.adopt_assets(args.run, args.resources)
            elif args.action == 'REDACTED_238':
                if not args.clip or not args.image:
                    parser.error('REDACTED_286')
                result = show_packaging.adopt_cover(args.run, args.clip, args.image)
            elif args.action == 'REDACTED_237':
                result = compile_run(args.run)
                if result['status'] == 'compiled':
                    result = show_packaging.cover_requests(args.run)
            else:
                result = analyze(args.run, model=args.model, repair_editorial=args.repair_editorial, review_images=args.review_image) if args.action == 'analyze' else build(args.run, args.drafts_root) if args.action == 'build' else compile_run(args.run)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
