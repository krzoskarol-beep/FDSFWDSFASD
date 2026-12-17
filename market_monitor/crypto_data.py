"""Odczyt publicznych danych Hyperliquid. Bez autoryzacji, przekierowań i zleceń."""
import json
import math
import re
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

BOARD = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"
COINS = ("BTC", "ETH", "SOL")
BAR = 900_000
DAY = 86_400_000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Przekierowanie źródła danych")


def _read(request):
    for attempt in range(3):
        try:
            with build_opener(NoRedirect()).open(request, timeout=30) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))


def address(value):
    if not isinstance(value, str) or not re.fullmatch(r"0x[0-9a-fA-F]{40}", value):
        raise ValueError("Wymagany publiczny adres 0x + 40 cyfr hex")
    return value.lower()


def number(value):
    x = float(value)
    if not math.isfinite(x) or isinstance(value, bool):
        raise ValueError("Nieprawidłowa liczba")
    return x


def price(value):
    x = number(value)
    if x <= 0:
        raise ValueError("Nieprawidłowa cena")
    return x


def candidates(rows, limit):
    """Wybór do badania, bez informacji o przyszłej skuteczności."""
    ranked = {}
    for row in rows:
        try:
            user = address(row["ethAddress"])
            equity = number(row["accountValue"])
            periods = dict(row["windowPerformances"])
            week, month, total = (periods[w] for w in ("week", "month", "allTime"))
            if equity < 10000 or min(number(w["pnl"]) for w in (week, month, total)) <= 0:
                continue
            if number(week["vlm"]) <= 0 or not 0 < number(month["vlm"]) <= 30 * equity:
                continue
            w, m = number(week["roi"]), number(month["roi"])
            if 0 < w <= 1 and 0 < m <= 1:
                ranked[user] = (min(w * 4, m), m, w)
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
    if not ranked:
        raise ValueError("Brak kandydatów lub zmiana formatu rankingu")
    return {u: {"month": ranked[u][1], "week": ranked[u][2]}
            for u in sorted(ranked, key=lambda u: (ranked[u], u), reverse=True)[:limit]}


def discover(limit):
    return candidates(_read(BOARD)["leaderboardRows"], limit)


def info(kind, *, user=None, coin=None, start=None, end=None, aggregate=False):
    # Protokół /info wymaga POST również dla zapytań wyłącznie do odczytu.
    if kind in ("userFillsByTime", "candleSnapshot", "fundingHistory"):
        if not (type(start) is int and type(end) is int and 0 <= start < end):
            raise ValueError("Nieprawidłowy zakres")
        window = {"startTime": start, "endTime": end - 1}
    if kind == "userFillsByTime":
        query = {"type": kind, "user": address(user), **window}
        if aggregate is True:
            query["aggregateByTime"] = True
    elif kind == "candleSnapshot" and coin in COINS:
        query = {"type": kind, "req": {"coin": coin, "interval": "15m", **window}}
    elif kind == "fundingHistory" and coin in COINS:
        query = {"type": kind, "coin": coin, **window}
    elif kind == "clearinghouseState":
        query = {"type": kind, "user": address(user)}
    elif kind == "allMids":
        query = {"type": kind}
    else:
        raise ValueError("Niedozwolone zapytanie")
    return _read(Request("https://api.hyperliquid.xyz/info", data=json.dumps(query).encode(),
                         headers={"Content-Type": "application/json"}))


def bars(start, end):
    result = {}
    for coin in COINS:
        rows = info("candleSnapshot", coin=coin, start=start, end=end)
        series = {}
        for row in rows:
            t = row["t"]
            if t >= end:
                continue
            if (row["s"] != coin or row["i"] != "15m" or row["T"] != t + BAR - 1
                    or t in series or t < start or t % BAR):
                raise ValueError(f"{coin}: niezgodna świeca")
            series[t] = (price(row["o"]), price(row["c"]))
        if set(series) != set(range(start, end, BAR)):
            raise ValueError(f"{coin}: niepełne notowania")
        result[coin] = series
    return result


def longs(user, now):
    state = info("clearinghouseState", user=user)
    if abs(now - state["time"]) > 120_000:
        raise ValueError("Nieświeże pozycje")
    positions = {}
    if not isinstance(state["assetPositions"], list):
        raise ValueError("Brak pozycji")
    for item in state["assetPositions"]:
        p = item["position"]
        coin = p["coin"]
        if coin in positions:
            raise ValueError("Podwójna pozycja")
        positions[coin] = number(p["szi"])
    return sorted(c for c in COINS if positions.get(c, 0) > 0)
