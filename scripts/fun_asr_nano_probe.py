from __future__ import annotations
'REDACTED_9157'
import argparse
import json
import os
from pathlib import Path
import tempfile
import time
import numpy as np
try:
    from .aheng_runtime import native_machine_step, heavy_asr_lease
    from .aheng_speech_index import logical_artifact_path
except ImportError:
    from aheng_runtime import native_machine_step, heavy_asr_lease
    from aheng_speech_index import logical_artifact_path
SAMPLE_RATE = 16000
MAX_AUDIO_SECONDS = 60
MODEL_ID = 'REDACTED_9158'
MODEL_REVISION = 'REDACTED_9159'

def _audio_identity(path: Path) -> dict:
    state = path.stat()
    return {'path': logical_artifact_path(path), 'bytes': state.st_size, 'modified_ns': state.st_mtime_ns}

def _save_output(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, prefix=f'.{path.name}.', suffix='REDACTED_927', delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

def load_audio(path: Path) -> np.ndarray:
    import librosa
    import soundfile as sf
    audio, sample_rate = sf.read(path, dtype='float32')
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 2:
        audio = audio.mean(axis=1)
    if audio.ndim != 1 or not audio.size or (not np.isfinite(audio).all()):
        raise ValueError(f'REDACTED_9160{path}')
    if sample_rate != SAMPLE_RATE:
        audio = librosa.resample(audio, orig_sr=sample_rate, target_sr=SAMPLE_RATE, res_type='soxr_hq')
    return np.ascontiguousarray(audio, dtype=np.float32)

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('audio', nargs='*', type=Path)
    parser.add_argument('REDACTED_9161', type=Path)
    parser.add_argument('REDACTED_9162', type=float, default=1800.0)
    parser.add_argument('REDACTED_9163', choices=('wait', 'immediate'), default='wait', help='REDACTED_9164')
    parser.add_argument('REDACTED_9165', type=Path, required=True)
    parser.add_argument('REDACTED_9166', nargs='*', default=None)
    parser.add_argument('REDACTED_9167', default=None)
    parser.add_argument('REDACTED_9168', action='store_true')
    parser.add_argument('REDACTED_820', type=Path)
    args = parser.parse_args()
    if not 60 <= args.chunk_timeout_seconds <= 7200:
        parser.error('REDACTED_9169')
    if args.audio_request:
        if args.audio or args.output is None:
            parser.error('REDACTED_9170')
        request = json.loads(args.audio_request.read_text(encoding='utf-8-sig'))
        items = request['items']
        if request.get('schema_version') != 1 or not isinstance(items, list) or (not items):
            parser.error('REDACTED_9171')
        for item in items:
            if not Path(item['result_path']).resolve().is_relative_to((args.output.parent / 'chunks').resolve()):
                parser.error('REDACTED_9172')
    else:
        if not args.audio:
            parser.error('REDACTED_9173')
        items = [{'audio_identity': _audio_identity(path)} for path in args.audio]
    if not args.model_dir.is_dir():
        parser.error(f'REDACTED_9174{args.model_dir}')
    for item in items:
        path = Path(item['audio_identity']['path'])
        if _audio_identity(path) != item['audio_identity']:
            parser.error(f'REDACTED_9175{path}')
    with heavy_asr_lease('REDACTED_9176' + str(args.output or args.model_dir), timeout_seconds=args.chunk_timeout_seconds, wait_for_resource=args.resource_admission == 'wait') as lease:
        os.environ.update(lease.child_environment())
        _recognize(args, items, lease)

def _recognize(args, items, lease) -> None:
    started = time.perf_counter()
    with native_machine_step('REDACTED_9177', args.chunk_timeout_seconds):
        import torch
        import transformers
        from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
        torch.set_num_threads(max(1, int(os.environ.get('OMP_NUM_THREADS', '4'))))
        processor = AutoProcessor.from_pretrained(args.model_dir, trust_remote_code=False, local_files_only=True)
        model = AutoModelForSpeechSeq2Seq.from_pretrained(args.model_dir, trust_remote_code=False, local_files_only=True, dtype=torch.float32).to('cpu').eval()
    loaded_seconds = time.perf_counter() - started
    eos = model.generation_config.eos_token_id
    eos_ids = eos if isinstance(eos, list) else [eos]
    results = []
    payload = {'schema_version': 1, 'operation': 'fun_asr_nano_probe', 'model': MODEL_ID, 'revision': MODEL_REVISION, 'model_dir': str(args.model_dir.resolve()), 'runtime': {'python_torch': torch.__version__, 'transformers': transformers.__version__, 'device': 'cpu', 'dtype': 'float32', 'resource_queue_seconds': round(lease.queue_seconds, 3), 'machine_heavy_asr_budget': lease.parallel_limit, 'model_compute_seconds': round(time.perf_counter() - started, 3)}, 'keywords': args.keywords or [], 'prompt': args.prompt, 'robust_decode': args.robust_decode, 'requested_audio_count': len(items), 'total_audio_seconds': 0.0, 'model_load_seconds': round(loaded_seconds, 3), 'inference_seconds': 0.0, 'results': results}
    if args.output:
        _save_output(args.output, payload)
    total_seconds = 0.0
    inference_started = time.perf_counter()
    for position, item in enumerate(items, 1):
        path = Path(item['audio_identity']['path'])
        with native_machine_step(f'REDACTED_9176{position}/{len(items)} {path.name}', args.chunk_timeout_seconds) as progress:
            if _audio_identity(path) != item['audio_identity']:
                raise ValueError(f'REDACTED_9175{path}')
            waveform = load_audio(path)
            duration = len(waveform) / SAMPLE_RATE
            if duration > MAX_AUDIO_SECONDS + 0.05:
                raise ValueError(f'REDACTED_9178{MAX_AUDIO_SECONDS}REDACTED_9179{path}')
            progress()
            inputs = processor.apply_transcription_request(audio=[waveform], language=['zh'], keywords=args.keywords, prompt=args.prompt, processor_kwargs={'return_tensors': 'pt', 'audio_kwargs': {'sampling_rate': SAMPLE_RATE}, 'text_kwargs': {'padding': True}}).to('cpu')
            with torch.inference_mode():
                generation_kwargs = {'max_new_tokens': 128 if args.robust_decode else 256, 'do_sample': False}
                if args.robust_decode:
                    generation_kwargs['repetition_penalty'] = 1.1
                    generation_kwargs['no_repeat_ngram_size'] = 6
                generated = model.generate(**inputs, **generation_kwargs)
            new_tokens = generated[:, inputs.input_ids.shape[1]:]
            transcript = processor.batch_decode(new_tokens, skip_special_tokens=True)[0]
            tokens = new_tokens[0].tolist()
            if _audio_identity(path) != item['audio_identity']:
                raise ValueError(f'REDACTED_9180{path}')
            result = {**item['audio_identity'], 'text': transcript, 'reached_eos': any((token in eos_ids for token in tokens))}
            results.append(result)
            total_seconds += duration
            payload['total_audio_seconds'] = round(total_seconds, 3)
            payload['inference_seconds'] = round(time.perf_counter() - inference_started, 3)
            payload['runtime']['model_compute_seconds'] = round(time.perf_counter() - started, 3)
            if args.output:
                _save_output(args.output, payload)
            if 'result_path' in item:
                _save_output(Path(item['result_path']), {'schema_version': 1, 'input_identity': item['input_identity'], **{key: payload[key] for key in ('model', 'revision', 'model_dir', 'keywords', 'prompt', 'robust_decode')}, 'runtime': payload['runtime'], 'result': result, 'raw_output': str(args.output.resolve()), 'raw_result_index': position - 1})
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if not all((item['reached_eos'] and item['text'].strip() for item in results)):
        raise SystemExit('REDACTED_9181')
if __name__ == '__main__':
    main()
