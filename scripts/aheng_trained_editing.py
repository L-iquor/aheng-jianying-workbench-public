from __future__ import annotations
import argparse
import copy
import hashlib
import json
import os
from contextlib import contextmanager
from pathlib import Path
import sys
from functools import lru_cache
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

def load_joint_comparison(binding):
    from scripts.aheng_joint_transfer import BUNDLE_COLUMNS
    from math import isfinite
    stage = 'content_package_expression_planning'
    consumer = 'scripts.aheng_editing_model.select_joint_execution'
    if binding.get('usage') != 'comparison_only' or binding.get('stage') != stage or binding.get('production_consumer') != consumer:
        raise ValueError('REDACTED_48')
    raw = Path(binding['path']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != binding['sha256']:
        raise ValueError('REDACTED_49')
    model = json.loads(raw)
    if model.get('method') != 'joint_event_pair_logistic' or any((model.get(k) != binding[k] for k in ('stage', 'usage', 'production_consumer'))) or tuple(model.get('columns', ())) != BUNDLE_COLUMNS or (len(model.get('weights', ())) != len(BUNDLE_COLUMNS)) or (not all((type(x) in (float, int) and isfinite(x) for x in model['weights']))) or set(model['training_sources']) & set(model['development_sources']):
        raise ValueError('REDACTED_50')
    return model

def editing_decision_stage(work_identity):
    work = work_identity or {}
    component = {'expression': 'content_package_expression_planning', 'sound': 'content_package_sound_binding'}.get(work.get('packaging_component'))
    if not component and work.get('stage') == 'content_package_editing_model':
        return 'content_package_packaging'
    if not component and work.get('phase') == 'show_highlight_edit':
        return 'show_editorial'
    return component or {'goal_and_complete_reference_selection': 'content_package_goal_selection', 'music_led_direction': 'content_package_visual_direction', 'reference_lighting_grade': 'content_package_color_grading'}.get(work.get('kind')) or work.get('decision_stage')

@lru_cache(maxsize=2)
def _schema_tokenizer_data(tokenizer):
    from lmformatenforcer import TokenEnforcerTokenizerData
    zero = tokenizer.encode('0', add_special_tokens=False)[-1]
    special, regular = (set(tokenizer.all_special_ids), [])
    for index in range(len(tokenizer)):
        if index not in special:
            after_zero = tokenizer.decode([zero, index], clean_up_tokenization_spaces=False)[1:]
            plain = tokenizer.decode([index], clean_up_tokenization_spaces=False)
            regular.append((index, after_zero, len(after_zero) > len(plain)))
    return TokenEnforcerTokenizerData(regular, lambda ids: tokenizer.decode(ids, clean_up_tokenization_spaces=False).rstrip('REDACTED_1'), tokenizer.eos_token_id, False, len(tokenizer))

def _json_string_transition(text, inside=False, escaped=False):
    for char in text:
        if inside and ord(char) < 32:
            return None
        if escaped:
            escaped = False
        elif inside and char == '\\':
            escaped = True
        elif char == 'REDACTED_2':
            inside = not inside
    return (inside, escaped)

@lru_cache(maxsize=8)
def _json_control_tokens(tokenizer, inside, escaped):
    data = _schema_tokenizer_data(tokenizer)
    return frozenset((token for token, text, _ in data.regular_tokens if _json_string_transition(text, inside, escaped) is None))

def _install_lmfe_boolean_array_count_fix():
    import lmformatenforcer.jsonschemaparser as parser_module
    original = parser_module.ListParsingState
    if getattr(original, '_aheng_boolean_count_fix', False):
        return
    probe = parser_module.JsonSchemaParser({'type': 'array', 'items': {'type': 'boolean'}, 'minItems': 3, 'maxItems': 3})
    for char in 'REDACTED_3':
        probe = probe.add_character(char)
    if ']' not in probe.get_allowed_characters():
        return

    class CompletedBooleanListState(original):
        _aheng_boolean_count_fix = True

        def add_character(self, char):
            result = super().add_character(char)
            if char == ',' and (not self.seen_list_closer) and (self.list_member_type.type == 'boolean'):
                result.num_items_seen -= 1
            return result
    parser_module.ListParsingState = CompletedBooleanListState

class _SchemaPrefix:

    def __init__(self, tokenizer, schema):
        from lmformatenforcer import JsonSchemaParser, TokenEnforcer, CharacterLevelParserConfig
        _install_lmfe_boolean_array_count_fix()
        self._schema = copy.deepcopy(schema)
        data = _schema_tokenizer_data(tokenizer)
        string_alphabet = ''.join(sorted({char for _, text, _ in data.regular_tokens for char in text if ord(char) >= 32}))
        config = CharacterLevelParserConfig(alphabet=string_alphabet)
        guided_schema = copy.deepcopy(schema)

        def numeric_constants(value):
            if isinstance(value, dict):
                if value.get('type') in {'integer', 'number'} and type(value.get('const')) in {int, float}:
                    number = value.pop('const')
                    value.update(minimum=number, maximum=number)
                for part in value.values():
                    numeric_constants(part)
            elif isinstance(value, list):
                for part in value:
                    numeric_constants(part)
        numeric_constants(guided_schema)
        parser = JsonSchemaParser(guided_schema, config=config)
        self.token_enforcer = TokenEnforcer(data, parser)
        parser.config = config
        self._string_characters = set(string_alphabet)
        self._parser_config = config
        self._prompt_prefixes = {}
        self._tokenizer = tokenizer

    def __call__(self, batch_id, sent):
        tokens = sent.tolist()
        prefix = self._prompt_prefixes.setdefault(batch_id, tuple(tokens))
        if tuple(tokens[:len(prefix)]) != prefix:
            raise ValueError('REDACTED_4')
        generated = tokens[len(prefix):]
        states = self.token_enforcer.prefix_states
        previous = states.get(tuple(generated[:-1]))
        if generated and tuple(generated) not in states:
            if previous is None:
                raise ValueError('REDACTED_5')
            if tokens[-1] not in previous.allowed_tokens.allowed_tokens:
                raise ValueError('REDACTED_6' + repr(self._tokenizer.decode(tokens[-8:])))
        decoded = self._tokenizer.decode(tokens[len(prefix):], clean_up_tokenization_spaces=False)
        if decoded.rstrip().endswith(('REDACTED_7', ']')):
            try:
                complete = json.loads(decoded)
            except ValueError:
                pass
            else:
                if isinstance(complete, (dict, list)):
                    from jsonschema import Draft202012Validator
                    Draft202012Validator(self._schema).validate(complete)
                    self.token_enforcer.get_allowed_tokens(generated)
                    return [self._tokenizer.eos_token_id]
        state = _json_string_transition(decoded)
        if state is None:
            raise ValueError('REDACTED_8')
        missing = {char for char in decoded if ord(char) >= 32} - self._string_characters
        if missing:
            self._string_characters.update(missing)
            self._parser_config.alphabet += ''.join(sorted(missing))
            self.token_enforcer.root_parser.context.alphabet_without_quotes = self._parser_config.alphabet.replace('REDACTED_2', '')
        allowed = self.token_enforcer.get_allowed_tokens(generated).allowed_tokens
        for key in list(states):
            if len(key) < len(generated) - 1:
                del states[key]
        cache = self.token_enforcer.allowed_token_cache
        while len(cache) > 64:
            del cache[next(iter(cache))]
        invalid = _json_control_tokens(self._tokenizer, *state)
        legal = [token for token in allowed if token not in invalid]
        if not legal:
            raise ValueError('REDACTED_9')
        return legal

def schema_generation_options(tokenizer, schema):
    return {'prefix_allowed_tokens_fn': _SchemaPrefix(tokenizer, schema)}

@contextmanager
def synchronous_cache_transfers(enabled):
    if not enabled:
        yield
        return
    import torch
    from transformers.cache_utils import CacheLayerMixin
    original_offload, original_prefetch = (CacheLayerMixin.offload, CacheLayerMixin.prefetch)

    def offload(layer):
        if layer.is_initialized:
            for name in ('keys', 'values'):
                tensor = getattr(layer, name)
                if tensor.device.type != 'cpu':
                    host = torch.empty(tensor.shape, dtype=tensor.dtype, device='cpu', pin_memory=False)
                    host.copy_(tensor, non_blocking=False)
                    setattr(layer, name, host)

    def prefetch(layer):
        if layer.is_initialized and layer.keys.device != layer.device:
            layer.keys = layer.keys.to(layer.device, non_blocking=False)
            layer.values = layer.values.to(layer.device, non_blocking=False)
    CacheLayerMixin.offload, CacheLayerMixin.prefetch = (offload, prefetch)
    try:
        yield
    finally:
        CacheLayerMixin.offload, CacheLayerMixin.prefetch = (original_offload, original_prefetch)

class TrainedEditingRunner:

    def __init__(self, base_model, adapter, decision_stage, *, max_new_tokens=8192, fallback_runner=None, cache_implementation=None, expand_sdpa_kv=None, python_executable=None, inference_timeout_seconds=1800):
        self.base_model, self.adapter = (Path(base_model).resolve(), Path(adapter).resolve())
        self.stage, self.max_new_tokens = (decision_stage, max_new_tokens)
        self.fallback_runner = fallback_runner
        if cache_implementation not in {None, 'dynamic', 'offloaded'}:
            raise ValueError('REDACTED_10' + str(cache_implementation))
        self.cache_implementation = cache_implementation
        self.expand_sdpa_kv = expand_sdpa_kv
        self.python_executable = Path(python_executable).resolve() if python_executable else None
        self.inference_timeout_seconds = inference_timeout_seconds
        self.report = json.loads((self.adapter / 'training-report.json').read_text(encoding='utf-8-sig'))
        if self.report.get('editing_family') != 'goal_directed':
            raise ValueError('REDACTED_11')
        stages = self.report.get('decision_stage_counts', {}).get('train')
        if stages is None:
            raw = Path(self.report['source_data']).read_bytes()
            if hashlib.sha256(raw).hexdigest() != self.report['data_sha256']:
                raise ValueError('REDACTED_12')
            trained = set(self.report['training_sample_ids'])
            rows = [json.loads(line) for line in raw.decode('utf-8-sig').splitlines() if line.strip()]
            rows = [row for row in rows if row['sample_id'] in trained]
            if {row['sample_id'] for row in rows} != trained:
                raise ValueError('REDACTED_13')
            stages = {row['decision_stage']: 1 for row in rows}
        if not stages.get(self.stage):
            raise ValueError('REDACTED_14' + self.stage)
        if self.stage == 'content_package_visual_matching':
            trained_ids = set(self.report['training_sample_ids'])
            packaging_only = [row for row in self.report.get('partial_output_supervision', {}).get('train', []) if row['sample_id'] in trained_ids and row['decision_stage'] == self.stage and row['supervised_output_fields'] and all((scope.lstrip('/').split('/')[0] == 'slot_packaging' for scope in row['supervised_output_fields']))]
            if len(packaging_only) == stages[self.stage]:
                raise ValueError('REDACTED_15')
        if self.stage == 'content_package_packaging':
            consumers = self.report.get('production_consumer_counts', {}).get('train', {})
            if set(consumers) != {'scripts.aheng_editing_model.decide_content_package_editing'}:
                raise ValueError('REDACTED_16')
        if self.stage == 'show_editorial':
            consumers = self.report.get('production_consumer_counts', {}).get('train', {})
            if set(consumers) != {'scripts.aheng_show_highlights.analyze'}:
                raise ValueError('REDACTED_17')
        if Path(self.report['base_model']).resolve() != self.base_model:
            raise ValueError('REDACTED_18')
        self.modality = self.report.get('modality', 'text')
        self.model = self.processor = self.tokenizer = None

    def _generate(self, messages, images, schema, *, on_process_started=None):
        if self.python_executable and self.python_executable != Path(sys.executable).resolve():
            import subprocess
            payload = {'base_model': str(self.base_model), 'adapter': str(self.adapter), 'decision_stage': self.stage, 'max_new_tokens': self.max_new_tokens, 'cache_implementation': self.cache_implementation, 'expand_sdpa_kv': self.expand_sdpa_kv, 'messages': messages, 'images': images, 'schema': schema}
            command = [str(self.python_executable), 'REDACTED_19', 'utf8', 'REDACTED_20', str(Path(__file__).resolve()), 'REDACTED_21']
            with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8') as process:
                if on_process_started:
                    on_process_started({'pid': process.pid, 'command': command})
                try:
                    output, error = process.communicate(json.dumps(payload, ensure_ascii=False), timeout=self.inference_timeout_seconds)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()
                    raise TimeoutError('REDACTED_22')
                if process.returncode:
                    raise RuntimeError('REDACTED_23' + (error or output)[-4000:])
            try:
                return json.loads(output.splitlines()[-1])['response_text']
            except (ValueError, KeyError, IndexError) as exc:
                raise ValueError('REDACTED_24') from exc
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoModelForImageTextToText, AutoProcessor, AutoTokenizer, BitsAndBytesConfig
        from scripts.train_aheng_editing_sft import configure_training_sdpa, visual_generation_inputs
        if self.model is None:
            configure_training_sdpa(self.report.get('sdpa_kv_mode') == 'expanded_kv' if self.expand_sdpa_kv is None else self.expand_sdpa_kv)
            if self.modality == 'image':
                self.processor = AutoProcessor.from_pretrained(self.base_model, local_files_only=True, **{'max_pixels': self.report['image_max_pixels']} if self.report.get('image_max_pixels') else {})
            self.tokenizer = self.processor.tokenizer if self.processor else AutoTokenizer.from_pretrained(self.base_model, local_files_only=True)
            model_type = AutoModelForImageTextToText if self.processor else AutoModelForCausalLM
            base = model_type.from_pretrained(self.base_model, local_files_only=True, torch_dtype=torch.float16, device_map={'': 0}, attn_implementation='sdpa', quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16))
            self.model = PeftModel.from_pretrained(base, self.adapter, local_files_only=True).eval()
        if self.processor:
            inputs = {key: value.to(self.model.device) for key, value in visual_generation_inputs(self.processor, messages, images).items()}
        else:
            text = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            inputs = self.tokenizer(text, return_tensors='pt', add_special_tokens=False).to(self.model.device)
        cache_options = {'cache_implementation': self.cache_implementation} if self.cache_implementation else {}
        with synchronous_cache_transfers(self.cache_implementation == 'offloaded'), torch.inference_mode():
            result = self.model.generate(**inputs, max_new_tokens=self.max_new_tokens, do_sample=False, pad_token_id=self.tokenizer.eos_token_id, eos_token_id=self.tokenizer.eos_token_id, **cache_options, **schema_generation_options(self.tokenizer, schema))
        suffix = result[0, inputs['input_ids'].shape[1]:]
        eos = self.tokenizer.eos_token_id
        eos = eos if isinstance(eos, (list, tuple)) else [eos]
        if len(suffix) >= self.max_new_tokens and int(suffix[-1]) not in eos:
            raise ValueError('REDACTED_25')
        return self.tokenizer.decode(suffix, skip_special_tokens=True)

    def __call__(self, prompt, schema, *, images=(), response_record_path=None, work_identity=None, recovery_context=None, writing_boundary=None):
        requested_stage = editing_decision_stage(work_identity)
        if requested_stage is not None and requested_stage != self.stage:
            if self.fallback_runner is None:
                raise ValueError('REDACTED_26' + requested_stage)
            return self.fallback_runner(prompt, schema, images=images, response_record_path=response_record_path, work_identity=work_identity, recovery_context=recovery_context, writing_boundary=writing_boundary)
        from jsonschema import Draft202012Validator
        from scripts.aheng_copy_authoring import _stable_identity, saved_response_record_for_work, is_writing_work
        from scripts.build_aheng_editing_training import production_decision_messages
        if writing_boundary is not None or is_writing_work(work_identity):
            raise ValueError('REDACTED_27')
        if bool(images) != (self.modality == 'image'):
            raise ValueError('REDACTED_28')
        image_identity = []
        for image in images:
            path = Path(image).expanduser().resolve()
            stat = path.stat()
            image_identity.append({'path': str(path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns})
        messages, projection = production_decision_messages({'original_prompt': prompt, 'output_schema': schema, 'original_images': image_identity})
        record_path = Path(response_record_path).resolve() if response_record_path else None
        if record_path and work_identity is None:
            raise ValueError('REDACTED_29')
        identity = _stable_identity(work_identity)
        if record_path:
            previous = saved_response_record_for_work(record_path, work_identity)
            if previous:
                saved = json.loads(previous.read_text(encoding='utf-8-sig'))
                if saved.get('response_text'):
                    return json.loads(saved['response_text'])
                raise ValueError('REDACTED_30' + str(previous))
            record_path = record_path.with_name(f'{record_path.stem}-{identity}{record_path.suffix}')
        request = {'prompt': prompt, 'schema': copy.deepcopy(schema), 'images': image_identity, 'model': str(self.adapter), 'executable': 'local_peft_editing_decision', 'decision_stage': self.stage, 'base_model': str(self.base_model), 'training_data_sha256': self.report['data_sha256'], 'input_projection': projection, 'decoding': 'lm_format_enforcer_original_producer_schema'}
        if self.cache_implementation is not None:
            request['cache_implementation'] = self.cache_implementation
        if self.expand_sdpa_kv is not None:
            request['sdpa_kv_mode'] = 'expanded_kv' if self.expand_sdpa_kv else 'native_gqa'
        if self.python_executable:
            request['python_executable'] = str(self.python_executable)
        if recovery_context is not None:
            request['REDACTED_31'] = copy.deepcopy(recovery_context)
        request['request_identity'] = _stable_identity(request)
        record = {'schema_version': 3, 'work_identity': copy.deepcopy(work_identity), 'work_identity_digest': identity, 'response_request_identity': request['request_identity'], 'requests': [request], 'launched': False, 'exit_code': None, 'response_text': None, 'error': None, 'attempts': []}

        def save():
            if record_path:
                record_path.parent.mkdir(parents=True, exist_ok=True)
                temporary = record_path.with_name(record_path.name + 'REDACTED_32')
                temporary.write_text(json.dumps(record, ensure_ascii=False), encoding='utf-8')
                os.replace(temporary, record_path)
        save()
        try:
            record['launched'] = True
            save()

            def process_started(identity):
                record['model_process'] = identity
                save()
            raw = self._generate(messages, image_identity, schema, on_process_started=process_started)
            record['response_text'] = raw
            answer = json.loads(raw)
            Draft202012Validator(schema).validate(answer)
            record['exit_code'] = 0
            save()
            return answer
        except Exception as exc:
            record.update(exit_code=1, error=str(exc))
            save()
            raise

def production_editing_runner(fallback_runner, configuration=None):
    if getattr(fallback_runner, '_aheng_stage_dispatch', False) is True:
        return fallback_runner
    if configuration is None:
        configuration = json.loads((ROOT / 'REDACTED_33').read_text(encoding='utf-8-sig')).get('editing_decision_adapters', {})
    if not configuration:
        return fallback_runner
    stages = {'content_package_visual_matching', 'content_package_color_grading', 'show_editorial', 'content_package_packaging', 'content_package_expression_planning', 'content_package_sound_binding', 'content_package_goal_selection', 'content_package_visual_direction'}
    unknown = set(configuration) - stages
    if unknown:
        raise ValueError('REDACTED_34' + ', '.join(sorted(unknown)))
    loaded = {}

    def dispatch(prompt, schema, *, images=(), work_identity=None, **kwargs):
        stage = editing_decision_stage(work_identity)
        if stage is None and (work_identity or {}).get('kind') == 'semantic_visual_matching' and ('content_package_visual_matching' in configuration) and json.loads(prompt).get('pictures'):
            stage = 'content_package_visual_matching'
        binding = configuration.get(stage)
        if binding and binding.get('production_consumer') and (binding['production_consumer'] != (work_identity or {}).get('production_consumer')):
            binding = None
        if binding:
            if stage not in loaded:
                adapter = Path(binding['adapter'])
                adapter = adapter if adapter.is_absolute() else ROOT / adapter
                report = json.loads((adapter / 'training-report.json').read_text(encoding='utf-8-sig'))
                loaded[stage] = TrainedEditingRunner(report['base_model'], adapter, stage, python_executable=binding.get('python'), cache_implementation=binding.get('cache_implementation', 'offloaded'), expand_sdpa_kv=binding.get('expand_sdpa_kv'), max_new_tokens=binding.get('max_new_tokens', 8192), inference_timeout_seconds=binding.get('timeout_seconds', 1800))
            runner = loaded[stage]
            if bool(images) == (runner.modality == 'image'):
                return runner(prompt, schema, images=images, work_identity=work_identity, **kwargs)
        return fallback_runner(prompt, schema, images=images, work_identity=work_identity, **kwargs)
    dispatch._aheng_stage_dispatch = True
    return dispatch

def main():
    if sys.argv[1:] == ['REDACTED_21']:
        request = json.load(sys.stdin)
        runner = TrainedEditingRunner(request['base_model'], request['adapter'], request['decision_stage'], max_new_tokens=request['max_new_tokens'], cache_implementation=request['cache_implementation'], expand_sdpa_kv=request['expand_sdpa_kv'])
        raw = runner._generate(request['messages'], request['images'], request['schema'])
        print(json.dumps({'response_text': raw}, ensure_ascii=False))
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('REDACTED_35', type=Path, required=True)
    parser.add_argument('REDACTED_36', type=Path, required=True)
    parser.add_argument('REDACTED_37', required=True)
    parser.add_argument('REDACTED_38', type=Path, required=True)
    parser.add_argument('REDACTED_39', type=Path, required=True)
    parser.add_argument('REDACTED_40', choices=('dynamic', 'offloaded'))
    parser.add_argument('REDACTED_41', action='store_true', default=None)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('REDACTED_42')
    from scripts.build_aheng_editing_training import consumed_response_request, production_decision_messages
    source = json.loads(args.request_record.read_text(encoding='utf-8-sig'))
    request = consumed_response_request(source)
    if not request:
        raise ValueError('REDACTED_43')
    production_decision_messages({'original_prompt': request['prompt'], 'output_schema': request['schema'], 'original_images': request.get('images', [])})
    runner = TrainedEditingRunner(args.base_model, args.adapter, args.stage, cache_implementation=args.cache_implementation, expand_sdpa_kv=args.expand_sdpa_kv)
    identity = {'decision_stage': args.stage, 'decoding': 'lm_format_enforcer_original_producer_schema', 'REDACTED_44': str(args.request_record.resolve()), 'source_request_sha256': hashlib.sha256(args.request_record.read_bytes()).hexdigest(), 'adapter': str(args.adapter.resolve())}
    if args.cache_implementation:
        identity['cache_implementation'] = args.cache_implementation
        identity['cache_transfer_mode'] = 'synchronous_pageable' if args.cache_implementation == 'offloaded' else 'model_default'
    if args.expand_sdpa_kv is not None:
        identity['sdpa_kv_mode'] = 'expanded_kv' if args.expand_sdpa_kv else 'native_gqa'
    runner(request['prompt'], request['schema'], images=[row['path'] for row in request.get('images', [])], response_record_path=args.output, work_identity=identity)
    from scripts.aheng_copy_authoring import saved_response_record_for_work
    print(json.dumps({'REDACTED_45': str(saved_response_record_for_work(args.output.resolve(), identity)), 'decision_stage': args.stage, 'production_activated': False}, ensure_ascii=False))
if __name__ == '__main__':
    main()
