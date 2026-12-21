# Etap 3 — ochrona kapitału na prawdziwych danych (2026-12-21)

Dane: 17 523 świece 1h × 10 kryptowalut (Binance, 2024-12-21 → 2026-12-21), baza laboratorium.
Skrypt: `quant_lab/audit/scripts/stage3_evidence.py` (backtest 12 portfeli głównych od świecy 300, bez ochrony A–H;
"bez_etapu3" = te same strategie z wyłączonymi mechanizmami etapu 3; następnie A–H dla M01).
To jeden okres historyczny (rynek spadkowy, benchmark −56%) — nie dowód przyszłej rentowności.

## Wersja 1: trailing 3 × ATR(14) ze świec 1h

```
dane: 17523 świec 1h, ['BTC', 'ETH', 'SOL', 'BNB', 'XRP', 'ADA', 'DOGE', 'AVAX', 'LINK', 'LTC'] od 1734753600 do 1797832800
{"id": "M01", "family": "hybrid", "bez_etapu3": {"net_return": -0.3507, "max_drawdown": 0.386, "sortino": -1.6422, "profit_factor": 0.481, "fills": 231, "halted": true}, "etap3": {"net_return": -0.3271, "max_drawdown": 0.3535, "sortino": -2.0906, "profit_factor": 0.5634, "fills": 588, "halted": true}}
{"id": "M02", "family": "dynport", "bez_etapu3": {"net_return": -0.3405, "max_drawdown": 0.3793, "sortino": -1.4398, "profit_factor": 0.2827, "fills": 356, "halted": true}, "etap3": {"net_return": -0.317, "max_drawdown": 0.3607, "sortino": -2.4215, "profit_factor": 0.3813, "fills": 937, "halted": true}}
{"id": "M03", "family": "dynport", "bez_etapu3": {"net_return": -0.3349, "max_drawdown": 0.3708, "sortino": -1.5551, "profit_factor": 0.2635, "fills": 368, "halted": true}, "etap3": {"net_return": -0.3145, "max_drawdown": 0.3516, "sortino": -3.0212, "profit_factor": 0.3318, "fills": 979, "halted": true}}
{"id": "M04", "family": "dynport", "bez_etapu3": {"net_return": -0.3332, "max_drawdown": 0.369, "sortino": -1.5384, "profit_factor": 0.2649, "fills": 370, "halted": true}, "etap3": {"net_return": -0.3187, "max_drawdown": 0.3552, "sortino": -2.9103, "profit_factor": 0.3593, "fills": 1041, "halted": true}}
{"id": "M05", "family": "dynport", "bez_etapu3": {"net_return": -0.3298, "max_drawdown": 0.3616, "sortino": -0.9271, "profit_factor": 0.6857, "fills": 363, "halted": true}, "etap3": {"net_return": -0.3342, "max_drawdown": 0.3509, "sortino": -2.8617, "profit_factor": 0.5129, "fills": 802, "halted": true}}
{"id": "M06", "family": "dynport", "bez_etapu3": {"net_return": -0.3213, "max_drawdown": 0.3589, "sortino": -1.7987, "profit_factor": 0.2435, "fills": 261, "halted": true}, "etap3": {"net_return": -0.3241, "max_drawdown": 0.3513, "sortino": -2.7342, "profit_factor": 0.5095, "fills": 1396, "halted": true}}
{"id": "M07", "family": "dynport", "bez_etapu3": {"net_return": -0.3395, "max_drawdown": 0.3773, "sortino": -1.5302, "profit_factor": 0.2546, "fills": 196, "halted": true}, "etap3": {"net_return": -0.3165, "max_drawdown": 0.3557, "sortino": -2.3537, "profit_factor": 0.4344, "fills": 572, "halted": true}}
{"id": "M08", "family": "dynport", "bez_etapu3": {"net_return": -0.3106, "max_drawdown": 0.3712, "sortino": -1.9712, "profit_factor": 0.346, "fills": 172, "halted": true}, "etap3": {"net_return": -0.309, "max_drawdown": 0.351, "sortino": -2.3726, "profit_factor": 0.498, "fills": 702, "halted": true}}
{"id": "M09", "family": "trend", "bez_etapu3": {"net_return": -0.2826, "max_drawdown": 0.3591, "sortino": -1.4419, "profit_factor": 0.4576, "fills": 345, "halted": true}, "etap3": {"net_return": -0.3038, "max_drawdown": 0.3552, "sortino": -2.1445, "profit_factor": 0.5055, "fills": 842, "halted": true}}
{"id": "M10", "family": "opportunity", "bez_etapu3": {"net_return": -0.0077, "max_drawdown": 0.0426, "sortino": -0.2834, "profit_factor": 0.7004, "fills": 10, "halted": false}, "etap3": {"net_return": 0.008, "max_drawdown": 0.0236, "sortino": 0.4231, "profit_factor": 1.3532, "fills": 14, "halted": false}}
{"id": "M11", "family": "macro_regime", "bez_etapu3": {"net_return": -0.1745, "max_drawdown": 0.3161, "sortino": -0.4032, "profit_factor": 0.8183, "fills": 505, "halted": false}, "etap3": {"net_return": -0.3237, "max_drawdown": 0.3508, "sortino": -1.8524, "profit_factor": 0.7669, "fills": 1549, "halted": true}}
{"id": "M12", "family": "buyhold", "bez_etapu3": {"net_return": -0.5603, "max_drawdown": 0.6825, "sortino": -0.7641, "fills": 3, "halted": true}, "etap3": {"net_return": -0.4995, "max_drawdown": 0.605, "sortino": -0.7601, "profit_factor": 0.0, "fills": 4, "halted": true}}
czas 46 s
A–H dla M01 hybrid
none 0562629605a4f7f5 net -0.3271 dd 0.3535 wyjścia 0 wykonania 588
A 0562629605a4f7f5 net -0.3373 dd 0.3633 wyjścia 1 wykonania 590
B 0562629605a4f7f5 net -0.3373 dd 0.3633 wyjścia 1 wykonania 590
C 0562629605a4f7f5 net -0.3303 dd 0.3611 wyjścia 1 wykonania 589
D 0562629605a4f7f5 net -0.3303 dd 0.3611 wyjścia 1 wykonania 589
E 0562629605a4f7f5 net -0.3318 dd 0.3611 wyjścia 1 wykonania 593
F 0562629605a4f7f5 net -0.3373 dd 0.3633 wyjścia 1 wykonania 590
G 0562629605a4f7f5 net -0.3303 dd 0.3611 wyjścia 1 wykonania 589
H 0562629605a4f7f5 net -0.3278 dd 0.3611 wyjścia 1 wykonania 593
czas 60 s
```

## Diagnoza (ablacja mechanizmów, M02 i M11; `stage3_ablation.py`, wersja 1)

Wniosek: dodatkowe wykonania to cykl trailing stop → ponowne wejście; bez trailingu ATR liczba wykonań wraca
do poziomu sprzed etapu 3.

```
M02 all                net -0.317 fills 937 {'rebalance': 463, 'trailing_stop': 444, 'target_exit': 17, 'take_profit': 13} {'daily_loss': 2, 'defensive_on': 10, 'flash_crash': 50, 'defensive_off': 10, 'weekly_loss': 1}
M02 bez take_profit    net -0.321 fills 924 {'rebalance': 463, 'trailing_stop': 444, 'target_exit': 17} {'daily_loss': 2, 'defensive_on': 10, 'flash_crash': 50, 'defensive_off': 10, 'weekly_loss': 1}
M02 bez breakeven_at   net -0.314 fills 934 {'rebalance': 462, 'trailing_stop': 443, 'target_exit': 17, 'take_profit': 12} {'daily_loss': 2, 'defensive_on': 10, 'flash_crash': 50, 'defensive_off': 10, 'weekly_loss': 1}
M02 bez trail_atr_k    net -0.325 fills 398 {'rebalance': 198, 'trailing_stop': 175, 'take_profit': 16, 'target_exit': 9} {'daily_loss': 3, 'defensive_on': 11, 'flash_crash': 50, 'defensive_off': 11, 'weekly_loss': 1}
M02 bez defensive_auto net -0.321 fills 777 {'rebalance': 383, 'trailing_stop': 377, 'take_profit': 11, 'target_exit': 6} {'daily_loss': 4, 'flash_crash': 51, 'weekly_loss': 1}
M02 bez daily_loss     net -0.311 fills 914 {'rebalance': 453, 'trailing_stop': 432, 'target_exit': 16, 'take_profit': 13} {'flash_crash': 50, 'defensive_on': 8, 'defensive_off': 8}
M02 bez close_cooldown net -0.318 fills 1039 {'rebalance': 528, 'trailing_stop': 487, 'take_profit': 14, 'target_exit': 10} {'flash_crash': 51, 'defensive_on': 13, 'defensive_off': 13, 'daily_loss': 3, 'weekly_loss': 1}
M02 bez flash_drop     net -0.317 fills 937 {'rebalance': 463, 'trailing_stop': 444, 'target_exit': 17, 'take_profit': 13} {'daily_loss': 2, 'defensive_on': 8, 'defensive_off': 8, 'weekly_loss': 1}
M11 all                net -0.324 fills 1549 {'rebalance': 784, 'trailing_stop': 736, 'target_exit': 18, 'take_profit': 11} {'flash_crash': 50, 'defensive_on': 8, 'defensive_off': 8}
M11 bez take_profit    net -0.315 fills 1568 {'rebalance': 800, 'trailing_stop': 750, 'target_exit': 18} {'flash_crash': 50, 'defensive_on': 8, 'defensive_off': 8}
M11 bez breakeven_at   net -0.324 fills 1549 {'rebalance': 784, 'trailing_stop': 736, 'target_exit': 18, 'take_profit': 11} {'flash_crash': 50, 'defensive_on': 8, 'defensive_off': 8}
M11 bez trail_atr_k    net -0.182 fills 491 {'rebalance': 278, 'trailing_stop': 142, 'take_profit': 42, 'target_exit': 29} {'flash_crash': 50, 'defensive_on': 8, 'defensive_off': 8}
M11 bez defensive_auto net -0.324 fills 1516 {'rebalance': 766, 'trailing_stop': 721, 'target_exit': 18, 'take_profit': 11} {'flash_crash': 50}
M11 bez daily_loss     net -0.324 fills 1549 {'rebalance': 784, 'trailing_stop': 736, 'target_exit': 18, 'take_profit': 11} {'flash_crash': 50, 'defensive_on': 8, 'defensive_off': 8}
M11 bez close_cooldown net -0.338 fills 512 {'rebalance': 263, 'trailing_stop': 243, 'target_exit': 6} {'flash_crash': 50, 'defensive_on': 10, 'defensive_off': 10, 'daily_loss': 1, 'weekly_loss': 1}
M11 bez flash_drop     net -0.324 fills 1518 {'rebalance': 768, 'trailing_stop': 721, 'target_exit': 18, 'take_profit': 11} {'defensive_on': 6, 'defensive_off': 6}
```

## Wersja 2 (obowiązująca): trailing 3 × dzienny ATR (ATR 1h × √24), benchmark M12 bez ochrony

```
dane: 17523 świec 1h, ['BTC', 'ETH', 'SOL', 'BNB', 'XRP', 'ADA', 'DOGE', 'AVAX', 'LINK', 'LTC'] od 1734753600 do 1797832800
{"id": "M01", "family": "hybrid", "bez_etapu3": {"net_return": -0.3506, "max_drawdown": 0.3858, "sortino": -1.6414, "profit_factor": 0.4814, "fills": 233, "halted": true}, "etap3": {"net_return": -0.3066, "max_drawdown": 0.3509, "sortino": -1.9441, "profit_factor": 0.4878, "fills": 368, "halted": true}}
{"id": "M02", "family": "dynport", "bez_etapu3": {"net_return": -0.3414, "max_drawdown": 0.3801, "sortino": -1.4459, "profit_factor": 0.2807, "fills": 354, "halted": true}, "etap3": {"net_return": -0.3205, "max_drawdown": 0.3605, "sortino": -2.1783, "profit_factor": 0.2043, "fills": 411, "halted": true}}
{"id": "M03", "family": "dynport", "bez_etapu3": {"net_return": -0.336, "max_drawdown": 0.3719, "sortino": -1.5628, "profit_factor": 0.2609, "fills": 366, "halted": true}, "etap3": {"net_return": -0.3259, "max_drawdown": 0.3647, "sortino": -2.5454, "profit_factor": 0.1817, "fills": 403, "halted": true}}
{"id": "M04", "family": "dynport", "bez_etapu3": {"net_return": -0.3344, "max_drawdown": 0.3701, "sortino": -1.5464, "profit_factor": 0.2623, "fills": 370, "halted": true}, "etap3": {"net_return": -0.3242, "max_drawdown": 0.3603, "sortino": -2.4147, "profit_factor": 0.2068, "fills": 431, "halted": true}}
{"id": "M05", "family": "dynport", "bez_etapu3": {"net_return": -0.3298, "max_drawdown": 0.3616, "sortino": -0.9271, "profit_factor": 0.6857, "fills": 363, "halted": true}, "etap3": {"net_return": -0.2411, "max_drawdown": 0.289, "sortino": -0.8632, "profit_factor": 0.7651, "fills": 569, "halted": false}}
{"id": "M06", "family": "dynport", "bez_etapu3": {"net_return": -0.3213, "max_drawdown": 0.3589, "sortino": -1.7987, "profit_factor": 0.2435, "fills": 261, "halted": true}, "etap3": {"net_return": -0.3291, "max_drawdown": 0.3561, "sortino": -1.6623, "profit_factor": 0.5683, "fills": 879, "halted": true}}
{"id": "M07", "family": "dynport", "bez_etapu3": {"net_return": -0.3401, "max_drawdown": 0.3779, "sortino": -1.5357, "profit_factor": 0.2539, "fills": 199, "halted": true}, "etap3": {"net_return": -0.306, "max_drawdown": 0.3541, "sortino": -2.0581, "profit_factor": 0.297, "fills": 226, "halted": true}}
{"id": "M08", "family": "dynport", "bez_etapu3": {"net_return": -0.3106, "max_drawdown": 0.3712, "sortino": -1.9712, "profit_factor": 0.346, "fills": 172, "halted": true}, "etap3": {"net_return": -0.2918, "max_drawdown": 0.3537, "sortino": -1.3612, "profit_factor": 0.6184, "fills": 582, "halted": true}}
{"id": "M09", "family": "trend", "bez_etapu3": {"net_return": -0.2788, "max_drawdown": 0.3585, "sortino": -1.4207, "profit_factor": 0.467, "fills": 340, "halted": true}, "etap3": {"net_return": -0.2346, "max_drawdown": 0.3516, "sortino": -1.3753, "profit_factor": 0.5618, "fills": 447, "halted": true}}
{"id": "M10", "family": "opportunity", "bez_etapu3": {"net_return": -0.0077, "max_drawdown": 0.0426, "sortino": -0.2834, "profit_factor": 0.7004, "fills": 10, "halted": false}, "etap3": {"net_return": 0.0004, "max_drawdown": 0.0285, "sortino": 0.0305, "profit_factor": 1.0158, "fills": 10, "halted": false}}
{"id": "M11", "family": "macro_regime", "bez_etapu3": {"net_return": -0.1745, "max_drawdown": 0.3161, "sortino": -0.4032, "profit_factor": 0.8183, "fills": 505, "halted": false}, "etap3": {"net_return": -0.1117, "max_drawdown": 0.2458, "sortino": -0.2627, "profit_factor": 0.8897, "fills": 669, "halted": false}}
{"id": "M12", "family": "buyhold", "bez_etapu3": {"net_return": -0.5603, "max_drawdown": 0.6825, "sortino": -0.7641, "fills": 3, "halted": true}, "etap3": {"net_return": -0.5603, "max_drawdown": 0.6825, "sortino": -0.7641, "fills": 3, "halted": true}}
czas 41 s
A–H dla M01 hybrid
none 0562629605a4f7f5 net -0.3066 dd 0.3509 wyjścia 0 wykonania 368
A 0562629605a4f7f5 net -0.3141 dd 0.3579 wyjścia 1 wykonania 363
B 0562629605a4f7f5 net -0.3135 dd 0.3546 wyjścia 1 wykonania 387
C 0562629605a4f7f5 net -0.3084 dd 0.3534 wyjścia 1 wykonania 388
D 0562629605a4f7f5 net -0.3084 dd 0.3534 wyjścia 1 wykonania 388
E 0562629605a4f7f5 net -0.3114 dd 0.3544 wyjścia 1 wykonania 388
F 0562629605a4f7f5 net -0.3157 dd 0.3594 wyjścia 1 wykonania 365
G 0562629605a4f7f5 net -0.3135 dd 0.3546 wyjścia 1 wykonania 387
H 0562629605a4f7f5 net -0.3073 dd 0.3544 wyjścia 1 wykonania 388
czas 54 s
```


## Przeliczenie po poprawce B11 (wynik niezależny od procesu), 2026-12-21

```
dane: 17524 świec 1h, ['BTC', 'ETH', 'SOL', 'BNB', 'XRP', 'ADA', 'DOGE', 'AVAX', 'LINK', 'LTC'] od 1734753600 do 1797836400
{"id": "M01", "family": "hybrid", "bez_etapu3": {"net_return": -0.3507, "max_drawdown": 0.3859, "sortino": -1.6423, "profit_factor": 0.4808, "fills": 231, "halted": true}, "etap3": {"net_return": -0.3068, "max_drawdown": 0.351, "sortino": -1.9449, "profit_factor": 0.4876, "fills": 368, "halted": true}}
{"id": "M02", "family": "dynport", "bez_etapu3": {"net_return": -0.3408, "max_drawdown": 0.3796, "sortino": -1.4419, "profit_factor": 0.2818, "fills": 351, "halted": true}, "etap3": {"net_return": -0.3205, "max_drawdown": 0.3605, "sortino": -2.1782, "profit_factor": 0.2043, "fills": 411, "halted": true}}
{"id": "M03", "family": "dynport", "bez_etapu3": {"net_return": -0.3353, "max_drawdown": 0.3713, "sortino": -1.5575, "profit_factor": 0.2625, "fills": 364, "halted": true}, "etap3": {"net_return": -0.3259, "max_drawdown": 0.3647, "sortino": -2.5453, "profit_factor": 0.1817, "fills": 403, "halted": true}}
{"id": "M04", "family": "dynport", "bez_etapu3": {"net_return": -0.3337, "max_drawdown": 0.3694, "sortino": -1.5408, "profit_factor": 0.264, "fills": 368, "halted": true}, "etap3": {"net_return": -0.3242, "max_drawdown": 0.3604, "sortino": -2.4146, "profit_factor": 0.2068, "fills": 431, "halted": true}}
{"id": "M05", "family": "dynport", "bez_etapu3": {"net_return": -0.3298, "max_drawdown": 0.3616, "sortino": -0.9271, "profit_factor": 0.6857, "fills": 363, "halted": true}, "etap3": {"net_return": -0.2405, "max_drawdown": 0.289, "sortino": -0.8601, "profit_factor": 0.7651, "fills": 569, "halted": false}}
{"id": "M06", "family": "dynport", "bez_etapu3": {"net_return": -0.3213, "max_drawdown": 0.3589, "sortino": -1.7986, "profit_factor": 0.2435, "fills": 261, "halted": true}, "etap3": {"net_return": -0.3291, "max_drawdown": 0.3561, "sortino": -1.6622, "profit_factor": 0.5683, "fills": 879, "halted": true}}
{"id": "M07", "family": "dynport", "bez_etapu3": {"net_return": -0.3401, "max_drawdown": 0.3779, "sortino": -1.5335, "profit_factor": 0.2553, "fills": 195, "halted": true}, "etap3": {"net_return": -0.306, "max_drawdown": 0.3541, "sortino": -2.058, "profit_factor": 0.297, "fills": 226, "halted": true}}
{"id": "M08", "family": "dynport", "bez_etapu3": {"net_return": -0.3106, "max_drawdown": 0.3712, "sortino": -1.9711, "profit_factor": 0.346, "fills": 172, "halted": true}, "etap3": {"net_return": -0.2918, "max_drawdown": 0.3537, "sortino": -1.3611, "profit_factor": 0.6184, "fills": 582, "halted": true}}
{"id": "M09", "family": "trend", "bez_etapu3": {"net_return": -0.2821, "max_drawdown": 0.3608, "sortino": -1.4396, "profit_factor": 0.4608, "fills": 333, "halted": true}, "etap3": {"net_return": -0.2658, "max_drawdown": 0.3525, "sortino": -1.6869, "profit_factor": 0.4812, "fills": 400, "halted": true}}
{"id": "M10", "family": "opportunity", "bez_etapu3": {"net_return": -0.0077, "max_drawdown": 0.0426, "sortino": -0.2834, "profit_factor": 0.7004, "fills": 10, "halted": false}, "etap3": {"net_return": 0.0004, "max_drawdown": 0.0285, "sortino": 0.0305, "profit_factor": 1.0158, "fills": 10, "halted": false}}
{"id": "M11", "family": "macro_regime", "bez_etapu3": {"net_return": -0.1732, "max_drawdown": 0.3161, "sortino": -0.3985, "profit_factor": 0.8183, "fills": 505, "halted": false}, "etap3": {"net_return": -0.1105, "max_drawdown": 0.2458, "sortino": -0.258, "profit_factor": 0.8897, "fills": 669, "halted": false}}
{"id": "M12", "family": "buyhold", "bez_etapu3": {"net_return": -0.5594, "max_drawdown": 0.6825, "sortino": -0.7615, "fills": 3, "halted": true}, "etap3": {"net_return": -0.5594, "max_drawdown": 0.6825, "sortino": -0.7615, "fills": 3, "halted": true}}
czas 47 s
A–H dla M01 hybrid
none 852c13b9a2c98497 net -0.3068 dd 0.351 wyjścia 0 wykonania 368
A 852c13b9a2c98497 net -0.3143 dd 0.358 wyjścia 1 wykonania 363
B 852c13b9a2c98497 net -0.3057 dd 0.35 wyjścia 1 wykonania 364
C 852c13b9a2c98497 net -0.3085 dd 0.3535 wyjścia 1 wykonania 388
D 852c13b9a2c98497 net -0.3085 dd 0.3535 wyjścia 1 wykonania 388
E 852c13b9a2c98497 net -0.3115 dd 0.3545 wyjścia 1 wykonania 388
F 852c13b9a2c98497 net -0.3158 dd 0.3595 wyjścia 1 wykonania 365
G 852c13b9a2c98497 net -0.3057 dd 0.35 wyjścia 1 wykonania 364
H 852c13b9a2c98497 net -0.3074 dd 0.3546 wyjścia 1 wykonania 388
czas 62 s
```
