from __future__ import annotations
import argparse
import json
import subprocess
from pathlib import Path
from typing import Any
import cv2
import numpy as np
try:
    from scripts.aheng_source_cleanup import _crop_frame, _detect_text_regions, _text_mask
except ImportError:
    from aheng_source_cleanup import _crop_frame, _detect_text_regions, _text_mask
PROCESS_WIDTH = 432
PROCESS_HEIGHT = 768
FPS = 30
SEPARATOR_FRAMES = 8

def _process_canvas(width: int, height: int) -> tuple[int, int]:
    scale = max(PROCESS_WIDTH, PROCESS_HEIGHT) / max(width, height)
    return (max(8, round(width * scale / 8) * 8), max(8, round(height * scale / 8) * 8))

def _content_rect(width: int, height: int, canvas: tuple[int, int]) -> tuple[int, int, int, int]:
    scale = min(canvas[0] / width, canvas[1] / height)
    w, h = (max(1, round(width * scale)), max(1, round(height * scale)))
    return ((canvas[0] - w) // 2, (canvas[1] - h) // 2, w, h)

def _write_png(path: Path, frame: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, encoded = cv2.imencode('REDACTED_1010', frame)
    if not ok:
        raise RuntimeError(f'REDACTED_4573{path}')
    encoded.tofile(str(path))

def _read_png(path: Path, flags: int=cv2.IMREAD_COLOR) -> np.ndarray:
    data = np.fromfile(str(path), dtype=np.uint8)
    frame = cv2.imdecode(data, flags)
    if frame is None:
        raise RuntimeError(f'REDACTED_4574{path}')
    return frame

def _frame_at(capture: cv2.VideoCapture, timestamp_us: int) -> np.ndarray:
    capture.set(cv2.CAP_PROP_POS_MSEC, timestamp_us / 1000)
    ok, frame = capture.read()
    if not ok:
        raise RuntimeError(f'REDACTED_4575{timestamp_us}us')
    return frame

def prepare(plan: dict[str, Any], *, work_dir: Path, crops: dict[str, tuple[float, float, float, float]]) -> None:
    frames_dir = work_dir / 'frames'
    masks_dir = work_dir / 'masks'
    frames_dir.mkdir(parents=True, exist_ok=True)
    masks_dir.mkdir(parents=True, exist_ok=True)
    spans = plan['visual_program']['spans']
    manifest: dict[str, Any] = {'fps': FPS, 'spans': []}
    global_index = 0
    canvas = None
    for span_index, span in enumerate(spans, start=1):
        source = Path(span['source_path'])
        start_us = int(span['source_start_us'])
        end_us = int(span['source_end_us'])
        candidate_id = str(span['visual_candidate_id'])
        crop = crops.get(candidate_id)
        count = max(1, round((end_us - start_us) * FPS / 1000000))
        capture = cv2.VideoCapture(str(source))
        if not capture.isOpened():
            raise RuntimeError(f'REDACTED_4576{source}')
        output_size = (int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
        if canvas is None:
            canvas = _process_canvas(*output_size)
            manifest['process_size'] = list(canvas)
        left, top, content_width, content_height = _content_rect(*output_size, canvas)
        first_global = global_index
        try:
            regions = _detect_text_regions(source, start_us=start_us, end_us=end_us, width=content_width, height=content_height, crop=crop)
            for local_index in range(count):
                timestamp_us = min(end_us - 1, start_us + round(local_index * 1000000 / FPS))
                frame = _frame_at(capture, timestamp_us)
                frame = cv2.resize(frame, (content_width, content_height), interpolation=cv2.INTER_AREA)
                frame = _crop_frame(frame, crop)
                mask = _text_mask(frame, regions)
                padded_frame = np.zeros((canvas[1], canvas[0], 3), dtype=np.uint8)
                padded_mask = np.zeros((canvas[1], canvas[0]), dtype=np.uint8)
                padded_frame[top:top + content_height, left:left + content_width] = frame
                padded_mask[top:top + content_height, left:left + content_width] = mask
                _write_png(frames_dir / f'{global_index:05d}REDACTED_1010', padded_frame)
                _write_png(masks_dir / f'{global_index:05d}REDACTED_1010', padded_mask)
                global_index += 1
        finally:
            capture.release()
        manifest['spans'].append({'span_index': span_index, 'candidate_id': candidate_id, 'source_path': str(source), 'source_start_us': start_us, 'source_end_us': end_us, 'crop': crop, 'first_global_frame': first_global, 'frame_count': count, 'output_size': list(output_size), 'REDACTED_4577': [left, top, content_width, content_height]})
        if span_index != len(spans):
            black = np.zeros((canvas[1], canvas[0], 3), dtype=np.uint8)
            clear = np.zeros((canvas[1], canvas[0]), dtype=np.uint8)
            for _ in range(SEPARATOR_FRAMES):
                _write_png(frames_dir / f'{global_index:05d}REDACTED_1010', black)
                _write_png(masks_dir / f'{global_index:05d}REDACTED_1010', clear)
                global_index += 1
    manifest['total_frames'] = global_index
    (work_dir / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')

def finalize(*, work_dir: Path, results_dir: Path, output_dir: Path, method: str='propainter_temporal_subtitle_inpaint_preserve_full_source_frame') -> None:
    manifest = json.loads((work_dir / 'manifest.json').read_text(encoding='utf-8'))
    repaired_dir = results_dir / 'frames' / 'frames'
    if not repaired_dir.is_dir():
        raise FileNotFoundError(repaired_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for span in manifest['spans']:
        source = Path(span['source_path'])
        start_us = int(span['source_start_us'])
        end_us = int(span['source_end_us'])
        crop_raw = span.get('crop')
        crop = tuple(crop_raw) if crop_raw is not None else None
        first_global = int(span['first_global_frame'])
        count = int(span['frame_count'])
        if span.get('output_range'):
            selected = span['output_range']
            first_global = int(selected['first_global_frame'])
            count = int(selected['frame_count'])
            start_us = int(selected['source_start_us'])
            end_us = int(selected['source_end_us'])
        candidate_id = str(span['candidate_id'])
        span_index = int(span['span_index'])
        output_size = tuple(span.get('output_size', [576, 1024]))
        content_rect = span.get('REDACTED_4577')
        temp_frames = work_dir / 'final' / f'{span_index:02d}-{candidate_id}'
        temp_frames.mkdir(parents=True, exist_ok=True)
        capture = cv2.VideoCapture(str(source))
        if not capture.isOpened():
            raise RuntimeError(f'REDACTED_4576{source}')
        try:
            for local_index in range(count):
                timestamp_us = min(end_us - 1, start_us + round(local_index * 1000000 / FPS))
                original = _frame_at(capture, timestamp_us)
                original = cv2.resize(original, output_size, interpolation=cv2.INTER_AREA)
                original = _crop_frame(original, crop)
                repaired = _read_png(repaired_dir / f'{first_global + local_index:04d}REDACTED_1010')
                mask = _read_png(work_dir / 'masks' / f'{first_global + local_index:05d}REDACTED_1010', cv2.IMREAD_GRAYSCALE)
                mask = cv2.dilate(mask, np.ones((5, 5), np.uint8), iterations=1)
                if content_rect is not None:
                    left, top, content_width, content_height = content_rect
                    repaired = repaired[top:top + content_height, left:left + content_width]
                    mask = mask[top:top + content_height, left:left + content_width]
                repaired = cv2.resize(repaired, output_size, interpolation=cv2.INTER_LANCZOS4)
                mask = cv2.resize(mask, output_size, interpolation=cv2.INTER_LINEAR)
                alpha = cv2.GaussianBlur(mask, (0, 0), 1.2).astype(np.float32) / 255.0
                alpha = alpha[:, :, None]
                final = np.clip(repaired.astype(np.float32) * alpha + original.astype(np.float32) * (1.0 - alpha), 0, 255).astype(np.uint8)
                _write_png(temp_frames / f'{local_index:05d}REDACTED_1010', final)
        finally:
            capture.release()
        proxy = output_dir / f'{span_index:02d}-{candidate_id}REDACTED_1051'
        subprocess.run(['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_1021', 'REDACTED_4578', str(FPS), 'REDACTED_1015', str(temp_frames / 'REDACTED_4579'), 'REDACTED_1016', 'REDACTED_1059', 'libx264', 'REDACTED_1060', 'medium', 'REDACTED_4580', '0', 'REDACTED_2405', 'yuv420p', 'REDACTED_1090', 'REDACTED_1091', str(proxy)], check=True)
        proxy.with_suffix('REDACTED_454').write_text(json.dumps({'source_path': str(source), 'source_start_us': start_us, 'source_end_us': end_us, 'candidate_id': candidate_id, 'crop': crop, 'method': method}, ensure_ascii=False, indent=2), encoding='utf-8')

def _parse_crops(values: list[str]) -> dict[str, tuple[float, float, float, float]]:
    crops: dict[str, tuple[float, float, float, float]] = {}
    for raw in values:
        candidate, x, y, width, height = raw.split(':')
        crops[candidate] = (float(x), float(y), float(width), float(height))
    return crops

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('prepare', 'finalize'))
    parser.add_argument('REDACTED_3413')
    parser.add_argument('REDACTED_4581', required=True)
    parser.add_argument('REDACTED_4582')
    parser.add_argument('REDACTED_1185')
    parser.add_argument('REDACTED_4583', action='append', default=[])
    args = parser.parse_args()
    if args.command == 'prepare':
        if not args.plan:
            parser.error('REDACTED_4584')
        plan = json.loads(Path(args.plan).read_text(encoding='utf-8'))
        prepare(plan, work_dir=Path(args.work_dir), crops=_parse_crops(args.crop_candidate))
    else:
        if not args.results_dir or not args.output_dir:
            parser.error('REDACTED_4585')
        finalize(work_dir=Path(args.work_dir), results_dir=Path(args.results_dir), output_dir=Path(args.output_dir))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
