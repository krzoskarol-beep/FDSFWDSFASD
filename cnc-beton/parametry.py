"""Jedno źródło prawdy dla geometrii, materiałów i założeń prototypu.

Wszystkie wymiary w milimetrach, siły w niutonach, masy w kilogramach.
Z tego pliku korzystają: obliczenia (calc/), model CAD (cad/), lista cięcia
i domyślna konfiguracja modułu autolevel. Zmiana wartości tutaj i ponowne
uruchomienie `make wszystko` odświeża raporty, rysunki, DXF i STEP.

Układ osi maszyny:
  X – wzdłuż bramy (krótszy bok pola, 400 mm),
  Y – wzdłuż szyn bocznych (dłuższy bok pola, 600 mm),
  Z – w górę, Z = 0 na powierzchni posadzki.
"""

# ---------------------------------------------------------------- pole pracy
POLE_X = 400.0          # wymagane pole graweru (narzędzie)
POLE_Y = 600.0
MARGINES = 10.0         # zapas ruchu za polem po każdej stronie

# ---------------------------------------------------------------- sonda
# Sonda jest po stronie +X frezu. Pozycja sondy = pozycja narzędzia + offset.
SONDA_DX = 60.0
SONDA_DY = 0.0
SONDA_DZ_NOM = -15.0    # stopka sondy rozłożonej 15 mm poniżej końca frezu (kalibrowane)
SONDA_NADSKOK = 15.0    # ugięcie trzpienia sondy na sprężynie zanim się zablokuje
# Reguła bezpieczeństwa: zakres szukania G38.2 <= |DZ| - 1 mm i < NADSKOK.
# Sondowanie zaczyna się ze stopką nad betonem, więc frez ma do betonu > |DZ|:
# nawet przy zaciętym czujniku (brak wyzwolenia) frez nie dotknie betonu,
# a trzpień nie dojdzie do oporu – sterownik zgłosi ALARM 5 po końcu zakresu.
SONDA_ZAKRES_SZUKANIA = min(abs(SONDA_DZ_NOM), SONDA_NADSKOK) - 1.0   # 14 mm
SONDA_STOPKA_D = 10.0   # kopułka (nakrętka kołpakowa M6) uśrednia fakturę betonu
# Wybieg frezarki po M5 (E3 odcina gniazdo, frez kręci się dalej siłą bezwładności). Po każdej sekcji nadzór
# czeka tyle przed poleceniem „ROZŁÓŻ sondę” – ręka operatora jest wtedy 60 mm od frezu. Czy RT0701C ma hamulec
# i ile trwa wybieg: NIEZWERYFIKOWANE (karta produktu tego nie podaje). 10 s to założenie do pomiaru T-E9
# (docs/06): stoper od M5 do zatrzymania frezu, 3 próby, tu wpisać ≥ 1,5 × najdłuższy wynik.
WYBIEG_FREZARKI_S = 10.0

# Zakres ruchu narzędzia musi objąć: pole + przesunięcie sondy (żeby sonda sięgnęła
# całego pola) + marginesy.
SKOK_X = POLE_X + abs(SONDA_DX) + 2 * MARGINES      # 480
SKOK_Y = POLE_Y + abs(SONDA_DY) + 2 * MARGINES      # 620
SKOK_Z = 100.0                                      # stół Z SFU1605 100 mm

# ---------------------------------------------------------------- rama
ROZSTAW_SZYN = 660.0    # odległość osi szyn Y (w X); daje >=20 mm luzu dla osłony frezu
# Długość szyn Y wynika z geometrii (sprawdzane w cad/model.py: kolizje w skrajnych
# położeniach): frez jest wysunięty ~120 mm przed belkę, a osłona frezu nie może
# najechać na poprzeczkę -> 860 mm dawało tylko ~540 mm skoku Y; 950 mm daje 620 mm z zapasem 2+ mm.
SZYNA_Y_L = 950.0       # 2040 stojąca (40 w pionie)
POPRZECZKA_L = ROZSTAW_SZYN + 20.0   # 2040 leżąca pod końcami szyn
DYSTANS_KOLA = 6.0                   # tulejka między kółkiem a płytą
# Tor X: 2080 (rzędy kółek X co 80 + 2 × 10,6 = 101,2 mm) – w wersji BAZOWEJ od rewizji K1 przeglądu
# (docs/09: z torem 2040 F_dop 28 N < siła przy typowym betonie ~43 N). Tor 2080 jest wyższy niż rura (80 vs 50,8)
# i schodzi poniżej górnych kółek wózków Y przy końcach – dlatego 620 mm (wózek X w skrajnym położeniu kończy się
# na |X| 302,2 < 310). Tak samo jak w ../cnc-drewno (tam od początku).
TOR_X_PROFIL = "2080"
TOR_X_WYS = 80.0
TOR_X_L = 620.0
ROZSTAW_RZEDOW_KOL_X = TOR_X_WYS + 2 * 10.6       # 101,2 mm (KOLO_OS_OD_SCIANKI niżej)
P2080_KG_M = 1.92
P2080_I_SLABA = 3.4e4      # mm4 (oszacowanie 2 × 2040; do sprawdzenia T-M1)
# Stopki środkowe: pod osią każdej szyny Y w połowie długości (6 stopek) – rewizja K1 (U2 w docs/09).
STOPKI_SRODKOWE = True
# Stopki kotwiące (opcja na zadanie, docs/15 rozdz. 6): 4 zdejmowane kątowniki stalowe na zewnętrznych ścianach
# poprzeczek, pionowa półka na M5 + nakrętki T w rowku poprzeczki (otwory podłużne ± KOTWA_FASOLKA w pionie –
# opuszczenie do posadzki po wypoziomowaniu), pozioma półka na posadzce z otworem na wkręt do betonu 7,5 × 60
# (wiertło Ø6). Bez kotwienia kątowników się nie montuje (masa poza masą maszyny). Wersja drewniana ich nie ma.
STOPKI_KOTWIACE = True
KOTWA_KAT = (60.0, 5.0)        # kątownik stalowy równoramienny S235 60×60×5 (BOM R11): ramię, grubość
KOTWA_L = 60.0                 # długość odcinka (wzdłuż X)
KOTWA_X = 200.0                # |X| osi kątownika – poza balastem (środek poprzeczki) i silnikami Y (|X| ≥ 354)
KOTWA_M5_DX = 18.0             # 2 × M5 na ± od osi kątownika
KOTWA_FASOLKA = 5.0            # otwór podłużny M5 ± 5 mm w pionie
KOTWA_OTW_D = 8.5              # otwór przelotowy na wkręt do betonu 7,5 mm
KOTWA_WKRET = (7.5, 60.0, 65.0, 20.0)   # wkręt: Ø, długość, min. głębokość otworu, moment [N·m] (karta Klimas ZH 7,5×60)
KOTWA_BETON_MIN = 100.0        # min. grubość posadzki pod wkrętem (jw.) [mm]
KOTWA_KRAWEDZ_MIN = 40.0       # min. odległość wkrętu od krawędzi płyty / dylatacji (jw.) [mm]
# Maszt z zawieszeniem przewodów i węża odciągu (przegląd 2026-12-06, docs/12 „Zawieszenie”): pętle przewodów
# stały w powietrzu, a króciec odciągu kończył się bez węża. Słup = 5. sztaba 2040 z zestawu R1 (cała, 1000 mm),
# ramię 300 mm z reszty poprzeczki (317 mm). Mocowanie: złącza ślepe 2 × M5 do czoła szyny Y i do ramienia + 9. kątownik
# R9 słup ↔ poprzeczka (bez zmian w płycie narożnej). Z ramienia dwa balansery sprężynowe 0,5–1,5 kg (M1): głowica
# (przewody Z, sonda, frezarka, wąż odciągu) i brama (silnik X, krańcówki X i Y). Siły zawieszenia zamykają się
# w ramie (słup na ramie), nie przesuwają jej po posadzce. Wersja drewniana masztu nie ma.
MASZT = True
MASZT_NAROZNIK = (1, -1)       # narożnik (znak X, znak Y): przedni prawy – przy skrzynce sterownika
MASZT_H = 1000.0               # słup: cała sztaba 2040 (od spodu poprzeczki w górę)
MASZT_RAMIE_L = 300.0          # ramię nad polem (w stronę środka ramy wzdłuż Y)
MASZT_BALANSERY = (40.0, 180.0)   # odległość zawieszenia balansera od końca ramienia: głowica, brama
BALANSER_WYM = (75.0, 50.0, 30.0, 75.0)   # korpus Ø, szer., zawiesie (hak), wys. korpusu – bryła zastępcza,
#                                          wymiary NIEZWERYFIKOWANE (karty B08VN28LDP i Satra S-SP501 ich nie podają)
WAZ_D = 40.0                   # wąż odkurzacza 1¼" – średnica zewnętrzna NIEZWERYFIKOWANE (zależy od odkurzacza)
Q_NAD_SILNIKIEM_Z = 80.0       # punkt zebrania wiązki głowicy (opaska) nad silnikiem Z
MASZT_WAZ_F_Z = 380.0          # wąż: punkt stały (opaska M2) na ścianie +X słupa – nad nim gałąź do siodła
MASZT_BRAMA_F_Z = 400.0        # wiązka bramy: punkt stały na tylnej ścianie słupa (opaska M2) – nad nim gałąź do siodła
SIODLO_POD_BALANSEREM = 30.0   # najwyższe położenie siodła (linka zwinięta) – odstęp od spodu korpusu balansera
PRZESTRZEN_PODPOR_Y = SZYNA_Y_L - 40.0  # rozpiętość szyny między podporami (osie poprzeczek)

H_STOPA = 35.0          # wysokość od posadzki do spodu ramy (regulacja 25..60)
Z_POPRZECZKA = (H_STOPA, H_STOPA + 20.0)
Z_SZYNA = (H_STOPA + 20.0, H_STOPA + 60.0)
# Kółka V (standard, OD 24,4 x 10,2) jadą po górnej i dolnej ściance stojącej szyny 2040.
KOLO_D = 24.4
KOLO_W = 10.2
KOLO_OS_OD_SCIANKI = 10.6     # oś kółka od ścianki profilu (V wchodzi ~1,6 mm w rowek)
# Belka musi przejść NAD górnymi kółkami wózków Y (inaczej kolizja w X = +-ROZSTAW/2).
Z_KOLO_GORNE_TOP = Z_SZYNA[1] + KOLO_OS_OD_SCIANKI + KOLO_D / 2
Z_BELKA = (Z_KOLO_GORNE_TOP + 4.0, Z_KOLO_GORNE_TOP + 4.0 + 50.8)
# rura stalowa 1"x2" 14 ga między wewnętrznymi ścianami płyt wózków Y
BELKA_L = ROZSTAW_SZYN + KOLO_W + 2 * DYSTANS_KOLA
RAMIE_H = (Z_BELKA[0] + Z_BELKA[1]) / 2.0   # ramię siły: koniec frezu (Z=0) -> oś belki

# ---------------------------------------------------------------- płyty (6061, 1/4")
GRUBOSC_PLYTY = 6.35
# Wózek Y: 146 mm wzdłuż Y (było 150). Przegląd W1: przy Y max płyta wózka Y przechodziła 1,15 mm od czoła tylnej
# poprzeczki (test ruchu 1:1 w Blenderze), bo dawne _TY_MAX liczyło od koła, nie od krawędzi płyty. Węższa płyta
# daje 3,15 mm bez zmiany ramy (kółka ±60 zostają; otwór Ø7,2 ma 9,4 mm do krawędzi).
PLYTA_Y = (146.0, 150.0)      # wózek Y (szer. wzdłuż Y, wys.)
BAZA_KOL_Y = 120.0            # rozstaw kółek wzdłuż Y
PLYTA_X = (150.0, 150.0)      # wózek X (wzdłuż X, wys.)
BAZA_KOL_X = 100.0
PLYTA_NAROZNA = (100.0, 57.5)  # X x Y; niesie poprzeczkę, stopkę M10, łożysko KP08 i (z przodu) silnik Y
# Wewnętrzna krawędź płyty narożnej w licu poprzeczki (oś poprzeczki − 20). Było 75 mm symetrycznie: dolne koło Y
# (spód z = 32,2, płyta do z = 35) wjeżdżało przy Y max 2,8 mm w płytę – wykrył model 1:1 (para „kolo–plyta”
# była dozwolona dla płyty wózka i maskowała płytę narożną). Zewnętrzna krawędź i otwory bez zmian.
NAROZNA_WEWN = 20.0
Z_SRUBA_Y = H_STOPA + 15.0     # oś śruby Y = wysokość osi KP08 nad płytą narożną

# ---------------------------------------------------------------- materiały
E_STAL = 200e3          # MPa = N/mm2
G_STAL = 79e3
E_AL = 69e3
G_AL = 26e3
RHO_STAL = 7.85e-6      # kg/mm3
RHO_AL = 2.70e-6

# Przekrój 2040 V-slot. Producenci rzadko publikują dokładne wartości; przyjęto
# oszacowanie z masy (0,97 kg/m) i rozkładu materiału. Zakres +-20 %, do
# sprawdzenia testem ugięcia (docs/06_plan_testow.md, T-M2).
P2040_A = 359.0
P2040_I_MOCNA = 6.5e4   # mm4, oś mocna (40 mm w kierunku zginania)
P2040_I_SLABA = 1.7e4
P2040_J = 1.0e4         # skręcanie, oszacowanie 0,5..1,5e4
P2040_KG_M = 0.97

# Rura stalowa 1" x 2" x 14 ga (A500, ścianka 0,083" = 2,1 mm)
RURA_B = 25.4
RURA_H = 50.8
RURA_T = 2.1

# ---------------------------------------------------------------- napęd
SRUBA_SKOK_XY = 8.0     # Tr8x8 (4 zwoje) – wybrane w obliczeniach zamiast paska GT2
SRUBA_D_RDZEN = 6.2
SRUBA_SPRAWNOSC = 0.55  # nakrętka POM antyluzowa, smar suchy (zakres 0,45..0,65)
SRUBA_Z_SKOK = 5.0      # SFU1605 w stole Z
SRUBA_Z_SPRAWNOSC = 0.85
# --- oś Z po E-stopie i zaniku zasilania (przegląd W6, calc/mechanika.py opadanie_z)
SILNIK_Z = "17HS19-2004D-B070"   # StepperOnline: NEMA17 0,52 N·m, 2,0 A, hamulec rozwierny 24 V 3,7 W 0,70 N·m
SILNIK_Z_DL = 79.0               # mm, korpus z hamulcem (karta produktu)
HAMULEC_Z_T = 0.70               # N·m, moment hamujący (karta produktu)
SILNIK_Z_T_TRZYM = 0.52          # N·m
SRUBA_Z_SPRAWNOSC_WSTECZ = (0.70, 0.90)   # śruba kulowa – odwracalna [oszac., typ. 0,8]
SILNIK_T_ZACZEP = (0.008, 0.025)          # N·m, moment zaczepowy NEMA17 bez prądu [oszac. – NIEZWERYFIKOWANE, T-Z1]
M_WOZKA_STOLU_Z = 0.4            # kg, wózek stołu SFU1605 [oszac.]
T_HAMULCA_ZAL = (0.010, 0.040)   # s, czas od zaniku napięcia cewki do zadziałania hamulca [oszac. – T-Z1]
T_PODTRZYMANIA_24V = 0.016       # s, LRS-150-24 hold-up przy pełnym obciążeniu, 230 V AC (karta Mean Well)
T_ODPADU_PRZEKAZNIKA_AC = 0.020  # s, przekaźnik z cewką 230 V AC (zanik sieci → cewka hamulca bez napięcia) [oszac.]
OPADANIE_Z_MAX = 0.1             # mm – wymaganie odbioru (T-Z1)
# przeciwwaga Z (układ D, wybrany): sprężyna o stałej sile na bębnie przy płycie Z, taśma do wózka stołu Z
PRZECIWWAGA = "McMaster 9293K119"         # 7,92 lb, wysuw 39", szer. 1", OD 1,2", 3000 cykli (katalog McMaster)
PRZECIWWAGA_N = 7.92 * 4.44822            # N, siła nominalna
PRZECIWWAGA_TOL = 0.10                    # ±0,8 lb wg katalogu ≈ ±10 %
TRYM_MAKS_KG = 0.7                        # masa wyważająca na wózku Z (podkładki M5 pod śruby uchwytu)
WYWAZENIE_TOL_N = 0.5                     # N, niewyważenie po regulacji dynamometrem (T4) – procedura docs/04
SILNIK_T_TRZYM = 0.59   # 17HS19-2004S1, N*m przy 2,0 A
SILNIK_I_NOM = 2.0
SILNIK_J_WIRNIK = 82e-7  # kg*m2

# Sztywności zakładane (do weryfikacji fizycznej – T-M1)
K_KOLKO_POM = 1000.0    # N/mm, promieniowa sztywność kółka V z POM (zakres 500..2000)
K_NAKRETKA_POM = 600.0  # N/mm, osiowa sztywność nakrętki antyluzowej + łożyska KP08
EA_PASEK_GT2_6 = 9.0e3  # N, pasek GT2 6 mm z włóknem szklanym (zakres 7..12 kN)

# ---------------------------------------------------------------- posadzka i baza
MI_GUMA_BETON_CZYSTY = 0.6
MI_GUMA_BETON_PYL = 0.35   # zapylona posadzka – wartość projektowa
BALAST_KG = 22.7           # 2 worki piasku po 25 lb
# Worek przewieszony przez poprzeczkę NA ZEWNĄTRZ ramy (model cad/model.py wykrył, że worek na środku
# poprzeczki wchodzi we frezarkę i tor X przy skrajnym Y): długość wzdłuż X, głębokość na zewnątrz, wysokość.
# Ciężar dalej spoczywa na poprzeczce (przewieszenie), a bryła worka stoi na posadzce poza oknem ruchu.
BALAST_WYM = (320.0, 260.0, 90.0)   # X między stopkami kotwiącymi (|X| 170–230, KOTWA_X) – sprawdza model
POSADZKA_GR = 50.0         # grubość bryły posadzki w modelu (sama płaszczyzna Z = 0 jest odniesieniem)

# ---------------------------------------------------------------- tolerancje celu
TOL_GLEBOKOSC = 0.30    # mm, różnica średniej głębokości: płyta płaska vs pochyła
TOL_GLEBOKOSC_PP = 0.50 # mm, zakres (max-min) głębokości wzdłuż jednej litery
TOL_BOK = 0.50          # mm, błąd położenia w XY

# ---------------------------------------------------------------- kryteria geometrii (model i DXF)
LUZ_MIN = 2.0           # mm, najmniejszy prześwit między częściami, które nie mają się stykać (model 1:1, ruch)
MOSTEK_MIN = 3.0        # mm, DFM: najmniejszy mostek otwór–otwór i otwór–krawędź w płytach i kątownikach
