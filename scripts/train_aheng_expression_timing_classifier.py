from pathlib import Path
import argparse, json, hashlib, sys
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.aheng_expression_timing_classifier import ContextEncoder, predict, FEATURE_VERSION, opportunity_prompt, contextual_features

def counts(y, p):
    y = np.asarray(y, dtype=bool)
    p = np.asarray(p, dtype=bool)
    return {'true_positive': int((y & p).sum()), 'false_positive': int((~y & p).sum()), 'false_negative': int((y & ~p).sum()), 'true_negative': int((~y & ~p).sum())}

def source_duration_ms(row):
    original = row['complete_reference']
    if isinstance(original.get('duration_seconds'), (int, float)):
        return round(original['duration_seconds'] * 1000)
    if isinstance(original.get('duration_us'), (int, float)):
        return round(original['duration_us'] / 1000)
    raise ValueError('REDACTED_10481')

def fit_head(features, labels, c):
    import torch
    torch.set_num_threads(1)
    mean = features.mean(axis=0)
    scale = features.std(axis=0)
    scale[scale < 1e-08] = 1
    x = torch.tensor((features - mean) / scale, dtype=torch.float64)
    y = torch.tensor(labels, dtype=torch.float64)
    w = torch.zeros(x.shape[1], dtype=torch.float64, requires_grad=True)
    b = torch.zeros((), dtype=torch.float64, requires_grad=True)
    count = np.bincount(labels, minlength=2)
    assert (count > 0).all()
    weights = torch.tensor([len(labels) / (2 * count[int(v)]) for v in labels], dtype=torch.float64)
    optimizer = torch.optim.LBFGS([w, b], max_iter=150, tolerance_grad=1e-08, line_search_fn='strong_wolfe')

    def closure():
        optimizer.zero_grad()
        loss = (torch.nn.functional.binary_cross_entropy_with_logits(x @ w + b, y, reduction='none') * weights).mean() + w.square().sum() / (2 * c * len(labels))
        loss.backward()
        return loss
    optimizer.step(closure)
    return {'mean': mean.tolist(), 'scale': scale.tolist(), 'coef': w.detach().numpy().tolist(), 'intercept': float(b.detach())}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('REDACTED_5866', type=Path, required=True)
    parser.add_argument('REDACTED_5855', type=Path, required=True)
    parser.add_argument('REDACTED_820', type=Path, required=True)
    parser.add_argument('REDACTED_10482', type=Path, required=True)
    parser.add_argument('REDACTED_10483', action='append', required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if (args.output / 'classifier.json').exists():
        raise ValueError('REDACTED_10484')
    rows = [json.loads(l) for l in args.data.read_text(encoding='utf-8').splitlines()]
    for row in rows:
        assert source_duration_ms(row) > 0
    encoder = ContextEncoder(args.base_model)
    features = []
    labels = []
    groups = []
    records = []
    for row in rows:
        task = row['stage_training_task']
        context = json.loads(task['original_prompt'])
        start, end = row['source_context_range_ms']
        duration = source_duration_ms(row)
        context['context_position'] = {'start_ms': start, 'end_ms': end, 'complete_duration_ms': duration}
        positive = bool(task['timing_supervision']['event_selection_targets'])
        if not positive and row.get('positive_only_graphic_scope'):
            continue
        if not positive and (not task['timing_supervision'].get('reviewed_empty_windows')):
            raise ValueError('REDACTED_10485')
        x, tokens, key = encoder.encode(context, args.feature_cache)
        features.append(contextual_features(x, context))
        labels.append(int(positive))
        groups.append(row['reference_id'])
        record = {'sample_id': row['sample_id'], 'reference_id': row['reference_id'], 'label': int(positive), 'feature_input_sha256': key, 'actual_tokens': tokens, 'source_context_range_ms': row['source_context_range_ms'], 'held_out': row['reference_id'] in args.held_out_reference}
        records.append(record)
        print(json.dumps({'encoded': row['sample_id'], 'held_out': record['held_out'], 'tokens': tokens}), flush=True)
    x = np.asarray(features)
    y = np.asarray(labels)
    groups = np.asarray(groups)
    held = np.array([g in args.held_out_reference for g in groups])
    train = ~held
    assert held.any() and train.any() and (set(y[train]) == {0, 1}) and (set(y[held]) == {0, 1})
    trials = []
    for c in (0.001, 0.01, 0.1, 1.0):
        prediction = np.empty(len(y[train]), dtype=int)
        for group in sorted(set(groups[train])):
            fitting = groups[train] != group
            checking = ~fitting
            fitted = fit_head(x[train][fitting], y[train][fitting], c)
            prediction[checking] = predict(x[train][checking], fitted) >= 0.5
        score = counts(y[train], prediction)
        f1 = 2 * score['true_positive'] / max(1, 2 * score['true_positive'] + score['false_positive'] + score['false_negative'])
        trials.append({'C': c, 'counts': score, 'f1': f1})
    chosen = max(trials, key=lambda r: (r['f1'], -r['counts']['false_positive'], -r['C']))
    fitted = fit_head(x[train], y[train], chosen['C'])
    head = {'backend': 'context_window_classifier', 'feature_version': FEATURE_VERSION, 'base_model': str(args.base_model.resolve()), 'base_identity': encoder.identity, **fitted, 'threshold': 0.5, 'C': chosen['C'], 'scope': 'visual_accent_opportunity_before_component_selection', 'fine_landing_chosen_downstream': True}
    probabilities = predict(x, head)
    decisions = probabilities >= 0.5
    for r, prob, decision in zip(records, probabilities, decisions):
        r.update(probability=float(prob), accent_opportunity=bool(decision))
    report = {'backend': head['backend'], 'training_completed': True, 'data_sha256': hashlib.sha256(args.data.read_bytes()).hexdigest(), 'source_data': str(args.data.resolve()), 'base_model': head['base_model'], 'base_identity': head['base_identity'], 'learning_scope': head['scope'], 'production_consumer': 'scripts.aheng_expression_timing.author_native_timing_plan', 'trainable_weights': 'binary_logistic_head_and_training_only_feature_scaler', 'contextual_encoder_weights_frozen': True, 'input_modality': 'factual_speech_and_visual_observer_context', 'reference_output_images_consumed': False, 'actual_story_position_features': ['start_fraction', 'center_fraction', 'duration_fraction', 'remaining_fraction'], 'autoregressive_answer_history_consumed': False, 'actual_listening': False, 'truncated_examples': 0, 'REDACTED_3494': records, 'whole_reference_held_out': args.held_out_reference, 'training_only_group_cross_validation': trials, 'REDACTED_10486': chosen['C'], 'train_counts': counts(y[train], decisions[train]), 'held_out_counts': counts(y[held], decisions[held]), 'trained_component_selection': False, 'trained_independent_sound_timing': False, 'production_loaded': False, 'actual_render_verified': False}
    for name, data in [('classifier.json', head), ('training-report.json', report)]:
        (args.output / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('training_completed', 'train_counts', 'held_out_counts', 'REDACTED_10486')}, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
