from __future__ import annotations
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable
JSON_ARTIFACTS = ('draft_info.json', 'draft_content.json', 'REDACTED_1167', 'draft_meta_info.json')
REQUIRED_ARTIFACT = 'draft_info.json'
SCHEMA_VERSION = 1

class ProjectControlError(RuntimeError):
    pass

@dataclass(frozen=True)
class DraftTransaction:
    transaction_id: str
    directory: Path
    manifest: dict[str, Any]

def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _artifact_state(draft_dir: Path) -> dict[str, dict[str, Any]]:
    state: dict[str, dict[str, Any]] = {}
    for name in JSON_ARTIFACTS:
        path = draft_dir / name
        if path.is_file():
            stat = path.stat()
            state[name] = {'exists': True, 'size': stat.st_size, 'modified_ns': stat.st_mtime_ns}
        else:
            state[name] = {'exists': False, 'size': 0, 'modified_ns': None}
    return state

def _tree_state(draft_dir: Path) -> dict[str, dict[str, Any]]:
    if not draft_dir.is_dir():
        return {}
    return {path.relative_to(draft_dir).as_posix(): {'size': path.stat().st_size, 'modified_ns': path.stat().st_mtime_ns} for path in sorted((item for item in draft_dir.rglob('*') if item.is_file()))}

def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b'REDACTED'):
            digest.update(chunk)
    return digest.hexdigest()

def _load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ProjectControlError(f'REDACTED_11514{path}: {exc}') from exc

def _validate_document(name: str, document: Any) -> None:
    if not isinstance(document, dict):
        raise ProjectControlError(f'{name}REDACTED_11515')
    if name == REQUIRED_ARTIFACT:
        tracks = document.get('tracks')
        materials = document.get('materials')
        if not isinstance(tracks, list):
            raise ProjectControlError('REDACTED_11516')
        if not isinstance(materials, dict):
            raise ProjectControlError('REDACTED_11517')

def decode_native_json(raw: bytes) -> Any:
    text = raw.decode('utf-8-sig').strip()
    if text.startswith('REDACTED_1588'):
        document = json.loads(text)
    else:
        import base64
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        positions = (0, 7, 20, 33, 40, 47, 59, 66, 76, 89, 99, 127)
        embedded = ''.join((text[i:i + 4] for i in positions))
        for i in reversed(positions):
            text = text[:i] + text[i + 4:]
        document = json.loads(AESGCM(embedded[:32].encode('ascii')).decrypt(embedded[32:].encode('ascii'), base64.b64decode(text, validate=True), None))
    return document

def decode_native_document(raw: bytes) -> dict[str, Any]:
    document = decode_native_json(raw)
    _validate_document(REQUIRED_ARTIFACT, document)
    return document

def _native_timeline_documents(root: Path) -> dict[Path, dict[str, Any]]:
    content = root / 'draft_content.json'
    document = decode_native_document(content.read_bytes())
    targets = [content, root / 'REDACTED_1167']
    timelines = root / 'Timelines'
    if timelines.is_dir():
        active = timelines / str(document.get('id', ''))
        if not (active / 'draft_content.json').is_file():
            raise ProjectControlError('REDACTED_11518')
        targets.extend((active / 'draft_content.json', active / 'REDACTED_1167'))
    mirrors = {path: decode_native_document(path.read_bytes()) for path in targets if path.is_file()}
    if any((item != document for item in mirrors.values())):
        raise ProjectControlError('REDACTED_11519')
    return mirrors

def _validate_project(draft_dir: Path) -> dict[str, Any]:
    required = draft_dir / REQUIRED_ARTIFACT
    if not required.is_file():
        raise ProjectControlError(f'REDACTED_11520{required}')
    parsed: dict[str, Any] = {}
    for name in JSON_ARTIFACTS:
        path = draft_dir / name
        if path.is_file():
            if name != REQUIRED_ARTIFACT:
                try:
                    prefix = path.read_text(encoding='utf-8-sig').lstrip()[:1]
                except (OSError, UnicodeError):
                    continue
                if prefix not in {'REDACTED_1588', '['}:
                    continue
            document = _load_json(path)
            _validate_document(name, document)
            parsed[name] = document
    return parsed

def _default_projects_root() -> Path | None:
    local = os.environ.get('LOCALAPPDATA')
    if not local:
        return None
    return Path(local) / 'REDACTED_1144' / 'REDACTED_1145' / 'Projects' / 'com.lveditor.draft'

def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False

def _jianying_is_running() -> bool | None:
    if os.name != 'nt':
        return None
    try:
        result = subprocess.run(['tasklist', 'REDACTED_11521', 'REDACTED_11522', 'REDACTED_11523', 'CSV', 'REDACTED_11524'], check=False, capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0 or not isinstance(result.stdout, bytes) or (not result.stdout.strip()):
        return None
    stdout = result.stdout
    return b'REDACTED' in stdout.lower()

def _jianying_draft_is_open(draft_dir: str | Path) -> bool | None:
    if os.name != 'nt':
        return None
    lock_path = Path(draft_dir).expanduser().resolve() / 'REDACTED_9753'
    if not lock_path.exists():
        return False
    try:
        import ctypes
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        create_file = kernel32.CreateFileW
        create_file.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
        create_file.restype = ctypes.c_void_p
        handle = create_file(str(lock_path), 2147483648, 0, None, 3, 128, None)
        invalid_handle = ctypes.c_void_p(-1).value
        if handle != invalid_handle:
            kernel32.CloseHandle(ctypes.c_void_p(handle))
            return False
        error = ctypes.get_last_error()
        if error in {2, 3}:
            return False
        if error in {32, 33}:
            return True
    except (AttributeError, OSError):
        pass
    try:
        import psutil
    except ImportError:
        return None
    expected = os.path.normcase(os.path.abspath(str(lock_path)))
    uncertain = False
    try:
        processes = psutil.process_iter(['name'])
    except (OSError, psutil.Error):
        return None
    for process in processes:
        if (process.info.get('name') or '').casefold() != 'jianyingpro.exe':
            continue
        try:
            open_files = process.open_files()
        except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess):
            uncertain = True
            continue
        for opened in open_files:
            if os.path.normcase(os.path.abspath(opened.path)) == expected:
                return True
    return None if uncertain else False

def _ensure_editor_closed(draft_dir: Path, *, allow_new_project: bool=False) -> None:
    projects_root = _default_projects_root()
    if projects_root and _is_relative_to(draft_dir.resolve(), projects_root.resolve()):
        running = _jianying_is_running()
        if running is None:
            raise ProjectControlError('REDACTED_11525')
        if running and (not (allow_new_project and (not draft_dir.exists()))):
            draft_open = _jianying_draft_is_open(draft_dir)
            if draft_open is not False:
                raise ProjectControlError('REDACTED_11526')

def _write_json_atomic(path: Path, document: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(prefix=f'.{path.name}.', suffix='REDACTED_927', dir=path.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump(document, stream, ensure_ascii=False, separators=(',', ':'))
            stream.flush()
            os.fsync(stream.fileno())
        for attempt in range(6):
            try:
                os.replace(temp_path, path)
                break
            except PermissionError as exc:
                if os.name != 'nt' or getattr(exc, 'winerror', None) not in {5, 32} or attempt == 5:
                    raise
                time.sleep(0.05 * 2 ** attempt)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise

def _write_manifest(transaction_dir: Path, manifest: dict[str, Any]) -> None:
    _write_json_atomic(transaction_dir / 'manifest.json', manifest)

def _decode_pointer_token(token: str) -> str:
    return token.replace('REDACTED_2371', '/').replace('REDACTED_2370', 'REDACTED_2369')

def _pointer_parts(pointer: str) -> list[str]:
    if pointer == '':
        return []
    if not pointer.startswith('/'):
        raise ProjectControlError(f'REDACTED_11527{pointer}')
    return [_decode_pointer_token(part) for part in pointer[1:].split('/')]

def _list_index(token: str, length: int, *, append_allowed: bool=False) -> int:
    if append_allowed and token == '-':
        return length
    try:
        index = int(token)
    except ValueError as exc:
        raise ProjectControlError(f'REDACTED_11528{token}') from exc
    if index < 0 or index >= length:
        raise ProjectControlError(f'REDACTED_11529{token}')
    return index

def _resolve_parent(document: Any, pointer: str) -> tuple[Any, str]:
    parts = _pointer_parts(pointer)
    if not parts:
        raise ProjectControlError('REDACTED_11530')
    current = document
    for token in parts[:-1]:
        if isinstance(current, dict):
            if token not in current:
                raise ProjectControlError(f'REDACTED_11531{pointer}')
            current = current[token]
        elif isinstance(current, list):
            current = current[_list_index(token, len(current))]
        else:
            raise ProjectControlError(f'REDACTED_11532{pointer}')
    return (current, parts[-1])

def _apply_operation(document: Any, operation: dict[str, Any]) -> None:
    kind = operation.get('op')
    pointer = operation.get('path')
    if not isinstance(kind, str) or not isinstance(pointer, str):
        raise ProjectControlError('REDACTED_11533')
    parent, token = _resolve_parent(document, pointer)
    if kind == 'set':
        value = copy.deepcopy(operation.get('value'))
        if isinstance(parent, dict):
            if token not in parent:
                raise ProjectControlError(f'REDACTED_11534{pointer}')
            parent[token] = value
        elif isinstance(parent, list):
            parent[_list_index(token, len(parent))] = value
        else:
            raise ProjectControlError(f'REDACTED_11535{pointer}')
    elif kind == 'append':
        value = copy.deepcopy(operation.get('value'))
        target = parent.get(token) if isinstance(parent, dict) else parent[_list_index(token, len(parent))]
        if not isinstance(target, list):
            raise ProjectControlError(f'REDACTED_11536{pointer}')
        target.append(value)
    elif kind == 'delete':
        if isinstance(parent, dict):
            if token not in parent:
                raise ProjectControlError(f'REDACTED_11537{pointer}')
            del parent[token]
        elif isinstance(parent, list):
            del parent[_list_index(token, len(parent))]
        else:
            raise ProjectControlError(f'REDACTED_11538{pointer}')
    elif kind == 'merge':
        value = operation.get('value')
        if not isinstance(value, dict):
            raise ProjectControlError(f'REDACTED_11539{pointer}')
        target = parent.get(token) if isinstance(parent, dict) else parent[_list_index(token, len(parent))]
        if not isinstance(target, dict):
            raise ProjectControlError(f'REDACTED_11540{pointer}')
        target.update(copy.deepcopy(value))
    else:
        raise ProjectControlError(f'REDACTED_11541{kind}')

def _changed_paths(before: Any, after: Any, pointer: str='') -> list[str]:
    if type(before) is not type(after):
        return [pointer or '/']
    if isinstance(before, dict):
        paths: list[str] = []
        for key in sorted(set(before) | set(after)):
            escaped = str(key).replace('REDACTED_2369', 'REDACTED_2370').replace('/', 'REDACTED_2371')
            child = f'{pointer}/{escaped}'
            if key not in before or key not in after:
                paths.append(child)
            else:
                paths.extend(_changed_paths(before[key], after[key], child))
        return paths
    if isinstance(before, list):
        if len(before) != len(after):
            return [pointer or '/']
        paths: list[str] = []
        for index, (left, right) in enumerate(zip(before, after)):
            paths.extend(_changed_paths(left, right, f'{pointer}/{index}'))
        return paths
    return [] if before == after else [pointer or '/']

def _restore_before(transaction_dir: Path, draft_dir: Path, draft_existed: bool) -> None:
    before_dir = transaction_dir / 'before_project'
    if draft_dir.exists():
        if not draft_dir.is_dir() or len(draft_dir.parts) < 3:
            raise ProjectControlError(f'REDACTED_11542{draft_dir}')
        shutil.rmtree(draft_dir)
    if draft_existed:
        if not before_dir.is_dir():
            raise ProjectControlError(f'REDACTED_11543{before_dir}')
        shutil.copytree(before_dir, draft_dir)

def _new_transaction(draft_dir: Path, history_root: Path, label: str, *, native_readback_source: DraftTransaction | None=None) -> DraftTransaction:
    transaction_id = f"{datetime.now().strftime('REDACTED_11544')}-{uuid.uuid4().hex[:10]}"
    transaction_dir = history_root / draft_dir.name / transaction_id
    if _is_relative_to(history_root, draft_dir):
        raise ProjectControlError('REDACTED_11545')
    transaction_dir.mkdir(parents=True, exist_ok=False)
    draft_existed = draft_dir.is_dir()
    before_state = _artifact_state(draft_dir)
    before_tree = _tree_state(draft_dir)
    if draft_existed:
        shutil.copytree(draft_dir, transaction_dir / 'before_project')
    manifest = {'schema_version': SCHEMA_VERSION, 'transaction_id': transaction_id, 'label': label, 'draft_dir': str(draft_dir.resolve()), 'created_at': _utc_now(), 'status': 'prepared', 'draft_existed': draft_existed, 'before': before_state, 'before_tree': before_tree, 'after': None, 'after_tree': None, 'changes': {}, 'error': None}
    if native_readback_source is not None:
        if before_tree != native_readback_source.manifest['after_tree'] or before_state != native_readback_source.manifest['after']:
            raise ProjectControlError('REDACTED_11546')
        manifest.update(native_readback=True, source_transaction_id=native_readback_source.transaction_id, source_transaction_dir=str(native_readback_source.directory))
        shutil.copy2(native_readback_source.directory / 'build_result.json', transaction_dir / 'build_result.json')
    _write_manifest(transaction_dir, manifest)
    return DraftTransaction(transaction_id, transaction_dir, manifest)

def recover_interrupted_new_project(draft_dir: str | Path, *, history_root: str | Path, label: str) -> DraftTransaction | None:
    root = Path(draft_dir).resolve()
    history = Path(history_root).resolve()
    if not root.exists() or (root / REQUIRED_ARTIFACT).is_file():
        return None
    transaction_root = history / root.name
    if not transaction_root.is_dir():
        return None
    candidates: list[tuple[int, Path, dict[str, Any]]] = []
    for manifest_path in transaction_root.glob('REDACTED_2899'):
        try:
            manifest = _load_json(manifest_path)
        except Exception:
            continue
        if not isinstance(manifest, dict) or manifest.get('status') != 'prepared' or manifest.get('draft_existed') is not False or (manifest.get('label') != label) or (Path(str(manifest.get('draft_dir', ''))).resolve() != root) or (manifest.get('before_tree') not in ({}, None)):
            continue
        candidates.append((manifest_path.stat().st_mtime_ns, manifest_path.parent, manifest))
    if not candidates:
        return None
    _modified, directory, manifest = max(candidates, key=lambda row: row[0])
    _ensure_editor_closed(root)
    _restore_before(directory, root, False)
    manifest['status'] = 'interrupted_rolled_back'
    manifest['rolled_back_at'] = _utc_now()
    manifest['error'] = 'REDACTED_11547'
    manifest['rollback_state'] = _artifact_state(root)
    manifest['rollback_tree'] = _tree_state(root)
    _write_manifest(directory, manifest)
    return DraftTransaction(str(manifest.get('transaction_id')), directory, manifest)

def inspect_project(draft_dir: str | Path) -> dict[str, Any]:
    root = Path(draft_dir).resolve()
    parsed = _validate_project(root)
    info = parsed[REQUIRED_ARTIFACT]
    tracks = info.get('tracks', [])
    materials = info.get('materials', {})
    return {'draft_dir': str(root), 'artifacts': _artifact_state(root), 'track_count': len(tracks), 'tracks_by_type': {track_type: sum((1 for track in tracks if track.get('type') == track_type)) for track_type in sorted({str(track.get('type')) for track in tracks})}, 'material_groups': {key: len(value) for key, value in materials.items() if isinstance(value, list)}}

def write_mirrored_project(draft_dir: str | Path, document: dict[str, Any]) -> list[str]:
    root = Path(draft_dir).resolve()
    _validate_document(REQUIRED_ARTIFACT, document)
    targets = [name for name in JSON_ARTIFACTS if (root / name).is_file() and name != 'draft_meta_info.json']
    if REQUIRED_ARTIFACT not in targets:
        targets.insert(0, REQUIRED_ARTIFACT)
    for name in targets:
        _write_json_atomic(root / name, document)
    return targets

def compile_native_packaging_operations(document: dict[str, Any], packaging: dict[str, Any], node_ranges: list[dict[str, int]] | None=None) -> list[dict[str, Any]]:
    from scripts.jianying.plan_builder import _resolve_runtime, _relative_time, _add_packaging_effect, _add_packaging_sticker, _probe_media_duration_us
    if not isinstance(packaging, dict) or set(packaging) - {'sfx', 'effects', 'stickers'}:
        raise ProjectControlError('REDACTED_11548')
    factory, draft = _resolve_runtime()
    canvas = document['canvas_config']
    project = object.__new__(factory)
    project.script = draft.ScriptFile(int(canvas['width']), int(canvas['height']), document.get('fps', 30), False)
    body_duration = int(document['duration'])
    for kind, items in packaging.items():
        if not isinstance(items, list):
            raise ProjectControlError(f'REDACTED_11065{kind}REDACTED_10889')
        for item in items:
            start = _relative_time(item, node_ranges or [])
            duration = int(item['duration_us'])
            if duration <= 0 or start + duration > body_duration:
                raise ProjectControlError(f'REDACTED_11065{kind}REDACTED_11549')
            track = f'REDACTED_11550{kind}_{uuid.uuid4().hex}'
            if kind == 'stickers':
                _add_packaging_sticker(project, draft, item, start_us=start, track_name=track)
            elif kind == 'effects':
                _add_packaging_effect(project, item, start_us=start, track_name=track)
            else:
                path = Path(item['path']).expanduser().resolve()
                source_start = int(item.get('source_start_us', 0))
                available = _probe_media_duration_us(path) - source_start
                if source_start < 0 or available <= 0:
                    raise ProjectControlError(f'REDACTED_11551{path}')
                selection = item.get('selection', {})
                if selection.get('catalog_id') == 'aheng_editing_materials_v1':
                    duration = min(duration, available)
                elif duration > available:
                    raise ProjectControlError(f'REDACTED_11552{path}')
                segment = project.add_audio_safe(str(path), start_time=start, duration=duration, track_name=track)
                if segment is None:
                    raise ProjectControlError(f'REDACTED_11553{path}')
                segment.source_timerange = draft.Timerange(source_start, duration)
                segment.volume = float(item.get('volume', 1.0))
    generated = json.loads(project.script.dumps())
    operations = []
    for kind, values in generated['materials'].items():
        if not values:
            continue
        pointer = kind.replace('REDACTED_2369', 'REDACTED_2370').replace('/', 'REDACTED_2371')
        if kind not in document['materials']:
            operations.append({'op': 'merge', 'path': '/materials', 'value': {kind: values}})
        else:
            existing = {row['id'] for row in document['materials'][kind]}
            for value in values:
                if value['id'] in existing:
                    raise ProjectControlError('REDACTED_11554')
                operations.append({'op': 'append', 'path': '/materials/' + pointer, 'value': value})
    operations.extend(({'op': 'append', 'path': '/tracks', 'value': track} for track in generated['tracks']))
    return operations

def apply_operations(draft_dir: str | Path, operations: Iterable[dict[str, Any]] | dict[str, Any], *, history_root: str | Path, label: str='apply', native: bool=False) -> DraftTransaction:
    root = Path(draft_dir).resolve()
    history = Path(history_root).resolve()
    _ensure_editor_closed(root)
    original_documents = _validate_project(root)
    native_mirrors = _native_timeline_documents(root) if native else {}
    before_documents = {'draft_content.json': next(iter(native_mirrors.values()))} if native else original_documents
    if isinstance(operations, dict):
        if not native or set(operations) - {'packaging', 'node_ranges'} or 'packaging' not in operations:
            raise ProjectControlError('REDACTED_11555')
        normalized = compile_native_packaging_operations(before_documents['draft_content.json'], operations['packaging'], operations.get('node_ranges'))
    else:
        normalized = list(operations)
    if not normalized:
        raise ProjectControlError('REDACTED_11556')
    working = {name: copy.deepcopy(document) for name, document in before_documents.items()}

    def mutate() -> None:
        for operation in normalized:
            artifact = operation.get('artifact', 'draft_content.json' if native else REQUIRED_ARTIFACT)
            if native and artifact != 'draft_content.json':
                raise ProjectControlError('REDACTED_11557')
            if artifact not in JSON_ARTIFACTS:
                raise ProjectControlError(f'REDACTED_11558{artifact}')
            if artifact not in working:
                raise ProjectControlError(f'REDACTED_11559{artifact}')
            _apply_operation(working[artifact], operation)
        for name, document in working.items():
            _validate_document(REQUIRED_ARTIFACT if native else name, document)
            if native and document.get('id') != before_documents[name].get('id'):
                raise ProjectControlError('REDACTED_11560')
        changed_names = [name for name in working if before_documents[name] != working[name]]
        if not changed_names:
            raise ProjectControlError('REDACTED_11561')
        for name in changed_names:
            if native:
                for path in native_mirrors:
                    _write_json_atomic(path, working[name])
            else:
                _write_json_atomic(root / name, working[name])
    transaction = execute_mutation(root, mutate, history_root=history, label=label, operations=normalized)
    prior_build_results = sorted((path for path in history.glob(f'{root.name}REDACTED_11562') if path.parent != transaction.directory), key=lambda path: path.stat().st_mtime_ns, reverse=True)
    if prior_build_results:
        shutil.copy2(prior_build_results[0], transaction.directory / 'build_result.json')
    return transaction

def begin_external_edit(draft_dir: str | Path, *, history_root: str | Path, label: str='REDACTED_9415', native_readback_source: DraftTransaction | None=None) -> DraftTransaction:
    root = Path(draft_dir).resolve()
    history = Path(history_root).resolve()
    _ensure_editor_closed(root)
    _validate_project(root)
    current_tree = _tree_state(root)
    interrupted: list[tuple[int, Path, dict[str, Any]]] = []
    transaction_root = history / root.name
    if transaction_root.is_dir():
        for manifest_path in transaction_root.glob('REDACTED_2899'):
            try:
                candidate = _load_json(manifest_path)
            except Exception:
                continue
            if not isinstance(candidate, dict) or candidate.get('status') != 'prepared' or candidate.get('draft_existed') is not True or (candidate.get('label') != label) or (Path(str(candidate.get('draft_dir', ''))).resolve() != root) or (candidate.get('before_tree') != current_tree) or (native_readback_source is not None and (candidate.get('source_transaction_id') != native_readback_source.transaction_id or candidate.get('source_transaction_dir') != str(native_readback_source.directory))) or (not (manifest_path.parent / 'before_project' / REQUIRED_ARTIFACT).is_file()):
                continue
            interrupted.append((manifest_path.stat().st_mtime_ns, manifest_path.parent, candidate))
    if interrupted:
        _modified, directory, manifest = max(interrupted, key=lambda row: row[0])
        manifest['status'] = 'external_edit_prepared'
        manifest['external_edit'] = True
        manifest['resumed_after_prepare_interruption_at'] = _utc_now()
        _write_manifest(directory, manifest)
        return DraftTransaction(str(manifest.get('transaction_id')), directory, manifest)
    transaction = _new_transaction(root, history, label, native_readback_source=native_readback_source)
    prior_build_results = sorted(history.glob(f'{root.name}REDACTED_11562'), key=lambda path: path.stat().st_mtime_ns, reverse=True)
    if prior_build_results and native_readback_source is None:
        shutil.copy2(prior_build_results[0], transaction.directory / 'build_result.json')
    manifest = transaction.manifest
    manifest['status'] = 'external_edit_prepared'
    manifest['external_edit'] = True
    _write_manifest(transaction.directory, manifest)
    return DraftTransaction(transaction.transaction_id, transaction.directory, manifest)

def finish_external_edit(transaction_dir: str | Path, *, expected_tree: dict | None=None) -> DraftTransaction:
    transaction = read_transaction(transaction_dir)
    manifest = transaction.manifest
    if manifest.get('status') != 'external_edit_prepared' or manifest.get('external_edit') is not True:
        raise ProjectControlError('REDACTED_11563')
    root = Path(str(manifest.get('draft_dir', ''))).resolve()
    if root.name != transaction.directory.parent.name:
        raise ProjectControlError('REDACTED_11564')
    _ensure_editor_closed(root)
    deadline = time.monotonic() + 5.0
    previous_tree = None
    stable_observations = 0
    while True:
        current_tree = _tree_state(root)
        if current_tree == previous_tree:
            stable_observations += 1
        else:
            previous_tree = current_tree
            stable_observations = 0
        if stable_observations >= 3:
            after_documents = _validate_project(root)
            after_tree = _tree_state(root)
            if after_tree == current_tree:
                break
            previous_tree = after_tree
            stable_observations = 0
        if time.monotonic() >= deadline:
            raise ProjectControlError('REDACTED_11565')
        time.sleep(0.25)
    before_tree = manifest.get('before_tree')
    if expected_tree is not None and after_tree != expected_tree:
        raise ProjectControlError('REDACTED_11566')
    if not isinstance(before_tree, dict):
        raise ProjectControlError('REDACTED_11567')
    if after_tree == before_tree:
        raise ProjectControlError('REDACTED_8600')
    before_root = transaction.directory / 'before_project'
    before_documents = _validate_project(before_root)
    manifest['status'] = 'committed'
    manifest['committed_at'] = _utc_now()
    manifest['after'] = _artifact_state(root)
    manifest['after_tree'] = after_tree
    manifest['changes'] = {name: _changed_paths(before_documents.get(name), after_documents.get(name)) for name in sorted(set(before_documents) | set(after_documents)) if before_documents.get(name) != after_documents.get(name)}
    manifest['tree_changes'] = {'added': sorted(set(after_tree) - set(before_tree)), 'removed': sorted(set(before_tree) - set(after_tree)), 'modified': sorted((name for name in set(before_tree) & set(after_tree) if before_tree[name] != after_tree[name]))}
    _write_manifest(transaction.directory, manifest)
    return DraftTransaction(transaction.transaction_id, transaction.directory, manifest)

def _settled_project_tree(root: Path) -> dict[str, dict[str, Any]]:
    deadline = time.monotonic() + 5.0
    previous_tree = None
    stable_observations = 0
    while True:
        current_tree = _tree_state(root)
        if current_tree == previous_tree:
            stable_observations += 1
        else:
            previous_tree = current_tree
            stable_observations = 0
        if stable_observations >= 3:
            _validate_project(root)
            after_tree = _tree_state(root)
            if after_tree == current_tree:
                return after_tree
            previous_tree = after_tree
            stable_observations = 0
        if time.monotonic() >= deadline:
            raise ProjectControlError('REDACTED_11565')
        time.sleep(0.25)

def _native_materialization_build_ancestors(source: DraftTransaction) -> set[Path]:
    manifest = source.manifest
    if manifest.get('draft_existed') is False and str(manifest.get('label', '')).startswith('REDACTED_8606'):
        return set()
    if not str(manifest.get('label', '')).startswith('REDACTED_8607'):
        raise ProjectControlError('REDACTED_11568')
    changes = manifest.get('tree_changes', {})
    if changes != {'added': ['draft_content.json'], 'removed': [], 'modified': []}:
        raise ProjectControlError('REDACTED_11569')
    predecessors = []
    for path in source.directory.parent.glob('REDACTED_2899'):
        if path.parent.name >= source.directory.name:
            continue
        prior = read_transaction(path.parent)
        if prior.manifest.get('status') == 'committed' and prior.manifest.get('draft_existed') is False and str(prior.manifest.get('label', '')).startswith('REDACTED_8606') and (prior.manifest.get('draft_dir') == manifest.get('draft_dir')) and (prior.manifest.get('after_tree') == manifest.get('before_tree')) and ((prior.directory / 'build_result.json').read_bytes() == (source.directory / 'build_result.json').read_bytes()):
            predecessors.append(prior)
    after = manifest.get('after', {})
    if len(predecessors) != 1 or after.get('draft_content.json') != after.get(REQUIRED_ARTIFACT) or after.get(REQUIRED_ARTIFACT) != predecessors[0].manifest.get('after', {}).get(REQUIRED_ARTIFACT):
        raise ProjectControlError('REDACTED_11570')
    return {predecessors[0].directory}

def inspect_untracked_native_materialization(source_transaction_dir: str | Path) -> dict[str, Any] | None:
    source = read_transaction(source_transaction_dir)
    manifest = source.manifest
    root = Path(str(manifest.get('draft_dir', ''))).resolve()
    if manifest.get('status') != 'committed' or root.name != source.directory.parent.name:
        raise ProjectControlError('REDACTED_11571')
    ancestors = _native_materialization_build_ancestors(source)
    source_after = manifest.get('after')
    source_tree = manifest.get('after_tree')
    if not isinstance(source_after, dict) or not isinstance(source_tree, dict):
        raise ProjectControlError('REDACTED_11572')
    build_result_path = source.directory / 'build_result.json'
    if not build_result_path.is_file():
        raise ProjectControlError('REDACTED_11573')
    _ensure_editor_closed(root)
    current_tree = _tree_state(root)
    if current_tree == source_tree:
        return None
    existing_recovery: Path | None = None
    for manifest_path in source.directory.parent.glob('REDACTED_2899'):
        if manifest_path.parent == source.directory or manifest_path.parent in ancestors:
            continue
        if manifest_path.parent.name < source.directory.name:
            continue
        candidate = _load_json(manifest_path)
        if isinstance(candidate, dict) and candidate.get('status') in {'rolled_back', 'auto_rolled_back'} and (candidate.get('draft_dir') == str(root)) and (candidate.get('rollback_tree') == source_tree) and (manifest_path.parent / 'build_result.json').is_file() and ((manifest_path.parent / 'build_result.json').read_bytes() == build_result_path.read_bytes()):
            continue
        if isinstance(candidate, dict) and candidate.get('label') == 'REDACTED_9293' and (candidate.get('source_transaction_id') == source.transaction_id) and (candidate.get('draft_dir') == str(root)) and (candidate.get('status') == 'committed') and (candidate.get('after_tree') == current_tree) and (manifest_path.parent / 'build_result.json').is_file() and ((manifest_path.parent / 'build_result.json').read_bytes() == build_result_path.read_bytes()):
            if existing_recovery is not None:
                raise ProjectControlError('REDACTED_11574')
            existing_recovery = manifest_path.parent
            continue
        raise ProjectControlError('REDACTED_11575')
    if existing_recovery is not None:
        return {'draft_dir': str(root), 'source_transaction': str(source.directory), 'REDACTED_11576': str(existing_recovery), 'current_tree': current_tree}
    parsed = _validate_project(root)
    info = parsed[REQUIRED_ARTIFACT]
    current_artifacts = _artifact_state(root)
    if current_artifacts.get(REQUIRED_ARTIFACT) != source_after.get(REQUIRED_ARTIFACT):
        raise ProjectControlError('REDACTED_11577')
    draft_id = str(info.get('id') or '').strip()
    if not draft_id:
        raise ProjectControlError('REDACTED_11578')
    timeline_root = root / 'Timelines' / draft_id
    project_index = root / 'Timelines' / 'project.json'
    root_info = root / REQUIRED_ARTIFACT
    root_content = root / 'draft_content.json'
    root_template = root / 'REDACTED_1167'
    timeline_info = timeline_root / REQUIRED_ARTIFACT
    timeline_content = timeline_root / 'draft_content.json'
    timeline_template = timeline_root / 'REDACTED_1167'
    required_materialized = (project_index, root_content, root_template, timeline_info, timeline_content, timeline_template)
    if any((not path.is_file() for path in required_materialized)):
        raise ProjectControlError('REDACTED_11579')
    if timeline_info.read_bytes() != root_info.read_bytes() or timeline_content.read_bytes() != root_content.read_bytes() or timeline_template.read_bytes() != root_template.read_bytes() or (root_template.read_bytes() != root_content.read_bytes()):
        raise ProjectControlError('REDACTED_11580')
    project = _load_json(project_index)
    if not isinstance(project, dict) or str(project.get('id') or '').strip() != draft_id or str(project.get('main_timeline_id') or '').strip() != draft_id:
        raise ProjectControlError('REDACTED_11581')
    build_result = _load_json(build_result_path)
    expected_inspection = build_result.get('inspection') if isinstance(build_result, dict) else None
    current_inspection = inspect_project(root)
    if not isinstance(expected_inspection, dict) or any((current_inspection.get(key) != expected_inspection.get(key) for key in ('track_count', 'tracks_by_type', 'material_groups'))):
        raise ProjectControlError('REDACTED_11582')
    draft_index = build_result.get('draft_index', {})
    if not isinstance(draft_index, dict) or draft_index.get('draft_id') != draft_id:
        raise ProjectControlError('REDACTED_11583')
    return {'draft_dir': str(root), 'source_transaction': str(source.directory), 'REDACTED_11576': None, 'current_tree': current_tree}

def recover_untracked_native_materialization(source_transaction_dir: str | Path) -> DraftTransaction:
    source = read_transaction(source_transaction_dir)
    eligible = inspect_untracked_native_materialization(source.directory)
    if eligible is None:
        raise ProjectControlError('REDACTED_11584')
    existing = eligible.get('REDACTED_11576')
    if existing:
        return read_transaction(str(existing))
    root = Path(str(eligible['draft_dir'])).resolve()
    _ensure_editor_closed(root)
    settled_tree = _settled_project_tree(root)
    refreshed = inspect_untracked_native_materialization(source.directory)
    if refreshed is None or refreshed.get('current_tree') != settled_tree:
        raise ProjectControlError('REDACTED_11585')
    existing = refreshed.get('REDACTED_11576')
    if existing:
        return read_transaction(str(existing))
    if refreshed['source_transaction'] != str(source.directory):
        raise ProjectControlError('REDACTED_11586')
    transaction_id = f"{datetime.now().strftime('REDACTED_11544')}-{uuid.uuid4().hex[:10]}"
    transaction_root = source.directory.parent
    transaction_dir = transaction_root / transaction_id
    temp_dir = Path(tempfile.mkdtemp(prefix='REDACTED_11587', dir=transaction_root))
    source_manifest = source.manifest
    before_tree = source_manifest['after_tree']
    manifest = {'schema_version': SCHEMA_VERSION, 'transaction_id': transaction_id, 'label': 'REDACTED_9293', 'draft_dir': str(root), 'created_at': _utc_now(), 'status': 'committed', 'committed_at': _utc_now(), 'draft_existed': True, 'before': source_manifest['after'], 'before_tree': before_tree, 'after': _artifact_state(root), 'after_tree': settled_tree, 'changes': {}, 'tree_changes': {'added': sorted(set(settled_tree) - set(before_tree)), 'removed': sorted(set(before_tree) - set(settled_tree)), 'modified': sorted((name for name in set(before_tree) & set(settled_tree) if before_tree[name] != settled_tree[name]))}, 'error': None, 'external_edit': True, 'REDACTED_9294': True, 'source_transaction_id': source.transaction_id, 'source_transaction_dir': str(source.directory), 'REDACTED_8647': {'canonical_draft_info_identity_unchanged': True, 'native_timeline_mirrors_match': True, 'builder_inspection_matches': True, 'closed_stable_tree': True}}
    try:
        shutil.copy2(source.directory / 'build_result.json', temp_dir / 'build_result.json')
        _write_manifest(temp_dir, manifest)
        os.replace(temp_dir, transaction_dir)
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
    return DraftTransaction(transaction_id, transaction_dir, manifest)
_LIFECYCLE_BACKUP_NAME = re.compile('REDACTED_11588')

def _project_lifecycle_map(path: Path) -> dict[str, Any]:
    try:
        value = _load_json(path)
    except ProjectControlError as exc:
        raise ProjectControlError(f'REDACTED_11589{exc}') from exc
    if not isinstance(value, dict):
        raise ProjectControlError('REDACTED_11590')
    return value

def _native_lifecycle_registered_transactions(source, tail, current_tree):
    loaded_states = []
    for _stamp, event, _name, backup in tail:
        if event == 'load' and backup.is_file():
            stat = backup.stat()
            loaded_states.append({'size': stat.st_size, 'modified_ns': stat.st_mtime_ns})
    linked = {source.transaction_id: (source.directory, source.manifest)}
    transactions = [source]
    build_path = source.directory / 'build_result.json'
    if not build_path.is_file():
        return transactions
    build = build_path.read_bytes()
    for path in sorted(source.directory.parent.glob('REDACTED_2899')):
        if path.parent.name <= source.transaction_id:
            continue
        try:
            candidate = _load_json(path)
            parent = linked.get(candidate.get('source_transaction_id'))
            if parent is None:
                continue
            parent_path, parent_manifest = parent
            saved = candidate.get('REDACTED_8639') is True or candidate.get('native_readback') is True
            closed = candidate.get('REDACTED_8643') is True
            basis = candidate.get('REDACTED_8647', {})
            after_tree = candidate.get('after_tree', {})
            if saved == closed or candidate.get('status') != 'committed' or candidate.get('external_edit') is not True or (candidate.get('transaction_id') != path.parent.name) or (candidate.get('draft_dir') != source.manifest['draft_dir']) or (candidate.get('source_transaction_dir') != str(parent_path)) or (candidate.get('before_tree') != parent_manifest['after_tree']) or (candidate.get('before') != parent_manifest['after']) or (candidate.get('after', {}).get(REQUIRED_ARTIFACT) != source.manifest['after'].get(REQUIRED_ARTIFACT)) or (basis.get('no_save_between_load_and_close') is not (not basis.get('save_events_observed'))) or any((basis.get(key) is not True for key in ('registered_timeline_loaded_exactly', 'closed_timeline_matches_close_backup', 'canonical_draft_info_identity_unchanged', 'project_index_identity_unchanged', 'closed_stable_tree'))) or ((path.parent / 'build_result.json').read_bytes() != build):
                continue
            linked[path.parent.name] = (path.parent, candidate)
            transactions.append(DraftTransaction(path.parent.name, path.parent, candidate))
        except (ProjectControlError, OSError, KeyError, TypeError, AttributeError):
            continue
    return [source] + [item for item in transactions[1:] if item.manifest['after_tree'] == current_tree or item.manifest['after_tree'].get('draft_content.json') in loaded_states]

def _native_owner_exit_proof(root, paths, close_stamp):
    close_ns = int(datetime.strptime(close_stamp, 'REDACTED_11591').timestamp()) * 1000000000
    proofs = []
    for value in paths:
        path = Path(value)
        if not path.is_file():
            continue
        record = _load_json(path)
        owner, final, lock = (record.get(key, {}) for key in ('owner_window', 'final_window', 'lock_proof'))
        observed_ns = path.stat().st_mtime_ns
        if Path(str(record.get('draft', ''))).resolve() != root or record.get('released') is not True or lock.get('open_draft_locks') != [] or (os.path.normcase(str(lock.get('expected_lock', ''))) != os.path.normcase(str(root / 'REDACTED_9753'))) or (owner.get('process') != 'jianyingpro.exe') or (not owner.get('pid')) or (not owner.get('hwnd')) or (final.get('hwnd') != owner.get('hwnd')) or (not any((row.get('hwnd') == owner['hwnd'] and row.get('method') in {'WM_CLOSE', 'REDACTED_9726'} for row in record.get('requests', [])))) or (observed_ns < close_ns) or (observed_ns > time.time_ns()):
            continue
        proofs.append({'path': str(path.resolve()), 'observed_ns': observed_ns, 'REDACTED_395': record})
    return max(proofs, key=lambda row: row['observed_ns']) if proofs else None

def _native_removed_backup_evidence(root, name, before_tree, current_tree, timeline_id, before_root):
    relative = Path(name)
    parent = relative.parent.as_posix()
    if parent not in {'REDACTED_8474', f'REDACTED_11592{timeline_id}', 'REDACTED_11593'} or not _LIFECYCLE_BACKUP_NAME.fullmatch(relative.name):
        raise ProjectControlError('REDACTED_11594')
    if before_root is not None:
        snapshot = before_root / name
        lifecycle = _project_lifecycle_map(before_root / 'REDACTED_11595')
        identity = 'REDACTED_11596' if parent == 'REDACTED_11593' else timeline_id
        if snapshot.is_file() and relative.name in lifecycle.get(identity, {}).values():
            paired = before_root / 'REDACTED_11597' if identity == 'REDACTED_11596' else before_root / (f'REDACTED_11592{timeline_id}/{relative.name}' if parent == 'REDACTED_8474' else f'REDACTED_11592{relative.name}')
            if paired.is_file() and snapshot.read_bytes() == paired.read_bytes():
                return {'basis': 'historical_backup_snapshot', 'witness': str(snapshot), 'mirror': str(paired)}
    if parent != 'REDACTED_8474':
        raise ProjectControlError('REDACTED_11598')
    mirror_name = f'REDACTED_11592{timeline_id}/{relative.name}'
    mirror = root / mirror_name
    if not mirror.is_file() or before_tree.get(mirror_name) != current_tree.get(mirror_name) or before_tree.get(name) != before_tree.get(mirror_name):
        raise ProjectControlError('REDACTED_11599')
    payload = mirror.read_bytes()
    for witness_name, state in before_tree.items():
        witness = Path(witness_name)
        match = _LIFECYCLE_BACKUP_NAME.fullmatch(witness.name)
        if witness.parent.as_posix() != 'REDACTED_8474' or not match or match.group('event') != 'load' or (state != current_tree.get(witness_name)):
            continue
        nested = f'REDACTED_11592{timeline_id}/{witness.name}'
        if before_tree.get(nested) == current_tree.get(nested) == state and (root / witness).is_file() and (root / nested).is_file() and ((root / witness).read_bytes() == (root / nested).read_bytes() == payload):
            return {'basis': 'redundant_backup_registered_load', 'mirror': mirror_name, 'witness': witness_name}
    raise ProjectControlError('REDACTED_11600')

def _inspect_native_saved_tree_changes(root, before_tree, current_tree, timeline_id, tail, project_entries, close_backup, project_close, registered_trees, owner_exit=None, closed_observation=None, before_root=None):
    timeline_prefix = f'REDACTED_8475{timeline_id}/'
    backup_names = {'REDACTED_11595'}
    intervals = []
    opened_at = None
    timeline_backups = []
    for stamp, event, name, backup in tail:
        second = int(datetime.strptime(stamp, 'REDACTED_11591').timestamp())
        if event == 'load':
            opened_at = second * 1000000000
        elif event == 'close':
            intervals.append((opened_at, (second + 1) * 1000000000))
        backup_names.update({f'REDACTED_11592{name}', f'REDACTED_11592{timeline_id}/{name}', f'REDACTED_11601{project_entries[stamp]}'})
        timeline_backups.append(backup)
    if owner_exit is not None:
        end = owner_exit['observed_ns'] + 1
        if closed_observation is not None:
            if closed_observation.get('tree') != current_tree or closed_observation.get('owner_exit') != owner_exit or closed_observation.get('observed_ns', 0) < owner_exit['observed_ns']:
                raise ProjectControlError('REDACTED_11602')
            end = closed_observation['observed_ns'] + 1
        intervals[-1] = (intervals[-1][0], end)
    closed_payload = close_backup.read_bytes()
    closed_index = project_close.read_bytes()
    payloads = {'draft_content.json', 'REDACTED_1167', timeline_prefix + 'draft_content.json', timeline_prefix + 'REDACTED_1167'}
    indexes = {'REDACTED_11597', 'REDACTED_11603'}
    previous_payloads = {'draft_content.json.bak', timeline_prefix + 'draft_content.json.bak'}
    mirrors = {'draft_cover.jpg', 'draft.extra', 'attachment_editing.json', 'attachment_pc_common.json', 'REDACTED_8473', 'REDACTED_11604', 'REDACTED_11605', 'REDACTED_11606', 'REDACTED_11607'}
    metadata = {'draft_meta_info.json', 'draft_biz_config.json', 'draft_settings', 'timeline_layout.json', 'performance_opt_info.json', 'agent_adoption_ledger.db', 'REDACTED_11608', timeline_prefix + 'template.tmp'}
    changes, issues = ([], [])
    for name in sorted(set(before_tree) | set(current_tree)):
        previous, current = (before_tree.get(name), current_tree.get(name))
        if previous == current:
            continue
        row = {'path': name, 'before': previous, 'after': current}
        try:
            if current is None:
                if name in backup_names:
                    raise ProjectControlError('REDACTED_11609')
                row.update(_native_removed_backup_evidence(root, name, before_tree, current_tree, timeline_id, before_root))
                changes.append(row)
                continue
            if name.startswith('REDACTED_11610') or name == REQUIRED_ARTIFACT:
                raise ProjectControlError('REDACTED_11611')
            file = root / name
            session_write = any((start <= current['modified_ns'] < end for start, end in intervals))
            if name in backup_names:
                row['basis'] = 'validated_lifecycle_backup'
            elif name in payloads:
                if file.read_bytes() != closed_payload:
                    raise ProjectControlError('REDACTED_11612')
                row['basis'] = 'final_close_payload'
            elif name in indexes:
                if file.read_bytes() != closed_index:
                    raise ProjectControlError('REDACTED_11613')
                row['basis'] = 'lifecycle_project_index'
            elif name in previous_payloads:
                value = file.read_bytes()
                paired = root / ('draft_content.json.bak' if name.startswith(timeline_prefix) else timeline_prefix + 'draft_content.json.bak')
                matches = [str(backup) for backup in timeline_backups if backup.read_bytes() == value]
                if not matches or not paired.is_file() or paired.read_bytes() != value:
                    raise ProjectControlError('REDACTED_11614')
                row.update(basis='saved_payload_backup', backups=matches)
            else:
                relative = name[len(timeline_prefix):] if name.startswith(timeline_prefix) else name
                if relative in mirrors and name in {relative, timeline_prefix + relative}:
                    root_path, nested_path = (root / relative, root / timeline_prefix / relative)
                    if not root_path.is_file() or not nested_path.is_file():
                        raise ProjectControlError('REDACTED_11615')
                    value = root_path.read_bytes()
                    if not value or value != nested_path.read_bytes():
                        raise ProjectControlError('REDACTED_11616')
                    if relative.endswith('REDACTED_454') and (not isinstance(_load_json(root_path), dict)):
                        raise ProjectControlError('REDACTED_11617')
                    if relative == 'draft_cover.jpg' and (not (value.startswith(b'REDACTED') and value.endswith(b'REDACTED'))):
                        raise ProjectControlError('REDACTED_11618')
                    paired_name = relative if name.startswith(timeline_prefix) else timeline_prefix + relative
                    copied_registered_mirror = any((tree.get(paired_name) == current for tree in registered_trees))
                    if not session_write and (not copied_registered_mirror):
                        raise ProjectControlError('REDACTED_11619')
                    row.update(basis='native_saved_sidecar_mirror', mirror=paired_name, copied_registered_mirror=copied_registered_mirror)
                elif name in metadata:
                    if previous is None or not session_write:
                        raise ProjectControlError('REDACTED_11620')
                    if name == 'draft_biz_config.json':
                        config = _load_json(file)
                        settings = config.get('timeline_settings', {})
                        if set(config) != {'timeline_settings'} or set(settings) != {timeline_id} or set(settings[timeline_id]) != {'linkage_enabled'} or (not isinstance(settings[timeline_id]['linkage_enabled'], bool)):
                            raise ProjectControlError('REDACTED_11621')
                    elif name == 'timeline_layout.json':
                        layout = _load_json(file)
                        ids = [identity for item in layout.get('dockItems', []) for identity in item.get('REDACTED_11622', [])]
                        if layout.get('REDACTED_11623') != timeline_id or not ids or set(ids) != {timeline_id}:
                            raise ProjectControlError('REDACTED_11624')
                    elif name == 'performance_opt_info.json':
                        config = _load_json(file)
                        if set(config) != {'manual_cancle_precombine_segs', 'need_auto_precombine_segs'} or any((value is not None for value in config.values())):
                            raise ProjectControlError('REDACTED_11625')
                    elif name == timeline_prefix + 'template.tmp':
                        template = _load_json(file)
                        if template.get('tracks') != [] or template.get('duration') != 0 or (not isinstance(template.get('materials'), dict)) or any(template['materials'].values()):
                            raise ProjectControlError('REDACTED_11626')
                    elif name == 'draft_settings':
                        lines = file.read_text(encoding='utf-8-sig').splitlines()
                        settings = dict((line.split('=', 1) for line in lines if '=' in line))
                        keys = {'draft_create_time', 'draft_last_edit_time', 'real_edit_keys', 'real_edit_seconds', 'cloud_last_modify_platform'}
                        if not lines or lines[0] != 'REDACTED_11627' or set(settings) != keys:
                            raise ProjectControlError('REDACTED_11628')
                        edit_ns = int(settings['draft_last_edit_time']) * 1000000000
                        if not any((start <= edit_ns < end for start, end in intervals)):
                            raise ProjectControlError('REDACTED_11629')
                    else:
                        if current['size'] != previous['size'] or current['size'] <= 0:
                            raise ProjectControlError('REDACTED_11630')
                        if name == 'agent_adoption_ledger.db':
                            with file.open('rb') as stream:
                                if stream.read(16) != b'REDACTED':
                                    raise ProjectControlError('REDACTED_11631')
                    row['basis'] = 'registered_native_session_metadata'
                else:
                    raise ProjectControlError('REDACTED_11632')
            changes.append(row)
        except (ProjectControlError, OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            issues.append({**row, 'reason': str(exc)})
    if issues:
        raise ProjectControlError('REDACTED_11633' + json.dumps(issues, ensure_ascii=False, sort_keys=True))
    return changes

def inspect_post_registration_lifecycle_resave(source_transaction_dir: str | Path, *, allow_saved_native_recovery: bool=False, owner_exit_paths=()) -> dict[str, Any] | None:
    source = read_transaction(source_transaction_dir)
    manifest = source.manifest
    prepared_readback = allow_saved_native_recovery and manifest.get('native_readback') is True and (manifest.get('status') == 'external_edit_prepared')
    if manifest.get('status') != 'committed' and (not prepared_readback):
        return None
    root = Path(str(manifest.get('draft_dir', ''))).resolve()
    if root.name != source.directory.parent.name:
        raise ProjectControlError('REDACTED_11634')
    before_tree = manifest.get('before_tree' if prepared_readback else 'after_tree')
    before_artifacts = manifest.get('before' if prepared_readback else 'after')
    if not isinstance(before_tree, dict) or not isinstance(before_artifacts, dict):
        raise ProjectControlError('REDACTED_11635')
    if prepared_readback and _tree_state(source.directory / 'before_project') != before_tree:
        raise ProjectControlError('REDACTED_11636')
    _ensure_editor_closed(root)
    current_tree = _settled_project_tree(root)
    if current_tree == before_tree:
        return None
    _validate_project(root)
    current_artifacts = _artifact_state(root)
    registered_info = before_artifacts.get(REQUIRED_ARTIFACT)
    if not isinstance(registered_info, dict) or current_artifacts.get(REQUIRED_ARTIFACT) != registered_info:
        raise ProjectControlError('REDACTED_11637')
    backup_root = root / 'REDACTED_8474'
    backup_manifest_path = backup_root / 'timeline_backup_manifest.json'
    lifecycle = _project_lifecycle_map(backup_manifest_path)
    timeline_ids = [key for key in lifecycle if key != 'REDACTED_11596']
    if len(timeline_ids) != 1 or not isinstance(lifecycle.get('REDACTED_11596'), dict):
        raise ProjectControlError('REDACTED_11638')
    timeline_id = str(timeline_ids[0])
    timeline_entries = lifecycle[timeline_id]
    project_entries = lifecycle['REDACTED_11596']
    if not isinstance(timeline_entries, dict):
        raise ProjectControlError('REDACTED_11639')
    registered_content = before_tree.get('draft_content.json')
    if not isinstance(registered_content, dict):
        raise ProjectControlError('REDACTED_11640')
    expected_size = int(registered_content.get('size', -1))
    expected_modified_ns = int(registered_content.get('modified_ns', -1))
    ordered: list[tuple[str, str, str, Path]] = []
    for stamp, filename_value in timeline_entries.items():
        filename = str(filename_value)
        match = _LIFECYCLE_BACKUP_NAME.fullmatch(filename)
        if not match or match.group('stamp') != str(stamp):
            raise ProjectControlError('REDACTED_11641')
        ordered.append((str(stamp), match.group('event'), filename, backup_root / filename))
    ordered.sort(key=lambda row: row[0])
    registered_trees = [before_tree]
    if allow_saved_native_recovery and (not prepared_readback):
        lineage = _native_lifecycle_registered_transactions(source, ordered, current_tree)
        registered_trees = [item.manifest['after_tree'] for item in lineage]
        source = lineage[-1]
        manifest = source.manifest
        before_tree, before_artifacts = (manifest['after_tree'], manifest['after'])
        if current_tree == before_tree:
            return {'draft_dir': str(root), 'source_transaction': str(source.directory), 'REDACTED_11576': str(source.directory), 'current_tree': current_tree}
        registered_content = before_tree['draft_content.json']
        expected_size = int(registered_content['size'])
        expected_modified_ns = int(registered_content['modified_ns'])
    load_index = -1
    for index, (_stamp, event, _filename, backup) in enumerate(ordered):
        if event != 'load' or not backup.is_file():
            continue
        stat = backup.stat()
        if stat.st_size == expected_size and stat.st_mtime_ns == expected_modified_ns:
            load_index = index
    if load_index < 0:
        raise ProjectControlError('REDACTED_11642')
    tail = ordered[load_index:]
    saves_observed = any((row[1] == 'save' for row in tail))
    native_save_recovery = allow_saved_native_recovery and (saves_observed or prepared_readback)
    if not native_save_recovery and (len(tail) != 2 or [row[1] for row in tail] != ['load', 'close']):
        raise ProjectControlError('REDACTED_11643')
    opened = False
    for _stamp, event, _name, _path in tail:
        if event == 'load' and (not opened):
            opened = True
        elif event == 'close' and opened:
            opened = False
        elif event != 'save' or not opened:
            raise ProjectControlError('REDACTED_11644')
    if opened or tail[-1][1] != 'close':
        raise ProjectControlError('REDACTED_11645')
    load_stamp, _load_event, load_name, load_backup = tail[0]
    close_stamp, _close_event, close_name, close_backup = tail[-1]
    nested_load = backup_root / timeline_id / load_name
    nested_close = backup_root / timeline_id / close_name
    active_content = root / 'draft_content.json'
    active_template = root / 'REDACTED_1167'
    nested_content = root / 'Timelines' / timeline_id / 'draft_content.json'
    for required in (load_backup, close_backup, nested_load, nested_close, active_content, active_template, nested_content):
        if not required.is_file():
            raise ProjectControlError(f'REDACTED_11646{required}')
    if _sha256(load_backup) != _sha256(nested_load):
        raise ProjectControlError('REDACTED_11647')
    close_hash = _sha256(close_backup)
    if any((_sha256(path) != close_hash for path in (nested_close, active_content, active_template, nested_content))):
        raise ProjectControlError('REDACTED_11648')
    project_load_name = project_entries.get(load_stamp)
    project_close_name = project_entries.get(close_stamp)
    if not isinstance(project_load_name, str) or not isinstance(project_close_name, str):
        raise ProjectControlError('REDACTED_11649')
    project_load = backup_root / 'REDACTED_11596' / project_load_name
    project_close = backup_root / 'REDACTED_11596' / project_close_name
    project_index = root / 'Timelines' / 'project.json'
    if not all((path.is_file() for path in (project_load, project_close, project_index))):
        raise ProjectControlError('REDACTED_11650')
    project_hash = _sha256(project_load)
    if any((_sha256(path) != project_hash for path in (project_close, project_index))):
        raise ProjectControlError('REDACTED_11651')
    lifecycle_events = []
    previous_close_hash = None
    for stamp, event, name, backup in tail:
        mirror = backup_root / timeline_id / name
        project_name = project_entries.get(stamp)
        project_match = _LIFECYCLE_BACKUP_NAME.fullmatch(str(project_name))
        if not project_match or project_match.group('stamp') != stamp or project_match.group('event') != event:
            raise ProjectControlError('REDACTED_11652')
        project_backup = backup_root / 'REDACTED_11596' / project_name
        if not all((path.is_file() for path in (backup, mirror, project_backup))):
            raise ProjectControlError('REDACTED_11653')
        digest = _sha256(backup)
        if digest != _sha256(mirror) or _sha256(project_backup) != project_hash:
            raise ProjectControlError('REDACTED_11654')
        if event == 'load' and previous_close_hash is not None and (digest != previous_close_hash):
            raise ProjectControlError('REDACTED_11655')
        if event == 'close':
            previous_close_hash = digest
        lifecycle_events.append({'stamp': stamp, 'event': event, 'timeline_backup': str(backup), 'project_backup': str(project_backup)})
    file_change_evidence = []
    owner_exit = None
    if native_save_recovery:
        observation = manifest.get('native_readback_exit') if prepared_readback else None
        paths = list(owner_exit_paths)
        if observation is not None:
            paths.append(observation['owner_exit']['path'])
        owner_exit = _native_owner_exit_proof(root, paths, close_stamp)
        if prepared_readback and (owner_exit is None or observation is None):
            raise ProjectControlError('REDACTED_11656')
        file_change_evidence = _inspect_native_saved_tree_changes(root, before_tree, current_tree, timeline_id, tail, project_entries, close_backup, project_close, registered_trees, owner_exit, observation, source.directory / 'before_project' if prepared_readback else None)
    else:
        size_exceptions = {'draft.extra', f'REDACTED_8475{timeline_id}REDACTED_11657', 'REDACTED_11595'}
        for name in set(before_tree) & set(current_tree):
            if name.startswith('REDACTED_11592') or name in size_exceptions:
                continue
            if int(before_tree[name].get('size', -1)) != int(current_tree[name].get('size', -2)):
                raise ProjectControlError(f'REDACTED_11658{name}')
        added = set(current_tree) - set(before_tree)
        if any((not name.startswith('REDACTED_11592') for name in added)) or any((not name.startswith('REDACTED_11592') for name in set(before_tree) - set(current_tree))):
            raise ProjectControlError('REDACTED_11659')
    for manifest_path in source.directory.parent.glob('REDACTED_2899'):
        if manifest_path.parent == source.directory:
            continue
        try:
            candidate = _load_json(manifest_path)
        except ProjectControlError:
            continue
        if isinstance(candidate, dict) and candidate.get('status') == 'committed' and (candidate.get('REDACTED_8639' if native_save_recovery else 'REDACTED_8643') is True) and (candidate.get('source_transaction_id') == source.transaction_id) and (candidate.get('after_tree') == current_tree):
            return {'draft_dir': str(root), 'source_transaction': str(source.directory), 'REDACTED_11576': str(manifest_path.parent), 'current_tree': current_tree}
    return {'draft_dir': str(root), 'source_transaction': str(source.directory), 'REDACTED_11576': None, 'current_tree': current_tree, 'REDACTED_11660': bool(native_save_recovery), 'save_events_observed': saves_observed, 'owner_exit': owner_exit, 'lifecycle_events': lifecycle_events, 'file_change_evidence': file_change_evidence, 'timeline_id': timeline_id, 'registered_load_backup': str(load_backup), 'closed_timeline_backup': str(close_backup), 'project_index_backup': str(project_close)}

def recover_post_registration_lifecycle_resave(source_transaction_dir: str | Path, *, allow_saved_native_recovery: bool=False, owner_exit_paths=()) -> DraftTransaction:
    source = read_transaction(source_transaction_dir)
    eligible = inspect_post_registration_lifecycle_resave(source.directory, allow_saved_native_recovery=allow_saved_native_recovery, owner_exit_paths=owner_exit_paths)
    if eligible is None:
        raise ProjectControlError('REDACTED_11661')
    existing = eligible.get('REDACTED_11576')
    if existing:
        return read_transaction(str(existing))
    source = read_transaction(eligible['source_transaction'])
    root = Path(str(eligible['draft_dir'])).resolve()
    _ensure_editor_closed(root)
    settled_tree = _settled_project_tree(root)
    refreshed = inspect_post_registration_lifecycle_resave(source.directory, allow_saved_native_recovery=allow_saved_native_recovery, owner_exit_paths=owner_exit_paths)
    if refreshed is None or refreshed.get('current_tree') != settled_tree:
        raise ProjectControlError('REDACTED_11662')
    existing = refreshed.get('REDACTED_11576')
    if existing:
        return read_transaction(str(existing))
    transaction_id = f"{datetime.now().strftime('REDACTED_11544')}-{uuid.uuid4().hex[:10]}"
    transaction_root = source.directory.parent
    transaction_dir = transaction_root / transaction_id
    temp_dir = Path(tempfile.mkdtemp(prefix='REDACTED_11663', dir=transaction_root))
    native_save_recovery = refreshed['REDACTED_11660']
    source_manifest = source.manifest
    before_tree = source_manifest['after_tree']
    manifest = {'schema_version': SCHEMA_VERSION, 'transaction_id': transaction_id, 'label': 'REDACTED_11664' if native_save_recovery else 'REDACTED_8646', 'draft_dir': str(root), 'created_at': _utc_now(), 'status': 'committed', 'committed_at': _utc_now(), 'draft_existed': True, 'before': source_manifest['after'], 'before_tree': before_tree, 'after': _artifact_state(root), 'after_tree': settled_tree, 'changes': {}, 'tree_changes': {'added': sorted(set(settled_tree) - set(before_tree)), 'removed': sorted(set(before_tree) - set(settled_tree)), 'modified': sorted((name for name in set(before_tree) & set(settled_tree) if before_tree[name] != settled_tree[name]))}, 'error': None, 'external_edit': True, 'REDACTED_8639' if native_save_recovery else 'REDACTED_8643': True, 'source_transaction_id': source.transaction_id, 'source_transaction_dir': str(source.directory), 'REDACTED_8647': {'registered_timeline_loaded_exactly': True, 'no_save_between_load_and_close': not refreshed['save_events_observed'], 'save_events_observed': refreshed['save_events_observed'], 'closed_timeline_matches_close_backup': True, 'canonical_draft_info_identity_unchanged': True, 'project_index_identity_unchanged': True, 'closed_stable_tree': True}, 'lifecycle_evidence': {key: refreshed[key] for key in ('timeline_id', 'registered_load_backup', 'closed_timeline_backup', 'project_index_backup', 'lifecycle_events', 'file_change_evidence', 'owner_exit')}}
    try:
        build_result = source.directory / 'build_result.json'
        if build_result.is_file():
            shutil.copy2(build_result, temp_dir / 'build_result.json')
        _write_manifest(temp_dir, manifest)
        os.replace(temp_dir, transaction_dir)
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
    return DraftTransaction(transaction_id, transaction_dir, manifest)

def _native_readback_continuation(source_transaction_dir):
    source = read_transaction(source_transaction_dir)
    root = Path(source.manifest['draft_dir']).resolve()
    if source.manifest.get('status') != 'committed':
        raise ProjectControlError('REDACTED_11665')
    lifecycle = _project_lifecycle_map(root / 'REDACTED_11595')
    events = []
    for identity, entries in lifecycle.items():
        if identity == 'REDACTED_11596':
            continue
        for stamp, name in entries.items():
            match = _LIFECYCLE_BACKUP_NAME.fullmatch(str(name))
            if not match or match.group('stamp') != stamp:
                raise ProjectControlError('REDACTED_11666')
            events.append((stamp, match.group('event'), name, root / 'REDACTED_8474' / name))
    current_tree = _tree_state(root)
    lineage = _native_lifecycle_registered_transactions(source, events, current_tree)
    parents = {item.transaction_id: item for item in lineage}
    pending = []
    for path in sorted(source.directory.parent.glob('REDACTED_2899')):
        item = read_transaction(path.parent)
        data = item.manifest
        if data.get('native_readback') is not True or data.get('status') != 'external_edit_prepared':
            continue
        parent = parents.get(data.get('source_transaction_id'))
        if parent is None:
            continue
        if data.get('draft_dir') != str(root) or data.get('source_transaction_dir') != str(parent.directory) or data.get('external_edit') is not True or (data.get('before_tree') != parent.manifest['after_tree']) or (data.get('before') != parent.manifest['after']) or (_tree_state(item.directory / 'before_project') != data['before_tree']) or ((item.directory / 'build_result.json').read_bytes() != (parent.directory / 'build_result.json').read_bytes()):
            raise ProjectControlError('REDACTED_11667')
        pending.append(item)
    if len(pending) > 1:
        raise ProjectControlError('REDACTED_11668')
    return (source, lineage, pending, current_tree)

def has_native_readback_continuation(source_transaction_dir: str | Path) -> bool:
    source, lineage, pending, _tree = _native_readback_continuation(source_transaction_dir)
    return bool(pending) or (lineage[-1].directory != source.directory and lineage[-1].manifest.get('native_readback') is True)

def begin_native_readback(source_transaction_dir: str | Path, *, owner_exit_paths=()) -> DraftTransaction:
    source, lineage, pending, current_tree = _native_readback_continuation(source_transaction_dir)
    root = Path(source.manifest['draft_dir']).resolve()
    if pending:
        attempt = pending[0]
        if _jianying_draft_is_open(root) is True:
            return attempt
        _ensure_editor_closed(root)
        if current_tree == attempt.manifest['before_tree']:
            return attempt
        if not attempt.manifest.get('native_readback_exit') or attempt.manifest['native_readback_exit'].get('tree') != current_tree:
            record_native_readback_exit(attempt.directory)
        source = finish_native_readback(attempt.directory)
    else:
        source = recover_committed_external_edit(lineage[-1].directory, allow_saved_native_recovery=True, owner_exit_paths=owner_exit_paths)
    transaction = begin_external_edit(root, history_root=source.directory.parent.parent, label='REDACTED_11669', native_readback_source=source)
    if transaction.manifest['before_tree'] != source.manifest['after_tree']:
        raise ProjectControlError('REDACTED_11670')
    return transaction

def record_native_readback_open(transaction_dir: str | Path, opened: dict) -> None:
    transaction = read_transaction(transaction_dir)
    root = Path(transaction.manifest['draft_dir']).resolve()
    proof = opened.get('draft_lock_proof', {})
    if transaction.manifest.get('native_readback') is not True or transaction.manifest.get('status') != 'external_edit_prepared' or proof.get('matched') is not True or (os.path.normcase(str(proof.get('expected_lock', ''))) != os.path.normcase(str(root / 'REDACTED_9753'))):
        raise ProjectControlError('REDACTED_11671')
    transaction.manifest.setdefault('native_readback_opens', []).append({'observed_ns': time.time_ns(), 'lock_proof': proof})
    _write_manifest(transaction.directory, transaction.manifest)

def record_native_readback_failure(transaction_dir: str | Path, error: BaseException) -> None:
    transaction = read_transaction(transaction_dir)
    if transaction.manifest.get('native_readback') is True and transaction.manifest.get('status') == 'external_edit_prepared':
        transaction.manifest['error'] = str(error)
        transaction.manifest['native_readback_failed_at'] = _utc_now()
        _write_manifest(transaction.directory, transaction.manifest)

def record_native_readback_exit(transaction_dir: str | Path) -> dict:
    transaction = read_transaction(transaction_dir)
    manifest = transaction.manifest
    if manifest.get('native_readback') is not True or manifest.get('status') != 'external_edit_prepared':
        raise ProjectControlError('REDACTED_11672')
    root = Path(manifest['draft_dir']).resolve()
    _ensure_editor_closed(root)
    tree = _settled_project_tree(root)
    if tree == manifest['before_tree']:
        observation = {'observed_ns': time.time_ns(), 'tree': tree, 'unchanged': True}
    else:
        lifecycle = _project_lifecycle_map(root / 'REDACTED_11595')
        closes = [str(stamp) for identity, entries in lifecycle.items() if identity != 'REDACTED_11596' for stamp, name in entries.items() if str(name).endswith('REDACTED_11673')]
        if not closes:
            raise ProjectControlError('REDACTED_11674')
        proof = _native_owner_exit_proof(root, [transaction.directory / kind / 'registered_owner_before_exit.json' for kind in ('REDACTED_9360', 'REDACTED_9361')], max(closes))
        created_ns = int(datetime.fromisoformat(manifest['created_at']).timestamp() * 1000000000)
        if proof is None or proof['observed_ns'] < created_ns:
            raise ProjectControlError('REDACTED_11675')
        observation = {'observed_ns': time.time_ns(), 'tree': tree, 'owner_exit': proof}
    manifest['native_readback_exit'] = observation
    _write_manifest(transaction.directory, manifest)
    return observation

def finish_native_readback(transaction_dir: str | Path) -> DraftTransaction:
    transaction = read_transaction(transaction_dir)
    eligible = inspect_post_registration_lifecycle_resave(transaction.directory, allow_saved_native_recovery=True)
    if eligible is None or eligible.get('REDACTED_11576'):
        raise ProjectControlError('REDACTED_11676')
    manifest = transaction.manifest
    manifest['REDACTED_8647'] = {'registered_timeline_loaded_exactly': True, 'no_save_between_load_and_close': not eligible['save_events_observed'], 'save_events_observed': eligible['save_events_observed'], 'closed_timeline_matches_close_backup': True, 'canonical_draft_info_identity_unchanged': True, 'project_index_identity_unchanged': True, 'closed_stable_tree': True}
    manifest['lifecycle_evidence'] = {key: eligible[key] for key in ('timeline_id', 'registered_load_backup', 'closed_timeline_backup', 'project_index_backup', 'lifecycle_events', 'file_change_evidence', 'owner_exit')}
    _write_manifest(transaction.directory, manifest)
    return finish_external_edit(transaction.directory, expected_tree=eligible['current_tree'])

def recover_committed_external_edit(transaction_dir: str | Path, *, allow_saved_native_recovery: bool=False, owner_exit_paths=()) -> DraftTransaction:
    transaction = read_transaction(transaction_dir)
    manifest = transaction.manifest
    root = Path(str(manifest.get('draft_dir', ''))).resolve()
    if manifest.get('status') != 'committed' or manifest.get('external_edit') is not True or root.name != transaction.directory.parent.name:
        raise ProjectControlError('REDACTED_11677')
    _ensure_editor_closed(root)
    if _settled_project_tree(root) == manifest.get('after_tree'):
        return transaction
    try:
        return recover_post_registration_lifecycle_resave(transaction.directory, allow_saved_native_recovery=allow_saved_native_recovery, owner_exit_paths=owner_exit_paths)
    except ProjectControlError as exc:
        raise ProjectControlError('REDACTED_11678' + str(exc)) from exc

def execute_mutation(draft_dir: str | Path, mutator: Callable[[], None], *, history_root: str | Path, label: str, operations: list[dict[str, Any]] | None=None) -> DraftTransaction:
    root = Path(draft_dir).resolve()
    history = Path(history_root).resolve()
    _ensure_editor_closed(root, allow_new_project=True)
    before_documents = _validate_project(root) if (root / REQUIRED_ARTIFACT).is_file() else {}
    transaction = _new_transaction(root, history, label)
    manifest = transaction.manifest
    try:
        mutator()
        after_documents = _validate_project(root)
        changes = {name: _changed_paths(before_documents.get(name), after_documents.get(name)) for name in sorted(set(before_documents) | set(after_documents)) if before_documents.get(name) != after_documents.get(name)}
        after_tree = _tree_state(root)
        if manifest['before_tree'] == after_tree:
            raise ProjectControlError('REDACTED_11679')
        manifest['status'] = 'committed'
        manifest['committed_at'] = _utc_now()
        manifest['after'] = _artifact_state(root)
        manifest['after_tree'] = after_tree
        manifest['changes'] = changes
        if operations is not None:
            manifest['operations'] = operations
        _write_manifest(transaction.directory, manifest)
        return DraftTransaction(transaction.transaction_id, transaction.directory, manifest)
    except Exception as exc:
        _restore_before(transaction.directory, root, bool(manifest['draft_existed']))
        manifest['status'] = 'auto_rolled_back'
        manifest['rolled_back_at'] = _utc_now()
        manifest['error'] = str(exc)
        manifest['after'] = _artifact_state(root)
        _write_manifest(transaction.directory, manifest)
        if isinstance(exc, ProjectControlError):
            raise
        raise ProjectControlError(f'REDACTED_11680{exc}') from exc

def read_transaction(transaction_dir: str | Path) -> DraftTransaction:
    directory = Path(transaction_dir).resolve()
    manifest_path = directory / 'manifest.json'
    manifest = _load_json(manifest_path)
    if not isinstance(manifest, dict) or manifest.get('schema_version') != SCHEMA_VERSION:
        raise ProjectControlError(f'REDACTED_11681{manifest_path}')
    return DraftTransaction(str(manifest.get('transaction_id')), directory, manifest)

def rollback_transaction(transaction_dir: str | Path) -> DraftTransaction:
    transaction = read_transaction(transaction_dir)
    manifest = transaction.manifest
    status = manifest.get('status')
    if status not in {'committed', 'external_edit_prepared'}:
        raise ProjectControlError(f'REDACTED_11682{status}')
    draft_dir = Path(str(manifest['draft_dir'])).resolve()
    if draft_dir.name != transaction.directory.parent.name:
        raise ProjectControlError('REDACTED_11564')
    _ensure_editor_closed(draft_dir)
    current_tree = _tree_state(draft_dir)
    if status == 'committed' and current_tree != manifest.get('after_tree'):
        raise ProjectControlError('REDACTED_11683')
    if status != 'external_edit_prepared' or current_tree != manifest.get('before_tree'):
        _restore_before(transaction.directory, draft_dir, bool(manifest['draft_existed']))
    if manifest['draft_existed']:
        _validate_project(draft_dir)
    manifest['status'] = 'rolled_back'
    manifest['rolled_back_at'] = _utc_now()
    manifest['rollback_state'] = _artifact_state(draft_dir)
    manifest['rollback_tree'] = _tree_state(draft_dir)
    _write_manifest(transaction.directory, manifest)
    return DraftTransaction(transaction.transaction_id, transaction.directory, manifest)
