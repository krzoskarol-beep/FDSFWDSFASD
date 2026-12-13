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
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from . import config, datastore, research, stats, universe
from .research import PortfolioPolicy, apply_gate, metrics, simulate_portfolio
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
            (str(pd.Timestamp(day).date()), float(eq), spy_v, None, res.open_positions),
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


FRESH_MIN_SHARE = 0.9   # sesja liczy się w forward, gdy ma ją ≥ 90% obecnych członków S&P 500


def refresh_data(cache, progress=print) -> dict[str, str]:
    """Przyrostowa aktualizacja notowań WSZYSTKICH obecnych członków S&P 500 + SPY + USD/PLN.

    Bez jawnej daty startu: gdy Yahoo zmieni korektę (dywidenda, split), seria jest pobierana od nowa
    w pełnej długości — skrócenie startu ucięłoby historię, na której liczy się badanie (od 2008).
    Zwraca spółki, których nie udało się zaktualizować (z powodem).
    """
    members = research.ensure_sp500(cache, progress=progress)
    current = sorted(members[members["end"].isna()]["symbol"].unique())
    syms = list(dict.fromkeys(current + ["SPY", "PLN=X"]))
    progress(f"Aktualizacja notowań: {len(syms)} symboli (obecny skład S&P 500, SPY, USD/PLN)…")
    failed: dict[str, str] = {}
    for i in range(0, len(syms), 100):
        failed.update(datastore.update_daily(cache, syms[i:i + 100], stooq=None).failed)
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
    last = sorted(data[s].index[-1] for s in symbols if s in data and len(data[s]))
    required = math.ceil(len(symbols) * min_share)
    if not last or len(last) < required:
        return None
    return pd.Timestamp(last[len(last) - required])


def observation_paths(paths: dict[str, Path]) -> tuple[Path, Path]:
    """Baza robocza dziennika obserwacji (poza repo) i jej niezależne archiwum JSONL (w repo).
    FORWARD_AUDIT_STREAM (np. „ci” w GitHub Actions) daje osobny łańcuch, żeby przebiegi CI i lokalne
    nie dopisywały do jednego archiwum z dwóch miejsc."""
    import os
    stream = os.environ.get("FORWARD_AUDIT_STREAM", "").strip()
    suffix = f"-{stream}" if stream else ""
    return (paths["journal"].with_name(f"observations{suffix}.sqlite"),
            paths["journal"].with_name(f"obserwacje{suffix}.jsonl"))


def run_forward(cfg: dict | None = None, *, refresh: bool = True, progress=print) -> dict:
    """Przelicz cały okres forward od dnia po freeze_date do ostatniej sesji w pamięci."""
    cfg = cfg or load_frozen()
    paths = _paths(cfg)
    freeze = pd.Timestamp(cfg["freeze_date"])
    capital = float(cfg.get("capital_pln") or config.CAPITAL)
    pol = policy_from_cfg(cfg)
    params = candle_params(cfg)

    with datastore.connect() as cache:
        if refresh:
            refresh_data(cache, progress=progress)
        progress("Ładowanie rynku US…")
        u = research.load_market("US", cache)
        members = universe.load_membership(cache, universe.SP500)
        current = sorted(members[members["end"].isna()]["symbol"].unique()) if len(members) else []
        complete = last_complete_session(u["data"], current)
        if complete is None:
            raise RuntimeError("Brak wymaganej kompletności danych rynku; forward zablokowany")
        spy = datastore.load(cache, ["SPY"], adjusted=True, with_scale=False).get("SPY")
        fx = u["fx"]

        progress(f"Kandydaci trendu (zamrożone parametry {params})…")
        st = STRATEGIES[cfg["strategy_key"]]
        cands = []
        for sym, df in u["data"].items():
            cands += st.candidates(sym, df, params, u["allowed"][sym], bench=u.get("bench"))
        # tylko wejścia po zamrożeniu
        fwd = [c for c in cands if c.entry_day is not None and c.entry_day > freeze]
        cal = u["calendar"]
        if complete is not None and len(cal) and cal[-1] > complete:
            progress(f"Uwaga: sesje po {complete.date()} ma mniej niż {FRESH_MIN_SHARE:.0%} obecnych członków "
                     f"S&P 500 — forward liczony do {complete.date()} (uruchom bez --bez-aktualizacji).")
            cal = cal[cal <= complete]
        start = freeze + pd.Timedelta(days=1)
        end = cal[-1] + pd.Timedelta(days=1) if len(cal) else start
        if start >= end:
            progress(f"Brak sesji po {freeze.date()} — forward jeszcze nie wystartował.")
            res = research.PortfolioResult([], pd.Series(dtype=float))
        else:
            progress(f"Symulacja forward {start.date()} → {cal[-1].date()} ({len(fwd)} kandydatów)…")
            res = simulate_portfolio(
                fwd, u["closes"], cal, fx, start, end, capital=capital, policy=pol,
            )
        m = metrics(res, capital)
        # SPY w PLN na ten sam okres
        spy_pln = None
        if spy is not None and len(spy) and fx is not None:
            px = spy["close"].reindex(res.equity.index).ffill()
            fxd = fx.reindex(res.equity.index).ffill().fillna(config.FX_FALLBACK)
            if len(px.dropna()):
                base = float(px.dropna().iloc[0] * fxd.loc[px.dropna().index[0]])
                spy_pln = (px * fxd) / base * capital

    conn = connect_journal(paths["journal"])
    _sync_journal(conn, cfg, res, capital, spy_pln)
    stopped, reason = check_stop(cfg, m)
    conn.execute(
        "INSERT INTO events(ts, kind, message) VALUES (?,?,?)",
        (_utc_now(), "stop" if stopped else "run", reason if stopped else
         f"Przeliczono forward: {m['trades']} transakcji, DD {m['max_dd_pct']:.1f}%"),
    )
    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('stopped', ?)", ("1" if stopped else "0",))
    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('stop_reason', ?)", (reason,))
    conn.commit()
    conn.close()

    state = {
        "strategy_id": cfg["id"],
        "content_hash": cfg["_digest"],
        "freeze_date": cfg["freeze_date"],
        "updated_at": _utc_now(),
        "trades": m["trades"],
        "profit_factor": m["profit_factor"],
        "expectancy_r": m["expectancy_r"],
        "max_dd_pct": m["max_dd_pct"],
        "net_pln": m["net_pln"],
        "cagr_pct": m["cagr_pct"],
        "stopped": stopped,
        "stop_reason": reason,
        "period": {"start": m.get("start"), "end": m.get("end")},
    }
    # Każda obserwacja trafia do dziennika tylko do dopisywania, niezależnie od odtwarzanej powtórki badawczej.
    from .audit_ledger import AuditLedger, sync_archive
    import uuid
    import os
    import tempfile

    def finite_json(value):
        if isinstance(value, float) and not math.isfinite(value):
            return None
        if isinstance(value, dict):
            return {k: finite_json(v) for k, v in value.items()}
        if isinstance(value, list):
            return [finite_json(v) for v in value]
        return value
    state = finite_json(state)
    obs_db, obs_archive = observation_paths(paths)
    sync_archive(obs_db, obs_archive)                                # odtwarza bazę z archiwum, gdy jej brak
    audit = AuditLedger(obs_db)
    audit.append(uuid.uuid4().hex, "forward_replay_observation", {
        "state": state, "git_sha": os.environ.get("GITHUB_SHA", "unknown"),
        "trades": [finite_json(vars(t)) for t in res.trades],
        "equity": [[str(d), finite_json(float(v))] for d, v in res.equity.items()],
    })
    sync_archive(obs_db, obs_archive)
    paths["state"].parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=paths["state"].parent,
                                     delete=False) as tmp:
        tmp.write(json.dumps(state, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
        tmp.flush()
        os.fsync(tmp.fileno())
        temp_name = tmp.name
    os.replace(temp_name, paths["state"])
    progress(
        f"Forward: {m['trades']} tx, PF {_fmt(m['profit_factor'])}, EV {_fmt(m['expectancy_r'], '+.3f')} R, "
        f"DD {m['max_dd_pct']:.1f}% — {reason}"
    )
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
    if eq_rows:
        series = pd.Series({pd.Timestamp(r["day"]): r["equity_pln"] for r in eq_rows})
        dd = float(research.max_drawdown_pct(series))
        net = float(series.iloc[-1] - capital)
        start, end = str(series.index[0].date()), str(series.index[-1].date())
        years = max((series.index[-1] - series.index[0]).days / 365.25, 1e-9)
        cagr = ((series.iloc[-1] / capital) ** (1 / years) - 1) * 100 if series.iloc[-1] > 0 else None
        spy = pd.Series({pd.Timestamp(r["day"]): r["spy_pln"] for r in eq_rows if r["spy_pln"] is not None})
        if len(spy) > 1:
            spy_cagr = ((spy.iloc[-1] / spy.iloc[0]) ** (1 / years) - 1) * 100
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
        f"| Transakcje | {n} | {exp.get('trades', '—')} |",
        f"| Profit factor | {_fmt(pf)} | {_fmt(exp.get('profit_factor'))} |",
        f"| EV R | {_fmt(ev, '+.3f')} | {_fmt(exp.get('expectancy_r'), '+.3f')} |",
        f"| Maks. DD | {_fmt(dd, '.1f')}% | {_fmt(exp.get('max_dd_pct'), '.1f')}% |",
        f"| CAGR | {_fmt(cagr, '+.1f')}% | {_fmt(exp.get('cagr_pct'), '+.1f')}% |",
        f"| Wynik netto | {_fmt(net, '+.0f')} zł | — |",
        "",
        "## vs SPY (ten sam okres, PLN)",
        "",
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
        lines.append("Brak zamkniętych transakcji forward (rynek po dacie zamrożenia jeszcze bez wejść).")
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
    if not paths["state"].exists():
        return (f"Brak stanu forward ({paths['state']}). "
                f"Uruchom: python -m market_monitor.forward run")
    state = json.loads(paths["state"].read_text(encoding="utf-8"))
    return (
        f"{cfg['name']}\n"
        f"hash {state.get('content_hash', '')[:12]}…  freeze {state.get('freeze_date')}\n"
        f"tx={state.get('trades')}  PF={_fmt(state.get('profit_factor'))}  "
        f"EV={_fmt(state.get('expectancy_r'), '+.3f')}  DD={_fmt(state.get('max_dd_pct'), '.1f')}%\n"
        f"{'STOP: ' + state.get('stop_reason', '') if state.get('stopped') else 'status: kontynuuj'}"
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="market_monitor.forward", description="Forward paper na strategii v1")
    ap.add_argument("--config", default=str(DEFAULT_CFG), help="ścieżka do zamrożonego YAML")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("run", help="pobierz dane i przelicz / dopisz dziennik forward")
    p_run.add_argument("--bez-aktualizacji", action="store_true", help="nie wołaj Yahoo")
    p_week = sub.add_parser("weekly", help="raport tygodniowy po polsku")
    p_week.add_argument("--output", default=None)
    sub.add_parser("status", help="krótki stan testu forward")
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
    if args.cmd == "run":
        if Path(_paths(cfg)["state"]).exists():
            st = json.loads(Path(_paths(cfg)["state"]).read_text(encoding="utf-8"))
            if st.get("stopped"):
                print(f"Test forward zatrzymany: {st.get('stop_reason')}. "
                      f"Nie uruchamiam (usuń flagę w state.json tylko świadomie).")
                return 2
        run_forward(cfg, refresh=not args.bez_aktualizacji)
        return 0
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
