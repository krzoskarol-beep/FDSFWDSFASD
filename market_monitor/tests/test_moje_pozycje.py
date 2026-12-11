"""Moje pozycje — testy bez sieci."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from market_monitor import moje_pozycje as mp


def _df(close, start="2025-01-01", spread=1.0):
    idx = pd.bdate_range(start, periods=len(close))
    c = np.asarray(close, float)
    return pd.DataFrame({"open": c, "high": c + spread, "low": c - spread, "close": c, "volume": 1e6}, index=idx)


def test_add_averages_and_remove(tmp_path):
    d = mp.load(tmp_path / "x.yaml")
    mp.add(d, "sndk", 10, 100.0)
    mp.add(d, "SNDK", 30, 60.0)
    assert d["pozycje"] == [{"symbol": "SNDK", "akcje": 40, "cena_sr": 70.0}]
    mp.save(d, tmp_path / "x.yaml")
    d2 = mp.load(tmp_path / "x.yaml")
    assert d2["pozycje"][0]["cena_sr"] == 70.0
    assert "nie składa zleceń" in (tmp_path / "x.yaml").read_text(encoding="utf-8")
    assert mp.remove(d2, "sndk") and d2["pozycje"] == []
    with pytest.raises(ValueError):
        mp.add(d2, "X", 0, 10)


def test_analyze_loss_trend_stop_and_earnings():
    close = np.r_[np.linspace(100, 200, 200), np.linspace(200, 120, 60)]     # szczyt i spadek
    df = _df(close)
    a = mp.analyze({"symbol": "ABC", "akcje": 50, "cena_sr": 180.0}, df,
                   earnings={date(2026, 1, 10): "AMC", date(2025, 1, 2): "BMO"}, today=date(2026, 1, 1))
    assert a.cena == pytest.approx(120.0)
    assert a.wynik == pytest.approx(50 * (120 - 180))
    assert a.wynik_pct == pytest.approx(120 / 180 - 1)
    assert a.do_zera_pct == pytest.approx(180 / 120 - 1)
    assert a.nad_sma200 is False
    # chandelier: maks. z 22 sesji − 3 × ATR22, liczone tylko z przeszłych świec
    exp = df["high"].iloc[-22:].max() - 3 * mp.atr(df, 22).iloc[-1]
    assert a.stop == pytest.approx(exp)
    assert a.wynik_na_stopie == pytest.approx(50 * a.stop - 50 * 180)
    assert a.wyniki_dnia == "2026-01-10" and a.wyniki_za_dni == 9
    txt = " ".join(a.ostrzezenia)
    assert "strata" in txt and "SMA200" in txt and "wyniki za 9 dni" in txt


def test_weights_concentration_and_render():
    rows = [mp.analyze({"symbol": "A", "akcje": 10, "cena_sr": 10.0}, _df(np.full(260, 10.0))),
            mp.analyze({"symbol": "B", "akcje": 1, "cena_sr": 10.0}, _df(np.full(260, 10.0)))]
    mp.weigh(rows, None)
    assert rows[0].waga == pytest.approx(10 / 11)
    assert any("koncentracja" in w for w in rows[0].ostrzezenia)
    rows2 = [mp.analyze({"symbol": "A", "akcje": 10, "cena_sr": 10.0}, _df(np.full(260, 10.0)))]
    mp.weigh(rows2, 1000.0)
    assert rows2[0].waga == pytest.approx(0.1) and not any("koncentracja" in w for w in rows2[0].ostrzezenia)
    text = mp.render(rows, 110.0, None)
    assert "nie składa zleceń" in text and "| A |" in text and "Ostrzeżenia" in text


def test_missing_prices_and_empty_report():
    a = mp.analyze({"symbol": "ZZZ", "akcje": 1, "cena_sr": 5.0}, None)
    assert a.cena is None and "brak notowań" in a.ostrzezenia[0]
    assert "Brak pozycji" in mp.render([], 0.0, None)


def test_positions_file_is_ignored_by_git():
    gi = (mp.ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "paper-trading/moje-pozycje.yaml" in gi and "paper-trading/moje-pozycje.md" in gi
