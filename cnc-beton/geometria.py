"""Geometria pochodna – JEDNO źródło wymiarów dla obliczeń (calc/), CAD (cad/model.py, cad/szczegoly.py),
DXF i listy cięcia (cad/plaskie.py).

Tylko arytmetyka na `parametry.py` – bez CadQuery, więc obliczenia mogą ją importować bez ładowania CAD.
`cad/model.py` robi `from geometria import *`, a test `tests/test_geometria.py` mierzy te same wymiary na
bryłach modelu (np. osie łożysk KP08) i porównuje z tym, czego używają obliczenia – rozjazd = błąd testu.

Układ: początek w środku ramy na posadzce; X wzdłuż belki, Y wzdłuż szyn, Z w górę.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

# parametry WERSJI DO BETONU (z tego katalogu) – także gdy geometria jest ładowana z ../cnc-drewno, gdzie pod nazwą
# `parametry` jest moduł drewna
_PP = Path(__file__).resolve().parent / "parametry.py"
_m = sys.modules.get("parametry")
if _m is not None and Path(getattr(_m, "__file__", "") or ".").resolve() == _PP:
    P = _m
else:
    _s = importlib.util.spec_from_file_location("parametry_beton_geometria", _PP)
    P = importlib.util.module_from_spec(_s)
    _s.loader.exec_module(P)

# ------------------------------------------------------------------ rama
RAIL_X = P.ROZSTAW_SZYN / 2                       # oś szyny Y
POP_Y = P.SZYNA_Y_L / 2 - 20                      # oś poprzeczki
KOLO_R = P.KOLO_D / 2
Z_KOLO_DOL = P.Z_SZYNA[0] - P.KOLO_OS_OD_SCIANKI
Z_KOLO_GORA = P.Z_SZYNA[1] + P.KOLO_OS_OD_SCIANKI
PY_X_IN = RAIL_X + P.KOLO_W / 2 + P.DYSTANS_KOLA  # wewnętrzna ściana płyty wózka Y
PY_Z = (Z_KOLO_DOL - 8.0, Z_KOLO_DOL - 8.0 + P.PLYTA_Y[1])   # dół płyty nad płytą narożną
BELKA_ZC = (P.Z_BELKA[0] + P.Z_BELKA[1]) / 2
TOR_Y = (-P.RURA_B / 2 - 20.0, -P.RURA_B / 2)    # tor X na przednim czole rury (20 mm głębokości)
TOR_YC = sum(TOR_Y) / 2
TOR_Z = (BELKA_ZC - P.TOR_X_WYS / 2, BELKA_ZC + P.TOR_X_WYS / 2)
# kółka wózka X na górnej i dolnej ściance toru 2080 (oś belki ± 50,6)
Z_KOLO_X_GORA = BELKA_ZC + P.TOR_X_WYS / 2 + P.KOLO_OS_OD_SCIANKI
Z_KOLO_X_DOL = BELKA_ZC - P.TOR_X_WYS / 2 - P.KOLO_OS_OD_SCIANKI
PX_Y_TYL = TOR_YC - P.KOLO_W / 2 - P.DYSTANS_KOLA   # tylna ściana płyty X
PX_Y = (PX_Y_TYL - P.GRUBOSC_PLYTY, PX_Y_TYL)
PX_Z = (BELKA_ZC - P.PLYTA_X[1] / 2, BELKA_ZC + P.PLYTA_X[1] / 2)
ZSLIDE = (60.0, 40.0, 220.0)                      # stół Z SFU1605 skok 100: szer., głęb., wys. (gabaryt)
ZSLIDE_Y = (PX_Y[0] - ZSLIDE[1], PX_Y[0])
UCHWYT_D = 65.0
DYSTANS_UCHWYTU = 15.0                            # płytka dystansowa: osłona Ø90 mija korpus stołu Z
FREZ_Y_OD_BELKI = ZSLIDE_Y[0] - DYSTANS_UCHWYTU - UCHWYT_D / 2   # oś frezu względem osi belki (ujemne = przód)
WYSIEG_FREZU = 20.0                               # od nakrętki tulejki do końca frezu
Z_NAKRETKA = 25.0                                 # nakrętka+tulejka nad końcem frezu
OSLONA_R = 45.0                                   # promień osłony z odciągiem (65 mm + szczotka)
SRUBA_Y_X = PY_X_IN + P.GRUBOSC_PLYTY + 28.0     # oś śruby Y: KP08 (55 mm) mija koniec poprzeczki i szyny
KP08_DY = -10.0                                   # KP08 bliżej środka niż oś poprzeczki (test w Blenderze)
KP08_Y = POP_Y + KP08_DY                          # oś łożysk KP08 (±)
STOPKA_X = RAIL_X - 20 + P.PLYTA_NAROZNA[0] - 12  # stopka przy zewnętrznej krawędzi płyty narożnej
STOPKA_DY = 12.0
SILNIK_Y_DY = 45.0                                # silnik Y przed końcem ramy (strona -Y)
SPRZEGLO = (19.0, 25.0)                           # sprzęgło spiralne 5×8 (BOM N7): średnica, długość
WAL_SILNIKA = 24.0                                # 17HS19-2004S1: wałek Ø5 × 24 mm od czoła silnika
SPRZEGLO_Y0 = -POP_Y - SILNIK_Y_DY + WAL_SILNIKA - SPRZEGLO[1] / 2   # początek sprzęgła (8,5 mm od czoła silnika)
SRUBA_Y_W_SPRZEGLE = SPRZEGLO[1] / 2 - 0.5        # czop śruby w sprzęgle; 0,5 mm szczeliny do wałka
SRUBA_Y_ZA_KP08 = 3.0                             # śruba wystaje za tylne KP08 (pierścień ustalający)
SRUBA_Y_KONIEC_PRZOD = SPRZEGLO_Y0 + SPRZEGLO[1] - SRUBA_Y_W_SPRZEGLE
SRUBA_Y_KONIEC_TYL = KP08_Y + 6.5 + SRUBA_Y_ZA_KP08
SRUBA_Y_L = SRUBA_Y_KONIEC_TYL - SRUBA_Y_KONIEC_PRZOD   # długość cięcia śruby Y (docs/08)
SRUBA_X_DY = P.RURA_B / 2 + 18.0                  # śruba X za tylną ścianą rury (silnik mija nakrętki prętów M8)
KFL08 = (60.0, 27.0, 11.5)                        # łożysko kołnierzowe: długość, szerokość, grubość z oprawą
SPRZEGLO_X0 = PY_X_IN + P.GRUBOSC_PLYTY - WAL_SILNIKA - SPRZEGLO[1] / 2   # sprzęgło X od strony śruby (X)
SRUBA_X_KONIEC = (-(PY_X_IN + P.GRUBOSC_PLYTY + KFL08[2] + 3.0), PY_X_IN + P.GRUBOSC_PLYTY - WAL_SILNIKA - 0.5)
SRUBA_X_L = SRUBA_X_KONIEC[1] - SRUBA_X_KONIEC[0]
PRET_DZ = 12.0                                    # 2 pręty M8 wewnątrz rury ściągają płyty wózków Y

# ------------------------------------------------------------------ balast i posadzka (model kompletnej maszyny)
# Worki przewieszone przez poprzeczki na zewnątrz ramy (docs/15 rozdz. 2 pkt 4): wewnętrzna krawędź worka
# zaczyna się na zewnętrznej ścianie poprzeczki. Na środku poprzeczki worek wchodził we frezarkę (przód)
# i tor X (tył) przy skrajnym Y – wykryte modelem po dodaniu balastu do złożenia.
BALAST_Y0 = POP_Y + 20.0                          # zewnętrzna ściana poprzeczki (|Y|)


def balast_bilans():
    """Prześwity worka balastu do ruchomych części przy skrajnym Y [mm] – mają być ≥ LUZ_MIN (bez CAD)."""
    przod = BALAST_Y0 - (abs(Y_OKNO[0]) + OSLONA_R)          # osłona/frezarka najdalej w −Y
    tyl = BALAST_Y0 - (TY_MAX + TOR_Y[1])                    # tor X najdalej w +Y (TY_MAX niżej w pliku)
    return {"balast_od_oslony_przod": przod, "balast_od_toru_tyl": tyl}

# ------------------------------------------------------------------ podpory śrub (do obliczeń – przegląd p. 1)
# Y: dwa KP08 na płytach narożnych, oś–oś. Silnik przez sprzęgło spiralne nie jest podporą giętną.
ROZPIETOSC_SRUBY_Y = 2 * KP08_Y
# X: KFL08 (środek wkładki 608) na lewej płycie – czoło silnika X (łożysko silnika przez sprzęgło spiralne;
# przyjęte jako podparcie – po stronie bezpiecznej dla sztywności osiowej liczymy całą długość między nimi).
ROZPIETOSC_SRUBY_X = (PY_X_IN + P.GRUBOSC_PLYTY + KFL08[2] / 2) + (PY_X_IN + P.GRUBOSC_PLYTY)
# Ściskana/rozciągana część śruby między nakrętką a łożyskiem oporowym (najgorszy przypadek – nakrętka na drugim końcu)
L_OSIOWA_Y = ROZPIETOSC_SRUBY_Y
L_OSIOWA_X = ROZPIETOSC_SRUBY_X

# ------------------------------------------------------------------ nakrętki antyluzowe – BLOK (przegląd W7)
# Blok OpenBuilds/Rat Rig HW1021GC: 34 (w poprzek, rozstaw M5 20 mm) × 33 (wzdłuż śruby) × 12 (grubość),
# oś gwintu Tr8x8 w połowie grubości (6 mm od czoła), otwory M5 Ø5,1 na ±10 mm od osi, przesunięte 6,5 mm wzdłuż
# śruby; od spodu gniazda nakrętek M5 (5 mm), od czoła pogłębienia Ø9 × 2. Wymiary: model bd_warehouse
# (AcmeAntiBacklashNutBlock8mm) – ZMIERZYĆ suwmiarką po dostawie (docs/06, K-0). Dawna nakrętka kołnierzowa
# Ø13 z 4 × M3 na PCD 16 zostawiała ~0 mm ścianki do otworu Ø13,5 – usunięta.
BLOK = (34.0, 33.0, 12.0)
BLOK_OS = 6.0                                      # oś gwintu od czoła montażowego
BLOK_OTW = (10.0, -6.5)                            # otwory M5: ±10 w poprzek, −6,5 wzdłuż śruby od środka bloku
BLOK_OTW_D = 5.1
FASOLKA = 1.5                                      # otwory podłużne ±1,5 mm do ustawienia współosiowości
KAT_T, KAT_A = 3.18, 38.1                         # kątownik Al 1,5" × 1/8" (BOM R4)
KAT2_A = 50.8                                     # kątownik Al 2" × 2" × 1/8" (BOM R4b)
# nakrętka Y: kątownik 2" (R4b) – półka pionowa na zewn. ścianie płyty wózka Y, półka pozioma nad śrubą, blok pod nią
KNY_DY = 20.0                                     # środek bloku i kątownika (Y − oś belki)
KNY_L = 38.0                                      # długość odcinka kątownika (wzdłuż Y)
KNY_Z0 = P.Z_SRUBA_Y + BLOK_OS                    # spód półki poziomej = czoło bloku (Z 56)
KNY_OTW = ((KNY_DY - 9.0, KNY_Z0 + 19.0), (KNY_DY + 9.0, KNY_Z0 + 34.0))   # (Y − oś belki, Z) M5 stożkowe przez płytę
# nakrętka X: blok przykręcony wprost do pionowej płytki jarzma (czoło bloku = przód płytki)
JARZMO_YN = SRUBA_X_DY + BLOK_OS                  # przód pionowej płytki jarzma (Y − oś belki)
JARZMO_Z0 = BELKA_ZC - 22.0                       # dół pionowej płytki jarzma
# kątowniki jarzma 1,5" (R4): (półka pozioma, pionowa) po przycięciu. Pionowe 22 mm – blok nakrętki X pod k2 (3 mm
# luzu). k2: pozioma 30 mm, żeby nakrętka M4 kątownika k1 (pod płytką poziomą) jej nie dotykała.
KAT_JARZMA = KAT_K1 = (38.0, 22.0)
KAT_K2 = (30.0, 22.0)
JARZMO_K1_DY = 32.0                # M4 kątownika k1 od gięcia: nakrętka pod płytką za torem 2080, nad rurą
JARZMO_K2_DY = 20.0                # M4 kątownika k2 od gięcia (w płytce poziomej otwory podłużne ±FASOLKA wzdłuż Y)
JARZMO_ZJ = BELKA_ZC + P.TOR_X_WYS / 2 + 2.0     # spód płytki poziomej jarzma (2 mm nad torem 2080)
KNX_OTW = tuple((BLOK_OTW[1], BELKA_ZC + s * BLOK_OTW[0]) for s in (-1, 1))   # (X − tx, Z) M5 bloku X

# ------------------------------------------------------------------ stopki środkowe (rewizja K1, jak w ../cnc-drewno)
# Pion kątownika 2"×2"×1/8" na wewnętrznej ścianie szyny (rowek Z 65) odsunięty o 5 mm tulejkami (koniec śruby
# dolnego kółka Y), półka pozioma na zewnątrz pod szyną, poniżej dolnych kółek Y; trzpień stopki w osi szyny.
STOPKA_SR_X = RAIL_X
WSP_DYST = 5.0
WSP_T = 3.2                                       # 1/8"
WSP_X = (RAIL_X - 10.0 - WSP_DYST - WSP_T, RAIL_X + 10.0)
WSP_Z = (25.0, 70.0)                              # półka Z 25–28,2; pion do Z 70 (płyta wózka X: dół Z 72,2)
WSP_L = 38.0                                      # odcinek kątownika wzdłuż Y
WSP_OTW_Z = 65.0                                  # dolny rowek szyny (ścianka wewnętrzna)
WSP_OTW_D = 3.4      # M3 + nakrętka T M3 (przegląd W4: M5 Ø5,5 zostawiał 2,25 mm do krawędzi pionu przyciętego do Z 70)
STOPKA_NAKRETKA_H = 8.0                           # kontra M10 pod półką

# ------------------------------------------------------------------ stopki kotwiące (opcja, docs/15 rozdz. 6)
# Kątownik L: pionowa półka na zewnętrznej ścianie poprzeczki (Y = ±(POP_Y + 20)), pozioma na posadzce, na zewnątrz.
KOTWA_A, KOTWA_T = getattr(P, "KOTWA_KAT", (60.0, 5.0))
KOTWA_Y0 = POP_Y + 20.0                           # zewnętrzna ściana poprzeczki
KOTWA_Z_M5 = (P.Z_POPRZECZKA[0] + P.Z_POPRZECZKA[1]) / 2   # rowek w bocznej ścianie 20 mm poprzeczki 2040
KOTWA_OTW_Y = KOTWA_Y0 + KOTWA_T + (KOTWA_A - KOTWA_T) / 2   # oś wkrętu do betonu (|Y|)
KOTWA_RAMIE = KOTWA_Z_M5 - KOTWA_T / 2            # ramię zginania półki pionowej: od osi M5 do osi półki na posadzce

# ------------------------------------------------------------------ okno ruchu NARZĘDZIA (sprawdzane kolizjami)
X_OKNO = (-P.SKOK_X / 2, P.SKOK_X / 2)
# tył: krawędź płyty wózka Y (nie koło) + LUZ_MIN od czoła tylnej poprzeczki (przegląd W1); koło Y ma więcej luzu
_TY_MAX_PLYTA = POP_Y - 20 - P.PLYTA_Y[0] / 2 - P.LUZ_MIN
_TY_MAX_KOLO = POP_Y - 20 - (P.BAZA_KOL_Y / 2 + KOLO_R) - P.LUZ_MIN
_TY_MAX = min(_TY_MAX_PLYTA, _TY_MAX_KOLO)
_FREZ_Y_MIN = -(POP_Y - 20) + OSLONA_R + 2.0      # osłona nie najeżdża na przednią poprzeczkę
Y_OKNO = (_FREZ_Y_MIN, _FREZ_Y_MIN + P.SKOK_Y)
TY_MAX = Y_OKNO[1] - FREZ_Y_OD_BELKI              # oś belki przy Y max
LUZ_Y_MAX_TYL = (POP_Y - 20) - (TY_MAX + P.PLYTA_Y[0] / 2)   # prześwit płyta wózka Y – tylna poprzeczka

# ------------------------------------------------------------------ krańcówki (BOM E5, mikrołącznik z rolką)
# Kryterium (test w szczegoly.py): przy położeniu bazowania rolka nie dotyka zderzaka, 3 mm dalej – dotyka.
_KP08_CZOLO_Y = KP08_Y - 6.5
# Y: zderzak = odcinek kątownika 1,5" (R4) 12 mm szerokości, półka pozioma na uchu tylnego KP08 (pod jego wewnętrzną
# śrubą M5), półka pionowa przed KP08. Rolka krańcówki na Z 60 (nad kółkiem dolnym). Przegląd W4: dawniej rolka biła
# w ucho KP08 (Z 35–41), więc korpus był przy samym otworze dolnego kółka – mostek 2,26 mm w płycie wózka Y, a śruba
# M3 krańcówki przechodziła 0,15 mm od łba śruby kółka.
ZDERZAK_Y_X = (SRUBA_Y_X - 21.0 - 6.0, SRUBA_Y_X - 21.0 + 6.0)     # |X|; otwór KP08 w środku (mostki 3,25)
ZDERZAK_Y_Y = _KP08_CZOLO_Y - KAT_T                                  # przednie lico półki pionowej
ZDERZAK_Y_Z = (P.H_STOPA + 6.0, P.H_STOPA + 6.0 + KAT_A)             # od wierzchu ucha KP08 w górę
KRANC_Y = (ZDERZAK_Y_Y - TY_MAX - 15.5 - 0.5, 61.0)   # (Y − oś belki, Z spodu korpusu); rolka 0,5 mm za Y max
KRANC_Y_PODKL = 6.35               # podkładka Al 1/4" (ścinek płyty R3) pod krańcówką Y
KRANC_Y_PODKL_WYS = 4.0            # podkładka wystaje 4 mm przed korpus (−Y): otwory M3 5,3 mm od krawędzi
KRANC_Y_OTW = tuple((KRANC_Y[0] + 3.0, KRANC_Y[1] + x) for x in (5.15, 14.65))     # gwint M3 w płycie wózka Y
# X: korpus na wsporniku przy prawej płycie, rolka na czole bloku nakrętki X (tx + 16,5) przy X max + 2 mm
KRANC_X = (X_OKNO[1] + 2.0 + BLOK[1] / 2 + 3.5, BELKA_ZC + 18.0)
# M3 stopy wspornika w prawej płycie (Y, Z): stopa 19,05 mm, mostki ≥ 3 mm (przegląd W4: było 2,6 mm)
KRANC_X_WSP = (SRUBA_X_DY + 14.0, (KRANC_X[1] + 4.7, KRANC_X[1] + 14.35))
Z_BAZA = 95.0


# ------------------------------------------------------------------ prowadniki kablowe (P.PROWADNIKI, docs/12)
# Łańcuch: przekrój zewn. H × W, wnętrze h × w, promień gięcia R do osi. Pętla: odcinek górny (ruchomy koniec),
# łuk 180°, odcinek dolny (stały koniec). Długość odcinków prostych łącznie = PROW_*_L (stała), łuk wędruje
# z połową prędkości osi. Złącze końcowe: korpus (otwarty w osi) + język = przedłużenie ścianki mocującej (2 mm).
if getattr(P, "PROWADNIKI", False):
    PROW_H, PROW_W = P.PROWADNIK_ZEW
    PROW_h, PROW_w = P.PROWADNIK_WEW
    PROW_R = P.PROWADNIK_R
    PROW_SC = (PROW_H - PROW_h) / 2                 # ścianka górna/dolna (2 mm)
    PROW_ZK, PROW_ZJ = P.PROWADNIK_ZLACZE           # korpus złącza, język złącza (wzdłuż osi łańcucha)
    PROW_OTW_B = 16.0                               # 2 × M4 w języku: ± od osi (poza wnętrzem ± w/2)
    PLASK = (38.1, 3.18)                            # płaskownik Al 1,5" × 1/8" (BOM R4c) – wsporniki gięte
    _BY = (Y_OKNO[0] - FREZ_Y_OD_BELKI, Y_OKNO[1] - FREZ_Y_OD_BELKI)   # zakres osi belki
    # --- oś X: łańcuch w płaszczyźnie XZ za belką, szerokość wzdłuż Y
    PROW_X_Y = (P.PROWADNIK_X_Y, P.PROWADNIK_X_Y + PROW_W)          # Y − oś belki
    PROW_X_YC = sum(PROW_X_Y) / 2
    WSP_PX_T = P.GRUBOSC_PLYTY                      # płytka na jarzmie (ścinek R3)
    WSP_PX_X = (-20.0, 20.0)                        # względem tx
    # Y − oś belki: 2,1 mm za półką k1 do 4 mm za tylną ścianą łańcucha (mostek za otworem M4 języka ≥ MOSTEK_MIN)
    WSP_PX_Y = (PX_Y[1] + KAT_JARZMA[0] + 2.1, PROW_X_Y[1] + 4.0)
    PROW_X_ZG = JARZMO_ZJ + P.GRUBOSC_PLYTY + WSP_PX_T          # spód odcinka górnego (wierzch płytki)
    PROW_X_ZD = PROW_X_ZG - 2 * PROW_R                          # spód odcinka dolnego = wierzch korytka
    PROW_X_XM = WSP_PX_X[0] + 1.0                   # koniec łańcucha przy złączu ruchomym (względem tx)
    PROW_X_XF = (X_OKNO[0] + X_OKNO[1]) / 2 + PROW_X_XM          # złącze stałe: środek zakresu końca ruchomego
    PROW_X_L = (X_OKNO[1] - X_OKNO[0]) / 2 + 1.0    # odcinki proste łącznie (min. = skok / 2)
    # korytko: kątownik 2" × 2" × 1/8" (R4b) – półka pozioma pod łańcuchem, pionowa z przodu; końce 2,1 mm od płyt
    KORYTKO_X = (-(PY_X_IN - 2.1), PY_X_IN - 2.1)
    KORYTKO_Y = (P.PROWADNIK_X_Y - 4.5, P.PROWADNIK_X_Y - 4.5 + KAT2_A)   # Y − oś belki
    KORYTKO_Z = (PROW_X_ZD - KAT_T, PROW_X_ZD - KAT_T + KAT2_A)
    KAT_KORYTKA_Z = PROW_X_ZD                       # kątownik narożny R9 na półce korytka, przy płycie wózka Y
    KAT_KORYTKA_OTW = (KORYTKO_Y[0] + KAT_T + 10.0, KAT_KORYTKA_Z + 10.0)   # otwór w płycie wózka Y (Y−by, Z)
    # --- oś Y: łańcuch w płaszczyźnie YZ na posadzce przy +X, szerokość wzdłuż X
    PROW_Y_X = (P.PROWADNIK_Y_X, P.PROWADNIK_Y_X + PROW_W)
    PROW_Y_XC = sum(PROW_Y_X) / 2
    PROW_Y_ZD = 0.0                                 # spód odcinka dolnego: na posadzce
    PROW_Y_ZG = PROW_Y_ZD + 2 * PROW_R              # spód odcinka górnego
    # wspornik ruchomy: ramię POD odcinkiem górnym (język złącza na dolnej ściance) – przewody wchodzą do złącza
    # nad językiem, łby śrub języka (Z ≤ 80,2) mijają warstwę wewnętrzną wiązki (docs/12, trasy w cad/szczegoly.py)
    WSP_PY_Z = PROW_Y_ZG - PLASK[1]                 # spód ramienia wspornika ruchomego
    WSP_PY_Y = (-10.0 - PLASK[0], -10.0)            # wspornik ruchomy (Y − oś belki): przed prętem M8 i za kółkiem
    WSP_PY_ZG = 125.0                               # wierzch pionu (pod nakrętkami pręta M8, Z 127)
    WSP_PY_PION = WSP_PY_ZG - WSP_PY_Z              # wysokość części pionowej
    # M5 w płycie (Y−by, Z): nad szyną Y (Z 95) – nakrętki po wewnętrznej stronie płyty mijają szynę i kółka
    WSP_PY_OTW = ((WSP_PY_Y[0] + 10.0, 113.0), (WSP_PY_Y[1] - 10.0, 113.0))
    WSP_PY_XK = PROW_Y_X[1] + 5.0                   # koniec ramienia
    PROW_Y_YM = WSP_PY_Y[1]                         # koniec łańcucha przy złączu ruchomym (Y − oś belki)
    # wspornik stały: pion na wewnętrznej ścianie prawej szyny (M3 + nakrętka T w dolnym rowku, jak wspornik
    # stopki), dystans 5 mm, pod kółkami pozioma półka do łańcucha; Y od stopki środkowej (Y ≤ 19) + 2,9
    PROW_Y_YF = 60.0                                # koniec łańcucha przy złączu stałym (Y ramy)
    WSP_PYS_Y = (PROW_Y_YF - PLASK[0], PROW_Y_YF)
    WSP_PYS_X = (WSP_X[0] + WSP_T - PLASK[1], WSP_X[0] + WSP_T)     # pion jak wspornik stopki (dystans WSP_DYST do szyny)
    WSP_PYS_Z = (PROW_Y_ZD + PROW_H, WSP_Z[1])      # od wierzchu łańcucha do Z 70 (pod płytą wózka X)
    WSP_PYS_XK = PROW_Y_X[1] + 5.0
    _ym = (_BY[0] + PROW_Y_YM, _BY[1] + PROW_Y_YM)
    PROW_Y_L = max(_ym[1] - PROW_Y_YF, PROW_Y_YF - _ym[0]) + 1.0

    def prowadnik_x(tx, by):
        """Łańcuch X: koniec ruchomy xm (łańcuch w −X), łuk xb, koniec stały xf; Z osi odcinków; Y (abs.) ścian."""
        xm, xf = tx + PROW_X_XM, PROW_X_XF
        xb = (xm + xf - PROW_X_L) / 2
        zc_g, zc_d = PROW_X_ZG + PROW_H / 2, PROW_X_ZD + PROW_H / 2
        return dict(xm=xm, xf=xf, xb=xb, zg=zc_g, zd=zc_d, zc=(zc_g + zc_d) / 2, y=(by + PROW_X_Y[0], by + PROW_X_Y[1]),
                    yc=by + PROW_X_YC)

    def prowadnik_y(by):
        """Łańcuch Y: koniec ruchomy ym (łańcuch w +Y), łuk yb, koniec stały yf; Z osi odcinków; X ścian."""
        ym, yf = by + PROW_Y_YM, PROW_Y_YF
        yb = (ym + yf + PROW_Y_L) / 2
        zc_g, zc_d = PROW_Y_ZG + PROW_H / 2, PROW_Y_ZD + PROW_H / 2
        return dict(ym=ym, yf=yf, yb=yb, zg=zc_g, zd=zc_d, zc=(zc_g + zc_d) / 2, x=PROW_Y_X, xc=PROW_Y_XC)

    def os_prowadnika(p, os_, n=16):
        """Oś łańcucha od wejścia złącza ruchomego (koniec korpusu od strony języka) do wyjścia złącza stałego:
        punkty (u, z) w płaszczyźnie łańcucha; u = X (os_='X', łuk w −X) albo Y (os_='Y', łuk w +Y)."""
        import math as _m
        s = -1.0 if os_ == "X" else 1.0
        m, f, b = (p["xm"], p["xf"], p["xb"]) if os_ == "X" else (p["ym"], p["yf"], p["yb"])
        zg, zd, zc = p["zg"], p["zd"], p["zc"]
        pts = [(m - s * PROW_ZK, zg), (m, zg), (b, zg)]
        for i in range(1, n):
            a = _m.pi * i / n
            pts.append((b + s * PROW_R * _m.sin(a), zc + PROW_R * _m.cos(a)))
        pts += [(b, zd), (f, zd), (f - s * PROW_ZK, zd)]
        return pts


def g54_zero():
    """Narożnik G54 (0,0) w układzie ramy: X tak, by sonda sięgała całego pola (konfig. autolevel)."""
    return X_OKNO[0] + 70.0, Y_OKNO[0] + 10.0


# ------------------------------------------------------------------ akcesoria pomiarowe (docs/16, pkt 2 i 3 zlecenia)
# Ograniczenie: osłona ze szczotką (R = OSLONA_R) omiata przy grawerze pas OSLONA_R poza polem, a frez sięga tylko
# MARGINES poza pole (sonda: |SONDA_DX| + MARGINES po stronie +X). Wysokiego czujnika nie da się postawić w zasięgu
# frezu bez kolizji – przy skanie krawędzi −X frez wisi nad pasem −X. Stąd:
#   * czujnik długości NISKI (wierzch ≤ Z końca frezu przy dotyku sondy − LUZ_MIN) w pasie −X, poza omiataniem
#     osłony przy grawerze; frez przejeżdża nad nim przy skanie,
#   * podkładka odniesienia i wzorzec poślizgu w pasie +X – sięga tam tylko sonda, osłona przy grawerze nie.
# Współrzędne G54 (X0 Y0 = narożnik pola, docs/04). Kolizje: cad/akcesoria.py -> cad/out/kolizje_akcesoria.md.
Z_FREZU_PRZY_DOTYKU_SONDY = -P.SONDA_DZ_NOM          # 15 mm: stopka sondy na posadzce -> koniec frezu nad nią
Z_PRZEJAZD_SONDY = 20.0          # Z frezu przy przejazdach sondy po polu (autolevel Konfiguracja.z_przejazd_sondy)
Z_PRZEJAZD_AKCESORIA = 30.0      # Z frezu przy przejeździe sondy nad podkładką i wzorcem (stopka 15 mm > wys. 8 i 10)
CZUJNIK_DL_G54 = (-66.0, 300.0)                      # oś tłoczka; osłona przy skrawaniu na X −MARGINES mija go o 3 mm
CZUJNIK_DL_R = 8.0                                   # promień obrysu korpusu z tłoczkiem
CZUJNIK_DL_H = Z_FREZU_PRZY_DOTYKU_SONDY - P.LUZ_MIN - 1.0    # 12 mm – wierzch kapturka tłoczka nad posadzką
CZUJNIK_DL_WSP_Z = (3.0, 7.0)                        # płaskownik wspornika do szyny Y (−X)
# Rysunek wykonawczy (cad/czujnik_dlugosci.py → DXF i docs/img). Korpus, tłoczek i kapturek mieszczą się
# w obrysie Ø16 × wysokość do CZUJNIK_DL_H, więc prześwity z akcesoria_bilans() zostają.
CZUJNIK_KAPTUREK_H = 4.0                             # pełna tarcza na wierzchu (frez dotyka jej, nie korpusu)
CZUJNIK_TLOCZEK_R = 3.0                              # pręt Ø6 h6 (S1)
CZUJNIK_TULEJA_R = 5.0                               # tulejka brąz 6×10×10: otwór korpusu Ø10
CZUJNIK_SKOK = 6.5                                   # od przełączenia do twardego oporu (Stanowisko.skok_tloczka)
PODKLADKA_G54 = (462.0, 300.0)                       # trzpień wzorcowy Ø6 (S6) czołem do góry
PODKLADKA_R = 3.0
PODKLADKA_H = 8.0
WZORZEC_G54 = (461.0, 100.0)                         # środek wierzchu wzorca poślizgu S7 (posadzka, taśma VHB)
# Drugi wzorzec S7b (2026-12-13): jeden wzorzec nie widzi obrotu ramy wokół punktu blisko siebie (obrót wokół
# stopki 217 mm od S7 przepuszcza do 0,21 mm w narożniku pola przy progu 0,05 mm). Dwa wzorce w odstępie 460 mm
# dają przesunięcie i kąt (nadzor.scenariusze.ruch_ramy). Ten sam pas +X co S7 (sonda sięga, osłona nie omiata).
WZORZEC2_G54 = (461.0, 560.0)
WZORCE_G54 = (WZORZEC_G54, WZORZEC2_G54)
WZORZEC_WYM = (2.0, 10.0, 10.0)                      # (pół wierzchu, szer. skosu 45°, wysokość) – nadzor.WzorzecPosadzki
OKNO_G54_X = (X_OKNO[0] - (X_OKNO[0] + 70.0), X_OKNO[1] - (X_OKNO[0] + 70.0))   # zasięg frezu w G54: (−70, 410)
OKNO_G54_Y = (Y_OKNO[0] - (Y_OKNO[0] + 10.0), Y_OKNO[1] - (Y_OKNO[0] + 10.0))   # (−10, 610)


def czujnik_wspornik():
    """Wspornik czujnika długości w układzie ramy: półka pozioma od pionu przy szynie Y (−X) do korpusu.

    Zwraca (długość półki, szerokość, wysokość pionu, grubość blachy) [mm]. Pion stoi WSP_DYST od lica szyny
    (jak wspornik stopki środkowej) i sięga Z WSP_Z[1]; półka leży na CZUJNIK_DL_WSP_Z. Te same liczby
    składa cad/akcesoria.py i rysuje cad/czujnik_dlugosci.py."""
    x0, _ = g54_zero()
    xs = x0 + CZUJNIK_DL_G54[0]
    x_pion = RAIL_X - 10.0 - WSP_DYST
    polka = (xs - CZUJNIK_DL_R + 1.0) - (-x_pion)
    return polka, 20.0, WSP_Z[1] - CZUJNIK_DL_WSP_Z[0], WSP_T


def akcesoria_bilans():
    """Prześwity akcesoriów [mm] liczone z wymiarów (bez CAD). Wszystkie mają być ≥ LUZ_MIN."""
    xs, _ = CZUJNIK_DL_G54
    xp, _ = PODKLADKA_G54
    xw, _ = WZORZEC_G54
    pol, skos, hw = WZORZEC_WYM
    sonda_max = OKNO_G54_X[1] + P.SONDA_DX                    # 470: najdalej w +X, gdzie sięga sonda
    return {
        # czujnik: frez sięga osi tłoczka, osłona przy grawerze na skraju marginesu (X −MARGINES) go nie omiata –
        # nic nie zabrania programowi z CAM skrawać w marginesie
        "czujnik_zasieg_frezu": xs - OKNO_G54_X[0],
        "czujnik_od_oslony_przy_grawerze": (-P.MARGINES - OSLONA_R) - (xs + CZUJNIK_DL_R),
        "czujnik_pod_frezem_przy_skanie": Z_FREZU_PRZY_DOTYKU_SONDY - CZUJNIK_DL_H,
        # podkładka: sonda sięga, osłona przy frezie na skraju okna (X 410, Z dół) jej nie omiata
        "podkladka_zasieg_sondy": sonda_max - (xp + PODKLADKA_R),
        "podkladka_od_oslony_na_skraju": (xp - PODKLADKA_R) - (OKNO_G54_X[1] + OSLONA_R),
        # wzorzec: sonda sięga punktu na skosie X, osłona na skraju okna go nie omiata
        "wzorzec_zasieg_sondy": sonda_max - (xw + pol + skos / 2),
        # kopułka stopki (R = SONDA_STOPKA_D/2) dotyka skosu 45° o R/√2 bliżej wierzchu niż jej oś: styk ma być na skosie
        "wzorzec_styk_na_skosie": (pol + skos / 2 - P.SONDA_STOPKA_D / 2 / math.sqrt(2)) - pol,
        "wzorzec_od_oslony_na_skraju": (xw - pol) - (OKNO_G54_X[1] + OSLONA_R),
        "wzorzec_wysokosc_pod_frezem": Z_FREZU_PRZY_DOTYKU_SONDY - hw,
        # S7b: ten sam X co S7; sonda sięga punktu na skosie Y, a wzorce stoją z dala od podkładki S6
        "wzorzec2_zasieg_sondy_Y": OKNO_G54_Y[1] - (WZORZEC2_G54[1] + pol + skos / 2),
        "wzorzec2_od_podkladki": abs(WZORZEC2_G54[1] - PODKLADKA_G54[1]) - (pol + skos) - PODKLADKA_R,
        "wzorzec_od_podkladki": abs(WZORZEC_G54[1] - PODKLADKA_G54[1]) - (pol + skos) - PODKLADKA_R,
    }
