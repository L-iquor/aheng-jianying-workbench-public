SEMANTIC_UNIQUE_SOURCE = 'semantic_match_unique_source_v1'

def is_complete_group_buy_cta_text(text):
    import re
    compact = ''.join(str(text or '').split())
    return bool('REDACTED_10618' in compact and 'REDACTED_10619' in compact and re.search('REDACTED_10620', compact))

def _operation_requirement_text(operation):
    current = operation or {}
    parts = [current.get('user_text'), current.get('instruction')]
    requirements = current.get('user_requirements', {})
    if isinstance(requirements, dict):
        parts.extend((row.get('text') for row in requirements.values() if isinstance(row, dict)))
    return '\n'.join(dict.fromkeys((str(value).strip() for value in parts if str(value or '').strip())))

def explicit_slot_roles(operation, slots):
    import re
    ordered_slots = [str(value).strip().upper() for value in slots if str(value).strip()]
    text = _operation_requirement_text(operation)
    role_names = 'REDACTED'
    enumerated = re.compile('REDACTED_10621')
    ordered_roles = []
    for match in enumerated.finditer(text):
        raw_role = match.group('role')
        role = next((name for name, pattern in role_names.items() if pattern.fullmatch(raw_role)), '')
        if role:
            ordered_roles.append(role)
    if len(ordered_roles) < len(ordered_slots):
        described_roles = []
        for match in re.finditer('REDACTED_10622', text):
            body = match.group('body')
            roles = [name for name, pattern in role_names.items() if pattern.search(body)]
            if len(roles) == 1 and re.search('REDACTED_10623', match.group()):
                described_roles.append(roles[0])
        if len(described_roles) == len(ordered_slots):
            ordered_roles = described_roles
    return dict(zip(ordered_slots, ordered_roles[:len(ordered_slots)]))

def explicit_complete_story_slots(operation, slots):
    import re
    ordered_slots = [str(value).strip().upper() for value in slots if str(value).strip()]
    roles = explicit_slot_roles(operation, ordered_slots)
    text = _operation_requirement_text(operation)
    if not re.search('REDACTED_10624', text):
        return []
    role_patterns = {'male': 'REDACTED_10625', 'female': 'REDACTED_10626'}
    complete_slots = []
    for slot in ordered_slots:
        role_pattern = role_patterns.get(roles.get(slot, ''))
        if not role_pattern:
            continue
        if re.search(role_pattern + 'REDACTED_10627' + 'REDACTED_10628', text):
            complete_slots.append(slot)
    return complete_slots

def separate_character_genders(operation, slots):
    preferences = preferred_character_genders(operation, slots)
    return {slot: gender for slot, gender in _character_gender_assignment(operation, slots).items() if slot not in preferences}

def preferred_character_genders(operation, slots):
    registered = (operation or {}).get('editing_work_types_by_slot', {})
    return {str(slot).upper(): registered[str(slot).upper()]['presenter_gender'] for slot in slots if registered.get(str(slot).upper(), {}).get('presenter_preference') is True and registered[str(slot).upper()].get('presenter_gender') in {'male', 'female'}}

def _character_gender_assignment(operation, slots):
    import re
    ordered_slots = [str(value).strip().upper() for value in slots if str(value).strip()]
    registered = operation.get('editing_work_types_by_slot', {})
    bound_genders = {slot: registered[slot]['presenter_gender'] for slot in ordered_slots if isinstance(registered.get(slot), dict) and registered[slot].get('type') == 'presenter_spoken' and (registered[slot].get('presenter_gender') in {'male', 'female'}) and (operation.get('editing_routes_by_slot', {}).get(slot, 'voice_led') == 'voice_led')}
    if bound_genders:
        unbound_operation = {key: value for key, value in operation.items() if key != 'editing_work_types_by_slot'}
        return {**_character_gender_assignment(unbound_operation, ordered_slots), **bound_genders}
    explicit_genders = {slot: role for slot, role in explicit_slot_roles(operation, ordered_slots).items() if role in {'male', 'female'}}
    if explicit_genders:
        return explicit_genders
    text = _operation_requirement_text(operation)
    male = re.search('REDACTED_10629', text)
    female = re.search('REDACTED_10630', text)
    scope = operation.get('scope_slots') or ordered_slots
    routes = operation.get('editing_routes_by_slot', {})
    if {'A', 'B', 'C'} <= set(scope) and routes.get('C') == 'music_led' and all((routes.get(s, 'voice_led') == 'voice_led' for s in ('A', 'B'))) and (not operation.get('quick_take_bindings', {}).get('C')):
        pair = ('female', 'male') if female and male and (female.start() < male.start()) else ('male', 'female')
        return {s: g for s, g in zip(('A', 'B'), pair) if s in ordered_slots}
    if len(ordered_slots) == 1:
        for clause in re.split('REDACTED_10631', text):
            clause_male = re.search('REDACTED_10629', clause)
            clause_female = re.search('REDACTED_10630', clause)
            if clause_female is not None and clause_male is None and re.search('REDACTED_10632', clause):
                return {ordered_slots[0]: 'female'}
            if clause_male is not None and clause_female is None and re.search('REDACTED_10633', clause):
                return {ordered_slots[0]: 'male'}
        return {}
    if len(ordered_slots) < 2 or len(ordered_slots) % 2:
        return {}
    if not (re.search('REDACTED_10634', text) and re.search('REDACTED_10635', text) and re.search('REDACTED_10636', text)):
        return {}
    if male is None or female is None:
        return {}
    first, second = ('male', 'female') if male.start() < female.start() else ('female', 'male')
    group_size = len(ordered_slots) // 2
    ordered_genders = [first] * group_size + [second] * group_size
    return dict(zip(ordered_slots, ordered_genders, strict=True))

def editing_work_type(operation, slot, editing_route):
    operation = operation or {}
    registered = operation.get('editing_work_types_by_slot', {}).get(slot, {})
    if registered.get('type') == 'atmosphere' and editing_route == 'music_led':
        return {'type': 'atmosphere', 'presenter_gender': None}
    if registered.get('type') == 'presenter_spoken' and editing_route == 'voice_led' and (registered.get('presenter_gender') in {'male', 'female'}):
        return {'type': 'presenter_spoken', 'presenter_gender': registered['presenter_gender'], **({'presenter_preference': True} if registered.get('presenter_preference') else {})}
    scope = operation.get('scope_slots') or [slot]
    gender = separate_character_genders(operation, scope).get(slot)
    if editing_route == 'voice_led' and gender:
        return {'type': 'presenter_spoken', 'presenter_gender': gender}
    if slot == 'C' and editing_route == 'music_led' and ({'A', 'B', 'C'} <= set(scope)) and (operation.get('editing_routes_by_slot', {}).get('C') == 'music_led') and (not operation.get('quick_take_bindings', {}).get('C')):
        return {'type': 'atmosphere', 'presenter_gender': None}
    return {'type': 'specified_work', 'presenter_gender': gender}

def registered_editing_work_types(operation, previous_operation=None):
    work_types = {}
    local_revision = operation.get('kind') in {'visual', 'subtitle', 'copy', 'story', 'materials'} and isinstance(previous_operation, dict)
    if local_revision:
        from copy import deepcopy
        work_types = deepcopy(previous_operation.get('editing_work_types_by_slot', {}))
        for previous_slot in previous_operation.get('scope_slots', []):
            previous_route = previous_operation.get('editing_routes_by_slot', {}).get(previous_slot, 'voice_led')
            work_types.setdefault(previous_slot, editing_work_type(previous_operation, previous_slot, previous_route))
    for slot in operation['scope_slots']:
        route = operation.get('editing_routes_by_slot', {}).get(slot, 'voice_led')
        kind = editing_work_type(operation, slot, route)
        previous_kind = work_types.get(slot, {})
        identity_route = {'presenter_spoken': 'voice_led', 'atmosphere': 'music_led'}.get(previous_kind.get('type'))
        if local_revision and previous_kind and (kind['type'] == 'specified_work') and (route == previous_operation.get('editing_routes_by_slot', {}).get(slot, identity_route)):
            kind = dict(previous_kind)
        elif local_revision and previous_kind.get('presenter_preference') and (kind == {key: value for key, value in previous_kind.items() if key != 'presenter_preference'}) and (not _explicit_presenter_request(operation)):
            kind['presenter_preference'] = True
        if operation.get('kind') == 'full_production' and set(operation['scope_slots']) == {'A', 'B', 'C'} and (operation.get('editing_routes_by_slot', {}).get('C') == 'music_led') and (kind['type'] == 'presenter_spoken') and (not _explicit_presenter_request(operation)):
            kind['presenter_preference'] = True
        work_types[slot] = kind
    return work_types

def _explicit_presenter_request(operation):
    import re
    for clause in re.split('REDACTED_10631', _operation_requirement_text(operation)):
        if not re.search('REDACTED_10637', clause):
            continue
        if re.search('REDACTED_10638', clause) and (not re.search('REDACTED_10639', clause)):
            continue
        return True
    return False

def observed_character_gender(candidate):
    import re
    observations = [str((candidate or {}).get('visual_statement', ''))]
    observations.extend((str(row.get('visible_evidence', '')) for row in (candidate or {}).get('evidence_support', []) if isinstance(row, dict)))
    text = 'REDACTED_401'.join((value for value in observations if value))
    male = bool(re.search('REDACTED_10640', text))
    female = bool(re.search('REDACTED_10641', text))
    if male == female:
        return 'unknown'
    return 'male' if male else 'female'

def observed_material_speaker_gender(material):
    import re
    if not (isinstance(material, dict) and material.get('has_human_speech') is True and (material.get('has_person_action') is True)):
        return 'unknown'
    text = str(material.get('content', ''))
    speaker_action = 'REDACTED_10642'
    male = bool(re.search(f'REDACTED_10643{speaker_action}', text))
    female = bool(re.search(f'REDACTED_10644{speaker_action}', text))
    if male == female:
        return 'unknown'
    return 'male' if male else 'female'

def source_character_genders(materials):
    genders = {}
    for candidate in (materials or {}).get('visual_candidates', []):
        if not isinstance(candidate, dict):
            continue
        gender = observed_character_gender(candidate)
        source_id = str(candidate.get('source_id', '')).strip()
        if not source_id or gender == 'unknown':
            continue
        genders.setdefault(source_id, set()).add(gender)
    for material in (materials or {}).get('materials', []):
        gender = observed_material_speaker_gender(material)
        source_id = str((material or {}).get('file', '')).strip()
        if not source_id or gender == 'unknown':
            continue
        genders.setdefault(source_id, set()).add(gender)
    return {source_id: next(iter(values)) for source_id, values in genders.items() if len(values) == 1}

def character_separated_candidate_allowed(operation, slots, slot, candidate):
    assignment = separate_character_genders(operation, slots)
    if not assignment or str(slot).strip().upper() not in assignment:
        return True
    observed = observed_character_gender(candidate)
    return observed in {'unknown', assignment[str(slot).strip().upper()]}

def character_speaker_candidate_allowed(operation, slots, slot, candidate, *, requested_gender=None):
    normalized_slot = str(slot).strip().upper()
    expected_gender = str(requested_gender or '').strip().lower()
    if expected_gender not in {'male', 'female'}:
        assignment = separate_character_genders(operation, slots)
        expected_gender = assignment.get(normalized_slot, '')
    if expected_gender not in {'male', 'female'}:
        return False
    allowed_roles = set((candidate or {}).get('allowed_roles', []))
    return observed_character_gender(candidate) == expected_gender and ('speaker_base' in allowed_roles or 'aroll' in allowed_roles)

def original_voice_semantic_broll_only(operation):
    import re
    text = _operation_requirement_text(operation)
    original_voice = re.search('REDACTED_10645', text)
    semantic_match = re.search('REDACTED_10646', text)
    broll = re.search('REDACTED_10647', text, re.I)
    return bool(original_voice and semantic_match and broll)

def allowed_semantic_anchor_ids(operation, candidate, anchor_ids, voice_by_anchor):
    normalized = [str(value) for value in anchor_ids if str(value)]
    return normalized

def visual_contract_for_operation(operation):
    import copy
    import re
    contract = copy.deepcopy(operation.get('visual_contract') or {})
    if not isinstance(contract, dict) or set(contract) - {'food_action_scene_majority', 'narration_pictures', 'required_visuals', 'required_reference_images'}:
        raise ValueError('REDACTED_10648')
    for field in ('food_action_scene_majority', 'narration_pictures'):
        if field in contract and (not isinstance(contract[field], bool)):
            raise ValueError(f'{field}REDACTED_10649')
    required = contract.get('required_visuals', [])
    if not isinstance(required, list):
        raise ValueError('REDACTED_10650')
    text = str(operation.get('user_text', ''))
    for match in re.finditer('REDACTED_10651', text):
        required.extend((part.strip() for part in re.split('REDACTED_10652', match[1]) if part.strip()))
    for value in operation.get('visual_constraints', []):
        key, separator, payload = str(value).partition(':')
        if separator and key == 'require_observed_visual' and payload.strip():
            required.append(payload.strip())
        if separator and key == 'require_reference_image' and payload.strip():
            contract.setdefault('required_reference_images', []).append(payload.strip())
    if required:
        if any((not isinstance(value, str) or not value.strip() for value in required)):
            raise ValueError('REDACTED_10653')
        contract['required_visuals'] = list(dict.fromkeys(required))
    reference_images = contract.get('required_reference_images', [])
    if not isinstance(reference_images, list) or any((not isinstance(value, str) or not value.strip() for value in reference_images)):
        raise ValueError('REDACTED_10654')
    if reference_images:
        contract['required_reference_images'] = list(dict.fromkeys(reference_images))
    return contract
_ACTION_MEANINGS = (('eat', 'REDACTED_10655', 'REDACTED_10656'), ('drink', 'REDACTED_10657', 'REDACTED_10658'), ('pour', 'REDACTED_10659', 'REDACTED_10660'), ('boil', 'REDACTED_10661', 'REDACTED_10662'), ('roast', 'REDACTED_10663', 'REDACTED_10664'), ('chat', 'REDACTED_10665', 'REDACTED_10666'))

def _observation_clauses(value):
    import re
    return [part.strip() for part in re.split('REDACTED_10667', str(value)) if part.strip()]

def observed_visual_meaning(candidate):
    import re

    def positive(value):
        return 'REDACTED_401'.join((part for part in _observation_clauses(value) if not re.search('REDACTED_10668', part)))
    statement = positive(candidate.get('visual_statement', ''))
    subjects = positive('REDACTED_401'.join(candidate.get('observed_subjects', [])))
    actions = positive('REDACTED_401'.join(candidate.get('observed_actions', [])))
    scenes = positive('REDACTED_401'.join(candidate.get('observed_scenes', [])))
    picture = 'REDACTED_401'.join((statement, subjects, actions, scenes))
    negative = 'REDACTED_401'.join((part for part in _observation_clauses(candidate.get('visual_statement', '')) if not positive(part)))
    observed_actions = {key for key, _, proof in _ACTION_MEANINGS if re.search(proof, actions + 'REDACTED_401' + statement) and (not re.search(proof, negative))}
    if 'boil' in observed_actions and (not re.search(_ACTION_MEANINGS[3][2], actions)):
        if not re.search('REDACTED_10669', statement):
            observed_actions.remove('boil')
    principal = 'REDACTED_401'.join((subjects, scenes, statement.split('REDACTED_401')[0]))
    exterior = bool(re.search('REDACTED_10670', principal))
    indoor = not exterior and candidate.get('content_focus') not in {'person_or_face', 'food_or_preparation_action'} and bool(re.search('REDACTED_10671', principal))
    table = bool(re.search('REDACTED_10672', picture))
    stove_table = table and bool(re.search('REDACTED_10673', picture))
    food = candidate.get('content_focus') != 'person_or_face' and (candidate.get('content_focus') in {'food', 'food_or_preparation_action'} or bool(re.search('REDACTED_10674', picture)))
    layouts = set()
    if table and food and re.search('REDACTED_10675', statement + 'REDACTED_401' + actions):
        layouts.add('full_table')
    if food and re.search('REDACTED_10676', picture):
        layouts.add('platter')
    if food and re.search('REDACTED_10677', picture):
        layouts.add('plated')
    return {'actions': observed_actions, 'picture': picture, 'scenes': {key for key, yes in (('indoor', indoor), ('stove_table', stove_table)) if yes}, 'layouts': layouts, 'multiple_people': bool(re.search('REDACTED_10678', subjects + 'REDACTED_401' + statement))}

def visual_requirement_meaning(text):
    import re
    query = re.sub('REDACTED_10679', '', str(text)).strip()
    scenes, layouts, actions = (set(), set(), set())
    multiple = bool(re.search('REDACTED_10680', query))
    query = re.sub('REDACTED_10680', '', query)
    for key, pattern in (('indoor', 'REDACTED_10681'), ('storefront', 'REDACTED_10682'), ('stove_table', 'REDACTED_10683')):
        if re.search(pattern, query):
            scenes.add(key)
            query = re.sub(pattern, '', query)
    for key, pattern in (('full_table', 'REDACTED_10684'), ('platter', 'REDACTED_10685'), ('plated', 'REDACTED_10686')):
        if re.search(pattern, query):
            layouts.add(key)
            query = re.sub(pattern, '', query)
    for key, pattern, _ in _ACTION_MEANINGS:
        if re.search(pattern, query):
            actions.add(key)
            query = re.sub(pattern, 'REDACTED_191', query)
    examples = 'REDACTED_10687' in query
    query = re.sub('REDACTED_10688', '', query).strip()
    subjects = [part for part in re.split('REDACTED_10689', query) if part]
    if examples:
        import jieba.posseg
        subjects = [token.word for part in subjects for token in jieba.posseg.cut(part) if token.flag.startswith('n')] or subjects
    return {'actions': actions, 'scenes': scenes, 'layouts': layouts, 'subjects': subjects, 'examples': examples, 'multiple_people': multiple, 'unresolved_process': bool(re.search('REDACTED_10690', str(text)) and (not actions))}

def required_visual_clauses(text):
    import re
    text = str(text)
    if re.search('REDACTED_10691', text):
        return [text]
    pattern = 'REDACTED_401'.join((f'(?:{query})' for _, query, _ in _ACTION_MEANINGS))
    matches = list(re.finditer(pattern, text))
    if len(matches) < 2:
        return [text]
    prefix = text[:matches[0].start()]
    result = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        part = text[match.start():end].rstrip('REDACTED_10692')
        part = re.sub('REDACTED_10693', '', part)
        result.append(prefix + part)
    return list(dict.fromkeys(result))

def observed_requirement_matches(text, candidate):
    import re
    if candidate.get('usability') in {'unknown', 'reject'} or ('REDACTED_10694' in str(text) and candidate.get('generated_visual_approval')):
        return False
    required = visual_requirement_meaning(text)
    if required['unresolved_process']:
        return False
    observed = observed_visual_meaning(candidate)
    if not required['actions'] <= observed['actions'] or not required['layouts'] <= observed['layouts']:
        return False
    scenes = required['scenes'] - {'storefront'}
    if not scenes <= observed['scenes'] or (required['multiple_people'] and (not observed['multiple_people'])):
        return False
    if 'storefront' in required['scenes']:
        try:
            from scripts.material_source import has_observed_store_identity
        except ImportError:
            from material_source import has_observed_store_identity
        if not has_observed_store_identity(candidate) or not re.search('REDACTED_10695', observed['picture']):
            return False

    def subject_matches(subject):
        pattern = {'REDACTED_10696': 'REDACTED_10699', 'REDACTED_10697': 'REDACTED_10700', 'REDACTED_10698': 'REDACTED_10700'}.get(subject)
        return bool(re.search(pattern, observed['picture'])) if pattern else subject in observed['picture']
    subjects = required['subjects']
    if subjects and (not (any(map(subject_matches, subjects)) if required['examples'] else all(map(subject_matches, subjects)))):
        return False
    return bool(subjects or required['actions'] or required['scenes'] or required['layouts'] or required['multiple_people'])
