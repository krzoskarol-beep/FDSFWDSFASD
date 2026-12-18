"""Regression tests: no network, keys or real orders."""
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from market_monitor import crypto_study as study
from market_monitor.crypto_data import BAR, COINS, DAY
from market_monitor.crypto_perps import (
    Book, INITIAL, FEE, HOUR, MODES, RESEARCH_MODES, SLIP, TICKET,
    benchmark, compare, simulate, targets,
)
from market_monitor.crypto_stream import Stream

U = "0x" + "a" * 40


def market(values, rate=0.):
    return ({c: {i*BAR: (v, v) for i, v in enumerate(values)} for c in COINS},
            {c: {t: rate for t in range(0, len(values)*BAR, HOUR)} for c in COINS})


def fills(start=0):
    return [dict(time=start+1, startPosition="0", sz="1", side="B", coin="BTC", tid=start+1)]


class PaperResearchTests(unittest.TestCase):
    def test_six_variants_keep_legacy_order_and_same_budget(self):
        raw = {str(i): fills() for i in range(10)}
        bars, funding = market([100, 100, 105, 110])
        base = compare(raw, bars, funding, 0, 4*BAR)
        expanded = compare(raw, bars, funding, 0, 4*BAR, modes=RESEARCH_MODES)
        self.assertEqual([b.mode for b in expanded], list(RESEARCH_MODES))
        self.assertEqual([b.summary() for b in base], [b.summary() for b in expanded[:3]])
        for b in expanded:
            self.assertAlmostEqual(b.equity, base[0].equity)
            self.assertAlmostEqual(b.summary()["turnover"], base[0].summary()["turnover"])
            self.assertAlmostEqual(b.equity, INITIAL + sum(r["net"] for r in b.trades))

    def test_consensus_and_reserved_empty_slots(self):
        users = ["a", "b", "c", "d"]
        active = {(u, "BTC"): 1 if u != "d" else -1 for u in users}
        self.assertEqual(targets("Zgodność 3+", users, active)[("3+", "BTC")], 1)
        self.assertEqual(targets("Zgodność 5+", users, active)[("5+", "BTC")], 0)
        quotes = dict.fromkeys(COINS, 100)
        b = Book("Top 5")
        b.adjust(0, targets("Top 5", ["a"], {("a", "BTC"): 1}), quotes)
        self.assertAlmostEqual(abs(b.positions["a", "BTC"]["qty"])*b.positions["a", "BTC"]["entry"], TICKET/5)

    def test_cost_accounting_open_and_closed_long_short(self):
        q = dict.fromkeys(COINS, 100)
        for side in (-1, 1):
            b = Book("Lider")
            b.adjust(0, {(U, "BTC"): side}, q)
            b.fund("BTC", .001, 100)
            q2 = dict.fromkeys(COINS, 110)
            b.mark(q2)
            r = b.summary()
            self.assertAlmostEqual(r["fees"], TICKET*FEE)
            self.assertGreater(r["slip"], 0)
            self.assertEqual(math.copysign(1, r["funding"]), -side)
            self.assertAlmostEqual(r["pnl"], r["gross_pnl"] - r["fees"] - r["slip"] + r["funding"])
            expected = r["closeout_equity"]
            self.assertGreater(r["estimated_exit_cost"], 0)
            b.adjust(HOUR, {}, q2)
            self.assertAlmostEqual(b.equity, expected)
            self.assertAlmostEqual(b.summary()["closed_pnl"], b.equity-INITIAL)
            self.assertEqual(b.summary()["open_net"], 0)
            self.assertAlmostEqual(b.summary()["estimated_exit_cost"], 0)

    def test_bbo_crossed_for_long_and_short(self):
        quotes = dict.fromkeys(COINS, 100)
        bbo = dict.fromkeys(COINS, (99, 101))
        for side in (-1, 1):
            b = Book("Lider", slip=0.)
            b.adjust(0, {(U, "BTC"): side}, quotes, bbo=bbo)
            self.assertEqual(b.positions[U, "BTC"]["entry"], 101 if side == 1 else 99)
            anticipated = b.summary()["closeout_equity"]
            self.assertLess(anticipated, INITIAL)
            b.adjust(1, {}, quotes, bbo=bbo)
            self.assertEqual(b.trades[0]["exit"], 99 if side == 1 else 101)
            self.assertAlmostEqual(b.summary()["gross_pnl"], 0.)
            self.assertAlmostEqual(b.equity, anticipated)

    def test_no_unfunded_entry_and_no_repeated_rejection(self):
        q = dict.fromkeys(COINS, 100)
        b = Book("Lider", balance=2100)
        desired = {(U, c): 1 for c in COINS}
        b.adjust(0, desired, q)
        self.assertEqual(len(b.positions), 1)
        self.assertEqual(b.rejected, 2)
        b.adjust(1, desired, q)
        self.assertEqual(b.rejected, 2)
        b.adjust(2, {}, q)
        self.assertFalse(b.blocked)
        b.adjust(3, desired, q)
        self.assertEqual(b.rejected, 4)

    def test_benchmark_identical_to_passive_model(self):
        bars, funding = market([100, 110, 120, 130], rate=.001)
        r = benchmark(bars, funding, 0, 4*BAR)
        self.assertEqual(r["count"], 3)
        self.assertGreater(r["pnl"], 0)
        self.assertAlmostEqual(r["pnl"], sum(t["net"] for t in r["trades"]))
        self.assertTrue(all(t["side"] == 1 for t in r["trades"]))

    def test_stream_snapshot_evidence(self):
        s = Stream([U], 0)
        self.assertEqual(len(s.books), 6)
        snap = s.snapshot(1, "test")
        self.assertFalse(snap["live_ready"])
        self.assertTrue(snap["no_detected_gaps"])
        s.reset()
        self.assertFalse(s.snapshot(2, "test")["no_detected_gaps"])

    def test_offline_report_preserves_v1_and_flags_bias(self):
        end, split = 30*DAY, 20*DAY
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            study.save(folder / "manifest.json", dict(total=1, pool=1, users=[U], end=end))
            study.save(folder / "selection.json", [U])
            training = fills()
            training.append(dict(time=BAR+1, startPosition="1", sz="1", side="A", coin="BTC", tid=BAR+1))
            training.extend(fills(2*BAR))
            study.save(folder / f"{U}.json", training)
            study.save(folder / f"agtest-{U}.json", fills(split))
            study.save(folder / "results.json", {"old": True})
            (folder / "panel.html").write_text("old report", encoding="utf8")
            values = [10, 10, 20, 10] + [22]*(end//BAR-4)
            with patch.object(study, "market", return_value=market(values)), patch.object(
                    study.data, "info", side_effect=AssertionError("network")):
                report = study.study(folder, offline=True)
            self.assertEqual(len(report["results"]), 6)
            self.assertEqual(len(report["benchmarks"]), 2)
            self.assertFalse(report["selection_evidence"]["point_in_time"])
            self.assertFalse(report["live_ready"])
            self.assertIn("old", (folder / "v1-results.json").read_text(encoding="utf8"))
            self.assertEqual((folder / "v1-panel.html").read_text(encoding="utf8"), "old report")
            panel = (folder / "panel.html").read_text(encoding="utf8")
            for mode in RESEARCH_MODES:
                self.assertIn(mode, panel)
            self.assertIn("Porównanie z benchmarkami", panel)


if __name__ == "__main__":
    unittest.main()
