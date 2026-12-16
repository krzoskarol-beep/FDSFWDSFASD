"""Ustawienia (nadpisywalne zmiennymi środowiskowymi)."""

from __future__ import annotations

import os
from pathlib import Path

from truck_monitor.model import Filtr

KATALOG_DANYCH = Path(os.environ.get("DANE_DIR", Path(__file__).resolve().parent / "dane"))
USER_AGENT = os.environ.get(
    "USER_AGENT", "Mozilla/5.0 (compatible; cascadia-monitor/1.0; prywatny monitor ofert, 2x dziennie)")


def _float(nazwa: str, domyslnie: float) -> float:
    return float(os.environ.get(nazwa, domyslnie))


def pauza() -> tuple[float, float]:
    return _float("PAUZA_MIN", 1.0), _float("PAUZA_MAX", 3.0)


def filtr_z_env() -> Filtr:
    return Filtr(
        max_cena=int(_float("MAX_CENA", 60000)),
        max_przelozenie=_float("MAX_PRZELOZENIE", 2.41),
        nieznane_przelozenie_ok=os.environ.get("NIEZNANE_PRZELOZENIE_OK", "1") != "0",
    )
