"""AUDIT V2 pkt 27 — sekcje pulpitu: skuteczność modułów, przyczyny strat, jakość prognoz, jakość danych,
stan uczenia modelu, historia ulepszeń, MODEL_HIST vs L2_REAL, punkty odniesienia, ranking inwestorów.

Zasada: każda liczba ma podane źródło. Dane na żywo pochodzą z bazy. Wyniki audytu (backtest) pochodzą z pliku
`audit/v2/audit_v2_backtest_summary.json` i są wyraźnie oznaczone jako backtest, nie wynik na żywo.
Brak danych jest pokazywany jako brak, nigdy jako zero.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

AUDIT = Path(__file__).resolve().parent / "audit" / "v2"
SECTIONS_V2 = [("skutecznosc", "Moduły i straty"), ("prognozy", "Jakość prognoz"), ("dane", "Jakość danych"),
               ("uczenie", "Uczenie"), ("odniesienia", "Odniesienia"), ("inwestorzy", "Inwestorzy")]


def _safe(fn, default):
    try:
        return fn()
    except (sqlite3.OperationalError, sqlite3.DatabaseError, pd.errors.DatabaseError, FileNotFoundError, ValueError,
            KeyError):     # brak tabeli (baza tylko do odczytu, świeża instalacja) = brak danych, nie błąd pulpitu
        return default


def _summary() -> dict:
    return _safe(lambda: json.loads((AUDIT / "audit_v2_backtest_summary.json").read_text()), {})


def loss_causes(conn) -> pd.DataFrame:
    """Zamknięte pozycje (na żywo, papier) według przyczyny wyjścia: liczba, wynik, odsetek zyskownych."""
    from .dashboard import closed_trades
    ct = closed_trades(conn)
    if ct.empty:
        return pd.DataFrame(columns=["reason", "n", "pnl", "win_rate"])
    g = ct.groupby(ct["reason"].fillna("sygnał"))
    return pd.DataFrame({"n": g.size(), "pnl": g["pnl"].sum(), "win_rate": g["pnl"].apply(lambda x: (x > 0).mean())}
                        ).reset_index().rename(columns={"index": "reason"}).sort_values("pnl")


def baselines_live(conn) -> dict:
    """Wynik 12 głównych portfeli w okresie na żywo vs kup-i-trzymaj BTC, ETH, koszyk i gotówka w tym samym oknie."""
    e = pd.read_sql_query("SELECT e.strategy_id, e.ts, e.equity FROM equity e JOIN strategies s USING(strategy_id) "
                          "WHERE s.kind='main' ORDER BY e.ts", conn)
    if e.empty:
        return {}
    t0, t1 = int(e["ts"].min()), int(e["ts"].max())
    first = e.groupby("strategy_id")["equity"].first()
    last = e.groupby("strategy_id")["equity"].last()
    out = {"od": t0, "do": t1, "portfele_12": float(last.sum() / first.sum() - 1), "gotówka": 0.0}
    px = pd.read_sql_query("SELECT symbol, ts, close FROM bars WHERE interval='1h' AND ts BETWEEN ? AND ?", conn,
                           params=[t0, t1])
    rets = {}
    for s, g in px.groupby("symbol"):
        g = g.sort_values("ts")
        if len(g) >= 2 and g["close"].iloc[0] > 0:
            rets[s] = float(g["close"].iloc[-1] / g["close"].iloc[0] - 1)
    for s in ("BTC", "ETH"):
        out[f"{s} kup-i-trzymaj"] = rets.get(s)
    out["koszyk kup-i-trzymaj"] = float(np.mean(list(rets.values()))) if rets else None
    return out


def sections(conn, sec, table, esc) -> list[str]:
    """sec/table/esc — funkcje pomocnicze pulpitu (ten sam wygląd co pozostałe sekcje)."""
    from . import decision_log, l2
    sm = _summary()
    pct = lambda x: "—" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{100 * x:+.2f}%"  # noqa: E731
    parts = []

    # --- skuteczność modułów i przyczyny strat
    lc = _safe(lambda: loss_causes(conn), pd.DataFrame())
    body = "<h3>Na żywo: zamknięcia według przyczyny wyjścia</h3>" + (table(
        ["Przyczyna", "Zamknięć", "Wynik $", "Zyskownych"],
        [f"<tr><td class='l'>{esc(r.reason)}</td><td>{r.n}</td><td>{r.pnl:+,.2f}</td><td>{100 * r.win_rate:.0f}%</td>"
         f"</tr>" for r in lc.itertuples()]) if len(lc) else "<small>brak zamkniętych pozycji</small>")
    att = sm.get("attribution", [])
    if att:
        body += ("<h3>Backtest (audyt): skąd wynik</h3>" + table(
            ["Portfel", "Brutto $", "Prowizje $", "Spread $", "Wpływ $", "Netto $", "Stop $", "Ochrona $",
             "+1 h opóźn. $", "Obrót ×"],
            [f"<tr><td>{esc(a['atrybucja'])}</td><td>{a['gross']:+,.0f}</td><td>{a['fees']:,.0f}</td>"
             f"<td>{a['spread']:,.0f}</td><td>{a['slippage_impact']:,.0f}</td><td>{a['net']:+,.0f}</td>"
             f"<td>{a['stop_loss_impact']:+,.0f}</td><td>{a['protection_impact']:+,.0f}</td>"
             f"<td>{a['signal_delay_1h_cost']:+,.0f}</td><td>{a['turnover_x']:.0f}</td></tr>" for a in att]))
    abl = sm.get("ablations_M01", [])
    if abl:
        body += "<h3>Backtest (audyt): ablacje M01</h3>" + table(
            ["Wariant", "Netto", "Maks. obsunięcie"],
            [f"<tr><td class='l'>{esc(a['wariant'])}</td><td>{a['net_pct']:+.2f}%</td><td>{a['max_dd_pct']:.1f}%</td>"
             f"</tr>" for a in abl])
    parts.append(sec("skutecznosc", "Skuteczność modułów i przyczyny strat", body, wide=True,
                     note="Brutto − koszty = netto. „Stop”, „Ochrona”: o ile wynik byłby gorszy (+) lub lepszy (−) "
                          "bez nich. Szczegóły: audit/v2/STRATEGY_ATTRIBUTION.md."))

    # --- jakość prognoz
    rep = _safe(lambda: decision_log.report(conn), {"by_horizon": {}, "missing_price": None})
    body = "<h3>Na żywo: wynik decyzji po czasie</h3>" + (table(
        ["Horyzont", "Decyzji", "Średni wynik", "Trafnych", "MFE", "MAE", "Koszt"],
        [f"<tr><td>{h}</td><td>{v['n']}</td><td>{v['mean_ret_bps']:+.1f} bps</td><td>{100 * v['hit_rate']:.0f}%</td>"
         f"<td>{v['mean_mfe_bps']:+.0f}</td><td>{v['mean_mae_bps']:+.0f}</td><td>"
         + ("—" if v["mean_cost_bps"] is None else f"{v['mean_cost_bps']:.1f} bps") + "</td></tr>"
         for h, v in rep["by_horizon"].items()]) if rep["by_horizon"] else "<small>brak rozliczonych decyzji</small>")
    body += f"<small>Bez ceny w chwili t+h (pominięte, nie przybliżane): {rep.get('missing_price')}</small>"
    for c in sm.get("calibration", []):
        body += (f"<h3>Backtest (audyt): kalibracja — {esc(c['model'])}, {c['n']:,} prognoz poza próbą</h3>"
                 f"<p>Brier {c['brier']:.5f} (naiwna {c['brier_naive']:.5f}) · LogLoss {c['logloss']:.5f} "
                 f"(naiwna {c['logloss_naive']:.5f}) · ECE {c['ece']:.3f} · "
                 f"<b class='{'pos' if c['brier'] < c['brier_naive'] else 'neg'}'>"
                 f"{'lepsza' if c['brier'] < c['brier_naive'] else 'gorsza'} od prognozy naiwnej</b></p>" + table(
                     ["Przedział p", "n", "Średnie p", "Częstość", "95% CI"],
                     [f"<tr><td>{esc(b['bin'])}</td><td>{b['n']}</td><td>{b['mean_p']:.3f}</td><td>{b['freq']:.3f}</td>"
                      f"<td>{b['ci_low']:.3f}–{b['ci_high']:.3f}</td></tr>" for b in c["reliability"]]))
    parts.append(sec("prognozy", "Jakość prognoz", body, wide=True,
                     note="Diagram niezawodności: dobrze skalibrowany model ma „Częstość” ≈ „Średnie p”."))

    # --- jakość danych, MODEL_HIST vs L2_REAL
    dq = _safe(lambda: conn.execute("SELECT ts, status, detail FROM health WHERE component='data_quality' "
                                    "ORDER BY id DESC LIMIT 1").fetchone(), None)
    body = ("<p>Ostatnia kontrola danych: " + (f"{esc(dq['ts'][:19])} UTC — <b class='"
            f"{'pos' if dq['status'] == 'ok' else 'neg'}'>{esc(dq['status'])}</b></p><small class='l'>"
            f"{esc((dq['detail'] or '')[:400])}</small>" if dq else "brak</p>"))
    cov = _safe(lambda: l2.coverage(conn), None)
    if cov:
        body += (f"<h3>MODEL_HIST vs L2_REAL</h3><p>Wykonań modelu: {cov['fills']}, zweryfikowanych prawdziwą księgą: "
                 f"{cov['verified_l2']} (<b>{'—' if cov['verified_pct'] is None else str(cov['verified_pct']) + '%'}"
                 f"</b>). Bez weryfikacji: {cov['unverified']} — " + ", ".join(
                     f"{esc(k)}: {v}" for k, v in cov["causes"].items()) + "</p>")
        cc = _safe(lambda: conn.execute("SELECT COUNT(*) n, AVG(model_slip_bps) m, AVG(l2_slip_bps) r, "
                                        "SUM(l2_unfilled > 0) u FROM l2_crosscheck").fetchone(), None)
        if cc and cc["n"]:
            body += (f"<p>Poślizg średnio: model {cc['m']:.2f} bps vs księga {cc['r']:.2f} bps; niewypełnione w "
                     f"księdze: {cc['u']} z {cc['n']}.</p>")
    parts.append(sec("dane", "Jakość danych i weryfikacja wykonań", body, wide=True,
                     note="Wykonanie bez migawki księgi w oknie pozostaje niezweryfikowane — bez uzupełniania wstecz."))

    # --- stan uczenia i historia ulepszeń
    ls = _safe(lambda: decision_log.learning_state(conn), pd.DataFrame())
    st = {"open": "otwarta", "tested": "przetestowana", "confirmed": "potwierdzona", "rejected": "odrzucona"}
    body = (table(["Hipoteza", "Stan", "Etapów", "Wynik"],
                  [f"<tr><td class='l'>{esc(r.hypothesis)}</td><td>{esc(st.get(r.status, r.status))}</td>"
                   f"<td>{r.steps}</td><td class='l'>{esc((r.result or '')[:160])}</td></tr>" for r in ls.itertuples()])
            if len(ls) else "<small>brak wpisów</small>")
    champ = _safe(lambda: conn.execute("SELECT name, version, status, created_at FROM models WHERE status='champion' "
                                       "ORDER BY created_at DESC LIMIT 3").fetchall(), [])
    body += "<p>Model w użyciu: " + (", ".join(f"{esc(m['name'])} v{m['version']}" for m in champ) if champ else
                                    "<b>brak — żaden model nie przeszedł kryteriów (to poprawny wynik)</b>") + "</p>"
    try:
        from . import holdout
        hs = holdout.load(AUDIT / "holdout_seal_v2.json")      # V2-M3: v1 unieważniona
        n = conn.execute("SELECT COUNT(DISTINCT ts) FROM bars WHERE interval='1h' AND ts >= ?",
                         (hs["boundary_ts"],)).fetchone()[0]
        body += (f"<p>Zbiór końcowy (zapieczętowany): {n} z {hs['min_bars']} świec zebranych — "
                 + ("gotowy do jednorazowej oceny" if n >= hs["min_bars"] else "ocena zablokowana do czasu zebrania")
                 + "</p>")
    except (FileNotFoundError, ValueError, sqlite3.OperationalError):
        pass
    parts.append(sec("uczenie", "Stan uczenia i historia ulepszeń", body, wide=True,
                     note="Odrzucone hipotezy zostają w historii. „Potwierdzona” wymaga walidacji na danych rozłącznych."))

    # --- punkty odniesienia
    bl = _safe(lambda: baselines_live(conn), {})
    body = ("<h3>Na żywo, to samo okno</h3>" + table(["", "Wynik"], [
        f"<tr><td class='l'>{esc(k)}</td><td>{pct(v)}</td></tr>" for k, v in bl.items() if k not in ("od", "do")])
            if bl else "<small>brak okresu na żywo</small>")
    parts.append(sec("odniesienia", "Punkty odniesienia", body, wide=True,
                     note="Pełne porównanie w backteście (z portfelem zrównoważonym i prostym trendem): "
                          "audit/v2/AUDIT_V2.md."))

    # --- ranking inwestorów
    rk = _safe(lambda: pd.read_sql_query("SELECT * FROM investor_rank WHERE ts=(SELECT MAX(ts) FROM investor_rank) "
                                         "ORDER BY rank_pnl LIMIT 10", conn), pd.DataFrame())
    if len(rk):
        def _row(r):
            dd = "—" if pd.isna(r.max_dd) else f"{100 * r.max_dd:.0f}%"
            lev = "—" if pd.isna(r.leverage) else f"{r.leverage:.1f}"
            ok = "TAK" if r.eligible else esc("; ".join(json.loads(r.reasons))[:120])
            return (f"<tr><td>{r.rank_pnl}</td><td>{esc(r.address[:10])}…</td><td>{'—' if pd.isna(r.pnl_month) else f'{r.pnl_month / 1e6:,.1f}'}</td>"
                    f"<td>{dd}</td><td>{lev}</td><td>{r.copy_n}</td><td class='l'>{ok}</td></tr>")
        body = table(["#", "Adres", "PnL mies. (mln $)", "Obsunięcie", "Dźwignia", "Decyzji", "Do kopiowania"],
                     [_row(r) for r in rk.itertuples()])
    else:
        body = "<small>ranking jeszcze nie był liczony</small>"
    parts.append(sec("inwestorzy", "Śledzeni inwestorzy (Hyperliquid)", body, wide=True,
                     note="Wysoki PnL nie wystarcza: liczy się obsunięcie, dźwignia, koncentracja i wynik po "
                          "opóźnieniu kopiowania."))
    return parts
