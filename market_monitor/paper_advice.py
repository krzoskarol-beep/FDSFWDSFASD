"""Prospective watchlist, not execution. Learns which paper hypotheses deserve attention."""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import math
import re
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit

HORIZON = "5"
MIN_WINDOWS = 20
RECENT_WINDOWS = 8
MIN_SPREAD = .005
LABELS = {
    "trend_wybicie_20": ("Wybicie ponad ostatnie 20 sesji", 1),
    "analitycy_podwyzka": ("Podwyżka rekomendacji", 1),
    "analitycy_obnizka": ("Obniżka rekomendacji", -1),
    "insider_zakup": ("Zaraportowany zakup insidera", 1),
    "13f_top_pozycje": ("Duża ujawniona pozycja 13F", 1),
}
NO_CALL = "ODPUŚĆ"


def _wilson(wins, n):
    if not n:
        return 0.0
    z = 1.96
    p = wins / n
    return (p + z*z/(2*n) - z*math.sqrt((p*(1-p)+z*z/(4*n))/n)) / (1 + z*z/n)


def assess(rows, session, kind):
    """One median per entry session and no shared exposure across windows."""
    grouped = {}
    _, side = LABELS[kind]
    for e in rows:
        o = e.get("outcomes", {}).get(HORIZON, {})
        v = o.get("directional_net_spread")
        start, end = e.get("entry", ""), o.get("exit", "")
        if (e.get("kind") == kind and e.get("bias") == side and
            start and end and start <= end <= session and
            isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)):
            grouped.setdefault(start, []).append((end, v))
    last, xs = "", []
    for day, batch in sorted(grouped.items()):
        if day > last:
            last = max(e for e, _ in batch)
            xs.append(median(v for _, v in batch))
    n, wins = len(xs), sum(v > 0 for v in xs)
    lower = _wilson(wins, n)
    mid = median(xs) if xs else None
    recent = median(xs[-RECENT_WINDOWS:]) if xs else None
    if n < MIN_WINDOWS:
        reason = "Za mało nienakładających się prób"
    elif mid < MIN_SPREAD or lower <= .5:
        reason = "Brak wystarczającej przewagi po kosztach"
    elif recent <= 0:
        reason = "Przewaga nie potwierdza się w ostatnich próbach"
    else:
        reason = ""
    return dict(windows=n, wins=wins, median_net_vs_spy=mid, confidence_lower=lower, recent_median=recent,
                latest_outcome=last or None, blocker=reason)


def _href(value):
    if not isinstance(value, str):
        return None
    p = urlsplit(value)
    return value if (p.scheme == "https" and p.netloc in {"finance.yahoo.com", "www.sec.gov"}
                     and not any(c in value for c in "<>()\n\r ")) else None


def build(baseline, signals, details, expected, next_session, *, before_open, shadow=None):
    result = {"session": expected, "next_session": next_session, "paper_only": True,
              "strategy_changed": False, "cards": [], "status": NO_CALL}
    if not before_open:
        return dict(result, reason="Sesja, której dotyczyła obserwacja, już się rozpoczęła")
    if baseline.get("stopped") is not False:
        return dict(result, reason="Monitor papierowy jest zatrzymany")
    if (baseline.get("period", {}).get("end") != expected or
            signals.get("session") != expected or details.get("session") != expected):
        return dict(result, reason="Brak potwierdzonych danych z ostatniej zamkniętej sesji")
    if not isinstance(details.get("due_outcomes_missing_quotes"), int) or details["due_outcomes_missing_quotes"] != 0:
        return dict(result, reason="Niepełne rozliczenia: brak notowań do oceny")
    periods = (shadow or {}).get("periods", [])
    latest = periods[-1] if periods else {}
    model_list = set(latest.get("model", [])) if latest.get("asof") == expected else set()
    rows = list(signals["events"].values())
    grades = {k: assess(rows, expected, k) for k in LABELS}
    groups = {}
    for r in rows:
        sym, kind = r.get("symbol"), r.get("kind")
        if (not isinstance(sym, str) or not re.fullmatch(r"[A-Z0-9.-]{1,12}", sym) or
            kind not in grades or r.get("entry") != next_session or not r.get("first_seen") or
            r.get("bias") != LABELS[kind][1]):
            continue
        groups.setdefault(sym, {})[kind] = r
    for sym, keyed in sorted(groups.items()):
        ordered = sorted(keyed, key=lambda k: (bool(grades[k]["blocker"]), -grades[k]["windows"], k))
        k = ordered[0]
        evidence = grades[k]
        conflict = len({keyed[k]["bias"] for k in ordered}) > 1
        why = ("Sygnały o przeciwnym kierunku" if conflict else evidence["blocker"])
        direction = LABELS[k][1]
        status = NO_CALL if why else ("OBSERWUJ SIŁĘ" if direction > 0 else "OBSERWUJ RYZYKO SPADKU")
        result["cards"].append({"symbol": sym, "action": status, "signal": LABELS[k][0],
                                "source": _href(keyed[k].get("url")), "sessions_to_check": int(HORIZON),
                                "in_current_test_basket": sym in model_list,
                                **evidence, "reason": why or "Dodatnia przewaga w całej próbie i w ostatnich oknach"})
    result["cards"].sort(key=lambda x: (x["action"] == NO_CALL, -(x["median_net_vs_spy"] or 0), x["symbol"]))
    result["cards"] = result["cards"][:12]
    if any(x["action"] != NO_CALL for x in result["cards"]):
        return dict(result, status="LISTA OBSERWACJI", reason="Wynik historyczny, nie gwarancja ani zlecenie")
    return dict(result, reason="Brak świeżych kandydatów spełniających bramki")


def markdown(report):
    lines = ["# Co obserwować na papierze", "",
             f"Sesja danych: {report['session']}. Następna sesja: {report['next_session']}.",
             f"**{report['status']}**. {report['reason']}.",
             "Horyzont 5 sesji. Przewaga względem SPY w kierunku sygnału, po symulowanym koszcie; nie zwrot akcji.", ""]
    for r in report["cards"]:
        p = r["median_net_vs_spy"]
        spread = f"{p:+.2%}" if p is not None else "brak wyniku"
        source = f" [Źródło]({r['source']})" if r["source"] else ""
        ml = " Także w bieżącym koszyku ML (informacyjnie)." if r["in_current_test_basket"] else ""
        lines.append(f"- **{r['symbol']}: {r['action']}**. {r['signal']}; {r['wins']}/{r['windows']} "
                     f"dodatnich okien, mediana przewagi {spread}. {r['reason']}.{source}{ml}")
    return "\n".join(lines) + "\n"


def main(argv=None):
    import pandas as pd

    from . import sessions, shadow_learning

    p = argparse.ArgumentParser(description="Porady obserwacyjne; tylko papier")
    p.add_argument("--folder", type=Path, required=True)
    a = p.parse_args(argv)
    def read(name):
        try:
            return json.loads((a.folder/name).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
    now = pd.Timestamp.now(tz="UTC")
    market = sessions.nyse()
    closed = sessions.last_closed(now)
    onward = market.next_session(closed)
    state = read("signal-state.json")
    report = build(read("state.json"), state, read("signal-report.json"), str(closed.date()),
                   str(onward.date()), before_open=now < market.session_open(onward),
                   shadow=read("shadow-state.json"))
    report["input_sha256"] = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
    shadow_learning._atomic(a.folder/"paper-advice.json", report)
    (a.folder/"paper-advice.md").write_text(markdown(report), encoding="utf-8")
    print(markdown(report))


if __name__ == "__main__":
    main()
