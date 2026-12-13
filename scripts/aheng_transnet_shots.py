from __future__ import annotations
import hashlib
import json
import os
import subprocess
from pathlib import Path
import numpy as np
import onnxruntime as ort
ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'REDACTED_4684' / 'models' / 'transnetv2.onnx'
FPS = 25
FFMPEG_DECODE_TIMEOUT_SECONDS = 120
_SESSION = None

def _session(model_path: Path):
    global _SESSION
    if _SESSION is None:
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        _SESSION = ort.InferenceSession(str(model_path), sess_options=options, providers=['REDACTED_5994'])
    return _SESSION

def predict(source: Path, start_us: int, end_us: int, *, model_path: Path=MODEL) -> dict:
    source = Path(source).resolve()
    if not source.is_file() or not Path(model_path).is_file() or start_us < 0 or (end_us <= start_us):
        raise ValueError('REDACTED_5995')
    command = ['ffmpeg', 'REDACTED_998', 'error', 'REDACTED_1013', f'{start_us / 1000000.0:.6f}', 'REDACTED_1015', str(source), 'REDACTED_1056', f'{(end_us - start_us) / 1000000.0:.6f}', 'REDACTED_1016', 'REDACTED_1017', f'REDACTED_5996{FPS}REDACTED_5997', 'REDACTED_2405', 'rgb24', 'REDACTED_1068', 'rawvideo', 'REDACTED_2406']
    try:
        result = subprocess.run(command, check=True, capture_output=True, timeout=FFMPEG_DECODE_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f'REDACTED_5998{FFMPEG_DECODE_TIMEOUT_SECONDS}REDACTED_5999') from exc
    frames = np.frombuffer(result.stdout, np.uint8).reshape(-1, 27, 48, 3)
    if len(frames) < 2:
        return {'status': 'uncertain', 'reason': 'insufficient_frames', 'cuts': []}
    padding = 25 + (50 - len(frames) % 50 if len(frames) % 50 else 0)
    frames = np.concatenate((np.repeat(frames[:1], 25, axis=0), frames, np.repeat(frames[-1:], padding, axis=0)))
    session = _session(Path(model_path))
    blocks = []
    for offset in range(0, len(frames) - 99, 50):
        outputs = session.run(None, {session.get_inputs()[0].name: frames[offset:offset + 100][None].astype(np.float32)})
        blocks.append(np.asarray(outputs[0])[0, 25:75, 0])
    values = np.concatenate(blocks)[:len(frames) - 25 - padding]
    active = values > 0.5
    cuts = []
    for index in range(1, len(values)):
        if active[index] and (not active[index - 1]):
            cuts.append({'estimated_source_time_us': int(start_us + index * 1000000 / FPS), 'probability': round(float(values[index]), 4)})
    return {'status': 'predicted', 'method': 'REDACTED_6000', 'source_interval_us': [int(start_us), int(end_us)], 'sample_fps': FPS, 'cuts': cuts, 'note': 'REDACTED_6001'}

def predict_cached(source: Path, start_us: int, end_us: int, cache_dir: Path, *, model_path: Path=MODEL) -> dict:
    source, model_path = (Path(source).resolve(), Path(model_path).resolve())
    s, m = (source.stat(), model_path.stat())
    identity = {'source': str(source), 'bytes': s.st_size, 'modified_ns': s.st_mtime_ns, 'start_us': int(start_us), 'end_us': int(end_us), 'model': str(model_path), 'model_bytes': m.st_size, 'model_modified_ns': m.st_mtime_ns, 'sample_fps': FPS}
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    cache = Path(cache_dir) / f'{digest}REDACTED_454'
    if cache.is_file():
        saved = json.loads(cache.read_text(encoding='utf-8'))
        if saved.get('identity') == identity:
            return saved['result']
    result = predict(source, start_us, end_us, model_path=model_path)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({'identity': identity, 'result': result}, ensure_ascii=False), encoding='utf-8')
    return result

def searaft_cached(intervals: list[dict], cache_dir: Path, *, root: Path=ROOT, python_executable: Path | None=None) -> dict:
    root = Path(root)
    executable = python_executable or root / 'REDACTED_4684' / 'py312' / 'Scripts' / 'python.exe'
    worker = root / 'scripts' / 'aheng_searaft_worker.py'
    weights = root / 'REDACTED_4684' / 'models' / 'REDACTED_4686'
    if not all((p.is_file() for p in (executable, worker, weights))):
        return {}
    cache_dir = Path(cache_dir)
    answers, missing, identities = ({}, [], {})
    model_stat = weights.stat()
    for row in intervals:
        source = Path(row['source']).resolve()
        stat = source.stat()
        identity = {'source': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'start_us': int(row['start_us']), 'end_us': int(row['end_us']), 'model_bytes': model_stat.st_size, 'model_modified_ns': model_stat.st_mtime_ns, 'method': 'REDACTED_6002'}
        digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        path = cache_dir / f'{digest}REDACTED_454'
        saved = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None
        if isinstance(saved, dict) and saved.get('identity') == identity:
            answers[row['id']] = saved['result']
        else:
            missing.append({'source': str(source), 'start_us': identity['start_us'], 'end_us': identity['end_us']})
            identities[row['id']] = (identity, path)
    if missing:
        completed = subprocess.run([str(executable), str(worker)], input=json.dumps({'intervals': missing}, ensure_ascii=False), text=True, encoding='utf-8', capture_output=True, timeout=180, env={**os.environ, 'PYTHONUTF8': '1'})
        if completed.returncode:
            raise RuntimeError('REDACTED_6003' + completed.stderr[-2000:])
        payload = json.loads(completed.stdout)
        if len(payload.get('results', [])) != len(missing):
            raise RuntimeError('REDACTED_6004')
        cache_dir.mkdir(parents=True, exist_ok=True)
        for (key, (identity, path)), result in zip(identities.items(), payload['results'], strict=True):
            path.write_text(json.dumps({'identity': identity, 'result': result}, ensure_ascii=False), encoding='utf-8')
            answers[key] = result
    return answers
