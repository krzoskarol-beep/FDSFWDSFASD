"""AUDIT V2 pkt 18: kalibracja prawdopodobieństw ML poza próbą na prawdziwych danych.

Użycie: PYTHONPATH=. python quant_lab/audit/scripts/v2_calibration.py <kopia lab.sqlite> [model ...]
Prognozy: ml.walk_forward (poza próbą, purge w czasie). Etykieta: zwrot 24 h > koszt w obie strony.
Prognoza naiwna: częstość etykiety 1 wśród etykiet zamkniętych przed chwilą prognozy (bez przyszłości).
"""
import json
import sys
import time

import numpy as np
import pandas as pd

from quant_lab import calibration as cal, db, lab, ml
from quant_lab.timegrid import forward_returns

H, COST = 24, 0.0024
conn = db.connect(sys.argv[1])
ctx = lab.load_context(conn, with_news=False)
fwd = forward_returns(ctx.close, H)
y = (fwd > COST).astype(float).where(fwd.notna())
# częstość bazowa znana w t: etykiety z chwil ≤ t − H (zamknięte), wszystkie instrumenty razem
known = y.shift(H)
base = (known.sum(axis=1).cumsum() / known.notna().sum(axis=1).cumsum()).to_numpy()
for kind in sys.argv[2:] or ["logistic", "lightgbm"]:
    t0 = time.time()
    # V2-M6: model uczony na tym samym zdarzeniu, które oceniamy (zwrot > koszt), nie na progu 40 bps
    wf = ml.walk_forward(ctx.close, ctx.volume, ctx.taker_buy, kind=kind, horizon=H, threshold=COST)
    P = wf.proba.reindex(index=y.index, columns=y.columns)
    m = P.notna() & y.notna()
    p, yy = P.to_numpy()[m.to_numpy()], y.to_numpy()[m.to_numpy()]
    b = np.broadcast_to(base[:, None], P.shape)[m.to_numpy()]
    r = cal.report(p, yy, base_rate=b)
    ts = np.broadcast_to(P.index.to_numpy()[:, None], P.shape)[m.to_numpy()]
    r["od"], r["do"] = str(pd.to_datetime(ts.min(), unit="s")), str(pd.to_datetime(ts.max(), unit="s"))
    # pewność a trafność: decyzje z p > 0,6 (model „pewny”) — jaki odsetek zarobił ponad koszt
    hi = p > 0.6
    r["confident_n"], r["confident_hit"] = int(hi.sum()), round(float(yy[hi].mean()), 4) if hi.any() else None
    r["czas_s"] = round(time.time() - t0, 1)
    print(json.dumps({"model": kind, **r}, ensure_ascii=False, default=float), flush=True)
