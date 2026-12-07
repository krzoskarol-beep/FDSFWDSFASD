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
    """Skąd pochodzi ten dokument: commit, data i bieżąca liczba testów pytest (nie wpisywane ręcznie)."""
    import subprocess
    from datetime import date
    try:
        h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True,
                           text=True, timeout=10).stdout.strip() or "brak gita"
    except Exception:
        h = "brak gita"
    n = _liczba_testow_pytest()
    return (f"> Wygenerowano {date.today().isoformat()} na bazie commita `{h}`; testów pytest w `tests/`: {n} "
            "(zebrane przez pytest, jak README; docs/19 podaje stan ze swojego dnia).\n")


WIDOKI = [("calosc", "całość – rama, brama, wózek X, oś Z, skrzynka elektroniki i przewody"),
          ("naroznik_y", "narożnik przedni: silnik Y, sprzęgło, KP08, uchwyt N8 pod płytą, stopka M10"),
          ("wozek_y", "wózek Y: płyta, kółka V z tulejkami mimośrodowymi, nakrętka Y na kątowniku, krańcówka Y"),
          ("wozek_x", "wózek X: jarzmo (płytki + kątowniki k1/k2), nakrętka X na kątowniku, kółka X, krańcówka X"),
          ("os_z", "oś Z: stół SFU1605, silnik Z, uchwyt frezarki, krańcówka Z i zderzak, osłona i króciec odciągu"),
          ("elektronika", "jednostka centralna: puszka ABS 300×200×130, SKR Pico, zasilacz LRS-150-24, K1/K2 na "
                          "szynie DIN, START/STOP/SA1, IoT Relay, dławnice"),
          ("okablowanie", "okablowanie: trasy przewodów silników, krańcówek, sondy i frezarki")]

USTALENIA = [
    ("Śruba Y", "930 mm (nie 940): 12 mm w sprzęgle 5–8, 3 mm za tylnym KP08; sprzęgło 8,5 mm od czoła silnika."),
    ("Śruba X", "685 mm (nie 720): KFL08 na lewej płycie, sprzęgło X wewnątrz prawej płyty."),
    ("Kątowniki nakrętek", "nakrętka Y i X na kątownikach z R4 (rysunki katownik_nakretki_Y/X); kołnierz nakrętki X "
     "na zewnętrznej (+X) stronie półki F przyciętej do 24 mm; 4 × M3 na PCD 16."),
    ("Płyta narożna", "100 × 57,5 mm (było 75): wewnętrzna krawędź w licu poprzeczki. Przy Y max dolne koło Y "
     "wjeżdżało 2,8 mm w płytę – reguła „koło–płyta” była dozwolona dla płyty wózka i maskowała płytę narożną "
     "(teraz „koło–płyta_wozka”). Wykryte kontrolą 1:1 w położeniach skrajnych."),
    ("Krańcówki", "Y: na zewn. ścianie płyty wózka Y, tył-dół, na podkładce 6,35 mm (ścinek R3), rolka na ucho "
     "tylnego KP08. X: na wsporniku z pasa R4 przy prawej płycie, rolka na półkę F kątownika nakrętki X. Z: na "
     "górnym bloku stołu Z, zderzak na wózku Z, zadziała przy Z = Z_BAZA."),
    ("Śruby stołu Z", "M5 ISO 10642 (łeb stożkowy) wpuszczone od strony toru X – łeb walcowy był 0,75 mm od toru 2080 "
     "(test ruchu 1:1, drewno); otwory trasowane z części i fazowane 90° do Ø11,6."),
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
    ("Wąż odciągu", "z króćca w górę jako sztywna obwiednia w modelu 1:1 (wchodzi do testu ruchu). Przewody "
     "elektryczne dalej tylko statycznie – są giętkie, ich zwis w ruchu poza modelem."),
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
    for k, opis in WIDOKI:
        a(f"**{opis}**\n")
        a(f"![{k}](img/model_1do1_{k}.jpg)\n")
    a("## Ustalenia z modelu 1:1 (obliczone na modelu)\n")
    a("| co | ustalenie |")
    a("|---|---|")
    ust = list(USTALENIA)
    if nazwa == "drewno":
        ust.append(("Wspornik stopki środkowej", "4 mm dystanse Al Ø10 między wspornikiem a szyną (końcówka śruby "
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
        a(f"| {t['nazwa']} | {t['od']} | {t['do']} | {t['bom']} | {t['trasa']} | {_f(t['dl_max_m'], 2)} | "
          f"{_f(t['dl_ciecia_m'], 2)} |")
    a("")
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
