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
DEFAULT_DATA_ROOT = ROOT / 'training' / 'REDACTED_2353' / 'sft'
DEFAULT_OUTPUT_ROOT = ROOT / 'training' / 'REDACTED_2353' / 'REDACTED_10495'
ALLOWED_EXPERTS = {'ait_liangliang', 'xiaomu_tebieku', 'xiebrorou', 'dingdingdang_ganfanle'}

class SupervisedChatDataset(Dataset):

    def __init__(self, tokenizer, rows: list[dict], max_length: int) -> None:
        self.examples: list[dict[str, torch.Tensor]] = []
        for row in rows:
            messages = row.get('messages') or []
            if len(messages) != 3 or messages[-1].get('role') != 'assistant':
                raise ValueError(f"{row.get('pair_id')}REDACTED_10496")
            prompt = tokenizer.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True)
            target = str(messages[-1].get('content', '')).strip()
            prompt_ids = tokenizer(prompt, add_special_tokens=False)['input_ids']
            target_ids = tokenizer(target, add_special_tokens=False)['input_ids']
            if tokenizer.eos_token_id is not None:
                target_ids.append(tokenizer.eos_token_id)
            combined = prompt_ids + target_ids
            if len(combined) > max_length:
                raise ValueError(f"{row.get('pair_id')}REDACTED_10497{len(combined)}REDACTED_10498{max_length}REDACTED_10499")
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
        raise ValueError(f'REDACTED_10500{path}')
    return rows

@torch.no_grad()
def mean_loss(model, loader, device: torch.device) -> float:
    model.eval()
    losses = []
    for batch in loader:
        batch = {key: value.to(device) for key, value in batch.items()}
        losses.append(float(model(**batch).loss.detach().cpu()))
    return sum(losses) / len(losses)

def main() -> int:
    parser = argparse.ArgumentParser(description='REDACTED_10501')
    parser.add_argument('REDACTED_10490', required=True, choices=sorted(ALLOWED_EXPERTS))
    parser.add_argument('REDACTED_5855', type=Path, required=True)
    parser.add_argument('REDACTED_10502', type=Path, default=DEFAULT_DATA_ROOT)
    parser.add_argument('REDACTED_6777', type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument('REDACTED_10446', type=int, default=12)
    parser.add_argument('REDACTED_10491', type=float, default=0.0001)
    parser.add_argument('REDACTED_10439', type=int, default=2048)
    parser.add_argument('REDACTED_9040', type=int, default=2333)
    parser.add_argument('REDACTED_10503', action='store_true', help='REDACTED_10504')
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise RuntimeError('REDACTED_10505')
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    source = args.data_root / f'{args.expert}REDACTED_6621'
    rows = load_rows(source)
    tokenizer = AutoTokenizer.from_pretrained(args.base_model, local_files_only=True, trust_remote_code=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    dataset = SupervisedChatDataset(tokenizer, rows, args.max_length)
    loader = DataLoader(dataset, batch_size=1, shuffle=True, collate_fn=lambda values: collate(values, tokenizer.pad_token_id))
    eval_loader = DataLoader(dataset, batch_size=1, shuffle=False, collate_fn=lambda values: collate(values, tokenizer.pad_token_id))
    model_kwargs = {'local_files_only': True, 'trust_remote_code': True, 'torch_dtype': torch.float16, 'low_cpu_mem_usage': True}
    if args.load_in_4bit:
        model_kwargs.update({'device_map': {'': 0}, 'quantization_config': BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_compute_dtype=torch.float16, bnb_4bit_use_double_quant=True)})
    model = AutoModelForCausalLM.from_pretrained(args.base_model, **model_kwargs)
    model.config.use_cache = False
    if args.load_in_4bit:
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    else:
        model.gradient_checkpointing_enable()
        model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, bias='none', task_type='CAUSAL_LM', target_modules=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']))
    device = torch.device('cuda')
    if not args.load_in_4bit:
        model.to(device)
    trainable = sum((parameter.numel() for parameter in model.parameters() if parameter.requires_grad))
    baseline_loss = mean_loss(model, eval_loader, device)
    optimizer = torch.optim.AdamW([parameter for parameter in model.parameters() if parameter.requires_grad], lr=args.learning_rate)
    epoch_losses = []
    for _ in range(args.epochs):
        model.train()
        losses = []
        for batch in loader:
            batch = {key: value.to(device) for key, value in batch.items()}
            optimizer.zero_grad(set_to_none=True)
            loss = model(**batch).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            losses.append(float(loss.detach().cpu()))
        epoch_losses.append(sum(losses) / len(losses))
    final_loss = mean_loss(model, eval_loader, device)
    output = args.output_root / args.expert
    output.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(output, safe_serialization=True)
    tokenizer.save_pretrained(output)
    report = {'schema_version': 1, 'expert_id': args.expert, 'training_stage': 'reference_conditioned_script_sft_lora', 'base_model': str(args.base_model.resolve()), 'source_data': str(source.resolve()), 'pair_count': len(rows), 'pair_ids': [row['pair_id'] for row in rows], 'epochs': args.epochs, 'max_length': args.max_length, 'learning_rate': args.learning_rate, 'load_in_4bit': args.load_in_4bit, 'quantization': 'nf4_double_quant' if args.load_in_4bit else 'fp16', 'trainable_parameters': trainable, 'baseline_training_loss': baseline_loss, 'final_training_loss': final_loss, 'baseline_training_perplexity': math.exp(min(20.0, baseline_loss)), 'final_training_perplexity': math.exp(min(20.0, final_loss)), 'epoch_losses': epoch_losses, 'adapter_path': str(output.resolve()), 'production_claim': 'REDACTED_10506'}
    (output / 'training-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
