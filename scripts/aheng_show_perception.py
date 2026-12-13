from __future__ import annotations
import copy
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
EDITORIAL_METHOD = 'REDACTED_5168'

def config(root):
    return json.loads((Path(root) / 'REDACTED_5169').read_text(encoding='utf-8-sig'))

def invoke(root, tool, arguments, *, dry_run=False):
    cfg = config(root)
    python = Path(cfg['python'])
    if not python.is_file():
        raise RuntimeError('REDACTED_5170' + str(python))
    if not dry_run and (not os.environ.get(cfg['api_key_env'])):
        raise RuntimeError('REDACTED_5171' + cfg['api_key_env'] + 'REDACTED_5172')
    payload = dict(arguments, model=cfg['model'], base_url=cfg['base_url'], dry_run=dry_run)
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
    if os.environ.get(cfg['api_key_env']):
        env['AHENG_SHOW_MODEL_API_KEY'] = os.environ[cfg['api_key_env']]
    process = subprocess.run([str(python), 'REDACTED_1274', str(Path(__file__).resolve()), 'REDACTED_5173', tool], input=json.dumps(payload, ensure_ascii=False), capture_output=True, encoding='utf-8', env=env, timeout=cfg['timeout_seconds'])
    if process.returncode:
        raise RuntimeError('REDACTED_5174' + str(process.returncode))
    blocks = json.loads(process.stdout)
    if not blocks:
        raise RuntimeError('REDACTED_5175')
    return blocks

def json_response(blocks):
    text = next((b['text'] for b in blocks if b.get('type') == 'text'), '').strip()
    if text.startswith('REDACTED_5176'):
        text = text.split('\n', 1)[1].rsplit('REDACTED_5176', 1)[0].strip()
    return json.loads(text)

def save_service_error(path, blocks):
    from scripts.aheng_show_highlights import save
    if any((b.get('text', '').startswith('REDACTED_5177') for b in blocks)):
        save(path, blocks)
        raise RuntimeError('REDACTED_5178' + str(path) + 'REDACTED_5179')

def _observe_qwen(run, data, candidates, *, root, caller=None):
    from scripts.aheng_show_highlights import identity, read, save
    caller = caller or (lambda tool, args: invoke(root, tool, args))
    cfg = config(root)
    result = {'input_identity': identity(data), 'candidates': [], 'events': [], 'roles': [], 'human_listened': False}
    for candidate in candidates:
        span = candidate['source_span']
        rows = [r for r in data['transcript'] if r['end_us'] > span['start_us'] and r['start_us'] < span['end_us']]
        cues = [{'id': r['id'], 'text': r['text'], 'speaker': r.get('speaker', ''), 'role': r.get('role', 'unknown'), 'start': (r['start_us'] - span['start_us']) / 1000000.0, 'end': (r['end_us'] - span['start_us']) / 1000000.0} for r in rows]
        prompt = 'REDACTED_5180' + json.dumps({'cues': cues}, ensure_ascii=False)
        args = {'file_path': data['source']['path'], 'media_type': 'video', 'prompt': prompt, 'start_time': span['start_us'] / 1000000.0, 'end_time': span['end_us'] / 1000000.0, 'fps': cfg['fps'], 'max_pixels': cfg['max_pixels']}
        binding = identity({'source': data['source'], 'args': args, 'model': cfg['model'], 'endpoint': cfg['base_url'], 'revision': cfg['revision']})
        path = Path(run) / 'perception' / (binding[:24] + 'REDACTED_454')
        if path.is_file():
            record = read(path)
            if record['binding'] != binding:
                raise ValueError('REDACTED_5181')
        else:
            blocks = caller('perceive_media', args)
            save_service_error(path.with_suffix('.failure.json'), blocks)
            record = {'binding': binding, 'raw': blocks}
            save(path, record)
        raw = json_response(record['raw'])
        allowed = {r['id'] for r in rows}
        roles = []
        for role in raw['roles']:
            if role['anchor_id'] not in allowed or role['role'] not in {'performer', 'partner', 'audience', 'unknown'}:
                raise ValueError('REDACTED_5182')
            roles.append({**role, 'basis': 'model_av_observation'})
        events = []
        for i, event in enumerate(raw['events']):
            a, b = (float(event['start']), float(event['end']))
            if event['anchor_id'] not in allowed or not math.isfinite(a + b) or (not 0 <= a < b <= (span['end_us'] - span['start_us']) / 1000000.0) or (event['kind'] not in {'reaction', 'laughter', 'cheer', 'pause', 'gesture', 'reversal'}):
                raise ValueError('REDACTED_5183')
            events.append({'id': f"{candidate['id']}REDACTED_5184{i + 1:03d}", **event, 'start_us': span['start_us'] + round(a * 1000000.0), 'end_us': span['start_us'] + round(b * 1000000.0), 'timing_basis': 'model_av_estimate', 'sampling_fps': cfg['fps']})
        result['candidates'].append({'id': candidate['id'], 'summary': raw['summary'], 'events': events, 'roles': roles, 'binding': binding})
        result['events'].extend(events)
        result['roles'].extend(roles)
    save(Path(run) / 'perception.json', result)
    return result

def _bounded_samples(rows, candidate, limit=16):
    span = candidate['source_span']
    payoff = next((row for row in rows if row['id'] == candidate['payoff_id']))
    priority = [payoff['start_us'], (payoff['start_us'] + payoff['end_us']) // 2, payoff['end_us']]
    priority += [payoff['end_us'] + delta for delta in (250000, 750000, 1500000, 2500000)]
    mids = [(row['start_us'] + row['end_us']) // 2 for row in rows]
    if len(mids) > 9:
        mids = [mids[round(i * (len(mids) - 1) / 8)] for i in range(9)]
    selected = []
    last_decodable_us = max(span['start_us'], span['end_us'] - 100000)
    for at in priority + mids + [span['start_us'] + 100000, span['end_us'] - 100000]:
        at = min(last_decodable_us, max(span['start_us'], at))
        if all((abs(at - old) >= 80000 for old in selected)):
            selected.append(at)
        if len(selected) == limit:
            break
    return sorted(selected)

def _low_audio_events(source, candidate, sequence):
    span = candidate['source_span']
    process = subprocess.run(['ffmpeg', 'REDACTED_1011', 'REDACTED_4146', 'REDACTED_1013', str(span['start_us'] / 1000000.0), 'REDACTED_1015', source['path'], 'REDACTED_1056', str((span['end_us'] - span['start_us']) / 1000000.0), 'REDACTED_1071', 'REDACTED_4147', 'REDACTED_5185', 'REDACTED_1068', 'null', '-'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if process.returncode:
        raise RuntimeError('REDACTED_5186')
    starts = [float(v) for v in re.findall('REDACTED_4149', process.stderr)]
    ends = [float(v) for v in re.findall('REDACTED_4150', process.stderr)]
    events = []
    for a, b in zip(starts, ends):
        if b <= a:
            continue
        events.append({'id': f"{candidate['id']}REDACTED_5187{sequence + len(events):03d}", 'anchor_id': candidate['payoff_id'], 'kind': 'low_audio', 'start_us': span['start_us'] + round(a * 1000000.0), 'end_us': span['start_us'] + round(b * 1000000.0), 'description': 'REDACTED_5188', 'timing_basis': 'REDACTED_5189'})
    return events

def _codex_evidence(run, data, candidates):
    from PIL import Image, ImageDraw
    from scripts.aheng_show_highlights import identity, save
    folder = Path(run) / 'perception'
    folder.mkdir(parents=True, exist_ok=True)
    result = {'backend': 'codex_evidence', 'input_identity': identity(data), 'candidates': [], 'events': [], 'roles': [], 'images': [], 'visual_samples': [], 'human_listened': False, 'joint_av_model': False}
    for candidate in candidates:
        span = candidate['source_span']
        rows = [r for r in data['transcript'] if r['end_us'] > span['start_us'] and r['start_us'] < span['end_us']]
        times = _bounded_samples(rows, candidate)
        key = identity({'source': data['source'], 'candidate': candidate, 'times': times})[:24]
        contact = folder / (key + '-continuous.jpg')
        events = []
        labels = []
        if not contact.is_file():
            sheet = Image.new('RGB', (1536, 4 * 260), 'REDACTED_4897')
            draw = ImageDraw.Draw(sheet)
            for i, at in enumerate(times):
                event_id = f"{candidate['id']}REDACTED_5190{i + 1:03d}"
                x, y = (i % 4 * 384, i // 4 * 260)
                frame_path = folder / f'{key}-{i:02d}REDACTED_2633'
                subprocess.run(['ffmpeg', 'REDACTED_998', 'error', 'REDACTED_1013', str(at / 1000000.0), 'REDACTED_1015', data['source']['path'], 'REDACTED_1020', '1', 'REDACTED_1017', 'REDACTED_5191', 'REDACTED_1021', str(frame_path)], check=True, capture_output=True)
                with Image.open(frame_path) as frame:
                    sheet.paste(frame, (x + (384 - frame.width) // 2, y + 32))
                draw.text((x + 8, y + 8), f'{event_id}  {at / 1000000.0:.3f}s', fill='white')
            sheet.save(contact, quality=90)
        for i, at in enumerate(times):
            event_id = f"{candidate['id']}REDACTED_5190{i + 1:03d}"
            event = {'id': event_id, 'anchor_id': candidate['payoff_id'], 'kind': 'visual_anchor', 'start_us': max(span['start_us'], at - 40000), 'end_us': min(span['end_us'], at + 40000), 'description': 'REDACTED_5192', 'timing_basis': 'ffmpeg_source_frame'}
            if event['end_us'] <= event['start_us']:
                event['end_us'] = min(span['end_us'], event['start_us'] + 1)
            events.append(event)
            labels.append({'event_id': event_id, 'main_us': at})
        events.extend(_low_audio_events(data['source'], candidate, len(events) + 1))
        result['candidates'].append({'id': candidate['id'], 'summary': 'REDACTED_5193', 'events': events, 'roles': [], 'binding': key})
        result['events'].extend(events)
        result['images'].append(str(contact))
        result['visual_samples'].append({'candidate_id': candidate['id'], 'image': str(contact), 'samples': labels, 'limitation': 'REDACTED_5194'})
    save(Path(run) / 'perception.json', result)
    return result

def observe(run, data, candidates, *, root, caller=None):
    cfg = config(root)
    if cfg.get('backend', 'qwen_omni') == 'codex_evidence' and caller is None:
        return _codex_evidence(run, data, candidates)
    return _observe_qwen(run, data, candidates, root=root, caller=caller)

def apply_roles(rows, observation):
    rows = copy.deepcopy(rows)
    for row in rows:
        options = {r['role'] for r in observation['roles'] if r['anchor_id'] == row['id'] and r['role'] != 'unknown' and r['evidence'].strip()}
        if row.get('role', 'unknown') == 'unknown' and len(options) == 1:
            row['role'] = options.pop()
            row['role_basis'] = 'model_av_observation_not_human_confirmation'
    return rows

def extend_schema(schema):
    schema = copy.deepcopy(schema)
    fields = schema['properties']['clips']['items']['properties']
    timing_fields = {'start_id': {'type': 'string'}, 'end_id': {'type': 'string'}, 'start_edge': {'type': 'string', 'enum': ['start', 'end']}, 'end_edge': {'type': 'string', 'enum': ['start', 'end']}, 'start_offset_ms': {'type': 'integer'}, 'end_offset_ms': {'type': 'integer'}}
    timing = {'type': 'object', 'properties': timing_fields, 'required': list(timing_fields), 'REDACTED_11': False}
    for key in ('effects', 'stickers', 'native_effects', 'cached_materials', 'shots', 'music', 'reactions'):
        if key not in fields:
            continue
        item = fields[key]['items']
        item['properties']['timing'] = copy.deepcopy(timing)
        item['required'].append('timing')
    fields['effects']['items']['properties']['kind']['enum'] += ['inner_thought', 'reaction_text']
    fields['stickers']['items']['properties']['kind']['enum'] += ['coins', 'reaction_text']
    fields['stickers']['items']['properties']['text'] = {'type': 'string'}
    fields['stickers']['items']['required'].append('text')
    return schema

def interval(item, fallback, anchors, events, span):
    timing = item.get('timing')
    if not timing or (not timing['start_id'] and (not timing['end_id'])):
        if timing and (timing['start_offset_ms'] or timing['end_offset_ms']):
            raise ValueError('REDACTED_5195')
        return fallback
    catalog = {r['id']: r for r in events}
    catalog.update({key: {'start_us': row['start_us'] + span['start_us'], 'end_us': row['end_us'] + span['start_us']} for key, row in anchors.items()})
    start, end = (catalog[timing[key + '_id']][timing[key + '_edge'] + '_us'] + timing[key + '_offset_ms'] * 1000 - span['start_us'] for key in ('start', 'end'))
    if not 0 <= start < end <= span['end_us'] - span['start_us']:
        raise ValueError('REDACTED_5196')
    return (start, end)

def doctor(root):
    cfg = config(root)
    if cfg.get('backend') == 'codex_evidence':
        from scripts.aheng_copy_authoring import resolve_codex_executable
        return {'status': 'ready', 'backend': 'codex_evidence', 'codex': str(resolve_codex_executable()), 'ffmpeg': shutil.which('ffmpeg'), 'credential_present': True, 'credential_env': None, 'live_av_verified': False, 'joint_av_model': False, 'optional_qwen_credential_present': bool(os.environ.get(cfg['api_key_env'])), 'scope': 'show_highlights_only'}
    preview = invoke(root, 'perceive_media', {'file_path': 'installation-check.mp4', 'media_type': 'video', 'prompt': 'REDACTED_5197', 'start_time': 0, 'end_time': 1, 'fps': cfg['fps'], 'max_pixels': cfg['max_pixels']}, dry_run=True)
    ready = bool(os.environ.get(cfg['api_key_env']))
    return {'status': 'configured_not_live_verified' if ready else 'installed_credentials_missing', 'runtime': cfg['python'], 'upstream': cfg['upstream'], 'revision': cfg['revision'], 'model': cfg['model'], 'credential_present': ready, 'credential_env': cfg['api_key_env'], 'upstream_dry_run': json_response(preview), 'live_av_verified': False, 'scope': 'show_highlights_only'}

def transcribe(root, media, output, *, language=None):
    from scripts.aheng_show_highlights import file_identity, identity, probe, read, save, load_transcript
    media, output = (Path(media).resolve(strict=True), Path(output).resolve())
    source = file_identity(media)
    metadata = probe(media)
    cfg = config(root)
    backend = cfg.get('backend', 'qwen_omni')
    binding = identity({'source': source, 'language': language, 'model': cfg.get('local_asr_model') if backend == 'codex_evidence' else cfg['model'], 'backend': backend, 'chunk_context_us': 8000000, 'base_url': cfg['base_url'], 'revision': cfg['revision']})
    if output.is_file():
        previous = read(output)
        if previous.get('binding') != binding:
            raise ValueError('REDACTED_5198')
        load_transcript(output, metadata['duration_us'])
        return {'status': 'reused', 'transcript': str(output), 'human_verified': False}
    if backend == 'codex_evidence':
        from scripts.aheng_smart_edit import get_local_timing_model
        model_name = cfg.get('local_asr_model', 'medium')
        model = get_local_timing_model(model_name)
        stream, info = model.transcribe(str(media), language=language, beam_size=5, vad_filter=True, word_timestamps=False, condition_on_previous_text=True)
        segments = [{'start': float(row.start), 'end': float(row.end), 'text': row.text.strip(), 'speaker': '', 'role': 'unknown', 'timing_precision': 'segment', 'timing_basis': 'local_faster_whisper_segment'} for row in stream if row.text.strip() and row.end > row.start]
        if not segments:
            raise ValueError('REDACTED_5199')
        if file_identity(media) != source:
            raise ValueError('REDACTED_5200')
        save(output, {'binding': binding, 'source': source, 'segments': segments, 'human_verified': False, 'language': info.language, 'speaker_identity_scope': 'not_diarized_role_unknown'})
        load_transcript(output, metadata['duration_us'])
        return {'status': 'transcribed', 'transcript': str(output), 'segments': len(segments), 'human_verified': False, 'backend': 'local_faster_whisper', 'speaker_diarized': False}
    if not os.environ.get(cfg['api_key_env']):
        raise RuntimeError('REDACTED_5201' + cfg['api_key_env'] + 'REDACTED_5202')
    cache = output.parent / ('REDACTED_5203' + binding[:20])
    cache.mkdir(parents=True, exist_ok=True)
    segments = []
    for n, start in enumerate(range(0, metadata['duration_us'], 180000000)):
        core_end = min(start + 180000000, metadata['duration_us'])
        left, end = (max(0, start - 8000000), min(core_end + 8000000, metadata['duration_us']))
        raw_path = cache / f'{n:04d}REDACTED_454'
        if raw_path.is_file():
            raw = read(raw_path)
        else:
            clip = cache / f'{n:04d}REDACTED_558'
            if not clip.is_file():
                subprocess.run(['ffmpeg', 'REDACTED_998', 'error', 'REDACTED_1013', str(left / 1000000.0), 'REDACTED_1015', str(media), 'REDACTED_1056', str((end - left) / 1000000.0), 'REDACTED_1071', 'REDACTED_1072', '1', 'REDACTED_1064', '16000', str(clip)], check=True)
            args = {'file_path': str(clip), 'media_type': 'audio', 'format': 'json'}
            if language:
                args['language'] = language
            raw = invoke(root, 'omni_multi_speaker_asr', args)
            save_service_error(cache / f'{n:04d}.failure.json', raw)
            save(raw_path, raw)
        result = json_response(raw)
        if any((b.get('text', '').startswith('REDACTED_5204') for b in raw[1:])):
            raise ValueError('REDACTED_5205')
        for segment in result['segments']:
            a, b = (float(segment['start']), float(segment['end']))
            if not math.isfinite(a + b) or not 0 <= a < b <= (end - left) / 1000000.0:
                raise ValueError('REDACTED_5206')
            if not start <= left + (a + b) / 2 * 1000000.0 < core_end:
                continue
            segments.append({'start': left / 1000000.0 + a, 'end': left / 1000000.0 + b, 'text': segment['text'], 'speaker': f"W{n:04d}:{segment['speaker']}", 'role': 'unknown', 'timing_precision': 'segment', 'timing_basis': 'model_asr_estimate'})
    segments.sort(key=lambda row: row['start'])
    if file_identity(media) != source:
        raise ValueError('REDACTED_5207')
    save(output, {'binding': binding, 'source': source, 'segments': segments, 'human_verified': False, 'speaker_identity_scope': 'chunk_local_not_cross_chunk_verified'})
    load_transcript(output, metadata['duration_us'])
    return {'status': 'transcribed', 'transcript': str(output), 'segments': len(segments), 'human_verified': False}

def worker(tool):
    if tool not in {'perceive_media', 'omni_multi_speaker_asr'}:
        raise ValueError('REDACTED_5208')
    from importlib import import_module
    module = import_module('REDACTED_5209' + tool)
    arguments = json.load(sys.stdin)
    if not arguments.get('dry_run') and os.environ.get('AHENG_SHOW_MODEL_API_KEY'):
        arguments['api_key'] = os.environ['AHENG_SHOW_MODEL_API_KEY']
    module.TOOL['args'].model_validate(arguments)
    print(json.dumps(module.handle(arguments), ensure_ascii=False))
if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'REDACTED_5173':
        worker(sys.argv[2])
    else:
        raise SystemExit('REDACTED_5210')
