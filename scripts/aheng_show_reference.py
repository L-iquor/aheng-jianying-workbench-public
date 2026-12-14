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
    for index_path in sorted((Path(root) / 'REDACTED_1').glob('REDACTED_2')):
        index = _read(index_path)
        for item in index['references']:
            if item['id'] == reference_id:
                collections.append((index_path.parent, index, item))
    if not collections:
        raise ValueError('REDACTED_3' + reference_id)
    if len(collections) != 1:
        raise ValueError('REDACTED_4' + reference_id)
    collection, index, row = collections[0]
    folder = (collection / row['directory']).resolve(strict=True)
    timeline_path = folder / 'timeline.json'
    timeline = _read(timeline_path)
    if timeline['reference_id'] != reference_id:
        raise ValueError('REDACTED_5')
    source = _file_identity(folder / timeline['source_file'])
    audio = _file_identity(folder / timeline['audio_file'])
    transcript = _file_identity(folder / timeline['machine_transcript'])
    contact_sheets = [_file_identity(folder / relative) for relative in timeline.get('contact_sheets', [timeline.get('contact_sheet')]) if relative]
    if not contact_sheets:
        raise ValueError('REDACTED_6' + reference_id)
    previous_end = 0
    event_ids = set()
    for event in timeline['events']:
        if event['id'] in event_ids or event['start_us'] != previous_end or event['end_us'] <= event['start_us']:
            raise ValueError('REDACTED_7' + event['id'])
        event_ids.add(event['id'])
        previous_end = event['end_us']
        event['replicable'] = not any((op.startswith('exclude_') for op in event['operations']))
        event['event_clip'] = _file_identity(folder / event['event_clip'])
        event['evidence_frames'] = [_file_identity(folder / relative) for relative in event['evidence_frames']]
    if previous_end != timeline['duration_us']:
        raise ValueError('REDACTED_8')
    return {'collection_id': index['collection_id'], 'reference_id': reference_id, 'title': row['title'], 'public_locator': row.get('public_locator'), 'timeline_file': _file_identity(timeline_path), 'source': source, 'audio': audio, 'machine_transcript': transcript, 'contact_sheets': contact_sheets, 'duration_us': timeline['duration_us'], 'selection_contract': timeline['selection_contract'], 'events': timeline['events']}

def require_unchanged(reference):
    if not reference:
        return
    for key in ('source', 'audio', 'machine_transcript'):
        expected = reference[key]
        if _file_identity(expected['path']) != expected:
            raise ValueError('REDACTED_9' + key)
    for expected in reference['contact_sheets']:
        if _file_identity(expected['path']) != expected:
            raise ValueError('REDACTED_10')
    for event in reference['events']:
        expected_clip = event['event_clip']
        if _file_identity(expected_clip['path']) != expected_clip:
            raise ValueError('REDACTED_11' + event['id'])
        for expected in event['evidence_frames']:
            if _file_identity(expected['path']) != expected:
                raise ValueError('REDACTED_12' + event['id'])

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
        raise ValueError('REDACTED_13')
    transcript = json.loads(raw)
    return {'reference_id': reference['reference_id'], 'title': reference['title'], 'source': reference['source'], 'audio': reference['audio'], 'duration_us': reference['duration_us'], 'transcript': {'segments': transcript['segments'], 'human_verified': transcript.get('human_verified', False)}, 'selection_contract': reference['selection_contract'], 'events': reference['events']}

def validate_replication(edit, reference, anchor_ids, *, topic_title, cached_materials=None):
    if not reference:
        if edit.get('reference_replication'):
            raise ValueError('REDACTED_14')
        return []
    mappings = edit.get('reference_replication', [])
    if not mappings:
        raise ValueError('REDACTED_15')
    catalog = {event['id']: event for event in reference['events'] if event['replicable']}
    order = {event['id']: i for i, event in enumerate(reference['events']) if event['replicable']}
    seen, positions = (set(), [])
    for row in mappings:
        event_id = row['reference_event_id']
        if event_id not in catalog:
            raise ValueError('REDACTED_16' + event_id)
        if event_id in seen or row['current_anchor_id'] not in anchor_ids:
            raise ValueError('REDACTED_17')
        seen.add(event_id)
        positions.append(order[event_id])
        allowed = set(catalog[event_id]['operations'])
        if not set(row['replicated_operations']).issubset(allowed):
            raise ValueError('REDACTED_18' + event_id)
        if 'cached_graphic_overlay' in row['replicated_operations']:
            choices = [choice for choice in edit.get('cached_materials', []) if choice['anchor_id'] == row['current_anchor_id']]
            if not any(((cached_materials or {}).get(choice['material_id'], {}).get('kind') == 'sticker' or ((cached_materials or {}).get(choice['material_id'], {}).get('kind') == 'text' and choice.get('text', '').strip()) for choice in choices)):
                raise ValueError('REDACTED_19' + event_id)
    if positions != sorted(positions):
        raise ValueError('REDACTED_20')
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
        raise ValueError('REDACTED_21' + ', '.join(sorted(missing)))
    return mappings
_YIDIAN_SHA = 'REDACTED_22'

def reaction_examples(reference):
    if not reference or reference.get('source', {}).get('sha256') != _YIDIAN_SHA:
        return []
    return [dict(start_us=41766667, end_us=51033333, frames_ms=[42500, 43933, 44466, 45800, 46266, 47000, 47800, 49333], heard=[['REDACTED_23', 'REDACTED_24'], ['REDACTED_25', 'REDACTED_26'], ['REDACTED_27', 'REDACTED_28']], speech_correction=dict(machine='REDACTED_29', heard='REDACTED_26', near_us=46200000), layers=[[43966667, 45866667, 'REDACTED_30', 'REDACTED_31'], [46200000, 47133333, 'REDACTED_26', 'REDACTED_32'], [47133333, 51033333, 'REDACTED_33', 'REDACTED_34']]), dict(start_us=53766667, end_us=66900000, frames_ms=[56400, 57900, 59100, 60900, 62166, 63400, 64700, 66000], heard=[['REDACTED_35', 'solo'], ['REDACTED_36', 'REDACTED_37'], ['REDACTED_38', 'REDACTED_39']], layers=[[57666667, 60033333, 'solo', 'REDACTED_40'], [60566667, 62066667, 'REDACTED_37', 'REDACTED_41'], [62133333, 65866667, 'REDACTED_42', 'REDACTED_43']])]

def companion_cut(run, data, candidates):
    import numpy as np
    from scripts.aheng_show_timing import contextual_features, decode
    binding = data['reaction_companion']
    raw = Path(binding['path']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != binding['sha256']:
        raise ValueError('REDACTED_44')
    bank = json.loads(raw)
    source = Path(data['source']['path'])
    anchors = {r['id']: r for r in data['transcript']}
    pool = Path(data['reaction_demonstration']['source']['path']).parent
    while pool.name != 'REDACTED_45' and pool != pool.parent:
        pool = pool.parent
    if pool.name != 'REDACTED_45':
        return None
    cases = [c for c in bank['cases'] if (pool / c['source']['file']).is_file() and (pool / c['source']['file']).resolve() != source.resolve()]
    if not cases or not candidates:
        return None
    current = _file_identity(source)
    cases = [c for c in cases if c['source']['sha256'] != current['sha256']]
    if not cases:
        return None
    vectors = np.asarray([c['signature'] for c in cases]) / bank['scale']
    vectors /= np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-09)
    best = None
    for c in candidates:
        row = anchors[c['payoff_id']]
        t = row['end_us'] / 1000000.0
        clock, x = decode(source, max(0, t - 2), t + 2)
        if len(clock) < 31:
            continue
        mid = clock[15:-15]
        j = int(np.argmin(abs(mid - t)))
        if abs(mid[j] - t) > 0.11:
            continue
        v = contextual_features(x)[j] / bank['scale']
        scores = vectors @ (v / max(np.linalg.norm(v), 1e-09))
        k = int(np.argmax(scores))
        if best is None or scores[k] > best[0]:
            best = (float(scores[k]), cases[k], row['id'])
    if not best or best[0] <= 0:
        return None
    _, case, line = best
    details = case['source']
    file = (pool / details['file']).resolve(strict=True)
    original = _file_identity(file)
    if file.parent != pool or original['sha256'] != details['sha256']:
        raise ValueError('REDACTED_46')
    files, items = reaction_context(run, {'source': original}, [case['example']])
    items[0].update(reference_id=details['bv'], title=details['title'], current_line=line)
    return (files[0], items[0])

def reaction_context(run, reference, selected=None):
    examples = reaction_examples(reference) if selected is None else selected
    if not examples:
        return ([], [])
    import av
    import numpy as np
    from PIL import Image
    dest = Path(run) / 'visual'
    dest.mkdir(exist_ok=True, parents=True)
    result, paths = ([], [])
    source = reference['source']
    for example in examples:
        key = hashlib.sha256(json.dumps([source['sha256'], example], sort_keys=True).encode()).hexdigest()[:20]
        meta = dest / ('REDACTED_47' + key + 'REDACTED_48')
        image = meta.with_suffix('REDACTED_49')
        item = _read(meta) if meta.is_file() else {}
        if not (image.is_file() and item.get('sheet_sha256') == hashlib.sha256(image.read_bytes()).hexdigest()):
            start, end = (example['start_us'], example['end_us'])
            pts = []
            sheet = Image.new('RGB', (4 * 198, 2 * 352))
            mix = np.zeros(round((end - start) * 0.016), dtype='float32')
            with av.open(source['path']) as stream:
                res = av.AudioResampler(format='flt', layout='mono', rate=16000)
                stream.seek(max(0, start - 250000))
                stream.streams.video[0].thread_count = 2
                for packet in stream.demux(stream.streams.video[0], stream.streams.audio[0]):
                    if packet.pts is not None and float(packet.pts * packet.time_base) * 1000000.0 > end + 250000:
                        break
                    for frame in packet.decode():
                        if isinstance(frame, av.VideoFrame):
                            j = len(pts)
                            if j < 8 and frame.time * 1000 >= example['frames_ms'][j]:
                                sheet.paste(frame.reformat(width=198, height=352, format='rgb24').to_image(), (j % 4 * 198, j // 4 * 352))
                                pts.append(round(frame.time * 1000000.0))
                        else:
                            for z in res.resample(frame):
                                off = round((z.time - start / 1000000.0) * 16000)
                                a = z.to_ndarray().ravel()
                                lo, hi = (max(0, off), min(len(mix), off + len(a)))
                                if hi > lo:
                                    mix[lo:hi] = a[lo - off:hi - off]
            if len(pts) != 8 or pts[-1] >= end or (not mix.any()):
                raise ValueError('REDACTED_50')
            power = (mix[:len(mix) // 1600 * 1600].reshape(-1, 1600) ** 2).mean(1)
            db = np.rint(10 * np.log10(power + 1e-10)).astype(int).tolist()
            sheet.save(image, quality=91)
            item = dict(example, sampled_pts_us=pts, mix_rms_dbfs_100ms=db, sheet_sha256=hashlib.sha256(image.read_bytes()).hexdigest(), source_sha256=source['sha256'])
            meta.write_text(json.dumps(item, ensure_ascii=False), encoding='utf8')
        result.append(item)
        paths.append(image)
    return (paths, result)

def compare_reaction_mix(reference, current, ranges):
    if not current or not reaction_examples(reference):
        return []
    import numpy as np
    from scripts.aheng_edit_intent import source_audio_observations
    centres = [42650000, 44870000, 46500000, 48500000, 49800000, 58800000, 61300000, 63450000, 64900000]
    demo = source_audio_observations(reference['source']['path'], [dict(start_us=t - 750000, end_us=t + 750000) for t in centres])
    if not demo or not current.get('model') or any((current.get(k) != demo.get(k) for k in ('model', 'window_seconds'))):
        return []

    def vectors(report, times):
        snapshot = _read(report['full_observations_path'])
        if snapshot['source_identity'] != report['source_identity'] or snapshot.get('model') != report['model']:
            raise ValueError('REDACTED_51')
        result = {}
        for event in snapshot['events']:
            us = round(event['time_seconds'] * 1000000.0)
            if us not in times or event['event_id'] != 'REDACTED_52' + str(us) or (not event.get('review_clip')):
                continue
            file = Path(event['review_clip']).parent / 'embeddings' / (event['event_id'] + 'REDACTED_53')
            if not file.is_file():
                continue
            vector = np.load(file, allow_pickle=False)
            norm = np.linalg.norm(vector)
            if vector.ndim == 1 and np.isfinite(norm) and (norm > 0):
                result[us] = vector / norm
        return result
    examples = vectors(demo, centres)
    if not examples:
        return []
    indexed = {(r['start_us'] + r['end_us']) // 2: r for r in ranges}
    observed = vectors(current, indexed)
    lookup = np.asarray(list(examples.values()))
    result = []
    for t, v in observed.items():
        if v.size != lookup.shape[1]:
            continue
        sims = lookup @ v
        best = int(np.argmax(sims))
        target = list(examples)[best]
        result.append(dict(current_us=t, window=indexed[t]['kind'], reference_us=target, cosine=round(float(sims[best]), 4), window_us=1500000))
    return result

def thought_font(data):
    if data.get('reaction_version', 0) < 3 or not reaction_examples(data.get('reaction_demonstration')):
        return None
    materials = data.get('resources', {}).get('native_materials', {})
    font = next((item for item in materials.values() if item.get('kind') == 'text' and item.get('production_selectable') is not False and ((item.get('font_resource') or {}).get('id') == 'REDACTED_54')), None)
    if not font or not Path(font['font_resource']['path']).is_file():
        return None
    return font

def native_inner_thought(data, text, start, end):
    font = thought_font(data)
    if not font:
        return None
    return dict(kind='text', material_id='REDACTED_55', name='REDACTED_56', style_id='yidian_pause_44467', resource_root=font['resource_root'], font_resource=dict(font['font_resource']), text=text, node=0, start_us=start, duration_us=end - start, font_size=11.0, text_style=dict(color=[249 / 255, 220 / 255, 15 / 255], italic=True), shadow=dict(color=[0, 0, 0], alpha=0.86, diffuse=5, distance=3, angle=-45), border=dict(color=[0, 0, 0], alpha=0.76, width=5), clip_settings=dict(transform_x=0.26, transform_y=0.081), observed_source=dict(sha256=_YIDIAN_SHA, pts_us=44467000, ink_px=[511, 850, 849, 913], local_font_substitute=True))
_REVIEWED_STAGE_AUDIO = {'REDACTED_57': (0, 365625, 'REDACTED_61', 'REDACTED_62'), 'REDACTED_58': (40000, 560000, 'REDACTED_63', 'REDACTED_64'), 'REDACTED_59': (20000, 1612000, 'REDACTED_65', 'REDACTED_66'), 'REDACTED_60': (85000, 947000, 'REDACTED_67', 'REDACTED_68')}
_HEARD_CUTS = {'double_shutter': (45020000, 350000, 'REDACTED_69', 'REDACTED_70'), 'impact_room': (9970000, 900000, 'REDACTED_71', 'REDACTED_72')}

def heard_sound_identity(root, demo):
    if not demo or demo.get('source', {}).get('sha256') != _YIDIAN_SHA:
        return {}
    result = {}
    for key, (start, duration, digest, cue) in _HEARD_CUTS.items():
        path = Path(root) / 'REDACTED_73' / (key + 'REDACTED_74')
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            result['heard_' + key] = dict(reference_range_us=[start, start + duration], sha256=digest, audition=cue)
    return result

def bind_heard_sounds(root, data, sounds):
    demo = data.get('reference_edit') or data.get('reaction_demonstration')
    expected = data['heard_reference_sounds']
    current = heard_sound_identity(root, demo)
    result = dict(sounds)
    if demo and demo.get('source', {}).get('sha256') == _YIDIAN_SHA:
        result.pop('REDACTED_60', None)
    for key, row in expected.items():
        if current.get(key) != row:
            raise ValueError('REDACTED_75' + key)
        start, stop = row['reference_range_us']
        path = Path(root) / 'REDACTED_73' / (key.removeprefix('heard_') + 'REDACTED_74')
        result[key] = dict(name=row['audition'], path=str(path.resolve()), duration_us=stop - start, source_start_us=0, anchor_offset_us=0, volume=0.32, actual_listening=True, reference_range_us=[start, stop], collections=['show'], selection_guidance={'basis': 'reference_mix_and_cached_cut', 'usage': row['audition']})
    return result

def reply_sound_comparison(demo, window, candidates, rows, gaps, sounds):
    import numpy as np
    from scripts.aheng_show_comedy import _audio
    if not gaps or demo.get('source', {}).get('sha256') != _YIDIAN_SHA or window.get('source_sha256') != _YIDIAN_SHA or (not window['start_us'] < 44850000 < 45450000 < window['end_us']):
        return []

    def peaks(signal):
        high = np.diff(signal.mean(1))
        if len(high) < 480:
            return []
        energy = np.sqrt(np.mean(high[:len(high) // 240 * 240].reshape(-1, 240) ** 2, axis=1))
        rise = np.maximum(0, energy - np.median(energy) * 1.1)
        top = []
        for idx in np.argsort(-rise):
            if rise[idx] < max(1e-05, 0.45 * rise.max()):
                break
            if all((abs(idx - u) >= 13 for u in top)):
                top.append(int(idx))
                if len(top) == 2:
                    break
        return sorted((5 * i for i in top))
    example = peaks(_audio(demo['source']['path'], 44850000, 600000))
    if len(example) != 2:
        return []
    times = [44850000 + v * 1000 for v in example]
    layer = window['layers'][0]
    if not layer[0] < times[0] < times[1] < layer[1]:
        return []
    phase = (times[0] - layer[0]) / (layer[1] - layer[0])
    bank = []
    for key, r in sounds.items():
        if 'show' not in r.get('collections', []) and key not in _REVIEWED_STAGE_AUDIO:
            continue
        if r.get('anchor_offset_us', 0) or r['duration_us'] > 2000000:
            continue
        lo, duration = (r.get('source_start_us', 0), r['duration_us'])
        heard = _REVIEWED_STAGE_AUDIO.get(key)
        if heard and (lo, duration, hashlib.sha256(Path(r['path']).read_bytes()).hexdigest()) != heard[:3]:
            continue
        measured = peaks(_audio(r['path'], lo, duration))
        if measured:
            bank.append(dict(sound_id=key, attacks_ms=measured, length_us=duration, **{'audition': heard[3]} if heard else {}))
    result = []
    index = {row['id']: i for i, row in enumerate(rows)}
    for c in candidates:
        i = index[c['payoff_id']]
        if i <= index[c['start_id']]:
            continue
        prev, reply = (rows[i - 1], rows[i])
        a, b = (prev['end_us'], reply['start_us'])
        stop = min(c['source_span']['end_us'], rows[i + 1]['start_us'] if i + 1 < len(rows) else c['source_span']['end_us'])

        def bed(lo, hi):
            vals = [level for g in gaps if lo <= g['start_us'] < g['end_us'] <= hi for level in g['mix_rms_dbfs_100ms']]
            return round(float(np.median(vals)), 1) if vals else None
        before, after = (bed(a, b), bed(reply['end_us'], stop))
        if b - a < 600000 or before is None or after is None:
            continue
        choices = []
        for r in bank:
            if sounds[r['sound_id']].get('reference_range_us') not in (None, [45020000, 45370000]):
                continue
            if r['length_us'] > b - a - 120000 or len(r['attacks_ms']) != 2:
                continue
            lead, second = r['attacks_ms']
            if abs((second - lead) * 1000 - (times[1] - times[0])) > 50000:
                continue
            start = max(a + 60000, min(b - r['length_us'] - 60000, round(a + phase * (b - a)) - lead * 1000))
            choices.append(dict(**r, offset_from_previous_end_ms=round((start - a) / 1000)))
        if choices:
            matched = [r for r in choices if sounds[r['sound_id']].get('reference_range_us')]
            if matched:
                choices = matched
            result.append(dict(reference_us=times, reply=reply['id'], previous=prev['id'], waiting_mix_dbfs=before, response_mix_dbfs=after, before_reply=choices))
    return result
