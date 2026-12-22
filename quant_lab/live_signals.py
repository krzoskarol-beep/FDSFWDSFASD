"""Składniki z danych zbieranych na żywo i z dodatkowych darmowych źródeł (rozdz. 27, 31, 33).

- funding i open interest (Kraken Futures, migawki co godzinę od chwili uruchomienia — brak darmowej historii),
- głębokość księgi zleceń (Coinbase/Binance REST, migawki),
- aktywność deweloperów (GitHub: statystyki commitów repozytoriów projektów, 52 tygodnie historii),
- wiadomości o niewypłacalności (moduł wiadomości, kategoria `insolvency`).

Każda seria jest wyrównana do siatki godzinowej według chwili, w której informacja była znana
(świeca t jest decydowana na zamknięciu t+1h). Bez danych → NaN, a składnik wypada z wyniku.
"""
from __future__ import annotations

import json
from datetime import datetime

import numpy as np
import pandas as pd

from . import db

REPOS = {"BTC": "bitcoin/bitcoin", "ETH": "ethereum/go-ethereum", "SOL": "anza-xyz/agave", "BNB": "bnb-chain/bsc",
         "XRP": "XRPLF/rippled", "ADA": "IntersectMBO/cardano-node", "DOGE": "dogecoin/dogecoin",
         "AVAX": "ava-labs/avalanchego", "LINK": "smartcontractkit/chainlink", "LTC": "litecoin-project/litecoin"}

SCHEMA = """CREATE TABLE IF NOT EXISTS dev_activity(repo TEXT, symbol TEXT, week_ts INTEGER, commits INTEGER,
  fetched_at TEXT, PRIMARY KEY(repo, week_ts));"""


def _sig(x, scale: float = 1.0):
    return 1.0 / (1.0 + np.exp(-x / scale))


def _known_grid(ts: np.ndarray) -> np.ndarray:
    """Chwila t z siatki świec, od której informacja z czasu `ts` jest dostępna (decyzja na zamknięciu t+1h)."""
    return (np.ceil(ts / 3600.0) * 3600 - 3600).astype(np.int64)


def _align(s: pd.Series, index: pd.Index, limit_h: int) -> pd.Series:
    if s.empty:
        return pd.Series(np.nan, index=index)
    s = s.groupby(_known_grid(s.index.to_numpy(dtype=float))).last()
    return s.reindex(s.index.union(index)).ffill(limit=limit_h).reindex(index)


def github_get(url: str):
    """GET do publicznego API GitHub; w CI z tokenem przebiegu (wyższy limit zapytań, tylko odczyt)."""
    import os

    import requests
    h = {"Accept": "application/vnd.github+json", "User-Agent": "quant-lab-research"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    r = requests.get(url, headers=h, timeout=20)
    if r.status_code == 202:
        raise ValueError("202")
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:120]}")
    return r.json()


def fetch_dev_activity(conn, get=github_get) -> dict:
    """GitHub /stats/commit_activity: liczba commitów w każdym z ostatnich 52 tygodni.
    Odpowiedź 202 = GitHub dopiero liczy statystyki (pobranie przy następnym cyklu)."""
    conn.executescript(SCHEMA)
    out = {}
    for sym, repo in REPOS.items():
        try:
            data = get(f"https://api.github.com/repos/{repo}/stats/commit_activity")
            if not isinstance(data, list) or not data:
                out[sym] = "w przygotowaniu (GitHub liczy statystyki)"
                continue
            for w in data:
                conn.execute("INSERT OR REPLACE INTO dev_activity VALUES(?,?,?,?,?)",
                             (repo, sym, int(w["week"]), int(w["total"]), db.now_iso()))
            out[sym] = len(data)
        except ValueError:  # 202 z pustą treścią: GitHub przygotowuje statystyki
            out[sym] = "w przygotowaniu (GitHub liczy statystyki)"
        except Exception as e:  # noqa: BLE001
            out[sym] = f"błąd: {str(e)[:120]}"
    conn.commit()
    return out


def components(conn, index: pd.Index, symbols: list[str]) -> tuple[dict[str, pd.DataFrame], dict[str, pd.Series]]:
    """(składniki Opportunity, składniki Crash Risk) z danych zebranych do tej pory."""
    conn.executescript(SCHEMA)
    opp: dict[str, pd.DataFrame] = {}
    crash: dict[str, pd.Series] = {}
    der = pd.read_sql_query("SELECT ts, symbol, funding_rate, open_interest FROM derivatives", conn)
    if len(der):
        fund, oi = {}, {}
        for s in symbols:
            d = der[der["symbol"] == s].set_index("ts").sort_index()
            if len(d) < 3:
                continue
            f = d["funding_rate"].astype(float)
            z = (f - f.expanding(3).mean()) / f.expanding(3).std().replace(0, np.nan)
            # wysoki funding = zatłoczone długie pozycje → mniej atrakcyjne wejście
            fund[s] = _align(_sig(-z, 1.0), index, 3)
            o = d["open_interest"].astype(float)
            ch = np.log(o / o.shift(24).where(o.shift(24) > 0))
            oi[s] = _align(_sig(ch * 10), index, 3)
        if fund:
            opp["funding_rate"] = pd.DataFrame(fund).reindex(columns=symbols)
            opp["open_interest_change"] = pd.DataFrame(oi).reindex(columns=symbols)
            fz = pd.DataFrame(fund).mean(axis=1)
            crash["derivatives_anomaly"] = (1 - fz).reindex(index)
    bk = pd.read_sql_query("SELECT ts, symbol, bid_depth_usd, ask_depth_usd FROM book_snapshots", conn)
    if len(bk):
        dep = {}
        for s in symbols:
            d = bk[bk["symbol"] == s].groupby("ts")[["bid_depth_usd", "ask_depth_usd"]].mean().sort_index()
            if len(d) < 3:
                continue
            tot = d.sum(axis=1)
            rel = np.log(tot / tot.rolling(24, min_periods=3).median().shift(1))
            imb = (d["bid_depth_usd"] - d["ask_depth_usd"]) / tot.replace(0, np.nan)
            dep[s] = _align(_sig(rel * 2 + imb), index, 3)
        if dep:
            opp["orderbook_depth_change"] = pd.DataFrame(dep).reindex(columns=symbols)
    dv = pd.read_sql_query("SELECT symbol, week_ts, commits FROM dev_activity", conn)
    if len(dv):
        act = {}
        for s in symbols:
            d = dv[dv["symbol"] == s].set_index("week_ts")["commits"].sort_index().astype(float)
            if len(d) < 12:
                continue
            z = (d.rolling(4).mean() - d.rolling(52, min_periods=12).mean()) / d.rolling(52, min_periods=12).std()
            z.index = z.index + 7 * 86400  # liczba commitów tygodnia znana dopiero po jego zakończeniu
            act[s] = _align(_sig(z, 1.0), index, 8 * 24)
        if act:
            opp["developer_activity"] = pd.DataFrame(act).reindex(columns=symbols)
    # etap 6: ustawienie liderów Hyperliquid (publiczne pozycje) i przepływ podaży stablecoinów
    from . import sources
    cp = sources.copy_signal(conn, index, symbols)
    if cp.notna().any().any():
        opp["hl_smart_money"] = _sig(cp * 3.0).where(cp.notna())
    fl = sources.stablecoin_flow(conn, index)
    if fl.notna().any():
        # spadek podaży stablecoinów (odpływ płynności z rynku) podnosi ryzyko krachu
        crash["stablecoin_outflow"] = _sig(-fl * 100.0).where(fl.notna()).reindex(index)
    nw = pd.read_sql_query("SELECT published_at, detected_at FROM news WHERE category='insolvency'", conn)
    if len(index):
        if len(nw):
            t = np.array([max(datetime.fromisoformat(a).timestamp(), datetime.fromisoformat(b).timestamp())
                          for a, b in zip(nw["published_at"], nw["detected_at"])])
            cnt = pd.Series(1.0, index=_known_grid(t)).groupby(level=0).sum()
            hourly = cnt.reindex(cnt.index.union(index), fill_value=0.0).sort_index()
            last72 = hourly.rolling(72, min_periods=1).sum().reindex(index)
            crash["insolvency_news"] = (1 - np.exp(-last72)).fillna(0.0)
    return opp, crash


def describe(conn) -> dict:
    conn.executescript(SCHEMA)
    return {"derivatives_snapshots": conn.execute("SELECT COUNT(DISTINCT ts) FROM derivatives").fetchone()[0],
            "book_snapshots": conn.execute("SELECT COUNT(DISTINCT ts) FROM book_snapshots").fetchone()[0],
            "dev_weeks": conn.execute("SELECT COUNT(*) FROM dev_activity").fetchone()[0],
            "note": json.dumps("funding/OI/księga: historia rośnie od uruchomienia; GitHub: 52 tygodnie wstecz")}

