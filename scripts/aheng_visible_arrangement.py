from __future__ import annotations
import copy
import json
import math
import os
import time
from collections import Counter
from fractions import Fraction

class ArrangementUnresolved(ValueError):
    pass

class ArrangementInfeasible(ValueError):

    def __init__(self, certificate):
        self.certificate = certificate
        core = certificate.get('constraint_core', [])
        summary = {k: v for k, v in certificate.items() if k not in {'constraint_core', 'conflicting_lower_instances'}}
        summary.update(constraint_core_count=len(core), complete_details_in_certificate=True, constraint_kinds=sorted({row.get('kind', 'unknown') for row in core}))
        self.diagnostic = summary
        super().__init__('REDACTED_6047' + json.dumps(summary, ensure_ascii=False))

def _repetition_repair_certificate(slot, report, *, artifact=None, binding=False):
    visible = int(report.get('visible_duration_us') or 0)
    repeated = int(report.get('repeated_duration_us') or 0)
    deficit = repeated
    if visible <= 0 or deficit <= 0:
        return None
    try:
        from .aheng_visual_repetition import merged_ranges
    except ImportError:
        from aheng_visual_repetition import merged_ranges

    def covered_duration(rows):
        return sum((b - a for a, b in merged_ranges((pair for row in rows for pair in row['repeated_timeline_ranges_us']))))
    timeline_anchors = {str(row.get('anchor_id')): row for row in (artifact or {}).get('semantic_time_anchors', []) if row.get('anchor_id')}
    eligible = []
    for use in report.get('repeated_uses') or []:
        owned = sorted({str(value) for value in use.get('semantic_anchor_ids') or [] if str(value)})
        candidate = str(use.get('visual_candidate_id') or '')
        duration = int(use.get('repeated_duration_us') or 0)
        if not candidate or duration <= 0:
            continue
        repeated_ranges = [tuple(map(int, pair)) for pair in use.get('repeated_timeline_ranges_us') or []]
        anchor_rows = [timeline_anchors[aid] for aid in owned if aid in timeline_anchors]
        if not anchor_rows:
            anchor_rows = [row for row in timeline_anchors.values() if str(row.get('voice_mode') or '') != 'original' and any((max(int(row['timeline_start_us']), left) < min(int(row['timeline_end_us']), right) for left, right in repeated_ranges))]
        for anchor in anchor_rows:
            aid = str(anchor['anchor_id'])
            intersections = []
            for left, right in repeated_ranges:
                start = max(int(anchor['timeline_start_us']), left)
                end = min(int(anchor['timeline_end_us']), right)
                if start < end:
                    intersections.append((start, end))
            contribution = sum((right - left for left, right in intersections))
            if contribution <= 0:
                continue
            eligible.append({'kind': 'repeated_visible_time_budget', 'constraint_id': f"REDACTED_6048{slot}-{int(use.get('visual_index') or 0)}-{aid}", 'slot': str(slot), 'anchor_ids': [aid], 'candidate_ids': [candidate], 'source_id': str(use.get('source_id') or ''), 'visual_span_id': use.get('visual_span_id'), 'timeline_range_us': [int(anchor['timeline_start_us']), int(anchor['timeline_end_us'])], 'repeated_timeline_ranges_us': intersections, 'repeated_duration_us': contribution, 'anchor_ownership': 'selected_visible_use' if aid in owned else 'tts_timeline_overlap'})
    chosen = []
    total = 0
    for row in sorted(eligible, key=lambda value: (-value['repeated_duration_us'], value['timeline_range_us'][0], value['constraint_id'])):
        chosen.append(row)
        total = covered_duration(chosen)
        if total >= deficit:
            break
    if total < deficit:
        return None
    changed = True
    while changed:
        changed = False
        for row in list(reversed(chosen)):
            remaining = [member for member in chosen if member is not row]
            if covered_duration(remaining) >= deficit:
                chosen.remove(row)
                total = covered_duration(chosen)
                changed = True
    anchors = sorted({anchor for row in chosen for anchor in row['anchor_ids']})
    return {'failure_kind': 'bound_arrangement_infeasible' if binding else 'fixed_selection_arrangement_infeasible', 'resume_from': 'execution', 'current_selection_infeasible_proven': True, 'material_set_infeasible_proven': False, 'proof': 'final_visible_repetition_budget', 'constraint_core': chosen, 'core_scope': 'inclusion_minimal_repeated_visible_uses', 'core_minimization_complete': True, 'affected_anchors': {str(slot): anchors}, 'conflict_owner': 'current_binding' if binding else 'current_selection', 'next_action': 'rebind_local_visual_candidates' if binding else 'repair_local_visual_selection', 'binding_infeasible_proven': bool(binding), 'repetition_report': {key: copy.deepcopy(report.get(key)) for key in ('method', 'visible_duration_us', 'repeated_duration_us', 'repeated_ratio', 'maximum_ratio', 'repeated_timeline_ranges_us')}}

def _repetition_report_from_exposures(exposures, values):
    try:
        from scripts.aheng_visual_repetition import repetition_report
    except ImportError:
        from aheng_visual_repetition import repetition_report
    spans = []
    for index, row in enumerate(exposures):
        source_start = int(values[row['source_start']])
        source_end = int(values[row['source_end']])
        timeline_start = int(values[row['timeline_start']])
        timeline_end = int(values[row['timeline_end']])
        if source_end <= source_start or timeline_end <= timeline_start:
            continue
        spans.append({'source_id': row['source_id'], 'source_start_us': source_start, 'source_end_us': source_end, 'timeline_start_us': timeline_start, 'timeline_end_us': timeline_end, 'role': row.get('role', 'proof'), 'visual_span_id': row.get('visual_span_id') or f'REDACTED_6049{index}', 'visual_candidate_id': row.get('visual_candidate_id'), 'semantic_anchor_ids': copy.deepcopy(row.get('semantic_anchor_ids', []))})
    return repetition_report({'visual_program': {'spans': spans}})

def _assert_fixed_source_prefix_pair(left, right, *, binding, constraint_id):
    if left['source_id'] != right['source_id'] or left['slot'] != right['slot']:
        return
    if any((r['run'].get('source_start_flexible') for r in (left, right))):
        return
    fixed_starts = [r['run'].get('selected_source_start_us') for r in (left, right)]
    if any((start is None for start in fixed_starts)):
        return
    try:
        from .aheng_program_model import BROLL_PLAYBACK_RATE_MIN, BROLL_PLAYBACK_RATE_MAX
    except ImportError:
        from aheng_program_model import BROLL_PLAYBACK_RATE_MIN, BROLL_PLAYBACK_RATE_MAX
    mandatory = []
    for r, start in zip((left, right), fixed_starts):
        visible = int(r['run']['minimum_visible_us'])
        source = math.ceil(visible * BROLL_PLAYBACK_RATE_MIN) if r.get('variable_rate') else visible
        mandatory.append({'slot': r['slot'], 'anchor_ids': r['run']['anchor_ids'], 'candidate_id': r['run']['candidate'], 'source_start_us': start, 'source_end_us': start + source, 'minimum_source_us': source, 'minimum_visible_us': visible})
    if max((r['source_start_us'] for r in mandatory)) >= min((r['source_end_us'] for r in mandatory)):
        return
    affected = {}
    for r in mandatory:
        affected.setdefault(r['slot'], set()).update(r['anchor_ids'])
    origin = {'kind': 'proof_source_exclusion', 'constraint_id': constraint_id, 'slots': [left['slot'], right['slot']], 'source_id': left['source_id'], 'owners': [{'slot': r['slot'], 'anchor_ids': r['run']['anchor_ids'], 'candidate_ids': [r['run']['candidate']]} for r in (left, right)], 'mandatory_source_ranges': mandatory}
    raise ArrangementInfeasible({'failure_kind': 'bound_arrangement_infeasible' if binding else 'fixed_selection_arrangement_infeasible', 'resume_from': 'execution', 'current_selection_infeasible_proven': True, 'material_set_infeasible_proven': False, 'proof': 'mandatory_fixed_source_prefix_overlap', 'constraint_core': [origin], 'core_scope': 'mandatory_source_pair', 'core_minimization_complete': True, 'affected_anchors': {s: sorted(ids) for s, ids in affected.items()}, 'conflict_owner': 'current_binding' if binding else 'current_selection', 'next_action': 'rebind_local_visual_candidates' if binding else 'repair_local_visual_selection', 'binding_infeasible_proven': binding})

def fixed_binding_source_prefixes(slots, artifacts, decisions, binding_options):
    try:
        from . import aheng_visual_options as vo
    except ImportError:
        import aheng_visual_options as vo
    fixed = []
    for slot in slots:
        anchors = {a['anchor_id']: a for a in artifacts[slot]['semantic_time_anchors']}
        for aid, decision in decisions.get(slot, {}).items():
            minimum = vo.visible_shot_duration_contract()['hard_min_us']
            for shot in decision.get('selected_shots', []):
                option = binding_options[shot['visual_option_id']]
                if shot.get('source_start_us') is None or option['source_slice_basis'].startswith('REDACTED_2773'):
                    continue
                row = {'slot': slot, 'source_id': str(option['source_id']).replace('\\', '/').casefold(), 'run': {'anchor_ids': [aid], 'candidate': option['visual_candidate_id'], 'selected_source_start_us': shot['source_start_us'], 'minimum_visible_us': minimum}}
                fixed.append(row)
    return fixed

def assert_fixed_binding_sources(slots, artifacts, decisions, binding_options):
    fixed = fixed_binding_source_prefixes(slots, artifacts, decisions, binding_options)
    for index, row in enumerate(fixed):
        for prior in fixed[:index]:
            _assert_fixed_source_prefix_pair(prior, row, binding=True, constraint_id='mandatory_fixed_source_prefix_overlap')

class _Problem:

    def __init__(self):
        self.lower, self.upper, self.cost, self.rows = ([], [], [], [])
        self.scope, self.tags = ('physical', [])
        self.disjunctions = []
        self.variable_tags, self.disjunction_tags = ([], [])
        self.origins = {'physical': {'kind': 'physical_definition'}}
        self.extrema = []
        self.interval_groups = []
        self.hints = {}
        self.hint_completion_info = {'missing': len(self.lower), 'missing_kinds': [], 'violated_kinds': [], 'violated_rows': [], 'out_of_bounds': 0, 'out_of_bounds_details': [], 'status': 'no_hint'}
        self.time_fit_costs = set()
        self.value_expressions, self.source_maps, self.conditionals, self.chains = ([], [], [], [])
        self.quotient_parities = []
        self.native_definition_rows = set()
        self.native_definition_disjunctions = set()
        self.partial_hint_values = {}

    def context(self, kind, **origin):
        self.scope = f'REDACTED_6050{len(self.origins):04d}'
        self.origins[self.scope] = {'kind': kind, **copy.deepcopy(origin)}
        return self.scope

    def either(self, choices):
        self.disjunctions.append(choices)
        self.disjunction_tags.append(self.scope)

    def var(self, lo, hi, cost=0):
        index = len(self.lower)
        self.lower.append(int(lo))
        self.upper.append(int(hi))
        self.cost.append(float(cost))
        self.variable_tags.append(self.scope)
        return index

    def row(self, terms, lo=float('REDACTED_5363'), hi=float('inf')):
        self.rows.append((terms, lo, hi))
        self.tags.append(self.scope)

    def linear_value(self, terms, lo, hi, constant=0):
        out = self.var(lo, hi)
        self.row({out: 1, **{i: -v for i, v in terms.items()}}, constant, constant)
        self.value_expressions.append((out, dict(terms), constant))
        return out

    def _mark_native_definition(self, row_start, disjunction_start):
        self.native_definition_rows.update(range(row_start, len(self.rows)))
        self.native_definition_disjunctions.update(range(disjunction_start, len(self.disjunctions)))

    def extremum(self, kind, *inputs):
        inputs = list(dict.fromkeys(inputs))
        if len(inputs) == 1:
            return inputs[0]
        function = min if kind == 'min' else max
        out = self.var(function((self.lower[i] for i in inputs)), function((self.upper[i] for i in inputs)))
        row_start, disjunction_start = (len(self.rows), len(self.disjunctions))
        for i in inputs:
            self.row({out: 1, i: -1}, **{'hi': 0} if kind == 'min' else {'lo': 0})
        self.either([({out: 1, i: -1}, 0, 0) for i in inputs])
        self.extrema.append((kind, out, [(True, i) for i in inputs]))
        self._mark_native_definition(row_start, disjunction_start)
        return out

    def conditional_value(self, condition, yes, no):
        if yes == no:
            return yes
        out = self.var(min(self.lower[yes], self.lower[no]), max(self.upper[yes], self.upper[no]))
        big = max(1, self.upper[out] - self.lower[out])
        self.row({out: 1, yes: -1, condition: big}, hi=big)
        self.row({out: 1, yes: -1, condition: -big}, lo=-big)
        self.row({out: 1, no: -1, condition: -big}, hi=0)
        self.row({out: 1, no: -1, condition: big}, lo=0)
        return out

    def repeated_visible_time(self, exposures, duration):
        by_source = {}
        for row in exposures:
            by_source.setdefault(row['source_id'], []).append(row)

        def difference(left, right):
            return {} if left == right else {left: 1, right: -1}
        for rows in by_source.values():
            for index, left in enumerate(rows):
                for right in rows[index + 1:]:
                    if self.upper[left['source_end']] <= self.lower[right['source_start']] or self.upper[right['source_end']] <= self.lower[left['source_start']]:
                        continue
                    self.either([(difference(left['source_end'], left['source_start']), float('REDACTED_5363'), 0), (difference(right['source_end'], right['source_start']), float('REDACTED_5363'), 0), (difference(left['source_end'], right['source_start']), float('REDACTED_5363'), 0), (difference(right['source_end'], left['source_start']), float('REDACTED_5363'), 0)])

    def _valid(self, values):
        return all((a <= x <= b for a, x, b in zip(self.lower, values, self.upper))) and all((lo <= sum((values[i] * v for i, v in terms.items())) <= hi for terms, lo, hi in self.rows)) and all((any((lo <= sum((values[i] * v for i, v in terms.items())) <= hi for terms, lo, hi in choices)) for choices in self.disjunctions))

    def _complete_hint(self):
        if not self.hints:
            return None
        from fractions import Fraction
        values = {i: lo for i, (lo, hi) in enumerate(zip(self.lower, self.upper)) if lo == hi}
        values.update(self.hints)
        previous_count = -1
        while len(values) != previous_count:
            previous_count = len(values)
            for out, terms, constant in self.value_expressions:
                if out not in values and all((i in values for i in terms)):
                    values[out] = constant + sum((values[i] * coefficient for i, coefficient in terms.items()))
            for kind, out, inputs in self.extrema:
                if out not in values and all((not variable or item in values for variable, item in inputs)):
                    values[out] = (min if kind == 'min' else max)((values[item] if variable else item for variable, item in inputs))
            for out, timeline, left, source_left, numerator, denominator in self.source_maps:
                if out not in values and timeline in values:
                    values[out] = source_left + round(Fraction((values[timeline] - left) * numerator, denominator))
            for half, parity, offset in self.quotient_parities:
                if offset in values:
                    values[half], values[parity] = divmod(values[offset], 2)
            for out, condition, yes, no in self.conditionals:
                if out not in values and condition in values:
                    chosen = yes if values[condition] else no
                    if chosen in values:
                        values[out] = values[chosen]
            for terms, lo, hi in self.rows:
                unknown = [i for i in terms if i not in values]
                if len(unknown) != 1:
                    continue
                index = unknown[0]
                coefficient = terms[index]
                if not coefficient:
                    continue
                known = sum((values[i] * v for i, v in terms.items() if i != index))
                left, right = (self.lower[index], self.upper[index])
                if coefficient > 0:
                    if math.isfinite(lo):
                        left = max(left, math.ceil(Fraction(int(lo - known), coefficient)))
                    if math.isfinite(hi):
                        right = min(right, math.floor(Fraction(int(hi - known), coefficient)))
                else:
                    if math.isfinite(hi):
                        left = max(left, math.ceil(Fraction(int(hi - known), coefficient)))
                    if math.isfinite(lo):
                        right = min(right, math.floor(Fraction(int(lo - known), coefficient)))
                if left == right:
                    values[index] = left
            for nodes in self.chains:
                required = [node[field] for node in nodes for field in ('timeline_start', 'timeline_end', 'source_start', 'source_end')]
                if not all((index in values for index in required)):
                    continue
                ordered = sorted(nodes, key=lambda node: values[node['timeline_start']])
                for current in ordered:
                    start = values[current['timeline_start']]
                    earliest = start
                    for prior in ordered:
                        if prior is current or prior['role'] != current['role'] or (not prior.get('composition_unknown') and (not current.get('composition_unknown')) and (prior['clip_settings'] != current['clip_settings'])) or (values[prior['timeline_end']] != start) or (values[prior['timeline_end']] <= values[prior['timeline_start']]) or (values[current['timeline_end']] <= start):
                            continue
                        same_instance = current['role'] == 'speaker_anchor' and current.get('playback_instance_id') and (current.get('playback_instance_id') == prior.get('playback_instance_id'))
                        if same_instance or (prior['source_id'] == current['source_id'] and abs(values[current['source_start']] - values[prior['source_end']]) <= 1):
                            earliest = min(earliest, values.get(prior['chain_start'], values[prior['timeline_start']]))
                    values[current['chain_start']] = earliest
        missing = [i for i in range(len(self.lower)) if i not in values]
        failures = [self.origins.get(self.tags[n], {}).get('kind') for n, (terms, lo, hi) in enumerate(self.rows) if all((i in values for i in terms)) and (not lo <= sum((values[i] * v for i, v in terms.items())) <= hi)]
        violated_rows = [{'kind': self.origins.get(self.tags[n], {}).get('kind'), 'origin': self.origins.get(self.tags[n], {}), 'value': sum((values[i] * v for i, v in terms.items())), 'lower': lo, 'upper': hi} for n, (terms, lo, hi) in enumerate(self.rows) if all((i in values for i in terms)) and (not lo <= sum((values[i] * v for i, v in terms.items())) <= hi)]
        out_of_bounds = [{'variable': i, 'kind': self.origins.get(self.variable_tags[i], {}).get('kind'), 'origin': self.origins.get(self.variable_tags[i], {}), 'value': value, 'lower': self.lower[i], 'upper': self.upper[i]} for i, value in values.items() if not self.lower[i] <= value <= self.upper[i]]
        self.hint_completion_info = {'missing': len(missing), 'missing_kinds': sorted({self.origins.get(self.variable_tags[i], {}).get('kind', '') for i in missing}), 'violated_kinds': sorted(set(failures)), 'violated_rows': violated_rows[:20], 'out_of_bounds': len(out_of_bounds), 'out_of_bounds_details': out_of_bounds[:20]}
        self.partial_hint_values = copy.deepcopy(values)
        if missing:
            return None
        result = [values[i] for i in range(len(self.lower))]
        return result if all((isinstance(value, int) for value in result)) and self._valid(result) else None

    def solve(self, *, binding=False, deadline=None, explain=True):
        from ortools.sat.python import cp_model
        default_budget = 180.0 if not self.hints else 45.0
        deadline = deadline if deadline is not None else time.monotonic() + default_budget
        if self.time_fit_costs:
            cap_seconds = 180.0 if not self.hints else 45.0
            deadline = min(deadline, time.monotonic() + cap_seconds)
        prepared = self._complete_hint() if binding else None
        auxiliary_only_completion = bool(binding and prepared is None and self.partial_hint_values and (set(self.hint_completion_info.get('missing_kinds', ())) <= {'repeated_visible_time_budget', 'source_mapping'}) and self.hint_completion_info.get('missing_kinds') and (not self.hint_completion_info.get('violated_kinds')) and (not self.hint_completion_info.get('out_of_bounds')))
        if auxiliary_only_completion:
            self.hint_completion_info['completion_mode'] = 'fixed_physical_hint_auxiliary_solve'
        if binding and (not self.hints):
            self.hint_completion_info.update(missing=len(self.lower), missing_kinds=sorted({self.origins.get(tag, {}).get('kind', '') for tag in self.variable_tags}))
        if prepared is not None:
            return prepared
        all_tags = set(self.variable_tags) | set(self.tags) | set(self.disjunction_tags)
        fit_bound = sum((self.upper[i] for i in self.time_fit_costs)) + 1
        objective_costs = [int(cost) * (1 if i in self.time_fit_costs else fit_bound) for i, cost in enumerate(self.cost)]

        def build(tagged=False):
            model = cp_model.CpModel()
            variables = [model.new_int_var(min(a, b), max(a, b), f'x{i}') for i, (a, b) in enumerate(zip(self.lower, self.upper))]
            labels = {tag: model.new_bool_var(tag) for tag in sorted(all_tags)} if tagged else {}

            def linear(terms, lo, hi, tag, extra=()):
                expr = sum((variables[i] * int(v) for i, v in terms.items()))
                guards = [*extra, *([labels[tag]] if tagged else [])]
                for constraint in ([model.add(expr >= int(lo))] if math.isfinite(lo) else []) + ([model.add(expr <= int(hi))] if math.isfinite(hi) else []):
                    if guards:
                        constraint.only_enforce_if(guards)
            for i, (a, b) in enumerate(zip(self.lower, self.upper)):
                if a > b:
                    linear({i: 1}, a, b, self.variable_tags[i])
            for n, ((terms, lo, hi), tag) in enumerate(zip(self.rows, self.tags)):
                if tagged or n not in self.native_definition_rows:
                    linear(terms, lo, hi, tag)
            for n, (choices, tag) in enumerate(zip(self.disjunctions, self.disjunction_tags)):
                if not tagged and n in self.native_definition_disjunctions:
                    continue
                alternatives = []
                for j, (terms, lo, hi) in enumerate(choices):
                    enabled = model.new_bool_var(f'or_{n}_{j}')
                    alternatives.append(enabled)
                    linear(terms, lo, hi, tag, (enabled,))
                    if prepared is not None:
                        activity = sum((prepared[i] * v for i, v in terms.items()))
                        model.add_hint(enabled, int(lo <= activity <= hi))
                constraint = model.add_bool_or(alternatives)
                if tagged:
                    constraint.only_enforce_if(labels[tag])
            if not tagged:
                for kind, out, inputs in self.extrema:
                    expressions = [variables[v] if is_variable else v for is_variable, v in inputs]
                    (model.add_max_equality if kind == 'max' else model.add_min_equality)(variables[out], expressions)
                for kind, intervals in self.interval_groups:
                    native = []
                    for n, (start, end, source) in enumerate(intervals):
                        length = model.new_int_var(0, max(0, self.upper[end] - self.lower[start]), f'd_{kind}_{start}_{n}')
                        model.add(length == variables[end] - variables[start])
                        if prepared is not None:
                            model.add_hint(length, prepared[end] - prepared[start])
                        if kind == 'timeline':
                            native.append(model.new_interval_var(variables[start], length, variables[end], f't_{start}_{n}'))
                        else:
                            finish = model.new_int_var(self.lower[source], self.upper[source] + self.upper[end] - self.lower[start], f'se_{source}_{n}')
                            model.add(finish == variables[source] + length)
                            if prepared is not None:
                                model.add_hint(finish, prepared[source] + prepared[end] - prepared[start])
                            native.append(model.new_interval_var(variables[source], length, finish, f's_{source}_{n}'))
                    model.add_no_overlap(native)
            for index, value in self.hints.items():
                if self.lower[index] <= value <= self.upper[index]:
                    model.add_hint(variables[index], value)
            if auxiliary_only_completion:
                for index, value in self.partial_hint_values.items():
                    model.add(variables[index] == int(value))
            if tagged:
                model.add_assumptions(list(labels.values()))
            if any(self.cost) and (not binding):
                model.minimize(sum((cost * variables[i] for i, cost in enumerate(objective_costs) if cost)))
            return (model, variables, labels)

        def run(model, budget=None):
            engine = cp_model.CpSolver()
            remaining = deadline - time.monotonic()
            engine.parameters.max_time_in_seconds = max(0.001, min(remaining, budget or remaining))
            engine.parameters.num_search_workers = min(8, max(1, os.cpu_count() or 1))
            engine.parameters.stop_after_first_solution = binding
            return (engine, engine.solve(model))
        exact, variables, labels = build(tagged=explain and (not auxiliary_only_completion))
        engine, status = run(exact)
        if status in (cp_model.FEASIBLE, cp_model.OPTIMAL):
            values = [engine.value(x) for x in variables]
            if not self._valid(values):
                raise ArrangementUnresolved('REDACTED_6051')
            if prepared is not None and sum((c * v for c, v in zip(objective_costs, values))) > sum((c * v for c, v in zip(objective_costs, prepared))):
                return prepared
            return values
        if prepared is not None and status == cp_model.UNKNOWN:
            return prepared
        if prepared is not None:
            raise ArrangementUnresolved('REDACTED_6052' + engine.status_name(status))
        if status != cp_model.INFEASIBLE:
            raise ArrangementUnresolved('REDACTED_6053' + engine.status_name(status) + 'REDACTED_6054' + json.dumps(self.hint_completion_info, ensure_ascii=False, sort_keys=True, separators=(',', ':')))
        core = set(all_tags)
        if labels:
            by_index = {value.index: tag for tag, value in labels.items()}
            core = {by_index[i] for i in engine.sufficient_assumptions_for_infeasibility()}
            referenced = {i for (terms, _lo, _hi), tag in zip(self.rows, self.tags) if tag in core for i in terms}
            referenced.update((i for choices, tag in zip(self.disjunctions, self.disjunction_tags) if tag in core for terms, _lo, _hi in choices for i in terms))
            core.update((self.variable_tags[i] for i in referenced))
            if not core:
                core = set(all_tags)
        grouped = {tag: {**self.origins.get(tag, {'kind': tag}), 'constraint_id': tag, 'variable_bounds': [], 'linear_constraints': [], 'disjunctions': []} for tag in sorted(core)}
        for i, tag in enumerate(self.variable_tags):
            if tag in grouped:
                grouped[tag]['variable_bounds'].append({'variable': f'x{i}', 'lower': self.lower[i], 'upper': self.upper[i]})
        for (terms, lo, hi), tag in zip(self.rows, self.tags):
            if tag in grouped:
                grouped[tag]['linear_constraints'].append({'terms': {f'x{i}': v for i, v in terms.items()}, 'lower': lo if math.isfinite(lo) else None, 'upper': hi if math.isfinite(hi) else None})
        for choices, tag in zip(self.disjunctions, self.disjunction_tags):
            if tag in grouped:
                grouped[tag]['disjunctions'].append([{'terms': {f'x{i}': v for i, v in terms.items()}, 'lower': lo if math.isfinite(lo) else None, 'upper': hi if math.isfinite(hi) else None} for terms, lo, hi in choices])
        core_rows = list(grouped.values())
        raise ArrangementInfeasible({'failure_kind': 'bound_arrangement_infeasible' if binding else 'fixed_selection_arrangement_infeasible', 'resume_from': 'execution', 'current_selection_infeasible_proven': True, 'material_set_infeasible_proven': False, 'proof': 'exact_bounded_integer_constraints_unsat', 'source_exclusion_core': [tag for tag in sorted(core) if self.origins.get(tag, {}).get('kind') == 'source_exclusion'], 'constraint_core': core_rows, 'core_scope': 'complete_constraint_groups_minimality_unknown', 'core_minimization_complete': False, 'conflict_owner': 'current_binding' if binding else 'current_selection', 'next_action': 'rebind_local_visual_candidates' if binding else 'repair_local_visual_selection', 'binding_infeasible_proven': binding})

    def sorted_variables(self, variables):
        ordered = []
        for variable in variables:
            ordered.append(variable)
            for i in range(len(ordered) - 1, 0, -1):
                a, b = ordered[i - 1:i + 1]
                if a == b:
                    continue
                lo = self.var(min(self.lower[a], self.lower[b]), min(self.upper[a], self.upper[b]))
                hi = self.var(max(self.lower[a], self.lower[b]), max(self.upper[a], self.upper[b]))
                row_start, disjunction_start = (len(self.rows), len(self.disjunctions))
                self.row({lo: 1, a: -1}, hi=0)
                self.row({lo: 1, b: -1}, hi=0)
                self.row({lo: 1, hi: 1, a: -1, b: -1}, 0, 0)
                self.either([({lo: 1, a: -1}, 0, 0), ({lo: 1, b: -1}, 0, 0)])
                self.extrema.extend([('min', lo, [(True, a), (True, b)]), ('max', hi, [(True, a), (True, b)])])
                self._mark_native_definition(row_start, disjunction_start)
                ordered[i - 1:i + 1] = [lo, hi]
        return ordered

    def maximum(self, variable, constant, big):
        row_start, disjunction_start = (len(self.rows), len(self.disjunctions))
        out = self.var(max(self.lower[variable], constant), max(self.upper[variable], constant))
        self.extrema.append(('max', out, [(True, variable), (False, constant)]))
        if self.upper[variable] <= constant:
            pass
        elif self.lower[variable] >= constant:
            self.row({out: 1, variable: -1}, 0, 0)
        else:
            self.row({out: 1, variable: -1}, lo=0)
            self.row({out: 1}, lo=constant)
            self.either([({out: 1, variable: -1}, 0, 0), ({out: 1}, constant, constant)])
        self._mark_native_definition(row_start, disjunction_start)
        return out

    def minimum(self, variable, constant, big):
        row_start, disjunction_start = (len(self.rows), len(self.disjunctions))
        out = self.var(min(self.lower[variable], constant), min(self.upper[variable], constant))
        self.extrema.append(('min', out, [(True, variable), (False, constant)]))
        if self.lower[variable] >= constant:
            pass
        elif self.upper[variable] <= constant:
            self.row({out: 1, variable: -1}, 0, 0)
        else:
            self.row({out: 1, variable: -1}, hi=0)
            self.row({out: 1}, hi=constant)
            self.either([({out: 1, variable: -1}, 0, 0), ({out: 1}, constant, constant)])
        self._mark_native_definition(row_start, disjunction_start)
        return out

    def intersect(self, start, end, left, right, big, minimum, maximum):
        a = self.maximum(start, left, big)
        b = self.minimum(end, right, big)
        visible = self.var(0, 1)
        self.row({b: 1, a: -1, visible: -big}, lo=minimum - big)
        self.row({b: 1, a: -1, visible: -maximum}, hi=0)
        return (a, b, visible)

    def mapped_source(self, timeline, part):
        previous_scope = self.scope
        self.context('source_mapping', slot=part.get('slot'), playback_instance_ids=[part.get('playback_instance_id')], candidate_ids=[part.get('visual_candidate_id')], timeline_range_us=[part['timeline_start_us'], part['timeline_end_us']])
        left, right = (int(part['timeline_start_us']), int(part['timeline_end_us']))
        source_left, source_right = (int(part['source_start_us']), int(part['source_end_us']))
        numerator, denominator = (source_right - source_left, right - left)
        divisor = math.gcd(numerator, denominator)
        numerator, denominator = (numerator // divisor, denominator // divisor)
        source = self.var(source_left, source_right)
        self.source_maps.append((source, timeline, left, source_left, numerator, denominator))
        if numerator == denominator:
            self.row({source: 1, timeline: -1}, source_left - left, source_left - left)
            self.scope = previous_scope
            return source
        delta = self.var(0, right - left)
        self.row({delta: 1, timeline: -1}, -left, -left)
        offset = self.var(0, source_right - source_left)
        self.row({source: 1, offset: -1}, source_left, source_left)
        parity = self.var(0, 1)
        half = self.var(0, (source_right - source_left) // 2)
        self.quotient_parities.append((half, parity, offset))
        self.row({offset: 1, half: -2, parity: -1}, 0, 0)
        self.row({offset: 2 * denominator, delta: -2 * numerator, parity: -1}, lo=-denominator)
        self.row({offset: 2 * denominator, delta: -2 * numerator, parity: 1}, hi=denominator)
        self.scope = previous_scope
        return source

def allowed_lower_reveal_ranges(artifact, options, decisions, owners=None, *, pending=False):
    try:
        from .aheng_visual_options import _merge_ranges
    except ImportError:
        from aheng_visual_options import _merge_ranges
    owners = owners or {}
    anchors = artifact['semantic_time_anchors']
    lower = artifact['canonical_lower_track']
    allowed = []
    for option in options:
        if not option['source_slice_basis'].startswith('REDACTED_2773'):
            continue
        windows = [tuple(pair) for pair in option['visible_timeline_ranges_us']]
        if not artifact.get('visual_revision'):
            playback_source = str(option.get('canonical_playback_source_id', '')).replace('\\', '/').casefold()
            playback_events = {str(event_id) for event_id in option.get('canonical_playback_event_ids', []) if str(event_id)}

            def same_original_playback(row):
                if row.get('carrier_kind') != 'original_event_carrier':
                    return False
                if row['visual_candidate_id'] == option['visual_candidate_id'] and row['visual_support_id'] == option['visual_support_id']:
                    return True
                row_source = str(row.get('source_id', '')).replace('\\', '/').casefold()
                row_events = {str(event_id) for event_id in row.get('audio_event_ids', [])}
                return bool(playback_source and row_source == playback_source and playback_events.intersection(row_events))
            original_windows = [(int(row['timeline_start_us']), int(row['timeline_end_us'])) for row in lower if same_original_playback(row)]
            allowed.extend(((max(a, c), min(b, d)) for a, b in windows for c, d in original_windows if max(a, c) < min(b, d)))
        authored = []
        for anchor in anchors:
            aid = anchor['anchor_id']
            owner = owners.get(aid) or decisions.get(aid, {}).get('playback_owner_anchor_id') or aid
            decision = decisions.get(owner)
            selected = {s['visual_option_id'] for s in (decision or {}).get('selected_shots', [])}
            if option['visual_option_id'] in selected or (pending and decision is None and (aid in option.get('semantic_anchor_ids', []))):
                authored.append((anchor['timeline_start_us'], anchor['timeline_end_us']))
        allowed.extend(((max(a, c), min(b, d)) for a, b in windows for c, d in authored if max(a, c) < min(b, d)))
    return _merge_ranges(allowed)

def required_upper_intersections(slots, artifacts, options_by_slot, fixed_decisions, owners):
    try:
        from . import aheng_visual_options as vo
        from .visual_diversity import continuous_visual_pair
    except ImportError:
        import aheng_visual_options as vo
        from visual_diversity import continuous_visual_pair
    maximum = int(vo.visible_shot_duration_contract()['target_max_us'])
    result = []
    for slot in slots:
        artifact = artifacts[slot]
        groups = []
        for row in sorted(artifact['canonical_lower_track'], key=lambda r: r['timeline_start_us']):
            if groups and continuous_visual_pair(groups[-1][-1], row):
                groups[-1].append(row)
            else:
                groups.append([row])
        probes = []
        for group in groups:
            left, right = (group[0]['timeline_start_us'], group[-1]['timeline_end_us'])
            if not all((row.get('carrier_kind') == 'original_event_carrier' for row in group)):
                if right - left > maximum:
                    probes.append((right - maximum - 1, right))
                while right - left > maximum:
                    probes.append((left, left + maximum + 1))
                    left += maximum
        allowed = allowed_lower_reveal_ranges(artifact, options_by_slot[slot], fixed_decisions.get(slot, {}), owners.get(slot, {}), pending=True)
        cursor = 0
        for left, right in [*allowed, (artifact['audio_duration_us'], artifact['audio_duration_us'])]:
            if cursor < left:
                probes.extend(((p, p + 1) for p in range(cursor, left, maximum)))
                probes.append((left - 1, left))
            cursor = max(cursor, right)
        anchors = {a['anchor_id']: a for a in artifact['semantic_time_anchors']}
        options = {o['visual_option_id']: o for o in options_by_slot[slot]}
        fixed_domains = []
        for aid, decision in fixed_decisions.get(slot, {}).items():
            if not any((not options[s['visual_option_id']]['source_slice_basis'].startswith('REDACTED_2773') for s in decision.get('selected_shots', []))):
                continue
            end = max([anchors[aid]['timeline_end_us'], *[anchors[k]['timeline_end_us'] for k, owner in owners.get(slot, {}).items() if owner == aid]])
            fixed_domains.append((anchors[aid]['timeline_start_us'] - maximum, end + maximum))
        result.extend(((slot, a, b) for a, b in sorted(set(probes)) if not any((left < b and a < right for left, right in fixed_domains))))
    return result

def check_bound_overlay(slots, artifacts, binding_decisions, options_by_slot, binding_options, playback_continuations, *, deadline=None, explain=True, duration_hints=None):
    try:
        from . import aheng_visual_options as vo
    except ImportError:
        import aheng_visual_options as vo
    runs_by_slot = {}
    for slot in slots:
        anchors = artifacts[slot]['semantic_time_anchors']
        owners = playback_continuations.get(slot, {})
        runs = []
        for anchor in anchors:
            aid = anchor['anchor_id']
            if aid in owners:
                continue
            end = max([anchor['timeline_end_us'], *[a['timeline_end_us'] for a in anchors if owners.get(a['anchor_id']) == aid]])
            decision = binding_decisions.get(slot, {}).get(aid, {})
            hint_counts = {}
            for shot in decision.get('selected_shots', []):
                option = binding_options[shot['visual_option_id']]
                if option['source_slice_basis'].startswith('REDACTED_2773'):
                    continue
                cid = option['visual_candidate_id']
                hints = (duration_hints or {}).get(slot, {}).get(aid, {}).get('capacity_duration_hints_us', {}).get(cid, [])
                number = hint_counts.get(cid, 0)
                hint_counts[cid] = number + 1
                placements = [p for p in (duration_hints or {}).get(slot, {}).get(aid, {}).get('bound_source_placements', []) if p['visual_candidate_id'] == cid]
                placement = placements[number] if number < len(placements) else {}
                runs.append({'candidate': cid, 'duration_hint_us': hints[number] if number < len(hints) else None, 'binding_source_duration_us': placement.get('source_duration_us'), 'source_start_flexible': bool(placement.get('source_start_flexible')), 'binding_source_window_start_us': placement.get('source_window_start_us'), 'binding_source_window_end_us': placement.get('source_window_end_us'), 'cross_slot_reuse_fallback': bool(placement.get('cross_slot_reuse_fallback')), 'group_selection_order': placement.get('group_selection_order'), 'cross_slot_binding_shareable': bool(placement.get('cross_slot_binding_shareable')), 'selected_option_id': option['visual_option_id'], 'evidence_id': option['evidence_id'], 'anchor_ids': [aid], 'semantic_start': placement.get('semantic_window_us', [anchor['timeline_start_us'], end])[0], 'semantic_end': placement.get('semantic_window_us', [anchor['timeline_start_us'], end])[1], 'required_start_before_us': placement.get('required_start_before_us'), 'required_end_after_us': placement.get('required_end_after_us'), 'selected_source_range': [option['source_start_us'], option['source_end_us']], 'selected_source_start_us': shot.get('source_start_us', placement.get('source_start_us')), 'composition': shot.get('composition'), 'fixed_order_group': slot if 'source_start_us' in shot else None, 'multi_dish_fast_cut': vo.anchor_allows_food_fast_cut(anchor), 'minimum_visible_us': vo.visible_shot_duration_contract()['hard_min_us']})
        runs_by_slot[slot] = runs
    reveal_decisions = copy.deepcopy(binding_decisions)
    for slot in slots:
        for aid, owner in playback_continuations.get(slot, {}).items():
            reveal_decisions.setdefault(slot, {})[aid] = {'playback_owner_anchor_id': owner}
    if all((artifacts[slot].get('visual_layout') == 'single_track' for slot in slots)):
        return {'proof': 'compiled_visible_timeline', 'slots': arrange_selected_sequence(slots, artifacts, reveal_decisions, options_by_slot, duration_hints=duration_hints, binding_runs=runs_by_slot)}
    return solve_overlay_arrangement(slots, artifacts, reveal_decisions, options_by_slot, binding_runs=runs_by_slot, deadline=deadline, explain=explain)

def _frozen_revision_intervals(artifact, candidates):
    try:
        from .aheng_visual_revision import preserved_visual_runs
        from .aheng_program_model import slice_source_timeline_mapping
    except ImportError:
        from aheng_visual_revision import preserved_visual_runs
        from aheng_program_model import slice_source_timeline_mapping
    revision = artifact.get('visual_revision')
    if not revision:
        return []
    frozen = []
    for run in preserved_visual_runs(revision):
        members = []
        for member in run['preserved_spans']:
            left = max(run['start'], member['timeline_start_us'])
            right = min(run['end'], member['timeline_end_us'])
            if left >= right:
                continue
            mapping = slice_source_timeline_mapping(member, left, right)
            candidate = candidates.get(member['visual_candidate_id'])
            if candidate is None:
                raise ArrangementUnresolved('REDACTED_6055')
            try:
                from .aheng_source_cleanup import original_source_interval_from_cleanup_proxy
            except ImportError:
                from aheng_source_cleanup import original_source_interval_from_cleanup_proxy
            original_interval = original_source_interval_from_cleanup_proxy({**member, **mapping}, candidate=candidate)
            if original_interval is not None:
                mapping['source_start_us'], mapping['source_end_us'] = original_interval
            members.append({**copy.deepcopy(member), **mapping, 'slot': artifact['slot'], 'source_id': candidate['source_id']})
        if not members:
            raise ArrangementUnresolved('REDACTED_6056')
        frozen.append({'visual_option_id': run['preserved_interval']['visible_id'], 'timeline_start_us': run['start'], 'timeline_end_us': run['end'], 'preserved_spans': copy.deepcopy(run['preserved_spans']), 'semantic_anchor_ids': [], 'members': members})
    return frozen

def _continuous_exposure_limits(problem, nodes, slot, duration, maximum):
    nodes = [node for node in nodes if node['role'] != 'speaker_anchor']
    for node in nodes:
        problem.context('continuous_visible_chain', slot=slot, anchor_ids=node['anchor_ids'])
        node['chain_start'] = problem.var(0, duration)
        problem.row({node['chain_start']: 1, node['timeline_start']: -1}, hi=0)
        problem.row({node['timeline_end']: 1, node['chain_start']: -1}, hi=maximum)
    for prior in nodes:
        for current in nodes:
            if prior is current or prior['role'] != current['role'] or (not prior.get('composition_unknown') and (not current.get('composition_unknown')) and (prior['clip_settings'] != current['clip_settings'])):
                continue
            if problem.lower[prior['timeline_end']] > problem.upper[current['timeline_start']] or problem.upper[prior['timeline_end']] < problem.lower[current['timeline_start']]:
                continue
            same_instance = current['role'] == 'speaker_anchor' and current.get('playback_instance_id') and (current['playback_instance_id'] == prior.get('playback_instance_id'))
            if not same_instance and prior['source_id'] != current['source_id']:
                continue
            problem.context('continuous_visible_chain_join', slot=slot, anchor_ids=list(dict.fromkeys([*prior['anchor_ids'], *current['anchor_ids']])))
            gap = {current['timeline_start']: 1, prior['timeline_end']: -1}
            alternatives = [(gap, float('REDACTED_5363'), -1), (gap, 1, float('inf')), ({prior['timeline_end']: 1, prior['timeline_start']: -1}, float('REDACTED_5363'), 0), ({current['timeline_end']: 1, current['timeline_start']: -1}, float('REDACTED_5363'), 0), ({current['chain_start']: 1, prior['chain_start']: -1}, float('REDACTED_5363'), 0)]
            if not same_instance:
                source_gap = {current['source_start']: 1, prior['source_end']: -1}
                alternatives.extend([(source_gap, float('REDACTED_5363'), -2), (source_gap, 2, float('inf'))])
            problem.either(alternatives)
    problem.chains.append(nodes)

def _seed_bound_overlay_hint(problem, slots, artifacts, decisions, options_by_slot, slot_proofs, minimum, maximum):
    try:
        from .aheng_visual_repetition import merged_ranges
        from .aheng_program_model import BROLL_PLAYBACK_RATE_MIN, BROLL_PLAYBACK_RATE_MAX
        from .visual_diversity import continuous_visual_pair
    except ImportError:
        from aheng_visual_repetition import merged_ranges
        from aheng_program_model import BROLL_PLAYBACK_RATE_MIN, BROLL_PLAYBACK_RATE_MAX
        from visual_diversity import continuous_visual_pair
    source_slots, source_ranges, source_counts = ({}, {}, {})
    for slot, rows in slot_proofs.items():
        for row in rows:
            source_slots.setdefault(row['source_id'], set()).add(slot)
            key = (slot, row['source_id'])
            source_ranges.setdefault(key, []).append((row['source_left'], row['source_right']))
            source_counts[key] = source_counts.get(key, 0) + 1
    first_use_per_play = {key: sum((b - a for a, b in merged_ranges(ranges))) / source_counts[key] for key, ranges in source_ranges.items()}
    placements = []
    for slot in slots:
        artifact = artifacts[slot]
        if artifact.get('visual_revision'):
            continue
        allowed = allowed_lower_reveal_ranges(artifact, options_by_slot[slot], decisions.get(slot, {}))
        lower_groups = []
        for row in sorted(artifact['canonical_lower_track'], key=lambda r: r['timeline_start_us']):
            if lower_groups and continuous_visual_pair(lower_groups[-1][-1], row):
                lower_groups[-1].append(row)
            else:
                lower_groups.append([row])
        timeline_cursor = 0
        groups = []
        for row in slot_proofs[slot]:
            run = row['run']
            no_lower = not any((left <= run['semantic_start'] < right for left, right in allowed))
            previous_end = max((r['run']['semantic_end'] for r in groups[-1]), default=-1) if groups else -1
            if groups and (run['anchor_ids'] == groups[-1][-1]['run']['anchor_ids'] or (no_lower and run['semantic_start'] <= previous_end and (not any((left < previous_end and groups[-1][0]['run']['semantic_start'] < right for left, right in allowed))))):
                groups[-1].append(row)
            else:
                groups.append([row])
        for rows in groups:
            a = max(timeline_cursor, rows[0]['run']['semantic_start'])
            b = max((r['run']['semantic_end'] for r in rows))
            if not any((left <= a < right for left, right in allowed)):
                b = min([b, *[left for left, right in allowed if a < left < b]])
            whole_lower = any((left <= a and b <= right for left, right in allowed))
            if not whole_lower and any((left < b and a < right for left, right in allowed)):
                continue
            minimums = [r['run']['minimum_visible_us'] for r in rows]
            caps = [min(maximum, r.get('source_duration_cap_us', maximum), r.get('timeline_capacity_us', r['source_right'] - (r['run']['selected_source_start_us'] if r['run'].get('selected_source_start_us') is not None else r['source_left']))) for r in rows]
            shared_caps = [minimums[i] if len(source_slots[r['source_id']]) > 1 and r['run'].get('selected_source_start_us') is None else caps[i] for i, r in enumerate(rows)]
            if whole_lower or sum(shared_caps) >= b - a:
                caps = shared_caps
            span = b - a
            prefix, suffix = (0, 0)
            if whole_lower:
                prefix_cap = max([0, *[min(maximum, group[-1]['timeline_end_us'] - a) for group in lower_groups if group[0]['timeline_start_us'] <= a < group[-1]['timeline_end_us']]])
                suffix_cap = max([0, *[min(maximum, b - group[0]['timeline_start_us']) for group in lower_groups if group[0]['timeline_start_us'] < b <= group[-1]['timeline_end_us']]])
                room = span - sum(minimums)
                edge_gaps = [(0, 0)]
                if min(prefix_cap, room) >= minimum:
                    edge_gaps.append((min(prefix_cap, room), 0))
                if min(suffix_cap, room) >= minimum:
                    edge_gaps.append((0, min(suffix_cap, room)))
                if prefix_cap >= minimum and suffix_cap >= minimum and (room >= 2 * minimum):
                    left = min(prefix_cap, room - minimum)
                    right = min(suffix_cap, room - left)
                    edge_gaps.append((left, right))
                prefix, suffix = max(edge_gaps, key=lambda pair: sum(pair))
            target = max(sum(minimums), span - prefix - suffix)
            if target > sum(caps) or a + prefix + target + suffix > artifact['audio_duration_us'] or a + prefix + target > b + maximum:
                continue
            anchor_counts = Counter((tuple(r['run']['anchor_ids']) for r in rows))
            lengths = [max(minimums[i], min(caps[i], int(r['run'].get('duration_hint_us') or (r['run']['semantic_end'] - r['run']['semantic_start']) // anchor_counts[tuple(r['run']['anchor_ids'])]))) for i, r in enumerate(rows)]
            excess = sum(lengths) - target
            for i in sorted(range(len(rows)), key=lambda i: (first_use_per_play[slot, rows[i]['source_id']], i)):
                removed = min(max(0, excess), lengths[i] - minimums[i])
                lengths[i] -= removed
                excess -= removed
            remaining = target - sum(lengths)
            for i in sorted(range(len(rows)), key=lambda i: (-first_use_per_play[slot, rows[i]['source_id']], i)):
                amount = min(remaining, caps[i] - lengths[i])
                lengths[i] += amount
                remaining -= amount
            cursor = a + prefix
            for i, (row, length) in enumerate(zip(rows, lengths)):
                problem.hints[row['start']] = cursor
                problem.hints[row['end']] = cursor + length
                cursor += length
                placements.append((slot, row, length))
            timeline_cursor = cursor + suffix
    used = {}
    for slot, row, length in sorted(placements, key=lambda entry: (entry[1]['source_right'] - entry[1]['source_left'], entry[1]['source_left'], entry[0])):
        source_length = math.ceil(length * BROLL_PLAYBACK_RATE_MIN) if row.get('variable_rate') else length
        lo, hi = (row['source_left'], row['source_right'] - source_length)
        previous = used.setdefault(row['source_id'], [])
        if row['run'].get('selected_source_start_us') is not None and (not row['run'].get('source_start_flexible')):
            source = row['run']['selected_source_start_us']
            problem.hints[row['source']] = source
            if row.get('fitted_source_end') is not None:
                problem.hints[row['fitted_source_end']] = source + source_length
            previous.append((slot, source, source + source_length))
            continue
        points = {lo, hi, *([row['run']['selected_source_start_us']] if row['run'].get('selected_source_start_us') is not None else []), *(end for _, _, end in previous), *(start - source_length for _, start, _ in previous)}
        points = sorted((point for point in points if lo <= point <= hi))

        def score(point):
            cross = sum((max(0, min(point + source_length, end) - max(point, start)) for owner, start, end in previous if owner != slot))
            same_ranges = [(max(point, start), min(point + source_length, end)) for owner, start, end in previous if owner == slot and start < point + source_length and (point < end)]
            same = sum((b - a for a, b in merged_ranges(same_ranges)))
            return (cross, same, point)
        if points:
            source = min(points, key=score)
            problem.hints[row['source']] = source
            if row.get('fitted_source_end') is not None:
                problem.hints[row['fitted_source_end']] = source + source_length
            previous.append((slot, source, source + source_length))

def _quick_cut_free_source_start(left: int, right: int, length: int, preferred: int, occupied: list[tuple[int, int]]) -> int | None:
    if length <= 0 or right - left < length:
        return None
    blocked = []
    for start, end in sorted(occupied):
        start, end = (max(left, int(start)), min(right, int(end)))
        if start >= end:
            continue
        if blocked and start <= blocked[-1][1]:
            blocked[-1] = (blocked[-1][0], max(blocked[-1][1], end))
        else:
            blocked.append((start, end))
    gaps = []
    cursor = left
    for start, end in blocked:
        if start - cursor >= length:
            gaps.append((cursor, start))
        cursor = max(cursor, end)
    if right - cursor >= length:
        gaps.append((cursor, right))
    if not gaps:
        return None
    choices = [min(max(int(preferred), start), end - length) for start, end in gaps]
    return min(choices, key=lambda value: (abs(value - preferred), value))

def _shared_source_capacity_conflicts(slot, source_specs, source_usable_ranges, scheduled):
    try:
        from .aheng_visual_repetition import merged_ranges
        from .aheng_program_model import BROLL_PLAYBACK_RATE_MIN, picture_source_duration_bounds_us
    except ImportError:
        from aheng_visual_repetition import merged_ranges
        from aheng_program_model import BROLL_PLAYBACK_RATE_MIN, picture_source_duration_bounds_us
    conflicts = []
    indexes_by_source = {}
    for index, spec in enumerate(source_specs):
        indexes_by_source.setdefault(spec['source_id'], []).append(index)
    for source_id, indexes in indexes_by_source.items():
        available_source_us = sum((right - left for left, right in merged_ranges((pair for index in indexes for pair in source_usable_ranges[index]))))
        minimum_source_us = sum((picture_source_duration_bounds_us(scheduled[index][2] - scheduled[index][1], minimum_rate=source_specs[index].get('minimum_playback_rate', BROLL_PLAYBACK_RATE_MIN))[0] for index in indexes))
        if available_source_us >= minimum_source_us:
            continue
        conflicts.append({'constraint_id': f'{slot}REDACTED_6057{len(conflicts)}', 'kind': 'selected_shared_source_capacity', 'slot': slot, 'source_id': source_id, 'minimum_source_duration_us': minimum_source_us, 'maximum_free_source_duration_us': available_source_us, 'anchor_ids': list(dict.fromkeys((anchor_id for index in indexes for anchor_id in scheduled[index][0]['anchor_ids'])))})
    return conflicts

def _fit_picture_clock(start, target, minimums, capacities, preferred, runs):
    from scripts.aheng_program_model import fit_picture_durations
    fitted = fit_picture_durations(target, minimums, capacities, preferred)
    if not any(((run.get('group_binding') or {}).get(key) is not None for run in runs for key in ('required_start_before_us', 'required_end_after_us'))):
        return fitted
    finish = int(start) + int(target)
    lower = [int(start)] * (len(runs) + 1)
    upper = [finish] * (len(runs) + 1)
    lower[0] = upper[0] = int(start)
    lower[-1] = upper[-1] = finish
    for index, run in enumerate(runs):
        binding = run.get('group_binding') or {}
        required_start = binding.get('required_start_before_us')
        required_end = binding.get('required_end_after_us')
        if required_start is not None:
            upper[index] = min(upper[index], int(required_start))
        if required_end is not None:
            lower[index + 1] = max(lower[index + 1], int(required_end))
    for index in reversed(range(len(runs))):
        lower[index] = max(lower[index], lower[index + 1] - int(capacities[index]))
        upper[index] = min(upper[index], upper[index + 1] - int(minimums[index]))
        if lower[index] > upper[index]:
            raise ValueError('REDACTED_6058')
    cursor = int(start)
    result = []
    for index, duration in enumerate(fitted):
        left = max(lower[index + 1], cursor + int(minimums[index]))
        right = min(upper[index + 1], cursor + int(capacities[index]))
        if left > right:
            raise ValueError('REDACTED_6059')
        end = min(right, max(left, cursor + duration))
        result.append(end - cursor)
        cursor = end
    return result

def arrange_selected_sequence(slots, artifacts, decisions, options_by_slot, *, duration_hints=None, binding_runs=None):
    try:
        from . import aheng_visual_options as vo
        from .aheng_program_model import BROLL_PLAYBACK_RATE_MAX, BROLL_PLAYBACK_RATE_MIN, BROLL_QUICK_RECOVERY_RATE_MIN
        from .aheng_visual_repetition import assert_repetition_budget
    except ImportError:
        import aheng_visual_options as vo
        from aheng_program_model import BROLL_PLAYBACK_RATE_MAX, BROLL_PLAYBACK_RATE_MIN, BROLL_QUICK_RECOVERY_RATE_MIN
        from aheng_visual_repetition import assert_repetition_budget
    try:
        from .aheng_program_model import picture_display_capacity_us, picture_source_duration_bounds_us, fit_picture_durations, fit_picture_sources, slice_source_timeline_mapping
        from .aheng_visual_repetition import uncovered_ranges, merged_ranges
    except ImportError:
        from aheng_program_model import picture_display_capacity_us, picture_source_duration_bounds_us, fit_picture_durations, fit_picture_sources, slice_source_timeline_mapping
        from aheng_visual_repetition import uncovered_ranges, merged_ranges
    contract = vo.visible_shot_duration_contract()
    maximum = int(contract['target_max_us'])
    joint = artifacts['__joint__']
    candidate_catalog = joint['candidate_catalog']
    evidence_catalog = joint['evidence_catalog']
    output: dict[str, list[dict]] = {slot: [] for slot in slots}
    bound_uses = []

    def materialize(slot: str, start: int, end: int, candidate_id: str, evidence_id: str, source_slice: tuple[str, int, int, float], composition, selected_id: str, *, lower_parts_override=None, registered_lower_part=None) -> dict:
        refs = [row for row in artifacts[slot]['candidate_refs'] if row['evidence_id'] == evidence_id and evidence_catalog[evidence_id]['candidate_id'] == candidate_id]
        if refs:
            evidence = evidence_catalog[evidence_id]
            support = {**evidence['support'], 'eligible_roles': refs[0]['eligible_roles']}
            candidate = candidate_catalog[candidate_id]
        elif registered_lower_part is not None:
            lower = registered_lower_part
            if lower.get('visual_candidate_id') != candidate_id or not lower.get('visual_support_id') or (not lower.get('source_id')):
                raise ArrangementUnresolved(f'{slot}REDACTED_6060')
            roles = ['aroll', 'speaker_base']
            support = {'visual_support_id': lower['visual_support_id'], 'source_start_us': lower['source_start_us'], 'source_end_us': lower['source_end_us'], 'visible_evidence': 'REDACTED_6061', 'allowed_roles': roles, 'eligible_roles': roles}
            candidate = {'candidate_id': candidate_id, 'source_id': lower['source_id'], 'allowed_roles': roles, 'proof_tags': []}
        else:
            raise ArrangementUnresolved(f'{slot}REDACTED_6062{evidence_id}')
        row = vo._option_for_slice(slot, 0, len(output[slot]), start, end, vo._event_ids_for_window({'segments': artifacts[slot]['audio_segments']}, start, end), support, candidate, source_slice, artifacts[slot]['canonical_lower_track'], artifacts[slot]['semantic_time_anchors'], lower_parts_override=lower_parts_override)
        if row is None:
            raise ArrangementUnresolved(f'{slot}REDACTED_6063')
        row.update(slot=slot, role='speaker_anchor' if row['source_slice_basis'].startswith('REDACTED_2773') else row['visual_role'], composition=copy.deepcopy(composition), selected_catalog_option_id=selected_id, arrangement_method='fixed_selected_sequence_v1')
        output[slot].append(row)
        return row
    for slot in slots:
        artifact = artifacts[slot]
        slot_minimum_playback_rate = BROLL_QUICK_RECOVERY_RATE_MIN if artifact.get('visual_revision') and joint.get('editing_profile') == 'deterministic_quick_cut_v1' else BROLL_PLAYBACK_RATE_MIN

        def run_minimum_playback_rate(run):
            return BROLL_QUICK_RECOVERY_RATE_MIN if run.get('REDACTED_2810') is True else slot_minimum_playback_rate
        frozen = _frozen_revision_intervals(artifact, candidate_catalog)
        output[slot] = [{k: copy.deepcopy(v) for k, v in row.items() if k != 'members'} for row in frozen]
        duration = int(artifact['audio_duration_us'])
        pool = {row['visual_option_id']: row for row in options_by_slot[slot]}
        montage_options = [option for option in pool.values() if candidate_catalog.get(option.get('visual_candidate_id'), {}).get('generated_visual_approval', {}).get('usage') == 'user_authorized_reference_montage']
        if montage_options:
            if len({row['visual_candidate_id'] for row in montage_options}) != 1:
                raise ArrangementUnresolved(f'{slot}REDACTED_6064')
            option = min(montage_options, key=lambda row: (int(row['source_start_us']), row['visual_option_id']))
            candidate = candidate_catalog[option['visual_candidate_id']]
            approval = candidate['generated_visual_approval']
            approval_start = int(approval['source_start_us'])
            approval_end = int(approval['source_end_us'])
            if approval_start + duration > approval_end:
                raise ArrangementUnresolved(f'{slot}REDACTED_6065')
            shot_maximum = int(contract['target_max_us'])
            shot_minimum = int(contract['target_min_us'])
            source_block_us = 6000000
            block_count = max(1, (approval_end - approval_start) // source_block_us)
            shot_count = max(1, math.ceil(duration / shot_maximum))
            base_visible, extra_visible = divmod(duration, shot_count)
            if base_visible < shot_minimum:
                raise ArrangementUnresolved(f'{slot}REDACTED_6066')
            timeline_cursor = 0
            clip_index = 0
            anchor_ids = [str(anchor['anchor_id']) for anchor in artifact['semantic_time_anchors']]
            while clip_index < shot_count:
                visible = base_visible + (1 if clip_index < extra_visible else 0)
                block = clip_index % block_count
                round_index = clip_index // block_count
                block_start = approval_start + block * source_block_us
                block_end = min(approval_end, block_start + source_block_us)
                preferred_offset = round_index * shot_maximum % max(1, source_block_us - visible + 1)
                source_start = min(block_start + preferred_offset, block_end - visible)
                source_end = source_start + visible
                row = materialize(slot, timeline_cursor, timeline_cursor + visible, option['visual_candidate_id'], option['evidence_id'], ('REDACTED_6067', source_start, source_end, 1.0), {'scale': 1.0, 'transform_x': 0.0, 'transform_y': 0.0, 'subject': 'food_or_preparation_action', 'face_policy': 'forbid'}, option['visual_option_id'], lower_parts_override=[])
                row['selection_anchor_ids'] = anchor_ids
                row['user_authorized_reference_montage'] = True
                row['multi_dish_fast_cut'] = True
                row['montage_clip_index'] = clip_index
                timeline_cursor += visible
                clip_index += 1
            continue
        independent = copy.deepcopy(decisions.get(slot, {}))
        for decision in independent.values():
            decision['selected_shots'] = [row for row in decision.get('selected_shots', []) if not pool[row['visual_option_id']]['source_slice_basis'].startswith('REDACTED_2773')]
        run_artifact = {**artifact, 'semantic_time_anchors': [anchor for anchor in artifact['semantic_time_anchors'] if independent.get(anchor['anchor_id'], {}).get('selected_shots') or independent.get(anchor['anchor_id'], {}).get('playback_owner_anchor_id')]}
        runs = copy.deepcopy(binding_runs[slot]) if binding_runs is not None else vo._authored_runs(run_artifact, independent, pool)
        runs = [row for row in runs if not row.get('preserved_interval')]
        for run in runs:
            run.setdefault('start', run['semantic_start'])
            run.setdefault('end', run['semantic_end'])
            if run.get('selected_source_start_us') is None:
                run['selected_source_start_us'] = int(run['selected_source_range'][0])
        available_placements = [{**copy.deepcopy(play), '_selection_anchor_id': anchor_id} for anchor_id, manifest in (duration_hints or {}).get(slot, {}).items() for play in manifest.get('bound_source_placements', [])]
        for run in runs:
            play = next((p for p in available_placements if p.get('visual_option_id') == run['selected_option_id'] and p.get('_selection_anchor_id') in run.get('anchor_ids', [])), None)
            if play is not None:
                available_placements.remove(play)
                play.pop('_selection_anchor_id', None)
                run['group_binding'] = play
                run['selected_source_range'] = [play.get('source_window_start_us', run['selected_source_range'][0]), play.get('source_window_end_us', run['selected_source_range'][1])]
                run['selected_source_start_us'] = play['source_start_us']
        action_runs = []
        for run in runs:
            play = run.get('group_binding') or {}
            if not play.get('action_highlight'):
                continue
            start, end = (int(run['semantic_start']), int(run['semantic_end']))
            source_start = int(play['source_start_us'])
            source_end = source_start + int(play['source_duration_us'])
            row = materialize(slot, start, end, run['candidate'], run['evidence_id'], ('REDACTED_6068', source_start, source_end, (source_end - source_start) / (end - start)), run['composition'], run['selected_option_id'], lower_parts_override=[])
            row['selection_anchor_ids'] = list(run['anchor_ids'])
            frozen.append({**copy.deepcopy(row), 'authored_action': True, 'members': [copy.deepcopy(row)]})
            action_runs.append(run)
        runs = [run for run in runs if run not in action_runs]
        reframe_runs = []
        for run in runs:
            mapping = (run.get('group_binding') or {}).get('preserved_source_timeline_mapping')
            if mapping is None:
                continue
            prior = artifact.get('visual_revision', {}).get('prior_program', {}).get('spans', [])
            matches = [span for span in prior if span.get('visual_candidate_id') == run['candidate'] and int(span['timeline_start_us']) == int(mapping['timeline_start_us']) and (int(span['timeline_end_us']) == int(mapping['timeline_end_us'])) and (int(span['source_start_us']) == int(mapping['source_start_us'])) and (int(span['source_end_us']) == int(mapping['source_end_us']))]
            composition = run.get('composition')
            if len(matches) != 1 or (not isinstance(composition, dict) and binding_runs is None):
                raise ArrangementUnresolved(f'{slot}REDACTED_6069')
            member = copy.deepcopy(matches[0])
            if isinstance(composition, dict):
                from scripts.visual_framing import apply_static_reframing
                composition = apply_static_reframing(member, composition)
                run['composition'] = composition
                if not vo.composition_covers_source(composition, member.get('source_dimensions')):
                    raise ArrangementUnresolved(f'{slot}REDACTED_2824')
            exposure = {'visual_option_id': run['selected_option_id'], 'selected_catalog_option_id': run['selected_option_id'], 'visual_candidate_id': run['candidate'], 'source_start_us': mapping['source_start_us'], 'source_end_us': mapping['source_end_us'], 'timeline_start_us': mapping['timeline_start_us'], 'timeline_end_us': mapping['timeline_end_us'], 'preserved_spans': [member], 'selection_anchor_ids': list(run['anchor_ids']), 'preserved_reframe': True, 'members': [{**copy.deepcopy(member), 'slot': slot, 'source_id': candidate_catalog[run['candidate']]['source_id']}]}
            frozen.append(exposure)
            output[slot].append({k: copy.deepcopy(v) for k, v in exposure.items() if k != 'members'})
            reframe_runs.append(run)
        runs = [run for run in runs if run not in reframe_runs]
        unbound_repeats = {}
        for run in runs:
            if run.get('group_binding'):
                continue
            unbound_repeats.setdefault(run['selected_option_id'], []).append(run)
        minimum_source = picture_source_duration_bounds_us(int(contract['hard_min_us']), minimum_rate=slot_minimum_playback_rate)[0]
        for repeated in unbound_repeats.values():
            if len(repeated) < 2:
                continue
            repeated.sort(key=lambda row: int(row['selected_source_start_us']))
            left = max((int(row['selected_source_range'][0]) for row in repeated))
            right = min((int(row['selected_source_range'][1]) for row in repeated))
            upper = right
            for run in reversed(repeated):
                preferred = int(run['selected_source_start_us'])
                start = max(left, min(preferred, upper - minimum_source))
                run['selected_source_start_us'] = start
                upper = start
        allowed_lower = allowed_lower_reveal_ranges(artifact, options_by_slot[slot], decisions.get(slot, {}))
        frozen_windows = [(int(row['timeline_start_us']), int(row['timeline_end_us'])) for row in frozen]
        editable = list(uncovered_ranges(0, duration, frozen_windows))
        voice_segments = sorted(artifact['audio_segments'], key=lambda row: int(row['timeline_start_us']))
        visual_anchors = artifact.get('semantic_time_anchors', [])
        authored_visual_clock = bool(visual_anchors) and all((row.get('timing_source') == 'authored_visual_segment_not_speech' for row in visual_anchors))
        mode_boundaries = {int(right['timeline_start_us']) for left, right in zip(voice_segments, voice_segments[1:]) if left.get('mode') != right.get('mode') or right.get('mode') == 'silent'}
        mode_boundaries = {point for point in mode_boundaries if not any((int(run['semantic_start']) < point < int(run['semantic_end']) for run in runs))}
        editable = [(a, b) for left, right in editable for points in [[left, *sorted((p for p in mode_boundaries if left < p < right)), right]] for a, b in zip(points, points[1:])]
        capacities = []
        minimums = []
        preferences = []
        for run in runs:
            left, right = map(int, run['selected_source_range'])
            preferred = int(run.get('selected_source_start_us', left))
            binding = run.get('group_binding')
            flexible = bool((binding or {}).get('source_start_flexible', False))
            if not flexible:
                left = max(left, preferred)
            minimum_playback_rate = run_minimum_playback_rate(run)
            capacity = picture_display_capacity_us(right - left, minimum_rate=minimum_playback_rate)
            minimum = max(int(contract['hard_min_us']), int(run['semantic_end']) - int(run['semantic_start']) if run.get('REDACTED_2810') is True else 33334 if authored_visual_clock else 800000 if run.get('multi_dish_fast_cut') else 1000000)
            semantic_window = (binding or {}).get('semantic_window_us')
            if isinstance(semantic_window, (list, tuple)) and len(semantic_window) == 2 and (int(semantic_window[0]) < int(semantic_window[1])):
                bound_duration = min(int(semantic_window[1]) - int(semantic_window[0]), int((binding or {}).get('duration_us', int(semantic_window[1]) - int(semantic_window[0]))))
                minimum = max(int(contract['hard_min_us']), min(minimum, bound_duration))
            if capacity < minimum:
                raise ArrangementUnresolved(f"{slot}REDACTED_6070{run['selected_option_id']}REDACTED_6071")
            capacities.append(capacity)
            minimums.append(minimum)
            preferences.append(max(minimum, min(capacity, int((binding or {}).get('duration_us', int(run['end']) - int(run['start']))))))
        scheduled = []
        scheduled_groups = []
        assigned = set()
        for window_start, window_end in editable:
            indexes = [i for i, run in enumerate(runs) if int(run['semantic_start']) < window_end and window_start < int(run['semantic_end'])]
            if any((i in assigned for i in indexes)):
                raise ArrangementUnresolved(f'{slot}REDACTED_6072')
            assigned.update(indexes)
            uncovered = list(uncovered_ranges(window_start, window_end, allowed_lower))
            if not indexes:
                if uncovered:
                    raise ArrangementUnresolved(f'{slot}REDACTED_6073{uncovered}')
                continue
            full_picture = sum((b - a for a, b in uncovered)) == window_end - window_start
            semantic_windows_cover_lower_gaps = all((any((int(runs[index]['semantic_start']) <= gap_start and gap_end <= int(runs[index]['semantic_end']) for index in indexes)) for gap_start, gap_end in uncovered))
            if not full_picture and semantic_windows_cover_lower_gaps:
                semantic_groups = {}
                for index in indexes:
                    left = max(window_start, int(runs[index]['semantic_start']))
                    right = min(window_end, int(runs[index]['semantic_end']))
                    if left >= right:
                        raise ArrangementUnresolved(f'{slot}REDACTED_6074')
                    semantic_groups.setdefault((left, right), []).append(index)
                previous_end = window_start
                for (left, right), group_indexes in sorted(semantic_groups.items()):
                    minimum_total = sum((minimums[index] for index in group_indexes))
                    if minimum_total > right - left:
                        mandatory = [index for index in group_indexes if any(((runs[index].get('group_binding') or {}).get(key) is not None for key in ('required_start_before_us', 'required_end_after_us')))]
                        if mandatory:
                            raise ArrangementUnresolved(f'{slot}REDACTED_6075')
                        available = right - left
                        fitting = []
                        for index in group_indexes:
                            if minimums[index] <= available:
                                fitting.append(index)
                                available -= minimums[index]
                        group_indexes = fitting
                        if not group_indexes:
                            continue
                        minimum_total = sum((minimums[index] for index in group_indexes))
                    group_gaps = [(max(gap_start, left), min(gap_end, right)) for gap_start, gap_end in uncovered if max(gap_start, left) < min(gap_end, right)]
                    required_span = group_gaps[-1][1] - group_gaps[0][0] if group_gaps else 0
                    target = min(right - left, max(required_span, sum((preferences[index] for index in group_indexes))))
                    if target < minimum_total:
                        raise ArrangementUnresolved(f'{slot}REDACTED_6075')
                    try:
                        lengths = fit_picture_durations(target, [minimums[index] for index in group_indexes], [capacities[index] for index in group_indexes], [preferences[index] for index in group_indexes])
                    except ValueError as exc:
                        raise ArrangementInfeasible({'failure_kind': 'semantic_window_capacity_gap', 'current_selection_infeasible_proven': True, 'material_set_infeasible_proven': False, 'affected_anchors': {slot: list(dict.fromkeys((anchor_id for index in group_indexes for anchor_id in runs[index]['anchor_ids'])))}, 'message': str(exc)}) from exc
                    preferred_start = int(runs[group_indexes[0]]['start'])
                    earliest = max(left, previous_end, group_gaps[-1][1] - target if group_gaps else left)
                    latest = min(right - target, group_gaps[0][0] if group_gaps else right - target)
                    if earliest > latest:
                        raise ArrangementUnresolved(f'{slot}REDACTED_6076')
                    start = min(max(preferred_start, earliest), latest)
                    if start < left or start < previous_end:
                        raise ArrangementUnresolved(f'{slot}REDACTED_6077')
                    group_start_index = len(scheduled)
                    cursor = start
                    for index, visible in zip(group_indexes, lengths):
                        run = runs[index]
                        end = cursor + visible
                        scheduled.append((run, cursor, end))
                        cursor = end
                    previous_end = cursor
                    scheduled_groups.append((group_start_index, len(scheduled), False))
                continue
            if full_picture:
                target = window_end - window_start
                start = window_start
                preferred_lengths = [preferences[i] for i in indexes]
            else:
                target = max(sum((preferences[i] for i in indexes)), uncovered[-1][1] - uncovered[0][0] if uncovered else 0)
                target = min(target, window_end - window_start)
                preferred_lengths = [preferences[i] for i in indexes]
                earliest = max(window_start, uncovered[-1][1] - target if uncovered else window_start)
                latest = min(window_end - target, uncovered[0][0] if uncovered else window_end - target)
                if earliest > latest:
                    raise ArrangementUnresolved(f'{slot}REDACTED_6078')
                preferred_start = int(runs[indexes[0]]['start'])
                start = min(max(preferred_start, earliest), latest)
            try:
                lengths = _fit_picture_clock(start, target, [minimums[i] for i in indexes], [capacities[i] for i in indexes], preferred_lengths, [runs[i] for i in indexes])
            except ValueError as exc:
                raise ArrangementInfeasible({'failure_kind': 'fixed_selection_capacity_gap', 'current_selection_infeasible_proven': True, 'material_set_infeasible_proven': False, 'core_minimization_complete': False, 'affected_anchors': {slot: list(dict.fromkeys((aid for i in indexes for aid in runs[i]['anchor_ids'])))}, 'constraint_core': [{'kind': 'selected_duration_capacity', 'target_us': target, 'minimum_us': sum((minimums[i] for i in indexes)), 'capacity_us': sum((capacities[i] for i in indexes))}], 'message': str(exc)}) from exc
            group_start_index = len(scheduled)
            cursor = start
            for index, visible in zip(indexes, lengths):
                run = runs[index]
                end = cursor + visible
                if artifact.get('visual_revision') and (not int(run['semantic_start']) <= cursor < end <= int(run['semantic_end'])):
                    raise ArrangementUnresolved(f'{slot}REDACTED_6079')
                required_start = run.get('group_binding', {}).get('required_start_before_us')
                required_end = run.get('group_binding', {}).get('required_end_after_us')
                if required_start is not None and cursor > int(required_start) or (required_end is not None and end < int(required_end)):
                    raise ArrangementUnresolved(f'{slot}REDACTED_6080')
                scheduled.append((run, cursor, end))
                cursor = end
            scheduled_groups.append((group_start_index, len(scheduled), full_picture))
        if len(assigned) != len(runs):
            raise ArrangementUnresolved(f'{slot}REDACTED_6081')
        upper_windows = [(start, end) for _run, start, end in scheduled]
        lower_gaps = list(uncovered_ranges(0, duration, [*upper_windows, *frozen_windows]))
        occupied = {}
        for row in frozen:
            for member in row['members']:
                source = str(member['source_id']).replace('\\', '/').casefold()
                occupied.setdefault(source, []).append((int(member['source_start_us']), int(member['source_end_us'])))
        for lower in artifact['canonical_lower_track']:
            for a, b in lower_gaps:
                left, right = (max(a, int(lower['timeline_start_us'])), min(b, int(lower['timeline_end_us'])))
                if left >= right:
                    continue
                if list(uncovered_ranges(left, right, allowed_lower)):
                    raise ArrangementUnresolved(f"{slot}REDACTED_6082{a}-{b}REDACTED_6083{lower.get('source_id')}:{lower.get('timeline_start_us')}-{lower.get('timeline_end_us')}REDACTED_6084{left}-{right}REDACTED_6085{allowed_lower}REDACTED_6086{upper_windows}")
                mapping = slice_source_timeline_mapping(lower, left, right)
                source = str(lower['source_id']).replace('\\', '/').casefold()
                occupied.setdefault(source, []).append((int(mapping['source_start_us']), int(mapping['source_end_us'])))
        source_specs = []
        for run, start, end in scheduled:
            option = pool[run['selected_option_id']]
            left, right = map(int, run['selected_source_range'])
            source_specs.append({'source_id': str(option['source_id']).replace('\\', '/').casefold(), 'left': left, 'right': right, 'preferred': int(run.get('selected_source_start_us', left)), 'flexible': bool((run.get('group_binding') or {}).get('source_start_flexible', False)), 'minimum_playback_rate': run_minimum_playback_rate(run)})
        source_adjusted_capacities = []
        source_usable_ranges = []
        for index, spec in enumerate(source_specs):
            left, right = (int(spec['left']), int(spec['right']))
            preferred = int(spec.get('preferred', left))
            if not spec.get('flexible', True):
                following = [int(other.get('preferred', other['left'])) for other_index, other in enumerate(source_specs) if other_index != index and other['source_id'] == spec['source_id'] and (not other.get('flexible', True)) and (int(other.get('preferred', other['left'])) > preferred)]
                left = max(left, preferred)
                right = min([right, *following])
            free = list(uncovered_ranges(left, right, occupied.get(spec['source_id'], [])))
            if spec.get('flexible', True):
                usable = free
                available = max((b - a for a, b in free), default=0)
            else:
                containing = next(((preferred, b) for a, b in free if a <= preferred < b), None)
                usable = [containing] if containing else []
                available = containing[1] - containing[0] if containing else 0
            source_usable_ranges.append(usable)
            source_adjusted_capacities.append(picture_display_capacity_us(available, minimum_rate=spec['minimum_playback_rate']))
        optional_reveal_runs = set()
        for first, last, full_picture in scheduled_groups:
            if first == last:
                continue
            for index in range(first, last):
                binding = scheduled[index][0].get('group_binding') or {}
                if not full_picture and binding.get('required_start_before_us') is None and (binding.get('required_end_after_us') is None):
                    optional_reveal_runs.add(id(scheduled[index][0]))
            target = sum((end - start for _run, start, end in scheduled[first:last]))
            current = [end - start for _run, start, end in scheduled[first:last]]
            indexes_by_source = {}
            for index in range(first, last):
                indexes_by_source.setdefault(source_specs[index]['source_id'], []).append(index)
            sources = list(indexes_by_source)
            source_capacities = []
            for source in sources:
                indexes = indexes_by_source[source]
                union = sum((b - a for a, b in merged_ranges((pair for index in indexes for pair in source_usable_ranges[index]))))
                source_capacities.append(min(sum((min(capacities[index], source_adjusted_capacities[index]) for index in indexes)), picture_display_capacity_us(union, minimum_rate=min((source_specs[index]['minimum_playback_rate'] for index in indexes)))))
            source_target = target if full_picture else min(target, sum(source_capacities))

            def required_minimum(index):
                binding = scheduled[index][0].get('group_binding') or {}
                can_reveal_lower = not full_picture and binding.get('required_start_before_us') is None and (binding.get('required_end_after_us') is None)
                return 0 if can_reveal_lower else minimums[index]
            source_minimums = [sum((required_minimum(index) for index in indexes_by_source[source])) for source in sources]
            try:
                source_lengths = fit_picture_durations(source_target, source_minimums, source_capacities, [sum((scheduled[index][2] - scheduled[index][1] for index in indexes_by_source[source])) for source in sources])
            except ValueError as exc:
                conflicts = [{'constraint_id': f'{slot}REDACTED_6087{first}-{position}', 'kind': 'selected_source_occupied_capacity', 'source_id': source, 'minimum_display_us': source_minimums[position], 'available_display_us': source_capacities[position], 'anchor_ids': list(dict.fromkeys((anchor_id for index in indexes_by_source[source] for anchor_id in scheduled[index][0]['anchor_ids'])))} for position, source in enumerate(sources) if source_capacities[position] < source_minimums[position]]
                raise ArrangementInfeasible({'failure_kind': 'selected_source_occupied_capacity_gap', 'current_selection_infeasible_proven': True, 'material_set_infeasible_proven': False, 'core_minimization_complete': True, 'core_scope': 'selected_source_occupied_capacity', 'affected_anchors': {slot: list(dict.fromkeys((anchor_id for conflict in conflicts for anchor_id in conflict['anchor_ids'])))}, 'constraint_core': conflicts, 'next_action': 'REDACTED_6088', 'message': str(exc)}) from exc
            fitted_by_index = {}
            for source, source_target in zip(sources, source_lengths):
                indexes = indexes_by_source[source]
                fitted = fit_picture_durations(source_target, [required_minimum(index) for index in indexes], [min(capacities[index], source_adjusted_capacities[index]) for index in indexes], [scheduled[index][2] - scheduled[index][1] for index in indexes])
                fitted_by_index.update(zip(indexes, fitted))
            lengths = [fitted_by_index[index] for index in range(first, last)]
            if lengths == current:
                continue
            cursor = scheduled[first][1]
            for offset, visible in enumerate(lengths, start=first):
                run = scheduled[offset][0]
                end = cursor + visible
                if visible <= 0:
                    scheduled[offset] = (run, cursor, cursor)
                    continue
                if artifact.get('visual_revision') and (not int(run['semantic_start']) <= cursor < end <= int(run['semantic_end'])):
                    raise ArrangementUnresolved(f'{slot}REDACTED_6079')
                required_start = run.get('group_binding', {}).get('required_start_before_us')
                required_end = run.get('group_binding', {}).get('required_end_after_us')
                if required_start is not None and cursor > int(required_start) or (required_end is not None and end < int(required_end)):
                    raise ArrangementUnresolved(f'{slot}REDACTED_6080')
                scheduled[offset] = (run, cursor, end)
                cursor = end
        active_indexes = [index for index, (_run, start, end) in enumerate(scheduled) if end > start]
        if len(active_indexes) != len(scheduled):
            scheduled = [scheduled[index] for index in active_indexes]
            source_specs = [source_specs[index] for index in active_indexes]
            source_usable_ranges = [source_usable_ranges[index] for index in active_indexes]
            upper_windows = [(start, end) for _run, start, end in scheduled]
            lower_gaps = list(uncovered_ranges(0, duration, [*upper_windows, *frozen_windows]))
            occupied = {}
            for row in frozen:
                for member in row['members']:
                    source = str(member['source_id']).replace('\\\\', '/').casefold()
                    occupied.setdefault(source, []).append((int(member['source_start_us']), int(member['source_end_us'])))
            for lower in artifact['canonical_lower_track']:
                for gap_left, gap_right in lower_gaps:
                    left = max(gap_left, int(lower['timeline_start_us']))
                    right = min(gap_right, int(lower['timeline_end_us']))
                    if left >= right:
                        continue
                    mapping = slice_source_timeline_mapping(lower, left, right)
                    source = str(lower['source_id']).replace('\\\\', '/').casefold()
                    occupied.setdefault(source, []).append((int(mapping['source_start_us']), int(mapping['source_end_us'])))

        def fit_with_optional_lower_reveal():
            durations = [end - start for _run, start, end in scheduled]
            try:
                return (scheduled, source_specs, source_usable_ranges, occupied, fit_picture_sources(source_specs, durations, occupied))
            except ValueError as original:
                optional_indexes = [index for index, (run, _start, _end) in enumerate(scheduled) if id(run) in optional_reveal_runs]
                prefix = 'REDACTED_4409'
                marker = 'REDACTED_4410'
                message = str(original)
                if message.startswith(prefix) and marker in message:
                    try:
                        failed_index = int(message[len(prefix):].split(marker, 1)[0])
                    except ValueError:
                        failed_index = -1
                    if failed_index in optional_indexes:
                        optional_indexes.remove(failed_index)
                        optional_indexes.insert(0, failed_index)
                for drop_index in optional_indexes:
                    keep = [index for index in range(len(scheduled)) if index != drop_index]
                    trial_scheduled = [scheduled[index] for index in keep]
                    trial_specs = [source_specs[index] for index in keep]
                    trial_usable = [source_usable_ranges[index] for index in keep]
                    upper_windows = [(start, end) for _run, start, end in trial_scheduled]
                    lower_gaps = list(uncovered_ranges(0, duration, [*upper_windows, *frozen_windows]))
                    trial_occupied = {}
                    for row in frozen:
                        for member in row['members']:
                            source = str(member['source_id']).replace('\\\\', '/').casefold()
                            trial_occupied.setdefault(source, []).append((int(member['source_start_us']), int(member['source_end_us'])))
                    for lower in artifact['canonical_lower_track']:
                        for gap_left, gap_right in lower_gaps:
                            left = max(gap_left, int(lower['timeline_start_us']))
                            right = min(gap_right, int(lower['timeline_end_us']))
                            if left >= right:
                                continue
                            mapping = slice_source_timeline_mapping(lower, left, right)
                            source = str(lower['source_id']).replace('\\\\', '/').casefold()
                            trial_occupied.setdefault(source, []).append((int(mapping['source_start_us']), int(mapping['source_end_us'])))
                    try:
                        trial_fitted = fit_picture_sources(trial_specs, [end - start for _run, start, end in trial_scheduled], trial_occupied)
                    except ValueError:
                        continue
                    return (trial_scheduled, trial_specs, trial_usable, trial_occupied, trial_fitted)
                raise original
        try:
            scheduled, source_specs, source_usable_ranges, occupied, fitted_sources = fit_with_optional_lower_reveal()
        except ValueError as exc:
            shared_source_conflicts = _shared_source_capacity_conflicts(slot, source_specs, source_usable_ranges, scheduled)
            if shared_source_conflicts:
                raise ArrangementInfeasible({'failure_kind': 'selected_shared_source_capacity_gap', 'current_selection_infeasible_proven': True, 'material_set_infeasible_proven': False, 'core_minimization_complete': True, 'core_scope': 'selected_shared_source_capacity', 'affected_anchors': {slot: list(dict.fromkeys((anchor_id for conflict in shared_source_conflicts for anchor_id in conflict['anchor_ids'])))}, 'constraint_core': shared_source_conflicts, 'next_action': 'REDACTED_6088', 'message': 'REDACTED_6089'}) from exc
            if str(exc) == 'REDACTED_4405':
                conflicts = []
                for index, ((run, start, end), spec) in enumerate(zip(scheduled, source_specs)):
                    minimum_source_us = picture_source_duration_bounds_us(end - start, minimum_rate=spec.get('minimum_playback_rate', BROLL_PLAYBACK_RATE_MIN))[0]
                    free = list(uncovered_ranges(int(spec['left']), int(spec['right']), occupied.get(spec['source_id'], [])))
                    maximum_source_us = max((right - left for left, right in free), default=0)
                    if maximum_source_us >= minimum_source_us:
                        continue
                    conflicts.append({'constraint_id': f'{slot}REDACTED_6090{index}', 'kind': 'selected_source_fit', 'slot': slot, 'source_id': spec['source_id'], 'candidate_id': run['candidate'], 'anchor_ids': list(run['anchor_ids']), 'display_duration_us': end - start, 'minimum_source_duration_us': minimum_source_us, 'maximum_free_source_duration_us': maximum_source_us, 'selected_source_range_us': [int(spec['left']), int(spec['right'])]})
                if conflicts:
                    raise ArrangementInfeasible({'failure_kind': 'fixed_selection_source_fit_gap', 'current_selection_infeasible_proven': True, 'material_set_infeasible_proven': False, 'core_minimization_complete': True, 'core_scope': 'selected_source_fit', 'affected_anchors': {slot: list(dict.fromkeys((anchor_id for conflict in conflicts for anchor_id in conflict['anchor_ids'])))}, 'constraint_core': conflicts, 'next_action': 'REDACTED_6088', 'message': 'REDACTED_6091'}) from exc
            raise ArrangementUnresolved(f'{slot}: {exc}') from exc
        selected_rows = []
        for (run, start, end), (source_start, source_end), spec in zip(scheduled, fitted_sources, source_specs):
            row = materialize(slot, start, end, run['candidate'], run['evidence_id'], ('REDACTED_6068', source_start, source_end, (source_end - source_start) / (end - start)), run['composition'], run['selected_option_id'], lower_parts_override=[])
            row['multi_dish_fast_cut'] = bool(run['multi_dish_fast_cut'])
            if (run.get('REDACTED_2810') is True or artifact.get('visual_revision')) and (source_end - source_start) / (end - start) < BROLL_PLAYBACK_RATE_MIN:
                row['REDACTED_2810'] = True
            row['selection_anchor_ids'] = list(run['anchor_ids'])
            if 'group_binding' in run:
                bound_uses.append((slot, spec['source_id'], source_start, source_end, run['group_binding'], run['anchor_ids']))
            selected_rows.append(row)
        selected_rows.extend(output[slot][:len(frozen)])
        selected_rows.sort(key=lambda row: int(row['timeline_start_us']))
        gaps: list[tuple[int, int]] = []
        cursor = 0
        for row in selected_rows:
            start = int(row['timeline_start_us'])
            if cursor < start:
                gaps.append((cursor, start))
            cursor = max(cursor, int(row['timeline_end_us']))
        if cursor < duration:
            gaps.append((cursor, duration))
        for gap_start, gap_end in gaps:
            cursor = gap_start
            for lower in sorted(artifact['canonical_lower_track'], key=lambda row: int(row['timeline_start_us'])):
                left = max(gap_start, int(lower['timeline_start_us']))
                right = min(gap_end, int(lower['timeline_end_us']))
                if right <= left:
                    continue
                if left != cursor:
                    raise ArrangementUnresolved(f'{slot}REDACTED_6092')
                evidence_id = next((ref['evidence_id'] for ref in artifact['candidate_refs'] if ref['evidence_id'] in evidence_catalog and evidence_catalog[ref['evidence_id']]['candidate_id'] == lower['visual_candidate_id'] and (evidence_catalog[ref['evidence_id']]['support']['visual_support_id'] == lower['visual_support_id'])), None)
                materialize(slot, left, right, lower['visual_candidate_id'], evidence_id, ('REDACTED_2773', 0, 1, 1.0), None, str(lower.get('lower_track_id', 'REDACTED_2773')), registered_lower_part=lower)
                cursor = right
                if cursor == gap_end:
                    break
            if cursor != gap_end:
                raise ArrangementUnresolved(f'{slot}REDACTED_6093')
        output[slot].sort(key=lambda row: int(row['timeline_start_us']))
        cursor = 0
        for row in output[slot]:
            if int(row['timeline_start_us']) != cursor:
                raise ArrangementUnresolved(f'{slot}REDACTED_6094')
            cursor = int(row['timeline_end_us'])
        if cursor != duration:
            raise ArrangementUnresolved(f'{slot}REDACTED_6095')
        try:
            assert_repetition_budget({'slot': slot, 'visual_selection_policy': artifact.get('visual_selection_policy'), 'visual_layout': artifact.get('visual_layout'), 'visual_program': {'spans': [*[row for row in output[slot] if not row.get('preserved_spans')], *[member for row in frozen if not row.get('authored_action') for member in row['members']]]}}, label=slot)
        except ValueError as exc:
            raise ArrangementUnresolved(f'{slot}REDACTED_6096{exc}') from exc
    return output

def arrange_deterministic_quick_cut(slots, artifacts, decisions, options_by_slot, *, duration_hints=None):
    return arrange_selected_sequence(slots, artifacts, decisions, options_by_slot, duration_hints=duration_hints)

def solve_overlay_arrangement(slots, artifacts, decisions, options_by_slot, *, binding_runs=None, deadline=None, explain=True):
    if all((artifacts[slot].get('visual_layout') == 'single_track' for slot in slots)):
        return arrange_selected_sequence(slots, artifacts, decisions, options_by_slot)
    try:
        from . import aheng_visual_options as vo
        from .aheng_program_model import BROLL_PLAYBACK_RATE_MIN, BROLL_PLAYBACK_RATE_MAX
        from .visual_diversity import continuous_visual_pair, cross_slot_aroll_reuse_allowed, visual_uses_conflict, visual_occupancy_parts
    except ImportError:
        import aheng_visual_options as vo
        from aheng_program_model import BROLL_PLAYBACK_RATE_MIN, BROLL_PLAYBACK_RATE_MAX
        from visual_diversity import continuous_visual_pair, cross_slot_aroll_reuse_allowed, visual_uses_conflict, visual_occupancy_parts
    problem = _Problem()
    contract = vo.visible_shot_duration_contract()
    minimum = int(contract['hard_min_us'])
    maximum = max((int(artifacts[slot]['audio_duration_us']) for slot in slots))
    joint = artifacts['__joint__']
    shareable = vo.catalog_food_reuse_candidates(joint)
    if binding_runs is not None:
        shareable = frozenset({*shareable, *(run['candidate'] for rows in binding_runs.values() for run in rows if run.get('cross_slot_reuse_fallback') or run.get('cross_slot_binding_shareable'))})
    proofs, reveals, source_reveals, slot_proofs = ([], [], [], {})
    frozen_by_slot = {slot: _frozen_revision_intervals(artifacts[slot], joint['candidate_catalog']) for slot in slots}
    occupancy = [*joint['predecessor_visual_reservations'], *(row for slot in slots for row in artifacts[slot]['canonical_lower_track']), *(m for slot in slots for r in frozen_by_slot[slot] for m in r['members'])]
    selected_source_counts = Counter()
    selected_nonshareable_slots = {}
    for slot in slots:
        pool = {o['visual_option_id']: o for o in options_by_slot[slot]}
        for decision in decisions.get(slot, {}).values():
            for shot in decision.get('selected_shots', []):
                option = pool[shot['visual_option_id']]
                if option['source_slice_basis'].startswith('REDACTED_2773'):
                    continue
                candidate_id = option['visual_candidate_id']
                source_key = str(joint['candidate_catalog'][candidate_id]['source_id']).replace('\\', '/').casefold()
                selected_source_counts[source_key] += 1
                if candidate_id not in shareable:
                    selected_nonshareable_slots.setdefault(source_key, set()).add(slot)
    occupied_sources = {str(r.get('source_id', r.get('source_path', ''))).replace('\\', '/').casefold() for r in occupancy}
    for slot in slots:
        artifact = artifacts[slot]
        problem.context('slot_timeline', slot=slot, timeline_range_us=[0, artifact['audio_duration_us']])
        duration = int(artifact['audio_duration_us'])
        big = 2 * duration + maximum
        pool = {r['visual_option_id']: r for r in options_by_slot[slot]}
        independent = copy.deepcopy(decisions.get(slot, {}))
        for decision in independent.values():
            decision['selected_shots'] = [r for r in decision.get('selected_shots', []) if not pool[r['visual_option_id']]['source_slice_basis'].startswith('REDACTED_2773')]
        run_artifact = {**artifact, 'semantic_time_anchors': [a for a in artifact['semantic_time_anchors'] if independent.get(a['anchor_id'], {}).get('selected_shots') or independent.get(a['anchor_id'], {}).get('playback_owner_anchor_id')]}
        runs = binding_runs[slot] if binding_runs is not None else vo._authored_runs(run_artifact, independent, pool)
        rows = []
        for run in runs:
            if run.get('preserved_interval'):
                continue
            a, b = run['selected_source_range']
            candidate = joint['candidate_catalog'][run['candidate']]
            source_key = str(candidate['source_id']).replace('\\', '/').casefold()
            elastic = True
            selected_source_start = run.get('selected_source_start_us')
            flexible_source_start = bool(run.get('source_start_flexible'))
            source_left = int(run.get('binding_source_window_start_us') if flexible_source_start and run.get('binding_source_window_start_us') is not None else a)
            source_right = int(run.get('binding_source_window_end_us') if flexible_source_start and run.get('binding_source_window_end_us') is not None else b)
            if not a <= source_left < source_right <= b:
                raise ArrangementUnresolved('REDACTED_6097')
            source_start = source_left if selected_source_start is None else selected_source_start
            if not source_left <= source_start < source_right:
                raise ArrangementUnresolved('REDACTED_6098')
            source_capacity = source_right - source_left
            origin = {'slot': slot, 'anchor_ids': run['anchor_ids'], 'candidate_ids': [run['candidate']], 'timeline_range_us': [run['semantic_start'], run['semantic_end']], 'source_range_us': [a, b]}
            problem.context('spoken_boundaries', **origin)
            start = problem.var(max(0, run['semantic_start'] - maximum), min(duration, run['semantic_end'] - 1))
            end = problem.var(max(0, run['semantic_start'] + 1), min(duration, run['semantic_end'] + maximum))
            if run.get('required_start_before_us') is not None:
                problem.context('packaging_demonstration', **origin)
                problem.row({start: 1}, hi=run['required_start_before_us'])
            if run.get('required_end_after_us') is not None:
                problem.context('packaging_demonstration', **origin)
                problem.row({end: 1}, lo=run['required_end_after_us'])
            if artifact.get('visual_revision'):
                problem.context('local_revision_scope', **origin)
                problem.row({start: 1}, lo=run['semantic_start'])
                problem.row({end: 1}, hi=run['semantic_end'])
            problem.context('broll_visible_duration', **origin)
            problem.row({end: 1, start: -1}, int(run['minimum_visible_us']), min(maximum, math.floor(source_capacity / BROLL_PLAYBACK_RATE_MIN)) if elastic else min(maximum, b - a))
            if rows:
                problem.context('broll_order', slot=slot, anchor_ids=list(dict.fromkeys([*rows[-1]['run']['anchor_ids'], *run['anchor_ids']])), candidate_ids=[rows[-1]['run']['candidate'], run['candidate']])
                problem.row({start: 1, rows[-1]['end']: -1}, lo=0)
            reference = next((r for r in artifact['candidate_refs'] if r['evidence_id'] == run['evidence_id']))
            roles = set(reference['eligible_roles']) & set(candidate.get('allowed_roles', []))
            evidence = joint['evidence_catalog'].get(run['evidence_id'], {})
            evidence_support = evidence.get('support', {}) if isinstance(evidence, dict) else {}
            if evidence_support.get('character_speaker_carrier') is True:
                problem.context('character_speaker_event_scope', **origin)
                problem.row({start: 1}, lo=run['semantic_start'])
                problem.row({end: 1}, hi=run['semantic_end'])
            free = vo._free_source_ranges(str(candidate['source_id']), [(source_left, source_right)], [r for r in occupancy if r.get('slot') != slot and (not cross_slot_aroll_reuse_allowed({'slot': slot, 'role': 'proof', 'visual_candidate_id': run['candidate']}, r, shareable))])
            problem.context('broll_source_evidence', **origin, source_id=candidate['source_id'], free_source_ranges=free)
            if selected_source_start is not None and (not flexible_source_start):
                problem.context('selected_source_start', **origin)
                source = problem.var(source_start, source_start)
                problem.context('broll_source_evidence', **origin, source_id=candidate['source_id'], free_source_ranges=free)
            elif elastic and (not flexible_source_start):
                source = problem.var(source_start, source_start)
            else:
                source = problem.var(source_left, source_right)
            selectors = []
            source_big = b - a + maximum
            fitted_end = None
            if elastic:
                rate = Fraction(str(BROLL_PLAYBACK_RATE_MIN))
                fitted_end = problem.var(source_left, source_right)
                problem.row({fitted_end: 1, source: -1}, lo=1)
                high_rate = Fraction(str(BROLL_PLAYBACK_RATE_MAX))
                problem.row({fitted_end: high_rate.denominator, source: -high_rate.denominator, end: -high_rate.numerator, start: high_rate.numerator}, hi=0)
                problem.row({fitted_end: rate.denominator, source: -rate.denominator, end: -rate.numerator, start: rate.numerator}, lo=0)
                adjustment = problem.linear_value({end: 1, start: -1, fitted_end: -1, source: 1}, -maximum, maximum)
                absolute_adjustment = problem.var(0, maximum)
                problem.row({absolute_adjustment: 1, adjustment: -1}, lo=0)
                problem.row({absolute_adjustment: 1, adjustment: 1}, lo=0)
                adjustment = absolute_adjustment
                problem.cost[adjustment] = 1
                problem.time_fit_costs.add(adjustment)
            for left, right in free:
                selected = problem.var(0, 1)
                selectors.append(selected)
                problem.row({source: 1, selected: -source_big}, lo=left - source_big)
                problem.row({fitted_end: 1, selected: source_big} if elastic else {source: 1, end: 1, start: -1, selected: source_big}, hi=right + source_big)
            problem.row({i: 1 for i in selectors}, 1, 1)
            row = {'slot': slot, 'run': run, 'start': start, 'end': end, 'source': source, 'role': 'proof' if 'proof' in roles else 'aroll', 'source_id': str(candidate['source_id']).replace('\\', '/').casefold(), 'source_left': source_left, 'source_right': source_right, 'fitted_source_end': fitted_end, 'variable_rate': elastic, **({'timeline_capacity_us': min(maximum, math.floor(source_capacity / BROLL_PLAYBACK_RATE_MIN))} if elastic else {})}
            rows.append(row)
            proofs.append(row)
        slot_proofs[slot] = rows
        rows = list(rows)
        for frozen in frozen_by_slot[slot]:
            problem.context('preserved_visual_interval', slot=slot, timeline_range_us=[frozen['timeline_start_us'], frozen['timeline_end_us']])
            start = problem.var(frozen['timeline_start_us'], frozen['timeline_start_us'])
            end = problem.var(frozen['timeline_end_us'], frozen['timeline_end_us'])
            rows.append({'slot': slot, 'start': start, 'end': end, 'frozen': True, 'run': {'anchor_ids': [], 'candidate': frozen['members'][0]['visual_candidate_id'], 'semantic_start': frozen['timeline_start_us'], 'fixed_order_group': slot}})
        rows.sort(key=lambda r: r['run']['semantic_start'])
        for left, right in zip(rows, rows[1:]):
            if left.get('frozen') or right.get('frozen'):
                problem.context('preserved_visual_boundary', slot=slot, anchor_ids=[*left['run']['anchor_ids'], *right['run']['anchor_ids']])
                problem.row({right['start']: 1, left['end']: -1}, lo=0)
        problem.context('timeline_endpoints', slot=slot, timeline_range_us=[0, duration])
        zero, finish = (problem.var(0, 0), problem.var(duration, duration))
        starts, ends = ([r['start'] for r in rows], [r['end'] for r in rows])
        position_groups = [[row] for row in rows]
        gaps = [(zero if i == 0 else ends[i - 1], finish if i == len(rows) else starts[i]) for i in range(len(rows) + 1)]
        lower = sorted(artifact['canonical_lower_track'], key=lambda r: r['timeline_start_us'])
        groups = []
        for row in lower:
            if groups and continuous_visual_pair(groups[-1][-1], row):
                groups[-1].append(row)
            else:
                groups.append([row])
        allowed = allowed_lower_reveal_ranges(artifact, list(pool.values()), decisions.get(slot, {}))
        forbidden = [(0, duration)] if not allowed else []
        cursor = 0
        for left, right in allowed:
            if cursor < left:
                forbidden.append((cursor, left))
            cursor = max(cursor, right)
        if cursor < duration and allowed:
            forbidden.append((cursor, duration))
        for gap_index, (start, end) in enumerate(gaps):
            bordering = [row for i in (gap_index - 1, gap_index) if 0 <= i < len(rows) for row in position_groups[i]]
            gap_origin = {'slot': slot, 'gap_index': gap_index, 'anchor_ids': list(dict.fromkeys((a for r in bordering for a in r['run']['anchor_ids']))), 'candidate_ids': [r['run']['candidate'] for r in bordering]}
            for left, right in forbidden:
                if problem.upper[end] <= left or problem.lower[start] >= right:
                    continue
                problem.context('lower_evidence_coverage', **gap_origin, timeline_range_us=[left, right])
                a = problem.maximum(start, left, big)
                b = problem.minimum(end, right, big)
                problem.row({b: 1, a: -1}, hi=0)
            for group in groups:
                left, right = (int(group[0]['timeline_start_us']), int(group[-1]['timeline_end_us']))
                if problem.upper[end] <= left or problem.lower[start] >= right or (not any((a < right and left < b for a, b in allowed))):
                    continue
                problem.context('optional_aroll_exposure', **gap_origin, timeline_range_us=[left, right], playback_instance_ids=list(dict.fromkeys((r.get('playback_instance_id') for r in group))), lower_candidate_ids=list(dict.fromkeys((r['visual_candidate_id'] for r in group))))
                exposure_maximum = right - left if all((row.get('carrier_kind') == 'original_event_carrier' for row in group)) else maximum
                reveal_minimum = 1 if artifact.get('visual_layout') == 'single_track' and all((row.get('carrier_kind') == 'original_event_carrier' for row in group)) else minimum
                a, b, visible = problem.intersect(start, end, left, right, big, reveal_minimum, exposure_maximum)
                reveals.append({'slot': slot, 'start': a, 'end': b, 'visible': visible, 'group': group, 'gap': gap_index})
                for part in group:
                    pl, pr = (int(part['timeline_start_us']), int(part['timeline_end_us']))
                    if problem.upper[end] <= pl or problem.lower[start] >= pr or (not any((a < pr and pl < b for a, b in allowed))):
                        continue
                    predecessor_conflicts = [other for other in joint['predecessor_visual_reservations'] if visual_uses_conflict(part, other, shareable)]
                    pa = problem.minimum(problem.maximum(start, pl, big), pr, big)
                    pb = problem.maximum(problem.minimum(end, pr, big), pl, big)
                    active = problem.var(0, 1)
                    problem.row({pb: 1, pa: -1, active: -big}, lo=1 - big)
                    problem.row({pb: 1, pa: -1, active: -big}, hi=0)
                    source_reveals.append({'slot': slot, 'part': part, 'active': active, 'timeline_start': pa, 'timeline_end': pb, 'start': problem.mapped_source(pa, part), 'end': problem.mapped_source(pb, part)})
                    current = source_reveals[-1]
                    for previous in predecessor_conflicts:
                        for previous_part in visual_occupancy_parts(previous):
                            if not visual_uses_conflict(part, previous_part, shareable):
                                continue
                            problem.context('predecessor_source_exclusion', **gap_origin, predecessor=previous_part)
                            problem.either([({active: 1}, 0, 0), ({current['end']: 1}, float('REDACTED_5363'), int(previous_part['source_start_us'])), ({current['start']: 1}, int(previous_part['source_end_us']), float('inf'))])
    for row in proofs:
        if row['fitted_source_end'] is None:
            row['fitted_source_end'] = problem.linear_value({row['source']: 1, row['end']: 1, row['start']: -1}, row['source_left'], row['source_right'])
    for i, left in enumerate(proofs):
        for right in proofs[i + 1:]:
            if left['source_id'] != right['source_id']:
                continue
            if left['slot'] != right['slot']:
                pending = [r for r in (left, right) if r['run'].get('group_selection_order') is not None]
                if not pending:
                    continue
                latest = max(pending, key=lambda r: r['run']['group_selection_order'])
                if latest['run'].get('cross_slot_reuse_fallback'):
                    continue
            problem.context('proof_source_exclusion', slots=[left['slot'], right['slot']], owners=[{'slot': r['slot'], 'anchor_ids': r['run']['anchor_ids'], 'candidate_ids': [r['run']['candidate']]} for r in (left, right)], source_id=left['source_id'])
            _assert_fixed_source_prefix_pair(left, right, binding=binding_runs is not None, constraint_id=problem.scope)
            if all((r['run'].get('selected_source_start_us') is not None and (not r['run'].get('source_start_flexible')) for r in (left, right))):
                earlier, later = sorted((left, right), key=lambda r: r['run']['selected_source_start_us'])
                problem.row({earlier['fitted_source_end']: 1}, hi=later['run']['selected_source_start_us'])
                capacity = later['run']['selected_source_start_us'] - earlier['run']['selected_source_start_us']
                earlier['source_duration_cap_us'] = min(earlier.get('source_duration_cap_us', maximum), capacity)
                continue
            order = problem.var(0, 1)
            big = max(left['source_right'], right['source_right']) - min(left['source_left'], right['source_left']) + maximum
            problem.row({left['fitted_source_end']: 1, right['source']: -1, order: big}, hi=big)
            problem.row({right['fitted_source_end']: 1, left['source']: -1, order: -big}, hi=0)
    repetition_exposures_by_slot = {}
    for slot in slots:
        slot_rows = slot_proofs[slot]
        repeated_owners = [row for row in slot_rows if any((other is not row and row['source_id'] == other['source_id'] and (row['source_left'] < other['source_right']) and (other['source_left'] < row['source_right']) for other in slot_rows)) or any((other['slot'] == slot and str(other['part']['source_id']).replace('\\', '/').casefold() == row['source_id'] and (row['source_left'] < other['part']['source_end_us']) and (other['part']['source_start_us'] < row['source_right']) for other in source_reveals)) or any((str(m.get('source_id', m.get('source_path', ''))).replace('\\', '/').casefold() == row['source_id'] and row['source_left'] < m['source_end_us'] and (m['source_start_us'] < row['source_right']) for f in frozen_by_slot[slot] for m in f['members']))]
        problem.context('repeated_visible_time_budget', slot=slot, maximum_ratio='0', owners=[{'slot': slot, 'anchor_ids': r['run']['anchor_ids'], 'candidate_ids': [r['run']['candidate']]} for r in repeated_owners])
        exposures, continuity = ([], [])
        for row in slot_rows:
            source_end = row['fitted_source_end']
            exposures.append({'source_id': row['source_id'], 'source_start': row['source'], 'source_end': source_end, 'timeline_start': row['start'], 'timeline_end': row['end'], 'variable_rate': row['variable_rate'], 'role': row['role'], 'visual_candidate_id': row['run']['candidate'], 'semantic_anchor_ids': copy.deepcopy(row['run']['anchor_ids'])})
            composition = row['run'].get('composition') or {}
            continuity.append({**exposures[-1], 'role': row['role'], 'anchor_ids': row['run']['anchor_ids'], 'composition_unknown': row['run'].get('composition') is None, 'clip_settings': {'scale_x': composition['scale'], 'scale_y': composition['scale'], 'transform_x': composition['transform_x'], 'transform_y': composition['transform_y']} if composition else {}})
        for row in source_reveals:
            if row['slot'] != slot:
                continue
            exposures.append({'source_id': str(row['part']['source_id']).replace('\\', '/').casefold(), 'source_start': row['start'], 'source_end': row['end'], 'timeline_start': row['timeline_start'], 'timeline_end': row['timeline_end'], 'mapping': row['part'], 'role': 'speaker_anchor', 'visual_candidate_id': row['part'].get('visual_candidate_id'), 'semantic_anchor_ids': [a['anchor_id'] for a in artifacts[slot]['semantic_time_anchors'] if a['timeline_start_us'] < row['part']['timeline_end_us'] and row['part']['timeline_start_us'] < a['timeline_end_us']]})
            continuity.append({**exposures[-1], 'role': 'speaker_anchor', 'clip_settings': row['part'].get('clip_settings', {}), 'playback_instance_id': row['part'].get('playback_instance_id'), 'anchor_ids': [a['anchor_id'] for a in artifacts[slot]['semantic_time_anchors'] if a['timeline_start_us'] < row['part']['timeline_end_us'] and row['part']['timeline_start_us'] < a['timeline_end_us']]})
        for frozen in frozen_by_slot[slot]:
            for member in frozen['members']:
                exposures.append({'source_id': str(member.get('source_id') or member.get('source_path') or '').replace('\\', '/').casefold(), **{name: problem.var(member[field], member[field]) for name, field in (('source_start', 'source_start_us'), ('source_end', 'source_end_us'), ('timeline_start', 'timeline_start_us'), ('timeline_end', 'timeline_end_us'))}, 'mapping': member, 'role': member['role'], 'visual_candidate_id': member.get('visual_candidate_id'), 'semantic_anchor_ids': copy.deepcopy(member.get('semantic_anchor_ids', []))})
                continuity.append({**exposures[-1], 'role': member['role'], 'anchor_ids': [], 'clip_settings': member.get('clip_settings', {}), 'playback_instance_id': member.get('playback_instance_id')})
        problem.repeated_visible_time(exposures, int(artifacts[slot]['audio_duration_us']))
        repetition_exposures_by_slot[slot] = exposures
        _continuous_exposure_limits(problem, continuity, slot, int(artifacts[slot]['audio_duration_us']), maximum)
    if binding_runs is not None:
        _seed_bound_overlay_hint(problem, slots, artifacts, decisions, options_by_slot, slot_proofs, minimum, maximum)
    problem.scope = 'physical'
    problem.interval_groups = [('timeline', [(r['start'], r['end'], r['source']) for r in rows]) for rows in slot_proofs.values() if rows]
    try:
        values = problem.solve(binding=binding_runs is not None, deadline=deadline, explain=explain)
    except ArrangementInfeasible as exc:
        fixed_repetition_diagnostics = {}
        if problem.hint_completion_info.get('completion_mode') == 'fixed_physical_hint_auxiliary_solve':
            for slot, exposures in repetition_exposures_by_slot.items():
                try:
                    repeated = _repetition_report_from_exposures(exposures, problem.partial_hint_values)
                except (KeyError, TypeError, ValueError) as error:
                    fixed_repetition_diagnostics[slot] = {'error': type(error).__name__, 'message': str(error)}
                    continue
                fixed_repetition_diagnostics[slot] = {key: copy.deepcopy(repeated.get(key)) for key in ('visible_duration_us', 'repeated_duration_us', 'repeated_ratio', 'maximum_ratio', 'repeated_timeline_ranges_us', 'passed')}
                if repeated.get('passed'):
                    continue
                certificate = _repetition_repair_certificate(slot, repeated, artifact=artifacts[slot], binding=binding_runs is not None)
                if certificate is not None:
                    exc = ArrangementInfeasible(certificate)
                    break
        if fixed_repetition_diagnostics:
            exc.certificate.setdefault('fixed_proposal_repetition_diagnostics', fixed_repetition_diagnostics)
        core = exc.certificate['constraint_core']
        identities = {str(x) for row in core for x in row.get('playback_instance_ids', [])}
        parts = {str(r.get('playback_instance_id')): r for slot in slots for r in artifacts[slot]['canonical_lower_track']}
        exc.certificate['conflicting_lower_instances'] = [{k: part.get(k) for k in ('slot', 'playback_instance_id', 'visual_candidate_id', 'source_id', 'source_start_us', 'source_end_us', 'timeline_start_us', 'timeline_end_us')} for identity, part in sorted(parts.items()) if identity in identities]
        affected = {}
        for row in core:
            for owner in [row, *row.get('owners', [])]:
                slot = owner.get('slot')
                if slot not in artifacts:
                    continue
                ids = owner.get('anchor_ids', [])
                if not ids and owner.get('timeline_range_us'):
                    a, b = owner['timeline_range_us']
                    ids = [r['anchor_id'] for r in artifacts[slot]['semantic_time_anchors'] if r['timeline_start_us'] < b and a < r['timeline_end_us']]
                for aid in ids:
                    mapped = decisions.get(slot, {}).get(aid, {}).get('playback_owner_anchor_id') or aid
                    affected.setdefault(slot, set()).add(mapped)
        exc.certificate['affected_anchors'] = {slot: sorted(ids) for slot, ids in affected.items()}
        raise ArrangementInfeasible(exc.certificate) from None
    output = {slot: [{k: copy.deepcopy(v) for k, v in frozen.items() if k != 'members'} for frozen in frozen_by_slot[slot]] for slot in slots}

    def option_for(slot, candidate_id, evidence_id, start, end, source_slice, composition, selected_id, *, registered_lower_part=None):
        artifact = artifacts[slot]
        refs = [r for r in artifact['candidate_refs'] if r['evidence_id'] == evidence_id and joint['evidence_catalog'][evidence_id]['candidate_id'] == candidate_id]
        if refs:
            evidence = joint['evidence_catalog'][refs[0]['evidence_id']]
            support = {**evidence['support'], 'eligible_roles': refs[0]['eligible_roles']}
            candidate = joint['candidate_catalog'][candidate_id]
        elif registered_lower_part is not None:
            part = registered_lower_part
            if str(part.get('visual_candidate_id', '')) != candidate_id or str(part.get('visual_support_id', '')) == '' or str(part.get('source_id', '')) == '':
                raise ArrangementUnresolved('REDACTED_6099')
            roles = ['aroll', 'speaker_base']
            support = {'visual_support_id': str(part['visual_support_id']), 'source_start_us': int(part['source_start_us']), 'source_end_us': int(part['source_end_us']), 'visible_evidence': 'REDACTED_6061', 'allowed_roles': roles, 'eligible_roles': roles}
            candidate = {'candidate_id': candidate_id, 'source_id': str(part['source_id']), 'allowed_roles': roles, 'proof_tags': []}
        else:
            raise ArrangementUnresolved('REDACTED_6099')
        result = vo._option_for_slice(slot, 0, len(output[slot]), start, end, vo._event_ids_for_window({'segments': artifact['audio_segments']}, start, end), support, candidate, source_slice, artifact['canonical_lower_track'], artifact['semantic_time_anchors'], lower_parts_override=[] if not source_slice[0].startswith('REDACTED_2773') else None)
        if result is None:
            raise ArrangementUnresolved('REDACTED_6100')
        result.update(slot=slot, role='speaker_anchor' if result['source_slice_basis'].startswith('REDACTED_2773') else result['visual_role'], composition=copy.deepcopy(composition), selected_catalog_option_id=selected_id)
        output[slot].append(result)
    for row in proofs:
        run = row['run']
        start, end, source = (values[row[k]] for k in ('start', 'end', 'source'))
        source_end = values[row['fitted_source_end']] if row['fitted_source_end'] is not None else source + end - start
        option_for(row['slot'], run['candidate'], run['evidence_id'], start, end, ('REDACTED_6101', source, source_end, (source_end - source) / (end - start)), run['composition'], run['selected_option_id'])
        output[row['slot']][-1]['multi_dish_fast_cut'] = run['multi_dish_fast_cut']
        output[row['slot']][-1]['selection_anchor_ids'] = list(run['anchor_ids'])
    for row in reveals:
        if not values[row['visible']]:
            continue
        start, end = (values[row['start']], values[row['end']])
        for part in row['group']:
            left, right = (max(start, part['timeline_start_us']), min(end, part['timeline_end_us']))
            if left >= right:
                continue
            pool = options_by_slot[row['slot']]
            catalog = next((o for o in pool if o['source_slice_basis'].startswith('REDACTED_2773') and o['visual_candidate_id'] == part['visual_candidate_id'] and (o['visual_support_id'] == part['visual_support_id']) and any((a <= left < right <= b for a, b in o['visible_timeline_ranges_us']))), None)
            if catalog is None:
                evidence_id = next((ref['evidence_id'] for ref in artifacts[row['slot']]['candidate_refs'] if ref['evidence_id'] in joint['evidence_catalog'] and joint['evidence_catalog'][ref['evidence_id']]['candidate_id'] == part['visual_candidate_id'] and (joint['evidence_catalog'][ref['evidence_id']]['support'].get('visual_support_id') == part['visual_support_id'])), None)
                registered_lower_part = part
                if evidence_id is None:
                    evidence_id = 'REDACTED_6102' + str(part.get('lower_track_id') or part.get('playback_instance_id') or part['visual_support_id'])
                selected_id = str(part.get('lower_track_id') or part.get('playback_instance_id') or 'REDACTED_2773')
            else:
                evidence_id = catalog['evidence_id']
                selected_id = catalog['visual_option_id']
                registered_lower_part = None
            option_for(row['slot'], part['visual_candidate_id'], evidence_id, left, right, ('REDACTED_2773', 0, 1, 1.0), None, selected_id, registered_lower_part=registered_lower_part)
    for slot in slots:
        output[slot].sort(key=lambda r: r['timeline_start_us'])
        actual_rows = sorted([*[m for r in frozen_by_slot[slot] for m in r['members']], *[r for r in output[slot] if not r.get('preserved_spans')]], key=lambda r: r['timeline_start_us'])
        try:
            from scripts.aheng_visual_repetition import repetition_report
        except ImportError:
            from aheng_visual_repetition import repetition_report
        try:
            repeated = repetition_report({'slot': slot, 'media_reuse_permission': artifacts[slot].get('media_reuse_permission'), 'visual_selection_policy': artifacts[slot].get('visual_selection_policy'), 'visual_layout': artifacts[slot].get('visual_layout'), 'visual_program': {'spans': actual_rows}})
        except ValueError as exc:
            raise ArrangementUnresolved('REDACTED_6103' + str(exc)) from exc
        if not repeated['passed']:
            certificate = _repetition_repair_certificate(slot, repeated, artifact=artifacts[slot], binding=binding_runs is not None)
            if certificate is not None:
                raise ArrangementInfeasible(certificate)
            raise ArrangementUnresolved(f"REDACTED_6103{slot}REDACTED_6104{repeated['maximum_ratio']:REDACTED_6105}REDACTED_257{repeated['repeated_duration_us']}/{repeated['visible_duration_us']}REDACTED_6106{repeated['repeated_timeline_ranges_us']}REDACTED_6107" + json.dumps([{key: row.get(key) for key in ('visual_index', 'visual_candidate_id', 'semantic_anchor_ids', 'timeline_start_us', 'timeline_end_us', 'repeated_timeline_ranges_us', 'repeated_duration_us')} for row in repeated.get('repeated_uses', [])], ensure_ascii=False, separators=(',', ':')))
        cursor = 0
        for row in output[slot]:
            if row['timeline_start_us'] != cursor:
                raise ArrangementUnresolved('REDACTED_6108')
            cursor = row['timeline_end_us']
        if cursor != artifacts[slot]['audio_duration_us']:
            raise ArrangementUnresolved('REDACTED_6109')
        identities = []
        for row in actual_rows:
            if 'source_slice_basis' not in row:
                identities.append(row)
                continue
            composition = row.get('composition') or {}
            identities.append({**row, 'role': 'speaker_anchor' if row['source_slice_basis'].startswith('REDACTED_2773') else row['visual_role'], 'clip_settings': {'scale_x': composition['scale'], 'scale_y': composition['scale'], 'transform_x': composition['transform_x'], 'transform_y': composition['transform_y']} if composition else {}})
        first = 0
        for index in range(1, len(identities) + 1):
            if index < len(identities) and continuous_visual_pair(identities[index - 1], identities[index]):
                continue
            exposure = identities[index - 1]['timeline_end_us'] - identities[first]['timeline_start_us']
            chain = identities[first:index]
            synchronous_original = bool(chain) and all((str(row.get('source_slice_basis', '')).startswith('REDACTED_2773') and row.get('canonical_lower_parts') and all((part.get('carrier_kind') == 'original_event_carrier' for part in row['canonical_lower_parts'])) for row in chain))
            visual_anchors = artifacts[slot].get('semantic_time_anchors', [])
            authored_visual_clock = bool(visual_anchors) and all((row.get('timing_source') == 'authored_visual_segment_not_speech' for row in visual_anchors))
            independent_minimum = 33334 if authored_visual_clock else 800000 if all((row.get('multi_dish_fast_cut') for row in chain)) else 1000000
            minimum = contract['hard_min_us'] if synchronous_original else independent_minimum
            if exposure < minimum or (contract['hard_max_us'] is not None and exposure > contract['hard_max_us']):
                raise ArrangementUnresolved('REDACTED_6110')
            first = index
    actual = [r for slot in slots for r in output[slot] if not r.get('preserved_spans')]
    actual.extend((m for slot in slots for r in frozen_by_slot[slot] for m in r['members']))
    for i, row in enumerate(actual):
        for prior in [*actual[:i], *joint['predecessor_visual_reservations']]:
            if visual_uses_conflict(row, prior, shareable):
                keys = ('slot', 'visual_candidate_id', 'timeline_start_us', 'timeline_end_us', 'source_start_us', 'source_end_us', 'playback_instance_id')
                raise ArrangementUnresolved('REDACTED_6111' + json.dumps([{k: r.get(k) for k in keys} for r in (prior, row)], ensure_ascii=False))
    if binding_runs is not None:
        return {'proof': 'compiled_visible_timeline', 'slots': output}
    return output
