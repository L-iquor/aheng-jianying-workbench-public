from __future__ import annotations
import copy
from typing import Any

def source_key(value: str) -> str:
    return value.replace('\\', '/').casefold()

def source_feedback(rejection: dict[str, Any], kind: str, source: str) -> list[dict[str, str]]:
    key = source_key(source)
    scoped = rejection.get('source_feedback')
    if isinstance(scoped, dict):
        return copy.deepcopy(scoped.get(kind, {}).get(key, []))
    if key not in {source_key(s) for s in rejection.get(f'{kind}_source_files', [])}:
        return []
    return [{k: str(rejection.get(k, '')).strip() for k in ('reason', 'source')}]

def merge_source_feedback(previous: dict[str, Any], *, reason: str, source: str, take: list[str], visual: list[str]) -> dict[str, Any]:
    result = {}
    requirement = {'reason': reason.strip(), 'source': source.strip()}
    for kind, requested in (('take', take), ('visual', visual)):
        rows = {source_key(s): source_feedback(previous, kind, s) for s in previous.get(f'{kind}_source_files', [])}
        for name in requested:
            values = rows.setdefault(source_key(name), [])
            if requirement not in values:
                values.append(copy.deepcopy(requirement))
        result[kind] = rows
    return result

def request_feedback(value: dict[str, Any], paths: list[str], kind: str) -> dict[str, Any]:
    rejection = value.get('reason', {})
    relevant = {source_key(s) for s in value.get('source_files', [])}
    rows = {source_key(p): source_feedback(rejection, kind, p) for p in paths if source_key(p) in relevant}
    return {'source_files': list(rows), 'requirements_by_source': rows, 'scope': value.get('scope', '')}
