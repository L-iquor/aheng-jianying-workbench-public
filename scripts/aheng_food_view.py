from pathlib import Path
_DETAIL = (0.130968997, -2.532533302, 0.351342822, 0.257340465, -0.076223759, 0.404254529, 0.793903365, -0.3051903, -0.321736013, 0.713256848, 0.595258487, 1.056015852, -0.305294204, -1.281390783)
_QUALITY = (-0.38161835, 0.94343722, -0.58305995, -0.78903729, -0.16366555, 0.86377889)

def evaluate(frames, box):
    import cv2
    import numpy as np
    gray = np.array([cv2.cvtColor(z, cv2.COLOR_BGR2GRAY) for z in frames], float)
    edge = np.hypot(*np.gradient(gray, axis=(1, 2)))
    density = edge.mean() / 15
    center = edge[:, 48:208, 18:126].mean() / 15
    change = np.abs(np.diff(gray, axis=0)).mean() / 40
    quality = np.dot(_QUALITY, [density, center, edge.mean((1, 2)).min() / 15, gray.std() / 60, change, np.mean(frames.max(3) - frames.min(3)) / 60])
    x, y, w, h = (box[k] for k in ('x', 'y', 'width', 'height'))
    motion = np.abs(np.diff(gray, axis=0))
    motion = np.maximum(motion - np.quantile(motion, 0.65, axis=(1, 2), keepdims=True), 0)
    ratio = np.min(motion[:, 26:-26, 14:-14].sum((1, 2)) / (motion.sum((1, 2)) + 1))
    d = edge.mean((1, 2))
    detail = np.dot(_DETAIL, [1, h, w, gray[:, 50:206].std() / 70, edge[:, :44].mean() / 15, edge[:, -44:].mean() / 15, abs(y + h / 2 - 0.5), density, center, change, ratio * 3, d.min() / (d.mean() + 0.01), d[-1] / (d[0] + 0.01), motion.mean() / 13])
    signature = cv2.resize(frames[1], (12, 20), interpolation=cv2.INTER_AREA).astype(float)
    return (float(quality), (float(detail), motion), signature)

def table_motion(frames):
    import cv2
    import numpy as np
    gray = [cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) for frame in frames]
    steps = []
    for a, b in zip(gray, gray[1:]):
        pts = cv2.goodFeaturesToTrack(a, 95, 0.012, 7)
        if pts is None or len(pts) < 12:
            return None
        other, status, cost = cv2.calcOpticalFlowPyrLK(a, b, pts, None, winSize=(17, 17), maxLevel=2)
        keep = (status[:, 0] > 0) & (cost[:, 0] < 24)
        if keep.sum() < 10:
            return None
        mat, inliers = cv2.estimateAffinePartial2D(pts[keep], other[keep], ransacReprojThreshold=2, maxIters=80)
        if mat is None or inliers.mean() < 0.35:
            return None
        delta = mat @ np.array([72.0, 128.0, 1.0]) - [72.0, 128.0]
        steps.append([*delta, 72 * (np.hypot(*mat[:, 0]) - 1), 72 * mat[1, 0]])
    steps = np.array(steps)
    path = np.linalg.norm(steps, axis=1).sum()
    net = np.linalg.norm(steps.sum(0))
    smooth = net / (path + 1)
    jitter = np.linalg.norm(np.diff(steps, axis=0), axis=1).sum() / (path + 4)
    y = np.asarray(gray, dtype=float)
    edge = np.hypot(*np.gradient(y, axis=(1, 2)))
    detail = edge[:, 40:215, 8:-8].mean((1, 2))
    return [min(net / 46, 1.0) * smooth, min(jitter, 2.0), min(net / 90, 1.0), min(1.0, abs(steps[:, 0].sum()) / 34) * smooth, detail[-1] / max(1, detail[0])]
_TABLE = (-0.32746310735048495, -0.5018456862011573, -0.42777974903179106, 0.4809962237090879, 1.252141177525667, -0.297261008444519, 0.2739800875230634, 0.1457982482550986)

def table_score(frames, box, quality):
    motion = table_motion(frames)
    if motion is None:
        return None
    x, y, w, h = (box[k] for k in ('x', 'y', 'width', 'height'))
    features = motion[:4] + [w * h, abs(y + h / 2 - 0.5), motion[4], quality]
    return sum((v * k for v, k in zip(features, _TABLE, strict=True)))

def measure(root, choice, *, overview=False):
    candidate, _, start, _, _, duration = choice
    path = (Path(root) / candidate['source_id']).resolve()
    if not path.is_relative_to(Path(root).resolve()) or not path.is_file():
        return None
    try:
        import cv2
        import numpy as np
    except ImportError:
        return None
    cap = cv2.VideoCapture(str(path))
    try:
        frames = []
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not 0 < fps <= 240:
            return None
        track = overview and duration * fps >= 10000000
        last = None
        for fraction in np.linspace(0.1, 0.9, 9) if track else (0.1, 0.5, 0.9):
            ms = (start + duration * fraction) / 1000
            if last is None or ms - last > 1500:
                if not cap.set(cv2.CAP_PROP_POS_MSEC, ms):
                    return None
            else:
                while last + 1500 / fps < ms:
                    if not cap.grab():
                        return None
                    last += 1000 / fps
            ok, frame = cap.read()
            if not ok or frame.shape[0] * 9 != frame.shape[1] * 16:
                return None
            last = cap.get(cv2.CAP_PROP_POS_MSEC)
            if not start <= last * 1000 < start + duration:
                return None
            frames.append(cv2.resize(frame, (144, 256), interpolation=cv2.INTER_AREA))
        box = candidate['food_framing']['region']
        frames = np.asarray(frames)
        if not track:
            result = evaluate(frames, box)
            return (*result, None) if overview else result
        quality, detail, signature = evaluate(frames[::4], box)
        return (quality, detail, signature, table_score(frames, box, quality))
    except cv2.error:
        return None
    finally:
        cap.release()

def choose(eligible, root, previous, face_visibility, *, ranked_food=True, duration_us=None, wide=False, taken=(), following_us=0):
    from heapq import nsmallest
    original = min(eligible, key=lambda item: item[0])

    def ready(candidate):
        return candidate.get('source_dimensions') and candidate.get('source_id') and (face_visibility(candidate) == 'not_visible_in_observation') and ((candidate.get('food_framing') or {}).get('clarity') == 'clear') and (not candidate.get('generated_visual_approval'))
    first = original[1]['choice'][0]
    if not ready(first) and (ranked_food or face_visibility(first) != 'not_visible_in_observation' or (first.get('food_framing') or {}).get('clarity') != 'soft' or first.get('generated_visual_approval')):
        return (original, None)
    rank = original[0]

    def peer(r):
        return ranked_food and len(rank) >= 11 and (rank[-11:-9] == (0, 0)) and (r[:-9] == rank[:-9]) and (r[-8:-4] == rank[-8:-4])
    source_limits = {}
    for _, data in eligible:
        c, _, _, stop, _, _ = data['choice']
        sid = c['source_id']
        source_limits[sid] = max(source_limits.get(sid, 0), stop)
    prior_sources = {source for source, _, _ in taken}

    def view_key(row):
        _, entry = row
        candidate, _, start, end, _, used = entry['choice']
        box = (candidate.get('food_framing') or {}).get('region') or {}
        target = max(1, duration_us or used)
        cover = min(1, (end - start) / target)
        overlap = sum((max(0, min(end, start + target, b) - max(start, a)) for sid, a, b in taken if sid == candidate['source_id']))
        area = box.get('width', 0) * box.get('height', 0)
        room = source_limits[candidate['source_id']] - start - target
        crowded = following_us > 0 and room < following_us
        return (cover < 0.8, overlap, candidate['source_id'] in prior_sources, -cover, crowded, -area if not wide else 0, row[0])
    unique = {}
    peers = []
    for row in eligible:
        r = row[0]
        if r[:-4] != rank[:-4] and (not peer(r)):
            continue
        if not ready(row[1]['choice'][0]):
            continue
        src = row[1]['choice'][0]['source_id'].replace(chr(92), '/').casefold()
        peers.append(row)
        if src not in unique or view_key(row) < view_key(unique[src]):
            unique[src] = row
    top = nsmallest(3, unique.values(), key=view_key)
    if ranked_food and len(top) < 3 and (len(peers) > len(top)):

        def disjoint(row):
            c, _, start, end, _, used = row[1]['choice']
            if end - start < (duration_us or used):
                return False
            source = c['source_id'].replace(chr(92), '/').casefold()
            for _, picked in top:
                other, _, left, right, _, _ = picked['choice']
                if source == other['source_id'].replace(chr(92), '/').casefold() and start < right and (end > left):
                    return False
            return True
        while len(top) < 3:
            extra = min((row for row in peers if disjoint(row)), key=view_key, default=None)
            if extra is None:
                break
            top.append(extra)
    if not top:
        return (original, None)
    baseline = top[0]
    scored = []
    tables = []
    overview = wide and len(top) > 1 and all(((duration_us or entry['choice'][-1]) >= 650000 and entry['choice'][3] - entry['choice'][2] >= 650000 for _, entry in top))
    for item in top:
        c, support, start, end, roles, used = item[1]['choice']
        duration = min(end - start, duration_us or used)
        choice = (c, support, start, end, roles, duration)
        result = measure(root, choice, overview=True) if overview else measure(root, choice)
        if result is None:
            continue
        quality, detail, signature = result[:3]
        duplicate = any((abs(signature - old).mean() < 16 for old in previous))
        if duration_us and end - start < duration_us * 0.8 and (not view_key(baseline)[0]):
            continue
        if overview:
            tables.append(result[3])
        scored.append(((duplicate, c['source_id'] in prior_sources, -quality), item, detail, signature))
    if not scored or scored[0][1] is not baseline:
        return (original, None)
    if overview and len(scored) > 1 and all((v is not None for v in tables)):
        scored = [((*rank[:2], -value), item, detail, sig) for (rank, item, detail, sig), value in zip(scored, tables, strict=True)]
    _, winner, detail, signature = min(scored, key=lambda row: row[0])
    previous.append(signature)
    return (winner, detail)

def _motion_limit(motion, zoom, tx, ty):
    import numpy as np
    keep = 0.71334452
    h, w = motion.shape[1:]
    y, x = np.mgrid[:h, :w]
    u, v = ((x + 0.5) / w - 0.5, (y + 0.5) / h - 0.5)
    du, dv = (u * (zoom - 1) + tx, v * (zoom - 1) - ty)
    exit_at = np.minimum((0.5 - np.sign(du) * u) / np.maximum(abs(du), 1e-08), (0.5 - np.sign(dv) * v) / np.maximum(abs(dv), 1e-08))
    factor = 1.0
    order = None
    for weight in motion:
        target = keep * weight.sum()
        if weight[exit_at >= 1].sum() >= target:
            continue
        if order is None:
            order = np.argsort(exit_at.ravel())[::-1]
        index = np.searchsorted(weight.ravel()[order].cumsum(), target)
        factor = min(factor, float(exit_at.ravel()[order[index]]) * 0.995)
    return (1 + (zoom - 1) * factor, tx * factor, ty * factor)

def tighten(composition, candidate, evidence):
    score, motion = evidence if evidence is not None else (None, None)
    if score is None or not candidate.get('source_dimensions') or composition['subject'] != 'food_or_preparation_action' or (candidate['source_dimensions']['width'] * 16 != candidate['source_dimensions']['height'] * 9):
        return composition
    box = candidate['food_framing']['region']
    x, y, w, h = (box[k] for k in ('x', 'y', 'width', 'height'))
    import re
    evidence = candidate.get('visual_statement') or ''
    handling = bool(re.search('REDACTED_1', evidence))
    if handling and motion.mean() > 10 and (h < 0.58) and (w < 0.99):
        if score < -0.1:
            return composition
        cap = 1.16
    else:
        if score <= 0.3 or (y > 0.38 and motion[:, :40].mean() > motion.mean()):
            return composition
        cap = 1.25
    zoom = min(cap, max(1.06, 0.78 / max(h, 0.45)))
    if zoom <= composition['scale']:
        return composition

    def fit(t):
        return max(-(zoom - 1) / 2, min((zoom - 1) / 2, t))
    tx, ty = (fit((0.5 - x - w / 2) * zoom), fit((y + h / 2 - 0.47) * zoom))
    zoom, tx, ty = _motion_limit(motion, zoom, tx, ty)
    if zoom < 1.06 or zoom <= composition['scale']:
        return composition
    cx, cy = (0.5 + (x + w / 2 - 0.5) * zoom + tx, 0.5 + (y + h / 2 - 0.5) * zoom - ty)
    if not (1 / 3 <= cx <= 2 / 3 and 1 / 3 <= cy <= 2 / 3):
        return composition
    if min(cy, 1 - cy) < h * zoom / 2 or min(1, cx + w * zoom / 2) - max(0, cx - w * zoom / 2) < 0.8 * w * zoom - 1e-08:
        return composition
    return dict(composition, scale=zoom, transform_x=tx, transform_y=ty)

def source_examples(root, audio, candidates, *, path=None):
    import json
    import hashlib
    path = path or Path(root) / 'REDACTED_2' / 'REDACTED_3' / 'REDACTED_4'
    if not path.is_file():
        return None
    import numpy as np
    with np.load(path, allow_pickle=False) as model:
        manifest = json.loads(model['info'].item())
        kernels, weights, images = (model['frames'], model['weights'], model['images'])
    speech = ''.join((a['text'] for a in audio['semantic_time_anchors']))
    menus = [i for i, keys in enumerate(manifest['menus']) if any((w and w in speech for w in keys))]
    if len(menus) != 1:
        return None
    known = {x['source_id'] for x in candidates.values()}
    support = {r['source'] for r in manifest['examples']}
    valid = set()
    for name, stat in manifest['identity'].items():
        if name not in known and name not in support:
            continue
        media = (Path(root) / name).resolve()
        if media.is_relative_to(Path(root).resolve()) and media.is_file():
            now = media.stat()
            if [now.st_size, now.st_mtime_ns] == stat:
                valid.add(name)
    if not support.issubset(valid) or not valid.intersection(known):
        return None
    predictions = np.clip(images @ kernels.T, 0.0, 1.0) ** 8 @ weights
    groups = {}
    for x, values in zip(manifest['points'], predictions, strict=True):
        if x[0] in valid:
            groups.setdefault(x[0], []).append((x[1], values))
    overview = {}
    for source, points in groups.items():
        scores = np.mean([x[1] for x in points], axis=0)
        best = int(np.argmax(scores))
        if scores[best] >= 0.3 and len(points) >= 2:
            overview[source] = best
    framing = {}
    for view in manifest.get('framing', []):
        if view['source'] in valid and view['menu'] == menus[0]:
            framing.setdefault(view['source'], []).append(view)
    opening = next((x for x in manifest.get('openings', []) if x['menu'] == menus[0] and len(x['parts']) == 2 and x['utterance'] and speech.lstrip('REDACTED_5').startswith(x['utterance']) and all((r['source'] in valid and r['source'] in known for r in x['parts']))), None)
    return dict(framing=framing, opening=opening, paced=menus[0] in manifest.get('phrase_timing_menus', []), menu=menus[0], examples=manifest['examples'], groups=groups, overview=overview, sha256=hashlib.sha256(path.read_bytes()).hexdigest())

def measured_start(model, source, start, end, duration):
    label = model['overview'].get(source)
    if label is None or model['examples'][label]['menu'] not in (None, model['menu']):
        return start
    point = next((t for t, v in model['groups'][source] if start <= t < end and v[label] >= 0.42), None)
    if point is None or point < start + duration:
        return start
    return max(start, min(end - duration, point - duration // 3))

def example_match(model, text, source, start, end):
    import numpy as np
    menu = model['menu']
    samples = model['examples']
    base = model['overview'].get(source)
    if base is not None and samples[base]['menu'] not in (None, menu):
        return ((-1, 0), None)
    local = [v for t, v in model['groups'].get(source, ()) if start <= t < end]
    if not local:
        return ((1, 0), None) if base is not None and samples[base]['menu'] == menu else ((0, 0), None)
    scores = np.mean(local, axis=0)
    j = int(np.argmax(scores))
    sample = samples[j]
    if scores[j] < 0.3:
        return ((0, 0), None)
    if sample['menu'] not in (None, menu):
        return ((-1, 0), None)
    words = [w for w in sample['phrases'] if w and w in text]
    if not words or scores[j] < 0.42 or base != j:
        return ((1, 0), None) if sample['menu'] == menu and base == j else ((0, 0), None)
    first = min((text.index(w) for w in words))
    return ((2, 1000 - 10 * first + max((len(w) for w in words if text.index(w) == first))), j)

def phrase_views(windows, speech, model):
    if not windows or not all((x.get('deterministic_quick_cut') for x in windows)):
        return windows
    from copy import deepcopy
    if len({w['event_id'] for w in windows}) != 1:
        return windows
    a, b = (windows[0]['timeline_start_us'], windows[-1]['timeline_end_us'])
    keys = {word for s in model['examples'] if s['menu'] in (None, model['menu']) for word in s['phrases']}
    keys.update((w for rows in model.get('framing', {}).values() for r in rows for w in r.get('spoken', ())))
    if not keys or not speech or any(('estimated' in str(x.get('timing_source', '')) for x in speech)):
        return windows

    def subject(s):
        return any((w in s['text'] for w in keys))
    stops = [a]
    for i, x in enumerate(speech[1:], 1):
        if model.get('paced') and (not subject(x)) and (i + 1 < len(speech)) and subject(speech[i + 1]):
            following = speech[i + 1]['timeline_start_us']
            if following - x['timeline_start_us'] < 800000 and following - stops[-1] <= 2500000:
                continue
        t = x['timeline_start_us']
        if min(t - stops[-1], b - t) >= 800000 and (subject(x) or t - stops[-1] >= 1600000 or (subject(speech[i - 1]) and t - stops[-1] >= 1300000)):
            stops.append(t)
    stops.append(b)
    opening = model.get('opening')
    if opening and a == 0:
        left, right = opening['parts']
        total = left['duration_us'] + right['duration_us']
        if total > 0 and abs(stops[1] - total) <= 150000 and (stops[1] >= 1600000):
            point = max(800000, min(stops[1] - 800000, round(stops[1] * left['duration_us'] / total)))
            stops.insert(1, point)
    cuts = [a]
    for x, y in zip(stops, stops[1:]):
        n = (y - x + 2499999) // 2500000
        cuts.extend((x + round((y - x) * j / n) for j in range(1, n + 1)))
    result = []
    for i, (left, right) in enumerate(zip(cuts, cuts[1:])):
        part = deepcopy(windows[0])
        part.update(anchor_id=part['event_id'] + f'REDACTED_6{i + 1:03d}', timeline_start_us=left, timeline_end_us=right)
        result.append(part)
    return result

def demonstrated_crop(model, candidate, start, end, composition):
    if composition.get('subject') != 'food_or_preparation_action' or end <= start or candidate.get('generated_visual_approval'):
        return None
    matches = [r for r in model.get('framing', {}).get(candidate['source_id'], ()) if r['start_us'] <= start and end <= r['end_us']]
    if len(matches) != 1:
        return None
    r = matches[0]
    z, x, y = (r['scale'], r['transform_x'], r['transform_y'])
    if not (1 < z <= 1.6 and abs(x) <= (z - 1) / 2 and (abs(y) <= (z - 1) / 2)):
        return None
    return dict(composition, scale=z, transform_x=x, transform_y=y)

def opening_view(model, anchors, index):
    opening = model.get('opening')
    if not opening or index > 1 or len(anchors) < 2 or (anchors[0]['timeline_start_us'] != 0):
        return None
    left, right = opening['parts']
    total = left['duration_us'] + right['duration_us']
    if abs(anchors[1]['timeline_end_us'] - total) > 150000 or abs(anchors[0]['timeline_end_us'] - left['duration_us']) > 150000:
        return None
    return opening['parts'][index]

def illustrated_span(model, text, source, intro):
    if intro and source == intro['source']:
        return intro
    spans = [r for r in model.get('framing', {}).get(source, ()) if any((w and w in text for w in r.get('spoken', ())))]
    return spans[0] if len(spans) == 1 else None
