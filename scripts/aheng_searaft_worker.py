from __future__ import annotations
import json
import math
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
import cv2
import numpy as np
import torch
import torchvision.models
from safetensors.torch import load_file
ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / 'REDACTED_4684' / 'vendor' / 'REDACTED_4685'
WEIGHT = ROOT / 'REDACTED_4684' / 'models' / 'REDACTED_4686'
sys.path.insert(0, str(VENDOR / 'core'))
sys.path.insert(0, str(VENDOR))
from config.parser import json_to_args
from raft import RAFT

def load_model(device):
    args = json_to_args(VENDOR / 'REDACTED_4687')
    original = torchvision.models.resnet34
    with patch('torchvision.models.resnet34', side_effect=lambda **kw: original(weights=None)):
        model = RAFT(args)
    weights = load_file(str(WEIGHT))
    missing, unexpected = model.load_state_dict(weights, strict=False)
    if unexpected or any(('REDACTED_4688' not in key or key.replace('REDACTED_4688', 'REDACTED_4689') not in weights for key in missing)):
        raise RuntimeError('REDACTED_4690')
    return (model.eval().to(device), args)

def analyze(model, args, device, row):
    source = Path(row['source']).resolve()
    start, end = (int(row['start_us']), int(row['end_us']))
    end = min(end, start + 2000000)
    raw = subprocess.run(['ffmpeg', 'REDACTED_998', 'error', 'REDACTED_1013', f'{start / 1000000.0:.6f}', 'REDACTED_1015', str(source), 'REDACTED_1056', f'{(end - start) / 1000000.0:.6f}', 'REDACTED_1016', 'REDACTED_1017', 'REDACTED_4691', 'REDACTED_2405', 'rgb24', 'REDACTED_1068', 'rawvideo', 'REDACTED_2406'], capture_output=True, check=True, timeout=30).stdout
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 288, 160, 3)
    if len(frames) < 3:
        return {'status': 'uncertain', 'reason': 'insufficient_frames', 'source_interval_us': [start, end]}
    samples = []
    with torch.inference_mode():
        for i in range(len(frames) - 1):
            left = torch.from_numpy(frames[i].copy()).permute(2, 0, 1)[None].float().to(device)
            right = torch.from_numpy(frames[i + 1].copy()).permute(2, 0, 1)[None].float().to(device)
            flow = model(left, right, iters=args.iters, test_mode=True)['flow'][-1]
            field = flow[0].permute(1, 2, 0).cpu().numpy()
            points = np.mgrid[8:288:16, 8:160:16].transpose(1, 2, 0).reshape(-1, 2)
            xy = points[:, ::-1].astype(np.float32)
            vectors = field[points[:, 0], points[:, 1]]
            matrix, inliers = cv2.estimateAffinePartial2D(xy, xy + vectors, method=cv2.RANSAC, ransacReprojThreshold=2.5)
            fraction = float(inliers.mean()) if matrix is not None and inliers is not None else 0.0
            magnitude = np.linalg.norm(vectors, axis=1)
            samples.append({'estimated_source_time_us': start + i * 250000, 'image_flow_median_px': round(float(np.median(magnitude)), 3), 'image_flow_p90_px': round(float(np.quantile(magnitude, 0.9)), 3), 'global_affine_inlier_fraction': round(fraction, 4)})
    return {'status': 'measured', 'method': 'REDACTED_4685', 'source_interval_us': [start, end], 'sample_fps': 4, 'samples': samples, 'interpretation': 'REDACTED_4692'}

def main():
    request = json.load(sys.stdin)
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    model, args = load_model(device)
    results = [analyze(model, args, device, row) for row in request['intervals']]
    print(json.dumps({'device': device, 'results': results}, ensure_ascii=False))
if __name__ == '__main__':
    main()
