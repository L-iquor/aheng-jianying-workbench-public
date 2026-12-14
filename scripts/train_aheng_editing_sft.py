from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
import sys
import tempfile
from contextlib import contextmanager, nullcontext
from functools import wraps
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
FAMILIES = {'goal_directed': set(), 'reference_learning': {'ait_liangliang', 'xiaomu_tebieku', 'xiebrorou', 'dingdingdang_ganfanle', 'ato', 'li_xiaopang', 'xiuming'}, 'voice_method_pool': {'ait_liangliang', 'xiaomu_tebieku', 'xiebrorou', 'dingdingdang_ganfanle'}, 'atmosphere_bgm': {'ato', 'li_xiaopang', 'xiuming'}}

def _reviewed_component_cell(row, task, supervision):
    provided = task.get('provided_inputs', {})
    if not (supervision.get('all_native_frames_reviewed') and (supervision.get('machine_visual_review') or supervision.get('human_reviewed')) and (supervision.get('target_event_windows_in_input') is False) and (provided.get('gold_review_range_consumed') is False) and provided.get('current_words_projected_from_actual_source_clock') and isinstance(row.get('gold_provenance'), dict) and row['gold_provenance'].get('review') and ('/use_component' in supervision.get('supervised_trigger_fields', []))):
        return None
    try:
        context = json.loads(task['original_prompt'].splitlines()[-1])
        start, end = context['decision_range_us']
        kind = context['component']
        if not 0 <= start < end or kind not in ('screen_text', 'graphic', 'picture_effect') or task['boolean_decision_component_map']['/use_component'] != kind:
            return None
    except (KeyError, ValueError, IndexError, TypeError, AttributeError):
        return None
    label = task.get('decision_target', {}).get('use_component')
    events = supervision.get('event_selection_targets', [])
    if label is True and any((e.get('component') == kind and e.get('start_us') == start and (e.get('end_us') == end) for e in events)):
        return 'active'
    if label is False and (not events) and (not row.get('positive_only_graphic_scope')) and any((w.get('evidence') and kind in w.get('components', []) and (w.get('start_us') == start) and (w.get('end_us') == end) for w in supervision.get('reviewed_empty_windows', []))):
        return 'empty'
    return None

def packaging_timing_coverage(rows):
    result = {'given_event_window_tasks': 0, 'autonomous_timing_tasks': 0, 'reviewed_no_effect_tasks': 0, 'unclassified_tasks': 0}
    groups = {}
    for row in rows:
        task = row.get('stage_training_task', {})
        if row.get('decision_stage') not in {'content_package_packaging', 'content_package_expression_planning', 'content_package_sound_binding'}:
            continue
        supplied = task.get('provided_inputs', {}).get('semantic_anchors')
        supervision = task.get('timing_supervision', {})
        category = 'unclassified_tasks'
        empty = False
        if supplied == 'measured_original_event_windows':
            category = 'given_event_window_tasks'
        elif supervision.get('task_scope') == 'REDACTED_1':
            cell = _reviewed_component_cell(row, task, supervision)
            if cell:
                category = 'autonomous_timing_tasks'
                empty = cell == 'empty'
        elif supervision.get('input_clock_basis') == 'source_speech_shots_actions' and supervision.get('target_event_windows_in_input') is False and supervision.get('supervised_trigger_fields') and supervision.get('source_review'):
            if supervision.get('event_selection_targets', task.get('decision_target', {}).get('events')):
                category = 'autonomous_timing_tasks'
            elif supervision.get('reviewed_empty_windows') and (not row.get('positive_only_graphic_scope')):
                category = 'autonomous_timing_tasks'
                empty = True
        result[category] += 1
        result['reviewed_no_effect_tasks'] += int(empty)
        for work in work_type_keys(row):
            key = (work, row['decision_stage'], task.get('production_consumer') or 'unknown', 'image' if task.get('original_images') else 'text', row['gold_provenance'].get('component') or 'combined' if isinstance(row.get('gold_provenance'), dict) else 'combined', category)
            group = groups.setdefault(key, {'draws': 0, 'sources': set(), 'empty': set()})
            group['draws'] += 1
            identity = row.get('source_sample_id') or row.get('sample_id')
            if identity:
                group['sources'].add(identity)
                if empty:
                    group['empty'].add(identity)
    result['by_scope'] = [dict(work_type=w, stage=stage, consumer=consumer, modality=modality, component=kind, category=category, draws=g['draws'], unique_samples=len(g['sources']), unique_reviewed_empty=len(g['empty'])) for (w, stage, consumer, modality, kind, category), g in sorted(groups.items())]
    return result

def work_type_key(row):
    kind = row.get('work_type') or {'type': 'REDACTED_2'}
    return ':'.join(filter(None, (kind['type'], kind.get('presenter_gender'))))

def work_type_keys(row):
    members = row.get('work_types_by_slot')
    return {work_type_key({'work_type': kind}) for kind in members.values()} if members else {work_type_key(row)}

def family_split(rows, family, seed=2333, work_type=None, *, allow_image_inputs=False, held_out_packages=None):
    if family == 'goal_directed':
        rows = [row for row in rows if row.get('editing_family') == family and row.get('status') in {'accepted_rendered_edit', 'published_reference_decision', 'accepted_native_field_correction'} and row.get('messages')]
        for row in rows:
            if row.get('status') == 'published_reference_decision':
                source = row['reference_source_identity']
                stat = Path(source['path']).stat()
                if row.get('source_kind') != 'published_reference' or row.get('package_id') != row.get('reference_id') or stat.st_size != source['bytes'] or (stat.st_mtime_ns != source['modified_ns']):
                    raise ValueError('REDACTED_3')
            task = row.get('stage_training_task', {})
            if not allow_image_inputs and (task.get('original_images') or task.get('supervision_modality') == 'image_conditioned_decision'):
                raise ValueError('REDACTED_4')
            if row.get('decision_stage') not in {'content_package_goal_selection', 'content_package_packaging', 'content_package_visual_direction', 'content_package_visual_matching', 'content_package_color_grading', 'show_editorial', 'content_package_expression_planning', 'content_package_sound_binding'} or task.get('decision_stage') != row['decision_stage'] or json.loads(row['messages'][-1]['content']) != task.get('decision_target'):
                raise ValueError('REDACTED_5')
        corrections = [row for row in rows if row['status'] == 'accepted_native_field_correction']
        for row in corrections:
            task = row['stage_training_task']
            proof = task.get('native_correction', {})
            pairs = proof.get('field_pairs', {})
            if not pairs or not proof.get('acceptance') or (not proof.get('accepted_draft')) or (not row.get('rendered_output')) or (not proof.get('source_transaction')) or (row['decision_stage'] != 'content_package_packaging') or (set(task.get('supervised_output_fields', [])) != set(pairs)) or any((not scope.startswith('/ordinary_captions/phrase_bindings/') or not scope.endswith(('/center_x', '/center_y')) or change['before'] == change['after'] or (decision_scope_value(task['decision_target'], scope) != change['after']) for scope, change in pairs.items())):
                raise ValueError('REDACTED_6')
        corrected_packages = {row['package_id'] for row in corrections}
        migration_rows = [row for row in rows if row['status'] == 'accepted_rendered_edit']
        rows = [row for row in rows if row['status'] == 'published_reference_decision']
        development = set()
        source_packages = {}
        for row in rows:
            role = row.get('partition_role')
            if role in ('sealed', 'sealed_test', 'test', 'blind_test'):
                raise ValueError('REDACTED_7')
            if role == 'development':
                development.add(row['package_id'])
            source = row.get('source_sample_id') or row['sample_id']
            if source_packages.setdefault(source, row['package_id']) != row['package_id']:
                raise ValueError('REDACTED_8')
            task = row['stage_training_task']
            supervision = task.get('timing_supervision', {})
            if supervision.get('target_event_windows_in_input') is False:
                if supervision.get('task_scope') == 'REDACTED_1':
                    if _reviewed_component_cell(row, task, supervision) is None:
                        raise ValueError('REDACTED_9')
                elif not supervision.get('event_selection_targets', task['decision_target'].get('events')):
                    if row.get('positive_only_graphic_scope') or not supervision.get('source_review') or (not supervision.get('reviewed_empty_windows')):
                        raise ValueError('REDACTED_10')
        if development:
            if any((row.get('partition_role') == 'training' and row['package_id'] in development for row in rows)):
                raise ValueError('REDACTED_11')
            if held_out_packages and (not development.issubset(held_out_packages)):
                raise ValueError('REDACTED_12')
            held_out_packages = held_out_packages or development
        packages = sorted({row['package_id'] for row in rows})
        if len(packages) < 2:
            raise ValueError('REDACTED_13')
        random.Random(seed).shuffle(packages)
        held_out = set(packages[:max(1, round(len(packages) * 0.2))])

        def decision_scope(row):
            task = row.get('stage_training_task', {})
            scope = (row['decision_stage'], task.get('production_consumer', ''))
            if task.get('timing_supervision', {}).get('target_event_windows_in_input') is False:
                scope += ('active_window' if task.get('timing_supervision', {}).get('event_selection_targets', task['decision_target'].get('events')) else 'clean_window',)
            return scope
        stage_packages = {scope: {row['package_id'] for row in rows if decision_scope(row) == scope} for scope in {decision_scope(row) for row in rows}}
        for kind in ('screen_text', 'graphic', 'picture_effect', 'sound_effect'):
            members = {row['package_id'] for row in rows if row.get('stage_training_task', {}).get('timing_supervision', {}).get('target_event_windows_in_input') is False and any((e.get('component') == kind for e in row['stage_training_task'].get('timing_supervision', {}).get('event_selection_targets', row['stage_training_task']['decision_target'].get('events', []))))}
            if members:
                stage_packages['content_package_expression_planning', 'scripts.aheng_expression_timing.author_native_timing_plan', 'positive_' + kind] = members
        shared_stages = {stage: members for stage, members in stage_packages.items() if len(members) >= 2}
        for stage, members in () if held_out_packages else sorted(shared_stages.items()):
            if members & held_out and members - held_out:
                continue
            covered = {key for key, values in shared_stages.items() if values & held_out and values - held_out} | {stage}
            candidates = [package for package in packages if package not in held_out and (members & held_out or package in members)]
            trials = [held_out - {old} | {new} for new in candidates for old in packages if old in held_out]
            trials.extend((held_out | {new} for new in candidates))
            replacement = next((trial for trial in trials if all((shared_stages[key] & trial and shared_stages[key] - trial for key in covered))), None)
            if replacement is None:
                raise ValueError(f'REDACTED_14{stage}REDACTED_15')
            held_out = replacement
        if held_out_packages:
            requested = set(held_out_packages)
            if not requested < set(packages):
                raise ValueError('REDACTED_16')
            if any((not (members & requested and members - requested) for members in shared_stages.values())):
                raise ValueError('REDACTED_17')
            held_out = requested
        if work_type:
            rows = [row for row in rows if work_type in work_type_keys(row)]
            if not rows:
                raise ValueError(f'REDACTED_18{work_type}REDACTED_19')
        migration_rows = [row for row in migration_rows if row['package_id'] not in set(packages) | corrected_packages and (not work_type or work_type in work_type_keys(row))]
        scoped_train = [row for row in corrections if row['package_id'] not in held_out and (not work_type or work_type in work_type_keys(row))]
        return ([row for row in rows if row['package_id'] not in held_out] + scoped_train, [row for row in rows if row['package_id'] in held_out] + migration_rows)
    creators = {row['creator_id'] for row in rows} if family == 'reference_learning' else FAMILIES[family]
    rows = [row for row in rows if row['creator_id'] in creators]
    held_out = set()
    for creator in sorted(creators):
        samples = sorted({row['sample_id'] for row in rows if row['creator_id'] == creator})
        random.Random(f'{seed}:{creator}').shuffle(samples)
        if len(samples) < 2:
            if family == 'reference_learning':
                continue
            raise ValueError(f'{creator}REDACTED_20')
        held_out.update(samples[:max(1, round(len(samples) * 0.2))])
    return ([row for row in rows if row['sample_id'] not in held_out], [row for row in rows if row['sample_id'] in held_out])

def production_modality_split(path, rows, modality, seed=2333, work_type=None, *, held_out_packages=None):
    for row in rows:
        images = row.get('stage_training_task', {}).get('original_images', [])
        if bool(images) != (modality == 'image'):
            raise ValueError('REDACTED_21')
    names = ('REDACTED_22', 'REDACTED_23')
    pool = list(rows)
    selected = {row['sample_id'] for row in rows}
    identities = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()}
    if path.name in names:
        peer = path.with_name(next((name for name in names if name != path.name)))
        if peer.is_file():
            raw = peer.read_bytes()
            pool.extend((json.loads(line) for line in raw.decode('utf-8-sig').splitlines() if line.strip()))
            identities[peer.name] = hashlib.sha256(raw).hexdigest()
        for name in ('REDACTED_24', 'REDACTED_25', 'REDACTED_26'):
            source = path.with_name(name)
            if not source.is_file():
                continue
            raw = source.read_bytes()
            references = [json.loads(line) for line in raw.decode('utf-8-sig').splitlines() if line.strip()]
            existing = {row['sample_id'] for row in pool}
            for row in references:
                if row['sample_id'] in existing:
                    raise ValueError('REDACTED_27' + row['sample_id'])
                existing.add(row['sample_id'])
                pool.append(row)
                if bool(row.get('stage_training_task', {}).get('original_images')) == (modality == 'image'):
                    selected.add(row['sample_id'])
            identities[source.name] = hashlib.sha256(raw).hexdigest()
    train, held = family_split(pool, 'goal_directed', seed, work_type, allow_image_inputs=True, held_out_packages=held_out_packages)
    return ([row for row in train if row['sample_id'] in selected], [row for row in held if row['sample_id'] in selected], identities)

def visual_generation_inputs(processor, messages, original_images):
    actual = [part['image'] for message in messages if isinstance(message.get('content'), list) for part in message['content'] if part.get('type') == 'image']
    if not original_images or actual != [image['path'] for image in original_images]:
        raise ValueError('REDACTED_28')
    for image in original_images:
        path = Path(image['path'])
        stat = path.stat()
        if stat.st_size != image['bytes'] or stat.st_mtime_ns != image['modified_ns']:
            raise ValueError('REDACTED_29' + str(path))
    inputs = processor.apply_chat_template(messages, tokenize=True, add_generation_prompt=True, return_dict=True, return_tensors='pt', enable_thinking=False)
    if 'pixel_values' not in inputs or not inputs['pixel_values'].numel():
        raise ValueError('REDACTED_30')
    if 'image_grid_thw' in inputs and inputs['image_grid_thw'].shape[0] != len(original_images):
        raise ValueError('REDACTED_31')
    return dict(inputs)

def decision_task_subset(rows, *, decision_stage=None, production_consumer=None):
    return [row for row in rows if (not decision_stage or row.get('decision_stage') == decision_stage) and (not production_consumer or row.get('stage_training_task', {}).get('production_consumer') == production_consumer)]

def decision_scope_value(value, scope):
    parts = scope[1:].split('/') if scope.startswith('/') else [scope]
    for part in parts:
        part = part.replace('REDACTED_32', '/').replace('REDACTED_33', 'REDACTED_34')
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value

def decision_execution_value(value):
    if isinstance(value, dict):
        return {key: decision_execution_value(item) for key, item in value.items() if key != 'reason'}
    if isinstance(value, list):
        return [decision_execution_value(item) for item in value]
    return value

def decision_answer_tokens(tokenizer, text, supervised_fields=None):
    decoder, spans, reasons = (json.JSONDecoder(), {}, [])

    def whitespace(pos):
        while pos < len(text) and text[pos].isspace():
            pos += 1
        return pos

    def scan(index, path):
        start = index = whitespace(index)
        if text[index:index + 1] == 'REDACTED_35':
            index = whitespace(index + 1)
            keys = set()
            while text[index:index + 1] != 'REDACTED_36':
                key_start = index
                key, index = decoder.raw_decode(text, index)
                index = whitespace(index)
                if not isinstance(key, str) or key in keys or text[index:index + 1] != ':':
                    raise ValueError('REDACTED_37')
                keys.add(key)
                child = path + '/' + key.replace('REDACTED_34', 'REDACTED_33').replace('/', 'REDACTED_32')
                index = scan(whitespace(index + 1), child)
                if key == 'reason':
                    reasons.append((key_start, index))
                if path == '':
                    spans[key] = (key_start, index)
                index = whitespace(index)
                if text[index:index + 1] != ',':
                    break
                index = whitespace(index + 1)
            if text[index:index + 1] != 'REDACTED_36':
                raise ValueError('REDACTED_38')
            index += 1
        elif text[index:index + 1] == '[':
            index, item = (whitespace(index + 1), 0)
            while text[index:index + 1] != ']':
                index = whitespace(scan(index, path + '/' + str(item)))
                item += 1
                if text[index:index + 1] != ',':
                    break
                index = whitespace(index + 1)
            if text[index:index + 1] != ']':
                raise ValueError('REDACTED_39')
            index += 1
        else:
            _, index = decoder.raw_decode(text, index)
        spans[path] = (start, index)
        return index
    end = scan(0, '')
    if whitespace(end) != len(text):
        raise ValueError('REDACTED_40')
    if supervised_fields and ('' in supervised_fields or not set(supervised_fields) <= spans.keys()):
        raise ValueError('REDACTED_41')
    encoded = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)
    ids = list(encoded['input_ids'])
    ranges = [spans[key] for key in supervised_fields] if supervised_fields else [(0, len(text))]

    def covered(start, end, left, right):
        syntax = set('REDACTED_42')
        return start < right and end > left and all((c in syntax for c in text[start:min(end, left)] + text[max(start, right):end]))
    labels = [token if end > start and any((covered(start, end, left, right) for left, right in ranges)) and (not any((start < right and end > left for left, right in reasons))) else -100 for token, (start, end) in zip(ids, encoded['offset_mapping'])]
    if not any((label != -100 for label in labels)):
        raise ValueError('REDACTED_43')
    if tokenizer.eos_token_id is not None:
        ids.append(tokenizer.eos_token_id)
        labels.append(tokenizer.eos_token_id)
    return (ids, labels)

class SupervisedVisualChatDataset:

    def __init__(self, processor, rows, max_length, boolean_class_weights=None):
        self.boolean_class_weights = boolean_class_weights
        self.processor, self.rows, self.max_length = (processor, rows, max_length)
        self.examples = []
        for row in rows:
            encoded = self._encode(row)
            self.examples.append({'sample_id': row['sample_id'], 'tokens': encoded['input_ids'].shape[1], 'supervised_tokens': int(encoded['labels'].ne(-100).sum()), 'image_count': len(row['stage_training_task']['original_images']), 'pixel_shape': list(encoded['pixel_values'].shape)})

    def _encode(self, row):
        import torch
        messages = row['messages']
        if messages[-1]['role'] != 'assistant':
            raise ValueError('REDACTED_44')
        batch = visual_generation_inputs(self.processor, messages[:-1], row['stage_training_task']['original_images'])
        prefix_length = batch['input_ids'].shape[1]
        tokenizer = self.processor.tokenizer
        target, labels = decision_answer_tokens(tokenizer, messages[-1]['content'], row['stage_training_task'].get('supervised_output_fields'))
        target = torch.tensor([target], dtype=batch['input_ids'].dtype)
        labels = torch.tensor([labels], dtype=batch['input_ids'].dtype)
        if prefix_length + target.shape[1] > self.max_length:
            raise ValueError(f"{row['sample_id']}REDACTED_45{self.max_length}REDACTED_46")
        batch['input_ids'] = torch.cat((batch['input_ids'], target), dim=1)
        batch['attention_mask'] = torch.cat((batch['attention_mask'], torch.ones_like(target)), dim=1)
        if 'mm_token_type_ids' in batch:
            batch['mm_token_type_ids'] = torch.cat((batch['mm_token_type_ids'], torch.zeros_like(target)), dim=1)
        batch['labels'] = torch.cat((torch.full((1, prefix_length), -100, dtype=target.dtype), labels), dim=1)
        if self.boolean_class_weights:
            weights = torch.ones_like(labels, dtype=torch.float32)
            task = row['stage_training_task']
            for scope in task.get('supervised_output_fields', []):
                value = decision_scope_value(task['decision_target'], scope)
                if value is not True:
                    continue
                component = task['boolean_decision_components'][int(scope.rsplit('/', 1)[1])]
                _, mask = decision_answer_tokens(tokenizer, messages[-1]['content'], [scope])
                for i, label in enumerate(mask[:-1]):
                    if label != -100:
                        weights[0, i] = self.boolean_class_weights[component]['positive_weight']
            batch['decision_loss_weights'] = torch.cat((weights.new_zeros((1, prefix_length)), weights), dim=1)
        return batch

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        return self._encode(self.rows[index])

def collate_visual_decisions(rows):
    if len(rows) != 1:
        raise ValueError('REDACTED_47')
    return rows[0]

def assistant_loss_inputs(inputs):
    labels = inputs.get('labels')
    if labels is None:
        return inputs
    supervised = labels[:, 1:].ne(-100).any(dim=0).nonzero(as_tuple=False).flatten()
    if not supervised.numel():
        return inputs
    import torch
    selected_labels = torch.cat((labels.new_full((labels.shape[0], 1), -100), labels[:, supervised + 1]), dim=1)
    positions = torch.cat((supervised, supervised.new_tensor([labels.shape[1] - 1])))
    result = {**inputs, 'labels': selected_labels, 'logits_to_keep': positions}
    if 'decision_loss_weights' in inputs:
        weights = inputs['decision_loss_weights']
        result['decision_loss_weights'] = torch.cat((weights.new_zeros((weights.shape[0], 1)), weights[:, supervised + 1]), dim=1)
    return result

def activation_memory_context(offload_to_cpu=False):
    if not offload_to_cpu:
        return nullcontext()
    import torch

    def pack(tensor):
        if not tensor.is_cuda or tensor.is_leaf:
            return tensor.detach()
        return (tensor.device, tensor.detach().to('cpu'))

    def unpack(saved):
        if isinstance(saved, tuple):
            device, tensor = saved
            return tensor.to(device)
        return saved
    return torch.autograd.graph.saved_tensors_hooks(pack, unpack)

@contextmanager
def decoder_activation_memory_context(model, enabled=False):
    if not enabled:
        yield
        return
    layers = model.get_base_model().model.layers
    originals = []
    try:
        for layer in layers:
            original = layer.forward
            originals.append((layer, 'forward' in layer.__dict__, original))

            def wrap_forward(forward):

                @wraps(forward)
                def scoped(*args, **kwargs):
                    with activation_memory_context(True):
                        return forward(*args, **kwargs)
                return scoped
            layer.forward = wrap_forward(original)
        yield
    finally:
        for layer, was_instance_attribute, original in originals:
            if was_instance_attribute:
                layer.forward = original
            else:
                del layer.forward

@contextmanager
def file_backed_checkpoint_storage(directory):
    if directory is None:
        yield None
        return
    import torch
    from unsloth_zoo import gradient_checkpointing as gc
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix='REDACTED_48', dir=directory))
    state = {'directory': str(root), 'files_created': 0, 'allocated_file_bytes': 0, 'storage': 'torch_from_file_shared_cpu', 'cleanup': 'after_process_exit', 'copy_stream': 'initial_compute_stream', 'double_buffer': False}
    original_new, original_grow = (gc._new_host_buffer, gc._grow_host_buffer)
    original_stream = gc._new_extra_stream
    original_double_buffer_disabled = gc._double_buffer_disabled

    def allocate(numel, dtype):
        descriptor, name = tempfile.mkstemp(prefix='REDACTED_49', suffix='REDACTED_50', dir=root)
        os.close(descriptor)
        buffer = torch.from_file(name, shared=True, size=numel, dtype=dtype, device='cpu')
        state['files_created'] += 1
        state['allocated_file_bytes'] += buffer.untyped_storage().nbytes()
        return gc._mark_host_buffer(buffer)

    def grow(buffer, new_size):
        if new_size <= buffer.numel():
            return buffer
        if new_size <= buffer.untyped_storage().nbytes() // buffer.element_size():
            buffer.resize_(new_size)
            return gc._mark_host_buffer(buffer)
        return allocate(new_size, buffer.dtype)
    gc._new_host_buffer, gc._grow_host_buffer = (allocate, grow)
    gc._new_extra_stream = gc._compute_stream
    gc._double_buffer_disabled = lambda: True
    try:
        yield state
    finally:
        gc._new_host_buffer, gc._grow_host_buffer = (original_new, original_grow)
        gc._new_extra_stream = original_stream
        gc._double_buffer_disabled = original_double_buffer_disabled

def configure_training_sdpa(expand_kv):
    if expand_kv:
        from transformers.integrations import sdpa_attention
        sdpa_attention.use_gqa_in_sdpa = lambda *args, **kwargs: False
    return 'expanded_kv' if expand_kv else 'native_gqa'

def checkpoint_training_report(report, optimizer_steps):
    return {**report, 'stage': 'training_checkpoint_candidate', 'optimizer_steps': optimizer_steps, 'training_completed': False}

def resume_training_identity(checkpoint, report):
    checkpoint = Path(checkpoint).resolve()
    metadata = checkpoint / 'training-report.json'
    if not metadata.is_file():
        metadata = checkpoint.parent / 'training-report.json'
    previous = json.loads(metadata.read_text(encoding='utf-8-sig'))
    if metadata.parent != checkpoint and Path(previous['adapter_path']).resolve() != checkpoint.parent:
        raise ValueError('REDACTED_51')
    state = json.loads((checkpoint / 'trainer_state.json').read_text(encoding='utf-8-sig'))
    fields = ('editing_family', 'data_sha256', 'training_sample_ids', 'held_out_sample_ids', 'selected_work_type', 'selected_decision_stage', 'selected_production_consumer', 'independent_packaging', 'component_packaging', 'image_max_pixels', 'balance_boolean_decisions', 'boolean_class_weights_train_only', 'fixed_held_out_packages', 'decision_loss_normalization')
    changed = [key for key in fields if previous.get(key, False if key in {'independent_packaging', 'component_packaging'} else None) != report.get(key, False if key in {'independent_packaging', 'component_packaging'} else None)]
    if previous.get('modality', 'text') != report.get('modality', 'text'):
        changed.append('modality')
    partial = any((item.get('supervised_output_fields') for split in report.get('partial_output_supervision', {}).values() for item in split))
    if partial and previous.get('answer_end_supervision', False) != report.get('answer_end_supervision', False):
        changed.append('answer_end_supervision')
    if 'partition_source_sha256' in previous and previous['partition_source_sha256'] != report.get('partition_source_sha256', {}):
        changed.append('partition_source_sha256')
    if Path(previous['base_model']).resolve() != Path(report['base_model']).resolve():
        changed.append('base_model')
    if previous.get('backend', 'transformers') != report.get('backend', 'transformers'):
        changed.append('backend')
    if previous.get('component_packaging') and previous.get('component_sound_binding_contract', 1) != report.get('component_sound_binding_contract', 1):
        changed.append('component_sound_binding_contract')
    if changed:
        raise ValueError('REDACTED_52' + ', '.join(changed))
    if not (checkpoint / 'optimizer.pt').is_file() or not (checkpoint / 'scheduler.pt').is_file():
        raise ValueError('REDACTED_53' + str(checkpoint))
    if previous.get('optimizer_steps') != state['global_step']:
        raise ValueError('REDACTED_54')
    return {'checkpoint': str(checkpoint), 'optimizer_steps': state['global_step'], 'data_sha256': previous['data_sha256']}

def main():
    parser = argparse.ArgumentParser(description='REDACTED_55')
    parser.add_argument('REDACTED_56', choices=sorted(FAMILIES), required=True)
    parser.add_argument('REDACTED_57', choices=('text', 'image'), default='text')
    parser.add_argument('REDACTED_58', action='store_true')
    parser.add_argument('REDACTED_59', type=int, help='REDACTED_60')
    parser.add_argument('REDACTED_61', help='REDACTED_62')
    parser.add_argument('REDACTED_63', help='REDACTED_64')
    parser.add_argument('REDACTED_65', action='store_true', help='REDACTED_66')
    parser.add_argument('REDACTED_67', action='store_true', help='REDACTED_68')
    parser.add_argument('REDACTED_69', choices=('REDACTED_70', 'REDACTED_71', 'atmosphere', 'show_highlight', 'specified_work'), help='REDACTED_72')
    parser.add_argument('REDACTED_73', type=Path, required=True)
    parser.add_argument('REDACTED_74', type=Path)
    parser.add_argument('REDACTED_75', type=Path, required=True)
    parser.add_argument('REDACTED_76', type=int, default=12288)
    parser.add_argument('REDACTED_77', choices=('transformers', 'unsloth'), default='transformers', help='REDACTED_78')
    parser.add_argument('REDACTED_79', type=int, default=0, help='REDACTED_80')
    parser.add_argument('REDACTED_81', type=Path, help='REDACTED_82')
    parser.add_argument('REDACTED_83', type=int, default=1)
    parser.add_argument('REDACTED_84', type=int, default=2333)
    parser.add_argument('REDACTED_85', action='append', default=[])
    parser.add_argument('REDACTED_86', action='store_true')
    parser.add_argument('REDACTED_87', action='store_true', help='REDACTED_88')
    parser.add_argument('REDACTED_89', type=int, default=100, help='REDACTED_90')
    parser.add_argument('REDACTED_91', type=float, help='REDACTED_92')
    parser.add_argument('REDACTED_93', action='store_true', help='REDACTED_94')
    parser.add_argument('REDACTED_95', type=Path)
    parser.add_argument('REDACTED_96', type=Path)
    args = parser.parse_args()
    if args.initial_loss_scale is not None and (not math.isfinite(args.initial_loss_scale) or args.initial_loss_scale <= 0):
        parser.error('REDACTED_97')
    if args.modality == 'image' and args.backend != 'transformers':
        parser.error('REDACTED_98')
    if args.backend == 'unsloth' and args.expand_sdpa_kv:
        parser.error('REDACTED_99')
    if args.mlp_tile_rows < 0 or (args.mlp_tile_rows and args.backend != 'unsloth'):
        parser.error('REDACTED_100')
    if args.checkpoint_storage_directory and args.backend != 'unsloth':
        parser.error('REDACTED_101')
    if args.data is None:
        name = 'REDACTED_102' if args.modality == 'image' and args.family == 'reference_learning' else 'REDACTED_23' if args.modality == 'image' else 'REDACTED_22' if args.family == 'goal_directed' else 'REDACTED_103'
        args.data = ROOT / 'REDACTED_104' / name
    raw = args.data.read_bytes()
    rows = [json.loads(line) for line in raw.decode('utf-8-sig').splitlines() if line.strip()]
    if args.work_type and args.family != 'goal_directed':
        parser.error('REDACTED_105')
    if args.component_packaging and args.independent_packaging:
        parser.error('REDACTED_106')
    if (args.decision_stage or args.production_consumer or args.independent_packaging or args.component_packaging) and args.family != 'goal_directed':
        parser.error('REDACTED_107')
    if args.family == 'goal_directed':
        train_rows, eval_rows, split_sources = production_modality_split(args.data, rows, args.modality, args.seed, args.work_type, held_out_packages=args.held_out_package)
    else:
        train_rows, eval_rows = family_split(rows, args.family, args.seed, args.work_type)
        split_sources = {}
    if args.component_packaging:
        from scripts.build_aheng_editing_training import component_packaging_training_rows
        train_rows = component_packaging_training_rows(train_rows)
        eval_rows = component_packaging_training_rows(eval_rows)
    train_rows = decision_task_subset(train_rows, decision_stage=args.decision_stage, production_consumer=args.production_consumer)
    eval_rows = decision_task_subset(eval_rows, decision_stage=args.decision_stage, production_consumer=args.production_consumer)
    if not train_rows and (not eval_rows):
        raise ValueError('REDACTED_108')
    if args.independent_packaging:
        from scripts.build_aheng_editing_training import independent_packaging_training_rows
        train_rows = independent_packaging_training_rows(train_rows)
        eval_rows = independent_packaging_training_rows(eval_rows)
    if (not train_rows or not eval_rows) and (not args.prepare_only):
        raise ValueError('REDACTED_109')
    if args.backend == 'unsloth':
        from unsloth import FastLanguageModel, tile_mlp
    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, Trainer, TrainerCallback, TrainingArguments
    if args.modality == 'image':
        from transformers import AutoModelForImageTextToText, AutoProcessor
    try:
        from scripts.train_aheng_writer_sft import SupervisedChatDataset, collate
    except ImportError:
        from train_aheng_writer_sft import SupervisedChatDataset, collate
    processor = AutoProcessor.from_pretrained(args.base_model, local_files_only=True, **{'max_pixels': args.image_max_pixels} if args.image_max_pixels else {}) if args.modality == 'image' else None
    tokenizer = processor.tokenizer if processor is not None else AutoTokenizer.from_pretrained(args.base_model, local_files_only=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    dataset_type = SupervisedVisualChatDataset if processor is not None else SupervisedChatDataset
    class_weights = {}
    if args.balance_boolean_decisions:
        if processor is None or args.backend != 'transformers':
            raise ValueError('REDACTED_110')
        for row in train_rows:
            task = row['stage_training_task']
            for scope in task['supervised_output_fields']:
                value = decision_scope_value(task['decision_target'], scope)
                if not isinstance(value, bool):
                    raise ValueError('REDACTED_111')
                component = task['boolean_decision_components'][int(scope.rsplit('/', 1)[1])]
                counts = class_weights.setdefault(component, {'true': 0, 'false': 0})
                counts['true' if value else 'false'] += 1
        for counts in class_weights.values():
            counts['positive_weight'] = max(1.0, counts['false'] / max(1, counts['true']))
    kwargs = {'boolean_class_weights': class_weights} if class_weights else {}
    train_data = dataset_type(processor or tokenizer, train_rows, args.max_length, **kwargs)
    eval_data = dataset_type(processor or tokenizer, eval_rows, args.max_length, **kwargs)
    if processor is None:
        for dataset, subset in ((train_data, train_rows), (eval_data, eval_rows)):
            for example, row in zip(dataset.examples, subset):
                fields = row.get('stage_training_task', {}).get('supervised_output_fields')
                ids, labels = decision_answer_tokens(tokenizer, row['messages'][-1]['content'].strip(), fields)
                if example['input_ids'][-len(ids):].tolist() != ids:
                    raise ValueError('REDACTED_112')
                example['labels'][-len(ids):] = torch.tensor(labels, dtype=example['labels'].dtype)
    report = {'decision_loss_normalization': 'unweighted_supervised_token_count' if args.balance_boolean_decisions else 'ordinary_causal_loss', 'balance_boolean_decisions': args.balance_boolean_decisions, 'boolean_class_weights_train_only': class_weights, 'editing_family': args.family, 'stage': 'training_input_preparation' if args.prepare_only else 'semantic_editing_decision_candidate', 'modality': args.modality, 'image_max_pixels': args.image_max_pixels, 'partition_source_sha256': split_sources, 'image_inputs': train_data.examples + eval_data.examples if processor is not None else [], 'selected_work_type': args.work_type, 'fixed_held_out_packages': sorted(set(args.held_out_package) | {r['package_id'] for r in eval_rows if r.get('partition_role') == 'development'}), 'selected_decision_stage': args.decision_stage, 'selected_production_consumer': args.production_consumer, 'independent_packaging': args.independent_packaging, 'component_packaging': args.component_packaging, 'component_sound_binding_contract': (2 if any((row.get('decision_stage') == 'content_package_sound_binding' for row in [*train_rows, *eval_rows])) else 1) if args.component_packaging else None, 'work_type_counts': {split: {kind: sum((kind in work_type_keys(row) for row in subset)) for kind in sorted({key for row in subset for key in work_type_keys(row)})} for split, subset in (('train', train_rows), ('held_out', eval_rows))}, 'work_type_count_unit': 'whole_tasks_containing_type_not_disjoint_samples', 'base_model': str(args.base_model.resolve()), 'data_sha256': hashlib.sha256(raw).hexdigest(), 'answer_end_supervision': True, 'backend': args.backend, 'max_length': args.max_length, 'mlp_tile_rows': args.mlp_tile_rows, 'source_data': str(args.data.resolve()), 'training_sample_ids': sorted({row['sample_id'] for row in train_rows}), 'held_out_sample_ids': sorted({row['sample_id'] for row in eval_rows}), 'split_unit': 'whole_material_package' if args.family == 'goal_directed' else 'complete_reference_work', 'packaging_timing_coverage': {split: packaging_timing_coverage(subset) for split, subset in (('train', train_rows), ('held_out', eval_rows))}, 'learning_scope': 'reference_edit_observation_requires_new_footage_transfer_evaluation' if args.family == 'reference_learning' else 'REDACTED_113', 'train_events': len(train_data), 'held_out_events': len(eval_data), 'training_demonstration_sources': {'published_reference': sum((row.get('status') == 'published_reference_decision' for row in train_rows)), 'accepted_native_field_correction': sum((row.get('status') == 'accepted_native_field_correction' for row in train_rows)), 'accepted_local_render': sum((row.get('status') == 'accepted_rendered_edit' for row in train_rows))}, 'held_out_local_migration_tasks': sum((row.get('status') == 'accepted_rendered_edit' for row in eval_rows)), 'original_sample_ids': {split: sorted({row.get('input_projection', {}).get('parent_sample_id', row['sample_id']) for row in subset}) for split, subset in (('train', train_rows), ('held_out', eval_rows))}, 'production_consumer_counts': {split: {consumer: sum((row.get('stage_training_task', {}).get('production_consumer') == consumer for row in subset)) for consumer in sorted({row.get('stage_training_task', {}).get('production_consumer', '') for row in subset})} for split, subset in (('train', train_rows), ('held_out', eval_rows))}, 'decision_stage_counts': {split: {stage: sum((row.get('decision_stage', 'reference_event') == stage for row in subset)) for stage in sorted({row.get('decision_stage', 'reference_event') for row in subset})} for split, subset in (('train', train_rows), ('held_out', eval_rows))}, 'partial_output_supervision': {split: [{'sample_id': row['sample_id'], 'decision_stage': row['decision_stage'], 'supervised_output_fields': row['stage_training_task']['supervised_output_fields']} for row in subset if row.get('stage_training_task', {}).get('supervised_output_fields')] for split, subset in (('train', train_rows), ('held_out', eval_rows))}, 'max_actual_tokens': max((row['tokens'] if processor is not None else len(row['input_ids']) for row in [*train_data.examples, *eval_data.examples])), 'truncated_examples': 0, 'writer_or_voice_adapters_used': False, 'visual_audio_perception_weights_trained': False, 'production_inference_replaced': False, 'loss_projection': 'full_masked_labels_backend_fused_ce' if args.backend == 'unsloth' else 'supervised_token_logits_with_full_context_and_unchanged_supervision', 'sdpa_kv_mode': 'backend_managed' if args.backend == 'unsloth' else 'expanded_kv' if args.expand_sdpa_kv else 'native_gqa', 'save_steps': args.save_steps, 'initial_loss_scale': args.initial_loss_scale, 'activation_memory_mode': 'unsloth_gradient_checkpointing_and_decoder_nonleaf_saved_tensors_cpu' if args.backend == 'unsloth' and args.offload_activations else 'unsloth_gradient_checkpointing' if args.backend == 'unsloth' else 'nonleaf_saved_tensors_cpu' if args.offload_activations else 'gpu', 'checkpoint_host_memory_mode': ('file_backed_unpinned' if args.checkpoint_storage_directory else 'pageable' if os.environ.get('UNSLOTH_DISABLE_PINNED_MEMORY') == '1' else 'backend_default') if args.backend == 'unsloth' else 'REDACTED_114', 'checkpoint_storage_directory': str(args.checkpoint_storage_directory.resolve()) if args.checkpoint_storage_directory else None, 'ce_loss_target_gb': os.environ.get('UNSLOTH_CE_LOSS_TARGET_GB') if args.backend == 'unsloth' else None, 'limitations': ['image_conditioned_decision_with_frozen_vision_encoder' if processor is not None else 'text_conditioned_semantic_decisions_only', 'audio_waveform_perception_not_trained', 'source_observation_gaps_and_unbound_assets_remain', 'requires_generation_and_rendered_output_evaluation_before_activation']}
    if args.initial_adapter:
        if args.backend != 'transformers' or args.resume_from_checkpoint:
            raise ValueError('REDACTED_115')
        previous = json.loads((args.initial_adapter / 'training-report.json').read_text(encoding='utf-8'))
        for key in ('base_model', 'data_sha256', 'training_sample_ids', 'held_out_sample_ids', 'modality', 'selected_production_consumer'):
            if previous.get(key) != report.get(key):
                raise ValueError('REDACTED_116' + key)
        weights_path = args.initial_adapter / 'adapter_model.safetensors'
        report['initialized_from_adapter'] = {'path': str(args.initial_adapter.resolve()), 'sha256': hashlib.sha256(weights_path.read_bytes()).hexdigest(), 'optimizer_state_reused': False, 'previous_loss_normalization': previous.get('decision_loss_normalization', 'weighted_sum_per_task')}
    if args.resume_from_checkpoint:
        report['resumed_training'] = resume_training_identity(args.resume_from_checkpoint, report)
    print(json.dumps(report, ensure_ascii=False), flush=True)
    if args.prepare_only:
        return
    if not torch.cuda.is_available():
        raise RuntimeError('REDACTED_117')
    if args.output.exists() and any(args.output.iterdir()) and (args.resume_from_checkpoint is None):
        raise ValueError('REDACTED_118')
    with file_backed_checkpoint_storage(args.checkpoint_storage_directory) as checkpoint_storage:
        report['checkpoint_file_storage'] = checkpoint_storage
        if checkpoint_storage is not None:
            print(json.dumps({'checkpoint_file_storage': checkpoint_storage}, ensure_ascii=False), flush=True)
        random.seed(args.seed)
        torch.manual_seed(args.seed)
        torch.cuda.manual_seed_all(args.seed)
        if args.backend == 'unsloth':
            model, tokenizer = FastLanguageModel.from_pretrained(model_name=str(args.base_model), max_seq_length=args.max_length, dtype=torch.float16, load_in_4bit=True, local_files_only=True, trust_remote_code=False, device_map={'': 0}, use_gradient_checkpointing='unsloth')
            model = FastLanguageModel.get_peft_model(model, r=16, lora_alpha=32, lora_dropout=0, bias='none', random_state=args.seed, target_modules=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj'], use_gradient_checkpointing='unsloth')
            FastLanguageModel.for_training(model)
            if args.mlp_tile_rows:
                coverage = tile_mlp(model, rows=args.mlp_tile_rows)
                report['mlp_tiling_coverage'] = {'tiled': coverage.tiled, 'skipped': coverage.skipped}
                if not coverage.tiled:
                    raise ValueError('REDACTED_119')
        else:
            configure_training_sdpa(args.expand_sdpa_kv)
            model_class = AutoModelForImageTextToText if processor is not None else AutoModelForCausalLM
            model = model_class.from_pretrained(args.base_model, local_files_only=True, torch_dtype=torch.float16, quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16), device_map={'': 0}, attn_implementation='sdpa')
            model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
            if args.initial_adapter:
                from peft import PeftModel
                model = PeftModel.from_pretrained(model, args.initial_adapter, local_files_only=True, is_trainable=True)
            else:
                model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, bias='none', task_type='CAUSAL_LM', target_modules='REDACTED_120' if processor is not None else ['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']))
        model.config.use_cache = False
        arguments = TrainingArguments(output_dir=str(args.output), num_train_epochs=args.epochs, learning_rate=0.0001, per_device_train_batch_size=1, per_device_eval_batch_size=1, gradient_accumulation_steps=4, gradient_checkpointing=True, fp16=True, optim='adamw_torch', logging_steps=10, logging_first_step=True, save_steps=args.save_steps, save_total_limit=2, report_to=[], dataloader_num_workers=0, seed=args.seed, prediction_loss_only=True, remove_unused_columns=False)

        class AssistantOnlyLossTrainer(Trainer):

            def training_step(self, model, inputs, num_items_in_batch=None):
                memory_context = decoder_activation_memory_context(model, args.offload_activations) if args.backend == 'unsloth' else activation_memory_context(args.offload_activations)
                with memory_context:
                    return super().training_step(model, inputs, num_items_in_batch)

            def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
                selected = inputs if args.backend == 'unsloth' else assistant_loss_inputs(inputs)
                if 'decision_loss_weights' in selected:
                    weights = selected.pop('decision_loss_weights')[:, 1:]
                    labels = selected.pop('labels')[:, 1:]
                    outputs = model(**selected)
                    logits = outputs.logits[:, :-1, :].float()
                    losses = torch.nn.functional.cross_entropy(logits.reshape(-1, logits.shape[-1]), labels.reshape(-1), ignore_index=-100, reduction='none').reshape_as(labels)
                    valid_weights = weights * labels.ne(-100)
                    loss = (losses * valid_weights).sum() / labels.ne(-100).sum().clamp_min(1)
                    result = (loss, outputs) if return_outputs else loss
                else:
                    result = super().compute_loss(model, selected, return_outputs=return_outputs, num_items_in_batch=num_items_in_batch)
                if args.checkpoint_storage_directory and model.training:
                    torch.cuda.empty_cache()
                return result
        report['optimizer_updates_this_run'] = {'applied': 0, 'skipped': 0}

        class EditingCheckpointCallback(TrainerCallback):

            def on_step_end(self, args, state, control, **kwargs):
                skipped = trainer.accelerator.optimizer_step_was_skipped
                report['optimizer_updates_this_run']['skipped' if skipped else 'applied'] += 1
                if trainer.accelerator.scaler is not None:
                    report['current_loss_scale'] = trainer.accelerator.scaler.get_scale()
                if state.global_step == 1:
                    control.should_save = True
                return control

            def on_save(self, args, state, control, **kwargs):
                checkpoint = Path(args.output_dir) / f'REDACTED_121{state.global_step}'
                metadata = checkpoint_training_report(report, state.global_step)
                (checkpoint / 'training-report.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
                print(json.dumps({'saved_editing_candidate': str(checkpoint), 'trainer_global_step': state.global_step, 'optimizer_updates_this_run': report['optimizer_updates_this_run'], 'training_completed': False}), flush=True)
                return control
        trainer = AssistantOnlyLossTrainer(model=model, args=arguments, train_dataset=train_data, eval_dataset=eval_data, callbacks=[EditingCheckpointCallback()], data_collator=collate_visual_decisions if processor is not None else lambda values: collate(values, tokenizer.pad_token_id))
        if args.initial_loss_scale is not None:
            if trainer.accelerator.scaler is None:
                raise ValueError('REDACTED_122')
            trainer.accelerator.scaler = torch.amp.GradScaler('cuda', init_scale=args.initial_loss_scale)
        trained = trainer.train(resume_from_checkpoint=str(args.resume_from_checkpoint) if args.resume_from_checkpoint else None)
        if not report['optimizer_updates_this_run']['applied']:
            raise ValueError('REDACTED_123')
        report['train_metrics'] = trained.metrics
        report['held_out_metrics'] = trainer.evaluate()
        report['optimizer_steps'] = trainer.state.global_step
        report['training_completed'] = True
        trainer.save_model(str(args.output))
        tokenizer.save_pretrained(args.output)
        if processor is not None:
            processor.save_pretrained(args.output)
        report['adapter_path'] = str(args.output.resolve())
        (args.output / 'training-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(report, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
