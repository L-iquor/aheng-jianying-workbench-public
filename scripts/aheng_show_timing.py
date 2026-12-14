from pathlib import Path
import numpy as np

def decode(path, start, end, label_reader=None):
    import av
    with av.open(str(path)) as stream:
        v, a = (stream.streams.video[0], stream.streams.audio[0])
        v.thread_count = 3
        if start > 0:
            stream.seek(max(0, round(start * 1000000.0) - 200000))
        res = av.AudioResampler(format='flt', layout='mono', rate=16000)
        audio = np.zeros(round((end - start) * 16000), dtype=np.float32)
        frames = []
        times = []
        last = None
        passed = set()
        covered = np.zeros(len(audio), bool)
        for packet in stream.demux(v, a):
            if packet.dts is not None and float(packet.dts * packet.time_base) > end + 0.5:
                passed.add(packet.stream.index)
                if len(passed) == 2:
                    break
            for fr in packet.decode():
                if isinstance(fr, av.VideoFrame):
                    if fr.time < start or fr.time >= end:
                        continue
                    if label_reader is not None:
                        label_reader(fr)
                    if times and fr.time - times[-1] < 0.06:
                        continue
                    gray = fr.to_ndarray(width=128, height=200, format='gray')
                    strip = gray[53:72, 8:120].astype(np.float32)
                    diff = np.abs(strip - last) if last is not None else np.zeros_like(strip)
                    frames.append([diff.mean(), np.percentile(diff, 90)])
                    times.append(fr.time)
                    last = strip
                else:
                    for chunk in res.resample(fr):
                        off = round((chunk.time - start) * 16000)
                        lo = max(0, off)
                        hi = min(len(audio), off + chunk.samples)
                        if lo < hi:
                            covered[lo:hi] = True
                            audio[lo:hi] = chunk.to_ndarray().ravel()[lo - off:hi - off]
    if not covered.all():
        audio = audio[:int(covered.argmin())]
    if len(audio) < 1600 or len(times) < 3 or (not audio.any()):
        return ([], np.empty((0, 4)))
    p = audio[:len(audio) // 1600 * 1600].reshape(-1, 1600)
    level = 10 * np.log10(1e-09 + np.mean(p ** 2, axis=1))
    high = 10 * np.log10(1e-09 + np.mean(np.diff(p, axis=1) ** 2, axis=1)) - level
    cut = np.arange(1, len(level) + 1) / 10 + start
    indices = np.searchsorted(times, cut, side='left') - 1
    motion = np.log1p(np.asarray(frames)[np.maximum(indices, 0)])
    return (cut, np.column_stack((level, high, motion)))

def features(x):
    if len(x) < 20:
        return np.empty((0, 12))
    windows = np.lib.stride_tricks.sliding_window_view(x, 20, axis=0)
    current = windows[:, :, -3:].mean(2)
    previous = windows[:, :, -9:-3].mean(2)
    older = windows[:, :, :-9].mean(2)
    spread = windows.std(2) + np.array([2.0, 1.0, 0.25, 0.25])
    return np.column_stack(((current - previous) / spread, (previous - older) / spread, (windows[:, :, -1] - current) / spread))

def fit(clock, values, onset_seconds):
    t = np.asarray(clock)[19:]
    labels = np.asarray(onset_seconds, dtype=float)
    ids = np.searchsorted(t, labels, side='left') - 1
    if not len(ids) or min(ids) < 0 or max(labels) > t[-1]:
        raise ValueError('REDACTED_1')
    x = features(values)
    mean = x.mean(0)
    scale = x.std(0)
    negative = np.min(np.abs(t[:, None] - labels[None, :]), axis=1) > 0.6
    if negative.sum() < 2 or (scale < 1e-09).any() or (not np.isfinite(x).all()):
        raise ValueError('REDACTED_2')
    x = (x - mean) / scale
    delta = x[ids].mean(0) - x[negative].mean(0)
    coef = np.linalg.solve(np.cov(x[negative].T) + np.eye(x.shape[1]), delta)
    return dict(mean=mean.tolist(), scale=scale.tolist(), coef=coef.tolist())

def predict(x, params):
    return (features(x) - params['mean']) / params['scale'] @ np.asarray(params['coef'])

def refine(times, spans, clock, scores):
    if not len(scores):
        return (times, [])
    clock = np.rint(clock * 1000000.0).astype(np.int64)
    chosen = list(times)
    proof = []
    for i in range(1, len(times) - 1):
        at = times[i]
        gap = next(((a, b) for a, b in spans if a < at < b), None)
        if not gap:
            continue
        radius = min(350000, (at - times[i - 1]) // 3, (times[i + 1] - at) // 3, at - gap[0] - 80000, gap[1] - at - 80000)
        if radius < 100000:
            continue
        lo, hi = np.searchsorted(clock, [at - radius, at + radius + 1])
        if hi - lo < 2:
            continue
        j = lo + int(np.argmax(scores[lo:hi]))
        if scores[j] <= 0:
            continue
        chosen[i] = int(clock[j])
        proof.append(dict(requested_us=at, observed_us=chosen[i], score=round(float(scores[j]), 4)))
    return (chosen, proof)

def follow_gesture(views, proof, start, end, clock, values):
    if end - start < 1500000 or len(clock) < 3:
        return (views, proof)
    marked = {m['observed_us'] for m in proof}
    early = [t for t in views if start < t <= start + 600000]
    if len(early) < 2 or early[-1] - early[-2] > 250000 or early[-1] in marked:
        return (views, proof)
    spare = early[-1]
    retained = [t for t in views if t != spare]
    us = np.rint(np.asarray(clock) * 1000000.0).astype(np.int64)
    motion = values[:, 2]
    sustained = np.median(np.lib.stride_tricks.sliding_window_view(motion, 3), axis=1)
    local = (us > start) & (us < end)
    if local.sum() < 5:
        return (views, proof)
    threshold = max(0.25, float(np.median(motion[local])), float(motion[np.argmin(abs(us - spare))]))
    where = [i for i in range(1, len(us) - 1) if start + 600000 <= us[i] < min(end - 250000, views[-1]) and sustained[i - 1] > threshold and all((abs(t - us[i]) >= 300000 for t in retained))]
    if not where:
        return (views, proof)
    i = max(where, key=lambda j: sustained[j - 1])
    t = int(us[i])
    return (sorted(retained + [t]), proof + [dict(requested_us=spare, observed_us=t, motion_log=round(float(sustained[i - 1]), 4), basis='sustained_reply_movement')])

def align_views(path, rows, span, times, params, *, reply_id=None):
    a, b = (span['start_us'], span['end_us'])
    cursor = a
    spans = []
    for r in rows:
        if r['start_us'] - cursor >= 600000:
            spans.append((cursor, r['start_us']))
        cursor = max(cursor, r['end_us'])
    if b - cursor >= 600000:
        spans.append((cursor, b))
    if not spans:
        return (times, [])
    clock, x = decode(path, max(0, a - 2000000) / 1000000.0, b / 1000000.0)
    chosen, proof = refine(times, spans, clock[19:], predict(x, params))
    views = bracket_actions(chosen, proof, spans)
    if reply_id:
        row = next((r for r in rows if r['id'] == reply_id))
        gap = next(((u, v) for u, v in spans if u == row['end_us']), None)
        if gap:
            return follow_gesture(views, proof, *gap, clock, x)
    return (views, proof)

def bracket_actions(times, proof, spans, limit=16):
    views = list(times)
    for move in sorted(proof, key=lambda m: -m['score']):
        at = move['observed_us']
        start, end = next(((a, b) for a, b in spans if a < at < b))
        if end - start < 1200000:
            continue
        offsets = []
        for sign, bound in ((-1, start), (1, end)):
            reach = sign * (bound - at)
            if reach < 350000 or any((0 < sign * (t - at) <= 650000 for t in views)):
                continue
            offsets.append(at + sign * min(500000, reach - 100000))
        if len(views) + len(offsets) <= limit:
            views.extend(offsets)
    return sorted(views)

def contextual_features(x):
    if len(x) < 31:
        return np.empty((0, 48))
    z = np.lib.stride_tricks.sliding_window_view(x, 31, axis=0)
    scale = z.std(axis=2) + np.array([2.0, 1.0, 0.25, 0.25])
    blocks = [z[:, :, a:b] for a, b in ((0, 9), (9, 13), (13, 16), (16, 19), (19, 23), (23, 31))]
    m = [b.mean(2) for b in blocks]
    contrasts = [(b - a) / scale for a, b in zip(m, m[1:])]
    motion = [(b.std(2) - z.std(2)) / scale for b in blocks]
    return np.column_stack(contrasts + motion + [(m[-1] - m[0]) / scale])
