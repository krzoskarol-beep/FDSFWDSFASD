"""Uniwersum spółek do badań bez survivorship bias (na ile pozwalają dane).

USA: historyczny skład S&P 500 (plik `sp500_ticker_start_end.csv` z publicznego repozytorium
fja05680/sp500, zbudowany ze zmian w indeksie od 1996 r.). Spółka może być kupiona w backteście
tylko w dniach, w których należała do indeksu — także te, które potem wypadły albo zbankrutowały.
Ograniczenie: Yahoo nie ma notowań wielu spółek wycofanych z obrotu; brakujące są raportowane
jako luka pokrycia, nie ukrywane.
GPW: brak publicznego historycznego składu WIG20/mWIG40 — lista bieżąca, z jawnym ostrzeżeniem.
"""
from __future__ import annotations

import io
import logging
from typing import Callable

import pandas as pd

log = logging.getLogger(__name__)

SP500_URL = "https://raw.githubusercontent.com/fja05680/sp500/master/sp500_ticker_start_end.csv"
SP500 = "SP500"


def yahoo_ticker(ticker: str) -> str:
    """BRK.B → BRK-B (zapis Yahoo)."""
    return ticker.strip().upper().replace(".", "-")


def parse_membership(text: str) -> pd.DataFrame:
    head = text.lstrip()[:100].lower()
    if not head.startswith("ticker,start_date"):
        raise ValueError("nieoczekiwany format pliku składu indeksu")
    f = pd.read_csv(io.StringIO(text))
    f["symbol"] = f["ticker"].map(yahoo_ticker)
    f["start"] = pd.to_datetime(f["start_date"])
    f["end"] = pd.to_datetime(f["end_date"])
    return f[["symbol", "start", "end"]]


def fetch_sp500(get: Callable[[str], str] | None = None) -> pd.DataFrame:
    if get is None:
        import urllib.request

        def get(url: str) -> str:
            with urllib.request.urlopen(url, timeout=30) as resp:
                return resp.read().decode("utf-8")
    return parse_membership(get(SP500_URL))


def store(conn, index_name: str, members: pd.DataFrame) -> int:
    conn.execute("DELETE FROM membership WHERE index_name=?", (index_name,))
    rows = [(index_name, r.symbol, r.start.strftime("%Y-%m-%d"), None if pd.isna(r.end) else r.end.strftime("%Y-%m-%d"))
            for r in members.itertuples()]
    conn.executemany("INSERT OR REPLACE INTO membership VALUES (?,?,?,?)", rows)
    conn.commit()
    return len(rows)


def load_membership(conn, index_name: str) -> pd.DataFrame:
    rows = conn.execute("SELECT symbol, start, end FROM membership WHERE index_name=?", (index_name,)).fetchall()
    f = pd.DataFrame([dict(r) for r in rows], columns=["symbol", "start", "end"])
    f["start"] = pd.to_datetime(f["start"])
    f["end"] = pd.to_datetime(f["end"])
    return f


def members_since(members: pd.DataFrame, since: str) -> list[str]:
    """Spółki, które należały do indeksu w dowolnym momencie od `since`."""
    m = members[members["end"].isna() | (members["end"] >= pd.Timestamp(since))]
    return sorted(m["symbol"].unique())


def membership_mask(members: pd.DataFrame, symbol: str, index: pd.DatetimeIndex) -> pd.Series:
    """True w dniach, w których spółka była w indeksie (koniec okresu wyłącznie)."""
    out = pd.Series(False, index=index)
    for r in members[members["symbol"] == symbol].itertuples():
        end = r.end if not pd.isna(r.end) else pd.Timestamp.max
        out |= (index >= r.start) & (index < end)
    return out


def coverage(members: pd.DataFrame, have: set[str], since: str) -> dict:
    wanted = members_since(members, since)
    got = [s for s in wanted if s in have]
    return {"wanted": len(wanted), "have": len(got), "pct": 100.0 * len(got) / max(len(wanted), 1),
            "missing": sorted(set(wanted) - set(got))}
