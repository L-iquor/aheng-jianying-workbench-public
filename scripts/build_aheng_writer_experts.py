from __future__ import annotations
import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS = ROOT / 'skills' / 'REDACTED_7267' / 'references' / 'REDACTED_7268'
DEFAULT_HOOKS = ROOT / 'training' / 'REDACTED_2353' / 'REDACTED_7269'
DEFAULT_OUTPUT = ROOT / 'training' / 'REDACTED_2353' / 'built'
DEFAULT_REPORT = ROOT / 'training' / 'REDACTED_2353' / 'build-report.json'
DEFAULT_ADAPTER_ROOT = ROOT / 'training' / 'REDACTED_2353' / 'adapters'
EXPERT_BY_PREFIX = {'liangliang': 'ait_liangliang', 'user': 'ait_liangliang', 'xiaomu': 'xiaomu_tebieku', 'xiebrorou': 'xiebrorou', 'dingdingdang': 'dingdingdang_ganfanle', 'xiuming': 'xiuming'}
EXPERTS = {'ait_liangliang': {'display_name': 'REDACTED_6614', 'minimum_full_scripts': 10}, 'xiaomu_tebieku': {'display_name': 'REDACTED_4081', 'minimum_full_scripts': 10}, 'xiebrorou': {'display_name': 'REDACTED_1452', 'minimum_full_scripts': 10}, 'dingdingdang_ganfanle': {'display_name': 'REDACTED_4082', 'minimum_full_scripts': 10}, 'xiuming': {'display_name': 'XiuMING', 'minimum_full_scripts': 10}, 'universal_promo': {'display_name': 'REDACTED_7270', 'minimum_full_scripts': 2}}

def _parse_block(block: str) -> dict[str, Any] | None:
    sample_match = re.search('REDACTED_7271', block, flags=re.MULTILINE)
    if sample_match is None:
        return None
    sample_id = sample_match.group(1).strip()
    prefix = sample_id.split('_', 1)[0]
    expert_id = EXPERT_BY_PREFIX.get(prefix)
    if expert_id is None:
        return None
    title_match = re.search('REDACTED_7272', block, flags=re.MULTILINE)
    source_match = re.search('REDACTED_7273', block, flags=re.MULTILINE)
    lines = [(int(position), text.strip()) for position, text in re.findall('REDACTED_7274', block, flags=re.MULTILINE) if text.strip()]
    lines.sort(key=lambda item: item[0])
    if not lines:
        raise ValueError(f'REDACTED_7275{sample_id}REDACTED_7276')
    return {'sample_id': sample_id, 'expert_id': expert_id, 'title': title_match.group(1).strip() if title_match else sample_id, 'source': source_match.group(1).strip() if source_match else '', 'lines': [{'position': position, 'text': text} for position, text in lines], 'full_text': '\n'.join((text for _, text in lines))}

def load_full_script_samples(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding='utf-8-sig')
    samples = [parsed for block in re.split('REDACTED_7277', text, flags=re.MULTILINE) if (parsed := _parse_block(block)) is not None]
    identities = [sample['sample_id'] for sample in samples]
    if len(set(identities)) != len(identities):
        raise ValueError('REDACTED_7278')
    return samples

def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for number, raw in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), start=1):
        if not raw.strip():
            continue
        row = json.loads(raw)
        if not isinstance(row, dict):
            raise ValueError(f'{path}:{number}REDACTED_6924')
        rows.append(row)
    return rows

def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join((json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n' for row in rows)), encoding='utf-8')

def build(corpus: Path, hooks_path: Path, output: Path, report_path: Path | None=DEFAULT_REPORT, adapter_root: Path=DEFAULT_ADAPTER_ROOT) -> dict[str, Any]:
    samples = load_full_script_samples(corpus)
    hooks = load_jsonl(hooks_path)
    dapt_rows = [{'sample_id': sample['sample_id'], 'expert_id': sample['expert_id'], 'title': sample['title'], 'source': sample['source'], 'text': f"REDACTED_6765{sample['expert_id']}REDACTED_7279{sample['full_text']}", 'training_stage': 'continued_pretraining', 'input_authority': 'complete_continuous_original_script'} for sample in samples]
    hook_rows = []
    for row in hooks:
        full_text = str(row.get('full_text', '')).strip()
        if not full_text:
            raise ValueError('REDACTED_7280')
        hook_rows.append({**row, 'expert_id': 'universal_promo', 'text': f'REDACTED_7281{full_text}', 'training_stage': 'continued_pretraining', 'input_authority': 'verbatim_user_wording'})
    output.mkdir(parents=True, exist_ok=True)
    write_jsonl(output / 'REDACTED_6753', dapt_rows)
    write_jsonl(output / 'REDACTED_7282', hook_rows)
    counts = Counter((row['expert_id'] for row in dapt_rows))
    counts['universal_promo'] = len(hook_rows)
    readiness = {}
    adapter_training = {}
    for expert_id, config in EXPERTS.items():
        available = counts.get(expert_id, 0)
        minimum = int(config['minimum_full_scripts'])
        readiness[expert_id] = {'display_name': config['display_name'], 'available_full_scripts': available, 'minimum_full_scripts': minimum, 'missing_full_scripts': max(0, minimum - available), 'ready_for_first_lora': available >= minimum}
        report = adapter_root / expert_id / 'training-report.json'
        weights = adapter_root / expert_id / 'adapter_model.safetensors'
        if report.is_file() and weights.is_file():
            adapter_report = json.loads(report.read_text(encoding='utf-8'))
            qualification_path = adapter_root / expert_id / 'production-qualification.json'
            qualification = json.loads(qualification_path.read_text(encoding='utf-8-sig')) if qualification_path.is_file() else {}
            adapter_training[expert_id] = {'status': 'trained_adapter_weights_created' if qualification.get('production_allowed') is not False else 'trained_adapter_failed_production_qualification', 'adapter_path': str(weights.resolve()), 'full_script_count': int(adapter_report.get('full_script_count', 0)), 'baseline_training_set_loss': adapter_report.get('baseline_training_set_loss'), 'final_training_set_loss': adapter_report.get('final_training_set_loss'), 'user_content_acceptance': 'pending', 'production_allowed': qualification.get('production_allowed'), 'production_qualification': qualification.get('qualification', 'not_tested'), 'qualification_evidence': qualification.get('evidence')}
        else:
            adapter_training[expert_id] = {'status': 'not_trained', 'missing_full_scripts': max(0, minimum - available)}
    manifest = {'schema_version': 1, 'model_family': 'aheng_writer_experts', 'routing': {'kind': 'hard_top_1', 'adapter_mixing_allowed': False, 'experts': list(EXPERTS)}, 'training_stages': ['creator_continued_pretraining', 'reference_conditioned_sft_requires_approved_fact_to_script_pairs', 'real_failure_dpo_requires_user_chosen_and_rejected_pairs', 'automatic_router_requires_same_task_multi_expert_rankings'], 'current_counts': dict(sorted(counts.items())), 'readiness': readiness, 'adapter_training': adapter_training, 'generated_files': ['REDACTED_6753', 'REDACTED_7282']}
    (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    return manifest

def main() -> int:
    parser = argparse.ArgumentParser(description='REDACTED_7283')
    parser.add_argument('REDACTED_6686', type=Path, default=DEFAULT_CORPUS)
    parser.add_argument('REDACTED_7284', type=Path, default=DEFAULT_HOOKS)
    parser.add_argument('REDACTED_820', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('REDACTED_1182', type=Path, default=DEFAULT_REPORT)
    parser.add_argument('REDACTED_6688', type=Path, default=DEFAULT_ADAPTER_ROOT)
    args = parser.parse_args()
    manifest = build(args.corpus, args.hooks, args.output, args.report, args.adapter_root)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
