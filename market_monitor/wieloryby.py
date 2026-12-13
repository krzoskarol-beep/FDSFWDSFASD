"""Portfele wielorybów — pozycje znanych inwestorów z raportów SEC 13F-HR (opis, nie sygnały).

Dane: migawki JSON w paper-trading/wieloryby/13f-<cik>-<data_kwartału>.json (zapisane z SEC EDGAR przez
Firecrawl Alexandria, bo sec.gov nie jest dostępny z sieci środowiska). Ten moduł tylko je czyta — bez sieci.

Ograniczenia 13F, o których raport mówi wprost:
- raport składa się do 45 dni po końcu kwartału, więc pozycje są stare o 6–20 tygodni;
- tylko długie pozycje w akcjach z USA (bez krótkiej sprzedaży, gotówki, obligacji, spółek spoza listy SEC);
- część funduszy podaje wartości w tysiącach dolarów, dlatego porównujemy udziały w portfelu, nie kwoty.
Hipoteza nr 8 (kopiowanie Berkshire z 13F) nie jest jeszcze zbadana — kopiowanie wielorybów nie generuje zleceń.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "paper-trading" / "wieloryby"

# Skróty używane w nazwach emitentów w 13F → pełne słowa (do dopasowania z nazwami z Yahoo).
ABBREV = {
    "AMER": "AMERICA", "FINL": "FINANCIAL", "HLDGS": "HOLDINGS", "HLDG": "HOLDING", "INTL": "INTERNATIONAL",
    "MATLS": "MATERIALS", "SYS": "SYSTEMS", "TECHN": "TECHNOLOGIES", "TECH": "TECHNOLOGIES",
    "ENTMT": "ENTERTAINMENT", "GEN": "GENERAL", "PAC": "PACIFIC", "SVCS": "SERVICES", "MGMT": "MANAGEMENT",
    "PETE": "PETROLEUM", "COMMUNICATIONS": "COMMUNICATIONS", "INS": "INSURANCE", "PHARMACEUTICALS": "PHARMACEUTICALS",
    "SOLUTIONS": "SOLUTIONS", "BANCORPORATION": "BANCORP", "MFG": "MANUFACTURING", "DEL": "", "NEW": "",
    "FORMERLY": "", "THE": "", "ENTERPRISES": "ENTERPRISES",
}
SUFFIXES = {"INC", "CORP", "CORPORATION", "CO", "COMPANY", "LTD", "LIMITED", "PLC", "LP", "L", "P", "SA", "NV",
            "AG", "SE", "N", "V", "HOLDINGS", "HOLDING", "GROUP", "INCORPORATED", "THE", "CL", "A", "B", "C"}


@dataclass
class Snapshot:
    manager: str
    cik: str
    report_date: str
    filing_date: str
    source_url: str
    positions: pd.DataFrame = field(repr=False)   # issuer, shares, value, weight (po emitencie, tylko akcje)


def norm_name(name: str) -> str:
    """Nazwa do porównań: wielkie litery, bez interpunkcji, skróty rozwinięte, bez form prawnych."""
    words = re.sub(r"[^A-Z0-9 ]", " ", (name or "").upper().replace("&", " AND ")).split()
    out = []
    for w in words:
        w = ABBREV.get(w, w)
        if w and w not in SUFFIXES:
            out.append(w)
    return " ".join(out)


def snapshot_from_dict(d: dict) -> Snapshot:
    rows = [h for h in d["holdings"] if not h.get("put_call")]
    df = pd.DataFrame(rows, columns=["issuer", "cusip", "shares", "value"]) if rows else \
        pd.DataFrame(columns=["issuer", "cusip", "shares", "value"])
    df["klucz"] = df["issuer"].map(norm_name)
    pos = (df.groupby("klucz", as_index=False)
             .agg(issuer=("issuer", "first"), shares=("shares", "sum"), value=("value", "sum")))
    total = pos["value"].sum()
    pos["weight"] = pos["value"] / total if total else 0.0
    pos = pos.sort_values("value", ascending=False).reset_index(drop=True)
    return Snapshot(manager=d["manager"], cik=str(int(d["cik"])), report_date=d["report_date"],
                    filing_date=d["filing_date"], source_url=d.get("source_url", ""), positions=pos)


def load_snapshots(directory: Path = DIR) -> dict[str, dict[str, Snapshot]]:
    """cik → {data kwartału → migawka}."""
    out: dict[str, dict[str, Snapshot]] = {}
    for p in sorted(Path(directory).glob("13f-*.json")):
        s = snapshot_from_dict(json.loads(p.read_text(encoding="utf-8")))
        out.setdefault(s.cik, {})[s.report_date] = s
    return out


def changes(prev: Snapshot | None, cur: Snapshot, threshold: float = 0.10) -> pd.DataFrame:
    """Zmiany pozycji kwartał do kwartału po liczbie akcji (nie po wartości — ta zmienia się z kursem).

    Status: NOWA, ZWIĘKSZONA (≥ +threshold), ZMNIEJSZONA (≤ −threshold), BEZ ZMIAN, SPRZEDANA.
    Bez poprzedniego kwartału: wszystkie pozycje oznaczone BRAK PORÓWNANIA."""
    cur_p = cur.positions.set_index("klucz")
    if prev is None:
        out = cur_p.assign(status="BRAK PORÓWNANIA", zmiana_akcji=float("nan"))
        return out.reset_index()
    prev_p = prev.positions.set_index("klucz")
    rows = []
    for k, r in cur_p.iterrows():
        if k not in prev_p.index:
            st, ch = "NOWA", float("nan")
        else:
            before = prev_p.at[k, "shares"]
            ch = r.shares / before - 1 if before else float("nan")
            st = "ZWIĘKSZONA" if ch >= threshold else "ZMNIEJSZONA" if ch <= -threshold else "BEZ ZMIAN"
        rows.append(dict(klucz=k, issuer=r.issuer, shares=r.shares, value=r.value, weight=r.weight,
                         status=st, zmiana_akcji=ch))
    for k, r in prev_p.iterrows():
        if k not in cur_p.index:
            rows.append(dict(klucz=k, issuer=r.issuer, shares=0, value=0.0, weight=0.0,
                             status="SPRZEDANA", zmiana_akcji=-1.0))
    return pd.DataFrame(rows)


def latest_changes(snaps: dict[str, dict[str, Snapshot]]) -> dict[str, tuple[Snapshot, pd.DataFrame]]:
    """Dla każdego inwestora: najnowsza migawka i zmiany względem poprzedniej (jeśli jest)."""
    out = {}
    for cik, by_date in snaps.items():
        dates = sorted(by_date)
        cur = by_date[dates[-1]]
        prev = by_date[dates[-2]] if len(dates) > 1 else None
        out[cik] = (cur, changes(prev, cur))
    return out


def consensus(latest: dict[str, tuple[Snapshot, pd.DataFrame]]) -> pd.DataFrame:
    """Po emitencie: ilu wielorybów trzyma, średni udział w ich portfelach, ilu kupiło/dołożyło w ostatnim kwartale."""
    rows = []
    for cur, ch in latest.values():
        for r in ch.itertuples():
            if r.status == "SPRZEDANA":
                rows.append(dict(klucz=r.klucz, issuer=r.issuer, manager=cur.manager, held=0, weight=0.0,
                                 kupuje=0, sprzedaje=1))
                continue
            rows.append(dict(klucz=r.klucz, issuer=r.issuer, manager=cur.manager, held=1, weight=r.weight,
                             kupuje=int(r.status in ("NOWA", "ZWIĘKSZONA")),
                             sprzedaje=int(r.status == "ZMNIEJSZONA")))
    if not rows:
        return pd.DataFrame(columns=["klucz", "issuer", "wieloryby", "kto", "sredni_udzial", "kupuje", "sprzedaje"])
    df = pd.DataFrame(rows)
    held = df[df.held == 1]
    g = df.groupby("klucz").agg(issuer=("issuer", "first"), wieloryby=("held", "sum"),
                                kupuje=("kupuje", "sum"), sprzedaje=("sprzedaje", "sum"))
    g["kto"] = held.groupby("klucz")["manager"].apply(lambda s: ", ".join(short_manager(m) for m in s))
    g["sredni_udzial"] = held.groupby("klucz")["weight"].mean()
    g = g.fillna({"kto": "", "sredni_udzial": 0.0}).reset_index()
    return g.sort_values(["wieloryby", "kupuje", "sredni_udzial"], ascending=False).reset_index(drop=True)


def short_manager(name: str) -> str:
    words = [w for w in re.sub(r"[^A-Za-z ]", " ", name).split()
             if w.upper() not in {"LLC", "LP", "INC", "MA", "L", "P", "THE", "MANAGEMENT", "CAPITAL", "GROUP", "FAMILY",
                                  "OFFICE", "HATHAWAY"}]
    return " ".join(words[:2]).title() if words else name


def match_tickers(issuer_keys: list[str], names: dict[str, str]) -> dict[str, str]:
    """klucz emitenta (norm_name) → ticker, po nazwach spółek z Yahoo (ticker → nazwa).

    Dopasowanie: identyczna nazwa po normalizacji, a gdy brak — każde słowo 13F jest początkiem kolejnego słowa nazwy
    (np. „OREILLY AUTOMOTIVE” ~ „O REILLY AUTOMOTIVE”). Niejednoznaczne (> 1 kandydat) — bez tickera."""
    by_norm: dict[str, list[str]] = {}
    for t, n in names.items():
        by_norm.setdefault(norm_name(n), []).append(t)
    compact = {k.replace(" ", ""): v for k, v in by_norm.items()}
    out = {}
    for k in issuer_keys:
        if k in by_norm and len(by_norm[k]) == 1:
            out[k] = by_norm[k][0]
            continue
        if k.replace(" ", "") in compact and len(compact[k.replace(" ", "")]) == 1:
            out[k] = compact[k.replace(" ", "")][0]
            continue
        kw = k.split()
        cands = set()
        for nk, ts in by_norm.items():
            nw = nk.split()
            if kw and len(nw) >= len(kw) and all(n.startswith(w) for w, n in zip(kw, nw)) and len(nw) - len(kw) <= 1:
                cands.update(ts)
        if len(cands) == 1:
            out[k] = cands.pop()
    return out
