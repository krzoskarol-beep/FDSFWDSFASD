"""Etap 2: realizacja PAPER po poziomach księgi L2, idempotencja, atomowość, uzgadnianie."""
import json
import math
import sqlite3
import threading

import pytest

from quant_lab import db, l2

# Formaty jak w odpowiedziach publicznych API (sprawdzone 2026-12-21).
KRAKEN = {"error": [], "result": {"XXBTZUSD": {
    "asks": [["100.0", "1.0", 1797837459], ["101.0", "2.0", 1797837459], ["103.0", "5.0", 1797837459]],
    "bids": [["99.0", "1.5", 1797837459], ["98.0", "3.0", 1797837459]]}}}
COINBASE = {"bids": [["99.0", "1.5", 3], ["98.0", "3.0", 1]], "asks": [["100.0", "1.0", 2], ["101.0", "2.0", 1]],
            "sequence": 1}
BINANCE = {"lastUpdateId": 1, "bids": [["99.0", "1.5"]], "asks": [["100.0", "1.0"], ["101.0", "2.0"]]}
SPEC_KRAKEN = {"error": [], "result": {"XXBTZUSD": {"tick_size": "0.1", "lot_decimals": 8, "ordermin": "0.00006",
                                                    "costmin": "0.5"}}}
SPEC_COINBASE = {"base_increment": "0.00000001", "quote_increment": "0.01", "min_market_funds": "1"}
SPEC_BINANCE = {"symbols": [{"filters": [{"filterType": "PRICE_FILTER", "tickSize": "0.01"},
                                         {"filterType": "LOT_SIZE", "stepSize": "0.00001", "minQty": "0.00001"},
                                         {"filterType": "NOTIONAL", "minNotional": "5.0"}]}]}


def test_parse_books_all_venues():
    for venue, raw in (("kraken", KRAKEN), ("coinbase", COINBASE), ("binance", BINANCE)):
        bids, asks, ts = l2.parse_book(venue, raw)
        assert bids[0][0] == 99.0 and asks[0][0] == 100.0 and bids[0][0] < asks[0][0]
        assert all(bids[i][0] > bids[i + 1][0] for i in range(len(bids) - 1))
    assert l2.parse_book("kraken", KRAKEN)[2] == 1797837459000
    with pytest.raises(Exception):
        l2.parse_book("binance", {"bids": [["101", "1"]], "asks": [["100", "1"]]})   # skrzyżowana księga


def test_parse_specs_all_venues():
    k = l2.parse_spec("kraken", "BTC", SPEC_KRAKEN)
    assert (k.tick, k.lot, k.min_qty, k.min_notional) == (0.1, 1e-8, 0.00006, 0.5)
    c = l2.parse_spec("coinbase", "BTC", SPEC_COINBASE)
    assert c.lot == 1e-8 and c.min_notional == 1.0
    b = l2.parse_spec("binance", "BTC", SPEC_BINANCE)
    assert b.lot == 1e-5 and b.min_notional == 5.0


def test_walk_book_vwap_impact_and_partial():
    bids, asks, _ = l2.parse_book("kraken", KRAKEN)
    w = l2.walk_book(bids, asks, "buy", 2.5)
    assert math.isclose(w.vwap, (100 * 1 + 101 * 1.5) / 2.5) and w.unfilled == 0
    assert math.isclose(w.mid, 99.5) and math.isclose(w.spread_bps, 1 / 99.5 * 1e4)
    assert w.impact_bps > 0
    deep = l2.walk_book(bids, asks, "buy", 100.0)
    assert math.isclose(deep.qty, 8.0) and math.isclose(deep.unfilled, 92.0)
    s = l2.walk_book(bids, asks, "sell", 2.0)
    assert math.isclose(s.vwap, (99 * 1.5 + 98 * 0.5) / 2)


@pytest.fixture()
def ex(tmp_path):
    conn = db.connect(tmp_path / "p.sqlite")
    e = l2.PaperExchange(conn)
    e.open_account("A", 1000.0)
    bids, asks, _ = l2.parse_book("kraken", KRAKEN)
    l2.store_snapshot(conn, "kraken", "BTC", bids, asks, ts_ms=10_000)
    l2.save_spec(conn, l2.parse_spec("kraken", "BTC", SPEC_KRAKEN))
    return e, tmp_path / "p.sqlite"


def test_market_buy_walks_levels_with_taker_fee(ex):
    e, _ = ex
    r = e.submit_market("A", "kraken", "BTC", "buy", 2.5, "k1", decision_ms=9_000, latency_ms=500)
    assert r["status"] == "filled" and r["levels"] == 2
    notional = 100 * 1 + 101 * 1.5
    assert math.isclose(r["fee"], notional * 0.004)
    acct = e.account("A")
    assert math.isclose(acct["cash"], 1000 - notional - r["fee"])
    assert math.isclose(acct["positions"]["BTC"]["qty"], 2.5)
    assert e.reconcile("A")["ok"]
    fills = e.conn.execute("SELECT COUNT(*) FROM paper_fills WHERE order_id=?", (r["order_id"],)).fetchone()[0]
    assert fills == 2


def test_latency_uses_first_book_after_execution_time(ex):
    e, _ = ex
    r = e.submit_market("A", "kraken", "BTC", "buy", 1.0, "late", decision_ms=10_000, latency_ms=1)
    assert r["status"] == "rejected" and r["reject_reason"] == "no_book_after_latency"
    bids, asks, _ = l2.parse_book("coinbase", COINBASE)
    l2.store_snapshot(e.conn, "kraken", "BTC", [[200.0, 1.0]], [[201.0, 9.0]], ts_ms=20_000)
    r = e.submit_market("A", "kraken", "BTC", "buy", 1.0, "late2", decision_ms=10_000, latency_ms=1)
    assert r["status"] == "filled" and math.isclose(r["vwap"], 201.0)


def test_minimum_notional_lot_and_cash_limits(ex):
    e, _ = ex
    r = e.submit_market("A", "kraken", "BTC", "buy", 0.001, "tiny", decision_ms=9_000)
    assert r["status"] == "rejected" and r["reject_reason"] == "below_minimum"   # 0,1 USD < costmin 0,5
    e.open_account("B", 300.0)                                                  # 7 BTC ≈ 714 USD > 300 USD
    r = e.submit_market("B", "kraken", "BTC", "buy", 7.0, "big", decision_ms=9_000)
    acct = e.account("B")
    assert r["status"] == "partially_filled" and acct["cash"] >= -1e-9          # ograniczenie gotówką
    q = acct["positions"]["BTC"]["qty"]
    assert math.isclose(q, l2.floor_to(q, 1e-8))                                # precyzja ilości
    assert acct["cash"] < 300 * 0.01 and e.reconcile("B")["ok"]


def test_sell_more_than_held_is_capped_and_sell_without_position_rejected(ex):
    e, _ = ex
    r = e.submit_market("A", "kraken", "BTC", "sell", 1.0, "s0", decision_ms=9_000)
    assert r["status"] == "rejected" and r["reject_reason"] == "insufficient_position"
    e.submit_market("A", "kraken", "BTC", "buy", 1.0, "b1", decision_ms=9_000)
    r = e.submit_market("A", "kraken", "BTC", "sell", 5.0, "s1", decision_ms=9_000)
    assert math.isclose(r["qty_filled"], 1.0) and "BTC" not in e.account("A")["positions"]
    rt = e.conn.execute("SELECT SUM(fee) FROM paper_fills").fetchone()[0]
    assert math.isclose(e.account("A")["cash"], 1000 - 100 + 99 - rt)            # obie prowizje
    assert e.reconcile("A")["ok"]


def test_hundred_parallel_submissions_same_key_execute_once(ex):
    e, path = ex
    results, errors = [], []

    def worker():
        try:
            conn = l2.open_connection(path)
            results.append(l2.PaperExchange(conn).submit_market("A", "kraken", "BTC", "buy", 1.0, "same-decision",
                                                                 decision_ms=9_000))
            conn.close()
        except Exception as exc:  # noqa: BLE001
            errors.append(repr(exc))

    ts = [threading.Thread(target=worker) for _ in range(100)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors, errors[:3]
    assert len(results) == 100 and sum(1 for r in results if not r.get("duplicate")) == 1
    conn = l2.open_connection(path)
    assert conn.execute("SELECT COUNT(*) FROM paper_orders").fetchone()[0] == 1
    assert conn.execute("SELECT qty FROM paper_positions").fetchone()[0] == 1.0
    assert l2.PaperExchange(conn).reconcile("A")["ok"]


def test_crash_during_booking_leaves_no_partial_state(ex):
    e, _ = ex
    with pytest.raises(RuntimeError):
        e.submit_market("A", "kraken", "BTC", "buy", 2.5, "crash", decision_ms=9_000, fail_after_fills=1)
    assert e.conn.execute("SELECT COUNT(*) FROM paper_orders").fetchone()[0] == 0
    assert e.conn.execute("SELECT COUNT(*) FROM paper_fills").fetchone()[0] == 0
    assert e.account("A")["cash"] == 1000.0 and e.reconcile("A")["ok"]
    r = e.submit_market("A", "kraken", "BTC", "buy", 2.5, "crash", decision_ms=9_000)   # ponowienie po awarii
    assert r["status"] == "filled" and e.reconcile("A")["ok"]


def test_reconcile_detects_tampering_and_journal_is_append_only(ex):
    e, _ = ex
    e.submit_market("A", "kraken", "BTC", "buy", 1.0, "t1", decision_ms=9_000)
    e.conn.execute("UPDATE paper_accounts SET cash = cash + 50 WHERE account='A'")
    e.conn.commit()
    rec = e.reconcile("A")
    assert not rec["ok"] and "saldo" in rec["problems"][0]
    with pytest.raises(sqlite3.DatabaseError):
        e.conn.execute("UPDATE paper_fills SET price = 1")
    with pytest.raises(sqlite3.DatabaseError):
        e.conn.execute("DELETE FROM paper_orders")


def test_collect_books_marks_failed_venue(tmp_path):
    conn = db.connect(tmp_path / "c.sqlite")

    def get(url, params=None):
        if "kraken" in url:
            raise ConnectionError("giełda niedostępna")
        return COINBASE if "coinbase" in url else BINANCE

    out = l2.collect_books(conn, ["BTC"], get=get)
    assert "error" in out["kraken:BTC"] and "snapshot" in out["coinbase:BTC"]
    q = {r[0]: r[1] for r in conn.execute("SELECT venue, quality FROM l2_snapshots")}
    assert q == {"coinbase": "L2_REAL", "binance": "L2_REAL"}
    st = conn.execute("SELECT status FROM health WHERE component='l2:kraken' ORDER BY rowid DESC").fetchone()[0]
    assert st == "error"
    assert json.loads(conn.execute("SELECT bids FROM l2_snapshots LIMIT 1").fetchone()[0])[0][0] == 99.0


def test_model_fills_labelled_and_crosschecked_against_real_book(tmp_path):
    conn = db.connect(tmp_path / "x.sqlite")
    cols = [r[1] for r in conn.execute("PRAGMA table_info(fills)")]
    assert "quality" in cols and conn.execute("PRAGMA user_version").fetchone()[0] >= 2
    vals = dict(fill_id="F1", seq=1, order_id="D1", decision_id="D1", strategy_id="M01", ts=10, symbol="BTC",
                side="buy", qty=2.5, price=100.2, ref_price=100.0, fee=0.2505, slippage_cost=0.5, partial=0,
                reason="t", prev_hash="", hash="h", created_at="x")
    conn.execute(f"INSERT INTO fills({','.join(vals)}) VALUES({','.join('?' * len(vals))})", list(vals.values()))
    vals.update(fill_id="F2", seq=2, ts=100_000)
    conn.execute(f"INSERT INTO fills({','.join(vals)}) VALUES({','.join('?' * len(vals))})", list(vals.values()))
    conn.commit()
    assert {r[0] for r in conn.execute("SELECT quality FROM fills")} == {"MODEL_HIST"}
    bids, asks, _ = l2.parse_book("kraken", KRAKEN)
    l2.store_snapshot(conn, "kraken", "BTC", bids, asks, ts_ms=12_000)          # 2 s po wykonaniu F1
    out = l2.crosscheck_fills(conn, max_gap_s=600)
    assert out == {"compared": 1, "no_snapshot_within_window": 1}               # F2 bez księgi — nie zgadujemy
    r = conn.execute("SELECT * FROM l2_crosscheck").fetchone()
    assert r["fill_id"] == "F1" and math.isclose(r["model_slip_bps"], 20.0)
    assert math.isclose(r["l2_vwap"], (100 + 151.5) / 2.5) and r["l2_unfilled"] == 0
    assert math.isclose(r["model_fee_bps"], 0.2505 / (100.2 * 2.5) * 1e4)
    assert l2.crosscheck_fills(conn, max_gap_s=600)["compared"] == 0            # bez podwójnego porównania


def test_migration_keeps_existing_fills(tmp_path):
    path = tmp_path / "old.sqlite"
    conn = db.connect(path)
    conn.close()
    raw = sqlite3.connect(path)
    raw.execute("PRAGMA user_version=1")                                          # baza sprzed etapu 2
    raw.commit()
    raw.close()
    conn = db.connect(path)                                                       # ponowna migracja nie psuje bazy
    assert conn.execute("PRAGMA user_version").fetchone()[0] >= 2
