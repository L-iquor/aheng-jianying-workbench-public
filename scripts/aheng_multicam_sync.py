from __future__ import annotations
from collections import Counter, defaultdict
import math
import re
import statistics
from typing import Any

class MulticamSyncError(ValueError):
    pass

def _normalized(text: str) -> str:
    return re.sub('REDACTED_3724', '', text or '', flags=re.UNICODE).casefold()

def _bigrams(text: str) -> Counter[str]:
    return Counter((text[index:index + 2] for index in range(max(0, len(text) - 1))))

def _dice(left: str, right: str) -> float:
    if left == right:
        return 1.0
    a, b = (_bigrams(left), _bigrams(right))
    total = sum(a.values()) + sum(b.values())
    return 2 * sum((a & b).values()) / total if total else 0.0

def _failed_offset(issue: str, tolerance_ms: int) -> dict[str, Any]:
    return {'offset_seconds': None, 'pairs': 0, 'mad_ms': None, 'drift_ms': None, 'tolerance_ms': tolerance_ms, 'issues': [issue], 'confident': False}

def transcript_offsets(utterances: list[dict[str, Any]], *, reference: str | None=None, fps: float | None=None) -> dict[str, Any]:
    by_file: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in utterances:
        file = str(row.get('file') or row.get('f') or '').strip()
        if not file or not isinstance(row.get('start'), (int, float)):
            continue
        by_file[file].append({'start': float(row['start']), 'text': _normalized(str(row.get('text', '')))})
    if len(by_file) < 2:
        raise MulticamSyncError('REDACTED_3926')
    for rows in by_file.values():
        rows.sort(key=lambda row: row['start'])
    if reference is None:
        reference = max(by_file, key=lambda name: sum((len(row['text']) for row in by_file[name])))
    if reference not in by_file:
        raise MulticamSyncError(f'REDACTED_3927{reference}')
    tolerance_ms = max(100, math.ceil(3000 / fps)) if fps and fps > 0 else 100
    reference_rows = by_file[reference]
    shingles: dict[str, list[float]] = defaultdict(list)
    for row in reference_rows:
        text = row['text']
        for index in range(0, max(0, len(text) - 9), 5):
            shingles[text[index:index + 10]].append(row['start'])
    offsets: dict[str, dict[str, Any]] = {}
    for file, rows in by_file.items():
        if file == reference:
            offsets[file] = {'offset_seconds': 0.0, 'pairs': len(rows), 'mad_ms': 0, 'drift_ms': 0, 'tolerance_ms': tolerance_ms, 'issues': [], 'confident': True}
            continue
        votes: Counter[int] = Counter()
        for row in rows:
            text = row['text']
            for index in range(0, max(0, len(text) - 9), 5):
                matches = shingles.get(text[index:index + 10], [])
                if len(matches) > 4:
                    continue
                for reference_start in matches:
                    votes[round((reference_start - row['start']) / 1000)] += 1
        if not votes:
            offsets[file] = _failed_offset('no_coarse_match', tolerance_ms)
            continue
        coarse_ms = votes.most_common(1)[0][0] * 1000
        pairs: list[tuple[float, float]] = []
        for row in rows:
            if len(row['text']) < 6:
                continue
            target = row['start'] + coarse_ms
            candidates = [ref for ref in reference_rows if target - 6000 <= ref['start'] <= target + 6000]
            if not candidates:
                continue
            best = max(candidates, key=lambda ref: _dice(row['text'], ref['text']))
            if _dice(row['text'], best['text']) >= 0.85:
                pairs.append((best['start'] - row['start'], row['start']))
        if len(pairs) < 10:
            offsets[file] = {**_failed_offset('too_few_pairs', tolerance_ms), 'offset_seconds': coarse_ms / 1000, 'pairs': len(pairs)}
            continue
        deltas = [pair[0] for pair in pairs]
        median = statistics.median(deltas)
        mad_ms = round(statistics.median((abs(value - median) for value in deltas)))
        chronological = sorted(pairs, key=lambda pair: pair[1])
        edge_count = max(3, len(chronological) // 3)
        drift_ms = round(statistics.median((pair[0] for pair in chronological[-edge_count:])) - statistics.median((pair[0] for pair in chronological[:edge_count])))
        issues = []
        if mad_ms > tolerance_ms:
            issues.append('inconsistent_pairs')
        if abs(drift_ms) > tolerance_ms:
            issues.append('early_late_drift')
        offsets[file] = {'offset_seconds': round(median) / 1000, 'pairs': len(pairs), 'mad_ms': mad_ms, 'drift_ms': drift_ms, 'tolerance_ms': tolerance_ms, 'issues': issues, 'confident': not issues}
    confident = {name: row for name, row in offsets.items() if row['confident']}
    zero = min((row['offset_seconds'] for row in confident.values()))
    placement = []
    for file, row in confident.items():
        seconds = round(row['offset_seconds'] - zero, 3)
        item = {'file': file, 'from_seconds': seconds, 'source_start_seconds': 0}
        if fps:
            item['from_frames'] = round(seconds * fps)
        placement.append(item)
    placement.sort(key=lambda item: item['from_seconds'])
    return {'reference': reference, 'offsets': offsets, 'placement': placement}
