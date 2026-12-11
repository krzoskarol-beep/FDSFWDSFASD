# Wyniki badań w USD (informacyjnie)

Okres badań 2011-01-01 → 2026-12-10. Kurs USD/PLN zmieniał się średnio o +2.16% rocznie (dolar się umacniał), więc w dolarach wszystkie wyniki są o tyle niższe niż w złotówkach.
Bramka bez zmian: strategia i SPY przeliczają się tym samym kursem, więc „bije / nie bije SPY” wychodzi tak samo w obu walutach.

SPY kup i trzymaj: +15.7% rocznie w PLN, **+13.3% rocznie w USD**.

| Badanie | CAGR w PLN | CAGR w USD | SPY w USD | Różnica do SPY |
|---|---:|---:|---:|---:|
| strategia-v2-momentum | +2.8% | +0.6% | +13.4% | -12.7 pkt |
| strategia-v3-sektory | +6.5% | +4.2% | +13.4% | -9.1 pkt |
| strategia-v4-przelom-miesiaca | -1.9% | -4.0% | +13.4% | -17.3 pkt |
| strategia-v5-pead | +6.8% | +4.5% | +13.4% | -8.8 pkt |
| strategia-v7-podwyzki | +10.9% | +8.6% | +13.8% | -5.3 pkt |

Uwaga: PEAD (v5) miał krótszy okres badania (historia zaskoczeń z Yahoo) — przeliczenie kursem z całego okresu jest tam przybliżone.

Źródło liczb strategii: `rejestr-prob.json` (wyniki netto po kosztach, w PLN). Przeliczenie: (1 + CAGR_PLN) / (1 + zmiana kursu) − 1.
