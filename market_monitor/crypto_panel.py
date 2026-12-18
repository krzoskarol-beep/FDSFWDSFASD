"""Samodzielny raport i podgląd wirtualnych portfeli."""
from html import escape

from .crypto_report import stamp

COLORS = ("#1854cb", "#a54c12", "#087360", "#773aa6", "#c43c59", "#4d6478")
CSS = """
*{box-sizing:border-box}body{margin:0;background:#f2f5f8;color:#182943;font:15px/1.52 system-ui,sans-serif;
font-variant-numeric:tabular-nums}main{max-width:1040px;margin:auto;padding:30px 22px 80px}
header{background:#132d4a;color:white;padding:30px;border-radius:20px}h1{font-size:clamp(25px,4vw,40px);
line-height:1.12;letter-spacing:-.035em;margin:10px 0}h2{font-size:21px;margin:28px 0 10px}
p{margin:8px 0}small,.sub{font-size:13px;color:#53617a}header small{color:#98ebd5;letter-spacing:.12em}
article,section,details{background:white;border:1px solid #dbe2eb;border-radius:14px;padding:16px}
section,details{margin:10px 0}summary{font-weight:650;cursor:pointer}summary::marker{color:#356294}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}article{border-top:4px solid var(--tone)}
strong{font-size:25px;letter-spacing:-.03em;display:block}.gain{color:#07735d}.loss{color:#ad352c}
.line{display:flex;justify-content:space-between;gap:8px}.note{border-left:4px solid #db9546}
code{overflow-wrap:anywhere;font-size:13px}a{color:#174c99}.scroll{overflow:auto}
table{border-collapse:collapse;font-size:14px;width:100%;white-space:nowrap;text-align:right}
th,td{padding:9px 8px;border-bottom:1px solid #e7edf3}th{color:#54657c;font-size:12px}
th:first-child,td:first-child{text-align:left}svg{width:100%;display:block}
.legend{display:flex;gap:15px;font-size:13px;font-weight:700;flex-wrap:wrap}
@media(max-width:730px){main{padding:12px 10px 60px}.grid{grid-template-columns:1fr;gap:8px}
header{padding:21px}article,section,details{padding:13px}strong{font-size:22px}
article .headline{display:flex;justify-content:space-between;align-items:center}}
"""


def doc(title, text, refresh=False):
    meta = '<meta http-equiv="refresh" content="5">' if refresh else ""
    return ('<!doctype html><html lang="pl"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'{meta}<title>{title}</title><style>{CSS}</style><main>{text}</main></html>')


def val(x):
    return f"{x:,.2f}".replace(",", " ").replace(".", ",")


def pct(x):
    return val(x*100) + "%"


def short(u):
    return escape(u[:10] + "…" + u[-4:] if len(u) > 15 else u)


def table(headers, rows):
    head = "".join(f"<th>{v}</th>" for v in headers)
    body = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def cards(results):
    out = '<div class="grid">'
    for r, tone in zip(results, COLORS):
        hit = f'{r["wins"]} z {r["count"]}' if r["count"] else "brak transakcji"
        color = "gain" if r["pnl"] > 0 else "loss" if r["pnl"] < 0 else ""
        out += f'''<article style="--tone:{tone}"><div class="headline"><b>{escape(r["mode"])}</b>
        <strong>{val(r["equity"])} USD</strong></div>
        <div class="{color}"><b>{val(r["pnl"])} USD · {pct(r["roi"])}</b></div>
        <div class="line">Maks. obsunięcie <b>{pct(r["dd"])}</b></div>
        <div class="line">Zyskowne <b>{hit}</b></div>
        <div class="line">Po zamknięciu (szac.) <b>{val(r.get("closeout_equity", r["equity"]))} USD</b></div>
        <div class="line">Odrzucone wejścia <b>{r.get("rejected", 0)}</b></div></article>'''
    return out + "</div>"


def chart(results):
    values = [v for r in results for _, v in r["curve"]]
    lo, hi = min(values)-2, max(values)+2

    def y(v):
        return 24 + 208 * (hi-v)/(hi-lo)

    html = '<section><div class="legend">' + "".join(
        f'<span style="color:{c}">━ {s}</span>' for c, s in zip(COLORS, (escape(r["mode"]) for r in results))) + '</div>'
    html += '<svg viewBox="0 0 660 270" role="img" aria-label="Wartość portfeli w USD w teście">'
    for v in (hi, (lo+hi)/2, lo):
        html += (f'<path stroke="#dde5ef" d="M85 {y(v)}H650"/>'
                 f'<text x="0" y="{y(v)+6}" font-size="18" fill="#435671">{v:,.0f}</text>')
    for r, c in zip(results, COLORS):
        line = " ".join(f'{85+565*i/(len(r["curve"])-1):.1f},{y(v):.1f}'
                        for i, (_, v) in enumerate(r["curve"]))
        html += f'<polyline fill="none" stroke="{c}" stroke-width="2.4" points="{line}"/>'
    return html + ('<text x="85" y="262" font-size="18">Start</text>'
                   '<text x="650" y="262" text-anchor="end" font-size="18">10. dzień</text></svg></section>')


def trades(r):
    if not r["count"]:
        return f'<section>{escape(r["mode"])} · brak zamkniętych transakcji</section>'
    rows = [[stamp(x["start"])[5:], stamp(x["end"])[5:] + (" *" if x["forced"] else ""),
             x["coin"], "LONG" if x["side"] == 1 else "SHORT", short(x["user"]),
             val(x["entry"]), val(x["exit"]), val(x["fees"]), val(x["funding"]), val(x["net"])]
            for x in r["trades"]]
    return (f'<details><summary>{escape(r["mode"])} · {r["count"]} transakcji</summary>' +
            table(["Wejście UTC", "Wyjście UTC", "Rynek", "Kierunek", "Adres", "Cena wej.", "Cena wyj.",
                   "Prowizje", "Funding", "Netto"], rows) +
            "<small>* Zamknięcie na koniec testu. Ceny uwzględniają poślizg.</small></details>")


def contribution(report):
    rows = []
    trades_list = report["results"][1]["trades"]
    for i, user in enumerate(report["leaders"], 1):
        subset = [x for x in trades_list if x["user"] == user]
        long = sum(t["side"] > 0 for t in subset)
        wins = sum(t["net"] > 0 for t in subset)
        pnl = sum(t["net"] for t in subset)
        rows.append([f"{i}. {short(user)}", long, len(subset)-long, f"{wins}/{len(subset)}" if subset else "—",
                     val(pnl), pct(pnl/1000)])
    return ("<h2>Wkład każdego adresu do Top 10</h2><section>" +
            table(["Adres", "LONG", "SHORT", "Wygrane", "Netto w USD", "Zwrot z części"], rows)
            + '<p class="sub">Na każdy adres przypada 1 000 USD z kapitału. Kolejność wynika z rankingu '
            'sprzed testu. Pełne adresy można rozwinąć poniżej.</p></section>')


def render(r):
    n = len(r["leaders"])
    counts = r["counts"]
    body = f'''<header><small>HYPERLIQUID &nbsp; / &nbsp; SYMULACJA</small>
    <h1>Kopiowanie portfeli krypto</h1>BTC · ETH · SOL &nbsp; / &nbsp; LONG i SHORT
    <p>Test od {stamp(r["split"])} do {stamp(r["end"])} UTC</p></header>
    <h2>Wyniki po kosztach</h2><p>Każdy wariant zaczyna z 10 000 USD. Okres testowy trwa 10 dni.</p>'''
    if n < 10:
        body += f'<section class="note">Próg przeszło {n} z 10 wymaganych adresów. Wolne części portfela pozostają w gotówce.</section>'
    if r["results"]:
        body += cards(r["results"]) + chart(r["results"])
        body += '<h2>Koszty i wrażliwość na opóźnienie</h2><section>' + table(
            ["Portfel", "Prowizje", "Poślizg", "Funding ±", "Netto", "Trudniejszy wariant"],
            [[a["mode"], val(a["fees"]), val(a["slip"]), val(a["funding"]), val(a["pnl"]), val(b["pnl"])]
             for a, b in zip(r["results"], r["stress"])]) + '''
            <p class="sub">Kwoty w USD. Trudniejszy wariant dodaje kwadrans opóźnienia
            i podwaja poślizg do 0,10% na stronę. Funding może zwiększyć albo obniżyć wynik.</p></section>'''
        # W tabeli kosztów uwzględniono także nowe strategie.
        body += '<h2>Porównanie z benchmarkami</h2><section>' + table(
            ["Wariant", "Netto (USD)", "Zwrot", "Maks. obsunięcie"],
            [[escape(x["mode"]), val(x["pnl"]), pct(x["roi"]), pct(x["dd"])]
             for x in (*r["results"], *r.get("benchmarks", []))]) + '</section>'
        body += '<h2>Ekspozycja i obrót</h2><section>' + table(
            ["Wariant", "Obrót USD", "Szczyt ekspozycji USD", "Odrzucone wejścia", "Profit factor"],
            [[escape(x["mode"]), val(x.get("turnover", 0)), val(x.get("peak_exposure", 0)),
              x.get("rejected", 0), val(x["profit_factor"]) if x.get("profit_factor") is not None else "—"]
             for x in r["results"]]) + '</section>'
        body += contribution(r)
        body += "".join(trades(x) for x in r["results"])
    evidence = r.get("selection_evidence", {})
    body += '<section class="note"><b>Dobór retrospektywny (nie point-in-time).</b> ' + (
        "Archiwum surowego rankingu zweryfikowane SHA-256." if evidence.get("raw_snapshot_verified")
        else "Brak weryfikowalnego archiwum surowego rankingu dla tej próby.") + '</section>'
    body += f'''<h2>Jak wybrano portfele</h2><section>
    <p>Od {stamp(r["start"])} do {stamp(r["split"])} UTC · 20 dni</p>
    <p>{r["total"]} wpisów w rankingu → {r["pool"]} po filtrze aktywności → {r["sample"]} zbadanych historii
    → {counts.get("active",0)} z możliwymi do odtworzenia wejściami.</p>
    <p class="sub">Osiągnięty limit odpowiedzi · {counts.get("limit",0)}. Niespójne dane · {counts.get("gap",0)}.
    Brak nowych wejść na tych rynkach · {counts.get("empty",0)}.</p>
    <p>Warunki wyboru to co najmniej dwie wygrane i dodatni wynik po odjęciu największego zysku.
    Spełniło je {counts["qualified"]} adresów. Ocena rośnie ze skutecznością i zwrotem po odjęciu najlepszej
    transakcji, a spada z obsunięciem.</p></section>
    <h2>Ranking z okresu wyboru</h2><p>Wyniki kopii na 10 000 USD. Rozwiń pozycję, aby zobaczyć adres i szczegóły.</p>'''
    for i, x in enumerate(r["ranking"], 1):
        flag = " · wybrany" if x["user"] in r["leaders"] else " · spełnia próg" if x["eligible"] else ""
        body += f'''<details><summary>{i}. {short(x["user"])} · {pct(x["roi"])}{flag}</summary>
        <code>{escape(x["user"])}</code>
        <p>Wygrane {x["wins"]}/{x["count"]} · {pct(x["hit"])} · maks. obsunięcie {pct(x["dd"])}</p>
        <p>Netto {val(x["pnl"])} USD · bez najlepszej transakcji {val(x["robust"])} USD</p></details>'''
    body += '''<h2>Założenia i ograniczenia</h2><section class="note">
    <p>To krótka próba historyczna. Bieżąca lista adresów, wartości kont i obroty obejmują okres testu.
    Dobór aktywnych kont po fakcie może zniekształcać wynik. Ranking używa wcześniejszych transakcji.
    Adresy mogą należeć do tej samej osoby.</p>
    <p>Próg obrotu miesięcznego wynosi 50 tys. USD i od 20 do 100 razy wartość konta
    (do obliczeń minimum 1 000 USD). Próbkę wyznacza kolejność skrótów SHA-256 adresów.
    Historia API obejmuje do 10 tys. ostatnich wykonań. Pobieramy wykonania z agregacją czasową.
    W okresie wyboru odrzucamy odpowiedzi z 2 000 wykonań. Starsze operacje mogą być niewidoczne.</p>
    <p>Każdy okres zaczyna się bez pozycji. Kopiujemy zmiany kierunku, pomijając zwiększenia
    i częściowe redukcje. Po co najmniej minucie stosujemy otwarcie najbliższej świecy 15 min.
    Zmiany wewnątrz jednego przedziału są łączone. Na końcu zamykamy pozycje po ostatniej cenie zamknięcia.
    Obsunięcia między pomiarami mogą być większe.</p>
    <p>Lider i wariant 5+ mają po 2 000 USD na instrument. Top 10 ma po 200 USD na adres i instrument,
    bez kompensowania przeciwnych kierunków. Wariant 5+ wymaga co najmniej pięciu zgodnych pozycji
    na tym samym rynku i przewagi nad przeciwną stroną. Po utracie przewagi zamyka pozycję.
    Top 3 i Top 5 dzielą 2 000 USD na instrument odpowiednio przez 3 i 5, a Zgodność 3+
    wymaga trzech zgodnych adresów oraz przewagi. Jeśli brakuje adresów, udziały pozostają w gotówce.
    Nowe wejścia nie mogą przekraczać kapitału dostępnego po oszacowaniu kosztów wyjścia.
    To limit wejścia, nie model giełdowej likwidacji; ekspozycja może później wzrosnąć.</p>
    <p>Prowizja 0,045% i poślizg 0,05% na stronę. Rozliczenie godzinowe według historycznych stawek
    i ceny otwarcia zamiast ceny wyroczni. Brak kopiowania dźwigni i wielkości oryginalnych pozycji,
    podatków, modelu likwidacji i udziału w zysku. Traktujemy 1 USDC jako 1 USD.</p>
    <a href="https://stats-data.hyperliquid.xyz/Mainnet/leaderboard">Lista adresów</a> ·
    <a href="https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint">Dane API</a> ·
    <a href="https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees">Prowizje</a> ·
    <a href="https://hyperliquid.gitbook.io/hyperliquid-docs/trading/funding">Finansowanie</a></section>'''
    return doc("Kopiowanie portfeli krypto", body)


def render_stream(s):
    body = f'''<header><small>WEBSOCKET / SYMULACJA</small><h1>{escape(s["status"])}</h1>
    <p>{stamp(s["time"])} UTC · {len(s["leaders"])} adresów · przerwy {s["gaps"]}</p></header>
    <h2>Wycena sesji od {stamp(s["start"])} UTC</h2>
    <p>Stan początkowy jest punktem odniesienia. Uwzględniamy tylko kolejne zmiany.
    Wejścia i wyjścia używają bid/ask z dodatkowym poślizgiem; głębokość nie jest modelowana. Wycena po zamknięciu odejmuje szacowane koszty wyjścia. Po przerwie wyniki nie są ciągłą próbą;
    restart zachowuje księgę, a stare pozycje są zamykane przy pierwszej świeżej wycenie po rozliczeniu zaległego fundingu.</p>'''
    if s.get("stale"):
        last = s.get("last_good")
        body += '<section class="note"><b>Nieaktualna wycena.</b> ' + (
            "Ostatni pełny pomiar: " + stamp(last) + " UTC." if last is not None else "Brak pełnej wyceny.") + '</section>'
    if "restarts" in s:
        body += f'<section>Wznowienia: {s["restarts"]} · funding rozliczono do {stamp(s["funding_through"])} UTC. Cena fundingu: otwarcie świecy 15 min, nie oracle.</section>'
    if "observed_ms" in s:
        span = s.get("elapsed_ms", 0)
        coverage = s["observed_ms"]/span if span else 0
        body += f'<section>Potwierdzony czas ciągłych wycen (diagnostyczny): {val(s["observed_ms"]/3600000)} h · {pct(coverage)} czasu od startu. Brakujące przedziały bez interpolacji.</section>'
    if s.get("gap_log"):
        body += '<h2>Przerwy w danych</h2><section>' + table(
            ["Początek (ostatnia wycena)", "Wykryto", "Koniec", "Powód"],
            [[stamp(g["start"]), stamp(g["detected"]), stamp(g["end"]) if g["end"] is not None else "trwa",
              escape(g["reason"])] for g in s["gap_log"]]) + '</section>'
    body += cards(s["books"])
    body += '<h2>Koszty poniesione (w tym otwarte pozycje)</h2><section>' + table(
        ["Portfel", "Prowizje", "Spread + poślizg", "Funding ±", "Szac. koszt wyjścia"],
        [[escape(b["mode"]), val(b["fees"]), val(b["slip"]), val(b["funding"]),
          val(b.get("estimated_exit_cost", 0))] for b in s["books"]]) + '</section>'
    for book in s["books"]:
        body += f'<h2>{book["mode"]} · otwarte pozycje</h2>'
        body += '<section>' + (table(["Rynek", "Kierunek", "Adres", "Cena", "Funding"],
            [[p["coin"], "LONG" if p["side"]>0 else "SHORT", short(p["user"]), val(p["entry"]),
              val(p["funding"])] for p in book["open"]]) if book["open"] else "Brak") + '</section>'
        body += trades(book)
    return doc("Obserwacja krypto", body, s["status"] != "Zatrzymano")

