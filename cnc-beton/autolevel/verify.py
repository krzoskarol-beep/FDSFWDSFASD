"""Weryfikacja mapy tuż przed frezowaniem (po przestawieniu/potrąceniu ramy, po przerwie).

Kilka punktów kontrolnych (4 wsunięte narożniki + środek) mierzonych tą samą sondą
i porównanych z interpolacją mapy. |Δ| > tol w którymkolwiek -> mapa nieważna, skan
od nowa. Wynik zapisywany do JSON; `koryguj` wymaga świeżej, pozytywnej weryfikacji.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .config import Konfiguracja
from .heightmap import Mapa
from .probe_log import punkty_z_logu
from .probe_program import program_punktow, punkty_kontrolne


class BladWeryfikacji(Exception):
    pass


def program_weryfikacji(mapa: Mapa, cfg: Konfiguracja) -> tuple[list[str], list]:
    pkt = punkty_kontrolne(mapa)
    return program_punktow(pkt, cfg, f"weryfikacja mapy {mapa.skrot()}"), pkt


def sprawdz(mapa: Mapa, punkty, z_zmierzone, cfg: Konfiguracja, wco=None) -> dict:
    """Porównanie punktów kontrolnych z mapą. Nie rzuca – zwraca wynik z 'ok'."""
    roznice = []
    for (x, y), z in zip(punkty, z_zmierzone):
        roznice.append({"x": x, "y": y, "z": z, "mapa": mapa.z_interp(x, y),
                        "delta": z - mapa.z_interp(x, y)})
    max_abs = max(abs(r["delta"]) for r in roznice)
    uwagi = []
    if mapa.wco_g54 is not None and wco is not None:
        dw = max(abs(a - b) for a, b in zip(mapa.wco_g54, wco))
        if dw > 1e-3:
            uwagi.append(f"G54 zmienione od skanu o {dw:.3f} mm – plik korekty przywróci G54 z mapy")
    srednia = sum(r["delta"] for r in roznice) / len(roznice)
    if max_abs > cfg.tol_weryfikacja and all(abs(r["delta"] - srednia) <= cfg.tol_weryfikacja / 2
                                             for r in roznice):
        uwagi.append(f"wszystkie punkty przesunięte o ~{srednia:+.3f} mm – rama osiadła/podniesiona "
                     "albo sonda rozłożona inaczej niż przy skanie")
    return {"format": "alcnc-verify/1", "ok": max_abs <= cfg.tol_weryfikacja,
            "max_abs_delta": round(max_abs, 4), "tol": cfg.tol_weryfikacja,
            "mapa": mapa.skrot(), "mapa_utworzono": mapa.utworzono,
            "utworzono": datetime.now(timezone.utc).isoformat(),
            "punkty": roznice, "uwagi": uwagi}


def sprawdz_log(mapa: Mapa, tekst: str, cfg: Konfiguracja, wco=None) -> dict:
    pkt = punkty_kontrolne(mapa)
    zs, wco_log = punkty_z_logu(tekst, pkt, cfg, wco)
    return sprawdz(mapa, pkt, zs, cfg, wco=wco_log)


def zapisz(wynik: dict, sciezka) -> None:
    Path(sciezka).write_text(json.dumps(wynik, indent=1, ensure_ascii=False), encoding="utf-8")


def wymagaj(sciezka, mapa: Mapa, cfg: Konfiguracja | None = None, teraz: datetime | None = None) -> dict:
    """Warunek uruchomienia korekty: pozytywna weryfikacja TEJ mapy, nowsza niż mapa i nie starsza niż
    cfg.max_wiek_weryfikacji_min – wynik sprzed godzin nie mówi, czy rama stoi tam, gdzie stała przy skanie."""
    try:
        w = json.loads(Path(sciezka).read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise BladWeryfikacji(f"brak pliku weryfikacji {sciezka}") from e
    if w.get("format") != "alcnc-verify/1":
        raise BladWeryfikacji("to nie jest plik weryfikacji")
    if w.get("mapa") != mapa.skrot():
        raise BladWeryfikacji("weryfikacja dotyczy innej mapy")
    if not w.get("ok"):
        raise BladWeryfikacji(f"weryfikacja NEGATYWNA (max |Δ| {w.get('max_abs_delta')} mm) – zeskanuj ponownie")
    if w.get("utworzono", "") < mapa.utworzono:
        raise BladWeryfikacji("weryfikacja starsza niż mapa")
    limit = (cfg or Konfiguracja()).max_wiek_weryfikacji_min
    if limit > 0:
        try:
            utworzono = datetime.fromisoformat(w["utworzono"])
        except (KeyError, ValueError) as e:
            raise BladWeryfikacji("plik weryfikacji bez czytelnej daty – powtórz weryfikację") from e
        if utworzono.tzinfo is None:
            utworzono = utworzono.replace(tzinfo=timezone.utc)
        wiek = ((teraz or datetime.now(timezone.utc)) - utworzono).total_seconds() / 60.0
        if wiek > limit:
            raise BladWeryfikacji(f"weryfikacja sprzed {wiek:.0f} min (limit {limit:g} min) – powtórz "
                                  "weryfikacja-program / weryfikacja-sprawdz przed korektą")
    return w
