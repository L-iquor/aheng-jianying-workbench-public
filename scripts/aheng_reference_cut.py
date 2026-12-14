from pathlib import Path
from copy import deepcopy
import hashlib
import math
from scripts.aheng_stage_contracts import StageContractError, read_json, assert_current_stage, stage_bundle_template, write_json_batch
from scripts.aheng_music_led import usable_visuals, compile_music_artifacts
from scripts.aheng_bgm_database import load_bgm_database

def require(ok, msg):
    if not ok:
        raise StageContractError(msg)

def verify_file(row):
    f = Path(row['path']).resolve(strict=True)
    st = f.stat()
    require((st.st_size, st.st_mtime_ns) == (row['size'], row['mtime']), f'REDACTED_1{f}')
    return f

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load_baseline(row):
    base = row['baseline']
    require(digest(base['path']) == base['sha256'], 'REDACTED_2')
    return read_json(Path(base['path']))

def capture_sheet(root, slots, path, kind, routes, rebuild):
    file = Path(path).resolve(strict=True)
    doc = read_json(file)
    require(doc['package'] == root.name and set(slots) <= doc['slots'].keys(), 'REDACTED_3')
    bank = usable_visuals(read_json(root / 'REDACTED_4'))
    for slot in slots:
        row = doc['slots'][slot]
        plan = assert_current_stage(root, 'execution', slot)
        require(load_baseline(row) == plan, f'{slot}REDACTED_5')
        require(plan['project']['visual_layout'] == 'single_track', 'REDACTED_6')
        if plan['project'].get('no_narration'):
            require(kind == 'story' and (routes or {}).get(slot) == 'music_led', 'REDACTED_7')
        else:
            require(kind == 'visual' and rebuild and (len(plan['nodes']) == 1) and (plan['nodes'][0]['voice']['mode'] == 'tts'), 'REDACTED_8')
        check_row(root, row, bank)
    return {'path': str(file), 'sha256': digest(file), 'voice_rate': 1.0}

def check_row(root, row, bank):
    ref = row['reference']
    require(all((ref[k] for k in ('url', 'look', 'sound'))) and ref['at_us'] >= 0 and row['shots'], 'REDACTED_9')
    intervals = {}
    for shot in row['shots']:
        key = shot['candidate_id']
        require(key in bank, f'REDACTED_10{key}')
        source = verify_file(shot['source'])
        z = bank[key]
        require(source == (root / z['source_id']).resolve(), f'{key}REDACTED_11')
        support = next((s for s in z['evidence_support'] if s['support_id'] == shot['support'] and s['level'] == 'direct'), None)
        start, end = (shot['in_us'], shot['out_us'])
        require(support and max(z['source_start_us'], support['source_start_us']) <= start < end <= min(z['source_end_us'], support['source_end_us']), f'{key}REDACTED_12')
        require(not any((a < end and b > start for a, b in intervals.get(source, []))), f'REDACTED_13{key}')
        intervals.setdefault(source, []).append((start, end))
        require(1 <= shot['scale'] <= 2 and all((abs(shot[k]) <= shot['scale'] - 1 for k in ('x', 'y'))), 'REDACTED_14')
        require(z['privacy_review']['contact_result'] == 'clear', f'{key}REDACTED_15')
    for item in row['sounds']:
        verify_file(item['media'])
        verify_file(item['origin'])
        require(item['duration_us'] > 0 and item['start_us'] >= 0 and (0 < item['volume'] <= 2), 'REDACTED_16')
    mix = ref.get('source_mix')
    if mix:
        import wave
        media = verify_file(mix['media'])
        verify_file(mix['origin'])
        duration = sum((s['out_us'] - s['in_us'] for s in row['shots']))
        require(not row['bgm_id'] and (not row['sounds']) and (verify_file(row['bgm_source']) == media) and (digest(media) == mix['sha256']), 'REDACTED_17')
        with wave.open(str(media)) as wav:
            require(abs(wav.getnframes() / wav.getframerate() * 1000000.0 - duration) < 100 and abs(mix['end_us'] - mix['start_us'] - duration) < 100, 'REDACTED_18')
        return
    track = load_bgm_database()[row['bgm_id']]
    require(verify_file(row['bgm_source']) == Path(track['path']).resolve(), 'REDACTED_19')

def sheet_rows(root, op, slots):
    source = op['revision_context']['reference_sheet']
    require(digest(source['path']) == source['sha256'], 'REDACTED_20')
    doc = read_json(Path(source['path']))
    require(doc['package'] == root.name and set(slots) <= set(op['scope_slots']), 'REDACTED_21')
    return {slot: doc['slots'][slot] for slot in slots}

def music_story(root, slot, row, mats, op):
    ref = row['reference']
    parts = [dict(candidate_id=s['candidate_id'], visual_intent=s['intent'], timing_basis='visual', duration_us=s['out_us'] - s['in_us'], source_window=dict(source_start_us=s['in_us'], source_end_us=s['out_us']), source_audio='mute', source_volume=0) for s in row['shots']]
    goal = dict(content_subject=row['title'], audience_goal=ref['look'], editing_methods=[s['intent'] for s in row['shots']], sound_design=ref['sound'])
    decision = dict(bgm_id=row['bgm_id'], start_beat=0, visual_beats=parts, creative_goal=goal, original_source_actions={}, reference_excerpt=ref)
    return compile_music_artifacts(root.name, slot, decision, mats, op)

def retime_voice(plan, doc):
    node, = plan['nodes']
    voice = node['voice']
    beat, = doc['beats']
    require(beat['text'] == node['text'] and Path(voice['path']).resolve() == (Path(plan['package']['root']) / beat['audio_path']).resolve(), 'REDACTED_22')
    audio = plan['audio_program']
    segment, = audio['segments']
    before, after = (audio['duration_us'], beat['audio_duration_us'])
    require(segment['mode'] == 'tts' and (not node.get('information_hold_us')) and (segment['timeline_end_us'] == before), 'REDACTED_23')
    for anchor in audio['semantic_time_anchors']:
        for k in ('timeline_start_us', 'timeline_end_us'):
            anchor[k] = round(anchor[k] * after / before)
        for rg in anchor.get('spoken_ranges', []):
            for k in ('timeline_start_us', 'timeline_end_us'):
                if k in rg:
                    rg[k] = round(rg[k] * after / before)
    for binding in plan['captions']['phrase_bindings']:
        for k in ('node_offset_start_us', 'node_offset_end_us'):
            binding[k] = round(binding[k] * after / before)
    voice.update(duration_us=after, playback_rate=1.0)
    segment.update(timeline_end_us=after, playback_rate=1.0)
    audio['duration_us'] = after
    for key in list(node):
        if key.startswith(('editing_', 'capcut_')):
            del node[key]

def fit_detail(shot, z):
    from scripts.visual_framing import food_crop_assessment, fit_composition_translation, food_crop
    dims = z['source_dimensions']
    obs = z.get('food_framing')
    comp = fit_composition_translation(dict(scale=shot['scale'], transform_x=shot['x'], transform_y=shot['y']), dims)
    if obs:
        a = food_crop_assessment(obs, dims, comp)
        if not a['centered']:
            comp['transform_x'] += 0.5 - a['center_x']
            comp['transform_y'] += a['center_y'] - 0.5
            comp = fit_composition_translation(comp, dims)
            if not food_crop_assessment(obs, dims, comp)['centered']:
                auto = food_crop(z)
                comp = {k: auto[k] for k in ('scale', 'transform_x', 'transform_y')}
            require(food_crop_assessment(obs, dims, comp)['centered'], 'REDACTED_24')
    return dict(scale_x=comp['scale'], scale_y=comp['scale'], transform_x=comp['transform_x'], transform_y=comp['transform_y'])

def compile_reference_plan(root, slot, row, bank, story, doc, op):
    from scripts import aheng_execution as ex
    check_row(root, row, bank)
    baseline = load_baseline(row)
    plan = deepcopy(baseline)
    plan.pop('REDACTED_25', None)
    project = plan['project']
    project['name'], project['execution_revision'] = ex._next_jianying_project_identity(root.name, slot, project['drafts_root'])
    require(project['name'] != baseline['project']['name'], 'REDACTED_26')
    project['reference_cut_operation_id'] = op['operation_id']
    ref = row['reference']
    silent = project['no_narration']
    if silent:
        plan['audio_program'], plan['nodes'] = ex._compile_music_led_clock(slot, story, doc)
        plan['rhythm'] = deepcopy(story['music_clock'])
    else:
        retime_voice(plan, doc)
    audio = plan['audio_program']
    duration = audio['duration_us']
    spans = []
    cursor = 0
    for j, s in enumerate(row['shots']):
        z = bank[s['candidate_id']]
        end = cursor + s['out_us'] - s['in_us']
        seg = audio['segments'][j if silent else 0]
        require(seg['timeline_start_us'] <= cursor < end <= seg['timeline_end_us'], f'{slot}REDACTED_27')
        mapping = dict(source_start_us=s['in_us'], source_end_us=s['out_us'], timeline_start_us=cursor, timeline_end_us=end, playback_rate=1.0)
        dims = z['source_dimensions']
        framing = dict(mode='smart_portrait_reframe', full_subject_reviewed=False, review_method='sampled_frame_model_review', decision_reason=z['content_focus'], subject=z['content_focus'], face_policy='forbid', food_framing=z['food_framing'], source_dimensions=dims)
        grade = dict(reference=dict(source=ref['url'], timestamp_us=ref['at_us'], target_look=ref['look']), diagnosis=dict(subject=z['visual_statement'], exposure=str(z['lighting']), white_balance='REDACTED_28', tonal_range='REDACTED_29'), adjustments=s['adjustments'], filter=None)
        spans.append(dict(visual_span_id=f'{slot}REDACTED_30{j + 1:02d}', **mapping, source_timeline_mapping=mapping, role='proof', visual_purpose='fact_proof', visual_candidate_id=z['candidate_id'], visual_support_id=s['support'], shot_family_id=z['shot_family_id'], source_path=s['source']['path'], path=s['source']['path'], source_dimensions=dims, supports_audio_segment_ids=[seg['audio_segment_id']], supports_delivery_event_ids=[seg['delivery_event_id']], audio_policy='mute', volume=0.0, proof_tags=z['proof_tags'], semantic_unit=s['intent'], multi_dish_fast_cut=False, quick_recovery_slow_motion=False, visible_evidence=z['visual_statement'], selection_reason=s['intent'], boundary_review='direct_semantic_candidate_projection', canonical_lower_carrier=False, character_speaker_carrier=False, playback_instance_id='', clip_settings=fit_detail(s, z), framing=framing, text_safety=dict(review_method='sampled_frame_model_review', reviewed_full_interval=False, final_mp4_privacy_qa_required=False, contact_result='clear', regions=[]), color_grade=grade, quality_enhancement=deepcopy(baseline['visual_program']['spans'][0]['quality_enhancement']), coverage_mode='full_frame'))
        cursor = end
    require(duration == cursor, f'{slot}REDACTED_31')
    plan['visual_program'].update(spans=spans, duration_us=cursor, privacy_effects=[])
    mix = ref.get('source_mix')
    if mix:
        require(silent, 'REDACTED_32')
        track = dict(path=row['bgm_source']['path'], name='REDACTED_33', duration_us=duration)
    else:
        track = load_bgm_database()[row['bgm_id']]
    start = plan['rhythm'].get('music_source_start_us', 0)
    require(start + duration <= track['duration_us'], 'REDACTED_34')
    bgm = deepcopy(baseline['packaging']['bgm'][0])
    bgm.update(path=track['path'], source_start_us=start, fade={'in': '0.06s', 'out': '0.35s'}, selection=dict(name=track['name'], bgm_id=row['bgm_id'], material_id='REDACTED_35' + row['bgm_id'], selection_source='reference_cut_sheet_v1', path=track['path'], matched_terms=[ref['sound']], bgm_database_id='aheng_bgm_v1'))
    if mix:
        bgm.update(selection=dict(name=track['name'], bgm_id='', material_id='REDACTED_36' + mix['sha256'], selection_source='reference_source_mix', path=track['path'], reference=ref))
    effects = []
    for cue in row['sounds']:
        at = cue['start_us']
        require(at < duration, 'REDACTED_37')
        effects.append(dict(path=cue['media']['path'], start_us=at, duration_us=min(duration - at, cue['duration_us']), source_start_us=0, volume=cue['volume'], selection=deepcopy(cue)))
    native = deepcopy(baseline['packaging']['native_templates'])
    native['items'] = []
    plan['packaging'] = dict(cover=baseline['packaging']['cover'], outro=baseline['packaging']['outro'], bgm=[bgm], sfx=effects, transitions=[], stickers=[], effects=[], native_templates=native, performance=dict(frames=[], voice_effects=[], method='reference_cut_sheet_v1', reference=ref, shots=row['shots'], music=row['bgm_id']))
    return plan

def recompile_reference(root, name, slots, operation):
    from scripts import aheng_execution as ex
    from scripts.aheng_music_led import publish_music_pair
    from scripts.content_package_gate import direction_task_binding_for_package
    from scripts.aheng_copy import load_formal_copy_chain_for_mechanical_update
    ex.assert_operation_running(root, operation['operation_id'])
    sheet = sheet_rows(root, operation, slots)
    pending = []
    needs_story = set()
    for slot in slots:
        try:
            plan = assert_current_stage(root, 'execution', slot)
        except (StageContractError, FileNotFoundError):
            pending.append(slot)
            needs_story.add(slot)
            continue
        if plan['project'].get('reference_cut_operation_id') != operation['operation_id']:
            pending.append(slot)
            needs_story.add(slot)
        elif 'frames' not in plan['packaging']['performance']:
            pending.append(slot)
    if not pending:
        return {'ok': True, 'reused_current_plans': True, 'slots': slots}
    materials_path = root / 'REDACTED_4'
    ex.validate_material_source(root, materials_path)
    mats = read_json(materials_path)
    bank = usable_visuals(mats, operation)
    for slot in pending:
        check_row(root, sheet[slot], bank)
    if operation['kind'] == 'story':
        for slot in sorted(needs_story):
            story, doc = music_story(root, slot, sheet[slot], mats, operation)
            task = direction_task_binding_for_package(root, slot=slot)
            story['direction_task_id'] = task['direction_task_id']
            publish_music_pair(root, slot, story, doc, mats, operation)
    stories, copies = load_formal_copy_chain_for_mechanical_update(root, pending)
    plans = {slot: compile_reference_plan(root, slot, sheet[slot], bank, stories[slot], copies[slot], operation) for slot in pending}
    bundle = stage_bundle_template(phase='execution', package_root=root, package_name=name, slots=pending, artifacts=plans)
    ex._validate_plan_documents(root, name, pending, plans, content_chain=(mats, stories, copies))
    draft = root / 'REDACTED_38' / 'execution-reference-cut.json'
    write_json_batch({draft: bundle}, allowed_root=root / 'REDACTED_38')
    result = ex.commit_plans(root, name, pending, draft, validated_bundle=bundle)
    for slot in pending:
        saved = assert_current_stage(root, 'execution', slot)
        require(all((saved[key] == plans[slot][key] for key in ('project', 'visual_program', 'audio_program', 'packaging'))), f'{slot}REDACTED_39')
    return {'ok': True, 'slots': slots, 'commit': result}
