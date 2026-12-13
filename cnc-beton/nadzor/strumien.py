"""Strumieniowanie G-code metodą liczenia znaków (jak w Grbl/grblHAL) przez dowolny transport.

Transport musi mieć: zapisz(bytes), czytaj_linie() -> list[str] (nieblokujące), krok(dt).
Linia trafia do sterownika tylko, gdy suma niepotwierdzonych znaków (z '\\n') mieści się w buforze RX.
Każde 'ok' / 'error' zwalnia najstarszą linię.
"""
from __future__ import annotations

from collections import deque

from .protokol import RX_BUFOR_GRBLHAL, oczysc_linie


class Strumien:
    def __init__(self, linie, transport, bufor=RX_BUFOR_GRBLHAL, stop_na_bledzie=True):
        self.do_wyslania = deque(l for l in (oczysc_linie(x) for x in linie) if l)
        # Sprawdź całą kolejkę przed wysłaniem pierwszego polecenia.
        for nr, linia in enumerate(self.do_wyslania, 1):
            if not linia.isascii() or len(linia) + 1 > bufor:
                raise ValueError(f"linia {nr}: wymagane ASCII i maksymalnie {bufor} bajtów RX z LF")
        self.transport = transport
        self.bufor = bufor
        self.w_buforze = deque()        # (nr, długość)
        self.wyslane = 0
        self.potwierdzone = 0
        self.bledy = []                 # (nr linii, kod)
        self.stop_na_bledzie = stop_na_bledzie
        self.zatrzymany = False
        self.powod = None

    @property
    def zajete(self):
        return sum(n for _, n in self.w_buforze)

    def pompuj(self):
        if self.zatrzymany:
            return
        while self.do_wyslania:
            linia = self.do_wyslania[0]
            n = len(linia) + 1
            if self.zajete + n > self.bufor:
                break
            self.do_wyslania.popleft()
            self.wyslane += 1
            self.w_buforze.append((self.wyslane, n))
            self.transport.zapisz((linia + "\n").encode())

    def potwierdz(self, rodzaj, wartosc=None):
        if not self.w_buforze:
            return
        nr, _ = self.w_buforze.popleft()
        self.potwierdzone += 1
        if rodzaj == "error":
            self.bledy.append((nr, wartosc))
            if self.stop_na_bledzie:
                self.zatrzymaj(f"error:{wartosc} w linii {nr}")

    def zatrzymaj(self, powod):
        """Nie wysyła dalszych linii (to, co już w sterowniku, zatrzymuje reguła przez '!' / reset)."""
        self.zatrzymany = True
        self.powod = self.powod or powod

    @property
    def skonczony(self):
        return (not self.do_wyslania or self.zatrzymany) and not self.w_buforze
