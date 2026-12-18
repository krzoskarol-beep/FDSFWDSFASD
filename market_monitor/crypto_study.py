"""Test kopiowania pozycji LONG i SHORT bez dostępu do rachunku."""
import argparse
from collections import Counter
import hashlib
import gzip
import json
import re
import sys
import time

from . import crypto_data as data
from .crypto_copy import HOME, ERRORS, clock, stopped
from .crypto_data import BAR, COINS, DAY, address, number, price
from .crypto_perps import RESEARCH_MODES, benchmark, compare, evaluate, rank, rates
from .crypto_replay import signals


def sample(rows):
    users = set()
    for row in rows:
        try:
            v = number(dict(row["windowPerformances"])["month"]["vlm"])
            if v >= 50000 and 20 <= v/max(1000, number(row["accountValue"])) <= 100:
                users.add(address(row["ethAddress"]))
        except (ValueError, KeyError, TypeError, OverflowError):
            continue
    return sorted(users, key=lambda u: hashlib.sha256(u.encode()).digest())


def write(path, text):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf8")
    tmp.replace(path)


def save(path, value):
    write(path, json.dumps(value, ensure_ascii=False, allow_nan=False))


def guard():
    if stopped():
        raise ValueError("Aktywna blokada STOP")


class Cache:
    def __init__(self, folder, offline):
        self.folder = folder
        self.offline = offline
        self.ready = 0
        folder.mkdir(parents=True, exist_ok=True)

    def read(self, key, fetch):
        path = self.folder / (key + ".json")
        if path.exists():
            return json.loads(path.read_text(encoding="utf8"))
        if self.offline:
            raise ValueError("Brak danych " + key)
        time.sleep(max(0, self.ready - time.monotonic()))
        guard()
        started = time.monotonic()
        value = fetch()
        items = len(value) if isinstance(value, list) else 0
        self.ready = started + (22 + items//20)*0.06
        save(path, value)
        return value


def canonical_rows(rows):
    return json.dumps(rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf8")


def discover(limit, archive=None):
    rows = data._read(data.BOARD)["leaderboardRows"]
    observed = clock()
    pool = sample(rows)
    if len(pool) < 10:
        raise ValueError("Za mało adresów")
    result = dict(total=len(rows), pool=len(pool), users=pool[:limit],
                  end=observed//BAR*BAR, leaderboard_observed_at=observed)
    if archive is not None:
        raw = canonical_rows(rows)
        tmp = archive.with_suffix(".tmp")
        with gzip.open(tmp, "wb") as out:
            out.write(raw)
        tmp.replace(archive)
        result.update(leaderboard_sha256=hashlib.sha256(raw).hexdigest(),
                      leaderboard_source=data.BOARD)
    return result


def verify_leaderboard(folder, meta):
    """A new manifest binds its exact raw candidate universe; old ones remain flagged."""
    digest = meta.get("leaderboard_sha256")
    if digest is None:
        return False
    archive = folder / "leaderboard.json.gz"
    try:
        with gzip.open(archive, "rb") as stream:
            raw = stream.read()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Zmiana skrótu")
        rows = json.loads(raw)
        pool = sample(rows)
        if len(rows) != meta["total"] or len(pool) != meta["pool"] or pool[:len(meta["users"])] != meta["users"]:
            raise ValueError("Zmiana składu grupy")
        if meta["leaderboard_source"] != data.BOARD or meta["leaderboard_observed_at"] < meta["end"]:
            raise ValueError("Niespójne źródło lub czas")
    except (OSError, EOFError, KeyError, ValueError, TypeError) as exc:
        raise ValueError("Nie można zweryfikować zamrożonego rankingu") from exc
    return True


def market(cache, start, end):
    bars, funding = {}, {}
    for c in COINS:
        rows = cache.read(c, lambda: data.info("candleSnapshot", coin=c, start=start, end=end))
        series = {}
        for r in rows:
            t = r["t"]
            if t >= end:
                continue
            if t in series or r["s"] != c or r["i"] != "15m" or r["T"] != t + BAR - 1:
                raise ValueError("Niespójne ceny")
            series[t] = (price(r["o"]), price(r["c"]))
        if set(series) != set(range(start, end, BAR)):
            raise ValueError("Niepełne notowania " + c)
        bars[c] = series
        rows = []
        for i in (30, 15):
            rows.extend(cache.read(c+str(i), lambda: data.info(
                "fundingHistory", coin=c, start=end-i*DAY, end=end-(i-15)*DAY)))
        funding[c] = rates(rows, c, start, end)
    return bars, funding


def fills(cache, key, user, start, end):
    rows = cache.read(key, lambda: data.info("userFillsByTime", user=user, start=start,
                                             end=end, aggregate=not key.startswith("raw-")))
    if not isinstance(rows, list) or any(not start <= r["time"] < end for r in rows):
        raise ValueError("Nieprawidłowy zakres wykonań")
    return rows


def select(cache, users, bars, funding, start, split):
    counts, results = Counter(), []
    for i, user in enumerate(users, 1):
        if i % 10 == 0:
            print(f"Badanie {i}/{len(users)}", flush=True)
        user = address(user)
        rows = fills(cache, user, user, start, split)
        if len(rows) >= 2000:
            counts["limit"] += 1
            continue
        try:
            r = evaluate(user, rows, bars, funding, start, split)
        except (ValueError, TypeError, KeyError, OverflowError):
            counts["gap"] += 1
            continue
        if r:
            results.append(r)
        else:
            counts["empty"] += 1
    counts["active"] = len(results)
    counts["qualified"] = sum(r["eligible"] for r in results)
    return rank(results), dict(counts)


def holdout(cache, user, start, end, prefix=""):
    rows = fills(cache, prefix+"agtest-"+user, user, start, end)
    if len(rows) < 2000:
        return rows
    # Granica przedziałów jest wyłączna. Nie dziel wykonań o tym samym czasie.
    def part(a, b):
        p = fills(cache, prefix+f"part-{user}-{a}-{b}", user, a, b)
        if len(p) < 2000:
            return p
        if b - a <= BAR:
            raise ValueError("Przekroczony limit historii")
        mid = (a+b)//2
        return part(a, mid) + part(mid, b)
    mid = (start+end)//2
    combined = part(start, mid) + part(mid, end)
    if not 2000 <= len(combined) < 10000:
        raise ValueError("Niepełna historia testowa")
    return combined


def validated(cache, user, start, end):
    rows = holdout(cache, user, start, end)
    try:
        signals(rows, start, end, signed=True, paged=True)
    except ValueError:
        # Grupowanie częściowych wykonań może zakłócić kolejność. Ten sam adres i okres.
        rows = holdout(cache, user, start, end, "raw-")
        signals(rows, start, end, signed=True, paged=True)
    return rows


def study(folder, limit=300, offline=False):
    cache = Cache(folder, offline)
    meta = cache.read("manifest", lambda: discover(limit, folder / "leaderboard.json.gz"))
    verified_snapshot = verify_leaderboard(folder, meta)
    end = meta["end"]
    start, split = end-30*DAY, end-10*DAY
    users = list(map(address, meta["users"]))
    if len(set(users)) != len(users):
        raise ValueError("Powtórzony adres")
    bars, funding = market(cache, start, end)
    ranking, counts = select(cache, users, bars, funding, start, split)
    leaders = [r["user"] for r in ranking if r["eligible"]][:10]
    if cache.read("selection", lambda: leaders) != leaders:
        raise ValueError("Zmiana składu grupy. Użyj nowej nazwy badania.")
    report = dict(total=meta["total"], pool=meta["pool"], sample=len(users), start=start, split=split,
                  end=end, counts=counts, ranking=ranking, leaders=leaders, results=[], stress=[],
                  live_ready=False, schema_version=2, benchmarks=[],
                  selection_evidence=dict(leaderboard_observed_at=meta.get("leaderboard_observed_at"),
                                          point_in_time=False, retrospective=True,
                                          raw_snapshot_verified=verified_snapshot,
                                          leaderboard_sha256=meta.get("leaderboard_sha256"),
                                          holdout_days=10))
    if leaders:
        raw = {u: validated(cache, u, split, end) for u in leaders}
        base = compare(raw, bars, funding, split, end, modes=RESEARCH_MODES)
        harder = compare(raw, bars, funding, split, end, delay=BAR+60_000, slip=0.001,
                         modes=RESEARCH_MODES)
        report["results"] = [dict(b.summary(), trades=b.trades, curve=b.curve) for b in base]
        report["stress"] = [b.summary() for b in harder]
        report["benchmarks"] = [dict(mode="Gotówka USD", pnl=0., roi=0., equity=10_000.,
                                     dd=0., fees=0., slip=0., funding=0.),
                                benchmark(bars, funding, split, end)]
    from .crypto_panel import render
    # Zachowaj raport v1, jeżeli aktualizacja odbywa się na starej pamięci.
    previous = folder / "results.json"
    if previous.exists() and json.loads(previous.read_text(encoding="utf8")).get("schema_version", 1) == 1:
        for filename in ("results.json", "panel.html"):
            source = folder / filename
            archived = folder / ("v1-" + filename)
            if source.exists() and not archived.exists():
                write(archived, source.read_text(encoding="utf8"))
    save(folder / "results.json", report)
    write(folder / "panel.html", render(report))
    print(f"PAPER | {len(leaders)} adresów | {folder / 'panel.html'}", flush=True)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", default="perps-v1")
    parser.add_argument("--limit", type=int, default=300)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--offline", action="store_true")
    group.add_argument("--stream", action="store_true")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", args.study) or not 10 <= args.limit <= 1000:
        parser.error("Nieprawidłowa nazwa lub limit")
    folder = HOME / "perps" / args.study
    try:
        if not args.offline:
            guard()
        # A persisted forward cohort needs no historical replay to resume.
        # The stream verifies the frozen cohort again against its checkpoint.
        if args.stream and (folder / "session-state.sqlite").exists():
            selected = folder / "selection.json"
            if not selected.exists():
                raise ValueError("Brak zamrożonego składu sesji")
            report = {"leaders": json.loads(selected.read_text(encoding="utf8"))}
        else:
            report = study(folder, args.limit, args.offline)
        if not report["leaders"]:
            print("Brak kwalifikujących się adresów")
            return 1
        if args.stream:
            from .crypto_stream import watch
            watch(report["leaders"], folder)
        return 0
    except KeyboardInterrupt:
        return 0
    except (*ERRORS, ImportError, RuntimeError) as exc:
        print(f"Przerwano badanie. {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

