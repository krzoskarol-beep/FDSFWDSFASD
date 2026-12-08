"""Rejestr prób i Deflated Sharpe Ratio — ochrona przed „zwycięzcą z przypadku”.

Każda konfiguracja oceniona na danych spoza okna uczącego to jedna próba. Im więcej prób, tym wyższy
najlepszy wynik pojawia się przypadkiem, nawet bez żadnej przewagi. Deflated Sharpe (Bailey i López de Prado,
„The Deflated Sharpe Ratio”, 2014) to prawdopodobieństwo, że prawdziwy Sharpe > 0 po uwzględnieniu liczby
prób, długości próby oraz skośności i kurtozy zwrotów.

Wariancja Sharpe'a między próbami nie jest zapisana dla starych badań, więc przyjęta jest wariancja
estymatora przy braku przewagi: 1 / (T − 1). To założenie hipotezy zerowej, nie dopasowanie do wyniku.
"""
from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path
from statistics import NormalDist

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "paper-trading" / "rejestr-prob.json"
EULER_GAMMA = 0.5772156649015329
MIN_OBS = 60
_N = NormalDist()


def load(path: Path = REGISTRY) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).exists() else []


def liczba_prob(reg: list[dict] | None = None) -> int:
    return sum(int(e["konfiguracje"]) for e in (load() if reg is None else reg))


def n_dla(id_: str, reg: list[dict] | None = None) -> int:
    """Liczba prób łącznie z tą: wcześniejsze wpisy (bez tego id) + 1. Powtórne badanie nie zawyża liczby."""
    reg = load() if reg is None else reg
    return liczba_prob([e for e in reg if e["id"] != id_]) + 1


def dodaj(id_: str, opis: str, konfiguracje: int, wynik: str, zrodlo: str,
          path: Path = REGISTRY, dzien: str | None = None) -> list[dict]:
    """Dopisuje próbę (ponowny zapis tego samego id aktualizuje wynik, nie dubluje liczby prób)."""
    reg = load(path)
    entry = {"id": id_, "data": dzien or date.today().isoformat(), "opis": opis,
             "konfiguracje": int(konfiguracje), "wynik": wynik, "zrodlo": zrodlo}
    for i, e in enumerate(reg):
        if e["id"] == id_:
            entry["data"] = e["data"]
            reg[i] = entry
            break
    else:
        reg.append(entry)
    Path(path).write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return reg


def expected_max_sr(n_trials: int, t: int) -> float:
    """Oczekiwany najwyższy Sharpe (na okres) z n prób bez przewagi."""
    if n_trials <= 1:
        return 0.0
    sd = math.sqrt(1.0 / (t - 1))
    return sd * ((1 - EULER_GAMMA) * _N.inv_cdf(1 - 1 / n_trials)
                 + EULER_GAMMA * _N.inv_cdf(1 - 1 / (n_trials * math.e)))


def deflated_sharpe(returns: pd.Series, n_trials: int, periods_per_year: int = 252) -> dict | None:
    r = pd.Series(returns, dtype=float).dropna()
    t = len(r)
    sd = r.std(ddof=1)
    if t < MIN_OBS or not sd or not math.isfinite(sd):
        return None
    sr = float(r.mean() / sd)
    c = r - r.mean()
    s0 = float(r.std(ddof=0))
    skew = float((c ** 3).mean() / s0 ** 3)
    kurt = float((c ** 4).mean() / s0 ** 4)
    sr0 = expected_max_sr(n_trials, t)
    denom = 1 - skew * sr + (kurt - 1) / 4 * sr ** 2
    if denom <= 0:
        return None
    z = (sr - sr0) * math.sqrt(t - 1) / math.sqrt(denom)
    return {"dsr": _N.cdf(z), "sr": sr, "sr_annual": sr * math.sqrt(periods_per_year),
            "sr0": sr0, "sr0_annual": sr0 * math.sqrt(periods_per_year),
            "n_trials": int(n_trials), "t": t, "skew": skew, "kurt": kurt}


def dsr_from_equity(equity: pd.Series, n_trials: int) -> dict | None:
    return deflated_sharpe(pd.Series(equity, dtype=float).pct_change().dropna(), n_trials)
