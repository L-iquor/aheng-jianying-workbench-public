from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path
import librosa
import numpy as np
import soundfile as sf
import torch
from scipy.ndimage import median_filter
from scipy.signal import resample_poly
from transformers import AutoModel, AutoProcessor
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AUDIO = ROOT / 'training' / 'REDACTED_1' / 'xiaomu_tebieku' / 'REDACTED_2' / 'others' / 'REDACTED_3'
DEFAULT_EVENTS = ROOT / 'training' / 'REDACTED_4' / 'REDACTED_5'
DEFAULT_OUTPUT = ROOT / 'QA' / 'REDACTED_6' / 'REDACTED_7' / 'sfx-zero-shot-evidence.json'
DEFAULT_MODEL = 'REDACTED_8'
DEFAULT_EMBEDDINGS = ROOT / 'training' / 'REDACTED_4' / 'REDACTED_9' / 'xiaomu_tebieku'
CANDIDATE_LABELS = {'transition_whoosh': 'REDACTED_10', 'impact_hit': 'REDACTED_11', 'pop': 'REDACTED_12', 'money': 'REDACTED_13', 'ding_chime': 'REDACTED_14', 'riser_zoom': 'REDACTED_15', 'camera_shutter': 'REDACTED_16', 'food_sizzle': 'REDACTED_17', 'water': 'REDACTED_18', 'laughter': 'REDACTED_19', 'speech': 'REDACTED_20', 'music_only': 'REDACTED_21'}
LIBRARY_LABELS = {**CANDIDATE_LABELS, 'finger_snap': 'REDACTED_23', 'hand_clap': 'REDACTED_24', 'cartoon_boing': 'REDACTED_25', 'slide_whistle': 'REDACTED_26', 'drum_hit': 'REDACTED_27', 'electronic_beep': 'REDACTED_28', 'REDACTED_22': 'REDACTED_29', 'applause': 'REDACTED_30'}

def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines() if line.strip()]

def extract_centered(audio: np.ndarray, sample_rate: int, center_s: float, duration_s: float) -> np.ndarray:
    length = max(1, round(duration_s * sample_rate))
    start = max(0, round((center_s - duration_s / 2) * sample_rate))
    end = min(len(audio), start + length)
    clip = audio[start:end]
    if len(clip) < length:
        clip = np.pad(clip, (0, length - len(clip)))
    return clip.astype(np.float32, copy=False)

def _transient_block(audio: np.ndarray, sample_rate: int) -> np.ndarray:
    stft = librosa.stft(audio, n_fft=2048, hop_length=512, win_length=2048)
    magnitude = np.abs(stft)
    background = median_filter(magnitude, size=(1, 61), mode='nearest')
    residual_magnitude = np.maximum(magnitude - 1.2 * background, 0.0)
    residual = librosa.istft(residual_magnitude * np.exp(1j * np.angle(stft)), hop_length=512, win_length=2048, length=len(audio))
    return residual

def transient_residual(audio: np.ndarray, sample_rate: int) -> np.ndarray:
    step, context = (256 * 512, 36 * 512)
    if len(audio) <= step:
        residual = _transient_block(audio, sample_rate)
    else:
        residual = np.empty_like(audio)
        for start in range(0, len(audio), step):
            stop = min(len(audio), start + step)
            left = max(0, start - context)
            right = min(len(audio), stop + context)
            block = _transient_block(audio[left:right], sample_rate)
            residual[start:stop] = block[start - left:stop - left]
    peak = float(np.max(np.abs(residual)))
    if peak > 0:
        residual = residual / peak * min(float(np.max(np.abs(audio))), 0.95)
    return residual.astype(np.float32, copy=False)

def resample(audio: np.ndarray, source_rate: int, target_rate: int) -> np.ndarray:
    if source_rate == target_rate:
        return audio
    divisor = math.gcd(source_rate, target_rate)
    return resample_poly(audio, target_rate // divisor, source_rate // divisor).astype(np.float32)

def score_audio(model: AutoModel, processor: AutoProcessor, audio: np.ndarray, sampling_rate: int, text_inputs: list[str], labels: dict | None=None) -> tuple[list[dict], np.ndarray]:
    inputs = processor(text=text_inputs, audio=[audio], sampling_rate=sampling_rate, return_tensors='pt', padding=True)
    with torch.inference_mode():
        outputs = model(**inputs)
        logits = outputs.logits_per_audio[0]
        probabilities = torch.softmax(logits, dim=-1)
    values, indices = torch.sort(probabilities, descending=True)
    keys = list(CANDIDATE_LABELS if labels is None else labels)
    scores = [{'class': keys[int(index)], 'score': round(float(score), 6)} for score, index in zip(values, indices)]
    return (scores, outputs.audio_embeds[0].detach().cpu().numpy().astype(np.float32))

def classify_material_catalog(path: Path, model_name: str, asset_ids: list[str] | None=None) -> dict:
    original = path.read_bytes()
    catalog = json.loads(original)
    sounds = catalog['sound_effects']
    wanted = list(sounds) if asset_ids is None else asset_ids
    jobs = []
    for asset_id in wanted:
        row = sounds[asset_id]
        source = Path(row['path'])
        stat = source.stat()
        identity = {'path': str(source.resolve()), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'source_start_us': int(row.get('source_start_us', 0)), 'duration_us': int(row['duration_us']), 'model': model_name, 'labels': LIBRARY_LABELS, 'contract': 2}
        if row.get('waveform_observation', {}).get('input_identity') == identity and all((window.get('audio_embedding') for window in row['waveform_observation'].get('windows', []))) and row['waveform_observation'].get('windows'):
            continue
        jobs.append((asset_id, row, identity))
    if not jobs:
        return {'analyzed': 0, 'reused': len(wanted), 'catalog': str(path)}
    processor = AutoProcessor.from_pretrained(model_name, local_files_only=True)
    model = AutoModel.from_pretrained(model_name, local_files_only=True).eval()
    target_rate = int(processor.feature_extractor.sampling_rate)
    for asset_id, row, identity in jobs:
        stereo, rate = sf.read(row['path'], dtype='float32', always_2d=True)
        start = round(identity['source_start_us'] * rate / 1000000.0)
        end = min(len(stereo), round((identity['source_start_us'] + identity['duration_us']) * rate / 1000000.0))
        if start < 0 or end <= start:
            raise ValueError('REDACTED_31' + asset_id)
        selected = stereo[start:end].mean(axis=1)
        waveform = resample(selected, rate, target_rate)
        windows = []
        for left in range(0, len(waveform), target_rate * 10):
            chunk = waveform[left:left + target_rate * 10]
            scores, embedding = score_audio(model, processor, chunk, target_rate, list(LIBRARY_LABELS.values()), labels=LIBRARY_LABELS)
            windows.append({'source_start_us': round(start / rate * 1000000.0 + left / target_rate * 1000000.0), 'source_end_us': round(min(end / rate, start / rate + (left + len(chunk)) / target_rate) * 1000000.0), 'candidates': scores[:5], 'audio_embedding': embedding.tolist()})
        row['waveform_observation'] = {'input_identity': identity, 'source_sha256': hashlib.sha256(Path(row['path']).read_bytes()).hexdigest(), 'analyzed_duration_us': round(len(selected) / rate * 1000000.0), 'rms_dbfs': round(float(20 * np.log10(max(1e-12, np.sqrt(np.mean(selected ** 2))))), 3), 'peak': round(float(np.max(np.abs(selected))), 6), 'windows': windows, 'actual_listening': False, 'limitation': 'REDACTED_32'}
        print(json.dumps({'asset_id': asset_id, 'windows': len(windows), 'top_candidates': windows[0]['candidates'][:2]}, ensure_ascii=False), flush=True)
    fd, temporary = tempfile.mkstemp(prefix='REDACTED_33', suffix='REDACTED_34', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            json.dump(catalog, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
        if path.read_bytes() != original:
            raise ValueError('REDACTED_35')
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return {'analyzed': len(jobs), 'reused': len(wanted) - len(jobs), 'catalog': str(path)}

def retrieve_audio_materials(embedding, catalog, model_name, limit=3):
    query = np.asarray(embedding, dtype=np.float32)
    if query.ndim != 1 or not np.isfinite(query).all() or np.linalg.norm(query) == 0:
        raise ValueError('REDACTED_36')
    ranked = []
    for row in catalog.get('sound_effects', {}).values():
        observation = row.get('waveform_observation', {})
        identity = observation.get('input_identity', {})
        if identity.get('model') != model_name or row.get('media_role') == 'reaction_original_audio':
            continue
        path = Path(row['path'])
        if not path.is_file():
            continue
        stat = path.stat()
        if stat.st_size != identity.get('bytes') or stat.st_mtime_ns != identity.get('modified_ns') or row.get('source_start_us', 0) != identity.get('source_start_us') or (row['duration_us'] != identity.get('duration_us')):
            continue
        scores = []
        for window in observation.get('windows', []):
            candidate = np.asarray(window.get('audio_embedding', []), dtype=np.float32)
            if candidate.shape != query.shape or not np.isfinite(candidate).all() or np.linalg.norm(candidate) == 0:
                continue
            score = float(np.dot(query, candidate) / (np.linalg.norm(query) * np.linalg.norm(candidate)))
            scores.append((score, window))
        if scores:
            score, window = max(scores, key=lambda pair: pair[0])
            ranked.append({'material_id': row['material_id'], 'cosine_similarity': score, 'path': str(path), 'source_start_us': window['source_start_us'], 'source_end_us': window['source_end_us'], 'candidate_identity': [observation.get('source_sha256'), identity['source_start_us'], identity['duration_us']]})
    result, seen = ([], set())
    for row in sorted(ranked, key=lambda item: item['cosine_similarity'], reverse=True):
        key = tuple(row['candidate_identity'])
        if key not in seen:
            result.append(row)
            seen.add(key)
        if len(result) >= limit:
            break
    return result

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('REDACTED_37', type=Path, default=DEFAULT_AUDIO)
    parser.add_argument('REDACTED_38', type=Path, default=DEFAULT_EVENTS)
    parser.add_argument('REDACTED_39', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('REDACTED_40', default=DEFAULT_MODEL)
    parser.add_argument('REDACTED_41', type=Path, default=DEFAULT_EMBEDDINGS)
    parser.add_argument('REDACTED_42', type=Path, default=DEFAULT_EVENTS)
    parser.add_argument('REDACTED_43', type=float, default=1.5)
    parser.add_argument('REDACTED_44')
    parser.add_argument('REDACTED_45', type=Path, help='REDACTED_46')
    parser.add_argument('REDACTED_47', action='append', help='REDACTED_48')
    parser.add_argument('REDACTED_49', type=Path, help='REDACTED_50')
    parser.add_argument('REDACTED_51', type=Path, help='REDACTED_52')
    parser.add_argument('REDACTED_53', action='store_true', help='REDACTED_54')
    parser.add_argument('REDACTED_55', default='cpu', choices=['cpu', 'cuda'])
    args = parser.parse_args()
    if args.match_catalog:
        catalog = json.loads(args.match_catalog.read_text(encoding='utf-8-sig'))
        rows = []
        processor = model = None
        for event in load_jsonl(args.events):
            if args.encode_event_clips:
                source = Path(event.get('audio_target_clip') or event['review_clip'])
                source = source if source.is_absolute() else ROOT / source
                source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
                cache_key = hashlib.sha256((source_hash + args.model).encode()).hexdigest()
                path = args.embeddings_dir / (cache_key + 'REDACTED_56')
                if not path.is_file():
                    if model is None:
                        processor = AutoProcessor.from_pretrained(args.model, local_files_only=True)
                        model = AutoModel.from_pretrained(args.model, local_files_only=True).eval().to(args.device)
                    audio, rate = sf.read(source, dtype='float32', always_2d=True)
                    if not 0 < len(audio) / rate <= 10:
                        raise ValueError('REDACTED_57')
                    waveform = resample(audio.mean(axis=1), rate, processor.feature_extractor.sampling_rate)
                    inputs = processor.feature_extractor(waveform, sampling_rate=processor.feature_extractor.sampling_rate, return_tensors='pt').to(args.device)
                    with torch.inference_mode():
                        encoded = model.get_audio_features(**inputs)
                    vector = encoded.pooler_output[0].detach().cpu().numpy()
                    path.parent.mkdir(parents=True, exist_ok=True)
                    np.save(path, vector)
                event = {**event, 'retrieval_audio_identity': {'path': str(source.resolve()), 'sha256': source_hash}, 'retrieval_audio_embedding': str(path.resolve())}
            else:
                path = Path(event['audio_embedding'])
                path = path if path.is_absolute() else ROOT / path
            candidates = retrieve_audio_materials(np.load(path, allow_pickle=False), catalog, args.model)
            if len(rows) % 50 == 0:
                print(json.dumps({'retrieved_events': len(rows), 'sample_id': event.get('sample_id')}), flush=True)
            rows.append({**event, 'audio_material_candidates': candidates, 'retrieval_model': args.model, 'retrieval_status': 'similarity_candidates_for_contextual_review'})
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf-8')
        print(json.dumps({'events': len(rows), 'output': str(args.output)}))
        return 0
    if args.material_catalog:
        print(json.dumps(classify_material_catalog(args.material_catalog, args.model, args.asset_id), ensure_ascii=False))
        return 0
    processor = AutoProcessor.from_pretrained(args.model, local_files_only=True)
    model = AutoModel.from_pretrained(args.model, local_files_only=True)
    jobs = json.loads(args.batch_input.read_text(encoding='utf-8-sig')) if args.batch_input else [None]
    for job in jobs:
        current = argparse.Namespace(**vars(args))
        if job is not None:
            for key in ('audio', 'events', 'output', 'events_output', 'embeddings_dir'):
                setattr(current, key, Path(job[key]))
            current.sample_id = job['sample_id']
        classify_file(current, processor, model)
    return 0

def classify_file(args, processor, model) -> int:
    stereo, source_rate = sf.read(args.audio, dtype='float32', always_2d=True)
    mono = stereo.mean(axis=1)
    del stereo
    residual = transient_residual(mono, source_rate)
    events = load_jsonl(args.events)
    target_rate = int(processor.feature_extractor.sampling_rate)
    text_inputs = list(CANDIDATE_LABELS.values())
    results = []
    enriched_events = []
    args.embeddings_dir.mkdir(parents=True, exist_ok=True)
    for event in events:
        center = float(event['time_seconds'])
        raw_clip = resample(extract_centered(mono, source_rate, center, args.window_seconds), source_rate, target_rate)
        residual_clip = resample(extract_centered(residual, source_rate, center, args.window_seconds), source_rate, target_rate)
        raw_scores, raw_embedding = score_audio(model, processor, raw_clip, target_rate, text_inputs)
        residual_scores, _ = score_audio(model, processor, residual_clip, target_rate, text_inputs)
        top_non_music = next((row for row in residual_scores if row['class'] != 'music_only'))
        music_score = next((row['score'] for row in residual_scores if row['class'] == 'music_only'))
        decision = 'independent_effect_candidate' if top_non_music['score'] >= music_score + 0.08 else 'music_accent_or_unresolved'
        embedding_path = args.embeddings_dir / f"{event['event_id']}REDACTED_56"
        np.save(embedding_path, raw_embedding)
        result = {'event_id': event['event_id'], 'time_seconds': center, 'decision': decision, 'raw_top5': raw_scores[:5], 'residual_top5': residual_scores[:5], 'candidate_identity': top_non_music['class'] if decision == 'independent_effect_candidate' else None, 'identity_status': 'machine_candidate_not_listening_verified', 'review_clip': event.get('review_clip'), 'raw_rms_dbfs': round(float(20 * np.log10(max(1e-12, np.sqrt(np.mean(raw_clip ** 2))))), 3), 'raw_peak': round(float(np.max(np.abs(raw_clip))), 6)}
        results.append(result)
        enriched_events.append({**event, 'audio_target_clip': event['review_clip'], 'audio_embedding': embedding_path.resolve().relative_to(ROOT).as_posix() if embedding_path.resolve().is_relative_to(ROOT) else embedding_path.resolve().as_posix(), 'zero_shot_identity_candidates': raw_scores[:5], 'semantic_identity_status': 'machine_candidate_not_listening_verified'})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = {'sample_id': args.sample_id or (events[0]['sample_id'] if events else None), 'input_audio': {'path': str(args.audio.resolve()), 'sha256': hashlib.sha256(args.audio.read_bytes()).hexdigest()}, 'model': args.model, 'candidate_labels': CANDIDATE_LABELS, 'window_seconds': args.window_seconds, 'background_suppression': 'REDACTED_58', 'events': results, 'training_boundary': 'REDACTED_59'}
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    args.events_output.write_text(''.join((json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n' for row in enriched_events)), encoding='utf-8')
    print(json.dumps({'output': str(args.output), 'events_output': str(args.events_output), 'embeddings_dir': str(args.embeddings_dir), 'events': len(results), 'independent_effect_candidates': sum((row['decision'] == 'independent_effect_candidate' for row in results))}, ensure_ascii=False))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
