"""Nowe rodziny strategii (AUDIT V2 pkt 12) — wyłącznie badawcze, nie zmieniają działającej populacji.

Każda rodzina ma inny mechanizm (nie wariant parametrów istniejących). Wszystkie sygnały używają tylko danych
do zamknięcia świecy t (wykonanie po otwarciu t+1 w symulatorze). Pokrycie listy z audytu:
- momentum przekrojowy → istniejąca rodzina `momentum` (top-k po zwrocie),
- trend following → `trend`, mean reversion → `meanrev`, breakout → `breakout`,
- risk parity → `dynport` (risk_parity / inverse_vol / hrp), smart money → `whale` (proxy przepływu agresorów),
- NOWE tutaj: momentum szeregu czasowego, siła względna wobec BTC, celowanie w zmienność, nierównowaga
  przepływu zleceń, nierównowaga płynności, strategia zdarzeniowa (reakcja na szok rynkowy).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import indicators as ind

D = 24


def sig_tsmom(ctx, p: dict) -> pd.DataFrame:
    """Momentum szeregu czasowego: każdy instrument osobno — długo, gdy jego własny zwrot z `lookback` > 0 i z
    `confirm` > 0 (bez porównania z innymi), równe wagi."""
    on = (ind.returns(ctx.close, p["lookback"]) > 0) & (ind.returns(ctx.close, p["confirm"]) > 0)
    w = on.astype(float)
    w = w.div(w.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    return ind.sample_and_hold(w, p.get("rebalance", 24))


def sig_relstrength(ctx, p: dict) -> pd.DataFrame:
    """Siła względna wobec BTC: stosunek ceny do BTC powyżej jego EMA (instrument wygrywa z BTC); top-k po
    odchyleniu stosunku od EMA. BTC jest kupowany, gdy żaden instrument nie wygrywa i BTC jest w trendzie."""
    btc = ctx.close["BTC"]
    ratio = ctx.close.div(btc, axis=0)
    dev = ratio / ratio.ewm(span=p["span"], min_periods=p["span"]).mean() - 1
    dev = dev.drop(columns=["BTC"], errors="ignore")
    w = pd.DataFrame(0.0, index=ctx.index, columns=ctx.symbols)
    rank = dev.where(dev > 0).rank(axis=1, ascending=False, method="first")
    sel = (rank <= p["top_k"]) & rank.notna()
    n = sel.sum(axis=1).replace(0, np.nan)
    w.loc[:, sel.columns] = sel.astype(float).div(n, axis=0).fillna(0.0)
    btc_trend = btc > btc.ewm(span=p["span"]).mean()
    w.loc[(sel.sum(axis=1) == 0) & btc_trend, "BTC"] = 1.0
    return ind.sample_and_hold(w, p.get("rebalance", 24))


def sig_voltarget(ctx, p: dict) -> pd.DataFrame:
    """Celowanie w zmienność: równe wagi wszystkich instrumentów, skala = docelowa zmienność / zmienność
    zrealizowana portfela (okno `window`), przycięta do [0, 1]. Ekspozycja maleje, gdy rynek się rozkołysze."""
    r = np.log(ctx.close).diff()
    port = r.mean(axis=1)
    vol = port.rolling(p["window"], min_periods=p["window"] // 2).std() * np.sqrt(8760)
    scale = (p["target_vol"] / vol).clip(upper=1.0).fillna(0.0)
    w = pd.DataFrame(1.0 / len(ctx.symbols), index=ctx.index, columns=ctx.symbols).mul(scale, axis=0)
    return ind.sample_and_hold(w, p.get("rebalance", 24))


def sig_ofi(ctx, p: dict) -> pd.DataFrame:
    """Nierównowaga przepływu zleceń: udział agresywnych kupujących (taker_buy / wolumen) z `window` godzin,
    standaryzowany do własnej historii (z-score z okna `norm`); długo przy z > progu i dodatnim zwrocie."""
    share = (ctx.taker_buy.rolling(p["window"]).sum() / ctx.volume.rolling(p["window"]).sum())
    z = (share - share.rolling(p["norm"], min_periods=p["norm"] // 2).mean()) / \
        share.rolling(p["norm"], min_periods=p["norm"] // 2).std()
    score = z.where((z > p["z"]) & (ind.returns(ctx.close, p["window"]) > 0))
    from . import _topk
    return ind.sample_and_hold(_topk(score, p["top_k"]), p.get("rebalance", 6))


def sig_liqimb(ctx, p: dict) -> pd.DataFrame:
    """Nierównowaga płynności: miara Amihuda |zwrot| / obrót USD. Długo, gdy płynność wyraźnie się poprawia
    (illiquidity 24 h < `ratio` × średnia 30 d) przy dodatnim zwrocie 24 h — napływ kapitału bez skoku ceny."""
    r = np.log(ctx.close).diff().abs()
    dv = (ctx.volume * ctx.close).replace(0, np.nan)
    illiq = (r / dv)
    short, long = illiq.rolling(D).mean(), illiq.rolling(30 * D, min_periods=10 * D).mean()
    score = (long / short).where((short < p["ratio"] * long) & (ind.returns(ctx.close, D) > 0))
    from . import _topk
    return ind.sample_and_hold(_topk(score, p["top_k"]), p.get("rebalance", 12))


def sig_event(ctx, p: dict) -> pd.DataFrame:
    """Zdarzeniowa: po szoku rynkowym (zwrot indeksu z 24 h < −k × jego odchylenie z 30 d) kup instrumenty o
    największej płynności na `hold` godzin (odbicie po panice). Brak danych o wiadomościach — zdarzeniem jest
    sam szok cenowy, rozpoznany po zamknięciu świecy."""
    m = np.log(ctx.close).diff().mean(axis=1)
    r24 = m.rolling(D).sum()
    sd = r24.rolling(30 * D, min_periods=10 * D).std()
    shock = r24 < -p["k"] * sd
    active = shock.astype(float).rolling(p["hold"], min_periods=1).max().astype(bool)
    liq = (ctx.volume * ctx.close).rolling(30 * D, min_periods=D).mean()
    rank = liq.rank(axis=1, ascending=False, method="first")
    sel = (rank <= p["top_k"]).astype(float)
    w = sel.div(sel.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    return w.where(active, 0.0)


FAMILIES_V2 = {
    "tsmom": (sig_tsmom, {"lookback": 7 * D, "confirm": 30 * D, "rebalance": 24}),
    "relstrength": (sig_relstrength, {"span": 30 * D, "top_k": 3, "rebalance": 24}),
    "voltarget": (sig_voltarget, {"window": 7 * D, "target_vol": 0.4, "rebalance": 24}),
    "ofi": (sig_ofi, {"window": 24, "norm": 30 * D, "z": 1.5, "top_k": 3, "rebalance": 6}),
    "liqimb": (sig_liqimb, {"ratio": 0.6, "top_k": 3, "rebalance": 12}),
    "event": (sig_event, {"k": 2.0, "hold": 48, "top_k": 3}),
}
