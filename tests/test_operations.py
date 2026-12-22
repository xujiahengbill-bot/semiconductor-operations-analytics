import sqlite3
import unittest
from collections import Counter, defaultdict
from datetime import date, timedelta

from src.build import ingest
from src.extract_sec import single


class TestPortfolio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = sqlite3.connect(":memory:")
        cls.db.row_factory = sqlite3.Row
        cls.result = ingest(cls.db)
        cls.annual = cls.result["inventory"]
        cls.rules = {r["max_missing_pct"]: r for r in cls.result["retention"]}

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_panel(self):
        self.assertEqual(
            Counter(r["end_year"] for r in self.annual),
            {**{y: 12 for y in range(2020, 2026)}, 2026: 8},
        )
        self.assertEqual(len({(r["ticker"], r["end_year"]) for r in self.annual}), 80)
        self.assertEqual(
            self.db.execute("SELECT count(distinct accession) FROM filings").fetchone()[0], 80
        )
        self.assertEqual(
            self.db.execute("SELECT count(gross_check_usd) FROM filings").fetchone()[0], 66
        )

    def test_no_double_count_for_overlapping_tags(self):
        a = dict(val=2, start="2021-01-01")
        self.assertEqual(single({"a": [a], "b": [a]}, ("a", "b")), ("a", a))
        with self.assertRaises(ValueError):
            single({"a": [a], "b": [dict(a, val=3)]}, ("a", "b"))

    def test_fiscal_calendars_and_bridge(self):
        for r in self.annual:
            self.assertIn(r["days"], {364, 365, 366, 371})
            if r["end_year"] == 2020:
                self.assertIsNone(r["change_days"])
                continue
            self.assertEqual(
                date.fromisoformat(r["period_start"]),
                date.fromisoformat(r["prior_end"]) + timedelta(days=1),
            )
            self.assertAlmostEqual(r["change_days"], r["inventory_effect"] + r["cost_effect"])

    def test_source_example(self):
        v = next(r for r in self.annual if r["ticker"] == "MCHP" and r["end_year"] == 2025)
        self.assertAlmostEqual(v["dio"], (1316 + 1293.5) / 2 / 1933.7 * 365)
        self.assertEqual(round(v["change_days"], 1), 63.1)
        self.assertEqual(round(v["daily_cost_growth"], 1), -26.5)
        self.assertEqual(round(v["avg_inventory_growth"], 1), -1.2)

    def test_timestamp_collisions(self):
        total, stamps, failures, min_missing = self.db.execute(
            "SELECT count(*),count(distinct tested),sum(failed),min(missing) FROM tests"
        ).fetchone()
        self.assertEqual((total, stamps, failures, min_missing), (1567, 1534, 104, 4))

    def test_missing_cell_reconciliation(self):
        self.assertEqual(sum(r["missing_cells"] for r in self.result["monthly"]), 41951)
        self.assertEqual(sum(r["missing"] for r in self.result["signals"]), 41951)
        self.assertEqual(sum(r["fails"] for r in self.result["monthly"]), 104)

    def test_retention(self):
        self.assertEqual(len(self.rules), 9)
        self.assertEqual(self.rules[1]["signals"], 487)
        self.assertEqual(self.rules[1]["kept"], 1477)
        self.assertEqual(self.rules[1]["kept_fails"], 100)
        self.assertEqual(self.rules[100]["kept"], 0)
        self.assertIsNone(self.rules[100]["failure_pct"])
        self.assertEqual(self.rules[75]["failure_pct"], 0)
        ordered = list(self.rules.values())
        for a, b in zip(ordered, ordered[1:]):
            self.assertLessEqual(a["signals"], b["signals"])
            self.assertGreaterEqual(a["kept"], b["kept"])

    def test_cooling_source_coverage(self):
        rows = self.result["cooling"]
        self.assertEqual(len(rows), 10)
        self.assertEqual(len({(r["vendor"], r["model"]) for r in rows}), 10)
        self.assertEqual(len({r["source_url"] for r in rows}), 6)
        self.assertEqual(Counter(r["cooling"] for r in rows), {"Air": 5, "Liquid": 5})
        options = defaultdict(set)
        for r in rows:
            self.assertTrue(
                r["source_url"].startswith(("https://www.dell.com/", "https://www.supermicro.com/"))
            )
            self.assertTrue(r["question"].endswith("?") and r["evidence"])
            options[r["accelerator"]].add(r["cooling"])
        self.assertEqual(sum(len(modes) > 1 for modes in options.values()), 3)

    def test_cooling_pivot(self):
        rows = self.result["quote_review"]
        self.assertEqual(len(rows), 4)
        self.assertEqual(sum(r["configurations"] for r in rows), 10)
        self.assertEqual(sum(r["air_models"] > 0 and r["liquid_models"] > 0 for r in rows), 3)
        self.assertEqual(sum(r["liquid_models"] for r in rows), 5)
