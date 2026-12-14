from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import sys
import wave
from functools import lru_cache
from pathlib import Path
from typing import Any
from jsonschema import Draft202012Validator
try:
    from scripts.aheng_speech_events import project_registered_whole_take_range
    from scripts.aheng_stage_contracts import BATCH_CONTENT_TASK, stories_are_near_duplicates, story_progression_events
    from scripts.jianying.plan_builder import CAPTION_MAX_CHARS
    from scripts.material_source import GENERIC_PRODUCT_LABELS, MaterialSourceError, material_consumption_view, validate_material_source, validate_voice_policy
except ImportError:
    from aheng_speech_events import project_registered_whole_take_range
    from aheng_stage_contracts import BATCH_CONTENT_TASK, stories_are_near_duplicates, story_progression_events
    from jianying.plan_builder import CAPTION_MAX_CHARS
    from material_source import GENERIC_PRODUCT_LABELS, MaterialSourceError, material_consumption_view, validate_material_source, validate_voice_policy

class SourceValidationError(RuntimeError):
    pass
ROOT = Path(__file__).resolve().parents[1]
STORY_SCHEMA = ROOT / 'schemas' / 'commercial_story.schema.json'
OUTPUT_SCHEMA = ROOT / 'schemas' / 'commercial_copy_output.schema.json'
ZIGOU_CORPUS_PATH = (ROOT / 'skills' / 'REDACTED_1' / 'references' / 'REDACTED_2').resolve()
ZIGOU_FUNCTIONS_PATH = (ROOT / 'skills' / 'REDACTED_1' / 'references' / 'zigou-copy-functions.json').resolve()
ZIGOU_VIDEO_ROOT = (ROOT / 'assets' / 'REDACTED_3' / 'zigou').resolve()
FACT_GROUPS = ('offer', 'products', 'proofs', 'convenience', 'location', 'audience')
CONVERSION_DURATION_SECONDS = {'long_conversion': (30.0, 50.0, True), 'real_voice_short_conversion': (20.0, 30.0, False)}
SUPPORTED_CONVERSION_MODES = {*CONVERSION_DURATION_SECONDS, 'one_take_quick', 'no_narration_reference'}
_WHOLE_FILM_DURATION_CUE = re.compile('REDACTED_4')
_LOCAL_DURATION_SUBJECT = re.compile('REDACTED_5', re.IGNORECASE)

def _duration_match_scope(value: str, match: re.Match[str]) -> str:
    clause_start = max([value.rfind(separator, 0, match.start()) for separator in 'REDACTED_6'] + [-1]) + 1
    clause_ends = [position for separator in 'REDACTED_6' if (position := value.find(separator, match.end())) >= 0]
    clause_end = min(clause_ends) if clause_ends else len(value)
    clause = value[clause_start:clause_end]
    if _WHOLE_FILM_DURATION_CUE.search(clause):
        return 'whole_film'
    if _LOCAL_DURATION_SUBJECT.search(clause):
        return 'local_allocation'
    return 'unspecified'

def _film_duration_matches(value: str, matches: list[re.Match[str]]) -> list[re.Match[str]]:
    whole = [match for match in matches if _duration_match_scope(value, match) == 'whole_film']
    if whole:
        return whole
    return [match for match in matches if _duration_match_scope(value, match) == 'unspecified']

def duration_requirement_from_text(text: str) -> dict[str, Any]:
    value = str(text or '')
    unlimited = []
    for clause in re.split('REDACTED_7', value):
        if re.fullmatch('REDACTED_8', clause):
            unlimited.append(clause.strip())
    if unlimited:
        return {'kind': 'unbounded', 'source': 'current_requirement', 'source_text': unlimited[-1]}
    target_matches = _film_duration_matches(value, list(re.finditer('REDACTED_9', value, flags=re.IGNORECASE)))
    for match in reversed(target_matches):
        start = max([value.rfind(s, 0, match.start()) for s in 'REDACTED_10'] + [-1]) + 1
        clause_prefix = value[start:match.start()]
        tail = re.split('REDACTED_7', value[match.end():], maxsplit=1)[0]
        if re.search('REDACTED_11', clause_prefix) or re.search('REDACTED_12', tail):
            continue
        seconds = float(match.group('seconds'))
        if seconds <= 0:
            raise ValueError('REDACTED_13')
        return {'kind': 'REDACTED_14', 'target_seconds': seconds, 'source': 'current_requirement', 'source_text': match.group(0)}
    relaxations = _film_duration_matches(value, list(re.finditer('REDACTED_15', value)))
    authorized = []
    for match in relaxations:
        start = max([value.rfind(s, 0, match.start()) for s in 'REDACTED_10'] + [-1]) + 1
        clause_prefix = value[start:match.start()]
        tail = re.split('REDACTED_7', value[match.end():], maxsplit=1)[0]
        if re.search('REDACTED_11', clause_prefix) or re.search('REDACTED_12', tail):
            continue
        seconds = float(match.group('seconds'))
        if seconds <= 0:
            raise ValueError('REDACTED_16')
        authorized.append((seconds, match))
    if authorized:
        seconds, match = authorized[-1]
        remaining = duration_requirement_from_text(value[:match.start()] + value[match.end():])
        return {'kind': 'hard_minimum', 'minimum_seconds': seconds, 'minimum_override': 'explicit_user_relaxation', 'source': 'current_requirement', 'source_text': match.group(0), **({'maximum_seconds': remaining['maximum_seconds']} if 'maximum_seconds' in remaining else {})}
    ranges = _film_duration_matches(value, list(re.finditer('REDACTED_17', value)))
    if ranges:
        match = ranges[-1]
        first, second = (float(match.group(1)), float(match.group(2)))
        minimum, maximum = sorted((first, second))
        return {'kind': 'hard_range', 'minimum_seconds': minimum, 'maximum_seconds': maximum, 'source': 'current_requirement', 'source_text': match.group(0)}
    matches = list(re.finditer('REDACTED_18', value))
    if not matches:
        for clause in re.split('REDACTED_7', value):
            if re.search('REDACTED_19', clause) and (not re.search('REDACTED_20', clause)):
                return {'kind': 'unbounded', 'source': 'current_requirement', 'source_text': clause.strip()}
        for match in re.finditer('REDACTED_21', value):
            clause_start = max([value.rfind(separator, 0, match.start()) for separator in 'REDACTED_22'] + [-1]) + 1
            clause_ends = [position for separator in 'REDACTED_22' if (position := value.find(separator, match.end())) >= 0]
            clause_end = min(clause_ends) if clause_ends else len(value)
            context = value[clause_start:clause_end]
            if re.search('REDACTED_23', context):
                continue
            return {'kind': 'unbounded', 'source': 'current_requirement', 'source_text': match.group(0).strip()}
        return {'kind': 'none', 'source': 'current_requirement'}
    number = 'REDACTED_24'
    minimum_matches = [match for match in re.finditer(f'REDACTED_25{number}REDACTED_26', value)]
    minimums = [(float(match.group('seconds')), match.group(0)) for match in _film_duration_matches(value, minimum_matches)]
    maximum_matches = [match for pattern in (f'REDACTED_27{number}REDACTED_26', f'REDACTED_28{number}REDACTED_29') for match in re.finditer(pattern, value)]
    maximums = [(float(match.group('seconds')), match.group(0)) for match in _film_duration_matches(value, maximum_matches)]
    approximate_matches = [match for pattern in (f'REDACTED_30{number}REDACTED_26', f'REDACTED_28{number}REDACTED_31') for match in re.finditer(pattern, value)]
    approximate_values = [float(match.group('seconds')) for match in _film_duration_matches(value, approximate_matches)]
    if minimums and maximums:
        minimum_seconds, minimum_text = max(minimums, key=lambda item: item[0])
        maximum_seconds, maximum_text = min(maximums, key=lambda item: item[0])
        return {'kind': 'hard_range', 'minimum_seconds': minimum_seconds, 'maximum_seconds': maximum_seconds, 'source': 'current_requirement', 'source_text': f'{minimum_text}REDACTED_32{maximum_text}'}
    if minimums:
        seconds, source_text = max(minimums, key=lambda item: item[0])
        return {'kind': 'hard_minimum', 'minimum_seconds': seconds, 'source': 'current_requirement', 'source_text': source_text}
    if maximums:
        seconds, source_text = min(maximums, key=lambda item: item[0])
        return {'kind': 'hard_maximum', 'maximum_seconds': seconds, 'source': 'current_requirement', 'source_text': source_text}
    if approximate_values:
        seconds = approximate_values[-1]
        return {'kind': 'REDACTED_14', 'target_seconds': seconds, 'source': 'current_requirement'}
    return {'kind': 'none', 'source': 'current_requirement'}

def conversion_duration_bounds(mode: str, duration_requirement: dict[str, Any] | None=None) -> tuple[float, float, bool]:
    requirement = duration_requirement or {}
    if requirement.get('kind') == 'unbounded':
        authorization = duration_requirement_from_text(str(requirement.get('source_text', '')))
        if requirement.get('source') != 'current_requirement' or authorization.get('kind') != 'unbounded':
            raise ValueError('REDACTED_33')
        return (0.0, float('inf'), True)
    minimum, maximum, inclusive = CONVERSION_DURATION_SECONDS.get(mode, (30, 50, True))
    if requirement.get('kind') == 'hard_range' and requirement.get('source') == 'current_requirement' and ('minimum_seconds' in requirement) and ('maximum_seconds' in requirement):
        minimum = float(requirement['minimum_seconds'])
        maximum = float(requirement['maximum_seconds'])
        inclusive = True
    if 'minimum_seconds' in requirement:
        explicit = float(requirement['minimum_seconds'])
        authorization = duration_requirement_from_text(str(requirement.get('source_text', ''))) if requirement.get('minimum_override') == 'explicit_user_relaxation' else {}
        if authorization.get('minimum_override') == 'explicit_user_relaxation' and authorization.get('minimum_seconds') == explicit and (requirement.get('source') == 'current_requirement'):
            minimum = explicit
        else:
            minimum = max(minimum, explicit)
    if 'maximum_seconds' in requirement and float(requirement['maximum_seconds']) < maximum:
        maximum, inclusive = (float(requirement['maximum_seconds']), True)
    if minimum > maximum or (minimum == maximum and (not inclusive)):
        raise ValueError(f'REDACTED_34{minimum}REDACTED_35{maximum}REDACTED_36')
    return (float(minimum), float(maximum), inclusive)

def conversion_duration_in_range(mode: str, duration_seconds: float, duration_requirement: dict[str, Any] | None=None) -> bool:
    requirement = duration_requirement or {'kind': 'none'}
    if mode not in CONVERSION_DURATION_SECONDS:
        return True
    minimum, maximum, maximum_inclusive = conversion_duration_bounds(mode, requirement)
    if duration_seconds < minimum:
        return False
    if requirement.get('kind') in {None, 'none'}:
        return True
    if maximum_inclusive:
        if duration_seconds > maximum:
            return False
    elif duration_seconds >= maximum:
        return False
    if 'maximum_seconds' in requirement:
        return duration_seconds <= float(requirement['maximum_seconds'])
    return True
OVERLAY_MIN_VISIBLE_CHARS = 2
OVERLAY_MAX_VISIBLE_CHARS = 8
INTERNAL_AUTHORING_TERMS = ('REDACTED_37', 'REDACTED_38', 'REDACTED_39', 'REDACTED_40', 'REDACTED_41', 'REDACTED_42', 'REDACTED_43', 'REDACTED_44', 'REDACTED_45', 'REDACTED_46', 'REDACTED_47', 'REDACTED_48')
VIEWING_DIRECTIVE_PATTERNS = (('REDACTED_49', re.compile('REDACTED_50')), ('REDACTED_51', re.compile('REDACTED_52')), ('REDACTED_53', re.compile('REDACTED_54')))

def load_json(path: str | Path) -> dict[str, Any]:
    value = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if not isinstance(value, dict):
        raise ValueError(f'REDACTED_55{path}')
    return value

def _schema_errors(value: dict[str, Any], schema_path: Path) -> list[str]:
    schema = load_json(schema_path)
    validator = Draft202012Validator(schema)
    return [f"{'.'.join((str(part) for part in error.absolute_path)) or 'REDACTED_56'}: {error.message}" for error in sorted(validator.iter_errors(value), key=lambda item: list(item.absolute_path))]

def _normalize_text(text: str) -> str:
    return re.sub('REDACTED_57', '', text)

def caption_visible_text(text: str) -> str:
    return re.sub('REDACTED_58', '', _normalize_text(text))

def _spoken_caption_names(materials, names):
    import jieba.posseg
    import re
    evidence = {}
    for claim in materials.get('story_claims') or ():
        if not isinstance(claim, dict) or not isinstance(claim.get('spoken_text'), str):
            continue
        source = claim.get('source_id')
        text = claim.get('spoken_text') or ''
        if not source or not text:
            continue
        for name in names:
            stem = re.sub('REDACTED_59', '', name)
            if stem != name and 2 <= len(stem) <= CAPTION_MAX_CHARS and (stem in text):
                yield stem
        previous = None
        offset = 0
        for tok in jieba.posseg.cut(text):
            if previous and previous.flag in ('a', 'an', 'n', 'nz') and tok.flag.startswith('n'):
                word = previous.word + tok.word
                if 3 <= len(word) <= CAPTION_MAX_CHARS:
                    left = offset - len(previous.word)
                    right = offset + len(tok.word)
                    context = (text[max(0, left - 1):left], text[right:right + 1])
                    sources, contexts = evidence.setdefault(word, (set(), set()))
                    sources.add(source)
                    contexts.add(context)
            previous = tok
            offset += len(tok.word)
    for word, (sources, contexts) in evidence.items():
        if len(sources) >= 2 and len(contexts) >= 2:
            yield word

def caption_layout_context(*, names=(), materials=None) -> dict[str, Any]:
    try:
        from scripts.material_source import has_observed_store_identity
    except ImportError:
        from material_source import has_observed_store_identity
    values = [str(name).strip() for name in names if str(name).strip()]
    for candidate in (materials or {}).get('visual_candidates', []):
        if has_observed_store_identity(candidate):
            values.append(candidate['store_identity_review']['visible_store_name'].strip())
    spoken = set(_spoken_caption_names(materials or {}, values))
    return {'version': 1, 'names': sorted(set(values) | spoken)}

@lru_cache(maxsize=64)
def _caption_package_context(root: str, size: int, modified_ns: int) -> dict[str, Any]:
    path = Path(root) / 'REDACTED_60' / 'materials.json'
    return caption_layout_context(names=[Path(root).name], materials=load_json(path) if size >= 0 else {})

def caption_context_for_package(package_root: Path) -> dict[str, Any]:
    root = Path(package_root).resolve()
    path = root / 'REDACTED_60' / 'materials.json'
    stat = path.stat() if path.is_file() else None
    value = _caption_package_context(str(root), stat.st_size if stat else -1, stat.st_mtime_ns if stat else -1)
    return {'version': value['version'], 'names': list(value['names'])}

def caption_text_boundaries(text: str, *, protected_names=()) -> set[int]:
    import jieba.posseg
    names = sorted({match.span() for name in protected_names if name for match in re.finditer(re.escape(name), text)}, key=lambda span: (span[0], -span[1]))
    anchors = []
    for start, end in names:
        if not anchors or start >= anchors[-1][1]:
            anchors.append((start, end))
    name_spans = set(anchors)
    number = 'REDACTED_61'
    numbers = [match.span() for match in re.finditer(f'{number}REDACTED_62{number}REDACTED_63{number}REDACTED_64', text) if not re.fullmatch('REDACTED_65', match.group())]
    anchors.extend(((start, end) for start, end in numbers if not any((start < right and left < end for left, right in anchors))))
    anchors.sort()
    spans = list(anchors)
    tokens = []
    left = 0
    for start, end in [*anchors, (len(text), len(text))]:
        offset = left
        for token in jieba.posseg.cut(text[left:start]):
            next_offset = offset + len(token.word)
            spans.append((offset, next_offset))
            tokens.append((offset, next_offset, token.flag))
            offset = next_offset
        if end > start:
            tokens.append((start, end, 'nr' if (start, end) in name_spans else 'm'))
        left = end
    noun_start = None
    for start, end, flag in [*tokens, (len(text), len(text), 'x')]:
        if flag.startswith('n') and flag != 'ns':
            if noun_start is None:
                noun_start = start
        elif noun_start is not None:
            spans.append((noun_start, start))
            noun_start = None
    inside_words = {offset for start, end in spans for offset in range(start + 1, end)}
    return set(range(len(text) + 1)) - inside_words

def caption_layout_issues(document: dict[str, Any], *, names=None, event_ids=None) -> list[str]:
    context = document.get('caption_layout')
    if names is None and 'caption_layout' not in document:
        return []
    if names is None and (not isinstance(context, dict) or set(context) != {'version', 'names'} or context.get('version') != 1 or (not isinstance(context.get('names'), list)) or any((not isinstance(name, str) or not name.strip() for name in context['names']))):
        return ['REDACTED_66']
    names = list(names if names is not None else context['names'])
    errors = []
    for beat in document.get('beats', []):
        if event_ids is not None and beat.get('event_id') not in event_ids:
            continue
        units = beat.get('subtitle_units', beat.get('caption_units', []))
        if not isinstance(units, list) or not units or any((not isinstance(unit, str) for unit in units)):
            errors.append(f"{beat.get('event_id')}REDACTED_67")
            continue
        text = ''.join(units)
        boundaries = caption_text_boundaries(text, protected_names=names)
        offset = 0
        for index, unit in enumerate(units):
            offset += len(unit)
            if offset not in boundaries:
                errors.append(f"{beat.get('event_id')}REDACTED_68{index + 1}REDACTED_69")
            if not 1 <= len(caption_visible_text(unit)) <= CAPTION_MAX_CHARS:
                errors.append(f"{beat.get('event_id')}REDACTED_68{index + 1}REDACTED_70{CAPTION_MAX_CHARS}REDACTED_71")
    return errors

def overlay_phrase_issues(text: str) -> list[str]:
    visible = _normalize_text(text)
    issues: list[str] = []
    if not OVERLAY_MIN_VISIBLE_CHARS <= len(visible) <= OVERLAY_MAX_VISIBLE_CHARS:
        issues.append(f'REDACTED_72{OVERLAY_MIN_VISIBLE_CHARS}-{OVERLAY_MAX_VISIBLE_CHARS}REDACTED_73')
    if re.search('REDACTED_74', text):
        issues.append('REDACTED_75')
    return issues

def consumer_language_contract() -> dict[str, Any]:
    return {'scope': 'REDACTED_76', 'reference': 'REDACTED_77', 'facts': 'REDACTED_78', 'voice': 'REDACTED_79', 'audience': 'REDACTED_80', 'output': 'REDACTED_81'}
NON_CONSUMER_RESPONSE_PATTERNS = (('REDACTED_82', re.compile('REDACTED_83')), ('REDACTED_84', re.compile('REDACTED_85')), ('REDACTED_86', re.compile('REDACTED_87')))

def consumer_language_issues(text: str) -> list[str]:
    value = str(text or '')
    issues = [f'REDACTED_88{term}' for term in INTERNAL_AUTHORING_TERMS if term in value]
    for label, pattern in VIEWING_DIRECTIVE_PATTERNS:
        matches = list(dict.fromkeys((match.group(0) for match in pattern.finditer(value))))
        if matches:
            issues.append(f"{label}:{'REDACTED_89'.join(matches)}")
    for label, pattern in NON_CONSUMER_RESPONSE_PATTERNS:
        matches = list(dict.fromkeys((match.group(0) for match in pattern.finditer(value))))
        if matches:
            issues.append(f"{label}:{'REDACTED_89'.join(matches)}")
    unsupported_scripts = list(dict.fromkeys(re.findall('REDACTED_90', value)))
    if unsupported_scripts:
        issues.append(f"REDACTED_91{''.join(unsupported_scripts)}")
    return issues
_TTS_SELF_INDULGENCE_PATTERNS = (('REDACTED_92', re.compile('REDACTED_93')), ('REDACTED_94', re.compile('REDACTED_95')), ('REDACTED_96', re.compile('REDACTED_97')), ('REDACTED_98', re.compile('REDACTED_99')), ('REDACTED_100', re.compile('REDACTED_101')))

def tts_self_indulgence_issues(text: str) -> list[str]:
    value = str(text or '')
    return [f'{label}:{match.group(0)}' for label, pattern in _TTS_SELF_INDULGENCE_PATTERNS if (match := pattern.search(value))]
_GENERIC_PRAISE_TERMS = ('REDACTED_102', 'REDACTED_103', 'REDACTED_104', 'REDACTED_105', 'REDACTED_106', 'REDACTED_107', 'REDACTED_108', 'REDACTED_109', 'REDACTED_110', 'REDACTED_111', 'REDACTED_112', 'REDACTED_113')
_JUDGMENT_REASON_MARKERS = ('REDACTED_114', 'REDACTED_115', 'REDACTED_116', 'REDACTED_117', 'REDACTED_118', 'REDACTED_119', 'REDACTED_120', 'REDACTED_121', 'REDACTED_122', 'REDACTED_123', 'REDACTED_124', 'REDACTED_125', 'REDACTED_126', 'REDACTED_127', 'REDACTED_128', 'REDACTED_129', 'REDACTED_130', 'REDACTED_131', 'REDACTED_132', 'REDACTED_133', 'REDACTED_134', 'REDACTED_135', 'REDACTED_136', 'REDACTED_137', 'REDACTED_138', 'REDACTED_139')
_CTA_PATTERN = re.compile('REDACTED_140')

def _has_judgment_reason(text: str) -> bool:
    value = str(text or '')
    return bool(re.search('REDACTED_141', value)) or any((marker in value for marker in _JUDGMENT_REASON_MARKERS))

def _persuasion_quality_issues(brief: dict[str, Any], copy: dict[str, Any]) -> list[str]:
    if int(copy.get('schema_version', 2)) < 4:
        return []
    issues: list[str] = []
    receipt = copy.get('REDACTED_142')
    if not isinstance(receipt, dict):
        return ['REDACTED_143']
    plan = brief.get('delivery_story', {}).get('reference_harness', {}).get('persuasion_design')
    if not isinstance(plan, dict):
        return ['REDACTED_144']
    fields = ('entry_event_ids', 'credibility_anchor_event_ids', 'persona_endorsement_event_ids', 'value_or_expectation_reversal_event_ids', 'specific_detail_event_ids', 'reasoned_judgment_event_ids', 'comparison_or_analogy_event_ids', 'experienced_result_event_ids', 'cta_event_ids')
    beat_by_id = {str(beat.get('event_id', '')).strip(): beat for beat in copy.get('beats', []) if isinstance(beat, dict)}
    for field in fields:
        actual = receipt.get(field)
        expected = plan.get(field)
        if actual != expected:
            issues.append(f'REDACTED_145{field}REDACTED_146')
            continue
        unknown = set(map(str, actual or [])) - set(beat_by_id)
        if unknown:
            issues.append(f'REDACTED_145{field}REDACTED_147{sorted(unknown)}')
    if receipt.get('comparison_or_analogy_omission_reason', '') != plan.get('comparison_or_analogy_omission_reason', ''):
        issues.append('REDACTED_148')
    for event_id in receipt.get('reasoned_judgment_event_ids', []):
        beat = beat_by_id.get(str(event_id))
        if beat is not None and beat.get('voice_mode') == 'tts' and (not _has_judgment_reason(str(beat.get('text', '')))):
            issues.append(f'REDACTED_149{event_id}REDACTED_150')
    cta_text = ''.join((str(beat_by_id.get(str(event_id), {}).get('text', '')) for event_id in receipt.get('cta_event_ids', [])))
    if not _CTA_PATTERN.search(cta_text):
        issues.append('REDACTED_151')
    for index, beat in enumerate(copy.get('beats', [])):
        if not isinstance(beat, dict) or beat.get('voice_mode') != 'tts':
            continue
        text = str(beat.get('text', ''))
        generic_terms = [term for term in _GENERIC_PRAISE_TERMS if term in text]
        if generic_terms and (not _has_judgment_reason(text)):
            issues.append(f'REDACTED_152{index}REDACTED_153{generic_terms}REDACTED_154')
    return issues
_CHINESE_DIGITS = {'REDACTED_155': 0, 'REDACTED_156': 0, 'REDACTED_157': 1, 'REDACTED_158': 2, 'REDACTED_159': 2, 'REDACTED_160': 3, 'REDACTED_161': 4, 'REDACTED_162': 5, 'REDACTED_163': 6, 'REDACTED_164': 7, 'REDACTED_165': 8, 'REDACTED_166': 9}
_CHINESE_UNITS = {'REDACTED_167': 10, 'REDACTED_168': 100, 'REDACTED_169': 1000}
_QUANTITY_RE = re.compile('REDACTED_170')
_PER_CAPITA_RE = re.compile('REDACTED_171')

def _chinese_number(value: str) -> str:
    if re.fullmatch('REDACTED_24', value):
        return value
    if not value or any((char not in _CHINESE_DIGITS and char not in _CHINESE_UNITS for char in value)):
        return value
    if all((char in _CHINESE_DIGITS for char in value)):
        return ''.join((str(_CHINESE_DIGITS[char]) for char in value))
    total = 0
    current = 0
    for char in value:
        if char in _CHINESE_DIGITS:
            current = _CHINESE_DIGITS[char]
            continue
        unit = _CHINESE_UNITS[char]
        total += (current or 1) * unit
        current = 0
    return str(total + current)

def factual_atoms(text: str) -> set[tuple[str, str]]:
    atoms = {(match.group('unit'), _chinese_number(match.group('number'))) for match in _QUANTITY_RE.finditer(text)}
    atoms.update((('REDACTED_136', _chinese_number(match.group('number'))) for match in _PER_CAPITA_RE.finditer(text)))
    return atoms

def _canonical_consumer_text(text: str) -> str:
    normalized = _normalize_text(text).replace('REDACTED_172', '+')

    def replace_quantity(match: re.Match[str]) -> str:
        return _chinese_number(match.group('number')) + str(match.group('approx') or '') + match.group('unit')
    normalized = _QUANTITY_RE.sub(replace_quantity, normalized)

    def replace_per_capita(match: re.Match[str]) -> str:
        return 'REDACTED_136' + _chinese_number(match.group('number')) + str(match.group('approx') or '')
    return _PER_CAPITA_RE.sub(replace_per_capita, normalized)

def _fact_values_for_refs(brief: dict[str, Any], refs: set[str]) -> list[str]:
    facts = _fact_refs(brief)
    return [facts[ref] for ref in refs if ref.startswith('REDACTED_173') and ref in facts]

def _copy_progression_issues(brief: dict[str, Any], copy: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    events = _event_map(brief)
    for index, beat in enumerate(copy.get('beats', [])):
        if not isinstance(beat, dict):
            continue
        event = events.get(str(beat.get('event_id', '')), {})
        refs = {str(ref) for ref in (beat.get('evidence_refs', []) if copy.get('schema_version') == 6 else event.get('evidence_refs', beat.get('evidence_refs', []))) if str(ref).startswith('REDACTED_173')}
        supported_values = _fact_values_for_refs(brief, refs)
        supported_atoms = {atom for value in supported_values for atom in factual_atoms(value)}
        for unit, number in factual_atoms(str(beat.get('text', ''))):
            expected_for_unit = {value for fact_unit, value in supported_atoms if fact_unit == unit}
            if expected_for_unit and number not in expected_for_unit:
                issues.append(f'REDACTED_152{index}REDACTED_174{unit}REDACTED_175{number}REDACTED_176{sorted(expected_for_unit)}REDACTED_177')
    return issues

def _dish_reporting_issues(brief: dict[str, Any], copy: dict[str, Any]) -> list[str]:
    if brief.get('conversion_mode') == 'one_take_quick':
        return []
    facts = _fact_refs(brief)
    all_products = {ref: value for ref, value in facts.items() if ref.startswith('REDACTED_178') and _canonical_consumer_text(value) not in GENERIC_PRODUCT_LABELS}
    product_reporting_functions = {'composition', 'composition_question', 'flavor', 'freshness', 'freshness_claim', 'freshness_question', 'process', 'product_choice', 'product_experience', 'product_fact', 'product_question', 'product_variety', 'quantity_result'}
    spoken_event_ids = {str(beat.get('event_id', '')) for beat in copy.get('beats', [])}
    promised_product_refs = {str(ref) for event in _event_map(brief).values() if copy.get('schema_version') != 6 or str(event.get('event_id', '')) in spoken_event_ids if str(event.get('story_function_id', '')).strip() in product_reporting_functions for ref in event.get('evidence_refs', []) if str(ref).startswith('REDACTED_178')}
    products = {ref: value for ref, value in all_products.items() if ref in promised_product_refs}
    if not products:
        return []
    used: set[str] = set()
    issues: list[str] = []

    def mentioned(product: str, text: str) -> bool:
        canonical = _canonical_consumer_text(product)
        aliases = {canonical}
        for prefix in ('REDACTED_179', 'REDACTED_180', 'REDACTED_181', 'REDACTED_182', 'REDACTED_183', 'REDACTED_184', 'REDACTED_185', 'REDACTED_186', 'REDACTED_187', 'REDACTED_188'):
            if canonical.startswith(prefix) and len(canonical) - len(prefix) >= 2:
                aliases.add(canonical[len(prefix):])
        return any((alias and alias in text for alias in aliases))
    for index, beat in enumerate(copy.get('beats', [])):
        if not isinstance(beat, dict):
            continue
        text = _canonical_consumer_text(str(beat.get('text', '')))
        product_refs = {str(ref) for ref in beat.get('evidence_refs', []) if re.fullmatch('REDACTED_189', str(ref))}
        mentioned_refs = {ref for ref, product in products.items() if mentioned(product, text)}
        missing_refs = sorted(mentioned_refs - product_refs)
        if missing_refs:
            issues.append(f'REDACTED_152{index}REDACTED_190{missing_refs}')
        used.update(mentioned_refs & product_refs)
    if not used:
        issues.append('REDACTED_191')
    return issues

def _overlay_text_supported_by_context(context: str, overlay_text: str) -> bool:
    canonical_context = _canonical_consumer_text(context)
    canonical_overlay = _canonical_consumer_text(overlay_text)
    if canonical_overlay and canonical_overlay in canonical_context:
        return True
    connector_pattern = 'REDACTED_192'
    overlay_core = re.sub(connector_pattern, '', canonical_overlay)
    context_core = re.sub(connector_pattern, '', canonical_context)
    if overlay_core and overlay_core in context_core:
        return True
    parts = [_canonical_consumer_text(part) for part in re.split('REDACTED_193', overlay_text) if _canonical_consumer_text(part)]
    if parts and all((part in canonical_context for part in parts)):
        return True
    if len(canonical_overlay) >= 4:
        cursor = iter(canonical_context)
        if all((any((candidate == character for candidate in cursor)) for character in canonical_overlay)):
            return True
    overlay_atoms = factual_atoms(overlay_text)
    if overlay_atoms and (not overlay_atoms.issubset(factual_atoms(context))):
        return False
    text_without_numbers = _QUANTITY_RE.sub('', _PER_CAPITA_RE.sub('', overlay_text))
    words = [word for word in re.findall('REDACTED_194', text_without_numbers) if word not in {'REDACTED_195', 'REDACTED_196'}]
    return bool(overlay_atoms or words) and all((_canonical_consumer_text(word) in canonical_context for word in words))

def _overlay_supported(brief: dict[str, Any], beat: dict[str, Any], overlay_text: str) -> bool:
    event = _event_map(brief).get(str(beat.get('event_id', '')), {})
    refs = {str(ref) for ref in event.get('evidence_refs', beat.get('evidence_refs', []))}
    context = ' '.join([str(beat.get('text', '')), *_fact_values_for_refs(brief, refs)])
    return _overlay_text_supported_by_context(context, overlay_text)

def _load_corpus_paths(paths: tuple[Path, ...]) -> dict[str, dict[int, str]]:
    corpus: dict[str, dict[int, str]] = {}
    sample_id: str | None = None
    for path in paths:
        for raw_line in path.read_text(encoding='utf-8-sig').splitlines():
            sample_match = re.fullmatch('REDACTED_197', raw_line.strip())
            if sample_match:
                sample_id = sample_match.group(1)
                corpus[sample_id] = {}
                continue
            line_match = re.fullmatch('REDACTED_198', raw_line.strip())
            if sample_id is not None and line_match:
                corpus[sample_id][int(line_match.group(1))] = line_match.group(2).strip()
    return corpus

def load_zigou_corpus() -> dict[str, dict[int, str]]:
    return _load_corpus_paths((ZIGOU_CORPUS_PATH,))

def resolve_zigou_reference_ids(requirement: str, corpus: dict[str, Any]) -> list[str]:
    selected = [identity for identity in corpus if identity in requirement]
    sample_id: str | None = None
    for raw_line in ZIGOU_CORPUS_PATH.read_text(encoding='utf-8-sig').splitlines():
        match = re.fullmatch('REDACTED_197', raw_line.strip())
        if match:
            sample_id = match.group(1)
            continue
        if sample_id not in corpus or not raw_line.startswith('REDACTED_199'):
            continue
        for name in re.split('REDACTED_200', raw_line.removeprefix('REDACTED_199')):
            name = name.strip()
            if not name:
                continue
            choices = re.finditer('REDACTED_201' + re.escape(name) + 'REDACTED_202' + re.escape(name) + 'REDACTED_203', requirement)
            if any((not re.search('REDACTED_204', requirement[:choice.start()].rstrip()) and (not re.match('REDACTED_205', requirement[choice.end():])) for choice in choices)) and sample_id not in selected:
                selected.append(sample_id)
    return selected

def validate_zigou_reference_selection(requirement: str, selection: dict | None) -> dict:
    if not selection:
        return {}
    if not isinstance(selection, dict) or set(selection) != {'sample_ids', 'user_quote'}:
        raise SourceValidationError('REDACTED_206')
    quote = selection.get('user_quote', '')
    identities = selection.get('sample_ids', [])
    if not isinstance(quote, str) or not quote.strip() or quote not in requirement or (not isinstance(identities, list)) or (not identities) or any((not isinstance(identity, str) or not identity for identity in identities)) or (len(set(identities)) != len(identities)) or (not re.search('REDACTED_207', quote)):
        raise SourceValidationError('REDACTED_208')
    names: dict[str, list[str]] = {}
    sample_id = ''
    for line in ZIGOU_CORPUS_PATH.read_text(encoding='utf-8-sig').splitlines():
        match = re.fullmatch('REDACTED_197', line.strip())
        if match:
            sample_id = match.group(1)
        elif line.startswith('REDACTED_199'):
            names[sample_id] = [name.strip() for name in re.split('REDACTED_200', line.removeprefix('REDACTED_199'))]
    corpus = load_zigou_corpus()
    for identity in identities:
        mentioned = [name for name in [identity, *names.get(identity, [])] if name and name in quote]
        if identity not in corpus or not mentioned:
            raise SourceValidationError('REDACTED_209')
        if any((re.search('REDACTED_210' + re.escape(name), quote) for name in mentioned)):
            raise SourceValidationError('REDACTED_211')
    return {'sample_ids': list(identities), 'user_quote': quote}

def _load_zigou_summaries_path(path: Path) -> dict[str, str]:
    summaries: dict[str, str] = {}
    sample_id: str | None = None
    transcript_started: set[str] = set()
    for raw_line in path.read_text(encoding='utf-8-sig').splitlines():
        sample_match = re.fullmatch('REDACTED_197', raw_line.strip())
        if sample_match:
            sample_id = sample_match.group(1)
            continue
        summary_match = re.fullmatch('REDACTED_212', raw_line.strip())
        if summary_match and sample_id is not None:
            if sample_id in summaries:
                raise SourceValidationError(f'REDACTED_213{sample_id}')
            if sample_id in transcript_started:
                raise SourceValidationError(f'REDACTED_214{sample_id}')
            summaries[sample_id] = summary_match.group(1).strip()
            continue
        line_match = re.fullmatch('REDACTED_198', raw_line.strip())
        if line_match and sample_id is not None:
            transcript_started.add(sample_id)
            if sample_id not in summaries:
                raise SourceValidationError(f'REDACTED_214{sample_id}')
    return summaries

def load_zigou_summaries() -> dict[str, str]:
    summaries = _load_zigou_summaries_path(ZIGOU_CORPUS_PATH)
    corpus = load_zigou_corpus()
    if set(summaries) != set(corpus):
        missing = sorted(set(corpus) - set(summaries))
        unknown = sorted(set(summaries) - set(corpus))
        raise SourceValidationError(f'REDACTED_215{missing}REDACTED_216{unknown}')
    return summaries

def load_zigou_functions() -> dict[str, dict[int, str]]:
    raw = load_json(ZIGOU_FUNCTIONS_PATH)
    return {str(sample_id): {int(position): str(function_id) for position, function_id in rows.items()} for sample_id, rows in raw.items() if isinstance(rows, dict)}

def build_zigou_story_move(sample_id: str, source_position: int, current_event_ids: list[str]) -> dict[str, Any]:
    source_line = load_zigou_corpus().get(sample_id, {}).get(source_position)
    function_id = load_zigou_functions().get(sample_id, {}).get(source_position)
    if not source_line or not function_id:
        raise SourceValidationError(f'REDACTED_217{sample_id}:{source_position}')
    return {'source_position': source_position, 'source_line': source_line, 'function_id': function_id, 'story_function': f'REDACTED_218{function_id}REDACTED_219', 'current_event_ids': list(current_event_ids)}

def build_zigou_story_model(sample_id: str, position_event_ids: list[tuple[int, list[str]]]) -> dict[str, Any]:
    corpus = load_zigou_corpus().get(sample_id, {})
    functions = load_zigou_functions().get(sample_id, {})
    if not corpus or set(corpus) != set(functions):
        raise SourceValidationError(f'REDACTED_220{sample_id}')
    return {'source': {'kind': 'zigou', 'sample_id': sample_id}, 'full_sequence': [{'source_position': position, 'source_line': corpus[position], 'function_id': functions[position]} for position in sorted(corpus)], 'moves': [build_zigou_story_move(sample_id, position, event_ids) for position, event_ids in position_event_ids]}

def get_zigou_language_source(sample_id: str, source_position: int) -> dict[str, Any]:
    move = build_zigou_story_move(sample_id, source_position, [])
    return {'source_kind': 'zigou', 'source_ref': f'REDACTED_221{sample_id}:{source_position}', 'source_position': source_position, 'source_line': move['source_line'], 'function_id': move['function_id'], 'language_function': move['function_id']}

def bind_adapted_line(source: dict[str, Any], adapted_line: str) -> dict[str, Any]:
    required = ('source_kind', 'source_ref', 'source_position', 'source_line', 'function_id', 'language_function')
    if not isinstance(source, dict) or not set(required).issubset(source):
        raise SourceValidationError('REDACTED_222')
    line = str(adapted_line).strip()
    if not line:
        raise SourceValidationError('REDACTED_223')
    return {**{key: source[key] for key in required}, 'adapted_line': line}

def _package_root_for_story(brief_path: str | Path) -> Path | None:
    resolved = Path(brief_path).expanduser().resolve()
    if resolved.parent.name != 'REDACTED_60':
        return None
    return resolved.parent.parent

def require_package_material_source(story_path: str | Path, story: dict[str, Any]) -> dict[str, Any] | None:
    package_root = _package_root_for_story(story_path)
    if package_root is None:
        return None
    source_rel = str(story.get('material_source', '')).strip()
    if not source_rel:
        raise SourceValidationError('REDACTED_224')
    source_path = (package_root / source_rel).resolve()
    try:
        source_path.relative_to(package_root)
    except ValueError as exc:
        raise SourceValidationError('REDACTED_225') from exc
    validate_material_source(package_root, source_path)
    return load_json(source_path)

def _candidate_map(ledger: dict[str, Any] | None, current_speech_events: list[dict[str, Any]] | None=None) -> dict[str, dict[str, Any]]:
    if not ledger:
        return {}
    candidates = {str(item.get('candidate_id', '')): item for item in ledger.get('story_claims', []) if isinstance(item, dict) and str(item.get('candidate_id', ''))}
    events_by_segment = {str(item.get('speech_segment_id', '')): item for item in current_speech_events or [] if isinstance(item, dict) and str(item.get('speech_segment_id', ''))}
    for candidate_id, candidate in list(candidates.items()):
        event = events_by_segment.get(str(candidate.get('speech_segment_id', '')))
        if not isinstance(event, dict):
            continue
        current = {**candidate, '_current_speech_event': event}
        current['spoken_text'] = str(event.get('current_text', ''))
        source_range = event.get('source_range', {})
        if isinstance(source_range, dict):
            current['source_start_us'] = source_range.get('source_start_us')
            current['source_end_us'] = source_range.get('source_end_us')
        candidates[candidate_id] = current
    for event in current_speech_events or []:
        if not isinstance(event, dict):
            continue
        candidate_id = str(event.get('source_event_id', '')).strip()
        source_range = event.get('source_range', {})
        if not candidate_id or not isinstance(source_range, dict):
            continue
        source_id = str(event.get('source_id', '')).strip()
        if not source_id and candidate_id.startswith('REDACTED_226'):
            source_id = candidate_id[len('REDACTED_226'):].split('::', 1)[0]
        candidates.setdefault(candidate_id, {'_current_speech_event': event, 'candidate_id': candidate_id, 'source_id': source_id, 'source_start_us': source_range.get('source_start_us'), 'source_end_us': source_range.get('source_end_us'), 'event_type': 'speech_action', 'spoken_text': str(event.get('current_text', '')), 'speech_segment_id': str(event.get('speech_segment_id', ''))})
    return candidates

def _fact_refs(story: dict[str, Any]) -> dict[str, str]:
    return {'brand': str(story.get('brand', ''))}

def _event_map(story: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(item.get('event_id', '')): item for item in story.get('writing_context', {}).get('event_spine', []) if isinstance(item, dict) and str(item.get('event_id', ''))}

def _original_event_issues(story: dict[str, Any], ledger: dict[str, Any] | None, *, current_speech_events: list[dict[str, Any]] | None=None) -> list[str]:
    issues: list[str] = []
    candidates = _candidate_map(ledger, current_speech_events)
    for index, event in enumerate(story.get('writing_context', {}).get('event_spine', [])):
        if not isinstance(event, dict) or event.get('evidence_mode') != 'original_event':
            continue
        candidate_id = str(event.get('candidate_id', ''))
        candidate = candidates.get(candidate_id)
        if candidate is None:
            issues.append(f'REDACTED_227{index}REDACTED_228{candidate_id}')
            continue
        event = project_registered_whole_take_range(event, candidate.get('_current_speech_event', {}), ledger or {})
        event_type = str(event.get('event_type', ''))
        semantic_events = candidate.get('semantic_events')
        if isinstance(semantic_events, list) and semantic_events:
            matching_semantic = next((row for row in semantic_events if isinstance(row, dict) and int(row.get('source_start_us', -1)) == int(event.get('source_start_us', -2)) and (int(row.get('source_end_us', -1)) == int(event.get('source_end_us', -2))) and (_normalize_text(str(row.get('spoken_text', ''))) == _normalize_text(str(event.get('statement', ''))))), None)
            if matching_semantic is not None:
                candidate = {**candidate, 'spoken_text': matching_semantic.get('spoken_text'), 'source_start_us': matching_semantic.get('source_start_us'), 'source_end_us': matching_semantic.get('source_end_us')}
        claim_text = str(candidate.get('spoken_text', '') if event_type == 'speech_action' else candidate.get('visual_statement', ''))
        adoption_span = event.get('original_adoption_span')
        if event_type == 'speech_action' and isinstance(adoption_span, dict):
            start = adoption_span.get('transcript_character_start')
            end = adoption_span.get('transcript_character_end')
            if isinstance(start, int) and (not isinstance(start, bool)) and isinstance(end, int) and (not isinstance(end, bool)) and (0 <= start < end <= len(claim_text)):
                claim_text = claim_text[start:end]
            else:
                issues.append(f'REDACTED_227{index}REDACTED_229')
        comparisons = ((str(event.get('source_id', '')).replace('\\', '/').casefold(), str(candidate.get('source_id', '')).replace('\\', '/').casefold(), 'source_id'), (int(event.get('source_start_us', -1)), int(candidate.get('source_start_us', -1)), 'source_start_us'), (int(event.get('source_end_us', -1)), int(candidate.get('source_end_us', -1)), 'source_end_us'), (_normalize_text(str(event.get('statement', ''))), _normalize_text(claim_text), 'statement'), (event_type, str(candidate.get('event_type', '')), 'event_type'))
        for actual, expected, field in comparisons:
            if actual != expected:
                issues.append(f'REDACTED_227{index}].{field}REDACTED_230')
    return issues

def _reference_story_issues(story: dict[str, Any]) -> list[str]:
    model = story.get('writing_context', {}).get('reference_story_model', {})
    source = model.get('source', {}) if isinstance(model, dict) else {}
    actual = model.get('full_sequence') if isinstance(model, dict) else None
    if source.get('kind') == 'zigou' and source.get('binding') == 'provided_context':
        identities = source.get('sample_ids')
        if not isinstance(identities, list) or not identities or any((not isinstance(value, str) or not value for value in identities)) or (len(set(identities)) != len(identities)) or (source.get('sample_id') != identities[0]):
            return ['REDACTED_231']
        if not isinstance(actual, list) or not actual or any((not isinstance(row, dict) for row in actual)) or any((type(row.get('source_position')) is not int for row in actual)) or ([row['source_position'] for row in actual] != list(range(1, len(actual) + 1))):
            return ['REDACTED_232']
        grouped = {identity: [] for identity in identities}
        order = []
        for row in actual:
            identity = row.get('sample_id')
            if not isinstance(identity, str) or identity not in grouped:
                return ['REDACTED_233']
            if not order or order[-1] != identity:
                order.append(identity)
            grouped[identity].append(row)
        if order != identities:
            return ['REDACTED_234']
        for identity, rows in grouped.items():
            issues = _reference_story_issues({'writing_context': {'reference_story_model': {'source': {'kind': 'zigou', 'sample_id': identity}, 'full_sequence': [{'source_position': position, 'source_line': row.get('source_line')} for position, row in enumerate(rows, start=1)]}}})
            if issues:
                return [f'{identity}: {issue}' for issue in issues]
        return []
    if source.get('kind') == 'zigou':
        sample_id = str(source.get('sample_id', ''))
        rows = load_zigou_corpus().get(sample_id, {})
        if rows:
            expected = [rows[key] for key in sorted(rows)]
        elif sample_id.startswith('user_reference_'):
            if not isinstance(actual, list) or not actual or any((not isinstance(row, dict) for row in actual)) or any((isinstance(row.get('source_position'), bool) or not isinstance(row.get('source_position'), int) for row in actual)):
                return ['REDACTED_235']
            positions = [row['source_position'] for row in actual]
            expected = [str(row.get('source_line', '')) for row in actual]
            if positions != list(range(1, len(actual) + 1)) or any((not line.strip() for line in expected)):
                return ['REDACTED_236']
            expected_id = 'user_reference_' + hashlib.sha256('\n'.join(expected).encode('utf-8')).hexdigest()[:24]
            if expected_id != sample_id:
                return ['REDACTED_237']
        else:
            return ['REDACTED_238']
    elif source.get('kind') == 'user_reference_video':
        expected = source.get('transcript_lines')
        if not isinstance(expected, list) or not expected:
            return ['REDACTED_239']
    else:
        return ['REDACTED_240']
    if actual is not None:
        if not isinstance(actual, list) or [row.get('source_line') for row in actual if isinstance(row, dict)] != expected:
            return ['REDACTED_241']
    return []

def _story_event_contract_issues(story: dict[str, Any], ledger: dict[str, Any] | None, *, current_speech_events: list[dict[str, Any]] | None=None) -> list[str]:
    issues: list[str] = []
    candidates = _candidate_map(ledger, current_speech_events)
    ledger_fact_sources = ledger.get('fact_sources', {}) if isinstance(ledger, dict) else {}
    valid_refs = {'brand', 'cta', 'REDACTED_242', *map(str, ledger_fact_sources)}
    valid_refs.update((f'REDACTED_243{candidate_id}' for candidate_id in candidates))
    seen: set[str] = set()
    for index, event in enumerate(story.get('writing_context', {}).get('event_spine', [])):
        event_id = str(event.get('event_id', ''))
        if event_id in seen:
            issues.append(f'REDACTED_227{index}REDACTED_244')
        seen.add(event_id)
        event_refs = {str(ref) for ref in event.get('evidence_refs', [])}
        unknown = sorted(event_refs - valid_refs)
        if unknown:
            issues.append(f'REDACTED_227{index}REDACTED_245{unknown}')
        if event.get('evidence_mode') == 'original_event':
            candidate_id = str(event.get('candidate_id', ''))
            required = {'candidate_id': candidate_id, 'source_id': str(event.get('source_id', '')), 'source_start_us': event.get('source_start_us'), 'source_end_us': event.get('source_end_us')}
            if any((value in (None, '') for value in required.values())):
                issues.append(f'REDACTED_227{index}REDACTED_246')
            if f'REDACTED_243{candidate_id}' not in event_refs:
                issues.append(f'REDACTED_227{index}REDACTED_247{candidate_id}')
            if story.get('conversion_mode') != 'one_take_quick' and int((ledger or {}).get('story_model_contract_version', 0)) < 2 and (not any((ref.startswith('REDACTED_173') for ref in event_refs))):
                issues.append(f'REDACTED_227{index}REDACTED_248')
            if event.get('event_type') not in {'speech_action', 'visual_action'}:
                issues.append(f'REDACTED_227{index}REDACTED_249')
        elif not event_refs:
            issues.append(f'REDACTED_227{index}REDACTED_250')
    return issues

def voice_policy_story_issues(story: dict[str, Any], ledger: dict[str, Any] | None) -> list[str]:
    issues: list[str] = []
    if not isinstance(ledger, dict):
        return issues
    policy = validate_voice_policy(ledger.get('voice_policy'))
    if policy['mode'] == 'adaptive_three_route':
        route = str(story.get('delivery_story', {}).get('voice_route', '')).strip()
        events = [event for event in story.get('writing_context', {}).get('event_spine', []) if isinstance(event, dict)]
        original_count = sum((event.get('evidence_mode') == 'original_event' and event.get('event_type') == 'speech_action' and (event.get('delivery_origin') == 'original') for event in events))
        tts_count = sum((event.get('delivery_origin') in {'tts_bridge', 'transcript_tts'} for event in events))
        if route == 'original_only' and (original_count == 0 or tts_count):
            issues.append('REDACTED_251')
        elif route == 'mixed_original_tts' and (original_count == 0 or tts_count == 0):
            issues.append('REDACTED_252')
        elif route == 'tts_only' and (original_count or tts_count == 0):
            issues.append('REDACTED_253')
        elif route not in {'original_only', 'mixed_original_tts', 'tts_only'}:
            issues.append('REDACTED_254')
        return issues
    if policy['mode'] != 'assisted_original_required':
        return issues
    if story.get('conversion_mode') == 'no_narration_reference':
        return issues
    override = story.get('delivery_story', {}).get('source_voice_override')
    if isinstance(override, dict) and override.get('mode') == 'replace_unintelligible_original_with_tts':
        return issues
    original_events = [event for event in story.get('writing_context', {}).get('event_spine', []) if isinstance(event, dict) and event.get('evidence_mode') == 'original_event' and (event.get('event_type') == 'speech_action')]
    if not original_events:
        issues.append('REDACTED_255')
    return issues

def _probe_audio_duration_us(path: Path) -> int:
    path = path.expanduser().resolve()
    stat = path.stat()
    return _cached_audio_duration_us(path, stat.st_size, stat.st_mtime_ns)

@lru_cache(maxsize=256)
def _cached_audio_duration_us(path: Path, size: int, modified_ns: int) -> int:
    duration = _read_audio_duration_us(path)
    current = path.stat()
    if (current.st_size, current.st_mtime_ns) != (size, modified_ns):
        raise SourceValidationError(f'REDACTED_256{path}')
    return duration

def _read_audio_duration_us(path: Path) -> int:
    if path.suffix.casefold() == 'REDACTED_257':
        try:
            with wave.open(str(path), 'rb') as audio:
                frames = audio.readframes(audio.getnframes())
                if not frames or not any(frames):
                    raise SourceValidationError(f'REDACTED_258{path}')
                return round(audio.getnframes() * 1000000 / audio.getframerate())
        except (wave.Error, EOFError, ZeroDivisionError) as exc:
            raise SourceValidationError(f'REDACTED_259{path}') from exc
    completed = subprocess.run(['ffprobe', 'REDACTED_260', 'error', 'REDACTED_261', 'REDACTED_262', 'REDACTED_263', 'REDACTED_264', 'REDACTED_265', 'REDACTED_266', str(path)], capture_output=True, text=True, encoding='utf-8', errors='replace', check=False)
    try:
        duration_us = round(float(completed.stdout.strip()) * 1000000)
    except ValueError as exc:
        raise SourceValidationError(f'REDACTED_259{path}') from exc
    if completed.returncode != 0 or duration_us <= 0:
        raise SourceValidationError(f'REDACTED_259{path}')
    loudness = subprocess.run(['ffmpeg', 'REDACTED_267', 'REDACTED_268', 'REDACTED_269', str(path), 'REDACTED_270', 'volumedetect', 'REDACTED_271', 'null', '-'], capture_output=True, text=True, encoding='utf-8', errors='replace', check=False)
    match = re.search('REDACTED_272', loudness.stderr)
    if loudness.returncode != 0 or match is None or float(match.group(1)) <= -60.0:
        raise SourceValidationError(f'REDACTED_258{path}')
    return duration_us

def validate_audio_candidates(brief_path: str | Path, copy_path: str | Path | None=None, brief: dict[str, Any] | None=None, *, copy_document: dict[str, Any] | None=None) -> None:
    package_root = _package_root_for_story(brief_path)
    if package_root is None:
        return
    current = copy_document if isinstance(copy_document, dict) else load_json(copy_path) if copy_path is not None and Path(copy_path).is_file() else brief if isinstance(brief, dict) else load_json(brief_path)
    receipt_cache: dict[Path, dict[str, Any]] = {}
    declared: list[tuple[int, str, int | None, str, str]] = []
    for beat_index, beat in enumerate(current.get('beats', []) if isinstance(current.get('beats'), list) else []):
        if not isinstance(beat, dict):
            continue
        if beat.get('voice_mode') == 'tts' and (not str(beat.get('audio_path', '')).strip()):
            raise SourceValidationError(f'REDACTED_152{beat_index}REDACTED_273')
        if beat.get('voice_mode') == 'tts' and (not isinstance(beat.get('audio_duration_us'), int)):
            raise SourceValidationError(f'REDACTED_152{beat_index}REDACTED_274')
        if beat.get('audio_path'):
            declared.append((beat_index, str(beat['audio_path']), beat.get('audio_duration_us'), str(beat.get('voice_mode', '')), str(beat.get('text', ''))))
    slot = Path(copy_path or brief_path).stem.split('_', 1)[0].upper()
    for beat_index, relative_path, expected_duration, voice_mode, authored_text in declared:
        candidate = (package_root / relative_path).resolve()
        try:
            candidate.relative_to(package_root)
        except ValueError as exc:
            raise SourceValidationError('REDACTED_275') from exc
        if not candidate.is_file():
            raise SourceValidationError(f'REDACTED_276{candidate}')
        if voice_mode == 'tts':
            receipt_path = next((parent / 'podcast_tts_generation.json' for parent in candidate.parents if parent != package_root and package_root in parent.parents and (parent / 'podcast_tts_generation.json').is_file()), None)
            if receipt_path is None:
                raise SourceValidationError(f'REDACTED_277{candidate}')
            receipt = receipt_cache.get(receipt_path)
            if receipt is None:
                receipt = load_json(receipt_path)
                receipt_cache[receipt_path] = receipt
            rows = [row for row in receipt.get('nodes', []) if isinstance(row, dict) and str(row.get('slot', '')).upper() == slot and (int(row.get('node', -1)) == beat_index) and (str(row.get('path', '')) == relative_path)]
            if len(rows) != 1:
                raise SourceValidationError(f'REDACTED_278{candidate}')
            row = rows[0]
            stat = candidate.stat()
            if row.get('authored_text') != authored_text:
                raise SourceValidationError(f'REDACTED_279{candidate}')
            if int(row.get('bytes', -1)) != stat.st_size or int(row.get('modified_ns', -1)) != stat.st_mtime_ns:
                raise SourceValidationError(f'REDACTED_280{candidate}')
            if int(row.get('duration_us', -1)) != int(expected_duration or -1):
                raise SourceValidationError(f'REDACTED_281{candidate}')
            continue
        actual_duration = _probe_audio_duration_us(candidate)
        if expected_duration is not None and abs(actual_duration - int(expected_duration)) > 20000:
            raise SourceValidationError(f'REDACTED_282{candidate}')

def require_reference_edit_source(brief_path: str | Path, brief: dict[str, Any]) -> None:
    source = brief.get('writing_context', {}).get('reference_story_model', {}).get('source', {})
    if not isinstance(source, dict) or source.get('kind') != 'user_reference_video':
        return
    package_root = _package_root_for_story(brief_path) or Path(brief_path).resolve().parent
    reference_path = Path(str(source.get('local_path', ''))).expanduser()
    if not reference_path.is_absolute():
        reference_path = package_root / reference_path
    reference_path = reference_path.resolve()
    if not reference_path.is_file():
        raise SourceValidationError(f'REDACTED_283{reference_path}')
    required_fields = ('public_locator', 'bytes', 'modified_ns', 'duration_us', 'width', 'height', 'transcript_lines')
    missing = [field for field in required_fields if source.get(field) in (None, '', [])]
    if missing:
        raise SourceValidationError(f'REDACTED_284{missing}')
    stat = reference_path.stat()
    if int(source['bytes']) != stat.st_size:
        raise SourceValidationError('REDACTED_285')
    if int(source['modified_ns']) != stat.st_mtime_ns:
        raise SourceValidationError('REDACTED_286')
    for field in ('duration_us', 'width', 'height'):
        if int(source[field]) <= 0:
            raise SourceValidationError(f'REDACTED_287{field}REDACTED_288')

def profile_reference_video(video_path: str | Path, public_locator: str) -> dict[str, Any]:
    path = Path(video_path).expanduser().resolve()
    if not path.is_file():
        raise SourceValidationError(f'REDACTED_289{path}')
    completed = subprocess.run(['ffprobe', 'REDACTED_260', 'error', 'REDACTED_263', 'REDACTED_290', 'REDACTED_265', 'json', str(path)], capture_output=True, text=True, encoding='utf-8', errors='replace', check=False)
    if completed.returncode != 0:
        raise SourceValidationError(f'REDACTED_291{path}')
    probe = json.loads(completed.stdout)
    video_stream = next((item for item in probe.get('streams', []) if item.get('codec_type') == 'video'), {})
    duration = probe.get('format', {}).get('duration') or video_stream.get('duration') or 0
    stat = path.stat()
    return {'kind': 'user_reference_video', 'public_locator': public_locator, 'local_path': str(path), 'bytes': stat.st_size, 'modified_ns': stat.st_mtime_ns, 'duration_us': round(float(duration) * 1000000), 'width': int(video_stream.get('width') or 0), 'height': int(video_stream.get('height') or 0)}

def validate_story_source(story: dict[str, Any]) -> list[str]:
    return _schema_errors(story, STORY_SCHEMA)

def execution_packaging_contract(document: dict[str, Any]) -> dict[str, Any]:
    known_durations = [int(beat.get('audio_duration_us', 0) or 0) for beat in document.get('beats', []) if isinstance(beat, dict) and int(beat.get('audio_duration_us', 0) or 0) > 0]
    all_durations_known = bool(known_durations) and len(known_durations) == len(document.get('beats', []))
    readable_count = sum((duration // 1500000 for duration in known_durations))
    minimum_count = 0 if document.get('conversion_mode') == 'one_take_quick' or document.get('editing_route') == 'music_led' else min(4, readable_count) if all_durations_known else 4
    return {'minimum_count': minimum_count, 'phrase_characters': {'minimum': OVERLAY_MIN_VISIBLE_CHARS, 'maximum': OVERLAY_MAX_VISIBLE_CHARS}, 'phrase_source': 'REDACTED_292'}

def packaging_copy_view(document: dict[str, Any], packaging: dict[str, Any]) -> dict[str, Any]:
    if document.get('editing_route') == 'music_led':
        if packaging.get('text_overlays'):
            raise ValueError('REDACTED_293')
        return document
    if document.get('packaging_owner') != 'execution':
        return document
    decisions = packaging.get('text_overlays')
    minimum = execution_packaging_contract(document)['minimum_count']
    registered_capacity = packaging.get('readable_template_capacity')
    if registered_capacity is not None:
        if isinstance(registered_capacity, bool) or not isinstance(registered_capacity, int) or registered_capacity < 0:
            raise ValueError('REDACTED_294')
        minimum = min(minimum, registered_capacity)
    if not isinstance(decisions, list) or len(decisions) < minimum:
        raise ValueError('REDACTED_295')
    overlays = []
    occupied: dict[int, set[int]] = {}
    for item in decisions:
        if not isinstance(item, dict) or set(item) != {'beat_index', 'text'}:
            raise ValueError('REDACTED_296')
        index, text = (item['beat_index'], item['text'])
        beats = document['beats']
        if isinstance(index, bool) or not isinstance(index, int) or (not 0 <= index < len(beats)):
            raise ValueError('REDACTED_297')
        if not isinstance(text, str) or overlay_phrase_issues(text):
            raise ValueError('REDACTED_298')
        units = beats[index]['caption_units']
        normalized_units = [_normalize_text(str(unit)) for unit in units]
        phrase = _normalize_text(text)
        joined = ''.join(normalized_units)
        start = joined.find(phrase)
        if start < 0:
            raise ValueError('REDACTED_299')
        offset, selected = (0, [])
        for unit_index, unit in enumerate(normalized_units):
            if offset < start + len(phrase) and offset + len(unit) > start:
                selected.append(unit_index)
            offset += len(unit)
        character_positions = set(range(start, start + len(phrase)))
        if not selected or occupied.setdefault(index, set()).intersection(character_positions):
            raise ValueError('REDACTED_300')
        occupied[index].update(character_positions)
        overlays.append({'beat_index': index, 'text': text, 'caption_unit_start': selected[0], 'caption_unit_end': selected[-1] + 1})
    projected = dict(document)
    projected['overlays'] = sorted(overlays, key=lambda row: (row['beat_index'], row['caption_unit_start']))
    return projected

def validate_output(copy: dict[str, Any]) -> list[str]:
    return _schema_errors(copy, OUTPUT_SCHEMA)

def _language_reference_issues(brief: dict[str, Any], copy: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    source = brief.get('writing_context', {}).get('reference_story_model', {}).get('source', {})
    source_kind = source.get('kind') if isinstance(source, dict) else None
    direct_sample_id = str(brief.get('language_reference_sample_id', '')).strip()
    if direct_sample_id:
        sample_id = direct_sample_id
        reference_lines = load_zigou_corpus().get(sample_id, {})
        reference_functions = load_zigou_functions().get(sample_id, {})
        expected_kind = 'zigou'
    elif source_kind == 'zigou':
        sample_id = str(source.get('sample_id', ''))
        reference_lines = load_zigou_corpus().get(sample_id, {})
        reference_functions = load_zigou_functions().get(sample_id, {})
        expected_kind = 'zigou'
    else:
        sample_id = ''
        reference_lines = {index: str(line).strip() for index, line in enumerate(source.get('transcript_lines', []), start=1)} if isinstance(source, dict) else {}
        expected_kind = 'user_reference'
        reference_functions = {}
    for index, beat in enumerate(copy.get('beats', [])):
        if not isinstance(beat, dict):
            continue
        language = beat.get('language_reference')
        if beat.get('voice_mode') != 'tts':
            if language is not None:
                issues.append(f'REDACTED_152{index}REDACTED_301')
            continue
        if not isinstance(language, dict):
            issues.append(f'REDACTED_152{index}REDACTED_302')
            continue
        position = int(language.get('source_position', 0))
        expected_ref = f'REDACTED_221{sample_id}:{position}' if expected_kind == 'zigou' else f"REDACTED_303{source.get('public_locator', '')}:{position}"
        if language.get('source_kind') != expected_kind:
            issues.append(f'REDACTED_152{index}REDACTED_304')
        if str(language.get('source_ref', '')) != expected_ref:
            issues.append(f'REDACTED_152{index}REDACTED_305')
        if str(language.get('source_line', '')) != str(reference_lines.get(position, '')):
            issues.append(f'REDACTED_152{index}REDACTED_306')
        function_id = str(language.get('function_id', '')).strip()
        if expected_kind == 'zigou' and function_id != str(reference_functions.get(position, '')):
            issues.append(f'REDACTED_152{index}REDACTED_307')
        if not direct_sample_id and function_id != str(beat.get('speech_act', '')).strip():
            issues.append(f'REDACTED_152{index}REDACTED_308')
        if str(language.get('language_function', '')).strip() != function_id:
            issues.append(f'REDACTED_152{index}REDACTED_309')
        if _normalize_text(str(beat.get('text', ''))) != _normalize_text(str(language.get('adapted_line', ''))):
            issues.append(f'REDACTED_152{index}REDACTED_310')
    return issues

def _corpus_rewrite_issues(brief: dict[str, Any], copy: dict[str, Any]) -> list[str]:
    if not brief.get('copy_rewrite_required'):
        return []
    issues: list[str] = []
    receipt = copy.get('REDACTED_311')
    if not isinstance(receipt, list) or len(receipt) < 3:
        issues.append('REDACTED_312')
    elif len({str(item).split(':', 1)[0] for item in receipt}) < 2:
        issues.append('REDACTED_313')
    direction_by_id = {str(beat.get('delivery_event_id', '')): str(beat.get('statement', '')) for beat in brief.get('delivery_story', {}).get('beats', []) if isinstance(beat, dict) and beat.get('origin') == 'tts_bridge'}
    for index, beat in enumerate(copy.get('beats', [])):
        if not isinstance(beat, dict) or beat.get('voice_mode') != 'tts':
            continue
        event_id = str(beat.get('event_id', ''))
        if _normalize_text(str(beat.get('text', ''))) == _normalize_text(direction_by_id.get(event_id, '')):
            issues.append(f'REDACTED_152{index}REDACTED_314')
    return issues

def lint_copy(brief: dict[str, Any], copy: dict[str, Any]) -> dict[str, Any]:
    if brief.get('editing_route') == 'music_led':
        from scripts.aheng_stage_contracts import StageContractError
        try:
            from scripts.aheng_music_led import validate_music_copy
            validate_music_copy(brief, copy)
        except (ValueError, StageContractError) as exc:
            return {'passed': False, 'hard_errors': [str(exc)]}
        return {'passed': True, 'hard_errors': []}
    errors = [f'REDACTED_315{item}' for item in validate_story_source(brief)]
    errors.extend((f'REDACTED_316{item}' for item in validate_output(copy)))
    if errors:
        return {'passed': False, 'hard_errors': errors}
    errors.extend(caption_layout_issues(copy))
    if copy.get('story_id') != brief.get('story_id'):
        errors.append('REDACTED_317')
    one_take_quick = brief.get('conversion_mode') == 'one_take_quick'
    overlay_count = len(copy.get('overlays', []))
    if not one_take_quick and copy.get('packaging_owner') != 'execution' and (overlay_count < execution_packaging_contract(brief)['minimum_count']):
        errors.append('REDACTED_318')
    beats = copy.get('beats', [])
    expected_script = ''.join((str(beat.get('text', '')) for beat in beats if isinstance(beat, dict)))
    if _normalize_text(expected_script) != _normalize_text(str(copy.get('script', ''))):
        errors.append('REDACTED_319')
    refs = _fact_refs(brief)
    event_source_refs = {str(ref) for event in _event_map(brief).values() for ref in event.get('evidence_refs', [])}
    valid_beat_refs = set(refs) | event_source_refs
    events = _event_map(brief)
    resolved_by_event = {str(row.get('event_id', '')): row for row in copy.get('resolved_voice_sequence', []) if isinstance(row, dict) and str(row.get('event_id', ''))}
    revision = copy.get('REDACTED_320', {})
    omitted_tts = set(revision.get('omitted_tts_event_ids', []))
    omitted_original = set(revision.get('omitted_original_event_ids', []))
    omitted = omitted_tts | omitted_original
    groups = revision.get('tts_event_sources', {})
    event_order = list(events)

    def is_tts(identity):
        event = events.get(identity)
        return bool(event and (not (event.get('evidence_mode') == 'original_event' and event.get('event_type') == 'speech_action')) and (brief.get('conversion_mode') != 'no_narration_reference'))
    if omitted_tts & omitted_original:
        errors.append('REDACTED_321')
    if any((not is_tts(identity) for identity in omitted_tts)):
        errors.append('REDACTED_322')
    if any((identity not in events or is_tts(identity) for identity in omitted_original)):
        errors.append('REDACTED_323')
    if any((identity in resolved_by_event for identity in omitted_original)):
        errors.append('REDACTED_324')
    for identity, sources in groups.items():
        if identity not in sources or not all((is_tts(source) for source in sources)) or sources != [source for source in event_order if source in sources]:
            errors.append('REDACTED_325')
            continue
        start, end = (event_order.index(sources[0]), event_order.index(sources[-1]))
        if any((not is_tts(source) for source in event_order[start:end + 1])):
            errors.append('REDACTED_326')
    for index, beat in enumerate(beats):
        if not isinstance(beat, dict):
            continue
        event_id = str(beat.get('event_id', ''))
        event = events.get(event_id)
        if event is None:
            errors.append(f'REDACTED_152{index}REDACTED_327{event_id}')
        beat_refs = {str(ref) for ref in beat.get('evidence_refs', [])}
        if event is not None:
            event_refs = {str(ref) for source in groups.get(event_id, [event_id]) for ref in events.get(source, {}).get('evidence_refs', [])}
            missing_event_refs = event_refs - beat_refs
            if missing_event_refs:
                errors.append(f'REDACTED_152{index}REDACTED_328{sorted(missing_event_refs)}')
            added_event_refs = beat_refs - event_refs
            if added_event_refs:
                errors.append(f'REDACTED_152{index}REDACTED_329{sorted(added_event_refs)}REDACTED_330')
        for ref in beat_refs:
            ref = str(ref)
            if ref not in valid_beat_refs:
                errors.append(f'REDACTED_152{index}REDACTED_331{ref}')
        caption_units = beat.get('caption_units', [])
        if _normalize_text(''.join(map(str, caption_units))) != _normalize_text(str(beat.get('text', ''))):
            errors.append(f'REDACTED_152{index}REDACTED_332')
        for caption_index, caption in enumerate(caption_units):
            visible = caption_visible_text(str(caption))
            if len(visible) > CAPTION_MAX_CHARS:
                errors.append(f'REDACTED_152{index}REDACTED_333{caption_index}REDACTED_334{CAPTION_MAX_CHARS}REDACTED_335')
        subtitle_units = beat.get('subtitle_units')
        if subtitle_units is not None:
            if not isinstance(subtitle_units, list) or not subtitle_units:
                errors.append(f'REDACTED_152{index}REDACTED_336')
            else:
                for subtitle_index, subtitle in enumerate(subtitle_units):
                    visible = caption_visible_text(str(subtitle))
                    if not visible or len(visible) > CAPTION_MAX_CHARS:
                        errors.append(f'REDACTED_152{index}REDACTED_337{subtitle_index}REDACTED_338{CAPTION_MAX_CHARS}REDACTED_335')
        if event and event.get('evidence_mode') == 'original_event' and (event.get('event_type') == 'speech_action'):
            expected_voice_mode = 'original'
        elif brief.get('conversion_mode') == 'no_narration_reference' and event and (event.get('event_type') == 'visual_action') and (brief.get('writing_context', {}).get('reference_story_model', {}).get('source', {}).get('kind') == 'user_reference_video'):
            expected_voice_mode = 'silent'
        else:
            expected_voice_mode = 'tts'
        if beat.get('voice_mode') != expected_voice_mode:
            errors.append(f'REDACTED_152{index}REDACTED_339{expected_voice_mode}REDACTED_340')
        if expected_voice_mode == 'original' and event is not None and (not (isinstance(resolved_by_event.get(event_id), dict) and resolved_by_event[event_id].get('kind') == 'original' and (resolved_by_event[event_id].get('decision') == 'trim_original') and (str(resolved_by_event[event_id].get('final_text', '')) == str(beat.get('text', ''))))) and (_normalize_text(str(event.get('statement', ''))) != _normalize_text(str(beat.get('text', '')))):
            errors.append(f'REDACTED_152{index}REDACTED_341')
        if beat.get('voice_mode') == 'tts':
            language_issues = consumer_language_issues(str(beat.get('text', '')))
            if language_issues:
                errors.append(f'REDACTED_152{index}REDACTED_342{language_issues}')
    overlays = copy.get('overlays', [])
    previous_anchor_end_by_beat: dict[int, int] = {}
    previous_character_end_by_beat: dict[int, int] = {}
    for index, overlay in enumerate(overlays):
        if isinstance(overlay, dict) and int(overlay.get('beat_index', -1)) not in range(len(beats)):
            errors.append(f'REDACTED_343{index}REDACTED_344')
        if isinstance(overlay, dict) and int(overlay.get('beat_index', -1)) in range(len(beats)):
            beat_index = int(overlay['beat_index'])
            overlay_text = str(overlay.get('text', ''))
            if not _overlay_supported(brief, beats[beat_index], overlay_text):
                errors.append(f'REDACTED_343{index}REDACTED_345')
            language_issues = consumer_language_issues(overlay_text)
            if language_issues:
                errors.append(f'REDACTED_343{index}REDACTED_346{language_issues}')
            phrase_issues = overlay_phrase_issues(overlay_text)
            if phrase_issues:
                errors.append(f'REDACTED_343{index}REDACTED_347{phrase_issues}')
            has_anchor_start = 'caption_unit_start' in overlay
            has_anchor_end = 'caption_unit_end' in overlay
            anchor_required = int(copy.get('schema_version', 2)) >= 3
            if has_anchor_start != has_anchor_end:
                errors.append(f'REDACTED_343{index}REDACTED_348')
                continue
            if anchor_required and (not has_anchor_start):
                errors.append(f'REDACTED_343{index}REDACTED_349')
                continue
            if not has_anchor_start:
                continue
            start = overlay.get('caption_unit_start')
            end = overlay.get('caption_unit_end')
            caption_units = beats[beat_index].get('caption_units', [])
            if isinstance(start, bool) or not isinstance(start, int) or isinstance(end, bool) or (not isinstance(end, int)) or (start < 0) or (end <= start) or (end > len(caption_units)):
                errors.append(f'REDACTED_343{index}REDACTED_350{len(caption_units)}')
                continue
            normalized_units = [_normalize_text(str(item)) for item in caption_units]
            anchor_text = ''.join(normalized_units[start:end])
            phrase = _normalize_text(overlay_text)
            local_character_start = anchor_text.find(phrase)
            absolute_character_start = sum((len(item) for item in normalized_units[:start])) + local_character_start if local_character_start >= 0 else None
            previous_end = previous_anchor_end_by_beat.get(beat_index)
            previous_character_end = previous_character_end_by_beat.get(beat_index)
            if absolute_character_start is not None:
                if previous_character_end is not None and absolute_character_start < previous_character_end:
                    errors.append(f'REDACTED_343{index}REDACTED_351')
                previous_character_end_by_beat[beat_index] = absolute_character_start + len(phrase)
            elif previous_end is not None and start < previous_end:
                errors.append(f'REDACTED_343{index}REDACTED_351')
            previous_anchor_end_by_beat[beat_index] = end
            spoken_anchor = ''.join((str(item) for item in caption_units[start:end]))
            if not _overlay_text_supported_by_context(spoken_anchor, overlay_text):
                errors.append(f'REDACTED_343{index}REDACTED_352')
    errors.extend(_copy_progression_issues(brief, copy))
    errors.extend(_dish_reporting_issues(brief, copy))
    if copy.get('schema_version') != 6:
        errors.extend(_language_reference_issues(brief, copy))
        errors.extend(_corpus_rewrite_issues(brief, copy))
        errors.extend(_persuasion_quality_issues(brief, copy))
    else:
        if expected_script != copy.get('script'):
            errors.append('REDACTED_353')
        expected_ids = [str(e['event_id']) for e in brief['writing_context']['event_spine'] if str(e['event_id']) not in omitted]
        if [str(b['event_id']) for b in beats] != expected_ids:
            errors.append('REDACTED_354')
        for index, beat in enumerate(beats):
            if ''.join(beat['caption_units']) != beat['text']:
                errors.append(f'REDACTED_152{index}REDACTED_355')
            event = events.get(str(beat['event_id']))
            resolved = resolved_by_event.get(str(beat['event_id']))
            allowed_trim = isinstance(resolved, dict) and resolved.get('kind') == 'original' and (resolved.get('decision') == 'trim_original') and (resolved.get('final_text') == beat['text'])
            if beat['voice_mode'] == 'original' and event and (beat['text'] != event['statement']) and (not allowed_trim):
                errors.append(f'REDACTED_152{index}REDACTED_356')
    return {'passed': not errors, 'hard_errors': errors}

def validate_story_inputs(story_path: str | Path, story: dict[str, Any], *, validated_ledger: dict[str, Any] | None=None, validated_material_view: dict[str, Any] | None=None) -> list[str]:
    if story.get('editing_route') == 'music_led':
        from scripts.aheng_stage_contracts import StageContractError
        try:
            from scripts.aheng_music_led import validate_music_story
            from scripts.content_package_gate import current_operation_for_package
            root = _package_root_for_story(story_path)
            if root is None:
                return ['REDACTED_357']
            if story.get('package_name') != root.name:
                return ['REDACTED_358']
            ledger = validated_ledger if validated_ledger is not None else require_package_material_source(story_path, story)
            slot = str(story.get('delivery_story', {}).get('slot', ''))
            validate_music_story(story, ledger, current_operation_for_package(root), slot)
            return []
        except (ValueError, OSError, StageContractError) as exc:
            return [str(exc)]
    errors = validate_story_source(story)
    if errors:
        return errors
    mode = str(story.get('conversion_mode', '')).strip()
    if mode not in SUPPORTED_CONVERSION_MODES:
        errors.append(f'REDACTED_359{mode!r}')
    try:
        ledger = validated_ledger if validated_ledger is not None else require_package_material_source(story_path, story)
        package_root = _package_root_for_story(story_path)
        if package_root is not None:
            package_identity = str(story.get('package_name') or story.get('brand', '')).strip()
            if package_identity != package_root.name:
                errors.append('REDACTED_360')
        if 'facts' in story:
            errors.append('REDACTED_361')
        errors.extend(voice_policy_story_issues(story, ledger))
        current_speech_events: list[dict[str, Any]] = []
        if package_root is not None:
            current_view = validated_material_view if isinstance(validated_material_view, dict) else material_consumption_view(package_root, source_data=ledger)
            current_speech_events = current_view.get('material_contract', {}).get('speech_events', [])
        errors.extend(_original_event_issues(story, ledger, current_speech_events=current_speech_events))
        errors.extend(_story_event_contract_issues(story, ledger, current_speech_events=current_speech_events))
        errors.extend(_reference_story_issues(story))
        require_reference_edit_source(story_path, story)
    except (SourceValidationError, MaterialSourceError, ValueError, KeyError) as exc:
        errors.append(str(exc))
    return errors

def require_copy_stage_ready(stories: list[tuple[str, str | Path, dict[str, Any]]], *, validated_ledger: dict[str, Any] | None=None) -> None:
    errors: list[str] = []
    for slot, story_path, story in stories:
        errors.extend((f'{slot}: {error}' for error in validate_story_inputs(story_path, story, validated_ledger=validated_ledger)))
    if errors:
        detail = '\n'.join((f'- {error}' for error in errors))
        raise SourceValidationError(f'REDACTED_362{detail}')

def _story_event_signature(brief: dict[str, Any]) -> str:
    rows = []
    for event in story_progression_events(brief):
        rows.append({'story_function_id': str(event.get('story_function_id', '')).strip(), 'event_type': str(event.get('event_type', '')).strip(), 'evidence_mode': str(event.get('evidence_mode', '')).strip(), 'statement': _normalize_text(str(event.get('statement', ''))), 'candidate_id': str(event.get('candidate_id', '')).strip(), 'source_id': str(event.get('source_id', '')).strip().replace('\\', '/').casefold(), 'source_start_us': event.get('source_start_us'), 'source_end_us': event.get('source_end_us'), 'original_adoption_span': event.get('original_adoption_span'), 'evidence_refs': sorted((str(ref).strip() for ref in event.get('evidence_refs', []) if str(ref).strip()))})
    if not rows:
        return ''
    return json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(',', ':'))

def _package_copy_items(package_root: Path, proposed: list[tuple[str, dict[str, Any], dict[str, Any]]]) -> list[tuple[str, dict[str, Any], dict[str, Any]]]:
    merged = {str(slot).strip().upper(): (brief, copy) for slot, brief, copy in proposed}
    story_root = package_root / 'REDACTED_60'
    copy_root = package_root / 'REDACTED_363'
    if story_root.is_dir() and copy_root.is_dir():
        for story_path in story_root.glob('REDACTED_364'):
            slot = story_path.name[:-len('_story.json')].upper()
            if slot in merged:
                continue
            copy_path = copy_root / f'{slot}_copy.json'
            if not copy_path.is_file():
                continue
            try:
                merged[slot] = (load_json(story_path), load_json(copy_path))
            except (OSError, UnicodeError, json.JSONDecodeError, SourceValidationError):
                continue
    return [(slot, *merged[slot]) for slot in sorted(merged)]

def lint_copy_set(items: list[tuple[str, dict[str, Any], dict[str, Any]]], *, package_root: str | Path | None=None) -> dict[str, Any]:
    per_slot = {slot: lint_copy(brief, copy) for slot, brief, copy in items}
    errors = [f'{slot}: {error}' for slot, result in per_slot.items() for error in result['hard_errors']]
    diversity_items = _package_copy_items(Path(package_root).resolve(), items) if package_root is not None else items
    standard_items = [item for item in diversity_items if item[1].get('conversion_mode') != 'one_take_quick']
    if len(standard_items) >= 2:
        normalized_scripts = {_normalize_text(str(copy.get('script', ''))) for _slot, _brief, copy in standard_items}
        story_ids = {str(brief.get('story_id', '')) for _slot, brief, _copy in standard_items}
        if len(normalized_scripts) != len(standard_items):
            errors.append('REDACTED_365')
        if len(story_ids) != len(standard_items):
            errors.append('REDACTED_366')
        event_signatures = [_story_event_signature(brief) for _slot, brief, _copy in standard_items]
        if all(event_signatures) and len(set(event_signatures)) != len(standard_items):
            errors.append('REDACTED_367')
        for index, (left_slot, _left_brief, left_copy) in enumerate(standard_items):
            for right_slot, _right_brief, right_copy in standard_items[index + 1:]:
                if stories_are_near_duplicates({**_left_brief, **left_copy}, {**_right_brief, **right_copy}):
                    errors.append(f'REDACTED_368{left_slot},{right_slot}REDACTED_369' + BATCH_CONTENT_TASK)
    return {'passed': not errors, 'hard_errors': errors, 'per_slot': per_slot}

def _print_json(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))

def main(argv: list[str] | None=None) -> int:
    parser = argparse.ArgumentParser(description='REDACTED_370')
    subparsers = parser.add_subparsers(dest='command', required=True)
    validate_parser = subparsers.add_parser('REDACTED_371', help='REDACTED_372')
    validate_parser.add_argument('REDACTED_373', required=True)
    profile_parser = subparsers.add_parser('REDACTED_374', help='REDACTED_375')
    profile_parser.add_argument('REDACTED_376', required=True)
    profile_parser.add_argument('REDACTED_377', required=True)
    lint_parser = subparsers.add_parser('lint', help='REDACTED_378')
    lint_parser.add_argument('REDACTED_373', required=True)
    lint_parser.add_argument('REDACTED_379', required=True)
    args = parser.parse_args(argv)
    if args.command == 'REDACTED_374':
        try:
            result = {'passed': True, 'source': profile_reference_video(args.video, args.public_locator)}
        except (SourceValidationError, ValueError, json.JSONDecodeError) as exc:
            result = {'passed': False, 'errors': [str(exc)]}
        _print_json(result)
        return 0 if result['passed'] else 2
    story = load_json(args.story)
    if args.command == 'REDACTED_371':
        errors = validate_story_inputs(args.story, story)
        result = {'passed': not errors, 'errors': errors}
        _print_json(result)
        return 0 if result['passed'] else 2
    copy_value = load_json(args.copy)
    errors = validate_story_source(story) + validate_output(copy_value)
    brief = story
    if errors:
        result = {'passed': False, 'hard_errors': errors}
    else:
        try:
            source_errors = validate_story_inputs(args.story, brief)
            validate_audio_candidates(args.story, args.copy, brief)
        except (SourceValidationError, ValueError, KeyError) as exc:
            source_errors = [str(exc)]
        result = lint_copy(brief, copy_value)
        result['hard_errors'] = source_errors + result['hard_errors']
        result['passed'] = not result['hard_errors']
    _print_json(result)
    return 0 if result['passed'] else 2
if __name__ == '__main__':
    sys.exit(main())

def complete_reference_natural_duration_allowed(package_root: Path, story: dict[str, Any], copy_document: dict[str, Any], duration_requirement: dict[str, Any] | None) -> bool:
    delivery = story.get('delivery_story', {})
    if story.get('conversion_mode') != 'long_conversion' or (duration_requirement or {}).get('kind') not in (None, '', 'none') or delivery.get('voice_route') != 'tts_only' or (copy_document.get('voice_route') != 'tts_only'):
        return False
    selected = delivery.get('reference_sample_id', '')
    if not str(selected).startswith('user_reference_'):
        return False
    from scripts.aheng_external_reference import validate_external_references
    from scripts.content_package_gate import current_operation_for_package
    operation = current_operation_for_package(package_root)
    if duration_requirement_from_text(str(operation.get('user_text', ''))).get('kind') != 'none':
        return False
    texts = validate_external_references(operation.get('creative_reference_media', []))
    reference_ids = {'user_reference_' + hashlib.sha256(text.encode('utf-8')).hexdigest()[:24] for text in texts}
    model = story.get('writing_context', {}).get('reference_story_model', {})
    sequence = model.get('full_sequence', []) if isinstance(model, dict) else []
    lines = [row.get('source_line', '') for row in sequence if isinstance(row, dict)]
    positions = [row.get('source_position') for row in sequence if isinstance(row, dict)]
    if sequence and len(lines) == len(sequence) and all((isinstance(line, str) and line.strip() for line in lines)) and (positions == list(range(1, len(sequence) + 1))) and (model.get('source', {}).get('sample_id') == selected):
        retained_id = 'user_reference_' + hashlib.sha256('\n'.join(lines).encode('utf-8')).hexdigest()[:24]
        if retained_id == selected:
            reference_ids.add(retained_id)
    beats = delivery.get('beats', [])
    if selected not in reference_ids or not beats or any((beat.get('origin') != 'tts_bridge' for beat in beats)):
        return False
    script = ''.join((beat['statement'] for beat in beats))
    return bool(script.strip()) and copy_document.get('script') == script
