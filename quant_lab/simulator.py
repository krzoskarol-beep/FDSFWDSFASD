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
from .execution import (Book, CostModel, FillEvent, Position, Risk, check_stop, execute_market, orders_for_targets,
                        update_trailing)
from .protection import CapitalProtection, ProtectionInputs


class Recorder:
    """Pusty rejestrator (backtest). Wersja bazodanowa w lab.DBRecorder."""

    def decision(self, sid: str, ts: int, pos: int, sym: str, action: str, target: float, reason: str) -> str | None:
        return None

    def fill(self, sid: str, f: FillEvent, decision_id: str | None, stress: bool) -> None:
        pass

    def equity(self, sid: str, ts: int, eq: float, cash: float, exposure: float, stress_eq: float) -> None:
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
        sig = sum(abs(p.qty * prices.get(s, p.avg)) * vol_row.get(s, 0.0) for s, p in book.positions.items()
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
    Wn = W.reindex(index=ctx.index, columns=syms).fillna(0.0).to_numpy()
    crash = ctx.crash.to_numpy(dtype=float)
    manip = ctx.manip.reindex(columns=syms).to_numpy(dtype=float)
    atr = ((ctx.high - ctx.low).rolling(14, min_periods=5).mean()).to_numpy(dtype=float)
    hv = np.log(ctx.close).diff().rolling(72, min_periods=24).std().to_numpy(dtype=float)
    stress_costs = CostModel(costs.fee_bps, costs.half_spread_bps, costs.impact_k, costs.multiplier * stress_mult)
    st = state or SimState(Book(capital, capital), Book(capital, capital))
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
    for i in range(first, n):
        ts = int(idx[i])
        for book, cm, is_stress in ((st.book, costs, False), (st.stress, stress_costs, True)):
            # 1) wykonanie zleceń z poprzedniego zamknięcia
            for s in sorted(book.pending, key=lambda k: book.pending[k] > 0):  # najpierw sprzedaże
                j = col[s]
                q = book.pending[s]
                if not P[i, j] or not np.isfinite(O[i, j]):
                    book.pending_age[s] = book.pending_age.get(s, 0) + 1
                    if book.pending_age[s] > risk.pending_ttl:
                        book.pending.pop(s)
                    continue
                f = execute_market(book, s, q, O[i, j], H[i, j], L[i, j], V[i, j], cm, risk, ts,
                                   book.pending_reason.get(s, "rebalance"))
                done = f.qty if f else 0.0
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
                    rec.fill(sid, f, st.decision_ids.get(s), is_stress)
                if (q < 0 and book.qty(s) <= 1e-12) or abs(rem) * O[i, j] < risk.min_notional:
                    book.pending.pop(s, None)
                    book.pending_age.pop(s, None)
                else:
                    book.pending[s] = rem
                    book.pending_age[s] = book.pending_age.get(s, 0) + 1
                    if book.pending_age[s] > risk.pending_ttl:
                        book.pending.pop(s)
            # 2) stopy w trakcie świecy (luka → wykonanie po otwarciu), 3) trailing z maksimum świecy
            for s in list(book.positions):
                j = col[s]
                if not P[i, j]:
                    continue
                f = check_stop(book, s, O[i, j], H[i, j], L[i, j], cm, ts)
                if f:
                    if not is_stress:
                        stops += f.reason == "stop"
                        trails += f.reason == "trailing_stop"
                    rec.fill(sid, f, st.decision_ids.get(s), is_stress)
                else:
                    update_trailing(book, s, H[i, j], risk)
        if prot is not None and prot.s.exited and not st.book.positions and prot.history \
                and prot.history[-1].get("event") == "exit" and "exec_equity" not in prot.history[-1]:
            shortfall = prot.record_execution(st.book.cash)  # wykonanie wyjścia może być poniżej progu
            rec.protection(sid, ts, "exit_executed", {"exec_equity": st.book.cash, "shortfall": shortfall})
        # 4) wycena na zamknięciu
        prices = {s: C[i, col[s]] for s in syms if np.isfinite(C[i, col[s]])}
        eq = st.book.value(prices)
        seq = st.stress.value(prices)
        st.book.equity = eq
        st.book.peak_equity = max(st.book.peak_equity, eq)
        st.stress.equity = seq
        if st.book.peak_equity > 0 and 1 - eq / st.book.peak_equity > risk.dd_halt:
            if not st.book.halted:
                st.book.halted_ts = int(ts)
            st.book.halted = True  # strategia przekroczyła limit obsunięcia: bez nowych zakupów
        exposure = st.book.exposure(prices)
        rec.equity(sid, ts, eq, st.book.cash, exposure, seq)
        if keep_equity:
            eq_list.append(eq)
            seq_list.append(seq)
            ts_list.append(ts)
            exp_list.append(exposure)
        targets = {syms[j]: Wn[i, j] for j in np.nonzero(Wn[i])[0]}
        force_exit = False
        if prot is not None:
            pi = _portfolio_inputs(st.book, prices, {s: atr[i, col[s]] for s in syms},
                                   {s: hv[i, col[s]] for s in syms}, eq)
            ev = prot.update(pi, ts)
            if ev:
                rec.protection(sid, ts, ev, {"equity": eq, "threshold": prot.s.threshold})
            if prot.s.exited:
                force_exit = True
                targets = {}
        # 5) decyzje na zamknięciu → zlecenia na następną świecę
        allow_buys = True
        blocked: set[str] = set()
        if risk.defensive:
            if np.isfinite(crash[i]) and crash[i] >= crash_block:
                allow_buys = False
            blocked = {syms[j] for j in range(len(syms)) if np.isfinite(manip[i, j]) and manip[i, j] >= manip_reject}
        for book in (st.book, st.stress):
            orders = orders_for_targets(book, targets, prices, risk, allow_buys=allow_buys and not force_exit,
                                        blocked=blocked)
            for s, q in orders.items():
                prev = book.pending.get(s)
                if prev is not None and math.copysign(1, prev) == math.copysign(1, q) and abs(prev - q) <= abs(q) * 0.25:
                    continue
                book.pending[s] = q
                book.pending_age[s] = 0
                reason = "protection_exit" if force_exit else ("target_exit" if targets.get(s, 0) == 0 else "rebalance")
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
