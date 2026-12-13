from __future__ import annotations
import json
import hashlib
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable, Iterable
import av
from PIL import Image, ImageDraw, ImageFont, ImageOps
try:
    from scripts.aheng_time import time_base_units_to_us
    from scripts.aheng_runtime import adaptive_worker_count
except ImportError:
    from aheng_time import time_base_units_to_us
    from aheng_runtime import adaptive_worker_count

class MediaInputError(RuntimeError):
    pass
FRAME_DECODE_VERSION = 2
VISUAL_OPTION_LAYOUT_VERSION = 5

def decode_frame_at_or_after(source: Path, requested_at_us: int) -> dict[str, Any]:
    with av.open(str(source)) as container:
        stream = next((item for item in container.streams if item.type == 'video'), None)
        if stream is None or stream.time_base is None:
            raise MediaInputError(f'REDACTED_3860{source}')
        stream.codec_context.thread_count = 1
        return _decode_open_frame(container, stream, source, requested_at_us)

def _decode_open_frame(container: Any, stream: Any, source: Path, requested_at_us: int, *, allowed_range_us: tuple[int, int] | None=None) -> dict[str, Any]:
    numerator = int(stream.time_base.numerator)
    denominator = int(stream.time_base.denominator)
    start_tick = int(stream.start_time or 0)
    requested_tick = start_tick + max(0, int(requested_at_us)) * denominator // (numerator * 1000000)
    container.seek(requested_tick, stream=stream, any_frame=False, backward=True)
    selected = None
    for frame in container.decode(stream):
        if frame.pts is None:
            continue
        if allowed_range_us is not None:
            actual_us = time_base_units_to_us(int(frame.pts) - start_tick, numerator, denominator)
            if actual_us < allowed_range_us[0]:
                continue
            if actual_us >= allowed_range_us[1]:
                break
        selected = frame
        if int(frame.pts) >= requested_tick:
            break
    if selected is None:
        raise MediaInputError(f'REDACTED_3861{source}@{requested_at_us}REDACTED_3862{allowed_range_us}')
    image = selected.to_image()
    rotation = float(selected.rotation)
    if rotation % 360:
        upright = image.rotate(rotation, expand=True)
        image.close()
        image = upright
    return {'image': image, 'requested_at_us': max(0, int(requested_at_us)), 'actual_at_us': time_base_units_to_us(max(0, int(selected.pts) - start_tick), numerator, denominator), 'pts': int(selected.pts), 'time_base_num': numerator, 'time_base_den': denominator}
THUMB_SIZE = (180, 320)
SAMPLES = (0.04, 0.16, 0.28, 0.4, 0.52, 0.64, 0.76, 0.88, 0.96)
CANDIDATES_PER_PAGE = 4

def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False

def _source_path(package_root: Path, source_id: str) -> Path:
    logical_root = Path(os.path.abspath(os.fspath(package_root)))
    logical_path = Path(os.path.abspath(os.fspath(logical_root / source_id)))
    generated_root = logical_root / 'REDACTED_1301' / 'REDACTED_1954' / 'REDACTED_3564'
    if logical_path.is_relative_to(generated_root):
        if not logical_path.is_file():
            raise MediaInputError(f'REDACTED_3863{source_id}')
        return logical_path
    path = logical_path.resolve()
    if not _inside(path, package_root) or not path.is_file():
        raise MediaInputError(f'REDACTED_3864{source_id}')
    return path

def cached_media_frame(package_root: Path, source_id: str, at_us: int) -> Path:
    normalized_source_id = str(source_id).strip().replace('\\', '/')
    requested = max(0, int(at_us))
    result = batch_cached_media_frames(package_root, [(normalized_source_id, requested)])
    return Path(result['frames'][normalized_source_id, requested]['path'])

def _atomic_frame_cache_write(path: Path, writer) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='wb', dir=path.parent, prefix=f'.{path.name}.', suffix='REDACTED_927', delete=False) as stream:
            temporary = Path(stream.name)
            writer(stream)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

def batch_cached_media_frames(package_root: Path, requests: Iterable[tuple[str, int]], *, max_workers: int=0, thumbnail_size: tuple[int, int] | None=None, jpeg_quality: int=92, on_progress: Callable[[], None] | None=None, allowed_ranges: dict[tuple[str, int], tuple[int, int]] | None=None) -> dict[str, Any]:
    root = package_root.resolve()
    if thumbnail_size is not None:
        thumbnail_size = tuple((int(value) for value in thumbnail_size))
        if len(thumbnail_size) != 2 or min(thumbnail_size) <= 0:
            raise ValueError('REDACTED_3865')
    if not 1 <= jpeg_quality <= 100:
        raise ValueError('REDACTED_3866')
    unique = sorted({(str(source_id).strip().replace('\\', '/'), max(0, int(at_us))) for source_id, at_us in requests})
    bounds = {(str(source).strip().replace('\\', '/'), int(at)): (int(left), int(right)) for (source, at), (left, right) in (allowed_ranges or {}).items()}
    grouped: dict[Path, list[tuple[str, int, Path]]] = {}
    cache_hits = 0
    results: dict[tuple[str, int], dict[str, Any]] = {}
    for source_id, at_us in unique:
        source = _source_path(root, source_id)
        relative = source.relative_to(root)
        stat = source.stat()
        frame_directory = root / 'REDACTED_1301' / 'REDACTED_1795' / 'frames' / relative.parent / f'{relative.name}REDACTED_1796' / f'v{FRAME_DECODE_VERSION}_{stat.st_size}_{stat.st_mtime_ns}'
        if thumbnail_size is not None or jpeg_quality != 92:
            size_key = 'full' if thumbnail_size is None else 'x'.join(map(str, thumbnail_size))
            frame_directory /= f'{size_key}_q{jpeg_quality}'
        frame = frame_directory / f'{at_us}REDACTED_2633'
        allowed = bounds.get((source_id, at_us))
        generic_metadata = frame.with_suffix('REDACTED_454')
        if allowed is not None:
            if not 0 <= allowed[0] <= at_us < allowed[1]:
                raise MediaInputError(f'REDACTED_3867{source_id}@{at_us}REDACTED_3862{allowed}')
            frame = frame.with_name(f'{at_us}REDACTED_3868{allowed[0]}-{allowed[1]}REDACTED_2633')
        if not _inside(frame, root / 'REDACTED_1301' / 'REDACTED_1795' / 'frames'):
            raise MediaInputError(f'REDACTED_3869{source_id}')
        metadata = frame.with_suffix('REDACTED_454')
        if allowed is not None and (not metadata.is_file()) and generic_metadata.is_file():
            metadata = generic_metadata
        if metadata.is_file():
            try:
                saved_frame = json.loads(metadata.read_text(encoding='utf-8'))
                actual_at_us = int(saved_frame['actual_at_us'])
                if allowed is not None and (not allowed[0] <= actual_at_us < allowed[1]):
                    raise ValueError('REDACTED_3870')
                int(saved_frame['pts'])
                int(saved_frame['time_base_num'])
                int(saved_frame['time_base_den'])
                actual_path = Path(str(saved_frame['actual_path']))
                if not _inside(actual_path, root / 'REDACTED_1301' / 'REDACTED_1795' / 'frames') or not actual_path.is_file() or actual_path.stat().st_size <= 0:
                    raise ValueError('REDACTED_3871')
            except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
                grouped.setdefault(source, []).append((source_id, at_us, frame))
                continue
            results[source_id, at_us] = {'path': actual_path, 'requested_at_us': at_us, 'actual_at_us': actual_at_us, 'pts': int(saved_frame['pts']), 'time_base_num': int(saved_frame['time_base_num']), 'time_base_den': int(saved_frame['time_base_den']), 'cache_hit': True}
            cache_hits += 1
            if on_progress is not None:
                on_progress()
        else:
            grouped.setdefault(source, []).append((source_id, at_us, frame))

    def decode_source(source: Path, rows: list[tuple[str, int, Path]]) -> list[tuple[tuple[str, int], dict[str, Any]]]:
        decoded: list[tuple[tuple[str, int], dict[str, Any]]] = []
        actual_frame_paths: dict[tuple[int, int, int], Path] = {}
        if source.suffix.casefold() in {'REDACTED_2633', 'REDACTED_3523', 'REDACTED_1010', 'REDACTED_3524'}:
            with Image.open(source) as opened:
                upright = ImageOps.exif_transpose(opened).convert('RGB')
                for source_id, at_us, frame_path in sorted(rows, key=lambda row: row[1]):
                    observation = {'image': upright.copy(), 'requested_at_us': at_us, 'actual_at_us': at_us, 'pts': at_us, 'time_base_num': 1, 'time_base_den': 1000000}
                    try:
                        save_observation(source_id, at_us, frame_path, observation, actual_frame_paths, decoded)
                    finally:
                        observation['image'].close()
                    if on_progress is not None:
                        on_progress()
                upright.close()
            return decoded
        with av.open(str(source)) as container:
            stream = next((item for item in container.streams if item.type == 'video'), None)
            if stream is None or stream.time_base is None:
                raise MediaInputError(f'REDACTED_3860{source}')
            stream.codec_context.thread_count = 1
            for source_id, at_us, frame_path in sorted(rows, key=lambda row: row[1]):
                observation = _decode_open_frame(container, stream, source, at_us, allowed_range_us=bounds.get((source_id, at_us)))
                try:
                    save_observation(source_id, at_us, frame_path, observation, actual_frame_paths, decoded)
                finally:
                    observation['image'].close()
                if on_progress is not None:
                    on_progress()
        return decoded

    def save_observation(source_id: str, at_us: int, frame_path: Path, observation: dict[str, Any], actual_frame_paths: dict, decoded: list) -> None:
        actual_at_us = int(observation['actual_at_us'])
        native_key = (int(observation['pts']), int(observation['time_base_num']), int(observation['time_base_den']))
        shared_path = actual_frame_paths.get(native_key)
        if shared_path is None:
            frame_path.parent.mkdir(parents=True, exist_ok=True)
            shared_path = frame_path.with_name(f"pts{int(observation['pts'])}_{int(observation['time_base_num'])}_{int(observation['time_base_den'])}REDACTED_2633")
            if not shared_path.is_file() or shared_path.stat().st_size <= 0:
                if thumbnail_size is not None:
                    observation['image'].thumbnail(thumbnail_size, Image.Resampling.LANCZOS)
                _atomic_frame_cache_write(shared_path, lambda stream: observation['image'].save(stream, format='JPEG', quality=jpeg_quality))
            actual_frame_paths[native_key] = shared_path
        metadata_bytes = json.dumps({**{key: observation[key] for key in ('requested_at_us', 'actual_at_us', 'pts', 'time_base_num', 'time_base_den')}, 'actual_path': str(shared_path)}, ensure_ascii=False).encode('utf-8')
        _atomic_frame_cache_write(frame_path.with_suffix('REDACTED_454'), lambda stream: stream.write(metadata_bytes))
        decoded.append(((source_id, at_us), {'path': shared_path, 'requested_at_us': at_us, 'actual_at_us': actual_at_us, 'pts': int(observation['pts']), 'time_base_num': int(observation['time_base_num']), 'time_base_den': int(observation['time_base_den']), 'cache_hit': False}))
    worker_count = adaptive_worker_count('frame_decode', len(grouped), max_workers)
    if grouped:
        with ThreadPoolExecutor(max_workers=worker_count) as pool:
            futures = {pool.submit(decode_source, source, rows): source for source, rows in grouped.items()}
            for future in as_completed(futures):
                for key, row in future.result():
                    results[key] = row
    return {'frames': results, 'requested_frame_count': len(unique), 'frame_cache_hit_count': cache_hits, 'decoder_process_count': len(grouped)}

def candidate_contact_sheets(package_root: Path, candidates: Iterable[dict[str, Any]], *, purpose: str='execution') -> list[Path]:
    root = package_root.resolve()
    rows = [row for row in candidates if isinstance(row, dict)]
    if not rows:
        raise MediaInputError('REDACTED_3872')
    if purpose not in {'execution', 'cover'}:
        raise MediaInputError(f'REDACTED_3873{purpose}')
    cache_root = root / 'REDACTED_1301' / 'REDACTED_1795' / purpose
    manifest_path = cache_root / 'manifest.json'
    identities: list[dict[str, Any]] = []
    for row in rows:
        source_id = str(row.get('source_id', '')).strip().replace('\\', '/')
        source = _source_path(root, source_id)
        start = int(row.get('source_start_us', -1))
        end = int(row.get('source_end_us', -1))
        if start < 0 or end <= start:
            raise MediaInputError(f"REDACTED_3874{row.get('candidate_id')}")
        stat = source.stat()
        identities.append({'candidate_id': str(row.get('candidate_id', '')), 'source_id': source_id, 'source_start_us': start, 'source_end_us': end, 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'frame_times_us': [start + round((end - start) * fraction) for fraction in SAMPLES]})
    if manifest_path.is_file():
        try:
            cached = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
            pages = [Path(value) for value in cached.get('pages', [])]
            if cached.get('frame_contract') == 1 and cached.get('purpose') == purpose and (cached.get('inputs') == identities) and (cached.get('samples') == list(SAMPLES)) and pages and all((path.is_file() for path in pages)):
                return pages
        except (OSError, UnicodeError, json.JSONDecodeError):
            pass
    cache_root.mkdir(parents=True, exist_ok=True)
    requested_frames = [(str(item['source_id']), int(at_us)) for item in identities for at_us in item['frame_times_us']]
    decoded_frames = batch_cached_media_frames(root, requested_frames)['frames']
    font_path = Path('REDACTED_3602')
    font = ImageFont.truetype(str(font_path), 16) if font_path.is_file() else ImageFont.load_default()
    page_paths: list[Path] = []
    for page_index in range((len(rows) + CANDIDATES_PER_PAGE - 1) // CANDIDATES_PER_PAGE):
        page_rows = rows[page_index * CANDIDATES_PER_PAGE:(page_index + 1) * CANDIDATES_PER_PAGE]
        row_height = THUMB_SIZE[1] + 34
        sheet = Image.new('RGB', (THUMB_SIZE[0] * len(SAMPLES), row_height * len(page_rows)), (16, 16, 16))
        draw = ImageDraw.Draw(sheet)
        for row_index, candidate in enumerate(page_rows):
            source_id = str(candidate.get('source_id', '')).strip().replace('\\', '/')
            source = _source_path(root, source_id)
            start = int(candidate['source_start_us'])
            end = int(candidate['source_end_us'])
            candidate_id = str(candidate.get('candidate_id', '')).strip() or f'REDACTED_3875{row_index}'
            for sample_index, fraction in enumerate(SAMPLES):
                at_us = start + round((end - start) * fraction)
                frame_record = decoded_frames[source_id, at_us]
                frame = Path(frame_record['path'])
                with Image.open(frame) as opened:
                    thumb = ImageOps.fit(opened.convert('RGB'), THUMB_SIZE, method=Image.Resampling.LANCZOS)
                x = sample_index * THUMB_SIZE[0]
                y = row_index * row_height
                sheet.paste(thumb, (x, y))
                draw.text((x + 4, y + 4), f"{int(frame_record['actual_at_us']) / 1000000:.2f}s", font=font, fill='white', stroke_width=2, stroke_fill='black')
            draw.text((4, row_index * row_height + THUMB_SIZE[1] + 5), f'{candidate_id}REDACTED_749{source_id}REDACTED_749{start}-{end}', font=font, fill=(255, 235, 180))
        page_path = cache_root / f'candidate_sheet_{page_index + 1:03d}REDACTED_2633'
        sheet.save(page_path, quality=92)
        page_paths.append(page_path)
    payload = {'frame_contract': 1, 'purpose': purpose, 'inputs': identities, 'samples': list(SAMPLES), 'actual_frame_times_us': {f'{source_id}@{requested}': int(record['actual_at_us']) for (source_id, requested), record in decoded_frames.items()}, 'output_scope': {'candidate_ids': [item['candidate_id'] for item in identities], 'page_count': len(page_paths)}, 'pages': [str(path) for path in page_paths]}
    temporary = manifest_path.with_suffix('REDACTED_3876')
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(manifest_path)
    return page_paths

def support_contact_sheets(package_root: Path, supports: Iterable[dict[str, Any]], *, purpose: str='REDACTED_3877') -> dict[str, Any]:
    root = package_root.resolve()
    rows = [row for row in supports if isinstance(row, dict)]
    if not rows:
        raise MediaInputError('REDACTED_3878')
    if purpose != 'REDACTED_3877':
        raise MediaInputError(f'REDACTED_3879{purpose}')
    identities: list[dict[str, Any]] = []
    for row in rows:
        candidate_id = str(row.get('candidate_id', '')).strip()
        support_id = str(row.get('support_id', '')).strip()
        source_id = str(row.get('source_id', '')).strip().replace('\\', '/')
        source = _source_path(root, source_id)
        start = int(row.get('source_start_us', -1))
        end = int(row.get('source_end_us', -1))
        if not candidate_id or not support_id or start < 0 or (end <= start):
            raise MediaInputError(f"REDACTED_3880{candidate_id or '?'} / {support_id or '?'}")
        stat = source.stat()
        identities.append({'candidate_id': candidate_id, 'support_id': support_id, 'source_id': source_id, 'source_start_us': start, 'source_end_us': end, 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'sample_fractions': list(SAMPLES), 'frame_decode_version': FRAME_DECODE_VERSION, 'frame_times_us': [start + round((end - start) * fraction) for fraction in SAMPLES]})
    request_support_digest = hashlib.sha256(json.dumps(identities, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
    cache_root = root / 'REDACTED_1301' / 'REDACTED_1795' / purpose / request_support_digest
    manifest_path = cache_root / 'manifest.json'
    if manifest_path.is_file():
        try:
            cached = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
            pages = [Path(value) for value in cached.get('pages', [])]
            if cached.get('frame_contract') == 1 and cached.get('request_support_digest') == request_support_digest and (cached.get('inputs') == identities) and pages and all((path.is_file() for path in pages)):
                return {'pages': pages, 'cache_hit': True, 'request_support_digest': request_support_digest, 'image_page_count': len(pages), 'sampled_frame_count': len(rows) * len(SAMPLES), 'thumbnail_dimensions': {'width': THUMB_SIZE[0], 'height': THUMB_SIZE[1]}}
        except (OSError, UnicodeError, json.JSONDecodeError):
            pass
    cache_root.mkdir(parents=True, exist_ok=True)
    requested_frames = [(str(item['source_id']), int(at_us)) for item in identities for at_us in item['frame_times_us']]
    decoded_frames = batch_cached_media_frames(root, requested_frames)['frames']
    font_path = Path('REDACTED_3602')
    font = ImageFont.truetype(str(font_path), 16) if font_path.is_file() else ImageFont.load_default()
    page_paths: list[Path] = []
    for page_index in range((len(rows) + CANDIDATES_PER_PAGE - 1) // CANDIDATES_PER_PAGE):
        page_rows = rows[page_index * CANDIDATES_PER_PAGE:(page_index + 1) * CANDIDATES_PER_PAGE]
        row_height = THUMB_SIZE[1] + 34
        sheet = Image.new('RGB', (THUMB_SIZE[0] * len(SAMPLES), row_height * len(page_rows)), (16, 16, 16))
        draw = ImageDraw.Draw(sheet)
        for row_index, support in enumerate(page_rows):
            source_id = str(support.get('source_id', '')).strip().replace('\\', '/')
            start = int(support['source_start_us'])
            end = int(support['source_end_us'])
            candidate_id = str(support['candidate_id'])
            support_id = str(support['support_id'])
            for sample_index, fraction in enumerate(SAMPLES):
                at_us = start + round((end - start) * fraction)
                frame_record = decoded_frames[source_id, at_us]
                frame = Path(frame_record['path'])
                with Image.open(frame) as opened:
                    thumb = ImageOps.fit(opened.convert('RGB'), THUMB_SIZE, method=Image.Resampling.LANCZOS)
                x = sample_index * THUMB_SIZE[0]
                y = row_index * row_height
                sheet.paste(thumb, (x, y))
                draw.text((x + 4, y + 4), f"{int(frame_record['actual_at_us']) / 1000000:.2f}s", font=font, fill='white', stroke_width=2, stroke_fill='black')
            draw.text((4, row_index * row_height + THUMB_SIZE[1] + 5), f'{candidate_id}/{support_id}REDACTED_749{source_id}REDACTED_749{start}-{end}', font=font, fill=(255, 235, 180))
        page_path = cache_root / f'support_sheet_{page_index + 1:03d}REDACTED_2633'
        sheet.save(page_path, quality=92)
        page_paths.append(page_path)
    payload = {'frame_contract': 1, 'purpose': purpose, 'request_support_digest': request_support_digest, 'inputs': identities, 'samples': list(SAMPLES), 'actual_frame_times_us': {f'{source_id}@{requested}': int(record['actual_at_us']) for (source_id, requested), record in decoded_frames.items()}, 'output_scope': {'support_keys': [f"{item['candidate_id']}/{item['support_id']}" for item in identities], 'page_count': len(page_paths), 'sampled_frame_count': len(rows) * len(SAMPLES)}, 'thumbnail_dimensions': {'width': THUMB_SIZE[0], 'height': THUMB_SIZE[1]}, 'pages': [str(path) for path in page_paths]}
    temporary = manifest_path.with_suffix('REDACTED_3876')
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(manifest_path)
    return {'pages': page_paths, 'cache_hit': False, 'request_support_digest': request_support_digest, 'image_page_count': len(page_paths), 'sampled_frame_count': len(rows) * len(SAMPLES), 'thumbnail_dimensions': {'width': THUMB_SIZE[0], 'height': THUMB_SIZE[1]}}

def visual_option_contact_sheets(package_root: Path, options: Iterable[dict[str, Any]], *, samples: tuple[float, ...]=(0.06, 0.5, 0.94)) -> dict[str, Any]:
    root = package_root.resolve()
    by_slice: dict[tuple, dict[str, Any]] = {}
    thumb_size = (320, 568)
    candidates_per_page = 4
    for option in options:
        if not isinstance(option, dict):
            continue
        option_id = str(option.get('visual_option_id', '')).strip()
        if not option_id:
            continue
        source_id = str(option.get('source_id', '')).strip().replace('\\', '/')
        source = _source_path(root, source_id)
        start, end = (int(option.get('source_start_us', -1)), int(option.get('source_end_us', -1)))
        if start < 0 or end <= start:
            raise MediaInputError(f'REDACTED_3881{option_id}')
        sample_times = [start + round((end - start) * fraction) for fraction in samples]
        action = option.get('action_highlight') or {}
        if action:
            apex_start, apex_end = (action.get('apex_start_us'), action.get('apex_end_us'))
            if isinstance(apex_start, int) and isinstance(apex_end, int):
                apex = (apex_start + apex_end) // 2
                if start <= apex < end:
                    sample_times[len(sample_times) // 2] = apex
            sample_times += [action[key] for key in ('takeoff_us', 'contact_or_landing_us') if isinstance(action.get(key), int) and start <= action[key] < end]
        sample_times = sorted(set(sample_times))
        state = source.stat()
        key = (str(source.resolve()).replace('\\', '/').casefold(), state.st_size, state.st_mtime_ns, start, end, json.dumps(option.get('previous_clip_settings'), sort_keys=True), tuple(sample_times))
        row = by_slice.setdefault(key, {'option': option, 'option_ids': [], 'option_ranges': {}, 'sample_times_us': sample_times})
        row['option_ids'].append(option_id)
        row['option_ranges'][option_id] = (start, end)
    rows = [by_slice[key] for key in sorted(by_slice)]
    if not rows:
        raise MediaInputError('REDACTED_3882')
    identities: list[dict[str, Any]] = []
    for row in rows:
        option = row['option']
        source_id = str(option.get('source_id', '')).strip().replace('\\', '/')
        source = _source_path(root, source_id)
        start = int(option.get('source_start_us', -1))
        end = int(option.get('source_end_us', -1))
        if start < 0 or end <= start:
            raise MediaInputError(f"REDACTED_3881{option.get('visual_option_id')}")
        state = source.stat()
        identities.append({'frame_decode_version': FRAME_DECODE_VERSION, 'visual_option_layout_version': VISUAL_OPTION_LAYOUT_VERSION, 'source_path': str(source.resolve()), 'source_start_us': start, 'source_end_us': end, 'bytes': state.st_size, 'modified_ns': state.st_mtime_ns, 'frame_times_us': row['sample_times_us'], **({'previous_clip_settings': option['previous_clip_settings']} if 'previous_clip_settings' in option else {})})
    cache_key = hashlib.sha256(json.dumps(identities, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
    cache_root = root / 'REDACTED_1301' / 'REDACTED_1795' / 'REDACTED_3222' / cache_key
    manifest_path = cache_root / 'manifest.json'
    mapping = {option_id: {'image_page_index': index // candidates_per_page, 'image_page_row': index % candidates_per_page, 'source_start_us': row['option_ranges'][option_id][0], 'source_end_us': row['option_ranges'][option_id][1], **({'comparison_layout': 'source_above_previous_crop_below', 'previous_clip_settings': row['option']['previous_clip_settings']} if 'previous_clip_settings' in row['option'] else {})} for index, row in enumerate(rows) for option_id in row['option_ids']}

    def bind_frame_times(actual: list[dict[str, Any]]) -> None:
        times = {(item['source_id'], item['requested_at_us']): item['actual_at_us'] for item in actual}
        for row in rows:
            option = row['option']
            source_id = str(option['source_id']).replace('\\', '/')
            start, end = (int(option['source_start_us']), int(option['source_end_us']))
            sampled = [times.get((source_id, at_us)) for at_us in row['sample_times_us']]
            for option_id in row['option_ids']:
                mapping[option_id]['frame_times_us'] = sampled
    if manifest_path.is_file():
        try:
            cached = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
            pages = [Path(value) for value in cached.get('pages', [])]
            if cached.get('inputs') == identities and pages and all((path.is_file() for path in pages)):
                bind_frame_times(cached.get('actual_frame_times', []))
                return {'pages': pages, 'cache_hit': True, 'option_to_image_page_mapping': mapping, 'image_page_count': len(pages), 'unique_exact_slice_count': len(rows), 'requested_frame_count': sum((len(row['sample_times_us']) for row in rows)), 'frame_cache_hit_count': sum((len(row['sample_times_us']) for row in rows)), 'decoder_process_count': 0, 'actual_frame_times': cached.get('actual_frame_times', [])}
        except (OSError, UnicodeError, json.JSONDecodeError, KeyError):
            pass
    cache_root.mkdir(parents=True, exist_ok=True)
    frame_requests = [(str(row['option']['source_id']).replace('\\', '/'), at_us) for row in rows for at_us in row['sample_times_us']]
    frame_batch = batch_cached_media_frames(root, frame_requests)
    font_path = Path('REDACTED_3602')
    font = ImageFont.truetype(str(font_path), 15) if font_path.is_file() else ImageFont.load_default()
    pages: list[Path] = []
    for page_index in range((len(rows) + candidates_per_page - 1) // candidates_per_page):
        page_rows = rows[page_index * candidates_per_page:(page_index + 1) * candidates_per_page]
        compare_crops = any(('previous_clip_settings' in row['option'] for row in page_rows))
        row_height = thumb_size[1] * (2 if compare_crops else 1) + 54
        columns = max((len(row['sample_times_us']) for row in page_rows))
        sheet = Image.new('RGB', (thumb_size[0] * columns, row_height * len(page_rows)), (16, 16, 16))
        draw = ImageDraw.Draw(sheet)
        for row_index, row in enumerate(page_rows):
            option = row['option']
            source_id = str(option['source_id']).replace('\\', '/')
            start, end = (int(option['source_start_us']), int(option['source_end_us']))
            for sample_index, at_us in enumerate(row['sample_times_us']):
                frame_record = frame_batch['frames'][source_id, at_us]
                frame = Path(frame_record['path'])
                with Image.open(frame) as opened:
                    source_image = opened.convert('RGB')
                    thumb = ImageOps.pad(source_image, thumb_size, method=Image.Resampling.LANCZOS, color=(16, 16, 16))
                    cropped = None
                    if 'previous_clip_settings' in option:
                        from scripts.visual_framing import full_canvas_geometry
                        geometry = full_canvas_geometry(source_image.width, source_image.height, *thumb_size, option['previous_clip_settings'])
                        px, py = (geometry['pixel_x'], geometry['pixel_y'])
                        cropped = source_image.transform(thumb_size, Image.Transform.AFFINE, (1 / px, 0, -geometry['left'] / px, 0, 1 / py, -geometry['top'] / py), resample=Image.Resampling.BICUBIC)
                x, y = (sample_index * thumb_size[0], row_index * row_height)
                sheet.paste(thumb, (x, y))
                if cropped is not None:
                    sheet.paste(cropped, (x, y + thumb_size[1]))
                    draw.text((x + 4, y + thumb_size[1] + 4), 'REDACTED_3883', font=font, fill='white', stroke_width=2, stroke_fill='black')
                draw.text((x + 4, y + 4), f"{int(frame_record['actual_at_us']) / 1000000:.2f}s", font=font, fill='white', stroke_width=2, stroke_fill='black')
            label = f'REDACTED_3884{page_index * candidates_per_page + row_index + 1:04d}REDACTED_749{start / 1000000:.3f}-{end / 1000000:.3f}s'
            draw.text((4, (row_index + 1) * row_height - 49), label, font=font, fill=(255, 235, 180))
        page_path = cache_root / f'option_sheet_{page_index + 1:03d}REDACTED_2633'
        sheet.save(page_path, quality=92)
        pages.append(page_path)
    actual_frame_times = [{'source_id': source_id, 'requested_at_us': at_us, 'actual_at_us': int(frame_batch['frames'][source_id, at_us]['actual_at_us'])} for source_id, at_us in frame_requests]
    bind_frame_times(actual_frame_times)
    payload = {'purpose': 'REDACTED_3222', 'inputs': identities, 'samples': list(samples), 'pages': [str(path) for path in pages], 'actual_frame_times': actual_frame_times}
    temporary = manifest_path.with_suffix('REDACTED_3876')
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(manifest_path)
    return {'pages': pages, 'cache_hit': False, 'option_to_image_page_mapping': mapping, 'image_page_count': len(pages), 'unique_exact_slice_count': len(rows), 'requested_frame_count': frame_batch['requested_frame_count'], 'frame_cache_hit_count': frame_batch['frame_cache_hit_count'], 'decoder_process_count': frame_batch['decoder_process_count'], 'actual_frame_times': actual_frame_times}

def media_capability(images: Iterable[Path]) -> dict[str, Any]:
    attached = [str(path.resolve()) for path in images]
    return {'attached_images': attached, 'image_input': bool(attached), 'continuous_video_input': False, 'audio_input': False, 'rule': 'REDACTED_3885'}

def continuous_privacy_frames(package_root: Path, source_id: str, ranges: list[tuple[int, int]], *, cache_root: Path | None=None) -> list[dict[str, Any]]:
    source = _source_path(package_root, source_id)
    stat = source.stat()
    wanted = sorted(set(((int(a), int(b)) for a, b in ranges)))
    if not wanted or any((a < 0 or b <= a for a, b in wanted)):
        raise MediaInputError('REDACTED_3886')
    identity = {'source': source_id.replace('\\', '/'), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
    token = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:24]
    output = (cache_root or package_root / 'REDACTED_1301' / 'REDACTED_1795' / 'REDACTED_3887') / token
    key = hashlib.sha256(json.dumps(wanted).encode()).hexdigest()[:24]
    manifest = output / f'REDACTED_3888{key}REDACTED_454'
    if manifest.is_file():
        saved = json.loads(manifest.read_text(encoding='utf-8'))
        if saved.get('source_identity') == identity and saved.get('ranges') == [list(r) for r in wanted]:
            frames = saved.get('frames', [])
            if frames and all((Path(r['output']).is_file() and Path(r['output']).stat().st_size == r['image_bytes'] for r in frames)):
                return frames
    output.mkdir(parents=True, exist_ok=True)
    frames = []
    with av.open(str(source)) as container:
        stream = next((s for s in container.streams if s.type == 'video'), None)
        if stream is None or stream.time_base is None:
            raise MediaInputError(f'REDACTED_3889{source_id}')
        stream.codec_context.thread_count = 1
        num, den = (int(stream.time_base.numerator), int(stream.time_base.denominator))
        origin = int(stream.start_time or 0)

        def us(pts):
            return time_base_units_to_us(int(pts) - origin, num, den)
        previous = None
        previous_pts = None

        def retain(frame, end_pts, basis):
            left, right = (us(frame.pts), us(end_pts))
            if right <= left:
                raise MediaInputError(f'REDACTED_3890{source_id}@{frame.pts}')
            if not any((left < b and right > a for a, b in wanted)):
                return
            rotation = float(frame.rotation)
            image = frame.to_image()
            try:
                if rotation % 360:
                    upright = image.rotate(rotation, expand=True)
                    image.close()
                    image = upright
                path = output / f'REDACTED_3891{frame.pts}REDACTED_2633'
                _atomic_frame_cache_write(path, lambda handle: image.save(handle, format='JPEG', quality=94))
                frames.append({'frame_id': f'REDACTED_3892{token}-{frame.pts}', 'source': source_id.replace('\\', '/'), 'source_identity': identity, 'source_start_us': left, 'source_end_us': right, 'actual_at_us': left, 'requested_at_us': left, 'pts': int(frame.pts), 'end_pts': int(end_pts), 'time_base_num': num, 'time_base_den': den, 'stream_start_pts': origin, 'duration_basis': basis, 'coordinate_space': 'display', 'encoded_width': frame.width, 'encoded_height': frame.height, 'width': image.width, 'height': image.height, 'rotation_degrees': rotation, 'output': str(path), 'image_bytes': path.stat().st_size})
            finally:
                image.close()
        for frame in container.decode(stream):
            if frame.pts is None:
                raise MediaInputError(f'REDACTED_3893{source_id}')
            if previous_pts is not None and int(frame.pts) <= previous_pts:
                raise MediaInputError(f'REDACTED_3894{source_id}')
            if previous is not None:
                retain(previous, int(frame.pts), 'next_decoded_frame_pts')
            previous, previous_pts = (frame, int(frame.pts))
            if us(frame.pts) >= max((b for a, b in wanted)):
                break
        else:
            if previous is not None:
                duration = int(previous.duration or 0)
                if duration > 0:
                    retain(previous, int(previous.pts) + duration, 'decoded_frame_duration')
                elif stream.duration is not None and origin + int(stream.duration) > int(previous.pts):
                    retain(previous, origin + int(stream.duration), 'video_stream_end_pts')
                else:
                    raise MediaInputError(f'REDACTED_3895{source_id}')
    for a, b in wanted:
        cursor = a
        for row in frames:
            left, right = (row['source_start_us'], row['source_end_us'])
            if right <= cursor or left >= b:
                continue
            if left > cursor:
                raise MediaInputError(f'REDACTED_3896{source_id}@{cursor}..{left}')
            cursor = min(b, right)
        if cursor < b:
            raise MediaInputError(f'REDACTED_3897{source_id}@{cursor}..{b}')
    payload = {'source_identity': identity, 'ranges': wanted, 'frames': frames}
    _atomic_frame_cache_write(manifest, lambda handle: handle.write(json.dumps(payload, ensure_ascii=False).encode('utf-8')))
    return frames
