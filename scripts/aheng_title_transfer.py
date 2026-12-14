from pathlib import Path
import re, json, hashlib, subprocess
import numpy as np

def observe(path, at, span, voice, offset, voice_len, levels=None):
    import av
    with av.open(str(path)) as c:
        s = c.streams.video[0]
        s.thread_count = 1
        c.seek(max(0, at - 160000))
        frames = []
        pts = []
        for f in c.decode(video=0):
            t = round(f.time * 1000000.0)
            if t < at:
                continue
            if t >= at + span:
                break
            if pts and t - pts[-1] < 60000:
                continue
            a = f.reformat(width=40, height=40, format='rgb24').to_ndarray()
            a = np.rot90(a, f.rotation // 90)
            frames.append(a[21:33, 3:37].astype('f') / 255.0)
            pts.append(t)
            if len(pts) == 7:
                break
    if not frames:
        return None
    wave = np.frombuffer(subprocess.check_output(['ffmpeg', 'REDACTED_1', 'REDACTED_2', 'error', 'REDACTED_3', str(offset / 1000000.0), 'REDACTED_4', str(voice), 'REDACTED_5', str(min(voice_len, 480000) / 1000000.0), 'REDACTED_6', 'REDACTED_7', '1', 'REDACTED_8', '1', 'REDACTED_9', '16000', 'REDACTED_10', 'f32le', '-'], timeout=25), 'REDACTED_11')
    n = len(wave) // 320
    if n < 2:
        return None
    if levels is not None and len(wave) >= 2000:
        levels['speech_rms'] = float(np.sqrt(np.mean(wave[:4480] ** 2)))
    w = wave[:n * 320].reshape(n, 320)
    amp = np.sqrt((w * w).mean(1))
    freq = np.abs(np.fft.rfft(w * np.hanning(320), axis=1)).mean(0)
    spec = np.array([v.sum() for v in np.split(freq, [6, 16, 36, 72])])
    frames = np.stack(frames)
    level = frames.mean(3)
    motion = np.abs(np.diff(level, axis=0)).mean() if len(frames) > 1 else 0.0
    features = np.r_[level.mean(), level.std(), motion, np.abs(np.diff(level, axis=2)).mean(), frames[:, :, :, 0].mean() - frames[:, :, :, 2].mean(), np.quantile(amp, 0.8) / (amp.max() + 1e-05), np.abs(np.diff(amp)).mean() / (amp.max() + 1e-05), spec / (spec.sum() + 1e-05)]
    return (features.tolist(), pts, len(wave))

def features(text, duration, av):
    num = 'REDACTED_12'
    values = [bool(re.search(p, text)) for p in (num, num + 'REDACTED_13', num + 'REDACTED_14', 'REDACTED_15', 'REDACTED_16', 'REDACTED_17', 'REDACTED_18', 'REDACTED_19')]
    values[1] = values[1] or bool(re.fullmatch('REDACTED_20', text))
    return np.r_[values, min(10, len(text)) * 0.1, min(duration / 1500000, 1), av]

def take(plan, item):
    j = item['node']
    offset = item['offset_us']
    seg = plan['audio_program']['segments'][j]
    voice = plan['nodes'][j]['voice']
    start = seg['timeline_start_us'] + offset
    shot = next((v for v in plan['visual_program']['spans'] if v['timeline_start_us'] <= start < v['timeline_end_us']), None)
    if not shot or voice.get('mode') not in ('original', 'tts'):
        return
    path = shot['source_path']
    audio = voice['path']
    rate = (shot['source_end_us'] - shot['source_start_us']) / (shot['timeline_end_us'] - shot['timeline_start_us'])
    at = shot['source_start_us'] + round((start - shot['timeline_start_us']) * rate)
    length = min(shot['source_end_us'] - at, round(item['duration_us'] * rate), 600000)
    spoken = round(offset * voice.get('playback_rate', 1))
    limit = round(min(item['duration_us'], seg['timeline_end_us'] - start) * voice.get('playback_rate', 1))
    if voice.get('source_ranges'):
        for r in voice['source_ranges']:
            size = r['source_end_us'] - r['source_start_us']
            if spoken < size:
                limit = min(limit, size - spoken)
                spoken += r['source_start_us']
                break
            spoken -= size
        else:
            return
    else:
        spoken += voice.get('source_start_us', 0)
    if min(length, limit) < 80000 or not all((Path(f).is_file() for f in (path, audio))):
        return
    levels = {}
    obs = observe(path, at, length, audio, spoken, limit, levels)
    if obs:
        av, pts, samples = obs
        return (features(item['text'], item['duration_us'], av), dict(shot=shot['visual_span_id'], frames_us=pts, voice_source_us=spoken, samples=samples, start_us=start, **levels))

def predict(model, x):
    z = (x - model['mean']) / model['std']
    z[8:10] *= 0.1
    z[10:] *= 0.18
    z = np.clip(z, -4, 4)
    y = np.asarray(model['y'])
    target = z @ model['w'] + y.mean(0)
    scores = np.sum((target - y) ** 2, axis=1) + 0.06 * np.sum((z - model['x']) ** 2, axis=1)
    for j, ref in enumerate(model['samples']):
        context = ref['context']
        if context[1] and (not x[1]) or (context[4] and (not x[4])) or (context[5] and (not x[5])):
            scores[j] = np.inf
        if re.fullmatch('REDACTED_21', ref['text']) and (not x[1]):
            scores[j] = np.inf
        if context[3] and (not x[3]):
            scores[j] = np.inf
        if context[7] and (not x[7]):
            scores[j] = np.inf
        if not np.any(np.asarray(context)[1:] * x[1:8]):
            scores[j] = np.inf
    if not np.isfinite(scores).any():
        return (None, target)
    return (model['samples'][int(np.argmin(scores))], target)

def compose(text, example, target, font):
    white = [1, 0.99, 0.93]
    gold = [1, 0.81, 0.32]
    brown = [0.18, 0.075, 0.024]
    navy = [0.055, 0.12, 0.26]
    a, b, edge = [(gold, white, brown), (gold, white, navy), ([1, 0.66, 0.24], white, brown), (white, gold, navy)][example['palette']]
    n = len(text)
    split = round(n * example['split'] / len(example['text']))
    match = re.match('REDACTED_22', text)
    if match:
        split = match.end()
        if split < n and text[split] in 'REDACTED_23':
            split += 1
    elif 0 < split < n and n > 2:
        split = max(1, min(n - 1, split))
    ratio = example['ratio']
    if match and split < n:
        ratio = min(ratio, 0.84)
    if split == 0:
        ratio = 1
    return dict(reference=example['reference'], font_resource=font, ink=a, second=b, edge=edge, split=split, ratio=ratio, size=26 if n < 5 else 23, outline=29 if example['palette'] in (1, 3) else 20, initial=round(float(np.clip(0.75 * example['initial'] + 0.25 * target[10], 0.62, 0.98)), 4), crest=round(float(np.clip(0.75 * example['crest'] + 0.25 * target[11], 1, 1.09)), 4), tilt=example['tilt'])

def _menu_hit(plan, item, x, model, trace, used, items):
    text = item['text']
    node = plan['nodes'][item['node']]
    if not x[4] or any((x[i] for i in (1, 3, 5, 7))) or text not in node.get('text', ''):
        return
    if not re.search('REDACTED_24', text):
        return
    pk = plan['packaging']
    path = pk.get('material_catalog', {}).get('path')
    if not path or not Path(path).is_file() or item['duration_us'] < 450000:
        return
    t = trace['start_us']
    for row in pk.get('sfx', []) + [a['sound'] for a in pk.get('sentence_accents', {}).get('rows', [])]:
        start = row.get('start_us')
        if start is None:
            if 'node' not in row:
                return
            start = plan['audio_program']['segments'][row['node']]['timeline_start_us'] + row.get('offset_us', 0)
        if start < t + 450000 and start + row['duration_us'] > t - 80000:
            return
    if any((abs(t - at) < 1200000 for at, _ in used)):
        return
    z = np.clip(((x - model['mean']) / model['std'])[10:] * 0.18, -4, 4)
    options = []
    for j, example in enumerate(model['samples']):
        h = example.get('hit')
        if not h or any((mid == h['material_id'] and abs(t - at) < 5000000 for at, mid in used)):
            continue
        ingredients = set(example['text']) - set('REDACTED_25')
        shared = len(set(text) & ingredients)
        if not shared and any((other['node'] == item['node'] and 0 < other['offset_us'] - item['offset_us'] < 5000000 and set(other['text']) & ingredients for other in items)):
            continue
        diff = z - np.asarray(model['x'][j][10:])
        options.append((float(np.mean(diff ** 2)) - shared, j))
    if not options:
        return
    example = model['samples'][min(options)[1]]
    h = example['hit']
    catalog = json.loads(Path(path).read_bytes())
    if catalog['catalog_id'] != pk['material_catalog']['catalog_id']:
        return
    asset = next((v for v in catalog['sound_effects'].values() if v['material_id'] == h['material_id']), None)
    if not asset or not asset.get('selectable_by_exact_id') or asset.get('availability') != 'executable_local_file':
        return
    f = Path(asset['path'])
    if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != h['sha256']:
        return
    if h['source_start_us'] + h['duration_us'] > asset['measurement']['decoded_duration_us']:
        return
    voice = node['voice']
    if voice.get('playback_rate', 1) <= 0:
        return
    level = trace.get('speech_rms', 0) * voice.get('volume', 1.0)
    if not np.isfinite(level) or level < 0.005:
        return
    sound = {k: h[k] for k in ('material_id', 'source_start_us', 'peak_us', 'duration_us')}
    sound['volume'] = round(min(0.18 / h['maximum'], 0.31 * level / h['rms'], 1.0), 6)
    trace['hit_reference'] = dict(sample_id=example['reference']['sample_id'], video_sha256=example['reference']['sha256'], **{k: h[k] for k in ('mix_start_us', 'mix_end_us', 'mix_sha256')})
    used.append((t, h['material_id']))
    return sound

def decide(plan, items, root, model_path=None):
    model_path = model_path or Path(__file__).resolve().parents[1] / 'REDACTED_26'
    raw = model_path.read_bytes()
    model = json.loads(raw)
    fonts = {p.parts[-3][:4]: dict(id=p.parts[-3], path=str(p)) for p in (root / 'REDACTED_27').glob('*/*/*') if p.suffix.lower() in ('REDACTED_28', 'REDACTED_29')}
    result = []
    used = []
    for item in items:
        try:
            sample = take(plan, item)
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
        if not sample:
            continue
        x, trace = sample
        ref, pred = predict(model, x)
        if ref is None:
            continue
        font = fonts.get(str(ref['font']))
        if not font:
            continue
        text = item['text']
        design = compose(text, ref, pred, font)
        try:
            sound = _menu_hit(plan, item, x, model, trace, used, items)
        except (OSError, ValueError, subprocess.SubprocessError):
            sound = None
        if sound:
            design['sound'] = sound
        result.append(dict(text=text, node=item['node'], offset_us=item['offset_us'], duration_us=item['duration_us'], demonstration=design, observed=trace, model_sha256=hashlib.sha256(raw).hexdigest()))
    return result
