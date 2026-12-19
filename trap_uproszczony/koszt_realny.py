"""Realny koszt trapu S5 (630 mm, 90 kg) – ceny rynkowe z grudnia 2026.

Ceny BRUTTO (z VAT 23 %), dla osoby prywatnej, za ilości z stal_S5/lista_zakupow.csv
i stal_S5/lista_srub.csv. Każda pozycja ma trzy wartości:
  min  – najtańsza znaleziona oferta (często większe opakowanie, odbiór osobisty),
  real – to, co realnie zapłacisz, kupując w 2–3 sklepach,
  max  – zakupy w sklepach detalicznych z cięciem na wymiar.
Źródła to oferty widoczne w wyszukiwarce 19.12.2026 – ceny się zmieniają, sprawdź przed zakupem.

Uruchom:  python3 koszt_realny.py   → stal_S5/koszt_realny.csv i stal_S5/koszt_realny.md
"""
import csv
import os

DATA = "19.12.2026"
VAT = 1.23
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stal_S5")

# (grupa, pozycja, ilość, min, real, max, źródło / wyliczenie)
P = [
    # ---------------- stal ----------------
    ("Stal", "RHS 100×40×2 S355J2H + atest 3.1", "2 sztangi 6 m (51 kg)", 470, 560, 700,
     "atreon.pl 8,08 zł/kg netto (sztanga 25,62 kg = 207 zł netto); +ok. 50 zł za atest 3.1"),
    ("Stal", "RHS 100×40×1,5 S235", "1 sztanga 6 m (19 kg)", 100, 125, 165,
     "3,18 kg/m (stalprofil); 17–22 zł/mb w hurtowniach"),
    ("Stal", "RHS 60×40×3 S235", "1 sztanga 6 m (26 kg)", 90, 120, 160,
     "e-metalzbyt.pl 3 m = 45,12 zł; OLX 3,40–5,00 zł/kg"),
    ("Stal", "Kątownik 40×40×3", "1 sztanga 6 m", 65, 80, 100,
     "sklepmetalzbyt.pl 13,01 zł/m"),
    ("Stal", "Płaskowniki 80×6 / 100×6 / 80×8", "0,45 / 1,05 / 0,3 m (odcinki)", 85, 125, 180,
     "metallco.pl 100×6 26,81 zł/mb; sklepmetalzbyt.pl 80×8 1 m 45,20 zł"),
    ("Stal", "Kątownik 100×100×10", "0,5 m", 50, 60, 95,
     "metallco.pl 95,03 zł/mb + cięcie"),
    ("Stal", "Kątownik 40×40×4 + blacha 3 mm (wysięgniki lamp)", "0,7 m + 0,15 m²", 35, 55, 90,
     "szacunek z cen kg stali w odcinkach"),
    ("Stal", "Rura bezszwowa Ø12×1,5 (tuleje)", "4,5 m", 90, 109, 135,
     "Allegro 3 × 2 m = 108,90 zł; 1 m = 18,00 zł"),
    ("Stal", "Rura bezszwowa Ø18×2,5 (tuleje)", "1,1 m", 75, 125, 150,
     "Allegro 2 m = 124,80 zł; mikstal.com 6 × 1 m = 146,34 zł"),
    ("Stal", "Rura Ø22×5 (dystanse oczek)", "0,1 m", 15, 30, 50,
     "ścinek u tokarza / Allegro"),
    ("Stal", "Siatka cięto-ciągniona 1250×2500", "1 arkusz", 400, 480, 700,
     "Allegro surowa 399 zł (cynk razem z resztą); ocynk ze sklepu do ~700 zł"),
    ("Stal", "Pręt Ø20 h9 – przyrząd do osi zawiasu", "0,4 m", 20, 35, 60,
     "stal srebrna / ciągniona w odcinku"),
    # ---------------- ruchome ----------------
    ("Ruchome", "Sprężyny gazowe 460/200, 2500 N, Ø28", "2 szt.", 180, 360, 460,
     "Allegro Stabilus 2100 N/skok 200/Ø28: 2 szt. 441,50 zł; bez marki od ~90 zł/szt."),
    ("Ruchome", "Zapięcia dźwigniowe ≥ 200 daN", "2 szt.", 50, 90, 150,
     "Allegro, zamki burt przyczep 30–75 zł/szt."),
    ("Ruchome", "Sworznie ISO 2341 B: 5 × Ø20 + 2 × Ø12, podkładki, zawleczki, łańcuszki", "kpl.", 55, 95, 170,
     "Allegro Ø10×60 2,21 zł/szt.; kipp.pl od 6,06 zł netto; Ø20 ~10–20 zł/szt.; max = toczone z C45"),
    # ---------------- złączne ----------------
    ("Złączne", "Śruby zamkowe M8 DIN 603 kl. 8.8 (24 × 160, 10 × 130)", "34 szt.", 45, 80, 130,
     "Allegro M8×160 z nakrętką 50 szt. 57 zł (kl. 4.6); 8.8 ~2–3 zł/szt."),
    ("Złączne", "Nakrętki kołpakowe DIN 986 M8 + samohamowne M8 + podkładki", "24 + 10 + 68", 25, 40, 60,
     "Allegro DIN 986 M8 10 szt. 7,99 zł"),
    ("Złączne", "Śruby M12 kl. 8.8 (60/70/80) + nakrętki samohamowne + 2 podkładki", "38 kpl.", 85, 120, 180,
     "Allegro M12×80 8.8 ocynk 6 szt. 9,98 zł; 50 szt. 105,85 zł"),
    ("Złączne", "M10×30 kl. 8.8 (8) + M5×16 nierdzewne (10) z nakrętkami", "kpl.", 20, 35, 50,
     "ceny katalogowe drobnicy"),
    ("Złączne", "Podkładki DIN 7349 M12 (6), nity 4,8 (8), wkręty 4,8×19 EPDM (70)", "kpl.", 25, 40, 60,
     "e-armet.pl wkręty 4,8×19 EPDM 250 szt. 15,50 zł"),
    # ---------------- ochrona ----------------
    ("Ochrona", "Cynkowanie ogniowe po wierceniu", "~84 kg", 410, 620, 840,
     "arf.pl 3–8 zł/kg netto; kb.pl 5–12 zł/kg brutto; mała partia często ma opłatę minimalną"),
    # ---------------- światła i oznakowanie ----------------
    ("Światła", "Lampy zespolone LED z homologacją E (L + P, z oświetleniem tablicy)", "2 szt.", 90, 170, 320,
     "Allegro / erli.pl / Fristom – pary 12 V z homologacją"),
    ("Światła", "Odblaski trójkątne E", "2 szt.", 6, 15, 30,
     "Allegro Wital 2 szt. 5,90 zł; Fristom 4,95 zł/szt."),
    ("Światła", "Przewód 7-żyłowy ~4 m, dławiki, złączka/wtyczka", "kpl.", 40, 80, 130,
     "0 zł, jeśli przekładasz stare lampy i wiązkę przyczepy"),
    ("Oznakowanie", "Naklejki W024 (4) + taśma ostrzegawcza", "kpl.", 10, 20, 35,
     "tablicebhp.com 2,46 zł/szt.; sklepbhpippoz.pl 1,18 zł/szt."),
    ("Oznakowanie", "Guma EPDM 40 mm (3 m) + profil odbojowy (0,6 m)", "kpl.", 30, 50, 80,
     "taśmy / listwy EPDM 8–15 zł/m"),
    ("Oznakowanie", "Pas z grzechotką 25 mm, LC 400 daN", "1 szt.", 15, 41, 50,
     "mbmega.pl AWTOOLS 14,98 zł; protrailer24.com 41,09 zł"),
    # ---------------- narzędzia, transport ----------------
    ("Narzędzia", "Wiertła Ø8,5 / Ø10,5 / Ø13 / Ø18,5, tarcze, chłodziwo", "kpl.", 60, 130, 250,
     "0 zł, jeśli masz; Ø18,5 z chwytem zredukowanym 50–70 zł"),
    ("Transport", "Dostawa dłużyc 6 m + 4–6 paczek / cięcie w hurtowni", "", 40, 170, 320,
     "marketstal.pl paczka od 25 zł, paleta 180 zł; cięcie w hurtowni 2–5 zł/cięcie"),
]

# Formalności – osobno, bo zależą od tego, czy przyczepa jest już zarejestrowana
FORMALNOSCI = ("Formalności (tylko gdy przyczepa już zarejestrowana)",
               "dodatkowe badanie techniczne + zmiana danych w dowodzie", 100, 150, 250,
               "stawki SKP podniesione w 2025 r.; potwierdź w SKP i wydziale komunikacji")

STARY_SZACUNEK_NETTO = 2290  # stal.py, założone CENY
# pozycje, których stary szacunek nie obejmował (porównanie w tym samym zakresie)
POZA_STARYM = ("Pręt Ø20", "Kątownik 40×40×4", "Lampy", "Odblaski", "Przewód", "Naklejki", "Pas z grzechotką",
               "Wiertła", "Dostawa")


def zl(x):
    return f"{x:,}".replace(",", "\u00a0")


def w_starym_zakresie():
    return [sum(p[i] for p in P if not p[1].startswith(POZA_STARYM)) for i in (3, 4, 5)]


def sumy():
    s = [sum(p[i] for p in P) for i in (3, 4, 5)]
    grupy = {}
    for p in P:
        g = grupy.setdefault(p[0], [0, 0, 0])
        for k in range(3):
            g[k] += p[3 + k]
    return s, grupy


def zapisz():
    s, grupy = sumy()
    with open(os.path.join(OUT, "koszt_realny.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["grupa", "pozycja", "ilość", "min zł brutto", "realnie zł brutto", "max zł brutto", "źródło (" + DATA + ")"])
        for p in P:
            w.writerow(p)
        w.writerow(["RAZEM", "materiał + cynk + transport", "", *s, ""])
        w.writerow(["RAZEM netto", "dla firmy (÷1,23)", "", *[round(x / VAT) for x in s], ""])
        f0 = FORMALNOSCI
        w.writerow([f0[0], f0[1], "", f0[2], f0[3], f0[4], f0[5]])

    z = w_starym_zakresie()
    zn = round(z[1] / VAT)
    L = [f"# Trap S5 – realny koszt (ceny z {DATA})", "",
         f"**Realnie ok. {zl(s[1])} zł brutto** (od {zl(s[0])} do {zl(s[2])} zł) za materiał, cynkowanie, światła,"
         " drobnicę, narzędzia i dostawę. Bez robocizny – budujesz sam.", "",
         f"Porównanie z szacunkiem w `stal.py` (założone ceny) w tym samym zakresie – stal, siatka, cynk, sprężyny,"
         f" drobnica, bez świateł, narzędzi i transportu: było {STARY_SZACUNEK_NETTO} zł netto, realnie"
         f" {zl(zn)} zł netto ({zl(z[1])} zł brutto), czyli o {round(100 * (zn / STARY_SZACUNEK_NETTO - 1))} % więcej.", "",
         "## Po grupach", "", "| grupa | min | realnie | max |", "|---|---:|---:|---:|"]
    for g, v in grupy.items():
        L.append(f"| {g} | {v[0]} | **{v[1]}** | {v[2]} |")
    L += [f"| **RAZEM brutto** | {s[0]} | **{s[1]}** | {s[2]} |",
          f"| RAZEM netto (firma) | {round(s[0] / VAT)} | {round(s[1] / VAT)} | {round(s[2] / VAT)} |", "",
          f"Osobno: {FORMALNOSCI[0].lower()} – {FORMALNOSCI[1]}: ok. {FORMALNOSCI[3]} zł"
          f" ({FORMALNOSCI[2]}–{FORMALNOSCI[4]} zł; {FORMALNOSCI[5]}).", "",
          "## Pozycje", "", "| pozycja | ilość | min | realnie | max | źródło |", "|---|---|---:|---:|---:|---|"]
    for p in P:
        L.append(f"| {p[1]} | {p[2]} | {p[3]} | **{p[4]}** | {p[5]} | {p[6]} |")
    L += ["", "## Co najbardziej zmienia cenę", "",
          "- **Cynkowanie** (~620 zł) to największa pojedyncza pozycja. Zamiast cynku: podkład epoksydowy + farba"
          " ok. 150–250 zł, ale co 2–3 lata poprawki.",
          "- **Sprężyny**: markowe (Stabilus, Bansbach, Suspa) ok. 180 zł/szt., bez marki ok. 90 zł/szt."
          " Tanie szybciej tracą siłę na mrozie – trap zacznie opadać.",
          "- **Siatka**: surowa i cynkowana razem z resztą jest tańsza niż kupiona ocynkowana.",
          "- **S355 z atestem 3.1** dla rur jezdnych to ok. +100 zł względem S235 – nie oszczędzaj tu"
          " (bez atestu: RHS 100×40×3 S235, +20 kg).",
          "- **Światła**: jeśli przełożysz lampy i wiązkę z przyczepy, odpada ok. 250 zł.",
          "- **Narzędzia i transport**: odbiór osobisty z cięciem w hurtowni na ≤ 2,5 m i własne wiertła"
          " to ok. −250 zł.", "",
          "## Sworznie ze sklepu (ISO 2341 B, stal automatowa)", "",
          "Sworznie z katalogu są ze stali automatowej (125–245 HV), a lista podaje C45 / 8.8. Wytężenie z"
          " `obliczenia.csv` dla stali automatowej (Rm ≈ 400 MPa): Ø20 zginanie 85 MPa → ok. 0,35, Ø12 ścinanie"
          " 10,9 kN → ok. 0,50. Zwykłe sworznie ze sklepu wystarczą, ale C45 ma większy zapas na zużycie.", "",
          "## Robocizna (gdy zlecasz)", "",
          "Sam: ok. 30–40 h (82 otwory, 68 tulei do ucięcia, 79 złączy). Warsztat ślusarski przy 80–120 zł/h:"
          " ok. 2 500–4 500 zł do kosztu materiału.", "",
          "Ceny pochodzą z ofert widocznych w wyszukiwarce i mogą się zmienić. Wpisz własne do `koszt_realny.py`"
          " i uruchom ponownie."]
    with open(os.path.join(OUT, "koszt_realny.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    return s


if __name__ == "__main__":
    s = zapisz()
    print(f"min {s[0]} / realnie {s[1]} / max {s[2]} zł brutto")
