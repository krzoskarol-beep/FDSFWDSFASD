"""Forward paper-trading na zamrożonej strategii v1.

Tylko dane po `freeze_date`. Ten sam silnik kosztów i portfela co badanie.
Bez live, bez kluczy. Komendy:

  python -m market_monitor.forward run
  python -m market_monitor.forward weekly
  python -m market_monitor.forward status
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import uuid
from contextlib import closing
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from . import config, datastore, research, sessions, stats, universe
from .audit_ledger import AuditLedger
from . import forward_ledger, quote_backup
from .research import PortfolioPolicy, metrics, simulate_portfolio
from .strategies import STRATEGIES

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CFG = ROOT / "paper-trading" / "frozen" / "strategia-v1.yaml"

JOURNAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY, value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    strategy TEXT NOT NULL,
    symbol TEXT NOT NULL,
    signal_day TEXT NOT NULL,
    entry_day TEXT NOT NULL,
    exit_day TEXT,
    qty INTEGER NOT NULL,
    entry REAL NOT NULL,
    exit REAL,
    risk_pln REAL NOT NULL,
    pnl_pln REAL,
    r REAL,
    reason TEXT,
    rules_followed INTEGER,          -- 1/0/NULL
    rule_break_cost_r REAL,
    running_pf REAL,
    running_ev_r REAL,
    running_dd_pct REAL,
    equity_pln REAL,
    recorded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS equity (
    day TEXT PRIMARY KEY,
    equity_pln REAL NOT NULL,
    spy_pln REAL,
    cash_pln REAL,
    open_positions INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    kind TEXT NOT NULL,
    message TEXT NOT NULL
);
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_frozen(path: Path | str | None = None) -> dict:
    path = Path(path or DEFAULT_CFG)
    text = path.read_text(encoding="utf-8")
    cfg = yaml.safe_load(text)
    # weryfikacja hasha (pole content_hash zastąpione pustym przy liczeniu)
    lines = []
    for line in text.splitlines(True):
        if line.startswith("content_hash:"):
            lines.append('content_hash: ""\n')
        else:
            lines.append(line)
    digest = hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()
    expected = str(cfg.get("content_hash") or "").removeprefix("sha256:")
    if not expected:
        raise ValueError(f"Brak content_hash w zamrożonej strategii ({path}) — bez niego zamrożenia nie da się "
                         "sprawdzić. Ustal hash świadomie: python -m market_monitor.forward rehash.")
    if expected != digest:
        raise ValueError(
            f"Niespójny content_hash zamrożonej strategii ({path}): "
            f"oczekiwano {expected[:12]}…, jest {digest[:12]}…. "
            "Po edycji YAML przelicz hash albo przywróć plik."
        )
    cfg["_path"] = str(path)
    cfg["_digest"] = digest
    return cfg


def _paths(cfg: dict) -> dict[str, Path]:
    p = cfg.get("paths") or {}
    return {
        "journal": ROOT / p.get("journal_db", "paper-trading/forward/journal.sqlite"),
        "state": ROOT / p.get("state_json", "paper-trading/forward/state.json"),
        "weekly": ROOT / p.get("weekly_dir", "paper-trading/forward"),
    }


def connect_journal(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(JOURNAL_SCHEMA)
    return conn


def policy_from_cfg(cfg: dict) -> PortfolioPolicy:
    p = cfg["portfolio"]
    return PortfolioPolicy(
        name=p["name"],
        risk_pct=float(p["risk_pct"]),
        max_positions=int(p.get("max_positions") or config.MAX_POSITIONS),
        cooldown_after_losses=int(p.get("cooldown_after_losses") or 0),
        cooldown_days=int(p.get("cooldown_days") or 0),
        block_below_sma=bool(p.get("block_below_sma")),
        atr_scale=bool(p.get("atr_scale")),
        heat_cap=p.get("heat_cap"),
        equity_sma=p.get("equity_sma"),
        max_sector=p.get("max_sector"),
        regime_kind=str(p.get("regime_kind") or "sma200"),
    )


def candle_params(cfg: dict) -> dict:
    c = cfg["candle"]
    return {
        "base": int(c["base"]),
        "exit_ma": int(c["exit_ma"]),
        "stop_atr": float(c["stop_atr"]),
        "tt_min": int(c.get("tt_min", 7)),
        "require_rs": bool(c.get("require_rs", False)),
    }


def _running_stats(closed: list, capital: float) -> tuple[float | None, float | None, float]:
    if not closed:
        return None, None, 0.0
    rs = [t.r for t in closed]
    pnl = [t.pnl_pln for t in closed]
    gains = sum(p for p in pnl if p > 0)
    losses = -sum(p for p in pnl if p <= 0)
    pf = (gains / losses) if losses > 0 else (math.inf if gains > 0 else None)
    ev = float(sum(rs) / len(rs))
    # DD po kolejnych zamknięciach (przybliżenie; dokładniejsze z equity dziennej)
    eq = capital
    peak = capital
    dd = 0.0
    for p in pnl:
        eq += p
        peak = max(peak, eq)
        dd = max(dd, (peak - eq) / peak * 100 if peak else 0.0)
    return pf, ev, dd


def _sync_journal(conn: sqlite3.Connection, cfg: dict, res, capital: float, spy_pln: pd.Series | None) -> None:
    standalone = not conn.in_transaction
    # To jest rekonstrukcja badawcza, nie rejestr wykonania zleceń live.
    conn.execute("DELETE FROM trades")
    conn.execute("DELETE FROM equity")
    closed = list(res.trades)
    # map day → equity
    for day, eq in res.equity.items():
        spy_v = None
        if spy_pln is not None and day in spy_pln.index:
            spy_v = float(spy_pln.loc[day])
        conn.execute(
            "INSERT INTO equity(day, equity_pln, spy_pln, cash_pln, open_positions) VALUES (?,?,?,?,?)",
            (str(pd.Timestamp(day).date()), float(eq), spy_v,
             res.daily_cash.get(day), res.daily_positions.get(day, res.open_positions)),
        )
    # trades with running stats after each close
    acc = []
    for t in closed:
        acc.append(t)
        pf, ev, dd = _running_stats(acc, capital)
        # forward: zasady uznajemy za przestrzegane (silnik egzekwuje cooldown/ryzyko)
        conn.execute(
            """INSERT INTO trades(strategy, symbol, signal_day, entry_day, exit_day, qty, entry, exit,
               risk_pln, pnl_pln, r, reason, rules_followed, rule_break_cost_r,
               running_pf, running_ev_r, running_dd_pct, equity_pln, recorded_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                t.strategy, t.symbol, t.signal_day, t.entry_day, t.exit_day, t.qty, t.entry, t.exit,
                t.risk_pln, t.pnl_pln, t.r, t.reason, 1, None,
                pf, ev, dd, None, _utc_now(),
            ),
        )
    # koszt złamanej zasady (gdy pojawią się wpisy z rules_followed=0)
    st_trades = [
        stats.Trade(pnl_pln=t.pnl_pln, r_multiple=t.r, rules_followed=True, symbol=t.symbol,
                    closed_at=t.exit_day, exit_reason=t.reason)
        for t in closed
    ]
    cost = stats.rule_break_cost_r(st_trades)
    conn.execute(
        "INSERT OR REPLACE INTO meta(key, value) VALUES ('rule_break_cost_r', ?)",
        ("" if cost is None else f"{cost:.6f}",),
    )
    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('strategy_id', ?)", (cfg["id"],))
    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('content_hash', ?)", (cfg["_digest"],))
    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('freeze_date', ?)", (cfg["freeze_date"],))
    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('updated_at', ?)", (_utc_now(),))
    if standalone:
        conn.commit()


def check_stop(cfg: dict, m: dict) -> tuple[bool, str]:
    stop = cfg.get("forward_stop") or {}
    max_dd = float(stop.get("max_dd_pct", 15.0))
    min_n = int(stop.get("min_trades_for_pf_stop", 20))
    min_pf = float(stop.get("min_profit_factor", 1.0))
    dd = float(m.get("max_dd_pct") or 0.0)
    n = int(m.get("trades") or 0)
    pf = m.get("profit_factor")
    if dd > max_dd:
        return True, f"STOP: obsunięcie forward {dd:.1f}% > {max_dd:.0f}%"
    if n >= min_n and pf is not None and pf < min_pf:
        return True, f"STOP: po {n} transakcjach PF {pf:.2f} < {min_pf:.1f}"
    return False, "kontynuuj"


MIN_INDEX_SIZE = 450  # ochrona przed uciętą listą przy pierwszym pobraniu
FRESH_MIN_SHARE = 0.9   # sesja liczy się w forward, gdy ma ją ≥ 90% obecnych członków S&P 500


def refresh_data(cache, progress=print, *, since=None) -> dict[str, str]:
    """Przyrostowa aktualizacja notowań WSZYSTKICH obecnych członków S&P 500 + SPY + USD/PLN.

    Bez jawnej daty startu: gdy Yahoo zmieni korektę (dywidenda, split), seria jest pobierana od nowa
    w pełnej długości — skrócenie startu ucięłoby historię, na której liczy się badanie (od 2008).
    Zwraca spółki, których nie udało się zaktualizować (z powodem).
    """
    # Badanie pobiera także spółki wycofane od 2008 r. Forward potrzebuje tylko
    # członków indeksu od zamrożenia. Nie pobieraj po raz drugi tych samych świec.
    members = universe.fetch_sp500()
    if members.empty or not members["end"].isna().any():
        raise RuntimeError("Brak aktualnego składu S&P 500")
    current = sorted(members[members["end"].isna()]["symbol"].unique())
    previous = universe.load_membership(cache, universe.SP500)
    if len(current) < max(MIN_INDEX_SIZE, FRESH_MIN_SHARE * previous[previous["end"].isna()].symbol.nunique()):
        raise RuntimeError("Niepełny skład S&P 500. Zachowano poprzednią listę.")
    universe.store(cache, universe.SP500, members)
    wanted = universe.members_since(members, since) if since else current
    have = {row["symbol"] for row in datastore.coverage(cache)}
    expected = sessions.last_closed()
    # Wyłącznie dane pobrane po zamknięciu. Nie uznawaj świec z trwającej sesji za końcowe.
    cutoff = (sessions.nyse().session_close(expected) + pd.Timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ")
    fresh = {r[0] for r in cache.execute(
        "SELECT DISTINCT f.symbol FROM fetch_log f JOIN daily d ON d.symbol=f.symbol AND d.day=? "
        "WHERE f.kind='daily' AND f.ts>=? AND f.status='ok' AND f.rows>0",
        (str(expected.date()), cutoff))}
    syms = [s for s in dict.fromkeys(["SPY", "PLN=X"] + sorted(wanted, key=lambda s: s in have)) if s not in fresh]
    progress(f"Aktualizacja notowań: {len(syms)} symboli (S&P 500, SPY, USD/PLN)…")
    failed: dict[str, str] = {}
    for i in range(0, len(syms), 6):
        if i:
            time.sleep(12)
        batch = syms[i:i + 6]
        progress(f"Pobieranie notowań {i + len(batch)}/{len(syms)}")
        report = datastore.update_daily(cache, batch, stooq=None)
        failed.update(report.failed)
        for sym in quote_backup.fill_missing(cache, report.failed, since, expected):
            failed.pop(sym)
            progress(f"{sym} — wczytano całą serię zapasową")
        if len(batch) == 6 and all(sym in failed for sym in batch):
            raise RuntimeError("Yahoo nie zwróciło całej partii. Zachowano pobrane dane, spróbuj później.")
    if failed:
        progress(f"Nieudana aktualizacja {len(failed)} symboli: {', '.join(sorted(failed)[:10])}"
                 f"{'…' if len(failed) > 10 else ''}")
    return failed


def last_complete_session(data: dict[str, pd.DataFrame], symbols: list[str],
                          min_share: float = FRESH_MIN_SHARE) -> pd.Timestamp | None:
    """Ostatnia sesja, którą ma co najmniej `min_share` podanych spółek.

    Bez tej granicy forward po niepełnej aktualizacji liczyłby nowe sesje na garstce spółek
    (np. tylko z listy obserwowanych) — wynik nieporównywalny z badaniem na całym S&P 500.
    """
    symbols = set(symbols)
    indexes = [data[s].index.unique() for s in symbols if s in data and len(data[s])]
    required = math.ceil(len(symbols) * min_share)
    if not indexes or len(indexes) < required:
        return None
    counts = indexes[0].append(indexes[1:]).value_counts(sort=False)
    valid = counts.index[counts >= required]
    return pd.Timestamp(valid.max()) if len(valid) else None


def observation_paths(paths: dict[str, Path]) -> tuple[Path, Path]:
    """Baza robocza dziennika obserwacji (poza repo) i jej niezależne archiwum JSONL (w repo).
    FORWARD_AUDIT_STREAM (np. „ci” w GitHub Actions) daje osobny łańcuch, żeby przebiegi CI i lokalne
    nie dopisywały do jednego archiwum z dwóch miejsc."""
    stream = os.environ.get("FORWARD_AUDIT_STREAM", "").strip()
    suffix = f"-{stream}" if stream else ""
    return (paths["journal"].with_name(f"observations{suffix}.sqlite"),
            paths["journal"].with_name(f"obserwacje{suffix}.jsonl"))


def _guard(cfg, paths, last_day=None):
    """Wspólna blokada dla obu CLI i wywołań z Pythona. Uwzględnia utratę state.json."""
    if paths["state"].with_name("STOP").exists():
        raise RuntimeError("STOP forward — blokada ręczna")
    states = []
    if paths["state"].exists():
        states.append(json.loads(paths["state"].read_text(encoding="utf-8")))
    prior = forward_ledger.latest(*observation_paths(paths))
    if prior:
        states.append(prior["state"])
    elif states and isinstance(states[0], dict) and states[0].get("execution_ledger"):
        raise RuntimeError("Brak obu kopii dziennika wykonań. Odtwórz archiwum.")
    for state in states:
        if not isinstance(state, dict) or type(state.get("stopped")) is not bool:
            raise ValueError("Nieprawidłowy stan forward")
        if state["stopped"]:
            raise RuntimeError(f"STOP forward — {state.get('stop_reason')}")
        if state.get("content_hash") != cfg["_digest"]:
            raise RuntimeError("Inna wersja strategii w zapisanym stanie. Użyj osobnego katalogu.")
        previous = state.get("period", {}).get("end")
        if previous and last_day is not None and last_day < pd.Timestamp(previous):
            raise RuntimeError(f"Nie można cofnąć wyniku forward z {previous} do {last_day.date()}")

    return prior


def _drawdown(series, capital):
    # Także strata poniesiona w pierwszej sesji obciąża kapitał startowy.
    return research.max_drawdown_pct(pd.concat([pd.Series([capital]), series], ignore_index=True))


def run_forward(cfg: dict | None = None, *, refresh: bool = True, progress=print) -> dict:
    """Przelicz cały okres forward od dnia po freeze_date do ostatniej sesji w pamięci."""
    cfg = cfg or load_frozen()
    paths = _paths(cfg)
    _guard(cfg, paths)
    freeze = pd.Timestamp(cfg["freeze_date"])
    capital = float(cfg.get("capital_pln") or config.CAPITAL)
    pol = policy_from_cfg(cfg)
    params = candle_params(cfg)

    with closing(datastore.connect()) as cache:
        if refresh:
            def report(message):
                if paths["state"].with_name("STOP").exists():
                    raise RuntimeError("STOP — ręczne przerwanie pobierania")
                progress(message)
            failed = refresh_data(cache, progress=report, since=cfg["freeze_date"])
            if failed and {"SPY", "PLN=X"}.intersection(failed):
                raise RuntimeError("Nie udało się potwierdzić SPY lub USD/PLN po sesji")
        progress("Ładowanie rynku US…")
        u = research.load_market("US", cache, offline=True)
        members = universe.load_membership(cache, universe.SP500)
        current = sorted(members[members["end"].isna()]["symbol"].unique()) if len(members) else []
        complete = last_complete_session(u["data"], current)
        if complete is None:
            raise RuntimeError("Brak wymaganej kompletności danych rynku; forward zablokowany")
        if u["calendar"] is None or not len(u["calendar"]):
            raise RuntimeError("Brak kalendarza sesji rynku US")
        cal, spy, fx, quality = sessions.check_inputs(
            u, current, freeze, complete, FRESH_MIN_SHARE, refresh)
        quality["last_membership_change"] = str(members[["start", "end"]].max().max().date())
        quality["backup"] = [r["symbol"] for r in datastore.coverage(cache) if r["source"] == "backup_csv"]
        progress(f"Sesja {quality['session']} — pokrycie {quality['covered']}/{quality['members']}")
        st = STRATEGIES[cfg["strategy_key"]]
        fwd = []
        for sym, df in u["data"].items():
            frame = df.loc[:cal[-1]]
            if len(frame) < 260:
                continue
            candidates = st.candidates(sym, frame, params, u["allowed"][sym][:len(frame)], bench=u["bench"])
            fwd.extend(c for c in candidates if c.entry_day is not None and c.entry_day > freeze)
        start, end = cal[0], cal[-1] + pd.Timedelta(days=1)
        progress(f"Symulacja forward {start.date()} → {cal[-1].date()} ({len(fwd)} kandydatów)…")
        res = simulate_portfolio(fwd, u["closes"], cal, fx, start, end, capital=capital,
                                 policy=pol, strict_quotes=True)
        m = metrics(res, capital)
        m["max_dd_pct"] = _drawdown(res.equity, capital)
        spy_pln = (spy * fx) / (spy.iloc[0] * fx.iloc[0]) * capital

    stopped, reason = check_stop(cfg, m)
    state = {
        "strategy_id": cfg["id"],
        "content_hash": cfg["_digest"],
        "freeze_date": cfg["freeze_date"],
        "updated_at": _utc_now(),
        "trades": m["trades"],
        "open_positions": res.open_positions,
        "capital_pln": capital,
        "equity_pln": float(res.equity.iloc[-1]),
        "cash_pln": float(res.daily_cash[cal[-1]]),
        "positions": res.positions,
        "execution_ledger": 1,
        "quality": quality,
        "skipped": dict(res.skipped),
        "profit_factor": m["profit_factor"],
        "expectancy_r": m["expectancy_r"],
        "max_dd_pct": m["max_dd_pct"],
        "net_pln": m["net_pln"],
        "cagr_pct": m["cagr_pct"] if cal[-1] >= cal[0] + pd.DateOffset(years=1) else None,
        "stopped": stopped,
        "stop_reason": reason,
        "period": {"start": m.get("start"), "end": m.get("end")},
    }
    # Każda obserwacja trafia do dziennika tylko do dopisywania, niezależnie od odtwarzanej powtórki badawczej.
    def finite_json(value):
        if isinstance(value, float) and not math.isfinite(value):
            return None
        if isinstance(value, dict):
            return {k: finite_json(v) for k, v in value.items()}
        if isinstance(value, list):
            return [finite_json(v) for v in value]
        return value
    state = finite_json(state)
    for fill in res.executions:
        fill["id"] = ":".join([cfg["id"], fill["symbol"], fill["signal"], fill["side"]])
        fill["amount"] = round(float(fill["amount"]), 8)
        fill["price"] = round(float(fill["price"]), 6)
    observation = {
        "executions": res.executions,
        "daily": [[str(d.date()), float(v), float(spy_pln.loc[d]), float(res.daily_cash[d]),
                   res.daily_positions[d]] for d, v in res.equity.items()],
        "state": state, "git_sha": os.environ.get("GITHUB_SHA", "unknown"),
        "trades": [finite_json(vars(t)) for t in res.trades],
        "equity": [[str(d), finite_json(float(v))] for d, v in res.equity.items()],
    }
    # Ponowna kontrola po długim pobieraniu. Błąd audytu wycofuje zmiany dziennika.
    with closing(connect_journal(paths["journal"])) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        prior = _guard(cfg, paths, pd.Timestamp(m["end"]))
        forward_ledger.record(conn, observation, prior)
        _sync_journal(conn, cfg, res, capital, spy_pln)
        message = reason if stopped else f"Przeliczono forward: {m['trades']} transakcji, DD {m['max_dd_pct']:.1f}%"
        conn.execute("INSERT INTO events(ts, kind, message) VALUES (?,?,?)",
                     (state["updated_at"], "stop" if stopped else "run", message))
        conn.executemany("INSERT OR REPLACE INTO meta(key, value) VALUES (?,?)",
                         [("stopped", "1" if stopped else "0"), ("stop_reason", reason)])
        obs_db, obs_archive = observation_paths(paths)
        audit = AuditLedger(obs_db)
        audit.append(uuid.uuid4().hex, "forward_replay_observation", observation)
        audit.export_jsonl(obs_archive)
        forward_ledger.write_json(paths["state"], state)
    progress(
        f"Forward: {m['trades']} tx, PF {_fmt(m['profit_factor'])}, EV {_fmt(m['expectancy_r'], '+.3f')} R, "
        f"DD {m['max_dd_pct']:.1f}% — {reason}"
    )
    return state


def recover(cfg):
    """Przywraca projekcje ostatniej zweryfikowanej obserwacji, również po STOP."""
    paths = _paths(cfg)
    with closing(connect_journal(paths["journal"])) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        snap = forward_ledger.latest(*observation_paths(paths))
        if not snap or "daily" not in snap or snap["state"]["content_hash"] != cfg["_digest"]:
            raise RuntimeError("Brak zgodnego pełnego archiwum do odtworzenia")
        state = snap["state"]
        if paths["state"].exists():
            current = json.loads(paths["state"].read_text(encoding="utf-8"))
            if (current.get("stopped") and not state["stopped"]
                    or current.get("content_hash") != cfg["_digest"]
                    or (current.get("period", {}).get("end") or "") > state["period"]["end"]):
                raise RuntimeError("Odtworzenie cofnęłoby stan lub usunęło STOP")
        forward_ledger.record(conn, snap, None)
        eq, spy, cash, positions = {}, {}, {}, {}
        for day, value, benchmark, money, n in snap["daily"]:
            d = pd.Timestamp(day)
            eq[d], spy[d], cash[d], positions[d] = value, benchmark, money, n
        res = research.PortfolioResult([research.ClosedTrade(**t) for t in snap["trades"]],
                                       pd.Series(eq), daily_cash=cash, daily_positions=positions)
        _sync_journal(conn, cfg, res, state["capital_pln"], pd.Series(spy))
        conn.executemany("INSERT OR REPLACE INTO meta(key, value) VALUES (?,?)",
                         [("stopped", str(int(state["stopped"]))), ("stop_reason", state["stop_reason"]),
                          ("updated_at", state["updated_at"])])
        forward_ledger.write_json(paths["state"], state)
    return state


def _fmt(v, fmt=".2f", dash="—"):
    if v is None:
        return dash
    if isinstance(v, float) and (math.isinf(v) or math.isnan(v)):
        return "∞" if math.isinf(v) else dash
    return format(v, fmt)


def weekly_report(cfg: dict | None = None, *, out_path: Path | None = None) -> str:
    cfg = cfg or load_frozen()
    paths = _paths(cfg)
    exp = cfg.get("backtest_expectation") or {}
    stop_cfg = cfg.get("forward_stop") or {}
    conn = connect_journal(paths["journal"])
    trades = [dict(r) for r in conn.execute(
        "SELECT * FROM trades ORDER BY exit_day, id").fetchall()]
    eq_rows = [dict(r) for r in conn.execute("SELECT * FROM equity ORDER BY day").fetchall()]
    meta = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM meta")}
    conn.close()

    n = len(trades)
    rs = [t["r"] for t in trades if t["r"] is not None]
    pnls = [t["pnl_pln"] for t in trades if t["pnl_pln"] is not None]
    gains = sum(p for p in pnls if p > 0)
    losses = -sum(p for p in pnls if p <= 0)
    pf = (gains / losses) if losses > 0 else (math.inf if gains > 0 else None)
    ev = (sum(rs) / len(rs)) if rs else None
    capital = float(cfg.get("capital_pln") or 10_000)
    spy_return = None
    open_positions = eq_rows[-1]["open_positions"] if eq_rows else None
    if eq_rows:
        series = pd.Series({pd.Timestamp(r["day"]): r["equity_pln"] for r in eq_rows})
        dd = _drawdown(series, capital)
        net = float(series.iloc[-1] - capital)
        start, end = str(series.index[0].date()), str(series.index[-1].date())
        years = (series.index[-1] - series.index[0]).days / 365.25
        full_year = series.index[-1] >= series.index[0] + pd.DateOffset(years=1)
        cagr = ((series.iloc[-1] / capital) ** (1 / years) - 1) * 100 if full_year and series.iloc[-1] > 0 else None
        spy = pd.Series({pd.Timestamp(r["day"]): r["spy_pln"] for r in eq_rows if r["spy_pln"] is not None})
        if len(spy) > 1:
            spy_return = (spy.iloc[-1] / spy.iloc[0] - 1) * 100
            spy_cagr = ((spy.iloc[-1] / spy.iloc[0]) ** (1 / years) - 1) * 100 if full_year else None
            spy_dd = float(research.max_drawdown_pct(spy))
        else:
            spy_cagr = spy_dd = None
    else:
        dd = net = cagr = spy_cagr = spy_dd = None
        start = end = None

    stopped = meta.get("stopped") == "1"
    stop_reason = meta.get("stop_reason") or ("STOP" if stopped else "kontynuuj")
    cost = meta.get("rule_break_cost_r") or ""
    cost_s = "brak złamań / za mało danych" if not cost else f"{float(cost):+.2f} R"
    # Uzupełnij stop z bieżących metryk, gdy meta jeszcze nie ma flagi (np. sam sync dziennika).
    if not meta.get("stop_reason"):
        m_now = {
            "trades": n,
            "profit_factor": pf,
            "max_dd_pct": dd if dd is not None else 0.0,
        }
        stopped, stop_reason = check_stop(cfg, m_now)

    lines = [
        "# Raport tygodniowy — test forward (strategia v1)",
        "",
        f"Wygenerowano: {_utc_now()}. Zamrożenie: {cfg['freeze_date']} "
        f"(hash `{cfg['_digest'][:12]}…`).",
        "",
        f"**Strategia:** {cfg['name']}",
        f"**Okres forward:** {start or '—'} → {end or '—'} (tylko po dacie zamrożenia).",
        "",
        "## Wynik forward vs oczekiwanie z badania",
        "",
        "| Metryka | Forward | Badanie (oczekiwanie) |",
        "|---|---:|---:|",
        f"| Otwarte pozycje | {_fmt(open_positions, '.0f')} | — |",
        f"| Zamknięte transakcje | {n} | {exp.get('trades', '—')} |",
        f"| Profit factor | {_fmt(pf)} | {_fmt(exp.get('profit_factor'))} |",
        f"| EV R | {_fmt(ev, '+.3f')} | {_fmt(exp.get('expectancy_r'), '+.3f')} |",
        f"| Maks. DD | {_fmt(dd, '.1f')}% | {_fmt(exp.get('max_dd_pct'), '.1f')}% |",
        f"| CAGR | {_fmt(cagr, '+.1f')}% | {_fmt(exp.get('cagr_pct'), '+.1f')}% |",
        f"| Wynik netto | {_fmt(net, '+.0f')} zł | — |",
        "",
        "CAGR podajemy dopiero po pełnym roku obserwacji.",
        "",
        "## vs SPY (ten sam okres, PLN)",
        "",
        f"- Zmiana wartości portfela w okresie próby {_fmt(100 * net / capital if net is not None else None, '+.2f')}%",
        f"- Zmiana SPY od pierwszego zamknięcia {_fmt(spy_return, '+.2f')}%",
        f"- SPY CAGR: {_fmt(spy_cagr, '+.1f')}%",
        f"- SPY maks. DD: {_fmt(spy_dd, '.1f')}%",
        f"- Różnica CAGR (strategia − SPY): "
        f"{_fmt((cagr - spy_cagr) if cagr is not None and spy_cagr is not None else None, '+.1f')} pp",
        "",
        "## Zasady i stop",
        "",
        f"- Koszt złamanej zasady (R): {cost_s}",
        f"- Reguła stopu: DD > {stop_cfg.get('max_dd_pct', 15)}% **lub** "
        f"po ≥ {stop_cfg.get('min_trades_for_pf_stop', 20)} tx PF < {stop_cfg.get('min_profit_factor', 1.0)}",
        f"- Status: **{'STOP — ' + stop_reason if stopped else stop_reason}**",
        "",
        "## Ostatnie transakcje",
        "",
    ]
    if not trades:
        lines.append("Brak zamkniętych transakcji forward.")
    else:
        lines += [
            "| Wejście | Wyjście | Symbol | R | PnL zł | Powód |",
            "|---|---|---|---:|---:|---|",
        ]
        for t in trades[-15:]:
            lines.append(
                f"| {t['entry_day']} | {t['exit_day'] or '—'} | {t['symbol']} | "
                f"{_fmt(t['r'], '+.2f')} | {_fmt(t['pnl_pln'], '+.0f')} | {t['reason'] or '—'} |"
            )
    lines.append("")
    text = "\n".join(lines)
    out = out_path or (paths["weekly"] / f"tydzien-{datetime.now(timezone.utc).strftime('%Y-%m-%d')}.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return text


def status(cfg: dict | None = None) -> str:
    cfg = cfg or load_frozen()
    paths = _paths(cfg)
    if paths["state"].with_name("STOP").exists():
        return "STOP — blokada ręczna"
    error = paths["state"].with_name("last-error.json")
    if error.exists():
        return "BŁĄD — " + json.loads(error.read_text(encoding="utf-8"))["message"]
    if not paths["state"].exists():
        return (f"Brak stanu forward ({paths['state']}). "
                f"Uruchom: python -m market_monitor.forward run")
    state = json.loads(paths["state"].read_text(encoding="utf-8"))
    prior = forward_ledger.latest(*observation_paths(paths))
    current = (prior is not None and prior["state"] == state and
               state.get("period", {}).get("end") == str(sessions.last_closed().date()))
    label = "sesja zweryfikowana" if current and state.get("quality") else "brak potwierdzenia aktualności"
    return (
        f"{cfg['name']}\n"
        f"hash {state.get('content_hash', '')[:12]}…  freeze {state.get('freeze_date')}\n"
        f"tx={state.get('trades')}  PF={_fmt(state.get('profit_factor'))}  "
        f"EV={_fmt(state.get('expectancy_r'), '+.3f')}  DD={_fmt(state.get('max_dd_pct'), '.1f')}%\n"
        f"{'STOP: ' + state.get('stop_reason', '') if state.get('stopped') else 'status: ' + label}"
    )


def run_command(cfg, *, refresh, progress=print):
    try:
        run_forward(cfg, refresh=refresh, progress=progress)
        _paths(cfg)["state"].with_name("last-error.json").unlink(missing_ok=True)
    except (RuntimeError, ValueError, sqlite3.Error, OSError, datastore.DataError) as exc:
        forward_ledger.write_json(_paths(cfg)["state"].with_name("last-error.json"),
                                  {"when": _utc_now(), "message": str(exc)})
        print(f"Przebieg forward przerwany — {exc}", file=sys.stderr)
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="market_monitor.forward", description="Forward paper na strategii v1")
    ap.add_argument("--config", default=str(DEFAULT_CFG), help="ścieżka do zamrożonego YAML")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("run", help="pobierz dane i przelicz / dopisz dziennik forward")
    p_run.add_argument("--bez-aktualizacji", action="store_true", help="nie wołaj Yahoo")
    p_week = sub.add_parser("weekly", help="raport tygodniowy po polsku")
    p_week.add_argument("--output", default=None)
    sub.add_parser("status", help="krótki stan testu forward")
    sub.add_parser("recover", help="odtwórz stan i raport z archiwum bez sieci")
    sub.add_parser("stop", help="wstrzymaj lokalny przebieg forward")
    p_hash = sub.add_parser("rehash", help="przelicz content_hash w YAML (po świadomej edycji)")
    args = ap.parse_args(argv)

    if args.cmd == "rehash":
        path = Path(args.config)
        text = path.read_text(encoding="utf-8")
        lines = []
        for line in text.splitlines(True):
            if line.startswith("content_hash:"):
                lines.append('content_hash: ""\n')
            else:
                lines.append(line)
        digest = hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()
        import re
        new = re.sub(r"^content_hash:.*$", f'content_hash: "sha256:{digest}"', text, count=1, flags=re.M)
        path.write_text(new, encoding="utf-8")
        print(f"content_hash=sha256:{digest}")
        return 0

    cfg = load_frozen(args.config)
    if args.cmd == "recover":
        print(recover(cfg)["period"])
        return 0
    if args.cmd == "stop":
        stop = _paths(cfg)["state"].with_name("STOP")
        stop.parent.mkdir(parents=True, exist_ok=True)
        stop.touch()
        print(f"STOP — wstrzymano lokalne przebiegi forward. Plik blokady {stop}")
        return 0
    if args.cmd == "run":
        return run_command(cfg, refresh=not args.bez_aktualizacji)
    if args.cmd == "weekly":
        text = weekly_report(cfg, out_path=Path(args.output) if args.output else None)
        print(text)
        return 0
    if args.cmd == "status":
        print(status(cfg))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
