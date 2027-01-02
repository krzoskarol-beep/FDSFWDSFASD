# Etap 2 — realizacja PAPER na prawdziwych księgach L2 (uruchomienie 2026-12-21 ~07:22 UTC)

Polecenie: `PYTHONPATH=. python l2_live.py l2.sqlite` (skrypt: 3 rundy pobrania ksiąg BTC/ETH/SOL z Kraken, Coinbase,
Binance; parametry instrumentów; zakup 0,01 BTC na każdej giełdzie na koncie PAPER 6000 USD; powtórzenie tego
samego klucza idempotencji; uzgodnienie salda z dziennikiem; koszt zakupu 1 i 10 jednostek z ostatniej księgi).
Żadne zlecenie nie trafiło na giełdę — odczyty publiczne, księgowanie wyłącznie w SQLite.

```
specs: {"kraken:BTC": "ok", "kraken:ETH": "ok", "kraken:SOL": "ok", "coinbase:BTC": "ok", "coinbase:ETH": "ok", "coinbase:SOL": "ok", "binance:BTC": "ok", "binance:ETH": "ok", "binance:SOL": "ok"}
round 0 {'kraken:BTC': 'ok', 'kraken:ETH': 'ok', 'kraken:SOL': 'ok', 'coinbase:BTC': 'ok', 'coinbase:ETH': 'ok', 'coinbase:SOL': 'ok', 'binance:BTC': 'ok', 'binance:ETH': 'ok', 'binance:SOL': 'ok'}
round 1 {'kraken:BTC': 'ok', 'kraken:ETH': 'ok', 'kraken:SOL': 'ok', 'coinbase:BTC': 'ok', 'coinbase:ETH': 'ok', 'coinbase:SOL': 'ok', 'binance:BTC': 'ok', 'binance:ETH': 'ok', 'binance:SOL': 'ok'}
round 2 {'kraken:BTC': 'ok', 'kraken:ETH': 'ok', 'kraken:SOL': 'ok', 'coinbase:BTC': 'ok', 'coinbase:ETH': 'ok', 'coinbase:SOL': 'ok', 'binance:BTC': 'ok', 'binance:ETH': 'ok', 'binance:SOL': 'ok'}
kraken {'status': 'filled', 'reject_reason': None, 'qty_filled': 0.01, 'vwap': 45959.6, 'mid': 45959.55, 'spread_bps': 0.021758263516188647, 'fee': 1.838384, 'levels': 1, 'quality': 'L2_REAL'}
  powtórka klucza -> duplicate: True
coinbase {'status': 'filled', 'reject_reason': None, 'qty_filled': 0.01, 'vwap': 45946.17, 'mid': 45946.165, 'spread_bps': 0.0021764602105009876, 'fee': 2.7567702, 'levels': 1, 'quality': 'L2_REAL'}
  powtórka klucza -> duplicate: True
binance {'status': 'filled', 'reject_reason': None, 'qty_filled': 0.01, 'vwap': 45992.03, 'mid': 45992.024999999994, 'spread_bps': 0.0021742899996330385, 'fee': 0.4599203, 'levels': 1, 'quality': 'L2_REAL'}
  powtórka klucza -> duplicate: True
reconcile: {'ok': True, 'problems': [], 'cash_from_journal': 4615.966925499999}
('binance', 'BTC', 3, 1797837729292, 1797837749056, 'L2_REAL')
('binance', 'ETH', 3, 1797837730145, 1797837749904, 'L2_REAL')
('binance', 'SOL', 3, 1797837731000, 1797837750745, 'L2_REAL')
('coinbase', 'BTC', 3, 1797837727693, 1797837747401, 'L2_REAL')
('coinbase', 'ETH', 3, 1797837728061, 1797837747762, 'L2_REAL')
('coinbase', 'SOL', 3, 1797837728434, 1797837748192, 'L2_REAL')
('kraken', 'BTC', 3, 1797837726000, 1797837745000, 'L2_REAL')
('kraken', 'ETH', 3, 1797837726000, 1797837746000, 'L2_REAL')
('kraken', 'SOL', 3, 1797837726000, 1797837746000, 'L2_REAL')
kraken BTC buy 1.0: vwap=45955.2315 impact=0.03bps spread=0.02bps unfilled=0.0
kraken BTC buy 10.0: vwap=45961.8192 impact=1.46bps spread=0.02bps unfilled=0.0
kraken ETH buy 1.0: vwap=1519.9000 impact=0.00bps spread=0.07bps unfilled=0.0
kraken ETH buy 10.0: vwap=1519.9368 impact=0.24bps spread=0.07bps unfilled=0.0
kraken SOL buy 1.0: vwap=59.2000 impact=0.00bps spread=1.69bps unfilled=0.0
kraken SOL buy 10.0: vwap=59.2000 impact=0.00bps spread=1.69bps unfilled=0.0
coinbase BTC buy 1.0: vwap=45954.3885 impact=0.91bps spread=0.00bps unfilled=0.0
coinbase BTC buy 10.0: vwap=45961.1580 impact=2.38bps spread=0.00bps unfilled=0.0
coinbase ETH buy 1.0: vwap=1519.7875 impact=0.38bps spread=1.18bps unfilled=0.0
coinbase ETH buy 10.0: vwap=1519.8868 impact=1.03bps spread=1.18bps unfilled=0.0
coinbase SOL buy 1.0: vwap=59.2000 impact=0.00bps spread=1.69bps unfilled=0.0
coinbase SOL buy 10.0: vwap=59.2000 impact=0.00bps spread=1.69bps unfilled=0.0
binance BTC buy 1.0: vwap=45992.0800 impact=0.00bps spread=0.00bps unfilled=0.0
binance BTC buy 10.0: vwap=45993.0825 impact=0.22bps spread=0.00bps unfilled=0.0
binance ETH buy 1.0: vwap=1521.0100 impact=0.00bps spread=0.07bps unfilled=0.0
binance ETH buy 10.0: vwap=1521.0100 impact=0.00bps spread=0.07bps unfilled=0.0
binance SOL buy 1.0: vwap=59.2600 impact=0.00bps spread=1.69bps unfilled=0.0
binance SOL buy 10.0: vwap=59.2600 impact=0.00bps spread=1.69bps unfilled=0.0
```

## Porównanie wykonań modelu z prawdziwą księgą (cykl 2026-12-21 08:05 UTC)

Zapytanie: `SELECT symbol, side, venue, COUNT(*), AVG(gap_s), AVG(model_slip_bps), AVG(l2_slip_bps), AVG(model_fee_bps), AVG(l2_fee_bps), AVG(qty*model_price) FROM l2_crosscheck GROUP BY symbol, side, venue`

```
('BNB', 'buy', 'binance', 1, 1694.0, 2.27, 1.12, 10.0, 10.0, 1196.0)
('BTC', 'sell', 'kraken', 3, 1687.0, 2.05, 0.14, 10.0, 40.0, 835.0)
('ETH', 'buy', 'kraken', 1, 1688.0, 2.07, 0.03, 10.0, 40.0, 630.0)
('ETH', 'sell', 'kraken', 3, 1688.0, 2.08, 0.03, 10.0, 40.0, 874.0)
('SOL', 'buy', 'kraken', 6, 1688.0, 2.2, 1.69, 10.0, 40.0, 1218.0)
('SOL', 'sell', 'kraken', 1, 1688.0, 2.08, 1.69, 10.0, 40.0, 200.0)
```

15 wykonań modelu (świeca 07:00 UTC) porównanych z księgami z 07:28 (różnica ok. 28 min — nie ta sama chwila).
Poślizg modelu ≈ 2,1 bps vs księga ≈ 0,9 bps (model ostrożniejszy); prowizja modelu 10 bps vs taker Kraken
40 bps — przy realizacji na Kraken/Coinbase koszt byłby 4–6 razy wyższy niż w modelu.
