# 02. Obliczenia – wariant do drewna (wygenerowane)

> Generuje `python calc/mechanika_drewno.py`. Nie edytuj ręcznie – zmień `parametry.py`.
> **Status: obliczenia na modelach uproszczonych – nic tu nie jest pomiarem.** Założenia oznaczone [oszac.] / [ZMIERZYĆ T-x] mają test w `docs/06_proba_jednej_osi.md` i `docs/07_co_zmierzyc.md`.

## 1. Siły skrawania w drewnie (nie z betonu)

Model energii właściwej: P = u·MRR, Ft = P/v_c, Fxy = Ft·k_szczyt·√(1+(Fr/Ft)²), Fz = 0,5·Fxy. u dla drewna przy małych wiórach: 0,05–0,20 J/mm³ (drewno twarde, efekt skali małego frezu) **[ZMIERZYĆ T-4: moc na watomierzu]**. W betonie u = 2–25 J/mm³ – to dlatego siły z PR #17 (10/30/80 N) nie są tu użyte.

| wariant | opis | MRR [mm³/s] | v_c [m/s] | moc na ostrzu [W] | Fxy [N] | Fz [N] |
|---|---|---:|---:|---:|---:|---:|
| A napis | V-bit 60° / frez 1/8", 1 mm, 1500 mm/min – napisy (zastosowanie główne) | 25,0 | 4,0 | 2,5 | **2,2** | 1,1 |
| B płytkie frezowanie | frez 1/4" pełny rowek, 2 mm, 1500 mm/min, drewno twarde | 317,5 | 8,0 | 31,8 | **14,1** | 7,0 |
| C przeciążenie | frez 1/4" tępy, rowek 3 mm, 2000 mm/min (błąd CAM / sęk) | 635,0 | 8,0 | 127,0 | **56,3** | 28,1 |

Dalej wymiarujemy na **B (14,1 N)**; C to sprawdzenie, co się dzieje przy błędzie, a nie stan pracy. Dla porównania: w betonie przyjęto 30 N jako nominał.

## 2. Masy (napęd śrubowy – rekomendacja)

| zespół | kg |
|---|---:|
| (brama) rura belki 1×2" 14 ga | 1,62 |
| (brama) tor X 2080 (620 mm) | 1,19 |
| (brama) płyty wózków Y (2) | 0,75 |
| (brama) płyta wózka X | 0,39 |
| (brama) kółka, kątowniki, śruby, pręty M8 | 1,30 |
| (brama) stół Z SFU1605 | 1,70 |
| (brama) silnik Z | 0,36 |
| (brama) frezarka Makita RT0701C (bez podstawy) | 1,60 |
| (brama) obejma + osłona ze szczotką | 0,60 |
| (brama) sonda wychylna (opcja) | 0,15 |
| (brama) silnik X + śruba X + nakrętki Y | 0,81 |
| **brama razem** | **10,47** |
| (rama) szyny Y 2040 (2) | 1,84 |
| (rama) poprzeczki 2040 (2) | 1,32 |
| (rama) płyty narożne (4) | 0,39 |
| (rama) stopki M10 (6) + wsporniki | 0,92 |
| (rama) skrzynka elektroniki | 1,40 |
| (rama) śruby Y + silniki Y + KP08 | 1,62 |
| **maszyna razem (bez balastu)** | **18,0** |

## 3. Ugięcie na końcu frezu – pełny łańcuch, wariant B, śruba Tr8x8, tor 2080, 6 stopek

Ramię: koniec frezu jest 147,2 mm pod osią belki i 127,7 mm przed nią (ta sama głowica co w PR #17). Każda siła na końcu frezu daje więc moment na wózku X, belce i wózkach Y – to te momenty, a nie samo zginanie belki, dominują.

**Oś X** (F = 14,1 N)

| element | k [N/mm] | ugięcie [mm] | udział |
|---|---:|---:|---:|
| wózek X – obrót wokół pionu (kółka osiowo, baza 100, ramię frez–nakrętka 158) | 399 | 0,035 | 24 % |
| napęd X: sruba | 424 | 0,033 | 22 % |
| wózek X – pochylenie na kółkach (baza 100, ramię 147) | 462 | 0,030 | 21 % |
| szyny Y 2040 bocznie (2 szt., 910 mm, stopka środkowa) | 662 | 0,021 | 14 % |
| stół Z bocznie [oszac.] | 1500 | 0,009 | 6 % |
| podkładki stóp – ścinanie (6 szt.) | 1608 | 0,009 | 6 % |
| łożyska frezarki + tulejka + obejma [oszac.] | 2000 | 0,007 | 5 % |
| kółka wózków Y osiowo (8) | 8000 | 0,002 | 1 % |
| frez Ø6.35 wysięg 20 (węglik) | 17958 | 0,001 | 1 % |
| **koniec frezu** | **95** | **0,148** | 100 % |

**Oś Y** (F = 14,1 N)

| element | k [N/mm] | ugięcie [mm] | udział |
|---|---:|---:|---:|
| wózek X – przechył (rzędy kółek 101.2 mm, tor 2080) | 473 | 0,030 | 26 % |
| wózki Y – pochylenie (baza 120) | 665 | 0,021 | 18 % |
| napęd Y: sruba | 834 | 0,017 | 15 % |
| belka – zginanie poziome | 1333 | 0,011 | 9 % |
| stół Z bocznie [oszac.] | 1500 | 0,009 | 8 % |
| podkładki stóp – ścinanie (6 szt.) | 1608 | 0,009 | 8 % |
| belka – skręcanie (rura + tor) | 1760 | 0,008 | 7 % |
| łożyska frezarki + tulejka + obejma [oszac.] | 2000 | 0,007 | 6 % |
| wózek X – kółka osiowo (4) | 4000 | 0,004 | 3 % |
| frez Ø6.35 wysięg 20 (węglik) | 17958 | 0,001 | 1 % |
| **koniec frezu** | **121** | **0,116** | 100 % |

**Oś Z** (F = 7,0 N)

| element | k [N/mm] | ugięcie [mm] | udział |
|---|---:|---:|---:|
| wózek X – przechył od Fz·e (e = 128) | 629 | 0,011 | 35 % |
| wózki Y – pochylenie od Fz·e | 884 | 0,008 | 25 % |
| wózek X – kółka promieniowo | 2000 | 0,004 | 11 % |
| belka – skręcanie od Fz·e | 2341 | 0,003 | 9 % |
| frezarka osiowo / poślizg w obejmie [oszac.] | 3000 | 0,002 | 7 % |
| wózki Y – kółka promieniowo (4) | 4000 | 0,002 | 5 % |
| szyny Y 2040 pionowo (2 szt., stopka środkowa) | 5916 | 0,001 | 4 % |
| belka – zginanie pionowe | 6375 | 0,001 | 3 % |
| stół Z (śruba kulowa) [oszac.] | 50000 | 0,000 | 0 % |
| podkładki stóp – ściskanie (6) | 122564 | 0,000 | 0 % |
| **koniec frezu** | **218** | **0,032** | 100 % |

### 3a. Co zmieniono względem PR #17 i dlaczego (ugięcie na końcu frezu, wariant B, śruba Tr8x8)

| konfiguracja | X [mm] | Y [mm] | Z [mm] |
|---|---:|---:|---:|
| tor X 2040, 4 stopki (geometria PR #17) | 0,225 | 0,174 | 0,064 |
| tor X 2040, 6 stopek | 0,148 | 0,169 | 0,053 |
| tor X 2080, 4 stopki | 0,225 | 0,120 | 0,043 |
| **tor X 2080, 6 stopek (rekomendacja)** | 0,148 | 0,116 | 0,032 |

Tor X 2080 zwiększa rozstaw rzędów kółek wózka X z 61,2 do 101,2 mm – przechył wózka X pod Fy spada (101,2/61,2)² ≈ 2,7×. Stopka w połowie każdej szyny Y podpiera szynę bocznie (tarcie podkładki) i pionowo – to także usuwa zwis szyn pod bramą (rozdz. 7).

## 4. Pasek czy śruba – te same założenia

Wspólne: wariant B, tor 2080, 6 stopek, prąd silników 70 %, sztywność kątowa silnika 50·T_trzym (= 29,5 N·m/rad przy 100 %), ten sam łańcuch głowicy. Koszt = pozycje BOM zależne od napędu (`bom/bom.csv`, kolumna `naped`).

Sztywność napędu jednej strony (elementy szeregowo):

| napęd | oś | elementy (k [N/mm]) | k napędu osi [N/mm] |
|---|---|---|---:|
| pasek10 | X | pasek GT2 10 mm, EA 15 kN, L 662 mm (środek: 4EA/L) 91; zęby paska na kole 16T [oszac.] 2000; silnik krokowy, prąd 70 % 796 | 78 |
| pasek10 | Y | pasek GT2 10 mm, EA 15 kN, L 880 mm (środek: 4EA/L) 68; zęby paska na kole 16T [oszac.] 2000; silnik krokowy, prąd 70 % 796 | 122 (2 strony) |
| pasek6 | X | pętla GT2 6 mm, EA 9 kN, L 580 mm 62; zęby paska na kole 20T [oszac.] 2000; silnik krokowy, prąd 70 % 510 | 54 |
| pasek6 | Y | pętla GT2 6 mm, EA 9 kN, L 770 mm 47; zęby paska na kole 20T [oszac.] 2000; silnik krokowy, prąd 70 % 510 | 84 (2 strony) |
| sruba | X | rdzeń śruby Tr8 (najgorzej: nakrętka na końcu, L 685) 8815; nakrętka antyluzowa POM [oszac.] 600; łożysko KP08 z pierścieniami [oszac.] 2000; silnik krokowy, prąd 70 % 12738 | 424 |
| sruba | Y | rdzeń śruby Tr8 (najgorzej: nakrętka na końcu, L 930) 6493; nakrętka antyluzowa POM [oszac.] 600; łożysko KP08 z pierścieniami [oszac.] 2000; silnik krokowy, prąd 70 % 12738 | 834 (2 strony) |

| konstrukcja | X na końcu frezu [mm] | Y [mm] | Z [mm] | luz X [mm] | luz Y [mm] | X+½luzu / Y+½luzu [mm] | ugięcie w tol.? | luz w tol.? | maks. Fxy w tol. [N] | koszt napędu [USD] |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| pasek GT2 10 mm X i Y | 0,295 | 0,214 | 0,032 | 0,10–0,13 | 0,12–0,15 | 0,36 / 0,29 | nie | nie | 6,5 | 63,95 |
| śruba Tr8x8 X i Y (jak PR #17) | 0,148 | 0,116 | 0,032 | 0,03–0,09 | 0,03–0,09 | 0,19 / 0,16 | TAK | TAK | 14,5 | 176,70 |
| hybryda: Y pasek GT2 10, X śruba | 0,148 | 0,214 | 0,032 | 0,03–0,09 | 0,12–0,15 | 0,19 / 0,29 | nie | nie | 8,2 | 144,90 |
| pętla GT2 6 mm (odniesienie) | 0,376 | 0,267 | 0,032 | 0,16–0,21 | 0,19–0,24 | 0,48 / 0,39 | nie | nie | 3,5 | 63,95 |

Kryterium (parametry.py): ugięcie + ½ luzu ≤ 0,20 mm w X i Y, ugięcie Z ≤ 0,10 mm, luz ≤ 0,10 mm. Luz = mechaniczny (zakres katalogowy) + sprężysty 2·F_tarcia/k_napędu (F_tarcia X 3 N, Y 6 N **[ZMIERZYĆ T-1]**). „Maks. Fxy w tol.” – największa siła na końcu frezu, przy której słabsza oś mieści się w tolerancji; siła rośnie liniowo z MRR, więc to także limit wydajności (B = 14,1 N).

Wrażliwość paska na niepewny EA (wariant B, oś X, która jest słabsza):

| EA GT2 10 [kN] | k napędu X [N/mm] | X na końcu frezu [mm] | luz X max [mm] |
|---:|---:|---:|---:|
| 12 | 64 | 0,333 | 0,143 |
| 15 | 78 | 0,295 | 0,127 |
| 20 | 100 | 0,256 | 0,110 |

Częstotliwość własna osi (napęd jako sprężyna, masa wózka/bramy) i ugięcie od przyspieszenia 200 mm/s²:

| napęd | oś | masa [kg] | k [N/mm] | f₀ [Hz] | m·a/k [mm] |
|---|---|---:|---:|---:|---:|
| pasek10 | X | 5,1 | 78 | 20 | 0,013 |
| pasek10 | Y | 10,9 | 122 | 17 | 0,018 |
| sruba | X | 5,1 | 424 | 46 | 0,002 |
| sruba | Y | 10,5 | 834 | 45 | 0,003 |

**Wynik: śruba Tr8x8 X i Y (jak PR #17)** – najtańsza konstrukcja, której ugięcie na końcu frezu mieści się w tolerancji przy B (koszt napędu 176,70 USD; luz: TAK).

Co to znaczy w praktyce:

- **Pasek GT2 10 mm (stały, silnik na wózku jak w LowRider V4)** jest ~1,5× sztywniejszy od pętli GT2 6 mm z PR #17, ale napęd jest i tak najsłabszym ogniwem łańcucha (rozdz. 3). W B ugięcie na końcu frezu 0,29 mm (X) przekracza tolerancję już bez luzu; mieści się do Fxy ≈ 6,5 N, czyli ~46 % wydajności B. Luz sprężysty od tarcia kółek (2·F/k) jest przy pasku porównywalny z tolerancją sam w sobie – to on, a nie ugięcie, psuje napisy przy zmianie kierunku.
- **Śruba Tr8x8** mieści B (X 0,15, Y 0,12 mm), dopuszcza do ~15 N, a luz zależy głównie od nakrętki antyluzowej – zakres katalogowy (0,09 mm) mieści się w 0,10 mm, ale zapas jest mały; stąd pomiar T-3 przed dalszym montażem. Kosztuje 113 USD więcej niż pasek. Zapas siły w B tylko 3 % – niepewność i ulepszenia: docs/10.
- **Hybryda** (Y pasek, X śruba) nie pomaga: oś Y z paskiem nadal przekracza tolerancję.
- W A (napisy) obie konstrukcje uginają się o setne części milimetra – różnicę robi luz, nie ugięcie.
- Wariant C jest błędem (sęk, tępy frez, zły CAM): pasek ugina się ~1 mm, śruba ~0,45 mm. Przed C chroni ograniczenie posuwu/głębokości w CAM i tryb ograniczonego prądu (rozdz. 5).

Wariant C dla pełnego obrazu:

| konstrukcja | X [mm] | Y [mm] | Z [mm] |
|---|---:|---:|---:|
| pasek GT2 10 mm X i Y | 1,179 | 0,858 | 0,129 |
| śruba Tr8x8 X i Y (jak PR #17) | 0,592 | 0,463 | 0,129 |
| hybryda: Y pasek GT2 10, X śruba | 0,592 | 0,858 | 0,129 |

## 5. Rama na blacie bez rysowania – przyczepność

Masa maszyny 18,0 kg, bez balastu. Pod 6 stopkami podkładki gumowe/silikonowe Ø40 (nie rysują, nie zostawiają śladu na lakierze – sprawdzić na kawałku tego samego blatu). μ zakładane 0,3, 0,5, 0,8 **[ZMIERZYĆ T-2 waga hakowa]**.

| μ | wariant | siła tarcia [N] | Fxy [N] | zapas SF |
|---:|---|---:|---:|---:|
| 0,3 | A napis | 52,5 | 2,2 | 23,7 |
| 0,3 | B płytkie frezowanie | 50,8 | 14,1 | 3,6 |
| 0,3 | C przeciążenie | 44,4 | 56,3 | 0,8 |
| 0,5 | A napis | 87,6 | 2,2 | 39,5 |
| 0,5 | B płytkie frezowanie | 84,6 | 14,1 | 6,0 |
| 0,5 | C przeciążenie | 74,0 | 56,3 | 1,3 |
| 0,8 | A napis | 140,1 | 2,2 | 63,2 |
| 0,8 | B płytkie frezowanie | 135,3 | 14,1 | 9,6 |
| 0,8 | C przeciążenie | 118,5 | 56,3 | 2,1 |

Silniki mogą przesunąć ramę przy kolizji (frez w zacisk): przy pełnym prądzie oś Y pcha 330 N, a rama zsuwa się przy 53 N (μ = 0,3). Dwa tryby:

- **bez zacisków (gotowy blat)**: prąd Y = 13 % (0,26 A) – oś utknie przy 42 N, zanim rama się zsunie. Zapas siły na pracę: A 4,1, B 1,9, C 0,7. Sztywność napędu Y spada do 727 N/mm (z 834) – uwzględnione niżej. Dozwolone A i B; C kończy się utknięciem osi, nie przesunięciem ramy;
  ugięcie Y na końcu frezu w B przy ograniczonym prądzie: 0,118 mm (pełny prąd 0,116 mm);
  oś X (jeden silnik) – ten sam limit siły: prąd X = 26 %. Przy tak małym prądzie krzywa momentu nie jest liniowa – siłę utknięcia trzeba zmierzyć wagą hakową (**[ZMIERZYĆ T-1]**) i dopiero wtedy ustawić prąd;
- **z zaciskami (płyta ofiarna / duża płyta)**: 2 ściski stolarskie z miękkimi nakładkami przez poprzeczki do krawędzi płyty – pełny prąd, wszystkie warianty.

Materiał: na płycie ofiarnej MDF (taśma malarska + klej CA na obu powierzchniach), rama stoi na tej samej płycie → rama i materiał tworzą jedną całość, blat nie ma kontaktu z frezem. Przy pracy na dużej płycie rama stoi wprost na materiale.

## 6. Proste Z na płaskim drewnie – czy wystarczy jedno Z0?

Jedno Z0 (krążek) koryguje stałą wysokość, ale nie to, co zmienia się z położeniem bramy:

| źródło | bez stopek środkowych [mm] | ze stopkami środkowymi [mm] |
|---|---:|---:|
| zwis szyn Y pod bramą (51 N/szynę), zmiana wzdłuż Y | 0,180 | 0,017 |
| zwis belki pod wózkiem X, zmiana wzdłuż X | 0,008 | 0,008 |
| **razem (najgorzej)** | **0,188** | **0,025** |

Tolerancja Z = 0,10 mm. Bez stopek środkowych samo ugięcie ramy przekracza tolerancję i płaskie Z wymagałoby mapy. Ze stopkami środkowymi (dokręconymi do kontaktu, procedura w docs/04) zostaje płaskość samej płyty – sprawdzana testem 5 punktów krążkiem (docs/04). Jeśli rozrzut > tolerancji → opcjonalna mapa sondą wychylną.

## 7. Budżet pola pracy

- X: 400 pole + 60 offset sondy + 2×10 = 480 mm skoku narzędzia; Y: 600 pole + 0 + 2×10 = 620 mm.
- osłona R45 nie może najechać na poprzeczkę – to ona wyznacza długość szyn 950 mm (CAD, cad/out/kolizje.md).
- Geometria ramy i głowicy jest ta sama co w PR #17, więc pole 400 × 600 jest osiągalne dla frezu i dla sondy; sprawdzenie modelem 3D z torem 2080, napędem śrubowym, stopkami środkowymi, osłoną i sondą (36 położeń, bez kolizji): `cad/out/kolizje.md` i `docs/03_mocowanie_i_pole.md`.

