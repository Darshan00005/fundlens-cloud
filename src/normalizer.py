"""Numerical parsing, percentage normalisation, monetary conversion and ISIN validation."""
from __future__ import annotations

import math
import re
from typing import Any, Optional

ISIN_PATTERN = r'[A-Z]{2}[A-Z0-9]{9}[0-9]'
LAKH = 100000
REPORTED_VALUE_UNIT = 'INR lakh'


def text(v: Any) -> str:
    """Return ``v`` as a string with runs of whitespace collapsed; ``None`` becomes ``''``."""
    return ' '.join(str(v or '').split())


def key(v: Any) -> str:
    """Return a lowercase alphanumeric-only key used for fuzzy name matching."""
    return re.sub(r'[^a-z0-9]', '', text(v).lower())


def num(v: Any) -> Optional[float]:
    """Parse a cell value as a float, accepting thousands separators; return ``None`` if not numeric."""
    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
        return float(v)
    try:
        parsed = float(str(v).replace(',', '').strip())
        return parsed if math.isfinite(parsed) else None
    except (ValueError, TypeError):
        return None


def looks_like_isin(v: str) -> bool:
    """Return True if ``v`` has the 12-character ISIN shape (checksum not verified)."""
    return bool(re.fullmatch(ISIN_PATTERN, v))


def isin_valid(v: str) -> bool:
    """Validate an ISIN's format and its Luhn (mod 10) check digit."""
    if not re.fullmatch(ISIN_PATTERN, v):
        return False
    digits = ''.join(str(ord(c) - 55) if c.isalpha() else c for c in v)
    return sum(sum(map(int, str(int(c) * (1 + i % 2)))) for i, c in enumerate(reversed(digits))) % 10 == 0


def weight_scale(total: Optional[float]) -> int:
    """Return the multiplier that turns reported weights into percentages.

    The reported total must be either 1 (fractions) or 100 (percentages) within 0.001.
    """
    if total is None or min(abs(total - 1), abs(total - 100)) > 0.001:
        raise ValueError('Invalid reported total')
    return 100 if abs(total - 1) < 0.001 else 1


def parse_weight(raw: Any, scale: int) -> tuple[Optional[float], list[str]]:
    """Normalise a reported weight to percent of net assets.

    Returns the weight (or ``None``) and the quality flags raised while parsing.
    """
    flags: list[str] = []
    weight = num(raw)
    if weight is not None:
        weight *= scale
    elif isinstance(raw, str) and raw.strip().endswith('%'):
        weight = num(raw.replace('$', '').replace('%', ''))
        flags.append('text_weight')
    else:
        flags.append('unparsed_weight')
    return weight, flags


def lakh_to_inr(v: float) -> float:
    """Convert a value reported in INR lakh to INR."""
    return v * LAKH
