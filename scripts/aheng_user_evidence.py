from __future__ import annotations
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Iterable

class UserInstructionEvidenceError(ValueError):
    pass

def _session_roots() -> list[Path]:
    configured = os.environ.get('AHENG_CODEX_SESSION_ROOT', '').strip()
    if configured:
        return [Path(configured).expanduser().resolve()]
    codex_root = Path(os.environ.get('CODEX_HOME', Path.home() / 'REDACTED_6015')).expanduser().resolve()
    return [codex_root / 'sessions', codex_root / 'archived_sessions']

def _message_text(payload: dict[str, Any]) -> str:
    parts: list[str] = []
    for item in payload.get('content', []):
        if not isinstance(item, dict) or item.get('type') not in {'input_text', 'text'}:
            continue
        value = item.get('text')
        if isinstance(value, str):
            parts.append(value)
    return ''.join(parts).strip()

def _annotation_user_text(text: str) -> str:
    start_tag = 'REDACTED_6016'
    end_tag = 'REDACTED_6017'
    if start_tag not in text or end_tag not in text:
        return text.strip()
    start = text.index(start_tag) + len(start_tag)
    end = text.index(end_tag, start)
    authored: list[str] = []
    try:
        annotations = json.loads(text[start:end].strip())
    except (json.JSONDecodeError, TypeError):
        annotations = []
    if isinstance(annotations, list):
        for row in annotations:
            if isinstance(row, dict) and isinstance(row.get('annotation'), str):
                value = row['annotation'].strip()
                if value:
                    authored.append(value)
    marker = 'REDACTED_6018'
    tail = text[end + len(end_tag):]
    if marker in tail:
        tail = tail.split(marker, 1)[1]
    tail = tail.strip()
    if tail:
        authored.append(tail)
    return '\n'.join(authored)

def _user_record_from_line(record: dict[str, Any], message_id: str) -> dict[str, Any] | None:
    if record.get('type') != 'response_item':
        return None
    payload = record.get('payload')
    if not isinstance(payload, dict) or payload.get('type') != 'message' or payload.get('role') != 'user':
        return None
    retained = payload.get('metadata', {}).get('retained_source', {}).get('id', {})
    ids = {str(payload.get('id', '')), str(retained.get('message_id', ''))}
    if message_id not in ids:
        return None
    text = _message_text(payload)
    if not text:
        return None
    metadata = payload.get('internal_chat_message_metadata_passthrough', {})
    return {'message_id': message_id, 'turn_id': str(metadata.get('turn_id') or retained.get('turn_id') or ''), 'text': text, 'authorized_text': _annotation_user_text(text), 'timestamp': str(record.get('timestamp', ''))}

def _find_user_message(message_id: str) -> dict[str, Any]:
    message_id = str(message_id).strip()
    if not message_id:
        raise UserInstructionEvidenceError('REDACTED_6019')
    candidates: list[Path] = []
    for root in _session_roots():
        if root.is_dir():
            candidates.extend(root.rglob('REDACTED_2463'))
    candidates.sort(key=lambda path: path.stat().st_mtime_ns, reverse=True)
    for path in candidates:
        try:
            with path.open('r', encoding='utf-8') as handle:
                for line_number, raw in enumerate(handle, 1):
                    if message_id not in raw:
                        continue
                    try:
                        record = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    found = _user_record_from_line(record, message_id)
                    if found is None:
                        continue
                    found.update({'session_path': str(path.resolve()), 'line_number': line_number, 'REDACTED_2311': hashlib.sha256(raw.rstrip('\r\n').encode('utf-8')).hexdigest(), 'message_sha256': hashlib.sha256(found['text'].encode('utf-8')).hexdigest()})
                    return found
        except OSError:
            continue
    raise UserInstructionEvidenceError(f'REDACTED_6020{message_id}')

def verify_user_instruction(instruction: str, message_ids: Iterable[str], quotes: Iterable[str], confirmed_proposal_quotes: Iterable[str]=()) -> list[dict[str, Any]]:
    normalized_instruction = str(instruction).strip()
    ids = [str(value).strip() for value in message_ids if str(value).strip()]
    values = [str(value).strip() for value in quotes if str(value).strip()]
    if not normalized_instruction or not ids or len(ids) != len(values):
        raise UserInstructionEvidenceError('REDACTED_6021')
    evidence: list[dict[str, Any]] = []
    for message_id, quote in zip(ids, values):
        message = _find_user_message(message_id)
        if quote not in message['authorized_text']:
            raise UserInstructionEvidenceError(f'{message_id}REDACTED_6022')
        evidence.append({key: message[key] for key in ('message_id', 'turn_id', 'timestamp', 'session_path', 'line_number', 'REDACTED_2311', 'message_sha256')} | {'quote': quote, 'quote_sha256': hashlib.sha256(quote.encode('utf-8')).hexdigest()})
    if normalized_instruction != '\n'.join(values):
        raise UserInstructionEvidenceError('REDACTED_6023')
    approved = list(confirmed_proposal_quotes)
    if approved:
        evidence[-1]['confirmed_proposal'] = _confirmed_proposal(message, approved)
    return evidence

def _confirmed_proposal(message: dict[str, Any], quotes: list[str]) -> dict[str, Any]:
    prior = None
    path = Path(message['session_path'])
    with path.open(encoding='utf-8') as handle:
        for number, raw in enumerate(handle, 1):
            if number >= message['line_number']:
                break
            record = json.loads(raw)
            payload = record.get('payload', {})
            if record.get('type') != 'response_item' or payload.get('type') != 'message':
                continue
            kinds = payload.get('internal_chat_message_metadata_passthrough', {}).get('content_item_kinds', [])
            if payload.get('role') == 'user' and 'user.text' in kinds:
                prior = None
            if payload.get('role') == 'assistant' and payload.get('phase') in {'final', 'final_answer'}:
                text = ''.join((part.get('text', '') for part in payload.get('content', []) if part.get('type') in {'output_text', 'text'}))
                prior = {'message_id': payload.get('id', ''), 'line_number': number, 'text': text, 'REDACTED_2311': hashlib.sha256(raw.rstrip('\r\n').encode()).hexdigest()}
    if not prior or any((not isinstance(q, str) or not q.strip() or q not in prior['text'] for q in quotes)):
        raise UserInstructionEvidenceError('REDACTED_6024')
    return {'assistant_message_id': prior['message_id'], 'line_number': prior['line_number'], 'REDACTED_2311': prior['REDACTED_2311'], 'quotes': quotes}

def confirmed_requirement_from_evidence(evidence: Iterable[dict[str, Any]]) -> str:
    return '\n'.join((q for row in evidence for q in row.get('confirmed_proposal', {}).get('quotes', [])))
_VERIFIED_INSTRUCTIONS = ContextVar('aheng_verified_instructions', default=None)

@contextmanager
def user_instruction_scope():
    if _VERIFIED_INSTRUCTIONS.get() is not None:
        yield
        return
    token = _VERIFIED_INSTRUCTIONS.set(set())
    try:
        yield
    finally:
        _VERIFIED_INSTRUCTIONS.reset(token)

def reverify_user_instruction(instruction: str, evidence: Any) -> None:
    cache = _VERIFIED_INSTRUCTIONS.get()
    key = json.dumps([instruction, evidence, [str(p) for p in _session_roots()]], ensure_ascii=False, sort_keys=True)
    if cache is not None and key in cache:
        return
    _reverify_user_instruction(instruction, evidence)
    if cache is not None:
        cache.add(key)

def _reverify_user_instruction(instruction: str, evidence: Any) -> None:
    if not isinstance(evidence, list) or not evidence:
        raise UserInstructionEvidenceError('REDACTED_6025')
    quotes: list[str] = []
    for row in evidence:
        if not isinstance(row, dict):
            raise UserInstructionEvidenceError('REDACTED_6026')
        message_id = str(row.get('message_id', '')).strip()
        quote = str(row.get('quote', '')).strip()
        path = Path(str(row.get('session_path', ''))).expanduser().resolve()
        allowed = any((path.is_relative_to(root.resolve()) for root in _session_roots() if root.is_dir()))
        if not message_id or not quote or (not allowed):
            raise UserInstructionEvidenceError('REDACTED_6026')
        try:
            requested_line = int(row.get('line_number', 0))
            with path.open('r', encoding='utf-8') as handle:
                raw = next((value for number, value in enumerate(handle, 1) if number == requested_line))
            record = json.loads(raw)
        except (OSError, StopIteration, ValueError, TypeError, json.JSONDecodeError) as exc:
            raise UserInstructionEvidenceError('REDACTED_6027') from exc
        actual = _user_record_from_line(record, message_id)
        if actual is None or quote not in actual['authorized_text']:
            raise UserInstructionEvidenceError('REDACTED_6028')
        checks = {'turn_id': actual['turn_id'], 'REDACTED_2311': hashlib.sha256(raw.rstrip('\r\n').encode('utf-8')).hexdigest(), 'message_sha256': hashlib.sha256(actual['text'].encode('utf-8')).hexdigest(), 'quote_sha256': hashlib.sha256(quote.encode('utf-8')).hexdigest()}
        if any((str(row.get(field, '')) != value for field, value in checks.items())):
            raise UserInstructionEvidenceError('REDACTED_6028')
        if row.get('confirmed_proposal'):
            actual.update(session_path=str(path), line_number=requested_line)
            if _confirmed_proposal(actual, row['confirmed_proposal']['quotes']) != row['confirmed_proposal']:
                raise UserInstructionEvidenceError('REDACTED_6029')
        quotes.append(quote)
    if str(instruction).strip() != '\n'.join(quotes):
        raise UserInstructionEvidenceError('REDACTED_6030')
_PRIVILEGED_PATTERNS = ('REDACTED_6031', 'REDACTED_6032', 'REDACTED_6033', 'REDACTED_6034', 'REDACTED_6035', 'REDACTED_6036', 'REDACTED_6037', 'REDACTED_6038', 'REDACTED_6039', 'REDACTED_6040', 'REDACTED_6041', 'REDACTED_6042', 'REDACTED_6043', 'REDACTED_6044', 'REDACTED_6045')

def privileged_instruction(text: str) -> bool:
    compact = ''.join(str(text).split()).casefold()
    return any((marker in compact for marker in _PRIVILEGED_PATTERNS)) or bool(re.search('REDACTED_6046', compact))
