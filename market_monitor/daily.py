"""Codzienna praca systemu: jeden idempotentny cykl uruchamiany z harmonogramu.

Fazy wynikają z godziny (czas warszawski), cykl można uruchamiać wielokrotnie:
- przed sesją (GPW 8:00–9:00, USA 14:30–15:30): dane, kontrola jakości, plan (sygnały z ostatniej sesji);
- w trakcie sesji: monitoring danych i limitów (wejścia/wyjścia rozliczane po zakończeniu świecy dziennej);
- po sesji (GPW po 17:10, USA po 22:10): rozliczenie, dziennik, raport dnia;
- niedziela: raport tygodniowy.
Handlują wyłącznie strategie dopuszczone przez bramkę. Każde zdarzenie → alert (sygnał, wejście, stop, cel,
limit, błąd danych).
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import alerts, config, datastore, db, modes, paper, research, universe
from .markets import market_of
from .strategies import STRATEGIES

log = logging.getLogger(__name__)
WARSAW = ZoneInfo("Europe/Warsaw")
REPORT_DIR = Path("paper-trading")


def phase(now: datetime) -> str:
    local = now.astimezone(WARSAW)
    t = local.time()
    if local.weekday() >= 5:
        return "weekend"
    if t < time(9, 0):
        return "przed sesją GPW"
    if t < time(15, 30):
        return "sesja GPW" if t < time(14, 30) else "przed sesją USA"
    if t < time(17, 10):
        return "sesja GPW i USA"
    if t < time(22, 10):
        return "sesja USA"
    return "po sesjach"


@dataclass
class CycleReport:
    now: str
    phase: str
    data: list[str] = field(default_factory=list)
    books: list[paper.BookReport] = field(default_factory=list)
    alerts_sent: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _universe(market: str, cache) -> list[str]:
    from .scanner import DEFAULT_WATCHLIST

    if market == "US":
        members = universe.load_membership(cache, universe.SP500)
        if len(members):
            return sorted(members[members["end"].isna()]["symbol"].unique())
    return list(DEFAULT_WATCHLIST[market])


def run_cycle(conn, now: datetime | None = None, send=alerts.send, cache=None, update: bool = True) -> CycleReport:
    from .swing import in_time
    from .swing_live import next_session_not_started, session_complete

    now = now or datetime.now(timezone.utc)
    rep = CycleReport(now.strftime("%Y-%m-%dT%H:%M:%SZ"), phase(now))
    own = cache is None
    cache = cache or datastore.connect()
    try:
        approved = research.approved(conn)
        if not approved:
            rep.notes.append("Żadna strategia nie jest dopuszczona przez bramkę badania — brak nowych zleceń "
                             "(raport: paper-trading/badanie-strategii.md).")
        for strategy, markets in approved.items():
            if strategy not in STRATEGIES or strategy == "orb":
                continue                       # ORB ma własną ścieżkę (cmd_place) z tą samą bramką
            for market, info in markets.items():
                syms = _universe(market, cache)
                if update:
                    upd = datastore.update_daily(cache, syms + ["PLN=X"])
                    for sym, why in upd.failed.items():
                        rep.data.append(f"{sym}: {why}")
                data = datastore.load(cache, syms, adjusted=True, with_scale=True,
                                      start=str((now - timedelta(days=800)).date()))
                ok, issues = datastore.screen(data, cache)
                for i in issues:
                    if i.severity == datastore.ERROR:
                        rep.data.append(f"{i.symbol}: {i.message}")
                fxf = datastore.load(cache, ["PLN=X"], adjusted=False).get("PLN=X")
                mode = modes.get_mode(conn, strategy, market)
                try:
                    br = paper.run(conn, strategy, market, info["params"] or STRATEGIES[strategy].grid[0], ok,
                               None if fxf is None else fxf["close"], now, session_complete,
                               next_session_not_started, in_time, sectors=datastore.sector_lookup(cache), mode=mode)
                except RuntimeError as exc:
                    rep.data.append(f"{strategy} {market}: {exc}")
                    continue
                rep.books.append(br)
                msg = modes.enforce_kill_switch(conn, strategy, market, now)
                if msg:
                    br.alerts.append(("limit", msg))
                for kind, text in br.alerts:
                    rep.alerts_sent.append(f"{kind}: {send(conn, kind, text)}")
        for d in rep.data:
            rep.alerts_sent.append(f"błąd danych: {send(conn, 'błąd danych', d)}")
    finally:
        if own:
            cache.close()
    return rep


# ------------------------------------------------------------------ raporty

def _fmt(v, f):
    return "—" if v is None else format(v, f)


def daily_report(conn, day: date, rep: CycleReport | None = None) -> str:
    paper.ensure_schema(conn)
    lines = [f"# Raport dnia {day}", ""]
    appr = research.approved(conn)
    if appr:
        lines.append("Strategie dopuszczone: " + ", ".join(f"{s} ({', '.join(m)})" for s, m in appr.items()) + ".")
    else:
        lines.append("Strategie dopuszczone: **żadna** — system nie składa zleceń (ochrona kapitału).")
    lines.append("")
    for b in conn.execute("SELECT DISTINCT strategy, market FROM book_equity").fetchall():
        s, m = b["strategy"], b["market"]
        eq = paper.equity_series(conn, s, m)
        lines.append(f"## {s} — {m} ({modes.get_mode(conn, s, m)})")
        lines.append(f"- Kapitał: {eq.iloc[-1]:,.2f} zł (start {config.CAPITAL:,.0f} zł)")
        for t in paper.open_trades(conn, s, m):
            lines.append(f"- Otwarta: {t['symbol']} {t['qty']} szt. od {t['entry_day']} po {t['entry']:.2f}, "
                         f"stop {t['stop']:.2f}")
        for t in conn.execute("SELECT * FROM book_trades WHERE strategy=? AND market=? AND exit_day=?",
                              (s, m, str(day))):
            lines.append(f"- Zamknięta dziś: {t['symbol']} {t['pnl_pln']:+.2f} zł ({_fmt(t['r'], '+.2f')} R), "
                         f"{t['reason']}")
        for o in conn.execute("SELECT * FROM book_orders WHERE strategy=? AND market=? AND status IN "
                              "('oczekuje','do potwierdzenia','potwierdzone')", (s, m)):
            lines.append(f"- Zlecenie #{o['id']} {o['symbol']}: {o['how']} ({o['status']})")
        lines.append("")
    if rep:
        if rep.data:
            lines += ["## Błędy danych (spółki bez handlu)", ""] + [f"- {d}" for d in rep.data] + [""]
        if rep.notes:
            lines += [f"- {n}" for n in rep.notes] + [""]
    lines += ["## Dziennik psychologiczny", ""] + _rules_lines(conn)
    return "\n".join(lines) + "\n"


def _rules_lines(conn) -> list[str]:
    st = paper.rules_stats(conn)
    out = []
    for label, s in st.items():
        out.append(f"- {label}: {s['n']} transakcji, trafność {_fmt(s['win_rate_pct'], '.0f')}%, "
                   f"expectancy {_fmt(s['expectancy_r'], '+.2f')} R, wynik {s['pnl_pln']:+.2f} zł")
    return out


def weekly_report(conn, week_end: date) -> str:
    paper.ensure_schema(conn)
    start = week_end - timedelta(days=6)
    lines = [f"# Raport tygodniowy {start} → {week_end}", ""]
    rows = conn.execute("SELECT * FROM research_results WHERE id IN (SELECT MAX(id) FROM research_results "
                        "GROUP BY strategy, market)").fetchall() if _has(conn, "research_results") else []
    lines += ["## Bramka strategii (ostatnie badanie)", ""]
    for r in rows:
        m = json.loads(r["metrics"])
        lines.append(f"- {r['strategy']} {r['market']}: **{r['status']}** — {m['trades']} transakcji OOS, "
                     f"expectancy {_fmt(m['expectancy_r'], '+.3f')} R, PF {_fmt(m['profit_factor'], '.2f')}, "
                     f"DD {m['max_dd_pct']:.1f}%")
    if not rows:
        lines.append("- brak badania — uruchom `python -m market_monitor badanie`")
    lines += ["", "## Transakcje tygodnia", ""]
    trades = conn.execute("SELECT * FROM book_trades WHERE exit_day BETWEEN ? AND ? ORDER BY exit_day",
                          (str(start), str(week_end))).fetchall()
    for t in trades:
        lines.append(f"- {t['exit_day']} {t['strategy']} {t['symbol']}: {t['pnl_pln']:+.2f} zł "
                     f"({_fmt(t['r'], '+.2f')} R), {t['reason']}, zasady: "
                     f"{'tak' if t['rules_followed'] == 1 else ('nie' if t['rules_followed'] == 0 else '—')}")
    if not trades:
        lines.append("- brak zamkniętych transakcji")
    lines += ["", "## Dziennik psychologiczny (cała historia)", ""] + _rules_lines(conn)
    n_alerts = conn.execute("SELECT COUNT(*) FROM alerts WHERE ts >= ?", (str(start),)).fetchone()[0] \
        if _has(conn, "alerts") else 0
    lines += ["", f"Alerty w tygodniu: {n_alerts}."]
    return "\n".join(lines) + "\n"


def _has(conn, table: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is not None


def write_reports(conn, now: datetime, rep: CycleReport, out_dir: Path = REPORT_DIR) -> list[Path]:
    """Po sesjach: raport dnia; w niedzielę: raport tygodniowy. Zwraca zapisane pliki."""
    local = now.astimezone(WARSAW)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    if rep.phase in ("po sesjach",) or local.weekday() >= 5:
        p = out_dir / "dzienne" / f"dzien-{local.date()}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(daily_report(conn, local.date(), rep), encoding="utf-8")
        written.append(p)
    if local.weekday() == 6:
        p = out_dir / f"tydzien-{local.date()}.md"
        p.write_text(weekly_report(conn, local.date()), encoding="utf-8")
        written.append(p)
    return written
