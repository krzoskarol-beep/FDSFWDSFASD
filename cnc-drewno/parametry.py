"""Parametry wariantu do drewna – jedno źródło prawdy dla obliczeń, CAD, BOM i testów.

Zasada: wszystko, czego nie zmieniamy, jest WCZYTYWANE z wersji do betonu
(`../cnc-beton/parametry.py`, PR #17) – nie kopiowane. Dzięki temu widać wprost,
co wariant do drewna zmienia, a wersja do betonu pozostaje nietknięta.

Wymiary w mm, siły w N, masy w kg. Układ osi jak w wersji do betonu:
X wzdłuż bramy (400), Y wzdłuż szyn (600), Z w górę, Z = 0 na powierzchni,
na której stoi rama (blat albo duża płyta).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_BETON_DIR = Path(__file__).resolve().parents[1] / "cnc-beton"
_spec = importlib.util.spec_from_file_location("parametry_beton", _BETON_DIR / "parametry.py")
B = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(B)

# ------------------------------------------------------------ ZACHOWANE z PR #17 (bez zmian)
ZACHOWANE = [
    "POLE_X", "POLE_Y", "MARGINES", "SONDA_DX", "SONDA_DY", "SONDA_DZ_NOM", "SONDA_NADSKOK",
    "SONDA_ZAKRES_SZUKANIA", "SONDA_STOPKA_D", "SKOK_X", "SKOK_Y", "SKOK_Z",
    "ROZSTAW_SZYN", "SZYNA_Y_L", "POPRZECZKA_L", "DYSTANS_KOLA", "TOR_X_L", "PRZESTRZEN_PODPOR_Y",
    "H_STOPA", "Z_POPRZECZKA", "Z_SZYNA", "KOLO_D", "KOLO_W", "KOLO_OS_OD_SCIANKI",
    "Z_KOLO_GORNE_TOP", "Z_BELKA", "BELKA_L", "RAMIE_H", "GRUBOSC_PLYTY", "PLYTA_Y", "BAZA_KOL_Y",
    "PLYTA_X", "BAZA_KOL_X", "PLYTA_NAROZNA", "NAROZNA_WEWN", "E_STAL", "G_STAL", "E_AL", "G_AL", "RHO_STAL",
    "RHO_AL", "P2040_A", "P2040_I_MOCNA", "P2040_I_SLABA", "P2040_J", "P2040_KG_M", "RURA_B",
    "RURA_H", "RURA_T", "SRUBA_SKOK_XY", "SRUBA_D_RDZEN", "SRUBA_SPRAWNOSC", "SRUBA_Z_SKOK",
    "SRUBA_Z_SPRAWNOSC", "SILNIK_T_TRZYM", "SILNIK_I_NOM", "SILNIK_J_WIRNIK", "K_KOLKO_POM",
    "K_NAKRETKA_POM", "EA_PASEK_GT2_6",
    # oś Z po zaniku zasilania (przegląd W6) – ten sam stół SFU1605, ten sam silnik z hamulcem
    "SILNIK_Z", "SILNIK_Z_DL", "HAMULEC_Z_T", "SILNIK_Z_T_TRZYM", "SRUBA_Z_SPRAWNOSC_WSTECZ", "SILNIK_T_ZACZEP",
    "M_WOZKA_STOLU_Z", "T_HAMULCA_ZAL", "T_PODTRZYMANIA_24V", "T_ODPADU_PRZEKAZNIKA_AC",
    "OPADANIE_Z_MAX", "PRZECIWWAGA", "PRZECIWWAGA_N", "PRZECIWWAGA_TOL", "TRYM_MAKS_KG", "WYWAZENIE_TOL_N",
]
for _n in ZACHOWANE:
    globals()[_n] = getattr(B, _n)

# geometria głowicy z cad/model.py wersji do betonu (te same wzory – sprawdza test_parametry)
_TOR_YC = -B.RURA_B / 2 - 10.0
_PX_Y0 = _TOR_YC - B.KOLO_W / 2 - B.DYSTANS_KOLA - B.GRUBOSC_PLYTY
ZSLIDE_GLEB = 40.0
DYSTANS_UCHWYTU = 15.0
UCHWYT_D = 65.0
FREZ_Y_OD_BELKI = _PX_Y0 - ZSLIDE_GLEB - DYSTANS_UCHWYTU - UCHWYT_D / 2   # ujemne = frez przed belką
ROZSTAW_RZEDOW_KOL_X_2040 = 40.0 + 2 * B.KOLO_OS_OD_SCIANKI             # 61,2 mm (tor 2040)
SRUBA_X_DY = B.RURA_B / 2 + 18.0   # oś śruby X za osią belki (cnc-beton/cad/model.py SRUBA_X_DY)

# ------------------------------------------------------------ ZMIENIONE dla drewna
# Tor X: 2080 zamiast 2040 (rozstaw rzędów kółek 101,2 mm) – wynik łańcucha podatności
# na końcu frezu (docs/02 rozdz. 4): przechył wózka X na kółkach był największym składnikiem w Y.
TOR_X_PROFIL = "2080"
TOR_X_WYS = 80.0
ROZSTAW_RZEDOW_KOL_X = TOR_X_WYS + 2 * B.KOLO_OS_OD_SCIANKI             # 101,2 mm
P2080_KG_M = 1.92
P2080_I_SLABA = 3.4e4      # mm4 (oszacowanie 2x 2040)
# Tor 2080 jest wyższy niż rura (80 vs 50,8) i schodzi poniżej górnych kółek wózków Y
# przy końcach – dlatego krótszy: 620 mm zamiast 660 (wózek X w skrajnym położeniu
# kończy się na X = 240 + 50 + 12,2 = 302,2 < 310). Płyta wózka X bez zmian (150 x 150):
# rzędy kółek 147,2 ± 50,6 mieszczą się w płycie 147,2 ± 75.
TOR_X_L_DREWNO = 620.0

# Napęd XY – rozstrzyga calc/mechanika_drewno.py (rozdz. 5); tu wartości wejściowe.
EA_PASEK_GT2_10 = 15.0e3   # N, GT2 10 mm z włóknem szklanym (zakres 12..20 kN) [DO ZMIERZENIA T-1]
EA_PASEK_GT2_10_ZAKRES = (12.0e3, 20.0e3)
K_ZEBY_PASKA = 2000.0      # N/mm, zęby GT2 na kole 16T opasanym ~180° (oszacowanie 1000..4000)
KOLO_PASKA_Z = 16          # zębów, GT2 podziałka 2 mm
# Długości czynne pasków (między zaciskami) z geometrii PR #17: Y – zaciski na płytach narożnych
# (osie poprzeczek ± 455 mm, zacisk 15 mm do środka), X – zaciski na wewnętrznych ścianach płyt wózków Y.
PASEK_Y_L = B.SZYNA_Y_L - 40.0 - 2 * 15.0                               # 880 mm
PASEK_X_L = 2 * (B.ROZSTAW_SZYN / 2 + B.KOLO_W / 2 + B.DYSTANS_KOLA) - 2 * 10.0   # 662 mm
K_STEP_KAT = 50.0          # k_theta = 50 * T_trzym [N·m/rad] (silnik hybrydowy 1,8°, 50 par biegunów)
PRAD_ROBOCZY_FRAC = 0.7    # prąd TMC jako ułamek nominalnego (zapas ciepła)
SRUBA_Y_L = 930.0      # = cnc-beton cad/model.py SRUBA_Y_L (model 1:1: sprzęgło 8,5 mm od silnika, po 12 mm wałka i śruby)
SRUBA_X_L = 685.0      # = cnc-beton cad/model.py SRUBA_X_L (model 1:1: sprzęgło X wewnątrz prawej płyty)
K_LOZYSKO_KP08 = 2000.0    # N/mm, KP08 z pierścieniami (oszacowanie)

# Podatności głowicy (oszacowania – wszystkie DO ZMIERZENIA testem T-3 czujnikiem na końcu frezu)
E_WEGLIK = 600e3           # MPa, frez z węglika
K_FREZARKA_BOK = 2000.0    # N/mm, łożyska frezarki + tulejka + obejma, bocznie na końcu frezu
K_FREZARKA_OS = 3000.0     # N/mm, osiowo (poślizg w obejmie, łożyska) – jak w wersji do betonu
K_STOL_Z_BOK = 1500.0      # N/mm, stół Z SFU1605 bocznie, sprowadzone na koniec frezu
K_STOL_Z_OS = 50e3         # N/mm, śruba kulowa + łożysko stałe
K_KOLKO_OSIOWO = 1000.0    # N/mm, kółko V osiowo w rowku (zakres 500..2000)

# Ustawienie na blacie / płycie
H_STOPA_DREWNO = B.H_STOPA
STOPKI_SRODKOWE = True     # dodatkowa stopka w połowie każdej szyny Y (6 stopek)
PODKLADKA_D = 40.0         # podkładka neoprenowa/silikonowa pod stopką
PODKLADKA_T = 3.0
G_NEOPREN = 0.7            # MPa (zakres 0,4..1,0)
MI_PODKLADKA = (0.3, 0.5, 0.8)   # (min projektowe – zakurzony lakier/laminat, typowe, czysta guma-drewno) [T-2]
BALAST_KG = 0.0            # w drewnie bez balastu (wynik obliczeń przyczepności)
PODKLAD_MDF = 12.7         # płyta ofiarna 1/2" pod mniejszy materiał (chroni blat)

# Krążek NC do ustawienia Z (tool setter) – wysokość mierzona po zakupie
KRAZEK_H = 25.0            # mm, nominalnie; prawdziwą wpisać do config (kalibracja K-1)
KRAZEK_ZAKRES = 10.0       # mm szukania G38.2; musi być <= KRAZEK_H - 1 (brak krążka => frez nie dotknie)

# Osłona odciągu do drewna: ta sama średnica co w betonie (obejma 65 + szczotka)
OSLONA_R = 45.0

# Tolerancje celu (drewno: napisy V-carve i płytkie frezowanie)
TOL_XY = 0.20              # mm, ugięcie + luz w XY na końcu frezu przy wariancie B
TOL_Z = 0.10               # mm, w Z (V-carve 60°: szerokość rowka zmienia się o 1,155·dz)
TOL_LUZ = 0.10             # mm, luz (lost motion) na zmianę kierunku
TOL_MIEDZYWEZLY = 0.05     # mm, test lokalnej nierówności między węzłami mapy
