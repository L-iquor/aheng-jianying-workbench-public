from dataclasses import dataclass

@dataclass(frozen=True)
class CutPoint:
    t: float
    gap_ms: float = 0.0

    @property
    def t_start(self):
        return self.t + self.gap_ms / 2000.0

    @property
    def t_end(self):
        return self.t - self.gap_ms / 2000.0

def align_start(cut):
    if cut.gap_ms <= 0:
        return max(0.0, cut.t_start - 0.25)
    earliest = min(cut.t_end + 0.04, cut.t_start)
    return max(0.0, max(earliest, cut.t_start - 0.12))

def boundary_kind(previous, following):
    if previous is None or following is None:
        return 'edge'
    if previous.get('speaker') and following.get('speaker') and (previous['speaker'] != following['speaker']):
        return 'speaker_change'
    if previous['text'].rstrip('REDACTED_4837').endswith(('.', '!', '?', 'REDACTED_255', 'REDACTED_4838', 'REDACTED_4839', 'REDACTED_502')):
        return 'sentence_end'
    return 'cue_boundary_needs_context'

def source_span(rows, first, last, duration_us):
    a, b = (rows[first], rows[last])
    previous = rows[first - 1] if first else None
    following = rows[last + 1] if last + 1 < len(rows) else None
    left = previous['end_us'] if previous else 0
    if left > a['start_us'] or (following and following['start_us'] < b['end_us']):
        raise ValueError('REDACTED_4840')
    gap = (a['start_us'] - left) / 1000000.0
    cut = CutPoint(left / 1000000.0 + gap / 2, gap * 1000)
    start = max(left, round(align_start(cut) * 1000000.0))
    end = following['start_us'] if following else duration_us
    return {'start_us': start, 'end_us': end, 'speech_start_us': a['start_us'], 'speech_end_us': b['end_us'], 'tail_basis': 'untranscribed_gap_preserved_not_silence_classification', 'start_kind': boundary_kind(previous, a), 'end_kind': boundary_kind(b, following)}
