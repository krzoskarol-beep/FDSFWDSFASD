"""Symulacja pozycji CHTR (12 akcji, koszt 166,67 $, kurs 178,39 $) — dwa ujęcia:
1) badanie zdarzeń: spółki z USA w pamięci, które zrobiły podobny skok (definicja zapisana przed wynikiem),
2) Monte Carlo: losowanie dziennych zmian CHTR z ostatnich 2 lat (bootstrap blokowy), dryf zdjęty do zera.
Strategie na 60 sesji: A sprzedaj teraz, B trzymaj, C trzymaj ze stopem 166,67, D sprzedaj połowę + reszta ze stopem."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from market_monitor import datastore

NOW, H = 178.39, 60
QTY = 2144.57 / NOW            # 12,02 akcji (część ułamkowa)
COST = 2000 / QTY              # 166,36 $
STOP = COST
# definicja zdarzenia (przed wynikiem): skok 2 sesji >= +15%, ostatnia sesja >= +8%, kurs <= 80% maks. 252 sesji, cena > 5
conn = datastore.connect()
syms = [r[0] for r in conn.execute("select distinct symbol from daily").fetchall()]
syms = [s for s in syms if not any(ch in s for ch in ".=^") and s != "CHTR"]
paths = []
for s in syms:
    df = datastore.load(conn, [s], adjusted=True).get(s)
    if df is None or len(df) < 400:
        continue
    o, l, c = (df[k].to_numpy(float) for k in ("open", "low", "close"))
    hi = pd.Series(c).rolling(252).max().to_numpy()
    last = -10**9
    for t in range(253, len(c) - H):
        if t - last < H:
            continue
        r2, r1 = c[t] / c[t - 2] - 1, c[t] / c[t - 1] - 1
        if r2 >= 0.15 and r1 >= 0.08 and c[t] <= 0.8 * hi[t] and c[t] > 5:
            paths.append((s, df.index[t], o[t+1:t+1+H] / c[t], l[t+1:t+1+H] / c[t], c[t+1:t+1+H] / c[t]))
            last = t
conn.close()
print(f"zdarzeń: {len(paths)} w {len({p[0] for p in paths})} spółkach, {min(p[1] for p in paths).date()}–{max(p[1] for p in paths).date()}")

def outcome(o, l, c, strat):
    """Zysk w $ względem kosztu 2000 $ (bez prowizji)."""
    if strat == "A":
        return QTY * (NOW - COST)
    stop_rel = STOP / NOW
    def run(q):
        if strat == "B":
            return q * (NOW * c[-1] - COST)
        for k in range(len(c)):
            if o[k] <= stop_rel:
                return q * (NOW * o[k] - COST)
            if l[k] <= stop_rel:
                return q * (STOP - COST)
        return q * (NOW * c[-1] - COST)
    if strat == "D":
        return QTY / 2 * (NOW - COST) + run_c(o, l, c, QTY / 2)
    return run(QTY)

def run_c(o, l, c, q):
    stop_rel = STOP / NOW
    for k in range(len(c)):
        if o[k] <= stop_rel:
            return q * (NOW * o[k] - COST)
        if l[k] <= stop_rel:
            return q * (STOP - COST)
    return q * (NOW * c[-1] - COST)

def summary(name, rows):
    r = np.array(rows)
    return f"| {name} | {np.median(r):+.0f} $ | {r.mean():+.0f} $ | {np.percentile(r,10):+.0f} $ | {np.percentile(r,90):+.0f} $ | {(r<0).mean()*100:.0f}% |"

print("\n## 1) Podobne skoki w przeszłości — co działo się dalej (kurs względem zamknięcia dnia skoku)")
for k in (1, 5, 20, 60):
    r = np.array([p[4][k-1] - 1 for p in paths])
    print(f"po {k:>2} sesjach: mediana {np.median(r)*100:+.1f}%, średnio {r.mean()*100:+.1f}%, wyżej niż dziś w {(r>0).mean()*100:.0f}% przypadków")
hit = np.mean([np.any(p[3] <= STOP / NOW) for p in paths])
print(f"spadek do ceny zakupu (166,36 $, −6,7%) w ciągu 60 sesji: {hit*100:.0f}% przypadków")
names = {"A": "A: sprzedaj wszystko teraz", "B": "B: trzymaj 60 sesji bez stopu", "C": "C: trzymaj ze stopem 166,36 $",
         "D": "D: sprzedaj połowę, reszta ze stopem"}
print("\n| Strategia (60 sesji) | Mediana | Średnio | Gorsze 10% | Lepsze 10% | Szansa straty vs 2000 $ |\n|---|---:|---:|---:|---:|---:|")
for s in "ABCD":
    print(summary(names[s], [outcome(p[2], p[3], p[4], s) for p in paths]))

# 2) Monte Carlo CHTR
conn = datastore.connect()
ch = datastore.load(conn, ["CHTR"], adjusted=True)["CHTR"]
conn.close()
ch = ch[ch.index >= ch.index[-1] - pd.Timedelta(days=730)]
ret_o = (ch["open"] / ch["close"].shift()).to_numpy()[1:]
ret_l = (ch["low"] / ch["close"].shift()).to_numpy()[1:]
ret_c = (ch["close"] / ch["close"].shift()).to_numpy()[1:]
drift = np.mean(np.log(ret_c))
adj = np.exp(-drift)
ret_o, ret_l, ret_c = ret_o * adj, ret_l * adj, ret_c * adj
vol = np.std(np.log(ret_c)) * np.sqrt(252)
rng = np.random.default_rng(42)
N, B = 20000, 5
res = {s: [] for s in "ABCD"}
hit_down = hit_up = 0
for _ in range(N):
    idx = np.concatenate([np.arange(st, st + B) for st in rng.integers(0, len(ret_c) - B, H // B)])
    cc = np.cumprod(ret_c[idx])
    prev = np.concatenate([[1.0], cc[:-1]])
    o, l = prev * ret_o[idx], prev * ret_l[idx]
    hit_down += np.any(l <= STOP / NOW)
    hit_up += np.any(cc >= 200 / NOW)
    for s in "ABCD":
        res[s].append(outcome(o, l, cc, s))
print(f"\n## 2) Monte Carlo CHTR ({N} ścieżek, zmienność roczna {vol*100:.0f}%, dryf zdjęty do zera)")
print(f"w 60 sesji: dotknięcie 166,36 $ w {hit_down/N*100:.0f}% ścieżek, zamknięcie powyżej 200 $ choć raz w {hit_up/N*100:.0f}%")
print("\n| Strategia (60 sesji) | Mediana | Średnio | Gorsze 10% | Lepsze 10% | Szansa straty vs 2000 $ |\n|---|---:|---:|---:|---:|---:|")
for s in "ABCD":
    print(summary(names[s], res[s]))
