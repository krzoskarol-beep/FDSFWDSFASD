# Etap 6 — źródła informacji na prawdziwych danych (2026-12-21)

Cykl godzinowy na bazie laboratorium z kodem etapu 6:

```
python -m quant_lab --home <katalog laboratorium> hourly --extras --news --no-evolve
```

Log etapów cyklu (09:29–09:30 UTC):

```
2026-12-21 09:29:39,572 INFO quant_lab: etap sync: koniec (25.8 s) {'BTC:1h': {'provider': 'binance', 'rows': 5, 'gaps': 0, 'errors': []}, 'ETH:1h': {'provider': 'binance', 'rows': 5, 'gaps': 0, 'errors': []}, 'SOL:1h': {'provider': 'binance', 'rows': 5, 'gaps': 0, 'errors': []}, 'BNB:1h': {'provider': 'binance', 'rows': 5, 'gaps': 0, 'errors': []}, 'XRP:1h': {'pro
2026-12-21 09:30:05,806 INFO quant_lab: etap extras: koniec (26.2 s) {'books': {'BTC': {'source': 'coinbase', 'spread_bps': 0.0}, 'ETH': {'source': 'coinbase', 'spread_bps': 0.54}, 'SOL': {'source': 'coinbase', 'spread_bps': 1.73}, 'BNB': {'source': 'binance', 'spread_bps': 2.26}, 'XRP': {'source': 'coinbase', 'spread_bps': 1.31}}, 'derivatives': 195, 'l2': {'kraken:
2026-12-21 09:30:08,624 INFO quant_lab: etap news: koniec (2.8 s) {'federal_reserve': {'items': 20, 'new': 0}, 'sec': {'items': 25, 'new': 0}, 'cftc': {'items': 10, 'new': 0}, 'treasury': {'items': 346, 'new': 0}, 'white_house': {'items': 30, 'new': 0}, 'ecb': {'items': 15, 'new': 0}, 'fed_speeches': {'items': 15, 'new': 15}, 'fed_testimony': {'items': 15, 'new': 
2026-12-21 09:30:09,671 INFO quant_lab: etap detectors: koniec (0.0 s) {'crash': 20.9, 'regime': 'neutral', 'top_opportunity': ('LTC', 43.2)}
2026-12-21 09:30:17,702 INFO quant_lab: etap forward: koniec (8.0 s) {'strategies': 112, 'decisions': 37, 'fills': 103, 'bars': 1, 'last_ts': 1797840000}
2026-12-21 09:30:19,191 INFO quant_lab: etap ml: koniec (1.5 s) {'now': 1797840000, 'predictions': 0, 'monitor': {'status': 'no_champion'}, 'regime': {'changed': False, 'vol_ratio': 0.797, 't_mean': 0.425}, 'round': {'decision': 'skipped', 'reason': 'za mało nowych danych od 1797836400'}}
2026-12-21 09:30:19,236 INFO quant_lab: etap news_impact: koniec (0.0 s) 324
2026-12-21 09:30:21,367 INFO quant_lab: etap counterfactual: koniec (2.1 s) {'new_base': 103, 'computed': 1311}
2026-12-21 09:30:23,074 INFO quant_lab: etap resources: koniec (0.0 s) {'load1': 0.28, 'cpus': 4, 'ram_total_mb': 16087.03515625, 'ram_available_mb': 15520.015625, 'process_rss_mb': 228.609375, 'disk_free_gb': 58.347618103027344, 'disk_used_pct': 4.124972573169666, 'issues': []}
2026-12-21 09:30:23,127 INFO quant_lab: etap dashboard: koniec (0.0 s) /tmp/claude-0/s/743903681812/scratchpad/lab2/dashboard.html
2026-12-21 09:30:23,127 INFO quant_lab: etap finished: koniec (0.0 s) 2026-12-21T09:30:23+00:00
```

Zawartość tabel źródeł po cyklu (zapytania SQL na bazie laboratorium):

```
source_checks (ostatnie):
["hyperliquid_market", "ok", "", "2026-12-21T09:29:49+00:00", 705, 0.78]
["hyperliquid_leaders", "ok", "", "2026-12-21T09:29:49+00:00", 561, 11.95]
["stablecoin_supply", "ok", "", "2026-12-21T09:29:49+00:00", 7, 0.37]
["stablecoin_supply_history", "ok", "", "2026-12-21T09:29:49+00:00", 3310, 0.42]
["sec_form4", "unavailable", "SEC wymaga User-Agent z nazwą i adresem kontaktowym (zasady fair access); ustaw zmienną QUANT_LAB_SEC_UA, np. 'Nazwa Projektu kontakt@domena'", "2026-12-21T09:29:49+00:00", 0, 0.0]
["sec_13f", "unavailable", "SEC wymaga User-Agent z nazwą i adresem kontaktowym (zasady fair access); ustaw zmienną QUANT_LAB_SEC_UA, np. 'Nazwa Projektu kontakt@domena'", "2026-12-21T09:29:49+00:00", 0, 0.0]
["etf_dollar_volume", "ok", "", "2026-12-21T09:29:49+00:00", 323, 2.48]
["etf_creations", "unavailable", "przepływy kreacji/umorzeń publikują emitenci i agregatory; brak darmowego API dostępnego z tego środowiska", "2026-12-21T09:29:49+00:00", 0, 0.0]
["onchain_whales", "unavailable", "transfery on-chain (Etherscan/Whale Alert) wymagają klucza API lub płatnego planu; hosty niedostępne z tego środowiska", "2026-12-21T09:29:49+00:00", 0, 0.0]
source_obs per źródło:
('etf_dollar_volume', 323, '2026-09-21 13:30:00', '2026-12-18 14:30:00', '2026-09-22 13:30:00', '2026-12-21 09:29:49')
('hyperliquid_leaders', 561, '2026-12-21 09:29:49', '2026-12-21 09:30:02', '2026-12-21 09:29:49', '2026-12-21 09:29:49')
('hyperliquid_market', 705, '2026-12-21 09:29:49', '2026-12-21 09:29:49', '2026-12-21 09:29:49', '2026-12-21 09:29:49')
('stablecoin_supply', 7, '2026-12-21 09:29:49', '2026-12-21 09:29:49', '2026-12-21 09:29:49', '2026-12-21 09:29:49')
('stablecoin_supply_history', 3310, '2017-11-29 00:00:00', '2026-12-21 00:00:00', '2017-11-30 00:00:00', '2026-12-21 09:29:49')
Hyperliquid — ustawienie liderów (netto/brutto) dla monet laboratorium:
('agg:ADA', 0.101, '{"accounts": 3, "gross_usd": 781534.68316, "net_usd": 79314.86639999994}', '2026-12-21 09:30:02', '2026-12-21 09:29:49')
('agg:AVAX', -0.123, '{"accounts": 4, "gross_usd": 350320.032006, "net_usd": -43243.13533799999}', '2026-12-21 09:30:02', '2026-12-21 09:29:49')
('agg:BNB', -1.0, '{"accounts": 5, "gross_usd": 528334.7677, "net_usd": -528334.7677}', '2026-12-21 09:30:02', '2026-12-21 09:29:49')
('agg:BTC', -0.867, '{"accounts": 7, "gross_usd": 186505805.534, "net_usd": -161687446.742}', '2026-12-21 09:30:02', '2026-12-21 09:29:49')
('agg:DOGE', -1.0, '{"accounts": 5, "gross_usd": 3707587.585489, "net_usd": -3707587.585489}', '2026-12-21 09:30:02', '2026-12-21 09:29:49')
('agg:ETH', -1.0, '{"accounts": 6, "gross_usd": 113668658.41416, "net_usd": -113668658.41416}', '2026-12-21 09:30:02', '2026-12-21 09:29:49')
('agg:LINK', -0.938, '{"accounts": 3, "gross_usd": 1665496.0937, "net_usd": -1561457.08574}', '2026-12-21 09:30:02', '2026-12-21 09:29:49')
('agg:LTC', -1.0, '{"accounts": 3, "gross_usd": 1183319.85072, "net_usd": -1183319.85072}', '2026-12-21 09:30:02', '2026-12-21 09:29:49')
('agg:SOL', -0.997, '{"accounts": 5, "gross_usd": 28366997.3514, "net_usd": -28271074.86804}', '2026-12-21 09:30:02', '2026-12-21 09:29:49')
('agg:XRP', -0.119, '{"accounts": 5, "gross_usd": 4077210.2316, "net_usd": -485456.0612000001}', '2026-12-21 09:30:02', '2026-12-21 09:29:49')
Hyperliquid — funding i OI:
('BTC:funding', 9.3611e-06)
('BTC:oi_usd', 2063362566.155991)
('ETH:funding', 1.25e-05)
('ETH:oi_usd', 1081992861.4453208)
Stablecoiny — podaż łączna (ostatnie 3 dni historii i pomiar bieżący):
('stablecoin_supply', '2026-12-21 09:29:49', '2026-12-21 09:29:49', 280984352778.7044)
('stablecoin_supply_history', '2026-12-21 00:00:00', '2026-12-22 00:00:00', 279104129727.13)
('stablecoin_supply_history', '2026-12-20 00:00:00', '2026-12-21 00:00:00', 279004693427.0)
('stablecoin_supply_history', '2026-12-19 00:00:00', '2026-12-20 00:00:00', 278782394983.0)
Wypowiedzi banku centralnego (news):
('ecb', 15, '2026-12-18T14:00:00+00:00')
('fed_speeches', 15, '2026-12-18T16:00:00+00:00')
('fed_testimony', 15, '2026-12-14T21:00:00+00:00')
('white_house', 30, '2026-12-21T01:42:46+00:00')
```

Uwaga (B14): 561 obserwacji liderów Hyperliquid z tego cyklu ma `available_ts` (09:29:49) o 13 s wcześniejsze niż
znacznik odpowiedzi serwera (09:30:02). Tabela jest tylko do dopisywania — wiersze nie zostały zmienione. Na
siatce godzinowej oba czasy należą do tej samej świecy (09:00), więc nie wpłynęło to na żadną decyzję. Od
poprawki `available_ts = max(pobranie, publikacja)`.

Test informacyjności przepływu stablecoinów (przyczynowy: podaż znana po końcu dnia, zwrot BTC w kolejnych
7 dniach, 2024-12-22 → 2026-12-14):

```
dzienne (nakładające się) n= 723 Spearman= 0.115 p= 0.0019
tygodniowe (rozłączne) n= 104 Spearman= 0.076 p= 0.4425
tercyle (rozłączne tygodnie): odpływ 35 tyg., średnio −2,54%; środek 34, +0,69%; napływ 35, −0,21%
```
Istotność w oknach nakładających się jest zawyżona; w rozłącznych tygodniach brak istotnej zależności.
