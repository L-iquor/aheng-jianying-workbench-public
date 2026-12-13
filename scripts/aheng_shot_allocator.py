from __future__ import annotations
try:
    from scripts.aheng_media_reuse import initial_batch_reuse_allowed, media_reuse_allowed, permitted_slots
except ImportError:
    from aheng_media_reuse import initial_batch_reuse_allowed, media_reuse_allowed, permitted_slots
import json
import re
from functools import lru_cache
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
try:
    from scripts.visual_framing import food_framing_rank
    from scripts.material_result_contract import candidate_face_visibility, observed_visual_candidates, reference_image_visual_candidates
    from scripts.aheng_material_inputs import generated_visual_for_slot, validate_generated_visual_use
    from scripts.visual_diversity import VisualDiversityError, carrier_only_visual_indices, food_noun_spans, visual_content_groups, visual_subject_text, visible_shot_duration_contract, visual_source_interval, visual_uses_conflict, cross_slot_aroll_reuse_allowed
    from scripts.aheng_visual_layout import DUAL_TRACK, SINGLE_TRACK, resolve_visual_layout
    from scripts.material_source import has_observed_store_identity, visual_support_source_ranges
except ImportError:
    from visual_framing import food_framing_rank
    from material_result_contract import candidate_face_visibility, observed_visual_candidates, reference_image_visual_candidates
    from aheng_material_inputs import generated_visual_for_slot, validate_generated_visual_use
    from visual_diversity import VisualDiversityError, carrier_only_visual_indices, food_noun_spans, visual_content_groups, visual_subject_text, visible_shot_duration_contract, visual_source_interval, visual_uses_conflict, cross_slot_aroll_reuse_allowed
    from aheng_visual_layout import DUAL_TRACK, SINGLE_TRACK, resolve_visual_layout
    from material_source import has_observed_store_identity, visual_support_source_ranges

class ShotAllocationError(RuntimeError):
    pass

def load_reservation_plans(package_root: Path, slots: list[str], include_slots: list[str] | None=None, *, include_reusable: bool=False) -> dict[str, dict[str, Any]]:
    requested = {str(slot).strip().upper() for slot in slots}
    included = {str(slot).strip().upper() for slot in include_slots} if include_slots is not None else None
    plan_root = package_root / 'REDACTED_2897'
    if not plan_root.is_dir():
        return {}
    reservations: dict[str, dict[str, Any]] = {}
    for path in sorted(plan_root.glob('REDACTED_1264'), key=lambda item: slot_order_key(item.stem)):
        slot = path.stem.strip().upper()
        if not slot or slot in requested or (included is not None and slot not in included) or (not include_reusable and requested and all((initial_batch_reuse_allowed(slot, target) for target in requested))):
            continue
        try:
            plan = json.loads(path.read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError, json.JSONDecodeError, TypeError):
            continue
        if not isinstance(plan, dict) or plan.get('workflow_rejection'):
            continue
        plan_slot = str(plan.get('package', {}).get('slot', '')).strip().upper()
        if plan_slot != slot:
            raise ShotAllocationError(f'{path.name}REDACTED_4693')
        reservations[slot] = plan
    return reservations

def independent_original_sources(materials: dict[str, Any], document: dict[str, Any]) -> set[str]:
    requirement = str(document.get('REDACTED_1427', {}).get('current_requirement', {}).get('text', ''))
    grouped: dict[str, list[dict[str, Any]]] = {}
    for candidate in materials.get('visual_candidates', []):
        source = str(candidate.get('source_id', '')).replace('\\', '/')
        if source:
            grouped.setdefault(source, []).append(candidate)
    return {source for source, rows in grouped.items() if source in requirement.replace('\\', '/') and rows and all((row.get('usability') == 'reject' for row in rows))}

@dataclass(frozen=True)
class Demand:
    slot: str
    beat_index: int
    event_id: str
    voice_mode: str
    evidence_refs: frozenset[str]
    fixed_candidate_id: str | None
    source_id: str | None
    source_start_us: int | None
    source_end_us: int | None
    text: str
    visual_anchor_texts: tuple[str, ...]
    visual_unit_count: int
    visible_picture_required_us: int

def _candidate_id(candidate: dict[str, Any]) -> str:
    return str(candidate.get('candidate_id', '')).strip()

def _family(candidate: dict[str, Any]) -> str:
    return str(candidate.get('shot_family_id', '')).strip()

def _support_id(support: dict[str, Any]) -> str:
    return str(support.get('support_id', '')).strip()

def _support_refs(support: dict[str, Any]) -> frozenset[str]:
    return frozenset((str(item) for item in support.get('evidence_refs', []) if str(item)))

@lru_cache(maxsize=2048)
def _observed_subject_words(text: str) -> tuple[str, ...]:
    import jieba.posseg
    return tuple((token.word for token in jieba.posseg.cut(text) if len(token.word) >= 2 and token.flag.startswith('n')))

@lru_cache(maxsize=2048)
def visual_retrieval_intent(text: str) -> str:
    food_subjects = food_noun_spans(text)
    scene_text = text
    for _name, start, end in reversed(food_subjects):
        scene_text = scene_text[:start] + ' ' * (end - start) + scene_text[end:]
    nouns = _observed_subject_words(scene_text)
    if any((word.endswith(('REDACTED_4694', 'REDACTED_4695')) or word in {'REDACTED_4696', 'REDACTED_4697', 'REDACTED_4698', 'REDACTED_4699', 'REDACTED_4700', 'REDACTED_4701', 'REDACTED_4702', 'REDACTED_4703', 'REDACTED_4704'} for word in nouns)):
        return 'environment'
    if food_subjects:
        return 'food'
    if re.search('REDACTED_4705', text):
        return 'environment'
    if text_requests_food_visual(text):
        return 'food'
    return 'context'

def _subject_similarity(text: str, subjects: str) -> int:
    query = _observed_subject_words(text)
    words = _observed_subject_words(subjects)
    return max((int(100 * len(set(a) & set(b)) / max(len(set(a)), len(set(b)))) for a in query for b in words if len(set(a) & set(b)) >= 2), default=0)

def _unclassified_observed_food_head_match(anchor_text: str, candidate: dict[str, Any]) -> bool:
    food_names = [name for name, _start, _end in food_noun_spans(anchor_text)]
    if not food_names:
        return False
    heads = {name[-1] for name in food_names if len(name) >= 2}
    if not heads:
        return False
    morphology = 'REDACTED_4706'
    for subject in candidate.get('observed_subjects', []):
        observed = str(subject).strip()
        if not observed or food_noun_spans(observed):
            continue
        if any((re.search(re.escape(head) + morphology, observed) for head in heads)):
            return True
    return False

def observed_named_food_matches(text: str, candidate: dict[str, Any]) -> tuple[str, ...]:
    content_class = candidate.get('broll_content_class') or candidate_broll_content_priority(candidate)[1]
    if content_class not in {'food_or_dish_action', 'food_table_or_presenter', 'food_presentation_with_person', 'eating_reaction'}:
        return ()
    observed = _observed_picture_text(candidate)
    names = [name for name, _, _ in food_noun_spans(text) if len(name) > 1 and name not in {'REDACTED_4707', 'REDACTED_4708', 'REDACTED_104'} and (name in observed)]
    subjects = 'REDACTED_401'.join(map(str, candidate.get('observed_subjects', [])))
    names.extend((name for name in _observed_subject_words(subjects) if name in text and name not in {'REDACTED_4707', 'REDACTED_4708', 'REDACTED_104', 'REDACTED_4709', 'REDACTED_4710', 'REDACTED_4711', 'REDACTED_4712', 'REDACTED_85'}))
    return tuple(dict.fromkeys(names))

def candidate_retrieval_rank(anchor_text: str, candidate: dict[str, Any]) -> tuple[int, int]:
    anchor_text = visual_subject_text(anchor_text)
    requested = visual_content_groups(anchor_text)
    pictured = candidate_visual_groups(candidate)
    observed = _observed_picture_text(candidate)
    food_picture = pictured != {'REDACTED_4713'} or candidate_broll_content_priority({**candidate, 'visual_statement': observed})[0] <= 1
    subjects = 'REDACTED_401'.join(map(str, [*candidate.get('observed_subjects', []), *candidate.get('observed_scenes', [])]))
    intent = visual_retrieval_intent(anchor_text)
    content_class = candidate.get('broll_content_class') or candidate_broll_content_priority(candidate)[1]
    if intent == 'environment':
        environment = content_class == 'explicit_environment_bridge'
        main_scene = environment and candidate.get('content_focus') == 'other' and (candidate.get('face_visibility') != 'visible') and (not has_observed_store_identity(candidate))
        return (3 if main_scene else 2 if environment else 0, _subject_similarity(anchor_text, subjects) if environment else 0)
    named_match = any((word in anchor_text for word in _observed_subject_words(subjects)))
    named_match = named_match or any((fragment in anchor_text for subject in candidate.get('observed_subjects', []) for fragment in re.findall('REDACTED_4714', str(subject))))
    named_match = named_match or (food_picture and _unclassified_observed_food_head_match(anchor_text, candidate))
    soup_match = 'REDACTED_4715' in anchor_text and 'REDACTED_4715' in observed
    return (int(named_match or soup_match or (food_picture and any((name in observed for name, _, _ in food_noun_spans(anchor_text))))), int(bool(requested & pictured)))

def candidate_matches_visual_intent(text: str, candidate: dict[str, Any]) -> bool:
    if candidate.get('generated_visual_approval'):
        return True
    subject_text = visual_subject_text(text)
    intent = visual_retrieval_intent(subject_text)
    _, content_class = candidate_broll_content_priority(candidate)
    food_picture = content_class in {'food_or_dish_action', 'food_table_or_presenter', 'food_presentation_with_person', 'eating_reaction'}
    if intent == 'environment':
        if food_picture and food_noun_spans(subject_text):
            return True
        return content_class == 'explicit_environment_bridge' and candidate.get('content_focus') != 'person_or_face' and (candidate.get('classifier_content_class') != 'REDACTED_4716')
    if intent == 'food':
        return food_picture
    return True

def _observed_picture_text(candidate: dict[str, Any]) -> str:
    return 'REDACTED_401'.join(map(str, [candidate.get('visual_statement', ''), candidate.get('visible_evidence', ''), *candidate.get('observed_subjects', []), *candidate.get('observed_actions', []), *candidate.get('candidate_visual_observations', []), *candidate.get('retrieval_observations', [])]))

def candidate_visual_groups(candidate: dict[str, Any]) -> frozenset[str]:
    observed = _observed_picture_text(candidate)
    content_class = candidate.get('broll_content_class')
    if not content_class:
        _, content_class = candidate_broll_content_priority({**candidate, 'visual_statement': observed})
    if content_class == 'eating_reaction':
        return frozenset({'REDACTED_4717'})
    if content_class not in {'food_or_dish_action', 'food_table_or_presenter'}:
        return frozenset({'REDACTED_4713'})
    subjects = 'REDACTED_401'.join(map(str, candidate.get('observed_subjects', [])))
    groups = (visual_content_groups(subjects) or visual_content_groups(observed)) - {'REDACTED_4717'}
    return groups or frozenset({'REDACTED_4713'})

def text_requests_food_visual(text: str) -> bool:
    value = str(text).strip()
    if food_noun_spans(value):
        return True
    import jieba.posseg
    return any((token.flag.startswith('n') and token.word in {'REDACTED_4718', 'REDACTED_4709', 'REDACTED_158', 'REDACTED_104', 'REDACTED_4719', 'REDACTED_4708', 'REDACTED_97', 'REDACTED_4720', 'REDACTED_4721', 'REDACTED_339', 'REDACTED_298', 'REDACTED_4722', 'REDACTED_140', 'REDACTED_4723', 'REDACTED_4724', 'REDACTED_4725', 'REDACTED_4726', 'REDACTED_145', 'REDACTED_146', 'REDACTED_144', 'REDACTED_4715', 'REDACTED_4727', 'REDACTED_102', 'REDACTED_4728', 'REDACTED_4729', 'REDACTED_4730', 'REDACTED_4731', 'REDACTED_4732', 'REDACTED_4733'} or (token.flag.startswith('v') and token.word in {'REDACTED_4734', 'REDACTED_4735', 'REDACTED_4736', 'REDACTED_4737', 'REDACTED_4738', 'REDACTED_4739', 'REDACTED_4740', 'REDACTED_4741', 'REDACTED_4742', 'REDACTED_4743'}) or (token.flag.startswith(('n', 'v')) and token.word.endswith('REDACTED_4715')) for token in jieba.posseg.cut(value)))

def candidate_broll_content_priority(candidate: dict[str, Any]) -> tuple[int, str]:
    if candidate.get('generated_visual_approval'):
        return (2, 'clear_face_reaction') if candidate.get('content_focus') == 'person_or_face' else (4, 'irrelevant_human_motion_or_unclassified')
    tags = 'REDACTED_401'.join((str(value).strip() for value in candidate.get('proof_tags', []) if str(value).strip()))
    statement = 'REDACTED_401'.join((str(value).strip() for value in [candidate.get('visual_statement', ''), candidate.get('semantic_group', ''), *candidate.get('observed_subjects', []), *candidate.get('observed_actions', [])] if str(value).strip()))
    observed = f'{tags}REDACTED_401{statement}'
    classifier_class = str(candidate.get('classifier_content_class', '')).strip()
    focus = candidate.get('content_focus')
    if focus == 'food_or_preparation_action':
        if candidate.get('face_visibility') == 'visible':
            return (2, 'food_presentation_with_person')
        return (0, 'food_or_dish_action')
    action_picture = 'REDACTED_401'.join([str(candidate.get('visual_statement', '')), *map(str, candidate.get('observed_actions', []))])
    if focus == 'person_or_face' or classifier_class == 'REDACTED_3528':
        eating = any((re.search('REDACTED_4744', part) for part in re.split('REDACTED_4745', action_picture) if not re.search('REDACTED_4746', part)))
        if eating:
            return (2, 'eating_reaction')
        speaking = any((re.search('REDACTED_4747', part) for part in re.split('REDACTED_4745', action_picture) if not re.search('REDACTED_4746', part)))
        if classifier_class == 'REDACTED_3528' or speaking:
            return (4, 'talking_head_without_current_audio')
        if re.search('REDACTED_4748', action_picture):
            return (2, 'food_presentation_with_person')
        if re.search('REDACTED_4749', action_picture):
            return (2, 'clear_face_reaction')
        if has_observed_store_identity(candidate):
            return (3, 'explicit_environment_bridge')
        return (4, 'irrelevant_human_motion_or_unclassified')
    direct_picture = 'REDACTED_401'.join((str(support.get('visible_evidence', '')) for support in candidate.get('evidence_support', []) if isinstance(support, dict)))
    information_carrier = bool(re.search('REDACTED_4750', observed))
    physical_food_in_support = bool(re.search('REDACTED_4751', direct_picture))
    if information_carrier and (not physical_food_in_support):
        return (3, 'explicit_environment_bridge')
    food_terms = ('REDACTED_4718', 'REDACTED_4710', 'REDACTED_4719', 'REDACTED_4721', 'REDACTED_298', 'REDACTED_4722', 'REDACTED_4752', 'REDACTED_4753', 'REDACTED_319', 'REDACTED_135', 'REDACTED_134', 'REDACTED_4754', 'REDACTED_4755', 'REDACTED_4756', 'REDACTED_4757', 'REDACTED_4758', 'REDACTED_314', 'REDACTED_4759', 'REDACTED_4760', 'REDACTED_4761', 'REDACTED_4762', 'REDACTED_4763', 'REDACTED_4764', 'REDACTED_4765')
    face_terms = ('REDACTED_4766', 'REDACTED_4767', 'REDACTED_4768', 'REDACTED_4769', 'REDACTED_4770', 'REDACTED_4771', 'REDACTED_4772', 'REDACTED_4773', 'REDACTED_4774')
    environment_terms = ('REDACTED_4775', 'REDACTED_464', 'REDACTED_4776', 'REDACTED_4777', 'REDACTED_4778', 'REDACTED_4779', 'REDACTED_4780', 'REDACTED_4781', 'REDACTED_4698', 'REDACTED_4782', 'REDACTED_4783')
    named_food_spans = tuple(((name, start, end) for name, start, end in food_noun_spans(observed) if name not in {'REDACTED_4784', 'REDACTED_4785', 'REDACTED_1750', 'REDACTED_4786', 'REDACTED_4787', 'REDACTED_4788', 'REDACTED_4789', 'REDACTED_4790', 'REDACTED_4791', 'REDACTED_4792', 'REDACTED_4793', 'REDACTED_4794', 'REDACTED_4795'} and (not re.match('REDACTED_4796', observed[end:end + 6]))))
    food_present = bool(named_food_spans) or any((term in observed for term in food_terms))
    food_focus = food_present and (re.search('REDACTED_4797', observed) or re.search('REDACTED_4798', observed) or any((re.search('REDACTED_4799', observed[max(0, start - 16):end + 16]) for _name, start, end in named_food_spans)))
    environment_present = any((term in observed for term in environment_terms))
    concrete_food_picture = bool(re.search('REDACTED_4800', observed))
    if food_focus or classifier_class in {'REDACTED_3525', 'REDACTED_3527'}:
        return (0, 'food_or_dish_action')
    if environment_present and (not concrete_food_picture) and (classifier_class not in {'REDACTED_3526', 'REDACTED_3529'}):
        return (3, 'explicit_environment_bridge')
    if food_present or classifier_class in {'REDACTED_3526', 'REDACTED_3529'}:
        return (1, 'food_table_or_presenter')
    if any((term in observed for term in face_terms)):
        return (2, 'clear_face_reaction')
    if environment_present or classifier_class in {'REDACTED_4801', 'REDACTED_4802', 'REDACTED_4716'}:
        return (3, 'explicit_environment_bridge')
    if candidate.get('observed_scenes') and focus == 'other' and (candidate.get('face_visibility') != 'visible'):
        return (3, 'explicit_environment_bridge')
    return (4, 'irrelevant_human_motion_or_unclassified')

def independent_visual_allowed(candidate: dict[str, Any]) -> bool:
    return bool({'aroll', 'proof'}.intersection(candidate.get('allowed_roles', []))) and (candidate.get('food_framing') or {}).get('clarity') != 'unusable'

def unique_food_reuse_candidates(candidates: dict[str, dict[str, Any]]) -> frozenset[str]:
    groups, sources, closeups = ({}, {}, set())
    for cid, candidate in candidates.items():
        if candidate.get('usability') not in {'primary', 'supporting'} or candidate.get('generated_visual_approval') or candidate.get('REDACTED_1786') or (not independent_visual_allowed(candidate)) or (candidate_broll_content_priority(candidate)[0] > 1):
            continue
        source = str(candidate.get('source_id', '')).replace('\\', '/').casefold()
        if not source:
            continue
        observed = _observed_picture_text(candidate)
        names = {name for name, _, _ in food_noun_spans(observed)}
        keys = {('dish', name) for name in names} or {('group', name) for name in candidate_visual_groups(candidate) - {'REDACTED_4717'}}
        if not keys:
            keys = {('group', 'REDACTED_4713')}
        groups[cid] = keys
        if candidate_broll_content_priority(candidate)[0] == 0:
            closeups.add(cid)
        for key in keys:
            sources.setdefault(key, set()).add(source)
    return frozenset((cid for cid, keys in groups.items() if cid in closeups and all((len(sources[key]) == 1 for key in keys))))

def catalog_food_reuse_candidates(joint: dict[str, Any]) -> frozenset[str]:
    if 'unique_food_reuse_candidate_ids' in joint:
        return frozenset(joint['unique_food_reuse_candidate_ids'])
    if joint.get('selection_mode') == 'selected_cuts':
        return frozenset()
    return unique_food_reuse_candidates(joint.get('candidate_catalog', {}))

def visual_repetition_key(candidate: dict[str, Any]) -> tuple[str, ...]:
    source = str(candidate.get('visual_repetition_source') or candidate.get('source_id', '')).replace('\\', '/').casefold()
    if candidate.get('content_focus') == 'food_or_preparation_action':
        actions = tuple(sorted(set(map(str, candidate.get('observed_actions', [])))))
        subjects = tuple(sorted(set(map(str, candidate.get('observed_subjects', [])))))
        if actions and subjects:
            return (source, *subjects, '/', *actions)
    return (source,)

def _candidate_options(candidate: dict[str, Any], *, direct_only: bool) -> list[dict[str, Any]]:
    options: list[dict[str, Any]] = []
    for support in candidate.get('evidence_support', []):
        if not isinstance(support, dict) or not _support_id(support):
            continue
        if direct_only and str(support.get('level', '')).strip() != 'direct':
            continue
        options.append({'candidate': candidate, 'support': support})
    return options

def _demands(stories: dict[str, dict[str, Any]], copies: dict[str, dict[str, Any]], audio_programs: dict[str, dict[str, Any]] | None=None) -> list[Demand]:
    result: list[Demand] = []
    for slot in sorted(copies):
        events = {str(event['event_id']): event for event in stories[slot]['writing_context']['event_spine']}
        for beat_index, beat in enumerate(copies[slot].get('beats', [])):
            event_id = str(beat.get('event_id', ''))
            event = events.get(event_id)
            if event is None:
                raise ShotAllocationError(f'{slot}REDACTED_4177{beat_index}REDACTED_4803{event_id}')
            voice_mode = str(beat.get('voice_mode', ''))
            fixed = str(event.get('candidate_id', '')).strip() or None
            if voice_mode != 'original':
                fixed = None
            source_id = str(event.get('source_id', '')).strip() or None
            try:
                source_start_us = int(event['source_start_us'])
                source_end_us = int(event['source_end_us'])
            except (KeyError, TypeError, ValueError):
                source_start_us = None
                source_end_us = None
            if voice_mode == 'original':
                resolved = next((row for row in copies[slot].get('resolved_voice_sequence', []) if isinstance(row, dict) and str(row.get('event_id', '')) == event_id), {})
                source_ranges = [row for row in resolved.get('source_ranges', []) if isinstance(row, dict) and int(row.get('source_end_us', -1)) > int(row.get('source_start_us', -1))]
                if source_ranges:
                    source_start_us = min((int(row['source_start_us']) for row in source_ranges))
                    source_end_us = max((int(row['source_end_us']) for row in source_ranges))
            evidence_refs = frozenset((str(ref) for ref in beat.get('evidence_refs', []) if str(ref)))
            audio_segments = audio_programs.get(slot, {}).get('segments', []) if isinstance(audio_programs, dict) else []
            semantic_anchors = audio_programs.get(slot, {}).get('semantic_time_anchors', []) if isinstance(audio_programs, dict) else []
            visual_anchor_texts = tuple(dict.fromkeys((str(anchor.get('text', '')).strip() for anchor in semantic_anchors if isinstance(anchor, dict) and str(anchor.get('event_id', '')) == event_id and str(anchor.get('text', '')).strip())))
            event_audio_segments = [segment for segment in audio_segments if isinstance(segment, dict) and str(segment.get('delivery_event_id', '')) == event_id]
            if not event_audio_segments and beat_index < len(audio_segments):
                fallback = audio_segments[beat_index]
                if isinstance(fallback, dict):
                    event_audio_segments = [fallback]
            if voice_mode == 'original' and event_audio_segments and all((segment.get('visual_binding') == 'independent_voiceover' for segment in event_audio_segments)):
                voice_mode, fixed = ('original_voiceover', None)
            measured_voice_duration_us = sum((max(0, int(segment.get('timeline_end_us', 0)) - int(segment.get('timeline_start_us', 0))) for segment in event_audio_segments))
            maximum_visible_us = int(visible_shot_duration_contract()['target_max_us'])
            visible_picture_required_us = sum((max(0, int(segment.get('timeline_end_us', 0)) - int(segment.get('timeline_start_us', 0))) for segment in event_audio_segments if segment.get('mode') == 'tts' or segment.get('visual_binding') == 'independent_voiceover'))
            result.append(Demand(slot=slot, beat_index=beat_index, event_id=event_id, voice_mode=voice_mode, evidence_refs=evidence_refs, fixed_candidate_id=fixed, source_id=source_id, source_start_us=source_start_us, source_end_us=source_end_us, text=str(beat.get('text') or ''.join((str(value) for value in beat.get('caption_units', [])))), visual_anchor_texts=visual_anchor_texts, visual_unit_count=max(1, (measured_voice_duration_us + maximum_visible_us - 1) // maximum_visible_us) if measured_voice_duration_us else max(1, len([value for value in beat.get('caption_units', []) if str(value).strip()])), visible_picture_required_us=visible_picture_required_us))
    return result

def _display_key(option: dict[str, Any]) -> tuple[str, int, int, str, str]:
    candidate = option['candidate']
    support = option['support']
    return (str(candidate.get('source_id', '')).replace('\\', '/').casefold(), int(support.get('source_start_us', 0)), int(support.get('source_end_us', 0)), _candidate_id(candidate).casefold(), _support_id(support).casefold())

def _option_key(option: dict[str, Any]) -> tuple[str, str]:
    return (_candidate_id(option['candidate']), _support_id(option['support']))

def _row_display_key(row: dict[str, Any]) -> tuple[str, int, int, str, str]:
    return (str(row.get('source_id', '')).replace('\\', '/').casefold(), int(row.get('source_start_us', 0)), int(row.get('source_end_us', 0)), str(row.get('visual_candidate_id', '')).casefold(), str(row.get('visual_support_id', '')).casefold())

def _covers_original_event(option: dict[str, Any], demand: Demand) -> bool:
    candidate = option['candidate']
    support = option['support']
    return demand.voice_mode == 'original' and demand.source_id is not None and (demand.source_start_us is not None) and (demand.source_end_us is not None) and (str(candidate.get('source_id', '')).replace('\\', '/').casefold() == demand.source_id.replace('\\', '/').casefold()) and {'speaker_base', 'aroll'}.intersection((str(value) for value in candidate.get('allowed_roles', []))) and (str(support.get('level', '')).strip() == 'direct')

def _bounded_direct_options(demand: Demand, options: list[dict[str, Any]], *, claimed_candidate_ids: set[str], require_visual_intent: bool=True) -> list[dict[str, Any]]:
    food_visual_required = text_requests_food_visual(demand.text)
    by_candidate: dict[str, dict[str, Any]] = {}
    ranks: dict[str, tuple[Any, ...]] = {}
    for option in options:
        candidate = option['candidate']
        support = option['support']
        candidate_id = _candidate_id(candidate)
        if not candidate_id or candidate_id in claimed_candidate_ids:
            continue
        view = {**candidate, 'visible_evidence': str(support.get('visible_evidence', candidate.get('visual_statement', '')))}
        if require_visual_intent and (not any((candidate_matches_visual_intent(text, view) for text in demand.visual_anchor_texts or (demand.text,)))):
            continue
        proof_fit, observed_fit = candidate_retrieval_rank(demand.text, view)
        content_priority, _content_class = candidate_broll_content_priority(candidate)
        direct_refs = len(demand.evidence_refs & _support_refs(support))
        duration = max(0, int(support.get('source_end_us', 0)) - int(support.get('source_start_us', 0)))
        rank = (-proof_fit, 0 if not food_visual_required or content_priority <= 1 else 1, food_visual_required and candidate_face_visibility(candidate) != 'not_visible_in_observation', -observed_fit, -direct_refs, *(food_framing_rank(candidate) if food_visual_required else ()), -duration, _display_key(option))
        if candidate_id not in ranks or rank < ranks[candidate_id]:
            by_candidate[candidate_id] = option
            ranks[candidate_id] = rank
    ranked = sorted(by_candidate.values(), key=lambda row: ranks[_candidate_id(row['candidate'])])
    limit = max(1, int(demand.visual_unit_count))
    selected: list[dict[str, Any]] = []
    selected_ids: set[str] = set()
    sources: set[str] = set()

    def add(option: dict[str, Any]) -> bool:
        candidate = option['candidate']
        candidate_id = _candidate_id(candidate)
        if candidate_id in selected_ids:
            return False
        selected.append(option)
        selected_ids.add(candidate_id)
        source = str(candidate.get('source_id', '')).replace('\\', '/').casefold()
        if source:
            sources.add(source)
        return True

    def anchor_option_rank(anchor_text: str, option: dict[str, Any]) -> tuple[int, int, int, int]:
        candidate = option['candidate']
        support = option['support']
        content_priority, _content_class = candidate_broll_content_priority(candidate)
        food_fit = 2 - content_priority if text_requests_food_visual(anchor_text) and content_priority <= 1 else 0
        view = {**candidate, 'visible_evidence': str(support.get('visible_evidence', candidate.get('visual_statement', '')))}
        proof_fit, observed_fit = candidate_retrieval_rank(anchor_text, view)
        clean_food_view = int(food_fit > 0 and candidate_face_visibility(candidate) == 'not_visible_in_observation')
        return (proof_fit, food_fit, clean_food_view, observed_fit)
    anchor_needs: list[tuple[tuple[int, int, int, int], int, str]] = []
    for index, anchor_text in enumerate(demand.visual_anchor_texts):
        best = max((anchor_option_rank(anchor_text, option) for option in ranked), default=(0, 0, 0, 0))
        if any(best):
            anchor_needs.append((best, index, anchor_text))
    for _best, _index, anchor_text in sorted(anchor_needs, key=lambda item: (*(-value for value in item[0]), item[1])):
        if len(selected) >= limit:
            break
        matching = [option for option in ranked if _candidate_id(option['candidate']) not in selected_ids and candidate_matches_visual_intent(anchor_text, option['candidate'])]
        if not matching:
            break
        add(max(matching, key=lambda option: (*anchor_option_rank(anchor_text, option), *(-value for value in food_framing_rank(option['candidate'])))))
    deferred: list[dict[str, Any]] = []
    for option in ranked:
        if len(selected) >= limit:
            break
        candidate = option['candidate']
        source = str(candidate.get('source_id', '')).replace('\\', '/').casefold()
        if source and source in sources:
            deferred.append(option)
            continue
        add(option)
    for option in deferred:
        if len(selected) >= limit:
            break
        add(option)
    maximum_visible_us = int(visible_shot_duration_contract()['target_max_us'])

    def visible_capacity(option: dict[str, Any]) -> int:
        candidate = option['candidate']
        if not {'aroll', 'proof'}.intersection(candidate.get('allowed_roles', [])):
            return 0
        return min(maximum_visible_us, max((end - start for start, end in visual_support_source_ranges(option['support'])), default=0))

    def combined_visible_capacity(rows: list[dict[str, Any]]) -> int:
        by_source: dict[str, dict[str, Any]] = {}
        for option in rows:
            capacity = visible_capacity(option)
            if capacity <= 0:
                continue
            source = str(option['candidate'].get('source_id', '')).replace('\\', '/').casefold()
            source_row = by_source.setdefault(source, {'candidate_capacity': 0, 'ranges': []})
            source_row['candidate_capacity'] += capacity
            source_row['ranges'].extend(visual_support_source_ranges(option['support']))
        total = 0
        for source_row in by_source.values():
            merged: list[tuple[int, int]] = []
            for start, end in sorted(source_row['ranges']):
                if merged and start <= merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(merged[-1][1], end))
                else:
                    merged.append((start, end))
            physical_capacity = sum((end - start for start, end in merged))
            total += min(int(source_row['candidate_capacity']), physical_capacity)
        return total
    required_capacity = int(demand.visible_picture_required_us)
    if required_capacity:
        required_capacity += int(visible_shot_duration_contract()['target_min_us'])
    available_capacity = combined_visible_capacity(selected)
    if available_capacity < required_capacity:
        for option in ranked:
            if _candidate_id(option['candidate']) in selected_ids:
                continue
            capacity = visible_capacity(option)
            if capacity <= 0:
                continue
            add(option)
            available_capacity = combined_visible_capacity(selected)
            if available_capacity >= required_capacity:
                break
    claimed_candidate_ids.update(selected_ids)
    return selected

def _original_carrier_key(option: dict[str, Any], demand: Demand) -> tuple[int, int, int, tuple[str, int, int, str, str]]:
    support = option['support']
    support_start = int(support.get('source_start_us', 0))
    support_end = int(support.get('source_end_us', 0))
    demand_start = int(demand.source_start_us or 0)
    demand_end = int(demand.source_end_us or 0)
    covered = 0
    cursor = demand_start
    for left, right in sorted(visual_support_source_ranges(support)):
        left, right = (max(left, cursor), min(right, demand_end))
        if right > left:
            covered += right - left
            cursor = right
    missing = max(0, demand_end - demand_start - covered)
    excess = max(0, demand_start - support_start) + max(0, support_end - demand_end)
    boundary_drift = abs(support_start - demand_start) + abs(support_end - demand_end)
    return (missing, excess, boundary_drift, _display_key(option))

def _assignment_row(demand: Demand, option: dict[str, Any]) -> dict[str, Any]:
    candidate = option['candidate']
    support = option['support']
    return {'slot': demand.slot, 'beat_index': demand.beat_index, 'event_id': demand.event_id, 'voice_mode': demand.voice_mode, 'visual_candidate_id': _candidate_id(candidate), 'visual_support_id': _support_id(support), 'shot_family_id': _family(candidate), 'source_id': candidate.get('source_id'), 'source_start_us': support.get('source_start_us'), 'source_end_us': support.get('source_end_us'), 'support_level': support.get('level'), 'visible_evidence': support.get('visible_evidence'), 'evidence_refs': sorted(_support_refs(support)), 'allowed_roles': list(candidate.get('allowed_roles', []))}

def _original_carrier_assignment_row(demand: Demand, option: dict[str, Any]) -> dict[str, Any]:
    row = _assignment_row(demand, option)
    row['role'] = 'speaker_anchor'
    if demand.source_start_us is not None and demand.source_end_us is not None:
        row['source_start_us'] = demand.source_start_us
        row['source_end_us'] = demand.source_end_us
    return row

def _allocation_rows_conflict(base: dict[str, Any], other: dict[str, Any], shareable=frozenset()) -> bool:
    if base.get('slot') and base.get('slot') == other.get('slot'):
        return False
    if cross_slot_aroll_reuse_allowed(base, other, shareable):
        return False
    if base.get('visual_candidate_id') == other.get('visual_candidate_id'):
        return True
    if base.get('visual_support_id') == other.get('visual_support_id'):
        return True
    same_source = str(base.get('source_id', '')).replace('\\', '/').casefold() == str(other.get('source_id', '')).replace('\\', '/').casefold()
    if not same_source:
        return False
    return int(base.get('source_start_us', 0)) < int(other.get('source_end_us', 0)) and int(other.get('source_start_us', 0)) < int(base.get('source_end_us', 0))

def slot_order_key(slot: str) -> tuple[int, int, int, str]:
    value = str(slot).strip().upper()
    match = re.fullmatch('REDACTED_4804', value)
    if not match:
        return (2, 0, 0, value)
    letters, suffix = match.groups()
    if not suffix:
        excel_index = 0
        for letter in letters:
            excel_index = excel_index * 26 + ord(letter) - ord('A') + 1
        return (0, excel_index, 0, value)
    return (1, 0, int(suffix), value)

def collect_visual_reservations(materials: dict[str, Any], plans: dict[str, dict[str, Any]] | None) -> list[dict[str, Any]]:
    candidates = {_candidate_id(candidate): candidate for candidate in [*materials.get('visual_candidates', []), *reference_image_visual_candidates(materials)] if isinstance(candidate, dict) and _candidate_id(candidate)}
    reservations: list[dict[str, Any]] = []
    for slot in sorted(plans or {}, key=slot_order_key):
        plan = (plans or {})[slot]
        visual_program = plan.get('visual_program')
        if isinstance(visual_program, dict) and isinstance(visual_program.get('spans'), list):
            program_spans = [item for item in visual_program['spans'] if isinstance(item, dict)]
            upper_covers = sorted(((int(item.get('timeline_start_us', -1)), int(item.get('timeline_end_us', -1))) for item in program_spans if item.get('role') != 'speaker_anchor' and str(item.get('coverage_mode', 'full_frame')) != 'partial_overlay'))
            for visual_index, visual in enumerate(visual_program['spans']):
                if not isinstance(visual, dict):
                    continue
                candidate_id = str(visual.get('visual_candidate_id', '')).strip()
                support_id = str(visual.get('visual_support_id', '')).strip()
                candidate = candidates.get(candidate_id, {})
                try:
                    source_start_us = int(visual['source_start_us'])
                    source_end_us = int(visual['source_end_us'])
                except (KeyError, TypeError, ValueError) as exc:
                    raise ShotAllocationError(f'{slot}REDACTED_4805{visual_index}REDACTED_4806') from exc
                if source_end_us <= source_start_us:
                    raise ShotAllocationError(f'{slot}REDACTED_4805{visual_index}REDACTED_4807')
                visible_timeline_ranges = [(int(visual.get('timeline_start_us', -1)), int(visual.get('timeline_end_us', -1)))]
                if visual.get('role') == 'speaker_anchor':
                    visible_timeline_ranges = []
                    cursor = int(visual.get('timeline_start_us', -1))
                    visual_end = int(visual.get('timeline_end_us', -1))
                    for cover_start, cover_end in upper_covers:
                        if cover_end <= cursor or cover_start >= visual_end:
                            continue
                        if cover_start > cursor:
                            visible_timeline_ranges.append((cursor, min(cover_start, visual_end)))
                        cursor = max(cursor, cover_end)
                        if cursor >= visual_end:
                            break
                    if cursor < visual_end:
                        visible_timeline_ranges.append((cursor, visual_end))
                timeline_start = int(visual.get('timeline_start_us', -1))
                timeline_end = int(visual.get('timeline_end_us', -1))
                timeline_duration = timeline_end - timeline_start
                source_duration = source_end_us - source_start_us
                for visible_start, visible_end in visible_timeline_ranges:
                    if visible_end <= visible_start:
                        continue
                    mapped_start = source_start_us + round((visible_start - timeline_start) * source_duration / timeline_duration)
                    mapped_end = source_start_us + round((visible_end - timeline_start) * source_duration / timeline_duration)
                    reservations.append({'slot': str(slot).strip().upper(), 'visual_index': visual_index, 'visual_span_id': visual.get('visual_span_id'), 'visual_candidate_id': candidate_id, 'visual_support_id': support_id, 'role': str(visual.get('role', '')).strip(), 'shot_family_id': visual.get('shot_family_id') or _family(candidate), 'source_id': candidate.get('source_id') or visual.get('source_id') or Path(str(visual.get('source_path') or visual.get('path') or '')).name, 'source_start_us': mapped_start, 'source_end_us': mapped_end, 'visible_timeline_start_us': visible_start, 'visible_timeline_end_us': visible_end})
            continue
        for node_index, node in enumerate(plan.get('nodes', [])):
            if not isinstance(node, dict):
                continue
            try:
                hidden_visual_indices = carrier_only_visual_indices(node, label=f'{slot}REDACTED_2951{node_index}]')
            except VisualDiversityError as exc:
                raise ShotAllocationError(str(exc)) from exc
            for visual_index, visual in enumerate(node.get('visuals', [])):
                if not isinstance(visual, dict) or visual_index in hidden_visual_indices:
                    continue
                candidate_id = str(visual.get('visual_candidate_id', '')).strip()
                support_id = str(visual.get('visual_support_id', '')).strip()
                candidate = candidates.get(candidate_id, {})
                try:
                    source_start_us = int(visual['source_start_us'])
                    source_end_us = source_start_us + int(visual['duration_us'])
                except (KeyError, TypeError, ValueError) as exc:
                    raise ShotAllocationError(f'{slot}REDACTED_4808{node_index}REDACTED_4809{visual_index}REDACTED_4810') from exc
                if source_end_us <= source_start_us:
                    raise ShotAllocationError(f'{slot}REDACTED_4808{node_index}REDACTED_4809{visual_index}REDACTED_4811')
                reservations.append({'slot': str(slot).strip().upper(), 'node_index': node_index, 'visual_index': visual_index, 'visual_candidate_id': candidate_id, 'visual_support_id': support_id, 'role': str(visual.get('role', '')).strip(), 'shot_family_id': _family(candidate), 'source_id': candidate.get('source_id') or visual.get('source_id') or Path(str(visual.get('source_path') or visual.get('path') or '')).name, 'source_start_us': source_start_us, 'source_end_us': source_end_us})
    return reservations

def _is_aroll_reservation(row: dict[str, Any]) -> bool:
    return str(row.get('role', '')).strip() in {'speaker_anchor', 'speaker_base', 'aroll'}

def original_carrier_source_ids(materials: dict[str, Any]) -> set[str]:
    result: set[str] = set()
    for candidate in observed_visual_candidates(materials):
        if not isinstance(candidate, dict) or str(candidate.get('usability', '')) == 'reject' or (not {'speaker_base', 'aroll'}.intersection((str(value) for value in candidate.get('allowed_roles', [])))) or (not _candidate_options(candidate, direct_only=True)):
            continue
        source_id = str(candidate.get('source_id', '')).replace('\\', '/').casefold()
        if source_id:
            result.add(source_id)
    return result

def available_original_event_ids(materials: dict[str, Any], dialogue_events: list[dict[str, Any]], predecessor_plans: dict[str, dict[str, Any]] | None, *, independent_source_ids: set[str] | None=None, allow_voiceover_without_carrier: bool=False) -> set[str]:
    independent_sources = {str(value).replace('\\', '/').casefold() for value in independent_source_ids or set() if str(value)}
    carrier_sources = original_carrier_source_ids(materials)
    predecessor_ranges: list[tuple[str, int, int]] = []
    for row in collect_visual_reservations(materials, predecessor_plans):
        try:
            start_us = int(row.get('source_start_us'))
            end_us = int(row.get('source_end_us'))
        except (TypeError, ValueError):
            continue
        source_id = str(row.get('source_id', '')).replace('\\', '/').casefold()
        if source_id and end_us > start_us:
            predecessor_ranges.append((source_id, start_us, end_us))
    for plan in (predecessor_plans or {}).values():
        audio_program = plan.get('audio_program', {}) if isinstance(plan, dict) else {}
        for segment in audio_program.get('segments', []) if isinstance(audio_program, dict) else []:
            if not isinstance(segment, dict) or segment.get('mode') != 'original':
                continue
            source_id = str(segment.get('source_id', '')).replace('\\', '/').casefold()
            ranges = segment.get('source_ranges')
            if not isinstance(ranges, list) or not ranges:
                ranges = [segment]
            for source_range in ranges:
                if not isinstance(source_range, dict):
                    continue
                try:
                    start_us = int(source_range.get('source_start_us'))
                    end_us = int(source_range.get('source_end_us'))
                except (TypeError, ValueError):
                    continue
                if source_id and end_us > start_us:
                    predecessor_ranges.append((source_id, start_us, end_us))
    available: set[str] = set()
    for event in dialogue_events:
        if not isinstance(event, dict) or event.get('original_voice_available') is not True:
            continue
        event_id = str(event.get('source_event_id', '')).strip()
        source_id = str(event.get('source_id', '')).replace('\\', '/').casefold()
        if not event_id or not source_id:
            continue
        source_range = event.get('source_range', {})
        try:
            event_start_us = int(source_range.get('source_start_us'))
            event_end_us = int(source_range.get('source_end_us'))
        except (AttributeError, TypeError, ValueError):
            event_start_us = event_end_us = 0
        if event_end_us > event_start_us and any((source_id == reserved_source and event_start_us < reserved_end and (reserved_start < event_end_us) for reserved_source, reserved_start, reserved_end in predecessor_ranges)):
            continue
        if source_id in independent_sources or allow_voiceover_without_carrier:
            available.add(event_id)
            continue
        if source_id in carrier_sources:
            available.add(event_id)
    return available

def allocate_shot_families(materials: dict[str, Any], stories: dict[str, dict[str, Any]], copies: dict[str, dict[str, Any]], *, predecessor_plans: dict[str, dict[str, Any]] | None=None, audio_programs: dict[str, dict[str, Any]] | None=None, visual_layout: str=DUAL_TRACK, semantic_selection: bool=False) -> dict[str, Any]:
    visual_layout = resolve_visual_layout(visual_layout, default=DUAL_TRACK)
    candidates = {_candidate_id(candidate): candidate for candidate in observed_visual_candidates(materials) if isinstance(candidate, dict) and _candidate_id(candidate) and (str(candidate.get('usability', '')) != 'reject')}
    shareable = unique_food_reuse_candidates(candidates)
    missing_families = sorted((candidate_id for candidate_id, candidate in candidates.items() if not _family(candidate)))
    if missing_families:
        raise ShotAllocationError(f'REDACTED_4812{missing_families[:8]}')
    if len(stories) == 1 and permitted_slots(stories) == set(stories):
        predecessor_plans = {}
    reservations = collect_visual_reservations(materials, predecessor_plans)
    visual_history = reservations if visual_layout == SINGLE_TRACK else []
    if visual_layout == SINGLE_TRACK:
        reservations = []
    predecessor_conflicts: dict[tuple[str, ...], bool] = {}

    def conflicts_predecessor(row: dict[str, Any]) -> bool:
        key = (str(row.get('slot', '')), str(row.get('role', '')), str(row.get('visual_candidate_id', '')), str(row.get('visual_support_id', '')))
        if key not in predecessor_conflicts:
            predecessor_conflicts[key] = any((_allocation_rows_conflict(row, reservation, shareable) for reservation in reservations))
        return predecessor_conflicts[key]
    independent_sources = {slot: independent_original_sources(materials, document) for slot, document in copies.items()}
    has_independent_voice = any((segment.get('visual_binding') == 'independent_voiceover' for program in (audio_programs or {}).values() for segment in program.get('segments', [])))
    demands = _demands(stories, copies, audio_programs if visual_layout == DUAL_TRACK or has_independent_voice else None)
    compatible_options = sorted((option for candidate in candidates.values() for option in _candidate_options(candidate, direct_only=False)), key=_display_key)
    direct_options = [option for option in compatible_options if str(option['support'].get('level', '')).strip() == 'direct']
    demands = [replace(demand, voice_mode='original_voiceover', fixed_candidate_id=None) if demand.voice_mode == 'original' and (str(demand.source_id).replace('\\', '/') in independent_sources[demand.slot] or (visual_layout == DUAL_TRACK and (not any((_covers_original_event(option, demand) for option in compatible_options))))) else demand for demand in demands]
    options: dict[Demand, list[dict[str, Any]]] = {}
    authored_visuals = {(slot, str(beat['delivery_event_id'])): set(beat.get('visual_candidate_ids', [])) for slot, document in stories.items() if document.get('editing_route') == 'music_led' for beat in document.get('delivery_story', {}).get('beats', []) if beat.get('origin') == 'visual'}
    eligible_supports: dict[str, list[dict[str, Any]]] = {slot: [] for slot in copies}
    original_carriers: dict[Demand, dict[str, Any]] = {}
    original_carrier_evidence: dict[Demand, list[dict[str, Any]]] = {}
    for demand in demands:
        if demand.voice_mode != 'original':
            continue
        observed_carriers = [option for option in compatible_options if _covers_original_event(option, demand)]
        if not observed_carriers:
            raise ShotAllocationError(f'{demand.slot}REDACTED_4177{demand.beat_index}REDACTED_4813{demand.source_id}:{demand.source_start_us}-{demand.source_end_us}')
        carriers = [option for option in observed_carriers if not any((_allocation_rows_conflict(_original_carrier_assignment_row(demand, option), reservation) for reservation in reservations if not _is_aroll_reservation(reservation)))]
        if not carriers:
            blocked_slots = sorted({str(reservation.get('slot', '')) for option in observed_carriers for reservation in reservations if _allocation_rows_conflict(_original_carrier_assignment_row(demand, option), reservation) and (not _is_aroll_reservation(reservation)) and str(reservation.get('slot', ''))}, key=slot_order_key)
            raise ShotAllocationError(f"{demand.slot}REDACTED_4177{demand.beat_index}REDACTED_4814{','.join(blocked_slots) or 'REDACTED_1981'}REDACTED_4815{demand.event_id} {demand.source_id}:{demand.source_start_us}-{demand.source_end_us}REDACTED_4816")
        original_carrier_evidence[demand] = carriers
        original_carriers[demand] = min(carriers, key=lambda option: _original_carrier_key(option, demand))
    original_carrier_uses = [_original_carrier_assignment_row(demand, option) for demand, option in original_carriers.items()]
    for demand in demands:
        selectable = [option for option in direct_options if generated_visual_for_slot(option['candidate'], demand.slot) and independent_visual_allowed(option['candidate']) and (not conflicts_predecessor(_assignment_row(demand, option))) and (not any((_allocation_rows_conflict(_assignment_row(demand, option), carrier_use, shareable) for carrier_use in original_carrier_uses)))]
        if (demand.slot, demand.event_id) in authored_visuals:
            selected_ids = authored_visuals[demand.slot, demand.event_id]
            selectable = [option for option in selectable if _candidate_id(option['candidate']) in selected_ids]
        bounded = selectable if semantic_selection else _bounded_direct_options(demand, selectable, claimed_candidate_ids={str(row['visual_candidate_id']) for row in original_carrier_uses if row.get('slot') == demand.slot}, require_visual_intent=visual_layout != SINGLE_TRACK)
        if demand.voice_mode == 'original':
            carrier = original_carriers[demand]
            options[demand] = [carrier]
            exposed = [*bounded]
            exposed_keys = {_option_key(option) for option in exposed}
            for observed_carrier in original_carrier_evidence[demand]:
                if _option_key(observed_carrier) not in exposed_keys:
                    exposed.append(observed_carrier)
                    exposed_keys.add(_option_key(observed_carrier))
        else:
            options[demand] = bounded
            exposed = bounded
        if not exposed:
            raise ShotAllocationError(f'{demand.slot}REDACTED_4177{demand.beat_index}REDACTED_4817')
        eligible_supports[demand.slot].append({'beat_index': demand.beat_index, 'event_id': demand.event_id, 'supports': [_assignment_row(demand, option) for option in exposed]})
    demands_by_beat = {(demand.slot, demand.beat_index): demand for demand in demands}
    for slot, beat_rows in eligible_supports.items():
        for beat_row in beat_rows:
            demand = demands_by_beat[slot, int(beat_row['beat_index'])]
            selectable_keys = {(str(row.get('visual_candidate_id', '')), str(row.get('visual_support_id', ''))) for row in beat_row['supports']} if demand.voice_mode == 'original' else {_option_key(option) for option in options[demand]}
            original_carrier_keys = {_option_key(option) for option in options[demand]} if demand.voice_mode == 'original' else set()
            original_carrier_evidence_keys = {_option_key(option) for option in original_carrier_evidence.get(demand, [])}
            for support in beat_row['supports']:
                allowed_roles = set(support.get('allowed_roles', []))
                eligible_roles: list[str] = []
                support_key = (str(support.get('visual_candidate_id', '')), str(support.get('visual_support_id', '')))
                if support_key in original_carrier_keys:
                    eligible_roles.append('speaker_base')
                    support['purpose'] = 'original_event_carrier'
                elif support_key in original_carrier_evidence_keys:
                    eligible_roles.append('speaker_base')
                    support['purpose'] = 'original_event_carrier_evidence'
                predecessor_available = not conflicts_predecessor(support)
                if support_key in selectable_keys and predecessor_available and (support_key not in original_carrier_evidence_keys):
                    eligible_roles.extend((role for role in ('aroll', 'proof', 'speaker_base') if role in allowed_roles))
                elif support_key not in original_carrier_evidence_keys and 'proof' in allowed_roles:
                    eligible_roles.append('proof')
                    support['purpose'] = 'proof_exact_slice_pending'
                support['eligible_roles'] = eligible_roles
    for slot, story in stories.items():
        override = story.get('delivery_story', {}).get('source_voice_override', {})
        if not (isinstance(override, dict) and override.get('mode') == 'replace_unintelligible_original_with_tts'):
            continue
        source_refs = {f'REDACTED_2230{str(item).strip()}' for item in override.get('source_event_ids', []) if str(item).strip()}
        carrier_rows = [support for beat_row in eligible_supports.get(slot, []) for support in beat_row.get('supports', []) if 'speaker_base' in support.get('allowed_roles', []) and source_refs.intersection((str(ref) for ref in support.get('evidence_refs', [])))]
        if not carrier_rows:
            raise ShotAllocationError(f'{slot}REDACTED_4818')
        distinct_carriers = {(str(row.get('visual_candidate_id', '')), str(row.get('visual_support_id', ''))): row for row in carrier_rows}
        for carrier_key, carrier in distinct_carriers.items():
            for beat_row in eligible_supports.get(slot, []):
                existing_row = next((row for row in beat_row.get('supports', []) if (str(row.get('visual_candidate_id', '')), str(row.get('visual_support_id', ''))) == carrier_key), None)
                if existing_row is None:
                    existing_row = dict(carrier)
                    existing_row['beat_index'] = int(beat_row['beat_index'])
                    existing_row['event_id'] = str(beat_row['event_id'])
                    beat_row['supports'].append(existing_row)
                roles = existing_row.setdefault('eligible_roles', [])
                if 'speaker_base' not in roles:
                    roles.append('speaker_base')
                existing_row['purpose'] = 'transcript_tts_aroll_carrier'
    for beat_rows in eligible_supports.values():
        beat_rows.sort(key=lambda row: int(row['beat_index']))
        for beat_row in beat_rows:
            beat_row['supports'].sort(key=_row_display_key)
    return {'selection_mode': 'minimum_bound_pictures_before_anchor_authoring', 'display_order': 'source_time_only_not_quality_rank', 'eligible_supports': eligible_supports, 'predecessor_visual_reservations': reservations, 'predecessor_visual_history': visual_history}

def _retained_hidden_tts_backing(plan: dict[str, Any], span: dict[str, Any], materials: dict[str, Any]) -> bool:
    if span.get('role') != 'speaker_anchor' or span.get('carrier_only') is not True or span.get('audio_policy') != 'mute' or (float(span.get('volume', 1)) != 0) or (span.get('boundary_review') not in {'tts_hidden_carrier', 'voiceover_hidden_carrier'}):
        return False
    try:
        from scripts.aheng_visual_revision import visual_revision_sequence
    except ImportError:
        from aheng_visual_revision import visual_revision_sequence
    visible_ids = {identity for row in visual_revision_sequence(plan['visual_program']) for identity in row['visual_span_ids']}
    if span['visual_span_id'] in visible_ids:
        return False
    left, right = (int(span['timeline_start_us']), int(span['timeline_end_us']))
    audio = [row for row in plan.get('audio_program', {}).get('segments', []) if int(row['timeline_start_us']) < right and int(row['timeline_end_us']) > left]
    if not audio or any((row.get('mode') != 'tts' for row in audio)) or set(span.get('supports_audio_segment_ids', [])) != {row['audio_segment_id'] for row in audio}:
        return False
    root = Path(plan['package']['root']).resolve()
    source_path = Path(span['source_path']).resolve()
    source = next((row for row in materials.get('materials', []) if (root / row['file']).resolve() == source_path), None)
    if source is None or not source_path.is_relative_to(root) or (not source_path.is_file()):
        return False
    return source_path.stat().st_size == int(source['bytes']) and 0 <= int(span['source_start_us']) < int(span['source_end_us']) <= int(source['duration_us'])

def validate_plan_support_bindings(materials: dict[str, Any], stories: dict[str, dict[str, Any]], copies: dict[str, dict[str, Any]], plans: dict[str, dict[str, Any]], *, predecessor_plans: dict[str, dict[str, Any]] | None=None, allocation: dict[str, Any] | None=None, visual_eligibility: dict[str, list[dict[str, Any]]] | None=None, recover_committed_slots: set[str] | None=None) -> None:
    if len(stories) == 1 and permitted_slots(stories) == set(stories):
        predecessor_plans = {}
    recover_committed_plans = allocation is None
    recover_slots = {str(value).strip().upper() for value in recover_committed_slots or set()}
    plan_audio_programs = {slot: plan.get('audio_program', {}) for slot, plan in plans.items() if isinstance(plan, dict)}
    plan_layouts = {resolve_visual_layout(plan.get('project', {}).get('visual_layout'), default=DUAL_TRACK) for plan in plans.values() if isinstance(plan, dict)}
    if len(plan_layouts) > 1:
        raise ShotAllocationError('REDACTED_4819')
    plan_visual_layout = next(iter(plan_layouts), DUAL_TRACK)
    demands = {(row.slot, row.beat_index): row for row in _demands(stories, copies, plan_audio_programs)}
    candidates = {_candidate_id(row): row for row in [*observed_visual_candidates(materials), *reference_image_visual_candidates(materials)] if isinstance(row, dict) and str(row.get('usability', '')) != 'reject'}
    shareable = unique_food_reuse_candidates(candidates)
    if allocation is None:
        allocation = allocate_shot_families(materials, stories, copies, predecessor_plans=predecessor_plans, audio_programs=plan_audio_programs, visual_layout=plan_visual_layout, semantic_selection=any((p.get('project', {}).get('visual_selection_policy') == 'semantic_match_unique_source_v1' for p in plans.values())))

    def committed_option(candidate_id: str, support_id: str) -> dict[str, Any] | None:
        return next((option for option in _candidate_options(candidates.get(candidate_id, {}), direct_only=False) if _support_id(option['support']) == support_id), None)
    eligible: dict[tuple[str, int, str, str, str], dict[str, Any]] = {}
    for slot, rows in allocation['eligible_supports'].items():
        for row in rows:
            beat_index = int(row['beat_index'])
            for support in row['supports']:
                for role in support.get('eligible_roles', []):
                    key = (slot, beat_index, str(role), str(support['visual_candidate_id']), str(support['visual_support_id']))
                    eligible[key] = support
    for owner_slot, rows in (visual_eligibility or {}).items():
        if owner_slot not in plans or not isinstance(rows, list):
            continue
        beat_indices_by_event: dict[str, list[int]] = {}
        for beat_index, beat in enumerate(copies.get(owner_slot, {}).get('beats', [])):
            if not isinstance(beat, dict):
                continue
            event_id = str(beat.get('event_id', '')).strip()
            if event_id:
                beat_indices_by_event.setdefault(event_id, []).append(beat_index)
        for row in rows:
            if not isinstance(row, dict):
                continue
            event_id = str(row.get('event_id', '')).strip()
            for authored in row.get('options', []):
                if not isinstance(authored, dict):
                    continue
                candidate_id = str(authored.get('visual_candidate_id', '')).strip()
                support_id = str(authored.get('visual_support_id', '')).strip()
                option = committed_option(candidate_id, support_id)
                if option is None:
                    continue
                roles = {str(value) for value in authored.get('eligible_roles', [])} & {str(value) for value in option['candidate'].get('allowed_roles', [])} & {'aroll', 'proof', 'speaker_base'}
                for beat_index in beat_indices_by_event.get(event_id, []):
                    demand = demands.get((owner_slot, beat_index))
                    if demand is None:
                        continue
                    support = _assignment_row(demand, option)
                    support['eligible_roles'] = sorted(roles)
                    support['purpose'] = authored.get('purpose')
                    support['character_speaker_carrier'] = authored.get('character_speaker_carrier') is True
                    for actual_role in roles:
                        eligible[owner_slot, beat_index, actual_role, candidate_id, support_id] = support
    for slot, plan in plans.items():
        recover_committed_plan = recover_committed_plans or slot in recover_slots
        visual_layout = resolve_visual_layout(plan.get('project', {}).get('visual_layout'), default=DUAL_TRACK)
        nodes = plan.get('nodes', [])
        if len(nodes) != len(copies[slot].get('beats', [])):
            raise ShotAllocationError(f'{slot}REDACTED_4820')
        try:
            from scripts.aheng_visual_repetition import assert_repetition_budget
        except ImportError:
            from aheng_visual_repetition import assert_repetition_budget
        try:
            assert_repetition_budget(plan, label=slot)
        except ValueError as exc:
            raise ShotAllocationError(str(exc)) from exc
        if isinstance(plan.get('visual_program'), dict):
            program_layout = resolve_visual_layout(plan['visual_program'].get('visual_layout'), default=DUAL_TRACK)
            if program_layout != visual_layout:
                raise ShotAllocationError(f'{slot}REDACTED_4821')
            audio_segments = plan.get('audio_program', {}).get('segments', [])
            segment_beats = {str(segment.get('audio_segment_id', '')): index for index, segment in enumerate(audio_segments) if isinstance(segment, dict)}
            role_map = {'speaker_anchor': 'speaker_base', 'proof': 'proof', 'establishing': 'aroll', 'reaction': 'aroll'}
            for span_index, span in enumerate(plan['visual_program'].get('spans', [])):
                if visual_layout == SINGLE_TRACK and span.get('carrier_only') is True:
                    raise ShotAllocationError(f'{slot}REDACTED_4822')
                candidate_id = str(span.get('visual_candidate_id', '')).strip()
                if candidate_id not in candidates and recover_committed_plan and _retained_hidden_tts_backing(plan, span, materials):
                    continue
                if candidate_id not in candidates:
                    raise ShotAllocationError(f'{slot}REDACTED_4823{span_index}REDACTED_4824{candidate_id}')
                try:
                    validate_generated_visual_use(candidates.get(candidate_id, {}), slot, span)
                except ValueError as exc:
                    raise ShotAllocationError(str(exc)) from exc
                support_id = str(span.get('visual_support_id', '')).strip()
                role = role_map.get(str(span.get('role', '')).strip(), '')
                hidden_lower_carrier = role == 'speaker_base' and span.get('carrier_only') is True and (str(span.get('boundary_review', '')) in {'tts_hidden_carrier', 'voiceover_hidden_carrier', 'original_picture_gap_carrier'})
                supported_ids_for_carrier = span.get('supports_audio_segment_ids', [])
                carrier_binding_receipt = span.get('visible_tts_carrier_binding')
                receipt_bound_tts_carrier = isinstance(carrier_binding_receipt, dict) and carrier_binding_receipt.get('contract_version') == 1 and (carrier_binding_receipt.get('audio_segment_ids') == supported_ids_for_carrier) and (carrier_binding_receipt.get('delivery_event_ids') == [str(segment.get('delivery_event_id', '')) for segment_id in supported_ids_for_carrier for segment in audio_segments if str(segment.get('audio_segment_id', '')) == str(segment_id)])
                registered_visible_tts_carrier = role == 'speaker_base' and span.get('canonical_lower_carrier') is True and (span.get('boundary_review') == 'tts_hidden_carrier') and isinstance(supported_ids_for_carrier, list) and bool(supported_ids_for_carrier) and all((any((str(segment.get('audio_segment_id', '')) == str(segment_id) and segment.get('mode') == 'tts' for segment in audio_segments)) for segment_id in supported_ids_for_carrier)) and (receipt_bound_tts_carrier or recover_committed_plan or all(((slot, segment_beats.get(str(segment_id)), 'speaker_base', candidate_id, support_id) in eligible for segment_id in supported_ids_for_carrier)))
                registered_character_speaker_carrier = role == 'speaker_base' and span.get('canonical_lower_carrier') is not True and (span.get('character_speaker_carrier') is True) and (span.get('boundary_review') in {'direct_semantic_candidate_projection', 'existing_visible_program_projection'}) and isinstance(supported_ids_for_carrier, list) and bool(supported_ids_for_carrier) and all((any((str(segment.get('audio_segment_id', '')) == str(segment_id) and segment.get('mode') == 'tts' for segment in audio_segments)) for segment_id in supported_ids_for_carrier)) and all((beat_index is not None and isinstance(eligible.get((slot, beat_index, 'speaker_base', candidate_id, support_id)), dict) for beat_index in (segment_beats.get(str(segment_id)) for segment_id in supported_ids_for_carrier)))
                pictured = candidates.get(candidate_id, {})
                if pictured and (not hidden_lower_carrier) and (not registered_visible_tts_carrier) and (not registered_character_speaker_carrier) and (not independent_visual_allowed(pictured)):
                    overlapping_voice = [segment for segment in audio_segments if int(segment.get('timeline_start_us', 0)) < int(span.get('timeline_end_us', 0)) and int(segment.get('timeline_end_us', 0)) > int(span.get('timeline_start_us', 0))]
                    source = str(pictured.get('source_id', '')).replace('\\', '/').casefold()
                    if not overlapping_voice or any((segment.get('mode') != 'original' or str(segment.get('source_id', '')).replace('\\', '/').casefold() != source for segment in overlapping_voice)):
                        raise ShotAllocationError(f'{slot}REDACTED_4823{span_index}REDACTED_4825{candidate_id}')
                if role == 'speaker_base':
                    supported_ids = span.get('supports_audio_segment_ids', [])
                    if isinstance(supported_ids, list) and supported_ids:
                        first_segment = next((item for item in audio_segments if isinstance(item, dict) and str(item.get('audio_segment_id', '')) == str(supported_ids[0])), None)
                        if isinstance(first_segment, dict) and (first_segment.get('mode') == 'tts' or first_segment.get('visual_binding') == 'independent_voiceover' or (span.get('boundary_review') == 'original_picture_gap_carrier' and span.get('carrier_only') is True)):
                            beat_indices = [segment_beats.get(str(segment_id)) for segment_id in supported_ids]
                            role = next((actual_role for actual_role in ('aroll', 'proof', 'speaker_base') if all((beat_index is not None and (slot, beat_index, actual_role, candidate_id, support_id) in eligible for beat_index in beat_indices))), '')
                            if not role:
                                role = next((actual_role for actual_role in ('aroll', 'proof', 'speaker_base') if all((beat_index is not None and any((int(row.get('beat_index', -1)) == beat_index and any((str(candidate_support.get('visual_candidate_id', '')) == candidate_id and str(candidate_support.get('visual_support_id', '')) == support_id and (actual_role in set(candidate_support.get('allowed_roles', []))) for candidate_support in row.get('supports', []))) for row in allocation['eligible_supports'].get(slot, []))) for beat_index in beat_indices))), '')
                            if not role and (hidden_lower_carrier or registered_visible_tts_carrier):
                                option = committed_option(candidate_id, support_id)
                                allowed_roles = set((option or {}).get('candidate', {}).get('allowed_roles', []))
                                role = next((actual_role for actual_role in ('aroll', 'proof', 'speaker_base') if actual_role in allowed_roles), '')
                            if not role and recover_committed_plan:
                                option = committed_option(candidate_id, support_id)
                                allowed_roles = set((option or {}).get('candidate', {}).get('allowed_roles', []))
                                role = next((actual_role for actual_role in ('aroll', 'proof', 'speaker_base') if actual_role in allowed_roles and all((index is not None for index in beat_indices))), '')
                supported_ids = span.get('supports_audio_segment_ids', [])
                if not role or not isinstance(supported_ids, list) or (not supported_ids):
                    raise ShotAllocationError(f"{slot}REDACTED_4823{span_index}REDACTED_4826{span.get('role')!r}REDACTED_4827{role!r}REDACTED_4828{supported_ids!r}REDACTED_4829{span.get('timeline_start_us')!r}-{span.get('timeline_end_us')!r}REDACTED_3179{span.get('boundary_review')!r}REDACTED_4830{span.get('carrier_only')!r}")
                matched_supports: list[dict[str, Any]] = []
                canonical_original_carrier = role == 'speaker_base' and span.get('canonical_lower_carrier') is True and (span.get('boundary_review') == 'original_event_carrier')
                try:
                    start = int(span.get('display_source_start_us', span['source_start_us']))
                    end = int(span['source_end_us'])
                except (KeyError, TypeError, ValueError) as exc:
                    raise ShotAllocationError(f'{slot}REDACTED_4823{span_index}REDACTED_4831') from exc
                for segment_id in supported_ids:
                    beat_index = segment_beats.get(str(segment_id))
                    if beat_index is None:
                        raise ShotAllocationError(f'{slot}REDACTED_4823{span_index}REDACTED_4832{segment_id}')
                    if canonical_original_carrier:
                        demand = demands[slot, beat_index]
                        support = next((_assignment_row(demand, option) for option in _candidate_options(candidates.get(candidate_id, {}), direct_only=True) if _option_key(option) == (candidate_id, support_id) and _covers_original_event(option, demand)), None)
                    else:
                        support = eligible.get((slot, beat_index, role, candidate_id, support_id))
                    if not canonical_original_carrier and support is None and (role in {'aroll', 'proof', 'speaker_base'}):
                        support = next((candidate_support for row in allocation['eligible_supports'].get(slot, []) if int(row.get('beat_index', -1)) == beat_index for candidate_support in row.get('supports', []) if str(candidate_support.get('visual_candidate_id', '')) == candidate_id and str(candidate_support.get('visual_support_id', '')) == support_id and (role in set(candidate_support.get('allowed_roles', [])))), None)
                        if support is None and (recover_committed_plan or hidden_lower_carrier or registered_visible_tts_carrier):
                            option = committed_option(candidate_id, support_id)
                            if role in set((option or {}).get('candidate', {}).get('allowed_roles', [])):
                                support = _assignment_row(demands[slot, beat_index], option)
                        exact_use = {'slot': slot, 'role': span.get('role'), 'visual_candidate_id': candidate_id, 'source_id': (support or {}).get('source_id', span.get('source_id', '')), 'source_start_us': start, 'source_end_us': end}
                        if support is not None and any((visual_uses_conflict(exact_use, reservation, shareable) for reservation in allocation.get('predecessor_visual_reservations', []) if not (span.get('role') == 'speaker_anchor' and _is_aroll_reservation(reservation)))):
                            support = None
                    if support is None:
                        raise ShotAllocationError(f'{slot}REDACTED_4177{beat_index}REDACTED_4823{span_index}REDACTED_4833{role}:{candidate_id}/{support_id}')
                    matched_supports.append(support)
                for support in matched_supports:
                    support_start = int(support['source_start_us'])
                    support_end = int(support['source_end_us'])
                    if not canonical_original_carrier and (start < support_start or end <= start or end > support_end) or (canonical_original_carrier and end <= start):
                        raise ShotAllocationError(f'{slot}REDACTED_4823{span_index}REDACTED_4834{start}-{end}REDACTED_4835{support_start}-{support_end}')
                    family_id = str(span.get('shot_family_id', '')).strip()
                    if family_id != str(support.get('shot_family_id', '')).strip():
                        raise ShotAllocationError(f'{slot}REDACTED_4823{span_index}REDACTED_4836')
                if canonical_original_carrier:
                    continue
                if role == 'speaker_base' and span.get('carrier_only') is True:
                    continue
            continue
        for beat_index, node in enumerate(nodes):
            try:
                hidden_visual_indices = carrier_only_visual_indices(node, label=f'{slot}REDACTED_2951{beat_index}]')
            except VisualDiversityError as exc:
                raise ShotAllocationError(str(exc)) from exc
            for visual_index, visual in enumerate(node.get('visuals', [])):
                candidate_id = str(visual.get('visual_candidate_id', '')).strip()
                support_id = str(visual.get('visual_support_id', '')).strip()
                role = str(visual.get('role', '')).strip()
                key = (slot, beat_index, role, candidate_id, support_id)
                support = eligible.get(key)
                if support is None:
                    raise ShotAllocationError(f'{slot}REDACTED_4177{beat_index}REDACTED_4809{visual_index}REDACTED_4833{role}:{candidate_id}/{support_id}')
                try:
                    start = int(visual['source_start_us'])
                    end = start + int(visual['duration_us'])
                    support_start = int(support['source_start_us'])
                    support_end = int(support['source_end_us'])
                except (KeyError, TypeError, ValueError) as exc:
                    raise ShotAllocationError(f'{slot}REDACTED_4177{beat_index}REDACTED_4809{visual_index}REDACTED_4831') from exc
                if start < support_start or end <= start or end > support_end:
                    raise ShotAllocationError(f'{slot}REDACTED_4177{beat_index}REDACTED_4809{visual_index}REDACTED_4834{start}-{end}REDACTED_4835{support_start}-{support_end}')
