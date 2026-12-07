# Kontrola kolizji w skrajnych położeniach (model uproszczony)

Okno frezu w układzie ramy: X -240.0…240.0, Y -388.0…232.0. Kryterium: każda para części (poza rama–rama) ma prześwit ≥ 2 mm albo jest na liście styków zamierzonych i nie przekracza ich maks. zagłębienia (niżej). Wynik OK = brak naruszeń.

| położenie | X ramy | Y ramy | Z frezu | wynik | szczegóły |
|---|---:|---:|---:|---|---|
| frez | -240.0 | -388.0 | -3.0 | OK | – |
| frez | -240.0 | -388.0 | 60.0 | OK | – |
| frez | -240.0 | 232.0 | -3.0 | OK | – |
| frez | -240.0 | 232.0 | 60.0 | OK | – |
| frez | 240.0 | -388.0 | -3.0 | OK | – |
| frez | 240.0 | -388.0 | 60.0 | OK | – |
| frez | 240.0 | 232.0 | -3.0 | OK | – |
| frez | 240.0 | 232.0 | 60.0 | OK | – |
| sonda | 239.0 | -388.0 | 20.0 | OK | – |
| sonda | -240.0 | 232.0 | 20.0 | OK | – |
| frez przy stopce środkowej | -240.0 | 0.0 | -3.0 | OK | – |
| frez przy stopce środkowej | 240.0 | 0.0 | -3.0 | OK | – |
| sonda przy stopce środkowej | 239.0 | 0.0 | 20.0 | OK | – |
| sonda przy stopce środkowej | -240.0 | 0.0 | 20.0 | OK | – |

## Styki zamierzone (jawna lista – cad/model.py STYKI)

| część A | część B | maks. zagłębienie [mm] | opis |
|---|---|---:|---|
| kolo_Y* | szyna* | 1.70 | V kółka w rowku szyny 2040 (1,6 mm) |
| kolo_X* | tor_X* | 1.70 | V kółka w rowku toru 2080 (1,6 mm) |
| frez* | posadzka* | 3.01 | grawer: koniec frezu pracuje do 3 mm pod powierzchnią posadzki (Z −3 okna) |
| sonda* | posadzka* | 0.01 | dotyk stopki sondy przy sondowaniu (stopka na Z = 0) |
| kolo_Y* | plyta_wozka_Y* | 0.00 | kółko na tulejce 6 mm – styk tylko przez śrubę (model: brak) |
| kolo_X* | plyta_wozka_X* | 0.00 | jw. |
| nakretka_Y* | sruba_Y* | 8.01 | śruba Tr8 przechodzi przez blok nakrętki |
| nakretka_X* | sruba_X* | 8.01 | śruba Tr8 przechodzi przez blok nakrętki |
| nakretka_Y* | katownik_nakretki_Y* | 0.00 | czoło bloku przykręcone do półki poziomej |
| nakretka_X* | jarzmo* | 0.00 | czoło bloku przykręcone do płytki pionowej jarzma |
| katownik_nakretki_Y* | plyta_wozka_Y* | 0.00 | półka pionowa na zewnętrznej ścianie płyty |
| stopka_* | plyta_narozna* | 6.36 | trzpień M10 przez płytę narożną |
| stopka_srodkowa* | wspornik_stopki* | 3.21 | trzpień M10 wkręcony w półkę wspornika |
| wspornik_stopki* | szyna* | 0.00 | półka pozioma pod szyną (styk) |
| uchwyt* | frezarka* | 40.01 | obejma 65 mm na korpusie frezarki (bryła zastępcza: pełny prostopadłościan 40 mm) |
| uchwyt* | sonda* | 0.00 | wspornik sondy przykręcony do obejmy od strony +X |
| tulejka* | frezarka* | 22.01 | tulejka w wrzecionie (bryła zastępcza) |
| tulejka* | frez* | 6.01 | chwyt frezu w tulejce |
| frezarka* | oslona* | 3.01 | pierścień osłony na korpusie (bryła zastępcza) |
| uchwyt* | oslona* | 3.01 | osłona przykręcona do obejmy |
| krociec* | oslona* | 3.01 | króciec w pierścieniu osłony |
| frezarka* | krociec* | 11.00 | kolano króćca przy korpusie (bryła zastępcza) |
| uchwyt* | krociec* | 32.01 | króciec przez obejmę (bryła zastępcza) |
| sonda* | oslona* | 3.01 | wspornik sondy na osłonie |
| sonda* | sonda* | 12.01 | części sondy |
| uchwyt* | stol_Z* | 0.00 | obejma na wózku stołu Z |
| silnik_Z* | stol_Z* | 0.00 | silnik na stole |
| plyta_wozka_X* | stol_Z* | 0.00 | stół Z przykręcony do płyty |
| plyta_narozna* | poprzeczka* | 0.00 | poprzeczka na płycie narożnej |
| poprzeczka* | szyna* | 0.00 | szyna na poprzeczce |
| belka* | plyta_wozka_Y* | 0.00 | rura między płytami wózków Y |
| belka* | tor_X* | 0.00 | tor na czole rury |
| belka* | sruba_X* | 0.00 | – |
| silnik_X* | plyta_wozka_Y* | 0.00 | silnik X na prawej płycie |
| sruba_X* | plyta_wozka_Y* | 6.36 | śruba X przez otwór w płycie (KFL08 / sprzęgło) |
| silnik_X* | sruba_X* | 8.01 | śruba X w sprzęgle przy wałku silnika (bryła zastępcza) |
| sprzeglo_Y* | sruba_Y* | 8.01 | czop śruby w sprzęgle |
| sprzeglo_Y* | silnik_Y* | 0.00 | – |
| jarzmo* | plyta_wozka_X* | 0.00 | jarzmo przy tylnej ścianie płyty X |
| katownik_jarzma* | jarzmo* | 0.00 | kątowniki przykręcone do płytek jarzma |
| katownik_jarzma* | plyta_wozka_X* | 0.00 | k1 na tylnej ścianie płyty X |
| pret* | plyta_wozka_Y* | 6.36 | pręt M8 przez płytę |
| pret* | belka* | 8.01 | pręt M8 wewnątrz rury (rura jako bryła pełna) |
| lozysko* | sruba_Y* | 8.01 | śruba Y w łożysku KP08 |
| lozysko* | plyta_narozna* | 0.00 | KP08 na płycie narożnej |
| prowadnik_X* | prowadnik_X* | 0.00 | ogniwa przy złączach końcowych |
| prowadnik_Y* | prowadnik_Y* | 0.00 | jw. |
| prowadnik_X* | wspornik_prowadnika_X* | 0.00 | złącze ruchome łańcucha X na płytce na jarzmie |
| prowadnik_X* | korytko_X* | 0.00 | odcinek dolny łańcucha X i złącze stałe na korytku |
| wspornik_prowadnika_X* | jarzmo* | 0.00 | płytka na płytce poziomej jarzma (śruby M4 kątownika k2) |
| katownik_korytka* | korytko_X* | 0.00 | kątownik narożny R9 na półce i pionie korytka |
| katownik_korytka* | plyta_wozka_Y* | 0.00 | kątownik narożny R9 na wewnętrznej ścianie płyty wózka Y |
| prowadnik_Y* | wspornik_prowadnika_Y* | 0.00 | złącza łańcucha Y pod wspornikami |
| wspornik_prowadnika_Y_ruchomy* | plyta_wozka_Y* | 0.00 | część pionowa wspornika na zewnętrznej ścianie płyty |
| prowadnik_Y* | posadzka* | 0.00 | odcinek dolny łańcucha Y leży na posadzce |
| zderzak_krancowki_Y* | lozysko_KP08* | 3.19 | półka zderzaka na uchu KP08 (model uproszczony: KP08 jako pełny prostopadłościan; ucho ma 6 mm) |

## Prześwity poniżej 2 mm dopuszczone z dolną granicą

| część A | część B | min. [mm] | powód |
|---|---|---:|---|
| szyna* | plyta_wozka_Y* | 1.00 | układ kółek V z tulejką 6 mm: ściana płyty 1,1 mm od bocznej ścianki szyny 2040 (OpenBuilds: 1,1–1,45 mm). Od strony szyny płyta ma tylko łby stożkowe wpuszczone – model 1:1 sprawdza łby, Blender ruch |
| tor_X* | plyta_wozka_X* | 1.00 | jw. dla wózka X na torze 2080 |
