from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
from typing import Any
CLASSIFIER_SCHEMA_VERSION = 1
CLASSIFIER_IMPLEMENTATION_VERSION = 2
MODEL_NAME = 'REDACTED_6112'
MODEL_FILE = 'REDACTED_6113'
CONTENT_LABELS = ('REDACTED_3525', 'REDACTED_3526', 'REDACTED_3527', 'REDACTED_3528', 'REDACTED_3529', 'REDACTED_4801', 'REDACTED_4802', 'REDACTED_4716', 'REDACTED_6114')

def _workspace_root() -> Path:
    return Path(__file__).resolve().parents[1]

def visual_runtime_python() -> Path:
    configured = os.environ.get('AHENG_VISUAL_RUNTIME_PYTHON', '').strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return _workspace_root() / 'REDACTED_4684' / 'py312' / 'Scripts' / 'python.exe'

def visual_model_path() -> Path:
    configured = os.environ.get('AHENG_CHINESE_CLIP_MODEL', '').strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return _workspace_root() / 'REDACTED_4684' / 'models' / MODEL_FILE

def _source_payload(package_root: Path, material: dict[str, Any]) -> dict[str, Any]:
    relative = str(material.get('relative_path', '')).replace('\\', '/')
    source_path = package_root / Path(relative)
    frames_by_path = {str(row.get('path', '')): row for row in material.get('frame_sampling', {}).get('REDACTED_3494', []) if isinstance(row, dict) and str(row.get('path', '')).strip()}
    frames: list[dict[str, Any]] = []
    for frame_path in material.get('frames', []):
        path = Path(str(frame_path))
        if not path.is_file():
            continue
        record = frames_by_path.get(str(frame_path), {})
        frames.append({'path': str(path.resolve()), 'actual_at_us': int(record.get('actual_at_us', 0)), 'bytes': path.stat().st_size, 'modified_ns': path.stat().st_mtime_ns})
    return {'source_id': relative, 'path': str(source_path.resolve()), 'bytes': int(material.get('bytes', source_path.stat().st_size)), 'modified_ns': int(material.get('modified_ns', source_path.stat().st_mtime_ns)), 'duration_us': int(material.get('duration_us', 0)), 'source_time_range': material.get('source_time_range', {}), 'frames': frames, 'cached': material.get('visual_classification', {})}

def classify_indexed_materials(package_root: Path, materials: list[dict[str, Any]], *, timeout_seconds: float=1200.0, include_scene_ranges: bool=True) -> dict[str, Any]:
    runtime_python = visual_runtime_python()
    model_path = visual_model_path()
    if not runtime_python.is_file():
        raise RuntimeError(f'REDACTED_6115{runtime_python}')
    if not model_path.is_file():
        raise RuntimeError(f'REDACTED_6116{model_path}')
    request = {'schema_version': CLASSIFIER_SCHEMA_VERSION, 'implementation_version': CLASSIFIER_IMPLEMENTATION_VERSION, 'model_name': MODEL_NAME, 'model_path': str(model_path), 'include_scene_ranges': include_scene_ranges, 'sources': [_source_payload(package_root, material) for material in materials if isinstance(material, dict)]}
    completed = subprocess.run([runtime_python, str(Path(__file__).resolve()), 'REDACTED_6117'], input=json.dumps(request, ensure_ascii=False), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout_seconds, check=False)
    if completed.returncode:
        raise RuntimeError('REDACTED_6118' + (completed.stderr.strip() or completed.stdout.strip())[-2000:])
    marker = 'REDACTED_6119'
    line = next((row for row in reversed(completed.stdout.splitlines()) if row.startswith(marker)), '')
    if not line:
        raise RuntimeError('REDACTED_6120')
    result = json.loads(line[len(marker):])
    if result.get('schema_version') != CLASSIFIER_SCHEMA_VERSION:
        raise RuntimeError('REDACTED_6121')
    return result

def _scene_ranges(source: dict[str, Any]) -> list[dict[str, int]]:
    from scenedetect import AdaptiveDetector, detect
    rows = detect(source['path'], AdaptiveDetector(min_scene_len=1), show_progress=False)
    return [{'source_start_us': round(start.get_seconds() * 1000000), 'source_end_us': min(int(source['duration_us']), round(end.get_seconds() * 1000000)), 'source_start_frame': start.frame_num} for start, end in rows] or [{'source_start_us': 0, 'source_end_us': int(source['duration_us']), 'source_start_frame': 0}]

def _native_shot_ranges(source, detected):
    import av
    cut_times = sorted({row['source_start_us'] for row in detected if row['source_start_us'] > 0})
    duration = int(source['duration_us'])
    boundaries = [0]
    if cut_times:
        with av.open(source['path']) as container:
            stream = container.streams.video[0]
            origin = int(source.get('source_time_range', {}).get('start_us', 0))
            for frame in container.decode(stream):
                if frame.pts is None or frame.time_base is None:
                    raise RuntimeError('REDACTED_6122')
                at_us = round(frame.pts * frame.time_base * 1000000) - origin
                while cut_times and at_us >= cut_times[0]:
                    if 0 < at_us < duration:
                        boundaries.append(at_us)
                    cut_times.pop(0)
                if not cut_times:
                    break
        if cut_times:
            raise RuntimeError('REDACTED_6123')
    boundaries = sorted(set(boundaries + [duration]))
    return [{'source_start_us': start, 'source_end_us': end} for start, end in zip(boundaries, boundaries[1:]) if end > start]

def source_shot_ranges(video: Path, metadata: dict[str, Any]) -> dict[str, Any]:
    source = {'path': str(video.resolve()), 'duration_us': metadata['duration_us'], 'source_time_range': metadata['source_time_range']}
    completed = subprocess.run([str(visual_runtime_python()), str(Path(__file__).resolve()), 'REDACTED_6124'], input=json.dumps(source), capture_output=True, text=True, encoding='utf-8', timeout=1200, check=False)
    if completed.returncode:
        raise RuntimeError('REDACTED_6125' + completed.stderr[-1500:])
    stat = video.stat()
    return {'source_bytes': stat.st_size, 'source_modified_ns': stat.st_mtime_ns, 'scene_detector': 'REDACTED_6126', 'shot_ranges': _native_shot_ranges(source, json.loads(completed.stdout))}

def _cached_frame(source: dict[str, Any], frame: dict[str, Any]) -> dict[str, Any] | None:
    cached = source.get('cached', {})
    if not isinstance(cached, dict):
        return None
    if cached.get('implementation_version') != CLASSIFIER_IMPLEMENTATION_VERSION or cached.get('model_name') != MODEL_NAME or int(cached.get('source_bytes', -1)) != int(source['bytes']) or (int(cached.get('source_modified_ns', -1)) != int(source['modified_ns'])):
        return None
    for row in cached.get('frames', []):
        if not isinstance(row, dict):
            continue
        if str(row.get('path', '')) == frame['path'] and int(row.get('bytes', -1)) == int(frame['bytes']) and (int(row.get('modified_ns', -1)) == int(frame['modified_ns'])) and (str(row.get('content_class', '')) in CONTENT_LABELS) and isinstance(row.get('class_probabilities'), dict):
            return dict(row)
    return None

def _classify_worker(request: dict[str, Any]) -> dict[str, Any]:
    from PIL import Image
    import torch
    import cn_clip.clip as clip
    from cn_clip.clip import load_from_name
    sources = [row for row in request.get('sources', []) if isinstance(row, dict)]
    frames: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    for source in sources:
        for frame in source.get('frames', []):
            if not isinstance(frame, dict):
                continue
            cached = _cached_frame(source, frame)
            if cached is None:
                row = {**frame, 'source_id': source['source_id']}
                missing.append(row)
                frames.append(row)
            else:
                cached['source_id'] = source['source_id']
                frames.append(cached)
    if missing:
        device = 'cuda' if torch.cuda.is_available() else 'cpu'
        model, preprocess = load_from_name(MODEL_NAME, device=device, download_root=str(Path(request['model_path']).parent))
        model.eval()
        text = clip.tokenize(list(CONTENT_LABELS)).to(device)
        with torch.no_grad():
            text_features = model.encode_text(text)
            text_features /= text_features.norm(dim=-1, keepdim=True)
            for offset in range(0, len(missing), 16):
                batch_rows = missing[offset:offset + 16]
                images = torch.stack([preprocess(Image.open(row['path']).convert('RGB')) for row in batch_rows]).to(device)
                image_features = model.encode_image(images)
                image_features /= image_features.norm(dim=-1, keepdim=True)
                probabilities = (100.0 * image_features @ text_features.T).softmax(dim=-1)
                for row, scores in zip(batch_rows, probabilities.cpu().numpy(), strict=True):
                    best = int(scores.argmax())
                    row['content_class'] = CONTENT_LABELS[best]
                    row['content_class_probability'] = round(float(scores[best]), 6)
                    row['class_probabilities'] = {label: round(float(score), 6) for label, score in zip(CONTENT_LABELS, scores, strict=True)}
    by_source: dict[str, dict[str, Any]] = {}
    for source in sources:
        cleaned_frames = [{key: value for key, value in row.items() if key not in {'source_id', 'embedding_f16_b64', 'phash', 'duplicate_group_id', 'semantic_group_id'}} for row in frames if row['source_id'] == source['source_id']]
        cached = source.get('cached', {})
        scene_ranges = [] if not request.get('include_scene_ranges', True) else cached.get('shot_ranges', []) if isinstance(cached, dict) and int(cached.get('source_bytes', -1)) == int(source['bytes']) and (int(cached.get('source_modified_ns', -1)) == int(source['modified_ns'])) and isinstance(cached.get('shot_ranges'), list) else _scene_ranges(source)
        by_source[source['source_id']] = {'schema_version': CLASSIFIER_SCHEMA_VERSION, 'implementation_version': CLASSIFIER_IMPLEMENTATION_VERSION, 'model_name': MODEL_NAME, 'model_role': 'local_chinese_zero_shot_content_classification', 'scene_detector': 'REDACTED_6127', 'source_bytes': int(source['bytes']), 'source_modified_ns': int(source['modified_ns']), 'shot_ranges': scene_ranges, 'frames': cleaned_frames}
    return {'schema_version': CLASSIFIER_SCHEMA_VERSION, 'implementation_version': CLASSIFIER_IMPLEMENTATION_VERSION, 'model_name': MODEL_NAME, 'sources': by_source, 'frame_count': len(frames), 'new_classification_count': len(missing)}

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('REDACTED_6117', action='store_true')
    parser.add_argument('REDACTED_6124', action='store_true')
    args = parser.parse_args()
    request = json.loads(input())
    if args.scenes_stdin:
        print(json.dumps(_scene_ranges(request)))
    elif args.classify_stdin:
        result = _classify_worker(request)
        print('REDACTED_6119' + json.dumps(result, ensure_ascii=False))
    else:
        parser.error('REDACTED_6128')
if __name__ == '__main__':
    main()
