"""Early Opportunity Detector (rozdz. 27), detektor manipulacji (rozdz. 28), Crash Risk Engine (rozdz. 31).

Każdy składnik ma jawne źródło danych. Składnik bez dostępnego, legalnego i darmowego źródła jest
zwracany jako `missing` z powodem, a wagi pozostałych składników są renormalizowane. Wynik 90/100 NIE
oznacza 90% prawdopodobieństwa wzrostu — prawdopodobieństwo bierzemy wyłącznie z historycznej
kalibracji (trafność w przedziale wyniku, z przedziałem ufności Wilsona).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import indicators as ind
from .timegrid import forward_min, forward_returns


def _sig(x: pd.DataFrame | pd.Series, scale: float = 1.0):
    """Mapuje z-score na 0..1 (logistycznie)."""
    return 1 / (1 + np.exp(-x / scale))


def wilson(k: float, n: float, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


# --------------------------------------------------------------------------- Opportunity Score (rozdz. 27)

OPP_COMPONENTS = {
    # nazwa: (waga, źródło)
    "volume_anomaly": (0.15, "świece giełdowe (Binance/Coinbase/Yahoo)"),
    "volume_without_price": (0.15, "świece giełdowe"),
    "supply_absorption": (0.12, "taker buy volume (Binance klines) — wolumen agresywnych stron"),
    "taker_imbalance": (0.10, "taker buy volume (Binance klines)"),
    "sector_relative": (0.10, "świece giełdowe, porównanie z sektorem i rynkiem"),
    "liquidity_change": (0.08, "wolumen w USD (świece)"),
    "orderbook_depth_change": (0.08, "księga zleceń (Coinbase/Binance REST, tylko na żywo)"),
    "open_interest_change": (0.06, "Kraken Futures tickers (tylko na żywo, brak darmowej historii)"),
    "funding_rate": (0.06, "Kraken Futures tickers (tylko na żywo)"),
    "liquidations": (0.0, "BRAK darmowego legalnego źródła historii likwidacji"),
    "whale_accumulation": (0.0, "BRAK darmowego źródła on-chain bez klucza; proxy w taker_imbalance"),
    "active_addresses": (0.0, "BRAK darmowego źródła bez klucza w dozwolonej sieci"),
    "stablecoin_flows": (0.0, "BRAK: darmowe dane o podaży stablecoinów (DefiLlama/CoinGecko) poza dozwoloną siecią"),
    "social_interest": (0.0, "BRAK darmowego legalnego źródła (API społecznościowe płatne/zablokowane)"),
    "new_listings": (0.0, "BRAK automatycznego źródła; ręczny wpis do market_events"),
    "partnerships": (0.0, "BRAK automatycznego darmowego źródła ogłoszeń partnerstw projektów krypto"),
    "developer_activity": (0.05, "GitHub API (commity repozytoriów projektów)"),
    "token_unlocks": (0.0, "BRAK darmowego źródła; ręczny wpis do market_events"),
}


def opportunity_components(close: pd.DataFrame, volume: pd.DataFrame, taker_buy: pd.DataFrame | None,
                           sectors: dict[str, str], extra: dict[str, pd.DataFrame] | None = None
                           ) -> dict[str, pd.DataFrame]:
    """Składniki 0..1 liczone przyczynowo (z danych do świecy t)."""
    dollar = close * volume
    lv = np.log1p(dollar)
    vz = ind.zscore(lv, 168)
    r24 = ind.returns(close, 24)
    vol24 = ind.vol(close, 24) * math.sqrt(24)
    comp = {
        "volume_anomaly": _sig(vz.clip(-4, 6) - 1.0, 0.7),
        # wolumen rośnie, a cena stoi: |r24| małe względem zmienności przy wysokim wolumenie
        "volume_without_price": (_sig(vz - 0.5, 0.7) * np.exp(-(r24.abs() / vol24.replace(0, np.nan)).fillna(9))),
        "liquidity_change": _sig(ind.zscore(lv.rolling(24).mean(), 336) - 0.5, 1.0),
    }
    rel = r24.sub(r24.median(axis=1), axis=0)
    sec_med = pd.DataFrame({c: r24[[k for k in r24.columns if sectors.get(k) == sectors.get(c)]].median(axis=1)
                            for c in r24.columns})
    comp["sector_relative"] = _sig((0.5 * rel + 0.5 * (r24 - sec_med)) / vol24.replace(0, np.nan), 1.0)
    if taker_buy is not None and taker_buy.notna().sum().sum() > 0:
        imb = (taker_buy / volume.replace(0, np.nan) - 0.5)
        imb24 = imb.rolling(24, min_periods=12).mean()
        comp["taker_imbalance"] = _sig(imb24 * 40, 1.0)
        # absorpcja: przewaga agresywnej sprzedaży, a cena nie spada
        sell_press = (-imb24).clip(lower=0)
        comp["supply_absorption"] = (_sig(sell_press * 60 - 1, 1.0) * (r24 > -0.25 * vol24).astype(float)).where(
            imb24.notna())
    for k, v in (extra or {}).items():
        comp[k] = v
    return comp


@dataclass
class Opportunity:
    symbol: str
    score: float
    components: dict
    sources: dict
    missing: dict
    hist_hit_rate: float | None
    hit_ci: tuple[float, float] | None
    horizon: str
    uncertainty: float
    false_signal_risk: float | None
    note: str = "Wynik 0–100 to ranking siły przesłanek, nie prawdopodobieństwo wzrostu."


def opportunity_score(comp: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, dict, dict]:
    used, missing = {}, {}
    for k, (w, src) in OPP_COMPONENTS.items():
        if k in comp and w > 0 and comp[k].notna().any().any():
            used[k] = w
        else:
            missing[k] = src if w == 0 else f"brak danych w tym okresie: {src}"
    tot = sum(used.values())
    any_frame = next(iter(comp.values()))
    num = pd.DataFrame(0.0, index=any_frame.index, columns=any_frame.columns)
    den = pd.DataFrame(0.0, index=any_frame.index, columns=any_frame.columns)
    for k, w in used.items():
        v = comp[k]
        num += (v * w).fillna(0)
        den += v.notna() * w
    score = 100 * num / den.replace(0, np.nan)
    return score, {k: w / tot for k, w in used.items()}, missing


def calibrate(score: pd.DataFrame, close: pd.DataFrame, horizon: int = 24, threshold: float = 0.0,
              bins=(0, 50, 60, 70, 80, 90, 101), end: int | None = None) -> pd.DataFrame:
    """Historyczna trafność w przedziałach wyniku: odsetek przypadków ze zwrotem > threshold w horyzoncie.
    `end` ogranicza kalibrację do danych znanych w danym momencie (bez przyszłości)."""
    fwd = forward_returns(close, horizon)                    # AUDIT V2 P0-3: koniec etykiety w czasie rzeczywistym
    s, f = score.stack(), fwd.stack()
    df = pd.DataFrame({"s": s, "f": f}).dropna()
    if end is not None:
        df = df[df.index.get_level_values(0) <= end - horizon * 3600]
    df["bin"] = pd.cut(df["s"], bins=list(bins), right=False)
    out = []
    base = (df["f"] > threshold).mean() if len(df) else np.nan
    for b, g in df.groupby("bin", observed=False):
        k = int((g["f"] > threshold).sum())
        n = len(g)
        lo, hi = wilson(k, n)
        out.append({"bin": str(b), "lo": b.left, "hi": b.right, "n": n, "hit_rate": k / n if n else np.nan,
                    "ci_low": lo, "ci_high": hi, "base_rate": base, "median_ret": g["f"].median() if n else np.nan})
    return pd.DataFrame(out)


def describe_opportunity(symbol: str, t, score: pd.DataFrame, comp: dict, weights: dict, missing: dict,
                         calib: pd.DataFrame, horizon: int) -> Opportunity:
    sc = float(score.at[t, symbol]) if pd.notna(score.at[t, symbol]) else float("nan")
    row = calib[(calib["lo"] <= sc) & (calib["hi"] > sc)] if len(calib) and math.isfinite(sc) else calib.iloc[0:0]
    if len(row) and row.iloc[0]["n"] > 0:
        r = row.iloc[0]
        hit, ci = float(r["hit_rate"]), (float(r["ci_low"]), float(r["ci_high"]))
        unc = ci[1] - ci[0]
        fsr = 1 - hit
    else:
        hit, ci, unc, fsr = None, None, 1.0, None
    comps = {k: round(float(comp[k].at[t, symbol]), 4) for k in weights if pd.notna(comp[k].at[t, symbol])}
    srcs = {k: OPP_COMPONENTS[k][1] for k in comps}
    return Opportunity(symbol, round(sc, 1), comps, srcs, missing, hit, ci, f"{horizon}h", round(unc, 3),
                       None if fsr is None else round(fsr, 3))


# --------------------------------------------------------------------------- Manipulation Risk (rozdz. 28)

MANIP_FLAGS = {
    "pump_and_dump": "gwałtowny wzrost ceny i wolumenu, potem odwrót",
    "wash_trading_suspicion": "wolumen nieproporcjonalny do zmian ceny (wolumen/zmienność)",
    "spoofing": "księga: duże zlecenia znikające przed wykonaniem (wymaga migawek księgi na żywo)",
    "liquidity_vanishing": "nagły spadek wolumenu/głębokości",
    "false_breakout": "wybicie powyżej maksimum i szybki powrót pod poziom",
    "token_concentration": "BRAK darmowego źródła danych o posiadaczach",
    "exchange_inflows": "BRAK darmowego źródła on-chain",
    "unusual_unlocks": "BRAK darmowego źródła; ręczne market_events",
    "volume_anomaly": "skrajny wolumen bez uzasadnienia w rynku",
    "coordinated_campaign": "wiele podobnych wiadomości w krótkim czasie (moduł wiadomości)",
    "rug_pull_risk": "spadek płynności + gwałtowny spadek ceny (dla małych aktywów)",
    "position_concentration": "udział pozycji w wolumenie rynku (własna ekspozycja)",
}


def manipulation_flags(open_: pd.DataFrame, high: pd.DataFrame, low: pd.DataFrame, close: pd.DataFrame,
                       volume: pd.DataFrame) -> dict[str, pd.DataFrame]:
    r6 = ind.returns(close, 6)
    r24 = ind.returns(close, 24)
    vol = ind.vol(close, 168) * math.sqrt(6)
    dollar = close * volume
    vz = ind.zscore(np.log1p(dollar), 168)
    up6 = r6.shift(6)
    pump = ((up6 > 4 * vol) & (vz.shift(6) > 2.5) & (r6 < -0.5 * up6)).astype(float)
    range_frac = ((high - low) / close).rolling(24).mean()
    wash = ind.zscore(np.log1p(dollar.rolling(24).mean()) - np.log(range_frac.replace(0, np.nan)), 336)
    vanish = (ind.zscore(np.log1p(dollar.rolling(6).mean()), 336) < -2.5).astype(float)
    prior_hi = high.rolling(48).max().shift(2)
    fb = ((close.shift(1) > prior_hi.shift(1)) & (close < prior_hi) & (close < open_)).astype(float)
    rug = ((r24 < -6 * vol) & (vanish > 0)).astype(float)
    return {
        "pump_and_dump": pump.rolling(24, min_periods=1).max(),
        "wash_trading_suspicion": _sig(wash - 2.0, 0.5),
        "liquidity_vanishing": vanish.rolling(12, min_periods=1).max(),
        "false_breakout": fb.rolling(12, min_periods=1).max(),
        "volume_anomaly": _sig(vz - 3.0, 0.5),
        "rug_pull_risk": rug.rolling(48, min_periods=1).max(),
    }


MANIP_WEIGHTS = {"pump_and_dump": 30, "wash_trading_suspicion": 15, "liquidity_vanishing": 15,
                 "false_breakout": 10, "volume_anomaly": 10, "rug_pull_risk": 20}


def manipulation_score(flags: dict[str, pd.DataFrame]) -> pd.DataFrame:
    tot = sum(MANIP_WEIGHTS[k] for k in flags)
    s = sum(flags[k].fillna(0) * MANIP_WEIGHTS[k] for k in flags)
    return (100 * s / tot).clip(0, 100)


# --------------------------------------------------------------------------- Crash Risk (rozdz. 31)

CRASH_LEVELS = [(20, "niskie"), (40, "umiarkowane"), (60, "podwyższone"), (80, "wysokie"), (100, "krytyczne")]
CRASH_COMPONENTS = {
    "volatility_spike": (20, "świece (zmienność 24h vs 30 dni)"),
    "correlation_rise": (15, "świece (średnia korelacja krypto 72h)"),
    "drawdown_speed": (15, "świece (spadek 24h indeksu krypto)"),
    "spread_proxy": (10, "świece (zakres high-low) / księga na żywo"),
    "liquidity_drop": (10, "wolumen w USD (świece)"),
    "stablecoin_depeg": (10, "USDT-USD, USDC-USD (Yahoo)"),
    "macro_shock": (10, "VIX, DXY (Yahoo)"),
    "derivatives_anomaly": (5, "funding/OI Kraken Futures (tylko na żywo)"),
    "exchange_outage": (0, "BRAK w historii: awarie giełd widoczne tylko w bieżącym fetch_log (raport techniczny)"),
    "liquidation_cascade": (0, "BRAK darmowej historii likwidacji"),
    "exchange_flows": (0, "BRAK darmowego źródła on-chain"),
    "insolvency_news": (5, "moduł wiadomości: kategoria insolvency w ostatnich 72 h"),
}


def crash_level(score: float) -> str:
    for hi, name in CRASH_LEVELS:
        if score <= hi:
            return name
    return "krytyczne"


def crash_components(close: pd.DataFrame, high: pd.DataFrame, low: pd.DataFrame, volume: pd.DataFrame,
                     macro: dict[str, pd.Series] | None = None, stable: dict[str, pd.Series] | None = None,
                     extra: dict[str, pd.Series] | None = None) -> dict[str, pd.Series]:
    idx_ret = np.log(close).diff().mean(axis=1)
    v24 = idx_ret.rolling(24, min_periods=12).std()
    v720 = idx_ret.rolling(720, min_periods=200).std()
    lr = np.log(close).diff()
    corr = lr.rolling(72, min_periods=48).corr()
    n = close.shape[1]
    avg_corr = corr.groupby(level=0).apply(lambda m: (m.to_numpy().sum() - n) / (n * n - n) if m.notna().all().all()
                                           else np.nan) if n > 1 else pd.Series(0.0, index=close.index)
    base_corr = avg_corr.rolling(720, min_periods=200).mean()
    idx = np.exp(idx_ret.cumsum())
    dd24 = 1 - idx / idx.rolling(24, min_periods=1).max()
    rng = ((high - low) / close).mean(axis=1)
    dollar = (close * volume).sum(axis=1)
    comp = {
        "volatility_spike": _sig(np.log((v24 / v720).replace(0, np.nan)) * 3 - 1.5),
        "correlation_rise": _sig((avg_corr - base_corr) * 12),
        "drawdown_speed": _sig((dd24 / (v720 * math.sqrt(24))).replace([np.inf], np.nan) - 2.5, 0.6),
        "spread_proxy": _sig(ind.zscore(rng.to_frame(), 720).iloc[:, 0] - 2.0, 0.6),
        "liquidity_drop": _sig(-ind.zscore(np.log1p(dollar.rolling(6).mean()).to_frame(), 720).iloc[:, 0] - 1.5, 0.6),
    }
    if stable:
        dev = pd.concat([(s - 1).abs() for s in stable.values()], axis=1).max(axis=1)
        comp["stablecoin_depeg"] = _sig((dev.reindex(close.index, method="ffill") - 0.005) * 800)
    if macro:
        parts = []
        if "VIX" in macro:
            v = macro["VIX"].reindex(close.index, method="ffill")
            parts.append(_sig((v / v.shift(24 * 5) - 1) * 10 - 2) * 0.5 + _sig((v - 25) / 4) * 0.5)
        if "DXY" in macro:
            d = macro["DXY"].reindex(close.index, method="ffill")
            parts.append(_sig((d / d.shift(24 * 5) - 1) * 150 - 2))
        if parts:
            comp["macro_shock"] = pd.concat(parts, axis=1).max(axis=1)
    for k, v in (extra or {}).items():
        comp[k] = v.reindex(close.index)
    return comp


def crash_score(comp: dict[str, pd.Series]) -> tuple[pd.Series, list[str]]:
    used = {k: w for k, (w, _) in CRASH_COMPONENTS.items() if k in comp and w > 0}
    missing = [k for k in CRASH_COMPONENTS if k not in used]
    any_s = next(iter(comp.values()))
    num = pd.Series(0.0, index=any_s.index)
    den = pd.Series(0.0, index=any_s.index)
    for k, w in used.items():
        num += comp[k].fillna(0) * w
        den += comp[k].notna() * w
    return (100 * num / den.replace(0, np.nan)).clip(0, 100), missing


def validate_crash_thresholds(score: pd.Series, close: pd.DataFrame, horizon: int = 72, crash_dd: float = 0.10,
                              thresholds=(20, 40, 60, 80)) -> pd.DataFrame:
    """Historyczna weryfikacja progów: czy przekroczenie progu poprzedzało spadek indeksu krypto ≥ crash_dd
    w ciągu `horizon` świec. Raportuje precyzję, czułość, odsetek fałszywych alarmów."""
    idx = np.exp(np.log(close).diff().mean(axis=1).cumsum())
    fut_min = forward_min(idx, horizon)                      # okno w czasie rzeczywistym (P0-3)
    crash = (fut_min / idx - 1) <= -crash_dd
    valid = fut_min.notna() & score.notna()
    rows = []
    for th in thresholds:
        alarm = (score > th) & valid
        tp = int((alarm & crash).sum())
        fp = int((alarm & ~crash).sum())
        fn = int((~alarm & crash & valid).sum())
        rows.append({"threshold": th, "alarms": int(alarm.sum()), "precision": tp / (tp + fp) if tp + fp else np.nan,
                     "recall": tp / (tp + fn) if tp + fn else np.nan,
                     "false_alarm_rate": fp / max(1, int((~crash & valid).sum())),
                     "base_rate": float(crash[valid].mean()) if valid.any() else np.nan})
    return pd.DataFrame(rows)
