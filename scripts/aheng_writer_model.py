from __future__ import annotations
import argparse
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable
try:
    from scripts.build_aheng_writer_experts import DEFAULT_CORPUS, DEFAULT_HOOKS, EXPERTS, load_jsonl, load_full_script_samples
except ImportError:
    from build_aheng_writer_experts import DEFAULT_CORPUS, DEFAULT_HOOKS, EXPERTS, load_jsonl, load_full_script_samples
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RECORD_ROOT = ROOT / 'REDACTED_1' / 'REDACTED_2'
DEFAULT_SFT_ROOT = ROOT / 'training' / 'REDACTED_3' / 'sft'
AUTHOR_ALIASES = {'REDACTED_4': 'ait_liangliang', 'REDACTED_5': 'ait_liangliang', 'REDACTED_6': 'xiaomu_tebieku', 'REDACTED_7': 'xiaomu_tebieku', 'REDACTED_8': 'xiebrorou', 'REDACTED_9': 'dingdingdang_ganfanle', 'REDACTED_10': 'dingdingdang_ganfanle', 'XiuMING': 'xiuming', 'xiuming': 'xiuming', 'REDACTED_11': 'xiuming'}
CREATOR_EXPERTS = tuple((expert_id for expert_id in EXPERTS if expert_id != 'universal_promo'))

@dataclass(frozen=True)
class RoutedReference:
    expert_id: str
    sample_id: str
    title: str
    source: str
    full_text: str
    score: float

def _visible_text(value: Any) -> str:
    if isinstance(value, dict):
        return ' '.join((_visible_text(item) for item in value.values()))
    if isinstance(value, list):
        return ' '.join((_visible_text(item) for item in value))
    return str(value or '')

def _terms(text: str) -> set[str]:
    compact = re.sub('REDACTED_12', '', text.lower())
    terms = set(re.findall('REDACTED_13', text.lower()))
    for width in (2, 3, 4):
        terms.update((compact[index:index + width] for index in range(max(0, len(compact) - width + 1))))
    return {term for term in terms if term}

def _explicit_expert(author: str | None, requirement: str) -> str | None:
    if author:
        requested = AUTHOR_ALIASES.get(author.strip(), author.strip())
        if requested not in CREATOR_EXPERTS:
            raise ValueError(f'REDACTED_14{author}')
        return requested
    mentioned = []
    aliases = 'REDACTED_15'.join(map(re.escape, sorted(AUTHOR_ALIASES, key=len, reverse=True)))
    for match in re.finditer(aliases, requirement):
        before = requirement[:match.start()].rstrip()
        after = requirement[match.end():].lstrip()
        if re.match('REDACTED_16', after):
            continue
        if re.search('REDACTED_17', before):
            continue
        if re.search('REDACTED_18', before):
            continue
        mentioned.append(AUTHOR_ALIASES[match.group()])
    unique = list(dict.fromkeys(mentioned))
    if len(unique) > 1:
        raise ValueError('REDACTED_19')
    return unique[0] if unique else None

def route_reference(requirement: str, facts: Any, *, author: str | None=None, corpus: Path=DEFAULT_CORPUS) -> RoutedReference:
    samples = load_full_script_samples(corpus)
    expert = _explicit_expert(author, requirement)
    if expert:
        samples = [sample for sample in samples if sample['expert_id'] == expert]
    else:
        samples = [sample for sample in samples if sample['expert_id'] in CREATOR_EXPERTS]
    if not samples:
        raise ValueError('REDACTED_20')
    try:
        from scripts.aheng_offer_match import shortlist, ranked as rank_offers
    except ImportError:
        from aheng_offer_match import shortlist, ranked as rank_offers
    samples = shortlist(requirement, facts, samples)
    offer_scores = {item['sample_id']: score for score, item, _ in rank_offers(requirement, facts, samples)}
    has_match = max(offer_scores.values(), default=0) >= 1.3
    query_terms = _terms(requirement + ' ' + _visible_text(facts))
    ranked: list[tuple[float, str, dict[str, Any]]] = []
    for sample in samples:
        reference_terms = _terms(sample['title'] + ' ' + sample['full_text'])
        overlap = query_terms & reference_terms
        score = sum((min(4, len(term)) for term in overlap))
        exact_terms = set(re.findall('REDACTED_21', requirement))
        score += 3 * sum((1 for term in exact_terms if term in sample['full_text']))
        if has_match:
            score = offer_scores.get(sample['sample_id'], 0) + min(score, 20) * 0.025
        ranked.append((float(score), sample['sample_id'], sample))
    score, _, selected = max(ranked, key=lambda row: (row[0], row[1]))
    return RoutedReference(expert_id=selected['expert_id'], sample_id=selected['sample_id'], title=selected['title'], source=selected['source'], full_text=selected['full_text'], score=score)

def route_reference_with_model(requirement: str, facts: Any, *, author: str | None=None, corpus: Path=DEFAULT_CORPUS, runner: Any | None=None) -> RoutedReference:
    samples = load_full_script_samples(corpus)
    expert = _explicit_expert(author, requirement)
    candidates = [sample for sample in samples if sample['expert_id'] == expert or (expert is None and sample['expert_id'] in CREATOR_EXPERTS)]
    selected_id = route_reference_candidates(requirement, facts, candidates, runner=runner)
    selected = next((row for row in candidates if row['sample_id'] == selected_id))
    return RoutedReference(expert_id=selected['expert_id'], sample_id=selected['sample_id'], title=selected['title'], source=selected['source'], full_text=selected['full_text'], score=0.0)

def route_reference_candidates(requirement: str, facts: Any, candidates: list[dict[str, Any]], *, runner=None) -> str:
    if not candidates:
        raise ValueError('REDACTED_20')
    try:
        from scripts.aheng_offer_match import shortlist
    except ImportError:
        from aheng_offer_match import shortlist
    if not any((row['sample_id'].startswith('user_reference_') for row in candidates)):
        candidates = shortlist(requirement, facts, candidates)
    if len(candidates) == 1:
        return str(candidates[0]['sample_id'])
    prompt = 'REDACTED_22' + json.dumps({'REDACTED_23': requirement, 'REDACTED_24': facts, 'REDACTED_25': [{'sample_id': row['sample_id'], 'expert_id': row.get('expert_id', 'registered_reference'), 'title': row.get('title', row['sample_id']), 'full_text': row['full_text']} for row in candidates]}, ensure_ascii=False, separators=(',', ':'))
    schema = {'type': 'object', 'REDACTED_26': False, 'properties': {'sample_id': {'type': 'string', 'enum': [row['sample_id'] for row in candidates]}}, 'required': ['sample_id']}
    if runner is None:
        try:
            from scripts.aheng_copy_authoring import CodexRunner
        except ImportError:
            from aheng_copy_authoring import CodexRunner
        runner = CodexRunner(timeout_seconds=600)
    response = runner(prompt, schema)
    if response['sample_id'] not in {row['sample_id'] for row in candidates}:
        raise ValueError('REDACTED_27')
    return str(response['sample_id'])

def matching_universal_promotional_hooks(requirement: str, facts: Any, *, hooks_path: Path=DEFAULT_HOOKS) -> list[str]:
    negative_key_terms = ('REDACTED_28', 'REDACTED_29', 'REDACTED_30', 'REDACTED_31', 'REDACTED_32', 'REDACTED_33', 'REDACTED_34')

    def positive_text(value: Any, key: str='') -> str:
        if any((term in key for term in negative_key_terms)):
            return ''
        if isinstance(value, dict):
            return ' '.join((positive_text(item, str(item_key)) for item_key, item in value.items()))
        if isinstance(value, list):
            return ' '.join((positive_text(item) for item in value))
        return str(value)
    context = positive_text(facts)
    evidence = {'deadline': any((term in context for term in ('REDACTED_36', 'REDACTED_37', 'REDACTED_38', 'REDACTED_39', 'REDACTED_40', 'REDACTED_41', 'REDACTED_42'))), 'discount': any((term in context for term in ('REDACTED_43', 'REDACTED_44', 'REDACTED_45', 'REDACTED_46', 'REDACTED_47', 'REDACTED_48', 'REDACTED_49'))), 'per_capita': 'REDACTED_50' in context, 'promotion': any((term in context for term in ('REDACTED_43', 'REDACTED_44', 'REDACTED_45', 'REDACTED_46', 'REDACTED_47', 'REDACTED_48', 'REDACTED_49'))), 'voucher': any((term in context for term in ('REDACTED_44', 'REDACTED_45', 'REDACTED_46', 'REDACTED_47'))), 'location_shanghai': 'REDACTED_51' in context, 'demand': any((term in context for term in ('REDACTED_52', 'REDACTED_53', 'REDACTED_54', 'REDACTED_55', 'REDACTED_56', 'REDACTED_57', 'REDACTED_58'))), 'REDACTED_35': 'REDACTED_59' in context}
    rows = load_jsonl(hooks_path)
    selected: list[str] = []
    for row in rows:
        full_text = str(row.get('full_text', '')).strip()
        if not full_text:
            raise ValueError('REDACTED_60')
        eligible: list[str] = []
        spans = row.get('production_spans')
        if not isinstance(spans, list) or not spans:
            raise ValueError(f"REDACTED_61{row.get('sample_id', '')}REDACTED_62")
        for span in spans:
            if not isinstance(span, dict):
                raise ValueError('REDACTED_63')
            text = str(span.get('text', '')).strip()
            requirements = span.get('requires_all', [])
            if not text or text not in full_text:
                raise ValueError(f"REDACTED_64{row.get('sample_id', '')}")
            if not isinstance(requirements, list) or any((requirement not in evidence for requirement in requirements)):
                raise ValueError(f"REDACTED_65{row.get('sample_id', '')}")
            if all((evidence[requirement] for requirement in requirements)):
                eligible.append(text)
        for text in sorted(eligible, key=len, reverse=True):
            if not any((text in kept for kept in selected + eligible if kept != text and len(kept) > len(text))):
                selected.append(text)
    return list(dict.fromkeys(selected))

def _normalize_facts(facts: Any) -> tuple[list[dict[str, str]], list[str]]:
    rows: list[dict[str, str]] = []
    quotes: list[str] = []
    if isinstance(facts, dict):
        for subject, value in facts.items():
            if isinstance(value, dict):
                for attribute, item in value.items():
                    rows.append({'REDACTED_66': str(subject), 'REDACTED_67': str(attribute), 'REDACTED_68': str(item)})
                    quotes.append(f'{subject}{attribute}{item}')
            else:
                rows.append({'REDACTED_66': 'REDACTED_69', 'REDACTED_67': str(subject), 'REDACTED_68': str(value)})
                quotes.append(f'{subject}{value}')
    elif isinstance(facts, list):
        for index, item in enumerate(facts):
            if not isinstance(item, dict) or set(item) != {'REDACTED_66', 'REDACTED_67', 'REDACTED_68'}:
                raise ValueError(f'REDACTED_70{index}REDACTED_71')
            row = {key: str(item[key]).strip() for key in ('REDACTED_66', 'REDACTED_67', 'REDACTED_68')}
            if not all(row.values()):
                raise ValueError(f'REDACTED_70{index}REDACTED_72')
            rows.append(row)
            quotes.append(''.join(row.values()))
    else:
        raise ValueError('REDACTED_73')
    if not rows:
        raise ValueError('REDACTED_74')
    return (rows, quotes)

def build_boundary(requirement: str, facts: Any, reference: RoutedReference, *, word_budget: int | None=None, dish_research: tuple | list=()) -> WritingBoundary:
    try:
        from scripts.aheng_writing_contract import WritingBoundary, article_schema
    except ImportError:
        from aheng_writing_contract import WritingBoundary, article_schema
    fact_rows, quotes = _normalize_facts(facts)
    payload: dict[str, Any] = {'REDACTED_75': {'script': reference.full_text}, 'current_requirement': requirement, 'store_facts': fact_rows}
    if dish_research:
        payload['REDACTED_76'] = list(dish_research)
    if word_budget is not None:
        if word_budget <= 0:
            raise ValueError('REDACTED_77')
        payload['REDACTED_78'] = {'script': int(word_budget)}
    schema = article_schema(['script'], {'script': word_budget} if word_budget else None, enforce_spoken_minimum=True)
    return WritingBoundary(mode='reference_direct_article_v1', payload_json=json.dumps(payload, ensure_ascii=False, separators=(',', ':')), schema_json=json.dumps(schema, ensure_ascii=False, separators=(',', ':')))

def write(requirement: str, facts: Any, *, author: str | None=None, corpus: Path=DEFAULT_CORPUS, word_budget: int | None=None, model: str | None=None, response_record_path: Path | None=None) -> dict[str, Any]:
    try:
        from scripts.aheng_copy_authoring import CodexRunner
    except ImportError:
        from aheng_copy_authoring import CodexRunner
    try:
        from scripts.dish_writing_research import prepare_dish_research
    except ImportError:
        from dish_writing_research import prepare_dish_research
    fact_rows, quotes = _normalize_facts(facts)
    research, _ = prepare_dish_research(DEFAULT_RECORD_ROOT, '', fact_rows, [], CodexRunner(model=model, timeout_seconds=600, allow_web_search=True), user_fact_quotes=quotes)
    reference = route_reference_with_model(requirement, facts, author=author, corpus=corpus)
    boundary = build_boundary(requirement, facts, reference, word_budget=word_budget, dish_research=research)
    identity = {'stage': 'aheng_writer_model', 'contract_version': 'REDACTED_79', 'expert_id': reference.expert_id, 'sample_id': reference.sample_id, 'requirement': requirement, 'facts': facts, 'dish_research': research}
    response = CodexRunner(model=model, timeout_seconds=600)(boundary.prompt, boundary.schema, writing_boundary=boundary, response_record_path=response_record_path, work_identity=identity)
    return {'expert_id': reference.expert_id, 'sample_id': reference.sample_id, 'reference_title': reference.title, 'script': str(response['script']).strip()}

def write_with_local_adapter(requirement: str, facts: Any, *, author: str, base_model: Path, adapter_root: Path, corpus: Path=DEFAULT_CORPUS, word_budget: int | None=None, max_new_tokens: int=512) -> dict[str, Any]:
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    reference = route_reference(requirement, facts, author=author, corpus=corpus)
    adapter = adapter_root / reference.expert_id
    if not (adapter / 'adapter_model.safetensors').is_file():
        raise FileNotFoundError(f'REDACTED_80{adapter}')
    fact_rows, quotes = _normalize_facts(facts)
    try:
        from scripts.dish_writing_research import prepare_dish_research
        from scripts.aheng_copy_authoring import CodexRunner
    except ImportError:
        from dish_writing_research import prepare_dish_research
        from aheng_copy_authoring import CodexRunner
    research, _ = prepare_dish_research(DEFAULT_RECORD_ROOT, '', fact_rows, [], CodexRunner(timeout_seconds=600, allow_web_search=True), user_fact_quotes=quotes)
    fact_input = {'REDACTED_23': requirement, 'REDACTED_24': fact_rows, 'REDACTED_76': research}
    if word_budget:
        fact_input['REDACTED_81'] = int(word_budget)
    user_text = 'REDACTED_82' + json.dumps(fact_input, ensure_ascii=False, indent=2) + f'REDACTED_83{reference.sample_id}REDACTED_84' + reference.full_text.strip() + 'REDACTED_85'
    tokenizer = AutoTokenizer.from_pretrained(base_model, local_files_only=True, trust_remote_code=True)
    report_path = adapter / 'training-report.json'
    training_report = json.loads(report_path.read_text(encoding='utf-8-sig')) if report_path.is_file() else {}
    load_in_4bit = bool(training_report.get('load_in_4bit'))
    base_kwargs = {'local_files_only': True, 'trust_remote_code': True, 'torch_dtype': torch.float16, 'low_cpu_mem_usage': True}
    if load_in_4bit:
        base_kwargs.update({'device_map': {'': 0}, 'quantization_config': BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_compute_dtype=torch.float16, bnb_4bit_use_double_quant=True)})
    if training_report.get('compact_loss') and (not load_in_4bit):
        try:
            from scripts.train_aheng_writer_sft import load_streamed_qwen
        except ImportError:
            from train_aheng_writer_sft import load_streamed_qwen
        base = load_streamed_qwen(base_model)
    else:
        base = AutoModelForCausalLM.from_pretrained(base_model, **base_kwargs)
    model = PeftModel.from_pretrained(base, adapter, local_files_only=True)
    if not load_in_4bit:
        model.to('cuda')
    messages = [{'role': 'system', 'content': 'REDACTED_86'}, {'role': 'user', 'content': user_text}]
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    encoded = tokenizer(prompt, return_tensors='pt').to('cuda')
    with torch.inference_mode():
        generated = model.generate(**encoded, max_new_tokens=max_new_tokens, do_sample=False, repetition_penalty=1.08, pad_token_id=tokenizer.eos_token_id)
    answer = tokenizer.decode(generated[0, encoded['input_ids'].shape[1]:], skip_special_tokens=True).strip()
    return {'generation_backend': 'local_creator_lora', 'expert_id': reference.expert_id, 'adapter_path': str(adapter.resolve()), 'load_in_4bit': load_in_4bit, 'sample_id': reference.sample_id, 'reference_title': reference.title, 'script': answer}

def _load_facts(value: str) -> Any:
    path = Path(value)
    text = path.read_text(encoding='utf-8-sig') if path.is_file() else value
    return json.loads(text)

def main(argv: Iterable[str] | None=None) -> int:
    parser = argparse.ArgumentParser(description='REDACTED_87')
    parser.add_argument('command', choices=('route', 'write', 'REDACTED_88'))
    parser.add_argument('REDACTED_89', required=True)
    parser.add_argument('REDACTED_90', required=True, help='REDACTED_91')
    parser.add_argument('REDACTED_92')
    parser.add_argument('REDACTED_93', type=int)
    parser.add_argument('REDACTED_94')
    parser.add_argument('REDACTED_95', type=Path, default=DEFAULT_CORPUS)
    parser.add_argument('REDACTED_96', type=Path)
    parser.add_argument('REDACTED_97', type=Path)
    parser.add_argument('REDACTED_98', type=Path, default=ROOT / 'training' / 'REDACTED_3' / 'adapters')
    parser.add_argument('REDACTED_99', type=int, default=512)
    args = parser.parse_args(list(argv) if argv is not None else None)
    facts = _load_facts(args.facts)
    if args.command == 'route':
        reference = route_reference_with_model(args.requirement, facts, author=args.author, corpus=args.corpus)
        result = {'expert_id': reference.expert_id, 'sample_id': reference.sample_id, 'title': reference.title, 'source': reference.source, 'full_reference': reference.full_text}
    elif args.command == 'write':
        digest = hashlib.sha256(json.dumps({'requirement': args.requirement, 'facts': facts, 'author': args.author}, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()[:16]
        record = args.record or DEFAULT_RECORD_ROOT / f'REDACTED_100{digest}REDACTED_101'
        record.parent.mkdir(parents=True, exist_ok=True)
        result = write(args.requirement, facts, author=args.author, corpus=args.corpus, word_budget=args.word_budget, model=args.model, response_record_path=record)
    else:
        if not args.author:
            raise ValueError('REDACTED_102')
        if args.base_model is None:
            raise ValueError('REDACTED_103')
        result = write_with_local_adapter(args.requirement, facts, author=args.author, base_model=args.base_model, adapter_root=args.adapter_root, corpus=args.corpus, word_budget=args.word_budget, max_new_tokens=args.max_new_tokens)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
