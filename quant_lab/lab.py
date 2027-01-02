"""Orkiestracja AI Quant Lab (rozdz. 23, 25, 36).

- inicjalizacja 100 wariantów (slot 01–100, 10 rodzin) i 12 głównych portfeli w bazie,
- wspólny kontekst z jednego Market Data Engine,
- backtest wszystkich wariantów (metryki, walk-forward, odporność na koszty),
- krok forward: nowe świece → decyzje (z migawką informacji) → zlecenia → wykonania (łańcuch skrótów).
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from dataclasses import asdict

import numpy as np
import pandas as pd

from . import agents, db, guard, metrics
from . import live_signals
from . import news as newsmod
from . import strategies as S
from .config import BY_SYMBOL, MACRO, PKG, STABLE, TRADABLE, home, load_research_config
from .context import Ctx, build
from .execution import CostModel
from .market_data import MarketDataEngine
from .protection import VARIANTS  # noqa: F401
from .simulator import Recorder, SimState, simulate, compare_protection

LOOKBACK_BARS = 2400  # okno wskaźników dla kroku forward (najdłuższy lookback 1440 + rozgrzewka)


def config_hash() -> str:
    h = hashlib.sha256()
    for f in ("research_config.json", "risk_limits.json"):
        h.update((PKG / f).read_bytes())
    return h.hexdigest()[:16]


def costs_for(cfg: dict, kind: str = "crypto") -> CostModel:
    c = cfg["costs"][kind]
    return CostModel(c["fee_bps"], c["half_spread_bps"], c["impact_k"])


# ----------------------------------------------------------------------------------------- populacja

def init_population(conn, seed: int = 23) -> int:
    cfg = load_research_config()
    n = conn.execute("SELECT COUNT(*) FROM strategies WHERE kind='lab'").fetchone()[0]
    added = 0
    if n == 0:
        for sp in S.seed_population(seed):
            save_spec(conn, sp, cfg["capital_per_strategy"], "lab")
            added += 1
    for sp in S.main_portfolios():
        if not conn.execute("SELECT 1 FROM strategies WHERE strategy_id=?", (sp.strategy_id,)).fetchone():
            save_spec(conn, sp, cfg["main_portfolio_capital"], "main")
            added += 1
    conn.commit()
    return added


def save_spec(conn, sp: S.Spec, capital: float, kind: str) -> None:
    conn.execute("INSERT INTO strategies(strategy_id,slot,family,version,parent_ids,origin,params,risk,created_at,"
                 "status,level,capital,generation,kind) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (sp.strategy_id, sp.slot, sp.family, sp.version, json.dumps(sp.parents), sp.origin,
                  json.dumps(sp.params, default=str), json.dumps(sp.risk), db.now_iso(), "active", 0, capital,
                  sp.generation, kind))


def load_specs(conn, kind: str = "lab", status: str = "active") -> list[S.Spec]:
    rows = conn.execute("SELECT * FROM strategies WHERE kind=? AND status=? ORDER BY slot, strategy_id",
                        (kind, status)).fetchall()
    return [S.Spec(r["strategy_id"], r["slot"], r["family"], r["version"], json.loads(r["params"]),
                   json.loads(r["risk"]), json.loads(r["parent_ids"] or "[]"), r["origin"], r["generation"])
            for r in rows]


# ----------------------------------------------------------------------------------------- kontekst

def _daily_series(eng: MarketDataEngine, symbols: list[str]) -> dict[str, pd.Series]:
    out = {}
    for s in symbols:
        f = eng.load(s, "1d")
        if len(f):
            out[s] = f.set_index("ts")["close"]
    return out


def load_context(conn, start: int | None = None, end: int | None = None, interval: str = "1h",
                 with_news: bool = True) -> Ctx:
    eng = MarketDataEngine(conn, providers=[])
    syms = [s for s in TRADABLE if eng.last_ts(s, interval) is not None]
    if not syms:
        raise RuntimeError("Brak świec w bazie — uruchom najpierw `python -m quant_lab data`.")
    panel = eng.panel(syms, interval, start, end)
    macro_d = _daily_series(eng, [a.symbol for a in MACRO])
    stable = _daily_series(eng, [a.symbol for a in STABLE])
    for a in STABLE:  # godzinowe kursy stablecoinów, jeśli są
        f = eng.load(a.symbol, interval, start, end)
        if len(f) > 100:
            stable[a.symbol] = f.set_index("ts")["close"]
    nws = newsmod.sentiment_panel(conn, panel["close"].index, syms) if with_news else None
    live = live_signals.components(conn, panel["close"].index, syms)
    return build(panel, macro_d, stable, nws, live)


# ----------------------------------------------------------------------------------------- backtest

def segment_returns(eq: np.ndarray, k: int = 6) -> list[float]:
    if len(eq) < k * 10:
        return []
    cuts = np.linspace(0, len(eq) - 1, k + 1).astype(int)
    return [float(eq[b] / eq[a] - 1) for a, b in zip(cuts[:-1], cuts[1:])]


def run_backtest(conn, ctx: Ctx, specs: list[S.Spec], warmup: int = 300, holdout: float = 0.3,
                 protection: str | None = None, phase: str = "backtest", store: bool = True) -> dict[str, dict]:
    cfg = load_research_config()
    limits = guard.load_limits()
    costs = costs_for(cfg)
    results, leaders, hourly = {}, {}, {}
    asof = int(ctx.index[-1])
    ordered = [s for s in specs if s.family != "copy"] + [s for s in specs if s.family == "copy"]
    for sp in ordered:
        t0 = time.time()
        try:
            W = S.weights(sp, ctx, limits, leaders=leaders if sp.family == "copy" else None)
        except Exception as e:  # noqa: BLE001
            results[sp.strategy_id] = {"error": f"{type(e).__name__}: {e}"}
            continue
        risk = sp.risk_obj(limits)
        cap = cfg["capital_per_strategy"]
        r = simulate(sp.strategy_id, W, ctx, costs, risk, capital=cap, start=warmup, protection=protection,
                     min_profit=cfg["protection"]["min_profit_to_activate"],
                     stress_mult=cfg["stress_cost_multiplier"], crash_block=limits["crash_block_buys_at"],
                     manip_reject=limits["manipulation_reject_at"])
        if sp.family != "copy":
            leaders[sp.strategy_id] = (sp.family, W, pd.Series(r.equity, index=r.index))
        m = metrics.summarize(r.equity, r.trades, r.stress_equity, cap, r.fees, r.slippage)
        h = int(len(r.equity) * (1 - holdout))
        m["oos_return"] = float(r.equity[-1] / r.equity[h] - 1) if len(r.equity) > h > 0 else float("nan")
        m["is_return"] = float(r.equity[h] / cap - 1) if h > 0 else float("nan")
        h_ts = int(r.index[h]) if 0 <= h < len(r.index) else 0
        m["oos_trades"] = sum(1 for t in r.state.book.realized_ts if t >= h_ts)
        m["halted_ts"] = r.state.book.halted_ts
        if r.state.book.halted_ts is not None and r.state.book.halted_ts <= h_ts:
            # zatrzymana limitem obsunięcia przed okresem poza próbą: płaski kapitał to nie wynik OOS
            m["oos_return"] = float("nan")
            m["oos_note"] = "zatrzymana limitem obsunięcia przed okresem poza próbą"
        elif r.state.book.halted_ts is not None:
            m["oos_note"] = "zatrzymana limitem obsunięcia w okresie poza próbą"
        m["wf_segments"] = segment_returns(r.equity)
        m["exposure_avg"] = float(np.mean(r.exposure)) if len(r.exposure) else 0.0
        m["partial_fills"] = r.partial_fills
        m["stop_exits"] = r.stop_exits
        m["trailing_exits"] = r.trailing_exits
        m["seconds"] = round(time.time() - t0, 3)
        m["start_ts"], m["end_ts"] = int(r.index[0]), int(r.index[-1])
        step = max(1, len(r.equity) // 400)
        m["equity_curve"] = [[int(t), round(float(e), 2)] for t, e in zip(r.index[::step], r.equity[::step])]
        hourly[sp.strategy_id] = r.equity[1:] / r.equity[:-1] - 1 if len(r.equity) > 1 else np.array([])
        results[sp.strategy_id] = m
    # Deflated Sharpe z liczbą wszystkich prób laboratorium i wariancją Sharpe'a z przekroju
    n_trials = conn.execute("SELECT COUNT(*) FROM strategies").fetchone()[0] or len(specs)
    srs = [v["sr_period"] for v in results.values() if v.get("sr_period") is not None and math.isfinite(v["sr_period"])]
    var_sr = float(np.var(srs, ddof=1)) if len(srs) > 10 else None
    for sp in specs:
        m = results.get(sp.strategy_id)
        if not m or "error" in m:
            continue
        m["dsr"] = metrics.deflated_sharpe(hourly[sp.strategy_id], n_trials, var_sr)["dsr"]
        m["n_trials"] = n_trials
        if store:
            conn.execute("INSERT OR REPLACE INTO metrics VALUES(?,?,?,?)",
                         (sp.strategy_id, asof, phase, json.dumps(metrics.clean(m), default=str)))
    if store:
        from . import ml as mlmod
        for key, res in list(ctx.cache.items()):
            if isinstance(key, tuple) and key[0] == "ml_wf":
                mlmod.register_history(conn, f"ml-{key[1]}-h{key[2]}", res, home() / "models")
        conn.commit()
    return results


# ----------------------------------------------------------------------------------------- forward

def snapshot_for(ctx: Ctx, pos: int, sym: str, sp: S.Spec | None, extra: dict | None = None) -> dict:
    """Pełny zapis informacji dostępnych w chwili decyzji (rozdz. 36)."""
    c = ctx.close[sym]
    j = lambda x: None if x is None or (isinstance(x, float) and not math.isfinite(x)) else x  # noqa: E731
    f = lambda s: j(float(s.iloc[pos])) if pd.notna(s.iloc[pos]) else None  # noqa: E731
    bars = []
    for k in range(max(0, pos - 4), pos + 1):
        bars.append({"ts": int(ctx.index[k]), "o": float(ctx.open[sym].iloc[k]), "h": float(ctx.high[sym].iloc[k]),
                     "l": float(ctx.low[sym].iloc[k]), "c": float(c.iloc[k]), "v": float(ctx.volume[sym].iloc[k])})
    data_hash = hashlib.sha256(np.ascontiguousarray(c.iloc[max(0, pos - 500):pos + 1].to_numpy()).tobytes()).hexdigest()
    snap = {
        "ts": int(ctx.index[pos]), "symbol": sym,
        "strategy": None if sp is None else {"id": sp.strategy_id, "family": sp.family, "version": sp.version,
                                             "params": sp.params, "risk": sp.risk},
        "last_bars": bars,
        "features": {"ret_1h": f(c.pct_change(1)), "ret_24h": f(c.pct_change(24)), "ret_7d": f(c.pct_change(168)),
                     "vol_24h": f(np.log(c).diff().rolling(24).std())},
        "crash_risk": f(ctx.crash), "regime": str(ctx.regime_label.iloc[pos]),
        "manipulation_risk": f(ctx.manip[sym]),
        "manipulation_flags": {k: f(v[sym]) for k, v in ctx.manip_flags.items()},
        "opportunity_score": f(ctx.opp[sym]),
        "opportunity_components": {k: f(v[sym]) for k, v in ctx.opp_components.items() if sym in v},
        "news_sentiment": f(ctx.news[sym]) if sym in ctx.news else None,
        "data_sha256_last500": data_hash,
        "data_sources": sorted(set(ctx.cache.get("sources", {}).get(sym, []))),
    }
    if extra:
        snap.update(extra)
    return snap


class DBRecorder(Recorder):
    def __init__(self, conn, ctx: Ctx, specs: dict, model_version: str | None = None, with_votes: bool = True):
        self.conn, self.ctx, self.specs = conn, ctx, specs
        self.seq, self.prev = db.last_fill(conn)
        self.cfg_hash = config_hash()
        self.model_version = model_version
        self.with_votes = with_votes
        self.n_decisions = self.n_fills = 0
        self._weights = None

    def decision(self, sid, ts, pos, sym, action, target, reason):
        did = db.new_id("D")
        extra = {}
        if self.with_votes:
            if self._weights is None:
                sc = agents.all_scores(self.ctx)
                self._weights = agents.dependency_adjust(sc, agents.oos_weights(sc, self.ctx.close))
            extra["agent_votes"] = [json.loads(v.to_json()) for v in agents.votes_at(self.ctx, pos, sym, self._weights)]
        snap = snapshot_for(self.ctx, pos, sym, self.specs.get(sid), extra)
        body = json.dumps(snap, default=float, sort_keys=True)
        self.conn.execute("INSERT INTO decisions VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                          (did, ts, db.now_iso(), sid, sym, action, target, reason, body,
                           hashlib.sha256(body.encode()).hexdigest(), self.model_version, self.cfg_hash))
        self.conn.execute("INSERT INTO orders VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                          (db.new_id("O"), did, sid, ts, sym, action.lower(), None, "market", None, "submitted",
                           db.now_iso()))
        self.n_decisions += 1
        return did

    def fill(self, sid, f, decision_id, stress):
        if stress:
            return  # portfel z podwojonymi kosztami jest księgą cienia, nie dziennikiem wykonań
        halted, why = db.trading_halt(self.conn)             # AUDIT V2 P0-4: w tej samej transakcji co zapis
        if halted:
            raise db.TradingHalted(why)
        self.seq += 1
        fid = db.new_id("F")
        fields = {"fill_id": fid, "seq": self.seq, "order_id": decision_id, "strategy_id": sid, "ts": f.ts,
                  "symbol": f.symbol, "side": f.side, "qty": round(f.qty, 12), "price": round(f.price, 10),
                  "fee": round(f.fee, 10)}
        h = db.fill_hash(self.prev, fields)
        self.conn.execute("INSERT INTO fills(fill_id, seq, order_id, decision_id, strategy_id, ts, symbol, side, qty, "
                          "price, ref_price, fee, slippage_cost, partial, reason, prev_hash, hash, created_at, quality) "
                          "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (fid, self.seq, decision_id, decision_id, sid, f.ts, f.symbol, f.side, fields["qty"],
                           fields["price"], f.ref_price, fields["fee"], f.slippage_cost, int(f.partial), f.reason,
                           self.prev, h, db.now_iso(), "MODEL_HIST"))
        self.prev = h
        self.n_fills += 1

    def equity(self, sid, ts, eq, cash, exposure, stress_eq, status="COMPLETE"):
        # zwykły INSERT: REPLACE kasowałby wiersz z pominięciem wyzwalaczy tylko-do-dopisywania (B16)
        self.conn.execute("INSERT INTO equity(strategy_id,ts,equity,cash,exposure,stress_equity,"
                          "valuation_status) VALUES(?,?,?,?,?,?,?)", (sid, ts, eq, cash, exposure, stress_eq, status))

    def protection(self, sid, ts, event, info):
        self.conn.execute("INSERT INTO protection_events(ts,portfolio_id,variant,event,equity,threshold,exec_equity,"
                          "detail) VALUES(?,?,?,?,?,?,?,?)",
                          (ts, sid, info.get("variant", "C"), event, info.get("equity"), info.get("threshold"),
                           info.get("exec_equity"), json.dumps(info, default=float)))


def save_state(conn, sid: str, st: SimState, capital: float) -> None:
    db.set_meta(conn, f"state:{sid}", st.to_json())
    b = st.book
    conn.execute("INSERT OR REPLACE INTO accounts VALUES(?,?,?,?,?,?,?,?,?,?)",
                 (sid, b.cash, capital, b.fees, b.slippage, b.equity, b.peak_equity, st.last_ts, int(b.halted),
                  st.stress.equity))
    conn.execute("DELETE FROM positions WHERE strategy_id=?", (sid,))
    for s, p in b.positions.items():
        conn.execute("INSERT INTO positions VALUES(?,?,?,?,?,?,?)", (sid, s, p.qty, p.avg, p.stop, p.trail_high, p.opened))


def load_state(conn, sid: str) -> SimState | None:
    raw = db.get_meta(conn, f"state:{sid}")
    return SimState.from_json(raw) if raw else None


def forward_step(conn, ctx: Ctx | None = None, kinds=("lab", "main"), protection_main: str = "C",
                 with_votes: bool = True) -> dict:
    """Przetwarza świece nowsze niż ostatnio przetworzone, dla każdej strategii osobno. Gdy audyt
    wstrzymał handel (control.halt=1), nie składa nowych zleceń — zwraca stan wstrzymania."""
    halted, why = db.trading_halt(conn)                      # wspólny wyłącznik, „fail closed” (AUDIT V2 P0-4)
    if halted:
        return {"halted": True, "reason": why}
    cfg = load_research_config()
    limits = guard.load_limits()
    costs = costs_for(cfg)
    if ctx is None:
        last = conn.execute("SELECT MAX(ts) FROM bars WHERE interval='1h'").fetchone()[0]
        ctx = load_context(conn, start=int(last) - LOOKBACK_BARS * 3600)
    start_ts = db.get_meta(conn, "forward_start_ts")
    if start_ts is None:
        start_ts = int(ctx.index[-1])
        db.set_meta(conn, "forward_start_ts", start_ts)
        conn.commit()
    specs = {s.strategy_id: s for k in kinds for s in load_specs(conn, k)}
    rec = DBRecorder(conn, ctx, specs, with_votes=with_votes)
    leaders, summary = {}, {"strategies": 0, "decisions": 0, "fills": 0, "bars": 0}
    ordered = [s for s in specs.values() if s.family != "copy"] + [s for s in specs.values() if s.family == "copy"]
    start_pos = int(np.searchsorted(ctx.index.to_numpy(), start_ts, side="left"))
    try:
        _forward_strategies(conn, ctx, ordered, rec, leaders, summary, start_ts, start_pos, cfg, limits, costs,
                            protection_main)
    except db.TradingHalted as e:                          # wyłącznik włączony w trakcie: bez częściowych zapisów
        conn.rollback()
        return summary | {"halted": True, "reason": str(e), "decisions": rec.n_decisions, "fills": rec.n_fills}
    except BaseException:
        # V2-I1: każdy inny błąd w trakcie strategii — wycofanie jej niezatwierdzonych zapisów (strategie
        # wcześniejsze są już zatwierdzone osobno); inaczej późniejszy commit zostawiłby equity bez stanu konta
        conn.rollback()
        raise
    summary["decisions"], summary["fills"] = rec.n_decisions, rec.n_fills
    summary["last_ts"] = int(ctx.index[-1])
    return summary


def _forward_strategies(conn, ctx, ordered, rec, leaders, summary, start_ts, start_pos, cfg, limits, costs,
                        protection_main):
    for sp in ordered:
        halted, why = db.trading_halt(conn)
        if halted:
            raise db.TradingHalted(why)
        cap, created = conn.execute("SELECT capital, created_at FROM strategies WHERE strategy_id=?",
                                    (sp.strategy_id,)).fetchone()
        W = S.weights(sp, ctx, limits, leaders=leaders if sp.family == "copy" else None)
        st = load_state(conn, sp.strategy_id)
        # Nowa wersja startuje od chwili utworzenia — bez przypisywania jej historycznych wyników.
        created_ts = int(pd.Timestamp(created).timestamp())
        sp_start = start_pos if st is not None else max(start_pos, int(np.searchsorted(
            ctx.index.to_numpy(), max(start_ts, created_ts - 3600), side="left")))
        is_main = sp.strategy_id.startswith("M")
        prot = protection_main if is_main and sp.strategy_id != "M12" else None
        r = simulate(sp.strategy_id, W, ctx, costs, sp.risk_obj(limits), capital=cap, start=sp_start, state=st,
                     recorder=rec, protection=prot, min_profit=cfg["protection"]["min_profit_to_activate"],
                     stress_mult=cfg["stress_cost_multiplier"], crash_block=limits["crash_block_buys_at"],
                     manip_reject=limits["manipulation_reject_at"])
        if sp.family != "copy":
            eqs = pd.read_sql_query("SELECT ts, equity FROM equity WHERE strategy_id=? ORDER BY ts", conn,
                                    params=[sp.strategy_id])
            leaders[sp.strategy_id] = (sp.family, W, eqs.set_index("ts")["equity"] if len(eqs) else
                                       pd.Series(dtype=float))
        save_state(conn, sp.strategy_id, r.state, cap)
        if prot:
            s = r.state.prot or {}
            conn.execute("INSERT OR REPLACE INTO protection_state VALUES(?,?,?,?,?,?,?,?,?)",
                         (sp.strategy_id, prot, s.get("cycle"), s.get("initial"), s.get("peak_profit"),
                          s.get("threshold"), int(bool(s.get("active"))), int(bool(s.get("exited"))), r.state.last_ts))
        summary["strategies"] += 1
        summary["bars"] = max(summary["bars"], len(r.equity))
        conn.commit()


def protection_experiment(conn, ctx: Ctx, specs: list[S.Spec], warmup: int = 300) -> pd.DataFrame:
    """Równoległy test wariantów ochrony A–H (oraz bez ochrony) na tych samych portfelach i danych."""
    cfg = load_research_config()
    limits = guard.load_limits()
    costs = costs_for(cfg)
    rows = []
    for sp in specs:
        W = S.weights(sp, ctx, limits, leaders={} if sp.family == "copy" else None)
        res = compare_protection(W, ctx, costs, sp.risk_obj(limits), start=warmup,
                                 min_profit=cfg["protection"]["min_profit_to_activate"])
        for v, r in res.items():
            m = metrics.summarize(r["equity"], r["trades"], r["stress_equity"])
            exits = [h for h in r["events"] if h.get("event") == "exit"]
            shortfalls = [h.get("shortfall", 0.0) for h in exits if "shortfall" in h]
            rows.append({"portfolio": sp.strategy_id, "variant": v, "net_return": m["net_return"],
                         "max_drawdown": m["max_drawdown"], "sortino": m["sortino"], "exits": len(exits),
                         "avg_shortfall_usd": float(np.mean(shortfalls)) if shortfalls else 0.0,
                         "max_shortfall_usd": float(np.max(shortfalls)) if shortfalls else 0.0,
                         "data_fingerprint": r["data_fingerprint"]})
    df = pd.DataFrame(rows)
    db.set_meta(conn, "protection_experiment", df.to_dict("records"))
    conn.commit()
    return df
