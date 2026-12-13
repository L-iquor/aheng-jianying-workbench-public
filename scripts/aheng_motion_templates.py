from __future__ import annotations
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess

def render_text_template(material, text, duration_us):
    spec = material['motion_template']
    source = Path(spec['source_path'])
    data = source.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != spec['source_sha256']:
        raise ValueError('REDACTED_3898')
    templates = json.loads(data.decode('utf-8-sig'))
    template = next((row for row in templates if row['id'] == spec['template_id']))
    field = spec['text_property']
    fields = {row['key']: row for row in template['propSchema']}
    if field not in fields or fields[field]['type'] != 'text':
        raise ValueError('REDACTED_3899')
    if not isinstance(text, str) or not text.strip():
        raise ValueError('REDACTED_3900')
    if type(duration_us) is not int or duration_us <= 0:
        raise ValueError('REDACTED_3901')
    runtime = Path(spec['runtime_path'])
    cli = runtime / 'REDACTED_3902'
    if not cli.is_file():
        raise FileNotFoundError(cli)
    fps = int(template['fps'])
    frames = math.ceil(duration_us * fps / 1000000)
    props = dict(template['props'])
    props.update(spec.get('default_props', {}))
    props[field] = text.strip()
    identity = {'source_sha256': digest, 'template_id': template['id'], 'props': props, 'frames': frames, 'fps': fps, 'remotion_version': json.loads((runtime / 'REDACTED_3903').read_text())['version']}
    key = hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    directory = runtime / 'renders' / key
    directory.mkdir(parents=True, exist_ok=True)
    output = directory / 'animation.mov'
    node = shutil.which('node')
    ffprobe = shutil.which('ffprobe')
    if not node or not ffprobe:
        raise FileNotFoundError('REDACTED_3904')

    def probe():
        info = json.loads(subprocess.check_output([ffprobe, 'REDACTED_998', 'error', 'REDACTED_999', 'REDACTED_1000', 'REDACTED_3905', 'REDACTED_1002', 'REDACTED_3906', 'REDACTED_1004', 'json', str(output)], text=True))
        stamps = [round(float(frame['best_effort_timestamp_time']) * 1000000) for frame in info['frames']]
        info = {**info['streams'][0], 'media_frame_times_us': stamps}
        if int(info['nb_frames']) != frames or info['width'] != template['width'] or info['height'] != template['height'] or (not info['pix_fmt'].startswith('yuva')):
            raise ValueError('REDACTED_3907')
        if len(stamps) != frames or stamps[0] != 0 or any((a >= b for a, b in zip(stamps, stamps[1:]))):
            raise ValueError('REDACTED_3908')
        return info
    if not output.is_file():
        match = re.match('REDACTED_3909', template['code'])
        if not match:
            raise ValueError('REDACTED_3910')
        entry = directory / 'index.tsx'
        entry.write_text('REDACTED_3911' + template['code'] + '\n' + 'REDACTED_3912' + match[1] + 'REDACTED_3913' + str(frames) + 'REDACTED_3914' + str(fps) + 'REDACTED_3915' + str(template['width']) + 'REDACTED_3916' + str(template['height']) + 'REDACTED_3917' + json.dumps({'item': {'props': props}}, ensure_ascii=False) + 'REDACTED_3918', encoding='utf-8')
        pending = directory / 'pending.mov'
        command = [node, str(cli), 'render', str(entry), 'Animation', str(pending), 'REDACTED_3919', 'REDACTED_3920', 'REDACTED_3921', 'REDACTED_3922', 'REDACTED_3923']
        if spec.get('browser_executable'):
            command.append('REDACTED_3924' + spec['browser_executable'])
        environment = os.environ.copy()
        if os.name == 'nt':
            for key in list(environment):
                if key.casefold() == '__compat_layer':
                    layers = environment[key].split()
                    remaining = [layer for layer in layers if layer.casefold() != 'REDACTED_3925']
                    if remaining:
                        environment[key] = ' '.join(remaining)
                    else:
                        environment.pop(key)
        subprocess.run(command, cwd=runtime, check=True, env=environment)
        pending.replace(output)
        try:
            probe()
        except Exception:
            output.unlink()
            raise
        (directory / 'input.json').write_text(json.dumps(identity, ensure_ascii=False, indent=2), encoding='utf-8')
    info = probe()
    return {**material, 'media_path': str(output), 'media_kind': 'animation', 'media_duration_us': round(frames * 1000000 / fps), 'duration_us': duration_us, 'media_width': info['width'], 'media_height': info['height'], 'frame_count': frames, 'media_frame_times_us': info['media_frame_times_us'], 'media_pixel_format': info['pix_fmt'], 'sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'preview_text': text.strip(), 'rendered_text': text.strip()}
