"""Sesja WebSocket na wirtualnych rachunkach. Brak kluczy i obsługi zleceń."""
from concurrent.futures import ThreadPoolExecutor
import json
import time

from . import crypto_data as data
from .crypto_copy import clock, ERRORS
from .crypto_data import COINS, address, number, price
from .crypto_perps import Book, HOUR, RESEARCH_MODES, rates, targets
from .crypto_study import guard, save, write

LAG = 2000
STALE = 15_000


def subscriptions(users):
    users = [address(u) for u in users]
    if not 1 <= len(users) <= 10 or len(set(users)) != len(users):
        raise ValueError("Podaj od 1 do 10 różnych adresów")
    subs = [dict(type="clearinghouseState", user=u, dex="") for u in users]
    subs.extend(dict(type="bbo", coin=c) for c in COINS)
    return [json.dumps(dict(method="subscribe", subscription=sub)) for sub in subs]


def hour_rates(hour, coins):
    values = {}
    for c in coins:
        guard()
        rows = data.info("fundingHistory", coin=c, start=hour, end=hour+60_000)
        values[c] = rates(rows, c, hour, hour+60_000)[hour]
    return values


class Stream:
    def __init__(self, users, now):
        self.users = users
        self.books = [Book(m) for m in RESEARCH_MODES]
        self.started = now
        self.last, self.sides, self.pending, self.active, self.quotes = {}, {}, {}, {}, {}
        self.bbo = {}
        self.hour = now // HOUR * HOUR
        self.carry = None
        self.gaps = 0

    def reset(self):
        self.gaps += 1
        self.last.clear()
        self.quotes.clear()
        self.bbo.clear()
        self.pending.clear()
        self.sides.clear()
        self.active.clear()

    def receive(self, packet, now):
        channel = packet["channel"]
        if channel == "error":
            raise ValueError("Odrzucono subskrypcję")
        if channel not in ("clearinghouseState", "bbo"):
            return
        payload = packet["data"]
        if channel == "bbo":
            key, t = payload["coin"], payload["time"]
            if key not in COINS:
                raise ValueError("Nieznany instrument")
        else:
            key = address(payload["user"])
            if key not in self.users or payload["dex"] != "":
                raise ValueError("Nieznany portfel")
            state = payload["clearinghouseState"]
            t = state["time"]
        if type(t) is not int or not -1000 <= now-t <= STALE:
            raise ValueError("Nieświeże dane")
        if t < self.last.get(key, 0):
            return
        if channel == "bbo":
            bid, ask = [price(x["px"]) for x in payload["bbo"]]
            if bid > ask:
                raise ValueError("Błędny spread")
            self.quotes[key] = (bid+ask)/2
            self.bbo[key] = (bid, ask)
        else:
            positions = {}
            for item in state["assetPositions"]:
                pos = item["position"]
                c = pos["coin"]
                if c in positions:
                    raise ValueError("Podwójna pozycja")
                positions[c] = number(pos["szi"])
            for c in COINS:
                size = positions.get(c, 0)
                direction = int(size > 0) - int(size < 0)
                pair = key, c
                if pair in self.sides and direction != self.sides[pair]:
                    self.pending[pair] = now + LAG, direction
                self.sides[pair] = direction
        self.last[key] = t

    def ready(self, now):
        return all(now-self.last.get(k, now-STALE-1) <= STALE for k in (*self.users, *COINS))

    def tick(self, now, pool):
        if not self.ready(now):
            return False
        hour = now // HOUR * HOUR
        if self.hour != hour:
            if hour != self.hour + HOUR:
                raise RuntimeError("Zbyt długa luka w finansowaniu")
            coins = sorted({c for b in self.books for _, c in b.positions})
            if coins:
                if self.carry is None:
                    if now < hour + 5000:
                        return False
                    self.carry = (pool.submit(hour_rates, hour, coins), dict(self.quotes))
                task, quotes = self.carry
                if not task.done():
                    return False
                try:
                    values = task.result()
                except ERRORS as exc:
                    raise RuntimeError("Brak stawki finansowania") from exc
                for b in self.books:
                    for c, rate in values.items():
                        b.fund(c, rate, quotes[c])
                self.carry = None
            self.hour = hour
        for pair, (due, side) in list(self.pending.items()):
            if self.last[pair[1]] >= due and now >= due:
                self.active[pair] = side
                del self.pending[pair]
        for b in self.books:
            b.adjust(now, targets(b.mode, self.users, self.active), self.quotes, bbo=self.bbo)
        return True

    def snapshot(self, now, status):
        return dict(schema_version=2, start=self.started, time=now, status=status, gaps=self.gaps,
                    prospective=True, no_detected_gaps=self.gaps == 0,
                    leaders=self.users, mids=self.quotes, bbo=self.bbo, live_ready=False,
                    books=[dict(**b.summary(), open=list(b.positions.values()), trades=b.trades)
                           for b in self.books])


def watch(users, folder, seconds=None):
    from websockets.sync.client import connect
    from websockets.exceptions import WebSocketException
    from .crypto_panel import render_stream
    commands = subscriptions(users)
    sim = Stream(users, clock())
    journal = folder / f"session-{sim.started}.json"
    last_save = 0
    failures = 0

    def publish(status):
        snap = sim.snapshot(clock(), status)
        save(journal, snap)
        write(folder / "stream.html", render_stream(snap))

    def running():
        return seconds is None or clock() - sim.started < seconds * 1000

    print(f"WebSocket PAPER | {len(users)} adresów | {folder / 'stream.html'}", flush=True)
    publish("Łączenie")
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            while running():
                guard()
                try:
                    with connect("wss://api.hyperliquid.xyz/ws", open_timeout=12,
                                 close_timeout=3, max_size=2**22) as ws:
                        for cmd in commands:
                            ws.send(cmd)
                        begin = clock()
                        while running():
                            guard()
                            packet = json.loads(ws.recv(timeout=10))
                            now = clock()
                            sim.receive(packet, now)
                            if not sim.ready(now):
                                if now - begin > STALE:
                                    raise ValueError("Luka w odczycie")
                                continue
                            guard()
                            if sim.tick(now, pool):
                                failures = 0
                                if now - last_save >= 3000:
                                    publish("Odbieram dane")
                                    last_save = now
                except (*ERRORS, WebSocketException) as exc:
                    guard()
                    sim.reset()
                    failures += 1
                    publish("Przerwa w danych")
                    if failures >= 5:
                        raise RuntimeError("Pięć przerw w danych z rzędu") from exc
                    time.sleep(min(2**failures, 30))
        finally:
            publish("Zatrzymano")
    return sim

