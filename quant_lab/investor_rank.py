"""Ranking śledzonych inwestorów Hyperliquid (AUDIT V2 pkt 21) — nie ślepe kopiowanie najwyższego PnL.

Dla każdego adresu z publicznego rankingu (konta ≥ 1 mln USD) liczone są:
- zysk netto i ROI w oknach dzień/tydzień/miesiąc/całość (ranking),
- maksymalne obsunięcie i stabilność (odsetek dodatnich przyrostów skumulowanego PnL) z `portfolio`
  (pnlHistory; PnL, a nie wartość konta, żeby wpłaty i wypłaty nie udawały zysków ani strat),
- dźwignia (nominał pozycji / wartość konta), koncentracja (największa pozycja / suma pozycji), liczba otwartych
  pozycji (`clearinghouseState`),
- historia zamkniętych transakcji (`userFillsByTime`, do 2000 wykonań sprzed ≥ 25 h: liczba, trafność zamknięć,
  zrealizowany PnL),
- **wynik po opóźnieniu kopiowania**: dla decyzji otwierających (wykonania zgrupowane po monecie, godzinie i
  kierunku, cena VWAP) zwrot 24 h od ceny lidera i od ceny po `delay_h` godzinach (świece 1 h z
  `candleSnapshot`); różnica = koszt opóźnienia.

Kwalifikacja do kopiowania wymaga wszystkich warunków (progi z góry, nie dopasowane do wyniku):
- dodatni PnL w oknie całości i miesiąca,
- obsunięcie ≤ 30%,
- dźwignia ≤ 5,
- koncentracja ≤ 0,6,
- ≥ 30 transakcji otwierających z ceną po opóźnieniu,
- średni wynik kopii po opóźnieniu > koszt w obie strony.

Tylko publiczne, dokumentowane zapytania `info` + publiczny ranking interfejsu. Nic nie jest wysyłane w imieniu
użytkownika. Wyłącznie analiza (PAPER).
"""
from __future__ import annotations

import json
import time

import numpy as np

from . import db
from .sources import HL_INFO, HL_LEADERBOARD, SourceUnavailable, _f, http_get, http_post_json

SCHEMA = """CREATE TABLE IF NOT EXISTS investor_rank(
  ts INTEGER, address TEXT, account_value REAL, pnl_month REAL, pnl_all REAL, max_dd REAL, stability REAL,
  leverage REAL, concentration REAL, open_positions INTEGER, trades INTEGER, closed_win_rate REAL,
  copy_n INTEGER, leader_24h_bps REAL, copy_24h_bps REAL, delay_cost_bps REAL, eligible INTEGER, reasons TEXT,
  rank_pnl INTEGER, rank_copy INTEGER, PRIMARY KEY(ts, address));
CREATE TRIGGER IF NOT EXISTS investor_rank_no_update BEFORE UPDATE ON investor_rank
  BEGIN SELECT RAISE(ABORT, 'dziennik investor_rank jest tylko do dopisywania'); END;"""

LIMITS = {"max_dd": 0.30, "leverage": 5.0, "concentration": 0.6, "copy_n": 30}


def max_drawdown_pnl(pnl_hist, account_value: float | None) -> float | None:
    """Obsunięcie skumulowanego PnL względem kapitału (szczyt PnL + bieżąca wartość konta minus bieżący PnL)."""
    v = np.array([_f(x[1]) for x in pnl_hist or []], dtype=float)
    v = v[np.isfinite(v)]
    if len(v) < 2 or not account_value:
        return None
    v = np.concatenate([[0.0], v])               # V2-D2: szczyt początkowy — PnL okna startuje od zera
    base = account_value - v[-1]                 # kapitał „wniesiony” w przybliżeniu (bez zysków okna)
    eq = base + v
    if np.min(eq) <= 0:
        return None
    peak = np.maximum.accumulate(eq)
    return float(np.max(1 - eq / peak))


def max_drawdown_twr(pnl_hist, account_hist) -> float | None:
    """V2-D2: obsunięcie ważone czasem — zwrot kroku = przyrost PnL / wartość konta na początku kroku, więc wpłaty
    i wypłaty nie zmieniają wyniku (wspólna baza kapitału ukrywała stratę przykrytą wpłatą i karała wypłaty)."""
    p = {int(t): _f(x) for t, x in pnl_hist or []}
    a = {int(t): _f(x) for t, x in account_hist or []}
    ts = sorted(t for t in p.keys() & a.keys() if p[t] is not None and a[t] is not None
                and np.isfinite(p[t]) and np.isfinite(a[t]))
    if len(ts) < 2:
        return None
    idx, peak, dd = 1.0, 1.0, 0.0
    for t0, t1 in zip(ts, ts[1:]):
        if a[t0] <= 0:
            return None
        idx *= 1 + (p[t1] - p[t0]) / a[t0]
        if idx <= 0:
            return 1.0
        peak = max(peak, idx)
        dd = max(dd, 1 - idx / peak)
    return float(dd)


def stability(pnl_hist) -> float | None:
    v = np.array([_f(x[1]) for x in pnl_hist or []], dtype=float)
    d = np.diff(v[np.isfinite(v)])
    d = d[d != 0]
    return float((d > 0).mean()) if len(d) >= 5 else None


def positions_stats(state) -> dict:
    acct = _f(state.get("marginSummary", {}).get("accountValue"))
    vals = [abs(_f(p.get("position", {}).get("positionValue")) or 0.0) for p in state.get("assetPositions", [])]
    gross = sum(vals)
    return {"account_value": acct, "open_positions": len([v for v in vals if v > 0]),
            "leverage": gross / acct if acct else None,
            "concentration": max(vals) / gross if gross > 0 else 0.0}


def fills_stats(fills) -> dict:
    closes = [f for f in fills if str(f.get("dir", "")).startswith("Close")]
    pnl = [_f(f.get("closedPnl")) or 0.0 for f in closes]
    return {"trades": len(fills), "closed": len(closes),
            "closed_win_rate": float(np.mean(np.array(pnl) > 0)) if pnl else None,
            "realized_pnl": float(sum(pnl))}


def copy_delay(fills, candles: dict, delay_h: int = 1, hold_h: int = 24) -> dict:
    """Transakcje otwierające: zwrot lidera (od jego ceny) i kopii (od ceny zamknięcia świecy po `delay_h` h),
    oba do ceny po `hold_h` h od wejścia lidera. `candles[coin]` = {godzina_ms: close}."""
    H = 3600 * 1000
    # Wykonania jednego zlecenia (i kolejne dokładki w tej samej godzinie) to jedna decyzja: grupowanie po
    # (moneta, godzina, kierunek) z ceną VWAP — inaczej setki częściowych wykonań zawyżają liczebność próby.
    groups: dict = {}
    for f in fills:
        d = str(f.get("dir", ""))
        px, sz = _f(f.get("px")), _f(f.get("sz"))
        if not d.startswith("Open") or not px or not sz:
            continue
        k = (f.get("coin"), int(f["time"]) // H * H, 1.0 if "Long" in d else -1.0)
        g = groups.setdefault(k, [0.0, 0.0])
        g[0] += px * sz
        g[1] += sz
    lead, copy = [], []
    for (coin, h0, sign), (pv, sz) in groups.items():
        c = candles.get(coin)
        if not c or sz <= 0:
            continue
        px = pv / sz
        p_delay, p_exit = c.get(h0 + delay_h * H), c.get(h0 + hold_h * H)
        if p_delay is None or p_exit is None:
            continue
        lead.append(sign * (p_exit / px - 1) * 1e4)
        copy.append(sign * (p_exit / p_delay - 1) * 1e4)
    if not lead:
        return {"copy_n": 0, "leader_24h_bps": None, "copy_24h_bps": None, "delay_cost_bps": None}
    return {"copy_n": len(lead), "leader_24h_bps": float(np.mean(lead)), "copy_24h_bps": float(np.mean(copy)),
            "delay_cost_bps": float(np.mean(lead) - np.mean(copy))}


def judge(m: dict, cost_bps: float = 24.0) -> tuple[bool, list[str]]:
    why = []
    if not (m.get("pnl_all") or 0) > 0 or not (m.get("pnl_month") or 0) > 0:
        why.append("PnL całości lub miesiąca ≤ 0")
    if m.get("max_dd") is None or m["max_dd"] > LIMITS["max_dd"]:
        why.append(f"obsunięcie {m.get('max_dd')} > {LIMITS['max_dd']} lub nieznane")
    if m.get("leverage") is None or m["leverage"] > LIMITS["leverage"]:
        why.append(f"dźwignia {m.get('leverage')} > {LIMITS['leverage']} lub nieznana")
    if m.get("concentration") is None or m["concentration"] > LIMITS["concentration"]:
        why.append(f"koncentracja {m.get('concentration')} > {LIMITS['concentration']}")
    if (m.get("copy_n") or 0) < LIMITS["copy_n"]:
        why.append(f"za mało transakcji do oceny kopii ({m.get('copy_n')} < {LIMITS['copy_n']})")
    elif m.get("copy_24h_bps") is None or m["copy_24h_bps"] <= cost_bps:
        why.append(f"kopia po opóźnieniu {m.get('copy_24h_bps')} bps ≤ koszt {cost_bps} bps")
    return not why, why


def _retrying(post, pace_s: float, tries: int = 4):
    """Zapytania z odstępem i ponowieniem przy limicie zapytań (HTTP 429) — bez zgadywania wyniku."""
    def call(url, body):
        for k in range(tries):
            try:
                if pace_s:
                    time.sleep(pace_s)
                return post(url, body)
            except SourceUnavailable as e:
                if "429" not in str(e) or k == tries - 1:
                    raise
                time.sleep(pace_s * 2 ** (k + 2) if pace_s else 0)
    return call


def rank(get=http_get, post=http_post_json, top: int = 30, min_account: float = 1e6, delay_h: int = 1,
         now_ms: int | None = None, history_days: int = 120, pace_s: float = 1.0,
         selection_days: int = 30) -> list[dict]:
    """`userFillsByTime` w oknie [teraz − history_days, teraz − selection_days − 25 h]: każda oceniana transakcja
    ma znany wynik 24 h PRZED oknem, w którym lider został wybrany (PnL miesiąca). V2-D1: ocena kopii na tym
    samym okresie co selekcja dawała wynik dodatni także traderom bez umiejętności (zwycięzcy z przypadku)."""
    post = _retrying(post, pace_s)
    lb = get(HL_LEADERBOARD)
    rows = json.loads(lb) if isinstance(lb, (bytes, str)) else lb
    cand = []
    for r in rows.get("leaderboardRows", []):
        acct = _f(r.get("accountValue"))
        perf = dict((w, p) for w, p in r.get("windowPerformances", []) if isinstance(p, dict))
        if acct and acct >= min_account and r.get("ethAddress"):
            cand.append({"address": r["ethAddress"].lower(), "account_value": acct,
                         "pnl_month": _f(perf.get("month", {}).get("pnl")),
                         "pnl_all": _f(perf.get("allTime", {}).get("pnl"))})
    cand.sort(key=lambda d: d["pnl_month"] or -1e18, reverse=True)
    cand = cand[:top]
    now_ms = now_ms or int(time.time() * 1000)
    fills_by, coins = {}, set()
    for c in cand:
        a = c["address"]
        try:
            port = dict(post(HL_INFO, {"type": "portfolio", "user": a}))
            allt = port.get("allTime", {})
            c["max_dd"] = max_drawdown_twr(allt.get("pnlHistory"), allt.get("accountValueHistory"))
            if c["max_dd"] is None:
                c["max_dd"] = max_drawdown_pnl(allt.get("pnlHistory"), c["account_value"])
            c["stability"] = stability(port.get("month", {}).get("pnlHistory"))
            c.update({k: v for k, v in positions_stats(post(HL_INFO, {"type": "clearinghouseState", "user": a})).items()
                      if k != "account_value"})
            t_from = now_ms - history_days * 86400 * 1000
            t_to = now_ms - selection_days * 86400 * 1000 - 25 * 3600 * 1000
            fl = post(HL_INFO, {"type": "userFillsByTime", "user": a, "startTime": t_from, "endTime": t_to}) or []
            fl = [f for f in fl if t_from <= int(f.get("time", 0)) <= t_to]
            fills_by[a] = fl
            c.update(fills_stats(fl))
            coins |= {f.get("coin") for f in fl if str(f.get("dir", "")).startswith("Open")}
        except (SourceUnavailable, KeyError, TypeError, ValueError) as e:
            c["error"] = f"{type(e).__name__}: {e}"[:200]
    candles = {}
    for coin in sorted(x for x in coins if x and ":" not in x and "/" not in x and not x.startswith("@")):
        try:
            cs = post(HL_INFO, {"type": "candleSnapshot", "req": {"coin": coin, "interval": "1h",
                                                                   "startTime": now_ms - (history_days + 2) * 86400 * 1000,
                                                                   "endTime": now_ms}})
            candles[coin] = {int(k["t"]): float(k["c"]) for k in cs}
        except (SourceUnavailable, KeyError, TypeError, ValueError):
            continue
    for c in cand:
        c.update(copy_delay(fills_by.get(c["address"], []), candles, delay_h))
        c["eligible"], c["reasons"] = judge(c)
    for i, c in enumerate(cand):
        c["rank_pnl"] = i + 1
    ok = sorted([c for c in cand if c["eligible"]], key=lambda c: c["copy_24h_bps"], reverse=True)
    for i, c in enumerate(ok):
        c["rank_copy"] = i + 1
    return cand


def store(conn, ranked: list[dict], ts: int) -> int:
    conn.executescript(SCHEMA)
    cols = ["account_value", "pnl_month", "pnl_all", "max_dd", "stability", "leverage", "concentration",
            "open_positions", "trades", "closed_win_rate", "copy_n", "leader_24h_bps", "copy_24h_bps",
            "delay_cost_bps"]
    for c in ranked:
        conn.execute(f"INSERT OR IGNORE INTO investor_rank VALUES({','.join('?' * 20)})",
                     (int(ts), c["address"], *[c.get(k) for k in cols], int(bool(c.get("eligible"))),
                      json.dumps(c.get("reasons", []) + ([c["error"]] if c.get("error") else []), ensure_ascii=False),
                      c.get("rank_pnl"), c.get("rank_copy")))
    conn.commit()
    db.set_meta(conn, "investor_rank_last", int(ts))
    return len(ranked)
