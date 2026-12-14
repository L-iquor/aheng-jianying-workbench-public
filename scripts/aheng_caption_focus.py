from pathlib import Path
import sys, json, hashlib, os
import numpy as np
MODEL = Path(__file__).resolve().parents[1] / 'REDACTED_1'

def identity():
    params = json.loads(MODEL.read_bytes())
    base = Path(params['vision'])
    shard = next(base.glob('REDACTED_2'))
    stat = shard.stat()
    return hashlib.sha256(MODEL.read_bytes() + Path(__file__).read_bytes() + (base / 'config.json').read_bytes() + str((stat.st_size, stat.st_mtime_ns)).encode()).hexdigest()

def observe(frames):
    import tempfile, subprocess
    if not frames:
        return []
    python = json.loads(MODEL.read_bytes())['runtime']
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        np.save(path / 'frames.npy', np.stack(frames))
        subprocess.run([python, 'REDACTED_3', 'REDACTED_4', 'REDACTED_5', 'faulthandler', 'REDACTED_5', 'utf8', str(Path(__file__).resolve()), str(path)], check=True, timeout=600, env=dict(os.environ, HF_HUB_OFFLINE='1'))
        maps = np.load(path / 'maps.npy', allow_pickle=False)
        if maps.shape != (len(frames), 24, 14) or maps.dtype != np.uint8:
            raise ValueError('REDACTED_6')
        return maps.tolist()

def select_line(samples, x, y, hx, hy, blocked, height):
    import cv2
    if not samples or hx + abs(x) > 0.96 or hy >= 1 / 3:
        return None
    rows = np.arange(128)
    centers = 1 - (rows + 0.5) / 64
    valid = abs(centers) + hy + 12 / height <= 1 / 3
    for u, v, du, dv in blocked:
        if abs(x - u) < hx + du:
            valid &= abs(centers - v) >= hy + dv + 12 / height
    if not valid.any():
        return None
    l = max(0, int(36 * (1 + x - hx)))
    r = min(72, int(np.ceil(36 * (1 + x + hx))))
    maps = np.asarray(samples, dtype=np.float32) / 255.0
    focus = 0.5 * maps.mean(0) + 0.5 * maps.max(0)
    band = cv2.resize(focus, (72, 128))[:, l:r].mean(1)
    risk = cv2.blur(band[:, None], (1, 2 * int(np.ceil(64 * hy)) + 1))[:, 0]
    cost = risk + 0.12 * abs(centers - y)
    idx = np.argmin(np.where(valid, cost, np.inf))
    old = int(np.clip(round(64 * (1 - y) - 0.5), 0, 127))
    if valid[old] and abs(y) + hy <= 1 / 3 and (risk[old] <= cost[idx] + 0.035):
        return y
    return float(centers[idx])
if __name__ == '__main__':
    import torch
    from transformers.models.qwen3_5.modeling_qwen3_5 import Qwen3_5VisionModel, Qwen3_5VisionConfig

    def load(base):
        config = Qwen3_5VisionConfig(**json.loads((base / 'config.json').read_bytes())['vision_config'])
        config._attn_implementation = 'sdpa'
        with torch.device('meta'):
            m = Qwen3_5VisionModel(config)
        with next(base.glob('REDACTED_2')).open('rb') as f:
            length = int.from_bytes(f.read(8), 'little')
            header = json.loads(f.read(length))
            w = {}
            for key, item in header.items():
                if key.startswith('REDACTED_7'):
                    start, end = item['data_offsets']
                    f.seek(8 + length + start)
                    dtype = {'BF16': torch.bfloat16, 'F32': torch.float32, 'F16': torch.float16}[item['dtype']]
                    w[key[13:]] = torch.frombuffer(bytearray(f.read(end - start)), dtype=dtype).reshape(item['shape'])
        m.load_state_dict(w, strict=True, assign=True)
        if m.rotary_pos_emb.inv_freq.is_meta:
            m.rotary_pos_emb = type(m.rotary_pos_emb)(config)
        return m.eval().cuda().half()

    @torch.inference_mode()
    def extract(m, raw):
        x = torch.tensor(raw, device='cuda', dtype=torch.float32).permute(0, 3, 1, 2) / 127.5 - 1
        x = torch.nn.functional.interpolate(x, (384, 224), mode='bilinear', align_corners=False)
        n = len(x)
        x = x.view(n, 3, 12, 2, 16, 7, 2, 16).permute(0, 2, 5, 3, 6, 1, 4, 7)
        x = x.unsqueeze(6).expand(-1, -1, -1, -1, -1, -1, 2, -1, -1).reshape(-1, 1536)
        saved = []
        handle = m.blocks[17].register_forward_hook(lambda _, args, y: saved.append(y))
        try:
            m(x.half(), torch.tensor([[1, 24, 14]] * n, device=x.device))
        finally:
            handle.remove()
        return torch.nn.functional.normalize(saved[0].reshape(n, 12, 7, 2, 2, 1024).permute(0, 1, 3, 2, 4, 5).reshape(n, 24, 14, 1024).float(), dim=-1).cpu().numpy()
    config = json.loads(MODEL.read_bytes())
    m = load(Path(config['vision']))
    path = Path(sys.argv[1])
    frames = np.load(path / 'frames.npy', allow_pickle=False, mmap_mode='r')
    scores = []
    for i in range(0, len(frames), 3):
        patches = extract(m, frames[i:i + 3])
        values = patches @ np.array(config['weight']) + config['bias']
        if not np.isfinite(values).all():
            raise ValueError('REDACTED_8')
        scores.append((values.clip(0, 1) * 255).round().astype('uint8'))
    np.save(path / 'maps.npy', np.concatenate(scores))
