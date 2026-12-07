"""Mapa wysokości na siatce prostokątnej (także niejednorodnej po zagęszczeniu).

Konwencje:
* XY punktów = miejsca na betonie (współrzędne robocze G54 końca frezu), czyli tam,
  gdzie stała stopka sondy – NIE pozycja wrzeciona w chwili pomiaru.
* `z_wyzw[j][i]` = Z narzędzia (G54) w chwili wyzwolenia sondy nad punktem (xs[i], ys[j]).
  To wartość surowa: zależy od sondy, nie od zamontowanego frezu.
* Wysokość powierzchni dla frezu: h(x, y) = z_wyzw(x, y) - oz, gdzie `oz` pochodzi
  z kalibracji narzędzia (toolcal). Dzięki temu po wymianie frezu mapy nie trzeba
  skanować ponownie – wystarczy nowa kalibracja.
"""
from __future__ import annotations

import bisect
import hashlib
import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .config import Konfiguracja

FORMAT = "alcnc-heightmap/1"


class BladMapy(Exception):
    """Mapa niekompletna lub niewiarygodna – nie wolno jej użyć."""


class PozaMapa(Exception):
    """Zapytanie o wysokość poza zmierzonym obszarem (brak ekstrapolacji)."""


@dataclass
class Mapa:
    xs: list[float]
    ys: list[float]
    z_wyzw: list[list[float | None]]          # [j][i]
    sonda_dx: float = 0.0
    sonda_dy: float = 0.0
    wco_g54: list[float] | None = None         # offset G54 w chwili pomiaru (z `$#`)
    zrodlo: str = "?"
    utworzono: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    powtorka: dict | None = None               # {"x","y","z1","z2"} – pierwszy punkt na końcu
    etykieta: str = ""
    potwierdzone: list = field(default_factory=list)   # [[i, j], ...] odstające potwierdzone ponownym pomiarem

    # ------------------------------------------------------------ budowa
    @classmethod
    def siatka(cls, x0, x1, nx, y0, y1, ny, **kw) -> "Mapa":
        if nx < 2 or ny < 2:
            raise ValueError("siatka wymaga co najmniej 2x2 punktów")
        xs = [x0 + (x1 - x0) * i / (nx - 1) for i in range(nx)]
        ys = [y0 + (y1 - y0) * j / (ny - 1) for j in range(ny)]
        return cls(xs=xs, ys=ys, z_wyzw=[[None] * nx for _ in range(ny)], **kw)

    @property
    def nx(self) -> int:
        return len(self.xs)

    @property
    def ny(self) -> int:
        return len(self.ys)

    def punkty(self):
        """Wszystkie punkty siatki w kolejności wężowej (serpentyna po wierszach Y)."""
        out = []
        for j, y in enumerate(self.ys):
            rng = range(self.nx) if j % 2 == 0 else range(self.nx - 1, -1, -1)
            for i in rng:
                out.append((i, j, self.xs[i], y))
        return out

    def brakujace(self):
        return [(i, j, x, y) for (i, j, x, y) in self.punkty() if self.z_wyzw[j][i] is None
                or (isinstance(self.z_wyzw[j][i], float) and math.isnan(self.z_wyzw[j][i]))]

    def granice(self):
        return self.xs[0], self.xs[-1], self.ys[0], self.ys[-1]

    def wartosci(self):
        return [v for row in self.z_wyzw for v in row if v is not None]

    # ------------------------------------------------------------ zapis / odczyt
    def do_slownika(self) -> dict:
        return {
            "format": FORMAT, "utworzono": self.utworzono, "zrodlo": self.zrodlo,
            "etykieta": self.etykieta,
            "sonda_dx": self.sonda_dx, "sonda_dy": self.sonda_dy, "wco_g54": self.wco_g54,
            "xs": self.xs, "ys": self.ys, "z_wyzw": self.z_wyzw, "powtorka": self.powtorka,
            "potwierdzone": self.potwierdzone, "skrot": self.skrot(),
        }

    def skrot(self) -> str:
        tresc = json.dumps({"xs": self.xs, "ys": self.ys, "z": self.z_wyzw,
                            "dx": self.sonda_dx, "dy": self.sonda_dy, "wco": self.wco_g54},
                           sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(tresc.encode()).hexdigest()[:16]

    def zapisz(self, sciezka) -> None:
        Path(sciezka).write_text(json.dumps(self.do_slownika(), indent=1), encoding="utf-8")

    @classmethod
    def wczytaj(cls, sciezka) -> "Mapa":
        d = json.loads(Path(sciezka).read_text(encoding="utf-8"))
        if d.get("format") != FORMAT:
            raise BladMapy(f"nieznany format mapy: {d.get('format')}")
        m = cls(xs=d["xs"], ys=d["ys"], z_wyzw=d["z_wyzw"], sonda_dx=d["sonda_dx"],
                sonda_dy=d["sonda_dy"], wco_g54=d.get("wco_g54"), zrodlo=d.get("zrodlo", "?"),
                utworzono=d.get("utworzono", ""), powtorka=d.get("powtorka"),
                etykieta=d.get("etykieta", ""), potwierdzone=d.get("potwierdzone", []))
        if "skrot" in d and d["skrot"] != m.skrot():
            raise BladMapy("suma kontrolna mapy nie zgadza się – plik zmieniony ręcznie?")
        return m

    # ------------------------------------------------------------ interpolacja
    def _komorka(self, os_, v):
        eps = 1e-6
        if v < os_[0] - eps or v > os_[-1] + eps:
            return None
        k = bisect.bisect_right(os_, v) - 1
        k = max(0, min(k, len(os_) - 2))
        t = (v - os_[k]) / (os_[k + 1] - os_[k])
        return k, min(max(t, 0.0), 1.0)

    def wewnatrz(self, x, y) -> bool:
        return self._komorka(self.xs, x) is not None and self._komorka(self.ys, y) is not None

    def z_interp(self, x: float, y: float) -> float:
        """Interpolacja dwuliniowa surowego z_wyzw. Poza mapą: wyjątek PozaMapa."""
        cx = self._komorka(self.xs, x)
        cy = self._komorka(self.ys, y)
        if cx is None or cy is None:
            raise PozaMapa(f"punkt ({x:.3f}, {y:.3f}) poza mapą "
                           f"X[{self.xs[0]:.1f}..{self.xs[-1]:.1f}] Y[{self.ys[0]:.1f}..{self.ys[-1]:.1f}]")
        i, tx = cx
        j, ty = cy
        z00 = self.z_wyzw[j][i]
        z10 = self.z_wyzw[j][i + 1]
        z01 = self.z_wyzw[j + 1][i]
        z11 = self.z_wyzw[j + 1][i + 1]
        if None in (z00, z10, z01, z11):
            raise BladMapy(f"brak pomiaru w komórce wokół ({x:.1f}, {y:.1f})")
        return ((1 - tx) * (1 - ty) * z00 + tx * (1 - ty) * z10
                + (1 - tx) * ty * z01 + tx * ty * z11)

    # ------------------------------------------------------------ walidacja
    def waliduj(self, cfg: Konfiguracja) -> list[str]:
        """Zwraca listę ostrzeżeń; rzuca BladMapy, jeśli mapy nie wolno użyć."""
        bledy, ostrz = [], []
        brak = self.brakujace()
        if brak:
            bledy.append("brak pomiaru w punktach: " + ", ".join(
                f"({x:.0f},{y:.0f})" for _, _, x, y in brak[:10]) + (" ..." if len(brak) > 10 else ""))
            raise BladMapy("; ".join(bledy))
        for v in self.wartosci():
            if not math.isfinite(v):
                raise BladMapy("mapa zawiera wartość nieskończoną/NaN")
        if self.powtorka is None:
            ostrz.append("brak powtórnego pomiaru pierwszego punktu – nie sprawdzono dryftu")
        else:
            dz = abs(self.powtorka["z2"] - self.powtorka["z1"])
            if dz > cfg.tol_powtarzalnosc:
                bledy.append(f"powtórka pierwszego punktu różni się o {dz:.3f} mm "
                             f"(> {cfg.tol_powtarzalnosc}) – rama się przesunęła albo sonda "
                             "nie jest powtarzalna; skan do powtórzenia")
        zs = self.wartosci()
        zakres = max(zs) - min(zs)
        if zakres > cfg.max_zakres:
            bledy.append(f"zakres wysokości {zakres:.2f} mm > {cfg.max_zakres} – wypoziomuj ramę "
                         "stopkami albo podziel zadanie")
        for j in range(self.ny):
            for i in range(self.nx):
                for di, dj in ((1, 0), (0, 1)):
                    i2, j2 = i + di, j + dj
                    if i2 >= self.nx or j2 >= self.ny:
                        continue
                    d = math.hypot(self.xs[i2] - self.xs[i], self.ys[j2] - self.ys[j])
                    nach = abs(self.z_wyzw[j2][i2] - self.z_wyzw[j][i]) / d
                    if nach > cfg.max_nachylenie:
                        bledy.append(f"nachylenie {100*nach:.1f} % między ({self.xs[i]:.0f},{self.ys[j]:.0f}) "
                                     f"a ({self.xs[i2]:.0f},{self.ys[j2]:.0f}) > {100*cfg.max_nachylenie:.0f} %")
        odst = self.punkty_odstajace(cfg.tol_odstajacy)
        potw = {(self.xs[i], self.ys[j]) for i, j in self.potwierdzone}
        for (x, y, r) in [o for o in odst if (o[0], o[1]) in potw]:
            ostrz.append(f"potwierdzona nierówność ({x:.0f},{y:.0f}) {r:+.2f} mm – zagęść siatkę wokół "
                         "(polecenie `zageszczenie`), inaczej interpolacja ją spłaszczy")
        for (x, y, r) in [o for o in odst if (o[0], o[1]) not in potw]:
            bledy.append(f"punkt odstający ({x:.0f},{y:.0f}): {r:+.2f} mm od płaszczyzny sąsiadów "
                         "– kamyk/pył pod sondą albo błąd pomiaru; oczyść i zmierz ponownie "
                         "lub zagęść siatkę, jeśli to rzeczywisty uskok")
        if bledy:
            raise BladMapy("\n".join(bledy))
        return ostrz

    def _reszta_plaszczyzny(self, i, j, wykluczone):
        pts = []
        for dj in (-1, 0, 1):
            for di in (-1, 0, 1):
                if di == 0 and dj == 0:
                    continue
                ii, jj = i + di, j + dj
                if 0 <= ii < self.nx and 0 <= jj < self.ny and (ii, jj) not in wykluczone:
                    pts.append((self.xs[ii], self.ys[jj], self.z_wyzw[jj][ii]))
        if len(pts) < 3:
            return 0.0
        # najmniejsze kwadraty z = a + b x + c y (3x3, bez numpy)
        n = len(pts)
        sx = sum(p[0] for p in pts); sy = sum(p[1] for p in pts); sz = sum(p[2] for p in pts)
        sxx = sum(p[0] ** 2 for p in pts); syy = sum(p[1] ** 2 for p in pts)
        sxy = sum(p[0] * p[1] for p in pts)
        sxz = sum(p[0] * p[2] for p in pts); syz = sum(p[1] * p[2] for p in pts)
        A = [[n, sx, sy], [sx, sxx, sxy], [sy, sxy, syy]]
        b = [sz, sxz, syz]
        try:
            a0, a1, a2 = _rozwiaz3(A, b)
        except ZeroDivisionError:
            return 0.0
        return self.z_wyzw[j][i] - (a0 + a1 * self.xs[i] + a2 * self.ys[j])

    def punkty_odstajace(self, tol):
        """Iteracyjnie: najgorszy punkt > tol jest oznaczany i wyłączany z dopasowań."""
        wykl: set[tuple[int, int]] = set()
        out = []
        while True:
            najg, gdzie = 0.0, None
            for j in range(self.ny):
                for i in range(self.nx):
                    if (i, j) in wykl:
                        continue
                    r = self._reszta_plaszczyzny(i, j, wykl)
                    if abs(r) > abs(najg):
                        najg, gdzie = r, (i, j)
            if gdzie is None or abs(najg) <= tol:
                return out
            wykl.add(gdzie)
            out.append((self.xs[gdzie[0]], self.ys[gdzie[1]], najg))

    def scal_ponowny_pomiar(self, pomiary, tol) -> dict:
        """Ponowny pomiar wybranych punktów: {(x, y): z}.

        Zgodny z poprzednim (|dz| <= tol) -> punkt potwierdzony (rzeczywisty kształt).
        Niezgodny -> stara wartość zastąpiona (najpewniej pył/kamyk przy 1. pomiarze).
        """
        raport = {"potwierdzone": [], "zastapione": []}
        for (x, y), z in pomiary.items():
            i = _indeks(self.xs, x)
            j = _indeks(self.ys, y)
            stara = self.z_wyzw[j][i]
            if stara is not None and abs(stara - z) <= tol:
                if [i, j] not in self.potwierdzone:
                    self.potwierdzone.append([i, j])
                raport["potwierdzone"].append((x, y, z - stara))
            else:
                self.z_wyzw[j][i] = z
                if [i, j] in self.potwierdzone:
                    self.potwierdzone.remove([i, j])
                raport["zastapione"].append((x, y, None if stara is None else z - stara))
        return raport

    # ------------------------------------------------------------ zagęszczanie
    def propozycja_zageszczenia(self, tol) -> tuple[list[float], list[float]]:
        """Linie X/Y do dodania tam, gdzie krzywizna sugeruje błąd interpolacji > tol.

        Parabola przez trzy węzły o odstępach h1, h2 ma drugą pochodną
        f'' = 2·(z0·h2 − z1·(h1 + h2) + z2·h1) / (h1·h2·(h1 + h2)), a błąd interpolacji liniowej w przedziale
        o szerokości h to h²·|f''|/8 (przy równym kroku |z0 − 2·z1 + z2|/8). Każdy z dwóch przedziałów przy węźle
        jest oceniany swoją szerokością – po zagęszczeniu siatka jest nierównomierna i zwykła druga różnica
        brałaby samo pochylenie posadzki za krzywiznę.
        """
        def linie(os_, z):
            nowe = set()
            for k in range(1, len(os_) - 1):
                h1, h2 = os_[k] - os_[k - 1], os_[k + 1] - os_[k]
                f2 = 2 * (z(k - 1) * h2 - z(k) * (h1 + h2) + z(k + 1) * h1) / (h1 * h2 * (h1 + h2))
                for a, h in ((k - 1, h1), (k, h2)):
                    if h * h * abs(f2) / 8 > tol:
                        nowe.add(round((os_[a] + os_[a + 1]) / 2, 3))
            return nowe

        nowe_x, nowe_y = set(), set()
        for j in range(self.ny):
            nowe_x |= linie(self.xs, lambda i, j=j: self.z_wyzw[j][i])
        for i in range(self.nx):
            nowe_y |= linie(self.ys, lambda j, i=i: self.z_wyzw[j][i])
        for i, j in self.potwierdzone:
            for k, os_, nowe in ((i, self.xs, nowe_x), (j, self.ys, nowe_y)):
                if k > 0:
                    nowe.add(round((os_[k - 1] + os_[k]) / 2, 3))
                if k < len(os_) - 1:
                    nowe.add(round((os_[k] + os_[k + 1]) / 2, 3))
        return sorted(nowe_x - set(self.xs)), sorted(nowe_y - set(self.ys))

    def zageszczona(self, nowe_x, nowe_y) -> "Mapa":
        """Nowa mapa z dodatkowymi liniami; stare pomiary zachowane, nowe = None."""
        xs = sorted(set(self.xs) | set(nowe_x))
        ys = sorted(set(self.ys) | set(nowe_y))
        stare = {(x, y): self.z_wyzw[j][i] for j, y in enumerate(self.ys) for i, x in enumerate(self.xs)}
        z = [[stare.get((x, y)) for x in xs] for y in ys]
        potw = [[xs.index(self.xs[i]), ys.index(self.ys[j])] for i, j in self.potwierdzone]
        return Mapa(xs=xs, ys=ys, z_wyzw=z, sonda_dx=self.sonda_dx, sonda_dy=self.sonda_dy,
                    wco_g54=self.wco_g54, zrodlo=self.zrodlo + "+zageszczenie",
                    powtorka=self.powtorka, etykieta=self.etykieta, potwierdzone=potw)


def _indeks(os_, v, eps=1e-3):
    for k, w in enumerate(os_):
        if abs(w - v) <= eps:
            return k
    raise BladMapy(f"współrzędna {v} nie leży na siatce")


def _rozwiaz3(A, b):
    M = [row[:] + [bb] for row, bb in zip(A, b)]
    for c in range(3):
        p = max(range(c, 3), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-12:
            raise ZeroDivisionError
        M[c], M[p] = M[p], M[c]
        for r in range(3):
            if r != c:
                f = M[r][c] / M[c][c]
                for k in range(c, 4):
                    M[r][k] -= f * M[c][k]
    return [M[r][3] / M[r][r] for r in range(3)]
