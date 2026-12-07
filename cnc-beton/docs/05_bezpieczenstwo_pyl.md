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
| przepływ | ≥ 25 CFM/cal średnicy osłony; osłona ~3,5" → **≥ 90 CFM** na króćcu | odkurzacz klasy M/H, wąż ≤ 5 m; wąż zawieszony na maszcie przez siodło balansera (M1) – nie leży na materiale i nie ciągnie króćca (docs/04 A.13, docs/12 „Zawieszenie”) |
| filtr | ≥ 99 % (HEPA), automatyczne/ręczne otrząsanie | DeWalt DWV012 (X1) lub wynajem (X2), albo pożyczony równoważny |
| sprzątanie | odkurzacz HEPA, bez zamiatania na sucho i sprężonego powietrza | procedura E.7 (docs/04) |
| ochrona osobista | półmaska z filtrami P100 mimo odciągu; okulary; ochronniki słuchu | B1 w BOM |
| wiercenie otworów kotwiących (opcja, docs/15 rozdz. 6) | Tabela 1 OSHA ma osobną pozycję dla wiertarek ręcznych i młotowiertarek: odciąg przy wiertle (nasadka/osłona), filtr ≥ 99 %, otwory czyścić odkurzaczem, nie sprężonym powietrzem | odkurzacz klasy M jak wyżej + nasadka przy wiertle (nie w BOM – NIEZWERYFIKOWANE), półmaska B1; 4 otwory Ø6 × 65 mm |

**Dlaczego nie zwykły odkurzacz warsztatowy**: typowy „shop vac” ma filtr workowy/kartridżowy
bez certyfikatu skuteczności dla cząstek respirabilnych i bez otrząsania – drobny pył betonowy
zatyka filtr w kilka minut, przepływ spada, a to, co przechodzi przez filtr, to właśnie frakcja
najgroźniejsza. Do użycia tylko odkurzacz z filtrem HEPA/klasy M lub H i czyszczeniem filtra.

Test T-P1 (docs/06): anemometr/manometr na króćcu – przepływ na początku i po 20 min pracy; spadek
> 30 % = przerwa na otrząśnięcie filtra. Oględziny w świetle latarki pokazują tylko duże nieszczelności
szczotki. **Brak widocznego pyłu nie dowodzi, że narażenie jest dopuszczalne**: frakcja respirabilna jest
niewidoczna. Narażenie mierzy test T-P2: pobór osobisty z cyklonem, analiza laboratoryjna XRD/FTIR,
porównanie z NDS 0,1 mg/m³ (docs/14 rozdz. 4). Do wyniku T-P2 maszyna nie jest dopuszczona do pracy
u klienta (docs/14). Blokada sprzętowa: K1 frezarki nie załączy się bez prądu odciągu (docs/13).

## Zatrzymanie i blokady

Pełny schemat, lista części i zachowanie przy każdej awarii: **docs/13**. Wszystkie blokady działają bez
komputera i bez AI. Moduł AI (nadzór, docs/10) tylko czyta stan. Nie ma dostępu do K1, przekaźnika ani
portu sterownika poza wysłaniem pliku zatwierdzonego przez operatora (test `test_bez_ai.py`).

| zagrożenie | środek | poziom |
|---|---|---|
| ruch maszyny / frez | E-stop 2NC (E4): kanał 1 w obwodzie cewki K1 (frezarka i hamulec Z bez zasilania), kanał 2 + styk LADN11 → wejście E-stop grblHAL (ruch staje) | sprzęt |
| samoczynny restart po zaniku sieci lub E-stop | K1 z podtrzymaniem: po powrocie zasilania nic nie rusza bez przycisku START; grblHAL w alarmie do `$X` przez operatora | sprzęt |
| zgrzane styki K1 | styk lustrzany 21-22 w torze START – START nie zadziała (T-E4) | sprzęt |
| odciąg nie działa | przekaźnik prądowy RIBXGTA na przewodzie odkurzacza w łańcuchu cewki K1: bez prądu odciągu K1 nie załączy, a w pracy odpada (T-E5) | sprzęt |
| frez rusza przy rozłożonej sondzie | (1) `G91 G38.5 Z1` na początku pliku i przed każdym M3/M4 → ALARM 4; (2) łącznik **S_stow** w torze sterowania przekaźnika frezarki; (3) przełącznik PRACA/POMIAR w położeniu POMIAR odcina sterowanie frezarki (docs/16) | program + sprzęt |
| zacięta sonda wbija frez | zakres szukania G38.2 = 14 mm < \|dz\| 15 mm; nadskok trzpienia 15 mm | program + mechanika |
| opadanie Z po zaniku zasilania | przeciwwaga (N11) + hamulec Z (N9b) zaciągnięty bez zasilania; ≤ 0,1 mm (T-Z1) | mechanika |
| ruch poza zakres | miękkie krańcówki `$20=1` + twarde krańcówki `$21=1`; plik korekty sprawdza Z ≤ z_max | firmware + program |
| ześlizg ramy | balast, 6 stopek, warunki nie-startu, próba ciągnięcia ≥ 106 N, kontrola wzorca S7 między sekcjami (docs/15). Ograniczenie prądu Y tego **nie dowodzi** | mechanika + program |
| odłączenie komputera w pracy | ruch staje po opróżnieniu bufora; wyjście wrzeciona może zostać załączone – STOP/E-stop operatora; ocena specjalisty (docs/13 rozdz. 6) | **otwarte** |
| frez bez osłony | osłona ze szczotką zawsze założona; regulacja szczotki tak, by dotykała posadzki przy Z = 0 | mechanika |
| uruchomienie frezarki z jej własnego wyłącznika po zaniku | frezarka zasilana wyłącznie przez K1 (gniazdo za stycznikiem) | sprzęt |
| porażenie | zamknięta skrzynka, przewód zasilający frezarki poza strefą ruchu, PRCD 30 mA (E18) przed wtyczką | sprzęt; **skrzynkę 230/120 V wykonuje i sprawdza elektryk** (docs/13) |

Stan: **NIEZWERYFIKOWANE** – testy T-E1…T-E8, T-Z1, T-P1, T-P2 wymagają zbudowanej maszyny (docs/06, docs/14).

Strefa: nikt w promieniu 2 m podczas pracy oprócz operatora przy E-stop; zwierzęta i dzieci poza pomieszczeniem.
