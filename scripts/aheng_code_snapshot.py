from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

def _directory_link(source: Path, target: Path) -> None:
    if os.name == 'nt':
        subprocess.run(['cmd', '/c', 'mklink', 'REDACTED_1279', str(target), str(source)], check=True, capture_output=True)
    else:
        target.symlink_to(source, target_is_directory=True)

def prepare_snapshot(source: Path, cache: Path, files: list[Path], *, overrides: dict[str, bytes] | None=None) -> Path:
    source, cache = (source.resolve(), cache.resolve())
    if cache == source or cache.is_relative_to(source):
        raise ValueError('REDACTED_1280')
    contents = {}
    overrides = overrides or {}
    for relative in files:
        relative = Path(relative)
        resolved = (source / relative).resolve()
        if relative.is_absolute() or '..' in relative.parts or (not resolved.is_relative_to(source)):
            raise ValueError(f'REDACTED_1281{relative}')
        name = relative.as_posix()
        contents[name] = overrides[name] if name in overrides else resolved.read_bytes()
    if set(overrides) - set(contents):
        raise ValueError('REDACTED_1282')
    if not contents:
        raise ValueError('REDACTED_1283')
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in sorted(contents.items())}
    identity = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / identity
    marker = target / '.aheng-code-version.json'
    expected = {'source_root': str(source), 'identity': identity, 'files': hashes}
    if target.exists():
        if json.loads(marker.read_text(encoding='utf-8')) != expected:
            raise ValueError('REDACTED_1284')
        for name, digest in hashes.items():
            if hashlib.sha256((target / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f'REDACTED_1285{name}')
        return target
    staging = Path(tempfile.mkdtemp(prefix='REDACTED_1286', dir=cache))
    directories = {Path(name).parent for name in contents}
    for directory in list(directories):
        directories.update(directory.parents)

    def project(relative: Path) -> None:
        destination = staging / relative
        destination.mkdir(parents=True, exist_ok=True)
        for entry in (source / relative).iterdir():
            if entry.name in {'REDACTED_1287', '__pycache__'} or entry.suffix == 'REDACTED_1288':
                continue
            child = relative / entry.name
            output = staging / child
            if child.as_posix() in contents:
                output.write_bytes(contents[child.as_posix()])
            elif entry.is_dir():
                if child in directories:
                    project(child)
                else:
                    _directory_link(entry.resolve(), output)
            elif entry.is_file():
                os.link(entry, output)
    project(Path('.'))
    for name, data in contents.items():
        output = staging / name
        if not output.exists():
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(data)
    (staging / marker.name).write_text(json.dumps(expected, ensure_ascii=False), encoding='utf-8')
    staging.rename(target)
    return target
