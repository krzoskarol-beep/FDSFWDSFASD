"""Adapter czujnika długości na protokół grblHAL (G53, G38.3, M66) i wirtualny sterownik do jego testów.

`zmierz_frez` rozmawia z obiektem o metodach `wejscia`, `jedz` i `szukaj`. `SimCzujnik` woła je wprost.
`MaszynaGrbl` wysyła to samo jako linie do transportu grblHAL:

  * `jedz`  → `G90` + `G53 G0` (współrzędne maszynowe, jeden blok),
  * `szukaj` → `G53 G38.3` (dojazd z sondowaniem, bez alarmu gdy brak przełączenia),
  * `wejscia` → raport `?` (Pn, wrzeciono) oraz osobno `M66 P0 L0` i `M66 P1 L0` (styk NO czujnika
    i przełącznik POMIAR). grblHAL nie odpowiada na M66 tekstem: wynik idzie do #5399 i jednorazowo do pola
    `|In:n` najbliższego raportu stanu (-1 = brak wejścia / przekroczony czas). Źródło: grblHAL core,
    `gcode.c` (M66 → `sys.var5399`, `report_add_realtime(Report_M66Result)`) i `report.c` (`|In:`).
    Dlatego każde M66 idzie osobno, a wynik jest brany z pierwszego raportu z `|In:` po tej jednej linii.

`WirtualnyCzujnik` to wirtualny grblHAL z tłoczkiem czujnika długości. Te same usterki co `SimCzujnik`,
więc `zmierz_frez` przechodzi na adapterze, a nie tylko na symulatorze wywołań.
"""
from __future__ import annotations

import random

from nadzor.wirtualny import WirtualnyGrbl

from .dlugosc_frezu import BladPomiaru, Stanowisko, Wejscia


class WirtualnyCzujnik(WirtualnyGrbl):
    """grblHAL z czujnikiem długości w `st` (G53). Usterki jak `SimCzujnik`."""

    def __init__(self, st: Stanowisko, wysiew=0.0, h_cz=0.0, usterki=(), szum_mm=0.0, seed=1, **_kw):
        super().__init__()
        self.st = st
        self.h_cz = h_cz
        self.L = (st.z_cz_nom - h_cz) + wysiew
        self.h_akt = h_cz
        self.usterki = set(usterki)
        self.szum = szum_mm
        self.rng = random.Random(seed)
        self.ruchy = 0
        self.min_z = st.z_bezp
        self.mpos = [0.0, 0.0, st.z_bezp]

    def _koniec(self):
        return None if "brak_frezu" in self.usterki else self.mpos[2] - self.L

    def _wcisniety(self):
        if "zablokowany" in self.usterki:
            return True
        k = self._koniec()
        return (k is not None and abs(self.mpos[0] - self.st.x) < 1 and abs(self.mpos[1] - self.st.y) < 1
                and k <= self.h_akt + 1e-9)

    def sonda_aktywna(self):
        """NC czujnika na wejściu sondy (przełącznik w POMIAR). Otwarte = wyzwolone = litera P."""
        w = self._wcisniety()
        return (w and "zwarty_nc" not in self.usterki) or "przerwa" in self.usterki

    def pin(self, nr: int) -> bool:
        if nr == 0:
            return self._wcisniety() and "brak_no" not in self.usterki
        if nr == 1:
            return "praca" not in self.usterki
        return False

    def raport(self):
        if "wrzeciono" in self.usterki or ("wrzeciono_w_trakcie" in self.usterki and self.ruchy > 1):
            self.wrzeciono = True
            self.S = self.S or 1000.0
        return super().raport()

    def _ruch(self, b, dt):
        if getattr(self, "_blok", None) is not b:
            self._blok = b
            self.h_akt = self.h_cz + (self.rng.uniform(-self.szum, self.szum) if self.szum else 0.0)
        zostalo = super()._ruch(b, dt)
        if self.aktywny is None:
            self.ruchy += 1
            self._blok = None
            self.min_z = min(self.min_z, self.mpos[2])
        return zostalo

    def wsuniecie_tloczka(self):
        """Ile tłoczek zszedł poniżej punktu przełączenia (twardy opór przy skok_tloczka)."""
        return max(0.0, self.h_cz - (self.min_z - self.L))


class MaszynaGrbl:
    """`zmierz_frez` przez linie G-code. `maszyna` ma `zapisz`, `czytaj_linie`, `krok` i `stan` (wirtualny grblHAL
    albo, na sprzęcie, adapter z tymi metodami)."""

    def __init__(self, maszyna, dt=0.02):
        self.m = maszyna
        self.dt = dt

    def _ruchy(self, linie, t_max=120.0):
        """Wyślij linie i czekaj na koniec ruchu. Wirtualny sterownik zgłasza stan atrybutami; port szeregowy
        (transport bez `stan`/`plan`) jest odpytywany komendą `?`, a koniec to: `ok` dla każdej linii,
        raport PRB dla sondowań i świeży status Idle – samo `ok` znaczy tylko przyjęcie do planera.
        Na końcu idzie `G4 P0`: grblHAL odsyła jego `ok` dopiero przy pustym planerze (mc_dwell →
        protocol_buffer_synchronize), więc raport Idle sprzed startu cyklu nie kończy czekania (P5, docs/19)."""
        linie = list(linie) + ["G4 P0"]
        for ln in linie:
            self.m.zapisz((ln + "\n").encode())
        wirtualny = all(hasattr(self.m, a) for a in ("stan", "plan", "rx", "aktywny"))
        sondowanie = any("G38" in ln for ln in linie)
        out, t, oks, idle, nastepny_raport = [], 0.0, 0, False, 0.0
        while t < t_max:
            self.m.krok(self.dt)
            t += self.dt
            nowe = self.m.czytaj_linie()
            out += nowe
            for s in nowe:                  # kolejność ma znaczenie: Idle liczy się tylko po ostatnim `ok`
                if s == "ok":
                    oks += 1
                elif s.startswith("<"):
                    # raport sprzed przyjęcia linii (albo Run po nim) nie oznacza końca ruchu
                    idle = s.startswith("<Idle") and oks >= len(linie)
            if any(s.startswith("ALARM:") or s.startswith("<Alarm") for s in nowe):
                break
            if any(s.startswith("error:") for s in nowe):
                raise BladPomiaru("BLAD_STEROWNIKA", f"{' '.join(s for s in nowe if s.startswith('error:'))} "
                                                     f"(linie: {', '.join(linie)})")
            if wirtualny:
                if self.m.stan == "Alarm":
                    break
                if self.m.stan == "Idle" and not self.m.plan and not self.m.rx and self.m.aktywny is None and out:
                    break
            else:
                if oks >= len(linie) and idle and (not sondowanie or any(s.startswith("[PRB:") for s in out)):
                    break
                if t >= nastepny_raport:
                    self.m.zapisz(b"?")
                    nastepny_raport = t + 0.1
        else:
            raise BladPomiaru("CZAS", f"brak zakończenia ruchu po {t_max:g} s (linie: {', '.join(linie)})")
        if any(s.startswith("ALARM:") for s in out):
            raise BladPomiaru("ALARM", " ".join(s for s in out if s.startswith("ALARM:")))
        return out

    @staticmethod
    def _pole_in(linie):
        for s in linie:
            if s.startswith("<") and "|In:" in s:
                return int(s.split("|In:")[1].split("|")[0].rstrip(">"))
        return None

    def _m66(self, nr: int) -> bool:
        """Wejście pomocnicze `nr` przez `M66 P<nr> L0`. Wynik tylko z pola `|In:` (#5399) w raporcie po tej linii:
        brak pola albo -1 → BladPomiaru (port nieskonfigurowany w firmware), nigdy domyślne False/True."""
        out = self._ruchy([f"M66 P{nr} L0"])
        wynik = self._pole_in(out)
        if wynik is None:                  # wirtualny sterownik nie jest odpytywany `?` w trakcie _ruchy
            self.m.zapisz(b"?")
            self.m.krok(self.dt)
            wynik = self._pole_in(self.m.czytaj_linie())
        if wynik is None:
            raise BladPomiaru("BRAK_M66", f"po `M66 P{nr} L0` raport stanu nie ma pola In (#5399)")
        if wynik < 0:
            raise BladPomiaru("BRAK_M66", f"`M66 P{nr} L0` zwróciło -1: wejście pomocnicze {nr} niedostępne")
        return wynik == 1

    def wejscia(self) -> Wejscia:
        self.m.zapisz(b"?")
        self.m.krok(self.dt)
        linie = self.m.czytaj_linie()
        czujnik_no, pomiar = self._m66(0), self._m66(1)
        status = next((s for s in linie if s.startswith("<")), None)
        if status is None:
            raise BladPomiaru("BRAK_STATUSU", "sterownik nie przysłał raportu stanu na zapytanie `?`")
        # grblHAL pomija segment Pn, gdy żadne wejście nie jest aktywne, a FS przy zatrzymanym wrzecionie
        pn = status.split("|Pn:")[1].split("|")[0].rstrip(">") if "|Pn:" in status else ""
        fs = status.split("|FS:")[1].split("|")[0].rstrip(">") if "|FS:" in status else ""
        obroty = float(fs.split(",")[1]) if "," in fs else 0.0
        return Wejscia(sonda="P" in pn, czujnik_no=czujnik_no, pomiar=pomiar, wrzeciono=obroty > 0)

    def jedz(self, x=None, y=None, z=None):
        osie = "".join(f" {a}{v:.4f}" for a, v in (("X", x), ("Y", y), ("Z", z)) if v is not None)
        self._ruchy(["G90", f"G53 G0{osie}"])

    def szukaj(self, z_cel, posuw):
        """G38.3: (trafił, Z maszyny). Brak przełączenia w zakresie → (False, Z końca)."""
        out = self._ruchy([f"G53 G38.3 Z{z_cel:.4f} F{posuw:g}"])
        prb = next(s for s in out if s.startswith("[PRB:"))
        liczby, flaga = prb[5:-1].rsplit(":", 1)
        z = float(liczby.split(",")[2])
        return flaga == "1", z
