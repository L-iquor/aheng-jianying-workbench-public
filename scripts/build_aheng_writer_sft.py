from __future__ import annotations
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ROOT = ROOT / 'training' / 'REDACTED_2353' / 'sft'
AUTHOR_DAPT = ROOT / 'training' / 'REDACTED_2353' / 'built' / 'REDACTED_6753'
TANXIANGJU = Path('REDACTED_7285')
CAT_BIRD = Path('REDACTED_7286')
SYSTEM_TEXT = 'REDACTED_7287'

def read_copy(path: Path, expected_sample_id: str) -> tuple[str, str]:
    payload = json.loads(path.read_text(encoding='utf-8'))
    reference = payload.get('reference_input') or {}
    actual_id = str(reference.get('sample_id', ''))
    if actual_id != expected_sample_id:
        raise ValueError(f'{path}REDACTED_7288{actual_id} != {expected_sample_id}')
    lines = reference.get('lines') or []
    if not isinstance(lines, list) or not lines:
        raise ValueError(f'{path}REDACTED_7289')
    target = str(payload.get('script', '')).strip()
    if not target:
        raise ValueError(f'{path}REDACTED_7290')
    return ('\n'.join((str(line).strip() for line in lines if str(line).strip())), target)

def row(*, pair_id: str, expert_id: str, facts: str, reference_sample_id: str, reference_text: str, target: str, source: str, acceptance: str) -> dict:
    user_text = f'REDACTED_6674{facts.strip()}REDACTED_6675{reference_sample_id}REDACTED_6676{reference_text.strip()}REDACTED_6677'
    return {'schema_version': 1, 'pair_id': pair_id, 'expert_id': expert_id, 'reference_sample_id': reference_sample_id, 'input_contract': 'raw_current_facts_plus_one_complete_continuous_original', 'messages': [{'role': 'system', 'content': SYSTEM_TEXT}, {'role': 'user', 'content': user_text}, {'role': 'assistant', 'content': target.strip()}], 'source': source, 'acceptance': acceptance, 'target_sha256': hashlib.sha256(target.strip().encode('utf-8')).hexdigest()}

def production_pair(*, pair_id: str, expert_id: str, package_root: Path, slot: str, expected_sample_id: str, acceptance: str) -> dict:
    copy_path = package_root / 'REDACTED_1325' / f'{slot}_copy.json'
    reference_text, target = read_copy(copy_path, expected_sample_id)
    materials_path = package_root / 'REDACTED_1297' / 'materials.json'
    materials = json.loads(materials_path.read_text(encoding='utf-8'))
    raw_claims = []
    for claim in materials.get('story_claims') or []:
        text = str(claim.get('spoken_text', '')).strip()
        if text and text not in raw_claims:
            raw_claims.append(text)
    copy_payload = json.loads(copy_path.read_text(encoding='utf-8'))
    requirement = str(((copy_payload.get('REDACTED_1427') or {}).get('current_requirement') or {}).get('text', '')).strip()
    fact_parts = []
    if requirement:
        fact_parts.append('REDACTED_7291' + requirement)
    if raw_claims:
        fact_parts.append('REDACTED_7292' + '\n'.join(raw_claims))
    if not fact_parts:
        raise ValueError(f'{package_root} {slot}REDACTED_7293')
    return row(pair_id=pair_id, expert_id=expert_id, facts='\n\n'.join(fact_parts), reference_sample_id=expected_sample_id, reference_text=reference_text, target=target, source=str(copy_path.resolve()), acceptance=acceptance)

def verified_complete_original(sample_id: str) -> str:
    for raw in AUTHOR_DAPT.read_text(encoding='utf-8-sig').splitlines():
        if not raw.strip():
            continue
        payload = json.loads(raw)
        if str(payload.get('sample_id', '')) != sample_id:
            continue
        text = str(payload.get('text', '')).strip()
        prefix = f"REDACTED_6765{payload.get('expert_id', '')}REDACTED_6934"
        if text.startswith(prefix):
            text = text[len(prefix):].lstrip('\n')
        if not text:
            raise ValueError(f'{sample_id}REDACTED_7294')
        if payload.get('input_authority') != 'complete_continuous_original_script':
            raise ValueError(f'{sample_id}REDACTED_7295')
        return text
    raise ValueError(f'REDACTED_7296{sample_id}')

def build_rows() -> list[dict]:
    xie_reference, xie_tan_target = read_copy(TANXIANGJU / 'REDACTED_7297', 'REDACTED_7298')
    liang_reference, liang_target = read_copy(TANXIANGJU / 'REDACTED_7299', 'REDACTED_7300')
    xiaomu_reference, xiaomu_target = read_copy(CAT_BIRD / 'REDACTED_7299', 'REDACTED_6756')
    _, chatbro_reference = read_copy(Path('REDACTED_7301'), 'REDACTED_1926')
    chatbro_payload = json.loads(Path('REDACTED_7301').read_text(encoding='utf-8'))
    chatbro_reference = '\n'.join(chatbro_payload['reference_input']['lines'])
    rows = [row(pair_id='REDACTED_7302', expert_id='xiebrorou', facts='REDACTED_7303', reference_sample_id='REDACTED_1926', reference_text=chatbro_reference, target='REDACTED_7304', source='REDACTED_7305', acceptance='REDACTED_7306'), row(pair_id='REDACTED_7307', expert_id='xiebrorou', facts='REDACTED_7308', reference_sample_id='REDACTED_7298', reference_text=xie_reference, target=xie_tan_target, source=str((TANXIANGJU / 'REDACTED_7297').resolve()), acceptance='REDACTED_7309'), row(pair_id='REDACTED_7310', expert_id='ait_liangliang', facts='REDACTED_7311', reference_sample_id='REDACTED_7300', reference_text=liang_reference, target=liang_target, source=str((TANXIANGJU / 'REDACTED_7299').resolve()), acceptance='REDACTED_7309'), row(pair_id='REDACTED_7312', expert_id='xiaomu_tebieku', facts='REDACTED_7313', reference_sample_id='REDACTED_6756', reference_text=xiaomu_reference, target=xiaomu_target, source=str((CAT_BIRD / 'REDACTED_7299').resolve()), acceptance='REDACTED_7314'), row(pair_id='REDACTED_7315', expert_id='dingdingdang_ganfanle', facts='REDACTED_7316', reference_sample_id='REDACTED_6759', reference_text=verified_complete_original('REDACTED_6759'), target=verified_complete_original('REDACTED_6760'), source='REDACTED_7317', acceptance='REDACTED_7318'), row(pair_id='REDACTED_7319', expert_id='dingdingdang_ganfanle', facts='REDACTED_7320', reference_sample_id='REDACTED_6759', reference_text=verified_complete_original('REDACTED_6759'), target=verified_complete_original('REDACTED_6761'), source='REDACTED_7321', acceptance='REDACTED_7318'), row(pair_id='REDACTED_7322', expert_id='dingdingdang_ganfanle', facts='REDACTED_7323', reference_sample_id='REDACTED_6761', reference_text=verified_complete_original('REDACTED_6761'), target=verified_complete_original('REDACTED_6759'), source='REDACTED_7324', acceptance='REDACTED_7318')]
    dingding_targets = [{'slug': 'REDACTED_7325', 'target': 'REDACTED_6758', 'references': ['REDACTED_6761', 'REDACTED_7326'], 'facts': 'REDACTED_7327'}, {'slug': 'REDACTED_7328', 'target': 'REDACTED_6759', 'references': ['REDACTED_6761', 'REDACTED_7329'], 'facts': 'REDACTED_7323'}, {'slug': 'REDACTED_7330', 'target': 'REDACTED_6761', 'references': ['REDACTED_6759', 'REDACTED_7329'], 'facts': 'REDACTED_7320'}, {'slug': 'REDACTED_7331', 'target': 'REDACTED_6760', 'references': ['REDACTED_6759', 'REDACTED_7332'], 'facts': 'REDACTED_7316'}, {'slug': 'REDACTED_7333', 'target': 'REDACTED_7332', 'references': ['REDACTED_6760', 'REDACTED_7334'], 'facts': 'REDACTED_7335'}, {'slug': 'REDACTED_7336', 'target': 'REDACTED_7337', 'references': ['REDACTED_7338', 'REDACTED_7329'], 'facts': 'REDACTED_7339'}, {'slug': 'REDACTED_7340', 'target': 'REDACTED_7334', 'references': ['REDACTED_7332', 'REDACTED_7329'], 'facts': 'REDACTED_7341'}, {'slug': 'REDACTED_7342', 'target': 'REDACTED_7326', 'references': ['REDACTED_6758', 'REDACTED_6761'], 'facts': 'REDACTED_7343'}, {'slug': 'REDACTED_7344', 'target': 'REDACTED_7338', 'references': ['REDACTED_7337', 'REDACTED_6759'], 'facts': 'REDACTED_7345'}, {'slug': 'REDACTED_7346', 'target': 'REDACTED_7329', 'references': ['REDACTED_7337', 'REDACTED_7334'], 'facts': 'REDACTED_7347'}]
    existing_pair_ids = {str(item['pair_id']) for item in rows}
    for target in dingding_targets:
        for reference_sample_id in target['references']:
            pair_id = f"REDACTED_7348{target['slug']}REDACTED_7349{reference_sample_id.rsplit('_', 1)[-1]}"
            if pair_id in existing_pair_ids:
                continue
            rows.append(row(pair_id=pair_id, expert_id='dingdingdang_ganfanle', facts=target['facts'], reference_sample_id=reference_sample_id, reference_text=verified_complete_original(reference_sample_id), target=verified_complete_original(target['target']), source=f"REDACTED_7350{reference_sample_id}->{target['target']}", acceptance='REDACTED_7318'))
            existing_pair_ids.add(pair_id)
    liangliang_targets = [{'slug': 'REDACTED_7351', 'target': 'REDACTED_7352', 'references': ['REDACTED_7353', 'REDACTED_7354'], 'facts': 'REDACTED_7355'}, {'slug': 'REDACTED_7356', 'target': 'REDACTED_7300', 'references': ['REDACTED_7357', 'REDACTED_7358'], 'facts': 'REDACTED_7359'}, {'slug': 'REDACTED_7360', 'target': 'REDACTED_7361', 'references': ['REDACTED_7358', 'REDACTED_7362'], 'facts': 'REDACTED_7363'}, {'slug': 'REDACTED_7364', 'target': 'REDACTED_7358', 'references': ['REDACTED_7300', 'REDACTED_7362'], 'facts': 'REDACTED_7365'}, {'slug': 'REDACTED_7366', 'target': 'REDACTED_7353', 'references': ['REDACTED_7367', 'REDACTED_7354'], 'facts': 'REDACTED_7368'}, {'slug': 'REDACTED_7369', 'target': 'REDACTED_7370', 'references': ['REDACTED_7353', 'REDACTED_7367'], 'facts': 'REDACTED_7371'}, {'slug': 'REDACTED_7372', 'target': 'REDACTED_7362', 'references': ['REDACTED_7361', 'REDACTED_7358'], 'facts': 'REDACTED_7373'}, {'slug': 'REDACTED_7374', 'target': 'REDACTED_7354', 'references': ['REDACTED_7353', 'REDACTED_7357'], 'facts': 'REDACTED_7375'}, {'slug': 'REDACTED_7376', 'target': 'REDACTED_7367', 'references': ['REDACTED_7353', 'REDACTED_7370'], 'facts': 'REDACTED_7377'}, {'slug': 'REDACTED_7378', 'target': 'REDACTED_7357', 'references': ['REDACTED_7300', 'REDACTED_7367'], 'facts': 'REDACTED_7379'}]
    for target in liangliang_targets:
        for reference_sample_id in target['references']:
            pair_id = f"REDACTED_7380{target['slug']}REDACTED_7349{reference_sample_id.rsplit('_', 1)[-1]}"
            if pair_id in existing_pair_ids:
                continue
            rows.append(row(pair_id=pair_id, expert_id='ait_liangliang', facts=target['facts'], reference_sample_id=reference_sample_id, reference_text=verified_complete_original(reference_sample_id), target=verified_complete_original(target['target']), source=f"REDACTED_7350{reference_sample_id}->{target['target']}", acceptance='REDACTED_7381'))
            existing_pair_ids.add(pair_id)
    xiaomu_targets = [{'slug': 'REDACTED_7382', 'target': 'REDACTED_6756', 'references': ['REDACTED_7383', 'REDACTED_7384'], 'facts': 'REDACTED_7385'}, {'slug': 'REDACTED_7386', 'target': 'REDACTED_6775', 'references': ['REDACTED_6757', 'REDACTED_6755'], 'facts': 'REDACTED_7387'}, {'slug': 'REDACTED_7388', 'target': 'REDACTED_6755', 'references': ['REDACTED_6757', 'REDACTED_6775'], 'facts': 'REDACTED_7389'}, {'slug': 'REDACTED_7390', 'target': 'REDACTED_6757', 'references': ['REDACTED_6775', 'REDACTED_6755'], 'facts': 'REDACTED_7391'}, {'slug': 'REDACTED_7392', 'target': 'REDACTED_7393', 'references': ['REDACTED_7394', 'REDACTED_7395'], 'facts': 'REDACTED_7396'}, {'slug': 'REDACTED_7397', 'target': 'REDACTED_7394', 'references': ['REDACTED_7393', 'REDACTED_7395'], 'facts': 'REDACTED_7398'}, {'slug': 'REDACTED_7399', 'target': 'REDACTED_7395', 'references': ['REDACTED_7393', 'REDACTED_7394'], 'facts': 'REDACTED_7400'}, {'slug': 'REDACTED_7401', 'target': 'REDACTED_7383', 'references': ['REDACTED_7384', 'REDACTED_6756'], 'facts': 'REDACTED_7402'}, {'slug': 'REDACTED_7403', 'target': 'REDACTED_7384', 'references': ['REDACTED_7383', 'REDACTED_6756'], 'facts': 'REDACTED_7404'}, {'slug': 'REDACTED_7405', 'target': 'REDACTED_7406', 'references': ['REDACTED_6755', 'REDACTED_6756'], 'facts': 'REDACTED_7407'}]
    for target in xiaomu_targets:
        for reference_sample_id in target['references']:
            pair_id = f"REDACTED_7408{target['slug']}REDACTED_7349{reference_sample_id.rsplit('_', 1)[-1]}"
            if pair_id in existing_pair_ids:
                continue
            rows.append(row(pair_id=pair_id, expert_id='xiaomu_tebieku', facts=target['facts'], reference_sample_id=reference_sample_id, reference_text=verified_complete_original(reference_sample_id), target=verified_complete_original(target['target']), source=f"REDACTED_7350{reference_sample_id}->{target['target']}", acceptance='REDACTED_7381'))
            existing_pair_ids.add(pair_id)
    rows.extend([production_pair(pair_id='REDACTED_7409', expert_id='xiebrorou', package_root=Path('REDACTED_7410'), slot='B', expected_sample_id='REDACTED_1926', acceptance='REDACTED_7411'), production_pair(pair_id='REDACTED_7412', expert_id='xiebrorou', package_root=Path('REDACTED_7413'), slot='A', expected_sample_id='REDACTED_7298', acceptance='REDACTED_7411'), production_pair(pair_id='REDACTED_7414', expert_id='xiebrorou', package_root=Path('REDACTED_7413'), slot='B', expected_sample_id='REDACTED_1926', acceptance='REDACTED_7411'), production_pair(pair_id='REDACTED_7415', expert_id='xiebrorou', package_root=Path('REDACTED_7416'), slot='A', expected_sample_id='REDACTED_1926', acceptance='REDACTED_7411'), production_pair(pair_id='REDACTED_7417', expert_id='xiebrorou', package_root=Path('REDACTED_7418'), slot='A', expected_sample_id='REDACTED_1926', acceptance='REDACTED_7411')])
    for package_name, slot, sample_id, slug in [('0828', 'A', 'REDACTED_7298', 'REDACTED_7419'), ('0828', 'B', 'REDACTED_7420', 'REDACTED_7421'), ('REDACTED_7422', 'A', 'REDACTED_7298', 'REDACTED_7423'), ('REDACTED_7424', 'B', 'REDACTED_1926', 'REDACTED_7425'), ('REDACTED_7426', 'A', 'REDACTED_7298', 'REDACTED_7427'), ('REDACTED_7426', 'B', 'REDACTED_1926', 'REDACTED_7428'), ('REDACTED_7429', 'A', 'REDACTED_1926', 'REDACTED_7430'), ('REDACTED_7431', 'B', 'REDACTED_1926', 'REDACTED_7432'), ('REDACTED_1151', 'E', 'REDACTED_7298', 'REDACTED_7433')]:
        rows.append(production_pair(pair_id=f'{slug}REDACTED_7434', expert_id='xiebrorou', package_root=Path('REDACTED_7435') / package_name, slot=slot, expected_sample_id=sample_id, acceptance='REDACTED_7436'))
    return rows

def main() -> int:
    rows = build_rows()
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    by_expert: dict[str, list[dict]] = {}
    for item in rows:
        by_expert.setdefault(item['expert_id'], []).append(item)
    for expert_id, expert_rows in by_expert.items():
        target = OUTPUT_ROOT / f'{expert_id}REDACTED_6621'
        target.write_text(''.join((json.dumps(item, ensure_ascii=False) + '\n' for item in expert_rows)), encoding='utf-8')
    report = {'schema_version': 1, 'pair_count': len(rows), 'counts': {key: len(value) for key, value in sorted(by_expert.items())}, 'missing_experts': [expert_id for expert_id in ('ait_liangliang', 'xiaomu_tebieku', 'xiebrorou', 'dingdingdang_ganfanle') if not by_expert.get(expert_id)], 'contract': 'REDACTED_7437', 'output_root': str(OUTPUT_ROOT.resolve())}
    (OUTPUT_ROOT / 'manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
