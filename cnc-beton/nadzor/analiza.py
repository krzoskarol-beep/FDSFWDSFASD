"""Analiza dziennika PO zadaniu – tu (i tylko tu) może pomóc model językowy.

`podsumowanie` i `propozycje` są deterministyczne. `prompt_dla_ai` składa tekst dla modelu
językowego (Claude albo inny) – model dostaje liczby z dziennika i może jedynie PROPONOWAĆ zmiany
parametrów CAM / obsługi. Każda propozycja wymaga zatwierdzenia człowieka; nic nie trafia do
sterownika ani do `parametry.py` automatycznie.
"""
from __future__ import annotations

import json
import statistics


def podsumowanie(wynik, ust, posuw_programu=None):
    pr = wynik.probki
    skraw = [p for p in pr if p[1] == "Run" and p[4] is not None and p[4] < -0.2 and p[5]
             and p[5] < 0.95 * ust.szybki]
    dt = [b[0] - a[0] for a, b in zip(pr, pr[1:])]
    krok = statistics.median(dt) if dt else 0.0
    u_est = []
    for t, _, x, y, z, f, ov, moc, sila in skraw:
        mrr = ust.d_narz * (-z) * f / 60.0
        if mrr > 0:
            u_est.append(max(0.0, moc - ust.p_jalowy) * ust.sprawnosc / mrr)
    typy = {}
    for e in wynik.zdarzenia:
        typy[e["typ"]] = typy.get(e["typ"], 0) + 1
    return {
        "koniec": wynik.koniec,
        "czas_s": round(getattr(wynik, "czas", 0.0) or (pr[-1][0] if pr else 0.0), 1),
        "czas_skrawania_s": round(len(skraw) * krok, 1),
        "sila_maks_N": round(max((p[8] for p in skraw), default=0.0), 1),
        "czas_ponad_F_dop_s": round(sum(krok for p in skraw if p[8] > ust.f_dop), 2),
        "F_dop_N": round(ust.f_dop, 1),
        "nadpisanie_mediana_proc": statistics.median([p[6] for p in skraw]) if skraw else 100,
        "nadpisanie_min_proc": min((p[6] for p in skraw), default=100),
        "u_mediana_J_mm3": round(statistics.median(u_est), 3) if u_est else None,
        "posuw_programu": posuw_programu,
        "zdarzenia": typy,
        "lista_zdarzen": [f"{e['t']:.1f} s {e['typ']}: {e['opis']}" for e in wynik.zdarzenia],
    }


def propozycje(pods):
    """Deterministyczne wnioski – każda do zatwierdzenia przez człowieka."""
    p = []
    ov = pods["nadpisanie_mediana_proc"]
    if pods["posuw_programu"] and ov < 100:
        nowy = int(pods["posuw_programu"] * ov / 100 // 50 * 50)
        p.append(f"CAM: posuw dla tego materiału {nowy} mm/min zamiast {pods['posuw_programu']:g} "
                 f"(nadzór trzymał {ov:g} % przez większość skrawania).")
    if pods["u_mediana_J_mm3"]:
        p.append(f"Pomiar: energia skrawania u ≈ {pods['u_mediana_J_mm3']:.3f} J/mm³ z dziennika – wpisać do "
                 "parametrów tego materiału i przeliczyć obliczenia (`make wszystko`).")
    if pods["czas_ponad_F_dop_s"] > 1.0:
        p.append(f"Siła ponad F_dop przez {pods['czas_ponad_F_dop_s']:g} s – zacząć od niższego posuwu "
                 "albo mniejszej głębokości przejazdu.")
    if pods["koniec"] == "wstrzymane":
        p.append("Zadanie wstrzymane przez nadzór – obejrzeć frez i materiał przed `~` (wznowieniem).")
    return p


def prompt_dla_ai(pods, props, kontekst="", maszyna="małej frezarki CNC do drewna"):
    return (
        f"Jesteś asystentem operatora {maszyna} (grblHAL). Poniżej podsumowanie dziennika "
        "jednego zadania i wnioski reguł deterministycznych. Zaproponuj zmiany parametrów CAM (posuw, głębokość, "
        "obroty, kolejność przejść) albo czynności obsługowe. Zasady: (1) tylko propozycje – nie wydajesz "
        "poleceń maszynie; (2) nie proponujesz wyłączania E-stopu, osłony, odciągu, blokad sondy ani limitu "
        "głębokości; (3) każda liczba musi wynikać z danych poniżej albo być oznaczona jako założenie; "
        "(4) jeśli dane nie wystarczają, napisz jaki pomiar wykonać.\n\n"
        f"Kontekst maszyny: {kontekst}\n\n"
        f"Podsumowanie (JSON):\n{json.dumps(pods, ensure_ascii=False, indent=1)}\n\n"
        "Wnioski reguł:\n" + "\n".join(f"- {x}" for x in props) + "\n"
    )


def statystyki_serwisowe(wynik, skok_z=100.0):
    """Zużycie z jednego zadania: czas, droga Z i cykle sprężyny przeciwwagi (docs/17).

    Pełny cykl sprężyny = wysunięcie i powrót o pełny skok, czyli droga 2 × skok_z. Droga pochodzi
    z raportów stanu nadzoru (`Wynik.droga_z_mm`); dla starszych wyników liczymy ją z próbek."""
    droga = getattr(wynik, "droga_z_mm", 0.0)
    if not droga and getattr(wynik, "probki", None):
        droga = sum(abs(b[4] - a[4]) for a, b in zip(wynik.probki, wynik.probki[1:])
                    if a[4] is not None and b[4] is not None)
    return {"czas_s": round(getattr(wynik, "czas", 0.0) or 0.0, 1), "droga_z_mm": round(droga, 2),
            "cykle_sprezyny": round(droga / (2 * skok_z), 4) if skok_z > 0 else 0.0}


def aktualizuj_licznik(sciezka, wynik, skok_z=100.0):
    """Skumulowany licznik serwisu (format alcnc-serwis/1): zadania, czas, droga Z, cykle sprężyny.

    docs/17: wymiana sprężyny po 3000 pełnych cyklach – bez tego pliku nie ma z czego ich liczyć."""
    licz = {"format": "alcnc-serwis/1", "zadania": 0, "czas_s": 0.0, "droga_z_mm": 0.0, "cykle_sprezyny": 0.0}
    try:
        with open(sciezka, encoding="utf-8") as f:
            stary = json.load(f)
        if stary.get("format") == "alcnc-serwis/1":
            licz.update({k: stary.get(k, licz[k]) for k in licz if k != "format"})
    except (ValueError, OSError):
        pass
    s = statystyki_serwisowe(wynik, skok_z)
    licz["zadania"] += 1
    for k in ("czas_s", "droga_z_mm", "cykle_sprezyny"):
        licz[k] = round(licz[k] + s[k], 4)
    with open(sciezka, "w", encoding="utf-8") as f:
        f.write(json.dumps(licz, indent=1, ensure_ascii=False))
    return licz


def zapisz_dziennik(wynik, sciezka):
    with open(sciezka, "w", encoding="utf-8") as f:
        f.write(json.dumps({"rodzaj": "wynik", "koniec": wynik.koniec,
                            **statystyki_serwisowe(wynik)}, ensure_ascii=False) + "\n")
        for e in wynik.zdarzenia:
            f.write(json.dumps({"rodzaj": "zdarzenie", **e}, ensure_ascii=False) + "\n")
        for p in wynik.probki:
            f.write(json.dumps({"rodzaj": "probka", "t": p[0], "stan": p[1], "x": p[2], "y": p[3], "z": p[4],
                                "posuw": p[5], "ov": p[6], "moc_W": p[7], "sila_N": p[8]}) + "\n")
