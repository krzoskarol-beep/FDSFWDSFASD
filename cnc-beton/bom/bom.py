"""BOM: bom/bom.csv -> bom/BOM.md z sumami (maszyna / bezpieczeństwo / odciąg). python bom/bom.py"""
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CEL = (600, 750)
KAT_MASZYNA = ("rama", "napęd", "wrzeciono", "elektronika", "sonda")


def wczytaj():
    with open(ROOT / "bom.csv", encoding="utf-8") as f:
        wiersze = list(csv.DictReader(f, delimiter=";"))
    for w in wiersze:
        w["koszt"] = float(w["cena_opak_usd"]) * int(w["opakowan"])
        assert int(w["opakowan"]) * int(w["opakowanie_szt"]) >= int(w["potrzeba"]), w["id"]
    return wiersze


def sumy(wiersze):
    s = {}
    for w in wiersze:
        s[w["kategoria"]] = s.get(w["kategoria"], 0.0) + w["koszt"]
    return s


def raport(wiersze):
    s = sumy(wiersze)
    maszyna = sum(v for k, v in s.items() if k in KAT_MASZYNA)
    szac = sum(w["koszt"] for w in wiersze if w["status_ceny"] != "sprawdzona" and w["kategoria"] in KAT_MASZYNA)
    makita = next(w for w in wiersze if w["id"] == "W1")["koszt"]
    tani = maszyna - makita + 69.99
    L = ["# BOM – grawerka do betonu (ceny sprawdzone 2026-12-03, USA)", "",
         "Generowane z `bom/bom.csv` przez `python bom/bom.py`. Status ceny: **sprawdzona** = odczytana ze sklepu "
         "w dniu sprawdzenia; **szacunek** / **niejednoznaczna** = do potwierdzenia w koszyku. "
         "Ceny bez podatku; wysyłka osobno (niżej).", "",
         "| id | pozycja | potrzeba | kupić | cena [USD] | koszt [USD] | status | sklep | zamienniki | uwagi |",
         "|---|---|---:|---:|---:|---:|---|---|---|---|"]
    for w in wiersze:
        kup = f"{w['opakowan']}× op. {w['opakowanie_szt']}"
        link = f"[{w['sklep']}]({w['link']})" if w["link"].startswith("http") else w["sklep"]
        L.append(f"| {w['id']} | {w['pozycja']} | {w['potrzeba']} | {kup} | {float(w['cena_opak_usd']):.2f} | "
                 f"{w['koszt']:.2f} | {w['status_ceny']} | {link} | {w['zamienniki']} | {w['uwagi']} |")
    L += ["", "## Sumy", "", "| kategoria | USD |", "|---|---:|"]
    for k, v in s.items():
        L.append(f"| {k} | {v:.2f} |")
    L += ["", f"**Maszyna (rama+napęd+wrzeciono+elektronika+sonda): {maszyna:.2f} USD** "
          f"(w tym {szac:.2f} USD pozycji szacowanych).", "",
          f"- z frezarką Makita RT0701C (170,51): **{maszyna:.0f} USD** – cel 600–750 USD przekroczony o "
          f"{maszyna - CEL[1]:.0f} USD;",
          f"- z frezarką AVID POWER 69,99 (korpus Ø65 do sprawdzenia przed zakupem): **{tani:.0f} USD** "
          f"– {'w celu' if tani <= CEL[1] else 'nadal ponad celem'};",
          f"- + bezpieczeństwo (półmaska P100): {s.get('bezpieczeństwo', 0):.2f} USD; pomocnicze (bloki 1-2-3, "
          f"balast): {s.get('pomocnicze', 0):.2f} USD;",
          "- wysyłka: Amazon – 0 USD przy Prime / zamówieniu ≥ 35 USD; StepperOnline, metals4uonline, Walmart – "
          "do sprawdzenia w koszyku, przyjęty szacunek **15–40 USD** (niesprawdzony);",
          f"- odciąg: pożyczony = 0 USD; kupno DeWalt DWV012 = {s.get('odciąg (kupno)', 0):.2f} USD; "
          f"wynajem Home Depot = {s.get('odciąg (wynajem)', 0):.2f} USD/dzień (432 USD/tydzień).", "",
          "## Dlaczego ponad cel", ""]
    top = sorted((w for w in wiersze if w["kategoria"] in KAT_MASZYNA), key=lambda w: -w["koszt"])[:8]
    L += ["Największe pozycje (razem "
          f"{sum(w['koszt'] for w in top):.0f} USD = {100*sum(w['koszt'] for w in top)/maszyna:.0f} % maszyny):", ""]
    for w in top:
        L.append(f"- {w['pozycja']}: {w['koszt']:.2f} USD")
    L += ["",
          "Koszty, które wynikają z obliczeń, a nie z wygody:",
          "- **śruby Tr8x8 zamiast paska GT2** (+~70 USD z nakrętkami, łożyskami, sprzęgłami): pasek ugina się "
          "0,3–0,6 mm przy sile nominalnej – więcej niż tolerancja (docs/02, rozdz. 5);",
          "- **stół Z ze śrubą kulową** (66 USD): sztywność osi Z wchodzi wprost w głębokość;",
          "- **rura stalowa + własne płyty wózków** zamiast gotowego zestawu: skręcanie bramy 2040 dawało 0,69 mm;",
          "- **przekaźnik IoT + E-stop** (48 USD): blokada sprzętowa wrzeciona przy rozłożonej sondzie – "
          "nie do usunięcia (docs/05);",
          "- **frezarka Makita** (171 USD): jedyna sprawdzona z korpusem Ø65 pod obejmę i osłonę odciągu.", "",
          "Gdzie można zejść poniżej 750 USD: tańsza frezarka o korpusie Ø65 (−100 USD, ryzyko bicia i trwałości "
          "łożysk – sprawdzić bicie czujnikiem ≤ 0,03 mm), pręty M8 i rura z lokalnego sklepu (−20…30 USD), "
          "4 silniki zamiast 5 (opakowanie 3 szt. + 1 pojedynczy), cięcie płyt ręczne zamiast SendCutSend. "
          "Nie zalecamy oszczędzać na: śrubach, osi Z, blokadzie sondy, odciągu i półmasce.", ""]
    return "\n".join(L), maszyna, tani


if __name__ == "__main__":
    tekst, m, t = raport(wczytaj())
    (ROOT / "BOM.md").write_text(tekst, encoding="utf-8")
    print(f"maszyna {m:.2f} USD (z tańszą frezarką {t:.2f}); zapisano bom/BOM.md")
