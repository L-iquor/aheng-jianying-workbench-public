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
    return package_root.resolve() / 'REDACTED_1301' / 'REDACTED_10357' / f'{slot.upper()}REDACTED_454'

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
        raise RuntimeError('REDACTED_10358')
    if not result['passed']:
        raise RuntimeError('REDACTED_10359' + 'REDACTED_1689'.join(result['issues']))
    render = result['render']
    render['content_review'] = 'not_performed_by_technical_check'
    receipt = {'schema': CACHE_SCHEMA, 'video': video_identity, 'copy': copy_identity, 'render': render}
    destination = destination.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + 'REDACTED_927')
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
