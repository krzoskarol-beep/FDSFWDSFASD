"""Wyniki badań w USD (Karol mieszka w USA, 10.12.2026) — przeliczenie CAGR liczonego w PLN na widok inwestora w USD.

Badania liczą kapitał w PLN (kurs z dnia transakcji). Inwestor w USA widzi ten sam kapitał w dolarach:
wartość_USD(t) = wartość_PLN(t) / kurs_USDPLN(t), więc CAGR_USD = (1 + CAGR_PLN) / (1 + CAGR_kursu) − 1.
To wierne dla całego kapitału (pozycje i gotówka). Bramka zostaje bez zmian — to opis informacyjny (U11).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "paper-trading" / "rejestr-prob.json"
OUT = ROOT / "paper-trading" / "wyniki-usd.md"
STUDY_START, STUDY_END = "2011-01-01", None


def fx_cagr(fx: pd.Series, start: str, end: str | None = None) -> float:
    """Roczna zmiana kursu USD/PLN (dodatnia = dolar się umacniał)."""
    f = fx.dropna().sort_index()
    f = f[f.index >= pd.Timestamp(start)]
    if end:
        f = f[f.index <= pd.Timestamp(end)]
    years = (f.index[-1] - f.index[0]).days / 365.25
    return float((f.iloc[-1] / f.iloc[0]) ** (1 / years) - 1)


def pln_to_usd_cagr(cagr_pln_pct: float, fxc: float) -> float:
    return ((1 + cagr_pln_pct / 100) / (1 + fxc) - 1) * 100


def registry_cagrs(path: Path = REGISTRY) -> list[tuple[str, float, float | None]]:
    """(id, CAGR strategii w PLN, CAGR SPY w PLN) z opisów wyników w rejestrze prób."""
    out = []
    for e in json.loads(Path(path).read_text(encoding="utf-8")):
        m = re.search(r"CAGR\s+(-?[\d.,]+)%\s+vs\s+SPY\s+(-?[\d.,]+)%", e.get("wynik", ""))
        if m:
            out.append((e["id"], float(m.group(1).replace(",", ".")), float(m.group(2).replace(",", "."))))
    return out


def render(rows, fxc: float, spy_usd: float, spy_pln: float, start: str, end: str) -> str:
    L = ["# Wyniki badań w USD (informacyjnie)", "",
         f"Okres badań {start} → {end}. Kurs USD/PLN zmieniał się średnio o {fxc * 100:+.2f}% rocznie "
         "(dolar się umacniał), więc w dolarach wszystkie wyniki są o tyle niższe niż w złotówkach.",
         "Bramka bez zmian: strategia i SPY przeliczają się tym samym kursem, więc „bije / nie bije SPY” "
         "wychodzi tak samo w obu walutach.", "",
         f"SPY kup i trzymaj: {spy_pln:+.1f}% rocznie w PLN, **{spy_usd:+.1f}% rocznie w USD**.", "",
         "| Badanie | CAGR w PLN | CAGR w USD | SPY w USD | Różnica do SPY |", "|---|---:|---:|---:|---:|"]
    for i, c, s in rows:
        cu = pln_to_usd_cagr(c, fxc)
        su = pln_to_usd_cagr(s, fxc) if s is not None else spy_usd
        L.append(f"| {i} | {c:+.1f}% | {cu:+.1f}% | {su:+.1f}% | {cu - su:+.1f} pkt |")
    L += ["", "Uwaga: PEAD (v5) miał krótszy okres badania (historia zaskoczeń z Yahoo) — przeliczenie kursem z całego "
          "okresu jest tam przybliżone.",
          "Uwaga: kopiowanie Berkshire (v6) od 08.2013 — przeliczenie przybliżone; w raporcie: +5.3% w USD vs SPY "
          "+13.1% i BRK-B +12.4%.",
          "Uwaga: v8 i v10 liczą bramkę wprost w USD (raporty: v8 +11.3%, v10 +4.7% w USD vs SPY +13.3%); tu "
          "przeliczenie kursem z całego okresu, stąd różnice o ok. 0,1 pkt.", "", "Źródło liczb strategii: `rejestr-prob.json` (wyniki netto po kosztach, w PLN). Przeliczenie: "
          "(1 + CAGR_PLN) / (1 + zmiana kursu) − 1."]
    return "\n".join(L) + "\n"


def run(out: Path = OUT) -> Path:
    from . import datastore

    with datastore.connect() as c:
        d = datastore.load(c, ["SPY", "PLN=X"], adjusted=True)
    fx, spy = d["PLN=X"]["close"], d["SPY"]["close"].dropna()
    spy = spy[spy.index >= pd.Timestamp(STUDY_START)]
    end = str(spy.index[-1].date())
    fxc = fx_cagr(fx, STUDY_START, end)
    years = (spy.index[-1] - spy.index[0]).days / 365.25
    spy_usd = float((spy.iloc[-1] / spy.iloc[0]) ** (1 / years) - 1) * 100
    spy_pln = ((1 + spy_usd / 100) * (1 + fxc) - 1) * 100
    out.write_text(render(registry_cagrs(), fxc, spy_usd, spy_pln, STUDY_START, end), encoding="utf-8")
    return out
