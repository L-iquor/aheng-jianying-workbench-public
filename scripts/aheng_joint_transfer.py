from __future__ import annotations
import numpy as np
SR = 24000
SOUND_WINDOW = 24000

def _norm(x, axis=-1):
    return x / np.maximum(np.linalg.norm(x, axis=axis, keepdims=True), 1e-07)

def audio_features(data, sample_rate=SR):
    if sample_rate != SR:
        raise ValueError('REDACTED_1')
    x = np.asarray(data, dtype=np.float32)
    if x.ndim == 1:
        x = x[None, :]
    if x.ndim != 2 or x.shape[-1] < 240 or (not np.isfinite(x).all()):
        raise ValueError('REDACTED_2')
    x = np.pad(x[:, :SOUND_WINDOW], ((0, 0), (0, max(0, SOUND_WINDOW - x.shape[-1]))))
    rms = np.sqrt(np.mean(x * x, axis=1, keepdims=True))
    x = x / np.maximum(rms, 1e-06)
    patches = np.lib.stride_tricks.sliding_window_view(x, 480, axis=-1)[:, ::240]
    ft = np.abs(np.fft.rfft(patches * np.hanning(480).astype('f'), axis=-1)).astype('f')
    ft *= 1 / 60.0
    edges = np.array([1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 14, 17, 20, 24, 29, 35, 42, 50, 60, 72, 86, 103, 124, 149, 179, 215])
    mag = np.sqrt(np.add.reduceat(ft ** 2, edges, axis=-1) / np.diff(np.r_[edges, 241]))
    raw = np.log1p(2.0 * mag)
    floor = np.percentile(raw, 30, axis=1, keepdims=True)
    fg = np.maximum(0.0, raw - floor)
    burst = np.maximum(0.0, np.diff(fg, axis=1, prepend=fg[:, :1]))
    attack = np.sqrt(np.mean(patches ** 2, axis=2))
    env = np.stack([attack, fg.mean(2), fg[:, :, 10:].mean(2), burst.mean(2)], axis=1)
    peak = np.argmax(env[:, 1, :], axis=1)
    near = np.arange(len(attack[0]))[None, :] - peak[:, None]
    local = (np.abs(near) <= 4).astype('f')
    stats = np.stack([raw.mean(1), fg.mean(1), fg.max(1), burst.max(1), raw[:, :24].max(1), (fg * local[..., None]).sum(1), fg[:, :26].mean(1), fg[:, 26:55].mean(1), np.log1p(ft[:, :, :208].max(1).reshape(len(x), 26, 8).mean(-1))], axis=1)
    activity = np.mean(attack > attack.max(1, keepdims=True) * 0.15, axis=1)
    shape = np.stack([activity, peak / 100.0, attack.max(1) / 8.0, (attack[:, :24] ** 2).mean(1), fg.mean((1, 2)), burst.max((1, 2))], axis=1)
    fine = np.log1p(ft[:, :, 1:201]).reshape(len(x), 99, 50, 4).max(-1)
    fine = np.maximum(0.0, fine - np.median(fine, axis=1, keepdims=True))
    patch = fine.reshape(len(x), 33, 3, 50).max(2)
    return dict(spectrum=_norm(stats).astype('f'), envelope=_norm(env).astype('f'), structure=_norm(patch.reshape(len(x), -1)).astype('f'), shape=shape.astype('f'))

def audio_comparisons(query, bank):
    stats = np.einsum('REDACTED_3', query['spectrum'], bank['spectrum'])
    env = np.einsum('REDACTED_3', query['envelope'], bank['envelope'])
    shape = -np.abs(query['shape'][:, None, :] - bank['shape'][None, :, :])
    struct = (query['structure'] @ bank['structure'].T)[..., None]
    return np.concatenate([stats, env, shape, struct, stats[:, :, 1:4] * env[:, :, 1:4], struct * env[:, :, 1:3]], axis=2)

def linear_scores(x, model):
    w = np.asarray(model['weights'], dtype='f')
    if w.ndim != 1 or x.shape[-1] != len(w) or (not np.all(np.isfinite(x))):
        raise ValueError('REDACTED_4')
    return x @ w

def nearby_sounds(mix, stem, bank, ids, head, *, eligible=None, limit=6):
    q = audio_comparisons(audio_features(mix), bank)
    scores = linear_scores(q, head)
    if stem is not None:
        other = linear_scores(audio_comparisons(audio_features(stem), bank), head)
        scores = 0.42 * scores + 0.58 * other
    ids = tuple(ids)
    if len(ids) != len(set(ids)) or len(ids) != scores.shape[1]:
        raise ValueError('REDACTED_5')
    if not 1 <= limit <= 8:
        raise ValueError('REDACTED_6')
    allowed = set(ids if eligible is None else eligible)
    return [[{'material_id': ids[i], 'similarity': float(s[i])} for i in np.argsort(-s, kind='stable') if ids[i] in allowed][:limit] for s in scores]

class LocalWindows:

    def __init__(self, model_file):
        import cv2
        import hashlib
        from pathlib import Path
        blob = Path(model_file).read_bytes()
        if hashlib.sha256(blob).hexdigest() != 'REDACTED_7':
            raise ValueError('REDACTED_8')
        self.net = cv2.dnn.readNetFromONNX(str(model_file), cv2.dnn.ENGINE_CLASSIC) if hasattr(cv2.dnn, 'ENGINE_CLASSIC') else cv2.dnn.readNetFromONNX(str(model_file))
        self.layer = next((k for k in self.net.getLayerNames() if k.endswith('concat7')))

    def feature_map(self, frame):
        import cv2
        rgb = cv2.resize(frame, (224, 396), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype('f') / 255.0
        z = (rgb - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
        spans = []
        for patch in (z[:224], z[-224:]):
            self.net.setInput(patch.transpose(2, 0, 1).astype('f')[None])
            spans.append(self.net.forward(self.layer)[0].transpose(1, 2, 0))
        m = np.concatenate([spans[0][:-1], spans[1][1:]])
        if m.shape[-1] != 512 or min(m.shape[:2]) < 7:
            raise ValueError('REDACTED_9')
        return np.sqrt(np.maximum(m, 0))

    def patches(self, frames):
        import cv2

        def pool(m):
            return _norm(np.stack([[block.mean((0, 1)) for block in np.array_split(row, 3, axis=1)] for row in np.array_split(m, 5, axis=0)]))
        return np.stack([pool(self.feature_map(frame)) for frame in frames]).astype('f')

    def encode(self, *, source, frames, pts, audio, sample_rate, start, end, role):
        import cv2
        if len(pts) < 2:
            raise ValueError('REDACTED_10')
        idx = sorted(set([0, len(pts) - 1] + np.searchsorted(pts, np.arange(start, end, 0.25)).clip(0, len(pts) - 1).tolist()))
        pcm = np.asarray(audio, dtype='f')
        features = np.empty((0, 241), 'f')
        if len(pcm) >= 480:
            x = np.lib.stride_tricks.sliding_window_view(pcm, 480)[::240]
            features = np.log1p(np.abs(np.fft.rfft(x * np.hanning(480).astype('f'), axis=-1))).astype('f')
        return dict(source=source, role=role, pts=np.asarray(pts), local_indices=idx, local=self.patches(frames[idx]), motion=visible_dynamics(frames), spectra=features, sample_rate=sample_rate, samples=len(pcm), start=start, end=end)

def visible_dynamics(frames):
    import cv2
    gray = []
    lab = []
    for f in frames:
        small = cv2.resize(f, (90, 160), interpolation=cv2.INTER_AREA)
        gray.append(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY))
        lab.append(cv2.cvtColor(small, cv2.COLOR_BGR2LAB).astype('f'))
    positions = np.indices((160, 90)).transpose(1, 2, 0)[:, :, ::-1].astype('f') - [45.0, 80.0]
    unit = _norm(positions)
    distance = np.linalg.norm(positions, axis=-1)
    values = []
    for i in range(1, len(gray)):
        f = cv2.calcOpticalFlowFarneback(gray[i - 1], gray[i], None, 0.5, 2, 15, 2, 5, 1.2, 0)
        mag = np.linalg.norm(f, axis=2)
        radial = np.sum(f * unit, axis=-1)
        dy = lab[i] - lab[i - 1]
        change = np.abs(dy[:, :, 0])
        area = change > 25
        edge = distance > 48
        texture = cv2.Laplacian(gray[i], cv2.CV_32F)
        confidence = max(0.08, 1.0 - area.mean() * 1.45)
        values.append([*np.median(f.reshape(-1, 2), axis=0) / 5, np.median(radial) / 6, np.mean(mag) / 8, np.percentile(mag, 90) / 10, np.mean(change) / 64, np.mean(dy[:, :, 0]) / 40, np.abs(dy[:, :, 1:]).mean() / 15, area.mean(), area[edge].mean(), area[~edge].mean(), np.mean(np.abs(texture)) / 40, np.mean(np.diff(f, axis=0) ** 2) ** 0.5, confidence])
    return np.asarray(values, dtype='f')

def dynamics_descriptor(dynamics):
    d = np.asarray(dynamics, dtype='f')
    if len(d) == 0:
        raise ValueError('REDACTED_11')
    w = d[:, -1:]
    return np.r_[np.average(d[:, :-1], axis=0, weights=w[:, 0]), np.percentile(abs(d[:, :-1]) * w, 82, axis=0), np.std(d[:, :-1] * w, axis=0)].astype('f')

def _file_digest(path):
    import hashlib
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()

def scoped_sound_catalog(existing, *, usage_scope, file, comparison_preview=None):
    import json, hashlib
    from pathlib import Path
    if usage_scope not in ('commercial', 'noncommercial'):
        raise ValueError('REDACTED_12')
    result = {k: r for k, r in existing.items() if r.get('selectable_by_exact_id') and r.get('production_selectable') is not False and (usage_scope == 'noncommercial' or (r.get('usage_scope') != 'noncommercial' and r.get('commercial') is not False))}
    aliases = {}
    if usage_scope == 'commercial' or not Path(file).is_file():
        return (result, aliases)
    verified = {}
    if comparison_preview:
        path = Path(comparison_preview['path'])
        if comparison_preview.get('usage_scope') != 'noncommercial' or not path.is_file() or _file_digest(path) != comparison_preview['video']:
            raise ValueError('REDACTED_13')
        verified = {str(x['meta']): x['sha256'] for x in comparison_preview['evidence'] if x.get('audible_candidate') and x.get('wave_match', 0) > 0.58}
    saved = {}
    for k, r in result.items():
        source = Path(r['path'])
        if source.is_file():
            saved[hashlib.sha256(source.read_bytes()).hexdigest()] = k
    for row in json.loads(Path(file).read_bytes()).get('native_acquisitions', []):
        if row.get('status') != 'acquired' or row.get('native_effect_type') != 3 or row.get('paid_type') != 'free':
            continue
        p = Path(row['local_path'])
        if not p.is_file() or not row.get('duration_us'):
            continue
        content = p.read_bytes()
        if not content or (row.get('md5') and hashlib.md5(content).hexdigest() != str(row['md5']).lower()):
            continue
        digest = hashlib.sha256(content).hexdigest()
        native_id = str(row['resource_id'])
        if digest in saved:
            aliases[native_id] = saved[digest]
            continue
        comparison_only = row.get('production_selectable') is False
        if comparison_only and (verified.get(native_id) != digest or row.get('next_required') != 'check_actual_native_render'):
            continue
        key = 'acquired_' + native_id
        if key in result:
            raise ValueError('REDACTED_14')
        result[key] = dict(material_id='REDACTED_15' + key, name=row['name'], path=str(p.resolve()), native_resource_id=native_id, comparison_only=comparison_only, duration_us=int(row['duration_us']), source_start_us=0, availability='executable_local_file', selectable_by_exact_id=True, actual_listening=bool(row.get('actual_listening')), usage_scope='noncommercial', apply_only_when='REDACTED_16'.join(row.get('usage_conditions', [])), commercial=bool(row.get('commercial')), selection_basis='native_catalog_label_and_decoded_media_not_listening')
        from scripts.jianying.reiyo_sound_media import measure_sound_resource
        result[key].update(measure_sound_resource(p))
        result[key]['duration_us'] = min(result[key]['duration_us'], result[key]['measurement']['file_duration_us'])
        aliases[native_id] = saved[digest] = key
    return (result, aliases)

def spatial_descriptor(codes):
    patches = np.asarray(codes, dtype='f')
    if patches.ndim != 4 or patches.shape[1:3] != (5, 3) or len(patches) < 2:
        raise ValueError('REDACTED_17')
    background = _norm(np.concatenate([patches[:, 0], patches[:, -1]], 1).mean(1))
    center = patches[:, 1:4, 1]
    object_vec = _norm(center.mean(1))
    position = (patches * object_vec[:, None, None]).sum(-1)
    contrast = 1.0 - (patches * background[:, None, None]).sum(-1)
    m = np.maximum(0.0, contrast) * np.maximum(0.0, position)
    density = m / np.maximum(1e-06, m.sum((1, 2), keepdims=True))
    yy, xx = np.indices((5, 3), dtype='f')
    cx = (density * (xx - 1)).sum((1, 2))
    cy = (density * (yy - 2) / 2.0).sum((1, 2))
    continuity = (object_vec[1:] * object_vec[:-1]).sum(1)
    return np.array([np.mean(m[:, 1:4, 1]), np.mean(m[:, [0, 4]]), np.std(position), np.mean(density[:, 1:4, 1].sum(1)), np.mean(np.abs(cx)), np.mean(np.abs(cy)), np.std(cx) + np.std(cy), np.median(continuity), np.percentile(continuity, 15), np.mean((np.diff(object_vec, axis=0) ** 2).sum(-1)), np.mean((np.diff(patches, axis=1) ** 2).sum(-1)), np.mean(contrast)], dtype='f')

def picture_features(frames, encoder, *, codes=None):
    import cv2
    if codes is None:
        codes = encoder.patches(frames)
    g = np.stack([cv2.cvtColor(cv2.resize(f, (144, 256), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype('f') for f in frames])
    focus = np.stack([np.abs(cv2.Laplacian(v, cv2.CV_32F)) for v in g])
    sharp = focus[:, 45:189, 22:122].mean((1, 2))
    detail = focus.mean((1, 2))
    dy = visible_dynamics(frames)
    flow = dy[:, :2]
    motion = np.linalg.norm(flow, axis=-1)
    texture = np.log1p(np.array([np.median(sharp), np.percentile(sharp, 15), np.mean(detail), np.std(detail), np.median(abs(sharp - detail))], dtype='f'))
    smooth = np.array([np.mean(motion), np.max(motion), np.mean(dy[:, 4]), np.mean(abs(np.diff(flow, axis=0))) if len(flow) > 1 else 0, np.std(dy[:, 2]), np.mean(dy[:, 8]), np.min(dy[:, -1]), np.mean(g < 12), np.mean(g > 249), np.std(g) / 128.0], dtype='f')
    return np.r_[spatial_descriptor(codes), texture, smooth]

def same_subject_views(frames, *, subject_box, width, height, max_scale=1.25):
    import cv2
    identity = dict(scale_x=1.0, scale_y=1.0, transform_x=0.0, transform_y=0.0)
    yield (identity, frames)
    if not subject_box or min(width, height) < 720:
        return
    left, top, right, bottom = map(float, subject_box)
    if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
        raise ValueError('REDACTED_18')
    extent = max(right - left, bottom - top)
    scale = min(max_scale, width / 860, height / 1500, 1.0 / (extent + 0.085))
    if scale < 1.045:
        return
    scale = round(scale, 3)
    extent = 1.0 / scale
    x0 = float(np.clip((left + right) / 2 - extent * 0.5, 0.0, 1.0 - extent))
    y0 = float(np.clip((top + bottom) / 2 - extent * 0.48, 0.0, 1.0 - extent))
    if x0 > left or y0 > top or x0 + extent < right or (y0 + extent < bottom):
        return
    view = dict(scale_x=scale, scale_y=scale, transform_x=(1.0 - 2 * x0) * scale - 1.0, transform_y=1.0 - (1.0 - 2 * y0) * scale)
    h, w = frames.shape[1:3]
    crop = np.stack([cv2.resize(f[round(y0 * h):round((y0 + extent) * h), round(x0 * w):round((x0 + extent) * w)], (w, h), interpolation=cv2.INTER_LINEAR) for f in frames])
    yield (view, crop)

def paired_fit(good_bad, development, *, columns, regularizers=(0.025, 0.2, 1.0)):
    from sklearn.linear_model import LogisticRegression

    def samples(pairs):
        x = np.asarray([g['good'] for g in pairs], dtype='f') - np.asarray([g['bad'] for g in pairs], dtype='f')
        keys = [g['group'] for g in pairs]
        weights = np.array([1.0 / keys.count(k) for k in keys], dtype='f')
        return (x[:, columns], weights / weights.mean())
    if not good_bad or not development or {p['group'] for p in good_bad} & {p['group'] for p in development}:
        raise ValueError('REDACTED_19')
    train, weights = samples(good_bad)
    dev, wdev = samples(development)
    scale = np.maximum(0.04, np.sqrt(np.average(train ** 2, 0, weights=weights)))
    best = None
    for c in regularizers:
        z = train / scale
        fit = LogisticRegression(C=c, fit_intercept=False, max_iter=250)
        fit.fit(np.r_[z, -z], np.repeat([1, 0], len(z)), sample_weight=np.r_[weights, weights])
        w = fit.coef_[0] / scale
        value = float(np.average(np.logaddexp(0, -dev @ w), weights=wdev))
        if best is None or value < best[0] - 0.01:
            best = (value, c, w)
    loss, c, w = best
    expanded = np.zeros(len(good_bad[0]['good']))
    expanded[columns] = w
    return dict(weights=expanded.tolist(), regularization=c, development_pairs=len(dev), development_correct=int((dev @ w > 1e-05).sum()), training_pairs=len(train), training_groups=len(set((p['group'] for p in good_bad))), development_groups=len(set((p['group'] for p in development))))

def transition_descriptor(frames, pts, audio, sample_rate=SR):
    import cv2
    if len(frames) != len(pts) or len(pts) < 7 or np.any(np.diff(pts) <= 0):
        raise ValueError('REDACTED_20')
    t = np.asarray(pts, dtype='f')
    y = np.asarray(audio, dtype='f')
    if y.ndim != 1 or len(y) < 0.55 * sample_rate or (not np.isfinite(y).all()):
        raise ValueError('REDACTED_21')
    g = np.stack([cv2.resize(f, (72, 128), interpolation=cv2.INTER_AREA) for f in frames]).astype('f') / 255.0
    d = np.abs(np.diff(g, axis=0))
    move = d.mean((1, 2, 3))
    mid = d[:, 22:106, 9:63].mean((1, 2, 3))
    broad = (d.mean(3) > 0.11).mean((1, 2))
    acceleration = np.abs(np.diff(move))
    frame_width = max(120, round(0.04 * sample_rate))
    step = max(40, round(0.02 * sample_rate))
    bands = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(y, frame_width)[::step] * np.hanning(frame_width).astype('f'), axis=-1)).astype('f')
    energy = np.log1p(bands / max(np.percentile(bands, 70), 1e-05))
    attack = np.maximum(0, np.diff(energy, axis=0, prepend=energy[:1])).mean(1)
    ticks = (np.arange(len(attack)) * step + 0.5 * frame_width) / sample_rate
    windows = np.abs(t[1:, None] - ticks[None, :]) <= 0.13
    peak = np.max(np.where(windows, attack, 0.0), axis=1)
    pulse = np.clip((peak - np.median(attack)) / max(0.01, np.percentile(attack, 92)), 0, 2)
    motion = np.minimum(1.0, mid * 4.0 + broad * 0.65)
    still = np.clip(1.0 - move / 0.009, 0.0, 1.0)

    def weighted(signal, weights):
        return float(np.sum(signal * weights) / max(1e-06, weights.sum()))
    scalars = [np.mean(move), np.std(move), np.percentile(mid, 90), np.mean(broad), np.mean(acceleration), np.mean(still), np.mean(still[1:] * still[:-1])]
    together = [weighted(pulse, motion), weighted(pulse, broad), weighted(motion, pulse), weighted(still, pulse), weighted(still[:-1] * motion[1:], pulse[1:]), weighted(np.minimum(1.0, acceleration * 6.0), pulse[1:])]
    return np.asarray(scalars + together, dtype='f')
BUNDLE_COLUMNS = ('sound_activity', 'sound_peak', 'focus_fraction', 'letter_height', 'blackout', 'effect_area', 'subject_visible', 'subject_size', 'texture', 'focus_sound', 'motion_sound', 'sound_text', 'sound_effect', 'word_on_subject', 'effect_on_subject', 'speech_buried', 'speech_masks_cue', 'voice_music', 'focus_quote', 'timed_reveal', 'sound_beyond', 'motion_on_subject', 'accent_coincidence', 'clarity_on_subject', 'plate_rhythm')
INTERACTION_START = 9

def _peak_rms(data):
    z = np.asarray(data, dtype='f').reshape(-1)
    if len(z) < 240 or not np.isfinite(z).all():
        raise ValueError('REDACTED_22')
    frames = z[:len(z) // 240 * 240].reshape(-1, 240)
    return np.sqrt(np.mean(frames ** 2, axis=1) + 1e-10)

def _coincide(a, b):
    if a is None or b is None:
        return 0.0
    delay = abs(a - b)
    return 1.0 if delay <= 0.22 else 0.5 if delay < 0.37 else 0.0

def _rect_cover(box, cover):
    l, t, r, b = box
    x, y, u, v = cover
    return max(0, min(r, u) - max(l, x)) * max(0, min(b, v) - max(t, y)) / max(0.0001, (r - l) * (b - t))

def preview_relation(plate, changed, box):
    if plate is None or changed is None:
        return (0.0, 0.0, 0.0)
    a, b = (np.asarray(plate, dtype='f'), np.asarray(changed, dtype='f'))
    if a.shape != b.shape or a.ndim != 4 or a.shape[-1] != 3 or (len(a) < 2):
        raise ValueError('REDACTED_23')
    delta = np.abs(a - b).mean(-1) / 255.0
    black = ((b.mean(-1) < 12) & (a.mean(-1) > 35)).mean((1, 2))
    l, t, r, h = np.clip(box, 0.0, 1.0)
    local = delta[:, int(t * a.shape[1]):max(1, int(h * a.shape[1])), int(l * a.shape[2]):max(1, int(r * a.shape[2]))]
    return (float(black.max()), float(delta.mean()), float(local.mean()) if local.size else 0.0)

def joint_descriptor(*, frames, pts, subject_box, spoken, keyword, cue_text, focus_at, title_at, title_box, effect_at, preview, voice, music, sound, sound_at, action_at=None, sample_rate=SR):
    import cv2
    t = np.asarray(pts, dtype='f')
    if sample_rate != SR or len(frames) < 2 or len(frames) != len(t) or np.any(np.diff(t) <= 0):
        raise ValueError('REDACTED_24')
    if not keyword or keyword not in spoken or (not len(voice)):
        raise ValueError('REDACTED_25')
    box = tuple(map(float, subject_box))
    l, top, r, b = box
    if not (r > l and b > top and np.isfinite(box).all()):
        raise ValueError('REDACTED_26')
    area = (r - l) * (b - top)
    visible = _rect_cover(box, (0.0, 0.0, 1.0, 1.0))
    y, x = np.asarray(frames).shape[1:3]
    roi = np.asarray(frames)[:, max(0, int(top * y)):max(0, min(y, int(b * y))), max(0, int(l * x)):max(0, min(x, int(r * x)))]
    if roi.shape[1] < 3 or roi.shape[2] < 3:
        raise ValueError('REDACTED_27')
    g = np.stack([cv2.cvtColor(cv2.resize(im, (80, 80), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for im in roi]).astype('f')
    detail = float(np.median([np.abs(cv2.Laplacian(im, cv2.CV_32F)).mean() for im in g])) / 35.0
    movement = np.abs(np.diff(g, axis=0)).mean((1, 2)) / 40.0
    motion = np.minimum(1.0, movement)
    flow_time = float(t[1 + int(np.argmax(motion))])
    covered = min(1.0, _rect_cover(box, title_box) * 4.0)
    v = _peak_rms(voice)
    a = _peak_rms(sound)
    if len(music) != len(voice):
        raise ValueError('REDACTED_28')
    m = _peak_rms(music)
    peak = float(a.max())
    offset = int(np.argmax(a >= max(0.0001, peak * 0.48)))
    onset = sound_at + offset * 0.01
    duration = len(voice) / float(SR)
    before = max(0, round((onset - 0.11) * 100))
    after = min(len(v), round((onset + 0.23) * 100))
    active = v[before:after]
    speech = max(0.02, float(np.percentile(v, 75)) * 0.45, float(np.percentile(active, 70)) if len(active) else 0.0)
    ratio = peak / speech
    music_ratio = float(np.percentile(m, 75)) / max(0.02, float(np.percentile(v, 75)))
    black, area_change, hide = preview_relation(*preview, box)
    matched = _coincide(onset, focus_at)
    quote = float(bool(cue_text) and (cue_text in keyword or keyword in cue_text))
    feat = np.asarray([np.mean(a >= max(0.0001, 0.15 * peak)), min(peak, 1.0), len(keyword) / len(spoken), title_box[3] - title_box[1], black, area_change, visible, min(1.0, area), min(1.0, detail), matched, _coincide(onset, action_at), _coincide(onset, title_at), _coincide(onset, effect_at), covered, hide, min(1.0, max(0.0, ratio - 0.64)), max(0.0, 0.16 - ratio) * 5.0, min(1.0, max(0.0, music_ratio - 0.52)), quote, _coincide(title_at, focus_at) if title_at is not None else 0.0, float(onset > duration + 0.08 or onset < -0.08), _coincide(flow_time, focus_at) * float(np.mean(motion)), matched * quote * max(0.0, 1.0 - black), min(1.0, detail) * visible * (1.0 - covered), _coincide(flow_time, onset) * float(np.percentile(motion, 75))], dtype='f')
    if len(feat) != len(BUNDLE_COLUMNS) or not np.all(np.isfinite(feat)):
        raise ValueError('REDACTED_29')
    return feat

def rank_bundles(options, model):
    if tuple(model.get('columns', ())) != BUNDLE_COLUMNS:
        raise ValueError('REDACTED_30')
    if not 2 <= len(options) <= 3:
        raise ValueError('REDACTED_31')
    scores = []
    identities = set()
    clocks = set()
    for option in options:
        key = option['candidate_id']
        if key in identities or not option['events']:
            raise ValueError('REDACTED_32')
        identities.add(key)
        clocks.add((option['speech_sha'], tuple(((e['anchor_id'], e['start_us'], e['end_us'], e['inputs']['spoken']) for e in option['events']))))
        values = np.stack([joint_descriptor(**e['inputs']) for e in option['events']])
        event_scores = linear_scores(values, model)
        scores.append(dict(candidate_id=key, score=float(event_scores.mean()), local=event_scores.tolist()))
    if len(clocks) != 1:
        raise ValueError('REDACTED_33')
    winner = max(range(len(options)), key=lambda i: scores[i]['score'])
    return (options[winner]['plan'], dict(scores=scores, winner=options[winner]['candidate_id']))
