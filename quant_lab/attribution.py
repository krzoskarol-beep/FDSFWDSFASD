"""Atrybucja wyniku strategii i ablacje (AUDIT V2 pkt 9–10).

Rozkład wyniku metodą symulacji kontrfaktycznych na identycznych danych: każdy składnik to różnica wyniku netto
między przebiegiem rzeczywistym a przebiegiem z wyłączonym JEDNYM elementem (koszty, stop, ochrona, opóźnienie,
częstotliwość handlu). Składniki nie muszą sumować się dokładnie do wyniku: wyłączenie jednego elementu zmienia
ścieżkę portfela (efekty interakcji są raportowane jako reszta).

Wszystko wyłącznie na danych znanych w chwili decyzji (te same wagi strategii, ten sam symulator).
"""
from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd

from .execution import CostModel
from .simulator import Recorder, simulate


class _Fills(Recorder):
    def __init__(self):
        self.fills = []

    def fill(self, sid, f, decision_id, stress):
        if not stress:
            self.fills.append(f)


def _net(res, capital):
    return float(res.equity[-1] - capital) if len(res.equity) else 0.0


def timing_quality(fills, ctx, horizon: int = 24) -> dict:
    """Jakość wejść i wyjść: średnia cena zamknięcia w kolejnych `horizon` godzinach wobec ceny wykonania.
    Zakup dobry, gdy cena potem wyżej; sprzedaż dobra, gdy cena potem niżej. Tylko do oceny ex post."""
    close = ctx.close
    pos = {int(t): i for i, t in enumerate(close.index)}
    ent, ext = [], []
    for f in fills:
        i = pos.get(int(f.ts))
        if i is None or i + horizon >= len(close):
            continue
        fut = close[f.symbol].iloc[i:i + horizon].mean()
        if not np.isfinite(fut):
            continue
        q = (fut / f.price - 1) if f.side == "buy" else (f.price / fut - 1)
        (ent if f.side == "buy" else ext).append(q * 1e4)
    s = lambda x: {"n": len(x), "mean_bps": round(float(np.mean(x)), 1) if x else None,  # noqa: E731
                   "bad_share": round(float(np.mean(np.array(x) < 0)), 3) if x else None}
    return {"entries": s(ent), "exits": s(ext)}


def attribute(sid, W, ctx, costs: CostModel, risk, capital: float = 6000.0, start: int = 300,
              protection: str | None = None, slow_every: int = 24, **kw) -> dict:
    """Rozkład wyniku jednej strategii (USD).

    Koszty (prowizja, spread, wpływ na rynek) liczone KSIĘGOWO na rzeczywistych wykonaniach przebiegu — wynik
    brutto = netto + koszty (tożsamość). Nie przez symulację „bez kosztów”: bez kosztów strategia idzie inną
    ścieżką (inny moment limitu obsunięcia, inne transakcje), więc różnica wyników nie jest kosztem.

    Decyzje (stop, ochrona zysku, opóźnienie sygnału, częstotliwość handlu) — symulacje kontrfaktyczne na tych
    samych danych: składnik = wynik rzeczywisty − wynik bez danego elementu (> 0: element pomógł)."""
    run = lambda W_, r_, prot=protection, rec=None: simulate(  # noqa: E731
        sid, W_, ctx, costs, r_, capital=capital, start=start, protection=prot, recorder=rec, **kw)
    rec = _Fills()
    actual = run(W, risk, rec=rec)
    net = _net(actual, capital)
    fees = sum(f.fee for f in rec.fills)
    slip = sum(f.slippage_cost for f in rec.fills)
    spread = sum(f.qty * f.ref_price * costs.multiplier * costs.half_spread_bps / 1e4 for f in rec.fills)
    no_stop = _net(run(W, dataclasses.replace(risk, stop_pct=None, trail_pct=None)), capital)
    no_prot = _net(run(W, risk, prot=None), capital) if protection else net
    delayed = _net(run(W.shift(1), risk), capital)
    # nadmierny handel: te same decyzje, ale zmiana pozycji najwyżej raz na `slow_every` świec (sample_every).
    # Pasmo rebalansu nie nadaje się do tego pomiaru: przy wagach ~10% pasmo 15% blokuje każdą transakcję.
    slow = _net(run(sample_every(W, slow_every), risk), capital)
    comp = {
        "gross": net + fees + slip,
        "fees": fees,
        "spread": spread,
        "slippage_impact": slip - spread,
        "net": net,
        "stop_loss_impact": net - no_stop,          # > 0: stop pomógł
        "protection_impact": net - no_prot,         # > 0: ochrona zysku pomogła
        "signal_delay_1h_cost": net - delayed,      # > 0: dodatkowa godzina opóźnienia kosztowałaby tyle
        "overtrading_cost": slow - net,             # > 0: handel raz na dobę dałby więcej
    }
    comp = {k: round(v, 2) for k, v in comp.items()}
    comp["fills"] = actual.fills
    comp["dd_halt_ts"] = actual.state.book.halted_ts if actual.state.book.halted else None
    comp["timing"] = timing_quality(rec.fills, ctx)
    comp["turnover_x"] = round(sum(abs(f.qty * f.price) for f in rec.fills) / capital, 2)
    return comp


def sample_every(W: pd.DataFrame, n: int) -> pd.DataFrame:
    """Rebalans co `n` świec: decyzja z co n-tej świecy trzymana do następnej (bez zaglądania w przyszłość)."""
    keep = np.zeros(len(W), dtype=bool)
    keep[::n] = True
    return W.where(pd.Series(keep, index=W.index), np.nan).ffill().fillna(0.0)


def ablate(sid, make_weights, ctx, costs, risk, variants: dict, capital: float = 6000.0, start: int = 300,
           **kw) -> dict:
    """Wynik netto strategii dla wariantów ablacji. `variants`: nazwa → (ctx_mod, weights_mod, risk_mod, kw_mod),
    każde może być None. `make_weights(ctx)` liczy wagi strategii od nowa na (zmodyfikowanym) kontekście."""
    out = {}
    for name, (cmod, wmod, rmod, kmod) in variants.items():
        c = cmod(ctx) if cmod else ctx
        W = make_weights(c)
        if wmod:
            W = wmod(W)
        r = rmod(risk) if rmod else risk
        k = dict(kw, **(kmod or {}))
        res = simulate(sid, W, c, costs, r, capital=capital, start=start, **k)
        eq = res.equity
        dd = float(np.max(1 - eq / np.maximum.accumulate(eq))) if len(eq) else 0.0
        out[name] = {"net_pct": round(100 * (eq[-1] / capital - 1), 2) if len(eq) else 0.0,
                     "max_dd_pct": round(100 * dd, 2), "fills": res.fills, "fees": round(res.fees, 2)}
    return out


def without_news(ctx):
    c = dataclasses.replace(ctx, news=ctx.news * 0.0)
    c.cache = {}
    return c


def without_whale(ctx):
    """Bez sygnału dużych graczy: przepływ agresywnych kupujących neutralny (taker_buy = ½ wolumenu) i składowe
    wykrywania dużych graczy (nierównowaga agresorów, anomalia wolumenu) neutralne — agent 03_whale daje 0."""
    comps = dict(ctx.opp_components)
    for k in ("taker_imbalance", "volume_anomaly"):
        if k in comps and comps[k] is not None:
            comps[k] = comps[k] * 0.0 + 0.5
    c = dataclasses.replace(ctx, taker_buy=ctx.volume * 0.5, opp_components=comps)
    c.cache = {}
    return c
