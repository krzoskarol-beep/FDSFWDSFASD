"""Kontrola cen i linków BOM (przegląd W3): wiek ceny, dryf względem historii, opcjonalnie odpowiedź sklepu.

    python bom/sprawdz_ceny.py                 # offline: wiek cen + dryf, raport bom/CENY.md; kod 1 przy błędzie
    python bom/sprawdz_ceny.py --online        # + zapytanie HTTP do każdego linku (status, bez parsowania ceny)
    python bom/sprawdz_ceny.py --zapisz        # dopisz bieżące ceny do bom/ceny_historia.csv (po ręcznym sprawdzeniu)

Historia (`ceny_historia.csv`) zasiana z historii gita bom.csv (commit w kolumnie `zrodlo`). Klucz: id pozycji
z bom.csv albo `kat:<klucz>` dla normalii z katalog_zlacznych.csv (pozycje Z01… zmieniają numerację).

Błąd (kod 1, CI): cena w BOM inna niż ostatni wpis historii (zmiana niezapisana – nie wiadomo, kto i kiedy ją
sprawdził), pozycja „sprawdzona” bez daty albo bez linku. Ostrzeżenie: cena „sprawdzona” starsza niż
`MAX_DNI` (kod 1 dopiero z --scisle). Alarm dryfu: zapisana zmiana ceny > `PROG_DRYFU` – w raporcie, żeby
przed zakupem przeliczyć budżet. Status HTTP mówi tylko, że strona odpowiada; ceny z niej nie czytamy
(sklepy blokują automaty) – cenę potwierdza człowiek w koszyku i wtedy --zapisz.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HISTORIA = ROOT / "ceny_historia.csv"
POLA_HIST = ["id", "data", "cena_opak_usd", "status_ceny", "link", "zrodlo"]
MAX_DNI = 90
PROG_DRYFU = 0.15


def _csv(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter=";"))


def pozycje():
    """Wiersze do kontroli: bom.csv (klucz = id) i katalog normalii (klucz = kat:<klucz>, cena za sztukę)."""
    out = [{"klucz": w["id"], "cena": float(w["cena_opak_usd"]), "status": w["status_ceny"], "link": w["link"],
            "data": w["sprawdzono"], "opis": w["pozycja"]} for w in _csv(ROOT / "bom.csv")]
    out += [{"klucz": f"kat:{w['klucz']}", "cena": float(w["cena_szt_usd"]), "status": "sprawdzona",
             "link": w["link"], "data": w["sprawdzono"], "opis": f"{w['klucz']} (cena za sztukę)"}
            for w in _csv(ROOT / "katalog_zlacznych.csv")]
    return out


def historia(p=None):
    h = {}
    for w in _csv(p or HISTORIA):
        h.setdefault(w["id"], []).append(w)
    return h


def kontrola(poz, hist, dzis, max_dni=MAX_DNI, prog=PROG_DRYFU):
    """Zwraca (bledy, ostrzezenia, dryf). dryf: (klucz, cena_poprzednia, cena_ostatnia, zmiana, data_poprzedniej,
    data_ostatniej) dla każdej zapisanej zmiany > prog."""
    bledy, ostrz, dryf = [], [], []
    for p in poz:
        k = p["klucz"]
        if p["status"] == "sprawdzona":
            if not p["link"].startswith("http"):
                bledy.append(f"{k}: cena „sprawdzona” bez linku")
            if not p["data"]:
                bledy.append(f"{k}: cena „sprawdzona” bez daty sprawdzenia")
            else:
                wiek = (dzis - dt.date.fromisoformat(p["data"])).days
                if wiek > max_dni:
                    ostrz.append(f"{k}: cena sprawdzona {p['data']} ({wiek} dni temu, > {max_dni}) – sprawdzić ponownie")
                if wiek < 0:
                    bledy.append(f"{k}: data sprawdzenia {p['data']} z przyszłości")
        wpisy = hist.get(k, [])
        if not wpisy:
            bledy.append(f"{k}: brak w historii cen – sprawdzić i uruchomić z --zapisz")
            continue
        ost = float(wpisy[-1]["cena_opak_usd"])
        if abs(ost - p["cena"]) > 1e-9:
            bledy.append(f"{k}: cena w BOM {p['cena']:.2f} ≠ ostatnia zapisana {ost:.2f} "
                         f"({(p['cena'] - ost) / ost:+.0%}) – zmiana niezapisana (--zapisz po sprawdzeniu)")
        for a, b in zip(wpisy, wpisy[1:]):
            ca, cb = float(a["cena_opak_usd"]), float(b["cena_opak_usd"])
            if a["link"] == b["link"] and ca > 0 and abs(cb - ca) / ca > prog:    # inny link = inna pozycja
                dryf.append((k, ca, cb, (cb - ca) / ca, a["data"], b["data"]))
    return bledy, ostrz, dryf


def dopisz(poz, hist, zrodlo, p=None):
    """Dopisuje pozycje, których cena lub link różni się od ostatniego wpisu. Zwraca liczbę dopisanych."""
    p = p or HISTORIA
    nowe = []
    for q in poz:
        w = hist.get(q["klucz"], [])
        if not w or abs(float(w[-1]["cena_opak_usd"]) - q["cena"]) > 1e-9 or w[-1]["link"] != q["link"]:
            nowe.append({"id": q["klucz"], "data": q["data"], "cena_opak_usd": f"{q['cena']:.2f}",
                         "status_ceny": q["status"], "link": q["link"], "zrodlo": zrodlo})
    if nowe:
        istnieje = p.exists()
        with open(p, "a", encoding="utf-8", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=POLA_HIST, delimiter=";", lineterminator="\n")
            if not istnieje:
                wr.writeheader()
            wr.writerows(nowe)
    return len(nowe)


def status_http(url, timeout=15.0, otworz=urllib.request.urlopen):
    """Kod HTTP albo opis błędu. Ogólny User-Agent, bez danych użytkownika."""
    req = urllib.request.Request(url, method="GET", headers={"User-Agent": "bom-link-check/1.0"})
    try:
        with otworz(req, timeout=timeout) as r:
            return str(r.status)
    except urllib.error.HTTPError as e:
        return str(e.code)
    except (urllib.error.URLError, OSError) as e:
        return f"błąd: {getattr(e, 'reason', e)}"


def raport(poz, bledy, ostrz, dryf, dzis, linki=None):
    L = [f"# Kontrola cen BOM – {dzis.isoformat()}", "",
         "Generowane przez `python bom/sprawdz_ceny.py`. Historia: `bom/ceny_historia.csv`. "
         f"Ostrzeżenie: cena „sprawdzona” starsza niż {MAX_DNI} dni. Alarm dryfu: zapisana zmiana > "
         f"{PROG_DRYFU:.0%}.", "",
         f"Pozycji: {len(poz)}; błędów: {len(bledy)}; ostrzeżeń: {len(ostrz)}; alarmów dryfu: {len(dryf)}.", ""]
    for tyt, lst in (("Błędy", bledy), ("Ostrzeżenia (wiek ceny)", ostrz)):
        L += [f"## {tyt}", ""] + ([f"- {x}" for x in lst] or ["- brak"]) + [""]
    L += ["## Alarmy dryfu ceny", "", "| pozycja | było [USD] | jest [USD] | zmiana | daty |", "|---|---:|---:|---:|---|"]
    L += [f"| {k} | {a:.2f} | {b:.2f} | {z:+.0%} | {da} → {db} |" for k, a, b, z, da, db in dryf] or ["| – | | | | |"]
    if linki is not None:
        L += ["", "## Odpowiedź sklepów (status HTTP, bez odczytu ceny)", "", "| pozycja | status | link |",
              "|---|---|---|"]
        L += [f"| {k} | {s} | {u} |" for k, s, u in linki]
    return "\n".join(L) + "\n"


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--online", action="store_true")
    a.add_argument("--zapisz", action="store_true")
    a.add_argument("--scisle", action="store_true", help="ostrzeżenia o wieku ceny też dają kod 1")
    a.add_argument("--dzis", type=dt.date.fromisoformat, default=dt.date.today())
    a.add_argument("--wyjscie", type=Path, default=ROOT / "CENY.md")
    o = a.parse_args(argv)
    poz = pozycje()
    if o.zapisz:
        n = dopisz(poz, historia(), f"ręcznie {o.dzis.isoformat()}")
        print(f"dopisano {n} wpisów do {HISTORIA.name}")
    bledy, ostrz, dryf = kontrola(poz, historia(), o.dzis)
    linki = None
    if o.online:
        linki = [(p["klucz"], status_http(p["link"]), p["link"]) for p in poz if p["link"].startswith("http")]
    o.wyjscie.write_text(raport(poz, bledy, ostrz, dryf, o.dzis, linki), encoding="utf-8")
    print(f"{len(poz)} pozycji, błędy {len(bledy)}, ostrzeżenia {len(ostrz)}, dryf {len(dryf)}; zapisano {o.wyjscie}")
    for x in bledy:
        print("BŁĄD:", x, file=sys.stderr)
    return 1 if bledy or (o.scisle and ostrz) else 0


if __name__ == "__main__":
    sys.exit(main())
