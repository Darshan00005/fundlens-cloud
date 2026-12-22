"""Historical simulations on actual synchronized levels. Returns expressed as fractions."""
import numpy as np
import pandas as pd

from src.exposure import allocations


def validate(p):
    if (not isinstance(p.index, pd.DatetimeIndex) or p.index.hasnans or len(p)<2
            or not p.index.is_monotonic_increasing or not p.index.is_unique
            or not np.isfinite(p.to_numpy(dtype=float)).all() or (p.to_numpy()<=0).any()):
        raise ValueError("Need two or more ordered, distinct dates with positive finite levels")


def xirr(flows):
    """Conventional investments only. Solve on log(1+r) with final date as numeraire."""
    f = flows.groupby(level=0).sum(min_count=1).sort_index()
    if (len(f)<2 or f.index.hasnans or not np.isfinite(flows).all() or f.iloc[-1]<=0
            or (f.iloc[:-1]>0).any() or f.iloc[0]>=0):
        raise ValueError("Expected deposits then one positive final redemption")
    t = (f.index[-1] - f.index[:-1]).days.to_numpy()/365
    lo, hi = -35., 100.
    def residual(z):
        return (-f.iloc[:-1].to_numpy() * np.exp(np.clip(t*z,-650,650))).sum() - f.iloc[-1]
    if residual(lo)>0 or residual(hi)<0:
        return None
    for _ in range(110):
        mid = (lo+hi)/2
        if residual(mid)>0:
            hi = mid
        else:
            lo = mid
    return float(np.expm1(mid))


def simulate(nav, amounts, monthly=False):
    a = allocations(amounts, nav.columns)
    prices = nav[a.index].dropna()
    validate(prices)
    if monthly and len(pd.period_range(prices.index[0],prices.index[-1],freq="M")) != prices.index.to_period("M").nunique():
        raise ValueError("A month has no common NAV")
    buy = pd.Series(~prices.index.to_period("M").duplicated(),index=prices.index)
    if not monthly:
        buy.iloc[1:] = False
    units = (a / prices).mul(buy,axis=0).cumsum()
    value = (prices*units).sum(axis=1)
    deposit = buy.astype(float)*a.sum()
    # Close-of-day deposits earn returns starting next session.
    wealth = ((value-deposit)/value.shift()).fillna(1).cumprod()
    flows = -deposit[buy].copy()
    flows.loc[value.index[-1]] = flows.get(value.index[-1],0.)+value.iloc[-1]
    metrics = {"Invested INR":deposit.sum(),"Final INR":value.iloc[-1],
               "Absolute return":value.iloc[-1]/deposit.sum()-1,"XIRR":xirr(flows)}
    return pd.DataFrame(dict(value=value, invested=deposit.cumsum(), wealth=wealth)), metrics


def rolling(levels, sessions=63):
    validate(levels)
    if sessions<1:
        raise ValueError("Positive window required")
    return levels.pct_change(sessions,fill_method=None).dropna()


def benchmark_comparison(wealth, reference, annual_rf=0.):
    """Compare time-weighted portfolio wealth and benchmark NAV on identical dates."""
    if not wealth.index.equals(reference.index):
        raise ValueError("Benchmark must have identical observation dates")
    levels = pd.DataFrame({"Portfolio": wealth, "Index fund": reference})
    validate(levels)
    growth = levels.div(levels.iloc[0])
    drawdowns = levels / levels.cummax() - 1
    summary = pd.DataFrame({
        name: {"Period return": series.iloc[-1] / series.iloc[0] - 1,
               **risk(series, annual_rf)}
        for name, series in levels.items()
    }, dtype=float)
    return growth, drawdowns, summary


def risk(levels, annual_rf=0., benchmark=None):
    validate(levels)
    if (levels.index[-1]-levels.index[0]).days < 1:
        raise ValueError("Require at least one elapsed day")
    if not np.isfinite(annual_rf) or annual_rf<=-1:
        raise ValueError("Invalid risk-free rate")
    r = levels.pct_change().iloc[1:]
    excess = r - np.expm1(np.log1p(annual_rf)/252)
    downside = np.sqrt((excess.clip(upper=0)**2).mean())
    vol = r.std()
    def ratio(d):
        return float(excess.mean()*np.sqrt(252)/d) if d>1e-12 else None
    out = {"CAGR (time weighted)":(levels.iloc[-1]/levels.iloc[0])**(365/(levels.index[-1]-levels.index[0]).days)-1,
           "Volatility":vol*np.sqrt(252) if len(r)>1 else None,
           "Max drawdown":(levels/levels.cummax()-1).min(),
           "Sharpe":ratio(vol),"Sortino":ratio(downside)}
    if benchmark is not None:
        validate(benchmark)
        if not levels.index.equals(benchmark.index):
            raise ValueError("Benchmark must have identical observation dates")
        b = benchmark.pct_change().iloc[1:]
        beta = r.cov(b)/b.var() if len(b)>1 and b.var()>1e-20 else None
        out.update({"Beta":beta, "Jensen alpha":None if beta is None else
                    252*(excess.mean()-beta*(b.mean()-np.expm1(np.log1p(annual_rf)/252))),
                    "Tracking error":(r-b).std()*np.sqrt(252) if len(r)>1 else None,
                    "Excess return":levels.iloc[-1]/levels.iloc[0]-benchmark.iloc[-1]/benchmark.iloc[0]})
    return out
