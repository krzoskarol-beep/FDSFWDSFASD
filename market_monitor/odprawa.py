"""Codzienna odprawa rynkowa — analiza danych przed sesją (opis stanu rynku, nie sygnały).

Co mierzy (wyłącznie z zamkniętych świec dziennych):
- reżim indeksów: SPY, QQQ, IWM, ETF na WIG20TR wobec SMA50/SMA200, zwrot 1 mies., zmienność 20 dni;
- szerokość S&P 500 (obecny skład): % spółek nad SMA50 i SMA200, nowe 52-tyg. szczyty/dołki,
  rosnące/spadające w ostatniej sesji;
- przywództwo sektorów: 11 sektorowych ETF (SPDR) — zwrot 1 i 3 mies. wobec SPY;
- najsilniejsze spółki (momentum 12-1 blisko szczytu) — kontekst, NIE sygnał: momentum odrzucone w badaniu.

Ocena „stan rynku” to opis według stałych progów, nie zlecenie. Zlecenia składa wyłącznie kod strategii
dopuszczonych przez bramkę.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .indicators import sma

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "paper-trading" / "odprawa"

INDEXES = {"SPY": "S&P 500", "QQQ": "Nasdaq 100", "IWM": "Russell 2000 (małe spółki)",
           "ETFBW20TR.WA": "WIG20TR (ETF)"}
SECTORS = {"XLK": "technologia", "XLC": "komunikacja", "XLY": "dobra zbywalne", "XLF": "finanse",
           "XLI": "przemysł", "XLV": "ochrona zdrowia", "XLP": "dobra podstawowe", "XLE": "energia",
           "XLB": "materiały", "XLU": "użyteczność publiczna", "XLRE": "nieruchomości"}
MIN_COVERAGE = 0.9


@dataclass
class IndexRow:
    symbol: str
    name: str
    day: str
    close: float
    vs_sma50: float | None
    vs_sma200: float | None
    ret_1m: float | None
    vol20: float | None          # zmienność roczna z 20 sesji, %
    vol_pct: float | None        # percentyl tej zmienności w ostatnim roku, %


@dataclass
class Breadth:
    day: str
    n: int
    above50: float | None
    above200: float | None
    new_highs: int
    new_lows: int
    advancers: int
    decliners: int


@dataclass
class Briefing:
    day: str
    indexes: list[IndexRow]
    breadth: Breadth | None
    sectors: list[tuple[str, str, float | None, float | None]]   # symbol, nazwa, 1m vs SPY, 3m vs SPY
    leaders: list[tuple[str, float, float]]                      # symbol, momentum 12-1 %, % od 52-tyg. szczytu
    state: str
    state_why: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _ret(c: pd.Series, n: int) -> float | None:
    if len(c) <= n or not c.iloc[-n - 1] > 0:
        return None
    return float((c.iloc[-1] / c.iloc[-n - 1] - 1) * 100)


def index_row(sym: str, df: pd.DataFrame) -> IndexRow | None:
    if df is None or len(df) < 30:
        return None
    c = df["close"]
    s50, s200 = sma(c, 50).iloc[-1], sma(c, 200).iloc[-1]
    r = np.log(c).diff()
    vol = r.rolling(20).std() * math.sqrt(252) * 100
    v, hist = vol.iloc[-1], vol.iloc[-252:].dropna()
    return IndexRow(sym, INDEXES.get(sym, sym), str(c.index[-1].date()), float(c.iloc[-1]),
                    None if not np.isfinite(s50) else float((c.iloc[-1] / s50 - 1) * 100),
                    None if not np.isfinite(s200) else float((c.iloc[-1] / s200 - 1) * 100),
                    _ret(c, 21),
                    None if not np.isfinite(v) else float(v),
                    None if not np.isfinite(v) or not len(hist) else float((hist <= v).mean() * 100))


def breadth(data: dict[str, pd.DataFrame], symbols: list[str], day: pd.Timestamp) -> Breadth:
    """Szerokość rynku na sesji `day` — tylko spółki, które mają świecę tego dnia."""
    n = a50 = a200 = c50 = c200 = hi = lo = adv = dec = 0
    for s in symbols:
        df = data.get(s)
        if df is None or day not in df.index:
            continue
        upto = df[df.index <= day]
        if len(upto) < 2:
            continue
        c = upto["close"]
        n += 1
        if len(c) >= 50:
            c50 += 1
            a50 += int(c.iloc[-1] > c.iloc[-50:].mean())
        if len(c) >= 200:
            c200 += 1
            a200 += int(c.iloc[-1] > c.iloc[-200:].mean())
        if len(upto) >= 252:
            prev = upto.iloc[-252:-1]
            hi += int(upto["high"].iloc[-1] >= prev["high"].max())
            lo += int(upto["low"].iloc[-1] <= prev["low"].min())
        adv += int(c.iloc[-1] > c.iloc[-2])
        dec += int(c.iloc[-1] < c.iloc[-2])
    return Breadth(str(day.date()), n, a50 / c50 * 100 if c50 else None, a200 / c200 * 100 if c200 else None,
                   hi, lo, adv, dec)


def sector_table(frames: dict[str, pd.DataFrame]) -> list[tuple[str, str, float | None, float | None]]:
    spy = frames.get("SPY")
    if spy is None:
        return []
    s1, s3 = _ret(spy["close"], 21), _ret(spy["close"], 63)
    rows = []
    for sym, name in SECTORS.items():
        df = frames.get(sym)
        if df is None or len(df) < 70:
            continue
        r1, r3 = _ret(df["close"], 21), _ret(df["close"], 63)
        rows.append((sym, name, None if r1 is None or s1 is None else r1 - s1,
                     None if r3 is None or s3 is None else r3 - s3))
    rows.sort(key=lambda x: -(x[3] if x[3] is not None else -1e9))
    return rows


def leaders(data: dict[str, pd.DataFrame], symbols: list[str], day: pd.Timestamp, n: int = 10,
            max_off_high: float = 5.0) -> list[tuple[str, float, float]]:
    out = []
    for s in symbols:
        df = data.get(s)
        if df is None or day not in df.index:
            continue
        upto = df[df.index <= day]
        if len(upto) < 253:
            continue
        c = upto["close"]
        mom = (c.iloc[-22] / c.iloc[-253] - 1) * 100
        off = (1 - c.iloc[-1] / upto["high"].iloc[-252:].max()) * 100
        if np.isfinite(mom) and mom > 0 and off <= max_off_high and c.iloc[-1] > c.iloc[-50:].mean():
            out.append((s, float(mom), float(off)))
    out.sort(key=lambda x: (-x[1], x[0]))
    return out[:n]


def market_state(idx: list[IndexRow], br: Breadth | None) -> tuple[str, list[str]]:
    """Opis według stałych progów (zapisanych tu z góry), nie sygnał."""
    spy = next((r for r in idx if r.symbol == "SPY"), None)
    why = []
    if spy is None or spy.vs_sma200 is None:
        return "brak danych", ["brak notowań SPY"]
    risk_off = spy.vs_sma200 < 0 or (br is not None and br.above200 is not None and br.above200 < 40)
    risk_on = (spy.vs_sma200 > 0 and (spy.vs_sma50 or 0) > 0 and br is not None and br.above200 is not None
               and br.above200 >= 60 and (spy.vol_pct is None or spy.vol_pct < 80))
    why.append(f"SPY {spy.vs_sma200:+.1f}% od SMA200, {(spy.vs_sma50 or 0):+.1f}% od SMA50")
    if br is not None and br.above200 is not None:
        why.append(f"{br.above200:.0f}% spółek S&P 500 nad SMA200, {br.above50:.0f}% nad SMA50")
    if spy.vol_pct is not None:
        why.append(f"zmienność SPY {spy.vol20:.0f}% rocznie — {spy.vol_pct:.0f}. percentyl roku")
    if risk_off:
        return "defensywny (risk-off)", why
    if risk_on:
        return "sprzyjający (risk-on)", why
    return "neutralny / mieszany", why


def build(frames: dict[str, pd.DataFrame], stocks: dict[str, pd.DataFrame], members: list[str]) -> Briefing:
    from .forward import last_complete_session

    idx = [r for r in (index_row(s, frames.get(s)) for s in INDEXES) if r is not None]
    notes = []
    day = last_complete_session(stocks, members, MIN_COVERAGE)
    br = lead = None
    if day is not None:
        br = breadth(stocks, members, day)
        lead = leaders(stocks, members, day)
        spy = frames.get("SPY")
        if spy is not None and len(spy) and spy.index[-1] > day:
            notes.append(f"Szerokość z sesji {day.date()} — nowszą ma mniej niż {MIN_COVERAGE:.0%} spółek "
                         "(uruchom bez --bez-aktualizacji).")
    else:
        notes.append("Brak notowań spółek S&P 500 w pamięci — szerokość pominięta.")
    state, why = market_state(idx, br)
    ref = day or (frames["SPY"].index[-1] if "SPY" in frames and len(frames["SPY"]) else None)
    return Briefing("—" if ref is None else str(pd.Timestamp(ref).date()), idx, br, sector_table(frames),
                    lead or [], state, why, notes)


def core_status(spy: pd.DataFrame | None) -> dict | None:
    """Stan rdzenia (SPY kupiony i trzymany): od szczytu 52 tyg., od początku roku, 12 mies. Opis, nie sygnał."""
    if spy is None or len(spy) < 2:
        return None
    c = spy["close"].dropna()
    last = c.index[-1]
    y0 = c[c.index < pd.Timestamp(year=last.year, month=1, day=1)]
    yr = c[c.index >= last - pd.DateOffset(years=1)]
    return {"day": str(last.date()), "close": float(c.iloc[-1]),
            "od_szczytu": float((c.iloc[-1] / c.iloc[-252:].max() - 1) * 100),
            "od_poczatku_roku": float((c.iloc[-1] / y0.iloc[-1] - 1) * 100) if len(y0) else None,
            "rok": float((c.iloc[-1] / yr.iloc[0] - 1) * 100) if len(yr) > 200 else None}


def decision_lines(approved: dict | None, core: dict | None) -> list[str]:
    """Domyślnie rdzeń S&P 500 (plan, sekcja 2); satelita handluje tylko strategią dopuszczoną przez bramkę."""
    L = ["## Decyzja dnia (domyślnie rdzeń S&P 500)", ""]
    if core:
        L.append(f"- **Rdzeń (domyślnie ≥ 80–90% kapitału): trzymaj szeroki fundusz S&P 500** (np. SPY/VOO/IVV). "
                 f"SPY {core['close']:,.2f} $ ({core['day']}): {_f(core['od_szczytu'])}% od szczytu 52 tyg., "
                 f"{_f(core['od_poczatku_roku'])}% od początku roku, {_f(core['rok'])}% w 12 mies.")
    else:
        L.append("- **Rdzeń: trzymaj szeroki fundusz S&P 500** (brak notowań SPY w pamięci do opisu).")
    if approved:
        L.append("- Satelita (najwyżej 10–20%): strategie dopuszczone przez bramkę — " + ", ".join(approved) + ".")
    else:
        L.append("- Satelita: **nie handluj** — żadna strategia nie ma udowodnionej przewagi nad SPY po kosztach; "
                 "pieniądze satelity zostają w rdzeniu, nie w gotówce.")
    L.append("- To informacja, nie zlecenie: system niczego nie kupuje; decyzja i wykonanie należą do Karola. "
             "Nie sprzedawać rdzenia w panice — wielkość rdzenia ustala się z góry.")
    return L


def _f(v, fmt="+.1f"):
    return "—" if v is None or (isinstance(v, float) and not math.isfinite(v)) else format(v, fmt)


def render(b: Briefing, approved: dict | None = None, core: dict | None = None) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    L = [f"# Odprawa rynkowa — stan po sesji {b.day}", "", f"Wygenerowano {ts}. Opis stanu rynku, nie sygnały.", "",
         f"## Stan rynku: **{b.state}**", ""] + [f"- {w}" for w in b.state_why]
    L += [""] + decision_lines(approved, core) + [""]
    L += ["## Indeksy", "", "| Indeks | Sesja | Zamknięcie | vs SMA50 | vs SMA200 | 1 mies. | Zmienność 20d | Percentyl |",
          "|---|---|---:|---:|---:|---:|---:|---:|"]
    for r in b.indexes:
        L.append(f"| {r.name} | {r.day} | {r.close:,.2f} | {_f(r.vs_sma50)}% | {_f(r.vs_sma200)}% | {_f(r.ret_1m)}% | "
                 f"{_f(r.vol20, '.0f')}% | {_f(r.vol_pct, '.0f')} |")
    if b.breadth:
        br = b.breadth
        L += ["", f"## Szerokość S&P 500 (sesja {br.day}, {br.n} spółek)", "",
              f"- Nad SMA50: **{_f(br.above50, '.0f')}%**, nad SMA200: **{_f(br.above200, '.0f')}%**",
              f"- Nowe 52-tyg. szczyty / dołki: {br.new_highs} / {br.new_lows}",
              f"- Rosnące / spadające w sesji: {br.advancers} / {br.decliners}"]
    if b.sectors:
        L += ["", "## Sektory wobec S&P 500 (punkty procentowe)", "", "| Sektor | 1 mies. | 3 mies. |", "|---|---:|---:|"]
        L += [f"| {n} ({s}) | {_f(r1)} | {_f(r3)} |" for s, n, r1, r3 in b.sectors]
    if b.leaders:
        L += ["", "## Najsilniejsze spółki (kontekst, NIE sygnał — momentum odrzucone w badaniu)", "",
              "| Spółka | Momentum 12-1 | Od 52-tyg. szczytu |", "|---|---:|---:|"]
        L += [f"| {s} | {m:+.0f}% | −{o:.1f}% |" for s, m, o in b.leaders]
    if b.notes:
        L += ["", "## Uwagi", ""] + [f"- {n}" for n in b.notes]
    return "\n".join(L) + "\n"


def run(refresh: bool = True, progress=print, out_dir: Path = OUT_DIR) -> tuple[Briefing, Path]:
    from . import datastore, forward, research, universe

    with datastore.connect() as cache:
        if refresh:
            forward.refresh_data(cache, progress=progress)
            datastore.update_daily(cache, list(INDEXES) + list(SECTORS), stooq=None)
        members_df = universe.load_membership(cache, universe.SP500)
        members = sorted(members_df[members_df["end"].isna()]["symbol"].unique()) if len(members_df) else []
        start = (pd.Timestamp.today() - pd.DateOffset(years=2)).strftime("%Y-%m-%d")
        frames = datastore.load(cache, list(INDEXES) + list(SECTORS), adjusted=True, start=start)
        stocks = {s: research.clean_daily(df) for s, df in
                  datastore.load(cache, members, adjusted=True, start=start).items()}
    from . import db

    conn = db.connect()
    try:
        appr = research.approved(conn)
    finally:
        conn.close()
    b = build(frames, stocks, members)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"odprawa-{b.day}.md"
    path.write_text(render(b, appr, core_status(frames.get("SPY"))), encoding="utf-8")
    return b, path
