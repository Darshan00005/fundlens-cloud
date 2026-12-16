"""Prepare an offline evidence bundle. No writes to the holdings release."""
import csv
import hashlib
import json
from io import BytesIO, StringIO
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

from src.schema_detector import FUNDS
from src.source_registry import verify_identity

BASE = Path("data/external")
OUT = BASE / "derived"
def scheme_mapping():
    PLANS = pd.read_csv(Path(__file__).resolve().parents[1] / "config/direct_growth.csv", dtype=str)
    CODES = dict(zip(PLANS.code, PLANS.fund, strict=True))
    return PLANS, CODES


REFERENCE = "Axis Nifty 500 Index Fund"
MONTHS = [f"nav{d:%Y%m}" for d in pd.date_range("2025-11-01", "2026-10-01", freq="MS")] + ["nov"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, sha):
    data = path.read_bytes()
    if digest(data) != sha:
        raise ValueError(f"Changed file {path.name}")
    return data


def history(data, ids):
    _, CODES = scheme_mapping()
    rows = []
    for line in data.decode("utf8", "replace").splitlines():
        code = line.partition(";")[0]
        if code in ids:
            _, _, _, _, isin, _, value, date = line.split(";")
            if isin != ids[code]:
                raise ValueError(f"ISIN mismatch for {code}")
            rows.append((date, REFERENCE if code == "152731" else CODES[code], float(value)))
    df = pd.DataFrame(rows, columns=["date", "fund", "nav"])
    df.date = pd.to_datetime(df.date, format="%d-%b-%Y")
    if not np.isfinite(df.nav).all() or (df.nav <= 0).any():
        raise ValueError("Invalid NAV")
    return df.pivot(index="date", columns="fund", values="nav").sort_index()


def prepare():
    PLANS, CODES = scheme_mapping()
    evidence = {}

    def path(key):
        folder = BASE / key
        info = json.loads((folder / "requests.jsonl").read_text().splitlines()[-1])
        evidence[key] = info
        p = folder / info["sha256"]
        checked(p, info["sha256"])
        return p

    ids = {}
    for line in path("nav").read_text(encoding="utf8", errors="replace").splitlines():
        code = line.partition(";")[0]
        if code in CODES:
            ids[code] = line.split(";")[1]
    if ids != dict(zip(PLANS.code, PLANS["isin"], strict=True)):
        raise ValueError("AMFI code/ISIN does not match reviewed plan")
    master = []
    for row in csv.reader(StringIO(path("schemes").read_text(encoding="utf8", errors="replace"))):
        if len(row) < 2 or row[1] not in CODES:
            continue
        code = row[1]
        name = row[5].lower()
        if not ("direct" in name and "growth" in name and ids[code] in row[-1]):
            raise ValueError(code)
        master.append((CODES[code], code, ids[code], row[5], row[-3]))
    schemes = pd.DataFrame(master, columns=["fund", "code", "isin", "plan", "scheme_launch"])
    if len(master) != 10 or set(schemes.fund) != set(FUNDS):
        raise ValueError("Incomplete scheme master")
    schemes = schemes.merge(PLANS, on=["fund","code","isin"],validate="one_to_one")
    starts = {}
    for folder in [BASE / ("start"+k) for k in ("Jan-2013","May-2013","Feb-2014","Jul-2025")]:
        frame = history(path(folder.name).read_bytes(), ids)
        for fund in frame:
            starts.setdefault(fund, []).append(frame[fund].first_valid_index())
    schemes["first_observed_early_nav"] = schemes.fund.map({k:min(v) for k,v in starts.items()})
    if schemes.first_observed_early_nav.isna().any() or (schemes.first_observed_early_nav < pd.to_datetime(schemes.amc_date)).any():
        raise ValueError("Review inception evidence")
    ids["152731"] = "INF846K019W9"
    frames = []
    for key in MONTHS:
        frame = history(path(key).read_bytes(), ids)
        if set(frame) != set(FUNDS) | {REFERENCE} or not (frame.index.strftime("%Y%m") == ("202611" if key == "nov" else key[3:])).all():
            raise ValueError(key)
        frames.append(frame)
    nav = pd.concat(frames, verify_integrity=True).sort_index()
    proxy = nav.pop(REFERENCE).dropna().to_frame()
    nav = nav.dropna(how="all")
    book = load_workbook(BytesIO(path("caplist").read_bytes()), read_only=True, data_only=True)
    rows = iter(book["FINAL"].values)
    if "30 June 2026" not in next(rows)[0] or next(rows)[2] != "ISIN":
        raise ValueError("Unexpected classification period")
    caps = pd.DataFrame([(r[2], r[-1]) for r in rows], columns=["isin", "cap"])
    if caps["isin"].duplicated().any() or not caps.cap.isin(["Large Cap","Mid Cap","Small Cap"]).all():
        raise ValueError("Invalid classifications")
    for key, pattern, sheet in [("quantfile","quant*",""),("ppfas","PPFAS*","PPFCF"),("nippon","Nippon*","SC")]:
        archive = next(Path("data/raw/holdings").glob(pattern))
        identity, _ = verify_identity(archive, path(key), sheet)
        if identity not in {"sha256_match","sheet_content_match"}:
            raise ValueError(f"Changed official evidence for {key}")
        evidence[key]["comparison"] = identity
        print(key, identity)
    OUT.mkdir(exist_ok=True)
    outputs = {}
    for name, table in [("nav",nav), ("proxy", proxy), ("caps",caps), ("schemes",schemes)]:
        p = OUT / (name + ".parquet")
        table.to_parquet(p)
        outputs[name] = digest(p.read_bytes())
    (OUT / "sources.json").write_text(json.dumps(dict(inputs=evidence, outputs=outputs), indent=2))
    print(schemes.to_string(index=False))
    print(nav.shape, nav.index.min(), nav.index.max(), len(nav.dropna()), len(caps))


def load_market():
    info = json.loads((OUT / "sources.json").read_text())
    if set(info["outputs"]) != {"nav","schemes","proxy","caps"}:
        raise ValueError("Incomplete output manifest")
    frames = {k: pd.read_parquet(BytesIO(checked(OUT / (k+".parquet"), v))) for k,v in info["outputs"].items()}
    return frames, info["inputs"]


if __name__ == "__main__":
    prepare()
