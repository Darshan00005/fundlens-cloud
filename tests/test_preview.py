"""Regression checks for the published November research candidate."""
import json
import unittest
from collections import Counter
from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.exposure import overlap, portfolio, snapshot
from src.market import load_market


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
