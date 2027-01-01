"""Uniwersum spółek do badań bez survivorship bias (na ile pozwalają dane).

USA: historyczny skład S&P 500 (plik `S&P 500 Ticker Intervals.csv` z publicznego repozytorium
fja05680/sp500, zbudowany ze zmian w indeksie od 1996 r.). Spółka może być kupiona w backteście
tylko w dniach, w których należała do indeksu — także te, które potem wypadły albo zbankrutowały.
Ograniczenie: Yahoo nie ma notowań wielu spółek wycofanych z obrotu; brakujące są raportowane
jako luka pokrycia, nie ukrywane.
GPW: od 2020-03-20 skład WIG20 point-in-time (`data/wig20.csv` z antekipod-pixel/wig20-constituents,
MIT/CC0). Wcześniej i poza WIG20 — lista bieżąca z jawnym ostrzeżeniem.
"""
from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import Callable

import pandas as pd

log = logging.getLogger(__name__)

SP500_URL = "https://raw.githubusercontent.com/fja05680/sp500/master/S%26P%20500%20Ticker%20Intervals.csv"
SP500 = "SP500"
WIG20 = "WIG20"
WIG20_CSV = Path(__file__).resolve().parent / "data" / "wig20.csv"
WIG20_HORIZON = pd.Timestamp("2020-03-20")


def yahoo_ticker(ticker: str) -> str:
    """BRK.B → BRK-B (zapis Yahoo)."""
    return ticker.strip().upper().replace(".", "-")


def parse_membership(text: str) -> pd.DataFrame:
    f = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    required = {"ticker", "start_date", "end_date"}
    if not required.issubset(f.columns) or f.empty:
        raise ValueError("nieoczekiwany format pliku składu indeksu")
    if f["ticker"].str.strip().eq("").any() or f["start_date"].str.strip().eq("").any():
        raise ValueError("brak tickera lub początku okresu składu indeksu")
    f["symbol"] = f["ticker"].map(yahoo_ticker)
    f["start"] = pd.to_datetime(f["start_date"], format="%Y-%m-%d")
    f["end"] = pd.to_datetime(f["end_date"].replace("", None), format="%Y-%m-%d")
    if (f["end"].notna() & (f["end"] < f["start"])).any():
        raise ValueError("koniec okresu poprzedza jego początek")
    return f[["symbol", "start", "end"]]


def fetch_sp500(get: Callable[[str], str] | None = None) -> pd.DataFrame:
    if get is None:
        import urllib.request

        def get(url: str) -> str:
            with urllib.request.urlopen(url, timeout=30) as resp:
                return resp.read().decode("utf-8")
    try:
        return parse_membership(get(SP500_URL))
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Nie udało się pobrać składu S&P 500 ({SP500_URL}): {exc}") from exc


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


def wig20_yahoo(symbol: str) -> str:
    """acp.pl → ACP.WA (zapis Yahoo dla GPW)."""
    s = symbol.strip().lower()
    if s.endswith(".pl"):
        s = s[:-3]
    return f"{s.upper()}.WA"


def load_wig20(path: Path | str | None = None) -> pd.DataFrame:
    """Skład WIG20 point-in-time → ramka symbol/start/end jak dla S&P 500.

    Dane: antekipod-pixel/wig20-constituents (MIT/CC0). Ziarnistość kwartalna — wejście/wyjście
    specjalne może być opóźnione do następnej rewizji.
    """
    p = Path(path) if path else WIG20_CSV
    rows = []
    with p.open(encoding="utf-8") as fh:
        text = "\n".join(line for line in fh if not line.startswith("#"))
    frame = pd.read_csv(io.StringIO(text))
    for r in frame.itertuples(index=False):
        end = getattr(r, "end", None)
        if end is None or (isinstance(end, float) and pd.isna(end)) or (isinstance(end, str) and not str(end).strip()):
            end_ts = pd.NaT
        else:
            # CSV ma koniec włącznie; membership_mask używa końca wyłącznie → +1 dzień.
            end_ts = pd.Timestamp(end) + pd.Timedelta(days=1)
        rows.append({"symbol": wig20_yahoo(str(r.symbol)), "start": pd.Timestamp(r.start), "end": end_ts})
    return pd.DataFrame(rows, columns=["symbol", "start", "end"])


def ensure_wig20(conn) -> pd.DataFrame:
    """Wczytuje WIG20 z pliku do tabeli membership (nadpisuje poprzedni zapis WIG20)."""
    members = load_wig20()
    store(conn, WIG20, members)
    return members
