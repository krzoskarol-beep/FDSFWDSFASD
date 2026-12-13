"""Import mapy wysokości zapisanej przez ioSender (plik .map, XML).

Format (ioSender, HeightMap.Save): <heightmap MinX MinY MaxX MaxY SizeX SizeY ZOffset>
z elementami <point X="i" Y="j">z</point>; X/Y to indeksy siatki, Min/Max to
pozycje punktów pomiaru (przy ustawionym ProbeOffsetX/Y – pozycje stopki sondy).

Po imporcie mapa przechodzi tę samą walidację co z logu. Stały offset Z mapy nie ma
znaczenia przy kalibracji narzędzia metodą „z mapy” (toolcal), bo się znosi.
Brak powtórki pierwszego punktu i brak G54 z chwili skanu -> ostrzeżenia.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET

from .heightmap import BladMapy, Mapa


def wczytaj_map(sciezka, sonda_dx: float, sonda_dy: float, wco=None) -> Mapa:
    root = ET.parse(sciezka).getroot()
    if root.tag != "heightmap":
        raise BladMapy("to nie jest mapa ioSender (<heightmap>)")
    x0, y0 = float(root.get("MinX")), float(root.get("MinY"))
    x1, y1 = float(root.get("MaxX")), float(root.get("MaxY"))
    nx, ny = int(root.get("SizeX")), int(root.get("SizeY"))
    zoff = float(root.get("ZOffset", "0"))
    m = Mapa.siatka(x0, x1, nx, y0, y1, ny, sonda_dx=sonda_dx, sonda_dy=sonda_dy,
                    wco_g54=list(wco) if wco else None, zrodlo="ioSender .map")
    for p in root.iter("point"):
        i, j = int(p.get("X")), int(p.get("Y"))
        if not (0 <= i < nx and 0 <= j < ny):
            raise BladMapy(f"punkt ioSender poza siatką: {i},{j}")
        m.z_wyzw[j][i] = float(p.text) + zoff
    return m
