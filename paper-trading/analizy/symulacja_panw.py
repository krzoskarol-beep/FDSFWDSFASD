"""PANW 8.12.2026 (471,11 $): (1) co działo się dalej ze spółkami w podobnej sytuacji (+40% w 21 sesji, nowy szczyt
roku, kurs ≥ 2× dołka roku) — definicja przed wynikiem; (2) odwrócony DCF: jaki wzrost wolnej gotówki wycenia kurs."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from market_monitor import datastore

HS = (20, 60, 250)
conn = datastore.connect()
syms = [r[0] for r in conn.execute("select distinct symbol from daily").fetchall()]
syms = [s for s in syms if not any(ch in s for ch in ".=^") and s != "PANW"]
fw = {h: [] for h in HS}
dd = []
for s in syms:
    df = datastore.load(conn, [s], adjusted=True).get(s)
    if df is None or len(df) < 520:
        continue
    c = df["close"].to_numpy(float)
    hi = pd.Series(c).rolling(252).max().to_numpy()
    lo = pd.Series(c).rolling(252).min().to_numpy()
    last = -10**9
    for t in range(253, len(c) - 250):
        if t - last < 60:
            continue
        if c[t] / c[t - 21] - 1 >= 0.40 and c[t] >= hi[t] * 0.98 and c[t] >= 2 * lo[t] and c[t] > 5:
            for h in HS:
                fw[h].append(c[t + h] / c[t])
            dd.append(c[t + 1:t + 251].min() / c[t] - 1)
            last = t
conn.close()
print(f"zdarzeń: {len(fw[20])}")
for h in HS:
    a = np.array(fw[h])
    print(f"po {h} sesjach: wyżej {(a > 1).mean()*100:.0f}%, mediana {(np.median(a)-1)*100:+.1f}%, "
          f"10–90%: {(np.percentile(a,10)-1)*100:+.0f}% … {(np.percentile(a,90)-1)*100:+.0f}%")
dd = np.array(dd)
print(f"największy spadek w ciągu roku: mediana {np.median(dd)*100:.0f}%, spadek ≥30% w {(dd <= -0.30).mean()*100:.0f}% przypadków")

# odwrócony DCF (mld $): FCF TTM 4,48 minus SBC ~2,0 = 2,5 „prawdziwej” gotówki; dług ≈ gotówka
MCAP, FCF0, R, G_T, N = 386.8, 2.5, 0.09, 0.03, 10
def val(g):
    f, pv = FCF0, 0.0
    for y in range(1, N + 1):
        f *= 1 + g; pv += f / (1 + R) ** y
    return pv + f * (1 + G_T) / (R - G_T) / (1 + R) ** N
lo_, hi_ = 0.0, 1.0
for _ in range(60):
    m = (lo_ + hi_) / 2
    lo_, hi_ = (m, hi_) if val(m) < MCAP else (lo_, m)
print(f"odwrócony DCF: kurs wymaga wzrostu wolnej gotówki (po SBC) o {lo_*100:.0f}% rocznie przez 10 lat "
      f"(stopa 9%, potem 3%); FCF po 10 latach {FCF0*(1+lo_)**10:.0f} mld $")
for g in (0.15, 0.20, 0.25):
    print(f"  przy {g*100:.0f}% rocznie: wartość {val(g)/MCAP*471.11:.0f} $ na akcję")
