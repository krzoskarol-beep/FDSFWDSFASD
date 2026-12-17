"""Laboratorium kopiowania publicznych raportów, USD, wyłącznie symulacja."""
import argparse
import bisect
import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
import json
import math
from pathlib import Path
import re
import sys

DATA = Path(__file__).resolve().parent / "data"
OUT = DATA.parents[1] / "paper-trading" / "stock-copy"
END = "2026-09-30"
CAPITAL = 10_000.0
COST = .0015
HOUSE_DELAY = 30
DURATION = 63
EXPIRY = 120
KINDS = ("13f", "form4", "house")


@dataclass(frozen=True, order=True)
class Signal:
    filed: str
    kind: str
    leader: str
    symbols: tuple
    document: str
    reference: str
    owners: str = ""

    @property
    def available(self):
        return shift(self.filed, HOUSE_DELAY) if self.kind == "house" else self.filed

    @property
    def url(self):
        key, doc = self.document.split("/")
        if self.kind == "house":
            return f"https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/{key}/{doc}.pdf"
        return f"https://www.sec.gov/Archives/edgar/data/{key}/{doc.replace('-', '')}/{doc}-index.html"


def shift(day, n):
    return (date.fromisoformat(day) + timedelta(days=n)).isoformat()


def load(folder=DATA):
    result = set()
    for kind in KINDS:
        with (folder / f"copy_{kind}.csv").open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                s = Signal(row["filed"], kind, row["leader"], tuple(row["symbols"].split("|")),
                           row["document"], row["reference_date"], row.get("owners", ""))
                if (shift(s.filed, 0) != s.filed or shift(s.reference, 0) != s.reference
                        or s.reference > s.filed or not s.leader.strip()
                        or len(s.symbols) > (3 if kind == "13f" else 1)
                        or any(not re.fullmatch(r"[A-Z][A-Z.-]{0,9}|\?[A-Z0-9]{9}", t) for t in s.symbols)
                        or not re.fullmatch(r"\d{4}/\d+" if kind == "house"
                                            else r"\d+/\d{10}-\d{2}-\d{6}", s.document)):
                    raise ValueError(f"Niewłaściwy rekord {s.document}")
                result.add(s)
    return sorted(result)


def price(quotes, symbol, day):
    x = quotes.get(symbol, {}).get(day)
    if not isinstance(x, (float, int)) or not math.isfinite(x) or x <= 0:
        raise ValueError(f"Brak poprawnego kursu {symbol} {day}")
    return x


def schedule(signals, days, extra=0):
    """Przed początkiem badania wolno odtworzyć wyłącznie wciąż aktualny skład 13F."""
    agenda = defaultdict(list)
    for s in sorted(signals):
        i = bisect.bisect_right(days, s.available) + extra
        if i < len(days):
            agenda[i].append(s)
    return agenda


def simulate(signals, quotes, start, end, *, extra=0, fee=COST):
    if not signals or len({(s.leader, s.kind) for s in signals}) != 1:
        raise ValueError("Jeden portfel na przebieg")
    calendar = sorted(d for d in quotes["SPY"] if d <= end)
    if (start not in calendar or end not in calendar or start >= end or extra < 0
            or not 0 <= fee < 1):
        raise ValueError("Nieprawidłowy okres, opóźnienie lub koszt")
    first = calendar.index(start)
    agenda = schedule(signals, calendar, extra)
    fund = signals[0].kind == "13f"
    if fund and first not in agenda:
        previous = [i for i in agenda if i < first]
        if previous:
            latest = agenda[max(previous)][-1]
            if shift(latest.filed, EXPIRY) >= start:
                agenda[first].append(latest)
    cash = peak = CAPITAL
    positions, trades, curve = {}, [], []
    attempts = missing = skipped = 0
    exposure = worst = 0.0
    periods = []
    reports = set()
    dropped = []
    slots = 3 if fund else 5
    last = len(calendar) - 1
    for i in range(first, last + 1):
        day = calendar[i]
        batch = agenda.get(i, []) if i < last else []
        if fund and len(batch) > 1:
            raise ValueError("Dwa składy na tę samą sesję")
        for ticker, pos in list(positions.items()):
            if i == last or (fund and batch) or i >= pos["due"]:
                proceeds = pos["qty"] * price(quotes, ticker, day) * (1 - fee)
                cash += proceeds
                trades.append(dict(**pos, exit=day, proceeds=proceeds, pnl=proceeds-pos["cost"]))
                del positions[ticker]
        if fund and (batch or i == last):
            periods.append((day, cash))
        # Stały budżet na dzień, żeby kolejność nie zmieniała wielkości biletu.
        value = cash + sum(p["qty"] * price(quotes, t, day) for t, p in positions.items())
        ticket = value / slots
        unique = set()
        for s in batch:
            reports.add(s.document)
            for t in s.symbols:
                if t in unique:
                    continue
                unique.add(t)
                attempts += 1
                if t.startswith("?"):
                    missing += 1
                    dropped.append((day, t, s.document))
                    continue
                if t in positions or len(positions) >= slots or cash < .01:
                    skipped += 1
                    continue
                if fund:
                    due = bisect.bisect_right(calendar, shift(s.filed, EXPIRY))
                    if due <= i:
                        raise ValueError("Wygasły raport")
                else:
                    due = i + DURATION
                cost = min(cash, ticket)
                qty = cost / (price(quotes, t, day) * (1 + fee))
                cash -= cost
                positions[t] = dict(ticker=t, entry=day, cost=cost, qty=qty, due=due, filed=s.filed,
                                    reference=s.reference, available=s.available, source=s.url, owners=s.owners)
        held = sum(p["qty"] * price(quotes, t, day) for t, p in positions.items())
        value = cash + held
        peak = max(value, peak)
        worst = max(worst, 1-value/peak)
        if i < last:
            exposure += held/value
        curve.append(value)
    years = (date.fromisoformat(end) - date.fromisoformat(start)).days / 365.2425
    beats = sum(v1/v0 > price(quotes, "SPY", d1)/price(quotes, "SPY", d0)
                for (d0,v0),(d1,v1) in zip(periods, periods[1:]))
    return dict(beat_periods=beats, periods=max(0,len(periods)-1), name=signals[0].leader, kind=signals[0].kind, start=start, end=end, value=value,
                cagr=(value / CAPITAL)**(1 / years)-1, drawdown=worst, exposure=exposure/(last-first),
                wins=sum(t["pnl"] > 0 for t in trades), trades=trades, count=len(trades),
                reports=len(reports), missing=missing, attempts=attempts, skipped=skipped,
                dropped=dropped, curve=curve)


def benchmark(quotes, start, end, fee=COST):
    series = [price(quotes, "SPY", d) for d in sorted(quotes["SPY"]) if start <= d <= end]
    values = [CAPITAL * v / series[0] / (1 + fee) for v in series]
    values[-1] *= (1 - fee)
    peak, worst = CAPITAL, 0.
    for v in values:
        peak = max(v, peak)
        worst = max(worst, 1-v/peak)
    years = (date.fromisoformat(end) - date.fromisoformat(start)).days / 365.2425
    return dict(name="SPY", value=values[-1], cagr=(values[-1]/CAPITAL)**(1/years)-1,
                drawdown=worst, curve=values)


def compare(events, quotes, end=END):
    groups = defaultdict(list)
    for s in events:
        if s.filed <= end:
            groups[s.kind, s.leader].append(s)
    calendar = sorted(quotes["SPY"])
    if end not in calendar:
        raise ValueError("Brak końcowej sesji SPY")
    rows = []
    for years in (5, 10):
        target = date.fromisoformat(end)
        start = calendar[bisect.bisect_left(calendar, target.replace(year=target.year-years).isoformat())]
        if start > shift(target.replace(year=target.year-years).isoformat(), 5):
            raise ValueError("Za krótka historia SPY")
        base = benchmark(quotes, start, end)
        by_name = []
        for group in groups.values():
            x = simulate(group, quotes, start, end)
            delayed = simulate(group, quotes, start, end, extra=5, fee=2*COST)
            x.update(stress=delayed["cagr"], edge=x["cagr"]-base["cagr"])
            by_name.append(x)
        rows.append(dict(years=years, start=start, end=end, spy=base,
                         results=sorted(by_name, key=lambda r: -r["cagr"])))
    return rows


def main(argv=None):
    from .stock_prices import history
    from .stock_report import render
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="użyj lokalnych cen")
    parser.add_argument("--data", type=Path, default=DATA, help="folder z trzema tabelami CSV")
    parser.add_argument("--end", default=END, help="ostatnia wspólna sesja w danych")
    args = parser.parse_args(argv)
    try:
        if args.data == DATA and args.end > END:
            raise ValueError("Dalsze badanie wymaga nowszych tabel przez --data")
        events = load(args.data)
        OUT.mkdir(exist_ok=True, parents=True)
        quotes = history(events, OUT, args.end, args.offline)
        results = compare(events, quotes, args.end)
        payload = dict(mode="RESEARCH", live_ready=False, windows=results)
        for name, content in (("report.json", json.dumps(payload, ensure_ascii=False, allow_nan=False)),
                              ("panel.html", render(results))):
            tmp = OUT / (name+".tmp")
            tmp.write_text(content, encoding="utf-8")
            tmp.replace(OUT/name)
        print("Symulacja USD", OUT / "panel.html")
    except (ValueError, KeyError, OSError, TypeError, IndexError, RuntimeError) as exc:
        print(f"Przerwano badanie. {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
