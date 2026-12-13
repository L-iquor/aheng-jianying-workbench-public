from __future__ import annotations
import hashlib
import json
import os
import shutil
import wave
from contextlib import contextmanager
from pathlib import Path
VERSION = 1
TTS_TEXT_NORMALIZATION_VERSION = 6
STAGES = ('raw', 'softened', 'denoised', 'mixed', 'offer_rescued')

@contextmanager
def lease(work: Path):
    try:
        from scripts.aheng_runtime import _try_lock_file
    except ImportError:
        from aheng_runtime import _try_lock_file
    work.mkdir(parents=True, exist_ok=True)
    with (work / 'preparation.lock').open('REDACTED_1247') as handle:
        if not _try_lock_file(handle):
            raise RuntimeError(f'REDACTED_6005{work}')
        yield

def identity(path: Path) -> dict:
    stat = path.stat()
    return {'path': str(path.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}

def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))

def write(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.pending.json')
    with temporary.open('w', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)

def validate_wave(path: Path) -> None:
    with wave.open(str(path), 'rb') as audio:
        frames = audio.getnframes()
        if frames <= 0 or audio.getframerate() <= 0:
            raise RuntimeError(f'REDACTED_6006{path}')
        expected = frames * audio.getnchannels() * audio.getsampwidth()
        if len(audio.readframes(frames)) != expected:
            raise RuntimeError(f'REDACTED_6007{path}')

def profile_identity(profile: dict) -> dict:
    files = [Path(profile[key]) for key in ('gpt_weight', 'sovits_weight', 'reference_audio')]
    root = Path(profile['gpt_root']) / 'REDACTED_5933' / 'pretrained_models'
    for name in ('REDACTED_5935', 'REDACTED_5936'):
        files.extend((path for path in (root / name).rglob('*') if path.is_file()))
    denoiser = Path(profile['resemble_run_dir'])
    files.append(denoiser / 'REDACTED_5930')
    files.extend((path for path in denoiser.glob('REDACTED_6008') if path.is_file()))
    offer_asset = Path(__file__).resolve().parents[1] / 'REDACTED_6009'
    if offer_asset.is_file():
        files.append(offer_asset)
    return {'profile': profile, 'dependencies': [identity(path) for path in sorted(set(files))], 'tts_text_normalization_version': TTS_TEXT_NORMALIZATION_VERSION}

def prepare(job: dict, profile_state: dict) -> Path:
    output = Path(job['output']).resolve()
    binding = {'version': VERSION, 'text': job['text'], 'output': str(output), 'generation_id': job.get('generation_id', ''), **profile_state}
    key = hashlib.sha256(json.dumps(binding, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    work = output.parent / 'REDACTED_1318' / output.stem / key
    manifest = work / 'preparation.json'
    with lease(work):
        if manifest.exists():
            if read(manifest).get('binding') != binding:
                raise RuntimeError(f'REDACTED_6010{manifest}')
        else:
            write(manifest, {'binding': binding, 'stages': {}})
    return work

def completed(work: Path, stage: str) -> Path | None:
    state = read(work / 'preparation.json')
    path = work / f'{stage}REDACTED_558'
    saved = state['stages'].get(stage)
    if saved:
        if not path.is_file() or identity(path) != saved:
            raise RuntimeError(f'REDACTED_6011{path}')
        return path
    if state.get('pending_stage') == stage and path.is_file():
        validate_wave(path)
        state['stages'][stage] = identity(path)
        state.pop('pending_stage', None)
        write(work / 'preparation.json', state)
        return path
    return None

def begin(work: Path, stage: str) -> Path:
    if stage not in STAGES:
        raise ValueError(stage)
    state = read(work / 'preparation.json')
    state['pending_stage'] = stage
    write(work / 'preparation.json', state)
    return work / f'{stage}.pending.wav'

def finish(work: Path, stage: str, pending: Path) -> Path:
    validate_wave(pending)
    target = work / f'{stage}REDACTED_558'
    pending.replace(target)
    state = read(work / 'preparation.json')
    state['stages'][stage] = identity(target)
    state.pop('pending_stage', None)
    write(work / 'preparation.json', state)
    return target

def publish(work: Path, output: Path) -> dict:
    source = completed(work, 'offer_rescued') or completed(work, 'mixed')
    if source is None:
        raise RuntimeError('REDACTED_6012')
    state = read(work / 'preparation.json')
    saved = state.get('published')
    if saved:
        if not output.is_file() or identity(output) != saved:
            raise RuntimeError('REDACTED_6013')
        return saved
    output.parent.mkdir(parents=True, exist_ok=True)
    pending = output.with_name(output.stem + 'REDACTED_6014')
    shutil.copyfile(source, pending)
    validate_wave(pending)
    pending.replace(output)
    state['published'] = identity(output)
    write(work / 'preparation.json', state)
    return state['published']
