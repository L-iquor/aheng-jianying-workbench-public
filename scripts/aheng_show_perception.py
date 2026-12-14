from __future__ import annotations
import copy
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
EDITORIAL_METHOD = 'REDACTED_1'

def config(root):
    return json.loads((Path(root) / 'REDACTED_2').read_text(encoding='utf-8-sig'))

def invoke(root, tool, arguments, *, dry_run=False):
    cfg = config(root)
    python = Path(cfg['python'])
    if not python.is_file():
        raise RuntimeError('REDACTED_3' + str(python))
    if not dry_run and (not os.environ.get(cfg['api_key_env'])):
        raise RuntimeError('REDACTED_4' + cfg['api_key_env'] + 'REDACTED_5')
    payload = dict(arguments, model=cfg['model'], base_url=cfg['base_url'], dry_run=dry_run)
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
    if os.environ.get(cfg['api_key_env']):
        env['AHENG_SHOW_MODEL_API_KEY'] = os.environ[cfg['api_key_env']]
    process = subprocess.run([str(python), 'REDACTED_6', str(Path(__file__).resolve()), 'REDACTED_7', tool], input=json.dumps(payload, ensure_ascii=False), capture_output=True, encoding='utf-8', env=env, timeout=cfg['timeout_seconds'])
    if process.returncode:
        raise RuntimeError('REDACTED_8' + str(process.returncode))
    blocks = json.loads(process.stdout)
    if not blocks:
        raise RuntimeError('REDACTED_9')
    return blocks

def json_response(blocks):
    text = next((b['text'] for b in blocks if b.get('type') == 'text'), '').strip()
    if text.startswith('REDACTED_10'):
        text = text.split('\n', 1)[1].rsplit('REDACTED_10', 1)[0].strip()
    return json.loads(text)

def save_service_error(path, blocks):
    from scripts.aheng_show_highlights import save
    if any((b.get('text', '').startswith('REDACTED_11') for b in blocks)):
        save(path, blocks)
        raise RuntimeError('REDACTED_12' + str(path) + 'REDACTED_13')

def _observe_qwen(run, data, candidates, *, root, caller=None):
    from scripts.aheng_show_highlights import identity, read, save
    caller = caller or (lambda tool, args: invoke(root, tool, args))
    cfg = config(root)
    result = {'input_identity': identity(data), 'candidates': [], 'events': [], 'roles': [], 'human_listened': False}
    for candidate in candidates:
        span = candidate['source_span']
        rows = [r for r in data['transcript'] if r['end_us'] > span['start_us'] and r['start_us'] < span['end_us']]
        cues = [{'id': r['id'], 'text': r['text'], 'speaker': r.get('speaker', ''), 'role': r.get('role', 'unknown'), 'start': (r['start_us'] - span['start_us']) / 1000000.0, 'end': (r['end_us'] - span['start_us']) / 1000000.0} for r in rows]
        prompt = 'REDACTED_14' + json.dumps({'cues': cues}, ensure_ascii=False)
        args = {'file_path': data['source']['path'], 'media_type': 'video', 'prompt': prompt, 'start_time': span['start_us'] / 1000000.0, 'end_time': span['end_us'] / 1000000.0, 'fps': cfg['fps'], 'max_pixels': cfg['max_pixels']}
        binding = identity({'source': data['source'], 'args': args, 'model': cfg['model'], 'endpoint': cfg['base_url'], 'revision': cfg['revision']})
        path = Path(run) / 'perception' / (binding[:24] + 'REDACTED_15')
        if path.is_file():
            record = read(path)
            if record['binding'] != binding:
                raise ValueError('REDACTED_16')
        else:
            blocks = caller('perceive_media', args)
            save_service_error(path.with_suffix('.failure.json'), blocks)
            record = {'binding': binding, 'raw': blocks}
            save(path, record)
        raw = json_response(record['raw'])
        allowed = {r['id'] for r in rows}
        roles = []
        for role in raw['roles']:
            if role['anchor_id'] not in allowed or role['role'] not in {'performer', 'partner', 'audience', 'unknown'}:
                raise ValueError('REDACTED_17')
            roles.append({**role, 'basis': 'model_av_observation'})
        events = []
        for i, event in enumerate(raw['events']):
            a, b = (float(event['start']), float(event['end']))
            if event['anchor_id'] not in allowed or not math.isfinite(a + b) or (not 0 <= a < b <= (span['end_us'] - span['start_us']) / 1000000.0) or (event['kind'] not in {'reaction', 'laughter', 'cheer', 'pause', 'gesture', 'reversal'}):
                raise ValueError('REDACTED_18')
            events.append({'id': f"{candidate['id']}REDACTED_19{i + 1:03d}", **event, 'start_us': span['start_us'] + round(a * 1000000.0), 'end_us': span['start_us'] + round(b * 1000000.0), 'timing_basis': 'model_av_estimate', 'sampling_fps': cfg['fps']})
        result['candidates'].append({'id': candidate['id'], 'summary': raw['summary'], 'events': events, 'roles': roles, 'binding': binding})
        result['events'].extend(events)
        result['roles'].extend(roles)
    save(Path(run) / 'perception.json', result)
    return result

def _bounded_samples(rows, candidate, limit=16, *, reaction_turns=False, observe_waits=False, turn_edges=False):
    span = candidate['source_span']
    payoff = next((row for row in rows if row['id'] == candidate['payoff_id']))
    priority = [payoff['start_us'], (payoff['start_us'] + payoff['end_us']) // 2, payoff['end_us']]
    priority += [payoff['end_us'] + delta for delta in (250000, 750000, 1500000, 2500000)]
    if reaction_turns:
        i = rows.index(payoff)
        if i and payoff['start_us'] - rows[i - 1]['end_us'] >= 180000:
            priority.append((rows[i - 1]['end_us'] + payoff['start_us']) // 2)
        priority.extend([payoff['start_us'] + 220000, payoff['end_us'] - 200000])
    if observe_waits and reaction_turns:
        gaps = []
        cursor = span['start_us']
        for row in rows:
            if row['start_us'] - cursor >= 1500000:
                gaps.append((cursor, row['start_us']))
            cursor = max(cursor, row['end_us'])
        if span['end_us'] - cursor >= 1500000:
            gaps.append((cursor, span['end_us']))
        if gaps:
            priority = [payoff['start_us'], priority[1], payoff['end_us'], span['start_us'] + 100000, span['end_us'] - 100000]
            if i:
                priority.append((rows[i - 1]['start_us'] + rows[i - 1]['end_us']) // 2)
            if i and payoff['start_us'] - rows[i - 1]['end_us'] >= 180000:
                priority.append((rows[i - 1]['end_us'] + payoff['start_us']) // 2)
            longest = max(gaps, key=lambda g: g[1] - g[0])
            preceding = [r for r in rows if r['end_us'] <= longest[0]]
            if preceding:
                before = preceding[-1]
                priority.append((before['start_us'] + before['end_us']) // 2)
            for _ in range(min(7, limit // 2)):
                a, b = max(gaps, key=lambda g: g[1] - g[0])
                if b - a < 1400000:
                    break
                gaps.remove((a, b))
                mid = (a + b) // 2
                priority.append(mid)
                gaps.extend([(a, mid), (mid, b)])
            priority.append(payoff['end_us'] + 250000)
    if turn_edges and reaction_turns:
        transition = [payoff['start_us'], (payoff['start_us'] + payoff['end_us']) // 2, payoff['end_us'], span['start_us'] + 100000]
        if i:
            previous = rows[i - 1]
            transition.append(previous['end_us'] - 100000)
            wait = payoff['start_us'] - previous['end_us']
            if wait >= 450000:
                transition.append(payoff['start_us'] - min(450000, wait // 3))
        transition.append(min(span['end_us'] - 100000, payoff['end_us'] + 450000))
        if observe_waits and gaps:
            duplicated = {span['end_us'] - 100000}
            if i:
                duplicated.add((previous['start_us'] + previous['end_us']) // 2)
            priority = [t for t in priority if t not in duplicated]
        priority = transition + priority
    if turn_edges and reaction_turns and observe_waits:
        short = []
        for earlier, later in zip(rows, rows[1:]):
            left = max(span['start_us'], earlier['end_us'])
            right = min(span['end_us'], later['start_us'])
            if 600000 <= right - left < 1500000 and (not any((left < t < right for t in priority))):
                short.append((right - left, (left + right) // 2))
        if short:
            priority.extend((mid for _, mid in sorted(short, reverse=True)[:2]))
    mids = [(row['start_us'] + row['end_us']) // 2 for row in rows]
    if len(mids) > 9:
        mids = [mids[round(i * (len(mids) - 1) / 8)] for i in range(9)]
    selected = []
    last_decodable_us = max(span['start_us'], span['end_us'] - 100000)
    for at in priority + mids + [span['start_us'] + 100000, span['end_us'] - 100000]:
        at = min(last_decodable_us, max(span['start_us'], at))
        if all((abs(at - old) >= 80000 for old in selected)):
            selected.append(at)
        if len(selected) == limit:
            break
    return sorted(selected)

def _scouted_turns(rows, candidate, times):
    if len(times) < 12 or not rows or candidate['source_span']['end_us'] - candidate['source_span']['start_us'] < 30000000:
        return (times, {})

    def clean(text):
        return ''.join((ch for ch in text if ch.isalnum())).lower()
    chars = []
    owners = []
    for i, r in enumerate(rows):
        word = clean(r['text'])
        chars.append(word)
        owners.extend([i] * len(word))
    speech = ''.join(chars)
    p = next((i for i, r in enumerate(rows) if r['id'] == candidate.get('payoff_id')), None)
    if p is None:
        return (times, {})
    seen = set()
    options = []
    for beat in candidate.get('on_camera_beats', []):
        quotes = re.findall('REDACTED_20', beat)
        for quote in ([quotes[0] + quotes[1]] if len(quotes) > 1 and quotes[0] == quotes[1] else []) + quotes:
            word = clean(quote)
            if len(word) < 2 or speech.count(word) != 1:
                continue
            left = speech.index(word)
            a, b = (owners[left], owners[left + len(word) - 1])
            if a <= p <= b or b in seen:
                continue
            seen.add(b)
            points = []
            for j in range(a, b + 1):
                end = rows[j]['end_us']
                stop = rows[j + 1]['start_us'] if j + 1 < len(rows) else candidate['source_span']['end_us']
                if stop - end >= 650000:
                    points.append((stop - end, j, end, stop))
            if points:
                gap, j, end, stop = max(points)
                options.append((gap, end, j, stop, quote))
                break
    if len(options) < 2:
        return (times, {})
    t0, t1 = (candidate['source_span']['start_us'], candidate['source_span']['end_us'] - 100000)
    finish = rows[p]['end_us']
    picked = []
    authors = {}

    def add(t, j):
        t = min(t1, max(t0, t))
        if len(picked) < len(times) and all((abs(t - z) >= 80000 for z in picked)):
            picked.append(t)
            authors[t] = rows[j]['id']
    for t in (rows[p]['start_us'], finish, finish + 350000, finish + 1200000):
        add(t, p)
    selected = []
    while options and len(picked) + 2 <= len(times):
        row = max(options, key=lambda v: min((abs(v[1] - x) for x in picked)))
        options.remove(row)
        gap, end, j, stop, _ = row
        if min((abs(end - x) for x in picked)) < 1500000:
            continue
        add(max(rows[j]['start_us'], end - 180000), j)
        add(end + min(500000, gap // 2), j)
        selected.append(row)
    for gap, end, j, stop, _ in sorted(selected, reverse=True):
        add(min(stop - 100000, end + 1550000), j)
    for t in sorted(times, key=lambda z: -min((abs(z - x) for x in picked))):
        j = min(range(len(rows)), key=lambda n: abs(rows[n]['end_us'] - t))
        add(t, j)
    if len(picked) != len(times):
        return (times, {})
    return (sorted(picked), authors)

def _low_audio_events(source, candidate, sequence):
    span = candidate['source_span']
    process = subprocess.run(['ffmpeg', 'REDACTED_21', 'REDACTED_22', 'REDACTED_23', str(span['start_us'] / 1000000.0), 'REDACTED_24', source['path'], 'REDACTED_25', str((span['end_us'] - span['start_us']) / 1000000.0), 'REDACTED_26', 'REDACTED_27', 'REDACTED_28', 'REDACTED_29', 'null', '-'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if process.returncode:
        raise RuntimeError('REDACTED_30')
    starts = [float(v) for v in re.findall('REDACTED_31', process.stderr)]
    ends = [float(v) for v in re.findall('REDACTED_32', process.stderr)]
    events = []
    for a, b in zip(starts, ends):
        if b <= a:
            continue
        events.append({'id': f"{candidate['id']}REDACTED_33{sequence + len(events):03d}", 'anchor_id': candidate['payoff_id'], 'kind': 'low_audio', 'start_us': span['start_us'] + round(a * 1000000.0), 'end_us': span['start_us'] + round(b * 1000000.0), 'description': 'REDACTED_34', 'timing_basis': 'REDACTED_35'})
    return events

def _turn_detail(folder, key, times, payoff, cid):
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw
    from scripts.edit_plan_preflight import _face_detector_payload, _large_faces
    indices = [i for i, t in enumerate(times) if 0 < payoff - t <= 3500000][-4:]
    if len(indices) < 4 or times[indices[-1]] - times[indices[0]] < 700000:
        return None
    model, _ = _face_detector_payload()
    detector = cv2.FaceDetectorYN.create('onnx', np.frombuffer(model, dtype=np.uint8), np.empty(0, dtype=np.uint8), (216, 384), 0.78, 0.3, 200)
    views = []
    centers = []
    for i in indices:
        path = folder / f'{key}-{i:02d}REDACTED_36'
        if not path.is_file():
            return None
        with Image.open(path) as image:
            rgb = image.convert('RGB')
        faces = _large_faces(np.asarray(rgb)[:, :, ::-1].copy(), detector, minimum_area_fraction=0.0015)
        if len(faces) > 1:
            return None
        if faces:
            x, y, w, h = faces[0]
            centers.append((x + w / 2, y + h / 2))
        views.append(rgb)
    if len(centers) < 3:
        return None
    width, height = views[0].size
    cx, cy = np.median(centers, axis=0)
    w, h = (round(0.82 * width), round(0.5 * height))
    left = min(max(0, round(cx - w / 2)), width - w)
    top = min(max(0, round(cy - 0.38 * h)), height - h)
    if any((not (left < x < left + w and top < y < top + h) for x, y in centers)):
        return None
    box = (left, top, left + w, top + h)
    sheet = Image.new('RGB', (w * 4, h + 28))
    draw = ImageDraw.Draw(sheet)
    for j, (image, i) in enumerate(zip(views, indices)):
        sheet.paste(image.crop(box), (j * w, 28))
        draw.text((j * w + 3, 6), f'{cid}REDACTED_37{i + 1:03d} {times[i] / 1000000.0:.3f}s', fill='white')
    dest = folder / 'turns'
    dest.mkdir(exist_ok=True)
    path = dest / (key + '-detail.jpg')
    sheet.save(path, quality=94)
    return dict(image=str(path), candidate_id=cid, indices=indices, requested_us=[times[i] for i in indices], crop_px=box, source_size=[width, height], purpose='REDACTED_38')

def _codex_evidence(run, data, candidates):
    from PIL import Image, ImageDraw
    from scripts.aheng_show_highlights import identity, save
    folder = Path(run) / 'perception'
    folder.mkdir(parents=True, exist_ok=True)
    result = {'backend': 'codex_evidence', 'input_identity': identity(data), 'candidates': [], 'events': [], 'roles': [], 'images': [], 'visual_samples': [], 'human_listened': False, 'joint_av_model': False}
    for candidate in candidates:
        span = candidate['source_span']
        rows = [r for r in data['transcript'] if r['end_us'] > span['start_us'] and r['start_us'] < span['end_us']]
        times = _bounded_samples(rows, candidate, reaction_turns=data.get('packaging_version', 1) >= 10, observe_waits=data.get('reaction_version', 0) >= 2, turn_edges=data.get('reaction_version', 0) >= 3)
        turn_ids = {}
        if data.get('timing_comparison', {}).get('scouted_turns'):
            times, turn_ids = _scouted_turns(rows, candidate, times)
        if data.get('timing_comparison'):
            import hashlib
            from scripts.aheng_show_timing import align_views
            link = data['timing_comparison']
            raw = Path(link['weights']['path']).read_bytes()
            if hashlib.sha256(raw).hexdigest() != link['sha256']:
                raise ValueError('REDACTED_39')
            times, moves = align_views(data['source']['path'], rows, span, times, json.loads(raw), reply_id=candidate['payoff_id'] if link.get('follow_gesture') else None)
            result.setdefault('timing_comparison', []).append(dict(candidate_id=candidate['id'], sha256=link['sha256'], moves=moves))
        key = identity({'source': data['source'], 'candidate': candidate, 'times': times})[:24]
        media = data.get('media', {})
        portrait = data.get('reaction_version', 0) >= 3 and media.get('height', 0) > media.get('width', 0) > 0
        tile_w, tile_h = (216, 384) if portrait else (384, 216)
        if portrait:
            key = identity([key, tile_w, tile_h])[:24]
        contact = folder / (key + '-continuous.jpg')
        events = []
        labels = []
        if not contact.is_file():
            sheet = Image.new('RGB', (4 * tile_w, math.ceil(len(times) / 4) * (tile_h + 44) if portrait else 1040), 'REDACTED_40')
            draw = ImageDraw.Draw(sheet)
            for i, at in enumerate(times):
                event_id = f"{candidate['id']}REDACTED_37{i + 1:03d}"
                x, y = (i % 4 * tile_w, i // 4 * (tile_h + 44))
                frame_path = folder / f'{key}-{i:02d}REDACTED_36'
                subprocess.run(['ffmpeg', 'REDACTED_41', 'error', 'REDACTED_23', str(at / 1000000.0), 'REDACTED_24', data['source']['path'], 'REDACTED_42', '1', 'REDACTED_43', f'REDACTED_44{tile_w}:{tile_h}REDACTED_45', 'REDACTED_46', str(frame_path)], check=True, capture_output=True)
                with Image.open(frame_path) as frame:
                    sheet.paste(frame, (x + (tile_w - frame.width) // 2, y + 32))
                draw.text((x + 8, y + 8), f'{event_id}  {at / 1000000.0:.3f}s', fill='white')
            sheet.save(contact, quality=90)
        for i, at in enumerate(times):
            event_id = f"{candidate['id']}REDACTED_37{i + 1:03d}"
            event = {'id': event_id, 'anchor_id': candidate['payoff_id'], 'kind': 'visual_anchor', 'start_us': max(span['start_us'], at - 40000), 'end_us': min(span['end_us'], at + 40000), 'description': 'REDACTED_47', 'timing_basis': 'ffmpeg_source_frame'}
            if event['end_us'] <= event['start_us']:
                event['end_us'] = min(span['end_us'], event['start_us'] + 1)
            if turn_ids:
                nearest = min(turn_ids, key=lambda old: abs(old - at))
                if abs(nearest - at) <= 350000:
                    event['anchor_id'] = turn_ids[nearest]
            events.append(event)
            labels.append({'event_id': event_id, 'main_us': at})
        events.extend(_low_audio_events(data['source'], candidate, len(events) + 1))
        result['candidates'].append({'id': candidate['id'], 'summary': 'REDACTED_48', 'events': events, 'roles': [], 'binding': key})
        result['events'].extend(events)
        result['images'].append(str(contact))
        result['visual_samples'].append({'candidate_id': candidate['id'], 'image': str(contact), 'samples': labels, 'limitation': 'REDACTED_49'})
        if portrait and data.get('timing_comparison'):
            payoff = next((r['start_us'] for r in rows if r['id'] == candidate['payoff_id']))
            detail = _turn_detail(folder, key, times, payoff, candidate['id'])
            if detail:
                result['images'].append(detail['image'])
                result['visual_samples'].append(detail)
    save(Path(run) / 'perception.json', result)
    return result

def observe(run, data, candidates, *, root, caller=None):
    cfg = config(root)
    if cfg.get('backend', 'qwen_omni') == 'codex_evidence' and caller is None:
        return _codex_evidence(run, data, candidates)
    return _observe_qwen(run, data, candidates, root=root, caller=caller)

def apply_roles(rows, observation):
    rows = copy.deepcopy(rows)
    for row in rows:
        options = {r['role'] for r in observation['roles'] if r['anchor_id'] == row['id'] and r['role'] != 'unknown' and r['evidence'].strip()}
        if row.get('role', 'unknown') == 'unknown' and len(options) == 1:
            row['role'] = options.pop()
            row['role_basis'] = 'model_av_observation_not_human_confirmation'
    return rows

def extend_schema(schema):
    schema = copy.deepcopy(schema)
    fields = schema['properties']['clips']['items']['properties']
    timing_fields = {'start_id': {'type': 'string'}, 'end_id': {'type': 'string'}, 'start_edge': {'type': 'string', 'enum': ['start', 'end']}, 'end_edge': {'type': 'string', 'enum': ['start', 'end']}, 'start_offset_ms': {'type': 'integer'}, 'end_offset_ms': {'type': 'integer'}}
    timing = {'type': 'object', 'properties': timing_fields, 'required': list(timing_fields), 'REDACTED_50': False}
    for key in ('effects', 'stickers', 'native_effects', 'cached_materials', 'shots', 'music', 'reactions'):
        if key not in fields:
            continue
        item = fields[key]['items']
        item['properties']['timing'] = copy.deepcopy(timing)
        item['required'].append('timing')
    fields['effects']['items']['properties']['kind']['enum'] += ['inner_thought', 'reaction_text']
    fields['stickers']['items']['properties']['kind']['enum'] += ['coins', 'reaction_text']
    fields['stickers']['items']['properties']['text'] = {'type': 'string'}
    fields['stickers']['items']['required'].append('text')
    return schema

def interval(item, fallback, anchors, events, span):
    timing = item.get('timing')
    if not timing or (not timing['start_id'] and (not timing['end_id'])):
        if timing and (timing['start_offset_ms'] or timing['end_offset_ms']):
            raise ValueError('REDACTED_51')
        return fallback
    catalog = {r['id']: r for r in events}
    catalog.update({key: {'start_us': row['start_us'] + span['start_us'], 'end_us': row['end_us'] + span['start_us']} for key, row in anchors.items()})
    start, end = (catalog[timing[key + '_id']][timing[key + '_edge'] + '_us'] + timing[key + '_offset_ms'] * 1000 - span['start_us'] for key in ('start', 'end'))
    if not 0 <= start < end <= span['end_us'] - span['start_us']:
        raise ValueError('REDACTED_52')
    return (start, end)

def doctor(root):
    cfg = config(root)
    if cfg.get('backend') == 'codex_evidence':
        from scripts.aheng_copy_authoring import resolve_codex_executable
        return {'status': 'ready', 'backend': 'codex_evidence', 'codex': str(resolve_codex_executable()), 'ffmpeg': shutil.which('ffmpeg'), 'credential_present': True, 'credential_env': None, 'live_av_verified': False, 'joint_av_model': False, 'optional_qwen_credential_present': bool(os.environ.get(cfg['api_key_env'])), 'scope': 'show_highlights_only'}
    preview = invoke(root, 'perceive_media', {'file_path': 'installation-check.mp4', 'media_type': 'video', 'prompt': 'REDACTED_53', 'start_time': 0, 'end_time': 1, 'fps': cfg['fps'], 'max_pixels': cfg['max_pixels']}, dry_run=True)
    ready = bool(os.environ.get(cfg['api_key_env']))
    return {'status': 'configured_not_live_verified' if ready else 'installed_credentials_missing', 'runtime': cfg['python'], 'upstream': cfg['upstream'], 'revision': cfg['revision'], 'model': cfg['model'], 'credential_present': ready, 'credential_env': cfg['api_key_env'], 'upstream_dry_run': json_response(preview), 'live_av_verified': False, 'scope': 'show_highlights_only'}

def transcribe(root, media, output, *, language=None):
    from scripts.aheng_show_highlights import file_identity, identity, probe, read, save, load_transcript
    media, output = (Path(media).resolve(strict=True), Path(output).resolve())
    source = file_identity(media)
    metadata = probe(media)
    cfg = config(root)
    backend = cfg.get('backend', 'qwen_omni')
    binding = identity({'source': source, 'language': language, 'model': cfg.get('local_asr_model') if backend == 'codex_evidence' else cfg['model'], 'backend': backend, 'chunk_context_us': 8000000, 'base_url': cfg['base_url'], 'revision': cfg['revision']})
    if output.is_file():
        previous = read(output)
        if previous.get('binding') != binding:
            raise ValueError('REDACTED_54')
        load_transcript(output, metadata['duration_us'])
        return {'status': 'reused', 'transcript': str(output), 'human_verified': False}
    if backend == 'codex_evidence':
        from scripts.aheng_smart_edit import get_local_timing_model
        model_name = cfg.get('local_asr_model', 'medium')
        model = get_local_timing_model(model_name)
        stream, info = model.transcribe(str(media), language=language, beam_size=5, vad_filter=True, word_timestamps=False, condition_on_previous_text=True)
        segments = [{'start': float(row.start), 'end': float(row.end), 'text': row.text.strip(), 'speaker': '', 'role': 'unknown', 'timing_precision': 'segment', 'timing_basis': 'local_faster_whisper_segment'} for row in stream if row.text.strip() and row.end > row.start]
        if not segments:
            raise ValueError('REDACTED_55')
        if file_identity(media) != source:
            raise ValueError('REDACTED_56')
        save(output, {'binding': binding, 'source': source, 'segments': segments, 'human_verified': False, 'language': info.language, 'speaker_identity_scope': 'not_diarized_role_unknown'})
        load_transcript(output, metadata['duration_us'])
        return {'status': 'transcribed', 'transcript': str(output), 'segments': len(segments), 'human_verified': False, 'backend': 'local_faster_whisper', 'speaker_diarized': False}
    if not os.environ.get(cfg['api_key_env']):
        raise RuntimeError('REDACTED_57' + cfg['api_key_env'] + 'REDACTED_58')
    cache = output.parent / ('REDACTED_59' + binding[:20])
    cache.mkdir(parents=True, exist_ok=True)
    segments = []
    for n, start in enumerate(range(0, metadata['duration_us'], 180000000)):
        core_end = min(start + 180000000, metadata['duration_us'])
        left, end = (max(0, start - 8000000), min(core_end + 8000000, metadata['duration_us']))
        raw_path = cache / f'{n:04d}REDACTED_15'
        if raw_path.is_file():
            raw = read(raw_path)
        else:
            clip = cache / f'{n:04d}REDACTED_60'
            if not clip.is_file():
                subprocess.run(['ffmpeg', 'REDACTED_41', 'error', 'REDACTED_23', str(left / 1000000.0), 'REDACTED_24', str(media), 'REDACTED_25', str((end - left) / 1000000.0), 'REDACTED_26', 'REDACTED_61', '1', 'REDACTED_62', '16000', str(clip)], check=True)
            args = {'file_path': str(clip), 'media_type': 'audio', 'format': 'json'}
            if language:
                args['language'] = language
            raw = invoke(root, 'omni_multi_speaker_asr', args)
            save_service_error(cache / f'{n:04d}.failure.json', raw)
            save(raw_path, raw)
        result = json_response(raw)
        if any((b.get('text', '').startswith('REDACTED_63') for b in raw[1:])):
            raise ValueError('REDACTED_64')
        for segment in result['segments']:
            a, b = (float(segment['start']), float(segment['end']))
            if not math.isfinite(a + b) or not 0 <= a < b <= (end - left) / 1000000.0:
                raise ValueError('REDACTED_65')
            if not start <= left + (a + b) / 2 * 1000000.0 < core_end:
                continue
            segments.append({'start': left / 1000000.0 + a, 'end': left / 1000000.0 + b, 'text': segment['text'], 'speaker': f"W{n:04d}:{segment['speaker']}", 'role': 'unknown', 'timing_precision': 'segment', 'timing_basis': 'model_asr_estimate'})
    segments.sort(key=lambda row: row['start'])
    if file_identity(media) != source:
        raise ValueError('REDACTED_66')
    save(output, {'binding': binding, 'source': source, 'segments': segments, 'human_verified': False, 'speaker_identity_scope': 'chunk_local_not_cross_chunk_verified'})
    load_transcript(output, metadata['duration_us'])
    return {'status': 'transcribed', 'transcript': str(output), 'segments': len(segments), 'human_verified': False}

def worker(tool):
    if tool not in {'perceive_media', 'omni_multi_speaker_asr'}:
        raise ValueError('REDACTED_67')
    from importlib import import_module
    module = import_module('REDACTED_68' + tool)
    arguments = json.load(sys.stdin)
    if not arguments.get('dry_run') and os.environ.get('AHENG_SHOW_MODEL_API_KEY'):
        arguments['api_key'] = os.environ['AHENG_SHOW_MODEL_API_KEY']
    module.TOOL['args'].model_validate(arguments)
    print(json.dumps(module.handle(arguments), ensure_ascii=False))
if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'REDACTED_7':
        worker(sys.argv[2])
    else:
        raise SystemExit('REDACTED_69')

def reaction_audio_ranges(rows, candidates):
    by_id = {row['id']: i for i, row in enumerate(rows)}
    spans = {}
    for candidate in candidates:
        left = by_id[candidate['start_id']]
        right = by_id[candidate['end_id']]
        section = candidate['source_span']
        end = section['end_us']
        cursor = section['start_us']
        for row in rows[left:right + 1]:
            start = max(row['start_us'], section['start_us'])
            if start - cursor >= 180000:
                spans[cursor, start] = 'between_turns'
            finish = min(row['end_us'], end)
            if finish > start:
                spans[start, finish] = 'speech'
            cursor = max(cursor, finish)
        if end - cursor >= 180000:
            spans[cursor, end] = 'after_response'
    result = []
    for (a, b), kind in sorted(spans.items()):
        n = 1 if kind == 'speech' else (b - a + 1499999) // 1500000
        for k in range(n):
            result.append(dict(start_us=a + (b - a) * k // n, end_us=a + (b - a) * (k + 1) // n, kind=kind))
    return result

def reaction_mix_clock(current, ranges):
    import wave
    import hashlib
    import numpy as np
    if not current or not current.get('full_observations_path'):
        return []
    snapshot = json.loads(Path(current['full_observations_path']).read_bytes())
    if snapshot['source_identity'] != current['source_identity'] or snapshot.get('model') != current.get('model'):
        raise ValueError('REDACTED_70')
    source = snapshot['input_audio']
    path = Path(source['path'])
    with path.open('rb') as handle:
        if hashlib.file_digest(handle, 'sha256').hexdigest() != source['sha256']:
            raise ValueError('REDACTED_71')
        handle.seek(0)
        events = {round(e['time_seconds'] * 1000000.0): e for e in snapshot['events']}
        result = []
        with wave.open(handle, 'rb') as stream:
            if stream.getsampwidth() != 2 or stream.getnchannels() != 1:
                return []
            rate = stream.getframerate()
            for window in ranges:
                if window['kind'] == 'speech':
                    continue
                a, b = (window['start_us'], window['end_us'])
                mid = (a + b) // 2
                event = events.get(mid)
                if not event or event['event_id'] != 'REDACTED_72' + str(mid):
                    continue
                start = round(a * rate / 1000000.0)
                if start >= stream.getnframes():
                    continue
                stream.setpos(start)
                data = stream.readframes(round(b * rate / 1000000.0) - start)
                signal = np.frombuffer(data, dtype='REDACTED_73').astype(float) / 32768
                hop = max(1, round(rate * 0.1))
                levels = [round(10 * math.log10(float(np.mean(signal[i:i + hop] ** 2)) + 1e-10)) for i in range(0, len(signal), hop)]
                if levels:
                    result.append(dict(start_us=a, end_us=min(b, round((start + len(signal)) * 1000000.0 / rate)), mix_rms_dbfs_100ms=levels, center_us=mid, tentative_1p5s={v['class']: round(v['score'], 3) for v in event.get('raw_top5', []) if v['class'] in ('speech', 'laughter', 'applause')}))
    return result
