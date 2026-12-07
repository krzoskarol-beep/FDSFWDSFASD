# 01. Co zachowano z PR #17 (beton), co uproszczono, co zmieniono

Wersja do betonu (`../cnc-beton`) **nie jest zmieniana** – wariant do drewna ją importuje:
`parametry.py` wczytuje parametry betonu i nadpisuje tylko różnice, `cad/model.py` i
`cad/plaskie.py` wczytują model i rysunki betonu i podmieniają zmienione części, `alw/` używa
modułu `autolevel` z betonu (dopisuje krążek, tryb płaski i test między węzłami). Jedyna zmiana
w katalogu betonu w tym PR: poprawka jednostki w `cnc-beton/cad/plaskie.py` (powierzchnia płyt
liczona w cm² – było `/1e4`, jest `/100`; dotyczyła tylko tekstu listy cięcia).

## Zachowane bez zmian (sprawdzone obliczeniem dla drewna, nie przeniesione „na wiarę”)

| element | dlaczego zostaje |
|---|---|
| rama 2040: szyny Y 950, poprzeczki 680, płyty narożne, stopki M10 | długość szyn wynika z pola + osłony + sondy (docs/02 rozdz. 7); pole jest to samo |
| belka: rura stal 1"×2"×14 ga + pręty M8 ściągające wózki Y | skręcanie belki w drewnie: 0,008 mm przy B – nie warto zmieniać |
| wózki Y (płyty, 8 kółek), stół Z SFU1605, obejma 65 mm, osłona ze szczotką | Z (śruba kulowa) to głębokość napisu – sztywność Z 218 N/mm na końcu frezu |
| napęd **śrubowy Tr8x8 X i Y** | wygrał porównanie z paskiem na tych samych założeniach (docs/02 rozdz. 4) |
| elektronika: SKR Pico + grblHAL, LRS-150-24, przekaźnik zasilania frezarki, E-stop NC, 4 krańcówki | E-stop i sprzętowa blokada frezarki zostają (wymaganie); oś Y z dwiema krańcówkami |
| autolevel (mapa, korektor, blokady G38.5, znacznik, weryfikacja) | używany w trybie płaskim (mapa h = 0) i w opcji mapy |
| sonda wychylna (S1–S5) | **opcja** tylko do płyt nierównych |

## Uproszczone dla drewna

| w betonie | w drewnie | podstawa |
|---|---|---|
| siły skrawania 10/30/80 N z energii właściwej betonu (2–25 J/mm³) | **2,2 / 14,1 / 56,3 N** (u drewna 0,05–0,20 J/mm³) | docs/02 rozdz. 1 – sił z betonu nie przenoszę |
| balast: 2 worki piasku (rama musiała opierać się 30 N) | **bez balastu**; 6 podkładek + tryb ograniczonego prądu bez zacisków albo 2 ściski z zaciskami | docs/02 rozdz. 5 |
| mapa sondą przed każdym grawerem (beton jest zawsze nierówny) | **krążek NC: jedno Z0 + test płaskości 5 punktów**; mapa tylko, gdy test ją zleci | docs/04, docs/05 rozdz. 1 |
| odkurzacz klasy M/HEPA z otrząsaniem (pył krzemionkowy, 799 USD lub wynajem) | odkurzacz warsztatowy z filtrem HEPA + osłona ze szczotką + półmaska P100 (pył drewna twardego) | docs/09 |
| frezy diamentowe | frezy V 60°/90° i proste 1/4" do drewna (W3) | — |

## Zmienione (z wynikiem obliczeń albo kolizji)

| zmiana | powód | liczba |
|---|---|---|
| tor X **2080** × 620 zamiast 2040 × 660 | przechył wózka X pod Fy był największym ugięciem Y na końcu frezu | Y 0,174 → 0,116 mm (B) |
| 2 **stopki środkowe** pod osią szyny (wspornik z kątownika 2" na wewnętrznej ścianie szyny, półka pod szyną – po teście w Blenderze) | zwis szyn pod bramą zmienia Z wzdłuż Y – przy płaskim Z bez mapy | 0,180 → 0,017 mm; X 0,225 → 0,148 mm |
| jarzmo nakrętki X **nad torem 2080** + 2 kątowniki | w PR #17 jarzmo szło 2 mm nad rurą – z wyższym torem kolidowało | CAD: 0 kolizji w 42 położeniach; Blender: cały ruch, 5079 położeń |
| **gniazdo czujnika GX16** na wózku X (krążek / sonda / wtyk pracy) | jedno gniazdo zamiast przewodu sondy na stałe; pętla zezwolenia frezarki przez piny 3-4 | docs/04 |
| podkładki pod 6 stopkami | nie rysują gotowego blatu, dają tarcie | μ do zmierzenia (T-2) |
| łańcuch przewodów na Y, klipsy na X | przewód krążka/sondy porusza się z wózkiem | — |

## Czego z PR #17 nie dało się uprościć, choć kusiło

- **Pasek zamiast śrub** (−83 USD): ugięcie X na końcu frezu 0,26 mm i luz do 0,13 mm przy B
  (docs/02 rozdz. 4). Pasek mieści się tylko w napisach A.
- **Bez przekaźnika** (−36 USD): wtedy wpięty krążek nie blokowałby frezarki – jedyna ochrona przed
  „M3 z krążkiem pod frezem” byłaby programowa.
- **Tor 2040 z zapasowej sztaby** (−41 USD): Y 0,170 mm + ½ luzu > 0,20 mm przy B.
