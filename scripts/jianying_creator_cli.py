from __future__ import annotations
'REDACTED_9277'
import json
import os
from pathlib import Path
import subprocess
import sys

def _version_key(path: Path) -> tuple[int, ...]:
    parts: list[int] = []
    for token in path.name.split('.'):
        digits = ''.join((ch for ch in token if ch.isdigit()))
        parts.append(int(digits or 0))
    return tuple(parts)

def find_creator_cli() -> Path:
    local_app_data = Path(os.environ.get('LOCALAPPDATA', ''))
    apps_root = local_app_data / 'REDACTED_1144' / 'Apps'
    candidates = sorted(apps_root.glob('REDACTED_9278'), key=lambda path: _version_key(path.parents[4]), reverse=True)
    if not candidates:
        raise FileNotFoundError('REDACTED_9279')
    return candidates[0]

def invoke(arguments: list[str], *, cwd: Path | None=None) -> subprocess.CompletedProcess[str]:
    cli = find_creator_cli()
    return subprocess.run(['node', str(cli), *arguments], cwd=str(cwd or Path.cwd()), text=True, capture_output=True, check=False)

def main(argv: list[str] | None=None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    try:
        completed = invoke(arguments)
    except (OSError, FileNotFoundError) as exc:
        print(json.dumps({'ok': False, 'code': 'REDACTED_9280', 'reason': str(exc)}, ensure_ascii=False))
        return 1
    if completed.stdout:
        sys.stdout.write(completed.stdout)
    if completed.stderr:
        sys.stderr.write(completed.stderr)
    return completed.returncode
if __name__ == '__main__':
    raise SystemExit(main())
