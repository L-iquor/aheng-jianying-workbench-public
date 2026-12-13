from __future__ import annotations
import argparse
import json
import math
import re
from pathlib import Path
from typing import Any
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
CAPTION_RESOURCE_ROOT = (WORKSPACE_ROOT / 'assets' / 'jianying' / 'caption_resources').resolve()
COVER_LAYOUT_REFERENCE = (WORKSPACE_ROOT / 'assets' / 'cover' / 'REDACTED_1708').resolve()
COVER_SERIES_TEMPLATE = (WORKSPACE_ROOT / 'assets' / 'cover' / 'REDACTED_1709').resolve()
COVER_SERIES_ID = 'REDACTED_1710'
try:
    from scripts.content_package_gate import guard_package_path
    from scripts.commercial_copy import lint_copy_set, validate_audio_candidates, validate_output, validate_story_inputs
    from scripts.jianying.plan_builder import BGM_GAIN_DB, BGM_VOLUME, CAPTION_MAX_CHARS, EXECUTION_PLAN_CONTRACT_VERSION, PLAN_SCHEMA_VERSION, validate_plan
    from scripts.material_source import validate_material_source, validate_visual_evidence_support, validate_visual_selections, visual_evidence_support_map
    from scripts.visual_diversity import audit_delivery_diversity
except ImportError:
    from content_package_gate import guard_package_path
    from commercial_copy import lint_copy_set, validate_audio_candidates, validate_output, validate_story_inputs
    from jianying.plan_builder import BGM_GAIN_DB, BGM_VOLUME, CAPTION_MAX_CHARS, EXECUTION_PLAN_CONTRACT_VERSION, PLAN_SCHEMA_VERSION, validate_plan
    from material_source import validate_material_source, validate_visual_evidence_support, validate_visual_selections, visual_evidence_support_map
    from visual_diversity import audit_delivery_diversity

def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(value, dict):
        raise ValueError('REDACTED_7823')
    return value

def _rhythm_us(bpm: float, subdivision: int, units: int) -> int:
    return round(60000000 / bpm / subdivision * units)

def _manifest_node_duration_us(node: dict[str, Any], to_us: Any) -> int:
    voice = node.get('voice', {})
    if voice.get('mode') == 'original':
        duration_us = voice.get('duration_us')
        if isinstance(duration_us, bool) or not isinstance(duration_us, int) or duration_us <= 0:
            raise ValueError('REDACTED_7824')
        return duration_us
    raw_target_units = node.get('target_units')
    target_units = int(raw_target_units if raw_target_units is not None else sum((int(visual['units']) for visual in node['visuals'])))
    return to_us(target_units)

def _template_interval(item: dict[str, Any], node_index: int, node_duration_us: int, next_offset_by_node: dict[int, int], to_us: Any) -> tuple[int, int]:
    requested_duration_us = max(1500000, to_us(item.get('duration_units', 16)))
    offset_us = to_us(item['offset_units']) if 'offset_units' in item else next_offset_by_node.get(node_index, 0)
    available_duration_us = node_duration_us - offset_us
    if available_duration_us < 1500000:
        raise ValueError(f'REDACTED_7825{node_index}')
    duration_us = min(requested_duration_us, available_duration_us)
    next_offset_by_node[node_index] = offset_us + duration_us
    return (offset_us, duration_us)

def _cover_subtitle_from_copy(commercial_copy: dict[str, Any], selector: dict[str, Any]) -> str:
    if not isinstance(selector, dict):
        raise ValueError('REDACTED_7826')
    beat_index = int(selector.get('beat_index', -1))
    beats = commercial_copy.get('beats', [])
    if beat_index < 0 or beat_index >= len(beats):
        raise ValueError('REDACTED_7827')
    caption_units = beats[beat_index].get('caption_units', [])
    indices = selector.get('unit_indices')
    if not isinstance(indices, list) or not indices:
        raise ValueError('REDACTED_7828')
    try:
        selected = [str(caption_units[int(index)]).strip() for index in indices]
    except (IndexError, TypeError, ValueError) as exc:
        raise ValueError('REDACTED_7829') from exc
    if any((not value for value in selected)):
        raise ValueError('REDACTED_7830')
    return str(selector.get('joiner', '')).join(selected)

def _cover_overlay_from_copy(commercial_copy: dict[str, Any], overlay_index: Any) -> str:
    overlays = commercial_copy.get('overlays', [])
    try:
        selected = overlays[int(overlay_index)]
    except (IndexError, TypeError, ValueError) as exc:
        raise ValueError('REDACTED_7831') from exc
    if not isinstance(selected, dict) or not str(selected.get('text', '')).strip():
        raise ValueError('REDACTED_7832')
    return str(selected['text']).strip()

def _path(value: str, base_dir: Path) -> str:
    candidate = Path(value).expanduser()
    if not candidate.is_absolute():
        candidate = base_dir / candidate
    return str(candidate.resolve())

def _caption_markup(text: str, caption_units: Any=None) -> str:
    if not isinstance(caption_units, list) or not caption_units:
        raise ValueError('REDACTED_7833')
    units = [str(value).strip() for value in caption_units if str(value).strip()]
    if any((len(re.sub('REDACTED_4128', '', unit)) > CAPTION_MAX_CHARS for unit in units)):
        raise ValueError(f'REDACTED_7834{CAPTION_MAX_CHARS}REDACTED_7835')
    spoken = re.sub('REDACTED_4128', '', text)
    rendered = ''.join((re.sub('REDACTED_4128', '', unit) for unit in units))
    if rendered != spoken:
        raise ValueError('REDACTED_7836')
    return 'REDACTED_401'.join(units)

def _validate_manifest(manifest: dict[str, Any], *, selected_slot: str | None=None) -> None:
    versions = manifest.get('versions')
    if not isinstance(versions, list) or not versions:
        raise ValueError('REDACTED_7837')
    slots: list[str] = []
    for version in versions:
        if not isinstance(version, dict):
            raise ValueError('REDACTED_7838')
        slot = str(version.get('slot', '')).strip().upper()
        if not slot:
            raise ValueError('REDACTED_7839')
        slots.append(slot)
        if selected_slot is not None and slot != selected_slot:
            continue
        duplicated_version_authoring = sorted({'project_name', 'direction', 'reference'} & set(version))
        if duplicated_version_authoring:
            raise ValueError(f'REDACTED_7840{slot}REDACTED_7841' + ', '.join(duplicated_version_authoring))
        cover = version.get('cover')
        if isinstance(cover, dict):
            duplicated_cover_authoring = sorted({'brand_label', 'headline', 'subtitle', 'story_commitment'} & set(cover))
            if duplicated_cover_authoring:
                raise ValueError(f'REDACTED_7840{slot}REDACTED_7842' + ', '.join(duplicated_cover_authoring))
        if not isinstance(version.get('nodes'), list) or not version['nodes']:
            raise ValueError(f'REDACTED_7840{slot}REDACTED_7843')
        for node_index, node in enumerate(version['nodes']):
            if not isinstance(node, dict):
                raise ValueError(f'REDACTED_7840{slot}REDACTED_4808{node_index}REDACTED_7844')
            duplicated_authoring = sorted({'claim', 'text', 'script', 'language_reference', 'evidence_refs'} & set(node))
            if duplicated_authoring:
                raise ValueError(f'REDACTED_7840{slot}REDACTED_4808{node_index}REDACTED_7845' + ', '.join(duplicated_authoring))
            for visual_index, visual in enumerate(node.get('visuals', [])):
                if not isinstance(visual, dict):
                    continue
                duplicated_visual_authoring = sorted({'semantic_unit', 'visible_evidence'} & set(visual))
                framing = visual.get('framing')
                if isinstance(framing, dict) and 'subject' in framing:
                    duplicated_visual_authoring.append('framing.subject')
                if duplicated_visual_authoring:
                    raise ValueError(f'REDACTED_7840{slot}REDACTED_4808{node_index}REDACTED_4809{visual_index}REDACTED_7846' + ', '.join(duplicated_visual_authoring))
        for template_index, template in enumerate(version.get('templates', [])):
            if not isinstance(template, dict):
                raise ValueError(f'REDACTED_7840{slot}REDACTED_7847{template_index}REDACTED_7844')
            duplicated_authoring = sorted({'text', 'title', 'content', 'purpose', 'node', 'beat_index'} & set(template))
            if duplicated_authoring:
                raise ValueError(f'REDACTED_7840{slot}REDACTED_7847{template_index}REDACTED_7848' + ', '.join(duplicated_authoring))
    if len(slots) != len(set(slots)):
        raise ValueError('REDACTED_7849')

def compile_manifest(path: Path, *, slot: str | None=None) -> list[Path]:
    manifest = _load(path)
    base_dir = path.parent
    package = manifest['package']
    package_root = Path(_path(package['root'], base_dir))
    guard_package_path(package_root, 'build')
    story_root = package_root / 'REDACTED_1297'
    copy_root = package_root / 'REDACTED_1325'
    materials_path = story_root / 'materials.json'
    material_ledger = _load(materials_path)
    validate_material_source(package_root, materials_path)
    speech_claims = {str(item.get('candidate_id', '')).strip(): item for item in material_ledger.get('story_claims', []) if isinstance(item, dict) and item.get('event_type') == 'speech_action'}
    visual_candidates = {str(item.get('candidate_id', '')).strip(): item for item in material_ledger.get('visual_candidates', []) if isinstance(item, dict) and str(item.get('candidate_id', '')).strip()}
    selected_slot = str(slot or '').strip().upper() or None
    _validate_manifest(manifest, selected_slot=selected_slot)
    available_slots = {str(version.get('slot', '')).strip().upper() for version in manifest['versions']}
    if selected_slot is not None and selected_slot not in available_slots:
        raise ValueError(f'REDACTED_7850{selected_slot}')
    versions_to_write = [version for version in manifest['versions'] if selected_slot is None or str(version.get('slot', '')).strip().upper() == selected_slot]
    output_dir = package_root / 'REDACTED_2897'
    output_dir.mkdir(parents=True, exist_ok=True)
    assets = {key: _path(value, base_dir) for key, value in manifest['assets'].items()}
    audio = {key: _path(value, base_dir) for key, value in manifest['audio'].items()}
    defaults = manifest['defaults']
    generated: list[Path] = []
    pending_plans: list[tuple[Path, str, dict[str, Any]]] = []
    story_root.mkdir(parents=True, exist_ok=True)
    copy_root.mkdir(parents=True, exist_ok=True)
    copy_preflight: dict[str, tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]] = {}
    for version in versions_to_write:
        slot_name = str(version['slot']).strip().upper()
        story_path = story_root / f'{slot_name}_story.json'
        copy_path = copy_root / f'{slot_name}_copy.json'
        missing = [str(item) for item in (story_path, copy_path) if not item.is_file()]
        if missing:
            raise ValueError(f'REDACTED_7840{slot_name}REDACTED_7851' + ', '.join(missing))
        story = _load(story_path)
        copy = _load(copy_path)
        one_take_quick = version.get('one_take_original_only') is True
        if one_take_quick != (story.get('conversion_mode') == 'one_take_quick'):
            raise ValueError(f'REDACTED_7840{slot_name}REDACTED_7852')
        errors = validate_story_inputs(story_path, story, validated_ledger=material_ledger) + validate_output(copy)
        if errors:
            raise ValueError('REDACTED_7853' + 'REDACTED_749'.join(errors))
        brief = story
        validate_audio_candidates(story_path, copy_path, brief)
        version['commercial_copy'] = {'beats': copy['beats'], 'overlays': copy.get('overlays', [])}
        source_nodes = version['nodes']
        copy_beats = copy['beats']
        if len(copy_beats) != len(source_nodes):
            raise ValueError(f'REDACTED_7840{slot_name}REDACTED_7854{len(source_nodes)}REDACTED_7855{len(copy_beats)}REDACTED_7856')
        for node_index, (node, beat) in enumerate(zip(source_nodes, copy_beats)):
            planned_mode = str(node.get('voice', {}).get('mode', ''))
            if beat.get('voice_mode') != planned_mode:
                raise ValueError(f'REDACTED_7840{slot_name}REDACTED_4808{node_index}REDACTED_7857')
        bpm = float(version.get('bpm', 120))
        subdivision = int(version.get('subdivision', 2))
        to_us = lambda units: _rhythm_us(bpm, subdivision, int(units))
        timing_beats: list[dict[str, Any]] = []
        for node_index, (node, beat) in enumerate(zip(source_nodes, copy_beats)):
            voice_spec = node['voice']
            voice_duration_us = int(voice_spec.get('duration_us') or _manifest_node_duration_us(node, to_us))
            timing_beats.append({'voice_duration_us': voice_duration_us, 'information_hold_us': int(node.get('information_hold_us', 0))})
        copy_preflight[slot_name] = (brief, copy, timing_beats)
    set_lint = lint_copy_set([(slot, brief, copy) for slot, (brief, copy, _timing) in copy_preflight.items()], package_root=package_root)
    if not set_lint['passed']:
        raise ValueError('REDACTED_7858' + json.dumps(set_lint, ensure_ascii=False))
    for version in versions_to_write:
        slot_name = str(version['slot']).strip().upper()
        bpm = float(version['bpm'])
        subdivision = int(version['subdivision'])
        to_us = lambda units: _rhythm_us(bpm, subdivision, int(units))
        commercial_copy = version['commercial_copy']
        source_nodes = version['nodes']
        copy_beats = commercial_copy['beats']
        if len(copy_beats) != len(source_nodes):
            raise ValueError(f"REDACTED_7859{version['slot']}")
        brief, copy, timing_beats = copy_preflight[slot_name]
        nodes: list[dict[str, Any]] = []
        for node_index, node in enumerate(source_nodes):
            beat = copy_beats[node_index]
            timing_beat = timing_beats[node_index]
            visuals = []
            for visual_index, visual in enumerate(node['visuals']):
                candidate_id = str(visual.get('visual_candidate_id', '')).strip()
                candidate = visual_candidates.get(candidate_id)
                if candidate is None:
                    raise ValueError(f'REDACTED_7840{slot_name}REDACTED_4808{node_index}REDACTED_4809{visual_index}REDACTED_7860{candidate_id}')
                support_id = str(visual.get('visual_support_id', '')).strip()
                support = visual_evidence_support_map(candidate).get(support_id)
                if support is None:
                    raise ValueError(f'REDACTED_7840{slot_name}REDACTED_4808{node_index}REDACTED_4809{visual_index}REDACTED_7861{candidate_id}/{support_id}')
                semantic_unit = str(beat['text']).strip()
                visible_evidence = str(support.get('visible_evidence', '')).strip()
                framing = visual.get('framing')
                if not isinstance(framing, dict):
                    framing = {'mode': 'native_portrait', 'full_subject_reviewed': True, 'decision_reason': 'REDACTED_7862'}
                else:
                    framing = json.loads(json.dumps(framing, ensure_ascii=False))
                framing['subject'] = visible_evidence
                color_grade = json.loads(json.dumps(visual.get('color_grade'), ensure_ascii=False))
                if isinstance(color_grade, dict) and isinstance(color_grade.get('diagnosis'), dict):
                    color_grade['diagnosis']['subject'] = visible_evidence
                source_start_us = int(visual['source_start_us']) if 'source_start_us' in visual else to_us(visual.get('source_start_units', 0))
                quality_enhancement = json.loads(json.dumps(visual.get('quality_enhancement'), ensure_ascii=False))
                original_path = assets[visual['asset']]
                display_path = original_path
                display_source_start_us = source_start_us
                if isinstance(quality_enhancement, dict) and quality_enhancement.get('decision') == 'external_intermediate':
                    external = quality_enhancement.get('external')
                    if not isinstance(external, dict):
                        raise ValueError('REDACTED_7863')
                    if Path(str(external.get('source_path', ''))).resolve() != Path(original_path).resolve():
                        raise ValueError('REDACTED_7864')
                    display_path = str(external.get('output_path', ''))
                    display_source_start_us = 0
                visuals.append({'path': display_path, 'source_path': original_path, 'role': visual.get('role', 'broll'), 'semantic_unit': semantic_unit, 'visible_evidence': visible_evidence, 'shot_id': visual.get('shot_id', f'{slot_name}-{node_index}-{visual_index}'), 'information_unit_id': visual.get('information_unit_id', f'{slot_name}-{node_index}-{visual_index}'), 'subject_type': visual.get('subject_type', 'food'), 'boundary_review': json.loads(json.dumps(visual.get('boundary_review', {'entry_on_sentence_or_action_boundary': True, 'exit_on_sentence_or_action_boundary': True, 'action_complete_at_exit': True}), ensure_ascii=False)), 'framing': framing, 'source_start_us': source_start_us, 'display_source_start_us': display_source_start_us, 'offset_us': int(visual['offset_us']) if 'offset_us' in visual else to_us(visual.get('offset_units', 0)), 'duration_us': int(visual['duration_us']) if 'duration_us' in visual else to_us(visual['units']), 'playback_rate': 1.1 if visual.get('role', 'broll') in {'speaker_base', 'aroll'} else 1.0, 'audio_policy': visual.get('audio_policy', 'mute'), 'volume': float(visual.get('volume', 0.0)), 'quality_enhancement': quality_enhancement, 'color_grade': color_grade, 'visual_candidate_id': candidate_id, 'visual_support_id': support_id, 'proof_tags': list(visual.get('proof_tags', [])), 'selection_reason': str(visual.get('selection_reason', '')).strip()})
                if 'ambience_reason' in visual:
                    visuals[-1]['ambience_reason'] = visual['ambience_reason']
                if 'identity_anchor' in visual:
                    visuals[-1]['identity_anchor'] = visual['identity_anchor']
                if 'reuse_reason' in visual:
                    visuals[-1]['reuse_reason'] = visual['reuse_reason']
                if 'clip_settings' in visual:
                    visuals[-1]['clip_settings'] = visual['clip_settings']
                if 'text_safety' in visual:
                    visuals[-1]['text_safety'] = visual['text_safety']
                if 'privacy_proxy' in visual:
                    visuals[-1]['privacy_proxy'] = visual['privacy_proxy']
                if 'carrier_only' in visual:
                    visuals[-1]['carrier_only'] = visual['carrier_only']
            voice_spec = node['voice']
            if voice_spec['mode'] == 'original':
                candidate_id = str(voice_spec['candidate_id']).strip()
                speech_claim = speech_claims.get(candidate_id)
                if speech_claim is None:
                    raise ValueError(f'REDACTED_7840{slot_name}REDACTED_7865{candidate_id}')
                voice = {'mode': 'original', 'path': assets[voice_spec['asset']], 'candidate_id': candidate_id, 'source_start_us': int(voice_spec.get('source_start_us', 0)), 'duration_us': _manifest_node_duration_us(node, to_us), 'volume': float(voice_spec['volume']), 'processing': {'separate_from_picture': True, 'denoise': True, 'loudness_normalization': True, 'jianying_native_noise_reduction': True, 'jianying_native_voice_enhance': True}, 'audio_edit_review': json.loads(json.dumps(speech_claim['audio_edit_review'], ensure_ascii=False))}
            elif voice_spec['mode'] == 'tts':
                raw_target_units = node.get('target_units')
                node_units = int(raw_target_units if raw_target_units is not None else sum((int(item['units']) for item in node['visuals'])))
                voice = {'mode': 'tts', 'playback_rate': 1.1, 'speaker': voice_spec['speaker'], 'backend': voice_spec['backend'], 'target_units': node_units, 'duration_us': int(timing_beat['voice_duration_us']), 'volume': float(voice_spec['volume']), 'processing': {'denoise': False, 'loudness_normalization': True, 'jianying_native_noise_reduction': True, 'jianying_native_voice_enhance': True}}
                if 'rate_percent' in voice_spec:
                    voice['rate_percent'] = int(voice_spec['rate_percent'])
                if 'thought_groups' in voice_spec:
                    voice['thought_groups'] = [str(item) for item in voice_spec['thought_groups']]
                    voice['inter_group_pause_us'] = int(voice_spec.get('inter_group_pause_us', 100000))
                if 'pre_generated_path' in voice_spec:
                    voice['pre_generated_path'] = _path(str(voice_spec['pre_generated_path']), base_dir)
                if 'pre_generated_group_paths' in voice_spec:
                    voice['pre_generated_group_paths'] = [str(item) for item in voice_spec['pre_generated_group_paths']]
                if 'rejected_candidate_ids' in voice_spec:
                    voice['rejected_candidate_ids'] = list(voice_spec['rejected_candidate_ids'])
            else:
                raise ValueError('REDACTED_7866')
            nodes.append({'text': beat['text'], 'information_hold_us': int(timing_beat['information_hold_us']), 'caption_text': _caption_markup(str(beat['text']), beat.get('caption_units')), 'voice': voice, 'visuals': visuals})
        one_take_quick = version.get('one_take_original_only') is True
        story_for_slot = copy_preflight[slot_name][0]
        if story_for_slot.get('category') == 'REDACTED_5565':
            expected_outro = (WORKSPACE_ROOT / 'assets' / 'brand' / 'REDACTED_2922').resolve()
            actual_outro = Path(assets['BRAND_OUTRO']).resolve()
            if actual_outro != expected_outro:
                raise ValueError('REDACTED_7867')
        validate_visual_selections(package_root, material_ledger, [visual for node in nodes for visual in node['visuals']], label=f'REDACTED_7840{slot_name}REDACTED_7868')
        validate_visual_evidence_support(material_ledger, nodes, copy_beats, label=f'REDACTED_7840{slot_name}REDACTED_7869')
        overlays = commercial_copy.get('overlays', [])
        template_specs = version.get('templates', [])
        if len(template_specs) != len(overlays):
            raise ValueError('REDACTED_7870')
        templates = []
        next_template_offset_by_node: dict[int, int] = {}
        for template_index, item in enumerate(template_specs):
            overlay = overlays[template_index]
            if 'text' in item:
                raise ValueError('REDACTED_7871')
            template_node = int(overlay['beat_index'])
            node_duration_us = int(nodes[template_node]['voice']['duration_us'])
            template_offset_us, actual_duration_us = _template_interval(item, template_node, node_duration_us, next_template_offset_by_node, to_us)
            templates.append({'donor_index': int(item.get('donor_index', 0)), 'node': template_node, 'offset_us': template_offset_us, 'duration_us': actual_duration_us, 'text': str(overlay['text']), 'purpose': str(overlay.get('purpose', 'REDACTED_7872'))})
        sfx = []
        for item in version.get('sfx', []):
            sfx.append({'path': audio[item['asset']], 'node': int(item['node']), 'offset_us': to_us(item.get('offset_units', 0)), 'duration_us': to_us(item.get('duration_units', 2)), 'volume': float(item['volume'])})
        cover_contract = json.loads(json.dumps(version['cover'], ensure_ascii=False))
        subtitle_selector = cover_contract.pop('subtitle_caption_units', None)
        subtitle_overlay_index = cover_contract.pop('subtitle_overlay_index', None)
        value_kicker_source = cover_contract.pop('value_kicker_source', None)
        if subtitle_selector is not None and subtitle_overlay_index is not None:
            raise ValueError('REDACTED_7873')
        if value_kicker_source not in (None, 'brand'):
            raise ValueError('REDACTED_7874')
        cover_contract['brand_label'] = str(brief['brand'])
        cover_contract['headline'] = str((brief['brand'] if value_kicker_source == 'brand' else None) or cover_contract.get('headline') or (overlays[0]['text'] if overlays else brief['brand']))
        cover_contract['subtitle'] = str(_cover_subtitle_from_copy(copy, subtitle_selector) if subtitle_selector is not None else _cover_overlay_from_copy(copy, subtitle_overlay_index) if subtitle_overlay_index is not None else overlays[1]['text'] if len(overlays) > 1 else copy['beats'][0]['caption_units'][0])
        if not COVER_LAYOUT_REFERENCE.is_file():
            raise ValueError(f'REDACTED_7875{COVER_LAYOUT_REFERENCE}')
        reference_state = COVER_LAYOUT_REFERENCE.stat()
        cover_contract['layout_reference'] = {'path': str(COVER_LAYOUT_REFERENCE), 'bytes': int(reference_state.st_size), 'modified_ns': int(reference_state.st_mtime_ns), 'composition': 'a_cover_left_text_right_person_bottom_food_spread', 'required_as_imagegen_input': True}
        if not COVER_SERIES_TEMPLATE.is_file():
            raise ValueError(f'REDACTED_7876{COVER_SERIES_TEMPLATE}')
        series_template = _load(COVER_SERIES_TEMPLATE)
        if series_template.get('schema_version') != 1 or series_template.get('series_id') != COVER_SERIES_ID:
            raise ValueError('REDACTED_7877')
        series_state = COVER_SERIES_TEMPLATE.stat()
        cover_contract['series_template'] = {'path': str(COVER_SERIES_TEMPLATE), 'bytes': int(series_state.st_size), 'modified_ns': int(series_state.st_mtime_ns), 'series_id': COVER_SERIES_ID}
        cover_contract['series_contract'] = {key: json.loads(json.dumps(series_template[key], ensure_ascii=False)) for key in ('canvas', 'locked_style', 'variable_slots', 'qa')}
        cover_contract['template_text'] = {'value_kicker': cover_contract['headline'], 'main_headline': cover_contract['subtitle'], 'store_label': cover_contract['brand_label']}
        cover_contract['generation_scope'] = str(series_template['generation_prompt'])
        plan = {'schema_version': PLAN_SCHEMA_VERSION, 'execution_compile_contract_version': EXECUTION_PLAN_CONTRACT_VERSION, 'package': {'name': package['name'], 'root': str(package_root), 'slot': version['slot']}, 'project': {'name': f"{package['name']}_{version['slot']}_{brief['story_id']}_R{version.get('execution_revision') or path.stat().st_mtime_ns}", 'execution_revision': str(version.get('execution_revision') or path.stat().st_mtime_ns), 'drafts_root': _path(package['drafts_root'], base_dir), 'width': 1080, 'height': 1920, 'conversion_mode': str(brief['conversion_mode']), 'no_narration': bool(version.get('no_narration', False)), 'one_take_original_only': bool(version.get('one_take_original_only', False))}, 'rhythm': {'bpm': bpm, 'beat_offset_us': 0, 'subdivision': subdivision}, 'captions': {'mode': 'plain', 'max_chars': CAPTION_MAX_CHARS, 'preserve_punctuation': False, 'style': json.loads(json.dumps(version.get('captions', {}).get('style', defaults['caption_text_style']), ensure_ascii=False)), 'border': json.loads(json.dumps(version.get('captions', {}).get('border', {'color': 'REDACTED_7878', 'width': 6}), ensure_ascii=False)), 'clip_settings': json.loads(json.dumps(version.get('captions', {}).get('clip_settings', defaults['caption_clip_settings']), ensure_ascii=False))} if version.get('one_take_original_only') is True else {'mode': 'styled', 'max_chars': CAPTION_MAX_CHARS, 'preserve_punctuation': True, 'style_id': version.get('caption_style', defaults['caption_style']), 'resource_root': str(CAPTION_RESOURCE_ROOT), 'style': version.get('caption_text_style', defaults['caption_text_style']), 'clip_settings': version.get('caption_clip_settings', defaults['caption_clip_settings'])}, 'nodes': nodes, 'mix': version.get('mix', {}), 'packaging': {'cover': cover_contract, 'bgm': [{'path': audio[version['bgm']], 'start_us': 0, 'gain_db': BGM_GAIN_DB, 'volume': BGM_VOLUME, 'fade': {'in': '0.25s', 'out': '0.65s'}}], 'sfx': sfx, **({'effects': [{'name': item.get('name', version.get('effect', defaults['effect'])), 'node': int(item.get('node', version.get('effect_node', 0))), 'offset_us': to_us(item.get('offset_units', version.get('effect_offset_units', 0))), 'duration_us': to_us(item.get('duration_units', version.get('effect_duration_units', 2)))} for item in version['effects']]} if version.get('effects') else {}), **({'stickers': [{'resource_id': str(item['resource_id']), 'name': str(item['name']), 'node': int(item['node']), 'offset_us': to_us(item.get('offset_units', 0)), 'duration_us': to_us(item.get('duration_units', 2)), **({'clip_settings': item['clip_settings']} if isinstance(item.get('clip_settings'), dict) else {})} for item in version['stickers']]} if version.get('stickers') else {}), **({} if version.get('one_take_original_only') is True and (not templates) else {'native_templates': {'donor_draft': _path(defaults['donor_draft'], base_dir), 'items': templates}}), 'outro': {'path': assets['BRAND_OUTRO'], 'duration_us': int(defaults['outro_duration_us']), 'volume': float(version.get('outro_volume', 1.0))}}}
        validate_plan(plan)
        target = output_dir / f"{version['slot']}REDACTED_454"
        serialized_plan = json.dumps(plan, ensure_ascii=False, indent=2)
        pending_plans.append((target, serialized_plan, plan))
    focus_slots = [str(version['slot']).strip().upper() for version in versions_to_write]
    diversity = audit_delivery_diversity(package_root, focus_slots=focus_slots, plan_overrides={str(plan['package']['slot']).strip().upper(): plan for _target, _serialized, plan in pending_plans})
    if not diversity['passed']:
        raise ValueError('REDACTED_7879' + json.dumps(diversity['errors_by_slot'], ensure_ascii=False))
    for target, serialized_plan, _plan in pending_plans:
        existing_plan = target.read_text(encoding='utf-8-sig') if target.is_file() else None
        if existing_plan != serialized_plan:
            target.write_text(serialized_plan, encoding='utf-8')
        generated.append(target)
    return generated

def main() -> None:
    parser = argparse.ArgumentParser(description='REDACTED_7880')
    parser.add_argument('REDACTED_7881', required=True)
    parser.add_argument('REDACTED_1551', help='REDACTED_7882')
    args = parser.parse_args()
    paths = compile_manifest(Path(args.manifest).resolve(), slot=args.slot)
    print(json.dumps({'count': len(paths), 'plans': [str(path) for path in paths]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
