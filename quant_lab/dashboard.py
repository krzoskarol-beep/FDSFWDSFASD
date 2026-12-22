"""Dashboard (rozdz. 39): jeden plik HTML bez zależności zewnętrznych, czytelny na telefonie.

`python -m quant_lab dashboard` zapisuje plik; `python -m quant_lab serve` serwuje go lokalnie (tylko odczyt).
"""
from __future__ import annotations

import html
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import sqlite3

import numpy as np
import pandas as pd

from . import auditor, db, metrics, portfolios

CSS = """
:root{--bg:#0f1419;--card:#182029;--ink:#e6edf3;--mute:#8b98a5;--pos:#3fb950;--neg:#f85149;--acc:#58a6ff;--warn:#d29922}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
background:var(--bg);color:var(--ink)}header{padding:14px 16px;border-bottom:1px solid #26313d;position:sticky;top:0;
background:var(--bg);z-index:2}h1{font-size:18px;margin:0}small,.mute{color:var(--mute)}
main{display:grid;gap:12px;padding:12px;grid-template-columns:repeat(auto-fit,minmax(360px,1fr))}
.card{background:var(--card);border-radius:10px;padding:12px 14px;overflow-x:auto;min-width:0}td small{white-space:normal}.card h2{font-size:15px;margin:0 0 8px}
table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:4px 6px;border-bottom:1px solid #26313d;
text-align:right;white-space:nowrap}td:first-child,th:first-child{text-align:left}.pos{color:var(--pos)}
.neg{color:var(--neg)}.pill{display:inline-block;padding:2px 8px;border-radius:99px;font-size:12px;background:#26313d}
.big{font-size:26px;font-weight:600}.wide{grid-column:1/-1}svg{width:100%;height:auto}
@media (max-width:480px){main{padding:8px;grid-template-columns:1fr}.big{font-size:22px}td,th{padding:3px 4px}.spark{display:none}table{font-size:12px}}
"""


def _cls(x):
    return "pos" if x is not None and x > 0 else "neg" if x is not None and x < 0 else ""


def _p(x, d=2):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    v = round(100 * x, d)
    return f"{v:+.{d}f}%" if v != 0 else f"{0:.{d}f}%"


def spark(values: list[float], w: int = 300, h: int = 60, color: str = "#58a6ff") -> str:
    if len(values) < 2:
        return "<small>za mało danych</small>"
    lo, hi = min(values), max(values)
    rng = hi - lo or 1
    pts = " ".join(f"{i * w / (len(values) - 1):.1f},{h - (v - lo) / rng * (h - 4) - 2:.1f}" for i, v in enumerate(values))
    return (f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="wykres kapitału"><polyline fill="none" '
            f'stroke="{color}" stroke-width="1.6" points="{pts}"/></svg>')


def gauge(score: float | None, label: str) -> str:
    if score is None or not math.isfinite(score):
        return "<small>brak danych</small>"
    col = "#3fb950" if score <= 20 else "#9be9a8" if score <= 40 else "#d29922" if score <= 60 else "#f0883e" \
        if score <= 80 else "#f85149"
    return (f'<div class="big" style="color:{col}">{score:.0f}<small>/100</small></div>'
            f'<div class="pill">{html.escape(label)}</div>')


# ============================================================================ dane (etap 9)

MIN_BARS_SHARPE = 168     # tydzień świec 1h — mniej: wskaźnik nie jest pokazywany (byłby szumem)
MIN_BARS_CALMAR = 720     # 30 dni


def calmar(eq, periods: int = metrics.HOURS_YEAR) -> float:
    eq = np.asarray(eq, dtype=float)
    if len(eq) < 2 or eq[0] <= 0:
        return float("nan")
    dd = metrics.max_drawdown(eq)
    ann = (eq[-1] / eq[0]) ** (periods / (len(eq) - 1)) - 1
    return float(ann / dd) if dd > 0 else float("nan")


def closed_trades(conn, sid: str | None = None) -> pd.DataFrame:
    """Zamknięcia (sprzedaże) z wynikiem zrealizowanym po obu prowizjach: koszt bazowy zawiera prowizję
    zakupu, wynik = przychód − prowizja sprzedaży − koszt bazowy sprzedanej części (zgodnie z B4)."""
    q = "SELECT strategy_id, ts, symbol, side, qty, price, fee, slippage_cost, reason FROM fills"
    f = pd.read_sql_query(q + (" WHERE strategy_id=?" if sid else "") + " ORDER BY seq", conn,
                          params=[sid] if sid else None)
    rows, book = [], {}
    for r in f.itertuples():
        k = (r.strategy_id, r.symbol)
        qty, cost = book.get(k, (0.0, 0.0))
        if r.side == "buy":
            book[k] = (qty + r.qty, cost + r.qty * r.price + r.fee)
        else:
            unit = cost / qty if qty > 0 else 0.0
            basis = unit * r.qty
            pnl = r.qty * r.price - r.fee - basis
            rows.append({"strategy_id": r.strategy_id, "ts": r.ts, "symbol": r.symbol, "qty": r.qty,
                         "price": r.price, "entry": unit, "pnl": pnl, "ret": pnl / basis if basis > 0 else np.nan,
                         "fee": r.fee, "reason": r.reason})
            book[k] = (max(qty - r.qty, 0.0), max(cost - basis, 0.0))
    return pd.DataFrame(rows, columns=["strategy_id", "ts", "symbol", "qty", "price", "entry", "pnl", "ret", "fee",
                                       "reason"])


def pnl_split(conn) -> pd.DataFrame:
    """Wynik każdego aktywnego portfela rozbity na zrealizowany (zamknięcia po obu prowizjach) i niezrealizowany
    (wartość otwartych pozycji po ostatniej cenie − pozostały koszt bazowy z prowizją zakupu)."""
    px = auditor.last_prices(conn)
    f = pd.read_sql_query("SELECT f.strategy_id, f.symbol, f.side, f.qty, f.price, f.fee FROM fills f "
                          "JOIN strategies s USING(strategy_id) WHERE s.status='active' ORDER BY f.seq", conn)
    book, real = {}, {}
    for r in f.itertuples():
        k = (r.strategy_id, r.symbol)
        qty, cost = book.get(k, (0.0, 0.0))
        if r.side == "buy":
            book[k] = (qty + r.qty, cost + r.qty * r.price + r.fee)
        else:
            basis = (cost / qty if qty > 0 else 0.0) * r.qty
            real[r.strategy_id] = real.get(r.strategy_id, 0.0) + r.qty * r.price - r.fee - basis
            book[k] = (max(qty - r.qty, 0.0), max(cost - basis, 0.0))
    unreal = {}
    for (sid, sym), (q, c) in book.items():
        if q > 1e-12:
            unreal[sid] = unreal.get(sid, 0.0) + q * px.get(sym, float("nan")) - c
    ids = [r[0] for r in conn.execute("SELECT strategy_id FROM strategies WHERE status='active'")]
    return pd.DataFrame({"strategy_id": ids, "realized": [real.get(i, 0.0) for i in ids],
                         "unrealized": [unreal.get(i, 0.0) for i in ids]}).set_index("strategy_id")


def portfolio_table(conn) -> pd.DataFrame:
    """Wszystkie aktywne portfele (12 + 100): wynik papierowy (forward) z dziennika i krzywej kapitału oraz,
    osobno, metryki historycznego backtestu."""
    acc = pd.read_sql_query("""SELECT s.strategy_id, s.kind, s.family, s.level, s.origin, s.capital,
                                      a.equity, a.cash, a.fees, a.slippage, a.halted
                               FROM strategies s LEFT JOIN accounts a USING(strategy_id)
                               WHERE s.status='active'""", conn)
    acc["equity"] = acc["equity"].fillna(acc["capital"])
    acc[["fees", "slippage"]] = acc[["fees", "slippage"]].fillna(0.0)
    eq = pd.read_sql_query("SELECT strategy_id, equity FROM equity ORDER BY strategy_id, ts", conn)
    ct = closed_trades(conn)
    pnl_by = ct.groupby("strategy_id")["pnl"].apply(list).to_dict() if len(ct) else {}
    nfill = dict(conn.execute("SELECT strategy_id, COUNT(*) FROM fills GROUP BY 1").fetchall())
    bt = {r[0]: json.loads(r[1]) for r in conn.execute(
        "SELECT m.strategy_id, m.data FROM metrics m JOIN (SELECT strategy_id, MAX(asof) a FROM metrics "
        "WHERE phase='backtest' GROUP BY 1) x ON m.strategy_id=x.strategy_id AND m.asof=x.a AND m.phase='backtest'")}
    series = {k: g["equity"].to_numpy() for k, g in eq.groupby("strategy_id")}
    out = []
    for r in acc.itertuples():
        e = np.concatenate([[r.capital], series.get(r.strategy_id, np.array([]))])
        rr = metrics._ret(e)
        trades = pnl_by.get(r.strategy_id, [])
        b = bt.get(r.strategy_id, {})
        n = len(e) - 1
        out.append({"strategy_id": r.strategy_id, "kind": r.kind, "family": r.family, "level": r.level,
                    "origin": r.origin, "capital": r.capital, "equity": r.equity, "net_usd": r.equity - r.capital,
                    "net": r.equity / r.capital - 1, "max_dd": metrics.max_drawdown(e), "bars": n,
                    "sharpe": metrics.sharpe(rr) if n >= MIN_BARS_SHARPE else np.nan,
                    "sortino": metrics.sortino(rr) if n >= MIN_BARS_SHARPE else np.nan,
                    "calmar": calmar(e) if n >= MIN_BARS_CALMAR else np.nan,
                    "pf": metrics.profit_factor(trades) if trades else np.nan, "closed": len(trades),
                    "fills": nfill.get(r.strategy_id, 0), "fees": r.fees, "slippage": r.slippage,
                    "halted": bool(r.halted), "bt_net": b.get("net_return"), "bt_dd": b.get("max_drawdown"),
                    "bt_sharpe": b.get("sharpe"), "bt_sortino": b.get("sortino"), "bt_pf": b.get("profit_factor"),
                    "bt_dsr": b.get("dsr")})
    df = pd.DataFrame(out)
    if len(df):
        df = df.sort_values(["net", "strategy_id"], ascending=[False, True]).reset_index(drop=True)
        df["rank"] = np.arange(1, len(df) + 1)
    return df


def total_equity_series(conn) -> pd.Series:
    """Suma kapitału aktywnych portfeli w czasie (przed pierwszym zapisem portfel liczy się kapitałem startowym)."""
    cap = dict(conn.execute("SELECT strategy_id, capital FROM strategies WHERE status='active'").fetchall())
    eq = pd.read_sql_query("SELECT strategy_id, ts, equity FROM equity", conn)
    eq = eq[eq["strategy_id"].isin(cap)]
    if eq.empty:
        return pd.Series(dtype=float)
    w = eq.pivot_table(index="ts", columns="strategy_id", values="equity").sort_index().ffill()
    for sid, c in cap.items():
        w[sid] = w[sid].fillna(c) if sid in w else c
    return w.sum(axis=1)


def open_positions(conn) -> pd.DataFrame:
    px = auditor.last_prices(conn)
    pos = pd.read_sql_query("""SELECT p.strategy_id, s.kind, p.symbol, p.qty, p.avg_price, p.stop, p.opened_ts
                               FROM positions p JOIN strategies s USING(strategy_id)
                               WHERE s.status='active' AND p.qty > 1e-12""", conn)
    if pos.empty:
        return pos.assign(price=[], value=[], upnl=[], uret=[])
    pos["price"] = pos["symbol"].map(px)
    pos["value"] = pos["qty"] * pos["price"]
    pos["upnl"] = (pos["price"] - pos["avg_price"]) * pos["qty"]
    pos["uret"] = pos["price"] / pos["avg_price"] - 1
    return pos.sort_values("value", ascending=False).reset_index(drop=True)


# ============================================================================ widok

def _n(x, d=0, suf=""):
    return "—" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:,.{d}f}{suf}"


def _f(x, d=2):
    return "—" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.{d}f}"


def _ts(t) -> str:
    return "—" if t is None or (isinstance(t, float) and not math.isfinite(t)) else \
        datetime.fromtimestamp(int(t), timezone.utc).strftime("%Y-%m-%d %H:%M")


def _e(x) -> str:
    return html.escape("" if x is None else str(x))


def _table(head: list[str], rows: list[str], cls: str = "") -> str:
    return (f'<div class="tbl"><table class="{cls}"><thead><tr>' + "".join(f"<th>{h}</th>" for h in head) +
            "</tr></thead><tbody>" + ("".join(rows) or f'<tr><td colspan="{len(head)}"><small>brak danych</small>'
                                      '</td></tr>') + "</tbody></table></div>")


def _sec(sid: str, title: str, body: str, wide: bool = False, note: str = "") -> str:
    return (f'<section id="{sid}" class="card{" wide" if wide else ""}"><h2>{title}</h2>{body}'
            + (f'<p class="note">{note}</p>' if note else "") + "</section>")


def line_chart(values, labels=None, w: int = 720, h: int = 180, color: str = "#58a6ff",
               aria: str = "wykres", fmt=lambda v: f"{v:,.0f}") -> str:
    vals = [float(v) for v in values]
    if len(vals) < 2:
        return "<small>za mało danych do wykresu (potrzebne co najmniej 2 punkty)</small>"
    lo, hi = min(vals), max(vals)
    rng = hi - lo or 1.0
    pl, pr, pt, pb = 64, 8, 8, 22
    iw, ih = w - pl - pr, h - pt - pb
    pts = " ".join(f"{pl + i * iw / (len(vals) - 1):.1f},{pt + ih - (v - lo) / rng * ih:.1f}"
                   for i, v in enumerate(vals))
    grid = "".join(f'<line x1="{pl}" x2="{w - pr}" y1="{pt + ih * k / 4:.1f}" y2="{pt + ih * k / 4:.1f}" '
                   f'class="grid"/><text x="{pl - 6}" y="{pt + ih * k / 4 + 4:.1f}" class="ax" text-anchor="end">'
                   f'{_e(fmt(hi - rng * k / 4))}</text>' for k in range(5))
    xl = ""
    if labels is not None and len(labels) == len(vals):
        for i in (0, len(vals) // 2, len(vals) - 1):
            anchor = "start" if i == 0 else "end" if i == len(vals) - 1 else "middle"
            xl += (f'<text x="{pl + i * iw / (len(vals) - 1):.1f}" y="{h - 5}" class="ax" text-anchor="{anchor}">'
                   f'{_e(labels[i])}</text>')
    return (f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-label="{_e(aria)}">{grid}{xl}'
            f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{pts}"/></svg>')


CSS9 = """
header{padding-bottom:0}nav{display:flex;gap:6px;overflow-x:auto;padding:8px 0;scrollbar-width:none}nav a{flex:0 0 auto;color:var(--ink);text-decoration:none;
font-size:13px;padding:6px 10px;border-radius:99px;background:#26313d}nav a:active{background:#30363d}
.tbl{overflow-x:auto;-webkit-overflow-scrolling:touch;max-width:100%}.kpi{display:grid;gap:8px;
grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}.kpi div{background:#0f1419;border-radius:8px;padding:8px 10px}
.kpi b{display:block;font-size:20px}.note{font-size:12px;color:var(--mute);margin:8px 0 0}
svg.chart{max-width:900px;display:block}
.list .item{border-bottom:1px solid #26313d;padding:8px 0;font-size:13px}.list .item:last-child{border:0}
table.rank td:nth-child(2),table.rank th:nth-child(2){position:sticky;left:0;background:var(--card);text-align:left}h3{font-size:14px;margin:12px 0 6px}.grid{stroke:#26313d;stroke-width:1}.ax{fill:var(--mute);font-size:11px}td.l,th.l{text-align:left;white-space:normal;
min-width:160px}.warn{color:var(--warn)}section{scroll-margin-top:100px}
section{scroll-margin-top:120px}
@media (max-width:480px){.kpi b{font-size:17px}header small{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
"""

SECTIONS = [("podsumowanie", "Podsumowanie"), ("wykresy", "Wykresy"), ("glowne", "12 głównych"),
            ("ranking", "Ranking 112"), ("pozycje", "Pozycje otwarte"), ("zamkniete", "Zamknięte"),
            ("koszty", "Koszty"), ("decyzje", "Decyzje AI"), ("modele", "Modele"), ("ulepszenia", "Ulepszenia"),
            ("zrodla", "Źródła danych"), ("bledy", "Błędy"), ("audyt", "Audyt"), ("rynek", "Rynek")]


def build(conn, path: Path) -> Path:
    now = datetime.now(timezone.utc)
    parts: list[str] = []
    ps = portfolios.summary(conn)
    tot, init = ps["equity_total"], ps["initial_total"]
    halt = db.get_control(conn, "halt", "0") == "1"
    au = conn.execute("SELECT ts, ok, checks FROM audit_runs ORDER BY id DESC LIMIT 1").fetchone()
    last_bar = conn.execute("SELECT MAX(ts) FROM bars WHERE interval='1h'").fetchone()[0]
    pt = portfolio_table(conn)
    try:
        from . import service
        hb = service.heartbeat_status(conn)
        soak = service.soak_report(conn)
    except sqlite3.OperationalError:          # baza tylko do odczytu bez tabel usługi
        hb, soak = {"alive": False, "age_s": None, "status": None}, {"status": "nie rozpoczęty"}

    # --- podsumowanie
    if last_bar:
        net = tot - init
        fees = float(pt["fees"].sum()) if len(pt) else 0.0
        slip = float(pt["slippage"].sum()) if len(pt) else 0.0
        mk = ps["by_kind"]
        kpi = "".join(f"<div><small>{k}</small><b class='{c}'>{v}</b></div>" for k, v, c in [
            ("Wartość 112 portfeli", f"{tot:,.0f} $", ""),
            ("Wynik netto", f"{net:+,.0f} $", _cls(net)),
            ("Wynik netto %", _p(tot / init - 1 if init else None), _cls(net)),
            ("Kapitał startowy", f"{init:,.0f} $", ""),
            ("12 głównych", f"{mk['main']['equity']:,.0f} $", _cls(mk["main"]["net"])),
            ("100 laboratorium", f"{mk['lab']['equity']:,.0f} $", _cls(mk["lab"]["net"])),
            ("Prowizje", f"{fees:,.2f} $", ""), ("Poślizg i spread", f"{slip:,.2f} $", "")])
        body = (f'<div class="big">{tot:,.0f} $</div><div class="{_cls(tot - init)}">{_p(tot / init - 1 if init else None)}'
                f' od startu ({init:,.0f} $)</div><div class="kpi" style="margin-top:8px">{kpi}</div>'
                f"<p class='mute'>Aktywne: {ps['active']['main']} głównych + {ps['active']['lab']} laboratorium · "
                f"wycofane (historia zachowana, poza sumą): {ps['retired']['count']}"
                + ("" if ps["ok"] else "<br><b class='neg'>" + _e("; ".join(ps["problems"][:3])) + "</b>") +
                f"<br>Ostatnia świeca: {_ts(last_bar)} UTC · Audyt: "
                f"{'OK' if au and au['ok'] else 'ROZBIEŻNOŚĆ' if au else 'brak'} {_e(au['ts'][:16] if au else '')}"
                f"<br>Handel papierowy: {'<b class=neg>WSTRZYMANY</b>' if halt else 'aktywny'} · Usługa: "
                f"{'działa' if hb['alive'] else '<span class=warn>brak pulsu</span>'}"
                + (f" (puls {hb['age_s']:.0f} s temu)" if hb["age_s"] is not None else "") +
                f" · Test 72 h: {_e(soak['status'])}</p>")
        parts.append(_sec("podsumowanie", "Kapitał symulacyjny", body, wide=True))
    else:
        parts.append(_sec("podsumowanie", "Brak danych", "<small>Baza nie zawiera świec — uruchom "
                          "<code>python -m quant_lab data</code>.</small>", wide=True))

    # --- wykresy historyczne
    ts_ = total_equity_series(conn)
    if len(ts_) >= 2:
        short = ts_.index[-1] - ts_.index[0] < 3 * 86400
        lbl = [_ts(t)[5:16] if short else _ts(t)[:10] for t in ts_.index]
        dd = 1 - ts_ / ts_.cummax()
        body = (line_chart(ts_.to_numpy(), lbl, aria="kapitał 112 portfeli w czasie") +
                "<h3>Obsunięcie łącznego kapitału</h3>" +
                line_chart(-100 * dd.to_numpy(), lbl, color="#f85149", aria="obsunięcie",
                           fmt=lambda v: f"{v:.1f}%"))
        note = f"Handel papierowy od {_ts(ts_.index[0])} UTC, {len(ts_)} punktów godzinowych."
    else:
        body, note = "<small>za mało punktów krzywej kapitału (handel papierowy dopiero ruszył)</small>", ""
    parts.append(_sec("wykresy", "Wykres kapitału (wynik papierowy)", body, wide=True, note=note))

    # --- 12 głównych
    head = ["Portfel", "Wartość $", "Wynik $", "Wynik", "Zrealiz. $", "Niezreal. $", "Maks. DD", "Sharpe",
            "Sortino", "Calmar", "PF", "Prowizje $", "Poślizg $", "Transakcje", "Kapitał"]
    split = pnl_split(conn)
    rows = []
    for r in pt[pt["kind"] == "main"].sort_values("strategy_id").itertuples() if len(pt) else []:
        e = [x[0] for x in conn.execute("SELECT equity FROM equity WHERE strategy_id=? ORDER BY ts DESC LIMIT 500",
                                        (r.strategy_id,))][::-1]
        rows.append(f"<tr><td>{_e(r.strategy_id)}{' <span class=pill>stop</span>' if r.halted else ''}<br>"
                    f"<small>{_e(r.origin)}</small></td><td>{_n(r.equity)}</td><td class='{_cls(r.net_usd)}'>"
                    f"{r.net_usd:+,.0f}</td><td class='{_cls(r.net)}'>{_p(r.net)}</td>"
                    f"<td class='{_cls(split.at[r.strategy_id, 'realized'])}'>{split.at[r.strategy_id, 'realized']:+,.2f}</td>"
                    f"<td class='{_cls(split.at[r.strategy_id, 'unrealized'])}'>{split.at[r.strategy_id, 'unrealized']:+,.2f}</td>"
                    f"<td>{_p(-r.max_dd)}</td>"
                    f"<td>{_f(r.sharpe)}</td><td>{_f(r.sortino)}</td><td>{_f(r.calmar)}</td><td>{_f(r.pf)}</td>"
                    f"<td>{_n(r.fees, 2)}</td><td>{_n(r.slippage, 2)}</td><td>{r.fills}</td>"
                    f"<td class='spark' style='width:90px'>{spark(e, 90, 24, '#3fb950' if r.net >= 0 else '#f85149')}"
                    "</td></tr>")
    parts.append(_sec("glowne", "12 głównych portfeli", _table(head, rows), wide=True,
                      note=f"Sharpe i Sortino od {MIN_BARS_SHARPE} świec, Calmar od {MIN_BARS_CALMAR} świec handlu "
                           "papierowego — przy krótszej historii „—” (wartość byłaby przypadkowa). PF = zyski/straty "
                           "zamkniętych transakcji po prowizjach."))

    # --- ranking 112
    head = ["#", "Portfel", "Wynik", "Wartość $", "Maks. DD", "Sharpe", "Sortino", "Calmar", "PF", "Zamkn.",
            "Typ", "Rodzina", "Poz.", "BT netto", "BT DD", "BT Sharpe", "BT DSR"]
    rows = [f"<tr><td>{r.rank}</td><td>{_e(r.strategy_id)}</td><td class='{_cls(r.net)}'>{_p(r.net)}</td>"
            f"<td>{_n(r.equity)}</td><td>{_p(-r.max_dd)}</td><td>{_f(r.sharpe)}</td><td>{_f(r.sortino)}</td>"
            f"<td>{_f(r.calmar)}</td><td>{_f(r.pf)}</td><td>{r.closed}</td>"
            f"<td>{'główny' if r.kind == 'main' else 'lab'}</td><td>{_e(r.family)}</td><td>L{r.level}</td>"
            f"<td class='{_cls(r.bt_net)}'>{_p(r.bt_net)}</td>"
            f"<td>{_p(-r.bt_dd if r.bt_dd is not None else None)}</td><td>{_f(r.bt_sharpe)}</td>"
            f"<td>{_f(r.bt_dsr)}</td></tr>" for r in pt.itertuples()] if len(pt) else []
    parts.append(_sec("ranking", f"Ranking {len(pt)} portfeli (wynik papierowy)", _table(head, rows, "rank"), wide=True,
                      note="Kolejność według wyniku papierowego netto. Kolumny „BT” to historyczny backtest — "
                           "nie są wynikiem handlu papierowego i nie przesądzają o przyszłości. Awans strategii "
                           "wymaga bramki walidacyjnej etapu 5, nie miejsca w tym rankingu."))

    # --- pozycje otwarte
    op = open_positions(conn)
    head = ["Portfel", "Symbol", "Ilość", "Cena wejścia", "Cena bieżąca", "Wartość $", "Wynik niezreal. $", "Wynik",
            "Stop", "Otwarta"]
    rows = [f"<tr><td>{_e(r.strategy_id)}</td><td>{_e(r.symbol)}</td><td>{r.qty:.6g}</td><td>{_n(r.avg_price, 2)}</td>"
            f"<td>{_n(r.price, 2)}</td><td>{_n(r.value)}</td><td class='{_cls(r.upnl)}'>{_n(r.upnl, 2)}</td>"
            f"<td class='{_cls(r.uret)}'>{_p(r.uret)}</td><td>{_n(r.stop, 2)}</td><td>{_ts(r.opened_ts)}</td></tr>"
            for r in op.head(80).itertuples()]
    agg = op.groupby("symbol")["value"].sum().sort_values(ascending=False) if len(op) else pd.Series(dtype=float)
    note = (f"{len(op)} otwartych pozycji w {op['strategy_id'].nunique() if len(op) else 0} portfelach; "
            f"pokazane 80 największych. Ekspozycja wg instrumentu: "
            + ", ".join(f"{_e(k)} {v:,.0f} $" for k, v in agg.items()))
    parts.append(_sec("pozycje", "Pozycje otwarte", _table(head, rows), wide=True, note=note))

    # --- zamknięte
    ct = closed_trades(conn)
    head = ["Czas", "Portfel", "Symbol", "Ilość", "Wejście", "Wyjście", "Wynik $", "Wynik", "Prowizja $", "Powód"]
    rows = [f"<tr><td>{_ts(r.ts)}</td><td>{_e(r.strategy_id)}</td><td>{_e(r.symbol)}</td><td>{r.qty:.6g}</td>"
            f"<td>{_n(r.entry, 2)}</td><td>{_n(r.price, 2)}</td><td class='{_cls(r.pnl)}'>{_n(r.pnl, 2)}</td>"
            f"<td class='{_cls(r.ret)}'>{_p(r.ret)}</td><td>{_n(r.fee, 2)}</td><td>{_e(r.reason)}</td></tr>"
            for r in ct.sort_values("ts", ascending=False).head(60).itertuples()] if len(ct) else []
    wins = int((ct["pnl"] > 0).sum()) if len(ct) else 0
    note = (f"{len(ct)} zamknięć, zyskownych {wins} ({100 * wins / len(ct):.0f}%), wynik zrealizowany "
            f"{ct['pnl'].sum():+,.2f} $ (po prowizjach wejścia i wyjścia)." if len(ct) else "")
    parts.append(_sec("zamkniete", "Pozycje zamknięte (ostatnie 60)", _table(head, rows), wide=True, note=note))

    # --- koszty
    fl = pd.read_sql_query("SELECT f.strategy_id, s.kind, f.symbol, f.qty*f.price notional, f.fee, f.slippage_cost "
                           "FROM fills f JOIN strategies s USING(strategy_id)", conn)
    rows = []
    for k, g in ([("12 głównych", fl[fl["kind"] == "main"]), ("100 laboratorium", fl[fl["kind"] == "lab"]),
                  ("razem (z wycofanymi)", fl)] if len(fl) else []):
        n_ = g["notional"].sum()
        rows.append(f"<tr><td>{k}</td><td>{len(g)}</td><td>{_n(n_)}</td><td>{_n(g['fee'].sum(), 2)}</td>"
                    f"<td>{_n(g['slippage_cost'].sum(), 2)}</td><td>{_f(1e4 * g['fee'].sum() / n_ if n_ else None, 1)}"
                    f"</td><td>{_f(1e4 * g['slippage_cost'].sum() / n_ if n_ else None, 1)}</td></tr>")
    parts.append(_sec("koszty", "Koszty: prowizje, spread, poślizg",
                      _table(["Grupa", "Wykonania", "Obrót $", "Prowizje $", "Spread + poślizg $", "Prow. bps",
                              "Poślizg bps"], rows),
                      note="Spread i poślizg to koszt względem ceny odniesienia (połowa spreadu + wpływ na cenę) — "
                           "model kosztów laboratorium; porównanie z prawdziwymi księgami L2 w raporcie etapu 2."))

    # --- decyzje AI
    dec = conn.execute("""SELECT d.ts, d.strategy_id, d.symbol, d.action, d.target_weight, d.reason, d.snapshot,
                                 d.model_version FROM decisions d JOIN strategies s USING(strategy_id)
                          WHERE s.kind='main' ORDER BY d.ts DESC, d.strategy_id LIMIT 40""").fetchall()
    items = []
    for d in dec:
        try:
            snap = json.loads(d["snapshot"] or "{}")
        except ValueError:
            snap = {}
        votes = snap.get("agent_votes") or []
        vs = ", ".join(f"{_e(v.get('agent', '?'))}: {_e(v.get('action', '?'))} {v.get('confidence', 0):.2f}"
                       for v in votes[:4])
        inv = "; ".join(_e(x) for v in votes[:1] for x in (v.get("invalidation") or [])[:2])
        act = str(d["action"] or "")
        tw = _p(d["target_weight"], 1) if d["target_weight"] is not None else "—"
        items.append(f"<div class='item'><div><b>{_e(d['strategy_id'])}</b> · {_e(d['symbol'])} · "
                     f"<b class='{'pos' if act.upper() == 'BUY' else 'neg' if act.upper() == 'SELL' else ''}'>"
                     f"{_e(act)}</b> · waga docelowa {tw} <small>{_ts(d['ts'])} UTC</small></div>"
                     f"<div>Uzasadnienie: {_e(d['reason'])}</div>"
                     + (f"<small>Głosy agentów: {vs}</small><br>" if vs else "")
                     + (f"<small>Warunek unieważnienia: {inv}</small><br>" if inv else "")
                     + f"<small>Model: {_e(d['model_version'] or '—')}</small></div>")
    parts.append(_sec("decyzje", "Historia decyzji AI (12 głównych, ostatnie 40)",
                      "<div class='list'>" + ("".join(items) or "<small>brak decyzji</small>") + "</div>", wide=True,
                      note="Pełny zapis informacji z chwili decyzji: <code>python -m quant_lab explain &lt;id&gt;</code>."))

    # --- modele
    try:
        md_ = conn.execute("SELECT ts, name, decision, reason, results FROM ml_decisions ORDER BY id DESC LIMIT 8"
                           ).fetchall()
    except sqlite3.OperationalError:
        md_ = []
    mods = conn.execute("""SELECT m.name, m.version, m.status, m.created_at, m.metrics FROM models m
                           JOIN (SELECT name, MAX(version) v FROM models GROUP BY name) x
                           ON m.name=x.name AND m.version=x.v ORDER BY m.created_at DESC LIMIT 12""").fetchall()
    rows = []
    for m in mods:
        mt = json.loads(m["metrics"] or "{}")
        rows.append(f"<tr><td>{_e(m['name'])}</td><td>v{m['version']}</td><td>{_e(m['status'])}</td>"
                    f"<td>{_f(mt.get('auc'), 3)}</td><td>{_n(mt.get('n_train'))}</td><td>{_e(m['created_at'][:16])}</td></tr>")
    body = _table(["Model", "Wersja", "Stan", "AUC", "Próbki", "Wytrenowany"], rows)
    rows = []
    for m in md_:
        res = json.loads(m["results"] or "{}")
        best = max(res.values(), key=lambda v: v.get("auc") or 0, default={}) if res else {}
        rows.append(f"<tr><td>{_ts(m['ts'])}</td><td>{_e(m['name'])}</td><td>{_e(m['decision'])}</td>"
                    f"<td class='l'>{_e(m['reason'])}</td><td>{_e(best.get('kind', '—'))} {_f(best.get('auc'), 3)}</td></tr>")
    body += "<h3>Champion / challenger</h3>" + _table(["Czas", "Zadanie", "Decyzja", "Powód", "Najlepsze AUC"], rows)
    parts.append(_sec("modele", "Status trenowania modeli", body, wide=True,
                      note="AUC ≈ 0,5 oznacza brak przewagi. Nowy model zastępuje obecny tylko po wygranej w 3 "
                           "rozłącznych oknach (t ≥ 2)."))

    # --- ulepszenia strategii
    pc = conn.execute("SELECT ts, strategy_id, parent_id, operation, field, old_value, new_value, reason "
                      "FROM param_changes ORDER BY id DESC LIMIT 30").fetchall()
    rows = [f"<tr><td>{_e(r['ts'][:16])}</td><td>{_e(r['parent_id'])} → {_e(r['strategy_id'])}</td>"
            f"<td>{_e(r['operation'])}</td><td>{_e(r['field'])}</td><td>{_e(r['old_value'])} → {_e(r['new_value'])}"
            f"</td><td class='l'>{_e(r['reason'])}</td></tr>" for r in pc]
    wk = conn.execute("SELECT week, action, COUNT(*) FROM rankings WHERE week=(SELECT MAX(week) FROM rankings) "
                      "GROUP BY 1, 2").fetchall()
    body = _table(["Czas", "Wersja", "Operacja", "Parametr", "Zmiana", "Powód"], rows)
    if wk:
        body += (f"<p class='mute'>Ranking {_e(wk[0][0])}: " + ", ".join(f"{_e(a)} {n}" for _, a, n in wk) + "</p>")
    try:
        va = conn.execute("""SELECT v.strategy_id, v.passed, v.ts FROM validations v JOIN (SELECT strategy_id,
                             MAX(id) i FROM validations GROUP BY 1) x ON v.id=x.i ORDER BY v.ts DESC LIMIT 15"""
                          ).fetchall()
        if va:
            body += ("<p class='mute'>Bramka walidacyjna (etap 5): " + ", ".join(
                f"{_e(r[0])} {'ZALICZONA' if r[1] else 'odrzucona'}" for r in va) + "</p>")
    except sqlite3.OperationalError:
        pass
    parts.append(_sec("ulepszenia", "Historia ulepszania strategii", body, wide=True,
                      note="Każda zmiana tworzy nową wersję z nowym kapitałem; poprzednik zostaje w historii "
                           "(bez przypisywania mu wyników następcy)."))

    # --- źródła danych
    rows = []
    try:
        for r in conn.execute("SELECT source, category, status, reason, last_ok_at FROM source_status ORDER BY 2, 1"):
            st = r["status"]
            rows.append(f"<tr><td>{_e(r['source'])}</td><td>{_e(r['category'])}</td>"
                        f"<td class='{'pos' if st == 'ok' else 'neg'}'>{'dostępne' if st == 'ok' else 'niedostępne' if st == 'unavailable' else _e(st)}</td>"
                        f"<td>{_e((r['last_ok_at'] or '—')[:16])}</td><td class='l'>{_e(r['reason'])}</td></tr>")
    except sqlite3.OperationalError:
        pass
    from . import service as _svc
    lat = _svc.latency(conn, hours=24)
    for p_, v in sorted(lat["providers"].items()):
        rows.append(f"<tr><td>{_e(p_)}</td><td>świece</td><td class='{'pos' if v['errors'] == 0 else 'warn'}'>"
                    f"{v['requests'] - v['errors']}/{v['requests']} ok</td><td>p50 {_n(v['p50_ms'])} ms</td>"
                    f"<td class='l'>p95 {_n(v['p95_ms'])} ms, maks. {_n(v['max_ms'])} ms (24 h)</td></tr>")
    age = lat["last_bar_close_age_s"]
    parts.append(_sec("zrodla", "Status źródeł danych", _table(["Źródło", "Rodzaj", "Stan", "Ostatnio / opóźnienie",
                                                                  "Przyczyna / szczegóły"], rows), wide=True,
                      note=f"Ostatnia świeca 1h zamknięta {_f(age / 3600 if age is not None else None, 1)} h temu. "
                           "Niedostępne źródła nie są zastępowane żadnymi danymi."))

    # --- błędy
    inc = conn.execute("SELECT ts, kind, severity, cause, resolution, detail FROM incidents ORDER BY id DESC LIMIT 25"
                       ).fetchall()
    rows = [f"<tr><td>{_e(i['ts'][:16])}</td><td>{_e(i['kind'])}</td><td class='{'neg' if i['severity'] == 'high' else 'warn' if i['severity'] == 'medium' else ''}'>"
            f"{_e(i['severity'])}</td><td class='l'>{_e(i['cause'])}<br><small>{_e((i['detail'] or '')[:160])}</small></td>"
            f"<td class='l'>{_e(i['resolution'])}</td></tr>" for i in inc]
    parts.append(_sec("bledy", "Błędy i incydenty (ostatnie 25)",
                      _table(["Czas", "Rodzaj", "Waga", "Przyczyna / szczegóły", "Rozwiązanie"], rows), wide=True))

    # --- audyt
    if au:
        ch = json.loads(au["checks"] or "{}")
        rows = [f"<tr><td>{_e(k)}</td><td class='l'>{_e(json.dumps(v, ensure_ascii=False, default=str)[:200])}</td>"
                f"</tr>" for k, v in ch.items()]
        body = (f"<p>{_e(au['ts'][:19])} UTC — <b class='{'pos' if au['ok'] else 'neg'}'>"
                f"{'bez rozbieżności' if au['ok'] else 'ROZBIEŻNOŚĆ'}</b></p>" + _table(["Kontrola", "Wynik"], rows))
    else:
        body = "<small>audyt jeszcze nie był uruchomiony</small>"
    parts.append(_sec("audyt", "Ostatni audyt", body, wide=True))

    # --- rynek (Crash Risk, okazje, ryzyko manipulacji)
    cr = conn.execute("SELECT * FROM crash_risk ORDER BY ts DESC LIMIT 1").fetchone()
    ms = conn.execute("SELECT * FROM macro_state ORDER BY ts DESC LIMIT 1").fetchone()
    body = (f"{gauge(cr['score'] if cr else None, cr['level'] if cr else '')}<p class='mute'>Reżim: "
            f"{_e(ms['regime']) if ms else '—'}; apetyt na ryzyko "
            + (f"{ms['risk_appetite']:+.2f}" if ms and ms["risk_appetite"] is not None else "—") + "</p>")
    opp = conn.execute("SELECT * FROM opportunities WHERE ts=(SELECT MAX(ts) FROM opportunities) ORDER BY score DESC "
                       "LIMIT 6").fetchall()
    if opp:
        body += "<h3>Okazje</h3>" + _table(["Symbol", "Wynik", "Trafność hist.", "Niepewność"], [
            f"<tr><td>{_e(o['symbol'])}</td><td>{o['score']:.0f}</td><td>"
            + ("—" if o["hist_hit_rate"] is None else f"{100 * o['hist_hit_rate']:.0f}%") +
            f"</td><td>{o['uncertainty']:.2f}</td></tr>" for o in opp]) + "<small>Wynik ≠ prawdopodobieństwo.</small>"
    rs = conn.execute("SELECT * FROM risk_scores WHERE ts=(SELECT MAX(ts) FROM risk_scores) ORDER BY score DESC LIMIT 6"
                      ).fetchall()
    if rs:
        body += "<h3>Ryzyko manipulacji</h3>" + _table(["Symbol", "Ryzyko", "Flagi"], [
            f"<tr><td>{_e(r['symbol'])}</td><td>{r['score']:.0f}</td><td class='l'>"
            f"{_e(', '.join(k for k, v in json.loads(r['flags']).items() if v and v > 0.5))}</td></tr>" for r in rs])
    parts.append(_sec("rynek", "Rynek: Crash Risk, okazje, manipulacje", body,
                      note="Anomalie to przesłanki ryzyka, nie dowód manipulacji."))

    # --- AUDIT V2 pkt 27: moduły, przyczyny strat, prognozy, dane, uczenie, odniesienia, inwestorzy
    from . import dashboard_v2
    parts.extend(dashboard_v2.sections(conn, _sec, _table, _e))

    rep = conn.execute("SELECT day, path FROM reports ORDER BY day DESC LIMIT 1").fetchone()
    nav = "".join(f'<a href="#{a}">{t}</a>' for a, t in SECTIONS + dashboard_v2.SECTIONS_V2)
    doc = f"""<!doctype html><html lang="pl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="color-scheme" content="dark">
<title>AI Quant Lab — pulpit</title><style>{CSS}{CSS9}</style></head>
<body><header><h1>AI Quant Lab <span class="pill">PAPIER</span></h1><small>Aktualizacja {now:%Y-%m-%d %H:%M} UTC ·
kapitał wyłącznie symulacyjny · raport dzienny: {_e(rep['day']) if rep else 'brak'}</small>
<nav aria-label="sekcje">{nav}</nav></header><main>{''.join(parts)}</main></body></html>"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(doc, encoding="utf-8")
    return path


def serve(path: Path, port: int = 8766, bind: str = "127.0.0.1", home=None, rebuild_every_s: float = 60) -> None:
    """Serwuje WYŁĄCZNIE pulpit i /health. Wcześniej (B17) udostępniany był cały katalog roboczy:
    baza laboratorium, kopie zapasowe i logi. Pulpit jest odświeżany z bazy co `rebuild_every_s`."""
    import http.server
    import time as _t
    path = Path(path)
    state = {"built": _t.time()}

    def _rebuild():
        if home is not None and _t.time() - state["built"] >= rebuild_every_s:
            c = db.connect(home.db, readonly=True)
            try:
                build(c, path)
            finally:
                c.close()
            state["built"] = _t.time()

    class Handler(http.server.BaseHTTPRequestHandler):
        def _send(self, code, body: bytes, ctype: str):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802 - nazwa wymagana przez http.server
            route = self.path.split("?", 1)[0]
            if route in ("/", "/" + path.name, "/index.html"):
                try:
                    _rebuild()
                except Exception as e:  # noqa: BLE001 - pokazujemy ostatnią wersję, błąd do logu
                    self.log_error("odświeżenie pulpitu: %s", e)
                self._send(200, path.read_bytes(), "text/html; charset=utf-8")
            elif route == "/health" and home is not None:
                from . import service
                rep = service.health_report(home, require_service=False)
                self._send(200 if rep["ok"] else 503, json.dumps(rep, default=str).encode(), "application/json")
            else:
                self._send(404, b"404", "text/plain; charset=utf-8")

    with http.server.ThreadingHTTPServer((bind, port), Handler) as srv:
        print(f"Dashboard: http://{bind}:{port}/{path.name}")
        srv.serve_forever()
