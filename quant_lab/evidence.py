"""Dowody działania z rzeczywistej bazy laboratorium (rozdz. 39).

Każda sekcja to zapytanie SQL wykonane na bazie i jego wynik — bez opisów „na słowo”. Jeżeli baza nie
zawiera danego rodzaju zapisu, sekcja mówi to wprost („BRAK”), zamiast cokolwiek uzupełniać.
"""
from __future__ import annotations

import json
import platform
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import auditor, db

CHECKS: list[tuple[str, str, str]] = [
    ("Rzeczywiste ceny: świece wg źródła i interwału",
     "SELECT symbol, interval, source, COUNT(*) n, datetime(MIN(ts),'unixepoch') od, datetime(MAX(ts),'unixepoch') do "
     "FROM bars GROUP BY 1,2,3 ORDER BY 1,2,3", "bars"),
    ("Dziennik pobrań (dostawcy, odmowy, opóźnienia)",
     "SELECT provider, status, COUNT(*) n, ROUND(AVG(latency_ms)) avg_ms FROM fetch_log GROUP BY 1,2 ORDER BY 1,2",
     "fetch"),
    ("Dane WebSocket: liczba wiadomości",
     "SELECT provider, COUNT(*) n, MIN(received_at) od, MAX(received_at) do FROM ws_messages GROUP BY 1", "ws"),
    ("Dane WebSocket: przykładowe surowe wiadomości",
     "SELECT provider, received_at, substr(payload,1,220) payload FROM ws_messages ORDER BY id DESC LIMIT 3", "ws"),
    ("Świece 1m zbudowane z transakcji WebSocket",
     "SELECT symbol, COUNT(*) n, datetime(MAX(ts),'unixepoch') ostatnia FROM bars WHERE substr(source,1,3)='ws_' GROUP BY 1",
     "ws"),
    ("Księga zleceń (migawki)",
     "SELECT source, symbol, COUNT(*) n, ROUND(AVG((ask-bid)/((ask+bid)/2)*1e4),2) spread_bps, "
     "ROUND(AVG(bid_depth_usd)) bid_depth_1pct FROM book_snapshots GROUP BY 1,2", "book"),
    ("Instrumenty pochodne (funding, open interest)",
     "SELECT source, symbol, COUNT(*) n, AVG(funding_rate) funding, MAX(open_interest) oi FROM derivatives "
     "GROUP BY 1,2", "deriv"),
    ("Portfele: 100 wariantów badawczych i 12 głównych",
     "SELECT kind, status, COUNT(*) n, SUM(capital) kapital FROM strategies GROUP BY 1,2", "strat"),
    ("Rodziny wariantów badawczych (aktywne)",
     "SELECT family, COUNT(*) n, MIN(slot) od, MAX(slot) do FROM strategies WHERE kind='lab' AND status='active' "
     "GROUP BY 1 ORDER BY 3", "strat"),
    ("Zapisy w bazie: decyzje, zlecenia, wykonania",
     "SELECT (SELECT COUNT(*) FROM decisions) decyzje, (SELECT COUNT(*) FROM orders) zlecenia, "
     "(SELECT COUNT(*) FROM fills) wykonania, (SELECT COUNT(*) FROM equity) wyceny", "fills"),
    ("Symulowane kupna i sprzedaże wg powodu (stop, trailing, ochrona zysku)",
     "SELECT side, reason, COUNT(*) n, SUM(partial) czesciowe, ROUND(SUM(fee),2) prowizje FROM fills "
     "GROUP BY 1,2 ORDER BY 3 DESC", "fills"),
    ("Poprawność prowizji (10 pb od wartości) — 5 ostatnich wykonań",
     "SELECT fill_id, symbol, side, qty, price, fee, ROUND(qty*price*0.001,10) oczekiwana, "
     "ABS(fee-qty*price*0.001) < 1e-6 zgodna FROM fills ORDER BY seq DESC LIMIT 5", "fills"),
    ("Częściowe wykonania (limit udziału w wolumenie)",
     "SELECT strategy_id, symbol, datetime(ts,'unixepoch') t, qty, price FROM fills WHERE partial=1 LIMIT 5", "fills"),
    ("Trailing stop: pozycje z aktualizowanym stopem",
     "SELECT strategy_id, symbol, ROUND(avg_price,4) avg, ROUND(trail_high,4) maks, ROUND(stop,4) stop "
     "FROM positions WHERE trail_high IS NOT NULL LIMIT 8", "pos"),
    ("Reakcja na spadki: Crash Risk i zdarzenia ochrony zysku",
     "SELECT (SELECT MAX(score) FROM crash_risk) max_crash, (SELECT COUNT(*) FROM crash_risk WHERE score>=61) "
     "godzin_blokady, (SELECT COUNT(*) FROM protection_events) zdarzenia_ochrony, "
     "(SELECT COUNT(*) FROM fills WHERE reason IN ('stop','trailing_stop')) wyjscia_stop", "risk"),
    ("Modele ML (wersje, walidacja, wycofania)",
     "SELECT name, version, status, substr(metrics,1,120) metryki FROM models ORDER BY created_at DESC LIMIT 10",
     "models"),
    ("Backtesty: zapisane metryki",
     "SELECT phase, COUNT(DISTINCT strategy_id) strategie, datetime(MAX(asof),'unixepoch') stan_na FROM metrics "
     "GROUP BY 1", "bt"),
    ("Ranking i ewolucja", "SELECT week, action, COUNT(*) n FROM rankings GROUP BY 1,2 ORDER BY 1,2", "evo"),
    ("Poziomy gotowości", "SELECT level, COUNT(*) n FROM strategies GROUP BY 1 ORDER BY 1", "ready"),
    ("Audyt godzinny", "SELECT ts, ok, ROUND(duration_ms) ms FROM audit_runs ORDER BY id DESC LIMIT 5", "audit"),
    ("Incydenty (awarie, restart, odzysk)", "SELECT kind, severity, COUNT(*) n, MAX(ts) ostatni FROM incidents "
     "GROUP BY 1,2 ORDER BY 4 DESC", "inc"),
    ("Raporty dzienne", "SELECT day, created_at, sha256 FROM reports ORDER BY day DESC LIMIT 5", "rep"),
    ("Kopie zapasowe", "SELECT ts, status, substr(detail,1,200) d FROM health WHERE component='backup' "
     "ORDER BY id DESC LIMIT 3", "bk"),
    ("Wiadomości z oficjalnych źródeł", "SELECT source, category, COUNT(*) n, MAX(published_at) ostatnia FROM news "
     "GROUP BY 1,2 ORDER BY 3 DESC LIMIT 15", "news"),
]


def _table(rows: list[sqlite3.Row]) -> list[str]:
    if not rows:
        return ["BRAK zapisów."]
    cols = rows[0].keys()
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        out.append("| " + " | ".join("" if r[c] is None else str(r[c]).replace("|", "/")[:220] for c in cols) + " |")
    return out


def export(conn, out: Path, title: str = "Dowody działania") -> Path:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    L = [f"# {title}", "", f"Wygenerowano {now} na podstawie bazy `{db.get_meta(conn, 'db_path', 'lab.sqlite')}`. "
         f"Python {sys.version.split()[0]}, {platform.platform()}.", "",
         "Każda tabela to wynik zapytania SQL na bazie laboratorium (zapytanie podane nad tabelą).", ""]
    for name, sql, _ in CHECKS:
        try:
            rows = conn.execute(sql).fetchall()
        except sqlite3.Error as e:
            rows, err = [], str(e)
            L += [f"## {name}", "", f"`{sql}`", "", f"BŁĄD ZAPYTANIA: {err}", ""]
            continue
        L += [f"## {name}", "", f"`{sql}`", "", *_table(rows), ""]
    chain = auditor.check_chain(conn)
    n = conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0]
    L += ["## Łańcuch skrótów dziennika wykonań", "",
          f"Sprawdzono {n} wykonań: " + ("łańcuch nienaruszony." if not chain else "BŁĘDY: " + "; ".join(chain[:5])), ""]
    last = db.get_meta(conn, "last_run")
    if last:
        L += ["## Ostatni cykl godzinowy (podsumowanie)", "", "```json",
              json.dumps(last, indent=1, default=str)[:6000], "```", ""]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L), encoding="utf-8")
    return out
