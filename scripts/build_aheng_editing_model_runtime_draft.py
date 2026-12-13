from __future__ import annotations
import json
import os
from pathlib import Path
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SKILL_ROOT = Path(os.environ.get('JY_SKILL_ROOT') or 'REDACTED_6778')
SKILL_SCRIPTS = SKILL_ROOT / 'scripts'
if not (SKILL_SCRIPTS / 'jy_wrapper.py').is_file():
    raise ImportError(f'REDACTED_6779{SKILL_SCRIPTS}')
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))
from jy_wrapper import JyProject
from scripts.aheng_execution import _production_config, resolve_explicit_editing_cues
from scripts.jianying.native_templates import inject_native_templates
from scripts.jianying.plan_builder import _prepare_native_template_items, _register_global_effect_material
PROJECT_NAME = 'REDACTED_6780'
INPUT = ROOT / 'QA' / 'REDACTED_6781' / 'REDACTED_6782'
OUTPUT = ROOT / 'QA' / 'REDACTED_6781' / 'REDACTED_6783'
CARRIER = ROOT / 'training' / 'REDACTED_6784' / 'dingdingdang_ganfanle' / 'REDACTED_6785'
REPORT = ROOT / 'QA' / 'REDACTED_6781' / 'jianying-runtime-draft.json'

def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def _track_counts(draft_info: dict) -> dict[str, int]:
    counts: dict[str, int] = {}
    for track in draft_info.get('tracks', []):
        kind = str(track.get('type', 'unknown'))
        counts[kind] = counts.get(kind, 0) + len(track.get('segments', []))
    return counts

def main() -> int:
    payload = _read(INPUT)
    decision = _read(OUTPUT)
    config = _production_config()
    resolved = resolve_explicit_editing_cues(config, decision['nodes'])
    total_us = sum((int(row['voice']['duration_us']) for row in payload['nodes']))
    if not CARRIER.is_file():
        raise FileNotFoundError(CARRIER)
    final_root = Path(config['jianying_drafts_root'])
    final_dir = final_root / PROJECT_NAME
    staging_root = final_root.parent / 'REDACTED_6786'
    staging_dir = staging_root / PROJECT_NAME
    if final_dir.exists() or staging_dir.exists():
        raise FileExistsError(f'REDACTED_6787{final_dir}')
    staging_root.mkdir(parents=True, exist_ok=True)
    project = JyProject(PROJECT_NAME, width=1080, height=1920, drafts_root=str(staging_root), overwrite=True)
    carrier = project.add_media_safe(str(CARRIER), start_time=0, duration=total_us, source_start=0, track_name='REDACTED_6788')
    if carrier is None:
        raise RuntimeError('REDACTED_6789')
    carrier.volume = 0.0
    bgm_id = str(decision['bgm_id'])
    bgm_spec = config['food_bgm_catalog'][bgm_id]
    bgm = project.add_audio_safe(bgm_spec['path'], start_time=0, duration=total_us, track_name='REDACTED_6790')
    if bgm is None:
        raise RuntimeError(f'REDACTED_6791{bgm_id}')
    bgm.volume = 0.12
    node_ranges = []
    cursor = 0
    for node_index, node in enumerate(decision['nodes']):
        duration = int(node['voice']['duration_us'])
        node_ranges.append({'node': node_index, 'start_us': cursor, 'duration_us': duration, 'voice_duration_us': duration})
        project.add_text_simple(str(node['text']), start_time=cursor, duration=duration, track_name='REDACTED_6792', font_size=10.8)
        cursor += duration
    for item in resolved['sfx']:
        start_us = node_ranges[int(item['node'])]['start_us'] + int(item['offset_us'])
        segment = project.add_audio_safe(item['path'], start_time=start_us, duration=int(item['duration_us']), track_name='REDACTED_6793')
        if segment is None:
            raise RuntimeError(f"REDACTED_6794{item['path']}")
        segment.volume = float(item['volume'])
    for item in resolved['effects']:
        start_us = node_ranges[int(item['node'])]['start_us'] + int(item['offset_us'])
        segment = project.add_effect_simple(item['name'], start_time=start_us, duration=int(item['duration_us']), track_name='REDACTED_6795')
        if segment is None:
            raise RuntimeError(f"REDACTED_6796{item['name']}")
        _register_global_effect_material(project, segment)
    project.save()
    template_items = _prepare_native_template_items({'items': resolved['effect_captions']}, node_ranges, [])
    template_result = inject_native_templates(Path(project.draft_dir), config['native_template_donor'], template_items, track_name='REDACTED_6797')
    meta_path = Path(project.draft_dir) / 'draft_meta_info.json'
    meta = _read(meta_path)
    now_us = time.time_ns() // 1000
    meta.update({'draft_fold_path': str(final_dir).replace('\\', '/'), 'draft_name': PROJECT_NAME, 'draft_root_path': str(final_root).replace('\\', '/'), 'draft_is_invisible': False, 'draft_need_rename_folder': False, 'tm_draft_modified': now_us})
    meta_tmp = meta_path.with_suffix('REDACTED_3876')
    meta_tmp.write_text(json.dumps(meta, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    os.replace(meta_tmp, meta_path)
    os.replace(project.draft_dir, final_dir)
    draft_info_path = final_dir / 'draft_info.json'
    draft_info = _read(draft_info_path)
    counts = _track_counts(draft_info)
    required = {'video': 1, 'audio': 4, 'text': 6, 'effect': 1}
    missing = {kind: minimum for kind, minimum in required.items() if counts.get(kind, 0) < minimum}
    if missing:
        raise RuntimeError(f'REDACTED_6798{missing}REDACTED_6799{counts}')
    report = {'ok': True, 'project_name': PROJECT_NAME, 'draft_dir': str(final_dir), 'draft_info': str(draft_info_path), 'model_output': str(OUTPUT), 'creator_id': decision['creator_id'], 'editing_model_id': decision['editing_model_id'], 'training_sample_ids': decision['training_sample_ids'], 'bgm_id': bgm_id, 'ordinary_caption_mode': decision['ordinary_captions'], 'resolved_sfx_count': len(resolved['sfx']), 'resolved_effect_count': len(resolved['effects']), 'effect_caption_count': len(resolved['effect_captions']), 'template_result': template_result, 'track_segment_counts': counts, 'carrier_boundary': 'REDACTED_6800'}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
