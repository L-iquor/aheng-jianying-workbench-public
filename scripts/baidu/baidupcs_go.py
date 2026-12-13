from __future__ import annotations
import argparse
import shutil
import tempfile
from contextlib import contextmanager
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
try:
    from scripts.aheng_runtime import package_operation_lease
    from scripts.content_package_gate import claim_delivery_upload, complete_delivery_upload, archive_package, guard_delivery_upload_execution, guard_package, load_state, record_cloud_archive_verification, record_cloud_verification, _expected_output_slots, _registered_export_slots
except ModuleNotFoundError:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from scripts.aheng_runtime import package_operation_lease
    from scripts.content_package_gate import claim_delivery_upload, complete_delivery_upload, archive_package, guard_delivery_upload_execution, guard_package, load_state, record_cloud_archive_verification, record_cloud_verification, _expected_output_slots, _registered_export_slots
DEFAULT_EXE = Path(os.environ['LOCALAPPDATA']) / 'CodexTools' / 'REDACTED_10701' / 'REDACTED_10702' / 'REDACTED_10703' / 'REDACTED_10704'
FEISHU_BRIDGE = Path(__file__).resolve().parents[1] / 'feishu_progress_bridge.py'

def resolve_executable() -> Path:
    configured = os.environ.get('BAIDUPCS_GO_BIN')
    executable = Path(configured) if configured else DEFAULT_EXE
    executable = executable.expanduser().resolve()
    if not executable.is_file():
        raise FileNotFoundError(f'REDACTED_10705{executable}')
    return executable

def _sanitize_output(value: str) -> str:
    return '\n'.join((line for line in value.splitlines() if not re.match('REDACTED_10706', line, re.IGNORECASE))).strip()

def _remote_error(value: str) -> bool:
    normalized = value.casefold()
    return any((marker in normalized for marker in ('REDACTED_10707', 'REDACTED_10708', 'REDACTED_10709')))

def run_command(arguments: list[str], timeout: int) -> str:
    completed = subprocess.run([str(resolve_executable()), *arguments], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, check=False)
    raw = '\n'.join((item for item in (completed.stdout, completed.stderr) if item)).strip()
    sanitized = _sanitize_output(raw)
    if completed.returncode != 0 or _remote_error(raw):
        raise RuntimeError(f"REDACTED_10710{completed.returncode}): {' '.join(arguments)}\n{sanitized}")
    return sanitized

def _remote_file_metadata(remote_path: str, timeout: int) -> dict[str, object] | None:
    completed = subprocess.run([str(resolve_executable()), 'meta', remote_path], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, check=False)
    raw = '\n'.join((item for item in (completed.stdout, completed.stderr) if item)).strip()
    if re.search('REDACTED_10711', raw):
        return None
    sanitized = _sanitize_output(raw)
    if completed.returncode != 0 or _remote_error(raw):
        raise RuntimeError(f'REDACTED_10712{remote_path}\n{sanitized}')
    match = re.search('REDACTED_10713', sanitized)
    if match is None:
        raise RuntimeError(f'REDACTED_10714{remote_path}')
    modified = re.search('REDACTED_10715', sanitized, re.IGNORECASE)
    if modified is None:
        raise RuntimeError(f'REDACTED_10716{remote_path}')
    return {'remote_path': remote_path, 'bytes': int(match.group(1)), 'modified_at': modified.group(1).strip()}

def _remote_file_size(remote_path: str, timeout: int) -> int | None:
    metadata = _remote_file_metadata(remote_path, timeout)
    return int(metadata['bytes']) if metadata is not None else None

def sync_feishu_completion(package: str, timeout: int) -> dict:
    completed = subprocess.run([sys.executable, str(FEISHU_BRIDGE), 'sync', 'REDACTED_9145', 'REDACTED_9147', 'REDACTED_4620', package, 'REDACTED_9150'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=max(30, timeout), check=False)
    raw = '\n'.join((item for item in (completed.stdout, completed.stderr) if item)).strip()
    if completed.returncode != 0:
        raise RuntimeError(f'REDACTED_10717{raw}')
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f'REDACTED_10718{raw}') from exc
    confirmed = result.get('confirmed') if isinstance(result, dict) else None
    matches = [item for item in confirmed or [] if isinstance(item, dict) and str(item.get('REDACTED_4590', '')).strip() == package and (str(item.get('REDACTED_4588', '')).strip() == 'REDACTED_4589')]
    if len(matches) != 1:
        raise RuntimeError(f'REDACTED_10719{package}')
    return matches[0]

def _feishu_completed_record(package: str, timeout: int) -> dict:
    completed = subprocess.run([sys.executable, str(FEISHU_BRIDGE), 'list'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=max(30, timeout), check=False)
    if completed.returncode != 0:
        raise RuntimeError(f'REDACTED_10720{completed.stderr.strip()}')
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError('REDACTED_10721') from exc
    matches = [item for item in result.get('REDACTED_3494', []) if isinstance(item, dict) and str(item.get('REDACTED_4590', '')).strip() == package and (str(item.get('REDACTED_4588', '')).strip() == 'REDACTED_4589')]
    if len(matches) != 1:
        raise RuntimeError(f'REDACTED_10722{package}')
    return matches[0]

def _remote_path_exists(remote_path: str, timeout: int) -> bool:
    completed = subprocess.run([str(resolve_executable()), 'meta', remote_path], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, check=False)
    raw = '\n'.join((item for item in (completed.stdout, completed.stderr) if item)).strip()
    if '31066' in raw and ('REDACTED_10723' in raw or 'REDACTED_10724' in raw.casefold()):
        return False
    if completed.returncode != 0 or _remote_error(raw):
        raise RuntimeError(f'REDACTED_10725{remote_path}\n{_sanitize_output(raw)}')
    return True

def _verify_already_completed_delivery(package: str, timeout: int, user_quote: str, source: str) -> dict:
    record = _feishu_completed_record(package, timeout)
    package_root = Path(str(record.get('REDACTED_9115', ''))).expanduser().resolve()
    delivery_root = package_root / 'REDACTED_1749'
    allowed_roots = (delivery_root / 'REDACTED_5004', delivery_root / 'REDACTED_1750')
    local_files = sorted((path.resolve() for root in allowed_roots if root.is_dir() for path in root.iterdir() if path.is_file()))
    if not local_files or not all((path.stat().st_size > 0 for path in local_files)):
        raise RuntimeError(f'REDACTED_10726{delivery_root}')
    completed_root = PurePosixPath('REDACTED_10727') / package / 'REDACTED_1749'
    verified = []
    for local_path in local_files:
        relative = local_path.relative_to(delivery_root).as_posix()
        remote_path = str(completed_root / relative)
        metadata = _remote_file_metadata(remote_path, timeout)
        local_size = int(local_path.stat().st_size)
        if metadata is None or int(metadata['bytes']) != local_size:
            raise RuntimeError(f"REDACTED_10728{remote_path}REDACTED_10729{local_size}REDACTED_10730{(None if metadata is None else metadata['bytes'])}")
        verified.append({'source': str(local_path), **metadata, 'disposition': 'already_completed_exact_remote_file'})
    live_root = f'REDACTED_8792{package}'
    if _remote_path_exists(live_root, timeout):
        raise RuntimeError(f'REDACTED_10731{live_root}')
    return {'schema_version': 1, 'package': package, 'resumed_from': 'completed_external_state', 'authorization': {'user_quote': user_quote, 'source': source}, 'completed_root': f'REDACTED_8800{package}', 'verified_files': verified, 'feishu_completion': record, 'upload_invocations': 0}

def _registered_package_snapshot(package: str) -> dict:
    data = load_state()
    candidates = []
    active = data.get('active')
    if isinstance(active, dict):
        candidates.append(active)
    candidates.extend((item for item in data.get('suspended_packages', []) if isinstance(item, dict)))
    matches = [item for item in candidates if item.get('name') == package]
    if len(matches) != 1:
        raise RuntimeError(f'REDACTED_10732{package}')
    return matches[0]

def _cover_omission_authorized(package_record: dict, slot: str) -> bool:
    operations: list[dict] = []
    current = package_record.get('current_operation')
    if isinstance(current, dict):
        operations.append(current)
    saved = package_record.get('saved_operations')
    if isinstance(saved, dict):
        for snapshot in saved.values():
            if not isinstance(snapshot, dict):
                continue
            operation = snapshot.get('current_operation')
            if isinstance(operation, dict):
                operations.append(operation)
    normalized_slot = slot.strip().upper()
    for operation in operations:
        scope = {str(value).strip().upper() for value in operation.get('scope_slots', [])}
        quote = str(operation.get('user_text', ''))
        if operation.get('kind') in {'cloud_cut_tts', 'cloud_cut_original'} and normalized_slot in scope and any((value in quote for value in ('REDACTED_1767', 'REDACTED_1768', 'REDACTED_1769'))):
            return True
    return False

def _package_upload_specs(package_record: dict) -> list[str]:
    package = str(package_record.get('name', ''))
    exports = package_record.get('evidence', {}).get('exports', {})
    expected_slots = _expected_output_slots(package_record)
    actual_slots = _registered_export_slots(exports) if isinstance(exports, dict) else set()
    if not isinstance(exports, dict) or actual_slots != expected_slots:
        raise RuntimeError(f'REDACTED_10733{sorted(expected_slots)}REDACTED_10734{sorted(actual_slots)}')
    uploads: list[str] = []
    for item in sorted(exports.values(), key=lambda value: Path(str(value.get('path', ''))).name):
        video = Path(str(item.get('path', ''))).expanduser().resolve()
        project = item.get('jianying_project')
        slot = str(project.get('slot', '')).strip().upper() if isinstance(project, dict) else ''
        if not video.is_file():
            raise RuntimeError(f'REDACTED_10735{video}')
        uploads.append(f'{video}REDACTED_10736{video.name}')
        cover_value = item.get('cover')
        cover_path = str(cover_value.get('path', '')).strip() if isinstance(cover_value, dict) else ''
        if cover_path:
            cover = Path(cover_path).expanduser().resolve()
            if not cover.is_file():
                raise RuntimeError(f'REDACTED_10737{cover}')
            uploads.append(f'{cover}REDACTED_10738{cover.name}')
        elif not slot or not _cover_omission_authorized(package_record, slot):
            raise RuntimeError(f'REDACTED_10739{slot or video.name}')
    return list(dict.fromkeys(uploads))

def _resume_or_claim(package: str, local_root: Path, remote_root: str, uploads: list[str], user_quote: str, source: str, authorization_scopes: list[str]) -> dict:
    proposed = {(str(Path(value.split('=>', 1)[0]).resolve()), value.split('=>', 1)[1]) for value in uploads}
    data = load_state()
    claimed = [item for item in data.get('delivery_upload_claims', []) if item.get('package') == package and item.get('status') == 'claimed']
    for item in claimed:
        existing = {(str(Path(str(entry.get('source', ''))).resolve()), str(entry.get('destination', ''))) for entry in item.get('uploads', [])}
        existing_scopes = set(item.get('authorization', {}).get('scopes', []))
        if existing == proposed and set(authorization_scopes).issubset(existing_scopes):
            return item
    if claimed:
        raise RuntimeError(f'REDACTED_10740{package}')
    return claim_delivery_upload(package, local_root, remote_root, uploads, user_quote, source, authorization_scopes)['claim']

@contextmanager
def _delivery_upload_directory(local_root: Path, claim: dict):
    root = local_root.resolve()
    expected = {Path(str(item['source'])).resolve() for item in claim['uploads']}
    if not expected or any((not p.is_relative_to(root) or not p.is_file() for p in expected)):
        raise RuntimeError('REDACTED_10741')
    if any((p.is_symlink() for p in root.rglob('*'))):
        raise RuntimeError('REDACTED_10742')
    actual = {p.resolve() for p in root.rglob('*') if p.is_file()}
    if actual == expected:
        _validate_claim_covers_delivery_folder(root, claim)
        yield root
        return
    with tempfile.TemporaryDirectory(prefix='REDACTED_10743') as temporary:
        staged_root = Path(temporary) / root.name
        staged_claim = {**claim, 'uploads': []}
        for item in claim['uploads']:
            source = Path(str(item['source'])).resolve()
            before = source.stat()
            destination = staged_root / source.relative_to(root)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            after, copied = (source.stat(), destination.stat())
            if before.st_size != int(item['size']) or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or (copied.st_size, copied.st_mtime_ns) != (before.st_size, before.st_mtime_ns):
                raise RuntimeError('REDACTED_10744')
            staged_claim['uploads'].append({**item, 'source': str(destination)})
        _validate_claim_covers_delivery_folder(staged_root, staged_claim)
        yield staged_root

def _validate_claim_covers_delivery_folder(local_root: Path, claim: dict) -> None:
    root = local_root.expanduser().resolve()
    if not root.is_dir() or root.is_symlink():
        raise RuntimeError(f'REDACTED_10745{root}')
    symlinks = [path for path in root.rglob('*') if path.is_symlink()]
    if symlinks:
        raise RuntimeError(f'REDACTED_10746{symlinks[0]}')
    actual = {path.resolve() for path in root.rglob('*') if path.is_file()}
    expected = {Path(str(item.get('source', ''))).expanduser().resolve() for item in claim.get('uploads', [])}
    missing = sorted((str(path) for path in expected - actual))
    extra = sorted((str(path) for path in actual - expected))
    if missing or extra:
        raise RuntimeError(f'REDACTED_10747{missing}REDACTED_3683{extra}')

def upload_package(package: str, timeout: int, user_quote: str, source: str, authorization_scopes: list[str], completed_conflict_backup: str | None=None) -> dict:
    try:
        package_record = _registered_package_snapshot(package)
    except RuntimeError:
        return _verify_already_completed_delivery(package, timeout, user_quote, source)
    stage = str(package_record.get('stage', ''))
    if stage == 'cloud_verified':
        return {'schema_version': 1, 'package': package, 'resumed_from': 'cloud_verified', 'completed_folder_move': move_package_cloud_to_completed(package, timeout, user_quote, source, completed_conflict_backup), 'feishu_completion': sync_feishu_completion(package, timeout)}
    if stage != 'user_accepted':
        try:
            return _verify_already_completed_delivery(package, timeout, user_quote, source)
        except RuntimeError as completed_error:
            raise RuntimeError(f'REDACTED_10748{stage}REDACTED_10749{completed_error}') from completed_error
    local_root = Path(str(package_record.get('root', ''))).resolve() / 'REDACTED_1749'
    remote_root = f'REDACTED_7923{package}'
    uploads = _package_upload_specs(package_record)
    authorization_scopes = list(dict.fromkeys([*authorization_scopes, 'archive']))
    claim = _resume_or_claim(package, local_root, remote_root, uploads, user_quote, source, authorization_scopes)
    results = []
    claim = guard_delivery_upload_execution(package, str(claim['claim_id']), local_root, '/' + str(PurePosixPath(str(claim['remote_root']))), directory_uploads=claim['uploads'])
    existing_remote_sizes = {}
    for item in claim.get('uploads', []):
        destination = PurePosixPath(str(item['destination']))
        remote_path = '/' + str(PurePosixPath(str(claim['remote_root'])) / destination)
        remote_size = _remote_file_size(remote_path, timeout)
        existing_remote_sizes[remote_path] = remote_size
        if remote_size is not None and remote_size != int(item['size']):
            raise RuntimeError(f'REDACTED_10750{remote_path}')
    with _delivery_upload_directory(local_root, claim) as upload_root:
        run_command(['upload', str(upload_root), '/' + str(PurePosixPath(str(claim['remote_root']))), 'REDACTED_10751', 'skip'], timeout)
    for item in claim.get('uploads', []):
        source_path = Path(str(item['source'])).resolve()
        destination = PurePosixPath(str(item['destination']))
        remote_path = '/' + str(PurePosixPath(str(claim['remote_root'])) / destination)
        expected_size = int(item['size'])
        remote_metadata = _remote_file_metadata(remote_path, timeout)
        if remote_metadata is None:
            raise RuntimeError(f'REDACTED_10752{remote_path}')
        actual_size = int(remote_metadata['bytes'])
        if actual_size != expected_size:
            raise RuntimeError(f'REDACTED_10753{remote_path}REDACTED_8736{expected_size}REDACTED_3720{actual_size}')
        results.append({'source': str(source_path), 'remote_path': remote_path, 'bytes': actual_size, 'modified_at': str(remote_metadata['modified_at']), 'previous_remote_bytes': existing_remote_sizes[remote_path], 'disposition': 'exact_remote_file_kept' if existing_remote_sizes[remote_path] == actual_size else 'folder_batch_uploaded'})
    evidence = {'schema_version': 1, 'package': package, 'claim_id': claim['claim_id'], 'remote_root': '/' + str(PurePosixPath(str(claim['remote_root']))), 'upload_invocations': 1, 'verified_at': datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds'), 'files': results}
    complete_delivery_upload(package, str(claim['claim_id']), results, f'REDACTED_10754{len(results)}REDACTED_10755')
    record_cloud_verification(package, f'REDACTED_8792{package}REDACTED_7937', results)
    evidence['completed_folder_move'] = move_package_cloud_to_completed(package, timeout, user_quote, source, completed_conflict_backup)
    evidence['feishu_completion'] = sync_feishu_completion(package, timeout)
    return evidence

def move_package_cloud_to_completed(package: str, timeout: int, user_quote: str, authorization_source: str, completed_conflict_backup: str | None=None) -> dict:
    record = _registered_package_snapshot(package)
    if record.get('stage') != 'cloud_verified':
        raise RuntimeError('REDACTED_10756')
    expected_source = f'REDACTED_8792{package}'
    expected_destination = f'REDACTED_8800{package}'
    expected_files: list[tuple[str, str, int]] = []
    for item in record.get('evidence', {}).get('exports', {}).values():
        video_name = Path(str(item.get('path', ''))).name
        project = item.get('jianying_project')
        slot = str(project.get('slot', '')).strip().upper() if isinstance(project, dict) else ''
        expected_files.append((f'{expected_source}REDACTED_10757{video_name}', f'{expected_destination}REDACTED_10757{video_name}', int(item.get('bytes', -1))))
        cover = item.get('cover')
        cover_name = Path(str(cover.get('path', ''))).name if isinstance(cover, dict) else ''
        if cover_name:
            expected_files.append((f'{expected_source}REDACTED_10758{cover_name}', f'{expected_destination}REDACTED_10758{cover_name}', int(cover.get('bytes', -1))))
        elif not slot or not _cover_omission_authorized(record, slot):
            raise RuntimeError(f'REDACTED_10739{slot or video_name}')
    expected_files = list(dict.fromkeys(expected_files))
    if not expected_files or any((size <= 0 for _old, _new, size in expected_files)):
        raise RuntimeError('REDACTED_10759')
    old_meta = [_remote_file_metadata(old, timeout) for old, _new, _size in expected_files]
    new_meta = [_remote_file_metadata(new, timeout) for _old, new, _size in expected_files]
    source_complete = all((meta is not None and int(meta['bytes']) == size for meta, (_old, _new, size) in zip(old_meta, expected_files)))
    destination_complete = all((meta is not None and int(meta['bytes']) == size for meta, (_old, _new, size) in zip(new_meta, expected_files)))
    destination_exists = _remote_path_exists(expected_destination, timeout)
    conflict_backup: str | None = None
    if completed_conflict_backup:
        candidate = PurePosixPath('/' + str(completed_conflict_backup).strip().replace('\\', '/').strip('/'))
        completed_parent = PurePosixPath('REDACTED_10727')
        if candidate.parent != completed_parent or candidate.name == package:
            raise RuntimeError('REDACTED_10760')
        conflict_backup = str(candidate)
    nested_expected_files = [(f'{expected_destination}/{package}REDACTED_10757{Path(new).name}' if 'REDACTED_10757' in new else f'{expected_destination}/{package}REDACTED_10758{Path(new).name}', size) for _old, new, size in expected_files]
    nested_meta = [_remote_file_metadata(path, timeout) for path, _size in nested_expected_files]
    nested_complete = all((meta is not None and int(meta['bytes']) == size for meta, (_path, size) in zip(nested_meta, nested_expected_files)))
    if destination_complete and (not any((meta is not None for meta in old_meta))):
        pass
    elif source_complete and (not destination_exists):
        run_command(['mv', expected_source, expected_destination], timeout)
    elif source_complete and destination_exists:
        if conflict_backup is None:
            raise RuntimeError('REDACTED_10761')
        if _remote_path_exists(conflict_backup, timeout):
            raise RuntimeError(f'REDACTED_10762{conflict_backup}')
        run_command(['mv', expected_destination, conflict_backup], timeout)
        run_command(['mv', expected_source, expected_destination], timeout)
    elif nested_complete and destination_exists:
        if conflict_backup is None:
            raise RuntimeError('REDACTED_10763')
        if _remote_path_exists(conflict_backup, timeout):
            raise RuntimeError(f'REDACTED_10762{conflict_backup}')
        run_command(['mv', expected_destination, conflict_backup], timeout)
        run_command(['mv', f'{conflict_backup}/{package}', expected_destination], timeout)
    elif conflict_backup and _remote_path_exists(conflict_backup, timeout) and (not destination_exists):
        backup_nested = f'{conflict_backup}/{package}'
        backup_nested_meta = [_remote_file_metadata(f'{backup_nested}REDACTED_10757{Path(new).name}' if 'REDACTED_10757' in new else f'{backup_nested}REDACTED_10758{Path(new).name}', timeout) for _old, new, _size in expected_files]
        backup_nested_complete = all((meta is not None and int(meta['bytes']) == size for meta, (_old, _new, size) in zip(backup_nested_meta, expected_files)))
        if source_complete:
            run_command(['mv', expected_source, expected_destination], timeout)
        elif backup_nested_complete:
            run_command(['mv', backup_nested, expected_destination], timeout)
        else:
            raise RuntimeError('REDACTED_10764')
    else:
        raise RuntimeError('REDACTED_10765')
    verified: list[dict[str, object]] = []
    for old, new, size in expected_files:
        if _remote_file_metadata(old, timeout) is not None:
            raise RuntimeError(f'REDACTED_10766{old}')
        metadata = _remote_file_metadata(new, timeout)
        if metadata is None or int(metadata['bytes']) != size:
            raise RuntimeError(f'REDACTED_10767{new}')
        verified.append(metadata)
    record_cloud_archive_verification(package, expected_source, expected_destination, verified, user_quote, authorization_source)
    return {'source': expected_source, 'destination': expected_destination, 'conflict_backup': conflict_backup, 'verified_files': verified}

def archive_package_cloud_and_local(package: str, source_remote: str, destination_remote: str, timeout: int, user_quote: str, authorization_source: str) -> dict:
    record = _registered_package_snapshot(package)
    if record.get('stage') != 'cloud_verified':
        raise RuntimeError('REDACTED_10768')
    expected_source = f'REDACTED_8792{package}'
    expected_destination = f'REDACTED_8800{package}'
    normalized_source = '/' + str(PurePosixPath(source_remote.strip().replace('\\', '/').strip('/')))
    normalized_destination = '/' + str(PurePosixPath(destination_remote.strip().replace('\\', '/').strip('/')))
    if normalized_source != expected_source or normalized_destination != expected_destination:
        raise RuntimeError(f'REDACTED_10769{expected_source} => {expected_destination}')
    authorization = record.get('evidence', {}).get('delivery_upload_authorization', {})
    if not user_quote.strip() or not authorization_source.strip():
        if 'archive' not in set(authorization.get('scopes', [])):
            raise RuntimeError('REDACTED_10770')
        user_quote = str(authorization.get('user_quote', ''))
        authorization_source = str(authorization.get('source', ''))
    if len(user_quote.strip()) < 2 or not authorization_source.strip():
        raise RuntimeError('REDACTED_10771')
    expected_files: list[tuple[str, str, int]] = []
    for item in record.get('evidence', {}).get('exports', {}).values():
        video_name = Path(str(item.get('path', ''))).name
        project = item.get('jianying_project')
        slot = str(project.get('slot', '')).strip().upper() if isinstance(project, dict) else ''
        expected_files.append((f'{expected_source}REDACTED_10757{video_name}', f'{expected_destination}REDACTED_10757{video_name}', int(item.get('bytes', -1))))
        cover = item.get('cover')
        cover_name = Path(str(cover.get('path', ''))).name if isinstance(cover, dict) else ''
        if cover_name:
            expected_files.append((f'{expected_source}REDACTED_10758{cover_name}', f'{expected_destination}REDACTED_10758{cover_name}', int(cover.get('bytes', -1))))
        elif not slot or not _cover_omission_authorized(record, slot):
            raise RuntimeError(f'REDACTED_10739{slot or video_name}')
    expected_files = list(dict.fromkeys(expected_files))
    if not expected_files or any((size <= 0 for _old, _new, size in expected_files)):
        raise RuntimeError('REDACTED_10759')
    old_meta = [_remote_file_metadata(old, timeout) for old, _new, _size in expected_files]
    new_meta = [_remote_file_metadata(new, timeout) for _old, new, _size in expected_files]
    source_complete = all((meta is not None and int(meta['bytes']) == size for meta, (_old, _new, size) in zip(old_meta, expected_files)))
    destination_complete = all((meta is not None and int(meta['bytes']) == size for meta, (_old, _new, size) in zip(new_meta, expected_files)))
    if source_complete and (not any((meta is not None for meta in new_meta))):
        if _remote_path_exists(expected_destination, timeout):
            raise RuntimeError('REDACTED_10772')
        run_command(['mv', expected_source, expected_destination], timeout)
    elif destination_complete and (not any((meta is not None for meta in old_meta))):
        pass
    else:
        raise RuntimeError('REDACTED_10773')
    verified: list[dict[str, object]] = []
    for old, new, size in expected_files:
        if _remote_file_metadata(old, timeout) is not None:
            raise RuntimeError(f'REDACTED_10774{old}')
        metadata = _remote_file_metadata(new, timeout)
        if metadata is None or int(metadata['bytes']) != size:
            raise RuntimeError(f'REDACTED_10775{new}')
        verified.append(metadata)
    record_cloud_archive_verification(package, expected_source, expected_destination, verified, user_quote, authorization_source)
    package_root = Path(str(record['root'])).resolve()
    archive_root = package_root.parent / 'REDACTED_7963'
    archive_package(package, archive_root, user_quote, authorization_source, execute=True)
    return {'package': package, 'cloud_source': expected_source, 'cloud_destination': expected_destination, 'verified_files': verified, 'local_destination': str(archive_root / package_root.name)}

def main() -> None:
    parser = argparse.ArgumentParser(description='REDACTED_10776')
    parser.add_argument('REDACTED_4620', help='REDACTED_10777')
    parser.add_argument('REDACTED_4621', choices=('upload', 'cloud_verify', 'archive'), help='REDACTED_10778')
    parser.add_argument('REDACTED_9901', type=int, default=120)
    parser.add_argument('REDACTED_8882', help='REDACTED_10779')
    parser.add_argument('REDACTED_1901', help='REDACTED_10780')
    parser.add_argument('REDACTED_1181', help='REDACTED_10781')
    parser.add_argument('REDACTED_10782', help='REDACTED_10783')
    parser.add_argument('REDACTED_10784', action='append', choices=('upload', 'cloud_verify', 'archive'), default=[])
    subparsers = parser.add_subparsers(dest='command', required=True)
    list_parser = subparsers.add_parser('list')
    list_parser.add_argument('remote_path')
    meta_parser = subparsers.add_parser('meta')
    meta_parser.add_argument('remote_path')
    download_parser = subparsers.add_parser('download')
    download_parser.add_argument('remote_path')
    download_parser.add_argument('local_directory')
    download_parser.add_argument('REDACTED_826', action='store_true')
    batch_download_parser = subparsers.add_parser('REDACTED_10785')
    batch_download_parser.add_argument('REDACTED_10786', required=True)
    batch_download_parser.add_argument('REDACTED_8873', action='append', required=True)
    batch_download_parser.add_argument('REDACTED_826', action='store_true')
    mkdir_parser = subparsers.add_parser('mkdir')
    mkdir_parser.add_argument('remote_path')
    move_parser = subparsers.add_parser('move')
    move_parser.add_argument('remote_source')
    move_parser.add_argument('remote_destination')
    upload_parser = subparsers.add_parser('upload')
    upload_parser.add_argument('local_path')
    upload_parser.add_argument('remote_directory')
    subparsers.add_parser('REDACTED_10787')
    args = parser.parse_args()
    mutating = args.command in {'mkdir', 'move', 'upload', 'REDACTED_10787', 'delete'}
    if mutating:
        if not args.package or not args.operation:
            parser.error('REDACTED_10788')
        if args.command == 'REDACTED_10787':
            if args.operation != 'upload':
                parser.error('REDACTED_10789')
            if not args.user_quote or not args.source:
                parser.error('REDACTED_10790')
            with package_operation_lease(args.package, 'REDACTED_10791'):
                result = upload_package(args.package, args.timeout, args.user_quote, args.source, args.authorization_scope or ['upload', 'cloud_verify'], args.completed_conflict_backup)
            print(json.dumps(result, ensure_ascii=False))
            return
        if args.command == 'upload':
            if not args.claim_id:
                parser.error('REDACTED_10792')
            guard_delivery_upload_execution(args.package, args.claim_id, args.local_path, args.remote_directory)
        else:
            guard_package(args.package, args.operation)
    if args.command == 'list':
        command = ['ls', args.remote_path]
    elif args.command == 'meta':
        command = ['meta', args.remote_path]
    elif args.command == 'download':
        command = ['download', args.remote_path, 'REDACTED_10793', args.local_directory, 'REDACTED_10794']
        if args.overwrite:
            command.append('REDACTED_10795')
    elif args.command == 'REDACTED_10785':
        command = ['download', *args.remote_path, 'REDACTED_10793', args.local_directory, 'REDACTED_10794']
        if args.overwrite:
            command.append('REDACTED_10795')
    elif args.command == 'mkdir':
        command = ['mkdir', args.remote_path]
    elif args.command == 'move':
        if args.operation != 'archive':
            parser.error('REDACTED_10796')
        result = archive_package_cloud_and_local(args.package, args.remote_source, args.remote_destination, args.timeout, args.user_quote or '', args.source or '')
        print(json.dumps(result, ensure_ascii=False))
        return
    else:
        command = ['upload', args.local_path, args.remote_directory, 'REDACTED_10751', 'skip']
    output = run_command(command, args.timeout)
    if output:
        print(output)
if __name__ == '__main__':
    main()
