"""Zamknięte transakcje z bazy, z uzupełnionym R, jeśli starszy zapis go nie ma."""
from __future__ import annotations

from datetime import date

import pandas as pd

from . import costs, db
from .markets import market_of
from .stats import Trade

_WARSAW = "Europe/Warsaw"


def as_utc(value) -> pd.Timestamp:
    ts = pd.Timestamp(value)
    if ts.tzinfo is None:
        return ts.tz_localize("UTC")
    return ts.tz_convert("UTC")


def local_date(value, tz: str = _WARSAW) -> date:
    return as_utc(value).tz_convert(tz).date()


def _infer_risk(conn, row) -> float | None:
    risk = row["risk_pln"]
    if risk is not None and float(risk) > 0:
        return float(risk)
    buy = conn.execute(
        "SELECT price, fee FROM fills WHERE order_id=? AND reason='entry' ORDER BY id LIMIT 1",
        (row["id"],),
    ).fetchone()
    if buy is None or row["stop"] is None:
        return None
    risk = costs.initial_risk_pln(
        market_of(row["symbol"]),
        buy["price"],
        buy["fee"] or 0.0,
        row["stop"],
        row["qty"],
        row["fx"] or 1.0,
    )
    return round(risk, 2) if risk > 0 else None


def trades_from_conn(conn) -> list[Trade]:
    """Transakcje z księgi, od najstarszego zamknięcia. Brakujące R dopisuje do zlecenia."""
    rows = conn.execute(
        """
        SELECT o.id, o.symbol, o.qty, o.stop, o.fx, o.risk_pln, o.r_multiple,
               l.amount AS pnl, l.ts AS closed_at,
               j.rules_followed, j.emotion, j.mistake, j.note AS jnote
        FROM orders o
        JOIN ledger l ON l.order_id = o.id
        LEFT JOIN journal j ON j.order_id = o.id
        ORDER BY l.ts, o.id
        """
    ).fetchall()
    dirty = False
    trades: list[Trade] = []
    for row in rows:
        risk = _infer_risk(conn, row)
        r_value = row["r_multiple"]
        if r_value is None and risk:
            r_value = round(float(row["pnl"]) / risk, 4)
            conn.execute(
                "UPDATE orders SET r_multiple=?, risk_pln=COALESCE(risk_pln, ?) WHERE id=?",
                (r_value, risk, row["id"]),
            )
            dirty = True
        rules = row["rules_followed"]
        exit_reason = conn.execute(
            "SELECT reason FROM fills WHERE order_id=? AND side='sell' ORDER BY id DESC LIMIT 1",
            (row["id"],),
        ).fetchone()
        trades.append(
            Trade(
                pnl_pln=float(row["pnl"]),
                r_multiple=None if r_value is None else float(r_value),
                rules_followed=None if rules is None else bool(rules),
                symbol=row["symbol"],
                closed_at=row["closed_at"],
                emotion=row["emotion"],
                mistake=row["mistake"],
                note=row["jnote"],
                order_id=row["id"],
                exit_reason=None if exit_reason is None else exit_reason["reason"],
            )
        )
    if dirty:
        conn.commit()
    return trades


def balance_until(conn, end: date | None) -> float:
    """Saldo księgi do dnia `end` włącznie (czas warszawski). `None` = całe saldo."""
    total = 0.0
    for ts, amount in conn.execute("SELECT ts, amount FROM ledger"):
        if end is None or local_date(ts) <= end:
            total += float(amount)
    return total
