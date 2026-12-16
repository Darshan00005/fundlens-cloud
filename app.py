"""Run with streamlit run app.py from the repository root."""
import json
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.exposure import (breakdown, coverage, pair_contributions, concentration, overlap, portfolio,
                          snapshot, stocks, stress)
from src.market import load_market, REFERENCE
from src.performance import risk, rolling, simulate
from src.research import answer, report, TOOLS

st.set_page_config(page_title="FundLens | Portfolio research", layout="wide")
st.markdown("""<style>
.block-container{padding-top:2.7rem;max-width:1470px}
[data-testid="stMetric"]{border:1px solid #dce7e2;background:white;border-radius:14px;padding:15px}
h1,h2,h3{letter-spacing:-.035em} [data-testid="stSidebar"] h1{color:#076859}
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
    verified = int(evidence.evidence.ne("Pending").sum())
    benchmark_path = Path("config/benchmark.json")
    benchmark = (json.loads(benchmark_path.read_text(encoding="utf-8-sig")) if benchmark_path.is_file()
                 else {"periods":{}, "source":"Index period data excluded from package."})
funds = sorted(market['nav']) if nav_only else sorted(h.fund_name.unique())
with st.sidebar:
    st.title("FundLens")
    st.caption("RESEARCH WORKSPACE   /   INDIA")
    page = st.radio("Workspace",["Overview","Exposures","Overlap","Performance","Scenarios","Copilot","Data & methods"], label_visibility="collapsed")
    st.divider()
    st.subheader("Portfolio builder")
    st.caption("Demo starts at INR 10,000 per fund. Set zero to exclude.")
    prefix = "nav_amount" if nav_only else "amount"
    if st.button("Reset demo"):
        for i in range(len(funds)):
            st.session_state[f"{prefix}{i}"] = 10000
    amounts = {f:st.number_input(f,0,1000000000,10000,1000,key=f"{prefix}{i}") for i,f in enumerate(funds)}
if not sum(amounts.values()):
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
else:
    st.caption(f"30 NOV 2026  /  RESEARCH CANDIDATE  /  {verified} of 10 official archive comparisons matched  /  8 warnings")
st.title(page)
if page=="Overview":
    demo = all(v==10000 for v in amounts.values())
    st.caption("Demo | INR 10,000 per fund, equally weighted. Edit any amount in the sidebar." if demo
               else "Custom allocation | The sidebar controls every calculation.")
colors = ["#087668","#235477","#DA934B","#92B6AE","#735885","#AC525A"]


def chart(fig, height=360):
    fig.update_layout(height=height, margin=dict(l=8,r=12,t=18,b=12), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font_color="#183C46")
    st.plotly_chart(fig,width="stretch",config={"displaylogo":False})


def bars(df):
    t = df.head(10).iloc[::-1].reset_index()
    chart(px.bar(t,y=t.columns[0],x="pct",orientation="h",color_discrete_sequence=colors,
                 text_auto=".2f",labels={"pct":"% of portfolio",t.columns[0]:""}))


def metrics(values):
    cols = st.columns(len(values))
    for col,(label,value) in zip(cols,values.items()):
        col.metric(label,value)


def table(df):
    st.dataframe(df,width="stretch")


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
        shock = st.slider("Value change (%)",-100,100,shock)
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
    start = st.session_state.get("start","2025-12-31")
    monthly = st.session_state.get("monthly",False)
    rf = st.session_state.get("rf",0.)
    if page=="Performance":
        c1,c2,c3 = st.columns(3)
        choices = ["2025-11-03","2025-12-31","2026-09-30"]
        start = c1.selectbox("Start",choices,index=choices.index(start),key="performance_start")
        monthly = c2.selectbox("Cash flow", [False,True],index=int(monthly),format_func=lambda v:"Monthly SIP" if v else "Lump sum")
        rf = c3.number_input("Annual risk-free assumption (%)",0.,30.,rf,0.25)
        st.session_state.update(start=start,monthly=monthly,rf=rf)
    requested = nav.loc[start:"2026-11-30"]
    history,results = simulate(requested,{k:amounts[k] for k in active},monthly)
    ref = market["proxy"][REFERENCE].reindex(history.index)
    aligned = not ref.isna().any()
    risks = risk(history.wealth,rf/100,ref if aligned else None)
    context = (f"{'SIP per month' if monthly else 'Lump sum'} from {history.index[0].date()} to {history.index[-1].date()} / "
               f"{len(history)} shared dates / {len(requested)-len(history)} excluded / risk-free {rf:.2f}% / " +
               (f"relative risk vs {REFERENCE} Direct Growth" if aligned else "No fully aligned comparator"))
    if start in benchmark["periods"] and str(history.index[0].date())==start and str(history.index[-1].date())==benchmark["end"]:
        tri = benchmark["periods"][start]
        comparison = {"Nifty 500 TRI %":tri,"Portfolio TWR %":100*(history.wealth.iloc[-1]-1),
                      "Difference pp":100*(history.wealth.iloc[-1]-1)-tri}
if nav_only:
    notes = "AMFI historical NAV simulation. " + context + " Returns are fractions unless marked %. No advice."
    target = remember("nav_target", active[0], active)
    shock = st.session_state.get("nav_shock", -15)
    if page=="Scenarios":
        st.subheader("Single fund shock")
        target = st.selectbox("Fund", active, index=active.index(target))
        shock = st.slider("Value change (%)", -100, 100, shock)
        st.session_state.update(nav_target=target, nav_shock=shock)
    scenario = pd.DataFrame([dict(fund=target, shock_pct=shock, change_INR=amounts[target]*shock/100)])
elif sandbox:
    notes = ("Hypothetical exercise. No actual holdings, historical returns or advice. " + context +
             " Returns and risks are fractions unless marked %. X/Y/Z are illustrative keys.")
else:
    notes = (manifest["dataset_version"]+" / Source review incomplete. Eight validation warnings. "
             "Snapshot uses signed NAV weights. Equity overlap normalizes eligible stocks only. NaN means undefined. Performance uses historical NAV only. "
             +context+". Returns and risks are fractions unless marked %. No advice. "+benchmark["source"])
tools = {"risk":lambda:pd.Series(risks).to_frame("Risk"),
         "performance":lambda:pd.Series(results).to_frame("Performance"),"scenario":lambda:scenario,
         "sources":lambda:pd.DataFrame(manifest["sources"])}

if not nav_only:
    tools = {"exposure":lambda:s.head(10),"overlap":lambda:pair,**tools}
if nav_only:
    if page=="Overview":
        metrics({"Active funds":len(active),"Paid in":f"INR {results['Invested INR']:,.0f}",
                 "Final INR":f"{results['Final INR']:,.0f}","Absolute":f"{results['Absolute return']:.2%}"})
        st.caption(context)
        st.subheader("Portfolio value and contributions")
        chart(px.line(history,y=["value","invested"],color_discrete_sequence=colors))
        st.caption("Change dates and switch between lump sum and monthly SIP in Performance. Stock holdings are available on the research PC.")
        table(fund_table)
        bundle = {"Fund allocations per contribution":fund_table,"Performance":tools["performance"](),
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
    elif page=="Data & methods":
        st.subheader("AMFI NAV sources")
        st.write("Ten Direct Growth schemes. Only dates with NAVs for every selected fund enter the simulation. Monthly SIP invests on the first shared date each month. No forward filling.")
        st.caption("Relative risk uses Axis Nifty 500 Index Fund Direct Growth NAV, including fund costs and tracking differences. No index series or holdings files are included.")
        table(tools["sources"]())
        with st.expander("Full local research methodology"):
            st.markdown(Path("docs/methodology.md").read_text(encoding="utf-8-sig"))
    if page not in ("Performance", "Copilot"):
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
            donut = px.pie(assets,names=assets.index,values="pct",hole=.69,color_discrete_sequence=colors)
            donut.update_traces(texttemplate="%{percent:.2%}")
            donut.add_annotation(text=f"<b>{assets.loc['equity','pct']:.2f}%</b><br>Equity",showarrow=False,font_size=20)
            chart(donut)
        else:
            bars(assets)
    if not s.empty:
        st.caption(f"Equity concentration (HHI) {stats['Equity HHI']:.4f} on the eligible sleeve. No recursive fund look-through.")
    table(fund_table)
    bundle = {"Allocation":fund_table,"Stocks":s,"Industry":sectors,"Size":cap,"Geography":geo,"Assets":assets,
              "Normalized equity overlap %":matrix,"NAV-weighted exposure %":nav_matrix,
              "Equity coverage and exclusions":cover,"Excluded positions by type":excluded,
              "Common stocks | "+pair_label:pair,"Performance":tools["performance"](),"Risk":tools["risk"](),
              "Period comparison":pd.Series(comparison).to_frame("Value"),"Scenario":scenario,"Sources":tools["sources"]()}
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
        st.caption("Example categories only." if sandbox else "Sector uses disclosed industry labels. Size uses AMFI June 2026 for domestic equity.")
        df = {"Sector":sectors,"Market cap":cap,"Geography":geo,"Asset detail":breakdown(x,"asset_subclass")}[view]
        bars(df)
        table(df)
    with st.expander("Inspect signed source rows"):
        table(x.rename(columns={"isin":"Example key","isin_valid":"Example key present"}) if sandbox else x)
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
        else:
            st.caption("Each eligible equity portfolio is scaled to 100% before comparing stocks. "
                       "The diagonal equals 100% wherever equity is present.")
        limit = max(100., float(nav_matrix.max().max())) if nav_mode else 100.
        fig = px.imshow(shown,text_auto=".2f",aspect="auto",color_continuous_scale="Teal",
                        range_color=[0,limit],labels={"color":"NAV %" if nav_mode else "Equity %"})
        fig.update_traces(hoverongaps=False,hovertemplate="%{y}<br>%{x}<br>%{z:.5f}%<extra></extra>")
        chart(fig,620)
        st.subheader("Common stock contributions")
        st.caption("Each contribution is the smaller A or B weight on that basis. "
                   "The two contribution columns sum to the two overlap percentages.")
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
        st.caption(context)
        st.info("Change the sliders to explore returns. The 2001 weekdays are a model calendar. SIP invests the builder amounts each month." if sandbox else "Historical AMFI Direct Growth NAV simulation. Holdings play no role. SIP repeats the builder amounts on the first common observation each month.")
        metrics({"Paid in":f"{results['Invested INR']:,.0f}","Final INR":f"{results['Final INR']:,.0f}",
                 "Absolute":f"{results['Absolute return']:.2%}","XIRR":f"{results['XIRR']:.2%}"})
        chart(px.line(history,y=["value","invested"],color_discrete_sequence=colors))
        if sandbox:
            st.caption("Model path only. Ratios may be undefined for flat or constant returns.")
        elif comparison:
            metrics({k:f"{v:.2f}" for k,v in comparison.items()})
            st.caption("Official period TRI vs time-weighted portfolio. No daily TRI available.")
        else:
            st.caption("No matching official TRI period in this bundle. The daily comparison uses the Axis Nifty 500 Index Fund Direct Growth NAV.")
        st.subheader("Risk and rolling returns")
        st.caption("Model risk uses 252 sessions per year." if sandbox else "Ratios are unitless. Rates are percentages. Relative statistics use the index fund, which includes costs and tracking differences.")
        displayed = {k: ("Unavailable" if v is None else f"{v:.3f}" if k in ("Beta","Sharpe","Sortino") else f"{v:.2%}")
                     for k,v in risks.items()}
        table(pd.Series(displayed).to_frame("Result"))
        levels = history[["wealth"]].rename(columns={"wealth":"Portfolio"})
        if aligned:
            levels["Index fund"] = ref/ref.iloc[0]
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
elif page=="Copilot":
    st.subheader("Research tools")
    st.caption("Choose the funds and dates in the dashboard first. Ask for a calculation without entering numbers. Forecasts are unsupported.")
    st.write("Available topics · "+" · ".join(tools))
    q = st.text_input("Research question","What is my return?" if nav_only else "What are my top stocks?",max_chars=350)
    live = False
    if os.getenv("FUNDLENS_ALLOW_PAID_ROUTING")=="1":
        live = st.checkbox("Use paid OpenAI routing for this question. Sends question text only.")
    if st.button("Run tool",type="primary"):
        client = None
        if live:
            from openai import OpenAI
            if not os.getenv("OPENAI_API_KEY"):
                st.error("No key configured.")
                st.stop()
            client = OpenAI(max_retries=0,timeout=15)
        try:
            label, result = answer(q,{name:tools.get(name, lambda: None) for name in TOOLS},client)
            if label in TOOLS and label not in tools:
                st.info("Stock questions require AMC disclosures on the research PC.")
                st.stop()
        except Exception:
            st.error("Routing failed. Use offline mode.")
            st.stop()
        st.write(("Live routing / " if live else "Offline / ")+label)
        if result is not None:
            st.caption(context if label in ("risk","performance") else notes.split("Snapshot")[0])
            if label=="overlap":
                st.write(pair_label)
            if label=="overlap" and len(active)<2:
                st.info("Choose two active funds for a pair comparison.")
            elif result.empty:
                st.info("No matching records available.")
            else:
                table(result)
elif sandbox:
    st.subheader("Example inputs and assumptions")
    table(tools["sources"]())
    table(h.drop(columns=["isin_valid", "portfolio_date"]).rename(columns={"isin":"Example key"}))
    st.caption(context)
    with st.expander("Local research methodology (separate from this exercise)"):
        st.markdown(Path("docs/methodology.md").read_text(encoding="utf-8-sig"))
else:
    st.subheader("Candidate lineage")
    st.info("Archive matches compare original files or selected worksheet values. Production approval remains pending.")
    table(evidence[["fund","evidence","sheet","rows","url"]].set_index("fund"))
    st.write(manifest["dataset_version"])
    st.caption("Registry URLs are supplied landing pages. Local identity checks do not authenticate downloads.")
    with st.expander("Registry and workbook hashes"):
        table(tools["sources"]())
    st.subheader("Eight retained validation warnings")
    table(pd.DataFrame(manifest["validation"]["acknowledged_warnings"]).astype("string"))
    if market:
        table(market["schemes"])
        st.json(sources,expanded=False)
    st.json(benchmark)
    st.markdown(Path("docs/methodology.md").read_text(encoding="utf-8-sig"))
