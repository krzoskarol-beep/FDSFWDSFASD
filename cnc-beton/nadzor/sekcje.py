"""Zadanie w sekcjach z kontrolą niezależnego punktu na posadzce między sekcjami (pkt 3 zlecenia).

Ograniczenie limitu prądu / F_dop nie dowodzi, że rama nie ruszy (docs/15): poślizg ramy po posadzce nie zmienia
MPos ani krańcówek, więc nadzór w trakcie pracy go nie widzi. Dlatego program dzielimy na sekcje (pełne kontury,
frezarka wyłączona i Z w górze na końcu każdej sekcji). Po każdej sekcji sonda mierzy wzorzec przyklejony do
posadzki poza polem (`WzorzecPosadzki`: wierzch + skosy 45°). Przesunięcie > tol -> STOP: kolejne sekcje nie są
wysyłane, sesja autolevelu traci mapę (`Sesja.nowa_rama`), wymagane bazowanie $H, nowe G54, skan i pomiar
podkładki. Szkoda ogranicza się do jednej sekcji – dlatego sekcje mają być krótkie (domyślnie 2 kontury).

Wznowienie po STOP robi wyłącznie operator (nowy plik po nowym skanie); ten moduł nigdy nie wysyła `~` ani `$X`.
"""
from __future__ import annotations

import re

from .scenariusze import pomiar_wzorca, przesuniecie_ramy

TOL_RAMY = 0.05            # mm – połowa tolerancji bocznej z docs/02 (0,1 mm), zapas na powtarzalność sondy

_Z = re.compile(r"Z\s*(-?\d+(?:\.\d*)?)", re.I)
_G0 = re.compile(r"^\s*G0?0\b", re.I)
_XY = re.compile(r"[XY]\s*-?\d", re.I)


def _z(linia):
    m = _Z.search(linia)
    return float(m.group(1)) if m else None


def podziel_na_sekcje(program, konturow_na_sekcje=2, z_bezp=None):
    """Kontur = od przejazdu nad punkt wejścia do odjazdu G0 na Z > 0. Nagłówek (do pierwszego konturu) i stopka
    (M5 i dalej) trafiają do każdej sekcji, więc każda sekcja zaczyna od włączenia wrzeciona i kończy na M5."""
    if konturow_na_sekcje < 1:
        raise ValueError("co najmniej 1 kontur na sekcję")
    naglowek, kontury, biezacy, stopka = [], [], [], []
    ciecie = False
    for ln in program:
        u = ln.strip().upper()
        if stopka or u.startswith("M5"):
            stopka.append(ln)
            continue
        if not kontury and not biezacy and not (_G0.match(u) and _XY.search(u)):
            naglowek.append(ln)
            continue
        biezacy.append(ln)
        z = _z(u)
        if z is not None and z < 0:
            ciecie = True
        if ciecie and _G0.match(u) and z is not None and z > 0:
            kontury.append(biezacy)
            biezacy, ciecie = [], False
    if biezacy:
        if ciecie:
            raise ValueError("ostatni kontur nie kończy się odjazdem G0 Z>0 – nie dzielę programu")
        kontury.append(biezacy)
    if not kontury:
        raise ValueError("brak konturów w programie")
    if not any(s.strip().upper().startswith(("M3", "M4")) for s in naglowek):
        raise ValueError("nagłówek bez M3/M4 – nie wiadomo, jak wznowić wrzeciono w sekcji")
    if not stopka:
        stopka = ["M5"]
    zb = z_bezp if z_bezp is not None else max((_z(s.upper()) or 0.0) for s in naglowek + stopka)
    sekcje = []
    for i in range(0, len(kontury), konturow_na_sekcje):
        ciało = [ln for k in kontury[i:i + konturow_na_sekcje] for ln in k]
        sekcje.append(naglowek + ciało + stopka + ([f"G0 Z{zb:g}"] if zb > 0 else []))
    return sekcje


def wykonaj_sekcjami(n, wzorzec, program, konturow_na_sekcje=2, tol=TOL_RAMY, sesja=None):
    """n: Nadzorca (sterownik), wzorzec: WzorzecPosadzki. Zwraca słownik z przebiegiem; nie wznawia po STOP."""
    sekcje = podziel_na_sekcje(program, konturow_na_sekcje)
    baza = pomiar_wzorca(n, wzorzec)
    if None in baza.values():
        n.zdarzenie("WZORZEC", "brak dotknięcia wzorca przed zadaniem – nie zaczynam")
        return {"koniec": "brak_wzorca", "sekcji": len(sekcje), "wykonane": 0, "przesuniecia": [],
                "zdarzenia": list(n.w.zdarzenia)}
    przes = []
    for i, sek in enumerate(sekcje, 1):
        w = n.wykonaj(sek)
        if w.koniec != "zakonczone":
            return {"koniec": w.koniec, "sekcji": len(sekcje), "wykonane": i - 1, "przesuniecia": przes,
                    "zdarzenia": list(n.w.zdarzenia)}
        d = przesuniecie_ramy(baza, pomiar_wzorca(n, wzorzec))
        przes.append(d)
        if d is None or max(abs(d[0]), abs(d[1])) > tol:
            opis = ("brak dotknięcia wzorca" if d is None else f"wzorzec przesunięty o X {d[0]:+.3f}, Y {d[1]:+.3f} mm")
            n.zdarzenie("POŚLIZG RAMY – STOP", f"po sekcji {i}/{len(sekcje)}: {opis}; kolejne sekcje NIE wysłane. "
                                              "Wymagane: kontrola balastu i stopek, $H, nowe G54, skan, pomiar "
                                              "podkładki; sekcja do oceny")
            if sesja is not None:
                sesja.nowa_rama(f"poślizg po sekcji {i}")
            return {"koniec": "poslizg", "sekcji": len(sekcje), "wykonane": i, "przesuniecia": przes,
                    "zdarzenia": list(n.w.zdarzenia)}
    return {"koniec": "zakonczone", "sekcji": len(sekcje), "wykonane": len(sekcje), "przesuniecia": przes,
            "zdarzenia": list(n.w.zdarzenia)}
