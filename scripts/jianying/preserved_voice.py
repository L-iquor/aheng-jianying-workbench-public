from __future__ import annotations
import copy
import json
from pathlib import Path
from typing import Any

def _completed_frame_voice(document, result):
    from .plan_builder import ProjectControlError, reiyo_native_state
    from .reiyo_frame_clock import FrameClock
    receipt = result.get('native_frame_realization')
    if receipt is None:
        return None
    if receipt.get('version') not in (1, 2) or receipt.get('method') != 'explicit_rational_ceiling_frame_boundaries' or receipt.get('speech_selected_samples_preserved') is not True or (receipt.get('speech_renderable_samples_preserved') is not True):
        raise ProjectControlError('REDACTED_11492')
    expected = result.get('expression_native_build', {}).get('expected_native_state', {})
    clock = FrameClock(receipt['fps'], receipt.get('frame_extensions', ()))
    if not expected or FrameClock(expected['fps']).fps != clock.fps:
        raise ProjectControlError('REDACTED_11493')
    before = [row for row in expected['segments'] if row['track'] == 'REDACTED_10876']
    voice_document = {**document, 'tracks': [track for track in document.get('tracks', []) if track.get('name') == 'REDACTED_10876']}
    actual = reiyo_native_state(voice_document)['segments']
    if not before or before != actual:
        raise ProjectControlError('REDACTED_11494')
    return {'clock': clock, 'REDACTED_1527': receipt}

def completed_original_voice_assets(plan: dict[str, Any], *, record=None, inspecting_asset: bool=False) -> dict[int, dict[str, Any]]:
    from .plan_builder import ProjectControlError, _preserved_file_identity, MEDIA_BOUNDARY_TOLERANCE_US, reiyo_voice_effect_intervals, _reiyo_native_float32
    try:
        from scripts import content_package_gate as gate
        from scripts.aheng_stage_contracts import is_bgm_refresh_operation, assert_bgm_refresh_plan
    except ImportError:
        import content_package_gate as gate
        from aheng_stage_contracts import is_bgm_refresh_operation, assert_bgm_refresh_plan
    package = plan.get('package', {})
    root = Path(str(package.get('root', ''))).resolve()
    slot = str(package.get('slot', ''))
    record = record if record is not None else gate._registered_package(gate.load_state(), root)
    if not is_bgm_refresh_operation(record.get('current_operation', {}), [slot]):
        return {}
    original_nodes = {i: node for i, node in enumerate(plan.get('nodes', [])) if node.get('voice', {}).get('mode') == 'original'}
    if not original_nodes:
        return {}
    registered = record.get('evidence', {}).get('jianying_projects', {}).get(slot)
    if not registered:
        return {}
    if assert_bgm_refresh_plan(root, slot) != plan:
        raise ProjectControlError('REDACTED_11495')
    try:
        pending_native = gate._pending_native_materialization(record, slot)
    except gate.NativeMaterializationIdentityMismatch:
        pending_native = None
    if pending_native is not None:
        return {}

    def read_bound(identity, label):
        path = Path(str(identity.get('path', '')))
        if not path.is_file() or _preserved_file_identity(path) != identity:
            raise ProjectControlError(f'REDACTED_11496{label}REDACTED_11497{path}')
        return json.loads(path.read_text(encoding='utf-8-sig'))
    artifacts = registered.get('artifacts', {})
    if not inspecting_asset:
        for identity in artifacts.values():
            path = Path(str(identity.get('path', '')))
            if not path.is_file() or _preserved_file_identity(path) != identity:
                raise ProjectControlError(f'REDACTED_11498{path}')
    document = json.loads(Path(artifacts['draft_info.json']['path']).read_text(encoding='utf-8-sig'))
    transaction = registered.get('transaction', {})
    directory = Path(str(transaction.get('path', '')))
    manifest = read_bound({'path': str((directory / 'manifest.json').resolve()), 'bytes': transaction.get('manifest_bytes'), 'modified_ns': transaction.get('manifest_modified_ns')}, 'REDACTED_11499')
    if manifest.get('status') != 'committed' or Path(str(manifest.get('draft_dir', ''))).resolve() != Path(registered['path']).resolve():
        raise ProjectControlError('REDACTED_11500')
    result = json.loads((directory / 'build_result.json').read_text(encoding='utf-8-sig'))
    if result.get('plan') != registered.get('plan') or Path(str(result.get('draft_path', ''))).resolve() != Path(registered['path']).resolve() or Path(str(result.get('plan', {}).get('path', ''))).resolve() != root / 'REDACTED_2897' / f'{slot}REDACTED_454':
        raise ProjectControlError('REDACTED_11501')
    tracks = [track for track in document.get('tracks', []) if track.get('name') == 'REDACTED_10876']
    if len(tracks) != 1:
        raise ProjectControlError('REDACTED_11502')
    audio_materials = {row['id']: row for row in document.get('materials', {}).get('audios', [])}
    node_ranges = {row['node']: row for row in result.get('node_ranges', [])}
    audits = {row['node']: row for row in result.get('original_voice_onset_audits', [])}
    program = plan.get('audio_program', {}).get('segments', [])
    frame_voice = _completed_frame_voice(document, result)
    retained = {}
    for index, node in original_nodes.items():
        segment = program[index]
        start, duration = (int(segment['timeline_start_us']), int(segment['timeline_end_us']) - int(segment['timeline_start_us']))
        previous = node_ranges.get(index, {})
        if any((previous.get(key) != value for key, value in {'start_us': start, 'duration_us': duration, 'voice_mode': 'original', 'text': node['text']}.items())):
            raise ProjectControlError(f'{slot}/{index}REDACTED_11503')
        authored_ranges = [{'start': start, 'duration': duration}]
        if frame_voice:
            authored_ranges = [{'start': row['start_us'], 'duration': row['end_us'] - row['start_us']} for row in reiyo_voice_effect_intervals(plan, start, start + duration)]
        native_ranges = [frame_voice['clock'].span(row) for row in authored_ranges] if frame_voice else authored_ranges
        matches = []
        source_parts = []
        for authored_range, native_range in zip(authored_ranges, native_ranges):
            selected = [row for row in tracks[0]['segments'] if row.get('target_timerange') == native_range]
            if len(selected) != 1:
                raise ProjectControlError(f'{slot}/{index}REDACTED_11504')
            matches.extend(selected)
            if frame_voice:
                mappings = [row for row in frame_voice['REDACTED_1527']['segments'] if row['track'] == 'REDACTED_10876' and row['authored_target'] == authored_range and (row['native_target'] == native_range)]
                if len(mappings) != 1 or mappings[0]['native_source'] != selected[0].get('source_timerange'):
                    raise ProjectControlError(f'{slot}/{index}REDACTED_11505')
                source_parts.append(mappings[0]['authored_source'])
        if any((_reiyo_native_float32(row.get('speed')) != _reiyo_native_float32(segment['playback_rate']) for row in matches)):
            raise ProjectControlError(f'{slot}/{index}REDACTED_11506')
        track = matches[0]
        material = audio_materials[track['material_id']]
        audio = Path(material['path']).resolve()
        if any((Path(audio_materials[row['material_id']]['path']).resolve() != audio for row in matches)):
            raise ProjectControlError(f'{slot}/{index}REDACTED_11507')
        if audio.parent.name == 'REDACTED_8511':
            from .voice_treatment import treated_voice_source
            untreated = treated_voice_source(audio)
            if untreated is None:
                raise ProjectControlError(f'{slot}/{index}REDACTED_11508')
            audio = untreated
        audit = audits.get(index, {})
        identity = _preserved_file_identity(audio)
        if audit.get('passed') is not True or any((audit.get(k) != v for k, v in identity.items())):
            raise ProjectControlError(f'{slot}/{index}REDACTED_11509')
        receipt = json.loads((audio.parent / 'voice.json').read_text(encoding='utf-8-sig'))
        voice = node['voice']
        ranges = [{k: int(row[k]) for k in ('source_start_us', 'source_end_us')} for row in voice['source_ranges']]
        source_duration = sum((row['source_end_us'] - row['source_start_us'] for row in ranges))
        extraction = receipt.get('input', {})
        if receipt.get('audio') != identity or extraction.get('source') != _preserved_file_identity(Path(voice['path'])) or extraction.get('ranges') != ranges or (extraction.get('duration_us') != source_duration):
            raise ProjectControlError(f'{slot}/{index}REDACTED_11510')
        actual_source = track.get('source_timerange', {})
        expected_duration = min(source_duration, int(material['duration']))
        if frame_voice:
            import wave
            from fractions import Fraction
            with wave.open(str(audio), 'rb') as stream:
                pcm_duration = round(Fraction(stream.getnframes() * 1000000, stream.getframerate()))
            expected_duration = min(source_duration, pcm_duration)
            cursor = 0
            for part in source_parts:
                if not isinstance(part, dict) or part.get('start') != cursor or part.get('duration', 0) <= 0:
                    raise ProjectControlError(f'{slot}/{index}REDACTED_11511')
                cursor += part['duration']
            actual_source = {'start': 0, 'duration': cursor}
        if int(actual_source.get('start', -1)) != 0 or abs(int(actual_source.get('duration', -1)) - expected_duration) > MEDIA_BOUNDARY_TOLERANCE_US or source_duration - expected_duration > MEDIA_BOUNDARY_TOLERANCE_US:
            raise ProjectControlError(f'{slot}/{index}REDACTED_11512')
        inherited = copy.deepcopy(audit)
        inherited.update(validation_scope='unchanged_completed_original_voice', reused_from_project=registered['name'], current_onset_revalidated=False)
        if frame_voice:
            inherited['native_frame_reuse'] = {'fps': str(frame_voice['clock'].fps), 'native_segments': len(matches), 'authored_source_duration_us': actual_source['duration'], 'saved_voice_projection_unchanged': True, 'REDACTED_11513': False, 'unchanged_source_and_wav_identity_checked': True}
        retained[index] = {'audio': identity, 'audit': inherited, 'source_duration_us': actual_source['duration']}
    return retained

def completed_voice_asset_is_current(path: Path) -> bool:
    if path.parent.parent.name != 'REDACTED_8512' or len(path.parents) < 5:
        return False
    root = path.resolve().parents[4]
    try:
        from scripts import content_package_gate as gate
        from scripts.aheng_stage_contracts import is_bgm_refresh_operation
    except ImportError:
        import content_package_gate as gate
        from aheng_stage_contracts import is_bgm_refresh_operation
    try:
        record = gate._registered_package(gate.load_state(), root)
        operation = record.get('current_operation', {})
        slots = operation.get('scope_slots', [])
        if not is_bgm_refresh_operation(operation, slots):
            return False
        for slot in slots:
            plan = json.loads((root / 'REDACTED_2897' / f'{slot}REDACTED_454').read_text(encoding='utf-8-sig'))
            registered = record.get('evidence', {}).get('jianying_projects', {}).get(slot, {})
            result_path = Path(str(registered.get('transaction', {}).get('path', ''))) / 'build_result.json'
            if not result_path.is_file():
                continue
            result = json.loads(result_path.read_text(encoding='utf-8-sig'))
            if not any((Path(str(row.get('path', ''))).resolve() == path.resolve() for row in result.get('original_voice_onset_audits', []))):
                continue
            assets = completed_original_voice_assets(plan, record=record, inspecting_asset=True)
            if any((Path(asset['audio']['path']).resolve() == path.resolve() for asset in assets.values())):
                return True
    except (OSError, ValueError, RuntimeError, KeyError):
        return False
    return False
