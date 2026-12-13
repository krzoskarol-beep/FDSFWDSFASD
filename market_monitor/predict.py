"""Model prognoz: które spółki z listy mają w ciągu 20 sesji wypaść lepiej niż reszta listy.

Uczciwość ponad wszystko:
- cechy z dnia t liczone tylko z danych do t włącznie; cel = zwrot od zamknięcia t do zamknięcia t+20,
  minus średnia z listy tego dnia (czyli „czy lepiej niż reszta”, a nie „czy rynek wzrośnie”);
- walk-forward: model co miesiąc uczony od nowa wyłącznie na przeszłości, z przerwą (purge) 35 dni,
  żeby cel z danych treningowych nie zachodził na okres prognozy;
- ocena: korelacja rang prognozy z wynikiem (IC) na nienakładających się datach, portfel 5 najwyżej
  ocenianych z kosztami, porównanie z prostym momentum 12-1 i z trzymaniem całej listy po równo.
Model ma sens tylko wtedy, gdy na sprawdzianie wyraźnie bije momentum. Inaczej to tylko złożona wersja momentum.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .indicators import atr, rsi, sma
from .markets import market_of
from .swing import trend_template_series

HORIZON = 20                 # sesje
PURGE_DAYS = 35              # dni kalendarzowe przerwy między końcem treningu a prognozą
TOP_N = 5
FEATURES = [
    "r5", "r21", "r63", "r126", "r252", "mom_12_1", "dist_hi52", "dist_lo52", "sma50_gap", "sma200_gap",
    "tt", "vol21", "atr_pct", "rsi14", "relvol", "is_gpw",
    "rk_r21", "rk_r63", "rk_mom_12_1", "rk_vol21", "rk_dist_hi52",
    "mkt_r21", "mkt_above200",
]
COST_ONE_WAY = {"GPW": 0.0039, "US": 0.0015}   # prowizja (+ przybliżony poślizg w USA)


def symbol_features(df: pd.DataFrame, symbol: str) -> pd.DataFrame:
    c, v = df["close"], df["volume"]
    out = pd.DataFrame(index=df.index)
    for n in (5, 21, 63, 126, 252):
        out[f"r{n}"] = np.log(c / c.shift(n))
    out["mom_12_1"] = out["r252"] - out["r21"]
    out["dist_hi52"] = c / df["high"].rolling(252, min_periods=200).max() - 1
    out["dist_lo52"] = c / df["low"].rolling(252, min_periods=200).min() - 1
    out["sma50_gap"] = c / sma(c, 50) - 1
    out["sma200_gap"] = c / sma(c, 200) - 1
    out["tt"] = trend_template_series(df)
    out["vol21"] = np.log(c).diff().rolling(21).std() * math.sqrt(252)
    out["atr_pct"] = atr(df, 14) / c
    out["rsi14"] = rsi(c, 14)
    out["relvol"] = v.rolling(5).mean() / v.rolling(60).mean().replace(0, np.nan)
    out["is_gpw"] = float(market_of(symbol).code == "GPW")
    out["fwd"] = c.shift(-HORIZON) / c - 1          # cel: tylko do uczenia i oceny, nigdy jako cecha
    out["symbol"] = symbol
    return out


def build_panel(data: dict[str, pd.DataFrame], market: pd.DataFrame | None) -> pd.DataFrame:
    parts = [symbol_features(df, s) for s, df in data.items() if len(df) > 260]
    panel = pd.concat(parts).rename_axis("date").reset_index()
    panel = panel.dropna(subset=["r252", "vol21", "sma200_gap"])
    # rangi w przekroju dnia (stacjonarne, odporne na zmianę zmienności rynku)
    for col in ("r21", "r63", "mom_12_1", "vol21", "dist_hi52"):
        panel[f"rk_{col}"] = panel.groupby("date")[col].rank(pct=True)
    if market is not None and len(market):
        mc = market["close"]
        m = pd.DataFrame({"mkt_r21": np.log(mc / mc.shift(21)), "mkt_above200": (mc > sma(mc, 200)).astype(float)})
        m = m.reindex(pd.DatetimeIndex(sorted(panel["date"].unique()))).ffill()
        panel = panel.merge(m, left_on="date", right_index=True, how="left")
    else:
        panel["mkt_r21"], panel["mkt_above200"] = 0.0, 1.0
    # cel względny: zwrot spółki minus średnia z listy tego dnia, oraz jego ranga 0–1
    panel["fwd_ex"] = panel["fwd"] - panel.groupby("date")["fwd"].transform("mean")
    panel["target"] = panel.groupby("date")["fwd"].rank(pct=True)
    return panel


def weekly_dates(panel: pd.DataFrame) -> list[pd.Timestamp]:
    """Ostatnia data z co najmniej połową spółek w każdym tygodniu (piątek albo wcześniej)."""
    counts = panel.groupby("date")["symbol"].count()
    need = counts.max() * 0.5
    good = counts[counts >= need].index
    s = pd.Series(good, index=good)
    return list(s.groupby(s.dt.to_period("W-FRI")).max())


def make_model():
    from sklearn.ensemble import HistGradientBoostingRegressor

    return HistGradientBoostingRegressor(
        max_depth=3, learning_rate=0.05, max_iter=200, min_samples_leaf=200, l2_regularization=1.0,
        random_state=7,
    )


def training_rows(panel: pd.DataFrame, until: pd.Timestamp, dates: list[pd.Timestamp]) -> pd.DataFrame:
    cutoff = until - pd.Timedelta(days=PURGE_DAYS)
    return panel[panel["date"].isin(dates) & (panel["date"] <= cutoff)].dropna(subset=["target"])


def fit(panel: pd.DataFrame, until: pd.Timestamp, dates: list[pd.Timestamp]):
    """Model uczony na tygodniowych datach z celem znanym przed `until - PURGE_DAYS`."""
    train = training_rows(panel, until, dates)
    if len(train) < 2000:
        return None
    model = make_model()
    model.fit(train[FEATURES], train["target"])
    return model


@dataclass
class WalkForward:
    preds: pd.DataFrame            # date, symbol, pred, momentum, fwd, fwd_ex
    ic: pd.Series                  # IC modelu na nienakładających się datach
    ic_mom: pd.Series              # IC momentum 12-1 na tych samych datach


def walk_forward(panel: pd.DataFrame, start: str = "2019-01-01") -> WalkForward:
    dates = weekly_dates(panel)
    test_dates = [d for d in dates if d >= pd.Timestamp(start)]
    months = sorted({(d.year, d.month) for d in test_dates})
    rows = []
    for y, mth in months:
        first = pd.Timestamp(year=y, month=mth, day=1)
        model = fit(panel, first, dates)
        if model is None:
            continue
        block = panel[panel["date"].isin([d for d in test_dates if (d.year, d.month) == (y, mth)])].copy()
        block["pred"] = model.predict(block[FEATURES])
        rows.append(block[["date", "symbol", "pred", "mom_12_1", "fwd", "fwd_ex"]])
    preds = pd.concat(rows)
    scored = preds.dropna(subset=["fwd"])
    # co 4. tydzień: horyzont 20 sesji ≈ 4 tygodnie, więc wyniki się nie nakładają
    uniq = sorted(scored["date"].unique())[::4]
    sub = scored[scored["date"].isin(uniq)]
    ic = sub.groupby("date").apply(lambda g: g["pred"].corr(g["fwd"], method="spearman"), include_groups=False)
    ic_mom = sub.groupby("date").apply(lambda g: g["mom_12_1"].corr(g["fwd"], method="spearman"),
                                       include_groups=False)
    return WalkForward(preds, ic, ic_mom)


def top_portfolio(preds: pd.DataFrame, col: str, n: int = TOP_N) -> pd.Series:
    """Co 4 tygodnie kup n najwyżej ocenionych po równo, trzymaj 20 sesji. Zwroty okresów po kosztach."""
    scored = preds.dropna(subset=["fwd"])
    dates = sorted(scored["date"].unique())[::4]
    rets, prev = {}, set()
    for d in dates:
        g = scored[scored["date"] == d].nlargest(n, col)
        picks = set(g["symbol"])
        new = picks - prev
        # wymiana miejsca: sprzedaż starej + kupno nowej spółki (pierwszy okres: tylko kupno)
        cost = sum(COST_ONE_WAY[market_of(s).code] * (2 if prev else 1) for s in new) / n
        rets[d] = float(g["fwd"].mean()) - cost
        prev = picks
    return pd.Series(rets)


def equal_weight_periods(preds: pd.DataFrame) -> pd.Series:
    scored = preds.dropna(subset=["fwd"])
    dates = sorted(scored["date"].unique())[::4]
    return pd.Series({d: float(scored[scored["date"] == d]["fwd"].mean()) for d in dates})


def summarize(periods: pd.Series) -> dict:
    if periods.empty:
        return {"cagr_pct": None, "max_dd_pct": None, "n": 0}
    curve = (1 + periods).cumprod()
    years = (periods.index[-1] - periods.index[0]).days / 365.25 + 20 / 252
    cagr = (curve.iloc[-1] ** (1 / years) - 1) * 100 if years > 0 else None
    dd = float(-(curve / curve.cummax() - 1).min() * 100)
    return {"cagr_pct": cagr, "max_dd_pct": max(dd, 0.0), "n": len(periods),
            "hit_pct": float((periods > 0).mean() * 100)}


def ic_summary(ic: pd.Series) -> dict:
    ic = ic.dropna()
    if len(ic) < 3:
        return {"mean": None, "t": None, "n": len(ic), "positive_pct": None}
    return {"mean": float(ic.mean()), "t": float(ic.mean() / ic.std() * math.sqrt(len(ic))), "n": len(ic),
            "positive_pct": float((ic > 0).mean() * 100)}


def evaluate(wf: WalkForward, split: str = "2023-01-01") -> dict:
    out = {}
    cut = pd.Timestamp(split)
    for label, sel in (("próba", lambda d: d < cut), ("sprawdzian", lambda d: d >= cut)):
        p = wf.preds[wf.preds["date"].map(sel)]
        out[label] = {
            "ic_model": ic_summary(wf.ic[[sel(d) for d in wf.ic.index]]),
            "ic_momentum": ic_summary(wf.ic_mom[[sel(d) for d in wf.ic_mom.index]]),
            "top_model": summarize(top_portfolio(p, "pred")),
            "top_momentum": summarize(top_portfolio(p, "mom_12_1")),
            "equal_weight": summarize(equal_weight_periods(p)),
        }
    return out


def predict_today(panel: pd.DataFrame, asof: pd.Timestamp | None = None) -> pd.DataFrame:
    """Model uczony na wszystkim, co już ma znany wynik; ranking spółek z ostatniej daty."""
    dates = weekly_dates(panel)
    asof = asof or panel["date"].max()
    model = fit(panel, asof, dates)
    if model is None:
        raise ValueError("za mało danych do uczenia")
    # najnowsza świeca każdej spółki, nie starsza niż 5 dni od asof
    latest = panel[panel["date"] <= asof].sort_values("date").groupby("symbol").tail(1)
    latest = latest[latest["date"] >= asof - pd.Timedelta(days=5)].copy()
    latest["pred"] = model.predict(latest[FEATURES])
    latest["pct"] = latest["pred"].rank(pct=True)
    return latest.sort_values("pred", ascending=False)[
        ["date", "symbol", "pred", "pct", "r21", "r63", "mom_12_1", "tt", "dist_hi52", "vol21"]
    ]
