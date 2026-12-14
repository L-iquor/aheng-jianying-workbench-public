import collections
import hashlib
import json
from pathlib import Path
import re

def _measure(rgb, wave):
    import numpy as np
    g = rgb.astype('f').mean(-1)
    e = np.abs(np.diff(g, axis=0)).mean((1, 2))
    env = np.sqrt((wave[:len(wave) // 320 * 320].reshape(-1, 320) ** 2).mean(1) + 1e-09)
    return np.array([g.std() / 60, np.median(e) / 16, np.quantile(e, 0.9) / 45, env.std() / env.mean(), np.mean(np.abs(np.diff(env))) / env.mean(), np.mean(np.diff(np.signbit(wave))) * 10])

def score(model, speech, media):
    import numpy as np
    s = re.sub('REDACTED_1', '', speech)
    counts = collections.Counter((s[i:i + k] for k in (1, 2) for i in range(len(s) - k + 1)))
    v = np.array([counts.get(w, 0) for w in model['words']], float)
    z = np.clip((np.asarray(media) - model['mean']) / model['sd'], -2, 2)
    feedback = model.get('feedback_weights', {})
    correction = sum((feedback.get(w, 0) * n for w, n in counts.items() if len(w) == 2))
    correction /= np.sqrt(max(1, sum((n * n for w, n in counts.items() if len(w) == 2))))
    return float(np.r_[v / (np.linalg.norm(v) + 1e-08), z * 0.1, 0.25] @ model['weights'] + correction)

def _turn_splits(seg, voice, anchors):
    if seg.get('tts_backend') != 'multi_voice_dialogue' or not any((re.search('REDACTED_2', a['text'], re.S) for a in anchors)):
        return anchors
    try:
        path = Path(voice['path'])
        receipt = json.loads(path.with_suffix('.alignment-evidence.json').read_bytes())
        stat = path.stat()
        identity = receipt['identity']
        source = identity['audio']
        partition = receipt['synthesis_partition']
        blocks = partition['blocks']
        rate = float(voice.get('playback_rate', 1))
        if Path(source['path']) != path or source['bytes'] != stat.st_size or source['modified_ns'] != stat.st_mtime_ns or (rate <= 0) or (not 0.9 <= partition['waveform_similarity'] <= 1) or (identity['text'] != seg['text']) or (blocks[0]['source_start_us'] != 0) or (blocks[-1]['source_end_us'] != identity['duration_us']) or any((a['source_end_us'] != b['source_start_us'] for a, b in zip(blocks, blocks[1:]))) or any((b['source_end_us'] <= b['source_start_us'] for b in blocks)):
            return anchors

        def compact(text):
            return ''.join(text.split())
        script = compact(seg['text'])
        if script != ''.join((compact(b['text']) for b in blocks)) or script != ''.join((compact(a['text']) for a in anchors)):
            return anchors
        cuts = {}
        pos = 0
        for block in blocks[:-1]:
            pos += len(compact(block['text']))
            cuts[pos] = seg['timeline_start_us'] + round(block['source_end_us'] / rate)
        result = []
        pos = 0
        for anchor in anchors:
            text = anchor['text']
            start, offset = (anchor['timeline_start_us'], 0)
            for match in re.finditer('REDACTED_3', text):
                i = match.start()
                if pos in cuts and i and re.search('REDACTED_4', text[offset:i]) and re.search('REDACTED_5', text[i:]):
                    t = cuts[pos]
                    if not start < t < anchor['timeline_end_us']:
                        return anchors
                    result.append(dict(anchor, text=text[offset:i], timeline_start_us=start, timeline_end_us=t))
                    start, offset = (t, i)
                pos += 1
            result.append(dict(anchor, text=text[offset:], timeline_start_us=start) if offset else anchor)
        return result
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        return anchors

def _windows(audio, nodes=()):
    by_id = {a['anchor_id']: a for a in audio.get('semantic_time_anchors', [])}
    for i, seg in enumerate(audio.get('segments', [])):
        group = []
        anchors = [by_id[key] for key in seg.get('semantic_time_anchor_ids', [])]
        for a in _turn_splits(seg, nodes[i]['voice'], anchors) if nodes else anchors:
            group.append(a)
            if re.search('REDACTED_4', a['text']):
                yield (i, seg, group)
                group = []
        if group:
            yield (i, seg, group)

def _pictures(spans):
    import av
    for s in spans:
        rate = float(s.get('playback_rate', 1))
        if rate <= 0 or s.get('reverse') or s.get('speed_curve'):
            continue
        with av.open(s['source_path']) as stream:
            stream.streams.video[0].thread_count = 2
            stream.seek(max(0, int(s['source_start_us'])))
            for f in stream.decode(video=0):
                t = round(f.time * 1000000.0)
                if t < s['source_start_us']:
                    continue
                if t >= s['source_end_us']:
                    break
                yield (s['timeline_start_us'] + (t - s['source_start_us']) / rate, f)

def _audio(voice):
    import av
    import numpy as np
    rate = float(voice.get('playback_rate', 1))
    start = int(voice.get('source_start_us', 0))
    finish = start + round(voice['duration_us'] * rate)
    with av.open(voice['path']) as stream:
        res = av.AudioResampler(format='flt', layout='mono', rate=16000)
        if start:
            stream.seek(max(0, start - 250000))
        samples = []
        for frame in stream.decode(audio=0):
            if frame.time is not None and frame.time * 1000000.0 > finish + 100000:
                break
            for chunk in res.resample(frame):
                off = round((chunk.time * 1000000.0 - start) * 0.016)
                data = chunk.to_ndarray().ravel()
                if off + len(data) > 0:
                    samples.append(data[max(0, -off):])
    return np.concatenate(samples) if samples else np.empty(0)

def _motion_cues(times, jumps, rows, weights, spans):
    import numpy as np
    if len(jumps) < 3:
        return
    j = np.asarray(jumps)
    t = np.asarray(times)
    idx = np.flatnonzero((j[1:-1] > j[:-2]) & (j[1:-1] >= j[2:])) + 1
    good = (np.diff(t) > 0) & (np.diff(t) <= 100000)
    idx = idx[good[idx - 1] & good[idx]]
    contrast = j[idx] - np.maximum(j[idx - 1], j[idx + 1])
    blocks = np.asarray(weights['blocks'])
    boundaries = sorted({s['timeline_start_us'] for s in spans[1:]})
    for row in rows:
        candidates = np.flatnonzero((t[idx] >= row['start_us']) & (t[idx] < row['end_us']))
        if not len(candidates):
            continue
        pos = candidates[contrast[candidates].argmax()]
        _, hits, count = blocks[np.searchsorted(blocks[:, 0], contrast[pos], side='right') - 1]
        if hits / count >= weights['prior'] * 1.5:
            i = idx[pos]
            row['visual_change_us'] = int(t[i])
            cuts = [int(b) for b in boundaries if t[i - 1] < b <= t[i] and row['start_us'] <= b < row['end_us']]
            if len(cuts) == 1:
                row['edit_cut_us'] = cuts[0]

def evidence(nodes, audio, visual, *, motion=False):
    import numpy as np
    import av
    try:
        windows = list(_windows(audio, nodes))
        if not windows or not visual.get('spans'):
            return {}
        raw = (Path(__file__).resolve().parents[1] / 'REDACTED_6').read_bytes()
        if hashlib.sha256(raw).hexdigest() != 'REDACTED_7':
            return {'unavailable': 'weight_mismatch'}
        model = json.loads(raw)
        frames = iter(_pictures(visual['spans']))
        last = -1
        rows = []
        current = next(frames, None)
        previous = None
        times, jumps = ([], [])
        for i, seg, group in windows:
            voice = nodes[i]['voice']
            if i != last:
                wave = _audio(voice)
                last = i
            rate = float(voice.get('playback_rate', 1))
            lo, hi = (group[0]['timeline_start_us'], group[-1]['timeline_end_us'])
            a, b = [round((t - seg['timeline_start_us']) * 0.016 * rate) for t in (lo, hi)]
            image = []
            while current and current[0] < hi:
                if current[0] >= lo:
                    f = current[1]
                    horizontal = f.rotation % 180
                    pic = f.to_ndarray(width=96 if horizontal else 54, height=54 if horizontal else 96, format='rgb24')
                    image.append(np.rot90(pic, f.rotation // 90))
                    if motion:
                        frame = image[-1]
                        if previous is None or previous.shape != frame.shape:
                            delta = 0.0
                        else:
                            delta = float(np.abs(frame.astype('i2') - previous).mean())
                        times.append(round(current[0]))
                        jumps.append(delta)
                        previous = frame
                current = next(frames, None)
            if a < 0 or b > len(wave) + 640 or b - a < 960 or (len(image) < 3):
                continue
            samples = wave[a:b]
            text = ''.join((r['text'] for r in group))
            margin = score(model, text, _measure(np.array(image), samples))
            if np.isfinite(margin):
                rows.append(dict(start_us=lo, end_us=hi, speech=text, frames=len(image), samples=len(samples), reaction_margin=round(margin, 4)))
        result = dict(model_sha256=hashlib.sha256(raw).hexdigest(), windows=rows) if rows else {}
        if rows and motion:
            path = Path(__file__).resolve().parents[1] / 'REDACTED_8'
            if path.is_file():
                data = path.read_bytes()
                if hashlib.sha256(data).hexdigest() == 'REDACTED_9':
                    _motion_cues(times, jumps, rows, json.loads(data), visual['spans'])
                    result['visual_change_model_sha256'] = hashlib.sha256(data).hexdigest()
        return result
    except (KeyError, IndexError, TypeError, OSError, ValueError, av.error.FFmpegError) as e:
        return {'unavailable': type(e).__name__}
