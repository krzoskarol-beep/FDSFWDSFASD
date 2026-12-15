"""Prospective paper experiment. Never reads or changes trading settings."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import tempfile
from contextlib import closing
from pathlib import Path

VERSION = 1
HORIZON = 20
SIZE = 5
MIN_PERIODS = 12
CAPITAL = 10_000.0
COMMISSION = 0.001
SLIPPAGE = 0.02
MAX_DRAWDOWN = 0.15


def _atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as out:
        try:
            json.dump(value, out, indent=2, allow_nan=False)
            out.flush()
            os.fsync(out.fileno())
            os.replace(out.name, path)
        finally:
            Path(out.name).unlink(missing_ok=True)


def _positive(x):
    x = float(x)
    if not math.isfinite(x) or x <= SLIPPAGE:
        raise ValueError("Nieprawidłowa cena")
    return x


def paper_curve(picks, quotes, sessions):
    """Integer-share baskets: next open, daily mark, exit at final close."""
    budget = CAPITAL / SIZE
    curve = [1.0] * len(sessions)
    for symbol in picks:
        rows = quotes[symbol].loc[sessions]
        scales = [float(x) for x in rows["scale"]]
        if any(not math.isfinite(x) or x <= 0 for x in scales):
            raise ValueError("Nieprawidłowa skala korekt")
        raw_open = _positive(rows.iloc[0]["open"] * scales[0])
        closes = [_positive(x * scale) / scale for x, scale in zip(rows["close"], scales)]
        entry = (raw_open + SLIPPAGE) * (1 + COMMISSION)
        qty = int(budget / entry)
        for i, mark in enumerate(closes):
            value = mark * scales[0]
            if i == len(closes) - 1:
                value = (value - SLIPPAGE * scales[0] / scales[i]) * (1 - COMMISSION)
            curve[i] += qty * (value - entry) / CAPITAL
    return curve


def _metrics(results, key):
    value, peak, dd = 1.0, 1.0, 0.0
    for result in results:
        start = value
        for day in result[key]:
            value = start * day
            peak = max(peak, value)
            dd = max(dd, 1 - value / peak)
    return {"net_return": value - 1, "max_drawdown": dd}


def report(state):
    settled = [p["result"] for p in state["periods"] if p.get("result")]
    m, b = (_metrics(settled, k) for k in ("model", "momentum"))
    wins = sum(p["model"][-1] > p["momentum"][-1] for p in settled)
    if len(settled) < MIN_PERIODS:
        verdict = "Zbieranie danych"
    elif (m["net_return"] > max(b["net_return"], 0) and
          m["max_drawdown"] <= min(b["max_drawdown"], MAX_DRAWDOWN)
          and wins * 2 > len(settled)):
        verdict = "Kandydat do ręcznej recenzji (bez przełączenia)"
    else:
        verdict = "Brak przewagi według kryteriów"
    return {"periods": len(settled), "model_wins": wins, "model": m,
            "momentum": b, "decision": verdict}


def advance(state, sessions, quote_loader, select, *, can_choose=True):
    """Seal picks once; settle matched cohorts; never backfill a prediction."""
    if state["version"] != VERSION:
        raise ValueError("Niezgodna wersja eksperymentu")
    day = sessions[-1]
    periods = state["periods"]
    if periods:
        last = periods[-1]
        if last["asof"] > str(day.date()):
            raise ValueError("Dane starsze niż zapisany eksperyment")
        if not last.get("result"):
            if last["asof"] not in {str(d.date()) for d in sessions}:
                raise ValueError("Zapisany wybór poza zakresem dostępnych sesji")
            future = sessions[sessions > last["asof"]][:HORIZON]
            if len(future) < HORIZON:
                return
            symbols = sorted(set(last["model"]) | set(last["momentum"]))
            quotes = quote_loader(symbols, future)
            try:
                result = {k: paper_curve(last[k], quotes, future) for k in ("model", "momentum")}
            except (KeyError, ValueError) as exc:
                raise ValueError("Brak pełnych cen dla którejś wybranej spółki; okres niezaliczony i brak nowego wyboru") from exc
            last["result"] = result
            last["exit"] = str(future[-1].date())
        if last["asof"] == str(day.date()):
            return
    if not can_choose:
        return
    picks = select(day)
    if set(picks) != {"model", "momentum"} or any(
        len(p) != SIZE or len(set(p)) != SIZE for p in picks.values()
    ):
        raise ValueError("Każda metoda musi wybrać pięć różnych spółek")
    periods.append({"asof": str(day.date()), **picks, "result": None,
                    "sha": os.environ.get("GITHUB_SHA", "local")})


def select_model(data, allowed, bench, day):
    import pandas as pd

    from . import predict

    # Use only data actually present as of decision time, improving on a fixed
    # calendar purge for sparse histories or suspensions.
    start = day - pd.DateOffset(years=5)
    frames = {s: df.loc[start:day] for s, df in data.items()}
    panel = predict.build_panel(frames, bench.loc[start:day].to_frame("close"))
    permitted = pd.concat([
        pd.Series(allowed[s], index=df.index).loc[start:day].rename(s)
        for s, df in data.items()
    ], axis=1).stack()
    idx = pd.MultiIndex.from_frame(panel[["date", "symbol"]])
    panel = panel[permitted.reindex(idx).fillna(False).to_numpy(dtype=bool)]
    # Targets are recomputed inside the decision time slice, using PIT members.
    panel = panel.copy()
    panel["target"] = panel.groupby("date")["fwd"].rank(pct=True)
    model = predict.fit(panel, day, predict.weekly_dates(panel))
    if model is None:
        raise ValueError("Za mało danych do treningu")
    current = panel[panel["date"] == day].dropna(subset=["mom_12_1"]).copy()
    if len(current) < SIZE:
        raise ValueError("Za mało świeżych notowań")
    current["model"] = model.predict(current[predict.FEATURES])
    return {
        name: current.sort_values([col, "symbol"], ascending=[False, True])["symbol"].head(SIZE).tolist()
        for name, col in (("model", "model"), ("momentum", "mom_12_1"))
    }


def main(argv=None):
    import pandas as pd

    from . import datastore, forward, research, sessions as market_sessions

    parser = argparse.ArgumentParser(description="Uczenie równoległe, wyłącznie papier")
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--baseline-state", type=Path, required=True)
    args = parser.parse_args(argv)
    baseline = json.loads(args.baseline_state.read_text())
    now = pd.Timestamp.now(tz="UTC")
    end = pd.Timestamp(baseline["period"]["end"])
    if baseline["stopped"] or end.date() != market_sessions.last_closed(now).date():
        raise ValueError("Forward jest zatrzymany lub nie ma świeżej kompletnej sesji")
    state = json.loads(args.state.read_text()) if args.state.exists() else {"version": VERSION, "periods": []}
    with closing(datastore.connect()) as cache:
        u = research.load_market("US", cache, offline=True)
        cal = market_sessions.nyse().sessions_in_range(min([end] + [pd.Timestamp(p["asof"]) for p in state["periods"][-1:]]), end)
        if len(cal) == 0 or cal[-1] != end:
            raise ValueError("Brak sesji porównywalnej z obserwacją forward")
        def quotes(symbols, days):
            # Adjusted prices plus a point-in-time conversion for per-share costs.
            return datastore.load(cache, symbols, adjusted=True, with_scale=True, start=str(days[0].date()))
        def choose(d):
            return select_model(u["data"], u["allowed"], u["bench"], d)
        venue = market_sessions.nyse()
        before_open = now < venue.session_open(venue.next_session(end))
        advance(state, cal, quotes, choose, can_choose=before_open)
    view = report(state)
    _atomic(args.state, state)
    _atomic(args.state.with_name("shadow-report.json"), {
        **view, "session": str(end.date()), "currency": "USD",
        "new_choices_allowed": bool(before_open),
        "state_sha256": hashlib.sha256(args.state.read_bytes()).hexdigest(),
    })
    print(json.dumps(view, ensure_ascii=False))


if __name__ == "__main__":
    main()
