from __future__ import annotations
import argparse
import copy
import hashlib
import json
import re
import uuid
from pathlib import Path
from typing import Any
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
try:
    from scripts.visual_framing import FRAMING_VERSION, full_canvas_geometry, food_crop_assessment
    from scripts.visual_diversity import visible_roll_exposure, visible_interval_members
    from scripts.aheng_program_model import slice_source_timeline_mapping
except ImportError:
    from visual_framing import FRAMING_VERSION, full_canvas_geometry, food_crop_assessment
    from visual_diversity import visible_roll_exposure, visible_interval_members
    from aheng_program_model import slice_source_timeline_mapping

class CompositionPreflightError(RuntimeError):
    pass
CONTACT_SHEET_VERSION = 2
DECODED_TIMESTAMP_VERSION = 2
FACE_MODEL = Path(__file__).resolve().parents[1] / 'assets' / 'REDACTED_8965' / 'face_detection_yunet_2026may.onnx'
FACE_MODEL_SHA256 = 'REDACTED_8966'

def _source_path(value: Any, package_root: Path) -> Path:
    path = Path(str(value)).expanduser()
    if not path.is_absolute():
        path = package_root / path
    path = path.resolve()
    if not path.is_file():
        raise CompositionPreflightError(f'REDACTED_8967{path}')
    return path

def _visual_identity(visual: dict[str, Any], package_root: Path, node_index: int, visual_index: int) -> dict[str, Any]:
    path = _source_path(visual.get('path') or visual.get('source_path'), package_root)
    stat = path.stat()
    source_start_us = int(visual.get('display_source_start_us', visual.get('source_start_us', 0)))
    if visual.get('source_end_us') is not None:
        duration_us = int(visual['source_end_us']) - source_start_us
    elif visual.get('duration_us') is not None:
        duration_us = int(visual['duration_us'])
    else:
        duration_us = int(visual.get('timeline_end_us', 0)) - int(visual.get('timeline_start_us', 0))
    framing = dict(visual.get('framing', {}) or {})
    return {'node': node_index, 'visual': visual_index, 'path': str(path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'source_start_us': source_start_us, 'duration_us': duration_us, 'role': str(visual.get('role', '')), 'visible_id': visual.get('visible_id'), 'visual_span_id': visual.get('visual_span_id'), 'timeline_start_us': visual.get('timeline_start_us'), 'timeline_end_us': visual.get('timeline_end_us'), 'framing': framing, 'clip_settings': visual.get('clip_settings', {}), 'sample_fraction': visual.get('sample_fraction', 0.5), **({'freeze_frame': copy.deepcopy(visual['freeze_frame'])} if visual.get('freeze_frame') else {}), **({'dynamic_source_comparison_version': 1, 'framing_motion': copy.deepcopy(visual.get('framing_motion') or {key: visual.get(key) for key in ('source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us', 'speed_curve', 'framing_keyframes')})} if visual.get('framing_keyframes') else {})}

def _visible_plan_visuals(plan: dict[str, Any]) -> list[tuple[int, int, dict[str, Any]]]:
    visual_program = plan.get('visual_program')
    if isinstance(visual_program, dict):
        spans = visual_program.get('spans', [])
        by_id = {row['visual_span_id']: row for row in spans}
        indices = {row['visual_span_id']: i for i, row in enumerate(spans)}
        result = []
        for interval in visible_roll_exposure(plan)['visible_intervals']:
            for visual in visible_interval_members(interval, by_id):
                left = max(int(interval['timeline_start_us']), int(visual['timeline_start_us']))
                right = min(int(interval['timeline_end_us']), int(visual['timeline_end_us']))
                if right <= left:
                    continue
                mapping = slice_source_timeline_mapping(visual.get('source_timeline_mapping', visual), left, right)
                part = copy.deepcopy(visual)
                if visual.get('framing_keyframes'):
                    part['framing_motion'] = {key: copy.deepcopy(visual.get(key)) for key in ('source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us', 'speed_curve', 'framing_keyframes')}
                part.update({'timeline_start_us': left, 'timeline_end_us': right, 'source_start_us': mapping['source_start_us'], 'display_source_start_us': mapping['source_start_us'], 'source_end_us': mapping['source_end_us'], 'visible_id': f"{interval['visual_id']}REDACTED_3265{interval['interval_index']}"})
                result.append((-1, indices[visual['visual_span_id']], part))
        return sorted(result, key=lambda row: row[2]['timeline_start_us'])
    return [(node_index, visual_index, visual) for node_index, node in enumerate(plan.get('nodes', [])) for visual_index, visual in enumerate(node.get('visuals', [])) if isinstance(visual, dict) and visual.get('carrier_only') is not True]

def _framing_source_points(visual: dict[str, Any]) -> list[tuple[int, dict[str, Any]]]:
    motion = visual.get('framing_motion') or visual
    points = motion.get('framing_keyframes') or []
    if not points:
        return []
    start, end = (int(motion['source_start_us']), int(motion['source_end_us']))
    duration = int(motion['timeline_end_us']) - int(motion['timeline_start_us'])
    base = dict(visual.get('clip_settings') or {})
    values = {start: base}
    for point in points:
        offset = min(int(point['offset_us']), duration)
        if motion.get('speed_curve'):
            from scripts.aheng_action_retime import target_offset_to_source_us
            source_offset = target_offset_to_source_us(motion['speed_curve'], offset, end - start, duration)
        else:
            source_offset = round(offset * (end - start) / duration)
        values[start + source_offset] = {**base, **point['clip_settings']}
    return sorted(values.items())

def _framing_at_source(visual: dict[str, Any], source_us: int) -> dict[str, Any]:
    points = _framing_source_points(visual)
    if not points:
        return dict(visual.get('clip_settings') or {})
    if source_us <= points[0][0]:
        return dict(points[0][1])
    for (left, a), (right, b) in zip(points, points[1:]):
        if source_us <= right:
            result = dict(a)
            fraction = (source_us - left) / (right - left)
            for key in ('scale_x', 'scale_y', 'transform_x', 'transform_y'):
                default = 1.0 if key.startswith('scale_') else 0.0
                result[key] = float(a.get(key, default)) + fraction * (float(b.get(key, default)) - float(a.get(key, default)))
            return result
    return dict(points[-1][1])

def _needs_source_preview(identity: dict[str, Any]) -> bool:
    return bool(identity.get('framing_motion')) or identity.get('sample_fraction', 0.5) == 0.5

def _composition_sample_fractions(visual: dict[str, Any]) -> list[float]:
    fractions = {0.1, 0.5, 0.9}
    points = _framing_source_points(visual)
    if not points and (not visual.get('action_highlight')):
        return sorted(fractions)
    start, end = (int(visual['source_start_us']), int(visual['source_end_us']))
    for source_us, _ in points:
        if start < source_us < end:
            fractions.add((source_us - start) / (end - start))
    for source_us in _action_sample_times(visual):
        if start <= source_us < end:
            fractions.add((source_us - start) / (end - start))
    by_source_time = {start + round((end - start) * fraction): fraction for fraction in sorted(fractions)}
    return list(by_source_time.values())

def _action_sample_times(visual: dict[str, Any]) -> dict[int, list[str]]:
    action = visual.get('action_highlight') or {}
    result = {}
    for basis, field in (('action_takeoff', 'takeoff_us'), ('action_apex', 'apex_start_us'), ('action_apex_end', 'apex_end_us'), ('action_contact', 'contact_or_landing_us')):
        timestamp = action.get(field)
        if type(timestamp) is int:
            result.setdefault(timestamp, []).append(basis)
    return result

def _read_frame(path: Path, timestamp_us: int, captures: dict[Path, Any] | None=None, decoded_time: dict[str, Any] | None=None) -> np.ndarray:
    if path.suffix.casefold() in {'REDACTED_2633', 'REDACTED_3523', 'REDACTED_1010', 'REDACTED_3524'}:
        try:
            encoded = np.fromfile(path, dtype=np.uint8)
        except OSError as exc:
            raise CompositionPreflightError(f'REDACTED_8968{path}') from exc
        frame = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
        if frame is None or frame.size == 0:
            raise CompositionPreflightError(f'REDACTED_8968{path}')
        return frame
    owned = captures is None
    registry = captures if captures is not None else {}
    capture = registry.get(path)
    if capture is None:
        capture = cv2.VideoCapture(str(path))
        registry[path] = capture
    try:
        if not capture.isOpened():
            raise CompositionPreflightError(f'REDACTED_8968{path}')
        capture.set(cv2.CAP_PROP_POS_MSEC, max(0, timestamp_us) / 1000.0)
        ok, frame = capture.read()
        if not ok or frame is None or frame.size == 0:
            fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
            frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            if 0.0 < fps <= 240.0 and frame_count > 0:
                frame_us = max(1, round(1000000 / fps))
                estimated_end_us = round(frame_count * 1000000 / fps)
                if estimated_end_us - frame_us <= timestamp_us <= estimated_end_us + frame_us:
                    retry_us = max(0, timestamp_us - frame_us)
                    capture.set(cv2.CAP_PROP_POS_MSEC, retry_us / 1000.0)
                    ok, frame = capture.read()
        if not ok or frame is None or frame.size == 0:
            raise CompositionPreflightError(f'REDACTED_8969{timestamp_us}REDACTED_8970{path}')
        if decoded_time is not None:
            position = float(capture.get(cv2.CAP_PROP_POS_MSEC))
            next_index = float(capture.get(cv2.CAP_PROP_POS_FRAMES))
            if np.isfinite(position) and (position > 0 or (position == 0 and next_index == 1)):
                decoded_time['decoded_source_timestamp_us'] = round(position * 1000)
        return frame
    finally:
        if owned:
            capture.release()

def _retain_only_capture(captures: dict[Path, Any], path: Path) -> None:
    for prior_path, capture in list(captures.items()):
        if prior_path == path:
            continue
        capture.release()
        del captures[prior_path]

def render_visual_canvas(frame: np.ndarray, width: int, height: int, settings: dict[str, Any]) -> np.ndarray:
    if float(settings.get('rotation', 0)) != 0 or settings.get('flip_horizontal') or settings.get('flip_vertical'):
        raise CompositionPreflightError('REDACTED_8971')
    sh, sw = frame.shape[:2]
    geometry = full_canvas_geometry(sw, sh, width, height, settings)
    matrix = np.array([[geometry['pixel_x'], 0, geometry['left']], [0, geometry['pixel_y'], geometry['top']]], dtype=np.float64)
    return cv2.warpAffine(frame, matrix, (width, height), flags=cv2.INTER_LINEAR)

def _face_policy(visual: dict[str, Any]) -> str:
    framing = visual.get('framing', {})
    explicit = str(framing.get('face_policy', '')).strip()
    if explicit:
        if explicit not in {'allow', 'forbid', 'speaker_only'}:
            raise CompositionPreflightError('REDACTED_8972')
        return explicit
    authored_reason = ' '.join([str(framing.get('decision_reason', '')), str(framing.get('subject', ''))])
    if re.search('REDACTED_8973', authored_reason):
        return 'forbid'
    return 'allow'

def _face_conflict(row: dict[str, Any]) -> bool:
    if not row.get('large_faces'):
        return False
    review = row.get('face_detection_review', {})
    preview = Path(str(row.get('preview') or ''))
    if review.get('verdict') == 'no_visible_face' and review.get('detected_boxes') == row['large_faces'] and review.get('observations') and preview.is_file() and (hashlib.sha256(preview.read_bytes()).hexdigest() == review.get('preview_sha256')):
        return False
    return True

def review_report_faces(report_path: Path, visible_ids: list[str], observations: str) -> dict[str, Any]:
    if not visible_ids or not observations.strip():
        raise CompositionPreflightError('REDACTED_8974')
    report = json.loads(report_path.read_text(encoding='utf-8-sig'))
    rows = [row for row in report.get('visuals', []) if row.get('visible_id') in visible_ids and row.get('large_faces')]
    if {row.get('visible_id') for row in rows} != set(visible_ids):
        raise CompositionPreflightError('REDACTED_8975')
    for row in rows:
        preview = Path(str(row.get('preview') or ''))
        if not preview.is_file() or row.get('decoded_source_timestamp_us') is None:
            raise CompositionPreflightError('REDACTED_8976')
        row['face_detection_review'] = {'verdict': 'no_visible_face', 'preview_sha256': hashlib.sha256(preview.read_bytes()).hexdigest(), 'detected_boxes': copy.deepcopy(row['large_faces']), 'observations': observations.strip()}
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'reviewed_visible_ids': visible_ids, 'REDACTED_8977': True}

def _large_faces(canvas: np.ndarray, detector: Any, *, minimum_area_fraction: float=0.02) -> list[list[int]]:
    height, width = canvas.shape[:2]
    detection_scale = min(1.0, 768 / max(width, height))
    sample = cv2.resize(canvas, (round(width * detection_scale), round(height * detection_scale)), interpolation=cv2.INTER_AREA) if detection_scale < 1.0 else canvas
    sample_height, sample_width = sample.shape[:2]
    detector.setInputSize((sample_width, sample_height))
    _, faces = detector.detect(sample)
    if faces is None:
        return []
    return [[round(value / detection_scale) for value in face[:4]] for face in faces if face[2] * face[3] >= sample_width * sample_height * minimum_area_fraction]

def _face_detector_payload() -> tuple[bytes, str]:
    if not hasattr(cv2, 'REDACTED_8978') or not FACE_MODEL.is_file():
        raise CompositionPreflightError('REDACTED_8979')
    model = FACE_MODEL.read_bytes()
    if hashlib.sha256(model).hexdigest() != FACE_MODEL_SHA256:
        raise CompositionPreflightError('REDACTED_8980')
    return (model, f'REDACTED_8981{FACE_MODEL_SHA256}:{cv2.__version__}REDACTED_8982')

def _font(size: int) -> ImageFont.ImageFont:
    for path in (Path('REDACTED_1032'), Path('REDACTED_1034')):
        if path.is_file():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()

def _contact_sheet(rows: list[dict[str, Any]], output: Path, *, label_prefix: str='') -> None:
    thumb_width, thumb_height = (216, 384)
    if rows:
        with Image.open(rows[0]['preview']) as first:
            scale = 384 / max(first.size)
            thumb_width, thumb_height = (max(1, round(first.width * scale)), max(1, round(first.height * scale)))
    label_height, columns = (56, 5)
    row_count = max(1, (len(rows) + columns - 1) // columns)
    sheet = Image.new('RGB', (thumb_width * columns, (thumb_height + label_height) * row_count), 'REDACTED_1142')
    draw = ImageDraw.Draw(sheet)
    font = _font(18)
    for index, row in enumerate(rows):
        with Image.open(row['preview']) as preview:
            image = ImageOps.contain(preview.convert('RGB'), (thumb_width, thumb_height), Image.Resampling.LANCZOS)
        x = index % columns * thumb_width
        y = index // columns * (thumb_height + label_height)
        sheet.paste(image, (x + (thumb_width - image.width) // 2, y + (thumb_height - image.height) // 2))
        label = f"{label_prefix}P{row['preview_index']}REDACTED_8983{row['visual']} {row['timestamp_us'] / 1000000.0:.2f}s"
        draw.text((x + 6, y + thumb_height + 5), label, fill='white', font=font)
        draw.text((x + 6, y + thumb_height + 29), Path(row['source']).name[:22], fill='REDACTED_8984', font=font)
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, quality=92)

def preflight_plan_composition(plan: dict[str, Any], package_root: str | Path, *, generate_contact_sheet: bool=False, enforce_face_policy: bool=True) -> dict[str, Any]:
    package_root = Path(package_root).resolve()
    slot = str(plan.get('package', {}).get('slot', '')).strip().upper()
    if not slot:
        raise CompositionPreflightError('REDACTED_8985')
    width = int(plan.get('project', {}).get('width', 1080))
    height = int(plan.get('project', {}).get('height', 1920))
    output_root = package_root / 'REDACTED_1301' / 'REDACTED_3483' / slot
    output_root.mkdir(parents=True, exist_ok=True)
    report_path = output_root / 'report.json'
    visible_parts = _visible_plan_visuals(plan)
    visible_visuals = [(node, index, {**visual, 'sample_fraction': fraction}) for node, index, visual in visible_parts for fraction in _composition_sample_fractions(visual)]
    identities = [_visual_identity(visual, package_root, node_index, visual_index) for node_index, visual_index, visual in visible_visuals]
    cached: dict[str, Any] = {}
    face_detection_needed = any((_face_policy(visual) == 'forbid' for _, _, visual in visible_visuals))
    face_model, face_detector_identity = _face_detector_payload() if face_detection_needed else (b'REDACTED', None)
    if report_path.is_file():
        try:
            cached = json.loads(report_path.read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError, json.JSONDecodeError):
            cached = {}
        cached_previews = [Path(str(row.get(field, ''))) for row in cached.get('visuals', []) for field in ('preview', 'source_preview') if str(row.get(field, '')).strip()]
        if cached.get('identities') == identities and cached.get('decoded_timestamp_version') == DECODED_TIMESTAMP_VERSION and (cached.get('framing_version') == FRAMING_VERSION) and (cached.get('canvas') == {'width': width, 'height': height}) and (cached.get('face_detector_identity') == face_detector_identity) and (cached.get('passed') is True or not enforce_face_policy) and (not generate_contact_sheet or (cached.get('contact_sheet_version') == CONTACT_SHEET_VERSION and cached_previews and all((path.is_file() for path in cached_previews)) and all((Path(path).is_file() for path in cached.get('contact_sheets', []))) and all((Path(path).is_file() for path in cached.get('source_contact_sheets', []))) and bool(cached.get('contact_sheets')) and all((not _needs_source_preview(identity) or row.get('source_preview') for identity, row in zip(identities, cached.get('visuals', [])))))):
            return {'passed': cached.get('passed') is True, 'content_reviewed': False, 'reused': True, 'visual_count': len(visible_parts), 'sample_count': len(identities), 'report': str(report_path), 'contact_sheet': cached['contact_sheets'][0] if generate_contact_sheet else None, 'contact_sheets': cached.get('contact_sheets', []) if generate_contact_sheet else [], 'source_contact_sheets': cached.get('source_contact_sheets', []) if generate_contact_sheet else []}

    def picture_key(identity: dict[str, Any]) -> str:
        return json.dumps({key: value for key, value in identity.items() if key not in {'node', 'visual', 'visible_id', 'visual_span_id', 'timeline_start_us', 'timeline_end_us'}}, sort_keys=True, ensure_ascii=False)
    reusable = {}
    if cached.get('decoded_timestamp_version') == DECODED_TIMESTAMP_VERSION and cached.get('framing_version') == FRAMING_VERSION and (cached.get('canvas') == {'width': width, 'height': height}) and (cached.get('face_detector_identity') == face_detector_identity):
        reusable = {picture_key(identity): row for identity, row in zip(cached.get('identities', []), cached.get('visuals', [])) if not generate_contact_sheet or (row.get('preview') and Path(row['preview']).is_file() and (not _needs_source_preview(identity) or (row.get('source_preview') and Path(row['source_preview']).is_file())))}
    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    face_detector = cv2.FaceDetectorYN.create('onnx', np.frombuffer(face_model, dtype=np.uint8), np.empty(0, dtype=np.uint8), (432, 768), 0.78, 0.3, 200) if face_detection_needed else None
    captures: dict[Path, Any] = {}
    previous_frame_key: tuple[Path, int] | None = None
    previous_frame: np.ndarray | None = None
    previous_decoded_time: dict[str, Any] = {}
    identity_cursor = 0
    try:
        for part_index, (node_index, visual_index, visual) in enumerate(visible_visuals):
            identity = identities[identity_cursor]
            identity_cursor += 1
            prior = reusable.get(picture_key(identity))
            if prior is not None:
                row = {**prior, 'node': node_index, 'visual': visual_index, 'preview_index': part_index, 'visible_id': identity.get('visible_id'), 'visual_span_id': identity.get('visual_span_id')}
                rows.append(row)
                if row['face_policy'] == 'forbid' and _face_conflict(row):
                    errors.append(f"{row['visible_id']}REDACTED_8986")
                if row.get('food_composition_error'):
                    errors.append(row['food_composition_error'])
                continue
            source = Path(identity['path'])
            midpoint_us = int(identity['freeze_frame']['source_time_us']) if identity.get('freeze_frame') else identity['source_start_us'] + max(0, round(identity['duration_us'] * identity['sample_fraction']))
            frame_key = (source, midpoint_us)
            if frame_key == previous_frame_key and previous_frame is not None:
                frame = previous_frame
            else:
                _retain_only_capture(captures, source)
                previous_decoded_time = {}
                frame = _read_frame(source, midpoint_us, captures, previous_decoded_time)
                previous_frame_key = frame_key
                previous_frame = frame
            settings = _framing_at_source(identity, previous_decoded_time.get('decoded_source_timestamp_us', midpoint_us))
            canvas = render_visual_canvas(frame, width, height, settings)
            food = (visual.get('framing') or {}).get('food_framing')
            food_assessment, food_error = (None, None)
            if food is not None:
                food_assessment = food_crop_assessment(food, {'width': frame.shape[1], 'height': frame.shape[0]}, {'scale': settings.get('scale_x', 1), 'transform_x': settings.get('transform_x', 0), 'transform_y': settings.get('transform_y', 0)})
                if not food_assessment['centered'] or food_assessment['clarity'] == 'unusable':
                    food_error = f"{identity.get('visible_id')}REDACTED_8987"
                    errors.append(food_error)
            policy = _face_policy(visual)
            subject = (visual.get('framing') or {}).get('subject')
            faces = _large_faces(canvas, face_detector, minimum_area_fraction=0.0 if subject == 'food_or_preparation_action' else 0.02) if policy == 'forbid' else []
            preview_path: Path | None = None
            source_preview_path: Path | None = None
            if generate_contact_sheet:
                preview_path = output_root / f'REDACTED_8988{uuid.uuid4().hex}REDACTED_2633'
                encoded, payload = cv2.imencode('REDACTED_2633', canvas, [cv2.IMWRITE_JPEG_QUALITY, 92])
                if encoded:
                    preview_path.write_bytes(payload.tobytes())
                if not preview_path.is_file() or preview_path.stat().st_size <= 0:
                    raise CompositionPreflightError(f'REDACTED_8989{preview_path}')
                if _needs_source_preview(identity):
                    source_preview_path = output_root / f'REDACTED_2643{uuid.uuid4().hex}REDACTED_2633'
                    factor = min(1.0, 1920 / max(frame.shape[:2]))
                    source_frame = cv2.resize(frame, (round(frame.shape[1] * factor), round(frame.shape[0] * factor))) if factor < 1 else frame
                    encoded, payload = cv2.imencode('REDACTED_2633', source_frame, [cv2.IMWRITE_JPEG_QUALITY, 92])
                    if not encoded:
                        raise CompositionPreflightError(f'REDACTED_8990{source_preview_path}')
                    source_preview_path.write_bytes(payload.tobytes())
            location = f'REDACTED_4507{visual_index}]' if node_index < 0 else f'REDACTED_8991{node_index}REDACTED_2952{visual_index}]'
            if policy == 'forbid' and faces:
                errors.append(f'{location}REDACTED_8992{len(faces)}REDACTED_8993')
            rows.append({'node': node_index, 'preview_index': part_index, 'visual': visual_index, 'source': str(source), 'timestamp_us': midpoint_us, 'decoded_source_timestamp_us': previous_decoded_time.get('decoded_source_timestamp_us'), **({'applied_clip_settings': settings} if identity.get('framing_motion') else {}), 'visible_id': identity.get('visible_id'), 'visual_span_id': identity.get('visual_span_id'), 'face_policy': policy, 'large_faces': faces, 'food_assessment': food_assessment, 'food_composition_error': food_error, 'preview': str(preview_path) if preview_path is not None else None, **({'source_preview': str(source_preview_path)} if source_preview_path else {})})
            reusable[picture_key(identity)] = rows[-1]
    finally:
        for capture in captures.values():
            capture.release()
    contact_paths = []
    source_contact_paths = []
    if generate_contact_sheet:
        for offset in range(0, len(rows), 15):
            page = output_root / f'REDACTED_8994{uuid.uuid4().hex}REDACTED_2633'
            _contact_sheet(rows[offset:offset + 15], page)
            contact_paths.append(str(page))
        source_rows = [{**row, 'preview': row['source_preview']} for row in rows if row.get('source_preview')]
        for offset in range(0, len(source_rows), 15):
            page = output_root / f'REDACTED_8995{uuid.uuid4().hex}REDACTED_2633'
            _contact_sheet(source_rows[offset:offset + 15], page, label_prefix='REDACTED_8996')
            source_contact_paths.append(str(page))
    report = {'schema_version': 1, 'contact_sheet_version': CONTACT_SHEET_VERSION, 'decoded_timestamp_version': DECODED_TIMESTAMP_VERSION, 'framing_version': FRAMING_VERSION, 'content_reviewed': False, 'slot': slot, 'canvas': {'width': width, 'height': height}, 'face_detector_available': face_detection_needed, 'face_detector_identity': face_detector_identity, 'identities': identities, 'visuals': rows, 'contact_sheets': contact_paths, 'source_contact_sheets': source_contact_paths, 'hard_errors': errors, 'passed': not errors}
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    if errors and enforce_face_policy:
        raise CompositionPreflightError('REDACTED_8997' + 'REDACTED_749'.join(errors))
    return {'passed': not errors, 'content_reviewed': False, 'reused': False, 'visual_count': len(visible_parts), 'sample_count': len(rows), 'report': str(report_path), 'contact_sheet': contact_paths[0] if contact_paths else None, 'contact_sheets': contact_paths, 'source_contact_sheets': source_contact_paths}

def _packaging_motion_samples(plan, package_root, report):
    from scripts.aheng_action_retime import target_offset_to_source_us
    from scripts.aheng_media_inputs import batch_cached_media_frames
    spans = {row['visual_span_id']: row for row in plan.get('visual_program', {}).get('spans', [])}
    segments = plan.get('audio_program', {}).get('segments', [])
    visible = _visible_plan_visuals(plan)
    known = {(identity['visual_span_id'], identity['path'], row.get('decoded_source_timestamp_us')): row for row, identity in zip(report['visuals'], report['identities'])}
    requests, bounds, windows = (set(), {}, [])
    for item in plan.get('packaging', {}).get('stickers', []):
        cue = item.get('selection', {}).get('model_cue', {})
        span_id = cue.get('visual_span_id')
        if span_id not in spans:
            continue
        node = int(item['node'])
        if not 0 <= node < len(segments):
            raise CompositionPreflightError(f'REDACTED_8998{node}')
        span = spans[span_id]
        effect_start = int(segments[node]['timeline_start_us']) + int(item.get('offset_us', 0))
        effect_end = effect_start + int(item['duration_us'])
        path = _source_path(span.get('source_path') or span.get('path'), package_root)
        source_id = path.relative_to(package_root.resolve()).as_posix()
        source_start, source_end = (int(span['source_start_us']), int(span['source_end_us']))
        target_start, target_end = (int(span['timeline_start_us']), int(span['timeline_end_us']))

        def source_time(at):
            if span.get('freeze_frame'):
                return int(span['freeze_frame']['source_time_us'])
            if span.get('speed_curve'):
                return source_start + target_offset_to_source_us(span['speed_curve'], at - target_start, source_end - source_start, target_end - target_start)
            return source_start + round((at - target_start) * (source_end - source_start) / (target_end - target_start))
        for _, visual_index, part in visible:
            if part.get('visual_span_id') != span_id:
                continue
            left = max(effect_start, int(part['timeline_start_us']))
            right = min(effect_end, int(part['timeline_end_us']))
            if right <= left:
                continue
            keys = []
            allowed = (source_time(int(part['timeline_start_us'])), source_time(int(part['timeline_end_us'])))
            if span.get('freeze_frame'):
                allowed = (allowed[0], allowed[0] + 1)
            for index in range(9):
                at = min(int(part['timeline_end_us']) - 1, left + round((right - left) * index / 8))
                source_at = min(allowed[1] - 1, max(allowed[0], source_time(at)))
                key = (source_id, source_at)
                keys.append(key)
                if (span_id, str(path), source_at) not in known:
                    requests.add(key)
                    old_bounds = bounds.get(key, allowed)
                    bounds[key] = (max(old_bounds[0], allowed[0]), min(old_bounds[1], allowed[1]))
            windows.append({'visual_span_id': span_id, 'node': node, 'material_id': item.get('material_id'), 'timeline_start_us': left, 'timeline_end_us': right, 'keys': keys, 'visual_index': visual_index})
    if not windows:
        return ([], [])
    decoded = batch_cached_media_frames(package_root, requests, allowed_ranges=bounds)['frames']
    rows = {}
    next_index = max((row['preview_index'] for row in report['visuals']), default=-1) + 1
    output = package_root / 'REDACTED_1301' / 'REDACTED_3483' / str(plan['package']['slot'])
    width, height = (report['canvas']['width'], report['canvas']['height'])
    for window in windows:
        span = spans[window['visual_span_id']]
        identity = _visual_identity(span, package_root, -1, window['visual_index'])
        if span.get('speed_curve'):
            identity['speed_curve'] = copy.deepcopy(span['speed_curve'])
        indices = []
        for key in window.pop('keys'):
            prior = known.get((window['visual_span_id'], identity['path'], key[1]))
            actual = key[1] if prior else int(decoded[key]['actual_at_us'])
            row_key = (window['visual_span_id'], actual)
            if row_key not in rows:
                settings = _framing_at_source(span, actual)
                prior = known.get((window['visual_span_id'], identity['path'], actual))
                if prior:
                    preview, preview_index = (prior['preview'], prior['preview_index'])
                else:
                    cache_key = hashlib.sha256(json.dumps({'path': identity['path'], 'bytes': identity['bytes'], 'modified_ns': identity['modified_ns'], 'source_us': actual, 'settings': settings, 'canvas': report['canvas'], 'framing_version': FRAMING_VERSION}, sort_keys=True).encode()).hexdigest()[:24]
                    preview = str(output / f'REDACTED_8999{cache_key}REDACTED_2633')
                    if not Path(preview).is_file():
                        frame = _read_frame(Path(decoded[key]['path']), 0)
                        canvas = render_visual_canvas(frame, width, height, settings)
                        ok, payload = cv2.imencode('REDACTED_2633', canvas, [cv2.IMWRITE_JPEG_QUALITY, 92])
                        if not ok:
                            raise CompositionPreflightError(f'REDACTED_9000{key}')
                        Path(preview).write_bytes(payload.tobytes())
                    preview_index = next_index
                    next_index += 1
                rows[row_key] = {'preview_index': preview_index, 'preview': preview, 'visible_id': identity.get('visible_id'), 'source_timestamp_us': key[1], 'decoded_source_timestamp_us': actual, 'applied_clip_settings': settings, 'source_identity': identity}
            index = rows[row_key]['preview_index']
            if index not in indices:
                indices.append(index)
        window['preview_indices'] = indices
        window.pop('visual_index')
    return (list(rows.values()), windows)

def composition_review_input(plans: dict[str, dict[str, Any]], package_root: Path) -> tuple[dict[str, Any], list[str]]:
    pictures, images = ({}, [])
    for slot, plan in plans.items():
        result = preflight_plan_composition(plan, package_root, generate_contact_sheet=True, enforce_face_policy=False)
        report = json.loads(Path(result['report']).read_text(encoding='utf-8'))
        pages = result['contact_sheets']
        source_pages = result.get('source_contact_sheets', [])
        pairs = list(zip(report['visuals'], report['identities']))
        if not pages:
            raise CompositionPreflightError(f'{slot}REDACTED_9001')
        pictures[slot] = {'contact_sheet_version': report['contact_sheet_version'], 'image_numbers': list(range(len(images) + 1, len(images) + len(pages) + 1)), 'canvas': report['canvas'], 'framing_version': FRAMING_VERSION, 'samples': [{'preview_index': row['preview_index'], 'image_number': len(images) + index // 15 + 1, 'visible_id': row['visible_id'], 'source_timestamp_us': row['timestamp_us'], 'decoded_source_timestamp_us': row.get('decoded_source_timestamp_us'), **({'applied_clip_settings': row['applied_clip_settings']} if 'applied_clip_settings' in row else {}), 'source_identity': identity} for index, (row, identity) in enumerate(pairs)], 'limitation': 'REDACTED_9002'}
        if source_pages:
            pictures[slot]['uncropped_source_comparison'] = {'image_numbers': list(range(len(images) + len(pages) + 1, len(images) + len(pages) + len(source_pages) + 1)), 'samples': [{'preview_index': row['preview_index'], 'visual_span_id': row['visual_span_id'], 'decoded_source_timestamp_us': row.get('decoded_source_timestamp_us'), 'image_number': len(images) + len(pages) + index // 15 + 1} for index, row in enumerate((row for row in report['visuals'] if row.get('source_preview')))], 'meaning': 'REDACTED_9003'}
        images.extend(pages)
        images.extend(source_pages)
        action_times = {visual.get('visual_span_id'): _action_sample_times(visual) for _, _, visual in _visible_plan_visuals(plan)}
        action_pictures = []
        for row in report['visuals']:
            bases = action_times.get(row.get('visual_span_id'), {}).get(row['timestamp_us'])
            if not bases or not row.get('preview'):
                continue
            images.append(row['preview'])
            action_pictures.append({'image_number': len(images), 'preview_index': row['preview_index'], 'visual_span_id': row['visual_span_id'], 'timing_bases': bases, 'source_timestamp_us': row['timestamp_us'], 'decoded_source_timestamp_us': row.get('decoded_source_timestamp_us')})
        if action_pictures:
            pictures[slot]['action_trigger_pictures'] = action_pictures
        motion_samples, motion_windows = _packaging_motion_samples(plan, package_root, report)
        by_index = {row['preview_index']: row for row in pictures[slot]['samples']}
        for sample in motion_samples:
            preview = sample.pop('preview')
            if preview not in images:
                images.append(preview)
            sample['image_number'] = images.index(preview) + 1
            if sample['preview_index'] in by_index:
                by_index[sample['preview_index']].update(sample)
            else:
                pictures[slot]['samples'].append(sample)
        if motion_windows:
            pictures[slot]['local_effect_motion_pictures'] = {'windows': motion_windows, 'meaning': 'REDACTED_9004'}
        spans = {row['visual_span_id']: row for row in plan.get('visual_program', {}).get('spans', [])}
        for sample in pictures[slot]['samples']:
            identity = sample['source_identity']
            span = spans.get(identity.get('visual_span_id'))
            if span is not None:
                mapping = span.get('source_timeline_mapping', span)
                identity['source_timeline_mapping'] = {key: copy.deepcopy(mapping[key]) for key in ('source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us', 'speed_curve') if key in mapping}
                if span.get('speed_curve') is not None:
                    identity['speed_curve'] = copy.deepcopy(span['speed_curve'])
    return (pictures, images)

def main(argv: list[str] | None=None) -> int:
    parser = argparse.ArgumentParser(description='REDACTED_9005')
    parser.add_argument('REDACTED_3413', type=Path)
    parser.add_argument('REDACTED_1549', type=Path, required=True)
    parser.add_argument('REDACTED_9006', type=Path)
    parser.add_argument('REDACTED_9007', action='append', default=[])
    parser.add_argument('REDACTED_1886', default='')
    args = parser.parse_args(argv)
    if args.review_report:
        allowed = (args.package_root / 'REDACTED_1301' / 'REDACTED_3483').resolve()
        if not args.review_report.resolve().is_relative_to(allowed):
            parser.error('REDACTED_9008')
        result = review_report_faces(args.review_report, args.review_visible_id, args.review_note)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if args.plan is None:
        parser.error('REDACTED_9009')
    plan = json.loads(args.plan.read_text(encoding='utf-8-sig'))
    result = preflight_plan_composition(plan, args.package_root, generate_contact_sheet=True)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (CompositionPreflightError, OSError, ValueError, json.JSONDecodeError) as exc:
        raise SystemExit(str(exc)) from exc
