import hashlib
from pathlib import Path
import numpy as np

def motion(path, start, end):
    import av, cv2
    prev = None
    result = []
    with av.open(str(path)) as c:
        s = c.streams.video[0]
        s.thread_count = 1
        c.seek(max(0, start - 150000))
        for f in c.decode(s):
            t = round(f.time * 1000000.0)
            if t >= end:
                break
            if t < start or (prev is not None and t - last < 30000):
                continue
            w, h = (168, 112) if f.rotation % 180 else (112, 168)
            im = np.ascontiguousarray(np.rot90(f.reformat(width=w, height=h, format='bgr24').to_ndarray(), f.rotation // 90))
            gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
            hue, sat, val = cv2.split(cv2.cvtColor(im, cv2.COLOR_BGR2HSV))
            mask = (sat > 90) & (val > 58) & ((hue < 90) | (hue > 165))
            mask[:25] = False
            mask[144:] = False
            if prev is not None:
                flow = cv2.calcOpticalFlowFarneback(prev, gray, None, 0.5, 3, 15, 3, 5, 1.2, 0)[:, :, 1]
                border = np.median(np.r_[flow[:23].ravel(), flow[-18:].ravel()])
                speed = (np.median(flow[old]) - border) * 33333 / (t - last) if old.sum() > 75 else 0.0
                result.append((t, round(float(speed), 4)))
            prev = gray
            old = mask
            last = t
    return result

def contact(points, example):
    if len(points) < 9:
        return
    times, signal = np.array(points).T
    offsets = np.arange(-5, 4) * 33333
    target = np.array(example['flow'])
    target = target - target.mean()
    norm = np.linalg.norm(target)
    if norm < 1e-05:
        return
    best = None
    for t in times:
        if t + offsets[0] < times[0] or t + offsets[-1] > times[-1]:
            continue
        window = np.interp(t + offsets, times, signal)
        if np.max(window[4:7]) < 1.5 or np.min(window[:4]) > -0.35:
            continue
        centered = window - window.mean()
        similarity = float(centered @ target / (norm * np.linalg.norm(centered)))
        if similarity < 0.72:
            continue
        if best is None or similarity > best[0]:
            best = (round(similarity, 5), int(t))
    return best
import json
import re

def _identity(s):
    keys = ('visual_span_id', 'source_path', 'source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us', 'playback_rate', 'audio_policy', 'volume', 'speed_curve', 'carrier_only')
    return {k: s.get(k) for k in keys}

def _occupied(plan):
    pk = plan['packaging']
    segments = plan['audio_program']['segments']
    for row in pk.get('sfx', []) + [m['sound'] for m in pk.get('sentence_accents', {}).get('rows', [])]:
        start = row.get('start_us')
        if start is None:
            start = segments[row['node']]['timeline_start_us'] + row.get('offset_us', 0)
        yield (start, start + row['duration_us'])
    for card in pk.get('native_templates', {}).get('items', []):
        hit = card.get('title_demo', {}).get('sound')
        if hit:
            t = segments[card['node']]['timeline_start_us'] + card['offset_us'] + card['title_peak_us']
            start = t - (hit['peak_us'] - hit['source_start_us'])
            yield (start, start + hit['duration_us'])

def _candidates(plan):
    for s in plan.get('visual_program', {}).get('spans', []):
        if s.get('audio_policy') != 'mute' or s.get('volume', 0) != 0 or s.get('speed_curve') or s.get('carrier_only') or (not 0.5 <= s.get('playback_rate', 0) <= 2):
            continue
        evidence = ' '.join(s.get('proof_tags', [])) + ' ' + str(s.get('visible_evidence', ''))
        if re.search('REDACTED_1', evidence):
            yield s

def _cue(s, at, example, asset):
    when = s['timeline_start_us'] + round((at - s['source_start_us']) / s['playback_rate'])
    lead = min(158000, when - s['timeline_start_us'])
    tail = min(188000, s['timeline_end_us'] - when)
    if lead < 90000 or tail < 95000:
        return
    peak = example['peak_us']
    if peak < lead or peak + tail > asset['measurement']['decoded_duration_us']:
        return
    return dict(path=asset['path'], start_us=when - lead, source_start_us=peak - lead, peak_us=peak, duration_us=lead + tail, volume=round(min(0.19, 0.115 / example['maximum']), 6), selection=dict(catalog_id='aheng_editing_materials_v1', material_id=asset['material_id']))

def select_action_sound(plan):
    pk = plan.get('packaging', {})
    pk.pop('action_foley', None)
    if pk.get('performance', {}).get('method') != 'reiyo_expression_v1':
        return
    spans = list(_candidates(plan))
    catalog = pk.get('material_catalog', {})
    if not spans or not catalog.get('path') or (not Path(catalog['path']).is_file()) or (catalog.get('catalog_id') != 'aheng_editing_materials_v1'):
        return
    model = Path(__file__).resolve().parents[1] / 'REDACTED_2'
    example = json.loads(model.read_bytes()).get('pan_motion')
    if not example:
        return
    rows = json.loads(Path(catalog['path']).read_bytes())['sound_effects']
    asset = next((v for v in rows.values() if v['material_id'] == example['material_id']), None)
    if not asset or not asset.get('selectable_by_exact_id') or asset.get('availability') != 'executable_local_file':
        return
    f = Path(asset['path'])
    if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != example['sha256']:
        return
    if any((row.get('selection', {}).get('material_id') == asset['material_id'] for row in pk.get('sfx', []) + [m['sound'] for m in pk.get('sentence_accents', {}).get('rows', [])])):
        return
    busy = list(_occupied(plan))
    best = None
    for span in spans:
        a, b = (span['timeline_start_us'], span['timeline_end_us'])
        if any((lo <= a and hi >= b for lo, hi in busy)):
            continue
        path = Path(span['source_path'])
        if not path.is_file():
            continue
        try:
            points = motion(path, span['source_start_us'], span['source_end_us'])
        except (OSError, ValueError):
            continue
        match = contact(points, example)
        if not match:
            continue
        score, at = match
        cue = _cue(span, at, example, asset)
        if not cue:
            continue
        t = cue['start_us']
        if any((lo < t + cue['duration_us'] + 80000 and hi > t - 80000 for lo, hi in busy)):
            continue
        if not best or score > best['similarity']:
            best = dict(span=_identity(span), source_us=at, similarity=score, sound=cue, reference=example, trajectory=[v for v in points if abs(v[0] - at) < 210000])
    if best:
        pk['action_foley'] = best

def action_sound(plan):
    pk = plan['packaging']
    hit = pk.get('action_foley')
    if not hit:
        return []
    s = next((v for v in _candidates(plan) if _identity(v) == hit['span']), None)
    if not s:
        raise ValueError('REDACTED_3')
    ref = hit['reference']
    at = hit['source_us']
    if not s['source_start_us'] <= at < s['source_end_us'] or not any((t == at for t, v in hit['trajectory'])):
        raise ValueError('REDACTED_4')
    target = s['timeline_start_us'] + round((at - s['source_start_us']) / s['playback_rate'])
    if ref['material_id'] != hit['sound']['selection']['material_id'] or not s['timeline_start_us'] <= target < s['timeline_end_us']:
        raise ValueError('REDACTED_5')
    catalog = json.loads(Path(pk['material_catalog']['path']).read_bytes())
    asset = next((v for v in catalog['sound_effects'].values() if v['material_id'] == ref['material_id']))
    cue = _cue(s, hit['source_us'], ref, asset)
    if not asset.get('selectable_by_exact_id') or asset.get('availability') != 'executable_local_file':
        raise ValueError('REDACTED_6')
    if not cue or cue != hit['sound'] or hashlib.sha256(Path(asset['path']).read_bytes()).hexdigest() != ref['sha256']:
        raise ValueError('REDACTED_7')
    t = cue['start_us']
    if any((lo < t + cue['duration_us'] + 80000 and hi > t - 80000 for lo, hi in _occupied(plan))):
        raise ValueError('REDACTED_8')
    return [cue]
