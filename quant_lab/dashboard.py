"""Dashboard (rozdz. 39): jeden plik HTML bez zależności zewnętrznych, czytelny na telefonie.

`python -m quant_lab dashboard` zapisuje plik; `python -m quant_lab serve` serwuje go lokalnie (tylko odczyt).
"""
from __future__ import annotations

import html
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import db, portfolios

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
    return "—" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{100 * x:+.{d}f}%"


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


def build(conn, path: Path) -> Path:
    now = datetime.now(timezone.utc)
    acc = pd.read_sql_query("SELECT a.*, s.kind, s.family, s.status, s.level, s.origin FROM accounts a JOIN strategies s "
                            "USING(strategy_id)", conn)
    parts = []
    # podsumowanie
    # tylko aktywne portfele (12 + 100 = 672 000 USD); wycofane mają osobny wiersz (B15)
    ps = portfolios.summary(conn)
    tot, init = ps["equity_total"], ps["initial_total"]
    halt = db.get_control(conn, "halt", "0") == "1"
    au = conn.execute("SELECT ts, ok FROM audit_runs ORDER BY id DESC LIMIT 1").fetchone()
    last_bar = conn.execute("SELECT MAX(ts) FROM bars WHERE interval='1h'").fetchone()[0]
    parts.append(f"""<section class="card"><h2>Kapitał symulacyjny</h2><div class="big">{tot:,.0f} $</div>
<div class="{_cls(tot - init)}">{_p(tot / init - 1 if init else None)} od startu ({init:,.0f} $)</div>
<p class="mute">Aktywne: {ps['active']['main']} głównych + {ps['active']['lab']} laboratorium ·
wycofane (historia zachowana, poza sumą): {ps['retired']['count']}
{'' if ps['ok'] else '<br><b class="neg">' + html.escape('; '.join(ps['problems'][:3])) + '</b>'}</p>
<p class="mute">Ostatnia świeca: {datetime.fromtimestamp(last_bar, timezone.utc):%Y-%m-%d %H:%M} UTC<br>
Audyt: {'OK' if au and au['ok'] else 'ROZBIEŻNOŚĆ' if au else 'brak'} {au['ts'] if au else ''}<br>
Handel papierowy: {'<b class="neg">WSTRZYMANY</b>' if halt else 'aktywny'}</p></section>""" if last_bar else
                 "<section class='card'><h2>Brak danych</h2></section>")
    cr = conn.execute("SELECT * FROM crash_risk ORDER BY ts DESC LIMIT 1").fetchone()
    ms = conn.execute("SELECT * FROM macro_state ORDER BY ts DESC LIMIT 1").fetchone()
    parts.append(f"""<section class="card"><h2>Crash Risk</h2>{gauge(cr['score'] if cr else None, cr['level'] if cr else '')}
<p class="mute">Reżim: {html.escape(ms['regime']) if ms else '—'}; apetyt na ryzyko
{f"{ms['risk_appetite']:+.2f}" if ms and ms['risk_appetite'] is not None else '—'}</p></section>""")
    # 12 głównych portfeli
    rows = []
    for r in acc[acc["kind"] == "main"].sort_values("strategy_id").itertuples():
        e = pd.read_sql_query("SELECT equity FROM equity WHERE strategy_id=? ORDER BY ts", conn,
                              params=[r.strategy_id])["equity"].tolist()
        ret = r.equity / r.initial - 1
        rows.append(f"<tr><td>{r.strategy_id}<br><small>{html.escape(r.origin or '')}</small></td>"
                    f"<td>{r.equity:,.0f}</td><td class='{_cls(ret)}'>{_p(ret)}</td><td class='spark' style='width:90px'>"
                    f"{spark(e[-500:], 90, 24, '#3fb950' if ret >= 0 else '#f85149')}</td></tr>")
    parts.append("<section class='card wide'><h2>12 głównych portfeli</h2><table><tr><th>Portfel</th><th>Wartość $</th>"
                 "<th>Wynik</th><th class='spark'>Kapitał</th></tr>" + "".join(rows) + "</table></section>")
    # laboratorium
    lab = acc[(acc["kind"] == "lab") & (acc["status"] == "active")].copy()
    if len(lab):
        lab["ret"] = lab["equity"] / lab["initial"] - 1
        fam = lab.groupby("family")["ret"].agg(["mean", "max", "count"]).sort_values("mean", ascending=False)
        top = lab.sort_values("ret", ascending=False)
        tr = "".join(f"<tr><td>{r.strategy_id}</td><td>{r.family}</td><td>L{r.level}</td><td class='{_cls(r.ret)}'>"
                     f"{_p(r.ret)}</td></tr>" for r in pd.concat([top.head(8), top.tail(4)]).itertuples())
        parts.append("<section class='card'><h2>Laboratorium — najlepsze i najgorsze</h2><table><tr><th>Strategia</th>"
                     "<th>Rodzina</th><th>Poziom</th><th>Wynik</th></tr>" + tr + "</table></section>")
        fr = "".join(f"<tr><td>{f}</td><td class='{_cls(x['mean'])}'>{_p(x['mean'])}</td><td>{_p(x['max'])}</td>"
                     f"<td>{int(x['count'])}</td></tr>" for f, x in fam.iterrows())
        parts.append("<section class='card'><h2>Rodziny strategii</h2><table><tr><th>Rodzina</th><th>Średnio</th>"
                     "<th>Najlepsza</th><th>N</th></tr>" + fr + "</table></section>")
    opp = conn.execute("SELECT * FROM opportunities WHERE ts=(SELECT MAX(ts) FROM opportunities) ORDER BY score DESC "
                       "LIMIT 6").fetchall()
    if opp:
        orow = "".join(f"<tr><td>{o['symbol']}</td><td>{o['score']:.0f}</td><td>"
                       f"{'—' if o['hist_hit_rate'] is None else f'{100 * o['hist_hit_rate']:.0f}%'}</td>"
                       f"<td>{o['uncertainty']:.2f}</td></tr>" for o in opp)
        parts.append("<section class='card'><h2>Okazje (Opportunity Score)</h2><table><tr><th>Symbol</th><th>Wynik</th>"
                     "<th>Trafność hist.</th><th>Niepewność</th></tr>" + orow + "</table><small>Wynik ≠ prawdopodobieństwo."
                     "</small></section>")
    rs = conn.execute("SELECT * FROM risk_scores WHERE ts=(SELECT MAX(ts) FROM risk_scores) ORDER BY score DESC LIMIT 6"
                      ).fetchall()
    if rs:
        rrow = "".join(f"<tr><td>{r['symbol']}</td><td>{r['score']:.0f}</td><td style='text-align:left'>"
                       f"{html.escape(', '.join(k for k, v in json.loads(r['flags']).items() if v and v > 0.5))}</td></tr>"
                       for r in rs)
        parts.append("<section class='card'><h2>Ryzyko manipulacji</h2><table><tr><th>Symbol</th><th>Ryzyko</th>"
                     "<th>Flagi</th></tr>" + rrow + "</table></section>")
    inc = conn.execute("SELECT ts, kind, severity FROM incidents ORDER BY id DESC LIMIT 6").fetchall()
    parts.append("<section class='card'><h2>Incydenty</h2><table>" + "".join(
        f"<tr><td>{i['ts'][:16]}</td><td>{i['kind']}</td><td>{i['severity']}</td></tr>" for i in inc) +
        "</table></section>" if inc else "<section class='card'><h2>Incydenty</h2><small>brak</small></section>")
    rep = conn.execute("SELECT day, path FROM reports ORDER BY day DESC LIMIT 1").fetchone()
    parts.append(f"<section class='card'><h2>Raport dzienny</h2><p>{rep['day'] if rep else 'brak'}</p>"
                 f"<small>{html.escape(Path(rep['path']).name) if rep else ''}</small></section>")
    doc = f"""<!doctype html><html lang="pl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>AI Quant Lab</title><style>{CSS}</style></head>
<body><header><h1>AI Quant Lab <span class="pill">PAPIER</span></h1><small>Aktualizacja {now:%Y-%m-%d %H:%M} UTC ·
kapitał wyłącznie symulacyjny</small></header><main>{''.join(parts)}</main></body></html>"""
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
