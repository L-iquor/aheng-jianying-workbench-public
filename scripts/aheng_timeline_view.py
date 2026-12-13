from __future__ import annotations
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

def extract_frames(video: Path, start: float, end: float, n: int, dest_dir: Path) -> list[Path]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    if n < 1:
        n = 1
    if n == 1:
        times = [(start + end) / 2.0]
    else:
        step = (end - start) / (n - 1)
        times = [start + i * step for i in range(n)]
    paths: list[Path] = []
    for i, t in enumerate(times):
        out = dest_dir / f'f_{i:03d}REDACTED_2633'
        cmd = ['ffmpeg', 'REDACTED_1021', 'REDACTED_1013', f'{t:.3f}', 'REDACTED_1015', str(video), 'REDACTED_1020', '1', 'REDACTED_2626', '4', 'REDACTED_1017', 'REDACTED_5795', str(out)]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        paths.append(out)
    return paths

def compute_envelope(video: Path, start: float, end: float, samples: int=2000) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix='REDACTED_558', delete=False) as f:
        wav = Path(f.name)
    try:
        cmd = ['ffmpeg', 'REDACTED_1021', 'REDACTED_1013', f'{start:.3f}', 'REDACTED_1015', str(video), 'REDACTED_1056', f'{end - start:.3f}', 'REDACTED_1071', 'REDACTED_1072', '1', 'REDACTED_1064', '16000', 'REDACTED_1063', 'pcm_s16le', str(wav)]
        r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if r.returncode != 0 or not wav.exists() or wav.stat().st_size == 0:
            raise RuntimeError('REDACTED_5796')
        import wave
        with wave.open(str(wav), 'rb') as w:
            frames = w.readframes(w.getnframes())
        pcm = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
        if pcm.size == 0:
            raise RuntimeError('REDACTED_5797')
        n = pcm.size
        window = max(1, n // samples)
        usable = n // window * window
        reshaped = pcm[:usable].reshape(-1, window)
        env = np.sqrt(np.mean(reshaped ** 2, axis=1))
        if env.size < samples:
            env = np.pad(env, (0, samples - env.size))
        elif env.size > samples:
            env = env[:samples]
        if env.max() > 0:
            env = env / env.max()
        return env
    finally:
        wav.unlink(missing_ok=True)

def words_in_range(transcript_path: Path, start: float, end: float) -> list[dict]:
    if not transcript_path.exists():
        return []
    data = json.loads(transcript_path.read_text(encoding='utf-8-sig'))
    out: list[dict] = []
    for w in data.get('words', []):
        t = w.get('type', 'word')
        ws = w.get('start')
        we = w.get('end')
        if ws is None or we is None:
            continue
        if we <= start or ws >= end:
            continue
        out.append(w)
    return out

def find_silences(words: list[dict], start: float, end: float, threshold: float=0.4) -> list[tuple[float, float]]:
    gaps: list[tuple[float, float]] = []
    prev_end = start
    for w in words:
        if w.get('type') == 'spacing':
            continue
        ws = max(start, w.get('start', start))
        if ws - prev_end >= threshold:
            gaps.append((prev_end, ws))
        prev_end = max(prev_end, w.get('end', ws))
    if end - prev_end >= threshold:
        gaps.append((prev_end, end))
    return gaps
FONT_CANDIDATES = ['REDACTED_1032', 'REDACTED_1034', 'REDACTED_5798', 'REDACTED_5799', 'REDACTED_5800', 'REDACTED_5801', 'REDACTED_5802']

def load_font(size: int) -> ImageFont.ImageFont:
    for fp in FONT_CANDIDATES:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return ImageFont.load_default()
BG = (18, 18, 22)
FG = (235, 235, 235)
DIM = (110, 110, 120)
ACCENT = (255, 140, 60)
SILENCE = (50, 80, 120, 120)
WAVE = (140, 180, 255)

def render_timeline(video: Path, start: float, end: float, out_path: Path, n_frames: int, transcript: Path | None) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        print(f'REDACTED_5803{n_frames}REDACTED_5804{start:.2f}REDACTED_5805{end:.2f}s')
        frame_paths = extract_frames(video, start, end, n_frames, tmp_dir)
        canvas_width = 1920
        frame_h = 180
        filmstrip_y = 50
        filmstrip_h = frame_h
        wave_y = filmstrip_y + filmstrip_h + 20
        wave_h = 220
        label_y = wave_y + wave_h + 10
        canvas_height = label_y + 60
        imgs: list[Image.Image] = []
        for fp in frame_paths:
            img = Image.open(fp).convert('RGB')
            aspect = img.width / img.height
            new_w = int(frame_h * aspect)
            imgs.append(img.resize((new_w, frame_h), Image.LANCZOS))
        total_frame_w = sum((img.width for img in imgs)) + (len(imgs) - 1) * 4
        content_w = max(1400, total_frame_w)
        canvas_width = max(canvas_width, content_w + 100)
        canvas = Image.new('RGB', (canvas_width, canvas_height), BG)
        draw = ImageDraw.Draw(canvas, 'RGBA')
        header_font = load_font(22)
        label_font = load_font(14)
        small_font = load_font(12)
        draw.text((50, 12), f'{video.name}   {start:.2f}REDACTED_5806{end:.2f}REDACTED_5807{end - start:.2f}REDACTED_5808{n_frames}REDACTED_5809', fill=FG, font=header_font)
        x = 50
        strip_width = canvas_width - 100
        if total_frame_w <= strip_width:
            cursor = 50
            for img in imgs:
                canvas.paste(img, (cursor, filmstrip_y))
                cursor += img.width + 4
            draw_width = cursor - 50
        else:
            scale = strip_width / total_frame_w
            new_h = int(frame_h * scale)
            cursor = 50
            for img in imgs:
                new_w = int(img.width * scale)
                scaled = img.resize((new_w, new_h), Image.LANCZOS)
                canvas.paste(scaled, (cursor, filmstrip_y + (filmstrip_h - new_h) // 2))
                cursor += new_w + max(2, int(4 * scale))
            draw_width = cursor - 50
        if len(imgs) > 1 and total_frame_w <= strip_width:
            strip_x0 = 50 + imgs[0].width // 2
            strip_x1 = 50 + draw_width - 4 - imgs[-1].width // 2
        else:
            strip_x0 = 50
            strip_x1 = 50 + draw_width
        strip_span = strip_x1 - strip_x0

        def time_to_x(t: float) -> int:
            frac = (t - start) / max(1e-06, end - start)
            return int(strip_x0 + frac * strip_span)
        draw.rectangle((strip_x0, wave_y, strip_x1, wave_y + wave_h), fill=(28, 28, 34))
        words = words_in_range(transcript, start, end) if transcript else []
        silences = []
        env = compute_envelope(video, start, end, samples=max(strip_span, 200))
        mid_y = wave_y + wave_h // 2
        max_amp = wave_h // 2 - 8
        points_top: list[tuple[int, int]] = []
        points_bot: list[tuple[int, int]] = []
        for i, v in enumerate(env):
            xi = strip_x0 + int(i * strip_span / max(1, len(env) - 1))
            a = int(v * max_amp)
            points_top.append((xi, mid_y - a))
            points_bot.append((xi, mid_y + a))
        if points_top:
            draw.line(points_top, fill=WAVE, width=1, joint='curve')
            draw.line(points_bot, fill=WAVE, width=1, joint='curve')
            poly = points_top + list(reversed(points_bot))
            draw.polygon(poly, fill=(*WAVE, 60))
        last_label_x = -9999
        for w in words:
            if w.get('type') != 'word':
                continue
            ws = w.get('start')
            we = w.get('end')
            text = (w.get('text') or '').strip()
            if not text or ws is None or we is None:
                continue
            if we - ws < 0.05:
                continue
            cx = (time_to_x(ws) + time_to_x(we)) // 2
            if cx - last_label_x < 28:
                continue
            draw.line((cx, wave_y - 4, cx, wave_y), fill=DIM, width=1)
            draw.text((cx + 2, wave_y - 18), text, fill=FG, font=small_font)
            last_label_x = cx
        ruler_y = wave_y + wave_h + 2
        n_ticks = 6
        for i in range(n_ticks + 1):
            frac = i / n_ticks
            t = start + frac * (end - start)
            xi = strip_x0 + int(frac * strip_span)
            draw.line((xi, ruler_y, xi, ruler_y + 6), fill=DIM, width=1)
            draw.text((xi - 20, ruler_y + 8), f'{t:.2f}s', fill=DIM, font=label_font)
        if silences:
            txt = f'REDACTED_5810{len(silences)}REDACTED_5811'
            draw.text((strip_x0, label_y + 30), txt, fill=DIM, font=label_font)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_path, 'PNG', optimize=True)
        print(f'REDACTED_5812{out_path}  ({out_path.stat().st_size // 1024}REDACTED_5813')

def main() -> None:
    ap = argparse.ArgumentParser(description='REDACTED_5814')
    ap.add_argument('video', type=Path, nargs='?', help='REDACTED_5815')
    ap.add_argument('start', type=float, nargs='?', help='REDACTED_5816')
    ap.add_argument('end', type=float, nargs='?', help='REDACTED_5817')
    ap.add_argument('REDACTED_5818', 'REDACTED_820', type=Path, default=None, help='REDACTED_5819')
    ap.add_argument('REDACTED_2744', type=int, default=10, help='REDACTED_5820')
    ap.add_argument('REDACTED_2743', type=Path, default=None, help='REDACTED_5821')
    ap.add_argument('REDACTED_5822', type=Path, default=None, help='REDACTED_5823')
    args = ap.parse_args()
    if args.edl:
        sys.exit('REDACTED_5824')
    if not args.video or args.start is None or args.end is None:
        ap.error('REDACTED_5825')
    video = args.video.resolve()
    if not video.exists():
        sys.exit(f'REDACTED_5826{video}')
    if args.end <= args.start:
        sys.exit('REDACTED_5827')
    transcript = args.transcript
    if transcript is None:
        auto = video.parent / 'edit' / 'transcripts' / f'{video.stem}REDACTED_454'
        if auto.exists():
            transcript = auto
    out_path = args.output
    if out_path is None:
        out_dir = video.parent / 'edit' / 'verify'
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f'{video.stem}_{args.start:.2f}-{args.end:.2f}REDACTED_1010'
    render_timeline(video=video, start=args.start, end=args.end, out_path=out_path, n_frames=args.n_frames, transcript=transcript)
if __name__ == '__main__':
    main()
