"""Raport dzienny dla Karola (rozdz. 38) — codziennie o 19:00 America/Chicago.

Każda liczba pochodzi z bazy laboratorium (dziennik wykonań, kapitał, metryki, detektory, audyt).
Brak danych jest pokazywany jako brak danych, nigdy jako zero albo wartość szacowana.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from . import counterfactual, db, health
from .config import OUT_DIR

CHI = ZoneInfo("America/Chicago")


def due(conn, now: datetime | None = None, hour: int = 19) -> str | None:
    """Dzień raportu, jeśli w Chicago jest już ≥ 19:00 i raport tego dnia jeszcze nie powstał."""
    now = (now or datetime.now(timezone.utc)).astimezone(CHI)
    if now.hour < hour:
        return None
    day = now.date().isoformat()
    return None if conn.execute("SELECT 1 FROM reports WHERE day=?", (day,)).fetchone() else day


def _usd(x) -> str:
    return "brak danych" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:,.2f} $"


def _pct(x) -> str:
    return "brak danych" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{100 * x:+.2f}%"


def equity_at(conn, sid: str, ts: int) -> float | None:
    r = conn.execute("SELECT equity FROM equity WHERE strategy_id=? AND ts<=? ORDER BY ts DESC LIMIT 1",
                     (sid, ts)).fetchone()
    return float(r[0]) if r else None


def closed_trades(conn, since_ts: int | None = None) -> pd.DataFrame:
    f = pd.read_sql_query("SELECT * FROM fills ORDER BY seq", conn)
    rows, pos = [], {}
    for x in f.itertuples():
        key = (x.strategy_id, x.symbol)
        q, a = pos.get(key, (0.0, 0.0))
        if x.side == "buy":
            pos[key] = (q + x.qty, (a * q + x.price * x.qty) / (q + x.qty))
        else:
            pnl = (x.price - a) * x.qty - x.fee
            rows.append({"strategy_id": x.strategy_id, "symbol": x.symbol, "ts": x.ts, "qty": x.qty,
                         "entry": a, "exit": x.price, "pnl": pnl, "ret": x.price / a - 1 if a else None,
                         "reason": x.reason, "fill_id": x.fill_id})
            pos[key] = (q - x.qty, a)
    df = pd.DataFrame(rows, columns=["strategy_id", "symbol", "ts", "qty", "entry", "exit", "pnl", "ret", "reason",
                                     "fill_id"])
    if since_ts is not None and len(df):
        df = df[df["ts"] >= since_ts]
    return df


def diversification_lines(conn, lookback_h: int = 720) -> list[str]:
    """Korelacja i sektory: ile niezależnych zakładów naprawdę zawiera portfel (ENB wg Meucciego)."""
    from .allocation import diversification
    from .config import SECTOR
    pos = pd.read_sql_query("SELECT p.strategy_id, p.symbol, p.qty, a.equity FROM positions p JOIN accounts a "
                            "USING(strategy_id) WHERE p.strategy_id LIKE 'M%'", conn)
    if pos.empty:
        return ["Dywersyfikacja: główne portfele nie mają otwartych pozycji."]
    syms = sorted(pos["symbol"].unique())
    last = conn.execute("SELECT MAX(ts) FROM bars WHERE interval='1h'").fetchone()[0]
    px = pd.read_sql_query(f"SELECT ts, symbol, close FROM bars WHERE interval='1h' AND ts>=? AND symbol IN "
                           f"({','.join('?' * len(syms))})", conn, params=[last - lookback_h * 3600, *syms])
    close = px.pivot(index="ts", columns="symbol", values="close").sort_index()
    rets = np.log(close).diff()
    out = ["", "| Portfel | Pozycje | Efektywna liczba niezależnych zakładów (ENB) | Śr. korelacja | Sektory |",
           "|---|---:|---:|---:|---|"]
    for sid, g in pos.groupby("strategy_id"):
        eq = float(g["equity"].iloc[0]) or 1.0
        w = {r.symbol: r.qty * float(close[r.symbol].dropna().iloc[-1]) / eq for r in g.itertuples()
             if r.symbol in close}
        d = diversification(w, rets, SECTOR)
        sec = ", ".join(f"{k} {100 * v:.0f}%" for k, v in sorted(d["sectors"].items(), key=lambda x: -x[1]))
        out.append(f"| {sid} | {d['n_positions']} | {d['enb']:.2f} | {d.get('avg_corr', float('nan')):.2f} | {sec} |")
    out.append("ENB ≈ 1 oznacza, że pozycje zachowują się jak jeden zakład, niezależnie od liczby instrumentów.")
    return out


def build(conn, day: str | None = None, exp_db: Path | None = None, base: Path | None = None,
          record: bool = True) -> str:
    """record=False: podgląd (plik podglad-*.md), bez wpisu do tabeli reports — nie blokuje raportu o 19:00."""
    now = datetime.now(timezone.utc)
    day = day or now.astimezone(CHI).date().isoformat()
    last = conn.execute("SELECT MAX(ts) FROM equity").fetchone()[0]
    start = db.get_meta(conn, "forward_start_ts")
    L = [f"# KAROL QUANT AI — RAPORT DZIENNY {day}", "",
         f"Wygenerowano {now.astimezone(CHI):%Y-%m-%d %H:%M} America/Chicago. Kapitał wyłącznie symulacyjny "
         "(papier). Źródło liczb: baza laboratorium `lab.sqlite`.", ""]
    if last is None:
        L += ["Brak danych forward: laboratorium nie przetworzyło jeszcze żadnej świecy.", ""]
    strategies = pd.read_sql_query("SELECT * FROM strategies", conn)
    acc = pd.read_sql_query("SELECT * FROM accounts", conn)
    t_day, t_week, t_month = (last or 0) - 86400, (last or 0) - 7 * 86400, (last or 0) - 30 * 86400
    rows = []
    for a in acc.itertuples():
        st = strategies[strategies["strategy_id"] == a.strategy_id]
        rows.append({"id": a.strategy_id, "kind": st["kind"].iloc[0] if len(st) else "?",
                     "family": st["family"].iloc[0] if len(st) else "?", "status": st["status"].iloc[0] if len(st) else "?",
                     "equity": a.equity, "initial": a.initial, "fees": a.fees, "slippage": a.slippage,
                     "day": (a.equity / e - 1) if (e := equity_at(conn, a.strategy_id, t_day)) else None,
                     "week": (a.equity / e - 1) if (e := equity_at(conn, a.strategy_id, t_week)) else None,
                     "month": (a.equity / e - 1) if (e := equity_at(conn, a.strategy_id, t_month)) else None,
                     "total": a.equity / a.initial - 1})
    df = pd.DataFrame(rows, columns=["id", "kind", "family", "status", "equity", "initial", "fees", "slippage", "day",
                                     "week", "month", "total"])
    main = df[df["kind"] == "main"].sort_values("id") if len(df) else df
    lab = df[(df["kind"] == "lab")] if len(df) else df
    active_lab = lab[lab["status"] == "active"] if len(lab) else lab
    L += ["## 1. Łączna wartość każdego portfela", "",
          "| Portfel | Wartość | Dzień | Od początku |", "|---|---:|---:|---:|"]
    for r in main.itertuples():
        L.append(f"| {r.id} | {_usd(r.equity)} | {_pct(r.day)} | {_pct(r.total)} |")
    if len(active_lab):
        L.append(f"| Laboratorium ({len(active_lab)} aktywnych wariantów) | {_usd(active_lab['equity'].sum())} | "
                 f"{_pct(active_lab['equity'].sum() / max(1e-9, sum(equity_at(conn, i, t_day) or e for i, e in zip(active_lab['id'], active_lab['equity']))) - 1)} | "
                 f"{_pct(active_lab['equity'].sum() / active_lab['initial'].sum() - 1)} |")
    L += ["", "## 2. Wynik dzienny", ""]
    tot_now = df["equity"].sum() if len(df) else 0
    tot_day = sum((equity_at(conn, i, t_day) or e) for i, e in zip(df["id"], df["equity"])) if len(df) else 0
    L.append(f"Wszystkie portfele: {_usd(tot_now - tot_day)} ({_pct(tot_now / tot_day - 1 if tot_day else None)}).")
    L += ["", "## 3. Wynik od początku", ""]
    tot_init = df["initial"].sum() if len(df) else 0
    L.append(f"{_usd(tot_now - tot_init)} ({_pct(tot_now / tot_init - 1 if tot_init else None)}) od "
             f"{datetime.fromtimestamp(start, timezone.utc):%Y-%m-%d %H:%M} UTC." if start else "Brak startu forward.")
    L += ["", "## 4. Wynik tygodniowy i miesięczny", "", "| Portfel | Tydzień | Miesiąc |", "|---|---:|---:|"]
    for r in main.itertuples():
        L.append(f"| {r.id} | {_pct(r.week)} | {_pct(r.month)} |")
    best = active_lab.sort_values("total", ascending=False).head(1) if len(active_lab) else active_lab
    worst = active_lab.sort_values("total").head(1) if len(active_lab) else active_lab
    L += ["", "## 5. Najlepsza strategia", ""]
    L += [f"{r.id} ({r.family}): {_pct(r.total)}, wartość {_usd(r.equity)}." for r in best.itertuples()] or ["Brak danych."]
    L += ["", "## 6. Najgorsza strategia", ""]
    L += [f"{r.id} ({r.family}): {_pct(r.total)}, wartość {_usd(r.equity)}." for r in worst.itertuples()] or ["Brak danych."]
    tr = closed_trades(conn)
    tr_day = tr[tr["ts"] >= t_day] if len(tr) else tr
    src = tr_day if len(tr_day) >= 5 else tr
    label = "dzisiaj" if len(tr_day) >= 5 else "od początku (dziś < 5 zamkniętych)"
    L += ["", f"## 7. Pięć najlepszych transakcji ({label})", ""]
    if len(src):
        L += ["| Strategia | Symbol | Wynik | Zwrot | Powód wyjścia | Wykonanie |", "|---|---|---:|---:|---|---|"]
        for r in src.sort_values("pnl", ascending=False).head(5).itertuples():
            L.append(f"| {r.strategy_id} | {r.symbol} | {_usd(r.pnl)} | {_pct(r.ret)} | {r.reason} | `{r.fill_id}` |")
    else:
        L.append("Brak zamkniętych transakcji.")
    L += ["", f"## 8. Pięć najgorszych transakcji ({label})", ""]
    if len(src):
        L += ["| Strategia | Symbol | Wynik | Zwrot | Powód wyjścia | Wykonanie |", "|---|---|---:|---:|---|---|"]
        for r in src.sort_values("pnl").head(5).itertuples():
            L.append(f"| {r.strategy_id} | {r.symbol} | {_usd(r.pnl)} | {_pct(r.ret)} | {r.reason} | `{r.fill_id}` |")
    else:
        L.append("Brak zamkniętych transakcji.")
    L += ["", "## 9. Maksymalne obsunięcie", ""]
    dd_rows = []
    for sid in list(main["id"]) + list(active_lab["id"]):
        e = pd.read_sql_query("SELECT equity FROM equity WHERE strategy_id=? ORDER BY ts", conn, params=[sid])["equity"]
        if len(e):
            dd_rows.append((sid, float((1 - e / e.cummax()).max())))
    if dd_rows:
        mains = [x for x in dd_rows if x[0].startswith("M")]
        L.append("Główne portfele: " + ", ".join(f"{s} {100 * d:.2f}%" for s, d in mains) + ".")
        w = max(dd_rows, key=lambda x: x[1])
        L.append(f"Największe obsunięcie w laboratorium: {w[0]} {100 * w[1]:.2f}%.")
    else:
        L.append("Brak danych.")
    L += ["", "## 10. Łączne prowizje", "", f"{_usd(df['fees'].sum() if len(df) else None)} (wszystkie portfele)."]
    L += ["", "## 11. Koszt poślizgu", "", f"{_usd(df['slippage'].sum() if len(df) else None)} "
          "(spread + wpływ na rynek względem ceny odniesienia)."]
    L += ["", "## 12. Aktualna ekspozycja", ""]
    ex = pd.read_sql_query("SELECT strategy_id, exposure FROM equity WHERE ts=(SELECT MAX(ts) FROM equity)", conn)
    if len(ex):
        m_ex = ex[ex["strategy_id"].str.startswith("M")]
        L.append("Główne portfele: " + ", ".join(f"{r.strategy_id} {100 * r.exposure:.0f}%" for r in m_ex.itertuples()))
        L.append(f"Średnia ekspozycja wariantów laboratorium: {100 * ex[~ex['strategy_id'].str.startswith('M')]['exposure'].mean():.1f}%.")
        pos = pd.read_sql_query("SELECT symbol, SUM(qty) q FROM positions GROUP BY symbol", conn)
        if len(pos):
            L.append("Łączne pozycje (jednostki): " + ", ".join(f"{r.symbol} {r.q:.6g}" for r in pos.itertuples()) + ".")
        L += diversification_lines(conn)
    L += ["", "## 13. Aktualny poziom ryzyka", ""]
    cr = conn.execute("SELECT * FROM crash_risk ORDER BY ts DESC LIMIT 1").fetchone()
    ms = conn.execute("SELECT * FROM macro_state ORDER BY ts DESC LIMIT 1").fetchone()
    if cr:
        L.append(f"Crash Risk: **{cr['score']:.0f}/100 ({cr['level']})**. Składniki: {cr['components']}. "
                 f"Brakujące źródła: {cr['missing']}.")
    if ms:
        L.append(f"Reżim makro: **{ms['regime']}**, apetyt na ryzyko {ms['risk_appetite']:+.2f}. {ms['data']}")
    if not cr and not ms:
        L.append("Brak danych.")
    L += ["", "## 14. Najciekawsze wykryte okazje", "",
          "Wynik 0–100 to siła przesłanek, nie prawdopodobieństwo. Trafność = historyczny odsetek wzrostów w "
          "tym przedziale wyniku (przedział ufności 95%).", ""]
    opp = conn.execute("SELECT * FROM opportunities WHERE ts=(SELECT MAX(ts) FROM opportunities) ORDER BY score DESC "
                       "LIMIT 5").fetchall()
    for o in opp:
        L.append(f"- {o['symbol']}: {o['score']:.0f}/100, horyzont {o['horizon']}, trafność historyczna "
                 f"{'brak' if o['hist_hit_rate'] is None else f'{100 * o['hist_hit_rate']:.0f}%'}, niepewność "
                 f"{o['uncertainty']:.2f}, ryzyko fałszywego sygnału "
                 f"{'brak' if o['false_signal_risk'] is None else f'{100 * o['false_signal_risk']:.0f}%'}; "
                 f"składniki {o['components']}")
    if not opp:
        L.append("Brak danych.")
    L += ["", "## 15. Wykryte zagrożenia", ""]
    rs = conn.execute("SELECT * FROM risk_scores WHERE ts=(SELECT MAX(ts) FROM risk_scores) ORDER BY score DESC "
                      "LIMIT 5").fetchall()
    for r in rs:
        L.append(f"- {r['symbol']}: ryzyko manipulacji {r['score']:.0f}/100, flagi {r['flags']} "
                 "(przesłanki ryzyka, nie dowód manipulacji)")
    inc = conn.execute("SELECT kind, severity, detail, ts FROM incidents WHERE ts >= ? ORDER BY id DESC LIMIT 10",
                       ((now - timedelta(days=1)).isoformat(),)).fetchall()
    for i in inc:
        L.append(f"- incydent {i['kind']} ({i['severity']}) {i['ts']}: {i['detail'][:160]}")
    if not rs and not inc:
        L.append("Brak wykrytych zagrożeń w danych z ostatniej doby.")
    L += ["", "## 16. Błędy popełnione przez AI", ""]
    if exp_db and Path(exp_db).exists():
        ec = counterfactual.error_costs(exp_db)
        if len(ec):
            L += ["Najdroższe typy błędów (Counterfactual Engine, horyzont 24h, żal = wynik najlepszej alternatywy − "
                  "wynik decyzji):", "", "| Typ błędu | Liczba | Koszt łączny | Średnio |", "|---|---:|---:|---:|"]
            for r in ec.itertuples():
                L.append(f"| {r.error_type} | {r.count} | {_usd(r.cost_usd)} | {_usd(r.avg_cost_usd)} |")
        else:
            L.append("Brak rozliczonych scenariuszy (horyzonty jeszcze nie minęły).")
    else:
        L.append("Baza eksperymentów nie istnieje.")
    pe = conn.execute("SELECT portfolio_id, event, detail FROM protection_events WHERE event='exit_executed' "
                      "ORDER BY id DESC LIMIT 5").fetchall()
    for p in pe:
        L.append(f"- Ochrona zysku {p['portfolio_id']}: wykonanie wyjścia {p['detail']}")
    L += ["", "## 17. Czego system nauczył się dzisiaj", ""]
    les = conn.execute("SELECT text, evidence FROM lessons WHERE ts >= ? ORDER BY id DESC LIMIT 10",
                       ((now - timedelta(days=1)).isoformat(),)).fetchall()
    L += [f"- {x['text']}" for x in les] or ["Brak nowych wniosków opartych na danych z ostatniej doby."]
    L += ["", "## 18. Jakie hipotezy zostały zweryfikowane", ""]
    rk = conn.execute("SELECT week, action, COUNT(*) n FROM rankings GROUP BY week, action ORDER BY week DESC LIMIT 12"
                      ).fetchall()
    hy = conn.execute("SELECT name, status FROM hypotheses ORDER BY id DESC LIMIT 5").fetchall()
    lv = conn.execute("SELECT level, COUNT(*) n FROM strategies WHERE status='active' GROUP BY level").fetchall()
    if lv:
        L.append("Poziomy gotowości (aktywne): " + ", ".join(f"L{r['level']}: {r['n']}" for r in lv) + ".")
    if rk:
        L.append("Ewolucja: " + "; ".join(f"{r['week']} {r['action']} {r['n']}" for r in rk) + ".")
    L += [f"- {h['name'][:140]} — {h['status']}" for h in hy]
    if not (lv or rk or hy):
        L.append("Brak.")
    L += ["", "## 19. Jakie modele poprawiły skuteczność", ""]
    mods = conn.execute("SELECT name, version, metrics, status FROM models ORDER BY created_at DESC LIMIT 10").fetchall()
    L += [f"- {m['name']} v{m['version']} ({m['status']}): {m['metrics'][:160]}" for m in mods] or \
        ["Brak zarejestrowanych modeli w tym okresie."]
    L += ["", "## 20. Stan techniczny całego programu", ""]
    au = conn.execute("SELECT ts, ok, checks FROM audit_runs ORDER BY id DESC LIMIT 1").fetchone()
    if au:
        chk = json.loads(au["checks"]).get("checks", {})
        L.append(f"Ostatni audyt {au['ts']}: {'OK' if au['ok'] else 'ROZBIEŻNOŚĆ'}; łańcuch skrótów "
                 f"{chk.get('hash_chain')}, rozbieżności portfeli {chk.get('portfolio_mismatches')}, "
                 f"nieprawidłowe transakcje {chk.get('invalid_trades')}, opóźnione dane {len(chk.get('stale_data', {}))}.")
    halt = db.get_control(conn, "halt", "0")
    L.append(f"Wstrzymanie handlu papierowego: {'TAK — ' + str(db.get_control(conn, 'halt_reason')) if halt == '1' else 'nie'}.")
    ph = health.provider_health(conn)
    if ph:
        L.append("Dostawcy danych (24h): " + "; ".join(f"{p}: " + ", ".join(f"{k} {v['n']}" for k, v in s.items())
                                                       for p, s in ph.items()) + ".")
    res = conn.execute("SELECT detail FROM health WHERE component='resources' ORDER BY id DESC LIMIT 1").fetchone()
    if res:
        L.append(f"Zasoby: {res['detail'][:200]}")
    bk = conn.execute("SELECT detail FROM health WHERE component='backup' ORDER BY id DESC LIMIT 1").fetchone()
    if bk:
        L.append(f"Kopia zapasowa: {bk['detail'][:200]}")
    L += ["", "---", "Raport papierowy. Kapitał symulacyjny. Żaden wynik ani poziom gotowości nie uruchamia "
          "prawdziwego handlu i nie gwarantuje przyszłych zysków.", ""]
    text = "\n".join(L)
    out = (base or OUT_DIR / "raporty")
    out.mkdir(parents=True, exist_ok=True)
    path = out / (f"raport-{day}.md" if record else f"podglad-{day}.md")
    path.write_text(text, encoding="utf-8")
    if not record:
        return str(path)
    conn.execute("INSERT OR REPLACE INTO reports VALUES(?,?,?,?)", (day, db.now_iso(), str(path),
                                                                    hashlib.sha256(text.encode()).hexdigest()))
    conn.commit()
    return str(path)
