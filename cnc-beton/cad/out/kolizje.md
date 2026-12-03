# Kontrola kolizji w skrajnych położeniach (model uproszczony)

Okno frezu w układzie ramy: X -240.0…240.0, Y -388.0…232.0. Pary stykające się z założenia (kółko–szyna, nakrętka–śruba itp.) są pominięte.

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
