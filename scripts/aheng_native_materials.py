from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from urllib.request import urlopen
import zipfile
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
CACHE = Path('REDACTED_1')
REGISTRY = ROOT / 'REDACTED_2'

def cached_resources():
    rows = {}

    def collect(value):
        if isinstance(value, dict):
            name = value.get('name') or value.get('title')
            if value.get('id') and name and isinstance(value.get('download_info'), dict):
                rows[str(value['id'])] = {**value, 'name': name}
            for child in value.values():
                collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)
    for database in CACHE.glob('REDACTED_3'):
        with sqlite3.connect(database.as_uri() + 'REDACTED_4', uri=True) as connection:
            for body, in connection.execute('REDACTED_5'):
                try:
                    collect(json.loads(body))
                except (ValueError, TypeError):
                    continue
    return rows

def native_bindings():
    from scripts.jianying.plan_builder import _resolve_runtime
    _, sdk = _resolve_runtime()
    bindings = {}
    for kind, animation, category, enum in [('text_style', 'intro', None, sdk.TextIntro), ('text_style', 'outro', None, sdk.TextOutro), ('text_style', 'loop', None, sdk.TextLoopAnim), ('video_effect', None, 'video_effect', sdk.VideoSceneEffectType), ('video_effect', None, 'face_effect', sdk.VideoCharacterEffectType)]:
        for item in enum:
            bindings.setdefault(item.value.resource_id, []).append({'kind': kind, 'name': item.name, 'effect_category': category, 'resource_id': item.value.resource_id, 'effect_id': item.value.effect_id, 'animation_kind': animation})
    return bindings

def material_metadata(row, bindings):
    effect_type = row.get('effect_type')
    candidates = [item for item in bindings.get(str(row.get('third_resource_id_str')), []) if item['kind'] == 'video_effect' and effect_type == 7 or (item['kind'] == 'text_style' and effect_type in (18, 35))]
    exact = [item for item in candidates if item['name'].replace('_', ' ') == row['name'].replace('_', ' ')]
    candidates = exact or candidates
    binding = candidates[0] if len(candidates) == 1 else None
    if effect_type == 1:
        binding = {'kind': 'text_style', 'asset_kind': 'artist_effect', 'resource_id': str(row['id'])}
    if effect_type == 10:
        binding = {'kind': 'text_style', 'asset_kind': 'font', 'resource_id': str(row['id'])}
    if effect_type == 3:
        binding = {'kind': 'sound_effect', 'resource_id': str(row['id'])}
    if effect_type == 2 and row.get('download_info', {}).get('format') in ('gif', 'png'):
        binding = {'kind': 'sticker', 'asset_kind': 'media_sticker', 'resource_id': str(row['id'])}
    terms = json.loads(row.get('business_info', {}).get('json_str', 'REDACTED_6'))
    native_kind = binding['kind'] if binding else {1: 'text_style', 2: 'sticker', 3: 'sound_effect', 7: 'video_effect', 10: 'text_style', 18: 'text_style', 35: 'text_style', 48: 'text_style'}.get(effect_type)
    return {'resource_id': str(row['id']), 'name': row['name'], 'native_effect_type': effect_type, 'native_kind': native_kind, 'paid_type': terms.get('paid_type'), 'commercial': row.get('is_business') is True, 'native_binding': binding, 'usage_restriction': 'commercial_permitted' if row.get('is_business') is True else 'noncommercial_only', 'acquirable': bool(binding and terms.get('paid_type') == 'free'), 'requires_verified_subscription': bool(binding and terms.get('paid_type') == 'subscribe')}

def find_missing_materials(requests, *, decisions=(), expression_index=None):
    resources, bindings = (cached_resources(), native_bindings())
    from scripts.build_aheng_editing_training import material_catalog_path
    catalog_path = material_catalog_path()
    from scripts.aheng_material_selection import selectable_material_catalog
    catalog = selectable_material_catalog(json.loads(catalog_path.read_text(encoding='utf-8-sig'))) if catalog_path.is_file() else {}
    if expression_index is None:
        expression_index = catalog.get('expression_material_index', {})
    intents_by_node = {row['node']: row.get('shot_intents', []) for row in decisions}
    registered = {}
    for section in ('native_effects', 'native_styled_texts'):
        for material in catalog.get(section, {}).values():
            ids = [material.get('effect_resource', {}).get('id')]
            ids.extend((item.get('resource_id') for item in material.get('text_animations', [])))
            ids.append(material.get('intro_animation', {}).get('resource_id'))
            for resource in filter(None, ids):
                registered.setdefault(str(resource), []).append(material['material_id'])
    result = []
    for request in requests:
        query = request['query'].strip()
        words = [word for word in re.split('REDACTED_7', query) if len(word) >= 2]
        sections = {'sound_effect': ('sound_effects',), 'sticker': ('stickers',), 'video_effect': ('native_effects',), 'text_style': ('native_styled_texts', 'effect_caption_presets')}
        cached_matches = []
        for section in sections.get(request['kind'], ()):
            for material in catalog.get(section, {}).values():
                name = str(material.get('name', '')).strip()
                guidance = material.get('selection_guidance') or ''
                usage = guidance.get('usage', '') if isinstance(guidance, dict) else guidance
                searchable = name + ' ' + str(material.get('apply_only_when', '')) + ' ' + str(usage)
                if len(name) < 2 or not (name in query or any((word in searchable for word in words))):
                    continue
                cached_matches.append({key: material[key] for key in ('material_id', 'name', 'availability', 'resource_id', 'source_catalog', 'source_url', 'license', 'REDACTED_8', 'native_license_label', 'usage_scope', 'duration_us', 'source_start_us', 'volume', 'measurement', 'actual_listening', 'selection_basis', 'selection_guidance', 'apply_only_when', 'attribution', 'frame_count', 'media_duration_us') if key in material})
        cached_matches.sort(key=lambda row: (row['name'] != query, row['material_id']))
        matches = []
        for row in resources.values():
            name = str(row['name']).strip()
            if len(name) < 2 or not (name in query or any((word in name for word in words))):
                continue
            meta = material_metadata(row, bindings)
            if meta['native_kind'] != request['kind']:
                continue
            meta['name_match'] = 'exact' if name == query else 'query_overlap'
            meta['existing_material_ids'] = registered.get(str(row.get('third_resource_id_str')), [])
            matches.append(meta)
        matches.sort(key=lambda row: (row['name_match'] != 'exact', not row['acquirable'], row['resource_id']))
        context_matches = []
        context_kinds = {'sound_effect': ('sound_effect',), 'sticker': ('sticker',), 'video_effect': ('video_effect',), 'text_style': ('animated_text', 'static_text', 'text_template')}
        for intent in intents_by_node.get(request.get('node'), []):
            for context in intent.get('expression_contexts', []):
                group = expression_index.get(context, {})
                materials = [material for kind in context_kinds.get(request['kind'], ()) for material in group.get('materials_by_kind', {}).get(kind, [])]
                if not materials:
                    continue
                reference_keys = {key for material in materials for key in material.get('reference_keys', [])}
                context_matches.append({'shot_intent': intent, 'expression_context': context, 'materials': materials, 'reference_bindings': [row for row in group.get('reference_bindings', []) if row['reference_key'] in reference_keys]})
        result.append({'request': request, 'cached_materials': cached_matches[:20], 'context_candidates': context_matches, 'cached_material_count': len(cached_matches), 'candidates': matches[:20], 'candidate_count': len(matches), 'requires_editorial_selection': True, 'scope': 'existing_executable_catalog_and_native_response_cache_not_global_search'})
    return result

def cache_native_cover(row, folder, *, animated=False):
    from urllib.parse import urlsplit
    from PIL import Image, ImageDraw
    covers = row.get('cover_url') or {}
    address = covers.get('small') if animated else covers.get('static_img') or covers.get('small')
    if not isinstance(address, str) or not address.startswith('REDACTED_9'):
        return None
    suffix = Path(urlsplit(address).path).suffix.lower()
    if animated and suffix != 'REDACTED_10':
        return None
    source_key = hashlib.sha256(urlsplit(address)._replace(query='', fragment='').geturl().encode()).hexdigest()[:16]
    target = Path(folder) / ('REDACTED_11' + source_key + suffix)
    if not target.is_file():
        with urlopen(address, timeout=25) as response:
            content = response.read()
        with Image.open(io.BytesIO(content)) as picture:
            picture.verify()
        target.write_bytes(content)
    content = target.read_bytes()
    if animated:
        with Image.open(target) as animation:
            count = getattr(animation, 'n_frames', 1)
            if count < 2:
                return None
            indices = sorted({*range(min(4, count)), *(round(fraction * (count - 1)) for fraction in (0.08, 0.12, 0.2, 0.35, 0.5, 0.7, 0.9, 1))})
            samples, cursor = ([], 0)
            sheet = Image.new('RGB', (4 * 220, (len(indices) + 3) // 4 * 248), 'REDACTED_12')
            draw = ImageDraw.Draw(sheet)
            for index in range(count):
                animation.seek(index)
                duration = animation.info.get('duration')
                if not isinstance(duration, (int, float)) or duration <= 0:
                    raise ValueError('REDACTED_13' + str(target))
                if index in indices:
                    position = len(samples)
                    samples.append({'frame_index': index, 'source_time_ms': cursor, 'duration_ms': duration})
                    frame = animation.convert('RGBA')
                    frame.thumbnail((212, 212))
                    left, top = (position % 4 * 220, position // 4 * 248)
                    sheet.paste(frame, (left + (220 - frame.width) // 2, top + 28), frame)
                    draw.text((left + 4, top + 5), f'REDACTED_14{index}REDACTED_15{cursor:g}REDACTED_16', fill='white')
                cursor += duration
            preview = target.with_suffix('REDACTED_17')
            if not preview.is_file():
                sheet.save(preview)
        return {'kind': 'native_resource_catalogue_animation_sequence', 'image_path': str(preview.resolve()), 'source_media': str(target.resolve()), 'source_url': address, 'source_resource_id': str(row['id']), 'sha256': hashlib.sha256(content).hexdigest(), 'frame_count': count, 'source_cycle_duration_ms': cursor, 'sampled_frames': samples, 'limitation': 'REDACTED_18'}
    return {'kind': 'native_resource_catalogue_cover', 'image_path': str(target.resolve()), 'source_url': address, 'source_resource_id': str(row['id']), 'sha256': hashlib.sha256(content).hexdigest(), 'limitation': 'REDACTED_19'}

def _validate_subscription(evidence):
    from datetime import date
    if not isinstance(evidence, dict):
        raise ValueError('REDACTED_20')
    valid_until = date.fromisoformat(evidence['valid_until'])
    path = Path(evidence['evidence_path'])
    if valid_until < date.today() or hashlib.sha256(path.read_bytes()).hexdigest() != evidence['evidence_sha256']:
        raise ValueError('REDACTED_21')
    return dict(evidence)

def _sticker_media(path):
    from PIL import Image, ImageDraw
    with Image.open(path) as media:
        count = getattr(media, 'n_frames', 1)
        if media.format not in ('GIF', 'PNG') or (media.format == 'GIF' and count < 2):
            raise ValueError('REDACTED_22')
        indices = sorted({round(f * (count - 1)) for f in (0, 0.1, 0.2, 0.35, 0.5, 0.7, 0.9, 1)})
        sheet = Image.new('RGB', (4 * 240, (len(indices) + 3) // 4 * 270), 'REDACTED_12')
        draw = ImageDraw.Draw(sheet)
        total, samples = (0, [])
        for index in range(count):
            media.seek(index)
            delay = media.info.get('duration', 0)
            if count > 1 and delay <= 0:
                raise ValueError('REDACTED_23')
            if index in indices:
                n = len(samples)
                x, y = (n % 4 * 240, n // 4 * 270)
                frame = media.convert('RGBA')
                frame.thumbnail((230, 230))
                sheet.paste(frame, (x + (240 - frame.width) // 2, y + 30), frame)
                draw.text((x + 5, y + 5), f'REDACTED_14{index}REDACTED_15{total}REDACTED_16', fill='white')
                samples.append({'frame_index': index, 'time_ms': total})
            total += delay
        preview = path.with_suffix('.actual-sequence.png')
        sheet.save(preview)
        return {'path': str(path.resolve()), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'frame_count': count, 'duration_us': int(total * 1000) if count > 1 else 1600000, 'width': media.width, 'height': media.height, 'preview_path': str(preview.resolve()), 'sampled_frames': samples}

def acquire_native_material(resource_id, usage_conditions, *, usage_scope='commercial', expression_contexts=(), refresh_catalog=True, subscription_evidence=None, visual_review=None, _source_cache=None, registry_path=None):
    registry_path = registry_path or REGISTRY
    resources, bindings = _source_cache if _source_cache is not None else (cached_resources(), native_bindings())
    row = resources.get(resource_id)
    if row is None:
        raise ValueError('REDACTED_24' + resource_id)
    meta = material_metadata(row, bindings)
    subscription = _validate_subscription(subscription_evidence) if meta['paid_type'] == 'subscribe' and meta['native_binding'] else None
    if not meta['acquirable'] and (not subscription):
        raise ValueError('REDACTED_25' + resource_id)
    if usage_scope not in ('commercial', 'noncommercial'):
        raise ValueError('REDACTED_26' + usage_scope)
    if not meta['commercial'] and usage_scope != 'noncommercial':
        raise ValueError('REDACTED_27' + resource_id)
    if not usage_conditions or not all((text.strip() for text in usage_conditions)):
        raise ValueError('REDACTED_28')
    digest = str(row['md5'])
    if not re.fullmatch('REDACTED_29', resource_id) or not re.fullmatch('REDACTED_30', digest):
        raise ValueError('REDACTED_31')
    folder = (ROOT / 'REDACTED_32' / resource_id / digest).resolve()
    configs = list(folder.rglob('config.json')) if folder.is_dir() else []
    is_sound = row['effect_type'] == 3
    is_sticker = row['effect_type'] == 2
    sticker_path = folder / ('REDACTED_33' + row['download_info'].get('format', 'gif'))
    audio_files = [p for p in folder.rglob('*') if p.suffix.lower() in ('REDACTED_34', 'REDACTED_35', 'REDACTED_36', 'REDACTED_37', 'REDACTED_38', 'REDACTED_39', 'REDACTED_40')] if folder.is_dir() else []
    downloaded = 0
    if not (sticker_path.is_file() if is_sticker else audio_files if is_sound else configs):
        addresses = [*row.get('item_urls', [])] if is_sticker else [row['download_info'].get('url'), *row.get('item_urls', [])]
        address = next((url for url in addresses if isinstance(url, str) and url.startswith('REDACTED_9')), None)
        if address is None:
            raise ValueError('REDACTED_41')
        with urlopen(address, timeout=25) as response:
            payload = response.read()
        if hashlib.md5(payload).hexdigest() != digest:
            raise ValueError('REDACTED_42')
        if zipfile.is_zipfile(io.BytesIO(payload)):
            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                if any((not (folder / entry.filename).resolve().is_relative_to(folder) for entry in archive.infolist())):
                    raise ValueError('REDACTED_43')
                folder.mkdir(parents=True, exist_ok=True)
                archive.extractall(folder)
            if is_sticker:
                rendition_url = row['download_info'].get('url', '')
                if not rendition_url.startswith('REDACTED_9'):
                    raise ValueError('REDACTED_44')
                with urlopen(rendition_url, timeout=25) as response:
                    rendition = response.read()
                sticker_path.write_bytes(rendition)
        elif is_sound:
            folder.mkdir(parents=True, exist_ok=True)
            (folder / 'audio.media').write_bytes(payload)
        else:
            raise ValueError('REDACTED_45')
        configs = list(folder.rglob('config.json'))
        audio_files = [p for p in folder.rglob('*') if p.suffix.lower() in ('REDACTED_34', 'REDACTED_35', 'REDACTED_36', 'REDACTED_37', 'REDACTED_38', 'REDACTED_39', 'REDACTED_40')]
        downloaded = len(payload)
    if not configs and (not is_sound) and (not is_sticker):
        raise ValueError('REDACTED_46')
    artist_bundle_format = None
    if row['effect_type'] == 1:
        valid = []
        for path in configs:
            links = {link.get('type') for link in json.loads(path.read_text(encoding='utf-8-sig')).get('effect', {}).get('Link', [])}
            if links == {'TextStyle'} and (path.parent / 'REDACTED_47').is_file():
                valid.append((path, 'TextStyle'))
            elif links == {'REDACTED_48'} and (path.parent / 'content.json').is_file():
                content = json.loads((path.parent / 'content.json').read_text(encoding='utf-8-sig'))
                prefab = str(content.get('filemap', {}).get('prefab', ''))
                prefab_path = (path.parent / prefab).resolve()
                if prefab and prefab_path.is_relative_to(path.parent.resolve()) and prefab_path.is_file() and list(path.parent.rglob('REDACTED_49')):
                    valid.append((path, 'REDACTED_50'))
        if len(valid) != 1:
            raise ValueError('REDACTED_51')
        config, artist_bundle_format = valid[0]
        configs = [config]
    sound = None
    if is_sound:
        if len(audio_files) != 1:
            raise ValueError('REDACTED_52')
        if audio_files[0].suffix == 'REDACTED_40':
            probe = json.loads(subprocess.run(['ffprobe', 'REDACTED_53', 'error', 'REDACTED_54', 'REDACTED_55', 'REDACTED_56', 'json', str(audio_files[0])], check=True, capture_output=True, timeout=30).stdout)
            formats = probe['format']['format_name'].split(',')
            extensions = {'mp3': 'REDACTED_34', 'wav': 'REDACTED_35', 'ogg': 'REDACTED_36', 'flac': 'REDACTED_39', 'aac': 'REDACTED_38', 'mp4': 'REDACTED_37', 'mov': 'REDACTED_37'}
            suffix = next((extensions[name] for name in formats if name in extensions), None)
            if suffix is None:
                raise ValueError('REDACTED_57' + ','.join(formats))
            target = audio_files[0].with_suffix(suffix)
            audio_files[0].rename(target)
            audio_files = [target]
        from scripts.jianying.reiyo_sound_media import measure_sound_resource
        sound = measure_sound_resource(str(audio_files[0]))
        if sound['measurement']['file_duration_us'] <= 0:
            raise ValueError('REDACTED_58')
    font_resource = None
    if row['effect_type'] == 10:
        fonts = [path for path in folder.rglob('*') if path.suffix.lower() in ('REDACTED_59', 'REDACTED_60') and '__MACOSX' not in path.parts and (not path.name.startswith('REDACTED_61'))]
        if len(fonts) != 1:
            raise ValueError('REDACTED_62')
        from PIL import ImageFont
        ImageFont.truetype(str(fonts[0]), 32)
        font_resource = {'id': resource_id, 'path': str(fonts[0].resolve())}
    original = registry_path.read_text(encoding='utf-8-sig')
    registry = json.loads(original)
    if set(expression_contexts) - set(registry.get('expression_contexts', {})):
        raise ValueError('REDACTED_63')
    entries = registry.setdefault('native_acquisitions', [])
    previous = next((item for item in entries if item['resource_id'] == resource_id), None)
    record = {**(previous or {}), 'resource_id': resource_id, 'name': row['name'], 'native_effect_type': row['effect_type'], 'commercial': meta['commercial'], 'paid_type': meta['paid_type'], 'third_resource_id': row.get('third_resource_id_str', ''), 'source': 'existing_native_material_response', 'md5': digest, 'status': 'acquired', 'local_path': str(folder), 'bundle_configs': [str(path) for path in configs], 'bytes_downloaded': downloaded or (previous or {}).get('bytes_downloaded', 0), 'usage_conditions': list(dict.fromkeys([*(previous or {}).get('usage_conditions', []), *usage_conditions]))}
    if sound is not None:
        record.update(local_path=str(audio_files[0].resolve()), duration_us=sound['measurement']['file_duration_us'], actual_listening=bool((previous or {}).get('actual_listening', False)))
    if font_resource:
        record['font_resource'] = font_resource
    if meta['native_binding'].get('asset_kind'):
        record['asset_kind'] = meta['native_binding']['asset_kind']
    if artist_bundle_format:
        record['artist_bundle_format'] = artist_bundle_format
    if meta['native_binding'].get('effect_category'):
        record['effect_category'] = meta['native_binding']['effect_category']
    if not meta['commercial']:
        record.update(usage_scope=usage_scope, native_license_label='REDACTED_64')
    record.setdefault('production_selectable', False)
    if subscription:
        record['subscription_evidence'] = subscription
    if is_sticker:
        sticker = _sticker_media(sticker_path)
        previous_media = (previous or {}).get('sticker_media')
        if previous_media and previous_media.get('sha256') != sticker['sha256']:
            raise ValueError('REDACTED_65')
        sticker['native_rendition_url'] = row['download_info']['url']
        sticker['source_bundle_md5'] = digest
        record.update(local_path=sticker['path'], sticker_media=sticker, duration_us=sticker['duration_us'])
        if visual_review:
            if visual_review.get('media_sha256') != sticker['sha256'] or not str(visual_review.get('observation', '')).strip() or visual_review.get('media_role') not in ('sticker', 'text_sticker'):
                raise ValueError('REDACTED_66')
            record.update(visual_review=dict(visual_review), production_selectable=True, next_required='review_actual_placement_when_selected')
    if expression_contexts:
        record['expression_contexts'] = list(dict.fromkeys([*(previous or {}).get('expression_contexts', []), *expression_contexts]))
        record['classification_scope'] = 'curated_candidate_usage_not_observed_reference_copy'
    if row['effect_type'] in (1, 7, 18, 35):
        cover = cache_native_cover(row, folder)
        motion = cache_native_cover(row, folder, animated=True)
        if cover or motion:
            record['visual_previews'] = [example for example in record.get('visual_previews', []) if example.get('kind') not in ('native_resource_catalogue_cover', 'native_resource_catalogue_animation_sequence')] + [item for item in (cover, motion) if item]
    record.setdefault('next_required', 'check_actual_native_render')
    if previous == record:
        return {'resource': meta, 'local_path': record['local_path'], 'downloaded_bytes_this_call': 0, 'existing_registration_reused': True, 'catalog_refreshed': False, 'rendered': False}
    if previous is not None:
        entries[entries.index(previous)] = record
    else:
        entries.append(record)
    if registry_path.read_text(encoding='utf-8-sig') != original:
        raise ValueError('REDACTED_67')
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=registry_path.parent, prefix=registry_path.name + '.', suffix='REDACTED_68', delete=False) as handle:
        pending = Path(handle.name)
        handle.write(json.dumps(registry, ensure_ascii=False, indent=2) + '\n')
    try:
        if registry_path.read_text(encoding='utf-8-sig') != original:
            raise ValueError('REDACTED_69')
        pending.replace(registry_path)
    finally:
        pending.unlink(missing_ok=True)
    from scripts.build_aheng_editing_training import refresh_executable_materials
    refreshed = refresh_executable_materials(registry_path.parent / 'built') if refresh_catalog else False
    return {'resource': meta, 'local_path': record['local_path'], 'downloaded_bytes_this_call': downloaded, 'catalog_refreshed': refreshed, 'rendered': False}

def local_materials(query, kind, *, usage_scope='commercial', limit=20):
    if usage_scope not in ('commercial', 'noncommercial') or not 1 <= limit <= 200:
        raise ValueError('REDACTED_70')
    parts = [s.casefold() for s in re.split('REDACTED_7', query.strip()) if s]
    if not parts:
        return []
    hits = {}

    def offer(uid, name, target, tags, scope, **details):
        if scope != 'commercial' and usage_scope != 'noncommercial':
            return
        label = ' '.join([uid, name, *tags]).casefold()
        if not all((word in label for word in parts)):
            return
        path = Path(target)
        if not path.is_file() or not path.stat().st_size:
            return
        if details.get('sha256') and hashlib.sha256(path.read_bytes()).hexdigest() != details['sha256']:
            return
        hits.setdefault(uid, dict(resource_id=uid, name=name, path=str(path.resolve()), usage_scope=scope, kind=kind, **details))
    if kind == 'sticker':
        index = ROOT / 'REDACTED_71'
        for row in json.loads(index.read_bytes())['items']:
            if row.get('kind') != 'reaction_gif' or not row.get('visual_frames_checked'):
                continue
            offer(row['id'], row['name'], index.parent / row['path'], [row.get('category', ''), row.get('use_condition', ''), *row.get('expression_contexts', [])], row.get('usage_scope', 'noncommercial'), sha256=row['sha256'], duration_us=round(row['duration_seconds'] * 1000000.0), material_id='REDACTED_72' + row['id'], use_condition=row['use_condition'], source_url=row['source_url'])
    files = [REGISTRY]
    if usage_scope == 'noncommercial':
        files.extend((ROOT / 'REDACTED_32' / name for name in ('noncommercial-sounds.json', 'noncommercial-visuals.json')))
    for file in files:
        if not file.is_file():
            continue
        for row in json.loads(file.read_bytes()).get('native_acquisitions', []):
            t = row['native_effect_type']
            if row.get('status') != 'acquired' or row.get('paid_type') != 'free':
                continue
            if {1: 'text_style', 10: 'text_style', 18: 'text_style', 35: 'text_style', 2: 'sticker', 3: 'sound_effect', 7: 'video_effect'}.get(t) != kind:
                continue
            if row['resource_id'] == 'REDACTED_73':
                continue
            target = row.get('font_resource', {}).get('path') or next(iter(row.get('bundle_configs', [])), None) or row['local_path']
            if t in (2, 3):
                target = row['local_path']
            offer(row['resource_id'], row['name'], target, row.get('usage_conditions', []), 'commercial' if row.get('commercial') else 'noncommercial', duration_us=row.get('duration_us'), native_effect_type=t)
    return sorted(hits.values(), key=lambda x: (x['name'] != query, x['name'], x['resource_id']))[:limit]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('REDACTED_74', action='store_true', help='REDACTED_75')
    parser.add_argument('REDACTED_76')
    parser.add_argument('REDACTED_77', choices=('text_style', 'video_effect', 'sound_effect', 'sticker'), default='text_style')
    parser.add_argument('REDACTED_78')
    parser.add_argument('REDACTED_79', action='append', default=[])
    parser.add_argument('REDACTED_80', choices=('commercial', 'noncommercial'), default='commercial')
    parser.add_argument('REDACTED_81', action='append', default=[], help='REDACTED_82')
    parser.add_argument('REDACTED_83', type=Path)
    parser.add_argument('REDACTED_84', type=Path)
    args = parser.parse_args()
    if args.local:
        if not args.find or args.acquire:
            parser.error('REDACTED_85')
        result = local_materials(args.find, args.kind, usage_scope=args.usage_scope)
    elif args.find and (not args.acquire):
        result = find_missing_materials([{'query': args.find, 'kind': args.kind}])
    elif args.acquire and (not args.find):
        result = acquire_native_material(args.acquire, args.usage, usage_scope=args.usage_scope, expression_contexts=args.context, subscription_evidence=json.loads(args.subscription_evidence.read_text(encoding='utf-8-sig')) if args.subscription_evidence else None, visual_review=json.loads(args.visual_review.read_text(encoding='utf-8-sig')) if args.visual_review else None)
    else:
        parser.error('REDACTED_86')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
