from __future__ import annotations
import hashlib
from pathlib import Path
from typing import Any, Iterable

class ExternalReferenceError(ValueError):
    pass

def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b'REDACTED'):
            digest.update(block)
    return digest.hexdigest()

def _identity(path: Path) -> dict[str, Any]:
    stat = path.stat()
    return {'path': str(path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'sha256': _sha256(path)}

def _read_transcript(path: Path) -> str:
    text = path.read_text(encoding='utf-8-sig').strip()
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        raise ExternalReferenceError(f'REDACTED_3461{path}')
    return '\n'.join(lines)

def load_external_references(video_paths: Iterable[str], transcript_paths: Iterable[str], public_locators: Iterable[str], *, text_kind: str='video_transcript') -> tuple[list[dict[str, Any]], list[str]]:
    if text_kind not in {'video_transcript', 'post_caption'}:
        raise ExternalReferenceError('REDACTED_3462')
    videos = list(video_paths)
    transcripts = list(transcript_paths)
    locators = list(public_locators)
    if not videos and (not transcripts) and (not locators):
        return ([], [])
    if not videos or len(videos) != len(transcripts) or len(videos) != len(locators):
        raise ExternalReferenceError('REDACTED_3463')
    entries: list[dict[str, Any]] = []
    texts: list[str] = []
    for video_value, transcript_value, locator_value in zip(videos, transcripts, locators):
        video = Path(video_value).expanduser().resolve()
        transcript = Path(transcript_value).expanduser().resolve()
        locator = str(locator_value).strip()
        if not video.is_file():
            raise ExternalReferenceError(f'REDACTED_3464{video}')
        if not transcript.is_file():
            raise ExternalReferenceError(f'REDACTED_3465{transcript}')
        if not locator:
            raise ExternalReferenceError('REDACTED_3466')
        text = _read_transcript(transcript)
        entries.append({'kind': 'user_linked_reference_video', 'public_locator': locator, **({'text_kind': text_kind} if text_kind != 'video_transcript' else {}), 'video': _identity(video), 'transcript': _identity(transcript), 'transcript_sha256': hashlib.sha256(text.encode('utf-8')).hexdigest()})
        texts.append(text)
    return (entries, texts)

def validate_external_references(entries: Iterable[dict[str, Any]]) -> list[str]:
    texts: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict) or entry.get('kind') != 'user_linked_reference_video':
            raise ExternalReferenceError('REDACTED_3467')
        rebuilt, rebuilt_texts = load_external_references([str(entry.get('video', {}).get('path', ''))], [str(entry.get('transcript', {}).get('path', ''))], [str(entry.get('public_locator', ''))], text_kind=entry.get('text_kind', 'video_transcript'))
        current = rebuilt[0]
        if current != entry:
            raise ExternalReferenceError('REDACTED_3468')
        texts.extend(rebuilt_texts)
    return texts
