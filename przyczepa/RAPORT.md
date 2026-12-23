# Przyczepa motocyklowa v9: poprawki po audycie v8

Pliki: [`v9/`](v9/). Koszt: [`wyniki/koszt_v9.md`](wyniki/koszt_v9.md).
Lista cięcia: [`wyniki/lista_ciecia_v9.md`](wyniki/lista_ciecia_v9.md).
Poprzednia wersja: [`RAPORT_v8.md`](RAPORT_v8.md).

Gałąź audytu `przyczepa-v9-audit` oznaczała v8 jako **NO-GO**. v9 poprawia błędy danych i dodaje brakujące elementy, ale **nie jest dopuszczeniem do ruchu**. Nie ma MES bryłowej.

**Decyzja Karola:** podłużnice zostają ceownikami 120×50×3. Rury zamkniętej nie wprowadzamy. Sztywność skrętną prototypu sprawdza próba: [`PROBA_SKRECANIA_v9.md`](PROBA_SKRECANIA_v9.md). **Przyczepy nie używać z ładunkiem przed zaliczeniem tej próby.**

![v9](obrazy/v9_iso.png)

## Liczby v9

| | v8 | v9 |
|---|---:|---:|
| Masa własna | 281 kg | **297 kg** |
| Ładowność do DMC 750 kg | 469 kg | **453 kg** |
| Nacisk na hak, pusta | 25 kg (8,8%) | **23 kg (7,8%)** |
| Nacisk z Fat Boyem | 40 kg (6,6%) | **38 kg (6,2%)** |
| Sklejka w liście części | 341 kg (gęstość stali) | **29,6 kg** |
| Oś przedniego koła | bez stałego klina | **X = 1200 mm, luz ±30 mm** |

Z klinem i przesunięciem Fat Boya o ±30 mm nacisk zostaje w zakresie **5,5–6,9%** i poniżej 75 kg zaczepu AL-KO AK7. Bez klina przesunięcie o ±250 mm daje dla samego Fat Boya ok. 73 kg albo 2,7 kg. Przy ładunku do DMC, ze środkiem jak Fat Boy, to samo przesunięcie daje **94,5 kg** albo **−6 kg**. Dlatego po złożeniu trzeba zważyć nacisk na hak.

## Co poprawiono

1. **Gęstości.** Lista części liczy stal 7850, aluminium 2700 i sklejkę 680 kg/m³. Sklejka P1 ma 29,57 kg.
2. **Odciąg.** Moment wyboczenia w audycie był już poprawiony na płaskownik 50×5. v9 zostawia ten wymiar; odciąg ma 50 mm szerokości.
3. **Śruby.** Kontrola idzie na `przyczepa_v9_transport.glb`, bo STEP jest w położeniu transportowym. Instrukcja v8 wskazywała GLB załadunku, a zapisany wynik pochodził z transportu.
4. **Kolizje GLB.** 15 szczebli przenikało śruby, bo łeb M8 wchodził 1,5 mm w aluminium. Łby są wysunięte. W transporcie ta kolizja znika. W załadunku zostaje ok. 171 mm³ na szczebel: styk siatki łba z krawędzią otworu, ta sama wartość co w v8. STEP nie pokazuje śruby w pełnym materiale. Pozostałe styki opona–felga, lampa–mocowanie i wkręt–podłoga są uproszczonymi bryłami kupnymi albo śrubą w otworze siatki, tak jak w v8.
5. **Klin.** Tylny klocek za przednim kołem. Przedni ogranicznik zostaje KL2. Oś przednia ma stać na X = 1200 mm.
6. **Blokada najazdu.** Sworzeń fi12 przez szynę środkową i jarzmo, niezależnie od dwóch odciągów. W czasie jazdy muszą być odciągi i sworzeń.
7. **Podpory tylne.** Dwie podpory, złożone do jazdy, opuszczane do załadunku. Załadunek tylko z przyczepą podpiętą do auta.
8. **Stężenia.** Cztery płaskowniki 40×5 pod podłogą. Nie zastępują profilu zamkniętego.
9. **Tablica.** Uchwyt i lampa tablicy, przednie światła pozycyjne i przednie odblaski. Szerokość z kołami to 1720 mm, więc światła pozycyjne przednie są wymagane.

![załadunek](obrazy/v9_zaladunek_iso.png)

## Instrukcja ustawienia i załadunku

- Przednie koło Fat Boya oprzyj o KL2 i klocek KLIN. Oś koła ma być na X = 1200 ±30 mm.
- Po przypięciu motocykla zważ nacisk na kulę. Ma być 5–8% masy zestawu z motocyklem i nie więcej niż 75 kg.
- Najazd w pionie: oba odciągi i sworzeń blokady, każdy ze zawleczką.
- Podpory tylne opuść przed wjazdem. **Ładuj tylko z przyczepą podpiętą do auta.**
- Nie jedź z podporami opuszczonymi.

## Wytrzymałość

To obliczenia belkowe i wzór skręcania, **nie MES bryłowa**.

| Sprawdzenie | Wynik |
|---|---|
| Ceownik 120×50×3, J skręcania swobodnego | 1926 mm⁴ |
| Rura zamknięta 120×60×3, J | 1 534 000 mm⁴, ok. 796 razy więcej |
| Moment kontrolny przy 30% asymetrii nacisku osi | 847 Nm |
| Kąt samych ceowników na 1100 mm | 172°, poza zakresem małych odkształceń |

Same otwarte ceowniki nie są ustrojem skrętnym. Stężenia ograniczają romb ramy, ale ich nie liczyłem jako MES. Kąt 172° dotyczy samych ceowników i leży poza zakresem małych odkształceń, więc nie jest prognozą kąta złożonej ramy.

**Ryzyko po decyzji o ceownikach:** rama może skręcać się bardziej, niż wynika z obliczenia belek. Skutek to przechył pokładu, luzowanie śrub narożników i nierówny nacisk kół. Dlatego przed jazdą z ładunkiem obowiązuje próba skręcania. Kryterium zaliczenia, przyjęte jako założenie tej procedury: przy momencie co najmniej 847 Nm kąt skrętu nie większy niż 1,0°, ugięcie wolnego narożnika nie większe niż 17 mm, po odciążeniu bez trwałego odkształcenia ponad 2 mm i 0,2°, śruby i połączenia bez poluzowania i pęknięć. Jeśli próba nie przejdzie: dodatkowe stężenia krzyżowe, a potem zamknięcie ceowników płaskownikiem i powtórzenie próby.

Śruby klasy **8.8**. Momenty orientacyjne wg VDI 2230, μ = 0,12: M8 24,6 Nm, M10 48 Nm, M12 84 Nm. Źródło tabeli: [swiatsrub.pl](https://swiatsrub.pl/poradnik/tabela-momentow). Śruba ocynkowana bez smaru ma inne tarcie; jeśli dostawca poda moment, stosować jego wartość. Nośność na ścinanie jednej płaszczyzny, orientacyjnie: M8 14 kN, M10 22 kN, M12 32 kN. Połączenia osi i półosi sprawdzić po 50 km.

Opony 155/80 R13, indeks nośności co najmniej **79** (437 kg na oponę). Nacisk na koło z Fat Boyem: ok. 288 kg. Zapas jest, ale oferta kół w kosztorysie v8 nie podaje indeksu.

## Rejestracja SAM

Procedura „okręgowa stacja, rzeczoznawca, wydział komunikacji” nie jest obecną ścieżką pierwszej rejestracji SAM. Aktualna ścieżka, ze źródłami:

1. Badanie w służbie technicznej z wykazu TDT, nie na zwykłej stacji kontroli. [Wykaz służb technicznych](https://www.tdt.gov.pl/dzialalnosc/homologacja-opis/wykaz-sluzb-technicznych/).
2. Wniosek do Dyrektora TDT o świadectwo krajowego indywidualnego dopuszczenia, ze sprawozdaniem z badań. Opłata maksymalnie 800 zł. [TDT, świadectwo](https://www.tdt.gov.pl/zalatw-sprawe/homologacja-pojazdow/swiadectwo-krajowego-indywidualnego-dopuszczenia-pojazdu/). Podstawa: rozporządzenie Ministra Infrastruktury z 2 sierpnia 2023 r., Dz.U. 2023 poz. 1715.
3. Rejestracja w wydziale komunikacji na podstawie tego świadectwa.

Opinia rzeczoznawcy może pomóc przygotować dokumenty, ale nie zastępuje badania służby technicznej ani decyzji TDT.

Wymagane oznaczenia do sprawdzenia na częściach kupnych:

- zaczep AL-KO AK7: znak homologacji i numer, regulamin ONZ nr 55,
- półosie: tabliczka producenta, nośność co najmniej 750 kg na oś,
- lampy, odblaski tylne trójkątne, odblaski przednie białe, lampa tablicy: znak homologacji E albo e,
- opony: 155/80 R13, LI ≥ 79.

Wtyczka **7 pin, ISO 1724**. Przy DMC 750 kg światło cofania nie jest wymagane; rozporządzenie wymaga go dla przyczepy o DMC powyżej 750 kg. Światło przeciwmgłowe tylne jest wymagane i mieści się w złączu 7 pin. Jeśli auto ma gniazdo 13 pin, potrzebny jest adapter. Warunki świateł: [Dz.U. 2024 poz. 502](https://eli.gov.pl/api/acts/DU/2024/502/text.pdf), § 12.

## Nadal do decyzji albo sprawdzenia na żywo

- Zaliczenie próby skręcania prototypu według [`PROBA_SKRECANIA_v9.md`](PROBA_SKRECANIA_v9.md). Do tego czasu przyczepy nie używać z ładunkiem.
- Rzeczywisty rozkład masy Fat Boya i nacisk na hak po złożeniu.
- Indeks nośności kupionych opon, tabliczki półosi i zaczepu.
- Czy klocek klina pasuje do opony 160 mm; model motocykla jest bryłą uproszczoną.
- Momenty dokręcania przy rzeczywistej powłoce śrub.
- Ceny pozycji oznaczonych „do wyceny”.
- Badanie w służbie technicznej. Bez niego przyczepy nie rejestrować.

## Odtworzenie

```
python3 narzedzia/popraw_v9.py v8 v9
python3 narzedzia/sruby.py v9/przyczepa_v9_zlozenie.step v9/przyczepa_v9_transport.glb wyniki/sruby_v9.json
python3 narzedzia/kolizje_v9.py v9/przyczepa_v9_transport.glb 10
python3 narzedzia/kolizje_v9.py v9/przyczepa_v9_zaladunek.glb 10
python3 narzedzia/analiza_v9.py v9 wyniki/analiza_v9.json
python3 narzedzia/lista_ciecia_v9.py v9 wyniki/lista_ciecia_v9.md
python3 narzedzia/koszt_v9.py wyniki
python3 narzedzia/obrazy_v9.py v9 obrazy
```
