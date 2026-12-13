from __future__ import annotations
import copy
import json
from pathlib import Path

def source_state(path: Path) -> dict:
    path = path.resolve()
    stat = path.stat()
    return {'path': str(path), 'name': path.name, 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}

def register_profile(root, domain, store_name, store_reference, excluded_sources, user_text):
    if not domain:
        return None
    if domain != 'eyewear' or 'REDACTED_2611' not in user_text:
        raise ValueError('REDACTED_2612')
    root = Path(root).resolve()
    state = None
    store_name = str(store_name or '').strip()
    store_reference = str(store_reference or '').strip()
    if bool(store_name) != bool(store_reference):
        raise ValueError('REDACTED_2613')
    if store_name:
        reference = Path(store_reference).resolve()
        reference.relative_to(root)
        materials = json.loads((root / 'REDACTED_2244').read_text('utf-8'))
        registered = materials.get('material_authoring_inputs', {}).get('references', [])
        state = source_state(reference)
        if not any(((root / row['path']).resolve() == reference and row.get('bytes') == state['bytes'] and (row.get('modified_ns') == state['modified_ns']) for row in registered)):
            raise ValueError('REDACTED_2614')
        if not store_name.strip():
            raise ValueError('REDACTED_2615')
    excluded = []
    for name in excluded_sources:
        path = (root / name).resolve()
        path.relative_to(root)
        excluded.append(source_state(path))
    return {'domain': domain, 'store_name': store_name.strip(), 'store_reference': state, 'excluded_sources': excluded, 'basis': 'host_observed_registered_reference' if state else 'user_requested_domain', 'user_text': user_text}

def current_profile(root) -> dict:
    try:
        from scripts.content_package_gate import load_state, _registered_package
    except ImportError:
        from content_package_gate import load_state, _registered_package
    package = _registered_package(load_state(), Path(root))
    profile = copy.deepcopy(package.get('editorial_profile') or {})
    operation = package.get('current_operation') or {}
    excluded = [*profile.get('excluded_sources', []), *operation.get('excluded_visual_sources', [])]
    excluded_candidates = [value.partition(':')[2].strip() for value in [*operation.get('visual_constraints', []), *operation.get('revision_context', {}).get('visual_constraints', [])] if str(value).startswith('REDACTED_2616') and value.partition(':')[2].strip()]
    if excluded_candidates:
        profile['excluded_candidate_ids'] = sorted(set(excluded_candidates))
    deduplicated = {}
    for state in excluded:
        if not isinstance(state, dict) or not state.get('path'):
            raise ValueError('REDACTED_2617')
        deduplicated[str(state['path']).casefold()] = state
    if deduplicated:
        profile['excluded_sources'] = list(deduplicated.values())
    for state in [profile.get('store_reference'), *profile.get('excluded_sources', [])]:
        if state is not None and source_state(Path(state['path'])) != state:
            raise ValueError('REDACTED_2618')
    return profile

def apply_profile_materials(root, materials):
    profile = current_profile(root)
    if not profile:
        return materials
    excluded = {row['path'].casefold() for row in profile.get('excluded_sources', [])}
    excluded_candidates = set(profile.get('excluded_candidate_ids', []))
    result = copy.deepcopy(materials)
    result['visual_candidates'] = [row for row in materials.get('visual_candidates', []) if str((Path(root) / row['source_id']).resolve()).casefold() not in excluded and row.get('candidate_id') not in excluded_candidates and (not any((part.get('candidate_id') in excluded_candidates for part in row.get('observation_components', []))))]
    return result
