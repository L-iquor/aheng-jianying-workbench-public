from __future__ import annotations
import copy
import math
from pathlib import Path
NATIVE_EFFECT_CATALOG = {'REDACTED_1': {'triggers': ['confirmed_laughter', 'crowd_reaction'], 'usage': 'REDACTED_11'}, 'REDACTED_2': {'triggers': ['awkward_silence'], 'usage': 'REDACTED_12'}, 'REDACTED_3': {'triggers': ['realization', 'contradiction'], 'usage': 'REDACTED_13'}, 'REDACTED_4': {'triggers': ['called_out', 'self_deprecation'], 'usage': 'REDACTED_14'}, 'REDACTED_5': {'triggers': ['letdown', 'self_deprecation'], 'usage': 'REDACTED_15'}, 'REDACTED_6': {'triggers': ['celebration'], 'usage': 'REDACTED_16'}, 'REDACTED_7': {'triggers': ['heightened_surprise', 'crowd_reaction'], 'usage': 'REDACTED_17'}, 'REDACTED_8': {'triggers': ['snapshot_pose'], 'usage': 'REDACTED_18'}, 'REDACTED_9': {'triggers': ['definitive_end'], 'usage': 'REDACTED_19'}, 'REDACTED_10': {'triggers': ['payoff_impact'], 'usage': 'REDACTED_20'}}

def native_effect_catalog():
    return copy.deepcopy(NATIVE_EFFECT_CATALOG)
from scripts.aheng_material_selection import selectable_material_catalog

def cached_material_catalog():
    from scripts.build_aheng_editing_training import material_catalog_path
    from scripts.aheng_show_highlights import read
    path = material_catalog_path()
    catalog = selectable_material_catalog(read(path)) if path.is_file() else {}
    result = {}
    for group, kind in (('stickers', 'sticker'), ('native_effects', 'effect'), ('native_styled_texts', 'text')):
        for row in catalog.get(group, {}).values():
            if row.get('selectable_by_exact_id') and row.get('production_selectable') is not False:
                result[row['material_id']] = {**copy.deepcopy(row), 'kind': kind}
    return dict(sorted(result.items(), key=lambda item: 'show' not in item[1].get('collections', [])))

def expression_context_catalog():
    from scripts.build_aheng_editing_training import material_catalog_path
    from scripts.aheng_show_highlights import read
    return {key: {'name': row['name'], 'use_when': row['use_when']} for key, row in read(material_catalog_path()).get('expression_contexts', {}).items()}

def shortlist_materials(catalog, needs, retained_ids=(), *, reaction_needs=None):
    from scripts.aheng_show_comedy import _cached_reaction_candidates
    from scripts.build_aheng_editing_training import material_catalog_path
    from scripts.aheng_show_highlights import read
    shared = read(material_catalog_path())
    definitions = shared.get('expression_contexts', {})
    catalog = copy.deepcopy({key: row for key, row in catalog.items() if row.get('production_selectable') is not False})
    for context, group in shared.get('expression_material_index', {}).items():
        label = definitions.get(context, {}).get('name', context)
        for entries in group.get('materials_by_kind', {}).values():
            for entry in entries:
                row = catalog.get(entry['material_id'])
                if row is None:
                    continue
                for field, value in (('expression_contexts', context), ('expression_context_names', label)):
                    values = row.setdefault(field, [])
                    if value not in values:
                        values.append(value)
                if entry.get('candidate_identity'):
                    row['reuse_key'] = entry['candidate_identity']
    selected = set(retained_ids) & set(catalog)
    if selected - set(catalog):
        raise ValueError('REDACTED_21')
    for kind in ('sticker', 'text_sticker', 'reaction_insert', 'effect', 'text'):
        library = [{'id': key, 'category': ' '.join([str(row.get('category') or ''), *row.get('expression_contexts', []), *row.get('expression_context_names', [])]), 'use_condition': ' '.join((str(row.get(field) or '') for field in ('name', 'trigger', 'apply_only_when', 'selection_guidance'))), 'reuse_key': row.get('reuse_key') or key, 'selection_tier': row.get('selection_tier')} for key, row in catalog.items() if (row.get('media_role') if row.get('media_role') in ('text_sticker', 'reaction_insert') else row['kind']) == kind]
        queries = reaction_needs if kind == 'reaction_insert' and reaction_needs is not None else needs
        for need in dict.fromkeys((need.strip() for need in queries if need.strip())):
            choices = library
            if kind == 'reaction_insert':
                from scripts.aheng_show_comedy import _terms
                terms = _terms(need) - {'REDACTED_22', 'REDACTED_23', 'REDACTED_24', 'REDACTED_25', 'REDACTED_26', 'REDACTED_27', 'REDACTED_28', 'REDACTED_29', 'REDACTED_30', 'REDACTED_31', 'REDACTED_32', 'REDACTED_33', 'REDACTED_34', 'REDACTED_35'}
                groups = terms & {'REDACTED_36', 'REDACTED_37', 'REDACTED_38'}
                if groups:
                    choices = [item for item in library if groups & _terms(item['category'])]
                actions = terms - groups - {'REDACTED_39', 'REDACTED_40', 'REDACTED_41', 'REDACTED_42', 'gif'}
                matches = [item for item in choices if actions & _terms(item['category'] + ' ' + item['use_condition'])]
                choices = matches if actions or not groups else choices
            selected.update((row['id'] for row in _cached_reaction_candidates(choices, need)))
    return {key: row for key, row in catalog.items() if key in selected}

def cached_material_context(data, images, *, needs=None, retained_ids=(), reaction_needs=None):
    from scripts.aheng_editing_model import material_visual_previews
    catalog = data.get('resources', {}).get('native_materials', {})
    if needs is not None:
        if data.get('packaging_version', 1) >= 11:
            retained_ids = list(retained_ids) + scene_text_options(catalog, needs)
        catalog = shortlist_materials(catalog, needs, retained_ids, reaction_needs=reaction_needs)
    grouped = {'stickers': {}, 'native_effects': {}, 'native_styled_texts': {}}
    groups = {'sticker': 'stickers', 'effect': 'native_effects', 'text': 'native_styled_texts'}
    for key, row in catalog.items():
        grouped[groups[row['kind']]][row.get('style_id', key.split(':', 1)[-1])] = row
    previews = material_visual_previews(grouped, set(catalog))
    seen = {str(Path(path).resolve()): i + 1 for i, path in enumerate(images)}
    pictures = {}
    for row in previews:
        if row.get('kind') == 'reference_usage_context':
            continue
        path = str(Path(row['image_path']).resolve())
        if path not in seen:
            images.append(Path(path))
            seen[path] = len(images)
        pictures.setdefault(row['material_id'], []).append(seen[path])
    return {key: {'kind': row['kind'], 'name': row['name'], 'collections': row.get('collections', []), 'media_role': row.get('media_role', row['kind']), 'selection_guidance': row.get('selection_guidance', ''), 'usage': row.get('trigger') or row.get('apply_only_when', ''), 'contexts': row.get('expression_contexts', []), 'media_kind': row.get('media_kind', 'animation' if row.get('media_path') else 'native_resource'), 'media_width': row.get('media_width'), 'media_height': row.get('media_height'), 'duration_us': None if row.get('media_kind') == 'static_image' or row.get('motion_template') else row.get('media_duration_us', row.get('duration_us')), 'minimum_duration_us': row.get('minimum_duration_us', 0), 'preview_text': row.get('preview_text'), 'template_text_property': row.get('template_text_property'), 'image_numbers': pictures.get(key, [])} for key, row in catalog.items()}

def subtitle_profile():
    from scripts.aheng_show_highlights import file_identity
    return {'name': 'norah_single_language_v2', 'font': file_identity('REDACTED_43'), 'font_name': 'REDACTED_44', 'size': 9.0, 'emphasis_size': 10.3, 'border_width': 12, 'y': -0.38, 'audience_x': 0.26, 'emphasis_color': [248 / 255, 196 / 255, 24 / 255], 'shadow_color': [163 / 255, 22 / 255, 35 / 255], 'shadow_distance': 5, 'reference_glyph_height_per_1080': 54, 'font_match': 'visual_substitute_not_identified_original', 'native_visual_calibration': 'pending'}

def apply_speaker_map(rows, path):
    from scripts.aheng_show_highlights import read
    mapping = read(path) if path else {}
    for row in rows:
        speaker = row['speaker']
        if speaker in mapping:
            item = mapping[speaker]
            role = item['role']
            if role not in {'performer', 'partner', 'audience', 'unknown'}:
                raise ValueError('REDACTED_45' + speaker)
            if row['role'] != 'unknown' and row['role'] != role:
                raise ValueError('REDACTED_46' + speaker)
            row['role'] = role
            row['speaker_id'] = speaker
            row['speaker'] = str(item.get('label') or speaker)
    return rows

def bind_caption_font(project, segment, profile):
    import json
    material = next((row for row in project.script.materials.texts if row['id'] == segment.material_id))
    content = json.loads(material['content'])
    shadows = content['styles'][0].get('shadows')
    for style in content['styles']:
        style['font'] = {'id': '', 'path': profile['font']['path']}
        if shadows:
            style['shadows'] = copy.deepcopy(shadows)
    material['font_path'] = profile['font']['path']
    material['font_name'] = profile['font_name']
    material['content'] = json.dumps(content, ensure_ascii=False)

def resolve_branding(root, package_root, brand_id=None):
    from scripts.aheng_show_highlights import read, file_identity, probe
    root, package_root = (Path(root), Path(package_root))
    profile = package_root / 'show-profile.json'
    if brand_id is None and profile.is_file():
        brand_id = read(profile).get('brand_id')
    if not brand_id:
        return None
    config = read(root / 'REDACTED_47')
    row = config['brands'][brand_id]
    if row['position'] != 'ending':
        raise ValueError('REDACTED_48')
    video = file_identity(root / row['video'])
    audio = file_identity(root / row['audio']) if row.get('audio') else None
    return dict(brand_id=brand_id, display_name=row['display_name'], position=row['position'], source=video, audio=audio, media=probe(video['path'], require_audio=False, stream_durations=True))

def materialize_branding(project, draft, branding, body_duration_us):
    from scripts.aheng_show_highlights import file_identity
    import subprocess, json
    if not branding:
        return None
    if file_identity(branding['source']['path']) != branding['source']:
        raise ValueError('REDACTED_49')
    duration = branding['media']['video_duration_us']
    start = body_duration_us
    segment = project.add_clip(branding['source']['path'], 0, duration, target_start=start, track_name='REDACTED_50')
    if segment is None:
        raise ValueError('REDACTED_51')
    segment.volume = 0.0
    segment.clip_settings = draft.ClipSettings(scale_x=1.0, scale_y=1.0, transform_x=0.0, transform_y=0.0)
    if branding.get('audio'):
        audio = branding['audio']
        if file_identity(audio['path']) != audio:
            raise ValueError('REDACTED_52')
        info = json.loads(subprocess.check_output(['ffprobe', 'REDACTED_53', 'error', 'REDACTED_54', 'REDACTED_55', 'json', audio['path']]))
        audio_duration = min(duration, round(float(info['format']['duration']) * 1000000.0))
        project.script.add_track(draft.TrackType.audio, 'REDACTED_56')
        project.script.add_segment(draft.AudioSegment(draft.AudioMaterial(audio['path']), draft.Timerange(start, audio_duration), source_timerange=draft.Timerange(0, audio_duration), volume=1.0), 'REDACTED_56')
    return dict(brand_id=branding['brand_id'], position=branding['position'], start_us=start, duration_us=duration)

def load_resources(path, main_rows):
    from scripts.aheng_show_highlights import read, file_identity, probe, load_transcript
    from scripts.aheng_multicam_sync import transcript_offsets
    if not path:
        return {'music': [], 'cameras': [], 'reactions': [], 'native_materials': cached_material_catalog()}
    path = Path(path).resolve(strict=True)
    raw = read(path)
    result = {'music': [], 'cameras': [], 'reactions': []}
    ids = {'main'}
    for kind in result:
        for row in raw.get(kind, []):
            key = str(row['id']).strip()
            if not key or key in ids:
                raise ValueError('REDACTED_57' + key)
            ids.add(key)
            source = file_identity(path.parent / row['path'])
            item = {'id': key, 'name': str(row.get('name', key)), 'source': source}
            if kind == 'music':
                import subprocess, json
                info = json.loads(subprocess.run(['ffprobe', 'REDACTED_53', 'error', 'REDACTED_54', 'REDACTED_58', 'REDACTED_55', 'json', source['path']], check=True, capture_output=True, encoding='utf-8').stdout)
                if not any((stream['codec_type'] == 'audio' for stream in info['streams'])):
                    raise ValueError('REDACTED_59' + source['path'])
                item['duration_us'] = round(float(info['format']['duration']) * 1000000.0)
                item['selection_basis'] = 'provided_resource_label_not_listening'
            elif kind == 'reactions':
                item['media'] = probe(source['path'], require_audio=True, stream_durations=True)
                item['meaning'] = str(row.get('meaning', item['name']))
                item['source_url'] = str(row.get('source_url', ''))
                item['selection_basis'] = 'provided_description_and_source_frames_not_listening'
            else:
                item['media'] = probe(source['path'], require_audio=False)
                if 'offset_seconds' in row:
                    offset = float(row['offset_seconds'])
                    if not math.isfinite(offset):
                        raise ValueError('REDACTED_60')
                    item['offset_us'] = round(offset * 1000000.0)
                    item['sync'] = {'method': 'provided_measured_offset', 'offset_seconds': offset}
                elif row.get('transcript'):
                    rows = load_transcript(path.parent / row['transcript'], item['media']['duration_us'])
                    utterances = [{'file': camera, 'start': r['start_us'] / 1000, 'text': r['text']} for camera, cues in (('main', main_rows), (key, rows)) for r in cues]
                    sync = transcript_offsets(utterances, reference='main', fps=30)['offsets'][key]
                    if not sync['confident']:
                        raise ValueError(f"REDACTED_61{key}REDACTED_62{sync['issues']}")
                    item['offset_us'] = round(sync['offset_seconds'] * 1000000.0)
                    item['sync'] = {'method': 'existing_transcript_offsets', **sync}
                else:
                    raise ValueError('REDACTED_63' + key)
            result[kind].append(item)
    result['native_materials'] = cached_material_catalog()
    return result

def extend_schema(base, obj, array, string, *, cached_materials=None):
    schema = copy.deepcopy(base)
    fields = schema['properties']['clips']['items']
    number = {'type': 'number', 'minimum': -0.8, 'maximum': 0.8}
    fields['properties'].update({'keywords': array(obj({'anchor_id': string, 'text': string})), 'stickers': array(obj({'anchor_id': string, 'kind': {'type': 'string', 'enum': ['hearts', 'question', 'shock']}, 'x': number, 'y': number})), 'music': array(obj({'resource_id': string, 'start_id': string, 'end_id': string, 'source_start_seconds': {'type': 'number', 'minimum': 0}, 'gain_db': {'type': 'number', 'minimum': -40, 'maximum': -10}})), 'shots': array(obj({'camera_id': string, 'start_id': string, 'end_id': string})), 'reactions': array(obj({'resource_id': string, 'start_id': string, 'end_id': string, 'gain_db': {'type': 'number', 'minimum': -24, 'maximum': -3}})), 'native_effects': array(obj({'anchor_id': string, 'effect_name': {'type': 'string', 'enum': list(NATIVE_EFFECT_CATALOG)}, 'trigger_kind': {'type': 'string', 'enum': sorted({kind for row in NATIVE_EFFECT_CATALOG.values() for kind in row['triggers']})}, 'evidence_id': string})), 'cover': obj({'title': string, 'sample_index': {'type': 'integer', 'minimum': 0, 'maximum': 3}, 'style': {'type': 'string', 'enum': ['pink_white', 'white_black_red']}})})
    fields['required'] = [key for key in fields['properties'] if key not in {'native_effects', 'reactions'}]
    if cached_materials:
        fields['properties']['cached_materials'] = array(obj({'material_id': {'type': 'string', 'enum': list(cached_materials)}, 'anchor_id': string, 'text': string, 'x': number, 'y': number, 'scale': {'type': 'number', 'REDACTED_64': 0, 'maximum': 3}}))
    return schema

def compile_packaging(data, edit, captions, span, *, events=()):
    from scripts.aheng_show_perception import interval as event_interval
    anchors = {row['id']: row for row in captions}
    resources = data.get('resources', {'music': [], 'cameras': []})

    def interval(row):
        start, end = (anchors[row['start_id']]['start_us'], anchors[row['end_id']]['end_us'])
        if start >= end:
            raise ValueError('REDACTED_65')
        return event_interval(row, (start, end), anchors, events, span)
    for keyword in edit.get('keywords', []):
        row = anchors[keyword['anchor_id']]
        text = keyword['text'].strip()
        if not text or not any((text in value for value in (row.get('display_text', row['text']), row.get('translation', '')))):
            raise ValueError('REDACTED_66')
        row.setdefault('keywords', []).append(text)
    stickers = []
    for item in edit.get('stickers', []):
        row = anchors[item['anchor_id']]
        start, end = event_interval(item, (row['start_us'], row['end_us']), anchors, events, span)
        if item['kind'] == 'reaction_text' and (not item['text'].strip()):
            raise ValueError('REDACTED_67')
        stickers.append(dict(item, start_us=start, duration_us=end - start))
    native_effects = []
    event_catalog = {row['id']: row for row in events}
    evidence_catalog = {**anchors, **event_catalog}
    for item in edit.get('native_effects', []):
        rule = NATIVE_EFFECT_CATALOG[item['effect_name']]
        if item['trigger_kind'] not in rule['triggers']:
            raise ValueError('REDACTED_68' + item['effect_name'])
        if item['evidence_id'] not in evidence_catalog:
            raise ValueError('REDACTED_69')
        row = anchors[item['anchor_id']]
        start, end = event_interval(item, (row['start_us'], row['end_us']), anchors, events, span)
        if not 200000 <= end - start <= 2500000:
            raise ValueError('REDACTED_70')
        referenced = {item['evidence_id'], item.get('timing', {}).get('start_id', ''), item.get('timing', {}).get('end_id', '')}
        evidence = [evidence_catalog[key] for key in referenced if key in evidence_catalog]
        kinds = {str(row.get('kind', '')) for row in evidence}
        if item['trigger_kind'] == 'confirmed_laughter' and (not kinds.intersection({'laughter', 'laugh'})):
            raise ValueError('REDACTED_71')
        if item['trigger_kind'] == 'crowd_reaction' and (not kinds.intersection({'laughter', 'laugh', 'cheer', 'reaction'})):
            raise ValueError('REDACTED_72')
        if item['trigger_kind'] == 'awkward_silence':
            if not {'low_audio', 'visual_anchor'}.issubset(kinds):
                raise ValueError('REDACTED_73')
        if item['effect_name'] == 'REDACTED_9' and end < span['end_us'] - span['start_us'] - 500000:
            raise ValueError('REDACTED_74')
        if any((max(start, old['start_us']) < min(end, old['start_us'] + old['duration_us']) for old in native_effects)):
            raise ValueError('REDACTED_75')
        native_effects.append({'effect_name': item['effect_name'], 'trigger_kind': item['trigger_kind'], 'evidence_id': item['evidence_id'], 'start_us': start, 'duration_us': end - start})
    music, shots = ([], [])
    for kind, target in (('music', music), ('shots', shots)):
        catalog = {r['id']: r for r in resources['music' if kind == 'music' else 'cameras']}
        for row in edit.get(kind, []):
            a, b = interval(row)
            resource = catalog[row['resource_id' if kind == 'music' else 'camera_id']]
            if any((max(a, old['start_us']) < min(b, old['start_us'] + old['duration_us']) for old in target)):
                raise ValueError('REDACTED_76')
            source_start = round(row['source_start_seconds'] * 1000000.0) if kind == 'music' else span['start_us'] + a - resource['offset_us']
            source_duration = resource.get('duration_us', resource.get('media', {}).get('duration_us'))
            if not 0 <= source_start < source_start + b - a <= source_duration:
                raise ValueError('REDACTED_77' + resource['id'])
            target.append({'id': resource['id'], 'source': resource['source'], 'start_us': a, 'duration_us': b - a, 'source_start_us': source_start, **({'volume': 10 ** (row['gain_db'] / 20), 'gain_db': row['gain_db']} if kind == 'music' else {})})
    cover = edit.get('cover')
    if cover and (not 2 <= len(cover['title'].strip()) <= 14):
        raise ValueError('REDACTED_78')
    reactions = []
    catalog = {row['id']: row for row in resources.get('reactions', [])}
    if data.get('packaging_version', 1) >= 4:
        from scripts.aheng_show_comedy import compile_reactions
        reactions = compile_reactions(data, edit, captions, span, events, interval)
    for row in edit.get('reactions', []) if data.get('packaging_version', 1) < 4 else []:
        resource = catalog[row['resource_id']]
        start, end = interval(row)
        duration = resource['media']['duration_us']
        if start + duration > end:
            raise ValueError('REDACTED_79')
        if any((max(start, cue['start_us']) < min(start + duration, cue['end_us']) for cue in captions)):
            raise ValueError('REDACTED_80')
        if any((max(start, old['start_us']) < min(start + duration, old['start_us'] + old['duration_us']) for old in reactions)):
            raise ValueError('REDACTED_81')
        reactions.append({'id': resource['id'], 'source': resource['source'], 'media': resource['media'], 'start_us': start, 'source_start_us': 0, 'duration_us': duration, 'gain_db': row['gain_db'], 'volume': 10 ** (row['gain_db'] / 20)})
    result = {'stickers': stickers, 'native_effects': native_effects, 'music': music, 'shots': shots, 'reactions': reactions, 'cover': cover}
    resolved = []
    for choice in edit.get('cached_materials', []):
        material = copy.deepcopy(data['resources']['native_materials'][choice['material_id']])
        anchor = anchors[choice['anchor_id']]
        start, end = event_interval(choice, (anchor['start_us'], anchor['end_us']), anchors, events, span)
        duration = end - start
        if not 0 <= start < end <= span['end_us'] - span['start_us']:
            raise ValueError('REDACTED_82')
        if duration < material.get('minimum_duration_us', 0):
            raise ValueError('REDACTED_83')
        source_start = choice.get('source_start_us', 0)
        if type(source_start) is not int or source_start < 0:
            raise ValueError('REDACTED_84')
        if source_start and (not material.get('media_path')):
            raise ValueError('REDACTED_85')
        if material.get('motion_template'):
            if source_start:
                raise ValueError('REDACTED_86')
            from scripts.aheng_motion_templates import render_text_template
            material = render_text_template(material, choice.get('text', ''), duration)
        if material.get('media_kind') == 'static_image' and source_start:
            raise ValueError('REDACTED_87')
        if material.get('media_path') and material.get('media_kind') != 'static_image' and (source_start + duration > material['media_duration_us']):
            raise ValueError('REDACTED_88')
        scale = choice['scale']
        if not 0 < scale <= 3:
            raise ValueError('REDACTED_89')
        settings = material.setdefault('clip_settings', {})
        settings.update(transform_x=choice['x'], transform_y=choice['y'], scale_x=settings.get('scale_x', 1) * scale, scale_y=settings.get('scale_y', 1) * scale)
        material.update(start_us=start, duration_us=duration)
        if material.get('media_path'):
            material['source_start_us'] = source_start
        if material['kind'] == 'text':
            if not choice['text'].strip():
                raise ValueError('REDACTED_90')
            material.update(text=choice['text'], node=0)
        if material['kind'] == 'effect':
            windows = [*native_effects, *(row for row in resolved if row['kind'] == 'effect')]
            if any((max(start, row['start_us']) < min(end, row['start_us'] + row['duration_us']) for row in windows)):
                raise ValueError('REDACTED_75')
        resolved.append(material)
    if resolved:
        result['cached_materials'] = resolved
    return result

def caption_spans(text, row, draft):
    if not row.get('keywords'):
        return []
    marked = set()
    for word in row['keywords']:
        at = text.find(word)
        while at >= 0:
            marked.update(range(at, at + len(word)))
            at = text.find(word, at + len(word))
    spans, start = ([], 0)
    for end in range(1, len(text) + 1):
        if end == len(text) or (end in marked) != (start in marked):
            color = tuple(row.get('emphasis_color', (248 / 255, 196 / 255, 24 / 255))) if start in marked else tuple(row['color'])
            spans.append(draft.RichTextSpan(start, end, color=color, bold=True))
            start = end
    return spans

def materialize(project, draft, clip):
    from scripts.aheng_show_highlights import file_identity, apply_camera_composition
    package = clip.get('show_packaging', {})
    from scripts.jianying.plan_builder import _add_packaging_effect, _add_packaging_sticker, apply_native_styled_texts
    text_items = []
    for index, item in enumerate(package.get('cached_materials', [])):
        track = f"ShowCached{item['kind'].title()}{index + 1:02d}"
        if item['kind'] == 'text':
            text_items.append(item)
        elif item['kind'] == 'sticker':
            _add_packaging_sticker(project, draft, item, start_us=item['start_us'], track_name=track)
        else:
            _add_packaging_effect(project, item, start_us=item['start_us'], track_name='REDACTED_91')
    apply_native_styled_texts(project, draft, text_items, [{'start_us': 0, 'end_us': clip['duration_us']}])
    for i, shot in enumerate(package.get('shots', [])):
        if file_identity(shot['source']['path']) != shot['source']:
            raise ValueError('REDACTED_92')
        segment = project.add_clip(shot['source']['path'], shot['source_start_us'], shot['duration_us'], target_start=shot['start_us'], track_name='ShowCamera', volume=0)
        if segment is None:
            raise ValueError('REDACTED_93')
        apply_camera_composition(segment, clip, shot['id'], draft, {'width': project.script.width, 'height': project.script.height}, shot['source']['path'])
        if clip.get('color_grades'):
            from scripts.jianying.plan_builder import _apply_native_color_adjustments
            _apply_native_color_adjustments(segment, clip['color_grades'][shot['id']], draft)
        segment.volume = 0.0
        project.script.tracks['ShowCamera'].render_index = 1
    for i, music in enumerate(package.get('music', [])):
        if file_identity(music['source']['path']) != music['source']:
            raise ValueError('REDACTED_94')
        track = f'ShowMusic{i + 1:02d}'
        project.script.add_track(draft.TrackType.audio, track)
        audio = draft.AudioSegment(draft.AudioMaterial(music['source']['path']), draft.Timerange(music['start_us'], music['duration_us']), source_timerange=draft.Timerange(music['source_start_us'], music['duration_us']), volume=music['volume'])
        fade = min(300000, music['duration_us'] // 4)
        audio.add_fade(fade, fade)
        project.script.add_segment(audio, track)
    for i, event in enumerate(package.get('stickers', [])):
        hearts = event['kind'] == 'hearts'
        coins = event['kind'] == 'coins'
        reaction = event['kind'] == 'reaction_text'
        symbols = ['REDACTED_95'] * 3 if hearts else ['REDACTED_96'] * 7 if coins else [event['text']] * 3 if reaction else ['REDACTED_97' if event['kind'] == 'question' else 'REDACTED_98']
        for j, symbol in enumerate(symbols):
            x = max(-0.8, min(0.8, event['x'] + (j - (len(symbols) - 1) / 2) * (0.15 if coins else 0.09) if hearts or coins or reaction else event['x']))
            y = max(-0.8, min(0.8, event['y'] + (j - 1) * 0.14)) if reaction else event['y']
            seg = project.add_text_simple(symbol, start_time=event['start_us'], duration=event['duration_us'], track_name=f'REDACTED_99{i:02d}_{j}', style=draft.TextStyle(size=20, bold=True, color=(1, 0.35, 0.65) if hearts else (1, 0.86, 0)), border=draft.TextBorder(color=(0, 0, 0), width=12), clip_settings=draft.ClipSettings(transform_x=x, transform_y=y))
            length = event['duration_us']
            for t, scale in ((0, 0.65), (length // 3, 1.15), (2 * length // 3, 1), (length, 0.8)):
                seg.add_keyframe(draft.KeyframeProperty.uniform_scale, t, scale)
            if hearts:
                seg.add_keyframe(draft.KeyframeProperty.position_y, 0, y)
                seg.add_keyframe(draft.KeyframeProperty.position_y, length, min(0.9, y + 0.18))
            elif coins:
                seg.add_keyframe(draft.KeyframeProperty.position_y, 0, min(0.9, y + 0.3))
                seg.add_keyframe(draft.KeyframeProperty.position_y, length, max(-0.9, y - 0.4))
    for event in package.get('native_effects', []):
        from scripts.jianying.plan_builder import _register_global_effect_material
        effect = project.add_effect_simple(event['effect_name'], start_time=event['start_us'], duration=event['duration_us'], track_name='REDACTED_91')
        if effect is None:
            raise ValueError('REDACTED_100' + event['effect_name'])
        _register_global_effect_material(project, effect)

def materialize_titles(project, draft, performance, profile):
    lane_ends = []
    for row in sorted(performance.get('titles', []), key=lambda item: (item['start_us'], item['end_us'])):
        lane = next((i for i, end in enumerate(lane_ends) if end <= row['start_us']), len(lane_ends))
        if lane == len(lane_ends):
            lane_ends.append(row['end_us'])
        else:
            lane_ends[lane] = row['end_us']
        style = row['style']
        segment = project.add_text_simple(row['text'], start_time=row['start_us'], duration=row['end_us'] - row['start_us'], track_name=f'ShowTitle{lane + 1:02d}', style=draft.TextStyle(size=style['size'], bold=True, color=(1, 1, 1), align=1), border=draft.TextBorder(color=(0, 0, 0), width=profile['border_width']), shadow=draft.TextShadow(color=tuple(profile['shadow_color']), alpha=1, diffuse=0, distance=profile['shadow_distance'], angle=-45), clip_settings=draft.ClipSettings(transform_x=style['x'], transform_y=style['y']))
        bind_caption_font(project, segment, profile)

def reaction_images(run, data):
    import subprocess
    from scripts.aheng_show_highlights import identity
    folder = Path(run) / 'REDACTED_101'
    images, labels = ([], [])
    for resource in data.get('resources', {}).get('reactions', []):
        folder.mkdir(parents=True, exist_ok=True)
        duration = resource['media']['duration_us'] / 1000000.0
        for i, at in enumerate((0, duration * 0.4, duration * 0.8)):
            path = folder / f"{identity(resource['source'])[:24]}-{i}REDACTED_102"
            if not path.is_file():
                subprocess.run(['ffmpeg', 'REDACTED_53', 'error', 'REDACTED_103', 'REDACTED_104', str(at), 'REDACTED_105', resource['source']['path'], 'REDACTED_106', '1', 'REDACTED_107', 'REDACTED_108', str(path)], check=True, capture_output=True)
            images.append(path)
            labels.append({'reaction_id': resource['id'], 'source_seconds': at, 'path': str(path), 'evidence': 'source_frame_not_audio_listening'})
    return (images, labels)

def materialize_reactions(project, draft, clip, asset_dir):
    import hashlib, json, subprocess
    from scripts.aheng_show_highlights import file_identity
    for row in clip.get('show_packaging', {}).get('reactions', []):
        if 'presentation' in row:
            from scripts.aheng_show_comedy import materialize_reaction
            materialize_reaction(project, draft, row, asset_dir)
            continue
        if file_identity(row['source']['path']) != row['source']:
            raise ValueError('REDACTED_109')
        video_duration = row['media']['video_duration_us']
        audio_duration = row['media']['audio_duration_us']
        segment = project.add_clip(row['source']['path'], 0, video_duration, target_start=row['start_us'], track_name='REDACTED_110')
        if segment is None:
            raise ValueError('REDACTED_111')
        segment.volume = 0
        project.script.tracks['REDACTED_110'].render_index = 1 + max((track.render_index for name, track in project.script.tracks.items() if track.track_type == draft.TrackType.video and name != 'REDACTED_110'), default=0)
        width, height = (row['media']['width'], row['media']['height'])
        canvas_w, canvas_h = (project.script.width, project.script.height)
        default_fit = min(canvas_w / width, canvas_h / height)
        scale = min(canvas_w / width, canvas_h * 0.34 / height) / default_fit
        segment.clip_settings = draft.ClipSettings(scale_x=scale, scale_y=scale, transform_y=0.12)
        folder = Path(asset_dir)
        folder.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha256(json.dumps(row['source'], sort_keys=True).encode()).hexdigest()[:24]
        audio_path = folder / (key + 'REDACTED_112')
        if not audio_path.is_file():
            subprocess.run(['ffmpeg', 'REDACTED_53', 'error', 'REDACTED_103', 'REDACTED_105', row['source']['path'], 'REDACTED_113', 'REDACTED_114', 'REDACTED_115', str(audio_duration / 1000000.0), 'REDACTED_116', '2', 'REDACTED_117', '48000', 'REDACTED_118', 'pcm_s16le', str(audio_path)], check=True, capture_output=True)
        if 'REDACTED_119' not in project.script.tracks:
            project.script.add_track(draft.TrackType.audio, 'REDACTED_119')
        sound = draft.AudioSegment(draft.AudioMaterial(str(audio_path)), draft.Timerange(row['start_us'], audio_duration), source_timerange=draft.Timerange(0, audio_duration), volume=row['volume'])
        project.script.add_segment(sound, 'REDACTED_119')

def expected_native_effects(clip):
    package = clip.get('show_packaging', {})
    return sorted([{'name': row.get('effect_name', row.get('name')), 'start_us': row['start_us'], 'duration_us': row['duration_us']} for row in [*package.get('native_effects', []), *(r for r in package.get('cached_materials', []) if r['kind'] == 'effect')]], key=lambda row: (row['start_us'], row['name']))

def verify_native_effects(document, expected):
    materials = {row['id']: row for row in document.get('materials', {}).get('video_effects', [])}
    actual = []
    for track in document.get('tracks', []):
        if track.get('name') != 'REDACTED_91' or track.get('type') != 'effect':
            continue
        for segment in track.get('segments', []):
            material = materials.get(segment.get('material_id'), {})
            timerange = segment.get('target_timerange', {})
            actual.append({'name': material.get('name', ''), 'start_us': timerange.get('start'), 'duration_us': timerange.get('duration')})
    actual.sort(key=lambda row: (row['start_us'], row['name']))
    if actual != expected:
        raise ValueError('REDACTED_120')
    return {'status': 'passed', 'count': len(actual), 'effects': actual, 'structural_readback_only': True, 'native_playback_verified': False}

def cover_requests(run):
    import subprocess
    from scripts.aheng_show_highlights import read, save, file_identity, identity, candidate_images
    run = Path(run)
    data, plan = (read(run / 'input.json'), read(run / 'compiled.json'))
    if file_identity(data['source']['path']) != data['source']:
        raise ValueError('REDACTED_121')
    requests = []
    for clip in plan['clips']:
        cover = clip.get('show_packaging', {}).get('cover')
        if not cover:
            continue
        candidate = clip['candidate']
        images, labels = candidate_images(run, data, [candidate])
        frame = images[0].with_name(images[0].stem + f"REDACTED_122{cover['sample_index']}REDACTED_102")
        if not frame.is_file():
            at = labels[0]['requested_main_us'][cover['sample_index']]
            subprocess.run(['ffmpeg', 'REDACTED_53', 'error', 'REDACTED_104', str(at / 1000000.0), 'REDACTED_105', data['source']['path'], 'REDACTED_106', '1', 'REDACTED_103', str(frame)], check=True, capture_output=True)
        style = 'REDACTED_123' if cover['style'] == 'pink_white' else 'REDACTED_124'
        prompt = f"REDACTED_125{cover['title']}REDACTED_126{style}REDACTED_127"
        request = {'clip': clip['id'], 'prompt': prompt, 'reference': file_identity(frame), 'source': data['source'], 'cover': cover, 'binding': cover_binding(clip, data['source']), 'status': 'awaiting_image_generation_and_visual_review'}
        request['identity'] = identity(request)
        save(run / f"{clip['id']}-cover-request.json", request)
        requests.append(request)
    return {'covers': requests}

def adopt_cover(run, clip_id, image_path):
    from PIL import Image
    from scripts.aheng_show_highlights import read, save, file_identity
    run = Path(run)
    request = read(run / f'{clip_id}-cover-request.json')
    plan = read(run / 'compiled.json')
    clip = next((row for row in plan['clips'] if row['id'] == clip_id))
    if request['binding'] != cover_binding(clip, plan['source']):
        raise ValueError('REDACTED_128')
    if file_identity(request['source']['path']) != request['source']:
        raise ValueError('REDACTED_129')
    state = file_identity(image_path)
    with Image.open(state['path']) as image:
        image.verify()
    receipt = {'request_identity': request['identity'], 'image': state, 'clip': clip_id, 'binding': request['binding']}
    save(run / f'{clip_id}-cover.json', receipt)
    return receipt

def cover_binding(clip, source):
    from scripts.aheng_show_highlights import identity
    return identity({'source': source, 'span': clip['source_span'], 'cover': clip.get('show_packaging', {}).get('cover')})

def current_cover(run, clip, source):
    from scripts.aheng_show_highlights import read, file_identity
    path = Path(run) / f"{clip['id']}-cover.json"
    if not path.is_file():
        return None
    receipt = read(path)
    if receipt['binding'] != cover_binding(clip, source):
        raise ValueError('REDACTED_130')
    if file_identity(receipt['image']['path']) != receipt['image']:
        raise ValueError('REDACTED_131')
    return receipt

def write_cover(target, receipt):
    from scripts.jianying.plan_builder import _write_draft_index_cover
    from scripts.aheng_show_highlights import read, save
    _write_draft_index_cover(target, {'packaging': {'cover': {'output_path': receipt['image']['path']}}}, target)
    meta_path = target / 'draft_meta_info.json'
    meta = read(meta_path)
    meta['draft_cover'] = 'draft_cover.jpg'
    save(meta_path, meta)
    if not (target / 'draft_cover.jpg').is_file() or read(meta_path)['draft_cover'] != 'draft_cover.jpg':
        raise ValueError('REDACTED_132')

def _thought_side_fit(item, blocked, y, w, h):
    from scripts.jianying.plan_builder import fit_native_font_placement
    text = item['text']
    if item.get('style_id') != 'yidian_pause_44467' or '\n' in text:
        return
    cuts = [i + 1 for i, c in enumerate(text) if c in 'REDACTED_133' and 2 < i + 1 < len(text) - 2]
    if not cuts or not blocked:
        return
    split = min(cuts, key=lambda i: abs(2 * i - len(text)))
    wrapped = text[:split] + '\n' + text[split:]
    trial = dict(item, text=wrapped)
    dims = []
    fit_native_font_placement(trial, w, h, measured_half=dims, fixed_ink=True)
    dx, dy = dims
    y = 1 / 3 - dy
    barriers = [(u - rx - 0.025, u + rx + 0.025) for u, v, rx, ry in blocked if abs(v - y) < ry + dy + 0.012]
    if not barriers or y - dy < -0.16:
        return
    left = min((a for a, b in barriers))
    right = max((b for a, b in barriers))
    lo, hi = max([(-0.86, left), (right, 0.86)], key=lambda lr: lr[1] - lr[0])
    ratio = min(1.0, (hi - lo) / (2 * dx))
    if ratio < 0.75:
        return
    x = (lo + hi) / 2
    y = 1 / 3 - dy * ratio
    settings = dict(item['clip_settings'], transform_x=x, transform_y=y, scale_x=ratio, scale_y=ratio)
    dims = []
    actual = fit_native_font_placement(dict(trial, clip_settings=settings), w, h, measured_half=dims)
    x, y = (actual['transform_x'], actual['transform_y'])
    if any((abs(x - u) < rx + dims[0] + 0.01 and abs(v - y) < ry + dims[1] + 0.01 for u, v, rx, ry in blocked)):
        return
    item.update(text=wrapped, clip_settings=actual)
    return (x, y, dims)

def fit_reaction_text(data, clip):
    from scripts.jianying.plan_builder import fit_native_font_placement
    from scripts.edit_plan_preflight import _large_faces, _face_detector_payload
    import av
    import cv2
    import numpy as np
    texts = [m for m in clip['show_packaging'].get('cached_materials', []) if m['kind'] == 'text' and m.get('font_resource')]
    if not texts:
        return
    w, h = (data['media'][k] for k in ('width', 'height'))
    comp = clip.get('compositions', {}).get('main', {})
    source = data['source']['path']
    occupied = []
    proof = []
    model, _ = _face_detector_payload()
    detector = cv2.FaceDetectorYN.create('onnx', np.frombuffer(model, dtype=np.uint8), np.empty(0, dtype=np.uint8), (432, 768), 0.78, 0.3, 200)
    with av.open(source) as movie:
        movie.streams.video[0].thread_count = 2
        for item in sorted(texts, key=lambda m: m['start_us']):
            a = item['start_us']
            b = a + item['duration_us']
            record = dict(start_us=a, end_us=b, faces=[], review=[])
            proof.append(record)
            if any((t.get('start_us', 0) < b and a < t['start_us'] + t['duration_us'] for t in clip['show_packaging'].get('shots', []))):
                record['review'].append('alternate_camera')
                continue
            if item.get('intro_animation'):
                record['review'].append('preview_entrance')
            half = []
            settings = fit_native_font_placement(item, w, h, measured_half=half)
            dx, dy = half
            x, y = (settings.get(k, 0.0) for k in ('transform_x', 'transform_y'))
            record.update(before=[x, y], ink_half=half)
            origin = clip['source_span']['start_us']
            left, right = (a + origin, b + origin)
            movie.seek(max(0, left - 50000))
            next_us = left
            for frame in movie.decode(video=0):
                at = round(frame.time * 1000000.0)
                if at >= right:
                    break
                if at < next_us:
                    continue
                next_us = at + 180000
                sw, sh = (round(k * 768 / max(w, h)) for k in (w, h))
                if frame.rotation % 180:
                    sw, sh = (sh, sw)
                canvas = np.ascontiguousarray(np.rot90(frame.to_ndarray(width=sw, height=sh, format='bgr24'), frame.rotation // 90))
                sh, sw = canvas.shape[:2]
                for px, py, pw, ph in _large_faces(canvas, detector, minimum_area_fraction=0.0015):
                    scale = comp.get('scale', 1.0)
                    cx = ((2 * px + pw) / sw - 1) * scale + comp.get('transform_x', 0.0)
                    cy = (1 - (2 * py + ph) / sh) * scale + comp.get('transform_y', 0.0)
                    zooms = [1.0] + [z['scale'] for z in clip['packaging']['performance']['frames'] if z['start_us'] <= at - origin < z['end_us']]
                    for zoom in zooms:
                        box = [cx * zoom, cy * zoom, pw / sw * scale * zoom + 0.025, ph / sh * scale * zoom + 0.025]
                        record['faces'].append(dict(source_us=at, bounds=box))
            if not record['faces']:
                record['review'].append('no_face_detected')
            blocked = [r['bounds'] for r in record['faces']]
            blocked.extend((bounds for start, end, bounds in occupied if start < b and a < end))
            lower = -0.16 if clip.get('source_captions') == 'embedded' else -1 / 3
            for row in clip['captions'] if not clip.get('source_captions') else ():
                if row['start_us'] < b and row['end_us'] > a:
                    blocked.append([0, row['y'], 1, 0.085])
            free = [(lower + dy, 1 / 3 - dy)]
            for u, v, rx, ry in blocked:
                if abs(x - u) >= rx + dx:
                    continue
                lo, hi = (v - ry - dy - 0.012, v + ry + dy + 0.012)
                free = [(l, r) for p, q in free for l, r in ((p, min(q, lo)), (max(p, hi), q)) if l <= r]
            valid = [min(max(y, l), r) for l, r in free if l <= r]
            if valid:
                y = min(valid, key=lambda z: abs(z - y))
                if y != record['before'][1]:
                    item.setdefault('clip_settings', {})['transform_y'] = y
            else:
                side = _thought_side_fit(item, blocked, y, w, h)
                if side:
                    x, y, half = side
                    dx, dy = half
                    record.update(ink_half=half, wrapped=True)
                else:
                    record['review'].append('no_clear_vertical_interval')
            occupied.append((a, b, [x, y, dx, dy]))
            record.update(after=[x, y])
    clip['reaction_layout'] = proof

def scene_text_options(catalog, needs):
    options = []
    for phrase in needs:
        terms = set(phrase.split())
        seen = set()
        for key, row in sorted(catalog.items(), key=lambda kv: ('__loop_' in kv[0], bool(kv[1].get('text_animations')), bool(kv[1].get('intro_animation')))):
            if row.get('kind') != 'text' or row.get('production_selectable') is False:
                continue
            if not row.get('font_resource') or (row.get('text_style') or {}).get('vertical'):
                continue
            matches = set(row.get('expression_contexts', ())) & terms
            if not matches - seen:
                continue
            glyphs = list(dict.fromkeys((c for c in phrase if 'REDACTED_134' <= c <= 'REDACTED_135')))[:2]
            if len(glyphs) == 2:
                from PIL import ImageFont
                try:
                    font = ImageFont.truetype(row['font_resource']['path'], 36)
                except (OSError, KeyError):
                    continue
                if bytes(font.getmask(glyphs[0])) == bytes(font.getmask(glyphs[1])):
                    continue
            base = key.split('__loop_', 1)[0]
            if base in catalog and catalog[base].get('production_selectable') is not False and (catalog[base].get('font_resource') == row['font_resource']):
                options.append(base)
            else:
                options.append(key)
            seen.update(matches)
    return list(dict.fromkeys(options))

def _mix_headroom(original, added, gain):
    import numpy as np
    n = min(len(original), len(added)) // 1600
    if n < 4 or gain <= 0:
        return

    def measure(samples):
        chunks = samples[:n * 1600].reshape(n, 1600)
        rms = 10 * np.log10(np.mean(chunks ** 2, axis=1) + 1e-10)
        power = abs(np.fft.rfft(chunks * np.hanning(1600))) ** 2
        tonal = power[:, 70:].max(axis=1) / (power.sum(axis=1) + 1e-10)
        return (rms, tonal)
    dry, td = measure(original)
    wet, tw = measure(added * gain)
    for i in range(2, n - 1):
        if min(td[i:i + 2]) >= 0.08 and dry[i] >= -24 and (dry[i] - min(dry[i - 2:i]) >= 9) and (max(tw[i - 1:i + 1]) >= 0.1) and (max(wet[i - 1:i + 1]) >= dry[i] - 12):
            target = float(min(dry[i] - 12, -27))
            db = max(-12.0, min(0.0, target - float(wet.max())))
            if db < 0:
                return dict(offset_us=i * 100000, original_db=float(dry[i]), new_peak_db=float(wet.max()), gain_change_db=db)
    return None

def balance_pause_mix(data, clip):
    import numpy as np
    import subprocess

    def audio(path, start, duration):
        raw = subprocess.run(['ffmpeg', 'REDACTED_53', 'error', 'REDACTED_104', str(start / 1000000.0), 'REDACTED_105', str(path), 'REDACTED_115', str(duration / 1000000.0), 'REDACTED_116', '1', 'REDACTED_117', '16000', 'REDACTED_136', 'f32le', '-'], capture_output=True, check=True, timeout=30).stdout
        return np.frombuffer(raw, np.float32)
    for sound in clip['sfx']:
        start = clip['source_span']['start_us'] + sound['start_us']
        duration = sound.get('duration_us', 0)
        if duration < 400000 or not sound.get('source') or any((start < line['end_us'] and line['start_us'] < start + duration for line in data['transcript'])):
            continue
        proof = _mix_headroom(audio(data['source']['path'], start, duration), audio(sound['source']['path'], sound['source_start_us'], duration), sound['volume'])
        if proof:
            sound['mix_adjustment'] = dict(proof, initial_volume=sound['volume'])
            sound['volume'] *= 10 ** (proof['gain_change_db'] / 20)
