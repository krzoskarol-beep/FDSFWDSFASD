"""Porównanie wykonań symulacji z eksportem rachunku demonstracyjnego, wyłącznie pliki lokalne."""
import argparse
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path
from . import forward, forward_ledger

COLUMNS = ("id", "symbol", "day", "side", "qty", "price", "amount")


def export(rows, path):
    # Nie nadpisuj przypadkowo niezależnego wyciągu.
    with Path(path).open("x", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def compare(rows, path):
    expected = {r["id"]: r for r in rows}
    differences, seen = [], set()
    with Path(path).open(encoding="utf-8-sig", newline="") as src:
        reader = csv.DictReader(src)
        if (not reader.fieldnames or not set(COLUMNS).issubset(reader.fieldnames)
                or len(reader.fieldnames) != len(set(reader.fieldnames))):
            raise ValueError("Wymagane kolumny " + ", ".join(COLUMNS))
        for line, row in enumerate(reader, 2):
            key = row["id"]
            if not key or key in seen:
                differences.append(f"Wiersz {line} — duplikat lub brak id")
                continue
            seen.add(key)
            if key not in expected:
                differences.append(f"Wiersz {line} — dodatkowe wykonanie {key}")
                continue
            ref = expected[key]
            for k in ("day", "side", "symbol"):
                if row[k] != ref[k]:
                    differences.append(f"{key} — niezgodne {k}")
            for k, tol in (("qty", "0"), ("price", "0.0001"), ("amount", "0.005")):
                try:
                    value = Decimal(row[k] or "")
                    if not value.is_finite() or abs(value-Decimal(str(ref[k]))) > Decimal(tol):
                        differences.append(f"{key} — niezgodne {k}")
                except InvalidOperation:
                    differences.append(f"{key} — błędne {k}")
    differences.extend(f"Brak wykonania {key}" for key in sorted(expected.keys()-seen))
    return differences


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", default=forward.DEFAULT_CFG)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--export", type=Path)
    group.add_argument("--compare", type=Path)
    args = p.parse_args(argv)
    cfg = forward.load_frozen(args.config)
    try:
        snap = forward_ledger.latest(*forward.observation_paths(forward._paths(cfg)))
        if not snap or "executions" not in snap or snap["state"]["content_hash"] != cfg["_digest"]:
            raise ValueError("Brak zgodnego dziennika wykonań")
        forward_ledger.reconcile(snap)
        rows = snap["executions"]
        if args.export:
            export(rows, args.export)
            print(f"Zapisano {len(rows)} wykonań")
            return 0
        errors = compare(rows, args.compare)
        if not rows:
            errors.append("Brak wykonań do porównania")
        for error in errors:
            print(error)
        print(f"Wykonania papierowe {len(rows)}, rozbieżności {len(errors)}")
        return 2 if errors else 0
    except (OSError, ValueError, csv.Error) as exc:
        print(exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
