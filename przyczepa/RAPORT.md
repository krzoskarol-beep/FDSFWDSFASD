# Przyczepa motocyklowa v8: tańsza i prostsza

> **NO-GO do produkcji.** Gałąź audytowa poprawia skrypty, nie geometrię CAD. Istniejące JSON i listy cięcia V8 są historyczne i wymagają regeneracji. Nie używać do zamawiania ani cięcia materiałów.
>
> Nowy screening statyczny: `python3 narzedzia/obciazenia_v9.py` (75 przypadków, testy wbudowane). Nie potwierdza stateczności dynamicznej ani dopuszczenia do ruchu.

### Otwarte bramki bezpieczeństwa V9

- MES pełnego DMC 750 kg, skręcanie, hamowanie, obciążenia asymetryczne i zmęczenie; zweryfikowane warunki brzegowe i zbieżność siatki.
- Połączenia śrubowe: docisk, ścinanie, poślizg, wyrwanie, zgniatanie i luzowanie; sworzeń rampy: zginanie i docisk.
- Zaprojektować i zweryfikować podpory tylne oraz niezależną blokadę rampy; sprawdzić mocowania pasów.
- Potwierdzić rzeczywiste parametry półosi, opon, zaczepu, skok zawieszenia i materiały; tolerancje montażowe i korozję kontaktową.
- Regeneracja STEP/GLB i dokumentacji po zmianach, kontrola kolizji, próby fizyczne według planu konstruktora i dopuszczenie TDT.

Pliki: [`v8/`](v8/). Koszt: [`wyniki/koszt_v8.md`](wyniki/koszt_v8.md).
Lista cięcia i wiercenia: [`wyniki/lista_ciecia_v8.md`](wyniki/lista_ciecia_v8.md).
Poprzednia wersja, z rampą na stałe: [`RAPORT_v7.md`](RAPORT_v7.md).

![v8](obrazy/v8_wizualizacja.png)

## v7 i v8 obok siebie

| | v7 | v8 |
|---|---:|---:|
| Koszt razem z najazdem, bez rejestracji i dostaw | 5 134 zł | **4 328 zł** |
| Masa przyczepy z najazdem | 333 kg | **281 kg** |
| Najazd | składany na pół, 50 kg | **ażurowy na zawiasie, 28 kg, na końcu podnosisz ok. 11 kg** |
| Śruby | 331 | **250** |
| Blachy z lasera | 19 | **0** |
| Masa z Fat Boyem (DMC 750 kg) | 650 kg | 598 kg |
| Nacisk na zaczep (AK7: max 75 kg) | 42 kg | 40 kg (pusta 25 kg) |
| Prześwit pod motocyklem na najeździe | 22 mm | **39 mm** |

## Najazd na zawiasie

![najazd](obrazy/v8_zaladunek.png)

W czasie jazdy stoi pionowo za motocyklem, do załadunku opuszczasz go na ziemię. Niczego nie wyjmujesz i nie dźwigasz z auta, a zawias nie pozwala mu się wysunąć spod koła.

- **3 szyny** z profilu 60×40×2, **15 szczebli** z profilu aluminiowego 30×20×2 (po 66 cm, 3 z odcinka 2 m, prześwit między nimi 95 mm), **1 pręt** fi12 jako zawias, **3 ucha** z kątownika.
- **1 belka** pod szynami i **2 odciągi** z płaskownika trzymają go w pionie. Odciągi puszczają po wyjęciu dwóch kołków.
- Koło motocykla jedzie 19 cm od prawej krawędzi, po lewej zostaje ok. 35 cm na nogi.
- **Ażur zamiast pełnej płyty:** zasłania 0,52 m² zamiast 1,26 m² (o ok. 60% mniej). Siła wiatru przy 80 km/h spada z ok. 450 N do ok. 310 N, liczone ostrożnie.
- Dlaczego nie siatka: lekka siatka cięto-ciągniona ugina się między szynami pod wąskim przednim kołem i potrzebuje dodatkowych poprzeczek.
- Mokre aluminium jest śliskie. Naklej na szczeble taśmę antypoślizgową.

Obsługa: wyjmij dolne kołki odciągów, **trzymając najazd ręką**, opuść go i złóż odciągi wzdłuż szyn. Po załadunku odwrotnie.
Kołki zabezpiecz zawleczkami. Nigdy nie jedź bez obu odciągów.

- **Wysokość w czasie jazdy: 2,15 m.** Uważaj na niskie wjazdy, a przy bocznym wietrze zwolnij.
- Na pokładzie przy błotniku robi się ciasno na nogę. Przyda się druga osoba.

## Co się zmieniło

1. **Rampa na stałe usunięta** (50 kg, zawiasy, sworzeń, siatki, blokada). Zamiast niej prosty najazd na zawiasie.
2. **Poprzeczki R5: 5 zamiast 8.** Tylna poprzeczka R3 na takich samych narożnikach K1 jak reszta, bez kątownika 150×100×10.
3. **Bez lasera.** G1, KL1, KL2, B1, S1, S3 to proste odcinki płaskownika 150×6, a N1 to gotowe formatki 200×500×6.
4. **Oś 70 mm do przodu** (X 2250 → 2180). Bez rampy z tyłu nacisk na zaczep rósł do 70 kg.
   Razem z osią przesunięte są R4, W6, błotniki, wsporniki i otwory w R2.
5. **Uchwyty pasów: 6 zamiast 10.** Środkowa para przesunięta na X 1520.
6. **D1** ma 1750 mm zamiast 1820. Zastrzały G1 trzymają po 2 śruby M10 w dyszlu i 2 w podłużnicy.
7. **Lewe ramię lampy S2 opuszczone pod zawias**, przykręcone wprost do R3 (bez blachy S1).

![rama](obrazy/v8_rama.png)

## Kontrole

| Kontrola | Wynik |
|---|---|
| Śruby trafiające w pełny materiał | 0 z 250 |
| Śruby wchodzące w siebie | 0 |
| Kolizje brył (STEP, 93 części) | 0 |
| Kolizje najazdu z ramą w ruchu, od ziemi do pionu co 5° | 0 |

9 „otworów bez śruby” to otwory zawiasu, przez które przechodzi pręt.

## Obliczenia (belkowe, nie MES)

| Element | Naprężenie | Uwagi |
|---|---:|---|
| Dyszel D1 100×80×4, ×2,5 dynamicznie | 50 MPa (56 przy otworach G1) | stal S235: 235 MPa |
| Dyszel, zakres zmęczeniowy | 39 MPa | dopuszczalne ok. 67 MPa |
| Podłużnice R2 za osią, ×2,5 | 125 MPa | z najazdem w pionie |
| Poprzeczka R5 z całym tylnym kołem, ×2,5 | 71 MPa | |
| Sklejka 18 mm, pole 525 mm, tylne koło i 65 kg kierowcy | 14 MPa | przyjęty pas współpracujący 400 mm |
| Szyny najazdu, motocykl prowadzony / z kierowcą 100 kg | 94 / 130 MPa | z osłabieniem otworami |
| Szczebel pod przednim kołem / pod nogą 100 kg | 74 / 91 MPa | aluminium 6060, granica ok. 150 MPa |
| Odciąg: wiatr przy 80 km/h / hamowanie 1 g | 370 N / 330 N | wyboczenie dopiero przy ok. 2 020 N |

Założenie: 47,5% masy motocykla na przednim kole. Przy innym rozkładzie zmieni się nacisk na zaczep, więc zważ go po złożeniu.

## Sprawdź przed cięciem

- **Ładuj tylko przy zapiętym aucie.** Przy wjeździe zaczep jest podrywany siłą ok. 62 kg.
- **Półosie:** dziury w W6 i nośność porównaj z kupionym modelem, zanim zaczniesz wiercić.
- Zachowaj **faktury na materiały** i dokumenty zaczepu, osi oraz lamp. Robią się z nich papiery do rejestracji.
- Przed cięciem pokaż rysunki instytutowi, który będzie robił badanie. Poprawka w pliku jest darmowa, w stali już nie.

## Rejestracja jako SAM

Wydaje ją starosta na podstawie świadectwa krajowego indywidualnego dopuszczenia z TDT, a to wymaga badania w uprawnionej jednostce.

| Etap | Koszt | Pewność |
|---|---:|---|
| Świadectwo TDT | max 800 zł | [tdt.gov.pl](https://www.tdt.gov.pl/zalatw-sprawe/homologacja-pojazdow/swiadectwo-krajowego-indywidualnego-dopuszczenia-pojazdu/) |
| Rejestracja: dowód, znaki, jedna tablica | ok. 120 zł | opłaty urzędowe, planowana podwyżka |
| Badanie w instytucie | od kilkuset zł do ok. 3 000 zł netto | **bez cennika, trzeba zadzwonić** |

Razem z budową wychodzi ok. 6-9 tys. zł. Dla porównania nowe przyczepy motocyklowe DMC 750 kg z homologacją (23.12.2026):
Temared MOTO 1 z prowadnicą najazdową [3 449 zł](https://igmar-trailers.pl/produkt/przyczepy/motocyklowe/moto-3-premium/),
Unitrailer MOTO 1 z najazdem [3 749 zł](https://unitrailer.pl/pol_m_Przyczepki-samochodowe_Przyczepki-motocyklowe-3076.html).
Czy mieszczą Fat Boya (317 kg, tylna opona 240 mm), trzeba potwierdzić u sprzedawcy.

## Odtworzenie

```
python3 narzedzia/popraw_v8.py v7 v8
python3 narzedzia/sruby.py v8/przyczepa_v8_zlozenie.step v8/przyczepa_v8_zaladunek.glb wyniki/sruby_v8.json
python3 narzedzia/kolizje_glb.py v8/przyczepa_v8_transport.glb 10
python3 narzedzia/analiza_v8.py v8 wyniki/analiza_v8.json
python3 narzedzia/lista_ciecia_v8.py v8 wyniki/lista_ciecia_v8.md
python3 narzedzia/koszt_v8.py wyniki
python3 narzedzia/obrazy_v8.py v8 obrazy
```
