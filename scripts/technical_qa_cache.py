from __future__ import annotations
import json
import os
from pathlib import Path
from typing import Any
CACHE_SCHEMA = 'aheng_technical_qa_cache_v3_media_only'
READABLE_CACHE_SCHEMAS = {CACHE_SCHEMA, 'aheng_technical_qa_cache_v2_media_only'}

def _identity(path: Path) -> dict[str, Any]:
    resolved = path.expanduser().resolve()
    stat = resolved.stat()
    return {'path': str(resolved), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}

def _matches(path: Path, identity: object) -> bool:
    if not isinstance(identity, dict) or not path.is_file():
        return False
    current = _identity(path)
    return all((current.get(key) == identity.get(key) for key in current))

def cache_path(package_root: Path, slot: str) -> Path:
    return package_root.resolve() / 'REDACTED_1' / 'REDACTED_2' / f'{slot.upper()}REDACTED_3'

def run_and_cache(video: Path, copy_path: Path, destination: Path) -> dict[str, Any]:
    try:
        from scripts.jianying.verification import verify_render
    except ModuleNotFoundError:
        from jianying.verification import verify_render
    video = video.expanduser().resolve()
    copy_path = copy_path.expanduser().resolve()
    cached = load_current(video, copy_path, destination)
    if cached is not None:
        return {'schema': CACHE_SCHEMA, 'video': _identity(video), 'copy': _identity(copy_path), 'render': cached}
    video_identity, copy_identity = (_identity(video), _identity(copy_path))
    result = verify_render(video)
    if _identity(video) != video_identity:
        raise RuntimeError('REDACTED_4')
    if not result['passed']:
        raise RuntimeError('REDACTED_5' + 'REDACTED_6'.join(result['issues']))
    render = result['render']
    render['content_review'] = 'not_performed_by_technical_check'
    receipt = {'schema': CACHE_SCHEMA, 'video': video_identity, 'copy': copy_identity, 'render': render}
    destination = destination.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + 'REDACTED_7')
    temporary.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temporary, destination)
    return receipt

def render_from_current_receipt(video: Path, copy_path: Path, receipt: object) -> dict[str, Any] | None:
    if not isinstance(receipt, dict) or receipt.get('schema') not in READABLE_CACHE_SCHEMAS:
        return None
    if not _matches(video.expanduser().resolve(), receipt.get('video')):
        return None
    render = receipt.get('render')
    return render if isinstance(render, dict) else None

def load_current(video: Path, copy_path: Path, source: Path, *, registered_results: object=None) -> dict[str, Any] | None:
    video = video.expanduser().resolve()
    if isinstance(registered_results, list):
        for render in registered_results:
            if isinstance(render, dict) and _matches(video, render):
                return dict(render)
    source = source.expanduser().resolve()
    if not source.is_file():
        return None
    try:
        receipt = json.loads(source.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return render_from_current_receipt(video, copy_path, receipt)

def _layout_frames(video, windows, root):
    import av
    import hashlib
    import tempfile
    identity = _identity(video)
    key = hashlib.sha256(json.dumps([identity, windows], sort_keys=True).encode()).hexdigest()
    folder = root / key
    manifest = folder / 'frames.json'
    if manifest.is_file():
        cached = json.loads(manifest.read_bytes())
        if cached.get('video') == identity and cached.get('windows') == windows and cached.get('frames') and all((_matches(Path(f['path']), f) for f in cached['frames'])):
            return str(manifest)
    folder.mkdir(parents=True, exist_ok=True)
    observations = [dict(w) for w in windows]
    frames = {}
    with av.open(str(video)) as media:
        stream = media.streams.video[0]
        origin = stream.start_time or 0
        for window in observations:
            lo, hi = (window['start_us'], window['end_us'])
            if not 0 <= lo < hi:
                raise ValueError('REDACTED_8')
            media.seek(origin + int(lo / 1000000 / stream.time_base), stream=stream)
            targets = [lo, (lo + hi) // 2, hi - 1]
            chosen = [None] * 3
            for frame in media.decode(stream):
                if frame.pts is None:
                    continue
                stamp = round((frame.pts - origin) * stream.time_base * 1000000)
                if stamp >= hi:
                    break
                if stamp < lo:
                    continue
                for i, target in enumerate(targets):
                    if chosen[i] is None or abs(stamp - target) < abs(chosen[i][0] - target):
                        chosen[i] = (stamp, frame)
            window['decoded_pts_us'] = sorted({f[0] for f in chosen if f})
            for entry in chosen:
                if entry is None or entry[0] in frames:
                    continue
                stamp, frame = entry
                path = folder / f'{stamp}REDACTED_9'
                frame.to_image().save(path, quality=95)
                frames[stamp] = dict(_identity(path), pts_us=stamp)
    if not _matches(video, identity):
        raise RuntimeError('REDACTED_10')
    payload = dict(video=identity, windows=windows, observations=observations, frames=list(frames.values()), content_reviewed=False)
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
        tmp.write(json.dumps(payload, ensure_ascii=False, indent=2).encode())
    os.replace(tmp.name, manifest)
    return str(manifest)

def _layout_build_matches(path, build, project):
    current = path.parent.resolve()
    origin = Path(build.get('transaction_dir', '')).resolve()
    if origin == current:
        return True
    source = origin / 'build_result.json'
    if origin.parent != current.parent or not source.is_file() or Path(build.get('build_result_path', '')).resolve() != source or (source.read_bytes() != path.read_bytes()) or (build.get('project') != project['name']) or (build.get('draft_path') != project['path']):
        return False
    for folder, label in ((origin, 'REDACTED_11' + project['name']), (current, 'REDACTED_12' + project['slot'].lower())):
        manifest = json.loads((folder / 'manifest.json').read_bytes())
        if manifest.get('status') != 'committed' or manifest.get('label') != label or manifest.get('transaction_id') != folder.name or (manifest.get('draft_dir') != project['path']) or (folder == current and manifest.get('external_edit') is not True):
            return False
    return True

def layout_review_manifest(project, export, package_root):
    plan = project.get('plan') or {}
    transaction = project.get('transaction') or {}
    if not plan.get('path') or not transaction.get('path'):
        return None
    plan_path = Path(plan['path'])
    if not _matches(plan_path, plan):
        return None
    if json.loads(plan_path.read_text(encoding='utf-8-sig')).get('project', {}).get('joint_ink_layout') != 'measured_v1':
        return None
    linked = export['jianying_project']
    if any((project.get(k) != linked.get(k) for k in ('slot', 'name', 'path', 'artifacts'))):
        raise ValueError('REDACTED_13')
    path = Path(transaction['path']) / 'build_result.json'
    build = json.loads(path.read_text(encoding='utf-8-sig'))
    video = Path(export['path'])
    if not _matches(video, export) or not _matches(plan_path, build.get('plan')) or (not _layout_build_matches(path, build, project)):
        raise ValueError('REDACTED_14')
    layout = build.get('joint_ink_layout') or {}
    windows = layout.get('local_review', [])
    if not windows:
        return None
    return _layout_frames(video, windows, package_root / 'REDACTED_1' / 'REDACTED_15' / project['slot'])
