from __future__ import annotations
import argparse
import json
import re
import subprocess
from difflib import SequenceMatcher
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / 'training' / 'REDACTED_2353' / 'built' / 'REDACTED_6753'
OUTPUT_ROOT = Path('REDACTED_6754')
CREATORS = {'xiaomu_tebieku': {'speaker': 'xiaomu_tebieku', 'sample_ids': ('REDACTED_6755', 'REDACTED_6756', 'REDACTED_6757')}, 'dingdingdang_ganfanle': {'speaker': 'dingdingdang_ganfanle', 'sample_ids': ('REDACTED_6758', 'REDACTED_6759', 'REDACTED_6760', 'REDACTED_6761')}}

def _digits(sample_id: str) -> str:
    match = re.search('REDACTED_6762', sample_id)
    if not match:
        raise ValueError(f'REDACTED_6763{sample_id}')
    return match.group(1)

def _clean(text: str) -> str:
    return ''.join(re.findall('REDACTED_6764', text)).lower()

def _load_articles() -> dict[str, dict]:
    rows: dict[str, dict] = {}
    for line in CORPUS.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        text = str(row['text'])
        if text.startswith('REDACTED_6765'):
            text = text.split('\n', 1)[1]
        row['article_lines'] = [part.strip() for part in text.splitlines() if _clean(part)]
        rows[str(row['sample_id'])] = row
    return rows

def _transcript_path(creator: str, video_id: str) -> Path:
    base = ROOT / 'QA' / 'REDACTED_6766' / f"{('xiaomu' if creator.startswith('xiaomu') else 'dingding')}_{video_id}"
    direct = base / 'REDACTED_6767'
    nested = base / 'transcript' / 'transcript.json'
    if direct.exists():
        return direct
    if nested.exists():
        return nested
    raise FileNotFoundError(f'REDACTED_6768{video_id}')

def _vocal_path(creator: str, video_id: str) -> Path:
    return ROOT / 'training' / 'REDACTED_6769' / creator / video_id / 'vocals' / f'{video_id}_vocals.wav'

def _timed_characters(transcript: dict) -> list[dict]:
    chars: list[dict] = []
    for segment in transcript.get('segments', []):
        words = segment.get('words') or []
        if not words:
            words = [{'start': segment['start'], 'end': segment['end'], 'word': segment.get('text', '')}]
        for word in words:
            normalized = _clean(str(word.get('word', '')))
            if not normalized:
                continue
            start = float(word['start'])
            end = float(word['end'])
            step = max(0.001, (end - start) / len(normalized))
            for index, character in enumerate(normalized):
                chars.append({'char': character, 'start': start + step * index, 'end': start + step * (index + 1)})
    return chars

def _best_sequential_window(target: str, chars: list[dict], cursor: int) -> tuple[int, int, float] | None:
    if not target or cursor >= len(chars):
        return None
    source = ''.join((item['char'] for item in chars))
    target_length = len(target)
    search_end = min(len(chars), cursor + max(160, target_length * 6))
    best: tuple[int, int, float] | None = None
    for start in range(cursor, min(search_end, cursor + max(60, target_length * 3))):
        min_length = max(2, int(target_length * 0.55))
        max_length = min(search_end - start, max(min_length, int(target_length * 1.7)))
        for length in range(min_length, max_length + 1):
            score = SequenceMatcher(None, target, source[start:start + length]).ratio()
            if best is None or score > best[2]:
                best = (start, start + length, score)
    return best

def _global_line_windows(lines: list[str], chars: list[dict]) -> list[tuple[int, int, float] | None]:
    targets = [_clean(line) for line in lines]
    complete_target = ''.join(targets)
    source = ''.join((item['char'] for item in chars))
    mapping: dict[int, int] = {}
    matcher = SequenceMatcher(None, complete_target, source, autojunk=False)
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            mapping[block.a + offset] = block.b + offset
    windows: list[tuple[int, int, float] | None] = []
    target_cursor = 0
    for target in targets:
        matched = [mapping[index] for index in range(target_cursor, target_cursor + len(target)) if index in mapping]
        target_cursor += len(target)
        if len(matched) < max(3, int(len(target) * 0.32)):
            windows.append(None)
            continue
        start = min(matched)
        end = max(matched) + 1
        score = SequenceMatcher(None, target, source[start:end], autojunk=False).ratio()
        windows.append((start, end, score))
    return windows

def _extract_clip(source: Path, target: Path, start: float, end: float) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', 'REDACTED_1011', 'REDACTED_1012', 'error', 'REDACTED_1021', 'REDACTED_1013', f'{start:.3f}', 'REDACTED_6770', f'{end:.3f}', 'REDACTED_1015', str(source), 'REDACTED_1072', '1', 'REDACTED_1064', '32000', 'REDACTED_1063', 'pcm_s16le', str(target)], check=True)

def build_creator(creator: str, config: dict, articles: dict[str, dict], output_root: Path) -> dict:
    destination = output_root / f'REDACTED_6771{creator}REDACTED_6772'
    wavs = destination / 'wavs'
    records: list[dict] = []
    rejected: list[dict] = []
    for sample_id in config['sample_ids']:
        row = articles[sample_id]
        video_id = _digits(sample_id)
        source = _vocal_path(creator, video_id)
        transcript_path = _transcript_path(creator, video_id)
        transcript = json.loads(transcript_path.read_text(encoding='utf-8'))
        chars = _timed_characters(transcript)
        global_windows = _global_line_windows(row['article_lines'], chars)
        cursor = 0
        for line_number, label in enumerate(row['article_lines'], start=1):
            target = _clean(label)
            window = global_windows[line_number - 1]
            if window is None or window[2] < 0.55:
                window = _best_sequential_window(target, chars, cursor)
            if window is None:
                rejected.append({'sample_id': sample_id, 'line': line_number, 'text': label, 'reason': 'no_window'})
                continue
            start_index, end_index, score = window
            cursor = max(cursor, end_index)
            start = max(0.0, float(chars[start_index]['start']) - 0.06)
            end = float(chars[end_index - 1]['end']) + 0.08
            duration = end - start
            if score < 0.6 or not 1.45 <= duration <= 8.5 or (not 6 <= len(target) <= 58):
                rejected.append({'sample_id': sample_id, 'line': line_number, 'text': label, 'score': round(score, 4), 'duration_seconds': round(duration, 3), 'reason': 'alignment_or_duration'})
                continue
            filename = f'{video_id}_{line_number:03d}_{start:.2f}_{end:.2f}REDACTED_558'
            clip = wavs / filename
            _extract_clip(source, clip, start, end)
            records.append({'wav': str(clip), 'speaker': config['speaker'], 'language': 'ZH', 'text': label, 'sample_id': sample_id, 'source_vocal': str(source), 'start': round(start, 3), 'end': round(end, 3), 'duration_seconds': round(duration, 3), 'alignment_score': round(score, 4), 'text_authority': 'reviewed_complete_original_script', 'timing_authority': str(transcript_path)})
    training_list = destination / f'REDACTED_6773{creator}REDACTED_6774'
    training_list.parent.mkdir(parents=True, exist_ok=True)
    training_list.write_text('\n'.join((f"{item['wav']}REDACTED_401{item['speaker']}REDACTED_401{item['language']}REDACTED_401{item['text']}" for item in records)) + '\n', encoding='utf-8')
    report = {'schema_version': 1, 'creator': creator, 'status': 'prepared_for_gpt_sovits_training', 'training_list': str(training_list), 'clip_count': len(records), 'duration_seconds': round(sum((item['duration_seconds'] for item in records)), 3), 'source_video_count': len({item['sample_id'] for item in records}), 'excluded_multispeaker_samples': ['REDACTED_6775'] if creator == 'xiaomu_tebieku' else [], 'clips': records, 'rejected_lines': rejected}
    (destination / 'dataset-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report

def main() -> int:
    parser = argparse.ArgumentParser(description='REDACTED_6776')
    parser.add_argument('REDACTED_6777', type=Path, default=OUTPUT_ROOT)
    parser.add_argument('REDACTED_2609', choices=tuple(CREATORS), action='append')
    args = parser.parse_args()
    articles = _load_articles()
    selected = args.creator or list(CREATORS)
    reports = [build_creator(name, CREATORS[name], articles, args.output_root) for name in selected]
    print(json.dumps([{key: report[key] for key in ('creator', 'clip_count', 'duration_seconds', 'source_video_count')} for report in reports], ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
