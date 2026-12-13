"""Test lokalnej nierówności między węzłami mapy.

Problem (wersja do betonu, docs/07 PR #17): garb między węzłami siatki 100 mm nie był
widoczny – mapa przechodziła walidację, a błąd głębokości wynosił 0,515 mm. Walidacja
patrzy tylko na węzły, a interpolacja dwuliniowa zakłada, że między nimi jest płasko.

Test: zmierz dodatkowo środki komórek (i opcjonalnie środki krawędzi), porównaj z
interpolacją z mapy. Reszta > tol -> komórka niewiarygodna -> zagęszczenie przez dodanie
linii siatki DOKŁADNIE przez punkt testowy (jego pomiar staje się węzłem, nie trzeba go
mierzyć ponownie) -> pomiar brakujących węzłów -> test powtórzony na nowych komórkach.
"""
from __future__ import annotations

from dataclasses import dataclass

from autolevel.heightmap import Mapa

TRYBY = ("srodki", "srodki+krawedzie")


@dataclass
class PunktTestowy:
    x: float
    y: float
    rodzaj: str          # "srodek" | "krawedz"


def punkty_testowe(mapa: Mapa, tryb: str = "srodki+krawedzie", obszar=None) -> list[PunktTestowy]:
    """Punkty testowe; obszar=(x0,x1,y0,y1) ogranicza test do komórek, które go przecinają."""
    if tryb not in TRYBY:
        raise ValueError(f"tryb {tryb} – dozwolone {TRYBY}")
    xs, ys = mapa.xs, mapa.ys

    def w_obszarze(xa, xb, ya, yb):
        if obszar is None:
            return True
        x0, x1, y0, y1 = obszar
        return xb >= x0 and xa <= x1 and yb >= y0 and ya <= y1

    pts = []
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            if w_obszarze(xs[i], xs[i + 1], ys[j], ys[j + 1]):
                pts.append(PunktTestowy((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2, "srodek"))
    if tryb == "srodki+krawedzie":
        for j in range(len(ys)):
            for i in range(len(xs) - 1):
                if w_obszarze(xs[i], xs[i + 1], ys[j], ys[j]):
                    pts.append(PunktTestowy((xs[i] + xs[i + 1]) / 2, ys[j], "krawedz"))
        for j in range(len(ys) - 1):
            for i in range(len(xs)):
                if w_obszarze(xs[i], xs[i], ys[j], ys[j + 1]):
                    pts.append(PunktTestowy(xs[i], (ys[j] + ys[j + 1]) / 2, "krawedz"))
    return pts


def ocen(mapa: Mapa, punkty, z_zmierzone, tol: float) -> dict:
    """Reszty pomiar − interpolacja; 'zle' = punkty z |reszta| > tol."""
    reszty = []
    for p, z in zip(punkty, z_zmierzone):
        reszty.append({"x": p.x, "y": p.y, "rodzaj": p.rodzaj, "z": z,
                       "interp": mapa.z_interp(p.x, p.y), "reszta": z - mapa.z_interp(p.x, p.y)})
    zle = [r for r in reszty if abs(r["reszta"]) > tol]
    return {"format": "alcnc-miedzywezly/1", "tol": tol, "n": len(reszty),
            "max_abs": max((abs(r["reszta"]) for r in reszty), default=0.0),
            "ok": not zle, "zle": zle, "reszty": reszty, "mapa": mapa.skrot()}


def zageszczenie(mapa: Mapa, wynik: dict) -> tuple[Mapa, int]:
    """Nowa mapa z liniami przez złe punkty testowe; ich pomiary wpisane jako węzły.

    Zwraca (mapa, liczba_brakujących_węzłów_do_zmierzenia)."""
    nowe_x = {round(r["x"], 3) for r in wynik["zle"]} - {round(x, 3) for x in mapa.xs}
    nowe_y = {round(r["y"], 3) for r in wynik["zle"]} - {round(y, 3) for y in mapa.ys}
    m2 = mapa.zageszczona(sorted(nowe_x), sorted(nowe_y))
    wpisz_pomiary(m2, [(r["x"], r["y"], r["z"]) for r in wynik["reszty"]])
    # złe punkty zmierzone dwukrotnie (przebieg: potwierdzenie) = rzeczywista nierówność,
    # nie pył – walidacja mapy ma je traktować jak potwierdzone, a nie odrzucać jako odstające
    for r in wynik["zle"]:
        i = min(range(m2.nx), key=lambda k: abs(m2.xs[k] - r["x"]))
        j = min(range(m2.ny), key=lambda k: abs(m2.ys[k] - r["y"]))
        if [i, j] not in m2.potwierdzone:
            m2.potwierdzone.append([i, j])
    return m2, len(m2.brakujace())


def potwierdz(mapa: Mapa, wynik: dict, z_powtorne, tol: float, tol_powt: float) -> dict:
    """Ponowny pomiar złych punktów: zgodny (≤ tol_powt) = rzeczywista nierówność; niezgodny =
    zakłócenie (wiór, pył) – przyjmij nowy pomiar i oceń go jeszcze raz."""
    zle, zaklocenia = [], []
    for r, z2 in zip(wynik["zle"], z_powtorne):
        if abs(z2 - r["z"]) <= tol_powt:
            zle.append(r)
            continue
        r.update(z=z2, reszta=z2 - r["interp"])
        (zle if abs(r["reszta"]) > tol else zaklocenia).append(r)
    wynik = dict(wynik, zle=zle, zaklocenia=zaklocenia, ok=not zle)
    return wynik


def wpisz_pomiary(mapa: Mapa, pomiary, eps: float = 1e-3) -> int:
    """Wpisuje pomiary (x, y, z) leżące na węzłach mapy; zwraca liczbę wpisanych."""
    n = 0
    for (x, y, z) in pomiary:
        i = next((k for k, v in enumerate(mapa.xs) if abs(v - x) <= eps), None)
        j = next((k for k, v in enumerate(mapa.ys) if abs(v - y) <= eps), None)
        if i is not None and j is not None and mapa.z_wyzw[j][i] is None:
            mapa.z_wyzw[j][i] = z
            n += 1
    return n


def przebieg(mapa: Mapa, sonduj, tol: float, tryb: str = "srodki+krawedzie", obszar=None,
             max_rund: int = 4, tol_powt: float = 0.03) -> tuple[Mapa, list]:
    """Pełna pętla: test -> zagęszczenie -> pomiar brakujących -> test nowych komórek.

    `sonduj(lista (x, y)) -> lista z` – symulator albo program+log z maszyny."""
    historia = []
    for runda in range(1, max_rund + 1):
        pts = punkty_testowe(mapa, tryb, obszar)
        zs = sonduj([(p.x, p.y) for p in pts])
        w = ocen(mapa, pts, zs, tol)
        if w["zle"]:
            w = potwierdz(mapa, w, sonduj([(r["x"], r["y"]) for r in w["zle"]]), tol, tol_powt)
        historia.append({"runda": runda, "punkty": w["n"], "zle": len(w["zle"]), "max_abs": w["max_abs"],
                         "wezly": mapa.nx * mapa.ny})
        if w["ok"]:
            return mapa, historia
        mapa, brak = zageszczenie(mapa, w)
        if brak:
            b = mapa.brakujace()
            zb = sonduj([(x, y) for (_, _, x, y) in b])
            for (i, j, _, _), z in zip(b, zb):
                mapa.z_wyzw[j][i] = z
        # następna runda tylko tam, gdzie były złe punkty
        xs = [r["x"] for r in w["zle"]]
        ys = [r["y"] for r in w["zle"]]
        d = max(mapa.xs[1] - mapa.xs[0], mapa.ys[1] - mapa.ys[0])
        obszar = (min(xs) - d, max(xs) + d, min(ys) - d, max(ys) + d)
    historia.append({"runda": "koniec", "uwaga": f"po {max_rund} rundach nadal reszty > tol"})
    return mapa, historia
