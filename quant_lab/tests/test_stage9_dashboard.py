"""Etap 9: polski pulpit (telefon i komputer) — wszystkie wymagane sekcje, liczby zgodne z dziennikiem."""
import json
import re
import time

import numpy as np
import pytest

from quant_lab import dashboard, db, lab, portfolios
from quant_lab.tests.fixtures import synthetic_panel
from quant_lab.tests.test_stage7_portfolios import N, _new_lab

REQUIRED = ["podsumowanie", "wykresy", "glowne", "ranking", "pozycje", "zamkniete", "koszty", "decyzje", "modele",
            "ulepszenia", "zrodla", "bledy", "audyt"]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("st9")
    now = int(time.time()) // 3600 * 3600
    panel = synthetic_panel(N, seed=7, start=now - N * 3600)
    conn = _new_lab(d / "lab.sqlite", panel)
    lab.forward_step(conn, with_votes=False)
    # decyzja z treścią, która nie może zostać zinterpretowana jako HTML/skrypt
    conn.execute("INSERT INTO decisions(decision_id, ts, created_at, strategy_id, symbol, action, target_weight, "
                 "reason, snapshot) VALUES(?,?,?,?,?,?,?,?,?)",
                 ("xss-1", now, db.now_iso(), "M01", "BTC", "HOLD", 0.0, "<script>alert(1)</script>",
                  json.dumps({"agent_votes": [{"agent": "<img src=x onerror=alert(2)>", "action": "BUY",
                                               "confidence": 0.5, "invalidation": ["<b>x</b>"]}]})))
    conn.commit()
    path = dashboard.build(conn, d / "dashboard.html")
    return {"conn": conn, "html": path.read_text(encoding="utf-8")}


def test_all_required_sections_in_polish(built):
    h = built["html"]
    assert '<html lang="pl">' in h
    for sid in REQUIRED:
        assert f'id="{sid}"' in h, sid
        assert f'href="#{sid}"' in h, sid
    for label in ("Wynik netto", "Ranking 112 portfeli", "Pozycje otwarte", "Pozycje zamknięte", "Prowizje",
                  "Maks. DD", "Sharpe", "Sortino", "Calmar", "PF", "Historia decyzji AI", "Status trenowania modeli",
                  "Historia ulepszania strategii", "Status źródeł danych", "Błędy i incydenty", "Ostatni audyt"):
        assert label in h, label


def test_ranking_lists_all_112_portfolios(built):
    sec = built["html"].split('id="ranking"')[1].split("</section>")[0]
    rows = re.findall(r"<tr><td>(\d+)</td><td>([^<]+)</td>", sec)
    assert len(rows) == 112
    assert [int(r[0]) for r in rows] == list(range(1, 113))
    ids = {r[1] for r in rows}
    assert {f"M{i:02d}" for i in range(1, 13)} <= ids


def test_headline_numbers_match_portfolio_summary(built):
    ps = portfolios.summary(built["conn"])
    h = built["html"]
    assert f'<div class="big">{ps["equity_total"]:,.0f} $</div>' in h
    assert f"od startu ({ps['initial_total']:,.0f} $)" in h
    assert f"{ps['equity_total'] - ps['initial_total']:+,.0f} $" in h


def test_realized_plus_unrealized_equals_net_result_for_every_portfolio(built):
    """Tożsamość księgowa: zrealizowany + niezrealizowany = kapitał bieżący − startowy (dla 112 portfeli)."""
    conn = built["conn"]
    sp = dashboard.pnl_split(conn)
    assert len(sp) == 112 and sp["realized"].abs().sum() > 0
    for sid, eq, cap in conn.execute("SELECT a.strategy_id, a.equity, s.capital FROM accounts a "
                                     "JOIN strategies s USING(strategy_id) WHERE s.status='active'"):
        assert sp.at[sid, "realized"] + sp.at[sid, "unrealized"] == pytest.approx(eq - cap, abs=1e-4), sid


def test_closed_trade_pnl_includes_entry_and_exit_fee(tmp_path):
    conn = db.connect(tmp_path / "d.sqlite")
    rows = [("a", 1, "buy", 2.0, 100.0, 0.2), ("b", 2, "buy", 2.0, 110.0, 0.22), ("c", 3, "sell", 3.0, 120.0, 0.36)]
    for fid, seq, side, q, p, fee in rows:
        conn.execute("INSERT INTO fills(fill_id, seq, strategy_id, ts, symbol, side, qty, price, fee, slippage_cost, "
                     "reason) VALUES(?,?,?,?,?,?,?,?,?,?,?)", (fid, seq, "X", seq * 3600, "BTC", side, q, p, fee, 0, "t"))
    ct = dashboard.closed_trades(conn)
    # koszt bazowy: (200 + 0,2 + 220 + 0,22) / 4 = 105,105 za jednostkę; sprzedaż 3 szt.
    assert len(ct) == 1
    assert ct["entry"][0] == pytest.approx(105.105)
    assert ct["pnl"][0] == pytest.approx(3 * 120 - 0.36 - 3 * 105.105)


def test_calmar_and_short_history_guards():
    eq = np.array([100, 110, 99, 121], dtype=float)
    dd = 1 - 99 / 110
    ann = (121 / 100) ** (dashboard.metrics.HOURS_YEAR / 3) - 1
    assert dashboard.calmar(eq) == pytest.approx(ann / dd)
    assert np.isnan(dashboard.calmar(np.array([100.0, 101.0, 102.0])))      # brak obsunięcia


def test_ratios_hidden_when_history_too_short(built):
    pt = dashboard.portfolio_table(built["conn"])
    assert (pt["bars"] < dashboard.MIN_BARS_SHARPE).all()                  # 60 świec handlu papierowego
    assert pt["sharpe"].isna().all() and pt["sortino"].isna().all() and pt["calmar"].isna().all()
    sec = built["html"].split('id="glowne"')[1].split("</section>")[0]
    assert "<td>—</td>" in sec


def test_user_content_is_escaped_and_page_is_self_contained(built):
    h = built["html"]
    assert "<script" not in h.lower()
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in h
    assert "<img" not in h and "onerror=alert" not in h.replace("onerror=alert(2)&gt;", "")
    assert not re.search(r'(src|href)="(https?:)?//', h)                    # brak zasobów zewnętrznych


def test_mobile_layout_rules_present(built):
    h = built["html"]
    assert 'name="viewport" content="width=device-width' in h
    assert "@media (max-width:480px)" in h
    assert h.count('<div class="tbl">') >= 8                                # tabele przewijane w poziomie


def test_dashboard_on_empty_database(tmp_path):
    conn = db.connect(tmp_path / "e.sqlite")
    h = dashboard.build(conn, tmp_path / "d.html").read_text(encoding="utf-8")
    assert "Brak danych" in h and 'id="ranking"' in h


def test_dashboard_builds_from_read_only_connection(built, tmp_path):
    """Serwer pulpitu otwiera bazę tylko do odczytu (B17) — budowa nie może wymagać zapisu."""
    path = built["conn"].execute("PRAGMA database_list").fetchone()[2]
    ro = db.connect(path, readonly=True)
    h = dashboard.build(ro, tmp_path / "ro.html").read_text(encoding="utf-8")
    assert 'id="ranking"' in h
