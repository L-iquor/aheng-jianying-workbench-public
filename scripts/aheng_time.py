from __future__ import annotations
'REDACTED_5784'
from decimal import Decimal
from fractions import Fraction
from typing import Any
try:
    from scripts.aheng_program_model import _round_nonnegative_ratio
except ImportError:
    from aheng_program_model import _round_nonnegative_ratio
MICROSECONDS_PER_SECOND = 1000000
TIME_CONTRACT_VERSION = 1

class TimeRangeError(ValueError):
    pass

def _round_fraction(value: Fraction) -> int:
    if value < 0:
        raise TimeRangeError('REDACTED_5785')
    return _round_nonnegative_ratio(value.numerator, value.denominator)

def seconds_to_us(value: Any) -> int:
    if isinstance(value, bool):
        raise TimeRangeError('REDACTED_5786')
    try:
        decimal = Decimal(str(value))
    except Exception as exc:
        raise TimeRangeError(f'REDACTED_5787{value!r}') from exc
    if not decimal.is_finite() or decimal < 0:
        raise TimeRangeError(f'REDACTED_5787{value!r}')
    return _round_fraction(Fraction(decimal) * MICROSECONDS_PER_SECOND)

def units_to_us(units: int, units_per_second: int | Fraction) -> int:
    if isinstance(units, bool) or not isinstance(units, int) or units < 0:
        raise TimeRangeError('REDACTED_5788')
    rate = Fraction(units_per_second)
    if rate <= 0:
        raise TimeRangeError('REDACTED_5789')
    return _round_fraction(Fraction(units * MICROSECONDS_PER_SECOND, 1) / rate)

def time_base_units_to_us(units: int, numerator: int, denominator: int) -> int:
    if numerator <= 0 or denominator <= 0:
        raise TimeRangeError('REDACTED_5790')
    return _round_fraction(Fraction(units * numerator * MICROSECONDS_PER_SECOND, denominator))

def us_to_seconds(value: int) -> float:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise TimeRangeError('REDACTED_5791')
    return value / MICROSECONDS_PER_SECOND

def canonical_range(start_us: int, end_us: int, *, source_start_us: int=0, source_end_us: int | None=None, allow_empty: bool=False) -> dict[str, int]:
    for label, value in (('start_us', start_us), ('end_us', end_us), ('source_start_us', source_start_us)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise TimeRangeError(f'{label}REDACTED_5792')
    if source_end_us is not None and (isinstance(source_end_us, bool) or not isinstance(source_end_us, int) or source_end_us < source_start_us):
        raise TimeRangeError('REDACTED_5793')
    clipped_start = max(start_us, source_start_us)
    clipped_end = end_us if source_end_us is None else min(end_us, source_end_us)
    if clipped_end < clipped_start or (clipped_end == clipped_start and (not allow_empty)):
        raise TimeRangeError(f'REDACTED_5794{clipped_start}, {clipped_end})')
    return {'start_us': clipped_start, 'end_us': clipped_end}

def guarded_range(detected_start_us: int, detected_end_us: int, *, guard_us: int, source_start_us: int, source_end_us: int) -> dict[str, int]:
    detected = canonical_range(detected_start_us, detected_end_us, source_start_us=source_start_us, source_end_us=source_end_us)
    protected = canonical_range(max(source_start_us, detected['start_us'] - max(0, int(guard_us))), min(source_end_us, detected['end_us'] + max(0, int(guard_us))), source_start_us=source_start_us, source_end_us=source_end_us)
    return {'detected_start_us': detected['start_us'], 'detected_end_us': detected['end_us'], 'start_us': protected['start_us'], 'end_us': protected['end_us']}

def range_duration_us(value: dict[str, int]) -> int:
    return int(value['end_us']) - int(value['start_us'])
