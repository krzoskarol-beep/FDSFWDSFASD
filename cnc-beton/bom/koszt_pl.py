"""Realny koszt budowy w Polsce: bom/ceny_pl.csv (+ bom.csv, złączne z modelu 1:1) -> bom/KOSZT_PL.md.

Ceny PL są brutto (VAT 23 %). Statusy:
  sprawdzona      – cena w zł odczytana ze strony sklepu PL w dniu `sprawdzono`;
  niejednoznaczna – cena w zł odczytana, ale netto/brutto, stan magazynu albo wariant niepewny;
  przeliczenie    – brak oferty PL: cena zagraniczna (USD z bom.csv albo EUR) × kurs NBP – bez cła i wysyłki;
  szacunek        – pozycja szacowana już w bom.csv (USD) × kurs;
  brak_ceny       – potrzebna część bez żadnej ceny (NIEZWERYFIKOWANE), poza sumą.
Wiersz przeliczenia/szacunku bez ilości i ceny dziedziczy je z bom.csv (`bom_id`).

python bom/koszt_pl.py
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import bom as B  # noqa: E402

# Tabela A NBP – jedyna odczytana w tej sesji (api.nbp.pl zablokowane przez proxy); kurs bieżący NIEZWERYFIKOWANE
KURS = {"PLN": 1.0, "USD": 3.7224, "EUR": 4.3211}
KURS_ZRODLO = "NBP, tabela 171/A/NBP/2026 z 2026-09-03"
VAT = 0.23
STATUSY = ("sprawdzona", "niejednoznaczna", "przeliczenie", "szacunek", "brak_ceny")
# dostawa na sklep – najniższa i najwyższa stawka odczytana w sklepach z listy (2026-12-05):
# v-slot.pl 9,99 zł; ebmia 10,90; poltech24 17 (paczka ≤ 1 m); zella 25; TIM 26
WYSYLKA_SKLEP = (9.99, 26.00)
STANOWISKO = ("odciąg (kupno)", "narzędzia", "bezpieczeństwo", "pomocnicze")


def wczytaj_pl(us=None):
    us = B.wczytaj(z_zlacznymi=False) if us is None else us
    po_id = {w["id"]: w for w in us}
    wiersze = B._csv("ceny_pl.csv")
    for w in wiersze:
        assert w["status"] in STATUSY, (w["id"], w["status"])
        u = po_id[w["bom_id"]]
        w["kategoria"] = u["kategoria"]
        if w["status"] in ("przeliczenie", "szacunek") and not w["cena_opak"]:
            assert w["waluta"] == "USD", w["id"]
            for k in ("potrzeba", "opakowanie_szt", "opakowan"):
                w[k] = u[k]
            w["cena_opak"] = u["cena_opak_usd"]
            if not w["wplyw_na_model"]:
                w["wplyw_na_model"] = f"cena USA ({u['sklep']}, {u['status_ceny']}) × kurs; bez cła i wysyłki"
        if w["status"] == "brak_ceny":
            w["koszt"] = None
            continue
        w["koszt"] = float(w["cena_opak"]) * KURS[w["waluta"]] * int(w["opakowan"])
        assert int(w["opakowan"]) * int(w["opakowanie_szt"]) >= int(w["potrzeba"]), w["id"]
    return wiersze + zlaczne_pl()


def zlaczne_pl():
    """Złączne z modelu 1:1: brak koszyka PL – ceny Bolt Depot × kurs (górna granica, próbki PL niżej)."""
    out = []
    for z in B.pozycje_zlacznych():
        out.append({
            "id": z["id"], "bom_id": z["id"], "kategoria": "złączne", "pozycja_pl": z["pozycja"],
            "potrzeba": z["potrzeba"], "opakowanie_szt": z["opakowanie_szt"], "opakowan": z["opakowan"],
            "cena_opak": z["cena_opak_usd"], "waluta": "USD", "status": "przeliczenie", "sklep": "Bolt Depot (USA)",
            "link": z["link"], "sprawdzono": z["sprawdzono"], "wplyw_na_model": "",
            "koszt": float(z["cena_opak_usd"]) * KURS["USD"] * int(z["opakowan"]),
        })
    return out


def grupa(w):
    if w["kategoria"] in B.KAT_MASZYNA:
        return "maszyna"
    if w["kategoria"] in STANOWISKO:
        return "stanowisko"
    return "osobno"                                  # wynajem odciągu


def suma(wiersze, kat=None, status=None):
    return sum(w["koszt"] for w in wiersze if w["koszt"] is not None and (kat is None or w["kategoria"] in kat)
               and (status is None or w["status"] == status))


def sklepy(wiersze, kat):
    """Sklepy z ceną w zł (do nich liczona jest dostawa); przeliczenia z zagranicy – dostawa NIEZWERYFIKOWANE."""
    return sorted({w["sklep"] for w in wiersze if w["kategoria"] in kat and w["waluta"] == "PLN"
                   and w["status"] in ("sprawdzona", "niejednoznaczna") and w["link"].startswith("http")})


def zl(x):
    return f"{x:,.2f}".replace(",", " ").replace(".", ",")


def raport(wiersze, us=None):
    us = B.wczytaj() if us is None else us
    kat_m = B.KAT_MASZYNA
    kat_s = B.KAT_MASZYNA + STANOWISKO
    usd_m = sum(w["koszt"] for w in us if w["kategoria"] in kat_m)
    usd_s = sum(w["koszt"] for w in us if w["kategoria"] in kat_s)
    daty = sorted({w["sprawdzono"] for w in wiersze if w["waluta"] == "PLN" and w["status"] != "brak_ceny"})
    L = [f"# Realny koszt budowy w Polsce (ceny brutto z VAT 23 %, sprawdzone {daty[0]} – {daty[-1]})", "",
         "Generowane z `bom/ceny_pl.csv` przez `python bom/koszt_pl.py`; lista części i ilości – z `bom/bom.csv` i "
         "modelu 1:1 (złączne). Niczego nie zamówiono: ceny odczytane ze stron sklepów, **koszyka nie "
         "sprawdzano** – rabaty, minimalne zamówienia i koszty płatności NIEZWERYFIKOWANE.", "",
         "Statusy: **sprawdzona** – cena w zł ze sklepu PL; **niejednoznaczna** – cena w zł, ale netto/brutto, "
         "stan magazynu albo wariant niepewny; **przeliczenie** – brak oferty PL, cena zagraniczna × kurs "
         "(bez cła i wysyłki); **szacunek** – pozycja szacowana już w BOM USA × kurs; **brak_ceny** – "
         "NIEZWERYFIKOWANE, poza sumą.", "",
         f"Kurs: USD {str(KURS['USD']).replace('.', ',')} zł, EUR {str(KURS['EUR']).replace('.', ',')} zł "
         f"({KURS_ZRODLO}). To jedyna tabela odczytana w tej "
         "sesji (api.nbp.pl zablokowane przez proxy) – **kurs z 2026-12-05 NIEZWERYFIKOWANE**; przeliczenia "
         "traktować jako przybliżenie.", ""]

    # --- podsumowanie
    def wiersz_sum(opis, kat, wys):
        s = [suma(wiersze, kat, st) for st in STATUSY[:4]]
        lo, hi = sum(s) + wys[0], sum(s) + wys[1]
        return s, lo, hi, (f"| {opis} | {zl(s[0])} | {zl(s[1])} | {zl(s[2])} | {zl(s[3])} | "
                           f"{zl(wys[0])} – {zl(wys[1])} | **{zl(lo)} – {zl(hi)}** |")

    n_m, n_s = len(sklepy(wiersze, kat_m)), len(sklepy(wiersze, kat_s))
    wys_m = (n_m * WYSYLKA_SKLEP[0], n_m * WYSYLKA_SKLEP[1])
    wys_s = (n_s * WYSYLKA_SKLEP[0], n_s * WYSYLKA_SKLEP[1])
    sm, lo_m, hi_m, r_m = wiersz_sum("**maszyna** (rama, napęd, wrzeciono, elektronika z blokadami, sonda, "
                                     "złączne)", kat_m, wys_m)
    ss, lo_s, hi_s, r_s = wiersz_sum("**stanowisko** (maszyna + odciąg klasy M – kupno, narzędzia, półmaska, "
                                     "bloki 1-2-3, balast)", kat_s, wys_s)
    brak = [w for w in wiersze if w["status"] == "brak_ceny"]
    L += ["## Podsumowanie [zł brutto]", "",
          "| zakres | sprawdzone | niejednoznaczne | przeliczenia z USD/EUR | szacunki | dostawa (szacunek) | "
          "razem |", "|---|---:|---:|---:|---:|---:|---:|", r_m, r_s, "",
          f"- **Maszyna: {zl(lo_m)} – {zl(hi_m)} zł**, z czego ceny sprawdzone w PL: {zl(sm[0])} zł "
          f"({100 * sm[0] / (sum(sm)):.0f} %). Reszta to ceny niepewne, przeliczone albo szacowane.",
          f"- **Stanowisko: {zl(lo_s)} – {zl(hi_s)} zł**; sam odkurzacz klasy M to "
          f"{zl(suma(wiersze, ('odciąg (kupno)',)))} zł. Wynajem zamiast kupna: "
          f"{zl(suma(wiersze, ('odciąg (wynajem)',)))} zł/doba + kaucja 500 zł "
          f"(stanowisko bez odkurzacza: {zl(lo_s - suma(wiersze, ('odciąg (kupno)',)))} – "
          f"{zl(hi_s - suma(wiersze, ('odciąg (kupno)',)))} zł + wynajem).",
          f"- Dostawa: {n_m} sklepów z ceną w zł dla maszyny ({n_s} dla stanowiska) × "
          f"{zl(WYSYLKA_SKLEP[0])}–{zl(WYSYLKA_SKLEP[1])} zł (najniższa i najwyższa stawka odczytana w tych "
          "sklepach) – **szacunek**; darmowe progi i odbiór osobisty mogą ją obniżyć. Wysyłka z zagranicy "
          "(Bolt Depot, Amazon USA, Amatec NL) i cło – NIEZWERYFIKOWANE, nie wliczone. Zebranie zamówienia w "
          "mniejszej liczbie sklepów (np. TME, TIM) może obniżyć dostawę – dostępności wszystkich pozycji tam ani "
          "ceny takiego koszyka nie sprawdzono.",
          "- Bez ceny (NIEZWERYFIKOWANE, poza sumą): " + "; ".join(f"{w['id']} {w['pozycja_pl']}" for w in brak) + ".",
          "- Pomiar pyłu respirabilnego (docs/14) – NIE WYCENIONY, jak w BOM USA.",
          f"- Dla porównania BOM USA (bez podatku) × kurs: maszyna {zl(usd_m * KURS['USD'])} zł, stanowisko "
          f"{zl(usd_s * KURS['USD'])} zł – bez VAT, cła i wysyłki do PL.", ""]

    # --- sumy wg kategorii
    L += ["## Sumy wg kategorii [zł brutto]", "",
          "| kategoria | sprawdzone | niejednoznaczne | przeliczenia | szacunki | razem |",
          "|---|---:|---:|---:|---:|---:|"]
    for k in dict.fromkeys(w["kategoria"] for w in wiersze):
        s = [suma(wiersze, (k,), st) for st in STATUSY[:4]]
        L.append(f"| {k} | " + " | ".join(zl(x) for x in s) + f" | **{zl(sum(s))}** |")
    L.append("")

    # --- zamiany
    L += ["## Zamiany względem BOM USA, wpływ na model i uwagi", "",
          "Części inne niż w `bom/bom.csv` (wymiar, napięcie, sposób montażu). Model 1:1, testy kolizji i "
          "obliczenia (`calc/`) są dla części z BOM USA – dla zamian **NIEZWERYFIKOWANE**, dopóki model nie "
          "zostanie zmieniony.", ""]
    for w in wiersze:
        if w["wplyw_na_model"] and w["status"] != "przeliczenie" and not w["id"].startswith("Z"):
            L.append(f"- **{w['id']}** {w['pozycja_pl']}: {w['wplyw_na_model']}")
    L.append("")

    # --- tabela pozycji
    L += ["## Pozycje", "",
          "| id | BOM | pozycja | potrzeba | kupić | cena opak. | koszt [zł] | status | sklep | sprawdzono |",
          "|---|---|---|---:|---:|---:|---:|---|---|---|"]
    for w in wiersze:
        cena = "–" if w["status"] == "brak_ceny" else (
            f"{zl(float(w['cena_opak']))} {'zł' if w['waluta'] == 'PLN' else w['waluta']}")
        koszt = "NIEZWERYFIKOWANE" if w["koszt"] is None else zl(w["koszt"])
        sklep = f"[{w['sklep']}]({w['link']})" if w["link"].startswith("http") else w["sklep"]
        kup = f"{w['opakowan']}× op. {w['opakowanie_szt']}" if w["opakowan"] else "–"
        L.append(f"| {w['id']} | {w['bom_id']} | {w['pozycja_pl']} | {w['potrzeba'] or '–'} | {kup} | {cena} | "
                 f"{koszt} | {w['status']} | {sklep} | {w['sprawdzono']} |")
    L += ["", "Złączne Z01… – liczby z modelu 1:1 (+10 %, min. +2 szt.), ceny Bolt Depot × kurs: **górna granica**. "
          "Próbki PL dla A2 DIN 912 są niższe (Bejmet M5×12 0,09 zł/szt., "
          "https://bejmet-nierdzewne.pl/pl/c/M5/302; wagnertrade M5×12 10,13 zł/100), ale pełnego koszyka PL "
          "dla 29 normalii nie sprawdzono.", ""]
    return "\n".join(L), (lo_m, hi_m), (lo_s, hi_s), sm


if __name__ == "__main__":
    w = wczytaj_pl()
    tekst, m, s, sm = raport(w)
    (ROOT / "KOSZT_PL.md").write_text(tekst, encoding="utf-8")
    print(f"maszyna {m[0]:.0f}–{m[1]:.0f} zł (sprawdzone {sm[0]:.0f} zł), stanowisko {s[0]:.0f}–{s[1]:.0f} zł; "
          "zapisano bom/KOSZT_PL.md")
