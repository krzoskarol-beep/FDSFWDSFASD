"""Testy bez sieci: portfele wielorybów (13F) i raport brokerski."""
import json

import numpy as np
import pandas as pd

from market_monitor import raport_brokerski as rb
from market_monitor import wieloryby as w


def snap(manager, cik, date, holdings):
    return {"manager": manager, "cik": cik, "report_date": date, "filing_date": date, "source_url": "",
            "value_unit": "USD", "holdings": holdings}


def h(issuer, shares, value, cusip="X", put_call=None):
    return {"issuer": issuer, "cusip": cusip, "klasa": "COM", "put_call": put_call, "shares": shares, "value": value}


def test_norm_name_rozwija_skroty_i_usuwa_formy_prawne():
    assert w.norm_name("BANK OF AMER CORP") == w.norm_name("Bank of America Corporation")
    assert w.norm_name("CAPITAL ONE FINL CORP") == w.norm_name("Capital One Financial Corporation")
    assert w.norm_name("BERKSHIRE HATHAWAY INC DEL") == "BERKSHIRE HATHAWAY"


def test_klasy_akcji_sumowane_po_emitencie_a_opcje_pomijane():
    s = w.snapshot_from_dict(snap("A", "1", "2026-09-30", [
        h("ALPHABET INC", 100, 1000, "C1"), h("ALPHABET INC", 50, 500, "C2"),
        h("APPLE INC", 10, 500), h("SPDR S&P 500", 5, 9999, put_call="Put")]))
    p = s.positions.set_index("klucz")
    assert p.at["ALPHABET", "shares"] == 150
    assert "SPDR S P 500" not in p.index and len(p) == 2
    assert abs(p.at["ALPHABET", "weight"] - 0.75) < 1e-9


def test_zmiany_po_liczbie_akcji_nie_po_wartosci():
    prev = w.snapshot_from_dict(snap("A", "1", "2026-06-30", [
        h("AAA INC", 100, 1000), h("BBB INC", 100, 1000), h("CCC INC", 100, 1000), h("DDD INC", 100, 1000)]))
    cur = w.snapshot_from_dict(snap("A", "1", "2026-09-30", [
        h("AAA INC", 100, 5000),      # kurs ×5, akcje bez zmian → BEZ ZMIAN
        h("BBB INC", 150, 1000),      # +50% akcji
        h("CCC INC", 50, 1000),       # −50% akcji
        h("EEE INC", 10, 100)]))      # nowa; DDD sprzedana
    ch = w.changes(prev, cur).set_index("klucz")["status"].to_dict()
    assert ch == {"AAA": "BEZ ZMIAN", "BBB": "ZWIĘKSZONA", "CCC": "ZMNIEJSZONA", "EEE": "NOWA", "DDD": "SPRZEDANA"}


def test_konsensus_liczy_wieloryby_i_kupujacych(tmp_path):
    for d in [snap("Fund One LLC", "1", "2026-06-30", [h("AAA INC", 10, 100)]),
              snap("Fund One LLC", "1", "2026-09-30", [h("AAA INC", 20, 100), h("BBB INC", 5, 50)]),
              snap("Fund Two LP", "2", "2026-09-30", [h("AAA INC", 7, 70)])]:
        (tmp_path / f"13f-{d['cik']}-{d['report_date']}.json").write_text(json.dumps(d))
    latest = w.latest_changes(w.load_snapshots(tmp_path))
    c = w.consensus(latest).set_index("klucz")
    assert c.at["AAA", "wieloryby"] == 2
    assert c.at["AAA", "kupuje"] == 1          # Fund One dołożył; Fund Two bez poprzedniego kwartału
    assert c.at["BBB", "wieloryby"] == 1 and c.at["BBB", "kupuje"] == 1


def test_dopasowanie_tickerow_jednoznaczne():
    names = {"BAC": "Bank of America Corporation", "COF": "Capital One Financial Corporation",
             "ORLY": "O'Reilly Automotive, Inc.", "GOOGL": "Alphabet Inc.", "GOOG": "Alphabet Inc."}
    keys = [w.norm_name(x) for x in ["BANK OF AMER CORP", "CAPITAL ONE FINL CORP", "OREILLY AUTOMOTIVE INC",
                                     "ALPHABET INC", "NIEZNANA SPOLKA INC"]]
    m = w.match_tickers(keys, names)
    assert m[keys[0]] == "BAC" and m[keys[1]] == "COF" and m[keys[2]] == "ORLY"
    assert keys[3] not in m and keys[4] not in m      # dwie klasy Alphabet → niejednoznaczne, bez tickera


def frame(prices, start="2025-11-01"):
    idx = pd.bdate_range(start, periods=len(prices))
    return pd.DataFrame({"close": prices}, index=idx)


def test_zwrot_od_poczatku_roku_bez_zagladania_w_przyszlosc():
    idx = pd.bdate_range("2025-12-01", "2026-03-31")
    c = pd.Series(np.linspace(100, 200, len(idx)), index=idx)
    day = pd.Timestamp("2026-02-27")
    st = rb.price_stats({"X": pd.DataFrame({"close": c})}, day).iloc[0]
    assert st.kurs == c.loc[day]
    assert abs(st.ytd - (c.loc[day] / c.loc["2025-12-31"] - 1)) < 1e-12
    # Zepsucie danych po `day` nie zmienia wyniku.
    c2 = c.copy()
    c2.loc[c2.index > day] = 1.0
    st2 = rb.price_stats({"X": pd.DataFrame({"close": c2})}, day).iloc[0]
    assert st2.ytd == st.ytd and st2.od_szczytu == st.od_szczytu


def test_ocena_jakosci_brak_danych_to_niespelnione():
    full = {"returnOnEquity": 0.3, "profitMargins": 0.2, "debtToEquity": 50, "freeCashflow": 1e9,
            "revenueGrowth": 0.05, "earningsGrowth": 0.1}
    assert rb.quality_score(full) == 6
    assert rb.quality_score(dict(full, debtToEquity=None, earningsGrowth=float("nan"))) == 4
    assert rb.quality_score(dict(full, returnOnEquity=0.1)) == 5


def test_bicie_prognoz_tylko_z_raportow_przed_data():
    ts = pd.to_datetime(["2025-01-30", "2025-04-30", "2025-07-30", "2025-10-30", "2026-01-30"], utc=True)
    hist = pd.DataFrame({"ts": ts, "eps_est": [1, 1, 1, 1, 1], "eps_rep": [1.1, 1.1, 0.9, 1.2, 0.5],
                         "surprise_pct": [10, 10, -10, 20, -50]})
    b = rb.beat_stats(hist, pd.Timestamp("2026-01-01", tz="UTC"))
    assert b["n"] == 4 and b["beat"] == 0.75 and b["sur"] == 10.0


def test_najblizszy_raport_tylko_w_przyszlosci():
    now = pd.Timestamp("2026-12-10", tz="UTC")
    past, fut = int(pd.Timestamp("2026-11-01", tz="UTC").timestamp()), int(pd.Timestamp("2026-12-20", tz="UTC").timestamp())
    assert rb.next_earnings({"earningsTimestamp": past}, now) is None
    assert rb.next_earnings({"earningsTimestampStart": fut, "earningsTimestamp": past}, now) == \
        pd.Timestamp("2026-12-20", tz="UTC")


def test_raport_listy_i_zastrzezenia():
    now = pd.Timestamp("2026-12-10", tz="UTC")
    stats = pd.DataFrame([dict(symbol="AAA", kurs=100.0, ytd=0.5, od_szczytu=-0.02, nad_sma200=True),
                          dict(symbol="BBB", kurs=50.0, ytd=0.1, od_szczytu=-0.1, nad_sma200=False)])
    soon = int((now + pd.Timedelta(days=5)).timestamp())
    info = pd.DataFrame([
        dict(symbol="AAA", shortName="Aaa Inc", longName="Aaa Inc", sector="Tech", marketCap=5e10, forwardPE=20.0,
             returnOnEquity=0.3, profitMargins=0.2, debtToEquity=40, freeCashflow=1e9, revenueGrowth=0.1,
             earningsGrowth=0.1, recommendationMean=1.5, recommendationKey="strong_buy", numberOfAnalystOpinions=20,
             targetMeanPrice=120.0, earningsTimestampStart=soon),
        dict(symbol="BBB", shortName="Bbb Corp", longName="Bbb Corp", sector="Energy", marketCap=1e9, forwardPE=8.0,
             recommendationMean=3.0, numberOfAnalystOpinions=5, targetMeanPrice=55.0)])
    ts = pd.to_datetime(["2025-12-01", "2026-03-01", "2026-06-01", "2026-09-01"], utc=True)
    hist = {"AAA": pd.DataFrame({"ts": ts, "eps_est": [1] * 4, "eps_rep": [1.2] * 4, "surprise_pct": [20.0] * 4})}
    rep = rb.build(stats, info, hist, {}, now)
    assert list(rep.leaders.symbol) == ["AAA", "BBB"]
    assert list(rep.analysts.symbol) == ["AAA"] and list(rep.quality.symbol) == ["AAA"]
    assert list(rep.earnings.symbol) == ["AAA"]
    assert set(rep.overlap.symbol) == {"AAA"}
    txt = rb.render(rep)
    assert "nie sygnały i nie porada inwestycyjna" in txt
    assert "PEAD" in txt and "momentum" in txt


def test_migawka_dzienna_zapis_i_odczyt(tmp_path):
    stats = pd.DataFrame([dict(symbol="AAA", kurs=10.0), dict(symbol="BBB", kurs=20.0)])
    info = pd.DataFrame([dict(symbol="AAA", recommendationMean=1.5, targetMeanPrice=12.0),
                         dict(symbol="BBB", recommendationMean=2.5)])
    rb.write_snapshot(stats, info, "2026-12-10", tmp_path)
    rb.write_snapshot(stats.assign(kurs=[11.0, 21.0]), info, "2026-12-11", tmp_path)
    d = rb.load_snapshots(tmp_path)
    assert list(d.columns[:len(rb.SNAP_COLS)]) == rb.SNAP_COLS
    assert sorted(d.dzien.unique()) == ["2026-12-10", "2026-12-11"]
    assert d[(d.dzien == "2026-12-11") & (d.symbol == "AAA")].kurs.iloc[0] == 11.0
    assert d[(d.dzien == "2026-12-10") & (d.symbol == "BBB")].targetMeanPrice.isna().all()
