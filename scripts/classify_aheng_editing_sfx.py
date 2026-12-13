from __future__ import annotations
import argparse
import json
from pathlib import Path
import numpy as np
import soundfile as sf
import torch
from scipy.signal import resample_poly
from transformers import AutoFeatureExtractor, AutoModelForAudioClassification
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AUDIO = ROOT / 'training' / 'REDACTED_6769' / 'xiaomu_tebieku' / 'REDACTED_7438' / 'others' / 'REDACTED_7439'
DEFAULT_EVIDENCE = ROOT / 'QA' / 'REDACTED_6766' / 'REDACTED_6756' / 'audio-evidence.json'
DEFAULT_OUTPUT = DEFAULT_EVIDENCE.with_name('REDACTED_7440')
DEFAULT_EVENTS_OUTPUT = ROOT / 'training' / 'REDACTED_1198' / 'REDACTED_6887'
DEFAULT_CLIPS_DIR = DEFAULT_EVIDENCE.parent / 'REDACTED_7441'
DEFAULT_MODEL = 'REDACTED_7442'

def unique_peak_events(document: dict) -> list[dict]:
    by_peak: dict[float, dict] = {}
    for event in document.get('cut_synchronous_audio_accents', []):
        peak = round(float(event['audio_peak_seconds']), 3)
        grouped = by_peak.setdefault(peak, {'audio_peak_seconds': peak, 'cut_seconds': [], 'evidence_class': event['evidence_class']})
        grouped['cut_seconds'].append(float(event['cut_seconds']))
    return list(by_peak.values())

def extract_window(audio: np.ndarray, sample_rate: int, center: float, seconds: float) -> np.ndarray:
    half = seconds / 2
    start = max(0, round((center - half) * sample_rate))
    end = min(len(audio), round((center + half) * sample_rate))
    window = audio[start:end]
    required = round(seconds * sample_rate)
    if len(window) < required:
        window = np.pad(window, (0, required - len(window)))
    return window.astype(np.float32, copy=False)

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('REDACTED_2661', type=Path, default=DEFAULT_AUDIO)
    parser.add_argument('REDACTED_7443', type=Path, default=DEFAULT_EVIDENCE)
    parser.add_argument('REDACTED_820', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('REDACTED_2663', type=Path, default=DEFAULT_EVENTS_OUTPUT)
    parser.add_argument('REDACTED_7444', type=Path, default=DEFAULT_CLIPS_DIR)
    parser.add_argument('REDACTED_2666', default='REDACTED_6756')
    parser.add_argument('REDACTED_7445', default='xiaomu_tebieku')
    parser.add_argument('REDACTED_1554', default=DEFAULT_MODEL)
    parser.add_argument('REDACTED_7446', type=float, default=2.0)
    parser.add_argument('REDACTED_7447', type=int, default=8)
    args = parser.parse_args()
    document = json.loads(args.evidence.read_text(encoding='utf-8-sig'))
    audio, sample_rate = sf.read(args.audio, dtype='float32', always_2d=True)
    mono = audio.mean(axis=1)
    extractor = AutoFeatureExtractor.from_pretrained(args.model)
    model = AutoModelForAudioClassification.from_pretrained(args.model)
    model.eval()
    target_rate = int(extractor.sampling_rate)
    if sample_rate != target_rate:
        mono = resample_poly(mono, target_rate, sample_rate).astype(np.float32)
        sample_rate = target_rate
    rows = []
    args.clips_dir.mkdir(parents=True, exist_ok=True)
    for event_index, event in enumerate(unique_peak_events(document), start=1):
        window = extract_window(mono, sample_rate, event['audio_peak_seconds'], args.window_seconds)
        clip_path = args.clips_dir / f"{event_index:02d}_{event['audio_peak_seconds']:.3f}s.wav"
        sf.write(clip_path, window, sample_rate, subtype='PCM_16')
        inputs = extractor(window, sampling_rate=sample_rate, return_tensors='pt')
        with torch.inference_mode():
            logits = model(**inputs).logits[0]
            scores = torch.softmax(logits, dim=-1)
        values, indices = torch.topk(scores, k=min(args.top_k, scores.numel()))
        event['machine_candidates'] = [{'label': model.config.id2label[int(index)], 'score': round(float(score), 6)} for score, index in zip(values, indices)]
        event['semantic_identity_status'] = 'machine_candidate_not_listening_verified'
        event['review_clip'] = str(clip_path.resolve().relative_to(ROOT)).replace('\\', '/')
        rows.append(event)
    result = {'source_audio': str(args.audio), 'source_evidence': str(args.evidence), 'model': args.model, 'window_seconds': args.window_seconds, 'events': rows, 'training_boundary': 'REDACTED_7448'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    aligned_rows = [{'sample_id': args.sample_id, 'creator_id': args.creator_id, 'event_id': f'audio_accent_{index:04d}', 'time_seconds': row['audio_peak_seconds'], 'cut_seconds': row['cut_seconds'], 'audio_event_class': 'cut_synchronous_broadband_audio_accent', 'placement_training_status': 'measured', 'semantic_identity_status': row['semantic_identity_status'], 'machine_candidates': row['machine_candidates'], 'source_audio': str(args.audio.resolve().relative_to(ROOT)).replace('\\', '/'), 'review_clip': row['review_clip']} for index, row in enumerate(rows, start=1)]
    args.events_output.parent.mkdir(parents=True, exist_ok=True)
    args.events_output.write_text(''.join((json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n' for row in aligned_rows)), encoding='utf-8')
    print(json.dumps({'output': str(args.output), 'events_output': str(args.events_output), 'events': len(rows)}, ensure_ascii=False))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
