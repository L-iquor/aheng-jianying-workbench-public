from __future__ import annotations
import argparse
import hashlib
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

def observe_events(rows, generate):
    from jsonschema import Draft202012Validator
    events = []
    for row in rows:
        task = row['stage_training_task']
        if task['decision_stage'] != 'reference_edit_observation':
            raise ValueError('REDACTED_5864')
        messages = row['messages'][:-1]
        raw = generate(messages, task['original_images'])
        answer = json.loads(raw)
        Draft202012Validator(task['output_schema']).validate(answer)
        if answer['semantic_anchor_id'] != task['semantic_anchor_id']:
            raise ValueError('REDACTED_5865')
        text = next((part['text'] for part in messages[1]['content'] if part['type'] == 'text'))
        given = json.loads(text)
        events.append({'semantic_anchor_id': task['semantic_anchor_id'], 'reference_seconds': given['current_observed_semantic_anchor']['observed_at_seconds'], 'actual_reference_pictures': given['actual_reference_pictures'], 'original_images': task['original_images'], 'raw_output': raw, 'observation': answer['editing_decision']})
    return events

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('REDACTED_5855', type=Path, required=True)
    parser.add_argument('REDACTED_5856', type=Path, required=True)
    parser.add_argument('REDACTED_5866', type=Path, required=True)
    parser.add_argument('REDACTED_2666', required=True)
    parser.add_argument('REDACTED_5860', action='store_true')
    parser.add_argument('REDACTED_5867', type=int, default=1536)
    args = parser.parse_args()
    report = json.loads((args.adapter / 'training-report.json').read_text(encoding='utf-8-sig'))
    raw = args.data.read_bytes()
    if report['editing_family'] != 'reference_learning' or report.get('modality') != 'image':
        raise ValueError('REDACTED_5868')
    rows = [json.loads(line) for line in raw.decode('utf-8-sig').splitlines() if line.strip()]
    rows = [row for row in rows if row['sample_id'] == args.sample_id]
    if not rows:
        raise ValueError('REDACTED_5869')
    timelines = ROOT / 'REDACTED_5870'
    work = next((json.loads(line) for line in timelines.read_text(encoding='utf-8-sig').splitlines() if json.loads(line)['sample_id'] == args.sample_id))
    source = Path(work['source_video'])
    source = (ROOT / source).resolve() if not source.is_absolute() else source.resolve()
    stat = source.stat()
    identity = {'path': str(source), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns}
    key = hashlib.sha256(json.dumps(identity, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    destination = ROOT / 'REDACTED_2456' / key / 'trained-edit-events.json'
    if destination.exists():
        raise ValueError('REDACTED_5871')
    import torch
    from peft import PeftModel
    from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig
    from scripts.train_aheng_editing_sft import configure_training_sdpa, visual_generation_inputs
    configure_training_sdpa(args.expand_sdpa_kv)
    processor = AutoProcessor.from_pretrained(args.base_model, local_files_only=True)
    base = AutoModelForImageTextToText.from_pretrained(args.base_model, local_files_only=True, torch_dtype=torch.float16, device_map={'': 0}, attn_implementation='sdpa', quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16))
    model = PeftModel.from_pretrained(base, args.adapter, local_files_only=True).eval()

    def generate(messages, images):
        inputs = {key: value.to(model.device) for key, value in visual_generation_inputs(processor, messages, images).items()}
        with torch.inference_mode():
            result = model.generate(**inputs, max_new_tokens=args.max_new_tokens, do_sample=False, pad_token_id=processor.tokenizer.eos_token_id)
        suffix = result[0, inputs['input_ids'].shape[1]:]
        eos = model.generation_config.eos_token_id
        eos = eos if isinstance(eos, (tuple, list)) else [eos]
        if len(suffix) >= args.max_new_tokens and int(suffix[-1]) not in eos:
            raise ValueError('REDACTED_5872')
        return processor.tokenizer.decode(suffix, skip_special_tokens=True)
    events = observe_events(rows, generate)
    record = {'source_identity': identity, 'sample_id': args.sample_id, 'adapter': str(args.adapter.resolve()), 'training_data_sha256': report['data_sha256'], 'inference_data_sha256': hashlib.sha256(raw).hexdigest(), 'scope': 'model_predicted_reference_observations_not_verified_editing_actions', 'events': events}
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'output': str(destination), 'observed_events': len(events), 'consumer': 'aheng_editing_model.learned_reference_observations'}, ensure_ascii=False))
if __name__ == '__main__':
    main()
