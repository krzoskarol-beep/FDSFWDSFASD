# 07. Symulacja autolevelu – wyniki (bez maszyny)

> Wygenerowane przez `python scripts/sim_raport.py`. **To wynik obliczeń/symulacji, nie pomiar.**
> Model: geometria powierzchni, pozycja frezu i stopki sondy, logika G38.x grblHAL, alarmy,
> blokada wrzeciona. **Poza modelem:** ugięcie ramy i belki pod siłą skrawania, luzy, zużycie
> i bicie diamentu, drgania, pył pod stopką sondy w trakcie pracy, rozszerzalność cieplna.
> Te zjawiska sprawdza plan testów fizycznych (docs/06_plan_testow.md).

Zadanie testowe: kontury napisu „BETON” 336×70 mm + okrąg R70 (G2), głębokość 0.8 mm, 
próbkowanie dna co 0,5 mm; błąd = (prawdziwa powierzchnia − Z ostrza) − 0,8.

| scenariusz | próbek dna | głębokość min…max [mm] | średnia | max \|błąd\| | uwagi |
|---|---:|---:|---:|---:|---|
| płaska, siatka 100 mm | 4583 | 0.796 … 0.805 | 0.800 | **0.005** | weryfikacja max|Δ| 0.007 mm; Z wyj. -0.81…60.00 |
| pochylona 1 % / −0,5 %, siatka 100 mm | 4583 | 0.796 … 0.805 | 0.800 | **0.005** | weryfikacja max|Δ| 0.007 mm; Z wyj. -2.18…60.00 |
| pochylona, BEZ korekty (Z0 w środku) | 3827 | 0.001 … 3.404 | 1.484 | **2.604** | punkt odniesienia |
| nierówna, garb w węźle → zagęszczenie | 4583 | 0.760 … 0.839 | 0.813 | **0.040** | siatka 7×9, 28 dodatkowych pkt |
| nierówna, garb MIĘDZY węzłami, siatka 100 mm | 4583 | 0.679 … 1.315 | 0.839 | **0.515** | OGRANICZENIE – mapa przechodzi walidację |
| ten sam garb, siatka 25 mm nad zadaniem | 4583 | 0.786 … 0.861 | 0.803 | **0.061** | 16×16 = 256 pkt |
| pochylona, szum sondy σ = 0,01 mm | 4583 | 0.785 … 0.813 | 0.798 | **0.015** |  |
| pochylona, błąd kalibracji frezu +0,10 mm | 4583 | 0.700 … 0.700 | 0.700 | **0.100** | przenosi się 1:1 na głębokość |

![błędy](img/sym_bledy.png)

![głębokość XY](img/sym_glebokosc_xy.png)

## Wnioski

1. Na płycie płaskiej i pochylonej korekta odtwarza głębokość z dokładnością rzędu szumu sondy;
   bez korekty ta sama pochylona płyta daje rowek od 0 (część liter w ogóle nie powstaje) do 3,4 mm.
2. **Siatka widzi tylko to, co mierzy.** Lokalny garb (σ 40 mm) między węzłami siatki 100 mm
   przechodzi walidację i daje błąd > kryterium. Dlatego procedura robocza to: siatka 100 mm
   na cały obszar (poziomowanie, kontrola) + **siatka 25 mm nad obszarem zadania**
   (`siatka --zadanie plik.nc --krok 25`). Kontrola wzrokowa/łatą przed skanem zostaje obowiązkowa.
3. Błąd kalibracji Z frezu przenosi się 1:1 na głębokość – to dominujące źródło błędu
   systematycznego; stąd 3 punkty kalibracji i limit rozrzutu 0,10 mm.
4. Powtarzalność rozkładania sondy nie wpływa na głębokość (kalibracja „z mapy”),
   wpływa tylko na weryfikację (tolerancja 0,10 mm) – patrz test
   `test_powtarzalnosc_rozkladania_sondy_nie_wplywa_na_glebokosc`.
5. Kryteria bezpieczeństwa (alarmy, blokada, brak ekstrapolacji) – tabela testów w docs/03.
