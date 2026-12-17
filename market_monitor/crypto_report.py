"""Samodzielny raport, również do otwarcia na telefonie."""
from datetime import datetime, timezone
from html import escape

from .crypto_replay import CASH, TICKET, FEE, SLIP, SHARE, DELAY


def stamp(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M")


def money(value):
    return f"{value:+.2f} USD".replace(".", ",")


def card(user, result, label):
    tag = escape(user)
    head = f"<summary><b>{tag[:9]}…{tag[-5:]}</b><span>{escape(label)}</span>"
    body = f"<code>{tag}</code>"
    if result is None:
        return f"<details>{head}</summary>{body}</details>"
    n = result["closed"]
    pnl = result["pnl"]
    css = "up" if pnl > 0 else "down" if pnl < 0 else ""
    head += f'<strong class="{css}">{money(pnl)}</strong></summary>'
    body += (f"<p>Saldo z wyceną {result['equity']:.2f} USD · zamknięte {n} · zyskowne {result['wins']}"
             f" · maks. obsunięcie {result['drawdown']:.2%}</p>")
    if "last" in result:
        body += (f"<p>{stamp(result['first'])} – {stamp(result['last'])} UTC · "
                 f"próbek {result['count']} · luk ponad 30 min {result['gaps']}</p>")
    for c, pos in result["open"].items():
        body += f"<p>Otwarta {escape(c)} od {stamp(pos['time'])} po {pos['entry']:.4f} USD</p>"
    for tr in reversed(result["trades"]):
        body += (f"<p><b>{escape(tr['coin'])} · {money(tr['pnl'])}</b><br>"
                 f"{stamp(tr['time'])} → {stamp(tr['exit_time'])} UTC<br>"
                 f"{tr['entry']:.4f} → {tr['exit']:.4f} USD · udział {tr['profit_share']:.2f} USD</p>")
    return f"<details>{head}{body}</details>"


def render(report):
    group = report["group"]
    tested = {u: v["history"] for u, v in group.items() if "history" in v}
    active = [u for u, x in tested.items() if x["closed"] or x["open"]]
    n = sum(x["closed"] for x in tested.values())
    wins = sum(x["wins"] for x in tested.values())
    invested = CASH * len(active)
    pnl = sum(tested[u]["pnl"] for u in active)
    rate = f"{pnl / invested:+.2%}".replace(".", ",") if invested else ""
    summary = (f"Łącznie {money(pnl)} ({rate}) na {invested:.0f} USD w symulacjach z wejściem."
               if active else "Brak transakcji do porównania.")
    answer = ("Za mało danych do oceny powtarzalności." if all(x["closed"] < 20 for x in tested.values())
              else "Wynik historyczny wymaga potwierdzenia na nowych danych.")
    html = f"""<!doctype html><html lang="pl"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kopiowanie portfeli | Monitor rynku</title>
<style>
*{{box-sizing:border-box}}body{{font:16px/1.5 system-ui;background:#101821;color:#f3f6fa;margin:auto;max-width:850px;padding:22px}}
header,b,.up{{color:#64e0c2}}header{{font-size:13px;letter-spacing:1px}}h1{{font-size:clamp(25px,5vw,38px);line-height:1.14;margin:18px 0}}
h2{{font-size:21px;margin:28px 0 10px}}p,span,code{{color:#c0cddd;font-size:14px}}code{{overflow-wrap:anywhere}}
section{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}}div,details{{background:#1b2836;border-radius:10px;padding:14px;margin-bottom:6px}}
div b{{display:block;font-size:24px}}div{{font-size:13px}}.down{{color:#ffaba5}}summary::before{{content:"+";position:absolute;right:0;color:#a6bacb}}details[open] summary::before{{content:"−"}}summary{{position:relative;padding-right:21px;cursor:pointer;display:grid;align-items:center;gap:8px;grid-template-columns:1fr 2fr auto}}
details[open] summary{{margin-bottom:12px}}aside b{{color:#f9ce7b}}aside{{border-left:3px solid #f9c66c;padding:8px 14px;margin:12px 0;background:#242932}}
@media(max-width:570px){{body{{padding:14px}}summary{{grid-template-columns:1fr auto}}span{{grid-column:1/-1;grid-row:2}}div{{padding:10px}}}}
</style><header>MONITOR RYNKU · SYMULACJA · USD</header>
<h1>Kopiowanie portfeli kryptowalutowych</h1>
<p>Hyperliquid · BTC, ETH, SOL · raport z {stamp(report['exported'])} UTC</p>
<section><div><b>{len(group)}</b>badanych portfeli</div><div><b>{len(active)}</b>z wejściem</div>
<div><b>{wins}/{n}</b>zyskownych zamknięć</div></section>
<aside><b>{summary}</b><br>{answer} Każdy portfel ma własne {CASH:.0f} USD.</aside>
<h2>Odtworzenie historii</h2><p>{stamp(report['start'])} – {stamp(report['end'])} UTC.
Wybrano portfele po poznaniu wyników. Rozwiń wiersz, aby zobaczyć adres i transakcje.</p>"""
    for user in sorted(active, key=lambda u: -tested[u]["pnl"]):
        x = tested[user]
        label = f"Zamknięte {x['closed']} · otwarte {len(x['open'])}"
        if "month" in group[user]:
            label += f" · lider 1 mies. {group[user]['month']:+.1%}"
        html += card(user, x, label)
    html += (f"<h2>Obserwacja po wyborze</h2><p>Grupa ustalona {stamp(report['created'])} UTC. "
             "Pierwsza próbka wyznacza punkt startowy. Raport pokazuje stan w chwili zapisu.</p>")
    if not report["watch"]:
        html += "<aside>Brak portfeli do obserwacji.</aside>"
    for user in report["watch"]:
        x = report["observations"].get(user)
        label = "Brak danych" if not x else f"Próbek {x['count']} · zamknięte {x['closed']}"
        if user in report["errors"]:
            label = "Błąd odczytu · " + report["errors"][user]
        elif x and report["exported"] - x["last"] > 1_800_000:
            label += " · dane historyczne"
        html += card(user, x, label)
    html += f"<h2>Pozostałe portfele</h2><p>Bez wejścia {len(tested)-len(active)} · błędy lub niepełne dane {len(group)-len(tested)}</p>"
    for user, row in group.items():
        if user not in active:
            html += card(user, None, row.get("error", "Brak nowego wejścia long"))
    return html + f"""<h2>Założenia</h2>
<p>Tylko kierunek long, bez dźwigni. Jedno wejście za {TICKET:.0f} USD na symbol.
Prowizja {FEE:.1%} i poślizg {SLIP:.1%} w każdą stronę, dodatkowo {SHARE:.0%} od zysku z każdej zamkniętej pozycji.
To założenia modelu. Otwarta pozycja jest wyceniona bez kosztu przyszłego wyjścia.</p>
<p>Historia używa cen otwarcia świec 15 min po co najmniej {DELAY//1000} s od sygnału.
Obserwacja używa cen środkowych po odczycie pozycji. Pomija ruchy między pomiarami.
Obsunięcie na zamknięciach świec lub w chwilach pomiarów. Bez finansowania kontraktów i podatków.
Zwrot lidera obejmuje także inne instrumenty i kierunki. Wyniki nie są bezpośrednio porównywalne.</p></html>"""
