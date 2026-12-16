"""Source registry: link every ingested workbook to its AMC disclosure record in ``sources.csv``.

Matching never relies on fuzzy filename similarity:

1. The registry row is selected by the *exact* fund name that extraction read from the workbook
   (one row per fund; duplicates are errors).
2. The registered file is located by its exact filename in the archive directories.
3. File identity is then verified either by identical SHA-256, or, when the ingested workbook
   was derived from the registered download, by identical cell values on the source sheet.

URLs are recorded as given and never fetched; placeholders such as ``url`` are reported as
unverified provenance and are not published as URLs. Nothing is inferred or invented.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Optional, Sequence
from urllib.parse import urlparse

from openpyxl import load_workbook

from src.schema_detector import DATE

REGISTRY_PATH = Path('data/raw/sources.csv')
ARCHIVE_DIRS = (Path('data/raw/holdings'), Path('data/raw'))
REGISTRY_COLUMNS = ('fund_name', 'amc', 'reporting_date', 'filename', 'source_url', 'download_date')
PLACEHOLDER_URLS = {'url', 'urls', 'link', 'links', 'tbd', 'todo', 'na', 'n/a', 'none', 'null', 'nil', '-', '?', 'http://', 'https://', 'source', 'source_url'}
PLACEHOLDER_HOSTS = {'example.com', 'example.org', 'example.net', 'localhost'}
DOCUMENT_EXTENSIONS = ('.xls', '.xlsx', '.xlsm', '.pdf', '.zip', '.csv')

ERROR, WARNING, INFO = 'ERROR', 'WARNING', 'INFO'

URL_RECORDED = 'recorded'
IDENTITY_SHA = 'sha256_match'
IDENTITY_SHEET = 'sheet_content_match'
IDENTITY_FILE_MISSING = 'unverified_registered_file_missing'
IDENTITY_DIFFERS = 'conflict_content_differs'
IDENTITY_NO_ENTRY = 'unregistered'
VERIFIED_IDENTITIES = (IDENTITY_SHA, IDENTITY_SHEET)


@dataclass
class RegistryEntry:
    """One row of ``sources.csv``; ``line`` is the 1-based CSV line number."""
    line: int
    fund_name: str
    amc: str
    reporting_date: str
    filename: str
    source_url: str
    download_date: str
    verified_sha256: str = ""
    verified_by: str = ""


@dataclass
class SourceRecord:
    """Resolved provenance of one ingested workbook."""
    fund_name: str
    ingested_file: str
    ingested_sha256: str
    source_sheet: Optional[str]
    amc: Optional[str] = None
    disclosure_date: Optional[str] = None
    download_date: Optional[str] = None
    registry_filename: Optional[str] = None
    verified_by: Optional[str] = None
    registry_line: Optional[int] = None
    registered_file_path: Optional[str] = None
    registered_file_sha256: Optional[str] = None
    source_identity: str = IDENTITY_NO_ENTRY
    identity_verified: bool = False
    source_url: Optional[str] = None
    source_url_raw: Optional[str] = None
    source_url_status: str = 'missing'
    source_url_kind: Optional[str] = None
    provenance_complete: bool = False
    issues: list[str] = field(default_factory=list)


@dataclass
class RegistryResolution:
    """Result of matching all ingested workbooks against the registry."""
    sources: dict[str, SourceRecord]
    issues: list[dict[str, Any]]
    entries: list[RegistryEntry]

    @property
    def blocking(self) -> list[dict[str, Any]]:
        """Issues that prevent any publication, including release candidates."""
        return [i for i in self.issues if i['severity'] == ERROR]

    @property
    def provenance_warnings(self) -> list[dict[str, Any]]:
        """Issues that leave provenance incomplete but allow a release candidate."""
        return [i for i in self.issues if i['severity'] == WARNING]

    @property
    def provenance_complete(self) -> bool:
        return bool(self.sources) and not self.issues_of(ERROR, WARNING) and all(s.provenance_complete for s in self.sources.values())

    def issues_of(self, *severities: str) -> list[dict[str, Any]]:
        return [i for i in self.issues if i['severity'] in severities]

    def as_dict(self) -> dict[str, Any]:
        return {'provenance_complete': self.provenance_complete, 'issues': self.issues, 'sources': [asdict(s) for s in self.sources.values()]}


def _issue(severity: str, code: str, message: str, fund_name: Optional[str] = None, **kw: Any) -> dict[str, Any]:
    return {'severity': severity, 'code': code, 'fund_name': fund_name, 'message': message, **kw}


def sha256_file(path: Path) -> str:
    """Return the SHA-256 of a file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def classify_url(url: Optional[str]) -> tuple[str, Optional[str]]:
    """Return ``(status, kind)`` for a registry URL without contacting it.

    Status is ``recorded`` (well-formed https URL as supplied, not fetched), ``missing``,
    ``placeholder``, ``insecure`` (plain http) or ``invalid``. Kind is ``document`` when the
    path names a file, otherwise ``landing_page``.
    """
    u = (url or '').strip()
    if not u:
        return 'missing', None
    if u.lower() in PLACEHOLDER_URLS or re.fullmatch(r'[<{\[]?\s*(url|link|tbd|todo)\s*[>}\]]?', u, re.I):
        return 'placeholder', None
    parsed = urlparse(u)
    host = (parsed.hostname or '').lower()
    if host in PLACEHOLDER_HOSTS or host.endswith('.example.com'):
        return 'placeholder', None
    if parsed.scheme not in ('http', 'https') or not host or '.' not in host or ' ' in u:
        return 'invalid', None
    kind = 'document' if parsed.path.lower().endswith(DOCUMENT_EXTENSIONS) else 'landing_page'
    if parsed.scheme != 'https':
        return 'insecure', kind
    return URL_RECORDED, kind


def _iso_date(v: str) -> Optional[date]:
    try:
        return date.fromisoformat(v.strip())
    except (ValueError, AttributeError):
        return None


def load_registry(path: Path) -> tuple[list[RegistryEntry], list[dict[str, Any]]]:
    """Read ``sources.csv`` exactly as written; report structural problems instead of fixing them."""
    issues: list[dict[str, Any]] = []
    if not path.exists():
        return [], [_issue(ERROR, 'registry_missing', f'source registry {path} not found')]
    with path.open(newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        missing = [c for c in REGISTRY_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            return [], [_issue(ERROR, 'registry_columns_missing', f'registry lacks columns {missing}')]
        entries = []
        for line, row in enumerate(reader, start=2):
            vals = {c: (row.get(c) or '').strip() for c in REGISTRY_COLUMNS}
            if not any(vals.values()):
                continue
            entries.append(RegistryEntry(line=line, **vals,
                                         verified_sha256=(row.get('verified_sha256') or '').strip().lower(),
                                         verified_by=(row.get('verified_by') or '').strip()))
    for e in entries:
        for c in ('fund_name', 'amc', 'reporting_date', 'filename'):
            if not getattr(e, c):
                issues.append(_issue(ERROR, 'registry_field_missing', f'line {e.line}: {c} is blank', e.fund_name or None, registry_line=e.line))
        if e.reporting_date and _iso_date(e.reporting_date) is None:
            issues.append(_issue(ERROR, 'registry_date_invalid', f'line {e.line}: reporting_date {e.reporting_date!r} is not YYYY-MM-DD', e.fund_name, registry_line=e.line))
    for col, code in (('fund_name', 'duplicate_registry_fund'), ('filename', 'duplicate_registry_file')):
        seen: dict[str, list[int]] = {}
        for e in entries:
            if getattr(e, col):
                seen.setdefault(getattr(e, col).casefold(), []).append(e.line)
        for value, lines in seen.items():
            if len(lines) > 1:
                issues.append(_issue(ERROR, code, f'{col} appears on lines {lines}', next(e.fund_name for e in entries if e.line == lines[0]), registry_lines=lines))
    return entries, issues


def _sheet_values(path: Path, sheet: str) -> Optional[list[tuple]]:
    """Return all cell values of ``sheet`` or None if the file is not a readable workbook with it."""
    if not zipfile.is_zipfile(path):
        return None
    try:
        wb = load_workbook(io.BytesIO(path.read_bytes()), read_only=True, data_only=True)
    except Exception:
        return None
    try:
        if sheet not in wb.sheetnames:
            return None
        rows = [tuple(r) for r in wb[sheet].iter_rows(values_only=True)]
        while rows and not any(v is not None for v in rows[-1]):
            rows.pop()
        return rows
    finally:
        wb.close()


def verify_identity(ingested: Path, registered: Path, sheet: Optional[str]) -> tuple[str, Optional[str]]:
    """Verify that ``ingested`` is the registered download or a sheet derived from it unchanged."""
    reg_sha = sha256_file(registered)
    if reg_sha == sha256_file(ingested):
        return IDENTITY_SHA, reg_sha
    if sheet:
        a, b = _sheet_values(ingested, sheet), _sheet_values(registered, sheet)
        if a is not None and a == b:
            return IDENTITY_SHEET, reg_sha
    return IDENTITY_DIFFERS, reg_sha


def _locate(filename: str, archive_dirs: Sequence[Path]) -> Optional[Path]:
    for d in archive_dirs:
        p = d / filename
        if p.is_file():
            return p
    return None


def resolve_sources(ingested: Sequence[dict[str, Any]], registry_path: Path = REGISTRY_PATH, archive_dirs: Sequence[Path] = ARCHIVE_DIRS,
                    expected_date: str = DATE) -> RegistryResolution:
    """Match ingested workbooks to registry rows and verify their identity.

    ``ingested`` items need ``fund_name``, ``path`` (the ingested workbook) and ``source_sheet``.
    """
    entries, issues = load_registry(registry_path)
    by_fund: dict[str, list[RegistryEntry]] = {}
    for e in entries:
        by_fund.setdefault(e.fund_name, []).append(e)
    sources: dict[str, SourceRecord] = {}
    used: set[int] = set()
    for item in ingested:
        fund, path, sheet = item['fund_name'], Path(item['path']), item.get('source_sheet')
        rec = SourceRecord(fund_name=fund, ingested_file=path.name, ingested_sha256=sha256_file(path), source_sheet=sheet)
        sources[fund] = rec
        matches = by_fund.get(fund, [])
        if not matches:
            issues.append(_issue(ERROR, 'missing_registry_entry', f'no registry row for ingested fund (file {path.name})', fund, ingested_file=path.name))
            rec.issues.append('missing_registry_entry')
            continue
        if len(matches) > 1:
            rec.issues.append('duplicate_registry_fund')
            continue
        e = matches[0]
        used.add(e.line)
        url_status, url_kind = classify_url(e.source_url)
        rec.amc, rec.registry_filename, rec.registry_line = e.amc or None, e.filename or None, e.line
        rec.disclosure_date = e.reporting_date or None
        rec.download_date = e.download_date or None
        rec.source_url_raw = e.source_url or None
        rec.source_url_status, rec.source_url_kind = url_status, url_kind
        rec.source_url = e.source_url if url_status in (URL_RECORDED, 'insecure') else None
        if e.reporting_date != expected_date:
            issues.append(_issue(ERROR, 'disclosure_date_mismatch', f'registry reporting_date {e.reporting_date!r} differs from portfolio date {expected_date}', fund, registry_line=e.line))
            rec.issues.append('disclosure_date_mismatch')
        dl = _iso_date(e.download_date)
        if not e.download_date:
            issues.append(_issue(WARNING, 'download_date_missing', 'registry has no download_date', fund, registry_line=e.line))
            rec.issues.append('download_date_missing')
        elif dl is None:
            issues.append(_issue(ERROR, 'download_date_invalid', f'download_date {e.download_date!r} is not YYYY-MM-DD', fund, registry_line=e.line))
            rec.issues.append('download_date_invalid')
        elif _iso_date(expected_date) and dl < _iso_date(expected_date):
            issues.append(_issue(ERROR, 'download_before_disclosure', f'download_date {e.download_date} precedes portfolio date {expected_date}', fund, registry_line=e.line))
            rec.issues.append('download_before_disclosure')
        if url_status != URL_RECORDED:
            issues.append(_issue(WARNING, f'source_url_{url_status}', f'source URL is {url_status} ({e.source_url!r}); provenance unverified', fund, registry_line=e.line))
            rec.issues.append(f'source_url_{url_status}')
        registered = _locate(e.filename, archive_dirs) if e.filename else None
        if registered is None:
            rec.source_identity = IDENTITY_FILE_MISSING
            issues.append(_issue(WARNING, 'registered_file_missing', f'registered file {e.filename!r} not found in {[str(d) for d in archive_dirs]}; identity unverified', fund, registry_line=e.line))
            rec.issues.append('registered_file_missing')
        else:
            rec.registered_file_path = registered.as_posix()
            rec.source_identity, rec.registered_file_sha256 = verify_identity(path, registered, sheet)
            rec.identity_verified = rec.source_identity in VERIFIED_IDENTITIES
            if not rec.identity_verified:
                issues.append(_issue(ERROR, 'source_identity_conflict', f'ingested {path.name} is neither identical to nor a verbatim sheet of registered {e.filename}', fund, registry_line=e.line))
                rec.issues.append('source_identity_conflict')
        # Local agreement alone cannot establish where the download came from.
        if e.verified_sha256 and e.verified_sha256 != rec.registered_file_sha256:
            issues.append(_issue(ERROR, 'archive_digest_mismatch', 'Cannot match reviewed SHA-256 to archive', fund))
            rec.issues.append('archive_digest_mismatch')
        elif e.verified_sha256 and e.verified_by:
            rec.verified_by = e.verified_by
        elif not rec.issues:
            issues.append(_issue(WARNING, 'origin_unverified', 'Missing reviewed archive SHA-256 or reviewer', fund))
            rec.issues.append('origin_unverified')
        rec.provenance_complete = rec.identity_verified and url_status == URL_RECORDED and not rec.issues
    for e in entries:
        if e.line not in used and e.fund_name not in sources:
            issues.append(_issue(WARNING, 'registry_entry_unused', f'registry line {e.line} ({e.filename}) matches no ingested workbook', e.fund_name, registry_line=e.line))
    return RegistryResolution(sources, issues, entries)


SOURCE_COLUMNS = ('amc', 'disclosure_date', 'download_date', 'registry_filename', 'source_identity', 'source_url', 'source_url_status')


def annotate(holdings: Sequence[dict[str, Any]], resolution: RegistryResolution) -> list[dict[str, Any]]:
    """Return copies of ``holdings`` with source registry columns added (None where unavailable)."""
    out = []
    for h in holdings:
        rec = resolution.sources.get(h['fund_name'])
        out.append({**h, **{c: (getattr(rec, c) if rec else None) for c in SOURCE_COLUMNS}})
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Print the registry resolution for the current ingestion (``python -m src.source_registry``)."""
    from src.ai_schema_detector import AISettings
    from src.pipeline import run_ingestion
    p = argparse.ArgumentParser(description='Check data/raw/sources.csv against the ingested workbooks.')
    p.add_argument('--raw', type=Path, default=Path('data/raw'))
    p.add_argument('--sources', type=Path, default=REGISTRY_PATH)
    p.add_argument('--archive', type=Path, action='append', default=None, help='folder holding registered downloads (repeatable; default data/raw/holdings and data/raw)')
    p.add_argument('--json', action='store_true', help='print the full resolution as JSON')
    args = p.parse_args(argv)
    run = run_ingestion(args.raw, AISettings(enabled=False))
    ingested = [{'fund_name': r['fund_name'], 'path': args.raw / r['source_file'], 'source_sheet': r['source_sheet']} for r in run.reports]
    res = resolve_sources(ingested, args.sources, args.archive or ARCHIVE_DIRS)
    if args.json:
        print(json.dumps(res.as_dict(), indent=2))
    else:
        for s in res.sources.values():
            print(f'{s.fund_name:34} {s.source_identity:22} url={s.source_url_status:11} complete={s.provenance_complete}')
        for i in res.issues:
            print(f"{i['severity']:7} {i['code']}: {i['fund_name']}: {i['message']}")
        print(f'Provenance complete: {res.provenance_complete}')
    return 1 if res.blocking else 0


if __name__ == '__main__':
    raise SystemExit(main())
