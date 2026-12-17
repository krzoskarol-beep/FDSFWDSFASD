"""Portfele treningowe — codzienne kupno na otwarciu na papierze, rozliczenie i wnioski (bez brokera, bez bramki).

Reguły: paper-trading/trening/ksiegi.yaml (zapisane z góry). Stan: paper-trading/trening/stan.json.

Kolejność dnia:
- `decyduj` (przed otwarciem USA, 14:37 czasu polskiego): każdy portfel wybiera najwyżej `nowych_dziennie` spółek
  z listy raportu brokerskiego; zlecenie dostaje znacznik czasu decyzji.
- `rozlicz` (po sesji USA): zlecenie wykonuje się na otwarciu pierwszej sesji, która zaczęła się po decyzji
  (9:30 czasu Nowego Jorku) — nigdy po cenie znanej w chwili decyzji. Potem stop (od minimum dnia wejścia; luka →
  otwarcie) i wyjście czasowe na zamknięciu `trzymanie_sesji`-tej sesji. Wycena w walucie z `ksiegi.yaml` (`waluta`: USD albo PLN), porównanie z SPY w tej samej walucie.

Ceny: seria skorygowana (dywidendy, splity) — zwrot pozycji = skorygowane zamknięcie / skorygowane otwarcie wejścia,
więc split w trakcie pozycji nie psuje wyniku. Koszty: prowizja od wartości po obu stronach + poślizg na akcję.
Te portfele NIE generują zleceń do brokera i nie wpływają na listę dopuszczonych strategii.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "paper-trading" / "trening"
CONFIG = DIR / "ksiegi.yaml"
STATE = DIR / "stan.json"
NY = "America/New_York"


def load_config(path: Path = CONFIG) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def new_state(cfg: dict) -> dict:
    return {"wersja_regul": cfg["wersja"], "start": cfg["start"],
            "ksiegi": {k: {"gotowka": cfg["kapital"], "pozycje": [], "zamkniete": [], "zlecenia": [],
                           "wartosc": cfg["kapital"], "wycena_dnia": None} for k in cfg["ksiegi"]},
            "spy_start": None}


def load_state(cfg: dict, path: Path = STATE) -> dict:
    """Stan z pliku; portfele dopisane w nowszej wersji reguł startują z kapitałem początkowym."""
    if not Path(path).exists():
        return new_state(cfg)
    st = json.loads(Path(path).read_text(encoding="utf-8"))
    fresh = new_state(cfg)["ksiegi"]
    for k in cfg["ksiegi"]:
        st["ksiegi"].setdefault(k, fresh[k])
    st["wersja_regul"] = cfg["wersja"]
    return st


def save_state(st: dict, path: Path = STATE) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(st, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


# ------------------------------------------------------------------ wybór (z list raportu brokerskiego)

def rankings(rep) -> dict[str, list[str]]:
    """Kolejność spółek dla każdego portfela — z list raportu brokerskiego (reguły w ksiegi.yaml)."""
    out: dict[str, list[str]] = {}
    q = rep.quality
    out["jakosc"] = list(q[q["nad_sma200"] == True]["symbol"]) if q is not None and len(q) else []   # noqa: E712
    out["analitycy"] = list(rep.analysts["symbol"]) if rep.analysts is not None and len(rep.analysts) else []
    ld = rep.leaders
    out["liderzy"] = (list(ld[(ld["nad_sma200"] == True) & (ld["od_szczytu"] >= -0.10)]["symbol"])   # noqa: E712
                      if ld is not None and len(ld) else [])
    c = rep.consensus
    if c is not None and len(c) and "ticker" in c:
        w = c[(c["kupuje"] >= 1) & c["ticker"].notna()].sort_values(["wieloryby", "kupuje"], ascending=False)
        out["wieloryby"] = list(w["ticker"])
    else:
        out["wieloryby"] = []
    ov = rep.overlap
    out["zbieg"] = list(ov.sort_values("ile", ascending=False)["symbol"]) if ov is not None and len(ov) else []
    return out


def decide(st: dict, cfg: dict, ranks: dict[str, list[str]], now: pd.Timestamp) -> list[tuple[str, str]]:
    """Dopisuje zlecenia kupna (do wykonania na najbliższym otwarciu po `now`). Zwraca (portfel, spółka)."""
    made = []
    for name, book in st["ksiegi"].items():
        held = {p["symbol"] for p in book["pozycje"]} | {z["symbol"] for z in book["zlecenia"]}
        free = cfg["pozycji_max"] - len(book["pozycje"]) - len(book["zlecenia"])
        n = min(free, cfg["nowych_dziennie"] - len(book["zlecenia"]))   # niewykonane zlecenie = limit sesji zajęty
        for sym in ranks.get(name, []):
            if n <= 0:
                break
            if sym in held:
                continue
            book["zlecenia"].append({"symbol": sym, "decyzja": now.isoformat()})
            made.append((name, sym))
            held.add(sym)
            n -= 1
    return made


# ------------------------------------------------------------------ wykonanie i rozliczenie

def first_session_after(index: pd.DatetimeIndex, decided: pd.Timestamp) -> int | None:
    """Indeks pierwszej sesji, której otwarcie (9:30 NY) jest po chwili decyzji."""
    t = decided.tz_convert(NY) if decided.tzinfo else decided.tz_localize("UTC").tz_convert(NY)
    d = pd.Timestamp(t.date())
    i = index.searchsorted(d, side="left" if (t.hour, t.minute) < (9, 30) else "right")
    return int(i) if i < len(index) else None


def _fx(fx: pd.Series | None, d: pd.Timestamp) -> float:
    if fx is None or not len(fx):
        return 1.0
    v = fx.loc[:d]
    return float(v.iloc[-1]) if len(v) else float(fx.iloc[0])


def _cur(cfg: dict) -> str:
    return "$" if cfg.get("waluta", "PLN") == "USD" else "zł"


def settle(st: dict, cfg: dict, prices: dict[str, pd.DataFrame], fx: pd.Series | None) -> list[str]:
    """Wykonuje zlecenia, sprawdza stopy i wyjścia czasowe, wycenia portfele. Zwraca zdarzenia (opis po polsku).
    `fx` = kurs USD→waluta portfela (None przy portfelach w USD)."""
    ev, cur = [], _cur(cfg)
    k = cfg["koszty"]
    for name, book in st["ksiegi"].items():
        # 1. zlecenia → pozycje (otwarcie pierwszej sesji po decyzji)
        keep = []
        for z in book["zlecenia"]:
            df = prices.get(z["symbol"])
            if df is None or df.empty:
                keep.append(z)
                continue
            i = first_session_after(df.index, pd.Timestamp(z["decyzja"]))
            if i is None:
                keep.append(z)                                    # sesja jeszcze się nie odbyła
                continue
            d = df.index[i]
            o = float(df["open"].iloc[i])
            raw = float(df["open_raw"].iloc[i]) if "open_raw" in df else o
            alloc = min(book["wartosc"] / cfg["pozycji_max"], book["gotowka"])
            cost_rate = k["prowizja_pct"] + k["poslizg_usd"] / max(raw, 0.01)
            if alloc <= 0:
                ev.append(f"{name}: {z['symbol']} — brak gotówki, zlecenie anulowane")
                continue
            book["gotowka"] -= alloc
            book["pozycje"].append({"symbol": z["symbol"], "decyzja": z["decyzja"], "wejscie": str(d.date()),
                                    "cena_wejscia": o, "cena_wejscia_usd": raw, "fx_wejscia": _fx(fx, d),
                                    "wplata": alloc, "netto": alloc * (1 - cost_rate),
                                    "stop": o * (1 - cfg["stop_pct"])})
            ev.append(f"{name}: KUPNO {z['symbol']} na otwarciu {d.date()} po {raw:.2f} $ ({alloc:,.0f} {cur})")
        book["zlecenia"] = keep
        # 2. stopy i wyjścia czasowe
        still = []
        for p in book["pozycje"]:
            df = prices.get(p["symbol"])
            if df is None or df.empty:
                still.append(p)
                continue
            e = df.index.searchsorted(pd.Timestamp(p["wejscie"]))
            o, l, c = (df[x].to_numpy(float) for x in ("open", "low", "close"))
            ex = None
            last = min(len(df), e + cfg["trzymanie_sesji"])
            for j in range(e, last):
                if j > e and o[j] <= p["stop"]:
                    ex = (j, o[j], "stop (luka)")
                    break
                if l[j] <= p["stop"]:
                    ex = (j, p["stop"], "stop")
                    break
            if ex is None and e + cfg["trzymanie_sesji"] <= len(df):
                j = e + cfg["trzymanie_sesji"] - 1
                ex = (j, c[j], f"{cfg['trzymanie_sesji']} sesji")
            if ex is None:
                still.append(p)
                continue
            j, px, why = ex
            d = df.index[j]
            raw_px = px * p["cena_wejscia_usd"] / p["cena_wejscia"]
            cost_rate = k["prowizja_pct"] + k["poslizg_usd"] / max(raw_px, 0.01)
            out = p["netto"] * (px / p["cena_wejscia"]) * (_fx(fx, d) / p["fx_wejscia"]) * (1 - cost_rate)
            book["gotowka"] += out
            wynik = out - p["wplata"]
            book["zamkniete"].append(dict(p, wyjscie=str(d.date()), cena_wyjscia=px, powod=why, wynik_kw=wynik,
                                          wynik_pct=wynik / p["wplata"]))
            ev.append(f"{name}: SPRZEDAŻ {p['symbol']} {d.date()} ({why}) {wynik:+,.0f} {cur} ({wynik / p['wplata']:+.1%})")
        book["pozycje"] = still
        # 3. wycena
        val, last_day = book["gotowka"], None
        for p in book["pozycje"]:
            df = prices.get(p["symbol"])
            if df is None or df.empty:
                val += p["netto"]
                continue
            d = df.index[-1]
            last_day = d if last_day is None or d > last_day else last_day
            p["wartosc_biezaca"] = p["netto"] * (float(df["close"].iloc[-1]) / p["cena_wejscia"]) * \
                (_fx(fx, d) / p["fx_wejscia"])
            val += p["wartosc_biezaca"]
        book["wartosc"] = val
        book["wycena_dnia"] = str(last_day.date()) if last_day is not None else book.get("wycena_dnia")
    return ev


def spy_since(st: dict, spy: pd.DataFrame | None, fx: pd.Series | None) -> float | None:
    """Zwrot SPY w walucie portfela od otwarcia pierwszej sesji startu treningu (ten sam sposób wejścia co portfele)."""
    if spy is None or spy.empty:
        return None
    start = pd.Timestamp(st["start"])
    s = spy[spy.index >= start]
    if s.empty:
        return None
    d0, d1 = s.index[0], s.index[-1]
    return float(s["close"].iloc[-1] / s["open"].iloc[0] * _fx(fx, d1) / _fx(fx, d0) - 1)


def report(st: dict, cfg: dict, spy_ret: float | None) -> str:
    cur, w = _cur(cfg), cfg.get("waluta", "PLN")
    L = ["# Portfele treningowe (papier, bez brokera)", "",
         f"Start {st['start']}, kapitał {cfg['kapital']:,.0f} {cur} na portfel; reguły w `ksiegi.yaml` (wersja "
         f"{cfg['wersja']}). To pomiar na żywo, nie handel — portfele nie generują zleceń do brokera.", "",
         f"SPY w {w} od startu: {'—' if spy_ret is None else f'{spy_ret:+.2%}'}", "",
         f"| Portfel | Wartość {cur} | Wynik | vs SPY | Otwarte | Zamknięte | Trafność | Śr. wynik transakcji |",
         "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name, b in st["ksiegi"].items():
        r = b["wartosc"] / cfg["kapital"] - 1
        cl = b["zamkniete"]
        hit = f"{np.mean([c['wynik_kw'] > 0 for c in cl]):.0%}" if cl else "—"
        avg = f"{np.mean([c['wynik_pct'] for c in cl]):+.1%}" if cl else "—"
        vs = "—" if spy_ret is None else f"{(r - spy_ret) * 100:+.1f} pkt"
        L.append(f"| {name} | {b['wartosc']:,.0f} | {r:+.2%} | {vs} | {len(b['pozycje'])} | {len(cl)} | {hit} | {avg} |")
    L += ["", "## Otwarte pozycje", "", f"| Portfel | Spółka | Wejście | Cena $ | Wartość {cur} |", "|---|---|---|---:|---:|"]
    for name, b in st["ksiegi"].items():
        for p in b["pozycje"]:
            L.append(f"| {name} | {p['symbol']} | {p['wejscie']} | {p['cena_wejscia_usd']:.2f} | "
                     f"{p.get('wartosc_biezaca', p['netto']):,.0f} |")
        for z in b["zlecenia"]:
            L.append(f"| {name} | {z['symbol']} | zlecenie na otwarcie (decyzja {z['decyzja'][:16]}) | — | — |")
    L += ["", "Wnioski: `paper-trading/trening/dziennik.md`. Mała liczba transakcji = wynik w dużej mierze przypadkowy; "
          "porównania między portfelami mają sens dopiero po kilkudziesięciu zamkniętych transakcjach."]
    return "\n".join(L) + "\n"


def _load_prices(symbols: list[str], refresh: bool = True):
    """Ceny do rozliczenia. Najpierw dociąga świece spółek z portfeli, SPY i USD/PLN: spółki spoza listy śledzonej
    nie mają inaczej świecy z dnia, a świeca zapisana w trakcie sesji nie jest ceną zamknięcia."""
    from . import datastore

    with datastore.connect() as cache:
        if refresh:
            datastore.update_daily(cache, sorted(set(symbols) | {"SPY", "PLN=X"}))
        start = "2026-11-01"
        adj = datastore.load(cache, symbols + ["SPY"], adjusted=True, start=start)
        raw = datastore.load(cache, symbols + ["SPY"], adjusted=False, start=start)
        fx = datastore.load(cache, ["PLN=X"], adjusted=False, start=start).get("PLN=X")
    out = {}
    for s, df in adj.items():
        df = df.copy()
        if s in raw:
            df["open_raw"] = raw[s]["open"].reindex(df.index)
        out[s] = df
    return out, (fx["close"] if fx is not None else None)


def append_journal(lines: list[str], path: Path = DIR / "dziennik.md") -> None:
    if not path.exists():
        path.write_text("# Dziennik treningu — zdarzenia i wnioski\n", encoding="utf-8")
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    with path.open("a", encoding="utf-8") as f:
        f.write(f"\n### {ts}\n\n" + "\n".join(f"- {x}" for x in lines) + "\n")


def cmd_decide(progress=print) -> list[tuple[str, str]]:
    from . import raport_brokerski

    cfg = load_config()
    st = load_state(cfg)
    from . import zrodla

    rep, *_ = raport_brokerski.compute(refresh=False, progress=progress)
    now = pd.Timestamp.now(tz="UTC")
    ranks = rankings(rep) | zrodla.rankings(now)
    made = decide(st, cfg, ranks, now)
    save_state(st)
    append_journal([f"{n}: zlecenie kupna {s} na najbliższe otwarcie" for n, s in made] or ["brak nowych zleceń"])
    return made


def cmd_settle(refresh: bool = True) -> tuple[list[str], Path]:
    cfg = load_config()
    st = load_state(cfg)
    syms = sorted({p["symbol"] for b in st["ksiegi"].values() for p in b["pozycje"] + b["zlecenia"]})
    prices, fx = _load_prices(syms, refresh)
    if cfg.get("waluta", "PLN") == "USD":
        fx = None                                                     # portfele w dolarach: bez przeliczenia
    ev = settle(st, cfg, prices, fx)
    spy_ret = spy_since(st, prices.get("SPY"), fx)
    save_state(st)
    path = DIR / "portfele.md"
    path.write_text(report(st, cfg, spy_ret), encoding="utf-8")
    if ev:
        append_journal(ev)
    return ev, path
