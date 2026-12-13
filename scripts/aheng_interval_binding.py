from __future__ import annotations
import copy
from fractions import Fraction
try:
    from .visual_framing import food_framing_rank
    from .aheng_visual_repetition import merged_ranges
    from .aheng_stage_contracts import StageContractError
    from .aheng_program_model import MEDIA_BOUNDARY_TOLERANCE_US, BROLL_PLAYBACK_RATE_MIN, picture_display_capacity_us, picture_source_duration_bounds_us, fit_picture_durations, fit_picture_sources
except ImportError:
    from visual_framing import food_framing_rank
    from aheng_visual_repetition import merged_ranges
    try:
        from scripts.aheng_stage_contracts import StageContractError
    except ImportError:
        from aheng_stage_contracts import StageContractError
    from aheng_program_model import MEDIA_BOUNDARY_TOLERANCE_US, BROLL_PLAYBACK_RATE_MIN, picture_display_capacity_us, picture_source_duration_bounds_us, fit_picture_durations, fit_picture_sources

def _subtract(left, right, occupied):
    cursor = left
    for a, b in merged_ranges(occupied):
        if b <= cursor:
            continue
        if a >= right:
            break
        if a > cursor:
            yield (cursor, min(a, right))
        cursor = max(cursor, b)
    if cursor < right:
        yield (cursor, right)

def _interval_gap(group, message, remaining_us, *, occupied=(), failure_kind='direct_binding_physical_gap', material_set_infeasible_proven=False, proof='', approved_visible_upper_bound_us=None, approved_slot_visible_upper_bound_us=None, required_slot_duration_us=None):
    error = StageContractError(message)
    slot, anchor = group['key']
    error.certificate = {'failure_kind': failure_kind, 'message': message, 'current_selection_infeasible_proven': bool(proof), 'material_set_infeasible_proven': bool(material_set_infeasible_proven), 'local_visual_gaps': {slot: {anchor: {'reason': message, 'remaining_duration_us': max(0, remaining_us), 'occupied_source_ranges': list(occupied), 'visual_candidate_ids': sorted({r['visual_candidate_id'] for r in group['rows']})}}}}
    if proof:
        error.certificate['proof'] = proof
    if approved_visible_upper_bound_us is not None:
        error.certificate['local_visual_gaps'][slot][anchor].update({'approved_visible_upper_bound_us': int(approved_visible_upper_bound_us), 'required_duration_us': int(group['duration_us'])})
    if approved_slot_visible_upper_bound_us is not None:
        error.certificate['local_visual_gaps'][slot][anchor].update({'approved_slot_visible_upper_bound_us': int(approved_slot_visible_upper_bound_us), 'required_slot_duration_us': int(required_slot_duration_us)})
    return error

def remaining_group_choices(options, *, group_windows=None, history=(), slot=None):
    options = list(options)
    windows = {}
    if group_windows is None:
        group_windows = [(play['source_id'], play['group_window_start_us'], play['group_window_end_us']) for _score, play in options]
    for source, left, right in group_windows:
        windows.setdefault(str(source).replace('\\', '/').casefold(), []).append((left, right))
    components = {(source, a, b) for source, rows in windows.items() for a, b in merged_ranges(rows)}
    membership = []
    for score, play in options:
        source = play['source_id'].replace('\\', '/').casefold()
        component = next((key for key in components if key[0] == source and key[1] <= play['group_window_start_us'] and (play['group_window_end_us'] <= key[2])))
        membership.append((component, score, play))
    remaining = set(components)
    other_used = set()
    for prior in history:
        source = str(prior['source_id']).replace('\\', '/').casefold()
        touched = {key for key in components if key[0] == source and int(prior['source_start_us']) < key[2] and (key[1] < int(prior['source_end_us']))}
        if not touched:
            continue
        if not remaining:
            remaining = set(components)
        remaining.difference_update(touched)
        if prior.get('slot') != slot:
            other_used.update(touched)
    playable = {component for component, _score, _play in membership}
    eligible = remaining & playable
    if not eligible:
        eligible = playable
    return [(score, {**play, 'cross_slot_reuse_fallback': component in other_used}) for component, score, play in membership if component in eligible]

def _bind_source_intervals_once(groups, maximum_us, occupied_plays=(), original_plays=(), minimum_visible_duration_by_slot=None, guaranteed_lower_ranges_by_slot=None, visual_history=(), priority_anchors=()):
    groups = [{**group} for group in groups]
    minimum_visible_duration_by_slot = minimum_visible_duration_by_slot or {}
    guaranteed_lower_ranges_by_slot = guaranteed_lower_ranges_by_slot or {}
    used = {}
    fixed_used = {}
    occupancy_anchors = {}
    preferred = {}
    original = {}
    for play in original_plays:
        original.setdefault(play['source_id'].replace('\\', '/').casefold(), []).append((play['slot'], play['source_start_us'], play['source_end_us']))
    for play in occupied_plays:
        source_key = play['source_id'].replace('\\', '/').casefold()
        occupancy = (play['slot'], play['source_start_us'], play['source_end_us'], play['visual_candidate_id'])
        used.setdefault(source_key, []).append(occupancy)
        fixed_used.setdefault(source_key, []).append(occupancy)
        owner_ids = {str(value) for value in [*play.get('selection_anchor_ids', []), play.get('anchor_id')] if value}
        if owner_ids:
            occupancy_anchors.setdefault((source_key, *occupancy), set()).update(owner_ids)
        if play.get('preferred_end_us', play['source_end_us']) > play['source_end_us']:
            preferred.setdefault(play['source_id'].replace('\\', '/').casefold(), []).append((play['slot'], play['source_end_us'], play['preferred_end_us']))
    history = {}
    for play in visual_history:
        source = str(play['source_id']).replace('\\', '/').casefold()
        history.setdefault(source, []).append((play['slot'], int(play['source_start_us']), int(play['source_end_us'])))
    use_sequence = [*visual_history, *occupied_plays]
    result = {}
    minimum_rate = Fraction(str(BROLL_PLAYBACK_RATE_MIN))
    framing_rank = {id(row): food_framing_rank(row) for group in groups for row in group['rows']}
    exclusive_source_pressure = {}
    for pending_group in groups:
        by_source = {}
        for pending_row in pending_group['rows']:
            for source, left, right in pending_row.get('physical_source_ranges', []):
                by_source.setdefault(str(source).replace('\\', '/').casefold(), []).append((int(left), int(right)))
        if len(by_source) != 1:
            continue
        source, ranges = next(iter(by_source.items()))
        exclusive_source_pressure.setdefault(source, []).append((pending_group['key'], merged_ranges(ranges)))

    def approved_source_union(selected_groups):
        ranges_by_source = {}
        for group in selected_groups:
            allowed = group.get('paragraph_options')
            allowed = set(allowed) if allowed is not None else None
            if allowed is not None:
                allowed.update((option_id for subject in group.get('subject_options', []) for option_id in subject.get('visual_option_ids', [])))
            for row in group['rows']:
                regions = row.get('physical_source_options') or [{'source_range': region} for region in row.get('physical_source_ranges', [])]
                for region in regions:
                    if allowed is not None and region.get('visual_option_id') not in allowed:
                        continue
                    source, left, right = region['source_range']
                    ranges_by_source.setdefault(str(source).replace('\\', '/').casefold(), []).append((int(left), int(right)))
        return ranges_by_source

    def approved_visible_upper_bound(selected_groups):
        ranges_by_source = approved_source_union(selected_groups)
        source_capacity = sum((right - left for ranges in ranges_by_source.values() for left, right in merged_ranges(ranges)))
        if not source_capacity:
            return 0
        maximum_plays = sum((max(1, int(group['duration_us']) // int(group.get('hard_minimum_us', 1000000))) for group in selected_groups))
        return picture_display_capacity_us(source_capacity) + MEDIA_BOUNDARY_TOLERANCE_US * max(0, maximum_plays - 1)

    def approved_play_count_upper_bound(group):
        allowed = group.get('paragraph_options')
        allowed = set(allowed) if allowed is not None else None
        if allowed is not None:
            allowed.update((option_id for subject in group.get('subject_options', []) for option_id in subject.get('visual_option_ids', [])))
        capacities = []
        for row in group['rows']:
            options = row.get('physical_source_options') or [{'source_range': region} for region in row.get('physical_source_ranges', [])]
            for option in options:
                if allowed is not None and option.get('visual_option_id') not in allowed:
                    continue
                _source, left, right = option['source_range']
                capacities.append(min(picture_display_capacity_us(int(maximum_us)), picture_display_capacity_us(int(right) - int(left))))
        hard_minimum = int(group.get('hard_minimum_us', 1000000))
        maximum_play_count = max(1, int(group['duration_us']) // hard_minimum)
        return (sum(sorted(capacities, reverse=True)[:maximum_play_count]), maximum_play_count)
    approved_unions_by_group = {group['key']: {source: merged_ranges(ranges) for source, ranges in approved_source_union([group]).items()} for group in groups}
    pending_source_pressure = {}
    for pending_group in groups:
        for source, ranges in approved_source_union([pending_group]).items():
            pending_source_pressure.setdefault(source, []).append((pending_group['key'], merged_ranges(ranges)))
    slot_capacity_gaps = {}
    for slot in sorted({str(group['key'][0]) for group in groups}):
        explicit_visible_requirement = int(minimum_visible_duration_by_slot.get(slot, 0) or 0)
        if explicit_visible_requirement <= 0 or guaranteed_lower_ranges_by_slot.get(slot):
            continue
        slot_groups = [group for group in groups if str(group['key'][0]) == slot and group.get('cover_full') and (not group.get('carrier_backed'))]
        if not slot_groups:
            continue
        visible_upper_bound = approved_visible_upper_bound(slot_groups)
        grouped_duration = sum((int(group['duration_us']) for group in slot_groups))
        if grouped_duration != explicit_visible_requirement:
            continue
        required_duration = explicit_visible_requirement
        if visible_upper_bound >= required_duration:
            continue
        representative = min(slot_groups, key=lambda group: (len(approved_unions_by_group.get(group['key'], {})), tuple(group['key'])))
        slot_capacity_gaps.setdefault(slot, {})[str(representative['key'][1])] = {'reason': 'REDACTED_3496', 'remaining_duration_us': required_duration - visible_upper_bound, 'occupied_source_ranges': [], 'visual_candidate_ids': sorted({str(row['visual_candidate_id']) for row in representative['rows']}), 'approved_slot_visible_upper_bound_us': visible_upper_bound, 'required_slot_duration_us': required_duration}
    if slot_capacity_gaps:
        error = StageContractError('REDACTED_3497')
        error.certificate = {'failure_kind': 'selected_picture_capacity_insufficient', 'message': str(error), 'current_selection_infeasible_proven': True, 'material_set_infeasible_proven': False, 'local_visual_gaps': slot_capacity_gaps, 'proof': 'approved_slot_source_union_visible_upper_bound'}
        raise error

    def gap(group, message, remaining):
        sources = {str(region[0]).replace('\\', '/').casefold() for row in group['rows'] for region in row.get('physical_source_ranges', [])}
        occupied = []
        for source in sorted(sources):
            for slot, a, b, candidate in used.get(source, []):
                if slot != group['key'][0]:
                    continue
                row = {'slot': slot, 'source_id': source, 'source_start_us': a, 'source_end_us': b, 'visual_candidate_id': candidate}
                owner_ids = sorted(occupancy_anchors.get((source, slot, a, b, candidate), set()))
                if owner_ids:
                    row['selection_anchor_ids'] = owner_ids
                occupied.append(row)
        failure_kind = 'direct_binding_physical_gap'
        proven = False
        proof = ''
        upper_bound = None
        maximum_play_count = None
        slot_upper_bound = None
        slot_required = None
        if group.get('cover_full') and (not group.get('carrier_backed')):
            upper_bound = approved_visible_upper_bound([group])
            if upper_bound < int(group['duration_us']):
                failure_kind = 'selected_picture_capacity_insufficient'
                proof = 'approved_source_union_visible_upper_bound'
            else:
                play_bound, maximum_play_count = approved_play_count_upper_bound(group)
                if play_bound < int(group['duration_us']):
                    failure_kind = 'selected_picture_capacity_insufficient'
                    proof = 'approved_play_count_visible_upper_bound'
                    upper_bound = play_bound
            if not proof:
                slot_groups = [candidate for candidate in groups if candidate['key'][0] == group['key'][0] and candidate.get('cover_full') and (not candidate.get('carrier_backed'))]
                slot_upper_bound = approved_visible_upper_bound(slot_groups)
                slot_required = sum((int(candidate['duration_us']) for candidate in slot_groups))
                if slot_upper_bound < slot_required:
                    failure_kind = 'selected_picture_capacity_insufficient'
                    proof = 'approved_slot_source_union_visible_upper_bound'
                else:
                    source_sets = {candidate['key']: frozenset(approved_unions_by_group[candidate['key']]) for candidate in slot_groups}
                    for source_set in sorted(set(source_sets.values()), key=lambda value: (len(value), sorted(value))):
                        if not source_sets[group['key']] <= source_set:
                            continue
                        shared = [candidate for candidate in slot_groups if source_sets[candidate['key']] <= source_set]
                        required = sum((int(candidate['duration_us']) for candidate in shared))
                        available = approved_visible_upper_bound(shared)
                        if available >= required:
                            continue
                        error = _interval_gap(group, message, remaining, occupied=occupied, failure_kind='selected_picture_capacity_insufficient', proof='approved_shared_source_union_visible_upper_bound')
                        error.certificate['shared_capacity'] = {'slot': group['key'][0], 'anchor_ids': [candidate['key'][1] for candidate in shared], 'required_duration_us': required, 'approved_visible_upper_bound_us': available, 'source_ranges': {source: merged_ranges(ranges) for source, ranges in approved_source_union(shared).items()}}
                        for candidate in shared:
                            error.certificate['local_visual_gaps'][group['key'][0]][candidate['key'][1]] = {'reason': 'REDACTED_3498', 'remaining_duration_us': required - available, 'visual_candidate_ids': sorted({row['visual_candidate_id'] for row in candidate['rows']}), 'occupied_source_ranges': []}
                        return error
        error = _interval_gap(group, message, remaining, occupied=occupied, failure_kind=failure_kind, material_set_infeasible_proven=proven, proof=proof, approved_visible_upper_bound_us=upper_bound if proof in {'approved_source_union_visible_upper_bound', 'approved_play_count_visible_upper_bound'} else None, approved_slot_visible_upper_bound_us=slot_upper_bound if proof == 'approved_slot_source_union_visible_upper_bound' else None, required_slot_duration_us=slot_required)
        if proof == 'approved_play_count_visible_upper_bound':
            error.certificate['local_visual_gaps'][group['key'][0]][group['key'][1]]['maximum_play_count'] = maximum_play_count
        return error

    def raw_choices(group, remaining, remaining_count, required=None, exact_duration=None, allowed_options=None):
        minimum = group['minimum_us']
        for rank, row in enumerate(group['rows']):
            cid = row['visual_candidate_id']
            if required is not None and cid != required:
                continue
            regions = row.get('physical_source_options') or [{'source_range': region} for region in row.get('physical_source_ranges', [])]
            for region in regions:
                if allowed_options is not None and region.get('visual_option_id') not in allowed_options:
                    continue
                source, left, right = region['source_range']
                source = str(source).replace('\\', '/').casefold()
                previous = used.get(source, [])
                fixed_previous = fixed_used.get(source, [])
                other = merged_ranges([(a, b) for owner, a, b, _ in previous if owner != group['key'][0]] + [(a, b) for owner, a, b in history.get(source, []) if owner != group['key'][0]])
                same = [(a, b) for slot, a, b, _ in previous if slot == group['key'][0]]
                fixed_same = [(a, b) for slot, a, b, _ in fixed_previous if slot == group['key'][0]]
                fixed_free = list(_subtract(int(left), int(right), fixed_same))
                preferred_same = [(a, b) for slot, a, b in [*preferred.get(source, []), *original.get(source, [])] if slot == group['key'][0]]
                synchronous_same = [(a, b) for slot, a, b in original.get(source, []) if slot == group['key'][0]]
                same = [*same, *synchronous_same]
                own_free = list(_subtract(int(left), int(right), same))
                domains = list(dict.fromkeys([*((lo, hi, lo, hi) for lo, hi in own_free), *((a, b, lo, hi) for lo, hi in own_free for a, b in _subtract(lo, hi, other))]))
                for lo, hi, group_left, group_right in domains:
                    source_cap = hi - lo
                    cap = picture_display_capacity_us(source_cap)
                    if cap < group.get('hard_minimum_us', 1000000):
                        continue
                    for elastic_mode in (True,):
                        take = min(minimum, cap) if exact_duration is None else min(int(exact_duration), cap)
                        if take < group.get('hard_minimum_us', 1000000):
                            continue
                        if not 0 < take <= cap:
                            continue
                        lower_source, _upper_source = picture_source_duration_bounds_us(take)
                        source_take = max(lower_source, min(take, source_cap))
                        if source_take > source_cap:
                            continue
                        rate_adjusted = int(source_take != take)
                        rate_priority = rate_adjusted
                        points = {lo, hi - source_take}
                        for x, y in [*same, *preferred_same, *other]:
                            points.update((x - source_take, y))
                        for start in sorted((p for p in points if lo <= p <= hi - source_take)):
                            window = next(((window_left, window_right) for window_left, window_right in fixed_free if window_left <= start and start + source_take <= window_right), None)
                            if window is None:
                                continue
                            quality = 0 if row.get('broll_content_class') == 'eating_reaction' else max(0, int(row.get('broll_content_priority', 0)) - 1)
                            tail_overlap = sum((y - x for x, y in merged_ranges(((max(start, x), min(start + source_take, y)) for x, y in preferred_same if x < start + source_take and start < y))))
                            synchronous_overlap = sum((y - x for x, y in merged_ranges(((max(start, x), min(start + source_take, y)) for x, y in synchronous_same if x < start + source_take and start < y))))
                            semantic = tuple((-int(value) for value in row.get('semantic_relevance', ())))
                            future_pressure_overlap = sum((max(0, min(start + source_take, pressure_right) - max(start, pressure_left)) for pressure_key, pressure_ranges in exclusive_source_pressure.get(source, []) if pressure_key != group['key'] and pressure_key[0] == group['key'][0] for pressure_left, pressure_right in pressure_ranges))
                            cross_overlap = sum((max(0, min(start + source_take, b) - max(start, a)) for a, b in other))
                            visible_window = window if cross_overlap else next(((a, b) for a, b in _subtract(window[0], window[1], other) if a <= start and start + source_take <= b))
                            has_pending_source_pressure = any((pressure_key != group['key'] and pressure_key not in result and (pressure_key[0] == group['key'][0]) and any((pressure_left < visible_window[1] and visible_window[0] < pressure_right for pressure_left, pressure_right in pressure_ranges)) for pressure_key, pressure_ranges in pending_source_pressure.get(source, [])))
                            packing_start = visible_window[0] if has_pending_source_pressure else start
                            approved_window = next(((approved_left, approved_right) for approved_left, approved_right in approved_unions_by_group.get(group['key'], {}).get(source, []) if approved_left <= packing_start and packing_start + source_take <= approved_right), (group_left, group_right))
                            fragment_limit = int(group.get('hard_minimum_us', 1000000))
                            head = packing_start - approved_window[0]
                            tail = approved_window[1] - (packing_start + source_take)
                            subminimum_fragment_us = sum((fragment for fragment in (head, tail) if 0 < fragment < fragment_limit))
                            yield ((subminimum_fragment_us, future_pressure_overlap, *semantic, tail_overlap / take, quality, rate_priority, *framing_rank[id(row)], cross_overlap / max(1, source_take), rank, -take, source, start), {'visual_candidate_id': cid, 'source_id': source, 'source_start_us': start, 'source_duration_us': source_take, 'source_start_flexible': True, 'source_window_start_us': visible_window[0], 'source_window_end_us': visible_window[1], 'group_window_start_us': int(left), 'group_window_end_us': int(right), 'cross_slot_overlap_us': cross_overlap, '_synchronous_source_overlap_us': synchronous_overlap, 'duration_us': take, '_available_source_end_us': visible_window[1], '_available_display_capacity_us': cap, '_binding_elastic': elastic_mode, **({'visual_option_id': region['visual_option_id']} if region.get('visual_option_id') else {})})

    def choices(group, remaining, remaining_count, required=None, exact_duration=None, allowed_options=None, accept=None):
        windows = []
        for row in group['rows']:
            if required is not None and row['visual_candidate_id'] != required:
                continue
            for region in row.get('physical_source_options') or [{'source_range': r} for r in row.get('physical_source_ranges', [])]:
                if allowed_options is not None and region.get('visual_option_id') not in allowed_options:
                    continue
                source, left, right = region['source_range']
                if int(right) > int(left):
                    windows.append((source, int(left), int(right)))
        available = list(raw_choices(group, remaining, remaining_count, required, exact_duration, allowed_options))
        group_available = available if required is not None or allowed_options is None else list(raw_choices(group, remaining, remaining_count, exact_duration=exact_duration))
        if any((not int(play.get('_synchronous_source_overlap_us', 0)) for _score, play in group_available)):
            available = [item for item in available if not int(item[1].get('_synchronous_source_overlap_us', 0))]
        if accept is not None:
            available = (item for item in available if accept(item[1]))
        return remaining_group_choices(available, group_windows=windows, history=use_sequence, slot=group['key'][0])

    def scarcity(group):
        allowed_options = set(group.get('paragraph_options') or [])
        allowed_options.update((str(option_id) for subject in group.get('subject_options', []) for option_id in subject.get('visual_option_ids', []) if str(option_id)))
        allowed_options = allowed_options or None
        regions = {}
        best = max((tuple(row.get('semantic_relevance', ())) for row in group['rows']), default=())
        for row in group['rows']:
            physical_options = row.get('physical_source_options') or [{'source_range': source_range} for source_range in row.get('physical_source_ranges', [])]
            for option in physical_options:
                if allowed_options is not None and option.get('visual_option_id') not in allowed_options:
                    continue
                source, left, right = option['source_range']
                regions.setdefault(str(source).casefold(), []).append((int(left), int(right)))
        components = [(source, a, b) for source, rows in regions.items() for a, b in merged_ranges(rows)]
        capacity = sum((b - a for _source, a, b in components))
        hard_minimum = int(group.get('hard_minimum_us', 1000000))
        stretch_sensitive = bool(group.get('cover_full') and int(group.get('base_minimum_count', group['minimum_count'])) <= 1 and (int(group['duration_us']) < 2 * hard_minimum))
        priority_order = {tuple(key): index for index, key in enumerate(reversed(priority_anchors))}
        return (not bool(group['required']), priority_order.get(tuple(group['key']), len(priority_order)), not stretch_sensitive, len(components), capacity / max(1, group['duration_us']), not bool(best and best[0]), group['key'])
    ordered = sorted(groups, key=scarcity)
    seeds = {g['key']: [] for g in groups}

    def reserve(group, play):
        play['group_selection_order'] = len(use_sequence)
        start = play['source_start_us']
        end = start + play.get('source_duration_us', play['duration_us'])
        use_sequence.append({'slot': group['key'][0], 'source_id': play['source_id'], 'source_start_us': start, 'source_end_us': end})
        used.setdefault(play['source_id'], []).append((group['key'][0], play['source_start_us'], end, play['visual_candidate_id']))
        occupancy_anchors.setdefault((play['source_id'], group['key'][0], play['source_start_us'], end, play['visual_candidate_id']), set()).add(group['key'][1])

    def unreserve(group, play):
        order = int(play['group_selection_order'])
        if order != len(use_sequence) - 1:
            raise StageContractError('REDACTED_3499')
        use_sequence.pop()
        start = int(play['source_start_us'])
        end = start + int(play.get('source_duration_us', play['duration_us']))
        source = play['source_id']
        candidate = play['visual_candidate_id']
        removed = False
        retained = []
        for row in used.get(source, []):
            if not removed and row == (group['key'][0], start, end, candidate):
                removed = True
                continue
            retained.append(row)
        used[source] = retained
        occupancy_anchors.pop((source, group['key'][0], start, end, candidate), None)

    def play_signature(play):
        return (play.get('visual_candidate_id'), play.get('visual_option_id'), play.get('source_id'), int(play.get('source_start_us', 0)))
    for group in ordered:
        for cid in group['required']:
            duration = group['minimum_us']
            selected = min(choices(group, duration, 1, cid, duration if duration == group['minimum_us'] else None), key=lambda item: item[0], default=None)
            if selected is None:
                raise gap(group, f"{group['key']}REDACTED_3500{cid}REDACTED_3501", duration)
            seeds[group['key']].append(selected[1])
            reserve(group, selected[1])

    def next_picture(group, remaining, count, plays, subjects, accept=None):

        def best(allowed):
            return min(choices(group, remaining, max(1, count - len(plays)), allowed_options=allowed, accept=accept), key=lambda item: item[0], default=None)
        for subject in subjects:
            allowed = set(subject.get('visual_option_ids', []))
            if not allowed or any((p.get('visual_option_id') in allowed for p in plays)):
                continue
            selected = best(allowed)
            if selected is not None:
                return selected
        paragraph_options = group.get('paragraph_options')
        return best(set(paragraph_options) if paragraph_options is not None else None)

    def fit_selected(group, plays, target):

        def has_pending_pressure(play):
            return any((pressure_key != group['key'] and pressure_key not in result and any((pressure_left < int(play['source_window_end_us']) and int(play['source_window_start_us']) < pressure_right for pressure_left, pressure_right in pressure_ranges)) for pressure_key, pressure_ranges in pending_source_pressure.get(play['source_id'], [])))
        own = {(p['source_id'], p['source_start_us'], p['source_start_us'] + p.get('source_duration_us', p['duration_us']), p['visual_candidate_id']) for p in plays}
        external = {source: [(a, b) for slot, a, b, cid in rows if slot == group['key'][0] and (source, a, b, cid) not in own] for source, rows in used.items()}
        windows = []
        capacities = []
        indexes_by_source = {}
        free_ranges_by_source = {}
        for play in plays:
            left, right = (int(play['source_window_start_us']), int(play['source_window_end_us']))
            free = list(_subtract(left, right, external.get(play['source_id'], [])))
            windows.append(free)
            capacities.append(min(picture_display_capacity_us(int(maximum_us)), picture_display_capacity_us(max((b - a for a, b in free), default=0))))
            indexes_by_source.setdefault(play['source_id'], []).append(len(windows) - 1)
            free_ranges_by_source.setdefault(play['source_id'], []).extend(free)
        if sum(capacities) < target:
            return False
        hard_minimum_us = int(group.get('hard_minimum_us', 1000000))
        try:
            sources = list(indexes_by_source)
            source_capacities = []
            source_minimums = []
            source_preferred = []
            source_has_pending_pressure = []
            for source in sources:
                indexes = indexes_by_source[source]
                union_source_us = sum((right - left for left, right in merged_ranges(free_ranges_by_source[source])))
                source_minimum = sum((hard_minimum_us for _index in indexes))
                source_capacity = min(sum((capacities[index] for index in indexes)), picture_display_capacity_us(union_source_us))
                source_minimums.append(source_minimum)
                source_capacities.append(source_capacity)
                source_preferred.append(sum((int(plays[index]['duration_us']) for index in indexes)))
                source_has_pending_pressure.append(any((has_pending_pressure(plays[index]) for index in indexes)))
            if sum(source_capacities) < target:
                return False
            if len(sources) > 1 and any(source_has_pending_pressure):
                absorber = max(range(len(sources)), key=lambda index: (source_capacities[index] - source_minimums[index], source_capacities[index], -index))
                source_preferred = list(source_minimums)
                source_preferred[absorber] = source_capacities[absorber]
            source_durations = fit_picture_durations(target, source_minimums, source_capacities, source_preferred)
            durations = [0] * len(plays)
            for source, source_target in zip(sources, source_durations):
                indexes = indexes_by_source[source]
                fitted = fit_picture_durations(source_target, [hard_minimum_us for index in indexes], [capacities[index] for index in indexes], [int(plays[index]['duration_us']) for index in indexes])
                for index, duration in zip(indexes, fitted):
                    durations[index] = duration
        except ValueError as exc:
            raise gap(group, f"{group['key']}REDACTED_3502{exc}", max(0, target - sum(capacities))) from exc
        try:
            fitted = fit_picture_sources([{'source_id': p['source_id'], 'left': p['source_window_start_us'], 'right': p['source_window_end_us'], 'preferred': p['source_window_start_us'] if has_pending_pressure(p) else p['source_start_us'], 'flexible': True, 'prefer_minimum_source_duration': has_pending_pressure(p)} for p in plays], durations, external)
        except ValueError:
            return False
        for source, rows in used.items():
            used[source] = [(slot, a, b, cid) for slot, a, b, cid in rows if not (slot == group['key'][0] and (source, a, b, cid) in own)]
        for index, play in enumerate(plays):
            old_key = (play['source_id'], group['key'][0], play['source_start_us'], play['source_start_us'] + play.get('source_duration_us', play['duration_us']), play['visual_candidate_id'])
            owners = occupancy_anchors.pop(old_key, {group['key'][1]})
            start, end = fitted[index]
            play.update(source_start_us=start, source_duration_us=end - start, duration_us=durations[index])
            used.setdefault(play['source_id'], []).append((group['key'][0], start, end, play['visual_candidate_id']))
            occupancy_anchors[play['source_id'], group['key'][0], start, end, play['visual_candidate_id']] = owners
            use_sequence[play['group_selection_order']] = {'slot': group['key'][0], 'source_id': play['source_id'], 'source_start_us': start, 'source_end_us': end}
        return True
    for group in ordered:
        plays = seeds[group['key']]
        subjects = iter(group.get('subject_options', []))
        rejected_single_plays = set()
        rejected_capacity_options = set()
        count = max(int(group.get('base_minimum_count', group['minimum_count'])), len(group['required']))
        if group.get('carrier_backed'):
            count = max(count, int(group['minimum_count']))
        hard_minimum = int(group.get('hard_minimum_us', 1000000))
        feasible_count = int(group['duration_us']) // hard_minimum
        if feasible_count > 0:
            count = max(len(group['required']), min(count, feasible_count))
        elif not group['required'] and (not group['cover_full']):
            result[group['key']] = []
            continue
        while len(plays) < count:
            hard_minimum = int(group.get('hard_minimum_us', 1000000))
            single_cover = bool(group['cover_full'] and count == 1 and (not plays))
            selected = next_picture(group, group['duration_us'], count, plays, subjects, accept=(lambda play: int(play.get('_available_display_capacity_us', 0)) >= int(group['duration_us']) and play_signature(play) not in rejected_single_plays) if single_cover else None)
            if selected is None and single_cover and (int(group['duration_us']) >= 2 * hard_minimum):
                selected = next_picture(group, group['duration_us'], count, plays, subjects)
            if selected is None:
                if group.get('carrier_backed') and len(plays) >= max(len(group['required']), int(group.get('base_minimum_count', 0))):
                    break
                raise gap(group, 'REDACTED_3503', group['duration_us'])
            reserve(group, selected[1])
            plays.append(selected[1])
        if group['cover_full']:
            target = int(group['duration_us'])
        else:
            start, end = (int(group['start_us']), int(group['start_us']) + int(group['duration_us']))
            retained = sum((max(0, min(end, b) - max(start, a)) for a, b in guaranteed_lower_ranges_by_slot.get(group['key'][0], [])))
            target = min(end - start, max(end - start - retained, sum((int(play['duration_us']) for play in plays))))
        while target and (not fit_selected(group, plays, target)):
            hard_minimum = int(group.get('hard_minimum_us', 1000000))
            maximum_play_count = max(1, target // hard_minimum)
            capacity_replacement = bool(not group['required'] and len(plays) >= maximum_play_count)
            if capacity_replacement:
                removed = plays.pop()
                rejected_capacity_options.add((removed.get('visual_candidate_id'), removed.get('visual_option_id'), removed.get('source_id')))
                unreserve(group, removed)
                subjects = iter(group.get('subject_options', []))
                selected = next_picture(group, target, maximum_play_count, plays, subjects, accept=lambda play: (play.get('visual_candidate_id'), play.get('visual_option_id'), play.get('source_id')) not in rejected_capacity_options)
                if selected is None:
                    raise gap(group, 'REDACTED_3504', max(0, target - sum((int(play.get('_available_display_capacity_us', 0)) for play in plays))))
                reserve(group, selected[1])
                plays.append(selected[1])
                continue
            single_stretch_retry = bool(group['cover_full'] and count == 1 and (len(plays) == 1) and (not group['required']) and (target < 2 * hard_minimum))
            if single_stretch_retry:
                rejected_single_plays.add(play_signature(plays[0]))
                unreserve(group, plays[0])
                plays.pop()
                subjects = iter(group.get('subject_options', []))
                selected = next_picture(group, target, count, plays, subjects, accept=lambda play: int(play.get('_available_display_capacity_us', 0)) >= target and play_signature(play) not in rejected_single_plays)
                if selected is None:
                    raise gap(group, 'REDACTED_3505', target)
                reserve(group, selected[1])
                plays.append(selected[1])
                continue
            selected = next_picture(group, target, count, plays, subjects)
            if selected is None:
                if group['cover_full'] and (not group['required']) and plays:
                    removed = plays.pop()
                    rejected_capacity_options.add((removed.get('visual_candidate_id'), removed.get('visual_option_id'), removed.get('source_id')))
                    unreserve(group, removed)
                    subjects = iter(group.get('subject_options', []))
                    selected = next_picture(group, target, count, plays, subjects, accept=lambda play: (play.get('visual_candidate_id'), play.get('visual_option_id'), play.get('source_id')) not in rejected_capacity_options)
                    if selected is not None:
                        reserve(group, selected[1])
                        plays.append(selected[1])
                        continue
                raise gap(group, 'REDACTED_3506', target)
            reserve(group, selected[1])
            plays.append(selected[1])
        result[group['key']] = plays
    for plays in result.values():
        for play in plays:
            for field in ('_available_source_end_us', '_available_display_capacity_us', '_binding_elastic', 'cross_slot_overlap_us', 'group_window_start_us', 'group_window_end_us'):
                play.pop(field, None)
    return result

def _joint_full_cover_source_intervals(groups, maximum_us, occupied_plays=(), original_plays=(), visual_history=()):
    if not groups or any((not group.get('cover_full') or group.get('carrier_backed') or group.get('action_highlight') or group.get('preserved_visible_source_ranges') or group.get('packaging_window') or (int(group['duration_us']) < int(group.get('hard_minimum_us', 1000000))) for group in groups)):
        return (None, 'REDACTED_3507')
    from ortools.sat.python import cp_model
    rate = Fraction(str(BROLL_PLAYBACK_RATE_MIN))
    numerator, denominator = (rate.numerator, rate.denominator)
    model = cp_model.CpModel()
    intervals_by_source, records, blocked = ({}, [], {})
    for row in [*occupied_plays, *original_plays]:
        source = str(row['source_id']).replace('\\', '/').casefold()
        blocked.setdefault((row['slot'], source), []).append((int(row['source_start_us']), int(row['source_end_us'])))
    for group_index, group in enumerate(groups):
        key = tuple(group['key'])
        target = int(group['duration_us'])
        minimum = int(group.get('hard_minimum_us', 1000000))
        maximum_visible = min(target, picture_display_capacity_us(int(maximum_us)))
        paragraph_options = group.get('paragraph_options')
        allowed = set(paragraph_options or ())
        allowed.update((option for subject in group.get('subject_options', []) for option in subject.get('visual_option_ids', [])))
        options = {}
        for row in group['rows']:
            for option in row.get('physical_source_options', []):
                option_id = option.get('visual_option_id')
                if paragraph_options is not None and option_id not in allowed:
                    continue
                source, left, right = option['source_range']
                source = str(source).replace('\\', '/').casefold()
                for start, end in _subtract(int(left), int(right), blocked.get((key[0], source), [])):
                    if picture_display_capacity_us(end - start) < minimum:
                        continue
                    identity = (source, start, end, row['visual_candidate_id'], option_id)
                    options.setdefault(identity, (int(left), int(right)))
        durations, active_parts, selected_by_candidate = ([], [], {})
        for part in range(target // minimum):
            active = model.new_bool_var(f'active_{group_index}_{part}')
            duration = model.new_int_var(0, maximum_visible, f'duration_{group_index}_{part}')
            model.add(duration >= minimum).only_enforce_if(active)
            model.add(duration == 0).only_enforce_if(active.negated())
            durations.append(duration)
            active_parts.append(active)
            if part:
                model.add(active <= active_parts[part - 1])
                model.add(duration <= durations[part - 1])
            choices = []
            for option_index, ((source, left, right, candidate, option_id), original_window) in enumerate(options.items()):
                tag = f'{group_index}_{part}_{option_index}'
                selected = model.new_bool_var('selected_' + tag)
                size = model.new_int_var(0, min(int(maximum_us), right - left), 'source_size_' + tag)
                visible = model.new_int_var(0, maximum_visible, 'visible_' + tag)
                model.add(visible == duration).only_enforce_if(selected)
                model.add(visible == 0).only_enforce_if(selected.negated())
                model.add(denominator * size >= numerator * visible - numerator * MEDIA_BOUNDARY_TOLERANCE_US * selected)
                model.add(denominator * size <= numerator * visible + denominator - 1)
                start = model.new_int_var(left, right, 'start_' + tag)
                end = model.new_int_var(left, right, 'end_' + tag)
                interval = model.new_optional_interval_var(start, size, end, selected, 'interval_' + tag)
                intervals_by_source.setdefault((key[0], source), []).append(interval)
                choices.append(selected)
                selected_by_candidate.setdefault(candidate, []).append(selected)
                records.append((selected, start, size, visible, key, source, candidate, option_id, left, right, original_window))
            model.add(sum(choices) == active)
        model.add(sum(durations) == target)
        required = group.get('required', [])
        minimum_count = min(int(group.get('base_minimum_count', group['minimum_count'])), target // minimum)
        model.add(sum(active_parts) >= max(minimum_count, len(required)))
        for candidate in required:
            model.add(sum(selected_by_candidate.get(candidate, [])) >= 1)
    for intervals in intervals_by_source.values():
        model.add_no_overlap(intervals)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 30
    solver.parameters.num_search_workers = 8
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return (None, solver.status_name(status))
    result = {tuple(group['key']): [] for group in groups}
    history = [*visual_history, *occupied_plays]
    order = len(history)
    for selected, start, size, visible, key, source, candidate, option_id, left, right, original_window in records:
        if not solver.value(selected):
            continue
        source_start, source_duration, duration = (solver.value(start), solver.value(size), solver.value(visible))
        cross_overlap = sum((b - a for a, b in merged_ranges([(max(source_start, int(old['source_start_us'])), min(source_start + source_duration, int(old['source_end_us']))) for old in history if old['slot'] != key[0] and str(old['source_id']).replace('\\', '/').casefold() == source and (int(old['source_start_us']) < source_start + source_duration) and (source_start < int(old['source_end_us']))])))
        result[key].append({'visual_candidate_id': candidate, 'visual_option_id': option_id, 'source_id': source, 'source_start_us': source_start, 'source_duration_us': source_duration, 'duration_us': duration, 'source_start_flexible': True, 'source_window_start_us': left, 'source_window_end_us': right, 'group_window_start_us': original_window[0], 'group_window_end_us': original_window[1], 'cross_slot_overlap_us': cross_overlap, '_available_source_end_us': right, '_available_display_capacity_us': picture_display_capacity_us(right - left), '_binding_elastic': True, 'group_selection_order': order})
        history.append({'slot': key[0], 'source_id': source, 'source_start_us': source_start, 'source_end_us': source_start + source_duration})
        order += 1
    return (result, solver.status_name(status))

def bind_source_intervals(groups, maximum_us, occupied_plays=(), original_plays=(), minimum_visible_duration_by_slot=None, guaranteed_lower_ranges_by_slot=None, visual_history=()):
    fixed, remaining = ({}, [])
    reservations = list(copy.deepcopy(occupied_plays))
    for group in groups:
        preserved = group.get('preserved_visible_source_ranges') or []
        if not preserved or any((not item.get('source_timeline_mapping') for item in preserved)):
            action = group.get('action_highlight')
            if action:
                from scripts.aheng_action_retime import _fit_normal_action_start
                left, right = (int(action['legal_start_us']), int(action['legal_end_us']))
                duration = int(group['duration_us'])
                choices = []
                for row in group['rows']:
                    if row['visual_candidate_id'] not in group['action_candidate_ids']:
                        continue
                    for option in row.get('physical_source_options', []):
                        source, low, high = option['source_range']
                        source = str(source).replace('\\', '/').casefold()
                        if not int(low) <= left < right <= int(high):
                            continue
                        if group.get('paragraph_options') is not None and option.get('visual_option_id') not in group['paragraph_options']:
                            continue
                        occupied = [(int(old['source_start_us']), int(old['source_end_us'])) for old in [*reservations, *original_plays] if old['slot'] == group['key'][0] and str(old['source_id']).replace('\\', '/').casefold() == source]
                        if action['treatment'] == 'normal':
                            if duration < right - left:
                                continue
                            earliest, latest = (max(int(low), right - duration), min(left, int(high) - duration))
                            if earliest > latest:
                                continue
                            start = _fit_normal_action_start(earliest, latest, duration, left, occupied)
                            end = start + duration if start is not None else None
                        else:
                            start, end = (left, right)
                            if any((a < end and start < b for a, b in occupied)):
                                continue
                        if start is not None and end is not None:
                            choices.append((row, option, source, start, end))
                if not choices or not action.get('complete_action') or (not action.get('complete_in_candidate')):
                    raise _interval_gap(group, 'REDACTED_3508', duration)
                row, option, source, start, end = choices[0]
                fixed[group['key']] = [{'visual_candidate_id': row['visual_candidate_id'], 'source_id': source, 'visual_option_id': option['visual_option_id'], 'source_start_us': start, 'source_duration_us': end - start, 'source_start_flexible': False, 'source_window_start_us': start, 'source_window_end_us': end, 'duration_us': duration, 'action_highlight': copy.deepcopy(action)}]
                reservations.append({'slot': group['key'][0], 'source_id': source, 'source_start_us': start, 'source_end_us': end, 'visual_candidate_id': row['visual_candidate_id'], 'selection_anchor_ids': [group['key'][1]]})
                continue
            remaining.append(group)
            continue
        plays = []
        cursor = int(group['start_us'])
        for item in sorted(preserved, key=lambda item: item['source_timeline_mapping']['timeline_start_us']):
            mapping = item['source_timeline_mapping']
            target_start, target_end = (int(mapping['timeline_start_us']), int(mapping['timeline_end_us']))
            if target_start != cursor or target_end <= target_start:
                raise StageContractError('REDACTED_3509')
            cursor = target_end
            start, end = (int(mapping['source_start_us']), int(mapping['source_end_us']))
            source = str(item['source_id']).replace('\\', '/').casefold()
            matches = [(row, option) for row in group['rows'] if row['visual_candidate_id'] == item['visual_candidate_id'] for option in row.get('physical_source_options', []) if str(option['source_range'][0]).replace('\\', '/').casefold() == source and int(option['source_range'][1]) <= start < end <= int(option['source_range'][2]) and (group.get('paragraph_options') is None or option.get('visual_option_id') in group['paragraph_options'])]
            if len(matches) != 1:
                raise StageContractError('REDACTED_3510')
            for old in [*reservations, *original_plays]:
                if old['slot'] == group['key'][0] and str(old['source_id']).replace('\\', '/').casefold() == source and (int(old['source_start_us']) < end) and (start < int(old['source_end_us'])):
                    raise StageContractError('REDACTED_3511')
            row, option = matches[0]
            plays.append({'visual_candidate_id': row['visual_candidate_id'], 'source_id': source, 'visual_option_id': option['visual_option_id'], 'source_start_us': start, 'source_duration_us': end - start, 'source_start_flexible': False, 'source_window_start_us': start, 'source_window_end_us': end, 'duration_us': target_end - target_start, 'preserved_source_timeline_mapping': copy.deepcopy(mapping)})
            reservations.append({'slot': group['key'][0], 'source_id': source, 'source_start_us': start, 'source_end_us': end, 'visual_candidate_id': row['visual_candidate_id']})
        if cursor != int(group['start_us']) + int(group['duration_us']):
            raise StageContractError('REDACTED_3509')
        fixed[group['key']] = plays
    priority = []
    attempted_priority_orders = set()
    precedence = {}
    remaining_keys = {tuple(group['key']) for group in remaining}

    def ordering_cycle(start):
        finished = set()

        def visit(node, path):
            if node in finished:
                return None
            if node in path:
                return path[path.index(node):] + [node]
            for other in sorted(precedence.get(node, ())):
                cycle = visit(other, [*path, node])
                if cycle:
                    return cycle
            finished.add(node)
            return None
        return visit(start, [])

    def raise_individually_proven_gap(solver_status):
        if solver_status != 'INFEASIBLE':
            return
        for candidate in remaining:
            try:
                _bind_source_intervals_once([copy.deepcopy(candidate)], maximum_us, copy.deepcopy(reservations), copy.deepcopy(original_plays), minimum_visible_duration_by_slot, guaranteed_lower_ranges_by_slot, copy.deepcopy(visual_history))
            except StageContractError as isolated:
                isolated_certificate = getattr(isolated, 'certificate', {})
                if not isolated_certificate.get('current_selection_infeasible_proven'):
                    continue
                isolated_certificate['allocation_solver_status'] = solver_status
                raise
    while True:
        attempted_priority_orders.add(tuple(priority))
        try:
            result = _bind_source_intervals_once(copy.deepcopy(remaining), maximum_us, copy.deepcopy(reservations), copy.deepcopy(original_plays), minimum_visible_duration_by_slot, guaranteed_lower_ranges_by_slot, copy.deepcopy(visual_history), priority_anchors=priority)
            return {**result, **fixed}
        except StageContractError as exc:
            certificate = getattr(exc, 'certificate', {})
            gaps = certificate.get('local_visual_gaps', {})
            failed = next(((slot, anchor) for slot, rows in gaps.items() for anchor in rows), None)
            if certificate.get('failure_kind') != 'direct_binding_physical_gap' or not failed:
                raise
            owners = {(slot, owner) for slot, rows in gaps.items() for gap_row in rows.values() for occupied in gap_row.get('occupied_source_ranges', []) for owner in occupied.get('selection_anchor_ids', []) if (slot, owner) in remaining_keys and (slot, owner) != failed}
            precedence.setdefault(failed, set()).update(owners)
            cycle = ordering_cycle(failed)
            if cycle:
                joint, status = _joint_full_cover_source_intervals(remaining, maximum_us, reservations, original_plays, visual_history)
                if joint is not None:
                    return {**joint, **fixed}
                raise_individually_proven_gap(status)
                certificate['allocation_solver_status'] = status
                certificate['allocation_order_conflict'] = [list(key) for key in cycle]
                certificate['current_selection_infeasible_proven'] = False
                raise
            if failed in priority:
                priority.remove(failed)
            priority.append(failed)
            if tuple(priority) in attempted_priority_orders:
                joint, status = _joint_full_cover_source_intervals(remaining, maximum_us, reservations, original_plays, visual_history)
                if joint is not None:
                    return {**joint, **fixed}
                raise_individually_proven_gap(status)
                certificate['allocation_solver_status'] = status
                certificate['current_selection_infeasible_proven'] = False
                raise
