from __future__ import annotations
import json
import subprocess
from pathlib import Path
from typing import Any
try:
    from scripts.content_package_gate import GateError, inspect_jianying_project
except ImportError:
    from content_package_gate import GateError, inspect_jianying_project
from .project_control import ProjectControlError

def verify_structure(draft_dir: str | Path) -> dict[str, Any]:
    try:
        snapshot = inspect_jianying_project(draft_dir)
    except GateError as exc:
        raise ProjectControlError(str(exc)) from exc
    issues = list(snapshot.get('structural_issues', []))
    return {'passed': not issues, 'issues': issues, 'counts': snapshot.get('counts', {}), 'artifacts': snapshot.get('artifacts', {}), 'draft_dir': str(Path(draft_dir).resolve())}

def probe_render(render_path: str | Path) -> dict[str, Any]:
    path = Path(render_path).resolve()
    if not path.is_file() or path.stat().st_size <= 0:
        raise ProjectControlError(f'REDACTED_11731{path}')
    result = subprocess.run(['ffprobe', 'REDACTED_998', 'error', 'REDACTED_4857', 'REDACTED_4858', 'REDACTED_1004', 'json', str(path)], check=False, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise ProjectControlError(f'REDACTED_11732{result.stderr.strip()}')
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise ProjectControlError('REDACTED_11733') from exc
    streams = payload.get('streams', [])
    video = next((item for item in streams if item.get('codec_type') == 'video'), None)
    audio = next((item for item in streams if item.get('codec_type') == 'audio'), None)
    if video is None or audio is None:
        raise ProjectControlError('REDACTED_11734')
    try:
        duration = float(payload.get('format', {}).get('duration'))
    except (TypeError, ValueError) as exc:
        raise ProjectControlError('REDACTED_11735') from exc
    if duration <= 0:
        raise ProjectControlError('REDACTED_11736')
    return {'path': str(path), 'bytes': path.stat().st_size, 'modified_ns': path.stat().st_mtime_ns, 'duration_seconds': duration, 'width': int(video.get('width', 0)), 'height': int(video.get('height', 0)), 'video_codec': video.get('codec_name'), 'audio_codec': audio.get('codec_name'), 'frame_rate': video.get('avg_frame_rate')}

def verify_render(render_path: str | Path, *, expected_width: int=1080, expected_height: int=1920) -> dict[str, Any]:
    metadata = probe_render(render_path)
    issues: list[str] = []
    if metadata['width'] != expected_width or metadata['height'] != expected_height:
        issues.append(f"REDACTED_11737{metadata['width']}x{metadata['height']}REDACTED_11738{expected_width}x{expected_height})")
    return {'passed': not issues, 'issues': issues, 'render': metadata}
