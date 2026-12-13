from __future__ import annotations
import copy
from pathlib import Path
from PIL import Image
try:
    from scripts.aheng_editorial_profile import current_profile, source_state, apply_profile_materials
    from scripts.aheng_phase_common import read_json
    from scripts.aheng_stage_contracts import write_json_batch
    from scripts.aheng_media_inputs import cached_media_frame
    from scripts.material_source import validate_store_identity_review
except ImportError:
    from aheng_editorial_profile import current_profile, source_state, apply_profile_materials
    from aheng_phase_common import read_json
    from aheng_stage_contracts import write_json_batch
    from aheng_media_inputs import cached_media_frame
    from material_source import validate_store_identity_review
MODE = 'eyewear_product_v1'
SUBJECT_MODE = 'observed_subject_v1'
MODES = {MODE, SUBJECT_MODE}
CHECKS = ('actual_products_preserved', 'store_name_correct', 'no_excluded_information', 'layout_legible', 'inspected_output')

def manifest_path(root):
    try:
        from scripts.aheng_cover import current_cover_manifest_path
    except ImportError:
        from aheng_cover import current_cover_manifest_path
    return current_cover_manifest_path(root)

def uses_subject_cover(root):
    if current_profile(root).get('domain') == 'eyewear':
        return True
    materials = apply_profile_materials(root, read_json(root / 'REDACTED_2244'))
    usable = [row for row in materials.get('visual_candidates', []) if row.get('usability') != 'reject' and row.get('allowed_roles')]
    food_count = sum((row.get('content_focus') == 'food_or_preparation_action' for row in usable))
    non_food_count = len(usable) - food_count
    return bool(usable) and (food_count == 0 or non_food_count >= food_count * 8)

def require_profile(root, saved=None):
    profile = current_profile(root)
    if profile.get('domain') == 'eyewear':
        return profile
    if not uses_subject_cover(root):
        raise ValueError('REDACTED_4358')
    if saved is None:
        return {'domain': 'observed_subject', 'store_name': '', 'store_reference': None}
    if saved.get('domain') != 'observed_subject':
        raise ValueError('REDACTED_4359')
    candidate_id = saved.get('store_candidate_id')
    if not candidate_id:
        if saved.get('store_name') or saved.get('store_reference'):
            raise ValueError('REDACTED_4360')
        return copy.deepcopy(saved)
    materials = apply_profile_materials(root, read_json(root / 'REDACTED_2244'))
    row = next((r for r in materials['visual_candidates'] if r['candidate_id'] == candidate_id and r.get('usability') != 'reject' and r.get('allowed_roles')), None)
    if row is None:
        raise ValueError('REDACTED_4361')
    observed = validate_store_identity_review(row, candidate_id)
    if saved.get('store_name') != observed['visible_store_name'] or saved.get('store_source') != source_state(root / row['source_id']) or saved.get('store_range') != [row['source_start_us'], row['source_end_us']] or (source_state(Path(saved['store_reference']['path'])) != saved['store_reference']):
        raise ValueError('REDACTED_4362')
    return copy.deepcopy(saved)

def prepare(root, package_name, slot, candidate_ids, store_candidate_id=None):
    profile = require_profile(root)
    materials = apply_profile_materials(root, read_json(root / 'REDACTED_2244'))
    pool = {r['candidate_id']: r for r in materials['visual_candidates'] if r.get('usability') != 'reject' and r.get('allowed_roles')}
    if not 1 <= len(candidate_ids) <= 3 or len(set(candidate_ids)) != len(candidate_ids):
        raise ValueError('REDACTED_4363')
    inputs, sources = ([], [])
    for identity in candidate_ids:
        row = pool[identity]
        path = cached_media_frame(root, row['source_id'], (row['source_start_us'] + row['source_end_us']) // 2)
        inputs.append(source_state(Path(path)))
        sources.append({'candidate_id': identity, 'source': source_state(root / row['source_id']), 'source_start_us': row['source_start_us'], 'source_end_us': row['source_end_us']})
    mode = MODE if profile['domain'] == 'eyewear' else SUBJECT_MODE
    if mode == SUBJECT_MODE and store_candidate_id:
        row = pool[store_candidate_id]
        observed = validate_store_identity_review(row, store_candidate_id)
        frame = cached_media_frame(root, row['source_id'], (row['source_start_us'] + row['source_end_us']) // 2)
        profile.update(store_candidate_id=store_candidate_id, store_name=observed['visible_store_name'], store_reference=source_state(Path(frame)), store_source=source_state(root / row['source_id']), store_range=[row['source_start_us'], row['source_end_us']])
        inputs.append(profile['store_reference'])
    prompt = 'REDACTED_4364' + (f"REDACTED_4365{profile['store_name']}REDACTED_4366" if profile['store_name'] else 'REDACTED_4367') + 'REDACTED_4368'
    if mode == SUBJECT_MODE:
        title = f"REDACTED_4365{profile['store_name']}REDACTED_4366" if profile['store_name'] else 'REDACTED_4369'
        prompt = 'REDACTED_4370' + title + 'REDACTED_4371'
    path = root / 'REDACTED_1736'
    cache = read_json(path) if path.is_file() else {'schema_version': 1, 'artifacts': {}, 'reuse_bindings': {}}
    selection = {'mode': mode, 'profile': profile, 'inputs': inputs, 'sources': sources, 'imagegen': {'prompt': prompt, 'referenced_image_paths': [r['path'] for r in inputs], 'transparent_background': False}}
    cache.setdefault('artifacts', {})[slot] = selection
    write_json_batch({path: cache}, allowed_root=root)
    return {'ok': True, 'slot': slot, **selection}

def prepared(root, slot):
    selection = read_json(root / 'REDACTED_1736')['artifacts'][slot]
    expected_mode = MODE if current_profile(root).get('domain') == 'eyewear' else SUBJECT_MODE
    if selection.get('mode') != expected_mode or selection['profile'] != require_profile(root, selection['profile']):
        raise ValueError('REDACTED_4372')
    for row in [*selection['inputs'], *(r['source'] for r in selection['sources'])]:
        if source_state(Path(row['path'])) != row:
            raise ValueError('REDACTED_4373')
    return selection

def register(root, package_name, slot, generated_path, actual_inputs, *, replace_existing=False):
    selection = prepared(root, slot)
    if [str(p.resolve()) for p in actual_inputs] != selection['imagegen']['referenced_image_paths']:
        raise ValueError('REDACTED_4374')
    mp = manifest_path(root)
    manifest = read_json(mp) if mp.is_file() else {'schema_version': 1, 'package_name': package_name, 'slots': {}}
    previous = manifest.get('slots', {}).get(slot)
    base_output = root / 'REDACTED_4375' / f'{slot}_{package_name}REDACTED_1764'
    base_receipt = root / 'REDACTED_4376' / (base_output.name + '.imagegen.json')
    supersedes = None
    if isinstance(previous, dict):
        if not replace_existing:
            raise ValueError('REDACTED_4377')
        previous_cover = Path(str(previous.get('cover', ''))).resolve()
        previous_receipt = Path(str(previous.get('REDACTED_1527', ''))).resolve()
        try:
            previous_cover.relative_to(root.resolve())
            previous_receipt.relative_to(root.resolve())
        except ValueError as exc:
            raise ValueError('REDACTED_4378') from exc
        if not previous_cover.is_file() or not previous_receipt.is_file():
            raise ValueError('REDACTED_4379')
        supersedes = {'manifest_entry': copy.deepcopy(previous), 'cover': source_state(previous_cover), 'REDACTED_1527': source_state(previous_receipt)}
        revision = 2
        while True:
            output = root / 'REDACTED_4375' / f'{slot}_{package_name}REDACTED_1766{revision}REDACTED_1010'
            receipt_path = root / 'REDACTED_4376' / (output.name + '.imagegen.json')
            if not output.exists() and (not receipt_path.exists()):
                break
            revision += 1
    else:
        if base_output.exists() or base_receipt.exists():
            raise ValueError('REDACTED_4380')
        output, receipt_path = (base_output, base_receipt)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.stem + '.imagegen-registering.png')
    with Image.open(generated_path) as image:
        image.convert('RGB').resize((1080, 1440), Image.Resampling.LANCZOS).save(temporary)
    temporary.replace(output)
    identity = {'mode': selection['mode'], 'inputs': copy.deepcopy(selection['inputs']), 'store_reference': selection['profile']['store_reference']}
    receipt = {'schema_version': 4, 'tool': 'image_gen', 'cover_mode': selection['mode'], 'slot': slot, 'package_root': str(root.resolve()), **copy.deepcopy(selection), 'generated_source': source_state(generated_path), 'output': source_state(output), 'template_text': {'store_label': selection['profile']['store_name'], 'value_kicker': '', 'main_headline': ''}, 'cover_render_identity': identity, **({'supersedes': supersedes} if supersedes else {})}
    manifest.setdefault('slots', {})
    manifest['slots'][slot] = {'cover': str(output), 'REDACTED_1527': str(receipt_path)}
    write_json_batch({receipt_path: receipt, mp: manifest}, allowed_root=root)
    return {'ok': True, 'cover': str(output), 'REDACTED_1527': str(receipt_path), 'replaced_existing': supersedes is not None}

def validate(root, slot, plan_cover=None, *, require_review=True):
    entry = read_json(manifest_path(root))['slots'][slot]
    receipt = read_json(Path(entry['REDACTED_1527']))
    expected_mode = MODE if current_profile(root).get('domain') == 'eyewear' else SUBJECT_MODE
    if receipt.get('cover_mode') != expected_mode or receipt.get('tool') != 'image_gen' or receipt.get('slot') != slot or (receipt['profile'] != require_profile(root, receipt['profile'])):
        raise ValueError('REDACTED_4381')
    for row in [receipt['output'], *receipt['inputs'], *(r['source'] for r in receipt['sources'])]:
        if source_state(Path(row['path'])) != row:
            raise ValueError('REDACTED_4382')
    if receipt['template_text']['store_label'] != receipt['profile']['store_name']:
        raise ValueError('REDACTED_4383')
    with Image.open(receipt['output']['path']) as image:
        if image.size != (1080, 1440):
            raise ValueError('REDACTED_4384')
    review = receipt.get('product_review', {})
    if require_review and (not all((review.get(k) is True for k in CHECKS)) or review.get('output') != receipt['output']):
        raise ValueError('REDACTED_4385')
    if plan_cover is not None and (plan_cover.get('mode') != receipt['cover_mode'] or plan_cover.get('output_path') != receipt['output']['path'] or plan_cover.get('brand_label') != receipt['profile']['store_name'] or (plan_cover.get('cover_render_identity') != receipt['cover_render_identity'])):
        raise ValueError('REDACTED_4386')
    return receipt

def reuse(root, package_name, source_slot, target_slot, *, source_root=None):
    root = Path(root).resolve()
    source_root = Path(source_root or root).resolve()
    if source_root != root:
        raise ValueError('REDACTED_4387')
    manifest = read_json(manifest_path(root))
    if target_slot in manifest.get('slots', {}):
        receipt = validate(root, target_slot)
        return {'output_path': receipt['output']['path'], 'REDACTED_1761': manifest['slots'][target_slot]['REDACTED_1527'], 'cover_render_identity': receipt['cover_render_identity'], 'reused': True}
    receipt = copy.deepcopy(validate(root, source_slot))
    source_receipt = manifest['slots'][source_slot]['REDACTED_1527']
    receipt.update(slot=target_slot, reused_from_slot=source_slot, reused_from_receipt=source_receipt)
    target_path = root / 'REDACTED_4376' / f'{target_slot}_{package_name}REDACTED_1830'
    if target_path.exists():
        raise ValueError('REDACTED_4388')
    manifest.setdefault('slots', {})[target_slot] = {'cover': receipt['output']['path'], 'REDACTED_1527': str(target_path)}
    write_json_batch({target_path: receipt, manifest_path(root): manifest}, allowed_root=root)
    validate(root, target_slot)
    return {'output_path': receipt['output']['path'], 'REDACTED_1761': str(target_path), 'cover_render_identity': receipt['cover_render_identity'], 'reused': True}

def review(root, slot, checks, note):
    receipt = validate(root, slot, require_review=False)
    if set(checks) != set(CHECKS) or not note.strip():
        raise ValueError('REDACTED_4389')
    receipt['product_review'] = {**checks, 'observations': note, 'output': receipt['output']}
    path = Path(read_json(manifest_path(root))['slots'][slot]['REDACTED_1527'])
    write_json_batch({path: receipt}, allowed_root=root)
    return {'ok': all(checks.values()), 'REDACTED_1527': str(path)}

def packaging(root, slot, receipt=None):
    r = receipt or validate(root, slot)
    return {'mode': r['cover_mode'], 'enabled': True, 'canvas': {'orientation': 'portrait', 'width_ratio': 3, 'height_ratio': 4}, 'generator': 'image_gen', 'brand_label': r['profile']['store_name'], 'headline': '', 'subtitle': '', 'output_path': r['output']['path'], 'cover_render_identity': r['cover_render_identity']}

def pending_work(root, package_name, slots):
    manifest = read_json(manifest_path(root)) if manifest_path(root).is_file() else {'slots': {}}
    outputs, pending = ({}, {})
    for slot in slots:
        if slot in manifest['slots']:
            try:
                r = validate(root, slot)
                outputs[slot] = {'output_path': r['output']['path'], 'cover': r['output']['path'], 'REDACTED_1761': manifest['slots'][slot]['REDACTED_1527'], 'cover_render_identity': r['cover_render_identity'], 'reused': True}
            except ValueError as exc:
                try:
                    validate(root, slot, require_review=False)
                except ValueError:
                    pending[slot] = {'action': 'prepare_product_selection', 'reason': str(exc), 'replace_existing_cover': True, 'materials_path': str(root / 'REDACTED_2244'), 'previous_cover': copy.deepcopy(manifest['slots'][slot])}
                else:
                    pending[slot] = {'action': 'review_product_cover', 'reason': str(exc), **manifest['slots'][slot]}
        else:
            try:
                selection = prepared(root, slot)
                pending[slot] = {'action': 'generate_imagegen', 'imagegen': selection['imagegen']}
            except (OSError, KeyError, ValueError):
                pending[slot] = {'action': 'prepare_product_selection', 'materials_path': str(root / 'REDACTED_2244')}
    return {'ok': not pending, 'code': 'cover_work_required' if pending else 'covers_ready', 'package_name': package_name, 'slots': slots, 'covers': outputs, 'requested_outputs': outputs, 'pending': pending, 'needs_user_decision': False, 'host_action': 'REDACTED_4390' if pending else None}
