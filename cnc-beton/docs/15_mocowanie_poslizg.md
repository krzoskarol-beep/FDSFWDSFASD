# 15. Mocowanie (bez wiercenia albo z kotwieniem) i zapobieganie poślizgowi ramy

Zasada: rama **nie może ruszyć**. Poślizg trzeba zatrzymać, zanim zepsuje grawer, a nie wykrywać po szkodzie.
Ograniczenie prądu silników Y (docs/02 rozdz. 9) i limit siły w nadzorze (docs/10) **nie dowodzą**, że rama
stoi:
- tarcie gumy o zapyloną posadzkę jest szacunkiem (μ 0,35, NIEZWERYFIKOWANE);
- chwilowa siła z kruszywa przekracza próg. W symulacji S4: 135 N wobec 116 N poślizgu (docs/11), a nadzór
  1 Hz jej nie widzi;
- drgania frezowania zmniejszają tarcie statyczne;
- pył pod stopką zmienia się w trakcie pracy.

Dlatego są trzy warstwy:
1. Dociążenie i stopki (rozdz. 2), a gdy zlecenie tego wymaga – stopki kotwiące wkręcone w posadzkę
   (rozdz. 6, opcja).
2. Warunki, przy których nie wolno zaczynać, sprawdzane na każdej posadzce (rozdz. 3).
3. Kontrola niezależnego punktu na posadzce między krótkimi sekcjami zadania (rozdz. 5): wykryty poślizg
   ogranicza szkodę do jednej sekcji.

## 1. Masy i przenoszenie

| element | masa | uwagi |
|---|---:|---|
| **maszyna w całości** (rama + brama + skrzynka, bez balastu) | **17,3 kg** (obliczone, docs/02 rozdz. 2) | przenosi się w całości: 2 osoby, chwyt za poprzeczki 2040; **nie** za belkę, tor X, wózek Z ani frezarkę |
| brama z frezarką (część maszyny) | 9,9 kg | nie zdejmuje się do transportu; wózek Z oparty na ograniczniku dolnym, hamulec zaciągnięty (zasilanie wyłączone) |
| **najcięższy osobny element: worek balastu** | **11,35 kg** (25 lb) | 2 szt., każdy kładzie się osobno |
| odkurzacz DWV012 | wg producenta | osobno |

Masy są obliczone z katalogów i modelu. Zważyć przy montażu (protokół etapu 2, docs/14).

## 2. Montaż na posadzce (bez wiercenia)

1. Posadzka pod 6 stopkami (4 narożne R5 + 2 środkowe pod torem Y): odkurzyć odkurzaczem klasy M, przetrzeć
   wilgotną ściereczką i odczekać do wyschnięcia. Gumowe podstawy stopek przetrzeć tak samo.
2. Postawić ramę. Stopkami M10 wypoziomować poprzeczki: poziomica 0,5 mm/m, różnica ≤ 1 mm/m. Rama ma tylko
   nie wisieć; posadzki nie trzeba poziomować, bo mapę robi sonda.
3. **Wszystkie 6 stopek obciążonych**: szczelinomierz 0,05 mm nie wchodzi pod żadną gumę. Stopki środkowe
   dokręcić do styku plus ¼ obrotu nakrętki (docs/04). Stopka środkowa w powietrzu zmienia ugięcie (docs/09).
4. Balast: 2 worki po 11,35 kg przewieszone przez poprzeczki przednią/tylną NA ZEWNĄTRZ ramy, na znacznikach
   (taśma na poprzeczce i posadzce), między stopkami kotwiącymi. Worek na środku poprzeczki wchodził we
   frezarkę (przód) i tor X (tył) przy skrajnym Y – wykryte modelem po dodaniu balastu do złożenia
   (`cad/model.py`, `geometria.balast_bilans`). Worek nie może dotykać toru Y, śruby Y ani przewodów,
   a jego ciężar ma wisieć na poprzeczce, nie leżeć w całości na posadzce obok maszyny.
5. Wzorce poślizgu S7 i S7b: dwie jednakowe kostki przyklejone taśmą VHB do posadzki w pasie poza polem, w zasięgu sondy,
   a poza zasięgiem frezu i osłony: S7 w G54 X 461 ±1, Y 100 ±1, S7b w G54 X 461 ±1, Y 560 ±1
   (`geometria.WZORCE_G54`, zapasy w `cad/out/kolizje_akcesoria.md`). Przed klejeniem posadzkę odtłuścić. Docisk 30 s,
   klej wiąże kilka minut. Kostki nie mogą dotykać ramy. Dwa wzorce 460 mm od siebie widzą obrót ramy (rozdz. 5);
   jeden nie widzi obrotu wokół punktu leżącego blisko niego.

## 3. Kiedy NIE wolno zaczynać pracy

Każdy punkt jest twardym warunkiem. Operator odhacza listę w ioSender, zanim uruchomi skan (docs/04 E).

| warunek | sprawdzenie |
|---|---|
| posadzka mokra, zaolejona, z mleczkiem cementowym, z luźnym kruszywem lub folią pod którąkolwiek stopką | oględziny, przetarcie dłonią |
| któraś stopka nieobciążona | szczelinomierz 0,05 mm (rozdz. 2 pkt 3) |
| brak balastu albo worek poza znacznikiem | oględziny |
| **posadzka bez próby ciągnięcia na miejscu**, albo próba < 106 N | rozdz. 4b – na każdej nowej posadzce i po każdym przestawieniu na inny rodzaj nawierzchni |
| nachylenie posadzki pod ramą > 2 % (20 mm/m) | poziomica; mapa sondy też to pokaże – skan przerwie się na zakresie Z |
| wzorzec S7 lub S7b nieprzyklejony albo pomiar bazowy któregoś wzorca nieudany | `wykonaj_sekcjami` nie zacznie (koniec „brak_wzorca”) |
| odciąg nie działa albo filtr nie był otrzepany | START nie załączy K1 bez prądu odciągu (docs/13); przepływ wg T-P1 |
| nie ma drugiej osoby w zasięgu wzroku przy pracy u klienta | organizacja pracy |

## 4. Pomiar przyczepności (T-B1) – plan

### 4a. Odbiór (etap 2, docs/14): pełny pomiar na płycie testowej

- **Konfiguracja**: maszyna kompletna z frezarką, balast docelowy 2 × 11,35 kg w miejscu docelowym, 6 stopek.
- **Nawierzchnie** (te same płyty betonowe 2 × 1 m albo posadzka warsztatu):
  - **czysta**: odkurzona M i przetarta na wilgotno, sucha;
  - **zapylona**: po odkurzeniu rozsiać równomiernie 20 g/m² pyłu z worka odkurzacza po frezowaniu betonu
    (przesianego przez sito 0,5 mm), także pod stopkami.
- **Kierunki**: +X, −X, +Y, −Y. Siła przyłożona poziomo w osi zespołu na wysokości poprzeczki (pas
  parciany wokół poprzeczki, nie za belkę), dynamometr T4 w trybie PEAK. Ciągnięcie powoli: ~10 N/s.
- **Wykrycie początku poślizgu**: czujnik zegarowy T2 na podstawie magnetycznej na osobnym ciężarku stalowym
  (nie na ramie), końcówka na stopce narożnej. Poślizg = 0,05 mm trwałego przesunięcia. Siła z PEAK
  w tej chwili. Ten sam test pokazuje, czy guma się odkształca (powrót po zdjęciu siły) czy ślizga
  (przesunięcie zostaje).
- **Powtórzenia**: 5 na kierunek i nawierzchnię, po każdym rama wraca na miejsce i stopki są sprawdzane.
  Razem 40 prób.
- **Wynik**: F_poślizgu = min po kierunkach z (średnia − 2 σ) dla nawierzchni zapylonej. μ = F / (m·g).
- **Próba obrotowa** (dodana po docs/09 rozdz. 4): siła skrawania działa przy frezie, a nie w osi ramy, więc
  rama może ruszyć obrotem wokół jednej stopki przy sile mniejszej niż w przesunięciu (obliczenie: 78 N
  zamiast 116 N, przy równym nacisku na stopki – oszacowanie). Wózek ustawić tak, by frez stał w narożniku
  pola X max / Y min. Pas wokół płyty wózka Z, jak najniżej, ciągnięcie poziomo, prostopadle do odcinka
  frez – stopka narożna tylna lewa (i lustrzanie: narożnik X min / Y min, stopka tylna prawa). Czujnik
  zegarowy na stopce narożnej przedniej po stronie frezu. 5 powtórzeń na stronę, nawierzchnia zapylona.
- **Kryterium**: F_poślizgu w przesunięciu ≥ **106 N** oraz siła ruszenia w próbie obrotowej ≥ **78 N**.
  Wtedy próg wstrzymania nadzoru f_stop = 62,4 N (docs/11) jest ≤ 0,8 × siła ruszenia ramy. Dodatkowo siła
  utknięcia silników Y (T-M4, postój i ruch) < 0,8 × F_poślizgu.
  Wynik zmierzony wpisać do `parametry.py` (MI_GUMA_BETON_PYL) i przeliczyć docs/02 i docs/09.
  Do tego czasu obowiązują wartości projektowe.
- **Przy wyniku < 106 N albo < 78 N w próbie obrotowej**:
  - więcej balastu, przy czym próba powtarza się z nową masą;
  - inna guma stopek;
  - mniejszy posuw, bo F_dop maleje razem z poślizgiem.
  Maszyna nie przechodzi do etapu 3, dopóki warunek nie jest spełniony.

### 4b. Na miejscu u klienta (każda nowa posadzka): próba skrócona

Po montażu (rozdz. 2) dynamometr na poprzeczce, ciągnięcie w +X i +Y do **106 N** i puszczenie, potem próba
obrotowa z 4a (frez w narożniku pola) do **78 N** i puszczenie. Przesunięcie
mierzy się sondą na wzorcach S7 i S7b (pomiar przed i po; funkcje `nadzor.scenariusze.pomiar_wzorca` i `ruch_ramy`).
Przesunięcie > 0,05 mm w którąkolwiek stronę w którymkolwiek narożniku pola oznacza: **nie zaczynać** na tej
posadzce bez zmian z rozdz. 4a. Wynik idzie do dziennika zadania.

## 5. Kontrola między sekcjami zadania (oprogramowanie, działa bez AI)

`nadzor/sekcje.py` (test `tests/test_sekcje.py`):
1. Plik **z CAM** (przed korektą autolevel) dzieli się na sekcje po 2 pełne kontury. Każda sekcja włącza
   wrzeciono z obrotami z CAM, a kończy M5 i Z w górze; kolejność `M3` / `G0 Z` / `G0 X Y` na początku pliku
   i liczba bloków `M3…M5` nie mają znaczenia. Koniec pliku (odjazd, `M30`) trafia tylko do ostatniej sekcji.
   Plik już skorygowany, z `G91`, sondowaniem, `M0`/`M6` albo cięciem przy wyłączonym wrzecionie jest
   odrzucany z podaniem przyczyny.
   Korekta autolevel wykonuje się **dla każdej sekcji osobno** (`przygotuj` w `wykonaj_sekcjami`), zanim ruszy
   pierwsza – błąd korekty którejkolwiek sekcji zatrzymuje wszystko przed pierwszym ruchem. Każda sekcja ma
   więc własny test „sonda schowana” (`G38.5`) i własne przejazdy na `z_max`.
2. Przed pierwszą sekcją sonda mierzy wzorce S7 i S7b (na każdym wierzch i dwa skosy 45°, oba przy jednym
   rozłożeniu sondy). Skos przelicza przesunięcie
   XY na różnicę Z, więc sonda Z mierzy też X i Y. Mierzy **stopka sondy bocznej**: oś Z jedzie w górę,
   operator rozkłada sondę (`SondaBoczna.rozloz`), nad punkty wzorca jedzie stopka (frez 60 mm obok), po
   pomiarze operator chowa sondę. Nadzór sprawdza wejście sondy w raporcie: po rozłożeniu brak `Pn:P`, po
   schowaniu `Pn:P`. Niezgodność = STOP (koniec „sonda”), bo frezarka nie może ruszyć z rozłożoną sondą.
3. Po każdej sekcji pomiar wzorców się powtarza. Z przesunięć obu wzorców `ruch_ramy` liczy ruch ramy jak
   bryły sztywnej: przesunięcie i kąt obrotu (różnica przesunięć prostopadła do odcinka S7–S7b podzielona przez
   jego długość 460 mm). Z nich liczy przesunięcie w narożnikach obszaru cięcia (prostokąt XY programu z CAM)
   i w punktach wzorców. Przesunięcie > **0,05 mm** w X lub Y w którymkolwiek z tych punktów oznacza STOP.
   STOP także wtedy, gdy odległość między wzorcami zmieniła się o > 0,05 mm (rama sztywna nie może jej zmienić,
   więc któryś wzorzec się odkleił albo pomiar jest błędny – komunikat „pomiary wzorców niespójne”). Przy STOP:
   - kolejne sekcje nie są wysyłane;
   - mapa autolevel jest unieważniona (`Sesja.nowa_rama`);
   - komunikat dla operatora: sprawdzić balast i stopki, potem `$H`, nowe G54, nowy skan i pomiar
     podkładki; frezu nie trzeba mierzyć ponownie.
   Sekcję, w której nastąpił poślizg, ocenia się wzrokowo i pomiarem.
4. Program nigdy sam nie wznawia (`~`, `$X` – zakazane, test `test_bez_ai.py`). Wznowienie to nowy plik
   po nowym skanie, uruchomiony ręcznie.

Ograniczenie: poślizg w trakcie sekcji psuje tę sekcję. Długość sekcji jest kompromisem między czasem
pomiaru wzorców (~40 s na wzorzec, 3 dotknięcia; czas dla dwóch wzorców NIEZWERYFIKOWANE) a wielkością
możliwej szkody. Test T-N3: rozrzut pomiaru wzorca bez ruchu ≤ 0,03 mm i przesunięcie ramy o 0,5 mm odczytane
±0,05 mm. **NIEZWERYFIKOWANE** na sprzęcie.

Dlaczego dwa wzorce: rama może obrócić się wokół stopki, nie przesuwając się (siła boczna frezu w narożniku pola,
docs/09 rozdz. 4). Jeden wzorzec widzi wtedy tylko ruch własnego punktu. Przy obrocie wokół punktu 217 mm od S7
w narożniku pola zostaje do 0,206 mm niewykrytego przesunięcia (obliczenie, przy kryterium 0,05 mm). W symulacji
cyklu (docs/18 scenariusz C) obrót 0,05° wokół S7 przy samym S7 przechodzi wszystkie 3 sekcje, a przy S7 i S7b
zatrzymuje się po 1. sekcji (obrót +0,0512°, w narożniku obszaru 0,267 mm).

## 6. Kotwienie (opcja – nie każde zlecenie)

Cztery zdejmowane **stopki kotwiące**: odcinki 60 mm kątownika stalowego 60×60×5 S235 (BOM R11, rysunek
`cad/dxf/kotwa_katownik.dxf`, `docs/img/plaska_kotwa_katownik.png`). Półka pionowa przykręcona do zewnętrznej
ściany poprzeczki (2 × M5×10 ISO 7380 + podkładka + nakrętka T w bocznym rowku, X ±200 mm), półka pozioma
leży na posadzce i jest przykręcona wkrętem do betonu 7,5×60 z łbem sześciokątnym i kołnierzem (R12). Otwory M5 są
podłużne w pionie (±5 mm), więc kątownik dosuwa się do posadzki **po** wypoziomowaniu stopkami M10. Model
uproszczony i 1:1 je zawiera (`P.STOPKI_KOTWIACE`), kolizje sprawdzone w położeniach skrajnych. Wersja drewniana
ich nie ma.

### Kiedy kotwić

| kotwić | nie kotwić (rozdz. 2–4 wystarczają) |
|---|---|
| próba 4b < 106 N i nie da się dołożyć balastu ani zmienić gumy | próba 4b ≥ 106 N |
| grawer w strefie z kruszywem (ziarno granitu: chwilowo 135 N > poślizg ramy, docs/11 S4) | grawer w zaprawie, płytce lub drewnie |
| posadzka pochylona 1–2 % (rama „zjeżdża” przy drganiach) | posadzka, w której nie wolno wiercić: ogrzewanie podłogowe, izolacja przeciwwilgociowa, posadzka zabytkowa, żywica, płytki |
| długie zadanie bez stałego nadzoru drugiej osoby | brak **pisemnej zgody klienta** na 4 otwory Ø6 |

Warunki posadzki: beton ≥ 100 mm; wkręt ≥ 40 mm od krawędzi płyty, rysy i dylatacji; brak instalacji w podłodze
(wykrywacz przewodów i rur przed wierceniem – NIEZWERYFIKOWANE, nie w BOM). Wkręty do betonu nie rozpierają
otworu, więc mała odległość od krawędzi jest dopuszczalna, ale tylko według karty producenta.

### Procedura

1. Montaż bez kotwienia (rozdz. 2 pkt 1–4): czyszczenie, poziomowanie, 6 stopek obciążonych, balast.
2. Kątowniki luźno na M5 (nakrętki T w bocznym rowku poprzeczek, X ±200 mm – znaczniki na profilu), dosunąć do
   posadzki, dokręcić M5 (~3 N·m, klucz imbusowy 3 mm z T3 – bez dynamometru, siła ręki NIEZWERYFIKOWANE).
   Jeżeli kątownik nie sięga posadzki albo w nią naciska, wysokość ramy jest poza 30–40 mm: poprawić stopki M10.
3. Wiercenie **przez otwór Ø8,5 w kątowniku**: młotowiertarka SDS-plus (nie w BOM), wiertło Ø6 (R12b; w USA
   3/16" z zestawu R12), głębokość ≥ 65 mm (znacznik na wiertle), prostopadle. Pył krzemionkowy: odsysanie
   przy wiertle odkurzaczem klasy M, półmaska P100, prowadnice Y przykryte (docs/05). Otwór odessać (nie wydmuchiwać – pył krzemionkowy).
4. Wkręt wkręcać wkrętarką **bez udaru**, dokręcić kluczem 13 do 20 N·m (karta producenta; bez dynamometru
   NIEZWERYFIKOWANE). Za mocno = zerwany gwint w betonie: wtedy nowy otwór ≥ 2 Ø obok, nie dokręcać dalej.
5. Wzorce S7 i S7b przykleić (rozdz. 2 pkt 5) i zmierzyć bazowo.
6. **Próba ciągnięcia zakotwionej ramy**: jak 4b, ale do **2 × 135 = 270 N** w +X, −X, +Y, −Y (T4: 500 N /
   PL: 50 kg ≈ 490 N). Przesunięcie po zdjęciu siły (wzorce S7 i S7b, narożniki pola wg `ruch_ramy`) ≤ 0,05 mm w każdą stronę. Przy wyniku gorszym:
   dokręcić M5, sprawdzić wkręty – bez zaliczonej próby zakotwiona rama nie jest „zakotwiona”.
7. Kontrola wzorca między sekcjami (rozdz. 5) **zostaje** – kotwienie zmniejsza ryzyko, ale go nie wyłącza.
8. Temperatura: rama aluminiowa rośnie względem posadzki (tabela niżej). Kotwić, gdy maszyna jest w
   temperaturze hali (≥ 1 h po wniesieniu). Gdy hala zmieni się o > 10 K od zakotwienia: poluzować M5 o ¼ obrotu
   i dokręcić (wkrętów nie ruszać), potem nowy pomiar bazowy S7 i S7b.
9. Demontaż: wykręcić wkręty, zdjąć kątowniki. Otwory Ø6 wypełnić zaprawą naprawczą albo zostawić klientowi
   wg ustaleń z protokołu (zgoda z pkt „Kiedy kotwić”). Wkrętów do betonu nie używać ponownie.

### Obliczenia (generowane: `python calc/kotwienie.py`)

<!-- kotwienie:start (calc/kotwienie.py) -->

Siła obliczeniowa **134,6 N** (szczyt S4, ziarno granitu – docs/11), cała na 4 kątownikach (tarcie stopek pominięte): 33,65 N na kątownik. Kątownik 60×60×5 S235, odcinek 60 mm, I = 625 mm⁴.

| sprawdzenie | wynik | warunek | uwagi |
|---|---:|---|---|
| ugięcie półki pionowej w Y (wspornik, ramię 42,5 mm) | 6,9 µm | ≤ 50 µm – OK | E stali 200 GPa |
| jw. + obrót naroża (półka pozioma do kołnierza wkrętu, a = 24,0 mm) – górna granica | 18,6 µm | ≤ 50 µm – OK | naroże nieoparte o posadzkę |
| jw. dla kątownika z BOM USA 2,5"×3/16" (t = 4,76 mm) | 21,5 µm | ≤ 50 µm – OK | sztywność ×0,86 |
| docisk M5 potrzebny w X (tarcie stal–Al μ 0,2, 8 śrub) | 84 N na śrubę | ≤ docisk z 3 N·m ≈ 3000 N (×36) | wzdłuż rowka nakrętka T trzyma tylko tarciem; μ i K = 0,2 NIEZWERYFIKOWANE |
| docisk wkrętu do betonu potrzebny (μ stal–beton 0,3, 4 wkręty) | 112 N na wkręt | docisk z 20 N·m – NIEZWERYFIKOWANE | otwór Ø8,5 na Ø7,5: luz 1 mm, bez docisku rama przesunie się o luz; próba rozdz. 6 |
| rozszerzalność Al–beton w Y przy ΔT 10 K (rozstaw wkrętów 1015 mm) | 112 µm, siła ≤ 273 N na kątownik | przejmują zginane półki | siła wewnętrzna – rama nie przesuwa się względem wzorca S7 |
| rozszerzalność w X (kątowniki tej samej poprzeczki, rozstaw 400 mm) | 44 µm; pełne zablokowanie ≈ 2725 N | nośność tarcia jednego kątownika ≈ 1200 N → złącze M5 przesuwa się od ΔT ≈ 4,4 K | przesuw symetryczny, ≤ 22 µm na stronę; przy ΔT > 10 K poluzować i dokręcić M5, nowy pomiar bazowy S7 (rozdz. 6) |
| masa kątowników (bez wkrętów) | 1,08 kg | – | 0,27 kg/szt.; poza masą maszyny, montowane tylko przy kotwieniu |
| wysokość ramy, przy której kątownik sięga posadzki | H_STOPA 30–40 mm | projekt 35 mm | otwory podłużne ±5 mm |

Wkręt do betonu 7,5×60: wiertło Ø6, głębokość otworu ≥ 65 mm, moment 20 N·m, posadzka ≥ 100 mm, od krawędzi płyty, rysy i dylatacji ≥ 40 mm (karta producenta). Nośność w konkretnej posadzce – NIEZWERYFIKOWANE, dlatego próba ciągnięcia jest warunkiem pracy.

<!-- kotwienie:koniec -->

Zakotwiona rama nie zmienia obliczeń ugięć osi (docs/02, docs/09): kątowniki są poza drogą siły narzędzie –
prowadnice i tylko zastępują tarcie gumy jako podparcie poziome całej ramy.
