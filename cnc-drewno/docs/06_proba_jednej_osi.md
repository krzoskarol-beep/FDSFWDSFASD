# 06. Najtańsza próba jednej osi – oś X bez skrawania

**Cel:** zanim kupi się frezarkę, oś Y, stół Z i odciąg (ok. 680 USD), sprawdzić na jednej osi
te założenia, od których zależy wybór konstrukcji i które są tylko oszacowane: tarcie, luz
napędu śrubowego, sztywność wózka X na torze 2080 i siłę utknięcia silnika przy ograniczonym prądzie.
Bez frezarki, bez skrawania, bez zasilania sieciowego czegokolwiek poza zasilaczem 24 V w puszce.

**Dlaczego oś X:** ma najwięcej nowych elementów względem PR #17 (tor 2080, nowe rozstawienie
kółek, jarzmo nad torem) i najsłabsze ogniwo łańcucha (napęd X 423 N/mm, pochylenie wózka X
462 N/mm, obrót wokół pionu 399 N/mm – docs/02 rozdz. 3, docs/10). Jeden silnik, jedna śruba, jedna krańcówka.

**Koszt:** ok. **389 USD** części, które zostają w maszynie, + ok. 35 USD narzędzi pomiarowych
(czujnik zegarowy ze statywem, waga hakowa) – lista z linkami: `bom/BOM.md`, rozdział „Najtańsza
próba jednej osi”. Nie kupuje się nic, co po próbie idzie do kosza.

## Stanowisko

```
  [klocek] ===== rura 1×2" + tor 2080 (nitonakrętki M5) ===== [klocek]
     |  KFL08                wózek X (płyta 150×150, 4 kółka)       uchwyt NEMA17 + sprzęgło + silnik
  ścisk do stołu warsztatowego                                      ścisk do stołu warsztatowego
```

- Rura z torem 2080 leży na dwóch klockach drewnianych 680 mm od siebie, przykręcona obejmami/ściskami
  do stołu warsztatowego (płyty wózków Y nie są potrzebne – zastępują je klocki).
- Płyta wózka X: wiercona z szablonu 1:1 (`cad/out/szablony_1do1.pdf`, strona `plyta_wozka_X_2080`;
  wiertarka stołowa, bez CNC i bez zamawiania cięcia). Jarzmo nakrętki: `jarzmo_X_poziome`,
  `jarzmo_X_pionowe`, 2 × `katownik_jarzma` z R4.
- Śruba Tr8x8 685 mm (z modelu 1:1): KFL08 na jednym klocku, uchwyt NEMA17 + sprzęgło na drugim.
- SKR Pico + grblHAL, LRS-150-24 w zamkniętej puszce, **E-stop NC w zasilaniu sterownika silników**,
  krańcówka X. `$100 = 400` kroków/mm (200 × 16 / 8).
- Zamiast frezu: **ramię pomiarowe** – kątownik Al przykręcony do płyty X, koniec 147 mm pod osią
  belki i 128 mm przed nią (ta sama geometria co koniec frezu). Ramię ugina się samo, dlatego
  sztywność wózka mierzy się **na płycie** (dwa czujniki 100 mm od siebie), a nie na końcu ramienia.

## Pomiary (kolejność; każde kryterium niespełnione zatrzymuje dalsze zakupy)

| id | co | jak | przewidywanie (docs/02) | kryterium |
|---|---|---|---|---|
| **P-0** | E-stop | ruch 1500 mm/min, wciśnięcie | — | ruch staje < 0,5 s; po zwolnieniu brak ruchu bez `$X` |
| **P-1** (T-1a) | tarcie wózka | nakrętka odpięta od jarzma, waga hakowa ciągnie wózek wolno wzdłuż toru; 3 położenia; przed i po regulacji mimośrodów (docisk: koło nie obraca się palcami bez przesuwu wózka) | X: 3 N założone | ≤ 5 N; jeśli więcej – luz sprężysty rośnie proporcjonalnie (2·F/k) |
| **P-2** (T-1b) | siła utknięcia vs prąd | waga hakowa zaczepiona o stały punkt, wózek odjeżdża 100 mm/min; odczyt przy zgubieniu kroków; prąd 26 / 50 / 70 % | statycznie 66 / 127 / 178 N (η śruby 0,55 założone) | zależność monotoniczna; **prąd trybu bez ścisków ustawić tak, by siła utknięcia ≤ 0,8 × siła poślizgu ramy z T-2** |
| **P-3** (T-3a) | luz (lost motion) | czujnik na płycie wózka w osi śruby; `G91 G1 X1 F300`, `X-1`, odczyt; 10 powtórzeń w 3 położeniach (końce, środek) | 0,03–0,09 mm | **≤ 0,10 mm** (TOL_LUZ); > 0,08 → podkładka falista przy KP08 (U2, docs/10); 0,10–0,15 → druga nakrętka POM z NS3 albo nakrętka mosiężna z napięciem sprężyną; > 0,15 → stop, przemyśleć napęd |
| **P-4** (T-3b) | sztywność napędu X | czujnik jak P-3, waga hakowa ciągnie płytę 50 N wzdłuż X, silnik trzyma (70 %) | 0,118 mm przy 50 N (k 423 N/mm) | k ≥ 300 N/mm |
| **P-5** (T-3b) | pochylenie wózka X | dwa czujniki na krawędzi płyty X, 100 mm od siebie w pionie; 50 N w X na ramieniu pomiarowym (147 mm pod osią belki) | różnica odczytów 0,074 mm (k na końcu frezu 462 N/mm) | k ≥ 0,7 × 462 = 323 N/mm; mniej → docisk mimośrodów, potem podkładki pod tor |
| **P-5b** (T-3b, nowy – docs/10) | obrót wózka X wokół pionu | 50 N w X na końcu ramienia pomiarowego (128 mm przed osią belki); dwa czujniki na przedniej ścianie płyty X mierzą w Y, 100 mm od siebie wzdłuż X | różnica 0,079 mm (k na końcu frezu 399 N/mm; ramię frez–nakrętka 158 mm) | k ≥ 0,7 × 399 = 280 N/mm; mniej → docisk mimośrodów; nadal mniej → kółka sztywniejsze (U6, docs/10) |
| **P-6** (T-3b) | przechył wózka X | jw., siła 50 N w Y na ramieniu, czujniki (pomiar w Y) na płycie 100 mm od siebie w pionie | różnica 0,072 mm (473 N/mm) | k ≥ 330 N/mm; to on zdecydował o torze 2080 |
| **P-7** | powtarzalność bazowania | `$H` 20×, czujnik na płycie po bazowaniu | — | rozrzut ≤ 0,02 mm |
| **P-8** | praca ciągła | 60 min ruchu tam i z powrotem 1500 mm/min, prąd 70 %; temperatura obudowy silnika; po próbie P-3 jeszcze raz | — | silnik ≤ 70 °C; luz po próbie nie większy o > 0,02 mm |

Przeliczenie P-5/P-6 na koniec frezu: Δ = różnica odczytów czujników odległych o 100 mm,
kąt θ = Δ / 100, ugięcie końca frezu od samego wózka = θ · 147 mm, sztywność k = F / (θ · 147).
Przykład: F = 50 N, Δ = 0,074 mm → θ = 0,00074 rad → 0,109 mm → k = 460 N/mm.

## Co próba rozstrzyga, a czego nie

- Rozstrzyga: śruba vs pasek **bez zgadywania** – jeśli P-3 i P-4 wyjdą lepiej od przewidywań,
  zapas na B rośnie; jeśli P-1 (tarcie) wyjdzie 2× większe, luz sprężysty też (wpisać do
  `parametry.py` i przeliczyć `make obliczenia`).
- Rozstrzyga: prąd trybu bez ścisków (P-2 razem z T-2 z docs/07).
- Nie rozstrzyga: sztywności frezarki w obejmie i stołu Z (oszacowania 2000 i 1500 N/mm – razem 14 %
  ugięcia X), zwisu szyn Y, odciągu – to etap 2 (docs/07).

## Następny krok po udanej próbie

Zamówić resztę ramy i oś Y (bez frezarki), złożyć bramę, powtórzyć P-3…P-6 dla Y, zmierzyć zwis szyn
krążkiem (T-3c), dopiero potem frezarka, stół Z i odciąg.
