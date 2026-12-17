"""Porównanie kierunku pozycji z własnym rachunkiem badawczym w USD."""
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from .crypto_data import BAR, COINS, price

CASH = 100.0
TICKET = 20.0
FEE = 0.001
SLIP = 0.001
SHARE = 0.10
DELAY = 60_000


@dataclass
class Book:
    cash: float = CASH
    peak: float = CASH
    drawdown: float = 0
    equity: float = CASH
    positions: dict = field(default_factory=dict)
    trades: list = field(default_factory=list)

    def change(self, t, coin, opened, quote):
        quote = price(quote)
        if opened:
            if coin in self.positions or self.cash < TICKET:
                return
            px = quote * (1 + SLIP)
            qty = TICKET / (px * (1 + FEE))
            self.positions[coin] = {"qty": qty, "entry": px, "time": t}
            self.cash -= TICKET
        elif coin in self.positions:
            pos = self.positions.pop(coin)
            px = quote * (1 - SLIP)
            net = pos["qty"] * px * (1 - FEE) - TICKET
            share = SHARE * max(0, net)
            self.cash += TICKET + net - share
            self.trades.append(dict(coin=coin, **pos, exit_time=t, exit=px,
                                    profit_share=share, pnl=net - share))

    def mark(self, quotes):
        self.equity = self.cash + sum(p["qty"] * price(quotes[c]) for c, p in self.positions.items())
        self.peak = max(self.peak, self.equity)
        self.drawdown = max(self.drawdown, 1 - self.equity / self.peak)

    def report(self):
        return dict(equity=self.equity, pnl=self.equity - CASH, drawdown=self.drawdown,
                    closed=len(self.trades), wins=sum(t["pnl"] > 0 for t in self.trades),
                    open=self.positions, trades=self.trades)


def signals(rows, start, end, *, signed=False, delay=DELAY, paged=False):
    """Zachowaj kolejność API przy równoczesnych wykonaniach i sprawdź ciągłość."""
    if not isinstance(rows, list) or len(rows) >= (10000 if paged else 2000):
        raise ValueError("Niepełna historia lub limit wykonań")

    def direction(size):
        if signed:
            return int(size > 0) - int(size < 0)
        return size > 0

    current, seen, buckets = {}, {}, {}
    for row in sorted(rows, key=lambda r: r["time"]):
        coin, t = row["coin"], row["time"]
        if coin not in COINS:
            continue
        if type(t) is not int or not start <= t < end or row["side"] not in ("A", "B"):
            raise ValueError("Błędne wykonanie")
        if type(row["tid"]) is not int:
            raise ValueError("Brak identyfikatora wykonania")
        key = coin, row["tid"]
        if key in seen:
            if seen[key] != row:
                raise ValueError("Sprzeczne wykonania")
            continue
        seen[key] = row
        try:
            before, qty = Decimal(str(row["startPosition"])), Decimal(str(row["sz"]))
        except InvalidOperation as exc:
            raise ValueError("Błędna ilość") from exc
        if not before.is_finite() or not qty.is_finite() or qty <= 0:
            raise ValueError("Błędna ilość")
        if current.get(coin, before) != before:
            raise ValueError(f"{coin}: luka w pozycji lidera")
        after = before + (qty if row["side"] == "B" else -qty)
        current[coin] = after
        # Zmiana wielkości otwartej pozycji nie powoduje kolejnych zakupów.
        at = ((t + delay + BAR - 1) // BAR) * BAR
        first = buckets.get((at, coin), (direction(before), None))[0]
        buckets[at, coin] = first, direction(after)
    return {(at, c): new for (at, c), (old, new) in buckets.items() if old != new and at < end}


def replay(rows, series, start, end):
    events = signals(rows, start, end)
    book = Book()
    for t in range(start, end, BAR):
        for coin in COINS:
            if (t, coin) in events:
                book.change(t, coin, events[t, coin], series[coin][t][0])
        book.mark({c: series[c][t][1] for c in book.positions})
    return book.report()


def forward(samples):
    """Pierwszy pomiar to stan odniesienia. Cena pochodzi z odczytu po obserwacji."""
    book = Book()
    previous = None
    last = None
    gaps = 0
    for t, active, quotes in samples:
        if last is not None:
            if t <= last:
                raise ValueError("Nieuporządkowane obserwacje")
            gap = t - last > 2 * BAR
            gaps += int(gap)
            for c in COINS:
                if c not in active:
                    book.change(t, c, False, quotes[c])
                elif not gap and c not in previous:
                    book.change(t, c, True, quotes[c])
        book.mark(quotes)
        previous, last = active, t
    return dict(book.report(), gaps=gaps, last=last)
