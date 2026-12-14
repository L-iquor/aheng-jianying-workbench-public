from __future__ import annotations
import argparse
import copy
import hashlib
import json
import os
import sys
import tempfile
from os.path import commonprefix
import wave
from pathlib import Path
from typing import Any
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.aheng_material_selection import production_material_selectable
WRITER_EXPERT_CORPUS = ROOT / 'training' / 'REDACTED_1' / 'built' / 'REDACTED_2'
DEFAULT_METRICS = ROOT / 'QA' / 'REDACTED_3' / 'editing-metrics.json'
DEFAULT_ADDITIONAL_METRICS = (ROOT / 'QA' / 'REDACTED_4' / 'liangliang' / 'editing-metrics.json', ROOT / 'QA' / 'REDACTED_4' / 'REDACTED_5' / 'editing-metrics.json', ROOT / 'QA' / 'REDACTED_4' / 'REDACTED_6' / 'editing-metrics.json', ROOT / 'QA' / 'REDACTED_4' / 'REDACTED_7' / 'editing-metrics.json')
DEFAULT_TIMELINE = ROOT / 'training' / 'REDACTED_8' / 'REDACTED_9'
DEFAULT_ADDITIONAL_TIMELINES = (ROOT / 'training' / 'REDACTED_8' / 'REDACTED_10', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_11', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_12', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_13', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_14', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_15', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_16', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_17', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_18', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_19', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_20', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_21', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_22', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_23', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_24', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_25', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_26', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_27', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_28', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_29', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_30', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_31', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_32', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_33', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_34', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_35', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_36', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_37', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_38', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_39', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_40', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_41', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_42', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_43', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_44')
DEFAULT_FRAME_EVENTS = (ROOT / 'training' / 'REDACTED_8' / 'REDACTED_45', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_46', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_47', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_48', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_49', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_50', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_51', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_52', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_53', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_54', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_55', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_56', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_57', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_58', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_59', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_60', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_61', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_62', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_63', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_64', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_65', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_66', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_67', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_68', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_69', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_70', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_71', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_72', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_73', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_74', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_75', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_76', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_77', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_78', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_79', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_80', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_81', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_82', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_83', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_84', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_85', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_86', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_87')
DEFAULT_AUDIO_EVENTS = (ROOT / 'training' / 'REDACTED_8' / 'REDACTED_88', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_89', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_90', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_91', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_92', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_93', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_94', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_95', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_96', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_97', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_98', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_99', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_100', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_101', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_102', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_103', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_104', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_105', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_106', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_107', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_108', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_109', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_110', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_111', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_112', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_113', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_114', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_115', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_116', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_117', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_118', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_119', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_120', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_121', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_122', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_123', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_124', ROOT / 'training' / 'REDACTED_8' / 'REDACTED_125')
DEFAULT_OUTPUT = ROOT / 'training' / 'REDACTED_8' / 'built'
PRODUCTION_CONFIG = ROOT / 'config' / 'aheng_production.json'
STYLED_TEXT_ASSETS = ROOT / 'config' / 'aheng_styled_text_assets.json'
MATERIAL_COLLECTIONS = ROOT / 'config' / 'aheng_material_collections.json'
DISCOVERED_MATERIAL_SOURCES = ROOT / 'training' / 'REDACTED_8' / 'REDACTED_126'
EDITING_RECIPES = ROOT / 'training' / 'REDACTED_8' / 'REDACTED_127'
RESEARCH_MATERIAL_BINDINGS = ROOT / 'training' / 'REDACTED_8' / 'REDACTED_128'

def material_catalog_path(output: Path | None=None) -> Path:
    if output is not None and output.resolve() != DEFAULT_OUTPUT.resolve():
        return output / 'material-catalog.json'
    config = json.loads(PRODUCTION_CONFIG.read_text(encoding='utf-8-sig'))
    path = Path(config.get('learned_material_catalog', DEFAULT_OUTPUT / 'material-catalog.json'))
    return path if path.is_absolute() else (ROOT / path).resolve()
EDITING_TRACKS = ('shot_decisions', 'voice_performance', 'ordinary_captions', 'effect_captions', 'sound_effects', 'visual_effects', 'background_music')

def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    for number, raw in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), start=1):
        if not raw.strip():
            continue
        row = json.loads(raw)
        if not isinstance(row, dict):
            raise ValueError(f'{path}:{number}REDACTED_129')
        rows.append(row)
    return rows

def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join((json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n' for row in rows)), encoding='utf-8')

def _absolute_existing_path(raw: Any, *, label: str) -> str:
    path = Path(str(raw))
    if not path.is_absolute():
        path = ROOT / path
    path = path.resolve()
    if not path.is_file():
        raise ValueError(f'{label}REDACTED_130{path}')
    return str(path)

def _wav_duration_us(path: str) -> int:
    with wave.open(path, 'rb') as handle:
        return round(handle.getnframes() * 1000000 / handle.getframerate())
TRANSITION_ASSETS = ROOT / 'REDACTED_131'

def load_native_transition_materials() -> dict[str, Any]:
    transition_source = json.loads(TRANSITION_ASSETS.read_text(encoding='utf-8-sig'))
    if transition_source.get('schema_version') != 1:
        raise ValueError(f'REDACTED_132{TRANSITION_ASSETS}')
    transitions: dict[str, Any] = {}
    for asset_id, raw in transition_source.get('transitions', {}).items():
        row = dict(raw)
        resource_root = (ROOT / str(row.get('resource_root', ''))).resolve()
        if not resource_root.is_dir() or not (resource_root / 'config.json').is_file():
            raise ValueError(f'REDACTED_133{resource_root}')
        for field in ('name', 'resource_id', 'effect_id', 'md5'):
            if not str(row.get(field, '')).strip():
                raise ValueError(f'REDACTED_134{asset_id}REDACTED_135{field}')
        if int(row.get('default_duration_us', 0)) <= 0:
            raise ValueError(f'REDACTED_134{asset_id}REDACTED_136')
        row.update({'material_id': f'REDACTED_138{asset_id}', 'availability': 'executable_native_transition', 'selectable_by_exact_id': True, 'runtime': 'jianying_local', 'resource_root': str(resource_root), 'source_catalog': 'user_revision_daily_transition_library', 'REDACTED_137': copy.deepcopy(transition_source.get('provenance', {}))})
        transitions[asset_id] = row
    return transitions

def native_transition_recipes(transitions: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {f'native_transition_{asset_id}': {'REDACTED_139': f'native_transition_{asset_id}', 'name': material['name'], 'apply_only_when': material['apply_only_when'], 'materials': [{'material_id': material['material_id']}], 'availability': 'REDACTED_140', 'selection_contract': 'REDACTED_141', 'runtime': 'jianying_local'} for asset_id, material in transitions.items()}
REFERENCE_FRAME_FACTS = ('event_id', 'time_seconds', 'script_or_visual', 'source_frame', 'caption_track', 'effect_caption', 'visual_effects', 'transition_effect', 'is_shot_change', 'source_frame_kind', 'contact_sheet_row', 'source_frame_number')

def has_unbound_reference_annotations(work):
    return any((any((key in event for key in ('decision', 'structure'))) and (not event.get('event_id')) and (not event.get('source_frame')) and (not isinstance(event.get('time_seconds'), (int, float))) for event in work.get('tracks', {}).get('shot_decisions', {}).get('events', [])))

def concrete_reference_tracks(work, frames, audio):
    tracks = copy.deepcopy(work.get('tracks', {}))
    if not has_unbound_reference_annotations(work):
        return tracks
    identity = ('event_id', 'time_seconds', 'source_frame')
    for name, fields in (('shot_decisions', ('script_or_visual', 'is_shot_change')), ('ordinary_captions', ('caption_track',)), ('effect_captions', ('effect_caption',)), ('visual_effects', ('visual_effects', 'transition_effect'))):
        tracks[name] = {'status': 'observed_frames', 'events': [{key: copy.deepcopy(frame[key]) for key in (*identity, *fields) if key in frame} for frame in frames if any((key in frame for key in fields))]}
    for name, fields in (('voice_performance', ('source_vocal_stem', 'speaker_resource_id', 'model_id', 'integrated_lufs', 'lra_lu')), ('sound_effects', ('mixed_music_and_effect_stem',)), ('background_music', ('mixed_music_and_effect_stem', 'integrated_mix_lufs'))):
        original = work.get('tracks', {}).get(name, {})
        tracks[name] = {'status': original.get('status', 'unknown'), 'events': [{key: copy.deepcopy(event[key]) for key in ('time_range', *fields) if key in event} for event in original.get('events', []) if any((key in event for key in fields))]}
    tracks['sound_effects']['events'].extend(copy.deepcopy(sorted(audio, key=lambda row: row['time_seconds'])))
    return tracks

def reference_material_choices(bindings):
    choices = {}
    for binding in bindings or []:
        for material in binding.get('executable_materials', []):
            material_id = material['material_id']
            choice = copy.deepcopy(material)
            for name in ('provenance', 'reviewed_frames', 'observed_event', 'source_context_range_us', 'source_range_us', 'source_video', 'reference_usage', 'visual_previews'):
                choice.pop(name, None)
            choices.setdefault(material_id, choice)
    return [choices[key] for key in sorted(choices)]

def build_editing_sft_rows(timeline_rows: list[dict[str, Any]], frame_event_rows: list[dict[str, Any]], audio_event_rows: list[dict[str, Any]], method_material_bindings: list[dict[str, Any]] | None=None) -> list[dict[str, Any]]:
    frames_by_sample: dict[str, list[dict[str, Any]]] = {}
    for event in frame_event_rows:
        frames_by_sample.setdefault(str(event['sample_id']), []).append(event)
    audio_by_sample: dict[str, list[dict[str, Any]]] = {}
    for event in audio_event_rows:
        audio_by_sample.setdefault(str(event['sample_id']), []).append(event)
    originals = _complete_original_scripts()
    rows: list[dict[str, Any]] = []
    for work in timeline_rows:
        sample_id = str(work['sample_id'])
        frames = sorted(frames_by_sample.get(sample_id, []), key=lambda row: float(row['time_seconds']))
        audio = sorted(audio_by_sample.get(sample_id, []), key=lambda row: float(row['time_seconds']))
        model_input = {'sample_id': sample_id, 'creator_id': work['creator_id'], 'title': work.get('title', ''), 'duration_seconds': work.get('duration_seconds'), 'source_evidence': work.get('evidence', {}), 'complete_original_script': originals.get(sample_id), 'complete_frame_aligned_evidence': [{key: copy.deepcopy(frame[key]) for key in REFERENCE_FRAME_FACTS if key in frame} for frame in frames], 'complete_audio_target_evidence': audio}
        target = {'sample_id': sample_id, 'tracks': concrete_reference_tracks(work, frames, audio)}
        bound_methods = [row for row in method_material_bindings or [] if row['sample_id'] == sample_id]
        model_input['available_method_material_alternatives'] = reference_material_choices(method_material_bindings)
        if bound_methods:
            target['method_material_bindings'] = [{key: row[key] for key in ('method_event_id', 'material_ids', 'REDACTED_139') if key in row} for row in bound_methods]
        rows.append({'schema_version': 1, 'sample_id': sample_id, 'creator_id': work['creator_id'], 'input_contract': 'one_complete_work_plus_all_frame_and_audio_events', 'messages': [{'role': 'system', 'content': 'REDACTED_142'}, {'role': 'user', 'content': json.dumps(model_input, ensure_ascii=False)}, {'role': 'assistant', 'content': json.dumps(target, ensure_ascii=False)}]})
    return rows

def _complete_original_scripts() -> dict[str, str]:
    rows = load_jsonl(WRITER_EXPERT_CORPUS)
    values = {str(row['sample_id']): str(row['text']) for row in rows}
    for sample_id, text in list(values.items()):
        header, separator, body = text.partition('\n')
        if separator and header.startswith('REDACTED_143') and header.rstrip('\r').endswith('REDACTED_144'):
            text = body
            values[sample_id] = text
        if sample_id.startswith('dingdingdang_'):
            values.setdefault(sample_id.replace('dingdingdang_', 'dingding_', 1), text)
    return values

def semantic_editing_output_contract(*, intent_mode: str='optional') -> dict[str, Any]:
    try:
        from scripts.aheng_editing_model import SHOT_TASKS
    except ImportError:
        from aheng_editing_model import SHOT_TASKS
    intent_properties = {'primary_task': {'type': 'string', 'enum': list(SHOT_TASKS)}, 'secondary_tasks': {'type': 'array', 'items': {'type': 'string', 'enum': list(SHOT_TASKS)}, 'REDACTED_145': True}, 'visible_evidence': {'type': 'string', 'minLength': 1}, 'treatment': {'type': 'string', 'enum': ['preserve', 'emphasize', 'restrain']}}
    fields = {'caption_track': {'type': 'string', 'description': 'REDACTED_146'}, 'effect_caption': {'anyOf': [{'type': 'string'}, {'type': 'object'}], 'description': 'REDACTED_147'}, 'transition_effect': {'type': 'string'}, 'visual_effects': {'type': 'array', 'items': {'type': 'string'}}, 'shot_intent': {'type': 'object', 'properties': intent_properties, 'required': list(intent_properties), 'REDACTED_148': False}, 'is_shot_change': {'type': 'boolean'}, 'method_material_bindings': {'type': 'array', 'items': {'type': 'object'}}}
    contract = {'version': 3, 'format': 'REDACTED_149', 'top_level_fields': ['semantic_anchor_id', 'editing_decision'], 'anchor': 'REDACTED_150', 'decision_fields': ['caption_track', 'effect_caption', 'transition_effect', 'visual_effects'], 'optional_decision_fields': ['shot_intent', 'is_shot_change', 'method_material_bindings'], 'task': 'REDACTED_151', 'evidence': 'REDACTED_152', 'program_owned': 'REDACTED_153', 'json_schema': {'type': 'object', 'properties': {'semantic_anchor_id': {'type': 'string'}, 'editing_decision': {'type': 'object', 'properties': fields, 'required': ['caption_track', 'effect_caption', 'transition_effect', 'visual_effects'], 'REDACTED_148': False}}, 'required': ['semantic_anchor_id', 'editing_decision'], 'REDACTED_148': False}}
    if intent_mode not in {'optional', 'required', 'not_requested'}:
        raise ValueError('REDACTED_154')
    if intent_mode != 'optional':
        contract['version'] = 4
        contract['intent_requirement'] = intent_mode
        contract['optional_decision_fields'].remove('shot_intent')
        if intent_mode == 'required':
            contract['decision_fields'].append('shot_intent')
            contract['json_schema']['properties']['editing_decision']['required'].append('shot_intent')
            fields['shot_intent'] = {'anyOf': [fields['shot_intent'], {'type': 'null'}]}
            contract['task'] = 'REDACTED_155'
        else:
            del fields['shot_intent']
            contract['task'] = 'REDACTED_156'
    return contract

def encode_visual_work_context(work: dict[str, Any]) -> dict[str, Any]:
    encoded = copy.deepcopy(work)
    tracks = encoded.get('tracks', {})
    shot_track = tracks.get('shot_decisions', {})
    shots = shot_track.get('events', [])
    audio = tracks.get('sound_effects', {}).get('events', [])
    audio_index = {json.dumps(row, ensure_ascii=False, sort_keys=True): index for index, row in enumerate(audio)}
    for event in shots:
        accents = event.get('audio_accents') if isinstance(event, dict) else None
        if accents and all((json.dumps(row, ensure_ascii=False, sort_keys=True) in audio_index for row in accents)):
            event['audio_accent_indices'] = [audio_index[json.dumps(row, ensure_ascii=False, sort_keys=True)] for row in accents]
            del event['audio_accents']
    if len(shots) > 1 and all((isinstance(row, dict) and isinstance(row.get('source_frame'), str) for row in shots)):
        prefix = commonprefix([row['source_frame'] for row in shots])
        if prefix:
            shot_track['source_frame_prefix'] = prefix
            for event in shots:
                event['source_frame'] = event['source_frame'][len(prefix):]
    for track in tracks.values():
        if not isinstance(track, dict):
            continue
        events = track.get('events', [])
        if len(events) < 2 or not all((isinstance(row, dict) for row in events)):
            continue
        shared = {key: value for key, value in events[0].items() if all((key in row and row[key] == value for row in events[1:]))}
        if shared:
            track['shared_event_fields'] = shared
            for event in events:
                for key in shared:
                    del event[key]
    encoded['context_encoding'] = {'version': 1, 'shared_event_fields': 'REDACTED_157', 'source_frame': 'REDACTED_158', 'audio_accent_indices': 'REDACTED_159'}
    if len(json.dumps(encoded, ensure_ascii=False)) >= len(json.dumps(work, ensure_ascii=False)):
        return copy.deepcopy(work)
    return encoded
CURRENT_EVENT_READING = 'REDACTED_160'

def current_observed_shot_event(work: dict[str, Any], event_id: str, frame_event: dict[str, Any] | None=None) -> dict[str, Any] | None:
    track = work.get('tracks', {}).get('shot_decisions', {})
    matches = [row for row in track.get('events', []) if row.get('event_id') == event_id]
    if not matches and frame_event is not None and (frame_event.get('event_id') == event_id) and (type(frame_event.get('is_shot_change')) is bool):
        return {key: copy.deepcopy(frame_event[key]) for key in ('event_id', 'time_seconds', 'source_frame', 'is_shot_change') if key in frame_event}
    if len(matches) != 1:
        return None
    observed = {**track.get('shared_event_fields', {}), **matches[0]}
    return {key: copy.deepcopy(observed[key]) for key in ('event_id', 'time_seconds', 'before', 'after', 'is_shot_change', 'observed_event_type', 'relationship', 'measured_beat_delta_ms') if key in observed}

def mask_current_transition_answer(value: Any, event_id: str) -> Any:
    if isinstance(value, list):
        return [mask_current_transition_answer(item, event_id) for item in value]
    if isinstance(value, dict):
        return {key: mask_current_transition_answer(item, event_id) for key, item in value.items() if not (value.get('event_id') == event_id and key in ('boundary_status', 'observed_event_type'))}
    return value

def build_semantic_editing_sft_rows(timeline_rows: list[dict[str, Any]], frame_event_rows: list[dict[str, Any]], audio_event_rows: list[dict[str, Any]], method_material_bindings: list[dict[str, Any]] | None=None) -> list[dict[str, Any]]:
    originals = _complete_original_scripts()
    timelines = {str(row['sample_id']): row for row in timeline_rows}
    frames_by_work = {}
    for frame in frame_event_rows:
        frames_by_work.setdefault(frame['sample_id'], []).append(frame)
    neighbours = {}
    for sample_id, frames in frames_by_work.items():
        ordered = sorted(frames, key=lambda row: float(row['time_seconds']))
        for index, frame in enumerate(ordered):
            neighbours[sample_id, frame['event_id']] = [{key: neighbour[key] for key in ('event_id', 'time_seconds', 'script_or_visual', 'source_frame')} for neighbour in ordered[max(0, index - 1):index + 2]]
    audio_by_sample: dict[str, list[dict[str, Any]]] = {}
    for row in audio_event_rows:
        audio_by_sample.setdefault(str(row['sample_id']), []).append(row)
    rows: list[dict[str, Any]] = []
    for event in frame_event_rows:
        sample_id = str(event['sample_id'])
        work = timelines.get(sample_id)
        original = originals.get(sample_id)
        voice_status = (work or {}).get('tracks', {}).get('voice_performance', {}).get('status')
        visual_work_context = work is not None and (work.get('source_context_kind') == 'full_visual_work' or not original or voice_status in {'not_transcribed', 'music_plus_burned_text_no_spoken_narration', 'no_meaningful_spoken_narration_confirmed'})
        if work is None:
            raise ValueError(f'REDACTED_161{sample_id}')
        at = float(event['time_seconds'])
        nearby_audio = [{'event_id': row['event_id'], 'time_seconds': row['time_seconds'], 'audio_event_class': row['audio_event_class'], 'semantic_identity_status': row['semantic_identity_status'], 'audio_target_clip': row['audio_target_clip'], 'audio_embedding': row['audio_embedding'], **{key: row[key] for key in ('audio_embedding_type', 'machine_candidates', 'zero_shot_identity_candidates', 'audio_material_candidates', 'retrieval_model', 'retrieval_status') if key in row}} for row in audio_by_sample.get(sample_id, []) if abs(float(row['time_seconds']) - at) <= 0.12]
        semantic_anchor = {'anchor_id': f"REDACTED_162{sample_id}:{event['event_id']}", 'source_event_text_or_visual': event['script_or_visual'], 'observed_at_seconds': at, 'source_frame': event['source_frame']}
        decision = {'caption_track': event['caption_track'], 'effect_caption': event['effect_caption'], 'transition_effect': event.get('transition_effect', 'hard_cut'), 'visual_effects': event.get('visual_effects', [])}
        if 'shot_intent' in event:
            decision['shot_intent'] = event['shot_intent']
        if 'is_shot_change' in event:
            decision['is_shot_change'] = event['is_shot_change']
        observed_work = {**{key: value for key, value in work.items() if key != 'historical_track_annotations'}, 'evidence': {key: value for key, value in work.get('evidence', {}).items() if key != 'reviewed_shot_intents'}} if visual_work_context else None
        if observed_work is not None:
            observed_work = mask_current_transition_answer(observed_work, event['event_id'])
        complete_input = {'complete_observed_work': encode_visual_work_context(observed_work), 'current_observed_semantic_anchor': semantic_anchor} if visual_work_context else {'complete_continuous_original_script': original, 'current_observed_semantic_anchor': semantic_anchor}
        complete_input['output_contract'] = semantic_editing_output_contract(intent_mode='required' if 'shot_intent' in event else 'not_requested')
        if visual_work_context:
            current_event = current_observed_shot_event(observed_work, event['event_id'], event)
            if current_event is not None:
                complete_input['current_observed_shot_event'] = current_event
                complete_input['current_event_reading'] = CURRENT_EVENT_READING
        complete_input['observed_audio_events_within_120ms'] = nearby_audio
        try:
            from scripts.aheng_editing_model import SHOT_TASKS
        except ImportError:
            from aheng_editing_model import SHOT_TASKS
        complete_input['shot_task_definitions'] = SHOT_TASKS
        complete_input['adjacent_observed_frames'] = neighbours[sample_id, event['event_id']]
        available_bindings = [row for row in method_material_bindings or [] if row['sample_id'] == sample_id]
        complete_input['available_method_material_alternatives'] = reference_material_choices(method_material_bindings)
        if available_bindings:
            decision['method_material_bindings'] = [{key: row[key] for key in ('method_event_id', 'material_ids', 'REDACTED_139') if key in row} for row in available_bindings if event['source_frame'] in {frame['path'] for frame in row['reviewed_frames']}]
        complete_input = mask_current_transition_answer(complete_input, event['event_id'])
        rows.append({'schema_version': 1, 'sample_id': sample_id, 'creator_id': work['creator_id'], 'semantic_anchor_id': semantic_anchor['anchor_id'], 'input_contract': 'one_full_visual_work_plus_one_observed_event' if visual_work_context else 'one_full_original_plus_one_observed_semantic_event', 'messages': [{'role': 'system', 'content': ('REDACTED_163' if visual_work_context else 'REDACTED_164') + 'REDACTED_165'}, {'role': 'user', 'content': json.dumps(complete_input, ensure_ascii=False)}, {'role': 'assistant', 'content': json.dumps({'semantic_anchor_id': semantic_anchor['anchor_id'], 'editing_decision': decision}, ensure_ascii=False)}]})
    return rows

def expression_component_inventory(materials_by_kind):
    result = {}
    for component, kinds in (('sound_effect', ('sound_effect',)), ('video_effect', ('video_effect',)), ('sticker', ('sticker',)), ('emphasis_text', ('animated_text', 'static_text', 'text_template', 'text_sticker'))):
        entities = {}
        for kind in kinds:
            for row in materials_by_kind.get(kind, []):
                entities.setdefault(row.get('candidate_identity', row['material_id']), []).append(row['material_id'])
        result[component] = {'minimum_candidates': 3, 'candidate_count': len(entities), 'missing_candidates': max(0, 3 - len(entities)), 'candidate_material_ids': list(entities.values())}
    return result

def expression_material_identity(material, kind):
    prefix = material['material_id'].split(':', 1)[0]
    if prefix == 'native_effect':
        identity = {'native_video_effect': material['name']}
    elif kind in ('static_text', 'animated_text', 'text_template'):
        animations = list(material.get('text_animations') or [])
        if material.get('intro_animation'):
            animations.append({'kind': 'intro', **material['intro_animation']})
        identity = {'font': material.get('font_resource', {}).get('id'), 'artist_style': None if material.get('font_resource') else material.get('style_id', material['material_id']), 'text_style': material.get('text_style'), 'border': material.get('border'), 'shadow': material.get('shadow'), 'animations': sorted(((row['kind'], str(row['resource_id'])) for row in animations))}
    else:
        path = material.get('media_path') or material.get('path')
        identity = {'kind': kind, 'media': str((ROOT / path).resolve()) if path else material.get('resource_id', material['material_id'])}
    return hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

def build_expression_material_index(bindings, material_sections, recipes, method_bindings=()):
    definitions = bindings.get('expression_contexts', {})
    index = {key: {'reference_bindings': [], 'REDACTED_166': []} for key in definitions}
    observations = bindings.get('observed_combinations', [])
    materials = {row['material_id']: row for section in material_sections for row in section.values() if row.get('material_id') and production_material_selectable(row)}
    known = set(materials)
    recipes = {key: row for key, row in recipes.items() if production_material_selectable(row) and all((part['material_id'] in known for part in row.get('materials', [])))}
    for binding in bindings.get('expression_context_bindings', []):
        selector = 'event_id' if binding.get('event_id') else 'sequence'
        matches = [row for row in observations if row.get('source_id') == binding['source_id'] and row.get(selector) == binding[selector]]
        if len(matches) != 1:
            raise ValueError(f'REDACTED_167{binding}')
        reference_key = f"{binding['source_id']}:{selector}:{binding[selector]}"
        use = {**binding, 'reference_key': reference_key, 'material_ids': [value for value in binding['material_ids'] if value in known], 'unavailable_material_ids': [value for value in binding['material_ids'] if value not in known], 'classification_scope': binding.get('classification_scope', 'context_annotation_of_existing_evidence_not_new_playback_review')}
        for context in binding['contexts']:
            index[context]['reference_bindings'].append(use)
    for binding in method_bindings:
        if not binding.get('expression_contexts'):
            continue
        use = {key: binding[key] for key in ('sample_id', 'method_event_id', 'observed_event', 'observed_content', 'reviewed_frames', 'context_note') if key in binding}
        use.update(reference_key=binding['method_event_id'], source_id=binding['sample_id'], contexts=binding['expression_contexts'], material_ids=[key for key in binding['material_ids'] if key in known], unavailable_material_ids=[key for key in binding['material_ids'] if key not in known], classification_scope='observed_complete_work_event', missing_components=[])
        for context in binding['expression_contexts']:
            index[context]['reference_bindings'].append(use)
            if binding.get('REDACTED_139') in recipes and binding['REDACTED_139'] not in index[context]['REDACTED_166']:
                index[context]['REDACTED_166'].append(binding['REDACTED_139'])
    for recipe_id, recipe in recipes.items():
        for context in recipe.get('expression_contexts', []):
            index[context]['REDACTED_166'].append(recipe_id)
    kinds = {'sfx': 'sound_effect', 'capcut_sfx': 'sound_effect', 'sticker': 'sticker', 'native_effect': 'video_effect', 'capcut_vfx': 'video_effect', 'effect_caption_preset': 'text_template', 'native_text_style': 'static_text'}
    for context, group in index.items():
        entries = {}
        group['REDACTED_166'] = list(dict.fromkeys(group['REDACTED_166']))
        group['REDACTED_168'] = [copy.deepcopy(recipes[key]) for key in group['REDACTED_166'] if recipes[key].get('selection_contract') == 'independent_component_bindings']
        candidate_uses = [{'material_ids': [item['material_id'] for item in recipe['materials']], 'REDACTED_139': recipe['REDACTED_139']} for recipe in group['REDACTED_168']]
        for acquired in bindings.get('native_acquisitions', []):
            if context in acquired.get('expression_contexts', []):
                candidate_uses.append({'material_ids': [key for key, material in materials.items() if str(material.get('resource_id', '')) == acquired['resource_id']]})
        candidate_uses.extend(({'material_ids': [key]} for key, material in materials.items() if context in material.get('expression_contexts', [])))
        for use in [*group['reference_bindings'], *candidate_uses]:
            for material_id in use['material_ids']:
                material = materials[material_id]
                kind = kinds[material_id.split(':', 1)[0]]
                if kind == 'sticker' and material.get('media_role') in ('reaction_insert', 'text_sticker'):
                    kind = material['media_role']
                if kind == 'sound_effect' and material.get('media_role') == 'reaction_original_audio':
                    kind = 'reaction_original_audio'
                animations = list(material.get('text_animations') or [])
                if material.get('intro_animation'):
                    animations.append({'kind': 'intro', **material['intro_animation']})
                if kind == 'static_text' and animations:
                    kind = 'animated_text'
                entry = entries.setdefault(material_id, {'material_id': material_id, 'name': material.get('name', material_id), 'candidate_identity': expression_material_identity(material, kind), 'kind': kind, 'animation_kinds': sorted({row['kind'] for row in animations}), **{key: material[key] for key in ('native_license_label', 'usage_scope', 'license', 'attribution', 'source_url', 'frame_count', 'media_duration_us', 'paired_audio_material_id', 'paired_visual_material_id', 'collections') if key in material}, 'reference_keys': [], 'REDACTED_166': []})
                if use.get('reference_key') and use['reference_key'] not in entry['reference_keys']:
                    entry['reference_keys'].append(use['reference_key'])
                if use.get('REDACTED_139') and use['REDACTED_139'] not in entry['REDACTED_166']:
                    entry['REDACTED_166'].append(use['REDACTED_139'])
        group['materials_by_kind'] = {}
        for entry in entries.values():
            group['materials_by_kind'].setdefault(entry['kind'], []).append(entry)
        group['component_inventory'] = expression_component_inventory(group['materials_by_kind'])
    return index

def build_material_catalog(source_catalog: list[dict[str, Any]], timeline_rows: list[dict[str, Any]], frame_event_rows: list[dict[str, Any]], audio_event_rows: list[dict[str, Any]]) -> dict[str, Any]:
    config = json.loads(PRODUCTION_CONFIG.read_text(encoding='utf-8-sig'))
    bindings = json.loads(RESEARCH_MATERIAL_BINDINGS.read_text(encoding='utf-8-sig')) if RESEARCH_MATERIAL_BINDINGS.is_file() else {}
    acquired_native = list(bindings.get('native_acquisitions', []))
    for receipt in bindings.get('REDACTED_169', []):
        source_id = str(receipt.get('source_id', ''))
        if not source_id.startswith('REDACTED_170') or receipt.get('production_selectable') is not True:
            continue
        acquired_native.append({**receipt, 'resource_id': source_id.split(':', 1)[1], 'native_effect_type': 3, 'status': 'acquired', 'source': 'REDACTED_171'})
    try:
        from scripts.aheng_bgm_database import load_bgm_database
    except ImportError:
        from aheng_bgm_database import load_bgm_database
    background_music = load_bgm_database()
    sound_effects: dict[str, Any] = {}
    for asset_id, raw in config.get('expression_sounds', {}).items():
        row = dict(raw)
        row.update({'material_id': f'REDACTED_172{asset_id}', 'path': _absolute_existing_path(row.get('path'), label=f'REDACTED_173{asset_id}'), 'availability': 'executable_local_file', 'selectable_by_exact_id': True})
        sound_effects[asset_id] = row
    for entity in acquired_native:
        if entity.get('status') != 'acquired' or entity.get('native_effect_type') != 3:
            continue
        duration_us = int(entity.get('duration_us') or 0)
        if duration_us <= 0:
            continue
        asset_id = 'acquired_' + entity['resource_id']
        sound_effects[asset_id] = {'material_id': 'REDACTED_172' + asset_id, 'name': entity['name'], 'path': _absolute_existing_path(entity.get('local_path'), label=f'REDACTED_173{asset_id}'), 'duration_us': duration_us, 'source_start_us': 0, 'availability': 'executable_local_file', 'selectable_by_exact_id': True, 'actual_listening': bool(entity.get('actual_listening', False)), 'selection_basis': 'native_catalog_label_and_decoded_media_not_listening', 'apply_only_when': 'REDACTED_174'.join(entity.get('usage_conditions', [])) or 'REDACTED_175', 'commercial': bool(entity.get('commercial')), 'native_license_label': entity.get('native_license_label') or ('REDACTED_176' if entity.get('commercial') else 'REDACTED_177'), 'source_catalog': entity['source'], 'resource_id': entity['resource_id']}
    previous_path = material_catalog_path()
    previous_sounds = json.loads(previous_path.read_text(encoding='utf-8-sig')).get('sound_effects', {}) if previous_path.is_file() else {}
    from scripts.jianying.reiyo_sound_media import measure_sound_resource
    for asset_id, row in sound_effects.items():
        stat = Path(row['path']).stat()
        identity = {'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
        if row.get('file_identity') == identity and row.get('measurement'):
            continue
        previous = previous_sounds.get(asset_id, {})
        measured = {key: copy.deepcopy(previous[key]) for key in ('file_identity', 'measurement')} if previous.get('path') == row['path'] and previous.get('file_identity') == identity and previous.get('measurement') else measure_sound_resource(row['path'])
        row.update(measured)
        available = measured['measurement']['file_duration_us'] - int(row.get('source_start_us', 0))
        row['duration_us'] = min(int(row['duration_us']), available)
        if row['duration_us'] <= 0:
            raise ValueError('REDACTED_178' + asset_id)
    stickers: dict[str, Any] = {}
    sticker_sources = dict(config.get('food_sticker_catalog', {}))
    for entity in acquired_native:
        if entity.get('status') != 'acquired' or entity.get('native_effect_type') != 2:
            continue
        if not entity.get('visual_review'):
            continue
        selectable = entity.get('production_selectable') is True
        if entity.get('paid_type') == 'subscribe':
            from datetime import date
            evidence = entity.get('subscription_evidence', {})
            if date.fromisoformat(evidence.get('valid_until', 'REDACTED_179')) < date.today():
                selectable = False
        media = entity['sticker_media']
        path = Path(entity['local_path'])
        if hashlib.sha256(path.read_bytes()).hexdigest() != media['sha256'] or entity['visual_review'].get('media_sha256') != media['sha256']:
            raise ValueError('REDACTED_180' + entity['resource_id'])
        sticker_sources['acquired_' + entity['resource_id']] = {'name': entity['name'], 'media_path': str(path), 'duration_us': entity['duration_us'], 'media_role': entity['visual_review']['media_role'], 'clip_settings': {'scale_x': 0.4, 'scale_y': 0.4}, 'preview_frame': {'file': path.name, 'frame_index': 0}, 'expression_contexts': entity.get('expression_contexts', []), 'trigger': 'REDACTED_174'.join(entity.get('usage_conditions', [])), 'resource_id': entity['resource_id'], 'commercial': entity['commercial'], 'paid_type': entity['paid_type'], 'production_selectable': selectable, 'subscription_evidence': entity.get('subscription_evidence'), 'visual_review': entity['visual_review'], 'visual_previews': [{'kind': 'actual_sticker_media_sequence', 'image_path': media['preview_path'], 'source_media': str(path), 'sha256': media['sha256'], 'sampled_frames': media['sampled_frames']}], 'source_catalog': str(RESEARCH_MATERIAL_BINDINGS), 'classification_scope': 'curated_candidate_usage_not_observed_reference_copy'}
    reaction_index = ROOT / 'REDACTED_181'
    if reaction_index.is_file():
        visual_suffixes = {'reaction_gif': {'REDACTED_182'}, 'reaction_video': {'REDACTED_183'}, 'reaction_image': {'REDACTED_184', 'REDACTED_185', 'REDACTED_186'}, 'animated_sticker': {'REDACTED_187'}}
        for reaction in json.loads(reaction_index.read_text(encoding='utf-8-sig'))['items']:
            kind = reaction.get('kind')
            if kind not in visual_suffixes or not reaction.get('use_condition'):
                continue
            if kind == 'animated_sticker':
                if not reaction.get('preview_path') or not (reaction_index.parent / reaction['preview_path']).is_file():
                    continue
            elif reaction.get('visual_frames_checked') is not True:
                continue
            path = (reaction_index.parent / reaction['path']).resolve(strict=True)
            if path.suffix.lower() not in visual_suffixes[kind]:
                raise ValueError('REDACTED_188' + reaction['id'])
            if hashlib.sha256(path.read_bytes()).hexdigest() != reaction['sha256']:
                raise ValueError('REDACTED_189' + reaction['id'])
            if reaction['id'] in sticker_sources:
                raise ValueError('REDACTED_190' + reaction['id'])
            row = {'name': reaction['name'], 'media_path': str(path), 'preview_frame': {'file': path.name, 'frame_index': 0}, 'duration_us': 1600000 if kind == 'reaction_image' else round(float(reaction['duration_seconds']) * 1000000), 'clip_settings': {'scale_x': 0.4, 'scale_y': 0.4}, 'media_role': 'sticker' if kind == 'animated_sticker' else 'reaction_insert', 'expression_contexts': reaction.get('expression_contexts', []), 'trigger': reaction['use_condition'], 'category': reaction.get('category', ''), 'avoid_condition': reaction.get('avoid_condition', ''), 'selection_tier': reaction.get('selection_tier', ''), 'source_url': reaction['source_url'], 'source_asset_id': reaction['id'], 'source_catalog': str(reaction_index)}
            if kind == 'reaction_video':
                import subprocess
                audio = path.parent / 'audio' / (reaction['sha256'] + 'REDACTED_191')
                if not audio.is_file():
                    audio.parent.mkdir(exist_ok=True)
                    subprocess.run(['ffmpeg', 'REDACTED_192', 'error', 'REDACTED_193', 'REDACTED_194', str(path), 'REDACTED_195', 'REDACTED_196', 'REDACTED_197', 'REDACTED_198', 'pcm_s16le', str(audio)], check=True, capture_output=True, timeout=60)
                audio_id = reaction['id'] + '_original_audio'
                stat = audio.stat()
                identity = {'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
                old = previous_sounds.get(audio_id, {})
                measured = {key: copy.deepcopy(old[key]) for key in ('file_identity', 'measurement')} if old.get('path') == str(audio) and old.get('file_identity') == identity and old.get('measurement') else measure_sound_resource(audio)
                sound_effects[audio_id] = {'material_id': 'REDACTED_172' + audio_id, 'name': reaction['name'] + 'REDACTED_199', 'path': str(audio), 'source_start_us': 0, 'duration_us': measured['measurement']['file_duration_us'], 'availability': 'executable_local_file', 'selectable_by_exact_id': True, 'media_role': 'reaction_original_audio', 'volume': 1.0, 'actual_listening': reaction.get('audio_listening_verified') is True, 'apply_only_when': reaction['use_condition'], 'expression_contexts': reaction.get('expression_contexts', []), 'source_url': reaction['source_url'], 'source_asset_id': reaction['id'], 'paired_visual_material_id': 'REDACTED_200' + reaction['id'], **measured}
                row['paired_audio_material_id'] = 'REDACTED_172' + audio_id
            sticker_sources[reaction['id']] = row
    for asset_id, raw in sticker_sources.items():
        row = dict(raw)
        if not row.get('media_path') and (not row.get('resource_path')):
            continue
        if row.get('resource_path') and (not (Path(row['resource_path']) / 'config.json').is_file()):
            raise ValueError(f"REDACTED_201{row['resource_path']}")
        if row.get('media_path'):
            from PIL import Image
            path = Path(_absolute_existing_path(row['media_path'], label=f'REDACTED_202{asset_id}'))
            reaction_video = path.suffix.lower() == 'REDACTED_183' and row.get('media_role') == 'reaction_insert'
            if path.suffix.lower() == 'REDACTED_187' or reaction_video:
                import subprocess
                metadata = json.loads(subprocess.run(['ffprobe', 'REDACTED_192', 'error', 'REDACTED_203', 'REDACTED_204', 'REDACTED_205', 'REDACTED_206', 'REDACTED_207', 'REDACTED_208', 'REDACTED_209', 'json', str(path)], check=True, capture_output=True, timeout=60).stdout)
                stream = metadata['streams'][0]
                if not reaction_video and stream['pix_fmt'] not in ('argb', 'rgba', 'bgra', 'abgr') and (not stream['pix_fmt'].startswith('yuva')):
                    raise ValueError(f'REDACTED_210{path}')
                times = [round(float(frame['best_effort_timestamp_time']) * 1000000) for frame in metadata['frames']]
                duration = round(float(stream['duration']) * 1000000)
                if len(times) < 2 or times[0] != 0 or (not all((a < b for a, b in zip(times, times[1:])))) or (times[-1] >= duration):
                    raise ValueError(f'REDACTED_211{path}')
                row.update(media_path=str(path), media_duration_us=duration, media_width=stream['width'], media_height=stream['height'], frame_count=len(times), media_frame_times_us=times, media_pixel_format=stream['pix_fmt'])
                if reaction_video:
                    row['duration_us'] = duration
            elif path.suffix.lower() in {'REDACTED_186', 'REDACTED_184', 'REDACTED_185'}:
                with Image.open(path) as picture:
                    if getattr(picture, 'n_frames', 1) != 1:
                        raise ValueError(f'REDACTED_212{path}')
                    picture.load()
                    row.update(media_path=str(path), media_kind='static_image', media_width=picture.width, media_height=picture.height, frame_count=1)
                    row.pop('media_duration_us', None)
            elif path.suffix.lower() == 'REDACTED_182':
                with Image.open(path) as animation:
                    durations = []
                    for index in range(animation.n_frames):
                        animation.seek(index)
                        durations.append(animation.info.get('duration', 0))
                    if animation.n_frames < 2:
                        raise ValueError(f'REDACTED_213{path}')
                    if any((value <= 0 for value in durations)):
                        import subprocess
                        metadata = json.loads(subprocess.check_output(['ffprobe', 'REDACTED_192', 'error', 'REDACTED_203', 'REDACTED_204', 'REDACTED_206', 'REDACTED_205', 'REDACTED_207', 'REDACTED_214', 'REDACTED_209', 'json', str(path)], timeout=60))
                        times = [round(float(f['best_effort_timestamp_time']) * 1000000) for f in metadata['frames']]
                        end = round(float(metadata['streams'][0]['duration']) * 1000000)
                        if len(times) != animation.n_frames or times[0] != 0 or (not all((a < b for a, b in zip(times, times[1:])))) or (end <= times[-1]):
                            raise ValueError(f'REDACTED_215{path}')
                        durations = [(b - a) / 1000 for a, b in zip(times, times[1:] + [end])]
                        row['media_frame_times_us'] = times
                    row.update(media_path=str(path), media_duration_us=round(sum(durations) * 1000), media_width=animation.width, media_height=animation.height, frame_count=animation.n_frames)
            else:
                raise ValueError(f'REDACTED_216{path}')
        if row.get('resource_path'):
            path = (ROOT / row['resource_path']).resolve()
            if not (path / 'config.json').is_file():
                raise ValueError(f'REDACTED_217{path}')
            row['resource_path'] = str(path)
        if not row.get('media_path') and (not str(row.get('resource_id', '')).strip()):
            raise ValueError(f'REDACTED_202{asset_id}REDACTED_218')
        row.update({'material_id': f'REDACTED_200{asset_id}', 'availability': 'executable_local_image' if row.get('media_kind') == 'static_image' else 'executable_local_animation' if row.get('media_path') else 'executable_resource_id', 'selectable_by_exact_id': True})
        stickers[asset_id] = row
    native_effects: dict[str, Any] = {}
    for asset_id, raw in config.get('food_native_effect_catalog', {}).items():
        row = dict(raw)
        if not str(row.get('name', '')).strip():
            raise ValueError(f'REDACTED_219{asset_id}REDACTED_220')
        if row.get('effect_resource'):
            resource = dict(row['effect_resource'])
            root = (ROOT / resource['path']).resolve()
            if not root.is_dir() or not (root / 'config.json').is_file():
                raise ValueError(f'REDACTED_221{root}')
            resource['path'] = str(root)
            row['effect_resource'] = resource
        row.update({'material_id': f'REDACTED_222{asset_id}', 'availability': 'executable_native_effect', 'selectable_by_exact_id': True})
        native_effects[asset_id] = row
    from scripts.jianying.plan_builder import _resolve_runtime
    _, native_sdk = _resolve_runtime()
    effect_enums = {'video_effect': native_sdk.VideoSceneEffectType, 'face_effect': native_sdk.VideoCharacterEffectType}
    video_resources = {(category, item.value.resource_id): item for category, enum in effect_enums.items() for item in enum}
    for entity in acquired_native:
        if entity.get('status') != 'acquired' or entity.get('native_effect_type') != 7 or (not (entity.get('commercial') or entity.get('usage_scope') == 'noncommercial')):
            continue
        category = entity.get('effect_category', 'video_effect')
        sdk = video_resources.get((category, entity['third_resource_id']))
        if sdk is None or entity['name'] == 'REDACTED_223':
            continue
        path = Path(entity['bundle_configs'][0]).parent.resolve()
        asset_id = 'acquired_' + entity['resource_id']
        native_effects[asset_id] = {'material_id': 'REDACTED_222' + asset_id, 'name': sdk.name, 'availability': 'executable_native_effect', 'selectable_by_exact_id': True, 'duration_us': 700000, 'runtime': 'jianying_local', 'commercial': bool(entity.get('commercial')), 'usage_scope': entity.get('usage_scope', 'commercial'), 'native_license_label': entity.get('native_license_label', 'REDACTED_224'), 'apply_only_when': 'REDACTED_174'.join(entity['usage_conditions']) if entity.get('usage_conditions') else 'REDACTED_226' if entity['name'] == 'REDACTED_225' else 'REDACTED_227', 'effect_resource': {'id': sdk.value.resource_id, 'effect_id': sdk.value.effect_id, 'path': str(path), 'category': category}, 'visual_previews': entity.get('visual_previews', []), 'source_catalog': 'acquired_jianying_tutorial_entity', 'resource_id': entity['resource_id']}
    for material in native_effects.values():
        category = material.get('effect_resource', {}).get('category', 'video_effect')
        sdk = next((item for item in effect_enums[category] if item.name == material['name']), None)
        if sdk is not None:
            material['adjustable_parameters'] = [{'name': param.name, 'minimum': 0, 'maximum': 100, 'default': 100 * (param.default_value - param.min_value) / (param.max_value - param.min_value)} for param in sdk.value.params if param.max_value > param.min_value]
    native_transitions = load_native_transition_materials()
    recipe_source = json.loads(EDITING_RECIPES.read_text(encoding='utf-8-sig'))
    if recipe_source.get('schema_version') != 1:
        raise ValueError(f'REDACTED_228{EDITING_RECIPES}')
    effect_caption_presets: dict[str, Any] = {}
    for preset_id, raw in recipe_source.get('caption_presets', {}).items():
        row = dict(raw)
        if row.get('material_id') != f'REDACTED_229{preset_id}':
            raise ValueError(f'REDACTED_230{preset_id}')
        if int(row.get('minimum_duration_us', 0)) < 1500000:
            raise ValueError(f'REDACTED_231{preset_id}')
        row.update({'availability': 'executable_native_template_preset', 'selectable_by_exact_id': True})
        effect_caption_presets[preset_id] = row
    executable_ids = {*(str(row['material_id']) for row in background_music.values()), *(str(row['material_id']) for row in sound_effects.values()), *(str(row['material_id']) for row in stickers.values()), *(str(row['material_id']) for row in native_effects.values()), *(str(row['material_id']) for row in native_transitions.values()), *(str(row['material_id']) for row in effect_caption_presets.values())}
    styled_texts: dict[str, Any] = {}
    style_index = STYLED_TEXT_ASSETS
    if style_index.is_file():
        styles = json.loads(style_index.read_text(encoding='utf-8-sig'))
        resource_root = (ROOT / styles['resource_root']).resolve()
        for style_id, raw in styles['styles'].items():
            source = resource_root / style_id
            font_resource = raw.get('font_resource')
            if font_resource is not None:
                if not str(font_resource.get('id', '')).strip():
                    raise ValueError(f'REDACTED_232{style_id}')
                font_resource = {**font_resource, 'path': _absolute_existing_path(font_resource.get('path'), label=f'REDACTED_233{style_id}')}
            elif not source.is_dir() or not any(source.rglob('config.json')):
                raise ValueError(f'REDACTED_234{source}')
            styled_texts[style_id] = {**raw, 'material_id': f'REDACTED_235{style_id}', 'style_id': style_id, 'resource_root': str(resource_root), 'availability': 'executable_native_styled_text', 'selectable_by_exact_id': True, 'runtime': 'jianying_local', 'minimum_duration_us': max(int(raw.get('minimum_duration_us', 0 if font_resource else 1500000)), int(raw.get('intro_animation', {}).get('duration_us', 0)), *(int(anim.get('duration_us', 0)) for anim in raw.get('text_animations', []))), 'font_size': float(raw.get('font_size', 15.0)), 'provenance': raw.get('provenance', styles['provenance']), **({'font_resource': font_resource} if font_resource is not None else {})}
        animation_resources = {item.value.resource_id: (kind, item) for kind, enum in [('intro', native_sdk.TextIntro), ('outro', native_sdk.TextOutro), ('loop', native_sdk.TextLoopAnim)] for item in enum}
        bound_animations = set()
        animation_bases = {key: value for key, value in styled_texts.items() if value.get('font_resource')}
        for entity in acquired_native:
            if entity.get('status') != 'acquired' or entity.get('native_effect_type') not in (18, 35) or (not (entity.get('commercial') or entity.get('usage_scope') == 'noncommercial')):
                continue
            resource_id = entity['third_resource_id']
            if resource_id in bound_animations or resource_id not in animation_resources:
                continue
            bound_animations.add(resource_id)
            kind, sdk = animation_resources[resource_id]
            for base_id, base in animation_bases.items():
                if kind not in base.get('animation_variant_kinds', ('intro', 'outro', 'loop')):
                    continue
                style_id = base_id + '__' + kind + '_' + resource_id
                row = copy.deepcopy(base)
                row.pop('intro_animation', None)
                row.pop('text_animations', None)
                row.update(style_id=style_id, material_id='REDACTED_235' + style_id, name=row['name'] + 'REDACTED_236' + entity['name'] + 'REDACTED_237' + kind + 'REDACTED_238', ordinary_caption_eligible=False, expression_contexts=list(dict.fromkeys([*base.get('expression_contexts', []), *entity.get('expression_contexts', [])])), commercial=bool(entity.get('commercial')), usage_scope=entity.get('usage_scope', 'commercial'), native_license_label=entity.get('native_license_label', 'REDACTED_224'))
                row['apply_only_when'] += 'REDACTED_174' + ('REDACTED_174'.join(entity['usage_conditions']) if entity.get('usage_conditions') else 'REDACTED_239' if kind == 'intro' else 'REDACTED_240' if kind == 'outro' else 'REDACTED_241')
                row['text_animations'] = [{'kind': kind, 'name': sdk.name, 'resource_id': sdk.value.resource_id, 'effect_id': sdk.value.effect_id, 'path': str(Path(entity['bundle_configs'][0]).parent.resolve()), 'visual_previews': entity.get('visual_previews', []), 'duration_us': 500000}]
                row['minimum_duration_us'] = max(row['minimum_duration_us'], 500000)
                if kind == 'intro':
                    row['intro_animation'] = row.pop('text_animations')[0]
                styled_texts[style_id] = row
        existing_font_ids = {row.get('font_resource', {}).get('id') for row in styled_texts.values()}
        for entity in acquired_native:
            font = entity.get('font_resource')
            if entity.get('status') != 'acquired' or entity.get('native_effect_type') != 10 or (not font) or (font['id'] in existing_font_ids) or (not (entity.get('commercial') or entity.get('usage_scope') == 'noncommercial')):
                continue
            font_path = _absolute_existing_path(font['path'], label='REDACTED_242' + font['id'])
            style_id = 'native_font_' + font['id']
            styled_texts[style_id] = {'material_id': 'REDACTED_235' + style_id, 'style_id': style_id, 'name': entity['name'], 'resource_root': entity['local_path'], 'font_resource': {'id': font['id'], 'path': font_path}, 'availability': 'executable_native_styled_text', 'selectable_by_exact_id': True, 'runtime': 'jianying_local', 'minimum_duration_us': 0, 'font_size': 15.0, 'ordinary_caption_eligible': False, 'apply_only_when': 'REDACTED_174'.join(entity['usage_conditions']), 'commercial': bool(entity.get('commercial')), 'usage_scope': entity.get('usage_scope', 'commercial'), 'provenance': 'REDACTED_243' + font['id'], 'expression_contexts': entity.get('expression_contexts', [])}
            existing_font_ids.add(font['id'])
        for entity in acquired_native:
            if entity.get('status') != 'acquired' or entity.get('native_effect_type') != 1 or entity.get('asset_kind') != 'artist_effect' or (not (entity.get('commercial') or entity.get('usage_scope') == 'noncommercial')):
                continue
            config_path = Path(entity['bundle_configs'][0])
            config_body = json.loads(config_path.read_text(encoding='utf-8-sig'))
            links = [link.get('type') for link in config_body.get('effect', {}).get('Link', [])]
            bundle_format = entity.get('artist_bundle_format')
            if bundle_format == 'TextStyle':
                valid = links == ['TextStyle'] and (config_path.parent / 'REDACTED_244').is_file()
            elif bundle_format == 'REDACTED_245':
                content = json.loads((config_path.parent / 'content.json').read_text(encoding='utf-8-sig'))
                prefab = str(content.get('filemap', {}).get('prefab', ''))
                target = (config_path.parent / prefab).resolve()
                valid = links == ['REDACTED_246'] and bool(prefab) and target.is_relative_to(config_path.parent.resolve()) and target.is_file() and bool(list(config_path.parent.rglob('REDACTED_247')))
            else:
                valid = False
            if not valid:
                raise ValueError('REDACTED_248' + entity['resource_id'])
            style_id = entity['resource_id']
            styled_texts[style_id] = {'material_id': 'REDACTED_235' + style_id, 'style_id': style_id, 'name': entity['name'], 'resource_root': str(Path(entity['local_path']).parents[1]), 'resource_id': style_id, 'source_catalog': entity['source'], 'availability': 'executable_native_styled_text', 'selectable_by_exact_id': True, 'runtime': 'jianying_local', 'font_size': 15.0, 'minimum_duration_us': 0, 'production_selectable': entity.get('production_selectable', False), 'apply_only_when': 'REDACTED_174'.join(entity['usage_conditions']), 'visual_previews': entity.get('visual_previews', []), 'expression_contexts': entity.get('expression_contexts', []), 'commercial': bool(entity.get('commercial')), 'usage_scope': entity.get('usage_scope', 'commercial'), 'REDACTED_137': {'resource_id': style_id, 'md5': entity['md5'], 'config_types': links, 'artist_bundle_format': bundle_format}}
        executable_ids.update((row['material_id'] for row in styled_texts.values()))
    editing_recipes: dict[str, Any] = {}
    recipe_inputs = dict(recipe_source.get('REDACTED_249', {}))
    for recipe_id, raw in config.get('REDACTED_250', {}).items():
        if recipe_id in recipe_inputs:
            raise ValueError('REDACTED_251' + recipe_id)
        recipe_inputs[recipe_id] = {**raw, 'selection_contract': 'independent_component_bindings', 'provenance': 'editor_curated_similar_asset_combination_not_observed_reference_copy', 'verification_scope': 'cached_components_not_auditioned_or_rendered_combination', 'runtime': 'jianying_local'}
    for recipe_id, raw in recipe_inputs.items():
        row = dict(raw)
        materials = row.get('materials')
        if not isinstance(materials, list) or not materials:
            raise ValueError(f'REDACTED_252{recipe_id}')
        for component in materials:
            material_id = str(component.get('material_id', ''))
            if material_id not in executable_ids:
                raise ValueError(f'REDACTED_253{recipe_id}REDACTED_254{material_id}')
        row.update({'REDACTED_139': recipe_id, 'availability': 'REDACTED_140', 'selection_contract': raw.get('selection_contract', 'REDACTED_255')})
        editing_recipes[recipe_id] = row
    for asset_id, material in stickers.items():
        paired_audio = material.get('paired_audio_material_id')
        if not paired_audio:
            continue
        recipe_id = asset_id + '_with_original_audio'
        editing_recipes[recipe_id] = {'REDACTED_139': recipe_id, 'name': material['name'] + 'REDACTED_256', 'apply_only_when': material['trigger'] + 'REDACTED_257', 'materials': [{'material_id': material['material_id']}, {'material_id': paired_audio}], 'expression_contexts': material['expression_contexts'], 'availability': 'REDACTED_140', 'runtime': 'jianying_local', 'selection_contract': 'independent_component_bindings'}
    for asset_id, material in native_effects.items():
        if not material.get('effect_resource'):
            continue
        recipe_id = f'native_effect_{asset_id}'
        editing_recipes[recipe_id] = {'REDACTED_139': recipe_id, 'name': material['name'], 'apply_only_when': material['apply_only_when'], 'materials': [{'material_id': material['material_id']}], 'availability': 'REDACTED_140', 'selection_contract': 'REDACTED_255', 'runtime': 'jianying_local'}
    editing_recipes.update(native_transition_recipes(native_transitions))
    for style_id, material in styled_texts.items():
        recipe_id = f'styled_text_{style_id}'
        editing_recipes[recipe_id] = {'REDACTED_139': recipe_id, 'name': material['name'], 'apply_only_when': material['apply_only_when'], 'materials': [{'material_id': material['material_id']}], 'availability': 'REDACTED_140', 'selection_contract': 'REDACTED_255', 'runtime': 'jianying_local'}
    learned_audio_events: list[dict[str, Any]] = []
    for row in audio_event_rows:
        sample_id = str(row['sample_id'])
        event_id = str(row['event_id'])
        audio_target_clip = _absolute_existing_path(row['audio_target_clip'], label=f'REDACTED_258{sample_id}/{event_id}')
        learned_audio_events.append({**row, 'material_id': f'REDACTED_259{sample_id}:{event_id}', 'audio_target_clip': audio_target_clip, 'audio_embedding': _absolute_existing_path(row['audio_embedding'], label=f'REDACTED_260{sample_id}/{event_id}'), 'duration_us': _wav_duration_us(audio_target_clip), 'availability': 'executable_local_file_by_exact_id', 'selectable_by_exact_id': True, 'automatic_semantic_selection': row.get('semantic_identity_status') == 'confirmed'})
    frame_style_references: list[dict[str, Any]] = []
    effect_caption_references: list[dict[str, Any]] = []
    for row in frame_event_rows:
        sample_id = str(row['sample_id'])
        event_id = str(row['event_id'])
        source_frame = _absolute_existing_path(row['source_frame'], label=f'REDACTED_261{sample_id}/{event_id}')
        reference = {**row, 'material_id': f'REDACTED_262{sample_id}:{event_id}', 'source_frame': source_frame, 'availability': 'reference_frame_only', 'selectable_by_exact_id': True, 'automatic_rendering': False}
        frame_style_references.append(reference)
        effect_caption = row.get('effect_caption')
        absence_statuses = {'none', 'none_confirmed', 'ordinary_caption_only', 'none_observed', 'none_observed_in_reviewed_frame', 'none_observed_at_this_scene', 'none_visible_in_reviewed_frame', 'none_visible_at_sampled_frame', 'native_resource_identity_unknown'}
        caption_status = effect_caption.get('status', '') if isinstance(effect_caption, dict) else str(effect_caption or '').strip()
        caption_observed = bool(effect_caption) and caption_status not in absence_statuses
        if caption_observed:
            effect_caption_references.append({'material_id': f'REDACTED_263{sample_id}:{event_id}', 'sample_id': sample_id, 'event_id': event_id, 'time_seconds': row.get('time_seconds'), 'effect_caption': effect_caption, 'source_frame': source_frame, 'availability': 'style_reference_only', 'selectable_by_exact_id': True, 'automatic_rendering': False})
    discovered_sources: list[dict[str, Any]] = []
    if DISCOVERED_MATERIAL_SOURCES.is_file():
        discovery = json.loads(DISCOVERED_MATERIAL_SOURCES.read_text(encoding='utf-8-sig'))
        if discovery.get('schema_version') != 1 or not isinstance(discovery.get('sources'), list):
            raise ValueError(f'REDACTED_264{DISCOVERED_MATERIAL_SOURCES}')
        discovered_sources = discovery['sources']
    research_source_receipts: list[dict[str, Any]] = []
    observed_combinations: list[dict[str, Any]] = []
    bgm_name_references: list[str] = []
    capcut_sound_effects: dict[str, Any] = {}
    capcut_video_effects: dict[str, Any] = {}
    if RESEARCH_MATERIAL_BINDINGS.is_file():
        if bindings.get('schema_version') != 1:
            raise ValueError(f'REDACTED_265{RESEARCH_MATERIAL_BINDINGS}')
        for receipt in bindings.get('REDACTED_169', []):
            row = dict(receipt)
            row['local_path'] = _absolute_existing_path(row.get('local_path'), label=f"REDACTED_266{row.get('source_id')}")
            for label, raw_path in row.get('analysis', {}).items():
                _absolute_existing_path(raw_path, label=f"REDACTED_267{row.get('source_id')}/{label}")
            row['availability'] = 'downloaded_observation_evidence'
            row['automatic_rendering'] = False
            research_source_receipts.append(row)
        observed_combinations = list(bindings.get('observed_combinations', []))
        bgm_name_references = [str(value) for value in bindings.get('bgm_name_references', [])]
        for asset_id, raw in bindings.get('capcut_sound_effects', {}).items():
            row = dict(raw)
            uri = str(row.get('stdraft_uri', ''))
            if not uri.startswith('REDACTED_268'):
                raise ValueError(f'REDACTED_269{asset_id}')
            row.update({'material_id': f'REDACTED_270{asset_id}', 'availability': 'executable_capcut_stdraft_resource', 'runtime': 'capcut_stdraft', 'selectable_by_exact_id': True})
            capcut_sound_effects[asset_id] = row
        for asset_id, raw in bindings.get('capcut_video_effects', {}).items():
            row = dict(raw)
            uri = str(row.get('stdraft_uri', ''))
            if not uri.startswith('REDACTED_271'):
                raise ValueError(f'REDACTED_272{asset_id}')
            row.update({'material_id': f'REDACTED_273{asset_id}', 'availability': 'executable_capcut_stdraft_resource', 'runtime': 'capcut_stdraft', 'selectable_by_exact_id': True})
            capcut_video_effects[asset_id] = row
    for asset_id, row in sound_effects.items():
        observation = previous_sounds.get(asset_id, {}).get('waveform_observation', {})
        identity = observation.get('input_identity', {})
        current = {'path': str(Path(row['path']).resolve()), **row.get('file_identity', {}), 'source_start_us': int(row.get('source_start_us', 0)), 'duration_us': int(row['duration_us'])}
        if observation and all((identity.get(key) == value for key, value in current.items())):
            row['waveform_observation'] = copy.deepcopy(observation)
    collections = json.loads(MATERIAL_COLLECTIONS.read_text(encoding='utf-8-sig')) if MATERIAL_COLLECTIONS.is_file() else {}
    for section in (background_music, sound_effects, stickers, native_effects, native_transitions, effect_caption_presets, styled_texts, capcut_sound_effects, capcut_video_effects):
        for material in section.values():
            memberships = [name for name, ids in collections.items() if material['material_id'] in ids]
            if memberships:
                material['collections'] = memberships
    return {'schema_version': 1, 'catalog_id': 'aheng_editing_materials_v1', 'selection_contract': {'executable_materials': 'REDACTED_276', 'capcut_stdraft_materials': 'REDACTED_277', 'unclassified_learned_audio': 'REDACTED_278', 'reference_materials': 'REDACTED_279'}, 'background_music': background_music, 'sound_effects': sound_effects, 'stickers': stickers, 'native_effects': native_effects, 'native_transitions': native_transitions, 'effect_caption_presets': effect_caption_presets, 'native_styled_texts': styled_texts, 'REDACTED_274': editing_recipes, 'capcut_sound_effects': capcut_sound_effects, 'capcut_video_effects': capcut_video_effects, 'observed_combinations': observed_combinations, 'expression_contexts': bindings.get('expression_contexts', {}), 'expression_material_index': build_expression_material_index(bindings, [sound_effects, stickers, native_effects, effect_caption_presets, styled_texts, capcut_sound_effects, capcut_video_effects], editing_recipes), 'bgm_name_references': bgm_name_references, 'REDACTED_275': research_source_receipts, 'learned_audio_events': learned_audio_events, 'frame_style_references': frame_style_references, 'effect_caption_references': effect_caption_references, 'discovered_external_sources': discovered_sources, 'source_videos': source_catalog, 'timeline_sample_ids': [str(row.get('sample_id', '')) for row in timeline_rows], 'counts': {'background_music': len(background_music), 'sound_effects': len(sound_effects), 'stickers': len(stickers), 'native_effects': len(native_effects), 'native_transitions': len(native_transitions), 'effect_caption_presets': len(effect_caption_presets), 'native_styled_texts': len(styled_texts), 'REDACTED_274': len(editing_recipes), 'capcut_sound_effects': len(capcut_sound_effects), 'capcut_video_effects': len(capcut_video_effects), 'observed_combinations': len(observed_combinations), 'bgm_name_references': len(bgm_name_references), 'REDACTED_275': len(research_source_receipts), 'learned_audio_events': len(learned_audio_events), 'frame_style_references': len(frame_style_references), 'effect_caption_references': len(effect_caption_references), 'discovered_external_sources': len(discovered_sources), 'source_videos': len(source_catalog), 'timeline_samples': len(timeline_rows)}}

def bind_observed_method_materials(timeline_rows, catalog, frame_event_rows=None):
    path = ROOT / 'REDACTED_280'
    if not path.is_file():
        return []
    source = json.loads(path.read_text(encoding='utf-8-sig'))
    works = {row['sample_id']: row for row in timeline_rows}
    materials = {row['material_id']: row for section in ('sound_effects', 'native_effects', 'native_transitions', 'stickers', 'effect_caption_presets', 'native_styled_texts', 'capcut_sound_effects', 'capcut_video_effects') for row in catalog.get(section, {}).values()}
    bound = []
    for row in source['bindings']:
        if row['sample_id'] not in works:
            continue
        work = works[row['sample_id']]
        expected = f"{row['sample_id']}:{row['track']}:{row['event_index']}"
        if row['method_event_id'] != expected:
            raise ValueError('REDACTED_281' + expected)
        event = work['tracks'][row['track']]['events'][row['event_index']]
        recipe = catalog['REDACTED_274'][row['REDACTED_139']] if row.get('REDACTED_139') else None
        if recipe is not None:
            if recipe.get('runtime') != row['runtime']:
                raise ValueError('REDACTED_282' + expected)
            if row['material_ids'] != [item['material_id'] for item in recipe['materials']]:
                raise ValueError('REDACTED_283' + expected)
        if not row['material_ids'] or any((key not in materials for key in row['material_ids'])):
            raise ValueError('REDACTED_284' + expected)
        for frame in row['reviewed_frames']:
            _absolute_existing_path(frame['path'], label=expected)
        observed_event = event
        intra_id = row.get('observed_intra_shot_event')
        if intra_id:
            matches = [frame for frame in frame_event_rows or [] if frame.get('sample_id') == row['sample_id'] and frame.get('event_id') == intra_id and (frame.get('source_frame') in {item['path'] for item in row['reviewed_frames']})]
            if len(matches) != 1:
                raise ValueError('REDACTED_285' + intra_id)
            frame = matches[0]
            observed_event = {key: copy.deepcopy(frame[key]) for key in ('event_id', 'time_seconds', 'source_frame', 'is_shot_change', 'script_or_visual') if key in frame}
        binding = {**{key: value for key, value in row.items() if key not in ('match_type', 'differences_from_reference', 'implementation_scope')}, 'creator_id': work['creator_id'], 'source_video': work.get('source_video'), 'reference_id': work.get('reference_id'), 'observed_event': observed_event, **({'REDACTED_140': recipe} if recipe is not None else {'executable_materials': [materials[key] for key in row['material_ids']]})}
        if intra_id:
            binding['carrier_shot_event'] = current_observed_shot_event(work, event.get('event_id'))
        bound.append(binding)
    return bound

def reference_visual_learning_input(given: dict, event_id: str) -> dict:
    given = copy.deepcopy(given)
    given['current_observed_semantic_anchor'].pop('source_event_text_or_visual', None)
    for frame in given.get('adjacent_observed_frames', []):
        if frame.get('event_id') == event_id:
            frame.pop('script_or_visual', None)
    clock_fields = ('event_id', 'time_seconds', 'source_frame', 'source_frame_number', 'is_shot_change', 'measured_beat_delta_ms')
    if 'current_observed_shot_event' in given:
        current = given['current_observed_shot_event']
        given['current_observed_shot_event'] = {key: current[key] for key in clock_fields if key in current}
    work = given.get('complete_observed_work')
    if work:
        tracks = work.get('tracks', {})
        for name in ('ordinary_captions', 'effect_captions', 'visual_effects'):
            tracks.pop(name, None)
        shots = tracks.get('shot_decisions', {})
        shared = shots.pop('shared_event_fields', {})
        if shared:
            shots['events'] = [{**copy.deepcopy(shared), **event} for event in shots.get('events', [])]
        for index, event in enumerate(shots.get('events', [])):
            if event.get('event_id') == event_id:
                shots['events'][index] = {key: event[key] for key in clock_fields if key in event}
    for binding in given.get('available_method_material_alternatives', []):
        for name in ('observed_content', 'REDACTED_286', 'reviewed_frames', 'observed_event'):
            binding.pop(name, None)
        for material in binding.get('executable_materials', []):
            material.pop('provenance', None)
    return given

def build_reference_visual_training(assets: Path, output: Path) -> dict:
    rows = load_jsonl(assets / 'REDACTED_287')
    frames = load_jsonl(assets / 'REDACTED_288')
    by_work = {}
    for frame in frames:
        by_work.setdefault(frame['sample_id'], []).append(frame)
    neighbours = {}
    for work_id, items in by_work.items():
        ordered = sorted(items, key=lambda item: float(item['time_seconds']))
        for index, frame in enumerate(ordered):
            neighbours[work_id, frame['event_id']] = ordered[max(0, index - 1):index + 2]
    images_by_path, result = ({}, [])
    sheet_rows = {}
    for frame in frames:
        if frame.get('source_frame_kind') == 'five_frame_contact_sheet_row':
            sheet_rows[frame['source_frame']] = max(sheet_rows.get(frame['source_frame'], 0), frame['contact_sheet_row'])

    def reference_picture(frame):
        path = Path(frame['source_frame'])
        path = (ROOT / path).resolve() if not path.is_absolute() else path.resolve()
        view = {'kind': frame.get('source_frame_kind', 'sampled_reference_picture')}
        if frame.get('source_frame_kind') == 'five_frame_contact_sheet_row':
            from PIL import Image
            stat = path.stat()
            row = frame['contact_sheet_row']
            analysis = json.loads((path.parent / 'analysis.json').read_text(encoding='utf-8-sig'))
            fps = float(analysis['fps'])
            center = frame['source_frame_number']
            if abs(center / fps - float(frame['time_seconds'])) > 1e-06:
                raise ValueError('REDACTED_289' + frame['event_id'])
            box = [0, (row - 1) * 480, 1350, row * 480]
            identity = {'path': str(path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'crop_box': box}
            digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
            target = output / 'REDACTED_290' / f'{digest}REDACTED_186'
            if not target.is_file():
                with Image.open(path) as source:
                    if source.size != (1350, sheet_rows[frame['source_frame']] * 480):
                        raise ValueError('REDACTED_291' + str(path))
                    target.parent.mkdir(parents=True, exist_ok=True)
                    source.crop(box).save(target)
            view.update(parent_image=identity, source_frames=[center + offset for offset in (-3, -1, 0, 1, 3)], source_seconds=[(center + offset) / fps for offset in (-3, -1, 0, 1, 3)])
            path = target.resolve()
        if path not in images_by_path:
            stat = path.stat()
            images_by_path[path] = {'path': str(path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
        return (copy.deepcopy(images_by_path[path]), view)
    for row in rows:
        given = json.loads(row['messages'][1]['content'])
        anchor = given['current_observed_semantic_anchor']
        event_id = anchor['anchor_id'].removeprefix(f"REDACTED_162{row['sample_id']}:")
        given = mask_current_transition_answer(given, event_id)
        given = reference_visual_learning_input(given, event_id)
        selected = neighbours[row['sample_id'], event_id]
        current = next((item for item in selected if item['event_id'] == event_id))
        if current['source_frame'] != anchor['source_frame'] or float(current['time_seconds']) != float(anchor['observed_at_seconds']):
            raise ValueError('REDACTED_292' + anchor['anchor_id'])
        images, picture_clock = ([], [])
        for frame in selected:
            picture, view = reference_picture(frame)
            images.append(picture)
            picture_clock.append({'image_number': len(images), 'event_id': frame['event_id'], 'reference_seconds': frame['time_seconds'], 'is_current_event': frame['event_id'] == event_id, 'source_view': view})
        given['actual_reference_pictures'] = picture_clock
        given['reference_learning_scope'] = 'REDACTED_293'
        target = json.loads(row['messages'][-1]['content'])
        result.append({**copy.deepcopy(row), 'editing_family': 'reference_learning', 'supervision_modality': 'image_conditioned_reference_observation', 'stage_training_task': {'decision_stage': 'reference_edit_observation', 'source_kind': 'REDACTED_294', 'source_dataset': str((assets / 'REDACTED_287').resolve()), 'semantic_anchor_id': anchor['anchor_id'], 'original_images': images, 'decision_target': target, 'output_schema': given['output_contract']['json_schema']}, 'messages': [{'role': 'system', 'content': row['messages'][0]['content'] + 'REDACTED_295'}, {'role': 'user', 'content': [*[{'type': 'image', 'image': item['path']} for item in images], {'type': 'text', 'text': json.dumps(given, ensure_ascii=False)}]}, copy.deepcopy(row['messages'][-1])]})
    output.mkdir(parents=True, exist_ok=True)
    destination = output / 'REDACTED_296'
    write_jsonl(destination, result)
    covered = {r['sample_id'] for r in result}
    works = load_jsonl(assets / 'REDACTED_297')
    return {'output': str(destination), 'reference_works': len(covered), 'references_without_event_supervision': [r['sample_id'] for r in works if r['sample_id'] not in covered], 'observed_event_tasks': len(result), 'unique_original_images': len(images_by_path), 'split_unit': 'complete_reference_work', 'production_inference_replaced': False, 'training_started': False, 'scope': 'reference_observation_before_new_footage_transfer'}

def build_family_training_assets(timeline_rows: list[dict[str, Any]], sft_rows: list[dict[str, Any]], frame_rows: list[dict[str, Any]], audio_rows: list[dict[str, Any]], output: Path, method_material_bindings: list[dict[str, Any]] | None=None) -> dict[str, Any]:
    voice_creators = {'ait_liangliang', 'xiaomu_tebieku', 'xiebrorou', 'dingdingdang_ganfanle'}
    families = {'voice_method_pool': voice_creators, 'atmosphere_bgm': {'xiuming', 'li_xiaopang', 'ato'}}
    manifest: dict[str, Any] = {}
    for family, creators in families.items():
        works = [row for row in timeline_rows if row.get('creator_id') in creators]
        sample_ids = {row['sample_id'] for row in works}
        training = [{**row, 'editing_family': family, 'creator_role': 'evidence_provenance_only'} for row in sft_rows if row['sample_id'] in sample_ids]
        events = []
        for work in works:
            for binding in method_material_bindings or []:
                if binding['sample_id'] != work['sample_id']:
                    continue
                events.append({'method_event_id': binding['method_event_id'], 'editing_family': family, 'complete_timeline_sample_id': work['sample_id'], 'creator_id': work['creator_id'], 'track': binding['track'], 'evidence': {**copy.deepcopy(binding['observed_event']), 'reviewed_frames': copy.deepcopy(binding['reviewed_frames'])}, 'material_bindings': [copy.deepcopy(binding)], 'renderability': 'executable_materials_available'})
        write_jsonl(output / f'{family}REDACTED_298', training)
        write_jsonl(output / f'{family}REDACTED_299', events)
        write_jsonl(output / f'{family}REDACTED_300', [row for row in frame_rows if row['sample_id'] in sample_ids])
        write_jsonl(output / f'{family}REDACTED_301', [row for row in audio_rows if row['sample_id'] in sample_ids])
        manifest[family] = {'complete_work_count': len(works), 'sft_pair_count': len(training), 'method_event_count': len(events), 'creator_ids': sorted({row['creator_id'] for row in works}), 'missing_creator_timelines': sorted(creators - {row['creator_id'] for row in works}), 'executable_method_event_count': sum((bool(row['material_bindings']) for row in events)), 'contract': 'REDACTED_302'}
    return manifest

def build(metrics_path: Path | list[Path] | tuple[Path, ...], timeline_path: Path | list[Path] | tuple[Path, ...], output: Path, frame_event_path: Path | list[Path] | tuple[Path, ...] | None=None, audio_event_path: Path | list[Path] | tuple[Path, ...] | None=None) -> dict[str, Any]:
    metrics_paths = [metrics_path] if isinstance(metrics_path, Path) else list(metrics_path)
    source_catalog = []
    for current_metrics in metrics_paths:
        metrics_document = json.loads(current_metrics.read_text(encoding='utf-8-sig'))
        creator_id = str(metrics_document.get('creator_id') or 'xiebrorou')
        for video in metrics_document.get('videos', []):
            source_path = Path(str(video.get('path', '')))
            source_catalog.append({'creator_id': creator_id, 'title': str(video.get('title', '')), 'source_video': str(source_path), 'source_video_exists': source_path.exists(), 'duration_seconds': video.get('duration_seconds'), 'fps': video.get('fps'), 'width': video.get('width'), 'height': video.get('height'), 'hard_cut_count': video.get('hard_cut_count'), 'cuts_per_minute': video.get('cuts_per_minute'), 'average_shot_seconds': video.get('average_shot_seconds'), 'integrated_lufs': video.get('integrated_lufs'), 'lra_lu': video.get('lra_lu'), 'true_peak_dbtp': video.get('true_peak_dbtp')})
    timeline_paths = [timeline_path] if isinstance(timeline_path, Path) else list(timeline_path)
    timeline_rows = [row for current in timeline_paths for row in load_jsonl(current)]
    for row in timeline_rows:
        tracks = row.get('tracks')
        if not isinstance(tracks, dict):
            raise ValueError('REDACTED_303')
        missing = [name for name in EDITING_TRACKS if name not in tracks]
        if missing:
            raise ValueError(f'REDACTED_304{missing}')
        if 'writer_expert' in row or 'writing_style' in row:
            raise ValueError('REDACTED_305')

    def source_identity(raw_path: str) -> str:
        path = Path(raw_path)
        if not path.is_absolute():
            path = ROOT / path
        return str(path.resolve()).casefold()
    catalog_source_ids = {source_identity(str(row['source_video'])) for row in source_catalog}
    for timeline in timeline_rows:
        raw_source = str(timeline.get('source_video', '')).strip()
        if not raw_source:
            continue
        identity = source_identity(raw_source)
        if identity in catalog_source_ids:
            continue
        source_path = Path(raw_source)
        if not source_path.is_absolute():
            source_path = ROOT / source_path
        source_catalog.append({'creator_id': str(timeline.get('creator_id', '')), 'title': str(timeline.get('title', '')), 'source_video': raw_source, 'source_video_exists': source_path.exists(), 'duration_seconds': timeline.get('duration_seconds'), 'fps': None, 'width': None, 'height': None, 'hard_cut_count': None, 'cuts_per_minute': None, 'average_shot_seconds': None, 'integrated_lufs': None, 'lra_lu': None, 'true_peak_dbtp': None, 'catalog_source': 'timeline_annotation'})
        catalog_source_ids.add(identity)
    frame_event_paths = [] if frame_event_path is None else [frame_event_path] if isinstance(frame_event_path, Path) else list(frame_event_path)
    frame_event_rows = [row for current in frame_event_paths for row in load_jsonl(current)]
    required_frame_fields = {'sample_id', 'creator_id', 'event_id', 'time_seconds', 'script_or_visual', 'caption_track', 'effect_caption', 'source_frame'}
    for row in frame_event_rows:
        missing = sorted(required_frame_fields - row.keys())
        if missing:
            raise ValueError(f'REDACTED_306{missing}')
        if any((field in row for field in ('writer_expert', 'writing_style', 'style_summary'))):
            raise ValueError('REDACTED_307')
        source_frame = ROOT / str(row['source_frame'])
        if not source_frame.exists():
            raise ValueError(f'REDACTED_308{source_frame}')
    for work in timeline_rows:
        reviewed = [row for row in frame_event_rows if row['sample_id'] == work['sample_id'] and 'shot_intent' in row]
        if reviewed:
            work.setdefault('evidence', {})['reviewed_shot_intents'] = reviewed
    audio_event_paths = [] if audio_event_path is None else [audio_event_path] if isinstance(audio_event_path, Path) else list(audio_event_path)
    audio_event_rows = [row for current in audio_event_paths for row in load_jsonl(current)]
    required_audio_fields = {'sample_id', 'creator_id', 'event_id', 'time_seconds', 'audio_event_class', 'placement_training_status', 'semantic_identity_status', 'audio_target_clip', 'audio_embedding'}
    for row in audio_event_rows:
        missing = sorted(required_audio_fields - row.keys())
        if missing:
            raise ValueError(f'REDACTED_309{missing}')
        if row['placement_training_status'] != 'measured':
            raise ValueError('REDACTED_310')
        if row['semantic_identity_status'] == 'confirmed' and (not row.get('confirmed_identity')):
            raise ValueError('REDACTED_311')
        for field in ('audio_target_clip', 'audio_embedding'):
            target = ROOT / str(row[field])
            if not target.exists():
                raise ValueError(f'REDACTED_312{target}')
    output.mkdir(parents=True, exist_ok=True)
    write_jsonl(output / 'REDACTED_313', source_catalog)
    write_jsonl(output / 'REDACTED_297', timeline_rows)
    write_jsonl(output / 'REDACTED_288', frame_event_rows)
    write_jsonl(output / 'REDACTED_314', audio_event_rows)
    material_catalog = build_material_catalog(source_catalog, timeline_rows, frame_event_rows, audio_event_rows)
    method_bindings = bind_observed_method_materials(timeline_rows, material_catalog, frame_event_rows)
    material_catalog['method_material_bindings'] = method_bindings
    _refresh_expression_index(material_catalog, method_bindings)
    material_catalog['counts']['bound_method_events'] = len({row['method_event_id'] for row in method_bindings})
    editing_sft_rows = build_editing_sft_rows(timeline_rows, frame_event_rows, audio_event_rows, method_bindings)
    write_jsonl(output / 'REDACTED_315', editing_sft_rows)
    semantic_editing_sft_rows = build_semantic_editing_sft_rows(timeline_rows, frame_event_rows, audio_event_rows, method_bindings)
    write_jsonl(output / 'REDACTED_287', semantic_editing_sft_rows)
    editing_families = build_family_training_assets(timeline_rows, editing_sft_rows, frame_event_rows, audio_event_rows, output, method_bindings)
    catalog_target = material_catalog_path(output)
    catalog_target.parent.mkdir(parents=True, exist_ok=True)
    catalog_target.write_text(json.dumps(material_catalog, ensure_ascii=False, indent=2), encoding='utf-8')
    manifest = {'schema_version': 1, 'model_family': 'aheng_editing_model', 'scope': 'editing_only', 'forbidden_inputs': ['writer_adapter_weights', 'creator_writing_style_summary'], 'input_contract': ['approved_script', 'source_media', 'time_aligned_editing_events'], 'output_tracks': list(EDITING_TRACKS), 'source_video_count': len(source_catalog), 'timeline_sample_count': len(timeline_rows), 'frame_aligned_event_count': len(frame_event_rows), 'audio_aligned_event_count': len(audio_event_rows), 'editing_sft_pair_count': len(editing_sft_rows), 'semantic_editing_sft_pair_count': len(semantic_editing_sft_rows), 'audio_target_contract': 'REDACTED_316', 'generated_files': ['REDACTED_313', 'REDACTED_297', 'REDACTED_288', 'REDACTED_314', 'REDACTED_315', 'REDACTED_287', str(catalog_target)], 'material_catalog_counts': material_catalog['counts'], 'editing_families': editing_families}
    manifest['generated_files'].extend((f'{family}-{kind}REDACTED_317' for family in editing_families for kind in ('sft', 'REDACTED_318', 'REDACTED_319', 'REDACTED_320')))
    (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    return manifest

def refresh_native_transitions(output: Path) -> dict[str, Any]:
    target = material_catalog_path(output)
    original = target.read_bytes()
    current = json.loads(original)
    transitions = load_native_transition_materials()
    recipes = native_transition_recipes(transitions)
    current['native_transitions'] = transitions
    current.setdefault('REDACTED_274', {}).update(recipes)
    current.setdefault('counts', {})['native_transitions'] = len(transitions)
    current['counts']['REDACTED_274'] = len(current['REDACTED_274'])
    fd, temporary = tempfile.mkstemp(prefix='REDACTED_321', suffix='REDACTED_322', dir=target.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            json.dump(current, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
        if target.read_bytes() != original:
            raise ValueError('REDACTED_323')
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return {'native_transitions': len(transitions), 'REDACTED_324': len(recipes), 'REDACTED_325': True, 'catalog': str(target)}

def _refresh_expression_index(catalog, method_bindings):
    bindings = json.loads(RESEARCH_MATERIAL_BINDINGS.read_text(encoding='utf-8-sig'))
    catalog['expression_material_index'] = build_expression_material_index(bindings, [catalog[key] for key in ('sound_effects', 'stickers', 'native_effects', 'effect_caption_presets', 'native_styled_texts', 'capcut_sound_effects', 'capcut_video_effects')], catalog['REDACTED_274'], method_bindings)

def refresh_executable_materials(output: Path) -> dict[str, Any]:
    target = material_catalog_path(output)
    original = target.read_bytes()
    current = json.loads(original)
    acquired = build_material_catalog([], [], [], [])
    sections = ('background_music', 'sound_effects', 'stickers', 'native_effects', 'native_transitions', 'effect_caption_presets', 'native_styled_texts', 'REDACTED_274', 'capcut_sound_effects', 'capcut_video_effects', 'REDACTED_275', 'observed_combinations', 'expression_contexts', 'expression_material_index')
    for section in sections:
        current[section] = acquired[section]
        current['counts'][section] = len(acquired[section])
    timeline_path = output / 'REDACTED_297'
    frame_path = output / 'REDACTED_288'
    if timeline_path.is_file() and frame_path.is_file():

        def read_rows(path):
            return [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
        bindings = bind_observed_method_materials(read_rows(timeline_path), current, read_rows(frame_path))
        current['method_material_bindings'] = bindings
        current['counts']['bound_method_events'] = len({row['method_event_id'] for row in bindings})
    _refresh_expression_index(current, current.get('method_material_bindings', []))
    fd, temporary = tempfile.mkstemp(prefix='REDACTED_326', suffix='REDACTED_322', dir=target.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            json.dump(current, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
        if target.read_bytes() != original:
            raise ValueError('REDACTED_323')
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return {'refreshed_sections': {key: len(current[key]) for key in sections}, 'REDACTED_325': True, 'reference_bindings_refreshed': timeline_path.is_file() and frame_path.is_file(), 'catalog': str(target)}

def recorded_work_type(work: dict | None, slot: str | None=None) -> dict:
    work = work or {}
    semantic = work.get('semantic_request', {})
    for container in (work, work.get('current_operation', {}), semantic, semantic.get('current_operation', {})):
        value = container.get('editing_work_types_by_slot', {}).get(slot)
        if isinstance(value, dict) and value.get('type'):
            return copy.deepcopy(value)
    contexts = [work, work.get('input', {}), work.get('editing_evidence', {}), work.get('editing_reference_context', {}), work.get('goal_reference_selection', {}).get(slot, {}), work.get('creator_editing_models_by_slot', {}).get(slot, {}), semantic.get('creator_editing_models_by_slot', {}).get(slot, {})]
    for context in contexts:
        if not isinstance(context, dict):
            continue
        value = context.get('work_type')
        if isinstance(value, dict) and value.get('type'):
            return copy.deepcopy(value)
    return {'type': 'REDACTED_327', 'presenter_gender': None}

def recorded_task_work_types(task: dict, slots: list[str]) -> dict:
    by_slot = {slot: recorded_work_type(task['original_decision_input'], slot) for slot in slots}
    try:
        sent = json.loads(task.get('original_prompt', ''))
    except (TypeError, ValueError):
        sent = None
    if isinstance(sent, dict):
        for slot, kind in by_slot.items():
            if kind['type'] == 'REDACTED_327':
                by_slot[slot] = recorded_work_type(sent, slot)
    kinds = list(by_slot.values())
    kind = kinds[0] if kinds and all((value == kinds[0] for value in kinds)) else {'type': 'mixed_work_types', 'presenter_gender': None}
    return {'work_type': copy.deepcopy(kind), 'work_types_by_slot': by_slot}

def recorded_packaging_correction(record: dict, path: Path, package_id: str) -> dict | None:
    work = record.get('work_identity', {})
    payload = work.get('input', {})
    current = payload.get('current_content_package', work)
    recovery = current.get('REDACTED_328', {})
    before = recovery.get('previous_choices', {})
    review = recovery.get('review_feedback') or recovery.get('instruction')
    request = consumed_response_request(record)
    if (not review or not before.get('decisions')) and request:
        sent = recorded_packaging_payload(request)
        if sent is not None:
            payload = sent
            current = payload.get('current_content_package', {})
            recovery = current.get('REDACTED_328', {})
            before = recovery.get('previous_choices', {})
            review = recovery.get('review_feedback') or recovery.get('instruction')
    if not review or not before.get('decisions'):
        return None
    try:
        after = json.loads(record.get('response_text', ''))
    except (TypeError, ValueError):
        return None
    if not isinstance(after, dict) or not after.get('decisions'):
        return None
    spans = [span for node in work.get('visual_evidence', []) for span in node.get('selected_visual_spans', [])]
    has_ranges = bool(spans) and all((span.get('source_path') and isinstance(span.get('source_start_us'), int) and isinstance(span.get('source_end_us'), int) and (span['source_end_us'] > span['source_start_us']) for span in spans))
    if not spans and payload:
        samples = payload.get('current_canvas_pictures', {}).get(current.get('slot'), {}).get('samples', [])
        identities = [sample.get('source_identity', {}) for sample in samples]
        has_ranges = bool(identities) and all((identity.get('path') and isinstance(identity.get('source_start_us'), int) and isinstance(identity.get('duration_us'), int) and (identity['duration_us'] > 0) for identity in identities))
    row = {'sample_id': hashlib.sha256(json.dumps([work, after], ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest(), 'sample_kind': 'REDACTED_330', 'package_id': package_id, 'slot': current.get('slot'), 'editing_family': 'goal_directed', 'source_response': str(path), 'work_type': recorded_work_type(current, current.get('slot')), 'original_decision_input': work, 'original_requests': record.get('requests', []), 'before_edit': before, 'REDACTED_329': review, 'proposed_after_edit': after, 'status': 'pending_render_or_content_acceptance', 'missing_for_supervision': ['accepted_correction_render', *([] if has_ranges else ['REDACTED_331']), *([] if request else ['consumed_request_not_identified'])]}
    if request:
        row.update(original_prompt=request['prompt'], output_schema=request['schema'], original_images=request.get('images', []))
    return row

def recorded_visual_answer(record: dict) -> tuple[dict, dict] | None:
    try:
        answer = json.loads(record.get('response_text', ''))
    except (TypeError, ValueError):
        return None
    if not isinstance(answer, dict):
        return None
    if answer.get('visual_beats'):
        return (answer, answer)
    work = record.get('work_identity', {})
    before = work.get('editing_evidence', {}).get('prior_visual_edit')
    indices = work.get('local_repair_indices')
    if not before or not indices or (not answer.get('replacements')):
        return None
    from scripts.aheng_music_led import merge_local_visual_repair
    from scripts.aheng_stage_contracts import StageContractError
    try:
        applied = merge_local_visual_repair({'decision': before, 'indices': indices}, answer)
    except StageContractError:
        return None
    return (answer, applied)

def recorded_visual_correction(record: dict, path: Path, package_id: str) -> dict | None:
    work = record.get('work_identity', {})
    payload = work.get('input', {})
    context = payload.get('complete_editing_evidence', work.get('editing_evidence', {}))
    repair = context.get('repair_requirement', {})
    before = repair.get('previous_decision') or context.get('prior_visual_edit')
    if not before or not repair.get('reason'):
        return None
    resolved = recorded_visual_answer(record)
    if resolved is None:
        return None
    after, applied = resolved
    request = consumed_response_request(record)
    row = {'sample_id': hashlib.sha256(json.dumps([work, after], ensure_ascii=False, sort_keys=True).encode()).hexdigest(), 'sample_kind': 'REDACTED_332', 'package_id': package_id, 'slot': work.get('slot'), 'editing_family': 'goal_directed', 'source_response': str(path), 'work_type': recorded_work_type(context, work.get('slot')), 'original_decision_input': work, 'original_requests': record.get('requests', []), 'before_edit': before, 'REDACTED_329': repair, 'proposed_after_edit': applied, 'original_model_answer': after, 'status': 'pending_render_or_content_acceptance', 'missing_for_supervision': ['accepted_correction_render', *([] if request else ['consumed_request_not_identified'])]}
    if request:
        row.update(original_prompt=request['prompt'], output_schema=request['schema'], original_images=request.get('images', []))
    return row

def recorded_packaging_corrections(root: Path, package_id: str, responses: list[Path] | None=None) -> list[dict]:
    rows, seen = ([], set())
    paths = [*sorted((root / 'REDACTED_333').glob('REDACTED_334')), *sorted((root / 'REDACTED_335').glob('REDACTED_336')), *(responses or [])]
    for path in paths:
        record = json.loads(path.read_text(encoding='utf-8-sig'))
        row = recorded_packaging_correction(record, path, package_id)
        if row is None:
            row = recorded_visual_correction(record, path, package_id)
        if row is not None and row['sample_id'] not in seen:
            rows.append(row)
            seen.add(row['sample_id'])
    return rows

def recorded_show_correction(record: dict, path: Path, package_id: str) -> dict | None:
    work = record.get('work_identity', {})
    digest = work.get('editorial_repair')
    if not digest:
        return None
    repair = work.get('editorial_repair_input')
    if repair is None:
        for request in record.get('requests', []):
            prompt = request.get('prompt', '')
            start = prompt.rfind('REDACTED_337')
            if start < 0:
                continue
            try:
                candidate = json.loads(prompt[start:])
            except (TypeError, ValueError):
                continue
            if hashlib.sha256(json.dumps(candidate, ensure_ascii=False, sort_keys=True).encode()).hexdigest() == digest:
                repair = candidate
                break
    if not isinstance(repair, dict) or hashlib.sha256(json.dumps(repair, ensure_ascii=False, sort_keys=True).encode()).hexdigest() != digest:
        return None
    try:
        after = json.loads(record.get('response_text', ''))
    except (TypeError, ValueError):
        return None
    if not repair.get('previous_editorial') or not isinstance(after, dict) or (not after.get('clips')):
        return None
    return {'sample_id': hashlib.sha256(json.dumps([work, after], ensure_ascii=False, sort_keys=True).encode()).hexdigest(), 'sample_kind': 'REDACTED_338', 'package_id': package_id, 'editing_family': 'goal_directed', 'source_response': str(path), 'work_type': {'type': 'show_highlight', 'presenter_gender': None}, 'original_decision_input': work, 'original_requests': record.get('requests', []), 'before_edit': repair['previous_editorial'], 'REDACTED_329': repair['compile_error'], 'rendered_review_images': repair.get('rendered_review_images', []), 'proposed_after_edit': after, 'status': 'pending_render_or_content_acceptance', 'missing_for_supervision': ['accepted_correction_render']}

def consumed_response_request(record: dict) -> dict | None:
    requests = record.get('requests', [])
    binding = record.get('response_request_identity')
    matches = [row for row in requests if row.get('request_identity') == binding] if binding else requests if len(requests) == 1 else []
    if len(matches) != 1 or not matches[0].get('prompt') or (not matches[0].get('schema')):
        return None
    return matches[0]

def training_supervision_modality(images) -> str:
    return 'image_conditioned_decision' if images else 'text_conditioned_decision_only'

def current_color_training_tasks(root: Path, plans: dict[str, dict]) -> list[dict]:
    tasks = []
    for path in sorted((root / 'REDACTED_339').glob('REDACTED_340')):
        record = json.loads(path.read_text(encoding='utf-8-sig'))
        work = record.get('work_identity', {})
        if work.get('kind') != 'reference_lighting_grade':
            continue
        try:
            answer = json.loads(record.get('response_text', ''))
        except (TypeError, ValueError):
            continue
        groups = answer.get('groups') if isinstance(answer, dict) else None
        request = consumed_response_request(record)
        if not groups or not request or set(groups) != set(work.get('groups', {})):
            continue
        images = request.get('images', [])
        if not images:
            continue
        consumed, found = ({}, set())
        for slot, plan in plans.items():
            for span in plan.get('visual_program', {}).get('spans', []):
                grade = span.get('color_grade', {})
                key = grade.get('lighting_group')
                if key not in groups or grade.get('reference', {}).get('reference_id') != work.get('reference_id'):
                    continue
                result = groups[key]
                if grade.get('adjustments') != {'exposure': 0, 'fade': 0, **result['adjustments']} or grade.get('diagnosis') != result['diagnosis'] or grade.get('filter') is not None:
                    continue
                found.add(key)
                consumed.setdefault(slot, []).append({key: copy.deepcopy(span[key]) for key in ('visual_span_id', 'visual_candidate_id', 'source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us', 'color_grade') if key in span})
        if found != set(groups):
            continue
        tasks.append({'decision_stage': 'content_package_color_grading', 'production_consumer': 'scripts.reference_color.prepare_color_programs', 'source_response': str(path), 'original_decision_input': work, 'original_prompt': request['prompt'], 'output_schema': request['schema'], 'original_images': images, 'decision_target': answer, 'decision_scope_slots': sorted(consumed), 'consumed_spans_by_slot': consumed, 'supervision_modality': 'image_conditioned_decision'})
    return tasks

def recorded_packaging_payload(request: dict) -> dict | None:
    try:
        payload = json.loads(request['prompt'].splitlines()[-1])
    except (ValueError, KeyError, IndexError):
        return None
    if not isinstance(payload, dict):
        return None

    def expand(value):
        if isinstance(value, list):
            return [expand(item) for item in value]
        if not isinstance(value, dict):
            return value
        if 'same_as' not in value:
            return {key: expand(item) for key, item in value.items()}
        referenced = payload
        for key in value['same_as'].removeprefix('REDACTED_341').split('/'):
            key = key.replace('REDACTED_342', '/').replace('REDACTED_343', 'REDACTED_344')
            referenced = referenced[int(key)] if isinstance(referenced, list) else referenced[key]
        result = expand(referenced)
        if set(value) == {'same_as'}:
            return result
        if 'only_fields' in value:
            result = {key: result[key] for key in value['only_fields']}
        for key in value.get('remove_inherited_fields', []):
            result.pop(key, None)
        return {**result, **{key: expand(item) for key, item in value.items() if key not in {'same_as', 'only_fields', 'remove_inherited_fields'}}}
    try:
        return expand(payload)
    except (KeyError, TypeError, ValueError, IndexError):
        return None

def recorded_packaging_recovery_target(record: dict, request: dict, answer: dict) -> dict | None:
    from jsonschema import Draft202012Validator
    from scripts.aheng_editing_model import resolve_packaging_recovery
    work = record.get('work_identity', {})
    recovery = work.get('REDACTED_328')
    if not recovery or not work.get('visual_evidence') or (not work.get('semantic_anchors_by_node')):
        return None
    payload = recorded_packaging_payload(request)
    if payload is None:
        return None
    try:
        recipes = payload['REDACTED_345']
        visible = [{span['visual_span_id']: span for span in row['selected_visual_spans'] if span['timeline_start_us'] < row['timeline_end_us'] and span['timeline_end_us'] > row['timeline_start_us']} for row in work['visual_evidence']]
        target = resolve_packaging_recovery(answer, recovery, recipes, work['semantic_anchors_by_node'], visible)
        node_schema = request['schema']['properties']['decisions']['items']
        while 'REDACTED_346' in node_schema:
            reference = node_schema['REDACTED_346']
            node_schema = request['schema']
            for key in reference.removeprefix('REDACTED_341').split('/'):
                node_schema = node_schema[key.replace('REDACTED_342', '/').replace('REDACTED_343', 'REDACTED_344')]
        if 'REDACTED_347' not in node_schema.get('properties', {}):
            for row in target['decisions']:
                row.pop('REDACTED_347', None)
        if list(Draft202012Validator(request['schema']).iter_errors(target)):
            return None
    except (KeyError, TypeError, ValueError, IndexError):
        return None
    return target

def recorded_fields_retained(original, consumed):
    if isinstance(original, dict):
        return isinstance(consumed, dict) and all((key in consumed and recorded_fields_retained(value, consumed[key]) for key, value in original.items()))
    if isinstance(original, list):
        return isinstance(consumed, list) and len(original) == len(consumed) and all((recorded_fields_retained(left, right) for left, right in zip(original, consumed)))
    return original == consumed

def current_packaging_training_task(plan: dict) -> dict | None:
    receipt = plan.get('packaging', {}).get('REDACTED_348', {})
    response_path = receipt.get('REDACTED_349')
    if not response_path or not Path(response_path).is_file():
        return None
    record = json.loads(Path(response_path).read_text(encoding='utf-8-sig'))
    try:
        answer = json.loads(record.get('response_text', ''))
    except (TypeError, ValueError):
        return None
    if not isinstance(answer, dict) or not answer.get('decisions'):
        return None
    request = consumed_response_request(record)
    if request is None:
        return None
    target = answer
    if not all((recorded_fields_retained(answer.get(key), receipt.get(key)) for key in ('decisions', 'bgm_id', 'ordinary_captions'))):
        target = recorded_packaging_recovery_target(record, request, answer)
    if target is None or target.get('missing_material_requests') or (not all((recorded_fields_retained(target.get(key), receipt.get(key)) for key in ('decisions', 'bgm_id', 'ordinary_captions')))):
        return None
    return {'decision_stage': 'content_package_packaging', 'production_consumer': 'scripts.aheng_editing_model.decide_content_package_editing', 'source_response': str(response_path), 'original_decision_input': record.get('work_identity', {}), 'original_prompt': request['prompt'], 'output_schema': request['schema'], 'original_images': request.get('images', []), 'decision_target': target, **({'original_model_answer': answer, 'target_origin': 'REDACTED_350'} if target != answer else {}), 'supervision_modality': training_supervision_modality(request.get('images', []))}

def current_component_packaging_training_tasks(root, slot, decision):
    from jsonschema import Draft202012Validator
    runtime = (root / 'REDACTED_335').resolve()
    paths = [*runtime.glob('REDACTED_351'), *(runtime / 'operations').glob('REDACTED_352')]
    for path in sorted(paths):
        sound_record = json.loads(path.read_text(encoding='utf-8-sig'))
        identity = sound_record.get('work_identity', {})
        if identity.get('kind') not in {'semantic_visual_matching', 'cloud_expression'} or identity.get('packaging_component') != 'sound' or identity.get('independent_packaging_slot') != slot:
            continue
        planning_path = Path(identity['REDACTED_353'])
        if planning_path.resolve().parent != path.resolve().parent or not planning_path.resolve().is_relative_to(runtime) or (not planning_path.is_file()):
            continue
        if identity.get('kind') == 'cloud_expression' and path.parent.name != identity.get('operation_id'):
            continue
        planning_record = json.loads(planning_path.read_text(encoding='utf-8-sig'))
        expected = {key: value for key, value in identity.items() if key not in {'REDACTED_353', 'expression_plan_sha256'}}
        expected['packaging_component'] = 'expression'
        if planning_record.get('work_identity') != expected:
            continue
        try:
            planned = json.loads(planning_record['response_text'])
            sound = json.loads(sound_record['response_text'])
        except (KeyError, TypeError, ValueError):
            continue
        if hashlib.sha256(json.dumps(planned, ensure_ascii=False, sort_keys=True).encode()).hexdigest() != identity['expression_plan_sha256']:
            continue
        planning_request = consumed_response_request(planning_record)
        sound_request = consumed_response_request(sound_record)
        if planning_request is None or sound_request is None:
            continue
        sound_input = recorded_packaging_payload(sound_request)
        if sound_input is None or sound_input.get('expression_plan') != planned:
            continue
        Draft202012Validator(planning_request['schema']).validate(planned)
        Draft202012Validator(sound_request['schema']).validate(sound)
        merged = copy.deepcopy(planned)
        for index, fields in sound['sound_bindings'].items():
            merged['slot_packaging'][slot]['events'][int(index)].update(fields)
        if merged.get('slot_packaging', {}).get(slot) != decision:
            continue
        return [{'decision_stage': stage, 'production_consumer': consumer, 'source_response': str(source), 'original_decision_input': record['work_identity'], 'original_prompt': request['prompt'], 'output_schema': request['schema'], 'original_images': request.get('images', []), 'decision_target': answer, 'decision_scope_slots': [slot], 'supervision_modality': training_supervision_modality(request.get('images', []))} for stage, consumer, source, record, request, answer in (('content_package_expression_planning', 'scripts.aheng_editing_model.sound_binding_task', planning_path, planning_record, planning_request, planned), ('content_package_sound_binding', 'scripts.aheng_editing_model.apply_packaging_sound_bindings', path, sound_record, sound_request, sound))]
    return None

def current_spoken_packaging_training_task(root: Path, slot: str, plan: dict, accepted_plans: dict[str, dict] | None=None) -> dict | list[dict] | None:
    decision = plan.get('packaging', {}).get('performance', {}).get('decision')
    if not isinstance(decision, dict) or not decision or decision.get('missing_resources'):
        return None
    component_tasks = current_component_packaging_training_tasks(root, slot, decision)
    if component_tasks:
        return component_tasks
    known_plans = accepted_plans if accepted_plans is not None else {slot: plan}
    for path in sorted((root / 'REDACTED_335').glob('REDACTED_354')):
        record = json.loads(path.read_text(encoding='utf-8-sig'))
        if record.get('work_identity', {}).get('kind') != 'semantic_visual_matching':
            continue
        try:
            answer = json.loads(record.get('response_text', ''))
        except (TypeError, ValueError):
            continue
        packaging = answer.get('slot_packaging', {}) if isinstance(answer, dict) else {}
        if not isinstance(packaging, dict) or packaging.get(slot) != decision or any((not isinstance(value, dict) or value.get('missing_resources') or value != known_plans.get(member, {}).get('packaging', {}).get('performance', {}).get('decision') for member, value in packaging.items())):
            continue
        request = consumed_response_request(record)
        if request is None:
            continue
        combined = any((value for key, value in answer.items() if key != 'slot_packaging'))
        planning_only = record['work_identity'].get('packaging_component') == 'expression'
        return {'decision_stage': 'content_package_expression_planning' if planning_only else 'content_package_visual_matching' if combined else 'content_package_packaging', 'production_consumer': 'scripts.semantic_visual_selection.author' if combined else 'scripts.aheng_editing_model.sound_binding_task' if planning_only else 'scripts.aheng_execution.compile_reiyo_expression', **({'supervised_output_fields': ['slot_packaging']} if combined else {}), 'source_response': str(path), 'original_decision_input': record['work_identity'], 'original_prompt': request['prompt'], 'output_schema': request['schema'], 'original_images': request.get('images', []), 'decision_target': answer, 'decision_scope_slots': list(packaging), 'supervision_modality': training_supervision_modality(request.get('images', []))}
    return None

def current_spoken_visual_training_task(root: Path, accepted_plans: dict[str, dict]) -> dict | None:
    from scripts import aheng_execution as execution, semantic_visual_selection as semantic
    from scripts.visual_framing import fit_composition_translation
    checkpoint_path = root / 'REDACTED_355'
    if not accepted_plans or not checkpoint_path.is_file():
        return None
    checkpoint = json.loads(checkpoint_path.read_text(encoding='utf-8-sig'))
    matching = checkpoint.get('semantic_matching', {})
    answer = matching.get('raw_result', {})
    slots = checkpoint.get('slots', [])
    if not answer.get('paragraph_matches') or not slots or (not set(slots) <= set(accepted_plans)) or checkpoint.get('workflow_rejection') or checkpoint.get('pending_arrangement_input') or matching.get('physical_failure') or (not matching.get('compiled_input_identity')):
        return None
    paired = checkpoint.get('arrangement_input', {})
    witness = paired.get('physical_feasibility', {})
    if witness.get('proof') != 'compiled_visible_timeline':
        return None
    for path in sorted((root / 'REDACTED_335').glob('REDACTED_354')):
        record = json.loads(path.read_text(encoding='utf-8-sig'))
        if record.get('work_identity', {}).get('kind') != 'semantic_visual_matching':
            continue
        try:
            if json.loads(record.get('response_text', '')) != answer:
                continue
            request = consumed_response_request(record)
            if request is None:
                continue
            if json.loads(request['prompt']) != matching['request_input']:
                continue
            schema = copy.deepcopy(request['schema'])
            schema.setdefault('REDACTED_356', {})['composition'] = execution.visual_composition_contract()
            expanded = semantic.expand_response(answer, matching['request_input'], {'output_contract': schema})
            captured = semantic._capture_semantics(execution, expanded, matching['request_input'], matching['option_to_picture'], paired['binding_options'], paired['visual_options'], paired['source_identities'], frame_version=checkpoint['semantic_request']['frame_decode_version'], known_context=semantic._unpack_semantics(matching['retained_semantics']))
            if captured != semantic._unpack_semantics(matching['resolved_semantics']):
                continue
            physical = execution._materialize_bound_framing(witness, checkpoint['result']['slot_visual_decisions'], paired['binding_options'])
            if physical != witness['slots']:
                continue
            for slot in slots:
                plan = accepted_plans[slot]
                rows, spans = (physical[slot], plan['visual_program']['spans'])
                if not rows or len(rows) != len(spans):
                    raise ValueError('REDACTED_357')
                for row, span in zip(rows, spans):
                    if any((row[key] != span[key] for key in ('visual_candidate_id', 'visual_support_id', 'timeline_start_us', 'timeline_end_us', 'source_start_us', 'source_end_us'))) or (root / row['source_id']).resolve() != Path(span['source_path']).resolve() or execution._visible_source_time_mapping(row) != span['source_timeline_mapping']:
                        raise ValueError('REDACTED_358')
                    if isinstance(row.get('composition'), dict):
                        crop = fit_composition_translation(row['composition'], span['source_dimensions'])
                        if any((span['clip_settings'].get(key) != crop[field] for key, field in (('scale_x', 'scale'), ('scale_y', 'scale'), ('transform_x', 'transform_x'), ('transform_y', 'transform_y')))) or any((span['framing'].get(key) != crop[key] for key in ('subject', 'face_policy'))):
                            raise ValueError('REDACTED_359')
                if expanded.get('slot_packaging', {}).get(slot) != plan.get('packaging', {}).get('performance', {}).get('decision'):
                    raise ValueError('REDACTED_360')
        except (KeyError, TypeError, ValueError, execution.StageContractError):
            continue
        return {'decision_stage': 'content_package_visual_matching', 'production_consumer': 'scripts.semantic_visual_selection.author', 'source_response': str(path), 'source_execution_checkpoint': str(checkpoint_path), 'original_decision_input': record['work_identity'], 'original_prompt': request['prompt'], 'output_schema': request['schema'], 'original_images': request.get('images', []), 'decision_target': answer, 'decision_scope_slots': list(slots), 'supervision_modality': training_supervision_modality(request.get('images', []))}
    return None

def current_visual_training_task(root: Path, slot: str, plan: dict, story: dict) -> dict | None:
    decision = story.get('music_authoring_decision')
    copy_path = root / f'REDACTED_361{slot}_copy.json'
    if not decision or not copy_path.is_file():
        return None
    document = json.loads(copy_path.read_text(encoding='utf-8-sig'))
    for consumer, stage, producer in ((plan, 'copy', document), (document, 'direction', story)):
        projections = [row.get('projection') for row in consumer.get('REDACTED_362', {}).get('inputs', []) if row.get('consumes') == stage]
        if len(projections) != 1 or not isinstance(projections[0], dict) or (not projections[0]) or any((producer.get(key) != value for key, value in projections[0].items())):
            return None
    for path in sorted((root / 'REDACTED_335').glob(f'REDACTED_363{slot}REDACTED_364')):
        record = json.loads(path.read_text(encoding='utf-8-sig'))
        work = record.get('work_identity', {})
        if work.get('direction_task_id') != story.get('direction_task_id') or work.get('slot') != slot:
            continue
        resolved = recorded_visual_answer(record)
        if resolved is None:
            continue
        answer, applied = resolved
        if any((decision.get(key) != value for key, value in applied.items())):
            continue
        request = consumed_response_request(record)
        if request is None:
            continue
        return {'decision_stage': 'content_package_visual_direction', 'production_consumer': 'scripts.aheng_music_led.author_music_artifacts', 'source_response': str(path), 'original_decision_input': work, 'original_prompt': request['prompt'], 'output_schema': request['schema'], 'original_images': request.get('images', []), 'decision_target': answer, 'supervision_modality': training_supervision_modality(request.get('images', []))}
    return None

def current_goal_training_task(root: Path, slot: str, consumer_task: dict | None) -> dict | None:
    if not consumer_task:
        return None
    work = consumer_task['original_decision_input']
    packaging_goal = consumer_task.get('decision_stage') == 'content_package_packaging'
    context = work.get('goal_reference_selection', {}).get(slot) or work.get('editing_evidence', {}) or (work if packaging_goal else {})
    goal = context.get('creative_goal')
    if not goal:
        return None
    paths = (root / 'REDACTED_333').glob(f'{slot}REDACTED_365') if packaging_goal else (root / 'REDACTED_335').glob(f'REDACTED_366{slot}REDACTED_364')
    for path in sorted(paths):
        record = json.loads(path.read_text(encoding='utf-8-sig'))
        if packaging_goal:
            original = record.get('work_identity', {})
            sent = original.get('input', {})
            if original.get('kind') != 'goal_and_complete_reference_selection' or work.get('slot') != slot or Path(work.get('package_root', '')).resolve() != root.resolve() or (sent.get('current_content') != {'slot': slot, 'script': [{'node': index, **row} for index, row in enumerate(work.get('nodes', []))], 'visual_evidence': work.get('visual_evidence')}) or (sent.get('requirement', {}).get('user_requirements') != work.get('user_requirements')) or (sent.get('requirement', {}).get('editing_instruction') != work.get('editing_instruction')) or (sent.get('work_type') != work.get('work_type')):
                continue
        request = consumed_response_request(record)
        if request is None:
            continue
        try:
            answer = json.loads(record.get('response_text', ''))
        except (TypeError, ValueError):
            continue
        if not isinstance(answer, dict):
            continue
        selected_goal = {key: value for key, value in answer.items() if key not in {'candidate_ids', 'action_candidate_ids'}}
        if selected_goal != goal:
            continue
        scope = context.get('material_observation_scope')
        if scope is not None and any((list(dict.fromkeys(answer.get(key, []))) != scope.get(key) for key in ('candidate_ids', 'action_candidate_ids'))):
            continue
        concrete_fields = [key for key in ('candidate_ids', 'action_candidate_ids', 'main_reference_id', 'technique_reference_ids') if key in answer]
        if not concrete_fields:
            continue
        return {'decision_stage': 'content_package_goal_selection', 'production_consumer': 'scripts.aheng_editing_model.select_goal_context', 'source_response': str(path), 'downstream_source_response': consumer_task['source_response'], 'original_decision_input': record['work_identity'], 'original_prompt': request['prompt'], 'output_schema': request['schema'], 'original_images': request.get('images', []), 'decision_target': answer, 'supervised_output_fields': concrete_fields, 'supervision_modality': training_supervision_modality(request.get('images', []))}
    return None

def current_show_training_task(run: Path, compiled: dict, editorial: dict, source_input: dict, records: list[tuple[Path, dict]]) -> dict | None:
    input_identity = hashlib.sha256(json.dumps(source_input, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    if compiled.get('input_identity') != input_identity or not editorial.get('clips') or [clip.get('editorial') for clip in compiled.get('clips', [])] != editorial['clips']:
        return None
    for clip in compiled['clips']:
        if any((clip.get('subtitle_style', {}).get(key) != value for key, value in editorial.get('subtitle_style', {}).items())):
            return None
    for path, record in records:
        if record.get('work_identity', {}).get('input') != input_identity:
            continue
        try:
            answer = json.loads(record.get('response_text', ''))
        except (TypeError, ValueError):
            continue
        request = consumed_response_request(record)
        if answer != editorial or request is None:
            continue
        return {'decision_stage': 'show_editorial', 'production_consumer': 'scripts.aheng_show_highlights.analyze', 'source_response': str(path), 'original_decision_input': record['work_identity'], 'original_prompt': request['prompt'], 'output_schema': request['schema'], 'original_images': request.get('images', []), 'decision_target': answer, 'supervision_modality': training_supervision_modality(request.get('images', []))}
    return None

def production_decision_messages(task: dict) -> tuple[list[dict], dict]:
    from scripts.aheng_editing_model import model_packaging_request
    from scripts.semantic_visual_selection import compact_response_schema
    prompt = task['original_prompt']
    projection = {'method': 'original_request', 'historical_request_preserved': True}
    try:
        payload = json.loads(prompt)
    except (TypeError, ValueError):
        payload = None
    if isinstance(payload, dict):
        projected = model_packaging_request(payload)
        if projected != payload:
            prompt = json.dumps(projected, ensure_ascii=False, separators=(',', ':'))
            projection['method'] = 'lossless_packaging_shared_fields_v1'
    schema = compact_response_schema(task['output_schema'])
    if schema != task['output_schema']:
        projection['output_schema_presentation'] = 'identical_fields_shared_by_json_schema_ref'
    images = task.get('original_images', [])
    if images:
        for image in images:
            path = Path(image['path']) if isinstance(image, dict) and image.get('path') else None
            stat = path.stat() if path is not None and path.is_file() else None
            if stat is None or stat.st_size != image.get('bytes') or stat.st_mtime_ns != image.get('modified_ns'):
                raise ValueError(f'REDACTED_367{path}')
        projection['media'] = 'original_images_in_sent_order_identity_verified'
        return ([{'role': 'system', 'content': 'REDACTED_368'}, {'role': 'user', 'content': [*[{'type': 'image', 'image': image['path']} for image in images], {'type': 'text', 'text': prompt + 'REDACTED_369' + json.dumps(schema, ensure_ascii=False, separators=(',', ':'))}]}], projection)
    messages = [{'role': 'system', 'content': 'REDACTED_370'}, {'role': 'user', 'content': prompt + 'REDACTED_369' + json.dumps(schema, ensure_ascii=False, separators=(',', ':'))}]
    return (messages, projection)

def production_training_messages(task: dict) -> tuple[list[dict], dict]:
    messages, projection = production_decision_messages(task)
    return ([*messages, {'role': 'assistant', 'content': json.dumps(task['decision_target'], ensure_ascii=False, separators=(',', ':'))}], projection)

def _packaging_work_training_row(original, slot):
    row = copy.deepcopy(original)
    row['slot'] = slot
    row['decision_scope_slots'] = [slot]
    rendered = original.get('rendered_outputs_by_slot', {}).get(slot)
    if rendered is not None:
        row['rendered_output'] = copy.deepcopy(rendered)
        row['rendered_outputs_by_slot'] = {slot: copy.deepcopy(rendered)}
    elif original.get('slot') != slot:
        raise ValueError('REDACTED_371' + slot)
    if original.get('slot') != slot:
        for key in ('actual_edit', 'source_plan', 'user_correction', 'work_type'):
            row.pop(key, None)
    if slot in original.get('work_types_by_slot', {}):
        kind = copy.deepcopy(original['work_types_by_slot'][slot])
        row['work_types_by_slot'] = {slot: kind}
        row['work_type'] = kind
    return row

def independent_packaging_training_rows(rows: list[dict]) -> list[dict]:
    from scripts.aheng_editing_model import independent_packaging_tasks, model_packaging_request
    result = []
    for original in rows:
        task = original.get('stage_training_task', {})
        try:
            request = json.loads(task.get('original_prompt', ''))
        except (TypeError, ValueError):
            result.append(original)
            continue
        answer = task.get('decision_target', {})
        children = independent_packaging_tasks(request, task['output_schema']) if isinstance(request, dict) and (not any((value for key, value in answer.items() if key != 'slot_packaging'))) else []
        if not children:
            result.append(original)
            continue
        if set(answer.get('slot_packaging', {})) != {child['slot'] for child in children}:
            raise ValueError('REDACTED_372')
        for child in children:
            slot = child['slot']
            target = copy.deepcopy(answer)
            target['slot_packaging'] = {slot: target['slot_packaging'][slot]}
            row = _packaging_work_training_row(original, slot)
            row['sample_id'] += 'REDACTED_373' + slot
            row['parent_stage_training_task'] = copy.deepcopy(task)
            row['stage_training_task'] = {**copy.deepcopy(task), 'original_prompt': json.dumps(model_packaging_request(child['model_input']), ensure_ascii=False, separators=(',', ':')), 'output_schema': child['output_schema'], 'decision_target': target, 'decision_scope_slots': [slot]}
            row['decision_scope_slots'] = [slot]
            row['messages'], projection = production_training_messages(row['stage_training_task'])
            row['input_projection'] = {**projection, 'task_boundary': 'independent_packaging_slot_v1', 'parent_sample_id': original['sample_id'], 'historical_request': 'parent_stage_training_task'}
            result.append(row)
    return result

def component_packaging_training_rows(rows: list[dict], *, sound_event_windows=True) -> list[dict]:
    from scripts.aheng_editing_model import component_packaging_tasks, expression_planning_task, sound_binding_task, apply_packaging_sound_bindings, model_packaging_request, PACKAGING_SOUND_FIELDS
    result = []
    for original in rows:
        task = original.get('stage_training_task', {})
        if task.get('production_consumer') != 'scripts.aheng_execution.compile_reiyo_expression' or task.get('supervised_output_fields'):
            result.append(original)
            continue
        request = json.loads(task['original_prompt'])
        answer = task['decision_target']
        children = component_packaging_tasks(request, task['output_schema'])
        if not children or any((value for key, value in answer.items() if key != 'slot_packaging')):
            result.append(original)
            continue
        if set(answer.get('slot_packaging', {})) != {child['slot'] for child in children}:
            raise ValueError('REDACTED_374')
        for child in children:
            slot = child['slot']
            full = copy.deepcopy(answer)
            full['slot_packaging'] = {slot: full['slot_packaging'][slot]}
            planned = copy.deepcopy(full)
            sound = {'sound_bindings': {}}
            for index, event in enumerate(planned['slot_packaging'][slot].get('events', [])):
                fields = {key: event.pop(key) for key in PACKAGING_SOUND_FIELDS if key in event}
                if fields:
                    sound['sound_bindings'][str(index)] = fields
            planning = expression_planning_task(child)
            binding = sound_binding_task(child, planned, event_windows=sound_event_windows)
            if apply_packaging_sound_bindings(child, planned, sound) != full:
                raise ValueError('REDACTED_375')
            phases = [(planning, planned)]
            if sound['sound_bindings']:
                phases.append((binding, sound))
            for phase, target in phases:
                row = _packaging_work_training_row(original, slot)
                row['sample_id'] += ':' + phase['decision_stage'] + ':' + slot
                row['parent_stage_training_task'] = copy.deepcopy(task)
                row['decision_stage'] = phase['decision_stage']
                row['decision_scope_slots'] = [slot]
                row['stage_training_task'] = {**copy.deepcopy(task), 'decision_stage': phase['decision_stage'], 'production_consumer': phase['production_consumer'], 'original_prompt': json.dumps(model_packaging_request(phase['model_input']), ensure_ascii=False, separators=(',', ':')), 'output_schema': phase['output_schema'], 'decision_target': target, 'decision_scope_slots': [slot]}
                row['messages'], projection = production_training_messages(row['stage_training_task'])
                row['input_projection'] = {**projection, 'task_boundary': 'packaging_components_v1', 'parent_sample_id': original['sample_id'], 'historical_request': 'parent_stage_training_task'}
                result.append(row)
    return result

def production_training_registration(state: dict, package: Path) -> dict:
    from scripts.content_package_gate import GateError, _registered_package
    requested = Path(package).expanduser()

    def matches(record):
        return record.get('name') == requested.name or (requested.is_absolute() and record.get('root') and (Path(record['root']).resolve() == requested.resolve()))
    live = [row for row in [state.get('active'), *state.get('suspended_packages', [])] if isinstance(row, dict) and matches(row)]
    if live:
        return _registered_package(state, package)
    archived = [row['registration_snapshot'] for row in state.get('package_archive_index', []) if row.get('archive_kind') == 'completed_in_place' and isinstance(row.get('registration_snapshot'), dict) and matches(row['registration_snapshot'])]
    if len(archived) != 1:
        raise GateError(f'REDACTED_376{package}')
    return archived[0]

def read_recorded_native_draft(path: Path) -> tuple[dict, dict]:
    from scripts.jianying.project_control import decode_native_document
    raw = path.read_bytes()
    document = decode_native_document(raw)
    if not isinstance(document.get('tracks'), list) or not isinstance(document.get('materials'), dict):
        raise ValueError(f'REDACTED_377{path}')
    return (document, {'path': str(path.resolve()), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})

def recorded_native_timeline(document: dict) -> dict:
    materials = {item['id']: (kind, item) for kind, items in document['materials'].items() if isinstance(items, list) for item in items if isinstance(item, dict) and item.get('id')}
    events = []
    for track_index, track in enumerate(document['tracks']):
        for segment in track.get('segments', []):
            kind, material = materials.get(segment.get('material_id'), ('', {}))
            event = {'track_index': track_index, 'track_type': track.get('type'), 'segment_id': segment.get('id'), 'material_id': segment.get('material_id'), 'material_kind': kind, 'source_path': material.get('path'), 'extra_material_refs': segment.get('extra_material_refs', [])}
            for field in ('source_timerange', 'target_timerange'):
                timerange = segment.get(field)
                if isinstance(timerange, dict):
                    event[field] = {'start': int(timerange.get('start', 0)), 'duration': int(timerange.get('duration', 0))}
            if kind == 'texts':
                content = material.get('content', '')
                if content:
                    event['text'] = json.loads(content).get('text', '')
            events.append(event)
    return {'draft_id': document.get('id'), 'duration_us': document.get('duration'), 'canvas_config': document.get('canvas_config'), 'events': events, 'tracks': document['tracks'], 'materials': document['materials']}

def native_edit_differences(before, after):
    if not before.get('draft_id') or before['draft_id'] != after.get('draft_id'):
        raise ValueError('REDACTED_378')

    def collect(timeline):
        materials = {m['id']: m for items in timeline['materials'].values() if isinstance(items, list) for m in items if isinstance(m, dict) and m.get('id')}
        result = {}
        for ti, track in enumerate(timeline['tracks']):
            segments = track.get('segments', [])
            for i, seg in enumerate(segments):
                sid = seg.get('id')
                if not sid or sid in result:
                    raise ValueError('REDACTED_379')
                mat = materials.get(seg.get('material_id'), {})
                view = {'track_type': track.get('type'), 'track_index': ti}
                for k in ('source_timerange', 'target_timerange'):
                    if seg.get(k) is not None:
                        view[k] = {'start': seg[k].get('start', 0), 'duration': seg[k].get('duration', 0)}
                for k in ('speed', 'volume', 'visible', 'clip', 'uniform_scale', 'common_keyframes', 'keyframe_refs', 'material_id', 'extra_material_refs', 'render_index', 'reverse'):
                    if k in seg:
                        view[k] = seg[k]
                for k in ('path', 'font_path', 'font_size', 'font_id', 'text_color', 'effect_id', 'resource_id', 'background_color', 'alignment', 'letter_spacing', 'line_spacing', 'style_name'):
                    if k in mat:
                        view['REDACTED_380' + k] = mat[k]
                if track.get('type') == 'text' and mat.get('content'):
                    content = json.loads(mat['content'])
                    for k in ('text', 'styles'):
                        if k in content:
                            view['REDACTED_380' + k] = content[k]
                for ref in seg.get('extra_material_refs', []):
                    extra = materials.get(ref, {})
                    for k in ('speed', 'curve_speed', 'animations', 'effects', 'volume', 'fade_in_duration', 'fade_out_duration'):
                        if k in extra:
                            view['REDACTED_381' + ref + '.' + k] = extra[k]
                result[sid] = (view, [segments[j].get('id') for j in (i - 1, i + 1) if 0 <= j < len(segments)])
        return result

    def equivalent(x, y):
        if type(x) in (float, int) and type(y) in (float, int):
            return abs(x - y) <= 1e-10
        if isinstance(x, dict) and isinstance(y, dict):
            return x.keys() == y.keys() and all((equivalent(v, y[k]) for k, v in x.items()))
        if isinstance(x, list) and isinstance(y, list):
            return len(x) == len(y) and all((equivalent(i, j) for i, j in zip(x, y)))
        return type(x) is type(y) and x == y

    def changed(a, b, prefix=''):
        for field in sorted(a.keys() | b.keys()):
            path = prefix + field
            if field in a and field in b:
                if equivalent(a[field], b[field]):
                    continue
                if isinstance(a[field], dict) and isinstance(b[field], dict):
                    yield from changed(a[field], b[field], path + '.')
                    continue
            yield {'field': path, 'paired': field in a and field in b, **({'before': a[field]} if field in a else {}), **({'after': b[field]} if field in b else {})}
    old, new = (collect(before), collect(after))
    delta = []
    for sid in dict.fromkeys([*old, *new]):
        a, left = old.get(sid, ({}, []))
        b, right = new.get(sid, ({}, []))
        fields = list(changed(a, b))
        if fields:
            delta.append({'segment_id': sid, 'change': 'added' if not a else 'removed' if not b else 'modified', 'before_neighbors': left, 'after_neighbors': right, 'before_window': a.get('target_timerange'), 'after_window': b.get('target_timerange'), 'fields': fields})
    return delta

def recorded_native_draft_correction(state: dict, package: Path, slot: str, transaction: Path, feedback_source: str, feedback_quote: str) -> dict:
    record = production_training_registration(state, package)
    root = Path(record['root'])
    project = record.get('evidence', {}).get('jianying_projects', {}).get(slot)
    if not project or not feedback_source.strip() or (not feedback_quote.strip()):
        raise ValueError('REDACTED_382')
    manifest_path = transaction / 'manifest.json'
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    current_path = Path(project['path']) / 'draft_content.json'
    registered_transaction = Path(project.get('transaction', {}).get('path', ''))
    registered_snapshot = registered_transaction / 'manifest.json'
    registered_manifest = json.loads(registered_snapshot.read_text(encoding='utf-8-sig')) if registered_snapshot.is_file() else {}
    direct_parent = registered_manifest.get('status') == 'committed' and registered_manifest.get('draft_dir') == manifest.get('draft_dir') and bool(manifest.get('after_tree')) and (registered_manifest.get('before_tree') == manifest['after_tree'])
    if manifest.get('status') != 'committed' or Path(manifest['draft_dir']).resolve() != current_path.parent.resolve() or (transaction.resolve() != registered_transaction.resolve() and (not direct_parent)):
        raise ValueError('REDACTED_383')
    before_path = transaction / 'REDACTED_384'
    before, before_identity = read_recorded_native_draft(before_path)
    after, after_identity = read_recorded_native_draft(current_path)
    expected_before = manifest.get('before', {}).get('draft_content.json', {})
    if before_identity['bytes'] != expected_before.get('size'):
        raise ValueError('REDACTED_385')
    if not project.get('draft_id') or not before.get('id') == after.get('id') == project['draft_id']:
        raise ValueError('REDACTED_386')
    before_timeline, after_timeline = map(recorded_native_timeline, (before, after))
    if before_timeline == after_timeline:
        raise ValueError('REDACTED_387')
    media = []
    resource_kinds = {}
    for timeline in (before_timeline, after_timeline):
        for event in timeline['events']:
            if event.get('source_path'):
                resource_kinds.setdefault(event['source_path'], set()).add(event['material_kind'])
    for raw in sorted({event['source_path'] for timeline in (before_timeline, after_timeline) for event in timeline['events'] if event.get('source_path')}):
        source = Path(raw)
        item = {'path': raw, 'exists': source.is_file()}
        if item['exists']:
            info = source.stat()
            item.update(bytes=info.st_size, modified_ns=info.st_mtime_ns)
        elif resource_kinds[raw] <= {'stickers', 'video_effects', 'text_templates'} and (source / 'config.json').is_file():
            config = source / 'config.json'
            info = config.stat()
            item.update(exists=True, resource_manifest={'path': str(config), 'bytes': info.st_size, 'modified_ns': info.st_mtime_ns, 'sha256': hashlib.sha256(config.read_bytes()).hexdigest()})
        media.append(item)
    return {'sample_id': hashlib.sha256(json.dumps([str(root.resolve()).casefold(), slot, before_identity['sha256'], after_identity['sha256']], ensure_ascii=False).encode()).hexdigest(), 'sample_kind': 'REDACTED_388', 'observed_field_changes': native_edit_differences(before_timeline, after_timeline), 'package_id': str(root.resolve()).casefold(), 'slot': slot, 'editing_family': 'goal_directed', 'work_type': {'type': 'REDACTED_327'}, 'REDACTED_329': {'source': feedback_source, 'user_quote': feedback_quote}, 'source_transaction': {'path': str(transaction.resolve()), 'manifest_sha256': hashlib.sha256(manifest_bytes).hexdigest()}, 'before_draft': before_identity, 'after_draft': after_identity, 'before_edit': before_timeline, 'observed_after_edit': after_timeline, 'referenced_media': media, 'status': 'pending_render_or_content_acceptance', 'missing_for_supervision': ['accepted_correction_render', 'matching_consumed_stage_request_and_answer', *(['referenced_media_missing'] if any((not item['exists'] for item in media)) else [])], 'actual_listening': False, 'native_playback_verified': False}

def approved_sound_training_example(state: dict, package: Path, review_path: Path) -> dict:
    review = json.loads(review_path.read_text(encoding='utf-8-sig'))
    record = production_training_registration(state, package)
    root, slot = (Path(record['root']), review['slot'])
    project = record['evidence']['jianying_projects'][slot]
    if review['operation_id'] != record['current_operation']['operation_id'] or Path(review['transaction']).resolve() != Path(project['transaction']['path']).resolve() or (not review.get('user_quote')) or (review.get('audio_auditioned') is not True) or (review.get('whole_clip_accepted') is not False):
        raise ValueError('REDACTED_389')
    video = Path(review['video'])
    if video.stat().st_size != review['bytes'] or hashlib.sha256(video.read_bytes()).hexdigest() != review['sha256']:
        raise ValueError('REDACTED_390')
    plan = json.loads((root / 'REDACTED_391' / (slot + 'REDACTED_322')).read_text(encoding='utf-8-sig'))
    receipt = plan['packaging']['REDACTED_348']
    response_path = Path(receipt['REDACTED_349'])
    response = json.loads(response_path.read_text(encoding='utf-8-sig'))
    request = consumed_response_request(response)
    if request is None:
        raise ValueError('REDACTED_392')
    answer = json.loads(response['response_text'])
    draft, draft_identity = read_recorded_native_draft(Path(project['path']) / 'draft_content.json')
    if draft.get('id') != project['draft_id']:
        raise ValueError('REDACTED_393')
    materials = {x['id']: x for x in draft['materials']['audios']}
    segments = {s['id']: s for t in draft['tracks'] if t.get('type') == 'audio' for s in t.get('segments', [])}
    start, end = (review['timeline_start_us'], review['timeline_end_us'])
    scopes, actual_sounds = ([], [])
    for segment_id in review['sound_segment_ids']:
        segment = segments[segment_id]
        time = segment['target_timerange']
        if not start <= time.get('start', 0) < time.get('start', 0) + time['duration'] <= end:
            raise ValueError('REDACTED_394')
        path = Path(materials[segment['material_id']]['path']).resolve()
        matches = []
        for sfx in plan['packaging'].get('sfx', []):
            cue = sfx.get('selection', {}).get('model_cue', {})
            landmark = cue.get('observed_action_landmark') or cue.get('observed_visual_sample', {})
            if Path(sfx['path']).resolve() == path and abs(landmark.get('timeline_us', -1000000) - time.get('start', 0)) <= 100000 and (abs(sfx['source_start_us'] - segment.get('source_timerange', {}).get('start', 0)) <= 100000) and (abs(sfx['duration_us'] - time['duration']) <= 100000) and (abs(sfx['volume'] - segment.get('volume', 1.0)) < 1e-06):
                matches.append((sfx, cue))
        if len(matches) != 1:
            raise ValueError('REDACTED_395' + segment_id)
        sfx, cue = matches[0]
        bindings = [(i, j, raw) for i, decision in enumerate(answer['decisions']) if decision['node'] == sfx['node'] for j, raw in enumerate(decision.get('editing_material_bindings', [])) if raw.get('material_id', '').startswith('REDACTED_172') and recorded_fields_retained(raw, cue)]
        if len(bindings) != 1:
            raise ValueError('REDACTED_396')
        i, j, raw = bindings[0]
        scopes.append(f'/decisions/{i}/editing_material_bindings/{j}')
        actual_sounds.append({'segment_id': segment_id, 'path': str(path), 'target_timerange': time, 'source_timerange': segment.get('source_timerange'), 'volume': segment.get('volume', 1.0), 'model_decision_path': scopes[-1]})
    if not scopes or len(scopes) != len(set(scopes)):
        raise ValueError('REDACTED_397')
    task = {'decision_stage': 'content_package_packaging', 'production_consumer': 'scripts.aheng_editing_model.decide_content_package_editing', 'source_response': str(response_path), 'original_decision_input': response['work_identity'], 'original_prompt': request['prompt'], 'output_schema': request['schema'], 'original_images': request.get('images', []), 'decision_target': answer, 'supervised_output_fields': scopes, 'supervision_modality': training_supervision_modality(request.get('images', []))}
    messages, projection = production_training_messages(task)
    return {'sample_id': hashlib.sha256(review_path.read_bytes()).hexdigest() + 'REDACTED_398', 'sample_kind': 'REDACTED_399', 'package_id': str(root.resolve()).casefold(), 'slot': slot, 'editing_family': 'goal_directed', 'status': 'accepted_rendered_edit', 'decision_stage': task['decision_stage'], 'stage_training_task': task, 'decision_scope_slots': [slot], 'work_type': {'type': 'specified_work'}, 'REDACTED_329': review, 'after_draft': draft_identity, 'actual_sounds': actual_sounds, 'input_projection': projection, 'messages': messages, 'supervision_modality': task['supervision_modality']}

def frozen_packaging_training_examples(state: dict, corpus: Path) -> list[dict]:
    from jsonschema import Draft202012Validator
    raw = corpus.read_bytes()
    origin = {'path': str(corpus.resolve()), 'sha256': hashlib.sha256(raw).hexdigest()}
    result = []
    for line in raw.decode('utf-8-sig').splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        task = row['stage_training_task']
        if row.get('status') != 'accepted_rendered_edit' or row.get('decision_stage') != 'content_package_packaging' or task.get('decision_stage') != row['decision_stage'] or task.get('original_images') or (task.get('supervision_modality') != 'text_conditioned_decision_only'):
            raise ValueError('REDACTED_400')
        messages, _ = production_training_messages(task)
        if row.get('messages') != messages:
            raise ValueError('REDACTED_401' + row['sample_id'])
        answer = task['decision_target']
        Draft202012Validator(task['output_schema']).validate(answer)
        packaging = row['actual_edit']['packaging']
        if task['production_consumer'] == 'scripts.aheng_editing_model.decide_content_package_editing':
            receipt = packaging.get('REDACTED_348', {})
            consumed = all((recorded_fields_retained(answer.get(key), receipt.get(key)) for key in ('decisions', 'bgm_id', 'ordinary_captions')))
        elif task['production_consumer'] == 'scripts.aheng_execution.compile_reiyo_expression':
            consumed = not any((value for key, value in answer.items() if key != 'slot_packaging')) and answer.get('slot_packaging', {}).get(row['slot']) == packaging.get('performance', {}).get('decision')
        else:
            consumed = False
        if not consumed:
            raise ValueError('REDACTED_402' + row['sample_id'])
        record = production_training_registration(state, Path(row['package_id']))
        evidence = record.get('evidence', {})
        if not evidence.get('user_acceptance'):
            raise ValueError('REDACTED_403' + row['package_id'])
        for slot in row.get('decision_scope_slots', [row['slot']]):
            if record.get('stage') not in {'user_accepted', 'cloud_verified', 'archived'} and slot not in evidence.get('protected_accepted_slots', []):
                raise ValueError('REDACTED_404' + slot)
            rendered = row.get('rendered_outputs_by_slot', {}).get(slot)
            if rendered is None and slot == row['slot']:
                rendered = row.get('rendered_output')
            registered = next((item for item in evidence.get('exports', {}).values() if rendered and all((item.get(key) == rendered.get(key) for key in ('path', 'bytes', 'modified_ns', 'jianying_project')))), None)
            if registered is None:
                raise ValueError('REDACTED_405' + slot)
            stored = next((item for item in evidence.get('completed_video_library', []) if item.get('source') == rendered['path'] and all((item.get(key) == rendered.get(key) for key in ('bytes', 'modified_ns')))), None)
            path = Path(stored['path']) if stored else None
            stat = path.stat() if path is not None and path.is_file() else None
            if stat is None or stat.st_size != stored['bytes'] or stat.st_mtime_ns != stored['modified_ns']:
                raise ValueError('REDACTED_406' + slot)
        result.append({**row, 'frozen_corpus_source': origin})
    return result

def accepted_caption_position_pair(row, record, plan, rendered, task):
    if row.get('sample_kind') != 'REDACTED_388' or not rendered or (not task) or (task.get('production_consumer') != 'scripts.aheng_editing_model.decide_content_package_editing') or (row['package_id'] != str(Path(record['root']).resolve()).casefold()) or (row['slot'] != plan.get('package', {}).get('slot')):
        return None
    review = row.get('REDACTED_329', {})
    quote = review.get('user_quote', '')
    import re
    if not review.get('source') or not re.search('REDACTED_407', quote):
        return None
    ev = record.get('evidence', {})
    project = ev.get('jianying_projects', {}).get(row['slot'], {})
    acceptance = ev.get('user_acceptance', {})
    if not acceptance.get('quote') or not acceptance.get('source') or (not project.get('path')):
        return None
    txn = row['source_transaction']
    manifest = Path(txn['path']) / 'manifest.json'
    if not manifest.is_file() or hashlib.sha256(manifest.read_bytes()).hexdigest() != txn['manifest_sha256']:
        return None
    current = Path(project['path']) / 'draft_content.json'
    artifact = project.get('artifacts', {}).get('draft_content.json', {})
    if not current.is_file() or (current.stat().st_size, current.stat().st_mtime_ns) != (artifact.get('bytes'), artifact.get('modified_ns')):
        return None
    document, identity = read_recorded_native_draft(current)
    before, after = (row['before_edit'], row['observed_after_edit'])
    if not project.get('draft_id') or any((draft != project['draft_id'] for draft in (document.get('id'), before.get('draft_id'), after.get('draft_id')))):
        return None

    def captions(timeline):
        segments = [seg for track in timeline['tracks'] if track.get('type') == 'text' and track.get('name') == 'REDACTED_408' for seg in track['segments']]
        events = {e['segment_id']: e for e in timeline['events'] if e.get('track_type') == 'text'}
        return {s['id']: (events[s['id']], s.get('clip', {}).get('transform', {})) for s in segments}
    left, right, final = map(captions, (before, after, recorded_native_timeline(document)))
    anchors = {a['anchor_id']: a for a in plan['audio_program'].get('semantic_time_anchors', [])}
    target = copy.deepcopy(task['decision_target'])
    bindings = target.get('ordinary_captions', {}).get('phrase_bindings', [])
    changes = {}
    normalize = lambda text: re.sub('REDACTED_409', '', text)
    ordered = sorted(left, key=lambda key: left[key][0]['target_timerange']['start'])
    sequence = list(anchors.values())
    aligned = {}
    if len(sequence) == len(ordered) and len({left[k][0]['target_timerange']['start'] for k in ordered}) == len(ordered) and all((normalize(left[k][0].get('text', '')) == normalize(a['text']) and normalize(a['text']) for k, a in zip(ordered, sequence))):
        aligned = {a['anchor_id']: k for k, a in zip(ordered, sequence)}
    for i, binding in enumerate(bindings):
        anchor = anchors.get(binding.get('semantic_anchor_id'))
        if not anchor:
            continue
        matches = [aligned[anchor['anchor_id']]] if aligned else [sid for sid, (event, _) in left.items() if event['target_timerange']['start'] == anchor['timeline_start_us'] and normalize(event.get('text', '')) == normalize(anchor['text'])]
        if len(matches) != 1 or matches[0] not in right or matches[0] not in final:
            continue
        sid = matches[0]
        original, corrected, consumed = (left[sid], right[sid], final[sid])
        if any((original[0].get(k) != e[0].get(k) for e in (corrected, consumed) for k in ('text', 'target_timerange', 'source_timerange'))):
            continue
        for axis, sign in (('x', 1), ('y', -1)):
            key = 'center_' + axis
            if key not in binding or any((axis not in x[1] for x in (original, corrected, consumed))):
                continue
            old, new, actual = [(1 + sign * x[1][axis]) / 2 for x in (original, corrected, consumed)]
            if abs(binding[key] - old) > 1e-07 or abs(new - actual) > 1e-07 or abs(old - new) < 1e-07 or (not 0 <= new <= 1):
                continue
            pointer = f'/ordinary_captions/phrase_bindings/{i}/{key}'
            changes[pointer] = {'segment_id': sid, 'anchor_id': anchor['anchor_id'], 'before': binding[key], 'after': new}
            binding[key] = new
    if not changes:
        return None
    return {**task, 'decision_target': target, 'supervised_output_fields': list(changes), 'target_origin': 'accepted_native_position_correction', 'native_correction': {'sample_id': row['sample_id'], 'source_transaction': txn, 'accepted_draft': identity, 'acceptance': acceptance, 'review': review, 'field_pairs': changes}}

def production_editing_examples(packages: list[Path], state_path: Path, output: Path, show_runs: list[Path] | None=None, packaging_responses: list[tuple[Path, Path]] | None=None, edited_drafts: list[tuple[str, str, str]] | None=None, feedback_source: str='', feedback_quote: str='', frozen_corpora: list[Path] | None=None, sound_reviews: list[tuple[Path, Path]] | None=None) -> dict:
    from scripts.content_package_gate import GateError, current_registered_export

    def read(path):
        return json.loads(path.read_text(encoding='utf-8-sig'))
    state = read(state_path)
    responses_by_package = {}
    packages = list(packages)
    for package, response in packaging_responses or []:
        record = production_training_registration(state, package)
        root = Path(record['root'])
        responses_by_package.setdefault(str(root.resolve()).casefold(), []).append(response)
        if not any((str(item.resolve()).casefold() == str(root.resolve()).casefold() for item in packages)):
            packages.append(root)
    positive, visual_positive, feedback = ([], [], [])
    refreshed_groups = set()
    collected_stage_tasks = set()
    correction_count = 0
    for package, slot, transaction in edited_drafts or []:
        feedback.append(recorded_native_draft_correction(state, Path(package), slot, Path(transaction), feedback_source, feedback_quote))
        correction_count += 1
    native_feedback = {}
    previous_feedback = output / 'REDACTED_410'
    if previous_feedback.is_file() and packages:
        with previous_feedback.open(encoding='utf-8-sig') as src:
            for line in src:
                if 'REDACTED_388' in line:
                    prior = json.loads(line)
                    if prior.get('sample_kind') == 'REDACTED_388':
                        native_feedback[prior['sample_id']] = prior
    for correction in feedback:
        if correction.get('sample_kind') == 'REDACTED_388':
            native_feedback[correction['sample_id']] = correction
    for package in packages:
        record = production_training_registration(state, package)
        root = Path(record['root'])
        if not root.is_dir():
            raise FileNotFoundError(f'REDACTED_411{root}')
        group = str(root.resolve()).casefold()
        refreshed_groups.add(group)
        corrections = recorded_packaging_corrections(root, group, responses_by_package.get(group))
        feedback.extend(corrections)
        correction_count += len(corrections)
        plan_files = [(plan_path, read(plan_path)) for plan_path in sorted((root / 'REDACTED_391').glob('REDACTED_412'))]
        accepted_plans, accepted_exports = ({}, {})
        for _, plan in plan_files:
            member = plan.get('package', {}).get('slot')
            if member and (record.get('stage') in {'user_accepted', 'cloud_verified', 'archived'} or member in record.get('evidence', {}).get('protected_accepted_slots', [])) and record.get('evidence', {}).get('user_acceptance') and (not plan.get('workflow_rejection')):
                rendered = current_registered_export(record, member)
                if rendered:
                    accepted_plans[member], accepted_exports[member] = (plan, rendered)
        spoken_visual_task = current_spoken_visual_training_task(root, accepted_plans)
        for plan_path, plan in plan_files:
            slot = plan.get('package', {}).get('slot')
            if not slot:
                continue
            story_path = root / f'REDACTED_413{slot}_story.json'
            story = read(story_path) if story_path.is_file() else {}
            original_input = None
            decision = story.get('music_authoring_decision')
            for request_path in sorted((root / 'REDACTED_335').glob(f'REDACTED_363{slot}REDACTED_364')):
                request = read(request_path)
                work = request.get('work_identity', {})
                if work.get('direction_task_id') != story.get('direction_task_id'):
                    continue
                resolved = recorded_visual_answer(request)
                if resolved is None:
                    continue
                _, response = resolved
                if decision and response.get('visual_beats') and all((decision.get(k) == v for k, v in response.items())):
                    original_input = work
                    break
            if original_input is None:
                request_path = root / 'REDACTED_355'
                if request_path.is_file():
                    request = read(request_path)
                    semantic = request.get('semantic_request', {})
                    context = semantic.get('creator_editing_models_by_slot', {}).get(slot, {})
                    saved_script = semantic.get('final_spoken_text_by_slot', {}).get(slot)
                    plan_script = next((row.get('projection', {}).get('script') for row in plan.get('REDACTED_362', {}).get('inputs', []) if row.get('consumes') == 'copy'), None)
                    if context and saved_script and (saved_script == plan_script):
                        original_input = {'semantic_request': semantic}
            target = {key: plan[key] for key in ('visual_program', 'audio_program', 'nodes', 'packaging', 'captions', 'mix') if key in plan}
            sample = {'sample_id': hashlib.sha256(plan_path.read_bytes()).hexdigest(), 'package_id': group, 'slot': slot, 'editing_family': 'goal_directed', 'source_plan': str(plan_path), 'actual_edit': target, 'original_decision_input': original_input, 'work_type': recorded_work_type(original_input, slot), 'user_correction': plan.get('workflow_rejection'), 'current_requirement': record.get('current_requirement'), 'status': 'pending_render_or_content_acceptance'}
            task = current_packaging_training_task(plan) or current_spoken_packaging_training_task(root, slot, plan, accepted_plans)
            if isinstance(task, dict) and task.get('supervised_output_fields') and spoken_visual_task and (task['source_response'] == spoken_visual_task['source_response']):
                task = None
            packaging_tasks = task if isinstance(task, list) else [task] if task else []
            visual_task = current_visual_training_task(root, slot, plan, story)
            goal_tasks = []
            for consumer in (visual_task, *packaging_tasks, spoken_visual_task if spoken_visual_task and slot in spoken_visual_task['decision_scope_slots'] else None):
                goal_task = current_goal_training_task(root, slot, consumer)
                if goal_task and (not any((item['source_response'] == goal_task['source_response'] for item in goal_tasks))):
                    goal_tasks.append(goal_task)
            tasks = [*goal_tasks, *[item for item in (visual_task, *packaging_tasks, spoken_visual_task if spoken_visual_task and slot in spoken_visual_task['decision_scope_slots'] else None) if item]]
            sample['stage_training_tasks'] = tasks
            rendered = accepted_exports.get(slot)
            if rendered and tasks:
                for stage_task in tasks:
                    task_key = (group, stage_task['decision_stage'], stage_task['source_response'])
                    if task_key in collected_stage_tasks:
                        continue
                    collected_stage_tasks.add(task_key)
                    task_slots = stage_task.get('decision_scope_slots', [slot])
                    stage_sample = {**sample, 'sample_id': sample['sample_id'] + ':' + stage_task['decision_stage'], 'status': 'accepted_rendered_edit', 'rendered_output': rendered, 'decision_stage': stage_task['decision_stage'], 'stage_training_task': stage_task, 'decision_scope_slots': task_slots, 'rendered_outputs_by_slot': {member: accepted_exports[member] for member in task_slots}, **recorded_task_work_types(stage_task, task_slots), 'supervision_modality': stage_task['supervision_modality']}
                    stage_sample.pop('stage_training_tasks')
                    try:
                        messages, projection = production_training_messages(stage_task)
                    except ValueError as exc:
                        stage_sample.update(status='pending_original_training_media', missing_for_supervision=[str(exc)])
                        feedback.append(stage_sample)
                        continue
                    stage_sample.update(input_projection=projection, messages=messages)
                    (visual_positive if stage_task['original_images'] else positive).append(stage_sample)
                    if stage_task.get('production_consumer') == 'scripts.aheng_editing_model.decide_content_package_editing':
                        for correction in native_feedback.values():
                            pair = accepted_caption_position_pair(correction, record, plan, rendered, stage_task)
                            if not pair:
                                continue
                            corrected_messages, corrected_projection = production_training_messages(pair)
                            scoped = {**stage_sample, 'sample_id': correction['sample_id'] + 'REDACTED_414', 'status': 'accepted_native_field_correction', 'stage_training_task': pair, 'messages': corrected_messages, 'input_projection': corrected_projection}
                            (visual_positive if pair['original_images'] else positive).append(scoped)
            else:
                sample['missing_for_supervision'] = [*([] if rendered else ['accepted_current_render']), *([] if tasks else ['matching_consumed_stage_request_and_answer'])]
                feedback.append(sample)
        current_plans = {plan.get('package', {}).get('slot'): plan for _, plan in plan_files}
        for color_task in current_color_training_tasks(root, current_plans):
            members = color_task['decision_scope_slots']
            color_sample = {'sample_id': hashlib.sha256(Path(color_task['source_response']).read_bytes()).hexdigest() + 'REDACTED_415', 'package_id': group, 'editing_family': 'goal_directed', 'decision_stage': color_task['decision_stage'], 'stage_training_task': color_task, 'decision_scope_slots': members, **recorded_task_work_types(color_task, members), 'supervision_modality': color_task['supervision_modality']}
            try:
                messages, projection = production_training_messages(color_task)
            except ValueError as exc:
                color_sample.update(status='pending_original_training_media', missing_for_supervision=[str(exc)])
                feedback.append(color_sample)
                continue
            color_sample.update(input_projection=projection, messages=messages)
            if all((member in accepted_exports for member in members)):
                color_sample.update(status='accepted_rendered_edit', rendered_outputs_by_slot={member: accepted_exports[member] for member in members})
                visual_positive.append(color_sample)
            else:
                color_sample.update(status='pending_render_or_content_acceptance', missing_for_supervision=['accepted_current_render'])
                feedback.append(color_sample)
    for run in show_runs or []:
        refreshed_groups.add(str(run.parents[2].resolve()).casefold())
        compiled, editorial = (read(run / 'compiled.json'), read(run / 'editorial.json'))
        source_input = read(run / 'input.json')
        matches, records = ([], [])
        for path in sorted(run.glob('REDACTED_416')):
            record = read(path)
            records.append((path, record))
            correction = recorded_show_correction(record, path, str(run.parents[2].resolve()).casefold())
            if correction is not None:
                feedback.append(correction)
                correction_count += 1
            try:
                response = json.loads(record.get('response_text', ''))
            except (TypeError, ValueError):
                continue
            if response == editorial:
                matches.append({'path': str(path), 'work_identity': record.get('work_identity'), 'requests': record.get('requests', [])})
        task = current_show_training_task(run, compiled, editorial, source_input, records)
        rendered_outputs, rendered_slots = ([], [])
        try:
            show_record = production_training_registration(state, run.parents[2])
        except GateError:
            show_record = None
        if show_record and show_record.get('production_type') == 'show_highlights':
            for clip in compiled['clips']:
                for slot, project in show_record.get('evidence', {}).get('jianying_projects', {}).items():
                    if project.get('clip') != clip['id'] or Path(project.get('run', '')).resolve() != run.resolve():
                        continue
                    rendered = current_registered_export(show_record, slot)
                    if rendered is not None:
                        rendered_outputs.append(rendered)
                        rendered_slots.append(slot)
        show_sample = {'sample_id': hashlib.sha256((run / 'compiled.json').read_bytes()).hexdigest(), 'sample_kind': 'show_highlight_edit', 'editing_family': 'goal_directed', 'work_type': {'type': 'show_highlight', 'presenter_gender': None}, 'package_id': str(run.parents[2].resolve()).casefold(), 'source_run': str(run), 'source_input': source_input, 'actual_edit': compiled, 'original_decision_inputs': matches, 'stage_training_tasks': [task] if task else [], 'rendered_outputs': rendered_outputs, 'status': 'pending_render_or_content_acceptance', 'missing_for_supervision': ['accepted_current_render', *([] if task else ['matching_consumed_stage_request_and_answer'])]}
        evidence = show_record.get('evidence', {}) if show_record else {}
        accepted = bool(compiled['clips']) and len(rendered_outputs) == len(compiled['clips']) and bool(evidence.get('user_acceptance')) and (show_record.get('stage') in {'user_accepted', 'cloud_verified', 'archived'} or set(rendered_slots) <= set(evidence.get('protected_accepted_slots', [])))
        if accepted and task:
            try:
                messages, projection = production_training_messages(task)
            except ValueError as exc:
                show_sample.update(status='pending_original_training_media', missing_for_supervision=[str(exc)])
            else:
                show_sample.pop('stage_training_tasks')
                show_sample.pop('missing_for_supervision')
                show_sample.update(status='accepted_rendered_edit', decision_stage='show_editorial', stage_training_task=task, decision_scope_slots=rendered_slots, supervision_modality=task['supervision_modality'], messages=messages, input_projection=projection)
                (visual_positive if task['original_images'] else positive).append(show_sample)
                continue
        feedback.append(show_sample)
    for corpus in frozen_corpora or []:
        existing_ids = {row['sample_id'] for row in positive}
        positive.extend((row for row in frozen_packaging_training_examples(state, corpus) if row['sample_id'] not in existing_ids and row['package_id'].casefold() not in refreshed_groups))
    for package, review in sound_reviews or []:
        row = approved_sound_training_example(state, package, review)
        (visual_positive if row['stage_training_task']['original_images'] else positive).append(row)
    collected_counts = {'positive_examples': len(positive), 'positive_visual_examples': len(visual_positive), 'pending_feedback': len(feedback), 'REDACTED_417': correction_count}
    refreshed_show_runs = {str(run.resolve()) for run in show_runs or []}
    preserved_counts = {}
    for filename, rows in (('REDACTED_418', positive), ('REDACTED_419', visual_positive), ('REDACTED_410', feedback)):
        previous = output / filename
        saved = [json.loads(line) for line in previous.read_text(encoding='utf-8-sig').splitlines() if line.strip()] if previous.is_file() else []
        current_ids = {row['sample_id'] for row in rows}
        retained = [row for row in saved if row.get('sample_id') not in current_ids and (str(row.get('package_id', '')).casefold() not in refreshed_groups or str(row.get('sample_kind', '')).startswith('REDACTED_420') or (row.get('sample_kind') == 'show_highlight_edit' and str(Path(row['source_run']).resolve()) not in refreshed_show_runs))]
        rows[:0] = retained
        preserved_counts[filename] = len(retained)
    output.mkdir(parents=True, exist_ok=True)
    write_jsonl(output / 'REDACTED_418', positive)
    write_jsonl(output / 'REDACTED_419', visual_positive)
    write_jsonl(output / 'REDACTED_410', feedback)
    by_type = {}
    from scripts.train_aheng_editing_sft import work_type_keys
    for status, rows in (('accepted', positive + visual_positive), ('pending', feedback)):
        for row in rows:
            for key in work_type_keys(row):
                by_type.setdefault(key, {'accepted': 0, 'pending': 0})[status] += 1
    return {'positive_examples': len(positive), 'positive_visual_examples': len(visual_positive), 'pending_feedback': len(feedback), 'work_type_counts': by_type, 'work_type_count_unit': 'whole_tasks_containing_type_not_disjoint_samples', 'REDACTED_417': sum((str(row.get('sample_kind', '')).startswith('REDACTED_420') for row in feedback)), 'refreshed_package_ids': sorted(refreshed_groups), 'collected_this_run': collected_counts, 'preserved_other_package_rows': preserved_counts, 'split_unit': 'whole_material_package', 'production_inference_replaced': False, 'visual_audio_perception_weights_trained': False, 'output': str(output), 'reference_event_datasets_preserved': True}

def build_reference_sequence_training(built: Path, output: Path, clip_cache: Path | None=None) -> dict:
    import random
    import subprocess
    from scripts.aheng_music_led import visual_decision_schema, compile_visual_clock
    from jsonschema import Draft202012Validator

    def rows(path):
        return [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines() if line.strip()]

    def resolve(path):
        path = Path(path)
        return path if path.is_absolute() else ROOT / path
    works = rows(built / 'REDACTED_297')
    frames = rows(built / 'REDACTED_288')
    output.mkdir(parents=True, exist_ok=True)
    clip_cache = Path(clip_cache) if clip_cache else output
    clip_cache.mkdir(parents=True, exist_ok=True)
    results = []
    for work in works:
        observations = sorted((row for row in frames if row['sample_id'] == work['sample_id']), key=lambda row: row['time_seconds'])
        selected = [row for row in observations if row.get('transition_effect') in ('opening', 'opening_shot', 'opening_hold', 'hard_cut', 'scene_change_candidate_with_reviewed_visual') or row.get('is_shot_change') is True]
        if selected and selected[0]['time_seconds'] > 0 and any((row.get('is_shot_change') is True for row in selected)):
            selected.insert(0, {'time_seconds': 0, 'script_or_visual': 'REDACTED_421', 'source_frame_kind': 'original_opening_frame'})
        if len(selected) < 2 or selected[0]['time_seconds'] != 0:
            continue
        source = resolve(work['source_video'])
        if not source.is_file():
            raise FileNotFoundError(source)
        probe = json.loads(subprocess.run(['ffprobe', 'REDACTED_192', 'error', 'REDACTED_203', 'REDACTED_204', 'REDACTED_207', 'REDACTED_422', 'REDACTED_209', 'json', str(source)], capture_output=True, text=True, check=True).stdout)
        pts = [round(float(frame['best_effort_timestamp_time']) * 1000000.0) for frame in probe['frames']]
        last_frame = probe['frames'][-1]
        last_duration = last_frame.get('duration_time')
        video_stream = probe['streams'][0]
        if last_duration and float(last_duration) > 0:
            duration = pts[-1] + round(float(last_duration) * 1000000.0)
        elif video_stream.get('duration') not in (None, 'REDACTED_423'):
            duration = round((float(video_stream.get('start_time', 0)) + float(video_stream['duration'])) * 1000000.0)
        else:
            raise ValueError('REDACTED_424')
        if duration <= pts[-1]:
            raise ValueError('REDACTED_425')
        bounds = [min(pts, key=lambda time: abs(time - round(row['time_seconds'] * 1000000.0))) for row in selected] + [duration]
        candidates, evidence, target = ({}, [], [])
        folder = clip_cache / work['sample_id']
        folder.mkdir(exist_ok=True)
        for index, observation in enumerate(selected):
            start, end = bounds[index:index + 2]
            if end <= start:
                raise ValueError('REDACTED_426' + work['sample_id'])
            cid = 'REDACTED_427' + hashlib.sha256(f"{work['sample_id']}:{start}REDACTED_428".encode()).hexdigest()[:12]
            clip = folder / (cid + 'REDACTED_183')
            if not clip.is_file():
                subprocess.run(['ffmpeg', 'REDACTED_192', 'error', 'REDACTED_429', str(start / 1000000.0), 'REDACTED_194', str(source), 'REDACTED_430', str((end - start) / 1000000.0), 'REDACTED_431', 'REDACTED_432', 'REDACTED_433', 'REDACTED_434', 'libx264', 'REDACTED_435', 'veryfast', 'REDACTED_436', '18', 'REDACTED_437', '2', str(clip)], check=True)
            measured = json.loads(subprocess.run(['ffprobe', 'REDACTED_192', 'error', 'REDACTED_207', 'REDACTED_438', 'REDACTED_209', 'json', str(clip)], check=True, capture_output=True, text=True).stdout)
            clip_us = round(float(measured['format']['duration']) * 1000000.0)
            expected_us = end - start
            if abs(clip_us - expected_us) > 1000:
                from fractions import Fraction
                source_rate = str(probe['streams'][0]['r_frame_rate'])
                rate = Fraction(source_rate)
                if rate <= 0:
                    raise ValueError('REDACTED_439')
                frame_count = round(expected_us * rate / 1000000)
                if frame_count <= 0 or abs(float(frame_count / rate) * 1000000.0 - expected_us) > 1000:
                    raise ValueError('REDACTED_440')
                clip = folder / (cid + '.source-pts-grid.mp4')
                if not clip.is_file():
                    subprocess.run(['ffmpeg', 'REDACTED_192', 'error', 'REDACTED_429', str(start / 1000000.0), 'REDACTED_194', str(source), 'REDACTED_441', str(frame_count), 'REDACTED_431', 'REDACTED_432', 'REDACTED_442', 'REDACTED_443', source_rate, 'REDACTED_444', 'cfr', 'REDACTED_434', 'libx264', 'REDACTED_435', 'veryfast', 'REDACTED_436', '18', 'REDACTED_437', '2', str(clip)], check=True)
                corrected = json.loads(subprocess.run(['ffprobe', 'REDACTED_192', 'error', 'REDACTED_207', 'REDACTED_438', 'REDACTED_209', 'json', str(clip)], check=True, capture_output=True, text=True).stdout)
                clip_us = round(float(corrected['format']['duration']) * 1000000.0)
                if abs(clip_us - expected_us) > 1000:
                    raise ValueError(f"REDACTED_445{work['sample_id']}/{index}: {expected_us}->{clip_us}")
            candidates[cid] = {'source_id': cid, 'source_start_us': 0, 'source_end_us': clip_us}
            statement = (observation.get('visual_statement') or observation.get('script_or_visual', '')).strip()
            if observation.get('source_frame_kind') == 'five_frame_contact_sheet_row':
                statement = statement.rsplit('REDACTED_446', 1)[-1].strip()
            if statement and observation.get('source_frame_kind') != 'original_opening_frame':
                candidates[cid]['visual_statement'] = statement
            if observation.get('source_frame_kind') in ('five_frame_contact_sheet_row', 'original_opening_frame'):
                image = folder / (cid + 'REDACTED_184')
                if not image.is_file():
                    frame_index = pts.index(start)
                    subprocess.run(['ffmpeg', 'REDACTED_192', 'error', 'REDACTED_194', str(source), 'REDACTED_432', f'REDACTED_447{frame_index}REDACTED_448', 'REDACTED_441', '1', 'REDACTED_444', 'vfr', 'REDACTED_437', '2', str(image)], check=True)
            else:
                image = resolve(observation['source_frame'])
            stat = image.stat()
            evidence.append({'candidate_id': cid, 'source_clip': str(clip), 'original_source': str(source), 'original_source_start_us': start, 'original_source_end_us': end, 'cut_observation': observation, 'image': {'path': str(image), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}})
            target.append({'candidate_id': cid, 'visual_intent': observation['script_or_visual'], 'source_window': {'source_start_us': 0, 'source_end_us': clip_us}, 'action_index': None, 'action_source_range': None, 'action_treatment': 'normal', 'freeze_duration_us': None, 'speed_shape': None, 'timing_basis': 'visual', 'duration_us': clip_us, 'beat_count': None, 'source_audio': 'mute', 'source_volume': 0, 'creative_treatment': {key: '' for key in ('framing', 'color', 'text', 'visual_effects', 'sound_effects', 'source_sound')}})
        shuffled = list(candidates)
        random.Random(work['sample_id'] + 'REDACTED_428').shuffle(shuffled)
        candidates = {cid: candidates[cid] for cid in shuffled}
        lookup = {item['candidate_id']: item for item in evidence}
        images = [lookup[cid]['image'] for cid in shuffled]
        schema = visual_decision_schema({}, candidates, actions={})
        answer = {'bgm_id': '', 'start_beat': 0, 'visual_beats': target}
        Draft202012Validator(schema).validate(answer)
        clock = compile_visual_clock(answer, candidates)
        assert clock['duration_us'] == sum((part['duration_us'] for part in target))
        learned = [f'/visual_beats/{i}/{key}' for i in range(len(target)) for key in ('candidate_id', 'source_window', 'duration_us')]
        results.append({'sample_id': work['sample_id'] + 'REDACTED_449', 'reference_id': work['sample_id'], 'source_kind': 'published_reference', 'source_video': str(source), 'decision_stage': 'content_package_visual_direction', 'production_consumer': 'scripts.aheng_music_led.author_music_artifacts', 'input': {'requirements': work.get('title', ''), 'visual_candidates': candidates, 'current_candidate_pictures': [{'candidate_id': cid, 'image_number': i + 1} for i, cid in enumerate(shuffled)]}, 'original_images': images, 'output_schema': schema, 'decision_target': answer, 'supervised_output_fields': learned, 'source_mapping': evidence, 'compiled_clock': clock, 'supervision': 'published_sequence_and_clip_ranges'})
        print(json.dumps({'reference': work['sample_id'], 'ordered_clips': len(target)}, ensure_ascii=False), flush=True)
    path = output / 'REDACTED_450'
    for row in results:
        row.update(editing_family='goal_directed', status='published_reference_decision', package_id=row['reference_id'])
        source_stat = Path(row['source_video']).stat()
        row['reference_source_identity'] = {'path': row['source_video'], 'bytes': source_stat.st_size, 'modified_ns': source_stat.st_mtime_ns}
        task = {'decision_stage': row['decision_stage'], 'production_consumer': row['production_consumer'], 'original_prompt': 'REDACTED_451' + json.dumps(row['input'], ensure_ascii=False), 'original_images': row['original_images'], 'output_schema': row['output_schema'], 'decision_target': row['decision_target'], 'supervised_output_fields': row['supervised_output_fields'], 'supervision_modality': 'image_conditioned_decision'}
        row['stage_training_task'] = task
        row['messages'], row['input_projection'] = production_training_messages(task)
    path.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in results)), encoding='utf-8')
    return {'output': str(path), 'reference_works': len(results)}

def build_message_edit_training(annotations: Path, frame_evidence: Path, output: Path) -> dict:
    from fractions import Fraction
    from jsonschema import Draft202012Validator
    from scripts.aheng_music_led import visual_decision_schema, compile_music_artifacts
    evidence = json.loads(frame_evidence.read_text(encoding='utf-8'))
    source = Path(evidence['source']).resolve(strict=True)
    stat = source.stat()
    expected = evidence['source_identity']
    if expected['bytes'] != stat.st_size or expected['modified_ns'] != stat.st_mtime_ns:
        raise ValueError('REDACTED_452')
    rate = Fraction(str(evidence['fps']))
    if rate.denominator != 1:
        raise ValueError('REDACTED_453')
    duration = evidence['source_duration_us']
    image = Path(evidence['overview_image']).resolve(strict=True)
    image_stat = image.stat()
    images = [{'path': str(image), 'bytes': image_stat.st_size, 'modified_ns': image_stat.st_mtime_ns}]
    reference_id = 'REDACTED_454' + source.stem
    cid = 'REDACTED_455' + source.stem
    candidate = {'source_id': source.name, 'source_start_us': 0, 'source_end_us': duration}
    schema = visual_decision_schema({}, {cid: candidate}, actions={})

    def time_us(value):
        h, m, s, f = map(int, value.split(':'))
        if not (h >= 0 and 0 <= m < 60 and (0 <= s < 60) and (0 <= f < rate)):
            raise ValueError('REDACTED_456' + value)
        return round((((h * 60 + m) * 60 + s) * rate + f) * 1000000 / rate)
    results, excluded = ([], [])
    for annotation in json.loads(annotations.read_text(encoding='utf-8')):
        if annotation['video_id'] != source.stem:
            continue
        ranges = [(time_us(a), time_us(b)) for a, b in annotation['segments']]
        if not ranges or any((not 0 <= a < b <= duration for a, b in ranges)):
            raise ValueError('REDACTED_457')
        key = hashlib.sha256(json.dumps(annotation, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        overlap = [(i, j) for i, (a, b) in enumerate(ranges) for j, (c, d) in enumerate(ranges[:i]) if max(a, c) < min(b, d)]
        if overlap:
            excluded.append({'original_annotation': annotation, 'overlapping_pairs': overlap})
            continue
        beats = [{'candidate_id': cid, 'visual_intent': annotation['message'], 'source_window': {'source_start_us': a, 'source_end_us': b}, 'action_index': None, 'action_source_range': None, 'action_treatment': 'normal', 'freeze_duration_us': None, 'speed_shape': None, 'timing_basis': 'visual', 'duration_us': b - a, 'beat_count': None, 'source_audio': 'mute', 'source_volume': 0, 'creative_treatment': {k: '' for k in ('framing', 'color', 'text', 'visual_effects', 'sound_effects', 'source_sound')}} for a, b in ranges]
        answer = {'bgm_id': '', 'start_beat': 0, 'visual_beats': beats}
        Draft202012Validator(schema).validate(answer)
        story, _ = compile_music_artifacts(reference_id, 'REFERENCE', answer, {'visual_candidates': [{**candidate, 'candidate_id': cid, 'usability': 'usable'}]}, {'scope_slots': ['REFERENCE'], 'editing_routes_by_slot': {'REFERENCE': 'music_led'}})
        payload = {'requirements': annotation['message'], 'visual_candidates': {cid: candidate}, 'current_candidate_pictures': [{'candidate_id': cid, 'image_number': 1, 'grid_columns': evidence['overview_columns'], 'source_times_us': [round(Fraction(n, rate) * 1000000) for n in evidence['overview_frames']]}]}
        learned = [f'/visual_beats/{i}/{k}' for i in range(len(beats)) for k in ('candidate_id', 'source_window')]
        task = {'decision_stage': 'content_package_visual_direction', 'production_consumer': 'scripts.aheng_music_led.author_music_artifacts', 'original_prompt': 'REDACTED_458' + json.dumps(payload, ensure_ascii=False), 'original_images': images, 'output_schema': schema, 'decision_target': answer, 'supervised_output_fields': learned, 'supervision_modality': 'image_conditioned_decision'}
        messages, projection = production_training_messages(task)
        results.append({'sample_id': reference_id + ':' + key, 'package_id': reference_id, 'reference_id': reference_id, 'source_kind': 'published_reference', 'status': 'published_reference_decision', 'editing_family': 'goal_directed', 'decision_stage': task['decision_stage'], 'stage_training_task': task, 'messages': messages, 'input_projection': projection, 'reference_source_identity': {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}, 'original_annotation': annotation, 'annotation_file': str(annotations.resolve()), 'source_frame_evidence': str(frame_evidence.resolve()), 'compiled_clock': story['music_clock'], 'supervision': 'external_human_goal_relevant_source_ranges', 'unobserved_output_fields': 'REDACTED_459'})
    output.mkdir(parents=True, exist_ok=True)
    path = output / 'REDACTED_460'
    retained = [r for r in load_jsonl(path) if r['reference_id'] != reference_id] if path.is_file() else []
    path.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in retained + results)), encoding='utf-8')
    (output / (source.stem + '-overlap-annotations.json')).write_text(json.dumps(excluded, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'output': str(path), 'source_works': 1, 'goal_conditioned_answers': len(results), 'overlap_annotations_retained': len(excluded)}

def reviewed_reference_dialogue(reference, transcript):
    folder = Path(reference['timeline_file']['path']).parent
    path = folder / 'REDACTED_461'
    if not path.is_file():
        return (transcript, None)
    reviewed = json.loads(path.read_text(encoding='utf-8'))
    if reviewed['source_sha256'] != reference['source']['sha256'] or reviewed['transcript_sha256'] != reference['machine_transcript']['sha256']:
        raise ValueError('REDACTED_462')
    observations = reviewed['observations']
    for observation in observations:
        frame = folder / observation['frame']
        if hashlib.sha256(frame.read_bytes()).hexdigest() != observation['frame_sha256'] or not 0 <= observation['source_time_us'] < reference['duration_us'] or (not observation['text'].strip()):
            raise ValueError('REDACTED_463')
    by_id = {row['id']: row for row in transcript}
    rows = [dict(row) for row in transcript]
    for replacement in reviewed['anchor_texts']:
        original = by_id[replacement['anchor_id']]
        if any((replacement[key] != original[key] for key in ('start_us', 'end_us'))):
            raise ValueError('REDACTED_464')
        selected = [observations[index] for index in replacement['observation_indices']]
        if not selected or any((not original['start_us'] <= item['source_time_us'] < original['end_us'] for item in selected)):
            raise ValueError('REDACTED_465')
        corrected = next((row for row in rows if row['id'] == original['id']))
        corrected['text'] = 'REDACTED_466'.join((item['text'] for item in selected))
    return (rows, {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'text_basis': 'visually_reviewed_original_embedded_dialogue', 'timing_basis': 'existing_machine_segment_anchors', 'observations': observations})

def reference_crop_layout(material, source_size):
    crop = material.get('source_crop')
    if not crop:
        return None
    width, height = source_size
    x, y, w, h = (crop[key] for key in ('x', 'y', 'width', 'height'))
    if not (0 <= x < x + w <= width and 0 <= y < y + h <= height):
        raise ValueError('REDACTED_467')
    if (material.get('media_width'), material.get('media_height')) != (w, h):
        raise ValueError('REDACTED_468')
    settings = material.get('clip_settings', {})
    fit = min(width / w, height / h)
    expected = {'x': 2 * (x + w / 2) / width - 1, 'y': 1 - 2 * (y + h / 2) / height, 'scale': 1}
    actual_w, actual_h = (w * fit * settings.get('scale_x', 1), h * fit * settings.get('scale_y', 1))
    actual_x = (settings.get('transform_x', 0) + 1) * width / 2 - actual_w / 2
    actual_y = (1 - settings.get('transform_y', 0)) * height / 2 - actual_h / 2
    if max((abs(a - b) for a, b in zip((actual_x, actual_y, actual_w, actual_h), (x, y, w, h)))) > 0.5:
        raise ValueError('REDACTED_469')
    return expected

def build_show_reference_decisions(reference_id: str, output: Path) -> dict:
    from scripts import aheng_show_reference as reference_api
    from scripts import aheng_show_packaging as packaging
    from scripts.aheng_show_highlights import editorial_schema, load_transcript, sound_library, sound_selection_context
    from jsonschema import Draft202012Validator
    from math import ceil, floor
    reference = reference_api.load(ROOT, reference_id)
    visibility_path = Path(reference['timeline_file']['path']).parent / 'REDACTED_470'
    material_visibility = {}
    if visibility_path.is_file():
        observed = json.loads(visibility_path.read_text(encoding='utf-8'))
        if observed['source_sha256'] != reference['source']['sha256']:
            raise ValueError('REDACTED_471')
        material_visibility = observed['materials']
    transcript = load_transcript(reference['machine_transcript']['path'], reference['duration_us'])
    transcript, reviewed_dialogue = reviewed_reference_dialogue(reference, transcript)
    catalog = packaging.cached_material_catalog()
    import subprocess
    source_video = json.loads(subprocess.check_output(['ffprobe', 'REDACTED_192', 'error', 'REDACTED_203', 'REDACTED_204', 'REDACTED_207', 'REDACTED_472', 'REDACTED_209', 'json', reference['source']['path']]))['streams'][0]
    source_size = (source_video['width'], source_video['height'])
    data = {'packaging_version': 8, 'request': {'subtitle_mode': 'original_only'}, 'resources': {'native_materials': catalog}}
    material_needs = [need for event in reference['events'] for need in event.get('reaction_needs', [])]
    shortlist = packaging.shortlist_materials(catalog, material_needs)
    schema = editorial_schema(data, include_framing=True, cached_material_ids=list(shortlist))
    clip_schema = schema['properties']['clips']['items']
    clip_schema['required'] = list(clip_schema['properties'])

    def unobserved_shape(node):
        if 'enum' in node:
            return node['enum'][0]
        kind = node['type']
        if kind == 'object':
            return {key: unobserved_shape(node['properties'][key]) for key in node.get('required', [])}
        if kind == 'array':
            return []
        if kind == 'string':
            return ''
        if kind == 'boolean':
            return False
        return node.get('minimum', 0)
    clip = unobserved_shape(schema['properties']['clips']['items'])
    clip['candidate_id'] = 'REDACTED_473'
    clip['cached_materials'] = []
    learned, images, contexts, bindings, evidence = ([], [], [], [], [])
    for index, event in enumerate(reference['events']):
        for material_id in event.get('material_ids', []):
            material = catalog.get(material_id)
            if not material or not material.get('source_range_us') or index == 0:
                continue
            source = Path(material['source_media_path'])
            source = source if source.is_absolute() else ROOT / source
            if source.resolve() != Path(reference['source']['path']).resolve():
                raise ValueError('REDACTED_474' + material_id)
            window = material['source_range_us']
            start, end = (window['start'], window['start'] + window['duration'])
            if not (event['start_us'] <= start < event['end_us'] and start < end <= reference['duration_us'] and (end <= event['end_us'] or (material_visibility.get(material_id, {}).get('start_us') == start and material_visibility[material_id]['end_us'] == end))):
                raise ValueError('REDACTED_475' + event['id'])
            prior = reference['events'][index - 1]
            frame = prior['evidence_frames'][0]
            image = {'path': frame['path'], 'bytes': frame['bytes'], 'modified_ns': frame['mtime_ns']}
            images.append(image)
            anchor = max((row for row in transcript if row['start_us'] <= start), key=lambda row: row['start_us'])
            settings = material.get('clip_settings', {})
            timing = {'start_id': event['id'], 'end_id': event['id'], 'start_edge': 'start', 'end_edge': 'end', 'start_offset_ms': ceil((start - event['start_us']) / 1000), 'end_offset_ms': floor((end - event['end_us']) / 1000)}
            choice = {'material_id': material_id, 'anchor_id': anchor['id'], 'text': '', 'source_start_us': 0, 'x': settings.get('transform_x', 0), 'y': settings.get('transform_y', 0), 'scale': 1, 'timing': timing}
            at = len(clip['cached_materials'])
            clip['cached_materials'].append(choice)
            learned.extend((f'/clips/0/cached_materials/{at}/{key}' for key in ('material_id', 'anchor_id', 'source_start_us')))
            layout = reference_crop_layout(material, source_size)
            if layout:
                choice.update(layout)
                learned.extend((f'/clips/0/cached_materials/{at}/{key}' for key in ('x', 'y', 'scale')))
            visibility = material_visibility.get(material_id)
            if visibility:
                observed_start, observed_end = (visibility['start_us'], visibility['end_us'])
                evidence = visibility_path.parent.parent / visibility['evidence']
                if visibility['basis'] != 'reviewed_adjacent_frames_and_original_pts' or not evidence.is_file() or (not 0 <= observed_start < observed_end <= reference['duration_us']):
                    raise ValueError('REDACTED_476')
                anchor = max((row for row in transcript if row['start_us'] <= observed_start), key=lambda row: row['start_us'])
                choice['anchor_id'] = anchor['id']
                choice['timing'] = {}
                executable_end = observed_end
                if material.get('media_path'):
                    executable_end = min(executable_end, observed_start + material['media_duration_us'])
                for edge, timestamp in (('start', observed_start), ('end', executable_end)):
                    cue, cue_edge = min(((row, side) for row in [*transcript, *reference['events']] for side in ('start', 'end')), key=lambda pair: abs(timestamp - pair[0][pair[1] + '_us']))
                    offset = (timestamp - cue[cue_edge + '_us']) / 1000
                    choice['timing'].update({edge + '_id': cue['id'], edge + '_edge': cue_edge, edge + '_offset_ms': ceil(offset) if edge == 'start' else floor(offset)})
                learned.extend((f'/clips/0/cached_materials/{at}/timing/{key}' for key in choice['timing']))
            contexts.append({'event_id': event['id'], 'source_start_us': event['start_us'], 'source_end_us': event['end_us'], 'image_number': len(images), 'image_event_id': prior['id'], 'image_source_start_us': prior['start_us']})
            bindings.append({'event_id': event['id'], 'material_id': material_id, 'preceding_frame': image, 'answer_frames': event['evidence_frames'], 'answer_clip': event['event_clip'], 'cached_extraction': window, **({'layout_basis': 'REDACTED_477', 'source_crop': material['source_crop'], 'source_canvas': {'width': source_size[0], 'height': source_size[1]}, 'reproduction_choice': layout, 'reproduction_media_sha256': material['sha256']} if layout else {}), **({'material_visibility': visibility, 'visibility_source': str(visibility_path), 'visibility_source_sha256': hashlib.sha256(visibility_path.read_bytes()).hexdigest()} if visibility else {})})
    observed = [(event, frame) for event in reference['events'] for frame in event.get('observed_frames', [])]
    observed.sort(key=lambda pair: pair[1]['source_time_us'])
    folder = Path(reference['timeline_file']['path']).parent
    for index, (event, frame) in enumerate(observed):
        if not index or frame.get('unresolved_editorial_glyphs'):
            continue
        prior = observed[index - 1][1]
        for words in frame.get('editorial_text', []):
            material_id = frame.get('editorial_materials', {}).get(words)
            if material_id:
                bound = [item for item in bindings if item.get('material_id') == material_id and item['event_id'] == event['id']]
                if len(bound) != 1 or bound[0].get('material_visibility') != frame.get('editorial_visibility'):
                    raise ValueError('REDACTED_478')
                bound[0]['editorial_text'] = words
                bound[0]['editorial_observed_at_us'] = frame['source_time_us']
                continue
            before_frame = observed[0][1]
            if before_frame.get('editorial_text') or before_frame.get('unresolved_editorial_glyphs'):
                raise ValueError('REDACTED_479')
            before = folder / before_frame['frame']
            after = folder / frame['frame']
            before_stat, after_stat = (before.stat(), after.stat())
            before_identity = {'path': str(before), 'bytes': before_stat.st_size, 'modified_ns': before_stat.st_mtime_ns}
            if before_identity not in images:
                images.append(before_identity)
            choice = unobserved_shape(clip_schema['properties']['effects']['items'])
            choice.update(kind='reaction_text', text=words)
            at = len(clip['effects'])
            clip['effects'].append(choice)
            learned.extend((f'/clips/0/effects/{at}/{key}' for key in ('kind', 'text')))
            visibility = frame.get('editorial_visibility')
            if visibility:
                start, end = (visibility['start_us'], visibility['end_us'])
                if not 0 <= start <= frame['source_time_us'] < end <= reference['duration_us']:
                    raise ValueError('REDACTED_480')
                if visibility['basis'] != 'reviewed_adjacent_frames_and_original_pts':
                    raise ValueError('REDACTED_481')
                boundary_evidence = folder / visibility['evidence']
                if not boundary_evidence.is_file():
                    raise ValueError('REDACTED_482')
                anchor = max((row for row in transcript if row['start_us'] <= start), key=lambda row: row['start_us'])
                choice['anchor_id'] = anchor['id']
                choice['timing'] = {}
                for edge, timestamp in (('start', start), ('end', end)):
                    cue, cue_edge = min(((row, side) for row in [*transcript, *reference['events']] for side in ('start', 'end')), key=lambda pair: abs(timestamp - pair[0][pair[1] + '_us']))
                    offset = timestamp - cue[cue_edge + '_us']
                    choice['timing'].update({edge + '_id': cue['id'], edge + '_edge': cue_edge, edge + '_offset_ms': round(offset / 1000)})
                learned.append(f'/clips/0/effects/{at}/anchor_id')
                learned.extend((f'/clips/0/effects/{at}/timing/{key}' for key in choice['timing']))
            contexts.append({'event_id': event['id'], 'source_start_us': event['start_us'], 'source_end_us': event['end_us'], 'image_number': images.index(before_identity) + 1, 'image_source_start_us': before_frame['source_time_us'], 'preceding_dialogue_caption': prior.get('dialogue_caption', ''), 'current_dialogue_caption': frame.get('dialogue_caption', '')})
            bindings.append({'event_id': event['id'], 'preceding_frame': before_identity, 'answer_frames': [{'path': str(after), 'bytes': after_stat.st_size, 'mtime_ns': after_stat.st_mtime_ns}], 'answer_clip': event['event_clip'], 'observed_at_us': frame['source_time_us'], 'output_pointer': f'/clips/0/effects/{at}', 'editorial_text': words, **({'editorial_visibility': visibility} if visibility else {})})
    if not learned:
        raise ValueError('REDACTED_483')
    answer = {'clips': [clip]}
    Draft202012Validator(schema).validate(answer)
    input_images = [Path(image['path']) for image in images]
    material_needs = [need for event in reference['events'] for need in event.get('reaction_needs', [])]
    available = packaging.cached_material_context(data, input_images, needs=material_needs)
    missing = {item['material_id'] for item in clip['cached_materials']} - set(available)
    if missing:
        raise ValueError('REDACTED_484' + ', '.join(sorted(missing)))
    original_images = []
    for path in input_images:
        stat = path.stat()
        original_images.append({'path': str(path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns})
    payload = {'request': {'count': 1, 'subtitle_mode': 'original_only', 'instruction': 'REDACTED_485'}, 'candidates': [{'id': clip['candidate_id'], 'start_id': transcript[0]['id'], 'end_id': transcript[-1]['id'], 'reaction_needs': material_needs, 'source_span': {'start_us': 0, 'end_us': reference['duration_us']}}], 'transcript': transcript, 'visual_samples': contexts, 'cached_materials': available, 'av_observations': {'events': [{'id': row['id'], 'start_us': row['start_us'], 'end_us': row['end_us']} for row in reference['events']]}, 'resources': {}, 'sounds': sound_selection_context(sound_library()), 'native_effect_catalog': {}, 'reference_work_pictures': {}, 'complete_reference_timeline': None}
    from scripts.aheng_edit_intent import cached_source_audio_observations
    source_audio = cached_source_audio_observations(reference['source']['path'], [{'start_us': 0, 'end_us': reference['duration_us']}])
    if source_audio and source_audio['events']:
        payload['av_observations']['source_audio_observations'] = source_audio
    if reviewed_dialogue:
        payload['av_observations']['dialogue_captions'] = [{'source_time_us': item['source_time_us'], 'text': item['text']} for item in reviewed_dialogue['observations']]
        payload['av_observations']['dialogue_text_basis'] = reviewed_dialogue['text_basis']
        payload['av_observations']['dialogue_timing_basis'] = reviewed_dialogue['timing_basis']
    task = {'decision_stage': 'show_editorial', 'production_consumer': 'scripts.aheng_show_highlights.analyze', 'original_prompt': json.dumps(payload, ensure_ascii=False, separators=(',', ':')), 'original_images': original_images, 'output_schema': schema, 'decision_target': answer, 'supervised_output_fields': learned, 'supervision_modality': 'image_conditioned_decision'}
    messages, projection = production_training_messages(task)
    row = {'sample_id': reference_id + 'REDACTED_486', 'package_id': reference_id, 'reference_id': reference_id, 'source_kind': 'published_reference', 'status': 'published_reference_decision', 'decision_stage': 'show_editorial', 'editing_family': 'goal_directed', 'reference_source_identity': {**reference['source'], 'modified_ns': reference['source']['mtime_ns']}, 'complete_reference': reference, 'source_mapping': bindings, 'stage_training_task': task, 'messages': messages, 'input_projection': projection, 'supervised_output_fields': learned, 'supervision': 'contextual_material_trigger_and_observed_editorial_text_selection', 'unobserved_output_fields': 'REDACTED_459'}
    if reviewed_dialogue:
        row['reviewed_dialogue'] = reviewed_dialogue
    output.mkdir(parents=True, exist_ok=True)
    path = output / 'REDACTED_487'
    rows = load_jsonl(path) if path.is_file() else []
    rows = [previous for previous in rows if previous['sample_id'] != row['sample_id']]
    rows.append(row)
    temporary = path.with_suffix('REDACTED_488')
    write_jsonl(temporary, rows)
    temporary.replace(path)
    return {'output': str(path), 'reference_works': len({item['reference_id'] for item in rows}), 'material_decisions': len(clip['cached_materials']), 'editorial_text_decisions': len(clip['effects']), 'supervised_fields': len(learned), 'decision_stage': 'show_editorial'}

def build_reference_packaging_decisions(assets: Path, output: Path, *, sample_ids=None) -> dict:
    import subprocess
    from jsonschema import Draft202012Validator
    from scripts.aheng_editing_model import _decision_schema, material_visual_previews, model_executable_materials
    from scripts.aheng_execution import _production_config, resolve_explicit_editing_cues
    from scripts.jianying.project_control import compile_native_packaging_operations
    catalog = json.loads(material_catalog_path(assets).read_text(encoding='utf-8-sig'))
    works = {row['sample_id']: row for row in load_jsonl(assets / 'REDACTED_297')}
    materials = {row['material_id']: row for kind in ('stickers', 'sound_effects', 'native_effects', 'native_styled_texts') for row in catalog.get(kind, {}).values()}
    groups = {}
    original_bindings = {row['method_event_id']: row for row in json.loads((ROOT / 'REDACTED_280').read_text(encoding='utf-8-sig'))['bindings']}
    for binding in catalog.get('method_material_bindings', []):
        binding = {**original_bindings.get(binding['method_event_id'], {}), **binding}
        if binding.get('match_type') not in ('source_extracted', 'waveform_correspondence'):
            continue
        if len(binding['material_ids']) != 1:
            continue
        material = materials[binding['material_ids'][0]]
        window = binding.get('source_range_us') or material.get('source_range_us')
        context = binding.get('source_context_range_us')
        if window and context:
            groups.setdefault(binding['sample_id'], []).append((binding, material, window, context))
    research = json.loads((ROOT / 'REDACTED_489').read_text(encoding='utf-8-sig'))
    sources = {row['source_id']: row for row in research.get('REDACTED_169', [])}
    for row in research.get('observed_combinations', []):
        event = row.get('measured_text_event')
        if not event:
            continue
        sample = row['source_id']
        if sample_ids is not None and sample not in sample_ids:
            continue
        source = sources[sample]
        source_path = Path(source['local_path'])
        if not source_path.is_absolute():
            source_path = ROOT / source_path
        if hashlib.sha256(source_path.read_bytes()).hexdigest() != source['sha256']:
            raise ValueError('REDACTED_490' + sample)
        material = materials[event['material_id']]
        context_bindings = [item for item in research.get('expression_context_bindings', []) if item.get('source_id') == sample and item.get('sequence') == row['sequence'] and (item.get('classification_scope') != 'suggested_use_not_observed_story_context')]
        event_contexts = sorted({name for item in context_bindings for name in item.get('contexts', []) if name in catalog.get('expression_contexts', {})})
        key = sample.replace(':', '_') + '_text_' + str(row['sequence'])
        binding = {'method_event_id': key, 'sample_id': sample, 'match_type': 'tutorial_demonstrated_resource', 'material_ids': [event['material_id']], 'observed_content': event['text'], 'text_role': event.get('text_role', 'emphasis'), 'source_range_us': event['source_range_us'], 'source_context_range_us': event['source_context_range_us'], 'expression_contexts': event_contexts, 'measured_text_event': event, 'observed_context_bindings': context_bindings}
        works[key] = {'sample_id': sample, 'source_video': str(source_path), 'source_url': source.get('source_url'), 'source_kind': source['kind'], 'context_transcript': event['context_transcript'], 'observed_event': row}
        groups[key] = [(binding, material, event['source_range_us'], event['source_context_range_us'])]
        for index, sound_event in enumerate(row.get('measured_sound_events', [])):
            sound = materials[sound_event['material_id']]
            sound_binding = {'method_event_id': key + '_sound_' + str(index), 'sample_id': sample, 'match_type': 'waveform_correspondence', 'material_ids': [sound_event['material_id']], 'source_range_us': sound_event['source_range_us'], 'material_source_offset_us': sound_event['material_source_offset_us'], 'source_context_range_us': event['source_context_range_us'], 'expression_contexts': event_contexts, 'measured_sound_event': sound_event, 'observed_context_bindings': context_bindings}
            groups[key].append((sound_binding, sound, sound_event['source_range_us'], event['source_context_range_us']))
    show_dialogues = {}
    show_frames = {}
    show_source = assets / 'REDACTED_487'
    for row in load_jsonl(show_source) if show_source.is_file() else []:
        work = row['complete_reference']
        if not row.get('source_mapping') or not isinstance(work.get('events'), list):
            continue
        if not any((item.get('material_id') in materials and item.get('material_visibility') and item.get('preceding_frame') for item in row['source_mapping'])):
            continue
        sample = row['reference_id']
        if sample_ids is not None and sample not in sample_ids:
            continue
        source = row['reference_source_identity']
        stat = Path(source['path']).stat()
        if stat.st_size != source['bytes'] or stat.st_mtime_ns != source['modified_ns']:
            raise ValueError('REDACTED_491' + sample)
        source_probe = json.loads(subprocess.check_output(['ffprobe', 'REDACTED_192', 'error', 'REDACTED_203', 'REDACTED_204', 'REDACTED_206', 'REDACTED_207', 'REDACTED_492', 'REDACTED_209', 'json', source['path']]))
        source_pts = [round(float(frame['best_effort_timestamp_time']) * 1000000.0) for frame in source_probe['frames']]
        prompt = json.loads(row['stage_training_task']['original_prompt'])
        show_dialogues[sample] = prompt.get('transcript', [])
        frame_times = {str(Path(frame['path'])): event['start_us'] for event in work['events'] for frame in event.get('evidence_frames', [])}
        for mapping in row['source_mapping']:
            material = materials.get(mapping.get('material_id'))
            visibility = mapping.get('material_visibility')
            frame = mapping.get('preceding_frame')
            if material is None or not visibility or (not frame):
                continue
            frame_path = str(Path(frame['path']))
            before = frame_times.get(frame_path)
            if before is None or before >= visibility['start_us']:
                continue
            key = sample + '_' + mapping['event_id']
            first_frame, absent_frame = (visibility['first_visible_frame'], visibility['first_absent_frame'])
            window = {'start': source_pts[first_frame], 'duration': source_pts[absent_frame] - source_pts[first_frame]}
            observed_frames = absent_frame - first_frame
            if material.get('frame_count', 0) < observed_frames:
                raise ValueError('REDACTED_493' + key)
            native_duration = material['media_frame_times_us'][observed_frames] if observed_frames < material['frame_count'] else material['media_duration_us']
            context = {'start': before, 'duration': max(source_pts[absent_frame], window['start'] + native_duration) - before}
            binding = {'method_event_id': key, 'sample_id': sample, 'match_type': 'source_extracted', 'material_ids': [material['material_id']], 'source_range_us': window, 'source_context_range_us': context, 'expression_contexts': material.get('expression_contexts', []), 'source_show_mapping': mapping, 'target_material_duration_us': native_duration}
            works[key] = {**work, 'sample_id': sample, 'source_video': source['path']}
            groups[key] = [(binding, material, window, context)]
            show_frames[key] = {**frame, 'source_time_us': before}

    def shape(spec):
        if 'REDACTED_346' in spec:
            resolved = schema
            for part in spec['REDACTED_346'].removeprefix('REDACTED_341').split('/'):
                resolved = resolved[part.replace('REDACTED_342', '/').replace('REDACTED_343', 'REDACTED_344')]
            return shape(resolved)
        if 'enum' in spec:
            return spec['enum'][0]
        if 'anyOf' in spec:
            return shape(next((item for item in spec['anyOf'] if item.get('type') == 'null'), spec['anyOf'][0]))
        kind = spec.get('type')
        if isinstance(kind, list):
            kind = 'null' if 'null' in kind else kind[0]
        if kind == 'null':
            return None
        if kind == 'array':
            return []
        if kind == 'object':
            return {key: shape(spec['properties'][key]) for key in spec.get('required', [])}
        if kind == 'string':
            return ''
        if kind == 'boolean':
            return False
        return spec.get('minimum', 1 if 'REDACTED_494' in spec else 0)
    originals = _complete_original_scripts()
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for task_key, events in groups.items():
        work = works[task_key]
        sample = work['sample_id']
        if sample_ids is not None and sample not in sample_ids:
            continue
        source = Path(work['source_video'])
        if not source.is_absolute():
            source = ROOT / source
        first = min((window['start'] for _, _, window, _ in events))
        start = min((context['start'] for _, _, _, context in events))
        end = max((context['start'] + context['duration'] for _, _, _, context in events))
        if first <= start:
            continue
        folder = output / 'REDACTED_495' / task_key
        folder.mkdir(parents=True, exist_ok=True)
        if task_key in show_frames:
            frame = show_frames[task_key]
            picture, before = (Path(frame['path']), frame['source_time_us'])
            stat = picture.stat()
            if stat.st_size != frame['bytes'] or stat.st_mtime_ns != frame['modified_ns']:
                raise ValueError('REDACTED_496' + str(picture))
        else:
            probe = json.loads(subprocess.check_output(['ffprobe', 'REDACTED_192', 'error', 'REDACTED_203', 'REDACTED_204', 'REDACTED_497', f'REDACTED_498{end / 1000000.0}', 'REDACTED_206', 'REDACTED_207', 'REDACTED_492', 'REDACTED_209', 'json', str(source)]))
            times = [round(float(frame['best_effort_timestamp_time']) * 1000000.0) for frame in probe['frames']]
            before = max((time for time in times if start <= time < first))
            picture = folder / f'REDACTED_499{before}REDACTED_184'
            if not picture.is_file():
                subprocess.run(['ffmpeg', 'REDACTED_192', 'error', 'REDACTED_194', str(source), 'REDACTED_432', f'REDACTED_447{times.index(before)})', 'REDACTED_441', '1', 'REDACTED_500', str(picture)], check=True)
        contexts = {name for binding, _, _, _ in events for name in binding.get('expression_contexts', [])}
        candidate_ids = {entry['material_id'] for name in contexts for entries in catalog.get('expression_material_index', {}).get(name, {}).get('materials_by_kind', {}).values() for entry in entries if entry['material_id'] in materials}
        candidate_ids.update((material['material_id'] for _, material, _, _ in events))
        candidate_ids = sorted(candidate_ids)
        anchors = [{'anchor_id': f'REDACTED_501{index}', 'node_offset_start_us': window['start'] - start, 'node_offset_end_us': window['start'] + window['duration'] - start} for index, (_, _, window, _) in enumerate(events)]
        from scripts.aheng_editing_model import native_ordinary_caption_styles, compile_ordinary_caption_animations
        ordinary_styles = native_ordinary_caption_styles() if any((binding.get('text_role') == 'ordinary' for binding, _, _, _ in events)) else {}
        for index, (binding, _, _, _) in enumerate(events):
            if binding.get('observed_content'):
                anchors[index]['text'] = binding['observed_content']
        schema = _decision_schema(1, [], [''], semantic_anchor_ids=[row['anchor_id'] for row in anchors], local_material_ids=candidate_ids, visual_span_ids=['REDACTED_502'], ordinary_native_style_ids=list(ordinary_styles), ordinary_animation_style_ids=[key for key, value in ordinary_styles.items() if value.get('animation_references')])
        target = shape(schema)
        decision = shape(schema['properties']['decisions']['items'])
        decision['node'] = 0
        target['decisions'] = [decision]
        spec = schema['properties']['decisions']['items']['properties']['editing_material_bindings']['items']
        learned, mapping, compile_bindings = ([], [], [])
        for index, (binding, material, window, context) in enumerate(events):
            if binding.get('text_role') == 'ordinary':
                style_id = material['material_id'].removeprefix('REDACTED_235')
                target['ordinary_captions']['native_style_id'] = style_id.split('__', 1)[0]
                target['ordinary_captions']['animation_bindings'].append({'semantic_anchor_id': anchors[index]['anchor_id'], 'native_style_id': style_id})
                learned.extend(['/ordinary_captions/native_style_id', '/ordinary_captions/animation_bindings'])
                mapping.append({'method_event_id': binding['method_event_id'], 'source_range_us': window, 'target_range_us': {'start': window['start'] - start, 'duration': window['duration']}, 'material_id': material['material_id'], 'reference_evidence': binding})
                continue
            item = shape(spec)
            item.update(material_id=material['material_id'], semantic_anchor_id=anchors[index]['anchor_id'], visual_span_id='REDACTED_502', timing_basis='semantic_anchor')
            pointer = f"/decisions/0/editing_material_bindings/{len(decision['editing_material_bindings'])}"
            learned.extend((pointer + '/' + key for key in ('material_id', 'semantic_anchor_id')))
            if material['material_id'].startswith('REDACTED_200'):
                settings = material['clip_settings']
                item['sticker_placement'] = {'center_x': (settings.get('transform_x', 0) + 1) / 2, 'center_y': (1 - settings.get('transform_y', 0)) / 2, 'scale': settings.get('scale_x', 1), 'rotation': None, 'flip_horizontal': None, 'source_start_us': 0, 'motion_points': None, 'duration_us': binding.get('target_material_duration_us', window['duration'])}
                placement_fields = binding.get('supervised_placement_fields')
                if placement_fields is None:
                    learned.append(pointer + '/sticker_placement')
                else:
                    if not placement_fields or len(placement_fields) != len(set(placement_fields)) or set(placement_fields) - set(item['sticker_placement']):
                        raise ValueError('REDACTED_503')
                    learned.extend((pointer + '/sticker_placement/' + field for field in placement_fields))
            elif material['material_id'].startswith(('REDACTED_172', 'REDACTED_259')):
                item['sound_parameters'] = {'volume': None, 'source_offset_us': binding.get('material_source_offset_us', 0), 'duration_us': window['duration']}
                learned.extend((pointer + '/sound_parameters/' + key for key in ('source_offset_us', 'duration_us')))
            elif material['material_id'].startswith('REDACTED_222'):
                item['effect_duration_us'] = window['duration']
                learned.append(pointer + '/effect_duration_us')
                if binding.get('effect_parameters') is not None:
                    item['effect_parameters'] = binding['effect_parameters']
                    learned.append(pointer + '/effect_parameters')
            elif material['material_id'].startswith('REDACTED_235'):
                text = str(binding.get('observed_content') or '').strip()
                if not text:
                    raise ValueError('REDACTED_504' + binding['method_event_id'])
                item.update(effect_caption_text=text, text_duration_us=window['duration'], text_display_scope='semantic_anchor')
                learned.extend((pointer + '/' + key for key in ('effect_caption_text', 'text_duration_us')))
            else:
                raise ValueError('REDACTED_505' + material['material_id'])
            decision['editing_material_bindings'].append(item)
            compile_bindings.append({**item, 'anchor_offset_us': anchors[index]['node_offset_start_us']})
            mapping.append({'method_event_id': binding['method_event_id'], 'source_range_us': window, 'target_range_us': {'start': window['start'] - start, 'duration': binding.get('target_material_duration_us', window['duration'])}, 'material_id': material['material_id'], 'reference_evidence': binding})
        Draft202012Validator(schema).validate(target)
        resolved = resolve_explicit_editing_cues(_production_config(), [{'voice': {'duration_us': end - start}, 'editing_material_bindings': compile_bindings}])
        operations = compile_native_packaging_operations({'canvas_config': {'width': 1080, 'height': 1920}, 'fps': 30, 'duration': end - start, 'materials': {}, 'tracks': []}, {key: resolved[key] for key in ('sfx', 'stickers', 'effects')}, [{'start_us': 0, 'end_us': end - start, 'duration_us': end - start}])
        actual = sorted(((segment['target_timerange']['start'], segment['target_timerange']['duration']) for op in operations if op['op'] == 'append' and op['path'] == '/tracks' for segment in op['value']['segments']))
        if resolved['effect_captions']:
            from scripts.jianying.plan_builder import _resolve_runtime, apply_native_styled_texts
            factory, draft = _resolve_runtime()
            project = object.__new__(factory)
            project.script = draft.ScriptFile(1080, 1920, 30, False)
            project._cloud_text_patches = {}
            applied = apply_native_styled_texts(project, draft, resolved['effect_captions'], [{'start_us': 0, 'end_us': end - start, 'duration_us': end - start}])
            actual = sorted(actual + [(row['start_us'], row['duration_us']) for row in applied])
        if target['ordinary_captions']['animation_bindings']:
            from scripts.aheng_execution import apply_native_ordinary_caption_style
            from scripts.jianying.plan_builder import _resolve_runtime, ordinary_caption_piece_spec, ordinary_caption_native_kwargs, apply_native_text_animations
            _, draft = _resolve_runtime()
            selected = compile_ordinary_caption_animations(target['ordinary_captions'], [anchors], ordinary_styles)
            caption_spec = apply_native_ordinary_caption_style({}, selected)
            for animation in selected['animation_bindings']:
                anchor = next((a for a in anchors if a['anchor_id'] == animation['semantic_anchor_id']))
                left, right = (anchor['node_offset_start_us'], anchor['node_offset_end_us'])
                piece = ordinary_caption_piece_spec(caption_spec, 0, left, right)
                segment = draft.TextSegment(anchor['text'], draft.Timerange(left, right - left), style=draft.TextStyle(**piece['style']), **ordinary_caption_native_kwargs(piece, ROOT, draft))
                apply_native_text_animations(segment, piece, right - left, draft, base_dir=ROOT, fit_caption_window=True)
                exported = segment.export_json()
                actual.append((exported['target_timerange']['start'], exported['target_timerange']['duration']))
            actual.sort()
        expected = sorted(((row['target_range_us']['start'], row['target_range_us']['duration']) for row in mapping))
        if actual != expected:
            raise ValueError(f'REDACTED_506{task_key}: {actual} != {expected}')
        previews = [row for row in material_visual_previews(catalog, set(candidate_ids)) if row.get('kind') != 'reference_usage_context']
        image_paths = [picture]
        for preview in previews:
            path = Path(preview['image_path'])
            if path not in image_paths:
                image_paths.append(path)
            preview['image_number'] = image_paths.index(path) + 1
        payload = {'editing_runtime': 'jianying_local', 'current_content_package': {'complete_continuous_original_script': '\n'.join((item['text'] for item in show_dialogues[sample])) if sample in show_dialogues else originals.get(sample, ''), **({'observed_reference_context': work['context_transcript']} if work.get('context_transcript') else {}), 'source_range_us': {'start': start, 'duration': end - start}, **({'current_dialogue_segments': [item for item in show_dialogues[sample] if item['start_us'] < end and item['end_us'] > start]} if sample in show_dialogues else {})}, 'current_nodes': [{'node': 0, 'text': '', 'voice_duration_us': end - start, 'semantic_anchors': anchors, 'visual_evidence': {'image_number': 1, 'source_time_us': before, 'timeline_start_us': 0, 'timeline_end_us': end - start, 'selected_visual_spans': [{'visual_span_id': 'REDACTED_502', 'source_path': str(source), 'source_start_us': start, 'source_end_us': end, 'timeline_start_us': 0, 'timeline_end_us': end - start}]}, 'visible_span_bindings': [{'visual_span_id': 'REDACTED_502', 'timeline_start_us': 0, 'timeline_end_us': end - start, 'node_offset_start_us': 0, 'node_offset_end_us': end - start}]}], **({'ordinary_caption_native_styles': ordinary_styles} if ordinary_styles else {}), 'executable_local_materials': candidate_ids, 'REDACTED_507': model_executable_materials(catalog, candidate_ids), 'material_visual_previews': previews, 'learned_complete_timeline_examples': []}
        task = {'decision_stage': 'content_package_packaging', 'production_consumer': 'scripts.aheng_editing_model.decide_content_package_editing', 'original_prompt': 'REDACTED_508' + json.dumps(payload, ensure_ascii=False), 'original_images': [{'path': str(path), 'bytes': path.stat().st_size, 'modified_ns': path.stat().st_mtime_ns} for path in image_paths], 'output_schema': schema, 'decision_target': target, 'supervised_output_fields': learned, 'supervision_modality': 'image_conditioned_decision', 'provided_inputs': {'semantic_anchors': 'measured_original_event_windows'}, 'timing_supervision': {'scope': 'material_selection_at_given_event_windows', 'target_event_windows_in_input': True, 'autonomous_trigger_selection_supervised': False, 'reviewed_empty_windows': []}, 'trained_decisions': ['material_selection_at_provided_anchors'] + (['ordinary_caption_style_and_phrase_animation'] if ordinary_styles else []) + (['material_source_range'] if any(('/sound_parameters/' in field for field in learned)) else []) + (['observed_display_text', 'observed_display_duration'] if any((field.endswith('/effect_caption_text') for field in learned)) else []) + (['observed_placement_fields'] if any(('/sticker_placement' in field for field in learned)) else []) + (['observed_effect_duration'] if any((field.endswith('/effect_duration_us') for field in learned)) else [])}
        messages, projection = production_training_messages(task)
        rows.append({'sample_id': task_key + 'REDACTED_509', 'package_id': sample, 'reference_id': sample, 'source_kind': 'published_reference', 'status': 'published_reference_decision', 'editing_family': 'goal_directed', 'decision_stage': task['decision_stage'], 'reference_source_identity': {'path': str(source), 'bytes': source.stat().st_size, 'modified_ns': source.stat().st_mtime_ns}, 'complete_reference': work, 'source_mapping': mapping, 'stage_training_task': task, 'messages': messages, 'input_projection': projection, 'compiled_event_ranges': actual, 'input_picture_precedes_target_events': True, 'target_basis': 'REDACTED_510', 'unobserved_output_fields': 'REDACTED_511'})
    path = output / 'REDACTED_512'
    if sample_ids is not None:
        if not rows:
            raise ValueError('REDACTED_513')
        existing = load_jsonl(path) if path.is_file() else []
        rows = [row for row in existing if row['reference_id'] not in sample_ids] + rows
    write_jsonl(path, rows)
    return {'output': str(path), 'reference_works': len({r['reference_id'] for r in rows}), 'training_tasks': len(rows), 'material_decisions': sum((len(r['source_mapping']) for r in rows))}

def main() -> int:
    parser = argparse.ArgumentParser(description='REDACTED_514')
    parser.add_argument('REDACTED_515', type=Path, nargs='+', default=[DEFAULT_METRICS, *DEFAULT_ADDITIONAL_METRICS])
    parser.add_argument('REDACTED_516', type=Path, nargs='+', default=[DEFAULT_TIMELINE, *DEFAULT_ADDITIONAL_TIMELINES])
    parser.add_argument('REDACTED_517', type=Path, nargs='+', default=list(DEFAULT_FRAME_EVENTS))
    parser.add_argument('REDACTED_518', type=Path, nargs='+', default=list(DEFAULT_AUDIO_EVENTS))
    parser.add_argument('REDACTED_519', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('REDACTED_520', type=Path, help='REDACTED_521')
    parser.add_argument('REDACTED_522', type=Path, help='REDACTED_523')
    parser.add_argument('REDACTED_524', help='REDACTED_525')
    parser.add_argument('REDACTED_526', action='store_true', help='REDACTED_527')
    parser.add_argument('REDACTED_528', action='append', help='REDACTED_529')
    parser.add_argument('REDACTED_530', action='store_true', help='REDACTED_531')
    parser.add_argument('REDACTED_532', type=Path, help='REDACTED_533')
    parser.add_argument('REDACTED_534', action='store_true', help='REDACTED_535')
    parser.add_argument('REDACTED_536', type=Path, default=DEFAULT_OUTPUT, help='REDACTED_537')
    parser.add_argument('REDACTED_538', type=Path, action='append', default=[], help='REDACTED_539')
    parser.add_argument('REDACTED_540', type=Path, action='append', default=[], help='REDACTED_541')
    parser.add_argument('REDACTED_542', type=Path, default=None, help='REDACTED_543')
    parser.add_argument('REDACTED_544', type=Path, action='append', default=[], help='REDACTED_545')
    parser.add_argument('REDACTED_546', 'REDACTED_547', type=Path, nargs=2, action='append', default=[], metavar=('PACKAGE', 'RESPONSE'), help='REDACTED_548')
    parser.add_argument('REDACTED_549', action='store_true', help='REDACTED_550')
    parser.add_argument('REDACTED_551', action='store_true', help='REDACTED_552')
    parser.add_argument('REDACTED_553', nargs=3, action='append', default=[], metavar=('PACKAGE', 'SLOT', 'TRANSACTION'), help='REDACTED_554')
    parser.add_argument('REDACTED_555', default='')
    parser.add_argument('REDACTED_556', default='')
    parser.add_argument('REDACTED_557', type=Path, nargs=2, action='append', default=[], metavar=('PACKAGE', 'REVIEW'), help='REDACTED_558')
    args = parser.parse_args()
    if args.message_edit_annotations:
        if not args.message_edit_frames:
            parser.error('REDACTED_559')
        print(json.dumps(build_message_edit_training(args.message_edit_annotations, args.message_edit_frames, args.output), ensure_ascii=False))
        return 0
    if args.show_reference_decisions:
        print(json.dumps(build_show_reference_decisions(args.show_reference_decisions, args.output), ensure_ascii=False))
        return 0
    if args.reference_packaging:
        print(json.dumps(build_reference_packaging_decisions(args.reference_assets, args.output, sample_ids=set(args.reference_sample_id) if args.reference_sample_id else None), ensure_ascii=False))
        return 0
    if args.reference_sequences:
        print(json.dumps(build_reference_sequence_training(args.reference_assets, args.output, args.reference_clip_cache), ensure_ascii=False))
        return 0
    if args.reference_visual:
        print(json.dumps(build_reference_visual_training(args.reference_assets, args.output), ensure_ascii=False))
        return 0
    if args.production_package or args.production_show_run or args.production_packaging_response or args.production_edited_draft or args.production_frozen_corpus or args.production_sound_review:
        if args.production_state is None:
            from scripts.content_package_gate import DEFAULT_STATE_PATH
            args.production_state = DEFAULT_STATE_PATH
        print(json.dumps(production_editing_examples(args.production_package, args.production_state, args.output, args.production_show_run, args.production_packaging_response, args.production_edited_draft, args.edit_feedback_source, args.edit_feedback_quote, args.production_frozen_corpus, args.production_sound_review), ensure_ascii=False))
        return 0
    if args.refresh_materials:
        print(json.dumps(refresh_executable_materials(args.output), ensure_ascii=False))
        return 0
    if args.refresh_transitions:
        print(json.dumps(refresh_native_transitions(args.output), ensure_ascii=False))
        return 0
    manifest = build(args.metrics, args.timeline, args.output, args.frame_events, args.audio_events)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
