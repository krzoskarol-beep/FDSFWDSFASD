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
MODES = ("Lider", "Top 10", "Zgodność 5+")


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


def vote(sides):
    counts = Counter(sides)
    for side in (1, -1):
        if counts[side] >= 5 and counts[side] > counts[-side]:
            return side
    return 0


def targets(mode, users, active):
    if mode == MODES[2]:
        return {("5+", c): vote(active.get((u, c), 0) for u in users) for c in COINS}
    if mode not in MODES:
        raise ValueError("Nieznana strategia")
    group = users[:1] if mode == MODES[0] else users
    return {(u, c): active.get((u, c), 0) for u in group for c in COINS}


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

    def mark(self, quotes):
        self.equity = self.balance + sum(
            p["qty"] * (price(quotes[c]) - p["entry"]) for (_, c), p in self.positions.items())
        self.peak = max(self.peak, self.equity)
        self.dd = max(self.dd, 1 - self.equity / self.peak)
        if self.equity <= 0:
            raise ValueError("Wyczerpany kapitał")

    def fund(self, coin, rate, quote):
        for (_, c), p in self.positions.items():
            if coin == c:
                cash = -p["qty"] * price(quote) * number(rate)
                p["funding"] += cash
                self.balance += cash

    def adjust(self, t, desired, quotes, final=False):
        for key, p in list(self.positions.items()):
            if desired.get(key, 0) == p["side"]:
                continue
            q = price(quotes[p["coin"]])
            out = q * (1 - p["side"] * self.slip)
            fee = abs(p["qty"]) * out * FEE
            gain = p["qty"] * (out - p["entry"]) - fee
            self.balance += gain
            self.trades.append(dict(**p, exit=out, end=t, forced=final, fees=p["fee"] + fee,
                                    slip=(p["ref"] + q)*abs(p["qty"])*self.slip,
                                    net=gain - p["fee"] + p["funding"]))
            del self.positions[key]
        for key, side in desired.items():
            if not side or key in self.positions:
                continue
            user, c = key
            q = price(quotes[c])
            entry = q * (1 + side * self.slip)
            size = TICKET / (10 if self.mode == MODES[1] else 1)
            self.positions[key] = dict(user=user, coin=c, side=side, start=t, ref=q, entry=entry,
                                       fee=size*FEE, qty=side*size/entry, funding=0.)
            self.balance -= size*FEE
        self.mark(quotes)

    def summary(self):
        n = len(self.trades)
        wins = sum(r["net"] > 0 for r in self.trades)
        return dict(mode=self.mode, pnl=self.equity-INITIAL, roi=self.equity/INITIAL-1,
                    equity=self.equity, dd=self.dd, wins=wins, count=n, hit=wins/n if n else 0,
                    fees=sum(r["fees"] for r in self.trades), slip=sum(r["slip"] for r in self.trades),
                    funding=sum(r["funding"] for r in self.trades))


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


def compare(raw, bars, funding, split, end, delay=60_000, slip=SLIP):
    events = {u: signals(rows, split, end, signed=True, delay=delay, paged=True)
              for u, rows in raw.items()}
    return [simulate(events, bars, funding, split, end, m, slip) for m in MODES]
