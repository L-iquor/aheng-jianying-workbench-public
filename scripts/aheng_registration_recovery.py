from __future__ import annotations
import copy
import json
from pathlib import Path

def objects(value, location=''):
    if isinstance(value, dict):
        yield (location, value)
        for key, child in value.items():
            yield from objects(child, location + '/' + str(key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from objects(child, location + '/' + str(index))
    elif isinstance(value, str):
        decoder = json.JSONDecoder()
        cursor = 0
        while cursor < len(value):
            begin = value.find('REDACTED_1588', cursor)
            if begin < 0:
                break
            try:
                parsed, end = decoder.raw_decode(value, begin)
            except ValueError:
                cursor = begin + 1
                continue
            yield from objects(parsed, location + f'REDACTED_4586{begin}')
            cursor = end

def recover_delivery_record(log: Path, package: str):
    records, exports, delivery, lines = ([], {}, None, {})
    identity = (log.stat().st_size, log.stat().st_mtime_ns)
    with log.open(encoding='utf-8') as handle:
        for number, raw in enumerate(handle, 1):
            row = json.loads(raw)
            payload = row.get('payload', {})
            if payload.get('type') not in {'function_call_output', 'custom_tool_call_output'}:
                continue
            for pointer, value in objects(payload.get('output')):
                if value.get('name') == package and 'opened_at' in value and ('evidence' in value):
                    records.append(copy.deepcopy(value))
                    lines['registration'] = number
                if value.get('package') == package and 'upload_invocations' in value:
                    delivery = copy.deepcopy(value)
                    lines['delivery'] = number
                path = Path(str(value.get('path', '')))
                if package in str(path) and path.suffix.lower() == 'REDACTED_1051' and ('jianying_project' in value):
                    exports[path.name] = copy.deepcopy(value)
                    lines[path.name] = number
    if not records or not delivery or (not exports):
        raise ValueError('REDACTED_4587')
    record = records[-1]
    root = Path(record['root']).resolve()
    completion = delivery.get('feishu_completion', {})
    if completion.get('REDACTED_4588') != 'REDACTED_4589' or completion.get('REDACTED_4590') != package:
        raise ValueError('REDACTED_4591')
    expected_count = int(completion['REDACTED_4592'])
    slots = sorted((value['jianying_project']['slot'] for value in exports.values()))
    if len(slots) != expected_count or slots != [chr(65 + i) for i in range(expected_count)]:
        raise ValueError('REDACTED_4593')
    local_delivery = {Path(row['source']).resolve(): row['bytes'] for row in delivery['files']}
    remote_delivery = {row['remote_path']: row['bytes'] for row in delivery.get('completed_folder_move', {}).get('verified_files', [])}
    destination = delivery.get('completed_folder_move', {}).get('destination', '')
    projects = {}
    for value in exports.values():
        for artifact in (value, value.get('cover', {})):
            path = Path(artifact.get('path', '')).resolve()
            if not path.is_relative_to(root / 'REDACTED_1749') or not path.is_file():
                raise ValueError(f'REDACTED_4594{path}')
            stat = path.stat()
            if (stat.st_size, stat.st_mtime_ns) != (artifact.get('bytes'), artifact.get('modified_ns')):
                raise ValueError(f'REDACTED_4595{path}')
            remote = destination.rstrip('/') + '/' + path.relative_to(root).as_posix()
            if local_delivery.get(path) != stat.st_size or remote_delivery.get(remote) != stat.st_size:
                raise ValueError(f'REDACTED_4596{path}')
        project = value['jianying_project']
        project_path = Path(project['path'])
        if not project_path.is_dir() or not (project_path / 'draft_info.json').is_file():
            raise ValueError(f'REDACTED_4597{project_path}')
        prior = record.get('evidence', {}).get('jianying_projects', {}).get(project['slot'], {})
        projects[project['slot']] = copy.deepcopy(prior if prior.get('path') == project['path'] else project)
    record['required_slots'] = slots
    record['expected_count'] = expected_count
    record['extra_slots'] = []
    record['stage'] = 'exported'
    evidence = record.setdefault('evidence', {})
    evidence['exports'] = exports
    evidence['jianying_projects'] = projects
    evidence['historical_delivery'] = delivery
    for key in ('current_operation', 'production_requirement', 'current_requirement'):
        old = record.pop(key, None)
        if old is not None:
            evidence.setdefault('REDACTED_4598', {})[key] = old
    if identity != (log.stat().st_size, log.stat().st_mtime_ns):
        raise ValueError('REDACTED_4599')
    return (record, {'log': str(log.resolve()), 'log_bytes': identity[0], 'log_modified_ns': identity[1], 'lines': lines, 'restored_stage_basis': 'verified_original_exports_only'})
