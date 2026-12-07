"""Wirtualny grblHAL + materiał + czujnik mocy frezarki – do testów nadzoru bez maszyny.

Model uproszczony (bez przyspieszeń): bufor RX z liczeniem znaków, kolejka planera, G0/G1/G38.2/G38.3/G38.5/$J,
M3/M5, G90/G91, G53 (jeden blok, współrzędne maszynowe), G4, G10 L2 P1 (offset G54, pole WCO w raporcie),
M66 P n L0 (odczyt wejścia pomocniczego jak w grblHAL: wynik w #5399 i jednorazowo w polu `|In:n` następnego
raportu stanu – źródło: grblHAL core, gcode.c i report.c), nadpisanie posuwu, wstrzymanie, reset,
krańcówki X/Y w Pn, sonda (krążek) w Pn. Sondowanie sprawdza stan początkowy wejścia jak grblHAL: G38.2 i G38.3
przy aktywnej sondzie oraz G38.5 przy nieaktywnej kończą się ALARM:4. G38.3 bez zmiany stanu kończy się
`[PRB:…:0]` bez alarmu.
Usterki do wstrzyknięcia (słownik `usterki`):
  alarm_linia: n           – ALARM:1 po wykonaniu linii n (np. krańcówka / E-stop),
  sonda_od_linii: n        – Pn:P aktywne od linii n (krążek w gnieździe, zwarcie sondy),
  frez_zlamany_od_linii: n – brak skrawania od linii n (moc = bieg jałowy),
  zgubione_kroki: (n, dx, dy, dz) – po linii n rzeczywista pozycja odjeżdża od MPos (silnik zgubił kroki),
  czujnik_off_od: t        – czujnik mocy przestaje odpowiadać od czasu t [s].
Pozycja rzeczywista = MPos + przesunięcie; krańcówki i sonda reagują na pozycję rzeczywistą.
"""
from __future__ import annotations

import math
import random
import re
from collections import deque

from .protokol import (RT_CYKL_START, RT_JOG_ANULUJ, RT_POSUW_100, RT_POSUW_MINUS_1, RT_POSUW_MINUS_10, RT_POSUW_PLUS_1,
                       RT_POSUW_PLUS_10, RT_RESET, RT_STATUS, RT_WSTRZYMAJ)

_RT = {RT_STATUS[0], RT_CYKL_START[0], RT_WSTRZYMAJ[0], RT_RESET[0], RT_POSUW_100[0], RT_POSUW_PLUS_10[0],
       RT_POSUW_MINUS_10[0], RT_POSUW_PLUS_1[0], RT_POSUW_MINUS_1[0], RT_JOG_ANULUJ[0]}
_SLOWO = re.compile(r"([A-Z])([-+]?\d*\.?\d+)")


class Material:
    """Deska: wierzch Z = 0, energia skrawania u(x, y) [J/mm³]; frez pełnym rowkiem (ae = d)."""

    def __init__(self, u=0.10, sek=None, d_narz=6.35):
        self.u0 = u
        self.sek = sek            # (x, y, r, u_sek) – sęk
        self.d = d_narz

    def u(self, x, y):
        if self.sek and math.hypot(x - self.sek[0], y - self.sek[1]) <= self.sek[2]:
            return self.sek[3]
        return self.u0


class WirtualnyGrbl:
    def __init__(self, material=None, usterki=None, rx=1024, bloki=16, szybki=3000.0,
                 krancowki=(-245.0, -315.0), krazek_z=-10.0, seed=0):
        self.material = material or Material()
        self.u = dict(usterki or {})
        self.rx_max, self.bloki_max, self.szybki = rx, bloki, szybki
        self.krancowki = krancowki
        self.krazek_z = krazek_z            # wierzch krążka (pozycja rzeczywista końca frezu)
        self.rng = random.Random(seed)
        self.reset_twardy()

    # ----------------------------------------------------------- stan
    def reset_twardy(self):
        self.mpos = [0.0, 0.0, 5.0]
        self.wco = [0.0, 0.0, 0.0]
        self.wco_zglaszane = False      # pole WCO w raporcie dopiero po pierwszym G10 (raporty bez zmian dla testów)
        self.przes = [0.0, 0.0, 0.0]
        self.rx = bytearray()
        self.plan = deque()
        self.aktywny = None
        self.wyjscie = []
        self.stan = "Idle"
        self.wstrzymany = False
        self.ov = 100
        self.g91 = False
        self.F = 0.0
        self.wrzeciono = False
        self.S = 0.0
        self.nr_linii = 0           # linie przyjęte
        self.wykonane = 0           # linie wykonane
        self.t = 0.0
        self.alarm = None
        self.czekaj = 0.0
        self.przepelnienie = False
        self.var5399 = -2           # grblHAL: -2 = M66 jeszcze nie wykonane (pole In nie jest raportowane)
        self.raport_m66 = False     # flaga Report_M66Result: pole In tylko w najbliższym raporcie

    def rzeczywista(self):
        return [m + p for m, p in zip(self.mpos, self.przes)]

    def pn(self):
        s = ""
        x, y, z = self.rzeczywista()
        if x <= self.krancowki[0]:
            s += "X"
        if y <= self.krancowki[1]:
            s += "Y"
        if self.sonda_aktywna():
            s += "P"
        return s

    def sonda_aktywna(self):
        """Stan wejścia sondy (litera P w Pn). Tu: frez na krążku albo usterka `sonda_od_linii`."""
        return self.rzeczywista()[2] <= self.krazek_z or self.wykonane >= self.u.get("sonda_od_linii", 10**9)

    def pin(self, nr: int) -> bool:
        """Wejście pomocnicze M66 P<nr> (czujnik długości: P0 = styk NO, P1 = przełącznik POMIAR). Tu: wyłączone."""
        return False

    # ----------------------------------------------------------- transport
    def zapisz(self, dane: bytes):
        for b in dane:
            if b in _RT:
                self._rt(bytes([b]))
            elif len(self.rx) < self.rx_max:
                self.rx.append(b)
            else:
                self.przepelnienie = True     # strumień nie liczy znaków poprawnie

    def czytaj_linie(self):
        w, self.wyjscie = self.wyjscie, []
        return w

    def _rt(self, b):
        if b == RT_STATUS:
            self.wyjscie.append(self.raport())
        elif b == RT_WSTRZYMAJ and self.stan in ("Run", "Jog"):
            self.wstrzymany, self.stan = True, "Hold"
        elif b == RT_CYKL_START and self.stan == "Hold":
            self.wstrzymany = False
            self.stan = "Run" if (self.aktywny or self.plan) else "Idle"
        elif b == RT_RESET:
            ruch = self.stan in ("Run", "Jog", "Hold") and self.aktywny is not None
            self.plan.clear()
            self.aktywny = None
            self.rx.clear()
            self.wstrzymany = False
            self.ov = 100
            self.wrzeciono = False
            if ruch:
                self._alarm(3)
            else:
                self.stan = "Idle" if self.alarm is None else "Alarm"
        elif b == RT_JOG_ANULUJ and self.aktywny and self.aktywny[0] == "jog":
            self.aktywny = None
            self.plan = deque(x for x in self.plan if x[0] != "jog")
            self.stan = "Idle"
        elif b == RT_POSUW_100:
            self.ov = 100
        elif b == RT_POSUW_PLUS_10:
            self.ov = min(200, self.ov + 10)
        elif b == RT_POSUW_MINUS_10:
            self.ov = max(10, self.ov - 10)
        elif b == RT_POSUW_PLUS_1:
            self.ov = min(200, self.ov + 1)
        elif b == RT_POSUW_MINUS_1:
            self.ov = max(10, self.ov - 1)

    def raport(self):
        x, y, z = self.mpos
        posuw = 0.0
        if self.aktywny and self.stan == "Run" and self.aktywny[0] in ("ruch", "sonda", "sonda_cicho", "sonda_od", "jog"):
            f = self.aktywny[2]
            posuw = (self.szybki if f is None else f) * (1 if f is None else self.ov / 100)
        bf = (self.bloki_max - len(self.plan), self.rx_max - len(self.rx))
        stan = self.stan + (f":{self.alarm}" if self.stan == "Alarm" and self.alarm else "")
        wco = "|WCO:{:.3f},{:.3f},{:.3f}".format(*self.wco) if self.wco_zglaszane else ""
        wej = ""
        if self.raport_m66 and self.var5399 > -2:   # report.c: |In:<#5399> raz, potem flaga kasowana
            wej = f"|In:{self.var5399}"
            self.raport_m66 = False
        return (f"<{stan}|MPos:{x:.3f},{y:.3f},{z:.3f}|Bf:{bf[0]},{bf[1]}|Ln:{self.wykonane}"
                f"|FS:{posuw:.0f},{self.S if self.wrzeciono else 0:.0f}|Pn:{self.pn()}{wco}|Ov:{self.ov},100,100{wej}>")

    def _alarm(self, kod):
        self.alarm = kod
        self.stan = "Alarm"
        self.plan.clear()
        self.aktywny = None
        self.wrzeciono = False
        self.wyjscie.append(f"ALARM:{kod}")

    # ----------------------------------------------------------- parser
    def _parsuj(self, linia):
        if self.alarm is not None:
            if linia == "$X":
                self.alarm = None
                self.stan = "Idle"
                return "ok"
            return "error:9"
        jog = linia.startswith("$J=")
        if jog:
            linia = linia[3:]
        elif linia.startswith("$"):
            return "ok"
        slowa = _SLOWO.findall(linia)
        g = [float(v) for k, v in slowa if k == "G"]
        m = [float(v) for k, v in slowa if k == "M"]
        osie = {k: float(v) for k, v in slowa if k in "XYZ"}
        slownik = dict(slowa)
        f_lok = float(slownik["F"]) if "F" in slownik else self.F
        if not jog:
            self.F = f_lok
        if "S" in slownik:
            self.S = float(slownik["S"])
        g91_lok = self.g91
        for x in g:
            if x in (90, 91):
                g91_lok = x == 91
                if not jog:
                    self.g91 = g91_lok
        nr = self.nr_linii
        for x in m:
            if x in (3, 4):
                self.plan.append(("wrzeciono", True, nr))
            if x in (5, 2, 30):
                self.plan.append(("wrzeciono", False, nr))
            if x == 66:
                p = int(float(slownik.get("P", "0")))
                if "L" not in slownik and "Q" not in slownik:
                    return "error:28"            # grblHAL: brak słowa L/Q → Status_GcodeValueWordMissing
                # L0 = odczyt natychmiast; odpowiedzi tekstowej nie ma, tylko #5399 i pole In w raporcie
                self.var5399 = 1 if self.pin(p) else 0
                self.raport_m66 = True
                return "ok"
        if 4 in g:
            p = dict(slowa).get("P")
            self.plan.append(("czekaj", float(p or 0), nr))
            return "ok"
        if 10 in g:
            if slownik.get("L") != "2" or slownik.get("P") != "1":
                return "error:20"
            self.plan.append(("wco", dict(osie), nr))
            self.plan.append(("koniec_linii", nr))
            return "ok"
        if osie:
            baza = self._cel_konca_planu()
            wco = self._wco_konca_planu()
            if 53 in g and not g91_lok:
                cel = [osie[a] if a in osie else baza[i] for i, a in enumerate("XYZ")]
            else:
                cel = [baza[i] + osie.get(a, 0.0) if g91_lok else (osie[a] + wco[i] if a in osie else baza[i])
                       for i, a in enumerate("XYZ")]
            if jog:
                self.plan.append(("jog", cel, f_lok, nr))
            elif 38.2 in g or 38.3 in g or 38.5 in g:
                if self.F <= 0:
                    return "error:22"
                rodzaj = "sonda" if 38.2 in g else ("sonda_cicho" if 38.3 in g else "sonda_od")
                self.plan.append((rodzaj, cel, self.F, nr))
            elif 0 in g:
                self.plan.append(("ruch", cel, None, nr))
            else:
                if self.F <= 0:
                    return "error:22"
                self.plan.append(("ruch", cel, self.F, nr))
        self.plan.append(("koniec_linii", nr))
        return "ok"

    def _cel_konca_planu(self):
        for b in reversed(self.plan):
            if b[0] in ("ruch", "sonda", "sonda_cicho", "sonda_od", "jog"):
                return list(b[1])
        if self.aktywny and self.aktywny[0] in ("ruch", "jog"):
            return list(self.aktywny[1])
        return list(self.mpos)

    def _wco_konca_planu(self):
        """Offset G54 obowiązujący dla nowej linii: G10 czekające w planie już się liczą."""
        wco = list(self.wco)
        for b in self.plan:
            if b[0] == "wco":
                wco = [b[1].get(a, wco[i]) for i, a in enumerate("XYZ")]
        return wco

    # ----------------------------------------------------------- czas
    def krok(self, dt):
        self.t += dt
        while b"\n" in self.rx and len(self.plan) < self.bloki_max:
            i = self.rx.index(b"\n")
            linia = self.rx[:i].decode().strip()
            del self.rx[:i + 1]
            self.nr_linii += 1
            self.wyjscie.append(self._parsuj(linia))
        if self.stan in ("Alarm", "Hold"):
            return
        zostalo = dt
        while zostalo > 1e-9:
            if self.aktywny is None:
                if not self.plan:
                    if self.stan in ("Run", "Jog"):
                        self.stan = "Idle"
                    return
                self.aktywny = self.plan.popleft()
                self.stan = "Jog" if self.aktywny[0] == "jog" else "Run"
                if self.aktywny[0] == "czekaj":
                    self.czekaj = self.aktywny[1]
                elif self.aktywny[0] in ("sonda", "sonda_cicho", "sonda_od") and \
                        self.sonda_aktywna() != (self.aktywny[0] == "sonda_od"):
                    self._alarm(4)             # sonda nie w stanie początkowym – ruch nie rusza
                    return
            b = self.aktywny
            if b[0] == "wrzeciono":
                self.wrzeciono = b[1]
                self.aktywny = None
            elif b[0] == "wco":
                self.wco = [b[1].get(a, self.wco[i]) for i, a in enumerate("XYZ")]
                self.wco_zglaszane = True
                self.aktywny = None
            elif b[0] == "koniec_linii":
                self.wykonane = b[1]
                self.aktywny = None
                self._usterki_po_linii()
                if self.stan == "Alarm":
                    return
            elif b[0] == "czekaj":
                t = min(zostalo, self.czekaj)
                self.czekaj -= t
                zostalo -= t
                if self.czekaj <= 1e-9:
                    self.aktywny = None
            else:
                zostalo = self._ruch(b, zostalo)

    def _ruch(self, b, dt):
        """Ruch liniowy bez przyspieszeń, w krokach ≤ 0,01 mm (sonda reaguje w trakcie). Zwraca niezużyty czas."""
        rodzaj, cel, f = b[0], b[1], b[2]
        v = (self.szybki if f is None else f * (1 if rodzaj == "jog" else self.ov / 100)) / 60.0
        d = [c - m for c, m in zip(cel, self.mpos)]
        L = math.sqrt(sum(x * x for x in d))
        s = min(L, v * dt)
        n = int(s / 0.01) + 1
        for i in range(n):
            if L > 0:
                self.mpos = [m + x / L * s / n for m, x in zip(self.mpos, d)]
            if rodzaj in ("sonda", "sonda_cicho", "sonda_od") and self.sonda_aktywna() == (rodzaj != "sonda_od"):
                self.wyjscie.append("[PRB:{:.3f},{:.3f},{:.3f}:1]".format(*self.mpos))
                self.aktywny = None
                return max(0.0, dt - (i + 1) * s / n / v)
        if s >= L - 1e-12:
            self.mpos = list(cel)
            self.aktywny = None
            if rodzaj == "sonda":
                self._alarm(5)
                return 0.0
            if rodzaj in ("sonda_od", "sonda_cicho"):   # G38.5 i G38.3: brak zmiany stanu to nie błąd
                self.wyjscie.append("[PRB:{:.3f},{:.3f},{:.3f}:0]".format(*self.mpos))
            return max(0.0, dt - L / v)
        return 0.0

    def uzbroj(self, usterki):
        """Dodaje usterki liczone od bieżącej linii (np. po pomiarach odniesienia przed zadaniem):
        „po linii n” znaczy wtedy n-tą linię zadania, nie n-tą linię od włączenia sterownika."""
        o = self.wykonane
        for k, v in usterki.items():
            if k in ("alarm_linia", "sonda_od_linii", "frez_zlamany_od_linii"):
                v = v + o
            elif k in ("zgubione_kroki", "poslizg_ramy"):
                v = (v[0] + o, *v[1:])
            self.u[k] = v

    def _usterki_po_linii(self):
        n = self.wykonane
        if n == self.u.get("alarm_linia"):
            self._alarm(1)
        zk = self.u.get("zgubione_kroki")
        if zk and n == zk[0]:
            self.przes = [p + d for p, d in zip(self.przes, zk[1:])]

    # ----------------------------------------------------------- czujnik mocy (osobne urządzenie, nie grblHAL)
    def moc_skrawania_mech(self):
        """Moc mechaniczna skrawania [W] w tej chwili (u · MRR)."""
        if not (self.wrzeciono and self.aktywny and self.aktywny[0] == "ruch" and self.stan == "Run"):
            return 0.0
        if self.wykonane + 1 >= self.u.get("frez_zlamany_od_linii", 10**9):
            return 0.0
        x, y, z = self.rzeczywista()
        ap = max(0.0, self.wco[2] - z)             # głębokość względem Z0 układu roboczego (posadzka)
        f = self.aktywny[2] or self.szybki
        vf = f * self.ov / 100 / 60.0
        return self.material.u(x, y) * self.material.d * ap * vf


class CzujnikMocy:
    """Moc elektryczna frezarki: P = P_jałowy + P_mech / η + szum; okres odczytu jak gniazdko z pomiarem / przekładnik."""

    def __init__(self, maszyna, p_jalowy=150.0, sprawnosc=0.6, szum=3.0, okres=0.1, seed=1):
        self.m, self.p0, self.eta, self.szum, self.okres = maszyna, p_jalowy, sprawnosc, szum, okres
        self.rng = random.Random(seed)
        self._t_ost = -1e9
        self._ost = None

    def odczyt(self, t):
        """Zwraca (t_pomiaru, W) albo None, gdy czujnik nie odpowiada."""
        if t >= self.m.u.get("czujnik_off_od", 1e18):
            return None
        if t - self._t_ost >= self.okres - 1e-9:
            p = (self.p0 if self.m.wrzeciono else 0.0) + self.m.moc_skrawania_mech() / self.eta
            self._ost = (t, p + self.rng.gauss(0, self.szum))
            self._t_ost = t
        return self._ost
