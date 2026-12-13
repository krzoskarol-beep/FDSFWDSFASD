"""Fizyczny czujnik mocy frezarki: przekładnik SCT-013 + RP2040 (Pico), USB-CDC (docs/10 rozdz. 6).

Protokół (tylko odczyt, czujnik niczego nie przyjmuje): jedna próbka na linię, moc w watach jako liczba
zmiennoprzecinkowa, docelowo 20 Hz; linie zaczynające się od `#` to komentarze (np. nagłówek po starcie
RP2040). Kalibracja przeliczenia prądu na moc – watomierzem przy pierwszym uruchomieniu (T-N1, docs/06).

Interfejs jak `nadzor.wirtualny.CzujnikMocy`: `odczyt(t)` zwraca (czas, waty) ostatniej próbki albo None,
gdy czujnik jeszcze nic nie przysłał. Zamilknięcie czujnika wykrywa nadzór po czasie próbki
(`Ustawienia.czujnik_martwy`), więc sterownik zwraca starą próbkę z jej czasem, a nie świeżą.
"""
from __future__ import annotations


class CzujnikSzeregowy:
    """`transport` ma `czytaj_linie()` (np. `TransportSzeregowy` z nadzor.__main__ albo port w testach)."""

    def __init__(self, transport):
        self.tr = transport
        self._ost = None          # (t, W) ostatniej poprawnej próbki
        self.bledne = 0           # linie, których nie dało się odczytać jako mocy

    def odczyt(self, t):
        for ln in self.tr.czytaj_linie():
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            try:
                p = float(s.replace(",", "."))
            except ValueError:
                self.bledne += 1
                continue
            if p >= 0:
                self._ost = (t, p)
        return self._ost
