from __future__ import annotations
import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
try:
    from scripts.content_package_gate import DEFAULT_STATE_PATH as DEFAULT_STATE
except ModuleNotFoundError:
    from content_package_gate import DEFAULT_STATE_PATH as DEFAULT_STATE
DEFAULT_WIKI_TOKEN = 'REDACTED'
DEFAULT_SHEET_ID = 'REDACTED_9067'
DEFAULT_TABLE_ID = 'REDACTED_9068'
DEFAULT_VIEW_ID = 'REDACTED_9069'
API_ROOT = 'REDACTED_9070'
IGNORED_TABLE_NAMES = {'REDACTED_9071', 'REDACTED_9072'}
TABLE_TO_STATE_NAME = {'REDACTED_9073': 'REDACTED_9077', 'REDACTED_9074': 'REDACTED_9078', 'REDACTED_9075': 'REDACTED_9078', 'REDACTED_9076': 'REDACTED_9079'}
MACHINE_SYNC_FIELDS = {'REDACTED_4588', 'REDACTED_4592', 'REDACTED_9080', 'REDACTED_9081', 'REDACTED_9082', 'REDACTED_9083', 'REDACTED_9084'}

class BridgeError(RuntimeError):
    pass

def now_local() -> dt.datetime:
    return dt.datetime.now().astimezone()

def iso_now() -> str:
    return now_local().isoformat(timespec='seconds')

def timestamp_ms(value: dt.datetime | None=None) -> int:
    return int((value or now_local()).timestamp() * 1000)

def local_secret(name: str) -> str:
    value = os.environ.get(name, '').strip()
    if value or os.name != 'nt':
        return value
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'REDACTED_9085') as key:
            stored, _ = winreg.QueryValueEx(key, name)
    except (FileNotFoundError, OSError):
        return ''
    return str(stored).strip()

def read_json(path: Path) -> dict[str, Any]:
    try:
        with path.open('r', encoding='utf-8') as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise BridgeError(f'REDACTED_9086{path}: {exc}') from exc
    if not isinstance(data, dict):
        raise BridgeError(f'REDACTED_9087{path}')
    return data

def packages_from_state(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    packages: list[dict[str, Any]] = []
    active = state.get('active')
    if isinstance(active, dict) and active.get('name'):
        packages.append(active)
    suspended = state.get('suspended_packages')
    if isinstance(suspended, list):
        packages.extend((x for x in suspended if isinstance(x, dict) and x.get('name')))
    return {str(package['name']): package for package in packages}

def table_name_to_state_name(table_name: str) -> str:
    return TABLE_TO_STATE_NAME.get(table_name.strip(), table_name.strip())

def is_ignored(table_name: str) -> bool:
    return table_name.strip() in IGNORED_TABLE_NAMES

def overall_status(stage: str) -> str:
    if stage == 'cancelled_by_user':
        return 'REDACTED_9088'
    if stage in {'cloud_verified', 'archived'}:
        return 'REDACTED_4589'
    if stage in {'editing', 'exported', 'technical_qa_passed', 'visual_qa_passed', 'user_accepted'}:
        return 'REDACTED_9089'
    return 'REDACTED_9088'

def _dict_slots(value: Any) -> set[str]:
    if not isinstance(value, dict):
        return set()
    return {str(key).upper() for key in value if re.fullmatch('REDACTED_7888', str(key).upper())}

def export_slots(evidence: dict[str, Any]) -> tuple[set[str], dict[str, str]]:
    slots: set[str] = set()
    paths: dict[str, str] = {}
    exports = evidence.get('exports')
    if not isinstance(exports, dict):
        return (slots, paths)
    for name, item in exports.items():
        if not isinstance(item, dict):
            continue
        project = item.get('jianying_project')
        slot = str(project.get('slot', '')).upper() if isinstance(project, dict) else ''
        if re.fullmatch('REDACTED_7888', slot) is None:
            match = re.search('REDACTED_9090', str(name), re.IGNORECASE)
            slot = match.group(1).upper() if match else ''
        if re.fullmatch('REDACTED_7888', slot):
            slots.add(slot)
            path = item.get('path')
            if isinstance(path, str) and path:
                paths[slot] = path
    return (slots, paths)

def current_output_count(package: dict[str, Any]) -> int:
    required = package.get('required_slots')
    if isinstance(required, list) and required:
        slots = {str(slot).strip().upper() for slot in required if str(slot).strip()}
        extras = package.get('extra_slots')
        if isinstance(extras, list):
            slots.update((str(slot).strip().upper() for slot in extras if str(slot).strip()))
        if slots:
            return len(slots)
    try:
        declared = int(package.get('expected_count'))
    except (TypeError, ValueError):
        declared = 1
    return max(1, declared)

def machine_fields(package: dict[str, Any], synced_at: dt.datetime | None=None) -> dict[str, Any]:
    stage = str(package.get('stage') or '')
    evidence = package.get('evidence') if isinstance(package.get('evidence'), dict) else {}
    _, paths = export_slots(evidence)
    visible_count = current_output_count(package)
    return {'REDACTED_4588': overall_status(stage), 'REDACTED_4592': visible_count, 'REDACTED_9080': '', 'REDACTED_9081': '', 'REDACTED_9082': '', 'REDACTED_9083': '\n'.join((paths[slot] for slot in sorted(paths) if slot in paths)), 'REDACTED_9084': (synced_at or now_local()).isoformat(timespec='seconds')}

def cell_text(value: Any) -> str:
    if value is None:
        return ''
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        return ''.join((cell_text(item) for item in value))
    if isinstance(value, dict):
        for key in ('text', 'name', 'value', 'link'):
            if key in value:
                return cell_text(value[key])
    return str(value)

class FeishuClient:

    def __init__(self, app_id: str, app_secret: str) -> None:
        self.app_id = app_id
        self._app_secret = app_secret
        self._tenant_token: str | None = None

    @classmethod
    def from_environment(cls) -> 'REDACTED_9092':
        app_id = local_secret('FEISHU_APP_ID')
        secret = local_secret('FEISHU_APP_SECRET')
        missing = [name for name, value in (('FEISHU_APP_ID', app_id), ('FEISHU_APP_SECRET', secret)) if not value]
        if missing:
            raise BridgeError('REDACTED_9091' + ', '.join(missing))
        return cls(app_id, secret)

    def _request(self, method: str, path: str, body: dict[str, Any] | None=None, *, authenticated: bool=True) -> dict[str, Any]:
        url = API_ROOT + path
        headers = {'REDACTED_429': 'REDACTED_9093'}
        if authenticated:
            headers['REDACTED_428'] = 'REDACTED_430' + self.tenant_token()
        payload = json.dumps(body, ensure_ascii=False).encode('utf-8') if body is not None else None
        request = urllib.request.Request(url, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                result = json.loads(response.read().decode('utf-8'))
        except urllib.error.HTTPError as exc:
            try:
                error = json.loads(exc.read().decode('utf-8'))
                message = f"REDACTED_9094{error.get('code')}REDACTED_9095{error.get('msg')}"
            except Exception:
                message = f'REDACTED_9096{exc.code}'
            raise BridgeError(f"REDACTED_9097{method} {path.split('?')[0]}: {message}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise BridgeError(f"REDACTED_9097{method} {path.split('?')[0]}: {exc}") from exc
        if result.get('code') not in (None, 0):
            raise BridgeError(f"REDACTED_9097{method} {path.split('?')[0]}REDACTED_9098{result.get('code')}REDACTED_9095{result.get('msg')}")
        return result

    def tenant_token(self) -> str:
        if self._tenant_token is None:
            result = self._request('POST', '/auth/v3/tenant_access_token/internal', {'app_id': self.app_id, 'app_secret': self._app_secret}, authenticated=False)
            token = result.get('tenant_access_token')
            if not isinstance(token, str) or not token:
                raise BridgeError('REDACTED_9099')
            self._tenant_token = token
        return self._tenant_token

    def resolve_bitable(self, wiki_token: str, sheet_id: str, table_id: str) -> tuple[str, str]:
        override = os.environ.get('FEISHU_BITABLE_APP_TOKEN', '').strip()
        if override:
            return (override, table_id)
        query = urllib.parse.urlencode({'token': wiki_token})
        result = self._request('GET', f'REDACTED_9100{query}')
        node = (result.get('data') or {}).get('node') or {}
        token = node.get('obj_token')
        if not isinstance(token, str) or not token:
            raise BridgeError('REDACTED_9101')
        obj_type = str(node.get('obj_type') or '')
        if obj_type == 'bitable':
            return (token, table_id)
        if obj_type != 'sheet':
            raise BridgeError(f"REDACTED_9102{obj_type or 'unknown'}")
        meta = self._request('GET', f'/sheets/v2/spreadsheets/{token}/metainfo')
        sheets = (meta.get('data') or {}).get('sheets') or []
        sheet = next((item for item in sheets if item.get('sheetId') == sheet_id), None)
        if not isinstance(sheet, dict):
            raise BridgeError(f'REDACTED_9103{sheet_id}')
        block = sheet.get('blockInfo') if isinstance(sheet.get('blockInfo'), dict) else {}
        block_token = block.get('blockToken')
        if block.get('blockType') != 'BITABLE_BLOCK' or not isinstance(block_token, str) or '_' not in block_token:
            raise BridgeError(f'REDACTED_9104{sheet_id}REDACTED_9105')
        app_token, resolved_table_id = block_token.rsplit('_', 1)
        if table_id and resolved_table_id != table_id:
            raise BridgeError(f'REDACTED_9106{table_id} != {resolved_table_id}')
        return (app_token, resolved_table_id)

    def list_fields(self, app_token: str, table_id: str) -> list[dict[str, Any]]:
        path = f'/bitable/v1/apps/{app_token}/tables/{table_id}REDACTED_9107'
        return list((self._request('GET', path).get('data') or {}).get('items') or [])

    def list_records(self, app_token: str, table_id: str, view_id: str | None=None) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        page_token = 'REDACTED'
        while True:
            params: dict[str, Any] = {'page_size': 500}
            if page_token:
                params['page_token'] = page_token
            if view_id:
                params['view_id'] = view_id
            path = f'/bitable/v1/apps/{app_token}/tables/{table_id}REDACTED_9108{urllib.parse.urlencode(params)}'
            data = self._request('GET', path).get('data') or {}
            records.extend(data.get('items') or [])
            if not data.get('has_more'):
                return records
            page_token = str(data.get('page_token') or '')
            if not page_token:
                raise BridgeError('REDACTED_9109')

    def batch_update(self, app_token: str, table_id: str, records: list[dict[str, Any]]) -> None:
        for start in range(0, len(records), 500):
            chunk = records[start:start + 500]
            path = f'/bitable/v1/apps/{app_token}/tables/{table_id}REDACTED_9110'
            self._request('POST', path, {'REDACTED_3494': chunk})

    def batch_create(self, app_token: str, table_id: str, records: list[dict[str, Any]]) -> None:
        for start in range(0, len(records), 500):
            chunk = records[start:start + 500]
            path = f'/bitable/v1/apps/{app_token}/tables/{table_id}REDACTED_9111'
            self._request('POST', path, {'REDACTED_3494': chunk})

def field_types(fields: list[dict[str, Any]]) -> dict[str, int]:
    return {str(item.get('field_name')): int(item.get('type', 1)) for item in fields if item.get('field_name')}

def coerce_field(value: Any, field_type: int) -> Any:
    if field_type == 5:
        if isinstance(value, (int, float)):
            return int(value)
        parsed = parse_datetime(value)
        return timestamp_ms(parsed) if parsed else value
    if field_type == 2:
        return float(value) if not isinstance(value, (int, float)) else value
    return value

def existing_fields_only(values: dict[str, Any], types: dict[str, int]) -> dict[str, Any]:
    return {name: coerce_field(value, types[name]) for name, value in values.items() if name in types}

def record_summary(record: dict[str, Any]) -> dict[str, Any]:
    fields = record.get('fields') if isinstance(record.get('fields'), dict) else {}
    return {'REDACTED_465': record.get('REDACTED_465'), 'REDACTED_4590': cell_text(fields.get('REDACTED_4590')), 'REDACTED_4588': cell_text(fields.get('REDACTED_4588')), 'REDACTED_4592': cell_text(fields.get('REDACTED_4592')), 'REDACTED_9112': cell_text(fields.get('REDACTED_9112')), 'REDACTED_9080': cell_text(fields.get('REDACTED_9080')), 'REDACTED_9081': cell_text(fields.get('REDACTED_9081')), 'REDACTED_9082': cell_text(fields.get('REDACTED_9082')), 'REDACTED_9113': cell_text(fields.get('REDACTED_9113')), 'REDACTED_9114': cell_text(fields.get('REDACTED_9114')), 'REDACTED_9115': cell_text(fields.get('REDACTED_9115')), 'REDACTED_9116': cell_text(fields.get('REDACTED_9116')), 'REDACTED_9117': cell_text(fields.get('REDACTED_9117'))}

def connection(args: argparse.Namespace) -> tuple[FeishuClient, str, str]:
    client = FeishuClient.from_environment()
    app_token, table_id = client.resolve_bitable(args.wiki_token, args.sheet_id, args.table_id)
    return (client, app_token, table_id)

def command_doctor(args: argparse.Namespace) -> int:
    client, app_token, table_id = connection(args)
    fields = client.list_fields(app_token, table_id)
    records = client.list_records(app_token, table_id)
    print(json.dumps({'ok': True, 'app_id_present': True, 'app_token_resolved': True, 'table_id': table_id, 'field_count': len(fields), 'REDACTED_9118': len(records)}, ensure_ascii=False))
    return 0

def command_list(args: argparse.Namespace) -> int:
    client, app_token, table_id = connection(args)
    records = client.list_records(app_token, table_id, args.view_id if args.use_view else None)
    result = []
    for record in records:
        summary = record_summary(record)
        if is_ignored(summary['REDACTED_4590']):
            continue
        if args.status and summary['REDACTED_4588'] != args.status:
            continue
        result.append(summary)
    print(json.dumps({'ok': True, 'count': len(result), 'REDACTED_3494': result}, ensure_ascii=False, indent=2))
    return 0

def command_sync(args: argparse.Namespace) -> int:
    state = read_json(DEFAULT_STATE)
    packages = packages_from_state(state)
    requested = {str(name).strip() for name in args.package if str(name).strip()}
    unknown = sorted(requested - set(packages))
    if unknown:
        raise BridgeError(f"REDACTED_9119{', '.join(unknown)}")
    if args.create_missing and (not requested):
        raise BridgeError('REDACTED_9120')
    if args.user_requirement and len(requested) != 1:
        raise BridgeError('REDACTED_9121')
    client, app_token, table_id = connection(args)
    types = field_types(client.list_fields(app_token, table_id))
    records = client.list_records(app_token, table_id)
    updates: list[dict[str, Any]] = []
    creates: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    existing_state_names = {table_name_to_state_name(cell_text((record.get('fields') or {}).get('REDACTED_4590')).strip()) for record in records if isinstance(record.get('fields'), dict) and cell_text(record['fields'].get('REDACTED_4590')).strip()}
    touched_state_names: set[str] = set()
    sync_time = now_local()
    for record in records:
        fields = record.get('fields') if isinstance(record.get('fields'), dict) else {}
        table_name = cell_text(fields.get('REDACTED_4590')).strip()
        if not table_name:
            continue
        if is_ignored(table_name):
            skipped.append({'REDACTED_4590': table_name, 'reason': 'ignored_by_user'})
            continue
        state_name = table_name_to_state_name(table_name)
        if requested and state_name not in requested:
            continue
        current_status = cell_text(fields.get('REDACTED_4588')).strip()
        if current_status == 'REDACTED_4589' and (not args.include_completed):
            skipped.append({'REDACTED_4590': table_name, 'reason': 'already_completed_in_feishu'})
            continue
        package = packages.get(state_name)
        if package is None:
            skipped.append({'REDACTED_4590': table_name, 'reason': 'not_registered_in_production_state'})
            continue
        values = machine_fields(package, sync_time)
        if current_status == 'REDACTED_4589' and package.get('stage') != 'editing':
            values['REDACTED_4588'] = 'REDACTED_4589'
        values = {key: value for key, value in values.items() if key in MACHINE_SYNC_FIELDS}
        if args.user_requirement:
            current_requirement = cell_text(fields.get('REDACTED_9116')).strip()
            requirement = args.user_requirement.strip()
            if requirement and requirement not in current_requirement.splitlines():
                values['REDACTED_9116'] = '\n'.join(filter(None, (current_requirement, requirement)))
        updates.append({'REDACTED_465': record.get('REDACTED_465'), 'fields': existing_fields_only(values, types)})
        touched_state_names.add(state_name)
    if args.create_missing:
        for state_name in sorted(requested - existing_state_names):
            package = packages[state_name]
            values = {'REDACTED_4590': state_name, 'REDACTED_9115': str(package.get('root') or ''), **machine_fields(package, sync_time)}
            requirement = args.user_requirement.strip()
            if requirement:
                values['REDACTED_9116'] = requirement
            creates.append({'fields': existing_fields_only(values, types)})
            touched_state_names.add(state_name)
    if args.apply and updates:
        client.batch_update(app_token, table_id, updates)
    if args.apply and creates:
        client.batch_create(app_token, table_id, creates)
    confirmed: list[dict[str, Any]] = []
    retired_local: dict[str, Any] = {'retired_from_work_queue': []}
    if args.apply and touched_state_names:
        refreshed = client.list_records(app_token, table_id)
        for state_name in sorted(touched_state_names):
            matches = [record for record in refreshed if table_name_to_state_name(cell_text((record.get('fields') or {}).get('REDACTED_4590')).strip()) == state_name]
            if len(matches) != 1:
                raise BridgeError(f'REDACTED_9122{state_name}REDACTED_9123{len(matches)}REDACTED_9124')
            fields = matches[0].get('fields') if isinstance(matches[0].get('fields'), dict) else {}
            expected = machine_fields(packages[state_name], sync_time)
            if cell_text(fields.get('REDACTED_4588')).strip() == 'REDACTED_4589' and packages[state_name].get('stage') != 'editing':
                expected['REDACTED_4588'] = 'REDACTED_4589'
            for field_name in ('REDACTED_4588', 'REDACTED_9080', 'REDACTED_9081', 'REDACTED_9082', 'REDACTED_9083'):
                if field_name in types and cell_text(fields.get(field_name)).strip() != cell_text(expected[field_name]).strip():
                    raise BridgeError(f'REDACTED_9125{state_name}REDACTED_2600{field_name}REDACTED_9126')
            if 'REDACTED_4592' in types:
                actual_target = cell_text(fields.get('REDACTED_4592')).strip().removesuffix('.0')
                if actual_target != str(expected['REDACTED_4592']):
                    raise BridgeError(f'REDACTED_9125{state_name}REDACTED_9127')
            if args.user_requirement and args.user_requirement.strip() not in cell_text(fields.get('REDACTED_9116')).splitlines():
                raise BridgeError(f'REDACTED_9125{state_name}REDACTED_9128')
            confirmed.append(record_summary(matches[0]))
        completed_names = {table_name_to_state_name(str(item.get('REDACTED_4590') or '')) for item in confirmed if item.get('REDACTED_4588') == 'REDACTED_4589'}
        if completed_names:
            try:
                from scripts.content_package_gate import retire_feishu_completed_from_work_queue
            except ModuleNotFoundError:
                from content_package_gate import retire_feishu_completed_from_work_queue
            retired_local = retire_feishu_completed_from_work_queue(completed_names)
    print(json.dumps({'ok': True, 'applied': bool(args.apply), 'update_count': len(updates), 'create_count': len(creates), 'confirmed_count': len(confirmed), 'confirmed': confirmed, 'retired_local': retired_local, 'updates': updates, 'creates': creates, 'skipped': skipped}, ensure_ascii=False, indent=2))
    return 0

def find_record(records: list[dict[str, Any]], record_id: str) -> dict[str, Any]:
    for record in records:
        if record.get('REDACTED_465') == record_id:
            return record
    raise BridgeError(f'REDACTED_9129{record_id}')

def command_claim(args: argparse.Namespace) -> int:
    client, app_token, table_id = connection(args)
    types = field_types(client.list_fields(app_token, table_id))
    record = find_record(client.list_records(app_token, table_id), args.record_id)
    fields = record.get('fields') if isinstance(record.get('fields'), dict) else {}
    table_name = cell_text(fields.get('REDACTED_4590')).strip()
    if is_ignored(table_name):
        raise BridgeError(f'REDACTED_9130{table_name}')
    if cell_text(fields.get('REDACTED_4588')).strip() == 'REDACTED_4589':
        raise BridgeError(f'REDACTED_9131{table_name or args.record_id}REDACTED_9132')
    try:
        from scripts.aheng_runtime import package_operation_lease
    except ImportError:
        from aheng_runtime import package_operation_lease
    with package_operation_lease(table_name_to_state_name(table_name), 'REDACTED_9133'):
        stamp = iso_now()
        values = {'REDACTED_4588': 'REDACTED_9089', 'REDACTED_9113': args.worker, 'REDACTED_9114': args.thread_id, 'REDACTED_9134': stamp, 'REDACTED_9084': stamp}
        update = {'REDACTED_465': args.record_id, 'fields': existing_fields_only(values, types)}
        client.batch_update(app_token, table_id, [update])
        confirmed = find_record(client.list_records(app_token, table_id), args.record_id)
        confirmed_fields = confirmed.get('fields') if isinstance(confirmed.get('fields'), dict) else {}
        if cell_text(confirmed_fields.get('REDACTED_9114')).strip() != args.thread_id:
            raise BridgeError('REDACTED_9135')
        result = record_summary(confirmed)
        result.update({'REDACTED_4588': 'REDACTED_9089', 'REDACTED_9113': args.worker, 'REDACTED_9114': args.thread_id})
        print(json.dumps({'ok': True, 'claimed': result}, ensure_ascii=False, indent=2))
        return 0

def add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument('REDACTED_9136', default=DEFAULT_WIKI_TOKEN)
    parser.add_argument('REDACTED_9137', default=DEFAULT_SHEET_ID)
    parser.add_argument('REDACTED_62', default=DEFAULT_TABLE_ID)
    parser.add_argument('REDACTED_9138', default=DEFAULT_VIEW_ID)

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest='command', required=True)
    doctor = subparsers.add_parser('doctor', help='REDACTED_9139')
    add_common(doctor)
    doctor.set_defaults(func=command_doctor)
    listing = subparsers.add_parser('list', help='REDACTED_9140')
    add_common(listing)
    listing.add_argument('REDACTED_9141')
    listing.add_argument('REDACTED_9142', action='store_true', help='REDACTED_9143')
    listing.set_defaults(func=command_list)
    sync = subparsers.add_parser('sync', help='REDACTED_9144')
    add_common(sync)
    sync.add_argument('REDACTED_9145', action='store_true', help='REDACTED_9146')
    sync.add_argument('REDACTED_9147', action='store_true', help='REDACTED_9148')
    sync.add_argument('REDACTED_4620', action='append', default=[], help='REDACTED_9149')
    sync.add_argument('REDACTED_9150', action='store_true', help='REDACTED_9151')
    sync.add_argument('REDACTED_9152', default='', help='REDACTED_9153')
    sync.set_defaults(func=command_sync)
    claim = subparsers.add_parser('claim', help='REDACTED_9154')
    add_common(claim)
    claim.add_argument('REDACTED_469', required=True)
    claim.add_argument('REDACTED_9155', required=True)
    claim.add_argument('REDACTED_5173', default='REDACTED_9156')
    claim.set_defaults(func=command_claim)
    return parser

def main(argv: list[str] | None=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except RuntimeError as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
if __name__ == '__main__':
    raise SystemExit(main())
