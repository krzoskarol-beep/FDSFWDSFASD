# 14. Odbiór fizyczny i wymagania UE przed sprzedażą

**Nic z tego nie zostało wykonane – wszystkie wyniki: NIEZWERYFIKOWANE.** Zielone CI potwierdza tylko obliczenia,
symulacje, model CAD i logikę programów. Nie potwierdza maszyny i nie jest podstawą deklaracji zgodności ani
gotowości.

Progi ustalono **przed** próbą (2026-12-05, `parametry.py` i ten dokument). Zmiana progu po zobaczeniu wyniku
wymaga wpisu w docs/06 rozdz. „Historia kryteriów” z uzasadnieniem i podpisem zatwierdzającego.

## 1. Etapy, progi, zatwierdzający, blokady

Każdy etap kończy się protokołem: data, wykonujący, wyniki liczbowe, zdjęcia, podpis zatwierdzającego.
Niespełniony próg blokuje kolejne etapy. Wraca się do poprawki i powtarza cały etap.

| etap | testy (docs/06) | próg odbioru | zatwierdza | blokuje |
|---|---|---|---|---|
| **0. Przegląd elektryczny** (bez ruchu) | pomiar PE, izolacji, RCD; oględziny skrzynki wg docs/13 | wyniki w granicach EN 60204-1 rozdz. 18 i przepisów krajowych | elektryk z uprawnieniami | podanie napięcia na K1 i silniki |
| **1. Jedna oś** (Y; frezarka odłączona od sieci, wyjęta) | T-M3 luz, bazowanie 10×, krańcówki NC (przerwa przewodu = alarm), T-K1 dla Y | luz ≤ 0,10 mm; powtarzalność bazowania ≤ 0,02 mm (rozrzut 10 pomiarów czujnikiem); przerwa przewodu każdej krańcówki → alarm 3/3 | budujący + druga osoba (odczyt czujnika) | etap 2 |
| **2. Cały ruch bez zasilania frezarki** (lampka 230 V w gnieździe E3 zamiast frezarki) | T-M1, T-M2, T-M3 (X, Z), T-K1, T-S1, T-S2, T-L1, T-Z1, T-B1, T-M4, T-N3, T-G1 | wg docs/06; najważniejsze: X/Y ugięcie + ½ luzu ≤ 0,50 mm przy F_dop; opadanie Z ≤ 0,1 mm; czujnik długości σ ≤ 0,005 mm; siła poślizgu ramy (zapylona, min. z X i Y) ≥ **106 N** i próba obrotowa (frez w narożniku pola, docs/15 rozdz. 4a) ≥ **78 N**; siła utknięcia Y < 0,8 × zmierzony poślizg; wzorzec poślizgu: rozrzut ≤ 0,03 mm | budujący; T-B1 i T-Z1 z drugą osobą | etap 3 |
| **3. Awarie czujników i E-stop** (lampka zamiast frezarki) | T-E1…T-E8, T-L2 – każda awaria z docs/13 rozdz. 4 wywołana fizycznie (odpięty przewód, zworka, zablokowany tłoczek, odcięta sieć, odłączony USB) | 100 % zgodnie z kolumną „reakcja” docs/13; po każdej awarii brak samoczynnego restartu; E-stop: lampka gaśnie i ruch staje < 0,5 s | **specjalista ds. bezpieczeństwa maszyn** (obecny albo ocena nagrania i protokołu) | jakiekolwiek zasilenie frezarki |
| **4. Kontrolowana próba na płycie testowej** (frezarka, odciąg, PPE) | T-F1, T-P1, T-P2 (pył respirabilny), T-N1, T-N2; płyta chodnikowa 40×40 luzem, nie posadzka klienta | Fxy ≤ F_dop przy wybranym posuwie; przepływ odciągu ≥ 90 CFM na starcie i spadek ≤ 30 % po 20 min; T-P2: wynik laboratoryjny RCS ≤ NDS (rozdz. 4) | budujący; T-P2 – laboratorium akredytowane | etap 5 |
| **5. Ten sam grawer na kilku płytach** | T-G2 (płaska), T-G3 (pochylona 1 %), T-G4 (ta sama płyta po przestawieniu ramy), T-G5 (3 kolejne płyty tym samym frezem i po wymianie frezu) | głębokość: \|średnia T-G3 − średnia T-G2\| ≤ 0,30 mm, zakres na literze ≤ 0,50 mm; XY: ≤ 0,50 mm; **po przestawieniu ramy**: różnica średniej głębokości ≤ 0,15 mm i odległości charakterystycznych punktów ≤ 0,50 mm; **po wymianie frezu** (tylko nowy pomiar długości): różnica średniej głębokości ≤ 0,10 mm; **czas ustawienia** (od położenia ramy do startu pliku: balast, poziom, bazowanie, skan, pomiar podkładki i frezu) ≤ 30 min, mierzony 3× | budujący + odbiorca (klient/zleceniodawca) – pomiary wg docs/06 rozdz. „Tolerancje” | praca u klienta |

Praca u klienta wymaga dodatkowo, niezależnie od etapu 5:
- spełnienia warunków startu z docs/15 rozdz. 3 na danej posadzce (próba ciągnięcia na miejscu);
- oceny narażenia na pył u tego klienta (rozdz. 4).

## 2. Pomiary – kto i czym

- Długości i luz: czujnik zegarowy 0,01 mm (T2), suwmiarka cyfrowa, szczelinomierz.
- Siły: dynamometr 500 N z PEAK (T4). Pył: pompka osobista + cyklon + filtr, analiza w laboratorium (rozdz. 4).
- Wynik zapisuje ten, kto mierzy, w protokole papierowym albo w `protokoly/` (CSV z datą). Wartości liczone
  oznacza się „obliczone”, mierzone – „zmierzone”. Brak pomiaru = **NIEZWERYFIKOWANE**, nie „OK”.

## 3. UE – wymagania i dowody przed sprzedażą

Stan prawny na 2026-12-05. Dyrektywa maszynowa 2006/42/WE obowiązuje do 19.01.2027. **Od 20.01.2027 obowiązuje
rozporządzenie (UE) 2023/1230.** Maszyna wprowadzona na rynek po tej dacie musi spełniać rozporządzenie.
Listę ma potwierdzić specjalista. Nie jest to porada prawna.

| akt / norma | czego dotyczy | dowód w dokumentacji technicznej | stan |
|---|---|---|---|
| Rozporządzenie (UE) 2023/1230 (zał. III – zasadnicze wymagania) | cała maszyna | ocena ryzyka, instrukcja w języku kraju, deklaracja zgodności UE, oznakowanie CE, tabliczka znamionowa, dokumentacja techniczna przechowywana 10 lat | **brak** |
| procedura oceny zgodności | maszyna spoza zał. I (nie jest na liście maszyn wysokiego ryzyka – **do potwierdzenia**) → kontrola wewnętrzna produkcji (moduł A) | – | do potwierdzenia |
| EN ISO 12100 | ocena i zmniejszanie ryzyka | raport oceny ryzyka (zagrożenia: frez, pył, hałas, porażenie, ruch osi, opadanie Z, przewrócenie / przesunięcie ramy, zmęczenie operatora) | **brak** – zaczątek: docs/05, docs/13 rozdz. 4 |
| EN 60204-1 | wyposażenie elektryczne | schemat (docs/13), protokół pomiarów (etap 0) | schemat jest, pomiary – **brak** |
| EN ISO 13849-1/-2 | części układów sterowania związane z bezpieczeństwem | PLr dla funkcji z docs/13 rozdz. 6, obliczenie PL (MTTFd, DC, CCF), walidacja | **brak** |
| EN ISO 13850 | E-stop | kategoria zatrzymania 0/1, reset | **niezgodność do usunięcia** (docs/13 rozdz. 6 pkt 2) |
| EN ISO 14120, EN ISO 14119, EN ISO 13857 | osłony, blokady, odległości | rysunek osłony, ocena szczeliny szczotki | **brak** |
| dyrektywa EMC 2014/30/UE (EN 61000-6-2, -6-4) | kompatybilność elektromagnetyczna | badania w laboratorium albo ocena zespołu z części z CE | **brak** |
| LVD 2014/35/UE | cele bezpieczeństwa elektrycznego realizowane przez zasadnicze wymagania dla maszyn | jak EN 60204-1 | – |
| RoHS 2011/65/UE, WEEE 2012/19/UE | substancje, rejestracja producenta zużytego sprzętu | deklaracje dostawców części, rejestracja BDO (PL) | **brak** |
| hałas (zał. III rozporządzenia) | deklaracja emisji hałasu w instrukcji | pomiar poziomu A (EN ISO 3744/3746) | **brak** |
| EN 1093-1 (ocena emisji substancji z maszyn) | emisja pyłu | metoda i wynik pomiaru emisji przy odciągu | **brak** |
| odkurzacz: EN 60335-2-69 zał. AA | klasa pyłu M/H | karta odkurzacza X1 (klasa M) | do sprawdzenia przy zakupie |
| dyrektywa 2004/37/WE zm. 2017/2398 (krzemionka krystaliczna, frakcja respirabilna, wartość wiążąca 0,1 mg/m³) | **pracodawca użytkownika** – ocena narażenia | instrukcja maszyny musi podać zagrożenie, wymagany odciąg i PPE; użytkownik mierzy narażenie (rozdz. 4) | instrukcja – zaczątek docs/05 |
| licencje (`LICENSE`, cnc-drewno/docs/00) | prawo do sprzedaży | z LowRider V4 (CC BY-NC-SA 4.0) i Compass nie skopiowano plików – NC/SA nie dotyczy; firmware grblHAL (GPL v3): kod źródłowy dla nabywcy; licencja ioSender do sprawdzenia; repozytorium: wszelkie prawa zastrzeżone do decyzji właściciela | GPL i ioSender – do załatwienia przed sprzedażą |

## 4. Pył respirabilny – jak to zweryfikować (brak widocznego pyłu nie jest dowodem)

Frakcja respirabilna (< ~10 µm, mediana 4 µm wg EN 481) jest niewidoczna. Latarka przy szczotce pokazuje tylko
duże cząstki. Weryfikacja T-P2:
1. Pomiar osobisty w strefie oddychania operatora, zgodnie ze strategią EN 689:
   - pompka osobista z cyklonem respirabilnym (np. 2,2–2,5 l/min, wg zaleceń laboratorium) i filtrem;
   - czas pobierania co najmniej cała zmiana próbna, minimum 2 h frezowania;
   - próbka tła poza strefą.
2. Analiza zawartości krystalicznej krzemionki w laboratorium akredytowanym (dyfraktometria XRD albo FTIR,
   np. ISO 16258-1/-2 albo NIOSH 7500/7602). Wynik w mg/m³ przeliczony na 8 h.
3. Kryterium: wynik ≤ wartość dopuszczalna w kraju pracy (UE: 0,1 mg/m³; PL NDS 0,1 mg/m³). Przy wyniku
   powyżej 0,1 × NDS (próg z EN 689 dla małej liczby pomiarów) potrzeba kolejnych pomiarów.
4. Do czasu wyniku: półmaska P100/FFP3 obowiązkowa, strefa 2 m, sprzątanie wyłącznie odkurzaczem klasy M/H.

Koszt T-P2: **NIE WYCENIONE** (usługa laboratorium higieny pracy). Bez T-P2 maszyna nie może pracować
zarobkowo u klienta. Jest to warunek, nie zalecenie.
