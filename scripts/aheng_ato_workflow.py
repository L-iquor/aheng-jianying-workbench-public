from __future__ import annotations
'REDACTED_1031'
import argparse
from collections import deque
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
import wave
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
FONT_CANDIDATES = (Path('REDACTED_1032'), Path('REDACTED_1033'), Path('REDACTED_1034'))

def _font(size: int) -> ImageFont.FreeTypeFont:
    path = next((p for p in FONT_CANDIDATES if p.is_file()), None)
    if path is None:
        raise RuntimeError('REDACTED_1035')
    return ImageFont.truetype(str(path), size=size)

def _run(command: list[str]) -> None:
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode:
        raise RuntimeError((completed.stderr or completed.stdout or 'REDACTED_1036').strip())

def _probe(path: Path) -> dict[str, float | int]:
    command = ['ffprobe', 'REDACTED_998', 'error', 'REDACTED_999', 'REDACTED_1000', 'REDACTED_1002', 'REDACTED_1037', 'REDACTED_1004', 'json', str(path)]
    data = json.loads(subprocess.run(command, check=True, capture_output=True, text=True).stdout)
    stream = data['streams'][0]
    num, den = (int(v) for v in stream['r_frame_rate'].split('/'))
    return {'width': int(stream['width']), 'height': int(stream['height']), 'fps': num / den, 'duration': float(data['format']['duration'])}

def review_action_window(source: Path, start_s: float, end_s: float, output_dir: Path, sample_hz: float=10.0, columns: int=5) -> dict:
    source = source.resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    metadata = _probe(source)
    if not 0 <= start_s < end_s <= float(metadata['duration']) + 0.05:
        raise ValueError('REDACTED_1038')
    if sample_hz <= 0 or columns <= 0:
        raise ValueError('REDACTED_1039')
    output_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = output_dir / 'frames'
    frames_dir.mkdir(parents=True, exist_ok=True)
    try:
        from scripts.aheng_media_inputs import batch_cached_media_frames
    except ImportError:
        from aheng_media_inputs import batch_cached_media_frames
    interval = 1.0 / sample_hz
    requested = []
    timestamp = start_s
    while timestamp <= end_s + 1e-06:
        requested.append((source.name, round(timestamp * 1000000)))
        timestamp += interval
    allowed = (round(start_s * 1000000), min(round(end_s * 1000000) + 1, round(float(metadata['duration']) * 1000000)))
    decoded = batch_cached_media_frames(source.parent, requested, allowed_ranges={key: allowed for key in requested})['frames']
    samples: list[dict] = []
    previous_gray = None
    seen_times = set()
    for key in requested:
        observation = decoded[key]
        actual_us = int(observation['actual_at_us'])
        if actual_us in seen_times:
            continue
        seen_times.add(actual_us)
        with Image.open(observation['path']) as image:
            gray = cv2.cvtColor(np.array(image.convert('RGB')), cv2.COLOR_RGB2GRAY)
        motion_score = float(cv2.absdiff(previous_gray, gray).mean()) if previous_gray is not None else 0.0
        sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        index = len(samples)
        frame_path = frames_dir / f'{index:03d}_{actual_us / 1000000:.6f}s.jpg'
        shutil.copy2(observation['path'], frame_path)
        samples.append({'index': index, 'source_time_s': actual_us / 1000000, 'requested_source_timestamp_us': key[1], 'decoded_source_timestamp_us': actual_us, **{name: observation[name] for name in ('pts', 'time_base_num', 'time_base_den')}, 'frame': str(frame_path), 'motion_score': round(motion_score, 3), 'sharpness': round(sharpness, 3)})
        previous_gray = gray
    if not samples:
        raise RuntimeError('REDACTED_1040')
    thumbs: list[Image.Image] = []
    label_height = 38
    thumb_width = 320
    for sample in samples:
        image = Image.open(sample['frame']).convert('RGB')
        target_height = max(1, round(image.height * thumb_width / image.width))
        image = image.resize((thumb_width, target_height), Image.Resampling.LANCZOS)
        tile = Image.new('RGB', (thumb_width, target_height + label_height), 'black')
        tile.paste(image, (0, 0))
        draw = ImageDraw.Draw(tile)
        draw.text((8, target_height + 5), f"{sample['source_time_s']:.3f}REDACTED_1041{sample['motion_score']:.1f}REDACTED_1042{sample['sharpness']:.0f}", font=_font(20), fill='white')
        thumbs.append(tile)
    rows = math.ceil(len(thumbs) / columns)
    tile_height = max((tile.height for tile in thumbs))
    sheet = Image.new('RGB', (columns * thumb_width, rows * tile_height), (24, 24, 24))
    for sample_index, tile in enumerate(thumbs):
        sheet.paste(tile, (sample_index % columns * thumb_width, sample_index // columns * tile_height))
    contact_sheet = output_dir / 'contact-sheet.jpg'
    sheet.save(contact_sheet, quality=94)
    stat = source.stat()
    result = {'schema': 'REDACTED_1043', 'source': str(source), 'source_identity': {'size': stat.st_size, 'mtime_ns': stat.st_mtime_ns}, 'source_start_s': round(start_s, 3), 'source_end_s': round(end_s, 3), 'sample_hz': sample_hz, 'timing_basis': 'actual_video_pts', 'contact_sheet': str(contact_sheet), 'samples': samples, 'selection_rule': 'REDACTED_1044'}
    report = output_dir / 'action-review.json'
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result

def _load_spec(path: Path) -> dict:
    data = json.loads(path.read_text(encoding='utf-8'))
    required = {'name', 'canvas', 'edit', 'grade', 'effects', 'music'}
    missing = sorted(required - set(data))
    if missing:
        raise ValueError('REDACTED_1045' + ', '.join(missing))
    if data.get('mode') != 'optional_ato_creative':
        raise ValueError('REDACTED_1046')
    return data

def _draw_text(frame: np.ndarray, text: str, xy: tuple[int, int], size: int, fill=(255, 255, 255), stroke=3, anchor='la') -> np.ndarray:
    image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(image)
    draw.text(xy, text, font=_font(size), fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0), anchor=anchor)
    return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)

def _fit_cover(frame: np.ndarray, width: int, height: int, scale: float=1.0) -> np.ndarray:
    source_h, source_w = frame.shape[:2]
    factor = max(width / source_w, height / source_h) * scale
    resized = cv2.resize(frame, (max(1, round(source_w * factor)), max(1, round(source_h * factor))))
    y = max(0, (resized.shape[0] - height) // 2)
    x = max(0, (resized.shape[1] - width) // 2)
    crop = resized[y:y + height, x:x + width]
    if crop.shape[:2] != (height, width):
        crop = cv2.resize(crop, (width, height))
    return crop

def _timeline_clips(spec: dict, fallback_source: Path | None) -> list[dict]:
    clips = spec['edit'].get('clips')
    if clips:
        result = []
        for index, row in enumerate(clips):
            path = Path(str(row['path'])).resolve()
            start, end = (float(row['start_s']), float(row['end_s']))
            if not path.is_file() or not 0 <= start < end <= float(_probe(path)['duration']) + 0.05:
                raise ValueError(f'REDACTED_1047{index + 1}REDACTED_1048')
            normalized = dict(row)
            normalized.update({'path': path, 'start_s': start, 'end_s': end})
            result.append(normalized)
        return result
    if fallback_source is None:
        raise ValueError('REDACTED_1049')
    return [{'path': fallback_source.resolve(), 'start_s': float(start), 'end_s': float(end)} for start, end in spec['edit']['source_ranges_s']]

def _concat_clips(clips: list[dict], output: Path, temp: Path, width: int, height: int, fps: float | None=None, keep_audio: bool=False) -> None:
    pieces = []
    for index, row in enumerate(clips):
        source, start, end = (row['path'], row['start_s'], row['end_s'])
        part = temp / f'REDACTED_1050{index:02d}REDACTED_1051'
        video_filter = f'REDACTED_1052{width}:{height}REDACTED_1053{width}:{height}REDACTED_1054'
        if fps:
            video_filter += f'REDACTED_1055{fps}'
        command = ['ffmpeg', 'REDACTED_998', 'error', 'REDACTED_1021', 'REDACTED_1013', str(start), 'REDACTED_1015', str(source), 'REDACTED_1056', str(end - start), 'REDACTED_1057', 'REDACTED_1058', 'REDACTED_1017', video_filter, 'REDACTED_1059', 'libx264', 'REDACTED_1060', 'veryfast', 'REDACTED_1061', '18']
        if keep_audio:
            command += ['REDACTED_1057', 'REDACTED_1062', 'REDACTED_1063', 'aac', 'REDACTED_1064', '48000']
        else:
            command += ['REDACTED_1016']
        command.append(str(part))
        _run(command)
        pieces.append(part)
    listing = temp / 'concat.txt'
    listing.write_text('\n'.join(('REDACTED_1065' + str(p).replace('REDACTED_1066', 'REDACTED_1067') + 'REDACTED_1066' for p in pieces)), encoding='utf-8')
    _run(['ffmpeg', 'REDACTED_998', 'error', 'REDACTED_1021', 'REDACTED_1068', 'concat', 'REDACTED_1069', '0', 'REDACTED_1015', str(listing), 'REDACTED_1070', 'copy', str(output)])

def _audio_beats(video: Path, temp: Path, minimum_gap=0.32) -> list[float]:
    audio = temp / 'audio.wav'
    _run(['ffmpeg', 'REDACTED_998', 'error', 'REDACTED_1021', 'REDACTED_1015', str(video), 'REDACTED_1071', 'REDACTED_1072', '1', 'REDACTED_1064', '16000', 'REDACTED_1063', 'pcm_s16le', str(audio)])
    with wave.open(str(audio), 'rb') as handle:
        rate = handle.getframerate()
        samples = np.frombuffer(handle.readframes(handle.getnframes()), dtype=np.int16).astype(np.float32)
    hop = 320
    envelope = np.array([np.sqrt(np.mean(samples[i:i + hop] ** 2) + 1) for i in range(0, len(samples), hop)])
    delta = np.maximum(0, np.diff(envelope, prepend=envelope[0]))
    threshold = float(np.quantile(delta, 0.82))
    candidates = np.where(delta >= threshold)[0]
    beats: list[float] = []
    for row in sorted(candidates, key=lambda i: float(delta[i]), reverse=True):
        t = row * hop / rate
        if all((abs(t - old) >= minimum_gap for old in beats)):
            beats.append(t)
    return sorted(beats)[:24]

def analyze_source(source: Path, report: Path) -> dict:
    meta = _probe(source)
    cap = cv2.VideoCapture(str(source))
    fps = float(meta['fps'])
    step = max(1, round(fps / 6))
    previous = None
    motion_rows: list[tuple[float, float]] = []
    luma, saturation = ([], [])
    frame_index = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if frame_index % step:
            frame_index += 1
            continue
        small = cv2.resize(frame, (160, 284))
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        luma.append(float(gray.mean()))
        saturation.append(float(hsv[:, :, 1].mean()))
        if previous is not None:
            motion_rows.append((frame_index / fps, float(cv2.absdiff(previous, gray).mean())))
        previous = gray
        frame_index += 1
    cap.release()
    values = np.array([v for _, v in motion_rows])
    threshold = float(np.quantile(values, 0.86)) if len(values) else 999
    scene_candidates = [round(t, 3) for t, value in motion_rows if value >= threshold]
    with tempfile.TemporaryDirectory(prefix='REDACTED_1073') as folder:
        beats = _audio_beats(source, Path(folder))
    portrait = int(meta['height']) > int(meta['width'])
    result = {'source': str(source.resolve()), 'media': meta, 'scene_change_candidates_s': scene_candidates[:40], 'music_onsets_s': [round(v, 3) for v in beats], 'motion_mean': round(float(values.mean()), 3) if len(values) else 0, 'luma_mean': round(float(np.mean(luma)), 2) if luma else 0, 'saturation_mean': round(float(np.mean(saturation)), 2) if saturation else 0, 'reframe': 'portrait_cover' if portrait else 'horizontal_to_portrait_subject_crop', 'usable_operations': ['REDACTED_1074', 'REDACTED_1075', 'REDACTED_1076', 'REDACTED_1077', 'REDACTED_1078', 'REDACTED_1079']}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result

def _apply_grade(frame: np.ndarray, grade: dict) -> np.ndarray:
    contrast = float(grade.get('contrast', 1.0))
    exposure = float(grade.get('exposure', 0.0))
    saturation = float(grade.get('saturation', 1.0))
    temperature = float(grade.get('temperature', 0.0))
    gamma = float(grade.get('gamma', 1.0))
    work = frame.astype(np.float32) * contrast + exposure * 255
    work[:, :, 2] += temperature * 24
    work[:, :, 0] -= temperature * 18
    work = np.clip(work, 0, 255).astype(np.uint8)
    hsv = cv2.cvtColor(work, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] *= saturation
    hsv[:, :, 1] = np.clip(hsv[:, :, 1], 0, 255)
    graded = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
    if abs(gamma - 1.0) > 0.001:
        lut = np.clip((np.arange(256, dtype=np.float32) / 255.0) ** gamma * 255.0, 0, 255).astype(np.uint8)
        graded = cv2.LUT(graded, lut)
    return graded

def _food_ripple(frame: np.ndarray, center: tuple[int, int], phase: float, opacity: float) -> None:
    if phase < 0 or phase > 1 or opacity <= 0:
        return
    color = (35, 176, 255)
    base = min(frame.shape[:2])
    overlay = frame.copy()
    for index in range(3):
        local = phase - index * 0.16
        if local < 0 or local > 1:
            continue
        radius = round(base * (0.035 + 0.16 * local))
        axes = (radius, max(8, round(radius * 0.34)))
        thickness = max(2, round(7 * (1 - local)))
        cv2.ellipse(overlay, center, axes, -7, 0, 360, color, thickness, cv2.LINE_AA)
    cv2.addWeighted(overlay, opacity, frame, 1 - opacity, 0, frame)

def _burst(frame: np.ndarray, center: tuple[int, int], amount: float) -> None:
    if amount <= 0:
        return
    radius = round(min(frame.shape[:2]) * (0.08 + 0.13 * amount))
    for angle in range(0, 360, 30):
        radians = math.radians(angle)
        inner = round(radius * 0.45)
        p1 = (center[0] + round(math.cos(radians) * inner), center[1] + round(math.sin(radians) * inner))
        p2 = (center[0] + round(math.cos(radians) * radius), center[1] + round(math.sin(radians) * radius))
        cv2.line(frame, p1, p2, (40, 220, 255), max(2, round(8 * amount)), cv2.LINE_AA)

def _selector(frame: np.ndarray, center: tuple[int, int], amount: float, number: int) -> None:
    if amount <= 0:
        return
    width = round(frame.shape[1] * (0.13 + 0.035 * amount))
    height = round(frame.shape[0] * (0.075 + 0.02 * amount))
    x1, y1, x2, y2 = (center[0] - width, center[1] - height, center[0] + width, center[1] + height)
    color = (45, 225, 255)
    corner = max(12, round(width * 0.24))
    thickness = max(2, round(4 * amount))
    for a, b in (((x1, y1), (x1 + corner, y1)), ((x1, y1), (x1, y1 + corner)), ((x2, y1), (x2 - corner, y1)), ((x2, y1), (x2, y1 + corner)), ((x1, y2), (x1 + corner, y2)), ((x1, y2), (x1, y2 - corner)), ((x2, y2), (x2 - corner, y2)), ((x2, y2), (x2, y2 - corner))):
        cv2.line(frame, a, b, color, thickness, cv2.LINE_AA)
    cv2.circle(frame, center, max(3, round(5 * amount)), color, -1, cv2.LINE_AA)
    cv2.putText(frame, f'{number:02d}', (x1, max(26, y1 - 12)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA)

def _track_colored_ball(frame: np.ndarray, previous_frame: np.ndarray | None, previous_ball: tuple[int, int] | None) -> tuple[int, int] | None:
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    yellow = cv2.inRange(hsv, np.array((20, 105, 105)), np.array((42, 255, 255)))
    red = cv2.bitwise_or(cv2.inRange(hsv, np.array((0, 125, 100)), np.array((10, 255, 255))), cv2.inRange(hsv, np.array((168, 125, 100)), np.array((180, 255, 255))))
    mask = cv2.bitwise_or(yellow, red)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    motion = None
    if previous_frame is not None:
        diff = cv2.absdiff(frame, previous_frame)
        motion = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
        motion = cv2.GaussianBlur(motion, (7, 7), 0)
    height, width = frame.shape[:2]
    candidates: list[tuple[float, tuple[int, int]]] = []
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        area = cv2.contourArea(contour)
        if area < 55 or area > width * height * 0.018:
            continue
        perimeter = cv2.arcLength(contour, True)
        circularity = 4 * math.pi * area / max(perimeter * perimeter, 1)
        if circularity < 0.28:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        if max(w, h) / max(min(w, h), 1) > 1.9:
            continue
        center = (x + w // 2, y + h // 2)
        moving = float(np.mean(motion[y:y + h, x:x + w])) if motion is not None else 0.0
        proximity = 0.0
        if previous_ball is not None:
            distance = math.dist(center, previous_ball)
            proximity = max(0.0, 1.0 - distance / (width * 0.55)) * 80
        size_score = min(area, 1800) / 18
        candidates.append((moving * 3.2 + proximity + circularity * 45 + size_score, center))
    if not candidates:
        return None
    score, center = max(candidates, key=lambda item: item[0])
    if previous_frame is not None and score < 90:
        return None
    return center

def _ball_trail(frame: np.ndarray, trail: deque[tuple[int, int]], center: tuple[int, int] | None, impact_amount: float) -> None:
    overlay = frame.copy()
    points = list(trail)
    for index in range(1, len(points)):
        age = index / max(len(points) - 1, 1)
        if math.dist(points[index - 1], points[index]) > frame.shape[1] * 0.18:
            continue
        color = (40, round(160 + 80 * age), 255)
        cv2.line(overlay, points[index - 1], points[index], color, max(2, round(3 + 8 * age)), cv2.LINE_AA)
    if center is not None:
        cv2.circle(overlay, center, 12, (50, 230, 255), 3, cv2.LINE_AA)
        cv2.circle(overlay, center, 4, (255, 255, 255), -1, cv2.LINE_AA)
        if impact_amount > 0:
            for scale, alpha in ((1.0, 1.0), (1.75, 0.55), (2.5, 0.25)):
                radius = round((24 + 72 * impact_amount) * scale)
                cv2.circle(overlay, center, radius, (30, 210, 255), max(2, round(7 * impact_amount * alpha)), cv2.LINE_AA)
    cv2.addWeighted(overlay, 0.76, frame, 0.24, 0, frame)

def _music_player_overlay(frame: np.ndarray, center_x: int, center_y: int, progress: float, title: str, captured_panel: np.ndarray | None=None, entrance: float=1.0) -> None:
    panel_w, panel_h = (760, 230)
    if captured_panel is not None:
        panel = cv2.resize(captured_panel, (panel_w, panel_h))
    else:
        panel = np.zeros((panel_h, panel_w, 3), dtype=np.uint8)
        panel[:] = (20, 24, 28)
        cv2.rectangle(panel, (0, 0), (panel_w - 1, panel_h - 1), (70, 220, 255), 5, cv2.LINE_AA)
        cv2.putText(panel, 'REDACTED_1080', (42, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (70, 220, 255), 2, cv2.LINE_AA)
        cv2.putText(panel, title[:34], (42, 97), cv2.FONT_HERSHEY_SIMPLEX, 0.82, (245, 245, 245), 2, cv2.LINE_AA)
        bar_x1, bar_x2, bar_y = (42, panel_w - 42, 154)
        cv2.line(panel, (bar_x1, bar_y), (bar_x2, bar_y), (80, 88, 96), 8, cv2.LINE_AA)
        cursor = round(bar_x1 + (bar_x2 - bar_x1) * np.clip(progress, 0.0, 1.0))
        cv2.line(panel, (bar_x1, bar_y), (cursor, bar_y), (70, 220, 255), 8, cv2.LINE_AA)
        cv2.circle(panel, (cursor, bar_y), 11, (250, 250, 250), -1, cv2.LINE_AA)
    src = np.float32([[0, 0], [panel_w - 1, 0], [panel_w - 1, panel_h - 1], [0, panel_h - 1]])
    entrance = float(np.clip(entrance, 0.0, 1.0))
    eased = 1.0 - (1.0 - entrance) ** 3
    half_w = frame.shape[1] * 0.38 * (0.72 + 0.28 * eased)
    half_h = frame.shape[0] * 0.075 * (0.72 + 0.28 * eased)
    center_y += round((1.0 - eased) * frame.shape[0] * 0.08)
    dst = np.float32([[center_x - half_w * 0.82, center_y - half_h], [center_x + half_w * 0.82, center_y - half_h], [center_x + half_w, center_y + half_h], [center_x - half_w, center_y + half_h]])
    matrix = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(panel, matrix, (frame.shape[1], frame.shape[0]))
    mask = cv2.warpPerspective(np.full((panel_h, panel_w), 215, dtype=np.uint8), matrix, (frame.shape[1], frame.shape[0]))
    alpha = (mask.astype(np.float32) / 255.0 * 0.86 * eased)[:, :, None]
    frame[:] = np.clip(warped.astype(np.float32) * alpha + frame.astype(np.float32) * (1 - alpha), 0, 255).astype(np.uint8)

def _warp_rgba_to_plane(frame: np.ndarray, asset: np.ndarray, center_x: int, center_y: int, width_ratio: float, height_ratio: float, opacity: float=1.0) -> None:
    source_h, source_w = asset.shape[:2]
    src = np.float32([[0, 0], [source_w - 1, 0], [source_w - 1, source_h - 1], [0, source_h - 1]])
    half_w = frame.shape[1] * width_ratio * 0.5
    half_h = frame.shape[0] * height_ratio * 0.5
    dst = np.float32([[center_x - half_w * 0.82, center_y - half_h], [center_x + half_w * 0.82, center_y - half_h], [center_x + half_w, center_y + half_h], [center_x - half_w, center_y + half_h]])
    matrix = cv2.getPerspectiveTransform(src, dst)
    color = cv2.warpPerspective(asset[:, :, :3], matrix, (frame.shape[1], frame.shape[0]))
    alpha = cv2.warpPerspective(asset[:, :, 3], matrix, (frame.shape[1], frame.shape[0])).astype(np.float32)
    alpha = (alpha / 255.0 * opacity)[:, :, None]
    frame[:] = np.clip(color.astype(np.float32) * alpha + frame.astype(np.float32) * (1 - alpha), 0, 255).astype(np.uint8)

def _blend_rgba(frame: np.ndarray, asset: np.ndarray, center: tuple[int, int], scale: float, opacity: float=1.0) -> None:
    target_w = max(2, round(asset.shape[1] * scale))
    target_h = max(2, round(asset.shape[0] * scale))
    resized = cv2.resize(asset, (target_w, target_h), interpolation=cv2.INTER_AREA)
    x1, y1 = (center[0] - target_w // 2, center[1] - target_h // 2)
    x2, y2 = (x1 + target_w, y1 + target_h)
    fx1, fy1, fx2, fy2 = (max(0, x1), max(0, y1), min(frame.shape[1], x2), min(frame.shape[0], y2))
    if fx1 >= fx2 or fy1 >= fy2:
        return
    ax1, ay1 = (fx1 - x1, fy1 - y1)
    ax2, ay2 = (ax1 + (fx2 - fx1), ay1 + (fy2 - fy1))
    crop = resized[ay1:ay2, ax1:ax2]
    alpha = (crop[:, :, 3].astype(np.float32) / 255.0 * opacity)[:, :, None]
    base = frame[fy1:fy2, fx1:fx2].astype(np.float32)
    frame[fy1:fy2, fx1:fx2] = np.clip(crop[:, :, :3].astype(np.float32) * alpha + base * (1 - alpha), 0, 255).astype(np.uint8)

def render_edit(spec: dict, source: Path | None, output: Path, report: Path) -> dict:
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='REDACTED_1081') as folder:
        temp = Path(folder)
        base = temp / 'base.mp4'
        clips = _timeline_clips(spec, source)
        width, height = (int(spec['canvas']['width']), int(spec['canvas']['height']))
        _concat_clips(clips, base, temp, width, height, float(spec['canvas'].get('fps', 30)), keep_audio=bool(spec['music'].get('voice_priority', False)))
        music_path = Path(str(spec['music'].get('path', ''))).resolve() if spec['music'].get('path') else None
        beats = _audio_beats(music_path if music_path and music_path.is_file() else base, temp)
        meta = _probe(base)
        fps = float(meta['fps'])
        cap = cv2.VideoCapture(str(base))
        asset_spec = spec['effects'].get('assets', {})
        bubble_asset = cv2.imread(str(asset_spec.get('emoji_bubble', '')), cv2.IMREAD_UNCHANGED)
        fly_asset = cv2.imread(str(asset_spec.get('emoji_cutout', '')), cv2.IMREAD_UNCHANGED)
        text_asset = cv2.imread(str(asset_spec.get('ground_text', '')), cv2.IMREAD_UNCHANGED)
        player_asset_path = str(asset_spec.get('player_capture', ''))
        player_cap = cv2.VideoCapture(player_asset_path) if Path(player_asset_path).is_file() else None
        foreground_session = None
        last_foreground_mask = None
        if any((bool(row.get('foreground_cutout', False)) for row in clips)):
            from rembg import new_session
            foreground_session = new_session('u2netp')
        silent = temp / 'visual.mp4'
        writer = cv2.VideoWriter(str(silent), cv2.VideoWriter_fourcc(*'mp4v'), fps, (width, height))
        prev_gray = None
        previous_frame = None
        previous_ball = None
        ball_trail: deque[tuple[int, int]] = deque(maxlen=8)
        points = None
        first_anchor = clips[0].get('track_anchor', {})
        anchor = np.array([width * float(first_anchor.get('x', 0.5)), height * float(first_anchor.get('y', 0.48))], dtype=np.float32)
        frame_index = 0
        trigger_times = [float(v) for v in spec['effects'].get('trigger_times_s', [])]
        boundaries = np.cumsum([row['end_s'] - row['start_s'] for row in clips[:-1]]).tolist()
        clip_starts = [0.0] + boundaries
        while True:
            ok, raw = cap.read()
            if not ok:
                break
            t = frame_index / fps
            clip_index = min(sum((t >= boundary for boundary in boundaries)), len(clips) - 1)
            current_clip = clips[clip_index]
            local_t = t - clip_starts[clip_index]
            if any((abs(t - boundary) <= 1.5 / fps for boundary in boundaries)):
                prev_gray, points = (None, None)
                previous_frame, previous_ball = (None, None)
                ball_trail.clear()
                last_foreground_mask = None
                anchor_spec = current_clip.get('track_anchor', {})
                anchor = np.array([width * float(anchor_spec.get('x', 0.5)), height * float(anchor_spec.get('y', 0.48))], dtype=np.float32)
            nearest = min([abs(t - b) for b in beats], default=99)
            pulse = max(0.0, 1.0 - nearest / 0.16)
            frame = _fit_cover(raw, width, height, 1 + pulse * float(spec['edit'].get('beat_punch_scale', 0.025)))
            clip_grade = dict(spec['grade'])
            clip_grade.update(current_clip.get('grade', {}))
            frame = _apply_grade(frame, clip_grade)
            clean_for_occlusion = frame.copy()
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if prev_gray is None:
                mask = np.zeros_like(gray)
                x1, y1, x2, y2 = (int(width * 0.22), int(height * 0.25), int(width * 0.78), int(height * 0.7))
                mask[y1:y2, x1:x2] = 255
                points = cv2.goodFeaturesToTrack(gray, 80, 0.01, 8, mask=mask)
            elif points is not None and len(points) >= 6:
                nxt, status, _ = cv2.calcOpticalFlowPyrLK(prev_gray, gray, points, None)
                good_old = points[status.ravel() == 1].reshape(-1, 2)
                good_new = nxt[status.ravel() == 1].reshape(-1, 2)
                if len(good_new) >= 6:
                    motion = np.median(good_new - good_old, axis=0)
                    anchor += motion
                    points = good_new.reshape(-1, 1, 2)
            prev_gray = gray
            anchor[0] = np.clip(anchor[0], width * 0.18, width * 0.82)
            anchor[1] = np.clip(anchor[1], height * 0.25, height * 0.72)
            effect_amount = max([1 - abs(t - value) / 0.42 for value in trigger_times] + [0])
            effect_style = spec['effects'].get('style')
            detected_ball = None
            if effect_style == 'tennis_ball_trail' and current_clip.get('kind', 'primary') != 'emotion':
                clean_frame = frame.copy()
                detected_ball = _track_colored_ball(frame, previous_frame, previous_ball)
                if detected_ball is not None:
                    if previous_ball is not None and math.dist(detected_ball, previous_ball) > width * 0.18:
                        ball_trail.clear()
                    ball_trail.append(detected_ball)
                    previous_ball = detected_ball
                elif ball_trail:
                    ball_trail.popleft()
                _ball_trail(frame, ball_trail, detected_ball, max(0, effect_amount))
                previous_frame = clean_frame
            elif effect_style == 'optical_selector':
                number = min(range(len(trigger_times)), key=lambda i: abs(t - trigger_times[i])) + 1 if trigger_times else 1
                _selector(frame, (round(anchor[0]), round(anchor[1])), max(0, effect_amount), number)
            elif effect_style == 'food_ripple':
                pass
            elif current_clip.get('kind', 'primary') != 'emotion':
                _burst(frame, (round(anchor[0]), round(anchor[1])), max(0, effect_amount))
            if bool(current_clip.get('bubble_emoji', False)) and bubble_asset is not None:
                duration_now = float(current_clip['end_s'] - current_clip['start_s'])
                appear = float(np.clip(local_t / 0.22, 0.0, 1.0))
                disappear = float(np.clip((duration_now - local_t) / 0.28, 0.0, 1.0))
                life = min(appear, disappear)
                pop = 1.0 + 0.08 * math.sin(min(local_t / 0.32, 1.0) * math.pi)
                _warp_rgba_to_plane(frame, bubble_asset, round(anchor[0] + width * 0.18), round(height * (0.51 - 0.018 * life) + (anchor[1] - height * 0.48) * 0.35), 0.46 * pop, 0.2 * pop, 0.96 * life)
            if bool(current_clip.get('emoji_fly', False)) and fly_asset is not None:
                trigger = float(current_clip.get('emoji_trigger_s', 0.8))
                flight = np.clip((local_t - trigger) / 0.75, 0.0, 1.0)
                entrance = np.clip((local_t - (trigger - 0.12)) / 0.12, 0.0, 1.0)
                if entrance > 0:
                    if detected_ball is not None and local_t <= trigger + 0.12:
                        emoji_center = detected_ball
                    else:
                        emoji_center = (round(width * (0.48 + 0.32 * flight)), round(height * (0.66 - 0.56 * flight - 0.06 * math.sin(flight * math.pi))))
                    _blend_rgba(frame, fly_asset, emoji_center, 0.1 + 0.12 * entrance + 0.08 * flight, entrance)
            if bool(current_clip.get('text_follow', False)) and text_asset is not None:
                duration_now = float(current_clip['end_s'] - current_clip['start_s'])
                reveal = float(np.clip(local_t / 0.28, 0.0, 1.0))
                hide = float(np.clip((duration_now - local_t) / 0.35, 0.0, 1.0))
                text_life = min(reveal, hide)
                _warp_rgba_to_plane(frame, text_asset, round(anchor[0]), round(height * (0.75 - 0.02 * text_life) + (anchor[1] - height * 0.48) * 0.42), 0.62 * (0.86 + 0.14 * text_life), 0.11 * (0.86 + 0.14 * text_life), 0.92 * text_life)
            if bool(current_clip.get('food_ripple', False)):
                trigger = float(current_clip.get('food_trigger_s', 0.65))
                phase = (local_t - trigger) / float(current_clip.get('food_ripple_duration_s', 1.0))
                opacity = float(np.clip(1.0 - max(0.0, phase) * 0.72, 0.0, 0.88))
                _food_ripple(frame, (round(anchor[0]), round(anchor[1])), phase, opacity)
            if bool(current_clip.get('player_ui', False)):
                duration_now = float(current_clip['end_s'] - current_clip['start_s'])
                enter = float(np.clip(local_t / 0.3, 0.0, 1.0))
                leave = float(np.clip((duration_now - local_t) / 0.34, 0.0, 1.0))
                player_life = min(enter, leave)
                captured_panel = None
                if player_cap is not None:
                    player_cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, local_t) * 1000)
                    panel_ok, captured_panel = player_cap.read()
                    if not panel_ok:
                        captured_panel = None
                _music_player_overlay(frame, round(anchor[0]), round(height * 0.72 + (anchor[1] - height * 0.48) * 0.45), local_t / max(duration_now, 0.01), str(spec['effects'].get('player_title', 'REDACTED_1082')), captured_panel, player_life)
            if bool(current_clip.get('foreground_cutout', False)) and foreground_session is not None:
                if last_foreground_mask is None or frame_index % 2 == 0:
                    from rembg import remove
                    small = cv2.resize(clean_for_occlusion, (360, 640), interpolation=cv2.INTER_AREA)
                    small_rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
                    mask_small = remove(small_rgb, session=foreground_session, only_mask=True)
                    last_foreground_mask = cv2.resize(mask_small, (width, height), interpolation=cv2.INTER_LINEAR)
                    last_foreground_mask = cv2.GaussianBlur(last_foreground_mask, (7, 7), 0)
                alpha = (last_foreground_mask.astype(np.float32) / 255.0)[:, :, None]
                frame = np.clip(clean_for_occlusion.astype(np.float32) * alpha + frame.astype(np.float32) * (1 - alpha), 0, 255).astype(np.uint8)
            if effect_amount > 0 and str(spec['effects'].get('trigger_label', '')).strip():
                frame = _draw_text(frame, str(spec['effects'].get('trigger_label', 'ACTION')), (round(anchor[0]), round(anchor[1] - height * 0.12)), round(28 + 18 * effect_amount), fill=(255, 220, 40), anchor='mm')
            if bool(spec['effects'].get('debug_tracking', False)):
                cv2.circle(frame, (round(anchor[0]), round(anchor[1])), 7, (255, 80, 80), -1)
            writer.write(frame)
            frame_index += 1
        cap.release()
        if player_cap is not None:
            player_cap.release()
        writer.release()
        audio_source = music_path if music_path and music_path.is_file() else base
        gain = float(spec['music'].get('volume', 0.316227766))
        duration = float(_probe(base)['duration'])
        fade_out = max(0.2, duration - 0.45)
        _run(['ffmpeg', 'REDACTED_998', 'error', 'REDACTED_1021', 'REDACTED_1015', str(silent), 'REDACTED_1083', 'REDACTED_1084', 'REDACTED_1015', str(audio_source), 'REDACTED_1085', f'REDACTED_1086{gain}REDACTED_1087{fade_out}REDACTED_1088', 'REDACTED_1057', 'REDACTED_1058', 'REDACTED_1057', 'REDACTED_1089', 'REDACTED_1059', 'libx264', 'REDACTED_1060', 'medium', 'REDACTED_1061', '18', 'REDACTED_1063', 'aac', 'REDACTED_1056', str(duration), 'REDACTED_1090', 'REDACTED_1091', str(output)])
    result = {'sources': [{'path': str(row['path']), 'start_s': row['start_s'], 'end_s': row['end_s'], 'kind': row.get('kind', 'primary'), 'player_ui': bool(row.get('player_ui', False))} for row in clips], 'output': str(output.resolve()), 'duration_s': _probe(output)['duration'], 'detected_beats_s': [round(v, 3) for v in beats], 'action_triggers_s': trigger_times, 'tracking': 'moving_red_yellow_ball' if spec['effects'].get('style') == 'tennis_ball_trail' else 'optical_flow_feature_anchor', 'music_policy': spec['music']}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result

def calculate_tracking(source: Path, start_s: float, end_s: float, anchor_x: float, anchor_y: float, output: Path, *, sample_hz: float=10.0, region_width: float=0.36, region_height: float=0.28) -> dict:
    meta = _probe(source)
    duration = float(meta['duration'])
    if not source.is_file() or not 0 <= start_s < end_s <= duration + 0.05:
        raise ValueError('REDACTED_1092')
    if not (0 <= anchor_x <= 1 and 0 <= anchor_y <= 1 and (0 < region_width <= 1) and (0 < region_height <= 1) and (sample_hz > 0)):
        raise ValueError('REDACTED_1093')
    cap = cv2.VideoCapture(str(source))
    cap.set(cv2.CAP_PROP_POS_MSEC, start_s * 1000.0)
    ok, frame = cap.read()
    if not ok:
        cap.release()
        raise RuntimeError('REDACTED_1094')
    source_height, source_width = frame.shape[:2]
    factor = min(1.0, 1280 / max(source_width, source_height))
    width, height = (round(source_width * factor), round(source_height * factor))
    anchor = np.array([width * anchor_x, height * anchor_y], dtype=np.float32)
    previous_gray = None
    points = None
    rows: list[dict] = []
    last_row = None

    def seed(gray: np.ndarray, center: np.ndarray) -> np.ndarray | None:
        mask = np.zeros_like(gray)
        half_w, half_h = (round(width * region_width / 2), round(height * region_height / 2))
        x1, x2 = (max(0, round(center[0]) - half_w), min(width, round(center[0]) + half_w))
        y1, y2 = (max(0, round(center[1]) - half_h), min(height, round(center[1]) + half_h))
        mask[y1:y2, x1:x2] = 255
        return cv2.goodFeaturesToTrack(gray, 100, 0.01, 7, mask=mask, blockSize=7)
    try:
        while ok:
            actual_us = round(cap.get(cv2.CAP_PROP_POS_MSEC) * 1000)
            if actual_us >= round(end_s * 1000000):
                break
            if actual_us < round(start_s * 1000000):
                ok, frame = cap.read()
                continue
            if last_row is not None and actual_us <= last_row['source_timestamp_us']:
                raise RuntimeError('REDACTED_1095')
            working = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA) if factor < 1 else frame
            gray = cv2.cvtColor(working, cv2.COLOR_BGR2GRAY)
            inlier_count = 0
            if previous_gray is None:
                points = seed(gray, anchor)
                if points is None or len(points) < 6:
                    raise RuntimeError(f'REDACTED_1096{actual_us}us')
                inlier_count = len(points)
            else:
                nxt, status, _ = cv2.calcOpticalFlowPyrLK(previous_gray, gray, points, None, winSize=(31, 31), maxLevel=3, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
                if nxt is None or status is None or int(status.sum()) < 6:
                    raise RuntimeError(f'REDACTED_1097{actual_us}us')
                good_old = points[status.ravel() == 1].reshape(-1, 2)
                good_new = nxt[status.ravel() == 1].reshape(-1, 2)
                affine, inliers = cv2.estimateAffinePartial2D(good_old, good_new, method=cv2.RANSAC, ransacReprojThreshold=3.0)
                if affine is None or inliers is None or int(inliers.sum()) < 6:
                    raise RuntimeError(f'REDACTED_1098{actual_us}us')
                anchor = cv2.transform(anchor.reshape(1, 1, 2), affine).reshape(2)
                points = good_new[inliers.ravel() == 1].reshape(-1, 1, 2)
                inlier_count = len(points)
            if not (0 <= anchor[0] < width and 0 <= anchor[1] < height):
                raise RuntimeError(f'REDACTED_1099{actual_us}us')
            last_row = {'time_s': (actual_us - round(start_s * 1000000)) / 1000000, 'source_timestamp_us': actual_us, 'x': round(float(anchor[0] / width), 6), 'y': round(float(anchor[1] / height), 6), 'inlier_count': inlier_count}
            if not rows or actual_us - rows[-1]['source_timestamp_us'] >= 1000000 / sample_hz - 1:
                rows.append(last_row)
            previous_gray = gray
            ok, frame = cap.read()
    finally:
        cap.release()
    if last_row is not None and rows[-1] != last_row:
        rows.append(last_row)
    if len(rows) < 2:
        raise RuntimeError('REDACTED_1100')
    result = {'schema': 'REDACTED_1101', 'source': str(source.resolve()), 'source_start_s': start_s, 'source_end_s': end_s, 'source_width': source_width, 'source_height': source_height, 'tracking_width': width, 'tracking_height': height, 'coordinate_space': 'normalized_source', 'source_orientation': 'display', 'source_identity': {'bytes': source.stat().st_size, 'modified_ns': source.stat().st_mtime_ns}, 'tracking_region': {'width': region_width, 'height': region_height}, 'points': rows}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result

def _load_tracking(path: Path, source: Path, start_s: float, end_s: float) -> dict:
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('schema') != 'REDACTED_1101':
        raise ValueError('REDACTED_1102')
    if Path(str(data.get('source', ''))).resolve() != source.resolve():
        raise ValueError('REDACTED_1103')
    if abs(float(data.get('source_start_s', -1)) - start_s) > 0.02:
        raise ValueError('REDACTED_1104')
    if abs(float(data.get('source_end_s', -1)) - end_s) > 0.02:
        raise ValueError('REDACTED_1105')
    points = data.get('points')
    if not isinstance(points, list) or len(points) < 2:
        raise ValueError('REDACTED_1106')
    return data

def build_native_draft(spec: dict, source: Path | None, output_receipt: Path) -> dict:
    plan_path = spec.get('execution_plan')
    if spec.get('trained_editing') and (not plan_path):
        raise ValueError('REDACTED_1107')
    if plan_path:
        from scripts.jianying.plan_builder import build_from_plan
        from scripts.visual_diversity import assert_plan_delivery_diversity
        plan_path = Path(plan_path).resolve()
        assert_plan_delivery_diversity(plan_path)
        transaction, result = build_from_plan(plan_path, history_root=output_receipt.parent / 'history')
        result = {**result, 'transaction_id': transaction.transaction_id, 'execution_plan': str(plan_path), 'formal_export': False}
        output_receipt.parent.mkdir(parents=True, exist_ok=True)
        output_receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        return result
    clips = _timeline_clips(spec, source)
    from jianying_creator_cli import invoke as invoke_creator_cli
    creator_probe = invoke_creator_cli(['commands'], cwd=Path.cwd())
    if creator_probe.returncode != 0:
        raise RuntimeError('REDACTED_1108')
    creator_payload = json.loads(creator_probe.stdout)
    if creator_payload.get('schema') != 'REDACTED_1109':
        raise RuntimeError('REDACTED_1110')
    current_dir = os.path.dirname(os.path.abspath(__file__))
    env_root = os.getenv('JY_SKILL_ROOT', '').strip()
    candidates = [env_root, os.path.abspath(os.path.join(current_dir, '..', 'skills', 'REDACTED_1111')), 'REDACTED_1112']
    scripts_path = next((os.path.join(path, 'scripts') for path in candidates if path and os.path.isfile(os.path.join(path, 'scripts', 'jy_wrapper.py'))), None)
    if not scripts_path:
        raise ImportError('REDACTED_1113')
    if scripts_path not in sys.path:
        sys.path.insert(0, scripts_path)
    from jy_wrapper import JyProject
    import pyJianYingDraft as draft
    native = spec.get('native', {})
    configured_root = str(native.get('draft_root', '')).strip()
    root = Path(configured_root) if configured_root else output_receipt.parent / 'REDACTED_1114'
    root.mkdir(parents=True, exist_ok=True)
    name = f"{spec['name']}REDACTED_1115{time.strftime('REDACTED_1116')}_{uuid.uuid4().hex[:6]}"
    width, height = (int(spec['canvas']['width']), int(spec['canvas']['height']))
    project = JyProject(name, width=width, height=height, drafts_root=str(root), overwrite=True)
    filter_name = str(native.get('filter', 'REDACTED_1117'))
    filter_intensity = float(native.get('filter_intensity', 55.0))
    filter_type = project._resolve_enum(draft.FilterType, filter_name)
    if filter_type is None:
        raise ValueError(f'REDACTED_1118{filter_name}')
    transitions = list(native.get('transitions', ['REDACTED_1119', 'REDACTED_1120', 'REDACTED_1121']))
    primary_track = str(native.get('video_track', 'REDACTED_1122'))
    cursor_us = 0
    video_segments = []
    clip_starts_us: list[int] = []
    for index, row in enumerate(clips):
        source_duration_us = round((row['end_s'] - row['start_s']) * 1000000)
        speed = float(row.get('speed', 1.0))
        if speed <= 0:
            raise ValueError(f'REDACTED_1123{index + 1}REDACTED_1124')
        duration_us = round(source_duration_us / speed)
        segment = project.add_media_safe(str(row['path']), start_time=cursor_us, duration=duration_us, source_start=round(row['start_s'] * 1000000), track_name=primary_track)
        if segment is None:
            raise RuntimeError(f'REDACTED_1123{index + 1}REDACTED_1125')
        if speed != 1.0:
            segment.source_timerange.duration = source_duration_us
            segment.speed.speed = speed
        segment.clip_settings = draft.ClipSettings(alpha=float(row.get('alpha', 1.0)), rotation=float(row.get('rotation', 0.0)), scale_x=float(row.get('scale', 1.0)), scale_y=float(row.get('scale', 1.0)), transform_x=float(row.get('x', 0.0)), transform_y=float(row.get('y', 0.0)))
        segment.volume = 0.82 if bool(spec.get('music', {}).get('voice_priority', False)) else 0.0
        segment.add_filter(filter_type, intensity=filter_intensity)
        grade = dict(spec.get('grade', {}))
        grade.update(row.get('grade', {}))
        native_adjustments = {draft.KeyframeProperty.contrast: float(grade.get('contrast', 1.0)) - 1.0, draft.KeyframeProperty.saturation: float(grade.get('saturation', 1.0)) - 1.0, draft.KeyframeProperty.brightness: float(grade.get('exposure', 0.0))}
        for prop, value in native_adjustments.items():
            value = float(np.clip(value, -1.0, 1.0))
            segment.add_keyframe(prop, 0, value)
            segment.add_keyframe(prop, duration_us, value)
        for keyframe in row.get('keyframes', []):
            property_name = str(keyframe['property'])
            try:
                property_type = getattr(draft.KeyframeProperty, property_name)
            except AttributeError as exc:
                raise ValueError(f'REDACTED_1126{property_name}') from exc
            segment.add_keyframe(property_type, round(float(keyframe['time_s']) * 1000000), float(keyframe['value']))
        transition_config = row.get('transition_before')
        if video_segments and transition_config:
            if isinstance(transition_config, str):
                transition_name = transition_config
                transition_duration = '0.28s'
            else:
                transition_name = str(transition_config['name'])
                transition_duration = f"{float(transition_config.get('duration_s', 0.28)):.3f}s"
            transition = project.add_transition_simple(transition_name, video_segment=video_segments[-1], duration=transition_duration)
            if transition is None:
                raise ValueError(f'REDACTED_1127{transition_name}')
        clip_starts_us.append(cursor_us)
        video_segments.append(segment)
        cursor_us += duration_us
    native_effects = native.get('effects', [])
    for index, effect in enumerate(native_effects):
        effect_name = str(effect['name'])
        effect_type = project._resolve_enum(draft.VideoSceneEffectType, effect_name)
        if effect_type is None:
            raise ValueError(f'REDACTED_1128{effect_name}')
        track_name = f'REDACTED_1129{index + 1:02d}'
        project._ensure_track(draft.TrackType.effect, track_name)
        project.script.add_effect(effect_type, draft.Timerange(round(float(effect['start_s']) * 1000000), round(float(effect.get('duration_s', 0.55)) * 1000000)), track_name=track_name)
    player = native.get('player_ui')
    player_ui_summary = None
    if isinstance(player, dict):
        clip_index = int(player['clip_index'])
        if clip_index < 0 or clip_index >= len(clips):
            raise ValueError('REDACTED_1130')
        row = clips[clip_index]
        duration_us = round((row['end_s'] - row['start_s']) * 1000000)
        tracking_path = Path(str(player['tracking_path'])).resolve()
        tracking = _load_tracking(tracking_path, row['path'], row['start_s'], row['end_s'])
        title = str(player.get('title', 'REDACTED_1080'))
        subtitle = str(player.get('subtitle', spec.get('music', {}).get('title', 'REDACTED_1131')))
        timecode = str(player.get('timecode', 'REDACTED_1132'))
        player_segment = project.add_text_simple(f'{title}\n{subtitle}\n{timecode}', start_time=clip_starts_us[clip_index], duration=duration_us, track_name='REDACTED_1133', anim_in=str(player.get('animation', 'REDACTED_1134')), anim_in_duration='0.30s', style=draft.TextStyle(size=float(player.get('font_size', 8.6)), bold=True, color=(1.0, 0.91, 0.63), align=1, letter_spacing=1, line_spacing=4, auto_wrapping=True, max_line_width=0.72), border=draft.TextBorder(color=(0.05, 0.03, 0.02), alpha=0.95, width=24.0), background=draft.TextBackground(color='REDACTED_1135', style=1, alpha=0.88, round_radius=0.28, height=0.24, width=0.76), clip_settings=draft.ClipSettings(scale_x=1.0, scale_y=1.0))
        offset_x = float(player.get('offset_x', 0.0))
        offset_y = float(player.get('offset_y', 0.44))
        tracking_points = tracking['points']
        max_track_delta = float(player.get('max_track_delta', 0.0))
        if max_track_delta > 0.0:
            smoothed_points = []
            smooth_x = float(tracking_points[0]['x'])
            smooth_y = float(tracking_points[0]['y'])
            for point in tracking_points:
                smooth_x += float(np.clip(float(point['x']) - smooth_x, -max_track_delta, max_track_delta))
                smooth_y += float(np.clip(float(point['y']) - smooth_y, -max_track_delta, max_track_delta))
                smoothed_points.append({'time_s': point['time_s'], 'x': smooth_x, 'y': smooth_y})
            tracking_points = smoothed_points
        track_min_x = float(player.get('track_min_x', 0.28))
        track_max_x = float(player.get('track_max_x', 0.72))
        track_min_y = float(player.get('track_min_y', 0.28))
        track_max_y = float(player.get('track_max_y', 0.68))
        for point in tracking_points:
            offset_us = min(duration_us, max(0, round(float(point['time_s']) * 1000000)))
            visible_x = float(np.clip(float(point['x']), track_min_x, track_max_x))
            visible_y = float(np.clip(float(point['y']), track_min_y, track_max_y))
            player_segment.add_keyframe(draft.KeyframeProperty.position_x, offset_us, (visible_x - 0.5) * 2.0 + offset_x)
            player_segment.add_keyframe(draft.KeyframeProperty.position_y, offset_us, (0.5 - visible_y) * 2.0 + offset_y)
        player_segment.add_keyframe(draft.KeyframeProperty.uniform_scale, 0, 0.88)
        player_segment.add_keyframe(draft.KeyframeProperty.uniform_scale, min(duration_us, 320000), 1.04)
        player_segment.add_keyframe(draft.KeyframeProperty.uniform_scale, duration_us, 1.0)
        player_ui_summary = {'clip_index': clip_index, 'tracking_path': str(tracking_path), 'points': len(tracking['points']), 'title': title, 'subtitle': subtitle}
    overlay_summaries = []
    for index, overlay in enumerate(native.get('overlays', [])):
        overlay_type = str(overlay.get('type', 'media'))
        start_us = round(float(overlay['start_s']) * 1000000)
        duration_us = round(float(overlay['duration_s']) * 1000000)
        track_name = str(overlay.get('track_name', f'REDACTED_1136{index + 1:02d}'))
        clip_settings = draft.ClipSettings(alpha=float(overlay.get('alpha', 1.0)), rotation=float(overlay.get('rotation', 0.0)), scale_x=float(overlay.get('scale', 1.0)), scale_y=float(overlay.get('scale', 1.0)), transform_x=float(overlay.get('x', 0.0)), transform_y=float(overlay.get('y', 0.0)))
        if overlay_type == 'sticker':
            project._ensure_track(draft.TrackType.sticker, track_name)
            segment = draft.StickerSegment(str(overlay['resource_id']), draft.Timerange(start_us, duration_us), clip_settings=clip_settings)
            project.script.add_segment(segment, track_name)
            source_value = str(overlay['resource_id'])
        elif overlay_type == 'media':
            media_path = Path(str(overlay['path'])).resolve()
            if not media_path.is_file():
                raise FileNotFoundError(f'REDACTED_1137{media_path}')
            segment = project.add_media_safe(str(media_path), start_time=start_us, duration=duration_us, source_start=0, track_name=track_name, strict_source_duration=False)
            if segment is None:
                raise RuntimeError(f'REDACTED_1138{media_path}')
            segment.clip_settings = clip_settings
            segment.volume = 0.0
            source_value = str(media_path)
        else:
            raise ValueError(f'REDACTED_1139{overlay_type}')
        for keyframe in overlay.get('keyframes', []):
            property_name = str(keyframe['property'])
            try:
                property_type = getattr(draft.KeyframeProperty, property_name)
            except AttributeError as exc:
                raise ValueError(f'REDACTED_1140{property_name}') from exc
            segment.add_keyframe(property_type, round(float(keyframe['time_s']) * 1000000), float(keyframe['value']))
        overlay_summaries.append({'type': overlay_type, 'track_name': track_name, 'source': source_value, 'start_s': float(overlay['start_s']), 'duration_s': float(overlay['duration_s']), 'keyframes': len(overlay.get('keyframes', []))})
    text_overlay_summaries = []
    for index, text_overlay in enumerate(native.get('text_overlays', [])):
        start_us = round(float(text_overlay['start_s']) * 1000000)
        duration_us = round(float(text_overlay['duration_s']) * 1000000)
        track_name = str(text_overlay.get('track_name', f'REDACTED_1141{index + 1:02d}'))
        style = draft.TextStyle(size=float(text_overlay.get('font_size', 8.0)), bold=bool(text_overlay.get('bold', True)), color=tuple(text_overlay.get('color', [1.0, 1.0, 1.0])), align=int(text_overlay.get('align', 1)), letter_spacing=float(text_overlay.get('letter_spacing', 0.0)), line_spacing=float(text_overlay.get('line_spacing', 2.0)), auto_wrapping=True, max_line_width=float(text_overlay.get('max_line_width', 0.72)))
        background = None
        if text_overlay.get('background'):
            background_spec = text_overlay['background']
            background = draft.TextBackground(color=str(background_spec.get('color', 'REDACTED_1142')), style=int(background_spec.get('style', 1)), alpha=float(background_spec.get('alpha', 0.82)), round_radius=float(background_spec.get('round_radius', 0.24)), height=float(background_spec.get('height', 0.18)), width=float(background_spec.get('width', 0.5)))
        border = None
        if text_overlay.get('border'):
            border_spec = text_overlay['border']
            border = draft.TextBorder(color=tuple(border_spec.get('color', [0.0, 0.0, 0.0])), alpha=float(border_spec.get('alpha', 0.95)), width=float(border_spec.get('width', 10.0)))
        segment = project.add_text_simple(str(text_overlay['text']), start_time=start_us, duration=duration_us, track_name=track_name, anim_in=str(text_overlay.get('animation', 'REDACTED_1143')), anim_in_duration=f"{float(text_overlay.get('animation_duration_s', 0.2)):.3f}s", style=style, border=border, background=background, clip_settings=draft.ClipSettings(alpha=float(text_overlay.get('alpha', 1.0)), rotation=float(text_overlay.get('rotation', 0.0)), scale_x=float(text_overlay.get('scale', 1.0)), scale_y=float(text_overlay.get('scale', 1.0)), transform_x=float(text_overlay.get('x', 0.0)), transform_y=float(text_overlay.get('y', 0.0))))
        style_id = str(text_overlay.get('style_id', '')).strip()
        if style_id:
            installed_style = Path(os.environ.get('LOCALAPPDATA', '')) / 'REDACTED_1144' / 'REDACTED_1145' / 'Cache' / 'REDACTED_1146' / style_id
            if not installed_style.is_dir():
                bundled_style = Path(scripts_path).parent / 'assets' / 'REDACTED_1146' / style_id
                if bundled_style.is_dir():
                    installed_style = bundled_style
            if not installed_style.is_dir():
                raise FileNotFoundError(f'REDACTED_1147{style_id}')
            resource_dirs = sorted((child for child in installed_style.iterdir() if child.is_dir() and any((item.is_file() for item in child.rglob('*')))))
            effect_path = resource_dirs[0] if resource_dirs else installed_style
            segment.add_effect(style_id)
            project._cloud_text_patches[str(segment.material_id)] = {'id': style_id, 'path': effect_path.resolve().as_posix()}
        for keyframe in text_overlay.get('keyframes', []):
            property_name = str(keyframe['property'])
            try:
                property_type = getattr(draft.KeyframeProperty, property_name)
            except AttributeError as exc:
                raise ValueError(f'REDACTED_1148{property_name}') from exc
            segment.add_keyframe(property_type, round(float(keyframe['time_s']) * 1000000), float(keyframe['value']))
        text_overlay_summaries.append({'track_name': track_name, 'text': str(text_overlay['text']), 'start_s': float(text_overlay['start_s']), 'duration_s': float(text_overlay['duration_s']), 'keyframes': len(text_overlay.get('keyframes', []))})
    tracked = native.get('tracked_text')
    tracked_text_summary = None
    if isinstance(tracked, dict):
        clip_index = int(tracked['clip_index'])
        if clip_index < 0 or clip_index >= len(clips):
            raise ValueError('REDACTED_1149')
        row = clips[clip_index]
        duration_us = round((row['end_s'] - row['start_s']) * 1000000)
        tracking_path = Path(str(tracked['tracking_path'])).resolve()
        tracking = _load_tracking(tracking_path, row['path'], row['start_s'], row['end_s'])
        style_id = str(tracked.get('style_id', 'REDACTED_1150'))
        installed_style = Path(os.environ.get('LOCALAPPDATA', '')) / 'REDACTED_1144' / 'REDACTED_1145' / 'Cache' / 'REDACTED_1146' / style_id
        if installed_style.is_dir() and any((item.is_file() for item in installed_style.rglob('*'))):
            text_segment = project.add_text_simple(str(tracked.get('text', 'REDACTED_1151')), start_time=clip_starts_us[clip_index], duration=duration_us, track_name='REDACTED_1152', anim_in=str(tracked.get('animation', 'REDACTED_1134')), anim_in_duration='0.32s', clip_settings=draft.ClipSettings(transform_y=0.0))
            text_segment.add_effect(style_id)
            resource_dirs = sorted((child for child in installed_style.iterdir() if child.is_dir() and any((item.is_file() for item in child.rglob('*')))))
            effect_path = resource_dirs[0] if resource_dirs else installed_style
            project._cloud_text_patches[str(text_segment.material_id)] = {'id': style_id, 'path': effect_path.resolve().as_posix()}
        else:
            text_segment = project.add_styled_text(str(tracked.get('text', 'REDACTED_1151')), style_id, start_time=clip_starts_us[clip_index], duration=duration_us, track_name='REDACTED_1152', anim_in=str(tracked.get('animation', 'REDACTED_1134')), anim_in_duration='0.32s', transform_y=0.0)
        offset_x = float(tracked.get('offset_x', 0.0))
        offset_y = float(tracked.get('offset_y', 0.16))
        for point in tracking['points']:
            offset_us = min(duration_us, max(0, round(float(point['time_s']) * 1000000)))
            visible_x = float(np.clip(float(point['x']), 0.15, 0.85))
            visible_y = float(np.clip(float(point['y']), 0.18, 0.82))
            x_value = (visible_x - 0.5) * 2.0 + offset_x
            y_value = (0.5 - visible_y) * 2.0 + offset_y
            text_segment.add_keyframe(draft.KeyframeProperty.position_x, offset_us, x_value)
            text_segment.add_keyframe(draft.KeyframeProperty.position_y, offset_us, y_value)
        tracked_text_summary = {'clip_index': clip_index, 'tracking_path': str(tracking_path), 'points': len(tracking['points']), 'style_id': style_id, 'animation': str(tracked.get('animation', 'REDACTED_1134'))}
    music_spec = spec.get('music', {})
    source_video_path = str(music_spec.get('source_video_path', '')).strip()
    music_id = str(music_spec.get('jianying_music_id', '')).strip()
    if source_video_path:
        source_video = Path(source_video_path).resolve()
        if not source_video.is_file():
            raise FileNotFoundError(f'REDACTED_1153{source_video}')
        material = draft.AudioMaterial.__new__(draft.AudioMaterial)
        material.material_name = str(music_spec.get('title', source_video.name))
        material.material_id = uuid.uuid4().hex
        material.path = str(source_video)
        material.duration = round(float(music_spec.get('duration_s', cursor_us / 1000000)) * 1000000)
        music = draft.AudioSegment(material, draft.Timerange(0, cursor_us), source_timerange=draft.Timerange(0, cursor_us))
        project._ensure_track(draft.TrackType.audio, 'REDACTED_1154')
        project.script.add_segment(music, 'REDACTED_1154')
        music_track_name = 'REDACTED_1154'
        music_id = material.material_id
    else:
        if not music_id:
            raise ValueError('REDACTED_1155')
        music = project.add_cloud_music(music_id, start_time=0, duration=cursor_us, name=str(music_spec.get('title', 'REDACTED_1131')), duration_s=float(music_spec.get('duration_s', cursor_us / 1000000)), track_name='REDACTED_1156')
        music_track_name = 'REDACTED_1156'
    if music is None:
        raise RuntimeError('REDACTED_1157')
    music.volume = float(music_spec.get('volume', 0.56))
    sound_effect_summaries = []
    for index, sound_effect in enumerate(native.get('sound_effects', [])):
        sound_path = Path(str(sound_effect['path'])).resolve()
        if not sound_path.is_file():
            raise FileNotFoundError(f'REDACTED_1158{sound_path}')
        start_us = round(float(sound_effect['start_s']) * 1000000)
        source_start_us = round(float(sound_effect.get('source_start_s', 0.0)) * 1000000)
        duration_s = sound_effect.get('duration_s')
        duration_us = None if duration_s is None else round(float(duration_s) * 1000000)
        track_name = str(sound_effect.get('track_name', f'REDACTED_1159{index + 1:02d}'))
        if source_start_us:
            sound_material = draft.AudioMaterial(str(sound_path))
            available_us = max(0, int(sound_material.duration) - source_start_us)
            actual_duration_us = available_us if duration_us is None else min(duration_us, available_us)
            if actual_duration_us <= 0:
                raise ValueError(f'REDACTED_1160{sound_path}')
            sound_segment = draft.AudioSegment(sound_material, draft.Timerange(start_us, actual_duration_us), source_timerange=draft.Timerange(source_start_us, actual_duration_us))
            project._ensure_track(draft.TrackType.audio, track_name)
            project.script.add_segment(sound_segment, track_name)
        else:
            sound_segment = project.add_audio_safe(str(sound_path), start_time=start_us, duration=duration_us, track_name=track_name)
        if sound_segment is None:
            raise RuntimeError(f'REDACTED_1161{sound_path}')
        sound_segment.volume = float(sound_effect.get('volume', 1.0))
        sound_effect_summaries.append({'name': str(sound_effect.get('name', sound_path.stem)), 'path': str(sound_path), 'track_name': track_name, 'start_s': float(sound_effect['start_s']), 'source_start_s': float(sound_effect.get('source_start_s', 0.0)), 'duration_s': None if duration_s is None else float(duration_s), 'volume': float(sound_effect.get('volume', 1.0))})
    saved = project.save()
    draft_path = Path(str(saved['draft_path']))
    content_path = draft_path / 'draft_info.json'
    document = json.loads(content_path.read_text(encoding='utf-8'))
    draft_id = str(document.get('id') or '').strip()
    if not draft_id:
        raise RuntimeError('REDACTED_1162')
    effect_resources = native.get('effect_resources', {})
    resolved_effect_paths = {}
    for material in document.get('materials', {}).get('video_effects', []):
        if not isinstance(material, dict) or material.get('type') != 'video_effect':
            continue
        effect_name = str(material.get('name', ''))
        resource = effect_resources.get(effect_name)
        if not isinstance(resource, dict):
            raise RuntimeError(f'REDACTED_1163{effect_name}')
        configured_path = str(resource.get('path', '')).strip()
        resource_path = Path(configured_path)
        if not resource_path.exists():
            raise FileNotFoundError(f'REDACTED_1164{resource_path}')
        material['path'] = resource_path.as_posix()
        material['resource_id'] = str(resource.get('resource_id', material.get('resource_id', '')))
        material['effect_id'] = str(resource.get('effect_id', material.get('effect_id', '')))
        material['render_index'] = int(resource.get('render_index', 11000))
        if isinstance(resource.get('adjust_params'), list):
            material['adjust_params'] = resource['adjust_params']
        resolved_effect_paths[effect_name] = material['path']
    expected_effect_names = {str(row['name']) for row in native_effects}
    if set(resolved_effect_paths) != expected_effect_names:
        raise RuntimeError('REDACTED_1165')
    effect_material_ids = {str(row.get('id')) for row in document.get('materials', {}).get('video_effects', []) if isinstance(row, dict) and row.get('type') == 'video_effect'}
    for track in document.get('tracks', []):
        if not isinstance(track, dict) or track.get('type') != 'effect':
            continue
        for segment in track.get('segments', []):
            if str(segment.get('material_id')) not in effect_material_ids:
                continue
            segment['render_timerange'] = {}
            segment['source'] = 'REDACTED_1166'
            segment['responsive_layout'] = {}
            segment['track_render_index'] = 6
            segment['enable_lut'] = False
            segment['enable_adjust'] = False
            segment['enable_hsl'] = False
            segment['enable_adjust_mask'] = False
    content_path.write_text(json.dumps(document, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    timeline_root = draft_path / 'Timelines' / draft_id
    timeline_root.mkdir(parents=True, exist_ok=True)
    for mirror in (draft_path / 'draft_content.json', draft_path / 'REDACTED_1167', timeline_root / 'draft_info.json', timeline_root / 'draft_content.json', timeline_root / 'REDACTED_1167'):
        shutil.copy2(content_path, mirror)
    created = int(document.get('create_time') or int(time.time() * 1000))
    updated = int(document.get('update_time') or created)
    if created < 0:
        created *= 1000
    if updated < 0:
        updated *= 1000
    project_index = {'config': {'color_space': int(document.get('canvas_config', {}).get('color_space', 0)), 'hdr_vivid': False, 'mixed_track_mode_on': False, 'render_index_track_mode_on': True, 'use_float_render': False}, 'create_time': created, 'id': draft_id, 'main_timeline_id': draft_id, 'timelines': [{'create_time': created, 'id': draft_id, 'is_marked_delete': False, 'name': 'REDACTED_1168', 'update_time': updated}], 'update_time': updated, 'version': 0}
    project_index_path = draft_path / 'Timelines' / 'project.json'
    project_index_path.write_text(json.dumps(project_index, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    tracks = {row.get('name'): len(row.get('segments', [])) for row in document.get('tracks', [])}
    materials = document.get('materials', {})
    material_effects = materials.get('effects', [])
    native_video_effects = [row for row in materials.get('video_effects', []) if isinstance(row, dict) and row.get('type') == 'video_effect']
    native_filters = [row for row in material_effects if isinstance(row, dict) and row.get('type') == 'filter']
    required_tracks = {primary_track, music_track_name}
    if player_ui_summary:
        required_tracks.add('REDACTED_1133')
    required_tracks.update((row['track_name'] for row in overlay_summaries))
    required_tracks.update((row['track_name'] for row in text_overlay_summaries))
    required_tracks.update((row['track_name'] for row in sound_effect_summaries))
    if tracked_text_summary:
        required_tracks.add('REDACTED_1152')
    if not required_tracks.issubset(tracks):
        raise RuntimeError('REDACTED_1169')
    result = {'project': name, 'draft_path': str(draft_path), 'tracks': tracks, 'creator_cli': {'version': creator_payload.get('version'), 'command_count': len(creator_payload.get('commands', []))}, 'jianying_materials': {'filter': filter_name, 'filter_intensity': filter_intensity, 'effects': [str(row['name']) for row in native_effects], 'transitions': transitions, 'music_id': music_id, 'video_effect_materials': len(native_video_effects), 'resolved_effect_paths': resolved_effect_paths, 'filter_materials': len(native_filters), 'animation_materials': len(materials.get('material_animations', []))}, 'tracked_text': tracked_text_summary, 'player_ui': player_ui_summary, 'overlays': overlay_summaries, 'text_overlays': text_overlay_summaries, 'sound_effects': sound_effect_summaries, 'usage': 'standalone_creative_prototype_not_registered_production', 'external_composite': False, 'editable': True, 'native_mirror_tree': True, 'formal_export': False}
    output_receipt.parent.mkdir(parents=True, exist_ok=True)
    output_receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result

def build_draft(spec: dict, source: Path | None, composite: Path, output_receipt: Path) -> dict:
    current_dir = os.path.dirname(os.path.abspath(__file__))
    env_root = os.getenv('JY_SKILL_ROOT', '').strip()
    candidates = [env_root, os.path.abspath(os.path.join(current_dir, '..', 'skills', 'REDACTED_1111')), 'REDACTED_1112']
    scripts_path = next((os.path.join(p, 'scripts') for p in candidates if p and os.path.isfile(os.path.join(p, 'scripts', 'jy_wrapper.py'))), None)
    if not scripts_path:
        raise ImportError('REDACTED_1113')
    if scripts_path not in sys.path:
        sys.path.insert(0, scripts_path)
    from jy_wrapper import JyProject
    root = output_receipt.parent / 'REDACTED_1114'
    root.mkdir(parents=True, exist_ok=True)
    name = f"{spec['name']}REDACTED_1170{time.strftime('REDACTED_1116')}_{uuid.uuid4().hex[:6]}"
    width, height = (int(spec['canvas']['width']), int(spec['canvas']['height']))
    project = JyProject(name, width=width, height=height, drafts_root=str(root), overwrite=True)
    main = project.add_media_safe(str(composite.resolve()), start_time=0, track_name='REDACTED_1171')
    if main is None:
        raise RuntimeError('REDACTED_1172')
    main.volume = 0
    cursor = 0
    for index, row in enumerate(_timeline_clips(spec, source)):
        start, end, selected_source = (row['start_s'], row['end_s'], row['path'])
        duration = end - start
        reference = project.add_media_safe(str(selected_source), start_time=round(cursor * 1000000), duration=round(duration * 1000000), source_start=round(float(start) * 1000000), track_name='REDACTED_1173')
        if reference is None:
            raise RuntimeError(f'REDACTED_1123{index + 1}REDACTED_1174')
        reference.volume = 0
        reference.clip_settings.alpha = 0.0
        cursor += duration
    tutorial_assets = {}
    for key, asset_path in spec.get('effects', {}).get('assets', {}).items():
        path = Path(str(asset_path))
        if not path.is_file():
            raise FileNotFoundError(f'REDACTED_1175{path}')
        track_name = f'REDACTED_1176{key}'
        segment = project.add_media_safe(str(path.resolve()), start_time=0, duration=round((1.4 if path.suffix.lower() in {'REDACTED_1051', 'REDACTED_1177'} else 2.0) * 1000000), track_name=track_name)
        if segment is None:
            raise RuntimeError(f'REDACTED_1178{key}')
        segment.volume = 0
        segment.clip_settings.alpha = 0.0
        tutorial_assets[key] = str(path.resolve())
    music_path = Path(str(spec.get('music', {}).get('path', '')))
    if music_path.is_file():
        music_segment = project.add_audio_safe(str(music_path.resolve()), start_time=0, duration=round(cursor * 1000000), track_name='ATO_BGM')
        if music_segment is None:
            raise RuntimeError('REDACTED_1179')
        music_segment.volume = float(spec.get('music', {}).get('volume', 1.0))
    saved = project.save()
    draft_path = Path(str(saved['draft_path']))
    content_path = draft_path / 'draft_info.json'
    if not content_path.is_file():
        content_path = draft_path / 'draft_content.json'
    document = json.loads(content_path.read_text(encoding='utf-8'))
    tracks = {row.get('name'): len(row.get('segments', [])) for row in document.get('tracks', [])}
    required = {'REDACTED_1171', 'REDACTED_1173', 'ATO_BGM'}
    required.update((f'REDACTED_1176{key}' for key in tutorial_assets))
    if not required.issubset(tracks) or not all((tracks[name] >= 1 for name in required)):
        raise RuntimeError('REDACTED_1180')
    result = {'project': name, 'draft_path': str(draft_path), 'tracks': tracks, 'tutorial_assets': tutorial_assets, 'editable': True, 'formal_export': False}
    output_receipt.parent.mkdir(parents=True, exist_ok=True)
    output_receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result

def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    analyze = sub.add_parser('analyze')
    analyze.add_argument('REDACTED_1181', type=Path, required=True)
    analyze.add_argument('REDACTED_1182', type=Path, required=True)
    review = sub.add_parser('REDACTED_1183')
    review.add_argument('REDACTED_1181', type=Path, required=True)
    review.add_argument('REDACTED_497', type=float, required=True)
    review.add_argument('REDACTED_1184', type=float, required=True)
    review.add_argument('REDACTED_1185', type=Path, required=True)
    review.add_argument('REDACTED_1186', type=float, default=10.0)
    review.add_argument('REDACTED_1187', type=int, default=5)
    track = sub.add_parser('track')
    track.add_argument('REDACTED_1181', type=Path, required=True)
    track.add_argument('REDACTED_497', type=float, required=True)
    track.add_argument('REDACTED_1184', type=float, required=True)
    track.add_argument('REDACTED_1188', type=float, required=True)
    track.add_argument('REDACTED_1189', type=float, required=True)
    track.add_argument('REDACTED_820', type=Path, required=True)
    track.add_argument('REDACTED_1186', type=float, default=10.0)
    track.add_argument('REDACTED_1190', type=float, default=0.36)
    track.add_argument('REDACTED_1191', type=float, default=0.28)
    native = sub.add_parser('REDACTED_1192')
    native.add_argument('REDACTED_1193', type=Path, required=True)
    native.add_argument('REDACTED_1181', type=Path)
    native.add_argument('REDACTED_1194', type=Path, required=True)
    draft = sub.add_parser('REDACTED_1195')
    draft.add_argument('REDACTED_1193', type=Path, required=True)
    draft.add_argument('REDACTED_1181', type=Path)
    draft.add_argument('REDACTED_1196', type=Path, required=True)
    draft.add_argument('REDACTED_1194', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'analyze':
        result = analyze_source(args.source, args.report)
        print(json.dumps({'ok': True, 'code': 'ok', 'data': result}, ensure_ascii=False))
        return 0
    if args.command == 'REDACTED_1183':
        result = review_action_window(args.source, args.start, args.end, args.output_dir, sample_hz=args.sample_hz, columns=args.columns)
        print(json.dumps({'ok': True, 'code': 'ok', 'data': result}, ensure_ascii=False))
        return 0
    if args.command == 'track':
        result = calculate_tracking(args.source.resolve(), args.start, args.end, args.anchor_x, args.anchor_y, args.output, sample_hz=args.sample_hz, region_width=args.region_width, region_height=args.region_height)
        print(json.dumps({'ok': True, 'code': 'ok', 'data': result}, ensure_ascii=False))
        return 0
    spec = _load_spec(args.spec)
    if args.command == 'REDACTED_1192':
        result = build_native_draft(spec, args.source, args.receipt)
    else:
        raise RuntimeError('REDACTED_1197')
    print(json.dumps({'ok': True, 'code': 'ok', 'data': result}, ensure_ascii=False))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
