"""Ustawienia (nadpisywalne zmiennymi środowiskowymi)."""

from __future__ import annotations

import os
from pathlib import Path

from truck_monitor.model import Filtr

KATALOG_DANYCH = Path(os.environ.get("DANE_DIR", Path(__file__).resolve().parent / "dane"))
USER_AGENT = os.environ.get(
    "USER_AGENT", "Mozilla/5.0 (compatible; cascadia-monitor/1.0; prywatny monitor ofert, 3x dziennie)")

_DOMYSLNY = Filtr()


def _float(nazwa: str, domyslnie: float) -> float:
    return float(os.environ.get(nazwa, domyslnie))


def _int(nazwa: str, domyslnie: int | None) -> int | None:
    """Pusta wartość lub 0 = bez limitu (None)."""
    surowe = os.environ.get(nazwa)
    if surowe is None:
        return domyslnie
    wartosc = int(float(surowe)) if surowe.strip() else 0
    return wartosc or None


def _tekst(nazwa: str, domyslnie: str) -> str:
    return os.environ.get(nazwa, domyslnie).strip()


def pauza() -> tuple[float, float]:
    return _float("PAUZA_MIN", 1.0), _float("PAUZA_MAX", 3.0)


def filtr_z_env() -> Filtr:
    """Filtry obowiązkowe: cena, przełożenie, rocznik, model, silnik, skrzynia, moc.

    Pusta wartość MODEL / SILNIK / SKRZYNIA wyłącza dany warunek; MAX_ROK / MAX_KM = 0 to brak limitu.
    """
    return Filtr(
        max_cena=int(_float("MAX_CENA", _DOMYSLNY.max_cena)),
        max_przelozenie=_float("MAX_PRZELOZENIE", _DOMYSLNY.max_przelozenie),
        nieznane_przelozenie_ok=os.environ.get("NIEZNANE_PRZELOZENIE_OK", "1") != "0",
        min_rok=_int("MIN_ROK", _DOMYSLNY.min_rok) or 0,
        max_rok=_int("MAX_ROK", _DOMYSLNY.max_rok),
        model=_tekst("MODEL", _DOMYSLNY.model),
        silnik=_tekst("SILNIK", _DOMYSLNY.silnik),
        skrzynia=_tekst("SKRZYNIA", _DOMYSLNY.skrzynia),
        min_km=_int("MIN_KM", _DOMYSLNY.min_km) or 0,
        max_km=_int("MAX_KM", _DOMYSLNY.max_km),
    )
