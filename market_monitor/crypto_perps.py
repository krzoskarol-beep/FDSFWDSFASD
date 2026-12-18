"""Symulacja pozycji kierunkowych na kontraktach BTC, ETH i SOL."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .crypto_data import BAR, COINS, price, number
from .crypto_replay import signals

INITIAL = 10_000
TICKET = 2_000
FEE = 0.00045
SLIP = 0.0005
HOUR = 3_600_000
# Zachowaj kolejność i alokacje pierwotnego porównania.
MODES = ("Lider", "Top 10", "Zgodność 5+")
RESEARCH_MODES = MODES + ("Top 3", "Top 5", "Zgodność 3+")
GROUP_SIZE = {"Lider": 1, "Top 10": 10, "Top 3": 3, "Top 5": 5}
VOTE_MIN = {"Zgodność 5+": 5, "Zgodność 3+": 3}


def rates(rows, coin, start, end):
    result = {}
    for row in rows:
        t = row["time"]
        h = t // HOUR * HOUR
        if type(t) is not int or row["coin"] != coin or h in result or t-h > 60_000:
            raise ValueError("Niespójna stawka finansowania")
        result[h] = number(row["fundingRate"])
    if set(result) != set(range(-(-start // HOUR)*HOUR, end, HOUR)):
        raise ValueError("Niepełna historia finansowania")
    return result


def vote(sides, minimum=5):
    counts = Counter(sides)
    for side in (1, -1):
        if counts[side] >= minimum and counts[side] > counts[-side]:
            return side
    return 0


def targets(mode, users, active):
    if mode in VOTE_MIN:
        minimum = VOTE_MIN[mode]
        return {(f"{minimum}+", c): vote(
            (active.get((u, c), 0) for u in users), minimum) for c in COINS}
    if mode not in GROUP_SIZE:
        raise ValueError("Nieznana strategia")
    return {(u, c): active.get((u, c), 0)
            for u in users[:GROUP_SIZE[mode]] for c in COINS}


class BookInsolvent(ValueError):
    """Paper capital exhausted; not an exchange liquidation model."""


@dataclass
class Book:
    mode: str
    slip: float = SLIP
    balance: float = INITIAL
    equity: float = INITIAL
    peak: float = INITIAL
    dd: float = 0.
    positions: dict = field(default_factory=dict)
    trades: list = field(default_factory=list)
    curve: list = field(default_factory=list)
    rejected: int = 0
    blocked: dict = field(default_factory=dict)
    gross_exposure: float = 0.
    peak_exposure: float = 0.
    exit_cost: float = 0.
    open_pnl: float = 0.

    def __post_init__(self):
        if self.mode not in RESEARCH_MODES or not 0 <= number(self.slip) < 1:
            raise ValueError("Nieznana strategia lub poślizg")

    def execution(self, coin, side, quotes, bbo=None):
        """Historical mid/open proxy; streaming uses executable bid/ask plus impact."""
        q = price(quotes[coin])
        if bbo is not None:
            bid, ask = (price(x) for x in bbo[coin])
            if not bid <= q <= ask:
                raise ValueError("Niespójny spread")
            q = ask if side == 1 else bid
        return q * (1 + side*self.slip)

    def valuation(self, quotes, bbo=None):
        gross = unrealized = exit_cost = 0.
        for (_, c), p in self.positions.items():
            q = price(quotes[c])
            notional = abs(p["qty"]) * q
            gross += notional
            unrealized += p["qty"] * (q - p["entry"])
            out = self.execution(c, -p["side"], quotes, bbo)
            exit_cost += abs(p["qty"]) * (abs(q-out) + out*FEE)
        return gross, unrealized, exit_cost

    def mark(self, quotes, bbo=None):
        self.gross_exposure, self.open_pnl, self.exit_cost = self.valuation(quotes, bbo)
        self.peak_exposure = max(self.peak_exposure, self.gross_exposure)
        self.equity = self.balance + self.open_pnl
        self.peak = max(self.peak, self.equity)
        self.dd = max(self.dd, 1 - self.equity / self.peak)
        if self.equity <= 0:
            raise BookInsolvent("Wyczerpany kapitał")

    def fund(self, coin, rate, quote):
        for (_, c), p in self.positions.items():
            if coin == c:
                cash = -p["qty"] * price(quote) * number(rate)
                p["funding"] += cash
                self.balance += cash

    def adjust(self, t, desired, quotes, final=False, bbo=None):
        # Validate every incoming target and the relevant market prices before
        # touching the ledger (including the closing leg of a reversal).
        for key, side in desired.items():
            if type(side) is not int or side not in (-1, 0, 1) or key[1] not in COINS:
                raise ValueError("Nieprawidłowy sygnał")
        for c in {key[1] for key in (*self.positions, *desired) if key in self.positions or desired.get(key)}:
            self.execution(c, 1, quotes, bbo)
            self.execution(c, -1, quotes, bbo)
        for key, p in list(self.positions.items()):
            if desired.get(key, 0) == p["side"]:
                continue
            q = price(quotes[p["coin"]])
            out = self.execution(p["coin"], -p["side"], quotes, bbo)
            fee = abs(p["qty"]) * out * FEE
            gain = p["qty"] * (out - p["entry"]) - fee
            self.balance += gain
            self.trades.append(dict(**p, exit=out, end=t, forced=final, fees=p["fee"] + fee,
                                    slip=(abs(p["entry"]-p["ref"]) + abs(q-out))*abs(p["qty"]),
                                    net=gain - p["fee"] + p["funding"]))
            del self.positions[key]
        # Nie ponawiaj odrzuconego sygnału po każdym ticku; wymagana zmiana kierunku.
        for key, side in list(self.blocked.items()):
            if desired.get(key, 0) != side:
                del self.blocked[key]
        for key, side in desired.items():
            if not side or key in self.positions or key in self.blocked:
                continue
            user, c = key
            q = price(quotes[c])
            entry = self.execution(c, side, quotes, bbo)
            size = TICKET / GROUP_SIZE.get(self.mode, 1)
            qty = side * size / entry
            # Konserwatywny limit nowych wejść: bez dźwigni, z rezerwą
            # prowizji i modelowanego zamknięcia wszystkich pozycji.
            gross, unrealized, exit_cost = self.valuation(quotes, bbo)
            new_gross = abs(qty) * q
            out = self.execution(c, -side, quotes, bbo)
            new_close_cost = abs(qty) * (abs(q-out) + out*FEE)
            available = (self.balance + unrealized - exit_cost - size*FEE
                         + qty*(q-entry) - new_close_cost)
            if gross + new_gross > available:
                self.rejected += 1
                self.blocked[key] = side
                continue
            self.positions[key] = dict(user=user, coin=c, side=side, start=t, ref=q, entry=entry,
                                       fee=size*FEE, qty=side*size/entry, funding=0.)
            self.balance -= size*FEE
        self.mark(quotes, bbo)

    def summary(self):
        n = len(self.trades)
        wins = sum(r["net"] > 0 for r in self.trades)
        closed_pnl = sum(r["net"] for r in self.trades)
        fees = sum(r["fees"] for r in self.trades) + sum(p["fee"] for p in self.positions.values())
        slip = sum(r["slip"] for r in self.trades) + sum(
            abs(p["qty"]) * abs(p["entry"] - p["ref"]) for p in self.positions.values())
        funding = sum(r["funding"] for r in self.trades) + sum(
            p["funding"] for p in self.positions.values())
        wins_usd = sum(max(0., r["net"]) for r in self.trades)
        losses_usd = -sum(min(0., r["net"]) for r in self.trades)
        return dict(mode=self.mode, pnl=self.equity-INITIAL, roi=self.equity/INITIAL-1,
                    equity=self.equity, dd=self.dd, wins=wins, count=n, hit=wins/n if n else 0,
                    fees=fees, slip=slip, funding=funding,
                    gross_pnl=self.equity-INITIAL + fees + slip - funding,
                    closed_pnl=closed_pnl, open_net=self.open_pnl + sum(
                        p["funding"] - p["fee"] for p in self.positions.values()),
                    closeout_equity=self.equity-self.exit_cost,
                    estimated_exit_cost=self.exit_cost, gross_exposure=self.gross_exposure,
                    peak_exposure=self.peak_exposure, rejected=self.rejected,
                    profit_factor=wins_usd/losses_usd if losses_usd else None,
                    turnover=sum(abs(r["qty"])*(r["entry"]+r["exit"]) for r in self.trades)
                    + sum(abs(p["qty"])*p["entry"] for p in self.positions.values()))


def simulate(events, bars, funding, start, end, mode=MODES[0], slip=SLIP):
    users = list(events)
    if not 1 <= len(users) <= 10 or start >= end or start % BAR or end % BAR:
        raise ValueError("Nieprawidłowy okres lub liczba adresów")
    schedule = defaultdict(dict)
    for u, changes in events.items():
        for (t, c), side in changes.items():
            schedule[t][u, c] = side
    book = Book(mode, slip)
    active = {}
    book.curve.append((start, INITIAL))
    for t in range(start, end, BAR):
        opening = {c: bars[c][t][0] for c in COINS}
        closing = {c: bars[c][t][1] for c in COINS}
        if t % HOUR == 0:
            for c in COINS:
                book.fund(c, funding[c][t], opening[c])
        if t in schedule:
            active.update(schedule[t])
            book.adjust(t, targets(mode, users, active), opening)
        book.mark(closing)
        if t + BAR == end:
            book.adjust(end, {}, closing, final=True)
        book.curve.append((t + BAR, book.equity))
    return book


def evaluate(user, rows, bars, funding, start, split):
    changes = signals(rows, start, split, signed=True)
    if not any(changes.values()):
        return None
    book = simulate({user: changes}, bars, funding, start, split)
    r = book.summary()
    other = r["pnl"] - max([0.] + [t["net"] for t in book.trades])
    score = other/INITIAL * r["hit"] / (0.01 + r["dd"]) if other > 1e-8 else other/INITIAL - r["dd"]
    return dict(r, user=user, robust=other, score=score, eligible=r["wins"] >= 2 and other > 1e-8)


def rank(results):
    return sorted(results, key=lambda x: (x["eligible"], x["score"], x["roi"], x["user"]),
                  reverse=True)[:100]


def compare(raw, bars, funding, split, end, delay=60_000, slip=SLIP, modes=MODES):
    events = {u: signals(rows, split, end, signed=True, delay=delay, paged=True)
              for u, rows in raw.items()}
    return [simulate(events, bars, funding, split, end, m, slip) for m in modes]



def benchmark(bars, funding, start, end, slip=SLIP):
    """60% równo w LONG BTC/ETH/SOL, 40% gotówki; te same koszty."""
    events = {"benchmark": {(start, c): 1 for c in COINS}}
    result = simulate(events, bars, funding, start, end, MODES[0], slip)
    return dict(result.summary(), mode="Kup i trzymaj 60%", curve=result.curve,
                trades=result.trades)
