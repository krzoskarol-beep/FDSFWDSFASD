"""Warstwa danych: Yahoo (główne źródło) + Stooq (zapas), pamięć podręczna SQLite, kontrola jakości.

Zasady:
- jedna spółka = jedno źródło w całej serii (nie sklejamy Yahoo ze Stooq — różne korekty dywidend);
- Stooq tylko wtedy, gdy Yahoo nic nie oddało; strona z weryfikacją JavaScript to błąd danych, nie dane;
- aktualizacja przyrostowa z zakładką 10 dni; gdy na zakładce zmienił się współczynnik korekty
  (nowa dywidenda/split) albo surowa cena — cała seria pobierana od nowa;
- każda seria przechodzi kontrolę: złe świece, duplikaty, dziury względem kalendarza rynku,
  podejrzenie niezaksięgowanego splitu, nieświeże dane. Błąd = spółka wyłączona z handlu (brak danych = brak handlu).
Baza `store/cache.db` jest poza repozytorium (odtwarzalna z sieci).
"""
from __future__ import annotations

import io
import logging
import sqlite3
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from .markets import market_of

log = logging.getLogger(__name__)

CACHE_DB = Path(__file__).resolve().parent / "store" / "cache.db"
FULL_START = "2000-01-01"
OVERLAP_DAYS = 10
ADJ_TOL = 5e-4                 # zmiana współczynnika korekty na zakładce → pełne pobranie
RAW_TOL = 5e-3                 # zmiana surowej ceny na zakładce → pełne pobranie
QUALITY_WINDOW = 260           # sesji wstecz, w których błąd wyłącza spółkę z handlu
SPLIT_RATIOS = (2, 3, 4, 5, 8, 10, 15, 20, 1 / 2, 1 / 3, 1 / 4, 1 / 5, 1 / 8, 1 / 10, 1 / 15, 1 / 20, 3 / 2, 2 / 3)
NO_VOLUME = {"PLN=X", "EURPLN=X"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS daily (
    symbol TEXT NOT NULL, day TEXT NOT NULL,
    open REAL NOT NULL, high REAL NOT NULL, low REAL NOT NULL, close REAL NOT NULL,
    adj_close REAL NOT NULL, volume REAL NOT NULL, source TEXT NOT NULL,
    split REAL NOT NULL DEFAULT 0,                -- współczynnik podziału akcji w tym dniu (0 = brak)
    PRIMARY KEY (symbol, day)
);
CREATE TABLE IF NOT EXISTS sectors (
    symbol TEXT PRIMARY KEY, sector TEXT, fetched TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS membership (
    index_name TEXT NOT NULL, symbol TEXT NOT NULL, start TEXT NOT NULL, end TEXT,
    PRIMARY KEY (index_name, symbol, start)
);
CREATE TABLE IF NOT EXISTS intraday (
    symbol TEXT NOT NULL, interval TEXT NOT NULL, ts TEXT NOT NULL,
    open REAL NOT NULL, high REAL NOT NULL, low REAL NOT NULL, close REAL NOT NULL, volume REAL NOT NULL,
    source TEXT NOT NULL, PRIMARY KEY (symbol, interval, ts)
);
CREATE TABLE IF NOT EXISTS fetch_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, symbol TEXT NOT NULL, kind TEXT NOT NULL,
    source TEXT, rows INTEGER NOT NULL, status TEXT NOT NULL, message TEXT
);
CREATE TABLE IF NOT EXISTS data_issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT, checked_at TEXT NOT NULL, symbol TEXT NOT NULL,
    severity TEXT NOT NULL, kind TEXT NOT NULL, day TEXT, message TEXT NOT NULL
);
"""


class DataError(Exception):
    """Źródło nie oddało danych albo oddało coś, co danymi nie jest."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    p = Path(path) if path else CACHE_DB
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(daily)")}
    if "split" not in cols:
        # starsza pamięć bez splitów: dane trzeba pobrać od nowa (to tylko pamięć podręczna)
        conn.execute("DELETE FROM daily")
        conn.execute("ALTER TABLE daily ADD COLUMN split REAL NOT NULL DEFAULT 0")
        conn.commit()
    return conn


# ---------------------------------------------------------------- źródła

DailyFetcher = Callable[[list[str], str], dict[str, pd.DataFrame]]


def _normalize_daily(frame: pd.DataFrame) -> pd.DataFrame:
    """Kolumny open/high/low/close/adj_close/volume, indeks: data bez strefy, bez pustych świec."""
    f = frame.rename(columns=lambda c: str(c).lower().replace(" ", "_"))
    if "adj_close" not in f.columns:
        f["adj_close"] = f["close"]
    f = f.rename(columns={"stock_splits": "split"})
    if "split" not in f.columns:
        f["split"] = 0.0
    f = f[["open", "high", "low", "close", "adj_close", "volume", "split"]].dropna(
        subset=["open", "high", "low", "close"])
    f = f.copy()
    f["adj_close"] = f["adj_close"].fillna(f["close"])
    f["split"] = f["split"].fillna(0.0)
    f["volume"] = f["volume"].fillna(0.0)
    idx = pd.DatetimeIndex(f.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    f.index = idx.normalize()
    f = f[~f.index.duplicated(keep="last")].sort_index()
    return f.astype(float)


def yahoo_daily(symbols: list[str], start: str) -> dict[str, pd.DataFrame]:
    """Świece dzienne z Yahoo (surowe OHLC skorygowane o splity + Adj Close z korektą dywidend)."""
    import yfinance as yf

    if not symbols:
        return {}
    raw = yf.download(symbols, start=start, interval="1d", auto_adjust=False, actions=True, progress=False,
                      group_by="ticker", threads=True)
    out = {}
    for sym in symbols:
        try:
            frame = raw[sym] if isinstance(raw.columns, pd.MultiIndex) else raw
        except KeyError:
            continue
        f = _normalize_daily(frame)
        if len(f):
            out[sym] = f
    return out


def stooq_symbol(symbol: str) -> str | None:
    s = symbol.upper()
    if s.startswith("^") or s.endswith("=X"):
        return None
    if s.endswith(".WA"):
        return s[:-3].lower()
    if "." in s:
        return None
    return f"{s.lower()}.us"


def parse_stooq_csv(text: str) -> pd.DataFrame:
    head = text.lstrip()[:200].lower()
    if head.startswith("<!doctype") or head.startswith("<html") or "javascript" in head:
        raise DataError("Stooq zwrócił stronę weryfikacji przeglądarki zamiast danych")
    if not head.startswith("date,") and not head.startswith("data,"):
        raise DataError(f"Stooq: nieoczekiwana odpowiedź ({text[:60]!r})")
    frame = pd.read_csv(io.StringIO(text))
    frame.columns = [c.lower() for c in frame.columns]
    frame = frame.rename(columns={"data": "date", "otwarcie": "open", "najwyzszy": "high", "najnizszy": "low",
                                  "zamkniecie": "close", "wolumen": "volume"})
    if "volume" not in frame.columns:
        frame["volume"] = 0.0
    frame["date"] = pd.to_datetime(frame["date"])
    frame = frame.set_index("date")
    if frame.empty:
        raise DataError("Stooq: brak notowań dla symbolu")
    return _normalize_daily(frame)


def stooq_daily(symbol: str, start: str, get: Callable[[str], str] | None = None) -> pd.DataFrame:
    code = stooq_symbol(symbol)
    if code is None:
        raise DataError(f"Stooq nie obsługuje symbolu {symbol}")
    if get is None:
        import urllib.request

        def get(url: str) -> str:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.read().decode("utf-8", errors="replace")
    d1 = pd.Timestamp(start).strftime("%Y%m%d")
    d2 = pd.Timestamp("today").strftime("%Y%m%d")
    # Wzorzec jak w wegar-2/pystooq (MIT): jawny zakres d1–d2, nie tylko d1.
    frame = parse_stooq_csv(get(f"https://stooq.com/q/d/l/?s={code}&d1={d1}&d2={d2}&i=d"))
    return frame[frame.index >= pd.Timestamp(start)]


# ---------------------------------------------------------------- zapis i odczyt

def _stored(conn, symbol: str) -> pd.DataFrame:
    rows = conn.execute("SELECT day, open, high, low, close, adj_close, volume, source, split FROM daily WHERE symbol=? "
                        "ORDER BY day", (symbol,)).fetchall()
    if not rows:
        return pd.DataFrame()
    f = pd.DataFrame([dict(r) for r in rows])
    f.index = pd.DatetimeIndex(pd.to_datetime(f.pop("day")))
    return f


def _write(conn, symbol: str, frame: pd.DataFrame, source: str, replace: bool) -> int:
    if replace:
        conn.execute("DELETE FROM daily WHERE symbol=?", (symbol,))
    rows = [(symbol, r.Index.strftime("%Y-%m-%d"), r.open, r.high, r.low, r.close, r.adj_close, r.volume, source,
             float(getattr(r, "split", 0.0) or 0.0)) for r in frame.itertuples()]
    conn.executemany("INSERT OR REPLACE INTO daily (symbol, day, open, high, low, close, adj_close, volume, source, split)"
                     " VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def _log_fetch(conn, symbol, kind, source, rows, status, message="") -> None:
    conn.execute("INSERT INTO fetch_log (ts, symbol, kind, source, rows, status, message) VALUES (?,?,?,?,?,?,?)",
                 (_now_iso(), symbol, kind, source, rows, status, message))


def _needs_full_refresh(old: pd.DataFrame, new: pd.DataFrame) -> str | None:
    common = old.index.intersection(new.index)
    if len(common) == 0:
        return "brak wspólnych dni z zapisanymi danymi"
    # Ostatnia zapisana świeca mogła pochodzić z trwającej sesji — jej zmiana po zamknięciu to nie split.
    common = common[common < old.index[-1]]
    if len(common) == 0:
        return None
    o, n = old.loc[common], new.loc[common]
    raw = (n["close"] / o["close"] - 1).abs().max()
    if raw > RAW_TOL:
        return f"surowe ceny na zakładce różnią się o {raw:.2%} (split?)"
    fo, fn = o["adj_close"] / o["close"], n["adj_close"] / n["close"]
    adj = (fn / fo - 1).abs().max()
    if adj > ADJ_TOL:
        return f"współczynnik korekty zmienił się o {adj:.3%} (dywidenda/split)"
    return None


@dataclass
class UpdateReport:
    updated: dict[str, int] = field(default_factory=dict)       # symbol → zapisane wiersze
    full: list[str] = field(default_factory=list)                # pobrane od nowa
    fallback: list[str] = field(default_factory=list)            # ze Stooq
    failed: dict[str, str] = field(default_factory=dict)         # symbol → powód


def update_daily(conn, symbols: list[str], start: str = FULL_START, today: date | None = None,
                 yahoo: DailyFetcher = yahoo_daily,
                 stooq: Callable[[str, str], pd.DataFrame] | None = stooq_daily) -> UpdateReport:
    """Dociąga brakujące świece dzienne. Błąd jednej spółki nie zatrzymuje reszty."""
    rep = UpdateReport()
    today = today or date.today()
    existing = {s: _stored(conn, s) for s in symbols}
    fresh = [s for s, f in existing.items() if f.empty]
    incr = [s for s, f in existing.items() if not f.empty]
    batches: list[tuple[list[str], str, bool]] = []
    if fresh:
        batches.append((fresh, start, True))
    if incr:
        since = min(existing[s].index.max() for s in incr) - pd.Timedelta(days=OVERLAP_DAYS)
        batches.append((incr, since.strftime("%Y-%m-%d"), False))
    for syms, since, is_full in batches:
        try:
            got = yahoo(syms, since)
        except Exception as exc:          # sieć/biblioteka: wszystkie z partii idą do zapasu
            log.warning("Yahoo: %s", exc)
            got = {}
        redo = []
        for sym in syms:
            frame = got.get(sym)
            if frame is None or frame.empty:
                _handle_missing(conn, sym, start, existing[sym], stooq, rep)
                continue
            old = existing[sym]
            if not is_full and not old.empty:
                src = old["source"].iloc[-1]
                if src != "yahoo":
                    redo.append(sym)       # seria ze Stooq: nie dopisujemy Yahoo — całość od nowa
                    continue
                why = _needs_full_refresh(old, frame)
                if why:
                    log.info("%s: %s — pełne pobranie", sym, why)
                    redo.append(sym)
                    continue
            n = _write(conn, sym, frame, "yahoo", replace=is_full)
            rep.updated[sym] = n
            if is_full:
                rep.full.append(sym)
            _log_fetch(conn, sym, "daily", "yahoo", n, "ok")
        if redo:
            try:
                again = yahoo(redo, start)
            except Exception as exc:
                log.warning("Yahoo: %s", exc)
                again = {}
            for sym in redo:
                frame = again.get(sym)
                if frame is None or frame.empty:
                    rep.failed[sym] = "Yahoo nie oddało pełnej historii przy ponownym pobraniu"
                    _log_fetch(conn, sym, "daily", "yahoo", 0, "błąd", rep.failed[sym])
                    continue
                rep.updated[sym] = _write(conn, sym, frame, "yahoo", replace=True)
                rep.full.append(sym)
                _log_fetch(conn, sym, "daily", "yahoo", rep.updated[sym], "ok", "pełne pobranie")
    conn.commit()
    return rep


def _handle_missing(conn, sym, start, old, stooq, rep: UpdateReport) -> None:
    if stooq is None:
        rep.failed[sym] = "Yahoo nie oddało danych, zapas wyłączony"
        _log_fetch(conn, sym, "daily", "yahoo", 0, "błąd", rep.failed[sym])
        return
    try:
        frame = stooq(sym, start)
    except Exception as exc:
        rep.failed[sym] = f"Yahoo nie oddało danych; Stooq: {exc}"
        _log_fetch(conn, sym, "daily", "stooq", 0, "błąd", rep.failed[sym])
        return
    rep.updated[sym] = _write(conn, sym, frame, "stooq", replace=True)
    rep.fallback.append(sym)
    _log_fetch(conn, sym, "daily", "stooq", rep.updated[sym], "ok", "zapas: Yahoo puste")


def real_price_scale(f: pd.DataFrame, adjusted: bool) -> pd.Series:
    """Mnożnik: cena faktycznie notowana tego dnia / cena w ramce.

    Yahoo podaje ceny skorygowane o splity (i w adj_close o dywidendy). Koszty liczone od akcji
    (poślizg 0,02 USD) muszą iść od ceny, po której wtedy handlowano, nie od ceny po korekcie.
    """
    split = f["split"].where(f["split"] > 0, 1.0)
    future = split[::-1].cumprod()[::-1].shift(-1).fillna(1.0)      # iloczyn splitów po danym dniu
    k = (f["adj_close"] / f["close"]) if adjusted else 1.0
    return future / k


def load(conn, symbols: list[str], adjusted: bool = True, start: str | None = None,
         with_scale: bool = False) -> dict[str, pd.DataFrame]:
    """Ramki open/high/low/close/volume. `adjusted`: OHLC przemnożone przez adj_close/close (dywidendy).
    `with_scale`: dodatkowa kolumna `scale` (cena notowana / cena w ramce) do kosztów od akcji."""
    out = {}
    for sym in symbols:
        f = _stored(conn, sym)
        if f.empty:
            continue
        scale = real_price_scale(f, adjusted)
        if adjusted:
            k = f["adj_close"] / f["close"]
            f = f.assign(open=f["open"] * k, high=f["high"] * k, low=f["low"] * k, close=f["adj_close"])
        cols = ["open", "high", "low", "close", "volume"]
        if with_scale:
            f = f.assign(scale=scale)
            cols.append("scale")
        if start:
            f = f[f.index >= pd.Timestamp(start)]
        out[sym] = f[cols].copy()
    return out


def coverage(conn) -> list[dict]:
    rows = conn.execute("SELECT symbol, MIN(day) AS first, MAX(day) AS last, COUNT(*) AS n, MAX(source) AS source "
                        "FROM daily GROUP BY symbol ORDER BY symbol").fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- intraday

def yahoo_intraday(symbols: list[str], interval: str, period: str) -> dict[str, pd.DataFrame]:
    from .data import fetch_bars

    # Data startu zamiast `period`: przy `period` yfinance zaczyna od debiutu spółki młodszej niż okres
    # (ZAB.WA, debiut 17.10.2024 → 782 dni) i Yahoo odrzuca całe zapytanie 60m jako dłuższe niż 730 dni.
    days = int(period.rstrip("d")) - 1        # start o północy: dzień zapasu, żeby zmieścić się w limicie Yahoo
    start = (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days)).strftime("%Y-%m-%d")
    long = fetch_bars(symbols, interval=interval, start=start)
    out = {}
    if long.empty:
        return out
    for sym, g in long.groupby("symbol"):
        out[sym] = g.set_index(pd.DatetimeIndex(pd.to_datetime(g["ts"], utc=True)))[
            ["open", "high", "low", "close", "volume"]]
    return out


INTRADAY_PERIOD = {"5m": "60d", "15m": "60d", "60m": "729d"}  # Yahoo: zakres 60m musi być krótszy niż 730 dni


def update_intraday(conn, symbols: list[str], interval: str = "60m",
                    fetch: Callable[[list[str], str, str], dict[str, pd.DataFrame]] = yahoo_intraday) -> dict[str, int]:
    """Dopisuje świece intraday (Yahoo: 5m ok. 60 dni, 60m ok. 730 dni). Historia rośnie z każdym przebiegiem."""
    got = fetch(symbols, interval, INTRADAY_PERIOD.get(interval, "60d"))
    out = {}
    for sym, f in got.items():
        rows = [(sym, interval, ts.strftime("%Y-%m-%dT%H:%M:%SZ"), r.open, r.high, r.low, r.close, r.volume, "yahoo")
                for ts, r in f.iterrows()]
        conn.executemany("INSERT OR REPLACE INTO intraday VALUES (?,?,?,?,?,?,?,?,?)", rows)
        out[sym] = len(rows)
        _log_fetch(conn, sym, interval, "yahoo", len(rows), "ok")
    for sym in set(symbols) - set(got):
        _log_fetch(conn, sym, interval, "yahoo", 0, "błąd", "brak świec intraday")
    conn.commit()
    return out


def load_intraday(conn, symbol: str, interval: str) -> pd.DataFrame:
    rows = conn.execute("SELECT ts, open, high, low, close, volume FROM intraday WHERE symbol=? AND interval=? "
                        "ORDER BY ts", (symbol, interval)).fetchall()
    if not rows:
        return pd.DataFrame()
    f = pd.DataFrame([dict(r) for r in rows])
    f.index = pd.DatetimeIndex(pd.to_datetime(f.pop("ts"), utc=True))
    return f


# ---------------------------------------------------------------- kontrola jakości

ERROR, WARNING = "błąd", "ostrzeżenie"


@dataclass
class Issue:
    symbol: str
    severity: str
    kind: str
    day: str | None
    message: str


def bad_bar_mask(df: pd.DataFrame) -> pd.Series:
    o, h, l, c = df["open"], df["high"], df["low"], df["close"]
    tol = 1e-6 * c.abs().clip(lower=1)
    nan = df[["open", "high", "low", "close"]].isna().any(axis=1)
    nonpos = (df[["open", "high", "low", "close"]] <= 0).any(axis=1)
    shape = (h + tol < np.maximum(o, c)) | (l - tol > np.minimum(o, c)) | (h + tol < l)
    return nan | nonpos | shape


def market_calendar(data: dict[str, pd.DataFrame], market: str, min_share: float = 0.5) -> pd.DatetimeIndex | None:
    """Dni sesji rynku: daty, w które notowana jest co najmniej połowa spółek tego rynku notowanych w tym czasie
    (od pierwszej do ostatniej świecy danej spółki; min. 3 spółki)."""
    frames = [df for s, df in data.items() if market_of(s).code == market and s not in NO_VOLUME and len(df)]
    if len(frames) < 3:
        return None
    counts = pd.concat([pd.Series(1, index=df.index) for df in frames]).groupby(level=0).sum()
    days = counts.index
    active = pd.Series(0, index=days)
    for df in frames:
        active += ((days >= df.index[0]) & (days <= df.index[-1])).astype(int)
    share = counts / active.clip(lower=1)
    return pd.DatetimeIndex(days[(share >= min_share).to_numpy() & (active >= 3).to_numpy()]).sort_values()


def _near_split(ratio: float) -> float | None:
    for r in SPLIT_RATIOS:
        if abs(ratio / r - 1) < 0.03:
            return r
    return None


def check_daily(df: pd.DataFrame, symbol: str, calendar: pd.DatetimeIndex | None = None,
                window: int = QUALITY_WINDOW) -> list[Issue]:
    """Lista problemów. Błędy z ostatnich `window` sesji wyłączają spółkę z handlu; starsze to ostrzeżenia."""
    out: list[Issue] = []
    if df is None or df.empty:
        return [Issue(symbol, ERROR, "brak danych", None, "brak świec dziennych")]
    recent_from = df.index[-window] if len(df) > window else df.index[0]

    def sev(ts) -> str:
        return ERROR if ts >= recent_from else WARNING

    if df.index.has_duplicates:
        out.append(Issue(symbol, ERROR, "duplikaty", None, "powtórzone daty w serii"))
    bad = bad_bar_mask(df)
    for ts in df.index[bad.values][:20]:
        out.append(Issue(symbol, sev(ts), "zła świeca", str(ts.date()),
                         "cena ≤ 0, brak wartości albo maksimum/minimum nie obejmuje otwarcia i zamknięcia"))
    c = df["close"].where(~bad)
    ratio = (c / c.shift(1)).dropna()
    for ts, r in ratio[(ratio > 1.8) | (ratio < 0.55)].items():
        split = _near_split(r)
        if split is not None:
            out.append(Issue(symbol, sev(ts), "split?", str(ts.date()),
                             f"zmiana ceny ×{r:.3f} ≈ podział {split:g}:1 — podejrzenie niezaksięgowanego splitu"))
        else:
            out.append(Issue(symbol, WARNING, "duży skok", str(ts.date()), f"zmiana ceny ×{r:.3f} w jeden dzień"))
    if symbol not in NO_VOLUME and len(df) >= 5 and (df["volume"].iloc[-5:] <= 0).all():
        out.append(Issue(symbol, WARNING, "zerowy wolumen", str(df.index[-1].date()),
                         "zerowy wolumen w 5 ostatnich sesjach (zawieszenie obrotu?)"))
    if calendar is not None and len(calendar):
        cal = calendar[calendar >= df.index[0]]
        missing = cal.difference(df.index)
        recent_cal = cal[-window:]
        recent_missing = missing.intersection(recent_cal)
        last5 = recent_cal[-5:]
        if len(missing.intersection(last5)):
            out.append(Issue(symbol, ERROR, "dziura", str(missing.intersection(last5)[-1].date()),
                             f"brak świecy z ostatnich sesji rynku ({', '.join(str(d.date()) for d in missing.intersection(last5))})"))
        elif len(recent_missing) > 3:
            out.append(Issue(symbol, ERROR, "dziura", str(recent_missing[-1].date()),
                             f"brak {len(recent_missing)} sesji w ostatnich {len(recent_cal)} sesjach rynku"))
        elif len(recent_missing):
            out.append(Issue(symbol, WARNING, "dziura", str(recent_missing[-1].date()),
                             f"brak {len(recent_missing)} sesji w ostatnim roku"))
        old_missing = len(missing) - len(recent_missing)
        if old_missing > 0:
            out.append(Issue(symbol, WARNING, "dziura", None, f"brak {old_missing} starszych sesji w historii"))
    return out


def check_intraday(df: pd.DataFrame, symbol: str, minutes: int = 5) -> list[Issue]:
    """Świece jednej sesji: złe świece i brakujące interwały między pierwszą a ostatnią świecą."""
    if df is None or df.empty:
        return [Issue(symbol, ERROR, "brak danych", None, "brak świec intraday")]
    out = []
    bad = bad_bar_mask(df)
    if bad.any():
        out.append(Issue(symbol, ERROR, "zła świeca", str(df.index[bad.values][0]),
                         f"{int(bad.sum())} złych świec w sesji"))
    expected = pd.date_range(df.index[0], df.index[-1], freq=f"{minutes}min")
    missing = expected.difference(df.index)
    if len(missing) > 2:
        out.append(Issue(symbol, ERROR, "dziura", str(missing[0]), f"brak {len(missing)} świec {minutes}-minutowych w sesji"))
    elif len(missing):
        out.append(Issue(symbol, WARNING, "dziura", str(missing[0]), f"brak {len(missing)} świec {minutes}-minutowych"))
    return out


def screen(data: dict[str, pd.DataFrame], conn=None,
           keep_always: tuple[str, ...] = ("PLN=X",)) -> tuple[dict[str, pd.DataFrame], list[Issue]]:
    """Zostawia spółki bez błędów (kurs walut sprawdzany, ale pomijany w kalendarzu). Zapisuje problemy w bazie."""
    issues: list[Issue] = []
    calendars = {m: market_calendar(data, m) for m in {market_of(s).code for s in data if s not in NO_VOLUME}}
    ok = {}
    for sym, df in data.items():
        cal = None if sym in NO_VOLUME else calendars.get(market_of(sym).code)
        found = check_daily(df, sym, cal)
        issues += found
        if sym in keep_always or not any(i.severity == ERROR for i in found):
            ok[sym] = df
    if conn is not None:
        now = _now_iso()
        conn.executemany("INSERT INTO data_issues (checked_at, symbol, severity, kind, day, message) VALUES (?,?,?,?,?,?)",
                         [(now, i.symbol, i.severity, i.kind, i.day, i.message) for i in issues])
        conn.commit()
    return ok, issues


# ---------------------------------------------------------------- sektory (limit ekspozycji)

def yahoo_sector(symbol: str) -> str | None:
    import yfinance as yf

    info = yf.Ticker(symbol).info or {}
    return info.get("sector") or None


def sector_lookup(conn, fetch: Callable[[str], str | None] = yahoo_sector) -> Callable[[str], str | None]:
    """Funkcja symbol → sektor z pamięci; brakujące pobierane raz. Błąd pobrania = sektor nieznany."""
    def get(symbol: str) -> str | None:
        row = conn.execute("SELECT sector FROM sectors WHERE symbol=?", (symbol,)).fetchone()
        if row is not None:
            return row["sector"]
        try:
            sec = fetch(symbol)
        except Exception as exc:
            log.warning("sektor %s: %s", symbol, exc)
            sec = None
        conn.execute("INSERT OR REPLACE INTO sectors VALUES (?,?,?)", (symbol, sec, _now_iso()))
        conn.commit()
        return sec
    return get
