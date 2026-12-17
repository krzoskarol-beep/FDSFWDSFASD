"""Testy bez sieci: portfele treningowe (papier) — wykonanie na otwarciu po decyzji, stop, wyjście czasowe."""
import numpy as np
import pandas as pd

from market_monitor import trening as t

CFG = {"wersja": 1, "start": "2026-12-11", "kapital": 10000.0, "pozycji_max": 10, "nowych_dziennie": 1,
       "trzymanie_sesji": 3, "stop_pct": 0.15, "koszty": {"prowizja_pct": 0.0, "poslizg_usd": 0.0},
       "benchmark": "SPY", "ksiegi": {"a": "test", "b": "test"}}


def frame(days, opens, lows=None, closes=None):
    opens = np.asarray(opens, float)
    return pd.DataFrame({"open": opens, "high": opens * 1.01, "low": opens * 0.99 if lows is None else lows,
                         "close": opens if closes is None else closes}, index=days)


def test_decyzja_jedna_dziennie_bez_duplikatow():
    st = t.new_state(CFG)
    now = pd.Timestamp("2026-12-11T13:37:00Z")
    made = t.decide(st, CFG, {"a": ["X", "Y"], "b": []}, now)
    assert made == [("a", "X")]
    # następnego dnia X jest już pozycją (zlecenie wykonane) — X pomijana, następna z listy
    st["ksiegi"]["a"]["pozycje"] = [{"symbol": st["ksiegi"]["a"]["zlecenia"].pop()["symbol"]}]
    made2 = t.decide(st, CFG, {"a": ["X", "Y"]}, now + pd.Timedelta(days=1))
    assert made2 == [("a", "Y")]


def test_wykonanie_na_otwarciu_sesji_po_decyzji_nie_wczesniej():
    days = pd.bdate_range("2026-12-10", periods=6)        # 10.12 … 17.12
    px = {"X": frame(days, [100, 110, 120, 130, 140, 150])}
    st = t.new_state(CFG)
    # 13:37 UTC = 8:37 NY w piątek 11.12 → otwarcie 11.12 (110)
    st["ksiegi"]["a"]["zlecenia"] = [{"symbol": "X", "decyzja": "2026-12-11T13:37:00+00:00"}]
    # 15:00 UTC = 10:00 NY (po otwarciu) → dopiero otwarcie 14.12 (120)
    st["ksiegi"]["b"]["zlecenia"] = [{"symbol": "X", "decyzja": "2026-12-11T15:00:00+00:00"}]
    t.settle(st, dict(CFG, trzymanie_sesji=20), px, None)
    pa, pb = st["ksiegi"]["a"]["pozycje"][0], st["ksiegi"]["b"]["pozycje"][0]
    assert (pa["wejscie"], pa["cena_wejscia"]) == ("2026-12-11", 110.0)
    assert (pb["wejscie"], pb["cena_wejscia"]) == ("2026-12-14", 120.0)


def test_zlecenie_czeka_gdy_sesja_sie_nie_odbyla():
    days = pd.bdate_range("2026-12-10", periods=2)        # dane tylko do 11.12
    st = t.new_state(CFG)
    st["ksiegi"]["a"]["zlecenia"] = [{"symbol": "X", "decyzja": "2026-12-11T20:00:00+00:00"}]
    t.settle(st, CFG, {"X": frame(days, [100, 100])}, None)
    assert st["ksiegi"]["a"]["pozycje"] == [] and len(st["ksiegi"]["a"]["zlecenia"]) == 1


def test_stop_od_minimum_dnia_wejscia_i_wyjscie_czasowe():
    days = pd.bdate_range("2026-12-11", periods=6)
    lows = np.array([80.0, 99, 99, 99, 99, 99])              # dzień wejścia: minimum pod stopem 85
    st = t.new_state(CFG)
    st["ksiegi"]["a"]["zlecenia"] = [{"symbol": "S", "decyzja": "2026-12-11T13:00:00+00:00"}]
    st["ksiegi"]["b"]["zlecenia"] = [{"symbol": "T", "decyzja": "2026-12-11T13:00:00+00:00"}]
    px = {"S": frame(days, [100] * 6, lows=lows),
          "T": frame(days, [100] * 6, closes=np.array([100, 101, 105.0, 107, 108, 109]))}
    t.settle(st, CFG, px, None)
    cs, ct = st["ksiegi"]["a"]["zamkniete"][0], st["ksiegi"]["b"]["zamkniete"][0]
    assert cs["wyjscie"] == "2026-12-11" and cs["cena_wyjscia"] == 85.0 and cs["powod"] == "stop"
    assert ct["wyjscie"] == "2026-12-15" and ct["cena_wyjscia"] == 105.0       # 3. sesja licząc wejście jako 1.
    assert abs(ct["wynik_kw"] - 1000 * 0.05) < 1e-6                            # 10% kapitału, +5%, bez kosztów
    assert abs(st["ksiegi"]["b"]["wartosc"] - 10050) < 1e-6


def test_wycena_w_pln_z_kursem_walut():
    days = pd.bdate_range("2026-12-11", periods=2)
    fx = pd.Series([4.0, 4.4], index=days)
    st = t.new_state(CFG)
    st["ksiegi"]["a"]["zlecenia"] = [{"symbol": "X", "decyzja": "2026-12-11T13:00:00+00:00"}]
    t.settle(st, CFG, {"X": frame(days, [100, 100], closes=np.array([100.0, 100.0]))}, fx)
    assert abs(st["ksiegi"]["a"]["wartosc"] - (9000 + 1000 * 1.1)) < 1e-6        # dolar +10% → +10% w PLN


def test_drugie_wywolanie_przed_otwarciem_nie_dodaje_zlecen():
    st = t.new_state(CFG)
    ranks = {n: ["X", "Y", "Z"] for n in st["ksiegi"]}
    now = pd.Timestamp("2026-12-11T13:37:00+00:00")
    first = t.decide(st, CFG, ranks, now)
    assert len(first) == len(st["ksiegi"]) * CFG["nowych_dziennie"]
    assert t.decide(st, CFG, ranks, now + pd.Timedelta(minutes=30)) == []


def test_portfel_w_dolarach_bez_przeliczenia_i_etykiety():
    cfg = dict(CFG, waluta="USD")
    st = t.new_state(cfg)
    rep = t.report(st, cfg, 0.01)
    assert "Wartość $" in rep and "SPY w USD" in rep and "zł" not in rep


def test_nowa_wersja_regul_dopisuje_portfel_z_kapitalem_poczatkowym(tmp_path):
    path = tmp_path / "stan.json"
    st = t.new_state(CFG)
    st["ksiegi"]["a"]["gotowka"] = 123.0
    t.save_state(st, path)
    cfg3 = dict(CFG, wersja=3, ksiegi={"a": "x", "b": "x", "c": "nowy"})
    st3 = t.load_state(cfg3, path)
    assert st3["ksiegi"]["a"]["gotowka"] == 123.0 and st3["ksiegi"]["c"]["gotowka"] == CFG["kapital"]


def test_rozliczenie_najpierw_odswieza_ceny_spolek_z_portfeli(tmp_path, monkeypatch):
    """Błąd B1 (14.12): rozliczenie brało ceny tylko z pamięci, bez świecy z dnia dla spółek spoza śledzonych."""
    from market_monitor import datastore
    monkeypatch.setattr(datastore, "CACHE_DB", tmp_path / "cache.db")
    seen = []

    def fake_update(conn, symbols, **kw):
        seen.extend(symbols)
        for sym in symbols:
            px = 4.0 if sym == "PLN=X" else 100.0
            conn.execute("INSERT INTO daily VALUES (?,?,?,?,?,?,?,?,'test',0)",
                         (sym, "2026-12-14", px, px, px, px, px, 1000))
        conn.commit()

    monkeypatch.setattr(datastore, "update_daily", fake_update)
    prices, fx = t._load_prices(["CTSH"])
    assert {"CTSH", "SPY", "PLN=X"} <= set(seen)
    assert str(prices["CTSH"].index[-1].date()) == "2026-12-14"
    assert fx is not None and fx.iloc[-1] == 4.0


def test_rozliczenie_offline_nie_siega_do_sieci(tmp_path, monkeypatch):
    from market_monitor import datastore
    monkeypatch.setattr(datastore, "CACHE_DB", tmp_path / "cache.db")
    monkeypatch.setattr(datastore, "update_daily", lambda *a, **k: (_ for _ in ()).throw(AssertionError("sieć")))
    prices, fx = t._load_prices(["CTSH"], refresh=False)
    assert prices == {} and fx is None
