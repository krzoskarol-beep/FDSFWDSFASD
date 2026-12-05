# 15. Mocowanie bez wiercenia i zapobieganie poślizgowi ramy

Zasada: rama **nie może ruszyć**. Poślizg trzeba zatrzymać, zanim zepsuje grawer, a nie wykrywać po szkodzie.
Ograniczenie prądu silników Y (docs/02 rozdz. 9) i limit siły w nadzorze (docs/10) **nie dowodzą**, że rama
stoi:
- tarcie gumy o zapyloną posadzkę jest szacunkiem (μ 0,35, NIEZWERYFIKOWANE);
- chwilowa siła z kruszywa przekracza próg. W symulacji S4: 135 N wobec 116 N poślizgu (docs/11), a nadzór
  1 Hz jej nie widzi;
- drgania frezowania zmniejszają tarcie statyczne;
- pył pod stopką zmienia się w trakcie pracy.

Dlatego są trzy warstwy:
1. Dociążenie i stopki (rozdz. 2).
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
4. Balast: 2 worki po 11,35 kg na poprzeczkach przednia/tylna, na środku, na znacznikach (taśma). Worek
   nie może dotykać toru Y, śruby Y ani przewodów.
5. Wzorzec poślizgu S7: kostka przyklejona taśmą VHB do posadzki w pasie poza polem, w zasięgu sondy, a poza zasięgiem frezu i osłony
   (G54 X 461 ±1, Y 100 ±1; `geometria.WZORZEC_G54`, zapasy w `cad/out/kolizje_akcesoria.md`). Przed klejeniem posadzkę odtłuścić. Docisk 30 s, klej wiąże
   kilka minut. Kostka nie może dotykać ramy.

## 3. Kiedy NIE wolno zaczynać pracy

Każdy punkt jest twardym warunkiem. Operator odhacza listę w ioSender, zanim uruchomi skan (docs/04 E).

| warunek | sprawdzenie |
|---|---|
| posadzka mokra, zaolejona, z mleczkiem cementowym, z luźnym kruszywem lub folią pod którąkolwiek stopką | oględziny, przetarcie dłonią |
| któraś stopka nieobciążona | szczelinomierz 0,05 mm (rozdz. 2 pkt 3) |
| brak balastu albo worek poza znacznikiem | oględziny |
| **posadzka bez próby ciągnięcia na miejscu**, albo próba < 106 N | rozdz. 4b – na każdej nowej posadzce i po każdym przestawieniu na inny rodzaj nawierzchni |
| nachylenie posadzki pod ramą > 2 % (20 mm/m) | poziomica; mapa sondy też to pokaże – skan przerwie się na zakresie Z |
| wzorzec S7 nieprzyklejony albo pomiar bazowy wzorca nieudany | `wykonaj_sekcjami` nie zacznie (koniec „brak_wzorca”) |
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
- **Kryterium**: F_poślizgu ≥ **106 N**. Wtedy próg wstrzymania nadzoru f_stop = 84,8 N (docs/11) jest
  ≤ 0,8 × F_poślizgu. Dodatkowo siła utknięcia silników Y (T-M4, postój i ruch) < 0,8 × F_poślizgu.
  Wynik zmierzony wpisać do `parametry.py` (MI_GUMA_BETON_PYL) i przeliczyć docs/02 i docs/09.
  Do tego czasu obowiązują wartości projektowe.
- **Przy wyniku < 106 N**:
  - więcej balastu, przy czym próba powtarza się z nową masą;
  - inna guma stopek;
  - mniejszy posuw, bo F_dop maleje razem z poślizgiem.
  Maszyna nie przechodzi do etapu 3, dopóki warunek nie jest spełniony.

### 4b. Na miejscu u klienta (każda nowa posadzka): próba skrócona

Po montażu (rozdz. 2) dynamometr na poprzeczce, ciągnięcie w +X i +Y do **106 N** i puszczenie. Przesunięcie
mierzy się sondą na wzorcu S7 (pomiar przed i po; funkcja `nadzor.scenariusze.pomiar_wzorca`). Przesunięcie
> 0,05 mm w którąkolwiek stronę oznacza: **nie zaczynać** na tej posadzce bez zmian z rozdz. 4a. Wynik idzie
do dziennika zadania.

## 5. Kontrola między sekcjami zadania (oprogramowanie, działa bez AI)

`nadzor/sekcje.py` (test `tests/test_sekcje.py`):
1. Program dzieli się na sekcje po 2 pełne kontury. Każda sekcja zaczyna się od M3, a kończy M5 i Z w górze.
2. Przed pierwszą sekcją sonda mierzy wzorzec S7 (wierzch i dwa skosy 45°). Skos przelicza przesunięcie
   XY na różnicę Z, więc sonda Z mierzy też X i Y.
3. Po każdej sekcji pomiar wzorca się powtarza. Przesunięcie > **0,05 mm** w X lub Y oznacza STOP:
   - kolejne sekcje nie są wysyłane;
   - mapa autolevel jest unieważniona (`Sesja.nowa_rama`);
   - komunikat dla operatora: sprawdzić balast i stopki, potem `$H`, nowe G54, nowy skan i pomiar
     podkładki; frezu nie trzeba mierzyć ponownie.
   Sekcję, w której nastąpił poślizg, ocenia się wzrokowo i pomiarem.
4. Program nigdy sam nie wznawia (`~`, `$X` – zakazane, test `test_bez_ai.py`). Wznowienie to nowy plik
   po nowym skanie, uruchomiony ręcznie.

Ograniczenie: poślizg w trakcie sekcji psuje tę sekcję. Długość sekcji jest kompromisem między czasem
pomiaru wzorca (~40 s, 3 dotknięcia) a wielkością możliwej szkody. Test T-N3: rozrzut pomiaru wzorca bez
ruchu ≤ 0,03 mm i przesunięcie ramy o 0,5 mm odczytane ±0,05 mm. **NIEZWERYFIKOWANE** na sprzęcie.
