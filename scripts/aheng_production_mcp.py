from __future__ import annotations
if __name__ == '__main__' and (not globals().get('_AHENG_LOCKED_ENTRY')):
    try:
        from scripts.aheng_code_identity import run_locked_entry
    except ImportError:
        from aheng_code_identity import run_locked_entry
    run_locked_entry(__file__)
    raise SystemExit(0)
import argparse
import contextlib
import json
import sys
from pathlib import Path
from typing import Any, Callable
try:
    from scripts.aheng_production_session import ControlledProductionSession
except ImportError:
    from aheng_production_session import ControlledProductionSession
ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / 'config' / 'aheng_controlled_production.json'

def _tool_failure(exc: Exception) -> dict[str, Any]:
    try:
        from scripts.aheng_workflow import failure_review
    except ImportError:
        from aheng_workflow import failure_review
    message = str(exc)
    if not message:
        import traceback
        message = ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    try:
        decoded = json.loads(message)
    except (ValueError, TypeError):
        decoded = None
    error = decoded.get('error', decoded) if isinstance(decoded, dict) else message
    result = {'ok': False, 'error': error, 'requested_target_completed': False}
    result['failure_review'] = failure_review(result)
    return {'content': [{'type': 'text', 'text': message}], 'REDACTED_4252': result, 'isError': True}

def tool_definitions() -> list[dict[str, Any]]:
    definitions = {'status': {'type': 'object', 'properties': {}, 'REDACTED_11': False}, 'speech_event': {'type': 'object', 'properties': {'event_id': {'type': 'string'}, 'text': {'type': 'string'}}, 'REDACTED_11': False}, 'REDACTED_4253': {'type': 'object', 'properties': {}, 'REDACTED_11': False}, 'timeline_review': {'type': 'object', 'properties': {'slot': {'type': 'string'}, 'start_seconds': {'type': 'number', 'minimum': 0}, 'end_seconds': {'type': 'number', 'minimum': 0}}, 'required': ['slot', 'start_seconds', 'end_seconds'], 'REDACTED_11': False}, 'reject_copy_for_visual_gap': {'type': 'object', 'properties': {'slot': {'type': 'string'}, 'evidence_id': {'type': 'string'}, 'reason': {'type': 'string'}, 'revision_instruction': {'type': 'string', 'description': 'REDACTED_4254'}}, 'required': ['slot', 'evidence_id', 'reason', 'revision_instruction'], 'REDACTED_11': False}, 'reject_invalid_copy_draft': {'type': 'object', 'properties': {}, 'REDACTED_11': False}, 'continue': {'type': 'object', 'properties': {}, 'REDACTED_11': False}, 'pause': {'type': 'object', 'properties': {'reason': {'type': 'string'}}, 'required': ['reason'], 'REDACTED_11': False}, 'submit_transcription_correction': {'type': 'object', 'properties': {'event_id': {'type': 'string'}, 'character_start': {'type': 'integer', 'minimum': 0}, 'character_end': {'type': 'integer', 'minimum': 1}, 'original_text_version': {'type': 'string'}, 'corrected_text': {'type': 'string'}, 'corrected_speech_role': {'type': 'string', 'enum': ['story_dialogue']}, 'authorization_id': {'type': 'string'}}, 'required': ['event_id', 'character_start', 'character_end', 'original_text_version', 'corrected_text', 'authorization_id'], 'REDACTED_11': False}}
    config = json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
    allowed = list(config.get('allowed_business_operations', []))
    if any((name not in definitions for name in allowed)):
        raise RuntimeError('REDACTED_4255')
    return [{'name': name, 'description': {'status': 'REDACTED_4257', 'speech_event': 'REDACTED_4258', 'REDACTED_4253': 'REDACTED_4259', 'timeline_review': 'REDACTED_4260', 'reject_copy_for_visual_gap': 'REDACTED_4261', 'reject_invalid_copy_draft': 'REDACTED_4262', 'continue': 'REDACTED_4263', 'pause': 'REDACTED_4264', 'submit_transcription_correction': 'REDACTED_4265'}[name], 'REDACTED_4256': definitions[name]} for name in allowed]

def _handlers(session: ControlledProductionSession) -> dict[str, Callable[..., dict[str, Any]]]:
    return {'status': session.status, 'speech_event': session.speech_event, 'REDACTED_4253': session.visual_recovery, 'timeline_review': session.timeline_review, 'reject_copy_for_visual_gap': session.reject_copy_for_visual_gap, 'reject_invalid_copy_draft': session.reject_invalid_copy_draft, 'continue': session.continue_work, 'pause': session.pause, 'submit_transcription_correction': session.submit_transcription_correction}

def _reply(request_id: Any, result: Any=None, error: dict[str, Any] | None=None) -> None:
    payload: dict[str, Any] = {'jsonrpc': '2.0', 'id': request_id}
    if error is not None:
        payload['error'] = error
    else:
        payload['result'] = result
    sys.stdout.write(json.dumps(payload, ensure_ascii=True, separators=(',', ':')) + '\n')
    sys.stdout.flush()

def main() -> int:
    parser = argparse.ArgumentParser(description='REDACTED_4266')
    parser.add_argument('REDACTED_1550', required=True)
    parser.add_argument('REDACTED_3803', required=True)
    parser.add_argument('REDACTED_4267', action='store_true')
    args = parser.parse_args()
    session = ControlledProductionSession(args.package_name, plan_only=args.plan_only)
    if session.operation_id != args.operation_id:
        raise RuntimeError('REDACTED_4268')
    handlers = _handlers(session)
    allowed = {row['name'] for row in tool_definitions()}
    for raw in sys.stdin:
        if not raw.strip():
            continue
        request_id = None
        try:
            request = json.loads(raw)
            method = request.get('method')
            request_id = request.get('id')
            if method == 'initialize':
                _reply(request_id, {'REDACTED_4269': 'REDACTED_4270', 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'REDACTED_4271', 'version': '1.0.0'}})
            elif method == 'REDACTED_4272':
                _reply(request_id, {'tools': tool_definitions()})
            elif method == 'REDACTED_4273':
                params = request.get('params', {})
                name = str(params.get('name', ''))
                arguments = params.get('arguments', {})
                if name not in allowed or name not in handlers:
                    raise RuntimeError(f'REDACTED_4274{name}')
                if not isinstance(arguments, dict):
                    raise RuntimeError('REDACTED_4275')
                with contextlib.redirect_stdout(sys.stderr):
                    value = handlers[name](**arguments)
                image_data = value.pop('_mcp_image_base64', None)
                content_summary = {key: value[key] for key in ('ok', 'action_ok', 'operation_id', 'current_phase') if key in value}
                content_summary['structured_result'] = True
                content = [{'type': 'text', 'text': json.dumps(content_summary, ensure_ascii=False, separators=(',', ':'))}]
                if image_data is not None:
                    content.append({'type': 'image', 'mimeType': 'REDACTED_4276', 'data': image_data})
                _reply(request_id, {'content': content, 'REDACTED_4252': value, 'isError': False})
            elif request_id is not None:
                _reply(request_id, error={'code': -32601, 'message': f'REDACTED_4277{method}'})
        except Exception as exc:
            if 'request_id' in locals() and request_id is not None:
                _reply(request_id, _tool_failure(exc))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
