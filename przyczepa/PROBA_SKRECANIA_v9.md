# Próba skręcania prototypu v9

Podłużnice R2 zostają ceownikami 120×50×3. Decyzja Karola: bez zamiany na rurę zamkniętą. Zamiast tego prototyp przechodzi próbę skręcania.

**Przyczepy nie używać z ładunkiem przed zaliczeniem tej próby.** Nie wjeżdżać motocyklem, nie przewozić ładunku i nie jechać z obciążoną przyczepą, dopóki protokół nie ma wyniku „zaliczona”.

To procedura warsztatowa. Kryteria liczbowe poniżej są **założeniami inżynierskimi**, nie wymaganiami normy. Nie powołuję się tu na normę próby skręcania.

## Skąd obciążenie

Z `wyniki/analiza_v9.json`, przypadek Fat Boy:

| Wielkość | Wartość | Skąd |
|---|---:|---|
| Nacisk osi | 575,7 kg | masa z Fat Boyem minus nacisk na hak |
| Nacisk na koło | 287,8 kg, ok. 288 kg | połowa nacisku osi |
| Moment kontrolny | 847 Nm | 30% nacisku koła razy ramię 1000 mm przyjęte w obliczeniu |

Rachunek momentu: 0,30 × 287,8 kg × 9,81 N/kg × 1,000 m = 847 Nm. Udział 30% i ramię 1000 mm to założenia obliczenia v9, nie pomiar z drogi.

Na prototypie siłę przykłada się na wolnym narożniku ramy. Rozstaw środków podłużnic R2 w STEP v9 wynosi 950 mm. Siła dająca ten sam moment 847 Nm:

847 Nm / 0,950 m = 892 N, czyli **91 kg**.

Obciążenie próby: **91 kg** na wolnym narożniku. Jeśli waga albo dynamometr pokaże inną siłę, moment liczyć jako siła × 0,950 m i porównać z 847 Nm. Próby nie zaliczać przy momencie mniejszym niż 847 Nm.

## Stan prototypu

- Rama złożona, skręcona momentami z raportu, ze stężeniami, podłogą, osią i kołami.
- Najazd w pozycji transportowej, odciągi i sworzeń blokady założone.
- Podpory tylne złożone do jazdy.
- Bez motocykla i bez innego ładunku.
- Przyczepa odpięta od auta, na równym, twardym podłożu.
- Próbę robią dwie osoby. Nikt nie stoi pod uniesioną ramą.

## Podparcie ramy

Koła zostają na ziemi tylko jako zabezpieczenie. Pomiar skręcania ramy robi się na podporach pod ramą, żeby ugięcie opon nie weszło do wyniku.

Cztery punkty pod środnikami podłużnic, przy końcach R2:

| Punkt | X, mm | Strona | Rola |
|---|---:|---|---|
| A | 950 | prawa, środek R2 | podpora stała |
| B | 950 | lewa, środek R2 | podpora stała |
| C | 3200 | prawa, środek R2 | podpora stała |
| D | 3200 | lewa, środek R2 | narożnik wolny |

Trzy punkty A, B i C stoją na jednakowych podporach, na tej samej wysokości. Punkt D jest wolny: można go obciążyć albo unieść.

Kliny i podkładki pod podporami tak, żeby przed obciążeniem rama nie kołysała się na A–B–C. Koło podporowe dyszla może zostać opuszczone jako zabezpieczenie, ale nie może przenosić głównego ciężaru próby. Jeśli dyszel zaczyna dźwigać ramę, próbę przerwać i ustawić podpory od nowa.

Powtórzyć całą próbę z wolnym narożnikiem po drugiej stronie: podpory A, B i D stałe, wolny punkt C. Zaliczenie wymaga obu stron.

## Czym i gdzie mierzyć

Przed obciążeniem, przy obciążeniu i po odciążeniu:

1. **Poziomica cyfrowa** na górnej półce każdej podłużnicy, przy X = 950 mm i przy X = 3200 mm, w poprzek ramy. Zapisać kąt przechyłu w stopniach.
2. **Czujnik zegarowy** albo drugi czujnik przemieszczenia, pionowo, pod wolnym narożnikiem D, potem pod C. Zero ustawić przed obciążeniem.
3. **Czujniki albo poziomica na podporach A, B i C**, żeby odjąć osiadanie podpór. Do wyniku wchodzi przemieszczenie wolnego narożnika minus średnie osiadanie trzech podpór.
4. Siła: waga pod obciążnikiem albo dynamometr na śrubie rzymskiej. Obciążnik dokładać stopniowo: 30 kg, 60 kg, 91 kg.

Kąt skrętu z przemieszczenia:

kąt [°] = arctan(ugięcie wolnego narożnika po odjęciu osiadania / 950 mm) × 180 / π

Kąt z poziomicy: różnica przechyłu poprzecznego przy X = 3200 mm i przy X = 950 mm. Do zaliczenia brać większy z obu kątów.

## Kryterium zaliczenia

Wszystkie punkty są **założeniami inżynierskimi** tej procedury.

Przy momencie co najmniej 847 Nm, na każdej stronie:

- kąt skrętu ramy **nie większy niż 1,0°**;
- odpowiadające ugięcie wolnego narożnika **nie większe niż 17 mm** po odjęciu osiadania podpór. 950 mm × tan(1,0°) = 16,6 mm, zaokrąglone w górę do 17 mm;
- po zdjęciu obciążenia trwałe ugięcie wolnego narożnika **nie większe niż 2 mm**, a trwały kąt **nie większy niż 0,2°**;
- brak widocznego trwałego wygięcia ceownika, półki albo stężenia;
- śruby narożników K1, stężeń, osi i dyszla bez poluzowania. Po próbie sprawdzić moment: M10 48 Nm, M12 84 Nm, chyba że dostawca śrub podał inny;
- spoiny i połączenia śrubowe bez pęknięć, bez wyrwanych otworów i bez szczeliny, której nie było przed próbą.

Przekroczenie któregokolwiek punktu oznacza, że próba nie jest zaliczona.

## Gdy próba nie przejdzie

1. Przerwać. Przyczepy nadal nie używać z ładunkiem.
2. Sprawdzić dokręcenie śrub, osadzenie stężeń i czy podpory nie osiadły. Jeśli to była przyczyna, poprawić i powtórzyć próbę od zera.
3. Jeśli rama skręca się za mocno przy poprawnym montażu, dodać **dodatkowe stężenia krzyżowe** z płaskownika, w polach między poprzeczkami, poza obecnymi czterema stężeniami. Potem powtórzyć próbę.
4. Jeśli nadal nie przejdzie, **zamknąć ceowniki podłużnic płaskownikiem** przyspawanym do krawędzi półek, na długości R2, z otworami odpływowymi. To zmiana konstrukcji. Po spawaniu powtórzyć próbę na obu stronach.
5. Zamiana na rurę zamkniętą zostaje poza tą decyzją. Wraca tylko wtedy, gdy Karol ją zmieni.

Każdą poprawkę wpisać do protokołu. Zaliczenie po poprawce wymaga pełnej próby, nie samego oglądu.

## Protokół

Zapisać datę, kto mierzył, siłę i moment na każdej stronie, kąty i ugięcia przed obciążeniem, przy 91 kg i po odciążeniu, wynik kontroli śrub i połączeń, oraz czy próba jest zaliczona. Zdjęcie ustawienia podpór dołączyć do papierów budowy.
