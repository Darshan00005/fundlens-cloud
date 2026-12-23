# FundLens

FundLens shows what you own across Indian mutual funds. Enter a rupee amount for each fund to see combined stock exposures, compare shared holdings and simulate how the allocation would have performed using historical NAVs.

[Run locally](#run-locally) · [Methodology](docs/methodology.md) · [Source checks](config/archive_checks.json) · [Verify the build](#verify-the-build)

> **Research preview · 30 November 2026**
> All ten funds reconcile. Three archive comparisons remain open and the dataset has eight acknowledged warnings. Production publication remains blocked. Repository visibility does not grant rights to redistribute the data.

## How much diversification do two funds add?

Open **Overlap** with the default allocation. ICICI Prudential Large Cap Fund and SBI Large Cap Fund share **32 stocks** in this snapshot. The dashboard reports two different percentages for the same pair.

| Measure | Result | What it measures |
| --- | ---: | --- |
| Normalized equity overlap | 54.91% | Shared weight after scaling each eligible equity portfolio to 100% |
| NAV-weighted exposure | 53.73% | Shared weight as a share of each fund’s original net assets |

Both measures sum the smaller weight for each shared ISIN. Switch between them to see how cash and other excluded positions affect the comparison. Changing the amount invested changes your combined exposure but leaves the overlap of a given pair unchanged.

## Run locally

Use **Python 3.12 on x86-64 Linux** from the repository root. The [dependency file](requirements.txt) pins versions and wheel hashes for this environment. On Windows, use WSL or the [dev container](.devcontainer/devcontainer.json).

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements.txt
python -m streamlit run streamlit_app.py --server.address=127.0.0.1
```

Open [localhost:8501](http://localhost:8501). The dev container creates the environment and installs dependencies, so start at the activation step and skip installation. Keep forwarded ports private.

**No API key is required** for calculations, charts or the HTML report. The dashboard reads the bundled snapshot and does not fetch fresh market data at startup.

## Explore the dashboard

| View | Try this |
| --- | --- |
| Overview | Start with ₹10,000 in each fund. Set one amount to zero and compare the top ten holdings. Download the report for the current selection. |
| Exposures | Select a stock to trace its weight back to the contributing funds. Inspect industries, market caps, geography and asset types. |
| Overlap | Choose two funds and inspect each common stock’s contribution to both measures. |
| Performance | Pick any start date from 3 November 2025 through 30 November 2026 for a lump sum or monthly SIP. **Portfolio vs Benchmark** compares growth, drawdowns and risk against the Axis index fund. |
| Scenarios | Apply a percentage shock to one industry or move capital between funds and inspect the change in allocation. |
| Fund Selection | Screen two- and three-fund portfolios, inspect the three highest-ranked groups and compare them with the equal-weight portfolio and the Axis index fund. |

### Screening a smaller portfolio

Open **Fund Selection** and choose an amount, risk preference, fund count and limits for sector exposure and pairwise overlap. The screen tests 4,725 allocations across 165 groups in 10% steps. It excludes combinations with unresolved archive comparisons from the shortlist. Expand **Screening results and exclusions** to inspect individual outcomes.

Changing the amount scales the rupee allocations. The horizon checks whether a full historical window exists. It does not extrapolate a multi-year record from the available data. The score reflects the chosen priorities and the observed sample. Short histories, selection bias and missing comparable expense ratios limit its use for investment decisions. See [screening methodology](docs/methodology.md#fund-selection).

### Interpreting the results

- **Holdings** describe one reporting date. The exposure analysis includes signed liabilities and does not recursively expand investments in other funds.
- **Performance** starts on the first date on or after your selection with Direct Growth NAVs for all active funds. At least two common dates are required. The report records the requested and effective start. Current holdings are never projected backward.
- **Benchmark** comparisons use the Axis Nifty 500 Index Fund Direct Growth NAV for daily risk statistics. Fund expenses and tracking differences affect this series. Official Nifty 500 TRI returns are available for two exact periods only. See [benchmark inputs](config/benchmark.json).
- **Scenarios** apply a static shock to the selected exposure. The result is hypothetical and makes no allowance for spillovers or derivative repricing.

The [methodology](docs/methodology.md) documents the formulas, eligibility rules, timing assumptions and treatment of missing observations.

## How it works

| Component | Responsibility |
| --- | --- |
| [streamlit_app.py](streamlit_app.py) | Selects the build and verifies the required files against [SHA-256 pins](preview_hashes.json) before opening the dashboard. |
| [app.py](app.py) | Manages the portfolio builder, navigation, charts and session state. |
| [src/exposure.py](src/exposure.py) | Validates the holdings snapshot, aggregates securities and calculates overlap, concentration and stress impacts. |
| [src/selection.py](src/selection.py) | Evaluates allocation combinations, enforces eligibility rules and scores the remaining candidates. |
| [src/market.py](src/market.py) and [src/performance.py](src/performance.py) | Load checked market data, align observations, simulate investments and calculate returns and risk. |
| [src/copilot.py](src/copilot.py) | Routes questions to page guidance, portfolio calculations or general chat. |
| [src/research.py](src/research.py) | Formats display labels and generates the downloadable HTML report. |

### Data integrity and review

The [holdings manifest](.audit/rc/dataset_manifest.json) covers 951 disclosure rows across ten funds. The [archive comparison log](config/archive_checks.json) records five byte-for-byte matches, two worksheet-value matches and three pending reviews. [Market data provenance](data/external/derived/sources.json) is tracked separately.

This repository contains the runtime snapshot. Original workbooks, acquisition tooling and the full development test suite live outside this checkout. Hash checks detect changes relative to the recorded files. They cannot certify source authenticity or confer publication approval.

If the dashboard locks, check for missing or modified files and restore the reviewed bundle. Leave `FUNDLENS_PREVIEW_MODE` and `FUNDLENS_ALLOW_PAID_ROUTING` unset. Start through `streamlit_app.py` so the integrity checks run.

### Optional assistant

**Ask AI** uses Google Gemini. To enable it in an authorized environment, set `GEMINI_API_KEY` in Streamlit Secrets or an untracked `.streamlit/secrets.toml`. Verify the provider’s billing tier first. The application cannot enforce a free account quota.

Gemini receives the question, a page guide and limited previous context. Portfolio calculations run locally. Keep credentials and personal financial information out of prompts. Never commit secrets.

## Verify the build

Run the [preview checks](tests/test_preview.py) and [selection checks](tests/test_selection.py) from the project root with the environment activated.

```bash
python -m unittest discover -s tests -v
```

The checks exercise the packaged data, the overlap example above and the Streamlit entry point without sending model requests.

## Data use

FundLens is for research only and does not provide investment advice. The project owner reported authorization for private research use. Public redistribution rights for third-party material have not been established. Confirm permissions with the relevant providers before sharing data, reports or a hosted instance. See the [AMFI terms](https://www.amfiindia.com/terms-of-use) and [NSE Indices disclaimer](https://www.niftyindices.com/disclaimer).
