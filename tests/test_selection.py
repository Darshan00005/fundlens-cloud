"""Cross-check the selection screen against the independent single-portfolio APIs."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from streamlit.testing.v1 import AppTest

from src import copilot
from src.exposure import breakdown, concentration, overlap, portfolio, snapshot, stocks
from src.market import REFERENCE, load_market
from src.performance import risk, rolling, simulate
from src.scoring import PROFILES, screen
from src.selection import evaluate


class SelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h, _ = snapshot()
        market, _ = load_market()
        cls.nav = market["nav"]
        cls.proxy = market["proxy"][REFERENCE]
        records = json.loads(Path("config/archive_checks.json").read_text(encoding="utf8"))
        cls.evidence = {r["fund"]: r["evidence"] for r in records}
        cls.results, cls.baseline, cls.ref, cls.pending = evaluate(
            cls.h, cls.nav, cls.proxy, cls.evidence)

    def test_exhaustive_grid_and_review_gate(self):
        self.assertEqual(len(self.results), 45*9 + 120*36)
        self.assertEqual(self.results.Funds.nunique(), 165)
        self.assertFalse(self.results.duplicated(["Funds", "Weights"]).any())
        self.assertEqual(len(self.pending), 3)
        for row in self.results.itertuples():
            self.assertEqual(sum(row.Weights), 100)
            self.assertTrue(all(w > 0 and w % 10 == 0 for w in row.Weights))
            self.assertEqual(row.Pending, bool(set(row.Funds).intersection(self.pending)))
        for size in (2, 3, None):
            for profile in PROFILES:
                top, audit = screen(self.results, size, profile, 20, 25, matched_only=True)
                self.assertEqual(top.Funds.nunique(), 3)
                self.assertFalse(top.Pending.any())
                self.assertTrue((top.Overlap <= 20).all())
                self.assertTrue((top["Sector weight"] <= 25).all())
                self.assertTrue(top.Score.is_monotonic_decreasing)
                self.assertTrue(top.Score.between(0, 100).all())
                if size:
                    self.assertTrue(top.Funds.str.len().eq(size).all())
                self.assertTrue(audit[audit.Pending].Score.isna().all())

    def test_supplied_disclosures_qualify_without_changing_evidence(self):
        _, audit = screen(self.results, None, "Balanced", 100, 100)
        self.assertEqual(audit[audit.Reason == "Passed"].Funds.nunique(), 165)
        self.assertTrue(audit[audit.Pending].Score.notna().all())
        _, strict = screen(self.results, None, "Balanced", 100, 100, matched_only=True)
        self.assertEqual(strict[strict.Reason == "Passed"].Funds.nunique(), 56)
        self.assertTrue(audit.Pending.sort_index().equals(strict.Pending.sort_index()))
        with self.assertRaises(ValueError):
            evaluate(self.h, self.nav, self.proxy, {})

    def test_balanced_score_weights(self):
        _, rows = screen(self.results, None, "Balanced", 20, 25)
        expected = (0.30 * rows["Risk-adjusted"] + 0.20 * rows["Downside"]
                    + 0.20 * rows["Diversification"] + 0.15 * rows["Consistency"]
                    + 0.15 * rows["Excess return"])
        np.testing.assert_allclose(rows.Score, expected)

    def test_direct_reconstruction(self):
        top, _ = screen(self.results, None, "Balanced", 20, 25)
        for _, candidate in top.iterrows():
            amounts = dict(zip(candidate.Funds, candidate.Weights))
            x = portfolio(self.h, amounts)
            c = concentration(stocks(x))
            o, _ = overlap(x, normalized=True)
            self.assertAlmostEqual(candidate.Overlap, o.values[np.triu_indices(len(o), 1)].max())
            self.assertAlmostEqual(candidate.HHI, c["Equity HHI"])
            self.assertAlmostEqual(candidate["Top ten"], c["Top ten NAV %"])
            self.assertAlmostEqual(candidate["Sector weight"], breakdown(x[x.eligible], "sector").pct.max())
            hist, result = simulate(self.nav.loc[self.ref.index], amounts)
            ratios = risk(hist.wealth, benchmark=self.ref)
            self.assertAlmostEqual(candidate.Return, 100*result["Absolute return"])
            self.assertAlmostEqual(candidate["Excess pp"], 100*ratios["Excess return"])
            self.assertAlmostEqual(candidate.Drawdown, 100*ratios["Max drawdown"])
            self.assertAlmostEqual(candidate.Volatility, 100*ratios["Volatility"])
            for metric in ("Sharpe", "Sortino"):
                self.assertAlmostEqual(candidate[metric], ratios[metric])
            self.assertAlmostEqual(candidate["Win rate"], 100*(rolling(hist.wealth) > rolling(self.ref)).mean())

    def test_no_matches_and_missing_comparator(self):
        top, _ = screen(self.results, None, "Balanced", 100, 0)
        self.assertTrue(top.empty)
        with self.assertRaises(ValueError):
            evaluate(self.h, self.nav, self.proxy.drop(self.ref.index[0]), self.evidence)
        with self.assertRaises(ValueError):
            evaluate(self.h, self.nav.tail(30), self.proxy, self.evidence)

    def test_assistant_uses_local_results(self):
        top, _ = screen(self.results, None, "Balanced", 20, 25)
        with patch.object(copilot, "ask", return_value=("selection", "")):
            topic, answer = copilot.respond("Explain the shortlist", {"selection": lambda:top},
                {"page":"Fund Selection", "count":10, "profile":"Balanced", "period":"Test"}, "placeholder")
        self.assertEqual(topic, "selection")
        self.assertIn(top.iloc[0].Funds[0], answer)
        self.assertIn(f"{top.iloc[0].Score:.1f}/100", answer)
        self.assertIn("Weakest factor", answer)

    @patch("src.selection.PROFILES", {"Balanced": (25, 20, 20, 15, 10)})
    def test_workspace_and_builder_independence(self):
        app = AppTest.from_file(str(Path("streamlit_app.py").resolve()), default_timeout=30).run()
        app.sidebar.number_input[0].set_value(12345).run()
        app.sidebar.radio[0].set_value("Fund Selection").run()
        self.assertFalse(app.exception)
        self.assertTrue(any("2,423 passed across 95 groups" in m.value for m in app.markdown))
        self.assertFalse(any("Against the original ten" in h.value for h in app.subheader))
        self.assertFalse(any("Equal ten" in table.value.columns for table in app.table))
        self.assertTrue(any(e.label == "Compare score components" for e in app.expander))
        self.assertFalse(app.sidebar.checkbox)
        visible = "\n".join(item.value for item in [*app.caption, *app.markdown])
        self.assertIn("Risk-adjusted 30% · Downside 20% · Diversification 20% · Consistency 15% · Excess return 15%", visible)
        self.assertNotIn("Costs are unscored", visible)
        self.assertNotIn("Scores are relative", visible)
        for removed in ("All ten supplied disclosures", "Screens all ten funds",
                        "Pending independent comparison", "Other files matched by bytes",
                        "Check current costs", "when archive matches are required"):
            self.assertNotIn(removed, visible)
        app.sidebar.radio[1].set_value("Two").run()
        app.sidebar.number_input[0].set_value(99999).run()
        self.assertFalse(app.exception)
        self.assertEqual([w.label for w in app.sidebar.number_input], ["Investment amount (₹)"])
        self.assertTrue(any("one-year investment horizon only" in c.value for c in app.caption))
        self.assertFalse(any(c.value.startswith(("Historical research screen", "Rankings use", "No complete"))
                             for c in app.caption))
        self.assertEqual(len(app.dataframe[0].value), 2)
        self.assertAlmostEqual(app.dataframe[0].value.iloc[:,2].sum(), 99999)
        app.sidebar.slider[1].set_value(0).run()
        self.assertTrue(any("No allocation passed" in w.value for w in app.warning))
        app.sidebar.radio[0].set_value("Overview").run()
        self.assertEqual(app.sidebar.number_input[0].value, 12345)
        app.sidebar.radio[0].set_value("Fund Selection").run()
        self.assertEqual(app.sidebar.slider[1].value, 0)
        self.assertEqual(app.sidebar.number_input[0].value, 99999)
