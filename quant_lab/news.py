"""AI News & Political Impact (rozdz. 30).

Tylko legalnie dostępne, oficjalne kanały (RSS/API instytucji). Dla każdej informacji: źródło pierwotne,
wiarygodność, czas publikacji, czas wykrycia, aktywa objęte wpływem, sentyment, nowość i to, czy rynek
już zareagował. Reakcja rynku mierzona po 1m, 5m, 15m, 1h, 4h, 24h, 7d (na najdokładniejszych dostępnych
świecach). Uczenie: dla każdej kategorii średnia reakcja nadzwyczajna, statystyka t, liczebność oraz zgodność
znaku w dwóch połowach historii — wpływ uznajemy za powtarzalny dopiero, gdy spełnia wszystkie warunki.
Nie pobieramy prywatnych kont ani serwisów wymagających logowania.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import db

FEEDS = {
    "federal_reserve": ("https://www.federalreserve.gov/feeds/press_all.xml", 1.0),
    "sec": ("https://www.sec.gov/news/pressreleases.rss", 1.0),
    "cftc": ("https://www.cftc.gov/RSS/RSSGP/rssgp.xml", 1.0),
    # Treasury nie publikuje już RSS komunikatów (stary adres /feed → 404); oficjalny indeks JSON strony
    # z komunikatami dzielony jest na roczne pliki — {year} podstawiany przy pobieraniu.
    "treasury": ("https://home.treasury.gov/news-data/press-releases/search/{year}.json", 1.0),
    "white_house": ("https://www.whitehouse.gov/news/feed/", 1.0),
    "ecb": ("https://www.ecb.europa.eu/rss/press.html", 1.0),
    # etap 6: wypowiedzi przedstawicieli banku centralnego (przemówienia i zeznania przed Kongresem)
    "fed_speeches": ("https://www.federalreserve.gov/feeds/speeches.xml", 1.0),
    "fed_testimony": ("https://www.federalreserve.gov/feeds/testimony.xml", 1.0),
}

CATEGORIES = {
    "monetary_policy": r"\b(fomc|federal funds|interest rate|rate (cut|hike)|monetary policy|discount rate|balance sheet)\b",
    "crypto_regulation": r"\b(crypto|digital asset|bitcoin|ether|stablecoin|token|blockchain|virtual currenc)",
    "etf": r"\b(etf|exchange[- ]traded)\b",
    "tariffs": r"\b(tariff|import dut|trade agreement|trade deal|section 301)\b",
    "conflict": r"\b(war|military|sanction|missile|invasion|attack|ceasefire)\b",
    "enforcement": r"\b(charge[sd]?|fraud|settle|penalt|lawsuit|enforcement|indict)\b",
    "insolvency": r"\b(bankrupt|insolven|halt(ed|s)? withdrawal|receivership|failure of)\b",
    "banking": r"\b(bank(s|ing)?|capital requirement|stress test|liquidity facility)\b",
    "fiscal": r"\b(treasury|debt|deficit|budget|auction|tax)\b",
    "partnership": r"\b(partnership|collaborat|joint venture)\b",
}
ASSETS = {
    "monetary_policy": ["BTC", "ETH", "SPX", "NDX", "DXY", "TLT", "GOLD"],
    "crypto_regulation": ["BTC", "ETH", "SOL", "XRP"],
    "etf": ["BTC", "ETH"],
    "tariffs": ["SPX", "NDX", "DXY", "OIL", "BTC"],
    "conflict": ["OIL", "GOLD", "VIX", "SPX", "BTC"],
    "enforcement": ["BTC", "ETH"],
    "insolvency": ["BTC", "ETH", "SPX"],
    "banking": ["SPX", "BTC", "TLT"],
    "fiscal": ["TLT", "DXY", "SPX"],
    "partnership": [],
}
POS = {"approve", "approved", "approval", "growth", "strong", "gain", "improve", "support", "agreement", "ease",
       "easing", "cut", "relief", "stable", "resolve", "resolved", "ceasefire", "expand", "framework", "clarity"}
NEG = {"charge", "charges", "charged", "fraud", "ban", "lawsuit", "penalty", "deny", "denied", "reject", "rejected",
       "hike", "tighten", "tightening", "risk", "crisis", "default", "bankruptcy", "insolvency", "sanction",
       "sanctions", "attack", "war", "tariff", "tariffs", "investigation", "halt", "failure", "decline", "weak",
       "loss", "inflation", "violation", "violations", "illegal", "unregistered"}
HORIZONS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "24h": 86400, "7d": 604800}


def parse_json_index(raw: bytes, source: str, base: str = "https://home.treasury.gov") -> list[dict]:
    """Indeks komunikatów w JSON (format strony Treasury): items[].title/datetime/url."""
    data = json.loads(raw)
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError(f"{source}: nieznany format indeksu JSON")
    items = []
    for it in data["items"]:
        title, when = (it.get("title") or "").strip(), it.get("datetime") or it.get("date")
        if not title or not when:
            continue
        dt = datetime.fromisoformat(str(when).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        url = it.get("url") or ""
        items.append({"source": source, "title": title, "url": base + url if url.startswith("/") else url,
                      "published_at": dt.astimezone(timezone.utc)})
    return items


def parse_feed(raw: bytes, source: str) -> list[dict]:
    if raw.lstrip()[:1] == b"{":
        return parse_json_index(raw, source)
    root = ET.fromstring(raw)
    items = []
    for it in root.iter():
        tag = it.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        get = lambda name: next((c for c in it if c.tag.split("}")[-1] == name), None)  # noqa: E731
        title = (get("title").text or "").strip() if get("title") is not None else ""
        link_el = get("link")
        link = (link_el.text or link_el.attrib.get("href", "")).strip() if link_el is not None else ""
        # uwaga: element bez dzieci ma wartość logiczną False — porównanie z None, nie `or`
        date_el = next((e for e in map(get, ("pubDate", "published", "updated", "date")) if e is not None), None)
        if not title or date_el is None or not date_el.text:
            continue
        txt = date_el.text.strip()
        try:
            dt = parsedate_to_datetime(txt)
        except (TypeError, ValueError):
            dt = datetime.fromisoformat(txt.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        items.append({"source": source, "title": title, "url": link, "published_at": dt.astimezone(timezone.utc)})
    if not items and root.tag.split("}")[-1] not in ("rss", "feed", "RDF"):
        raise ValueError(f"{source}: nieznany format kanału")
    return items


def tokens(s: str) -> set[str]:
    return set(re.findall(r"[a-z]{3,}", s.lower()))


def classify(title: str) -> tuple[str, list[str]]:
    t = title.lower()
    for cat, rx in CATEGORIES.items():
        if re.search(rx, t):
            return cat, ASSETS[cat]
    return "other", []


def sentiment(title: str) -> float:
    w = re.findall(r"[a-z]+", title.lower())
    stem = lambda x: {x, x[:-1] if x.endswith("s") else x, x[:-2] if x.endswith("es") else x}  # noqa: E731
    p = sum(bool(stem(x) & POS) for x in w)
    n = sum(bool(stem(x) & NEG) for x in w)
    return 0.0 if p + n == 0 else (p - n) / (p + n)


def novelty(title: str, previous: list[str]) -> float:
    a = tokens(title)
    if not a or not previous:
        return 1.0
    sims = [len(a & tokens(p)) / max(1, len(a | tokens(p))) for p in previous]
    return round(1 - max(sims), 3)


def ingest(conn, items: list[dict], credibility: float, detected_at: datetime | None = None,
           price_lookup=None) -> int:
    """Zapisuje nowe informacje. `price_lookup(symbol, t0, t1)` → zwrot między publikacją a wykryciem
    (do oceny, czy rynek już zareagował)."""
    detected_at = detected_at or datetime.now(timezone.utc)
    n = 0
    for it in items:
        nid = "n-" + hashlib.sha256((it["source"] + it["url"] + it["title"]).encode()).hexdigest()[:16]
        if conn.execute("SELECT 1 FROM news WHERE news_id=?", (nid,)).fetchone():
            continue
        cat, assets = classify(it["title"])
        week_ago = (it["published_at"].timestamp() - 7 * 86400)
        prev = [r[0] for r in conn.execute(
            "SELECT title FROM news WHERE published_at>=? AND published_at<?",
            (datetime.fromtimestamp(week_ago, timezone.utc).isoformat(), it["published_at"].isoformat()))]
        priced = None
        if price_lookup and assets:
            moves = [price_lookup(a, it["published_at"].timestamp(), detected_at.timestamp()) for a in assets]
            moves = [abs(m) for m in moves if m is not None and math.isfinite(m)]
            priced = max(moves) if moves else None
        conn.execute("INSERT INTO news VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                     (nid, it["source"], it["url"], it["title"], it["published_at"].isoformat(),
                      detected_at.isoformat(), credibility, cat, json.dumps(assets), sentiment(it["title"]),
                      novelty(it["title"], prev), priced))
        n += 1
    conn.commit()
    return n


def fetch_all(conn, get_bytes, price_lookup=None) -> dict:
    """Pobiera wszystkie kanały; awaria kanału jest jawna w wyniku i w tabeli health."""
    out = {}
    year = datetime.now(timezone.utc).year
    for src, (url, cred) in FEEDS.items():
        try:
            items = parse_feed(get_bytes(url.format(year=year)), src)
            out[src] = {"items": len(items), "new": ingest(conn, items, cred, price_lookup=price_lookup)}
            db.health(conn, f"news:{src}", "ok", out[src])
        except Exception as e:  # noqa: BLE001
            out[src] = {"error": f"{type(e).__name__}: {e}"[:300]}
            db.health(conn, f"news:{src}", "error", out[src])
    return out


def measure_impact(conn, price_at) -> int:
    """Reakcja rynku w horyzontach. `price_at(symbol, ts)` → cena z najdokładniejszych dostępnych świec
    (None, jeśli brak). Wyniki zapisywane raz (dziennik), bez nadpisywania."""
    now = datetime.now(timezone.utc).timestamp()
    n = 0
    for r in conn.execute("SELECT news_id, published_at, assets FROM news").fetchall():
        t0 = datetime.fromisoformat(r["published_at"]).timestamp()
        for sym in json.loads(r["assets"]):
            p0 = price_at(sym, t0)
            if p0 is None:
                continue
            for h, sec in HORIZONS.items():
                if t0 + sec > now:
                    continue
                if conn.execute("SELECT 1 FROM news_impact WHERE news_id=? AND symbol=? AND horizon=?",
                                (r["news_id"], sym, h)).fetchone():
                    continue
                p1 = price_at(sym, t0 + sec)
                if p1 is None:
                    continue
                ret = p1 / p0 - 1
                # Oczekiwana reakcja bez informacji ≈ 0 dla horyzontów ≤ 7 dni (dryf pomijalny wobec zmienności),
                # więc reakcja nadzwyczajna = zwrot w horyzoncie. Uczenie porównuje ją z sentymentem.
                abn = ret
                conn.execute("INSERT INTO news_impact VALUES(?,?,?,?,?)", (r["news_id"], sym, h, ret, abn))
                n += 1
    conn.commit()
    return n


def learn(conn, min_n: int = 20) -> pd.DataFrame:
    """Które rodzaje wiadomości miały rzeczywisty i powtarzalny wpływ? Powtarzalny = |t| > 2, n ≥ min_n
    i ten sam znak średniej reakcji (wynik × sentyment) w obu połowach historii."""
    q = """SELECT n.category, n.source, n.sentiment, n.published_at, i.symbol, i.horizon, i.abnormal
           FROM news_impact i JOIN news n USING(news_id)"""
    df = pd.read_sql_query(q, conn)
    if df.empty:
        return pd.DataFrame(columns=["category", "horizon", "n", "mean_signed", "t", "repeatable"])
    df["signed"] = df["abnormal"] * np.sign(df["sentiment"]).replace(0, 1)
    rows = []
    for (cat, h), g in df.sort_values("published_at").groupby(["category", "horizon"]):
        n = len(g)
        m, s = g["signed"].mean(), g["signed"].std(ddof=1)
        t = m / (s / math.sqrt(n)) if n > 1 and s > 0 else 0.0
        half = n // 2
        m1, m2 = g["signed"].iloc[:half].mean(), g["signed"].iloc[half:].mean()
        rows.append({"category": cat, "horizon": h, "n": n, "mean_signed": m, "mean_abs": g["abnormal"].abs().mean(),
                     "t": t, "half1": m1, "half2": m2,
                     "repeatable": bool(n >= min_n and abs(t) > 2 and np.sign(m1) == np.sign(m2) != 0)})
    return pd.DataFrame(rows)


def sentiment_panel(conn, index: pd.Index, symbols: list[str], half_life_h: float = 12.0) -> pd.DataFrame:
    """Sentyment wiadomości dla symbolu w czasie (wygaszany wykładniczo). Uwzględnia wyłącznie informacje
    wykryte przed daną świecą (czas wykrycia, nie publikacji — bez zaglądania w przyszłość)."""
    out = pd.DataFrame(0.0, index=index, columns=symbols)
    rows = conn.execute("SELECT detected_at, published_at, assets, sentiment, credibility, novelty FROM news").fetchall()
    if not rows or len(index) == 0:
        return out
    ts = np.asarray(index, dtype=float)
    lam = math.log(2) / (half_life_h * 3600)
    for r in rows:
        t_known = max(datetime.fromisoformat(r["detected_at"]).timestamp(),
                      datetime.fromisoformat(r["published_at"]).timestamp())
        w = float(r["sentiment"] or 0) * float(r["credibility"] or 0) * float(r["novelty"] if r["novelty"] is not None
                                                                                else 1)
        if w == 0:
            continue
        for s in json.loads(r["assets"]):
            if s in out:
                dt = ts - t_known
                out[s] += np.where(dt >= 0, w * np.exp(-lam * np.clip(dt, 0, None)), 0.0)
    return out.clip(-1, 1)
