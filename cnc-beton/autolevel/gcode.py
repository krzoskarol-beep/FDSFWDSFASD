"""Minimalny parser G-code (podzbiór grbl/grblHAL używany przez CAM do grawerowania)."""
from __future__ import annotations

import math
import re

_KOMENTARZ = re.compile(r"\([^)]*\)|;.*$")
_SLOWO = re.compile(r"([A-Za-z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")


class BladGcode(Exception):
    pass


def komentarze(linia: str) -> list[str]:
    return [m.group(0) for m in _KOMENTARZ.finditer(linia)]


def slowa(linia: str) -> list[tuple[str, float]]:
    """Lista (litera, wartość) bez komentarzy. Rzuca błąd na nieczytelną treść."""
    czysta = _KOMENTARZ.sub(" ", linia).strip()
    if not czysta:
        return []
    if czysta.startswith(("$", "%")):
        raise BladGcode(f"polecenie systemowe w pliku zadania: {czysta!r}")
    wynik = []
    pozycja = 0
    for m in _SLOWO.finditer(czysta):
        if czysta[pozycja:m.start()].strip():
            raise BladGcode(f"nieczytelny fragment {czysta[pozycja:m.start()]!r} w linii {linia!r}")
        wynik.append((m.group(1).upper(), float(m.group(2))))
        pozycja = m.end()
    if czysta[pozycja:].strip():
        raise BladGcode(f"nieczytelny fragment {czysta[pozycja:]!r} w linii {linia!r}")
    return wynik


def fmt(v: float) -> str:
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _geometria_luku(x0, y0, x1, y1, i, j, r, cw):
    if r is not None:
        dx, dy = x1 - x0, y1 - y0
        d = math.hypot(dx, dy)
        if d < 1e-9:
            raise BladGcode("łuk R z punktem końcowym równym startowi")
        if abs(r) < d / 2 - 1e-6:
            raise BladGcode("promień R za mały dla cięciwy")
        h = math.sqrt(max(r * r - d * d / 4, 0.0))
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        # wybór środka: G2 z R>0 -> łuk < 180 st. w prawo
        znak = -1.0 if cw else 1.0
        if r < 0:
            znak = -znak
        cx = mx - znak * h * dy / d
        cy = my + znak * h * dx / d
    else:
        cx, cy = x0 + (i or 0.0), y0 + (j or 0.0)
    r0 = math.hypot(x0 - cx, y0 - cy)
    r1 = math.hypot(x1 - cx, y1 - cy)
    if r0 < 1e-9:
        raise BladGcode("łuk o zerowym promieniu")
    if abs(r0 - r1) > max(0.005, 1e-3 * r0):
        raise BladGcode(f"niespójny łuk: promień startu {r0:.4f} != końca {r1:.4f}")
    a0 = math.atan2(y0 - cy, x0 - cx)
    a1 = math.atan2(y1 - cy, x1 - cx)
    if cw:
        da = a0 - a1
        if da <= 1e-12:
            da += 2 * math.pi
        da = -da
    else:
        da = a1 - a0
        if da <= 1e-12:
            da += 2 * math.pi
    return cx, cy, r0, a0, da


def ekstrema_luku_xy(x0, y0, x1, y1, i=None, j=None, r=None, cw=True):
    """Końce i osiągnięte ekstrema XY łuku, bez przybliżania go odcinkami."""
    cx, cy, promien, a0, da = _geometria_luku(x0, y0, x1, y1, i, j, r, cw)
    punkty = [(x0, y0), (x1, y1)]
    for k, (dx, dy) in enumerate(((1, 0), (0, 1), (-1, 0), (0, -1))):
        kat = k * math.pi / 2
        droga = ((a0 - kat) if cw else (kat - a0)) % math.tau
        if droga <= abs(da) + 1e-12:
            punkty.append((cx + promien * dx, cy + promien * dy))
    return punkty


def punkty_luku(x0, y0, x1, y1, i=None, j=None, r=None, cw=True, tol=0.01):
    """Punkty (x, y, udział drogi) łuku XY, bez startu, z końcem."""
    cx, cy, r0, a0, da = _geometria_luku(x0, y0, x1, y1, i, j, r, cw)
    krok = 2 * math.acos(max(-1.0, 1 - tol / r0)) if tol < r0 else math.pi / 4
    n = max(2, int(math.ceil(abs(da) / krok)))
    pts = []
    for k in range(1, n + 1):
        t = k / n
        a = a0 + da * t
        pts.append((cx + r0 * math.cos(a), cy + r0 * math.sin(a), t))
    pts[-1] = (x1, y1, 1.0)
    return pts
