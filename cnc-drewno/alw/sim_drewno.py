"""Symulator dla drewna: dziedziczy symulator z wersji do betonu i dodaje G10 L20 P1
(makro krążka) oraz powierzchnie typowe dla płyt drewnianych. Bez fizyki skrawania."""
from __future__ import annotations

import math

from autolevel import sim as S
from autolevel.gcode import slowa


class SimDrewno(S.SimMaszyna):
    """sonda_* opisuje czujnik wpięty w gniazdo: krążek (dx = dy = 0, dz = −h) albo sondę wychylną.

    krazek=True: czujnik nie jest przymocowany do narzędzia (leży na materiale), więc kontrola
    „sonda wleczona po powierzchni” z symulatora betonu go nie dotyczy."""

    def __init__(self, *a, krazek: bool = False, **kw):
        super().__init__(*a, **kw)
        self.krazek = krazek

    def _jedz(self, cel, sondowanie=False):
        if self.krazek and not sondowanie and self.sonda_rozlozona:
            self.sonda_rozlozona = False
            try:
                return super()._jedz(cel, sondowanie)
            finally:
                self.sonda_rozlozona = True
        return super()._jedz(cel, sondowanie)

    def wykonaj(self, linie, stop_na_m0=False):
        for linia in linie:
            if self.zatrzymana:
                return
            ws = slowa(linia)
            gk = [round(v, 1) for l, v in ws if l == "G"]
            p = {l: v for l, v in ws if l in "LP"}
            if 10 in gk and p.get("L") == 20:
                if p.get("P") != 1:
                    raise NotImplementedError("sim: tylko G10 L20 P1")
                m = self.mpos()
                stary = list(self.wco)
                for k, o in enumerate("XYZ"):
                    for l, v in ws:
                        if l == o:
                            self.wco[k] = m[k] - v
                self.w = [m[k] - self.wco[k] for k in range(3)]
                # powierzchnia w symulatorze jest opisana w G54 – przesuń ją razem z układem
                d = [self.wco[k] - stary[k] for k in range(3)]
                if any(abs(v) > 0 for v in d):
                    f0 = self.pow.f
                    self.pow.f = lambda x, y, f0=f0, d=d: f0(x + d[0], y + d[1]) - d[2]
                    self.pow.zaklocenia = {(px - d[0], py - d[1]): v for (px, py), v in self.pow.zaklocenia.items()}
                self.log.append("ok")
                continue
            super().wykonaj([linia], stop_na_m0=stop_na_m0)


def plyta(z0=0.0, ax=0.0, ay=0.0, bow=0.0, x0=200.0, y0=300.0, dl=600.0):
    """Płyta: pochylenie + łukowe wygięcie wzdłuż Y (bow = strzałka na długości dl)."""
    def f(x, y):
        return z0 + ax * (x - x0) + ay * (y - y0) + bow * (1 - (2 * (y - y0) / dl) ** 2)
    return S.Powierzchnia(f, f"płyta: pochylenie {ax*100:.2f}%/{ay*100:.2f}%, wygięcie {bow} mm")


def garb(pw: S.Powierzchnia, x, y, sigma, h):
    """Lokalna nierówność (sęk, klej, wybrzuszenie) dodana do powierzchni."""
    f0 = pw.f
    pw.f = lambda a, b: f0(a, b) + h * math.exp(-((a - x) ** 2 + (b - y) ** 2) / (2 * sigma ** 2))
    pw.opis += f" + garb {h} mm σ{sigma:g} w ({x:g},{y:g})"
    return pw
