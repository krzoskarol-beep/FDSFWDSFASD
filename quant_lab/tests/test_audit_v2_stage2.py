"""AUDIT V2, etap 2: realizacja na księgach L2 — pokrycie weryfikacji, tryb forward na księgach, dostawcy danych."""
import math

from quant_lab import db, l2
from quant_lab.config import TRADABLE


def _fill(conn, fid, seq, sym, ts, side="buy", qty=0.1, price=100.0, sid="S1"):
    conn.execute("INSERT INTO fills(fill_id, seq, order_id, decision_id, strategy_id, ts, symbol, side, qty, price, "
                 "ref_price, fee, slippage_cost, partial, reason, prev_hash, hash, created_at, quality) "
                 "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (fid, seq, None, None, sid, ts, sym, side, qty, price, price, 0.01, 0.0, 0, "t", "x", f"h{seq}",
                  db.now_iso(), "MODEL_HIST"))


def test_l2_coverage_reports_causes_without_backfill(tmp_path):
    """Pkt 7: odsetek wykonań zweryfikowanych L2 i przyczyny braków; nic nie jest dosztukowane."""
    conn = db.connect(tmp_path / "c.sqlite")
    l2.ensure_schema(conn)
    t0 = 1_800_000_000
    l2.store_snapshot(conn, "binance", "BTC", [[99.0, 5.0]], [[100.0, 5.0]], ts_ms=t0 * 1000)
    l2.store_snapshot(conn, "binance", "BTC", [[99.0, 5.0]], [[100.0, 5.0]], ts_ms=(t0 + 7200) * 1000)
    _fill(conn, "F1", 1, "BTC", t0 + 60)              # porównywalne
    _fill(conn, "F2", 2, "BTC", t0 - 4 * 3600)        # przed pierwszą migawką
    _fill(conn, "F3", 3, "BTC", t0 + 3600)            # migawki istnieją, ale ±1 h > 30 min
    _fill(conn, "F4", 4, "ADA", t0 + 60)              # brak księgi ADA
    conn.commit()
    r = l2.crosscheck_fills(conn)
    cov = l2.coverage(conn)
    assert r["compared"] == 1 and r["no_snapshot_within_window"] == 3
    assert cov["fills"] == 4 and cov["verified_l2"] == 1 and math.isclose(cov["verified_pct"], 25.0)
    assert cov["causes"] == {"no_book_for_symbol": 1, "before_first_snapshot": 1, "gap_over_window": 1}
    assert conn.execute("SELECT COUNT(*) FROM l2_crosscheck").fetchone()[0] == 1     # bez dosztukowania


def test_books_collected_for_every_traded_instrument(tmp_path):
    """Pkt 7 (przyczyna): cykl zbierał księgi tylko 5 z 10 instrumentów; teraz każdy handlowany instrument
    ma co najmniej jedną giełdę z księgą."""
    import inspect

    from quant_lab import pipeline
    src = inspect.getsource(pipeline.live_extras) + inspect.getsource(pipeline)
    assert "l2.collect_books(conn, syms)" in src and "syms = list(TRADABLE)" in src
    assert "for a in CRYPTO:" in inspect.getsource(pipeline.live_extras)
    for s in TRADABLE:
        assert any(s in l2.VENUE_SYMBOLS[v] for v in l2.VENUE_SYMBOLS), s
    conn = db.connect(tmp_path / "b.sqlite")
    asked = []

    def fake_get(url, params=None):
        asked.append((url, dict(params or {})))
        return {"lastUpdateId": 1, "bids": [["99.0", "1"]], "asks": [["100.0", "1"]]}

    out = l2.collect_books(conn, list(TRADABLE), venues=("binance",), get=fake_get)
    assert set(out) == {f"binance:{s}" for s in TRADABLE}
    assert all("error" not in v for v in out.values())


# ------------------------------------------------------------------ pkt 6: tryb forward na żywych księgach L2
from quant_lab import l2_forward  # noqa: E402

T0 = 1_800_000_000


def _lab(tmp_path, n_before=1):
    conn = db.connect(tmp_path / "f.sqlite")
    l2.ensure_schema(conn)
    conn.execute("INSERT INTO strategies(strategy_id, family, params, capital, status, created_at, kind) "
                 "VALUES('M01','trend','{}',6000,'active',?, 'main')", (db.now_iso(),))
    conn.execute("INSERT INTO equity(strategy_id, ts, equity, cash, exposure, stress_equity) VALUES('M01',?,6000,6000,0,6000)",
                 (T0 - 7200,))
    for k in range(n_before):                                       # historia sprzed włączenia trybu
        _fill(conn, f"OLD{k}", k + 1, "BTC", T0 - 3600 * (k + 2), sid="M01")
    conn.commit()
    return conn


def _mfill(conn, fid, seq, ts, side="buy", qty=1.0, sym="BTC"):
    _fill(conn, fid, seq, sym, ts, side=side, qty=qty, sid="M01")
    conn.commit()


def test_l2_forward_mirrors_only_new_fills_on_first_book_after_decision(tmp_path):
    conn = _lab(tmp_path)
    assert l2_forward.start(conn) == 1                              # historia nie jest odtwarzana
    _mfill(conn, "N1", 2, T0)
    l2.store_snapshot(conn, "binance", "BTC", [[99.0, 5.0]], [[100.0, 0.4], [101.0, 5.0]], ts_ms=(T0 + 900) * 1000)
    r = l2_forward.mirror(conn, now_ms=(T0 + 1000) * 1000)
    assert r["submitted"] == 1 and r["status"] == {"filled": 1}
    o = conn.execute("SELECT * FROM paper_orders").fetchone()
    assert o["account"] == "L2-M01" and math.isclose(o["vwap"], (100 * 0.4 + 101 * 0.6) / 1.0)   # 2 poziomy
    assert math.isclose(o["fee"], o["vwap"] * 1.0 * 0.001)        # taker Binance 10 bps
    assert conn.execute("SELECT COUNT(*) FROM paper_orders WHERE idempotency_key LIKE 'l2fwd-OLD%'").fetchone()[0] == 0
    again = l2_forward.mirror(conn, now_ms=(T0 + 2000) * 1000)
    assert again["submitted"] == 0                                  # idempotentnie
    s = l2_forward.summary(conn)[0]
    assert s["filled"] == 1 and s["avg_latency_s"] == 900.0 and s["equity_model"] == 6000.0
    assert s["equity_l2"] is not None and s["equity_l2"] < 6000     # spread + prowizja


def test_l2_forward_defers_then_rejects_missing_book_and_records_reasons(tmp_path):
    conn = _lab(tmp_path, n_before=0)
    l2_forward.start(conn)
    _mfill(conn, "N1", 1, T0)
    r = l2_forward.mirror(conn, now_ms=(T0 + 60) * 1000)
    assert r["deferred"] == 1 and conn.execute("SELECT COUNT(*) FROM paper_orders").fetchone()[0] == 0
    r = l2_forward.mirror(conn, now_ms=(T0 + 3 * 3600) * 1000)     # okno minęło, księgi nie ma
    assert r["reject_reasons"] == {"no_book_after_latency": 1}
    _mfill(conn, "N2", 2, T0 + 3600, side="sell")                  # sprzedaż modelu bez pozycji L2
    l2.store_snapshot(conn, "binance", "BTC", [[99.0, 5.0]], [[100.0, 5.0]], ts_ms=(T0 + 3700) * 1000)
    r = l2_forward.mirror(conn, now_ms=(T0 + 3800) * 1000)
    assert r["reject_reasons"] == {"no_l2_position": 1}


def test_l2_forward_partial_fill_minimum_size_and_emergency_halt(tmp_path):
    conn = _lab(tmp_path, n_before=0)
    l2_forward.start(conn)
    l2.save_spec(conn, l2.Spec("binance", "BTC", 0.01, 1e-5, 1e-5, 5.0, "test"))
    l2.store_snapshot(conn, "binance", "BTC", [[99.0, 5.0]], [[100.0, 0.5]], ts_ms=(T0 + 600) * 1000)
    _mfill(conn, "P1", 1, T0, qty=2.0)                              # księga ma 0,5 BTC
    _mfill(conn, "P2", 2, T0, qty=0.01)                             # 1 USD < min 5 USD (po zużyciu poziomu: brak)
    r = l2_forward.mirror(conn, now_ms=(T0 + 700) * 1000)
    assert r["status"].get("partially_filled") == 1
    assert sum(r["reject_reasons"].values()) == 1                  # drugie: płynność zużyta / poniżej minimum
    db.set_control(conn, "halt", "1")
    _mfill(conn, "P3", 3, T0 + 3600)
    l2.store_snapshot(conn, "binance", "BTC", [[99.0, 5.0]], [[100.0, 5.0]], ts_ms=(T0 + 3700) * 1000)
    r = l2_forward.mirror(conn, now_ms=(T0 + 3800) * 1000)
    assert r["reject_reasons"] == {"emergency_halt": 1}


# ------------------------------------------------------------------ pkt 8: kontrola dostawców danych
from quant_lab import data_quality as dq, market_data as md  # noqa: E402
from quant_lab.tests.test_data_engine import FakeProv, frame  # noqa: E402


def _bars(conn, sym, ts_list, closes):
    for t, c in zip(ts_list, closes):
        conn.execute("INSERT INTO bars VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                     (sym, "1h", t, c, c * 1.001, c * 0.999, c, 10.0, 5.0, "test", db.now_iso()))
    conn.commit()


def test_freshness_anomalies_and_cross_venue_consistency(tmp_path):
    conn = db.connect(tmp_path / "q.sqlite")
    l2.ensure_schema(conn)
    now = 1_800_000_000 // 3600 * 3600
    ts = [now - 3600 * (200 - i) for i in range(200)]
    rng = __import__("numpy").random.default_rng(3)
    closes = list(100 * __import__("numpy").exp(__import__("numpy").cumsum(rng.normal(0, 0.003, 200))))
    closes[150] *= 1.6                                              # zły tick: skok i powrót, nie usuwany
    _bars(conn, "BTC", ts, closes)
    _bars(conn, "ETH", ts[:150], closes[:150])                     # ETH: ostatnia świeca sprzed 50 h
    # ruch całego rynku (−8% we wszystkich instrumentach w tej samej godzinie) nie jest błędem danych
    mk = [c * (0.92 if i >= 100 else 1.0) for i, c in enumerate(closes[:150])]
    for sym in ("XRP", "ADA", "DOGE"):
        _bars(conn, sym, ts[:150], [c * (1 + 0.0005 * j) for j, c in enumerate(mk)])
    am = dq.anomalies(conn, ["XRP", "ADA", "DOGE"])
    assert all(v["status"] == "ok" and ts[100] in v["market_moves"] for v in am.values()), am
    f = dq.freshness(conn, ["BTC", "ETH", "SOL"], now=now)
    assert f["BTC"]["status"] == "fresh" and f["ETH"]["status"] == "stale" and f["SOL"]["status"] == "missing"
    a = dq.anomalies(conn, ["BTC"])
    assert a["BTC"]["status"] == "anomaly" and ts[150] in a["BTC"]["jumps"]
    assert conn.execute("SELECT close FROM bars WHERE symbol='BTC' AND ts=?", (ts[150],)).fetchone()[0] == closes[150]
    c0 = closes[-1]
    l2.store_snapshot(conn, "binance", "BTC", [[c0 - 0.01, 1]], [[c0 + 0.01, 1]], ts_ms=now * 1000)
    l2.store_snapshot(conn, "kraken", "BTC", [[c0 * 1.02 - 0.01, 1]], [[c0 * 1.02 + 0.01, 1]], ts_ms=now * 1000 + 5000)
    cv = dq.cross_venue(conn, ["BTC", "ETH"])
    assert cv["BTC"]["status"] == "inconsistent" and cv["BTC"]["max_dev_bps"] > 190
    assert cv["ETH"]["status"] == "no_books"
    rep = dq.report(conn, ["BTC", "ETH", "SOL"], now=now)
    assert rep["status"] == "degraded" and any("ETH" in p for p in rep["problems"])
    assert conn.execute("SELECT status FROM health WHERE component='data_quality'").fetchone()[0] == "degraded"


def test_incomplete_response_logged_and_filled_from_other_provider_then_total_outage(tmp_path):
    conn = db.connect(tmp_path / "o.sqlite")
    now = 3600 * 1000
    full = list(range(now - 50 * 3600, now - 3600 + 1, 3600))
    part = FakeProv("part", {"BTC": frame(full[:20])})              # urwana odpowiedź: 20 z 50 świec
    good = FakeProv("good", {"BTC": frame(full)})
    eng = md.MarketDataEngine(conn, [part, good])
    r = eng.sync("BTC", "1h", 50 * 3600, now=now)
    assert r.provider == "part" and r.gaps_after == 0               # brak uzupełniony z drugiego dostawcy
    st = conn.execute("SELECT status FROM fetch_log WHERE provider='part' ORDER BY id LIMIT 1").fetchone()[0]
    assert st == "incomplete"
    lat = dq.api_latency(conn)
    assert lat["part"]["incomplete"] == 1 and lat["part"]["p95_ms"] is not None
    down = md.MarketDataEngine(conn, [FakeProv("x", exc=RuntimeError("HTTP 503")),
                                      FakeProv("y", exc=RuntimeError("timeout"))])
    r2 = down.sync("ETH", "1h", 50 * 3600, now=now)
    assert r2.provider is None and r2.rows == 0
    inc = conn.execute("SELECT detail FROM incidents WHERE kind='data_outage_all_providers'").fetchone()
    assert inc is not None and "ETH" in inc[0]
    assert any(o["component"] == "data:ETH:1h" for o in dq.outages(conn))
    assert conn.execute("SELECT COUNT(*) FROM bars WHERE symbol='ETH'").fetchone()[0] == 0   # bez danych zastępczych
