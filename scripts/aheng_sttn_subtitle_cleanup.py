from __future__ import annotations
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import cv2
import numpy as np
ROOT = next((parent for parent in Path(__file__).resolve().parents if (parent / 'REDACTED_5771').is_file()))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

def _read(path, flags=cv2.IMREAD_COLOR):
    image = cv2.imdecode(np.fromfile(path, np.uint8), flags)
    if image is None:
        raise RuntimeError(f'REDACTED_5772{path}')
    return image

def _write(path, image):
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, encoded = cv2.imencode('REDACTED_1010', image)
    if not ok:
        raise RuntimeError(f'REDACTED_5773{path}')
    encoded.tofile(path)

def detail_rectangles(masks):
    union = np.maximum.reduce(masks)
    height, width = union.shape
    _, _, components, _ = cv2.connectedComponentsWithStats(union)
    result = []
    for x, y, w, h, area in components[1:]:
        if h < 2 * w:
            continue
        tw = min(width, max(32, round(h * 1.7 / 32) * 32))
        th = min(height, max(32, round(h * 1.5 / 32) * 32))
        if th == height:
            continue
        left = int(min(max(0, round((x + w / 2 - tw / 2) / 8) * 8), width - tw))
        top = int(min(max(0, round((y + h / 2 - th / 2) / 8) * 8), height - th))
        result.append((left, top, left + tw, top + th))
    return result

def _context_groups(frames):
    breaks = [0]
    previous = cv2.resize(frames[0], (96, 54))
    for index, frame in enumerate(frames[1:], 1):
        current = cv2.resize(frame, (96, 54))
        if float(np.abs(current.astype(np.int16) - previous.astype(np.int16)).mean()) > 45:
            breaks.append(index)
        previous = current
    breaks.append(len(frames))
    return list(zip(breaks, breaks[1:]))

def _predict(model, originals, masks, start, end, groups, device, torch, label):
    fitted, binary, rects = ([], [], [])
    for frame, mask in zip(originals, masks, strict=True):
        height, width = frame.shape[:2]
        scale = min(432 / width, 240 / height)
        w, h = (round(width * scale), round(height * scale))
        x, y = ((432 - w) // 2, (240 - h) // 2)
        image = np.zeros((240, 432, 3), np.uint8)
        hole = np.zeros((240, 432), np.uint8)
        image[y:y + h, x:x + w] = cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA)
        hole[y:y + h, x:x + w] = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST) > 0
        fitted.append(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        binary.append(hole)
        rects.append((x, y, w, h))
    values = torch.from_numpy(np.stack(fitted)).permute(0, 3, 1, 2).float() / 127.5 - 1
    holes = torch.from_numpy(np.stack(binary)[:, None]).float()
    features = None
    for offset in range(0, len(originals), 4):
        batch = model.encoder((values[offset:offset + 4] * (1 - holes[offset:offset + 4])).to(device))
        if features is None:
            features = torch.empty((len(originals), *batch.shape[1:]), device='cpu', dtype=batch.dtype)
        features[offset:offset + len(batch)] = batch.cpu()
        del batch
    repaired = [None] * len(originals)
    for left, right in groups:
        for center in range(max(start, left), min(end, right), 5):
            neighbors = list(range(max(left, center - 5), min(right, center + 6)))
            references = [i for i in range(left, right, 10) if i not in neighbors]
            indices = neighbors + references
            prediction = model.infer(features[indices].to(device), holes[indices].to(device))
            for offset in range(0, len(neighbors), 2):
                pixels = torch.tanh(model.decoder(prediction[offset:min(offset + 2, len(neighbors))]))
                pixels = ((pixels + 1) * 127.5).permute(0, 2, 3, 1).cpu().numpy()
                for local, index in enumerate(neighbors[offset:offset + 2]):
                    repaired[index] = pixels[local] if repaired[index] is None else repaired[index] * 0.5 + pixels[local] * 0.5
            del prediction
            print(json.dumps({'region': label, 'completed_window_center': center}), flush=True)
    output = {}
    for index in range(start, end):
        x, y, w, h = rects[index]
        pixels = np.clip(repaired[index][y:y + h, x:x + w], 0, 255).astype(np.uint8)
        pixels = cv2.cvtColor(pixels, cv2.COLOR_RGB2BGR)
        output[index] = cv2.resize(pixels, (originals[index].shape[1], originals[index].shape[0]), interpolation=cv2.INTER_CUBIC)
    return output

def infer_frames(work_dir, results_dir, *, runtime_root, device='cpu', threads=2):
    import importlib
    import sys
    import torch
    try:
        from scripts.aheng_runtime import heavy_asr_lease
    except ImportError:
        from aheng_runtime import heavy_asr_lease
    checkpoint = runtime_root / 'REDACTED_5774'
    if not checkpoint.is_file():
        raise FileNotFoundError(checkpoint)
    sys.path.insert(0, str(runtime_root))
    network = importlib.import_module('model.sttn')
    manifest = json.loads((work_dir / 'manifest.json').read_text(encoding='utf-8'))
    output_dir = results_dir / 'REDACTED_5775'
    output_dir.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    completed, details = (0, [])
    torch.set_num_threads(threads)
    if device == 'cuda':
        torch.cuda.reset_peak_memory_stats()
    with heavy_asr_lease('REDACTED_5776', wait_for_resource=False):
        model = network.InpaintGenerator(init_weights=False)
        weights = torch.load(checkpoint, map_location='cpu', weights_only=True)
        model.load_state_dict(weights['netG'])
        del weights
        model = model.to(torch.device(device)).eval()
        with torch.inference_mode():
            for span in manifest['spans']:
                first, count = (span['first_global_frame'], span['frame_count'])
                selection = span.get('output_range', span)
                start = selection['first_global_frame'] - first
                end = start + selection['frame_count']
                if not 0 <= start < end <= count:
                    raise ValueError('REDACTED_5777')
                originals = [_read(work_dir / 'frames' / f'{i:05d}REDACTED_1010') for i in range(first, first + count)]
                masks = [_read(work_dir / 'masks' / f'{i:05d}REDACTED_1010', 0) for i in range(first, first + count)]
                groups = _context_groups(originals)
                repaired = _predict(model, originals, masks, start, end, groups, device, torch, 'full')
                rectangles = detail_rectangles(masks)
                for rect in rectangles:
                    x, y, r, b = rect
                    detail = _predict(model, [f[y:b, x:r] for f in originals], [m[y:b, x:r] for m in masks], start, end, groups, device, torch, str(rect))
                    for index, pixels in detail.items():
                        repaired[index][y:b, x:r] = pixels
                for index, pixels in repaired.items():
                    _write(output_dir / f'{first + index:04d}REDACTED_1010', pixels)
                    completed += 1
                details.append({'candidate_id': span['candidate_id'], 'REDACTED_5778': rectangles, 'reference_context_groups': groups})
    report = {'backend': 'sttn_same_shot_detail_v1', 'device': device, 'frames': completed, 'encoder_batch_frames': 4, 'decoder_batch_frames': 2, 'feature_storage': 'cpu', 'elapsed_seconds': round(time.monotonic() - started, 3), 'checkpoint': str(checkpoint), 'output_frames': str(output_dir), 'spans': details, 'quality_reviewed': False}
    if device == 'cuda':
        report.update({'gpu_peak_allocated_bytes': torch.cuda.max_memory_allocated(), 'gpu_peak_reserved_bytes': torch.cuda.max_memory_reserved()})
    (results_dir / 'inference.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report

def render_proxy(source, output, *, start_us, end_us, crop, settings, context=None):
    try:
        from scripts.aheng_propainter_subtitle_cleanup import prepare, finalize
    except ImportError:
        from aheng_propainter_subtitle_cleanup import prepare, finalize
    fps = 30
    context = context or {'start_us': start_us, 'end_us': end_us}
    a, b = (int(context['start_us']), int(context['end_us']))
    if not 0 <= a <= start_us < end_us <= b:
        raise ValueError('REDACTED_5779')
    before = (start_us - a) * fps // 1000000
    a = start_us - round(before * 1000000 / fps)
    work = output.parent / 'REDACTED_1301' / output.stem
    results = work / 'results'
    manifest_path = work / 'manifest.json'
    if not manifest_path.is_file():
        plan = {'visual_program': {'spans': [{'source_path': str(source), 'source_start_us': a, 'source_end_us': b, 'visual_candidate_id': 'cleanup'}]}}
        prepare(plan, work_dir=work, crops={'cleanup': crop} if crop else {})
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    manifest['spans'][0]['output_range'] = {'first_global_frame': int(before), 'frame_count': max(1, round((end_us - start_us) * fps / 1000000)), 'source_start_us': start_us, 'source_end_us': end_us}
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    has_mask = any((np.any(_read(path, 0)) for path in (work / 'masks').glob('REDACTED_5780')))
    if has_mask and (not (results / 'inference.json').is_file()):
        subprocess.run([settings['python'], 'REDACTED_1274', str(Path(__file__).resolve()), 'REDACTED_4581', str(work), 'REDACTED_4582', str(results), 'REDACTED_5781', settings['runtime_root'], 'REDACTED_5782', settings['device']], cwd=ROOT, check=True)
    if not has_mask:
        prepared = manifest['spans'][0]['output_range']
        for index in range(prepared['first_global_frame'], prepared['first_global_frame'] + prepared['frame_count']):
            target = results / 'REDACTED_5775' / f'{index:04d}REDACTED_1010'
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(work / 'frames' / f'{index:05d}REDACTED_1010', target)
    final_dir = work / 'rendered'
    finalize(work_dir=work, results_dir=results, output_dir=final_dir, method='sttn_temporal_subtitle_inpaint_preserve_full_source_frame')
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(final_dir / 'REDACTED_5783', output)
    return {'method': 'sttn_temporal_subtitle_inpaint_preserve_full_source_frame', 'inference_ran': has_mask, 'inference_report': str(results / 'inference.json') if has_mask else None, 'context_source_range': {'start_us': a, 'end_us': b}}
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('REDACTED_4581', type=Path, required=True)
    parser.add_argument('REDACTED_4582', type=Path, required=True)
    parser.add_argument('REDACTED_5781', type=Path, required=True)
    parser.add_argument('REDACTED_5782', choices=['cpu', 'cuda'], default='cpu')
    args = parser.parse_args()
    print(json.dumps(infer_frames(args.work_dir, args.results_dir, runtime_root=args.runtime_root, device=args.device), ensure_ascii=False))
