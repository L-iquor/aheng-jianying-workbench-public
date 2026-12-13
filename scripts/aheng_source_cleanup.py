from __future__ import annotations
import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Any
import cv2
import numpy as np
_OCR_ENGINE: Any | None = None
CONFIG_PATH = Path(__file__).resolve().parents[1] / 'REDACTED_2619'
_CLEAN_PROXY_METHODS = {'ocr_direct_glyph_inpaint_preserve_full_source_frame', 'propainter_temporal_subtitle_inpaint_preserve_full_source_frame', 'sttn_temporal_subtitle_inpaint_preserve_full_source_frame'}

def original_source_interval_from_cleanup_proxy(span: dict[str, Any], *, package_root: Path | None=None, candidate: dict[str, Any]) -> tuple[int, int] | None:
    proxy = Path(str(span.get('source_path') or span.get('path') or '')).resolve()
    if package_root is None:
        parents = proxy.parents
        if len(parents) < 4 or parents[1].name != 'REDACTED_3834' or parents[2].name != 'REDACTED_5486':
            return None
        package_root = parents[3]
    package_root = package_root.resolve()
    proxy_root = (package_root / 'REDACTED_5486' / 'REDACTED_3834').resolve()
    if not proxy.is_file() or not proxy.is_relative_to(proxy_root):
        return None
    sidecar = proxy.with_suffix('REDACTED_454')
    if not sidecar.is_file():
        return None
    try:
        receipt = json.loads(sidecar.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return None
    candidate_id = str(span.get('visual_candidate_id', '')).strip()
    if receipt.get('method') not in _CLEAN_PROXY_METHODS or str(receipt.get('candidate_id', '')).strip() != candidate_id or candidate_id != str(candidate.get('candidate_id', '')).strip():
        return None
    original = Path(str(receipt.get('source_path', ''))).resolve()
    expected = (package_root / str(candidate.get('source_id', ''))).resolve()
    if not original.is_file() or original != expected or (not original.is_relative_to(package_root)):
        return None
    receipt_start = int(receipt.get('source_start_us', -1))
    receipt_end = int(receipt.get('source_end_us', -1))
    proxy_start = int(span.get('source_start_us', -1))
    proxy_end = int(span.get('source_end_us', -1))
    if not 0 <= proxy_start < proxy_end <= receipt_end - receipt_start:
        return None
    return (receipt_start + proxy_start, receipt_start + proxy_end)

def cleanup_proxy_evidence_view(span: dict[str, Any], *, candidate: dict[str, Any], package_root: Path | None=None) -> dict[str, Any] | None:
    mapped = original_source_interval_from_cleanup_proxy(span, package_root=package_root, candidate=candidate)
    if mapped is None:
        return None
    proxy = Path(str(span.get('source_path') or span.get('path') or '')).resolve()
    if package_root is None:
        package_root = proxy.parents[3]
    package_root = package_root.resolve()
    original_path = (package_root / str(candidate.get('source_id', ''))).resolve()
    projected = copy.deepcopy(span)
    proxy_start = int(projected['source_start_us'])
    display_offset = int(projected.get('display_source_start_us', proxy_start)) - proxy_start
    projected['source_start_us'], projected['source_end_us'] = mapped
    projected['duration_us'] = mapped[1] - mapped[0]
    projected['source_path'] = str(original_path)
    if 'path' in projected:
        projected['path'] = str(original_path)
    if 'display_source_start_us' in projected:
        projected['display_source_start_us'] = mapped[0] + display_offset
    source_mapping = projected.get('source_timeline_mapping')
    if isinstance(source_mapping, dict):
        source_mapping['source_start_us'] = mapped[0]
        source_mapping['source_end_us'] = mapped[1]
    privacy_review = candidate.get('privacy_review')
    if not isinstance(privacy_review, dict):
        privacy_review = {}
    reviewed_full_interval = privacy_review.get('reviewed_full_interval') is True
    projected['text_safety'] = {'review_method': str(privacy_review.get('review_method') or 'sampled_frame_model_review'), 'reviewed_full_interval': reviewed_full_interval, 'final_mp4_privacy_qa_required': not reviewed_full_interval, 'contact_result': str(privacy_review.get('contact_result') or 'clear'), 'regions': copy.deepcopy(privacy_review.get('regions') or [])}
    return projected

def _text_mask(frame: np.ndarray, regions: list[tuple[float, float, float, float]]) -> np.ndarray:
    height, width = frame.shape[:2]
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = np.zeros((height, width), dtype=np.uint8)
    for x, y, region_width, region_height in regions:
        left = max(0, round(x * width) - 5)
        top = max(0, round(y * height) - 5)
        right = min(width, round((x + region_width) * width) + 5)
        bottom = min(height, round((y + region_height) * height) + 5)
        if right <= left or bottom <= top:
            continue
        roi = hsv[top:bottom, left:right]
        white = cv2.inRange(roi, (0, 0, 155), (180, 185, 255))
        yellow = cv2.inRange(roi, (7, 55, 105), (48, 255, 255))
        red_low = cv2.inRange(roi, (0, 60, 95), (11, 255, 255))
        red_high = cv2.inRange(roi, (166, 60, 95), (180, 255, 255))
        local = cv2.bitwise_or(white, yellow)
        local = cv2.bitwise_or(local, red_low)
        local = cv2.bitwise_or(local, red_high)
        mask[top:bottom, left:right] = cv2.bitwise_or(mask[top:bottom, left:right], local)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    return cv2.dilate(mask, kernel, iterations=1)

def _crop_frame(frame: np.ndarray, crop: tuple[float, float, float, float] | None) -> np.ndarray:
    if crop is None:
        return frame
    original_height, original_width = frame.shape[:2]
    x, y, width, height = crop
    left = max(0, min(original_width - 2, round(x * original_width)))
    top = max(0, min(original_height - 2, round(y * original_height)))
    right = max(left + 2, min(original_width, round((x + width) * original_width)))
    bottom = max(top + 2, min(original_height, round((y + height) * original_height)))
    return cv2.resize(frame[top:bottom, left:right], (original_width, original_height), interpolation=cv2.INTER_LANCZOS4)

def _detect_text_regions(source: Path, *, start_us: int, end_us: int, width: int, height: int, crop: tuple[float, float, float, float] | None) -> list[tuple[float, float, float, float]]:
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        from rapidocr_onnxruntime import RapidOCR
        _OCR_ENGINE = RapidOCR()
    capture = cv2.VideoCapture(str(source))
    regions: list[tuple[float, float, float, float]] = []
    try:
        for fraction in (0.05, 0.2, 0.35, 0.5, 0.65, 0.8, 0.95):
            timestamp_us = start_us + round((end_us - start_us) * fraction)
            capture.set(cv2.CAP_PROP_POS_MSEC, timestamp_us / 1000)
            ok, frame = capture.read()
            if not ok:
                continue
            frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
            frame = _crop_frame(frame, crop)
            result, _ = _OCR_ENGINE(frame)
            for row in result or []:
                points, text, confidence = row
                if not str(text).strip() or float(confidence) < 0.35:
                    continue
                xs = [float(point[0]) for point in points]
                ys = [float(point[1]) for point in points]
                left, right = (min(xs), max(xs))
                top, bottom = (min(ys), max(ys))
                center_x = (left + right) / 2 / width
                center_y = (top + bottom) / 2 / height
                caption_top = 0.18 if crop is not None else 0.4
                is_caption = caption_top <= center_y <= 0.95
                is_ad = center_y >= 0.79 and center_x >= 0.52
                if not (is_caption or is_ad):
                    continue
                candidate = (left / width, top / height, (right - left) / width, (bottom - top) / height)
                if not any((abs(candidate[0] - prior[0]) < 0.04 and abs(candidate[1] - prior[1]) < 0.025 and (abs(candidate[2] - prior[2]) < 0.08) for prior in regions)):
                    regions.append(candidate)
    finally:
        capture.release()
    return regions

def _render_proxy(source: Path, output: Path, *, start_us: int, end_us: int, width: int, height: int, crop: tuple[float, float, float, float] | None, context: dict[str, int] | None=None) -> dict[str, Any]:
    duration_us = end_us - start_us
    if duration_us <= 0:
        raise ValueError(f'REDACTED_5487{start_us}-{end_us}')
    settings = json.loads(CONFIG_PATH.read_text(encoding='utf-8-sig'))['source_caption_cleanup']
    if settings['backend'] != 'sttn_same_shot_detail_v1':
        raise ValueError('REDACTED_5488')
    try:
        from scripts.aheng_sttn_subtitle_cleanup import render_proxy
    except ImportError:
        from aheng_sttn_subtitle_cleanup import render_proxy
    return render_proxy(source, output, start_us=start_us, end_us=end_us, crop=crop, settings=settings, context=context)

def _cache_key(source: Path, *, start_us: int, end_us: int, width: int, height: int, crop: tuple[float, float, float, float] | None, context: dict[str, int] | None=None) -> str:
    stat = source.stat()
    raw = json.dumps({'source': str(source.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'start_us': start_us, 'end_us': end_us, 'width': width, 'height': height, 'crop': crop, 'context': context, 'algorithm': 'REDACTED_5489'}, ensure_ascii=False, sort_keys=True).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()

def prepare_clean_visual_proxies(plan: dict[str, Any], *, package_root: Path, slot: str, candidate_crops: dict[str, tuple[float, float, float, float]] | None=None) -> dict[str, Any]:
    result = copy.deepcopy(plan)
    program = result.get('visual_program')
    if not isinstance(program, dict):
        raise ValueError('REDACTED_5490')
    output_dir = package_root / 'REDACTED_5486' / 'REDACTED_3834' / slot
    crops = candidate_crops or {}
    native_dimensions = {}
    for index, span in enumerate(program.get('spans', []), start=1):
        if not isinstance(span, dict):
            continue
        source = Path(str(span.get('source_path') or span.get('path') or ''))
        if not source.is_file():
            raise FileNotFoundError(source)
        start_us = int(span['source_start_us'])
        end_us = int(span['source_end_us'])
        dimensions = span.get('source_dimensions') or {}
        if not dimensions.get('width') or not dimensions.get('height'):
            if source not in native_dimensions:
                capture = cv2.VideoCapture(str(source))
                try:
                    native_dimensions[source] = (int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
                finally:
                    capture.release()
            dimensions = dict(zip(('width', 'height'), native_dimensions[source]))
        width, height = (int(dimensions['width']), int(dimensions['height']))
        if width <= 0 or height <= 0:
            raise ValueError(f'REDACTED_5491{source}')
        candidate_id = str(span.get('visual_candidate_id') or f'REDACTED_5492{index:02d}')
        crop = crops.get(candidate_id)
        proxy = output_dir / f'{index:02d}-{candidate_id}REDACTED_1051'
        sidecar = proxy.with_suffix('REDACTED_454')
        try:
            prior = source.with_suffix('REDACTED_454')
            own_sidecar = json.loads(prior.read_text(encoding='utf-8')) if source.parent.resolve() == output_dir.resolve() and prior.is_file() else {}
            source_is_proxy = source.resolve() == proxy.resolve() or own_sidecar.get('method') in _CLEAN_PROXY_METHODS
        except (OSError, json.JSONDecodeError):
            source_is_proxy = False
        if source_is_proxy:
            if not source.is_file():
                raise FileNotFoundError(source)
            proxy_candidate_id = str(own_sidecar.get('candidate_id', '')).strip()
            if proxy_candidate_id != candidate_id:
                raise ValueError(f"REDACTED_5493{source}REDACTED_5494{proxy_candidate_id or 'unknown'}REDACTED_5495{candidate_id}")
            span['text_safety'] = {**copy.deepcopy(span.get('text_safety', {})), 'review_method': 'full_interval_source_proxy_inpaint', 'reviewed_full_interval': True, 'final_mp4_privacy_qa_required': True, 'contact_result': 'source_caption_pixels_removed_without_mosaic', 'regions': []}
            continue
        key = _cache_key(source, start_us=start_us, end_us=end_us, width=width, height=height, crop=crop, context=span.get('cleanup_context_source_range'))
        proxy = output_dir / f'{index:02d}-{candidate_id}-{key[:12]}REDACTED_1051'
        sidecar = proxy.with_suffix('REDACTED_454')
        cached = False
        if proxy.is_file() and sidecar.is_file():
            try:
                sidecar_data = json.loads(sidecar.read_text(encoding='utf-8'))
                cached = sidecar_data.get('cache_key') == key
            except (OSError, json.JSONDecodeError):
                cached = False
        if not cached:
            processing = _render_proxy(source, proxy, start_us=start_us, end_us=end_us, width=width, height=height, crop=crop, context=span.get('cleanup_context_source_range'))
            sidecar.write_text(json.dumps({'cache_key': key, 'source_path': str(source), 'source_start_us': start_us, 'source_end_us': end_us, 'candidate_id': candidate_id, 'crop': crop, **processing}, ensure_ascii=False, indent=2), encoding='utf-8')
        duration_us = end_us - start_us
        span['source_path'] = str(proxy)
        span['path'] = str(proxy)
        span['source_start_us'] = 0
        span['source_end_us'] = duration_us
        span['source_dimensions'] = {'width': width, 'height': height}
        span['source_timeline_mapping'] = {'timeline_start_us': int(span['timeline_start_us']), 'timeline_end_us': int(span['timeline_end_us']), 'source_start_us': 0, 'source_end_us': duration_us, 'playback_rate': float(span.get('playback_rate', 1.0))}
        span['text_safety'] = {'processing_only': True, 'review_method': 'full_interval_source_proxy_inpaint', 'reviewed_full_interval': True, 'final_mp4_privacy_qa_required': True, 'contact_result': 'source_caption_pixels_removed_without_mosaic', 'regions': []}
        if crop is not None:
            span['framing'] = {**copy.deepcopy(span.get('framing', {})), 'mode': 'reviewed_face_free_crop_proxy', 'full_subject_reviewed': True, 'face_policy': 'forbid', 'decision_reason': 'REDACTED_5496', 'proxy_crop': {'x': crop[0], 'y': crop[1], 'width': crop[2], 'height': crop[3]}}
    program['privacy_effects'] = []
    return result

def _main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('REDACTED_3413', required=True)
    parser.add_argument('REDACTED_1549', required=True)
    parser.add_argument('REDACTED_1551', required=True)
    parser.add_argument('REDACTED_820', required=True)
    parser.add_argument('REDACTED_4583', action='append', default=[])
    args = parser.parse_args()
    crops: dict[str, tuple[float, float, float, float]] = {}
    for raw in args.crop_candidate:
        candidate, x, y, width, height = raw.split(':')
        crops[candidate] = (float(x), float(y), float(width), float(height))
    source_plan = json.loads(Path(args.plan).read_text(encoding='utf-8'))
    result = prepare_clean_visual_proxies(source_plan, package_root=Path(args.package_root), slot=args.slot, candidate_crops=crops)
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return 0
if __name__ == '__main__':
    raise SystemExit(_main())
