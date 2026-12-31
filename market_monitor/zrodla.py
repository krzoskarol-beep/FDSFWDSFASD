"""Nowe źródła wiedzy (USA): zmiany rekomendacji analityków i transakcje insiderów (Yahoo, przez yfinance).

- `rekomendacje`: pełna historia zmian rekomendacji domów maklerskich (Yahoo `upgrades_downgrades`, od końca 2012).
  Historia się kumuluje (INSERT OR IGNORE), więc wpisy, które Yahoo kiedyś usunie, zostają u nas.
- `insiderzy`: transakcje insiderów z Form 4 (Yahoo `insider_transactions`, ok. 2 lata wstecz).

Pobieranie raz na `max_age_hours` na spółkę. Obliczenia (rankingi) są czyste i bez sieci — dostają tylko wpisy
ze znacznikiem czasu nie późniejszym niż `now` (bez zaglądania w przyszłość).

To opis i materiał do treningu oraz badań (hipotezy 9 i 10 w plan-zawodowy.md), nie sygnały handlowe.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "paper-trading" / "broker"

SCHEMA = """
CREATE TABLE IF NOT EXISTS rekomendacje (
    symbol TEXT, ts TEXT, firma TEXT, z TEXT, na TEXT, akcja TEXT, cel_akcja TEXT, cel REAL, cel_przed REAL,
    PRIMARY KEY (symbol, ts, firma));
CREATE TABLE IF NOT EXISTS insiderzy (
    symbol TEXT, data TEXT, insider TEXT, stanowisko TEXT, tekst TEXT, akcje REAL, wartosc REAL, wlasnosc TEXT,
    PRIMARY KEY (symbol, data, insider, tekst, akcje));
CREATE TABLE IF NOT EXISTS zrodla_pobrania (symbol TEXT, rodzaj TEXT, fetched_at TEXT, PRIMARY KEY (symbol, rodzaj));
"""

UPGRADE_DAYS = 7            # okno podwyżek dla portfela treningowego „podwyzki”
INSIDER_DAYS = 30           # okno zakupów insiderów dla portfela „insiderzy”
INSIDER_MIN_VALUE = 100_000  # łączna wartość zakupów na spółkę ($) — odsiewa symboliczne transakcje


def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA)


def _f(v):
    try:
        v = float(v)
        return None if pd.isna(v) else v
    except (TypeError, ValueError):
        return None


def store_upgrades(conn, symbol: str, df: pd.DataFrame | None) -> int:
    if df is None or df.empty:
        return 0
    d = df.reset_index()
    rows = [(symbol, pd.Timestamp(r["GradeDate"]).isoformat(), str(r.get("Firm") or ""), r.get("FromGrade") or "",
             r.get("ToGrade") or "", r.get("Action") or "", r.get("priceTargetAction") or "",
             _f(r.get("currentPriceTarget")), _f(r.get("priorPriceTarget"))) for r in d.to_dict("records")]
    conn.executemany("INSERT OR IGNORE INTO rekomendacje VALUES (?,?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def store_insiders(conn, symbol: str, df: pd.DataFrame | None) -> int:
    if df is None or df.empty:
        return 0
    rows = [(symbol, str(pd.Timestamp(r["Start Date"]).date()), str(r.get("Insider") or ""),
             str(r.get("Position") or ""), str(r.get("Text") or ""), _f(r.get("Shares")), _f(r.get("Value")),
             str(r.get("Ownership") or "")) for r in df.to_dict("records") if pd.notna(r.get("Start Date"))]
    conn.executemany("INSERT OR IGNORE INTO insiderzy VALUES (?,?,?,?,?,?,?,?)", rows)
    return len(rows)


class _YahooErrors(logging.Handler):
    """Zbiera błędy, które yfinance tylko loguje (np. 401 „Invalid Crumb”, 429), oddając pustą tabelę."""
    def __init__(self):
        super().__init__(level=logging.ERROR)
        self.count = 0

    def emit(self, record):
        self.count += 1


def fetch(conn, symbols: list[str], progress=print, max_age_hours: float = 20, pause: float = 0.2,
          ticker=None) -> dict:
    """Pobiera rekomendacje i transakcje insiderów dla spółek (pomija świeże). Zwraca liczniki.

    Błąd zalogowany przez yfinance w trakcie pobierania spółki liczy się jak nieudana próba: pusta tabela po
    błędzie to brak danych, nie „brak zmian”. Spółka bez udanego pobrania nie jest oznaczana jako świeża."""
    if ticker is None:
        import yfinance as yf
        ticker = yf.Ticker

    ensure_schema(conn)
    now = datetime.now(timezone.utc)
    rep = {"pobrane": 0, "z_pamieci": 0, "nieudane": 0}
    for i, s in enumerate(symbols, 1):
        r = conn.execute("SELECT fetched_at FROM zrodla_pobrania WHERE symbol=? AND rodzaj='oba'", (s,)).fetchone()
        if r and (now - datetime.fromisoformat(r[0])).total_seconds() < max_age_hours * 3600:
            rep["z_pamieci"] += 1
            continue
        ok = False
        for attempt in range(3):
            errors = _YahooErrors()
            ylog = logging.getLogger("yfinance")
            ylog.addHandler(errors)
            try:
                t = ticker(s)
                up, ins = t.upgrades_downgrades, t.insider_transactions
                if errors.count == 0:
                    store_upgrades(conn, s, up)
                    store_insiders(conn, s, ins)
                    ok = True
                    break
            except Exception:
                pass
            finally:
                ylog.removeHandler(errors)
            time.sleep(2 + 3 * attempt)
        if ok:
            conn.execute("INSERT OR REPLACE INTO zrodla_pobrania VALUES (?,?,?)",
                         (s, "oba", now.isoformat(timespec="seconds")))
            conn.commit()
            rep["pobrane"] += 1
        else:
            rep["nieudane"] += 1
        if i % 50 == 0:
            progress(f"rekomendacje i insiderzy: {i}/{len(symbols)}")
        time.sleep(pause)
    return rep


def load_upgrades(conn, symbols: list[str] | None = None) -> pd.DataFrame:
    ensure_schema(conn)
    df = pd.read_sql_query("SELECT * FROM rekomendacje", conn)
    if symbols is not None:
        df = df[df["symbol"].isin(set(symbols))]
    df["ts"] = pd.to_datetime(df["ts"], utc=False, format="ISO8601")
    return df


def load_insiders(conn, symbols: list[str] | None = None) -> pd.DataFrame:
    ensure_schema(conn)
    df = pd.read_sql_query("SELECT * FROM insiderzy", conn)
    if symbols is not None:
        df = df[df["symbol"].isin(set(symbols))]
    df["data"] = pd.to_datetime(df["data"])
    return df


# ------------------------------------------------------------------ rankingi (bez sieci)

def _naive(now: pd.Timestamp) -> pd.Timestamp:
    now = pd.Timestamp(now)
    return now.tz_convert("UTC").tz_localize(None) if now.tzinfo else now


def rank_upgrades(df: pd.DataFrame, now: pd.Timestamp, days: int = UPGRADE_DAYS) -> pd.DataFrame:
    """Spółki z podwyżką rekomendacji w ostatnich `days` dniach (tylko wpisy do `now`).
    Kolejność: liczba podwyżek, potem średni procentowy wzrost ceny docelowej."""
    cols = ["symbol", "podwyzki", "wzrost_celu", "ostatnia", "firmy"]
    if df is None or df.empty:
        return pd.DataFrame(columns=cols)
    now = _naive(now)
    w = df[(df["akcja"] == "up") & (df["ts"] <= now) & (df["ts"] > now - pd.Timedelta(days=days))].copy()
    if w.empty:
        return pd.DataFrame(columns=cols)
    w["wzrost"] = (w["cel"] / w["cel_przed"] - 1).where((w["cel_przed"] > 0) & (w["cel"] > 0))
    g = w.groupby("symbol").agg(podwyzki=("akcja", "size"), wzrost_celu=("wzrost", "mean"), ostatnia=("ts", "max"),
                                firmy=("firma", lambda x: ", ".join(sorted(set(x)))))
    g = g.reset_index()
    g["_w"] = g["wzrost_celu"].fillna(-1.0)
    return g.sort_values(["podwyzki", "_w", "symbol"], ascending=[False, False, True]).drop(columns="_w") \
        .reset_index(drop=True)[cols]


def is_purchase(text: str) -> bool:
    """Zakup na rynku (Form 4, kod P). Granty, opcje, prezenty i sprzedaże to nie zakup."""
    return str(text).strip().lower().startswith("purchase")


def rank_insider_buys(df: pd.DataFrame, now: pd.Timestamp, days: int = INSIDER_DAYS,
                      min_value: float = INSIDER_MIN_VALUE) -> pd.DataFrame:
    """Spółki, w których insiderzy kupili akcje na rynku w ostatnich `days` dniach (data transakcji ≤ dzień `now`).
    Kolejność: łączna wartość zakupów, potem liczba różnych insiderów."""
    cols = ["symbol", "wartosc", "insiderow", "transakcji", "ostatnia", "kto"]
    if df is None or df.empty:
        return pd.DataFrame(columns=cols)
    day = _naive(now).normalize()
    w = df[df["tekst"].map(is_purchase) & (df["data"] <= day) & (df["data"] > day - pd.Timedelta(days=days))]
    if w.empty:
        return pd.DataFrame(columns=cols)
    g = w.groupby("symbol").agg(wartosc=("wartosc", "sum"), insiderow=("insider", "nunique"),
                                transakcji=("insider", "size"), ostatnia=("data", "max"),
                                kto=("stanowisko", lambda x: ", ".join(sorted(set(v for v in x if v)))[:60]))
    g = g[g["wartosc"] >= min_value].reset_index()
    return g.sort_values(["wartosc", "insiderow", "symbol"], ascending=[False, False, True]) \
        .reset_index(drop=True)[cols]


STALE_DAYS = 7   # źródło starsze niż tyle dni = ostrzeżenie w raporcie


def freshness(last: pd.Timestamp | None, now: pd.Timestamp, label: str) -> str:
    """Opis świeżości źródła; ostrzeżenie, gdy najnowszy wpis jest starszy niż STALE_DAYS."""
    if last is None or pd.isna(last):
        return f"{label}: brak danych w bazie."
    age = (_naive(now) - pd.Timestamp(last)).days
    warn = f" **UWAGA: dane opóźnione o {age} dni — lista może być pusta albo nieaktualna.**" if age > STALE_DAYS else ""
    return f"{label}: najnowszy wpis {pd.Timestamp(last):%Y-%m-%d}.{warn}"


def render(up: pd.DataFrame, ins: pd.DataFrame, now: pd.Timestamp, n_members: int, n_hist: int,
           fresh: list[str] | None = None) -> str:
    L = [f"# Nowe źródła — rekomendacje i insiderzy (USA), {pd.Timestamp(now):%Y-%m-%d}", "",
         "To opis, nie sygnały: żadna z tych list nie przeszła bramki walidacji. Służą portfelom treningowym "
         "(papier) i badaniom (hipotezy 9 i 10).", "",
         f"Spółki S&P 500: {n_members}; zmian rekomendacji w bazie: {n_hist:,}.", "", *(fresh or []), "",
         f"## Podwyżki rekomendacji (ostatnie {UPGRADE_DAYS} dni)", ""]
    if len(up):
        L += ["| Spółka | Podwyżek | Śr. wzrost ceny docelowej | Ostatnia | Domy maklerskie |", "|---|---:|---:|---|---|"]
        for r in up.head(20).itertuples():
            wz = "—" if pd.isna(r.wzrost_celu) else f"{r.wzrost_celu:+.0%}"
            L.append(f"| {r.symbol} | {r.podwyzki} | {wz} | {r.ostatnia:%Y-%m-%d} | {r.firmy[:60]} |")
    else:
        L.append("Brak.")
    L += ["", f"## Zakupy insiderów na rynku (ostatnie {INSIDER_DAYS} dni, ≥ {INSIDER_MIN_VALUE:,.0f} $)", ""]
    if len(ins):
        L += ["| Spółka | Wartość $ | Insiderów | Transakcji | Ostatnia | Kto |", "|---|---:|---:|---:|---|---|"]
        for r in ins.head(20).itertuples():
            L.append(f"| {r.symbol} | {r.wartosc:,.0f} | {r.insiderow} | {r.transakcji} | {r.ostatnia:%Y-%m-%d} | "
                     f"{r.kto} |")
    else:
        L.append("Brak.")
    L += ["", "Źródło: Yahoo Finance (rekomendacje domów maklerskich; Form 4 z SEC). Zakup insidera = tylko transakcje "
          "„Purchase” (bez grantów, opcji i prezentów)."]
    return "\n".join(L) + "\n"


def members_now(conn) -> list[str]:
    from . import universe

    m = universe.load_membership(conn, universe.SP500)
    return sorted(m[m["end"].isna()]["symbol"].unique()) if len(m) else []


def rankings(now: pd.Timestamp | None = None) -> dict[str, list[str]]:
    """Rankingi dla portfeli treningowych z bazy (bez pobierania)."""
    from . import datastore

    now = pd.Timestamp.now(tz="UTC") if now is None else now
    with datastore.connect() as cache:
        mem = members_now(cache)
        up, ins = load_upgrades(cache, mem), load_insiders(cache, mem)
    return {"podwyzki": list(rank_upgrades(up, now)["symbol"]), "insiderzy": list(rank_insider_buys(ins, now)["symbol"])}


def run(refresh: bool = True, progress=print, out_dir: Path = OUT_DIR) -> tuple[dict, Path]:
    from . import datastore

    now = pd.Timestamp.now(tz="UTC")
    with datastore.connect() as cache:
        mem = members_now(cache)
        rep = fetch(cache, mem, progress=progress) if refresh else {}
        up, ins = load_upgrades(cache, mem), load_insiders(cache, mem)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"zrodla-{now:%Y-%m-%d}.md"
    fresh = [freshness(up["ts"].max() if len(up) else None, now, "Rekomendacje (Yahoo)"),
             freshness(ins["data"].max() if len(ins) else None, now, "Insiderzy (Form 4 przez Yahoo)")]
    path.write_text(render(rank_upgrades(up, now), rank_insider_buys(ins, now), now, len(mem), len(up), fresh),
                    encoding="utf-8")
    return rep, path
