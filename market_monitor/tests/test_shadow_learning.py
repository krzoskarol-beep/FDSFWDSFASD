import unittest

import pandas as pd

from market_monitor.shadow_learning import advance, paper_curve, report


class ShadowTests(unittest.TestCase):
    def setUp(self):
        self.days = pd.bdate_range("2026-01-02", periods=24)
        self.state = {"version": 1, "periods": []}
        self.model = list("ABCDE")
        self.baseline = list("FGHIJ")
        self.calls = 0

    def select(self, _):
        self.calls += 1
        return {"model": self.model[:], "momentum": self.baseline[:]}

    def prices(self, symbols, days):
        return {s: pd.DataFrame({"open": 100., "close": 103. if s in self.model else 100.,
                                 "scale": 1.}, index=days) for s in symbols}

    def test_freeze_and_settle_on_next_20_sessions(self):
        advance(self.state, self.days[:1], self.prices, self.select)
        advance(self.state, self.days[:20], self.prices, self.select)
        self.assertEqual(self.calls, 1)
        self.assertIsNone(self.state["periods"][0]["result"])
        advance(self.state, self.days[:21], self.prices, self.select)
        self.assertEqual(self.calls, 2)
        self.assertEqual(self.state["periods"][0]["exit"], "2026-01-30")
        self.assertEqual(report(self.state)["model_wins"], 1)
        self.assertEqual(report(self.state)["decision"], "Zbieranie danych")
        advance(self.state, self.days[:21], self.prices, self.select)
        self.assertEqual(self.calls, 2)

    def test_missing_pick_does_not_erase_pending_or_retrain(self):
        advance(self.state, self.days[:1], self.prices, self.select)
        with self.assertRaisesRegex(ValueError, "Brak pełnych cen"):
            advance(self.state, self.days[:21], lambda *_: {}, self.select)
        self.assertIsNone(self.state["periods"][0]["result"])
        self.assertEqual(self.calls, 1)

    def test_flat_is_negative_after_costs(self):
        self.assertLess(paper_curve(self.baseline, self.prices(self.baseline, self.days), self.days)[-1], 1)

    def test_riskier_winner_is_not_recommended(self):
        self.state["periods"] = [{"result": {"model": [.90, 1.03], "momentum": [1., 1.01]}}] * 12
        self.assertEqual(report(self.state)["decision"], "Brak przewagi według kryteriów")

    def test_leader_is_only_a_recommendation(self):
        self.state["periods"] = [{"result": {"model": [1., 1.03], "momentum": [1., 1.01]}}] * 12
        self.assertIn("ręcznej recenzji", report(self.state)["decision"])

    def test_started_session_refuses_new_picks(self):
        advance(self.state, self.days[:1], self.prices, self.select, can_choose=False)
        self.assertEqual(self.calls, 0)
        self.assertEqual(self.state["periods"], [])

    def test_real_model_cannot_see_appended_future(self):
        import numpy as np
        from market_monitor.shadow_learning import select_model

        days = pd.bdate_range("2022-01-03", periods=974)
        rng = np.random.default_rng(7)
        frames = {}
        for i in range(25):
            close = 100. * np.exp(np.cumsum(rng.normal(.0003, .015, len(days))))
            frames[f"S{i:02}"] = pd.DataFrame({"open": close, "close": close, "high": close * 1.02,
                                               "low": close * .98, "volume": 500_000.}, index=days)
        asof = days[-31]
        bench = frames["S00"]["close"]
        allowed = {s: np.ones(len(days), dtype=bool) for s in frames}
        a = select_model(frames, allowed, bench, asof)
        short = {s: f.loc[:asof] for s, f in frames.items()}
        b = select_model(short, {s: allowed[s][:len(f)] for s, f in short.items()}, bench.loc[:asof], asof)
        self.assertEqual(a, b)
        self.assertEqual(len(a["model"]), 5)
