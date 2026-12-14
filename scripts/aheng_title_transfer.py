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

def caption_observation(text, frames, pts, mono, *, rate=24000):
    import cv2
    if rate != 24000 or len(mono) < 2400 or len(frames) < 3 or (len(pts) != len(frames)):
        raise ValueError('REDACTED_32')
    if not text or not np.all(np.diff(pts) > 0):
        raise ValueError('REDACTED_33')
    height = frames.shape[1]
    rgb = np.stack([cv2.resize(np.concatenate((f[:round(0.104 * height)], f[round(0.805 * height):round(0.94 * height)])), (14, 12), interpolation=cv2.INTER_AREA)[:, :, ::-1] for f in frames]).astype('f') / 255.0
    gray = rgb.mean(-1)
    motion = np.abs(np.diff(gray, axis=0))
    picture = np.r_[rgb.mean((0, 1, 2)), rgb.std((0, 1, 2)), np.mean(gray, axis=(0, 2))[::3], np.quantile(motion, [0.25, 0.65, 0.93]), np.abs(np.diff(gray, axis=2)).mean()]
    mono = np.array(mono[:24000], dtype='f')
    w = mono[:len(mono) // 480 * 480].reshape(-1, 480)
    amp = np.sqrt((w * w).mean(1)) + 1e-06
    amp = amp / (np.percentile(amp, 88) + 1e-06)
    stft = np.abs(np.fft.rfft(w * np.hanning(480), axis=1))[:, 1:]
    spec = np.stack([a.sum(1) for a in np.split(stft, [5, 14, 32, 60, 100, 172], axis=1)], axis=1)
    spec = spec / (spec.sum(-1, keepdims=True) + 1e-06)
    voice = np.r_[np.quantile(amp, [0.2, 0.5, 0.95]), np.abs(np.diff(amp)).mean(), spec.mean(0), np.abs(np.diff(spec, axis=0)).mean(0)]
    words = features(text, 0, [])[:9]
    words = np.r_[words, float(bool(re.search('REDACTED_34', text))), float(bool(re.search('REDACTED_35', text))), float(bool(re.search('REDACTED_36', text)))]
    result = np.r_[words, picture, voice]
    if not np.isfinite(result).all():
        raise ValueError('REDACTED_37')
    return result.astype('f')

def caption_projection(descriptor, head):
    x = (np.asarray(descriptor, dtype='f') - head['mean']) / head['scale']
    weights = np.asarray(head['matrix'], dtype='f')
    if not np.isfinite(x).all() or not np.isfinite(weights).all() or x.shape[-1] != weights.shape[0] or (head.get('usage') != 'comparison_only'):
        raise ValueError('REDACTED_38')
    return np.clip(x, -3.0, 3.0) @ weights + head['bias']

def example_distances(query, bank):
    return np.stack([np.abs(query[..., sl] - bank[..., sl]).mean(-1) for sl in (slice(0, 3), slice(3, 8), slice(8, 9), slice(9, 12), slice(12, 22), slice(22, 26), slice(26, 30), slice(30, 37), slice(37, 44))], axis=-1)

def nearest_caption_examples(descriptor, model, *, exclude=()):
    if model.get('method') != 'ridge_metric_av_glyph' or model.get('usage') != 'comparison_only':
        raise ValueError('REDACTED_39')
    bank = np.asarray(model['bank'], dtype='f')
    if bank.ndim != 2 or bank.shape[1] != 44 or len(model['examples']) != len(bank):
        raise ValueError('REDACTED_40')
    query = np.clip((np.asarray(descriptor) - model['mean']) / model['scale'], -4, 4)
    distance = example_distances(query, bank)
    score = distance @ np.asarray(model['weights'], dtype='f')
    if not np.isfinite(score).all():
        raise ValueError('REDACTED_41')
    excluded = set(exclude)
    return [(model['examples'][i], float(score[i])) for i in np.argsort(score, kind='stable') if model['examples'][i] not in excluded]

def measured_title_layers(clock, focus, timing, example, title, support, *, x, y, size, angle=None, support_side='above', ink=None, intro=None, width=1080, height=1920, source_motion=None):
    import math
    from PIL import ImageFont
    start, end = (clock['start_us'], clock['end_us'])
    text = clock['text']
    split = text.index(focus)
    before, after = (text[:split], text[split + len(focus):])
    if not focus or not timing or ''.join((t['text'] for t in timing)) != text:
        raise ValueError('REDACTED_42')

    def at(k):
        offset = 0
        for row in timing:
            if offset <= k < offset + len(row['text']):
                return max(0, int(row['start_us']) - start)
            offset += len(row['text'])
        raise ValueError('REDACTED_43')
    duration = end - start
    if duration < 220000 or not 1 / 3 <= y <= 2 / 3:
        raise ValueError('REDACTED_44')
    tilt = float(np.clip(example['angle'] if angle is None else angle, -24.0, 24.0))
    ratio = width / height

    def measure(t, ft, sz):
        em = round(sz * height / 300)
        font = ImageFont.truetype(str(ft['path']), em)
        return max(1.0, font.getlength(t)) / width

    def color(clr):
        return [round(float(c) / 255, 5) for c in clr]
    title_ink = color(example['foreground_rgb'] if ink is None else ink)
    backing = color((255, 253, 244))
    edge = color((24, 16, 13) if title_ink[2] < 0.85 else (21, 20, 26))
    pos = at(split)
    event = max(0, min(pos, duration - min(490000, duration // 2)))
    if duration - pos >= 350000:
        event = pos
    arc = float(example['bend']) / max(1.0, example['h']) if len(focus) >= 3 else 0.0
    main_size = round(float(np.clip(size, 10.0, 25.0)), 2)
    spacing = 1.2 if abs(arc) > 0.1 else 1.0
    total = measure(focus, title, main_size) * spacing
    if total > 0.76:
        main_size *= 0.76 / total
    total = measure(focus, title, main_size) * spacing
    x = float(np.clip(x, 0.075 + 0.5 * total, 0.925 - 0.5 * total))
    vertical = 0.5 * main_size / 300 + 0.52 * total * abs(math.sin(math.radians(tilt))) * ratio + 0.5 * min(abs(arc) * main_size / 300, 0.045)
    if vertical > 0.158:
        raise ValueError('REDACTED_45')
    y = float(np.clip(y, 1 / 3 + vertical, 2 / 3 - vertical))
    support_size = float(np.clip(main_size * 0.64, 10.6, 13.2))
    rows = []

    def run(t, ft, offset, sz, xx, yy, rot, tint, stroke, anim, *, focus_run=False, until=None):
        w = measure(t, ft, sz)
        ht = sz / 300.0
        if w > 0.81:
            sz *= 0.81 / w
            w = measure(t, ft, sz)
            ht = sz / 300.0
        phi = math.radians(float(rot))
        half_w = 0.5 * (w * abs(math.cos(phi)) + ht * abs(math.sin(phi)) / ratio) + 0.012
        half_h = 0.5 * (w * abs(math.sin(phi)) * ratio + ht * abs(math.cos(phi))) + 0.005
        xx = float(np.clip(xx, 0.047 + half_w, 0.953 - half_w))
        yy = float(np.clip(yy, 1 / 3 + half_h, 2 / 3 - half_h))
        end_at = int(until or duration)
        offset = int(max(0, min(end_at - 250000, offset)))
        row = dict(text=t, font_resource=ft, offset_us=offset, end_us=end_at, size=round(float(sz), 2), x=xx, y=yy, rotation=round(float(rot), 2), ink=tint, edge=edge, stroke=stroke, intro=anim, focus=focus_run, box=[xx - half_w, yy - half_h, xx + half_w, yy + half_h], shadow=6.0 if focus_run else 3.5)
        if focus_run and (not anim):
            motion = source_motion or {}
            observed = motion.get('trajectory', [])
            reliable = [p for p in observed if p[1] > 0.48]
            begin = float(np.clip(reliable[0][2], 0.75, 1.0)) if reliable else 1.0
            if begin < 0.99:
                row['keyframes'] = {'uniform_scale': [[0, begin], [min(153000, (end_at - offset) // 3), 1.0]]}
        rows.append(row)
    gap = vertical + 0.5 * support_size / 300 + 0.016
    replace = bool(before and (not after) and (event >= 360000) and (support_side == 'replace' or (support_side == 'below' and len(before) <= 3)))
    inline = bool(before and (not replace) and (not after) and (support_side == 'left') and (total + measure(before, support, support_size) + 0.05 < 0.84) and (abs(tilt) <= 8) and (abs(arc) <= 0.1))
    guard = 0.5 * support_size / 300 + 0.01
    lower = 1 / 3 + max(vertical + 0.003, guard + gap if before and (not replace) and (not inline) else 0.0)
    upper = 2 / 3 - max(vertical + 0.003, guard + gap if after else 0.0)
    if lower > upper:
        raise ValueError('REDACTED_46')
    y = float(np.clip(y, lower, upper))
    lead_x = x
    if inline:
        lhs = measure(before, support, support_size)
        combined = lhs + total + 0.032
        group = float(np.clip(x, 0.055 + combined / 2, 0.945 - combined / 2))
        lead_x = group - (total + 0.032) / 2
        x = group + (lhs + 0.032) / 2
    lead_y = y if replace or inline else y - gap
    if before:
        border = 0
        if len(before) > 5 and len(timing) > 2 and (timing[1]['start_us'] - start >= 350000):
            first = len(timing[0]['text'])
            if first < split and event - at(first) >= 320000:
                border = first
                run(before[:first], support, 0, support_size + 0.5, lead_x, lead_y, 0, backing, 25, 'REDACTED_47', until=at(first))
        run(before[border:], support, at(border), support_size, lead_x, lead_y, 0, backing, 26, 'REDACTED_47' if not border else None, until=event if replace else None)
    if abs(arc) > 0.1:
        run_widths = np.array([measure(ch, title, main_size) for ch in focus])
        dx = (np.cumsum(run_widths) - run_widths / 2 - run_widths.sum() / 2) * spacing
        base = max(0.002, float(max(abs(dx))))
        rise = float(np.clip(arc * main_size / 300, -0.042, 0.042))
        for k, ch in enumerate(focus):
            u = float(dx[k]) / base
            rot = tilt + math.degrees(math.atan(2.0 * rise * u / (base * ratio)))
            yy = y + rise * (u * u - 0.5) + dx[k] * ratio * math.tan(math.radians(tilt))
            run(ch, title, event, main_size, x + dx[k], yy, np.clip(rot, -32.0, 32.0), title_ink, 30, intro, focus_run=True)
    else:
        run(focus, title, event, main_size, x, y, tilt, title_ink, 31, intro, focus_run=True)
    if after:
        run(after, support, at(split + len(focus)), support_size, x, y + gap, 0, backing, 26, 'REDACTED_47')
    if ''.join((k['text'] for k in rows)) != text:
        raise ValueError('REDACTED_48')
    return rows
