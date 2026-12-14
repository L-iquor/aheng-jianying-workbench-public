import argparse
import copy
import ctypes
import ctypes.wintypes
import difflib
import json
import os
import re
import queue
import subprocess
import sys
import threading
import time
from collections import namedtuple
from datetime import datetime, timezone
from _ctypes import COMError
from pathlib import Path
import uiautomation as auto
from PIL import Image, ImageGrab
try:
    from scripts.aheng_runtime import inherited_package_operation, check_jianying_producer_deadline, jianying_owner_exit, jianying_producer_budget, JIANYING_EXPORT_SECONDS, JIANYING_SLOT_SECONDS, JIANYING_EXIT_SECONDS
    from scripts.content_package_gate import JIANYYING_SLOT_PATTERN, OPERATION_STAGES, guard_package, register_jianying_project, resolve_current_artifacts, _file_predates_native_finish, _verified_native_finish, carry_forward_native_finish_after_autosave, is_export_autosave_transaction
    from scripts.jianying.project_control import ProjectControlError, _jianying_draft_is_open, _jianying_is_running, begin_external_edit, finish_external_edit, rollback_transaction
    from scripts.jianying.plan_builder import validate_plan
except ModuleNotFoundError:
    from aheng_runtime import inherited_package_operation, check_jianying_producer_deadline, jianying_owner_exit, jianying_producer_budget, JIANYING_EXPORT_SECONDS, JIANYING_SLOT_SECONDS, JIANYING_EXIT_SECONDS
    from content_package_gate import JIANYYING_SLOT_PATTERN, OPERATION_STAGES, guard_package, register_jianying_project, resolve_current_artifacts, _file_predates_native_finish, _verified_native_finish, carry_forward_native_finish_after_autosave, is_export_autosave_transaction
    from jianying.project_control import ProjectControlError, _jianying_draft_is_open, _jianying_is_running, begin_external_edit, finish_external_edit, rollback_transaction
    from jianying.plan_builder import validate_plan
WINDOW_CLASSES = ('REDACTED_1', 'REDACTED_2', 'REDACTED_3', 'REDACTED_4')
WINDOW_CLASS_PREFIXES = ('REDACTED_5', 'REDACTED_6')
WINDOW_TITLES = ('REDACTED_7', 'REDACTED_8')
DEFAULT_JIANYING_LAUNCHER = Path(os.environ.get('LOCALAPPDATA', '')) / 'REDACTED_8' / 'Apps' / 'REDACTED_9'
DEFAULT_JIANYING_SHORTCUT = Path(os.environ.get('USERPROFILE', '')) / 'Desktop' / 'REDACTED_10'
MAX_EXPORT_SETTLE_WAIT_SECONDS = 10.0
MAX_UI_ACQUIRE_SECONDS = 10.0
MAX_PROJECT_OPEN_SECONDS = 30.0
MAX_NATIVE_READINESS_SECONDS = 10.0
EXPORT_WAIT_WINDOW_SECONDS = 30.0
MAX_FOREGROUND_EXPORT_SECONDS = JIANYING_EXPORT_SECONDS
_JIANYING_LAUNCHED_BY_THIS_PROCESS = False
_EXPORT_STARTED_BY_THIS_PROCESS = False
_OWNED_REGISTERED_DRAFT: Path | None = None
_OWNED_DRAFT_EVIDENCE_DIR: Path | None = None
_OWNED_DRAFT_KEEP_HOME_OPEN = False

class JianYingUIAccessGap(RuntimeError):

    def __init__(self, details):
        self.details = details
        super().__init__(json.dumps(details, ensure_ascii=False))

def _optional_native_finish_uia_checks(rect):
    points = (('timeline_control_query_accessible', point(rect, 960, 900)), ('audio_property_panel_query_accessible', point(rect, 1600, 600)))
    results = []
    for step, (x, y) in points:
        try:
            control = auto.ControlFromPoint(x, y)
            if control is None:
                raise RuntimeError('REDACTED_11')
            results.append({'step': step, 'accessible': True, 'name': str(control.Name or '')})
        except (OSError, COMError, RuntimeError, AttributeError) as exc:
            results.append({'step': step, 'accessible': False, 'error': repr(exc)})
    return results

def native_finish_readiness_probe(project_path, *, timeout=MAX_NATIVE_READINESS_SECONDS):
    started = time.perf_counter()
    deadline = started + min(float(timeout), MAX_NATIVE_READINESS_SECONDS)
    result_queue = queue.Queue(maxsize=1)

    def probe():
        step = 'REDACTED_12'
        initializer = None
        try:
            initializer = auto.UIAutomationInitializerInThread()
            if not _jianying_is_running():
                raise RuntimeError('REDACTED_13')
            step = 'expected_project_surface_visible'
            _window, rect = get_window()
            hwnd = ctypes.windll.user32.GetForegroundWindow()
            width = rect.right - rect.left
            height = rect.bottom - rect.top
            if not hwnd or width < 1000 or height < 700:
                raise RuntimeError('REDACTED_14')
            process_id = ctypes.wintypes.DWORD()
            ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
            uia_point_checks = _optional_native_finish_uia_checks(rect)
            step = 'REDACTED_15'
            ImageGrab.grab(bbox=(rect.left, rect.top, min(rect.left + 16, rect.right), min(rect.top + 16, rect.bottom)))
            step = 'draft_not_locked_by_another_operation'
            draft = Path(project_path).resolve()
            if not _jianying_draft_is_open(draft):
                raise RuntimeError('REDACTED_16')
            result_queue.put((True, {'ok': True, 'process_identity': {'name': 'REDACTED_8', 'pid': int(process_id.value)}, 'current_surface': {'hwnd': int(hwnd), 'REDACTED_17': list(rect)}, 'project_path': str(draft), 'uia_point_checks': uia_point_checks, 'interaction_route': 'uia_and_native_screen' if all((row['accessible'] for row in uia_point_checks)) else 'native_screen_ocr'}))
        except BaseException as exc:
            result_queue.put((False, {'REDACTED_18': step, 'native_error_code_or_exception': repr(exc), 'process_identity': {'name': 'REDACTED_8'}, 'current_surface': 'editor_after_project_open', 'project_path': str(Path(project_path).resolve())}))
        finally:
            if initializer is not None:
                initializer.Uninitialize()
    worker = threading.Thread(target=probe, daemon=True, name='REDACTED_19')
    worker.start()
    remaining = max(0.0, deadline - time.perf_counter())
    try:
        ok, details = result_queue.get(timeout=remaining)
    except queue.Empty:
        details = {'REDACTED_18': 'readiness_probe_timeout', 'native_error_code_or_exception': 'REDACTED_20', 'process_identity': {'name': 'REDACTED_8'}, 'current_surface': 'editor_after_project_open', 'project_path': str(Path(project_path).resolve())}
        ok = False
    details['elapsed_seconds'] = round(time.perf_counter() - started, 3)
    if not ok:
        raise JianYingUIAccessGap(details)
    return details

def _emit_progress(stage, **details):
    check_jianying_producer_deadline()
    'REDACTED_21'
    payload = {'ok': True, 'progress': stage, **details}
    print(json.dumps(payload, ensure_ascii=False), flush=True)

def _project_slot_tokens(project_name):
    tokens = re.findall(f'REDACTED_22{JIANYYING_SLOT_PATTERN}REDACTED_23', str(project_name or ''), re.IGNORECASE)
    return [token for token in tokens if re.fullmatch('REDACTED_24', token, re.IGNORECASE) is None]

def _jianying_launcher():
    explicit = os.environ.get('JIANYING_EXECUTABLE', '').strip()
    return Path(explicit).resolve() if explicit else DEFAULT_JIANYING_LAUNCHER.resolve()

def _launch_jianying():
    explicit = os.environ.get('JIANYING_EXECUTABLE', '').strip()
    if not explicit and DEFAULT_JIANYING_SHORTCUT.is_file():
        subprocess.Popen(['explorer.exe', str(DEFAULT_JIANYING_SHORTCUT)])
        return DEFAULT_JIANYING_SHORTCUT
    launcher = _jianying_launcher()
    if not launcher.is_file():
        raise RuntimeError(f'REDACTED_25{launcher}')
    subprocess.Popen([str(launcher), 'REDACTED_26'], cwd=launcher.parent)
    return launcher
SMART_FEATURE_ALIASES = {'smart_segment': ('REDACTED_27', 'REDACTED_28', 'REDACTED_29'), 'smart_speech_cut': ('REDACTED_30',), 'smart_rough_cut': ('REDACTED_31', 'REDACTED_32'), 'smart_caption': ('REDACTED_33', 'REDACTED_34', 'REDACTED_35')}
_OCR_ENGINE = None

def _normalize_text(value):
    return re.sub('REDACTED_36', '', str(value).casefold())

def _validate_export_settle_wait(value):
    wait = float(value)
    if not 0 <= wait <= MAX_EXPORT_SETTLE_WAIT_SECONDS:
        raise RuntimeError('REDACTED_37')
    return wait

def _ocr_engine():
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        try:
            from rapidocr import RapidOCR
        except ImportError as exc:
            raise RuntimeError('REDACTED_38') from exc
        _OCR_ENGINE = RapidOCR(params={'REDACTED_39': 1, 'REDACTED_40': 1, 'REDACTED_41': 1, 'REDACTED_42': 1})
    return _OCR_ENGINE

def _box_rect(box, origin=(0, 0), scale=1.0):
    xs = [float(point[0]) / scale + origin[0] for point in box]
    ys = [float(point[1]) / scale + origin[1] for point in box]
    return [int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))]

def _text_luminance(image, rect):
    left, top, right, bottom = rect
    crop = image.crop((left, top, right + 1, bottom + 1)).convert('RGB')
    pixels = crop.get_flattened_data() if hasattr(crop, 'get_flattened_data') else crop.getdata()
    values = sorted((max(pixel) for pixel in pixels))
    if not values:
        return 0
    return int(values[min(len(values) - 1, round((len(values) - 1) * 0.95))])
_LAST_OCR_INPUT = None
_LAST_OCR_ROWS = None

def _ocr_rows(image_path, *, crop_rect=None, threshold=None, scale=1.0):
    global _LAST_OCR_INPUT, _LAST_OCR_ROWS
    source = Image.open(image_path).convert('RGB')
    identity = (source.size, source.tobytes(), tuple(crop_rect) if crop_rect else None, threshold, scale)
    if identity == _LAST_OCR_INPUT:
        return copy.deepcopy(_LAST_OCR_ROWS)
    origin = (0, 0)
    working = source
    if crop_rect is not None:
        left, top, right, bottom = crop_rect
        working = working.crop((left, top, right, bottom))
        origin = (left, top)
    if threshold is not None:
        working = working.convert('L').point(lambda value: 255 if value > threshold else 0)
    if scale != 1.0:
        working = working.resize((round(working.width * scale), round(working.height * scale)), Image.Resampling.BICUBIC)
    output = _ocr_engine()(working)
    boxes = output.boxes if output.boxes is not None else ()
    texts = output.txts if output.txts is not None else ()
    confidences = output.scores if output.scores is not None else ()
    rows = []
    for box, text, confidence in zip(boxes, texts, confidences):
        row_rect = _box_rect(box, origin=origin, scale=scale)
        rows.append({'text': str(text), 'confidence': round(float(confidence), 5), 'REDACTED_17': row_rect, 'luminance': _text_luminance(source, row_rect)})
    _LAST_OCR_INPUT, _LAST_OCR_ROWS = (identity, copy.deepcopy(rows))
    return rows

def _text_similarity(left, right):
    normalized_left = _normalize_text(left)
    normalized_right = _normalize_text(right)
    if not normalized_left or not normalized_right:
        return 0.0
    shorter = min(len(normalized_left), len(normalized_right))
    longer = max(len(normalized_left), len(normalized_right))
    if shorter >= 6 and shorter / longer >= 0.5 and (normalized_left in normalized_right or normalized_right in normalized_left):
        return 1.0
    return difflib.SequenceMatcher(None, normalized_left, normalized_right).ratio()

def _project_result_label_matches(label, project_name):
    normalized_label = _normalize_text(label)
    normalized_project = _normalize_text(project_name)
    if not normalized_label or not normalized_project:
        return False
    if normalized_label == normalized_project:
        return True
    expected = str(project_name or '').strip()
    observed = str(label or '').strip()
    if re.search('REDACTED_43', expected, re.IGNORECASE):
        observed_match = re.fullmatch('REDACTED_44', observed, re.IGNORECASE)
        if observed_match and _normalize_text(observed_match.group(1)) == _normalize_text(expected[:-1]):
            return True
    expected_slots = _project_slot_tokens(project_name)
    visible_slots = _project_slot_tokens(label)
    if expected_slots and visible_slots and (expected_slots[-1].casefold() != visible_slots[-1].casefold()):
        return False
    expected_revisions = re.findall('REDACTED_45', str(project_name), re.IGNORECASE)
    visible_revisions = re.findall('REDACTED_45', str(label), re.IGNORECASE)
    if expected_revisions and visible_revisions and (expected_revisions[-1].casefold() != visible_revisions[-1].casefold()):
        return False
    common_prefix = len(os.path.commonprefix((normalized_label, normalized_project)))
    common_suffix = 0
    for label_glyph, project_glyph in zip(reversed(normalized_label), reversed(normalized_project)):
        if label_glyph != project_glyph:
            break
        common_suffix += 1
    middle_elision_match = normalized_label != normalized_project and len(normalized_label) < len(normalized_project) and (common_prefix >= 10) and (common_suffix >= 8) and (common_prefix + common_suffix >= round(len(normalized_label) * 0.75))
    if middle_elision_match:
        return True
    rare_glyph_ocr_match = bool(expected_slots) and bool(visible_slots) and (expected_slots[-1].casefold() == visible_slots[-1].casefold()) and (len(str(label)) == len(str(project_name))) and (normalized_label[:1] == normalized_project[:1]) and (common_suffix >= 3) and (_text_similarity(normalized_label, normalized_project) >= 0.75)
    if rare_glyph_ocr_match:
        return True
    one_glyph_ocr_match = len(normalized_project) >= 6 and len(normalized_label) == len(normalized_project) and bool(expected_slots) and bool(visible_slots) and (expected_slots[-1].casefold() == visible_slots[-1].casefold()) and (sum((label_glyph != project_glyph for label_glyph, project_glyph in zip(normalized_label, normalized_project))) == 1)
    if one_glyph_ocr_match:
        return True
    parts = [_normalize_text(part) for part in re.split('REDACTED_46', str(label)) if _normalize_text(part)]
    if len(parts) >= 2:
        prefix = parts[0]
        suffix = parts[-1]
        project_head = normalized_project[:len(prefix)]
        project_tail = normalized_project[-len(suffix):]
        prefix_matches = normalized_project.startswith(prefix) or (len(project_head) == len(prefix) and _text_similarity(prefix, project_head) >= 0.9)
        suffix_matches = normalized_project.endswith(suffix) or (len(project_tail) == len(suffix) and _text_similarity(suffix, project_tail) >= 0.9)
        strict_ellipsis_match = len(prefix) >= 10 and len(suffix) >= 6 and prefix_matches and suffix_matches
        return strict_ellipsis_match or _text_similarity(label, project_name) >= 0.9
    return _text_similarity(label, project_name) >= 0.9

def _completion_brand_label_matches(label, project_name):
    observed = _normalize_text(label)
    expected = str(project_name or '').strip()
    expected, suffix_count = re.subn(f'REDACTED_47{JIANYYING_SLOT_PATTERN}REDACTED_48', '', expected, flags=re.IGNORECASE)
    if suffix_count != 1:
        return False
    brand = re.split('REDACTED_49', expected, maxsplit=1)[0].strip()
    normalized_brand = _normalize_text(brand)
    return bool(observed and len(normalized_brand) >= 4 and (observed == normalized_brand))

def _narrow_project_result_rows(rows, project_name):
    if len(rows) <= 1:
        return rows
    normalized_project = _normalize_text(project_name)
    exact_titles = [row for row in rows if _normalize_text(row['text']) == normalized_project]
    if exact_titles:
        return exact_titles
    trailing_revision = re.search('REDACTED_50', str(project_name), re.IGNORECASE)
    if trailing_revision is not None:
        revision_tail = _normalize_text(trailing_revision.group(1))
        exact_tail = [row for row in rows if _normalize_text(row['text']).endswith(revision_tail)]
        if len(exact_tail) == 1:
            return exact_tail
    revision_tokens = re.findall('REDACTED_45', str(project_name), re.IGNORECASE)
    if not revision_tokens:
        return rows
    revision = revision_tokens[-1].casefold()
    exact_revision = [row for row in rows if revision in {token.casefold() for token in re.findall('REDACTED_45', str(row['text']), re.IGNORECASE)}]
    return exact_revision if len(exact_revision) == 1 else rows

def _matching_project_result_rows(rows, project_name, image_height):
    name_headers = [row for row in rows if _normalize_text(row['text']) == 'REDACTED_51' and (row['REDACTED_17'][0] + row['REDACTED_17'][2]) / 2 < 600]
    result_top = max((row['REDACTED_17'][3] for row in name_headers)) + 8 if name_headers else image_height * 0.42
    matches = [row for row in rows if (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 >= result_top and _project_result_label_matches(row['text'], project_name)]
    if not matches:
        expected = _normalize_text(project_name)
        title_parts = [row for row in rows if (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 >= result_top and row['REDACTED_17'][0] < 800 and (_normalize_text(row.get('text', '')) not in {'REDACTED_52', 'REDACTED_51'})]
        title_parts.sort(key=lambda row: (round((row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 / 8), row['REDACTED_17'][0]))
        for index, first in enumerate(title_parts):
            first_center_y = (first['REDACTED_17'][1] + first['REDACTED_17'][3]) / 2
            combined = str(first.get('text', ''))
            left, top, right, bottom = first['REDACTED_17']
            for following in title_parts[index + 1:]:
                following_center_y = (following['REDACTED_17'][1] + following['REDACTED_17'][3]) / 2
                if abs(following_center_y - first_center_y) > 8:
                    continue
                if following['REDACTED_17'][0] - right > 20:
                    break
                fragment = str(following.get('text', ''))
                overlap = min(len(combined), len(fragment))
                while overlap and combined[-overlap:] != fragment[:overlap]:
                    overlap -= 1
                combined += fragment[overlap:]
                right = max(right, following['REDACTED_17'][2])
                top = min(top, following['REDACTED_17'][1])
                bottom = max(bottom, following['REDACTED_17'][3])
                if _normalize_text(combined) == expected:
                    matches.append({'text': project_name, 'confidence': min(float(first.get('confidence', 1.0)), float(following.get('confidence', 1.0))), 'REDACTED_17': [left, top, right, bottom]})
                    break
    return _narrow_project_result_rows(matches, project_name)

def _semantic_project_result_row(project_name, window_rect):
    window = auto.WindowControl(searchDepth=1, Compare=lambda control, depth: depth == 1 and str(control.Name or '') in WINDOW_TITLES and str(control.ClassName or '').startswith('REDACTED_6'))
    if not window.Exists(1.0):
        return None
    expected_description = f'REDACTED_53{project_name}'

    def exact_title(control, depth):
        if depth != 2:
            return False
        try:
            return str(control.GetPropertyValue(30159) or '') == expected_description
        except (OSError, COMError):
            return False
    title = window.TextControl(searchDepth=2, Compare=exact_title)
    if not title.Exists(1.0):
        return None
    bounds = title.BoundingRectangle
    rect = [int(bounds.left - window_rect.left), int(bounds.top - window_rect.top), int(bounds.right - window_rect.left), int(bounds.bottom - window_rect.top)]
    if rect[2] <= rect[0] or rect[3] <= rect[1]:
        return None
    return {'text': project_name, 'REDACTED_17': rect, 'confidence': 1.0}

def _single_filtered_standard_metadata_row(rows, project_name, window_rect):
    tokens = [token.strip() for token in str(project_name).split('_') if token.strip()]
    if not (len(tokens) == 2 and re.fullmatch('REDACTED_54', tokens[1], re.IGNORECASE) and (_home_draft_search_query(project_name) == project_name)):
        return []
    name_headers = [row for row in rows if _normalize_text(row.get('text', '')) == 'REDACTED_51' and (row['REDACTED_17'][0] + row['REDACTED_17'][2]) / 2 < 600]
    if len(name_headers) != 1:
        return []
    result_top = name_headers[0]['REDACTED_17'][3] + 8
    size_rows = [row for row in rows if (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 >= result_top and re.fullmatch('REDACTED_55', str(row.get('text', '')).strip(), re.IGNORECASE)]
    visible_rows = []
    for size in size_rows:
        center_y = (size['REDACTED_17'][1] + size['REDACTED_17'][3]) / 2
        same_line = [row for row in rows if abs((row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 - center_y) <= 20]
        has_duration = any((re.fullmatch('REDACTED_56', str(row.get('text', '')).strip()) for row in same_line))
        has_draft_type = any((_normalize_text(row.get('text', '')) == 'REDACTED_57' for row in same_line))
        if has_duration and has_draft_type:
            header_left = int(name_headers[0]['REDACTED_17'][0])
            visible_rows.append({'text': project_name, 'confidence': 1.0, 'REDACTED_17': [header_left, round(center_y - 10), header_left + max(60, len(project_name) * 18), round(center_y + 10)]})
    return visible_rows if len(visible_rows) == 1 else []

def _bound_project_result_rows(rows, project_name, window_rect, *, allow_semantic=True):
    matches = _matching_project_result_rows(rows, project_name, int(window_rect.bottom - window_rect.top))
    window_width = int(window_rect.right - window_rect.left)
    window_height = int(window_rect.bottom - window_rect.top)
    matches = [row for row in matches if not ((row['REDACTED_17'][0] + row['REDACTED_17'][2]) / 2 >= window_width * 0.7 and (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 < window_height * 0.58)]
    if matches:
        return matches
    metadata_bound = _single_filtered_standard_metadata_row(rows, project_name, window_rect)
    if metadata_bound:
        return metadata_bound
    if allow_semantic:
        semantic = _semantic_project_result_row(project_name, window_rect)
        if semantic is not None:
            return [semantic]
    project_tokens = [token.strip() for token in str(project_name).split('_') if token.strip()]
    if len(project_tokens) == 2 and re.fullmatch('REDACTED_54', project_tokens[1], re.IGNORECASE):
        name_headers = [row for row in rows if _normalize_text(row.get('text', '')) == 'REDACTED_51' and (row['REDACTED_17'][0] + row['REDACTED_17'][2]) / 2 < 600]
        result_top = max((row['REDACTED_17'][3] for row in name_headers)) + 8 if name_headers else window_height * 0.42
        package_prefix = _normalize_text(project_tokens[0])
        prefix_rows = [row for row in rows if (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 >= result_top and _normalize_text(row.get('text', '')) == package_prefix]
        if not prefix_rows:
            reconstructed = []
            metadata_centers = [(row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 for row in rows if (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 >= result_top and re.fullmatch('REDACTED_55', str(row.get('text', '')).strip(), re.IGNORECASE)]
            for center_y in metadata_centers:
                fragments = sorted((row for row in rows if 250 <= row['REDACTED_17'][0] < 600 and abs((row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 - center_y) <= 8 and _normalize_text(row.get('text', ''))), key=lambda item: item['REDACTED_17'][0])
                if fragments and ''.join((_normalize_text(item.get('text', '')) for item in fragments)) == package_prefix:
                    reconstructed.append({**fragments[0], 'text': project_tokens[0], 'REDACTED_17': [min((item['REDACTED_17'][0] for item in fragments)), min((item['REDACTED_17'][1] for item in fragments)), max((item['REDACTED_17'][2] for item in fragments)), max((item['REDACTED_17'][3] for item in fragments))]})
            prefix_rows = reconstructed
        metadata_bound_prefix_rows = []
        for prefix_row in prefix_rows:
            center_y = (prefix_row['REDACTED_17'][1] + prefix_row['REDACTED_17'][3]) / 2
            same_line = [row for row in rows if abs((row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 - center_y) <= 20]
            has_size = any((re.fullmatch('REDACTED_55', str(row.get('text', '')).strip(), re.IGNORECASE) for row in same_line))
            has_duration = any((re.fullmatch('REDACTED_56', str(row.get('text', '')).strip()) for row in same_line))
            has_draft_type = any((_normalize_text(row.get('text', '')) == 'REDACTED_57' for row in same_line))
            if has_size and has_duration and has_draft_type:
                metadata_bound_prefix_rows.append(prefix_row)
        if metadata_bound_prefix_rows:
            return metadata_bound_prefix_rows
    image_height = int(window_rect.bottom - window_rect.top)
    result_top = image_height * 0.42
    metadata_rows = [row for row in rows if (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 >= result_top and re.fullmatch('REDACTED_58', str(row.get('text', '')).strip(), re.IGNORECASE)]
    expected = _normalize_text(project_name)
    prefix = _normalize_text(project_name.split('_', 1)[0])
    suffix_match = re.search('REDACTED_59', project_name, re.IGNORECASE)
    suffix = _normalize_text(suffix_match.group(1)) if suffix_match else ''
    title_candidates = []
    visible_prefix = prefix[:3]
    for meta in metadata_rows:
        meta_center_x = (meta['REDACTED_17'][0] + meta['REDACTED_17'][2]) / 2
        for row in rows:
            raw_label = str(row.get('text', ''))
            label = _normalize_text(raw_label)
            visible_parts = [_normalize_text(part) for part in re.split('REDACTED_46', raw_label) if _normalize_text(part)]
            visible_tail = visible_parts[-1] if len(visible_parts) >= 2 else ''
            suffix_bound = not suffix or label.endswith(suffix)
            renamed_truncation_bound = len(visible_tail) >= 3 and any((glyph.isdigit() for glyph in visible_tail)) and (visible_tail in expected)
            center_x = (row['REDACTED_17'][0] + row['REDACTED_17'][2]) / 2
            if re.search('REDACTED_60', raw_label) is not None and visible_prefix and label.startswith(visible_prefix) and (suffix_bound or renamed_truncation_bound) and (row['REDACTED_17'][3] <= meta['REDACTED_17'][1] + 4) and (meta['REDACTED_17'][1] - row['REDACTED_17'][3] <= 16) and (abs(center_x - meta_center_x) <= 80):
                title_candidates.append(row)
    return title_candidates if len(title_candidates) == 1 else []

def _indexed_alias_ocr_rows(rows, project_name, window_rect, draft_path):
    prefix, sep, suffix = project_name.rpartition('_')
    if not sep or suffix != 'O' or (not prefix) or (not draft_path):
        return []
    alternate = prefix + '_0'
    field = _home_draft_search_field(rows)
    if not field or _normalize_text(field['text']) not in {_normalize_text(k + name) for name in (project_name, alternate) for k in ('', 'Q')}:
        return []
    observed = _bound_project_result_rows(rows, alternate, window_rect, allow_semantic=False)
    if len(observed) < 2 or any((_normalize_text(r['text']) != _normalize_text(alternate) or r.get('confidence', 0) < 0.9 for r in observed)) or (not _same_physical_draft_alias_rows(project_name, draft_path, len(observed))):
        return []
    root = Path(draft_path).resolve().parent
    try:
        store = json.loads((root / 'root_meta_info.json').read_text(encoding='utf-8-sig'))
        titles = {p.name for p in root.iterdir() if p.is_dir()}
        titles.update((str(row.get('draft_name', '')) for row in store['all_draft_store']))
    except (OSError, ValueError, KeyError, TypeError):
        return []
    if any((_normalize_text(title) in {_normalize_text(alternate), _normalize_text(project_name)} and title != project_name for title in titles)):
        return []
    return observed

def _bound_open_project_result_rows(rows, project_name, window_rect, draft_path):
    _assert_no_project_open_blocker(rows)
    if _draft_needs_native_materialization(draft_path):
        matched = _bound_project_result_rows(rows, project_name, window_rect, allow_semantic=False)
        return matched or _indexed_alias_ocr_rows(rows, project_name, window_rect, draft_path)
    return _bound_project_result_rows(rows, project_name, window_rect) or _indexed_alias_ocr_rows(rows, project_name, window_rect, draft_path)

def _draft_needs_native_materialization(draft_path):
    if not draft_path:
        return False
    draft = Path(draft_path)
    required = {'draft_info.json', 'draft_meta_info.json', 'draft_settings', 'key_value.json'}
    if not draft.is_dir() or any((not (draft / name).is_file() for name in required)):
        return False
    native_markers = (draft / 'draft_content.json', draft / 'REDACTED_61', draft / 'Timelines' / 'project.json')
    return not all((marker.is_file() for marker in native_markers))

def _draft_has_complete_native_tree(draft_path):
    if not draft_path:
        return False
    draft = Path(draft_path)
    native_markers = (draft / 'draft_content.json', draft / 'REDACTED_61', draft / 'Timelines' / 'project.json')
    return draft.is_dir() and all((marker.is_file() for marker in native_markers))

def _draft_thumbnail_has_visual_content(image_path, result_row):
    if not image_path:
        return False
    image_file = Path(image_path)
    if not image_file.is_file():
        return False
    left, top, _right, bottom = result_row['REDACTED_17']
    center_y = round((top + bottom) / 2)
    crop_left = max(0, round(left - 62))
    crop_right = max(crop_left + 1, round(left - 18))
    crop_top = max(0, center_y - 18)
    with Image.open(image_file) as source:
        crop_bottom = min(source.height, center_y + 18)
        crop = source.convert('RGB').crop((crop_left, crop_top, crop_right, crop_bottom))
    pixels = list(crop.get_flattened_data() if hasattr(crop, 'get_flattened_data') else crop.getdata())
    if not pixels:
        return False
    visible = sum((1 for pixel in pixels if max(pixel) >= 105 or (max(pixel) >= 72 and max(pixel) - min(pixel) >= 18)))
    return visible / len(pixels) >= 0.04

def _home_result_uses_grid_layout(result_row, rows):
    normalized = {_normalize_text(row.get('text', '')) for row in rows}
    list_headers = {'REDACTED_62', 'REDACTED_63', 'REDACTED_64', 'REDACTED_65'}
    if len(normalized & list_headers) >= 2:
        return False
    left, top, right, _bottom = result_row['REDACTED_17']
    return top >= 450 and right - left <= 160

def _draft_activation_left_home(rows, draft_path):
    _assert_no_project_open_blocker(rows)
    lock_proof = _jianying_draft_lock_proof(draft_path) if draft_path else None
    if lock_proof and lock_proof.get('open_draft_locks'):
        if not lock_proof.get('matched'):
            raise RuntimeError('REDACTED_66')
        return True
    return _visible_surface_from_rows(rows) == 'edit' or any(('REDACTED_67' in _normalize_text(row.get('text', '')) for row in rows))

def _open_verified_home_draft(project_name, result_row, evidence_dir=None, *, needs_native_materialization=False, draft_path=None, native_tree_timeout=30.0, result_image_path=None, allow_alias_rows=False):
    get_window()
    window = auto.WindowControl(searchDepth=1, Compare=lambda control, depth: depth == 1 and str(control.Name or '') in WINDOW_TITLES and str(control.ClassName or '').startswith('REDACTED_6'))
    expected_description = f'REDACTED_53{project_name}'

    def exact_title(control, depth):
        if depth != 2:
            return False
        try:
            return str(control.GetPropertyValue(30159) or '') == expected_description
        except (OSError, COMError):
            return False
    exact_title_control = window.TextControl(searchDepth=2, Compare=exact_title) if window.Exists(1.0) else None
    if _draft_has_complete_native_tree(draft_path) and exact_title_control is not None and exact_title_control.Exists(1.0):
        draft_button = exact_title_control.GetParentControl()
        if draft_button is None:
            raise RuntimeError('REDACTED_68')
        draft_button.Click(simulateMove=False, waitTime=0.1)
        auto.SendKeys('REDACTED_69')
        time.sleep(3.0)
        return 'verified_native_tree_semantic_parent_enter'
    if needs_native_materialization:
        if exact_title_control is not None and exact_title_control.Exists(1.0):
            draft_button = exact_title_control.GetParentControl()
            if draft_button is None:
                raise RuntimeError('REDACTED_70')
            draft_button.Click(simulateMove=False, waitTime=0.1)
            auto.SendKeys('REDACTED_69')
            _draft_activation_left_home([], draft_path)
            return 'verified_generated_semantic_parent_enter'
        _, rect = get_window()
        left, top, right, bottom = result_row['REDACTED_17']
        result_layout_rows = _ocr_rows(result_image_path) if result_image_path and Path(result_image_path).is_file() else []
        if _home_result_uses_grid_layout(result_row, result_layout_rows):
            thumbnail_relative_x = round((left + right) / 2)
            thumbnail_relative_y = max(40, round(top - 60))
        else:
            thumbnail_relative_x = max(16, round(left - 40))
            thumbnail_relative_y = round((top + bottom) / 2)
        thumbnail_x, thumbnail_y = point(rect, thumbnail_relative_x, thumbnail_relative_y)
        if allow_alias_rows:
            _native_screen_double_click(thumbnail_x, thumbnail_y, interval=0.2)
            return 'verified_generated_alias_thumbnail_double_click'
        _native_screen_click(thumbnail_x, thumbnail_y)
        time.sleep(0.8)
        _draft_activation_left_home([], draft_path)
        if _surface_name() == 'edit':
            return 'verified_generated_thumbnail_single_click'
        if evidence_dir is None:
            _native_screen_click(thumbnail_x, thumbnail_y)
            return 'verified_generated_thumbnail_native_double_click'
        reflow_path = Path(evidence_dir) / 'open_exact_materialize_reflow.png'
        _, rect = get_window()
        screenshot(rect, reflow_path)
        reflow_ocr_rows = _ocr_rows(reflow_path)
        if _draft_activation_left_home(reflow_ocr_rows, draft_path):
            return 'verified_generated_thumbnail_single_click'
        reflow_rows = _bound_project_result_rows(reflow_ocr_rows, project_name, rect)
        if len(reflow_rows) > 1 and (allow_alias_rows or _same_physical_draft_alias_rows(project_name, draft_path, len(reflow_rows))):
            reflow_rows = [reflow_rows[0]]
        if len(reflow_rows) != 1:
            raise RuntimeError(f'REDACTED_71{project_name}REDACTED_72{len(reflow_rows)}')
        left, top, right, bottom = reflow_rows[0]['REDACTED_17']
        if _home_result_uses_grid_layout(reflow_rows[0], reflow_ocr_rows):
            thumbnail_relative_x = round((left + right) / 2)
            thumbnail_relative_y = max(40, round(top - 60))
        else:
            thumbnail_relative_x = max(16, round(left - 40))
            thumbnail_relative_y = round((top + bottom) / 2)
        thumbnail_x, thumbnail_y = point(rect, thumbnail_relative_x, thumbnail_relative_y)
        _native_screen_double_click(thumbnail_x, thumbnail_y, interval=0.2)
        return 'verified_generated_thumbnail_reflow_double_click'
    if _draft_has_complete_native_tree(draft_path):
        _, rect = get_window()
        left, top, right, bottom = result_row['REDACTED_17']
        result_layout_rows = _ocr_rows(result_image_path) if result_image_path and Path(result_image_path).is_file() else []
        if _home_result_uses_grid_layout(result_row, result_layout_rows):
            thumbnail_x, thumbnail_y = point(rect, round((left + right) / 2), max(40, round(top - 60)))
            _native_screen_click(thumbnail_x, thumbnail_y)
            return 'verified_native_tree_grid_thumbnail_native_single_click'
        title_x, title_y = point(rect, round((left + right) / 2), round((top + bottom) / 2))
        _native_screen_click(title_x, title_y)
        time.sleep(0.8)
        if evidence_dir is None:
            raise RuntimeError('REDACTED_73')
        reflow_path = Path(evidence_dir) / 'open_exact_native_tree_reflow.png'
        _, rect = get_window()
        screenshot(rect, reflow_path)
        reflow_ocr_rows = _ocr_rows(reflow_path)
        if _draft_activation_left_home(reflow_ocr_rows, draft_path):
            return 'verified_native_tree_title_single_click_pending_identity'
        reflow_rows = _bound_project_result_rows(reflow_ocr_rows, project_name, rect)
        if len(reflow_rows) > 1 and (allow_alias_rows or _same_physical_draft_alias_rows(project_name, draft_path, len(reflow_rows))):
            reflow_rows = [reflow_rows[0]]
        if len(reflow_rows) != 1:
            raise RuntimeError(f'REDACTED_74{project_name}REDACTED_72{len(reflow_rows)}')
        _left, top, right, bottom = reflow_rows[0]['REDACTED_17']
        row_x, row_y = point(rect, min(int(rect.right - rect.left) - 520, round(right + 200)), round((top + bottom) / 2))
        _native_screen_double_click(row_x, row_y)
        time.sleep(3.0)
        if _surface_name() == 'home':
            fallback_path = Path(evidence_dir) / 'open_exact_native_tree_thumbnail_fallback.png'
            thumbnail_deadline = time.monotonic() + native_tree_timeout
            while True:
                _, rect = get_window()
                screenshot(rect, fallback_path)
                fallback_ocr_rows = _ocr_rows(fallback_path)
                if _draft_activation_left_home(fallback_ocr_rows, draft_path):
                    return 'verified_native_tree_row_body_pending_identity'
                fallback_rows = _bound_project_result_rows(fallback_ocr_rows, project_name, rect)
                if len(fallback_rows) > 1 and (allow_alias_rows or _same_physical_draft_alias_rows(project_name, draft_path, len(fallback_rows))):
                    fallback_rows = [fallback_rows[0]]
                if len(fallback_rows) != 1:
                    raise RuntimeError('REDACTED_75')
                if _draft_thumbnail_has_visual_content(fallback_path, fallback_rows[0]):
                    break
                if time.monotonic() >= thumbnail_deadline:
                    raise RuntimeError('REDACTED_76')
                time.sleep(0.5)
            fallback_left, fallback_top, _fallback_right, fallback_bottom = fallback_rows[0]['REDACTED_17']
            thumbnail_x, thumbnail_y = point(rect, max(16, round(fallback_left - 40)), round((fallback_top + fallback_bottom) / 2))
            _native_screen_double_click(thumbnail_x, thumbnail_y, interval=0.2)
            return 'verified_native_tree_reflow_thumbnail_fallback'
        return 'verified_native_tree_reflow_row_body_double_click'
    if _draft_thumbnail_has_visual_content(result_image_path, result_row):
        _, rect = get_window()
        left, top, _right, bottom = result_row['REDACTED_17']
        thumbnail_x, thumbnail_y = point(rect, max(16, round(left - 40)), round((top + bottom) / 2))
        _native_screen_click(thumbnail_x, thumbnail_y)
        time.sleep(0.8)
        reflow_path = Path(evidence_dir) / 'open_exact_thumbnail_reflow.png'
        _, rect = get_window()
        screenshot(rect, reflow_path)
        reflow_ocr_rows = _ocr_rows(reflow_path)
        if _draft_activation_left_home(reflow_ocr_rows, draft_path):
            return 'verified_indexed_thumbnail_single_click_pending_identity'
        reflow_rows = _bound_project_result_rows(reflow_ocr_rows, project_name, rect)
        if len(reflow_rows) != 1:
            raise RuntimeError(f'REDACTED_77{project_name}REDACTED_72{len(reflow_rows)}')
        left, top, _right, bottom = reflow_rows[0]['REDACTED_17']
        thumbnail_x, thumbnail_y = point(rect, max(16, round(left - 40)), round((top + bottom) / 2))
        _native_screen_double_click(thumbnail_x, thumbnail_y, interval=0.2)
        return 'verified_indexed_thumbnail_reflow_double_click'
    if exact_title_control is not None and exact_title_control.Exists(1.0):
        draft_button = exact_title_control.GetParentControl()
        if draft_button is None:
            raise RuntimeError('REDACTED_68')
        draft_button.Click(simulateMove=False, waitTime=0.1)
        auto.SendKeys('REDACTED_69')
        return 'semantic_parent_enter'
    _, rect = get_window()
    left, top, right, bottom = result_row['REDACTED_17']
    relative_x = round((left + right) / 2)
    relative_y = round((top + bottom) / 2)
    title_x, title_y = point(rect, relative_x, relative_y)
    _native_screen_click(title_x, title_y)
    if evidence_dir is None:
        time.sleep(0.08)
        _native_screen_click(title_x, title_y)
        return 'verified_title_native_double_click'
    time.sleep(0.8)
    reflow_path = Path(evidence_dir) / 'open_exact_title_reflow.png'
    screenshot(rect, reflow_path)
    reflow_ocr_rows = _ocr_rows(reflow_path)
    if _draft_activation_left_home(reflow_ocr_rows, draft_path):
        return 'verified_title_single_click_pending_identity'
    reflow_rows = _bound_project_result_rows(reflow_ocr_rows, project_name, rect)
    if len(reflow_rows) != 1:
        if len(reflow_rows) == 0 and draft_path:
            if _draft_has_complete_native_tree(draft_path):
                return 'verified_row_native_materialization_started'
            native_tree_deadline = time.monotonic() + max(0.0, native_tree_timeout)
            while True:
                if _draft_has_complete_native_tree(draft_path):
                    return 'verified_row_native_materialization_started'
                if time.monotonic() >= native_tree_deadline:
                    break
                time.sleep(0.25)
        raise RuntimeError(f'REDACTED_78{project_name}REDACTED_72{len(reflow_rows)}')
    left, top, right, bottom = reflow_rows[0]['REDACTED_17']
    reflow_left, reflow_top, reflow_right, reflow_bottom = reflow_rows[0]['REDACTED_17']
    if reflow_top >= 450 and reflow_right - reflow_left <= 160:
        reflow_x, reflow_y = point(rect, round((reflow_left + reflow_right) / 2), max(40, round(reflow_top - 60)))
    else:
        reflow_x, reflow_y = point(rect, max(16, round(reflow_left - 40)), round((reflow_top + reflow_bottom) / 2))
    _native_screen_double_click(reflow_x, reflow_y)
    return 'verified_title_bound_thumbnail_native_double_click'

def _match_smart_features(rows):
    matches = {}
    for feature, aliases in SMART_FEATURE_ALIASES.items():
        best = None
        best_similarity = 0.0
        for row in rows:
            similarity = max((_text_similarity(row['text'], alias) for alias in aliases))
            if similarity >= 0.72 and similarity > best_similarity:
                best = row
                best_similarity = similarity
        if best is None:
            matches[feature] = {'visible': False, 'enabled': False}
            continue
        matches[feature] = {'visible': True, 'enabled': best['luminance'] >= 140, 'label': best['text'], 'confidence': best['confidence'], 'similarity': round(best_similarity, 4), 'luminance': best['luminance'], 'REDACTED_17': best['REDACTED_17']}
    return matches

def _timeline_video_target(rows, image_height):
    candidates = []
    for row in rows:
        text = _normalize_text(row['text'])
        center_y = (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2
        if center_y < image_height * 0.55:
            continue
        if text.startswith('vid') or text.endswith(('mp4', 'mov', 'm4v')):
            candidates.append(row)
    if not candidates:
        raise RuntimeError('REDACTED_79')
    selected = sorted(candidates, key=lambda item: (item['REDACTED_17'][1], item['REDACTED_17'][0]))[0]
    left, top, right, bottom = selected['REDACTED_17']
    return {'label': selected['text'], 'relative_point': [round((left + right) / 2), round((top + bottom) / 2)], 'REDACTED_17': selected['REDACTED_17']}

def _timeline_original_voice_y(rows, image_height):
    candidates = []
    for row in rows:
        text = _normalize_text(row['text'])
        center_y = (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2
        if center_y < image_height * 0.55:
            continue
        if 'vid' in text or text.endswith(('mp4', 'mov', 'm4v')):
            candidates.append(row)
    if not candidates:
        raise RuntimeError('REDACTED_80')
    selected = max(candidates, key=lambda item: (item['REDACTED_17'][1], -item['REDACTED_17'][0]))
    return round((selected['REDACTED_17'][1] + selected['REDACTED_17'][3]) / 2)

def _capture_verified_editor_timeline(rect, output_path, project_name, *, attempts=3):
    expected_rect = [rect.left, rect.top, rect.right, rect.bottom]
    last_rows = []
    for attempt in range(attempts):
        _, active_rect = get_window()
        active_bounds = [active_rect.left, active_rect.top, active_rect.right, active_rect.bottom]
        if active_bounds != expected_rect:
            raise RuntimeError('REDACTED_81')
        if _surface_name() != 'edit':
            if attempt + 1 < attempts:
                time.sleep(0.4)
                continue
            raise RuntimeError('REDACTED_82')
        screenshot(active_rect, output_path)
        last_rows = _ocr_rows(output_path)
        try:
            return _timeline_original_voice_y(last_rows, int(active_rect.bottom - active_rect.top))
        except RuntimeError:
            if attempt + 1 < attempts:
                time.sleep(0.4)
    image_height = int(rect.bottom - rect.top)
    editor_identity_visible = _screen_has_exact_draft_name(last_rows, project_name) or _screen_has_bound_draft_title(last_rows, project_name, image_height)
    if editor_identity_visible:
        raise RuntimeError('REDACTED_80')
    raise RuntimeError('REDACTED_83')

def _menu_crop(target_x, image_width, image_height):
    if target_x <= image_width * 0.72:
        left = max(0, target_x - 20)
        right = min(image_width, left + 320)
    else:
        right = min(image_width, target_x + 20)
        left = max(0, right - 320)
    return [left, 0, right, image_height]

def _probe_smart_features(rect, output_path, *, target_x=None, target_y=None, wait=0.8, keep_open=False):
    output = Path(output_path).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    auto.SendKeys('REDACTED_84')
    time.sleep(0.2)
    before_path = output.with_name(f'{output.stem}_before{output.suffix}')
    screenshot(rect, before_path)
    before_rows = _ocr_rows(before_path)
    if (target_x is None) != (target_y is None):
        raise RuntimeError('REDACTED_85')
    if target_x is None:
        target = _timeline_video_target(before_rows, int(rect.bottom - rect.top))
        target_x, target_y = target['relative_point']
    else:
        target = {'label': 'REDACTED_86', 'relative_point': [int(target_x), int(target_y)], 'REDACTED_17': None}
    screen_x, screen_y = point(rect, int(target_x), int(target_y))
    auto.RightClick(screen_x, screen_y)
    time.sleep(wait)
    screenshot(rect, output)
    width = int(rect.right - rect.left)
    height = int(rect.bottom - rect.top)
    menu_rows = _ocr_rows(output, crop_rect=_menu_crop(int(target_x), width, height), threshold=55, scale=2.0)
    features = _match_smart_features(menu_rows)
    if not keep_open:
        auto.SendKeys('REDACTED_84')
    return {'target': target, 'features': features, 'before_screenshot': str(before_path), 'menu_screenshot': str(output)}

def _prepared_external_edit(transaction_path):
    directory = Path(transaction_path).resolve()
    manifest_path = directory / 'manifest.json'
    if not manifest_path.is_file():
        raise RuntimeError(f'REDACTED_87{manifest_path}')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    if manifest.get('status') not in {'prepared', 'external_edit_prepared'} or not manifest.get('external_edit'):
        raise RuntimeError('REDACTED_88')
    target_value = manifest.get('target') or manifest.get('draft_dir')
    target = Path(str(target_value or '')).resolve()
    if not target.is_dir():
        raise RuntimeError(f'REDACTED_89{target}')
    return (directory, manifest, target)

def _screen_matches_draft(screen_rows, draft_name):
    return max((_text_similarity(row['text'], draft_name) for row in screen_rows), default=0.0)

def _screen_has_exact_draft_name(screen_rows, draft_name):
    expected = _normalize_text(draft_name)
    return bool(expected) and any((_normalize_text(row['text']) == expected for row in screen_rows))

def _screen_has_bound_draft_title(screen_rows, draft_name, image_height):
    return any(((row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 <= image_height * 0.1 and _project_result_label_matches(row['text'], draft_name) for row in screen_rows))

def _visible_surface_from_rows(screen_rows):
    normalized = {_normalize_text(row.get('text', '')) for row in screen_rows}
    has_local_drafts = any(('REDACTED_90' in text or re.fullmatch('REDACTED_91', text) for text in normalized))
    has_home_marker = any((text == 'REDACTED_92' or text.startswith('REDACTED_93') for text in normalized))
    if has_local_drafts and has_home_marker:
        return 'home'
    editor_tabs = {'REDACTED_94', 'REDACTED_95', 'REDACTED_96', 'REDACTED_97', 'REDACTED_98', 'REDACTED_99', 'REDACTED_100'}
    if len(normalized & editor_tabs) >= 4:
        return 'edit'
    return None

def _visible_export_dialog_title(screen_rows, project_name, *, allow_missing_terminal_i=False):
    normalized = {_normalize_text(row.get('text', '')) for row in screen_rows}
    required_controls = {'REDACTED_101', 'REDACTED_102', 'REDACTED_103', 'REDACTED_104'}
    if not required_controls.issubset(normalized):
        return None
    title_rows = []

    def matches_visible_project(visible_project):
        project_text = str(project_name).strip()
        visible_text = str(visible_project).strip()
        terminal_slot = re.search('REDACTED_105', project_text, re.IGNORECASE)
        missing_terminal_slot = bool(allow_missing_terminal_i and terminal_slot and (visible_text in {project_text[:-1], project_text[:-2]}))
        return _project_result_label_matches(visible_project, project_name) or missing_terminal_slot or (allow_missing_terminal_i and _bounded_cjk_ocr_match(visible_project, project_name, max_substitutions=2))
    for row in screen_rows:
        text = str(row.get('text', '')).strip()
        if not text.startswith('REDACTED_106'):
            continue
        visible_project = text.split('-', 1)[1].strip() if '-' in text else ''
        if matches_visible_project(visible_project):
            title_rows.append(row)
    if not title_rows:
        for anchor in screen_rows:
            anchor_text = str(anchor.get('text', '')).strip()
            anchor_rect = anchor.get('REDACTED_17', [])
            if not anchor_text.startswith('REDACTED_106') or len(anchor_rect) != 4:
                continue
            left, top, right, bottom = map(int, anchor_rect)
            parts = [anchor]
            cursor = right
            adjacent = sorted((row for row in screen_rows if row is not anchor and len(row.get('REDACTED_17', [])) == 4 and (int(row['REDACTED_17'][0]) >= right - 12) and (max(top, int(row['REDACTED_17'][1])) <= min(bottom, int(row['REDACTED_17'][3])))), key=lambda row: int(row['REDACTED_17'][0]))
            for row in adjacent:
                row_left, row_top, row_right, row_bottom = map(int, row['REDACTED_17'])
                if row_left - cursor > 16:
                    break
                parts.append(row)
                cursor = max(cursor, row_right)
            combined = ''.join((str(part.get('text', '')).strip() for part in parts))
            visible_project = combined.split('-', 1)[1].strip()
            if len(parts) > 1 and matches_visible_project(visible_project):
                merged = copy.deepcopy(anchor)
                merged['text'] = combined
                merged['REDACTED_17'] = [min((int(part['REDACTED_17'][0]) for part in parts)), min((int(part['REDACTED_17'][1]) for part in parts)), max((int(part['REDACTED_17'][2]) for part in parts)), max((int(part['REDACTED_17'][3]) for part in parts))]
                title_rows.append(merged)
    return title_rows[0] if len(title_rows) == 1 else None

def _cancel_bound_unsubmitted_export_settings(rect, rows, project_name, expected_draft, evidence_path, *, expected_hwnd):
    strict_title = _visible_export_dialog_title(rows, project_name)
    bound_title = strict_title or _visible_export_dialog_title(rows, project_name, allow_missing_terminal_i=True)
    failure = _export_failure_dialog_rows(rows)
    failure_owner_bound = False
    if bound_title is None and failure['visible']:
        owner = _native_owner_window(int(expected_hwnd))
        native_title = str(owner.get('title', ''))
        failure_owner_bound = owner.get('visible') and owner.get('process') == 'jianyingpro.exe' and native_title.startswith('REDACTED_106') and _project_result_label_matches(native_title.split('-', 1)[1], project_name)
    if bound_title is None and (not failure_owner_bound):
        return rows
    if not _jianying_draft_lock_proof(expected_draft).get('matched'):
        raise RuntimeError('REDACTED_107')
    if failure['visible']:
        if len(failure['cancel_rows']) != 1:
            raise RuntimeError('REDACTED_108')
        left, top, right, bottom = failure['cancel_rows'][0]['REDACTED_17']
        cancel_point = point(rect, round((left + right) / 2), round((top + bottom) / 2))
        action_hwnd = int(expected_hwnd)
        user32 = _native_click_user32()
        hit = user32.WindowFromPoint(ctypes.wintypes.POINT(*cancel_point))
        hit_root = int(user32.GetAncestor(hit, 2) or 0)
        if hit_root != action_hwnd:
            owner = _native_owner_window(action_hwnd)
            dialog = _native_owner_window(hit_root)
            if not dialog.get('visible') or dialog.get('process') != 'jianyingpro.exe' or dialog.get('pid') != owner.get('pid') or (int(user32.GetWindow(hit_root, 4) or 0) != action_hwnd):
                raise RuntimeError('REDACTED_109')
            if int(user32.GetForegroundWindow() or 0) not in {0, action_hwnd, hit_root}:
                raise RuntimeError('REDACTED_110')
            user32.BringWindowToTop(hit_root)
            user32.SetForegroundWindow(hit_root)
            action_hwnd = hit_root
        _native_screen_click(*cancel_point, expected_hwnd=action_hwnd)
        failure_evidence = Path(evidence_path).with_name('export_failure_cancelled.png')
        capture_owner = _native_owner_window(int(expected_hwnd))
        _window, rect = get_window(preferred_export_hwnd=int(expected_hwnd) if str(capture_owner.get('title', '')).startswith('REDACTED_106') else None)
        ImageGrab.grab(bbox=(int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)), all_screens=True).save(failure_evidence)
        rows = _ocr_rows(failure_evidence)
        if _export_failure_dialog_rows(rows)['visible']:
            raise RuntimeError('REDACTED_111')
        if _visible_export_dialog_title(rows, project_name, allow_missing_terminal_i=True) is None:
            if _visible_surface_from_rows(rows) != 'edit':
                raise RuntimeError('REDACTED_112')
            return rows
    height = int(rect.bottom - rect.top)
    cancel_rows = [row for row in rows if _normalize_text(row.get('text', '')) == 'REDACTED_104' and float(row.get('confidence', 0)) >= 0.8 and ((row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 >= height * 0.6)]
    if len(cancel_rows) != 1:
        raise RuntimeError('REDACTED_113')
    action_hwnd = int(expected_hwnd)
    export_hwnd = _completion_export_hwnd(_normalize_text(f'REDACTED_106{project_name}'))
    if export_hwnd is not None:
        editor_owner = _native_owner_window(action_hwnd)
        export_owner = _native_owner_window(export_hwnd)
        visible_project = str(export_owner.get('title', '')).split('-', 1)[-1]
        if export_owner.get('process') != 'jianyingpro.exe' or export_owner.get('pid') != editor_owner.get('pid') or (not _project_result_label_matches(visible_project, project_name)):
            raise RuntimeError('REDACTED_114')
        get_window(preferred_export_hwnd=export_hwnd)
        rebound_export = _native_owner_window(export_hwnd)
        if any((rebound_export.get(key) != export_owner.get(key) for key in ('pid', 'process', 'title', 'class', 'REDACTED_17'))):
            raise RuntimeError('REDACTED_115')
        action_hwnd = int(export_hwnd)
    left, top, right, bottom = cancel_rows[0]['REDACTED_17']
    _native_screen_click(*point(rect, round((left + right) / 2), round((top + bottom) / 2)), expected_hwnd=action_hwnd)
    evidence = Path(evidence_path).with_name('export_settings_cancelled.png')
    for _attempt in range(20):
        time.sleep(0.1)
        screenshot(rect, evidence)
        current = _ocr_rows(evidence)
        if _visible_export_dialog_title(current, project_name, allow_missing_terminal_i=True) is None:
            if _visible_surface_from_rows(current) != 'edit':
                raise RuntimeError('REDACTED_116')
            return current
    raise RuntimeError('REDACTED_117')

def _export_dialog_control_points(rect, *, top_level: bool) -> dict[str, tuple[int, int]]:
    if not top_level:
        return {'title': point(rect, 1183, 264), 'folder': point(rect, 1265, 309)}
    width = int(rect.right - rect.left)
    height = int(rect.bottom - rect.top)
    return {'title': (int(rect.left + round(width * 0.835)), int(rect.top + round(height * 0.15))), 'folder': (int(rect.left + round(width * 0.963)), int(rect.top + round(height * 0.203)))}

class ExportSettingsNotOpen(RuntimeError):
    pass

def _editor_export_point(rect, rows, project, *, exact_draft_bound=False):
    width, height = (rect.right - rect.left, rect.bottom - rect.top)
    expected = str(project or '').strip()
    terminal = re.fullmatch('REDACTED_118', expected, re.IGNORECASE)
    package_only_title = False
    parameter_title = False
    if exact_draft_bound and expected:
        labels = [row for row in rows if _normalize_text(row.get('text', '')) == 'REDACTED_119' and row['REDACTED_17'][0] >= width * 0.55 and (row['REDACTED_17'][3] <= height * 0.35)]
        names = [row for row in rows if _normalize_text(row.get('text', '')) == _normalize_text(expected) and row['REDACTED_17'][0] >= width * 0.55 and (row['REDACTED_17'][3] <= height * 0.35)]
        if exact_draft_bound and len(labels) == 1 and re.fullmatch('REDACTED_120', expected):
            line = labels[0]['REDACTED_17']
            names = [r for r in names if max(line[1], r['REDACTED_17'][1]) < min(line[3], r['REDACTED_17'][3])]
        if len(labels) == len(names) == 1:
            label, name = (labels[0]['REDACTED_17'], names[0]['REDACTED_17'])
            parameter_title = name[0] > label[2] and max(label[1], name[1]) < min(label[3], name[3])
    if exact_draft_bound and terminal:
        prefix = _normalize_text(terminal.group(1))
        package_rows = [row for row in rows if (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 <= height * 0.1 and _normalize_text(row.get('text', '')) == prefix]
        package_only_title = len(package_rows) == 1
    if _visible_surface_from_rows(rows) != 'edit' or not (_screen_has_bound_draft_title(rows, project, height) or package_only_title or parameter_title):
        raise RuntimeError('REDACTED_121')
    buttons = [row for row in rows if re.fullmatch('REDACTED_122', _normalize_text(row.get('text', ''))) and row['REDACTED_17'][0] >= width * 0.65 and (0 <= row['REDACTED_17'][1] < row['REDACTED_17'][3] <= height * 0.1)]
    if len(buttons) != 1:
        raise RuntimeError('REDACTED_123')
    left, top, right, bottom = buttons[0]['REDACTED_17']
    return (round(rect.left + (left + right) / 2), round(rect.top + (top + bottom) / 2))

def _open_registered_export_settings(contract, output_dir):
    evidence = {'project': contract['project'], 'clicked': False}
    started = time.monotonic()
    try:
        if not _jianying_draft_lock_proof(contract['draft']).get('matched'):
            raise RuntimeError('REDACTED_124')
        _, rect = get_window()
        hwnd = int(ctypes.windll.user32.GetForegroundWindow())
        picture = output_dir / 'export_editor_before_click.png'
        ImageGrab.grab(bbox=tuple(rect), all_screens=True).save(picture)
        rows = _ocr_rows(picture)
        width, height = (rect.right - rect.left, rect.bottom - rect.top)
        if _visible_surface_from_rows(rows) == 'edit' and (not _screen_has_bound_draft_title(rows, contract['project'], height)):
            header = _ocr_rows(picture, crop_rect=(round(width * 0.25), 0, round(width * 0.75), round(height * 0.08)), scale=3.0)
            exact = [row for row in header if _normalize_text(row.get('text', '')) == _normalize_text(contract['project']) and (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 <= height * 0.08]
            evidence['focused_editor_title'] = {'rows': header, 'exact_match': len(exact) == 1, 'source': 'same_editor_capture', 'scale': 3.0}
            if len(exact) == 1:
                rows = [*rows, exact[0]]
            elif re.fullmatch('REDACTED_120', contract['project']):
                bounds = (int(width * 0.66), int(height * 0.072), width, int(height * 0.125))
                fields = _ocr_rows(picture, crop_rect=bounds, scale=3.0)
                for field in fields:
                    if field['text'].rstrip('REDACTED_125') == 'REDACTED_119':
                        field['text'] = 'REDACTED_119'
                evidence['focused_draft_parameters'] = fields
                if all((any((_normalize_text(row['text']) == _normalize_text(key) for row in fields)) for key in ('REDACTED_119', contract['project']))):
                    rows = [r for r in rows if not (bounds[0] <= r['REDACTED_17'][0] and bounds[1] <= sum(r['REDACTED_17'][1::2]) / 2 <= bounds[3])] + fields
        full_export = [row for row in rows if re.fullmatch('REDACTED_122', _normalize_text(row.get('text', ''))) and row['REDACTED_17'][0] >= width * 0.65 and (0 <= row['REDACTED_17'][1] < row['REDACTED_17'][3] <= height * 0.1)]
        if not full_export:
            header_actions = _ocr_rows(picture, crop_rect=(round(width * 0.8), 0, width, round(height * 0.1)), scale=3.0)
            export_rows = [row for row in header_actions if _normalize_text(row.get('text', '')) == 'REDACTED_126' and row['REDACTED_17'][0] >= width * 0.65 and (0 <= row['REDACTED_17'][1] < row['REDACTED_17'][3] <= height * 0.1)]
            evidence['focused_export_button'] = {'rows': header_actions, 'exact_match': len(export_rows) == 1, 'source': 'same_editor_capture', 'scale': 3.0}
            if len(export_rows) == 1:
                rows = [*rows, export_rows[0]]
        x, y = _editor_export_point(rect, rows, contract['project'], exact_draft_bound=True)
        _, active_rect = get_window()
        if int(ctypes.windll.user32.GetForegroundWindow()) != hwnd or active_rect != rect:
            raise RuntimeError('REDACTED_127')
        if not _jianying_draft_lock_proof(contract['draft']).get('matched'):
            raise RuntimeError('REDACTED_128')
        evidence.update(editor_hwnd=hwnd, editor_rect=list(rect), button=[x, y], editor_picture=str(picture))
        _native_screen_click(x, y, expected_hwnd=hwnd)
        evidence['clicked'] = True
        deadline = time.monotonic() + MAX_UI_ACQUIRE_SECONDS
        while True:
            check_jianying_producer_deadline()
            try:
                result = _read_export_settings(contract['project'], output_dir / 'export_dialog_opened.png', expected_draft=contract['draft'])
                evidence['settings_bound'] = True
                return result
            except ExportSettingsNotOpen:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.2)
    except Exception as exc:
        evidence['error'] = str(exc)
        raise
    finally:
        evidence['elapsed_seconds'] = round(time.monotonic() - started, 3)
        (output_dir / 'export_open_action.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')

def _read_export_settings(project, evidence_path, *, expected_draft=None):
    export_window = auto.WindowControl(searchDepth=2, Name=f'REDACTED_106{project}')
    top_level = export_window.Exists(0.5)
    if top_level:
        export_hwnd = int(export_window.NativeWindowHandle or 0)
        if not export_hwnd:
            raise RuntimeError('REDACTED_129')
        original_owner = _native_owner_window(export_hwnd)
        _, rect = get_window(preferred_export_hwnd=export_hwnd)
    else:
        _, rect = get_window()
    for replacement_attempt in range(3 if top_level else 1):
        time.sleep(0.25)
        auto.MoveTo(max(0, int(rect.left) - 24), max(0, int(rect.top) - 24), 0)
        ImageGrab.grab(bbox=(int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)), all_screens=True).save(evidence_path)
        rows = _export_button_contrast_rows(evidence_path, _ocr_rows(evidence_path))
        exact_draft_bound = False
        if expected_draft is not None:
            exact_draft_bound = _jianying_draft_lock_proof(expected_draft).get('matched') is True
            if not exact_draft_bound:
                raise RuntimeError('REDACTED_130')
        if _visible_export_dialog_title(rows, project, allow_missing_terminal_i=exact_draft_bound) is None:
            raise ExportSettingsNotOpen(f'REDACTED_131{evidence_path}')
        _export_confirm_point(rect, rows)
        try:
            _, active_rect = get_window(preferred_export_hwnd=export_hwnd if top_level else None)
        except RuntimeError as exc:
            if not top_level or expected_draft is None or 'REDACTED_132' not in str(exc) or (replacement_attempt >= 2):
                raise
            _editors, _homes, _restorable, exports = _visible_jianying_native_windows()
            if len(exports) != 1 or int(exports[0]) == int(export_hwnd):
                raise RuntimeError('REDACTED_133') from exc
            replacement_hwnd = int(exports[0])
            replacement_owner = _native_owner_window(replacement_hwnd)
            if any((replacement_owner.get(key) != original_owner.get(key) for key in ('pid', 'process', 'title', 'class', 'REDACTED_17'))):
                raise RuntimeError('REDACTED_134') from exc
            if not _jianying_draft_lock_proof(expected_draft).get('matched'):
                raise RuntimeError('REDACTED_135') from exc
            export_hwnd = replacement_hwnd
            _, rect = get_window(preferred_export_hwnd=export_hwnd)
            continue
        if active_rect != rect:
            raise RuntimeError('REDACTED_136')
        return (rect, top_level, rows)
    raise RuntimeError('REDACTED_137')

def _export_button_contrast_rows(image_path, rows):
    cancels = [row for row in rows if str(row.get('text', '')).strip() == 'REDACTED_104']
    if len(cancels) != 1:
        return rows
    cancel = cancels[0]
    left, top, right, bottom = cancel['REDACTED_17']
    labels = {'REDACTED_138', 'REDACTED_126', 'REDACTED_139'}

    def same_row(row):
        return max(top, row['REDACTED_17'][1]) <= min(bottom, row['REDACTED_17'][3])
    if any((_normalize_text(row.get('text', '')) in labels and same_row(row) for row in rows)):
        return rows
    action_rows = [row for row in _ocr_rows(image_path, threshold=160) if _normalize_text(row.get('text', '')) in labels and same_row(row)]
    return [*rows, *action_rows]

def _export_confirm_point(rect, rows):
    cancels = [row for row in rows if str(row.get('text', '')).strip() == 'REDACTED_104']
    actions = []
    for row in rows:
        action = _normalize_text(row.get('text', ''))
        if action not in {'REDACTED_138', 'REDACTED_126', 'REDACTED_139'}:
            continue
        left, top, right, bottom = row['REDACTED_17']
        for cancel in cancels:
            _, cancel_top, _, cancel_bottom = cancel['REDACTED_17']
            if max(top, cancel_top) <= min(bottom, cancel_bottom):
                if action == 'REDACTED_139':
                    raise RuntimeError('REDACTED_140')
                actions.append((round(rect.left + (left + right) / 2), round(rect.top + (top + bottom) / 2)))
                break
    if len(actions) != 1:
        raise RuntimeError('REDACTED_141')
    return actions[0]

def _prepare_export_parameters(contract, output_dir, *, open_from_editor=False):
    import winreg
    evidence_path = output_dir / 'export_parameters.json'
    evidence = {'project': contract['project'], 'expected_export': contract['expected_export']}
    native_finish_saved = contract.get('native_finish_saved_evidence')
    if isinstance(native_finish_saved, dict):
        evidence['native_finish_saved_evidence'] = dict(native_finish_saved)
    try:
        if open_from_editor:
            rect, top_level, _ = _open_registered_export_settings(contract, output_dir)
        else:
            rect, top_level, _ = _read_export_settings(contract['project'], output_dir / 'export_dialog_opened.png', expected_draft=contract['draft'])
        rect, top_level, committed_folder = _commit_export_folder_with_retry(contract, output_dir, rect, top_level)
        evidence['committed_folder'] = committed_folder
        time.sleep(0.8)
        rect, top_level, _ = _read_export_settings(contract['project'], output_dir / 'export_folder_committed.png', expected_draft=contract['draft'])
        points = _export_dialog_control_points(rect, top_level=top_level)
        evidence['title_readback'] = _paste_and_verify_focused_text(contract['title'], points['title'])
        rect, top_level, rows = _read_export_settings(contract['project'], output_dir / 'export_parameters_ready.png', expected_draft=contract['draft'])
        evidence['settings_rows'] = rows
        evidence['dialog_is_top_level'] = top_level
        confirm = _export_confirm_point(rect, rows)
        evidence['confirm_point'] = list(confirm)
        preferences = {}
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'REDACTED_142') as key:
                for name in ('ExportPath', 'REDACTED_143', 'Format', 'FrameRate', 'Resolution'):
                    try:
                        preferences[name] = winreg.QueryValueEx(key, name)[0]
                    except OSError:
                        continue
        except OSError as exc:
            evidence['preferences_unavailable'] = str(exc)
        evidence['persisted_preferences'] = preferences
        if Path(contract['expected_export']).exists():
            raise RuntimeError(f"REDACTED_144{contract['expected_export']}")
        return (rect, confirm, evidence)
    except Exception as exc:
        evidence['error'] = str(exc)
        raise
    finally:
        evidence_path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')

def _commit_export_folder_with_retry(contract, output_dir, rect, top_level):
    for attempt in range(2):
        rect, top_level, rows = _read_export_settings(contract['project'], output_dir / f'export_folder_before_click_{attempt}REDACTED_145', expected_draft=contract['draft'])
        hwnd = int(ctypes.windll.user32.GetForegroundWindow())
        points = _export_dialog_control_points(rect, top_level=top_level)
        labels = [row for row in rows if _normalize_text(row.get('text', '')) == 'REDACTED_146']
        if not labels:
            labels = [row for row in rows if re.match('REDACTED_147', str(row.get('text', '')).strip()) and row['REDACTED_17'][0] > (rect.right - rect.left) * 0.5 and (row['REDACTED_17'][3] < (rect.bottom - rect.top) * 0.35)]
        if len(labels) != 1:
            raise RuntimeError('REDACTED_148')
        folder_y = round(rect.top + (labels[0]['REDACTED_17'][1] + labels[0]['REDACTED_17'][3]) / 2)
        folder_x = round(rect.left + (rect.right - rect.left) * 0.95) if top_level else points['folder'][0]
        _native_screen_click(folder_x, folder_y, expected_hwnd=hwnd)
        time.sleep(0.6)
        try:
            committed = _commit_native_folder_picker(contract['folder'])
            return (rect, top_level, committed)
        except RuntimeError as exc:
            if 'REDACTED_149' not in str(exc) or attempt == 1:
                raise
            time.sleep(0.5)
            rect, top_level, _ = _read_export_settings(contract['project'], output_dir / 'export_folder_picker_retry.png', expected_draft=contract['draft'])
    raise RuntimeError('REDACTED_150')

def _classify_surface_classes(class_names):
    names = [str(name or '') for name in class_names]
    if any((name.startswith('REDACTED_151') for name in names)):
        return 'export'
    if any((name.startswith('REDACTED_6') for name in names)):
        return 'home'
    if any((name.startswith('REDACTED_5') for name in names)):
        return 'edit'
    return 'closed'

def _jianying_owned_controls():
    handles = []
    callback = ctypes.WINFUNCTYPE(ctypes.wintypes.BOOL, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)

    @callback
    def visit(hwnd, _):
        if ctypes.windll.user32.IsWindowVisible(hwnd):
            cls = ctypes.create_unicode_buffer(256)
            ctypes.windll.user32.GetClassNameW(hwnd, cls, len(cls))
            if cls.value.startswith(('Qt', 'REDACTED_6', 'REDACTED_5', 'REDACTED_151', 'REDACTED_152')):
                pid = ctypes.wintypes.DWORD()
                ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if _process_image_name(pid.value) == 'jianyingpro.exe':
                    handles.append(hwnd)
        return True
    if not ctypes.windll.user32.EnumWindows(visit, 0):
        raise OSError('REDACTED_153')
    for hwnd in handles:
        control = auto.ControlFromHandle(hwnd)
        if control is not None:
            yield control

def _surface_name():
    check_jianying_producer_deadline()
    if os.name == 'nt':
        try:
            names = [str(c.ClassName or '') for c in _jianying_owned_controls()]
        except (OSError, COMError, RuntimeError, AttributeError):
            return 'unavailable'
        surface = _classify_surface_classes(names)
        if surface == 'closed' and any(_visible_jianying_native_windows()):
            return 'unavailable'
        return surface
    controls = None
    for attempt in range(3):
        try:
            root = auto.GetRootControl()
            controls = list(auto.WalkControl(root, maxDepth=2))
            break
        except (OSError, COMError):
            if attempt < 2:
                time.sleep(0.25)
    if controls is None:
        return 'unavailable'
    class_names = 'REDACTED'
    for control, depth in controls:
        try:
            class_names.append(control.ClassName or '')
        except (OSError, COMError):
            continue
    return _classify_surface_classes(class_names)

def _wait_surface(expected, timeout=30.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _surface_name() == expected:
            return
        time.sleep(0.25)
    raise RuntimeError(f'REDACTED_154{expected}')

def _cancel_export_quit_confirmation(rect, rows, hwnd):
    if not any(('REDACTED_155' in _normalize_text(row.get('text', '')) for row in rows)):
        return False
    buttons = [row for row in rows if _normalize_text(row.get('text', '')) == 'REDACTED_156' and row.get('confidence', 0) >= 0.8]
    if len(buttons) != 1:
        raise RuntimeError('REDACTED_157')
    left, top, right, bottom = buttons[0]['REDACTED_17']
    _native_screen_click(int(rect.left + (left + right) / 2), int(rect.top + (top + bottom) / 2), expected_hwnd=hwnd)
    return True

def _close_idle_home(draft_path, evidence_path, timeout):
    window, rect = get_window()
    evidence_path = Path(evidence_path)
    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    screenshot(rect, evidence_path)
    rows = _ocr_rows(evidence_path)
    if _cancel_export_quit_confirmation(rect, rows, int(window.NativeWindowHandle)):
        raise RuntimeError('REDACTED_158')
    _assert_no_project_open_blocker(rows)
    if _visible_surface_from_rows(rows) != 'home':
        raise RuntimeError(f'REDACTED_159{evidence_path}')
    if _jianying_draft_lock_proof(draft_path)['open_draft_locks']:
        raise RuntimeError('REDACTED_160')
    get_window()
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    if not ctypes.windll.user32.PostMessageW(hwnd, 16, 0, 0):
        raise RuntimeError('REDACTED_161')
    time.sleep(0.25)
    if int(ctypes.windll.user32.GetForegroundWindow() or 0) == int(hwnd):
        response_path = evidence_path.with_name(evidence_path.stem + '-close-response.png')
        ImageGrab.grab(bbox=(int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)), all_screens=True).save(response_path)
        if _cancel_export_quit_confirmation(rect, _ocr_rows(response_path), int(hwnd)):
            raise RuntimeError('REDACTED_158')
    close_deadline = time.monotonic() + timeout
    while time.monotonic() < close_deadline:
        if _surface_name() == 'closed':
            break
        if _jianying_draft_lock_proof(draft_path)['open_draft_locks']:
            raise RuntimeError('REDACTED_162')
        time.sleep(0.5)
    else:
        raise RuntimeError('REDACTED_163')

def _restart_home_for_draft_index_refresh(draft_path, evidence_path, timeout):
    _close_idle_home(draft_path, evidence_path, timeout)
    window_rect = _ensure_jianying_window(timeout=timeout)
    _wait_surface('home', timeout=timeout)
    return window_rect

def _wait_for_stable_file(path, timeout=30.0, poll_interval=1.0, stable_rounds=3, native_completion_probe=None):
    path = Path(path)
    if timeout <= 0:
        raise ValueError('REDACTED_164')
    if poll_interval <= 0:
        raise ValueError('REDACTED_165')
    if stable_rounds < 2:
        raise ValueError('REDACTED_166')
    started_at = time.monotonic()
    deadline = started_at + timeout
    last_size = None
    stable_count = 0
    first_seen_at = None
    next_completion_probe = started_at + 10.0
    while time.monotonic() < deadline:
        if path.is_file():
            size = path.stat().st_size
            if size > 0:
                if first_seen_at is None:
                    first_seen_at = time.monotonic()
                stable_count = stable_count + 1 if size == last_size else 1
                last_size = size
                if stable_count >= stable_rounds:
                    now = time.monotonic()
                    return {'file_size': size, 'first_seen_seconds': round(first_seen_at - started_at, 3), 'stable_seconds': round(now - started_at, 3), 'stable_rounds': stable_count}
        elif native_completion_probe is not None and time.monotonic() >= next_completion_probe:
            next_completion_probe = time.monotonic() + 10.0
            if native_completion_probe():
                raise RuntimeError('REDACTED_167')
        time.sleep(min(poll_interval, max(0.01, deadline - time.monotonic())))
    raise RuntimeError(f'REDACTED_168{path}REDACTED_169{timeout}REDACTED_170{last_size}')

def _native_export_staging_candidates(contract, attempt_started_at):
    expected = Path(contract['expected_export']).resolve()
    drive_root = Path(expected.anchor)
    candidates = []
    names = {f"{contract['project']}REDACTED_171", expected.name}
    for directory in drive_root.glob('REDACTED_172'):
        match = re.fullmatch('REDACTED_173', directory.name)
        if not match or int(match.group(1)) < int(attempt_started_at):
            continue
        if directory.is_symlink() or directory.is_junction() or directory.resolve().parent != drive_root:
            continue
        for name in sorted(names):
            candidate = directory / name
            if not candidate.is_file() or candidate.is_symlink():
                continue
            stat = candidate.stat()
            if stat.st_mtime < attempt_started_at:
                continue
            candidates.append({'path': str(candidate), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'staging_timestamp': int(match.group(1))})
    project_named = expected.parent / f"{contract['project']}REDACTED_171"
    if project_named != expected and project_named.is_file() and (not project_named.is_symlink()):
        stat = project_named.stat()
        if stat.st_mtime >= attempt_started_at:
            candidates.append({'path': str(project_named), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'staging_timestamp': None})
    named_directory = expected.parent / expected.stem
    nested = named_directory / expected.name
    if not named_directory.is_symlink() and (not named_directory.is_junction()) and nested.is_file() and (not nested.is_symlink()):
        stat = nested.stat()
        if stat.st_mtime >= attempt_started_at:
            candidates.append({'path': str(nested), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'staging_timestamp': None})
    return candidates

def _retired_export_attempt_evidence(contract, parameters, started, ended):
    expected = Path(contract['expected_export']).resolve()
    if expected.exists() or _jianying_draft_is_open(contract['draft']) is not False:
        return None
    if parameters.get('project') != contract['project'] or Path(str(parameters.get('expected_export', ''))).resolve() != expected or parameters.get('submission', {}).get('submitted') is not True or (Path(parameters.get('committed_folder', '')).resolve() != expected.parent) or (parameters.get('title_readback', {}).get('value') != contract['title']):
        return None
    active = guard_package(contract['package'], 'render')
    project = active.get('evidence', {}).get('jianying_projects', {}).get(contract['slot'], {})
    if project.get('path') != contract['draft'] or project.get('name') != contract['project'] or project.get('transaction', {}).get('path') != contract['registered_transaction']:
        return None
    _verified_native_finish(active, contract['slot'], verified_project=project)
    retired_attempt = parameters.get('retired_export_attempt', {})
    replacement_value = retired_attempt.get('replacement_transaction')
    if replacement_value:
        replacement = Path(str(replacement_value)).resolve()
        history_value = str(contract.get('transaction_history', '')).strip()
        manifest_path = replacement / 'manifest.json'
        history_root = Path(history_value).resolve() if history_value else None
        if history_root is not None and replacement.parent.parent == history_root and (replacement.parent.name == Path(contract['draft']).resolve().name) and manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
            replacement_parameters_value = str(manifest.get('export_parameters_path', '')).strip()
            replacement_parameters = Path(replacement_parameters_value)
            same_replacement = manifest.get('external_edit') is True and manifest.get('label') == 'REDACTED_174' and (Path(str(manifest.get('draft_dir', ''))).resolve() == Path(contract['draft']).resolve()) and isinstance(manifest.get('before_tree'), dict) and bool(replacement_parameters_value) and (not replacement_parameters.is_file())
            if same_replacement and manifest.get('status') == 'external_edit_prepared':
                return {**retired_attempt, 'reason': 'resume_existing_unsubmitted_replacement_transaction', 'replacement_transaction': str(replacement)}
            if same_replacement and manifest.get('status') == 'rolled_back' and (manifest.get('after') is None) and (manifest.get('after_tree') is None) and (manifest.get('error') is None) and (manifest.get('rollback_tree') == manifest.get('before_tree')):
                retry = dict(retired_attempt)
                retry.pop('replacement_transaction', None)
                retry.update({'reason': 'replace_rolled_back_unsubmitted_replacement_transaction', 'superseded_replacement_transaction': str(replacement)})
                return retry
        raise RuntimeError('REDACTED_175')
    matches = []
    for retirement in active.get('evidence', {}).get('retired_exports', []):
        if datetime.fromisoformat(retirement['at']).timestamp() < ended:
            continue
        for item in retirement.get('files', []):
            if item.get('slot') != contract['slot'] or Path(str(item.get('from', ''))).resolve() != expected or (not started <= int(item.get('modified_ns', 0)) / 1000000000.0 <= ended):
                continue
            archived = Path(str(item.get('to', ''))).resolve()
            if not archived.is_relative_to(Path(active['root']).resolve() / 'QA' / 'REDACTED_176'):
                continue
            if archived.is_file():
                stat = archived.stat()
                if (stat.st_size, stat.st_mtime_ns) == (item.get('bytes'), item.get('modified_ns')):
                    matches.append({'retired_at': retirement['at'], 'file': item})
    if len(matches) != 1:
        return None
    return {'reason': 'exact_prior_output_legally_retired_and_no_staging_remains', 'transaction': contract['registered_transaction'], **matches[0]}

def _aborted_export_attempt_evidence(contract, parameters, parameters_path, manifest, started, ended):
    expected = Path(contract['expected_export']).resolve()
    submission = parameters.get('submission', {})
    try:
        submitted = datetime.fromisoformat(str(submission.get('submitted_at', ''))).timestamp()
    except ValueError:
        return None
    if expected.exists() or _jianying_draft_is_open(contract['draft']) is not False or parameters.get('project') != contract['project'] or (Path(str(parameters.get('expected_export', ''))).resolve() != expected) or (submission.get('submitted') is not True) or (not started <= submitted <= ended) or (parameters.get('completion_visible') is not False) or (Path(parameters.get('committed_folder', '')).resolve() != expected.parent) or (parameters.get('title_readback', {}).get('value') != contract['title']):
        return None
    active = guard_package(contract['package'], 'render')
    project = active.get('evidence', {}).get('jianying_projects', {}).get(contract['slot'], {})
    if project.get('path') != contract['draft'] or project.get('name') != contract['project'] or project.get('transaction', {}).get('path') != contract['registered_transaction']:
        return None
    _verified_native_finish(active, contract['slot'], verified_project=project)
    terminal_evidence = parameters_path.parent.parent / 'export_wait.png'
    if terminal_evidence.is_file() and submitted <= terminal_evidence.stat().st_mtime <= ended:
        failure = _export_failure_dialog_rows(_ocr_rows(terminal_evidence))
        if failure['visible']:
            return {'reason': 'submitted_export_failed_and_session_closed_without_output', 'transaction': contract['registered_transaction'], 'failure_evidence': str(terminal_evidence), 'native_error': failure['headline'], 'native_error_details': failure['details'], 'submitted_at': submission['submitted_at'], 'committed_at': manifest['committed_at']}
    home_candidates = sorted(parameters_path.parent.parent.glob('REDACTED_177'), key=lambda path: path.stat().st_mtime_ns)
    home_scan = home_candidates if time.time() - ended >= MAX_FOREGROUND_EXPORT_SECONDS and parameters.get('native_staging_candidates') in (None, []) else []
    for evidence in reversed(home_scan):
        if not submitted <= evidence.stat().st_mtime <= ended:
            continue
        rows = _ocr_rows(evidence)
        normalized = [_normalize_text(row['text']) for row in rows]
        returned_home = 'REDACTED_93' in normalized and any((text in {'REDACTED_57', 'REDACTED_178', 'REDACTED_90'} for text in normalized)) and (time.time() - ended >= MAX_FOREGROUND_EXPORT_SECONDS) and (parameters.get('native_staging_candidates') in (None, [])) and (not any(('REDACTED_179' in text for text in normalized))) and (not any(('REDACTED_180' in text for text in normalized))) and (not _export_completion_modal_rows(rows)['visible'])
        if returned_home:
            return {'reason': 'submitted_editor_session_closed_to_home_without_output', 'transaction': contract['registered_transaction'], 'home_evidence': str(evidence), 'submitted_at': submission['submitted_at'], 'committed_at': manifest['committed_at']}
    disk_blocker_candidates = [parameters_path.parent / 'native_completion.png', parameters_path.parent / 'export_parameters_ready.png', parameters_path.parent / 'export_queue_prompt.png', *home_candidates, parameters_path.parent.parent / 'export_wait.png']
    for evidence in reversed(disk_blocker_candidates):
        if not evidence.is_file() or not submitted <= evidence.stat().st_mtime <= ended:
            continue
        rows = _ocr_rows(evidence)
        normalized = [_normalize_text(row['text']) for row in rows]
        if any((marker in text for text in normalized for marker in ('REDACTED_181', 'REDACTED_182'))) and (not _export_completion_modal_rows(rows)['visible']):
            return {'reason': 'submitted_editor_session_closed_after_disk_space_blocker_without_output', 'transaction': contract['registered_transaction'], 'disk_space_evidence': str(evidence), 'REDACTED_183': parameters.get('native_staging_candidates', []), 'submitted_at': submission['submitted_at'], 'committed_at': manifest['committed_at']}
    return None

def _matches_staging_title(contract, rows, parameters, candidates):
    texts = [_normalize_text(row['text']) for row in rows]
    title = _normalize_text('REDACTED_126' + contract['project'])
    if title in texts:
        return True
    panels = _export_completion_modal_rows(rows).get('panels', [])
    return bool(len(panels) == 1 and _normalize_text(panels[0]['title']['text']).replace('o', '0') == title.replace('o', '0') and (_normalize_text(contract['draft']) in texts) and (parameters.get('completion_visible') is True) and (parameters.get('native_staging_candidates') == candidates) and (len(candidates) == 1) and (Path(candidates[0]['path']).name == Path(contract['expected_export']).name))

def _native_staging_recovery_evidence(contract, duration_tolerance):
    transaction = Path(contract['registered_transaction'])
    manifest_path = transaction / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    if not is_export_autosave_transaction(manifest, contract.get('slot', '')):
        return None
    if manifest.get('status') != 'committed' or manifest.get('draft_dir') != contract['draft']:
        raise RuntimeError('REDACTED_184')
    parameters_path = Path(str(manifest.get('export_parameters_path', '')))
    if not parameters_path.is_file():
        return None
    parameters = json.loads(parameters_path.read_text(encoding='utf-8-sig'))
    submission = parameters.get('submission')
    if parameters.get('error') and (not (isinstance(submission, dict) and submission.get('submitted') is True)):
        return None
    started = datetime.fromisoformat(manifest['created_at']).timestamp()
    ended = datetime.fromisoformat(manifest['committed_at']).timestamp()
    all_candidates = _native_export_staging_candidates(contract, started)
    candidates = [row for row in all_candidates if row['modified_ns'] / 1000000000.0 <= ended and (row.get('staging_timestamp') is None or int(row['staging_timestamp']) <= ended)]
    ui_evidence_candidates = [transaction / 'export_completion_before_close.png', parameters_path.parent / 'native_completion.png', parameters_path.parent / 'export_queue_prompt.png']
    completion, rows = (ui_evidence_candidates[0], [])
    completed = deferred_by_busy_task = False
    for candidate in ui_evidence_candidates:
        if not candidate.is_file() or not started <= candidate.stat().st_mtime <= ended:
            continue
        observed = _ocr_rows(candidate)
        normalized = [_normalize_text(row['text']) for row in observed]
        if not _matches_staging_title(contract, observed, parameters, candidates):
            continue
        is_complete = _export_completion_modal_rows(observed)['visible']
        is_queued = isinstance(submission, dict) and submission.get('submitted') is True and any(('REDACTED_179' in text for text in normalized)) and any(('REDACTED_180' in text for text in normalized)) and ('REDACTED_185' in normalized)
        if is_complete or is_queued:
            completion, rows = (candidate, observed)
            completed, deferred_by_busy_task = (is_complete, is_queued)
            break
    if not candidates and (not completed) and (not deferred_by_busy_task):
        if not isinstance(submission, dict) or submission.get('submitted') is not True:
            return None
        retired = _retired_export_attempt_evidence(contract, parameters, started, ended) if not all_candidates else None
        if retired is None and (not all_candidates):
            retired = _aborted_export_attempt_evidence(contract, parameters, parameters_path, manifest, started, ended)
        if retired is not None:
            return {'retired_attempt': retired, 'parameters_path': str(parameters_path)}
        raise RuntimeError('REDACTED_186')
    if not candidates:
        if not _mislocated_exports(contract['expected_export']):
            retired = _retired_export_attempt_evidence(contract, parameters, started, ended)
            if retired is not None:
                return {'retired_attempt': retired, 'parameters_path': str(parameters_path)}
        raise RuntimeError(f'REDACTED_187{transaction}')
    expected = Path(contract['expected_export'])
    if not completion.is_file() or not isinstance(submission, dict) or submission.get('submitted') is not True or (not started <= completion.stat().st_mtime <= ended) or (not (completed or deferred_by_busy_task)) or (not _matches_staging_title(contract, rows, parameters, candidates)) or (parameters.get('project') != contract['project']) or (parameters.get('expected_export') != str(expected)) or (Path(parameters.get('committed_folder', '')).resolve() != expected.parent.resolve()) or (parameters.get('title_readback', {}).get('value') != contract['title']) or (len(candidates) != 1):
        raise RuntimeError(f'REDACTED_188{transaction}REDACTED_189{candidates}')
    candidate = candidates[0]
    source = Path(candidate['path'])
    stable = _wait_for_stable_file(source, timeout=10)
    probe = subprocess.run(['ffprobe', 'REDACTED_190', 'error', 'REDACTED_191', 'REDACTED_192', 'REDACTED_193', 'json', str(source)], capture_output=True, text=True, check=True, timeout=30)
    media = json.loads(probe.stdout)
    videos = [stream for stream in media.get('streams', []) if stream.get('codec_type') == 'video']
    audios = [stream for stream in media.get('streams', []) if stream.get('codec_type') == 'audio']
    project = {'width': contract['width'], 'height': contract['height']} if contract.get('production_type') == 'show_highlights' else json.loads(Path(contract['plan']).read_text(encoding='utf-8-sig'))['project']
    duration = float(media.get('format', {}).get('duration', 0))
    current = source.stat()
    if len(videos) != 1 or not audios or 'mp4' not in media.get('format', {}).get('format_name', '').split(',') or ([videos[0].get('width'), videos[0].get('height')] not in (contract['output_dimensions'] if contract.get('production_type') == 'show_highlights' else [[project['width'], project['height']]])) or (abs(duration - contract['expected_duration']) > duration_tolerance) or ((current.st_size, current.st_mtime_ns) != (candidate['bytes'], candidate['modified_ns'])):
        raise RuntimeError(f'REDACTED_194{source}')
    return {'source': candidate, 'expected_export': str(expected), 'transaction': str(transaction), 'parameters_path': str(parameters_path), 'completion_screenshot': str(completion), 'completion_rows': rows, 'export_ui_evidence': 'native_completion' if completed else 'deferred_by_busy_task', 'actual_duration': duration, 'media': media, 'stable_file': stable}

def _recover_native_staging_export(contract, duration_tolerance):
    proof = _native_staging_recovery_evidence(contract, duration_tolerance)
    if proof is None:
        return None
    if 'retired_attempt' in proof:
        contract['_retired_export_attempt'] = proof
        return None
    if _jianying_draft_is_open(contract['draft']) is not False:
        raise RuntimeError('REDACTED_195')
    source = Path(proof['source']['path'])
    target = Path(contract['expected_export'])
    if target.exists() or os.name != 'nt' or source.resolve(strict=True).anchor != target.parent.resolve(strict=True).anchor or (source.stat().st_dev != target.parent.stat().st_dev):
        raise RuntimeError('REDACTED_196')
    current = source.stat()
    if (current.st_size, current.st_mtime_ns) != (proof['source']['bytes'], proof['source']['modified_ns']):
        raise RuntimeError('REDACTED_197')
    evidence_path = Path(proof['parameters_path'])
    parameters = json.loads(evidence_path.read_text(encoding='utf-8-sig'))
    proof['placement'] = 'verified_before_move'
    parameters['REDACTED_198'] = proof
    temporary = evidence_path.with_suffix('REDACTED_199')
    temporary.write_text(json.dumps(parameters, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temporary, evidence_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    source.rename(target)
    final = target.stat()
    if (final.st_size, final.st_mtime_ns) != (proof['source']['bytes'], proof['source']['modified_ns']):
        raise RuntimeError(f'REDACTED_200{target}')
    proof['placement'] = 'completed'
    proof['completed_at'] = time.time()
    temporary.write_text(json.dumps(parameters, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temporary, evidence_path)
    _emit_progress('REDACTED_201', expected_export=str(target))
    return {'ok': True, 'command': 'REDACTED_202', 'contract': contract, 'expected_export': str(target), 'expected_export_exists': True, 'REDACTED_198': proof, 'stable_file': proof['stable_file'], 'actual_duration': proof['actual_duration'], 'expected_duration': contract['expected_duration'], 'autosave_transaction': contract['registered_transaction'], 'project_reregistered': False, 'rerendered': False}

def _mislocated_exports(expected_export):
    expected = Path(expected_export).resolve()
    package_root = expected.parent.parent.parent
    production_root = package_root.parent
    matches = []
    if not production_root.is_dir():
        return matches
    for sibling in production_root.iterdir():
        if not sibling.is_dir() or sibling.resolve() == package_root:
            continue
        candidate = (sibling / 'REDACTED_203' / 'REDACTED_204' / expected.name).resolve()
        if not candidate.is_file():
            continue
        stat = candidate.stat()
        matches.append({'path': str(candidate), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns})
    return matches

def _stable_mislocated_exports(expected_export, timeout=5.0):
    stable_matches = []
    for candidate in _mislocated_exports(expected_export):
        try:
            _wait_for_stable_file(candidate['path'], timeout=timeout)
        except RuntimeError:
            continue
        path = Path(candidate['path'])
        stat = path.stat()
        stable_matches.append({'path': str(path.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns})
    return stable_matches

def _mislocated_export_error(expected_export, matches):
    details = json.dumps(matches, ensure_ascii=False)
    return RuntimeError(f'REDACTED_205{Path(expected_export).resolve()}REDACTED_206{details}REDACTED_207')

def _plan_export_contract(plan_path, active, *, allow_existing_export=False, stages_already_resolved=False, allow_pending_native_finish=False):
    plan_file = Path(plan_path).resolve()
    try:
        plan = json.loads(plan_file.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f'REDACTED_208{plan_file}: {exc}') from exc
    if not isinstance(plan, dict):
        raise RuntimeError('REDACTED_209')
    if not stages_already_resolved:
        try:
            validate_plan(plan)
        except ProjectControlError as exc:
            if 'REDACTED_210' not in str(exc):
                raise RuntimeError(f'REDACTED_211{exc}') from exc
            package = plan.get('package')
            project = plan.get('project')
            if not isinstance(package, dict) or not isinstance(project, dict):
                raise RuntimeError(f'REDACTED_211{exc}') from exc
            legacy_plan = json.loads(json.dumps(plan, ensure_ascii=False))
            package_name = str(package.get('name', '')).strip()
            slot = str(package.get('slot', '')).strip().upper()
            legacy_plan['project']['name'] = f'{package_name[:20]}_{slot}_R1'
            try:
                validate_plan(legacy_plan)
            except ProjectControlError as legacy_exc:
                raise RuntimeError(f'REDACTED_211{legacy_exc}') from legacy_exc
    package = plan.get('package')
    project = plan.get('project')
    if not isinstance(package, dict) or not isinstance(project, dict):
        raise RuntimeError('REDACTED_212')
    package_name = str(package.get('name', '')).strip()
    package_root = Path(str(package.get('root', ''))).expanduser().resolve()
    slot = str(package.get('slot', '')).strip()
    resolution = {'unfinished': []}
    if not stages_already_resolved:
        resolution = resolve_current_artifacts(package_name, [slot], package_root=plan_file.parent.parent)
    active = guard_package(package_name, 'render')
    try:
        from scripts.content_package_gate import assert_registered_export_files_current
    except ImportError:
        from content_package_gate import assert_registered_export_files_current
    assert_registered_export_files_current(active, [slot])
    export_gaps = [row for row in resolution.get('unfinished', []) if isinstance(row, dict) and row.get('slot') == slot and (row.get('stage') in {'execution', 'project_registration'})]
    if export_gaps:
        raise RuntimeError('REDACTED_213' + json.dumps(export_gaps, ensure_ascii=False))
    project_name = str(project.get('name', '')).strip()
    drafts_root = Path(str(project.get('drafts_root', ''))).expanduser().resolve()
    if re.fullmatch(JIANYYING_SLOT_PATTERN, slot) is None:
        raise RuntimeError('REDACTED_214')
    if not package_name or not project_name:
        raise RuntimeError('REDACTED_215')
    active_name = str(active.get('name', '')).strip()
    active_root = Path(str(active.get('root', ''))).expanduser().resolve()
    if package_name != active_name or package_root != active_root:
        raise RuntimeError(f'REDACTED_216{package_name} ({package_root}REDACTED_217{active_name} ({active_root})')
    expected_plan = package_root / 'REDACTED_218' / f'{slot}REDACTED_219'
    if plan_file != expected_plan.resolve():
        raise RuntimeError(f'REDACTED_220{expected_plan}REDACTED_221{plan_file}')
    slot_tokens = _project_slot_tokens(project_name)
    if slot_tokens != [slot]:
        raise RuntimeError(f'REDACTED_222{slot}REDACTED_223{project_name}')
    title = f'{package_name}{slot}'
    output_dir = package_root / 'REDACTED_203' / 'REDACTED_204'
    expected_export = output_dir / f'{title}REDACTED_171'
    existing_export_requires_registration = expected_export.is_file()
    if expected_export.exists() and (not (allow_existing_export and existing_export_requires_registration)):
        raise RuntimeError(f'REDACTED_224{expected_export}')
    misplaced = _mislocated_exports(expected_export)
    if misplaced:
        raise _mislocated_export_error(expected_export, misplaced)
    evidence = active.get('evidence') if isinstance(active.get('evidence'), dict) else {}
    projects = evidence.get('jianying_projects') if isinstance(evidence.get('jianying_projects'), dict) else {}
    registered = projects.get(slot)
    if not isinstance(registered, dict):
        raise RuntimeError(f'REDACTED_225{slot}REDACTED_226')
    if allow_pending_native_finish:
        native_finish = None
    else:
        try:
            native_finish = _verified_native_finish(active, slot)
        except Exception as exc:
            raise RuntimeError(f'REDACTED_227{exc}') from exc
    if existing_export_requires_registration and _file_predates_native_finish(expected_export, native_finish):
        raise RuntimeError(f'REDACTED_228{expected_export}')
    registered_name = str(registered.get('name', '')).strip()
    registered_path = Path(str(registered.get('path', ''))).expanduser().resolve()
    expected_draft = (drafts_root / project_name).resolve()
    if registered_name != project_name or registered_path != expected_draft:
        raise RuntimeError(f'REDACTED_229{registered_name} ({registered_path}REDACTED_230{project_name} ({expected_draft})')
    if _draft_needs_native_materialization(expected_draft) and (not allow_pending_native_finish):
        raise RuntimeError(f'REDACTED_231{slot}REDACTED_232')
    transaction = registered.get('transaction')
    if not isinstance(transaction, dict) or not str(transaction.get('path', '')).strip():
        raise RuntimeError(f'REDACTED_225{slot}REDACTED_233')
    transaction_dir = Path(str(transaction['path'])).expanduser().resolve()
    build_result_path = transaction_dir / 'build_result.json'
    try:
        build_result = json.loads(build_result_path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f'REDACTED_234{build_result_path}: {exc}') from exc
    build_package = build_result.get('package') if isinstance(build_result, dict) else None
    if not isinstance(build_package, dict) or build_result.get('project') != project_name or build_package.get('name') != package_name or (build_package.get('slot') != slot) or (Path(str(build_package.get('root', ''))).expanduser().resolve() != package_root):
        raise RuntimeError('REDACTED_235')
    if build_result_path.stat().st_mtime_ns < plan_file.stat().st_mtime_ns:
        raise RuntimeError(f'REDACTED_225{slot}REDACTED_236')
    total_duration_us = build_result.get('total_duration_us')
    if not isinstance(total_duration_us, int) or total_duration_us <= 0:
        raise RuntimeError('REDACTED_237')
    return {'plan': str(plan_file), 'package': package_name, 'package_root': str(package_root), 'slot': slot, 'project': project_name, 'draft': str(expected_draft), 'title': title, 'folder': str(output_dir), 'expected_export': str(expected_export), 'existing_export_requires_registration': existing_export_requires_registration, 'expected_duration': total_duration_us / 1000000, 'build_result': str(build_result_path), 'transaction_history': str(transaction_dir.parent.parent), 'registered_transaction': str(transaction_dir), '_native_finish_before': native_finish, '_registered_project_before': copy.deepcopy(registered), '_plan_identity': {'path': str(plan_file), 'bytes': plan_file.stat().st_size, 'modified_ns': plan_file.stat().st_mtime_ns}, '_build_result_identity': {'path': str(build_result_path), 'bytes': build_result_path.stat().st_size, 'modified_ns': build_result_path.stat().st_mtime_ns}}

def _reuse_parent_export_contract(plan_path: Path, active: dict, contract: dict) -> dict:
    if not isinstance(contract, dict):
        raise RuntimeError('REDACTED_238')
    plan_file = Path(plan_path).resolve()
    package = str(active.get('name', '')).strip()
    package_root = Path(str(active.get('root', ''))).expanduser().resolve()
    slot = str(contract.get('slot', '')).strip().upper()
    if contract.get('package') != package or Path(str(contract.get('package_root', ''))).expanduser().resolve() != package_root or Path(str(contract.get('plan', ''))).resolve() != plan_file or (re.fullmatch(JIANYYING_SLOT_PATTERN, slot) is None):
        raise RuntimeError('REDACTED_239')

    def require_current_file(identity: object, label: str) -> None:
        if not isinstance(identity, dict):
            raise RuntimeError(f'REDACTED_240{label}REDACTED_241')
        path = Path(str(identity.get('path', ''))).expanduser().resolve()
        if not path.is_file():
            raise RuntimeError(f'REDACTED_242{label}REDACTED_243')
        stat = path.stat()
        if int(identity.get('bytes', -1)) != stat.st_size or int(identity.get('modified_ns', -1)) != stat.st_mtime_ns:
            raise RuntimeError(f'REDACTED_244{label}REDACTED_245')
    require_current_file(contract.get('_plan_identity'), 'REDACTED_246')
    require_current_file(contract.get('_build_result_identity'), 'REDACTED_247')
    current_evidence = active.get('evidence', {})
    current_project = current_evidence.get('jianying_projects', {}).get(slot) if isinstance(current_evidence, dict) and isinstance(current_evidence.get('jianying_projects'), dict) else None
    current_finish = current_evidence.get('native_finishes', {}).get(slot) if isinstance(current_evidence, dict) and isinstance(current_evidence.get('native_finishes'), dict) else None
    if not isinstance(current_project, dict) or not isinstance(current_finish, dict):
        raise RuntimeError('REDACTED_248')
    if current_project != contract.get('_registered_project_before'):
        raise RuntimeError('REDACTED_249')
    if current_finish != contract.get('_native_finish_before'):
        raise RuntimeError('REDACTED_250')
    expected_plan = (package_root / 'REDACTED_218' / f'{slot}REDACTED_219').resolve()
    expected_export = package_root / 'REDACTED_203' / 'REDACTED_204' / f'{package}{slot}REDACTED_171'
    transaction = current_project.get('transaction')
    if not isinstance(transaction, dict) or not str(transaction.get('path', '')).strip():
        raise RuntimeError('REDACTED_251')
    registered_transaction = Path(str(transaction['path'])).expanduser().resolve()
    expected_build_result = (registered_transaction / 'build_result.json').resolve()
    try:
        build_result = json.loads(expected_build_result.read_text(encoding='utf-8-sig'))
        expected_duration = int(build_result['total_duration_us']) / 1000000
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        raise RuntimeError('REDACTED_252') from exc
    expected_values = {'plan': str(expected_plan), 'project': str(current_project.get('name', '')), 'draft': str(Path(str(current_project.get('path', ''))).resolve()), 'title': f'{package}{slot}', 'folder': str(expected_export.parent), 'expected_export': str(expected_export), 'build_result': str(expected_build_result), 'transaction_history': str(registered_transaction.parent.parent), 'registered_transaction': str(registered_transaction), 'expected_duration': expected_duration}
    plan_identity = contract.get('_plan_identity', {})
    build_identity = contract.get('_build_result_identity', {})
    if any((contract.get(key) != value for key, value in expected_values.items())) or not isinstance(plan_identity, dict) or Path(str(plan_identity.get('path', ''))).resolve() != expected_plan or (not isinstance(build_identity, dict)) or (Path(str(build_identity.get('path', ''))).resolve() != expected_build_result):
        raise RuntimeError('REDACTED_253')
    if contract.get('existing_export_requires_registration') is True:
        raise RuntimeError('REDACTED_254')
    if expected_export.exists():
        raise RuntimeError(f'REDACTED_255{expected_export}')
    return copy.deepcopy(contract)

def _registered_draft_for_project(active, project_name):
    evidence = active.get('evidence') if isinstance(active, dict) else None
    projects = evidence.get('jianying_projects') if isinstance(evidence, dict) else None
    if not isinstance(projects, dict):
        raise RuntimeError('REDACTED_256')
    matches = []
    for slot, registered in projects.items():
        if not isinstance(registered, dict):
            continue
        if str(registered.get('name', '')).strip() != str(project_name).strip():
            continue
        path_text = str(registered.get('path', '')).strip()
        if path_text:
            matches.append((str(slot), Path(path_text).expanduser().resolve()))
    if len(matches) != 1:
        raise RuntimeError(f'REDACTED_257{project_name}REDACTED_72{len(matches)}')
    slot, draft = matches[0]
    if re.fullmatch(JIANYYING_SLOT_PATTERN, slot) is None or not draft.is_dir():
        raise RuntimeError(f'REDACTED_258{slot}REDACTED_259{draft}')
    return draft

def _prepare_export_autosave_transaction(contract, evidence_dir):
    retirement = contract.pop('_retired_export_attempt', None)
    replacement_value = retirement.get('retired_attempt', {}).get('replacement_transaction') if isinstance(retirement, dict) else None
    if replacement_value:
        replacement = Path(str(replacement_value)).resolve()
        manifest_path = replacement / 'manifest.json'
        manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
        replacement_parameters_value = str(manifest.get('export_parameters_path', '')).strip()
        if manifest.get('status') != 'external_edit_prepared' or manifest.get('external_edit') is not True or manifest.get('label') != 'REDACTED_174' or (Path(str(manifest.get('draft_dir', ''))).resolve() != Path(contract['draft']).resolve()) or (not replacement_parameters_value) or Path(replacement_parameters_value).is_file():
            raise RuntimeError('REDACTED_260')
        return replacement
    transaction = begin_external_edit(contract['draft'], history_root=contract['transaction_history'], label='REDACTED_174')
    transaction.manifest['export_parameters_path'] = str(Path(evidence_dir).resolve() / transaction.directory.name / 'export_parameters.json')
    (transaction.directory / 'manifest.json').write_text(json.dumps(transaction.manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    if retirement is not None:
        parameters_path = Path(retirement['parameters_path'])
        parameters = json.loads(parameters_path.read_text(encoding='utf-8-sig'))
        existing_replacement = parameters.get('retired_export_attempt', {}).get('replacement_transaction')
        superseded_replacement = retirement['retired_attempt'].get('superseded_replacement_transaction')
        if existing_replacement and (not superseded_replacement or Path(str(existing_replacement)).resolve() != Path(str(superseded_replacement)).resolve()):
            raise RuntimeError('REDACTED_261')
        parameters['retired_export_attempt'] = {**retirement['retired_attempt'], 'replacement_transaction': str(transaction.directory), 'at': datetime.now(timezone.utc).isoformat()}
        temporary = parameters_path.with_suffix('REDACTED_262')
        temporary.write_text(json.dumps(parameters, ensure_ascii=False, indent=2), encoding='utf-8')
        os.replace(temporary, parameters_path)
    return transaction.directory

def _unchanged_export_settings(contract, parameters, parameter_dir):
    from PIL import Image, ImageChops
    if not parameters.get('dialog_is_top_level') or parameters.get('title_readback', {}).get('value') != contract['title'] or Path(contract['expected_export']).exists():
        return None
    hwnd = int(_native_click_user32().GetForegroundWindow() or 0)
    if not hwnd:
        return None
    owner = _native_owner_window(hwnd)
    if not owner.get('visible') or owner.get('title') != 'REDACTED_106' + contract['project'] or Path(owner.get('process') or '').name.lower() != 'jianyingpro.exe':
        return None
    bbox = tuple(owner['REDACTED_17'])
    with Image.open(parameter_dir / 'export_parameters_ready.png') as saved:
        original = saved.convert('RGB')
    current = ImageGrab.grab(bbox=bbox, all_screens=True).convert('RGB')
    if original.size != current.size or ImageChops.difference(original, current).getbbox():
        return None
    point = tuple(parameters['confirm_point'])
    if not _jianying_draft_lock_proof(contract['draft']).get('matched') or _native_owner_window(hwnd) != owner or Path(contract['expected_export']).exists():
        return None
    return (hwnd, point)

def _finish_dropped_export_click(contract, parameters, parameter_dir):
    pending = _unchanged_export_settings(contract, parameters, parameter_dir)
    if not pending:
        return False
    hwnd, point = pending
    _native_screen_click(*point, expected_hwnd=hwnd)
    return True

def export_open_project_session(contract, output_dir, *, transaction_dir, wait=2.0, duration_tolerance=0.1, session_state=None, open_from_editor=True, same_editor_session_as_native_finish=True):
    global _EXPORT_STARTED_BY_THIS_PROCESS
    state = session_state if isinstance(session_state, dict) else {}
    output = Path(output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    transaction = Path(transaction_dir).resolve()
    manifest_path = transaction / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    if manifest.get('status') != 'external_edit_prepared' or Path(str(manifest.get('draft_dir', ''))).resolve() != Path(contract['draft']).resolve():
        raise RuntimeError('REDACTED_263')
    previous_parameters = manifest.get('export_parameters_path')
    if previous_parameters and Path(previous_parameters).is_file():
        previous = json.loads(Path(previous_parameters).read_text(encoding='utf-8-sig'))
        if previous.get('submission', {}).get('submitted') is True:
            raise RuntimeError('REDACTED_264')
    lock_proof = _jianying_draft_lock_proof(contract['draft'])
    surface = _surface_name()
    if open_from_editor and lock_proof.get('matched') and (surface != 'edit'):
        window, rect = get_window(activate=False)
        hwnd = int(window.NativeWindowHandle or 0) if window is not None else 0
        if hwnd and int(ctypes.windll.user32.GetForegroundWindow() or 0) == hwnd:
            evidence = transaction / 'export-owner-surface.png'
            screenshot(rect, evidence)
            if _visible_surface_from_rows(_ocr_rows(evidence)) == 'edit' and _jianying_draft_lock_proof(contract['draft']).get('matched') and (int(ctypes.windll.user32.GetForegroundWindow() or 0) == hwnd):
                surface = 'edit'
    if not lock_proof.get('matched') or surface != ('edit' if open_from_editor else 'export'):
        raise RuntimeError(f"REDACTED_265{lock_proof.get('matched')}REDACTED_266{surface}")
    expected_export = Path(contract['expected_export'])
    if expected_export.exists():
        raise RuntimeError(f'REDACTED_267{expected_export}')
    expected_export.parent.mkdir(parents=True, exist_ok=True)
    attempt_started_at = time.time()
    parameter_dir = output / transaction.name
    parameter_dir.mkdir(parents=True, exist_ok=True)
    parameters_path = parameter_dir / 'export_parameters.json'
    manifest['export_parameters_path'] = str(parameters_path)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    rect, (confirm_x, confirm_y), parameter_evidence = _prepare_export_parameters(contract, parameter_dir, open_from_editor=open_from_editor)
    _native_screen_click(confirm_x, confirm_y)
    _EXPORT_STARTED_BY_THIS_PROCESS = True
    state.update({'submitted': True, 'parameters_path': str(parameters_path), 'attempt_started_at': attempt_started_at})
    parameter_evidence['submission'] = {'submitted': True, 'submitted_at': datetime.now(timezone.utc).isoformat(), 'confirm_point': [confirm_x, confirm_y], 'same_editor_session_as_native_finish': same_editor_session_as_native_finish}
    parameters_path.write_text(json.dumps(parameter_evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    _emit_progress('export_submitted', expected_export=str(expected_export))
    time.sleep(_validate_export_settle_wait(wait))
    result = {'contract': contract, 'same_editor_session_as_native_finish': same_editor_session_as_native_finish, 'title': contract['title'], 'folder': contract['folder'], 'committed_folder': parameter_evidence['committed_folder'], 'export_parameters': parameter_evidence, 'export_parameter_evidence': str(parameters_path), 'point': [confirm_x, confirm_y], 'expected_export': str(expected_export)}
    queue_state = _acknowledge_export_queue(rect, parameter_dir / 'export_queue_prompt.png')
    if not queue_state['visible'] and (not expected_export.exists()) and _finish_dropped_export_click(contract, parameter_evidence, parameter_dir):
        parameter_evidence['submission']['REDACTED_268'] = True
        parameters_path.write_text(json.dumps(parameter_evidence, ensure_ascii=False, indent=2), encoding='utf-8')
        time.sleep(_validate_export_settle_wait(wait))
        queue_state = _acknowledge_export_queue(rect, parameter_dir / 'export_queue_prompt.png')
        if not queue_state['visible'] and _unchanged_export_settings(contract, parameter_evidence, parameter_dir):
            raise RuntimeError('REDACTED_269')
    if queue_state['visible']:
        parameter_evidence['queue'] = queue_state
        parameters_path.write_text(json.dumps(parameter_evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    wait_started_at = time.monotonic()
    wait_windows = []
    stable_file = None
    while time.monotonic() - wait_started_at < MAX_FOREGROUND_EXPORT_SECONDS:
        window_number = len(wait_windows) + 1
        remaining = MAX_FOREGROUND_EXPORT_SECONDS - (time.monotonic() - wait_started_at)
        stability_timeout = min(EXPORT_WAIT_WINDOW_SECONDS, remaining)
        _emit_progress('waiting_for_export', window=window_number, window_seconds=round(stability_timeout, 3), elapsed_seconds=round(time.monotonic() - wait_started_at, 3), queued=bool(queue_state.get('visible')), expected_export=str(expected_export))
        try:
            stable_file = _wait_for_stable_file(expected_export, timeout=float(stability_timeout), native_completion_probe=lambda: _native_export_staging_candidates(contract, attempt_started_at) and _export_completion_visible(rect, parameter_dir / 'native_completion.png'))
            wait_windows.append({'window': window_number, 'seconds': stability_timeout, 'state': 'stable'})
            break
        except RuntimeError:
            wait_windows.append({'window': window_number, 'seconds': stability_timeout, 'state': 'expected_file_not_stable'})
            misplaced = _mislocated_exports(expected_export)
            stable_misplaced = _stable_mislocated_exports(expected_export) if misplaced else []
            completion_visible = _export_completion_visible(rect, parameter_dir / 'native_completion.png')
            current_queue = _export_queue_prompt(rect, output / f'export_queue_{window_number}REDACTED_145')
            if current_queue['visible'] and (not queue_state.get('acknowledged')):
                queue_state = _acknowledge_export_queue(rect, parameter_dir / 'export_queue_prompt.png')
            staging = _native_export_staging_candidates(contract, attempt_started_at)
            parameter_evidence['completion_visible'] = completion_visible
            parameter_evidence['native_staging_candidates'] = staging
            if queue_state.get('visible'):
                parameter_evidence['queue'] = queue_state
            parameters_path.write_text(json.dumps(parameter_evidence, ensure_ascii=False, indent=2), encoding='utf-8')
            state['native_staging_candidates'] = staging
            if stable_misplaced:
                raise _mislocated_export_error(expected_export, stable_misplaced)
            if completion_visible and (not expected_export.is_file()):
                return {**result, 'wait_windows': wait_windows, 'output_state': 'needs_placement', 'expected_export_exists': False}
            if current_queue['visible'] and queue_state.get('acknowledged') and (len(staging) == 1):
                try:
                    _wait_for_stable_file(staging[0]['path'], timeout=10.0)
                except RuntimeError:
                    continue
                return {**result, 'wait_windows': wait_windows, 'output_state': 'needs_placement', 'expected_export_exists': False}
    result['wait_windows'] = wait_windows
    if stable_file is None or not expected_export.is_file():
        _observe_jianying(output / 'export_wait.png')
        raise RuntimeError('REDACTED_270')
    probe = subprocess.run(['ffprobe', 'REDACTED_190', 'error', 'REDACTED_271', 'REDACTED_272', 'REDACTED_193', 'REDACTED_273', str(expected_export)], capture_output=True, text=True, check=True)
    actual_duration = float(probe.stdout.strip())
    result['actual_duration'] = actual_duration
    result['expected_duration'] = contract['expected_duration']
    if abs(actual_duration - contract['expected_duration']) > duration_tolerance:
        raise RuntimeError(f"REDACTED_274{actual_duration:.3f}REDACTED_275{contract['expected_duration']:.3f}REDACTED_276")
    result['stable_file'] = stable_file
    result['expected_export_exists'] = True
    stable_view = output / 'export_stable.png'
    result['screenshot'] = str(stable_view) if _observe_jianying(stable_view) else None
    state['completed'] = True
    result['output_state'] = 'completed'
    return result

def complete_committed_export(contract, result, *, duration_tolerance=0.1):
    if result.get('output_state') != 'needs_placement':
        return result
    current = _plan_export_contract(Path(contract['plan']), guard_package(contract['package'], 'render'), stages_already_resolved=True)
    recovered = _recover_native_staging_export(current, duration_tolerance)
    if recovered is None:
        raise RuntimeError('REDACTED_277')
    return {**result, **recovered, 'output_state': 'completed'}

def _export_completion_modal_rows(rows):

    def text(row):
        return re.sub('REDACTED_278', '', str(row.get('text', '')))

    def heading(row):
        return bool(re.match('REDACTED_279', text(row)))
    confident = [r for r in rows if float(r.get('confidence', 0)) >= 0.85 and len(r.get('REDACTED_17', [])) == 4]
    panels = []
    for success in [r for r in confident if heading(r)]:
        sl, st, sr, sb = success['REDACTED_17']
        unit = max(1, sb - st)
        for folder in [r for r in confident if _normalize_text(r['text']) == 'REDACTED_280']:
            fl, ft, fr, fb = folder['REDACTED_17']
            if not (sb < ft and fl < sr):
                continue
            titles = [r for r in confident if text(r).startswith('REDACTED_126') and (not heading(r)) and (r['REDACTED_17'][3] < st) and (abs(r['REDACTED_17'][0] - fl) <= 4 * unit)]
            if len(titles) != 1:
                continue
            actions = [r for r in confident if _normalize_text(r['text']) in {'REDACTED_281', 'REDACTED_282'} and fb < r['REDACTED_17'][1] < fb + 5 * unit and (sl - 2 * unit <= r['REDACTED_17'][0]) and (r['REDACTED_17'][2] <= sr + 6 * unit)]
            panels.append({'heading': success, 'title': titles[0], 'folder': folder, 'actions': actions})
    return {'visible': bool(panels), 'panels': panels, 'close_action': panels[0]['actions'][0] if len(panels) == 1 and len(panels[0]['actions']) == 1 else None}

def _completion_export_hwnd(panel_title):
    editors, _homes, _restorable, exports = _visible_jianying_native_windows()
    if len(editors) > 1:
        raise RuntimeError('REDACTED_283')
    if not exports:
        return None
    matches = []
    for hwnd in exports:
        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
        title = ctypes.create_unicode_buffer(length + 1)
        ctypes.windll.user32.GetWindowTextW(hwnd, title, length + 1)
        if _normalize_text(title.value) == panel_title:
            matches.append(int(hwnd))
    if len(matches) != 1 or len(exports) != 1:
        raise RuntimeError('REDACTED_284')
    return matches[0]

def _dismiss_export_completion_modal(rect, evidence_path, *, rows=None, expected_draft=None):
    evidence = Path(evidence_path).resolve()
    if rows is None:
        screenshot(rect, evidence)
        rows = _ocr_rows(evidence)
    completion = _export_completion_modal_rows(rows)
    if not completion['visible']:
        return False
    if completion['close_action'] is None:
        raise RuntimeError('REDACTED_285')
    panel_title_text = str(completion['panels'][0]['title']['text'])
    panel_title = _normalize_text(panel_title_text)
    if expected_draft is not None:
        expected_name = Path(expected_draft).name
        lock_proof = _jianying_draft_lock_proof(expected_draft)
        if not lock_proof['matched']:
            raise RuntimeError('REDACTED_286')
        visible_project = panel_title_text.split('-', 1)[1].strip() if '-' in panel_title_text else ''
        exact_project_title = _project_result_label_matches(visible_project, expected_name)
        brand_only_title = _completion_brand_label_matches(visible_project, expected_name)
        bounded_ocr_title = _bounded_cjk_ocr_match(visible_project, expected_name, max_substitutions=2)
        if not (exact_project_title or brand_only_title or bounded_ocr_title):

            def digit_shape(text):
                return _normalize_text(text).replace('o', '0')
            if digit_shape(visible_project) == digit_shape(expected_name):
                exact_project_title = _completion_export_hwnd(_normalize_text(f'REDACTED_106{expected_name}')) is not None
        if not (exact_project_title or brand_only_title or bounded_ocr_title):
            raise RuntimeError(f'REDACTED_287{visible_project!r}REDACTED_288{expected_name!r}REDACTED_289{panel_title_text!r}')
        if exact_project_title or bounded_ocr_title:
            panel_title = _normalize_text(f'REDACTED_106{expected_name}')
    export_hwnd = _completion_export_hwnd(panel_title)
    if export_hwnd is not None:
        if not ctypes.windll.user32.PostMessageW(export_hwnd, 16, 0, 0):
            exports = _visible_jianying_native_windows()[3]
            if any((int(item) != int(export_hwnd) for item in exports)):
                raise RuntimeError('REDACTED_290')
            if export_hwnd not in exports:
                return True
            raise RuntimeError('REDACTED_291')
        deadline = time.monotonic() + 3.0
        while True:
            exports = _visible_jianying_native_windows()[3]
            if any((int(item) != int(export_hwnd) for item in exports)):
                raise RuntimeError('REDACTED_292')
            if export_hwnd not in exports:
                return True
            if time.monotonic() >= deadline:
                raise RuntimeError('REDACTED_293')
            time.sleep(0.05)
    for attempt in range(2):
        if completion['close_action'] is None:
            raise RuntimeError(f"REDACTED_294{len(completion['panels'])}")
        observed_title = _normalize_text(completion['panels'][0]['title']['text'])
        if observed_title != panel_title:
            raise RuntimeError('REDACTED_292')
        window, current_rect = get_window()
        coordinates = lambda value: tuple((int(getattr(value, name)) for name in ('left', 'top', 'right', 'bottom')))
        if coordinates(current_rect) != coordinates(rect):
            raise RuntimeError('REDACTED_295')
        hwnd = int(window.NativeWindowHandle or 0) if window is not None else int(_native_click_user32().GetForegroundWindow() or 0)
        if not hwnd:
            raise RuntimeError('REDACTED_296')
        if expected_draft is not None:
            proof = _jianying_draft_lock_proof(expected_draft)
            if not proof['matched']:
                raise RuntimeError('REDACTED_286')
        left, top, right, bottom = completion['close_action']['REDACTED_17']
        close_x, close_y = point(current_rect, round((left + right) / 2), round((top + bottom) / 2))
        _native_screen_click(close_x, close_y, expected_hwnd=hwnd)
        suffix = '_dismissed' if attempt == 0 else '_dismissed_2'
        verification = evidence.with_name(f'{evidence.stem}{suffix}REDACTED_145')
        time.sleep(0.3)
        screenshot(current_rect, verification)
        completion = _export_completion_modal_rows(_ocr_rows(verification))
        if not completion['visible']:
            return True
    raise RuntimeError('REDACTED_297')

def _observe_jianying(output):
    check_jianying_producer_deadline()
    user = _native_click_user32()
    hwnd = int(user.GetForegroundWindow() or 0)
    if not hwnd:
        return None
    editors, homes, _, exports = _visible_jianying_native_windows()
    if len(editors) > 1 or len(exports) > 1 or hwnd not in (exports or editors or homes):
        return None
    owner = _native_owner_window(hwnd)
    if not owner.get('visible') or owner.get('process') != 'jianyingpro.exe':
        return None
    bounds = tuple(owner['REDACTED_17'])
    if int(user.GetForegroundWindow() or 0) != hwnd:
        return None
    image = ImageGrab.grab(bbox=bounds, all_screens=True)
    if int(user.GetForegroundWindow() or 0) != hwnd or _native_owner_window(hwnd) != owner:
        return None
    path = Path(output).resolve()
    if path.parent == Path(__file__).resolve().parents[1] / 'analysis':
        raise RuntimeError('REDACTED_298')
    path.parent.mkdir(exist_ok=True, parents=True)
    image.save(path)
    return namedtuple('REDACTED_299', 'REDACTED_300')(*bounds)

def _export_completion_visible(rect, evidence_path):
    evidence = Path(evidence_path).resolve()
    if _observe_jianying(evidence) is None:
        return False
    return _export_completion_modal_rows(_ocr_rows(evidence))['visible']

def _export_failure_dialog_rows(rows):
    normalized = [_normalize_text(row.get('text', '')) for row in rows]
    failure_rows = [row for row, text in zip(rows, normalized) if text in {'REDACTED_301', 'REDACTED_302'} and float(row.get('confidence', 0)) >= 0.8]
    if not failure_rows:
        return {'visible': False, 'headline': '', 'details': [], 'cancel_rows': []}
    cancel_rows = []
    if len(failure_rows) == 1:
        left, top, right, bottom = failure_rows[0]['REDACTED_17']
        cancel_rows = [row for row, text in zip(rows, normalized) if text == 'REDACTED_104' and float(row.get('confidence', 0)) >= 0.8 and (0 < (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 - bottom < 4 * (bottom - top)) and (abs((row['REDACTED_17'][0] + row['REDACTED_17'][2] - left - right) / 2) < 4 * (right - left))]
    return {'visible': True, 'headline': str(failure_rows[0].get('text', 'REDACTED_302')), 'cancel_rows': cancel_rows, 'details': [str(row.get('text', '')) for row, text in zip(rows, normalized) if any((token in text for token in ('REDACTED_303', 'REDACTED_304', 'REDACTED_305')))]}

def _release_failed_export_before_native_readback(draft, editor_hwnd, evidence_dir):
    if not _jianying_draft_lock_proof(draft).get('matched'):
        return False
    user32 = _native_click_user32()
    foreground = int(user32.GetForegroundWindow() or 0)
    foreground_owner = _native_owner_window(foreground)
    editor_owner = _native_owner_window(int(editor_hwnd))
    if not foreground_owner.get('visible') or foreground_owner.get('process') != 'jianyingpro.exe' or foreground_owner.get('pid') != editor_owner.get('pid'):
        return False
    export_hwnd = foreground
    export_owner = foreground_owner
    if not str(export_owner.get('title', '')).startswith('REDACTED_106'):
        export_hwnd = int(user32.GetWindow(foreground, 4) or 0)
        export_owner = _native_owner_window(export_hwnd)
    title = str(export_owner.get('title', ''))
    if not export_owner.get('visible') or export_owner.get('process') != 'jianyingpro.exe' or export_owner.get('pid') != editor_owner.get('pid') or (not title.startswith('REDACTED_106')) or (not _project_result_label_matches(title.split('-', 1)[1], Path(draft).name)) or (int(user32.GetWindow(export_hwnd, 4) or 0) != int(editor_hwnd)):
        return False
    _window, rect = get_window(preferred_export_hwnd=export_hwnd, activate=False)
    evidence = Path(evidence_dir) / 'pending_export_failure.png'
    screenshot(rect, evidence)
    rows = _ocr_rows(evidence)
    if not _export_failure_dialog_rows(rows)['visible'] and _visible_export_dialog_title(rows, Path(draft).name) is None:
        return False
    release_owned_registered_draft(draft, evidence_dir=Path(evidence_dir) / 'REDACTED_306', keep_home_open=True)
    return True

def _export_queue_prompt(rect, evidence_path):
    evidence = Path(evidence_path).resolve()
    observed_hwnd = _native_click_user32().GetForegroundWindow()
    observed = _observe_jianying(evidence)
    if observed is None:
        return dict(visible=False, continue_rows=[], evidence=None, texts=[], unobserved=True)
    rect = observed
    rows = _ocr_rows(evidence)
    normalized = [_normalize_text(row.get('text', '')) for row in rows]
    failure = _export_failure_dialog_rows(rows)
    if failure['visible']:
        raise RuntimeError('REDACTED_307' + failure['headline'] + ('REDACTED_308' + 'REDACTED_309'.join(failure['details']) if failure['details'] else '') + f'REDACTED_310{evidence}REDACTED_311')
    prompt_visible = any(('REDACTED_179' in text for text in normalized))
    waiting_visible = any(('REDACTED_180' in text for text in normalized))
    continue_rows = [row for row, text in zip(rows, normalized) if text == 'REDACTED_185' and float(row.get('confidence', 0)) >= 0.8 and ((row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 > (rect.bottom - rect.top) * 0.45)]
    visible = prompt_visible and waiting_visible
    return {'visible': visible, 'observation_bounds': tuple(rect), 'observed_hwnd': int(observed_hwnd), 'continue_rows': continue_rows if visible else [], 'evidence': str(evidence), 'texts': [str(row.get('text', '')) for row in rows if any((token in _normalize_text(row.get('text', '')) for token in ('REDACTED_312', 'REDACTED_126')))]}

def _acknowledge_export_queue(rect, evidence_path):
    state = _export_queue_prompt(rect, evidence_path)
    if not state['visible']:
        return state
    continue_rows = state['continue_rows']
    if len(continue_rows) != 1:
        raise RuntimeError(f'REDACTED_313{len(continue_rows)}REDACTED_314')
    left, top, right, bottom = continue_rows[0]['REDACTED_17']
    if 'observation_bounds' in state:
        rect = namedtuple('REDACTED_299', 'REDACTED_300')(*state['observation_bounds'])
    click_x, click_y = point(rect, round((left + right) / 2), round((top + bottom) / 2))
    _native_screen_click(click_x, click_y, expected_hwnd=state['observed_hwnd'])
    state['acknowledged'] = True
    state['acknowledged_at'] = datetime.now(timezone.utc).isoformat()
    state['continue_point'] = [click_x, click_y]
    _emit_progress('export_queued_behind_existing_task', evidence=state['evidence'])
    time.sleep(0.8)
    return state

def _registered_editor_has_exited(expected_draft, proof):
    if proof['open_draft_locks']:
        return False
    return _jianying_is_running() is False and _jianying_draft_is_open(expected_draft) is False

def _native_owner_window(hwnd):
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    user32.IsWindow.argtypes = [ctypes.wintypes.HWND]
    user32.IsWindowVisible.argtypes = [ctypes.wintypes.HWND]
    user32.GetWindowTextW.argtypes = [ctypes.wintypes.HWND, ctypes.wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.argtypes = [ctypes.wintypes.HWND, ctypes.wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowThreadProcessId.argtypes = [ctypes.wintypes.HWND, ctypes.POINTER(ctypes.wintypes.DWORD)]
    user32.GetWindowRect.argtypes = [ctypes.wintypes.HWND, ctypes.POINTER(ctypes.wintypes.RECT)]
    if not user32.IsWindow(hwnd):
        return {'hwnd': int(hwnd), 'exists': False}
    title, class_name = (ctypes.create_unicode_buffer(512), ctypes.create_unicode_buffer(256))
    pid, rect = (ctypes.wintypes.DWORD(), ctypes.wintypes.RECT())
    user32.GetWindowTextW(hwnd, title, len(title))
    user32.GetClassNameW(hwnd, class_name, len(class_name))
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return {'hwnd': int(hwnd), 'exists': True, 'visible': bool(user32.IsWindowVisible(hwnd)), 'pid': pid.value, 'process': _process_image_name(pid.value), 'title': title.value, 'class': class_name.value, 'REDACTED_17': [rect.left, rect.top, rect.right, rect.bottom]}

def _registered_owner_observation_visible(rows) -> bool:
    return _visible_surface_from_rows(rows) in {'edit', 'export'} or _export_completion_modal_rows(rows).get('visible') is True

def _close_jianying_after_export(expected_draft, timeout=30.0, evidence_path=None, keep_home_open=False, observed_rows=None, observed_rect=None, observed_hwnd=None):
    deadline = time.monotonic() + float(timeout)
    proof = _jianying_draft_lock_proof(expected_draft)
    if proof['open_draft_locks'] and (not proof['matched']):
        raise RuntimeError('REDACTED_315')
    if _registered_editor_has_exited(expected_draft, proof):
        return
    if observed_hwnd is None:
        window, current_rect = get_window()
        observed_hwnd = int(getattr(window, 'REDACTED_316', 0) or 0) or int(ctypes.windll.user32.GetForegroundWindow() or 0)
        if observed_rect is not None and any((getattr(current_rect, key) != getattr(observed_rect, key) for key in ('left', 'top', 'right', 'bottom'))):
            raise RuntimeError('REDACTED_317')
        observed_rect = current_rect
    modal_evidence = evidence_path or Path(os.environ.get('TEMP', '.')) / 'jianying_export_completion_before_close.png'
    if observed_rows is None:
        screenshot(observed_rect, modal_evidence)
        observed_rows = _ocr_rows(modal_evidence)
    if not proof['matched'] or not _registered_owner_observation_visible(observed_rows):
        raise RuntimeError('REDACTED_318')
    editor_hwnd = int(observed_hwnd)
    binding = _native_owner_window(editor_hwnd)
    expected_rect = [int(getattr(observed_rect, name)) for name in ('left', 'top', 'right', 'bottom')]
    if not binding.get('visible') or binding.get('process') != 'jianyingpro.exe' or binding.get('title') not in WINDOW_TITLES or (binding.get('REDACTED_17') != expected_rect):
        raise RuntimeError('REDACTED_319')
    _dismiss_export_completion_modal(observed_rect, modal_evidence, rows=observed_rows, expected_draft=expected_draft)
    close_started = None
    accessibility_close_sent = False
    exit_evidence = Path(modal_evidence).with_suffix('REDACTED_219')
    observations = {'draft': str(Path(expected_draft).resolve()), 'owner_window': binding, 'requests': [], 'lock_proof': proof}

    def save_observation():
        exit_evidence.write_text(json.dumps(observations, ensure_ascii=False, indent=2), encoding='utf-8')
    save_observation()
    while time.monotonic() < deadline:
        proof = _jianying_draft_lock_proof(expected_draft)
        if proof['open_draft_locks'] and (not proof['matched']):
            raise RuntimeError('REDACTED_320')
        editors, homes, _restorable, exports = _visible_jianying_native_windows()
        if len(editors) > 1 or any((hwnd != editor_hwnd for hwnd in editors)):
            raise RuntimeError('REDACTED_321')
        owner = _native_owner_window(editor_hwnd)
        if owner.get('exists') and any((owner.get(key) != binding.get(key) for key in ('pid', 'process', 'class', 'title'))):
            raise RuntimeError('REDACTED_322')
        if not proof['open_draft_locks'] and (not exports):
            if _jianying_draft_is_open(expected_draft) is not False:
                raise RuntimeError('REDACTED_323')
            if owner.get('visible'):
                control = auto.ControlFromHandle(editor_hwnd)
                if control is None or _classify_surface_classes([item.ClassName for item, _ in auto.WalkControl(control, maxDepth=2)]) != 'home':
                    time.sleep(0.1)
                    continue
            observations.update(released=True, lock_proof=proof, final_window=owner)
            save_observation()
            if keep_home_open or not homes:
                return
            _close_idle_home(expected_draft, Path(modal_evidence), timeout=max(0.1, deadline - time.monotonic()))
            return
        if proof['matched'] and owner.get('visible') and (not exports):
            if close_started is None:
                if not ctypes.windll.user32.PostMessageW(editor_hwnd, 16, 0, 0):
                    raise RuntimeError('REDACTED_324')
                close_started = time.monotonic()
                observations['requests'].append({'method': 'WM_CLOSE', 'hwnd': editor_hwnd})
                save_observation()
            elif not accessibility_close_sent and time.monotonic() - close_started >= 2.0:
                control = auto.ControlFromHandle(editor_hwnd)
                if control is not None:
                    pattern = control.GetPattern(auto.PatternId.WindowPattern)
                    if pattern is not None:
                        pattern.Close()
                        observations['requests'].append({'method': 'REDACTED_325', 'hwnd': editor_hwnd})
                    save_observation()
                accessibility_close_sent = True
        time.sleep(min(0.1, max(0.01, deadline - time.monotonic())))
    observations.update(released=False, lock_proof=proof, final_window=_native_owner_window(editor_hwnd))
    save_observation()
    raise RuntimeError(f'REDACTED_326{json.dumps(proof, ensure_ascii=False)}')

class OwnerExitUnconfirmed(RuntimeError):
    pass

def _is_owner_exit_failure(error):
    visited = set()
    while error is not None and id(error) not in visited:
        if isinstance(error, OwnerExitUnconfirmed):
            return True
        visited.add(id(error))
        error = error.__cause__ or error.__context__
    return False

def release_owned_registered_draft(expected_draft, *, evidence_dir, timeout=60.0, keep_home_open=False):
    with jianying_owner_exit():
        try:
            return _release_owned_registered_draft(expected_draft, evidence_dir=evidence_dir, timeout=timeout, keep_home_open=keep_home_open)
        except Exception as exc:
            raise OwnerExitUnconfirmed(str(exc)) from exc

def save_owned_registered_draft(draft):
    window, _rect = get_window(activate=False)
    hwnd = int(window.NativeWindowHandle or 0) if window is not None else 0
    if not hwnd or not _jianying_draft_lock_proof(draft).get('matched'):
        raise RuntimeError('REDACTED_327')
    if int(ctypes.windll.user32.GetForegroundWindow() or 0) != hwnd:
        raise RuntimeError('REDACTED_328')
    auto.SendKeys('REDACTED_329')

def _release_owned_registered_draft(expected_draft, *, evidence_dir, timeout=30.0, keep_home_open=False):
    draft = Path(expected_draft).expanduser().resolve()
    evidence = Path(evidence_dir).expanduser().resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    proof = _jianying_draft_lock_proof(draft)
    deadline = time.monotonic() + timeout
    cancelled_open_blocker = False
    while not proof['open_draft_locks']:
        if _registered_editor_has_exited(draft, proof):
            surface = 'closed'
            break
        surface = _surface_name()
        if surface == 'home':
            _window, rect = get_window()
            idle_path = evidence / 'registered_owner_idle_verify.png'
            screenshot(rect, idle_path)
            rows = _ocr_rows(idle_path)
            if _disk_space_dialog_visible(rows):
                if cancelled_open_blocker:
                    raise RuntimeError('REDACTED_330')
                cancel = [row for row in rows if _normalize_text(row.get('text', '')) == 'REDACTED_104']
                if len(cancel) != 1:
                    raise RuntimeError('REDACTED_331')
                left, top, right, bottom = cancel[0]['REDACTED_17']
                get_window()
                user32 = _native_click_user32()
                home_hwnd = user32.GetForegroundWindow()
                x, y = point(rect, round((left + right) / 2), round((top + bottom) / 2))
                dialog = user32.GetAncestor(user32.WindowFromPoint(ctypes.wintypes.POINT(x, y)), 2)
                control = auto.ControlFromHandle(dialog)
                if ctypes.windll.user32.GetWindow(dialog, 4) != home_hwnd or not str(control.ClassName or '').startswith('REDACTED_332'):
                    raise RuntimeError('REDACTED_333')
                dialog_pid, home_pid = (ctypes.wintypes.DWORD(), ctypes.wintypes.DWORD())
                ctypes.windll.user32.GetWindowThreadProcessId(dialog, ctypes.byref(dialog_pid))
                ctypes.windll.user32.GetWindowThreadProcessId(home_hwnd, ctypes.byref(home_pid))
                if dialog_pid.value != home_pid.value or _process_image_name(dialog_pid.value) != 'jianyingpro.exe':
                    raise RuntimeError('REDACTED_334')
                ctypes.windll.user32.PostMessageW(dialog, 16, 0, 0)
                cancelled_open_blocker = True
                while ctypes.windll.user32.IsWindowVisible(dialog):
                    if time.monotonic() >= deadline:
                        raise RuntimeError('REDACTED_335')
                    time.sleep(0.1)
                time.sleep(0.3)
                proof = _jianying_draft_lock_proof(draft)
                continue
            surface = _visible_surface_from_rows(rows)
        if surface in {'home', 'closed'}:
            break
        if time.monotonic() >= deadline:
            raise RuntimeError('REDACTED_336')
        time.sleep(0.25)
        proof = _jianying_draft_lock_proof(draft)
    if not proof['open_draft_locks']:
        if _jianying_draft_is_open(draft) is not False:
            raise RuntimeError('REDACTED_337')
        return {'released': True, 'already_released': True, 'draft': str(draft), 'surface': surface}
    if not proof['matched']:
        raise RuntimeError('REDACTED_338' + json.dumps(proof, ensure_ascii=False))
    picker = _current_export_folder_picker()
    if picker is not None:
        if not _jianying_draft_lock_proof(draft)['matched']:
            raise RuntimeError('REDACTED_339')
        cancel = picker.ButtonControl(Name='REDACTED_104', searchDepth=4)
        if not cancel.Exists(0.5):
            raise RuntimeError('REDACTED_340')
        cancel.GetInvokePattern().Invoke()
        picker_deadline = time.monotonic() + min(5.0, timeout)
        while _current_export_folder_picker() is not None:
            if time.monotonic() >= picker_deadline:
                raise RuntimeError('REDACTED_341')
            time.sleep(0.1)
    before_path = evidence / 'registered_owner_before_exit.png'
    _editors, _homes, _restorable, export_windows = _visible_jianying_native_windows()
    if len(export_windows) > 1:
        raise RuntimeError('REDACTED_342')
    top_level_export = bool(export_windows)
    if top_level_export:
        owner_hwnd = int(export_windows[0])
        _window, rect = get_window(preferred_export_hwnd=owner_hwnd)
        ImageGrab.grab(bbox=(int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)), all_screens=True).save(before_path)
    else:
        _window, rect = get_window()
        owner_hwnd = int(getattr(_window, 'REDACTED_316', 0) or 0) or int(ctypes.windll.user32.GetForegroundWindow() or 0)
        screenshot(rect, before_path)
    before_rows = _ocr_rows(before_path)
    before_rows = _cancel_bound_unsubmitted_export_settings(rect, before_rows, draft.name, draft, before_path, expected_hwnd=owner_hwnd)
    if top_level_export:
        _window, rect = get_window()
        owner_hwnd = int(getattr(_window, 'REDACTED_316', 0) or 0) or int(ctypes.windll.user32.GetForegroundWindow() or 0)
    visible_surface = _visible_surface_from_rows(before_rows)
    current_surface = visible_surface if visible_surface in {'home', 'edit', 'export'} else _surface_name()
    if current_surface not in {'edit', 'export'}:
        raise RuntimeError(f'REDACTED_343{visible_surface}REDACTED_344{current_surface}')
    if current_surface == 'edit':
        save_owned_registered_draft(draft)
    _close_jianying_after_export(draft, timeout=timeout, evidence_path=before_path, keep_home_open=keep_home_open, observed_rows=before_rows, observed_rect=rect, observed_hwnd=owner_hwnd)
    after = _jianying_draft_lock_proof(draft)
    if after['open_draft_locks'] or _jianying_draft_is_open(draft) is not False:
        raise RuntimeError('REDACTED_345' + json.dumps(after, ensure_ascii=False))
    return {'released': True, 'already_released': False, 'draft': str(draft), 'surface': 'home' if keep_home_open else 'closed', 'evidence': str(before_path)}

def _track_owned_registered_draft(draft, *, evidence_dir, keep_home_open=False):
    global _OWNED_REGISTERED_DRAFT
    global _OWNED_DRAFT_EVIDENCE_DIR
    global _OWNED_DRAFT_KEEP_HOME_OPEN
    resolved = Path(draft).expanduser().resolve()
    if _OWNED_REGISTERED_DRAFT not in {None, resolved}:
        raise RuntimeError(f'REDACTED_346{_OWNED_REGISTERED_DRAFT} -> {resolved}')
    _OWNED_REGISTERED_DRAFT = resolved
    _OWNED_DRAFT_EVIDENCE_DIR = Path(evidence_dir).expanduser().resolve()
    _OWNED_DRAFT_KEEP_HOME_OPEN = bool(keep_home_open)

def _clear_owned_registered_draft(draft=None):
    global _OWNED_REGISTERED_DRAFT
    global _OWNED_DRAFT_EVIDENCE_DIR
    global _OWNED_DRAFT_KEEP_HOME_OPEN
    if draft is not None and _OWNED_REGISTERED_DRAFT is not None:
        if Path(draft).expanduser().resolve() != _OWNED_REGISTERED_DRAFT:
            raise RuntimeError('REDACTED_347')
    _OWNED_REGISTERED_DRAFT = None
    _OWNED_DRAFT_EVIDENCE_DIR = None
    _OWNED_DRAFT_KEEP_HOME_OPEN = False

def _release_tracked_owned_draft():
    draft = _OWNED_REGISTERED_DRAFT
    if draft is None:
        return None
    evidence = _OWNED_DRAFT_EVIDENCE_DIR or Path(os.environ.get('TEMP', '.')) / 'REDACTED_348'
    result = release_owned_registered_draft(draft, evidence_dir=evidence, timeout=60.0, keep_home_open=_OWNED_DRAFT_KEEP_HOME_OPEN)
    _clear_owned_registered_draft(draft)
    return result

def _close_detached_editor_windows(main_hwnd):
    process_id = ctypes.wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(int(main_hwnd), ctypes.byref(process_id))
    if not process_id.value:
        raise RuntimeError('REDACTED_349')
    visible_windows = []
    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def visit(candidate, _lparam):
        candidate_pid = ctypes.wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(candidate, ctypes.byref(candidate_pid))
        if candidate_pid.value == process_id.value and ctypes.windll.user32.IsWindowVisible(candidate):
            visible_windows.append(int(candidate))
        return True
    ctypes.windll.user32.EnumWindows(enum_proc(visit), 0)
    ordered = [hwnd for hwnd in visible_windows if hwnd != int(main_hwnd)]
    ordered.append(int(main_hwnd))
    for hwnd in ordered:
        if ctypes.windll.user32.IsWindow(hwnd):
            if not ctypes.windll.user32.PostMessageW(hwnd, 16, 0, 0):
                raise RuntimeError(f'REDACTED_350{hwnd}')
            time.sleep(0.25)

def _commit_export_autosave_transaction(contract, transaction_dir, finish_before=None, keep_app_open=False):
    if finish_before is None:
        active_before = guard_package(contract['package'], 'render')
        finish_before = _verified_native_finish(active_before, contract['slot'])
    release_owned_registered_draft(contract['draft'], evidence_dir=Path(transaction_dir) / 'REDACTED_351', keep_home_open=keep_app_open)
    _clear_owned_registered_draft(contract['draft'])
    try:
        committed = finish_external_edit(transaction_dir)
    except ProjectControlError as exc:
        if 'REDACTED_352' not in str(exc):
            raise
        rollback_transaction(transaction_dir)
        return (Path(contract['registered_transaction']), False)
    register_jianying_project(contract['package'], contract['slot'], contract['draft'], transaction_dir=committed.directory)
    registered = guard_package(contract['package'], 'render')
    registered_project = registered.get('evidence', {}).get('jianying_projects', {}).get(contract['slot'])
    carry_forward_native_finish_after_autosave(contract['package'], contract['slot'], finish_before, registered_project=registered_project)
    return (committed.directory, True)

def _draft_lock_proof(expected_draft, lock_paths):
    expected_lock = os.path.normcase(os.path.abspath(str(Path(expected_draft) / 'REDACTED_353')))
    unique_locks = sorted({os.path.normcase(os.path.abspath(str(path))) for path in lock_paths if Path(path).name.casefold() == 'REDACTED_353'})
    return {'matched': unique_locks == [expected_lock], 'expected_lock': expected_lock, 'open_draft_locks': unique_locks}

def _jianying_draft_lock_proof(expected_draft):
    helper = 'REDACTED_354'
    commands = [['py', 'REDACTED_355', 'REDACTED_356', helper], [sys.executable, 'REDACTED_356', helper]]
    failures = []
    observed = None
    for command in commands:
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired) as exc:
            failures.append(f'{command[0]}: {exc}')
            continue
        if result.returncode != 0:
            failures.append(f'{command[0]}REDACTED_357{result.returncode}: {result.stderr[-500:]}')
            continue
        try:
            observed = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            failures.append(f'{command[0]}REDACTED_358{exc}')
            continue
        break
    if not isinstance(observed, dict):
        raise RuntimeError('REDACTED_359' + 'REDACTED_360'.join(failures))
    inaccessible = observed.get('inaccessible', [])
    if inaccessible:
        raise RuntimeError('REDACTED_361' + ','.join((str(pid) for pid in inaccessible)))
    return _draft_lock_proof(expected_draft, observed.get('lock_paths', []))

def _home_draft_search_field(rows):
    header_rows = [row for row in rows if (re.fullmatch('REDACTED_362', _normalize_text(row['text'])) or re.fullmatch('REDACTED_91', _normalize_text(row['text']))) and (row['REDACTED_17'][0] + row['REDACTED_17'][2]) / 2 < 600]
    local_headers = [row for row in header_rows if re.fullmatch('REDACTED_362', _normalize_text(row['text']))]
    if local_headers:
        header_rows = local_headers
    if len(header_rows) != 1 or _visible_surface_from_rows(rows) != 'home':
        return None
    top, bottom = (header_rows[0]['REDACTED_17'][1], header_rows[0]['REDACTED_17'][3])
    header_y = (top + bottom) / 2
    candidates = []
    for row in rows:
        left, top, right, bottom = row['REDACTED_17']
        center_x = (left + right) / 2
        center_y = (top + bottom) / 2
        label = _normalize_text(row['text'])
        if 1300 <= center_x <= 1690 and abs(center_y - header_y) <= 30 and (right - left >= 15) and (len(label) >= 1) and (label != 'REDACTED_90') and (re.fullmatch('REDACTED_363', label, re.IGNORECASE) is None) and (re.fullmatch('REDACTED_56', label) is None):
            candidates.append(row)
    if not candidates:
        return None
    return max(candidates, key=lambda item: item['REDACTED_17'][2] - item['REDACTED_17'][0])

def _bounded_cjk_ocr_match(observed, expected, *, max_substitutions):
    observed = _normalize_text(observed)
    expected = _normalize_text(expected)
    if len(observed) != len(expected):
        return False
    differences = [(left, right) for left, right in zip(observed, expected) if left != right]
    return 0 < len(differences) <= int(max_substitutions) and all(('REDACTED_364' <= value <= 'REDACTED_365' for pair in differences for value in pair))

def _home_draft_search_field_matches(row, query):
    if not isinstance(row, dict):
        return False
    observed = _normalize_text(row.get('text', ''))
    expected = _normalize_text(query)
    if observed == expected or observed == 'q' + expected:
        return True
    if observed.startswith('q'):
        observed = observed[1:]
    return _bounded_cjk_ocr_match(observed, expected, max_substitutions=1)

def _home_draft_search_is_expanded(rows):
    return _home_draft_search_field(rows) is not None

def _home_draft_sort_menu_is_open(rows):
    labels = {_normalize_text(row.get('text', '')) for row in rows}
    return len(labels & {'REDACTED_366', 'REDACTED_367', 'REDACTED_368', 'REDACTED_369', 'REDACTED_370', 'REDACTED_371'}) >= 2

def _home_promotion_overlay_close_row(rows):
    normalized = [(_normalize_text(row.get('text', '')), row) for row in rows]
    required = {'REDACTED_372', 'REDACTED_373', 'REDACTED_374'}
    if not required.issubset({text for text, _row in normalized}):
        return None
    titles = [row for text, row in normalized if text == 'REDACTED_375']
    if len(titles) != 1:
        raise RuntimeError('REDACTED_376')
    title = titles[0]['REDACTED_17']
    title_right = int(title[2])
    title_center_y = (int(title[1]) + int(title[3])) / 2
    close_rows = [row for _text, row in normalized if str(row.get('text', '')).casefold().strip() in {'REDACTED_377', 'x'} and float(row.get('confidence', 0)) >= 0.75 and (title_right < (int(row['REDACTED_17'][0]) + int(row['REDACTED_17'][2])) / 2 <= title_right + 80) and (abs((int(row['REDACTED_17'][1]) + int(row['REDACTED_17'][3])) / 2 - title_center_y) <= 25)]
    if len(close_rows) != 1:
        raise RuntimeError('REDACTED_378')
    return close_rows[0]

def _focus_home_draft_search(rect, evidence_dir):
    evidence_dir = Path(evidence_dir)
    state_path = evidence_dir / 'home_search_state.png'
    home_hwnd = 0

    def current_state():
        nonlocal rect, home_hwnd
        _window, rect = get_window()
        home_hwnd = int(ctypes.windll.user32.GetForegroundWindow())
        screenshot(rect, state_path)
        rows = _ocr_rows(state_path)
        _assert_no_project_open_blocker(rows)
        promotion_close = _home_promotion_overlay_close_row(rows)
        if promotion_close is not None:
            left, top, right, bottom = promotion_close['REDACTED_17']
            _native_screen_click(rect.left + round((left + right) / 2), rect.top + round((top + bottom) / 2), expected_hwnd=home_hwnd)
            time.sleep(0.8)
            screenshot(rect, state_path)
            rows = _ocr_rows(state_path)
            _assert_no_project_open_blocker(rows)
            if _home_promotion_overlay_close_row(rows) is not None:
                raise RuntimeError('REDACTED_379')
        dismiss_rows = [row for row in rows if _normalize_text(row.get('text', '')) == 'REDACTED_380']
        if len(dismiss_rows) == 1:
            left, top, right, bottom = dismiss_rows[0]['REDACTED_17']
            _native_screen_click(rect.left + round((left + right) / 2), rect.top + round((top + bottom) / 2), expected_hwnd=home_hwnd)
            time.sleep(0.5)
            screenshot(rect, state_path)
            rows = _ocr_rows(state_path)
            _assert_no_project_open_blocker(rows)
        if _visible_surface_from_rows(rows) != 'home':
            raise RuntimeError(f'REDACTED_381{state_path}')
        return (_home_draft_search_field(rows), rows)

    def click_search(x, y):
        if int(_native_click_user32().GetForegroundWindow() or 0) != home_hwnd:
            _window, rebound_rect = get_window()
            if int(_native_click_user32().GetForegroundWindow() or 0) != home_hwnd or tuple(rebound_rect) != tuple(rect):
                raise RuntimeError('REDACTED_382')
        _native_screen_click(x, y, expected_hwnd=home_hwnd)
    field, rows = current_state()
    if field is not None:
        left, top, right, bottom = field['REDACTED_17']
        search_input_x, search_input_y = point(rect, round((left + right) / 2), round((top + bottom) / 2))
        click_search(search_input_x, search_input_y)
        return (search_input_x, search_input_y)
    width = int(rect.right - rect.left)
    header_rows = [row for row in rows if re.fullmatch('REDACTED_383', _normalize_text(row['text'])) or re.fullmatch('REDACTED_384', _normalize_text(row['text']))]
    local_header_rows = [row for row in header_rows if re.fullmatch('REDACTED_383', _normalize_text(row['text']))]
    if len(local_header_rows) == 1:
        header_rows = local_header_rows
    if len(header_rows) != 1:
        raise RuntimeError('REDACTED_385')
    header_y = round((header_rows[0]['REDACTED_17'][1] + header_rows[0]['REDACTED_17'][3]) / 2)
    search_offset = 84 if header_y < 400 else 240
    search_x, search_y = point(rect, max(0, width - search_offset), header_y)
    click_search(search_x, search_y)
    time.sleep(0.8)
    field, post_click_rows = current_state()
    if field is None and _home_draft_sort_menu_is_open(post_click_rows):
        auto.SendKeys('REDACTED_84')
        time.sleep(0.2)
        current_state()
    alternate_icon_x, alternate_icon_y = point(rect, max(0, width - 240), header_y)
    if field is None and (search_x, search_y) != (alternate_icon_x, alternate_icon_y):
        search_x, search_y = (alternate_icon_x, alternate_icon_y)
        click_search(search_x, search_y)
        time.sleep(0.8)
        field, _ = current_state()
    if field is None:
        alternate_x = search_x - 100
        click_search(alternate_x, search_y)
        return (alternate_x, search_y)
    left, top, right, bottom = field['REDACTED_17']
    search_input_x, search_input_y = point(rect, round((left + right) / 2), round((top + bottom) / 2))
    click_search(search_input_x, search_input_y)
    return (search_input_x, search_input_y)

def _paste_home_draft_search(text, focus_point, *, native_shortcuts=False):
    get_window()
    if native_shortcuts:
        _native_ctrl_shortcut(65)
        auto.SetClipboardText(text)
        _native_ctrl_shortcut(86)
    else:
        auto.SendKeys('REDACTED_386')
        auto.SetClipboardText(text)
        auto.SendKeys('REDACTED_387')
    time.sleep(0.4)

def _home_draft_search_query(project_name):
    project_tokens = [token.strip() for token in project_name.split('_') if token.strip()]
    if len(project_tokens) >= 2 and re.fullmatch('REDACTED_54', project_tokens[-1], re.IGNORECASE):
        return project_name
    if re.search('REDACTED_388', project_name, re.IGNORECASE):
        return project_name
    execution_revision = re.search('REDACTED_389', project_name, re.IGNORECASE)
    if execution_revision is not None:
        return execution_revision.group(1)
    revision_tokens = re.findall('REDACTED_45', project_name, re.IGNORECASE)
    if revision_tokens:
        final_revision = revision_tokens[-1]
        if re.fullmatch('REDACTED_390', final_revision, re.IGNORECASE) and len(project_tokens) >= 4 and re.fullmatch('REDACTED_54', project_tokens[1], re.IGNORECASE):
            package_prefix = project_tokens[0]
            return f'{package_prefix[:8]}_{project_tokens[1]}_{project_tokens[2][:1]}'[:12]
        if final_revision[:1].casefold() == 'v' or len(final_revision) >= 10:
            return final_revision
        ordinary_revision = re.search('REDACTED_391', project_name, re.IGNORECASE)
        if ordinary_revision is not None and len(project_tokens) >= 3:
            suffix = f"_{ordinary_revision.group('slot')}_{ordinary_revision.group('revision')}"
            package_stem = '_'.join(project_tokens[:-2])
            package_tail = package_stem[-(12 - len(suffix)):]
            return f'{package_tail}{suffix}'
    descriptive_tokens = [token for token in project_tokens[1:-1] if not re.fullmatch('REDACTED_392', token, re.IGNORECASE) and re.search('REDACTED_393', token)]
    if descriptive_tokens:
        return max(descriptive_tokens, key=len)[:12]
    package_prefix = project_name.split('_', 1)[0].strip()
    if len(project_tokens) >= 2 and package_prefix:
        slot_token = project_tokens[1]
        if re.fullmatch('REDACTED_54', slot_token, re.IGNORECASE):
            if len(project_tokens) == 2:
                return project_name
            return f'{package_prefix}_{slot_token}_'
    if package_prefix:
        return package_prefix[:8]
    return project_name[-12:]

def _editor_menu_row(rows, image_height):
    matches = [row for row in rows if _normalize_text(row.get('text', '')) == 'REDACTED_394' and (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 < image_height * 0.1]
    if len(matches) != 1:
        raise RuntimeError(f'REDACTED_395{len(matches)}')
    return matches[0]

def _disk_space_dialog_visible(rows):
    return {'REDACTED_182', 'REDACTED_104', 'REDACTED_396'}.issubset({_normalize_text(row.get('text', '')) for row in rows})

def _assert_no_project_open_blocker(rows):
    if _disk_space_dialog_visible(rows):
        raise RuntimeError('REDACTED_397')

def _editor_timeline_loaded(rows, rect):
    if any(('REDACTED_67' in _normalize_text(row.get('text', '')) for row in rows)):
        return False
    width, height = (rect.right - rect.left, rect.bottom - rect.top)
    for row in rows:
        left, top, right, bottom = row['REDACTED_17']
        if not (width * 0.25 < (left + right) / 2 < width * 0.7 and height * 0.35 < (top + bottom) / 2 < height * 0.58):
            continue
        for clock in re.findall('REDACTED_398', row['text']):
            if any((int(part) for part in clock.split(':'))):
                return True
        suffix = re.fullmatch('REDACTED_399', row['text'].strip())
        if suffix and any((int(value) for value in suffix.groups())):
            for current in rows:
                cl, ct, cr, cb = current['REDACTED_17']
                if 0 <= left - cr < width * 0.06 and abs((ct + cb - top - bottom) / 2) < height * 0.015 and re.fullmatch('REDACTED_398', current['text'].strip()):
                    return True
    return False

def _wait_opened_draft(project_name, draft_path, evidence_dir, timeout):
    deadline = time.monotonic() + timeout
    opened_path = Path(evidence_dir) / 'open_exact_opened.png'
    while True:
        rect = _observe_jianying(opened_path)
        if rect is None:
            if time.monotonic() >= deadline:
                raise RuntimeError('REDACTED_400')
            time.sleep(0.5)
            continue
        rows = _ocr_rows(opened_path)
        _assert_no_project_open_blocker(rows)
        proof = _jianying_draft_lock_proof(draft_path) if draft_path else None
        if proof and proof['open_draft_locks'] and (not proof['matched']):
            raise RuntimeError('REDACTED_401')
        bound = proof.get('matched') if proof is not None else _screen_has_exact_draft_name(rows, project_name)
        native_tree = _draft_has_complete_native_tree(draft_path) if draft_path else True
        loaded = _editor_timeline_loaded(rows, rect)
        if bound and native_tree and loaded:
            return {'project': project_name, 'draft_lock_proof': proof, 'project_verification': 'process_lock' if proof else 'screen_ocr', 'project_similarity': round(_screen_matches_draft(rows, project_name), 4), 'opened_screenshot': str(opened_path), 'REDACTED_402': [rect.left, rect.top, rect.right, rect.bottom]}
        if time.monotonic() >= deadline:
            raise RuntimeError(f'REDACTED_403{project_name}REDACTED_404{native_tree}REDACTED_405{loaded}REDACTED_406{proof}REDACTED_407{opened_path}')
        time.sleep(0.5)

def _same_physical_draft_alias_rows(project_name: str, draft_path: Path | str | None, visible_row_count: int) -> bool:
    if draft_path is None or visible_row_count < 2:
        return False
    draft = Path(draft_path).resolve()
    root_index = draft.parent / 'root_meta_info.json'
    try:
        root = json.loads(root_index.read_text(encoding='utf-8-sig'))
        document = json.loads((draft / 'draft_info.json').read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False
    entries = [row for row in root.get('all_draft_store', []) if isinstance(row, dict) and str(row.get('draft_name', '')) == project_name and str(row.get('draft_fold_path', '')).strip()]
    if len(entries) != visible_row_count:
        return False
    aliases = [Path(str(row['draft_fold_path'])).resolve() for row in entries]
    if draft not in aliases:
        return False
    canonical_names = ('draft_info.json', 'draft_content.json', 'draft_meta_info.json')
    try:
        expected = {name: (draft / name).read_bytes() for name in canonical_names}
        if any((not alias.is_dir() or any(((alias / name).read_bytes() != expected[name] for name in canonical_names)) for alias in aliases)):
            return False
    except OSError:
        return False
    draft_id = str(document.get('id') or '').casefold()
    return bool(draft_id) and sum((str(row.get('draft_id') or '').casefold() == draft_id for row in entries)) == 1

def _read_exact_visible_draft_titles(image_path, rows, project_name, window_rect):
    tokens = str(project_name).rsplit('_', 1)
    if len(tokens) != 2 or not re.fullmatch('REDACTED_408', tokens[1], re.IGNORECASE):
        return []
    prefix = _normalize_text(tokens[0])
    expected = _normalize_text(project_name)
    height = int(window_rect.bottom - window_rect.top)
    width = int(window_rect.right - window_rect.left)
    candidates = [row for row in rows if row['REDACTED_17'][1] >= height * 0.42 and row['REDACTED_17'][0] < width * 0.7 and _normalize_text(row.get('text', '')).startswith(prefix)]
    if not candidates:
        return []
    crop = (max(0, min((row['REDACTED_17'][0] for row in candidates)) - 30), max(0, min((row['REDACTED_17'][1] for row in candidates)) - 20), min(width, max((row['REDACTED_17'][2] for row in candidates)) + 70), min(height, max((row['REDACTED_17'][3] for row in candidates)) + 20))
    enlarged = [value for value in _ocr_rows(image_path, crop_rect=crop, scale=2.0) if _normalize_text(value.get('text', '')) == expected]
    if enlarged:
        return enlarged
    return [value for value in _bound_project_result_rows(rows, project_name, window_rect, allow_semantic=False) if value in candidates and value.get('text', '').strip() == project_name and (value.get('confidence', 0) >= 0.9)]

def _open_project_exact(project_name, evidence_dir, timeout=MAX_PROJECT_OPEN_SECONDS, draft_path=None):
    evidence_dir = Path(evidence_dir).resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    _dismiss_jianying_startup_notice()
    initial_window, initial_rect = get_window()
    initial_hwnd = int(getattr(initial_window, 'REDACTED_316', 0) or 0) or int(ctypes.windll.user32.GetForegroundWindow() or 0)
    completion_path = evidence_dir / 'export_completion_current.png'
    screenshot(initial_rect, completion_path)
    completion_rows = _ocr_rows(completion_path)
    _assert_no_project_open_blocker(completion_rows)
    dismissed_completion = _dismiss_export_completion_modal(initial_rect, completion_path, rows=completion_rows, expected_draft=draft_path)
    has_draft_list_warning = any(('REDACTED_409' in row['text'] for row in completion_rows))
    if has_draft_list_warning:
        cancel_rows = [row for row in completion_rows if _normalize_text(row['text']) == 'REDACTED_104' and row['confidence'] >= 0.8]
        if len(cancel_rows) != 1:
            raise RuntimeError(f'REDACTED_410{len(cancel_rows)}')
        left, top, right, bottom = cancel_rows[0]['REDACTED_17']
        cancel_x, cancel_y = point(initial_rect, round((left + right) / 2), round((top + bottom) / 2))
        _native_screen_click(cancel_x, cancel_y)
        time.sleep(0.8)
    surface = _surface_name()
    if surface == 'export':
        bound_unsubmitted_settings = draft_path is not None and _visible_export_dialog_title(completion_rows, project_name, allow_missing_terminal_i=True) is not None and (_jianying_draft_lock_proof(draft_path).get('matched') is True)
        if bound_unsubmitted_settings:
            _cancel_bound_unsubmitted_export_settings(initial_rect, completion_rows, project_name, draft_path, evidence_dir / 'residual-export-settings.png', expected_hwnd=initial_hwnd)
            dismissed_completion = True
            surface = _surface_name()
        else:
            _, export_rect = get_window()
            close_x, close_y = point(export_rect, 1235, 782)
            _native_screen_click(close_x, close_y)
            dismissed_completion = True
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline and _surface_name() == 'export':
                time.sleep(0.25)
            surface = _surface_name()
    current_window, rect = get_window()
    current_hwnd = int(getattr(current_window, 'REDACTED_316', 0) or 0) or int(ctypes.windll.user32.GetForegroundWindow() or 0)
    if not dismissed_completion and (not has_draft_list_warning) and (initial_hwnd == current_hwnd) and (rect == initial_rect):
        current_path, current_rows = (completion_path, completion_rows)
    else:
        current_path = evidence_dir / 'open_exact_current.png'
        screenshot(rect, current_path)
        current_rows = _ocr_rows(current_path)
    visible_surface = _visible_surface_from_rows(current_rows)
    if visible_surface in {'home', 'edit'}:
        surface = visible_surface
    if surface not in {'home', 'edit'}:
        raise RuntimeError(f'REDACTED_411{surface}')
    current_exact = _screen_has_exact_draft_name(current_rows, project_name)
    current_lock_proof = _jianying_draft_lock_proof(draft_path) if draft_path else None
    if surface == 'edit' and (current_exact or (current_lock_proof and current_lock_proof['matched'])):
        return {**_wait_opened_draft(project_name, draft_path, evidence_dir, timeout), 'already_open': True}
    if surface == 'edit' and current_lock_proof is not None and (not current_lock_proof['matched']) and (not current_lock_proof['open_draft_locks']):
        raise RuntimeError('REDACTED_412')
    if surface == 'edit':
        menu_row = _editor_menu_row(current_rows, int(rect.bottom - rect.top))
        left, top, right, bottom = menu_row['REDACTED_17']
        menu_x, menu_y = point(rect, round((left + right) / 2), round((top + bottom) / 2))
        get_window()
        _native_screen_click(menu_x, menu_y, expected_hwnd=current_hwnd)
        menu_path = evidence_dir / 'open_exact_menu.png'
        action_rows = []
        menu_deadline = time.monotonic() + min(timeout, 15.0)
        menu_retried = False
        while time.monotonic() < menu_deadline:
            time.sleep(0.25)
            ImageGrab.grab(bbox=(int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)), all_screens=True).save(menu_path)
            menu_rows = _ocr_rows(menu_path)
            if _visible_surface_from_rows(menu_rows) == 'home':
                break
            action_rows = [row for row in menu_rows if _normalize_text(row['text']) in {'REDACTED_413', 'REDACTED_414', 'REDACTED_415'} and (row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 < (rect.bottom - rect.top) * 0.35]
            if len(action_rows) == 1:
                left, top, right, bottom = action_rows[0]['REDACTED_17']
                home_x, home_y = point(rect, round((left + right) / 2), round((top + bottom) / 2))
                click_user32 = _native_click_user32()
                hit = click_user32.WindowFromPoint(ctypes.wintypes.POINT(int(home_x), int(home_y)))
                hit_root = int(click_user32.GetAncestor(hit, 2) or 0)
                if hit_root in {0, int(current_hwnd)}:
                    get_window()
                    _native_screen_click(menu_x, menu_y, expected_hwnd=current_hwnd)
                    time.sleep(0.2)
                    hit = click_user32.WindowFromPoint(ctypes.wintypes.POINT(int(home_x), int(home_y)))
                    hit_root = int(click_user32.GetAncestor(hit, 2) or 0)
                editor_pid = ctypes.wintypes.DWORD()
                popup_pid = ctypes.wintypes.DWORD()
                click_user32.GetWindowThreadProcessId(int(current_hwnd), ctypes.byref(editor_pid))
                click_user32.GetWindowThreadProcessId(int(hit_root), ctypes.byref(popup_pid))
                if hit_root in {0, int(current_hwnd)} or not editor_pid.value or popup_pid.value != editor_pid.value:
                    raise RuntimeError('REDACTED_416')
                _native_screen_click(home_x, home_y)
                _wait_surface('home', timeout=timeout)
                break
            if not menu_retried:
                get_window()
                _native_screen_click(menu_x, menu_y, expected_hwnd=current_hwnd)
                menu_retried = True
        else:
            raise RuntimeError(f'REDACTED_417{len(action_rows)}')
        _, rect = get_window()
    time.sleep(1.0)
    search_input_x, search_input_y = _focus_home_draft_search(rect, evidence_dir)
    search_query = _home_draft_search_query(project_name)
    _paste_home_draft_search(search_query, (search_input_x, search_input_y))
    time.sleep(0.8)
    search_path = evidence_dir / 'open_exact_search.png'
    screenshot(rect, search_path)
    rows = _ocr_rows(search_path)
    search_field = _home_draft_search_field(rows)
    if _visible_surface_from_rows(rows) == 'home' and search_field is not None and (not _home_draft_search_field_matches(search_field, search_query)):
        auto.SendKeys('REDACTED_84')
        left, top, right, bottom = search_field['REDACTED_17']
        retry_x, retry_y = point(rect, round((left + right) / 2), round((top + bottom) / 2))
        get_window()
        _native_screen_click(retry_x, retry_y)
        _paste_home_draft_search(search_query, (retry_x, retry_y), native_shortcuts=True)
        search_path = evidence_dir / 'open_exact_search_retry.png'
        screenshot(rect, search_path)
        rows = _ocr_rows(search_path)
        retry_field = _home_draft_search_field(rows)
        if not _home_draft_search_field_matches(retry_field, search_query):
            exact_rows = _read_exact_visible_draft_titles(search_path, rows, project_name, rect)
            bound_rows = _bound_open_project_result_rows(rows, project_name, rect, draft_path)
            alias_rows = exact_rows if len(exact_rows) > 1 else bound_rows
            aliases = len(alias_rows) > 1 and _same_physical_draft_alias_rows(project_name, draft_path, len(alias_rows))
            if len(exact_rows) != 1 and (not aliases):
                raise RuntimeError(f'REDACTED_418{search_query}REDACTED_407{search_path}')
            for exact in exact_rows:
                center = (exact['REDACTED_17'][1] + exact['REDACTED_17'][3]) / 2
                rows = [row for row in rows if not (abs((row['REDACTED_17'][1] + row['REDACTED_17'][3]) / 2 - center) < 5 and abs(row['REDACTED_17'][0] - exact['REDACTED_17'][0]) < 10)]
                rows.append(exact)
    if _draft_activation_left_home(rows, draft_path):
        return {**_wait_opened_draft(project_name, draft_path, evidence_dir, timeout), 'open_method': 'search_transition_identity_wait'}
    result_rows = _bound_open_project_result_rows(rows, project_name, rect, draft_path)
    if not result_rows and draft_path and Path(draft_path).is_dir():
        if _visible_surface_from_rows(rows) != 'home':
            raise RuntimeError(f'REDACTED_419{search_path}')
        _, rect = _restart_home_for_draft_index_refresh(draft_path, evidence_dir / 'open_exact_index_refresh_before_restart.png', timeout)
        time.sleep(1.0)
        search_input_x, search_input_y = _focus_home_draft_search(rect, evidence_dir)
        _paste_home_draft_search(search_query, (search_input_x, search_input_y))
        time.sleep(0.8)
        search_path = evidence_dir / 'open_exact_search_after_restart.png'
        screenshot(rect, search_path)
        rows = _ocr_rows(search_path)
        if _draft_activation_left_home(rows, draft_path):
            return {**_wait_opened_draft(project_name, draft_path, evidence_dir, timeout), 'open_method': 'search_transition_identity_wait'}
        result_rows = _bound_open_project_result_rows(rows, project_name, rect, draft_path)
    allow_alias_rows = len(result_rows) > 1 and _same_physical_draft_alias_rows(project_name, draft_path, len(result_rows))
    if allow_alias_rows:
        result_rows = [result_rows[0]]
    if len(result_rows) != 1:
        raise RuntimeError(f'REDACTED_420{project_name}REDACTED_72{len(result_rows)}')
    result_row = result_rows[0]
    open_method = _open_verified_home_draft(project_name, result_row, evidence_dir=evidence_dir, needs_native_materialization=_draft_needs_native_materialization(draft_path), draft_path=draft_path, native_tree_timeout=min(30.0, timeout), result_image_path=search_path, allow_alias_rows=allow_alias_rows)
    opened = _wait_opened_draft(project_name, draft_path, evidence_dir, timeout)
    return {**opened, 'already_open': False, 'search_screenshot': str(search_path), 'result_row': result_row, 'open_method': open_method}

def _privacy_manual_keyframes_contract(plan_path, active, transaction_path):
    plan_file = Path(plan_path).resolve()
    try:
        plan = json.loads(plan_file.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f'REDACTED_208{plan_file}: {exc}') from exc
    package = plan.get('package') if isinstance(plan, dict) else None
    project = plan.get('project') if isinstance(plan, dict) else None
    rhythm = plan.get('rhythm') if isinstance(plan, dict) else None
    nodes = plan.get('nodes') if isinstance(plan, dict) else None
    if not isinstance(package, dict) or not isinstance(project, dict) or (not isinstance(rhythm, dict)) or (not isinstance(nodes, list)):
        raise RuntimeError('REDACTED_421')
    package_root = Path(str(package.get('root', ''))).expanduser().resolve()
    package_name = str(package.get('name', '')).strip()
    if package_name != str(active.get('name', '')).strip() or package_root != Path(str(active.get('root', ''))).expanduser().resolve():
        raise RuntimeError('REDACTED_422')
    slot = str(package.get('slot', '')).strip().upper()
    if plan_file != (package_root / 'REDACTED_218' / f'{slot}REDACTED_219').resolve():
        raise RuntimeError('REDACTED_423')
    project_name = str(project.get('name', '')).strip()
    draft_path = (Path(str(project.get('drafts_root', ''))).expanduser().resolve() / project_name).resolve()
    transaction_dir, manifest, prepared_target = _prepared_external_edit(transaction_path)
    if prepared_target != draft_path:
        raise RuntimeError('REDACTED_424')
    bpm = float(rhythm.get('bpm', 0))
    subdivision = int(rhythm.get('subdivision', 0))
    if bpm <= 0 or subdivision <= 0:
        raise RuntimeError('REDACTED_425')
    grid_us = 60000000 / bpm / subdivision
    cursor_us = 0
    pending = []
    for node_index, node in enumerate(nodes):
        if not isinstance(node, dict) or not isinstance(node.get('voice'), dict):
            raise RuntimeError(f'REDACTED_426{node_index}REDACTED_427')
        voice = node['voice']
        if voice.get('mode') == 'tts':
            node_duration_us = round(grid_us * int(voice.get('target_units', 0)))
        else:
            node_duration_us = int(voice.get('duration_us', 0))
        if node_duration_us <= 0:
            raise RuntimeError(f'REDACTED_426{node_index}REDACTED_428')
        visuals = node.get('visuals') if isinstance(node.get('visuals'), list) else []
        for visual_index, visual in enumerate(visuals):
            if not isinstance(visual, dict):
                continue
            text_safety = visual.get('text_safety')
            if not isinstance(text_safety, dict) or text_safety.get('contact_result') != 'pending_ui_tracking':
                continue
            ui_tracking = text_safety.get('ui_tracking')
            if not isinstance(ui_tracking, dict):
                raise RuntimeError('REDACTED_429')
            target_start = cursor_us + int(visual.get('offset_us', 0))
            checkpoints = [target_start + int(value) for value in ui_tracking.get('checkpoints_offset_us', [])]
            negative = [target_start + int(value) for value in ui_tracking.get('negative_checkpoints_us', [])]
            if len(checkpoints) < 3 or not negative:
                raise RuntimeError('REDACTED_430')
            pending.append({'node': node_index, 'visual': visual_index, 'source': str(Path(str(visual.get('path', ''))).expanduser().resolve()), 'timeline_start_us': target_start + int(ui_tracking.get('start_offset_us', 0)), 'timeline_end_us': target_start + int(ui_tracking.get('end_offset_us', 0)), 'checkpoints_us': checkpoints, 'negative_checkpoints_us': negative, 'feature_name': str(ui_tracking.get('feature_name', '')), 'tracking_target': str(ui_tracking.get('tracking_target', '')), 'initial_regions': list(text_safety.get('regions', [])), 'full_coverage_required': True, 'store_name_must_remain_readable': True})
        cursor_us += node_duration_us + int(rhythm.get('min_gap_us', 0))
    if len(pending) != 1:
        raise RuntimeError(f'REDACTED_431{len(pending)}')
    return {'plan': str(plan_file), 'store_name': package_name, 'project': project_name, 'draft': str(draft_path), 'transaction': str(transaction_dir), 'transaction_status': manifest.get('status'), 'expected_items': pending}

def _timecode_for_us(timestamp_us, fps=30):
    total_frames = max(0, round(int(timestamp_us) * int(fps) / 1000000))
    frames = total_frames % fps
    total_seconds = total_frames // fps
    seconds = total_seconds % 60
    minutes = total_seconds // 60 % 60
    hours = total_seconds // 3600
    return f'{hours:02d}:{minutes:02d}:{seconds:02d}:{frames:02d}'

def _store_name_labels(store_name):
    normalized = _normalize_text(store_name)
    if not normalized:
        raise RuntimeError('REDACTED_432')
    labels = [normalized]
    for suffix in ('REDACTED_433', 'REDACTED_434', 'REDACTED_435', 'REDACTED_436', 'REDACTED_437', 'REDACTED_438', 'REDACTED_439', 'REDACTED_440', 'REDACTED_441', 'REDACTED_442', 'REDACTED_443', 'REDACTED_444'):
        if normalized.endswith(suffix):
            prefix = normalized[:-len(suffix)]
            if len(prefix) >= 2:
                labels.append(prefix)
            break
    return tuple(dict.fromkeys(labels))

def _matching_store_rows(rows, store_name):
    labels = _store_name_labels(store_name)
    return [row for row in rows if any((_text_similarity(row['text'], label) >= 0.68 for label in labels))]

def _privacy_frame_flags(image_path, tracking_target, store_name, *, negative=False):
    rows = _ocr_rows(image_path)
    phone_digits = ''.join(re.findall('REDACTED_393', str(tracking_target)))
    row_digits = [''.join(re.findall('REDACTED_393', row['text'])) for row in rows]
    if phone_digits:
        phone_detected = any((phone_digits in digits or (len(digits) >= 7 and digits in phone_digits) for digits in row_digits))
    else:
        phone_detected = any((len(digits) >= 7 for digits in row_digits))
    store_rows = _matching_store_rows(rows, store_name)
    image = Image.open(image_path).convert('RGB')
    left, top = (round(image.width * 0.4), round(image.height * 0.07))
    right, bottom = (round(image.width * 0.73), round(image.height * 0.55))
    cyan_count = sum((1 for red, green, blue in image.crop((left, top, right, bottom)).getdata() if red < 50 and green > 150 and (blue > 150)))
    result = {'phone_line_unreadable': not phone_detected, 'store_name_readable': bool(store_rows), 'cyan_overlay_present': cyan_count >= 20}
    if negative:
        result.update({'phone_line_absent': not phone_detected, 'stray_mosaic_absent': cyan_count < 20})
    return result

def _paste_numeric_field(rect, relative_x, relative_y, value):
    _native_screen_click(*point(rect, relative_x, relative_y))
    auto.SendKeys('REDACTED_386')
    auto.SetClipboardText(str(int(round(value))))
    auto.SendKeys('REDACTED_387')
    auto.SendKeys('REDACTED_69')

def _visible_playhead_timecode(rows):
    candidates = []
    for row in rows:
        left, top, right, bottom = row['REDACTED_17']
        center_y = (top + bottom) / 2
        if not (500 <= center_y <= 570 and 700 <= left <= 980):
            continue
        for match in re.findall('REDACTED_445', row['text']):
            candidates.append((left, match))
    if not candidates:
        return None
    return min(candidates, key=lambda item: item[0])[1]

def _seek_editor_timecode(rect, timestamp_us, *, evidence_path=None):
    timecode = _timecode_for_us(timestamp_us)
    actual = None
    for attempt in range(2):
        _native_screen_double_click(*point(rect, 810 if attempt else 823, 540))
        auto.SendKeys('REDACTED_386')
        auto.SetClipboardText(timecode)
        auto.SendKeys('REDACTED_387')
        auto.SendKeys('REDACTED_69')
        time.sleep(0.35)
        if evidence_path is None:
            return timecode
        screenshot(rect, evidence_path)
        actual = _visible_playhead_timecode(_ocr_rows(evidence_path, crop_rect=(760, 515, 950, 560), scale=2.0))
        if actual == timecode:
            return timecode
    raise RuntimeError(f"REDACTED_446{timecode}REDACTED_447{actual or 'unreadable'}")

def _timeline_x_for_us(timestamp_us):
    return round(207 + int(timestamp_us) / 1000000 * 27.4)

def _manual_mask_y_from_store_rows(rows, store_name):
    matches = _matching_store_rows(rows, store_name)
    if not matches:
        raise RuntimeError(f'REDACTED_448{store_name!r}REDACTED_449')
    store = min(matches, key=lambda item: item['REDACTED_17'][1])
    target_phone_center_y = int(store['REDACTED_17'][3]) + 11
    return max(-900, min(900, round((289 - target_phone_center_y) / 0.196)))

def _privacy_manual_keyframes_in_one_session(contract, transaction_path, out_dir, timeout=60.0):
    evidence_dir = Path(out_dir).resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    opened = _open_project_exact(contract['project'], evidence_dir / 'REDACTED_450', timeout=timeout, draft_path=contract['draft'])
    raw_rect = opened.get('REDACTED_402')
    if not isinstance(raw_rect, list) or len(raw_rect) != 4:
        raise RuntimeError('REDACTED_451')
    Rect = namedtuple('REDACTED_299', 'REDACTED_300')
    rect = Rect(*map(int, raw_rect))
    if rect.right - rect.left < 1800 or rect.bottom - rect.top < 1000:
        raise RuntimeError('REDACTED_452')
    item = contract['expected_items'][0]
    layout_path = evidence_dir / 'privacy_timeline_layout.png'
    timeline_y = _capture_verified_editor_timeline(rect, layout_path, contract['project'])
    target_select_us = item['timeline_start_us'] + min(500000, max(1, (item['timeline_end_us'] - item['timeline_start_us']) // 2))
    target_select_x = _timeline_x_for_us(target_select_us)
    _native_screen_click(*point(rect, target_select_x, timeline_y))
    _native_screen_click(*point(rect, 238, 58))
    time.sleep(0.5)
    _native_screen_click(*point(rect, 300, 110))
    auto.SendKeys('REDACTED_386')
    auto.SetClipboardText('REDACTED_453')
    auto.SendKeys('REDACTED_387')
    time.sleep(1.0)
    _native_screen_click(*point(rect, 170, 205))
    time.sleep(0.08)
    _native_screen_click(*point(rect, 170, 205))
    time.sleep(1.2)
    effect_y = max(700, timeline_y - 105)
    _native_screen_click(*point(rect, target_select_x, effect_y))
    _native_screen_click(*point(rect, 1780, 110))
    time.sleep(0.5)
    _native_screen_click(*point(rect, 1421, 155))
    _native_screen_click(*point(rect, 1668, 216))
    time.sleep(0.8)
    _seek_editor_timecode(rect, item['checkpoints_us'][0])
    _native_screen_click(*point(rect, 1890, 445))
    _native_screen_click(*point(rect, 1890, 525))
    evidence_states = []
    last_y = 340
    for index, timestamp_us in enumerate(item['checkpoints_us']):
        before_path = evidence_dir / f'privacy_positive_{index:02d}_before.png'
        _seek_editor_timecode(rect, timestamp_us, evidence_path=before_path)
        rows = _ocr_rows(before_path)
        try:
            last_y = _manual_mask_y_from_store_rows(rows, contract['store_name'])
        except RuntimeError:
            if index < 2:
                raise
            last_y = min(900, last_y + 55)
        _paste_numeric_field(rect, 1505, 445, 0)
        _paste_numeric_field(rect, 1624, 445, last_y)
        _paste_numeric_field(rect, 1505, 525, 950)
        _paste_numeric_field(rect, 1624, 525, 110)
        time.sleep(0.45)
        frame_path = evidence_dir / f'privacy_positive_{index:02d}_{timestamp_us}REDACTED_145'
        screenshot(rect, frame_path)
        flags = _privacy_frame_flags(frame_path, item['tracking_target'], contract['store_name'])
        if not flags['phone_line_unreadable'] or not flags['store_name_readable']:
            raise RuntimeError(f'REDACTED_454{timestamp_us}: {flags}')
        evidence_states.append({'timestamp_us': timestamp_us, 'path': str(frame_path), 'bytes': frame_path.stat().st_size, 'modified_ns': frame_path.stat().st_mtime_ns, 'phone_line_unreadable': True, 'store_name_readable': True, 'manual_position_y': last_y, 'manual_position_x': 0, 'manual_width': 950, 'manual_height': 110})
    effect_right_x = _timeline_x_for_us(item['timeline_end_us'])
    default_effect_right_x = _timeline_x_for_us(item['timeline_start_us'] + 3000000)
    _native_screen_drag(*point(rect, default_effect_right_x, effect_y), *point(rect, effect_right_x, effect_y), 0.6)
    _native_screen_click(*point(rect, 1000, 20))
    negative_states = []
    for index, timestamp_us in enumerate(item['negative_checkpoints_us']):
        seek_path = evidence_dir / f'privacy_negative_{index:02d}_seek.png'
        _seek_editor_timecode(rect, timestamp_us, evidence_path=seek_path)
        frame_path = evidence_dir / f'privacy_negative_{index:02d}_{timestamp_us}REDACTED_145'
        screenshot(rect, frame_path)
        flags = _privacy_frame_flags(frame_path, item['tracking_target'], contract['store_name'], negative=True)
        if not flags['phone_line_absent'] or not flags['stray_mosaic_absent'] or (not flags['store_name_readable']):
            raise RuntimeError(f'REDACTED_455{timestamp_us}: {flags}')
        negative_states.append({'timestamp_us': timestamp_us, 'path': str(frame_path), 'bytes': frame_path.stat().st_size, 'modified_ns': frame_path.stat().st_mtime_ns, 'phone_line_absent': True, 'stray_mosaic_absent': True, 'store_name_readable': True})
    auto.SendKeys('REDACTED_329')
    time.sleep(2.0)
    final_path = evidence_dir / 'privacy_manual_keyframes_complete.png'
    screenshot(rect, final_path)
    auto.SendKeys('REDACTED_456')
    time.sleep(2.0)
    if _surface_name() == 'home':
        auto.SendKeys('REDACTED_456')
        time.sleep(3.0)
    transaction_dir = Path(transaction_path).resolve()
    plan_path = Path(contract['plan']).resolve()
    report = {'schema_version': 1, 'REDACTED_457': True, 'feature_name': 'REDACTED_458', 'project': contract['project'], 'transaction': str(transaction_dir), 'plan': {'path': str(plan_path), 'bytes': plan_path.stat().st_size, 'modified_ns': plan_path.stat().st_mtime_ns}, 'expected_items': contract['expected_items'], 'applied_count': 1, 'applied': [{**item, 'tracking_mode': 'jianying_dynamic_tracking', 'manual_keyframes': True, 'full_coverage_passed': True, 'phone_line_unreadable': True, 'store_name_readable': True, 'evidence_states': evidence_states, 'negative_evidence_states': negative_states}], 'final_screenshot': {'path': str(final_path), 'bytes': final_path.stat().st_size, 'modified_ns': final_path.stat().st_mtime_ns}}
    report_path = transaction_dir / 'privacy_tracking_result.json'
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return {**report, 'report': str(report_path), 'requires_external_edit_finish': True}

def _process_image_name(process_id):
    if not process_id:
        return ''
    kernel32 = ctypes.windll.kernel32
    open_process = kernel32.OpenProcess
    open_process.argtypes = [ctypes.wintypes.DWORD, ctypes.wintypes.BOOL, ctypes.wintypes.DWORD]
    open_process.restype = ctypes.wintypes.HANDLE
    query_image = kernel32.QueryFullProcessImageNameW
    query_image.argtypes = [ctypes.wintypes.HANDLE, ctypes.wintypes.DWORD, ctypes.wintypes.LPWSTR, ctypes.POINTER(ctypes.wintypes.DWORD)]
    query_image.restype = ctypes.wintypes.BOOL
    handle = open_process(4096, False, int(process_id))
    if not handle:
        return ''
    try:
        buffer = ctypes.create_unicode_buffer(32768)
        size = ctypes.wintypes.DWORD(len(buffer))
        if not query_image(handle, 0, buffer, ctypes.byref(size)):
            return ''
        return Path(buffer.value).name.casefold()
    finally:
        kernel32.CloseHandle(handle)

def _terminate_verified_screensaver(process_id):
    if _process_image_name(process_id) != 'screensaverplayer.exe':
        return False
    kernel32 = ctypes.windll.kernel32
    open_process = kernel32.OpenProcess
    open_process.argtypes = [ctypes.wintypes.DWORD, ctypes.wintypes.BOOL, ctypes.wintypes.DWORD]
    open_process.restype = ctypes.wintypes.HANDLE
    handle = open_process(1 | 4096, False, int(process_id))
    if not handle:
        return False
    try:
        if not kernel32.TerminateProcess(handle, 0):
            return False
        kernel32.WaitForSingleObject(handle, 3000)
        return True
    finally:
        kernel32.CloseHandle(handle)

def _prepare_interactive_desktop():
    ctypes.windll.kernel32.SetThreadExecutionState(2147483648 | 1 | 2)
    foreground = ctypes.windll.user32.GetForegroundWindow()
    process_id = ctypes.wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(foreground, ctypes.byref(process_id))
    if _process_image_name(process_id.value) != 'screensaverplayer.exe':
        return
    ctypes.windll.user32.keybd_event(27, 0, 0, 0)
    ctypes.windll.user32.keybd_event(27, 0, 2, 0)
    time.sleep(0.5)
    if ctypes.windll.user32.GetForegroundWindow() == foreground:
        ctypes.windll.user32.PostMessageW(foreground, 16, 0, 0)
        time.sleep(1.0)
    if ctypes.windll.user32.GetForegroundWindow() == foreground:
        _terminate_verified_screensaver(process_id.value)
        time.sleep(1.0)

def _visible_jianying_native_windows():
    editor_matches = []
    home_matches = []
    restorable_main_matches = []
    export_matches = []
    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def visit(candidate, _lparam):
        if not ctypes.windll.user32.IsWindowVisible(candidate):
            return True
        title_len = ctypes.windll.user32.GetWindowTextLengthW(candidate)
        title = ctypes.create_unicode_buffer(title_len + 1)
        ctypes.windll.user32.GetWindowTextW(candidate, title, title_len + 1)
        class_name = ctypes.create_unicode_buffer(256)
        ctypes.windll.user32.GetClassNameW(candidate, class_name, 256)
        raw = ctypes.wintypes.RECT()
        ctypes.windll.user32.GetWindowRect(candidate, ctypes.byref(raw))
        is_full_size = raw.right - raw.left >= 1000 and raw.bottom - raw.top >= 700
        if title.value in WINDOW_TITLES and (class_name.value in WINDOW_CLASSES or class_name.value.startswith(WINDOW_CLASS_PREFIXES)) and is_full_size:
            if class_name.value.startswith('REDACTED_5'):
                editor_matches.append(candidate)
            else:
                home_matches.append(candidate)
        elif title.value == 'REDACTED_7' and class_name.value == 'REDACTED_1':
            restorable_main_matches.append(candidate)
        elif title.value.startswith('REDACTED_106') and class_name.value.startswith(('Qt', 'REDACTED_151')) and (raw.right - raw.left >= 500) and (raw.bottom - raw.top >= 400):
            export_pid = ctypes.wintypes.DWORD()
            ctypes.windll.user32.GetWindowThreadProcessId(candidate, ctypes.byref(export_pid))
            if _process_image_name(export_pid.value) == 'jianyingpro.exe':
                export_matches.append(candidate)
        return True
    ctypes.windll.user32.EnumWindows(enum_proc(visit), 0)
    return (editor_matches, home_matches, restorable_main_matches, export_matches)

def _refresh_foreground_jianying_handles(foreground, verified, *, preferred_export_hwnd=None):
    if preferred_export_hwnd is not None or int(foreground or 0) in verified:
        return verified
    editors, homes, restorable, exports = _visible_jianying_native_windows()
    if len(editors) > 1:
        raise RuntimeError('REDACTED_459')
    current = {int(hwnd) for hwnd in editors + homes + restorable + exports}
    if int(foreground or 0) not in current:
        return verified
    pid = ctypes.wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(foreground, ctypes.byref(pid))
    if _process_image_name(pid.value) != 'jianyingpro.exe':
        return verified
    return current

def get_window(*, preferred_export_hwnd=None, activate=True):
    check_jianying_producer_deadline()
    if activate:
        _prepare_interactive_desktop()
    process_hwnd = 0
    window = None
    editor_matches, home_matches, restorable_main_matches, export_matches = _visible_jianying_native_windows()
    if len(editor_matches) > 1:
        raise RuntimeError('REDACTED_460')
    if preferred_export_hwnd is not None:
        if int(preferred_export_hwnd) not in {int(item) for item in export_matches}:
            raise RuntimeError('REDACTED_461')
        matches = [int(preferred_export_hwnd)]
    else:
        matches = editor_matches or home_matches or restorable_main_matches
    if matches:
        try:
            control = auto.ControlFromHandle(matches[0])
            if control is not None:
                window = auto.WindowControl(element=control.Element)
        except (OSError, COMError, RuntimeError, AttributeError):
            window = None
    else:
        try:
            process_hwnds = subprocess.run(['powershell', 'REDACTED_462', 'REDACTED_463', 'REDACTED_464'], capture_output=True, text=True, check=False, timeout=MAX_UI_ACQUIRE_SECONDS).stdout.strip()
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError('REDACTED_465') from exc
        process_hwnd = int(process_hwnds) if process_hwnds.isdigit() else 0
    hwnd = matches[0] if matches else process_hwnd
    if not hwnd:
        raise RuntimeError('REDACTED_466')
    if not activate:
        raw_rect = ctypes.wintypes.RECT()
        if not ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(raw_rect)):
            raise RuntimeError('REDACTED_467')
        Rect = namedtuple('REDACTED_299', 'REDACTED_300')
        if window is None:
            window = namedtuple('REDACTED_468', 'REDACTED_316')(int(hwnd))
        return (window, Rect(raw_rect.left, raw_rect.top, raw_rect.right, raw_rect.bottom))
    foreground_hwnd = ctypes.windll.user32.GetForegroundWindow()
    if int(foreground_hwnd or 0) == int(hwnd) and (preferred_export_hwnd is not None or ctypes.windll.user32.IsZoomed(hwnd)):
        raw_rect = ctypes.wintypes.RECT()
        if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(raw_rect)) and int(ctypes.windll.user32.GetForegroundWindow() or 0) == int(hwnd):
            Rect = namedtuple('REDACTED_299', 'REDACTED_300')
            return (window, Rect(raw_rect.left, raw_rect.top, raw_rect.right, raw_rect.bottom))
    current_thread = ctypes.windll.kernel32.GetCurrentThreadId()
    foreground_thread = ctypes.windll.user32.GetWindowThreadProcessId(foreground_hwnd, None)
    target_thread = ctypes.windll.user32.GetWindowThreadProcessId(hwnd, None)
    attached_threads = []
    for thread_id in (foreground_thread, target_thread):
        if thread_id and thread_id != current_thread and (thread_id not in attached_threads):
            ctypes.windll.user32.AttachThreadInput(current_thread, thread_id, True)
            attached_threads.append(thread_id)
    try:
        ctypes.windll.user32.ShowWindow(hwnd, 9 if preferred_export_hwnd is not None else 3)
        ctypes.windll.user32.BringWindowToTop(hwnd)
        ctypes.windll.user32.keybd_event(18, 0, 0, 0)
        ctypes.windll.user32.keybd_event(18, 0, 2, 0)
        ctypes.windll.user32.SetForegroundWindow(hwnd)
    finally:
        for thread_id in reversed(attached_threads):
            ctypes.windll.user32.AttachThreadInput(current_thread, thread_id, False)
    verified_jianying_handles = {int(item) for item in editor_matches + home_matches + restorable_main_matches + export_matches}
    if process_hwnd:
        verified_jianying_handles.add(int(process_hwnd))
    if preferred_export_hwnd is not None:
        verified_jianying_handles = {int(preferred_export_hwnd)}
    time.sleep(0.25)
    final_foreground = ctypes.windll.user32.GetForegroundWindow()
    verified_jianying_handles = _refresh_foreground_jianying_handles(final_foreground, verified_jianying_handles, preferred_export_hwnd=preferred_export_hwnd)
    if int(final_foreground or 0) not in verified_jianying_handles:
        final_pid = ctypes.wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(final_foreground, ctypes.byref(final_pid))
        final_title_len = ctypes.windll.user32.GetWindowTextLengthW(final_foreground)
        final_title = ctypes.create_unicode_buffer(final_title_len + 1)
        ctypes.windll.user32.GetWindowTextW(final_foreground, final_title, final_title_len + 1)
        final_class = ctypes.create_unicode_buffer(256)
        ctypes.windll.user32.GetClassNameW(final_foreground, final_class, 256)
        if final_class.value == 'REDACTED_469' and (not final_title.value):
            final_foreground = hwnd
        else:
            raise RuntimeError(f'REDACTED_470{int(hwnd)}REDACTED_471{int(final_foreground or 0)}REDACTED_472{int(final_pid.value)}REDACTED_473{final_title.value!r}REDACTED_474{final_class.value!r}')
    hwnd = final_foreground
    try:
        if window is None or int(window.NativeWindowHandle or 0) != int(hwnd):
            control = auto.ControlFromHandle(hwnd)
            window = auto.WindowControl(element=control.Element) if control is not None else None
    except (OSError, COMError, RuntimeError, AttributeError):
        window = None
    raw_rect = ctypes.wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(raw_rect))
    Rect = namedtuple('REDACTED_299', 'REDACTED_300')
    rect = Rect(raw_rect.left, raw_rect.top, raw_rect.right, raw_rect.bottom)
    return (window, rect)

def _dismiss_jianying_startup_notice():
    notice = next((control for control in _jianying_owned_controls() if str(control.Name or '') == 'REDACTED_8' and str(control.ClassName or '').startswith('REDACTED_152')), None)
    if notice is None:
        return
    hwnd = int(notice.NativeWindowHandle or 0)
    pid = ctypes.wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not hwnd or _process_image_name(pid.value) != 'jianyingpro.exe':
        raise RuntimeError('REDACTED_475')
    ctypes.windll.user32.PostMessageW(hwnd, 16, 0, 0)
    deadline = time.monotonic() + 5.0
    while ctypes.windll.user32.IsWindowVisible(hwnd):
        if time.monotonic() >= deadline:
            raise RuntimeError('REDACTED_476')
        time.sleep(0.1)

def _ensure_jianying_window(timeout=MAX_UI_ACQUIRE_SECONDS):
    global _JIANYING_LAUNCHED_BY_THIS_PROCESS
    _dismiss_jianying_startup_notice()
    try:
        return get_window()
    except RuntimeError as exc:
        if 'REDACTED_477' not in str(exc):
            raise
    launcher = _launch_jianying()
    _JIANYING_LAUNCHED_BY_THIS_PROCESS = True
    _emit_progress('jianying_launch_requested', timeout_seconds=float(timeout), launcher=str(launcher))
    deadline = time.monotonic() + float(timeout)
    last_error = 'REDACTED_466'
    while time.monotonic() < deadline:
        try:
            _dismiss_jianying_startup_notice()
            return get_window()
        except RuntimeError as exc:
            last_error = str(exc)
            time.sleep(1.0)
    raise RuntimeError(f'REDACTED_478{timeout:.0f}REDACTED_479{last_error}')

def _close_jianying_started_by_this_process():
    if not (_JIANYING_LAUNCHED_BY_THIS_PROCESS or _EXPORT_STARTED_BY_THIS_PROCESS):
        return
    try:
        if _surface_name() != 'home':
            return
        proof = _jianying_draft_lock_proof(Path(os.environ.get('TEMP', '.')) / 'REDACTED_480')
        if proof['open_draft_locks']:
            return
        window, _rect = get_window()
        idle_image = Path(os.environ.get('TEMP', '.')) / 'jianying_owner_idle_exit.png'
        screenshot(_rect, idle_image)
        if _visible_surface_from_rows(_ocr_rows(idle_image)) != 'home':
            return
        hwnd = int(window.NativeWindowHandle or 0) if window is not None else 0
        if hwnd:
            ctypes.windll.user32.PostMessageW(hwnd, 16, 0, 0)
    except (RuntimeError, LookupError, OSError):
        pass

def point(rect, x, y):
    return (int(rect.left + x), int(rect.top + y))

def _native_click_user32():
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    user32.GetForegroundWindow.restype = ctypes.wintypes.HWND
    user32.GetForegroundWindow.argtypes = []
    user32.WindowFromPoint.restype = ctypes.wintypes.HWND
    user32.WindowFromPoint.argtypes = [ctypes.wintypes.POINT]
    user32.GetAncestor.restype = ctypes.wintypes.HWND
    user32.GetAncestor.argtypes = [ctypes.wintypes.HWND, ctypes.wintypes.UINT]
    user32.GetWindow.restype = ctypes.wintypes.HWND
    user32.GetWindow.argtypes = [ctypes.wintypes.HWND, ctypes.wintypes.UINT]
    user32.BringWindowToTop.restype = ctypes.wintypes.BOOL
    user32.BringWindowToTop.argtypes = [ctypes.wintypes.HWND]
    user32.SetForegroundWindow.restype = ctypes.wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [ctypes.wintypes.HWND]
    return user32

def _native_screen_click(x, y, *, expected_hwnd=None):
    user32 = _native_click_user32()
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.05)
    if expected_hwnd is not None:
        expected_hwnd = int(expected_hwnd)
        for _ in range(6):
            foreground = int(user32.GetForegroundWindow() or 0)
            if foreground == expected_hwnd:
                break
            if foreground:
                raise RuntimeError('REDACTED_481')
            user32.BringWindowToTop(expected_hwnd)
            user32.SetForegroundWindow(expected_hwnd)
            time.sleep(0.05)
        else:
            raise RuntimeError('REDACTED_482')
    if expected_hwnd is not None:
        hit = user32.WindowFromPoint(ctypes.wintypes.POINT(int(x), int(y)))
        hit_root = int(user32.GetAncestor(hit, 2) or 0)
        if hit_root != int(expected_hwnd):
            raise RuntimeError(f'REDACTED_483{int(expected_hwnd)}REDACTED_484{hit_root}REDACTED_485{int(x)},{int(y)})')
    user32.mouse_event(2, 0, 0, 0, 0)
    user32.mouse_event(4, 0, 0, 0, 0)

def _native_ctrl_shortcut(virtual_key):
    user32 = ctypes.windll.user32
    key_up = 2
    control = 17
    key = int(virtual_key)
    user32.keybd_event(control, 0, 0, 0)
    user32.keybd_event(key, 0, 0, 0)
    user32.keybd_event(key, 0, key_up, 0)
    user32.keybd_event(control, 0, key_up, 0)

def _native_screen_double_click(x, y, interval=0.08):
    user32 = ctypes.windll.user32
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.05)
    user32.mouse_event(2, 0, 0, 0, 0)
    user32.mouse_event(4, 0, 0, 0, 0)
    time.sleep(min(max(float(interval), 0.04), 0.2))
    user32.mouse_event(2, 0, 0, 0, 0)
    user32.mouse_event(4, 0, 0, 0, 0)

def _native_screen_drag(from_x, from_y, to_x, to_y, duration=0.8):
    user32 = ctypes.windll.user32
    start_x, start_y = (int(from_x), int(from_y))
    end_x, end_y = (int(to_x), int(to_y))
    seconds = max(0.04, float(duration))
    steps = max(2, int(seconds / 0.04))
    user32.SetCursorPos(start_x, start_y)
    time.sleep(0.05)
    user32.mouse_event(2, 0, 0, 0, 0)
    try:
        for index in range(1, steps + 1):
            ratio = index / steps
            x = round(start_x + (end_x - start_x) * ratio)
            y = round(start_y + (end_y - start_y) * ratio)
            user32.SetCursorPos(x, y)
            time.sleep(seconds / steps)
    finally:
        user32.mouse_event(4, 0, 0, 0, 0)

def _native_dialog_text_values(root, max_depth=8):
    values = []
    pending = [(root, 0)]
    while pending:
        control, depth = pending.pop()
        try:
            name = str(control.Name or '').strip()
            if name:
                values.append(name)
        except (OSError, COMError):
            pass
        try:
            value = str(control.GetValuePattern().Value or '').strip()
            if value:
                values.append(value)
        except (OSError, COMError, RuntimeError, AttributeError):
            pass
        if depth >= max_depth:
            continue
        try:
            pending.extend(((child, depth + 1) for child in control.GetChildren()))
        except (OSError, COMError, RuntimeError, AttributeError):
            continue
    return values

def _dialog_proves_current_folder(dialog, folder):
    target = str(Path(folder).resolve()).replace('/', '\\').rstrip('\\').casefold()
    for value in _native_dialog_text_values(dialog):
        normalized = str(value).replace('/', '\\').rstrip('\\').casefold()
        if target in normalized:
            return True
    return False

def _current_export_folder_picker():
    parent = auto.WindowControl(searchDepth=1, Name='REDACTED_7')
    candidate = parent.WindowControl(Name='REDACTED_486', ClassName='REDACTED_487', searchDepth=3)
    if not candidate.Exists(0.1):
        return None
    hwnd = int(candidate.NativeWindowHandle or 0)
    pid = ctypes.wintypes.DWORD()
    if not hwnd:
        raise RuntimeError('REDACTED_488')
    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if _process_image_name(pid.value) != 'jianyingpro.exe':
        raise RuntimeError('REDACTED_489')
    return candidate

def _commit_native_folder_picker(folder, timeout=5.0):
    target = Path(folder).resolve()
    if not target.is_dir():
        raise RuntimeError(f'REDACTED_490{target}')
    deadline = time.monotonic() + float(timeout)
    dialog = None
    while time.monotonic() < deadline:
        candidate = _current_export_folder_picker()
        if candidate is not None:
            dialog = candidate
            break
        time.sleep(0.1)
    if dialog is None:
        raise RuntimeError('REDACTED_491')
    target_text = str(target)
    target_normalized = target_text.replace('/', '\\').rstrip('\\').casefold()
    address_verified = False
    last_observed = ''
    for attempt in range(3):
        dialog.SetActive()
        auto.SendKeys('REDACTED_492')
        time.sleep(0.3)
        focused = auto.GetFocusedControl()
        try:
            value_pattern = focused.GetValuePattern()
            value_pattern.SetValue(target_text)
            time.sleep(0.2)
            last_observed = str(value_pattern.Value or '').strip()
        except (OSError, COMError, RuntimeError, AttributeError):
            auto.SendKeys('REDACTED_386')
            auto.SetClipboardText(target_text)
            auto.SendKeys('REDACTED_387')
            time.sleep(0.3)
            auto.SendKeys('REDACTED_386')
            sentinel = f'__jianying_folder_probe_{attempt}__'
            auto.SetClipboardText(sentinel)
            auto.SendKeys('REDACTED_493')
            copy_deadline = time.monotonic() + 1.0
            while time.monotonic() < copy_deadline:
                last_observed = str(auto.GetClipboardText() or '').strip()
                if last_observed != sentinel:
                    break
                time.sleep(0.05)
        observed_normalized = last_observed.replace('/', '\\').rstrip('\\').casefold()
        if observed_normalized == target_normalized:
            address_verified = True
            break
        if _dialog_proves_current_folder(dialog, target):
            address_verified = True
            break
        time.sleep(0.2)
    if not address_verified:
        raise RuntimeError(f'REDACTED_494{target_text!r}REDACTED_495{last_observed!r}')
    auto.SendKeys('REDACTED_69')
    navigation_deadline = time.monotonic() + float(timeout)
    while time.monotonic() < navigation_deadline:
        if not dialog.Exists(0.1):
            raise RuntimeError('REDACTED_496')
        if _dialog_proves_current_folder(dialog, target):
            break
        time.sleep(0.15)
    else:
        raise RuntimeError(f'REDACTED_497{target}')

    def invoke_choose(current):
        choose = current.ButtonControl(Name='REDACTED_498', searchDepth=4)
        if not choose.Exists(0.5):
            raise RuntimeError('REDACTED_499')
        choose.GetInvokePattern().Invoke()
    close_deadline = time.monotonic() + float(timeout)
    next_invoke_at = 0.0
    while time.monotonic() < close_deadline:
        fresh = _current_export_folder_picker()
        if fresh is None:
            return str(target)
        if time.monotonic() >= next_invoke_at:
            if not _dialog_proves_current_folder(fresh, target):
                raise RuntimeError('REDACTED_500')
            invoke_choose(fresh)
            next_invoke_at = time.monotonic() + 1.0
        time.sleep(0.1)
    if _current_export_folder_picker() is None:
        return str(target)
    raise RuntimeError('REDACTED_501')

def _paste_and_verify_focused_text(text, focus_point, attempts=3):
    x, y = focus_point
    for attempt in range(attempts):
        if attempt == 0:
            auto.Click(x, y)
        else:
            _native_screen_double_click(x, y)
        focused = auto.GetFocusedControl()
        try:
            value_pattern = focused.GetValuePattern()
            value_pattern.SetValue(text)
            time.sleep(0.2)
            if str(value_pattern.Value or '') == text:
                return {'value': text, 'method': 'focused_value_pattern'}
        except (OSError, COMError, RuntimeError, AttributeError):
            pass
        _native_ctrl_shortcut(65)
        auto.SetClipboardText(text)
        _native_ctrl_shortcut(86)
        time.sleep(0.45)
        _native_screen_click(x - 170, y)
        time.sleep(0.25)
        crop = ImageGrab.grab(bbox=(int(x - 105), int(y - 18), int(x + 105), int(y + 18)), all_screens=True)
        padded = Image.new(crop.mode, (crop.width, 144), crop.getpixel((0, 0)))
        padded.paste(crop, (0, (padded.height - crop.height) // 2))
        ocr = _ocr_engine()(padded)
        visible = ''.join((str(value) for value in ocr.txts or ()))
        if visible.strip() == text:
            return {'value': visible.strip(), 'method': 'visible_field_exact'}
        _native_screen_double_click(x, y)
        _native_ctrl_shortcut(65)
        time.sleep(0.1)
        sentinel = f'__jianying_clipboard_probe_{attempt}__'
        auto.SetClipboardText(sentinel)
        _native_ctrl_shortcut(67)
        copy_deadline = time.monotonic() + 1.0
        while time.monotonic() < copy_deadline:
            observed = str(auto.GetClipboardText() or '')
            if observed != sentinel:
                if observed == text:
                    _native_screen_click(x - 170, y)
                    return {'value': observed, 'method': 'focused_clipboard_exact'}
                break
            time.sleep(0.05)
        time.sleep(0.2)
    raise RuntimeError('REDACTED_502')

def screenshot(rect, output):
    path = Path(output).resolve()
    analysis_root = Path(__file__).resolve().parents[1] / 'analysis'
    if path.parent == analysis_root:
        raise RuntimeError('REDACTED_503')
    path.parent.mkdir(parents=True, exist_ok=True)
    _window, rect = get_window()
    image = ImageGrab.grab(bbox=(int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)), all_screens=True)
    image.save(path)
    return str(path)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('REDACTED_504', help='REDACTED_505')
    parser.add_argument('REDACTED_506', choices=sorted(OPERATION_STAGES), help='REDACTED_507')
    sub = parser.add_subparsers(dest='command', required=True)
    shot = sub.add_parser('screenshot')
    shot.add_argument('REDACTED_508', required=True)
    click = sub.add_parser('click')
    click.add_argument('x', type=int)
    click.add_argument('y', type=int)
    click.add_argument('REDACTED_509', action='store_true')
    click.add_argument('REDACTED_510', action='store_true')
    click.add_argument('REDACTED_511', action='store_true')
    click.add_argument('REDACTED_512', action='store_true')
    click.add_argument('REDACTED_513', type=float, default=0.6)
    click.add_argument('REDACTED_508')
    move = sub.add_parser('move')
    move.add_argument('x', type=int)
    move.add_argument('y', type=int)
    move.add_argument('REDACTED_513', type=float, default=0.6)
    move.add_argument('REDACTED_508')
    drag = sub.add_parser('drag')
    drag.add_argument('from_x', type=int)
    drag.add_argument('from_y', type=int)
    drag.add_argument('to_x', type=int)
    drag.add_argument('to_y', type=int)
    drag.add_argument('REDACTED_514', type=float, default=0.8)
    drag.add_argument('REDACTED_513', type=float, default=1.0)
    drag.add_argument('REDACTED_508')
    scroll = sub.add_parser('scroll')
    scroll.add_argument('x', type=int)
    scroll.add_argument('y', type=int)
    scroll.add_argument('amount', type=int)
    scroll.add_argument('REDACTED_513', type=float, default=0.8)
    scroll.add_argument('REDACTED_508')
    paste = sub.add_parser('paste')
    paste.add_argument('x', type=int)
    paste.add_argument('y', type=int)
    paste.add_argument('text')
    paste.add_argument('REDACTED_515', action='store_true')
    paste.add_argument('REDACTED_513', type=float, default=1.0)
    paste.add_argument('REDACTED_508')
    paste_focused = sub.add_parser('REDACTED_516')
    paste_focused.add_argument('text')
    paste_focused.add_argument('REDACTED_515', action='store_true')
    paste_focused.add_argument('REDACTED_513', type=float, default=1.0)
    paste_focused.add_argument('REDACTED_508')
    favorite = sub.add_parser('favorite')
    favorite.add_argument('tile_x', type=int)
    favorite.add_argument('tile_y', type=int)
    favorite.add_argument('star_x', type=int)
    favorite.add_argument('star_y', type=int)
    favorite.add_argument('REDACTED_513', type=float, default=0.8)
    favorite.add_argument('REDACTED_508')
    key = sub.add_parser('key')
    key.add_argument('keys')
    key.add_argument('REDACTED_513', type=float, default=0.5)
    key.add_argument('REDACTED_508')
    export_plan = sub.add_parser('REDACTED_202')
    export_plan.add_argument('REDACTED_517', type=Path, required=True)
    export_plan.add_argument('REDACTED_513', type=float, default=2.0)
    export_plan.add_argument('REDACTED_518', type=float, default=0.1)
    export_plan.add_argument('REDACTED_519', type=Path, required=True)
    export_plan.add_argument('REDACTED_520', action='store_true', help='REDACTED_521')
    export_plan.add_argument('REDACTED_522', action='store_true', help=argparse.SUPPRESS)
    export_plan.add_argument('REDACTED_523', action='store_true', help=argparse.SUPPRESS)
    probe_smart = sub.add_parser('REDACTED_524')
    probe_smart.add_argument('REDACTED_525', type=int)
    probe_smart.add_argument('REDACTED_526', type=int)
    probe_smart.add_argument('REDACTED_513', type=float, default=0.8)
    probe_smart.add_argument('REDACTED_508', required=True)
    smart_segment = sub.add_parser('REDACTED_527')
    smart_segment.add_argument('REDACTED_528', type=Path, required=True)
    smart_segment.add_argument('REDACTED_525', type=int)
    smart_segment.add_argument('REDACTED_526', type=int)
    smart_segment.add_argument('REDACTED_513', type=float, default=1.5)
    smart_segment.add_argument('REDACTED_529', type=float, default=45.0)
    smart_segment.add_argument('REDACTED_519', type=Path, required=True)
    open_project = sub.add_parser('REDACTED_450')
    open_project.add_argument('REDACTED_530', required=True)
    open_project.add_argument('REDACTED_529', type=float, default=MAX_PROJECT_OPEN_SECONDS)
    open_project.add_argument('REDACTED_519', type=Path, required=True)
    privacy_keyframes = sub.add_parser('REDACTED_531')
    privacy_keyframes.add_argument('REDACTED_517', type=Path, required=True)
    privacy_keyframes.add_argument('REDACTED_528', type=Path, required=True)
    privacy_keyframes.add_argument('REDACTED_529', type=float, default=60.0)
    privacy_keyframes.add_argument('REDACTED_519', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'key' and (re.search('REDACTED_532', args.keys, re.IGNORECASE) or args.keys.startswith(('!', '^', '+'))):
        parser.error('REDACTED_533')
    if args.command == 'REDACTED_202':
        args.wait = _validate_export_settle_wait(args.wait)
        if args.stages_resolved_by_parent and (not inherited_package_operation(args.package or '')):
            parser.error('REDACTED_534')
        if args.preflight_contract_from_stdin and (not args.stages_resolved_by_parent or not inherited_package_operation(args.package or '')):
            parser.error('REDACTED_535')
    active = None
    export_contract = None
    export_autosave_transaction = None
    export_native_finish_before = None
    privacy_keyframe_contract = None
    open_project_draft = None
    if args.command != 'screenshot':
        if not args.package or not args.operation:
            parser.error('REDACTED_536')
        active = guard_package(args.package, args.operation)
    if args.command == 'REDACTED_202':
        if args.operation != 'render':
            parser.error('REDACTED_537')
        if args.preflight_contract_from_stdin:
            try:
                parent_contract = json.loads(sys.stdin.read())
            except json.JSONDecodeError as exc:
                raise RuntimeError(f'REDACTED_538{exc}') from exc
            export_contract = _reuse_parent_export_contract(args.plan, active, parent_contract)
        else:
            export_contract = _plan_export_contract(args.plan, active, stages_already_resolved=args.stages_resolved_by_parent)
        export_native_finish_before = export_contract.pop('_native_finish_before')
        export_contract.pop('_registered_project_before', None)
        export_contract.pop('_plan_identity', None)
        export_contract.pop('_build_result_identity', None)
        recovered = _recover_native_staging_export(export_contract, args.duration_tolerance)
        if recovered is not None:
            print(json.dumps(recovered, ensure_ascii=False))
            return
        export_autosave_transaction = _prepare_export_autosave_transaction(export_contract, args.out_dir)
    if args.command == 'REDACTED_531':
        if args.operation != 'build':
            parser.error('REDACTED_539')
        privacy_keyframe_contract = _privacy_manual_keyframes_contract(args.plan, active, args.transaction)
    if args.command == 'REDACTED_450':
        open_project_draft = _registered_draft_for_project(active, args.name)
    _, rect = _ensure_jianying_window() if args.command in {'REDACTED_202', 'REDACTED_450', 'REDACTED_531'} else get_window()
    result = {'ok': True, 'command': args.command, 'window': {'left': int(rect.left), 'top': int(rect.top), 'width': int(rect.right - rect.left), 'height': int(rect.bottom - rect.top)}}
    if args.command == 'screenshot':
        result['screenshot'] = screenshot(rect, args.out)
    elif args.command == 'REDACTED_450':
        started_at = time.monotonic()
        result.update(_open_project_exact(args.name, args.out_dir, timeout=args.timeout, draft_path=open_project_draft))
        result['elapsed_seconds'] = round(time.monotonic() - started_at, 3)
    elif args.command == 'REDACTED_531':
        if not 10.0 <= args.timeout <= 180.0:
            raise RuntimeError('REDACTED_540')
        started_at = time.monotonic()
        result.update(_privacy_manual_keyframes_in_one_session(privacy_keyframe_contract, args.transaction, args.out_dir, timeout=args.timeout))
        result['elapsed_seconds'] = round(time.monotonic() - started_at, 3)
    elif args.command == 'REDACTED_524':
        started_at = time.monotonic()
        result.update(_probe_smart_features(rect, args.out, target_x=args.target_x, target_y=args.target_y, wait=args.wait))
        result['elapsed_seconds'] = round(time.monotonic() - started_at, 3)
    elif args.command == 'REDACTED_527':
        if not 5.0 <= args.timeout <= 90.0:
            raise RuntimeError('REDACTED_541')
        transaction_dir, manifest, draft_target = _prepared_external_edit(args.transaction)
        output_dir = args.out_dir.resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        menu_path = output_dir / 'smart_segment_menu.png'
        started_at = time.monotonic()
        probe = _probe_smart_features(rect, menu_path, target_x=args.target_x, target_y=args.target_y, wait=args.wait, keep_open=True)
        before_rows = _ocr_rows(probe['before_screenshot'])
        project_similarity = _screen_matches_draft(before_rows, draft_target.name)
        if project_similarity < 0.72:
            auto.SendKeys('REDACTED_84')
            raise RuntimeError(f'REDACTED_542{draft_target.name}REDACTED_543{project_similarity:.3f}')
        feature = probe['features']['smart_segment']
        if not feature.get('visible'):
            auto.SendKeys('REDACTED_84')
            raise RuntimeError('REDACTED_544')
        if not feature.get('enabled'):
            auto.SendKeys('REDACTED_84')
            raise RuntimeError('REDACTED_545')
        left, top, right, bottom = feature['REDACTED_17']
        relative_x = round((left + right) / 2)
        relative_y = round((top + bottom) / 2)
        click_x, click_y = point(rect, relative_x, relative_y)
        auto.Click(click_x, click_y)
        time.sleep(args.wait)
        after_path = output_dir / 'smart_segment_after.png'
        screenshot(rect, after_path)
        after_rows = _ocr_rows(after_path)
        progress_terms = ('REDACTED_546', 'REDACTED_547', 'REDACTED_548', 'REDACTED_549', 'REDACTED_550')
        progress_visible = any((max((_text_similarity(row['text'], term) for term in progress_terms)) >= 0.75 for row in after_rows))
        wait_state = 'triggered_no_visible_progress'
        deadline = time.monotonic() + args.timeout
        while progress_visible and time.monotonic() < deadline:
            time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
            screenshot(rect, after_path)
            after_rows = _ocr_rows(after_path)
            progress_visible = any((max((_text_similarity(row['text'], term) for term in progress_terms)) >= 0.75 for row in after_rows))
            wait_state = 'ui_wait_finished' if not progress_visible else 'ui_waiting'
        if progress_visible:
            wait_state = 'ui_wait_timeout'
        result.update(probe)
        result.update({'invoked_feature': feature, 'click_point': [click_x, click_y], 'after_screenshot': str(after_path), 'wait_state': wait_state, 'transaction_dir': str(transaction_dir), 'draft': str(draft_target), 'project_similarity': round(project_similarity, 4), 'requires_external_edit_finish': True, 'elapsed_seconds': round(time.monotonic() - started_at, 3), 'transaction_status': manifest.get('status')})
    elif args.command == 'click':
        x, y = point(rect, args.x, args.y)
        modifiers = []
        if args.ctrl:
            modifiers.append(auto.Keys.VK_CONTROL)
        if args.shift:
            modifiers.append(auto.Keys.VK_SHIFT)
        try:
            for key_code in modifiers:
                auto.PressKey(key_code)
            if args.right:
                auto.RightClick(x, y)
            else:
                auto.Click(x, y)
            if args.double and (not args.right):
                time.sleep(0.08)
                auto.Click(x, y)
        finally:
            for key_code in reversed(modifiers):
                auto.ReleaseKey(key_code)
        time.sleep(args.wait)
        result['point'] = [x, y]
        if args.out:
            result['screenshot'] = screenshot(rect, args.out)
    elif args.command == 'move':
        x, y = point(rect, args.x, args.y)
        auto.MoveTo(x, y, 0.2)
        time.sleep(args.wait)
        result['point'] = [x, y]
        if args.out:
            result['screenshot'] = screenshot(rect, args.out)
    elif args.command == 'drag':
        from_x, from_y = point(rect, args.from_x, args.from_y)
        to_x, to_y = point(rect, args.to_x, args.to_y)
        _native_screen_drag(from_x, from_y, to_x, to_y, args.duration)
        time.sleep(args.wait)
        result['from_point'] = [from_x, from_y]
        result['to_point'] = [to_x, to_y]
        if args.out:
            result['screenshot'] = screenshot(rect, args.out)
    elif args.command == 'scroll':
        x, y = point(rect, args.x, args.y)
        auto.MoveTo(x, y, 0.2)
        if args.amount > 0:
            auto.WheelUp(args.amount)
        else:
            auto.WheelDown(-args.amount)
        time.sleep(args.wait)
        result['point'] = [x, y]
        result['amount'] = args.amount
        if args.out:
            result['screenshot'] = screenshot(rect, args.out)
    elif args.command == 'paste':
        x, y = point(rect, args.x, args.y)
        auto.Click(x, y)
        auto.SendKeys('REDACTED_386')
        auto.SetClipboardText(args.text)
        auto.SendKeys('REDACTED_387')
        if args.enter:
            auto.SendKeys('REDACTED_69')
        time.sleep(args.wait)
        result['point'] = [x, y]
        result['text'] = args.text
        if args.out:
            result['screenshot'] = screenshot(rect, args.out)
    elif args.command == 'REDACTED_516':
        auto.SendKeys('REDACTED_386')
        auto.SetClipboardText(args.text)
        auto.SendKeys('REDACTED_387')
        if args.enter:
            auto.SendKeys('REDACTED_69')
        time.sleep(args.wait)
        result['text'] = args.text
        if args.out:
            result['screenshot'] = screenshot(rect, args.out)
    elif args.command == 'favorite':
        tile_x, tile_y = point(rect, args.tile_x, args.tile_y)
        star_x, star_y = point(rect, args.star_x, args.star_y)
        auto.MoveTo(tile_x, tile_y, 0.2)
        time.sleep(0.35)
        auto.Click(star_x, star_y)
        time.sleep(args.wait)
        result['tile_point'] = [tile_x, tile_y]
        result['star_point'] = [star_x, star_y]
        if args.out:
            result['screenshot'] = screenshot(rect, args.out)
    elif args.command == 'key':
        auto.SendKeys(args.keys, charMode=False)
        time.sleep(args.wait)
        if args.out:
            result['screenshot'] = screenshot(rect, args.out)
    elif args.command == 'REDACTED_202':
        output_dir = args.out_dir.resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        initial_surface = _surface_name()
        if initial_surface == 'export':
            lock_proof = _jianying_draft_lock_proof(export_contract['draft'])
            if not lock_proof or not lock_proof.get('matched'):
                raise RuntimeError('REDACTED_551')
            opened = {'project': export_contract['project'], 'already_open': True, 'project_similarity': 1.0, 'project_verification': 'process_lock_existing_export_dialog', 'draft_lock_proof': lock_proof}
        else:
            _track_owned_registered_draft(export_contract['draft'], evidence_dir=output_dir / 'REDACTED_351', keep_home_open=args.keep_open)
            _emit_progress('opening_registered_project', project=export_contract['project'])
            opened = _open_project_exact(export_contract['project'], output_dir / 'REDACTED_450', timeout=MAX_PROJECT_OPEN_SECONDS, draft_path=export_contract['draft'])
            _emit_progress('registered_project_open', project=export_contract['project'])
        _track_owned_registered_draft(export_contract['draft'], evidence_dir=output_dir / 'REDACTED_351', keep_home_open=args.keep_open)
        session_state = {}
        try:
            exported = export_open_project_session(export_contract, output_dir, transaction_dir=export_autosave_transaction, wait=args.wait, duration_tolerance=args.duration_tolerance, session_state=session_state, open_from_editor=initial_surface != 'export', same_editor_session_as_native_finish=False)
        except Exception as export_error:
            if not session_state.get('submitted'):
                try:
                    _commit_export_autosave_transaction(export_contract, export_autosave_transaction, export_native_finish_before, keep_app_open=args.keep_open)
                except Exception as close_error:
                    raise RuntimeError(f'REDACTED_552{export_error}REDACTED_553{export_autosave_transaction}REDACTED_309{close_error}') from close_error
            raise
        committed_transaction, project_reregistered = _commit_export_autosave_transaction(export_contract, export_autosave_transaction, export_native_finish_before, keep_app_open=args.keep_open)
        exported = complete_committed_export(export_contract, exported, duration_tolerance=args.duration_tolerance)
        result.update(exported)
        result.update(opened_project=opened, autosave_transaction=str(committed_transaction), project_reregistered=project_reregistered)
    print(json.dumps(result, ensure_ascii=False))
if __name__ == '__main__':
    try:
        with jianying_producer_budget(JIANYING_SLOT_SECONDS - JIANYING_EXIT_SECONDS):
            main()
    except BaseException as original_error:
        if _is_owner_exit_failure(original_error):
            raise
        try:
            _release_tracked_owned_draft()
        except Exception as cleanup_error:
            raise RuntimeError(f'REDACTED_554{cleanup_error}') from original_error
        with jianying_owner_exit():
            _close_jianying_started_by_this_process()
        raise
