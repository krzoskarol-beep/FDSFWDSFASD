"""Raport brokerski (opis, nie sygnały): wieloryby, liderzy roku, ulubieńcy analityków, solidne spółki, przed wynikami.

Ten raport NIE generuje zleceń i nie omija bramki walidacji — żadna z tych list nie ma udowodnionej przewagi po
kosztach. Tam, gdzie system już coś zbadał, raport podaje wynik testu obok listy (np. momentum, PEAD), żeby było
widać, czego nie wolno brać za pewnik.

Kryteria list ustalone w kodzie z góry (stałe poniżej), nie dopasowywane do wyniku.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import wieloryby

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "paper-trading" / "broker"

# Kryteria list (z góry).
LEADERS_N = 15
ANALYST_MAX_REC = 1.8           # średnia rekomendacja Yahoo: 1 = mocne kupuj … 5 = sprzedaj
ANALYST_MIN_N = 15              # co najmniej tylu analityków
QUALITY_MIN_SCORE = 5           # z 6 kryteriów jakości
QUALITY_MIN_CAP = 20e9          # duże spółki
QUALITY_MAX_FPE = 30.0
EARNINGS_DAYS = 21              # okno „przed wynikami”
EARNINGS_MIN_BEAT = 0.75        # odsetek pobitych prognoz EPS w ostatnich 8 raportach
EARNINGS_LOOKBACK = 8

SCHEMA = """
CREATE TABLE IF NOT EXISTS fundamenty (symbol TEXT PRIMARY KEY, fetched_at TEXT NOT NULL, info TEXT NOT NULL);
"""
INFO_KEYS = ["shortName", "longName", "sector", "industry", "marketCap", "forwardPE", "trailingPE", "pegRatio",
             "returnOnEquity", "profitMargins", "operatingMargins", "debtToEquity", "freeCashflow",
             "earningsGrowth", "revenueGrowth", "recommendationMean", "recommendationKey",
             "numberOfAnalystOpinions", "targetMeanPrice", "currentPrice", "earningsTimestamp",
             "earningsTimestampStart", "isEarningsDateEstimate", "dividendYield"]


# ------------------------------------------------------------------ dane: fundamenty (pamięć w cache.db)

def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA)


def store_info(conn, symbol: str, info: dict) -> None:
    ensure_schema(conn)
    keep = {k: info.get(k) for k in INFO_KEYS}
    conn.execute("INSERT OR REPLACE INTO fundamenty VALUES (?,?,?)",
                 (symbol, datetime.now(timezone.utc).isoformat(timespec="seconds"), json.dumps(keep)))
    conn.commit()


def load_info(conn, symbols: list[str]) -> pd.DataFrame:
    ensure_schema(conn)
    rows = []
    for s in symbols:
        r = conn.execute("SELECT info FROM fundamenty WHERE symbol=?", (s,)).fetchone()
        if r:
            d = json.loads(r[0])
            d["symbol"] = s
            rows.append(d)
    return pd.DataFrame(rows, columns=["symbol"] + INFO_KEYS)


def fetch_info(conn, symbols: list[str], progress=print, max_age_hours: float = 20, pause: float = 0.3) -> dict:
    """Pobiera fundamenty z Yahoo (Ticker.info). Pomija pobrane w ostatnich `max_age_hours`."""
    import yfinance as yf

    ensure_schema(conn)
    now = datetime.now(timezone.utc)
    rep = {"pobrane": 0, "z_pamieci": 0, "nieudane": 0}
    for i, s in enumerate(symbols, 1):
        r = conn.execute("SELECT fetched_at FROM fundamenty WHERE symbol=?", (s,)).fetchone()
        if r and (now - datetime.fromisoformat(r[0])).total_seconds() < max_age_hours * 3600:
            rep["z_pamieci"] += 1
            continue
        info = None
        for attempt in range(3):
            try:
                info = yf.Ticker(s).info
                if info and info.get("shortName"):
                    break
            except Exception:
                info = None
            time.sleep(2 + 3 * attempt)
        if info and info.get("shortName"):
            store_info(conn, s, info)
            rep["pobrane"] += 1
        else:
            rep["nieudane"] += 1
        if i % 50 == 0:
            progress(f"fundamenty: {i}/{len(symbols)}")
        time.sleep(pause)
    return rep


# ------------------------------------------------------------------ obliczenia (bez sieci)

def price_stats(stocks: dict[str, pd.DataFrame], day: pd.Timestamp) -> pd.DataFrame:
    """Zwrot od początku roku, od szczytu 52 tyg., trend (kurs nad SMA200) — tylko dane do `day` włącznie."""
    year_start = pd.Timestamp(year=day.year, month=1, day=1)
    rows = []
    for s, df in stocks.items():
        c = df["close"].loc[:day].dropna()
        if len(c) < 30:
            continue
        before = c.loc[:year_start - pd.Timedelta(days=1)]
        ytd = c.iloc[-1] / before.iloc[-1] - 1 if len(before) else np.nan
        sma200 = c.rolling(200).mean().iloc[-1] if len(c) >= 200 else np.nan
        hi = c.iloc[-252:].max()
        rows.append(dict(symbol=s, kurs=float(c.iloc[-1]), ytd=float(ytd), od_szczytu=float(c.iloc[-1] / hi - 1),
                         nad_sma200=bool(c.iloc[-1] > sma200) if pd.notna(sma200) else None))
    return pd.DataFrame(rows, columns=["symbol", "kurs", "ytd", "od_szczytu", "nad_sma200"])


def quality_score(r) -> int:
    """6 kryteriów jakości: ROE > 15%, marża netto > 10%, dług/kapitał < 100%, FCF > 0,
    wzrost przychodów > 0, wzrost zysku > 0. Brak danych = kryterium niespełnione."""
    def ok(v, f):
        return v is not None and not (isinstance(v, float) and np.isnan(v)) and f(v)
    return sum([ok(r.get("returnOnEquity"), lambda v: v > 0.15), ok(r.get("profitMargins"), lambda v: v > 0.10),
                ok(r.get("debtToEquity"), lambda v: v < 100), ok(r.get("freeCashflow"), lambda v: v > 0),
                ok(r.get("revenueGrowth"), lambda v: v > 0), ok(r.get("earningsGrowth"), lambda v: v > 0)])


def beat_stats(hist: pd.DataFrame | None, before: pd.Timestamp, n: int = EARNINGS_LOOKBACK) -> dict:
    """Odsetek pobitych prognoz EPS i średnie zaskoczenie w ostatnich `n` raportach przed `before`."""
    if hist is None or not len(hist):
        return {"n": 0, "beat": None, "sur": None}
    h = hist[hist["ts"] < before].dropna(subset=["eps_rep", "eps_est"]).tail(n)
    if not len(h):
        return {"n": 0, "beat": None, "sur": None}
    return {"n": int(len(h)), "beat": float((h["eps_rep"] > h["eps_est"]).mean()),
            "sur": float(h["surprise_pct"].dropna().median()) if h["surprise_pct"].notna().any() else None}


def next_earnings(r, now: pd.Timestamp) -> pd.Timestamp | None:
    for k in ("earningsTimestampStart", "earningsTimestamp"):
        v = r.get(k)
        if v is not None and not (isinstance(v, float) and np.isnan(v)):
            t = pd.Timestamp(int(v), unit="s", tz="UTC")
            if t > now:
                return t
    return None


@dataclass
class Report:
    day: str
    whales: dict = field(default_factory=dict)          # cik → (Snapshot, zmiany)
    consensus: pd.DataFrame | None = None
    leaders: pd.DataFrame | None = None
    analysts: pd.DataFrame | None = None
    quality: pd.DataFrame | None = None
    earnings: pd.DataFrame | None = None
    overlap: pd.DataFrame | None = None
    notes: list = field(default_factory=list)


def build(stats: pd.DataFrame, info: pd.DataFrame, earn_hist: dict[str, pd.DataFrame], whales: dict,
          now: pd.Timestamp, ticker_names: dict[str, str] | None = None) -> Report:
    d = stats.merge(info, on="symbol", how="left")
    d["potencjal"] = d["targetMeanPrice"] / d["kurs"] - 1
    d["jakosc"] = [quality_score(r) for r in d.to_dict("records")]
    rep = Report(day=str(now.date()))

    # Wieloryby
    rep.whales = whales
    cons = wieloryby.consensus(whales) if whales else None
    if cons is not None and len(cons):
        names = ticker_names or {r.symbol: (r.longName or r.shortName or "") for r in d.itertuples()}
        tick = wieloryby.match_tickers(list(cons["klucz"]), names)
        cons["ticker"] = cons["klucz"].map(tick)
    rep.consensus = cons

    rep.leaders = d.dropna(subset=["ytd"]).sort_values("ytd", ascending=False).head(LEADERS_N)

    a = d[(d.recommendationMean <= ANALYST_MAX_REC) & (d.numberOfAnalystOpinions >= ANALYST_MIN_N)
          & d.potencjal.notna()]
    rep.analysts = a.sort_values("potencjal", ascending=False).head(15)

    q = d[(d.jakosc >= QUALITY_MIN_SCORE) & (d.marketCap >= QUALITY_MIN_CAP) & (d.forwardPE > 0)
          & (d.forwardPE <= QUALITY_MAX_FPE)]
    rep.quality = q.sort_values(["jakosc", "forwardPE"], ascending=[False, True]).head(20)

    rows = []
    for r in d.to_dict("records"):
        t = next_earnings(r, now)
        if t is None or t > now + pd.Timedelta(days=EARNINGS_DAYS):
            continue
        b = beat_stats(earn_hist.get(r["symbol"]), now)
        if b["beat"] is not None and b["beat"] >= EARNINGS_MIN_BEAT and b["n"] >= 4:
            rows.append(dict(r, termin=t, beat=b["beat"], n_rap=b["n"], sur=b["sur"]))
    rep.earnings = (pd.DataFrame(rows).sort_values("termin") if rows else pd.DataFrame())

    # Zbieg list: spółka na ≥ 2 listach (wieloryby, analitycy, jakość, przed wynikami).
    tags: dict[str, list[str]] = {}
    if cons is not None and len(cons) and "ticker" in cons:
        for t in cons[(cons.wieloryby >= 2) | (cons.kupuje >= 1)]["ticker"].dropna():
            tags.setdefault(t, []).append("wieloryby")
    for name, df in (("analitycy", rep.analysts), ("jakość", rep.quality), ("przed wynikami", rep.earnings)):
        if df is not None and len(df):
            for t in df["symbol"]:
                tags.setdefault(t, []).append(name)
    ov = [dict(symbol=t, listy=", ".join(v), ile=len(v)) for t, v in tags.items() if len(v) >= 2]
    rep.overlap = (pd.DataFrame(ov).merge(d, on="symbol", how="left").sort_values("ile", ascending=False)
                   if ov else pd.DataFrame())
    return rep


# ------------------------------------------------------------------ raport

def _p(v, fmt="{:+.0%}"):
    return "—" if v is None or (isinstance(v, float) and np.isnan(v)) else fmt.format(v)


def _name(r) -> str:
    n = r.get("shortName") if isinstance(r, dict) else getattr(r, "shortName", None)
    return n if isinstance(n, str) else ""


def render(rep: Report) -> str:
    L = [f"# Raport brokerski — {rep.day}", "",
         "**Opis rynku, nie sygnały i nie porada inwestycyjna.** Żadna z tych list nie przeszła bramki walidacji "
         "systemu, więc nie generuje zleceń. Pod każdą listą: co o takim wyborze mówią dotychczasowe testy.", ""]

    L += ["## 1. Wieloryby — portfele z raportów 13F", ""]
    if rep.whales:
        dates = sorted({s.report_date for s, _ in rep.whales.values()})
        L += [f"Kwartał: {', '.join(dates)}. Raport 13F składa się do 45 dni po kwartale — pozycje mają 6–20 tygodni. "
              "Tylko długie pozycje w akcjach z USA; zmiany liczone po liczbie akcji.", "",
              "| Inwestor | Kwartał | Pozycji | 3 największe (udział) | Nowe | Dołożone | Sprzedane w całości |",
              "|---|---|---:|---|---|---|---|"]
        for s, ch in rep.whales.values():
            live = ch[ch.status != "SPRZEDANA"].sort_values("weight", ascending=False)
            top = ", ".join(f"{r.issuer.title()} {r.weight:.0%}" for r in live.head(3).itertuples())
            new = ", ".join(r.issuer.title() for r in ch[ch.status == "NOWA"].sort_values("weight", ascending=False)
                            .head(4).itertuples()) or "—"
            inc = ", ".join(r.issuer.title() for r in ch[ch.status == "ZWIĘKSZONA"]
                            .sort_values("weight", ascending=False).head(4).itertuples()) or "—"
            sold = ", ".join(r.issuer.title() for r in ch[ch.status == "SPRZEDANA"].head(4).itertuples()) or "—"
            L.append(f"| {s.manager} | {s.report_date} | {len(live)} | {top} | {new} | {inc} | {sold} |")
        c = rep.consensus
        if c is not None and len(c):
            L += ["", "**Wspólne pozycje** (trzyma ≥ 2 wielorybów albo ≥ 2 kupiło/dołożyło):", "",
                  "| Spółka | Ticker | Ilu trzyma | Kto | Średni udział | Kupują / dokładają | Zmniejszają |",
                  "|---|---|---:|---|---:|---:|---:|"]
            for r in c[(c.wieloryby >= 2) | (c.kupuje >= 2)].head(20).itertuples():
                L.append(f"| {r.issuer.title()} | {r.ticker if isinstance(r.ticker, str) else '—'} | {r.wieloryby} | "
                         f"{r.kto} | {r.sredni_udzial:.1%} | {r.kupuje} | {r.sprzedaje} |")
        L += ["", "Test: kopiowanie wielorybów (hipoteza nr 8) jeszcze niezbadane — brak wyniku po kosztach.", ""]
    else:
        L += ["Brak migawek 13F w `paper-trading/wieloryby/`.", ""]

    L += [f"## 2. Liderzy roku (S&P 500, zwrot od 1 stycznia, top {LEADERS_N})", "",
          "| Spółka | Sektor | Kurs $ | Od 1.01 | Od szczytu | Fwd P/E | Rekomendacja | Cel analityków |",
          "|---|---|---:|---:|---:|---:|---|---:|"]
    for r in rep.leaders.to_dict("records"):
        L.append(f"| {r['symbol']} ({_name(r)}) | {r.get('sector') or '—'} | {r['kurs']:.2f} | {_p(r['ytd'])} | "
                 f"{_p(r['od_szczytu'])} | {_p(r.get('forwardPE'), '{:.1f}')} | {r.get('recommendationKey') or '—'} | "
                 f"{_p(r.get('potencjal'))} |")
    L += ["", "Test: kupowanie najsilniejszych spółek (momentum, v2) — odrzucone, nie pobiło SPY w PLN po kosztach.", ""]

    L += [f"## 3. Ulubieńcy analityków (średnia rekomendacja ≤ {ANALYST_MAX_REC}, ≥ {ANALYST_MIN_N} analityków)", "",
          "| Spółka | Sektor | Kurs $ | Rekomendacja | Analityków | Cel analityków | Od 1.01 | Fwd P/E |",
          "|---|---|---:|---:|---:|---:|---:|---:|"]
    for r in rep.analysts.to_dict("records"):
        L.append(f"| {r['symbol']} ({_name(r)}) | {r.get('sector') or '—'} | {r['kurs']:.2f} | "
                 f"{r['recommendationMean']:.2f} | {int(r['numberOfAnalystOpinions'])} | {_p(r['potencjal'])} | "
                 f"{_p(r['ytd'])} | {_p(r.get('forwardPE'), '{:.1f}')} |")
    L += ["", "Uwaga: cel analityków to prognoza na 12 miesięcy, często chybiona; analitycy rzadko mówią „sprzedaj”. "
          "System tego nie testował.", ""]

    L += [f"## 4. Solidne spółki (≥ {QUALITY_MIN_SCORE}/6 kryteriów jakości, kapitalizacja ≥ 20 mld $, "
          f"fwd P/E ≤ {QUALITY_MAX_FPE:.0f})", "",
          "Kryteria: ROE > 15%, marża netto > 10%, dług/kapitał < 100%, wolna gotówka > 0, rosnące przychody i zysk.", "",
          "| Spółka | Sektor | Kurs $ | Jakość | Fwd P/E | ROE | Marża | Od 1.01 | Trend (nad SMA200) |",
          "|---|---|---:|---:|---:|---:|---:|---:|---|"]
    for r in rep.quality.to_dict("records"):
        L.append(f"| {r['symbol']} ({_name(r)}) | {r.get('sector') or '—'} | {r['kurs']:.2f} | {r['jakosc']}/6 | "
                 f"{r['forwardPE']:.1f} | {_p(r.get('returnOnEquity'))} | {_p(r.get('profitMargins'))} | "
                 f"{_p(r['ytd'])} | {'tak' if r.get('nad_sma200') else 'nie'} |")
    L += ["", "System nie testował wyboru po jakości (dane fundamentalne z Yahoo są tylko bieżące, bez historii).", ""]

    L += [f"## 5. Przed wynikami (raport w ciągu {EARNINGS_DAYS} dni, pobita prognoza EPS w ≥ "
          f"{EARNINGS_MIN_BEAT:.0%} z ostatnich {EARNINGS_LOOKBACK} raportów)", ""]
    if rep.earnings is not None and len(rep.earnings):
        L += ["| Termin (UTC) | Spółka | Kurs $ | Pobite prognozy | Mediana zaskoczenia | Od 1.01 | Fwd P/E |",
              "|---|---|---:|---:|---:|---:|---:|"]
        for r in rep.earnings.to_dict("records"):
            est = " (szac.)" if r.get("isEarningsDateEstimate") else ""
            L.append(f"| {r['termin']:%Y-%m-%d}{est} | {r['symbol']} ({_name(r)}) | {r['kurs']:.2f} | "
                     f"{r['beat']:.0%} z {r['n_rap']} | {_p(r['sur'], '{:+.1f}%')} | {_p(r['ytd'])} | "
                     f"{_p(r.get('forwardPE'), '{:.1f}')} |")
    else:
        L.append("Brak spółek spełniających kryteria w tym oknie.")
    L += ["", "Test: kupowanie po dobrych wynikach (PEAD, v5, 1460 transakcji 2011–2026) — odrzucone: +6,8% rocznie "
          "vs SPY +15,8% w PLN. Częste bicie prognoz jest już w cenie — rynek reaguje na skalę zaskoczenia "
          "i prognozy, nie na sam fakt.", ""]

    L += ["## 6. Zbieg list (spółka na ≥ 2 listach)", ""]
    if rep.overlap is not None and len(rep.overlap):
        L += ["| Spółka | Listy | Kurs $ | Od 1.01 | Fwd P/E | Cel analityków |", "|---|---|---:|---:|---:|---:|"]
        for r in rep.overlap.to_dict("records"):
            kurs = _p(r.get("kurs"), "{:.2f}")
            L.append(f"| {r['symbol']} ({_name(r)}) | {r['listy']} | {kurs} | {_p(r.get('ytd'))} | "
                     f"{_p(r.get('forwardPE'), '{:.1f}')} | {_p(r.get('potencjal'))} |")
    else:
        L.append("Żadna spółka nie jest na dwóch listach.")
    L += ["", "Zbieg list to punkt wyjścia do pełnej analizy (wycena, scenariusze), nie decyzja zakupu."]
    for n in rep.notes:
        L += ["", f"- {n}"]
    return "\n".join(L) + "\n"


SNAP_DIR = ROOT / "paper-trading" / "dane" / "migawki"
SNAP_COLS = ["symbol", "kurs", "marketCap", "forwardPE", "trailingPE", "recommendationMean", "numberOfAnalystOpinions",
             "targetMeanPrice", "earningsGrowth", "revenueGrowth", "returnOnEquity", "profitMargins", "debtToEquity",
             "freeCashflow", "earningsTimestampStart"]


def write_snapshot(stats: pd.DataFrame, info: pd.DataFrame, day: str, out_dir: Path = SNAP_DIR) -> Path:
    """Dzienna migawka ocen analityków i fundamentów (Yahoo daje tylko stan bieżący — historię budujemy sami,
    żeby za kilka miesięcy móc uczciwie zbadać np. zmiany rekomendacji). Jeden plik CSV.gz na dzień."""
    d = stats[["symbol", "kurs"]].merge(info, on="symbol", how="left")
    for c in SNAP_COLS:
        if c not in d:
            d[c] = np.nan
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{day}.csv.gz"
    d[SNAP_COLS].sort_values("symbol").to_csv(path, index=False, compression="gzip")
    return path


def load_snapshots(out_dir: Path = SNAP_DIR) -> pd.DataFrame:
    frames = [pd.read_csv(p).assign(dzien=p.name[:10]) for p in sorted(Path(out_dir).glob("*.csv.gz"))]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=SNAP_COLS + ["dzien"])


def compute(refresh: bool = False, progress=print) -> tuple[Report, pd.DataFrame, pd.DataFrame, pd.Timestamp, int]:
    """Listy raportu z pamięci notowań i fundamentów (bez zapisu plików). refresh=True najpierw pobiera dane."""
    from . import datastore, forward, pead, research, universe

    with datastore.connect() as cache:
        if refresh:
            forward.refresh_data(cache, progress=progress)
        m = universe.load_membership(cache, universe.SP500)
        members = sorted(m[m["end"].isna()]["symbol"].unique()) if len(m) else []
        start = (pd.Timestamp.today() - pd.DateOffset(years=2)).strftime("%Y-%m-%d")
        stocks = {s: research.clean_daily(df) for s, df in
                  datastore.load(cache, members, adjusted=True, start=start).items()}
        if refresh:
            fr = fetch_info(cache, members, progress=progress)
            progress(f"fundamenty: {fr}")
            er = pead.fetch(cache, members, progress=progress, max_age_days=7)
            progress(f"raporty kwartalne: {er}")
        info = load_info(cache, members)
        hist = pead.load(cache, members)
    day = max(df.index[-1] for df in stocks.values() if len(df))
    stats = price_stats(stocks, day)
    whales = wieloryby.latest_changes(wieloryby.load_snapshots())
    rep = build(stats, info, hist, whales, pd.Timestamp.now(tz="UTC"))
    rep.day = f"{pd.Timestamp.now(tz='UTC'):%Y-%m-%d} (notowania do {day.date()})"
    return rep, stats, info, day, len(members)


def run(refresh: bool = True, progress=print, out_dir: Path = OUT_DIR) -> tuple[Report, Path]:
    rep, stats, info, day, n_members = compute(refresh, progress)
    if len(info) < n_members:
        rep.notes.append(f"Fundamenty z Yahoo: {len(info)}/{n_members} spółek S&P 500.")
    if len(info):
        snap = write_snapshot(stats, info, str(day.date()))
        rep.notes.append(f"Migawka ocen analityków i fundamentów: `{snap.relative_to(ROOT)}` "
                         f"({len(load_snapshots().dzien.unique())} dni historii).")
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"raport-{pd.Timestamp.now(tz='UTC'):%Y-%m-%d}.md"
    path.write_text(render(rep), encoding="utf-8")
    return rep, path
