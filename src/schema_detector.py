"""Worksheet, header, column and portfolio boundary detection."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Sequence

from openpyxl import load_workbook

from src.normalizer import key, text

FUNDS = ['Parag Parikh Flexi Cap Fund', 'HDFC Flexi Cap Fund', 'Kotak Flexicap Fund', 'ICICI Prudential Large Cap Fund', 'SBI Large Cap Fund', 'Kotak Nifty Alpha 50 Index Fund', 'Motilal Oswal Midcap Fund', 'HDFC Mid Cap Fund', 'Nippon India Small Cap Fund', 'Quant Small Cap Fund']
DATE = '2026-11-30'
HEADER_SCAN_ROWS = 35

Row = Sequence[Any]
Columns = dict[str, Optional[int]]


class SchemaDetectionError(ValueError):
    """Deterministic detection found no unambiguous target sheet, header or verified unit."""


@dataclass(frozen=True)
class SheetSchema:
    """A validated schema supplied from outside deterministic detection.

    ``header_row`` and ``columns`` are zero-based, matching :func:`detect`.
    """
    sheet: str
    header_row: int
    columns: Columns = field(hash=False)
    fund: str
    method: str


def read_sheet_rows(path: Path, sheet: str) -> list[Row]:
    """Return all cell rows of ``sheet`` from a workbook opened read-only."""
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet not in wb.sheetnames:
            raise SchemaDetectionError(f'{path.name}: worksheet {sheet!r} not found')
        return list(wb[sheet].iter_rows())
    finally:
        wb.close()


def detect(rows: Sequence[Row]) -> Optional[tuple[int, Columns]]:
    """Find the holdings header in the first rows of a sheet.

    Returns the zero-based header row index and a mapping of column role to column
    index, or ``None`` if no row has ISIN, name, market value and weight columns.
    Raises ``ValueError`` if the market value column is not stated in lakh.
    """
    for i, row in enumerate(rows[:HEADER_SCAN_ROWS]):
        h = [text(c.value).lower() for c in row]
        rules = {'isin': lambda s: s in ('isin', 'isin code'), 'name': lambda s: 'name' in s and ('instrument' in s or 'issuer' in s), 'value': lambda s: 'market' in s and 'value' in s, 'weight': lambda s: '%' in s and any(t in s for t in ('nav', 'net assets', 'aum')), 'quantity': lambda s: s == 'quantity', 'industry': lambda s: 'industry' in s}
        cols = {k: next((j for j, s in enumerate(h) if f(s)), None) for k, f in rules.items()}
        if any(cols[k] is None for k in ('isin', 'name', 'value', 'weight')):
            continue
        if not re.search(r'lakh|lac', h[cols['value']]):
            raise SchemaDetectionError('Unverified monetary unit')
        # Merged Kotak header starts at A; actual instrument names occupy C.
        if cols['name'] == 0 and cols['isin'] == 3:
            cols['name'] = 2
        return i, cols
    return None


def select_sheet(path: Path) -> tuple[str, list[Row], int, Columns, str]:
    """Return ``(sheet, rows, header_row, columns, fund)`` for the one target sheet in a workbook.

    A sheet qualifies when it has a holdings header and exactly one target fund name
    appears above it. The workbook is opened read-only.
    """
    wb = load_workbook(path, read_only=True, data_only=True)
    candidates = []
    for ws in wb:
        rows = list(ws.iter_rows())
        header = detect(rows)
        if not header:
            continue
        i, c = header
        top = ' '.join(key(cell.value) for row in rows[:i] for cell in row)
        matches = [f for f in FUNDS if key(f) in top]
        if len(matches) == 1:
            candidates.append((ws.title, rows, i, c, matches[0]))
    wb.close()
    # PPFAS contains other schemes, including its own large cap fund; only target names match.
    if len(candidates) != 1:
        raise SchemaDetectionError(f'{path.name}: ambiguous target sheets {[(x[0], x[4]) for x in candidates]}')
    return candidates[0]


def confirm_date(rows: Sequence[Row], header_row: int, fund: str) -> None:
    """Raise ``ValueError`` unless the text above the header states 30 November 2026."""
    top = ' '.join(text(cell.value) for row in rows[:header_row] for cell in row)
    if not re.search(r'30[- /]?(?:nov(?:ember)?)[, /-]*2026|nov(?:ember)?\s+30\s*,?\s*2026|2026-11-30', top, re.I):
        raise ValueError(f'{fund}: date not confirmed')


def cell(row: Row, cols: Columns, role: str) -> Any:
    """Return the value in ``row`` for a column role, or ``None`` if the role is absent."""
    return row[cols[role]].value if cols[role] is not None else None


def labels(row: Row, cols: Columns) -> list[str]:
    """Return the non-empty texts to the left of the market value column."""
    return [text(x.value) for x in row[:cols['value']] if text(x.value)]


def find_total_row(rows: Sequence[Row], header_row: int, cols: Columns, fund: str) -> int:
    """Return the index of the grand total row that ends the portfolio."""
    end = next((j for j in range(header_row + 1, len(rows)) if any(re.fullmatch(r'grand total(?: \(aum\))?|total net assets', s, re.I) for s in labels(rows[j], cols))), None)
    if end is None:
        raise ValueError(f'{fund}: no grand total')
    return end
