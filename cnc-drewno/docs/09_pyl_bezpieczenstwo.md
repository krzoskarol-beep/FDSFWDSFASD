# 09. Pył drewna, odciąg i bezpieczeństwo

Wymagania z betonu (pył krzemionkowy, odkurzacz klasy M z otrząsaniem filtra) **nie są
przenoszone** – drewno to inny pył. Ale osłona, odciąg i E-stop zostają; nie są pozycją do
oszczędzania (BOM: nie występują na liście cięć).

## Pył drewna

- Pył drewna – IARC grupa 1 (rakotwórczy dla ludzi; najsilniejsze dowody dla drewna twardego: dąb,
  buk, orzech – rak jamy nosowej i zatok). W UE wartość dopuszczalna dla pyłu drewna twardego
  2 mg/m³ (dyrektywa 2004/37/WE zmieniona dyrektywą (UE) 2017/2398). Napisy V-bitem dają mało
  wióra, ale bardzo drobny pył – to on zostaje w powietrzu.
- MDF (płyta ofiarna, materiał) – drobny pył z żywicą; ten sam reżim co drewno twarde.

## Odciąg dla drewna

| element | rozwiązanie | koszt |
|---|---|---|
| osłona przy frezie | ta sama co w PR #17: obejma 65 mm + szczotka nylonowa (W4) – nie rysuje materiału | w maszynie |
| odkurzacz | warsztatowy 5 gal (posiadany albo X2 ~70 USD, szacunek) | osobno |
| filtr | kartridż HEPA do odkurzacza (X1, 22,99 USD) – bez niego drobny pył przechodzi przez odkurzacz | osobno |
| wąż | 1¼" – 2½" z redukcją do króćca osłony; prowadzony nad bramą, nie po materiale | z odkurzaczem |
| ochrona osobista | półmaska P100 (B1) przy MDF i drewnie twardym, okulary, ochronniki słuchu (frezarka ~ 90 dB) | B1 w BOM |

Odciąg włączany ręcznie przed startem pliku (albo gniazdo z automatem prądowym – opcja, poza BOM).
Test T-5 (docs/07): przepływ na króćcu i obserwacja pyłu latarką z boku podczas napisu próbnego –
nie może być widocznej smugi spod szczotki.

DeWalt DWV012 (X3, z wersji do betonu) nie jest wymagany dla drewna – zostaje w BOM tylko jako
odniesienie.

## Bezpieczeństwo maszyny

- **E-stop NC** (E4) przerywa pętlę zezwolenia frezarki i jest wejściem E-stop grblHAL (osie stają).
- **Przekaźnik zasilania frezarki** (E3) sterowany wyjściem wrzeciona przez pętlę: E-stop → piny 3-4
  GX16. Frezarka ruszy tylko z wtykiem pracy w gnieździe (docs/04 rozdz. 1) – wpięty krążek albo
  rozłożona sonda = frezarka bez zasilania, niezależnie od G-code.
- Blokada programowa G38.5 w każdym przygotowanym pliku (drugi, niezależny poziom).
- Limit głębokości: plik nie przejdzie przez `przygotuj`, jeśli frez wszedłby głębiej niż materiał
  + 0,5 mm (z płytą ofiarną) albo materiał − 1 mm (rama na gotowym blacie bez płyty).
- Tryb ograniczonego prądu bez ścisków (docs/03): przy kolizji oś utyka, zanim rama odjedzie.
- Nie zostawiać pracującej maszyny bez nadzoru; gaśnica w pobliżu (pył drewna + iskra z frezu
  trafiającego w zszywkę/gwóźdź).
