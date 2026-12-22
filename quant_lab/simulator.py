"""Symulator portfela strategii: ten sam kod dla backtestu i testu forward (papier).

Stan (Book, ochrona, zlecenia oczekujące) jest serializowalny, więc przebieg forward może być przerwany
i wznowiony po restarcie bez ponownego liczenia historii. Każda strategia ma osobny portfel (6000 USD),
a w tym samym przebiegu liczony jest równoległy portfel z podwojonymi kosztami (odporność na koszty).
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd

from .context import Ctx
from .execution import (COMPLETE, Book, CostModel, FillEvent, Position, Risk, block_buys, block_symbol,
                        breakeven_stop, check_stop, execute_market, liquidity_ok, loss_limit_triggers,
                        on_position_closed, orders_for_targets, release_buys, risk_veto, stop_triggered,
                        take_profit_orders, update_trailing)
from .protection import CapitalProtection, ProtectionInputs


class Recorder:
    """Pusty rejestrator (backtest). Wersja bazodanowa w lab.DBRecorder."""

    def decision(self, sid: str, ts: int, pos: int, sym: str, action: str, target: float, reason: str) -> str | None:
        return None

    def fill(self, sid: str, f: FillEvent, decision_id: str | None, stress: bool) -> None:
        pass

    def equity(self, sid: str, ts: int, eq: float, cash: float, exposure: float, stress_eq: float,
               status: str = COMPLETE) -> None:
        pass

    def protection(self, sid: str, ts: int, event: str, info: dict) -> None:
        pass


@dataclass
class SimState:
    book: Book
    stress: Book
    last_pos: int = -1
    last_ts: int | None = None
    decision_ids: dict = field(default_factory=dict)
    prot: dict | None = None
    eq_hist: list = field(default_factory=list)       # (ts, eq, stress_eq) – tylko w backteście trzymane w pamięci

    def to_json(self) -> str:
        def b(book: Book):
            d = asdict(book)
            d["positions"] = {k: asdict(v) for k, v in book.positions.items()}
            d["realized"] = book.realized[-500:]
            d["realized_ts"] = book.realized_ts[-500:]
            d["trade_returns"] = book.trade_returns[-500:]
            return d
        return json.dumps({"book": b(self.book), "stress": b(self.stress), "last_pos": self.last_pos,
                           "last_ts": self.last_ts, "decision_ids": self.decision_ids, "prot": self.prot})

    @staticmethod
    def from_json(s: str) -> "SimState":
        d = json.loads(s)

        def b(x):
            pos = {k: Position(**v) for k, v in x.pop("positions").items()}
            bk = Book(**x)
            bk.positions = pos
            return bk
        return SimState(b(d["book"]), b(d["stress"]), d["last_pos"], d["last_ts"], d.get("decision_ids", {}),
                        d.get("prot"))


@dataclass
class SimResult:
    equity: np.ndarray
    stress_equity: np.ndarray
    index: np.ndarray
    trades: list[float]
    stress_trades: list[float]
    trade_returns: list[float]
    fills: int
    fees: float
    slippage: float
    exposure: np.ndarray
    protection_events: list
    state: SimState
    partial_fills: int = 0
    stop_exits: int = 0
    trailing_exits: int = 0


def _portfolio_inputs(book: Book, prices: dict, atr_row: dict, vol_row: dict, eq: float) -> ProtectionInputs:
    atr_usd = sum(p.qty * atr_row.get(s, 0.0) for s, p in book.positions.items() if np.isfinite(atr_row.get(s, 0.0)))
    var = 0.0
    vol_a = 0.0
    if eq > 0 and book.positions:
        # model ryzyka: VaR 99% na 24h przy założeniu pełnej korelacji (konserwatywnie)
        sig = sum(abs(p.qty * prices[s]) * vol_row.get(s, 0.0) for s, p in book.positions.items()
                  if np.isfinite(vol_row.get(s, 0.0)))
        var = 2.326 * sig * math.sqrt(24)
        vol_a = sig / eq * math.sqrt(24 * 365)
    return ProtectionInputs(eq, atr_usd=atr_usd, vol_annual=vol_a, var99_24h=var)


def simulate(sid: str, W: pd.DataFrame, ctx: Ctx, costs: CostModel, risk: Risk, capital: float = 6000.0,
             start: int = 0, end: int | None = None, state: SimState | None = None, recorder: Recorder | None = None,
             protection: str | None = None, min_profit: float = 0.03, stress_mult: float = 2.0,
             keep_equity: bool = True, crash_block: float = 61, manip_reject: float = 70) -> SimResult:
    rec = recorder or Recorder()
    idx = ctx.index.to_numpy()
    syms = ctx.symbols
    n = len(idx) if end is None else end
    O, H, L, C, V = (x.to_numpy(dtype=float) for x in (ctx.open, ctx.high, ctx.low, ctx.close, ctx.volume))
    P = ctx.present.to_numpy(dtype=bool)
    # Płynność i zmienność do realizacji na otwarciu t: wyłącznie zamknięte świece < t. Ostatnia zamknięta
    # świeca bez obrotu (lub bez danych) oznacza brak płynności.
    prev_v = ctx.volume.shift(1)
    LIQ = prev_v.rolling(24, min_periods=3).median().where(prev_v > 0, 0.0).to_numpy(dtype=float)
    RNG = ((ctx.high - ctx.low) / ctx.close).shift(1).rolling(14, min_periods=3).mean().to_numpy(dtype=float)
    Wn = W.reindex(index=ctx.index, columns=syms).fillna(0.0).to_numpy()
    crash = ctx.crash.to_numpy(dtype=float)
    manip = ctx.manip.reindex(columns=syms).to_numpy(dtype=float)
    atr = ((ctx.high - ctx.low).rolling(14, min_periods=5).mean()).to_numpy(dtype=float)
    hv = np.log(ctx.close).diff().rolling(72, min_periods=24).std().to_numpy(dtype=float)
    stress_costs = CostModel(costs.fee_bps, costs.half_spread_bps, costs.impact_k, costs.multiplier * stress_mult)
    st = state or SimState(Book(capital, capital), Book(capital, capital))
    for bk in (st.book, st.stress):
        if bk.last_complete_equity is None:
            bk.last_complete_equity = bk.equity
    prot = None
    if protection:
        prot = CapitalProtection(protection, capital, min_profit=min_profit)
        if st.prot:
            for k, v in st.prot.items():
                setattr(prot.s, k, v)
    first = start
    if st.last_ts is not None:  # wznowienie po znaczniku czasu (indeks okna może się przesunąć)
        first = max(start, int(np.searchsorted(idx, st.last_ts, side="right")))
    eq_list, seq_list, ts_list, exp_list = [], [], [], []
    partial = stops = trails = 0
    col = {s: j for j, s in enumerate(syms)}
    # V2-E2: take-profit też jest wyjściem ochronnym — poziom jest zaliczony przy wystawieniu, więc anulowanie
    # (TTL, nieaktualna decyzja) oznaczałoby, że zysk nigdy nie zostanie zrealizowany.
    urgent = {"stop", "trailing_stop", "protection_exit", "take_profit"}
    last_exposure = 0.0
    for i in range(first, n):
        ts = int(idx[i])
        for book, cm, is_stress in ((st.book, costs, False), (st.stress, stress_costs, True)):
            # V2-E4: pozostałe pozycje w limicie brutto wyceniane ceną otwarcia t (znaną w chwili wykonania)
            book.mark({s: O[i, j] for s, j in col.items() if P[i, j]}, ts)
            used: dict[str, float] = {}      # V2-E3: płynność zużyta w tej świecy (wspólny limit udziału)
            # 1) wykonanie zleceń z poprzedniego zamknięcia (najpierw sprzedaże)
            for s in sorted(list(book.pending), key=lambda k: (book.pending[k] > 0, k)):   # sprzedaże, potem symbol
                if s not in book.pending:
                    continue
                j = col[s]
                q = book.pending[s]
                reason = book.pending_reason.get(s, "rebalance")
                if q > 0 and risk_veto(book, "buy", s, ts):       # weto bezpośrednio przed realizacją
                    book.pending.pop(s, None)
                    book.pending_age.pop(s, None)
                    book.pending_reason.pop(s, None)
                    book.cancelled_buys += 1
                    continue
                if not P[i, j] or not np.isfinite(O[i, j]) or not liquidity_ok(LIQ[i, j]):
                    book.pending_age[s] = book.pending_age.get(s, 0) + 1
                    if book.pending_age[s] > risk.pending_ttl and reason not in urgent:
                        book.pending.pop(s)
                    continue
                f = execute_market(book, s, q, O[i, j], LIQ[i, j], RNG[i, j], cm, risk, ts, reason,
                                   used=used.get(s, 0.0))
                done = f.qty if f else 0.0
                used[s] = used.get(s, 0.0) + done
                rem = q - math.copysign(done, q)
                if f:
                    if f.partial:
                        partial += not is_stress
                    if f.side == "buy":
                        p = book.positions[s]
                        if risk.stop_pct:
                            p.stop = max(p.stop or 0.0, p.avg * (1 - risk.stop_pct))
                        if risk.trail_pct:
                            p.trail_high = max(p.trail_high or 0.0, f.price)
                    else:
                        if not is_stress and reason in ("stop", "trailing_stop"):
                            stops += reason == "stop"
                            trails += reason == "trailing_stop"
                        on_position_closed(book, s, ts, risk)
                    rec.fill(sid, f, st.decision_ids.get(s), is_stress)
                if (q < 0 and book.qty(s) <= 1e-12) or abs(rem) * O[i, j] < risk.min_notional:
                    book.pending.pop(s, None)
                    book.pending_age.pop(s, None)
                else:
                    book.pending[s] = rem
                    book.pending_age[s] = book.pending_age.get(s, 0) + 1
                    if book.pending_age[s] > risk.pending_ttl and reason not in urgent:
                        book.pending.pop(s)
            # 2) stopy w trakcie świecy (luka → wykonanie po otwarciu, limit płynności), 3) trailing z maksimum
            for s in list(book.positions):
                j = col[s]
                if not P[i, j]:
                    continue
                if book.pending.get(s, 0) < 0 and book.pending_reason.get(s) in ("stop", "trailing_stop"):
                    continue                                         # stop już czeka na płynność
                triggered = stop_triggered(book, s, L[i, j])
                f = check_stop(book, s, O[i, j], L[i, j], LIQ[i, j], RNG[i, j], cm, risk, ts, used=used.get(s, 0.0))
                if f:
                    used[s] = used.get(s, 0.0) + f.qty
                    if not is_stress:
                        stops += f.reason == "stop"
                        trails += f.reason == "trailing_stop"
                    on_position_closed(book, s, ts, risk)
                    rec.fill(sid, f, st.decision_ids.get(s), is_stress)
                elif not triggered:
                    update_trailing(book, s, H[i, j], risk, atr[i, j])
        if prot is not None and prot.s.exited and not st.book.positions and prot.history \
                and prot.history[-1].get("event") == "exit" and "exec_equity" not in prot.history[-1]:
            shortfall = prot.record_execution(st.book.cash)  # wykonanie wyjścia może być poniżej progu
            rec.protection(sid, ts, "exit_executed", {"exec_equity": st.book.cash, "shortfall": shortfall})
        # 4) wycena na zamknięciu: bez ceny zakupu; rekordy kapitału i obsunięcia tylko z pełnej wyceny
        prices = {s: C[i, col[s]] for s in syms if P[i, col[s]] and np.isfinite(C[i, col[s]])}
        vals = {}
        prev_eq = st.book.last_complete_equity
        for bk in (st.book, st.stress):
            bk.mark(prices, ts)
            v = bk.valuation(prices, ts, risk.price_max_age)
            bk.val_status = v.status
            vals[id(bk)] = v
            if v.status == COMPLETE:
                bk.equity = v.value
                bk.peak_equity = max(bk.peak_equity, v.value)
                bk.last_complete_equity, bk.last_complete_ts = v.value, ts
                release_buys(bk, "valuation")
            else:
                block_buys(bk, "valuation", ts)
        val = vals[id(st.book)]
        complete = val.status == COMPLETE
        eq = st.book.last_complete_equity
        seq = st.stress.last_complete_equity
        if complete and st.book.peak_equity > 0 and 1 - eq / st.book.peak_equity > risk.dd_halt:
            if not st.book.halted:
                st.book.halted_ts = int(ts)
                for bk in (st.book, st.stress):              # księga cienia podąża za decyzjami głównej
                    bk.halted = True
                    bk.halted_ts = bk.halted_ts or int(ts)
                    bk.cancel_pending_buys()
            st.book.halted = True  # strategia przekroczyła limit obsunięcia: bez nowych zakupów
        if complete:
            last_exposure = sum(abs(p.qty) * val.prices[s] for s, p in st.book.positions.items()) / eq if eq > 0 else 0.0
        exposure = last_exposure
        rec.equity(sid, ts, eq, st.book.cash, exposure, seq, val.status)
        if keep_equity:
            eq_list.append(eq)
            seq_list.append(seq)
            ts_list.append(ts)
            exp_list.append(exposure)
        targets = {syms[j]: Wn[i, j] for j in np.nonzero(Wn[i])[0]}
        force_exit = False
        crash_now = crash[i] if np.isfinite(crash[i]) else None
        # 4b) etap 3: krach błyskawiczny, limity strat, awaria źródła danych, tryb defensywny
        triggers: list[str] = []
        if risk.flash_drop and i > 0:
            for j, s in enumerate(syms):
                pc = C[i - 1, j]
                if P[i, j] and np.isfinite(pc) and pc > 0 and np.isfinite(C[i, j]):
                    lo_ = min(C[i, j], L[i, j]) if np.isfinite(L[i, j]) else C[i, j]
                    if lo_ / pc - 1 <= -risk.flash_drop:
                        for bk in (st.book, st.stress):
                            block_symbol(bk, s, ts + risk.flash_cooldown * risk.bar_seconds, "flash_crash")
                        rec.protection(sid, ts, "flash_crash", {"variant": "risk", "symbol": s,
                                                                "drop": float(lo_ / pc - 1), "equity": eq})
                        triggers.append("flash_crash")
            if complete and prev_eq and 1 - eq / prev_eq >= risk.flash_drop / 2:
                rec.protection(sid, ts, "flash_crash", {"variant": "risk", "symbol": "portfolio",
                                                        "drop": float(eq / prev_eq - 1), "equity": eq})
                triggers.append("flash_crash")
        if complete and (risk.daily_loss or risk.weekly_loss):
            lt = loss_limit_triggers(st.book, eq, ts, risk)
            for t in lt:
                st.stress.blocks.setdefault(t, int(ts))
                rec.protection(sid, ts, t, {"variant": "risk", "equity": eq})
            for t in ("daily_loss", "weekly_loss"):
                if t not in st.book.blocks:
                    release_buys(st.stress, t)
                else:
                    block_buys(st.stress, t, ts)
            triggers += lt
        if risk.data_fail_frac and i > 0:
            n_prev = int(P[i - 1].sum())
            lost = int((P[i - 1] & ~P[i]).sum())
            if n_prev >= 2 and lost >= risk.data_fail_frac * n_prev:
                if "data_failure" not in st.book.blocks:
                    rec.protection(sid, ts, "data_failure", {"variant": "risk", "missing": lost, "of": n_prev})
                for bk in (st.book, st.stress):
                    block_buys(bk, "data_failure", ts)
                triggers.append("data_failure")
            else:
                for bk in (st.book, st.stress):
                    release_buys(bk, "data_failure")
        if risk.defensive_auto:
            if crash_now is not None and crash_now >= crash_block:
                triggers.append("crash_risk")
            b0 = st.book
            if triggers:
                b0.defensive_calm = 0
                if b0.defensive_since is None:
                    b0.defensive_since = int(ts)
                    rec.protection(sid, ts, "defensive_on", {"variant": "risk", "triggers": sorted(set(triggers)),
                                                             "equity": eq})
                for bk in (st.book, st.stress):
                    block_buys(bk, "defensive", ts)
            elif b0.defensive_since is not None:
                b0.defensive_calm += 1
                if b0.defensive_calm >= risk.defensive_calm_bars:
                    rec.protection(sid, ts, "defensive_off", {"variant": "risk", "since": b0.defensive_since,
                                                              "equity": eq})
                    b0.defensive_since = None
                    for bk in (st.book, st.stress):
                        release_buys(bk, "defensive")
            if b0.defensive_since is not None:
                targets = {s: w * risk.defensive_scale for s, w in targets.items()}
        if prot is not None:
            if complete:
                pi = _portfolio_inputs(st.book, val.prices, {s: atr[i, col[s]] for s in syms},
                                       {s: hv[i, col[s]] for s in syms}, eq)
                ev = prot.update(pi, ts)
                if ev:
                    rec.protection(sid, ts, ev, {"equity": eq, "threshold": prot.s.threshold})
                if ev == "exit":
                    for bk in (st.book, st.stress):
                        block_buys(bk, "protection_exit", ts)
            if prot.s.exited:
                force_exit = True
                targets = {}
            elif "protection_exit" in st.book.blocks and (crash_now is None or crash_now < crash_block):
                for bk in (st.book, st.stress):              # warunek powrotu: nowy cykl i brak alarmu krachu
                    release_buys(bk, "protection_exit")
        # 5) decyzje na zamknięciu → zlecenia na następną świecę
        allow_buys = True
        # V2-E1: odrzucenie instrumentu przy ryzyku manipulacji ≥ progu jest twardym limitem symulatora
        # (GUARDRAILS.md, risk_limits.json) — niezależnie od flagi `defensive` strategii.
        blocked: set[str] = {syms[j] for j in range(len(syms)) if np.isfinite(manip[i, j]) and manip[i, j] >= manip_reject}
        if risk.defensive:
            if crash_now is not None and crash_now >= crash_block:
                allow_buys = False
                for bk in (st.book, st.stress):
                    block_buys(bk, "crash_risk", ts)
            else:
                for bk in (st.book, st.stress):
                    release_buys(bk, "crash_risk")
        for book, cm in ((st.book, costs), (st.stress, stress_costs)):
            v = vals[id(book)]
            ok = v.status == COMPLETE
            for s in list(book.positions):
                if s in prices:
                    breakeven_stop(book, s, prices[s], risk, cm)
            tp = take_profit_orders(book, prices, risk) if not force_exit else {}
            bl = set(blocked) | {s for s, (u, _) in book.sym_blocks.items() if ts < u}
            bl |= {s for s, p in book.positions.items() if p.tp_done > 0}   # po realizacji zysku bez dokupowania
            orders = orders_for_targets(book, targets, prices, risk,
                                        allow_buys=allow_buys and not force_exit, blocked=bl,
                                        equity=None if ok else book.last_complete_equity,
                                        force_reduce=st.book.defensive_since == ts)   # jednorazowo przy wejściu
            for s, q in tp.items():
                orders[s] = min(orders[s], q) if orders.get(s, 0) < 0 else q
            # AUDIT V2 P0-2: oczekujące zlecenie, którego najnowsza decyzja już nie popiera (brak zlecenia albo
            # zlecenie w przeciwnym kierunku), jest anulowane przed następnym otwarciem. Wyjścia ochronne
            # (stop, trailing stop, wyjście ochronne) zachowują priorytet i nie są anulowane decyzją strategii.
            for s in sorted(book.pending):
                pq = book.pending[s]
                if book.pending_reason.get(s) in urgent:
                    continue
                nq = orders.get(s)
                if nq is None or math.copysign(1, nq) != math.copysign(1, pq):
                    for d in (book.pending, book.pending_age, book.pending_reason):
                        d.pop(s, None)
                    if pq > 0:
                        book.cancelled_buys += 1
                    if book is st.book:
                        rec.protection(sid, ts, "pending_cancelled", {"symbol": s, "qty": float(pq),
                                                                      "reason": "decyzja nieaktualna"})
            for s, q in orders.items():
                if book.pending.get(s, 0) < 0 and book.pending_reason.get(s) in ("stop", "trailing_stop"):
                    continue                                         # nie nadpisujemy oczekującego stopu
                prev = book.pending.get(s)
                if prev is not None and math.copysign(1, prev) == math.copysign(1, q) and abs(prev - q) <= abs(q) * 0.25:
                    continue
                book.pending[s] = q
                book.pending_age[s] = 0
                reason = "protection_exit" if force_exit else ("take_profit" if s in tp and q <= tp[s] else (
                    "target_exit" if targets.get(s, 0) == 0 else "rebalance"))
                book.pending_reason[s] = reason
                if book is st.book:
                    did = rec.decision(sid, ts, i, s, "BUY" if q > 0 else "SELL", float(targets.get(s, 0.0)), reason)
                    if did:
                        st.decision_ids[s] = did
        st.last_pos = i
        st.last_ts = ts
    if prot is not None:
        st.prot = prot.s.to_dict()
    return SimResult(np.array(eq_list), np.array(seq_list), np.array(ts_list, dtype=np.int64),
                     list(st.book.realized), list(st.stress.realized), list(st.book.trade_returns),
                     st.book.n_fills, st.book.fees, st.book.slippage, np.array(exp_list),
                     prot.history if prot else [], st, partial, stops, trails)


def data_fingerprint(W: pd.DataFrame, ctx: Ctx, start: int, end: int | None) -> str:
    """Skrót danych wejściowych przebiegu (ceny, wolumen, wagi) — dowód, że warianty liczono na tych samych."""
    import hashlib
    h = hashlib.sha256()
    sl = slice(start, end)
    for fr in (ctx.open, ctx.high, ctx.low, ctx.close, ctx.volume, W.reindex(index=ctx.index, columns=ctx.symbols)):
        h.update(np.ascontiguousarray(fr.iloc[sl].to_numpy(dtype=float)).tobytes())
    return h.hexdigest()[:16]


def compare_protection(W: pd.DataFrame, ctx: Ctx, costs: CostModel, risk: Risk, variants=None, start: int = 0,
                       end: int | None = None, capital: float = 6000.0, min_profit: float = 0.03,
                       **kw) -> dict:
    """Warianty ochrony A–H (i brak ochrony) na identycznych danych. Każdy wariant ma własny, świeży stan
    portfela (osobny Book), więc wynik jednego nie wpływa na inny ani na kolejność liczenia."""
    from .protection import VARIANTS
    fp = data_fingerprint(W, ctx, start, end)
    out = {}
    for v in [None, *(variants if variants is not None else VARIANTS)]:
        r = simulate(f"cmp-{v or 'none'}", W, ctx, costs, risk, capital=capital, start=start, end=end,
                     protection=v, min_profit=min_profit, **kw)
        exits = [h for h in r.protection_events if h.get("event") == "exit"]
        out[v or "none"] = {"data_fingerprint": fp, "final_equity": float(r.equity[-1]) if len(r.equity) else capital,
                            "fills": r.fills, "fees": r.fees, "exits": len(exits), "equity": r.equity,
                            "trades": r.trades, "stress_equity": r.stress_equity, "events": r.protection_events,
                            "state": r.state}
    return out
