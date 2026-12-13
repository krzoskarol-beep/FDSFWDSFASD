# Kontrola kolizji i pola – wariant do drewna (model uproszczony)

Zmiany względem modelu z PR #17:

- tor X 2080 × 620 i 2 stopki środkowe na wspornikach z kątownika 2" – od rewizji K1 przeglądu są w wersji BAZOWEJ (../cnc-beton/cad/model.py), tu dziedziczone bez zmian geometrii (porównanie brył: tests/test_model_drewno.py)
- nakrętki X i Y jako bloki antyluzowe (przegląd W7) – dziedziczone z bazy
- podkładki antypoślizgowe pod 6 stopkami (nie rysują blatu)
- gniazdo czujnika GX16 na płycie wózka X (krążek / sonda / wtyk pracy)
- krążek NC na materiale (tylko w ustawieniu Z0), materiał i płyta ofiarna w scenariuszach

Okno frezu (rama): X -240.0…240.0, Y -388.0…232.0. Materiał 0 = rama stoi na dużej płycie (materiał pod stopkami); 19 i 40 = deska na płycie ofiarnej wewnątrz ramy. Kryterium jak w bazie: prześwit ≥ 2 mm albo styk z jawnej listy w granicy zagłębienia.

## Pole 400 × 600 z zamontowaną sondą i osłoną

| narożnik pola G54 | X, Y ramy | frez sięga | sonda sięga |
|---|---|---|---|
| (0, 0) | (-170, -378) | TAK | TAK |
| (400, 0) | (230, -378) | TAK | TAK |
| (400, 600) | (230, 222) | TAK | TAK |
| (0, 600) | (-170, 222) | TAK | TAK |

## Kolizje

| materiał [mm] | położenie | X ramy | Y ramy | Z frezu | wynik | szczegóły |
|---:|---|---:|---:|---:|---|---|
| 0 | frez | -240.0 | -388.0 | -1.0 | OK | – |
| 0 | frez | -240.0 | -388.0 | 35.0 | OK | – |
| 0 | frez | -240.0 | 232.0 | -1.0 | OK | – |
| 0 | frez | -240.0 | 232.0 | 35.0 | OK | – |
| 0 | frez | 240.0 | -388.0 | -1.0 | OK | – |
| 0 | frez | 240.0 | -388.0 | 35.0 | OK | – |
| 0 | frez | 240.0 | 232.0 | -1.0 | OK | – |
| 0 | frez | 240.0 | 232.0 | 35.0 | OK | – |
| 0 | sonda | -240.0 | -388.0 | 20.0 | OK | – |
| 0 | sonda | 180.0 | -388.0 | 20.0 | OK | – |
| 0 | sonda | 180.0 | 232.0 | 20.0 | OK | – |
| 0 | sonda | -240.0 | 232.0 | 20.0 | OK | – |
| 0 | frez przy stopce środkowej | -240.0 | 0.0 | -1.0 | OK | – |
| 0 | frez przy stopce środkowej | 240.0 | 0.0 | -1.0 | OK | – |
| 19 | frez | -240.0 | -388.0 | 18.0 | OK | – |
| 19 | frez | -240.0 | -388.0 | 54.0 | OK | – |
| 19 | frez | -240.0 | 232.0 | 18.0 | OK | – |
| 19 | frez | -240.0 | 232.0 | 54.0 | OK | – |
| 19 | frez | 240.0 | -388.0 | 18.0 | OK | – |
| 19 | frez | 240.0 | -388.0 | 54.0 | OK | – |
| 19 | frez | 240.0 | 232.0 | 18.0 | OK | – |
| 19 | frez | 240.0 | 232.0 | 54.0 | OK | – |
| 19 | sonda | -240.0 | -388.0 | 39.0 | OK | – |
| 19 | sonda | 180.0 | -388.0 | 39.0 | OK | – |
| 19 | sonda | 180.0 | 232.0 | 39.0 | OK | – |
| 19 | sonda | -240.0 | 232.0 | 39.0 | OK | – |
| 19 | frez przy stopce środkowej | -240.0 | 0.0 | 18.0 | OK | – |
| 19 | frez przy stopce środkowej | 240.0 | 0.0 | 18.0 | OK | – |
| 40 | frez | -240.0 | -388.0 | 39.0 | OK | – |
| 40 | frez | -240.0 | -388.0 | 75.0 | OK | – |
| 40 | frez | -240.0 | 232.0 | 39.0 | OK | – |
| 40 | frez | -240.0 | 232.0 | 75.0 | OK | – |
| 40 | frez | 240.0 | -388.0 | 39.0 | OK | – |
| 40 | frez | 240.0 | -388.0 | 75.0 | OK | – |
| 40 | frez | 240.0 | 232.0 | 39.0 | OK | – |
| 40 | frez | 240.0 | 232.0 | 75.0 | OK | – |
| 40 | sonda | -240.0 | -388.0 | 60.0 | OK | – |
| 40 | sonda | 180.0 | -388.0 | 60.0 | OK | – |
| 40 | sonda | 180.0 | 232.0 | 60.0 | OK | – |
| 40 | sonda | -240.0 | 232.0 | 60.0 | OK | – |
| 40 | frez przy stopce środkowej | -240.0 | 0.0 | 39.0 | OK | – |
| 40 | frez przy stopce środkowej | 240.0 | 0.0 | 39.0 | OK | – |
