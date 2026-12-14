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

def _visible_subject(frames, encoder):
    picks = np.unique(np.rint(np.linspace(0, len(frames) - 1, min(5, len(frames)))).astype(int))
    grid = encoder.patches(frames[picks])

    def unit(v):
        return v / max(1e-07, float(np.linalg.norm(v)))
    return unit(np.r_[unit(grid.mean(axis=0).ravel()), unit(grid[:, 1:4].mean(axis=(0, 1, 2)))])

def _line_correspondence(text, source, context, index, examples, j):
    from difflib import SequenceMatcher

    def clean(t):
        return re.sub('REDACTED_51', '', t)

    def measured(t):
        t = re.sub('REDACTED_52', 'REDACTED_53', t)
        return clean(t.replace('REDACTED_53', 'N').replace('REDACTED_54', 'REDACTED_55').replace('REDACTED_56', 'N'))

    def sim(a, b):
        if not a or not b:
            return 0.0
        return SequenceMatcher(None, measured(a), measured(b), autojunk=False).ratio()
    phrase = clean(text)
    caption = clean(source)
    exact = phrase == caption
    score = 0.65 * sim(text, source)
    if exact:
        score += 2.0
    elif min(len(caption), len(phrase)) >= 3 and (caption in phrase or phrase in caption):
        score += 0.85
    if context:
        left = ''.join((c['text'] for c in context[max(0, index - 2):index]))
        right = ''.join((c['text'] for c in context[index + 1:index + 3]))
        before = ''.join((e['text'] for e in examples[max(0, j - 2):j]))
        after = ''.join((e['text'] for e in examples[j + 1:j + 3]))
        score += 0.47 * sim(left, before) + 0.47 * sim(right, after)
        if index > 0 and j > 0:
            score += 0.27 * sim(context[index - 1]['text'], examples[j - 1]['text'])
        if index + 1 < len(context) and j + 1 < len(examples):
            score += 0.27 * sim(context[index + 1]['text'], examples[j + 1]['text'])
    return score

def observed_caption_bank(examples, reference_sha, frames, pts, mono, *, encoder=None):
    pts = np.asarray(pts)
    if not len(examples) or len(pts) != len(frames) or len(pts) < 3 or (np.min(np.diff(pts)) <= 0) or (not np.isfinite(pts).all()) or (len(mono) < 2400) or (not re.fullmatch('REDACTED_127', reference_sha)):
        raise ValueError('REDACTED_128')
    vectors, scene = ([], [])
    for ex in examples:
        t = float(ex['frame_time'])
        if ex['reference_sha'] != reference_sha or not 0 <= t < len(mono) / 24000 or np.min(abs(pts - t)) > 0.25:
            raise ValueError('REDACTED_129')
        a = max(0.0, t - 0.32)
        take = np.where((pts >= a) & (pts < a + 1.0))[0]
        if encoder is not None:
            nearby = np.flatnonzero(abs(pts - t) < 0.275)
            scene.append(_visible_subject(frames[nearby], encoder))
        source = mono[round(a * 24000):round((a + 1.0) * 24000)]
        vectors.append(caption_observation(ex['text'], frames[take], pts[take], source))
    raw = np.stack(vectors)
    scale = np.maximum(np.std(raw, axis=0), 0.025)
    return dict(examples=examples, encoder=encoder, scene=np.asarray(scene), measures=[sorted(_spoken_measures(z['text'])) for z in examples], reference_sha=reference_sha, mean=raw.mean(axis=0), scale=scale, observed=(raw - raw.mean(axis=0)) / scale)

def _spoken_font_candidates(example, catalog):
    for choice in example['candidates']:
        key = choice['id']
        style = catalog.get(key)
        if not style or not style.get('selectable_by_exact_id') or style.get('production_selectable') is False:
            continue
        ft = style.get('font_resource')
        if not ft or not Path(ft.get('path', '')).is_file() or style.get('name', '').startswith('REDACTED_130'):
            continue
        if 'REDACTED_131' in str(style) or 'native_banner_red' in str(style):
            continue
        yield (key, choice['similarity'], ft)

def _spoken_context(clocks, at, examples):
    from difflib import SequenceMatcher
    if not clocks:
        return None

    def sequence(rows):
        text, positions = ([], [])
        for index, row in enumerate(rows):
            words = re.sub('REDACTED_132', '', row['text'])
            text.append(words)
            positions.extend([index] * len(words))
        return (''.join(text), positions)
    dest, dst = sequence(clocks)
    src, ref = sequence(examples)
    anchors = []
    for p, q, n in SequenceMatcher(None, dest, src, autojunk=False).get_matching_blocks():
        if n < 4:
            continue
        for offset in range(n):
            i, j = (dst[p + offset], ref[q + offset])
            if abs(i - at) <= 3:
                anchors.append((abs(i - at), j + at - i))
    if not anchors:
        return None
    distance = min((d for d, _ in anchors))
    return (distance, float(np.median([j for d, j in anchors if d == distance])))

def _spoken_measures(text):
    from scripts.commercial_copy import factual_atoms
    text = text.strip('REDACTED_133')
    clean = re.sub('REDACTED_134', '', text)
    numbers = 'REDACTED_135'
    cleaned = re.sub('REDACTED_136', 'REDACTED_137', clean)
    units = {u for u, _ in factual_atoms(cleaned)}
    if 'REDACTED_138' in clean:
        units.difference_update(('REDACTED_139', 'REDACTED_140'))
        units.add('REDACTED_138')
    elif units.intersection(('REDACTED_140', 'REDACTED_139')) or re.search(numbers + 'REDACTED_141', cleaned) or re.search('REDACTED_142', cleaned) or re.search('REDACTED_143' + numbers + 'REDACTED_144', cleaned):
        units.difference_update(('REDACTED_139', 'REDACTED_140'))
        units.add('REDACTED_139')
    if re.search(numbers + 'REDACTED_145', clean):
        units.add('REDACTED_146')
    if re.search('REDACTED_147', clean):
        units.add('REDACTED_148')
    return units

def _spoken_analogy(text, src, units, ref_units):
    from difflib import SequenceMatcher
    same = units.intersection(ref_units)
    if not units and (not ref_units):
        return 0.0
    common = SequenceMatcher(None, text, src, autojunk=False).find_longest_match()
    if common.size >= 2:
        words = text[common.a:common.a + common.size]
        if re.fullmatch('REDACTED_149', words) and features(words, 0, [])[4]:
            return 1.35
    if not same:
        if 'REDACTED_139' in ref_units or 'REDACTED_138' in ref_units:
            return -0.85
        return -0.74 if units and ref_units else 0.0
    score = 1.45 if same.intersection(('REDACTED_139', 'REDACTED_138', 'REDACTED_146', 'REDACTED_148')) else 0.66
    if 'REDACTED_139' in same:

        def comparison(t):
            return bool(re.search('REDACTED_150', t))
        if comparison(text) != comparison(src):
            score -= 0.85
    return score

def _spoken_list_display(clock, timing, names, spans):
    text = clock['text']
    if 'REDACTED_151' in text:
        parts = [v.strip('REDACTED_152') for v in text.split('REDACTED_151')]
        if all((p and re.fullmatch('REDACTED_153', p) for p in parts)):
            names = tuple(names) + tuple(parts)
    runs = spoken_name_runs(text, timing, names, end_us=clock['end_us'])
    if not runs:
        return (names, None)
    seen = []
    for run in runs:
        start, end = (run['start_us'], run['end_us'])
        overlap = [min(s['timeline_end_us'], end) - max(s['timeline_start_us'], start) if not s.get('carrier_only') and (not s.get('canonical_lower_carrier')) else 0 for s in spans]
        hit = int(np.argmax(overlap))
        if overlap[hit] <= 0.5 * (end - start):
            return (names, None)
        seen.append(hit)
    if len(set(seen)) == len(runs):
        return (names, 'shown')
    if len(set(seen)) == 1 and len(runs) <= 3:
        return (names, 'options')
    return (names, None)

def _spoken_sequence(scores, examples):
    count = len(scores)
    selected = [int(np.argmax(row)) for row in scores]
    if len(set(selected)) == count or count > len(examples):
        return selected
    stamps = np.asarray([v['frame_time'] for v in examples], dtype=float)
    order = np.argsort(stamps, kind='stable')
    times = stamps[order]
    if not np.all(np.isfinite(times)) or np.any(np.diff(times) <= 0):
        raise ValueError('REDACTED_154')
    penalty = 0.28 * (times - times[0]) / np.median(np.diff(times))
    score = np.asarray(scores[0])[order]
    path = []
    for step in scores[1:]:
        previous = score + penalty
        prefix = np.maximum.accumulate(previous)
        winners = np.maximum.accumulate(np.where(previous == prefix, np.arange(len(score)), 0))
        score = np.asarray(step)[order] + np.r_[-np.inf, prefix[:-1]] - penalty
        path.append(winners)
    index = int(np.argmax(score))
    anchors = [int(order[index])]
    for prior in reversed(path):
        index = int(prior[index - 1])
        anchors.append(int(order[index]))
    return anchors[::-1]

def plan_spoken_line(index, clock, timing, bank, frames, pts, mono, catalog, observations, *, names=(), previous=(), context_lines=(), focus=None, reference_time=None, list_mode=None, visual_spans=()):
    examples = bank['examples']
    text = clock['text']
    start, end = (clock['start_us'], clock['end_us'])
    if not timing or ''.join((w['text'] for w in timing)) != text:
        raise ValueError('REDACTED_155')
    history = [r['joint_presentation'] for r in previous]
    index_at = {e['frame_time']: j for j, e in enumerate(examples)}
    prior = [source for item in history for source in item.get('sources', [item])]
    recent = [index_at[r['source_pts']] for r in prior if r.get('source_pts') in index_at and r.get('source_sha256') == bank['reference_sha']]
    used = [x['material'] for x in prior if 'material' in x]
    words, energy = ([], [])
    for w in timing:
        l, h = (w['start_us'], w['end_us'])
        words.append(dict(text=w['text'], start=l / 1000000.0, end=h / 1000000.0))
        wave = mono[max(0, round((l - start) * 0.024)):max(0, round((h - start) * 0.024))]
        energy.append(float(np.sqrt(np.mean(np.square(wave.astype('f'))))) if len(wave) else 0.0)
    if focus is None:
        focus = spoken_focus(text, words, energy, names=names, reference=[e['text'] for e in examples])['key']
    if not focus or focus not in text:
        raise ValueError('REDACTED_156')
    if list_mode is None and visual_spans:
        names, list_mode = _spoken_list_display(clock, timing, names, visual_spans)
    runs = spoken_name_runs(text, timing, names, end_us=end) if list_mode else []
    if list_mode and (not runs or list_mode not in ('shown', 'options')):
        raise ValueError('REDACTED_157')
    if not runs:
        runs = [dict(text=text, name=focus, start_us=start, end_us=end)]
    result, choices, sources = ([], [], [])
    anchor = _spoken_context(context_lines, index, examples) if not list_mode else None
    measures = bank.get('measures')
    if measures is None:
        measures = [_spoken_measures(z['text']) for z in examples]
    ranked, windows = ([], [])
    for run in runs:
        at, stop = (run['start_us'], run['end_us'])
        lo, hi = ((at - start) / 1000000.0, (stop - start) / 1000000.0)
        local = np.where((pts >= lo) & (pts < hi))[0]
        if len(local) < 3:
            local = np.sort(np.argsort(abs(pts - (lo + hi) * 0.5))[:3])
        word, phrase = (run['name'], run['text'])
        context = caption_observation(phrase, frames[local], pts[local], mono[round(lo * 24000):round(hi * 24000)])
        delta = (context - bank['mean']) / bank['scale']
        dist = example_distances(np.clip(delta, -4.0, 4.0), bank['observed']).mean(-1)
        order = compare_spoken_examples(phrase, word, examples, list(enumerate(dist)), recent=recent, names=names)
        similarity = None
        if bank.get('encoder') is not None:
            similarity = bank['scene'] @ _visible_subject(frames[local], bank['encoder'])
        centre = np.median(similarity) if similarity is not None else 0.0
        units = _spoken_measures(phrase)
        supported = any((units.intersection(u) for u in measures))

        def match_score(pair):
            j, score = pair
            score += _line_correspondence(phrase, examples[j]['text'], context_lines, index, examples, j)
            score += _spoken_analogy(phrase, examples[j]['text'], units, measures[j])
            if anchor is not None:
                distance, source_index = anchor
                score += 1.05 * np.exp(-abs(j - source_index) / 2.0) / (1.0 + 0.22 * distance)
            elif not list_mode and units and (not supported) and recent and measures[recent[-1]]:
                score += 0.65 * np.exp(-abs(j - recent[-1] - 1) / 2.0)
            if context_lines and (not list_mode):
                position = (index + 0.5) / len(context_lines)
                ref_position = (j + 0.5) / len(examples)
                score -= 0.65 * abs(position - ref_position) / (1 + min(index, len(context_lines) - index - 1))
            if similarity is not None:
                score += 4.0 * (similarity[j] - centre)
            if not ranked and recent and (recent[-1] + 1 == j):
                score += 0.26
            return score
        scores = np.full(len(examples), -np.inf)
        for pair in order:
            scores[pair[0]] = match_score(pair)
        ranked.append(scores)
        windows.append(local)
    if reference_time is None:
        matches = _spoken_sequence(ranked, examples)
    elif isinstance(reference_time, (list, tuple)):
        matches = [index_at[t] for t in reference_time]
    else:
        matches = [index_at[reference_time]] * len(runs)
    for run, local, j in zip(runs, windows, matches, strict=True):
        at, stop = (run['start_us'], run['end_us'])
        word, phrase = (run['name'], run['text'])
        ex = examples[j]
        pos = np.asarray(ex['centers'], dtype=float)
        if pos.ndim != 2 or pos.shape[1] != 3 or (not np.isfinite(pos).all()):
            raise ValueError('REDACTED_158')
        x = float(np.clip(np.mean(pos[:, 0]) / ex.get('width', 576), 0.25, 0.75))
        y = float(np.clip(np.mean(pos[:, 1]) / ex.get('height', 1024), 0.38, 0.62))
        ranks = rank_readable_fonts(phrase, list(_spoken_font_candidates(ex, catalog)), frames[local], x, y, recent=used)
        key = ranks[0]['key']
        ft = catalog[key]['font_resource']
        choices.append((ex, ft))
        recent.append(j)
        used.append(key)
        motion = ex.get('motion')
        rec = dict(source_sha256=ex['reference_sha'], source_pts=ex['frame_time'], source_text=ex['text'], material=key, focus=word, start_us=at, end_us=end if list_mode == 'options' else stop, motion_samples=len((motion or {}).get('glyph_trace') or (motion or {}).get('trace') or []))
        sources.append(rec)
        if list_mode == 'options':
            continue
        actual = timing if not list_mode else [w for w in timing if at <= w['start_us'] < stop]
        support = ft
        if ex.get('preceding_run'):
            candidates = list(_spoken_font_candidates(ex['preceding_run'], catalog))
            if candidates:
                k = rank_readable_fonts(phrase, candidates, frames[local], x, y)[0]['key']
                support = catalog[k]['font_resource']
        height = float(np.clip(0.42 * ex['h'], 14.0, 24.0))
        angle = float(np.clip(ex['angle'], -22.0, 22.0))
        if stop - at < 400000:
            entrance = None
        elif abs(angle) > 7:
            entrance = 'REDACTED_159'
        else:
            entrance = 'REDACTED_160' if ex['h'] >= 40 else 'REDACTED_161'
        line = dict(text=phrase, start_us=at, end_us=stop)
        layers = measured_title_layers(line, word, actual, ex, ft, support, x=x, y=y, size=height, angle=angle, support_side='continuous', intro=entrance, source_motion=motion)
        place_spoken_group(layers, observations.get('runs', {}).get(at, observations))
        for layer in layers:
            layer['offset_us'] += at - start
            layer['end_us'] += at - start
        result.extend(layers)
    if list_mode == 'options':
        result = spoken_option_layers(clock, timing, names, choices)
        place_spoken_group(result, observations)
    if ''.join((layer['text'] for layer in result)) != text:
        raise ValueError('REDACTED_162')
    main = next((s for s in sources if s['focus'] == focus), sources[0])
    shape = dict(main, layers=result, sources=sources)
    if list_mode:
        shape['list_mode'] = list_mode
    return dict(index=index, focus=main['focus'], range_us=[start, end], joint_presentation=shape)

def spoken_option_layers(clock, timing, names, choices, *, x=0.5, y=0.5):
    runs = spoken_name_runs(clock['text'], timing, names, end_us=clock['end_us'])
    if not 2 <= len(runs) <= 3 or len(choices) != len(runs):
        raise ValueError('REDACTED_70')
    groups = []
    for i, (run, (sample, font)) in enumerate(zip(runs, choices, strict=True)):
        start, stop = (run['start_us'], run['end_us'])
        words = [w for w in timing if start <= w['start_us'] < stop]
        if not clock['start_us'] <= start < stop <= clock['end_us']:
            raise ValueError('REDACTED_71')
        index = i - 0.5 * (len(runs) - 1)
        line = dict(text=run['text'], start_us=start, end_us=clock['end_us'])
        anchor = float(np.clip(y, 0.485, 0.515)) + 0.105 * index
        layer = measured_title_layers(line, run['text'], words, sample, font, font, x=float(np.clip(x + 0.11 * index, 0.29, 0.71)), y=anchor, angle=float(np.clip(sample['angle'], -4.0, 4.0)), size=float(np.clip(sample['h'] * 0.4, 16.0, 19.0)), support_side='continuous', intro='REDACTED_67')
        for el in layer:
            el['offset_us'] += start - clock['start_us']
            el['end_us'] += start - clock['start_us']
        if groups and max((p['box'][3] for p in groups[-1])) >= min((p['box'][1] for p in layer)):
            raise ValueError('REDACTED_72')
        groups.append(layer)
    return [p for group in groups for p in group]

def rank_readable_fonts(text, candidates, frames, x, y, *, recent=()):
    import cv2
    from PIL import ImageFont
    frames = np.asarray(frames)
    if frames.ndim != 4 or not len(frames) or frames.shape[-1] != 3 or (not text.strip()):
        raise ValueError('REDACTED_73')
    h, w = frames.shape[1:3]
    half = min(0.42, max(0.15, 0.056 * len(text)))
    detail = []
    for f in frames:
        crop = f[max(0, int((y - 0.058) * h)):min(h, round((y + 0.058) * h)), max(0, int((x - half) * w)):min(w, round((x + half) * w))]
        if not crop.size:
            raise ValueError('REDACTED_74')
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        response = np.abs(gray.astype('f') - cv2.GaussianBlur(gray, (5, 5), 1.1))
        detail.append(float(np.percentile(response, 80)))
    busy = float(np.clip((np.percentile(detail, 80) - 6.0) / 21.0, 0.0, 1.0))
    ranked = []
    for key, similarity, resource in candidates:
        f = ImageFont.truetype(str(resource['path']), 76)
        missing = bytes(f.getmask('REDACTED_75'))
        glyphs = [bytes(f.getmask(ch)) for ch in set(text) if ch.isalnum()]
        if not glyphs or missing in glyphs or b'REDACTED' in glyphs or (len(set(glyphs)) != len(glyphs)):
            continue
        mask = f.getmask(text)
        alpha = np.asarray(mask).reshape(mask.size[::-1])
        solid = (alpha > 127).astype(np.uint8)
        if not solid.any():
            continue
        stroke = cv2.distanceTransform(np.pad(solid, 1), cv2.DIST_L2, 3)[1:-1, 1:-1]
        width = float(stroke[solid != 0].mean())
        density = float(solid.mean())
        penalty = max(0.0, 0.4 - density) * 0.56 + max(0.0, 2.85 - width) * 0.061
        score = float(similarity) - (0.12 + 0.88 * busy) * penalty
        score -= 0.019 * recent.count(key) + 0.018 * (key in recent[-2:])
        ranked.append(dict(key=key, score=score, detail=busy, density=density, stroke=width))
    if not ranked:
        raise ValueError('REDACTED_76')
    return sorted(ranked, key=lambda row: -row['score'])

def spoken_name_runs(text, timing, names, *, end_us):
    offsets = {}
    start = 0
    for word in timing:
        offsets[start] = word['start_us']
        start += len(word['text'])
    if ''.join((w['text'] for w in timing)) != text or start == 0:
        raise ValueError('REDACTED_77')
    names = sorted({s for s in names if s and s.strip()}, key=lambda s: (-len(s), s))
    runs, at = ([], 0)
    while at < len(text):
        name = next((s for s in names if text.startswith(s, at)), None)
        if name is None or at not in offsets:
            return []
        stop = at + len(name)
        while stop < len(text) and text[stop] in 'REDACTED_78':
            stop += 1
        runs.append(dict(text=text[at:stop], name=name, start_us=offsets[at]))
        at = stop
    if len(runs) < 2:
        return []
    for i, r in enumerate(runs):
        r['end_us'] = runs[i + 1]['start_us'] if i + 1 < len(runs) else end_us
        if r['end_us'] - r['start_us'] < 220000:
            return []
    return runs

def spoken_focus(text, words, strength, *, names=(), reference=()):
    if not text or ''.join((w['text'] for w in words)) != text or len(strength) != len(words) or (not np.isfinite(strength).all()):
        raise ValueError('REDACTED_79')
    starts = np.cumsum([0] + [len(w['text']) for w in words])
    energy = np.asarray(strength, dtype=float).copy()
    energy /= max(0.001, float(np.median(energy)))
    try:
        from jieba import tokenize
        tokens = list(tokenize(text))
    except ImportError:
        tokens = [(w['text'], starts[i], starts[i + 1]) for i, w in enumerate(words)]
    boundaries = {v for _, a, b in tokens for v in (a, b)}
    light = set('REDACTED_80')
    fillers = set('REDACTED_81'.split())
    candidates = {}

    def offer(offset, phrase, bonus):
        if phrase in fillers or (len(phrase) == 1 and phrase in light) or (not re.search('REDACTED_82', phrase)) or (phrase not in text):
            return
        i = int(np.searchsorted(starts, offset, side='right') - 1)
        j = int(np.searchsorted(starts, offset + len(phrase), side='left'))
        score = bonus + 0.19 * min(3, len(phrase)) + 0.32 * min(1.7, float(np.mean(energy[i:j])))
        if words[-1]['end'] - words[i]['start'] < 0.23:
            score -= 0.5
        if words[i]['end'] <= words[i]['start']:
            return
        candidates[i, phrase] = max(score, candidates.get((i, phrase), -10.0))
    for name in set(names):
        if name and name in text:
            pos = text.index(name)
            offer(pos, name, 1.13)
            quantity = re.search('REDACTED_83', text[:pos])
            if quantity:
                offer(quantity.start(), quantity.group() + name, 1.76)
            action = re.match('REDACTED_84', text[pos + len(name):])
            if action:
                offer(pos, name + action.group(), 1.53)
    for token, left, right in tokens:
        if token in fillers or re.search('REDACTED_85', token):
            continue
        offer(left, token, 0.24 if len(token) > 1 else 0.03)
        if len(token) > 1 and any((token in part for part in reference)):
            offer(left, token, 0.48)
    num = 'REDACTED_86'
    patterns = ((f'{num}REDACTED_87{num}REDACTED_88{num}REDACTED_89', 1.65), (f'{num}REDACTED_90{num}REDACTED_91', 1.43), ('REDACTED_92', 1.57), ('REDACTED_93', 1.46), ('REDACTED_94', 1.22), ('REDACTED_95', 1.12))
    for pattern, bonus in patterns:
        for match in re.finditer(pattern, text):
            phrase = match.group()
            if match.start() in boundaries or len(phrase) > 2:
                offer(match.start(), phrase, bonus)
    whole = text.strip('REDACTED_96')
    if len(whole) <= 5:
        offer(text.index(whole), whole, 0.73)
    scores = sorted(((round(v, 5), i, p) for (i, p), v in candidates.items()), reverse=True)
    _, i, phrase = scores[0] if scores else (0.0, 0, whole or text)
    return dict(key=phrase, n=i, time=words[i]['start'], candidates=scores)

def compare_spoken_examples(text, focus, ref_rows, distances, *, visual_match=None, recent=(), names=()):

    def grams(t):
        return {t[i:i + 2] for i in range(len(t) - 1)}

    def amount(t):
        return bool(re.search('REDACTED_97', t))

    def question(t):
        return bool(re.search('REDACTED_98', t))

    def reduplicated(t):
        return bool(re.search('REDACTED_99', t))

    def relation(t, u):
        same = grams(t) & grams(u) - {'REDACTED_100', 'REDACTED_101', 'REDACTED_102', 'REDACTED_103', 'REDACTED_104', 'REDACTED_105'}
        shared = grams(focus) & grams(u)
        return 0.28 * len(same) + 0.46 * len(shared) + 0.065 * len(set(focus) & set(u))
    scores = []
    for j, distance in distances:
        row = ref_rows[j]
        src = row['text']
        gap = abs(len(text) - len(src)) / max(1, len(text) + len(src))
        score = -float(distance) - 0.42 * gap + relation(text, src)
        score += 0.27 * (visual_match == j) - 0.075 * recent.count(j) - 0.45 * (j in recent[-2:])
        if amount(text):
            score += 0.52 * amount(src)
        elif amount(src):
            score -= 0.47
        if question(text):
            score += 0.49 * question(src)
        elif question(src):
            score -= 0.34
        if reduplicated(text):
            score += 0.54 * reduplicated(src)
        if focus in names:
            score += 0.2 * (row.get('h', 0) > 42) + 0.15 * (abs(row['angle']) > 6)
        if len(src) >= 3 and src in text:
            score += 0.46
        scores.append((int(j), float(score)))
    return sorted(scores, key=lambda v: -v[1])

def place_spoken_group(layers, observations, *, height=1920):
    from scripts.aheng_caption_focus import select_line
    if not layers:
        return 0.0
    bounds = np.asarray([layer['box'] for layer in layers], dtype=float)
    left, top = bounds[:, :2].min(axis=0)
    right, bottom = bounds[:, 2:].max(axis=0)
    cx, cy = ((left + right) / 2, (top + bottom) / 2)
    width, tall = (right - left, bottom - top)
    maps = observations.get('maps')
    faces = [row['face'] for row in observations.get('faces', []) if row['face'][1] < 2 / 3 and row['face'][3] > 1 / 3]
    blocked = [(l + r - 1, 1 - t - b, r - l, b - t) for l, t, r, b in faces]
    chosen = select_line(maps, 2 * cx - 1, 1 - 2 * cy, width, tall, blocked, height)
    nx, ny, scale = (cx, cy if chosen is None else (1 - chosen) / 2, 1.0)
    margin = 9 / height

    def clear(x, y, factor):
        return all((abs(2 * x - 1 - u) >= width * factor + w + 0.018 or abs(1 - 2 * y - v) >= tall * factor + h + margin * 2 for u, v, w, h in blocked))
    if faces and (not clear(nx, ny, 1.0)):
        spaces = [(0.054, 1 / 3 + 0.004, 0.946, 2 / 3 - 0.004)]
        min_scale = min(1.0, max(0.55, 8.8 / min((v['size'] for v in layers))))
        for l, t, r, b in faces:
            open_areas = set()
            for x0, y0, x1, y1 in spaces:
                for rect in ((x0, y0, min(x1, l - 0.011), y1), (max(x0, r + 0.011), y0, x1, y1), (x0, y0, x1, min(y1, t - margin)), (x0, max(b + margin, y0), x1, y1)):
                    if rect[2] - rect[0] >= min_scale * width and rect[3] - rect[1] >= min_scale * tall:
                        open_areas.add(rect)
            spaces = []
            for rect in sorted(open_areas, key=lambda z: (-(z[2] - z[0]) * (z[3] - z[1]), z)):
                if not any((a <= rect[0] and d <= rect[1] and (e >= rect[2]) and (f >= rect[3]) for a, d, e, f in spaces)):
                    spaces.append(rect)
        choices = []
        for x0, y0, x1, y1 in spaces:
            factor = min(1.0, (x1 - x0) / width, (y1 - y0) / tall)
            x = float(np.clip(cx, x0 + 0.5 * factor * width, x1 - 0.5 * factor * width))
            y = float(np.clip(cy, y0 + 0.5 * factor * tall, y1 - 0.5 * factor * tall))
            choices.append((0.48 * abs(cx - x) + abs(cy - y) + 0.65 * (1 - factor), x, y, factor))
        if not choices:
            raise ValueError('REDACTED_106')
        _, nx, ny, scale = min(choices)
    if max(abs(ny - cy), abs(nx - cx), 1 - scale) * height < 0.5:
        return 0.0
    for layer in layers:
        layer['x'] = nx + (layer['x'] - cx) * scale
        layer['y'] = ny + (layer['y'] - cy) * scale
        layer['size'] = round(layer['size'] * scale, 3)
        l, t, r, b = layer['box']
        layer['box'] = [nx + (l - cx) * scale, ny + (t - cy) * scale, nx + (r - cx) * scale, ny + (b - cy) * scale]
        motion = layer.get('keyframes', {})
        for key in motion.get('position_x', []):
            key[1] = round((key[1] + 1 - 2 * cx) * scale + 2 * nx - 1, 6)
        for key in motion.get('position_y', []):
            key[1] = round((key[1] - 1 + 2 * cy) * scale + 1 - 2 * ny, 6)
    return ny - cy

def measured_title_layers(clock, focus, timing, example, title, support, *, x, y, size, angle=None, support_side='above', ink=None, intro=None, width=1080, height=1920, source_motion=None):
    import math
    from PIL import ImageFont
    start, end = (clock['start_us'], clock['end_us'])
    text = clock['text']
    split = text.index(focus)
    before, after = (text[:split], text[split + len(focus):])
    if not focus or not timing or ''.join((t['text'] for t in timing)) != text:
        raise ValueError('REDACTED_107')

    def at(k):
        offset = 0
        for row in timing:
            if offset <= k < offset + len(row['text']):
                return max(0, int(row['start_us']) - start)
            offset += len(row['text'])
        raise ValueError('REDACTED_108')
    duration = end - start
    if duration < 220000 or not 1 / 3 <= y <= 2 / 3:
        raise ValueError('REDACTED_109')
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
    arc = float(example['bend']) / max(1.0, example['h']) if sum((ch.isalnum() for ch in focus)) >= 3 else 0.0
    main_size = round(float(np.clip(size, 10.0, 25.0)), 2)
    spacing = 1.2 if abs(arc) > 0.1 else 1.0
    total = measure(focus, title, main_size) * spacing
    if total > 0.76:
        main_size *= 0.76 / total
    total = measure(focus, title, main_size) * spacing
    x = float(np.clip(x, 0.075 + 0.5 * total, 0.925 - 0.5 * total))
    vertical = 0.5 * main_size / 300 + 0.52 * total * abs(math.sin(math.radians(tilt))) * ratio + 0.5 * min(abs(arc) * main_size / 300, 0.045)
    if vertical > 0.158:
        raise ValueError('REDACTED_110')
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
    if support_side == 'continuous':
        motion = source_motion or {}
        measured = motion.get('trace') or []
        shape = np.asarray(example.get('centers', []), dtype=float)
        glyph_trace = motion.get('glyph_trace')
        if glyph_trace:
            pieces = []
            for ch in text:
                if ch in 'REDACTED_111' and pieces:
                    pieces[-1] += ch
                else:
                    pieces.append(ch)
            stamps = np.asarray([k['t'] for k in glyph_trace], dtype=float)
            samples = np.asarray([k['glyphs'] for k in glyph_trace], dtype=float)
            if motion.get('source_sha') != example.get('reference_sha') or motion.get('reference_text') != example.get('text') or abs(float(motion.get('at', -5)) - float(example.get('frame_time', -1))) > 0.099 or (len(stamps) < 3) or (np.min(abs(stamps - float(example['frame_time']))) > 0.099) or (shape.shape != (len(example['text']), 3)) or (len(shape) < 2) or (samples.shape != (len(stamps), len(shape), 5)) or (not np.isfinite(samples).all()) or (not np.isfinite(stamps).all()) or (not np.isfinite(shape).all()) or (np.min(np.diff(stamps)) <= 0) or (np.min(np.diff(shape[:, 0])) <= 0) or (np.min(np.diff(samples[:, :, 0], axis=1)) <= 0) or (np.min(np.mean(samples[:, :, 4] >= 4, axis=1)) < 0.64) or (np.min(samples[:, :, 3]) < 0.55) or (np.max(samples[:, :, 3]) > 1.4) or (not pieces):
                raise ValueError('REDACTED_112')
            stamps -= stamps[0]
            dist = np.asarray([1.0, 1.0, 0.85, 0.023])
            paths = (samples[:, :, :4] / dist).reshape(len(stamps), -1)
            keys = {0, len(stamps) - 1}

            def simplify(first, last):
                if last <= first + 1:
                    return
                rel = (stamps[first + 1:last] - stamps[first]) / (stamps[last] - stamps[first])
                predicted = paths[first] + rel[:, None] * (paths[last] - paths[first])
                residual = np.max(abs(predicted - paths[first + 1:last]), axis=1)
                if np.max(residual) > 3.0:
                    j = first + 1 + int(np.argmax(residual))
                    keys.add(j)
                    simplify(first, j)
                    simplify(j, last)
            simplify(0, len(stamps) - 1)
            measured_lead = example.get('preceding_run')
            pair = bool(measured_lead and before and (not after.strip('REDACTED_113')))
            if pair:
                if measured_lead.get('reference_sha') != example['reference_sha'] or abs(measured_lead['frame_time'] - example['frame_time']) > 0.04 or (not 0.35 < measured_lead['h'] / example['h'] < 1.0) or (not measured_lead.get('text')):
                    raise ValueError('REDACTED_114')
                lead_color = color(measured_lead['foreground_rgb'])
                lead_size = max(9.8, main_size * measured_lead['h'] / example['h'])
            positions = np.cumsum([0] + [len(z) for z in pieces[:-1]])
            leading = [bool(pair and pos < split) for pos in positions]
            fonts = [support if short else title for short in leading]
            sizes = np.array([lead_size if short else main_size for short in leading])
            offsets = [0 if short or not pair else min(event, max(0, duration - 250000)) for short in leading]
            stop = min(duration - 1 - max(offsets), round(stamps[-1] * 1000000.0))
            chosen = [0]
            for j in sorted(keys)[1:-1]:
                if min(stamps[j] - stamps[chosen[-1]], stamps[-1] - stamps[j]) * stop / stamps[-1] >= 39000:
                    chosen.append(j)
            chosen.append(len(stamps) - 1)
            time = np.rint(stamps[chosen] * stop / stamps[-1]).astype(int)
            widths = np.array([measure(z, ft, h) for z, ft, h in zip(pieces, fonts, sizes)])
            em = main_size / 300 / ratio
            pad = max(0.012, min(em * 0.32, float(np.median(widths)) * 0.18))
            advance = widths + pad
            xs = np.cumsum(advance) - advance * 0.5
            xs -= advance.sum() * 0.5
            coords = (xs - xs[0]) / max(0.0001, xs[-1] - xs[0]) if len(xs) > 1 else np.array([0.5])
            abscissa = (shape[:, 0] - shape[0, 0]) / (shape[-1, 0] - shape[0, 0])
            gain = em / max(float(example['h']), 1.0)
            moves = samples[chosen]

            def project(series):
                return np.stack([np.interp(coords, abscissa, row) for row in series])
            angles = np.clip(project(moves[:, :, 2]), -43, 43)
            scales = np.clip(project(moves[:, :, 3]), 0.68, 1.3)
            dx = np.mean(moves[:, :, 0] - shape[None, :, 0], axis=1) * gain
            px = xs[None, :] * np.mean(scales, axis=1)[:, None] + dx[:, None]
            py = project(moves[:, :, 1] - np.mean(shape[:, 1])) * gain * ratio
            rad = np.deg2rad(angles)
            wc = 0.5 * (abs(np.cos(rad)) * widths + abs(np.sin(rad)) * em) * scales
            hc = 0.5 * (abs(np.sin(rad)) * widths + abs(np.cos(rad)) * em) * scales * ratio
            boxes = np.stack([np.min(px - wc, axis=0), np.min(py - hc, axis=0), np.max(px + wc, axis=0), np.max(py + hc, axis=0)], axis=1)
            left, top = boxes[:, :2].min(0)
            right, bottom = boxes[:, 2:].max(0)
            fit = min(1.0, 0.828 / (right - left), 0.298 / (bottom - top))
            if min(sizes) * fit < 7.75:
                raise ValueError('REDACTED_115')
            cx = float(np.clip(x, 0.068 - left * fit, 0.932 - right * fit))
            cy = float(np.clip(y, 1 / 3 + 0.012 - top * fit, 2 / 3 - 0.012 - bottom * fit))
            for i, piece in enumerate(pieces):
                xkeys = cx + px[:, i] * fit
                ykeys = cy + py[:, i] * fit
                run(piece, fonts[i], offsets[i], sizes[i] * fit, xkeys[0], ykeys[0], angles[0, i], lead_color if leading[i] else title_ink, 24 if leading[i] else 30, None, focus_run=not leading[i])
                layer = rows[-1]
                layer['box'] = (np.r_[cx, cy, cx, cy] + boxes[i] * fit + [-0.01, -0.005, 0.01, 0.005]).tolist()
                motion_keys = {}
                for name, values in [('position_x', 2 * xkeys - 1), ('position_y', 1 - 2 * ykeys), ('rotation', angles[:, i]), ('uniform_scale', scales[:, i])]:
                    if name == 'uniform_scale' and max(abs(values - 1)) < 0.018:
                        continue
                    motion_keys[name] = [[int(dt), round(float(value), 6)] for dt, value in zip(time, values)]
                layer['keyframes'] = motion_keys
            if ''.join((v['text'] for v in rows)) != text:
                raise ValueError('REDACTED_116')
            return rows
        if measured:
            timeline = np.asarray(measured, dtype=float)
            if motion.get('source_sha') != example.get('reference_sha') or motion.get('reference_text') != example.get('text') or abs(float(motion.get('at', -5)) - float(example.get('frame_time', -1))) > 0.099 or (timeline.ndim != 2) or (len(timeline) < 3) or (timeline.shape[1] != 5) or (not np.isfinite(timeline).all()) or (np.min(timeline[:, 4]) < 6) or (not np.all(np.diff(timeline[:, 0]) > 0)) or (not np.all((timeline[:, 1] >= 0.7) & (timeline[:, 1] <= 1.3))):
                raise ValueError('REDACTED_117')
            t0 = timeline[0, 0]
            ts = timeline[:, 0] - t0
            stop = min(duration - 1, int(round(ts[-1] * 1000000.0)))
            keep = [0] + [i for i in range(1, len(ts) - 1) if ts[i] - ts[0] >= 0.09 and ts[-1] - ts[i] >= 0.09 and (i % 3 == 0)] + [len(ts) - 1]
            times = [(round(ts[i] * stop / ts[-1]), timeline[i, 1], timeline[i, 2] / motion['width'], timeline[i, 3] / motion['height']) for i in keep]
        else:
            times = [(0, 1.0, 0.0, 0.0)]
        curve = bool(abs(example.get('bend', 0)) > 3 and sum((ch.isalnum() for ch in text)) >= 3 and (shape.shape == (len(example['text']), 3)) and np.isfinite(shape).all())
        outline = []
        if curve:
            pieces = []
            for ch in text:
                if ch in 'REDACTED_111' and pieces:
                    pieces[-1] += ch
                else:
                    pieces.append(ch)
            if len(pieces) < 2:
                curve = False
        if curve:
            widths = np.array([measure(z, title, main_size) for z in pieces])
            pad = max(0.012, float(np.median(widths)) * 0.15)
            length = np.cumsum(widths + pad) - widths / 2 - pad
            gap = (length - length[0]) / max(0.001, length[-1] - length[0])
            arc_length = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(shape[:, :2], axis=0), axis=1))]
            if arc_length[-1] <= 0:
                raise ValueError('REDACTED_118')
            path = np.stack([np.interp(gap, arc_length / arc_length[-1], line) for line in shape.T], axis=1)
            delta = (path[:, :2] - path[:, :2].mean(0)) / arc_length[-1] * (length[-1] - length[0])
            for word, (dx, dy), angle0 in zip(pieces, delta, path[:, 2]):
                outline.append((word, title, main_size, dx, dy * ratio, angle0, 0, True))
        else:
            ratio_small = min(main_size, max(10.4, main_size * 0.8))
            units = []
            if before:
                units.append((before, support, ratio_small, 0, False))
            tail = after.lstrip('REDACTED_119')
            attached = len(after) - len(tail)
            units.append((focus + after[:attached], title, main_size, event, True))
            if tail:
                units.append((tail, support, ratio_small, at(split + len(focus) + attached), False))
            widths = np.array([measure(t, ft, sz) for t, ft, sz, _, _ in units])
            pad = 0.018
            dxs = np.cumsum(widths + pad) - widths * 0.5 - pad - (sum(widths) + (len(widths) - 1) * pad) * 0.5
            phi = math.radians(tilt)
            for unit, dx in zip(units, dxs):
                word, ft, sz, offset, main = unit
                outline.append((word, ft, sz, dx * math.cos(phi), dx * math.sin(phi) * ratio, tilt, offset, main))

        def limits(scale):
            bounds = []
            for word, ft, sz, dx, dy, angle0, _, _ in outline:
                rad = math.radians(angle0)
                w = measure(word, ft, sz * scale)
                h = sz * scale / 300
                hw = 0.5 * (abs(math.cos(rad)) * w + abs(math.sin(rad)) * h / ratio)
                hh = 0.5 * (abs(math.sin(rad)) * w * ratio + abs(math.cos(rad)) * h)
                bounds.append([(xx + (dx * scale - hw) * mag, yy + (dy * scale - hh) * mag, xx + (dx * scale + hw) * mag, yy + (dy * scale + hh) * mag) for _, mag, xx, yy in times])
            z = np.asarray(bounds)
            return np.c_[z[:, :, :2].min(1), z[:, :, 2:].max(1)]
        base = limits(1.0)
        width0, height0 = base[:, 2:].max(0) - base[:, :2].min(0)
        fit = min(1.0, 0.821 / width0, 0.288 / height0)
        if min((q[2] for q in outline)) * fit < 7.8:
            raise ValueError('REDACTED_120')
        base = limits(fit)
        left, top = base[:, :2].min(0)
        right, bottom = base[:, 2:].max(0)
        if right - left > 0.86 or bottom - top > 0.306:
            raise ValueError('REDACTED_121')
        cx = float(np.clip(x, 0.068 - left, 0.932 - right))
        cy = float(np.clip(y, 1 / 3 + 0.012 - top, 2 / 3 - 0.012 - bottom))
        for (word, ft, sz, dx, dy, angle0, offset, main), area in zip(outline, base):
            dx, dy = (dx * fit, dy * fit)
            run(word, ft, offset, sz * fit, cx + dx, cy + dy, float(np.clip(angle0, -45.0, 45.0)), title_ink if main else backing, 30 if main else 24, intro if main and (not measured) else None, focus_run=main)
            layer = rows[-1]
            layer['box'] = (np.r_[cx, cy, cx, cy] + area + np.array([-0.011, -0.005, 0.011, 0.005])).tolist()
            if measured:
                keys = [k for k in times if k[0] < layer['end_us'] - layer['offset_us']]
                layer['keyframes'] = {'uniform_scale': [[int(t), round(float(s), 4)] for t, s, _, _ in keys], 'position_x': [[int(t), round(float(2 * (cx + dx * s + u) - 1), 6)] for t, s, u, _ in keys], 'position_y': [[int(t), round(float(1 - 2 * (cy + dy * s + v)), 6)] for t, s, _, v in keys]}
        if ''.join((r['text'] for r in rows)) != text:
            raise ValueError('REDACTED_122')
        return rows
    gap = vertical + 0.5 * support_size / 300 + 0.016
    replace = bool(before and (not after) and (event >= 360000) and (support_side == 'replace' or (support_side == 'below' and len(before) <= 3)))
    inline = bool(before and (not replace) and (not after) and (support_side == 'left') and (total + measure(before, support, support_size) + 0.05 < 0.84) and (abs(tilt) <= 8) and (abs(arc) <= 0.1))
    guard = 0.5 * support_size / 300 + 0.01
    lower = 1 / 3 + max(vertical + 0.003, guard + gap if before and (not replace) and (not inline) else 0.0)
    upper = 2 / 3 - max(vertical + 0.003, guard + gap if after else 0.0)
    if lower > upper:
        raise ValueError('REDACTED_123')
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
                run(before[:first], support, 0, support_size + 0.5, lead_x, lead_y, 0, backing, 25, 'REDACTED_68', until=at(first))
        run(before[border:], support, at(border), support_size, lead_x, lead_y, 0, backing, 26, 'REDACTED_68' if not border else None, until=event if replace else None)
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
        run(after, support, at(split + len(focus)), support_size, x, y + gap, 0, backing, 26, 'REDACTED_68')
    if ''.join((k['text'] for k in rows)) != text:
        raise ValueError('REDACTED_124')
    return rows
