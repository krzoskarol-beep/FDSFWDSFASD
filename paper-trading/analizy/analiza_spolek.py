"""Pełna analiza listy spółek z raportu brokerskiego (analiza osobista, poza systemem — nie porada inwestycyjna).

Dla każdej spółki, te same reguły (ustalone przed uruchomieniem, nie dopasowywane do wyniku):
1. Kurs: od 1.01, od szczytu 52 tyg., trend (SMA200), zmienność roczna.
2. Gotówka: wolny przepływ (FCF) z ostatnich do 5 lat rocznych — najnowszy i średni z cyklu (dla spółek cyklicznych
   średnia jest uczciwsza niż szczyt), dług netto, liczba akcji.
3. Wycena DCF na 10 lat, stopa dyskontowa 9%, wzrost po 10 latach 2,5%:
     pesymistyczny  — średni FCF z cyklu, wzrost 0%/rok,
     bazowy         — średnia z (średni FCF z cyklu, najnowszy FCF), wzrost 5%/rok,
     optymistyczny  — najnowszy FCF, wzrost 10%/rok.
   Odwrócony DCF: jaki wzrost średniego FCF z cyklu uzasadnia dzisiejszą cenę.
4. Monte Carlo 12 mies. (10 000 ścieżek): losowanie 20-sesyjnych bloków dziennych zwrotów z 3 lat, oczyszczonych
   ze średniej i z dryfem 8% rocznie (zmienność spółki, bez przenoszenia jej przeszłej hossy/bessy na przyszłość).
5. Historia tej samej spółki: co działo się 6 i 12 mies. po podobnym obsunięciu od szczytu (±10 pkt proc.).
Werdykt (z góry): KUPUJ, gdy bazowa wycena ≥ +20% nad kursem i szansa spadku o ≥ 20% < 30%;
OMIJAJ, gdy bazowa wycena ≤ −20% pod kursem albo odwrócony DCF wymaga > 15% wzrostu rocznie;
inaczej TRZYMAJ / OBSERWUJ.

Uruchom: python paper-trading/analizy/analiza_spolek.py MU NVDA ...
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from market_monitor import datastore, raport_brokerski  # noqa: E402

DISC, TERM, YEARS = 0.09, 0.025, 10
SCEN = {"pesymistyczny": 0.0, "bazowy": 0.05, "optymistyczny": 0.10}
DRIFT = 0.08
RNG = np.random.default_rng(20261210)


def row(df: pd.DataFrame, *names):
    for n in names:
        if df is not None and n in df.index:
            return df.loc[n]
    return None


def dcf_per_share(fcf: float, g: float, net_debt: float, shares: float) -> float:
    pv, f = 0.0, fcf
    for t in range(1, YEARS + 1):
        f *= 1 + g
        pv += f / (1 + DISC) ** t
    pv += f * (1 + TERM) / (DISC - TERM) / (1 + DISC) ** YEARS
    return (pv - net_debt) / shares


def implied_growth(fcf: float, price: float, net_debt: float, shares: float) -> float | None:
    if fcf <= 0:
        return None
    lo, hi = -0.3, 0.6
    if dcf_per_share(fcf, hi, net_debt, shares) < price:
        return hi
    for _ in range(80):
        mid = (lo + hi) / 2
        if dcf_per_share(fcf, mid, net_debt, shares) < price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def monte_carlo(close: pd.Series, n: int = 10_000, days: int = 252, block: int = 20) -> dict:
    r = np.log(close).diff().dropna().iloc[-756:].values
    r = r - r.mean() + np.log(1 + DRIFT) / 252
    nb = days // block + 1
    starts = RNG.integers(0, len(r) - block, size=(n, nb))
    paths = np.stack([r[s:s + block] for s in starts.ravel()]).reshape(n, nb * block)[:, :days].sum(axis=1)
    g = np.exp(paths) - 1
    return {"mediana": float(np.median(g)), "p_zysk": float((g > 0).mean()), "p_plus20": float((g >= 0.2).mean()),
            "p_minus20": float((g <= -0.2).mean()), "p5": float(np.percentile(g, 5)), "p95": float(np.percentile(g, 95))}


def analogs(close: pd.Series, dd_now: float) -> dict:
    hi = close.rolling(252, min_periods=200).max()
    dd = close / hi - 1
    res6, res12, last = [], [], None
    for i in range(252, len(close) - 126):
        if abs(dd.iloc[i] - dd_now) <= 0.10 and (last is None or i - last >= 63):
            last = i
            res6.append(close.iloc[i + 126] / close.iloc[i] - 1)
            if i + 252 < len(close):
                res12.append(close.iloc[i + 252] / close.iloc[i] - 1)
    f = lambda a: (float(np.median(a)), float(np.mean(np.array(a) > 0))) if a else (None, None)
    return {"n": len(res6), "m6": f(res6), "m12": f(res12), "n12": len(res12)}


def analyse(sym: str, close: pd.Series, info: dict) -> dict:
    import yfinance as yf

    t = yf.Ticker(sym)
    cf = bs = None
    for attempt in range(3):
        try:
            cf, bs = t.cashflow, t.balance_sheet
            break
        except Exception:
            time.sleep(3 + 3 * attempt)
    fcf_s = row(cf, "Free Cash Flow")
    fcf_s = fcf_s.dropna().sort_index() if fcf_s is not None else pd.Series(dtype=float)
    debt = row(bs, "Total Debt")
    cash = row(bs, "Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents")
    sh = row(bs, "Ordinary Shares Number", "Share Issued")
    net_debt = float((debt.dropna().iloc[0] if debt is not None and debt.notna().any() else 0)
                     - (cash.dropna().iloc[0] if cash is not None and cash.notna().any() else 0))
    # Liczba akcji z kapitalizacji / kursu (zgodna z ceną po podziałach akcji); bilans Yahoo bywa sprzed splitu.
    if info.get("marketCap") and info.get("currentPrice"):
        shares = info["marketCap"] / info["currentPrice"]
    else:
        shares = float(sh.dropna().iloc[0]) if sh is not None and sh.notna().any() else None
    price = float(close.iloc[-1])
    out = dict(symbol=sym, nazwa=info.get("shortName"), sektor=info.get("sector"), kurs=price,
               dzien=str(close.index[-1].date()))
    y0 = close.loc[:f"{close.index[-1].year - 1}-12-31"]
    out["ytd"] = price / y0.iloc[-1] - 1 if len(y0) else None
    hi = close.iloc[-252:].max()
    out["od_szczytu"] = price / hi - 1
    out["trend"] = bool(price > close.rolling(200).mean().iloc[-1])
    out["zmiennosc"] = float(close.pct_change().iloc[-252:].std() * np.sqrt(252))
    out.update({k: info.get(k) for k in ["forwardPE", "trailingPE", "recommendationMean", "targetMeanPrice",
                                         "numberOfAnalystOpinions", "marketCap"]})
    out["fcf_lata"] = {str(k.date()): float(v) for k, v in fcf_s.items()}
    if len(fcf_s) and shares:
        latest, avg = float(fcf_s.iloc[-1]), float(fcf_s.mean())
        base_fcf = (latest + avg) / 2
        fcfs = {"pesymistyczny": avg, "bazowy": base_fcf, "optymistyczny": latest}
        out["wycena"] = {k: (dcf_per_share(fcfs[k], g, net_debt, shares) if fcfs[k] > 0 else None)
                         for k, g in SCEN.items()}
        out["fcf_najnowszy"], out["fcf_sredni"] = latest, avg
        out["fcf_yield"] = latest / (price * shares)
        out["impl_wzrost"] = implied_growth(avg, price, net_debt, shares)
    else:
        out["wycena"], out["impl_wzrost"] = {}, None
    out["dlug_netto"] = net_debt
    out["mc"] = monte_carlo(close)
    out["analogi"] = analogs(close, out["od_szczytu"])
    base = out["wycena"].get("bazowy")
    up = base / price - 1 if base else None
    out["potencjal_bazowy"] = up
    ig = out["impl_wzrost"]
    if up is not None and up >= 0.20 and out["mc"]["p_minus20"] < 0.30:
        out["werdykt"] = "KUPUJ"
    elif (up is not None and up <= -0.20) or (ig is not None and ig > 0.15) or base is None:
        out["werdykt"] = "OMIJAJ"
    else:
        out["werdykt"] = "TRZYMAJ / OBSERWUJ"
    return out


def fmt(v, f="{:+.0%}"):
    return "—" if v is None or (isinstance(v, float) and np.isnan(v)) else f.format(v)


def render(res: list[dict]) -> str:
    day = res[0]["dzien"] if res else ""
    L = [f"# Pełna analiza spółek z raportu brokerskiego (notowania do {day})", "",
         "Analiza osobista, poza systemem: **nie jest poradą inwestycyjną i nie przeszła bramki walidacji**. "
         "Metoda i progi werdyktu w nagłówku `analiza_spolek.py` (ustalone przed uruchomieniem).", "",
         "## Podsumowanie", "",
         "| Spółka | Kurs $ | Od 1.01 | Od szczytu | Wycena pes. / baz. / opt. $ | Baz. vs kurs | Wzrost wymagany przez cenę | "
         "12 mies.: szansa zysku / +20% / −20% | Werdykt |",
         "|---|---:|---:|---:|---|---:|---:|---|---|"]
    for r in res:
        w = r["wycena"]
        ws = " / ".join(fmt(w.get(k), "{:.0f}") for k in SCEN) if w else "—"
        mc = r["mc"]
        L.append(f"| {r['symbol']} ({r['nazwa']}) | {r['kurs']:.2f} | {fmt(r['ytd'])} | {fmt(r['od_szczytu'])} | {ws} | "
                 f"{fmt(r['potencjal_bazowy'])} | {fmt(r['impl_wzrost'], '{:+.1%}')}/rok | "
                 f"{mc['p_zysk']:.0%} / {mc['p_plus20']:.0%} / {mc['p_minus20']:.0%} | **{r['werdykt']}** |")
    L += ["", "Wzrost wymagany przez cenę = o ile rocznie przez 10 lat musi rosnąć średni wolny przepływ gotówki "
          "z ostatnich lat, żeby dzisiejszy kurs był uczciwy (przy 9% oczekiwanej stopie zwrotu).", ""]
    for r in res:
        mc, an = r["mc"], r["analogi"]
        L += [f"## {r['symbol']} — {r['nazwa']} ({r['sektor']})", "",
              f"- Kurs {r['kurs']:.2f} $; od 1.01 {fmt(r['ytd'])}; od szczytu 52 tyg. {fmt(r['od_szczytu'])}; "
              f"trend {'wzrostowy (nad SMA200)' if r['trend'] else 'spadkowy (pod SMA200)'}; zmienność {r['zmiennosc']:.0%}/rok.",
              f"- C/Z prognozowany {fmt(r.get('forwardPE'), '{:.1f}')}, bieżący {fmt(r.get('trailingPE'), '{:.1f}')}; "
              f"analitycy: średnia rekomendacja {fmt(r.get('recommendationMean'), '{:.2f}')} "
              f"({r.get('numberOfAnalystOpinions') or '—'}), cel "
              f"{fmt(r['targetMeanPrice'] / r['kurs'] - 1 if r.get('targetMeanPrice') else None)}.",
              "- Wolny przepływ gotówki (mld $): " + ", ".join(f"{k[:4]}: {v / 1e9:.1f}" for k, v in r["fcf_lata"].items())
              + (f"; stopa FCF {r['fcf_yield']:.1%}" if r.get("fcf_yield") else "")
              + f"; dług netto {r['dlug_netto'] / 1e9:.1f} mld $."]
        if r["wycena"]:
            L.append("- Wycena DCF: " + "; ".join(f"{k} {fmt(v, '{:.0f}')} $ ({fmt(v / r['kurs'] - 1 if v else None)})"
                                                for k, v in r["wycena"].items()) + ".")
        L.append(f"- Monte Carlo 12 mies.: mediana {fmt(mc['mediana'])}, 90% wyników od {fmt(mc['p5'])} do "
                 f"{fmt(mc['p95'])}; szansa zysku {mc['p_zysk']:.0%}, ≥ +20% {mc['p_plus20']:.0%}, ≤ −20% "
                 f"{mc['p_minus20']:.0%}.")
        if an["n"]:
            m6, m12 = an["m6"], an["m12"]
            L.append(f"- Historia spółki po podobnym obsunięciu ({an['n']} przypadków): po 6 mies. mediana "
                     f"{fmt(m6[0])} (zysk w {fmt(m6[1], '{:.0%}')}); po 12 mies. mediana {fmt(m12[0])} "
                     f"(zysk w {fmt(m12[1], '{:.0%}')}, {an['n12']} przypadków).")
        L += [f"- **Werdykt: {r['werdykt']}.**", ""]
    L += ["## Ograniczenia", "",
          "- DCF jest tak dobry jak założenia: stały wzrost 0/5/10% i średni FCF z najwyżej 5 lat. Dla firm "
          "w gwałtownej zmianie (np. pamięci po boomie AI) przyszłość może być zupełnie inna niż średnia.",
          "- Monte Carlo przenosi zmienność, nie kierunek — szanse wzrostu bliskie 60% wynikają z założonego 8% dryfu.",
          "- Historia spółki to kilka–kilkanaście przypadków: wskazówka, nie statystyka.",
          "- Liczba akcji = kapitalizacja / kurs z Yahoo (bilans bywa sprzed podziału akcji — tak było z SNDK).",
          "- System (50 prób od 2011) nie znalazł sposobu wyboru spółek, który po kosztach bije S&P 500 w PLN."]
    return "\n".join(L) + "\n"


def main(symbols: list[str]) -> None:
    with datastore.connect() as cache:
        prices = datastore.load(cache, symbols, adjusted=True)
        info = raport_brokerski.load_info(cache, symbols).set_index("symbol")
    res = []
    for s in symbols:
        if s not in prices:
            print(f"{s}: brak notowań")
            continue
        i = info.loc[s].to_dict() if s in info.index else {}
        res.append(analyse(s, prices[s]["close"].dropna(), i))
        print(f"{s}: {res[-1]['werdykt']}", flush=True)
        time.sleep(0.5)
    day = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d")
    out = Path(__file__).with_name(f"analiza-spolek-{day}.md")
    out.write_text(render(res), encoding="utf-8")
    Path(__file__).with_name(f"analiza-spolek-{day}.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"Raport: {out}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["MU", "NVDA", "STX", "WDC", "AMAT", "ORCL", "LRCX", "NEM", "SNDK", "EOG", "COP"])
