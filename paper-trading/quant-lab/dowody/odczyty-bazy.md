# Dowody działania

Wygenerowano 2026-12-21T04:24:55+00:00 na podstawie bazy `lab.sqlite`. Python 3.13.18, Linux-6.18.44-fc-v3140-x86_64-with-glibc2.39.

Każda tabela to wynik zapytania SQL na bazie laboratorium (zapytanie podane nad tabelą).

## Rzeczywiste ceny: świece wg źródła i interwału

`SELECT symbol, interval, source, COUNT(*) n, datetime(MIN(ts),'unixepoch') od, datetime(MAX(ts),'unixepoch') do FROM bars GROUP BY 1,2,3 ORDER BY 1,2,3`

| symbol | interval | source | n | od | do |
|---|---|---|---|---|---|
| ADA | 1h | binance | 17520 | 2024-12-21 04:00:00 | 2026-12-21 03:00:00 |
| AVAX | 1h | binance | 17520 | 2024-12-21 04:00:00 | 2026-12-21 03:00:00 |
| BNB | 1h | binance | 17520 | 2024-12-21 04:00:00 | 2026-12-21 03:00:00 |
| BNB | 1m | binance | 1454 | 2026-12-20 03:48:00 | 2026-12-21 04:01:00 |
| BNB | 5m | binance | 1442 | 2026-12-16 03:50:00 | 2026-12-21 03:55:00 |
| BTC | 1h | binance | 17520 | 2024-12-21 04:00:00 | 2026-12-21 03:00:00 |
| BTC | 1m | binance | 1453 | 2026-12-20 03:48:00 | 2026-12-21 04:01:00 |
| BTC | 1m | ws_coinbase | 2 | 2026-12-21 03:47:00 | 2026-12-21 04:02:00 |
| BTC | 5m | binance | 1442 | 2026-12-16 03:50:00 | 2026-12-21 03:55:00 |
| DOGE | 1h | binance | 17520 | 2024-12-21 04:00:00 | 2026-12-21 03:00:00 |
| DXY | 1d | yahoo | 1255 | 2021-12-22 05:00:00 | 2026-12-18 05:00:00 |
| ETH | 1h | binance | 17520 | 2024-12-21 04:00:00 | 2026-12-21 03:00:00 |
| ETH | 1m | binance | 1453 | 2026-12-20 03:48:00 | 2026-12-21 04:01:00 |
| ETH | 1m | ws_coinbase | 2 | 2026-12-21 03:47:00 | 2026-12-21 04:02:00 |
| ETH | 5m | binance | 1442 | 2026-12-16 03:50:00 | 2026-12-21 03:55:00 |
| GOLD | 1d | yahoo | 1256 | 2021-12-22 05:00:00 | 2026-12-18 05:00:00 |
| IRX | 1d | yahoo | 1253 | 2021-12-22 13:20:00 | 2026-12-18 13:20:00 |
| LINK | 1h | binance | 17520 | 2024-12-21 04:00:00 | 2026-12-21 03:00:00 |
| LTC | 1h | binance | 17520 | 2024-12-21 04:00:00 | 2026-12-21 03:00:00 |
| NDX | 1d | yahoo | 1253 | 2021-12-22 14:30:00 | 2026-12-18 14:30:00 |
| OIL | 1d | yahoo | 1255 | 2021-12-22 05:00:00 | 2026-12-18 05:00:00 |
| SOL | 1h | binance | 17520 | 2024-12-21 04:00:00 | 2026-12-21 03:00:00 |
| SOL | 1m | binance | 1453 | 2026-12-20 03:48:00 | 2026-12-21 04:01:00 |
| SOL | 1m | ws_coinbase | 2 | 2026-12-21 03:47:00 | 2026-12-21 04:02:00 |
| SOL | 5m | binance | 1442 | 2026-12-16 03:50:00 | 2026-12-21 03:55:00 |
| SPX | 1d | yahoo | 1253 | 2021-12-22 14:30:00 | 2026-12-18 14:30:00 |
| TLT | 1d | yahoo | 1253 | 2021-12-22 14:30:00 | 2026-12-18 14:30:00 |
| TNX | 1d | yahoo | 1253 | 2021-12-22 13:20:00 | 2026-12-18 13:20:00 |
| USDC | 1d | yahoo | 1824 | 2021-12-22 00:00:00 | 2026-12-19 00:00:00 |
| USDC | 1h | yahoo | 1441 | 2026-10-22 03:00:00 | 2026-12-21 03:00:00 |
| USDT | 1d | yahoo | 1824 | 2021-12-22 00:00:00 | 2026-12-19 00:00:00 |
| USDT | 1h | yahoo | 1441 | 2026-10-22 03:00:00 | 2026-12-21 03:00:00 |
| VIX | 1d | yahoo | 1256 | 2021-12-22 08:00:00 | 2026-12-18 08:00:00 |
| XRP | 1h | binance | 17520 | 2024-12-21 04:00:00 | 2026-12-21 03:00:00 |
| XRP | 1m | binance | 1453 | 2026-12-20 03:48:00 | 2026-12-21 04:01:00 |
| XRP | 1m | ws_coinbase | 2 | 2026-12-21 03:47:00 | 2026-12-21 04:02:00 |
| XRP | 5m | binance | 1442 | 2026-12-16 03:50:00 | 2026-12-21 03:55:00 |

## Dziennik pobrań (dostawcy, odmowy, opóźnienia)

`SELECT provider, status, COUNT(*) n, ROUND(AVG(latency_ms)) avg_ms FROM fetch_log GROUP BY 1,2 ORDER BY 1,2`

| provider | status | n | avg_ms |
|---|---|---|---|
| binance | ok | 40 | 6179.0 |
| yahoo | ok | 26 | 407.0 |

## Dane WebSocket: liczba wiadomości

`SELECT provider, COUNT(*) n, MIN(received_at) od, MAX(received_at) do FROM ws_messages GROUP BY 1`

| provider | n | od | do |
|---|---|---|---|
| coinbase | 1271 | 2026-12-21T03:47:49+00:00 | 2026-12-21T04:03:14+00:00 |

## Dane WebSocket: przykładowe surowe wiadomości

`SELECT provider, received_at, substr(payload,1,220) payload FROM ws_messages ORDER BY id DESC LIMIT 3`

| provider | received_at | payload |
|---|---|---|
| coinbase | 2026-12-21T04:03:14+00:00 | {"type": "match", "trade_id": 1195815893, "maker_order_id": "a7b1f8fb-0d7d-4601-b487-a377377572b6", "taker_order_id": "f1d28e71-28c5-4d98-b58f-aa953329ac55", "side": "buy", "size": "0.000219", "price": "45577.6", "produc |
| coinbase | 2026-12-21T04:03:14+00:00 | {"type": "match", "trade_id": 865036754, "maker_order_id": "9861e240-049d-4e4d-b9cb-5f61cd0116e5", "taker_order_id": "75d97be8-a1e2-4d1d-a923-08275b4ebc23", "side": "buy", "size": "0.06744313", "price": "1504.43", "produ |
| coinbase | 2026-12-21T04:03:14+00:00 | {"type": "match", "trade_id": 865036753, "maker_order_id": "700d6923-a40b-4aa9-b508-50c8acb605fc", "taker_order_id": "75d97be8-a1e2-4d1d-a923-08275b4ebc23", "side": "buy", "size": "0.13302568", "price": "1504.45", "produ |

## Świece 1m zbudowane z transakcji WebSocket

`SELECT symbol, COUNT(*) n, datetime(MAX(ts),'unixepoch') ostatnia FROM bars WHERE substr(source,1,3)='ws_' GROUP BY 1`

| symbol | n | ostatnia |
|---|---|---|
| BTC | 2 | 2026-12-21 04:02:00 |
| ETH | 2 | 2026-12-21 04:02:00 |
| SOL | 2 | 2026-12-21 04:02:00 |
| XRP | 2 | 2026-12-21 04:02:00 |

## Księga zleceń (migawki)

`SELECT source, symbol, COUNT(*) n, ROUND(AVG((ask-bid)/((ask+bid)/2)*1e4),2) spread_bps, ROUND(AVG(bid_depth_usd)) bid_depth_1pct FROM book_snapshots GROUP BY 1,2`

| source | symbol | n | spread_bps | bid_depth_1pct |
|---|---|---|---|---|
| binance | BNB | 2 | 2.25 | 2470727.0 |
| coinbase | BTC | 2 | 0.0 | 12663311.0 |
| coinbase | ETH | 2 | 0.77 | 6388876.0 |
| coinbase | SOL | 2 | 1.7 | 3190706.0 |
| coinbase | XRP | 2 | 1.31 | 4010750.0 |

## Instrumenty pochodne (funding, open interest)

`SELECT source, symbol, COUNT(*) n, AVG(funding_rate) funding, MAX(open_interest) oi FROM derivatives GROUP BY 1,2`

| source | symbol | n | funding | oi |
|---|---|---|---|---|
| kraken_futures | ADA | 2 | -9.060332916415e-07 | 29202044.0 |
| kraken_futures | AVAX | 2 | -9.461003274624901e-05 | 358908.51 |
| kraken_futures | BNB | 2 | 0.013574527161604242 | 11911.09 |
| kraken_futures | BTC | 2 | 0.3119999604865473 | 2534.9083 |
| kraken_futures | DOGE | 2 | -1.73867639405e-06 | 49677610.0 |
| kraken_futures | ETH | 2 | 0.004948250982542167 | 25895.808 |
| kraken_futures | LINK | 2 | -2.0644424249985e-06 | 344352.3 |
| kraken_futures | LTC | 2 | -5.835694943437499e-05 | 92640.73 |
| kraken_futures | SOL | 2 | 0.0014020050401666664 | 367871.83 |
| kraken_futures | SPX | 2 | -3.6166115088942004e-05 | 707761.0 |
| kraken_futures | USDC | 2 | -1.4708258286875e-05 | 12979.0 |
| kraken_futures | USDT | 2 | -3.21459451923125e-05 | 10835.0 |
| kraken_futures | XRP | 2 | -4.383839088e-06 | 8957538.0 |

## Portfele: 100 wariantów badawczych i 12 głównych

`SELECT kind, status, COUNT(*) n, SUM(capital) kapital FROM strategies GROUP BY 1,2`

| kind | status | n | kapital |
|---|---|---|---|
| lab | active | 100 | 600000.0 |
| lab | retired | 73 | 438000.0 |
| main | active | 12 | 72000.0 |

## Rodziny wariantów badawczych (aktywne)

`SELECT family, COUNT(*) n, MIN(slot) od, MAX(slot) do FROM strategies WHERE kind='lab' AND status='active' GROUP BY 1 ORDER BY 3`

| family | n | od | do |
|---|---|---|---|
| momentum | 10 | 1 | 10 |
| trend | 10 | 11 | 20 |
| meanrev | 10 | 21 | 30 |
| breakout | 10 | 31 | 40 |
| whale | 10 | 41 | 50 |
| copy | 10 | 51 | 60 |
| news | 10 | 61 | 70 |
| ml | 10 | 71 | 80 |
| dynport | 10 | 81 | 90 |
| hybrid | 10 | 91 | 100 |

## Zapisy w bazie: decyzje, zlecenia, wykonania

`SELECT (SELECT COUNT(*) FROM decisions) decyzje, (SELECT COUNT(*) FROM orders) zlecenia, (SELECT COUNT(*) FROM fills) wykonania, (SELECT COUNT(*) FROM equity) wyceny`

| decyzje | zlecenia | wykonania | wyceny |
|---|---|---|---|
| 311 | 311 | 78 | 151 |

## Symulowane kupna i sprzedaże wg powodu (stop, trailing, ochrona zysku)

`SELECT side, reason, COUNT(*) n, SUM(partial) czesciowe, ROUND(SUM(fee),2) prowizje FROM fills GROUP BY 1,2 ORDER BY 3 DESC`

| side | reason | n | czesciowe | prowizje |
|---|---|---|---|---|
| buy | rebalance | 78 | 6 | 60.35 |

## Poprawność prowizji (10 pb od wartości) — 5 ostatnich wykonań

`SELECT fill_id, symbol, side, qty, price, fee, ROUND(qty*price*0.001,10) oczekiwana, ABS(fee-qty*price*0.001) < 1e-6 zgodna FROM fills ORDER BY seq DESC LIMIT 5`

| fill_id | symbol | side | qty | price | fee | oczekiwana | zgodna |
|---|---|---|---|---|---|---|---|
| F-96475a2cff1b471c | BTC | buy | 0.04381688922 | 45653.910356083 | 2.0004123325 | 2.0004123325 | 1 |
| F-bf4e324234624313 | ETH | buy | 1.201289383939 | 1498.7149649177 | 1.8003903769 | 1.8003903769 | 1 |
| F-0517f0e8749a423b | SOL | buy | 30.61745194761 | 58.7929388119 | 1.8000899789 | 1.8000899789 | 1 |
| F-36c7f0f89e1b4774 | BTC | buy | 0.039727286499 | 45653.8968997073 | 1.813705442 | 1.8137054419 | 1 |
| F-6ace8e1e71fc4b75 | ETH | buy | 1.210187019817 | 1498.715021419 | 1.8137254653 | 1.8137254653 | 1 |

## Częściowe wykonania (limit udziału w wolumenie)

`SELECT strategy_id, symbol, datetime(ts,'unixepoch') t, qty, price FROM fills WHERE partial=1 LIMIT 5`

| strategy_id | symbol | t | qty | price |
|---|---|---|---|---|
| M02 | BTC | 2026-12-21 03:00:00 | 0.012986476803 | 45653.7830598456 |
| M03 | BTC | 2026-12-21 03:00:00 | 0.013291095602 | 45653.784834658 |
| M04 | BTC | 2026-12-21 03:00:00 | 0.013133248856 | 45653.7839167629 |
| M06 | BTC | 2026-12-21 03:00:00 | 0.009089835481 | 45653.75819628 |
| M08 | BTC | 2026-12-21 03:00:00 | 0.01084782753 | 45653.7699717619 |

## Trailing stop: pozycje z aktualizowanym stopem

`SELECT strategy_id, symbol, ROUND(avg_price,4) avg, ROUND(trail_high,4) maks, ROUND(stop,4) stop FROM positions WHERE trail_high IS NOT NULL LIMIT 8`

| strategy_id | symbol | avg | maks | stop |
|---|---|---|---|---|
| S045-v1-d27744 | DOGE | 0.0481 | 0.0483 | 0.0459 |
| S045-v1-d27744 | SOL | 58.7927 | 59.29 | 56.3255 |
| M02 | DOGE | 0.0481 | 0.0483 | 0.0445 |
| M02 | ADA | 0.1307 | 0.1312 | 0.1207 |
| M02 | AVAX | 5.8954 | 5.926 | 5.4519 |
| M02 | SOL | 58.7924 | 59.29 | 54.5468 |
| M02 | LINK | 7.7509 | 7.809 | 7.1843 |
| M02 | XRP | 0.7666 | 0.7694 | 0.7078 |

## Reakcja na spadki: Crash Risk i zdarzenia ochrony zysku

`SELECT (SELECT MAX(score) FROM crash_risk) max_crash, (SELECT COUNT(*) FROM crash_risk WHERE score>=61) godzin_blokady, (SELECT COUNT(*) FROM protection_events) zdarzenia_ochrony, (SELECT COUNT(*) FROM fills WHERE reason IN ('stop','trailing_stop')) wyjscia_stop`

| max_crash | godzin_blokady | zdarzenia_ochrony | wyjscia_stop |
|---|---|---|---|
| 13.980675226877889 | 0 | 0 | 0 |

## Modele ML (wersje, walidacja, wycofania)

`SELECT name, version, status, substr(metrics,1,120) metryki FROM models ORDER BY created_at DESC LIMIT 10`

| name | version | status | metryki |
|---|---|---|---|
| ml-logistic-h24 | 1 | active | {"t": 1738152000, "auc": 0.40615780711214466, "status": "active", "version": 1, "n_train": 7210, "replaced_live_auc": nu |
| ml-logistic-h24 | 2 | active | {"t": 1740744000, "auc": 0.5615427536809502, "status": "active", "version": 2, "n_train": 14410, "replaced_live_auc": 0. |
| ml-logistic-h24 | 3 | active | {"t": 1743336000, "auc": 0.5768506941731135, "status": "active", "version": 3, "n_train": 21610, "replaced_live_auc": 0. |
| ml-logistic-h24 | 4 | active | {"t": 1745928000, "auc": 0.6016629016246229, "status": "active", "version": 4, "n_train": 28810, "replaced_live_auc": 0. |
| ml-logistic-h24 | 5 | active | {"t": 1748520000, "auc": 0.5428413441155199, "status": "active", "version": 5, "n_train": 36010, "replaced_live_auc": 0. |
| ml-logistic-h24 | 6 | active | {"t": 1751112000, "auc": 0.4485402526738069, "status": "active", "version": 6, "n_train": 43210, "replaced_live_auc": 0. |
| ml-logistic-h24 | 6 | rolled_back | {"t": 1753704000, "auc": 0.40862115293437623, "status": "rolled_back", "kept_version": 6, "kept_live_auc": 0.48590575962 |
| ml-logistic-h24 | 7 | active | {"t": 1756296000, "auc": 0.48196962465318205, "status": "active", "version": 7, "n_train": 57610, "replaced_live_auc": 0 |
| ml-logistic-h24 | 8 | active | {"t": 1758888000, "auc": 0.5276920794576657, "status": "active", "version": 8, "n_train": 64810, "replaced_live_auc": 0. |
| ml-logistic-h24 | 9 | active | {"t": 1761480000, "auc": 0.5047707376940942, "status": "active", "version": 9, "n_train": 72010, "replaced_live_auc": 0. |

## Backtesty: zapisane metryki

`SELECT phase, COUNT(DISTINCT strategy_id) strategie, datetime(MAX(asof),'unixepoch') stan_na FROM metrics GROUP BY 1`

| phase | strategie | stan_na |
|---|---|---|
| backtest | 185 | 2026-12-21 03:00:00 |

## Ranking i ewolucja

`SELECT week, action, COUNT(*) n FROM rankings GROUP BY 1,2 ORDER BY 1,2`

| week | action | n |
|---|---|---|
| 2026-W52 | combine | 27 |
| 2026-W52 | explore | 19 |
| 2026-W52 | immature | 9 |
| 2026-W52 | keep | 18 |
| 2026-W52 | optimize | 27 |

## Poziomy gotowości

`SELECT level, COUNT(*) n FROM strategies GROUP BY 1 ORDER BY 1`

| level | n |
|---|---|
| 0 | 76 |
| 1 | 104 |
| 2 | 4 |
| 3 | 1 |

## Audyt godzinny

`SELECT ts, ok, ROUND(duration_ms) ms FROM audit_runs ORDER BY id DESC LIMIT 5`

| ts | ok | ms |
|---|---|---|
| 2026-12-21T04:03:29+00:00 | 1 | 1561.0 |
| 2026-12-21T03:48:49+00:00 | 1 | 968.0 |

## Incydenty (awarie, restart, odzysk)

`SELECT kind, severity, COUNT(*) n, MAX(ts) ostatni FROM incidents GROUP BY 1,2 ORDER BY 4 DESC`

BRAK zapisów.

## Raporty dzienne

`SELECT day, created_at, sha256 FROM reports ORDER BY day DESC LIMIT 5`

| day | created_at | sha256 |
|---|---|---|
| 2026-12-20 | 2026-12-21T03:55:16+00:00 | 19bbd543bee5ef0b1c76da9ba12b216bbcaf178cec0cb3020c30ee69c2792897 |

## Kopie zapasowe

`SELECT ts, status, substr(detail,1,200) d FROM health WHERE component='backup' ORDER BY id DESC LIMIT 3`

| ts | status | d |
|---|---|---|
| 2026-12-21T03:55:16+00:00 | ok | {"file": "lab-20261221T035515Z.sqlite.gz", "sha256_ok": true, "db_sha256_ok": true, "integrity": "ok", "counts_ok": true, "rows": 209900, "ok": true} |

## Wiadomości z oficjalnych źródeł

`SELECT source, category, COUNT(*) n, MAX(published_at) ostatnia FROM news GROUP BY 1,2 ORDER BY 3 DESC LIMIT 15`

| source | category | n | ostatnia |
|---|---|---|---|
| treasury | fiscal | 210 | 2026-12-16T15:00:00+00:00 |
| treasury | other | 86 | 2026-12-18T19:00:00+00:00 |
| white_house | other | 29 | 2026-12-21T01:42:46+00:00 |
| treasury | enforcement | 18 | 2026-11-04T18:00:00+00:00 |
| treasury | banking | 17 | 2026-12-02T15:00:00+00:00 |
| sec | other | 13 | 2026-12-18T21:12:39+00:00 |
| ecb | other | 12 | 2026-12-18T14:00:00+00:00 |
| cftc | other | 9 | 2026-12-17T17:50:35+00:00 |
| sec | enforcement | 9 | 2026-12-16T14:30:24+00:00 |
| treasury | conflict | 9 | 2026-09-29T17:00:00+00:00 |
| federal_reserve | other | 7 | 2026-12-04T21:30:00+00:00 |
| treasury | crypto_regulation | 6 | 2026-09-17T18:00:00+00:00 |
| federal_reserve | banking | 5 | 2026-12-17T20:30:00+00:00 |
| federal_reserve | enforcement | 5 | 2026-12-17T16:00:00+00:00 |
| federal_reserve | monetary_policy | 3 | 2026-12-09T19:00:00+00:00 |

## Łańcuch skrótów dziennika wykonań

Sprawdzono 78 wykonań: łańcuch nienaruszony.

## Ostatni cykl godzinowy (podsumowanie)

```json
{
 "started": "2026-12-21T04:02:22+00:00",
 "sync": {
  "BTC:1h": {
   "provider": "binance",
   "rows": 5,
   "gaps": 0,
   "errors": []
  },
  "ETH:1h": {
   "provider": "binance",
   "rows": 5,
   "gaps": 0,
   "errors": []
  },
  "SOL:1h": {
   "provider": "binance",
   "rows": 5,
   "gaps": 0,
   "errors": []
  },
  "BNB:1h": {
   "provider": "binance",
   "rows": 5,
   "gaps": 0,
   "errors": []
  },
  "XRP:1h": {
   "provider": "binance",
   "rows": 5,
   "gaps": 0,
   "errors": []
  },
  "ADA:1h": {
   "provider": "binance",
   "rows": 5,
   "gaps": 0,
   "errors": []
  },
  "DOGE:1h": {
   "provider": "binance",
   "rows": 5,
   "gaps": 0,
   "errors": []
  },
  "AVAX:1h": {
   "provider": "binance",
   "rows": 5,
   "gaps": 0,
   "errors": []
  },
  "LINK:1h": {
   "provider": "binance",
   "rows": 5,
   "gaps": 0,
   "errors": []
  },
  "LTC:1h": {
   "provider": "binance",
   "rows": 5,
   "gaps": 0,
   "errors": []
  },
  "BTC:5m": {
   "provider": "binance",
   "rows": 7,
   "errors": []
  },
  "BTC:1m": {
   "provider": "binance",
   "rows": 18,
   "errors": []
  },
  "ETH:5m": {
   "provider": "binance",
   "rows": 7,
   "errors": []
  },
  "ETH:1m": {
   "provider": "binance",
   "rows": 18,
   "errors": []
  },
  "SOL:5m": {
   "provider": "binance",
   "rows": 7,
   "errors": []
  },
  "SOL:1m": {
   "provider": "binance",
   "rows": 18,
   "errors": []
  },
  "BNB:5m": {
   "provider": "binance",
   "rows": 7,
   "errors": []
  },
  "BNB:1m": {
   "provider": "binance",
   "rows": 19,
   "errors": []
  },
  "XRP:5m": {
   "provider": "binance",
   "rows": 7,
   "errors": []
  },
  "XRP:1m": {
   "provider": "binance",
   "rows": 18,
   "errors": []
  },
  "SPX:1d": {
   "provider": "yahoo",
   "rows": 4,
   "errors": []
  },
  "NDX:1d": {
   "provider": "yahoo",
   "rows": 4,
   "errors": []
  },
  "VIX:1d": {
   "provider": "yahoo",
   "rows": 4,
   "errors": []
  },
  "DXY:1d": {
   "provider": "yahoo",
   "rows": 4,
   "errors": []
  },
  "GOLD:1d": {
   "provider": "yahoo",
   "rows": 4,
   "errors": []
  },
  "OIL:1d": {
   "provider": "yahoo",
   "rows": 4,
   "errors": []
  },
  "TLT:1d": {
   "provider": "yahoo",
   "rows": 4,
   "errors": []
  },
  "TNX:1d": {
   "provider": "yahoo",
   "rows": 4,
   "errors": []
  },
  "IRX:1d": {
   "provider": "yahoo",
   "rows": 4,
   "errors": []
  },
  "USDT:1d": {
   "provider": "yahoo",
   "rows": 4,
   "errors": []
  },
  "USDC:1d": {
   "provider": "yahoo",
   "rows": 4,
   "errors": []
  },
  "USDT:1h": {
   "provider": "yahoo",
   "rows": 5,
   "errors": []
  },
  "USDC:1h": {
   "provider": "yahoo",
   "rows": 5,
   "errors": []
  },
  "_fetch_count": {
   "BTC:1h": 1,
   "ETH:1h": 1,
   "SOL:1h": 1,
   "BNB:1h": 1,
   "XRP:1h": 1,
   "ADA:1h": 1,
   "DOGE:1h": 1,
   "AVAX:1h": 1,
   "LINK:1h": 1,
   "LTC:1h": 1,
   "BTC:5m": 1,
   "BTC:1m": 1,
   "ETH:5m": 1,
   "ETH:1m": 1,
   "SOL:5m": 1,
   "SOL:1m": 1,
   "BNB:5m": 1,
   "BNB:1m": 1,
   "XRP:5m": 1,
   "XRP:1m": 1,
   "SPX:1d": 1,
   "NDX:1d": 1,
   "VIX:1d": 1,
   "DXY:1d": 1,
   "GOLD:1d": 1,
   "OIL:1d": 1,
   "TLT:1d": 1,
   "TNX:1d": 1,
   "IRX:1d": 1,
   "USDT:1d": 1,
   "USDC:1d": 1,
   "USDT:1h": 1,
   "USDC:1h": 1
  }
 },
 "ws": [
  {
   "provider": "coinbase",
   "messages": 595,
   "stored": 595,
   "trades": 478,
   "bars": {
    "BTC": 2,
    "ETH": 2,
    "SOL": 2,
    "XRP": 2
   },
   "errors": [],
   "reconnects": 0
  }
 ],
 "extras": {
  "books": {
   "BTC": {
    "source": "coinbase",
    "spread_bps": 0.0
   },
   "ETH": {
    "source": "coinbase",
    "spread_bps": 0.33
   },
   "SOL": {
    "source": "coinbase",
    "spread_bps": 1.7
   },
   "BNB": {
    "source": "binance",
    "spread_bps": 2.25
   },
   "XRP": {
    "source": "coinbase",
    "spread_bps": 1.31
   }
  },
  "derivatives": 195
 },
 "news": {
  "federal_reserve": {
   "items": 20,
   "new": 0
  },
  "sec": {
   "items": 25,
   "new": 0
  },
  "cftc": {
   "items": 10,
   "new": 0
  },
  "treasury": {
   "items": 346,
   "new": 346
  },
  "white_house": {
   "items": 30,
   "new": 0
  },
  "ecb": {
   "items": 15,
   "new": 0
  }
 },
 "detectors": {
  "crash": 13.7,
  "regime": "risk_on",
  "top_opportunity": [
   "ADA",
   26.1
  ]
 },
 "forward": {
  "strategies": 112,
  "decisions": 311,
  "fills": 78,
  "bars": 2,
  "last_ts": 1797822000
 },
 "news_impact": 4338,
 "counterfactual": {
  "new_base": 78,
  "computed": 585
 },
 "audit": {
  "ok": true,
  "problems": []
 },
 "resources": {
  "load1": 0.33,
  "cpus": 4,
  "ram_total_mb": 16087.03515625,
  "ram_available_mb": 15500.02734375,
  "process_rss_mb": 229.0625,
  "disk_free_gb": 59.350955963134766,
  "disk_used_pct": 3.7267788251501774,
  "issues": []
 },
 "dashboard": "/tmp/claude-0/s/743903681812/scratchpad/lab2/dashboard.html",
 "finished": "2026-12-21T04:03:29+00:00"
}
```
