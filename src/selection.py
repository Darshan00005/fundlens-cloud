"""Historical screening of fixed initial allocations. All rates below are percentages."""
from itertools import combinations

import numpy as np
import pandas as pd

from src.exposure import overlap, portfolio
from src.performance import validate


FACTORS = ("Risk-adjusted", "Downside", "Diversification", "Consistency", "Excess return")
PROFILES = {
    "Balanced": (30, 20, 20, 15, 15),
    "Lower risk": (20, 35, 20, 10, 5),
    "Higher risk": (25, 10, 15, 15, 25),
}
MATCHED = {"Identical archived bytes", "Worksheet values only"}


def allocation_grid(funds):
    """Every positive 10-point allocation for each unordered pair and trio."""
    rows = []
    for size in (2, 3):
        for group in combinations(funds, size):
            for cuts in combinations(range(1, 10), size - 1):
                weights = np.diff((0, *cuts, 10)) * 10
                rows.append(dict(zip(group, weights)))
    return pd.DataFrame(rows, columns=funds).fillna(0).astype(int)


def _metrics(weights, prices, benchmark, stocks, sectors, overlaps):
    # A unit of initial capital buys weight / initial NAV units of each fund.
    wealth = weights @ prices
    changes = wealth[:, 1:] / wealth[:, :-1] - 1
    mean = changes.mean(axis=1)
    vol = changes.std(axis=1, ddof=1)
    downside = np.sqrt(np.mean(np.minimum(changes, 0) ** 2, axis=1))
    drawdown = (wealth / np.maximum.accumulate(wealth, axis=1) - 1).min(axis=1)
    wins = (wealth[:, 63:] / wealth[:, :-63] - benchmark[63:] / benchmark[:-63]) > 1e-12
    equity = weights @ stocks
    industry = weights @ sectors.to_numpy()
    max_pair = np.zeros(len(weights))
    for i, j in combinations(range(weights.shape[1]), 2):
        both = (weights[:, i] > 0) & (weights[:, j] > 0)
        max_pair[both] = np.maximum(max_pair[both], overlaps[i, j])
    with np.errstate(divide="ignore", invalid="ignore"):
        return pd.DataFrame({
            "Return": 100 * (wealth[:, -1] - 1),
            "Excess pp": 100 * (wealth[:, -1] - benchmark[-1]),
            "Volatility": 100 * vol * np.sqrt(252),
            "Drawdown": 100 * drawdown,
            "Sharpe": mean * np.sqrt(252) / np.where(vol > 1e-12, vol, np.nan),
            "Sortino": mean * np.sqrt(252) / np.where(downside > 1e-12, downside, np.nan),
            "Win rate": 100 * wins.mean(axis=1),
            "Overlap": max_pair,
            "Sector": sectors.columns.to_numpy()[industry.argmax(axis=1)],
            "Sector weight": industry.max(axis=1),
            "Top ten": np.sort(equity, axis=1)[:, -10:].sum(axis=1),
            "HHI": ((equity / equity.sum(axis=1, keepdims=True)) ** 2).sum(axis=1),
        })


def evaluate(holdings, nav, reference, evidence):
    funds = sorted(holdings.fund_name.unique())
    dates = nav[funds].dropna()
    validate(dates)
    if len(dates) <= 63:
        raise ValueError("At least 64 common NAV dates are needed for the rolling comparison.")
    ref = reference.reindex(dates.index)
    if ref.isna().any():
        raise ValueError("Index fund NAV is missing on a common date. Screening is unavailable.")
    validate(ref)
    index = (ref / ref.iloc[0]).to_numpy()
    x = portfolio(holdings, dict.fromkeys(funds, 1))
    pairs, _ = overlap(x, normalized=True)
    _, stocks = overlap(x)
    sectors = (x[x.eligible].groupby(["fund_name", "sector"]).calculated_weight_pct.sum()
               .unstack(fill_value=0).reindex(funds, fill_value=0))
    if sectors.empty:
        raise ValueError("No eligible equity for the industry comparison.")
    grid = allocation_grid(funds)
    weights = np.vstack([grid.to_numpy() / 100, np.full(len(funds), 1 / len(funds))])
    args = ((dates / dates.iloc[0]).to_numpy().T, index, stocks[funds].to_numpy().T,
            sectors, pairs.loc[funds, funds].to_numpy())
    # Bound intermediate holdings and daily-return arrays on Community Cloud.
    metrics = pd.concat([_metrics(batch, *args) for batch in np.array_split(weights, 10)],
                        ignore_index=True)
    baseline = metrics.iloc[-1].copy()
    results = metrics.iloc[:-1].copy()
    if any(evidence.get(f) not in MATCHED | {"Pending"} for f in funds):
        raise ValueError("Missing or unknown disclosure evidence. Check the archive log.")
    pending = [f for f in funds if evidence[f] == "Pending"]
    results["Pending"] = grid[pending].sum(axis=1) > 0
    results["Funds"] = [tuple(k for k, w in zip(funds, row) if w)
                        for row in grid.itertuples(index=False, name=None)]
    results["Weights"] = [tuple(w for w in row if w)
                          for row in grid.itertuples(index=False, name=None)]
    return results, baseline, ref, pending


def screen(results, size, profile, overlap_limit, sector_limit, *, matched_only=False):
    """Rank a fixed peer set before applying user limits. Keep one mix per group."""
    if size not in (2, 3, None) or not all(0 <= v <= 100 for v in (overlap_limit, sector_limit)):
        raise ValueError("Invalid screen limits")
    ranked = results.copy()
    excluded = ranked.Pending & matched_only
    valid = ~excluded & np.isfinite(ranked.select_dtypes("number")).all(axis=1)
    peers = ranked.loc[valid]

    def percentile(field, lower=False):
        ranks = peers[field].round(10).rank(ascending=not lower)
        return 100 * (ranks - 1) / max(len(ranks) - 1, 1)

    ranked["Risk-adjusted"] = (percentile("Sharpe") + percentile("Sortino")) / 2
    ranked["Downside"] = (percentile("Drawdown") + percentile("Volatility", True)) / 2
    ranked["Diversification"] = sum(percentile(k, True) for k in ("Overlap", "Sector weight", "HHI")) / 3
    ranked["Consistency"] = percentile("Win rate")
    ranked["Excess return"] = percentile("Excess pp")
    weights = np.array(PROFILES[profile])
    ranked["Score"] = ranked[list(FACTORS)].to_numpy() @ weights / weights.sum()
    if size:
        ranked = ranked[ranked.Funds.str.len() == size].copy()
    ranked["Reason"] = np.select(
        [excluded.loc[ranked.index], ranked.Score.isna(), ranked.Overlap > overlap_limit + 1e-10,
         ranked["Sector weight"] > sector_limit + 1e-10],
        ["Archive pending", "Insufficient metrics", "Overlap above limit", "Sector above limit"],
        default="Passed")
    ranked = ranked.sort_values(["Score", "Volatility", "Funds", "Weights"],
                                ascending=[False, True, True, True])
    passed = ranked[ranked.Reason == "Passed"]
    return passed.drop_duplicates("Funds").head(3), ranked


def explain(row):
    factors = row[list(FACTORS)].astype(float)
    return (f"Strongest factor: {factors.idxmax()} ({factors.max():.1f}/100). "
            f"Weakest factor: {factors.idxmin()} ({factors.min():.1f}/100). "
            f"Maximum pair overlap was {row.Overlap:.2f}%. "
            f"The largest eligible industry was {row.Sector} at {row['Sector weight']:.2f}% of NAV."
            + (" This group includes supplied data awaiting independent archive comparison." if row.Pending else ""))
