"""Signed NAV exposure and long-equity overlap. All weights in percentage points."""
import json
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

from src.market import checked
from src.schema_detector import DATE, FUNDS


def snapshot(root=Path(".audit/rc")):
    m = json.loads((root / "dataset_manifest.json").read_text())
    v = m["validation"]
    if (m["portfolio_date"] != DATE or m["release_type"] != "release_candidate"
            or v["errors"] or not v["warnings_acknowledged"] or v["warnings"] != 8
            or v["overall_status"] != "PASS_WITH_WARNINGS"
            or v["reconciliation"] != dict.fromkeys(FUNDS, "PASS")):
        raise ValueError("Expected the reviewed November candidate")
    files = {name: checked(root/name, m["outputs"][name]["sha256"])
             for name in ("holdings.parquet","fund_summary.parquet","holdings.csv","fund_summary.csv")}
    h = pd.read_parquet(BytesIO(files["holdings.parquet"]))
    if (len(h) != m["row_count"] or len(h) != 951 or set(h.fund_name) != set(FUNDS)
            or set(h.portfolio_date) != {DATE} or h.duplicated(["source_sha256","source_sheet","source_row"]).any()):
        raise ValueError("Unexpected holdings")
    return h, m


def allocations(amounts, funds):
    a = pd.Series(amounts, dtype=float)
    if not a.index.is_unique or not a.index.isin(funds).all() or not np.isfinite(a).all() or (a < 0).any() or not 0 < a.sum() < np.inf:
        raise ValueError("Use known funds and nonnegative finite amounts with a positive total")
    return a[a > 0]


def portfolio(h, amounts, caps=None):
    a = allocations(amounts, h.fund_name.unique())
    x = h[h.fund_name.isin(a.index)].copy()
    if x.portfolio_date.isna().any() or x.portfolio_date.nunique() != 1:
        raise ValueError("Mixed or missing snapshot dates")
    w = x.calculated_weight_pct.astype(float)
    if not np.isfinite(w).all():
        raise ValueError("Missing or nonfinite NAV weight")
    x["inr"] = x.fund_name.map(a) * w / 100
    x["pct"] = x.inr / a.sum() * 100
    x["calculated_weight_pct"] = w
    subtype = x.get("asset_subclass", x.asset_class).fillna("unknown")
    equity = x.asset_class.eq("equity").fillna(False) & ~subtype.eq("derivative")
    identified = x.isin_valid.eq(True).fillna(False) & x["isin"].astype("string").str.strip().ne("").fillna(False)
    x["eligible"] = equity & identified & (w > 0)
    reason = subtype.where(~equity, "Nonpositive equity")
    x["excluded_reason"] = reason.mask(equity & ~identified, "Missing or invalid ISIN").mask(x.eligible)
    x["sector"] = x.industry.replace("", pd.NA).fillna("Unclassified").where(x.eligible, "Outside equity scope")
    x["cap"] = "Outside domestic equity"
    domestic = x.eligible & x.geography.eq("domestic")
    if caps is not None and set(x.portfolio_date) != {DATE}:
        raise ValueError("Classification date mismatch")
    if caps is not None and not caps["isin"].is_unique:
        raise ValueError("Duplicate cap labels")
    mapping = {} if caps is None else caps.set_index("isin").cap
    x.loc[domestic,"cap"] = x.loc[domestic,"isin"].map(mapping).astype("string").fillna("Unclassified")
    return x


def breakdown(x, column):
    return x.groupby(column, dropna=False)[["pct","inr"]].sum().sort_values("pct", ascending=False)


def stocks(x):
    y = x[x.eligible]
    return breakdown(y, "isin").join(y.groupby("isin").security_name.first())


def concentration(s):
    total = s.pct.sum()
    return {"Equity NAV %": total, "Top ten NAV %": s.pct.nlargest(10).sum(),
            "Equity HHI": float(((s.pct / total)**2).sum()) if total else None}


def coverage(x):
    """Signed NAV components. Excluded longs and liabilities can offset each other."""
    groups = x.assign(
        eligible_nav=x.calculated_weight_pct.where(x.eligible, 0.),
        excluded_nav=x.calculated_weight_pct.where(~x.eligible, 0.),
    ).groupby("fund_name")
    totals = groups[["eligible_nav", "excluded_nav"]].sum()
    totals["residual"] = 100 - totals.eligible_nav - totals.excluded_nav
    return totals.rename(columns={"eligible_nav":"Eligible equity %", "excluded_nav":"Excluded net %",
                                  "residual":"Reconciliation gap (pp)"})


def overlap(x, *, normalized=False):
    """Return paired minima and per-ISIN weights. Keep the original NAV API default."""
    if not np.isfinite(x.calculated_weight_pct.astype(float)).all():
        raise ValueError("Missing or nonfinite NAV weight")
    funds = sorted(x.fund_name.unique())
    y = x[x.eligible]
    w = y.groupby(["isin","fund_name"]).calculated_weight_pct.sum().unstack(fill_value=0).reindex(columns=funds, fill_value=0).astype(float)
    if normalized:
        totals = w.sum()
        w = w.div(totals.where(totals > 0), axis="columns") * 100
    z = w.to_numpy()
    matrix = np.minimum(z[:,:,None], z[:,None,:]).sum(axis=0)
    if normalized:
        valid = totals.to_numpy() > 0
        # An empty reduction returns zero even for a completely empty equity universe.
        matrix[~(valid[:, None] & valid[None, :])] = np.nan
        if np.any(matrix > 100 + 1e-10) or np.any(matrix < 0):
            raise ArithmeticError("Invalid normalized overlap")
        # Resolve floating-point summation noise only at the normalized endpoint.
        matrix[np.isclose(matrix, 100, rtol=0, atol=1e-10)] = 100.
    return pd.DataFrame(matrix,index=funds,columns=funds), w


def common(w, left, right):
    p = w[[left, right]].copy() if left != right else w[[left]].copy()
    p["shared_pct"] = p.min(axis=1, skipna=False)
    return p[p.shared_pct > 0].sort_values("shared_pct", ascending=False)


def pair_contributions(nav, normalized, left, right):
    """One row per common ISIN with both denominators in percentage points."""
    raw = common(nav, left, right)
    scaled = common(normalized, left, right)
    if not raw.index.sort_values().equals(scaled.index.sort_values()):
        raise ValueError("Inconsistent equity universes")
    return pd.DataFrame({
        "NAV contribution (pp)": raw.shared_pct,
        "Equity contribution (pp)": scaled.shared_pct,
        "A NAV %": raw[left], "B NAV %": raw[right],
        "A equity %": scaled[left], "B equity %": scaled[right],
    }).sort_values("Equity contribution (pp)", ascending=False)


def stress(x, field, target, shock):
    if not np.isfinite(shock) or shock < -100 or target not in x[field].values:
        raise ValueError("Invalid shock or group")
    return float(x.loc[x[field] == target, "inr"].sum() * shock / 100)
