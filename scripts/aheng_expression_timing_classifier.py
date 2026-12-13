from __future__ import annotations
from pathlib import Path
import hashlib, json, sys, subprocess, copy, os
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
CONSUMER = 'scripts.aheng_expression_timing.author_native_timing_plan'
VISUAL_COMPONENTS = ['screen_text', 'picture_effect', 'graphic']
FEATURE_VERSION = 2

def opportunity_prompt(context):
    facts = {k: context[k] for k in ('complete_script', 'requirements', 'context_position', 'current_nodes') if k in context}
    facts['current_nodes'] = [{k: n[k] for k in ('node', 'text', 'duration_ms', 'speech_clock', 'source_picture_observations') if k in n} for n in facts.get('current_nodes', [])]
    return 'REDACTED_3447' + json.dumps(facts, ensure_ascii=False, separators=(',', ':')) + 'REDACTED_3448'

def base_identity(base):
    base = Path(base)
    files = ['config.json', 'model.safetensors.index.json', 'tokenizer_config.json']
    return hashlib.sha256(json.dumps({n: hashlib.sha256((base / n).read_bytes()).hexdigest() for n in files if (base / n).is_file()}, sort_keys=True).encode()).hexdigest()

class ContextEncoder:

    def __init__(self, base):
        import torch
        from transformers import AutoModelForImageTextToText, AutoTokenizer, BitsAndBytesConfig
        from scripts.train_aheng_editing_sft import configure_training_sdpa
        configure_training_sdpa(True)
        self.torch = torch
        self.base = Path(base)
        self.identity = base_identity(base)
        self.tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
        self.model = AutoModelForImageTextToText.from_pretrained(base, local_files_only=True, torch_dtype=torch.float16, device_map={'': 0}, attn_implementation='sdpa', quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)).eval()
        self.value = None

        def capture(module, args, output):
            self.value = output[0, -1].detach().float().cpu().numpy()
        self.hook = self.model.model.language_model.norm.register_forward_hook(capture)

    def encode(self, context, cache=None):
        prompt = opportunity_prompt(context)
        key = hashlib.sha256((str(FEATURE_VERSION) + self.identity + prompt).encode()).hexdigest()
        path = Path(cache) / (key + 'REDACTED_3449') if cache else None
        if path and path.is_file():
            with np.load(path, allow_pickle=False) as data:
                return (data['feature'], int(data['tokens']), key)
        messages = [{'role': 'user', 'content': prompt}]
        text = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        inputs = self.tokenizer(text, return_tensors='pt', add_special_tokens=False).to(self.model.device)
        count = inputs['input_ids'].shape[1]
        if count > 16384:
            raise ValueError('REDACTED_3450')
        with self.torch.inference_mode():
            self.model(**inputs, use_cache=False, logits_to_keep=1)
        if self.value is None or not np.isfinite(self.value).all():
            raise ValueError('REDACTED_3451')
        value = self.value.copy()
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(path, feature=value, tokens=count)
        return (value, count, key)

def predict(features, head):
    x = (np.asarray(features, dtype=np.float64) - np.asarray(head['mean'])) / np.asarray(head['scale'])
    logits = x @ np.asarray(head['coef']) + float(head['intercept'])
    return 1 / (1 + np.exp(-np.clip(logits, -50, 50)))

def contextual_features(feature, context):
    position = context['context_position']
    duration = position['complete_duration_ms']
    if duration <= 0:
        raise ValueError('REDACTED_3452')
    start, end = (position['start_ms'], position['end_ms'])
    if not 0 <= start < end <= duration:
        raise ValueError('REDACTED_3453')
    timing = np.asarray([start / duration, (start + end) / (2 * duration), (end - start) / duration, (duration - end) / duration])
    return np.concatenate((feature, timing))

def runtime_windows(nodes, evidence, anchors, requirements):
    complete = '\n'.join((n.get('text', '') for n in nodes))
    clock = []
    observations = []
    cursor = 0
    for i, node in enumerate(nodes):
        start = int(evidence[i].get('timeline_start_us', cursor))
        end = start + node['voice']['duration_us']
        for a in anchors[i]:
            clock.append({**a, 'node': i, 'global_start_us': start + a['node_offset_start_us'], 'global_end_us': start + a['node_offset_end_us']})
        for span in evidence[i].get('selected_visual_spans', []):
            if span.get('visible_evidence') and type(span.get('timeline_start_us')) is int:
                observations.append(span)
        cursor = end
    result = []
    for start in range(0, cursor, 8000000):
        end = min(cursor, start + 8000000)
        selected = [a for a in clock if a['global_start_us'] < end and a['global_end_us'] > start]
        if not selected:
            continue
        speech = [{'moment': f'm{i}', 'id': str(a['anchor_id']), 'text': a.get('text', ''), 'start_ms': round((max(start, a['global_start_us']) - start) / 1000), 'end_ms': round((min(end, a['global_end_us']) - start) / 1000)} for i, a in enumerate(selected)]
        seen = set()
        physical = []
        for s in observations:
            left = max(start, s['timeline_start_us'])
            right = min(end, s['timeline_end_us'])
            identity = (s['visual_span_id'], left, right)
            if left < right and identity not in seen:
                seen.add(identity)
                physical.append({'visual_span_id': s['visual_span_id'], 'visible_evidence': s['visible_evidence'], 'timeline_start_us': left - start, 'timeline_end_us': right - start})
        context = {'complete_script': complete, 'requirements': requirements, 'context_position': {'start_ms': round(start / 1000), 'end_ms': round(end / 1000), 'complete_duration_ms': round(cursor / 1000)}, 'current_nodes': [{'node': 0, 'text': ''.join((a.get('text', '') for a in selected)), 'duration_ms': round((end - start) / 1000), 'speech_clock': speech, 'source_picture_observations': physical}]}
        result.append({'start_us': start, 'end_us': end, 'context': context, 'source_anchors': selected})
    return result

def infer_request(request):
    folder = Path(request['adapter'])
    if request.get('backend') == 'binary_window_lora':
        from scripts.aheng_trained_editing import TrainedEditingRunner
        from scripts.build_aheng_editing_training import production_decision_messages
        report = json.loads((folder / 'training-report.json').read_text(encoding='utf-8'))
        runner = TrainedEditingRunner(report['base_model'], folder, 'content_package_expression_planning', max_new_tokens=64, expand_sdpa_kv=True)
        schema = {'type': 'object', 'properties': {'accent_opportunity': {'type': 'boolean'}}, 'required': ['accent_opportunity'], 'REDACTED_11': False}
        results = []
        for window in request['windows']:
            prompt = opportunity_prompt(window['context'])
            messages, _ = production_decision_messages({'original_prompt': prompt, 'output_schema': schema, 'original_images': []})
            raw = runner._generate(messages, [], schema)
            answer = json.loads(raw)
            results.append({'start_us': window['start_us'], 'end_us': window['end_us'], 'accent_opportunity': answer['accent_opportunity'], 'raw_answer': raw, 'input_sha256': hashlib.sha256(prompt.encode()).hexdigest()})
        return {'windows': results, 'head_sha256': hashlib.sha256((folder / 'adapter_model.safetensors').read_bytes()).hexdigest(), 'base_model': report['base_model'], 'backend': 'binary_window_lora', 'observer_facts_consumed': True, 'reference_output_images_consumed': False, 'actual_listening': False}
    head = json.loads((folder / 'classifier.json').read_text(encoding='utf-8'))
    if head['feature_version'] != FEATURE_VERSION:
        raise ValueError('REDACTED_3454')
    encoder = ContextEncoder(head['base_model'])
    if encoder.identity != head['base_identity']:
        raise ValueError('REDACTED_3455')
    results = []
    for window in request['windows']:
        feature, tokens, key = encoder.encode(window['context'], request.get('feature_cache'))
        probability = float(predict(contextual_features(feature, window['context']), head))
        results.append({'start_us': window['start_us'], 'end_us': window['end_us'], 'probability': probability, 'accent_opportunity': probability >= head['threshold'], 'input_sha256': key, 'actual_tokens': tokens})
    return {'windows': results, 'head_sha256': hashlib.sha256((folder / 'classifier.json').read_bytes()).hexdigest(), 'base_identity': encoder.identity, 'feature_version': FEATURE_VERSION, 'observer_facts_consumed': True, 'reference_output_images_consumed': False, 'actual_listening': False}

def author_opportunity_plan(binding, nodes, evidence, anchors, *, requirements='', response_record_path=None):
    from scripts.aheng_copy_authoring import _stable_identity
    windows = runtime_windows(nodes, evidence, anchors, requirements)
    folder = Path(binding['adapter'])
    folder = folder if folder.is_absolute() else ROOT / folder
    request = {'adapter': str(folder), 'backend': binding.get('backend'), 'windows': [{'start_us': w['start_us'], 'end_us': w['end_us'], 'context': w['context']} for w in windows], 'feature_cache': str(Path(response_record_path).parent / 'REDACTED_3456') if response_record_path else None}
    digest = _stable_identity(request)
    path = None
    if response_record_path:
        path = Path(response_record_path)
        path = path.with_name(path.stem + 'REDACTED_3457' + digest + path.suffix)
    if path and path.is_file():
        record = json.loads(path.read_text(encoding='utf-8'))
        if record['request'] != request:
            raise ValueError('REDACTED_3458')
        result = record['result']
    else:
        code = 'REDACTED_3459'
        process = subprocess.run([binding['python'], 'REDACTED_1274', 'REDACTED_1070', code], input=json.dumps(request, ensure_ascii=False), capture_output=True, text=True, encoding='utf-8', cwd=ROOT, timeout=binding.get('timeout_seconds', 1800), env={**os.environ, 'PYTHONIOENCODING': 'utf-8', 'PYTHONPATH': str(ROOT)})
        if process.returncode:
            raise RuntimeError('REDACTED_3460' + process.stderr[-4000:])
        result = json.loads(process.stdout.splitlines()[-1])
        if path:
            record = {'schema_version': 1, 'executable': 'local_' + str(binding.get('backend', 'context_window_classifier')), 'request': request, 'result': result, 'production_consumer': CONSUMER, 'actual_render_verified': False}
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(path.suffix + 'REDACTED_927')
            temporary.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
            os.replace(temporary, path)
    allowed = set()
    events = []
    for window, decision in zip(windows, result['windows'], strict=True):
        if decision['accent_opportunity']:
            for a in window['source_anchors']:
                for kind in VISUAL_COMPONENTS:
                    key = (a['node'], a['anchor_id'], kind)
                    if key not in allowed:
                        allowed.add(key)
                        events.append({'node': a['node'], 'anchor_id': a['anchor_id'], 'component': kind, 'start_ms': round(a['node_offset_start_us'] / 1000), 'end_ms': round(a['node_offset_end_us'] / 1000)})
    return {'events': events, 'components': VISUAL_COMPONENTS, 'selection_mode': 'opportunity_windows_choose_components_downstream', 'opportunity_windows': result['windows'], 'REDACTED_2849': str(path) if path else None, 'answer_sha256': hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()}

def main():
    request = json.load(sys.stdin)
    print(json.dumps(infer_request(request), ensure_ascii=False))
if __name__ == '__main__':
    main()
