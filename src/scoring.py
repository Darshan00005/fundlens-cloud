"""Shared allocation ranking and display weights for Fund Selection."""
import numpy as np

FACTORS = ("Risk-adjusted", "Downside", "Diversification", "Consistency", "Excess return")
PROFILES = {
    "Balanced": (30, 20, 20, 15, 15),
    "Lower risk": (20, 35, 20, 10, 5),
    "Higher risk": (25, 10, 15, 15, 25),
}


def weight_label(profile):
    weights = PROFILES[profile]
    return " · ".join(f"{label} {round(100 * weight / sum(weights), 2):g}%"
                        for label, weight in zip(FACTORS, weights))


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
