"""AUDIT V2 pkt 28 — niezależny audyt danych (V2-D1…V2-D4). Każdy test odtwarza błąd znaleziony przez audytora;
przed poprawką kończył się niepowodzeniem."""
import pytest

from quant_lab import db, investor_rank as ir, sources

H = 3600 * 1000
NOW = 1_800_000_000_000


def test_v2d1_copy_evaluation_uses_only_fills_before_the_selection_window():
    """V2-D1: liderów wybiera PnL ostatniego miesiąca, a kopię oceniano na wykonaniach z 90 dni obejmujących ten
    sam miesiąc — u 400 traderów bez umiejętności top-30 dawał +61 bps (średnia 0,2), 24/30 „przechodziło”."""
    lb = {"leaderboardRows": [{"ethAddress": "0xA", "accountValue": "5e6",
                               "windowPerformances": [["month", {"pnl": "1e6"}], ["allTime", {"pnl": "2e6"}]]}]}
    seen = {}

    def post(url, body):
        t = body["type"]
        if t == "userFillsByTime":
            seen["start"], seen["end"] = body["startTime"], body["endTime"]
            return []
        if t == "portfolio":
            return [["allTime", {"pnlHistory": [[0, "0"], [1, "1"]]}], ["month", {"pnlHistory": []}]]
        if t == "clearinghouseState":
            return {"marginSummary": {"accountValue": "5e6"}, "assetPositions": []}
        return []
    ir.rank(get=lambda u: lb, post=post, now_ms=NOW, pace_s=0)
    month = 30 * 24 * H
    assert seen["end"] <= NOW - month - 25 * H                          # wynik 24 h znany przed oknem selekcji
    assert seen["end"] - seen["start"] >= 60 * 24 * H


def test_v2d2_drawdown_is_time_weighted_and_ignores_deposits_and_withdrawals():
    """V2-D2: baza kapitału wspólna dla całej historii — strata 90% przykryta wpłatą dawała 1,8% obsunięcia,
    a zyskowny trader, który wypłacił zyski, był odrzucany jako „nieznane”."""
    acct = [[0, "100000"], [1, "10000"], [2, "5010000"]]                 # −90%, potem wpłata 5 mln
    pnl = [[0, "0"], [1, "-90000"], [2, "-90000"]]
    assert ir.max_drawdown_twr(pnl, acct) == pytest.approx(0.9)
    acct = [[0, "1000000"], [1, "2000000"], [2, "1000000"]]              # +100%, wypłata zysku
    pnl = [[0, "0"], [1, "1000000"], [2, "1000000"]]
    assert ir.max_drawdown_twr(pnl, acct) == pytest.approx(0.0)


def test_v2d2_pnl_drawdown_includes_starting_peak_at_zero():
    """V2-D2: seria PnL zaczynająca się od straty pomijała szczyt początkowy (PnL = 0)."""
    hist = [[1, "-500000"], [2, "-800000"], [3, "200000"]]
    assert ir.max_drawdown_pnl(hist, account_value=1_200_000) == pytest.approx(0.8)


def test_v2d3_one_broken_source_does_not_stop_collection(tmp_path, monkeypatch):
    """V2-D3: błąd typu innego niż ValueError/KeyError (np. AttributeError ze złego wiersza) przerywał całe
    `collect()` — kolejne źródła nie były zbierane."""
    conn = db.connect(tmp_path / "s.sqlite")
    sources.ensure_schema(conn)
    names = list(sources.ADAPTERS)[:2]

    def broken(get, post, now):
        raise AttributeError("'NoneType' object has no attribute 'get'")

    def fine(get, post, now):
        return []
    monkeypatch.setitem(sources.ADAPTERS, names[0], broken)
    monkeypatch.setitem(sources.ADAPTERS, names[1], fine)
    res = sources.collect(conn, only=names, force=True)
    assert res[names[0]]["status"] == "format_error"
    assert res[names[1]]["status"] == "ok"
