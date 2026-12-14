"""Zadanie w sekcjach z kontrolą niezależnego punktu na posadzce między sekcjami (pkt 3 zlecenia).

Ograniczenie limitu prądu / F_dop nie dowodzi, że rama nie ruszy (docs/15): poślizg ramy po posadzce nie zmienia
MPos ani krańcówek, więc nadzór w trakcie pracy go nie widzi. Dlatego program dzielimy na sekcje (pełne kontury,
frezarka wyłączona i Z w górze na końcu każdej sekcji). Po każdej sekcji sonda mierzy wzorzec przyklejony do
posadzki poza polem (`WzorzecPosadzki`: wierzch + skosy 45°). Z dwoma wzorcami (S7 i S7b, geometria.WZORCE_G54)
liczy się przesunięcie i kąt obrotu ramy (`ruch_ramy`), a kryterium sprawdza się w narożnikach obszaru cięcia
z programu (z uwzględnieniem ekstremów G2/G3) – jeden wzorzec nie widzi obrotu wokół punktu blisko siebie (docs/15 rozdz. 5). Przesunięcie > tol
w którymkolwiek z tych punktów albo niespójne pomiary wzorców -> STOP: kolejne sekcje nie są
wysyłane, sesja autolevelu traci mapę (`Sesja.nowa_rama`), wymagane bazowanie $H, nowe G54, skan i pomiar
podkładki. Szkoda ogranicza się do jednej sekcji – dlatego sekcje mają być krótkie (domyślnie 2 kontury).

Kolejność w łańcuchu: **CAM -> podział -> korekta każdej sekcji z osobna -> wysyłka**. Dzielony jest plik z CAM
(współrzędne bezwzględne, Z 0 = posadzka); plik po `autolevel correct` jest odrzucany, bo zawiera test sondy w G91
i wysokości przejazdu, których nie da się poprawnie powielić. Korektę podaje się jako `przygotuj`
(np. `lambda s: koryguj(s, mapa, oz, cfg)[0]`) – wykonuje się dla wszystkich sekcji, zanim ruszy pierwsza.

Wznowienie po STOP robi wyłącznie operator (nowy plik po nowym skanie); ten moduł nigdy nie wysyła `~` ani `$X`.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from autolevel.gcode import BladGcode, ekstrema_luku_xy

from .scenariusze import BladSondy, pomiar_wzorca, ruch_ramy

TOL_RAMY = 0.05            # mm – połowa tolerancji bocznej z docs/02 (0,1 mm), zapas na powtarzalność sondy

_KOMENTARZ = re.compile(r"\(.*?\)|;.*$")
_SLOWO = re.compile(r"([A-Z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")
_NIEDZIELONE_G = {38.2: "G38", 38.3: "G38", 38.4: "G38", 38.5: "G38", 91.0: "G91", 10.0: "G10", 92.0: "G92",
                  53.0: "G53", 28.0: "G28", 30.0: "G30"}
_NIEDZIELONE_M = {0.0: "M0", 1.0: "M1", 6.0: "M6", 60.0: "M60"}


@dataclass
class _Kontur:
    linie: list = field(default_factory=list)
    wrz: tuple | None = None       # (kod "M3"/"M4", S, linie G4 po włączeniu) obowiązujące przy pierwszym cięciu
    restart: bool = False          # CAM wyłączył wrzeciono (M5) przed tym konturem


def _slowa(linia):
    """[(litera, liczba)] z linii bez komentarzy; `G1X5Y-3.2F600` i `G1 X5 Y-3.2 F600` dają to samo."""
    czysta = _KOMENTARZ.sub("", linia).upper()
    if czysta.lstrip().startswith(("$", "%")):
        return []
    return [(m.group(1), float(m.group(2))) for m in _SLOWO.finditer(czysta)]


def _wlacz(wrz):
    kod, s, postoj = wrz
    return [f"{kod} S{s:g}"] + list(postoj)


def podziel_na_sekcje(program, konturow_na_sekcje=2, z_bezp=None):
    """Dzieli G-code z CAM na sekcje po `konturow_na_sekcje` konturów. Zwraca listę sekcji (list linii).

    Kontur = od szybkiego przejazdu XY nad punkt wejścia do pierwszego ruchu na Z > 0 po cięciu (Z < 0).
    Każda sekcja to: ustawienia z początku pliku (bez wrzeciona) + włączenie wrzeciona z obrotami obowiązującymi
    w CAM dla danego konturu + kontury + `M5` + `G0 Z<bezpieczne>`. Wrzeciono włącza się przed przejazdem nad kontur,
    więc nie ma znaczenia, czy postprocesor dał M3 przed pierwszym ruchem, czy po nim, ani ile bloków M3…M5 ma plik.
    Koniec pliku z CAM (odjazd, M30) trafia tylko do ostatniej sekcji.

    ValueError, gdy podział nie jest jednoznaczny: plik po korekcie, ruchy przyrostowe/sondowanie/G10/G53, pauza
    albo wymiana narzędzia (M0/M1/M6), cięcie przy wyłączonym wrzecionie, zmiana wrzeciona w trakcie cięcia,
    ostatni kontur bez odjazdu."""
    if konturow_na_sekcje < 1:
        raise ValueError("co najmniej 1 kontur na sekcję")
    program = list(program)
    if any("ALCNC-CORRECTED" in ln.upper() for ln in program):
        raise ValueError("plik po korekcie autolevel (ALCNC-CORRECTED) – dzieli się plik z CAM, a korektę robi dla "
                         "każdej sekcji osobno (parametr `przygotuj` w wykonaj_sekcjami)")
    naglowek, kontury, miedzy = [], [], []
    biezacy = None
    tryb, s_mod, wrz, restart, po_wlaczeniu, ciecie = None, None, None, False, False, False
    z_dodatnie = []
    for nr, ln in enumerate(program, 1):
        slowa = _slowa(ln)
        g = [v for k, v in slowa if k == "G"]
        m = [v for k, v in slowa if k == "M"]
        for v in g:
            if v in _NIEDZIELONE_G:
                raise ValueError(f"linia {nr}: {_NIEDZIELONE_G[v]} – program z ruchami przyrostowymi, sondowaniem "
                                 "albo zmianą układu współrzędnych nie jest dzielony na sekcje")
        for v in m:
            if v in _NIEDZIELONE_M:
                raise ValueError(f"linia {nr}: {_NIEDZIELONE_M[v]} – program z pauzą albo wymianą narzędzia trzeba "
                                 "podzielić na osobne pliki ręcznie")
        for v in g:
            if v in (0.0, 1.0, 2.0, 3.0):
                tryb = int(v)
        for k, v in slowa:
            if k == "S":
                s_mod = v
        osie = {k: v for k, v in slowa if k in "XYZ"}
        z = osie.get("Z")
        if z is not None and z > 0:
            z_dodatnie.append(z)
        wl = next((f"M{int(v)}" for v in m if v in (3.0, 4.0)), None)
        wyl = 5.0 in m
        koniec_programu = any(v in (2.0, 30.0) for v in m)

        if wl or wyl:
            if osie:
                raise ValueError(f"linia {nr}: wrzeciono i ruch w jednej linii – nie dzielę programu")
            if ciecie:
                raise ValueError(f"linia {nr}: zmiana stanu wrzeciona w trakcie cięcia – nie dzielę programu")
            if wl:
                if s_mod is None or s_mod <= 0:
                    raise ValueError(f"linia {nr}: {wl} bez obrotów S – nie wiadomo, jak wznowić wrzeciono w sekcji")
                wrz, po_wlaczeniu = (wl, s_mod, []), True
            else:
                wrz, restart, po_wlaczeniu = None, True, False
            continue
        if po_wlaczeniu and 4.0 in g and not osie:
            wrz[2].append(ln)                      # postój na rozpędzenie należy do włączenia wrzeciona
            continue
        po_wlaczeniu = False

        szybki_xy = tryb == 0 and ("X" in osie or "Y" in osie)
        if biezacy is None:
            if szybki_xy and not koniec_programu:
                biezacy = _Kontur(linie=miedzy + [ln], restart=restart)
                miedzy, restart = [], False
            elif kontury:
                miedzy.append(ln)
            else:
                naglowek.append(ln)
            continue
        biezacy.linie.append(ln)
        if z is not None and z < 0 and not ciecie:
            if wrz is None:
                raise ValueError(f"linia {nr}: cięcie przy wyłączonym wrzecionie (brak M3/M4 przed zejściem w "
                                 "materiał) – nie dzielę programu")
            ciecie, biezacy.wrz = True, wrz
        elif ciecie and z is not None and z > 0:
            kontury.append(biezacy)
            biezacy, ciecie = None, False
    if biezacy is not None:
        if ciecie:
            raise ValueError("ostatni kontur nie kończy się odjazdem na Z > 0 – nie dzielę programu")
        miedzy = biezacy.linie + miedzy            # przejazd bez cięcia na końcu pliku (np. powrót do X0 Y0)
    if not kontury:
        raise ValueError("brak konturów w programie")
    zb = z_bezp if z_bezp is not None else max(z_dodatnie)
    sekcje = []
    for i in range(0, len(kontury), konturow_na_sekcje):
        sek, pracuje = list(naglowek), None
        for k in kontury[i:i + konturow_na_sekcje]:
            if pracuje is not None and k.restart:
                sek.append("M5")
                pracuje = None
            if pracuje != k.wrz:
                sek += _wlacz(k.wrz)
                pracuje = k.wrz
            sek += k.linie
        sek += ["M5", f"G0 Z{zb:g}"]
        sekcje.append(sek)
    sekcje[-1] += miedzy                           # koniec pliku z CAM: odjazd, M30
    return sekcje


def obrys_xy(program):
    """Narożniki obwiedni CAM w mm, wraz z ekstremami łuków G2/G3 w G17."""
    xs, ys = [], []
    x = y = None
    tryb = 0
    for nr, ln in enumerate(program, 1):
        slowa = _slowa(ln)
        g = [v for lit, v in slowa if lit == "G"]
        if set(g) & {18, 19, 20, 90.1, 91}:
            raise ValueError(f"linia {nr}: obrys wymaga XY (G17), mm i G90 z względnym I/J")
        ruch = [v for v in g if v in (0, 1, 2, 3)]
        if len(ruch) > 1 or (ruch and 80 in g):
            raise ValueError(f"linia {nr}: sprzeczne kody ruchu")
        if ruch:
            tryb = ruch[0]
        elif 80 in g:
            tryb = None
        pola = [(lit, v) for lit, v in slowa if lit in "XYZIJKR"]
        if not pola:
            continue
        osie = dict(pola)
        if len(osie) != len(pola) or not all(math.isfinite(v) for v in osie.values()):
            raise ValueError(f"linia {nr}: powtórzona lub niepoprawna współrzędna")
        nx, ny = osie.get("X", x), osie.get("Y", y)
        luk = set(osie) & set("IJKR")
        if tryb in (2, 3):
            if (None in (x, y, nx, ny) or not luk or "K" in luk
                    or ("R" in luk and luk & {"I", "J"}) or not set(osie) & set("XYZ")):
                raise ValueError(f"linia {nr}: niejednoznaczny łuk XY")
            try:
                for px, py in ekstrema_luku_xy(x, y, nx, ny, osie.get("I"), osie.get("J"), osie.get("R"),
                                               cw=(tryb == 2)):
                    xs.append(px)
                    ys.append(py)
            except BladGcode as e:
                raise ValueError(f"linia {nr}: {e}") from e
        elif luk or tryb is None:
            raise ValueError(f"linia {nr}: współrzędne bez prawidłowego trybu ruchu")
        else:
            if "X" in osie:
                xs.append(nx)
            if "Y" in osie:
                ys.append(ny)
        x, y = nx, ny
    if not xs or not ys:
        return []
    # Składowe przesunięcia z ruch_ramy są afiniczne w XY; obwiednia wystarczy do konserwatywnej kontroli.
    return [(x, y) for x in (min(xs), max(xs)) for y in (min(ys), max(ys))]


def _wynik(n, koniec, sekcji, wykonane, przes, ruchy=()):
    return {"koniec": koniec, "sekcji": sekcji, "wykonane": wykonane, "przesuniecia": przes,
            "obroty_deg": [None if r is None else math.degrees(r["kat"]) for r in ruchy],
            "max_w_obszarze": [None if r is None else r["max"] for r in ruchy],
            "zdarzenia": list(n.w.zdarzenia)}


def wykonaj_sekcjami(n, wzorzec, program, konturow_na_sekcje=2, tol=TOL_RAMY, sesja=None, sonda=None,
                     przygotuj=None, wco=None):
    """n: Nadzorca (sterownik), wzorzec: WzorzecPosadzki albo lista dwóch (S7, S7b), program: G-code z CAM.

    sonda: `SondaBoczna` – wzorzec mierzy stopka sondy rozkładana na czas pomiaru (maszyna do betonu, docs/04);
    None – sonduje koniec frezu (maszyna z krążkiem). przygotuj: funkcja sekcja -> linie do wysłania (korekta
    autolevel, łącznie z `G10`); wyjątek z niej przerywa wszystko przed pierwszym ruchem maszyny.
    wco: (X, Y, Z) offsetu G54 ze skanu. Wysyłane raz, przed pierwszym pomiarem wzorca, i zostaje w pliku
    sekcji. Oba pomiary wzorca są wtedy w tym samym układzie.
    Zwraca słownik z przebiegiem; nie wznawia po STOP. `koniec`: zakonczone | poslizg | brak_wzorca | sonda |
    wynik nadzoru sekcji (alarm, wstrzymane, blad…)."""
    program = list(program)
    sekcje = podziel_na_sekcje(program, konturow_na_sekcje)
    wzorce = list(wzorzec) if isinstance(wzorzec, (list, tuple)) else [wzorzec]
    punkty = obrys_xy(program)
    ruchy = []
    if przygotuj is not None:
        sekcje = [list(przygotuj(s)) for s in sekcje]
    przes = []
    if wco is not None:
        x, y, z = wco
        n.wyslij([f"G10 L2 P1 X{x:.4f} Y{y:.4f} Z{z:.4f}", "G54"])

    def pomiar(kiedy):
        try:
            return pomiar_wzorca(n, wzorce, sonda=sonda)
        except BladSondy as e:
            n.zdarzenie("SONDA – STOP", f"{kiedy}: {e}; kolejne sekcje NIE wysłane")
            return None

    baza = pomiar("przed zadaniem")
    if baza is None:
        return _wynik(n, "sonda", len(sekcje), 0, przes)
    if any(None in b.values() for b in baza):
        n.zdarzenie("WZORZEC", "brak dotknięcia wzorca przed zadaniem – nie zaczynam")
        return _wynik(n, "brak_wzorca", len(sekcje), 0, przes)
    for i, sek in enumerate(sekcje, 1):
        w = n.wykonaj(sek)
        if w.koniec != "zakonczone":
            return _wynik(n, w.koniec, len(sekcje), i - 1, przes)
        if sonda is not None and n.u.wybieg_s > 0:
            # E3 odciął frezarkę przy M5, ale frez wybiega; operator sięga po sondę 60 mm od niego
            n.wyslij([f"G4 P{n.u.wybieg_s:g}"])
        po = pomiar(f"po sekcji {i}/{len(sekcje)}")
        if po is None:
            return _wynik(n, "sonda", len(sekcje), i, przes)
        r = ruch_ramy(baza, po, wzorce, punkty)
        ruchy.append(r)
        przes.append(None if r is None else r["d"][0])
        if r is None:
            opis = "brak dotknięcia wzorca"
        elif abs(r["rozciagniecie"]) > tol:
            opis = (f"pomiary wzorców niespójne (zmiana odległości S7–S7b {r['rozciagniecie']:+.3f} mm) – wzorzec "
                    "odklejony albo potrącony")
        elif r["max"] > tol:
            d0 = r["d"][0]
            px, py = r["punkt"]
            opis = (f"wzorzec przesunięty o X {d0[0]:+.3f}, Y {d0[1]:+.3f} mm" +
                    (f", obrót ramy {math.degrees(r['kat']):+.4f}°" if len(wzorce) > 1 else "") +
                    f"; w punkcie X {px:g} Y {py:g} przesunięcie X {r['w_punkcie'][0]:+.3f}, "
                    f"Y {r['w_punkcie'][1]:+.3f} mm")
        else:
            continue
        n.zdarzenie("POŚLIZG RAMY – STOP", f"po sekcji {i}/{len(sekcje)}: {opis}; kolejne sekcje NIE wysłane. "
                                          "Wymagane: kontrola balastu, stopek i wzorców, $H, nowe G54, skan, "
                                          "pomiar podkładki; sekcja do oceny")
        if sesja is not None:
            sesja.nowa_rama(f"poślizg po sekcji {i}")
        return _wynik(n, "poslizg", len(sekcje), i, przes, ruchy)
    return _wynik(n, "zakonczone", len(sekcje), len(sekcje), przes, ruchy)
