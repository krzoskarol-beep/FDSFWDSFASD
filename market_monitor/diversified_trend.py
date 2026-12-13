"""Badawczy model trendu na zdywersyfikowanym koszyku (długie pozycje albo gotówka). Bez wysyłania zleceń.
Wejście: wyrównane dzienne otwarcia i zamknięcia (skorygowane), łącznie z zamiennikiem gotówki.
Sygnały na zamknięciu, rebalans na następnym otwarciu. Ułamkowe udziały, USD, bez dźwigni.
Badanie z bramką: market_monitor/trend_wieloaktywowy.py (specyfikacja strategia-v10-trend-wieloaktywowy.yaml).
"""
from __future__ import annotations
import argparse
import json
import numpy as np
import pandas as pd

ASSETS = ("SPY", "EFA", "EEM", "IEF", "GLD", "VNQ")
CASH = "SHY"

def targets(closes: pd.DataFrame, assets=ASSETS, cash=CASH):
    """Równe części; głosowanie trendu 3/6/12 miesięcy (63/126/252 sesji) wyznacza zaangażowanie."""
    if closes.isna().any().any() or (closes <= 0).any().any():
        raise ValueError("brak albo nieprawidłowe ceny")
    prices = closes.loc[:, list(assets)]
    votes = sum((prices > prices.shift(n)).astype(float) for n in (63,126,252)) / 3
    w = votes / len(assets)
    w[cash] = 1 - w.sum(axis=1)
    return w

def simulate(opens, closes, cost_bps=10.0, assets=ASSETS, cash=CASH):
    names = list(assets) + [cash]
    if not opens.index.equals(closes.index) or not opens.index.is_unique or not opens.index.is_monotonic_increasing:
        raise ValueError("ceny muszą mieć wspólny, unikalny, rosnący kalendarz")
    o = opens.loc[:, names].astype(float)
    c = closes.loc[:, names].astype(float)
    if len(o) < 254 or not np.isfinite(o.to_numpy()).all() or not np.isfinite(c.to_numpy()).all() or (o <= 0).any().any() or (c <= 0).any().any():
        raise ValueError("wymagane kompletne, dodatnie dane i rozgrzewka 252 sesji")
    if not np.isfinite(cost_bps) or not 0 <= cost_bps <= 1000:
        raise ValueError("nieprawidłowy koszt")
    signals = targets(c, assets, cash)
    # Pierwsza sesja miesiąca: znane jest tylko zamknięcie poprzedniej sesji.
    periods = o.index.to_period("M")
    weights = np.zeros(len(names))
    weights[-1] = 1
    equity = 1.0
    rows = []
    for i in range(253, len(o)):
        if i > 253:
            relatives = o.iloc[i].to_numpy() / o.iloc[i-1].to_numpy()
            gross = float(weights @ relatives)
            equity *= gross
            weights = weights * relatives / gross
        turnover = 0.0
        if i == 253 or periods[i] != periods[i-1]:
            new = signals.iloc[i-1].to_numpy()
            turnover = float(np.abs(new-weights).sum())
            equity *= 1 - turnover * cost_bps / 10000
            weights = new.copy()
        rows.append((o.index[i], equity, turnover, float(1-weights[-1])))
    return pd.DataFrame(rows, columns=["date","equity","turnover","risky_exposure"]).set_index("date")

def metrics(equity):
    r = equity.pct_change().dropna()
    years = (equity.index[-1]-equity.index[0]).days/365.25
    dd = float((1-equity/equity.cummax()).max())
    vol = float(r.std())
    return {"cagr": float((equity.iloc[-1]/equity.iloc[0])**(1/years)-1) if years>0 else None,
            "max_drawdown":dd,"sharpe_zero_rf":float(r.mean()/vol*np.sqrt(252)) if vol>0 else None}

def study(opens, closes):
    out = {}
    for bps in (10,20,30):
        curve = simulate(opens, closes, bps)
        benchmark = opens["SPY"].reindex(curve.index)
        out[str(bps)] = {"strategy":metrics(curve.equity),"spy":metrics(benchmark),
                         "mean_risky_exposure":float(curve.risky_exposure.mean()),
                         "turnover":float(curve.turnover.sum())}
    return {"status":"RESEARCH_ONLY","currency":"USD","cost_bps_per_side":out}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--opens",required=True)
    p.add_argument("--closes",required=True)
    a=p.parse_args()
    read=lambda f: pd.read_csv(f,index_col=0,parse_dates=True)
    print(json.dumps(study(read(a.opens),read(a.closes)),indent=2,allow_nan=False))

if __name__=="__main__":
    main()
