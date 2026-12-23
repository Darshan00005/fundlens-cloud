"""Run with streamlit run app.py from the repository root."""
import json
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.exposure import (breakdown, coverage, pair_contributions, concentration, overlap, portfolio,
                          snapshot, stocks, stress)
from src.market import load_market, REFERENCE
from src.performance import benchmark_comparison, risk, rolling, simulate
from src.research import HEADERS, display_frame, report
from src.copilot import panel
from src.selection import FACTORS, PROFILES, evaluate, explain, screen

st.set_page_config(page_title="FundLens | Portfolio research", layout="wide")
st.markdown("""<style>
.block-container{padding-top:2.7rem;max-width:1470px}
[data-testid="stMetric"]{border-top:1px solid var(--st-border-color,#d6d6d1);padding:15px 0;container-type:inline-size}
[data-testid="stMetricValue"]>div{font-size:clamp(.875rem,17cqi,2.25rem);white-space:normal!important;overflow-wrap:anywhere}
[data-testid="stCaptionContainer"]{opacity:1;color:#596675}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{color:#CBD9E7}
h1,h2,h3{letter-spacing:-.035em}
</style>""",unsafe_allow_html=True)
sandbox = globals().get("DEMO_ONLY", False)
nav_only = globals().get("AMFI_ONLY")
if nav_only:
    market, records = nav_only
    manifest = {"sources": records}
    benchmark = {"periods": {}}
elif sandbox:
    from src.demo import examples, exercise
    h = examples()
    market = {}
    manifest = {"sources": [
        {"Input": "Example baskets", "Origin": "Overlap test cases. X, Y and Z are placeholders, not ISINs."},
        {"Input": "Group, geography and size", "Origin": "Illustrative categories only. No AMC or AMFI classifications."},
        {"Input": "Performance", "Origin": "User assumptions on a model calendar. No historical NAV or index data."},
    ]}
else:
    try:
        h, manifest = snapshot()
    except (OSError,ValueError,KeyError):
        st.error("November candidate missing or failed integrity checks. Follow README to rebuild it.")
        st.stop()
    try:
        market, sources = load_market()
    except FileNotFoundError:
        market, sources = {}, {}
        st.warning("External data bundle unavailable. NAV analysis disabled and domestic size unclassified.")
    except (ValueError,KeyError):
        st.error("Market integrity check failed. Rebuild with python -m src.market.")
        st.stop()
    evidence = pd.DataFrame(json.loads(Path("config/archive_checks.json").read_text()))
    if dict(zip(evidence.fund,evidence.local_sha256)) != {r["fund_name"]:r["registered_file_sha256"] for r in manifest["sources"]}:
        st.error("Archive evidence and candidate do not match.")
        st.stop()
    benchmark_path = Path("config/benchmark.json")
    benchmark = (json.loads(benchmark_path.read_text(encoding="utf-8-sig")) if benchmark_path.is_file()
                 else {"periods":{}, "source":"Index period data excluded from package."})
funds = sorted(market['nav']) if nav_only else sorted(h.fund_name.unique())
pages = ["Overview","Exposures","Overlap","Performance","Scenarios"]
if not sandbox and not nav_only and market:
    pages.append("Fund Selection")
with st.sidebar:
    st.title("FundLens")
    st.caption("RESEARCH WORKSPACE   /   INDIA")
    page = st.radio("Workspace",pages, label_visibility="collapsed")
    st.divider()
    prefix = "nav_amount" if nav_only else "amount"
    if page == "Fund Selection":
        st.subheader("Selection criteria")
        saved = st.session_state.get("screen_settings", (100_000, 5, "Balanced", "Either", 20, 25))
        capital = st.number_input("Investment amount (₹)", 1, 1_000_000_000, saved[0], 1000, key="screen_amount")
        horizon = st.number_input("Investment horizon (years)", 1, 30, saved[1], key="screen_years")
        profile = st.selectbox("Risk preference", list(PROFILES), index=list(PROFILES).index(saved[2]), key="screen_profile")
        sizes = ["Either", "Two", "Three"]
        count = st.radio("Number of funds", sizes, index=sizes.index(saved[3]), horizontal=True, key="screen_count")
        pair_limit = st.slider("Maximum overlap (%)", 0, 100, saved[4], key="screen_overlap")
        industry_limit = st.slider("Maximum sector weight (%)", 0, 100, saved[5], key="screen_sector")
        st.session_state.screen_settings = capital, horizon, profile, count, pair_limit, industry_limit
        st.caption("Screens all ten funds independently of the portfolio builder.")
        # Keep builder entries alive while their widgets are off screen.
        for i in range(len(funds)):
            key = f"{prefix}{i}"
            if key in st.session_state:
                st.session_state[key] = st.session_state[key]
    else:
        st.subheader("Portfolio builder")
        st.caption("Demo starts at INR 10,000 per fund. Set zero to exclude.")
        if st.button("Reset demo"):
            for i in range(len(funds)):
                st.session_state[f"{prefix}{i}"] = 10000
        amounts = {f:st.number_input(f,0,1000000000,10000,1000,key=f"{prefix}{i}") for i,f in enumerate(funds)}


def selection_view():
    st.title("Fund Selection")
    st.caption("Historical research screen · 30 November 2026 holdings · No investment advice")
    try:
        universe, baseline, ref, pending = evaluate(
            h, market["nav"], market["proxy"][REFERENCE], dict(zip(evidence.fund, evidence.evidence)))
    except ValueError as error:
        st.warning(str(error))
        return
    size = {"Either": None, "Two": 2, "Three": 3}[count]
    leaders, ranked = screen(universe, size, profile, pair_limit, industry_limit)
    passed = ranked[ranked.Reason == "Passed"]
    period = f"{ref.index[0]:%d %b %Y} – {ref.index[-1]:%d %b %Y}"
    st.write(f"**{profile}** · ₹{capital:,} lump sum · {period} · {len(ref)} common NAV dates")
    st.caption(f"Rankings use {(ref.index[-1]-ref.index[0]).days/365:.2f} years of history with hindsight. "
               "The horizon checks data coverage only. Scores do not forecast returns.")
    horizon_end = ref.index[0] + pd.DateOffset(years=horizon)
    if horizon_end > ref.index[-1]:
        st.caption(f"No complete {horizon}-year period is available. "
                   "Longer-term performance and suitability remain untested.")
    st.write(f"**{ranked.Funds.nunique()} fund groups** · {len(ranked):,} allocations tested · "
             f"{len(passed):,} passed across {passed.Funds.nunique()} groups")
    with st.expander("How the screen works"):
        st.write("Each fund receives at least 10%, in 10% steps. The score combines historical "
                 "percentile ranks across eligible allocations. Only the best passing mix per group appears.")
        st.write(" · ".join(f"{label} {weight/sum(PROFILES[profile]):.1%}"
                            for label, weight in zip(FACTORS, PROFILES[profile])))
        st.caption("Risk-adjusted uses Sharpe and Sortino at 0% risk-free. Downside uses volatility and "
                   "maximum drawdown. Diversification uses overlap, industry concentration and stock HHI. "
                   "Consistency measures 63-observation wins against the Axis index fund. Costs are unscored "
                   "because comparable expense ratios are unavailable. Scores are relative, not probabilities.")
        st.write("Excluded pending archive comparison: " + ", ".join(pending))
        st.caption("Other files matched by bytes or worksheet values. Eight validation warnings remain. "
                   "Check current costs, Riskometers and longer performance histories before investing.")
    if leaders.empty:
        st.warning("No allocation passed. Review the exclusions below or change the limits.")
    else:
        st.subheader("Shortlist")
        for rank, (_, row) in enumerate(leaders.iterrows(), 1):
            st.markdown(f"**{rank}. {row.Score:.1f} / 100**  ·  " +
                        " + ".join(f"{w}% {f}" for f, w in zip(row.Funds, row.Weights)))
        choice = st.radio("Inspect candidate", list(range(1, len(leaders)+1)),
                          format_func=lambda i: f"Rank {i}", horizontal=True)
        selected = leaders.iloc[choice-1]
        allocation = pd.DataFrame({"Fund":selected.Funds, "Weight (%)":selected.Weights,
                                   "Amount (₹)":[capital*w/100 for w in selected.Weights]})
        st.dataframe(allocation, hide_index=True, width="stretch")
        st.write(explain(selected))
        if horizon_end <= ref.index[-1]:
            end_date = ref.index[ref.index.searchsorted(horizon_end)]
            prices = market["nav"].loc[[ref.index[0],end_date],list(selected.Funds)]
            gain = (prices.iloc[1]/prices.iloc[0]-1).dot(selected.Weights)
            st.caption(f"First complete {horizon}-year window through {end_date:%d %b %Y}: "
                       f"{gain:.2f}% vs {ref.loc[end_date]/ref.iloc[0]-1:.2%} for the index fund.")
        st.subheader("Against the original ten and the index fund")
        st.caption(f"{REFERENCE} Direct Growth NAV · Equal initial weights for the ten-fund portfolio. "
                   "Snapshot concentration and historical returns are measured separately.")
        bench = risk(ref)
        reference = {"Return":100*(ref.iloc[-1]/ref.iloc[0]-1), "Excess pp":0,
                     "Volatility":100*bench["Volatility"], "Drawdown":100*bench["Max drawdown"],
                     "Sharpe":bench["Sharpe"], "Sortino":bench["Sortino"]}
        labels = {"Return":"Period return", "Excess pp":"Excess return (pp)",
                  "Volatility":"Annualized volatility","Drawdown":"Max drawdown",
                  "Sharpe":"Sharpe", "Sortino":"Sortino", "Win rate":"Rolling win rate",
                  "Overlap":"Max equity overlap", "Sector weight":"Largest industry", "Top ten":"Top ten stocks"}
        def column(row):
            return ["—" if pd.isna(row.get(k)) else f"{row[k]:.2f}" +
                    ("" if k in ("Sharpe","Sortino","Excess pp") else "%") for k in labels]
        st.table(pd.DataFrame({f"Rank {choice}":column(selected), "Equal ten":column(baseline),
                               "Index fund":column(reference)}, index=list(labels.values())))
        with st.expander("Compare score components"):
            factors = leaders[list(FACTORS)].T
            factors.columns = [f"Rank {i+1}" for i in range(len(leaders))]
            st.table(factors.round(1))
    with st.expander("Screening results and exclusions"):
        st.caption("First reason per allocation. Archive checks take priority over numerical limits.")
        st.write(" · ".join(f"{reason}: {n:,}" for reason,n in ranked.Reason.value_counts().items()))
        audit = ranked[["Reason","Score","Overlap","Sector","Sector weight","Return","Volatility"]].copy()
        audit.insert(0, "Allocation", [" + ".join(f"{w}% {f}" for f,w in zip(group,weights))
                                      for group,weights in zip(ranked.Funds,ranked.Weights)])
        st.dataframe(audit.round(2), hide_index=True, width="stretch")
    panel(page, {"selection":lambda: leaders},
          {"page":page, "count":len(funds), "total":capital, "demo":False,
           "period":period, "profile":profile, "selection_enabled":True})


if page == "Fund Selection":
    selection_view()
    st.stop()

assistant_meta = {"page":page, "count":sum(v>0 for v in amounts.values()),
                  "selection_enabled":"Fund Selection" in pages,
                  "total":sum(amounts.values()), "demo":sandbox,
                  "nav_only":bool(nav_only), "has_history":sandbox or bool(market)}
if not assistant_meta["total"]:
    panel(page, {}, assistant_meta)
    st.warning("Add at least one positive investment.")
    st.stop()
if nav_only:
    active = [f for f in funds if amounts[f]]
else:
    x = portfolio(h, amounts, market.get("caps"))
    if sandbox:
        x.loc[x["isin"].eq("X"), "cap"] = "Example large"
        x.loc[x["isin"].eq("Y"), "cap"] = "Example small"
    active = sorted(x.fund_name.unique())
    s = stocks(x)
    stats = concentration(s)
    nav_matrix, nav_weights = overlap(x)
    matrix, equity_weights = overlap(x, normalized=True)
    cover = coverage(x)
    excluded = x[~x.eligible].groupby(["fund_name","excluded_reason"]).calculated_weight_pct.agg(
        rows="size", signed_nav_pct="sum")
    assets = breakdown(x,"asset_class")
    cap = breakdown(x,"cap")
    sectors = breakdown(x,"sector")
    geo = breakdown(x,"geography")
fund_table = pd.DataFrame({"INR":amounts})
fund_table["allocation %"] = fund_table.INR / fund_table.INR.sum()*100
if nav_only:
    st.caption("AMFI  /  DIRECT GROWTH  /  Historical NAV through 30 November 2026  /  Private research")
elif sandbox:
    st.info("Interactive demo | Example portfolios and hypothetical returns only. No real fund data.")
st.title(page)
if page=="Overview":
    demo = all(v==10000 for v in amounts.values())
    st.caption("Demo | INR 10,000 per fund, equally weighted. Edit any amount in the sidebar." if demo
               else "Custom allocation | The sidebar controls every calculation.")
colors = ["#365779","#B15C38","#577963","#947039","#76658C","#8D4656"]


def chart(fig, height=360):
    fig.update_layout(height=height, margin=dict(l=8,r=12,t=18,b=12), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font_color="#343E4B")
    st.plotly_chart(fig,width="stretch",config={"displaylogo":False})


def bars(df):
    t = display_frame(df.head(10).iloc[::-1]).reset_index()
    chart(px.bar(t,y=t.columns[0],x=HEADERS["pct"],orientation="h",color_discrete_sequence=colors,
                 text_auto=".2f",labels={HEADERS["pct"]:"% of portfolio",t.columns[0]:""}))


def metrics(values):
    cols = st.columns(len(values))
    for col,(label,value) in zip(cols,values.items()):
        col.metric(label,value)


def table(df):
    st.dataframe(display_frame(df),width="stretch")


def comparison_line(data, axis, fmt):
    fig = px.line(data, x=data.index, y=list(data), color_discrete_sequence=colors,
                  labels={"value":axis, "variable":"", "index":""})
    fig.update_traces(line_width=2, hovertemplate="%{y:" + fmt + "}<extra>%{fullData.name}</extra>")
    fig.update_traces(line_dash="dot", selector={"name":"Index fund"})
    fig.update_layout(hovermode="x unified", legend=dict(orientation="h", y=1.03, yanchor="bottom"))
    fig.update_xaxes(title=None)
    fig.update_yaxes(tickformat=fmt)
    chart(fig, 310)


def benchmark_view(levels, drawdowns, summary):
    st.subheader("Portfolio vs Benchmark")
    st.caption(f"{REFERENCE} Direct Growth NAV · {levels.index[0]:%d %b %Y} – "
               f"{levels.index[-1]:%d %b %Y} · {len(levels)} observations")
    returns = summary.loc["Period return"]
    spread = round(100 * (returns["Portfolio"] - returns["Index fund"]), 2)
    if spread > 0:
        indicator = f":green[▲ Outperformed by {spread:.2f} pp]"
    elif spread < 0:
        indicator = f":red[▼ Underperformed by {-spread:.2f} pp]"
    else:
        indicator = "Matched to two decimal places"
    st.markdown(f"**{indicator}**  ·  Portfolio **{returns['Portfolio']:.2%}**  ·  "
                f"Index fund **{returns['Index fund']:.2%}**")
    st.caption("Time-weighted growth starts at 100. New contributions do not count as gains. "
               "The index fund includes costs and tracking differences. pp = percentage points.")
    comparison_line(levels * 100, "Growth of 100", ".2f")

    stats, scatter = st.columns(2)
    with stats:
        st.markdown("**Risk and return**")
        formatted = summary.rename(index={"Volatility":"Annualized volatility",
                                          "CAGR (time weighted)":"CAGR"})
        def format_row(row):
            fmt = ".3f" if row.name in ("Sharpe", "Sortino") else ".2%"
            return row.map(lambda value: "Unavailable" if pd.isna(value) else format(value, fmt))

        st.table(formatted.apply(format_row, axis=1))
    with scatter:
        st.markdown("**Risk vs return**")
        points = summary.loc[["Volatility","Period return"]].T.dropna()
        if len(points) == 2:
            fig = px.scatter(points, x="Volatility", y="Period return", color=points.index,
                             symbol=points.index, color_discrete_sequence=colors)
            fig.update_traces(marker_size=13, hovertemplate="%{fullData.name}<br>Volatility %{x:.2%}"
                              "<br>Return %{y:.2%}<extra></extra>")
            fig.update_xaxes(title="Annualized volatility", tickformat=".1%")
            fig.update_yaxes(tickformat=".1%")
            fig.update_layout(legend=dict(title="", orientation="h", y=1.03, yanchor="bottom"))
            chart(fig, 285)
        else:
            st.caption("At least two returns are required for volatility.")
    st.markdown("**Drawdown from previous peak**")
    comparison_line(drawdowns, "Drawdown", ".1%")


def remember(name, default, choices):
    value = st.session_state.get(name,default)
    return value if value in choices else default


if not nav_only:
    peak, first, second = max(((matrix.loc[f,g],f,g) for f in active for g in active if f<g and pd.notna(matrix.loc[f,g])),
                               default=(0.,active[0],active[0]))
    left = remember("left",first,active)
    right = remember("right",second,active)
    if len(active)>1 and right==left:
        right=next(f for f in active if f!=left)
    if page=="Overlap" and len(active)>1:
        l,r = st.columns(2)
        left = l.selectbox("First fund",active,index=active.index(left))
        options = [f for f in active if f!=left]
        right = r.selectbox("Second fund",options,index=options.index(right) if right in options else 0)
        st.session_state.update(left=left,right=right)
    pair = pair_contributions(nav_weights,equity_weights,left,right)
    pair.insert(0,"Security",s.security_name.reindex(pair.index))
    pair_label = f"A = {left} / B = {right}"
    target = remember("target",sectors.index[0],sectors.index)
    shock = st.session_state.get("shock",-15)
    if page=="Scenarios":
        st.subheader("Single industry shock")
        target = st.selectbox("Disclosed industry",sectors.index,index=sectors.index.get_loc(target))
        shock = st.slider("Value change (%)",-100,100,shock,key="industry_shock_slider")
        st.session_state.update(target=target,shock=shock)
    impact = stress(x,"sector",target,shock)
    scenario = pd.DataFrame([dict(group=target,shock_pct=shock,change_INR=impact)])
history = pd.DataFrame()
results, risks, comparison = {}, {}, {}
context = "Historical NAV unavailable"
if sandbox:
    growth, step, monthly = st.session_state.get("exercise_settings", (0, 0, False))
    if page == "Performance":
        st.subheader("Hypothetical investment calculator")
        one, two, three = st.columns(3)
        growth = one.slider("Full-period growth before shock (%)", -50, 50, growth)
        step = two.slider("Midyear shock (%)", -50, 50, step)
        monthly = three.toggle("Monthly SIP", value=monthly)
        st.session_state["exercise_settings"] = growth, step, monthly
    history, results = simulate(exercise(active, growth, step), {k: amounts[k] for k in active}, monthly)
    risks = risk(history.wealth)
    aligned = False
    context = (f"Exercise only / {'Monthly SIP' if monthly else 'Lump sum'} / {growth}% compounded evenly "
               f"over the model period, with a one-time {step}% shock halfway through. "
               "All baskets follow the same path. Risk-free assumption 0%. No benchmark.")
elif market:
    nav = market["nav"][active]
    start = st.session_state.get("start", date(2025, 12, 31))
    end = nav.index.max().date()
    monthly = st.session_state.get("monthly",False)
    rf = st.session_state.get("rf",0.)
    if page=="Performance":
        c1,c2,c3 = st.columns(3)
        start = c1.date_input("Start", start, min_value=nav.index.min().date(), max_value=end,
                              format="YYYY-MM-DD", key="performance_start",
                              help="Investment starts on the first date with NAVs for every active fund.")
        monthly = c2.selectbox("Cash flow", [False,True],index=int(monthly),format_func=lambda v:"Monthly SIP" if v else "Lump sum",key="performance_cash_flow")
        rf = c3.number_input("Annual risk-free assumption (%)",0.,30.,rf,0.25,key="performance_rf")
        st.session_state.update(start=start,monthly=monthly,rf=rf)
    requested = nav.loc[pd.Timestamp(start):pd.Timestamp(end)]
    common_dates = requested.dropna().index
    aligned = False
    if len(common_dates) < 2:
        context = (f"Choose an earlier start in Performance. At least two common NAV dates are required "
                   f"between {start:%d %b %Y} and {end:%d %b %Y}.")
        assistant_meta["period_issue"] = context
    else:
        history,results = simulate(requested,{k:amounts[k] for k in active},monthly)
        ref = market["proxy"][REFERENCE].reindex(history.index)
        aligned = not ref.isna().any()
        risks = risk(history.wealth,rf/100,ref if aligned else None)
        context = ""
        actual_start, actual_end = history.index[0].date(), history.index[-1].date()
        if page == "Performance":
            if actual_start != start:
                st.caption(f"Requested {start:%d %b %Y}. First common NAV date: {actual_start:%d %b %Y}.")
            st.caption(f"Investment period: {actual_start:%d %b %Y} – {actual_end:%d %b %Y}")
            if len(history) < 21:
                st.caption("Short period. Annualized figures can be misleading.")
        if actual_start.isoformat() in benchmark["periods"] and actual_end.isoformat() == benchmark["end"]:
            tri = benchmark["periods"][actual_start.isoformat()]
            comparison = {"Nifty 500 TRI %":tri,"Portfolio TWR %":100*(history.wealth.iloc[-1]-1),
                          "Difference pp":100*(history.wealth.iloc[-1]-1)-tri}
    report_inputs = pd.Series({
        "Cash flow": "Monthly SIP" if monthly else "Lump sum",
        "Requested start": start, "Effective start": actual_start if not history.empty else "Unavailable",
        "End": actual_end if not history.empty else end,
        "Shared observations": len(common_dates), "Excluded observations": len(requested)-len(common_dates),
        "Risk-free assumption": f"{rf:.2f}%",
        "Daily comparator": REFERENCE + " Direct Growth" if aligned else "Unavailable",
    }).to_frame("Value")
if nav_only:
    notes = "AMFI historical NAV simulation. Returns are fractions unless marked %. No advice."
    target = remember("nav_target", active[0], active)
    shock = st.session_state.get("nav_shock", -15)
    if page=="Scenarios":
        st.subheader("Single fund shock")
        target = st.selectbox("Fund", active, index=active.index(target))
        shock = st.slider("Value change (%)", -100, 100, shock, key="fund_shock_slider")
        st.session_state.update(nav_target=target, nav_shock=shock)
    scenario = pd.DataFrame([dict(fund=target, shock_pct=shock, change_INR=amounts[target]*shock/100)])
elif sandbox:
    notes = ("Hypothetical exercise. No actual holdings, historical returns or advice. " + context +
             " Returns and risks are fractions unless marked %. X/Y/Z are illustrative keys.")
else:
    notes = (manifest["dataset_version"]+" / Source review incomplete. Eight validation warnings. "
             "Snapshot uses signed NAV weights. Equity overlap normalizes eligible stocks only. NaN means undefined. Performance uses historical NAV only. "
             +(context + ". " if context else "")+"Returns and risks are fractions unless marked %. No advice. "+benchmark["source"])
tools = {"risk":lambda:pd.Series(risks).to_frame("Risk"),
         "performance":lambda:pd.Series(results).to_frame("Performance"),"scenario":lambda:scenario,
         "sources":lambda:pd.DataFrame(manifest["sources"])}

if not nav_only:
    tools = {"exposure":lambda:s.head(10),"overlap":lambda:pair,**tools}

if not nav_only:
    assistant_meta["pair"] = left, right, matrix.loc[left,right], nav_matrix.loc[left,right]
if not history.empty:
    assistant_meta["period"] = (context if sandbox else
        f"{'Monthly SIP' if monthly else 'Lump sum'} / {history.index[0].date()} to {history.index[-1].date()}")
    assistant_meta["risk_note"] = ("Model path only." if sandbox else
        f"Risk-free assumption {rf:.2f}%. " + (f"Daily comparator: {REFERENCE} Direct Growth NAV." if aligned else "No aligned comparator."))
panel(page, tools, assistant_meta)

if nav_only:
    if page=="Overview":
        if history.empty:
            st.info(context)
            table(fund_table)
            st.stop()
        metrics({"Active funds":len(active),"Paid in":f"INR {results['Invested INR']:,.0f}",
                 "Final INR":f"{results['Final INR']:,.0f}","Absolute":f"{results['Absolute return']:.2%}"})
        st.subheader("Portfolio value and contributions")
        chart(px.line(history,y=["value","invested"],color_discrete_sequence=colors))
        st.caption("Change dates and switch between lump sum and monthly SIP in Performance. Stock holdings are available on the research PC.")
        table(fund_table)
        bundle = {"Simulation inputs":report_inputs,"Fund allocations per contribution":fund_table,"Performance":tools["performance"](),
                  "Risk":tools["risk"](),"Fund shock on builder amounts":scenario,"AMFI sources":tools["sources"]()}
        st.download_button("Download research report",report(bundle,notes,"AMFI NAV simulation"),"FundLens-NAV.html","text/html")
    elif page=="Exposures":
        st.subheader("Fund allocation")
        st.caption("Amounts per contribution. Stock, sector and size require separate holdings disclosures.")
        bars(fund_table.loc[active].rename(columns={"allocation %":"pct"}).sort_values("pct",ascending=False))
        table(fund_table)
    elif page=="Overlap":
        st.info("Stock overlap requires AMC holdings. NAV history cannot identify common securities. Open full holdings on the research PC or switch to illustrative baskets.")
    elif page=="Scenarios":
        delta = scenario.change_INR.iloc[0]
        metrics({"Change INR":f"{delta:,.0f}","After shock INR":f"{sum(amounts.values())+delta:,.0f}"})
        st.caption("Hypothetical change to one builder allocation. Other funds stay flat. This is independent of NAV history.")
    if page != "Performance":
        st.stop()

if page=="Overview":
    metrics({"Portfolio":f"INR {sum(amounts.values()):,}","Active funds":len(active),
             "Long equities":len(s),"Top ten":f"{stats['Top ten NAV %']:.2f}%"})
    if len(active)>1 and first!=second:
        industries = sectors.drop(index=["Outside equity scope","Unclassified"],errors="ignore")
        industry_note = (f"The largest disclosed industry is **{industries.index[0]}** at **{industries.pct.iloc[0]:.2f}%** of the portfolio. "
                         if not industries.empty else "")
        st.markdown(industry_note +
                    f"{first} and {second} have the highest normalized overlap. "
                    f"**{peak:.2f}%** normalized equity overlap and **{nav_matrix.loc[first,second]:.2f}%** shared NAV.")
    a,b = st.columns([3,2])
    with a:
        st.subheader("Largest direct holdings")
        if s.empty:
            st.info("No eligible equity holdings.")
        else:
            bars(s.set_index("security_name"))
    with b:
        st.subheader("Asset mix")
        if "equity" in assets.index and (assets.pct>=0).all():
            donut = px.pie(display_frame(assets).reset_index(),names=HEADERS["asset_class"],
                           values=HEADERS["pct"],hole=.69,color_discrete_sequence=colors)
            donut.update_traces(texttemplate="%{percent:.2%}")
            donut.add_annotation(text=f"<b>{assets.loc['equity','pct']:.2f}%</b><br>Equity",showarrow=False,font_size=20)
            chart(donut)
        else:
            bars(assets)
    table(fund_table)
    bundle = {"Allocation":fund_table,"Stocks":s,"Industry":sectors,"Size":cap,"Geography":geo,"Assets":assets,
              "Normalized equity overlap %":matrix,"NAV-weighted exposure %":nav_matrix,
              "Equity coverage and exclusions":cover,"Excluded positions by type":excluded,
              "Common stocks | "+pair_label:pair,"Performance":tools["performance"](),"Risk":tools["risk"](),
              "Period comparison":pd.Series(comparison).to_frame("Value"),"Scenario":scenario,"Sources":tools["sources"]()}
    if market:
        bundle["Simulation inputs"] = report_inputs
        if history.empty:
            st.info(context)
            for label in ("Performance", "Risk", "Period comparison"):
                bundle.pop(label)
    if not sandbox:
        bundle["Archive comparisons"] = evidence.set_index("fund")
    heading = "Hypothetical exercise" if sandbox else "Research candidate"
    st.download_button("Download example report" if sandbox else "Download research report",report(bundle,notes,heading),"FundLens.html","text/html",type="primary")
elif page=="Exposures":
    view = st.segmented_control("Breakdown",["Stocks","Sector","Market cap","Geography","Asset detail"],default="Stocks")
    if view=="Stocks" and s.empty:
        st.info("No eligible stocks.")
    elif view=="Stocks":
        table(s)
        selected = st.selectbox("Fund contributions",s.index,format_func=lambda k:f"{s.loc[k,'security_name']} / {k}")
        table(breakdown(x[x.eligible & x["isin"].eq(selected)],"fund_name"))
    elif view:
        if sandbox:
            st.caption("Example categories only.")
        df = {"Sector":sectors,"Market cap":cap,"Geography":geo,"Asset detail":breakdown(x,"asset_subclass")}[view]
        bars(df)
        table(df)
elif page=="Overlap":
    if len(active)<2:
        st.info("Add a second fund to compare.")
    else:
        nav_mode = st.toggle("Use NAV-weighted exposure", value=False)
        shown = nav_matrix if nav_mode else matrix
        score = matrix.loc[left,right]
        metrics({"Normalized equity": "N/A" if pd.isna(score) else f"{score:.2f}%",
                 "Shared NAV":f"{nav_matrix.loc[left,right]:.2f}%", "Common stocks":len(pair)})
        st.caption(pair_label)
        table(cover.loc[[left,right]])
        if matrix.isna().any().any():
            st.warning("Normalized overlap is undefined for funds without eligible equity. "
                       "Their cells are blank and NAV overlap is zero.")
        if nav_mode:
            st.caption("NAV weights retain cash and liabilities in the denominator. "
                       "Diagonal cells show eligible equity coverage, which can exceed 100%.")
        limit = max(100., float(nav_matrix.max().max())) if nav_mode else 100.
        fig = px.imshow(shown,text_auto=".2f",aspect="auto",color_continuous_scale=["#F2F5F8","#829FBB","#203D60"],
                        range_color=[0,limit],labels={"color":"NAV %" if nav_mode else "Equity %"})
        fig.update_traces(hoverongaps=False,hovertemplate="%{y}<br>%{x}<br>%{z:.5f}%<extra></extra>")
        chart(fig,620)
        st.subheader("Common stock contributions")
        if pair.empty:
            st.info("No common eligible stocks.")
        else:
            table(pair.sort_values("NAV contribution (pp)" if nav_mode else "Equity contribution (pp)",ascending=False))
    with st.expander("Coverage and excluded exposure for all active funds"):
        st.write("Only positive equity with an example key qualifies." if sandbox else "Only positive direct equity with valid ISINs qualifies. Exclusions are signed. "
                 "The gap is 100 minus eligible and excluded weights.")
        table(cover)
        table(excluded)
        if "Kotak Nifty Alpha 50 Index Fund" in active:
            kotak = x[x.fund_name.eq("Kotak Nifty Alpha 50 Index Fund")]
            equity = kotak[kotak.eligible]
            st.caption(f"Kotak A50 reports {equity.weight_pct.sum():.2f}% across the stocks. "
                       f"Value-based coverage is {equity.calculated_weight_pct.sum():.4f}% because net "
                       "liabilities exceed repo. Amounts below are in INR lakh.")
            table(kotak.groupby("asset_subclass")[["reported_market_value","weight_pct","calculated_weight_pct"]].sum())
elif page=="Performance":
    if history.empty:
        st.info(context)
    else:
        if sandbox:
            st.caption(context)
            st.info("Change the sliders to explore returns. The 2001 weekdays are a model calendar. SIP invests the builder amounts each month.")
        metrics({"Paid in":f"{results['Invested INR']:,.0f}","Final INR":f"{results['Final INR']:,.0f}",
                 "Absolute":f"{results['Absolute return']:.2%}","XIRR":f"{results['XIRR']:.2%}"})
        chart(px.line(history,y=["value","invested"],color_discrete_sequence=colors))
        if aligned:
            levels, drawdowns, summary = benchmark_comparison(history.wealth, ref, rf/100)
            benchmark_view(levels, drawdowns, summary)
        else:
            levels = history[["wealth"]].rename(columns={"wealth":"Portfolio"})
            if not sandbox:
                st.warning("Index fund NAV is missing on one or more portfolio dates. Daily comparisons are unavailable.")
        if sandbox:
            st.caption("Model path only. Ratios may be undefined for flat or constant returns.")
        elif comparison:
            st.subheader("Nifty 500 TRI · period comparison")
            st.caption("Official index return for this period only. Daily charts use the index fund NAV when available.")
            metrics({k:f"{v:.2f}" for k,v in comparison.items()})
        else:
            st.caption("No matching official TRI period in this bundle.")
        st.subheader("Risk and rolling returns")
        if sandbox:
            st.caption("Model risk uses 252 sessions per year.")
        displayed = {k: ("Unavailable" if v is None else f"{v:.3f}" if k in ("Beta","Sharpe","Sortino") else f"{v:.2%}")
                     for k,v in risks.items() if not aligned or k not in summary.index}
        if aligned:
            st.caption("Relative to the index fund. Jensen alpha and tracking error are annualized. Excess return covers the selected period.")
        table(pd.Series(displayed).to_frame("Result"))
        window = st.select_slider("Rolling observations",[21,42,63,126],value=21)
        changes = rolling(levels,window)
        if not changes.empty:
            chart(px.line(changes*100,labels={"value":"Rolling return %"},color_discrete_sequence=colors))
        else:
            st.info("Insufficient observations for this window.")
elif page=="Scenarios":
    metrics({"Change INR":f"{impact:,.0f}","After shock INR":f"{sum(amounts.values())+impact:,.0f}"})
    st.caption("Static linear shock only. No derivative repricing or spillovers.")
    st.subheader("Reallocate without changing capital")
    if active:
        src = st.selectbox("Move from",active)
        dst = st.selectbox("Move to",[f for f in funds if f!=src])
        move = st.number_input("Transfer INR",0,amounts[src],min(5000,amounts[src]))
        alt = portfolio(h,{**amounts,src:amounts[src]-move,dst:amounts[dst]+move},market.get("caps"))
        change = pd.concat([sectors.pct,breakdown(alt,"sector").pct],axis=1,keys=["Before %","After %"]).fillna(0)
        change["Change pp"] = change["After %"]-change["Before %"]
        table(change.sort_values("Change pp",ascending=False))
