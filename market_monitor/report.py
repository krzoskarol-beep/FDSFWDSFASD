"""Raport tygodniowy i dopisek dziennika w Markdownzie."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import db
from .series import balance_until, local_date, trades_from_conn
from .stats import Trade, format_report

JOURNAL_START = "<!-- MARKET_MONITOR_JOURNAL:START -->"
JOURNAL_END = "<!-- MARKET_MONITOR_JOURNAL:END -->"


def parse_week(spec: str | None, today: date | None = None) -> tuple[date, date, str]:
    """Poniedziałek–niedziela. `spec` w postaci `2026-W50`. Bez spec: bieżący tydzień w Warszawie."""
    if spec:
        match = re.fullmatch(r"(\d{4})-W(\d{1,2})", spec.strip().upper())
        if not match:
            raise ValueError("tydzień w formacie RRRR-Wnn, np. 2026-W50")
        year, week = int(match.group(1)), int(match.group(2))
        start = date.fromisocalendar(year, week, 1)
        end = date.fromisocalendar(year, week, 7)
        return start, end, f"{year}-W{week:02d}"
    today = today or datetime.now(ZoneInfo("Europe/Warsaw")).date()
    iso = today.isocalendar()
    start = date.fromisocalendar(iso.year, iso.week, 1)
    end = date.fromisocalendar(iso.year, iso.week, 7)
    return start, end, f"{iso.year}-W{iso.week:02d}"


def _pln(value: float) -> str:
    return f"{value:.2f} zł"


def _r(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f} R"


def _rules_label(flag: bool | None) -> str:
    if flag is True:
        return "tak"
    if flag is False:
        return "nie"
    return "—"


def _trade_rows(trades: list[Trade]) -> str:
    if not trades:
        return "Brak zamkniętych transakcji w tym tygodniu.\n"
    lines = [
        "| # | Zamknięcie | Spółka | Wynik | R | Wyjście | Zasady | Emocja | Błąd | Notatka |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for trade in trades:
        lines.append(
            "| {id} | {ts} | {sym} | {pnl} | {r} | {exit} | {rules} | {emo} | {mis} | {note} |".format(
                id=trade.order_id if trade.order_id is not None else "—",
                ts=trade.closed_at,
                sym=trade.symbol,
                pnl=f"{trade.pnl_pln:+.2f} zł",
                r=_r(trade.r_multiple),
                exit=trade.exit_reason or "—",
                rules=_rules_label(trade.rules_followed),
                emo=trade.emotion or "—",
                mis=trade.mistake or "—",
                note=trade.note or "—",
            )
        )
    return "\n".join(lines) + "\n"


def render_weekly(conn, start: date, end: date, label: str) -> str:
    """Markdown jednego tygodnia: saldo, transakcje, statystyki serii, lista złamanych zasad."""
    trades = [t for t in trades_from_conn(conn) if start <= local_date(t.closed_at) <= end]
    opening = balance_until(conn, start - timedelta(days=1))
    closing = balance_until(conn, end)
    broken = [t for t in trades if t.rules_followed is False]
    parts = [
        f"# Raport tygodniowy {label}",
        "",
        f"Tydzień {start.isoformat()} – {end.isoformat()} (daty zamknięcia w czasie warszawskim).",
        "Seria transakcji, nie pojedynczy wynik. Poniżej liczby tylko z tego tygodnia.",
        "",
        f"- Saldo na początek tygodnia: {_pln(opening)}",
        f"- Saldo na koniec tygodnia: {_pln(closing)}",
        f"- Wynik tygodnia: {closing - opening:+.2f} zł",
        "",
        "## Transakcje",
        "",
        _trade_rows(trades).rstrip(),
        "",
        "## Statystyki",
        "",
        format_report(trades, db.START_CAPITAL, overall_title="Ten tydzień"),
        "",
        "## Złamane zasady",
        "",
    ]
    if not broken:
        parts.append("Brak transakcji ze złamanymi zasadami.")
    else:
        for trade in broken:
            bits = [f"- #{trade.order_id} {trade.symbol} {trade.closed_at}: {trade.pnl_pln:+.2f} zł ({_r(trade.r_multiple)})"]
            if trade.mistake:
                bits.append(f"błąd: {trade.mistake}")
            if trade.emotion:
                bits.append(f"emocja: {trade.emotion}")
            if trade.note:
                bits.append(f"notatka: {trade.note}")
            parts.append(". ".join(bits) + ".")
    parts.append("")
    return "\n".join(parts)


def render_journal_section(trades: list[Trade]) -> str:
    """Treść dopisywana do dziennika między znacznikami."""
    lines = [
        "## Dziennik z bazy (uzupełniany komendą `journal --export`)",
        "",
        "| # | Zamknięcie | Spółka | Wynik | R | Zasady | Emocja | Błąd | Notatka |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    if not trades:
        lines.append("| — | — | — | — | — | — | — | — | brak zamkniętych transakcji |")
    for trade in trades:
        lines.append(
            "| {id} | {ts} | {sym} | {pnl} | {r} | {rules} | {emo} | {mis} | {note} |".format(
                id=trade.order_id if trade.order_id is not None else "—",
                ts=trade.closed_at,
                sym=trade.symbol,
                pnl=f"{trade.pnl_pln:+.2f} zł",
                r=_r(trade.r_multiple),
                rules=_rules_label(trade.rules_followed),
                emo=trade.emotion or "—",
                mis=trade.mistake or "—",
                note=trade.note or "—",
            )
        )
    lines.append("")
    return "\n".join(lines)


def upsert_marked_section(path: Path, body: str, start: str = JOURNAL_START, end: str = JOURNAL_END) -> None:
    """Wstawia albo podmienia blok między znacznikami. Reszta pliku zostaje."""
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    block = f"{start}\n{body.rstrip()}\n{end}\n"
    if start in existing and end in existing:
        pre = existing.split(start, 1)[0].rstrip()
        post = existing.split(end, 1)[1].lstrip("\n")
        text = pre + "\n\n" + block
        if post:
            text += "\n" + post
        if not text.endswith("\n"):
            text += "\n"
        path.write_text(text, encoding="utf-8")
        return
    sep = "" if (not existing or existing.endswith("\n")) else "\n"
    path.write_text(existing + sep + "\n" + block, encoding="utf-8")
