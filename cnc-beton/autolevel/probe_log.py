"""Odczyt wyników sondowania z logu konsoli grblHAL.

grblHAL po każdym G38.x wysyła `[PRB:x,y,z:s]` (pozycja MASZYNOWA, s=1 kontakt, 0 brak).
Program z probe_program daje 2 raporty na punkt (szybki, wolny) – używamy wolnego.
Offset G54 bierzemy z odpowiedzi na `$#` (`[G54:x,y,z]`), którą operator wysyła przed
startem programu. `$#` sam też zawiera linię `[PRB:...]` (ostatni pomiar) – po
`[TLO:...]` – ignorujemy ją.
"""
from __future__ import annotations

import re

from .config import Konfiguracja
from .heightmap import BladMapy, Mapa

_PRB = re.compile(r"\[PRB:([-\d.]+),([-\d.]+),([-\d.]+)(?:,[-\d.]+)*:(\d)\]")
_G54 = re.compile(r"\[G54:([-\d.]+),([-\d.]+),([-\d.]+)")
_G92 = re.compile(r"\[G92:([-\d.]+),([-\d.]+),([-\d.]+)")
_TLO = re.compile(r"\[TLO:([-\d.]+)")


class BladLogu(BladMapy):
    pass


def parsuj(tekst: str) -> dict:
    """Zwraca {'prb': [(x,y,z,ok)], 'wco': (x,y,z)|None, 'alarmy': [...], 'bledy': [...]}."""
    prb, alarmy, bledy = [], [], []
    wco = None
    po_tlo = False
    for linia in tekst.splitlines():
        s = linia.strip()
        if m := _G54.search(s):
            wco = tuple(float(v) for v in m.groups())
        if m := _G92.search(s):
            if any(abs(float(v)) > 1e-6 for v in m.groups()):
                bledy.append(f"aktywne G92 {m.groups()} – program sondy robi G92.1, ale log pokazuje G92≠0")
        if _TLO.search(s):
            if abs(float(_TLO.search(s).group(1))) > 1e-6:
                bledy.append("aktywny offset długości narzędzia (TLO≠0) w chwili $#")
            po_tlo = True
            continue
        if m := _PRB.search(s):
            if po_tlo:          # PRB z raportu $#, nie z programu
                po_tlo = False
                continue
            x, y, z, ok = m.groups()
            prb.append((float(x), float(y), float(z), ok == "1"))
        else:
            po_tlo = False
        if s.upper().startswith("ALARM"):
            alarmy.append(s)
        elif s.lower().startswith("error"):
            bledy.append(s)
    return {"prb": prb, "wco": wco, "alarmy": alarmy, "bledy": bledy}


def punkty_z_logu(tekst: str, punkty, cfg: Konfiguracja, wco=None):
    """Dopasowanie raportów PRB do oczekiwanych punktów. Zwraca listę z_wyzw (G54), wco.

    Każdy problem (alarm, brak kontaktu, zła liczba raportów, XY nie ten punkt)
    przerywa – mapa z dziurą lub przesunięciem nie może trafić do korekty.
    """
    d = parsuj(tekst)
    if d["alarmy"]:
        raise BladLogu("w logu jest ALARM – sondowanie przerwane: " + "; ".join(d["alarmy"][:3]))
    if d["bledy"]:
        raise BladLogu("błędy w logu: " + "; ".join(d["bledy"][:3]))
    wco = wco if wco is not None else d["wco"]
    if wco is None:
        raise BladLogu("brak offsetu G54 – wyślij `$#` przed programem albo podaj --wco X,Y,Z")
    prb = d["prb"]
    if len(prb) != 2 * len(punkty):
        raise BladLogu(f"oczekiwano {2 * len(punkty)} raportów PRB (2 na punkt), jest {len(prb)} "
                       "– program przerwany albo log niepełny")
    wyniki = []
    for k, (x, y) in enumerate(punkty):
        for nr in (2 * k, 2 * k + 1):
            px, py, pz, ok = prb[nr]
            if not ok:
                raise BladLogu(f"brak kontaktu sondy w punkcie ({x:.1f},{y:.1f}) – raport {nr + 1}")
            wx = px - wco[0] + cfg.sonda_dx
            wy = py - wco[1] + cfg.sonda_dy
            if abs(wx - x) > cfg.tol_pozycja_prb or abs(wy - y) > cfg.tol_pozycja_prb:
                raise BladLogu(f"raport {nr + 1}: sonda w ({wx:.3f},{wy:.3f}), oczekiwano ({x:.3f},{y:.3f}) "
                               "– log nie pasuje do programu albo zły offset sondy/G54")
        z_szybki = prb[2 * k][2] - wco[2]
        z_wolny = prb[2 * k + 1][2] - wco[2]
        if abs(z_szybki - z_wolny) > 0.3:
            raise BladLogu(f"punkt ({x:.1f},{y:.1f}): pomiar szybki i wolny różnią się o "
                           f"{abs(z_szybki - z_wolny):.3f} mm – sonda się ugina/ślizga")
        wyniki.append(z_wolny)
    return wyniki, list(wco)


def mapa_z_logu(tekst: str, mapa: Mapa, cfg: Konfiguracja, wco=None, zrodlo="log grblHAL") -> Mapa:
    """Wypełnia pustą mapę (z `siatka`) wynikami programu z program_sondy (z powtórką)."""
    pkt = [(x, y) for (_, _, x, y) in mapa.punkty()]
    zs, wco = punkty_z_logu(tekst, pkt + [pkt[0]], cfg, wco)
    for (i, j, _, _), z in zip(mapa.punkty(), zs):
        mapa.z_wyzw[j][i] = z
    mapa.powtorka = {"x": pkt[0][0], "y": pkt[0][1], "z1": zs[0], "z2": zs[-1]}
    mapa.wco_g54 = wco
    mapa.sonda_dx, mapa.sonda_dy = cfg.sonda_dx, cfg.sonda_dy
    mapa.zrodlo = zrodlo
    return mapa
