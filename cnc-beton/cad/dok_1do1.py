"""Dokument modelu 1:1 (docs/12 beton, docs/13 drewno) z cad/out/model_1do1.json i raportu kolizji w ruchu.

Uruchom po `cad/szczegoly.py` (i opcjonalnie po teście ruchu w Blenderze):
    python cad/dok_1do1.py beton
    python cad/dok_1do1.py drewno
Wszystkie liczby w tabelach pochodzą z modelu (symulacja/obliczenie), nie z pomiaru na maszynie.
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

BETON = Path(__file__).resolve().parents[1]
REPO = BETON.parent

def _liczba_testow_pytest() -> int:
    """Liczba zebranych testów pytest (z parametrizacją) – jak README i test_raporty."""
    import re
    import subprocess
    import sys
    w = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "tests"],
                       cwd=BETON, capture_output=True, text=True, timeout=300)
    m = re.search(r"(\d+) tests collected", w.stdout)
    return int(m.group(1)) if m else 0


def _stempel() -> str:
    """Skąd pochodzi ten dokument i bieżąca liczba testów pytest (nie wpisywane ręcznie). Bez hasha commita i daty:
    CI generuje plik ponownie i porównuje z repozytorium – hash zatwierdzonego pliku to zawsze commit poprzedni,
    a data zmienia się co dzień, więc kontrola zgodności nie mogłaby przejść (CI 652582c)."""
    n = _liczba_testow_pytest()
    return (f"> Wygenerowano z bieżącego stanu repozytorium (`python cad/dok_1do1.py`); testów pytest w `tests/`: "
            f"{n} (zebrane przez pytest, jak README; docs/19 podaje stan ze swojego dnia).\n")


WIDOKI = [("calosc", "całość – rama, brama, wózek X, oś Z, skrzynka elektroniki i przewody"),
          ("naroznik_y", "narożnik przedni: silnik Y, sprzęgło, KP08, uchwyt N8 pod płytą, stopka M10"),
          ("wozek_y", "wózek Y: płyta, kółka V z tulejkami mimośrodowymi, nakrętka Y na kątowniku, krańcówka Y"),
          ("wozek_x", "wózek X: jarzmo (płytki + kątowniki k1/k2), nakrętka X na kątowniku, kółka X, krańcówka X"),
          ("os_z", "oś Z: stół SFU1605, silnik Z, uchwyt frezarki, krańcówka Z i zderzak, osłona i króciec odciągu"),
          ("elektronika", "jednostka centralna: puszka ABS 300×200×130, SKR Pico, zasilacz LRS-150-24, K1/K2 na "
                          "szynie DIN, START/STOP/SA1, IoT Relay, dławnice"),
          ("okablowanie", "okablowanie: trasy przewodów silników, krańcówek, sondy i frezarki")]

WIDOKI_BETON = [("prowadniki", "prowadniki kablowe 15×30 R38: łańcuch Y na posadzce przy prawej szynie, łańcuch X "
                 "na korytku za belką, wsporniki z płaskownika i płytka na jarzmie, wiązki w łańcuchach")]

USTALENIA = [
    ("Śruba Y", "930 mm (nie 940): 12 mm w sprzęgle 5–8, 3 mm za tylnym KP08; sprzęgło 8,5 mm od czoła silnika."),
    ("Śruba X", "685 mm (nie 720): KFL08 na lewej płycie, sprzęgło X wewnątrz prawej płyty."),
    ("Bloki N4", "Trzy bloki 34 × 33 × 12 na jarzmie X i kątownikach Y. Pod nakrętki M5 po jednym "
     "pierścieniu 7,6 × 5,3 × 2,5 mm. Potwierdzić docisk i utrzymanie nakrętek w gniazdach na prototypie."),
    ("Mocowanie przy szynach", "Łby stożkowe M5 kątowników Y i stołu Z wpuszczone o 1,3 mm. "
     "Dystanse wsporników 5 mm, złożone z tulejki R10 i podkładki M5 na śrubę M3."),
    ("Płyta narożna", "100 × 57,5 mm (było 75): wewnętrzna krawędź w licu poprzeczki. Przy Y max dolne koło Y "
     "wjeżdżało 2,8 mm w płytę – reguła „koło–płyta” była dozwolona dla płyty wózka i maskowała płytę narożną "
     "(teraz „koło–płyta_wozka”). Wykryte kontrolą 1:1 w położeniach skrajnych."),
    ("Krańcówki", "Y: na zewn. ścianie płyty wózka Y, tył-dół, na podkładce 6,35 mm (ścinek R3), rolka na ucho "
     "tylnego KP08. X: na wsporniku z pasa R4 przy prawej płycie, rolka na blok nakrętki X. Z: na "
     "górnym bloku stołu Z, zderzak na wózku Z, zadziała przy Z = Z_BAZA."),
    ("Śruby stołu Z", "M5 ISO 10642 (łeb stożkowy) wpuszczone od strony toru X – łeb walcowy był 0,75 mm od toru 2080 "
     "(test ruchu 1:1, drewno); otwory trasowane z części i fazowane 90° do Ø13,8."),
    ("Kółka dolne Y", "śruby z łbem grzybkowym ISO 7380 (łeb walcowy wchodził pod krańcówkę)."),
    ("Króciec odciągu", "z kolankiem – prosty przecinał pierścień obejmy (1,6 mm)."),
    ("Przewód E6", "trasy z modelu w 8 położeniach skrajnych (+15 % i 0,3 m na zakończenia) – patrz tabela przewodów; "
     "jedna szpula 50 ft (15,24 m) nie wystarcza."),
    ("Nakrętka antyluzowa", "korpus Ø13 wg ofert; gwinty M3 na PCD 16 zostawiają ~0 mm ścianki do otworu Ø13,5 – "
     "zmierzyć nakrętkę po dostawie, potem trasować otwory (największe ryzyko geometrii)."),
    ("Skrzynka (E14)", "300×200×130 z szyną DIN: K1 (E7) + LADN11 (E17), K2 (E9), START/STOP (E10), SA1 (E11), "
     "Q1 (E13), F1/F2 i listwa (E15) – układ z docs/13 sprawdzony kontrolą montażową. Poprzednia puszka "
     "250×180×110 bez K1/K2 była nieaktualna względem BOM i została zastąpiona."),
    ("Balast", "worki 25 lb przewieszone przez poprzeczki na zewnątrz ramy, w X między stopkami kotwiącymi. "
     "Worek na środku poprzeczki wchodził we frezarkę (przód) i w tor X (tył) przy skrajnym Y – kolizję wykrył "
     "model po dodaniu balastu do złożenia; prześwity liczy geometria.balast_bilans."),
    ("Akcesoria i posadzka w 1:1", "czujnik długości (z mikrołącznikiem BL), podkładka, wzorzec poślizgu, "
     "posadzka i balast są w złożeniu 1:1 (przez cad/model.py zloz). Test ruchu ma klatki sondy rozłożonej "
     "w dotyku (frez Z 15, stopka na posadzce), nie tylko w przejeździe Z 20."),
    ("Przewody ruchome", "zamiast masztu z balanserami (commit 5c0cda8) dwa prowadniki kablowe 15×30 R38 "
     "(rozdz. „Prowadniki kablowe”): wiązka głowicy w łańcuchu X, wszystkie przewody bramy w łańcuchu Y. Łańcuch "
     "jest bryłą 1:1 w każdym położeniu (odcinek górny, łuk 180°, odcinek dolny), trasy przewodów biegną w jego "
     "wnętrzu i są sprawdzane z częściami w położeniu odniesienia i w 8 skrajnych. Wąż odciągu nie jest częścią "
     "modelu (osłona z króćcem zostaje; odkurzacz i blokada prądowa odciągu bez zmian)."),
]


def _f(v, n=1):
    return f"{v:.{n}f}".replace(".", ",")


def _wynik_ruchu(sciezka: Path):
    if not sciezka.exists():
        return None
    for w in sciezka.read_text(encoding="utf-8").splitlines():
        if w.startswith("**Wynik:"):
            return w
    return None


def _prowadniki(a, d):
    """Rozdział „Prowadniki kablowe” (beton): wymiary łańcuchów z geometria.py, zapełnienie z przewodów modelu."""
    import math
    sys.path.insert(0, str(BETON))
    import geometria as G
    import parametry as P
    kp = d.get("kolizje_przewodow", [])
    a("## Prowadniki kablowe (łańcuchy)\n")
    a(f"Dwa łańcuchy {P.PROWADNIK_WEW[0]:g} × {P.PROWADNIK_WEW[1]:g} R{P.PROWADNIK_R:g} (R13, wnętrze wysokość × "
      f"szerokość; zewn. {P.PROWADNIK_ZEW[0]:g} × {P.PROWADNIK_ZEW[1]:g}). Każdy w modelu: odcinek górny przy końcu "
      "ruchomym, łuk 180°, odcinek dolny przy końcu stałym; łuk przesuwa się o połowę ruchu końca. Maszt z "
      "balanserami i wąż odciągu usunięto z projektu 2026-12-07 (ostatnia wersja z masztem: commit 5c0cda8).\n")
    pola = {"X": [], "Y": []}
    for t in d["przewody"]:
        for k in pola:
            if f"łańcuch {k}" in t["trasa"] or (k == "Y" and "łańcuch X i Y" in t["trasa"]):
                pola[k].append(t)
    wew = P.PROWADNIK_WEW[0] * P.PROWADNIK_WEW[1]
    lx = G.PROW_X_L + math.pi * G.PROW_R
    ly = G.PROW_Y_L + math.pi * G.PROW_R
    a("| łańcuch | gdzie | koniec ruchomy | koniec stały | długość między złączami [mm] | przewodów | "
      "przekrój przewodów [mm²] | zapełnienie wnętrza |")
    a("|---|---|---|---|---:|---:|---:|---:|")
    for k, gdzie, ruch, stal, dl in (
            ("X", f"za belką, na korytku z kątownika 2\" (R4c) między płytami wózków Y, Z {_f(G.PROW_X_ZD, 1)}–"
                  f"{_f(G.PROW_X_ZG + G.PROW_H, 1)}", "płytka na jarzmie wózka X (2 × M4 kątownika k2)",
             "korytko, X −19 (środek ruchu końca)", lx),
            ("Y", f"na posadzce przy prawej szynie, X {G.PROW_Y_X[0]:g}–{G.PROW_Y_X[1]:g} (poza stopkami narożnymi)",
             "wspornik gięty na zewn. ścianie płyty wózka Y R (R14, 2 × M5)",
             "wspornik gięty w rowku szyny Y R (R14, 2 × M3 + nakrętki T R6b, dystanse R10)", ly)):
        s = sum(math.pi * t["r"] ** 2 for t in pola[k])
        a(f"| {k} | {gdzie} | {ruch} | {stal} | {dl:.0f} | {len(pola[k])} | {s:.0f} | {100 * s / wew:.0f} % |")
    a("")
    s_y = sum(math.pi * t["r"] ** 2 for t in pola["Y"])
    a(f"- dlaczego 15 × 30, a nie 10 × 15: w łańcuchu Y jest {len(pola['Y'])} przewodów o łącznym przekroju "
      f"{s_y:.0f} mm² – więcej niż całe wnętrze 10 × 15 (150 mm²); przy 15 × 30 zapełnienie "
      f"{100 * s_y / wew:.0f} %. Wiązka Y leży w dwóch warstwach (zewnętrzna: frezarka i głowica + silnik X; "
      "wewnętrzna: krańcówki X, Y R, Y L), żeby ominąć łby śrub języków złączy.")
    a("- przewód frezarki 230 V leży w obu łańcuchach obok E6 (E6 – przewód ekranowany). Przegroda "
      "w łańcuchu (separator) – w ofertach nie ma; potrzeba wg oceny elektryka – **NIEZWERYFIKOWANE**.")
    a(f"- promień R{P.PROWADNIK_R:g} przyjęto jako promień osi łańcucha; czy oferta podaje promień osi czy "
      "wewnętrzny – **NIEZWERYFIKOWANE** (gdy to promień wewnętrzny, odstęp odcinków rośnie o wysokość ogniwa, ~19 mm: sprawdzić przed wierceniem "
      "wsporników).")
    a("- R38 to mniej niż 7,5 × Ø przewodu frezarki (typowe minimum dla przewodów do pracy w łańcuchu) – "
      "trwałość przewodu przy zginaniu **NIEZWERYFIKOWANE**; przewód frezarki nie jest przewodem do łańcuchów.")
    a("- wymiary i otwory końcówek (złączy) są w modelu bryłą zastępczą (korpus "
      f"{P.PROWADNIK_ZLACZE[0]:g} mm, język {P.PROWADNIK_ZLACZE[1]:g} mm, 2 × M4 ± 16 mm) – **NIEZWERYFIKOWANE**; "
      "otwory wsporników trasować z końcówki po dostawie.")
    a("- odcinek górny łańcucha X wisi nad korytkiem bez podparcia na długości do ~240 mm (łańcuch samonośny) – "
      "ugięcie **NIEZWERYFIKOWANE**; korytko nie ma tylnej burty (łańcuch prowadzony tylko spodem).")
    a(f"- kontrola przewodów (odcinek po odcinku: objętość wspólna z częścią > 0,5 mm³; pomijane tylko złącze na "
      f"początku i dławnica / gniazdo na końcu): **{len(kp)}** przenikań w "
      f"położeniu odniesienia i w {d.get('polozenia_skrajne', 0)} położeniach skrajnych")
    for k in kp:
        a(f"  - PRZENIKA: {k}")
    a("")


def dokument(nazwa: str) -> tuple[Path, str]:
    root = BETON if nazwa == "beton" else REPO / "cnc-drewno"
    d = json.loads((root / "cad" / "out" / "model_1do1.json").read_text(encoding="utf-8"))
    nr = "12" if nazwa == "beton" else "13"
    L = []
    a = L.append
    a(f"# Model 1:1 – {'grawerka do betonu' if nazwa == 'beton' else 'wersja drewno'} (generowane: "
      f"`make szczegoly`)\n")
    a(_stempel())
    a("Model szczegółowy zbudowany z modelu uproszczonego (`cad/model.py`) i rysunków płaskich (`cad/plaskie.py`): "
      "każda płyta ma otwory z rysunku DXF, każde połączenie ma śrubę o długości z typoszeregu ISO (dobraną do grubości "
      "pakietu i długości gwintu), podkładki i nakrętki, części kupne mają wymiary z ofert. Skrzynka elektroniki i "
      "przewody z trasami. **To model i symulacja – nie pomiar na maszynie.** Wymiary części kupnych do sprawdzenia "
      "suwmiarką po dostawie (docs/07 drewno, docs/06 beton).\n")
    nkr = sum(k["ok"] for k in d["krancowki"])
    sk = d.get("kolizje_skrajne", [])
    a("## Wynik\n")
    a(f"- detale: **{d['liczba_detali']}** (+ {len(d['przewody'])} przewodów), drobne złączne i kupne: "
      f"**{sum(d['zlaczne'].values())} szt.**")
    a(f"- kolizje montażowe (objętość wspólna > 1 mm³, także każda śruba): **{len(d['kolizje_montazowe'])}** w położeniu "
      f"odniesienia {tuple(d['polozenie_odniesienia'])} i **{len(sk)}** w {d.get('polozenia_skrajne', 0)} położeniach "
      "skrajnych (narożniki okna × Z dół / Z bazowania)")
    a(f"- krańcówki: **{nkr}/{len(d['krancowki'])}** – w położeniu bazowania nic nie dotyka rolki, po nadjeździe 3 mm "
      "rolka styka się z celem")
    a(f"- przewód E6: potrzeba **{_f(d['e6_potrzeba_m'], 2)} m** do cięcia, w BOM {_f(d['e6_w_bom_m'], 2)} m "
      f"= {d['e6_w_bom_m'] / 15.24:.0f} × szpula 50 ft "
      f"({'wystarcza' if d['e6_potrzeba_m'] <= d['e6_w_bom_m'] else 'NIE WYSTARCZA'}; jedna szpula 15,24 m – za mało)")
    rap = root / "cad" / "out" / "kolizje_blender_1do1.md"
    w = _wynik_ruchu(rap)
    a(f"- test kolizji w ruchu (Blender, model 1:1): {w.replace('**Wynik: ', '**') if w else 'nie uruchomiony'}"
      + (" – [raport](../cad/out/kolizje_blender_1do1.md)" if w else ""))
    a("")
    a("Pliki: `cad/out/grawerka_1do1.step.zip` (STEP, kolory części), `cad/out/blender_1do1/model_1do1.blend` "
      "(Blender: kolekcje wg zespołów, materiały PBR, w każdym obiekcie właściwości `bom`, `opis`, `material`, "
      "`zespol`, `sztuki`), `cad/out/model_1do1.json` (pełne zestawienie).\n")
    a("## Widoki\n")
    for k, opis in WIDOKI + (WIDOKI_BETON if nazwa == "beton" else []):
        a(f"**{opis}**\n")
        a(f"![{k}](img/model_1do1_{k}.jpg)\n")
    a("## Ustalenia z modelu 1:1 (obliczone na modelu)\n")
    a("| co | ustalenie |")
    a("|---|---|")
    ust = list(USTALENIA)
    if nazwa == "drewno":
        ust.append(("Wspornik stopki środkowej", "5 mm (tulejka Al 4 mm i podkładka M5 1 mm) Ø10 między wspornikiem a szyną (końcówka śruby "
                    "kółka dolnego trafiała we wspornik); śruba wspornika o grubość dystansu dłuższa. Pion wspornika do Z 70 (było 73): "
                    "płyta wózka X przechodziła 0,5 mm od jego krawędzi (test ruchu 1:1)."))
    for k, v in ust:
        a(f"| {k} | {v} |")
    a("")
    for k, v in d.get("uwagi", []):
        a(f"- **{k}**: {v}")
    a("")
    a("## Jednostka centralna (elektronika)\n")
    a("Puszka ABS 300×200×130 (E14) przy narożniku przednim prawym; w środku SKR Pico (grblHAL), zasilacz "
      "LRS-150-24, stycznik K1 z blokiem LADN11 i przekaźnik zaniku sieci K2 na szynie DIN, listwa zaciskowa, "
      "bezpieczniki F1/F2, gniazdo Q1 z wyłącznikiem głównym; na pokrywie E-stop, START, STOP i przełącznik "
      "PRACA/POMIAR; przekaźnik IoT Relay (frezarka – gniazdo normally OFF) na zewnątrz przy puszce, dławnice "
      "PG7 w ściance. Układ i sekwencje: docs/13 (beton).\n")
    a("| element | materiał | BOM | opis |")
    a("|---|---|---|---|")
    for c in d["czesci"]:
        if c["zespol"] == "elektronika":
            a(f"| {c['nazwa']} | {c['material']} | {c['bom']} | {c['opis']} |")
    a("")
    a("## Okablowanie\n")
    a("Długość z modelu = najdłuższa trasa w 8 położeniach skrajnych; do cięcia = ×1,15 + 0,3 m.\n")
    a("| przewód | od | do | BOM | trasa | z modelu [m] | do cięcia [m] |")
    a("|---|---|---|---|---|---:|---:|")
    for t in d["przewody"]:
        if t.get("rodzaj", "przewod") != "przewod":
            continue
        a(f"| {t['nazwa']} | {t['od']} | {t['do']} | {t['bom']} | {t['trasa']} | {_f(t['dl_max_m'], 2)} | "
          f"{_f(t['dl_ciecia_m'], 2)} |")
    a("")
    if nazwa == "beton" and any(c["nazwa"].startswith("prowadnik") for c in d["czesci"]):
        _prowadniki(a, d)
    a("## Krańcówki (test na modelu)\n")
    a("| krańcówka | oś | styk w bazie | styk po nadjeździe 3 mm | wynik |")
    a("|---|---|---|---|---|")
    for k in d["krancowki"]:
        a(f"| {k['krancowka']} | {k['os']} | {', '.join(k['styk_w_bazie']) or '–'} | "
          f"{', '.join(k['styk_po_nadjezdzie']) or '–'} | {'OK' if k['ok'] else 'BŁĄD'} |")
    a("")
    a("## Złączne i drobne kupne (z modelu – każda sztuka ma bryłę)\n")
    a("| pozycja | szt. |")
    a("|---|---:|")
    for k, v in sorted(d["zlaczne"].items()):
        a(f"| {k} | {v} |")
    a("")
    a("## Części i materiały\n")
    po = defaultdict(list)
    for c in d["czesci"]:
        po[c["zespol"]].append(c)
    for zesp, cz in po.items():
        a(f"### {zesp} ({len(cz)})\n")
        a("| detal | materiał | BOM | opis |")
        a("|---|---|---|---|")
        for c in cz:
            a(f"| {c['nazwa']} | {c['material']} | {c['bom']} | {c['opis']} |")
        a("")
    tekst = "\n".join(L).rstrip() + "\n"
    tekst = re.sub(r"\n{3,}", "\n\n", tekst)
    plik = root / "docs" / f"{nr}_model_1do1.md"
    return plik, tekst


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    for n in argv or ["beton", "drewno"]:
        plik, tekst = dokument(n)
        plik.write_text(tekst, encoding="utf-8")
        print(f"zapisano {plik}")


if __name__ == "__main__":
    main()
