# Kolizje akcesoriów pomiarowych (czujnik długości, podkładka, wzorzec poślizgu)

Generowane: `python cad/akcesoria.py`. Model uproszczony (`cad/model.py`) + akcesoria z `geometria.py`. Kryterium: brak części wspólnej i prześwit ≥ 2 mm do części ruchomych. **Symulacja na modelu – NIEZWERYFIKOWANE na maszynie** (czujnik nie jest jeszcze zbudowany).

**Wynik: OK**

| położenie | X G54 | Y G54 | Z frezu | sonda | stan | najmniejszy prześwit poza stykiem [mm] | naruszenia | styk zamierzony |
|---|---:|---:|---:|---|---|---|---|---|
| skan krawędzi −X pola (sonda na posadzce w X 0), frez nad czujnikiem | -60.0 | 300.0 | 15.0 | TAK | OK | 3.0 (czujnik_dlugosci_kapturek – frez_diamentowy_6mm) | – | – |
| pomiar frezu – koniec zakresu szukania (tłoczek wciśnięty 3,5 mm) | -66.0 | 300.0 | 8.5 | nie | OK | 0.0 (czujnik_dlugosci_tloczek – frez_diamentowy_6mm) | – | frez* × czujnik_dlugosci |
| grawer na krawędzi −X pola | 0.0 | 300.0 | -3.0 | nie | OK | 13.0 (czujnik_dlugosci_korpus – oslona_odciag) | – | – |
| skraj okna −X, Z skanu | -70.0 | 300.0 | 15.0 | TAK | OK | 3.0 (czujnik_dlugosci_kapturek – frez_diamentowy_6mm) | – | – |
| sonda na podkładce | 402.0 | 300.0 | 23.0 | TAK | OK | 5.0 (podkladka_wspornik – sonda_trzpien) | – | sonda* × podkladka_odniesienia |
| grawer na krawędzi +X pola przy podkładce | 400.0 | 300.0 | -3.0 | nie | OK | 14.0 (podkladka_odniesienia – oslona_odciag) | – | – |
| skraj okna +X nisko przy podkładce | 410.0 | 300.0 | -3.0 | nie | OK | 4.0 (podkladka_odniesienia – oslona_odciag) | – | – |
| sonda na skosie X wzorca | 408.0 | 100.0 | 20.0 | TAK | OK | 9.9 (czujnik_dlugosci_wspornik – kolo_Y_-1_+60_44) | – | sonda* × wzorzec_poslizgu |
| sonda na wierzchu wzorca | 401.0 | 100.0 | 25.0 | TAK | OK | 9.9 (czujnik_dlugosci_wspornik – kolo_Y_-1_+60_44) | – | sonda* × wzorzec_poslizgu |
| grawer na krawędzi +X pola przy wzorcu | 400.0 | 100.0 | -3.0 | nie | OK | 9.9 (czujnik_dlugosci_wspornik – kolo_Y_-1_+60_44) | – | – |
| skraj okna +X nisko przy wzorcu | 410.0 | 100.0 | -3.0 | nie | OK | 4.0 (wzorzec_poslizgu – oslona_odciag) | – | – |
| skraj okna +X, schowana sonda nad wzorcem | 410.0 | 102.0 | -3.0 | nie | OK | 4.0 (wzorzec_poslizgu – oslona_odciag) | – | – |
| S7b: sonda na skosie X wzorca | 408.0 | 560.0 | 20.0 | TAK | OK | 14.3 (wzorzec_poslizgu_2 – oslona_odciag) | – | sonda* × wzorzec_poslizgu_2 |
| S7b: sonda na skosie Y wzorca | 401.0 | 567.0 | 20.0 | TAK | OK | 18.5 (wzorzec_poslizgu_2 – oslona_odciag) | – | sonda* × wzorzec_poslizgu_2 |
| S7b: sonda na wierzchu wzorca | 401.0 | 560.0 | 25.0 | TAK | OK | 22.2 (wzorzec_poslizgu_2 – oslona_odciag) | – | sonda* × wzorzec_poslizgu_2 |
| S7b: grawer na krawędzi +X pola przy wzorcu | 400.0 | 560.0 | -3.0 | nie | OK | 14.0 (wzorzec_poslizgu_2 – oslona_odciag) | – | – |
| S7b: skraj okna +X nisko przy wzorcu | 410.0 | 560.0 | -3.0 | nie | OK | 4.0 (wzorzec_poslizgu_2 – oslona_odciag) | – | – |
| S7b: skraj okna +X i +Y, Z dół | 410.0 | 610.0 | -3.0 | nie | OK | 17.3 (wzorzec_poslizgu_2 – oslona_odciag) | – | – |

## Bilans z wymiarów (geometria.akcesoria_bilans)

| warunek | zapas [mm] |
|---|---:|
| czujnik_zasieg_frezu | 4.00 |
| czujnik_od_oslony_przy_grawerze | 3.00 |
| czujnik_pod_frezem_przy_skanie | 3.00 |
| podkladka_zasieg_sondy | 5.00 |
| podkladka_od_oslony_na_skraju | 4.00 |
| wzorzec_zasieg_sondy | 2.00 |
| wzorzec_styk_na_skosie | 1.46 |
| wzorzec_od_oslony_na_skraju | 4.00 |
| wzorzec_wysokosc_pod_frezem | 5.00 |
| wzorzec2_zasieg_sondy_Y | 43.00 |
| wzorzec2_od_podkladki | 245.00 |
| wzorzec_od_podkladki | 185.00 |
