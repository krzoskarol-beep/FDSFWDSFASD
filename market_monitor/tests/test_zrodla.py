"""Testy bez sieci: nowe źródła (rekomendacje, insiderzy) — tylko dane do chwili decyzji, właściwe filtry."""
import sqlite3

import pandas as pd

from market_monitor import zrodla as z

NOW = pd.Timestamp("2026-12-11T13:37:00+00:00")


def up(sym, ts, akcja="up", cel=110.0, przed=100.0, firma="F"):
    return {"symbol": sym, "ts": pd.Timestamp(ts), "firma": firma, "z": "Hold", "na": "Buy", "akcja": akcja,
            "cel_akcja": "Raises", "cel": cel, "cel_przed": przed}


def test_podwyzki_tylko_up_w_oknie_i_bez_przyszlosci():
    df = pd.DataFrame([up("A", "2026-12-10 20:00"), up("A", "2026-12-09 10:00", firma="G"),
                       up("B", "2026-12-11 14:00"),                       # po chwili decyzji (13:37 UTC) — niewidoczna
                       up("C", "2026-12-10 12:00", akcja="down"),
                       up("D", "2026-11-01 12:00"),                       # poza oknem 7 dni
                       up("E", "2026-12-10 09:00", cel=150, przed=100)])
    r = z.rank_upgrades(df, NOW)
    assert list(r["symbol"]) == ["A", "E"]                                  # A: 2 podwyżki, E: 1
    assert r.loc[0, "podwyzki"] == 2 and r.loc[0, "firmy"] == "F, G"


def test_podwyzki_przy_remisie_wiekszy_wzrost_celu():
    df = pd.DataFrame([up("A", "2026-12-10", cel=105), up("B", "2026-12-10", cel=130), up("C", "2026-12-10", cel=None)])
    assert list(z.rank_upgrades(df, NOW)["symbol"]) == ["B", "A", "C"]


def ins(sym, data, tekst="Purchase at price 10.00 per share.", wartosc=200_000, kto="X"):
    return {"symbol": sym, "data": pd.Timestamp(data), "insider": kto, "stanowisko": "Director", "tekst": tekst,
            "akcje": 1000.0, "wartosc": wartosc, "wlasnosc": "D"}


def test_insiderzy_tylko_zakupy_na_rynku_prog_i_bez_przyszlosci():
    df = pd.DataFrame([ins("A", "2026-12-01"), ins("A", "2026-12-05", kto="Y"),
                       ins("B", "2026-12-01", tekst="Sale at price 10.00 per share.", wartosc=9e6),
                       ins("C", "2026-12-01", tekst="Stock Award(Grant) at price 0.00 per share."),
                       ins("D", "2026-12-01", wartosc=50_000),           # poniżej progu
                       ins("E", "2026-12-12", wartosc=9e6),              # po dniu decyzji
                       ins("F", "2026-10-01", wartosc=9e6),              # poza oknem 30 dni
                       ins("G", "2026-12-10", wartosc=300_000)])
    r = z.rank_insider_buys(df, NOW)
    assert list(r["symbol"]) == ["A", "G"]
    assert r.loc[0, "insiderow"] == 2 and r.loc[0, "wartosc"] == 400_000


def test_zapis_kumuluje_historie_bez_duplikatow():
    conn = sqlite3.connect(":memory:")
    z.ensure_schema(conn)
    raw = pd.DataFrame({"Firm": ["F"], "ToGrade": ["Buy"], "FromGrade": ["Hold"], "Action": ["up"],
                        "priceTargetAction": ["Raises"], "currentPriceTarget": [110.0], "priorPriceTarget": [100.0]},
                       index=pd.Index([pd.Timestamp("2026-12-10 20:00")], name="GradeDate"))
    z.store_upgrades(conn, "A", raw)
    z.store_upgrades(conn, "A", raw)
    got = z.load_upgrades(conn)
    assert len(got) == 1 and got.loc[0, "akcja"] == "up"
    assert list(z.rank_upgrades(got, NOW)["symbol"]) == ["A"]


def test_ostrzezenie_o_starych_danych():
    assert "UWAGA" in z.freshness(pd.Timestamp("2026-11-12 19:53"), NOW, "R")
    assert "UWAGA" not in z.freshness(pd.Timestamp("2026-12-09"), NOW, "I")
    assert "brak danych" in z.freshness(None, NOW, "X")


class _FakeTicker:
    """yfinance przy 401/429 loguje ERROR i oddaje pustą tabelę zamiast rzucać wyjątek."""
    def __init__(self, sym, fail):
        self.sym, self.fail = sym, fail

    def _get(self):
        if self.fail:
            import logging
            logging.getLogger("yfinance").error('HTTP Error 401: Unauthorized {"description":"Invalid Crumb"}')
        return pd.DataFrame()

    upgrades_downgrades = property(lambda self: self._get())
    insider_transactions = property(lambda self: self._get())


def test_blad_yahoo_w_logu_to_nieudane_pobranie_i_ponowienie_nastepnym_razem(monkeypatch):
    monkeypatch.setattr(z.time, "sleep", lambda s: None)
    conn = sqlite3.connect(":memory:")
    rep = z.fetch(conn, ["BAD", "OK"], progress=lambda m: None, pause=0,
                  ticker=lambda s: _FakeTicker(s, fail=(s == "BAD")))
    assert rep == {"pobrane": 1, "z_pamieci": 0, "nieudane": 1}
    marked = {r[0] for r in conn.execute("SELECT symbol FROM zrodla_pobrania")}
    assert marked == {"OK"}                       # BAD nie jest oznaczony jako świeży — kolejny przebieg spróbuje znowu
