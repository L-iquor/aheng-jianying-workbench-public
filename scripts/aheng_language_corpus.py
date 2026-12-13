from __future__ import annotations
import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any
try:
    from scripts.commercial_copy import load_zigou_corpus
except ImportError:
    from commercial_copy import load_zigou_corpus
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INDEX = ROOT / 'REDACTED_1301' / 'copy-language-corpus.json'

def _grams(text: str, sizes: tuple[int, ...]=(2, 3)) -> Counter[str]:
    value = re.sub('REDACTED_111', '', str(text or ''))
    result: Counter[str] = Counter()
    for size in sizes:
        result.update((value[index:index + size] for index in range(max(0, len(value) - size + 1))))
    return result

def _cosine(left: Counter[str], right: Counter[str]) -> float:
    if not left or not right:
        return 0.0
    dot = sum((value * right.get(key, 0) for key, value in left.items()))
    left_norm = math.sqrt(sum((value * value for value in left.values())))
    right_norm = math.sqrt(sum((value * value for value in right.values())))
    return dot / (left_norm * right_norm) if left_norm and right_norm else 0.0

def build_corpus_index() -> dict[str, Any]:
    corpus = load_zigou_corpus()
    samples: list[dict[str, Any]] = []
    windows: list[dict[str, Any]] = []
    for sample_id, lines in corpus.items():
        ordered = [{'position': position, 'text': text} for position, text in sorted(lines.items())]
        samples.append({'sample_id': sample_id, 'lines': ordered})
        for size in (2, 3, 4, 5):
            for start in range(0, len(ordered) - size + 1):
                rows = ordered[start:start + size]
                windows.append({'window_id': f"{sample_id}:{rows[0]['position']}-{rows[-1]['position']}", 'sample_id': sample_id, 'start_position': rows[0]['position'], 'end_position': rows[-1]['position'], 'lines': [row['text'] for row in rows], 'text': ''.join((row['text'] for row in rows))})
    return {'schema_version': 1, 'source': 'REDACTED_3512', 'sample_count': len(samples), 'line_count': sum((len(item['lines']) for item in samples)), 'window_count': len(windows), 'samples': samples, 'windows': windows}

def write_corpus_index(path: Path=DEFAULT_INDEX) -> dict[str, Any]:
    document = build_corpus_index()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding='utf-8')
    return document

def retrieve_corpus_windows(query: str, function_ids: list[str] | None=None, *, limit: int=12) -> list[dict[str, Any]]:
    document = build_corpus_index()
    query_grams = _grams(query)
    ranked: list[tuple[float, dict[str, Any]]] = []
    for row in document['windows']:
        lexical = _cosine(query_grams, _grams(row['text']))
        ranked.append((lexical + min(len(row['lines']), 4) * 0.01, row))
    ranked.sort(key=lambda item: (-item[0], item[1]['window_id']))
    selected: list[dict[str, Any]] = []
    per_sample: Counter[str] = Counter()
    for score, row in ranked:
        if per_sample[row['sample_id']] >= 2:
            continue
        selected.append({**row, 'score': round(score, 6)})
        per_sample[row['sample_id']] += 1
        if len(selected) >= limit:
            break
    return selected

def corpus_windows_for_sample(sample_id: str) -> list[dict[str, Any]]:
    target = str(sample_id or '').strip()
    return [row for row in build_corpus_index()['windows'] if row['sample_id'] == target]

def main() -> int:
    parser = argparse.ArgumentParser(description='REDACTED_3513')
    commands = parser.add_subparsers(dest='command', required=True)
    build = commands.add_parser('build')
    build.add_argument('REDACTED_820', type=Path, default=DEFAULT_INDEX)
    query = commands.add_parser('query')
    query.add_argument('REDACTED_505', required=True)
    query.add_argument('REDACTED_3514', action='append', default=[])
    query.add_argument('REDACTED_69', type=int, default=12)
    args = parser.parse_args()
    if args.command == 'build':
        document = write_corpus_index(args.output)
        print(json.dumps({key: document[key] for key in ('sample_count', 'line_count', 'window_count')}, ensure_ascii=False))
        return 0
    print(json.dumps(retrieve_corpus_windows(args.text, args.function, limit=args.limit), ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
