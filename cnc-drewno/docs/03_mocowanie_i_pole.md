# 03. Unieruchomienie ramy i materiału bez rysowania blatu; pole pracy z sondą i osłoną

Liczby: `docs/02_obliczenia.md` rozdz. 5 (przyczepność), `cad/out/kolizje.md` (pole, kolizje),
`docs/img/model_drewno_gora.png` (rzut z góry). Gabaryt ramy po podkładkach stóp: **836 × 976 mm**
(X × Y), masa ok. 18 kg, 6 stopek M10 z podkładkami Ø40 (4 narożne + 2 w połowie szyn Y).

![rzut z góry](img/model_drewno_gora.png)

## Zasada

Siła skrawania działa między frezem a materiałem i wraca przez ramę. Jeśli rama i materiał są
jedną całością (stoją na tej samej płycie i są z nią związane), siła skrawania **nie przechodzi przez
blat** – blat przenosi tylko ciężar. Wtedy blat chroni sama mata pod płytą, a rama może być
dociśnięta ściskami z pełnym prądem silników. Rama stojąca luzem na blacie, a materiał przyklejony
gdzie indziej – to układ, w którym rama może „odjechać” od materiału; tego unikam.

## Trzy ustawienia

| ustawienie | kiedy | rama | materiał | prąd silników | dozwolone warianty |
|---|---|---|---|---|---|
| **1. Płyta ofiarna (zalecane)** | mniejsza deska, gotowy blat | stoi na płycie MDF 1/2" 4'×4' (P2), poprzeczki dociśnięte 2 ściskami F z filcem (P5) do krawędzi płyty | taśma malarska na deskę i na MDF, między taśmy klej CA + aktywator (P3) | pełny | A, B; C kończy się utknięciem osi lub złamaniem frezu, nie przesunięciem |
| **2. Duża płyta = materiał** | napis na arkuszu sklejki/blacie ≥ 840 × 980 | stoi na materiale; ściski do krawędzi, jeśli sięgają | — | pełny ze ściskami; bez ścisków jak 3 | jak 1 albo jak 3 |
| **3. Bez ścisków** | arkusz większy niż zasięg ścisków (np. środek płyty 4'×8') | stoi na podkładkach | — | **ograniczony**: Y 13 %, X 26 % (do ustawienia po T-1) | A, B; C = utknięcie osi (zgubione kroki), nie przesunięcie ramy |

Pod płytą MDF w ustawieniu 1 leży mata antypoślizgowa (P4) – blat dotyka tylko maty. Płyta MDF
nie musi być płaska co do 0,1 mm: Z ustawia się na powierzchni materiału (krążek), a płaskość
sprawdza test 5 punktów (docs/04).

### Dlaczego ograniczony prąd w ustawieniu 3

Przy μ = 0,3 (zakurzony lakier) rama zsuwa się przy ok. 53 N, a oś Y z pełnym prądem pcha 330 N:
przy kolizji frezu z czymkolwiek rama by odjechała, a napis byłby zniszczony bez alarmu. Z prądem Y
13 % (0,26 A) oś utknie przy ok. 43 N – przed poślizgiem ramy. Zapas siły na pracę przy tym prądzie:
A 4,1×, B 1,9×. Sztywność napędu Y spada z 830 do 726 N/mm, ugięcie Y na końcu frezu w B rośnie z
0,116 do 0,118 mm (docs/02 rozdz. 5). Prąd X ma ten sam limit siły (26 %). **Przy tak małym prądzie
moment silnika nie jest liniowy – siłę utknięcia trzeba zmierzyć wagą hakową (T-1) i dopiero wtedy
ustawić prąd.**

### Podkładki – żeby nie rysowały

- Podkładki pod 6 stopkami (M1): guma/silikon Ø ≥ 25 mm, bez wypełniacza mineralnego. Przed pierwszym
  użyciem na danym blacie: postawić ramę na 24 h na niewidocznym fragmencie (plastyfikator z gumy
  potrafi zmatowić lakier nitro/szelak) – jeśli zostaje ślad, podkładki z filcu + ustawienie 1.
- Rama nie jest przesuwana po blacie: przenosi się ją (2 osoby albo za poprzeczki, 18 kg).
- Stopki środkowe dokręcić do kontaktu **po** wypoziomowaniu narożnych (½ obrotu ponad pierwszy
  opór) – podpierają szyny i zmniejszają zwis pod bramą z 0,180 do 0,017 mm.

### Materiał

- Taśma + CA: odrywa się bez śladu na desce i bez śrub w MDF; trzyma siłę ścinającą rzędu setek N
  na deskę A4 (nie mierzone – T-2b w docs/07 jest prostym testem).
- Głębokość: plik z `python -m alw przygotuj` odrzuca ruch poniżej **grubość + 0,5 mm** z płytą
  ofiarną i **grubość − 1 mm** bez niej (rama na materiale: frez nie przejdzie na wylot do blatu).
- Krawędziowe listwy oporowe (jak w Handibocie) nie są potrzebne przy napisach; przy frezowaniu
  wnęk w B – 2 klocki przykręcone do MDF wkrętami od spodu.

## Pole pracy 400 × 600 z zamontowaną sondą i osłoną (CAD)

Okno osi frezu (rama): X −240…240, Y −388…232 = 480 × 620 mm. Budżet: X 400 pole + 60 offset sondy
(sonda na +X od frezu) + 2 × 10 marginesu; Y 600 + 2 × 10. Narożniki pola w G54 i w układzie ramy:

| narożnik pola G54 | X, Y ramy | frez sięga | sonda sięga |
|---|---|---|---|
| (0, 0) | (−170, −378) | TAK | TAK |
| (400, 0) | (230, −378) | TAK | TAK |
| (400, 600) | (230, 222) | TAK | TAK |
| (0, 600) | (−170, 222) | TAK | TAK |

Kontrola kolizji (42 położenia: frez w 4 narożnikach okna na głębokości −1 mm i na 35 mm nad
materiałem, frez na skraju X przy stopkach środkowych, sonda rozłożona nad narożnikami pola ± 10 mm,
materiał 0 / 19 / 40 mm): **brak kolizji** – w tym osłony R45 ze szczotką z poprzeczkami, wspornikami
stopek środkowych i deską. Pełny ruch (5079 położeń) sprawdza test w Blenderze: `cad/out/kolizje_blender.md`.

**Poprawka po teście w Blenderze.** Dawna stopka środkowa (|X| 306, półka wspornika do wewnątrz na Z 35)
leżała w drodze schowanej sondy, gdy rama stoi na materiale (t = 0) i frez jest przy X +240, Y ≈ 0:
przenikanie wspornika i sondy 460 mm³ (Blender i CadQuery dały tę samą objętość), a podkładka była 0,5 mm
od osłony. Kontrola narożników tego nie widziała – stopka jest w połowie szyny. Teraz stopka stoi pod osią
szyny Y (|X| 330): pion kątownika 2"×2" (R4b) na wewnętrznej ścianie szyny (rowek Z 65), półka pod szyną na
Z 25–28,2, trzpień stopki wkręcony w półkę równo z jej górą (kontra pod półką); dolne kółka Y przejeżdżają
4 mm nad półką. Koszt +26,99 USD.

Co zabiera miejsce i ile:

| element | położenie | czy wchodzi w pole 400 × 600 |
|---|---|---|
| sonda wychylna (opcja) | 60 mm w +X od frezu | nie – wliczona w skok X (480 = 400 + 60 + 20) |
| osłona ze szczotką R45 | wokół frezu | nie – długość szyn 950 dobrana tak, by osłona nie najechała na poprzeczkę |
| krążek NC Ø40 | leży na materiale tylko przy Z0 | nie – wyjmowany przed pracą (blokada GX16) |
| stopki środkowe (podkładki X 309,5…350,5) | pod szynami, Y −20…20 | nie – osłona X ≤ 285, schowana sonda X ≤ 305 (frez X +240) |
| deska wewnątrz ramy | — | maks. ok. 615 × 890 mm (między podkładkami stopek środkowych i narożnych; deska grubsza niż 24 mm nie wejdzie pod półkę wspornika); większy arkusz → ustawienie 2/3 |
