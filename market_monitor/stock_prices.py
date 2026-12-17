"""Odczyt notowań do powtarzalnego badania raportów. Żadnych zleceń."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
import json
import math
from pathlib import Path
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .stock_copy import shift


def daily(raw, ticker):
    result = raw["chart"]["result"][0]
    meta = result["meta"]
    if meta.get("symbol") != ticker or meta.get("currency") != "USD":
        raise ValueError(f"Nieoczekiwany symbol lub waluta dla {ticker}")
    adjusted = result["indicators"]["adjclose"][0]["adjclose"]
    records = {}
    for stamp, price in zip(result["timestamp"], adjusted, strict=True):
        day = datetime.fromtimestamp(stamp, timezone.utc).date().isoformat()
        if price is None:
            continue
        if day in records or not math.isfinite(price) or price <= 0:
            raise ValueError(f"Nieprawidłowa sesja {ticker} {day}")
        records[day] = round(price, 7)
    if not records:
        raise ValueError(f"Pusta seria {ticker}")
    return records


def _get(ticker, start, end):
    def seconds(day):
        return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp())

    for attempt, host in enumerate(("query1", "query2")):
        url = (f"https://{host}.finance.yahoo.com/v8/finance/chart/{ticker}"
               f"?interval=1d&period1={seconds(start)}&period2={seconds(shift(end, 1))}")
        try:
            with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=40) as response:
                return daily(json.load(response), ticker)
        except (HTTPError, URLError, TimeoutError, ValueError, TypeError, KeyError, IndexError) as exc:
            if attempt:
                raise RuntimeError(f"Brak kursów {ticker}. {exc}") from exc
            sleep(3)


def first_day(end):
    d = date.fromisoformat(end)
    return shift(d.replace(year=d.year-10).isoformat(), -60)


def check_sessions(quotes, start, end):
    import exchange_calendars as xc
    cal = xc.get_calendar("XNYS", start=start, end=shift(end, 2))
    expected = {d.date().isoformat() for d in cal.sessions_in_range(start, end)}
    actual = {d for d in quotes["SPY"] if start <= d <= end}
    if actual != expected:
        raise ValueError("Sesje SPY nie zgadzają się z kalendarzem NYSE")


def history(events, folder, end, offline):
    start = first_day(end)
    cache = Path(folder) / f"prices-{end}"
    if not offline:
        cache.mkdir(exist_ok=True, parents=True)
    tickers = {t for e in events if e.filed <= end for t in e.symbols if not t.startswith("?")}
    tickers.add("SPY")

    def read(ticker):
        path = cache / f"{ticker}.json"
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
        if offline:
            raise ValueError(f"Brak lokalnej historii {ticker}")
        records = _get(ticker, start, end)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(records, allow_nan=False), encoding="utf-8")
        tmp.replace(path)
        return records

    ordered = sorted(tickers)
    with ThreadPoolExecutor(max_workers=3) as pool:
        quotes = dict(zip(ordered, pool.map(read, ordered)))
    check_sessions(quotes, start, end)
    return quotes
