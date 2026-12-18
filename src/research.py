"""Shared dashboard labels and escaped HTML report."""
from html import escape

HEADERS = {
    "pct": "Percentage (%)", "inr": "Amount (₹)", "INR": "Amount (₹)",
    "allocation %": "Allocation (%)", "isin": "ISIN", "security_name": "Security Name",
    "asset_subclass": "Asset Subclass", "asset_class": "Asset Class",
    "fund_name": "Fund Name", "sector": "Sector", "cap": "Market Cap",
    "geography": "Geography", "excluded_reason": "Exclusion Reason",
    "signed_nav_pct": "Signed NAV (%)", "reported_market_value": "Reported Market Value",
    "weight_pct": "Reported Weight (%)", "calculated_weight_pct": "Calculated Weight (%)",
    "shock_pct": "Shock (%)", "change_INR": "Change (₹)",
}
CATEGORIES = {
    "equity": "Equity", "repo_or_margin": "Repo or Margin", "foreign_equity": "Foreign Equity",
    "reit": "REIT", "fund_units": "Fund Units", "debt_security": "Debt Security",
    "arbitrage": "Arbitrage", "derivative": "Derivative", "net_current_assets": "Net Current Assets",
    "cash": "Cash", "other": "Other", "debt": "Debt",
    "domestic": "Domestic", "overseas": "Overseas", "unknown": "Unknown",
}


def display_frame(df):
    """Relabel known categories only, preserving security and fund identifiers."""
    shown = df.rename(columns=HEADERS)
    for level in df.index.names:
        if level in ("asset_class", "asset_subclass", "excluded_reason", "geography"):
            shown = shown.rename(index=CATEGORIES, level=level)
    shown.index = shown.index.set_names([HEADERS.get(name, name) for name in df.index.names])
    return shown


def report(tables, notes, heading="Research candidate"):
    html = ['<!doctype html><meta charset="utf-8"><title>FundLens research</title>',
            '<style>body{font:15px system-ui;color:#143241;margin:4%}table{border-collapse:collapse}th,td{padding:6px;border-bottom:1px solid #ccc}h2{color:#067669}</style>',
            f'<h1>FundLens / {escape(heading)}</h1>',f'<p>{escape(notes)}</p>']
    for label,t in tables.items():
        html += [f'<h2>{escape(label)}</h2>',display_frame(t).to_html(escape=True,float_format=lambda v:f"{v:,.5f}")]
    return "".join(html).encode("utf8")
