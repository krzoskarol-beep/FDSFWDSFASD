"""BOM: bom/bom.csv + złączne z modelu 1:1 -> bom/BOM.md z sumami. python bom/bom.py

Złączne (przegląd K2): liczby sztuk z cad/out/model_1do1.json (`zlaczne`, liczone przy budowie modelu 1:1),
ceny i numery katalogowe z bom/katalog_zlacznych.csv. Pozycje Z01… powstają automatycznie, więc lista
zakupów nie może rozjechać się z CAD; brak ceny dla śruby z modelu = błąd (test_bom.py).
"""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL_1DO1 = ROOT.parent / "cad" / "out" / "model_1do1.json"
CEL = (600, 750)
KAT_MASZYNA = ("rama", "napęd", "wrzeciono", "elektronika", "sonda", "złączne")
KAT_KOTWIENIE = "kotwienie (opcja)"      # stopki kotwiące – poza ceną maszyny i stanowiska (P.STOPKI_KOTWIACE)
ZAPAS_PROC, ZAPAS_MIN = 10, 2          # złączne: +10 %, co najmniej +2 szt. (gubią się przy montażu)

# części z listy `zlaczne` modelu 1:1, które nie są normaliami – pozycja BOM, która je pokrywa
POKRYCIE = {
    "dławnica PG7 (E8)": "E8",
    "worek piasku 25 lb (P2)": "P2",
    "krańcówka mechaniczna (E5)": "E5",
    "kątownik narożny 2020 (R9)": "R9",
    "nakrętka T M5 do V-slot": "R6",
    "nakrętka T M3 do V-slot": "R6b",
    "pierścień N4 Ø7,6/5,3 × 2,5 mm": "N4a",
    "tulejka Al Ø10 × 4 (dystans wspornika)": "R10",
    "tulejka dystansowa 6 mm (N1)": "N1",
    "tulejka mimośrodowa 6 mm (N1)": "N1",
    "wkręt do betonu 7,5×60 (R12)": "R12",
}


def _csv(nazwa):
    with open(ROOT / nazwa, encoding="utf-8") as f:
        wiersze = list(csv.DictReader(f, delimiter=";"))
    for w in wiersze:
        assert None not in w, f"{nazwa}: za dużo pól w wierszu {w}"      # średnik w tekście bez cudzysłowu
    return wiersze


def klucz_normalii(nazwa):
    """'śruba M5×20 ISO 4762 (imbus, łeb walcowy)' -> 'śruba M5×20 ISO 4762'."""
    return re.sub(r"\s*\(.*\)\s*$", "", nazwa).strip()


def zlaczne_modelu(plik=MODEL_1DO1):
    return json.loads(Path(plik).read_text(encoding="utf-8"))["zlaczne"]


def kup_sztuk(n):
    return max(n + ZAPAS_MIN, -(-n * (100 + ZAPAS_PROC) // 100))        # całkowite: ceil(100 × 1,1) = 111


def pozycje_zlacznych(zlaczne=None):
    """Wiersze BOM Z01… dla normalii z modelu 1:1 (sklep Bolt Depot, cena za sztukę albo paczka 100)."""
    zlaczne = zlaczne_modelu() if zlaczne is None else zlaczne
    kat = {w["klucz"]: w for w in _csv("katalog_zlacznych.csv")}
    out, brak = [], []
    def nat(nazwa):                              # M3 przed M10, ×8 przed ×12
        return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", klucz_normalii(nazwa))]
    for nazwa, n in sorted(zlaczne.items(), key=lambda kv: nat(kv[0])):
        if nazwa in POKRYCIE:
            continue
        k = klucz_normalii(nazwa)
        if k not in kat:
            brak.append(k)
            continue
        c = kat[k]
        kup = kup_sztuk(n)
        szt, c100 = float(c["cena_szt_usd"]), float(c["cena_100_usd"])
        paczka = kup <= 100 and c100 <= kup * szt
        out.append({
            "id": f"Z{len(out) + 1:02d}", "kategoria": "złączne", "pozycja": f"{k} – {c['opis_sklepu']}",
            "potrzeba": str(n), "opakowanie_szt": "100" if paczka else "1", "opakowan": "1" if paczka else str(kup),
            "cena_opak_usd": f"{c100 if paczka else szt:.2f}", "status_ceny": "sprawdzona", "sklep": "Bolt Depot",
            "link": c["link"], "sprawdzono": c["sprawdzono"], "zamienniki": "dowolna nierdzewna A2 tej normy",
            "uwagi": f"nr {c['sklep_nr']}; model 1:1: {n} szt., kupić {kup} (+{ZAPAS_PROC} %, min. +{ZAPAS_MIN})"
                     + ("; paczka 100 tańsza niż sztuki" if paczka else ""),
        })
    if brak:
        raise KeyError(f"brak ceny w katalog_zlacznych.csv dla: {', '.join(sorted(set(brak)))}")
    return out


def wczytaj(z_zlacznymi=True):
    wiersze = _csv("bom.csv")
    if z_zlacznymi:
        wiersze += pozycje_zlacznych()
    for w in wiersze:
        w["koszt"] = float(w["cena_opak_usd"]) * int(w["opakowan"])
        assert int(w["opakowan"]) * int(w["opakowanie_szt"]) >= int(w["potrzeba"]), w["id"]
    return wiersze


def braki_pokrycia(wiersze, zlaczne=None):
    """Części modelu 1:1 pokryte pozycją BOM: czy pozycja istnieje i kupujemy co najmniej tyle sztuk."""
    zlaczne = zlaczne_modelu() if zlaczne is None else zlaczne
    po_id = {w["id"]: w for w in wiersze}
    potrzeba = {}
    for nazwa, n in zlaczne.items():
        if nazwa in POKRYCIE:
            potrzeba[POKRYCIE[nazwa]] = potrzeba.get(POKRYCIE[nazwa], 0) + n
    braki = []
    for i, n in sorted(potrzeba.items()):
        w = po_id.get(i)
        if w is None:
            braki.append((i, n, 0))
        elif int(w["opakowan"]) * int(w["opakowanie_szt"]) < n:
            braki.append((i, n, int(w["opakowan"]) * int(w["opakowanie_szt"])))
    return braki


ELEKTRYKA_BEZP = ("E7", "E9", "E10", "E11", "E12", "E13", "E14", "E15", "E16", "E17", "E18")
WYSYLKA = (15.0, 40.0)                 # szacunek – niesprawdzony (koszyki sklepów spoza Amazon Prime)


def stanowisko(wiersze):
    """Cena całego stanowiska: ceny sprawdzone osobno od szacunków. Nie tniemy blokad ani odciągu."""
    def suma(kat, status):
        return sum(w["koszt"] for w in wiersze if w["kategoria"] in kat and
                   (w["status_ceny"] == "sprawdzona") == (status == "s"))
    grupy = [("maszyna (rama, napęd, frezarka z osłoną odciągu, elektronika z blokadami, sonda i czujnik długości, "
              "złączne)", KAT_MASZYNA),
             ("odciąg klasy M/HEPA – kupno DeWalt DWV012", ("odciąg (kupno)",)),
             ("narzędzia montażowe i pomiarowe (T1–T4)", ("narzędzia",)),
             ("ochrona osobista (półmaska P100)", ("bezpieczeństwo",)),
             ("pomocnicze (bloki 1-2-3, balast)", ("pomocnicze",))]
    L = ["## Cena całego stanowiska", "",
         "Ceny **sprawdzone** (odczytane ze sklepu, data w tabeli) oddzielone od **szacunków** (do potwierdzenia "
         "w koszyku). Bez podatku. Odciąg w wariancie kupna – wynajem (X2) tylko na próbę.", "",
         "| składnik | sprawdzone [USD] | szacunki i niejednoznaczne [USD] |", "|---|---:|---:|"]
    s_s = s_z = 0.0
    for opis, kat in grupy:
        a, b = suma(kat, "s"), suma(kat, "z")
        s_s, s_z = s_s + a, s_z + b
        L.append(f"| {opis} | {a:.2f} | {b:.2f} |")
    L += [f"| dostawa (Amazon Prime 0; StepperOnline, metals4uonline, Walmart, McMaster, Kele) | – | "
          f"{WYSYLKA[0]:.0f}–{WYSYLKA[1]:.0f} |",
          "| pomiar pyłu respirabilnego (pompka osobista + cyklon, analiza krzemionki w laboratorium, docs/14) | – | "
          "**NIE WYCENIONE** |",
          f"| **razem** | **{s_s:.2f}** | **{s_z + WYSYLKA[0]:.2f}–{s_z + WYSYLKA[1]:.2f}** |", "",
          f"**Stanowisko: {s_s + s_z + WYSYLKA[0]:.0f}–{s_s + s_z + WYSYLKA[1]:.0f} USD** bez pomiaru pyłu "
          "(usługa higienisty pracy – cena nieznana, wymagana przed pracą u klienta). Ceny są z USA; w UE trzeba "
          "przeliczyć z lokalnych sklepów (napięcie 230 V: K2 i frezarka w wersji 230 V).", ""]
    return L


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
    daty = sorted(w["sprawdzono"] for w in wiersze if w["status_ceny"] == "sprawdzona" and w["sprawdzono"])
    L = [f"# BOM – grawerka do betonu (ceny sprawdzone {daty[0]} – {daty[-1]}, USA)", "",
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
          f"wynajem Home Depot = {s.get('odciąg (wynajem)', 0):.2f} USD/dzień (432 USD/tydzień);",
          f"- **opcja kotwienia** (R11 kątownik na 4 stopki kotwiące, R12 wkręty do betonu; tylko gdy zlecenie "
          f"wymaga – poza ceną maszyny i stanowiska): {s.get(KAT_KOTWIENIE, 0):.2f} USD; 8 × M5×10 + 8 nakrętek T "
          "z modelu 1:1 są w złącznych; młotowiertarka SDS-plus – nie w BOM (docs/15, rozdz. 6).", "",
          ""] + stanowisko(wiersze) + ["## Dlaczego ponad cel", ""]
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
          f"- **elektryka bezpieczeństwa** (K1, K2, START/STOP, PRACA/POMIAR, czujnik prądu odciągu, obudowa: "
          f"{sum(w['koszt'] for w in wiersze if w['id'] in ELEKTRYKA_BEZP):.0f} USD): brak samoczynnego restartu, "
          "frezarka stoi bez odciągu, hamulec Z przy zaniku sieci (docs/13);",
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
