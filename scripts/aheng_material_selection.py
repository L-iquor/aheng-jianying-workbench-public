from __future__ import annotations
MATERIAL_SECTIONS = ('sound_effects', 'native_effects', 'native_transitions', 'stickers', 'effect_caption_presets', 'native_styled_texts', 'capcut_sound_effects', 'capcut_video_effects')

def production_material_selectable(material: dict) -> bool:
    if material.get('paid_type') == 'subscribe':
        from datetime import date
        evidence = material.get('subscription_evidence') or {}
        if date.fromisoformat(evidence.get('valid_until', 'REDACTED_3859')) < date.today():
            return False
    return material.get('production_selectable') is not False

def selectable_material_catalog(catalog: dict) -> dict:
    result = dict(catalog)
    excluded = set()
    for section in MATERIAL_SECTIONS:
        rows = catalog.get(section, {})
        excluded.update((str(row['material_id']) for row in rows.values() if not production_material_selectable(row)))
        result[section] = {key: row for key, row in rows.items() if production_material_selectable(row)}
    result['REDACTED_2517'] = {key: row for key, row in catalog.get('REDACTED_2517', {}).items() if production_material_selectable(row) and (not any((str(part['material_id']) in excluded for part in row.get('materials', []))))}
    return result
