"""Cykle pracy laboratorium: synchronizacja danych, detektory, krok forward, audyt, kopie, raport, ewolucja."""
from __future__ import annotations

import json
import logging
import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import (validation, auditor, counterfactual, dashboard, db, detectors, evolution, health, lab, macro, market_data,
               readiness, report)
from . import data_quality, decision_log, investor_rank, l2, l2_forward, live_signals, ml_ops, sources
from . import news as newsmod
from .config import BY_SYMBOL, CRYPTO, MACRO, OUT_DIR, STABLE, TRADABLE, Paths
from .timegrid import forward_min

log = logging.getLogger("quant_lab")
DAY = 86400


def setup_logging(paths: Paths) -> None:
    paths.ensure()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(paths.logs / "quant_lab.log")])


def sync_data(conn, hourly_days: int = 730, with_intraday: bool = True, with_macro: bool = True,
              symbols: list[str] | None = None, providers=None) -> dict:
    eng = market_data.MarketDataEngine(conn, providers)
    out = {}
    syms = symbols or TRADABLE
    db_path = conn.execute("PRAGMA database_list").fetchone()[2]

    def watched_sync(sym: str, iv: str, lookback: int):
        # Zadanie pod nadzorem działa w osobnym wątku: własne połączenie SQLite (połączenia nie są
        # współdzielone między wątkami), wspólny stan dostawców i licznik pobrań.
        c = db.connect(db_path)
        try:
            e2 = market_data.MarketDataEngine(c, eng.providers)
            e2.disabled, e2.fetch_count = eng.disabled, eng.fetch_count
            return e2.sync(sym, iv, lookback)
        finally:
            c.close()

    for s in syms:
        r = health.watchdog(watched_sync, 600, 1, conn, f"sync:{s}:1h", s, "1h", hourly_days * DAY)
        out[f"{s}:1h"] = {"provider": r.provider, "rows": r.rows, "gaps": r.gaps_after, "errors": r.errors[:3]}
    if with_intraday:
        for s in syms[:5]:
            for iv, days in (("5m", 5), ("1m", 1)):
                try:
                    r = eng.sync(s, iv, days * DAY)
                    out[f"{s}:{iv}"] = {"provider": r.provider, "rows": r.rows, "errors": r.errors[:2]}
                except Exception as e:  # noqa: BLE001
                    out[f"{s}:{iv}"] = {"error": str(e)[:200]}
    if with_macro:
        for a in MACRO + STABLE:
            r = eng.sync(a.symbol, "1d", 5 * 365 * DAY)
            out[f"{a.symbol}:1d"] = {"provider": r.provider, "rows": r.rows, "errors": r.errors[:2]}
        for a in STABLE:
            r = eng.sync(a.symbol, "1h", 60 * DAY)
            out[f"{a.symbol}:1h"] = {"provider": r.provider, "rows": r.rows, "errors": r.errors[:2]}
    out["_fetch_count"] = {f"{k[0]}:{k[1]}": v for k, v in eng.fetch_count.items()}
    return out


def investor_rank_daily(conn, now: float | None = None, rank=None) -> dict:
    """AUDIT V2 pkt 21: ranking raz na dobę. Znacznik ustawiany także po nieudanej próbie, żeby awaria API nie
    powodowała 120 zapytań w każdym cyklu."""
    now = time.time() if now is None else now
    last = float(db.get_meta(conn, "investor_rank_last", 0) or 0)
    if now - last < 86400:
        return {"status": "skipped", "next_in_h": round((86400 - (now - last)) / 3600, 1)}
    db.set_meta(conn, "investor_rank_last", now)
    conn.commit()
    try:
        ranked = (rank or investor_rank.rank)()
        investor_rank.store(conn, ranked, int(now))
        return {"status": "ok", "ranked": len(ranked), "eligible": sum(bool(c.get("eligible")) for c in ranked)}
    except Exception as e:  # noqa: BLE001
        return {"status": "error", "error": f"{type(e).__name__}: {e}"[:200]}


def live_extras(conn) -> dict:
    """Księga zleceń i instrumenty pochodne (tylko na żywo — brak darmowej historii)."""
    out = {"books": {}, "derivatives": None}
    now = int(time.time())
    for a in CRYPTO:                                     # wszystkie handlowane (AUDIT V2 pkt 7)
        for fn, name in ((market_data.coinbase_book, "coinbase"), (market_data.binance_book, "binance")):
            try:
                b = fn(a)
                if b:
                    conn.execute("INSERT INTO book_snapshots(ts,symbol,source,bid,ask,bid_depth_usd,ask_depth_usd,"
                                 "levels) VALUES(?,?,?,?,?,?,?,?)", (now, a.symbol, name, b["bid"], b["ask"],
                                                                     b["bid_depth_usd"], b["ask_depth_usd"], b["levels"]))
                    out["books"][a.symbol] = {"source": name, "spread_bps": round(b["spread_bps"], 2)}
                    break
            except Exception as e:  # noqa: BLE001
                out["books"].setdefault(f"{a.symbol}_errors", []).append(f"{name}: {str(e)[:120]}")
    try:
        d = market_data.kraken_futures_tickers()
        for s, x in d.items():
            if s in BY_SYMBOL:
                conn.execute("INSERT OR REPLACE INTO derivatives VALUES(?,?,?,?,?,?,?)",
                             (now, s, "kraken_futures", x.get("funding_rate"), x.get("open_interest"), None, None))
        out["derivatives"] = len(d)
    except Exception as e:  # noqa: BLE001
        out["derivatives"] = f"error: {str(e)[:160]}"
    conn.commit()
    return out


def persist_detectors(conn, ctx, calib_horizon: int = 24) -> dict:
    """Zapis bieżących odczytów detektorów (ostatnia świeca) z kalibracją historyczną."""
    t = ctx.index[-1]
    pos = len(ctx.index) - 1
    cs = ctx.crash.iloc[-1]
    comps = {k: (None if pd.isna(v.iloc[-1]) else round(float(v.iloc[-1]), 3)) for k, v in ctx.crash_components.items()}
    if pd.notna(cs):
        conn.execute("INSERT OR REPLACE INTO crash_risk VALUES(?,?,?,?,?)",
                     (int(t), float(cs), detectors.crash_level(float(cs)), json.dumps(comps),
                      json.dumps(ctx.crash_missing)))
    snap = {}
    if ctx.macro_px is not None and len(ctx.macro_px.columns):
        px = ctx.macro_px.copy()
        px.index = pd.to_datetime(px.index, unit="s", utc=True)
        dpx = px.resample("1D").last()
        for s in ("BTC", "ETH", "SOL", "ADA", "AVAX", "LINK", "DOGE", "XRP", "LTC", "BNB"):
            if s in ctx.close:
                c = ctx.close[s].copy()
                c.index = pd.to_datetime(c.index, unit="s", utc=True)
                dpx[s] = c.resample("1D").last()
        snap = macro.snapshot(dpx.dropna(how="all"))
    conn.execute("INSERT OR REPLACE INTO macro_state VALUES(?,?,?,?)",
                 (int(t), str(ctx.regime_label.iloc[-1]), float(ctx.regime.iloc[-1]),
                  json.dumps(snap, default=str)))
    calib = detectors.calibrate(ctx.opp, ctx.close, horizon=calib_horizon, end=int(t))
    opps = []
    for s in ctx.symbols:
        o = detectors.describe_opportunity(s, t, ctx.opp, ctx.opp_components, ctx.opp_weights, ctx.opp_missing,
                                           calib, calib_horizon)
        if math.isfinite(o.score):
            conn.execute("INSERT INTO opportunities(ts,symbol,score,components,sources,hist_hit_rate,horizon,"
                         "uncertainty,false_signal_risk,missing) VALUES(?,?,?,?,?,?,?,?,?,?)",
                         (int(t), s, o.score, json.dumps(o.components), json.dumps(o.sources), o.hist_hit_rate,
                          o.horizon, o.uncertainty, o.false_signal_risk, json.dumps(o.missing)))
            opps.append(o)
        flags = {k: (None if pd.isna(v[s].iloc[-1]) else round(float(v[s].iloc[-1]), 3))
                 for k, v in ctx.manip_flags.items()}
        ms = ctx.manip[s].iloc[-1]
        if pd.notna(ms):
            conn.execute("INSERT INTO risk_scores(ts,symbol,score,flags,missing) VALUES(?,?,?,?,?)",
                         (int(t), s, float(ms), json.dumps(flags),
                          json.dumps([k for k, v in detectors.MANIP_FLAGS.items() if v.startswith("BRAK")])))
    conn.commit()
    db.set_meta(conn, "opportunity_calibration", calib.to_dict("records"))
    conn.commit()
    return {"crash": None if pd.isna(cs) else round(float(cs), 1), "regime": str(ctx.regime_label.iloc[-1]),
            "top_opportunity": max(((o.symbol, o.score) for o in opps), key=lambda x: x[1], default=None)}


def add_lesson(conn, kind: str, text: str, evidence) -> None:
    day = datetime.now(timezone.utc).date().isoformat()
    if conn.execute("SELECT 1 FROM lessons WHERE kind=? AND ts LIKE ?", (kind, day + "%")).fetchone():
        return
    conn.execute("INSERT INTO lessons(ts,kind,text,evidence) VALUES(?,?,?,?)",
                 (db.now_iso(), kind, text, json.dumps(evidence, default=str)))
    conn.commit()


def lessons(conn, paths: Paths, ctx=None) -> None:
    ec = counterfactual.error_costs(paths.experiments) if paths.experiments.exists() else pd.DataFrame()
    if len(ec):
        r = ec.iloc[0]
        add_lesson(conn, "counterfactual", f"Najdroższy typ błędu (24h): {r['error_type']} — {r['count']} przypadków, "
                   f"łączny koszt {r['cost_usd']:.2f} $.", ec.to_dict("records"))
    nl = newsmod.learn(conn)
    rep = nl[nl["repeatable"]] if len(nl) else nl
    if len(nl):
        add_lesson(conn, "news", f"Wiadomości: {len(rep)} z {len(nl)} kombinacji kategoria×horyzont ma powtarzalny "
                   "wpływ (|t|>2, n≥20, zgodny znak w obu połowach).", nl.to_dict("records")[:30])
    pe = db.get_meta(conn, "protection_experiment")
    if pe:
        df = pd.DataFrame(pe)
        g = df.groupby("variant")[["net_return", "max_drawdown"]].mean().sort_values("max_drawdown")
        add_lesson(conn, "protection", f"Ochrona zysku: najmniejsze średnie obsunięcie daje wariant {g.index[0]} "
                   f"({100 * g.iloc[0]['max_drawdown']:.1f}%, wynik {100 * g.iloc[0]['net_return']:+.1f}%).",
                   g.reset_index().to_dict("records"))
    ct = db.get_meta(conn, "crash_validation")
    if ct:
        df = pd.DataFrame(ct)
        best = df.loc[df["precision"].fillna(0).idxmax()]
        add_lesson(conn, "crash", f"Crash Risk: próg {best['threshold']:.0f} ma precyzję "
                   f"{100 * (best['precision'] or 0):.0f}% przy {int(best['alarms'])} alarmach (bazowo "
                   f"{100 * best['base_rate']:.1f}% świec przed spadkiem ≥10%/72h).", ct)
    ll = db.get_meta(conn, "lead_lag")
    if ll:
        conf = [x for x in ll if x.get("confirmed")]
        add_lesson(conn, "lead_lag", f"Wyprzedzanie: {len(conf)} potwierdzonych zależności z {len(ll)} testów "
                   "(Granger, Bonferroni, dwie niezależne połowy).", conf[:20])


def research_tasks(conn, paths: Paths, ctx) -> dict:
    """Zadania badawcze uruchamiane raz dziennie: walidacja progów Crash Risk, wyprzedzanie, reakcje portfela."""
    out = {}
    val = detectors.validate_crash_thresholds(ctx.crash, ctx.close)
    db.set_meta(conn, "crash_validation", val.to_dict("records"))
    out["crash_validation"] = val.to_dict("records")
    if ctx.macro_px is not None:
        px = ctx.macro_px.copy()
        for s in ("BTC", "ETH"):
            px[s] = ctx.close[s]
        px.index = pd.to_datetime(px.index, unit="s", utc=True)
        d = np.log(px.resample("1D").last().dropna(how="all")).diff().dropna(how="all")
        cols = [c for c in ["BTC", "ETH", "SPX", "NDX", "VIX", "DXY", "GOLD", "OIL", "TLT", "TNX"] if c in d]
        pairs = [(a, b) for a in cols for b in cols if a != b and ("BTC" in (a, b) or "ETH" in (a, b))]
        ll = macro.lead_lag(d[cols], pairs=pairs)
        db.set_meta(conn, "lead_lag", ll.to_dict("records"))
        out["lead_lag_confirmed"] = int(ll["confirmed"].sum()) if len(ll) else 0
    out["dev_activity"] = live_signals.fetch_dev_activity(conn)
    out["crash_policies"] = crash_policy_test(ctx)
    db.set_meta(conn, "crash_policies", out["crash_policies"])
    conn.commit()
    return out


def crash_policy_test(ctx, threshold: float = 61) -> list[dict]:
    """Reakcje portfela papierowego na Crash Risk (rozdz. 31), łącznie z fałszywymi alarmami i kosztem
    utraconych okazji. Portfel bazowy: równe wagi krypto, rebalans co 24h."""
    r = ctx.close.pct_change().fillna(0).mean(axis=1).to_numpy()
    s = ctx.crash.shift(1).to_numpy()            # decyzja na podstawie odczytu z poprzedniej świecy
    alarm = np.nan_to_num(s) >= threshold
    idx = np.exp(np.cumsum(np.log1p(r)))
    fut = forward_min(pd.Series(idx, index=ctx.close.index), 72).to_numpy()   # czas rzeczywisty (P0-3)
    crash_ahead = (fut / idx - 1) <= -0.10
    policies = {"brak reakcji": np.ones_like(r), "blokada zakupów": None, "zmniejszenie ekspozycji 50%":
                np.where(alarm, 0.5, 1.0), "zwiększenie gotówki do 75%": np.where(alarm, 0.25, 1.0),
                "całkowite zamknięcie": np.where(alarm, 0.0, 1.0)}
    # blokada zakupów: ekspozycja nie rośnie w alarmie (spada wraz z ceną, odtwarzana po alarmie)
    e = np.ones_like(r)
    for i in range(1, len(r)):
        e[i] = e[i - 1] if alarm[i] else 1.0
    policies["blokada zakupów"] = e
    # podniesienie poziomów ochronnych: trailing 5% w alarmie, poza alarmem pełna ekspozycja
    tr = np.ones_like(r)
    peak = 1.0
    for i in range(1, len(r)):
        if alarm[i]:
            peak = max(peak, idx[i - 1])
            tr[i] = 0.0 if idx[i - 1] < peak * 0.95 else 1.0
        else:
            peak = idx[i - 1]
            tr[i] = 1.0
    policies["podniesienie poziomów ochronnych"] = tr
    out = []
    n_false = int((alarm & ~crash_ahead).sum())
    for name, expo in policies.items():
        pr = expo * r - np.abs(np.diff(np.r_[1.0, expo])) * 0.0012
        eq = np.exp(np.cumsum(np.log1p(pr)))
        missed = float(np.sum(np.where(alarm & ~crash_ahead, (1 - expo) * np.clip(r, 0, None), 0.0)))
        out.append({"policy": name, "net_return": float(eq[-1] - 1), "max_drawdown": float(np.max(1 - eq / np.maximum.accumulate(eq))),
                    "alarm_bars": int(alarm.sum()), "false_alarm_bars": n_false,
                    "missed_upside_from_false_alarms": missed})
    return out


def hourly(paths: Paths, sync: bool = True, ws_seconds: float = 0, extras: bool = False, news_fetch: bool = False,
           do_backup: bool = False, force_report: bool = False, evolve: bool = True) -> dict:
    paths.ensure()
    conn = db.connect(paths.db)
    summary: dict = {"started": db.now_iso()}
    lock = paths.base / "run.lock"
    if lock.exists():
        info = lock.read_text()
        db.incident(conn, "restart_recovery", "medium", {"stale_lock": info},
                    cause="poprzedni przebieg nie zakończył się (restart, awaria)",
                    resolution="wznowienie od zapisanego stanu strategii (bez ponownego liczenia historii)")
        _t = time.time()
        log.info("etap %s: start", "recovered_from")
        summary["recovered_from"] = info
    lock.write_text(json.dumps({"pid": os.getpid(), "started": summary["started"]}))
    try:
        lab.init_population(conn)
        if sync:
            _t = time.time()
            log.info("etap %s: start", "sync")
            summary["sync"] = sync_data(conn)
            log.info("etap %s: koniec (%.1f s) %s", "sync", time.time() - _t, str(summary["sync"])[:300])
        if ws_seconds:
            summary["ws"] = []
            for prov in ("coinbase", "binance", "kraken"):
                try:
                    r = market_data.ws_capture(conn, prov, CRYPTO[:5], seconds=ws_seconds)
                    summary["ws"].append(r)
                    if r["messages"]:
                        break
                except Exception as e:  # noqa: BLE001
                    summary["ws"].append({"provider": prov, "error": str(e)[:200]})
        if extras:
            _t = time.time()
            log.info("etap %s: start", "extras")
            summary["extras"] = live_extras(conn)
            # AUDIT V2 pkt 7: księgi dla WSZYSTKICH instrumentów handlowanych przez laboratorium (wcześniej 5 z 10,
            # więc wykonania ADA/DOGE/AVAX/LINK/LTC nie miały z czym być porównane)
            syms = list(TRADABLE)
            summary["extras"]["l2"] = {k: v.get("error", "ok") for k, v in l2.collect_books(conn, syms).items()}
            oldest = conn.execute("SELECT MIN(fetched_at) FROM instrument_specs").fetchone()[0]
            if not oldest or oldest[:10] < db.now_iso()[:10]:              # parametry instrumentów: raz na dobę
                summary["extras"]["specs"] = l2.refresh_specs(conn, syms)
            # etap 6: źródła informacji (stan każdego źródła zapisany — niedostępne oznaczone z przyczyną)
            try:
                src = sources.collect(conn)
                summary["extras"]["sources"] = {k: v["status"] for k, v in src.items()}
                bad = [k for k, v in src.items() if v["status"] == "format_error"]
                db.health(conn, "sources", "error" if bad else "ok", {"format_error": bad})
            except Exception as e:  # noqa: BLE001
                summary["extras"]["sources"] = {"error": f"{type(e).__name__}: {e}"[:200]}
                db.health(conn, "sources", "error", summary["extras"]["sources"])
            # AUDIT V2 pkt 21: ranking śledzonych inwestorów (raz na dobę; analiza, bez kopiowania)
            summary["extras"]["investor_rank"] = investor_rank_daily(conn)
            log.info("etap %s: koniec (%.1f s) %s", "extras", time.time() - _t, str(summary["extras"])[:300])
        if news_fetch:
            import requests
            get = lambda u: requests.get(u, headers=market_data.UA, timeout=15).content  # noqa: E731
            _t = time.time()
            log.info("etap %s: start", "news")
            summary["news"] = newsmod.fetch_all(conn, get)
            log.info("etap %s: koniec (%.1f s) %s", "news", time.time() - _t, str(summary["news"])[:300])
        last = conn.execute("SELECT MAX(ts) FROM bars WHERE interval='1h'").fetchone()[0]
        if last is None:
            db.incident(conn, "no_market_data", "high", {"sync": bool(sync)}, cause="brak świec w bazie "
                        "(pierwsze uruchomienie bez synchronizacji albo awaria wszystkich źródeł)",
                        resolution="cykl pominięty; nic nie zostało zasymulowane")
            _t = time.time()
            log.info("etap %s: start", "error")
            summary["error"] = "brak świec 1h w bazie — pominięto forward, audyt portfeli i raport"
            _t = time.time()
            log.info("etap %s: start", "dashboard")
            summary["dashboard"] = str(dashboard.build(conn, paths.base / "dashboard.html"))
            log.info("etap %s: koniec (%.1f s) %s", "dashboard", time.time() - _t, str(summary["dashboard"])[:300])
            return summary
        ctx = lab.load_context(conn, start=int(last) - lab.LOOKBACK_BARS * 3600)
        _t = time.time()
        log.info("etap %s: start", "detectors")
        summary["detectors"] = persist_detectors(conn, ctx)
        log.info("etap %s: koniec (%.1f s) %s", "detectors", time.time() - _t, str(summary["detectors"])[:300])
        _t = time.time()
        log.info("etap %s: start", "forward")
        summary["forward"] = lab.forward_step(conn, ctx)
        log.info("etap %s: koniec (%.1f s) %s", "forward", time.time() - _t, str(summary["forward"])[:300])
        summary["l2_crosscheck"] = l2.crosscheck_fills(conn)
        summary["l2_crosscheck"]["coverage"] = l2.coverage(conn)      # AUDIT V2 pkt 7: % zweryfikowanych i przyczyny
        try:                                   # AUDIT V2 pkt 8: świeżość, spójność giełd, anomalie, API, awarie
            summary["data_quality"] = {k: v for k, v in data_quality.report(conn, list(TRADABLE)).items()
                                       if k in ("status", "problems", "api_latency")}
        except Exception as e:  # noqa: BLE001
            summary["data_quality"] = {"error": f"{type(e).__name__}: {e}"[:300]}
        try:                                   # AUDIT V2 pkt 6: te same decyzje na żywych księgach L2 (PAPER)
            summary["l2_forward"] = l2_forward.mirror(conn)
        except Exception as e:  # noqa: BLE001
            summary["l2_forward"] = {"error": f"{type(e).__name__}: {e}"[:300]}
            log.exception("l2_forward")
        try:                                   # AUDIT V2 pkt 14: wyniki decyzji po 1 h–7 d, MFE/MAE, kontekst
            summary["decision_outcomes"] = decision_log.resolve(conn)
            summary["decision_outcomes"]["context_added"] = decision_log.context(conn)
            summary["decision_outcomes"]["learning_seeded"] = decision_log.seed(
                conn, Path(__file__).resolve().parent / "audit" / "v2" / "learning_log_seed.json")
        except Exception as e:  # noqa: BLE001
            summary["decision_outcomes"] = {"error": f"{type(e).__name__}: {e}"[:300]}
            log.exception("decision_log")
        _t = time.time()
        log.info("etap %s: start", "ml")
        try:                                   # champion/challenger, prognozy, monitoring i wycofanie modeli
            ctx_ml = lab.load_context(conn, start=int(last) - 4000 * 3600, with_news=False)
            summary["ml"] = ml_ops.hourly_ml(conn, ctx_ml, paths.base / "models")
            db.health(conn, "ml", "ok", {k: summary["ml"].get(k) for k in ("predictions", "round")})
        except Exception as e:  # noqa: BLE001
            summary["ml"] = {"error": f"{type(e).__name__}: {e}"[:300]}
            db.health(conn, "ml", "error", summary["ml"])
        log.info("etap %s: koniec (%.1f s) %s", "ml", time.time() - _t, str(summary["ml"])[:300])
        eng = market_data.MarketDataEngine(conn, providers=[])

        def price_at(sym, t):
            for iv, step in (("1m", 60), ("5m", 300), ("1h", 3600), ("1d", 86400)):
                r = conn.execute("SELECT close FROM bars WHERE symbol=? AND interval=? AND ts<=? AND ts>=? ORDER BY ts "
                                 "DESC LIMIT 1", (sym, iv, t - step, t - 2 * step)).fetchone()
                if r:
                    return float(r[0])
            return None
        _t = time.time()
        log.info("etap %s: start", "news_impact")
        summary["news_impact"] = newsmod.measure_impact(conn, price_at)
        log.info("etap %s: koniec (%.1f s) %s", "news_impact", time.time() - _t, str(summary["news_impact"])[:300])
        _t = time.time()
        log.info("etap %s: start", "counterfactual")
        summary["counterfactual"] = counterfactual.run(paths.db, paths.experiments)
        log.info("etap %s: koniec (%.1f s) %s", "counterfactual", time.time() - _t, str(summary["counterfactual"])[:300])
        _t = time.time()
        log.info("etap %s: start", "audit")
        summary["audit"] = {k: v for k, v in auditor.run(conn).items() if k in ("ok", "problems", "resumed")}
        _t = time.time()
        log.info("etap %s: start", "resources")
        summary["resources"] = health.check_resources(conn, paths.base)
        log.info("etap %s: koniec (%.1f s) %s", "resources", time.time() - _t, str(summary["resources"])[:300])
        day_key = datetime.now(timezone.utc).date().isoformat()
        if db.get_meta(conn, "research_day") != day_key:
            full = lab.load_context(conn)
            _t = time.time()
            log.info("etap %s: start", "research")
            summary["research"] = {k: v for k, v in research_tasks(conn, paths, full).items() if k != "crash_validation"}
            db.set_meta(conn, "research_day", day_key)
            conn.commit()
            do_backup = True
        week = datetime.now(timezone.utc).strftime("%G-W%V")
        if evolve and db.get_meta(conn, "evolution_week") != week:
            _t = time.time()
            log.info("etap %s: start", "weekly")
            summary["weekly"] = weekly(conn, paths, week)
            log.info("etap %s: koniec (%.1f s) %s", "weekly", time.time() - _t, str(summary["weekly"])[:300])
        if do_backup:
            man = health.backup(paths.db, paths.backups)
            ver = health.verify_backup(paths.backups / man["file"])
            health.prune_backups(paths.backups)
            db.health(conn, "backup", "ok" if ver["ok"] else "error", {"file": man["file"], **ver})
            _t = time.time()
            log.info("etap %s: start", "backup")
            summary["backup"] = ver
        lessons(conn, paths)
        due = report.due(conn)
        if due or force_report:
            _t = time.time()
            log.info("etap %s: start", "report")
            summary["report"] = report.build(conn, due, paths.experiments, base=paths.base / "raporty")
            log.info("etap %s: koniec (%.1f s) %s", "report", time.time() - _t, str(summary["report"])[:300])
        _t = time.time()
        log.info("etap %s: start", "dashboard")
        summary["dashboard"] = str(dashboard.build(conn, paths.base / "dashboard.html"))
        log.info("etap %s: koniec (%.1f s) %s", "dashboard", time.time() - _t, str(summary["dashboard"])[:300])
    except BaseException as e:
        # V2-I1: przerwany etap nie może zostać zatwierdzony przez zapis `last_run` w `finally`
        if conn.in_transaction:
            conn.rollback()
        summary["error"] = f"{type(e).__name__}: {e}"[:500]
        raise
    finally:
        lock.unlink(missing_ok=True)
        _t = time.time()
        log.info("etap %s: start", "finished")
        summary["finished"] = db.now_iso()
        log.info("etap %s: koniec (%.1f s) %s", "finished", time.time() - _t, str(summary["finished"])[:300])
        db.set_meta(conn, "last_run", summary)
        conn.commit()
    return summary


def weekly(conn, paths: Paths, week: str) -> dict:
    """Tygodniowy cykl badawczy: backtest wszystkich aktywnych wariantów na pełnej historii, gotowość,
    ranking i ewolucja, eksperyment ochrony zysku dla głównych portfeli."""
    ctx = lab.load_context(conn)
    specs = lab.load_specs(conn, "lab")
    mains = lab.load_specs(conn, "main")
    t0 = time.time()
    bt = lab.run_backtest(conn, ctx, specs + mains)
    lv = readiness.evaluate_all(conn, specs + mains, bt, ctx)
    ev = evolution.evolve(conn, week)
    # etap 5: walidacja strategii, które spełniły próg DSR (najwyżej 3 na tydzień — każda to kilkanaście symulacji)
    val = {}
    by_id = {s.strategy_id: s for s in specs}
    for sid in evolution.awaiting_validation(conn, week)[:3]:
        try:
            rep = validation.validate(conn, by_id[sid], ctx)
            val[sid] = {"passed": rep["passed"], "failed": len(rep["failed"])}
        except Exception as e:  # noqa: BLE001
            val[sid] = {"error": f"{type(e).__name__}: {e}"}
            db.incident(conn, "validation_error", "warning", {"strategy_id": sid, "error": val[sid]["error"]})
    pe = lab.protection_experiment(conn, ctx, mains[:4] + mains[8:11])
    db.set_meta(conn, "evolution_week", week)
    conn.commit()
    return {"backtest_s": round(time.time() - t0, 1), "levels": pd.Series(lv).value_counts().to_dict(),
            "evolution": {k: v for k, v in ev.items() if k != "created"}, "created": len(ev.get("created", [])),
            "protection_rows": len(pe), "validation": val}
