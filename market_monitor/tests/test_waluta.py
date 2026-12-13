"""Testy bez sieci: przeliczenie wyników z PLN na USD."""
import json

import pandas as pd

from market_monitor import waluta as w


def test_przeliczenie_odwraca_kurs():
    fx = pd.Series([4.0, 4.4], index=pd.to_datetime(["2020-01-01", "2021-01-01"]))
    fxc = w.fx_cagr(fx, "2020-01-01")
    assert abs(fxc - 0.10) < 0.001                          # dolar +10% w rok (366 dni → ~10%)
    assert abs(w.pln_to_usd_cagr(21.0, 0.10) - 10.0) < 1e-9  # 1,21 / 1,10 = 1,10


def test_rejestr_parsuje_cagr(tmp_path):
    p = tmp_path / "r.json"
    p.write_text(json.dumps([{"id": "a", "wynik": "odrzucona: PF 1,09, DD 41,3%, CAGR 2,8% vs SPY 15,8% (PLN)"},
                             {"id": "b", "wynik": "odrzucona: CAGR -1.9% vs SPY 15.8% (PLN)"},
                             {"id": "c", "wynik": "odrzucone wszystkie 8"}]), encoding="utf-8")
    assert w.registry_cagrs(p) == [("a", 2.8, 15.8), ("b", -1.9, 15.8)]
