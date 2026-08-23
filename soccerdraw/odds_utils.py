"""American <-> decimal odds conversion helpers."""

from __future__ import annotations


def american_to_decimal(american: int) -> float:
    if american > 0:
        return round(1 + american / 100, 4)
    return round(1 + 100 / abs(american), 4)


def decimal_to_american(decimal: float) -> int:
    if decimal >= 2.0:
        return round((decimal - 1) * 100)
    return round(-100 / (decimal - 1))
