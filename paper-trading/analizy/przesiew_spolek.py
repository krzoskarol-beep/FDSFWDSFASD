"""Przesiew spółek S&P 500: trend + jakość + rozsądna wycena (analiza osobista, poza systemem).

To NIE jest strategia z bramką walidacji i nie generuje zleceń. Kryteria ustalone przed
uruchomieniem, nie dopasowywane pod wynik:
  Etap 1 (cena, z lokalnej pamięci notowań):
    - kurs > SMA200 i SMA50 > SMA200 (trend wzrostowy),
    - zwrot 6 mies. lepszy niż SPY,
    - nie dalej niż 15% nad SMA50 i nie więcej niż 15% pod szczytem 52 tyg. (nie gonimy pionowych ruchów),
    - zmienność roczna < 40%.
  Etap 2 (fundamenty z Yahoo):
    - prognozowany C/Z (forward P/E) od 0 do 25,
    - wzrost zysku r/r > 5% i przychodów > 3%,
    - dodatni wolny przepływ gotówki,
    - dług/kapitał < 200% (gdy podany).
  Ocena: średnia z rang — tańszy forward P/E, wyższa stopa FCF, wyższy wzrost zysku, mniejsza zmienność.

Uruchom: python paper-trading/analizy/przesiew_spolek.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from market_monitor import datastore, research, universe  # noqa: E402

OUT = Path(__file__).with_name(f"przesiew-{pd.Timestamp.today():%Y-%m-%d}.md")


def price_stage(stocks: dict[str, pd.DataFrame], spy: pd.DataFrame) -> pd.DataFrame:
    spy_c = spy["close"]
    spy6 = spy_c.iloc[-1] / spy_c.iloc[-127] - 1
    rows = []
    for s, df in stocks.items():
        c = df["close"].dropna()
        if len(c) < 260:
            continue
        sma50, sma200 = c.rolling(50).mean().iloc[-1], c.rolling(200).mean().iloc[-1]
        last = c.iloc[-1]
        r6 = last / c.iloc[-127] - 1
        hi = c.iloc[-252:].max()
        vol = c.pct_change().iloc[-252:].std() * np.sqrt(252)
        ok = (last > sma200 and sma50 > sma200 and r6 > spy6
              and last / sma50 - 1 <= 0.15 and last / hi - 1 >= -0.15 and vol < 0.40)
        if ok:
            rows.append(dict(symbol=s, kurs=last, r6=r6, od_szczytu=last / hi - 1,
                             nad_sma50=last / sma50 - 1, zmiennosc=vol))
    return pd.DataFrame(rows), spy6


def fundamentals(symbols: list[str]) -> pd.DataFrame:
    import yfinance as yf

    rows = []
    for i, s in enumerate(symbols, 1):
        info = None
        for attempt in range(3):
            try:
                info = yf.Ticker(s).info
                break
            except Exception:
                time.sleep(2 + 3 * attempt)
        if not info:
            continue
        mc, fcf = info.get("marketCap"), info.get("freeCashflow")
        rows.append(dict(
            symbol=s, nazwa=info.get("shortName"), sektor=info.get("sector"),
            fpe=info.get("forwardPE"), tpe=info.get("trailingPE"),
            wzrost_zysku=info.get("earningsGrowth"), wzrost_przych=info.get("revenueGrowth"),
            fcf_yield=(fcf / mc) if fcf and mc else None, dlug_kap=info.get("debtToEquity"),
            cel=info.get("targetMeanPrice"), analitycy=info.get("numberOfAnalystOpinions"),
            marza=info.get("profitMargins")))
        if i % 25 == 0:
            print(f"fundamenty: {i}/{len(symbols)}", flush=True)
        time.sleep(0.3)
    return pd.DataFrame(rows)


def main() -> None:
    with datastore.connect() as cache:
        m = universe.load_membership(cache, universe.SP500)
        members = sorted(m[m["end"].isna()]["symbol"].unique())
        start = (pd.Timestamp.today() - pd.DateOffset(years=2)).strftime("%Y-%m-%d")
        stocks = {s: research.clean_daily(df) for s, df in
                  datastore.load(cache, members, adjusted=True, start=start).items()}
        spy = datastore.load(cache, ["SPY"], adjusted=True, start=start)["SPY"]
    day = spy.index[-1].date()
    p, spy6 = price_stage(stocks, spy)
    print(f"Etap 1: {len(p)}/{len(stocks)} spółek w trendzie (SPY 6 mies. {spy6:+.1%})", flush=True)
    f = fundamentals(list(p["symbol"]))
    d = p.merge(f, on="symbol")
    ok = d[(d.fpe > 0) & (d.fpe <= 25) & (d.wzrost_zysku > 0.05) & (d.wzrost_przych > 0.03)
           & (d.fcf_yield > 0) & ((d.dlug_kap.isna()) | (d.dlug_kap < 200))].copy()
    ok["ocena"] = (ok.fpe.rank() + ok.fcf_yield.rank(ascending=False)
                   + ok.wzrost_zysku.rank(ascending=False) + ok.zmiennosc.rank()) / 4
    ok["potencjal"] = ok.cel / ok.kurs - 1
    ok = ok.sort_values("ocena")
    print(f"Etap 2: {len(ok)} spółek przeszło fundamenty", flush=True)

    lines = [f"# Przesiew S&P 500 — trend + jakość + wycena ({day})", "",
             "Analiza osobista, poza systemem: **nie jest strategią z bramką walidacji i nie jest poradą "
             "inwestycyjną**. Kryteria w nagłówku `przesiew_spolek.py`, ustalone przed uruchomieniem.", "",
             f"Etap 1 (trend, cena): {len(p)} z {len(stocks)} spółek. Etap 2 (fundamenty): {len(ok)}.", "",
             "| # | Spółka | Sektor | Kurs $ | 6 mies. | Od szczytu | Fwd P/E | Wzrost zysku | Wzrost przych. | FCF yield | Zmienność | Cel analityków |",
             "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for n, r in enumerate(ok.itertuples(), 1):
        pot = f"{r.potencjal:+.0%}" if pd.notna(r.potencjal) else "—"
        lines.append(f"| {n} | {r.symbol} ({r.nazwa}) | {r.sektor} | {r.kurs:.2f} | {r.r6:+.0%} | "
                     f"{r.od_szczytu:+.0%} | {r.fpe:.1f} | {r.wzrost_zysku:+.0%} | {r.wzrost_przych:+.0%} | "
                     f"{r.fcf_yield:.1%} | {r.zmiennosc:.0%} | {pot} |")
    lines += ["", "Uwaga: w testach systemu (50 prób od 2011 r.) żaden sposób wyboru spółek po kosztach nie "
              "pobił trzymania S&P 500 w PLN. Przesiew zawęża listę do dalszej analizy, nie przewiduje zysku."]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Raport: {OUT}")


if __name__ == "__main__":
    main()
