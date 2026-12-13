from __future__ import annotations
import argparse
import json
import math
import random
from pathlib import Path
import torch
from peft import LoraConfig, get_peft_model
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = ROOT / 'training' / 'REDACTED_2353' / 'built' / 'REDACTED_6753'
DEFAULT_OUTPUT = ROOT / 'training' / 'REDACTED_2353' / 'adapters'
ALLOWED_EXPERTS = {'ait_liangliang', 'xiaomu_tebieku', 'xiebrorou', 'dingdingdang_ganfanle', 'xiuming'}

class CompleteScriptDataset(Dataset):

    def __init__(self, tokenizer, texts: list[str], max_length: int) -> None:
        self.rows = []
        for text in texts:
            token_ids = tokenizer(text, add_special_tokens=True)['input_ids']
            if tokenizer.eos_token_id is not None and token_ids[-1] != tokenizer.eos_token_id:
                token_ids.append(tokenizer.eos_token_id)
            for start in range(0, len(token_ids), max_length):
                chunk = token_ids[start:start + max_length]
                if len(chunk) >= 32:
                    self.rows.append(torch.tensor(chunk, dtype=torch.long))

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int) -> torch.Tensor:
        return self.rows[index]

def collate(rows: list[torch.Tensor], pad_token_id: int) -> dict[str, torch.Tensor]:
    width = max((len(row) for row in rows))
    input_ids = torch.full((len(rows), width), pad_token_id, dtype=torch.long)
    attention_mask = torch.zeros((len(rows), width), dtype=torch.long)
    labels = torch.full((len(rows), width), -100, dtype=torch.long)
    for index, row in enumerate(rows):
        input_ids[index, :len(row)] = row
        attention_mask[index, :len(row)] = 1
        labels[index, :len(row)] = row
    return {'input_ids': input_ids, 'attention_mask': attention_mask, 'labels': labels}

def load_texts(path: Path, expert_id: str) -> list[str]:
    texts = []
    for raw in path.read_text(encoding='utf-8-sig').splitlines():
        if not raw.strip():
            continue
        row = json.loads(raw)
        if row.get('expert_id') == expert_id:
            text = str(row.get('text', '')).strip()
            if text:
                texts.append(text)
    if not texts:
        raise ValueError(f'REDACTED_10487{expert_id}REDACTED_10488')
    return texts

@torch.no_grad()
def mean_loss(model, loader, device: torch.device) -> float:
    model.eval()
    total = 0.0
    count = 0
    for batch in loader:
        batch = {key: value.to(device) for key, value in batch.items()}
        loss = float(model(**batch).loss.detach().cpu())
        total += loss
        count += 1
    return total / max(1, count)

def main() -> int:
    parser = argparse.ArgumentParser(description='REDACTED_10489')
    parser.add_argument('REDACTED_10490', required=True, choices=sorted(ALLOWED_EXPERTS))
    parser.add_argument('REDACTED_5855', type=Path, required=True)
    parser.add_argument('REDACTED_5866', type=Path, default=DEFAULT_DATA)
    parser.add_argument('REDACTED_6777', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('REDACTED_10446', type=int, default=8)
    parser.add_argument('REDACTED_10491', type=float, default=0.0002)
    parser.add_argument('REDACTED_10439', type=int, default=768)
    parser.add_argument('REDACTED_9040', type=int, default=2333)
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise RuntimeError('REDACTED_10492')
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    texts = load_texts(args.data, args.expert)
    tokenizer = AutoTokenizer.from_pretrained(args.base_model, local_files_only=True, trust_remote_code=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    dataset = CompleteScriptDataset(tokenizer, texts, args.max_length)
    if not len(dataset):
        raise ValueError('REDACTED_10493')
    loader = DataLoader(dataset, batch_size=1, shuffle=True, collate_fn=lambda rows: collate(rows, tokenizer.pad_token_id))
    eval_loader = DataLoader(dataset, batch_size=1, shuffle=False, collate_fn=lambda rows: collate(rows, tokenizer.pad_token_id))
    model = AutoModelForCausalLM.from_pretrained(args.base_model, local_files_only=True, trust_remote_code=True, torch_dtype=torch.float16, low_cpu_mem_usage=True)
    model.config.use_cache = False
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, bias='none', task_type='CAUSAL_LM', target_modules=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']))
    device = torch.device('cuda')
    model.to(device)
    trainable = sum((parameter.numel() for parameter in model.parameters() if parameter.requires_grad))
    total_parameters = sum((parameter.numel() for parameter in model.parameters()))
    baseline_loss = mean_loss(model, eval_loader, device)
    optimizer = torch.optim.AdamW([parameter for parameter in model.parameters() if parameter.requires_grad], lr=args.learning_rate)
    model.train()
    losses = []
    for epoch in range(args.epochs):
        epoch_losses = []
        for batch in loader:
            batch = {key: value.to(device) for key, value in batch.items()}
            optimizer.zero_grad(set_to_none=True)
            loss = model(**batch).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            epoch_losses.append(float(loss.detach().cpu()))
        losses.append(sum(epoch_losses) / len(epoch_losses))
    final_loss = mean_loss(model, eval_loader, device)
    output = args.output_root / args.expert
    output.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(output, safe_serialization=True)
    tokenizer.save_pretrained(output)
    report = {'schema_version': 1, 'expert_id': args.expert, 'training_stage': 'creator_continued_pretraining_lora', 'input_authority': 'complete_continuous_original_scripts_only', 'base_model': str(args.base_model.resolve()), 'source_data': str(args.data.resolve()), 'full_script_count': len(texts), 'training_chunk_count': len(dataset), 'epochs': args.epochs, 'max_length': args.max_length, 'learning_rate': args.learning_rate, 'trainable_parameters': trainable, 'total_parameters': total_parameters, 'baseline_training_set_loss': baseline_loss, 'final_training_set_loss': final_loss, 'baseline_training_set_perplexity': math.exp(min(20.0, baseline_loss)), 'final_training_set_perplexity': math.exp(min(20.0, final_loss)), 'epoch_losses': losses, 'adapter_path': str(output.resolve()), 'production_claim': 'REDACTED_10494'}
    (output / 'training-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
