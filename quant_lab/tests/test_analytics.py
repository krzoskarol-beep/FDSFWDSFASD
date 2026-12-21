import json
import math
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from quant_lab import agents, allocation, db, detectors as det, guard, health, macro, metrics, ml, news


# ------------------------------------------------------------------ detektory
def test_scores_bounded_and_documented(ctx):
    for x in (ctx.opp, ctx.manip):
        v = x.to_numpy()
        v = v[np.isfinite(v)]
        assert v.min() >= 0 and v.max() <= 100
    c = ctx.crash.dropna()
    assert c.between(0, 100).all()
    assert ctx.opp_missing  # brakujące źródła są nazwane, nie zmyślone
    assert all("BRAK" in v or "brak" in v or v for v in ctx.opp_missing.values())


def test_crash_levels():
    assert [det.crash_level(x) for x in (0, 20, 21, 45, 61, 81, 100)] == [
        "niskie", "niskie", "umiarkowane", "podwyższone", "wysokie", "krytyczne", "krytyczne"]


def test_calibration_score_not_probability(ctx):
    cal = det.calibrate(ctx.opp, ctx.close, horizon=24, end=int(ctx.index[-1]))
    assert {"hit_rate", "ci_low", "ci_high", "n", "base_rate"} <= set(cal.columns)
    assert "nie prawdopodobieństwo" in det.Opportunity.note
    k = len(ctx.index) - 1
    o = det.describe_opportunity("BTC", ctx.index[k], ctx.opp, ctx.opp_components, ctx.opp_weights, ctx.opp_missing,
                                 cal, 24)
    d = o.__dict__
    for f in ("score", "components", "sources", "hit_rate", "hit_ci", "horizon", "uncertainty", "false_signal_risk"):
        assert any(f in key for key in d), f
    # kalibracja z `end` nie używa przyszłości
    cal_early = det.calibrate(ctx.opp, ctx.close, horizon=24, end=int(ctx.index[1500]))
    assert cal_early["n"].sum() < cal["n"].sum()


def test_pump_and_dump_flag():
    n = 600
    idx = pd.Index(3600 * np.arange(n))
    rng = np.random.default_rng(0)
    c = pd.DataFrame({"X": 100 * np.exp(np.cumsum(rng.normal(0, 0.003, n)))}, index=idx)
    c.iloc[500:506, 0] *= np.linspace(1.05, 1.4, 6)
    c.iloc[506:512, 0] = c.iloc[499, 0] * 1.02
    v = pd.DataFrame({"X": np.full(n, 1000.0)}, index=idx)
    v.iloc[500:506] = 40000
    flags = det.manipulation_flags(c, c * 1.002, c * 0.998, c, v)
    s = det.manipulation_score(flags)
    assert flags["pump_and_dump"]["X"].iloc[512] == 1.0 and s["X"].iloc[512] >= 30
    assert flags["pump_and_dump"]["X"].iloc[:490].sum() == 0


def test_crash_threshold_validation(ctx):
    v = det.validate_crash_thresholds(ctx.crash, ctx.close)
    assert list(v["threshold"]) == [20, 40, 60, 80]
    assert {"precision", "recall", "false_alarm_rate", "base_rate"} <= set(v.columns)


# ------------------------------------------------------------------ makro
def test_granger_detects_planted_lead_and_bonferroni():
    rng = np.random.default_rng(1)
    n = 1500
    a = rng.normal(0, 1, n)
    b = 0.5 * np.r_[0, a[:-1]] + rng.normal(0, 1, n)
    noise = rng.normal(0, 1, n)
    r = pd.DataFrame({"A": a, "B": b, "N": noise})
    ll = macro.lead_lag(r, lags=(1, 2))
    hit = ll[(ll.leader == "A") & (ll.follower == "B") & (ll.lag == 1)].iloc[0]
    assert hit.confirmed and hit.p < 1e-6
    assert not ll[(ll.leader == "N")]["confirmed"].any()
    assert ll["alpha_bonferroni"].iloc[0] == pytest.approx(0.05 / (6 * 2))


def test_regime_and_rotation():
    app = pd.Series([2.0, 0.0, -2.0, -0.2])
    crash = pd.Series([0.0, 0.0, 0.0, 85.0])
    lab = macro.regime(app, crash=crash)
    assert lab.iloc[0] == "risk_on" and lab.iloc[2] in ("risk_off", "defensive") and lab.iloc[3] == "defensive"


# ------------------------------------------------------------------ wiadomości
RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
<item><title>SEC approves spot bitcoin ETF applications</title><link>https://x/1</link>
<pubDate>Wed, 10 Jan 2024 21:00:00 GMT</pubDate></item>
<item><title>Federal Reserve holds rates steady</title><link>https://x/2</link>
<pubDate>Wed, 31 Jan 2024 19:00:00 GMT</pubDate></item>
<item><title>no date</title></item></channel></rss>"""
ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>CFTC charges exchange with fraud</title>
<link href="https://y/1"/><updated>2024-02-01T12:00:00Z</updated></entry></feed>"""


def test_parse_classify_sentiment_novelty():
    items = news.parse_feed(RSS, "sec") + news.parse_feed(ATOM, "cftc")
    assert len(items) == 3 and items[0]["published_at"] == datetime(2024, 1, 10, 21, tzinfo=timezone.utc)
    cat, assets = news.classify(items[0]["title"])
    assert cat != "other" and "BTC" in assets
    assert news.sentiment(items[0]["title"]) > 0 and news.sentiment(items[2]["title"]) < 0
    assert news.novelty("SEC approves spot bitcoin ETF", ["SEC approves spot bitcoin ETF"]) == 0
    with pytest.raises(Exception):
        news.parse_feed(b"<html><body>x</body></html>", "bad")


def test_parse_treasury_json_index():
    raw = b'{"category":"press-releases","items":[{"datetime":"2026-12-18T19:00:00Z","title":"Treasury Sanctions Network ",' \
          b'"url":"/news/press-releases/sb0718/"},{"title":"bez daty"}]}'
    items = news.parse_feed(raw, "treasury")
    assert len(items) == 1 and items[0]["title"] == "Treasury Sanctions Network"
    assert items[0]["url"] == "https://home.treasury.gov/news/press-releases/sb0718/"
    assert items[0]["published_at"] == datetime(2026, 12, 18, 19, tzinfo=timezone.utc)
    with pytest.raises(ValueError):
        news.parse_feed(b'{"x": 1}', "treasury")


def test_news_known_only_after_detection(tmp_path):
    conn = db.connect(tmp_path / "n.sqlite")
    items = news.parse_feed(RSS, "sec")
    det_at = datetime(2024, 1, 10, 23, tzinfo=timezone.utc)
    assert news.ingest(conn, items[:1], 0.9, detected_at=det_at, price_lookup=lambda s, a, b: 0.02) == 1
    assert news.ingest(conn, items[:1], 0.9, detected_at=det_at) == 0  # bez duplikatów
    row = conn.execute("SELECT * FROM news").fetchone()
    assert row["already_priced"] == pytest.approx(0.02)
    idx = pd.Index(int(datetime(2024, 1, 10, 20, tzinfo=timezone.utc).timestamp()) + 3600 * np.arange(6))
    p = news.sentiment_panel(conn, idx, ["BTC", "ETH"])
    assert (p["BTC"].iloc[:3] == 0).all() and p["BTC"].iloc[3] > 0  # 20,21,22 → 0; od 23:00 znane


def test_impact_and_learning(tmp_path):
    conn = db.connect(tmp_path / "n.sqlite")
    base = datetime(2024, 1, 1, tzinfo=timezone.utc)
    items = [{"source": "sec", "url": f"u{i}", "title": f"SEC approves crypto ETF filing number{i}",
              "published_at": base + timedelta(days=i)} for i in range(30)]
    news.ingest(conn, items, 0.9, detected_at=base + timedelta(days=40))
    n = news.measure_impact(conn, lambda s, t: 100.0 * (1.01 if t > 0 and (t - base.timestamp()) % 86400 else 1.0))
    assert n > 0
    assert conn.execute("SELECT COUNT(DISTINCT horizon) FROM news_impact").fetchone()[0] == len(news.HORIZONS)
    assert news.measure_impact(conn, lambda s, t: 100.0) == 0  # zapis jednokrotny
    lr = news.learn(conn, min_n=20)
    assert {"category", "horizon", "n", "t", "repeatable"} <= set(lr.columns)


# ------------------------------------------------------------------ alokacja
def corr_rets(n=800, k=6, rho=0.95, seed=2):
    rng = np.random.default_rng(seed)
    m = rng.normal(0, 0.01, n)
    return pd.DataFrame({f"A{i}": rho * m + math.sqrt(1 - rho ** 2) * rng.normal(0, 0.01, n) for i in range(k)})


@pytest.mark.parametrize("method", allocation.METHODS)
def test_allocation_methods_valid(method):
    r = corr_rets(rho=0.3)
    w = allocation.allocate(method, r, quality=pd.Series(np.linspace(0.1, 0.6, 6), index=r.columns), max_weight=0.35)
    assert (w >= -1e-12).all() and w.sum() <= 1 + 1e-9 and (w <= 0.35 + 1e-9).all()


def test_correlated_assets_are_not_independent_bets():
    hi, lo = corr_rets(rho=0.95), corr_rets(rho=0.0)
    assert allocation.effective_n(hi.corr().to_numpy()) < 1.5
    assert allocation.effective_n(lo.corr().to_numpy()) > 5
    w = np.full(6, 1 / 6)
    assert allocation.effective_bets(w, hi.cov().to_numpy()) < 1.5
    assert allocation.effective_bets(w, lo.cov().to_numpy()) > 5
    W = pd.DataFrame([[0.3, 0.3, 0.3, 0.1]], columns=["ETH", "SOL", "ADA", "BTC"])
    capped = allocation.cap_frame(W, {"ETH": "l1", "SOL": "l1", "ADA": "l1", "BTC": "sov"}, 0.6)
    assert capped[["ETH", "SOL", "ADA"]].sum(axis=1).iloc[0] == pytest.approx(0.6)


def test_sector_caps_and_rebalance_cost_gate():
    w = allocation.apply_sector_caps({"BTC": 0.4, "ETH": 0.4, "DOGE": 0.2}, {"BTC": "l1", "ETH": "l1", "DOGE": "meme"}, 0.6)
    assert w["BTC"] + w["ETH"] <= 0.6 + 1e-9
    cur = pd.Series({"A": 0.5, "B": 0.5})
    new = pd.Series({"A": 0.52, "B": 0.48})
    ok, info = allocation.rebalance_decision(cur, new, pd.Series({"A": 0.0, "B": 0.0}), np.eye(2) * 1e-4, 10, 24)
    assert not ok and info["cost"] > 0


# ------------------------------------------------------------------ agenci
def test_twelve_agents_votes_and_veto(ctx):
    assert len(agents.AGENTS) == 12
    k = len(ctx.index) - 1
    votes = agents.votes_at(ctx, k, "BTC")
    assert len(votes) == 12
    for v in votes:
        assert v.action in ("BUY", "SELL", "HOLD", "ABSTAIN") and 0 <= v.confidence <= 1
        assert v.sources and isinstance(v.evidence, dict)
    import dataclasses
    hot = dataclasses.replace(ctx, crash=pd.Series(95.0, index=ctx.index), cache={})
    cons, veto, w = agents.consensus(hot)
    assert veto.iloc[-1].all()
    rm = [v for v in agents.votes_at(hot, k, "BTC") if v.agent == "06_risk_manager"][0]
    assert rm.veto and rm.action == "SELL"


def test_agent_weights_use_only_known_outcomes(ctx):
    sc = agents.all_scores(ctx)
    w_full = agents.oos_weights(sc, ctx.close)
    k = 1500
    w_cut = agents.oos_weights({a: s.iloc[:k] for a, s in sc.items()}, ctx.close.iloc[:k])
    for a in w_cut:
        assert np.allclose(w_cut[a].to_numpy(), w_full[a].iloc[:k].to_numpy())
    dep = agents.dependency_adjust(sc, w_full)
    for a in dep:
        assert (dep[a] <= w_full[a] + 1e-12).all()


# ------------------------------------------------------------------ metryki
def test_deflated_sharpe_penalizes_many_trials():
    rng = np.random.default_rng(3)
    r = rng.normal(0.0004, 0.01, 3000)
    d1 = metrics.deflated_sharpe(r, 1)["dsr"]
    d100 = metrics.deflated_sharpe(r, 100)["dsr"]
    d1000 = metrics.deflated_sharpe(r, 1000)["dsr"]
    assert d1 > d100 > d1000
    assert metrics.max_drawdown([100, 120, 90, 130]) == pytest.approx(0.25)
    assert metrics.profit_factor([10, -5, 5]) == pytest.approx(3.0)
    assert math.isfinite(metrics.min_track_record(r))


# ------------------------------------------------------------------ ML
def test_walk_forward_no_future_training(ctx, tmp_path):
    conn = db.connect(tmp_path / "m.sqlite")
    res = ml.walk_forward(ctx.close, ctx.volume, ctx.taker_buy, kind="logistic", horizon=24, retrain_every=500,
                          min_train=4000, conn=conn, name="t")
    assert res.models and all(m.get("n_train", 0) > 0 or m["status"] == "rolled_back" for m in res.models)
    first_t = res.models[0]["t"]
    assert res.proba.loc[:first_t - 1].isna().all().all()  # brak prognoz przed pierwszym treningiem
    # dopisanie przyszłości nie zmienia prognoz z przeszłości
    k = 2000
    cut = ml.walk_forward(ctx.close.iloc[:k], ctx.volume.iloc[:k], ctx.taker_buy.iloc[:k], kind="logistic",
                          horizon=24, retrain_every=500, min_train=4000)
    a, b = cut.proba.iloc[:k], res.proba.iloc[:k]
    m = a.notna() & b.notna()
    mm = m.to_numpy()
    assert mm.sum() > 0 and np.allclose(a.to_numpy()[mm], b.to_numpy()[mm])
    v = conn.execute("SELECT MAX(version) FROM models WHERE name='t'").fetchone()[0]
    ml.register(conn, "t", v + 1, {"status": "active"})
    assert ml.rollback(conn, "t") == f"t-v{v}"
    assert conn.execute("SELECT kind FROM incidents").fetchone()[0] == "model_rollback"
    # pełna historia wersji do rejestru, ostatnia aktywna zapisana na dysk
    n = ml.register_history(conn, "h", res, tmp_path / "models")
    rows = conn.execute("SELECT version, status, path FROM models WHERE name='h' ORDER BY version").fetchall()
    assert n == len(res.models) == len(rows) and any(r["path"] for r in rows)
    assert len(list((tmp_path / "models").glob("h-v*.pkl"))) == 1
    ml.register_history(conn, "h", res)  # ponowny przebieg dopisuje, nie nadpisuje
    assert conn.execute("SELECT COUNT(*) FROM models WHERE name='h'").fetchone()[0] == 2 * len(rows)


# ------------------------------------------------------------------ zabezpieczenia
def test_guard_rejects_loosening_without_human(tmp_path, monkeypatch):
    lim = json.loads(guard.LIMITS_FILE.read_text())
    assert guard.load_limits() == lim and not guard.loosened(lim)
    loose = dict(lim, max_position_weight=0.9)
    p = tmp_path / "l.json"
    p.write_text(json.dumps(loose))
    with pytest.raises(guard.GuardViolation):
        guard.load_limits(p, tmp_path / "none.json")
    tight = dict(lim, max_position_weight=0.2)
    p.write_text(json.dumps(tight))
    assert guard.load_limits(p, tmp_path / "none.json")["max_position_weight"] == 0.2  # zaostrzenie wolno
    monkeypatch.setenv("CI", "1")
    with pytest.raises(guard.GuardViolation):
        guard.write_approval(loose, "ai", tmp_path / "a.json")
    no = dict(lim)
    no.pop("crash_block_buys_at")
    p.write_text(json.dumps(no))
    with pytest.raises(guard.GuardViolation):  # usunięcie limitu = poluzowanie
        guard.load_limits(p, tmp_path / "none.json")


def test_watchdog_restarts_hung_task(tmp_path):
    conn = db.connect(tmp_path / "w.sqlite")
    calls = []

    def task():
        calls.append(1)
        if len(calls) == 1:
            time.sleep(2)
        return "ok"
    assert health.watchdog(task, 0.3, retries=1, conn=conn, name="t") == "ok"
    assert conn.execute("SELECT kind FROM incidents").fetchone()[0] == "hung_task"
    with pytest.raises(health.TimeoutExpired):
        health.watchdog(lambda: time.sleep(1), 0.1, retries=0)
    m = health.system_metrics()
    assert {"rss_mb", "disk_free_gb", "cpu_load1"} & set(m)


def test_no_live_trading_code():
    """Laboratorium nie zawiera ścieżki do prawdziwego handlu: brak kluczy, podpisów i punktów składania zleceń."""
    import pathlib
    import re
    pkg = pathlib.Path(__file__).resolve().parents[1]
    bad = re.compile(r"api[_-]?secret|X-MBX-APIKEY|CB-ACCESS-SIGN|/api/v3/order|/orders\b|hmac\.new|private/AddOrder",
                     re.I)
    hits = [f"{p.name}:{i}" for p in pkg.rglob("*.py") if "tests" not in p.parts
            for i, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if bad.search(ln)]
    assert not hits, hits


def test_live_components_aligned_to_known_time(tmp_path):
    from quant_lab import live_signals
    conn = db.connect(tmp_path / "l.sqlite")
    t0 = 1_700_000_000 // 3600 * 3600
    idx = pd.Index(t0 + 3600 * np.arange(60))
    for k in range(40):  # migawki co godzinę, 10 minut po pełnej godzinie
        ts = t0 + 3600 * k + 600
        conn.execute("INSERT INTO derivatives VALUES(?,?,?,?,?,?,?)", (ts, "BTC", "kraken_futures", 1e-5 * (k % 5),
                                                                       1000 + 10 * k, None, None))
        conn.execute("INSERT INTO book_snapshots(ts,symbol,source,bid,ask,bid_depth_usd,ask_depth_usd,levels) "
                     "VALUES(?,?,?,?,?,?,?,?)", (ts, "BTC", "coinbase", 100, 100.1, 1e6 + k, 1e6, 100))
    weeks = [t0 - 7 * 86400 * (60 - i) for i in range(60)]
    conn.execute("CREATE TABLE IF NOT EXISTS dev_activity(repo TEXT, symbol TEXT, week_ts INTEGER, commits INTEGER, "
                 "fetched_at TEXT, PRIMARY KEY(repo, week_ts))")
    for i, w in enumerate(weeks):
        conn.execute("INSERT INTO dev_activity VALUES(?,?,?,?,?)", ("r", "BTC", w, 20 + i % 7, "x"))
    opp, crash = live_signals.components(conn, idx, ["BTC", "ETH"])
    f = opp["funding_rate"]["BTC"]
    # migawka z t0+600 znana dopiero na zamknięciu świecy t0+3600 → pierwsza wartość w indeksie t0+3600
    assert pd.isna(f.loc[t0]) and pd.notna(f.loc[t0 + 3 * 3600])
    assert opp["funding_rate"]["ETH"].isna().all()
    assert "orderbook_depth_change" in opp and "developer_activity" in opp and "derivatives_anomaly" in crash
    v = opp["developer_activity"]["BTC"].dropna()
    assert len(v) and v.between(0, 1).all()
    # obcięcie danych w czasie nie zmienia wcześniejszych wartości
    conn.execute("DELETE FROM derivatives WHERE ts > ?", (t0 + 20 * 3600,))
    opp2, _ = live_signals.components(conn, idx, ["BTC", "ETH"])
    a, b = opp["funding_rate"]["BTC"].loc[:t0 + 19 * 3600], opp2["funding_rate"]["BTC"].loc[:t0 + 19 * 3600]
    assert np.allclose(a.fillna(-1), b.fillna(-1))


def test_model_replaced_when_live_accuracy_collapses():
    """Zmiana reżimu w połowie danych: obecny model jest oceniany na okresie, w którym był używany, więc
    po załamaniu jego trafności zostaje zastąpiony — jednorazowy dobry wynik nie utrwala modelu."""
    rng = np.random.default_rng(1)
    n, syms = 24 * 400, ["A", "B", "C", "D"]
    idx = pd.Index(1_600_000_000 + 3600 * np.arange(n))
    close = {}
    for s in syms:
        d = np.empty(n // 24)
        d[0] = 1
        for k in range(1, len(d)):
            keep = rng.random() < 0.85
            same = (k < len(d) // 2) == keep
            d[k] = d[k - 1] if same else -d[k - 1]
        close[s] = 100 * np.exp(np.cumsum(np.repeat(d, 24) * 0.002 + rng.normal(0, 0.002, n)))
    close = pd.DataFrame(close, index=idx)
    vol = pd.DataFrame(rng.lognormal(7, 0.3, (n, len(syms))), index=idx, columns=syms)
    res = ml.walk_forward(close, vol, None, kind="logistic", horizon=24, retrain_every=480, min_train=4000)
    flip_t = idx[n // 2]
    replaced = [m for m in res.models if m["status"] == "active" and m.get("replaced_live_auc") is not None
                and m["replaced_live_auc"] < 0.5]
    assert replaced and replaced[0]["t"] > flip_t
    assert max(m.get("version", 0) for m in res.models if m["t"] > flip_t) > replaced[0]["version"] - 1
