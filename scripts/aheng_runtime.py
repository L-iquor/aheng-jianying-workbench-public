from __future__ import annotations
from contextlib import contextmanager
import ctypes
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
import errno
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections.abc import Iterator
try:
    from scripts.aheng_code_identity import production_code_scope, assert_bound_code_identity
except ImportError:
    from aheng_code_identity import production_code_scope, assert_bound_code_identity
GIB = 1024 ** 3

def process_failure_detail(stdout: str, stderr: str, limit: int=3000) -> str:

    def without_heartbeats(value: str) -> str:
        return '\n'.join((line.split('REDACTED_4639', 1)[0].rstrip() for line in (value or '').splitlines() if line.split('REDACTED_4639', 1)[0].strip())).strip()
    error = without_heartbeats(stderr)
    output = without_heartbeats(stdout)
    structured = structured_process_error(output) or structured_process_error(error)
    if structured:
        return json.dumps({'error': structured}, ensure_ascii=False)
    detail = '\n'.join((value for value in (output, error) if value))
    if output and error and (len(detail) > limit) and (limit > 1):
        available = limit - 1
        output_budget = min(len(output), max((available + 1) // 2, available - len(error)))
        error_budget = available - output_budget
        return output[-output_budget:] + ('\n' + error[-error_budget:] if error_budget else '')
    return (detail or 'REDACTED_4640')[-limit:]

def structured_process_error(value: str) -> dict | None:
    decoder = json.JSONDecoder()
    found = None
    for match in re.finditer('REDACTED_4641', value or ''):
        try:
            payload, _ = decoder.raw_decode(value, match.start())
        except ValueError:
            continue
        if isinstance(payload, dict) and isinstance(payload.get('error'), dict):
            found = payload['error']
    return found

def process_failure_kind(value: str) -> tuple[str, str]:
    structured = structured_process_error(value)
    if structured and structured.get('code') == 'production_code_changed':
        return ('production_code_changed', 'restart_same_operation_with_current_code')
    if 'REDACTED_4642' in value or 'REDACTED_4643' in value or 'REDACTED_4644' in value:
        return ('runtime_dependency_unavailable', 'resume_when_runtime_dependency_available')
    if re.search('REDACTED_4645', value, re.I):
        return ('model_rate_limited', 'wait_for_model_retry_window')
    if re.search('REDACTED_4646', value, re.I):
        return ('external_service_unavailable', 'resume_when_external_service_available')
    if 'max_output_tokens' in value or 'incomplete_output' in value:
        return ('model_output_incomplete', 'inspect_saved_model_request')
    if re.search('REDACTED_4647', value) or re.search('REDACTED_4648', value):
        return ('runtime_dependency_unavailable', 'resume_when_runtime_dependency_available')
    if 'REDACTED_1677' in value or 'REDACTED_1679' in value:
        return ('runtime_dependency_unavailable', 'resume_when_runtime_dependency_available')
    if re.search('REDACTED_4649', value):
        return ('producer_interface_error', 'repair_producer_then_resume_same_operation')
    if re.search('REDACTED_4650', value, re.I):
        return ('machine_resource_unavailable', 'resume_when_machine_resources_available')
    if 'REDACTED_4651' in value or 'REDACTED_4652' in value:
        return ('native_process_access_violation', 'inspect_saved_native_process_logs')
    return ('unclassified_stage_failure', '')

def run_bounded_machine(command: list[str], *, timeout: float | None, cwd=None, env=None, input: str | None=None, stdout=subprocess.PIPE, stderr=subprocess.PIPE) -> subprocess.CompletedProcess:
    assert_bound_code_identity()
    process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE if input is not None else None, stdout=stdout, stderr=stderr, text=True, encoding='utf-8', errors='replace', start_new_session=sys.platform != 'win32')
    try:
        output, error = process.communicate(input, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        if process.poll() is None:
            if sys.platform == 'win32':
                stopped = subprocess.run(['taskkill', 'REDACTED_1700', str(process.pid), 'REDACTED_1701', 'REDACTED_1702'], capture_output=True, timeout=30, check=False)
                if stopped.returncode and process.poll() is None:
                    raise RuntimeError(f'REDACTED_4653{process.pid}REDACTED_4654') from exc
            else:
                import signal
                os.killpg(process.pid, signal.SIGKILL)
        output, error = process.communicate(timeout=30)
        raise subprocess.TimeoutExpired(command, timeout, output=output, stderr=error) from exc
    return subprocess.CompletedProcess(command, process.returncode, output, error)
HEAVY_ASR_THREADS = max(1, min(6, (os.cpu_count() or 8) - 2))
HEAVY_ASR_MEMORY_PER_WORKER = 5 * GIB
_HEAVY_ASR_TOKEN_ENV = 'AHENG_HEAVY_ASR_LEASE_TOKEN'
_HEAVY_ASR_LIMIT_ENV = 'AHENG_HEAVY_ASR_PARALLEL_LIMIT'
_PACKAGE_LEASE_TOKEN_ENV = 'AHENG_PACKAGE_OPERATION_LEASE_TOKEN'
_PACKAGE_LEASE_NAME_ENV = 'AHENG_PACKAGE_OPERATION_LEASE_NAME'
JIANYING_EXPORT_SECONDS = 1800.0
JIANYING_FINISH_SECONDS = 900.0
JIANYING_EXIT_SECONDS = 120.0
JIANYING_SLOT_SECONDS = JIANYING_EXPORT_SECONDS + JIANYING_FINISH_SECONDS + JIANYING_EXIT_SECONDS
_JIANYING_DEADLINE_ENV = 'AHENG_JIANYING_PRODUCER_DEADLINE'
_jianying_exit_depth = 0

def check_jianying_producer_deadline() -> None:
    if _jianying_exit_depth:
        return
    value = os.environ.get(_JIANYING_DEADLINE_ENV)
    if value and time.time() >= float(value):
        raise TimeoutError('REDACTED_4655')

@contextmanager
def jianying_producer_budget(seconds: float) -> Iterator[None]:
    previous = os.environ.get(_JIANYING_DEADLINE_ENV)
    deadline = time.time() + seconds
    if previous:
        deadline = min(deadline, float(previous))
    os.environ[_JIANYING_DEADLINE_ENV] = str(deadline)
    try:
        check_jianying_producer_deadline()
        yield
    finally:
        if previous is None:
            os.environ.pop(_JIANYING_DEADLINE_ENV, None)
        else:
            os.environ[_JIANYING_DEADLINE_ENV] = previous

@contextmanager
def jianying_owner_exit() -> Iterator[None]:
    global _jianying_exit_depth
    _jianying_exit_depth += 1
    try:
        yield
    finally:
        _jianying_exit_depth -= 1

def run_jianying_producer(command: list[str], *, timeout: float, input: str | None=None, cwd: str | Path | None=None) -> subprocess.CompletedProcess[str]:
    assert_bound_code_identity()
    if timeout <= JIANYING_EXIT_SECONDS:
        raise ValueError('REDACTED_4656')
    environment = os.environ.copy()
    deadline = time.time() + timeout - JIANYING_EXIT_SECONDS
    inherited = environment.get(_JIANYING_DEADLINE_ENV)
    if inherited:
        deadline = min(deadline, float(inherited))
    environment[_JIANYING_DEADLINE_ENV] = str(deadline)
    check_jianying_producer_deadline()
    process = subprocess.Popen(command, cwd=cwd, env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace')
    exit_deadline = deadline + JIANYING_EXIT_SECONDS
    try:
        stdout, stderr = process.communicate(input=input, timeout=max(0.01, exit_deadline - time.time()))
        return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
    except subprocess.TimeoutExpired as exc:
        error = subprocess.TimeoutExpired(command, timeout, exc.output, exc.stderr)
        error.producer_pid = process.pid
        error.owner_exit_unconfirmed = True
        raise error from exc

@dataclass(frozen=True)
class HeavyAsrLease:
    token: str
    inherited: bool
    queue_seconds: float
    acquired_at: float
    parallel_limit: int = 1

    def child_environment(self, base: dict[str, str] | None=None) -> dict[str, str]:
        environment = dict(os.environ if base is None else base)
        environment[_HEAVY_ASR_TOKEN_ENV] = self.token
        environment[_HEAVY_ASR_LIMIT_ENV] = str(self.parallel_limit)
        environment['OMP_NUM_THREADS'] = str(HEAVY_ASR_THREADS)
        environment['MKL_NUM_THREADS'] = str(HEAVY_ASR_THREADS)
        environment['OPENBLAS_NUM_THREADS'] = str(HEAVY_ASR_THREADS)
        return environment

@dataclass(frozen=True)
class PackageOperationLease:
    package: str
    label: str
    token: str
    inherited: bool
    acquired_at: float

def active_jianying_producers(package_name: str, *, exclude_pid: int | None=None) -> dict[str, Any] | None:
    import psutil
    scripts_root = Path(__file__).resolve().parent
    phases = {'jianying_native_finish.py': 'native_finish', 'aheng_render_batch.py': 'render', 'jianying_ui_operator.py': 'render'}
    found = []
    for process in psutil.process_iter(['name', 'cmdline']):
        if process.pid == exclude_pid:
            continue
        info = process.info
        if 'python' not in str(info.get('name', '')).casefold():
            continue
        argv = info.get('cmdline') or []
        script_arg = next((arg for arg in argv[1:] if str(arg).casefold().endswith('REDACTED_31')), '')
        script = Path(script_arg)
        script_name = script.name.casefold()
        phase = phases.get(script_name)
        if phase is None or 'REDACTED_4620' not in argv:
            continue
        package_index = argv.index('REDACTED_4620') + 1
        if package_index >= len(argv) or argv[package_index] != package_name:
            continue
        if script_name == 'jianying_ui_operator.py' and 'REDACTED_4622' not in argv or (script_name == 'aheng_render_batch.py' and 'run' not in argv):
            continue
        try:
            path = script if script.is_absolute() else Path(process.cwd()) / script
            if path.resolve() != scripts_root / script.name:
                continue
            created = process.create_time()
            if process.cmdline() != argv or not process.is_running():
                continue
            found.append({'pid': process.pid, 'created_unix': created, 'phase': phase, 'script': str(path.resolve()), 'elapsed_seconds': round(max(0.0, time.time() - created), 3)})
        except (psutil.NoSuchProcess, psutil.ZombieProcess):
            continue
        except psutil.AccessDenied as exc:
            return {'state': 'unknown', 'reason': str(exc), 'pid': process.pid}
    if not found:
        return None
    current_phases = {row['phase'] for row in found}
    return {'state': 'running', 'package': package_name, 'phase': next(iter(current_phases)) if len(current_phases) == 1 else 'delivery', 'observed_at': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'processes': sorted(found, key=lambda row: row['pid'])}

def inherited_package_operation(package: str) -> bool:
    return bool(os.environ.get(_PACKAGE_LEASE_TOKEN_ENV, '').strip()) and os.environ.get(_PACKAGE_LEASE_NAME_ENV, '').strip() == package.strip()

def _try_lock_file(handle) -> bool:
    if sys.platform == 'win32':
        import msvcrt
        try:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError as exc:
            if exc.errno in {errno.EACCES, errno.EAGAIN}:
                return False
            raise
    import fcntl
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except BlockingIOError:
        return False

def _package_lock_filename(package: str) -> str:
    normalized = re.sub('REDACTED_4657', '-', package.strip())
    normalized = normalized.strip(' .-')[:80]
    if not normalized:
        raise ValueError('REDACTED_4658')
    return f'REDACTED_4659{normalized}REDACTED_1246'

@contextmanager
def package_operation_lease(package: str, label: str) -> Iterator[PackageOperationLease]:
    try:
        from scripts.aheng_user_evidence import user_instruction_scope
    except ImportError:
        from aheng_user_evidence import user_instruction_scope
    with production_code_scope(), user_instruction_scope():
        with _package_operation_lease(package, label) as lease:
            yield lease

@contextmanager
def _package_operation_lease(package: str, label: str) -> Iterator[PackageOperationLease]:
    package = package.strip()
    label = label.strip() or 'REDACTED_4660'
    inherited_token = os.environ.get(_PACKAGE_LEASE_TOKEN_ENV, '').strip()
    if inherited_package_operation(package):
        yield PackageOperationLease(package=package, label=label, token=inherited_token, inherited=True, acquired_at=time.monotonic())
        return
    lock_root = Path(tempfile.gettempdir()) / 'REDACTED_4661'
    lock_root.mkdir(parents=True, exist_ok=True)
    lock_path = lock_root / _package_lock_filename(package)
    holder_path = lock_path.with_suffix('.holder.json')
    with lock_path.open('REDACTED_1247') as handle:
        if not _try_lock_file(handle):
            try:
                holder = holder_path.read_text(encoding='utf-8').strip()
            except OSError:
                holder = ''
            details = f'REDACTED_4662{holder}' if holder else ''
            raise RuntimeError(f'REDACTED_4663{package}REDACTED_4664{details}')
        survivor = active_jianying_producers(package, exclude_pid=os.getpid())
        if survivor is not None:
            _unlock_file(handle)
            raise RuntimeError('REDACTED_4665' + json.dumps(survivor, ensure_ascii=False))
        token = f'{os.getpid()}-{uuid.uuid4().hex}'
        lease = PackageOperationLease(package=package, label=label, token=token, inherited=False, acquired_at=time.monotonic())
        previous_token = os.environ.get(_PACKAGE_LEASE_TOKEN_ENV)
        previous_package = os.environ.get(_PACKAGE_LEASE_NAME_ENV)
        try:
            holder_path.write_text(json.dumps({'pid': os.getpid(), 'package': package, 'label': label, 'token': token, 'started_unix': time.time()}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
            os.environ[_PACKAGE_LEASE_TOKEN_ENV] = token
            os.environ[_PACKAGE_LEASE_NAME_ENV] = package
            yield lease
        finally:
            if previous_token is None:
                os.environ.pop(_PACKAGE_LEASE_TOKEN_ENV, None)
            else:
                os.environ[_PACKAGE_LEASE_TOKEN_ENV] = previous_token
            if previous_package is None:
                os.environ.pop(_PACKAGE_LEASE_NAME_ENV, None)
            else:
                os.environ[_PACKAGE_LEASE_NAME_ENV] = previous_package
            holder_path.unlink(missing_ok=True)
            _unlock_file(handle)

def _unlock_file(handle) -> None:
    if sys.platform == 'win32':
        import msvcrt
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

def _asr_owner_memory(pid: int, created: float | None=None) -> tuple[float, tuple[int, int]] | None:
    if sys.platform == 'win32':
        kernel = ctypes.windll.kernel32
        open_process = kernel.OpenProcess
        open_process.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        open_process.restype = ctypes.c_void_p
        close_handle = kernel.CloseHandle
        close_handle.argtypes = [ctypes.c_void_p]
        close_handle.restype = ctypes.c_int
        get_times = kernel.GetProcessTimes
        get_times.argtypes = [ctypes.c_void_p, *[ctypes.c_void_p] * 4]
        get_times.restype = ctypes.c_int
        handle = open_process(1040, False, pid)
        if not handle:
            return None
        try:
            times = [ctypes.c_ulonglong() for _ in range(4)]
            if not get_times(handle, *(ctypes.byref(value) for value in times)):
                return None
            started = times[0].value / 10000000
            if created is not None and started != created:
                return None
            memory = _windows_process_memory(handle)
            return (started, memory) if memory is not None else None
        finally:
            close_handle(handle)
    import psutil
    try:
        process = psutil.Process(pid)
        started = process.create_time()
        if created is not None and started != created:
            return None
        memory = process.memory_info()
        return (started, (int(memory.rss), int(getattr(memory, 'private', memory.rss))))
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        return None

def _pending_asr_memory(holders: list[dict]) -> int:
    groups: dict[tuple[int, float], list[dict]] = {}
    unknown = 0
    for holder in holders:
        if not holder or 'process_started' not in holder:
            unknown += HEAVY_ASR_MEMORY_PER_WORKER
        else:
            groups.setdefault((holder['pid'], holder['process_started']), []).append(holder)
    pending = [unknown, unknown]
    for (pid, created), rows in groups.items():
        current = _asr_owner_memory(pid, created)
        for axis in range(2):
            growth = 0
            if current is not None:
                baseline = min((row['memory_at_admission'][axis] for row in rows))
                retained = max((row['retained_memory'][axis] for row in rows))
                growth = max(0, current[1][axis] - baseline + retained)
            pending[axis] += max(0, len(rows) * HEAVY_ASR_MEMORY_PER_WORKER - growth)
    return max(pending)

def _try_asr_admission(lock_root: Path, label: str, retained_memory: tuple[int, int]):
    cpu_limit = max(1, (os.cpu_count() or 1) // HEAVY_ASR_THREADS)
    free = []
    selected = None
    memory = None
    holders = []
    with (lock_root / 'admission.lock').open('REDACTED_1247') as guard:
        guard_deadline = time.monotonic() + 1.0
        while not _try_lock_file(guard):
            if time.monotonic() >= guard_deadline:
                return (None, cpu_limit, memory, holders)
            time.sleep(0.01)
        try:
            for slot in range(cpu_limit):
                path = lock_root / f'REDACTED_4666{slot}REDACTED_1246'
                handle = path.open('REDACTED_1247')
                holder_path = path.with_suffix('.holder.json')
                if _try_lock_file(handle):
                    free.append((slot, handle, holder_path))
                else:
                    handle.close()
                    try:
                        holders.append(json.loads(holder_path.read_text(encoding='utf-8')))
                    except (OSError, ValueError):
                        holders.append({})
            memory = available_memory_bytes(retained_memory=retained_memory)
            pending = _pending_asr_memory(holders)
            if free and (memory is not None and memory - pending >= HEAVY_ASR_MEMORY_PER_WORKER):
                owner = _asr_owner_memory(os.getpid())
                if owner is not None:
                    slot, handle, holder_path = free[0]
                    holder_path.write_text(json.dumps({'pid': os.getpid(), 'process_started': owner[0], 'label': label, 'started_unix': time.time(), 'memory_at_admission': owner[1], 'retained_memory': [min(max(0, retained_memory[i]), owner[1][i], HEAVY_ASR_MEMORY_PER_WORKER) for i in range(2)]}, ensure_ascii=False), encoding='utf-8')
                    selected = free[0]
            return (selected, cpu_limit, memory, holders)
        finally:
            for item in free:
                if item is not selected:
                    _unlock_file(item[1])
                    item[1].close()
            _unlock_file(guard)

@contextmanager
def heavy_asr_lease(label: str='REDACTED_4667', *, timeout_seconds: float=1200.0, retained_memory: tuple[int, int]=(0, 0), wait_for_resource: bool=True, inherit_permit: bool=True) -> Iterator[HeavyAsrLease]:
    if timeout_seconds <= 0:
        raise ValueError('REDACTED_4668')
    inherited_token = os.environ.get(_HEAVY_ASR_TOKEN_ENV, '').strip()
    if inherited_token and inherit_permit:
        yield HeavyAsrLease(inherited_token, True, 0.0, time.monotonic(), max(1, int(os.environ.get(_HEAVY_ASR_LIMIT_ENV, '1'))))
        return
    started = time.monotonic()
    lock_root = Path(tempfile.gettempdir()) / 'REDACTED_4669'
    lock_root.mkdir(parents=True, exist_ok=True)
    while True:
        admitted, parallel_limit, memory, holders = _try_asr_admission(lock_root, label, retained_memory)
        if admitted is not None:
            slot, handle, holder_path = admitted
            with handle:
                acquired = time.monotonic()
                lease = HeavyAsrLease(token=f'{os.getpid()}-{uuid.uuid4().hex}', inherited=False, queue_seconds=acquired - started, acquired_at=acquired, parallel_limit=parallel_limit)
                try:
                    print(f'REDACTED_3417{label}REDACTED_4670{slot + 1}/{parallel_limit}REDACTED_4671{lease.queue_seconds:.3f}REDACTED_4672{HEAVY_ASR_THREADS}', flush=True)
                    yield lease
                finally:
                    _unlock_file(handle)
                return
        now = time.monotonic()
        if not wait_for_resource:
            memory_note = f'REDACTED_4673{memory / GIB:.2f}GiB' if memory is not None else 'REDACTED_4674'
            raise RuntimeError(f"{label}REDACTED_4675{parallel_limit}REDACTED_1689{memory_note}REDACTED_4676{[(h.get('pid'), h.get('label')) for h in holders]}")
        if now - started >= timeout_seconds:
            raise RuntimeError(f"{label}REDACTED_4677{timeout_seconds:g}REDACTED_4678{[(h.get('pid'), h.get('label')) for h in holders]}")
        time.sleep(min(0.2, max(0.0, timeout_seconds - (now - started))))

def process_memory_bytes() -> tuple[int, int] | None:
    if sys.platform != 'win32':
        return None
    current_process = ctypes.windll.kernel32.GetCurrentProcess
    current_process.argtypes = []
    current_process.restype = ctypes.c_void_p
    return _windows_process_memory(current_process())

def _windows_process_memory(handle) -> tuple[int, int] | None:

    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [('cb', ctypes.c_ulong), ('page_fault_count', ctypes.c_ulong), ('peak_working_set', ctypes.c_size_t), ('working_set', ctypes.c_size_t), ('quota_peak_paged', ctypes.c_size_t), ('quota_paged', ctypes.c_size_t), ('quota_peak_nonpaged', ctypes.c_size_t), ('quota_nonpaged', ctypes.c_size_t), ('pagefile_usage', ctypes.c_size_t), ('peak_pagefile_usage', ctypes.c_size_t), ('private_usage', ctypes.c_size_t)]
    counters = ProcessMemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    memory_info = ctypes.windll.psapi.GetProcessMemoryInfo
    memory_info.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    memory_info.restype = ctypes.c_int
    if not memory_info(handle, ctypes.byref(counters), counters.cb):
        return None
    return (int(counters.working_set), int(counters.private_usage))

def available_memory_bytes(*, retained_memory: tuple[int, int]=(0, 0)) -> int | None:
    if sys.platform == 'win32':

        class MemoryStatus(ctypes.Structure):
            _fields_ = [('length', ctypes.c_ulong), ('memory_load', ctypes.c_ulong), ('total_phys', ctypes.c_ulonglong), ('avail_phys', ctypes.c_ulonglong), ('total_page_file', ctypes.c_ulonglong), ('avail_page_file', ctypes.c_ulonglong), ('total_virtual', ctypes.c_ulonglong), ('avail_virtual', ctypes.c_ulonglong), ('avail_extended_virtual', ctypes.c_ulonglong)]
        status = MemoryStatus()
        status.length = ctypes.sizeof(MemoryStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            current = process_memory_bytes() if any(retained_memory) else None
            credit = tuple((min(max(0, int(retained_memory[index])), current[index], HEAVY_ASR_MEMORY_PER_WORKER) if current is not None else 0 for index in range(2)))
            return min(int(status.avail_phys) + credit[0], int(status.avail_page_file) + credit[1])
        return None
    try:
        page_size = int(os.sysconf('SC_PAGE_SIZE'))
        available_pages = int(os.sysconf('SC_AVPHYS_PAGES'))
    except (AttributeError, OSError, ValueError):
        return None
    return page_size * available_pages
PROJECT_BUILD_MEDIA_THREADS = 2
PROJECT_BUILD_MEMORY_PER_WORKER = 6 * GIB

def adaptive_worker_count(job_kind: str, item_count: int, requested: int=0, *, cpu_count: int | None=None, available_bytes: int | None=None) -> int:
    if item_count <= 0:
        return 0
    profiles = {'semantic_asr': {'cpu_per_worker': HEAVY_ASR_THREADS, 'memory_per_worker': HEAVY_ASR_MEMORY_PER_WORKER, 'cap': None}, 'project_build': {'cpu_per_worker': PROJECT_BUILD_MEDIA_THREADS, 'memory_per_worker': PROJECT_BUILD_MEMORY_PER_WORKER, 'cap': 8}, 'frame_decode': {'cpu_per_worker': 2, 'memory_per_worker': 2 * GIB, 'cap': 4}}
    if job_kind not in profiles:
        raise ValueError(f'REDACTED_4679{job_kind}')
    profile = profiles[job_kind]
    logical_cpus = max(1, int(cpu_count or os.cpu_count() or 1))
    memory = available_memory_bytes() if available_bytes is None else available_bytes
    by_cpu = max(1, logical_cpus // int(profile['cpu_per_worker']))
    by_memory = max(1, int(memory) // int(profile['memory_per_worker'])) if memory is not None else int(profile['cap'] or 1)
    automatic = min(item_count, by_cpu, by_memory, int(profile['cap'] or item_count))
    if requested < 0:
        raise ValueError('REDACTED_4680')
    return min(automatic, requested) if requested else automatic

@contextmanager
def native_machine_step(label: str, timeout_seconds: float):
    stopped = threading.Event()
    guard = threading.Lock()
    last_progress = time.monotonic()

    def progress() -> None:
        nonlocal last_progress
        with guard:
            last_progress = time.monotonic()

    def watch() -> None:
        while not stopped.wait(1.0):
            with guard:
                if stopped.is_set():
                    return
                stalled_seconds = time.monotonic() - last_progress
                if stalled_seconds < timeout_seconds:
                    continue
                print(json.dumps({'stage': 'materials', 'step': label, 'error': 'machine_progress_timeout', 'no_progress_seconds': round(stalled_seconds, 3), 'message': 'REDACTED_4681'}, ensure_ascii=False), file=sys.stderr, flush=True)
                os._exit(124)
    watcher = threading.Thread(target=watch, name='REDACTED_4682', daemon=True)
    print(f'REDACTED_4683{label}', file=sys.stderr, flush=True)
    watcher.start()
    try:
        yield progress
    finally:
        with guard:
            stopped.set()
        watcher.join(timeout=1.0)
