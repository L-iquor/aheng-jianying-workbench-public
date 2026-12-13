from __future__ import annotations
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import wave
from contextlib import ExitStack
from pathlib import Path
import numpy as np
try:
    from scripts import aheng_tts_checkpoints as checkpoints
    from scripts.aheng_runtime import heavy_asr_lease, HEAVY_ASR_THREADS, run_bounded_machine
    from scripts.aheng_code_identity import assert_bound_code_identity
except ImportError:
    import aheng_tts_checkpoints as checkpoints
    from aheng_runtime import heavy_asr_lease, HEAVY_ASR_THREADS, run_bounded_machine
    from aheng_code_identity import assert_bound_code_identity
TTS_TEXT_NORMALIZATION_VERSION = checkpoints.TTS_TEXT_NORMALIZATION_VERSION
_LEADING_OFFER_CARRIER_GENERATION_ID = 'REDACTED_5873'
_LEADING_OFFER_89_9_ASSET = Path(__file__).resolve().parents[1] / 'assets' / 'tts' / 'liangliang_v8_89_9_dual_offer.wav'
_MIN_TTS_CUDA_FREE_MIB = 4600
_ASCII_LETTER_PRONUNCIATION = {'A': 'REDACTED_5874', 'B': 'REDACTED_5875', 'C': 'REDACTED_5876', 'D': 'REDACTED_5877', 'E': 'REDACTED_5878', 'F': 'REDACTED_5879', 'G': 'REDACTED_5880', 'H': 'REDACTED_5881', 'I': 'REDACTED_5882', 'J': 'REDACTED_5883', 'K': 'REDACTED_5884', 'L': 'REDACTED_5885', 'M': 'REDACTED_5886', 'N': 'REDACTED_5887', 'O': 'REDACTED_5888', 'P': 'REDACTED_5889', 'Q': 'REDACTED_5890', 'R': 'REDACTED_5891', 'S': 'REDACTED_5892', 'T': 'REDACTED_5893', 'U': 'REDACTED_5894', 'V': 'REDACTED_5895', 'W': 'REDACTED_5896', 'X': 'REDACTED_5897', 'Y': 'REDACTED_5898', 'Z': 'REDACTED_5899'}
_CHINESE_DIGITS = 'REDACTED_2068'

def _spoken_integer(value: int) -> str:
    if not 0 <= value <= 9999:
        raise ValueError(value)
    if value == 0:
        return _CHINESE_DIGITS[0]
    units = ((1000, 'REDACTED_2071'), (100, 'REDACTED_2072'), (10, 'REDACTED_2073'), (1, ''))
    result: list[str] = []
    pending_zero = False
    remainder = value
    for amount, label in units:
        digit, remainder = divmod(remainder, amount)
        if digit:
            if pending_zero and result:
                result.append('REDACTED_2074')
            if not (amount == 10 and digit == 1 and (not result)):
                result.append(_CHINESE_DIGITS[digit])
            result.append(label)
            pending_zero = False
        elif result and remainder:
            pending_zero = True
    return ''.join(result)

def _spoken_commercial_prices(text: str) -> str:
    pattern = re.compile('REDACTED_5900')

    def replacement(match: re.Match[str]) -> str:
        integer = _spoken_integer(int(match.group(1)))
        decimal = int(match.group(2))
        return f'{integer}REDACTED_120' if decimal == 0 else f'{integer}REDACTED_5901{_CHINESE_DIGITS[decimal]}'
    return pattern.sub(replacement, text)

def _tts_pronunciation_text(text: str) -> str:
    normalized = text.strip()
    if len(normalized) >= 2 and (normalized.startswith('REDACTED_2007') and normalized.endswith('REDACTED_2008') or (normalized.startswith('REDACTED_656') and normalized.endswith('REDACTED_656'))):
        normalized = normalized[1:-1].strip()
    normalized = _spoken_commercial_prices(normalized)
    normalized = re.sub('REDACTED_5902', 'REDACTED_5903', normalized)
    return ''.join((_ASCII_LETTER_PRONUNCIATION.get(character.upper(), character) if character.isascii() and character.isalpha() else character for character in normalized))

def _tts_synthesis_fragments(text: str) -> list[str]:
    spoken = _tts_pronunciation_text(text)
    spoken_length = lambda value: len(re.sub('REDACTED_5904', '', value))
    match = re.match('REDACTED_5905', spoken)
    leading = [match.group(1)] if match else []
    body = match.group(2) if match else spoken
    clauses = [part for part in re.findall('REDACTED_5906', body) if part]
    fragments: list[str] = []
    current = ''
    for clause in clauses or [body]:
        if current and spoken_length(current + clause) > 32:
            fragments.append(current)
            current = clause
        else:
            current += clause
    if current:
        fragments.append(current)
    bounded: list[str] = []
    for fragment in fragments:
        if spoken_length(fragment) <= 40:
            bounded.append(fragment)
            continue
        pieces = [part for part in re.findall('REDACTED_5907', fragment) if part]
        chunk = ''
        for piece in pieces:
            if chunk and spoken_length(chunk + piece) > 32:
                bounded.append(chunk)
                chunk = piece
            else:
                chunk += piece
        if chunk:
            bounded.append(chunk)
    result = [*leading, *bounded]
    if ''.join(result) != spoken or any((not spoken_length(part) for part in result)):
        raise RuntimeError('REDACTED_5908')
    return result

def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def _write_pcm16(path: Path, sample_rate: int, audio: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    values = np.asarray(audio).reshape(-1)
    if values.dtype != np.int16:
        if np.max(np.abs(values), initial=0.0) <= 1.5:
            values = np.clip(values * 32767.0, -32768, 32767)
        values = values.astype(np.int16)
    with wave.open(str(path), 'wb') as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(sample_rate)
        writer.writeframes(values.astype('REDACTED_5461', copy=False).tobytes())

def _read_pcm16(path: Path) -> tuple[int, np.ndarray]:
    with wave.open(str(path), 'rb') as reader:
        if reader.getnchannels() != 1 or reader.getsampwidth() != 2:
            raise RuntimeError(f'REDACTED_5909{path}')
        sample_rate = reader.getframerate()
        audio = np.frombuffer(reader.readframes(reader.getnframes()), dtype='REDACTED_5461').copy()
    return (sample_rate, audio)

def _leading_offer_asset(text: str) -> Path | None:
    spoken = _tts_pronunciation_text(text)
    if spoken.startswith('REDACTED_5910'):
        if not _LEADING_OFFER_89_9_ASSET.is_file():
            raise RuntimeError(f'REDACTED_5911{_LEADING_OFFER_89_9_ASSET}')
        return _LEADING_OFFER_89_9_ASSET
    return None

def _replace_leading_offer_after_enhancement(source: Path, asset: Path, target: Path) -> None:
    sample_rate, audio = _read_pcm16(source)
    asset_rate, carrier = _read_pcm16(asset)
    if asset_rate != sample_rate:
        target_length = max(1, round(len(carrier) * sample_rate / asset_rate))
        carrier = np.interp(np.arange(target_length, dtype=np.float64) * asset_rate / sample_rate, np.arange(len(carrier), dtype=np.float64), carrier.astype(np.float64)).round().clip(-32768, 32767).astype(np.int16)
    window = max(1, round(sample_rate * 0.01))
    start_window = round(0.6 * sample_rate / window)
    end_window = min(len(audio) // window, round(3.0 * sample_rate / window))
    quiet = []
    for index in range(start_window, end_window):
        block = audio[index * window:(index + 1) * window].astype(np.float64)
        quiet.append(float(np.sqrt(np.mean(block * block))) <= 600.0)
    runs: list[tuple[int, int]] = []
    run_start: int | None = None
    for offset, is_quiet in enumerate([*quiet, False]):
        if is_quiet and run_start is None:
            run_start = offset
        elif not is_quiet and run_start is not None:
            if offset - run_start >= 8:
                runs.append((run_start, offset))
            run_start = None
    if not runs:
        raise RuntimeError('REDACTED_5912')
    gap_start, gap_end = max(runs, key=lambda value: (value[1] - value[0], -value[0]))
    del gap_start
    body_start = min(len(audio), (start_window + gap_end) * window)
    silence = np.zeros(round(sample_rate * 0.12), dtype=np.int16)
    combined = np.concatenate([carrier, silence, audio[body_start:]])
    _write_pcm16(target, sample_rate, combined)

def _run(command: list[str], *, env: dict[str, str] | None=None) -> None:
    completed = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, check=False)
    if completed.returncode:
        raise RuntimeError(f"REDACTED_5913{completed.returncode}REDACTED_4614{' '.join(command)}REDACTED_4198{completed.stdout}REDACTED_4199{completed.stderr}")

def _window_level_profile(path: Path) -> dict:
    with wave.open(str(path), 'rb') as audio:
        channels = audio.getnchannels()
        sample_width = audio.getsampwidth()
        sample_rate = audio.getframerate()
        frames = audio.getnframes()
        if sample_width != 2 or channels <= 0 or sample_rate <= 0 or (frames <= 0):
            raise RuntimeError(f'REDACTED_5914{path}')
        values = np.frombuffer(audio.readframes(frames), dtype='REDACTED_5461').astype(np.float64)
    if channels > 1:
        values = values.reshape(-1, channels).mean(axis=1)
    values /= 32768.0
    rows = []
    for index, start in enumerate(range(0, len(values), sample_rate)):
        chunk = values[start:start + sample_rate]
        if not len(chunk):
            continue
        rms = float(np.sqrt(np.mean(np.square(chunk))))
        peak = float(np.max(np.abs(chunk), initial=0.0))
        rows.append({'index': index, 'rms_dbfs': round(20.0 * math.log10(max(rms, 1e-12)), 3), 'peak_dbfs': round(20.0 * math.log10(max(peak, 1e-12)), 3)})
    active = [row for row in rows if row['peak_dbfs'] >= -40.0 and row['rms_dbfs'] >= -60.0]
    if len(active) < 4:
        return {'window_seconds': 1, 'active_windows': len(active), 'repair_required': False, 'windows': rows}
    levels = np.asarray([row['rms_dbfs'] for row in active], dtype=np.float64)
    peaks = np.asarray([row['peak_dbfs'] for row in active], dtype=np.float64)
    p10, median, p90 = (float(value) for value in np.percentile(levels, [10, 50, 90]))
    peak_median = float(np.median(peaks))
    low_rms_limit = median - 8.0
    low_peak_limit = peak_median - 8.0
    low_indexes = {row['index'] for row in active if row['rms_dbfs'] <= low_rms_limit and row['peak_dbfs'] <= low_peak_limit}
    longest_run = current_run = 0
    previous = None
    for index in sorted(low_indexes):
        current_run = current_run + 1 if previous is not None and index == previous + 1 else 1
        longest_run = max(longest_run, current_run)
        previous = index
    spread = p90 - p10
    return {'window_seconds': 1, 'active_windows': len(active), 'active_rms_p10_dbfs': round(p10, 3), 'active_rms_median_dbfs': round(median, 3), 'active_rms_p90_dbfs': round(p90, 3), 'active_rms_spread_db': round(spread, 3), 'active_peak_median_dbfs': round(peak_median, 3), 'low_rms_limit_dbfs': round(low_rms_limit, 3), 'low_peak_limit_dbfs': round(low_peak_limit, 3), 'longest_sustained_low_run_seconds': longest_run, 'peak_dbfs': round(max((row['peak_dbfs'] for row in rows)), 3), 'repair_required': bool(longest_run >= 3), 'windows': rows}

class GeneratedTakeLevelError(RuntimeError):

    def __init__(self, profile: dict):
        self.profile = profile
        super().__init__(f"REDACTED_5915{profile.get('longest_sustained_low_run_seconds', 0)}REDACTED_5916{profile.get('active_rms_spread_db', 0)}dB")

def _balance_generated_speech_levels(path: Path) -> dict:
    before = _window_level_profile(path)
    if not before['repair_required']:
        return {'version': 2, 'status': 'not_required', 'before': before}
    raise GeneratedTakeLevelError(before)

def _batch_take_consistency(takes: list[dict]) -> dict:
    metrics = []
    for index, take in enumerate(takes):
        path = Path(take['path'])
        profile = _window_level_profile(path)
        active = [row for row in profile['windows'] if row['peak_dbfs'] >= -40.0 and row['rms_dbfs'] >= -60.0]
        if not active:
            raise RuntimeError(f'REDACTED_5917{index}REDACTED_5918')
        with wave.open(str(path), 'rb') as audio:
            duration_seconds = audio.getnframes() / audio.getframerate()
        spoken_characters = len(re.sub('REDACTED_5904', '', _tts_pronunciation_text(str(take['text']))))
        if spoken_characters <= 0:
            raise RuntimeError(f'REDACTED_5917{index}REDACTED_5919')
        window_seconds = float(profile.get('window_seconds', 1.0))
        speech_start_seconds = active[0]['index'] * window_seconds
        speech_end_seconds = min(duration_seconds, (active[-1]['index'] + 1) * window_seconds)
        speech_span_seconds = speech_end_seconds - speech_start_seconds
        metrics.append({'index': index, 'duration_seconds': round(duration_seconds, 3), 'speech_start_seconds': round(speech_start_seconds, 3), 'speech_end_seconds': round(speech_end_seconds, 3), 'speech_span_seconds': round(speech_span_seconds, 3), 'pace_basis': 'observed_speech_span_including_internal_pauses', 'spoken_characters': spoken_characters, 'seconds_per_character': round(speech_span_seconds / spoken_characters, 4), 'active_rms_median_dbfs': round(float(np.median([row['rms_dbfs'] for row in active])), 3), 'active_peak_median_dbfs': round(float(np.median([row['peak_dbfs'] for row in active])), 3)})
    receipt = {'version': 2, 'status': 'not_required', 'takes': metrics}
    absolute_failures = [{'index': row['index'], 'whole_take_quiet': row['active_rms_median_dbfs'] <= -24.0 and row['active_peak_median_dbfs'] <= -12.0, 'abnormally_slow': row['seconds_per_character'] >= 0.35} for row in metrics if row['active_rms_median_dbfs'] <= -24.0 and row['active_peak_median_dbfs'] <= -12.0 or row['seconds_per_character'] >= 0.35]
    if absolute_failures:
        raise RuntimeError('REDACTED_5920' + json.dumps(absolute_failures, ensure_ascii=False, separators=(',', ':')))
    if len(metrics) < 3:
        return receipt
    median_rms = float(np.median([row['active_rms_median_dbfs'] for row in metrics]))
    median_peak = float(np.median([row['active_peak_median_dbfs'] for row in metrics]))
    median_speed = float(np.median([row['seconds_per_character'] for row in metrics]))
    receipt['batch_medians'] = {'active_rms_dbfs': round(median_rms, 3), 'active_peak_dbfs': round(median_peak, 3), 'seconds_per_character': round(median_speed, 4)}
    failures = []
    for row in metrics:
        whole_take_quiet = row['active_rms_median_dbfs'] <= median_rms - 6.0 and row['active_peak_median_dbfs'] <= median_peak - 6.0
        abnormally_slow = row['seconds_per_character'] >= max(0.28, median_speed * 2.0)
        if whole_take_quiet or abnormally_slow:
            failures.append({'index': row['index'], 'whole_take_quiet': whole_take_quiet, 'abnormally_slow': abnormally_slow})
    if failures:
        raise RuntimeError('REDACTED_5921' + json.dumps(failures, ensure_ascii=False, separators=(',', ':')))
    return receipt

def _batch_consistency_retry_failures(error: RuntimeError, take_count: int) -> list[dict]:
    marker = 'REDACTED_5922'
    message = str(error)
    if marker not in message:
        raise error
    try:
        failures = json.loads(message.rsplit(marker, 1)[1])
    except (json.JSONDecodeError, TypeError) as exc:
        raise error from exc
    if not isinstance(failures, list) or not failures:
        raise error
    seen: set[int] = set()
    normalized = []
    for row in failures:
        index = row.get('index') if isinstance(row, dict) else None
        if type(index) is not int or index in seen or (not 0 <= index < take_count):
            raise error
        seen.add(index)
        normalized.append({'index': index, 'whole_take_quiet': bool(row.get('whole_take_quiet')), 'abnormally_slow': bool(row.get('abnormally_slow'))})
    return normalized

def _validate_request(request: dict) -> tuple[dict, list[dict]]:
    profile = request.get('profile')
    jobs = request.get('jobs')
    if not isinstance(profile, dict) or not isinstance(jobs, list) or (not jobs):
        raise RuntimeError('REDACTED_5923')
    required_profile = ('model_id', 'gpt_root', 'gpt_weight', 'sovits_weight', 'reference_audio', 'reference_text', 'resemble_runtime', 'resemble_run_dir')
    missing = [name for name in required_profile if not str(profile.get(name, '')).strip()]
    if missing:
        raise RuntimeError(f'REDACTED_5924{missing}')
    for name in ('gpt_root', 'gpt_weight', 'sovits_weight', 'reference_audio', 'resemble_runtime', 'resemble_run_dir'):
        if not Path(str(profile[name])).expanduser().resolve().exists():
            raise RuntimeError(f'REDACTED_5925{name}={profile[name]}')
    normalized: list[dict] = []
    seen_outputs: set[Path] = set()
    for index, row in enumerate(jobs):
        if not isinstance(row, dict):
            raise RuntimeError(f'REDACTED_5926{index}REDACTED_5927')
        text = str(row.get('text', ''))
        raw_output = str(row.get('output', '')).strip()
        output = Path(raw_output).expanduser().resolve()
        if not text.strip() or not raw_output or output.suffix.lower() != 'REDACTED_558':
            raise RuntimeError(f'REDACTED_5926{index}REDACTED_5928')
        if output in seen_outputs:
            raise RuntimeError(f'REDACTED_5929{output}')
        seen_outputs.add(output)
        normalized.append({'text': text, 'output': output, 'generation_id': str(row.get('generation_id', ''))})
    return (profile, normalized)

def _load_denoiser(run_dir: Path, device: str):
    import torch
    import torchaudio
    from resemble_enhance.denoiser.denoiser import Denoiser
    from resemble_enhance.denoiser.hparams import HParams as DenoiserHParams
    from resemble_enhance.enhancer.hparams import HParams as EnhancerHParams
    from resemble_enhance.inference import inference
    hp = EnhancerHParams.load(run_dir)
    denoiser_hp = DenoiserHParams.load(hp.denoiser_run_dir) if hp.denoiser_run_dir is not None else DenoiserHParams()
    model = Denoiser(denoiser_hp)
    checkpoint = torch.load(run_dir / 'REDACTED_5930', map_location='cpu', mmap=True, weights_only=False)
    weights = {key.removeprefix('REDACTED_5931'): value for key, value in checkpoint['module'].items() if key.startswith('REDACTED_5931')}
    model.load_state_dict(weights, strict=True)
    del weights, checkpoint
    model.eval().to(device)
    return (model, inference, torch, torchaudio)

def denoise_only(input_dir: Path, output_dir: Path, run_dir: Path, device: str) -> None:
    model, inference, torch, torchaudio = _load_denoiser(run_dir, device)
    with torch.inference_mode():
        for path in sorted(input_dir.rglob('REDACTED_5932')):
            waveform, sample_rate = torchaudio.load(path)
            output, output_rate = inference(model=model, dwav=waveform.mean(0), sr=sample_rate, device=device)
            target = output_dir / path.relative_to(input_dir)
            target.parent.mkdir(parents=True, exist_ok=True)
            torchaudio.save(target, output[None], output_rate)

def _load_synthesizer(profile: dict):
    gpt_root = Path(str(profile['gpt_root'])).resolve()
    gs_root = gpt_root / 'REDACTED_5933'
    sys.path.insert(0, str(gpt_root))
    sys.path.insert(0, str(gs_root))
    os.chdir(gpt_root)
    import text.chinese2
    import fast_langdetect
    fast_langdetect.detect('REDACTED_5934', model='full')
    loaded_utils = sys.modules.get('utils')
    loaded_utils_file = Path(str(getattr(loaded_utils, '__file__', '')))
    expected_utils_file = (gs_root / 'utils.py').resolve()
    if loaded_utils is not None and (not loaded_utils_file.is_file() or loaded_utils_file.resolve() != expected_utils_file):
        del sys.modules['utils']
    from GPT_SoVITS.TTS_infer_pack.TTS import TTS, TTS_Config
    import torch
    from transformers import AutoConfig, AutoModelForMaskedLM
    config = TTS_Config({'custom': {'device': str(profile.get('device', 'cuda')), 'is_half': bool(profile.get('is_half', True)), 'version': str(profile.get('version', 'REDACTED_4096')), 't2s_weights_path': str(Path(str(profile['gpt_weight'])).resolve()), 'vits_weights_path': str(Path(str(profile['sovits_weight'])).resolve()), 'cnhuhbert_base_path': str(gs_root / 'pretrained_models' / 'REDACTED_5935'), 'bert_base_path': str(gs_root / 'pretrained_models' / 'REDACTED_5936')}})
    model_class = AutoModelForMaskedLM
    had_local_loader = 'from_pretrained' in model_class.__dict__
    local_loader = model_class.__dict__.get('from_pretrained')
    original_loader = model_class.from_pretrained

    def stable_bert_loader(cls, pretrained_model_name_or_path, *args, **kwargs):
        if args or kwargs:
            return original_loader(pretrained_model_name_or_path, *args, **kwargs)
        model_root = Path(pretrained_model_name_or_path).resolve()
        weights_path = model_root / 'pytorch_model.bin'
        if not weights_path.is_file():
            return original_loader(pretrained_model_name_or_path)
        bert_config = AutoConfig.from_pretrained(model_root, local_files_only=True)
        model = cls.from_config(bert_config)
        state_dict = torch.load(weights_path, map_location='cpu', mmap=True, weights_only=True)
        incompatible = model.load_state_dict(state_dict, strict=False, assign=True)
        if incompatible.missing_keys or incompatible.unexpected_keys not in ([], ['bert.embeddings.position_ids']):
            raise RuntimeError(f'REDACTED_5937{incompatible.missing_keys}REDACTED_5938{incompatible.unexpected_keys}')
        return model.eval()
    model_class.from_pretrained = classmethod(stable_bert_loader)
    try:
        return TTS(config)
    finally:
        if had_local_loader:
            model_class.from_pretrained = local_loader
        else:
            delattr(model_class, 'from_pretrained')

def _payload(profile: dict, job: dict) -> dict:
    reference = str(Path(profile['reference_audio']).resolve())
    reference_text = str(profile['reference_text'])
    base_seed = int(profile.get('seed', 2333))
    generation_id = str(job.get('generation_id', ''))
    seed = (base_seed + int(generation_id[:8], 16)) % 2147483647 if len(generation_id) == 32 and all((character in 'REDACTED_5939' for character in generation_id)) else base_seed
    return {'text': str(job.get('pronunciation_text') or _tts_pronunciation_text(job['text'])), 'text_lang': 'zh', 'ref_audio_path': reference, 'prompt_text': _tts_pronunciation_text(reference_text), 'prompt_lang': 'zh', 'top_k': int(profile.get('top_k', 5)), 'top_p': float(profile.get('top_p', 0.85)), 'temperature': float(profile.get('temperature', 0.65)), 'text_split_method': str(profile.get('text_split_method', 'cut3')), 'batch_size': 1, 'split_bucket': False, 'speed_factor': float(profile.get('speed_factor', 1.0)), 'fragment_interval': 0.12, 'seed': seed, 'parallel_infer': False, 'repetition_penalty': 1.35, 'sample_steps': 32, 'super_sampling': False, 'return_fragment': False, 'streaming_mode': False}

class StageProcessError(RuntimeError):

    def __init__(self, stage: str, code: int, directory: Path):
        self.stage = stage
        self.code = code
        self.directory = directory
        detail = ''
        try:
            detail = (directory / f'{stage}REDACTED_5940').read_text(encoding='utf-8', errors='replace').strip()[-4000:]
        except OSError:
            pass
        message = f'REDACTED_5941{stage}REDACTED_5942{code}REDACTED_5943{directory}'
        if detail:
            message += f'\n{stage}REDACTED_5944{detail}'
        super().__init__(message)

def _cuda_denoise_can_fallback(profile: dict, exc: StageProcessError) -> bool:
    if str(profile.get('device', 'cuda')).lower() != 'cuda' or exc.stage != 'denoise':
        return False
    if exc.code & 4294967295 == 3221225477:
        return True
    try:
        stderr = (exc.directory / 'REDACTED_5945').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return False
    return 'REDACTED_5946' in stderr and 'REDACTED_5947' in stderr or 'REDACTED_5948' in stderr

def _cuda_synthesis_can_fallback(profile: dict, exc: StageProcessError) -> bool:
    if str(profile.get('device', 'cuda')).lower() != 'cuda' or exc.stage != 'synthesize':
        return False
    if exc.code & 4294967295 == 3221225477:
        return True
    try:
        stderr = (exc.directory / 'REDACTED_5949').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return False
    return 'REDACTED_5946' in stderr and 'REDACTED_5947' in stderr

def _synthesis_stage_profile(profile: dict) -> tuple[dict, str | None]:
    if str(profile.get('device', 'cuda')).lower() != 'cuda':
        return (profile, None)
    try:
        completed = subprocess.run(['REDACTED_5950', 'REDACTED_5951', 'REDACTED_5952'], capture_output=True, text=True, timeout=5, check=True)
        free_mib = min((int(line.strip()) for line in completed.stdout.splitlines() if line.strip().isdigit()))
    except (OSError, ValueError, subprocess.SubprocessError):
        return (profile, None)
    if free_mib >= _MIN_TTS_CUDA_FREE_MIB:
        return (profile, None)
    return ({**profile, 'device': 'cpu', 'is_half': False}, f'REDACTED_5953{free_mib}')

def _run_stage(stage: str, profile: dict, jobs: list[dict], directory: Path) -> None:
    assert_bound_code_identity()
    started = time.perf_counter()
    request = directory / f'{stage}-request.json'
    checkpoints.write(request, {'profile': profile, 'jobs': jobs})
    env = {**os.environ, 'REDACTED_4187': '1', 'PYTHONUNBUFFERED': '1'}
    stage_threads = 1 if stage == 'synthesize' and str(profile.get('device', 'cuda')).lower() == 'cpu' else HEAVY_ASR_THREADS
    env.update({key: str(stage_threads) for key in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS')})
    if stage == 'denoise':
        env['PYTHONPATH'] = str(Path(profile['resemble_runtime']).resolve())
        env['TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD'] = '1'
    stage_python = profile.get('python')
    command = [str(stage_python or sys.executable), str(Path(__file__).resolve()), 'REDACTED_5857', stage, 'REDACTED_4185', str(request)]
    with (directory / f'{stage}REDACTED_5954').open('w', encoding='utf-8') as stdout, (directory / f'{stage}REDACTED_5940').open('w', encoding='utf-8') as stderr:
        completed = run_bounded_machine(command, stdout=stdout, stderr=stderr, env=env, timeout=1200)
    print(json.dumps({'timing': 'tts_stage_process', 'stage': stage, 'seconds': round(time.perf_counter() - started, 3), 'returncode': completed.returncode}), flush=True)
    if completed.returncode:
        raise StageProcessError(stage, completed.returncode, directory)

def _synthesize_stage(profile: dict, jobs: list[dict]) -> None:
    pending = [job for job in jobs if checkpoints.completed(Path(job['work']), 'raw') is None]
    if not pending:
        return
    print('REDACTED_5955', flush=True)
    load_started = time.perf_counter()
    tts = _load_synthesizer(profile)
    print(json.dumps({'timing': 'tts_model_load', 'seconds': round(time.perf_counter() - load_started, 3)}), flush=True)
    print('REDACTED_5956', flush=True)
    for job in pending:
        work = Path(job['work'])
        target = checkpoints.begin(work, 'raw')
        print(f'REDACTED_5957{work}', flush=True)
        infer_started = time.perf_counter()
        fragments = _tts_synthesis_fragments(job['text'])
        fragment_outputs = []
        for fragment_index, fragment in enumerate(fragments):
            fragment_job = {**job, 'pronunciation_text': fragment}
            if len(fragments) > 1 and fragment_index == 0:
                fragment_job['generation_id'] = _LEADING_OFFER_CARRIER_GENERATION_ID
            outputs = list(tts.run(_payload(profile, fragment_job)))
            if len(outputs) != 1:
                raise RuntimeError(f'REDACTED_5958{len(outputs)}REDACTED_5959')
            fragment_outputs.append(outputs[0])
        print(json.dumps({'timing': 'tts_job_inference', 'job_index': job.get('index'), 'seconds': round(time.perf_counter() - infer_started, 3)}), flush=True)
        sample_rate = int(fragment_outputs[0][0])
        if any((int(rate) != sample_rate for rate, _audio in fragment_outputs)):
            raise RuntimeError('REDACTED_5960')
        if len(fragment_outputs) == 1:
            audio = fragment_outputs[0][1]
        else:
            arrays = [np.asarray(value).reshape(-1) for _rate, value in fragment_outputs]
            silence = np.zeros(round(sample_rate * 0.12), dtype=arrays[0].dtype)
            audio = np.concatenate([arrays[0], silence, *arrays[1:]])
        _write_pcm16(target, int(sample_rate), audio)
        checkpoints.finish(work, 'raw', target)
        print('REDACTED_5961', flush=True)

def _denoise_stage(profile: dict, jobs: list[dict]) -> None:
    pending = [job for job in jobs if checkpoints.completed(Path(job['work']), 'denoised') is None]
    if not pending:
        return
    run_dir = Path(profile['resemble_run_dir'])
    device = str(profile.get('device', 'cuda'))
    print(f'REDACTED_5962{device}', flush=True)
    postprocess = profile.get('postprocess')
    clarity = postprocess == 'REDACTED_4087'
    spectral_clarity = postprocess in {'REDACTED_5963', 'REDACTED_4099'}
    if spectral_clarity:
        for job in pending:
            work = Path(job['work'])
            source = checkpoints.completed(work, 'raw')
            if source is None:
                raise RuntimeError('REDACTED_5964')
            target = checkpoints.begin(work, 'denoised')
            clarity_filter = 'REDACTED_5965' if postprocess == 'REDACTED_4099' else 'REDACTED_5966'
            _run(['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_1021', 'REDACTED_1015', str(source), 'REDACTED_4147', clarity_filter, 'REDACTED_1064', '44100', 'REDACTED_1072', '1', 'REDACTED_1063', 'pcm_s16le', str(target)])
            checkpoints.finish(work, 'denoised', target)
            print(f'REDACTED_5967{work}', flush=True)
        return
    if clarity:
        import torch
        import torchaudio
        from resemble_enhance.enhancer.inference import enhance, load_enhancer
        from resemble_enhance.inference import inference as clarity_inference
    else:
        model, inference, torch, torchaudio = _load_denoiser(run_dir, device)
    with torch.inference_mode():
        for job in pending:
            work = Path(job['work'])
            source = checkpoints.completed(work, 'raw' if clarity else 'softened')
            if source is None:
                raise RuntimeError('REDACTED_5968')
            target = checkpoints.begin(work, 'denoised')
            waveform, sample_rate = torchaudio.load(source)
            if clarity:
                torch.manual_seed(int(profile.get('seed', 2333)))
                enhancer = load_enhancer(run_dir, device)
                enhancer.configurate_(nfe=64, solver='midpoint', lambd=0.15, tau=0.5)
                audio, rate = clarity_inference(model=enhancer, dwav=waveform.mean(0), sr=sample_rate, device=device, chunk_seconds=10.0, overlap_seconds=1.0)
                audio = audio.detach().cpu()
                gain = min(float(waveform.square().mean().sqrt() / audio.square().mean().sqrt()), 0.98 / float(audio.abs().max()))
                audio = audio * gain
                if not torch.isfinite(audio).all():
                    raise RuntimeError('REDACTED_5969')
            else:
                audio, rate = inference(model=model, dwav=waveform.mean(0), sr=sample_rate, device=device)
            torchaudio.save(target, audio[None], rate, encoding='PCM_S', bits_per_sample=16)
            checkpoints.finish(work, 'denoised', target)
            print(f'REDACTED_5970{work}', flush=True)

def generate(request_path: Path, result_path: Path) -> dict:
    profile, jobs = _validate_request(_read_json(request_path))
    postprocess = profile.get('postprocess')
    clarity = postprocess in {'REDACTED_4087', 'REDACTED_5963', 'REDACTED_4099'}
    profile_state = checkpoints.profile_identity(profile)
    work_jobs = [{**job, 'output': str(job['output']), 'work': str(checkpoints.prepare(job, profile_state))} for job in jobs]
    result = {'ok': False, 'model_id': profile['model_id'], 'jobs': [], 'tts_text_normalization_version': TTS_TEXT_NORMALIZATION_VERSION, 'postprocess': 'REDACTED_5971' if postprocess == 'REDACTED_4099' else 'REDACTED_5972' if postprocess == 'REDACTED_5963' else 'REDACTED_5973' if clarity else 'REDACTED_5974'}
    checkpoints.write(result_path, result)
    stage_directory = result_path.parent
    missing = [job for job in work_jobs if checkpoints.completed(Path(job['work']), 'raw') is None]
    if missing:
        synthesis_profile, direct_cpu_reason = _synthesis_stage_profile(profile)
        if direct_cpu_reason:
            result['synthesis_device'] = 'cpu'
            result['synthesis_fallback_reason'] = direct_cpu_reason
        try:
            _run_stage('synthesize', synthesis_profile, missing, stage_directory)
        except StageProcessError as exc:
            if direct_cpu_reason or not _cuda_synthesis_can_fallback(profile, exc):
                raise
            remaining = [job for job in missing if checkpoints.completed(Path(job['work']), 'raw') is None]
            if remaining:
                fallback = stage_directory / 'REDACTED_5975'
                fallback.mkdir(exist_ok=True)
                _run_stage('synthesize', {**profile, 'device': 'cpu', 'is_half': False}, remaining, fallback)
                result['synthesis_device'] = 'cpu'
    for job in work_jobs:
        work = Path(job['work'])
        with checkpoints.lease(work):
            raw = checkpoints.completed(work, 'raw')
            if raw is None:
                raise RuntimeError(f'REDACTED_5976{work}')
            if not clarity and checkpoints.completed(work, 'softened') is None:
                target = checkpoints.begin(work, 'softened')
                _run(['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_1021', 'REDACTED_1015', str(raw), 'REDACTED_4147', 'REDACTED_5977', 'REDACTED_1063', 'pcm_s16le', 'REDACTED_1064', '32000', 'REDACTED_1072', '1', str(target)])
                checkpoints.finish(work, 'softened', target)
    missing = [job for job in work_jobs if checkpoints.completed(Path(job['work']), 'denoised') is None]
    if missing:
        try:
            _run_stage('denoise', profile, missing, stage_directory)
        except StageProcessError as exc:
            if not _cuda_denoise_can_fallback(profile, exc):
                raise
            remaining = [job for job in missing if checkpoints.completed(Path(job['work']), 'denoised') is None]
            if remaining:
                fallback = stage_directory / 'REDACTED_5978'
                fallback.mkdir(exist_ok=True)
                _run_stage('denoise', {**profile, 'device': 'cpu'}, remaining, fallback)
                result['enhancer_device'] = 'cpu'
    prepared_takes = []
    retry_failures: list[dict] = []
    for index, job in enumerate(work_jobs):
        work = Path(job['work'])
        try:
            with checkpoints.lease(work):
                softened = checkpoints.completed(work, 'softened')
                denoised = checkpoints.completed(work, 'denoised')
                if denoised is None:
                    raise RuntimeError(f'REDACTED_5979{work}')
                if checkpoints.completed(work, 'mixed') is None:
                    target = checkpoints.begin(work, 'mixed')
                    if clarity:
                        shutil.copyfile(denoised, target)
                    else:
                        _run(['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_1021', 'REDACTED_1015', str(denoised), 'REDACTED_1015', str(softened), 'REDACTED_1085', 'REDACTED_5980', 'REDACTED_1057', 'REDACTED_5981', 'REDACTED_1064', '32000', 'REDACTED_1072', '1', 'REDACTED_1063', 'pcm_s16le', str(target)])
                    level_balance = _balance_generated_speech_levels(target)
                    checkpoints.finish(work, 'mixed', target)
                    preparation = checkpoints.read(work / 'preparation.json')
                    preparation['level_balance'] = level_balance
                    checkpoints.write(work / 'preparation.json', preparation)
                preparation = checkpoints.read(work / 'preparation.json')
                level_balance = preparation.get('level_balance', {})
                if level_balance.get('status') == 'repaired_sustained_level_collapse':
                    raise RuntimeError('REDACTED_5982')
                if level_balance.get('version') != 2 or level_balance.get('status') != 'not_required':
                    mixed = checkpoints.completed(work, 'mixed')
                    level_balance = _balance_generated_speech_levels(mixed)
                    preparation['level_balance'] = level_balance
                    checkpoints.write(work / 'preparation.json', preparation)
                offer_asset = _leading_offer_asset(job['text'])
                if offer_asset is not None and checkpoints.completed(work, 'offer_rescued') is None:
                    target = checkpoints.begin(work, 'offer_rescued')
                    _replace_leading_offer_after_enhancement(checkpoints.completed(work, 'mixed'), offer_asset, target)
                    checkpoints.finish(work, 'offer_rescued', target)
                prepared_takes.append({'text': job['text'], 'path': str(checkpoints.completed(work, 'offer_rescued') or checkpoints.completed(work, 'mixed')), 'level_balance': level_balance, 'leading_offer_asset': offer_asset})
        except GeneratedTakeLevelError as exc:
            prepared_takes.append(None)
            retry_failures.append({'index': index, 'reason': 'sustained_level_collapse', 'level_profile': exc.profile})
    ready_indices = [index for index, take in enumerate(prepared_takes) if take is not None]
    try:
        result['batch_consistency'] = _batch_take_consistency([prepared_takes[index] for index in ready_indices])
        for row in result['batch_consistency'].get('takes', []):
            row['index'] = ready_indices[row['index']]
    except RuntimeError as exc:
        failures = _batch_consistency_retry_failures(exc, len(ready_indices))
        retry_failures.extend(({**row, 'index': ready_indices[row['index']]} for row in failures))
        result['batch_consistency'] = {'version': 1, 'status': 'retry_required', 'failures': retry_failures}
    if retry_failures:
        result['retry_required'] = retry_failures
    checkpoints.write(result_path, result)
    retry_indices = {row['index'] for row in retry_failures}
    for index, (job, prepared) in enumerate(zip(work_jobs, prepared_takes, strict=True)):
        if index in retry_indices:
            continue
        work = Path(job['work'])
        with checkpoints.lease(work):
            published = checkpoints.publish(work, Path(job['output']))
            result['jobs'].append({'index': index, 'text': job['text'], 'pronunciation_text': _tts_pronunciation_text(job['text']), 'output': job['output'], 'bytes': published['bytes'], 'modified_ns': published['modified_ns'], 'preparation': str(work / 'preparation.json'), 'level_balance': prepared['level_balance'], **({'leading_offer_asset': str(prepared['leading_offer_asset'])} if prepared['leading_offer_asset'] else {})})
            checkpoints.write(result_path, result)
    if retry_failures:
        return result
    result['ok'] = True
    checkpoints.write(result_path, result)
    return result

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('REDACTED_4185', type=Path)
    parser.add_argument('REDACTED_4186', type=Path)
    parser.add_argument('REDACTED_5857', choices=('synthesize', 'denoise', 'REDACTED_5983'))
    parser.add_argument('REDACTED_5984', type=Path)
    parser.add_argument('REDACTED_5985', type=Path)
    parser.add_argument('REDACTED_5986', type=Path)
    parser.add_argument('REDACTED_5782', default='cuda')
    args = parser.parse_args()
    if args.denoise_input is not None:
        if args.denoise_output is None or args.run_dir is None or args.request or args.result or args.stage:
            parser.error('REDACTED_5987')
        with heavy_asr_lease('REDACTED_5988', wait_for_resource=False, inherit_permit=False):
            denoise_only(args.denoise_input, args.denoise_output, args.run_dir, args.device)
        return
    if args.stage:
        assert_bound_code_identity()
        if args.request is None:
            parser.error('REDACTED_5989')
        request = _read_json(args.request)
        if args.stage == 'REDACTED_5983':
            with heavy_asr_lease('REDACTED_5990', wait_for_resource=False, inherit_permit=False):
                _load_synthesizer(request['profile'])
            print('REDACTED_5991', flush=True)
        else:
            with ExitStack() as stack:
                for work in sorted({Path(job['work']) for job in request['jobs']}):
                    stack.enter_context(checkpoints.lease(work))
                stack.enter_context(heavy_asr_lease(f'REDACTED_5992{args.stage}', wait_for_resource=False, inherit_permit=False))
                if args.stage == 'synthesize':
                    _synthesize_stage(request['profile'], request['jobs'])
                else:
                    _denoise_stage(request['profile'], request['jobs'])
        return
    if args.request is None or args.result is None:
        parser.error('REDACTED_5993')
    print(json.dumps(generate(args.request.resolve(), args.result.resolve()), ensure_ascii=False))
if __name__ == '__main__':
    main()
