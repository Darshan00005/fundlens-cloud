"""Teaching inputs adapted from tests/test_overlap.py, independent of research data."""
import pandas as pd


def examples():
    rows = [
        ("Example A", "X", 60), ("Example A", None, 40),
        ("Example B", "X", 60), ("Example B", "Z", 40),
        ("Example C", "X", 100), ("Example D", "Y", 100),
    ]
    h = pd.DataFrame(rows, columns=["fund_name", "isin", "calculated_weight_pct"])
    # Short keys stand in for validated identifiers only inside the exercise.
    h["isin_valid"] = h["isin"].notna()
    h["security_name"] = ("Stock " + h["isin"]).fillna("Cash")
    h["asset_class"] = h.isin_valid.map({True: "equity", False: "cash"})
    h["asset_subclass"] = h.asset_class
    h["industry"] = h["isin"].map({"X": "Group 1", "Y": "Group 2", "Z": "Group 2"})
    h["geography"] = h["isin"].map({"X": "domestic", "Y": "domestic", "Z": "overseas"}).fillna("Cash")
    h["portfolio_date"] = "Exercise"
    return h


def exercise(funds, growth, shock):
    """A single hypothetical path shared by all baskets, with a midyear step."""
    dates = pd.bdate_range("2001-01-01", "2001-12-31")
    steps = pd.Series(range(len(dates)), index=dates)
    path = (1 + growth / 100) ** (steps / steps.iloc[-1])
    path.iloc[len(path)//2:] *= 1 + shock / 100
    return pd.DataFrame({fund: path for fund in funds})
