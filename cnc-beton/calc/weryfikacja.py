"""Niezależna weryfikacja docs/02 (beton) -> docs/09_weryfikacja.md (python calc/weryfikacja.py).

docs/02 sprawdza składniki osobno (belka, napęd, szyny, oś Z). Tu:
1. PEŁNY łańcuch podatności od końca frezu do posadzki w X, Y, Z (szeregowo, wszystkie elementy),
2. model 3D brył sztywnych (wózek X + brama, każde kółko i nakrętka osobno) – druga metoda dla wzorów,
3. MES belki i szyn zamiast wzorów zamkniętych,
4. spójność sił (wariant B vs energia skrawania), siła utknięcia silników vs poślizg ramy,
5. Monte Carlo po niepewnych sztywnościach, sile skrawania i μ zapylonej posadzki,
6. ulepszenia policzone na tym samym łańcuchu.
Nic tu nie jest pomiarem.
"""
from __future__ import annotations

import contextlib
import functools
import math
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "calc"))
import mechanika as M  # noqa: E402
import parametry as P  # noqa: E402
import geometria as GE  # noqa: E402  (jedno źródło wymiarów z CAD)

OUT = ROOT / "docs" / "09_weryfikacja.md"
G = 9.81

# ------------------------------------------------------------------ geometria – z geometria.py (to samo źródło co CAD)
BELKA_ZC = P.RAMIE_H
Y_TOR = GE.TOR_YC                                   # oś toru X na przednim czole rury
Y_FREZ = -GE.FREZ_Y_OD_BELKI                        # oś frezu przed osią belki (−127,65)
Y_NAKR_X = GE.SRUBA_X_DY                            # śruba X za rurą
RAIL_X = GE.RAIL_X
Z_KOLO_Y = (GE.Z_KOLO_DOL, GE.Z_KOLO_GORA)
X_SRUBA_Y = GE.SRUBA_Y_X
X_POLE = P.POLE_X / 2

# ------------------------------------------------------------------ założenia spoza parametry.py (jak w cnc-drewno)
ZAL = {
    "K_KOLKO_OSIOWO": 1000.0,   # N/mm, kółko V osiowo w rowku (500..2000)
    "K_FREZARKA_BOK": 2000.0,   # N/mm, łożyska frezarki + tulejka + uchwyt, bocznie na końcu narzędzia
    "K_FREZARKA_OS": 3000.0,    # = k_uchwyt w docs/02 rozdz. 4
    "K_STOL_Z_BOK": 1500.0,
    "K_STOL_Z_OS": 50e3,        # = k_z_os w docs/02 rozdz. 4
    "K_LOZYSKO_KP08": 2000.0,
    "K_STEP_KAT": 50.0,         # k_θ = 50·T_trzym·I/Inom [N·m/rad]
    "G_GUMA": 0.7,              # MPa, gumowa podstawa stopki (0,4..1,0)
    "STOPKA_D": 40.0,           # mm, średnica gumy stopki R5 [oszac.]
    "STOPKA_T": 3.0,            # mm, grubość gumy [oszac.]
    "NARZ_D": 6.0, "NARZ_WYSIEG": 20.0, "E_NARZ": 200e3,   # frez diamentowy na trzpieniu stalowym fi 6
    "TARCIE_X": 3.0, "TARCIE_Y": 6.0,                     # N (docs/02: 5 N na oś)
}


@dataclass(frozen=True)
class Konstrukcja:
    nazwa: str = "baza po rewizji K1: tor X 2080 + 2 stopki środkowe (parametry.py)"
    tor: str = P.TOR_X_PROFIL
    stopki_srodkowe: bool = P.STOPKI_SRODKOWE
    prad_x: float = 0.60          # $140 1200 mA / 2,0 A (docs/04)
    prad_y: float = 0.175         # $141 350 mA (docs/04, po poprawce reguły poślizgu; było 470 mA)
    prad_z: float = 0.60
    luz_kp08: tuple = (0.00, 0.02)
    luz_sprzegla: tuple = (0.00, 0.01)   # N7 = jednoczęściowe sprzęgło nacinane spiralnie (opis produktu)
    luz_nakretki: tuple = (0.02, 0.05)


REK = Konstrukcja()
PRZED_K1 = Konstrukcja(nazwa="7db979a – przed rewizją K1 (tor 2040, bez stopek środkowych)", tor="2040",
                       stopki_srodkowe=False)


# ------------------------------------------------------------------ łańcuch
def szereg(ks):
    return 1.0 / sum(1.0 / k for k in ks)


def k_silnika(prad):
    return ZAL["K_STEP_KAT"] * P.SILNIK_T_TRZYM * prad * (2 * math.pi / (P.SRUBA_SKOK_XY * 1e-3)) ** 2 / 1000.0


def elementy_napedu(os_, kon):
    # rozpiętość między osiami łożysk z geometria.py (do rewizji K1 było tu 760/720 – CAD ma 890/700,65)
    L = GE.ROZPIETOSC_SRUBY_Y if os_ == "Y" else GE.ROZPIETOSC_SRUBY_X
    A = math.pi * P.SRUBA_D_RDZEN**2 / 4
    prad = kon.prad_y if os_ == "Y" else kon.prad_x
    return [("rdzeń śruby Tr8", P.E_STAL * A / L), ("nakrętka antyluzowa POM", P.K_NAKRETKA_POM),
            ("łożysko KP08 [oszac.]", ZAL["K_LOZYSKO_KP08"]), (f"silnik, prąd {f(100 * prad, 1)} %", k_silnika(prad))]


def k_napedu(os_, kon=REK):
    return (2 if os_ == "Y" else 1) * szereg([k for _, k in elementy_napedu(os_, kon)])


def _wplyw(L, EI, x, a):
    if x > a:
        x, a = L - x, L - a
    b = L - a
    return b * x * (L**2 - b**2 - x**2) / (6 * EI * L)


def ugiecie_szyny(L, EI, k_s, n=181):
    """Maks. ugięcie pod siłą 1 N, belka swobodnie podparta + sprężysta podpora w środku (k_s=0: bez)."""
    m = L / 2
    dmax = 0.0
    for i in range(1, n):
        a = L * i / n
        d = _wplyw(L, EI, a, a)
        if k_s > 0:
            R = _wplyw(L, EI, m, a) / (_wplyw(L, EI, m, m) + 1 / k_s)
            d -= R * _wplyw(L, EI, a, m)
        dmax = max(dmax, d)
    return dmax


def k_stopki_scinanie():
    A = math.pi * ZAL["STOPKA_D"] ** 2 / 4
    k_guma = ZAL["G_GUMA"] * A / ZAL["STOPKA_T"]
    k_trzpien = 3 * P.E_STAL * (math.pi * 8.2**4 / 64) / P.H_STOPA**3
    return szereg([k_guma, k_trzpien])


def k_stopki_scisk():
    A = math.pi * ZAL["STOPKA_D"] ** 2 / 4
    S = (ZAL["STOPKA_D"] / 2) / (2 * ZAL["STOPKA_T"])
    return 3 * ZAL["G_GUMA"] * (1 + 2 * S**2) * A / ZAL["STOPKA_T"]


def lancuch(os_, kon=REK):
    h, e = P.RAMIE_H, abs(Y_FREZ)
    K, Kax = P.K_KOLKO_POM, ZAL["K_KOLKO_OSIOWO"]
    s = (80.0 if kon.tor == "2080" else 40.0) + 2 * P.KOLO_OS_OD_SCIANKI
    L = P.BELKA_L
    I_rp = M.i_rury(P.RURA_B, P.RURA_H, P.RURA_T)
    I_rb = M.i_rury(P.RURA_H, P.RURA_B, P.RURA_T)
    J_tor = (2.2 if kon.tor == "2080" else 1.0) * P.P2040_J
    I_tor_bok = P.P2080_I_SLABA if kon.tor == "2080" else P.P2040_I_SLABA
    I_tor_pion = (5.0 if kon.tor == "2080" else 1.0) * P.P2040_I_MOCNA
    GJ = P.G_STAL * M.j_rury_cienkosciennej(P.RURA_B, P.RURA_H, P.RURA_T) + P.G_AL * J_tor
    n_st = 6 if kon.stopki_srodkowe else 4
    Ls = P.PRZESTRZEN_PODPOR_Y
    I_n = math.pi * ZAL["NARZ_D"] ** 4 / 64
    el = []
    if os_ in "XY":
        el.append((f"narzędzie fi {ZAL['NARZ_D']:g}, wysięg {ZAL['NARZ_WYSIEG']:g}",
                   3 * ZAL["E_NARZ"] * I_n / ZAL["NARZ_WYSIEG"] ** 3))
        el.append(("frezarka + uchwyt bocznie [oszac.]", ZAL["K_FREZARKA_BOK"]))
        el.append(("stół Z bocznie [oszac.]", ZAL["K_STOL_Z_BOK"]))
    if os_ == "X":
        b = P.BAZA_KOL_X
        el.append((f"wózek X – pochylenie (baza {b:g}, ramię {h:.0f})", b**2 * K / h**2))
        ry = e + Y_NAKR_X
        el.append((f"wózek X – obrót wokół pionu (ramię frez–nakrętka {ry:.0f})", b**2 * Kax / ry**2))
        el.append(("napęd X", k_napedu("X", kon)))
        el.append(("kółka wózków Y osiowo (8)", 8 * Kax))
        k_s = k_stopki_scinanie() if kon.stopki_srodkowe else 0.0
        el.append((f"szyny Y bocznie (2 szt., {Ls:.0f} mm" + (", stopka środkowa)" if kon.stopki_srodkowe else ")"),
                   2 / ugiecie_szyny(Ls, P.E_AL * P.P2040_I_SLABA, k_s)))
        el.append((f"stopki – ścinanie gumy ({n_st}) [oszac.]", n_st * k_stopki_scinanie()))
    elif os_ == "Y":
        el.append((f"wózek X – przechył (rzędy kółek {f(s, 1)} mm, tor {kon.tor})", s**2 * Kax / h**2))
        el.append(("wózek X – kółka osiowo (4)", 4 * Kax))
        el.append(("belka – skręcanie", 4 * GJ / (L * h**2)))
        el.append(("belka – zginanie poziome", 48 * (P.E_STAL * I_rb + P.E_AL * I_tor_bok) / L**3))
        el.append(("wózki Y – pochylenie (jak docs/02)", P.BAZA_KOL_Y**2 * K / (2 * h**2) * 2))
        el.append(("napęd Y (2 śruby)", k_napedu("Y", kon)))
        el.append((f"stopki – ścinanie gumy ({n_st}) [oszac.]", n_st * k_stopki_scinanie()))
    else:
        el.append(("frezarka osiowo / uchwyt (docs/02)", ZAL["K_FREZARKA_OS"]))
        el.append(("stół Z (docs/02)", ZAL["K_STOL_Z_OS"]))
        el.append(("wózek X – kółka promieniowo (docs/02)", 2 * K))
        el.append((f"wózek X – przechył od Fz·e (e = {e:.0f}, rzędy {f(s, 1)})", s**2 * Kax / e**2))
        el.append(("belka – skręcanie od Fz·e", 4 * GJ / (L * e**2)))
        el.append(("belka – zginanie pionowe", 48 * (P.E_STAL * I_rp + P.E_AL * I_tor_pion) / L**3))
        el.append(("wózki Y – pochylenie od Fz·e", P.BAZA_KOL_Y**2 * K / e**2))
        el.append(("wózki Y – kółka promieniowo (docs/02)", 4 * K))
        k_v = k_stopki_scisk() if kon.stopki_srodkowe else 0.0
        el.append(("szyny Y pionowo (2 szt.)", 2 / ugiecie_szyny(Ls, P.E_AL * P.P2040_I_MOCNA, k_v)))
        el.append((f"stopki – ściskanie gumy ({n_st}) [oszac.]", n_st * k_stopki_scisk()))
    return el


def ugiecie(os_, w, kon=REK):
    el = lancuch(os_, kon)
    k = szereg([k for _, k in el])
    return (w.fz if os_ == "Z" else w.fxy) / k, k, el


def luz(os_, kon=REK):
    spr = 2 * ZAL["TARCIE_" + os_] / k_napedu(os_, kon)
    mech = [kon.luz_nakretki, kon.luz_kp08, kon.luz_sprzegla]
    return spr + sum(a for a, _ in mech), spr + sum(b for _, b in mech)


def ocena(kon=REK, w=None):
    w = w or M.WARIANTY[1]
    dx, kx, _ = ugiecie("X", w, kon)
    dy, ky, _ = ugiecie("Y", w, kon)
    dz, kz, _ = ugiecie("Z", w, kon)
    lx, ly = luz("X", kon), luz("Y", kon)
    f_dop = min((P.TOL_BOK - lx[1] / 2) * kx, (P.TOL_BOK - ly[1] / 2) * ky)
    return {"dx": dx, "dy": dy, "dz": dz, "kx": kx, "ky": ky, "kz": kz, "luz_x": lx, "luz_y": ly,
            "xy_ok": max(dx + lx[1] / 2, dy + ly[1] / 2) <= P.TOL_BOK, "z_ok": dz <= P.TOL_GLEBOKOSC,
            "f_dop": f_dop, "zapas": f_dop / w.fxy - 1}


def docs02():
    """Co docs/02 policzyło dla B – składniki, które tam są (do porównania z pełnym łańcuchem)."""
    B = M.WARIANTY[1]
    wyn, _ = M.warianty_belki()
    rura = next(r for r in wyn if r["belka"].startswith("rura"))
    nap = {r["os"][0]: r["sruba_d"] for r in M.pasek_vs_sruba() if r["wariant"] == B.nazwa}
    sz = M.szyny_y_i_offset_sondy()
    _, kz = M.sztywnosc_z()
    return {"X": nap["X"] + sz["d_bok"], "Y": rura["suma"] + nap["Y"], "Z": B.fz / kz}


# ------------------------------------------------------------------ 2. bryły sztywne
def _w(p, n):
    p, n = np.asarray(p, float), np.asarray(n, float)
    return np.concatenate([n, np.cross(p, n)])


def bryly_sztywne(F_dir, x_frez=0.0, kon=REK):
    """Podatność [mm/N] końca frezu od kółek i nakrętek: wózek X i brama jako bryły sztywne (12 DOF)."""
    K, Kax = P.K_KOLKO_POM, ZAL["K_KOLKO_OSIOWO"]
    b = P.BAZA_KOL_X
    s = (80.0 if kon.tor == "2080" else 40.0) + 2 * P.KOLO_OS_OD_SCIANKI
    km = np.zeros((12, 12))

    def dodaj(k, j):
        km[:] += k * np.outer(j, j)

    def cg(p, n, k):
        j = np.zeros(12)
        w = _w(p, n)
        j[:6], j[6:] = w, -w
        dodaj(k, j)

    def g(p, n, k):
        j = np.zeros(12)
        j[6:] = _w(p, n)
        dodaj(k, j)

    for dx in (-b / 2, b / 2):
        for z in (BELKA_ZC - s / 2, BELKA_ZC + s / 2):
            cg((x_frez + dx, Y_TOR, z), (0, 0, 1), K)
            cg((x_frez + dx, Y_TOR, z), (0, 1, 0), Kax)
    cg((x_frez, Y_NAKR_X, BELKA_ZC), (1, 0, 0), k_napedu("X", kon))
    ky1 = k_napedu("Y", kon) / 2
    for sx in (-1, 1):
        for dy in (-P.BAZA_KOL_Y / 2, P.BAZA_KOL_Y / 2):
            for z in Z_KOLO_Y:
                g((sx * RAIL_X, dy, z), (0, 0, 1), K)
                g((sx * RAIL_X, dy, z), (1, 0, 0), Kax)
        g((sx * X_SRUBA_Y, 0.0, P.Z_SRUBA_Y), (0, 1, 0), ky1)
    tip = _w((x_frez, Y_FREZ, 0.0), F_dir)
    f = np.zeros(12)
    f[:6] = tip
    q = np.linalg.solve(km, f)
    return float(tip @ q[:6])


ZASTAPIONE = {
    "X": ("wózek X – pochylenie", "wózek X – obrót", "napęd X", "kółka wózków Y osiowo"),
    "Y": ("wózek X – przechył", "wózek X – kółka osiowo", "wózki Y – pochylenie", "napęd Y"),
    "Z": ("wózek X – kółka promieniowo", "wózek X – przechył od", "wózki Y – pochylenie od", "wózki Y – kółka promieniowo"),
}


def porownanie(x_frez=0.0, kon=REK):
    w = M.WARIANTY[1]
    out = {}
    for os_, kier in (("X", (1, 0, 0)), ("Y", (0, 1, 0)), ("Z", (0, 0, 1))):
        el = lancuch(os_, kon)
        zast = sum(1 / k for n, k in el if n.startswith(ZASTAPIONE[os_]))
        reszta = sum(1 / k for n, k in el if not n.startswith(ZASTAPIONE[os_]))
        F = w.fz if os_ == "Z" else w.fxy
        c = bryly_sztywne(kier, x_frez, kon)
        out[os_] = {"wzory": 1 / zast, "bryly": 1 / c, "d_lancuch": F * (zast + reszta), "d_bryly": F * (c + reszta)}
    return out


# ------------------------------------------------------------------ 3. MES
def mes_belka(L, EI, n_el, x_sily, sprezyny=()):
    n = n_el + 1
    le = L / n_el
    km = np.zeros((2 * n, 2 * n))
    ke = EI / le**3 * np.array([[12, 6 * le, -12, 6 * le], [6 * le, 4 * le**2, -6 * le, 2 * le**2],
                                [-12, -6 * le, 12, -6 * le], [6 * le, 2 * le**2, -6 * le, 4 * le**2]])
    for i in range(n_el):
        idx = [2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3]
        km[np.ix_(idx, idx)] += ke
    wz = lambda x: int(round(x / le))  # noqa: E731
    for x, k in sprezyny:
        km[2 * wz(x), 2 * wz(x)] += k
    f = np.zeros(2 * n)
    f[2 * wz(x_sily)] = 1.0
    wolne = [i for i in range(2 * n) if i not in (0, 2 * n_el)]
    u = np.zeros(2 * n)
    u[wolne] = np.linalg.solve(km[np.ix_(wolne, wolne)], f[wolne])
    return u[2 * wz(x_sily)]


def sprawdz_mes():
    L = P.BELKA_L
    EI = P.E_STAL * M.i_rury(P.RURA_B, P.RURA_H, P.RURA_T) + P.E_AL * P.P2040_I_MOCNA
    Ls = P.PRZESTRZEN_PODPOR_Y
    n = 200
    a = round((L / 2 + P.SONDA_DX) / (L / n)) * (L / n)
    return [
        ("belka, siła w środku (ugiecie_belki_srodek)", M.ugiecie_belki_srodek(1, L, 1, EI), mes_belka(L, EI, n, L / 2)),
        (f"belka, siła w a = {a:.0f} (ugiecie_belki_x)", M.ugiecie_belki_x(1, L, 1, EI, a), mes_belka(L, EI, n, a)),
        ("szyna Y pionowo, siła w środku", M.ugiecie_belki_srodek(1, Ls, P.E_AL, P.P2040_I_MOCNA),
         mes_belka(Ls, P.E_AL * P.P2040_I_MOCNA, 182, Ls / 2)),
    ]


# ------------------------------------------------------------------ 4. siły, silniki, poślizg
def u_dla_B():
    """Energia skrawania, przy której przejazd z docs/02 rozdz. 1 daje Fxy wariantu B."""
    r = M.sily_z_energii(u_J_mm3=(1.0,))[0]
    return M.WARIANTY[1].fxy / r["Fxy"]


def sila_utkniecia_y(prad):
    """Statyczna siła utknięcia osi Y (2 silniki, moment trzymający) [N]."""
    return 2 * 2 * math.pi * P.SILNIK_T_TRZYM * prad * P.SRUBA_SPRAWNOSC / (P.SRUBA_SKOK_XY * 1e-3)


def stopki_xy():
    """Stopki w układzie ramy (jak w cad/model.py): 4 narożne i – w konstrukcji bazowej – 2 środkowe."""
    y = GE.POP_Y + GE.STOPKA_DY
    s = [(sx * GE.STOPKA_X, sy * y) for sx in (-1, 1) for sy in (-1, 1)]
    if P.STOPKI_SRODKOWE:
        s += [(-GE.STOPKA_SR_X, 0.0), (GE.STOPKA_SR_X, 0.0)]
    return s


def sila_utkniecia_x(prad):
    """Statyczna siła utknięcia osi X (1 silnik, ta sama śruba co Y) [N]."""
    return sila_utkniecia_y(prad) / 2


def k_obrotu(stopki, punkty, kierunek=None):
    """Najmniejsza siła ruszająca ramę obrotem, jako ułamek siły poślizgu w czystym przesunięciu (Σ fᵢ = μ·N).

    stopki: [(x, y)] z równym naciskiem; punkty: możliwe miejsca przyłożenia siły (narożniki pola frezu);
    kierunek: None – najgorszy kierunek w płaszczyźnie, "X"/"Y" – siła wzdłuż osi.
    Dla chwilowego środka obrotu c praca siły równa się pracy tarcia stopek:
        F(c) = Σ fᵢ·|rᵢ − c| / ramię(c),   ramię = |p − c| (kierunek dowolny) albo |p − c| w drugiej osi.
    Granicą jest minimum po c (twierdzenie o oszacowaniu górnym; c → ∞ daje przesunięcie, czyli wynik 1).
    Zwraca (k ≤ 1, środek obrotu, punkt przyłożenia siły)."""
    stopki, punkty = np.array(stopki, dtype=float), np.array(punkty, dtype=float)

    def wsp(c):
        licznik = np.linalg.norm(stopki[None] - c[:, None], axis=2).mean(axis=1)
        if kierunek is None:
            odl = np.linalg.norm(punkty[None] - c[:, None], axis=2)
        else:
            os_ = 1 if kierunek == "X" else 0              # siła wzdłuż X obraca ramieniem w Y i odwrotnie
            odl = np.abs(punkty[None, :, os_] - c[:, None, os_])
        return licznik / np.maximum(odl.max(axis=1), 1e-9), odl.argmax(axis=1)

    kandydaci = [stopki]                                   # minimum zwykle leży dokładnie w stopce (obrót wokół niej)
    rozmiar = 10.0 * max(np.abs(stopki).max(), np.abs(punkty).max(), 1.0)
    lo, hi = np.array([-rozmiar, -rozmiar]), np.array([rozmiar, rozmiar])
    for _ in range(8):                                     # siatka zagęszczana wokół najlepszego punktu
        xs, ys = np.linspace(lo[0], hi[0], 81), np.linspace(lo[1], hi[1], 81)
        c = np.array([(x, y) for x in xs for y in ys])
        k, _ = wsp(c)
        najl = c[k.argmin()]
        kandydaci.append(najl[None])
        zakres = (hi - lo) / 8
        lo, hi = najl - zakres, najl + zakres
    c = np.concatenate(kandydaci)
    k, nr = wsp(c)
    i = int(k.argmin())
    return min(1.0, float(k[i])), tuple(float(v) for v in c[i]), tuple(float(v) for v in punkty[nr[i]])


@functools.lru_cache(maxsize=None)
def wspolczynnik_obrotu(kierunek=None):
    """`k_obrotu` dla tej maszyny: stopki z modelu, frez w narożnikach pola pracy.

    Siła skrawania działa w miejscu frezu, zwykle poza środkiem ramy, więc daje też moment względem pionu. Rama na
    stopkach z tarciem rusza wtedy obrotem przy sile mniejszej niż μ·N z docs/02.
    Założenie: nacisk rozłożony równo na stopki. Rzeczywisty rozkład zależy od położenia balastu i wózka – to
    oszacowanie do potwierdzenia próbą ciągnięcia przy frezie w narożniku pola (docs/15 rozdz. 4a)."""
    return k_obrotu(stopki_xy(), [(x, y) for x in GE.X_OKNO for y in GE.Y_OKNO], kierunek)


def poslizg():
    """Reguła prądu Y: stara (tylko moment w ruchu, 75 obr/min) vs poprawiona (też moment trzymający).
    F_slizg – rama przesuwa się bez obrotu (docs/02); F_obrot – rusza obrotem przy sile w narożniku pola."""
    _, _, reg = M.przyczepnosc()
    F_slizg = reg["F_slizg"]
    prad_stary = 0.8 * F_slizg / reg["F_Y_dyn"]
    k, srodek, naroznik = wspolczynnik_obrotu()
    return {"F_slizg": F_slizg, "prad_stary": prad_stary, "F_dyn_stary": reg["F_Y_dyn"] * prad_stary,
            "F_stat_stary": sila_utkniecia_y(prad_stary), "prad_stat": prad_stat_y(),
            "prad_docs02": reg["prad_frac"], "F_stat_nowy": sila_utkniecia_y(REK.prad_y),
            "k_obrot": k, "F_obrot": k * F_slizg, "srodek_obrotu": srodek, "naroznik_obrotu": naroznik,
            "F_obrot_X": wspolczynnik_obrotu("X")[0] * F_slizg, "F_obrot_Y": wspolczynnik_obrotu("Y")[0] * F_slizg,
            "F_stat_X": sila_utkniecia_x(REK.prad_x)}


def f_dop_pracy(kon=REK):
    """F_dop, od której nadzór zwalnia, a CAM dobiera posuw: mniejsza z dwóch granic – dokładność rowka (pełny
    łańcuch ugięć) i połowa siły, przy której rama może ruszyć obrotem."""
    return min(ocena(kon)["f_dop"], poslizg()["F_obrot"] / 2)


def f_stop_pracy(kon=REK):
    """Próg wstrzymania nadzoru: 2·F_dop, nie więcej niż 0,8 siły ruszenia ramy z obrotem."""
    return min(2 * f_dop_pracy(kon), 0.8 * poslizg()["F_obrot"])


def prad_stat_y():
    _, _, reg = M.przyczepnosc()
    return 0.8 * reg["F_slizg"] / sila_utkniecia_y(1.0)


def zapas_b_przy_pradzie(prad):
    F = (M.WARIANTY[1].fxy + 5.0) / 2
    T_wym = M.moment_sruby(F, P.SRUBA_SKOK_XY, P.SRUBA_SPRAWNOSC) / 1000
    return M.moment_silnika_dostepny(75.0) * prad / T_wym


# ------------------------------------------------------------------ 5. Monte Carlo
NIEPEWNE = {"K_KOLKO_POM": (500.0, 2000.0), "K_KOLKO_OSIOWO": (500.0, 2000.0), "K_FREZARKA_BOK": (1000.0, 4000.0),
            "K_STOL_Z_BOK": (750.0, 3000.0), "K_NAKRETKA_POM": (300.0, 1200.0), "K_LOZYSKO_KP08": (1000.0, 4000.0),
            "K_FREZARKA_OS": (1500.0, 6000.0), "G_GUMA": (0.4, 1.0)}
SILA_ZAKRES = (15.0, 60.0)      # N – Fxy przejazdu nominalnego (u 2,8..11 J/mm³ przy parametrach docs/02)
FZ_DO_FXY = (0.5, 1.0)
MI_ZAKRES = (0.25, 0.5)


@contextlib.contextmanager
def podmien(zm):
    stare_p = {k: getattr(P, k) for k in zm if hasattr(P, k)}
    stare_z = {k: ZAL[k] for k in zm if k in ZAL}
    for k, v in zm.items():
        if hasattr(P, k):
            setattr(P, k, v)
        else:
            ZAL[k] = v
    try:
        yield
    finally:
        for k, v in stare_p.items():
            setattr(P, k, v)
        ZAL.update(stare_z)


def monte_carlo(n=3000, seed=1, kon=REK, f_max=None):
    """f_max – posuw ograniczony tak, by siła nie przekroczyła f_max [N] (sterowanie posuwem wg F_dop nominalnej)."""
    rng = np.random.default_rng(seed)
    m = M.masy()[3] + P.BALAST_KG
    wyn = {k: [] for k in ("dX", "dY", "dZ", "luzX", "luzY", "F", "slizg", "ok_xy", "ok_z")}
    for _ in range(n):
        zm = {k: float(np.exp(rng.uniform(np.log(a), np.log(b)))) for k, (a, b) in NIEPEWNE.items()}
        F = float(np.exp(rng.uniform(*np.log(SILA_ZAKRES))))
        if f_max is not None:
            F = min(F, f_max)
        Fz = F * rng.uniform(*FZ_DO_FXY)
        mi = rng.uniform(*MI_ZAKRES)
        w = replace(M.WARIANTY[1], fxy=F, fz=Fz)
        with podmien(zm):
            d = {os_: ugiecie(os_, w, kon)[0] for os_ in "XYZ"}
            lz = {}
            for os_ in "XY":
                t = ZAL["TARCIE_" + os_] * rng.uniform(0.6, 2.0)
                mech = [kon.luz_nakretki, kon.luz_kp08, kon.luz_sprzegla]
                lz[os_] = 2 * t / k_napedu(os_, kon) + sum(rng.uniform(a, b) for a, b in mech)
        F_sl = mi * (m * G - Fz)
        wyn["dX"].append(d["X"]); wyn["dY"].append(d["Y"]); wyn["dZ"].append(d["Z"])  # noqa: E702
        wyn["luzX"].append(lz["X"]); wyn["luzY"].append(lz["Y"]); wyn["F"].append(F)  # noqa: E702
        wyn["slizg"].append(F > F_sl / 2)
        wyn["ok_xy"].append(max(d["X"] + lz["X"] / 2, d["Y"] + lz["Y"] / 2) <= P.TOL_BOK)
        wyn["ok_z"].append(d["Z"] <= P.TOL_GLEBOKOSC)
    return {k: np.array(v) for k, v in wyn.items()}


# ------------------------------------------------------------------ 6. ulepszenia
ULEPSZENIA = [
    ("przed", replace(PRZED_K1, nazwa="7db979a przed poprawką prądu Y (470 mA)", prad_y=0.235), "—", "—"),
    ("przed K1", PRZED_K1, "—", "—"),
    ("U1", replace(PRZED_K1, nazwa="tylko tor X 2080", tor="2080"), "w BOM (R1b)", "T-M1"),
    ("U2", replace(PRZED_K1, nazwa="tylko 2 stopki środkowe", stopki_srodkowe=True), "w BOM (R5, R4b)", "T-M2"),
    ("**baza**", REK, "w BOM", "T-M1, T-M2"),
    ("U3", replace(REK, nazwa="baza + podkładka falista przy KP08 (napięcie łożyska)", luz_kp08=(0.0, 0.005)),
     "NIE WYCENIONE", "T-M3"),
]


def sila_typowa(u=8.0):
    """Fxy przejazdu z docs/02 rozdz. 1 przy energii skrawania u [J/mm³] (środek zakresu 2–25: 8)."""
    return M.sily_z_energii(u_J_mm3=(u,))[0]["Fxy"]


def posuw_dopuszczalny(kon=REK, u=8.0):
    """Posuw [mm/min], przy którym Fxy = F_dop pracy (siła ∝ objętość skrawana ∝ posuw przy stałej głębokości)."""
    return 600.0 * f_dop_pracy(kon) / sila_typowa(u)


# ------------------------------------------------------------------ raport
def f(x, n=3):
    x = round(x, n) + 0.0            # bez „−0,000” w raportach
    return f"{x:.{n}f}".replace(".", ",")


def raport():
    L = []
    a = L.append
    B = M.WARIANTY[1]
    a("# 09. Niezależna weryfikacja obliczeń (generowane: `python calc/weryfikacja.py`)\n")
    a("docs/02 sprawdza składniki osobno. Tu ta sama maszyna policzona **pełnym łańcuchem** od końca narzędzia do")
    a("posadzki i **drugą metodą** (bryły sztywne 3D, MES). Nic tu nie jest pomiarem. Założenia spoza `parametry.py`")
    a("(sztywność kółek osiowo, frezarki bocznie, stołu Z, gumy stopek) są te same co w `cnc-drewno` i są losowane w")
    a("Monte Carlo (rozdz. 5).\n")

    # 1. łańcuch
    a(f"## 1. Pełny łańcuch na końcu narzędzia – wariant B (Fxy {f(B.fxy, 0)} N, Fz {f(B.fz, 0)} N)\n")
    d2 = docs02()
    o = ocena()
    for os_ in "XYZ":
        d, k, el = ugiecie(os_, B)
        F = B.fz if os_ == "Z" else B.fxy
        a(f"**{os_}** – łącznie {f(k, 0)} N/mm, ugięcie **{f(d)} mm** (docs/02 liczy z tego {f(d2[os_])} mm):\n")
        a("| element | k [N/mm] | ugięcie [mm] | udział |")
        a("|---|---:|---:|---:|")
        for n, ke in sorted(el, key=lambda x: x[1]):
            a(f"| {n} | {f(ke, 0)} | {f(F / ke)} | {100 * (F / ke) / d:.0f} % |")
        a("")
    a("| oś | docs/02 (składniki, które liczy) | pełny łańcuch | tolerancja | wynik |")
    a("|---|---:|---:|---|---|")
    a(f"| X | {f(d2['X'])} | {f(o['dx'])} + ½ luzu {f(o['luz_x'][1] / 2)} | ≤ {f(P.TOL_BOK, 2)} (TOL_BOK) | "
      f"{'TAK' if o['dx'] + o['luz_x'][1] / 2 <= P.TOL_BOK else 'NIE'} |")
    a(f"| Y | {f(d2['Y'])} | {f(o['dy'])} + ½ luzu {f(o['luz_y'][1] / 2)} | ≤ {f(P.TOL_BOK, 2)} | "
      f"{'TAK' if o['dy'] + o['luz_y'][1] / 2 <= P.TOL_BOK else 'NIE'} |")
    a(f"| Z | {f(d2['Z'])} | {f(o['dz'])} | ≤ {f(P.TOL_GLEBOKOSC, 2)} (TOL_GLEBOKOSC) | {'TAK' if o['z_ok'] else 'NIE'} |")
    a("")
    a(f"Siła dopuszczalna w XY (ugięcie + ½ luzu ≤ {f(P.TOL_BOK, 2)} mm): **{f(o['f_dop'], 1)} N** – zapas "
      f"{100 * o['zapas']:+.0f} % względem B.\n")
    a("**Czego brakowało w docs/02:**\n")
    a("- **Y: przechył wózka X na torze** (przed K1: tor 2040, rzędy kółek tylko 61,2 mm) – był największym składnikiem Y,")
    a("  w docs/02 rozdz. 3 nie występuje (liczona jest belka i wózki Y). Od rewizji K1 baza ma tor 2080 (rzędy 101,2 mm).")
    a("- **Z: przechył wózka X i skręcanie belki od Fz·e** (narzędzie 128 mm przed belką) – docs/02 rozdz. 4 liczy Fz")
    a("  tak, jakby działała w osi belki. Skutek: grawer płytszy niż w docs/02; korekta głębokości po T-G2 (docs/06)")
    a("  kompensuje część stałą, zmiana Fz wzdłuż litery zostaje.")
    a("- **X: obrót wózka X wokół pionu i pochylenie** (Fx 158 mm przed nakrętką X) oraz **ścinanie gumy stopek**.")
    a(f"- **Napęd: łożysko KP08 i silnik** – docs/02 rozdz. 5 liczy tylko rdzeń i nakrętkę. Silnik Y przy {f(100 * REK.prad_y, 1)} %"
      f" prądu (wymóg poślizgu, docs/04) ma {f(k_silnika(REK.prad_y), 0)} N/mm – mniej niż rdzeń śruby.")
    a(f"- Szyny Y: rozpiętość między podporami {f(M.rozpietosc_szyny_y(), 0)} mm (stopki środkowe – rewizja K1); śruby: "
      f"{f(GE.ROZPIETOSC_SRUBY_Y, 0)} mm (Y) i {f(GE.ROZPIETOSC_SRUBY_X, 1)} mm (X) między osiami łożysk z `geometria.py` "
      "(do K1 obliczenia miały 760 i 720 mm).\n")

    # 2. bryły
    a("## 2. Druga metoda: bryły sztywne 3D\n")
    a("Każde kółko (promieniowo K, osiowo Kax) i każda nakrętka jako osobna sprężyna w położeniu z CAD; macierz 12×12.")
    a("Zastępuje wzory b²K/h² w łańcuchu; reszta łańcucha bez zmian.\n")
    a("| oś | położenie narzędzia | wzory [N/mm] | bryły [N/mm] | łańcuch [mm] | z bryłami [mm] |")
    a("|---|---|---:|---:|---:|---:|")
    por = {x: porownanie(x) for x in (0.0, X_POLE)}
    for x, opis in ((0.0, "środek"), (X_POLE, f"brzeg pola +{X_POLE:g}")):
        for os_ in "XYZ":
            r = por[x][os_]
            a(f"| {os_} | {opis} | {f(r['wzory'], 0)} | {f(r['bryly'], 0)} | {f(r['d_lancuch'])} | {f(r['d_bryly'])} |")
    a("")
    roz = max(1 - por[x][o]["d_bryly"] / por[x][o]["d_lancuch"] for x in por for o in "XYZ")
    a(f"Model brył daje we wszystkich osiach ugięcie nie większe niż łańcuch (najwyżej o {f(100 * roz, 0)} % mniej –")
    a("rozkład sił między kółkami, przy torze 2080 rzędy kółek są dalej od siebie). Łańcuch szeregowy jest więc")
    a("ostrożniejszy i to on wyznacza F_dop; kółka promieniowo jak w docs/02 – bez napięcia wstępnego.\n")

    # 3. MES
    a("## 3. MES belki i szyny zamiast wzorów\n")
    a("| przypadek | wzór [mm/N] | MES [mm/N] | różnica |")
    a("|---|---:|---:|---:|")
    for n, wz, me in sprawdz_mes():
        d = round(100 * (me / wz - 1), 2) + 0.0                       # + 0.0: bez „−0,00” (przegląd – kosmetyka)
        a(f"| {n} | {wz:.4e} | {me:.4e} | {d:+.2f} % |")
    a("")

    # 4. siły i poślizg
    ps = poslizg()
    a("## 4. Siły, silniki i poślizg ramy\n")
    a(f"- Wariant B (30 N) odpowiada energii skrawania **u ≈ {f(u_dla_B(), 1)} J/mm³** przy przejeździe z rozdz. 1")
    a("  (0,5 × 6 mm, 600 mm/min). docs/02 podaje zakres 2–25 J/mm³ ze środkiem 8 → przy u = 8 siła ~43 N, czyli")
    a("  B nie jest „typowy”, tylko w dolnej połowie zakresu. Dlatego Monte Carlo losuje Fxy 15–60 N.")
    a("- **BŁĄD (poprawiony): reguła „silnik utknie przed poślizgiem” (docs/02 rozdz. 9) liczyła siłę silnika tylko z")
    a(f"  momentem przy 75 obr/min** ({f(ps['F_dyn_stary'], 0)} N przy {f(100 * ps['prad_stary'], 1)} % prądu = 470 mA). Przy postoju")
    a(f"  albo bardzo wolnym ruchu silnik trzyma momentem trzymającym: **{f(ps['F_stat_stary'], 0)} N > poślizg "
      f"{f(ps['F_slizg'], 0)} N** – rama")
    a("  mogła zsunąć się pierwsza (np. narzędzie zaczepi przy wjeździe w materiał).")
    a("  Poprawka (U4, wprowadzona w `mechanika.przyczepnosc` i docs/04): prąd Y = 0,8 × poślizg / siła z momentu")
    a(f"  trzymającego = {f(100 * ps['prad_stat'], 1)} % → **350 mA** (w dół) → utknięcie statyczne {f(ps['F_stat_nowy'], 0)} N."
      f" Zapas momentu na B: {f(zapas_b_przy_pradzie(REK.prad_y), 2)} (było {f(zapas_b_przy_pradzie(0.235), 2)});"
      " wariant C w osi Y silnik zatrzyma – C tylko z nadzorem siły.")
    sx, sy = ps["srodek_obrotu"]
    nx, ny = ps["naroznik_obrotu"]
    a("- **Rama może ruszyć obrotem – tego docs/02 nie liczy.** Poślizg wyżej to przesunięcie całej ramy "
      f"({f(ps['F_slizg'], 0)} N = μ·N). Siła skrawania działa w miejscu frezu, więc daje też moment względem pionu")
    a("  i rama rusza obrotem wokół jednej ze stopek przy mniejszej sile. Oszacowanie (`wspolczynnik_obrotu`: równy")
    a(f"  nacisk na {len(stopki_xy())} stopek, frez w narożniku pola X {f(nx, 0)} Y {f(ny, 0)}, najgorszy kierunek siły, obrót wokół")
    a(f"  stopki X {f(sx, 0)} Y {f(sy, 0)}): **{f(ps['F_obrot'], 0)} N = {f(100 * ps['k_obrot'], 0)} %** siły z przesunięcia; "
      f"dla siły wzdłuż Y {f(ps['F_obrot_Y'], 0)} N, wzdłuż X {f(ps['F_obrot_X'], 0)} N. Skutki:")
    a(f"  - nadzór i CAM liczą od tej wartości: F_dop pracy = min(łańcuch {f(ocena(REK)['f_dop'], 1)} N, ½·{f(ps['F_obrot'], 1)} N) = "
      f"**{f(f_dop_pracy(), 1)} N**, wstrzymanie przy **{f(f_stop_pracy(), 1)} N** (0,8 × {f(ps['F_obrot'], 1)} N);")
    a(f"  - silniki Y utykają przy {f(ps['F_stat_nowy'], 0)} N – "
      + (f"nadal poniżej siły ruszenia w kierunku Y ({f(ps['F_obrot_Y'], 0)} N), ale zapas wynosi "
         f"{f(ps['F_stat_nowy'] / ps['F_obrot_Y'], 2)} zamiast założonych 0,8;" if ps["F_stat_nowy"] < ps["F_obrot_Y"] else
         f"**powyżej** siły ruszenia w kierunku Y ({f(ps['F_obrot_Y'], 0)} N) – reguła prądu Y nie jest spełniona;"))
    a(f"  - silnik X przy {f(REK.prad_x * P.SILNIK_I_NOM * 1000, 0)} mA utyka przy {f(ps['F_stat_X'], 0)} N – "
      + (f"**powyżej** siły ruszenia w kierunku X ({f(ps['F_obrot_X'], 0)} N) i powyżej samego przesunięcia "
         f"({f(ps['F_slizg'], 0)} N). Reguła „silnik utknie, zanim rama się przesunie” obejmuje tylko oś Y; "
         "przy zakleszczeniu frezu w ruchu X ruszy rama. **Do decyzji** (docs/19 R15): prąd X albo kotwienie."
         if ps["F_stat_X"] > ps["F_obrot_X"] else f"poniżej siły ruszenia w kierunku X ({f(ps['F_obrot_X'], 0)} N)."))
    a("  Rozkład nacisku na stopki zależy od położenia balastu i wózka, więc to oszacowanie: **NIEZWERYFIKOWANE**,")
    a("  rozstrzyga próba obrotowa (ciągnięcie przy frezie w narożniku pola, docs/15 rozdz. 4a).")
    nc = M.predkosc_krytyczna_sruby(P.SRUBA_D_RDZEN, GE.ROZPIETOSC_SRUBY_Y)
    a(f"- Prędkość krytyczna śruby Y ({f(GE.ROZPIETOSC_SRUBY_Y, 0)} mm): {f(nc, 0)} obr/min; 3000 mm/min = 375 obr/min "
      f"= {100 * 375 / nc:.0f} % prędkości krytycznej – bezpieczne.\n")

    # 5. MC
    mc = monte_carlo()
    a("## 5. Monte Carlo\n")
    a(f"{len(mc['F'])} losowań (log-jednostajnie): sztywności jak w tabeli, Fxy {f(SILA_ZAKRES[0], 0)}–{f(SILA_ZAKRES[1], 0)} N,"
      f" Fz/Fxy {f(FZ_DO_FXY[0], 1)}–{f(FZ_DO_FXY[1], 1)}, μ zapylonej posadzki {f(MI_ZAKRES[0], 2)}–{f(MI_ZAKRES[1], 2)}, "
      "tarcie wózków 0,6–2× założenia, luz mechaniczny w zakresach katalogowych. Balast 22,7 kg.\n")
    a("| parametr | zakres |")
    a("|---|---|")
    for k, (lo, hi) in NIEPEWNE.items():
        a(f"| `{k}` | {f(lo, 1 if lo < 10 else 0)} – {f(hi, 1 if hi < 10 else 0)} |")
    a("")
    a("| wielkość | P5 | mediana | P95 |")
    a("|---|---:|---:|---:|")
    for k, op in (("dX", "ugięcie X [mm]"), ("dY", "ugięcie Y [mm]"), ("dZ", "ugięcie Z [mm]"), ("luzX", "luz X [mm]")):
        p5, p50, p95 = np.percentile(mc[k], [5, 50, 95])
        a(f"| {op} | {f(p5)} | {f(p50)} | {f(p95)} |")
    a("")
    a("| wynik | prawdopodobieństwo |")
    a("|---|---:|")
    a(f"| XY w tolerancji {f(P.TOL_BOK, 2)} mm | **{100 * mc['ok_xy'].mean():.0f} %** |")
    a(f"| Z (ugięcie od Fz) ≤ {f(P.TOL_GLEBOKOSC, 2)} mm | **{100 * mc['ok_z'].mean():.0f} %** |")
    a(f"| siła > ½ siły poślizgu ramy (zapas < 2) | **{100 * mc['slizg'].mean():.0f} %** |")
    mask = mc["F"] <= 30.0
    a(f"| XY w tolerancji, gdy Fxy ≤ 30 N (B i lżej) | {100 * mc['ok_xy'][mask].mean():.0f} % |")
    fd = ocena(REK)["f_dop"]
    mcf = monte_carlo(kon=REK, f_max=fd)
    a(f"| XY w tolerancji przy posuwie ograniczonym do Fxy ≤ F_dop nominalnej ({f(fd, 1)} N) – sztywności nadal "
      f"losowe | **{100 * mcf['ok_xy'].mean():.0f} %** |")
    a("")

    # 6. ulepszenia
    a("## 6. Co bym poprawił – policzone tym samym łańcuchem\n")
    a("| kod | zmiana | X / Y / Z [mm] | luz maks. X [mm] | F_dop [N] | zapas vs B | P(XY) MC | P(Z) MC | koszt [USD] | sprawdza |")
    a("|---|---|---:|---:|---:|---:|---:|---:|---|---|")
    for kod, kon, koszt, test in ULEPSZENIA:
        o = ocena(kon)
        m = monte_carlo(n=1500, kon=kon)
        a(f"| {kod} | {kon.nazwa} | {f(o['dx'])} / {f(o['dy'])} / {f(o['dz'])} | {f(o['luz_x'][1])} | {f(o['f_dop'], 1)} | "
          f"{100 * o['zapas']:+.0f} % | {100 * m['ok_xy'].mean():.0f} % | {100 * m['ok_z'].mean():.0f} % | {koszt} | {test} |")
    a("| U5 | nadzór mocy frezarki: posuw ograniczony tak, by Fxy ≤ F_dop i ≤ ½ poślizgu (docs/10) | | | | | | | ~15–30 (szac.) | T-N1, T-N2 |")
    a("")
    a("U4 (prąd Y 350 mA) jest wprowadzone do docs/02 i docs/04 – kosztuje trochę sztywności napędu Y (silnik")
    a("przy mniejszym prądzie jest miększy), stąd różnica między dwoma pierwszymi wierszami.\n")
    ob = ocena(REK)
    Ft = sila_typowa()
    a(f"**Od rewizji K1 baza = U1 + U2** (CAD, DXF, BOM, model 1:1). F_dop bazy **{f(ob['f_dop'], 1)} N** wobec siły "
      f"przejazdu z docs/02 przy typowym u = 8 J/mm³: **{f(Ft, 1)} N** – baza mieści się w tolerancji przy typowym "
      f"betonie {'z zapasem ' + f(100 * (ob['f_dop'] / Ft - 1), 0) + ' %' if ob['f_dop'] >= Ft else '**tylko po obniżeniu posuwu**'}. "
      f"Dlatego posuw ustawia się tak, by Fxy ≤ F_dop pracy ({f(f_dop_pracy(), 1)} N – mniejsza z F_dop bazy i połowy "
      f"siły ruszenia ramy z obrotem, rozdz. 4): przy u = 8 J/mm³ i głębokości przejazdu 0,5 mm posuw "
      f"≤ **{f(posuw_dopuszczalny(), 0)} mm/min** (docs/02 zakłada 600). Twarde kruszywo (u do 25 J/mm³) – posuw ≤ "
      f"{f(posuw_dopuszczalny(u=25.0), 0)} mm/min albo płytsze przejazdy. U3 tylko gdy T-M3 pokaże luz > 0,08 mm. "
      "U5 (nadzór mocy frezarki, docs/10) – jedyna ochrona przed lokalnym wzrostem siły 2–3×, której konstrukcja nie da. "
      "Wszystko to obliczenia – **NIEZWERYFIKOWANE** pomiarem (T-M1, T-M2, T-F1).\n")

    o, u12 = ocena(PRZED_K1), ocena(REK)
    a("## 7. Wniosek\n")
    a("| co | wynik | rozstrzyga |")
    a("|---|---|---|")
    a(f"| XY w B przed K1 (7db979a) | X {f(o['dx'])} + ½ luzu {f(o['luz_x'][1] / 2)} mm → "
      f"{'mieści się' if o['xy_ok'] else '**nie mieści się**'} w {f(P.TOL_BOK, 2)}; F_dop {f(o['f_dop'], 1)} N "
      f"({100 * o['zapas']:+.0f} % vs B). docs/02 pomijało największe składniki | T-M1, T-M2 |")
    a(f"| XY w B – baza po K1 (tor 2080 + stopki) | X {f(u12['dx'])} + ½ luzu {f(u12['luz_x'][1] / 2)} mm → "
      f"{'mieści się' if u12['xy_ok'] else '**nie mieści się**'}; F_dop {f(u12['f_dop'], 1)} N "
      f"({100 * u12['zapas']:+.0f} % vs B); typowe u = 8 J/mm³ → {f(sila_typowa(), 1)} N: posuw ≤ "
      f"{f(posuw_dopuszczalny(), 0)} mm/min | T-M1, T-M2, T-F1 |")
    a(f"| Z w B (baza) | {f(u12['dz'])} mm zamiast {f(d2['Z'])} mm z docs/02 – płytszy grawer; część stała korygowana po T-G2, "
      "zmiana Fz wzdłuż litery wchodzi w TOL_GLEBOKOSC_PP | T-G2 |")
    a("| belka, szyny (wzory) | MES zgodny | — |")
    a("| reguła prądu Y | silnik statycznie silniejszy niż poślizg – **poprawione (350 mA)** | T-B1 |")
    a(f"| siła B | odpowiada u ≈ {f(u_dla_B(), 1)} J/mm³ – dolna połowa zakresu; twarde kruszywo przekracza F_dop | T-F1 |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    OUT.write_text(raport(), encoding="utf-8")
    print(f"zapisano {OUT.relative_to(ROOT)}")
