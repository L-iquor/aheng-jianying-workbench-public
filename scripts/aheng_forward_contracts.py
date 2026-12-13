from __future__ import annotations
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

@dataclass(frozen=True)
class ProductionGap:
    code: str
    stage: str
    slot: str
    artifact: str
    field_path: str
    affected_ids: tuple[str, ...]
    missing_or_invalid_input: str

    def to_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value['affected_ids'] = list(self.affected_ids)
        return value

class ForwardProductionError(RuntimeError):

    def __init__(self, gap: ProductionGap):
        self.gap = gap
        super().__init__(gap.missing_or_invalid_input)

def fail(code: str, stage: str, slot: str, artifact: str | Path, field_path: str, message: str, *affected_ids: str) -> None:
    raise ForwardProductionError(ProductionGap(code=code, stage=stage, slot=slot, artifact=str(artifact), field_path=field_path, affected_ids=tuple((value for value in affected_ids if value)), missing_or_invalid_input=message))

def assert_canonical_execution_inputs(package_root: Path, slots: list[str], materials: dict[str, Any], stories: dict[str, dict[str, Any]], copies: dict[str, dict[str, Any]], audio_programs: dict[str, dict[str, Any]]) -> None:
    if int(materials.get('schema_version', 0)) != 8:
        fail('canonical_materials_required', 'material_understanding', '*', package_root / 'REDACTED_1297' / 'materials.json', 'schema_version', 'REDACTED_3469')
    candidates = materials.get('visual_candidates')
    if not isinstance(candidates, list) or not candidates:
        fail('visual_candidates_missing', 'material_understanding', '*', package_root / 'REDACTED_1297' / 'materials.json', 'visual_candidates', 'REDACTED_3470')
    for index, candidate in enumerate(candidates):
        if not isinstance(candidate, dict) or candidate.get('usability') == 'reject':
            continue
        candidate_id = str(candidate.get('candidate_id', ''))
        supports = candidate.get('evidence_support')
        privacy = candidate.get('privacy_review')
        if candidate_id and supports == [] and (candidate.get('usability') in {'transition', 'unresolved'}):
            continue
        if not candidate_id or not isinstance(supports, list) or (not supports):
            fail('candidate_support_incomplete', 'material_understanding', '*', package_root / 'REDACTED_1297' / 'materials.json', f'REDACTED_3471{index}REDACTED_3472', 'REDACTED_3473', candidate_id)
        if not isinstance(privacy, dict):
            fail('privacy_contract_missing', 'material_understanding', '*', package_root / 'REDACTED_1297' / 'materials.json', f'REDACTED_3471{index}REDACTED_3474', 'REDACTED_3475', candidate_id)
        result = privacy.get('contact_result')
        regions = privacy.get('regions')
        if result == 'clear' and regions not in ([], None):
            fail('privacy_clear_has_regions', 'material_understanding', '*', package_root / 'REDACTED_1297' / 'materials.json', f'REDACTED_3471{index}REDACTED_3476', 'REDACTED_3477', candidate_id)
        if result == 'mosaic_required' and (not isinstance(regions, list)):
            fail('privacy_regions_missing', 'material_understanding', '*', package_root / 'REDACTED_1297' / 'materials.json', f'REDACTED_3471{index}REDACTED_3476', 'REDACTED_3478', candidate_id)
    for slot in slots:
        if slot not in stories or slot not in copies:
            fail('creative_artifact_missing', 'continuous_creation', slot, package_root, 'REDACTED_3479', 'REDACTED_3480')
        program = audio_programs.get(slot)
        if not isinstance(program, dict) or not isinstance(program.get('segments'), list):
            fail('audio_program_missing', 'audio_compile', slot, package_root / 'REDACTED_1301' / 'REDACTED_2829' / f'{slot}REDACTED_454', 'audio_program', 'REDACTED_3481')
        if int(program.get('duration_us', 0)) <= 0:
            fail('audio_duration_invalid', 'audio_compile', slot, package_root / 'REDACTED_1301' / 'REDACTED_2829' / f'{slot}REDACTED_454', 'audio_program.duration_us', 'REDACTED_3482')

def structured_error(exc: BaseException) -> dict[str, Any]:
    if isinstance(exc, ForwardProductionError):
        return {'status': 'stopped', 'error': exc.gap.to_dict()}
    return {'status': 'stopped', 'error': {'code': 'external_or_programming_failure', 'stage': 'unknown', 'slot': '*', 'artifact': '', 'field_path': '', 'affected_ids': [], 'missing_or_invalid_input': str(exc)}}
