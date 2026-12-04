# 10. Niezależna weryfikacja obliczeń (generowane: `python calc/weryfikacja.py`)

Te same założenia co docs/02, **inna metoda**. Nic tu nie jest pomiarem. Gdzie metody się różnią,
rozstrzyga pomiar z docs/06/07 – tabela na końcu mówi który.

## 1. Model 3D brył sztywnych zamiast wzorów b²K/h²

Wózek X i brama jako bryły sztywne, **każde kółko** (promieniowo K, osiowo Kax) i **każda nakrętka**
jako osobna sprężyna w położeniu z CAD (tor 2080 na przednim czole rury, śruba X 30,7 mm za osią
belki, śruby Y na wysokości 50 mm, kółka Y na Z 44,4/105,6).
Macierz sztywności 12×12, rozwiązanie numpy. Belka, szyny, podkładki, frez, frezarka i stół Z – jak w docs/02.

| oś | położenie frezu X | elementy zastąpione: docs/02 [N/mm] | model brył [N/mm] | ugięcie końca frezu docs/02 [mm] | model brył [mm] |
|---|---:|---:|---:|---:|---:|
| X | środek | 140 | 137 | 0,148 | **0,150** |
| Y | środek | 197 | 274 | 0,116 | **0,096** |
| Z | środek | 288 | 496 | 0,032 | **0,022** |
| X | brzeg pola (+200) | 140 | 137 | 0,148 | **0,150** |
| Y | brzeg pola (+200) | 197 | 255 | 0,116 | **0,100** |
| Z | brzeg pola (+200) | 288 | 485 | 0,032 | **0,022** |

**Rozbieżność 1 – oś X (błąd w docs/02, poprawiony):** siła Fx działa na końcu frezu 158,3 mm przed
nakrętką X (frez przed belką, śruba za rurą). Moment Fx·ramię obraca wózek X **wokół pionu**; trzymają go tylko
kółka osiowo na bazie 100 mm: k = Kax·b²/ramię² = **399 N/mm**. Tego członu nie było w łańcuchu X
(był tylko obrót wokół Y – „pochylenie”). Od tej wersji `lancuch('X')` go zawiera – docs/02 przeliczone.

**Rozbieżność 2 – oś Y (docs/02 zachowawcze):** wzór liczy pochylenie wózków Y z ramieniem h = 147 mm i
jednym wózkiem; w CAD śruba Y jest na wysokości 50 mm, blisko końca frezu, a pracują dwa wózki –
model brył daje dużo sztywniej. Zostawiam zapas w docs/02 (pomiar P-4/T-3d dla Y rozstrzygnie).

**Rozbieżność 3 – położenie frezu:** docs/02 dzieli siłę Y po równo na dwie śruby. Na brzegu pola bliższa śruba
bierze więcej, brama skręca się wokół pionu: ugięcie Y 0,096 → 0,100 mm (+4 %) –
mieści się w zapasie, który daje rozbieżność 2.

## 2. Belka i szyny – MES zamiast wzorów

| przypadek | wzór docs/02 | MES (numpy) | różnica |
|---|---:|---:|---:|
| belka pionowo, siła w środku [mm/N] | 1.569e-04 | 1.569e-04 | -0.0 % |
| szyna Y bocznie, stopka środkowa [mm/N, maks.] | 3.019e-03 | 3.019e-03 | -0.0 % |
| szyna Y pionowo, stopka środkowa [mm/N, maks.] | 3.381e-04 | 3.378e-04 | -0.1 % |
| szyna Y pionowo, bez stopki [mm/N, maks.] | 3.500e-03 | 3.500e-03 | +0.0 % |

## 3. Siła skrawania – model grubości wióra (Kienzle) zamiast energii

2 ostrza, Ft = kc·ap·fz·sin φ w kącie przyporu acos(1 − 2·ae/D), Fr = Ft (k_r = 1), kc = u (J/mm³ = N/mm²).
Siła średnia musi się zgadzać z modelem energii (ta sama fizyka – kontrola kodu), różni się **szczyt**:
docs/02 przyjmuje współczynnik szczytowy 2,5 dla każdego wariantu.

| wariant | fz [mm/ostrze] | Ft średnia: energia / Kienzle [N] | szczyt |F|: docs/02 / Kienzle [N] |
|---|---:|---:|---:|
| A napis | 0,0312 | 0,63 / 0,63 | 2,2 / 4,1 |
| B płytkie frezowanie | 0,0312 | 3,98 / 3,98 | 14,1 / 8,8 |
| C przeciążenie | 0,0417 | 15,92 / 15,91 | 56,3 / 35,4 |


- **B, C (pełny rowek):** szczyt z geometrii ostrzy ~1,6× mniejszy niż w docs/02 – docs/02 zachowawcze.
- **A (napis, wąski przypór):** ostrze pracuje krótko, szczyt jest ~6× średniej, a nie 2,5× – docs/02 **zaniża**
  szczyt A ~1,9×. Skutek mały: 4 N zamiast 2,2 N to ugięcie X ~0,04 mm, nadal głęboko w tolerancji.

Uwaga: dla bardzo cienkiego wióra (fz ≈ 0,03 mm) kc drewna rośnie (efekt skali) – dlatego zakres u 0,05–0,20
w Monte Carlo, a nie jedna wartość. Pomiar T-4 (watomierz) zamienia to na liczbę.

## 4. Silnik i śruby

| sprawdzenie | wynik | wniosek |
|---|---|---|
| siła utknięcia F = 2π·T·I/Inom·η/p, prąd 26 % | 66 N | zgodne z P-2 w docs/06 |
| siła utknięcia F = 2π·T·I/Inom·η/p, prąd 50 % | 127 N | zgodne z P-2 w docs/06 |
| siła utknięcia F = 2π·T·I/Inom·η/p, prąd 70 % | 178 N | zgodne z P-2 w docs/06 |
| prędkość krytyczna śruby X (685 mm, podparcie–podparcie) | 1571 obr/min = 10057 mm/min przy 80 % | `$110/$111` ≤ 3000 mm/min bezpieczne |
| prędkość krytyczna śruby Y (930 mm, podparcie–podparcie) | 853 obr/min = 5456 mm/min przy 80 % | `$110/$111` ≤ 3000 mm/min bezpieczne |

## 5. Monte Carlo – czy się sprawdza przy niepewnych założeniach

3000 losowań, rozkład log-jednostajny w zakresach:

| parametr | zakres | nominał docs/02 |
|---|---|---:|
| `K_KOLKO_POM` | 500 – 2000 | 1000 |
| `K_KOLKO_OSIOWO` | 500 – 2000 | 1000 |
| `K_FREZARKA_BOK` | 1000 – 4000 | 2000 |
| `K_STOL_Z_BOK` | 750 – 3000 | 1500 |
| `K_NAKRETKA_POM` | 300 – 1200 | 600 |
| `K_LOZYSKO_KP08` | 1000 – 4000 | 2000 |
| `K_FREZARKA_OS` | 1500 – 6000 | 3000 |
| `K_STEP_KAT` | 30 – 60 | 50 |
| energia skrawania u [J/mm³] | 0.05 – 0.2 | 0.1 |
| tarcie X / Y [N] | 2–6 / 4–12 | 3 / 6 |
| luz mechaniczny | jednostajnie w zakresach katalogowych | |

Kryterium (jak docs/02): ugięcie + ½ luzu ≤ 0,20 mm i luz ≤ 0,10 mm w X i Y; Z ≤ 0,10 mm. Wariant B (frez 1/4").

| wielkość | P5 | mediana | P95 |
|---|---:|---:|---:|
| ugięcie X [mm] | 0,080 | 0,156 | 0,308 |
| ugięcie Y [mm] | 0,063 | 0,122 | 0,241 |
| ugięcie Z [mm] | 0,016 | 0,034 | 0,071 |
| luz X [mm] | 0,048 | 0,070 | 0,094 |
| luz Y [mm] | 0,049 | 0,071 | 0,094 |

| model | P(XY w tolerancji) | P(XY i Z) |
|---|---:|---:|
| docs/02 v1 (bez obrotu wózka X wokół pionu, luz sprzęgła 0–0,03) | 54 % | 54 % |
| **docs/02 po poprawce** | **52 %** | **52 %** |
| po poprawce + U2 (podkładka falista przy KP08) | 55 % | 55 % |
| po poprawce, **wariant A (napisy V-bitem – zastosowanie główne)** | **96 %** | 96 % |

Co decyduje (korelacja rang parametru z „ugięcie + ½ luzu”, wariant B):

| parametr | korelacja |
|---|---:|
| `u` | 0,93 |
| `K_KOLKO_OSIOWO` | -0,22 |
| `K_KOLKO_POM` | -0,17 |
| `K_NAKRETKA_POM` | -0,16 |
| `K_STOL_Z_BOK` | -0,07 |
| `tarcieX` | 0,04 |

**Wniosek:** nominał mieści się, ale o wyniku wariantu B decyduje prawie wyłącznie **energia skrawania u**
(gatunek drewna, ostrość frezu) – nie konstrukcja. Przy u > ~0,10 J/mm³ wariant B przy 1500 mm/min wychodzi
poza tolerancję; trzeba zwolnić posuw. To jest dokładnie zadanie dla nadzoru pracy (docs/11): zmierzona moc
frezarki → siła → posuw ograniczony tak, by siła ≤ F_dop. Napisy (A) mieszczą się prawie zawsze; brakujące
procenty to luz przy tarciu wózka > ~5 N (pomiar P-1).

## 6. Co bym poprawił – policzone na tym samym łańcuchu

F_dop = największa siła Fxy, przy której ugięcie + ½ luzu ≤ 0,20 mm (słabsza oś). Zapas = F_dop / siła wariantu − 1.

| kod | zmiana | ugięcie X / Y [mm] | luz maks. [mm] | F_dop [N] | zapas | koszt [USD] | sprawdza |
|---|---|---:|---:|---:|---:|---|---|
| — | stan po poprawce (rekomendacja) | 0,148 / 0,116 | 0,094 | 14,5 | +3 % | 0 | — |
| U2 | podkładka falista 8 mm przy KP08 X i Y (napięcie wstępne łożyska) | 0,148 / 0,116 | 0,079 | 15,3 | +8 % | ~5 (szac.) | P-3 |
| U3 | frez krócej z tulejki: wysięg 20 → 15 mm | 0,147 / 0,115 | 0,094 | 14,6 | +4 % | 0 | T-3d |
| U4 | frezarka bliżej belki o 10 mm (dystans uchwytu 15 → 5, jeśli osłona mija stół Z) | 0,144 / 0,116 | 0,094 | 15,0 | +7 % | 0 | CAD + T-3d |
| U5 | CAM wariantu B: 1200 zamiast 1500 mm/min (siła −20 %) | 0,118 / 0,093 | 0,094 | 14,5 | +29 % | 0 | — |
| U6 | wszystkie kółka V sztywniejsze (K i Kax ×2, np. poliwęglan / stal zamiast POM) | 0,114 / 0,089 | 0,094 | 18,9 | +34 % | ~25 (szac.) | P-5, P-6 |

Odrzucone po przeliczeniu: **śruba X nad torem** (krótsze ramię obrotu wokół pionu) – model brył:
podatność kółek i nakrętki w X 7,28 → 8,64 µm/N – gorzej, bo rośnie ramię pochylenia
(śruba musiałaby iść ponad górnymi kółkami). **Szersza baza kółek X** – ogranicza ją długość toru 620 mm
(kółko w skrajnym położeniu 302 < 310 mm, docs/01); wymagałaby nowej belki.

Rekomendacja: **U5 od razu** (ustawienie CAM, 0 USD); U2 gdy P-3 da luz > 0,08 mm; U6 dopiero gdy
P-5/P-5b/P-6 wyjdą poniżej przewidywań; U4 tylko po sprawdzeniu kolizji osłony w CAD. Największy efekt bez kosztu daje
posuw dopasowany do drewna – automatycznie przez nadzór (docs/11, reguła mocy).

## 7. Wniosek

| co | wynik weryfikacji | co rozstrzyga |
|---|---|---|
| siły A/B/C | średnia zgodna; szczyt B/C w docs/02 zawyżony ~1,6× (zapas), A zaniżony ~1,9× (bez skutku) | T-4 |
| belka, szyny (wzory) | MES zgodny co do ułamka procenta | — |
| łańcuch X | **brakowało obrotu wózka X wokół pionu – poprawione**, ugięcie X rośnie | P-5, P-6 + nowy P-5b (docs/06) |
| łańcuch Y | docs/02 zachowawcze (ramię i jeden wózek Y) | T-3d |
| siła utknięcia, prędkość krytyczna | zgodne / duży zapas | P-2 |
| luz sprzęgła | NS6 to sprzęgło nacinane spiralnie (bez luzu) – założenie 0–0,03 zmienione na 0–0,01 | P-3 |
| całość | nominał mieści się z zapasem 3 % (B); P(B w tolerancji) 52 % – decyduje u drewna; A 96 % | T-4, P-1 |
