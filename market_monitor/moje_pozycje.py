"""Prawdziwe pozycje Karola — opis ryzyka w USD (Karol 11.12: „rób 1, 4, 3 i 2” — punkt 4).

TYLKO INFORMACJA: moduł nie składa zleceń, nie łączy się z brokerem i nie zmienia trybów. Decyzja należy do Karola.

Pozycje leżą w pliku lokalnym `paper-trading/moje-pozycje.yaml`, wyłączonym z gita (.gitignore) — repozytorium
jest publiczne, a to są prywatne dane. Raport `paper-trading/moje-pozycje.md` także jest wyłączony z gita.

Dla każdej pozycji: wynik w USD i %, waga w portfelu, ile musi wzrosnąć, żeby wyjść na zero, trend (SMA50/SMA200),
odległość od szczytu 52 tyg., zmienność, stop „chandelier” (LeBeau: najwyższe maksimum z 22 sesji − 3 × ATR22)
i strata przy jego trafieniu, najbliższe wyniki kwartalne. Progi ostrzeżeń zapisane tu z góry.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from .indicators import atr, sma

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "paper-trading" / "moje-pozycje.yaml"
REPORT = ROOT / "paper-trading" / "moje-pozycje.md"

CHANDELIER_N = 22          # LeBeau: 22 sesje (ok. miesiąc)
CHANDELIER_K = 3.0         # 3 × ATR
MAX_WEIGHT = 0.20          # ostrzeżenie: jedna spółka > 20% portfela
BIG_LOSS = -0.15           # ostrzeżenie: strata > 15% od średniej ceny zakupu
EARNINGS_DAYS = 14         # ostrzeżenie: wyniki w ciągu 14 dni (ryzyko luki)
HEADER = ("# Prawdziwe pozycje Karola — TYLKO do opisu ryzyka; system nie składa zleceń.\n"
          "# Plik lokalny, wyłączony z gita (repozytorium jest publiczne). Komendy:\n"
          "#   python -m market_monitor moje-pozycje dodaj SYMBOL --akcje N --cena SREDNIA [--data RRRR-MM-DD]\n"
          "#   python -m market_monitor moje-pozycje usun SYMBOL\n"
          "#   python -m market_monitor moje-pozycje [--kapital USD]\n")


@dataclass
class Analysis:
    symbol: str
    akcje: float
    cena_sr: float
    day: str | None = None
    cena: float | None = None
    wartosc: float | None = None
    koszt: float = 0.0
    wynik: float | None = None
    wynik_pct: float | None = None
    do_zera_pct: float | None = None
    waga: float | None = None
    nad_sma50: bool | None = None
    nad_sma200: bool | None = None
    od_szczytu_pct: float | None = None
    zmiennosc_pct: float | None = None
    stop: float | None = None
    do_stopu_pct: float | None = None
    wynik_na_stopie: float | None = None
    wyniki_dnia: str | None = None
    wyniki_za_dni: int | None = None
    ostrzezenia: list[str] = field(default_factory=list)


# ------------------------------------------------------------------ plik pozycji

def load(path: Path = FILE) -> dict:
    if not Path(path).exists():
        return {"pozycje": [], "kapital_usd": None}
    d = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    d.setdefault("pozycje", [])
    d.setdefault("kapital_usd", None)
    return d


def save(d: dict, path: Path = FILE) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(HEADER + yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")


def add(d: dict, symbol: str, akcje: float, cena: float, data: str | None = None) -> dict:
    """Dopisuje pozycję; ten sam symbol drugi raz = dokupienie (średnia ważona ceną)."""
    if akcje <= 0 or cena <= 0:
        raise ValueError("liczba akcji i średnia cena muszą być dodatnie")
    sym = symbol.upper().strip()
    for p in d["pozycje"]:
        if p["symbol"] == sym:
            n = p["akcje"] + akcje
            p["cena_sr"] = round((p["akcje"] * p["cena_sr"] + akcje * cena) / n, 6)
            p["akcje"] = n
            return d
    row = {"symbol": sym, "akcje": akcje, "cena_sr": cena}
    if data:
        row["data"] = data
    d["pozycje"].append(row)
    return d


def remove(d: dict, symbol: str) -> bool:
    sym = symbol.upper().strip()
    before = len(d["pozycje"])
    d["pozycje"] = [p for p in d["pozycje"] if p["symbol"] != sym]
    return len(d["pozycje"]) < before


# ------------------------------------------------------------------ analiza (bez sieci)

def chandelier_stop(df: pd.DataFrame, n: int = CHANDELIER_N, k: float = CHANDELIER_K) -> float | None:
    if len(df) < n + 1:
        return None
    a = atr(df, n).iloc[-1]
    if not np.isfinite(a):
        return None
    return float(df["high"].iloc[-n:].max() - k * a)


def analyze(pos: dict, df: pd.DataFrame | None, earnings: dict | None = None,
            today: date | None = None) -> Analysis:
    """Opis jednej pozycji na świecach notowanych (nieskorygowanych — cena jak u brokera)."""
    a = Analysis(pos["symbol"], float(pos["akcje"]), float(pos["cena_sr"]))
    a.koszt = a.akcje * a.cena_sr
    if df is None or df.empty:
        a.ostrzezenia.append("brak notowań — sprawdź symbol")
        return a
    c = df["close"]
    a.day = str(df.index[-1].date())
    a.cena = float(c.iloc[-1])
    a.wartosc = a.akcje * a.cena
    a.wynik = a.wartosc - a.koszt
    a.wynik_pct = a.cena / a.cena_sr - 1
    a.do_zera_pct = a.cena_sr / a.cena - 1 if a.cena > 0 else None
    if len(c) >= 50:
        a.nad_sma50 = bool(c.iloc[-1] > sma(c, 50).iloc[-1])
    if len(c) >= 200:
        a.nad_sma200 = bool(c.iloc[-1] > sma(c, 200).iloc[-1])
    a.od_szczytu_pct = float(c.iloc[-1] / df["high"].iloc[-252:].max() - 1)
    r = c.pct_change().dropna().iloc[-20:]
    a.zmiennosc_pct = float(r.std() * math.sqrt(252)) if len(r) >= 10 else None
    a.stop = chandelier_stop(df)
    if a.stop is not None:
        a.do_stopu_pct = a.stop / a.cena - 1
        a.wynik_na_stopie = a.akcje * a.stop - a.koszt
    t = today or date.today()
    if earnings:
        nxt = sorted(d for d in earnings if d >= t)
        if nxt:
            a.wyniki_dnia = str(nxt[0])
            a.wyniki_za_dni = (nxt[0] - t).days
    # ostrzeżenia (progi zapisane z góry na początku modułu)
    if a.wynik_pct is not None and a.wynik_pct <= BIG_LOSS:
        a.ostrzezenia.append(f"strata {a.wynik_pct:.0%} od średniej ceny — do wyjścia na zero potrzeba "
                             f"{a.do_zera_pct:+.0%}")
    if a.nad_sma200 is False:
        a.ostrzezenia.append("kurs pod SMA200 (trend spadkowy)")
    if a.stop is not None and a.cena <= a.stop:
        a.ostrzezenia.append("kurs pod stopem chandelier — trend krótkoterminowy złamany")
    if a.wyniki_za_dni is not None and a.wyniki_za_dni <= EARNINGS_DAYS:
        a.ostrzezenia.append(f"wyniki za {a.wyniki_za_dni} dni ({a.wyniki_dnia}) — ryzyko luki w obie strony")
    return a


def weigh(rows: list[Analysis], kapital: float | None) -> float:
    """Wagi pozycji: względem podanego kapitału albo sumy pozycji. Zwraca podstawę."""
    total = sum(r.wartosc for r in rows if r.wartosc is not None)
    base = kapital if kapital and kapital > 0 else total
    for r in rows:
        if r.wartosc is not None and base > 0:
            r.waga = r.wartosc / base
            if r.waga > MAX_WEIGHT:
                r.ostrzezenia.append(f"koncentracja: {r.waga:.0%} portfela w jednej spółce (próg {MAX_WEIGHT:.0%})")
    return base


def _m(v, fmt=",.0f", suffix=""):
    return "—" if v is None else format(v, fmt) + suffix


def _p(v):
    return "—" if v is None else f"{v * 100:+.1f}%"


def render(rows: list[Analysis], base: float, kapital: float | None) -> str:
    L = ["# Moje pozycje — opis ryzyka (USD)", "",
         "Tylko informacja: system nie składa zleceń i nie łączy się z brokerem. Decyzja należy do Karola. "
         "To nie jest porada inwestycyjna.", ""]
    if not rows:
        L += ["Brak pozycji. Dodaj: `python -m market_monitor moje-pozycje dodaj SYMBOL --akcje N --cena SREDNIA`."]
        return "\n".join(L) + "\n"
    koszt = sum(r.koszt for r in rows)
    wart = sum(r.wartosc for r in rows if r.wartosc is not None)
    L += [f"Suma: koszt {koszt:,.0f} $, wartość {wart:,.0f} $, wynik **{wart - koszt:+,.0f} $** "
          f"({(wart / koszt - 1) * 100 if koszt else 0:+.1f}%). Wagi względem "
          + (f"kapitału {kapital:,.0f} $." if kapital else "sumy pozycji (podaj `--kapital`, żeby liczyć od całego portfela)."),
          "", "| Spółka | Sesja | Akcje | Śr. cena | Kurs | Wynik $ | Wynik | Do zera | Waga | SMA50/200 | Od szczytu 52t "
          "| Zmienność | Stop 22/3 ATR | Do stopu | Wynik na stopie $ | Wyniki kw. |",
          "|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|"]
    for r in rows:
        trend = ("—" if r.nad_sma50 is None else ("nad" if r.nad_sma50 else "pod")) + "/" + \
                ("—" if r.nad_sma200 is None else ("nad" if r.nad_sma200 else "pod"))
        L.append(f"| {r.symbol} | {r.day or '—'} | {r.akcje:g} | {r.cena_sr:,.2f} | {_m(r.cena, ',.2f')} | "
                 f"{_m(r.wynik, '+,.0f')} | {_p(r.wynik_pct)} | {_p(r.do_zera_pct)} | "
                 f"{'—' if r.waga is None else f'{r.waga:.0%}'} | {trend} | {_p(r.od_szczytu_pct)} | "
                 f"{'—' if r.zmiennosc_pct is None else f'{r.zmiennosc_pct:.0%}'} | {_m(r.stop, ',.2f')} | "
                 f"{_p(r.do_stopu_pct)} | {_m(r.wynik_na_stopie, '+,.0f')} | {r.wyniki_dnia or '—'} |")
    warn = [(r.symbol, w) for r in rows for w in r.ostrzezenia]
    L += ["", "## Ostrzeżenia", ""] + ([f"- **{s}**: {w}" for s, w in warn] or ["- brak"])
    L += ["", "## Jak czytać", "",
          "- **Do zera**: o ile kurs musi wzrosnąć, żeby wrócić do średniej ceny zakupu (strata 50% wymaga +100%).",
          "- **Stop 22/3 ATR** (chandelier, LeBeau): najwyższe maksimum z 22 sesji minus 3 × średni zakres dnia. "
          "Poniżej tego poziomu trend krótkoterminowy jest złamany. To punkt odniesienia, nie zlecenie.",
          "- **Wynik na stopie**: ile wyniesie wynik całej pozycji (od średniej ceny), jeśli kurs spadnie do stopu.",
          "- Średnia cena zakupu nie ma znaczenia dla przyszłego kursu. Pytanie kontrolne: czy kupiłbym tę spółkę "
          "dziś, po tej cenie, w tej wielkości? Jeśli nie — to argument za zmniejszeniem, nie „czekaniem na zero”.",
          "- W USA sprzedaż ze stratą może obniżyć podatek (tax-loss harvesting; zasada wash sale: 30 dni) — "
          "do sprawdzenia z doradcą podatkowym."]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ uruchomienie (sieć)

def run(kapital: float | None = None, refresh: bool = True, path: Path = FILE, out: Path = REPORT,
        progress=print) -> tuple[list[Analysis], Path]:
    from . import datastore, earnings

    d = load(path)
    kap = kapital if kapital is not None else d.get("kapital_usd")
    syms = [p["symbol"] for p in d["pozycje"]]
    frames: dict[str, pd.DataFrame] = {}
    if syms:
        start = (pd.Timestamp.today() - pd.DateOffset(years=2)).strftime("%Y-%m-%d")
        with datastore.connect() as cache:
            if refresh:
                datastore.update_daily(cache, syms, start=start, stooq=None)
            frames = datastore.load(cache, syms, adjusted=False, start=start)
    rows = []
    for p in d["pozycje"]:
        ed = earnings.fetch_earnings_dates(p["symbol"]) if refresh else None
        rows.append(analyze(p, frames.get(p["symbol"]), ed))
    base = weigh(rows, kap)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(rows, base, kap), encoding="utf-8")
    return rows, out
