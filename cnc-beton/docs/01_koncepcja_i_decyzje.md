# 01. Koncepcja i decyzje

Cel: przenośna grawerka do logo i napisów w istniejącej, utwardzonej posadzce betonowej.
Pole pracy 400 × 600 mm, maszyna stoi na posadzce (otwarty spód, bez stołu), bez wiercenia
w podłodze, przenoszona przez jedną osobę (17,3 kg bez balastu, docs/02). Koszt maszyny 1527 USD
(cel 600–750 USD nie został osiągnięty – README i bom/BOM.md).

Projekt nie odwzorowuje żadnej konkretnej maszyny z rynku: przyjęto najprostszy układ, który
przechodzi obliczenia z `docs/02_obliczenia.md`.

## Układ

![model](img/model_izo.png)

- **Rama**: dwie szyny Y z 2040 V-slot (950 mm, stojące) na dwóch poprzeczkach 2040 (680 mm),
  4 płyty narożne Al 1/4" z **regulowanymi stopkami M10** na gumie. Spód otwarty – frez sięga posadzki.
- **Brama**: belka z **rury stalowej 1"×2"×14 ga** (zamknięty profil – sztywność skrętna ~25× większa
  niż 2040), ściągnięta dwoma prętami M8 między płytami wózków Y. Wózki Y – własne płyty 150×150
  z 4 kółkami V (rozstaw 120 mm, docisk tulejkami mimośrodowymi).
- **Napęd X/Y**: śruby **Tr8x8** z nakrętkami antyluzowymi POM, 3 silniki NEMA 17 (Y: dwa silniki, każdy
  na swojej śrubie, auto-squaring grblHAL na dwóch krańcówkach). **Z**: gotowy stół ze śrubą kulową
  SFU1605, skok 100 mm.
- **Wrzeciono**: frezarka Makita RT0701C (korpus Ø65) w obejmie 65 mm, frez diamentowy lutowany 6 mm,
  osłona ze szczotką i króćcem odciągu skierowanym w górę.
- **Sonda**: mechaniczna, wychylna, 60 mm obok frezu (+X), trzpień Ø6 na sprężynie z łącznikiem NC,
  zatrzask kulkowy w dwóch położeniach, łącznik położenia schowanego **S_stow** w sprzętowym łańcuchu
  zasilania frezarki.
- **Sterowanie**: BTT SKR Pico z grblHAL (4× TMC2209), ioSender do ruchu ręcznego, bazowania i wysyłania
  plików; brakujący moduł `autolevel/` (Python) robi mapę, walidację, kalibrację i korekcję Z.

## Decyzje i dlaczego (liczby z docs/02)

| decyzja | alternatywa | powód |
|---|---|---|
| śruba Tr8x8 w X/Y | pasek GT2 6 mm | pasek ugina się 0,32 mm (Y) i 0,48 mm (X) przy 30 N – więcej niż tolerancja boczna 0,5 mm z innymi błędami; śruba 0,03–0,05 mm |
| belka z rury stalowej + tor X 2080 | sama 2040 / sam 2080 | ugięcie końca frezu: 2040 0,69 mm, 2080 0,35 mm, rura+2080 **0,085 mm** (docs/02; przed rewizją K1 rura+2040 dawała 0,089 mm) |
| 2 silniki Y + auto-squaring | 1 silnik + wałek | baza kółek / rozstaw szyn = 0,18 – brama z jednym napędem by się klinowała |
| NEMA 17 0,59 N·m | NEMA 23 | zapas momentu ≥ 2,2 w wariancie ciężkim C dzięki przełożeniu śruby; NEMA 23 droższe i cięższe |
| prąd silników Y ograniczony do 350 mA | pełny prąd | silnik ma utknąć (zgubione kroki – naprawialne bazowaniem), zanim rama ześlizgnie się po posadzce (nienaprawialne). Było 470 mA – za dużo przy postoju (docs/09) |
| balast 2 × 25 lb + guma | kotwy w posadzce | bez wiercenia w zwykłym zleceniu; kotwienie 4 otworami tylko gdy próba na miejscu nie wyjdzie (docs/15 rozdz. 6) |
| frezarka 710 W z ręczną regulacją obrotów | wrzeciono BLDC/VFD | koszt; obroty bez sterowania – stąd pauza 3 s po M3 |
| sonda mechaniczna | „sonda” prądowa przez frez | beton nie jest elektrodą; mechaniczna mierzy przy wyłączonym wrzecionie |
| korekcja Z we własnym module | heightmap ioSender/bCNC | brak: ochrony przed ekstrapolacją (ioSender po cichu zwraca maksimum, bCNC przycina do krawędzi), walidacji odstających punktów, blokady sondy, ochrony przed podwójną korektą, weryfikacji po przestawieniu ramy (docs/03) |

## Co nie zostało rozstrzygnięte obliczeniami

Siły skrawania diamentem w betonie (warianty A/B/C 10/30/80 N), tarcie gumy o zapyloną posadzkę,
sztywność kółek POM i nakrętek – wszystko oznaczone **[DO WERYFIKACJI]** z testem w `docs/06`.
