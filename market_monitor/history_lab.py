"""Historical research only. Reconstructed timestamps never become live observations."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import re
import sqlite3
from urllib.error import HTTPError
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

import pandas as pd

FED = "https://www.federalreserve.gov"
FR = "https://www.federalregister.gov/api/v1/documents.json"
VIX = "https://cdn-api.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
START = 2015
HOLDOUT = "2024-01-01"
HORIZON = 5
VIX_THRESHOLD = .10
PER_PAGE = 100
MAX_BYTES = 3_000_000


def download(url):
    expected = urlsplit(url)
    with urlopen(Request(url, headers={"User-Agent": "PaperMarketMonitor/1.0"}), timeout=20) as res:
        actual = urlsplit(res.url)
        if actual.scheme != "https" or actual.netloc != expected.netloc:
            raise ValueError("Zmiana domeny źródła")
        raw = res.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Odpowiedź przekracza limit")
    return raw


class FedLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        path = dict(attrs).get("href", "")
        m = re.fullmatch(r"/newsevents/pressreleases/monetary(\d{4})(\d{2})(\d{2})[a-z]\.htm", path)
        if m:
            self.links.add(("-".join(m.groups()), urljoin(FED, path)))


def fed_rows(raw, year):
    p = FedLinks()
    p.feed(raw.decode("utf-8-sig"))
    rows = [dict(id=url, source="fomc_press", published=d, url=url) for d, url in sorted(p.links)
            if d.startswith(f"{year}-")]
    if not rows:
        raise ValueError(f"Rocznik FOMC {year} bez wpisów")
    return rows


def fr_page(raw):
    j = json.loads(raw)
    if j.get("errors") or type(j.get("results")) is not list or type(j.get("count")) is not int:
        raise ValueError("Nieprawidłowa odpowiedź Federal Register")
    out = []
    for row in j["results"]:
        url = row["html_url"]
        d = date.fromisoformat(row["publication_date"]).isoformat()
        if urlsplit(url).netloc != "www.federalregister.gov" or urlsplit(url).scheme != "https":
            raise ValueError("Niezaufany odnośnik Federal Register")
        out.append(dict(id="fr:" + row["document_number"], source="presidential_document", published=d, url=url))
    return out, j["count"]


def vix_series(raw):
    table = pd.read_csv(io.BytesIO(raw))
    days = pd.to_datetime(table["DATE"], format="%m/%d/%Y")
    values = pd.to_numeric(table["CLOSE"], errors="raise")
    if days.duplicated().any() or not values.map(lambda x: math.isfinite(x) and x > 0).all():
        raise ValueError("Uszkodzona lub zduplikowana seria VIX")
    return pd.Series(values.to_numpy(), index=pd.DatetimeIndex(days), name="vix").sort_index()


def take_events(records, quotes, calendar):
    """Date-only event becomes usable on the next exchange session, never same day."""
    import numpy as np

    by_day = {}
    for r in records:
        key = pd.Timestamp(r["published"])
        by_day.setdefault(key, set()).add(r["source"])
    v = quotes.reindex(calendar)
    rows = []
    for published, sources in sorted(by_day.items()):
        i = calendar.searchsorted(published, side="right")
        if i < 21 or i + HORIZON >= len(calendar):
            continue
        hist = v.iloc[i-21:i]
        follow = v.iloc[i:i + HORIZON + 1]
        if hist.isna().any() or follow.isna().any():
            continue
        # Multiple publication days can map to same trade session: keep one row below.
        rows.append(dict(entry=calendar[i], outcome_day=calendar[i + HORIZON],
            fed=int("fomc_press" in sources), presidential=int("presidential_document" in sources),
            vix_band=min(8, int(hist.iloc[-1] // 5)), change_5=float(hist.iloc[-1] / hist.iloc[-6] - 1),
            stdev_20=float(np.log(hist).diff().iloc[1:].std()),
            target=int(follow.iloc[-1] / follow.iloc[0] - 1 >= VIX_THRESHOLD)))
    if not rows:
        return pd.DataFrame()
    frame = pd.DataFrame(rows)
    # Keep one training row per decision session and preserve flags from each release.
    return frame.groupby(["entry", "outcome_day"], as_index=False).max()


def train_and_test(rows, split=HOLDOUT):
    """Frozen chronological holdout; labels finishing on/after split never train."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import brier_score_loss, roc_auc_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    if rows.empty:
        return {"status": "brak przykładowych sesji"}
    split = pd.Timestamp(split)
    tr = rows[rows["outcome_day"] < split]
    candidates = rows[rows["entry"] >= split].sort_values("entry")
    idx = []
    last = pd.Timestamp("1900-01-01")
    for k, r in candidates.iterrows():
        if r["entry"] > last:
            idx.append(k)
            last = r["outcome_day"]
    te = candidates.loc[idx]
    report = {"train": len(tr), "test_nonoverlap": len(te), "split": str(split.date()),
              "status": "za mało danych; żadnej oceny"}
    if len(tr) < 75 or len(te) < 20 or tr["target"].nunique() < 2 or te["target"].nunique() < 2:
        return report
    base = float(tr["target"].mean())
    core = ["vix_band", "change_5", "stdev_20"]
    with_events = core + ["fed", "presidential"]
    def bench(cols):
        fit = make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=1000))
        fit.fit(tr[cols], tr["target"])
        p = fit.predict_proba(te[cols])[:, 1]
        return {"brier": float(brier_score_loss(te["target"], p)),
                "auc": float(roc_auc_score(te["target"], p))}
    a, b = bench(core), bench(with_events)
    report.update(status="wyłącznie badanie historyczne",
                  baseline_brier=float(brier_score_loss(te["target"], [base] * len(te))),
                  vix_only=a, vix_and_events=b, test_event_rate=float(te["target"].mean()),
                  first_test_session=str(te["entry"].min().date()),
                  last_test_outcome=str(te["outcome_day"].max().date()),
                  outcome="VIX close up at least 10% from entry close over five sessions; not an equity return")
    return report



CONTINUOUS_FEATURES = ["vix_band", "change_5", "stdev_20"]


def continuous_train(rows, previous, through):
    """Only mature labels; immutable snapshot; no live promotion or recommendations."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    through = pd.Timestamp(through)
    if previous and previous["trained_through"] > str(through.date()):
        raise ValueError("Odtworzenie cofnęłoby datę treningu")
    if rows.empty:
        return previous, "za mało danych"
    tr = rows.loc[rows["outcome_day"] <= through].sort_values(["outcome_day", "entry"])
    if len(tr) < 75 or tr["target"].nunique() < 2:
        return previous, "za mało rozliczonych wyników"
    if tr["entry"].duplicated().any():
        raise ValueError("Zduplikowana sesja treningowa")
    labels = {str(r.entry.date()): str(r.outcome_day.date()) for r in tr.itertuples()}
    old = previous["mature_sessions"] if previous else {}
    if old and not old.keys() <= labels.keys():
        raise ValueError("Brak części wcześniej rozliczonych przykładów")
    if previous and old != {k: labels[k] for k in old}:
        raise ValueError("Zmieniła się data rozliczenia zapisanej sesji")
    features = tr[CONTINUOUS_FEATURES]
    digest = hashlib.sha256(tr[["entry", "outcome_day", *CONTINUOUS_FEATURES, "target"]]
                            .to_csv(index=False, float_format="%.12g").encode()).hexdigest()
    if previous and not labels.keys() - old.keys():
        return previous, ("bez nowych danych; wykryto rewizję" if previous["input_sha256"] != digest
                          else "bez nowych rozliczonych danych")
    scale = StandardScaler().fit(features)
    model = LogisticRegression(C=1, max_iter=1000).fit(scale.transform(features), tr["target"])
    return {"version": 1, "only_paper": True, "trained_through": str(through.date()),
            "mature_sessions": labels, "input_sha256": digest, "features": CONTINUOUS_FEATURES,
            "dataset_rows": len(tr), "new_rows": len(labels.keys() - old.keys()),
            "mean": scale.mean_.tolist(), "scale": scale.scale_.tolist(),
            "weights": model.coef_[0].tolist(), "intercept": float(model.intercept_[0])}, "wytrenowano nową wersję"


def research_risk(model, quotes, calendar, end):
    """Paper risk probability only; false freshness must not create a result."""
    import numpy as np

    if not model:
        return None
    tail = quotes.reindex(calendar[calendar <= end][-21:])
    if len(tail) != 21 or tail.index[-1] != end or tail.isna().any():
        return None
    feats = [min(8, int(tail.iloc[-1] // 5)), float(tail.iloc[-1] / tail.iloc[-6] - 1),
             float(np.log(tail).diff().iloc[1:].std())]
    logit = model["intercept"] + sum(
        w * (x - m) / s for w, x, m, s in zip(model["weights"], feats, model["mean"], model["scale"], strict=True))
    return {"asof": str(end.date()), "probability": 1 / (1 + math.exp(-max(-700, min(700, logit)))),
            "target": "wzrost VIX o min. 10% w 5 sesji; prognoza badawcza",
            "only_paper": True, "strategy_change": False}


def atom_json(path, out):
    from .shadow_learning import _atomic
    _atomic(path, out)


def fed_url(year):
    return f"{FED}/newsevents/pressreleases/{year}-press-fomc.htm"


def fr_url(page, since, until):
    return FR + "?" + urlencode({"page": page, "per_page": PER_PAGE, "order": "oldest",
        "conditions[type][]": "PRESDOCU", "conditions[publication_date][gte]": since,
        "conditions[publication_date][lte]": until})


def collect(start, end, get=download):
    lo, hi = start.isoformat(), end.isoformat()
    meta, records = [], {}
    def load(url, decoder):
        raw = get(url)
        obj = decoder(raw)
        meta.append({"url": url, "sha256": hashlib.sha256(raw).hexdigest()})
        return obj
    def fed_year(y):
        endpoints = [fed_url(y), f"{FED}/monetarypolicy/fomchistorical{y}.htm",
                     f"{FED}/monetarypolicy/fomccalendars.htm"]
        reasons = []
        for u in endpoints:
            try:
                return load(u, lambda b: fed_rows(b, y))
            except (HTTPError, ValueError) as e:
                reasons.append(f"{urlsplit(u).path}: {e}")
        raise ValueError(f"Brak rocznika FOMC {y}: {'; '.join(reasons)}")
    with ThreadPoolExecutor(max_workers=4) as pool:
        for batch in pool.map(fed_year,
                              range(start.year, end.year + 1)):
            for r in batch:
                if lo <= r["published"] <= hi:
                    records[r["id"]] = r
        def register_year(y):
            start_y, end_y = max(start, date(y,1,1)), min(end, date(y,12,31))
            lo_y, hi_y = start_y.isoformat(), end_y.isoformat()
            rows, count = load(fr_url(1, lo_y, hi_y), fr_page)
            if count < 0 or count > 2_000:
                raise ValueError(f"Nieoczekiwany rozmiar Federal Register {y}")
            collected = list(rows)
            for p in range(2, math.ceil(count / PER_PAGE) + 1):
                items, count_again = load(fr_url(p, lo_y, hi_y), fr_page)
                if count != count_again:
                    raise ValueError(f"Federal Register zmienił się podczas paginacji: {y}")
                collected.extend(items)
            if len({r["id"] for r in collected}) != count or any(
                not lo_y <= r["published"] <= hi_y for r in collected
            ):
                raise ValueError(f"Niepełna lub niespójna historia Federal Register: {y}")
            return collected
        for collected in pool.map(register_year, range(start.year, end.year + 1)):
            records.update({r["id"]: r for r in collected})
    prices = load(VIX, vix_series)
    return sorted(records.values(), key=lambda e: (e["published"], e["id"])), prices, sorted(meta, key=lambda m: m["url"])


def store_database(dest, records, provenance, rows):
    temp = dest.with_suffix(".tmp")
    temp.unlink(missing_ok=True)
    with sqlite3.connect(temp) as conn:
        conn.executescript("""
        CREATE TABLE events(id TEXT PRIMARY KEY, source TEXT NOT NULL, published TEXT NOT NULL, url TEXT NOT NULL);
        CREATE TABLE source_payloads(url TEXT PRIMARY KEY, sha256 TEXT NOT NULL);
        CREATE INDEX events_date ON events(published);
        """)
        conn.executemany("INSERT INTO events VALUES(:id,:source,:published,:url)", records)
        conn.executemany("INSERT INTO source_payloads VALUES(:url,:sha256)", provenance)
        # Publisher quotes stay transient. Keep normalized event metadata and derived research features.
        columns = ["entry","outcome_day","fed","presidential","vix_band","change_5","stdev_20","target"]
        rows.reindex(columns=columns).to_sql("research_rows", conn, index=False)
    temp.replace(dest)


def main(argv=None):
    from . import sessions

    p = argparse.ArgumentParser(description="Oficjalne archiwa i uczciwy sprawdzian historyczny. Tylko papier.")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--fit-db", type=Path, help="powtórz dokładnie sprawdzian z zapisanych cech, bez sieci")
    p.add_argument("--start", type=date.fromisoformat, default=date(START, 1, 1))
    p.add_argument("--end", type=date.fromisoformat)
    p.add_argument("--continuous", action="store_true", help="trening tylko gdy pojawiły się nowe rozliczone sesje")
    p.add_argument("--previous-model", type=Path)
    a = p.parse_args(argv)
    if a.fit_db:
        from contextlib import closing
        with closing(sqlite3.connect(a.fit_db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
            rows = pd.read_sql_query("SELECT * FROM research_rows", conn, parse_dates=["entry","outcome_day"])
        out = {"only_paper": True, "training_rows_total": len(rows), **train_and_test(rows)}
        atom_json(a.out / "retraining-report.json", out)
        print(json.dumps(out, ensure_ascii=False))
        return
    asof = pd.Timestamp.now(tz="UTC")
    closed = sessions.last_closed(asof).date()
    end = a.end or (closed if a.continuous else asof.date() - timedelta(days=1))
    if not date(START,1,1) <= a.start <= end <= (closed if a.continuous else asof.date() - timedelta(days=1)):
        p.error("Zakres od 2015 r., tylko zakończone dni")
    cal = sessions.nyse() if a.start.year >= sessions.nyse().first_session.year else None
    if cal is None or pd.Timestamp(a.start) < cal.first_session:
        import exchange_calendars as xc
        cal = xc.get_calendar("XNYS", start=date(a.start.year-1,1,1), end=end + timedelta(days=45))
    if a.continuous:
        old_report = a.out / "research-report.json"
        if old_report.exists():
            saved = json.loads(old_report.read_text())
            if saved.get("period") == [str(a.start), str(end)] and saved.get("continuous"):
                print(json.dumps({"only_paper": True, "session": str(end),
                                  "status": "brak nowej zamkniętej sesji; zachowano poprzedni model"}))
                return
        raw = download(VIX)
        live = vix_series(raw).loc[:str(end)]
        if live.empty or live.index[-1] != pd.Timestamp(end):
            # Cboe publikuje VIX z opóźnieniem po sesji: to nie błąd, tylko „jeszcze nie”.
            # Kończymy bez treningu i bez zmian w zapisanym modelu; następny przebieg spróbuje ponownie.
            print(json.dumps({"only_paper": True, "session": str(end),
                              "status": f"VIX dla sesji {end} jeszcze niedostępny; bez treningu"},
                             ensure_ascii=False))
            return
        records, vix, provenance = collect(a.start, end, lambda u: raw if u == VIX else download(u))
    else:
        records, vix, provenance = collect(a.start, end)
    vix = vix.loc[:str(end)]
    limit = pd.Timestamp(end) if a.continuous else pd.Timestamp(end) - pd.Timedelta(days=7)
    if vix.empty or vix.index[-1] < limit:
        raise ValueError("Brak świeżej serii historycznej VIX")
    days = cal.sessions_in_range(max(cal.first_session, pd.Timestamp(a.start) - pd.Timedelta(days=50)), end)
    rows = take_events(records, vix, days)
    a.out.mkdir(parents=True, exist_ok=True)
    store_database(a.out / "research.sqlite", records, provenance, rows)
    report = {"only_paper": True, "period": [str(a.start), str(end)],
              "archive_events": pd.Series([r["source"] for r in records]).value_counts().to_dict(),
              "vix_data_through": str(vix.index[-1].date()), "training_rows_total": len(rows),
              **train_and_test(rows)}
    if a.continuous:
        previous = json.loads(a.previous_model.read_text()) if a.previous_model else None
        if previous and (previous.get("version") != 1 or previous.get("only_paper") is not True
                         or previous.get("features") != CONTINUOUS_FEATURES):
            raise ValueError("Niezgodny zapis poprzedniego modelu")
        model, reason = continuous_train(rows, previous, days[-1])
        if model:
            atom_json(a.out / "paper-risk-model.json", model)
        report.update(continuous={"status": reason, "model_rows": model["dataset_rows"] if model else 0,
                                  "risk": research_risk(model, vix, days, days[-1])})
    atom_json(a.out / "research-report.json", report)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
