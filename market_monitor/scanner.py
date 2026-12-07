"""Skaner dzienny: trend, momentum, RSI, wolumen względny i odległość od rocznego maksimum."""
from __future__ import annotations

import pandas as pd

from .indicators import atr, rsi, sma

# Domyślna lista obserwowanych spółek (edytowalna w tabeli watchlist)
DEFAULT_WATCHLIST = {
    "GPW": [
        "PKO.WA", "PEO.WA", "SPL.WA", "MBK.WA", "ALR.WA", "PZU.WA", "KGH.WA", "PKN.WA", "PGE.WA",
        "LPP.WA", "CDR.WA", "ALE.WA", "DNP.WA", "KRU.WA", "CPS.WA", "KTY.WA", "BDX.WA", "OPL.WA",
        "PCO.WA", "ZAB.WA", "BFT.WA", "XTB.WA", "CCC.WA", "TXT.WA", "ATD.WA", "ACP.WA", "JSW.WA",
        "11B.WA", "ASB.WA", "CRI.WA",
    ],
    "US": [
        "SPY", "QQQ", "IWM", "XLE", "XLV", "XLU", "XLF", "XLK", "XLP", "GLD", "TLT",
        "NVDA", "AVGO", "MSFT", "AAPL", "AMZN", "GOOGL", "META", "TSLA", "AMD", "MU",
        "DOCU", "S", "FTNT", "CRWD", "PANW", "ORCL", "ADBE", "SNPS", "XOM", "CVX", "LLY", "UNH", "JPM",
    ],
}


def daily_metrics(df: pd.DataFrame) -> dict | None:
    """df: świece dzienne (min. ~60 sesji)."""
    df = df.dropna(subset=["close"])
    if len(df) < 30:
        return None
    c = df["close"]
    last = float(c.iloc[-1])
    vol20 = df["volume"].iloc[-21:-1].mean()
    hi52 = float(df["high"].iloc[-252:].max())
    s50, s200 = sma(c, 50).iloc[-1], sma(c, 200).iloc[-1]
    m = {
        "last": round(last, 4),
        "chg_1d": round((last / c.iloc[-2] - 1) * 100, 2),
        "chg_5d": round((last / c.iloc[-6] - 1) * 100, 2) if len(c) > 6 else None,
        "chg_21d": round((last / c.iloc[-22] - 1) * 100, 2) if len(c) > 22 else None,
        "rsi14": round(float(rsi(c).iloc[-1]), 1),
        "atr_pct": round(float(atr(df).iloc[-1]) / last * 100, 2),
        "relvol": round(float(df["volume"].iloc[-1] / vol20), 2) if vol20 else None,
        "from_52w_high": round((last / hi52 - 1) * 100, 2),
        "above_sma50": bool(last > s50) if pd.notna(s50) else None,
        "above_sma200": bool(last > s200) if pd.notna(s200) else None,
    }
    # Szablon trendu Minerviniego (SEPA): ile z 7 warunków cenowych jest spełnionych
    s150 = sma(c, 150).iloc[-1]
    s200_prev = sma(c, 200).iloc[-22] if len(c) > 222 else None
    lo52 = float(df["low"].iloc[-252:].min())
    tt = [
        pd.notna(s150) and pd.notna(s200) and last > s150 and last > s200,
        pd.notna(s150) and pd.notna(s200) and s150 > s200,
        s200_prev is not None and pd.notna(s200_prev) and s200 > s200_prev,
        pd.notna(s50) and pd.notna(s150) and s50 > s150,
        pd.notna(s50) and last > s50,
        last >= lo52 * 1.30,
        last >= hi52 * 0.75,
    ]
    m["trend_template"] = int(sum(bool(x) for x in tt))
    # Płynność: średni dzienny obrót z 20 sesji (w mln, w walucie notowań)
    m["turnover_m"] = round(float((df["close"] * df["volume"]).iloc[-21:-1].mean()) / 1e6, 2)
    m["score"] = score(m)
    m["setup"] = classify(m)
    return m


def score(m: dict) -> float:
    """Ranking momentum z trendem: wyżej = mocniejszy kandydat do gry na wybicie."""
    s = 0.0
    s += 2 if m.get("above_sma50") else -2
    s += 1 if m.get("above_sma200") else -1
    s += max(-3, min(3, (m.get("chg_21d") or 0) / 5))
    s += max(-2, min(2, (m.get("relvol") or 1) - 1))
    s += 1.5 if (m.get("from_52w_high") or -100) > -5 else 0
    s -= 1.5 if (m.get("rsi14") or 50) > 80 else 0
    s += 0.5 * max(0, (m.get("trend_template") or 0) - 4)
    if m.get("turnover_m") is not None and m["turnover_m"] < 2:   # mało płynna spółka
        s -= 3
    return round(s, 2)


def classify(m: dict) -> str:
    if (m.get("from_52w_high") or -100) > -3 and m.get("above_sma50") and (m.get("relvol") or 0) >= 1.2:
        return "wybicie/nowe maksima"
    if m.get("above_sma200") and (m.get("rsi14") or 50) < 35:
        return "wyprzedanie w trendzie wzrostowym"
    if (m.get("rsi14") or 50) < 25:
        return "skrajne wyprzedanie"
    if abs(m.get("chg_1d") or 0) >= 5 and (m.get("relvol") or 0) >= 2:
        return "ruch na wiadomości"
    if m.get("above_sma50") and m.get("above_sma200"):
        return "trend wzrostowy"
    if m.get("above_sma50") is False and m.get("above_sma200") is False:
        return "trend spadkowy"
    return "neutralny"
