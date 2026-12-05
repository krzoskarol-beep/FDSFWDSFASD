"""Obliczenia mechaniczne prototypu grawerki do betonu.

Uruchomienie:  python calc/mechanika.py   (z katalogu cnc-beton)
Wynik:         docs/02_obliczenia.md  (nadpisywany; nie edytuj ręcznie)

Każda liczba w raporcie pochodzi z funkcji poniżej. Założenia, których nie da
się policzyć (siły skrawania, sztywność kółek POM, tarcie na zapylonym betonie),
są jawnie oznaczone jako DO WERYFIKACJI i mają przypisany test fizyczny.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import parametry as P  # noqa: E402
import geometria as GE  # noqa: E402  (jedno źródło wymiarów: te same rozpiętości co CAD i DXF)

G = 9.81


# =============================================================== wzory podstawowe
def ugiecie_belki_srodek(F, L, E, I):
    """Belka swobodnie podparta, siła skupiona w środku: F L^3 / (48 E I)."""
    return F * L**3 / (48.0 * E * I)


def ugiecie_belki_x(F, L, E, I, a):
    """Belka swobodnie podparta, siła w odległości a od podpory; ugięcie pod siłą."""
    b = L - a
    return F * a**2 * b**2 / (3.0 * E * I * L)


def j_rury_cienkosciennej(b, h, t):
    """Stała skręcania przekroju zamkniętego (Bredt): 4 Am^2 t / s."""
    am = (b - t) * (h - t)
    s = 2.0 * ((b - t) + (h - t))
    return 4.0 * am**2 * t / s


def i_rury(b, h, t):
    """Moment bezwładności prostokątnej rury, zginanie w kierunku h."""
    return (b * h**3 - (b - 2 * t) * (h - 2 * t) ** 3) / 12.0


def pole_rury(b, h, t):
    return b * h - (b - 2 * t) * (h - 2 * t)


def moment_sruby(F, skok, sprawnosc):
    """Moment potrzebny do pchania siłą F przez śrubę: F*p/(2*pi*eta) [N*mm]."""
    return F * skok / (2.0 * math.pi * sprawnosc)


def sila_ze_sruby(T_Nmm, skok, sprawnosc):
    return T_Nmm * 2.0 * math.pi * sprawnosc / skok


def moment_silnika_dostepny(n_obr_min, t_trzym=P.SILNIK_T_TRZYM, prad_frac=1.0):
    """Przybliżona krzywa momentu wyrwania 17HS19-2004S1 przy 24 V, mikrokrok.

    Model T(n) = 0,85*T_trzym / (1 + n/600). Typowe krzywe tego silnika przy 24 V
    dają ~0,45-0,5 N*m do ~200 obr/min i ~0,25 N*m przy ~600 obr/min.
    To jest PRZYBLIŻENIE – zweryfikować testem T-M4 (pomiar siły zatrzymania).
    """
    return 0.85 * t_trzym * prad_frac / (1.0 + n_obr_min / 600.0)


def predkosc_krytyczna_sruby(d_rdzen, L, wsp_podparcia=math.pi):
    """Pierwsza częstość giętna pręta (obr/min). wsp=pi: podparcie-podparcie."""
    E = P.E_STAL * 1e6           # Pa
    I = math.pi * (d_rdzen * 1e-3) ** 4 / 64
    A = math.pi * (d_rdzen * 1e-3) ** 2 / 4
    rho = 7850.0
    Lm = L * 1e-3
    f = (wsp_podparcia**2 / (2 * math.pi * Lm**2)) * math.sqrt(E * I / (rho * A))
    return f * 60.0


# =============================================================== siły skrawania
@dataclass
class Wariant:
    nazwa: str
    fxy: float   # wypadkowa pozioma na końcu frezu [N]
    fz: float    # siła pionowa (narzędzie pcha beton w dół -> reakcja unosi maszynę) [N]
    opis: str


WARIANTY = [
    Wariant("A lekki", 10.0, 5.0, "płytki przejazd 0,3 mm, ostre narzędzie, gładki beton"),
    Wariant("B nominalny", 30.0, 30.0, "przejazd 0,5 mm, fi 6 mm, 600 mm/min, typowy beton"),
    Wariant("C ciężki", 80.0, 60.0, "trafienie w twarde kruszywo / tępe narzędzie / zbyt głęboki przejazd"),
]


def sily_z_energii(glebokosc=0.5, szerokosc=6.0, posuw_mm_min=600.0, d_narz=6.0,
                   obroty=25000.0, u_J_mm3=(2.0, 8.0, 25.0), k_radialna=1.0):
    """Szacunek sił z energii właściwej skrawania/szlifowania betonu.

    u (J/mm3): 2 – cięcie piłą diamentową; 8 – szlifowanie frezem trzpieniowym
    (efekt skali); 25 – pesymistycznie (tępe ziarno, kruszywo granitowe).
    Ft = P / v_c;  Fxy ~ Ft*sqrt(1+k^2) (k = Fr/Ft, przyjęte 1).
    """
    mrr = glebokosc * szerokosc * posuw_mm_min / 60.0       # mm3/s
    vc = math.pi * d_narz * 1e-3 * obroty / 60.0            # m/s
    out = []
    for u in u_J_mm3:
        moc = mrr * u                                        # W
        ft = moc / vc
        out.append({"u": u, "mrr": mrr, "vc": vc, "moc_W": moc, "Ft": ft,
                    "Fxy": ft * math.sqrt(1 + k_radialna**2)})
    return out


# =============================================================== masy
def masy():
    rura_kg = pole_rury(P.RURA_B, P.RURA_H, P.RURA_T) * P.BELKA_L * P.RHO_STAL
    tor_kg = (P.P2080_KG_M if P.TOR_X_PROFIL == "2080" else P.P2040_KG_M) * P.TOR_X_L / 1000
    plyta_y = P.PLYTA_Y[0] * P.PLYTA_Y[1] * P.GRUBOSC_PLYTY * P.RHO_AL
    plyta_x = P.PLYTA_X[0] * P.PLYTA_X[1] * P.GRUBOSC_PLYTY * P.RHO_AL
    m = {
        "rura belki": rura_kg,
        f"tor X ({P.TOR_X_PROFIL})": tor_kg,
        "płyty wózków Y (2 szt.)": 2 * plyta_y,
        "płyta wózka X": plyta_x,
        "kółka, kątowniki, śruby": 0.8,
        "stół Z SFU1605 100 mm": 1.7,
        "silniki X i Z": 2 * 0.36,
        "śruba X Tr8 + nakrętka": 0.35,
        "frezarka Makita RT0701C (bez podstawy)": 1.6,
        "uchwyt 65 mm + osłona z odciągiem": 0.6,
        "sonda": 0.15,
    }
    brama = sum(m.values())
    rama = {
        "szyny Y 2040 (2 szt.)": 2 * P.P2040_KG_M * P.SZYNA_Y_L / 1000,
        "poprzeczki 2040 (2 szt.)": 2 * P.P2040_KG_M * P.POPRZECZKA_L / 1000,
        "płyty narożne (4 szt.)": 4 * P.PLYTA_NAROZNA[0] * P.PLYTA_NAROZNA[1] * P.GRUBOSC_PLYTY * P.RHO_AL,
        "śruby Y + silniki Y + KP08": 2 * (0.40 + 0.36 + 0.05),
        "stopki M10 (4 szt.)": 4 * 0.12,
        **({"stopki środkowe M10 + wsporniki 2\" (2 szt.)": 2 * (0.12 + 0.06)} if P.STOPKI_SRODKOWE else {}),
        "skrzynka elektroniki": 1.4,
    }
    return m, brama, rama, brama + sum(rama.values())


def rozpietosc_szyny_y():
    """Rozpiętość szyny Y między podporami: osie poprzeczek, a ze stopkami środkowymi (K1) – połowa (stopka pod
    osią szyny w Y = 0). Belka swobodnie podparta na połowie – zachowawczo (ciągła byłaby sztywniejsza)."""
    return P.PRZESTRZEN_PODPOR_Y / 2 if P.STOPKI_SRODKOWE else P.PRZESTRZEN_PODPOR_Y


# =============================================================== brama
def warianty_belki():
    """Ugięcie końca frezu w Y od siły Fy (nominalnej) dla trzech konstrukcji belki.

    Składniki: (1) skręcanie belki momentem Fy*h, (2) zginanie poziome belki,
    (3) pochylenie wózków Y na kółkach POM (moment z belki przenoszony na parę kółek
    o rozstawie BAZA_KOL_Y).
    """
    F = WARIANTY[1].fxy
    h = P.RAMIE_H
    L = P.BELKA_L
    T = F * h
    # pochylenie wózków Y: każdy koniec przenosi T/2, para sił na kółkach = (T/2)/baza
    sila_kolka = (T / 2) / P.BAZA_KOL_Y
    kat_wozka = 2 * (sila_kolka / P.K_KOLKO_POM) / P.BAZA_KOL_Y
    d_wozki = kat_wozka * h

    rura_J = j_rury_cienkosciennej(P.RURA_B, P.RURA_H, P.RURA_T)
    rura_I_bok = i_rury(P.RURA_H, P.RURA_B, P.RURA_T)   # zginanie poziome (25,4 mm w kierunku Y)
    kandydaci = {
        "2040 sama": (P.G_AL * P.P2040_J, P.E_AL * P.P2040_I_SLABA, 1.0),
        "2080 (oszacowanie)": (P.G_AL * 2.2 * P.P2040_J, P.E_AL * 2.0 * P.P2040_I_SLABA, 2.0),
        "rura stal 1x2 14ga + 2040": (P.G_STAL * rura_J + P.G_AL * P.P2040_J,
                                       P.E_STAL * rura_I_bok + P.E_AL * P.P2040_I_SLABA, 3.0),
        "rura stal 1x2 14ga + 2080 (baza)": (P.G_STAL * rura_J + P.G_AL * 2.2 * P.P2040_J,
                                              P.E_STAL * rura_I_bok + P.E_AL * P.P2080_I_SLABA, 4.0),
    }
    wyniki = []
    for nazwa, (GJ, EI, _) in kandydaci.items():
        kat = (T / 2) * (L / 2) / GJ
        d_skret = kat * h
        d_zgin = ugiecie_belki_srodek(F, L, 1.0, EI)
        wyniki.append({
            "belka": nazwa, "GJ": GJ, "EI": EI,
            "d_skret": d_skret, "d_zgin": d_zgin, "d_wozki": d_wozki,
            "suma": d_skret + d_zgin + d_wozki,
        })
    return wyniki, {"T": T, "h": h, "rura_J": rura_J, "rura_I_bok": rura_I_bok,
                    "kat_wozka": kat_wozka}


def sztywnosc_z():
    """Podatność w Z na końcu frezu (siła Fz) – wpływa wprost na głębokość."""
    L = P.BELKA_L
    rura_I_pion = i_rury(P.RURA_B, P.RURA_H, P.RURA_T)
    k_belka = 48 * (P.E_STAL * rura_I_pion + P.E_AL * P.P2040_I_MOCNA) / L**3
    k_szyny = 2 * 48 * P.E_AL * P.P2040_I_MOCNA / rozpietosc_szyny_y()**3
    k_kolka_y = 4 * P.K_KOLKO_POM          # 4 kółka (po 2 na stronę) przenoszą Fz
    k_kolka_x = 2 * P.K_KOLKO_POM
    k_z_os = 50e3                          # stół SFU1605 + łożysko stałe (oszacowanie)
    k_uchwyt = 3000.0                      # uchwyt 65 mm + łożyska frezarki (oszacowanie)
    elementy = {
        "belka (zginanie pionowe)": k_belka,
        f"szyny Y 2040 (2 szt., rozpiętość między podporami {rozpietosc_szyny_y():.0f})": k_szyny,
        "kółka wózków Y": k_kolka_y,
        "kółka wózka X": k_kolka_x,
        "oś Z (śruba kulowa, prowadnice)": k_z_os,
        "uchwyt frezarki i jej łożyska": k_uchwyt,
    }
    k_total = 1.0 / sum(1.0 / k for k in elementy.values())
    return elementy, k_total


# =============================================================== napęd XY
def pasek_vs_sruba():
    """Ugięcie osi pod siłą nominalną i ciężką: pasek GT2 6 mm vs śruba Tr8x8."""
    out = []
    L_y = P.SKOK_Y + 150          # długość czynna pętli paska Y (między kołami)
    L_x = P.SKOK_X + 100
    # śruba: najgorszy przypadek – nakrętka przy łożysku luźnym, rdzeń pracuje na całej rozpiętości podpór (CAD)
    Ls = {"Y (2 napędy)": GE.ROZPIETOSC_SRUBY_Y, "X (1 napęd)": GE.ROZPIETOSC_SRUBY_X}
    for os_, L, n_nap in (("Y (2 napędy)", L_y, 2), ("X (1 napęd)", L_x, 1)):
        # pasek: k = EA*(1/L1 + 1/L2), minimum w środku L1=L2=L/2
        k_pasek = n_nap * P.EA_PASEK_GT2_6 * (2 / (L / 2))
        # śruba: rdzeń stalowy szeregowo z nakrętką POM i łożyskiem
        A = math.pi * P.SRUBA_D_RDZEN**2 / 4
        k_rdzen = P.E_STAL * A / Ls[os_]
        k_sruba = n_nap / (1 / k_rdzen + 1 / P.K_NAKRETKA_POM)
        for w in WARIANTY:
            out.append({
                "os": os_, "wariant": w.nazwa, "F": w.fxy,
                "pasek_k": k_pasek, "pasek_d": w.fxy / k_pasek,
                "sruba_k": k_sruba, "sruba_d": w.fxy / k_sruba,
            })
    return out


def luzy():
    """Budżet luzów (wartości katalogowe/typowe, mm)."""
    return [
        ("nakrętka Tr8 antyluzowa (sprężyna)", 0.02, 0.05),
        ("nakrętka Tr8 mosiężna bez kasowania", 0.10, 0.25),
        ("łożysko KP08 bez docisku osiowego", 0.03, 0.10),
        ("KP08 + 2 pierścienie zaciskowe (docisk)", 0.00, 0.02),
        ("sprzęgło kłowe/spiralne 5x8", 0.00, 0.03),
        ("pasek GT2 + koło 20T (luz zęba)", 0.05, 0.10),
        ("SFU1605 (oś Z, klasa C7)", 0.01, 0.03),
    ]


def opadanie_z():
    """Przegląd W6: czy oś Z (śruba kulowa SFU1605 – odwracalna) opadnie po zaniku zasilania / E-stopie.

    Zwraca dict: ciężar, moment cofający (min/maks.), moment zaczepowy silnika bez prądu, masę zastępczą (masa +
    bezwładność wirnika i śruby sprowadzona na oś), i opadanie dla trzech układów:
      A – bez hamulca (zanik zasilania): opada, jeśli moment cofający > zaczepowy (całe 100 mm do dołu),
      B – hamulec rozwierny zasilany z tego samego 24 V: swobodny ruch przez czas zadziałania hamulca,
      C – cewka hamulca przez styk przekaźnika z cewką 230 V AC: hamulec zaczyna działać przed zanikiem 24 V
          (sterownik nadal trzyma silnik) – opadanie tylko, gdy odpad + zadziałanie > podtrzymanie 24 V.
    E-stop (bez zaniku sieci): sterowniki silników zostają zasilone i trzymają (grblHAL), hamulec dodatkowo – 0 mm.
    Wszystko oszacowanie zachowawcze (bez tarcia prowadnic, bez momentu zaczepowego w B i C) – NIEZWERYFIKOWANE, T-Z1.
    """
    m_z = 1.6 + 0.6 + 0.15 + 0.6 + P.M_WOZKA_STOLU_Z          # frezarka, uchwyt+osłona, sonda, płytka, wózek stołu
    W = m_z * G
    p = P.SRUBA_Z_SKOK * 1e-3
    T_cof = [W * p * eta / (2 * math.pi) for eta in P.SRUBA_Z_SPRAWNOSC_WSTECZ]
    J_sruby = 0.5 * (7850 * math.pi * 0.008**2 * 0.15) * 0.008**2      # SFU1605 ~150 mm w stole
    m_zast = m_z + (P.SILNIK_J_WIRNIK + J_sruby) * (2 * math.pi / p) ** 2
    a = W / m_zast                                                   # bez tarcia i zaczepu – zachowawczo
    A_opada = T_cof[1] > P.SILNIK_T_ZACZEP[0]
    tB = P.T_HAMULCA_ZAL[1]
    sB = 0.5 * a * tB**2 * 1000
    tC = max(0.0, P.T_ODPADU_PRZEKAZNIKA_AC + P.T_HAMULCA_ZAL[1] - P.T_PODTRZYMANIA_24V)
    sC = 0.5 * a * tC**2 * 1000
    # D: C + przeciwwaga o stałej sile i masa wyważająca; przed regulacją niewyważenie w dół = W − F_min
    F_min = P.PRZECIWWAGA_N * (1 - P.PRZECIWWAGA_TOL)
    F_max = P.PRZECIWWAGA_N * (1 + P.PRZECIWWAGA_TOL)
    trym_potrzebny = max(0.0, (F_max - W) / G)              # kg masy wyważającej dla najsilniejszej sprężyny
    dF_przed = max(0.0, W - F_min)                          # najsłabsza sprężyna: zostaje ciężar w dół (bez trymu)
    # masę można tylko dodać: sprężyna słabsza od ciężaru zostawia W − F w dół (najgorzej W − F_min) – to się liczy
    dF_po = max(P.WYWAZENIE_TOL_N, dF_przed)
    sD_przed = 0.5 * (dF_przed / m_zast) * tC**2 * 1000
    sD = 0.5 * (dF_po / m_zast) * tC**2 * 1000
    F_zaczep_min = 2 * math.pi * P.SILNIK_T_ZACZEP[0] / p   # siła na osi, którą trzyma sam zaczep (bez sprawności)
    return {"m_z": m_z, "W": W, "T_cof": T_cof, "T_zaczep": P.SILNIK_T_ZACZEP, "m_zast": m_zast, "a": a,
            "A_opada": A_opada, "sB": sB, "tB": tB, "sC": sC, "tC": tC,
            "SF_hamulca": P.HAMULEC_Z_T / T_cof[1], "SF_trzym": P.SILNIK_Z_T_TRZYM / T_cof[1],
            "hamulec_potrzebny": A_opada, "C_ok": sC <= P.OPADANIE_Z_MAX,
            "F_min": F_min, "F_max": F_max, "trym_kg": trym_potrzebny, "trym_ok": trym_potrzebny <= P.TRYM_MAKS_KG,
            "dF_przed": dF_przed, "sD_przed": sD_przed, "dF_po": dF_po, "sD": sD, "D_ok": sD <= P.OPADANIE_Z_MAX,
            "F_zaczep_min": F_zaczep_min, "dF_trym": P.WYWAZENIE_TOL_N,
            "sD_trym": 0.5 * (P.WYWAZENIE_TOL_N / m_zast) * tC**2 * 1000,
            "podnosi_bez_frezarki": F_max - (W - 1.6 * G)}


def momenty_silnikow():
    """Wymagany vs dostępny moment dla każdej osi; Y – dwa silniki."""
    m_kom, brama, rama, calosc = masy()
    m_wozek_x = 1.7 + 0.36 + 1.6 + 0.6 + 0.15 + 0.6      # Z, silnik Z, frezarka, uchwyt, sonda, płyta
    a = 200.0                    # mm/s2 przyspieszenie robocze
    tarcie_kolek = 5.0           # N, opór toczenia 4 kółek z napięciem wstępnym
    posuw_rob = 600.0            # mm/min
    posuw_szybki = 3000.0
    out = []
    for os_, m, n_sil in (("X", m_wozek_x, 1), ("Y", brama, 2)):
        for w in WARIANTY:
            F = (w.fxy + tarcie_kolek + m * a * 1e-3) / n_sil
            T_wym = moment_sruby(F, P.SRUBA_SKOK_XY, P.SRUBA_SPRAWNOSC) / 1000  # N*m
            n = posuw_rob / P.SRUBA_SKOK_XY
            T_dost = moment_silnika_dostepny(n)
            out.append({"os": os_, "wariant": w.nazwa, "F_na_silnik": F, "obr": n,
                        "T_wym": T_wym, "T_dost": T_dost, "SF": T_dost / T_wym})
        F = (tarcie_kolek + m * a * 1e-3) / n_sil
        n = posuw_szybki / P.SRUBA_SKOK_XY
        T_wym = moment_sruby(F, P.SRUBA_SKOK_XY, P.SRUBA_SPRAWNOSC) / 1000
        out.append({"os": os_, "wariant": "przejazd 3000 mm/min", "F_na_silnik": F, "obr": n,
                    "T_wym": T_wym, "T_dost": moment_silnika_dostepny(n),
                    "SF": moment_silnika_dostepny(n) / T_wym})
    # Z: ciężar zespołu + Fz (ciężki) przy podnoszeniu
    m_z = 1.6 + 0.6 + 0.15 + 0.6
    for w in WARIANTY:
        F = m_z * G + w.fz
        T_wym = moment_sruby(F, P.SRUBA_Z_SKOK, P.SRUBA_Z_SPRAWNOSC) / 1000
        n = 300.0 / P.SRUBA_Z_SKOK
        out.append({"os": "Z", "wariant": w.nazwa, "F_na_silnik": F, "obr": n,
                    "T_wym": T_wym, "T_dost": moment_silnika_dostepny(n),
                    "SF": moment_silnika_dostepny(n) / T_wym})
    # dla porównania: NEMA17 z paskiem GT2 20T (r = 6,37 mm) w Y przy wariancie C
    r = 20 * 2 / (2 * math.pi)
    F = (WARIANTY[2].fxy + tarcie_kolek) / 2
    T_pasek = F * r / 1000
    n_pasek = posuw_rob / 40.0
    porownanie = {"T_pasek_C": T_pasek, "T_dost": moment_silnika_dostepny(n_pasek),
                  "SF": moment_silnika_dostepny(n_pasek) / T_pasek}
    return out, porownanie


def przekoszenie():
    """Kąt przekoszenia bramy, gdy wózek X jest przy jednej szynie."""
    F = WARIANTY[1].fxy
    S = P.ROZSTAW_SZYN
    x_frac = 0.9       # 90 % siły na bliższy napęd
    A = math.pi * P.SRUBA_D_RDZEN**2 / 4
    k_sruba = 1 / (1 / (P.E_STAL * A / GE.ROZPIETOSC_SRUBY_Y) + 1 / P.K_NAKRETKA_POM)
    L = P.SKOK_Y + 150
    k_pasek = P.EA_PASEK_GT2_6 * (2 / (L / 2))
    wyn = {}
    for nazwa, k in (("śruba Tr8x8", k_sruba), ("pasek GT2 6 mm", k_pasek)):
        d1 = F * x_frac / k
        d2 = F * (1 - x_frac) / k
        kat = (d1 - d2) / S
        wyn[nazwa] = {"d1": d1, "d2": d2, "kat_rad": kat, "kat_mm_na_m": kat * 1000}
    # bazowanie: dwie krańcówki Y, powtarzalność mikrołącznika 0,02-0,05 mm
    wyn["prostokątność po bazowaniu"] = 0.05 / S * P.POLE_Y   # mm odchyłki na 600 mm
    wyn["baza_do_rozstawu"] = P.BAZA_KOL_Y / S
    return wyn


def szyny_y_i_offset_sondy():
    _, brama, _, _ = masy()
    F_pion = brama * G / 2
    L = rozpietosc_szyny_y()
    d_stat = ugiecie_belki_srodek(F_pion, L, P.E_AL, P.P2040_I_MOCNA)
    d_fz = ugiecie_belki_srodek(WARIANTY[1].fz / 2, L, P.E_AL, P.P2040_I_MOCNA)
    d_bok = ugiecie_belki_srodek(WARIANTY[1].fxy, L, P.E_AL, 2 * P.P2040_I_SLABA)
    # wpływ przesunięcia sondy o 60 mm w X na ugięcie belki pod wózkiem X (masa ~5 kg)
    m_x = 5.0 * G
    rura_I_pion = i_rury(P.RURA_B, P.RURA_H, P.RURA_T)
    EI = P.E_STAL * rura_I_pion + P.E_AL * P.P2040_I_MOCNA
    a1 = P.BELKA_L / 2
    a2 = a1 + P.SONDA_DX
    d1 = ugiecie_belki_x(m_x, P.BELKA_L, 1.0, EI, a1) / 1.0
    d2 = ugiecie_belki_x(m_x, P.BELKA_L, 1.0, EI, a2)
    return {"F_pion": F_pion, "d_stat": d_stat, "d_fz": d_fz, "d_bok": d_bok,
            "belka_srodek": d1, "belka_offset": d2, "roznica_offset": abs(d1 - d2)}


def przyczepnosc():
    _, _, _, m_masz = masy()
    out = []
    for balast in (0.0, P.BALAST_KG):
        m = m_masz + balast
        for mi_n, mi in (("czysta", P.MI_GUMA_BETON_CZYSTY), ("zapylona", P.MI_GUMA_BETON_PYL)):
            for w in WARIANTY:
                N = m * G - w.fz
                F_t = mi * N
                out.append({"balast": balast, "posadzka": mi_n, "wariant": w.nazwa,
                            "N": N, "F_tarcia": F_t, "Fxy": w.fxy, "SF": F_t / w.fxy})
    # minimalna masa całkowita dla SF=2 (zapylona)
    wym = []
    for w in WARIANTY:
        m_min = (2 * w.fxy / P.MI_GUMA_BETON_PYL + w.fz) / G
        wym.append({"wariant": w.nazwa, "m_min": m_min, "balast": max(0.0, m_min - m_masz)})
    # reguła: silniki mają utknąć zanim rama się przesunie
    m = m_masz + P.BALAST_KG
    F_slizg = P.MI_GUMA_BETON_PYL * (m * G - WARIANTY[2].fz)
    T_pelny = moment_silnika_dostepny(75.0)
    F_y_dyn = 2 * sila_ze_sruby(T_pelny * 1000, P.SRUBA_SKOK_XY, P.SRUBA_SPRAWNOSC)
    # przy postoju / bardzo wolnym ruchu silnik trzyma pełnym momentem trzymającym (docs/09 rozdz. 4)
    F_y_stat = 2 * sila_ze_sruby(P.SILNIK_T_TRZYM * 1000, P.SRUBA_SKOK_XY, P.SRUBA_SPRAWNOSC)
    F_y_pelny = max(F_y_dyn, F_y_stat)
    frac = 0.8 * F_slizg / F_y_pelny
    regula = {"m_maszyny": m_masz, "F_slizg": F_slizg, "F_Y_pelny_prad": F_y_pelny, "F_Y_dyn": F_y_dyn,
              "prad_frac": frac, "prad_A": frac * P.SILNIK_I_NOM,
              "F_Y_ograniczony": F_y_pelny * frac}
    # czy przy ograniczonym prądzie oś Y nadal ma zapas na wariant B i C?
    F_b = (WARIANTY[1].fxy + 5) / 2
    F_c = (WARIANTY[2].fxy + 5) / 2
    T_lim = T_pelny * frac
    regula["SF_B"] = T_lim / (moment_sruby(F_b, P.SRUBA_SKOK_XY, P.SRUBA_SPRAWNOSC) / 1000)
    regula["SF_C"] = T_lim / (moment_sruby(F_c, P.SRUBA_SKOK_XY, P.SRUBA_SPRAWNOSC) / 1000)
    return out, wym, regula


# =============================================================== raport
def f(x, n=3):
    x = round(x, n) + 0.0            # bez „−0,000” w raportach
    return f"{x:.{n}f}".replace(".", ",")


def raport() -> str:
    L = []
    w = L.append
    w("# 02. Obliczenia mechaniczne (wygenerowane)")
    w("")
    w("> Plik generuje `python calc/mechanika.py`. Nie edytuj ręcznie – zmień `parametry.py`.")
    w("> **Status:** wszystkie liczby poniżej to obliczenia na modelach uproszczonych. "
      "Żadna nie została jeszcze potwierdzona pomiarem na maszynie. Założenia oznaczone "
      "**[DO WERYFIKACJI]** mają przypisany test w `docs/06_plan_testow.md`.")
    w("")

    # 1 siły
    w("## 1. Siły skrawania – warianty jawne")
    w("")
    w("Brak wiarygodnych danych katalogowych dla frezu diamentowego fi 6 mm w betonie, "
      "dlatego przyjęto trzy warianty i wszystkie dalsze obliczenia robiono dla każdego. "
      "**[DO WERYFIKACJI: T-F1 pomiar mocy frezarki i siły na wadze hakowej]**")
    w("")
    w("| Wariant | Fxy [N] | Fz [N] | Kiedy |")
    w("|---|---:|---:|---|")
    for v in WARIANTY:
        w(f"| {v.nazwa} | {f(v.fxy,0)} | {f(v.fz,0)} | {v.opis} |")
    w("")
    w("Sprawdzenie rzędu wielkości z energii właściwej (przejazd 0,5 x 6 mm, 600 mm/min, "
      "frez fi 6 mm, 25 000 obr/min, Fr/Ft = 1):")
    w("")
    w("| u [J/mm³] | MRR [mm³/s] | v_c [m/s] | moc na narzędziu [W] | Ft [N] | Fxy [N] |")
    w("|---:|---:|---:|---:|---:|---:|")
    for r in sily_z_energii():
        w(f"| {f(r['u'],0)} | {f(r['mrr'],1)} | {f(r['vc'],2)} | {f(r['moc_W'],0)} | "
          f"{f(r['Ft'],1)} | {f(r['Fxy'],1)} |")
    w("")
    w("Wniosek: wariant B odpowiada u ≈ 8 J/mm³ (szlifowanie małym frezem). Wariant C "
      "(u = 25 J/mm³) wymagałby ~750 W na narzędziu – więcej, niż odda frezarka 710 W "
      "(wejście). Parametry przejazdu dobiera się tak, by moc mieściła się w ~250 W: "
      "przejazdy 0,3–0,5 mm, posuw 400–600 mm/min, ostatni przejazd wykańczający 0,1–0,2 mm.")
    w("")

    # 2 masy
    m, brama, rama, cal = masy()
    w("## 2. Masy")
    w("")
    w("| Zespół bramy | kg |")
    w("|---|---:|")
    for k, v in m.items():
        w(f"| {k} | {f(v,2)} |")
    w(f"| **brama razem** | **{f(brama,2)}** |")
    for k, v in rama.items():
        w(f"| (rama) {k} | {f(v,2)} |")
    w(f"| **maszyna razem (bez balastu)** | **{f(cal,1)}** |")
    w("")

    # 3 brama
    wyn, dod = warianty_belki()
    w("## 3. Belka bramy – ugięcie końca frezu w Y przy sile nominalnej")
    w("")
    w(f"Siła Fy = {f(WARIANTY[1].fxy,0)} N działa na końcu frezu, {f(dod['h'],0)} mm pod osią belki, "
      f"więc skręca belkę momentem {f(dod['T'],0)} N·mm. Belka jest utwierdzona przeciw obrotowi "
      f"przez wózki Y, a te przez pary kółek POM o rozstawie {f(P.BAZA_KOL_Y,0)} mm "
      f"(k = {f(P.K_KOLKO_POM,0)} N/mm na kółko **[DO WERYFIKACJI T-M1]**).")
    w("")
    w("| Belka | GJ [N·mm²] | EI poziome [N·mm²] | skręcanie [mm] | zginanie [mm] | wózki Y [mm] | **suma [mm]** |")
    w("|---|---:|---:|---:|---:|---:|---:|")
    for r in wyn:
        w(f"| {r['belka']} | {r['GJ']:.2e} | {r['EI']:.2e} | {f(r['d_skret'])} | {f(r['d_zgin'])} | "
          f"{f(r['d_wozki'])} | **{f(r['suma'])}** |")
    w("")
    w(f"Wybór: **rura stalowa 1\"x2\" 14 ga (J = {dod['rura_J']:.3g} mm⁴) z przykręconym torem {P.TOR_X_PROFIL}** "
      "(od rewizji K1 tor 2080 w bazie: kółka X na ściankach 2080, większy rozstaw pionowy kółek). "
      "Profil otwarty skręca się kilkanaście razy łatwiej niż rura zamknięta; rura kosztuje "
      "~10–25 USD i jest w sklepach budowlanych. Po tej zmianie dominuje podatność kółek POM – "
      "dlatego wózki Y mają własne płyty z rozstawem kółek 120 mm zamiast gotowych płytek ~60 mm.")
    w("")

    # 4 Z
    el, kz = sztywnosc_z()
    w("## 4. Sztywność w Z (bezpośrednio wpływa na głębokość)")
    w("")
    w("| Element | k [N/mm] | ugięcie przy Fz = 30 N [mm] |")
    w("|---|---:|---:|")
    for k, v in el.items():
        w(f"| {k} | {f(v,0)} | {f(30/v)} |")
    w(f"| **łącznie (szeregowo)** | **{f(kz,0)}** | **{f(30/kz)}** |")
    w("")
    w(f"Konsekwencja: sonda mierzy przy ~3 N, frez tnie przy Fz 5–60 N. Różnica sił daje "
      f"systematycznie płytszy grawer o {f(5/kz)}–{f(60/kz)} mm (wariant A–C). "
      "Kompensacja: ostatni przejazd wykańczający z małą siłą (0,1–0,2 mm) i korekta "
      "głębokości po teście T-G2 (pomiar rzeczywistej głębokości vs zadana).")
    w("")

    # 5 napęd
    w("## 5. Napęd XY: pasek GT2 czy śruba Tr8x8")
    w("")
    w(f"Pasek GT2 6 mm: EA ≈ {f(P.EA_PASEK_GT2_6,0)} N **[DO WERYFIKACJI – zakres 7–12 kN]**, "
      "sztywność k = EA(1/L1 + 1/L2), najgorzej w środku osi. Śruba: rdzeń fi "
      f"{f(P.SRUBA_D_RDZEN,1)} mm szeregowo z nakrętką POM i łożyskiem (k_nakrętki ≈ "
      f"{f(P.K_NAKRETKA_POM,0)} N/mm **[DO WERYFIKACJI T-M1]**).")
    w("")
    w("| Oś | Wariant | F [N] | pasek k [N/mm] | pasek ugięcie [mm] | śruba k [N/mm] | śruba ugięcie [mm] |")
    w("|---|---|---:|---:|---:|---:|---:|")
    for r in pasek_vs_sruba():
        w(f"| {r['os']} | {r['wariant']} | {f(r['F'],0)} | {f(r['pasek_k'],0)} | {f(r['pasek_d'])} | "
          f"{f(r['sruba_k'],0)} | {f(r['sruba_d'])} |")
    w("")
    w("Wniosek: przy sile nominalnej pasek ugina się 0,3–0,6 mm, czyli więcej niż cała "
      f"tolerancja boczna ({f(P.TOL_BOK,1)} mm), a pod siłą ciężką ponad 1 mm. Śruba Tr8x8 "
      "ugina się kilkanaście razy mniej i daje przełożenie, które pozwala zostać przy NEMA 17 "
      "(rozdz. 6). Prędkość nie jest tu ograniczeniem – grawer w betonie idzie 300–600 mm/min. "
      "**Wybór: śruba Tr8x8 + nakrętka antyluzowa POM w X i Y (Y – dwie śruby, dwa silniki), "
      "śruba kulowa 1605 w Z.** Wada śruby: pył krzemionkowy ściera nakrętkę POM – "
      "nakrętki to część eksploatacyjna (~3 USD/szt.), osłonięte szczotką/mieszkiem.")
    w("")
    w("Budżet luzów (wartości typowe):")
    w("")
    w("| Element | luz min [mm] | luz max [mm] |")
    w("|---|---:|---:|")
    for n, a, b in luzy():
        w(f"| {n} | {f(a,2)} | {f(b,2)} |")
    w("")
    w("Przyjęta konfiguracja (nakrętka antyluzowa + KP08 dociśnięte pierścieniami + sprzęgło) "
      "daje luz 0,02–0,10 mm na oś – poniżej tolerancji bocznej. "
      "**[DO WERYFIKACJI T-M3: czujnik zegarowy, zmiana kierunku]**")
    w("")

    # 6 momenty
    mom, por = momenty_silnikow()
    w("## 6. Momenty silników (NEMA 17 17HS19-2004S1 sprawdzony, nie założony)")
    w("")
    w("Dostępny moment z przybliżonej krzywej T(n) = 0,85·0,59/(1+n/600) N·m przy 24 V "
      "**[DO WERYFIKACJI T-M4]**. Wymagany: T = F·p/(2π·η), p = 8 mm, η = "
      f"{f(P.SRUBA_SPRAWNOSC,2)} (Z: p = 5 mm, η = {f(P.SRUBA_Z_SPRAWNOSC,2)}). F zawiera "
      "siłę skrawania, opór kółek 5 N i bezwładność przy 200 mm/s².")
    w("")
    w("| Oś | Przypadek | F na silnik [N] | obr/min | T wymagany [N·m] | T dostępny [N·m] | zapas |")
    w("|---|---|---:|---:|---:|---:|---:|")
    for r in mom:
        w(f"| {r['os']} | {r['wariant']} | {f(r['F_na_silnik'],1)} | {f(r['obr'],0)} | "
          f"{f(r['T_wym'],3)} | {f(r['T_dost'],3)} | {f(r['SF'],1)} |")
    w("")
    w(f"Dla porównania: NEMA 17 z paskiem GT2/20T w Y przy wariancie C potrzebuje "
      f"{f(por['T_pasek_C'],3)} N·m na silnik przy dostępnych {f(por['T_dost'],3)} N·m "
      f"(zapas {f(por['SF'],1)}) – działałby, ale ugięcie paska (rozdz. 5) i tak go dyskwalifikuje.")
    w("")
    for os_, Ls in (("Y", GE.ROZPIETOSC_SRUBY_Y), ("X", GE.ROZPIETOSC_SRUBY_X)):
        nc = predkosc_krytyczna_sruby(P.SRUBA_D_RDZEN, Ls)
        w(f"Prędkość krytyczna śruby {os_} (fi rdzenia {f(P.SRUBA_D_RDZEN,1)} mm, {f(Ls,1)} mm między osiami "
          f"łożysk z `geometria.py` – ta sama liczba co w CAD, podparcie–podparcie): **{f(nc,0)} obr/min**; przy 80 % "
          f"to {f(0.8*nc*P.SRUBA_SKOK_XY,0)} mm/min.")
    w("")
    w("Ustawienie `$110/$111` max 3000 mm/min (375 obr/min) jest poniżej 80 % prędkości krytycznej obu śrub. "
      "Do rewizji K1 obliczenia przyjmowały 760 mm (Y) i 720 mm (X) – CAD ma 890 i 700,65 mm; test "
      "`tests/test_geometria.py` wykrywa przyszły rozjazd.")
    w("")

    # 6b oś Z po zaniku zasilania (W6)
    oz = opadanie_z()
    w("### Oś Z po E-stopie i zaniku zasilania (przegląd W6)")
    w("")
    w(f"Zespół Z {f(oz['m_z'],2)} kg → {f(oz['W'],1)} N w dół. Śruba kulowa SFU1605 (p = {f(P.SRUBA_Z_SKOK,0)} mm) jest "
      f"odwracalna: moment cofający {f(oz['T_cof'][0],4)}–{f(oz['T_cof'][1],4)} N·m (sprawność wsteczna "
      f"{f(P.SRUBA_Z_SPRAWNOSC_WSTECZ[0],2)}–{f(P.SRUBA_Z_SPRAWNOSC_WSTECZ[1],2)} [oszac.]). Silnik bez prądu trzyma tylko "
      f"momentem zaczepowym {f(oz['T_zaczep'][0],3)}–{f(oz['T_zaczep'][1],3)} N·m [oszac., karta go nie podaje] – "
      f"{'**nie da się wykluczyć opadania**' if oz['A_opada'] else 'zaczep wystarcza'}. Dlatego silnik Z ma hamulec "
      f"rozwierny: **{P.SILNIK_Z}** (0,52 N·m, hamulec 24 V {f(P.HAMULEC_Z_T,2)} N·m = "
      f"{f(oz['SF_hamulca'],0)} × moment cofający).")
    w("")
    w(f"Masa zastępcza (masa + wirnik i śruba sprowadzone na oś): {f(oz['m_zast'],1)} kg → przyspieszenie swobodnego "
      f"opadania ≤ {f(oz['a'],2)} m/s² (bez tarcia i zaczepu – zachowawczo).")
    w("")
    w("| układ | czas ruchu bez trzymania [s] | opadanie [mm] | ≤ 0,1 mm? |")
    w("|---|---:|---:|---|")
    w(f"| A: bez hamulca, zanik zasilania | do końca skoku | {'do 100 (do dołu)' if oz['A_opada'] else '0'} | "
      f"{'NIE' if oz['A_opada'] else 'TAK'} |")
    w(f"| B: hamulec na tym samym 24 V co sterowniki | {f(oz['tB'],3)} | {f(oz['sB'],2)} | "
      f"{'TAK' if oz['sB'] <= P.OPADANIE_Z_MAX else 'NIE'} |")
    w(f"| C: cewka hamulca przez styk przekaźnika z cewką AC (zanik sieci) i łańcuch E-stop | {f(oz['tC'],3)} | "
      f"{f(oz['sC'],2)} | {'TAK' if oz['C_ok'] else 'NIE – zależy od czasów, T-Z1'} |")
    w(f"| D: C + przeciwwaga {P.PRZECIWWAGA}, sprężyna ≥ ciężaru, wyważona do ±{f(oz['dF_trym'],1)} N | "
      f"{f(oz['tC'],3)} | {f(oz['sD_trym'],3)} | {'TAK' if oz['sD_trym'] <= P.OPADANIE_Z_MAX else 'NIE'} |")
    w(f"| **D najgorzej (wybrane): najsłabsza sprężyna {f(oz['F_min'],1)} N < ciężar – masy nie da się ująć, "
      f"zostaje {f(oz['dF_po'],2)} N w dół** | {f(oz['tC'],3)} | {f(oz['sD'],3)} | {'TAK' if oz['D_ok'] else 'NIE'} |")
    w("| E-stop bez zaniku sieci (sterowniki trzymają, hamulec dodatkowo) | 0 | 0 | TAK |")
    w("")
    w(f"**Wniosek: sam hamulec nie spełnia ≤ {f(P.OPADANIE_Z_MAX,1)} mm (B, C), więc przeciwwaga jest w wersji bazowej.** "
      f"Sprężyna o stałej sile {f(P.PRZECIWWAGA_N,1)} N ±{f(100*P.PRZECIWWAGA_TOL,0)} % ({f(oz['F_min'],1)}–"
      f"{f(oz['F_max'],1)} N) na bębnie przy płycie Z, taśma do wózka stołu Z; masa wyważająca na wózku 0–"
      f"{f(P.TRYM_MAKS_KG,1)} kg (dla najsilniejszej sprężyny potrzeba {f(oz['trym_kg'],2)} kg – "
      f"{'mieści się' if oz['trym_ok'] else 'NIE mieści się'}). Wyważenie przy uruchomieniu: hamulec zwolniony, silnik "
      "bez prądu, dynamometr T4 na wózku – siła potrzebna do ruszenia w górę i w dół różni się o ≤ 2 × "
      f"{f(oz['dF_trym'],1)} N; jeśli sprężyna jest słabsza od ciężaru (trym 0 kg), zmierzone niewyważenie w dół ma być "
      f"≤ {f(oz['dF_po'],2)} N, inaczej wymiana sprężyny. Zaczep silnika trzyma na osi ≥ {f(oz['F_zaczep_min'],1)} N [oszac.] – więcej niż "
      "niewyważenie, więc po wyważeniu oś nie rusza nawet bez hamulca; liczba w tabeli pomija zaczep i tarcie. "
      f"**Serwis:** bez frezarki sprężyna podnosi wózek siłą do {f(oz['podnosi_bez_frezarki'],1)} N – frezarkę wyjmować "
      "tylko przy zaciągniętym hamulcu (zasilanie wyłączone) i z wózkiem opartym na ograniczniku górnym.")
    w("")
    w(f"Układ C: podtrzymanie 24 V zasilacza LRS-150-24 {f(1000*P.T_PODTRZYMANIA_24V,0)} ms przy pełnym obciążeniu "
      "(przy postoju obciążenie jest małe – podtrzymanie dłuższe); hamulec zaczyna hamować po odpadzie przekaźnika AC "
      f"({f(1000*P.T_ODPADU_PRZEKAZNIKA_AC,0)} ms [oszac.]) + czasie zadziałania ({f(1000*P.T_HAMULCA_ZAL[1],0)} ms "
      "[oszac.]). Wynik zależy od czasów, których karty nie podają – **NIEZWERYFIKOWANE**; rozstrzyga test T-Z1 "
      "(czujnik zegarowy pod uchwytem, wyciągnięcie wtyczki i E-stop w 5 wysokościach, ≤ 0,1 mm). Sprężyna gazowa "
      "odrzucona: siła zmienia się o 20–30 % na skoku, niewyważenie kilka N w części skoku.")
    w("")

    # 7 przekoszenie
    pk = przekoszenie()
    w("## 7. Przekoszenie bramy")
    w("")
    w("Wózek X przy jednej szynie: 90 % siły Fy idzie na bliższy napęd.")
    w("")
    w("| Napęd | przesunięcie bliższej strony [mm] | dalszej [mm] | kąt [mm/m] |")
    w("|---|---:|---:|---:|")
    for k in ("śruba Tr8x8", "pasek GT2 6 mm"):
        r = pk[k]
        w(f"| {k} | {f(r['d1'])} | {f(r['d2'])} | {f(r['kat_mm_na_m'],3)} |")
    w("")
    w(f"Prostokątność po bazowaniu (dwie krańcówki Y, auto-squaring grblHAL, powtarzalność "
      f"0,05 mm): odchyłka {f(pk['prostokątność po bazowaniu'],3)} mm na 600 mm. "
      f"Stosunek bazy kółek do rozstawu szyn = {f(pk['baza_do_rozstawu'],2)} (< 1/3) – "
      "przy jednym napędzie brama by się klinowała; dlatego Y ma dwa silniki. Ryzyko: "
      "jeśli jeden silnik zgubi kroki, brama się przekosi i zaklinuje. Ochrona: zapas "
      "momentu (rozdz. 6), bazowanie przed każdym zadaniem i kontrola pozycji po zadaniu.")
    w("")

    # 8 szyny
    sz = szyny_y_i_offset_sondy()
    w("## 8. Szyny Y i wpływ przesunięcia sondy")
    w("")
    w(f"- ugięcie szyny pod ciężarem bramy ({f(sz['F_pion'],0)} N na szynę): {f(sz['d_stat'])} mm – "
      "stałe dla danej pozycji Y, więc mapa wysokości je mierzy i kompensuje (sonda ma DY = 0, "
      "brama jest w tym samym Y przy pomiarze i frezowaniu);")
    w(f"- zmiana od Fz = 30 N: {f(sz['d_fz'])} mm (nie jest kompensowana, wchodzi do budżetu Z);")
    w(f"Rozpiętość szyny między podporami: {f(rozpietosc_szyny_y(),0)} mm "
      f"({'stopki środkowe pod osią szyn – rewizja K1' if P.STOPKI_SRODKOWE else 'tylko narożniki'}).")
    w(f"- ugięcie boczne obu szyn od Fx = 30 N: {f(sz['d_bok'])} mm (oś słaba 2040) – mieści się "
      f"w tolerancji bocznej {f(P.TOL_BOK,1)} mm; to największy składnik błędu w X;")
    w(f"- przesunięcie sondy o {f(P.SONDA_DX,0)} mm w X zmienia ugięcie belki pod wózkiem X o "
      f"{f(sz['roznica_offset'],4)} mm – pomijalne.")
    w("")

    # 9 przyczepność
    pr, wym, reg = przyczepnosc()
    w("## 9. Przyczepność podstawy (bez wiercenia)")
    w("")
    w(f"Masa maszyny {f(reg['m_maszyny'],1)} kg. Siła tarcia = μ·(m·g − Fz). μ gumy na betonie: "
      f"{f(P.MI_GUMA_BETON_CZYSTY,2)} czysty, {f(P.MI_GUMA_BETON_PYL,2)} zapylony "
      "**[DO WERYFIKACJI T-B1: ciągnięcie ramy wagą hakową]**.")
    w("")
    w("| Balast [kg] | Posadzka | Wariant | Tarcie [N] | Fxy [N] | Zapas |")
    w("|---:|---|---|---:|---:|---:|")
    for r in pr:
        w(f"| {f(r['balast'],1)} | {r['posadzka']} | {r['wariant']} | {f(r['F_tarcia'],0)} | "
          f"{f(r['Fxy'],0)} | {f(r['SF'],2)} |")
    w("")
    w("Masa całkowita potrzebna do zapasu 2 na zapylonej posadzce:")
    w("")
    w("| Wariant | masa min [kg] | balast ponad maszynę [kg] |")
    w("|---|---:|---:|")
    for r in wym:
        w(f"| {r['wariant']} | {f(r['m_min'],1)} | {f(r['balast'],1)} |")
    w("")
    w(f"Rozwiązanie: stopki z gumą + **2 worki piasku po 25 lb ({f(P.BALAST_KG,1)} kg)** na "
      "poprzeczkach. Pełny zapas 2 dla wariantu C wymagałby ~50 kg balastu – zamiast tego "
      "druga linia obrony:")
    w("")
    w(f"**Reguła „silnik utknie, zanim rama się przesunie”.** Z balastem rama ślizga się przy "
      f"{f(reg['F_slizg'],0)} N (wariant C, zapylona). Dwa silniki Y przy pełnym prądzie pchają "
      f"{f(reg['F_Y_pelny_prad'],0)} N przy postoju (moment trzymający; w ruchu 75 obr/min "
      f"{f(reg['F_Y_dyn'],0)} N) – przy zakleszczeniu frezu ruszyłaby rama, a tego nie da się "
      f"potem odtworzyć. Ograniczenie prądu silników Y do ~{f(reg['prad_A'],2)} A "
      f"({f(100*reg['prad_frac'],0)} % nominalnego) daje maks. {f(reg['F_Y_ograniczony'],0)} N "
      f"(80 % progu poślizgu) i nadal zapas {f(reg['SF_B'],1)} dla wariantu B oraz "
      f"{f(reg['SF_C'],1)} dla C"
      + (" – **wariant C w osi Y silnik zatrzyma** (utknięcie zamiast poślizgu), więc C tylko z mniejszym "
         "posuwem / głębokością albo z nadzorem siły (docs/10)" if reg["SF_C"] < 1 else "")
      + ". Zgubione kroki da się naprawić ponownym bazowaniem; "
      "przesuniętej ramy – nie. Ustawienie prądu TMC2209 w grblHAL: `$140`/`$141` (mA) – "
      "patrz `docs/04_montaz_ustawienie_kalibracja.md`.")
    w("")

    # 10 podsumowanie
    w("## 10. Co musi potwierdzić test fizyczny")
    w("")
    w("| Założenie | Wartość przyjęta | Test |")
    w("|---|---|---|")
    w("| siły skrawania (warianty A/B/C) | 10/30/80 N | T-F1 |")
    w(f"| sztywność kółka POM | {f(P.K_KOLKO_POM,0)} N/mm | T-M1 |")
    w(f"| sztywność nakrętki POM + KP08 | {f(P.K_NAKRETKA_POM,0)} N/mm | T-M1 |")
    w("| przekrój 2040 (I, J) | ±20 % | T-M2 |")
    w("| luz osi | 0,02–0,10 mm | T-M3 |")
    w("| krzywa momentu silnika | model 0,85·T/(1+n/600) | T-M4 |")
    w(f"| μ guma–beton zapylony | {f(P.MI_GUMA_BETON_PYL,2)} | T-B1 |")
    w("| podatność w Z (głębokość) | " + f(kz, 0) + " N/mm | T-G2 |")
    w("")
    return "\n".join(L) + "\n"


def main():
    out = ROOT / "docs" / "02_obliczenia.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(raport(), encoding="utf-8")
    print(f"zapisano {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
