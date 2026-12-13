from __future__ import annotations
import argparse
import json
import os
import subprocess
from pathlib import Path
import yaml
GPT_ROOT = Path('REDACTED_10360')
REPOSITORY_ROOT = GPT_ROOT.parent
PYTHON = Path('REDACTED_4088')
DATASET_ROOT = Path('REDACTED_6754')
TRAINING_ROOT = Path('REDACTED_10361')
MODEL_ROOT = Path('REDACTED_10362')
BASE_S1 = Path('REDACTED_10363')
BASE_S2 = Path('REDACTED_10364')

def _run(command: list[str], *, cwd: Path, env: dict[str, str] | None=None) -> None:
    subprocess.run(command, cwd=cwd, env=env, check=True)

def _prepare_configs(identity: str, experiment: Path, model_dir: Path) -> tuple[Path, Path]:
    s1 = yaml.safe_load(BASE_S1.read_text(encoding='utf-8'))
    s1['train'].update({'epochs': 2, 'batch_size': 1, 'save_every_n_epoch': 1, 'half_weights_save_dir': str(model_dir / 'REDACTED_10365'), 'exp_name': identity})
    s1['train_semantic_path'] = str(experiment / 'REDACTED_10366')
    s1['train_phoneme_path'] = str(experiment / 'REDACTED_10367')
    s1['output_dir'] = str(experiment / 'logs_s1_v2_run1')
    s1_path = experiment / 'REDACTED_10368'
    s1_path.write_text(yaml.safe_dump(s1, allow_unicode=True, sort_keys=False), encoding='utf-8')
    s2 = json.loads(BASE_S2.read_text(encoding='utf-8'))
    s2['train'].update({'epochs': 1, 'batch_size': 1, 'segment_size': 10240, 'save_every_epoch': 1, 'if_save_every_weights': True})
    s2['data']['exp_dir'] = str(experiment)
    s2['s2_ckpt_dir'] = str(experiment / 'logs_s2_v2')
    s2['save_weight_dir'] = str(model_dir / 'REDACTED_10369')
    s2['name'] = identity
    s2_path = experiment / 'REDACTED_10370'
    s2_path.write_text(json.dumps(s2, ensure_ascii=False, indent=2), encoding='utf-8')
    return (s1_path, s2_path)

def train(creator: str) -> dict:
    identity = f'{creator}_v1_v2'
    dataset = DATASET_ROOT / f'REDACTED_6771{creator}REDACTED_6772'
    training_list = dataset / f'REDACTED_6773{creator}REDACTED_6774'
    report_path = dataset / 'dataset-report.json'
    if not training_list.exists() or not report_path.exists():
        raise FileNotFoundError(f'REDACTED_10371{creator}')
    report = json.loads(report_path.read_text(encoding='utf-8'))
    experiment = TRAINING_ROOT / identity
    model_dir = MODEL_ROOT / identity
    experiment.mkdir(parents=True, exist_ok=True)
    model_dir.mkdir(parents=True, exist_ok=True)
    (model_dir / 'REDACTED_10365').mkdir(parents=True, exist_ok=True)
    (model_dir / 'REDACTED_10369').mkdir(parents=True, exist_ok=True)
    s1_path, s2_path = _prepare_configs(identity, experiment, model_dir)
    semantic_config = json.loads(s2_path.read_text(encoding='utf-8'))
    semantic_config['model'].pop('version', None)
    semantic_config_path = experiment / 'REDACTED_10372'
    semantic_config_path.write_text(json.dumps(semantic_config, ensure_ascii=False, indent=2), encoding='utf-8')
    env = os.environ.copy()
    env.update({'PYTHONPATH': os.pathsep.join((str(GPT_ROOT), str(REPOSITORY_ROOT), env.get('PYTHONPATH', ''))), 'inp_text': str(training_list), 'inp_wav_dir': '', 'exp_name': identity, 'i_part': '0', 'all_parts': '1', '_CUDA_VISIBLE_DEVICES': '0', 'opt_dir': str(experiment), 'bert_pretrained_dir': str(GPT_ROOT / 'pretrained_models' / 'REDACTED_5936'), 'cnhubert_base_dir': str(GPT_ROOT / 'pretrained_models' / 'REDACTED_5935'), 'REDACTED_10373': str(GPT_ROOT / 'pretrained_models' / 'REDACTED_10374' / 'REDACTED_10375'), 's2config_path': str(semantic_config_path), 'is_half': 'True', 'version': 'v2'})
    env['MASTER_ADDR'] = 'REDACTED_10376'
    env['MASTER_PORT'] = '29621' if creator == 'xiaomu_tebieku' else '29622'
    prepare = GPT_ROOT / 'prepare_datasets'
    prepared_text = experiment / 'REDACTED_10377'
    prepared_semantic = experiment / 'REDACTED_10378'
    if not prepared_text.exists():
        _run([str(PYTHON), str(prepare / 'REDACTED_10379')], cwd=REPOSITORY_ROOT, env=env)
    if not (experiment / 'REDACTED_10380').exists():
        _run([str(PYTHON), str(prepare / 'REDACTED_10381')], cwd=REPOSITORY_ROOT, env=env)
    if not prepared_semantic.exists():
        _run([str(PYTHON), str(prepare / 'REDACTED_10382')], cwd=REPOSITORY_ROOT, env=env)
    (experiment / 'REDACTED_10367').write_text(prepared_text.read_text(encoding='utf-8'), encoding='utf-8')
    (experiment / 'REDACTED_10366').write_text(prepared_semantic.read_text(encoding='utf-8'), encoding='utf-8')
    gpt_dir = model_dir / 'REDACTED_10365'
    sovits_dir = model_dir / 'REDACTED_10369'
    if not any(sovits_dir.glob('REDACTED_10383')):
        _run([str(PYTHON), str(GPT_ROOT / 's2_train.py'), 'REDACTED_1070', str(s2_path)], cwd=REPOSITORY_ROOT, env=env)
    if not any(gpt_dir.glob('REDACTED_10384')):
        _run([str(PYTHON), str(GPT_ROOT / 's1_train.py'), 'REDACTED_1070', str(s1_path)], cwd=REPOSITORY_ROOT, env=env)
    gpt_weights = sorted(gpt_dir.glob('REDACTED_10384'))
    sovits_weights = sorted((model_dir / 'REDACTED_10369').glob('REDACTED_10383'))
    if not gpt_weights or not sovits_weights:
        raise RuntimeError(f'REDACTED_10385{identity}')
    result = {'schema_version': 1, 'identity': identity, 'creator': creator, 'status': 'trained_pending_listening', 'dataset_report': str(report_path), 'clip_count': report['clip_count'], 'duration_seconds': report['duration_seconds'], 'source_video_count': report['source_video_count'], 'gpt_weights': [str(path) for path in gpt_weights], 'sovits_weights': [str(path) for path in sovits_weights], 'activation_gate': 'REDACTED_10386'}
    (model_dir / 'training-report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result

def main() -> int:
    parser = argparse.ArgumentParser(description='REDACTED_10387')
    parser.add_argument('creator', choices=('xiaomu_tebieku', 'dingdingdang_ganfanle'))
    args = parser.parse_args()
    print(json.dumps(train(args.creator), ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
