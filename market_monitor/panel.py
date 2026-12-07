"""Panel wyników: jeden samodzielny plik HTML (bez zewnętrznych skryptów) z konta papierowego i backtestu swing."""
from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path

from . import db, killswitch
from .rules import ACTIVE_VARIANT

CSS = """
.viz-root{color-scheme:light;--surface-1:#ffffff;--surface-2:#f6f6f4;--text-primary:#191919;--text-secondary:#666666;
--grid:#e4e4e0;--series-1:#257de0;--series-2:#f47230;--series-3:#00b894;--good:#008a17;--critical:#d42f2f;}
@media (prefers-color-scheme: dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;
--surface-1:#191919;--surface-2:#222222;--text-primary:#efefef;--text-secondary:#9c9c9c;--grid:#333333;
--series-1:#338ced;--series-2:#e76624;--series-3:#00a888;--good:#0aac23;--critical:#eb6263;}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--surface-1:#191919;--surface-2:#222222;--text-primary:#efefef;
--text-secondary:#9c9c9c;--grid:#333333;--series-1:#338ced;--series-2:#e76624;--series-3:#00a888;--good:#0aac23;--critical:#eb6263;}
body{margin:0}
.viz-root{background:var(--surface-1);color:var(--text-primary);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;
min-height:100vh;padding:28px 20px 48px;box-sizing:border-box}
.wrap{max-width:1040px;margin:0 auto}
h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:36px 0 8px}
.muted{color:var(--text-secondary);font-size:13px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:20px}
.tile{background:var(--surface-2);border-radius:10px;padding:14px 16px}
.tile .k{font-size:12px;color:var(--text-secondary)}.tile .v{font-size:24px;font-weight:600;font-variant-numeric:tabular-nums}
.tile .s{font-size:12px;color:var(--text-secondary)}
.badge{display:inline-block;font-size:12px;font-weight:600;padding:2px 8px;border-radius:99px;border:1px solid currentColor}
.ok{color:var(--good)}.bad{color:var(--critical)}
table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums;margin-top:8px}
th,td{padding:6px 8px;border-bottom:1px solid var(--grid);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}th{color:var(--text-secondary);font-weight:500}
.scroll{overflow-x:auto}
.legend{display:flex;gap:18px;flex-wrap:wrap;font-size:13px;margin:8px 0}
.legend span::before{content:"";display:inline-block;width:14px;height:3px;border-radius:2px;margin-right:6px;
vertical-align:middle;background:var(--c)}
.chart{position:relative}.chart svg{width:100%;height:auto;display:block}
.tip{position:absolute;pointer-events:none;background:var(--surface-1);border:1px solid var(--grid);border-radius:8px;
padding:8px 10px;font-size:12px;box-shadow:0 4px 14px rgba(0,0,0,.12);display:none;white-space:nowrap}
.tip b{font-variant-numeric:tabular-nums}
.note{background:var(--surface-2);border-radius:10px;padding:12px 16px;font-size:13px;margin-top:12px}
"""

JS = """
(function(){
const d=JSON.parse(document.getElementById('eq-data').textContent);
const svg=document.getElementById('eq');const tip=document.getElementById('tip');
const W=1000,H=360,L=64,R=110,T=14,B=30;const n=d.dates.length;if(!n)return;
const all=d.series.flatMap(s=>s.values.filter(v=>v!=null));const lo=Math.min(...all),hi=Math.max(...all);
const x=i=>L+(W-L-R)*i/(n-1),y=v=>T+(H-T-B)*(1-(v-lo)/(hi-lo||1));
const ns='http://www.w3.org/2000/svg';const el=(t,a)=>{const e=document.createElementNS(ns,t);for(const k in a)e.setAttribute(k,a[k]);return e};
const step=Math.pow(10,Math.floor(Math.log10((hi-lo)/4)));const tick=[1,2,5,10].map(m=>m*step).find(s=>(hi-lo)/s<=6);
for(let v=Math.ceil(lo/tick)*tick;v<=hi;v+=tick){svg.appendChild(el('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),stroke:'var(--grid)','stroke-width':1}));
const t=el('text',{x:L-8,y:y(v)+4,'text-anchor':'end','font-size':11,fill:'var(--text-secondary)'});t.textContent=Math.round(v/1000)+' tys.';svg.appendChild(t);}
let lastYear=null;d.dates.forEach((s,i)=>{const yr=s.slice(0,4);if(yr!==lastYear&&s.slice(5,7)==='01'){lastYear=yr;
const t=el('text',{x:x(i),y:H-8,'text-anchor':'middle','font-size':11,fill:'var(--text-secondary)'});t.textContent=yr;svg.appendChild(t);}});
if(d.split_index!=null){svg.appendChild(el('line',{x1:x(d.split_index),x2:x(d.split_index),y1:T,y2:H-B,stroke:'var(--text-secondary)','stroke-dasharray':'4 4','stroke-width':1}));
const t=el('text',{x:x(d.split_index)+6,y:T+12,'font-size':11,fill:'var(--text-secondary)'});t.textContent='sprawdzian →';svg.appendChild(t);}
d.series.forEach(s=>{let p='';s.values.forEach((v,i)=>{if(v==null)return;p+=(p?'L':'M')+x(i).toFixed(1)+','+y(v).toFixed(1)});
svg.appendChild(el('path',{d:p,fill:'none',stroke:s.color,'stroke-width':2,'stroke-linejoin':'round'}));
let li=n-1;while(li>0&&s.values[li]==null)li--;const t=el('text',{x:W-R+8,y:y(s.values[li])+4,'font-size':12,fill:'var(--text-primary)'});
t.textContent=s.short;svg.appendChild(t);});
const cross=el('line',{y1:T,y2:H-B,stroke:'var(--text-secondary)','stroke-width':1,visibility:'hidden'});svg.appendChild(cross);
const dots=d.series.map(s=>{const c=el('circle',{r:4,fill:s.color,stroke:'var(--surface-1)','stroke-width':2,visibility:'hidden'});svg.appendChild(c);return c});
const hit=el('rect',{x:L,y:T,width:W-L-R,height:H-T-B,fill:'transparent'});svg.appendChild(hit);
const fmt=v=>v==null?'—':Math.round(v).toLocaleString('pl-PL')+' zł';
function move(ev){const r=svg.getBoundingClientRect();const px=(ev.clientX-r.left)*W/r.width;
const i=Math.max(0,Math.min(n-1,Math.round((px-L)/(W-L-R)*(n-1))));cross.setAttribute('x1',x(i));cross.setAttribute('x2',x(i));cross.setAttribute('visibility','visible');
d.series.forEach((s,k)=>{const v=s.values[i];if(v==null){dots[k].setAttribute('visibility','hidden');return}
dots[k].setAttribute('cx',x(i));dots[k].setAttribute('cy',y(v));dots[k].setAttribute('visibility','visible')});
tip.innerHTML='<div class="muted">'+d.dates[i]+'</div>'+d.series.map(s=>'<div><span style="color:'+s.color+'">●</span> '+s.name+': <b>'+fmt(s.values[i])+'</b></div>').join('');
tip.style.display='block';const left=(ev.clientX-r.left)+16;tip.style.left=(left+tip.offsetWidth>r.width?left-tip.offsetWidth-32:left)+'px';tip.style.top='10px';}
hit.addEventListener('pointermove',move);hit.addEventListener('pointerleave',()=>{tip.style.display='none';cross.setAttribute('visibility','hidden');dots.forEach(c=>c.setAttribute('visibility','hidden'))});
})();
"""


def _e(v) -> str:
    return html.escape(str(v))


def _pct(v, signed=True) -> str:
    if v is None:
        return "—"
    return f"{v:+.1f}%" if signed else f"{v:.1f}%"


def _num(v, fmt=".2f") -> str:
    return "—" if v is None else format(v, fmt)


def _account(conn) -> dict:
    bal = db.balance(conn)
    rows = conn.execute(
        """SELECT o.id, o.created, o.symbol, o.qty, o.status, o.variant, o.note,
                  (SELECT COALESCE(SUM(amount),0) FROM ledger l WHERE l.order_id=o.id) AS pnl
           FROM orders o ORDER BY o.id DESC LIMIT 30"""
    ).fetchall()
    ks = killswitch.state(conn)
    closed = [r for r in rows if r["status"] == "closed"]
    return {"balance": bal, "orders": rows, "ks": ks, "closed": len(closed),
            "wins": sum(1 for r in closed if r["pnl"] > 0)}


def _swing_book(conn) -> str:
    from . import learn, swing_live

    st = swing_live.status(conn)
    ks = st["kill"]
    pos_rows = "".join(
        f"<tr><td>{_e(sym)}</td><td>{_e(p['trade']['entry_date'])}</td><td>{p['trade']['qty']}</td>"
        f"<td>{p['trade']['entry']:.2f}</td><td>{p['stop']:.2f}</td>"
        f"<td>{'sprzedaż na otwarciu' if p.get('exit_next_open') else 'trzymaj'}</td></tr>"
        for sym, p in st["positions"].items()
    ) or "<tr><td colspan='6' class='muted'>Brak otwartych pozycji.</td></tr>"
    pend = ", ".join(_e(p["symbol"]) for p in st["pending"]) or "brak"
    tr_rows = "".join(
        f"<tr><td>{_e(t['symbol'])}</td><td>{_e(t['entry_date'])} → {_e(t['exit_date'])}</td>"
        f"<td>{_e(t['reason'])}</td><td class='{'ok' if t['pnl_pln'] > 0 else 'bad'}'>{t['pnl_pln']:+.2f} zł</td>"
        f"<td>{_num(t['r_multiple'], '+.2f')}R</td></tr>"
        for t in reversed(st["trades"][-15:])
    ) or "<tr><td colspan='5' class='muted'>Jeszcze żadna pozycja swing się nie zamknęła.</td></tr>"
    logs = "".join(
        f"<tr><td>{_e(l['ts'][:16].replace('T', ' '))}</td><td>{_e(l['strategy'])}</td><td>{_e(l['kind'])}</td>"
        f"<td>{_e(l['old'])} → {_e(l['new'])}</td><td style='white-space:normal;text-align:left'>{_e(l['reason'])}</td></tr>"
        for l in learn.history(conn, 12)
    ) or "<tr><td colspan='5' class='muted'>Uczenie jeszcze się nie odbyło (raz w tygodniu, w piątek wieczorem).</td></tr>"
    pnl = st["equity"] - swing_live.SWING_CAPITAL
    return f"""
<div class="tiles">
<div class="tile"><div class="k">Kapitał swing (osobna pula)</div><div class="v">{st['equity']:,.2f} zł</div>
<div class="s">{pnl:+,.2f} zł od startu, stan na {_e(st['equity_day'] or '—')}</div></div>
<div class="tile"><div class="k">Wariant i ryzyko</div><div class="v" style="font-size:17px">{_e(st['variant'])}</div>
<div class="s">mnożnik ryzyka {st['risk_mult']:.2f} (1% kapitału × mnożnik)</div></div>
<div class="tile"><div class="k">Wyłącznik swing</div>
<div class="v"><span class="badge {'bad' if ks.halted else 'ok'}">{'✕ zatrzymany' if ks.halted else '✓ aktywny handel'}</span></div>
<div class="s">obsunięcie {ks.drawdown_pct:.1f}% (limit {swing_live.SWING_KILL_DD_PCT:.0f}%), straty z rzędu {ks.losing_streak}</div></div>
<div class="tile"><div class="k">Kupno na następnym otwarciu</div><div class="v" style="font-size:17px">{pend}</div>
<div class="s">decyzja zapisana przed otwarciem sesji</div></div>
</div>
<div class="scroll"><table><tr><th>pozycja</th><th>od</th><th>akcje</th><th>wejście</th><th>stop</th><th>plan</th></tr>{pos_rows}</table></div>
<div class="scroll"><table><tr><th>zamknięta</th><th>okres</th><th>powód</th><th>wynik</th><th>R</th></tr>{tr_rows}</table></div>
<h2>Dziennik uczenia się</h2>
<p class="muted">System sam zmienia tylko trzy rzeczy: wariant z ustalonej listy i metodę prognozy (raz w tygodniu,
z progiem zmiany) oraz wielkość ryzyka (z wyników do przodu). Reguł stopów i limitów strat nie zmienia.</p>
<div class="scroll"><table><tr><th>kiedy (UTC)</th><th>strategia</th><th>co</th><th>zmiana</th><th>uzasadnienie</th></tr>{logs}</table></div>
"""


def _forecast_section(conn) -> str:
    import math

    from . import forecast

    forecast.ensure_schema(conn)
    ranker = forecast.active_ranker(conn)
    last = conn.execute("SELECT MAX(asof) AS a FROM predictions WHERE ranker=?", (ranker,)).fetchone()["a"]
    if not last:
        return "<p class='muted'>Brak prognoz. Uruchom: <code>python -m market_monitor predict --portfel</code></p>"
    rows = conn.execute("SELECT symbol, score, rank FROM predictions WHERE asof=? AND ranker=? ORDER BY rank LIMIT 10",
                        (last, ranker)).fetchall()
    pred_rows = "".join(
        f"<tr><td>{r['rank']}. {_e(r['symbol'])}</td><td>{r['score']:+.3f}</td>"
        f"<td>{(math.expm1(r['score']) * 100 if ranker == 'momentum' else float('nan')):+.0f}%</td></tr>"
        for r in rows)
    board = forecast.live_scoreboard(conn)
    live = "; ".join(f"{k}: {v['n']} rozliczonych, IC {v['ic_mean']:+.3f}, piątka vs lista "
                     f"{v['top_excess_mean'] * 100:+.1f} pkt proc." for k, v in board.items()) \
        or "jeszcze żadna prognoza nie jest rozliczona (wynik po 20 sesjach)"
    ev = db.get_setting(conn, "forecast_eval")
    reason = json.loads(ev).get("reason", "") if ev else "uczenie jeszcze nie oceniło metod"
    st = forecast.book_status(conn)
    hold = ", ".join(_e(s) for s in st["holdings"]) or "brak"
    pend = ", ".join(_e(s) for s in (st["pending"] or {}).get("target", [])) or "brak"
    return f"""
<p class="muted">Ranking na 20 sesji z {_e(last)}: czy spółka wypadnie lepiej niż średnia listy (nie czy rynek wzrośnie).
Metoda: <b>{_e(ranker)}</b>. {_e(reason)}.</p>
<div class="tiles">
<div class="tile"><div class="k">Portfel prognoz (osobna pula)</div><div class="v">{st['equity']:,.2f} zł</div>
<div class="s">{st['equity'] - forecast.BOOK_CAPITAL:+,.2f} zł od startu; piątka wymieniana co 20 sesji</div></div>
<div class="tile"><div class="k">Trzyma</div><div class="v" style="font-size:17px">{hold}</div>
<div class="s">kupno na następnym otwarciu: {pend}</div></div>
<div class="tile"><div class="k">Trafność na żywo</div><div class="v" style="font-size:15px">{_e(live)}</div></div>
</div>
<div class="scroll"><table><tr><th>prognoza</th><th>ocena</th><th>zwrot 12-1 mies.</th></tr>{pred_rows}</table></div>
"""


def _swing_section(payload: dict | None) -> tuple[str, str]:
    if not payload:
        return ("<p class='muted'>Brak wyników backtestu swing. Uruchom: "
                "<code>python -m market_monitor swing-backtest --zapisz paper-trading/swing-backtest.json</code></p>", "")
    eq, spy, ew = payload["equity"], payload.get("benchmark_spy_pln", {}), payload.get("benchmark_equal_weight_pln", {})
    dates = sorted(eq)
    split_idx = next((i for i, d in enumerate(dates) if d > payload["split"]), None)
    data = {
        "dates": dates,
        "split_index": split_idx,
        "series": [
            {"name": f"Strategia swing ({payload['best']})", "short": "strategia", "color": "var(--series-1)",
             "values": [eq.get(d) for d in dates]},
            {"name": "SPY kup i trzymaj (w PLN)", "short": "SPY", "color": "var(--series-2)",
             "values": [spy.get(d) for d in dates]},
            {"name": "Te same spółki po równo, kup i trzymaj", "short": "te same spółki", "color": "var(--series-3)",
             "values": [ew.get(d) for d in dates]},
        ],
    }
    legend = "".join(f"<span style='--c:{s['color']}'>{_e(s['name'])}</span>" for s in data["series"])
    rows = []
    for v in payload["variants"]:
        i, o = v["in_sample"], v["out_of_sample"]
        mark = " ★" if v["config"]["name"] == payload["best"] else ""
        rows.append(
            f"<tr><td>{_e(v['config']['name'])}{mark}</td>"
            f"<td>{_pct(i['cagr_pct'])}</td><td>{_pct(i['max_dd_pct'], False)}</td><td>{i['trades']}</td>"
            f"<td>{_num(i['expectancy_r'], '+.2f')}R</td><td>{_num(i['profit_factor'])}</td>"
            f"<td>{_pct(o['cagr_pct'])}</td><td>{_pct(o['max_dd_pct'], False)}</td><td>{o['trades']}</td>"
            f"<td>{_num(o['expectancy_r'], '+.2f')}R</td><td>{_num(o['profit_factor'])}</td></tr>"
        )
    best = next(v for v in payload["variants"] if v["config"]["name"] == payload["best"])
    o = best["out_of_sample"]
    body = f"""
<p class="muted">{len(payload['symbols'])} spółek z GPW i USA, {payload['start']} – {payload['end']}.
Próba (wybór wariantu) do {payload['split']}, sprawdzian po tej dacie. Start 10 000 zł, koszty i kurs USD/PLN wliczone.
Linia przerywana oddziela próbę od sprawdzianu.</p>
<div class="legend">{legend}</div>
<div class="chart"><svg id="eq" viewBox="0 0 1000 360" role="img"
aria-label="Kapitał strategii swing na tle SPY i tych samych spółek kupionych po równo"></svg><div class="tip" id="tip"></div></div>
<script type="application/json" id="eq-data">{json.dumps(data)}</script>
<div class="scroll"><table>
<tr><th>wariant</th><th colspan="5" style="text-align:center">PRÓBA</th><th colspan="5" style="text-align:center">SPRAWDZIAN</th></tr>
<tr><th></th><th>CAGR</th><th>obsunięcie</th><th>n</th><th>EV</th><th>PF</th><th>CAGR</th><th>obsunięcie</th><th>n</th><th>EV</th><th>PF</th></tr>
{''.join(rows)}</table></div>
<p class="muted">★ wariant wybrany na próbie (najlepszy stosunek CAGR do obsunięcia). Sprawdzian najlepszego: CAGR {_pct(o['cagr_pct'])},
obsunięcie {_pct(o['max_dd_pct'], False)}; SPY w PLN {_pct(o.get('bench_cagr_pct'))}, obsunięcie {_pct(o.get('bench_dd_pct'), False)}.</p>
"""
    return body, JS


def render(conn, swing_json: Path | None = None) -> str:
    acc = _account(conn)
    payload = json.loads(swing_json.read_text(encoding="utf-8")) if swing_json and swing_json.exists() else None
    swing_html, js = _swing_section(payload)
    ks = acc["ks"]
    pnl = acc["balance"] - db.START_CAPITAL
    order_rows = "".join(
        f"<tr><td>#{r['id']} {_e(r['symbol'])}</td><td>{_e(r['created'][:16].replace('T', ' '))}</td><td>{r['qty']}</td>"
        f"<td>{_e(r['status'])}</td><td class='{'ok' if r['pnl'] > 0 else 'bad' if r['pnl'] < 0 else ''}'>"
        f"{r['pnl']:+.2f} zł</td><td>{_e(r['variant'] or '—')}</td></tr>"
        for r in acc["orders"]
    ) or "<tr><td colspan='6' class='muted'>Brak zleceń.</td></tr>"
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"""<!DOCTYPE html>
<html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Panel papierowego tradingu</title><style>{CSS}</style></head>
<body><div class="viz-root"><div class="wrap">
<h1>Panel papierowego tradingu</h1>
<div class="muted">Stan na {now}. Papierowy trening, bez prawdziwych zleceń. To nie jest porada inwestycyjna.</div>
<div class="tiles">
<div class="tile"><div class="k">Saldo konta</div><div class="v">{acc['balance']:,.2f} zł</div>
<div class="s">{pnl:+,.2f} zł od startu (10 000 zł)</div></div>
<div class="tile"><div class="k">Zamknięte transakcje</div><div class="v">{acc['closed']}</div>
<div class="s">wygrane: {acc['wins']}</div></div>
<div class="tile"><div class="k">Wyłącznik bezpieczeństwa</div>
<div class="v"><span class="badge {'bad' if ks.halted else 'ok'}">{'✕ zatrzymany' if ks.halted else '✓ aktywny handel'}</span></div>
<div class="s">obsunięcie {ks.drawdown_pct:.1f}% (limit 8%), straty z rzędu {ks.losing_streak} (limit 6)</div></div>
<div class="tile"><div class="k">Aktywny wariant dzienny</div><div class="v" style="font-size:17px">{_e(db.get_setting(conn, "orb_variant", ACTIVE_VARIANT))}</div>
<div class="s">gra jednodniowa na wybicie z otwarcia</div></div>
</div>
<h2>Konto gry jednodniowej: ostatnie zlecenia</h2>
<div class="scroll"><table><tr><th>zlecenie</th><th>decyzja (UTC)</th><th>akcje</th><th>status</th><th>wynik</th><th>wariant</th></tr>
{order_rows}</table></div>
<h2>Prognozy: co kupić na 20 sesji</h2>
{_forecast_section(conn)}
<h2>Portfel swing (papierowo, od 7.12.2026)</h2>
{_swing_book(conn)}
<h2>Backtest strategii swing (świece dzienne)</h2>
{swing_html}
<div class="note"><b>Jak czytać.</b> Lista spółek to dzisiejsza lista obserwowanych, więc historia jest zawyżona:
nie ma w niej spółek, które przez te lata upadły albo straciły na znaczeniu. Dlatego uczciwym punktem
odniesienia jest zielona linia (te same spółki kupione po równo), a nie sam SPY. Strategia gra o mniejsze
obsunięcia; jeśli zwykłe trzymanie tych samych spółek daje więcej, to strategia nie ma przewagi w wyborze momentu.</div>
</div></div>
<script>{js}</script>
</body></html>
"""


def write(conn, output: Path, swing_json: Path | None) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render(conn, swing_json), encoding="utf-8")
    return output
