"""Prospective strategy discovery: no order submission or trading configuration."""
from __future__ import annotations

import argparse
from copy import deepcopy
from itertools import product
import json
import math
import os
from pathlib import Path
from statistics import median

import pandas as pd

from . import datastore, paper_quotes, sessions
from .shadow_learning import _atomic

SYMBOLS = ("SPY", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY")
LOOKBACKS = (2, 3, 5, 8, 13, 20, 30, 45, 60)
# Freeze the experiment space. Interleaving families avoids testing a whole family first.
SPACE = tuple((family, lookback, threshold, regime)
              for threshold, regime, lookback, family in product(
                  (0.0025, 0.005, 0.01, 0.02, 0.03), ("any", "up", "down"),
                  LOOKBACKS, ("momentum", "reversal", "relative")))
COST = .003
BLOCK = 40
MIN_TRADES = 20
MAX_DRAWDOWN = .10


def empty():
    return {"version": 1, "rules": [], "pending": None, "last_created": None}


def return_at(entry, exit_, cost):
    return exit_ / entry * (1 - cost / 2) / (1 + cost / 2) - 1


def price(quotes, symbol, day, key):
    try:
        value = float(quotes[symbol].at[day, key])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Brak ceny {symbol} {day.date()} {key}") from exc
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"Nieprawidłowa cena {symbol} {day.date()} {key}")
    return value


def _returns(quotes, day, back):
    return {s: price(quotes, s, day, "close") / price(quotes, s, back, "close") - 1
            for s in SYMBOLS}


def _pick(spec, features):
    family, lookback, threshold, regime = spec
    recent = features[lookback]
    market = features[20]["SPY"]
    if (regime == "up" and market <= 0) or (regime == "down" and market >= 0):
        return None
    score = {s: (recent[s] if family == "momentum" else -recent[s] if family == "reversal"
                 else recent[s] - recent["SPY"]) for s in SYMBOLS[1:]}
    best = max(score, key=score.__getitem__)
    return best if score[best] >= threshold else None


def _risk(values):
    wealth = peak = 1.0
    dd = 0.0
    for v in values:
        wealth *= 1 + v
        peak = max(peak, wealth)
        dd = max(dd, 1 - wealth / peak)
    return wealth - 1, dd


def _passes(rows):
    net, dd = _risk(r["stress"] for r in rows)
    spy, _ = _risk(r["spy"] for r in rows)
    momentum, _ = _risk(r["momentum"] for r in rows)
    return (sum(r["trade"] for r in rows) >= MIN_TRADES
            and dd <= MAX_DRAWDOWN and net > max(0, spy, momentum)
            and median(r["stress"] - max(r["spy"], r["momentum"]) for r in rows) > 0)


def verdict(previous, scores):
    if previous == "retired":
        return previous
    n = len(scores)
    if n < BLOCK:
        return "trial"
    if not _passes(scores[:BLOCK]):
        return "retired"
    if n < 2 * BLOCK:
        return "trial"
    if not _passes(scores[BLOCK:2 * BLOCK]) or not _passes(scores[-BLOCK:]):
        return "retired"
    return "kept"


def score(quotes, symbol, day, cost):
    if symbol is None:
        return 0.0
    return return_at(price(quotes, symbol, day, "open"), price(quotes, symbol, day, "close"), cost)


def advance(state, quotes, now, *, source=None):
    """Settle only sealed forecasts and make at most one new rule on the latest session."""
    if state.get("version") != 1:
        raise ValueError("Niezgodna wersja stanu strategii")
    result = deepcopy(state)
    cal = sessions.nyse()
    day = sessions.last_closed(now)
    asof = str(day.date())
    if result["last_created"] and result["last_created"] > asof:
        raise ValueError("Odczyt rynku jest starszy niż zapisany stan")
    pending = result["pending"]
    if pending and pending["target"] <= asof:
        target = pd.Timestamp(pending["target"])
        spy = score(quotes, "SPY", target, COST)
        mom = score(quotes, pending["momentum"], target, COST)
        for rule in result["rules"]:
            rid = rule["id"]
            if rid not in pending["picks"]:
                continue
            sym = pending["picks"][rid]
            rule["scores"].append(dict(day=pending["target"], trade=sym is not None,
                                       pick=sym, net=score(quotes, sym, target, COST),
                                       stress=score(quotes, sym, target, 2*COST),
                                       spy=spy, momentum=mom, quote_source=source))
            rule["status"] = verdict(rule["status"], rule["scores"])
        result["pending"] = None
    if result["last_created"] == asof or result["pending"] is not None:
        return result
    target = cal.next_session(day)
    if now >= cal.session_open(target):
        return result
    ix = cal.sessions.get_loc(day)
    features = {k: _returns(quotes, day, cal.sessions[ix-k]) for k in LOOKBACKS}
    if len(result["rules"]) < len(SPACE):
        i = len(result["rules"])
        result["rules"].append(dict(id=f"S{i+1:03d}", spec=list(SPACE[i]),
                                    born=asof, status="trial", scores=[]))
    picks = {r["id"]: _pick(r["spec"], features) for r in result["rules"] if r["status"] != "retired"}
    momentum = max(SYMBOLS[1:], key=features[20].__getitem__)
    result["pending"] = dict(target=str(target.date()), recorded=now.isoformat(),
                             picks=picks, momentum=momentum, quote_source=source)
    result["last_created"] = asof
    return result


def report(state):
    return {"only_paper": True, "last_selection_after": state["last_created"],
            "next_paper_session": (state["pending"] or {}).get("target"),
            "families": ["momentum", "reversal", "relative"],
            "counts": {key: sum(r["status"] == key for r in state["rules"])
                       for key in ("kept", "trial", "retired")},
            "rules": [dict(id=r["id"], born=r["born"], rule=r["spec"], status=r["status"],
                           settled=len(r["scores"]), trades=sum(s["trade"] for s in r["scores"]),
                           net=_risk(s["net"] for s in r["scores"])[0],
                           stressed_net=_risk(s["stress"] for s in r["scores"])[0],
                           spy_net=_risk(s["spy"] for s in r["scores"])[0],
                           momentum_net=_risk(s["momentum"] for s in r["scores"])[0])
                      for r in state["rules"]]}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--state", type=Path, required=True)
    args = p.parse_args()
    now = pd.Timestamp.now(tz="UTC")
    state = json.loads(args.state.read_text()) if args.state.exists() else empty()
    if not sessions.paper_run_window(now):
        publish(args.state, state, "poza oknem świeżej sesji")
        return
    if state["last_created"] == str(sessions.last_closed(now).date()):
        publish(args.state, state, "próba tej sesji już zapisana")
        return
    # Ordinary collection uses the project's existing price provider; no broker access.
    cal = sessions.nyse()
    day = sessions.last_closed(now)
    ix = cal.sessions.get_loc(day)
    required = {day, *(cal.sessions[ix - k] for k in LOOKBACKS)}
    if state["pending"] and state["pending"]["target"] <= str(day.date()):
        required.add(pd.Timestamp(state["pending"]["target"]))
    key = os.environ.get("MASSIVE_API_KEY", "").strip()
    backup = (lambda symbols, days: paper_quotes.massive_daily(symbols, days, key)) if key else None
    try:
        quotes, source = paper_quotes.choose(SYMBOLS, required, datastore.yahoo_daily, backup)
    except paper_quotes.Unavailable as exc:
        failure = {"only_paper": True, "run_status": "brak danych",
                   "expected_session": str(day.date()), "quote_source": None,
                   "new_trial": False, "reason": str(exc)}
        _atomic(args.state.with_name("strategy-report.json"), failure)
        raise SystemExit(f"Brak danych: {exc}") from None
    now = pd.Timestamp.now(tz="UTC")  # Use the actual time after downloading.
    if not sessions.paper_run_window(now):
        publish(args.state, state, "okno zamknęło się podczas pobierania")
        return
    if day != sessions.last_closed(now):
        publish(args.state, state, "sesja zmieniła się podczas pobierania")
        return
    state = advance(state, quotes, now, source=source)
    state["last_quote_source"] = source
    publish(args.state, state, "zapisano próbę")


def publish(path, state, status):
    out = {**report(state), "run_status": status, "quote_source": state.get("last_quote_source")}
    _atomic(path, state)
    _atomic(path.with_name("strategy-report.json"), out)
    print("Wyłącznie papier:", json.dumps(out["counts"], ensure_ascii=False))


if __name__ == "__main__":
    main()
