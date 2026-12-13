from __future__ import annotations
'REDACTED_1707'
import argparse
import copy
import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from PIL import Image, ImageOps
try:
    from scripts import aheng_product_cover as product_cover
    from scripts.aheng_editorial_profile import current_profile
except ImportError:
    import aheng_product_cover as product_cover
    from aheng_editorial_profile import current_profile
try:
    from scripts.aheng_media_inputs import FRAME_DECODE_VERSION, cached_media_frame
    from scripts.aheng_phase_common import read_json
    from scripts.aheng_stage_contracts import resolve_dynamic_slots, resolve_package, write_json_batch
except ImportError:
    from aheng_media_inputs import FRAME_DECODE_VERSION, cached_media_frame
    from aheng_phase_common import read_json
    from aheng_stage_contracts import resolve_dynamic_slots, resolve_package, write_json_batch
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
LAYOUT_REFERENCE = (WORKSPACE_ROOT / 'assets' / 'cover' / 'REDACTED_1708').resolve()
SERIES_TEMPLATE = (WORKSPACE_ROOT / 'assets' / 'cover' / 'REDACTED_1709').resolve()
SERIES_ID = 'REDACTED_1710'
GENERATION_PROMPT_VERSION = 1
IMAGEGEN_MAX_REFERENCED_IMAGES = 5

class CoverError(RuntimeError):
    pass
SELECTED_COVER_MODE = 'user_selected_image'
COVER_FOOD_INPUT_COUNTS = {'whole_table': (1, 1), 'single_dishes': (2, 5)}
LEGACY_IMAGEGEN_COLLAGE_CHECKS = ('layout_reference_used_as_image_input', 'layered_overlap_visible', 'foreground_midground_depth_visible', 'REDACTED_1711', 'inspected_output', 'assigned_person_matches_reference')
IMAGEGEN_COLLAGE_CHECKS = LEGACY_IMAGEGEN_COLLAGE_CHECKS + ('actual_products_preserved', 'store_name_correct', 'no_excluded_information', 'layout_legible')
IMAGEGEN_COLLAGE_REVIEW_VERSION = 2
COVER_PEOPLE = {'male_host': 'REDACTED_1712', 'female_host': 'REDACTED_1713', 'coco': 'REDACTED_1714', 'actual_speaker': 'REDACTED_1715'}
ROTATING_COVER_PEOPLE = ('male_host', 'female_host', 'coco')

def cover_person_reference_hint(slot: str, package_root: Path | None=None) -> dict[str, Any]:
    role = required_cover_person(slot, package_root)
    references = read_json(WORKSPACE_ROOT / 'REDACTED_1716')
    if role == 'coco':
        return {'role': role, 'label': COVER_PEOPLE[role], 'known_reference': copy.deepcopy(references.get(role)), 'preparation': 'REDACTED_1717'}
    if role == 'actual_speaker':
        return {'role': role, 'label': COVER_PEOPLE[role], 'known_reference': None, 'preparation': 'REDACTED_1718'}
    return {'role': role, 'label': COVER_PEOPLE[role], 'known_reference': copy.deepcopy(references.get(role)), 'preparation': 'REDACTED_1719'}

def required_cover_person(slot: str, package_root: Path | None=None) -> str:
    slot = str(slot).strip().upper()
    if not re.fullmatch('REDACTED_1720', slot):
        raise CoverError('REDACTED_1721')
    if package_root is not None:
        try:
            from scripts.content_package_gate import current_operation_for_package
        except ImportError:
            from content_package_gate import current_operation_for_package
        binding = current_operation_for_package(package_root).get('quick_take_bindings', {}).get(slot)
        if isinstance(binding, dict):
            role = str(binding.get('cover_person_role', ''))
            if role not in COVER_PEOPLE:
                raise CoverError(f'{slot}REDACTED_1722')
            return role
        explicit = _registered_cover_person_assignment(package_root, slot)
        if explicit is not None:
            return explicit['role']
    number = 0
    for letter in slot:
        number = number * 26 + ord(letter) - ord('A') + 1
    return ROTATING_COVER_PEOPLE[(number - 1) % len(ROTATING_COVER_PEOPLE)]

def _cover_requirement_binding(package_root: Path) -> dict[str, Any]:
    try:
        from scripts.content_package_gate import current_requirement_for_package, _registered_package, load_state
    except ImportError:
        from content_package_gate import current_requirement_for_package, _registered_package, load_state
    requirement = current_requirement_for_package(package_root)
    package = _registered_package(load_state(), package_root)
    registered = package.get('current_requirement', {})
    return {'text': requirement.get('text'), 'scope_slots': copy.deepcopy(requirement.get('scope_slots')), 'user_instruction_evidence': copy.deepcopy(registered.get('user_instruction_evidence'))}

def _registered_cover_person_assignment(package_root: Path, slot: str) -> dict[str, Any] | None:
    path = package_root / 'REDACTED_1301' / 'cover-selection.json'
    assignment = read_json(path).get('user_person_assignments', {}).get(slot) if path.is_file() else None
    if assignment is None:
        return None
    if assignment.get('role') not in COVER_PEOPLE or assignment.get('requirement_binding') != _cover_requirement_binding(package_root):
        raise CoverError(f'{slot}REDACTED_1723')
    return assignment

def register_cover_person_assignment(package_root: Path, slot: str, role: str, user_quote: str, observations: str) -> dict[str, Any]:
    binding = _cover_requirement_binding(package_root)
    quote = user_quote.strip()
    if role not in COVER_PEOPLE or role == 'actual_speaker' or slot not in (binding.get('scope_slots') or []) or (not quote) or (not observations.strip()) or (not any((quote in str(row.get('quote', '')) for row in binding.get('user_instruction_evidence') or []))):
        raise CoverError('REDACTED_1724')
    if _quick_take_binding(package_root, slot) is not None:
        raise CoverError('REDACTED_1725')
    path = package_root / 'REDACTED_1301' / 'cover-selection.json'
    cache = read_json(path) if path.is_file() else {'schema_version': 1, 'artifacts': {}}
    old = cache.get('user_person_assignments', {}).get(slot)
    assignment = {'role': role, 'user_quote': quote, 'observations': observations.strip(), 'requirement_binding': binding}
    if old == assignment:
        return {'ok': True, 'slot': slot, 'person_role': role, 'reused': True}
    if slot in cache.get('artifacts', {}) and (not isinstance(old, dict) or any((old.get(key) != assignment[key] for key in ('role', 'user_quote', 'observations')))):
        raise CoverError('REDACTED_1726')
    cache.setdefault('user_person_assignments', {})[slot] = assignment
    write_json_batch({path: cache}, allowed_root=package_root / 'REDACTED_1301')
    return {'ok': True, 'slot': slot, 'person_role': role, 'selection_cache': str(path)}

def _quick_take_binding(package_root: Path, slot: str) -> dict[str, Any] | None:
    try:
        from scripts.content_package_gate import current_operation_for_package
    except ImportError:
        from content_package_gate import current_operation_for_package
    binding = current_operation_for_package(package_root).get('quick_take_bindings', {}).get(str(slot).upper())
    return copy.deepcopy(binding) if isinstance(binding, dict) else None

def _person_assignment(slot: str, role: str, reference: Path, observations: str, package_root: Path | None=None) -> dict[str, Any]:
    expected = required_cover_person(slot, package_root)
    if role != expected or not observations.strip():
        raise CoverError(f'{slot}REDACTED_1727{COVER_PEOPLE[expected]}REDACTED_1728')
    with Image.open(reference) as image:
        pixels = image.convert('RGB')
        digest = hashlib.sha256(str(pixels.size).encode() + pixels.tobytes()).hexdigest()
    return {'role': role, 'reference': _file_state(reference), 'pixel_sha256': digest, 'observations': observations.strip()}

def validate_cover_person(package_root: Path, slot: str, receipt: dict[str, Any], *, require_review: bool=True) -> None:
    assignment = receipt.get('person_assignment') or {}
    reference = receipt.get('source_image') if receipt.get('tool') == SELECTED_COVER_MODE else next((row for row in receipt.get('source_reference_inputs', receipt.get('inputs', [])) if row.get('role') in {'person_frame', 'person'}), None)
    if not isinstance(reference, dict):
        raise CoverError(f'{slot}REDACTED_1729')
    expected = _person_assignment(slot, str(assignment.get('role', '')), Path(str(reference.get('path', ''))), str(assignment.get('observations', '')), package_root)
    assignment_fields = {key: value for key, value in assignment.items() if key != 'reference'}
    expected_fields = {key: value for key, value in expected.items() if key != 'reference'}
    if assignment_fields != expected_fields or not _registered_file_state_matches(Path(str(reference.get('path', ''))), assignment.get('reference')):
        raise CoverError(f'{slot}REDACTED_1730')
    sources = receipt.get('source_candidates', {})
    _validate_person_reference_authorization(package_root, slot, sources)
    if 'person_reference' in sources:
        if sources.get('person') or sources['person_reference'] != expected['reference']:
            raise CoverError(f'{slot}REDACTED_1731')
    if receipt.get('generation_person_role') not in (None, expected['role']):
        raise CoverError(f'{slot}REDACTED_1732')
    if require_review and receipt.get('collage_review', {}).get('assigned_person_matches_reference') is not True:
        raise CoverError(f"{slot}REDACTED_1733{COVER_PEOPLE[expected['role']]}REDACTED_1734")
    manifest_path = current_cover_manifest_path(package_root)
    if manifest_path.is_file():
        for other_slot, entry in read_json(manifest_path).get('slots', {}).items():
            if other_slot == slot or required_cover_person(other_slot, package_root) == expected['role']:
                continue
            other = read_json(Path(entry['REDACTED_1527'])).get('person_assignment', {})
            if other.get('pixel_sha256') == expected['pixel_sha256']:
                raise CoverError('REDACTED_1735')
    cache_path = package_root / 'REDACTED_1736'
    if cache_path.is_file():
        for other_slot, selection in read_json(cache_path).get('artifacts', {}).items():
            if other_slot != slot and required_cover_person(other_slot, package_root) != expected['role'] and (selection.get('person_assignment', {}).get('pixel_sha256') == expected['pixel_sha256']):
                raise CoverError('REDACTED_1737')

def validate_cover_food_inputs(mode: str, candidate_ids: Any) -> list[str]:
    bounds = COVER_FOOD_INPUT_COUNTS.get(mode)
    if not isinstance(candidate_ids, list) or bounds is None:
        raise CoverError('REDACTED_1738')
    ids = [str(value).strip() for value in candidate_ids]
    if not bounds[0] <= len(ids) <= bounds[1] or not all(ids) or len(set(ids)) != len(ids):
        raise CoverError('REDACTED_1739')
    return ids

def _package_food_reference_states(package_root: Path, materials: dict[str, Any], paths: list[Path], mode: str) -> list[dict[str, Any]]:
    resolved = [path.expanduser().resolve() for path in paths]
    validate_cover_food_inputs(mode, [str(path) for path in resolved])
    registered = materials.get('material_authoring_inputs', {}).get('references', [])
    identities = {str((package_root / str(row.get('path', ''))).resolve()): row for row in registered if isinstance(row, dict) and row.get('kind') == 'image'}
    states: list[dict[str, Any]] = []
    for path in resolved:
        try:
            path.relative_to(package_root.resolve())
        except ValueError as exc:
            raise CoverError('REDACTED_1740') from exc
        recorded = identities.get(str(path))
        if not isinstance(recorded, dict):
            raise CoverError(f'REDACTED_1741{path}')
        state = _file_state(path)
        if recorded.get('bytes') != state['bytes'] or recorded.get('modified_ns') != state['modified_ns']:
            raise CoverError(f'REDACTED_1742{path}')
        states.append(state)
    return states

def _registered_public_person_reference(role: str) -> dict[str, Any] | None:
    recorded = read_json(WORKSPACE_ROOT / 'REDACTED_1716').get(role)
    if not isinstance(recorded, dict) or not str(recorded.get('path', '')).strip():
        return None
    path = Path(str(recorded['path'])).expanduser().resolve()
    if not path.is_file():
        return None
    return _file_state(path)

def validate_imagegen_collage_review(receipt: dict[str, Any]) -> None:
    candidates = receipt.get('source_candidates', {})
    if not isinstance(candidates, dict):
        raise CoverError('REDACTED_1743')
    food_references = candidates.get('food_references', [])
    food_items = validate_cover_food_inputs(str(candidates.get('food_mode', '')), [str(row.get('path', '')) for row in food_references]) if food_references else validate_cover_food_inputs(str(candidates.get('food_mode', '')), candidates.get('food'))
    source_inputs = receipt.get('source_reference_inputs', receipt.get('inputs', []))
    food_inputs = [row for row in source_inputs if isinstance(row, dict) and row.get('role') in {'food', 'food_frame'}]
    if len(food_inputs) != len(food_items) or len({str(row.get('path', '')) for row in food_inputs}) != len(food_items):
        raise CoverError('REDACTED_1744')
    review = receipt.get('collage_review')
    if not isinstance(review, dict):
        raise CoverError('REDACTED_1745')
    review_version = int(review.get('schema_version') or 1)
    required_checks = IMAGEGEN_COLLAGE_CHECKS if review_version >= IMAGEGEN_COLLAGE_REVIEW_VERSION else LEGACY_IMAGEGEN_COLLAGE_CHECKS
    missing = [name for name in required_checks if review.get(name) is not True]
    if missing:
        raise CoverError('REDACTED_1746' + ', '.join(missing))
    if 'output' in review and review['output'] != receipt.get('output'):
        raise CoverError('REDACTED_1747')

def validate_selected_cover(package_root: Path, slot: str, plan_cover: dict[str, Any] | None=None, *, registered_item: dict[str, Any] | None=None, registered_receipt: dict[str, Any] | None=None) -> dict[str, Any]:
    package_root = package_root.resolve()
    item = registered_item
    if item is None:
        manifest = read_json(current_cover_manifest_path(package_root))
        item = manifest.get('slots', {}).get(slot)
    if not isinstance(item, dict):
        raise CoverError(f'{slot}REDACTED_1748')
    output = Path(str(item.get('cover', ''))).resolve()
    receipt_path = Path(str(item.get('REDACTED_1527', ''))).resolve()
    if output.parent != package_root / 'REDACTED_1749' / 'REDACTED_1750' or receipt_path.parent != package_root / 'QA' / 'REDACTED_1751':
        raise CoverError('REDACTED_1752')
    receipt = registered_receipt if isinstance(registered_receipt, dict) else read_json(receipt_path)
    authorization = receipt.get('user_authorization', {})
    if receipt.get('schema_version') != 4 or receipt.get('tool') != SELECTED_COVER_MODE or receipt.get('package_root') != str(package_root) or (receipt.get('slot') != slot) or (authorization.get('action') != 'use_selected_image_as_export_cover') or (authorization.get('source') != 'current_user_message') or (not str(authorization.get('user_quote', '')).strip()):
        raise CoverError('REDACTED_1753')
    source = receipt.get('source_image')
    recorded_output = receipt.get('output')
    for state in (source, recorded_output):
        if not isinstance(state, dict):
            raise CoverError('REDACTED_1754')
        path = Path(str(state.get('path', '')))
        if not path.is_file() or _file_state(path) != state:
            raise CoverError(f'REDACTED_1755{path}')
    if recorded_output['path'] != str(output):
        raise CoverError('REDACTED_1756')
    with Image.open(output) as image:
        if image.size != (1080, 1440):
            raise CoverError('REDACTED_1757')
        image.verify()
    expected_identity = {'mode': SELECTED_COVER_MODE, 'source_image': source}
    if receipt.get('cover_render_identity') != expected_identity:
        raise CoverError('REDACTED_1758')
    if not str(receipt.get('template_text', {}).get('store_label', '')).strip():
        raise CoverError('REDACTED_1759')
    validate_cover_person(package_root, slot, receipt)
    if plan_cover is not None:
        expected = selected_cover_packaging(package_root, slot, receipt=receipt)
        if any((plan_cover.get(key) != value for key, value in expected.items())):
            raise CoverError('REDACTED_1760')
    return receipt

def selected_cover_packaging(package_root: Path, slot: str, *, receipt: dict[str, Any] | None=None) -> dict[str, Any]:
    receipt = receipt if receipt is not None else validate_selected_cover(package_root, slot)
    output = Path(receipt['output']['path'])
    return {'mode': SELECTED_COVER_MODE, 'enabled': True, 'canvas': {'orientation': 'portrait', 'width_ratio': 3, 'height_ratio': 4}, 'generator': SELECTED_COVER_MODE, 'brand_label': receipt['template_text']['store_label'], 'headline': '', 'subtitle': '', 'output_path': str(output), 'REDACTED_1761': str(package_root / 'QA' / 'REDACTED_1751' / (output.name + '.imagegen.json')), 'source_image': copy.deepcopy(receipt['source_image']), 'user_authorization': copy.deepcopy(receipt['user_authorization']), 'cover_render_identity': copy.deepcopy(receipt['cover_render_identity']), 'person_assignment': copy.deepcopy(receipt['person_assignment'])}

def register_selected_cover(package_root: Path, package_name: str, slot: str, source: Path, *, user_quote: str, store_label: str, replace_existing: bool=False, person_role: str='', person_note: str='', person_reviewed: bool=False) -> dict[str, Any]:
    try:
        from scripts.content_package_gate import record_cover_decision
    except ImportError:
        from content_package_gate import record_cover_decision
    package_root, source = (package_root.resolve(), source.resolve())
    if not user_quote.strip() or not store_label.strip():
        raise CoverError('REDACTED_1762')
    source_state = _file_state(source)
    assignment = _person_assignment(slot, person_role, source, person_note, package_root)
    if not person_reviewed:
        raise CoverError('REDACTED_1763')
    validate_cover_person(package_root, slot, {'tool': SELECTED_COVER_MODE, 'source_image': source_state, 'person_assignment': assignment}, require_review=False)
    output = package_root / 'REDACTED_1749' / 'REDACTED_1750' / f'{slot}_{package_name}REDACTED_1764'
    manifest_path = current_cover_manifest_path(package_root)
    if manifest_path.is_file():
        manifest = read_json(manifest_path)
    else:
        manifest = {'schema_version': 1, 'package_name': package_name, 'slots': {}}
    if output.exists() or slot in manifest.get('slots', {}):
        current_item = manifest.get('slots', {}).get(slot, {})
        current_receipt = read_json(Path(current_item['REDACTED_1527'])) if current_item.get('REDACTED_1527') and Path(current_item['REDACTED_1527']).is_file() else {}
        if current_receipt.get('tool') == SELECTED_COVER_MODE and current_receipt.get('source_image') == source_state:
            current_receipt['person_assignment'] = assignment
            current_receipt['collage_review'] = {'assigned_person_matches_reference': True, 'observations': person_note.strip()}
            validate_selected_cover(package_root, slot, registered_item=current_item, registered_receipt=current_receipt)
            write_json_batch({Path(current_item['REDACTED_1527']): current_receipt}, allowed_root=package_root)
            record_cover_decision(package_root, slot, enabled=True, user_quote=user_quote)
            return {'ok': True, 'cover': current_receipt['output']['path'], 'reused': True}
        existing = validate_selected_cover(package_root, slot) if current_receipt.get('tool') == SELECTED_COVER_MODE and (not replace_existing) else {}
        if existing.get('source_image') == source_state:
            record_cover_decision(package_root, slot, enabled=True, user_quote=user_quote)
            return {'ok': True, 'cover': existing['output']['path'], 'reused': True}
        if not replace_existing:
            raise CoverError('REDACTED_1765')
        revision = 2
        while True:
            output = package_root / 'REDACTED_1749' / 'REDACTED_1750' / f'{slot}_{package_name}REDACTED_1766{revision}REDACTED_1010'
            if not output.exists() and (not (package_root / 'QA' / 'REDACTED_1751' / (output.name + '.imagegen.json')).exists()):
                break
            revision += 1
    output.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image:
        image.convert('RGB').resize((1080, 1440), Image.Resampling.LANCZOS).save(output, format='PNG')
    receipt_path = package_root / 'QA' / 'REDACTED_1751' / (output.name + '.imagegen.json')
    receipt = {'schema_version': 4, 'tool': SELECTED_COVER_MODE, 'package_root': str(package_root), 'slot': slot, 'source_image': source_state, 'output': _file_state(output), 'person_assignment': assignment, 'collage_review': {'assigned_person_matches_reference': True, 'observations': person_note.strip()}, 'template_text': {'value_kicker': '', 'main_headline': '', 'store_label': store_label.strip()}, 'user_authorization': {'action': 'use_selected_image_as_export_cover', 'source': 'current_user_message', 'user_quote': user_quote.strip()}, 'cover_render_identity': {'mode': SELECTED_COVER_MODE, 'source_image': source_state}, 'created_at': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    manifest['slots'][slot] = {'cover': str(output), 'REDACTED_1527': str(receipt_path)}
    write_json_batch({receipt_path: receipt, manifest_path: manifest}, allowed_root=package_root)
    validate_selected_cover(package_root, slot)
    record_cover_decision(package_root, slot, enabled=True, user_quote=user_quote)
    return {'ok': True, 'slot': slot, 'cover': str(output), 'REDACTED_1527': str(receipt_path)}

def requested_cover_omission(package_root: Path, slot: str) -> dict[str, Any] | None:
    try:
        from scripts.content_package_gate import current_operation_for_package
    except ImportError:
        from content_package_gate import current_operation_for_package
    operation = current_operation_for_package(package_root)
    quote = str(operation.get('user_text', ''))
    if operation.get('kind') in {'cloud_cut_tts', 'cloud_cut_original'} and slot in operation.get('scope_slots', []) and any((value in quote for value in ('REDACTED_1767', 'REDACTED_1768', 'REDACTED_1769'))):
        return {'enabled': False, 'user_instruction': quote}
    return None

def validate_cover_omission(package_root: Path, slot: str, cover: dict[str, Any]) -> None:
    expected = requested_cover_omission(package_root, slot)
    if expected is None or cover != expected:
        raise CoverError(f'{slot}REDACTED_1770')

def current_cover_manifest_path(package_root: Path) -> Path:
    return package_root / 'REDACTED_1301' / 'current-covers.json'

def resolve_current_covers(package_root: Path, slots: list[str]) -> dict[str, dict[str, Any]]:
    slots = [slot for slot in slots if requested_cover_omission(package_root, slot) is None]
    if not slots:
        return {}
    manifest_path = current_cover_manifest_path(package_root)
    if not manifest_path.is_file():
        return {}
    manifest = read_json(manifest_path)
    if manifest.get('schema_version') != 1 or not isinstance(manifest.get('slots'), dict):
        raise CoverError(f'REDACTED_1771{manifest_path}')
    resolved: dict[str, dict[str, str]] = {}
    for slot in slots:
        item = manifest['slots'].get(slot)
        if not isinstance(item, dict):
            continue
        output = Path(str(item.get('cover', ''))).expanduser().resolve()
        receipt_path = Path(str(item.get('REDACTED_1527', ''))).expanduser().resolve()
        if not output.is_file() or not receipt_path.is_file():
            raise CoverError(f'{slot}REDACTED_1772')
        receipt = read_json(receipt_path)
        product_validated = receipt.get('cover_mode') in product_cover.MODES
        selected_cover_validated = receipt.get('tool') == SELECTED_COVER_MODE
        if product_validated:
            product_cover.validate(package_root, slot)
        elif selected_cover_validated:
            validate_selected_cover(package_root, slot, registered_item=item, registered_receipt=receipt)
        elif receipt.get('tool') != 'image_gen':
            raise CoverError(f'{slot}REDACTED_1773')
        else:
            validate_imagegen_collage_review(receipt)
            validate_cover_person(package_root, slot, receipt)
        if not selected_cover_validated:
            recorded = receipt.get('output')
            if not isinstance(recorded, dict):
                raise CoverError(f'{slot}REDACTED_1774')
            state = _file_state(output)
            if Path(str(recorded.get('path', ''))).expanduser().resolve() != output or int(recorded.get('bytes', -1)) != state['bytes'] or int(recorded.get('modified_ns', -1)) != state['modified_ns']:
                raise CoverError(f'{slot}REDACTED_1775')
        resolved[slot] = {'output_path': str(output), 'REDACTED_1761': str(receipt_path), 'cover_render_identity': _receipt_cover_render_identity(receipt)}
    return resolved

def localize_borrowed_cover(package_root: Path, slot: str, plan: dict[str, Any]) -> dict[Path, dict[str, Any]]:
    cover = plan.get('packaging', {}).get('cover', {})
    raw = cover.get('output_path')
    if not raw:
        return {}
    source = Path(raw).resolve()
    target_root = (package_root / 'REDACTED_1749' / 'REDACTED_1750').resolve()
    if source.parent == target_root:
        return {}
    current = resolve_current_covers(package_root, [slot]).get(slot)
    if not current or Path(current['output_path']).resolve() != source:
        raise CoverError('REDACTED_1776')
    receipt_path = Path(current['REDACTED_1761'])
    receipt = read_json(receipt_path)
    if not receipt.get('REDACTED_1777'):
        raise CoverError('REDACTED_1778')
    target = target_root / receipt_path.name.removesuffix('.imagegen.json')
    if target.exists():
        if target.read_bytes() != source.read_bytes():
            raise CoverError(f'REDACTED_1779{target}')
    else:
        target_root.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    if target.read_bytes() != source.read_bytes():
        raise CoverError('REDACTED_1780')
    receipt['output'] = {**receipt['output'], **_file_state(target)}
    manifest_path = current_cover_manifest_path(package_root)
    manifest = read_json(manifest_path)
    manifest['slots'][slot]['cover'] = str(target)
    cover['output_path'] = str(target)
    return {receipt_path: receipt, manifest_path: manifest}

def _file_state(path: Path) -> dict[str, Any]:
    state = path.stat()
    return {'path': str(path.resolve()), 'name': path.name, 'bytes': state.st_size, 'modified_ns': state.st_mtime_ns}

def _registered_file_state_matches(path: Path, state: Any) -> bool:
    if not isinstance(state, dict):
        return False
    try:
        current = _file_state(path)
        registered_path = Path(str(state.get('path', '')))
        return registered_path.is_file() and Path(current['path']).resolve() == registered_path.resolve() and all((current[key] == state.get(key) for key in ('name', 'bytes', 'modified_ns')))
    except (OSError, ValueError):
        return False

def _cover_text(story: dict[str, Any], copy: dict[str, Any], materials: dict[str, Any] | None=None, *, fallback_store_label: str='') -> dict[str, str]:
    store_label = str(story.get('brand') or story.get('package_name', '') or fallback_store_label).strip()
    if isinstance(materials, dict):
        try:
            from scripts.material_source import observed_store_name_text
        except ImportError:
            from material_source import observed_store_name_text
        observations = [observation for candidate in materials.get('visual_candidates', []) if isinstance(candidate, dict) and candidate.get('usability') in {'primary', 'supporting'} and ((observation := observed_store_name_text(candidate)) is not None)]
        reviewed_names = {row['name'] for row in observations if row['name']}
        if observations and (not reviewed_names):
            raise CoverError('REDACTED_1781')
        if reviewed_names:
            full_name = max(reviewed_names, key=lambda value: (len(value), value))

            def agrees(observation):
                if observation['name']:
                    return observation['name'] in full_name
                cursor = 0
                for fragment in observation['fragments']:
                    at = full_name.find(fragment, cursor)
                    if at < 0:
                        return False
                    cursor = at + len(fragment)
                return True
            if not all((agrees(row) for row in observations)):
                raise CoverError('REDACTED_1782' + 'REDACTED_191'.join(sorted({row['visible_text'] for row in observations})))
            store_label = full_name
    return {'value_kicker': '', 'main_headline': '', 'store_label': store_label}

def _cover_candidates(materials: dict[str, Any]) -> dict[str, dict[str, Any]]:
    candidates = {str(item.get('candidate_id', '')): item for item in materials.get('visual_candidates', []) if isinstance(item, dict) and str(item.get('candidate_id', '')).strip() and (item.get('usability') != 'reject')}
    if not candidates:
        raise CoverError('REDACTED_1783')
    return candidates

def _cover_candidate_projection(candidate: dict[str, Any]) -> dict[str, Any]:
    return {key: copy.deepcopy(candidate.get(key)) for key in ('candidate_id', 'source_id', 'source_start_us', 'source_end_us', 'content', 'visual_statement', 'subject', 'framing', 'allowed_roles', 'evidence_support', 'generated_visual_approval') if key in candidate}

def _cover_selection_candidates(package_root: Path, slot: str, materials: dict[str, Any], selection: dict[str, Any], *, preparing: bool=False) -> dict[str, dict[str, Any]]:
    candidates = _cover_candidates(materials)
    store_id = _selected_candidate_id(selection.get('store_identity', ''))
    if store_id and store_id not in candidates:
        store = next((row for row in materials.get('visual_candidates', []) if isinstance(row, dict) and str(row.get('candidate_id', '')) == store_id and isinstance(row.get('store_identity_review'), dict) and str(row['store_identity_review'].get('visible_store_name', '')).strip()), None)
        if store is not None:
            candidates[store_id] = store
    person_id = _selected_candidate_id(selection.get('person', ''))
    if required_cover_person(slot, package_root) == 'actual_speaker':
        if not person_id or selection.get('person_reference'):
            raise CoverError(f'{slot}REDACTED_1784')
        person = next((row for row in materials.get('visual_candidates', []) if isinstance(row, dict) and row.get('candidate_id') == person_id), None)
        binding = _quick_take_binding(package_root, slot)
        take_range = binding.get('successful_take_range') if isinstance(binding, dict) else None
        if not isinstance(person, dict) or not isinstance(binding, dict) or str(person.get('source_id', '')) != str(binding.get('source_id', '')) or (not isinstance(take_range, dict)) or (int(person.get('source_end_us', 0)) <= int(take_range.get('source_start_us', -1))) or (int(person.get('source_start_us', 0)) >= int(take_range.get('source_end_us', -1))) or (person.get('face_visibility') != 'visible'):
            raise CoverError(f'{slot}REDACTED_1785')
    if not person_id or person_id in candidates:
        return candidates
    person = next((row for row in materials.get('visual_candidates', []) if row.get('candidate_id') == person_id), None)
    if not person or not slot or required_cover_person(slot, package_root) != 'coco':
        return candidates
    _validate_coco_action_source(package_root, slot, person, selection)
    approval = person['generated_visual_approval']
    source = next((row for row in materials.get('materials', []) if row.get('file') == person.get('source_id')), {})
    if approval not in materials.get('approved_generated_visuals', []) or approval not in source.get('REDACTED_1786', []) or source.get('selection_review', {}).get('disposition') != 'usable' or (not person.get('material_interval_id')) or (not str(person.get('visual_statement', '')).strip()) or (person.get('face_visibility') != 'visible'):
        raise CoverError(f'{slot}REDACTED_1787')
    if preparing:
        try:
            from scripts.content_package_gate import current_operation_for_package
        except ImportError:
            from content_package_gate import current_operation_for_package
        operation = current_operation_for_package(package_root)
        if operation.get('operation_id') != approval['operation_id'] or slot not in operation.get('scope_slots', []):
            raise CoverError(f'{slot}REDACTED_1788')
    candidates[person_id] = person
    return candidates

def _validate_person_reference_authorization(package_root: Path, slot: str, selection: dict[str, Any]) -> None:
    authorization = selection.get('person_reference_authorization')
    if authorization is None:
        return
    public_reference = _registered_public_person_reference('coco')
    authorized_by_public_registry = isinstance(authorization, dict) and authorization.get('authorization_basis') == 'registered_public_identity_reference' and (public_reference is not None) and (selection.get('person_reference') == public_reference)
    if not isinstance(authorization, dict) or authorization.get('package_root') != str(package_root.resolve()) or authorization.get('slot') != slot or (required_cover_person(slot, package_root) != 'coco') or (not str(authorization.get('user_quote', '')).strip() and (not authorized_by_public_registry)) or selection.get('person') or (not selection.get('person_reference')) or (authorization.get('reference') != selection.get('person_reference')):
        raise CoverError(f'{slot}REDACTED_1789')

def _validate_coco_action_source(package_root: Path, slot: str, person: dict[str, Any] | None, selection: dict[str, Any] | None=None) -> None:
    if required_cover_person(slot, package_root) != 'coco':
        return
    if selection and selection.get('person_reference_authorization') is not None:
        _validate_person_reference_authorization(package_root, slot, selection)
        return
    approval = (person or {}).get('generated_visual_approval')
    if not isinstance(approval, dict) or approval.get('slot') != slot:
        raise CoverError(f'{slot}REDACTED_1790')
    try:
        from scripts.aheng_material_inputs import validate_generated_visual_approval
    except ImportError:
        from aheng_material_inputs import validate_generated_visual_approval
    try:
        source = validate_generated_visual_approval(package_root, approval)
    except ValueError as exc:
        raise CoverError(str(exc)) from exc
    if source != (package_root / str(person.get('source_id', ''))).resolve() or not approval['source_start_us'] <= int(person['source_start_us']) < int(person['source_end_us']) <= approval['source_end_us']:
        raise CoverError(f'{slot}REDACTED_1791')

def _selected_candidate_id(value: Any) -> str:
    if isinstance(value, dict):
        value = value.get('candidate_id', '')
    return str(value).strip()

def _cover_selected_candidate_ids(selection: dict[str, Any]) -> list[str]:
    person = _selected_candidate_id(selection.get('person', ''))
    reference = selection.get('person_reference')
    if bool(person) == (reference is not None):
        raise CoverError('REDACTED_1792')
    if reference is not None:
        if not isinstance(reference, dict) or not reference.get('path'):
            raise CoverError('REDACTED_1793')
        path = Path(reference['path'])
        if not path.is_file() or reference != _file_state(path):
            raise CoverError('REDACTED_1794')
    return ([person] if person else []) + list(selection.get('food', [])) + [selection.get('store_identity', '')]

def _cover_template_projection(series: dict[str, Any]) -> dict[str, Any]:
    return {key: copy.deepcopy(series.get(key)) for key in ('series_id', 'canvas', 'locked_style', 'variable_slots', 'generation_prompt') if key in series}

def _cover_slot_projection(package_root: Path, slot: str, template: dict[str, Any], *, fallback_store_label: str='', selected_store_candidate_id: str='') -> dict[str, Any]:
    cache: dict[str, Any] = {}
    cache_path = package_root / 'REDACTED_1301' / 'cover-selection.json'
    if cache_path.is_file():
        cache = read_json(cache_path)
    store_label_authorization = cache.get('store_label_authorization', {})
    authorized_store_label = str(store_label_authorization.get('store_label', '') if isinstance(store_label_authorization, dict) else '').strip()
    if not fallback_store_label:
        if authorized_store_label:
            fallback_store_label = authorized_store_label
        elif cache:
            fallback_store_label = str(cache.get('package_name', '')).strip()
    story_path = package_root / 'REDACTED_1297' / f'{slot}_story.json'
    story = read_json(story_path) if story_path.is_file() else {}
    copy_path = package_root / 'REDACTED_1325' / f'{slot}_copy.json'
    copy_document = read_json(copy_path) if copy_path.is_file() else {}
    materials = read_json(package_root / 'REDACTED_1297' / 'materials.json')
    if not selected_store_candidate_id and cache:
        artifact = cache.get('artifacts', {}).get(slot, {})
        if isinstance(artifact, dict):
            selected_store_candidate_id = str(artifact.get('store_identity', '')).strip()
    observed_store_label = ''
    if selected_store_candidate_id:
        store = next((row for row in materials.get('visual_candidates', []) if isinstance(row, dict) and str(row.get('candidate_id', '')) == selected_store_candidate_id), None)
        review = store.get('store_identity_review') if isinstance(store, dict) else None
        observed_store_label = str(review.get('visible_store_name', '') if isinstance(review, dict) else '').strip()
    cover_text = _cover_text(story, copy_document, None if observed_store_label else materials, fallback_store_label=fallback_store_label)
    if authorized_store_label:
        cover_text['store_label'] = authorized_store_label
    elif observed_store_label:
        cover_text['store_label'] = observed_store_label
    return {'cover_text': cover_text, 'template_requirements': copy.deepcopy(template), 'person_role': required_cover_person(slot, package_root)}

def _cover_render_identity(*, template_text: dict[str, Any], person_frame: Path, food_frames: list[Path], store_candidate: dict[str, Any], package_root: Path) -> dict[str, Any]:
    store_source = (package_root / str(store_candidate['source_id'])).resolve()
    return {'series_template_identity': _file_state(SERIES_TEMPLATE), 'actual_template_text': {key: str(template_text.get(key, '')).strip() for key in ('value_kicker', 'main_headline', 'store_label')}, 'selected_person_frame_identity': _file_state(person_frame), 'selected_food_frame_identities': [_file_state(path) for path in food_frames], 'selected_store_identity_reference': {'visual_candidate_id': str(store_candidate.get('candidate_id', '')), **_file_state(store_source)}, 'generation_prompt_version': GENERATION_PROMPT_VERSION}

def _receipt_cover_render_identity(receipt: dict[str, Any]) -> dict[str, Any] | None:
    current = receipt.get('cover_render_identity')
    if isinstance(current, dict):
        return copy.deepcopy(current)
    inputs = receipt.get('inputs')
    references = receipt.get('selection_references')
    if not isinstance(inputs, list) or not isinstance(references, list):
        return None
    person = next((row for row in inputs if isinstance(row, dict) and row.get('role') == 'person_frame'), None)
    foods = [row for row in inputs if isinstance(row, dict) and row.get('role') == 'food_frame']
    store = next((row for row in references if isinstance(row, dict) and row.get('role') == 'store_identity'), None)
    text = receipt.get('template_text')
    if not isinstance(person, dict) or not foods or (not isinstance(store, dict)) or (not isinstance(text, dict)):
        return None
    identity_fields = ('path', 'name', 'bytes', 'modified_ns')
    return {'series_template_identity': _file_state(SERIES_TEMPLATE), 'actual_template_text': {key: str(text.get(key, '')).strip() for key in ('value_kicker', 'main_headline', 'store_label')}, 'selected_person_frame_identity': {key: person.get(key) for key in identity_fields}, 'selected_food_frame_identities': [{key: row.get(key) for key in identity_fields} for row in foods], 'selected_store_identity_reference': {'visual_candidate_id': str(store.get('visual_candidate_id', '')), **{key: store.get(key) for key in identity_fields}}, 'generation_prompt_version': GENERATION_PROMPT_VERSION}

def _cover_render_identity_files_current(identity: dict[str, Any]) -> bool:
    if identity.get('mode') in product_cover.MODES:
        rows = list(identity.get('inputs', []))
        if identity.get('store_reference') is not None:
            rows.append(identity['store_reference'])
        return bool(rows) and all((isinstance(row, dict) and _registered_file_state_matches(Path(str(row.get('path', ''))), row) for row in rows))
    rows = [identity.get('source_image')] if identity.get('mode') == SELECTED_COVER_MODE else [identity.get('series_template_identity'), identity.get('selected_person_frame_identity'), *identity.get('selected_food_frame_identities', []), identity.get('selected_store_identity_reference')]
    for row in rows:
        if not isinstance(row, dict):
            return False
        path = Path(str(row.get('path', '')))
        if not path.is_file():
            return False
        if not _registered_file_state_matches(path, row):
            return False
    return True

def _recorded_cover_frame_source(package_root: Path, frame: dict[str, Any], at_us: int) -> Path:
    root = package_root.resolve()
    path = Path(frame['path']).resolve()
    try:
        relative = path.parent.parent.relative_to(root / 'REDACTED_1301' / 'REDACTED_1795' / 'frames')
        if not relative.name.endswith('REDACTED_1796'):
            raise ValueError('REDACTED_1797')
        source = (root / relative.parent / relative.name.removesuffix('REDACTED_1796')).resolve()
        source.relative_to(root)
        stat = source.stat()
        if path.parent.name != f'v{FRAME_DECODE_VERSION}_{stat.st_size}_{stat.st_mtime_ns}':
            raise ValueError('REDACTED_1798')
        evidence = read_json(path.parent / f'{at_us}REDACTED_454')
        if evidence.get('requested_at_us') != at_us or Path(evidence['actual_path']).resolve() != path or evidence.get('pts') is None:
            raise ValueError('REDACTED_1799')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CoverError('REDACTED_1800') from exc
    return source

def resolve_cover_source_candidates(package_root: Path, receipt: dict[str, Any], materials: dict[str, Any]) -> dict[str, Any]:
    recorded = receipt.get('source_candidates')
    if not isinstance(recorded, dict):
        raise CoverError('REDACTED_1801')
    selected = {'person': _selected_candidate_id(recorded.get('person')), 'food_mode': str(recorded.get('food_mode', '')), 'food': [_selected_candidate_id(value) for value in recorded.get('food', [])], 'store_identity': _selected_candidate_id(recorded.get('store_identity'))}
    if recorded.get('food_references'):
        selected['food_references'] = copy.deepcopy(recorded['food_references'])
    if 'person_reference' in recorded:
        selected['person_reference'] = copy.deepcopy(recorded['person_reference'])
        _cover_selected_candidate_ids(selected)
        if selected['person_reference'] != receipt.get('person_assignment', {}).get('reference'):
            raise CoverError('REDACTED_1802')
    if 'person_reference_authorization' in recorded:
        selected['person_reference_authorization'] = copy.deepcopy(recorded['person_reference_authorization'])
    if 'store_label_authorization' in recorded:
        selected['store_label_authorization'] = copy.deepcopy(recorded['store_label_authorization'])
    if selected.get('food_references'):
        current_food_references = _package_food_reference_states(package_root, materials, [Path(str(row.get('path', ''))) for row in selected['food_references']], selected['food_mode'])
        if selected['food'] or current_food_references != selected['food_references']:
            raise CoverError('REDACTED_1803')
    else:
        validate_cover_food_inputs(selected['food_mode'], selected['food'])
    roles = {'person': selected['person'], 'store_identity': selected['store_identity'], **{f'food_{i}': value for i, value in enumerate(selected['food'], 1)}}
    if 'person_reference' in selected:
        roles.pop('person')
    candidates = _cover_selection_candidates(package_root, str(receipt.get('slot', '')), materials, selected)
    missing = {role: value for role, value in roles.items() if value not in candidates}
    if not missing:
        return selected
    current_ids = {row.get('candidate_id') for row in materials.get('visual_candidates', []) if isinstance(row, dict)}
    if any((not value or value in current_ids for value in missing.values())):
        raise CoverError('REDACTED_1804')
    identity = _receipt_cover_render_identity(receipt)
    if not isinstance(identity, dict) or not _cover_render_identity_files_current(identity):
        raise CoverError('REDACTED_1805')
    frame_states = {'person': identity['selected_person_frame_identity'], **{f'food_{i}': value for i, value in enumerate(identity['selected_food_frame_identities'], 1)}}
    for role in missing:
        at_us = receipt.get('source_frames', {}).get(role, {}).get('frame_at_us')
        if not isinstance(at_us, int) or isinstance(at_us, bool) or at_us < 0:
            raise CoverError(f'REDACTED_1806{role}REDACTED_1807')
        if role == 'store_identity':
            source = Path(identity['selected_store_identity_reference']['path']).resolve()
        else:
            frame = frame_states.get(role)
            if not isinstance(frame, dict):
                raise CoverError(f'REDACTED_1806{role}REDACTED_1808')
            source = _recorded_cover_frame_source(package_root, frame, at_us)
        eligible = [row for row in candidates.values() if (package_root / str(row.get('source_id', ''))).resolve() == source and int(row.get('source_start_us', 0)) <= at_us < int(row.get('source_end_us', 0))]
        if not eligible:
            raise CoverError(f'REDACTED_1806{role}REDACTED_1809')
        chosen = min(eligible, key=lambda row: (-min(at_us - int(row['source_start_us']), int(row['source_end_us']) - at_us), str(row['candidate_id'])))
        roles[role] = str(chosen['candidate_id'])
    selected.update(person=roles.get('person', ''), store_identity=roles['store_identity'], food=[roles[f'food_{i}'] for i in range(1, len(selected['food']) + 1)])
    if not selected.get('food_references'):
        validate_cover_food_inputs(selected['food_mode'], selected['food'])
    return selected

def current_cover_render_identity(package_root: Path, slot: str) -> dict[str, Any]:
    current = resolve_current_covers(package_root, [slot]).get(slot)
    if not current:
        raise CoverError(f'{slot}REDACTED_1810')
    identity = _receipt_cover_render_identity(read_json(Path(current['REDACTED_1761'])))
    if not isinstance(identity, dict):
        raise CoverError(f'{slot}REDACTED_1811')
    return identity

def fixed_cover_text_matches_current(package_root: Path, slot: str, materials: dict[str, Any], expected_text: dict[str, Any], *, current: dict[str, Any] | None=None, receipt: dict[str, Any] | None=None, plan_cover: dict[str, Any] | None=None) -> bool:
    current = current or resolve_current_covers(package_root, [slot]).get(slot)
    if not current:
        return False
    receipt = receipt if receipt is not None else read_json(Path(current['REDACTED_1761']))
    if receipt.get('tool') != 'image_gen':
        return False
    recorded = receipt.get('template_text', {})
    name = str(recorded.get('store_label', '')).strip()
    short_name = str(expected_text.get('store_label', '')).strip()
    recorded_store_authorization = receipt.get('source_candidates', {}).get('store_label_authorization', {})
    authorized_name = str(recorded_store_authorization.get('store_label', '') if isinstance(recorded_store_authorization, dict) else '').strip()
    authorization_is_current = bool(authorized_name) and recorded_store_authorization.get('authorization_basis') == 'explicit_user_confirmation' and (authorized_name in str(recorded_store_authorization.get('user_quote', '')))
    expected_store_label = authorized_name if authorization_is_current else short_name
    if not expected_store_label or expected_store_label not in name or any((recorded.get(key) != expected_text.get(key) for key in ('value_kicker', 'main_headline'))):
        return False
    if plan_cover is not None and (plan_cover.get('template_text') != recorded or plan_cover.get('brand_label') != name or Path(str(plan_cover.get('output_path', ''))).resolve() != Path(current['output_path']).resolve()):
        return False
    identity = _receipt_cover_render_identity(receipt)
    if not isinstance(identity, dict) or identity.get('actual_template_text') != recorded or (not _cover_render_identity_files_current(identity)):
        return False
    selected = resolve_cover_source_candidates(package_root, receipt, materials)
    store = _cover_candidates(materials)[selected['store_identity']]
    try:
        from scripts.material_source import has_observed_store_identity
    except ImportError:
        from material_source import has_observed_store_identity
    store_authorization = selected.get('store_label_authorization', {})
    user_confirmed_store_label = isinstance(store_authorization, dict) and store_authorization.get('authorization_basis') == 'explicit_user_confirmation' and (str(store_authorization.get('store_label', '')).strip() == expected_store_label) and (expected_store_label in str(store_authorization.get('user_quote', '')))
    observed_store_identity = has_observed_store_identity(store)
    if store.get('usability') not in {'primary', 'supporting'} or not (observed_store_identity or user_confirmed_store_label):
        return False
    observed_name = str(store['store_identity_review']['visible_store_name']).strip() if observed_store_identity else ''
    source = (package_root / str(store.get('source_id', ''))).resolve()
    reference = identity['selected_store_identity_reference']
    at_us = receipt.get('source_frames', {}).get('store_identity', {}).get('frame_at_us')
    return (observed_name == expected_store_label or user_confirmed_store_label) and source.is_relative_to(package_root.resolve()) and (source == Path(reference['path']).resolve()) and isinstance(at_us, int) and (not isinstance(at_us, bool)) and (int(store['source_start_us']) <= at_us < int(store['source_end_us']))

def _fixed_cover_selection_from_current(package_root: Path, slot: str, materials: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    receipt = read_json(Path(current['REDACTED_1761']))
    template_text = receipt.get('template_text')
    expected_text = _cover_slot_projection(package_root, slot, _cover_template_projection(read_json(SERIES_TEMPLATE)))['cover_text']
    if template_text != expected_text and (not fixed_cover_text_matches_current(package_root, slot, materials, expected_text, current=current, receipt=receipt)):
        raise CoverError(f'{slot}REDACTED_1812')
    identity = _receipt_cover_render_identity(receipt)
    if not isinstance(identity, dict) or not _cover_render_identity_files_current(identity):
        raise CoverError(f'{slot}REDACTED_1813')
    source_candidates = resolve_cover_source_candidates(package_root, receipt, materials)
    return {**source_candidates, 'selection_reason': 'REDACTED_1814', 'template_text': copy.deepcopy(template_text)}

def _prepared_imagegen_request(package_root: Path, slot: str, materials: dict[str, Any]) -> dict[str, Any]:
    cache = read_json(package_root / 'REDACTED_1301' / 'cover-selection.json')
    selection = cache.get('artifacts', {}).get(slot)
    binding = cache.get('reuse_bindings', {}).get(slot)
    if not isinstance(selection, dict) or not isinstance(binding, dict):
        raise CoverError(f'{slot}REDACTED_1815')
    validate_cover_person(package_root, slot, {'person_assignment': selection.get('person_assignment'), 'source_reference_inputs': binding.get('source_reference_inputs', binding.get('imagegen_inputs', []))}, require_review=False)
    food_references = selection.get('food_references', [])
    if food_references:
        current_food_references = _package_food_reference_states(package_root, materials, [Path(str(row.get('path', ''))) for row in food_references], str(selection.get('food_mode', '')))
        if current_food_references != food_references or selection.get('food'):
            raise CoverError(f'{slot}REDACTED_1816')
    else:
        validate_cover_food_inputs(str(selection.get('food_mode', '')), selection.get('food'))
    selected = _cover_selected_candidate_ids(selection)
    if selection.get('person_reference') is not None and selection['person_reference'] != selection['person_assignment']['reference']:
        raise CoverError(f'{slot}REDACTED_1817')
    candidates = _cover_selection_candidates(package_root, slot, materials, selection, preparing=True)
    if any((value not in candidates for value in selected)):
        raise CoverError(f'{slot}REDACTED_1818')
    _validate_coco_action_source(package_root, slot, candidates.get(selection.get('person')), selection)
    expected = _cover_slot_projection(package_root, slot, _cover_template_projection(read_json(SERIES_TEMPLATE)))
    if binding.get('slot_input') != expected or binding.get('selected_candidates') != {value: _cover_candidate_projection(candidates[value]) for value in selected}:
        raise CoverError(f'{slot}REDACTED_1819')
    request = binding.get('imagegen_request')
    inputs = binding.get('imagegen_inputs', [])
    source_inputs = binding.get('source_reference_inputs', inputs)
    source_files = binding.get('source_files', [])
    if not isinstance(request, dict) or not inputs or (not source_files):
        raise CoverError(f'{slot}REDACTED_1820')
    if request.get('referenced_image_paths') != [row.get('path') for row in inputs]:
        raise CoverError(f'{slot}REDACTED_1821')
    for row in [*inputs, *source_inputs, *source_files]:
        path = Path(str(row.get('path', '')))
        if not path.is_file() or not _matches_registered_output(path, row):
            raise CoverError(f'{slot}REDACTED_1822{path}')
    return copy.deepcopy(request)

def generate_covers(package_root: Path, package_name: str, slots: list[str]) -> dict[str, Any]:
    if product_cover.uses_subject_cover(package_root):
        return product_cover.pending_work(package_root, package_name, slots)
    manifest_path = current_cover_manifest_path(package_root)
    manifest = read_json(manifest_path) if manifest_path.is_file() else {}
    materials_path = package_root / 'REDACTED_1297' / 'materials.json'
    materials: dict[str, Any] | None = None
    outputs: dict[str, Any] = {}
    pending: dict[str, Any] = {}
    omitted: dict[str, Any] = {}
    for slot in slots:
        omission = requested_cover_omission(package_root, slot)
        if omission is not None:
            omitted[slot] = omission
            continue
        entry = manifest.get('slots', {}).get(slot)
        if isinstance(entry, dict):
            try:
                current = resolve_current_covers(package_root, [slot])[slot]
                receipt = read_json(Path(current['REDACTED_1761']))
                if receipt.get('tool') != SELECTED_COVER_MODE:
                    if materials is None:
                        materials = read_json(materials_path)
                    _fixed_cover_selection_from_current(package_root, slot, materials, current)
                outputs[slot] = {**current, 'cover': current['output_path'], 'REDACTED_1527': current['REDACTED_1761'], 'reused': True}
            except (CoverError, OSError, ValueError, KeyError) as exc:
                pending[slot] = {'action': 'inspect_existing_cover', 'reason': str(exc), 'cover': entry.get('cover'), 'REDACTED_1527': entry.get('REDACTED_1527'), 'required_person': {'role': required_cover_person(slot, package_root), 'label': COVER_PEOPLE[required_cover_person(slot, package_root)]}}
            continue
        if materials is None:
            materials = read_json(materials_path)
        try:
            request = _prepared_imagegen_request(package_root, slot, materials)
        except (CoverError, OSError, ValueError, KeyError) as exc:
            pending[slot] = {'action': 'prepare_imagegen_selection', 'reason': str(exc), 'materials_path': str(materials_path), 'food_input_modes': copy.deepcopy(COVER_FOOD_INPUT_COUNTS), 'required_references': ['person_candidate_or_person_reference', 'food_candidates', 'store_candidate'], 'required_person': cover_person_reference_hint(slot, package_root)}
        else:
            pending[slot] = {'action': 'generate_imagegen', 'imagegen': request}
    return {'ok': not pending, 'code': 'cover_work_required' if pending else 'covers_ready', 'package_name': package_name, 'slots': list(slots), 'covers': outputs, 'requested_outputs': outputs, 'omitted_by_user': omitted, 'pending': pending, 'needs_user_decision': False, 'host_action': 'REDACTED_1823' if pending else None}

def reuse_current_cover_for_slot(package_root: Path, package_name: str, source_slot: str, target_slot: str, *, source_package_root: Path | None=None) -> dict[str, Any]:
    source_slot = str(source_slot).strip().upper()
    target_slot = str(target_slot).strip().upper()
    if product_cover.uses_subject_cover(package_root):
        return product_cover.reuse(package_root, package_name, source_slot, target_slot, source_root=source_package_root)
    if required_cover_person(source_slot, source_package_root or package_root) != required_cover_person(target_slot, package_root):
        raise CoverError('REDACTED_1824')
    if required_cover_person(target_slot, package_root) == 'coco' and (source_slot != target_slot or (source_package_root or package_root).resolve() != package_root.resolve()):
        raise CoverError('REDACTED_1825')
    current_target = resolve_current_covers(package_root, [target_slot])
    if target_slot in current_target:
        target_receipt = read_json(Path(current_target[target_slot]['REDACTED_1761']))
        return {'output_path': current_target[target_slot]['output_path'], 'REDACTED_1761': current_target[target_slot]['REDACTED_1761'], 'cover_render_identity': _receipt_cover_render_identity(target_receipt), 'reused': True}
    source_root = (source_package_root or package_root).expanduser().resolve()
    source = resolve_current_covers(source_root, [source_slot]).get(source_slot)
    if not source:
        raise CoverError(f'{source_slot}REDACTED_1826')
    source_receipt_path = Path(source['REDACTED_1761'])
    source_receipt = read_json(source_receipt_path)
    copy_path = package_root / 'REDACTED_1325' / f'{target_slot}_copy.json'
    copy_document = read_json(copy_path) if copy_path.is_file() else {}
    story_path = package_root / 'REDACTED_1297' / f'{target_slot}_story.json'
    story = read_json(story_path) if story_path.is_file() else {}
    target_text = _cover_text(story, copy_document, read_json(package_root / 'REDACTED_1297' / 'materials.json'), fallback_store_label=package_name)
    if source_root != package_root.resolve():
        source_name = str(source_receipt.get('template_text', {}).get('store_label', ''))
        identity = source_receipt.get('cover_render_identity', {}).get('selected_store_identity_reference', {})
        source_media = Path(str(identity.get('path', '')))
        target_media = package_root / source_media.relative_to(source_root)
        if not source_name or source_name not in str(copy_document.get('script', '')) or (not target_media.is_file()) or any((_file_state(target_media)[key] != identity.get(key) for key in ('bytes', 'modified_ns'))):
            raise CoverError('REDACTED_1827')
        target_text = dict(source_receipt['template_text'])
    if source_receipt.get('template_text') != target_text:
        raise CoverError('REDACTED_1828')
    render_identity = _receipt_cover_render_identity(source_receipt)
    if not isinstance(render_identity, dict):
        raise CoverError('REDACTED_1829')
    cloned_receipt = copy.deepcopy(source_receipt)
    cloned_receipt['cover_render_identity'] = render_identity
    cloned_receipt['reused_from_slot'] = source_slot
    cloned_receipt['REDACTED_1777'] = str(source_receipt_path)
    target_receipt_path = package_root / 'QA' / 'REDACTED_1751' / f'{target_slot}_{package_name}REDACTED_1830'
    manifest_path = current_cover_manifest_path(package_root)
    manifest = read_json(manifest_path) if manifest_path.is_file() else {'schema_version': 1, 'package_name': package_name, 'slots': {}}
    slots = manifest.setdefault('slots', {})
    slots[target_slot] = {'cover': source['output_path'], 'REDACTED_1527': str(target_receipt_path)}
    scope = manifest.setdefault('output_scope', {})
    requested = {str(value).strip().upper() for value in scope.get('requested_slots', []) if str(value).strip()}
    requested.add(target_slot)
    scope['requested_slots'] = sorted(requested)
    scope['written_slots'] = [target_slot]
    cache_path = package_root / 'REDACTED_1301' / 'cover-selection.json'
    writes: dict[Path, dict[str, Any]] = {target_receipt_path: cloned_receipt, manifest_path: manifest}
    if cache_path.is_file():
        cache = read_json(cache_path)
        artifacts = cache.get('artifacts')
        bindings = cache.get('reuse_bindings')
        if isinstance(artifacts, dict) and isinstance(bindings, dict) and isinstance(artifacts.get(source_slot), dict):
            selection = copy.deepcopy(artifacts[source_slot])
            selection['template_text'] = target_text
            artifacts[target_slot] = selection
            candidates = _cover_candidates(read_json(package_root / 'REDACTED_1297' / 'materials.json'))
            selected_ids = _cover_selected_candidate_ids(selection)
            bindings[target_slot] = {'slot_input': _cover_slot_projection(package_root, target_slot, _cover_template_projection(read_json(SERIES_TEMPLATE))), 'selected_candidates': {value: _cover_candidate_projection(candidates[value]) for value in selected_ids if value in candidates}}
            cache.setdefault('output_scope', {})['requested_slots'] = sorted(requested)
            writes[cache_path] = cache
    write_json_batch(writes, allowed_root=package_root)
    return {'output_path': source['output_path'], 'REDACTED_1761': str(target_receipt_path), 'cover_render_identity': render_identity, 'reused': True, 'reused_from_slot': source_slot}

def imagegen_cover_prompt(generation_scope: str, store_label: str, food_count: int, *, transport_mode: str='direct', person_role: str | None=None) -> str:
    if transport_mode == 'food_reference_board':
        input_order = f'REDACTED_1831{food_count}REDACTED_1832'
    else:
        input_order = f'REDACTED_1833{food_count + 2}REDACTED_1834'
    return generation_scope + input_order + f'REDACTED_1835{store_label}REDACTED_255' + 'REDACTED_1836' + (f'REDACTED_1837{COVER_PEOPLE[person_role]}REDACTED_1838' if person_role in COVER_PEOPLE else '')

def _food_reference_board(package_root: Path, slot: str, food_frames: list[Path], *, previous_binding: dict[str, Any] | None=None) -> tuple[dict[str, Any], dict[str, Any]]:
    source_states = [{'role': 'food_frame', **_file_state(path)} for path in food_frames]
    previous_transport = previous_binding.get('imagegen_transport') if isinstance(previous_binding, dict) else None
    if isinstance(previous_transport, dict) and previous_transport.get('mode') == 'food_reference_board' and (previous_transport.get('source_inputs') == source_states):
        previous_output = previous_transport.get('output')
        if isinstance(previous_output, dict):
            previous_path = Path(str(previous_output.get('path', ''))).resolve()
            if previous_path.is_file() and _matches_registered_output(previous_path, previous_output):
                return ({'role': 'food_reference_board', **copy.deepcopy(previous_output)}, copy.deepcopy(previous_transport))
    columns = 2 if len(food_frames) <= 4 else 3
    rows = (len(food_frames) + columns - 1) // columns
    cell_size = 768
    board = Image.new('RGB', (columns * cell_size, rows * cell_size), color=(28, 24, 20))
    for index, path in enumerate(food_frames):
        with Image.open(path) as image:
            contained = ImageOps.contain(image.convert('RGB'), (cell_size, cell_size), Image.Resampling.LANCZOS)
        x = index % columns * cell_size + (cell_size - contained.width) // 2
        y = index // columns * cell_size + (cell_size - contained.height) // 2
        board.paste(contained, (x, y))
    board_dir = package_root / 'QA' / 'REDACTED_1751' / 'REDACTED_1839'
    board_dir.mkdir(parents=True, exist_ok=True)
    output = board_dir / f'{slot}_food_reference_board.png'
    temporary = output.with_name(output.stem + '.writing.png')
    board.save(temporary, format='PNG', optimize=True)
    temporary.replace(output)
    output_state = _file_state(output)
    transport = {'mode': 'food_reference_board', 'reason': 'REDACTED_1840', 'max_referenced_images': IMAGEGEN_MAX_REFERENCED_IMAGES, 'tile_order': 'left_to_right_top_to_bottom', 'source_inputs': source_states, 'output': output_state}
    return ({'role': 'food_reference_board', **output_state}, transport)

def prepare_imagegen_cover_selection(package_root: Path, package_name: str, slots: list[str], *, person_candidate_id: str='', food_candidate_ids: list[str], food_reference_paths: list[Path] | None=None, store_candidate_id: str, food_mode: str='single_dishes', person_role: str='', person_note: str='', person_reference: Path | None=None, user_quote: str='', store_label: str='') -> dict[str, Any]:
    food_reference_paths = list(food_reference_paths or [])
    if not slots or any((required_cover_person(slot, package_root) != person_role for slot in slots)) or (not person_note.strip()):
        raise CoverError('REDACTED_1841')
    if person_role == 'actual_speaker' and (person_reference is not None or not person_candidate_id or len(slots) != 1):
        raise CoverError('REDACTED_1842')
    if food_candidate_ids and food_reference_paths:
        raise CoverError('REDACTED_1843')
    materials = read_json(package_root / 'REDACTED_1297' / 'materials.json')
    food_reference_states = _package_food_reference_states(package_root, materials, food_reference_paths, food_mode) if food_reference_paths else []
    food_candidate_ids = validate_cover_food_inputs(food_mode, food_candidate_ids) if food_candidate_ids else []
    if not food_candidate_ids and (not food_reference_states):
        raise CoverError('REDACTED_1844')
    store_label = store_label.strip()
    user_quote = user_quote.strip()
    if store_label and (not user_quote or store_label not in user_quote):
        raise CoverError('REDACTED_1845')
    if user_quote and (not store_label) and (len(slots) != 1 or person_role != 'coco' or person_reference is None):
        raise CoverError('REDACTED_1846')
    reference_state = _file_state(person_reference.expanduser().resolve()) if person_reference is not None else None
    person_selection = {'person': person_candidate_id or '', 'food': food_candidate_ids, 'store_identity': store_candidate_id}
    if reference_state is not None:
        person_selection['person_reference'] = reference_state
    if user_quote and (not store_label):
        person_selection['person_reference_authorization'] = {'package_root': str(package_root.resolve()), 'slot': slots[0], 'reference': copy.deepcopy(reference_state), 'user_quote': user_quote}
    elif person_role == 'coco' and reference_state is not None:
        if reference_state != _registered_public_person_reference('coco'):
            raise CoverError('REDACTED_1847')
        person_selection['person_reference_authorization'] = {'package_root': str(package_root.resolve()), 'slot': slots[0], 'reference': copy.deepcopy(reference_state), 'authorization_basis': 'registered_public_identity_reference'}
    if food_reference_states:
        person_selection['food_references'] = copy.deepcopy(food_reference_states)
    selected_ids = _cover_selected_candidate_ids(person_selection)
    if len(set(selected_ids)) != len(selected_ids):
        raise CoverError('REDACTED_1848')
    candidates = _cover_selection_candidates(package_root, slots[0], materials, person_selection, preparing=True)
    missing = [value for value in selected_ids if value not in candidates]
    if missing:
        raise CoverError(f'REDACTED_1849{missing}')
    person = candidates.get(person_candidate_id)
    for slot in slots:
        _validate_coco_action_source(package_root, slot, person, person_selection)
    foods = [candidates[value] for value in food_candidate_ids]
    store = candidates[store_candidate_id]
    if person is not None and person_role != 'coco' and (not set(person.get('allowed_roles', [])) & {'speaker_base', 'aroll'}):
        raise CoverError('REDACTED_1850')
    if any(('proof' not in row.get('allowed_roles', []) for row in foods)):
        raise CoverError('REDACTED_1851')
    store_review = store.get('store_identity_review')
    observed_store_label = str(store_review.get('visible_store_name', '') if isinstance(store_review, dict) else '').strip()
    if not observed_store_label and (not store_label):
        raise CoverError('REDACTED_1852')
    if observed_store_label and 'REDACTED_502' not in observed_store_label and store_label and (observed_store_label != store_label):
        raise CoverError('REDACTED_1853')
    template = _cover_template_projection(read_json(SERIES_TEMPLATE))
    cache_path = package_root / 'REDACTED_1301' / 'cover-selection.json'
    cache = read_json(cache_path) if cache_path.is_file() else {'schema_version': 1, 'package_name': package_name, 'artifacts': {}, 'reuse_bindings': {}, 'output_scope': {}}
    if store_label:
        cache['store_label_authorization'] = {'store_label': store_label, 'user_quote': user_quote, 'authorization_basis': 'explicit_user_confirmation'}
    artifacts = cache.setdefault('artifacts', {})
    bindings = cache.setdefault('reuse_bindings', {})
    input_paths: dict[str, Any] = {}
    for slot in slots:
        previous_binding = copy.deepcopy(bindings.get(slot))
        slot_input = _cover_slot_projection(package_root, slot, template, fallback_store_label=store_label or package_name, selected_store_candidate_id=store_candidate_id)
        text = slot_input['cover_text']
        if store_label:
            text['store_label'] = store_label
        if not text['store_label']:
            raise CoverError(f'{slot}REDACTED_1854')
        selection = {**copy.deepcopy(person_selection), 'food_mode': food_mode, 'food': list(food_candidate_ids), **({'food_references': copy.deepcopy(food_reference_states)} if food_reference_states else {}), 'store_identity': store_candidate_id, **({'store_label_authorization': copy.deepcopy(cache['store_label_authorization'])} if store_label else {}), 'selection_reason': 'REDACTED_1855', 'template_text': text}
        artifacts[slot] = selection
        bindings[slot] = {'slot_input': slot_input, 'selected_candidates': {value: _cover_candidate_projection(candidates[value]) for value in selected_ids}, 'source_files': [_file_state((package_root / source_id).resolve()) for source_id in sorted({str(candidates[value]['source_id']) for value in selected_ids})] + copy.deepcopy(food_reference_states)}
        person_frame = Path(reference_state['path']) if reference_state is not None else cached_media_frame(package_root, str(person['source_id']), (int(person['source_start_us']) + int(person['source_end_us'])) // 2)
        selection['person_assignment'] = _person_assignment(slot, person_role, person_frame, person_note, package_root)
        validate_cover_person(package_root, slot, {'person_assignment': selection['person_assignment'], 'inputs': [{'role': 'person_frame', **_file_state(person_frame)}]}, require_review=False)
        food_frames = [cached_media_frame(package_root, str(row['source_id']), (int(row['source_start_us']) + int(row['source_end_us'])) // 2) for row in foods] if foods else [Path(str(row['path'])) for row in food_reference_states]
        store_frame = cached_media_frame(package_root, str(store['source_id']), (int(store['source_start_us']) + int(store['source_end_us'])) // 2)
        source_reference_inputs = [{'role': 'layout_reference', **_file_state(LAYOUT_REFERENCE)}, {'role': 'person_frame', **_file_state(person_frame)}, *[{'role': 'food_frame', **_file_state(path)} for path in food_frames]]
        if len(source_reference_inputs) > IMAGEGEN_MAX_REFERENCED_IMAGES:
            food_board, imagegen_transport = _food_reference_board(package_root, slot, food_frames, previous_binding=previous_binding if isinstance(previous_binding, dict) else None)
            ordered_inputs = [copy.deepcopy(source_reference_inputs[0]), copy.deepcopy(source_reference_inputs[1]), food_board]
        else:
            ordered_inputs = copy.deepcopy(source_reference_inputs)
            imagegen_transport = {'mode': 'direct', 'max_referenced_images': IMAGEGEN_MAX_REFERENCED_IMAGES}
        prompt = imagegen_cover_prompt(str(template['generation_prompt']), text['store_label'], len(food_frames), transport_mode=str(imagegen_transport['mode']), person_role=person_role)
        request = {'prompt': prompt, 'referenced_image_paths': [row['path'] for row in ordered_inputs], 'transparent_background': False}
        bindings[slot]['imagegen_inputs'] = ordered_inputs
        bindings[slot]['source_reference_inputs'] = source_reference_inputs
        bindings[slot]['imagegen_transport'] = imagegen_transport
        bindings[slot]['imagegen_request'] = request
        input_paths[slot] = {'layout_reference': str(LAYOUT_REFERENCE), 'person_frame': str(person_frame), 'food_frames': [str(path) for path in food_frames], 'store_identity_frame': str(store_frame), 'template_text': text, 'imagegen_transport': copy.deepcopy(imagegen_transport), 'imagegen': request}
    cache['output_scope'] = {'requested_slots': list(slots), 'written_slots': list(slots)}
    write_json_batch({cache_path: cache}, allowed_root=package_root / 'REDACTED_1301')
    return {'ok': True, 'selection_cache': str(cache_path), 'slots': input_paths}

def register_imagegen_cover(package_root: Path, package_name: str, slot: str, generated_path: Path, template_text: dict[str, str], *, imagegen_input_paths: list[Path]) -> dict[str, Any]:
    package_root = package_root.resolve()
    generated_path = generated_path.resolve()
    if not generated_path.is_file():
        raise CoverError(f'REDACTED_1856{generated_path}')
    with Image.open(generated_path) as image:
        width, height = image.size
        if abs(width / height - 3 / 4) > 0.002:
            raise CoverError(f'{slot}REDACTED_1857{width}x{height}')
        image.verify()
    normalized_text = {key: str(template_text.get(key, '')).strip() for key in ('value_kicker', 'main_headline', 'store_label')}
    if normalized_text['value_kicker'] or normalized_text['main_headline'] or (not normalized_text['store_label']):
        raise CoverError(f'{slot}REDACTED_1858')
    cache_path = package_root / 'REDACTED_1301' / 'cover-selection.json'
    if not cache_path.is_file():
        raise CoverError('REDACTED_1859')
    cache = read_json(cache_path)
    artifacts = cache.get('artifacts')
    if not isinstance(artifacts, dict) or not isinstance(artifacts.get(slot), dict):
        raise CoverError(f'{slot}REDACTED_1860')
    selection = copy.deepcopy(artifacts[slot])
    if selection.get('template_text') != normalized_text:
        raise CoverError(f'{slot}REDACTED_1861')
    materials = read_json(package_root / 'REDACTED_1297' / 'materials.json')
    food_references = selection.get('food_references', [])
    if food_references:
        if selection.get('food'):
            raise CoverError(f'{slot}REDACTED_1862')
        current_food_references = _package_food_reference_states(package_root, materials, [Path(str(row.get('path', ''))) for row in food_references], str(selection.get('food_mode', '')))
        if current_food_references != food_references:
            raise CoverError(f'{slot}REDACTED_1863')
    else:
        selection['food'] = validate_cover_food_inputs(str(selection.get('food_mode', '')), selection.get('food'))
    request = _prepared_imagegen_request(package_root, slot, materials)
    if [str(path.expanduser().resolve()) for path in imagegen_input_paths] != request['referenced_image_paths']:
        raise CoverError(f'{slot}REDACTED_1864')
    candidates = _cover_selection_candidates(package_root, slot, materials, selection, preparing=True)
    selected_ids = _cover_selected_candidate_ids(selection)
    if any((value not in candidates for value in selected_ids)):
        raise CoverError(f'{slot}REDACTED_1865')
    person = candidates.get(selection.get('person'))
    foods = [candidates[value] for value in selection['food']]
    store = candidates[selected_ids[-1]]
    source_frames = {**({'person': {'frame_at_us': (int(person['source_start_us']) + int(person['source_end_us'])) // 2}} if person is not None else {}), **{f'food_{index}': {'frame_at_us': (int(candidate['source_start_us']) + int(candidate['source_end_us'])) // 2} for index, candidate in enumerate(foods, start=1)}, 'store_identity': {'frame_at_us': (int(store['source_start_us']) + int(store['source_end_us'])) // 2}}
    prepared_binding = cache['reuse_bindings'][slot]
    actual_inputs = copy.deepcopy(prepared_binding['imagegen_inputs'])
    source_reference_inputs = copy.deepcopy(prepared_binding.get('source_reference_inputs', actual_inputs))
    person_input = next((row for row in source_reference_inputs if row.get('role') == 'person_frame'))
    food_inputs = [row for row in source_reference_inputs if row.get('role') == 'food_frame']
    person_frame = Path(str(person_input['path']))
    food_frames = [Path(str(row['path'])) for row in food_inputs]
    output = package_root / 'REDACTED_1749' / 'REDACTED_1750' / f'{slot}_{package_name}REDACTED_1764'
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.stem + '.imagegen-registering.png')
    with Image.open(generated_path) as image:
        normalized_image = image.convert('RGB').resize((1080, 1440), Image.Resampling.LANCZOS)
        normalized_image.save(temporary, format='PNG', optimize=True)
    temporary.replace(output)
    receipt_path = package_root / 'QA' / 'REDACTED_1751' / (output.name + '.imagegen.json')
    receipt = {'schema_version': 4, 'tool': 'image_gen', 'slot': slot, 'series_id': SERIES_ID, 'template_text': normalized_text, 'generation_prompt': request['prompt'], 'generation_person_role': selection['person_assignment']['role'], 'cover_render_identity': _cover_render_identity(template_text=normalized_text, person_frame=person_frame, food_frames=food_frames, store_candidate=store, package_root=package_root), 'output': _file_state(output), 'inputs': actual_inputs, 'source_reference_inputs': source_reference_inputs, 'imagegen_transport': copy.deepcopy(prepared_binding.get('imagegen_transport', {'mode': 'direct', 'max_referenced_images': IMAGEGEN_MAX_REFERENCED_IMAGES})), 'contract_inputs': [{'role': 'series_template', **_file_state(SERIES_TEMPLATE)}], 'selection_references': [{'role': 'store_identity', 'usage': 'identity_reference_not_composited_pixel_source', 'visual_candidate_id': store['candidate_id'], **_file_state((package_root / str(store['source_id'])).resolve())}], 'source_candidates': {'person': person['candidate_id'] if person is not None else '', **({'person_reference': copy.deepcopy(selection['person_reference'])} if person is None else {}), **({'person_reference_authorization': copy.deepcopy(selection['person_reference_authorization'])} if 'person_reference_authorization' in selection else {}), **({'store_label_authorization': copy.deepcopy(selection['store_label_authorization'])} if 'store_label_authorization' in selection else {}), 'food_mode': selection['food_mode'], 'food': [item['candidate_id'] for item in foods], **({'food_references': copy.deepcopy(food_references)} if food_references else {}), 'store_identity': store['candidate_id']}, 'source_frames': source_frames, 'person_assignment': copy.deepcopy(selection['person_assignment']), 'selection_reason': selection.get('selection_reason', ''), 'created_at': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    cache['artifacts'][slot] = selection
    bindings = cache.setdefault('reuse_bindings', {})
    template_projection = _cover_template_projection(read_json(SERIES_TEMPLATE))
    bindings[slot] = {'slot_input': _cover_slot_projection(package_root, slot, template_projection), 'selected_candidates': {value: _cover_candidate_projection(candidates[value]) for value in selected_ids}, 'imagegen_inputs': copy.deepcopy(actual_inputs), 'source_reference_inputs': copy.deepcopy(source_reference_inputs), 'imagegen_transport': copy.deepcopy(receipt['imagegen_transport']), 'imagegen_request': copy.deepcopy(request), 'source_files': copy.deepcopy(bindings[slot]['source_files'])}
    manifest_path = current_cover_manifest_path(package_root)
    requested_slots = cache.get('output_scope', {}).get('requested_slots', [])
    current_slots = set(requested_slots) if isinstance(requested_slots, list) else {slot}
    current_slots.add(slot)
    manifest_slots: dict[str, Any] = {}
    if manifest_path.is_file():
        previous_manifest = read_json(manifest_path)
        if isinstance(previous_manifest.get('slots'), dict):
            manifest_slots.update(previous_manifest['slots'])
    manifest_slots[slot] = {'cover': str(output), 'REDACTED_1527': str(receipt_path)}
    manifest = {'schema_version': 1, 'package_name': package_name, 'output_scope': {'requested_slots': sorted(current_slots), 'written_slots': [slot]}, 'slots': manifest_slots}
    write_json_batch({cache_path: cache, receipt_path: receipt, manifest_path: manifest}, allowed_root=package_root)
    return {'ok': True, 'slot': slot, 'cover': str(output), 'REDACTED_1527': str(receipt_path), 'tool': 'image_gen'}

def record_imagegen_cover_review(package_root: Path, slot: str, *, checks: dict[str, bool], observations: str) -> dict[str, Any]:
    package_root = package_root.resolve()
    manifest = read_json(current_cover_manifest_path(package_root))
    entry = manifest.get('slots', {}).get(slot)
    if not isinstance(entry, dict) or not entry.get('REDACTED_1527'):
        raise CoverError(f'{slot}REDACTED_1866')
    receipt_path = Path(str(entry['REDACTED_1527'])).resolve()
    receipt = read_json(receipt_path)
    if receipt.get('tool') != 'image_gen':
        raise CoverError(f'{slot}REDACTED_1867')
    if not receipt.get('person_assignment'):
        cache_path = package_root / 'REDACTED_1736'
        assignment = read_json(cache_path).get('artifacts', {}).get(slot, {}).get('person_assignment') if cache_path.is_file() else None
        if not assignment:
            raise CoverError(f'{slot}REDACTED_1868')
        receipt['person_assignment'] = copy.deepcopy(assignment)
    validate_cover_person(package_root, slot, receipt, require_review=False)
    output = Path(str(receipt.get('output', {}).get('path', ''))).resolve()
    if not output.is_file() or not _matches_registered_output(output, receipt.get('output')):
        raise CoverError(f'{slot}REDACTED_1869')
    if set(checks) != set(IMAGEGEN_COLLAGE_CHECKS) or not observations.strip():
        raise CoverError('REDACTED_1870')
    for item in [*receipt.get('inputs', []), *receipt.get('source_reference_inputs', []), *receipt.get('contract_inputs', [])]:
        if not isinstance(item, dict):
            raise CoverError('REDACTED_1871')
        path = Path(str(item.get('path', ''))).resolve()
        if not path.is_file() or not _matches_registered_output(path, item):
            raise CoverError(f'REDACTED_1872{path}')
    receipt['collage_review'] = {'schema_version': IMAGEGEN_COLLAGE_REVIEW_VERSION, **checks, 'observations': observations.strip(), 'output': copy.deepcopy(receipt['output']), 'reviewed_at': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    write_json_batch({receipt_path: receipt}, allowed_root=package_root)
    return {'ok': True, 'slot': slot, 'REDACTED_1527': str(receipt_path), 'review_passed': all((value is True for value in checks.values()))}

def _matches_registered_output(path: Path, state: Any) -> bool:
    return _registered_file_state_matches(path, state)

def main(argv: list[str] | None=None) -> int:
    parser = argparse.ArgumentParser(description='REDACTED_1873')
    parser.add_argument('REDACTED_1549', required=True)
    parser.add_argument('REDACTED_1550')
    parser.add_argument('REDACTED_1551', action='append', default=[])
    action = parser.add_mutually_exclusive_group()
    action.add_argument('REDACTED_1874', action='store_true')
    action.add_argument('REDACTED_1875', action='store_true', help='REDACTED_1876')
    action.add_argument('REDACTED_1877', action='store_true')
    parser.add_argument('REDACTED_1878', action='append', default=[])
    action.add_argument('REDACTED_1879', type=Path, help='REDACTED_1880')
    action.add_argument('REDACTED_1881', action='store_true')
    parser.add_argument('REDACTED_1882', type=Path, action='append', default=[], help='REDACTED_1883')
    parser.add_argument('REDACTED_1884', action='append', choices=(*IMAGEGEN_COLLAGE_CHECKS, *product_cover.CHECKS), default=[])
    parser.add_argument('REDACTED_1885', action='append', choices=(*IMAGEGEN_COLLAGE_CHECKS, *product_cover.CHECKS), default=[])
    parser.add_argument('REDACTED_1886', default='')
    person_input = parser.add_mutually_exclusive_group()
    person_input.add_argument('REDACTED_1887')
    person_input.add_argument('REDACTED_1888', type=Path, help='REDACTED_1889')
    parser.add_argument('REDACTED_1890', choices=tuple(COVER_PEOPLE))
    parser.add_argument('REDACTED_1891', default='', help='REDACTED_1892')
    parser.add_argument('REDACTED_1893', action='append', default=[])
    parser.add_argument('REDACTED_1894', type=Path, action='append', default=[], help='REDACTED_1895')
    parser.add_argument('REDACTED_1896', choices=tuple(COVER_FOOD_INPUT_COUNTS), default='single_dishes')
    parser.add_argument('REDACTED_1897')
    parser.add_argument('REDACTED_1898', type=Path)
    action.add_argument('REDACTED_1899')
    action.add_argument('REDACTED_1900', type=Path)
    parser.add_argument('REDACTED_1901')
    parser.add_argument('REDACTED_1902')
    parser.add_argument('REDACTED_1903', action='store_true', help='REDACTED_1904')
    args = parser.parse_args(argv)
    package_root, package_name = resolve_package(args.package_root, args.package_name)
    slots = resolve_dynamic_slots(package_root, args.slot)
    try:
        from scripts.aheng_runtime import package_operation_lease
    except ImportError:
        from aheng_runtime import package_operation_lease
    is_product = product_cover.uses_subject_cover(package_root)
    if is_product and (args.prepare_product_selection or args.register_imagegen or args.review_imagegen):
        if len(slots) != 1:
            raise CoverError('REDACTED_1905')
        with package_operation_lease(f'{package_name}REDACTED_1906', 'REDACTED_1907'):
            if args.prepare_product_selection:
                result = product_cover.prepare(package_root, package_name, slots[0], args.product_candidate, args.store_candidate)
            elif args.register_imagegen:
                result = product_cover.register(package_root, package_name, slots[0], args.register_imagegen, args.imagegen_input, replace_existing=args.replace_existing_cover)
            else:
                passed, failed = (set(args.review_check), set(args.review_failed_check))
                if passed & failed or passed | failed != set(product_cover.CHECKS):
                    raise CoverError('REDACTED_1908')
                result = product_cover.review(package_root, slots[0], {key: key in passed for key in product_cover.CHECKS}, args.review_note)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.assign_person_role:
        if len(slots) != 1:
            raise CoverError('REDACTED_1909')
        with package_operation_lease(f'{package_name}REDACTED_1906', 'REDACTED_1910'):
            result = register_cover_person_assignment(package_root, slots[0], args.person_role, args.user_quote or '', args.person_note)
    elif args.register_imagegen:
        if len(slots) != 1 or not args.imagegen_input:
            raise CoverError('REDACTED_1911')
        with package_operation_lease(f'{package_name}REDACTED_1906', 'REDACTED_1912'):
            selection = read_json(package_root / 'REDACTED_1301' / 'cover-selection.json')['artifacts'][slots[0]]
            result = register_imagegen_cover(package_root, package_name, slots[0], args.register_imagegen, selection['template_text'], imagegen_input_paths=args.imagegen_input)
    elif args.review_imagegen:
        if len(slots) != 1 or not args.review_note.strip():
            raise CoverError('REDACTED_1913')
        passed, failed = (set(args.review_check), set(args.review_failed_check))
        if passed & failed or passed | failed != set(IMAGEGEN_COLLAGE_CHECKS):
            raise CoverError('REDACTED_1914')
        with package_operation_lease(f'{package_name}REDACTED_1906', 'REDACTED_1915'):
            result = record_imagegen_cover_review(package_root, slots[0], checks={name: name in passed for name in IMAGEGEN_COLLAGE_CHECKS}, observations=args.review_note)
    elif args.selected_cover:
        if len(slots) != 1 or not args.user_quote or (not args.store_label):
            raise CoverError('REDACTED_1916')
        with package_operation_lease(f'{package_name}REDACTED_1906', 'cover'):
            result = register_selected_cover(package_root, package_name, slots[0], args.selected_cover, user_quote=args.user_quote, store_label=args.store_label, replace_existing=args.replace_existing_cover, person_role=args.person_role, person_note=args.person_note, person_reviewed='assigned_person_matches_reference' in args.review_check)
    elif args.reuse_source_root or args.reuse_source_slot:
        if not args.reuse_source_root or not args.reuse_source_slot or len(slots) != 1:
            raise CoverError('REDACTED_1917')
        with package_operation_lease(f'{package_name}REDACTED_1906', 'REDACTED_1918'):
            result = reuse_current_cover_for_slot(package_root, package_name, args.reuse_source_slot, slots[0], source_package_root=args.reuse_source_root)
    elif args.prepare_imagegen_selection:
        if not (args.person_candidate or args.person_reference) or not args.store_candidate:
            raise CoverError('REDACTED_1919')
        with package_operation_lease(f'{package_name}REDACTED_1906', 'REDACTED_1920'):
            result = prepare_imagegen_cover_selection(package_root, package_name, slots, person_candidate_id=args.person_candidate or '', person_reference=args.person_reference, food_candidate_ids=args.food_candidate, food_reference_paths=args.food_reference, store_candidate_id=args.store_candidate, food_mode=args.food_mode, person_role=args.person_role, person_note=args.person_note, user_quote=args.user_quote or '', store_label=args.store_label or '')
    else:
        result = generate_covers(package_root, package_name, slots)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (CoverError, OSError, ValueError, KeyError) as exc:
        raise SystemExit(str(exc)) from exc
