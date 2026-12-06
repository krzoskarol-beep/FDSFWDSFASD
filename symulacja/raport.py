import json, html
from pathlib import Path
HERE = Path(__file__).resolve().parent
d = json.loads((HERE / "wyniki.json").read_text(encoding="utf-8"))
W = d["wagi"]; C = d["kryteria"]
def panel(scen, rows):
    bw, rh, lw = 260, 26, 230
    out = [f'<section class="panel"><h3>{html.escape(scen)}</h3>']
    wts = W[scen]
    if wts: out.append('<p class="w">' + ", ".join(f"{c} {int(round(w*100))}%" for c, w in zip(C, wts) if w >= .08) + '</p>')
    else: out.append('<p class="w">wagi zupełnie losowe</p>')
    h = rh * len(rows) + 6
    out.append(f'<svg viewBox="0 0 {lw+bw+60} {h}" width="100%" role="img" aria-label="{html.escape(scen)}">')
    for i, r in enumerate(rows):
        y = i * rh + 3; p = r["p_najlepszy"]; w = max(p * bw / .6, 4)
        tip = html.escape(f'{r["model"]} ({r["kaliber"]}, {r["uwaga"]}) | najlepszy w {p*100:.1f}% losowań | w 0,5 pkt od lidera w {r.get("p_blisko_lidera", 0)*100:.0f}% | śr. zadowolenie {r["srednie_zadowolenie"]:.2f}/10 (P10 {r["p10"]:.2f} – P90 {r["p90"]:.2f})')
        top = ' class="top"' if i == 0 else ''
        out.append(f'<g class="row" data-tip="{tip}"><rect x="0" y="{y}" width="{lw+bw+60}" height="{rh}" fill="transparent"/>'
                   f'<text x="{lw-8}" y="{y+17}" text-anchor="end"{top}>{html.escape(r["model"])}</text>'
                   f'<rect x="{lw}" y="{y+5}" width="{w:.1f}" height="{rh-10}" rx="4" class="bar"/>'
                   f'<text x="{lw+w+6:.1f}" y="{y+17}" class="v">{p*100:.0f}%</text></g>')
    out.append('</svg></section>')
    return "".join(out)
rows_tbl = []
for scen, rows in d["wyniki"].items():
    for r in rows:
        rows_tbl.append(f'<tr><td>{html.escape(scen)}</td><td>{html.escape(r["model"])}</td><td>{r["p_najlepszy"]*100:.1f}%</td><td>{r.get("p_blisko_lidera", 0)*100:.0f}%</td><td>{r["srednie_zadowolenie"]:.2f}</td><td>{r["p10"]:.2f}–{r["p90"]:.2f}</td></tr>')
pominiete = "".join(
    f'<li>{html.escape(p["model"])} ({html.escape(p["kaliber"])}) — {html.escape(p["powod"])}</li>'
    for p in d.get("pominiete_niezweryfikowane", []))
page = f'''<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><title>Monte Carlo: który pistolet da najwięcej zadowolenia</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>
:root{{--s:#fff;--t:#191919;--t2:#666;--b:#257de0;--g:#e6e6e6}}
@media (prefers-color-scheme:dark){{:root{{--s:#191919;--t:#efefef;--t2:#9c9c9c;--b:#338ced;--g:#333}}}}
body{{background:var(--s);color:var(--t);font:15px/1.45 system-ui,sans-serif;max-width:1100px;margin:24px auto;padding:0 16px}}
h1{{font-size:22px;margin:0 0 4px}} .lead{{color:var(--t2);margin:0 0 20px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(480px,1fr));gap:20px}}
.panel{{border:1px solid var(--g);border-radius:8px;padding:12px 14px}} h3{{margin:0;font-size:16px}}
.w{{color:var(--t2);font-size:12.5px;margin:2px 0 8px}} svg text{{fill:var(--t);font-size:13px}} svg text.top{{font-weight:700}}
svg text.v{{fill:var(--t2);font-size:12px}} .bar{{fill:var(--b)}} .row:hover .bar{{opacity:.75}}
#tip{{position:fixed;pointer-events:none;background:var(--t);color:var(--s);padding:6px 9px;border-radius:6px;font-size:12.5px;max-width:340px;display:none}}
table{{border-collapse:collapse;width:100%;font-size:13px;margin-top:8px}} td,th{{border-bottom:1px solid var(--g);padding:4px 6px;text-align:left}}
.note{{color:var(--t2);font-size:13px;margin-top:24px}} details{{margin-top:22px}}</style></head><body>
<h1>Który pistolet da Ci najwięcej zadowolenia? Symulacja Monte Carlo</h1>
<p class="lead">Słupek = odsetek z {d["N"]:,} losowań, w których dany model wypadł najlepiej. Ranking obejmuje tylko modele z potwierdzoną ramą i zamkiem ze stali nierdzewnej. Najedź na wiersz, by zobaczyć średnie zadowolenie (0–10), przedział P10–P90 i jak często model był w 0,5 pkt od lidera.</p>
<div class="grid">{"".join(panel(s, r) for s, r in d["wyniki"].items())}</div>
<div class="note"><h3>Jak to działa</h3><ul>
<li>Twarde dane (waga, lufa, magazynek, cena, dostępność) ze źródeł podanych wcześniej w rozmowie. Oceny celności, niezawodności i stylu to szacunki z recenzji i Reddita z niepewnością.</li>
<li>Odrzut liczony z impulsu kalibru (.380 ≈ 0,68 × 9 mm) podzielonego przez masę broni. Noszenie: im lżej i krócej, tym lepiej.</li>
<li>Budżet losowany raz na losowanie (mediana $1,300) i wspólny dla wszystkich modeli — ten sam kupujący porównuje całą listę. W każdym losowaniu zmieniają się też wagi preferencji (rozkład Dirichleta wokół wag scenariusza).</li>
<li>Ryzyko „bubla”: im niższa niezawodność, tym większa szansa na egzemplarz z usterkami (zadowolenie ×0,6).</li>
<li>Materiał to twardy warunek, a nie losowanie: modele bez potwierdzenia, że rama i zamek są ze stali nierdzewnej, są wyłączone z rankingu (lista poniżej) do ręcznej weryfikacji u producenta. Waga PPK/S po korekcie katalogowej: 666 g. Waga S&amp;W 5906 nie miała źródła, więc jest losowana z przedziału.</li>
<li>„W 0,5 pkt od lidera” pokazuje modele praktycznie równie dobre jak zwycięzca — patrz też na P10 (słaby scenariusz), a nie tylko na 1. miejsce.</li>
<li>To model, nie wyrocznia: wynik zależy od przyjętych założeń. Kod: <code>monte_carlo.py</code>.</li></ul>
<h3>Poza rankingiem — do weryfikacji materiału</h3><ul>{pominiete}</ul></div>
<details><summary>Tabela wszystkich wyników</summary><table><tr><th>Scenariusz</th><th>Model</th><th>P(najlepszy)</th><th>P(≤0,5 od lidera)</th><th>Śr. zadowolenie</th><th>P10–P90</th></tr>{"".join(rows_tbl)}</table></details>
<div id="tip"></div><script>
const t=document.getElementById('tip');document.querySelectorAll('.row').forEach(g=>{{
g.addEventListener('mousemove',e=>{{t.textContent=g.dataset.tip;t.style.display='block';t.style.left=Math.min(e.clientX+14,innerWidth-360)+'px';t.style.top=(e.clientY+14)+'px'}});
g.addEventListener('mouseleave',()=>t.style.display='none')}});</script></body></html>'''
(HERE / "raport_monte_carlo.html").write_text(page, encoding="utf-8")
