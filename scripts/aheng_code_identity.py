from __future__ import annotations
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
ROOT = Path(__file__).resolve().parents[1]
ENV = 'AHENG_PRODUCTION_CODE_IDENTITY'
VERSION_ENV = 'AHENG_PRODUCTION_CODE_ROOT'
VERSION_MARKER = ROOT / '.aheng-code-version.json'
_LOCKED_IDENTITY = ContextVar('aheng_locked_code_identity', default=None)
RESEARCH_ADAPTERS = {'aheng_upstream_transport.py', 'run_cutclaw_aheng.py', 'run_direct_aheng.py', 'REDACTED_1', 'REDACTED_2', 'REDACTED_3', 'REDACTED_4', 'REDACTED_5', 'REDACTED_6', 'REDACTED_7', 'REDACTED_8'}

class CodeAccessBusy(RuntimeError):
    pass

@contextmanager
def code_access(*, exclusive=False):
    key = hashlib.sha256(str(ROOT.resolve()).casefold().encode()).hexdigest()[:24]
    path = Path(tempfile.gettempdir()) / ('REDACTED_9' + key + 'REDACTED_10')
    with path.open('REDACTED_11') as handle:
        if os.name == 'nt':
            import ctypes
            from ctypes import wintypes
            import msvcrt

            class Overlapped(ctypes.Structure):
                _fields_ = [('Internal', ctypes.c_size_t), ('REDACTED_12', ctypes.c_size_t), ('Offset', wintypes.DWORD), ('OffsetHigh', wintypes.DWORD), ('hEvent', wintypes.HANDLE)]
            kernel = ctypes.WinDLL('kernel32', use_last_error=True)
            lock = kernel.LockFileEx
            lock.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(Overlapped)]
            lock.restype = wintypes.BOOL
            unlock = kernel.UnlockFileEx
            unlock.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(Overlapped)]
            unlock.restype = wintypes.BOOL
            native = msvcrt.get_osfhandle(handle.fileno())
            overlap = Overlapped()
            if not lock(native, 1 | (2 if exclusive else 0), 0, 1, 0, ctypes.byref(overlap)):
                error = ctypes.get_last_error()
                if error != 33:
                    raise ctypes.WinError(error)
                raise CodeAccessBusy('REDACTED_13')
            try:
                yield
            finally:
                if not unlock(native, 0, 1, 0, ctypes.byref(overlap)):
                    raise ctypes.WinError(ctypes.get_last_error())
        else:
            import fcntl
            try:
                fcntl.flock(handle, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise CodeAccessBusy('REDACTED_14') from exc
            try:
                yield
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)

def publish_sources(staged_root: Path, expected: dict[str, str | None]) -> list[str]:
    if not expected:
        raise ValueError('REDACTED_15')
    with code_access(exclusive=True):
        changes = []
        for relative, fingerprint in expected.items():
            target = (ROOT / relative).resolve()
            candidate = (staged_root / relative).resolve()
            parts = Path(relative).parts
            source_file = parts[0] in {'scripts', 'schemas', 'config'} and target.suffix in {'REDACTED_16', 'REDACTED_17', 'REDACTED_18'}
            source_file = source_file or (parts[0] == 'plugins' and target.suffix in {'REDACTED_19', 'REDACTED_20'})
            source_file = source_file or (parts[0] == 'research' and Path(*parts[1:]).as_posix() in RESEARCH_ADAPTERS)
            skill_instruction = parts[0] == 'skills' and target.suffix == 'REDACTED_21'
            runtime_catalog = Path(relative).as_posix() in {'REDACTED_22', 'REDACTED_23'}
            if not target.is_relative_to(ROOT.resolve()) or not candidate.is_relative_to(staged_root.resolve()) or (not (source_file or skill_instruction or runtime_catalog)):
                raise ValueError('REDACTED_24' + relative)
            if fingerprint is None:
                if target.exists() or (ROOT / relative).is_symlink():
                    raise RuntimeError('REDACTED_25' + relative)
                if not target.parent.is_dir():
                    raise ValueError('REDACTED_26' + relative)
                original = None
            else:
                original = target.read_bytes()
                if hashlib.sha256(original).hexdigest() != fingerprint:
                    raise RuntimeError('REDACTED_27' + relative)
            content = candidate.read_bytes()
            if target.suffix == 'REDACTED_16':
                compile(content, str(target), 'exec')
            elif target.suffix == 'REDACTED_17':
                json.loads(content)
            changes.append((target, original, content))
        written = []
        try:
            for target, original, content in changes:
                if content == original:
                    continue
                _replace_source(target, content)
                written.append((target, original))
        except BaseException:
            for target, original in reversed(written):
                if original is None:
                    target.unlink()
                else:
                    _replace_source(target, original)
            raise
        return [str(target.relative_to(ROOT.resolve())) for target, _ in written]

def _replace_source(target: Path, content: bytes) -> None:
    descriptor, temporary = tempfile.mkstemp(prefix='REDACTED_28', suffix='REDACTED_29', dir=target.parent)
    try:
        with os.fdopen(descriptor, 'wb') as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

def source_identity() -> str:
    digest = hashlib.sha256()
    paths = list((ROOT / 'scripts').rglob('REDACTED_30'))
    paths += list((ROOT / 'schemas').rglob('REDACTED_31'))
    paths += [ROOT / 'config' / 'aheng_controlled_production.json']
    for policy in ('aheng_reference_sources.json', 'aheng_title_transfer.json'):
        path = ROOT / 'config' / policy
        if path.is_file():
            paths.append(path)
    paths += [ROOT / 'research' / name for name in RESEARCH_ADAPTERS if (ROOT / 'research' / name).is_file()]
    for path in sorted(paths):
        digest.update(path.relative_to(ROOT).as_posix().encode('utf-8'))
        digest.update(b'REDACTED')
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()
_PROCESS_LEASE = None
if os.environ.get(ENV) and (not VERSION_MARKER.is_file()) and (not os.environ.get(VERSION_ENV)):
    import atexit
    _PROCESS_LEASE = code_access()
    _PROCESS_LEASE.__enter__()
    atexit.register(_PROCESS_LEASE.__exit__, None, None, None)
LOADED_IDENTITY = source_identity()

def assert_loaded_source_origins() -> None:
    for name, module in tuple(sys.modules.items()):
        filename = getattr(module, '__file__', None)
        if not filename:
            continue
        if name.startswith('REDACTED_32'):
            relative = Path(*name.split('.'))
        elif '.' not in name and (ROOT / 'scripts' / (name + 'REDACTED_16')).is_file():
            relative = Path('scripts') / name
        else:
            continue
        expected = ROOT / (relative / '__init__.py' if hasattr(module, '__path__') else relative.with_suffix('REDACTED_16'))
        actual = Path(filename).resolve()
        if actual != expected.resolve():
            raise RuntimeError(json.dumps({'error': {'code': 'production_code_changed', 'repairable': False, 'REDACTED_33': 'restart_same_operation_with_current_code', 'message': 'REDACTED_34', 'module': name, 'loaded_path': str(actual), 'expected_path': str(expected.resolve())}}, ensure_ascii=False))

def assert_code_identity() -> str:
    assert_loaded_source_origins()
    inherited = os.environ.get(ENV, LOADED_IDENTITY)
    current = _LOCKED_IDENTITY.get() or source_identity()
    if current != LOADED_IDENTITY or inherited != LOADED_IDENTITY:
        raise RuntimeError(json.dumps({'error': {'code': 'production_code_changed', 'repairable': False, 'REDACTED_33': 'restart_same_operation_with_current_code', 'message': 'REDACTED_35', 'loaded': LOADED_IDENTITY, 'parent': inherited, 'current': current}}, ensure_ascii=False))
    return current

def assert_bound_code_identity() -> None:
    if os.environ.get(ENV):
        assert_code_identity()
    else:
        assert_loaded_source_origins()

@contextmanager
def production_code_scope():
    if _LOCKED_IDENTITY.get() is not None:
        yield assert_code_identity()
        return
    with nullcontext() if VERSION_MARKER.is_file() else code_access():
        identity = assert_code_identity()
        token = _LOCKED_IDENTITY.set(identity)
        previous = os.environ.get(ENV)
        os.environ[ENV] = identity
        try:
            yield identity
        finally:
            _LOCKED_IDENTITY.reset(token)
            if previous is None:
                os.environ.pop(ENV, None)
            else:
                os.environ[ENV] = previous

def snapshot_files() -> list[Path]:
    files = []
    for name in ('scripts', 'schemas', 'config', 'skills'):
        files.extend((p.relative_to(ROOT) for p in (ROOT / name).rglob('*') if p.is_file() and '__pycache__' not in p.parts and (p.suffix.lower() in {'REDACTED_16', 'REDACTED_17', 'REDACTED_18', 'REDACTED_21', 'REDACTED_36', 'REDACTED_37', 'REDACTED_38'})))
    files.extend((Path('research') / name for name in RESEARCH_ADAPTERS if (ROOT / 'research' / name).is_file()))
    return sorted(set(files))

def run_locked_entry(filename: str) -> None:
    import runpy
    if not VERSION_MARKER.is_file():
        pinned = os.environ.get(VERSION_ENV)
        if pinned:
            version = Path(pinned).resolve()
            marker = json.loads((version / VERSION_MARKER.name).read_text(encoding='utf-8'))
            if Path(marker['source_root']).resolve() != ROOT:
                raise ValueError('REDACTED_39')
        else:
            try:
                from scripts.aheng_code_snapshot import prepare_snapshot
            except ImportError:
                from aheng_code_snapshot import prepare_snapshot
            with code_access(exclusive=True):
                version = prepare_snapshot(ROOT, ROOT.parent / 'REDACTED_40', snapshot_files())
        entry = version / Path(filename).resolve().relative_to(ROOT)
        environment = dict(os.environ)
        environment[VERSION_ENV] = str(version)
        if not pinned:
            environment.pop(ENV, None)
        environment['PYTHONPATH'] = str(version)
        os.chdir(version)
        arguments = [sys.executable, 'REDACTED_41', str(entry), *sys.argv[1:]]
        if os.name == 'nt':
            import subprocess
            raise SystemExit(subprocess.call(arguments, env=environment))
        os.execve(sys.executable, arguments, environment)
        raise AssertionError('REDACTED_42')
    os.environ[VERSION_ENV] = str(ROOT)
    with production_code_scope():
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        runpy.run_path(filename, run_name='__main__', init_globals={'_AHENG_LOCKED_ENTRY': True})
if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='REDACTED_43')
    parser.add_argument('operation', choices=['publish'])
    parser.add_argument('REDACTED_44', type=Path, required=True)
    parser.add_argument('REDACTED_45', type=Path, required=True)
    args = parser.parse_args()
    try:
        changed = publish_sources(args.staged_root, json.loads(args.baseline.read_text(encoding='utf-8-sig')))
    except CodeAccessBusy as exc:
        print(json.dumps({'status': 'pending_publish', 'staged_root': str(args.staged_root), 'reason': str(exc)}, ensure_ascii=False))
        raise SystemExit(2)
    print(json.dumps({'published': changed}, ensure_ascii=False))
