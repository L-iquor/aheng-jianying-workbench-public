from __future__ import annotations
import math
from pathlib import Path
from typing import Any
FRAMING_VERSION = 3

def display_source_dimensions(source_path, dimensions):
    result = dict(dimensions or {})
    path = Path(source_path) if source_path else None
    if not path or not path.is_file() or (not result.get('width')) or (not result.get('height')):
        return result
    try:
        from scripts.jianying.plan_builder import _video_rotation_degrees
    except ImportError:
        from jianying.plan_builder import _video_rotation_degrees
    rotation = _video_rotation_degrees(path)
    if result.get('coordinate_space') == 'display':
        if 'source_rotation_degrees' not in result:
            return result
        previous_rotation = int(result['source_rotation_degrees'])
    else:
        previous_rotation = 0
    if (rotation - previous_rotation) % 180:
        result['width'], result['height'] = (result['height'], result['width'])
    result.update(coordinate_space='display', source_rotation_degrees=rotation)
    return result
FOOD_FRAMING_GUIDANCE = 'REDACTED_10611'

def food_framing_schema() -> dict[str, Any]:
    return {'anyOf': [{'type': 'null'}, {'type': 'object', 'REDACTED_11': False, 'required': ['region', 'clarity', 'surroundings'], 'description': FOOD_FRAMING_GUIDANCE + 'REDACTED_10612', 'properties': {'region': {'type': 'object', 'REDACTED_11': False, 'required': ['x', 'y', 'width', 'height'], 'properties': {key: {'type': 'number', 'maximum': 1, **({'REDACTED_2476': 0} if key in ('width', 'height') else {'minimum': 0})} for key in ('x', 'y', 'width', 'height')}}, 'clarity': {'type': 'string', 'enum': ['clear', 'soft', 'unusable']}, 'surroundings': {'type': 'string', 'enum': ['rich', 'adequate', 'sparse']}}}]}

def food_region(region: dict[str, Any], dimensions: dict[str, Any]) -> dict[str, float]:
    keys = ('x', 'y', 'width', 'height')
    values = [region[key] for key in keys]
    if any((isinstance(v, bool) or not isinstance(v, (int, float)) for v in values)):
        raise ValueError('REDACTED_10613')
    x, y, bw, bh = map(float, values)
    sw, sh = (int(dimensions.get(key, 0) or 0) for key in ('width', 'height'))
    tx, ty = (4 / sw if sw > 0 else 0, 4 / sh if sh > 0 else 0)
    if not all((math.isfinite(v) for v in (x, y, bw, bh))) or not 0 <= x < 1 or (not 0 <= y < 1) or (not 0 < bw <= 1) or (not 0 < bh <= 1) or (x + bw > 1 + tx + 1e-09) or (y + bh > 1 + ty + 1e-09):
        raise ValueError('REDACTED_10614')
    return {'x': x, 'y': y, 'width': min(bw, 1 - x), 'height': min(bh, 1 - y)}

def food_crop(candidate: dict[str, Any], *, detail: bool=False) -> dict[str, Any] | None:
    observation = candidate.get('food_framing')
    dimensions = candidate.get('source_dimensions') or {}
    if not isinstance(observation, dict) or not dimensions.get('width') or (not dimensions.get('height')):
        return None
    region = food_region(observation['region'], dimensions)
    x, y, bw, bh = (region[key] for key in ('x', 'y', 'width', 'height'))
    sw, sh = (int(dimensions['width']), int(dimensions['height']))
    base = full_canvas_geometry(sw, sh, 1080, 1920, {})
    w, h = (sw * base['pixel_x'] / 1080, sh * base['pixel_y'] / 1920)
    cx, cy = (x + bw / 2, y + bh / 2)

    def middle_third_zoom(center: float) -> float:
        if 1 / 3 <= center <= 2 / 3:
            return 1.0
        return 1 / (3 * min(center, 1 - center))
    base_cx = (base['left'] + cx * sw * base['pixel_x']) / 1080
    base_cy = (base['top'] + cy * sh * base['pixel_y']) / 1920
    center_zoom = max(1.0, middle_third_zoom(base_cx), middle_third_zoom(base_cy))
    keep_zoom = max(1.0, min(3.0, 1 / (w * bw), 1 / (h * bh)))
    desired = max(center_zoom, 0.72 / max(w * bw, h * bh))
    if detail:
        scale = min(3.0, max(center_zoom, 0.8 / min(w * bw, h * bh)))
    else:
        scale = min(3.0, min(keep_zoom, desired) if keep_zoom >= center_zoom else desired)
    mx, my = ((w * scale - 1) / 2, (h * scale - 1) / 2)
    tx = max(-mx, min(mx, (0.5 - cx) * w * scale))
    ty = max(-my, min(my, (cy - 0.5) * h * scale))
    composition = {'scale': scale, 'transform_x': tx, 'transform_y': ty}
    assessment = food_crop_assessment(observation, dimensions, composition)
    return {**composition, 'assessment': assessment}

def food_crop_assessment(observation, dimensions, composition):
    settings = {'scale_x': composition['scale'], 'scale_y': composition['scale'], 'transform_x': composition['transform_x'], 'transform_y': composition['transform_y']}
    sw, sh = (int(dimensions['width']), int(dimensions['height']))
    geometry = full_canvas_geometry(sw, sh, 1080, 1920, settings)
    box = food_region(observation['region'], dimensions)
    left = (geometry['left'] + box['x'] * sw * geometry['pixel_x']) / 1080
    top = (geometry['top'] + box['y'] * sh * geometry['pixel_y']) / 1920
    width = box['width'] * sw * geometry['pixel_x'] / 1080
    height = box['height'] * sh * geometry['pixel_y'] / 1920
    cx, cy = (left + width / 2, top + height / 2)
    return {'center_x': cx, 'center_y': cy, 'centered': 1 / 3 - 1e-09 <= cx <= 2 / 3 + 1e-09 and 1 / 3 - 1e-09 <= cy <= 2 / 3 + 1e-09, 'key_region_visible': min(left, top) >= -1e-09 and max(left + width, top + height) <= 1 + 1e-09, 'clarity': observation['clarity'], 'surroundings': observation['surroundings']}

def food_framing_rank(candidate):
    if (candidate.get('food_framing') or {}).get('clarity') == 'unusable':
        return (2, 2, 2)
    crop = food_crop(candidate)
    if crop is None:
        return (1, 1, 1)
    view = crop['assessment']
    usable = view['centered'] and view['key_region_visible'] and (view['clarity'] != 'unusable')
    return (0 if usable else 2, {'clear': 0, 'soft': 1, 'unusable': 2}[view['clarity']], {'rich': 0, 'adequate': 1, 'sparse': 2}[view['surroundings']])

def apply_food_crop(composition, candidate):
    if composition.get('subject') != 'food_or_preparation_action':
        return dict(composition)
    crop = food_crop(candidate)
    if crop is None:
        return dict(composition)
    return {**composition, **{key: crop[key] for key in ('scale', 'transform_x', 'transform_y')}}

def food_framing_receipt(candidate, composition):
    if not isinstance(composition, dict) or composition.get('subject') != 'food_or_preparation_action':
        return {}
    crop = food_crop(candidate)
    if crop is None or any((abs(float(composition.get(key, -99)) - crop[key]) > 1e-09 for key in ('scale', 'transform_x', 'transform_y'))):
        return {}
    return {'food_framing': candidate['food_framing'], 'source_dimensions': candidate['source_dimensions']}

def fit_composition_translation(composition, dimensions):
    scale = float(composition['scale'])
    tx, ty = (float(composition['transform_x']), float(composition['transform_y']))
    if not all((math.isfinite(v) for v in (scale, tx, ty))) or not 1 <= scale <= 3:
        raise ValueError('REDACTED_10615')
    sw, sh = (int(dimensions['width']), int(dimensions['height']))
    base = full_canvas_geometry(sw, sh, 1080, 1920, {'scale_x': scale, 'scale_y': scale})
    mx = max(0.0, (sw * base['pixel_x'] / 1080 - 1) / 2)
    my = max(0.0, (sh * base['pixel_y'] / 1920 - 1) / 2)
    return {**composition, 'transform_x': max(-mx, min(mx, tx)), 'transform_y': max(-my, min(my, ty))}

def apply_static_reframing(span, composition):
    fitted = fit_composition_translation(composition, span.get('source_dimensions'))
    settings = {'scale_x': fitted['scale'], 'scale_y': fitted['scale'], 'transform_x': fitted['transform_x'], 'transform_y': fitted['transform_y']}
    span.setdefault('clip_settings', {}).update(settings)
    for point in span.get('framing_keyframes', []):
        point.setdefault('clip_settings', {}).update(settings)
    framing = span.setdefault('framing', {})
    framing.pop('food_framing', None)
    framing.pop('source_dimensions', None)
    framing.update(subject=fitted['subject'], face_policy=fitted['face_policy'])
    return fitted

def composition_covers_source(composition, dimensions=None):
    scale = float(composition['scale'])
    tx, ty = (float(composition['transform_x']), float(composition['transform_y']))
    if not all((math.isfinite(v) for v in (scale, tx, ty))) or not 1 <= scale <= 3:
        return False
    dims = dimensions or {}
    if not dims.get('width') or not dims.get('height'):
        return max(abs(tx), abs(ty)) <= (scale - 1) / 2 + 1e-09
    geo = full_canvas_geometry(int(dims['width']), int(dims['height']), 1080, 1920, {'scale_x': scale, 'scale_y': scale, 'transform_x': tx, 'transform_y': ty})
    return geo['left'] <= 1e-06 and geo['top'] <= 1e-06 and (geo['left'] + dims['width'] * geo['pixel_x'] >= 1080 - 1e-06) and (geo['top'] + dims['height'] * geo['pixel_y'] >= 1920 - 1e-06)

def full_canvas_geometry(source_width: int, source_height: int, width: int, height: int, settings: dict[str, Any]) -> dict[str, float]:
    if min(source_width, source_height, width, height) <= 0:
        raise ValueError('REDACTED_10616')
    sx = float(settings.get('scale_x', 1.0))
    sy = float(settings.get('scale_y', 1.0))
    tx = float(settings.get('transform_x', 0.0))
    ty = float(settings.get('transform_y', 0.0))
    if not all((math.isfinite(v) for v in (sx, sy, tx, ty))) or min(sx, sy) <= 0:
        raise ValueError('REDACTED_10617')
    contain = min(width / source_width, height / source_height)
    cover = max(width / source_width, height / source_height)
    pixel_x, pixel_y = (cover * sx, cover * sy)
    return {'scale_x': cover / contain * sx, 'scale_y': cover / contain * sy, 'transform_x': 2 * tx, 'transform_y': 2 * ty, 'pixel_x': pixel_x, 'pixel_y': pixel_y, 'left': width / 2 + tx * width - source_width * pixel_x / 2, 'top': height / 2 - ty * height - source_height * pixel_y / 2}
