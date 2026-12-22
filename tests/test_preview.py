"""Regression checks for the published November research candidate."""
import json
import statistics
import unittest
from collections import Counter
from datetime import date
from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.exposure import overlap, portfolio, snapshot
from src.market import REFERENCE, load_market
from src.performance import benchmark_comparison, simulate


class ResearchPreviewTests(unittest.TestCase):
    def test_snapshot_and_archive_evidence(self):
        holdings, manifest = snapshot()
        self.assertEqual(len(holdings), 951)
        self.assertEqual(holdings.fund_name.nunique(), 10)
        self.assertEqual(manifest["validation"]["warnings"], 8)
        records = json.loads(Path("config/archive_checks.json").read_text(encoding="utf8"))
        self.assertCountEqual([r["fund"] for r in records], holdings.fund_name.unique())
        self.assertEqual(Counter(r["evidence"] for r in records), {
            "Identical archived bytes": 5, "Worksheet values only": 2, "Pending": 3,
        })

    def test_nav_coverage(self):
        holdings, _ = snapshot()
        frames, _ = load_market()
        self.assertCountEqual(frames["nav"].columns, holdings.fund_name.unique())
        self.assertFalse(frames["nav"].dropna().empty)

    def test_readme_overlap_example(self):
        holdings, _ = snapshot()
        left, right = "ICICI Prudential Large Cap Fund", "SBI Large Cap Fund"
        positions = portfolio(holdings, {left: 10_000, right: 10_000})
        nav, weights = overlap(positions)
        normalized, _ = overlap(positions, normalized=True)
        shared = (weights[left] > 0) & (weights[right] > 0)
        self.assertEqual(shared.sum(), 32)
        self.assertEqual(round(nav.loc[left, right], 2), 53.73)
        self.assertEqual(round(normalized.loc[left, right], 2), 54.91)

    def test_dashboard_startup(self):
        app = AppTest.from_file(str(Path("streamlit_app.py").resolve()), default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual(app.sidebar.radio[0].value, "Overview")
        self.assertEqual(len(app.sidebar.number_input), 10)

    def test_benchmark_math_on_shared_dates(self):
        frames, _ = load_market()
        nav = frames["nav"].loc["2025-12-31":"2026-11-30"].dropna()
        reference = frames["proxy"][REFERENCE].loc[nav.index]
        history, _ = simulate(nav, dict.fromkeys(nav.columns, 10_000))
        growth, drawdowns, summary = benchmark_comparison(history.wealth, reference)
        # Independently reconstruct a buy-and-hold portfolio using initial NAVs.
        initial = nav.iloc[0].tolist()
        totals = [statistics.mean(v / p for v, p in zip(row, initial))
                  for row in nav.itertuples(index=False, name=None)]
        for label, values in (("Portfolio", totals), ("Index fund", reference.tolist())):
            daily = [v / u - 1 for u, v in zip(values, values[1:])]
            self.assertAlmostEqual(summary.at["Volatility", label], statistics.stdev(daily) * 252**0.5)
            self.assertAlmostEqual(summary.at["Period return", label], values[-1] / values[0] - 1)
            peak = values[0]
            for i, value in enumerate(values):
                peak = max(peak, value)
                self.assertAlmostEqual(growth[label].iloc[i], value / values[0])
                self.assertAlmostEqual(drawdowns[label].iloc[i], value / peak - 1)
            self.assertAlmostEqual(summary.at["Max drawdown", label], drawdowns[label].min())
        with self.assertRaises(ValueError):
            benchmark_comparison(history.wealth, reference.iloc[1:])
        with self.assertRaises(ValueError):
            benchmark_comparison(history.wealth, reference.mask(reference.index == reference.index[1]))

    def test_performance_indicators_and_sip(self):
        app = AppTest.from_file(str(Path("streamlit_app.py").resolve()), default_timeout=30).run()
        app.sidebar.radio[0].set_value("Performance").run()

        def check_indicator(expected):
            self.assertFalse(app.exception)
            self.assertTrue(any(expected in m.value for m in app.markdown))
            self.assertTrue(any(s.value == "Portfolio vs Benchmark" for s in app.subheader))

        check_indicator("Outperformed by 3.53 pp")
        self.assertEqual(app.table[0].value.loc["Period return"].tolist(), ["6.27%", "2.74%"])
        app.selectbox(key="performance_cash_flow").select(True).run()
        check_indicator("Outperformed by 3.70 pp")
        app.date_input[0].set_value(date(2026, 9, 30)).run()
        check_indicator("Underperformed by 3.23 pp")
        app.selectbox(key="performance_cash_flow").select(False).run()
        check_indicator("Underperformed by 3.21 pp")

    def test_calendar_alignment_and_short_windows(self):
        app = AppTest.from_file(str(Path("streamlit_app.py").resolve()), default_timeout=30).run()
        app.sidebar.radio[0].set_value("Performance").run()
        app.date_input[0].set_value(date(2026, 1, 3)).run()
        self.assertTrue(any("First common NAV date: 05 Jan 2026" in c.value for c in app.caption))
        self.assertEqual(len(app.metric), 4)
        initial = app.metric[1].value
        app.date_input[0].set_value(date(2026, 1, 5)).run()
        self.assertEqual(app.metric[1].value, initial)
        app.date_input[0].set_value(date(2026, 11, 27)).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.table[0].value.loc["Annualized volatility", "Portfolio"], "Unavailable")
        app.date_input[0].set_value(date(2026, 11, 30)).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.metric)
        self.assertTrue(any("two common NAV dates" in i.value for i in app.info))
        app.sidebar.radio[0].set_value("Overview").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[1].value, "10")
        app.sidebar.radio[0].set_value("Performance").run()
        self.assertEqual(app.date_input[0].value, date(2026, 11, 30))
        app.date_input[0].set_value(date(2025, 11, 3)).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.metric), 4)
