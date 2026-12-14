from __future__ import annotations
import argparse
import json
import math
import random
from pathlib import Path
import torch
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_ROOT = ROOT / 'training' / 'REDACTED_1' / 'sft'
DEFAULT_OUTPUT_ROOT = ROOT / 'training' / 'REDACTED_1' / 'REDACTED_2'
ALLOWED_EXPERTS = {'ait_liangliang', 'xiaomu_tebieku', 'xiebrorou', 'dingdingdang_ganfanle'}

class SupervisedChatDataset(Dataset):

    def __init__(self, tokenizer, rows: list[dict], max_length: int) -> None:
        self.examples: list[dict[str, torch.Tensor]] = []
        for row in rows:
            messages = row.get('messages') or []
            if len(messages) != 3 or messages[-1].get('role') != 'assistant':
                raise ValueError(f"{row.get('pair_id')}REDACTED_3")
            prompt = tokenizer.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True)
            target = str(messages[-1].get('content', '')).strip()
            prompt_ids = tokenizer(prompt, add_special_tokens=False)['input_ids']
            target_ids = tokenizer(target, add_special_tokens=False)['input_ids']
            if tokenizer.eos_token_id is not None:
                target_ids.append(tokenizer.eos_token_id)
            combined = prompt_ids + target_ids
            if len(combined) > max_length:
                raise ValueError(f"{row.get('pair_id')}REDACTED_4{len(combined)}REDACTED_5{max_length}REDACTED_6")
            self.examples.append({'input_ids': torch.tensor(combined, dtype=torch.long), 'labels': torch.tensor([-100] * len(prompt_ids) + target_ids, dtype=torch.long)})

    def __len__(self) -> int:
        return len(self.examples)

    def __getitem__(self, index: int) -> dict[str, torch.Tensor]:
        return self.examples[index]

def collate(rows: list[dict[str, torch.Tensor]], pad_token_id: int) -> dict[str, torch.Tensor]:
    width = max((len(row['input_ids']) for row in rows))
    input_ids = torch.full((len(rows), width), pad_token_id, dtype=torch.long)
    attention_mask = torch.zeros((len(rows), width), dtype=torch.long)
    labels = torch.full((len(rows), width), -100, dtype=torch.long)
    for index, row in enumerate(rows):
        size = len(row['input_ids'])
        input_ids[index, :size] = row['input_ids']
        attention_mask[index, :size] = 1
        labels[index, :size] = row['labels']
    return {'input_ids': input_ids, 'attention_mask': attention_mask, 'labels': labels}

def load_rows(path: Path) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    if not rows:
        raise ValueError(f'REDACTED_7{path}')
    return rows

def supervised_loss(model, batch, compact, opening=False):
    if not compact:
        return model(**batch).loss
    from torch.utils.checkpoint import checkpoint
    base = model.get_base_model()
    states = base.model(input_ids=batch['input_ids'], attention_mask=batch['attention_mask'], use_cache=False).last_hidden_state[:, :-1]
    labels = batch['labels'][:, 1:]
    valid = labels != -100
    states, labels = (states[valid], labels[valid])
    if not labels.numel():
        raise ValueError('REDACTED_8')
    emphasis = torch.ones_like(labels, dtype=torch.float32)
    if opening and model.training:
        emphasis[:48] = 4.0

    def chunk(hidden, expected, weight):
        logits = base.lm_head(hidden).float()
        return (torch.nn.functional.cross_entropy(logits, expected, reduction='none') * weight).sum()
    return sum((checkpoint(chunk, h, y, w, use_reentrant=False) if torch.is_grad_enabled() else chunk(h, y, w) for h, y, w in zip(states.split(32), labels.split(32), emphasis.split(32)))) / emphasis.sum()

@torch.no_grad()
def mean_loss(model, loader, device: torch.device, compact=False) -> float:
    model.eval()
    losses = []
    for batch in loader:
        batch = {key: value.to(device) for key, value in batch.items()}
        losses.append(float(supervised_loss(model, batch, compact).detach().cpu()))
    return sum(losses) / len(losses)

def split_sources(rows, seed=2333):
    import re

    def norm(s):
        return re.sub('REDACTED_9', '', s).lower()

    def shingles(s):
        return {s[i:i + 6] for i in range(max(1, len(s) - 5))}
    sources = {}
    targets = {}

    def identify(value):
        s = norm(value)
        words = shingles(s)
        for key, prior in sources.items():
            if len(prior & words) >= 0.72 * min(len(words), len(prior)):
                return key
        sources[s] = words
        return s

    def describe(row):
        prompt = row['messages'][1]['content']
        facts, sep, ref = prompt.partition('REDACTED_10')
        if not sep:
            raise ValueError('REDACTED_11' + row['pair_id'])
        ref = ref.partition('REDACTED_12')[2].rsplit('REDACTED_13', 1)[0].strip()
        target = row['messages'][-1]['content']
        if not ref or not norm(target) or norm(target) in norm(prompt):
            raise ValueError('REDACTED_14' + row['pair_id'])
        left = identify(ref)
        right = identify(target)
        if left == right:
            raise ValueError('REDACTED_15' + row['pair_id'])
        keys = {'REDACTED_16' + left, 'REDACTED_16' + right, 'REDACTED_17' + row['reference_sample_id'], 'REDACTED_18' + norm(facts)}
        source = str(row.get('source', '')).replace('\\', '/')
        if '->' in source:
            keys.add('REDACTED_17' + source.split('->')[-1])
        if 'REDACTED_19' in source:
            keys.add('REDACTED_20' + source.split('REDACTED_19')[0].split('/')[-1])
        return (keys, right)
    items = []
    for row in rows:
        try:
            items.append(describe(row))
        except ValueError as exc:
            if not str(exc).startswith(('REDACTED_21', 'REDACTED_22')):
                raise
            items.append((set(), None))
    rows = [r for r, (_, k) in zip(rows, items) if k is not None]
    items = [v for v in items if v[1] is not None]
    for i, (_, target) in enumerate(items):
        targets.setdefault(target, []).append(i)
    groups = list(targets.values())
    random.Random(seed).shuffle(groups)
    wanted = max(1, round(len(groups) * 0.2))
    selected = []
    for group in groups:
        test = selected + group
        banned = set().union(*(items[i][0] for i in test))
        train = [i for i, (keys, _) in enumerate(items) if keys.isdisjoint(banned)]
        if len(train) >= max(2, len(rows) // 3):
            selected = test
            if len({items[i][1] for i in selected}) >= wanted:
                break
    if not selected:
        raise ValueError('REDACTED_23')
    banned = set().union(*(items[i][0] for i in selected))
    train = [r for r, (keys, _) in zip(rows, items) if keys.isdisjoint(banned)]
    return (train, [rows[i] for i in selected])

def load_streamed_qwen(path):
    from accelerate import init_empty_weights
    from transformers import AutoConfig
    config = AutoConfig.from_pretrained(path, local_files_only=True)
    if config.model_type != 'qwen2' or not config.tie_word_embeddings:
        raise ValueError('REDACTED_24')
    with init_empty_weights():
        model = AutoModelForCausalLM.from_config(config, dtype=torch.float16)
    with (Path(path) / 'model.safetensors').open('rb') as handle:
        length = int.from_bytes(handle.read(8), 'little')
        if not 0 < length < 16000000:
            raise ValueError('REDACTED_25')
        data = json.loads(handle.read(length))
        data.pop('__metadata__', None)
        keys = set(model.state_dict()) - {'lm_head.weight'}
        if set(data) != keys:
            raise ValueError('REDACTED_26')
        for i, (name, info) in enumerate(sorted(data.items(), key=lambda x: x[1]['data_offsets'][0])):
            start, end = info['data_offsets']
            target = model.get_parameter(name)
            if handle.tell() != length + 8 + start or end - start != target.numel() * 2 or info['dtype'] != 'BF16' or (list(target.shape) != info['shape']):
                raise ValueError(name)
            dst = torch.empty(target.numel(), device='cuda', dtype=torch.float16)
            for off in range(0, target.numel(), 4194304):
                view = dst[off:off + 4194304]
                raw = bytearray(view.numel() * 2)
                if handle.readinto(raw) != len(raw):
                    raise IOError(name)
                view.copy_(torch.frombuffer(raw, dtype=torch.bfloat16).to('cuda'))
            module, key = name.rsplit('.', 1)
            setattr(model.get_submodule(module), key, torch.nn.Parameter(dst.view(target.shape), requires_grad=False))
            if i % 40 == 0:
                print('weights', i + 1, len(keys), flush=True)
        if handle.read(1):
            raise ValueError('REDACTED_27')
    model.tie_weights()
    return model.to('cuda')

def main() -> int:
    parser = argparse.ArgumentParser(description='REDACTED_28')
    parser.add_argument('REDACTED_29', required=True, choices=sorted(ALLOWED_EXPERTS))
    parser.add_argument('REDACTED_30', type=Path, required=True)
    parser.add_argument('REDACTED_31', type=Path, default=DEFAULT_DATA_ROOT)
    parser.add_argument('REDACTED_32', type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument('REDACTED_33', type=int, default=12)
    parser.add_argument('REDACTED_34', type=float, default=0.0001)
    parser.add_argument('REDACTED_35', type=int, default=2048)
    parser.add_argument('REDACTED_36', type=int, default=2333)
    parser.add_argument('REDACTED_37', action='store_true', help='REDACTED_38')
    parser.add_argument('REDACTED_39', action='store_true')
    parser.add_argument('REDACTED_40', action='store_true', help='REDACTED_41')
    args = parser.parse_args()
    if args.opening_emphasis and (not args.compact_loss or args.load_in_4bit):
        parser.error('REDACTED_42')
    depth = 12 if args.opening_emphasis else 6
    print('loading', args.expert, flush=True)
    if not torch.cuda.is_available():
        raise RuntimeError('REDACTED_43')
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    source = args.data_root / f'{args.expert}REDACTED_44'
    pool = load_rows(source)
    rows, held = split_sources(pool, args.seed)
    tokenizer = AutoTokenizer.from_pretrained(args.base_model, local_files_only=True, trust_remote_code=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    dataset = SupervisedChatDataset(tokenizer, rows, args.max_length)
    loader = DataLoader(dataset, batch_size=1, shuffle=True, collate_fn=lambda values: collate(values, tokenizer.pad_token_id))
    eval_dataset = SupervisedChatDataset(tokenizer, held, args.max_length)
    eval_loader = DataLoader(eval_dataset, batch_size=1, shuffle=False, collate_fn=lambda values: collate(values, tokenizer.pad_token_id))
    model_kwargs = {'local_files_only': True, 'trust_remote_code': True, 'torch_dtype': torch.float16, 'low_cpu_mem_usage': True}
    if args.load_in_4bit:
        model_kwargs.update({'device_map': {'': 0}, 'quantization_config': BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_compute_dtype=torch.float16, bnb_4bit_use_double_quant=True)})
    print('dataset', len(rows), len(held), flush=True)
    model = load_streamed_qwen(args.base_model) if args.compact_loss and (not args.load_in_4bit) else AutoModelForCausalLM.from_pretrained(args.base_model, **model_kwargs)
    model.config.use_cache = False
    if args.load_in_4bit:
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    else:
        model.gradient_checkpointing_enable()
        model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, bias='none', task_type='CAUSAL_LM', **{'layers_to_transform': list(range(model.config.num_hidden_layers - depth, model.config.num_hidden_layers))} if args.compact_loss else {}, target_modules=['q_proj', 'v_proj'] if args.compact_loss else ['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']))
    device = torch.device('cuda')
    if not args.load_in_4bit:
        model.to(device)
    trainable = sum((parameter.numel() for parameter in model.parameters() if parameter.requires_grad))
    print('trainable', trainable, flush=True)
    baseline_loss = mean_loss(model, eval_loader, device, args.compact_loss)
    print('before', baseline_loss, flush=True)
    optimizer = torch.optim.AdamW([parameter for parameter in model.parameters() if parameter.requires_grad], lr=args.learning_rate)
    epoch_losses = []
    for _ in range(args.epochs):
        model.train()
        losses = []
        optimizer.zero_grad(set_to_none=True)
        for step, batch in enumerate(loader):
            batch = {key: value.to(device) for key, value in batch.items()}
            loss = supervised_loss(model, batch, args.compact_loss, args.opening_emphasis)
            if not torch.isfinite(loss):
                raise RuntimeError('REDACTED_45')
            size = min(2, len(loader) - step // 2 * 2)
            (loss / size).backward()
            if (step + 1) % 2 == 0 or step + 1 == len(loader):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
                print('train', len(epoch_losses) + 1, step + 1, len(loader), round(loss.item(), 4), flush=True)
            losses.append(float(loss.detach().cpu()))
        epoch_losses.append(sum(losses) / len(losses))
    final_loss = mean_loss(model, eval_loader, device, args.compact_loss)
    output = args.output_root / args.expert
    output.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(output, safe_serialization=True)
    tokenizer.save_pretrained(output)
    report = {'schema_version': 1, 'expert_id': args.expert, 'training_stage': 'reference_conditioned_script_sft_lora', 'base_model': str(args.base_model.resolve()), 'source_data': str(source.resolve()), 'compact_loss': args.compact_loss, 'opening_emphasis': args.opening_emphasis, 'pair_count': len(rows), 'held_out_pair_ids': [row['pair_id'] for row in held], 'excluded_cross_pairs': len(pool) - len(rows) - len(held), 'evaluation': 'disjoint_target_reference_facts_v1', 'pair_ids': [row['pair_id'] for row in rows], 'epochs': args.epochs, 'max_length': args.max_length, 'learning_rate': args.learning_rate, 'load_in_4bit': args.load_in_4bit, 'quantization': 'nf4_double_quant' if args.load_in_4bit else 'fp16', 'trainable_parameters': trainable, 'baseline_heldout_loss': baseline_loss, 'final_heldout_loss': final_loss, 'baseline_heldout_perplexity': math.exp(min(20.0, baseline_loss)), 'final_heldout_perplexity': math.exp(min(20.0, final_loss)), 'epoch_losses': epoch_losses, 'adapter_path': str(output.resolve()), 'production_claim': 'REDACTED_46'}
    (output / 'training-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
