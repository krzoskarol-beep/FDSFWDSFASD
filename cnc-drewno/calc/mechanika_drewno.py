"""Obliczenia wariantu do drewna -> docs/02_obliczenia.md (python calc/mechanika_drewno.py).

Co liczymy (wszystko na tych samych założeniach dla paska i śruby):
1. siły skrawania drewna z energii właściwej (warianty A/B/C) – NIE z betonu,
2. masy,
3. łańcuch podatności od końca frezu do podłoża w X, Y, Z (frez, frezarka, stół Z,
   wózek X, belka, wózki Y, szyny, napęd, podkładki) – ugięcie NA KOŃCU FREZU,
4. napęd: pasek GT2 10 mm (stały, silnik na wózku – jak LowRider), pętla GT2 6 mm
   (odniesienie z PR #17), śruba Tr8x8, hybrydy; koszt z bom/bom.csv,
5. luz na zmianę kierunku (mechaniczny + sprężysty od tarcia),
6. przyczepność ramy na blacie bez rysowania, tryb ograniczonego prądu,
7. zwis szyn i belki – czy płaskie ustawienie Z bez mapy mieści się w tolerancji,
8. decyzja: jedna rekomendowana konstrukcja.

Każde założenie, którego nie da się policzyć, ma etykietę [ZMIERZYĆ T-x] z docs/06.
"""
from __future__ import annotations

import csv
import math
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import parametry as P  # noqa: E402

G = 9.81


# ================================================================ pomocnicze wzory
def i_rury(b, h, t):
    """Moment bezwładności rury prostokątnej, zginanie w kierunku h."""
    return (b * h**3 - (b - 2 * t) * (h - 2 * t) ** 3) / 12.0


def j_rury(b, h, t):
    """Bredt: 4 Am^2 t / s."""
    am = (b - t) * (h - t)
    s = 2.0 * ((b - t) + (h - t))
    return 4.0 * am**2 * t / s


def pole_rury(b, h, t):
    return b * h - (b - 2 * t) * (h - 2 * t)


def szereg(ks):
    return 1.0 / sum(1.0 / k for k in ks)


def ugiecie_pod_sila_z_podpora(F, L, EI, k_s, n=181):
    """Belka swobodnie podparta (L) ze sprężystą podporą k_s w środku; siła F w dowolnym miejscu.

    Zwraca maksymalne (po położeniu siły) ugięcie pod siłą. k_s = 0 -> belka bez podpory.
    Współczynniki wpływu belki swobodnie podpartej: d(x, a) dla x <= a:
    F b x (L^2 - b^2 - x^2) / (6 E I L), b = L - a.
    """
    def wplyw(x, a):
        if x > a:
            x, a = L - x, L - a
        b = L - a
        return b * x * (L**2 - b**2 - x**2) / (6 * EI * L)

    m = L / 2
    dmax = 0.0
    for k in range(1, n):
        a = L * k / n
        d_aa = wplyw(a, a)
        if k_s > 0:
            R = wplyw(m, a) / (wplyw(m, m) + 1.0 / k_s)
            d = F * (d_aa - R * wplyw(a, m))
        else:
            d = F * d_aa
        dmax = max(dmax, d)
    return dmax


# ================================================================ 1. siły (drewno)
@dataclass
class Wariant:
    nazwa: str
    opis: str
    d_narz: float      # mm, średnica narzędzia (tnąca)
    d_trzpien: float   # mm, trzpień
    wysieg: float      # mm, od tulejki do końca
    szer: float        # mm, szerokość skrawania
    gleb: float        # mm, głębokość przejazdu
    posuw: float       # mm/min
    u: float           # J/mm3
    obroty: float = 24000.0
    k_szczyt: float = 2.5   # wsp. szczytowy (pojedyncze ostrze, przerywane skrawanie)
    k_r: float = 1.0        # Fr/Ft
    k_z: float = 0.5        # Fz/Fxy (frez spiralny w górę ciągnie, V-bit wciska)

    @property
    def mrr(self):
        return self.gleb * self.szer * self.posuw / 60.0

    @property
    def vc(self):
        return math.pi * self.d_narz * 1e-3 * self.obroty / 60.0

    @property
    def moc(self):
        return self.u * self.mrr

    @property
    def fxy(self):
        return self.moc / self.vc * self.k_szczyt * math.sqrt(1 + self.k_r**2)

    @property
    def fz(self):
        return self.k_z * self.fxy


WARIANTY = [
    Wariant("A napis", "V-bit 60° / frez 1/8\", 1 mm, 1500 mm/min – napisy (zastosowanie główne)",
            3.175, 3.175, 15.0, 1.0, 1.0, 1500.0, 0.10),
    Wariant("B płytkie frezowanie", "frez 1/4\" pełny rowek, 2 mm, 1500 mm/min, drewno twarde",
            6.35, 6.35, 20.0, 6.35, 2.0, 1500.0, 0.10),
    Wariant("C przeciążenie", "frez 1/4\" tępy, rowek 3 mm, 2000 mm/min (błąd CAM / sęk)",
            6.35, 6.35, 20.0, 6.35, 3.0, 2000.0, 0.20),
]
WB = WARIANTY[1]
REK = "sruba"          # napęd rekomendowany – wynik decyzja() (sprawdza test)
U_ZAKRES = (0.05, 0.20)   # J/mm3 – zakres energii właściwej drewna dla małych wiórów [ZMIERZYĆ T-4]


# ================================================================ 2. masy
def masy(naped="sruba"):
    rura = pole_rury(P.RURA_B, P.RURA_H, P.RURA_T) * P.BELKA_L * P.RHO_STAL
    m = {
        "rura belki 1×2\" 14 ga": rura,
        "tor X 2080 (620 mm)": P.P2080_KG_M * P.TOR_X_L_DREWNO / 1000,
        "płyty wózków Y (2)": 2 * P.PLYTA_Y[0] * P.PLYTA_Y[1] * P.GRUBOSC_PLYTY * P.RHO_AL,
        "płyta wózka X": P.PLYTA_X[0] * P.PLYTA_X[1] * P.GRUBOSC_PLYTY * P.RHO_AL,
        "kółka, kątowniki, śruby, pręty M8": 1.3,
        "stół Z SFU1605": 1.7,
        "silnik Z": 0.36,
        "frezarka Makita RT0701C (bez podstawy)": 1.6,
        "obejma + osłona ze szczotką": 0.6,
        "sonda wychylna (opcja)": 0.15,
    }
    if naped == "pasek":
        m["silniki X, Y1, Y2 na wózkach (omega) + rolki"] = 3 * 0.36 + 0.15
    else:
        m["silnik X + śruba X + nakrętki Y"] = 0.36 + 0.35 + 0.1
    brama = sum(m.values())
    rama = {
        "szyny Y 2040 (2)": 2 * P.P2040_KG_M * P.SZYNA_Y_L / 1000,
        "poprzeczki 2040 (2)": 2 * P.P2040_KG_M * P.POPRZECZKA_L / 1000,
        "płyty narożne (4)": 4 * P.PLYTA_NAROZNA[0] * P.PLYTA_NAROZNA[1] * P.GRUBOSC_PLYTY * P.RHO_AL,
        "stopki M10 (6) + wsporniki": 6 * 0.12 + 0.2,
        "skrzynka elektroniki": 1.4,
    }
    if naped == "sruba":
        rama["śruby Y + silniki Y + KP08"] = 2 * (0.40 + 0.36 + 0.05)
    else:
        rama["paski Y + zaciski"] = 0.15
    return m, brama, rama, brama + sum(rama.values())


def masa_wozka_x():
    return 1.7 + 0.36 + 1.6 + 0.6 + 0.15 + P.PLYTA_X[0] * P.PLYTA_X[1] * P.GRUBOSC_PLYTY * P.RHO_AL + 0.3


# ================================================================ 4. napęd
NAPEDY = {
    "pasek10": "pasek GT2 10 mm stały, silnik na wózku (omega, jak LowRider V4)",
    "pasek6": "pętla GT2 6 mm, silnik na ramie (odniesienie, odrzucone w PR #17)",
    "sruba": "śruba Tr8x8 + nakrętka antyluzowa POM (jak PR #17)",
}


def k_silnika_liniowa(naped, prad_frac):
    """Sztywność kątowa silnika krokowego sprowadzona na ruch liniowy [N/mm]."""
    k_kat = P.K_STEP_KAT * P.SILNIK_T_TRZYM * prad_frac     # N·m/rad
    if naped.startswith("pasek"):
        r = P.KOLO_PASKA_Z * 2.0 / (2 * math.pi) * 1e-3 if naped == "pasek10" else 20 * 2.0 / (2 * math.pi) * 1e-3
        return k_kat / r**2 / 1000.0
    return k_kat * (2 * math.pi / (P.SRUBA_SKOK_XY * 1e-3)) ** 2 / 1000.0


def elementy_napedu(naped, os_, prad_frac=P.PRAD_ROBOCZY_FRAC):
    """Elementy szeregowe napędu JEDNEJ strony; zwraca (lista (nazwa, k), liczba napędów równoległych)."""
    n = 2 if os_ == "Y" else 1
    el = []
    if naped == "pasek10":
        L = P.PASEK_Y_L if os_ == "Y" else P.PASEK_X_L
        el.append((f"pasek GT2 10 mm, EA {P.EA_PASEK_GT2_10/1e3:.0f} kN, L {L:.0f} mm (środek: 4EA/L)",
                   4 * P.EA_PASEK_GT2_10 / L))
        el.append(("zęby paska na kole 16T [oszac.]", P.K_ZEBY_PASKA))
    elif naped == "pasek6":
        L = (P.SKOK_Y + 150) if os_ == "Y" else (P.SKOK_X + 100)
        el.append((f"pętla GT2 6 mm, EA {P.EA_PASEK_GT2_6/1e3:.0f} kN, L {L:.0f} mm",
                   P.EA_PASEK_GT2_6 * 4 / L))
        el.append(("zęby paska na kole 20T [oszac.]", P.K_ZEBY_PASKA))
    else:
        L = P.SRUBA_Y_L if os_ == "Y" else P.SRUBA_X_L
        A = math.pi * P.SRUBA_D_RDZEN**2 / 4
        el.append((f"rdzeń śruby Tr8 (najgorzej: nakrętka na końcu, L {L:.0f})", P.E_STAL * A / L))
        el.append(("nakrętka antyluzowa POM [oszac.]", P.K_NAKRETKA_POM))
        el.append(("łożysko KP08 z pierścieniami [oszac.]", P.K_LOZYSKO_KP08))
    el.append((f"silnik krokowy, prąd {100*prad_frac:.0f} %", k_silnika_liniowa(naped, prad_frac)))
    return el, n


def k_napedu(naped, os_, prad_frac=P.PRAD_ROBOCZY_FRAC):
    el, n = elementy_napedu(naped, os_, prad_frac)
    return n * szereg([k for _, k in el])


# ================================================================ 3. łańcuch podatności
def k_frezu(w: Wariant):
    I = math.pi * w.d_trzpien**4 / 64
    return 3 * P.E_WEGLIK * I / w.wysieg**3


def k_podkladki_scinanie():
    A = math.pi * P.PODKLADKA_D**2 / 4
    k_pad = P.G_NEOPREN * A / P.PODKLADKA_T
    # trzpień stopki M10 (rdzeń 8,2) zginany na wysokości H_STOPA
    I = math.pi * 8.2**4 / 64
    k_trzpien = 3 * P.E_STAL * I / P.H_STOPA**3
    return szereg([k_pad, k_trzpien]), k_pad, k_trzpien


def k_podkladki_scisk():
    A = math.pi * P.PODKLADKA_D**2 / 4
    S = (P.PODKLADKA_D / 2) / (2 * P.PODKLADKA_T)
    Ec = 3 * P.G_NEOPREN * (1 + 2 * S**2)
    return Ec * A / P.PODKLADKA_T


def lancuch(os_, w: Wariant, naped="pasek10", tor="2080", stopki_srodkowe=True,
            prad_frac=P.PRAD_ROBOCZY_FRAC, naped_x=None):
    """Lista (element, k [N/mm]) szeregowo od końca frezu do podłoża dla siły w osi os_.

    naped_x pozwala policzyć hybrydę (napęd X inny niż Y)."""
    h = P.RAMIE_H                          # koniec frezu (Z=0) -> oś belki/rzędów kółek X
    e = abs(P.FREZ_Y_OD_BELKI)             # oś frezu przed osią belki
    K = P.K_KOLKO_POM
    Kax = P.K_KOLKO_OSIOWO
    s = P.ROZSTAW_RZEDOW_KOL_X if tor == "2080" else P.ROZSTAW_RZEDOW_KOL_X_2040
    L = P.BELKA_L
    EI_rura_pion = P.E_STAL * i_rury(P.RURA_B, P.RURA_H, P.RURA_T)
    EI_rura_bok = P.E_STAL * i_rury(P.RURA_H, P.RURA_B, P.RURA_T)
    J_tor = (2.2 if tor == "2080" else 1.0) * P.P2040_J
    I_tor_bok = P.P2080_I_SLABA if tor == "2080" else P.P2040_I_SLABA
    I_tor_pion = (5.0 if tor == "2080" else 1.0) * P.P2040_I_MOCNA
    GJ = P.G_STAL * j_rury(P.RURA_B, P.RURA_H, P.RURA_T) + P.G_AL * J_tor
    k_pad_s, _, _ = k_podkladki_scinanie()
    n_stop = 6 if stopki_srodkowe else 4
    Ls = P.PRZESTRZEN_PODPOR_Y
    el = []
    if os_ in ("X", "Y"):
        el.append((f"frez Ø{w.d_trzpien:g} wysięg {w.wysieg:g} (węglik)", k_frezu(w)))
        el.append(("łożyska frezarki + tulejka + obejma [oszac.]", P.K_FREZARKA_BOK))
        el.append(("stół Z bocznie [oszac.]", P.K_STOL_Z_BOK))
    if os_ == "X":
        b = P.BAZA_KOL_X
        el.append((f"wózek X – pochylenie na kółkach (baza {b:g}, ramię {h:.0f})", b**2 * K / h**2))
        # Fx działa na końcu frezu e przed belką, nakrętka X jest SRUBA_X_DY za belką: moment Fx·(e + dy)
        # obraca wózek X wokół pionu; trzymają go tylko kółka osiowo (docs/10 – brakowało do v2)
        ry = e + P.SRUBA_X_DY
        el.append((f"wózek X – obrót wokół pionu (kółka osiowo, baza {b:g}, ramię frez–nakrętka {ry:.0f})",
                   b**2 * Kax / ry**2))
        nx = naped_x or naped
        el.append((f"napęd X: {nx}", k_napedu(nx, "X", prad_frac)))
        el.append(("kółka wózków Y osiowo (8)", 8 * Kax))
        EI = P.E_AL * P.P2040_I_SLABA
        k_s = k_pad_s if stopki_srodkowe else 0.0
        d1 = ugiecie_pod_sila_z_podpora(1.0, Ls, EI, k_s)
        el.append((f"szyny Y 2040 bocznie (2 szt., {Ls:.0f} mm" + (", stopka środkowa)" if stopki_srodkowe else ")"),
                   2 / d1))
        el.append((f"podkładki stóp – ścinanie ({n_stop} szt.)", n_stop * k_pad_s))
    elif os_ == "Y":
        el.append((f"wózek X – przechył (rzędy kółek {s:.1f} mm, tor {tor})", s**2 * Kax / h**2))
        el.append(("wózek X – kółka osiowo (4)", 4 * Kax))
        el.append(("belka – skręcanie (rura + tor)", 4 * GJ / (L * h**2)))
        el.append(("belka – zginanie poziome", 48 * (EI_rura_bok + P.E_AL * I_tor_bok) / L**3))
        el.append((f"wózki Y – pochylenie (baza {P.BAZA_KOL_Y:g})", P.BAZA_KOL_Y**2 * K / h**2))
        el.append((f"napęd Y: {naped}", k_napedu(naped, "Y", prad_frac)))
        el.append((f"podkładki stóp – ścinanie ({n_stop} szt.)", n_stop * k_pad_s))
    else:   # Z
        el.append(("frezarka osiowo / poślizg w obejmie [oszac.]", P.K_FREZARKA_OS))
        el.append(("stół Z (śruba kulowa) [oszac.]", P.K_STOL_Z_OS))
        el.append(("wózek X – kółka promieniowo", 2 * K))
        el.append((f"wózek X – przechył od Fz·e (e = {e:.0f})", s**2 * Kax / e**2))
        el.append(("belka – skręcanie od Fz·e", 4 * GJ / (L * e**2)))
        el.append(("belka – zginanie pionowe", 48 * (EI_rura_pion + P.E_AL * I_tor_pion) / L**3))
        el.append(("wózki Y – pochylenie od Fz·e", P.BAZA_KOL_Y**2 * K / e**2))
        el.append(("wózki Y – kółka promieniowo (4)", 4 * K))
        EI = P.E_AL * P.P2040_I_MOCNA
        k_v = k_podkladki_scisk() if stopki_srodkowe else 0.0
        d1 = ugiecie_pod_sila_z_podpora(1.0, Ls, EI, k_v)
        el.append(("szyny Y 2040 pionowo (2 szt." + (", stopka środkowa)" if stopki_srodkowe else ")"), 2 / d1))
        el.append((f"podkładki stóp – ściskanie ({n_stop})", n_stop * k_podkladki_scisk()))
    return el


def ugiecie_konca(os_, w: Wariant, **kw):
    el = lancuch(os_, w, **kw)
    k = szereg([k for _, k in el])
    F = w.fz if os_ == "Z" else w.fxy
    return F / k, k, el


# ================================================================ 5. luz
LUZ_MECH = {
    "pasek10": [("zęby GT2 na kole 16T", 0.02, 0.05)],
    "pasek6": [("zęby GT2 na kole 20T", 0.05, 0.10)],
    "sruba": [("nakrętka antyluzowa POM", 0.02, 0.05), ("KP08 z pierścieniami", 0.00, 0.02),
              # NS6 = jednoczęściowe aluminiowe sprzęgło nacinane spiralnie (opis produktu, sprawdzone
              # 2026-12-04) – bez luzu z konstrukcji; zostaje poślizg śrub ustalających (docs/10)
              ("sprzęgło spiralne 5×8 (śruby ustalające)", 0.00, 0.01)],
}
TARCIE = {"X": 3.0, "Y": 6.0}   # N, opór toczenia kółek z napięciem wstępnym + łańcuch przewodów [ZMIERZYĆ T-1]


def luz(naped, os_):
    k = k_napedu(naped, os_)
    spr = 2 * TARCIE[os_] / k
    mn = sum(a for _, a, _ in LUZ_MECH[naped])
    mx = sum(b for _, _, b in LUZ_MECH[naped])
    return {"k": k, "sprezysty": spr, "mech_min": mn, "mech_max": mx,
            "suma_min": spr + mn, "suma_max": spr + mx}


def czestotliwosc(naped, os_):
    _, brama, _, _ = masy("pasek" if naped.startswith("pasek") else "sruba")
    m = brama if os_ == "Y" else masa_wozka_x()
    k = k_napedu(naped, os_) * 1000.0   # N/m
    return math.sqrt(k / m) / (2 * math.pi), m


# ================================================================ koszt z BOM
def wczytaj_bom():
    with open(ROOT / "bom" / "bom.csv", encoding="utf-8") as f:
        wiersze = list(csv.DictReader(f, delimiter=";"))
    for w in wiersze:
        w["koszt"] = float(w["cena_opak_usd"]) * int(w["opakowan"])
    return wiersze


def koszt_napedu(naped):
    """Pozycje BOM zależne od napędu (pasek / śruba). pasek6 = pętla, liczona jak pasek10 (odniesienie)."""
    tag = "sruba" if naped == "sruba" else "pasek"
    return sum(w["koszt"] for w in wczytaj_bom() if w["naped"] == tag)


def koszt_hybrydy():
    """Y pasek + X śruba: pasek (bez części X) + śruba X, KFL08, sprzęgło, nakrętka."""
    b = {w["id"]: w["koszt"] for w in wczytaj_bom()}
    return b["NP1"] + b["NP2"] / 2 * 1 + b["NP3"] + b["NP4"] + b["NS2"] + b["NS3"] + b["NS5"] + b["NS6"] + b["NS8"]


# ================================================================ 6. przyczepność
def przyczepnosc(naped=REK):
    _, brama, _, m = masy("pasek" if naped.startswith("pasek") else "sruba")
    out = []
    for mi in P.MI_PODKLADKA:
        for w in WARIANTY:
            N = m * G - w.fz
            out.append({"mi": mi, "wariant": w.nazwa, "F_tarcia": mi * N, "Fxy": w.fxy, "SF": mi * N / w.fxy})
    return out, m


def tryb_ograniczonego_pradu(naped=REK):
    """Prąd Y tak, by 2 silniki utknęły przy 80 % siły poślizgu (μ min) – bez zacisków.

    Zwraca prąd, siłę maks. osi Y, zapas momentu na B i C oraz sztywność napędu Y."""
    _, brama, _, m = masy("pasek" if naped.startswith("pasek") else "sruba")
    mi = P.MI_PODKLADKA[0]
    F_slizg = mi * m * G
    n = 1500.0 / (P.KOLO_PASKA_Z * 2.0) if naped == "pasek10" else 1500.0 / P.SRUBA_SKOK_XY
    T = 0.85 * P.SILNIK_T_TRZYM / (1 + n / 600.0)        # N·m, pełny prąd, przy posuwie 1500 mm/min

    def sila(Tm):
        if naped == "pasek10":
            return Tm / (P.KOLO_PASKA_Z * 2.0 / (2 * math.pi) * 1e-3)
        return Tm * 2 * math.pi * P.SRUBA_SPRAWNOSC / (P.SRUBA_SKOK_XY * 1e-3)

    F_pelny = 2 * sila(T)
    frac = min(1.0, 0.8 * F_slizg / F_pelny)
    a = 0.2   # m/s2
    wyn = {"F_slizg": F_slizg, "F_pelny": F_pelny, "frac": frac, "prad_A": frac * P.SILNIK_I_NOM,
           "F_ogr": F_pelny * frac, "k_Y": k_napedu(naped, "Y", frac), "m": m}
    for w in WARIANTY:
        wyn[f"SF_{w.nazwa[0]}"] = F_pelny * frac / (w.fxy + TARCIE["Y"] + brama * a)
    return wyn


# ================================================================ 7. płaskie Z bez mapy
def zwis_bez_mapy():
    """Zmiana Z końca frezu w polu pracy od ciężaru (statyczna) – czego nie skoryguje jedno Z0."""
    _, brama, _, _ = masy()
    EI = P.E_AL * P.P2040_I_MOCNA
    F = brama * G / 2
    Ls = P.PRZESTRZEN_PODPOR_Y
    bez = ugiecie_pod_sila_z_podpora(F, Ls, EI, 0.0)
    z = ugiecie_pod_sila_z_podpora(F, Ls, EI, k_podkladki_scisk())
    # belka pod wózkiem X (zmienia się z X)
    EIb = P.E_STAL * i_rury(P.RURA_B, P.RURA_H, P.RURA_T) + P.E_AL * 5.0 * P.P2040_I_MOCNA
    Fx = masa_wozka_x() * G
    belka = Fx * P.BELKA_L**3 / (48 * EIb)
    return {"F_na_szyne": F, "szyny_bez_stopki": bez, "szyny_ze_stopka": z, "belka": belka,
            "razem_bez": bez + belka, "razem_ze": z + belka}


# ================================================================ 8. budżet pola
def budzet_pola():
    return {
        "skok_X": P.SKOK_X, "skok_Y": P.SKOK_Y,
        "X": f"{P.POLE_X:g} pole + {abs(P.SONDA_DX):g} offset sondy + 2×{P.MARGINES:g} = {P.SKOK_X:g}",
        "Y": f"{P.POLE_Y:g} pole + {abs(P.SONDA_DY):g} + 2×{P.MARGINES:g} = {P.SKOK_Y:g}",
        "oslona": f"osłona R{P.OSLONA_R:g} nie może najechać na poprzeczkę – to ona wyznacza długość szyn "
                  f"{P.SZYNA_Y_L:g} mm (CAD, cad/out/kolizje.md)",
    }


# ================================================================ decyzja
KANDYDACI = [
    ("pasek10", None, "pasek GT2 10 mm X i Y"),
    ("sruba", None, "śruba Tr8x8 X i Y (jak PR #17)"),
    ("pasek10", "sruba", "hybryda: Y pasek GT2 10, X śruba"),
    ("pasek6", None, "pętla GT2 6 mm (odniesienie)"),
]


def ocena(naped, naped_x, tor="2080", stopki=True, w=WB):
    nx = naped_x or naped
    dx, kx, _ = ugiecie_konca("X", w, naped=naped, naped_x=nx, tor=tor, stopki_srodkowe=stopki)
    dy, ky, _ = ugiecie_konca("Y", w, naped=naped, tor=tor, stopki_srodkowe=stopki)
    dz, kz, _ = ugiecie_konca("Z", w, naped=naped, tor=tor, stopki_srodkowe=stopki)
    lx, ly = luz(nx, "X"), luz(naped, "Y")
    if naped == nx:
        koszt = koszt_napedu(naped)
    else:
        koszt = koszt_hybrydy()
    ugiecie_ok = (max(dx + lx["suma_max"] / 2, dy + ly["suma_max"] / 2) <= P.TOL_XY and dz <= P.TOL_Z)
    luz_min = max(lx["suma_min"], ly["suma_min"])
    luz_max = max(lx["suma_max"], ly["suma_max"])
    luz_stan = "TAK" if luz_max <= P.TOL_LUZ else ("warunkowo – pomiar T-3" if luz_min <= P.TOL_LUZ else "nie")
    # największa siła Fxy, przy której ugięcie + ½ luzu mieści się w TOL_XY (słabsza oś)
    f_dop = min((P.TOL_XY - lx["suma_max"] / 2) * kx, (P.TOL_XY - ly["suma_max"] / 2) * ky)
    return {"dx": dx, "dy": dy, "dz": dz, "kx": kx, "ky": ky, "kz": kz, "luz_x": lx, "luz_y": ly,
            "koszt": koszt, "ugiecie_ok": ugiecie_ok, "luz_stan": luz_stan,
            "ok": ugiecie_ok and luz_stan != "nie", "f_dop": max(0.0, f_dop),
            "mrr_dop_frac": max(0.0, f_dop) / w.fxy}


def decyzja():
    wyn = []
    for naped, nx, opis in KANDYDACI:
        o = ocena(naped, nx)
        o.update(naped=naped, naped_x=nx, opis=opis)
        wyn.append(o)
    dobre = [o for o in wyn if o["ok"]]
    wybor = min(dobre, key=lambda o: o["koszt"]) if dobre else None
    return wyn, wybor


# ================================================================ raport
def f(x, n=3):
    return f"{x:.{n}f}".replace(".", ",")


def raport() -> str:
    L = []
    w = L.append
    w("# 02. Obliczenia – wariant do drewna (wygenerowane)")
    w("")
    w("> Generuje `python calc/mechanika_drewno.py`. Nie edytuj ręcznie – zmień `parametry.py`.")
    w("> **Status: obliczenia na modelach uproszczonych – nic tu nie jest pomiarem.** Założenia "
      "oznaczone [oszac.] / [ZMIERZYĆ T-x] mają test w `docs/06_proba_jednej_osi.md` i `docs/07_co_zmierzyc.md`.")
    w("")
    # 1
    w("## 1. Siły skrawania w drewnie (nie z betonu)")
    w("")
    w("Model energii właściwej: P = u·MRR, Ft = P/v_c, Fxy = Ft·k_szczyt·√(1+(Fr/Ft)²), Fz = 0,5·Fxy. "
      f"u dla drewna przy małych wiórach: {f(U_ZAKRES[0],2)}–{f(U_ZAKRES[1],2)} J/mm³ "
      "(drewno twarde, efekt skali małego frezu) **[ZMIERZYĆ T-4: moc na watomierzu]**. "
      "W betonie u = 2–25 J/mm³ – to dlatego siły z PR #17 (10/30/80 N) nie są tu użyte.")
    w("")
    w("| wariant | opis | MRR [mm³/s] | v_c [m/s] | moc na ostrzu [W] | Fxy [N] | Fz [N] |")
    w("|---|---|---:|---:|---:|---:|---:|")
    for v in WARIANTY:
        w(f"| {v.nazwa} | {v.opis} | {f(v.mrr,1)} | {f(v.vc,1)} | {f(v.moc,1)} | **{f(v.fxy,1)}** | {f(v.fz,1)} |")
    w("")
    w(f"Dalej wymiarujemy na **B ({f(WB.fxy,1)} N)**; C to sprawdzenie, co się dzieje przy błędzie, "
      "a nie stan pracy. Dla porównania: w betonie przyjęto 30 N jako nominał.")
    w("")
    # 2
    m, brama, rama, cal = masy()
    w("## 2. Masy (napęd śrubowy – rekomendacja)")
    w("")
    w("| zespół | kg |")
    w("|---|---:|")
    for k, v in m.items():
        w(f"| (brama) {k} | {f(v,2)} |")
    w(f"| **brama razem** | **{f(brama,2)}** |")
    for k, v in rama.items():
        w(f"| (rama) {k} | {f(v,2)} |")
    w(f"| **maszyna razem (bez balastu)** | **{f(cal,1)}** |")
    w("")
    # 3 łańcuch
    w("## 3. Ugięcie na końcu frezu – pełny łańcuch, wariant B, śruba Tr8x8, tor 2080, 6 stopek")
    w("")
    w(f"Ramię: koniec frezu jest {f(P.RAMIE_H,1)} mm pod osią belki i {f(abs(P.FREZ_Y_OD_BELKI),1)} mm przed nią "
      "(ta sama głowica co w PR #17). Każda siła na końcu frezu daje więc moment na wózku X, belce i wózkach Y – "
      "to te momenty, a nie samo zginanie belki, dominują.")
    w("")
    for os_ in ("X", "Y", "Z"):
        d, k, el = ugiecie_konca(os_, WB, naped=REK)
        F = WB.fz if os_ == "Z" else WB.fxy
        w(f"**Oś {os_}** (F = {f(F,1)} N)")
        w("")
        w("| element | k [N/mm] | ugięcie [mm] | udział |")
        w("|---|---:|---:|---:|")
        for n, kk in sorted(el, key=lambda t: t[1]):
            w(f"| {n} | {f(kk,0)} | {f(F/kk)} | {f(100*(1/kk)/sum(1/q for _, q in el),0)} % |")
        w(f"| **koniec frezu** | **{f(k,0)}** | **{f(d)}** | 100 % |")
        w("")
    # porównanie toru 2040/2080 i stopek
    w("### 3a. Co zmieniono względem PR #17 i dlaczego (ugięcie na końcu frezu, wariant B, śruba Tr8x8)")
    w("")
    w("| konfiguracja | X [mm] | Y [mm] | Z [mm] |")
    w("|---|---:|---:|---:|")
    for tor, st, op in (("2040", False, "tor X 2040, 4 stopki (geometria PR #17)"),
                        ("2040", True, "tor X 2040, 6 stopek"),
                        ("2080", False, "tor X 2080, 4 stopki"),
                        ("2080", True, "**tor X 2080, 6 stopek (rekomendacja)**")):
        o = ocena(REK, None, tor=tor, stopki=st)
        w(f"| {op} | {f(o['dx'])} | {f(o['dy'])} | {f(o['dz'])} |")
    w("")
    w("Tor X 2080 zwiększa rozstaw rzędów kółek wózka X z 61,2 do 101,2 mm – przechył wózka X pod Fy "
      "spada (101,2/61,2)² ≈ 2,7×. Stopka w połowie każdej szyny Y podpiera szynę bocznie (tarcie "
      "podkładki) i pionowo – to także usuwa zwis szyn pod bramą (rozdz. 7).")
    w("")
    # 4 napęd
    w("## 4. Pasek czy śruba – te same założenia")
    w("")
    w("Wspólne: wariant B, tor 2080, 6 stopek, prąd silników "
      f"{100*P.PRAD_ROBOCZY_FRAC:.0f} %, sztywność kątowa silnika 50·T_trzym "
      f"(= {f(P.K_STEP_KAT*P.SILNIK_T_TRZYM,1)} N·m/rad przy 100 %), ten sam łańcuch głowicy. "
      "Koszt = pozycje BOM zależne od napędu (`bom/bom.csv`, kolumna `naped`).")
    w("")
    w("Sztywność napędu jednej strony (elementy szeregowo):")
    w("")
    w("| napęd | oś | elementy (k [N/mm]) | k napędu osi [N/mm] |")
    w("|---|---|---|---:|")
    for naped in ("pasek10", "pasek6", "sruba"):
        for os_ in ("X", "Y"):
            el, n = elementy_napedu(naped, os_)
            w(f"| {naped} | {os_} | " + "; ".join(f"{a} {f(b,0)}" for a, b in el)
              + f" | {f(k_napedu(naped, os_),0)}" + (" (2 strony)" if n == 2 else "") + " |")
    w("")
    wyn, wybor = decyzja()
    w("| konstrukcja | X na końcu frezu [mm] | Y [mm] | Z [mm] | luz X [mm] | luz Y [mm] | X+½luzu / Y+½luzu [mm] | ugięcie w tol.? | luz w tol.? | maks. Fxy w tol. [N] | koszt napędu [USD] |")
    w("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for o in wyn:
        lx, ly = o["luz_x"], o["luz_y"]
        w(f"| {o['opis']} | {f(o['dx'])} | {f(o['dy'])} | {f(o['dz'])} | "
          f"{f(lx['suma_min'],2)}–{f(lx['suma_max'],2)} | {f(ly['suma_min'],2)}–{f(ly['suma_max'],2)} | "
          f"{f(o['dx']+lx['suma_max']/2,2)} / {f(o['dy']+ly['suma_max']/2,2)} | "
          f"{'TAK' if o['ugiecie_ok'] else 'nie'} | {o['luz_stan']} | {f(o['f_dop'],1)} | {f(o['koszt'],2)} |")
    w("")
    w(f"Kryterium (parametry.py): ugięcie + ½ luzu ≤ {f(P.TOL_XY,2)} mm w X i Y, ugięcie Z ≤ {f(P.TOL_Z,2)} mm, "
      f"luz ≤ {f(P.TOL_LUZ,2)} mm. Luz = mechaniczny (zakres katalogowy) + sprężysty 2·F_tarcia/k_napędu "
      f"(F_tarcia X {f(TARCIE['X'],0)} N, Y {f(TARCIE['Y'],0)} N **[ZMIERZYĆ T-1]**). "
      "„Maks. Fxy w tol.” – największa siła na końcu frezu, przy której słabsza oś mieści się w tolerancji; "
      f"siła rośnie liniowo z MRR, więc to także limit wydajności (B = {f(WB.fxy,1)} N).")
    w("")
    # wrażliwość paska
    w("Wrażliwość paska na niepewny EA (wariant B, oś X, która jest słabsza):")
    w("")
    w("| EA GT2 10 [kN] | k napędu X [N/mm] | X na końcu frezu [mm] | luz X max [mm] |")
    w("|---:|---:|---:|---:|")
    ea0 = P.EA_PASEK_GT2_10
    for ea in (P.EA_PASEK_GT2_10_ZAKRES[0], ea0, P.EA_PASEK_GT2_10_ZAKRES[1]):
        P.EA_PASEK_GT2_10 = ea
        o = ocena("pasek10", None)
        w(f"| {f(ea/1e3,0)} | {f(k_napedu('pasek10','X'),0)} | {f(o['dx'])} | {f(o['luz_x']['suma_max'],3)} |")
    P.EA_PASEK_GT2_10 = ea0
    w("")
    w("Częstotliwość własna osi (napęd jako sprężyna, masa wózka/bramy) i ugięcie od przyspieszenia 200 mm/s²:")
    w("")
    w("| napęd | oś | masa [kg] | k [N/mm] | f₀ [Hz] | m·a/k [mm] |")
    w("|---|---|---:|---:|---:|---:|")
    for naped in ("pasek10", "sruba"):
        for os_ in ("X", "Y"):
            fn, mm = czestotliwosc(naped, os_)
            k = k_napedu(naped, os_)
            w(f"| {naped} | {os_} | {f(mm,1)} | {f(k,0)} | {f(fn,0)} | {f(mm*0.2/k,3)} |")
    w("")
    if wybor:
        w(f"**Wynik: {wybor['opis']}** – najtańsza konstrukcja, której ugięcie na końcu frezu mieści się "
          f"w tolerancji przy B (koszt napędu {f(wybor['koszt'],2)} USD; luz: {wybor['luz_stan']}).")
    else:
        w("**Wynik: żadna konstrukcja nie mieści się w tolerancji przy wariancie B – zmniejszyć B.**")
    w("")
    pas = next(o for o in wyn if o["naped"] == "pasek10" and o["naped_x"] is None)
    sr = next(o for o in wyn if o["naped"] == "sruba")
    w("Co to znaczy w praktyce:")
    w("")
    w(f"- **Pasek GT2 10 mm (stały, silnik na wózku jak w LowRider V4)** jest ~1,5× sztywniejszy od pętli "
      f"GT2 6 mm z PR #17, ale napęd jest i tak najsłabszym ogniwem łańcucha (rozdz. 3). W B ugięcie na końcu frezu "
      f"{f(pas['dx'],2)} mm (X) przekracza tolerancję już bez luzu; mieści się do Fxy ≈ {f(pas['f_dop'],1)} N, czyli "
      f"~{f(100*pas['mrr_dop_frac'],0)} % wydajności B. Luz sprężysty od tarcia kółek (2·F/k) jest przy pasku "
      "porównywalny z tolerancją sam w sobie – to on, a nie ugięcie, psuje napisy przy zmianie kierunku.")
    w(f"- **Śruba Tr8x8** mieści B (X {f(sr['dx'],2)}, Y {f(sr['dy'],2)} mm), dopuszcza do ~{f(sr['f_dop'],0)} N, "
      f"a luz zależy głównie od nakrętki antyluzowej – "
      + (f"zakres katalogowy ({f(sr['luz_x']['suma_max'],2)} mm) mieści się w {f(P.TOL_LUZ,2)} mm, ale zapas jest mały; "
         if sr['luz_x']['suma_max'] <= P.TOL_LUZ else
         f"zakres katalogowy przekracza {f(P.TOL_LUZ,2)} mm tylko w najgorszym przypadku; ")
      + "stąd pomiar T-3 przed dalszym montażem. "
      f"Kosztuje {f(sr['koszt']-pas['koszt'],0)} USD więcej niż pasek. Zapas siły w B tylko "
      f"{f(100 * (sr['mrr_dop_frac'] - 1), 0)} % – niepewność i ulepszenia: docs/10.")
    w("- **Hybryda** (Y pasek, X śruba) nie pomaga: oś Y z paskiem nadal przekracza tolerancję.")
    w("- W A (napisy) obie konstrukcje uginają się o setne części milimetra – różnicę robi luz, nie ugięcie.")
    w("- Wariant C jest błędem (sęk, tępy frez, zły CAM): pasek ugina się ~1 mm, śruba ~0,45 mm. "
      "Przed C chroni ograniczenie posuwu/głębokości w CAM i tryb ograniczonego prądu (rozdz. 5).")
    w("")
    w("Wariant C dla pełnego obrazu:")
    w("")
    w("| konstrukcja | X [mm] | Y [mm] | Z [mm] |")
    w("|---|---:|---:|---:|")
    for naped, nx, opis in KANDYDACI[:3]:
        o = ocena(naped, nx, w=WARIANTY[2])
        w(f"| {opis} | {f(o['dx'])} | {f(o['dy'])} | {f(o['dz'])} |")
    w("")
    # 5 przyczepność
    prz, mm = przyczepnosc()
    w("## 5. Rama na blacie bez rysowania – przyczepność")
    w("")
    w(f"Masa maszyny {f(mm,1)} kg, bez balastu. Pod 6 stopkami podkładki gumowe/silikonowe "
      f"Ø{P.PODKLADKA_D:g} (nie rysują, nie zostawiają śladu na lakierze – sprawdzić na kawałku tego samego blatu). "
      f"μ zakładane {', '.join(f(x,1) for x in P.MI_PODKLADKA)} **[ZMIERZYĆ T-2 waga hakowa]**.")
    w("")
    w("| μ | wariant | siła tarcia [N] | Fxy [N] | zapas SF |")
    w("|---:|---|---:|---:|---:|")
    for r in prz:
        w(f"| {f(r['mi'],1)} | {r['wariant']} | {f(r['F_tarcia'],1)} | {f(r['Fxy'],1)} | {f(r['SF'],1)} |")
    w("")
    t = tryb_ograniczonego_pradu()
    w("Silniki mogą przesunąć ramę przy kolizji (frez w zacisk): przy pełnym prądzie oś Y pcha "
      f"{f(t['F_pelny'],0)} N, a rama zsuwa się przy {f(t['F_slizg'],0)} N (μ = {f(P.MI_PODKLADKA[0],1)}). Dwa tryby:")
    w("")
    w(f"- **bez zacisków (gotowy blat)**: prąd Y = {f(100*t['frac'],0)} % ({f(t['prad_A'],2)} A) – oś utknie przy "
      f"{f(t['F_ogr'],0)} N, zanim rama się zsunie. Zapas siły na pracę: A {f(t['SF_A'],1)}, B {f(t['SF_B'],1)}, "
      f"C {f(t['SF_C'],1)}. Sztywność napędu Y spada do {f(t['k_Y'],0)} N/mm (z {f(k_napedu(REK,'Y'),0)}) – "
      "uwzględnione niżej. Dozwolone A i B; C kończy się utknięciem osi, nie przesunięciem ramy;")
    o_lim = ocena(REK, None)
    d_lim, _, _ = ugiecie_konca("Y", WB, naped=REK, prad_frac=t["frac"])
    w(f"  ugięcie Y na końcu frezu w B przy ograniczonym prądzie: {f(d_lim)} mm (pełny prąd {f(o_lim['dy'])} mm);")
    w(f"  oś X (jeden silnik) – ten sam limit siły: prąd X = {f(100*min(1.0, 2*t['frac']),0)} %. "
      "Przy tak małym prądzie krzywa momentu nie jest liniowa – siłę utknięcia trzeba zmierzyć wagą hakową "
      "(**[ZMIERZYĆ T-1]**) i dopiero wtedy ustawić prąd;")
    w("- **z zaciskami (płyta ofiarna / duża płyta)**: 2 ściski stolarskie z miękkimi nakładkami przez "
      "poprzeczki do krawędzi płyty – pełny prąd, wszystkie warianty.")
    w("")
    w("Materiał: na płycie ofiarnej MDF (taśma malarska + klej CA na obu powierzchniach), rama stoi na tej "
      "samej płycie → rama i materiał tworzą jedną całość, blat nie ma kontaktu z frezem. "
      "Przy pracy na dużej płycie rama stoi wprost na materiale.")
    w("")
    # 6 zwis
    z = zwis_bez_mapy()
    w("## 6. Proste Z na płaskim drewnie – czy wystarczy jedno Z0?")
    w("")
    w("Jedno Z0 (krążek) koryguje stałą wysokość, ale nie to, co zmienia się z położeniem bramy:")
    w("")
    w("| źródło | bez stopek środkowych [mm] | ze stopkami środkowymi [mm] |")
    w("|---|---:|---:|")
    w(f"| zwis szyn Y pod bramą ({f(z['F_na_szyne'],0)} N/szynę), zmiana wzdłuż Y | {f(z['szyny_bez_stopki'])} | {f(z['szyny_ze_stopka'])} |")
    w(f"| zwis belki pod wózkiem X, zmiana wzdłuż X | {f(z['belka'])} | {f(z['belka'])} |")
    w(f"| **razem (najgorzej)** | **{f(z['razem_bez'])}** | **{f(z['razem_ze'])}** |")
    w("")
    w(f"Tolerancja Z = {f(P.TOL_Z,2)} mm. Bez stopek środkowych samo ugięcie ramy przekracza "
      "tolerancję i płaskie Z wymagałoby mapy. Ze stopkami środkowymi (dokręconymi do kontaktu, "
      "procedura w docs/04) zostaje płaskość samej płyty – sprawdzana testem 5 punktów krążkiem "
      "(docs/04). Jeśli rozrzut > tolerancji → opcjonalna mapa sondą wychylną.")
    w("")
    # 7 pole
    bp = budzet_pola()
    w("## 7. Budżet pola pracy")
    w("")
    w(f"- X: {bp['X']} mm skoku narzędzia; Y: {bp['Y']} mm.")
    w(f"- {bp['oslona']}.")
    w("- Geometria ramy i głowicy jest ta sama co w PR #17, więc pole 400 × 600 jest osiągalne "
      "dla frezu i dla sondy; sprawdzenie modelem 3D z torem 2080, napędem śrubowym, stopkami "
      "środkowymi, osłoną i sondą (36 położeń, bez kolizji): `cad/out/kolizje.md` i "
      "`docs/03_mocowanie_i_pole.md`.")
    w("")
    return "\n".join(L) + "\n"


def main():
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "02_obliczenia.md").write_text(raport(), encoding="utf-8")
    wyn, wybor = decyzja()
    for o in wyn:
        print(f"{o['opis']:40s} X {o['dx']:.3f} Y {o['dy']:.3f} Z {o['dz']:.3f} luz X {o['luz_x']['suma_max']:.3f} "
              f"Y {o['luz_y']['suma_max']:.3f} koszt {o['koszt']:.2f} {'OK' if o['ok'] else '--'}")
    print("wybór:", wybor["opis"] if wybor else "brak")


if __name__ == "__main__":
    main()
