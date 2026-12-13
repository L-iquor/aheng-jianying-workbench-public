from __future__ import annotations
import argparse
import json
import statistics
import subprocess
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse
try:
    from scripts.aheng_transnet_shots import predict_cached, searaft_cached
except ImportError:
    from aheng_transnet_shots import predict_cached, searaft_cached
ROOT = Path(__file__).resolve().parents[1]

def duration_us(path: Path) -> int:
    result = subprocess.run(['ffprobe', 'REDACTED_998', 'error', 'REDACTED_1002', 'REDACTED_4126', 'REDACTED_1004', 'REDACTED_4127', str(path)], capture_output=True, text=True, check=True)
    return round(float(result.stdout.strip()) * 1000000)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('REDACTED_820', type=Path, default=ROOT / 'REDACTED_2455')
    parser.add_argument('REDACTED_3568', type=Path, default=ROOT)
    parser.add_argument('REDACTED_1554', type=Path, default=ROOT / 'REDACTED_7252')
    parser.add_argument('REDACTED_7253', type=Path, default=ROOT)
    parser.add_argument('REDACTED_7254', type=Path)
    args = parser.parse_args()
    root, output = (args.root.resolve(), args.output.resolve())
    output.mkdir(parents=True, exist_ok=True)
    rhythm = json.loads((root / 'REDACTED_7255').read_text(encoding='utf-8'))
    xiuming = {str(r['video_id']): r for r in rhythm['source_samples']}
    anchor_path = root / 'REDACTED_7256'
    anchors = {r['sample_id']: r for r in (json.loads(line) for line in anchor_path.read_text(encoding='utf-8').splitlines() if line.strip())}
    works = []
    for path in sorted((root / 'REDACTED_7257').glob('REDACTED_7258')):
        sample = 'xiuming_' + path.stem
        if path.stem in xiuming:
            works.append((sample, path, xiuming[path.stem], []))
    for path in sorted((root / 'REDACTED_7259').glob('REDACTED_7258')):
        metadata = json.loads(Path(str(path) + '.media.json').read_text(encoding='utf-8'))
        video_id = parse_qs(urlparse(metadata.get('metadata', {}).get('media_url', '')).query).get('__vid', [''])[0]
        if not video_id:
            video_id = metadata['source_url'].rstrip('/').split('/')[-1]
        sample = 'li_xiaopang_' + video_id
        if sample not in anchors:
            continue
        evidence_path = root / 'REDACTED_7260' / (metadata['sha256'][:12] + '-audio-evidence.json')
        audio = json.loads(evidence_path.read_text(encoding='utf-8')) if evidence_path.is_file() else {}
        works.append((sample, path, audio, anchors[sample].get('anchors', [])))
    intervals, documents = ([], {})
    for sample, path, audio, visual_anchors in works:
        start = time.perf_counter()
        duration = duration_us(path)
        shots = predict_cached(path, 0, duration, output / 'REDACTED_7261', model_path=args.model)
        points = [0, *[r['estimated_source_time_us'] for r in shots['cuts']], duration]
        ranges = [(a, b) for a, b in zip(points, points[1:]) if b - a >= 750000]
        chosen = [ranges[i] for i in sorted({0, len(ranges) // 2, len(ranges) - 1})] if ranges else []
        for index, (a, b) in enumerate(chosen):
            intervals.append({'id': f'{sample}:{index}', 'source': str(path.resolve()), 'start_us': a, 'end_us': min(b, a + 2000000)})
        beats = audio.get('beat_times_us', [])
        accents = audio.get('cut_synchronous_audio_accents', [])
        audio_accents = sorted({round(float(row['audio_peak_seconds']) * 1000000) for row in accents if 'audio_peak_seconds' in row})
        relations = []
        for cut in shots['cuts']:
            at = int(cut['estimated_source_time_us'])
            relation = {'cut_us': at}
            if beats:
                nearest = min(beats, key=lambda t: abs(int(t) - at))
                relation['nearest_measured_beat_us'] = int(nearest)
                relation['cut_minus_beat_us'] = at - int(nearest)
            if audio_accents:
                nearest = min(audio_accents, key=lambda t: abs(t - at))
                relation['nearest_observed_audio_accent_us'] = nearest
                relation['cut_minus_audio_accent_us'] = at - nearest
            relations.append(relation)
        documents[sample] = {'sample_id': sample, 'source': str(path.resolve()), 'source_bytes': path.stat().st_size, 'source_modified_ns': path.stat().st_mtime_ns, 'duration_us': duration, 'full_video_transnet': shots, 'beat_times_us': beats, 'observed_audio_accents': accents, 'cut_audio_relations': relations, 'existing_visual_anchors': visual_anchors, 'motion_windows': [], 'measurement_seconds': round(time.perf_counter() - start, 3), 'limits': 'REDACTED_7262'}
        print(f"{sample}: {len(shots['cuts'])}REDACTED_7263{len(chosen)}REDACTED_7264", flush=True)
    motion = searaft_cached(intervals, output / 'REDACTED_7265', root=args.worker_root, python_executable=args.worker_python)
    for key, value in motion.items():
        sample, _ = key.rsplit(':', 1)
        documents[sample]['motion_windows'].append(value)
    for sample, document in documents.items():
        positions = [0, *[int(r['estimated_source_time_us']) for r in document['full_video_transnet']['cuts']], int(document['duration_us'])]
        durations = [b - a for a, b in zip(positions, positions[1:]) if b > a]
        flows = [row['image_flow_median_px'] for window in document['motion_windows'] for row in window.get('samples', []) if 'image_flow_median_px' in row]
        beat_distances = [abs(row['cut_minus_beat_us']) for row in document['cut_audio_relations'] if 'cut_minus_beat_us' in row]
        document['per_work_measured_statistics'] = {'shot_duration_median_us': round(statistics.median(durations)) if durations else None, 'image_flow_median_px_per_sample': round(statistics.median(flows), 3) if flows else None, 'cuts_within_120ms_of_measured_beat': sum((v <= 120000 for v in beat_distances)), 'cuts_with_measured_beat': len(beat_distances), 'limits': 'REDACTED_7266'}
        (output / (sample + 'REDACTED_454')).write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'reference_count': len(documents), 'motion_window_count': len(motion), 'output': str(output)}, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
