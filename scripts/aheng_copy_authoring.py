from __future__ import annotations
import copy
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
from contextlib import ExitStack
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Sequence
import psutil
try:
    from scripts.aheng_writing_contract import WritingBoundary, is_writing_work
except ImportError:
    from aheng_writing_contract import WritingBoundary, is_writing_work
COPY_VERSION = 6
CONTRACT_VERSION = 'REDACTED_1559'
JsonObject = dict[str, Any]

class AuthoringError(ValueError):
    pass

def _model_timeout_error(stderr_path: Path) -> str:
    with stderr_path.open('rb') as log:
        log.seek(max(0, stderr_path.stat().st_size - 16000))
        tail = log.read().decode('utf-8', errors='replace')
    if re.search('REDACTED_1560', tail, re.M):
        return 'REDACTED_1561'
    return 'timeout'
_UNSUPPORTED_STRICT_SCHEMA_KEYWORDS = {'allOf', 'oneOf', 'not', 'REDACTED_1562', 'REDACTED_1563', 'if', 'then', 'else', 'REDACTED_1564', 'contains', 'REDACTED_1565', 'REDACTED_1566', 'REDACTED_1567', 'REDACTED_1568'}

def validate_codex_strict_output_schema(schema: JsonObject) -> None:
    if not isinstance(schema, dict) or schema.get('type') != 'object' or 'anyOf' in schema:
        raise AuthoringError('REDACTED_1569')
    totals = {'properties': 0, 'enum_values': 0}

    def visit(node: Any, path: str, depth: int) -> None:
        if not isinstance(node, dict):
            raise AuthoringError(f'REDACTED_1570{path}')
        unsupported = sorted(_UNSUPPORTED_STRICT_SCHEMA_KEYWORDS & set(node))
        if unsupported:
            raise AuthoringError(f'REDACTED_1571{path}.{unsupported[0]}')
        if depth > 10:
            raise AuthoringError(f'REDACTED_1572{path}')
        node_type = node.get('type')
        if node_type is None and 'REDACTED_1573' not in node and ('anyOf' not in node):
            raise AuthoringError(f'REDACTED_1574{path}')
        if node_type == 'object':
            properties = node.get('properties')
            required = node.get('required')
            if not isinstance(properties, dict):
                raise AuthoringError(f'REDACTED_1575{path}')
            if node.get('REDACTED_11') is not False:
                raise AuthoringError(f'REDACTED_1576{path}')
            if not isinstance(required, list) or set(required) != set(properties):
                raise AuthoringError(f'REDACTED_1577{path}')
            totals['properties'] += len(properties)
            for name, child in properties.items():
                visit(child, f'{path}REDACTED_1578{name}', depth + 1)
        definitions = node.get('REDACTED_1579')
        if definitions is not None:
            if not isinstance(definitions, dict):
                raise AuthoringError(f'REDACTED_1580{path}')
            for name, child in definitions.items():
                visit(child, f'{path}REDACTED_1581{name}', depth + 1)
        items = node.get('items')
        if items is not None:
            visit(items, f'{path}REDACTED_1582', depth + 1)
        alternatives = node.get('anyOf')
        if alternatives is not None:
            if not isinstance(alternatives, list) or not alternatives:
                raise AuthoringError(f'REDACTED_1583{path}')
            for index, child in enumerate(alternatives):
                visit(child, f'{path}REDACTED_1584{index}]', depth + 1)
        enum_values = node.get('enum')
        if enum_values is not None:
            if not isinstance(enum_values, list) or not enum_values:
                raise AuthoringError(f'REDACTED_1585{path}')
            totals['enum_values'] += len(enum_values)
    visit(schema, 'schema', 1)
    if totals['properties'] > 5000:
        raise AuthoringError('REDACTED_1586')
    if totals['enum_values'] > 1000:
        raise AuthoringError('REDACTED_1587')

def _parse_response_object(raw: str) -> JsonObject:
    raw = raw.strip()
    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        start = raw.find('REDACTED_1588')
        if start < 0:
            raise AuthoringError('REDACTED_1589')
        try:
            result, end = json.JSONDecoder().raw_decode(raw[start:])
        except json.JSONDecodeError as exc:
            tail = raw[start:]
            if exc.pos != len(tail):
                raise AuthoringError('REDACTED_1589') from exc
            stack: list[str] = []
            quoted = escaped = False
            for char in tail:
                if quoted:
                    if escaped:
                        escaped = False
                    elif char == '\\':
                        escaped = True
                    elif char == 'REDACTED_656':
                        quoted = False
                elif char == 'REDACTED_656':
                    quoted = True
                elif char in 'REDACTED_1590':
                    stack.append('REDACTED_1591' if char == 'REDACTED_1588' else ']')
                elif char in 'REDACTED_1592':
                    if not stack or stack.pop() != char:
                        raise AuthoringError('REDACTED_1593') from exc
            if quoted or not stack:
                raise AuthoringError('REDACTED_1589') from exc
            try:
                result = json.loads(tail + ''.join(reversed(stack)))
            except json.JSONDecodeError as repair_error:
                raise AuthoringError('REDACTED_1589') from repair_error
            end = len(tail)
        if raw[start + end:].strip().strip('REDACTED_1594').strip():
            raise AuthoringError('REDACTED_1589')
    if not isinstance(result, dict):
        raise AuthoringError('REDACTED_1595')
    return result

def _exact_keys(value: Any, keys: set[str], label: str) -> JsonObject:
    if not isinstance(value, dict) or set(value) != keys:
        raise AuthoringError(f'{label}REDACTED_1596{sorted(keys)}')
    return value

def _nonempty(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AuthoringError(f'{label}REDACTED_1597')
    return value

def _integer(value: Any, label: str, minimum: int=0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise AuthoringError(f'{label}REDACTED_1598{minimum}REDACTED_1599')
    return value

def visible_text(text: str) -> str:
    return re.sub('REDACTED_1600', '', text)

def primary_reference(story: JsonObject, corpus_loader: Callable[[], dict[str, dict[int, str]]]) -> JsonObject:
    source = story.get('writing_context', {}).get('reference_story_model', {}).get('source', {})
    sample_id = str(story.get('language_reference_sample_id', '')).strip()
    if sample_id or source.get('kind') == 'zigou':
        sample_id = sample_id or str(source.get('sample_id', '')).strip()
        rows = corpus_loader().get(sample_id)
        if isinstance(rows, dict) and rows:
            positions = sorted(rows)
            if positions != list(range(1, len(rows) + 1)):
                raise AuthoringError(f'REDACTED_1601{sample_id}')
            lines = [_nonempty(rows[i], f'REDACTED_1602{i}REDACTED_1603') for i in positions]
        else:
            model = story.get('writing_context', {}).get('reference_story_model', {})
            model_source = model.get('source', {}) if isinstance(model, dict) else {}
            sequence = model.get('full_sequence', []) if isinstance(model, dict) else []
            if not isinstance(model_source, dict) or str(model_source.get('sample_id', '')) != sample_id or (not isinstance(sequence, list)) or (not sequence):
                raise AuthoringError(f'REDACTED_1604{sample_id!r}')
            positions = [_integer(row.get('source_position'), 'REDACTED_1605', 1) for row in sequence if isinstance(row, dict)]
            if positions != list(range(1, len(sequence) + 1)):
                raise AuthoringError(f'REDACTED_1601{sample_id}')
            lines = [_nonempty(row.get('source_line'), f'REDACTED_1602{position}REDACTED_1603') for position, row in zip(positions, sequence, strict=True)]
        return {'source_kind': 'corpus', 'sample_id': sample_id, 'lines': lines}
    if source.get('kind') == 'user_reference_video':
        rows = source.get('transcript_lines')
        if not isinstance(rows, list) or not rows:
            raise AuthoringError('REDACTED_1606')
        lines = [_nonempty(line, 'REDACTED_1607') for line in rows]
        locator = _nonempty(source.get('public_locator'), 'REDACTED_1608')
        return {'source_kind': 'user_reference', 'sample_id': locator, 'lines': lines}
    raise AuthoringError('REDACTED_1609')

def voice_mode(story: JsonObject, event: JsonObject) -> str:
    if event.get('evidence_mode') == 'original_event' and event.get('event_type') == 'speech_action':
        return 'original'
    source_kind = story.get('writing_context', {}).get('reference_story_model', {}).get('source', {}).get('kind')
    if story.get('conversion_mode') == 'no_narration_reference' and event.get('event_type') == 'visual_action' and (source_kind == 'user_reference_video'):
        return 'silent'
    return 'tts'

def request_from_story(story: JsonObject, reference: JsonObject, caption_max_chars: int=11, *, creative_input: JsonObject | None=None) -> JsonObject:
    events = story.get('writing_context', {}).get('event_spine')
    if not isinstance(events, list) or not events:
        raise AuthoringError('REDACTED_1610')
    nodes: list[JsonObject] = []
    seen: set[str] = set()
    for event in events:
        event_id = _nonempty(event.get('event_id'), 'event_id')
        if event_id in seen:
            raise AuthoringError(f'REDACTED_1611{event_id}')
        seen.add(event_id)
        mode = voice_mode(story, event)
        if mode == 'silent':
            raise AuthoringError('REDACTED_1612')
        refs = event.get('evidence_refs', [])
        if not isinstance(refs, list) or not refs or (not all((isinstance(x, str) and x for x in refs))):
            raise AuthoringError(f'REDACTED_1613{event_id}REDACTED_1614')
        node: JsonObject = {'event_id': event_id, 'voice_mode': mode, 'evidence_refs': list(refs)}
        if mode == 'original':
            node['verbatim_text'] = _nonempty(event.get('statement'), 'REDACTED_1615')
            speaker_line_id = _nonempty(event.get('speaker_line_id'), 'REDACTED_1616')
            speech_role = str(event.get('speech_role', '')).strip() or 'REDACTED_1617'
            node['speaker_line_id'] = speaker_line_id
            node['speech_role'] = speech_role
            node['speaker'] = f'{speech_role}:{speaker_line_id}'
        else:
            node['corresponding_text'] = _nonempty(event.get('statement'), 'REDACTED_1618')
            if event.get('delivery_origin') == 'transcript_tts':
                node['source_transcript'] = _nonempty(event.get('statement'), 'REDACTED_1619')
            node['speaker'] = 'REDACTED_1620'
        node['speech_act'] = 'original_one_take' if mode == 'original' and story.get('conversion_mode') == 'one_take_quick' else 'original' if mode == 'original' else 'tts'
        nodes.append(node)
    route = story.get('delivery_story', {}).get('voice_route')
    actual_modes = {node['voice_mode'] for node in nodes}
    expected_route = 'original_only' if actual_modes == {'original'} else 'tts_only' if actual_modes == {'tts'} else 'mixed_original_tts'
    if route != expected_route:
        raise AuthoringError('REDACTED_1621')
    request = {'contract_version': CONTRACT_VERSION, 'story_id': _nonempty(story.get('story_id'), 'story_id'), 'brand': str(story.get('brand', '')), 'duration_estimate_seconds': story.get('duration_estimate_seconds'), 'conversion_mode': str(story.get('conversion_mode', '')), 'voice_route': route, 'reference_input': copy.deepcopy(reference), 'voice_events': nodes, 'caption_max_chars': _integer(caption_max_chars, 'caption_max_chars', 1), 'minimum_overlays': 0 if story.get('conversion_mode') == 'one_take_quick' or story.get('packaging_owner') == 'execution' else 4, 'packaging_owner': story.get('packaging_owner', 'copy')}
    if creative_input is not None:
        try:
            try:
                from scripts.aheng_creative_authoring import normalize_creative_input
            except ImportError:
                from aheng_creative_authoring import normalize_creative_input
            request['creative_input'] = normalize_creative_input(creative_input)
        except ValueError as exc:
            raise AuthoringError(str(exc)) from exc
    return request

def compile_copy(request: JsonObject, script: str, layout: JsonObject, *, resolved_voice_sequence: list[JsonObject] | None=None) -> JsonObject:
    try:
        from scripts.commercial_copy import caption_visible_text
    except ImportError:
        from commercial_copy import caption_visible_text
    _nonempty(script, 'REDACTED_1622')
    _exact_keys(layout, {'beats', 'overlays'}, 'REDACTED_1623')
    rows = layout['beats']
    nodes = request['voice_events']
    if not isinstance(rows, list) or len(rows) != len(nodes):
        raise AuthoringError('REDACTED_1624')
    beats = []
    for index, (row, node) in enumerate(zip(rows, nodes, strict=True)):
        _exact_keys(row, {'event_id', 'caption_units'}, f'REDACTED_1625{index}]')
        if row['event_id'] != node['event_id']:
            raise AuthoringError('REDACTED_1626')
        pieces = row['caption_units']
        if not isinstance(pieces, list) or not pieces:
            raise AuthoringError('REDACTED_1627')
        for piece in pieces:
            _nonempty(piece, 'REDACTED_1628')
            if not 1 <= len(caption_visible_text(piece)) <= request['caption_max_chars']:
                raise AuthoringError('REDACTED_1629')
        text = ''.join(pieces)
        if node['voice_mode'] == 'original' and text != node['verbatim_text']:
            raise AuthoringError(f"REDACTED_1630{node['event_id']}")
        beats.append({'event_id': node['event_id'], 'text': text, 'speaker': node['speaker'], 'voice_mode': node['voice_mode'], 'evidence_refs': list(node['evidence_refs']), 'speech_act': node['speech_act'], 'caption_units': list(pieces)})
    if ''.join((beat['text'] for beat in beats)) != script:
        raise AuthoringError('REDACTED_1631')
    overlays = layout['overlays']
    if not isinstance(overlays, list):
        raise AuthoringError('REDACTED_1632')
    if len(overlays) < request['minimum_overlays']:
        raise AuthoringError('REDACTED_1633')
    previous: dict[int, int] = {}
    for item in overlays:
        _exact_keys(item, {'beat_index', 'text', 'caption_unit_start', 'caption_unit_end'}, 'overlay')
        index = _integer(item['beat_index'], 'beat_index')
        if index >= len(beats):
            raise AuthoringError('REDACTED_1634')
        start = _integer(item['caption_unit_start'], 'caption_unit_start')
        end = _integer(item['caption_unit_end'], 'caption_unit_end', 1)
        pieces = beats[index]['caption_units']
        if not start < end <= len(pieces) or start < previous.get(index, 0):
            raise AuthoringError('REDACTED_1635')
        text = _nonempty(item['text'], 'REDACTED_1636')
        if not 2 <= len(visible_text(text)) <= 8:
            raise AuthoringError('REDACTED_1637')
        previous[index] = end
    document = {'schema_version': COPY_VERSION, 'story_id': request['story_id'], 'conversion_mode': request['conversion_mode'], 'voice_route': request['voice_route'], 'script': script, 'beats': beats, 'overlays': copy.deepcopy(overlays), 'reference_input': copy.deepcopy(request['reference_input'])}
    if request.get('packaging_owner') == 'execution':
        document['packaging_owner'] = 'execution'
    if resolved_voice_sequence is not None:
        if len(resolved_voice_sequence) != len(beats):
            raise AuthoringError('REDACTED_1638')
        if ''.join((str(row.get('final_text', '')) for row in resolved_voice_sequence)) != script:
            raise AuthoringError('REDACTED_1639')
        required_voice_fields = {'event_id', 'voice_mode', 'final_text', 'source_event_ids', 'source_ranges', 'text_to_source_mapping'}
        for index, row in enumerate(resolved_voice_sequence):
            missing = sorted(required_voice_fields - set(row))
            if missing:
                raise AuthoringError(f'REDACTED_1640{index}REDACTED_1641{missing}')
            if row.get('voice_mode') not in {'original', 'tts'}:
                raise AuthoringError(f'REDACTED_1640{index}REDACTED_1642')
        document['resolved_voice_sequence'] = copy.deepcopy(resolved_voice_sequence)
    return document
CONTENT_MODEL_DISABLED_FEATURES = ('shell_tool', 'unified_exec', 'apps', 'skill_mcp_dependency_install', 'browser_use', 'browser_use_external', 'computer_use', 'image_generation', 'plugins', 'remote_plugin', 'in_app_browser', 'view_image', 'workspace_dependencies', 'multi_agent', 'multi_agent_v2', 'goals', 'hooks', 'tool_suggest', 'sleep_tool', 'in_app_local_automation', 'shell_snapshot')

def content_model_launch_arguments(*, allow_web_search: bool=False) -> list[str]:
    arguments = ['REDACTED_1643', 'exec', 'REDACTED_1644', 'REDACTED_1645', 'REDACTED_1646', 'REDACTED_1647', 'REDACTED_1648', 'REDACTED_1070', 'REDACTED_1649', 'REDACTED_1650', 'REDACTED_1070', 'REDACTED_1651', 'REDACTED_1070', 'REDACTED_1652', 'REDACTED_1070', 'REDACTED_1653', 'REDACTED_1070', 'REDACTED_1654' if allow_web_search else 'REDACTED_1655', 'REDACTED_1070', 'REDACTED_1656', 'REDACTED_1070', 'REDACTED_1657', 'REDACTED_1070', 'REDACTED_1658']
    for feature in CONTENT_MODEL_DISABLED_FEATURES:
        arguments.extend(('REDACTED_1070', f'REDACTED_1659{feature}REDACTED_1660'))
    return arguments

def _stable_identity(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()[:24]

def saved_response_record_for_work(base_path: Path, work_identity: Any) -> Path | None:
    identity = _stable_identity(work_identity)
    canonical = base_path.with_name(f'{base_path.stem}-{identity}{base_path.suffix}')
    candidates = [canonical] if canonical.is_file() else sorted(base_path.parent.glob(f'{base_path.stem}*-{identity}*{base_path.suffix}'), key=lambda path: path.stat().st_mtime_ns, reverse=True)
    latest_attempt: Path | None = None
    for path in candidates:
        try:
            record = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise AuthoringError(f'REDACTED_1661{path}') from exc
        if not isinstance(record, dict) or record.get('work_identity') != work_identity:
            raise AuthoringError(f'REDACTED_1662{path}')
        if latest_attempt is None:
            latest_attempt = path
        if isinstance(record.get('response_text'), str):
            return path
    return latest_attempt

def model_process_identity(pid: int | None=None) -> JsonObject:
    process = psutil.Process(pid or os.getpid())
    return {'pid': process.pid, 'created_at': process.create_time(), 'executable': process.exe()}

def model_process_alive(identity: JsonObject) -> bool | None:
    if not isinstance(identity, dict) or not all((identity.get(key) for key in ('pid', 'created_at', 'executable'))):
        return None
    try:
        actual = model_process_identity(int(identity['pid']))
        return actual['created_at'] == identity['created_at'] and os.path.normcase(actual['executable']) == os.path.normcase(identity['executable'])
    except psutil.NoSuchProcess:
        return False
    except (psutil.AccessDenied, OSError, ValueError):
        return None

def _failed_model_retry(record: JsonObject, *, recorded_at_unix: float) -> JsonObject:
    try:
        from scripts.aheng_runtime import process_failure_kind
    except ImportError:
        from aheng_runtime import process_failure_kind
    code, recovery = process_failure_kind(str(record.get('error') or ''))
    result: JsonObject = {'retryable': True, 'failure_code': code, 'REDACTED_1266': recovery}
    if code == 'model_output_incomplete':
        result.update(retryable=False, reason='saved_request_output_incomplete')
    elif code == 'model_rate_limited':
        finished = (record.get('transport') or {}).get('finished_at')
        try:
            timestamp = datetime.fromisoformat(str(finished).replace('Z', 'REDACTED_1663')).timestamp()
        except (ValueError, TypeError):
            timestamp = recorded_at_unix
            result['retry_clock_source'] = 'REDACTED_1664'
        repeated = sum(('429' in str(row.get('error', '')) or 'rate_limit' in str(row.get('error', '')) for row in record.get('attempts', []) if isinstance(row, dict)))
        retry_at = timestamp + min(300, 60 * 2 ** min(repeated, 3))
        result.update(retryable=time.time() >= retry_at, retry_after_unix=retry_at, cooldown_source='local_backoff')
    return result

def inspect_model_call(path: Path, record: JsonObject | None=None) -> JsonObject:
    record = record if record is not None else json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(record, dict):
        raise AuthoringError(f'REDACTED_1665{path}')
    evidence: JsonObject = {'REDACTED_1666': str(path), 'checked_at': datetime.now(timezone.utc).isoformat()}
    if isinstance(record.get('response_text'), str) and record['response_text'].strip():
        return {**evidence, 'state': 'returned', 'retryable': False}
    if isinstance(record.get('exit_code'), int):
        return {**evidence, 'state': 'ended_without_response', **_failed_model_retry(record, recorded_at_unix=path.stat().st_mtime), 'exit_code': record['exit_code'], 'error': record.get('error')}
    transport = record.get('transport')
    if isinstance(transport, dict) and transport.get('finished_at'):
        return {**evidence, 'state': 'ended_without_response', **_failed_model_retry(record, recorded_at_unix=path.stat().st_mtime), 'error': record.get('error')}
    if isinstance(transport, dict):
        if not transport.get('response_path'):
            return {**evidence, 'state': 'unknown', 'retryable': False, 'reason': 'missing_response_path'}
        final_path = Path(transport['response_path'])
        owner = model_process_alive(transport.get('owner', {}))
        child = model_process_alive(transport.get('process', {})) if transport.get('process') else False
        evidence.update(transport=copy.deepcopy(transport), owner_alive=owner, process_alive=child)
        if owner is True or child is True:
            return {**evidence, 'state': 'running', 'retryable': False}
        if owner is None or child is None:
            return {**evidence, 'state': 'unknown', 'retryable': False}
    else:
        schemas = [row.get('schema') for row in record.get('requests', []) if isinstance(row, dict)]
        matches: list[Path] = []
        recorded_ns = path.stat().st_mtime_ns
        for candidate in Path(tempfile.gettempdir()).glob('REDACTED_1667'):
            try:
                if candidate.stat().st_mtime_ns <= recorded_ns and json.loads(candidate.read_text(encoding='utf-8')) in schemas:
                    matches.append(candidate)
            except (OSError, ValueError):
                continue
        if len(matches) != 1 or record.get('launched') is not True:
            return {**evidence, 'state': 'unknown', 'retryable': False, 'reason': 'legacy_call_identity_unresolved', 'matching_schema_paths': [str(p) for p in matches]}
        schema_path = matches[0]
        final_path = schema_path.with_name('response.json')
        evidence['legacy_schema_path'] = str(schema_path)
        evidence['legacy_schema_modified_ns'] = schema_path.stat().st_mtime_ns
    normalized_final = os.path.normcase(str(final_path.resolve()))
    uncertain = False
    for process in psutil.process_iter(['name']):
        try:
            if not process.info.get('name'):
                uncertain = True
                continue
            if str(process.info.get('name', '')).lower() != 'codex.exe':
                continue
            command = process.cmdline()
            if 'REDACTED_1668' not in command:
                continue
            index = command.index('REDACTED_1668') + 1
            if index < len(command) and os.path.normcase(str(Path(command[index]).resolve())) == normalized_final:
                return {**evidence, 'state': 'running', 'retryable': False, 'process': model_process_identity(process.pid)}
        except psutil.NoSuchProcess:
            continue
        except (psutil.AccessDenied, OSError):
            uncertain = True
    if uncertain:
        return {**evidence, 'state': 'unknown', 'retryable': False, 'reason': 'process_identity_inaccessible'}
    evidence['response_path'] = str(final_path)
    if final_path.is_file():
        if evidence.get('legacy_schema_modified_ns', 0) > final_path.stat().st_mtime_ns:
            return {**evidence, 'state': 'unknown', 'retryable': False, 'reason': 'response_predates_request'}
        raw = final_path.read_text(encoding='utf-8-sig')
        if raw.strip():
            return {**evidence, 'state': 'REDACTED_1669', 'retryable': False, 'response_text': raw}
    return {**evidence, 'state': 'interrupted_without_response', 'retryable': True, 'exit_code': None}

def recover_model_call(path: Path) -> tuple[JsonObject, JsonObject]:
    original = path.read_text(encoding='utf-8')
    record = json.loads(original)
    status = inspect_model_call(path, record)
    if status['state'] == 'REDACTED_1669':
        record['response_text'] = status['response_text']
        record['REDACTED_1266'] = {key: value for key, value in status.items() if key != 'response_text'}
        if path.read_text(encoding='utf-8') != original:
            raise AuthoringError(f'REDACTED_1670{path}')
        temporary = path.with_name(path.name + 'REDACTED_927')
        temporary.write_text(json.dumps(record, ensure_ascii=False), encoding='utf-8')
        os.replace(temporary, path)
    return (record, status)

@lru_cache(maxsize=4)
def _verify_codex_binary(path: str, size: int, modified_ns: int) -> None:
    powershell = Path(os.environ.get('SystemRoot', 'REDACTED_1671')) / 'REDACTED_1672'
    environment = dict(os.environ)
    environment['AHENG_CODEX_BINARY'] = path
    command = 'REDACTED_1673'
    try:
        checked = subprocess.run([str(powershell), 'REDACTED_1674', 'REDACTED_1675', 'REDACTED_1676', command], env=environment, capture_output=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise AuthoringError('REDACTED_1677') from exc
    if checked.returncode in {3, 4}:
        raise AuthoringError('REDACTED_1678')
    if checked.returncode != 0:
        raise AuthoringError('REDACTED_1679')
    current = Path(path).stat()
    if (current.st_size, current.st_mtime_ns) != (size, modified_ns):
        raise AuthoringError('REDACTED_1680')

def resolve_codex_executable() -> str:
    if os.name != 'nt':
        raise AuthoringError('REDACTED_1681')
    binary = shutil.which('codex.exe')
    if not binary:
        raise AuthoringError('REDACTED_1682')
    path = Path(binary).resolve()
    if path.name.lower() != 'codex.exe' or not path.is_file():
        raise AuthoringError('REDACTED_1683')
    identity = path.stat()
    _verify_codex_binary(str(path), identity.st_size, identity.st_mtime_ns)
    return str(path)

class CodexRunner:

    def __init__(self, *, model: str | None=None, timeout_seconds: int=600, allow_web_search: bool=False) -> None:
        self.model = model
        self.allow_web_search = allow_web_search
        self.timeout_seconds = _integer(timeout_seconds, 'timeout_seconds', 1)

    def __call__(self, prompt: str, schema: JsonObject | None, *, images: Sequence[str | Path]=(), response_record_path: str | Path | None=None, work_identity: Any | None=None, recovery_context: JsonObject | None=None, writing_boundary: WritingBoundary | None=None) -> JsonObject:
        kind = work_identity.get('kind') if isinstance(work_identity, dict) else None
        selected_model = self.model
        if not selected_model and kind in {'goal_and_complete_reference_selection', 'music_led_direction', 'music_led_action_overlap_repair', 'semantic_visual_matching', 'continuous_creative_authoring'}:
            selected_model = 'REDACTED_1684'
        record_path = Path(response_record_path).resolve() if response_record_path else None
        request_record: JsonObject | None = None
        prior_attempts: list[JsonObject] = []
        retry_record_text: str | None = None
        transport: JsonObject = {}
        request_history: list[JsonObject] = []
        if record_path is not None:
            image_identity = []
            for image in images:
                image_path = Path(image).expanduser().resolve()
                image_identity.append({'path': str(image_path), 'bytes': image_path.stat().st_size if image_path.is_file() else None, 'modified_ns': image_path.stat().st_mtime_ns if image_path.is_file() else None})
            if work_identity is None:
                raise AuthoringError('REDACTED_1685')
            identity = _stable_identity(work_identity)
            request_record = {'request_identity': _stable_identity({'prompt': prompt, 'schema': schema, 'images': image_identity, 'model': selected_model, 'executable': 'official_signed_codex'}), 'prompt': prompt, 'schema': copy.deepcopy(schema), 'images': image_identity, 'model': selected_model or 'configured_default', 'executable': 'official_signed_codex', 'launch_arguments': content_model_launch_arguments(allow_web_search=self.allow_web_search), **({'writing_contract': writing_boundary.mode} if writing_boundary is not None else {})}
            if recovery_context is not None:
                request_record['REDACTED_1686'] = copy.deepcopy(recovery_context)
            request_history = [request_record]
            record_path = saved_response_record_for_work(record_path, work_identity) or record_path.with_name(f'{record_path.stem}-{identity}{record_path.suffix}')
            if record_path.is_file():
                saved, call_status = recover_model_call(record_path)
                saved_text = record_path.read_text(encoding='utf-8')
                returned = saved.get('response_text')
                if isinstance(returned, str) and returned.strip():
                    parsed = _parse_response_object(returned)
                    if writing_boundary is not None:
                        try:
                            writing_boundary.validate_response(parsed)
                        except ValueError as exc:
                            raise AuthoringError(str(exc)) from exc
                    return parsed
                repaired_incomplete_schema = call_status.get('failure_code') == 'model_output_incomplete' and bool(saved.get('requests')) and (saved['requests'][-1].get('prompt') == prompt) and (saved['requests'][-1].get('schema') != schema) and (saved['requests'][-1].get('writing_contract') == getattr(writing_boundary, 'mode', None))
                if not call_status['retryable'] and (not repaired_incomplete_schema):
                    raise AuthoringError(f"REDACTED_1687{call_status['state']}REDACTED_1688{record_path}REDACTED_1689" + json.dumps({'error': {'code': call_status.get('failure_code', 'model_call_not_retryable'), 'repairable': False, 'REDACTED_1266': call_status.get('REDACTED_1266', 'inspect_saved_model_call'), 'reason': call_status.get('reason', call_status['state']), 'retry_after_unix': call_status.get('retry_after_unix')}}, ensure_ascii=False))
                if is_writing_work(work_identity) and (not repaired_incomplete_schema) and (not any((row.get('writing_contract') == getattr(writing_boundary, 'mode', None) and row.get('writing_contract') is not None and (row.get('prompt') == prompt) and (row.get('schema') == schema) for row in saved.get('requests', [])))):
                    raise AuthoringError('REDACTED_1690')
                prior_attempts = copy.deepcopy(saved.get('attempts', []))
                prior_attempts.append({key: copy.deepcopy(saved.get(key)) for key in ('launched', 'exit_code', 'error', 'transport')})
                prior_attempts[-1]['REDACTED_1266'] = call_status
                request_history = copy.deepcopy(saved.get('requests', []))
                if request_record not in request_history:
                    request_history.append(request_record)
                retry_record_text = saved_text

        def response_payload(*, launched: bool, exit_code: int | None=None, response: str | None=None, error: str | None=None) -> JsonObject:
            return {'schema_version': 3, 'work_identity': copy.deepcopy(work_identity), 'work_identity_digest': identity if record_path is not None else '', 'response_request_identity': request_record['request_identity'] if record_path is not None else None, 'requests': request_history, 'launched': launched, 'exit_code': exit_code, 'response_text': response if isinstance(response, str) and response.strip() else None, 'error': error, 'attempts': copy.deepcopy(prior_attempts), 'transport': copy.deepcopy(transport)}

        def save_response(**values: Any) -> None:
            if record_path is None:
                return
            payload = response_payload(**values)
            temporary = record_path.with_name(record_path.name + 'REDACTED_927')
            temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
            os.replace(temporary, record_path)
        if is_writing_work(work_identity) or writing_boundary is not None:
            if not isinstance(writing_boundary, WritingBoundary):
                raise AuthoringError('REDACTED_1691')
            try:
                writing_boundary.validate(prompt, schema, images=images, web_search=self.allow_web_search)
            except ValueError as exc:
                raise AuthoringError(str(exc)) from exc
        if schema is not None:
            validate_codex_strict_output_schema(schema)
        binary = resolve_codex_executable()
        with ExitStack() as resources:
            if record_path is not None:
                calls_root = record_path.parent / 'REDACTED_1692'
                calls_root.mkdir(parents=True, exist_ok=True)
                root = Path(tempfile.mkdtemp(prefix=f'{identity}-', dir=calls_root))
            else:
                root = Path(resources.enter_context(tempfile.TemporaryDirectory(prefix='REDACTED_1693')))
            schema_path = root / 'response.schema.json'
            final_path = root / 'response.json'
            transport = {'owner': model_process_identity(), 'prepared_at': datetime.now(timezone.utc).isoformat(), 'response_path': str(final_path), 'schema_path': str(schema_path), 'stdout_path': str(root / 'stdout.log'), 'stderr_path': str(root / 'stderr.log')}
            command = [binary, *content_model_launch_arguments(allow_web_search=self.allow_web_search), 'REDACTED_1668', str(final_path)]
            if schema is not None:
                schema_path.write_text(json.dumps(schema, ensure_ascii=False), encoding='utf-8')
                command.extend(('REDACTED_1694', str(schema_path)))
            for image in images:
                image_path = Path(image).expanduser().resolve()
                if not image_path.is_file():
                    raise AuthoringError(f'REDACTED_1695{image_path}')
                command.extend(('REDACTED_1696', str(image_path)))
            if selected_model:
                command.extend(['REDACTED_1554', selected_model])
            command.append('-')
            kwargs: JsonObject = {'start_new_session': True} if os.name != 'nt' else {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP}
            env = dict(os.environ)
            env.pop('OPENAI_API_KEY', None)
            env.pop('CODEX_API_KEY', None)
            if record_path is not None:
                record_path.parent.mkdir(parents=True, exist_ok=True)
                if retry_record_text is not None:
                    if not record_path.is_file() or record_path.read_text(encoding='utf-8') != retry_record_text:
                        raise AuthoringError('REDACTED_1697')
                    save_response(launched=False)
                else:
                    try:
                        with record_path.open('x', encoding='utf-8') as claim:
                            json.dump(response_payload(launched=False), claim, ensure_ascii=False)
                    except FileExistsError as exc:
                        raise AuthoringError('REDACTED_1698') from exc
            stdout_file = resources.enter_context((root / 'stdout.log').open('w', encoding='utf-8'))
            stderr_file = resources.enter_context((root / 'stderr.log').open('w', encoding='utf-8'))
            try:
                process = subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.PIPE, stdout=stdout_file, stderr=stderr_file, text=True, encoding='utf-8', errors='replace', **kwargs)
            except OSError as exc:
                transport['finished_at'] = datetime.now(timezone.utc).isoformat()
                save_response(launched=False, error=str(exc))
                raise AuthoringError(f'REDACTED_1699{exc}') from exc
            try:
                transport['process'] = model_process_identity(process.pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                pass
            save_response(launched=True)
            try:
                process.communicate(prompt, timeout=self.timeout_seconds)
            except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
                if os.name == 'nt':
                    subprocess.run(['taskkill', 'REDACTED_1700', str(process.pid), 'REDACTED_1701', 'REDACTED_1702'], capture_output=True, check=False, timeout=15)
                else:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                process.communicate()
                transport['finished_at'] = datetime.now(timezone.utc).isoformat()
                returned = final_path.read_text(encoding='utf-8-sig') if final_path.is_file() else None
                error = 'interrupted' if isinstance(exc, KeyboardInterrupt) else _model_timeout_error(root / 'stderr.log') if not returned else 'timeout'
                save_response(launched=True, exit_code=process.returncode, response=returned, error=error)
                if isinstance(exc, KeyboardInterrupt):
                    raise
                if error != 'timeout':
                    raise AuthoringError(error) from exc
                raise AuthoringError('REDACTED_1703') from exc
            raw = final_path.read_text(encoding='utf-8-sig') if final_path.is_file() else None
            transport['finished_at'] = datetime.now(timezone.utc).isoformat()
            failure_detail = ''
            for log_path in (root / 'stderr.log', root / 'stdout.log'):
                with log_path.open('rb') as log:
                    log.seek(max(0, log_path.stat().st_size - 16000))
                    failure_detail = log.read().decode('utf-8', errors='replace').strip()[-4000:]
                if failure_detail:
                    break
            save_response(launched=True, exit_code=process.returncode, response=raw, error=failure_detail or 'nonzero_exit' if process.returncode else None)
            if process.returncode:
                suffix = f'REDACTED_257{failure_detail}' if failure_detail else ''
                raise AuthoringError(f'REDACTED_1704{process.returncode}REDACTED_1705{suffix}')
            if not final_path.is_file():
                raise AuthoringError('REDACTED_1706')
            parsed = _parse_response_object(raw or '')
            if writing_boundary is not None:
                try:
                    writing_boundary.validate_response(parsed)
                except ValueError as exc:
                    raise AuthoringError(str(exc)) from exc
            return parsed
