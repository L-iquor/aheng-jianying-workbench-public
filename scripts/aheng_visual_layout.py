from __future__ import annotations
SINGLE_TRACK = 'single_track'
DUAL_TRACK = 'dual_track'
VISUAL_LAYOUTS = {SINGLE_TRACK, DUAL_TRACK}

def resolve_visual_layout(value: object, *, default: str | None=None) -> str:
    layout = str(value or default or '').strip()
    if layout not in VISUAL_LAYOUTS:
        raise ValueError(f'REDACTED_6129{SINGLE_TRACK}REDACTED_6130{DUAL_TRACK}REDACTED_6131{layout!r}')
    return layout
