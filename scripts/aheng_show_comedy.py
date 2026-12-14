from __future__ import annotations
import copy
import hashlib
import json
import math
import re
import subprocess
from collections import Counter
from functools import lru_cache
from pathlib import Path
POLICY = {'max_same_expression': 2, 'shortlist_limit': 8, 'pip_width_ratio': 0.17, 'panel_width_ratio': 0.8, 'panel_height_ratio': 0.32, 'sfx_below_voice_db': -6.0}
ACQUISITION = {'external_from_first_use': False, 'first_usable': True, 'search_passes_per_need': 1, 'alternatives_per_need': 1, 'refresh_library': False, 'non_caption_text': 'graphic_sticker'}

class AssetsPending(Exception):

    def __init__(self, result):
        self.result = result
        super().__init__('REDACTED_1')

def asset_request(kind, description, text=''):
    from scripts.aheng_show_highlights import identity
    content = dict(kind=kind, description=description, text=text)
    return dict(content, id='REDACTED_2' + identity(content)[:16], query=description + 'REDACTED_3' if kind == 'reaction' else description + 'REDACTED_4' if kind == 'sound_effect' else text + 'REDACTED_5', method='external_search_or_imagegen' if kind == 'text_sticker' else 'external_search', stop_when='first_usable', search_passes=1, alternatives=1)

def acquire_assets(run, requests):
    from scripts.aheng_show_highlights import read, save
    run = Path(run)
    unique = {r['id']: r for r in requests}
    resolved = read(run / 'packaging-assets.json') if (run / 'packaging-assets.json').is_file() else {}
    pending = [{**r, **({'last_acquisition': resolved[key]} if key in resolved else {})} for key, r in unique.items() if key not in resolved or resolved[key].get('status') == 'unverified' or (r['kind'] in {'text_sticker', 'sound_effect'} and resolved[key].get('status') != 'usable')]
    save(run / 'packaging-requests.json', {'policy': ACQUISITION, 'requests': list(unique.values())})
    if pending:
        raise AssetsPending({'status': 'needs_packaging_assets', 'run': str(run), 'requests': pending, 'request_file': str(run / 'packaging-requests.json'), 'host_action': 'REDACTED_6'})
    return resolved

def adopt_assets(run, manifest):
    import shutil
    from scripts.aheng_show_highlights import read, save, file_identity
    run, manifest = (Path(run), Path(manifest))
    requests = {r['id']: r for r in read(run / 'packaging-requests.json')['requests']}
    candidates_path = run / 'candidates.json'
    if candidates_path.is_file():
        for candidate in read(candidates_path):
            for need in candidate.get('reaction_needs', []):
                if isinstance(need, str) and need.strip():
                    request = asset_request('reaction', need)
                    requests.setdefault(request['id'], request)
    path = run / 'packaging-assets.json'
    resolved = read(path) if path.is_file() else {}
    for item in read(manifest)['results']:
        request = requests[item['id']]
        previous = resolved.get(item['id'])
        if previous and (not (previous.get('status') in {'no_fit', 'unverified'} and item.get('status') in {'usable', 'unverified', 'no_fit'} and (previous.get('status') != item.get('status')))):
            continue
        if item['status'] not in {'usable', 'no_fit', 'unverified'}:
            raise ValueError('REDACTED_7')
        if not item.get('method') or not item.get('query'):
            raise ValueError('REDACTED_8')
        if item['status'] == 'unverified' and (not str(item.get('reason', '')).strip()):
            raise ValueError('REDACTED_9')
        row = dict(item)
        if previous:
            row['previous_acquisition'] = previous
        if item['status'] == 'usable':
            source = Path(item['path']).resolve()
            if request['kind'] == 'sound_effect' and item.get('audio_listened') is not True:
                raise ValueError('REDACTED_10')
            dest = run / 'REDACTED_11' / (request['id'] + ('REDACTED_12' if request['kind'] == 'sound_effect' else source.suffix.lower()))
            dest.parent.mkdir(exist_ok=True)
            if request['kind'] == 'sound_effect':
                command = ['ffmpeg', 'REDACTED_13', 'error', 'REDACTED_14', 'REDACTED_15', str(item.get('source_start_seconds', 0)), 'REDACTED_16', str(source)]
                if item.get('duration_seconds'):
                    command += ['REDACTED_17', str(item['duration_seconds'])]
                subprocess.run(command + ['REDACTED_18', 'REDACTED_19', '2', 'REDACTED_20', '48000', 'REDACTED_21', 'pcm_s16le', str(dest)], check=True, capture_output=True)
            elif source != dest.resolve():
                shutil.copy2(source, dest)
            row['source'] = file_identity(dest)
        resolved[item['id']] = row
    save(path, resolved)
    return {'status': 'packaging_assets_adopted', 'run': str(run), 'adopted': len(resolved), 'resume': 'REDACTED_22'}

def library_snapshot(root):
    from scripts.aheng_show_highlights import file_identity, read
    path = Path(root) / 'REDACTED_23'
    if not path.is_file():
        return {'policy': copy.deepcopy(POLICY), 'items': []}
    items = []
    for row in read(path)['items']:
        if row.get('kind') not in {'reaction_gif', 'reaction_video'}:
            continue
        source = file_identity(path.parent / row['path'])
        item = {k: row.get(k, '') for k in ('id', 'name', 'category', 'use_condition', 'avoid_condition', 'source_url', 'selection_tier', 'audio_listening_verified')}
        item.update(source=source, reuse_key=row.get('sha256') or row['id'])
        if row.get('pip_path') and (path.parent / row['pip_path']).is_file():
            item['pip_source'] = file_identity(path.parent / row['pip_path'])
        items.append(item)
    return {'index': file_identity(path), 'policy': copy.deepcopy(POLICY), 'items': items}

def _terms(text):
    words = set(re.findall('REDACTED_24', text.casefold()))
    for phrase in re.findall('REDACTED_25', text):
        words.update((phrase[i:i + 2] for i in range(len(phrase) - 1)))
    return words

def _cached_reaction_candidates(library, need):
    terms = _terms(need)
    ranked = []
    for row in library:
        score = len(terms & _terms(row['category'] + row['use_condition']))
        if score:
            ranked.append((score, row.get('selection_tier') == 'update_pool', row))
    result, seen = ([], set())
    for _, _, row in sorted(ranked, key=lambda item: (item[0], item[1]), reverse=True):
        identity = row.get('reuse_key', row['id'])
        if identity not in seen:
            seen.add(identity)
            result.append(row)
        if len(result) == 3:
            break
    return result

def select_resources(run, data, candidates):
    from scripts.aheng_show_highlights import probe, save
    if data.get('packaging_version', 1) < 4:
        return data.get('resources', {})
    library = data['comedy_library']['items']
    needs = [need for candidate in candidates for need in candidate.get('reaction_needs', []) if need.strip()]
    if data.get('packaging_version', 1) >= 5:
        saved_path = Path(run) / 'packaging-assets.json'
        saved = json.loads(saved_path.read_text(encoding='utf-8-sig')) if saved_path.is_file() else {}
        requests, cached = ([], {})
        for need in dict.fromkeys(needs):
            request = asset_request('reaction', need)
            matches = _cached_reaction_candidates(library, need)
            if saved.get(request['id'], {}).get('status') == 'usable' or not matches:
                requests.append(request)
            else:
                cached[request['id']] = matches
        resolved = acquire_assets(run, requests) if requests else {}
        selected = []
        for need in dict.fromkeys(needs):
            request = asset_request('reaction', need)
            result = resolved.get(request['id'], {})
            if result.get('status') == 'usable':
                selected.append(dict(id=request['id'], name=request['description'], source=result['source'], use_condition=request['description'], source_url=result.get('source_url', ''), selection_basis='adopted_project_reaction_then_actual_frames', reuse_key=hashlib.sha256(Path(result['source']['path']).read_bytes()).hexdigest()))
            else:
                for row in cached.get(request['id'], []):
                    if row['id'] not in {r['id'] for r in selected}:
                        selected.append(row)
        resources = copy.deepcopy(data.get('resources', {'music': [], 'cameras': [], 'reactions': []}))
        supplied = {r['id'] for r in resources.get('reactions', [])}
        for row in selected:
            if row['id'] in supplied:
                continue
            item = copy.deepcopy(row)
            item['media'] = probe(row['source']['path'], require_audio=False, stream_durations=True)
            if item.get('pip_source'):
                item['pip_media'] = probe(item['pip_source']['path'], require_audio=False, stream_durations=True)
            item['meaning'] = row['use_condition']
            item.setdefault('selection_basis', 'reaction_need_retrieval_then_actual_frames_not_listening')
            resources.setdefault('reactions', []).append(item)
        snapshot_path = Path(run) / 'REDACTED_26'
        prior = json.loads(snapshot_path.read_text(encoding='utf-8-sig')) if snapshot_path.is_file() else {}
        save(snapshot_path, {'needs': needs, 'resources': resources, **({'editorial_binding': prior['editorial_binding']} if prior.get('editorial_binding') else {})})
        return resources
    selected = []
    for need in needs:
        for row in _cached_reaction_candidates(library, need):
            if row['id'] not in {r['id'] for r in selected}:
                selected.append(row)
    selected = selected[:data['comedy_library']['policy']['shortlist_limit']]
    resources = copy.deepcopy(data.get('resources', {'music': [], 'cameras': [], 'reactions': []}))
    supplied = {r['id'] for r in resources.get('reactions', [])}
    for row in selected:
        if row['id'] in supplied:
            continue
        item = copy.deepcopy(row)
        item['media'] = probe(row['source']['path'], require_audio=False, stream_durations=True)
        if item.get('pip_source'):
            item['pip_media'] = probe(item['pip_source']['path'], require_audio=False, stream_durations=True)
        item['meaning'] = row['use_condition']
        item['selection_basis'] = 'reaction_need_retrieval_then_actual_frames_not_listening'
        resources.setdefault('reactions', []).append(item)
    save(Path(run) / 'REDACTED_26', {'needs': needs, 'resources': resources})
    return resources

def bind_text_graphics(run, clips):
    requests, targets, audio_targets = ([], [], [])
    for clip in clips:
        context = clip['candidate'].get('premise', '') + 'REDACTED_27' + clip['candidate'].get('payoff', '')
        titles = clip['packaging']['performance']['titles']
        for row in titles:
            if row.get('asset_kind') != 'text_sticker':
                continue
            request = asset_request('text_sticker', context + 'REDACTED_27' + row['text'], row['text'])
            requests.append(request)
            targets.append((clip, titles, row, request))
        for row in clip['show_packaging'].get('stickers', []):
            if row['kind'] == 'reaction_text':
                request = asset_request('text_sticker', context + 'REDACTED_27' + row['text'], row['text'])
                requests.append(request)
                targets.append((clip, clip['show_packaging']['stickers'], row, request))
        for row in clip['sfx']:
            if row.get('asset_request'):
                requests.append(row['asset_request'])
                audio_targets.append((clip, row))
    resolved = acquire_assets(run, requests)
    for clip, rows, row, request in targets:
        result = resolved[request['id']]
        if result['status'] == 'usable':
            style = row.get('style', row)
            clip['show_packaging'].setdefault('text_graphics', []).append(dict(id=request['id'], source=result['source'], text=row['text'], start_us=row['start_us'], duration_us=row.get('duration_us', row.get('end_us', 0) - row['start_us']), x=style.get('x', 0), y=style.get('y', 0.45), width_ratio=0.36, **{key: result[key] for key in ('source_url', 'license', 'attribution') if result.get(key)}))
        rows.remove(row)
    for clip, row in audio_targets:
        result = resolved[row['asset_request']['id']]
        sound = None
        if result['status'] == 'usable':
            source = result['source']
            metadata = json.loads(subprocess.check_output(['ffprobe', 'REDACTED_13', 'error', 'REDACTED_28', 'REDACTED_29', 'REDACTED_30', 'json', source['path']]))
            stream = next((s for s in metadata['streams'] if s['codec_type'] == 'audio'))
            sound = dict(path=source['path'], source_start_us=0, volume=0.45, duration_us=round(float(stream.get('duration', metadata['format']['duration'])) * 1000000.0))
        if not sound:
            clip['sfx'].remove(row)
            continue
        from scripts.aheng_show_highlights import file_identity
        start = max(0, row['start_us'] + int(sound.get('anchor_offset_us', 0)))
        limit = row['window_end_us']
        if start >= limit:
            raise ValueError('REDACTED_31')
        row.update(path=sound['path'], source=file_identity(sound['path']), start_us=start, source_start_us=sound.get('source_start_us', 0), duration_us=min(sound['duration_us'], limit - start), volume=min(float(sound.get('volume', 1)), 0.45))
        del row['asset_request'], row['fallback_sound'], row['window_end_us']

def materialize_text_graphics(project, draft, clip):
    from scripts.aheng_show_highlights import file_identity
    from PIL import Image
    for row in clip.get('show_packaging', {}).get('text_graphics', []):
        if file_identity(row['source']['path']) != row['source']:
            raise ValueError('REDACTED_32')
        with Image.open(row['source']['path']) as im:
            width, height = im.size
            if 'A' not in im.getbands() or im.getchannel('A').getextrema()[0] != 0:
                raise ValueError('REDACTED_33')
        name, number = ('REDACTED_34', 1)
        while name in project.script.tracks and any((max(s.target_timerange.start, row['start_us']) < min(s.target_timerange.end, row['start_us'] + row['duration_us']) for s in project.script.tracks[name].segments)):
            number += 1
            name = f'REDACTED_34{number:02d}'
        segment = project.add_clip(row['source']['path'], 0, row['duration_us'], target_start=row['start_us'], track_name=name)
        if segment is None:
            raise ValueError('REDACTED_35')
        segment.volume = 0.0
        project.script.tracks[name].render_index = 1 + max((t.render_index for n, t in project.script.tracks.items() if t.track_type == draft.TrackType.video and n != name), default=0)
        cw, ch = (project.script.width, project.script.height)
        fit = min(cw / width, ch / height)
        scale = min(cw * row['width_ratio'] / width, ch * 0.18 / height) / fit
        segment.clip_settings = draft.ClipSettings(scale_x=scale, scale_y=scale, transform_x=row['x'], transform_y=row['y'])
        duration = row['duration_us']
        for at, factor in ((0, 0.65), (min(150000, duration // 5), 1.1), (min(260000, duration // 3), 1.0), (max(duration - 100000, duration * 2 // 3), 1.0), (duration, 0.7)):
            for prop in (draft.KeyframeProperty.scale_x, draft.KeyframeProperty.scale_y):
                segment.add_keyframe(prop, at, scale * factor)

def extend_schema(schema, obj, array, string):
    schema = copy.deepcopy(schema)
    item = schema['properties']['clips']['items']['properties']['reactions']['items']
    number = {'type': 'number', 'minimum': -0.9, 'maximum': 0.9}
    item['properties'].update({'presentation': {'type': 'string', 'enum': ['character_pip', 'audience_panel']}, 'reaction_description': string, 'trigger_id': string, 'source_start_seconds': {'type': 'number', 'minimum': 0}, 'source_end_seconds': {'type': 'number', 'minimum': 0}, 'x': number, 'y': number, 'head_path': array(obj({'frame_id': string, 'x': number, 'y': number}))})
    item['required'] = list(item['properties'])
    return schema

def compile_reactions(data, edit, captions, span, events, interval):
    policy = data['comedy_library']['policy']
    catalog = {r['id']: r for r in data['resources'].get('reactions', [])}
    anchors = {r['id']: dict(r, start_us=r['start_us'] + span['start_us'], end_us=r['end_us'] + span['start_us']) for r in captions}
    evidence = {**anchors, **{r['id']: r for r in events}}
    result = []
    for row in edit.get('reactions', []):
        resource = catalog[row['resource_id']]
        mode = row['presentation']
        if not row['reaction_description'].strip():
            raise ValueError('REDACTED_36')
        trigger = evidence[row['trigger_id']]
        start, end = interval(row)
        trigger_edge = 'end_us' if mode == 'audience_panel' else 'start_us'
        if start < trigger[trigger_edge] - span['start_us']:
            raise ValueError('REDACTED_37')
        source, media = (resource['source'], resource['media'])
        if mode == 'character_pip' and resource.get('pip_source'):
            source, media = (resource['pip_source'], resource['pip_media'])
        left = round(row['source_start_seconds'] * 1000000.0)
        right = round(row['source_end_seconds'] * 1000000.0) or media['video_duration_us']
        if not 0 <= left < right <= media['video_duration_us']:
            raise ValueError('REDACTED_38')
        has_audio = mode == 'audience_panel' and 'audio_duration_us' in media
        video_duration = right - left
        audio_duration = (media['audio_duration_us'] - left if right == media['video_duration_us'] else min(right, media.get('audio_duration_us', 0)) - left) if has_audio else 0
        duration = max(video_duration, audio_duration)
        if start + duration > end:
            raise ValueError('REDACTED_39')
        if has_audio and any((max(start, c['start_us']) < min(start + duration, c['end_us']) for c in captions)):
            raise ValueError('REDACTED_40')
        if mode == 'audience_panel' and any((old['presentation'] == mode and max(start, old['start_us']) < min(start + duration, old['start_us'] + old['duration_us']) for old in result)):
            raise ValueError('REDACTED_41')
        path = []
        for point in row['head_path']:
            event = evidence[point['frame_id']]
            if event['kind'] != 'visual_anchor':
                raise ValueError('REDACTED_42')
            at = event['start_us'] - span['start_us']
            if not start <= at <= start + video_duration:
                raise ValueError('REDACTED_43')
            path.append({'offset_us': at - start, 'x': point['x'], 'y': point['y']})
        path.sort(key=lambda p: p['offset_us'])
        if len({p['offset_us'] for p in path}) != len(path):
            raise ValueError('REDACTED_44')
        result.append(dict(id=resource['id'], source=source, media=media, reuse_key=resource.get('reuse_key', resource['id']), start_us=start, source_start_us=left, duration_us=duration, video_duration_us=video_duration, audio_duration_us=audio_duration, has_audio=has_audio, presentation=mode, reaction_description=row['reaction_description'], x=row['x'], y=row['y'], head_path=path, gain_db=row['gain_db'], volume=10 ** (row['gain_db'] / 20), policy=policy))
    return result

@lru_cache(maxsize=128)
def _sound_key(path, size, mtime_ns):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def enforce_variety(clip, policy):
    counts, omitted = (Counter(), [])

    def keep(rows, group, key):
        output = []
        for row in sorted(rows, key=lambda r: r.get('start_us', 0)):
            family = (group, key(row))
            counts[family] += 1
            if counts[family] <= policy['max_same_expression']:
                output.append(row)
            else:
                omitted.append({'family': list(family), 'start_us': row.get('start_us', 0)})
        return output
    package = clip['show_packaging']
    for field, key in [('reactions', lambda r: r.get('reuse_key', r['id'])), ('stickers', lambda r: r['kind']), ('native_effects', lambda r: r['effect_name'])]:
        package[field] = keep(package.get(field, []), field, key)
    if 'cached_materials' in package:

        def cached_key(row):
            if row['kind'] == 'text':
                return (row['material_id'], row['text'])
            return row.get('media_path') or row.get('effect_resource', {}).get('id') or row.get('resource_id')
        effects = keep([row for row in package['cached_materials'] if row['kind'] == 'effect'], 'native_effects', lambda row: row['name'])
        others = keep([row for row in package['cached_materials'] if row['kind'] != 'effect'], 'cached_materials', cached_key)
        package['cached_materials'] = sorted([*effects, *others], key=lambda row: row['start_us'])
    clip['sfx'] = keep(clip['sfx'], 'sfx', lambda r: _sound_key(r['source']['path'], r['source']['bytes'], r['source']['mtime_ns']))
    frames = clip['packaging']['performance']['frames']
    clip['packaging']['performance']['frames'] = keep(frames, 'camera', lambda r: 'push' if r['scale'] > 1 else 'shrink')
    package['variety_omissions'] = omitted

def _audio(path, start_us, duration_us):
    import numpy as np
    raw = subprocess.check_output(['ffmpeg', 'REDACTED_13', 'error', 'REDACTED_15', str(start_us / 1000000.0), 'REDACTED_17', str(duration_us / 1000000.0), 'REDACTED_16', str(path), 'REDACTED_18', 'REDACTED_19', '2', 'REDACTED_20', '48000', 'REDACTED_45', 'f32le', 'REDACTED_46'])
    return np.frombuffer(raw, dtype='REDACTED_47').reshape(-1, 2).copy()

def balance_added_audio(clip, source, asset_dir):
    import numpy as np
    from scripts.aheng_show_highlights import file_identity, identity
    package = clip.get('show_packaging', {})
    if 'comedy_audio_policy' not in package:
        return
    voice = _audio(source['path'], clip['source_span']['start_us'], clip['duration_us'])
    mixed = voice.copy()
    sr = 48000
    floor = float(np.sqrt(np.mean(voice.astype('float64') ** 2)))
    rows = [(r, False) for r in clip['sfx']] + [(r, True) for r in package['reactions'] if r.get('has_audio')]
    folder = Path(asset_dir)
    folder.mkdir(parents=True, exist_ok=True)
    for row, reaction in sorted(rows, key=lambda pair: pair[0]['start_us']):
        source_id = row['source']
        if file_identity(source_id['path']) != source_id:
            raise ValueError('REDACTED_48')
        duration = row['audio_duration_us'] if reaction else row['duration_us']
        sound = _audio(source_id['path'], row['source_start_us'], duration)
        start = round(row['start_us'] * sr / 1000000.0)
        sound = sound[:len(mixed) - start]
        if not len(sound):
            raise ValueError('REDACTED_49')
        local = voice[start:start + len(sound)]
        voice_rms = max(float(np.sqrt(np.mean(local.astype('float64') ** 2))), floor * 0.5)
        sound_rms = float(np.sqrt(np.mean(sound.astype('float64') ** 2)))
        relative = 10 ** (package['comedy_audio_policy']['sfx_below_voice_db'] / 20)
        gain = min(row['volume'], voice_rms * relative / max(sound_rms, 1e-12))
        base = mixed[start:start + len(sound)]
        ceiling = max(0.98, float(np.max(np.abs(voice))))
        positive = sound > 1e-09
        negative = sound < -1e-09
        if positive.any():
            gain = min(gain, float(np.min((ceiling - base[positive]) / sound[positive])))
        if negative.any():
            gain = min(gain, float(np.min((-ceiling - base[negative]) / sound[negative])))
        gain = max(0.0, gain)
        row['volume'] = gain
        mixed[start:start + len(sound)] += sound * gain
        if reaction:
            path = folder / (identity({'source': source_id, 'left': row['source_start_us'], 'duration': duration})[:24] + 'REDACTED_12')
            if not path.is_file():
                subprocess.run(['ffmpeg', 'REDACTED_13', 'error', 'REDACTED_14', 'REDACTED_15', str(row['source_start_us'] / 1000000.0), 'REDACTED_17', str(duration / 1000000.0), 'REDACTED_16', source_id['path'], 'REDACTED_18', 'REDACTED_19', '2', 'REDACTED_20', '48000', 'REDACTED_21', 'pcm_s16le', str(path)], check=True, capture_output=True)
            row['prepared_audio'] = str(path)
    package['audio_readback'] = {'added_audio_segments': len(rows), 'mixed_sample_peak': float(np.max(np.abs(mixed))), 'original_sample_peak': float(np.max(np.abs(voice))), 'original_voice_unchanged': True, 'human_listened': False}

def materialize_reaction(project, draft, row, asset_dir):
    from scripts.aheng_show_highlights import file_identity, identity
    if file_identity(row['source']['path']) != row['source']:
        raise ValueError('REDACTED_50')
    source = row['source']['path']
    folder = Path(asset_dir)
    folder.mkdir(parents=True, exist_ok=True)
    if Path(source).suffix.casefold() == 'REDACTED_51':
        converted = folder / (identity(row['source'])[:24] + 'REDACTED_52')
        if not converted.is_file():
            subprocess.run(['ffmpeg', 'REDACTED_13', 'error', 'REDACTED_14', 'REDACTED_16', source, 'REDACTED_53', 'REDACTED_54', 'REDACTED_55', 'REDACTED_56', 'qtrle', 'REDACTED_57', 'argb', str(converted)], check=True, capture_output=True)
        source = str(converted)
    mode = row['presentation']
    track = 'REDACTED_58' if mode == 'character_pip' else 'REDACTED_59'
    lane = track
    number = 1
    while lane in project.script.tracks and any((max(s.target_timerange.start, row['start_us']) < min(s.target_timerange.end, row['start_us'] + row['video_duration_us']) for s in project.script.tracks[lane].segments)):
        number += 1
        lane = f'{track}{number:02d}'
    segment = project.add_clip(source, row['source_start_us'], row['video_duration_us'], target_start=row['start_us'], track_name=lane)
    if segment is None:
        raise ValueError('REDACTED_60')
    segment.volume = 0.0
    project.script.tracks[lane].render_index = 1 + max((t.render_index for n, t in project.script.tracks.items() if t.track_type == draft.TrackType.video and n != lane), default=0)
    width, height = (row['media']['width'], row['media']['height'])
    cw, ch = (project.script.width, project.script.height)
    fit = min(cw / width, ch / height)
    ratio = row['policy']['pip_width_ratio'] if mode == 'character_pip' else row['policy']['panel_width_ratio']
    scale = cw * ratio / width / fit
    if mode == 'audience_panel':
        scale = min(scale, ch * row['policy']['panel_height_ratio'] / height / fit)
    bounds = {'x': max(0.0, 1 - width * fit * scale / cw), 'y': max(0.0, 1 - height * fit * scale / ch)}

    def position(value, axis):
        return max(-bounds[axis], min(bounds[axis], value))
    segment.clip_settings = draft.ClipSettings(scale_x=scale, scale_y=scale, transform_x=position(row['x'], 'x'), transform_y=position(row['y'], 'y'))
    path = row['head_path'] or [{'offset_us': 0, 'x': row['x'], 'y': row['y']}]
    path = [dict(path[0], offset_us=0)] + path + [dict(path[-1], offset_us=row['video_duration_us'])]
    points = {p['offset_us']: p for p in path}
    for offset, p in sorted(points.items()):
        for prop, axis in [(draft.KeyframeProperty.position_x, 'x'), (draft.KeyframeProperty.position_y, 'y')]:
            segment.add_keyframe(prop, row['source_start_us'] + offset, position(p[axis], axis))
    if row.get('has_audio'):
        audio_path = row['prepared_audio']
        name = 'REDACTED_61'
        if name not in project.script.tracks:
            project.script.add_track(draft.TrackType.audio, name)
        project.script.add_segment(draft.AudioSegment(draft.AudioMaterial(audio_path), draft.Timerange(row['start_us'], row['audio_duration_us']), source_timerange=draft.Timerange(0, row['audio_duration_us']), volume=row['volume']), name)

def room_library(root, source, duration_us=None):
    folder = Path(root) / 'REDACTED_62'
    index = folder / 'index.json'
    if not index.is_file():
        return {}
    import numpy as np
    catalog = json.loads(index.read_bytes())
    same = set()
    for digest in {r['source_sha256'] for r in catalog.values()}:
        takes = [r for r in catalog.values() if r['source_sha256'] == digest and (duration_us is None or r['source_us'][1] <= duration_us)]
        if not takes:
            continue
        example = max(takes, key=lambda r: r['duration_us'])
        native = _room_pcm(folder / example['file'])
        observed = _audio(source, example['source_us'][0], example['duration_us']).mean(1)
        n = min(len(native), len(observed))
        if n < 12000:
            continue
        x, y = (native[:n], observed[:n])
        similarity = float(np.dot(x, y)) / max(1e-12, float(np.linalg.norm(x) * np.linalg.norm(y)))
        if abs(similarity) > 0.9:
            same.add(digest)
    return {key: row for key, row in catalog.items() if row['actual_listening'] and row['source_sha256'] not in same}

def room_choices(root, bank, rows, gaps):
    import statistics
    sounds = {}
    for key, item in bank.items():
        file = (Path(root) / 'REDACTED_62' / item['file']).resolve()
        if hashlib.sha256(file.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('REDACTED_63' + key)
        gain = min(0.45, 10 ** ((-25 - item['rms_dbfs']) / 20))
        sounds[key] = dict(path=str(file), name=item['name'], duration_us=item['duration_us'], source_start_us=0, volume=gain, rms_dbfs=item['rms_dbfs'], quiet_edges_us=_quiet_edges(file), actual_listening=True, collections=['show'])
    protected, options = ([], {})
    by_start = {}
    for gap in gaps:
        start, stop = (gap['start_us'], gap['end_us'])
        levels = gap['mix_rms_dbfs_100ms']
        hint = gap.get('tentative_1p5s', {})
        if not levels:
            continue
        if max(hint.get('laughter', 0), hint.get('applause', 0)) >= 0.65 and max(levels) >= -30:
            protected.append([start, stop])
        by_start[start] = gap
    for i, row in enumerate(rows):
        if row.get('role') == 'audience' or any((r['end_us'] > row['end_us'] for r in rows[:i])):
            continue
        at = row['end_us']
        limit = rows[i + 1]['start_us'] if i + 1 < len(rows) else at + 5000000
        stop = at
        while stop in by_start and stop < limit:
            part = by_start[stop]
            levels = part['mix_rms_dbfs_100ms']
            hint = part.get('tentative_1p5s', {})
            if part['end_us'] <= stop or max(hint.values(), default=0) >= 0.35 or statistics.median(levels) > -27 or (max(levels) > -21):
                break
            stop = min(limit, part['end_us'])
        fits = [key for key, item in bank.items() if _room_fit(sounds[key], stop - at - 240000)]
        if fits:
            options[row['id']] = dict(start_us=at + 120000, end_us=stop - 120000, ids=fits)
    return (sounds, dict(keep_original_us=protected, after_line=options))

def _room_pcm(file):
    import wave
    import numpy as np
    with wave.open(str(file)) as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, 48000):
            raise ValueError('REDACTED_64')
        return np.frombuffer(f.readframes(f.getnframes()), 'REDACTED_65').astype(float) / 32768

def _quiet_edges(file):
    import numpy as np
    y = _room_pcm(file)
    levels = np.sqrt(np.mean(y[:len(y) // 480 * 480].reshape(-1, 480) ** 2, axis=1))
    active = np.flatnonzero(levels >= levels.max() * 0.2)
    first = max(0, int(active[0]) - 4) * 10000
    tail = max(0, len(levels) - int(active[-1]) - 7) * 10000
    return (min(first, 160000), min(tail, 200000))

def _room_fit(item, space):
    length = item['duration_us']
    front, tail = item['quiet_edges_us']
    cap = min(300000, length // 6)
    head = min(front, cap)
    back = max(0, length - head - space)
    if back > tail or head + back > cap:
        return None
    return (head, back)

def adjust_room(sounds, option, requested, used, run, media, line):
    import numpy as np
    import wave
    import tempfile
    from scripts.aheng_show_highlights import file_identity
    if not option:
        return None
    space = option['end_us'] - option['start_us']
    available = [k for k in option['ids'] if k not in used and k in sounds]
    if not available:
        return None
    target = sounds[requested]

    def cost(k):
        sound = sounds[k]
        return (k != requested, abs(sound['rms_dbfs'] - target['rms_dbfs']), abs(sound['duration_us'] - target['duration_us']))
    key = min(available, key=cost)
    sound = sounds[key]
    fit = _room_fit(sound, space)
    if not fit:
        return None
    head, tail = fit
    path = Path(sound['path'])
    audio = _room_pcm(path)
    left, right = (round(head * 0.048), len(audio) - round(tail * 0.048))
    audio = audio[left:right]
    if head or tail:
        for edge, count in ((audio, 1440 if head else 0), (audio[::-1], 4800 if tail else 0)):
            if count:
                edge[:count] *= np.sin(np.linspace(0, math.pi / 2, count)) ** 2
        folder = Path(run) / 'REDACTED_66'
        folder.mkdir(exist_ok=True, parents=True)
        pcm = np.rint(audio * 32768).astype('REDACTED_65').tobytes()
        path = folder / (hashlib.sha256(pcm).hexdigest() + 'REDACTED_12')
        if not path.is_file():
            with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
                with wave.open(tmp, 'wb') as f:
                    f.setparams((1, 2, 48000, 0, 'NONE', 'none'))
                    f.writeframes(pcm)
            Path(tmp.name).replace(path)
        if not np.array_equal(_room_pcm(path), np.frombuffer(pcm, 'REDACTED_65') / 32768.0):
            raise ValueError('REDACTED_67')
    duration = round(len(audio) / 0.048)
    if duration > space:
        return None
    n = min(1200000, line['end_us'] - line['start_us'])
    voice = _audio(media, line['end_us'] - n, n)
    if not voice.size:
        return None

    def rms(y):
        return float(np.sqrt(np.mean(y.astype(float) ** 2)))
    gain = min(0.45, rms(voice) * 0.4 / max(1e-08, rms(audio)))
    if gain <= 0:
        return None
    return dict(id=key, path=str(path), source_start_us=0, duration_us=duration, volume=gain, source=file_identity(path), room_edit=dict(requested=requested, head_us=head, tail_us=tail, voice_rms=rms(voice), laugh_rms=rms(audio)))
