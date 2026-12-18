"""Sesja WebSocket na wirtualnych rachunkach. Brak kluczy i obsługi zleceń."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import math
import json
import time

from . import crypto_data as data
from .crypto_copy import clock, ERRORS
from .crypto_data import BAR, COINS, address, number, price
from .crypto_perps import Book, BookInsolvent, HOUR, INITIAL, RESEARCH_MODES, rates, targets
from .crypto_study import guard, save, write
from .crypto_session import session_store

LAG = 2000
STALE = 15_000
MAX_CATCHUP_HOURS = 24
CHECKPOINT_VERSION = 1


def subscriptions(users):
    users = [address(u) for u in users]
    if not 1 <= len(users) <= 10 or len(set(users)) != len(users):
        raise ValueError("Podaj od 1 do 10 różnych adresów")
    subs = [dict(type="clearinghouseState", user=u, dex="") for u in users]
    subs.extend(dict(type="bbo", coin=c) for c in COINS)
    return [json.dumps(dict(method="subscribe", subscription=sub)) for sub in subs]


def funding_events(first, last, coins):
    """Complete hours incl. last; use opening quote proxy, not oracle."""
    if first % HOUR or last % HOUR or not 0 <= first <= last or (
            last-first)//HOUR >= MAX_CATCHUP_HOURS:
        raise ValueError("Nieprawidłowe okno fundingu")
    result = {h: {} for h in range(first, last+HOUR, HOUR)}
    for c in coins:
        guard()
        rows = data.info("fundingHistory", coin=c, start=first, end=last+60_000)
        values = rates(rows, c, first, last+60_000)
        guard()
        candles = data.info("candleSnapshot", coin=c, start=first, end=last+BAR)
        opens = {}
        for row in candles:
            t = row["t"]
            if type(t) is not int or not first <= t < last+BAR or t % BAR:
                raise ValueError("Nieprawidłowa świeca fundingu")
            if row["s"] != c or row["i"] != "15m" or row["T"] != t+BAR-1:
                raise ValueError("Niespójne ceny fundingu")
            if t % HOUR == 0:
                if t in opens:
                    raise ValueError("Podwójna cena fundingu")
                opens[t] = price(row["o"])
        if set(opens) != set(result):
            raise ValueError("Brak ceny otwarcia godziny fundingu")
        for h in result:
            result[h][c] = (values[h], opens[h])
    return result


def pack_book(book):
    # JSON cannot encode tuple keys; store values and blocked triplets explicitly.
    state = {k: v for k, v in vars(book).items() if k not in ("positions", "blocked")}
    state["positions"] = list(book.positions.values())
    state["blocked"] = [[u, c, side] for (u, c), side in book.blocked.items()]
    return state


def unpack_book(state, users):
    state = dict(state)
    for field in ("balance", "equity", "peak", "dd", "gross_exposure", "peak_exposure", "exit_cost", "open_pnl"):
        state[field] = number(state[field])
    raw = state.pop("positions")
    positions = {}
    for p in raw:
        key = p["user"], p["coin"]
        if key in positions or key[1] not in COINS or key[0] not in (*users, "3+", "5+"):
            raise ValueError("Nieprawidłowa pozycja checkpointu")
        if p["side"] not in (-1, 1) or number(p["qty"])*p["side"] <= 0:
            raise ValueError("Nieprawidłowa ilość checkpointu")
        for name in ("entry", "ref"):
            price(p[name])
        number(p["funding"])
        number(p["fee"])
        positions[key] = p
    blocked = {}
    for u, c, side in state.pop("blocked"):
        if (u, c) in blocked or c not in COINS or u not in (*users, "3+", "5+") or side not in (-1, 1):
            raise ValueError("Nieprawidłowy odrzucony sygnał")
        blocked[u, c] = side
    book = Book(**state, positions=positions, blocked=blocked)
    expected = INITIAL + sum(number(t["net"]) for t in book.trades) + sum(
        number(p["funding"]) - number(p["fee"]) for p in positions.values())
    if (not math.isclose(book.balance, expected, abs_tol=1e-6) or
            not math.isclose(book.equity, book.balance+book.open_pnl, abs_tol=1e-6)):
        raise ValueError("Niezgodność księgowa checkpointu")
    return book


def clone_book(book):
    # Closed trades are immutable; only open positions and map/list containers mutate.
    return replace(book, positions={k: dict(v) for k, v in book.positions.items()},
                   blocked=dict(book.blocked), trades=list(book.trades), curve=list(book.curve))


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
        self.gap_log = []
        self.funding_log = []
        self.last_good = None
        self.needs_baseline = True
        self.restarts = 0
        self.observed_ms = 0

    def reset(self, now=None, reason="Przerwa w danych"):
        now = (self.last_good if self.last_good is not None else self.started) if now is None else now
        if not self.gap_log or self.gap_log[-1]["end"] is not None:
            self.gaps += 1
            self.gap_log.append(dict(start=self.last_good if self.last_good is not None else self.started,
                                     detected=now, end=None, reason=reason))
        if self.carry is not None:
            self.carry[0].cancel()
            self.carry = None
        self.needs_baseline = True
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
        # Detect a hole even if the very packet that arrived would otherwise
        # make all sources appear fresh again.
        previous = self.last.get(key)
        if previous is not None and t-previous > STALE:
            self.reset(now, "Luka źródła: " + key)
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
        if self.last_good is not None and now < self.last_good:
            raise RuntimeError("Cofnięty zegar sesji")
        hour = now // HOUR * HOUR
        if hour < self.hour:
            raise RuntimeError("Cofnięty zegar fundingu")
        funded = {}
        coins = sorted({c for b in self.books for _, c in b.positions})
        if hour != self.hour and coins:
            if (hour-self.hour)//HOUR > MAX_CATCHUP_HOURS:
                raise RuntimeError("Luka fundingu ponad 24h; checkpoint pozostaje, wymagana ręczna weryfikacja")
            if now < hour + 5000:
                return False
            if self.carry is None:
                self.carry = (pool.submit(funding_events, self.hour+HOUR, hour, coins), hour)
            task, requested_hour = self.carry
            if not task.done():
                return False
            if requested_hour != hour:
                self.carry = None
                return False
            try:
                funded = task.result()
            except (*ERRORS, RuntimeError) as exc:
                self.carry = None
                raise ValueError("Brak pełnego fundingu; bez zmiany salda") from exc
            expected_hours = set(range(self.hour+HOUR, hour+HOUR, HOUR))
            if set(funded) != expected_hours or any(set(v) != set(coins) for v in funded.values()):
                self.carry = None
                raise ValueError("Niepełny funding; bez zmiany salda")
            funded = {h: {c: (number(r), price(q)) for c, (r, q) in v.items()}
                      for h, v in funded.items()}

        # All six portfolios advance together or not at all.
        books = [clone_book(b) for b in self.books]
        active, pending = dict(self.active), dict(self.pending)
        if self.needs_baseline:
            active.clear()
            pending.clear()
        else:
            for pair, (due, side) in list(pending.items()):
                if self.last[pair[1]] >= due and now >= due:
                    active[pair] = side
                    del pending[pair]
        for b in books:
            for h, values in sorted(funded.items()):
                for c, (rate, quote) in values.items():
                    b.fund(c, rate, quote)
            # A disconnected period is not replayed as trades. Existing paper
            # exposure is held through the gap, then closed at the first fresh BBO.
            try:
                b.adjust(now, targets(b.mode, self.users, active), self.quotes, bbo=self.bbo)
            except BookInsolvent as exc:
                raise RuntimeError(f"Stop ryzyka PAPER: {b.mode}; ostatni checkpoint zachowany") from exc
        if not self.needs_baseline and self.last_good is not None:
            delta = now-self.last_good
            if 0 <= delta <= STALE:
                self.observed_ms += delta
        for b in books:
            # Store actual observations only; never interpolate across gaps.
            if not b.curve or self.needs_baseline or now//BAR > b.curve[-1][0]//BAR:
                b.curve.append((now, b.equity))
        self.books, self.active, self.pending = books, active, pending
        self.hour = hour
        self.carry = None
        self.funding_log.extend(dict(hour=h, values=v, price_source="15m_open") for h, v in sorted(funded.items()))
        self.needs_baseline = False
        self.last_good = now
        if self.gap_log and self.gap_log[-1]["end"] is None:
            self.gap_log[-1]["end"] = now
        return True

    def checkpoint(self, now):
        return dict(version=CHECKPOINT_VERSION, users=self.users, started=self.started, saved=now,
                    hour=self.hour, last_good=self.last_good, gaps=self.gaps, gap_log=self.gap_log,
                    restarts=self.restarts, funding_log=self.funding_log, observed_ms=self.observed_ms,
                    books=[pack_book(b) for b in self.books])

    @classmethod
    def restore(cls, users, now, payload):
        try:
            if payload["version"] != CHECKPOINT_VERSION or payload["users"] != users:
                raise ValueError("Inna wersja lub zmieniony skład portfeli")
            if type(payload["started"]) is not int or type(payload["saved"]) is not int or not (
                    0 <= payload["started"] <= payload["saved"] <= now):
                raise ValueError("Nieprawidłowy czas checkpointu")
            s = cls(users, payload["started"])
            s.hour = payload["hour"]
            s.last_good = payload["last_good"]
            if type(s.hour) is not int or s.hour % HOUR or s.hour > now//HOUR*HOUR:
                raise ValueError("Nieprawidłowy watermark fundingu")
            if s.last_good is not None and not s.started <= s.last_good <= payload["saved"]:
                raise ValueError("Nieprawidłowy czas wyceny")
            s.books = [unpack_book(b, users) for b in payload["books"]]
            if tuple(b.mode for b in s.books) != RESEARCH_MODES:
                raise ValueError("Niekompletny zestaw portfeli")
            s.gap_log, s.funding_log = payload["gap_log"], payload["funding_log"]
            s.gaps = payload["gaps"]
            if s.gaps != len(s.gap_log):
                raise ValueError("Niespójna historia przerw")
            hours = [entry["hour"] for entry in s.funding_log]
            if hours != sorted(set(hours)) or any(h > s.hour or h % HOUR for h in hours):
                raise ValueError("Niespójna historia fundingu")
            s.restarts = payload["restarts"] + 1
            s.observed_ms = payload["observed_ms"]
            if type(s.observed_ms) is not int or not 0 <= s.observed_ms <= payload["saved"]-s.started:
                raise ValueError("Niespójny czas obserwacji")
            s.reset(now, "Restart procesu; ponowna baza sygnałów")
            return s
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise RuntimeError("Nie można bezpiecznie wznowić sesji PAPER; nie zeruję kapitału") from exc

    def snapshot(self, now, status):
        return dict(schema_version=3, start=self.started, time=now, status=status, gaps=self.gaps,
                    prospective=True, no_detected_gaps=self.gaps == 0,
                    last_good=self.last_good, stale=self.needs_baseline or not self.ready(now)
                    or status.startswith(("Zatrzymano", "Przerwano")),
                    gap_log=self.gap_log, restarts=self.restarts, funding_through=self.hour,
                    observed_ms=self.observed_ms, elapsed_ms=max(0, now-self.started),
                    funding_log=self.funding_log, leaders=self.users, mids=self.quotes, bbo=self.bbo, live_ready=False,
                    books=[dict(**b.summary(), open=list(b.positions.values()), trades=b.trades, curve=b.curve)
                           for b in self.books])


def watch(users, folder, seconds=None):
    from websockets.sync.client import connect
    from websockets.exceptions import WebSocketException
    from .crypto_panel import render_stream
    users = [address(u) for u in users]
    commands = subscriptions(users)
    invoked = clock()

    with session_store(folder) as store:
        checkpoint = store.load()
        if checkpoint is None and any(folder.glob("session-*.json")):
            raise RuntimeError("Istnieje starszy raport sesji bez pełnego checkpointu. Nie zeruję kapitału; użyj nowej nazwy badania.")
        sim = Stream(users, invoked) if checkpoint is None else Stream.restore(users, invoked, checkpoint)
        journal = folder / f"session-{sim.started}.json"
        last_save = 0
        failures = 0
        durable = False

        def persist():
            nonlocal durable
            durable = False
            store.save(sim.checkpoint(clock()))
            durable = True

        def publish(status):
            if not durable:
                return
            snap = sim.snapshot(clock(), status)
            try:
                save(journal, snap)
                write(folder / "stream.html", render_stream(snap))
            except (OSError, ValueError, TypeError) as exc:
                raise RuntimeError("Błąd zapisu widoku PAPER; stan SQLite zachowany") from exc

        def running():
            return seconds is None or clock() - invoked < seconds * 1000

        print(f"WebSocket PAPER | {len(users)} adresów | {folder / 'stream.html'}", flush=True)
        persist()
        publish("Łączenie")
        status = "Zatrzymano"
        with ThreadPoolExecutor(max_workers=1) as pool:
            try:
                while running():
                    guard()
                    try:
                        with connect("wss://api.hyperliquid.xyz/ws", open_timeout=12,
                                     close_timeout=3, max_size=2**22) as ws:
                            for cmd in commands:
                                guard()
                                ws.send(cmd)
                            begin = clock()
                            while running():
                                guard()
                                packet = json.loads(ws.recv(timeout=10))
                                now = clock()
                                previous_gaps = sim.gaps
                                sim.receive(packet, now)
                                if sim.gaps != previous_gaps:
                                    begin = now
                                    persist()
                                if not sim.ready(now):
                                    if now - begin > STALE:
                                        raise ValueError("Luka w odczycie")
                                    continue
                                guard()
                                if sim.tick(now, pool):
                                    # A trade or funding watermark cannot outlive its cash balance.
                                    persist()
                                    failures = 0
                                    if now - last_save >= 3000:
                                        publish("Odbieram dane")
                                        last_save = now
                    except (*ERRORS, WebSocketException) as exc:
                        guard()
                        sim.reset(clock(), type(exc).__name__)
                        failures += 1
                        persist()
                        publish("Przerwa w danych")
                        if failures >= 5:
                            raise RuntimeError("Pięć przerw w danych z rzędu") from exc
                        time.sleep(min(2**failures, 30))
            except BaseException:
                status = "Przerwano; sprawdź log i checkpoint"
                raise
            finally:
                # Do not overwrite durable state during failure handling.
                publish(status)
        return sim
