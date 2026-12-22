"""Współdzielony Market Data Engine (rozdz. 23, 35).

Jedno pobranie danych na symbol i interwał, zapis w bazie, potem wszystkie strategie czytają ten sam,
zsynchronizowany panel z pamięci. Dostawcy: Binance (dane publiczne), Binance.US, Coinbase Exchange,
Kraken, Yahoo. Każda odpowiedź przechodzi walidację schematu (wykrywanie zmian formatu API); błąd,
limit albo zmiana formatu przełącza na kolejnego dostawcę. Brakujące świece są uzupełniane z innego
źródła; ceny nie są dorabiane (brak danych = brak handlu na tym symbolu w tej chwili).
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

import numpy as np
import pandas as pd
import requests

from . import db
from .config import BY_SYMBOL, Asset

log = logging.getLogger("quant_lab.data")

SECONDS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) quant-lab-research/1.0", "Accept": "application/json"}


class SchemaChanged(ValueError):
    """Odpowiedź dostawcy ma inny format niż oczekiwany."""


class ProviderError(RuntimeError):
    pass


def _now() -> int:
    return int(time.time())


def http_get_json(url: str, params: dict | None = None, retries: int = 3, timeout: float = 15.0,
                  session: requests.Session | None = None, sleep: Callable[[float], None] = time.sleep):
    """GET z ponowieniem (wykładnicze opóźnienie). 4xx poza 429 nie jest ponawiane."""
    s = session or requests
    last = None
    for attempt in range(retries):
        try:
            r = s.get(url, params=params, headers=UA, timeout=timeout)
            if r.status_code == 429 or r.status_code >= 500:
                last = ProviderError(f"HTTP {r.status_code} {url}")
                sleep(min(30.0, 2.0 * 2 ** attempt))
                continue
            if r.status_code >= 400:
                raise ProviderError(f"HTTP {r.status_code} {url}: {r.text[:200]}")
            return r.json()
        except requests.exceptions.ProxyError as e:
            # odmowa pośrednika sieciowego (host niedozwolony) — ponawianie nic nie da
            raise ProviderError(f"HTTP 403 proxy: {str(e)[:160]}") from e
        except (requests.ConnectionError, requests.Timeout) as e:
            last = ProviderError(f"{type(e).__name__}: {e}")
            sleep(min(30.0, 2.0 * 2 ** attempt))
    raise last or ProviderError(url)


# --------------------------------------------------------------------------------------------- dostawcy

@dataclass
class Provider:
    name: str
    get: Callable = http_get_json

    def supports(self, asset: Asset, interval: str) -> bool:  # pragma: no cover - interfejs
        raise NotImplementedError

    def bars(self, asset: Asset, interval: str, start: int, end: int) -> pd.DataFrame:  # pragma: no cover
        raise NotImplementedError


def _frame(rows: list[tuple]) -> pd.DataFrame:
    f = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume", "taker_buy"])
    if f.empty:
        return f
    f = f.astype({"ts": "int64"}).drop_duplicates("ts", keep="last").sort_values("ts").reset_index(drop=True)
    for c in ["open", "high", "low", "close", "volume", "taker_buy"]:
        f[c] = pd.to_numeric(f[c], errors="coerce")
    return f


def validate_ohlc(f: pd.DataFrame) -> pd.DataFrame:
    """Odrzuca złe świece (high < low, cena ≤ 0, close poza zakresem)."""
    if f.empty:
        return f
    ok = ((f["high"] >= f["low"]) & (f["low"] > 0) & (f["close"] <= f["high"] * 1.0001)
          & (f["close"] >= f["low"] * 0.9999) & (f["open"] <= f["high"] * 1.0001) & (f["open"] >= f["low"] * 0.9999))
    return f[ok.fillna(False)].reset_index(drop=True)


class BinanceProvider(Provider):
    """Publiczne świece spot. Kolumna taker_buy (wolumen agresywnych kupujących) służy do wykrywania
    nierównowagi popytu i absorpcji podaży."""
    LIMIT = 1000

    def __init__(self, name="binance", base="https://data-api.binance.vision", get=http_get_json):
        super().__init__(name, get)
        self.base = base

    def supports(self, asset, interval):
        return asset.binance is not None and interval in SECONDS

    @staticmethod
    def parse(payload) -> list[tuple]:
        if not isinstance(payload, list) or (payload and (not isinstance(payload[0], list) or len(payload[0]) < 11)):
            raise SchemaChanged("binance klines: oczekiwana lista list ≥ 11 pól")
        return [(int(k[0]) // 1000, k[1], k[2], k[3], k[4], k[5], k[9]) for k in payload]

    def bars(self, asset, interval, start, end):
        step = SECONDS[interval]
        rows, t = [], start
        symbol = asset.binance.replace("USDT", "USD") if "binance.us" in self.base else asset.binance
        while t < end:
            data = self.get(f"{self.base}/api/v3/klines",
                            {"symbol": symbol, "interval": interval, "startTime": t * 1000,
                             "endTime": end * 1000, "limit": self.LIMIT})
            chunk = self.parse(data)
            if not chunk:
                break
            rows += chunk
            nxt = chunk[-1][0] + step
            if nxt <= t:
                break
            t = nxt
        return _frame([r for r in rows if r[0] + step <= _now()])  # tylko zamknięte świece


class CoinbaseProvider(Provider):
    GRAN = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "1d": 86400}

    def __init__(self, get=http_get_json):
        super().__init__("coinbase", get)

    def supports(self, asset, interval):
        return asset.coinbase is not None and interval in self.GRAN

    @staticmethod
    def parse(payload) -> list[tuple]:
        if not isinstance(payload, list) or (payload and (not isinstance(payload[0], list) or len(payload[0]) != 6)):
            raise SchemaChanged("coinbase candles: oczekiwana lista [time, low, high, open, close, volume]")
        return [(int(c[0]), c[3], c[2], c[1], c[4], c[5], np.nan) for c in payload]

    def bars(self, asset, interval, start, end):
        g = self.GRAN[interval]
        rows, t = [], start
        while t < end:
            t2 = min(end, t + 300 * g)
            data = self.get(f"https://api.exchange.coinbase.com/products/{asset.coinbase}/candles",
                            {"granularity": g, "start": datetime.fromtimestamp(t, timezone.utc).isoformat(),
                             "end": datetime.fromtimestamp(t2, timezone.utc).isoformat()})
            rows += self.parse(data)
            t = t2
        return _frame([r for r in rows if r[0] + g <= _now()])


class YahooProvider(Provider):
    MAX_RANGE = {"1m": 7 * 86400, "5m": 59 * 86400, "15m": 59 * 86400, "1h": 729 * 86400, "1d": 40 * 365 * 86400}
    YI = {"1m": "1m", "5m": "5m", "15m": "15m", "1h": "60m", "1d": "1d"}

    def __init__(self, get=http_get_json):
        super().__init__("yahoo", get)

    def supports(self, asset, interval):
        return asset.yahoo is not None and interval in self.YI

    @staticmethod
    def parse(payload) -> list[tuple]:
        try:
            res = payload["chart"]["result"][0]
            ts = res.get("timestamp") or []
            q = res["indicators"]["quote"][0]
            o, h, l, c, v = q["open"], q["high"], q["low"], q["close"], q["volume"]
        except (KeyError, IndexError, TypeError) as e:
            err = (payload or {}).get("chart", {}).get("error") if isinstance(payload, dict) else None
            if err:
                raise ProviderError(f"yahoo: {err}") from e
            raise SchemaChanged(f"yahoo chart: brak pola {e}") from e
        return [(int(t), o[i], h[i], l[i], c[i], v[i] or 0.0, np.nan) for i, t in enumerate(ts)
                if None not in (o[i], h[i], l[i], c[i])]

    def bars(self, asset, interval, start, end):
        lo = max(start, _now() - self.MAX_RANGE[interval] + 3600)
        data = self.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{asset.yahoo}",
                        {"interval": self.YI[interval], "period1": lo, "period2": end, "includePrePost": "false"})
        step = SECONDS[interval]
        f = _frame(self.parse(data))
        if interval != "1d" and not f.empty:
            f = f[f["ts"] % step == 0]  # Yahoo dokleja bieżącą, niezamkniętą świecę z innym znacznikiem
        return f[f["ts"] + step <= _now()].reset_index(drop=True) if not f.empty else f


def default_providers() -> list[Provider]:
    return [BinanceProvider(), BinanceProvider("binance_us", "https://api.binance.us"), CoinbaseProvider(),
            YahooProvider()]


# --------------------------------------------------------------------------------------------- silnik

@dataclass
class SyncResult:
    symbol: str
    interval: str
    provider: str | None
    rows: int
    gaps_before: int
    gaps_after: int
    errors: list[str] = field(default_factory=list)


class MarketDataEngine:
    """Jeden silnik danych dla wszystkich strategii. `fetch_count` dowodzi, że każdy symbol jest
    pobierany raz na synchronizację niezależnie od liczby strategii."""

    def __init__(self, conn, providers: list[Provider] | None = None):
        self.conn = conn
        self.providers = providers if providers is not None else default_providers()
        self.fetch_count: dict[tuple[str, str], int] = {}
        self._panel_cache: dict = {}
        self.disabled: dict[str, float] = {}

    # ---- zapis/odczyt
    def store(self, symbol: str, interval: str, f: pd.DataFrame, source: str) -> int:
        if f.empty:
            return 0
        now = db.now_iso()
        rows = [(symbol, interval, int(r.ts), float(r.open), float(r.high), float(r.low), float(r.close),
                 float(r.volume), None if pd.isna(r.taker_buy) else float(r.taker_buy), source, now)
                for r in f.itertuples()]
        # Istniejących świec nie nadpisujemy innym źródłem (jedno źródło na świecę, brak sklejania cen).
        self.conn.executemany("INSERT OR IGNORE INTO bars VALUES(?,?,?,?,?,?,?,?,?,?,?)", rows)
        self.conn.commit()
        self._panel_cache.clear()
        return len(rows)

    def load(self, symbol: str, interval: str, start: int | None = None, end: int | None = None) -> pd.DataFrame:
        q = "SELECT ts,open,high,low,close,volume,taker_buy,source FROM bars WHERE symbol=? AND interval=?"
        args: list = [symbol, interval]
        if start is not None:
            q += " AND ts>=?"
            args.append(int(start))
        if end is not None:
            q += " AND ts<=?"
            args.append(int(end))
        f = pd.read_sql_query(q + " ORDER BY ts", self.conn, params=args)
        return f

    def last_ts(self, symbol: str, interval: str) -> int | None:
        r = self.conn.execute("SELECT MAX(ts) FROM bars WHERE symbol=? AND interval=?", (symbol, interval)).fetchone()
        return int(r[0]) if r and r[0] is not None else None

    @staticmethod
    def gaps(ts: np.ndarray, interval: str, continuous: bool = True) -> list[tuple[int, int]]:
        """Luki w siatce czasu (dla rynków 24/7). Zwraca listę (początek, koniec) brakujących zakresów."""
        if len(ts) < 2 or not continuous:
            return []
        step = SECONDS[interval]
        d = np.diff(np.sort(ts))
        idx = np.where(d > step)[0]
        return [(int(ts[i] + step), int(ts[i + 1] - step)) for i in idx]

    # ---- synchronizacja
    def _log(self, provider, symbol, interval, rows, status, latency, msg=""):
        self.conn.execute("INSERT INTO fetch_log(ts,provider,symbol,interval,rows,status,latency_ms,message) "
                          "VALUES(?,?,?,?,?,?,?,?)", (db.now_iso(), provider, symbol, interval, rows, status,
                                                      latency, msg[:500]))
        self.conn.commit()

    def _fetch(self, asset: Asset, interval: str, start: int, end: int, exclude: set | None = None):
        errors = []
        for p in self.providers:
            if exclude and p.name in exclude:
                continue
            if not p.supports(asset, interval) or self.disabled.get(p.name, 0) > time.time():
                continue
            t0 = time.time()
            try:
                f = validate_ohlc(p.bars(asset, interval, start, end))
                self.fetch_count[(asset.symbol, interval)] = self.fetch_count.get((asset.symbol, interval), 0) + 1
                # AUDIT V2 pkt 8: niekompletna odpowiedź (mniej świec niż wynika z zakresu, rynek 24/7) jest
                # zapisywana jawnie; brakujące świece uzupełnia potem wyszukiwanie luk z INNEGO dostawcy
                step = SECONDS[interval]
                expected = max(0, (end // step) - (-(-start // step))) if asset.kind == "crypto" else 0
                status = "incomplete" if expected and 0 < len(f) < expected - 1 else "ok"
                self._log(p.name, asset.symbol, interval, len(f), status, (time.time() - t0) * 1000,
                          f"oczekiwano ≈{expected}" if status == "incomplete" else "")
                if f.empty:
                    errors.append(f"{p.name}: 0 świec")
                    continue
                return p.name, f, errors
            except SchemaChanged as e:
                self._log(p.name, asset.symbol, interval, 0, "schema_changed", (time.time() - t0) * 1000, str(e))
                db.incident(self.conn, "api_schema_changed", "high", {"provider": p.name, "error": str(e)},
                            cause="zmiana formatu odpowiedzi API", resolution="przełączenie na kolejne źródło")
                self.disabled[p.name] = time.time() + 3600
                errors.append(f"{p.name}: zmiana formatu: {e}")
            except Exception as e:  # noqa: BLE001 - każdy błąd dostawcy = przełączenie
                self._log(p.name, asset.symbol, interval, 0, "error", (time.time() - t0) * 1000, str(e))
                errors.append(f"{p.name}: {e}")
                if "HTTP 451" in str(e) or "HTTP 403" in str(e):
                    self.disabled[p.name] = time.time() + 6 * 3600
        return None, pd.DataFrame(), errors

    def sync(self, symbol: str, interval: str, lookback_s: int, now: int | None = None) -> SyncResult:
        asset = BY_SYMBOL[symbol]
        now = now or _now()
        last = self.last_ts(symbol, interval)
        start = now - lookback_s if last is None else max(now - lookback_s, last - 3 * SECONDS[interval])
        continuous = asset.kind in ("crypto", "stable") and interval != "1d" or asset.kind == "crypto"
        name, f, errors = self._fetch(asset, interval, start, now)
        if name:
            self.store(symbol, interval, f, name)
        else:   # żadna giełda nie odpowiedziała: brak danych zastępczych, stan błędu z przyczynami
            db.health(self.conn, f"data:{symbol}:{interval}", "error", {"errors": errors[:5]})
            tried = [p.name for p in self.providers if p.supports(asset, interval)]
            if len(tried) > 1:                       # AUDIT V2 pkt 8: awaria wszystkich dostawców naraz
                db.incident(self.conn, "data_outage_all_providers", "high",
                            {"symbol": symbol, "interval": interval, "providers": tried, "errors": errors[:5]},
                            cause="brak odpowiedzi wszystkich dostawców",
                            resolution="brak danych zastępczych; wycena STALE blokuje zakupy do powrotu danych")
        have = self.load(symbol, interval, now - lookback_s)["ts"].to_numpy()
        gaps0 = self.gaps(have, interval, continuous)
        for a, b in gaps0[:20]:  # uzupełnianie luk z innego źródła
            n2, f2, e2 = self._fetch(asset, interval, a, b + SECONDS[interval], exclude={name} if name else None)
            errors += e2
            if n2:
                self.store(symbol, interval, f2, n2)
        have = self.load(symbol, interval, now - lookback_s)["ts"].to_numpy()
        gaps1 = self.gaps(have, interval, continuous)
        if gaps1:
            db.health(self.conn, f"data:{symbol}:{interval}", "gaps", {"missing_ranges": gaps1[:10]})
        return SyncResult(symbol, interval, name, len(f), len(gaps0), len(gaps1), errors)

    def sync_all(self, symbols: list[str], interval: str, lookback_s: int) -> list[SyncResult]:
        return [self.sync(s, interval, lookback_s) for s in symbols]

    # ---- panel wspólny dla strategii
    def panel(self, symbols: list[str], interval: str, start: int | None = None, end: int | None = None,
              ffill_limit: int = 3) -> dict[str, pd.DataFrame]:
        key = (tuple(symbols), interval, start, end)
        if key in self._panel_cache:
            return self._panel_cache[key]
        frames = {s: self.load(s, interval, start, end).set_index("ts") for s in symbols}
        idx = sorted(set().union(*[f.index for f in frames.values()])) if frames else []
        out = {}
        for fld in ["open", "high", "low", "close", "volume", "taker_buy"]:
            out[fld] = pd.DataFrame({s: frames[s][fld] for s in symbols}, index=pd.Index(idx, name="ts")).astype(float)
        out["present"] = out["close"].notna()
        out["close"] = out["close"].ffill(limit=ffill_limit)
        self._panel_cache[key] = out
        return out


# --------------------------------------------------------------------------------------------- WebSocket

WS_ENDPOINTS = {
    "coinbase": "wss://ws-feed.exchange.coinbase.com",
    "binance": "wss://data-stream.binance.vision/stream",
    "kraken": "wss://ws.kraken.com/v2",
}


def ws_subscribe_message(provider: str, assets: list[Asset]) -> tuple[str, str | None]:
    if provider == "coinbase":
        ids = [a.coinbase for a in assets if a.coinbase]
        return WS_ENDPOINTS[provider], json.dumps({"type": "subscribe", "product_ids": ids,
                                                   "channels": ["matches", "heartbeat"]})
    if provider == "binance":
        streams = "/".join(f"{a.binance.lower()}@trade" for a in assets if a.binance)
        return f"{WS_ENDPOINTS[provider]}?streams={streams}", None
    if provider == "kraken":
        syms = [f"{a.symbol}/USD" for a in assets]
        return WS_ENDPOINTS[provider], json.dumps({"method": "subscribe",
                                                   "params": {"channel": "trade", "symbol": syms}})
    raise ValueError(provider)


def parse_ws_trade(provider: str, msg: dict) -> list[tuple[str, int, float, float, str]]:
    """Ujednolica transakcje z WebSocket: (symbol, ts_ms, price, size, side_aggressor)."""
    out = []
    if provider == "coinbase" and msg.get("type") in ("match", "last_match"):
        sym = msg["product_id"].split("-")[0]
        t = int(pd.Timestamp(msg["time"]).timestamp() * 1000)
        # Coinbase: side = strona zlecenia oczekującego, agresor jest po przeciwnej stronie
        out.append((sym, t, float(msg["price"]), float(msg["size"]), "sell" if msg["side"] == "buy" else "buy"))
    elif provider == "binance" and isinstance(msg.get("data"), dict) and msg["data"].get("e") == "trade":
        d = msg["data"]
        out.append((d["s"].replace("USDT", ""), int(d["T"]), float(d["p"]), float(d["q"]),
                    "sell" if d["m"] else "buy"))
    elif provider == "kraken" and msg.get("channel") == "trade" and isinstance(msg.get("data"), list):
        for d in msg["data"]:
            out.append((d["symbol"].split("/")[0], int(pd.Timestamp(d["timestamp"]).timestamp() * 1000),
                        float(d["price"]), float(d["qty"]), d["side"]))
    return out


def trades_to_bars(trades: list[tuple], step: int = 60) -> dict[str, pd.DataFrame]:
    if not trades:
        return {}
    f = pd.DataFrame(trades, columns=["symbol", "ts_ms", "price", "size", "side"])
    f["ts"] = (f["ts_ms"] // 1000 // step) * step
    f["buy"] = np.where(f["side"] == "buy", f["size"], 0.0)
    out = {}
    for sym, g in f.sort_values("ts_ms").groupby("symbol"):
        b = g.groupby("ts").agg(open=("price", "first"), high=("price", "max"), low=("price", "min"),
                                close=("price", "last"), volume=("size", "sum"), taker_buy=("buy", "sum"))
        out[sym] = b.reset_index()
    return out


async def _ws_capture(provider: str, assets: list[Asset], seconds: float, max_messages: int, on_msg):
    import websockets
    url, sub = ws_subscribe_message(provider, assets)
    deadline = time.time() + seconds
    n = 0
    async with websockets.connect(url, open_timeout=15, ping_interval=20, max_size=2 ** 22) as ws:
        if sub:
            await ws.send(sub)
        while time.time() < deadline and n < max_messages:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=max(0.1, deadline - time.time()))
            except asyncio.TimeoutError:
                break
            n += 1
            on_msg(json.loads(raw))
    return n


def ws_capture(conn, provider: str, assets: list[Asset], seconds: float = 30, max_messages: int = 5000,
               reconnects: int = 3) -> dict:
    """Odbiera wiadomości WebSocket, zapisuje surowe wiadomości i agreguje transakcje w świece 1m.
    Po zerwaniu połączenia ponawia z opóźnieniem (do `reconnects` razy)."""
    trades: list[tuple] = []
    stored = 0

    def on_msg(m):
        nonlocal stored
        conn.execute("INSERT INTO ws_messages(received_at,provider,stream,event_ts,payload) VALUES(?,?,?,?,?)",
                     (db.now_iso(), provider, str(m.get("type") or m.get("stream") or m.get("channel")),
                      None, json.dumps(m)[:4000]))
        stored += 1
        trades.extend(parse_ws_trade(provider, m))

    attempts, errors, received = 0, [], 0
    t_end = time.time() + seconds
    while time.time() < t_end and attempts <= reconnects:
        try:
            received += asyncio.run(_ws_capture(provider, assets, t_end - time.time(), max_messages, on_msg))
            break
        except Exception as e:  # noqa: BLE001
            errors.append(f"{type(e).__name__}: {e}")
            attempts += 1
            time.sleep(min(10, 2 ** attempts))
    conn.commit()
    bars = trades_to_bars(trades)
    eng = MarketDataEngine(conn, providers=[])
    for sym, b in bars.items():
        if sym in BY_SYMBOL:
            # ostatnia minuta może być niepełna — zapisujemy tylko zamknięte minuty
            b = b[b["ts"] + 60 <= _now()]
            eng.store(sym, "1m", b, f"ws_{provider}")
    db.health(conn, f"ws:{provider}", "ok" if received else "error",
              {"messages": received, "trades": len(trades), "errors": errors})
    return {"provider": provider, "messages": received, "stored": stored, "trades": len(trades),
            "bars": {k: len(v) for k, v in bars.items()}, "errors": errors, "reconnects": attempts}


# --------------------------------------------------------------------------------------------- dodatkowe

def coinbase_book(asset: Asset, get=http_get_json) -> dict | None:
    if not asset.coinbase:
        return None
    d = get(f"https://api.exchange.coinbase.com/products/{asset.coinbase}/book", {"level": 2})
    if not isinstance(d, dict) or "bids" not in d or "asks" not in d:
        raise SchemaChanged("coinbase book: brak bids/asks")
    return book_summary(d["bids"], d["asks"])


def binance_book(asset: Asset, get=http_get_json, base="https://data-api.binance.vision") -> dict | None:
    if not asset.binance:
        return None
    d = get(f"{base}/api/v3/depth", {"symbol": asset.binance, "limit": 100})
    if not isinstance(d, dict) or "bids" not in d:
        raise SchemaChanged("binance depth: brak bids/asks")
    return book_summary(d["bids"], d["asks"])


def book_summary(bids, asks, band: float = 0.01) -> dict:
    b = [(float(p), float(q)) for p, q, *_ in bids]
    a = [(float(p), float(q)) for p, q, *_ in asks]
    if not b or not a:
        raise ValueError("pusta księga")
    bid, ask = max(p for p, _ in b), min(p for p, _ in a)
    mid = (bid + ask) / 2
    return {"bid": bid, "ask": ask, "spread_bps": (ask - bid) / mid * 1e4,
            "bid_depth_usd": sum(p * q for p, q in b if p >= mid * (1 - band)),
            "ask_depth_usd": sum(p * q for p, q in a if p <= mid * (1 + band)), "levels": len(b) + len(a)}


def kraken_futures_tickers(get=http_get_json) -> dict[str, dict]:
    """Funding rate i open interest kontraktów wieczystych (Kraken Futures, publiczne)."""
    d = get("https://futures.kraken.com/derivatives/api/v3/tickers")
    if not isinstance(d, dict) or "tickers" not in d:
        raise SchemaChanged("kraken futures: brak tickers")
    out = {}
    for t in d["tickers"]:
        sym = str(t.get("symbol", ""))
        if sym.startswith("PF_") and sym.endswith("USD"):
            base = sym[3:-3].replace("XBT", "BTC")
            out[base] = {"funding_rate": t.get("fundingRate"), "open_interest": t.get("openInterest"),
                         "mark": t.get("markPrice")}
    return out
