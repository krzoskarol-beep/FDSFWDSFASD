"""BOM wariantu do drewna: bom/bom.csv -> bom/BOM.md.  python bom/bom.py

Liczy koszt części maszyny dla konstrukcji rekomendowanej (napęd = calc.REK), alternatywę z paskiem,
osobno: opcję mapy, pomocnicze, bezpieczeństwo, odciąg i wysyłkę.  Cięcia budżetu mają konsekwencje
policzone tym samym modelem co docs/02 (calc/mechanika_drewno.py), a nie opisane z pamięci.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "calc"))
import mechanika_drewno as MD  # noqa: E402

CEL = (600.0, 750.0)
KAT_MASZYNA = ("rama", "napęd", "wrzeciono", "elektronika", "ustawienie Z")
LOKALNIE = {"R8": 8.0, "R2": 12.0}   # USD, szacunek niesprawdzony (skład budowlany)
WYSYLKA = (15.0, 40.0)
# Próba jednej osi (X) bez skrawania i bez frezarki – tylko części z docelowego BOM (nic się nie marnuje)
PROBA_X = ("R1b", "R2", "R3", "R4", "R6", "R7", "N1", "N9", "NS2", "NS3", "NS5", "NS6", "NS7", "NS8",
           "E1", "E2", "E4", "E5", "E7")
PROBA_OPAK = {"N1": 1}      # w próbie wystarczy 1 opakowanie kółek (4 szt. na wózek X); drugie przy osi Y
PROBA_NARZEDZIA = (("czujnik zegarowy 0,01 mm + statyw magnetyczny", 25.0),
                   ("waga hakowa (bagażowa) 0–50 kg, odczyt 10 g", 10.0))      # szacunek niesprawdzony: sklepy poza Amazon Prime


def wczytaj():
    w = MD.wczytaj_bom()
    for r in w:   # ilość sprawdzana tam, gdzie liczba sztuk w opakowaniu jest znana
        if r["status_ceny"] != "niejednoznaczna":
            assert int(r["opakowan"]) * int(r["opakowanie_szt"]) >= int(r["potrzeba"]), r["id"]
    return w


def w_konfiguracji(r, naped):
    return r["naped"] in ("", naped)


def suma(wiersze, kategorie, naped):
    return sum(r["koszt"] for r in wiersze if r["kategoria"] in kategorie and w_konfiguracji(r, naped))


def koszt_id(wiersze, i):
    return next(r["koszt"] for r in wiersze if r["id"] == i)


def ciecia(wiersze):
    """(id, oszczędność USD, co się zmienia, konsekwencja liczona/oceniona, zalecenie)."""
    rek = MD.ocena(MD.REK, None)
    pas = MD.ocena("pasek10", None)
    t2040 = MD.ocena(MD.REK, None, tor="2040")
    c = []
    c.append(("C1", koszt_id(wiersze, "W1") - 69.99, "frezarka AVID POWER 1,25 KM (69,99, B07CQK4ZL4) zamiast Makity",
              "korpus Ø65 i bicie nie są potwierdzone; łożyska tańszej frezarki – trwałość nieznana. Przed zakupem: "
              "zmierzyć korpus suwmiarką w sklepie / zdjęcie z wymiarem; po zakupie bicie ≤ 0,03 mm (T-3)",
              "TAK, jeśli korpus = 65 mm"))
    c.append(("C2", MD.koszt_napedu("sruba") - MD.koszt_napedu("pasek"), "pasek GT2 10 mm zamiast śrub Tr8x8",
              f"ugięcie X na końcu frezu w B {pas['dx']:.2f} mm (śruba {rek['dx']:.2f}); dopuszczalna siła "
              f"{pas['f_dop']:.1f} N zamiast {rek['f_dop']:.1f} N → posuw/głębokość ×{pas['mrr_dop_frac']:.2f} B; "
              f"luz X do {pas['luz_x']['suma_max']:.2f} mm",
              "tylko jeśli maszyna ma robić wyłącznie napisy V-bitem (A) przy ~½ wydajności B"))
    c.append(("C3", koszt_id(wiersze, "R1b"), "tor X z 5. sztuki 2040 (jest w R1) zamiast kupnego 2080",
              f"ugięcie Y na końcu frezu w B {t2040['dy']:.3f} mm + ½ luzu > 0,20 mm; dopuszczalna siła "
              f"{t2040['f_dop']:.1f} N (B = {MD.WB.fxy:.1f} N); w A bez znaczenia",
              "możliwe przy pracy głównie A; wymaga rysunków płyty X z PR #17 (rozstaw kółek 61,2)"))
    lok = LOKALNIE["R8"] + LOKALNIE["R2"]
    c.append(("C4", koszt_id(wiersze, "R8") + koszt_id(wiersze, "R2") - lok,
              "pręty M8 i rura 1×2\" z lokalnego składu zamiast wysyłkowych",
              f"brak wpływu na konstrukcję; ceny lokalne NIESPRAWDZONE – przyjęto {lok:.0f} USD za oba "
              "(2 pręty ~4 USD, rura 3 ft ~12 USD)", "TAK"))
    c.append(("C5", koszt_id(wiersze, "E8"), "bez łańcucha przewodów osi Y (przewody na klipsach i pętli)",
              "zużycie przewodów przy częstym ruchu Y; ryzyko zaczepienia o materiał", "nie zalecane"))
    c.append(("C6", koszt_id(wiersze, "M2"), "bez filamentu PETG (klipsy z opasek, obudowa wtyku z puszki)",
              "brak wpływu na dokładność", "TAK, jeśli brak drukarki"))
    c.append(("C7", koszt_id(wiersze, "K1") - 6.0, "krążek Z własnej roboty (płytka Al + krokodylek, obwód NO)",
              "utrata blokady wrzeciona przez gniazdo GX16 (krążek NO zamiast NC) i kontroli zerwanego przewodu – "
              "jedyne zabezpieczenie przed ustawieniem Z0 bez krążka znika", "NIE"))
    return c


def raport():
    w = wczytaj()
    rek = MD.REK
    maszyna = suma(w, KAT_MASZYNA, rek)
    maszyna_pasek = suma(w, KAT_MASZYNA, "pasek")
    szac = sum(r["koszt"] for r in w if r["kategoria"] in KAT_MASZYNA and w_konfiguracji(r, rek)
               and r["status_ceny"] != "sprawdzona")
    opcja = suma(w, ("opcja: mapa",), rek)
    pomoc = suma(w, ("pomocnicze",), rek)
    bhp = suma(w, ("bezpieczeństwo",), rek)
    odc = {r["id"]: r["koszt"] for r in w if r["kategoria"] == "odciąg"}
    kat = {}
    for r in w:
        if r["kategoria"] in KAT_MASZYNA and w_konfiguracji(r, rek):
            kat[r["kategoria"]] = kat.get(r["kategoria"], 0.0) + r["koszt"]

    L = ["# BOM – grawerka do drewna (ceny 2026-12-03/04, USA)", "",
         "> Generuje `python bom/bom.py` z `bom/bom.csv`. Ceny bez podatku i wysyłki. **sprawdzona** = odczytana ze "
         "sklepu w dniu sprawdzenia; **szacunek** / **niejednoznaczna** = do potwierdzenia w koszyku. "
         "Kolumna „skąd”: PR #17 = ta sama pozycja co w wersji do betonu; NOWA = dodana dla drewna.", "",
         f"Konstrukcja rekomendowana: **napęd {rek}** (docs/02 rozdz. 4), tor X 2080, 6 stopek, krążek NC.", "",
         "| id | kategoria | pozycja | potrzeba | kupić | cena [USD] | koszt [USD] | status | sklep | skąd | uwagi |",
         "|---|---|---|---:|---:|---:|---:|---|---|---|---|"]
    for r in w:
        if r["naped"] and r["naped"] != rek:
            continue
        kup = f"{r['opakowan']}× op. {r['opakowanie_szt']}"
        link = f"[{r['sklep']}]({r['link']})" if r["link"].startswith("http") else r["sklep"]
        L.append(f"| {r['id']} | {r['kategoria']} | {r['pozycja']} | {r['potrzeba']} | {kup} | "
                 f"{float(r['cena_opak_usd']):.2f} | {r['koszt']:.2f} | {r['status_ceny']} | {link} | {r['skad']} | "
                 f"{r['uwagi']} |")
    L += ["", "Pozycje tylko dla napędu paskowego (alternatywa, nie kupować przy rekomendacji):", "",
          "| id | pozycja | koszt [USD] | status | sklep | skąd |", "|---|---|---:|---|---|---|"]
    for r in w:
        if r["naped"] == "pasek":
            link = f"[{r['sklep']}]({r['link']})" if r["link"].startswith("http") else r["sklep"]
            L.append(f"| {r['id']} | {r['pozycja']} | {r['koszt']:.2f} | {r['status_ceny']} | {link} | {r['skad']} |")

    L += ["", "## Sumy", "", "| część | USD |", "|---|---:|"]
    for k in KAT_MASZYNA:
        L.append(f"| {k} | {kat.get(k, 0):.2f} |")
    L += [f"| **części maszyny (rekomendacja)** | **{maszyna:.2f}** |",
          f"| w tym pozycje szacowane / niejednoznaczne | {szac:.2f} |",
          f"| opcja: sonda wychylna do mapy (płyty nierówne) | +{opcja:.2f} |",
          f"| pomocnicze (bloki 1-2-3, MDF 4×4 ft, mata, ściski, taśma + CA) | {pomoc:.2f} |",
          f"| bezpieczeństwo (półmaska P100) | {bhp:.2f} |",
          f"| wysyłka (Amazon Prime / ≥ 35 USD: 0; StepperOnline, metals4uonline, Walmart – szacunek) | "
          f"{WYSYLKA[0]:.0f}–{WYSYLKA[1]:.0f} |",
          f"| odciąg: filtr HEPA do posiadanego odkurzacza 5 gal | {odc.get('X1', 0):.2f} |",
          f"| odciąg: odkurzacz 5 gal, jeśli brak (szacunek) | +{odc.get('X2', 0):.2f} |", "",
          f"Wariant z paskiem GT2 10 mm: części maszyny **{maszyna_pasek:.2f} USD** – nie spełnia tolerancji w B "
          "(docs/02 rozdz. 4), pokazany tylko do porównania.", "",
          "## Cel 600–750 USD – nie spina się", "",
          f"Części maszyny w konstrukcji rekomendowanej: **{maszyna:.0f} USD**, czyli **{maszyna - CEL[1]:.0f} USD "
          f"ponad górną granicę**. Nie naciągam kosztorysu – poniżej konkretne pozycje, każda z konsekwencją:", "",
          "| cięcie | oszczędność [USD] | zmiana | konsekwencja | zalecenie |", "|---|---:|---|---|---|"]
    cc = ciecia(w)
    for (i, o, zm, kon, zal) in cc:
        L.append(f"| {i} | {o:.2f} | {zm} | {kon} | {zal} |")
    o = {c[0]: c[1] for c in cc}
    po_bez = maszyna - o["C1"] - o["C4"] - o["C6"]
    po_a = po_bez - o["C3"] - o["C5"]
    po_pasek = po_a - o["C2"]
    L += ["",
          f"- Cięcia bez utraty tolerancji (C1 + C4 + C6; C1 po sprawdzeniu korpusu): **{po_bez:.0f} USD**.",
          f"- + C3 i C5 (tolerancja tylko dla napisów A, krótsza trwałość przewodów): **{po_a:.0f} USD**.",
          f"- + C2 (pasek; wydajność ~½ B, luz do 0,13 mm): **{po_pasek:.0f} USD** – nadal ponad 750.",
          "- C7 (krążek DIY) odrzucony: usuwa blokadę bezpieczeństwa.",
          f"- Największe pozycje: napęd śrubowy + silniki + stół Z {kat.get('napęd', 0):.0f}, elektronika z "
          f"E-stopem i przekaźnikiem {kat.get('elektronika', 0):.0f}, frezarka {koszt_id(w, 'W1'):.0f} USD. "
          "Przekaźnik, E-stop, osłona i odciąg nie podlegają cięciom (wymaganie).",
          "", f"**Wniosek:** z zachowaniem tolerancji B, E-stopu, osłony i odciągu realne minimum to ok. "
          f"{po_bez:.0f} USD. Nawet po wszystkich dopuszczalnych cięciach ({po_pasek:.0f} USD) cel 750 nie jest "
          "osiągalny z nowych części. Do 750 USD da się zejść tylko, gdy część pozycji już jest w warsztacie: "
          f"frezarka ({koszt_id(w, 'W1'):.0f} lub 70 USD), zasilacz 24 V ({koszt_id(w, 'E2'):.0f}), "
          f"przewody ({koszt_id(w, 'E6'):.0f}), silniki NEMA17 ({koszt_id(w, 'N9'):.0f}).", ""]
    pr = [dict(r) for r in w if r["id"] in PROBA_X]
    for r in pr:
        if r["id"] in PROBA_OPAK:
            r["koszt"] = float(r["cena_opak_usd"]) * PROBA_OPAK[r["id"]]
            r["pozycja"] += f" – {PROBA_OPAK[r['id']]} op."
    L += ["## Najtańsza próba jednej osi (X) bez skrawania – zakup etapu 1", "",
          "Plan: `docs/06_proba_jednej_osi.md`. Same pozycje z BOM maszyny (po próbie idą do budowy), bez frezarki, "
          "stołu Z, osi Y i odciągu.", "",
          "| id | pozycja | koszt [USD] | status |", "|---|---|---:|---|"]
    for r in pr:
        L.append(f"| {r['id']} | {r['pozycja']} | {r['koszt']:.2f} | {r['status_ceny']} |")
    s_pr = sum(r["koszt"] for r in pr)
    s_nz = sum(c for _, c in PROBA_NARZEDZIA)
    L += [f"| | **razem części (zostają w maszynie)** | **{s_pr:.2f}** | |"]
    for n, c in PROBA_NARZEDZIA:
        L.append(f"| | {n} – narzędzie pomiarowe | {c:.2f} | szacunek, NIE sprawdzone |")
    L += [f"| | **razem etap 1 z narzędziami** | **{s_pr + s_nz:.2f}** | |", "",
          f"Udział etapu 1 w częściach maszyny: {100 * s_pr / maszyna:.0f} %. Jeśli próba wypadnie źle (luz, "
          "przechył wózka X), wycofujemy się przed zakupem frezarki, osi Y i stołu Z "
          f"({maszyna - s_pr:.0f} USD).", ""]
    return "\n".join(L).replace(" 0.", " 0,"), maszyna, maszyna_pasek, po_bez


if __name__ == "__main__":
    tekst, m, mp, pb = raport()
    (ROOT / "bom" / "BOM.md").write_text(tekst, encoding="utf-8")
    print(f"maszyna ({MD.REK}) {m:.2f} USD; pasek {mp:.2f}; po cięciach bez utraty tolerancji {pb:.2f}; "
          "zapisano bom/BOM.md")
