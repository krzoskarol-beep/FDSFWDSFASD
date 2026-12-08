# Charter Communications (CHTR) — analiza długoterminowa, 8.12.2026

Kurs 178,39 $ (zamknięcie 8.12). Analiza poza systemem, nie jest sygnałem: system nie ma zatwierdzonej strategii
na pojedyncze spółki. Model: `paper-trading/analizy/wycena_chtr.py` (bez sieci, da się powtórzyć).

## Werdykt w jednym zdaniu

Przy obecnych trendach (przychody −1,5% r/r) wartość wychodzi **ok. 180 $ — tyle, ile kurs**; łącznie z wyceną
porównawczą ok. 210 $ (+18%). Wynik zależy prawie całkowicie od tego, czy plan oszczędności i spadek inwestycji
zatrzymają spadek zysku — przy długu 4× EBITDA akcje to tylko 21% wartości firmy, więc każda zmiana założeń
porusza cenę akcji kilkukrotnie mocniej.

## Co się dzieje w spółce (fakty)

- **Nowy kontrakt?** W listopadzie–grudniu 2026 nie znalazłem nowej dużej umowy. Skok 7–8.12 to wypowiedzi prezesa
  na konferencji UBS: Starlink bez istotnego wpływu, oszczędności 2 mld $ + >1 mld $ synergii z Cox, spadek
  inwestycji od 2027 („eksplozja wolnych przepływów”), cel zadłużenia 3,5× w ok. 3 lata.
- **Przejęcie Cox zamknięte 19.08.2026** (34,5 mld $): +11 mln gospodarstw, +5 mln klientów. Cox Enterprises dostał
  ~33,6 mln jednostek Charter Holdings, 6 mld $ jednostek uprzywilejowanych (6,875%) i ~4 mld $ gotówki; ma ok. 26%.
  Od 16.09 oferta Spectrum na rynkach Cox — spółka raportuje poprawę trendów klientów.
- **III kw. 2026 (pro forma):** przychody 16,5 mld (−1,5% r/r), skorygowana EBITDA 6,6 mld (−4,0%), internet
  −233 tys. klientów (rok wcześniej −171 tys.), komórki +508 tys. linii (13,5 mln), TV −9,8% przychodów.
  Strata netto 2,4 mld $ — z odpisu licencji 6,3 mld $ (bezgotówkowy). Wolne przepływy w kwartale 0,67 mld $ (−58%).
- **Dług:** 108,6 mld $ nominału; dług/EBITDA ok. 4,0×. Nowe obligacje kosztują 6,05–7,85%.
- **Analitycy (Yahoo, 18 osób):** zalecenie „trzymaj”, średnia cena docelowa 157,7 $, mediana 137,5 $
  (rozrzut 73–345 $) — część celów sprzed rajdu.

## Założenia (rok bazowy 2026 pro forma)

Przychody 66,4 mld, EBITDA 27,3 mld (41,1%), capex 13,0 mld (wytyczna), amortyzacja 16% przychodów, podatek 24%.
Most do akcji: dług 108,6 − gotówka 0,6 + uprzywilejowane Cox 6,0 (zamiana daleko nad kursem → jak dług);
165 mln akcji A + jednostek zwykłych (szacunek z 26% Cox; Yahoo podaje ~179 mln z uprzywilejowanymi).
Uczciwie: pierwsza wersja bazy (przychody −0,5%, marża 42,5%, wzrost końcowy 1%, WACC 7%) dawała 409 $ —
uznałem ją za zbyt optymistyczną wobec spadku EBITDA o 4% r/r i zostawiłem jako scenariusz „plan zarządu”.

## Wyniki

```
Rynek: EV 143.5 mld, EV/EBITDA 5.25x, dług/EBITDA 3.98x, kapitał akcyjny = 21% EV; kurs zakłada spadek przychodów -0.7% rocznie przy reszcie założeń bazowych

DCF bazowy: FCFF 2027–2031 (mld $): 10.6 11.3 11.2 11.0 10.8 | EBITDA: 27.0 26.7 26.3 25.9 25.6
EV 143.6 mld, udział wartości końcowej 69% (Gordon 144, mnożnik 141), cena 179 $
scenariusz byk: 571 $
scenariusz plan zarządu: 409 $
scenariusz baza: 179 $
scenariusz niedźwiedź: -123 $

Porównawcza: EV/EBITDA 5.64x → 241 $, P/E 6.8x → 309 $, EV/Przychody 2.06x → 137 $; mediana 241 $
Łącznie (50/50): 210 $ vs kurs 178.39 $ (+18%)

Wrażliwość ceny ($) — WACC × wzrost końcowy (pozostałe jak baza):
WACC \ g | -1.5% | -0.8% | 0.0% | 0.8% | 1.5%
6.5% | 191 | 224 | 264 | 315 | 382
7.0% | 156 | 185 | 219 | 262 | 317
7.5% | 125 | 149 | 179 | 215 | 261
8.0% | 96 | 117 | 143 | 174 | 213
8.5% | 69 | 88 | 111 | 138 | 170

Wrażliwość — marża EBITDA docelowa × capex % przychodów:
marża \ capex | 15.5% | 16.5% | 17.0% | 17.5% | 18.5%
39.0% | 149 | 118 | 102 | 87 | 56
40.5% | 195 | 164 | 148 | 133 | 102
41.5% | 226 | 195 | 179 | 164 | 132
42.5% | 256 | 225 | 210 | 194 | 163
43.5% | 287 | 256 | 241 | 225 | 194

Monte Carlo (20 000): percentyle 5/10/25/50/75/90/95: 17 / 50 / 109 / 181 / 257 / 332 / 381 $
wartość > kurs 178.39: 51%; > 250 $: 27%; < 100 $: 22%; ≤ 0 (kapitał wymazany przez dług): 3.3%
```

Ujemna cena w scenariuszu niedźwiedzia oznacza, że wartość firmy nie pokrywa długu — w praktyce akcja nie spada
poniżej zera, ale może stracić większość wartości (jak Altice USA / Cable One).

## Co decyduje (od najważniejszego)

1. **Utrata klientów internetu** (światłowody, internet komórkowy 5G, Starlink). Każdy 1 p.p. rocznego wzrostu
   przychodów to ~±50–60 $ na akcji.
2. **Czy oszczędności 3 mld $ zostaną w zysku** — marża ±1 p.p. to ok. ±30 $ na akcji.
3. **Spadek inwestycji od 2027** — capex ±1 p.p. przychodów to ok. ±30 $.
4. **Stopy procentowe / koszt kapitału** — WACC ±0,5 p.p. to ok. ±35–40 $.
5. **Ryzyka:** refinansowanie 108 mld długu przy 6–8%, Cox (26%) jako duży akcjonariusz, integracja, regulacje.

## Monte Carlo — co to znaczy dla pozycji

Rozkład wartości jest bardzo szeroki (5–95%: 17–381 $), mediana ≈ kurs. Szansa, że akcja jest warta więcej niż
178 $: ~51%; więcej niż 250 $: ~27%; mniej niż 100 $: ~22%. To profil „wysokie ryzyko, wysoka możliwa nagroda”:
pozycja ma sens tylko jako niewielka część portfela, której utratę w złym scenariuszu da się znieść.

Źródła: [raport III kw. 2026](https://ir.charter.com/news-releases/news-release-details/charter-announces-third-quarter-2026-results-and-launches-new),
[zamknięcie Cox](https://www.prnewswire.com/news-releases/charter-and-cox-communications-complete-transaction-benefiting-customers-local-communities-employees-and-shareholders-302855936.html),
[konferencja UBS](https://www.investing.com/news/transcripts/charter-communications-at-ubs-conference-overhaul-aims-to-revive-growth-93CH-5071582),
[Benzinga 8.12](https://www.benzinga.com/markets/equities/26/12/63965912/stock-market-today-cybersecurity-rebound-charter-sailpoint-microsoft),
dane rynkowe i mnożniki: Yahoo Finance (8.12.2026).
