## Research methodology

### Snapshot at 30 November 2026

The app reads the November research candidate only. It checks the manifest, file hashes, row keys, date, coverage and reconciliation status. Local checks detect accidental changes. They do not provide a digital signature or override production review. Prior production-labelled files are excluded.

For a disclosed position j of fund f, w = 100 × signed INR value / reported fund net assets. The denominator comes from the disclosure. We retain original reported weights separately. No rounding or rescaling to 100 occurs before aggregation. For input INR a, contribution in rupees is a × w / 100 and contribution in percentage points is 100 × rupees / total allocation. Tiny residuals can remain after disclosure rounding. Negative liabilities stay signed. Group totals sum contributions. Zero allocations are excluded.

- Stocks include positive direct equity with valid canonical ISIN, including overseas and arbitrage cash equities. Aggregate repeated rows by ISIN. First display name is descriptive. Derivatives, debt, cash, fund units and REITs stay separate. No derivative delta estimation, currency adjustment or recursive fund expansion.
- Sector uses disclosed industry labels without a cross-AMC taxonomy. AMFI's six months ended June 2026 list is the latest completed half-year before November. Match domestic equities on ISIN only. Missing matches stay unclassified. Other positions stay outside scope. Geography follows disclosure section and ISIN heuristics. Unknown is retained.
- The default heatmap compares normalized equities. The NAV toggle keeps original fund weights. Both methods use the same eligible ISINs and count distinct shared securities. Investor amounts only determine which funds appear. See the calculation and reconciliation below.
- Top ten sums the ten largest stock portfolio weights. HHI sums squared stock weights normalized by total eligible equity. A shock of s percent adds group INR × s / 100, holding everything else fixed. Reallocations recompute the full snapshot. Neither exercise forecasts future returns.

### Historical NAV simulation

The Start calendar spans the bundled NAV history, 3 November 2025 through 30 November 2026. A selected date without complete NAVs advances to the first shared observation. The cash-flow schedule starts there, even if that crosses a month boundary. Fewer than two shared dates leaves performance and risk unavailable. With two dates, the period return and drawdown are available but sample volatility is undefined. Official Nifty 500 TRI comparisons require an exact match to the effective start and end dates in the benchmark file.

Use AMFI Direct Growth NAV for each selected scheme from the first common date on or after the chosen start through the last common date on or before 30 November 2026. No interpolation. Exclude incomplete dates and reject duplicate or nonpositive levels. Weekends are retained if all selected schemes reported. Partial months count. An entirely missing interior month blocks SIP. Scheme launch in AMFI master and earliest NAV in the sampled launch window are distinct. Neither guarantees the legal Direct plan allotment date.

Lump sum purchases a / NAV fractional units once. SIP repeats a per scheme on the first common observation of each calendar month including the starting month. Units accumulate without rebalancing. Value V is the sum of units × NAV. No loads, transaction charges, stamp duty, tax, execution delays or rounding. NAV already reflects scheme expenses. This is a hypothetical investment in today's selected funds with selection bias. No current holdings enter the historical computation.

- Absolute return = terminal value / contributions − 1. Time-weighted wealth starts at 1. Each close multiplies it by (V today − new deposit) / previous V. CAGR = terminal wealth raised to 365 / elapsed days, minus one. Short periods are annualized and can mislead.
- XIRR solves sum of dated cash flows divided by (1 + rate) raised to days since first flow / 365 = 0. Deposits negative, terminal redemption positive, same-day flows netted. Bisection in log-rate space for conventional cash flows. Unsupported cash-flow patterns rejected.
- Daily r is simple wealth change. Rolling k-observation return = wealth now / wealth k observations earlier − 1. No calendar-day substitution. Sample volatility = sample standard deviation of r × sqrt(252). Maximum drawdown = minimum of wealth / running peak − 1.
- User annual effective risk-free assumption defaults to zero for illustration. Daily f = (1 + annual rate)^(1/252) − 1. Sharpe = sqrt(252) × mean(r − f) / sample standard deviation of r. Sortino replaces denominator with sqrt(mean(min(r − f, 0)^2)) over all observations.
- Daily comparator b is the Axis Nifty 500 Index Fund Direct Growth NAV return, including fund expenses and tracking effects. Require matching levels at every portfolio date. No daily TRI estimates. Beta = sample covariance(r,b) / sample variance(b). Jensen alpha = 252 × [mean(r − f) − beta × mean(b − f)]. Tracking error = sample standard deviation of r − b times sqrt(252). Excess return = cumulative portfolio TWR minus cumulative comparator return. Zero denominators and insufficient data yield unavailable statistics.
- The official Nifty 500 total return index provides a broad domestic equity reference for the mixed portfolio. It is not each scheme's mandated benchmark. Only compare matching YTD or quarter-to-date periods ending November 30 using the [November factsheet](https://www.niftyindices.com/Factsheet/ind_nifty_500.pdf), page 1. Period differences are percentage points. SIP TWR is cash-flow adjusted. Daily index risk metrics remain unavailable.

[AMFI classification](https://www.amfiindia.com/otherdata/categorisation-of-stocks) · [AMFI NAV](https://www.amfiindia.com/spages/NAVAll.txt) · [NSE Indices historical data](https://niftyindices.com/reports/historical-data)

### Portfolio vs Benchmark

The two lines compare time-weighted portfolio wealth with the Axis Nifty 500 Index Fund Direct Growth NAV. Both start at 100. Each point is 100 times the current level divided by the first level. Deposits do not count as investment gains. Each drawdown is the current level divided by its own running maximum minus one.

The scatter plot shows one point per series. The horizontal axis is annualized volatility and the vertical axis is the cumulative return over the selected period. Both series use the same dates and risk-free assumption. The table also shows CAGR, which annualizes the return even for short periods.

The indicator subtracts the index fund return from the portfolio return, in percentage points. Positive and negative differences indicate outperformance and underperformance respectively. Differences rounding to zero at two decimals are shown as matched. A missing comparator observation suppresses the daily comparison. Official Nifty 500 TRI figures are separate period observations and never fill gaps in the NAV series.

### Fund selection

This is a retrospective research exercise. Current holdings determine overlap and concentration. A separate historical buy-and-hold simulation uses the full set of dates with NAVs for all ten schemes, independent of Performance and the sidebar builder. Every candidate and the equal-weight baseline use the same dates. Missing Axis Nifty 500 Index Fund Direct Growth NAV on any of those dates blocks screening. No daily TRI series is inferred.

The grid assigns positive weights in 10 percentage point steps. Each of 45 pairs has nine allocations and each of 120 trios has 36. The amount scales the weights in rupees. The intended investment horizon is one year. Historical scores use the full sample from 3 November 2025 through 30 November 2026. Period returns cover those dates and do not forecast the next year.

The default research screen accepts all ten supplied disclosures as provided by the owner. Three archive comparisons remain pending. Enabling **Require archive matches** removes those groups before computing percentiles, so scores can change between modes. Neither mode changes the archive evidence or approves production publication.

Allocations with undefined metrics are excluded. Limits apply to the highest normalized equity overlap of any pair and the largest disclosed industry weight across eligible stocks as a percentage of total NAV. Unclassified equity is retained as a separate bucket. Industry labels can differ across fund houses.

Each component uses percentile ranks across all source-eligible, finite allocations before user filters. Higher is better after reversing lower-is-better measures. Percentile = 100 × (average rank − 1) / (peer count − 1), with ties after rounding to ten decimals. Metrics within a factor have equal weight.

| Factor | Measures | Balanced | Lower risk | Higher risk |
| --- | --- | ---: | ---: | ---: |
| Risk-adjusted | Sharpe and Sortino using a fixed 0% risk-free assumption | 25 | 20 | 25 |
| Downside | Smaller drawdown magnitude and lower annualized volatility | 20 | 35 | 10 |
| Diversification | Lower maximum pair overlap, largest industry weight and eligible stock HHI | 20 | 20 | 15 |
| Consistency | Fraction of overlapping 63-session returns exceeding the index fund by more than 1e-12 in fractional return | 15 | 10 | 15 |
| Excess return | Period return less the index fund return | 10 | 5 | 25 |

The score divides the weighted sum by 90. Comparable expense ratios are unavailable, so no cost score is assigned. Fund costs already affect NAVs. The weights are illustrative preferences. Lower risk is relative to this equity universe. Neither the profiles nor the chosen horizon establish suitability.

After applying count and exposure limits, keep the highest scoring allocation per distinct group, then show up to three groups. Ties favor lower volatility, then alphabetical fund tuples and ascending weight tuples. The audit shows the first failed check. Passing allocations can still rank below the shortlist. The overlapping windows are dependent and the screen uses the same short sample to select and evaluate allocations. No out-of-sample performance has been demonstrated.

### Two ways to measure overlap

Use positive direct equity with a validated, nonblank canonical ISIN. Include domestic, foreign and arbitrage cash equities. Exclude debt, cash or repo, derivatives even if their underlying ISIN matches, fund units, REITs, liabilities, invalid or missing identifiers and nonpositive weights. Apply these rules before adding duplicate rows for the same fund and ISIN. A missing calculated NAV weight stops analysis. A missing reported percentage does not prevent calculation from market value and NAV.

Let w(f,i) be that aggregated stock weight as a percentage of the fund's reported net assets and C(f) the sum of eligible weights. The original NAV basis uses calculated weights from signed disclosed amounts throughout FundLens. The separately reported, rounded percentage cells remain available for comparison.

1. **NAV-weighted common stock exposure** sums min(w(A,i), w(B,i)) for each common ISIN. The diagonal is C(f). Neither a diagonal nor a pair is capped at 100%. Negative excluded balances can push eligible asset values above net assets.
2. **Normalized weighted equity overlap** replaces each weight with 100 times w(f,i) / C(f) before taking minima. Renormalize each fund separately. This compares stock selection and relative sizing regardless of the cash or debt balance. Each minimum is nonnegative and bounded by its own portfolio weight, so the sum lies in [0,100]. Positive-coverage diagonals equal 100%. Only normalized values within 1e-10 percentage points of 100 are rounded to that endpoint to remove floating-point noise.

A fund with no eligible stocks has zero coverage, zero common stocks and zero shared NAV. Every normalized comparison involving it is undefined, including its own diagonal. The heatmap shows blank cells and the pair metric reads N/A. Two nonempty disjoint portfolios score zero. Exclusions use signed amounts. A reconciliation gap reflects disclosure precision. Contributions in the table are percentage points and are summed before display rounding.
