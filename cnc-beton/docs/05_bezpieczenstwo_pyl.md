# 05. Bezpieczeństwo i pył krzemionkowy

Frezowanie betonu na sucho wytwarza **respirabilny pył krystalicznej krzemionki** (RCS) – przyczyna
krzemicy i raka płuc. W USA dla pracy zarobkowej obowiązuje OSHA 29 CFR 1926.1153 (budownictwo);
dla prac na własny użytek przepis nie obowiązuje formalnie, ale zagrożenie jest to samo.

## Pył – wymagania projektowe

Ta maszyna nie jest wprost wymieniona w Tabeli 1 normy 1926.1153. Najbliższe pozycje (ręczne
szlifierki do betonu, frezarki/szlifierki do posadzek) wymagają **osłony przy narzędziu + odkurzacza
o przepływie ≥ 25 CFM na cal średnicy tarczy, filtra o skuteczności ≥ 99 % i mechanizmu oczyszczania
filtra** (lub nawilżania). Przyjmujemy te warunki jako minimum, a ponieważ maszyna nie jest
w Tabeli 1, pracodawca musiałby dodatkowo ocenić narażenie (pomiar).

| element | wymaganie | w projekcie |
|---|---|---|
| osłona przy frezie | zamknięta wokół narzędzia, szczotka do posadzki | osłona 65 mm ze szczotką (W4), króciec w górę |
| przepływ | ≥ 25 CFM/cal średnicy osłony; osłona ~3,5" → **≥ 90 CFM** na króćcu | odkurzacz klasy M/H, wąż ≤ 5 m |
| filtr | ≥ 99 % (HEPA), automatyczne/ręczne otrząsanie | DeWalt DWV012 (X1) lub wynajem (X2), albo pożyczony równoważny |
| sprzątanie | odkurzacz HEPA, bez zamiatania na sucho i sprężonego powietrza | procedura E.7 (docs/04) |
| ochrona osobista | półmaska z filtrami P100 mimo odciągu; okulary; ochronniki słuchu | B1 w BOM |

**Dlaczego nie zwykły odkurzacz warsztatowy**: typowy „shop vac” ma filtr workowy/kartridżowy
bez certyfikatu skuteczności dla cząstek respirabilnych i bez otrząsania – drobny pył betonowy
zatyka filtr w kilka minut, przepływ spada, a to, co przechodzi przez filtr, to właśnie frakcja
najgroźniejsza. Do użycia tylko odkurzacz z filtrem HEPA/klasy M lub H i czyszczeniem filtra.

Test T-P1 (docs/06): anemometr/manometr na króćcu – przepływ na początku i po 20 min pracy; spadek
> 30 % = przerwa na otrząśnięcie filtra. Wizualnie: brak pyłu wydobywającego się spod szczotki
w świetle latarki ustawionej pod kątem.

## Zatrzymanie i blokady

| zagrożenie | środek | poziom |
|---|---|---|
| ruch maszyny / frez | grzybek E-stop: styk 1 → wejście E-stop grblHAL (stop ruchu), styk 2 → odcięcie zasilania przekaźnika frezarki | sprzęt |
| frez rusza przy rozłożonej sondzie | (1) `G91 G38.5 Z1` na początku pliku i przed każdym M3/M4 → ALARM 4; (2) łącznik **S_stow** w łańcuchu przekaźnika frezarki | program + sprzęt |
| zacięta sonda wbija frez | zakres szukania G38.2 = 14 mm < \|dz\| 15 mm; nadskok trzpienia 15 mm | program + mechanika |
| ruch poza zakres | miękkie krańcówki `$20=1` + twarde krańcówki `$21=1`; plik korekty sprawdza Z ≤ z_max | firmware + program |
| ześlizg ramy | balast + guma; prąd silników Y ograniczony tak, by utknęły przed poślizgiem (docs/02 rozdz. 9) | mechanika + firmware |
| frez bez osłony | osłona ze szczotką zawsze założona; regulacja szczotki tak, by dotykała posadzki przy Z = 0 | mechanika |
| uruchomienie frezarki z jej własnego wyłącznika po zaniku | frezarka zasilana wyłącznie z przekaźnika (gniazdo „normally OFF”) | sprzęt |
| porażenie | przekaźnik IoT (zamknięta obudowa), przewód zasilający frezarki poza strefą ruchu, gniazdo z RCD/GFCI | sprzęt |

Strefa: nikt w promieniu 2 m podczas pracy oprócz operatora przy E-stop; zwierzęta i dzieci poza pomieszczeniem.
