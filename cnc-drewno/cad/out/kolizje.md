# Kontrola kolizji i pola – wariant do drewna (model uproszczony)

Zmiany względem modelu z PR #17:

- tor X: 2080 × 620 mm zamiast 2040 × 660 (rzędy kółek X co 101,2 mm – docs/02 rozdz. 3a)
- kółka wózka X: na górnej i dolnej ściance 2080 (Z = oś belki ± 50,6)
- jarzmo nakrętki X nad torem 2080 i pionowo za nakrętką (w PR #17 nad rurą – kolizja z wyższym torem)
- 2 stopki środkowe pod osią szyn Y na wspornikach z kątownika 2" od wewnętrznej ściany szyny (zwis szyn, docs/02 rozdz. 6)
- podkładki antypoślizgowe pod 6 stopkami (nie rysują blatu)
- gniazdo czujnika GX16 na płycie wózka X (krążek / sonda / wtyk pracy)
- krążek NC na materiale (tylko w ustawieniu Z0), materiał i płyta ofiarna w scenariuszach

Okno frezu (rama): X -240.0…240.0, Y -388.0…232.0. Materiał 0 = rama stoi na dużej płycie (materiał pod stopkami); 19 i 40 = deska na płycie ofiarnej wewnątrz ramy. Pary stykające się z założenia (kółko–szyna, nakrętka–śruba itp.) pominięte.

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
