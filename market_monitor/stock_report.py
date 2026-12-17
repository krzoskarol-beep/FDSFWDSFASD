"""Samodzielny raport HTML. Rozwijane wyniki i odsyłacze do dokumentów źródłowych."""
from html import escape

from .stock_copy import CAPITAL, COST, DURATION, HOUSE_DELAY, EXPIRY


def pct(x):
    return f"{100*x:.2f}%".replace(".", ",")


def usd(x):
    return f"{x:,.0f}".replace(",", " ") + " USD"


def label(x):
    return {"CEO": "Zakupy prezesów", "Dyrektorzy": "Zakupy członków rad"}.get(x, x)


def chart(row, base):
    top = max(1, *row["curve"], *base["curve"])
    def line(values, color):
        step = max(1, len(values)//550)
        points = " ".join(f"{i*680/(len(values)-1):.1f},{216-v/top*203:.1f}"
                          for i,v in enumerate(values) if not i % step or i == len(values)-1)
        return f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5"/>'
    return (f'<svg viewBox="0 0 680 222" role="img" aria-label="Zmiana wartości dwóch portfeli">'
            '<path d="M0 14H680M0 64H680M0 114H680M0 164H680M0 215H680" stroke="#32506a"/>'
            +line(base["curve"], "#a8bdff")+line(row["curve"], "#6be2bb")+'</svg>')


def note(row):
    flags = []
    if row["missing"]:
        flags.append(f'bez ceny {row["missing"]}/{row["attempts"]}')
    if row["kind"] == "13f" and row["reports"] < 1 + 4 * round(len(row["curve"])/252):
        flags.append("przerwy w raportach")
    if row["kind"] == "house":
        flags.append("wybrane zakupy gospodarstwa")
    if row["kind"] == "form4":
        flags.append("zbiorczo, 57 symboli")
    return " · ".join(flags)


def drill(row):
    title = escape(label(row["name"]))
    desc = (f'{row["reports"]} dokumentów · {row["count"]} zamknięć · {row["wins"]} zyskownych'
            f' · średnio {pct(row["exposure"])} kapitału w pozycjach')
    if row["periods"]:
        desc += (f". Przewaga nad SPY w {row['beat_periods']} z {row['periods']} okresów"
                 " między zmianami koszyka, w tym okresy brzegowe")
    trades = []
    for t in reversed(row["trades"]):
        trades.append(f"""<li><b>{escape(t['ticker'])}</b> {t['entry']} → {t['exit']}
        <strong>{usd(t['pnl'])}</strong><br><small>Data źródłowa {t['reference']} ·
        <a href="{escape(t['source'],quote=True)}">złożono {t['filed']}</a> ·
        w modelu dostępne {t['available']} {escape(t['owners'])}</small></li>""")
    missing = ", ".join(f"{d} · {t[1:]}" for d,t,_ in row["dropped"])
    msg = f"<p>Gotówka z powodu braku mapowania lub ceny (CUSIP) — {escape(missing)}</p>" if missing else ""
    return (f"<details><summary>{title} · {row['count']} zamknięć</summary>"
            f"<p>{desc}. Pominięto {row['skipped']} sygnałów z powodu zajętej pozycji lub limitu.</p>"
            f"{msg}<ol>{''.join(trades)}</ol></details>")


def block(window):
    base = window["spy"]
    rows = window["results"]
    full = [r for r in rows if r["kind"]=="13f" and not note(r)]
    caption = ""
    if full:
        lead = full[0]
        caption = f"""<section><small>Najwyższy wynik wśród pełnych serii 13F</small>
        <h2>{escape(lead['name'])}</h2><div class="legend"><b>{usd(lead['value'])}</b>
        <span>SPY {usd(base['value'])}</span></div>
        {chart(lead,base)}<div class="dates"><span>{window['start']}</span><span>{window['end']}</span></div>
        <p>Największy spadek od szczytu wyniósł {pct(lead['drawdown'])} dla tej strategii
        i {pct(base['drawdown'])} dla SPY.</p></section>"""
    result = []
    for r in sorted([*rows,base], key=lambda x:-x["value"]):
        flag = "" if r is base else escape(note(r))
        stress = "—" if r is base else pct(r["stress"])
        cls = "benchmark" if r is base else ""
        result.append(f"""<tr class="{cls}"><td>{escape(label(r['name']))}<small>{flag}</small></td>
        <td data-k="Średnio rocznie">{pct(r['cagr'])}</td><td data-k="Saldo">{usd(r['value'])}</td>
        <td data-k="Spadek od szczytu">{pct(r['drawdown'])}</td><td data-k="Trudniejszy wariant">{stress}</td></tr>""")
    return f"""<article id="y{window['years']}"><h2>{window['years']} lat · {window['start']} – {window['end']}</h2>
    {caption}<p>Wariant trudniejszy przesuwa sygnały o pięć sesji i podwaja koszty. Podano roczne tempo wzrostu.
    Szare dopiski wskazują ograniczenia. Zakupy osób i skład portfela 13F to różne reguły.</p>
    <table><thead><tr><th>Strategia</th><th>Rocznie</th><th>Saldo</th><th>Maks. spadek</th><th>Trudniejszy</th></tr></thead>
    <tbody>{''.join(result)}</tbody></table><h3>Transakcje i źródła</h3>
    <p>Rozwiń nazwę, aby sprawdzić daty, wyniki netto po kosztach i dokumenty.</p>
    {''.join(drill(x) for x in rows)}</article>"""


def render(windows):
    return """<!doctype html><html lang="pl"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Akcje USA | Kopiowanie po publikacji</title>
<style>
*{box-sizing:border-box}body{background:#f0f3f5;color:#162b39;font:16px/1.48 system-ui;margin:auto;max-width:970px;padding:22px}
header{margin-top:14px;color:#186150;letter-spacing:2px;font-size:12px;font-weight:750}
h1,h2{line-height:1.15;letter-spacing:-.03em}h1{font-size:clamp(28px,5vw,44px);margin:14px 0}
article{padding-top:8px;margin:18px 0 32px}h2{font-size:clamp(21px,3vw,30px)}
p,small{color:#465d6b}p{font-size:15px}a{color:#106959}nav{display:flex;gap:9px;flex-wrap:wrap}
nav a{background:#d7e8e3;text-decoration:none;padding:8px 17px;border-radius:25px;font-weight:650}
section{background:#112a3d;color:white;padding:24px;border-radius:18px}section h2{margin:6px 0 12px}
section p,section small,.dates{color:#c5d5df}section p{margin-bottom:0}.legend,.dates{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap}
.legend{color:#a8bdff;font-weight:650}.legend b{color:#6be2bb}svg{display:block;width:100%;margin-top:10px}.dates{font-size:13px}
table{width:100%;font-size:15px;background:white;border-collapse:collapse;font-variant-numeric:tabular-nums}
td,th{padding:12px;text-align:right;border-bottom:1px solid #dde5e9}td:first-child,th:first-child{text-align:left;font-weight:650}
td small{font-weight:400;display:block}th{background:#dfe8ed}.benchmark{background:#d7e8e3;font-weight:700}
details{padding:12px;background:white;margin:6px 0;border-radius:8px}summary{cursor:pointer;font-weight:650}
ol{padding-left:5px;list-style:none;max-height:440px;overflow:auto}li{border-top:1px solid #ddd;font-size:14px;padding:11px 0}
strong{float:right}footer{padding:10px 18px;background:white;border-radius:14px}footer li{font-size:15px}
@media(max-width:710px){body{padding:13px}section{padding:15px}thead{display:none}table,tbody,td,tr{display:block}
td{display:flex;justify-content:space-between;padding:4px 12px;border:0}td:before{content:attr(data-k);color:#536877}
tr{padding:10px 0;border-bottom:4px solid #eff3f5}td:first-child{display:block;font-size:17px}strong{float:none;display:block}}
</style><header>MONITOR RYNKU  /  USA  /  SYMULACJA</header>
<h1>Kogo opłacało się kopiować?</h1>""" + f"""
<p>Kapitał początkowy {usd(CAPITAL)} na każdy wariant. Wyniki w USD po kosztach i z dywidendami,
bez podatku. Są to wyniki modelu kopiowania wybranych pozycji. Faktyczne stopy zwrotu inwestorów mogą się różnić.</p>
<nav><a href="#y5">5 lat</a><a href="#y10">10 lat</a><a href="#metoda">Jak liczymy</a></nav>
{''.join(block(w) for w in windows)}
<footer id="metoda"><h2>Jak liczymy</h2>
<p>Zakup i sprzedaż po skorygowanym kursie zamknięcia. Koszt {pct(COST)} po każdej stronie.
Ułamkowe akcje, bez dźwigni, odsetek i podatku. Rocznie oznacza składaną stopę wzrostu (CAGR).
Obsunięcie mierzymy po zamknięciach sesji. SPY kupujemy na początku i sprzedajemy na końcu.</p>
<p><a href="https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets">SEC 13F</a> ·
W pierwszej sesji po dacie złożenia raportu inwestujemy po ⅓ w trzy największe ujawnione pozycje
według wartości, w tym ETF i ADR, bez opcji. Na starcie używamy ostatniego znanego składu.
Po zmianie raportu zamykamy i odtwarzamy koszyk, również dla powtórzonych symboli.
Po {EXPIRY} dniach bez aktualizacji wychodzimy na najbliższej sesji. Brak ceny lub identyfikacji w tabeli
wejściowej zostawia daną część w gotówce. Może to zniekształcać wynik zwłaszcza przy wycofaniu akcji z giełdy.</p>
<p><a href="https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets">SEC Form 4</a> ·
Zakupy P od 10 tys. USD na pojedynczy wiersz. Grupa CEO ma pierwszeństwo przed członkami rad.
Wejście od następnej sesji po złożeniu. Dane obejmują też transakcje prywatne.</p>
<p><a href="https://disclosures-clerk.house.gov/FinancialDisclosure">Izba Reprezentantów USA</a> ·
Dla wybranych osób uwzględniamy raportowane zakupy akcji [ST], również małżonka i akcje z wykonania opcji.
Bez zakupu samych opcji. Nie znamy godziny i dnia umieszczenia każdego pliku w sieci.
Dodajemy do daty złożenia {HOUSE_DELAY} dni buforu, potem czekamy do następnej sesji.
Starsze skany i wpisy bez jednoznacznego oznaczenia pominięto.</p>
<p>Obie strategie zakupowe obejmują wybrane dziś 57 symboli, co faworyzuje spółki nadal notowane.
Kupujemy za maksymalnie 20% kapitału, do pięciu różnych pozycji. Wyjście po {DURATION} sesjach lub na końcu badania.
Nie naśladujemy sprzedaży. Do pierwszego sygnału trzymamy gotówkę, także przed objęciem mandatu.
Data źródłowa oznacza koniec kwartału lub datę transakcji. Ceny pochodzą z Yahoo Finance.</p>
<p>Wybrano inwestorów po fakcie. Okres pięcioletni zawiera się w dziesięcioletnim. Te wyniki
nie dowodzą, że strategia powtórzy przewagę. Raport nie składa zleceń.</p></footer></html>"""
