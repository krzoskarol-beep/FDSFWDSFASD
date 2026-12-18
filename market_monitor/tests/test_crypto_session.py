"""Restart, gaps and ledger durability; all tests offline."""
from concurrent.futures import Future
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from market_monitor import crypto_study as study
from market_monitor.crypto_data import BAR, COINS
from market_monitor.crypto_perps import Book, HOUR, INITIAL, RESEARCH_MODES
from market_monitor.crypto_session import session_store
from market_monitor.crypto_stream import Stream, funding_events
from market_monitor.crypto_panel import render_stream

U = "0x" + "a"*40
V = "0x" + "b"*40


def pos(s, t, value):
    s.receive(dict(channel="clearinghouseState", data=dict(user=U, dex="",
        clearinghouseState=dict(time=t, assetPositions=[dict(position=dict(coin="BTC", szi=value))]))), t)


def quotes(s, t, bid=99, ask=101):
    for c in COINS:
        s.receive(dict(channel="bbo", data=dict(coin=c, time=t, bbo=[dict(px=bid), dict(px=ask)])), t)


def open_position():
    s = Stream([U], 0)
    pos(s, 10, 0)
    quotes(s, 10)
    assert s.tick(10, None)
    pos(s, 100, 1)
    quotes(s, 2200)
    assert s.tick(2200, None)
    assert s.books[0].positions
    return s


class ImmediatePool:
    def __init__(self, values):
        self.values = values
        self.calls = []

    def submit(self, fn, *args):
        self.calls.append(args)
        task = Future()
        task.set_result(self.values)
        return task


class SessionTests(unittest.TestCase):
    def test_restart_restores_books_and_closes_at_fresh_quote(self):
        s = open_position()
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            with session_store(folder) as store:
                store.save(s.checkpoint(2200))
            with session_store(folder) as store:
                restored = Stream.restore([U], 30000, store.load())
                self.assertEqual(restored.books[0].summary(), s.books[0].summary())
                self.assertEqual(restored.restarts, 1)
                self.assertTrue(restored.snapshot(30000, "test")["stale"])
                self.assertFalse(restored.tick(30000, None))
                pos(restored, 30001, 1)
                quotes(restored, 30001, 109, 111)
                self.assertTrue(restored.tick(30001, None))
                self.assertFalse(restored.books[0].positions)
                self.assertEqual(restored.books[0].trades[0]["end"], 30001)
                self.assertEqual(restored.gap_log[0]["end"], 30001)
                self.assertAlmostEqual(restored.books[0].equity, INITIAL+restored.books[0].trades[0]["net"])
                store.save(restored.checkpoint(30001))
            with session_store(folder) as store:
                s2 = Stream.restore([U], 31000, store.load())
            self.assertEqual(s2.books[0].trades, restored.books[0].trades)
            self.assertEqual(s2.restarts, 2)

    def test_two_hours_funding_recovered_exactly_once(self):
        s = open_position()
        qty = s.books[0].positions[U, "BTC"]["qty"]
        restored = Stream.restore([U], 2*HOUR+10000, json.loads(json.dumps(s.checkpoint(2200))))
        now = 2*HOUR+10000
        pos(restored, now, 1)
        quotes(restored, now)
        pool = ImmediatePool({HOUR: {"BTC": (.001, 100)}, 2*HOUR: {"BTC": (.002, 110)}})
        self.assertTrue(restored.tick(now, pool))
        self.assertEqual(pool.calls, [(HOUR, 2*HOUR, ["BTC"])])
        r = restored.books[0].trades[0]
        self.assertAlmostEqual(r["funding"], -qty*(.001*100+.002*110))
        self.assertEqual(restored.hour, 2*HOUR)
        s2 = Stream.restore([U], now+1, json.loads(json.dumps(restored.checkpoint(now))))
        pos(s2, now+2, 1)
        quotes(s2, now+2)
        self.assertTrue(s2.tick(now+2, pool))
        self.assertEqual(len(pool.calls), 1)
        self.assertEqual(s2.books[0].trades, restored.books[0].trades)
        self.assertEqual(len(s2.funding_log), 2)

    def test_missing_rate_never_mutates_ledgers(self):
        s = open_position()
        now = 2*HOUR+10000
        s.reset(now)
        pos(s, now, 1)
        quotes(s, now)
        before = deepcopy(s.checkpoint(now))
        pool = ImmediatePool({HOUR: {"BTC": (.001, 100)}})
        with self.assertRaisesRegex(ValueError, "Niepełny funding"):
            s.tick(now, pool)
        self.assertEqual(s.checkpoint(now), before)

    def test_max_catchup_stops_instead_of_fabricating(self):
        s = open_position()
        now = 25*HOUR+10000
        s.reset(now)
        pos(s, now, 1)
        quotes(s, now)
        before = deepcopy(s.checkpoint(now))
        pool = ImmediatePool({})
        with self.assertRaisesRegex(RuntimeError, "ponad 24h"):
            s.tick(now, pool)
        self.assertEqual(s.checkpoint(now), before)
        self.assertFalse(pool.calls)

    def test_checkpoint_rejects_wrong_cohort_bad_balance_and_bad_time(self):
        s = open_position()
        value = json.loads(json.dumps(s.checkpoint(2200)))
        with self.assertRaises(RuntimeError):
            Stream.restore([V], 3000, value)
        with self.assertRaises(RuntimeError):
            Stream.restore([U], 1000, value)
        value["books"][0]["balance"] += 10
        with self.assertRaisesRegex(RuntimeError, "nie zeruję"):
            Stream.restore([U], 3000, value)

    def test_exclusive_lock_and_atomic_invalid_save(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            with session_store(folder) as store:
                store.save({"valid": 1})
                with self.assertRaises(RuntimeError):
                    with session_store(folder):
                        self.fail("Two writers")
                with self.assertRaises(RuntimeError):
                    store.save({"invalid": float("nan")})
                self.assertEqual(store.load(), {"valid": 1})
            with session_store(folder) as store:
                self.assertEqual(store.load(), {"valid": 1})

    def test_book_failure_does_not_partially_update_other_books(self):
        s = open_position()
        before = deepcopy(s.checkpoint(2200))
        pos(s, 2300, -1)
        quotes(s, 4500)
        original = Book.adjust
        def fail(book, *args, **kwargs):
            if book.mode == RESEARCH_MODES[1]:
                raise ValueError("test failure")
            return original(book, *args, **kwargs)
        with patch.object(Book, "adjust", fail):
            with self.assertRaisesRegex(ValueError, "test failure"):
                s.tick(4500, None)
        self.assertEqual(s.checkpoint(2200), before)

    def test_funding_uses_complete_hourly_open_prices(self):
        start, end = HOUR, 2*HOUR
        def info(kind, *, coin, **kwargs):
            if kind == "fundingHistory":
                return [dict(coin=coin, time=t, fundingRate=.001) for t in (start, end)]
            return [dict(s=coin, i="15m", t=t, T=t+BAR-1, o=100+t/HOUR) for t in range(start,end+BAR,BAR)]
        with patch("market_monitor.crypto_stream.guard"), patch("market_monitor.crypto_stream.data.info", side_effect=info):
            result = funding_events(start, end, ["BTC"])
        self.assertEqual(result, {start: {"BTC": (.001, 101)}, end: {"BTC": (.001, 102)}})
        def missing(kind, **kwargs):
            return info(kind, **kwargs)[:-1]
        with patch("market_monitor.crypto_stream.guard"), patch("market_monitor.crypto_stream.data.info", side_effect=missing):
            with self.assertRaises(ValueError):
                funding_events(start, end, ["BTC"])

    def test_report_marks_stale_and_records_gap(self):
        s = open_position()
        s.reset(30000, "test")
        html = render_stream(s.snapshot(30000, "Przerwa"))
        self.assertIn("Nieaktualna wycena", html)
        self.assertIn("Przerwy w danych", html)
        self.assertIn("test", html)

    def test_source_timestamp_hole_is_detected_even_when_packet_is_fresh(self):
        s = open_position()
        pos(s, 30000, -1)
        self.assertEqual(s.gaps, 1)
        self.assertFalse(s.ready(30000))
        quotes(s, 30000)
        self.assertTrue(s.tick(30000, None))
        self.assertFalse(s.books[0].positions)
        self.assertEqual(s.books[0].trades[0]["end"], 30000)
        self.assertEqual(s.observed_ms, 2190)
        self.assertEqual(s.books[0].curve[-1][0], 30000)

    def test_raw_leaderboard_is_frozen_and_verified(self):
        rows = [dict(ethAddress="0x"+format(i, "040x"), accountValue=2000,
                     windowPerformances=[["month", dict(vlm=50000)]]) for i in range(12)]
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            archive = folder / "leaderboard.json.gz"
            with patch.object(study.data, "_read", return_value={"leaderboardRows": rows}):
                meta = study.discover(10, archive)
            self.assertTrue(study.verify_leaderboard(folder, meta))
            self.assertFalse(study.verify_leaderboard(folder, {}))
            altered = dict(meta, users=list(reversed(meta["users"])))
            with self.assertRaises(ValueError):
                study.verify_leaderboard(folder, altered)
            archive.write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                study.verify_leaderboard(folder, meta)

    def test_cli_resume_uses_frozen_cohort_not_research(self):
        with tempfile.TemporaryDirectory() as name:
            home = Path(name)
            folder = home / "perps" / "perps-v1"
            with session_store(folder):
                pass
            study.save(folder / "selection.json", [U])
            with patch.object(study, "HOME", home), patch.object(study, "guard"), patch.object(
                    study, "study", side_effect=AssertionError("historical replay")), patch(
                    "market_monitor.crypto_stream.watch") as watch:
                self.assertEqual(study.main(["--stream"]), 0)
                watch.assert_called_once_with([U], folder)

    def test_first_new_snapshot_is_baseline_not_trade(self):
        s = Stream([U], 0)
        pos(s, 10, 0)
        pos(s, 20, 1)
        quotes(s, 2500)
        self.assertTrue(s.tick(2500, None))
        self.assertTrue(all(not b.positions for b in s.books))


if __name__ == "__main__":
    unittest.main()
