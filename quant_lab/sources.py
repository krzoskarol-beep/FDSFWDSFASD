"""Etap 6: źródła informacji — wyłącznie legalne, publiczne, w miarę możliwości darmowe API.

Każda obserwacja ma trzy znaczniki czasu:
- `published_ts` — chwila podana przez źródło (np. czas przyjęcia zgłoszenia w EDGAR, data dnia statystyki),
- `available_ts` — najwcześniejsza chwila, w której system mógł ją znać; dla danych pobieranych na żywo jest to
  chwila pobrania (nie wcześniej), dla historii uzupełnianej wstecz — czas publikacji powiększony o opóźnienie
  zadeklarowane dla źródła (np. statystyka dzienna dostępna po zakończeniu dnia),
- `fetched_ts` — chwila pobrania przez system.
Decyzja w chwili t może korzystać tylko z obserwacji o `available_ts ≤ t` (`as_of`).

Źródło niedostępne (host zablokowany, wymagana deklaracja tożsamości, błąd HTTP, zmiana formatu) jest
oznaczane jako niedostępne wraz z przyczyną — nigdy nie jest zastępowane wartościami zastępczymi.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

import numpy as np
import pandas as pd
import requests

from . import db

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) quant-lab-research/1.0", "Accept": "application/json"}
HL_INFO = "https://api.hyperliquid.xyz/info"
HL_LEADERBOARD = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"
LLAMA_STABLES = "https://stablecoins.llama.fi/stablecoins?includePrices=false"
LLAMA_STABLE_HISTORY = "https://stablecoins.llama.fi/stablecoincharts/all"
EDGAR_CURRENT = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type={form}&count=100&output=atom"
YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
KRAKEN_FUT_HISTORY = "https://futures.kraken.com/derivatives/api/v3/history?symbol={sym}"
KRAKEN_FUT_SYMBOLS = {"BTC": "PF_XBTUSD", "ETH": "PF_ETHUSD", "SOL": "PF_SOLUSD", "XRP": "PF_XRPUSD",
                      "DOGE": "PF_DOGEUSD"}
ETFS = {"IBIT": "BTC", "FBTC": "BTC", "GBTC": "BTC", "ARKB": "BTC", "ETHA": "ETH", "FETH": "ETH"}
# spółki, których transakcje insiderów (Form 4) mają znaczenie dla rynku kryptowalut — dopasowanie po nazwie
FORM4_WATCH = r"\b(strategy inc|microstrategy|coinbase|mara holdings|marathon digital|riot platforms|cleanspark|" \
              r"core scientific|galaxy digital|block, inc|robinhood|bitmine|metaplanet|semler)\b"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS source_status(source TEXT PRIMARY KEY, category TEXT, status TEXT, reason TEXT,
  checked_at TEXT, last_ok_at TEXT, observations INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS source_checks(seq INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, status TEXT,
  reason TEXT, checked_at TEXT, new_observations INTEGER, seconds REAL);
CREATE TABLE IF NOT EXISTS source_obs(source TEXT NOT NULL, key TEXT NOT NULL, published_ts INTEGER NOT NULL,
  available_ts INTEGER NOT NULL, fetched_ts INTEGER NOT NULL, value REAL, payload TEXT, payload_sha TEXT,
  PRIMARY KEY(source, key, published_ts));
CREATE INDEX IF NOT EXISTS source_obs_avail ON source_obs(source, available_ts);
"""
APPEND_ONLY = ["source_checks", "source_obs"]


class SourceUnavailable(Exception):
    """Źródło nie może zostać odczytane z przyczyny niezależnej od jego treści (dostęp, tożsamość, HTTP)."""


@dataclass
class Obs:
    key: str
    published_ts: int
    value: float | None
    payload: dict | None = None
    lag_s: int = 0  # opóźnienie dostępności względem publikacji przy uzupełnianiu historii
    event_ts: int | None = None  # AUDIT V2 pkt 20: kiedy zdarzenie NASTĄPIŁO (np. data transakcji insidera)


@dataclass
class Source:
    name: str
    category: str
    url: str
    legal: str
    official: bool = True
    min_interval_s: int = 3600
    # AUDIT V2 pkt 20 — znaczenie daty zdarzenia: "snapshot" = stan w chwili publikacji (zdarzenie = publikacja);
    # "document" = zdarzenie opisane w dokumencie, znane dopiero po jego odczytaniu (np. Form 4: transakcja
    # do 2 dni roboczych przed zgłoszeniem; 13F: koniec kwartału do 45 dni przed zgłoszeniem)
    event: str = "snapshot"


REGISTRY: dict[str, Source] = {s.name: s for s in [
    Source("hyperliquid_market", "derivatives", HL_INFO, "publiczne API Hyperliquid (dokumentowane, bez klucza)"),
    Source("hyperliquid_leaders", "copy_trading", HL_LEADERBOARD,
           "publiczny ranking wyświetlany w interfejsie app.hyperliquid.xyz (punkt nieudokumentowany) + "
           "dokumentowane clearinghouseState dla adresów", official=False),
    Source("stablecoin_supply", "stablecoin_flows", LLAMA_STABLES, "publiczne API DefiLlama (bez klucza)",
           official=False),
    Source("stablecoin_supply_history", "stablecoin_flows", LLAMA_STABLE_HISTORY,
           "publiczne API DefiLlama (bez klucza)", official=False, min_interval_s=86400),
    Source("sec_form4", "insider_transactions", EDGAR_CURRENT.format(form="4"),
           "SEC EDGAR (dane publiczne; wymagany User-Agent z kontaktem wg zasad SEC)", event="document"),
    Source("sec_13f", "institutional_holdings", EDGAR_CURRENT.format(form="13F-HR"),
           "SEC EDGAR (dane publiczne; wymagany User-Agent z kontaktem wg zasad SEC)", event="document"),
    Source("kraken_liquidations", "liquidations", KRAKEN_FUT_HISTORY.format(sym="PF_XBTUSD"),
           "publiczna historia transakcji Kraken Futures (bez klucza). PRÓBKA: tylko ostatnie 100 transakcji na "
           "instrument w chwili odczytu — okno pokrycia zapisywane przy każdej obserwacji, bez ekstrapolacji",
           min_interval_s=600),
    Source("us_politicians", "politician_trades", "", "ujawnienia STOCK Act publikują efdsearch.senate.gov i "
           "disclosures-clerk.house.gov (PDF/formularze, opóźnienie do 45 dni); hosty niedostępne z tego "
           "środowiska; agregatory komercyjne wymagają klucza"),
    Source("etf_dollar_volume", "etf_flows", YAHOO_CHART.format(sym="IBIT"),
           "Yahoo Finance (publiczne notowania) — obrót ETF jako przybliżenie, NIE przepływy kreacji/umorzeń",
           official=False),
    Source("etf_creations", "etf_flows", "", "przepływy kreacji/umorzeń publikują emitenci i agregatory; brak "
           "darmowego API dostępnego z tego środowiska"),
    Source("onchain_whales", "whale_tracking", "", "transfery on-chain (Etherscan/Whale Alert) wymagają klucza "
           "API lub płatnego planu; hosty niedostępne z tego środowiska"),
]}


def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA_SQL)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(source_obs)")}
    if "event_ts" not in cols:          # migracja: data zdarzenia (NULL = nieznana)
        conn.execute("ALTER TABLE source_obs ADD COLUMN event_ts INTEGER")
    for t in APPEND_ONLY:
        conn.execute(f"CREATE TRIGGER IF NOT EXISTS {t}_no_update BEFORE UPDATE ON {t} "
                     f"BEGIN SELECT RAISE(ABORT, '{t}: tylko do dopisywania'); END")
        conn.execute(f"CREATE TRIGGER IF NOT EXISTS {t}_no_delete BEFORE DELETE ON {t} "
                     f"BEGIN SELECT RAISE(ABORT, '{t}: tylko do dopisywania'); END")
    conn.commit()


# ----------------------------------------------------------------------------------------------- HTTP

def _classify(e: Exception) -> str:
    s = str(e)
    if isinstance(e, requests.exceptions.ProxyError) or "403" in s and "proxy" in s.lower():
        return "host niedozwolony przez ustawienia sieci środowiska"
    if "Undeclared Automated Tool" in s:
        return "SEC odrzuca zapytania bez zadeklarowanego User-Agent z kontaktem (ustaw QUANT_LAB_SEC_UA)"
    return f"{type(e).__name__}: {s[:200]}"


def http_get(url: str, headers: dict | None = None, timeout: float = 20.0) -> bytes:
    try:
        r = requests.get(url, headers={**UA, **(headers or {})}, timeout=timeout)
    except requests.RequestException as e:
        raise SourceUnavailable(_classify(e)) from e
    if r.status_code >= 400:
        body = r.text[:400]
        raise SourceUnavailable(_classify(Exception(f"HTTP {r.status_code}: {body}")))
    return r.content


def http_post_json(url: str, body: dict, timeout: float = 20.0):
    try:
        r = requests.post(url, json=body, headers={**UA, "Content-Type": "application/json"}, timeout=timeout)
    except requests.RequestException as e:
        raise SourceUnavailable(_classify(e)) from e
    if r.status_code >= 400:
        raise SourceUnavailable(f"HTTP {r.status_code}: {r.text[:200]}")
    return r.json()


def sec_headers() -> dict:
    ua = os.environ.get("QUANT_LAB_SEC_UA", "").strip()
    if not ua or "@" not in ua:
        raise SourceUnavailable("SEC wymaga User-Agent z nazwą i adresem kontaktowym (zasady fair access); "
                                "ustaw zmienną QUANT_LAB_SEC_UA, np. 'Nazwa Projektu kontakt@domena'")
    return {"User-Agent": ua, "Accept": "application/atom+xml"}


# -------------------------------------------------------------------------------------------- parsery

def _f(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if np.isfinite(v) else None


def parse_hl_meta(resp, now: int) -> list[Obs]:
    """metaAndAssetCtxs: [ {universe:[{name,...}]}, [ {funding, openInterest, markPx, ...}, ... ] ]."""
    try:
        universe, ctxs = resp[0]["universe"], resp[1]
    except (KeyError, IndexError, TypeError) as e:
        raise ValueError(f"hyperliquid metaAndAssetCtxs: zmieniony format ({e})") from e
    out = []
    for u, c in zip(universe, ctxs):
        coin = u.get("name")
        mark, oi, fund = _f(c.get("markPx")), _f(c.get("openInterest")), _f(c.get("funding"))
        if not coin or mark is None:
            continue
        if fund is not None:
            out.append(Obs(f"{coin}:funding", now, fund))
        if oi is not None:
            out.append(Obs(f"{coin}:oi_usd", now, oi * mark))
        out.append(Obs(f"{coin}:mark", now, mark))
    return out


def parse_hl_leaderboard(resp, top: int = 20, min_account: float = 1e6, window: str = "month") -> list[dict]:
    """Ranking interfejsu: {"leaderboardRows": [{"ethAddress", "accountValue", "windowPerformances":
    [["day", {"pnl","roi","vlm"}], ...]}]}. Wybór: konta ≥ min_account, sortowane po zysku w oknie."""
    rows = resp.get("leaderboardRows") if isinstance(resp, dict) else None
    if rows is None:
        raise ValueError("hyperliquid leaderboard: brak leaderboardRows (zmieniony format)")
    out = []
    for r in rows:
        acct = _f(r.get("accountValue"))
        perf = dict((w, p) for w, p in r.get("windowPerformances", []) if isinstance(p, dict))
        pnl = _f(perf.get(window, {}).get("pnl"))
        addr = r.get("ethAddress")
        if addr and acct is not None and acct >= min_account and pnl is not None:
            out.append({"address": addr.lower(), "account_value": acct, "pnl": pnl,
                        "roi": _f(perf.get(window, {}).get("roi"))})
    out.sort(key=lambda d: d["pnl"], reverse=True)
    return out[:top]


def parse_hl_positions(resp, address: str) -> tuple[int, list[Obs]]:
    """clearinghouseState → pozycje (wartość ze znakiem: szi > 0 długa, < 0 krótka)."""
    try:
        t = int(resp["time"]) // 1000
        acct = _f(resp["marginSummary"]["accountValue"])
        pos = resp["assetPositions"]
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f"hyperliquid clearinghouseState: zmieniony format ({e})") from e
    out = [Obs(f"{address}:account_value", t, acct)]
    for p in pos:
        q = p.get("position", {})
        coin, szi, val = q.get("coin"), _f(q.get("szi")), _f(q.get("positionValue"))
        if coin and szi is not None and val is not None:
            out.append(Obs(f"{address}:{coin}", t, float(np.sign(szi)) * abs(val)))
    return t, out


def aggregate_leaders(pos: list[Obs]) -> list[Obs]:
    """Zagregowane ustawienie liderów per moneta: netto / brutto (−1 = wszyscy krótko, +1 = wszyscy długo)."""
    if not pos:
        return []
    t = max(o.published_ts for o in pos)
    net, gross, n = {}, {}, {}
    for o in pos:
        addr, coin = o.key.split(":", 1)
        if coin == "account_value" or o.value is None:
            continue
        net[coin] = net.get(coin, 0.0) + o.value
        gross[coin] = gross.get(coin, 0.0) + abs(o.value)
        n[coin] = n.get(coin, 0) + 1
    return [Obs(f"agg:{c}", t, net[c] / gross[c] if gross[c] > 0 else 0.0,
                {"net_usd": net[c], "gross_usd": gross[c], "accounts": n[c]}) for c in net]


def parse_llama_current(resp, now: int) -> list[Obs]:
    assets = resp.get("peggedAssets") if isinstance(resp, dict) else None
    if assets is None:
        raise ValueError("defillama stablecoins: brak peggedAssets (zmieniony format)")
    out, total = [], 0.0
    for a in assets:
        v = _f((a.get("circulating") or {}).get("peggedUSD"))
        if v is None:
            continue
        total += v
        if a.get("symbol") in ("USDT", "USDC", "DAI", "USDe", "FDUSD", "PYUSD"):
            out.append(Obs(f"{a['symbol']}:supply_usd", now, v))
    out.append(Obs("total:supply_usd", now, total))
    return out


def parse_llama_history(resp) -> list[Obs]:
    """stablecoincharts/all: [{"date": "1617235200", "totalCirculatingUSD": {"peggedUSD": x}}, ...].
    Wartość dnia D jest znana po jego zakończeniu → opóźnienie dostępności 1 dzień."""
    if not isinstance(resp, list):
        raise ValueError("defillama stablecoincharts: oczekiwano listy")
    out = []
    for r in resp:
        d = r.get("date")
        v = _f((r.get("totalCirculatingUSD") or r.get("totalCirculating") or {}).get("peggedUSD"))
        if d is not None and v is not None:
            out.append(Obs("total:supply_usd", int(d), v, lag_s=86400))
    return out


ATOM = "{http://www.w3.org/2005/Atom}"


def parse_edgar_atom(raw: bytes, watch: str | None = None) -> list[Obs]:
    """Bieżące zgłoszenia EDGAR (Atom). Tytuł: '4 - Strategy Inc (0001050446) (Issuer)'. Czas `updated`
    to czas przyjęcia zgłoszenia przez SEC — od tej chwili jest ono publiczne."""
    root = ET.fromstring(raw)
    out = []
    for e in root.iter(f"{ATOM}entry"):
        title = (e.findtext(f"{ATOM}title") or "").strip()
        upd = e.findtext(f"{ATOM}updated") or ""
        link = e.find(f"{ATOM}link")
        href = link.get("href") if link is not None else ""
        m = re.match(r"^(\S+)\s+-\s+(.*?)\s+\((\d{10})\)\s+\((\w+)\)", title)
        if not m or not upd:
            continue
        form, name, cik, role = m.groups()
        if watch and not re.search(watch, name, re.I):
            continue
        ts = int(datetime.fromisoformat(upd).timestamp())
        acc = re.search(r"(\d{10}-\d{2}-\d{6})", href or "")
        key = f"{form}:{cik}:{acc.group(1) if acc else hashlib.sha1(title.encode()).hexdigest()[:12]}:{role}"
        out.append(Obs(key, ts, None, {"form": form, "company": name, "cik": cik, "role": role, "url": href}))
    return out


def parse_yahoo_daily(resp, etf: str) -> list[Obs]:
    try:
        res = resp["chart"]["result"][0]
        ts = res["timestamp"]
        q = res["indicators"]["quote"][0]
    except (KeyError, IndexError, TypeError) as e:
        raise ValueError(f"yahoo {etf}: zmieniony format ({e})") from e
    out = []
    for i, t in enumerate(ts):
        c, v = _f(q["close"][i]), _f(q["volume"][i])
        if c is not None and v is not None:
            # świeca dzienna znana po sesji: dostępność = początek dnia + 1 dzień (ostrożnie)
            out.append(Obs(f"{etf}:dollar_volume", int(t), c * v, {"close": c, "volume": v}, lag_s=86400))
    return out


# -------------------------------------------------------------------------------------------- adaptery

def _hl_market(get, post, now) -> list[Obs]:
    return parse_hl_meta(post(HL_INFO, {"type": "metaAndAssetCtxs"}), now)


def _hl_leaders(get, post, now, top: int = 20) -> list[Obs]:
    leaders = parse_hl_leaderboard(json.loads(get(HL_LEADERBOARD)), top)
    pos: list[Obs] = []
    for ld in leaders:
        _, obs = parse_hl_positions(post(HL_INFO, {"type": "clearinghouseState", "user": ld["address"]}),
                                    ld["address"])
        pos += obs
    agg = aggregate_leaders(pos)
    meta = Obs("leaders", now, float(len(leaders)), {"leaders": leaders})
    return pos + agg + [meta]


def _llama_current(get, post, now) -> list[Obs]:
    return parse_llama_current(json.loads(get(LLAMA_STABLES)), now)


def _llama_history(get, post, now) -> list[Obs]:
    return parse_llama_history(json.loads(get(LLAMA_STABLE_HISTORY)))


def _sec(form: str, watch: str | None, enrich: int = 20):
    def run(get, post, now):
        hdr = sec_headers()
        obs = parse_edgar_atom(get(EDGAR_CURRENT.format(form=form), hdr), watch)
        return edgar_event_dates(get, obs, hdr, limit=enrich)
    return run


# ----------------------------------------------------- AUDIT V2 pkt 20: data zdarzenia ≠ data publikacji

def _d(s: str | None) -> int | None:
    """Data z dokumentu SEC (RRRR-MM-DD albo MM-DD-RRRR) → początek dnia UTC."""
    if not s:
        return None
    s = s.strip()[:10]
    for fmt in ("%Y-%m-%d", "%m-%d-%Y"):
        try:
            return int(datetime.strptime(s, fmt).replace(tzinfo=timezone.utc).timestamp())
        except ValueError:
            continue
    return None


def _strip_ns(raw: bytes):
    root = ET.fromstring(raw)
    for el in root.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return root


def parse_form4_xml(raw: bytes) -> dict:
    """ownershipDocument (Form 4): okres raportu i daty transakcji (najwcześniejsza = data zdarzenia)."""
    root = _strip_ns(raw)
    dates = [_d(e.findtext("value")) for e in root.iter("transactionDate")]
    dates = [d for d in dates if d is not None]
    period = _d(root.findtext("periodOfReport"))
    return {"event_ts": min(dates) if dates else period, "transaction_dates": sorted(set(dates)),
            "period_of_report": period}


def parse_13f_primary(raw: bytes) -> dict:
    """primary_doc.xml (13F-HR): koniec kwartału, którego dotyczą pozycje = data zdarzenia."""
    root = _strip_ns(raw)
    period = _d(root.findtext(".//periodOfReport")) or _d(root.findtext(".//reportCalendarOrQuarter"))
    return {"event_ts": period, "period_of_report": period}


def edgar_event_dates(get, obs: list[Obs], headers: dict, limit: int = 20) -> list[Obs]:
    """Uzupełnia datę zdarzenia z dokumentu zgłoszenia (index.json → XML). Gdy dokumentu nie da się odczytać,
    data zdarzenia zostaje nieznana (NULL) — nigdy nie jest zastępowana datą publikacji."""
    done = 0
    for o in sorted(obs, key=lambda x: x.published_ts, reverse=True):
        if done >= limit or not o.payload or not o.payload.get("url"):
            continue
        base = o.payload["url"].rsplit("/", 1)[0]
        try:
            idx = json.loads(get(base + "/index.json", headers))
            names = [i.get("name", "") for i in idx.get("directory", {}).get("item", [])]
            form = o.payload.get("form", "")
            if form.startswith("13F"):
                xml = next((n for n in names if n.lower() == "primary_doc.xml"), None)
                parse = parse_13f_primary
            else:
                xml = next((n for n in names if n.lower().endswith(".xml") and "primary_doc" not in n.lower()), None)
                parse = parse_form4_xml
            if xml is None:
                continue
            info = parse(get(f"{base}/{xml}", headers))
        except (SourceUnavailable, ValueError, ET.ParseError, KeyError):
            continue
        done += 1
        o.event_ts = info.get("event_ts")
        o.payload = {**o.payload, **{k: v for k, v in info.items() if k != "event_ts"}}
    return obs


def parse_kraken_history(resp, coin: str) -> list[Obs]:
    """Próbka likwidacji z ostatnich transakcji Kraken Futures: liczba i nominał transakcji typu 'liquidation'
    w oknie [najstarsza, najnowsza] zwróconej transakcji. Zdarzenie = koniec okna."""
    h = resp.get("history") if isinstance(resp, dict) else None
    if h is None:
        raise ValueError("kraken futures history: brak 'history' (zmieniony format)")
    if not h:
        return []
    # czas z nanosekundami („2026-12-22T00:33:08.675227083Z”) — dokładność do sekundy wystarcza
    ts = [int(datetime.strptime(x["time"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp())
          for x in h]
    liq = [x for x in h if x.get("type") == "liquidation"]
    notional = sum((_f(x.get("price")) or 0) * (_f(x.get("size")) or 0) for x in liq)
    t1 = max(ts)
    return [Obs(f"{coin}:liq_count", t1, float(len(liq)),
                {"window_s": t1 - min(ts), "trades": len(h), "liq_notional_usd": notional,
                 "types": sorted({x.get("type") for x in h})}, event_ts=t1)]


def _kraken_liq(get, post, now) -> list[Obs]:
    out = []
    for coin, sym in KRAKEN_FUT_SYMBOLS.items():
        out += parse_kraken_history(json.loads(get(KRAKEN_FUT_HISTORY.format(sym=sym))), coin)
    return out


def _etf(get, post, now) -> list[Obs]:
    out = []
    for etf in ETFS:
        out += parse_yahoo_daily(json.loads(get(YAHOO_CHART.format(sym=etf) + "?interval=1d&range=3mo")), etf)
    return out


def _never(reason: str):
    def run(get, post, now):
        raise SourceUnavailable(reason)
    return run


ADAPTERS: dict[str, Callable] = {
    "hyperliquid_market": _hl_market,
    "hyperliquid_leaders": _hl_leaders,
    "stablecoin_supply": _llama_current,
    "stablecoin_supply_history": _llama_history,
    "sec_form4": _sec("4", FORM4_WATCH),
    "sec_13f": _sec("13F-HR", None),
    "etf_dollar_volume": _etf,
    "etf_creations": _never(REGISTRY["etf_creations"].legal),
    "kraken_liquidations": lambda get, post, now: _kraken_liq(get, post, now),
    "us_politicians": _never(REGISTRY["us_politicians"].legal),
    "onchain_whales": _never(REGISTRY["onchain_whales"].legal),
}


# --------------------------------------------------------------------------------------------- zapis

def store(conn, source: str, obs: list[Obs], fetched_ts: int) -> int:
    n = 0
    for o in obs:
        # na żywo: znane od chwili pobrania; historia uzupełniana wstecz: publikacja + zadeklarowane opóźnienie
        # (np. statystyka dnia D dostępna po jego końcu) — nigdy wcześniej niż publikacja
        # B14: zbieranie wielu odpowiedzi trwa — znacznik serwera może być późniejszy niż początek pobierania
        avail = max(fetched_ts, o.published_ts) if o.lag_s == 0 else o.published_ts + o.lag_s
        pl = json.dumps(o.payload, sort_keys=True, default=str) if o.payload is not None else None
        src = REGISTRY.get(source)
        ev = o.event_ts if o.event_ts is not None else (
            o.published_ts if src is None or src.event == "snapshot" else None)   # dokument: nieznana, nie zgadujemy
        cur = conn.execute("INSERT OR IGNORE INTO source_obs(source,key,published_ts,available_ts,fetched_ts,value,"
                           "payload,payload_sha,event_ts) VALUES(?,?,?,?,?,?,?,?,?)",
                           (source, o.key, int(o.published_ts), int(avail), int(fetched_ts), o.value, pl,
                            hashlib.sha256((pl or "").encode()).hexdigest()[:16] if pl else None,
                            None if ev is None else int(ev)))
        n += cur.rowcount
    return n


def _iso(ts: int) -> str:
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).isoformat(timespec="seconds")


def _status(conn, name: str, status: str, reason: str, new: int, secs: float, now_ts: int) -> None:
    src = REGISTRY[name]
    now = _iso(now_ts)  # ten sam zegar co pobranie (fetched_ts) — inaczej odstęp minimalny liczony jest błędnie
    conn.execute("INSERT INTO source_checks(source,status,reason,checked_at,new_observations,seconds) "
                 "VALUES(?,?,?,?,?,?)", (name, status, reason, now, new, round(secs, 2)))
    row = conn.execute("SELECT last_ok_at FROM source_status WHERE source=?", (name,)).fetchone()
    last_ok = now if status == "ok" else (row[0] if row else None)
    total = conn.execute("SELECT COUNT(*) FROM source_obs WHERE source=?", (name,)).fetchone()[0]
    conn.execute("INSERT OR REPLACE INTO source_status VALUES(?,?,?,?,?,?,?)",
                 (name, src.category, status, reason, now, last_ok, total))


def collect(conn, get: Callable = http_get, post: Callable = http_post_json, now: int | None = None,
            only: list[str] | None = None, force: bool = False) -> dict:
    """Odczyt wszystkich źródeł (z poszanowaniem minimalnego odstępu). Błąd jednego nie zatrzymuje innych."""
    ensure_schema(conn)
    now = int(now or time.time())
    res = {}
    for name, fn in ADAPTERS.items():
        if only and name not in only:
            continue
        src = REGISTRY[name]
        if not force:
            last = conn.execute("SELECT MAX(checked_at) FROM source_checks WHERE source=? AND status='ok'",
                                (name,)).fetchone()[0]
            if last and now - datetime.fromisoformat(last).timestamp() < src.min_interval_s - 60:
                res[name] = {"status": "skipped", "reason": "minimalny odstęp"}
                continue
        t0 = time.time()
        try:
            obs = fn(get, post, now)
            new = store(conn, name, obs, now)
            _status(conn, name, "ok", "", new, time.time() - t0, now)
            res[name] = {"status": "ok", "observations": len(obs), "new": new}
        except SourceUnavailable as e:
            _status(conn, name, "unavailable", str(e), 0, time.time() - t0, now)
            res[name] = {"status": "unavailable", "reason": str(e)}
        except Exception as e:  # noqa: BLE001 — V2-D3: błąd jednego źródła (dowolnego typu) nie zatrzymuje innych
            conn.rollback()
            _status(conn, name, "format_error", f"{type(e).__name__}: {e}"[:300], 0, time.time() - t0, now)
            res[name] = {"status": "format_error", "reason": str(e)[:300]}
        conn.commit()
    return res


# ----------------------------------------------------------------------------------- odczyt przyczynowy

def as_of(conn, source: str, t: int, key_like: str = "%") -> pd.DataFrame:
    """Obserwacje znane w chwili t (available_ts ≤ t)."""
    ensure_schema(conn)
    return pd.read_sql_query("SELECT key, published_ts, available_ts, fetched_ts, value FROM source_obs WHERE "
                             "source=? AND available_ts<=? AND key LIKE ? ORDER BY available_ts", conn,
                             params=[source, int(t), key_like])


def _grid(ts: np.ndarray) -> np.ndarray:
    """Świeca, na której zamknięciu (t + 1 h) informacja jest już znana."""
    return (np.ceil(np.asarray(ts, dtype=float) / 3600.0) * 3600 - 3600).astype(np.int64)


def series(conn, source: str, key: str, index: pd.Index, limit_h: int | None = None) -> pd.Series:
    """Szereg wartości wyrównany do siatki świec według available_ts (nigdy według czasu publikacji)."""
    ensure_schema(conn)
    d = pd.read_sql_query("SELECT available_ts, value FROM source_obs WHERE source=? AND key=? AND value IS NOT "
                          "NULL ORDER BY available_ts, published_ts", conn, params=[source, key])
    if d.empty:
        return pd.Series(np.nan, index=index)
    s = pd.Series(d["value"].to_numpy(float), index=_grid(d["available_ts"].to_numpy()))
    s = s[~s.index.duplicated(keep="last")]
    out = s.reindex(s.index.union(index)).sort_index().ffill(limit=limit_h)
    return out.reindex(index)


def copy_signal(conn, index: pd.Index, symbols: list[str], max_age_h: int = 6) -> pd.DataFrame:
    """Ustawienie liderów Hyperliquid (netto/brutto) per moneta, tylko gdy obserwacja ma ≤ max_age_h."""
    return pd.DataFrame({s: series(conn, "hyperliquid_leaders", f"agg:{s}", index, max_age_h) for s in symbols},
                        index=index)


def stablecoin_flow(conn, index: pd.Index, days: int = 7) -> pd.Series:
    """Zmiana podaży stablecoinów w ostatnich `days` dniach (w %), z historii dziennej i pomiarów na żywo."""
    ensure_schema(conn)
    d = pd.read_sql_query("SELECT available_ts, published_ts, value FROM source_obs WHERE source IN "
                          "('stablecoin_supply_history','stablecoin_supply') AND key='total:supply_usd' "
                          "ORDER BY available_ts", conn)
    if d.empty:
        return pd.Series(np.nan, index=index)
    s = pd.Series(d["value"].to_numpy(float), index=_grid(d["available_ts"].to_numpy()))
    s = s[~s.index.duplicated(keep="last")].sort_index()
    lagged = s.copy()
    lagged.index = lagged.index + days * 86400
    cur = s.reindex(s.index.union(index)).sort_index().ffill(limit=48)
    past = lagged.reindex(lagged.index.union(index)).sort_index().ffill(limit=48)
    return (cur / past - 1).reindex(index)


def status(conn) -> list[dict]:
    ensure_schema(conn)
    rows = {r[0]: dict(zip(("source", "category", "status", "reason", "checked_at", "last_ok_at", "observations"),
                           r)) for r in conn.execute("SELECT * FROM source_status")}
    out = []
    for name, src in REGISTRY.items():
        r = rows.get(name, {"source": name, "category": src.category, "status": "never_checked", "reason": "",
                            "checked_at": None, "last_ok_at": None, "observations": 0})
        out.append({**r, "official": src.official, "legal": src.legal, "url": src.url})
    return out


def timing_report(conn) -> pd.DataFrame:
    """AUDIT V2 pkt 20: dla każdego źródła — ile obserwacji, mediana opóźnienia publikacji względem zdarzenia,
    mediana opóźnienia dostępności względem publikacji, udział obserwacji z nieznaną datą zdarzenia."""
    ensure_schema(conn)
    d = pd.read_sql_query("SELECT source, event_ts, published_ts, available_ts FROM source_obs", conn)
    rows = []
    for src, g in d.groupby("source"):
        known = g["event_ts"].notna()
        rows.append({"source": src, "n": int(len(g)), "event_unknown_share": round(float(1 - known.mean()), 3),
                     "median_publication_lag_h": round(float(((g["published_ts"] - g["event_ts"])[known]).median() / 3600), 2)
                     if known.any() else None,
                     "median_availability_lag_h": round(float((g["available_ts"] - g["published_ts"]).median() / 3600), 2)})
    return pd.DataFrame(rows)
