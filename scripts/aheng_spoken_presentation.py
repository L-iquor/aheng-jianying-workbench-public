from __future__ import annotations
import copy
CAPTION_CENTER = {'x': 0.5, 'y': 0.56}
SPOKEN_PHRASE_TASK = 'REDACTED_5549'

def spoken_presentation_contract():
    return {'task': SPOKEN_PHRASE_TASK, 'default_caption_center': copy.deepcopy(CAPTION_CENTER), 'main_text_center_band_y': [0.5, 0.62], 'clock': 'REDACTED_5550', 'applies_to': 'REDACTED_5551'}

def caption_center_clip():
    return {'transform_x': 2 * CAPTION_CENTER['x'] - 1, 'transform_y': 1 - 2 * CAPTION_CENTER['y']}
