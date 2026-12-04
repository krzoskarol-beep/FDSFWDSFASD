# 05. Symulacja ustawienia Z (wygenerowane)

> Generuje `python scripts/sim_drewno.py`. Wirtualna maszyna grblHAL (symulator z PR #17 + makro krążka `G38.2` → `G10 L20 P1`), zadanie: napis „DREWNO” + okrąg, V-carve głębokości 1,0 mm. **To symulacja geometrii i logiki, nie pomiar** – nie ma tu ugięć (docs/02), luzów ani bicia frezu.

## 1. Tryb płaski: krążek Z0 + test płaskości 5 punktów

Krążek h = 25,0 mm, szum czujnika ±0,005 mm. Decyzja: rozrzut 5 punktów ≤ 0,10 mm → jedno Z0; więcej → mapa albo wyrównanie materiału.

| powierzchnia | rozrzut 5 pkt [mm] | decyzja | błąd głębokości w trybie płaskim [mm] | punktów rowka | blokady G38.5 w pliku |
|---|---:|---|---:|---:|---:|
| płaska (MDF/sklejka) | 0,008 | jedno Z0 | 0,007 | 4155 | 2 |
| klin: deska zmienia grubość o 0,2 mm na 400 mm (rama stoi na płycie, więc liczy się tylko to) | 0,270 | **mapa** | 0,136 | 4155 | 2 |
| wygięta 0,15 mm na 600 mm | 0,056 | jedno Z0 | 0,067 | 4155 | 2 |
| wygięta 0,5 mm na 600 mm (deska paczona) | 0,182 | **mapa** | 0,208 | 4155 | 2 |

Wniosek: test 5 punktów rozróżnia przypadki, w których jedno Z0 wystarcza, od takich, gdzie błąd głębokości przekroczyłby tolerancję. Rozrzut jest dolnym oszacowaniem błędu (5 punktów nie widzi garbu między nimi) – dlatego przy płytach nierównych jest mapa z testem niżej.

## 2. Opcjonalna mapa: garb między węzłami

Ten sam przypadek, który w wersji do betonu przechodził walidację (docs/07 PR #17): garb 0,4 mm, σ 25 mm, w środku komórki siatki 100 mm.

| wariant | węzłów mapy | błąd głębokości [mm] |
|---|---:|---:|
| mapa 100 mm, sama walidacja węzłów | 35 | **0,392** |
| + test środków komórek i krawędzi → zagęszczenie → pomiar brakujących | 48 | **0,067** |

Przebieg testu:

| runda | punktów testu | złych | max reszta [mm] | węzłów |
|---|---:|---:|---:|---:|
| 1 | 82 | 1 | 0,393 | 35 |
| 2 | 40 | 0 | 0,027 | 48 |

Fałszywe alarmy: płyta pochylona i wygięta 0,2 mm, szum sondy ±0,01 mm, 20 ziaren → **0/20** razy test kazał zagęszczać (tol 0,05 mm). Wiór pod sondą widoczny tylko w pierwszym pomiarze jest odrzucany przez ponowny pomiar (test `test_wior_pod_sonda_...`).

## 3. Granica wykrywalności – która strategia mapy wystarcza

Garb h × σ (gaussowski) w 8 losowych miejscach obszaru zadania (ziarno 7). Błąd mapy = maks. |powierzchnia − mapa| na siatce 5 mm w obszarze zadania po odjęciu stałego offsetu sondy; w tabeli najgorszy z 8 położeń. **Pogrubione = ponad tolerancję Z** (0,10 mm).

| h [mm] | σ [mm] | test 100 mm coś zgłosił | 100 mm, walidacja węzłów (PR #17) | 100 mm + test | + reguła: zgłoszono ⇒ 25 mm + test | od razu 25 mm + test |
|---:|---:|---:|---:|---:|---:|---:|
| 0,10 | 8 | 12 % | 0,10 | 0,10 | 0,10 | 0,05 |
| 0,10 | 12 | 25 % | 0,10 | 0,10 | 0,10 | 0,04 |
| 0,10 | 20 | 38 % | 0,10 | 0,10 | 0,10 | 0,03 |
| 0,10 | 35 | 50 % | 0,08 | 0,07 | 0,07 | 0,01 |
| 0,20 | 8 | 25 % | **0,20** | **0,20** | **0,20** | 0,08 |
| 0,20 | 12 | 38 % | **0,20** | **0,20** | **0,20** | 0,07 |
| 0,20 | 20 | 75 % | **0,20** | **0,18** | **0,18** | 0,05 |
| 0,20 | 35 | 100 % | **0,16** | 0,09 | 0,02 | 0,02 |
| 0,40 | 8 | 25 % | **0,40** | **0,39** | **0,39** | **0,12** |
| 0,40 | 12 | 50 % | **0,40** | **0,40** | **0,40** | 0,09 |
| 0,40 | 20 | 100 % | **0,39** | 0,05 | 0,04 | 0,04 |
| 0,40 | 35 | 100 % | **0,33** | 0,05 | 0,05 | 0,05 |

![granica](img/sym_drewno_granica.png)

Odczyt:

- Sama walidacja węzłów przepuszcza garby między węzłami (ponad tolerancją: h 0,20/σ 8, h 0,20/σ 12, h 0,20/σ 20, h 0,20/σ 35, h 0,40/σ 8, h 0,40/σ 12, h 0,40/σ 20, h 0,40/σ 35).
- Test między węzłami na mapie 100 mm: ponad tolerancją zostaje h 0,20/σ 8, h 0,20/σ 12, h 0,20/σ 20, h 0,40/σ 8, h 0,40/σ 12. Wąskie garby są wykrywane rzadko (kolumna „zgłosił”) – leżą między punktami testu (co 50 mm).
- Reguła „zgłoszono ⇒ 25 mm + test”: h 0,20/σ 8, h 0,20/σ 12, h 0,20/σ 20, h 0,40/σ 8, h 0,40/σ 12.
- Od razu 25 mm + test nad obszarem zadania: h 0,40/σ 8.

**Wniosek dla procedury (docs/04):** lokalne zagęszczanie z mapy 100 mm nie wystarcza dla garbów węższych niż ~σ 20 mm – test widzi je za rzadko. Mapa w wariancie do drewna = **od razu siatka 25 mm + test między węzłami, tylko nad obszarem zadania** (dla obszaru 200 × 400 mm: 9 × 17 = 153 punkty, przy ~8 s na punkt ok. 20 min). Mapa 100 mm + test służy tylko do przeglądu całej płyty (czy jest wichrowata). Garb węższy niż odstęp punktów (kropla kleju, przyklejony wiór; w tabeli h 0,4/σ 8) zostaje niewidoczny dla każdej siatki – przed pomiarem powierzchnię pod napisem oczyścić i obejrzeć.
