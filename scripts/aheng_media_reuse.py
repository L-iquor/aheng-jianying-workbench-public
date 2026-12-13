from typing import Any
INITIAL_PRODUCTION_SLOTS = ('A', 'B', 'C')

def initial_batch_reuse_allowed(left_slot: str, right_slot: str) -> bool:
    left, right = (str(left_slot).strip().upper(), str(right_slot).strip().upper())
    return bool(left and right and (left != right) and left.isascii() and right.isascii() and left.isalpha() and right.isalpha() and ((left in INITIAL_PRODUCTION_SLOTS) != (right in INITIAL_PRODUCTION_SLOTS)))

def media_reuse_allowed(document: dict[str, Any], slot: str='') -> bool:
    permission = document.get('media_reuse_permission') or document.get('project', {}).get('media_reuse_permission')
    if not isinstance(permission, dict):
        return False
    target = slot or str(document.get('slot') or document.get('package', {}).get('slot', ''))
    return bool(target and permission.get('slot') == target and permission.get('operation_id') and permission.get('user_quote') and permission.get('source') and (permission.get('kind') == 'unrestricted_media_reuse'))

def permitted_slots(documents: dict[str, dict[str, Any]]) -> set[str]:
    return {slot for slot, document in documents.items() if media_reuse_allowed(document, slot)}
