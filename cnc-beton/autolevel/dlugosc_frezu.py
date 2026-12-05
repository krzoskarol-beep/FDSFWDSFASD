"""Automatyczne zero frezu diamentowego: osobny mechaniczny czujnik długości narzędzia (pkt 2 zlecenia).

Podział pracy:
  * boczna sonda wychylna mapuje posadzkę (mapa Z wyzwolenia, `heightmap.Mapa`) i w tym samym rozłożeniu dotyka
    PODKŁADKI ODNIESIENIA przykręconej do ramy (pas G54 X 410…470, poza polem, w zasięgu sondy) -> `zp_pod`
    (Z narzędzia G53 przy wyzwoleniu);
  * czujnik długości (tłoczek + mikrołącznik przełączny SPDT, frez dociska tłoczek – frez NIE musi przewodzić)
    na wsporniku od szyny Y (pas G54 X −70…−10, poza polem, w zasięgu frezu; docs/16) mierzy położenie końca
    frezu -> `z_cz` (Z G53 przy przełączeniu); sonda boczna przy tym SCHOWANA (nie zmienia jej rozłożenia);
  * stała stanowiska D = h_pod − h_cz (wysokość podkładki nad punktem przełączenia czujnika) – kalibracja raz,
    trzpieniem wzorcowym i szczelinomierzem (`kalibruj_czujnik`).

    oz = (zp_pod − z_cz) − D           (ten sam oz co w toolcal.kalibruj: powierzchnia dla frezu = mapa − oz)

Wyprowadzenie: sonda wyzwala nad powierzchnią s przy Z = s + c_p (c_p zależy od rozłożenia sondy), koniec frezu
o wysięgu L dotyka s przy Z = s + L, czujnik przełącza przy Z = h_cz + L. Stąd c_p − L = (zp_pod − h_pod) −
(z_cz − h_cz) = (zp_pod − z_cz) − D. c_p znosi się, bo mapa i podkładka są mierzone w tym samym rozłożeniu sondy;
L znosi się, bo czujnik i posadzka widzą ten sam koniec frezu. Wynik:
  * wymiana frezu -> tylko nowy `zmierz_frez` (mapa zostaje),
  * przestawienie ramy albo ponowne rozłożenie sondy -> nowa mapa i nowe `zp_pod` (`Sesja`).

Wykrywanie usterek czujnika: mikrołącznik SPDT na dwóch wejściach. Przełącznik PRACA/POMIAR (styk przełączny)
podaje na wejście sondy grblHAL w PRACA łańcuch sondy bocznej, w POMIAR – styk NC czujnika (otwarte =
wyzwolone); styk NO czujnika idzie na osobne wejście pomocnicze (docs/13). Stany dozwolone: (sonda 0, NO 0)
zwolniony, (sonda 1, NO 1) wciśnięty. (1, 0) = przerwa w obwodzie NC albo przełącznik nie przełączył toru sondy;
(0, 1) = zwarty NC albo przerwa wspólnego przewodu NO – oba przerywają pomiar.

Blokada frezarki: pomiar rusza tylko przy przełączniku PRACA/POMIAR w położeniu POMIAR (jego styk sprzętowo
rozłącza sterowanie przekaźnika frezarki, docs/13) i przy zatrzymanym wrzecionie; oba stany są sprawdzane przed
każdym ruchem. Program pomiaru nie zawiera M3/M4.

Zakres szukania jest mniejszy niż skok tłoczka do twardego oporu (`Stanowisko.sprawdz`), więc nawet przy
zwartym styku NC frez nie uderzy w korpus czujnika. Wymaga ustawienia wysięgu frezu w oknie
`wysiegi` (suwmiarka od czoła nakrętki tulei). Ruch maszyny i odczyt wejść idą przez interfejs `Maszyna` (metody jak niżej) – w testach
symulator `SimCzujnik`, na maszynie sterownik grblHAL (G53 G0, G38.3, raport Pn, wejście pomocnicze).
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean


class BladPomiaru(Exception):
    def __init__(self, kod: str, opis: str):
        super().__init__(f"{kod}: {opis}")
        self.kod = kod


@dataclass
class Wejscia:
    sonda: bool          # wejście sondy grblHAL (łańcuch NC: sonda boczna + NC czujnika) – True = otwarte
    czujnik_no: bool     # styk NO czujnika – True = zwarty (tłoczek wciśnięty)
    pomiar: bool         # przełącznik PRACA/POMIAR w położeniu POMIAR
    wrzeciono: bool      # wrzeciono pracuje (raport stanu grblHAL A:S / A:C)


@dataclass
class Stanowisko:
    """Czujnik długości na ramie. Z w G53 (Z położenia wózka Z – rośnie w górę)."""
    x: float = -62.0               # XY frezu nad tłoczkiem: G54 z geometria.CZUJNIK_DL_G54 (pas −X poza omiataniem
    y: float = 300.0               # osłony); na maszynie wpisać G53 tego punktu odczytane po bazowaniu (docs/16, T-L1)
    z_bezp: float = -2.0           # Z przejazdu nad czujnikiem i podkładką
    z_cz_nom: float = -60.0        # Z przełączenia dla wysięgu nominalnego
    wysiegi: tuple = (-1.5, 1.5)   # okno wysięgu frezu względem nominalnego (ustawiany suwmiarką ±1 mm) [mm]
    nadmiar: float = 1.0           # zapas szukania poza oknem wysięgu [mm]
    skok_tloczka: float = 6.5      # od przełączenia do twardego oporu [mm]; czujnik niski (wierzch 12 mm nad posadzką,
                                   # geometria.CZUJNIK_DL_H) – wymiar projektowy, NIEZWERYFIKOWANE
    posuw_dojazd: float = 600.0    # mm/min, z_bezp -> z_start (G38.3 – za długi frez zatrzyma się na tłoczku)
    posuw_szybki: float = 100.0    # mm/min
    posuw_wolny: float = 10.0      # mm/min
    odskok: float = 0.5            # mm
    tol_powtarzalnosc: float = 0.010  # mm, |dotyk1 − dotyk2|
    tol_szybki_wolny: float = 0.30    # mm, dotyk szybki vs wolny (szybki przejeżdża przez punkt przełączenia)

    @property
    def z_start(self):
        return self.z_cz_nom + self.wysiegi[1] + self.nadmiar

    @property
    def z_koniec(self):
        return self.z_cz_nom + self.wysiegi[0] - self.nadmiar

    def sprawdz(self):
        zakres = self.z_start - self.z_koniec
        if zakres >= self.skok_tloczka - 1.0:
            raise ValueError(f"zakres szukania {zakres:.1f} mm ≥ skok tłoczka {self.skok_tloczka} − 1 mm: "
                             "przy zwartym styku NC frez dojdzie do twardego oporu")
        if self.z_start >= self.z_bezp:
            raise ValueError("z_start musi być poniżej z_bezp")
        if self.tol_powtarzalnosc <= 0 or self.odskok <= 0:
            raise ValueError("tolerancja i odskok muszą być dodatnie")
        return zakres


def _stan(w: Wejscia, oczekiwany: str, etap: str):
    if not w.pomiar:
        raise BladPomiaru("BLOKADA", f"{etap}: przełącznik nie w położeniu POMIAR – frezarka nie jest odcięta")
    if w.wrzeciono:
        raise BladPomiaru("BLOKADA", f"{etap}: wrzeciono pracuje – pomiar zabroniony")
    if w.sonda and not w.czujnik_no:
        raise BladPomiaru("PRZERWA", f"{etap}: wejście sondy otwarte bez wciśnięcia czujnika – przerwany przewód NC "
                                     "albo przełącznik PRACA/POMIAR nie przełączył toru sondy")
    if w.czujnik_no and not w.sonda:
        raise BladPomiaru("NIESPOJNY", f"{etap}: NO zwarty przy zamkniętym NC – zwarty styk NC albo uszkodzony "
                                       "mikrołącznik")
    stan = "wcisniety" if w.sonda else "zwolniony"
    if stan != oczekiwany:
        if oczekiwany == "zwolniony":
            raise BladPomiaru("ZABLOKOWANY", f"{etap}: czujnik wciśnięty, a powinien być zwolniony – pył pod "
                                             "tłoczkiem albo frez nie odjechał")
        raise BladPomiaru("NIESPOJNY", f"{etap}: oczekiwano wciśnięcia czujnika")


def zmierz_frez(m, st: Stanowisko, narzedzie: str = "") -> dict:
    """Dwa powtarzalne dotknięcia po szybkim wyszukaniu. Rzuca BladPomiaru; zawsze kończy na z_bezp.

    m: obiekt z metodami wejscia() -> Wejscia, jedz(x=None, y=None, z=None) (G53 G0),
       szukaj(z_cel, posuw) -> (trafiony, z) (G38.3: zatrzymanie przy otwarciu wejścia sondy, bez alarmu).
    """
    st.sprawdz()
    _stan(m.wejscia(), "zwolniony", "start")
    m.jedz(z=st.z_bezp)
    _stan(m.wejscia(), "zwolniony", "przejazd")
    m.jedz(x=st.x, y=st.y)
    try:
        _stan(m.wejscia(), "zwolniony", "nad czujnikiem")
        traf, z_d = m.szukaj(st.z_start, st.posuw_dojazd)       # dojazd też z sondowaniem – nie G0
        if traf:
            raise BladPomiaru("POZA_ZAKRESEM", f"przełączenie w dojeździe (Z {z_d:.2f} > {st.z_start:.2f}) – frez "
                                               "dłuższy niż okno wysięgu, wysięg ustawiony poza oknem")
        traf, z0 = m.szukaj(st.z_koniec, st.posuw_szybki)
        w = m.wejscia()
        if not traf:
            if w.czujnik_no:
                raise BladPomiaru("NIESPOJNY", "tłoczek wciśnięty, a łańcuch sondy nie otworzył się – zwarty NC")
            raise BladPomiaru("BRAK_SYGNALU", f"brak przełączenia do Z {st.z_koniec:.2f} – brak frezu, frez za "
                                              "krótki (poza pierścieniem) albo czujnik nie działa")
        _stan(w, "wcisniety", "dotyk szybki")
        if z0 > st.z_start - 0.2:
            raise BladPomiaru("POZA_ZAKRESEM", "przełączenie od razu po starcie – frez dłuższy niż okno wysięgu")
        dotyki = []
        for k in (1, 2):
            m.jedz(z=z0 + st.odskok)
            _stan(m.wejscia(), "zwolniony", f"odskok {k}")
            traf, zk = m.szukaj(z0 - st.odskok, st.posuw_wolny)
            if not traf:
                raise BladPomiaru("BRAK_SYGNALU", f"dotyk wolny {k}: brak przełączenia w ±{st.odskok} mm od "
                                                  "dotyku szybkiego")
            _stan(m.wejscia(), "wcisniety", f"dotyk wolny {k}")
            dotyki.append(zk)
        if abs(dotyki[0] - dotyki[1]) > st.tol_powtarzalnosc:
            raise BladPomiaru("NIESPOJNY", f"dotknięcia różnią się o {abs(dotyki[0] - dotyki[1]):.4f} mm > "
                                           f"{st.tol_powtarzalnosc} – pył, luźny frez albo luz osi Z")
        z_cz = mean(dotyki)
        if abs(z0 - z_cz) > st.tol_szybki_wolny:
            raise BladPomiaru("NIESPOJNY", f"dotyk szybki {z0:.3f} vs wolny {z_cz:.3f}")
        lo, hi = st.z_cz_nom + st.wysiegi[0], st.z_cz_nom + st.wysiegi[1]
        if not lo <= z_cz <= hi:
            raise BladPomiaru("POZA_ZAKRESEM", f"Z przełączenia {z_cz:.3f} poza oknem {lo:.2f}…{hi:.2f} – "
                                               "wysięg frezu poza pierścieniem ustalającym")
    finally:
        m.jedz(z=st.z_bezp)
    return {"format": "alcnc-dlugosc/1", "z_cz": round(z_cz, 4), "dotyki": [round(d, 4) for d in dotyki],
            "rozrzut": round(abs(dotyki[0] - dotyki[1]), 4), "narzedzie": narzedzie,
            "utworzono": datetime.now(timezone.utc).isoformat()}


# ------------------------------------------------------------------ kalibracja wysokości czujnika
TOL_D = 0.02      # mm, zgodność dwóch kalibracji D i kontroli trzpieniem wzorcowym


def kalibruj_czujnik(z_cz_wzorca, z_pod_wzorca, szczelinomierz, z_cz_wzorca_2=None, z_pod_wzorca_2=None) -> dict:
    """D = h_pod − h_cz z trzpienia wzorcowego (Ø6 h6, stały wysięg).

    z_cz_wzorca: Z przełączenia czujnika (zmierz_frez z trzpieniem);
    z_pod_wzorca: Z, przy którym trzpień przez szczelinomierz dotyka podkładki odniesienia (jog, próba bibułki).
    Drugi komplet (po wyjęciu i ponownym włożeniu trzpienia) jest wymagany przy pierwszym uruchomieniu.
    """
    D = (z_pod_wzorca - szczelinomierz) - z_cz_wzorca
    wynik = {"format": "alcnc-czujnik/1", "D": round(D, 4), "z_cz_wzorca": z_cz_wzorca,
             "szczelinomierz": szczelinomierz, "utworzono": datetime.now(timezone.utc).isoformat()}
    if z_cz_wzorca_2 is not None:
        D2 = (z_pod_wzorca_2 - szczelinomierz) - z_cz_wzorca_2
        if abs(D - D2) > TOL_D:
            raise BladPomiaru("NIESPOJNY", f"dwie kalibracje D różnią się o {abs(D - D2):.3f} mm > {TOL_D}")
        wynik["D"] = round((D + D2) / 2, 4)
        wynik["rozrzut"] = round(abs(D - D2), 4)
    return wynik


def kalibruj_przez_punkt(z_cz_wzorca, z_trz_p, szczelinomierz, zp_pod, z_sonda_p, drugi=None) -> dict:
    """D, gdy frez nie sięga podkładki (geometria.PODKLADKA_G54 leży poza zasięgiem frezu – sięga tam tylko sonda).

    Wspólny punkt P w polu (wierzch bloku 1-2-3 P1 położonego na posadzce):
      zp_pod    – sonda na podkładce            = h_pod + c_p
      z_sonda_p – sonda na P (to samo rozłożenie) = s_P + c_p
      z_trz_p   – trzpień przez szczelinomierz na P = s_P + L + f
      z_cz_wzorca – trzpień na czujniku         = h_cz + L
    Stąd h_pod − h_cz = (zp_pod − z_sonda_p) + (z_trz_p − f) − z_cz_wzorca – c_p, s_P i L się znoszą.
    drugi: krotka (z_cz_wzorca, z_trz_p, zp_pod, z_sonda_p) z drugiego kompletu (sonda rozłożona ponownie, trzpień
    wyjęty i włożony, blok w innym miejscu) – wymagany przy pierwszym uruchomieniu (zgodność ≤ TOL_D).
    """
    def ekw(zc, zt, zpp, zsp):                 # Z trzpienia, przy którym dotknąłby podkładki przez szczelinomierz
        return zt + (zpp - zsp)
    args = [z_cz_wzorca, ekw(z_cz_wzorca, z_trz_p, zp_pod, z_sonda_p), szczelinomierz]
    if drugi is not None:
        zc2, zt2, zpp2, zsp2 = drugi
        args += [zc2, ekw(zc2, zt2, zpp2, zsp2)]
    w = kalibruj_czujnik(*args)
    w["metoda"] = "punkt wspólny P (sonda + trzpień), podkładka poza zasięgiem frezu"
    return w


def kontrola_czujnika(kal: dict, z_cz_wzorca_teraz: float) -> float:
    """Trzpień wzorcowy przed zmianą (cotygodniowo, po uderzeniu w czujnik): czujnik nie przesunął się."""
    d = z_cz_wzorca_teraz - kal["z_cz_wzorca"]
    if abs(d) > TOL_D:
        raise BladPomiaru("KALIBRACJA", f"trzpień wzorcowy przełącza {d:+.3f} mm względem kalibracji – czujnik "
                                        "przesunięty albo zużyty, skalibruj ponownie")
    return d


def oz_z_czujnika(zp_pod: float, z_cz: float, D: float) -> float:
    return (zp_pod - z_cz) - D


# ------------------------------------------------------------------ ważność mapy i frezu
class Sesja:
    """Co jest ważne po jakim zdarzeniu: rama -> mapa -> frez. Zapis do JSON między uruchomieniami programu.

    nowa_rama(): przestawienie lub potrącenie ramy, ponowne rozłożenie sondy, poślizg wykryty na punkcie
                 odniesienia -> mapa i zp_pod nieważne (frez zostaje zmierzony, ale oz wymaga nowej mapy).
    nowa_mapa(): skan + dotyk podkładki w tym samym rozłożeniu sondy.
    nowy_frez(): wymiana / przesunięcie frezu w tulejce -> tylko nowy pomiar długości.
    """

    def __init__(self, kal_czujnika: dict):
        if kal_czujnika.get("format") != "alcnc-czujnik/1":
            raise BladPomiaru("KALIBRACJA", "brak kalibracji czujnika długości")
        self.kal = kal_czujnika
        self.rama = 0
        self.mapa = None          # (skrot, zp_pod, rama)
        self.frez = None          # dict z zmierz_frez
        self.dziennik = []

    def _log(self, s):
        self.dziennik.append(s)

    def nowa_rama(self, powod=""):
        self.rama += 1
        self.mapa = None
        self._log(f"rama {self.rama}: mapa unieważniona ({powod})")

    def nowa_mapa(self, skrot_mapy: str, zp_pod: float):
        self.mapa = (skrot_mapy, zp_pod, self.rama)
        self._log(f"mapa {skrot_mapy} dla ramy {self.rama}, zp_pod {zp_pod:.3f}")

    def wymiana_frezu(self):
        self.frez = None
        self._log("wymiana frezu: pomiar długości wymagany")

    def nowy_frez(self, pomiar: dict):
        if pomiar.get("format") != "alcnc-dlugosc/1":
            raise BladPomiaru("KALIBRACJA", "to nie jest wynik pomiaru długości")
        self.frez = pomiar
        self._log(f"frez {pomiar.get('narzedzie', '')}: z_cz {pomiar['z_cz']:.3f}")

    def oz(self, skrot_mapy: str) -> float:
        if self.mapa is None:
            raise BladPomiaru("MAPA", "brak ważnej mapy dla obecnego ustawienia ramy – zeskanuj")
        if self.mapa[0] != skrot_mapy or self.mapa[2] != self.rama:
            raise BladPomiaru("MAPA", "mapa z innego ustawienia ramy albo inny plik mapy")
        if self.frez is None:
            raise BladPomiaru("FREZ", "brak pomiaru długości obecnego frezu")
        return oz_z_czujnika(self.mapa[1], self.frez["z_cz"], self.kal["D"])

    def do_slownika(self):
        return {"format": "alcnc-sesja/1", "kal": self.kal, "rama": self.rama, "mapa": self.mapa,
                "frez": self.frez, "dziennik": self.dziennik}

    def zapisz(self, sciezka):
        Path(sciezka).write_text(json.dumps(self.do_slownika(), indent=1, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def wczytaj(cls, sciezka):
        d = json.loads(Path(sciezka).read_text(encoding="utf-8"))
        if d.get("format") != "alcnc-sesja/1":
            raise BladPomiaru("KALIBRACJA", "to nie jest plik sesji")
        s = cls(d["kal"])
        s.rama, s.frez, s.dziennik = d["rama"], d["frez"], d["dziennik"]
        s.mapa = tuple(d["mapa"]) if d["mapa"] else None
        return s


# ------------------------------------------------------------------ symulator (testy bez maszyny)
class SimCzujnik:
    """Maszyna + czujnik długości do testów logiki. Z w G53; koniec frezu = z − wysieg_rzecz.

    usterki: 'przerwa' (NC otwarty na stałe), 'zwarty_nc' (NC nigdy się nie otwiera), 'zablokowany' (tłoczek
    wciśnięty), 'brak_no' (przerwa przewodu NO), 'szum' (rozrzut przełączenia ± szum_mm),
    'brak_frezu', 'praca' (przełącznik w PRACA), 'wrzeciono' (wrzeciono się kręci),
    'wrzeciono_w_trakcie' (wrzeciono rusza po pierwszym ruchu – np. ktoś przełączył przełącznik).
    """

    def __init__(self, st: Stanowisko, wysiew=0.0, h_cz=0.0, usterki=(), szum_mm=0.0, seed=1):
        self.st = st
        self.h_cz = h_cz
        self.L = (st.z_cz_nom - h_cz) + wysiew       # przełączenie przy z = h_cz + L
        self.h_akt = h_cz                            # punkt przełączenia bieżącego dotyku (z rozrzutem)
        self.usterki = set(usterki)
        self.szum = szum_mm
        self.rng = random.Random(seed)
        self.x, self.y, self.z = 0.0, 0.0, st.z_bezp
        self.ruchy = 0
        self.min_z = self.z
        self.wpis = []

    def _koniec(self):
        return None if "brak_frezu" in self.usterki else self.z - self.L

    def _wcisniety(self):
        if "zablokowany" in self.usterki:
            return True
        k = self._koniec()
        return (k is not None and abs(self.x - self.st.x) < 1 and abs(self.y - self.st.y) < 1
                and k <= self.h_akt + 1e-9)

    def wejscia(self):
        w = self._wcisniety()
        sonda = (w and "zwarty_nc" not in self.usterki) or "przerwa" in self.usterki
        no = w and "brak_no" not in self.usterki
        wrz = "wrzeciono" in self.usterki or ("wrzeciono_w_trakcie" in self.usterki and self.ruchy > 1)
        return Wejscia(sonda=sonda, czujnik_no=no, pomiar="praca" not in self.usterki, wrzeciono=wrz)

    def jedz(self, x=None, y=None, z=None):
        self.ruchy += 1
        self.x = self.x if x is None else x
        self.y = self.y if y is None else y
        self.z = self.z if z is None else z
        self.min_z = min(self.min_z, self.z)
        self.wpis.append(("G0", self.x, self.y, self.z))

    def szukaj(self, z_cel, posuw):
        self.ruchy += 1
        self.wpis.append(("G38.3", z_cel, posuw))
        if self.wejscia().sonda:
            return True, self.z
        k = self._koniec()
        traf_z = None
        self.h_akt = self.h_cz + (self.rng.uniform(-self.szum, self.szum) if self.szum else 0.0)
        if k is not None and "zwarty_nc" not in self.usterki and abs(self.x - self.st.x) < 1:
            prog = self.h_akt + self.L
            if z_cel <= prog <= self.z:
                traf_z = max(z_cel, prog - 0.002 * max(0.0, posuw / 10.0 - 1.0))   # szybki przejeżdża dalej
        if traf_z is None:
            self.z = z_cel
            self.min_z = min(self.min_z, self.z)
            return False, self.z
        self.z = traf_z
        self.min_z = min(self.min_z, self.z)
        return True, self.z

    def wsuniecie_tloczka(self):
        """Ile tłoczek został wciśnięty poza punkt przełączenia (twardy opór przy skok_tloczka)."""
        return max(0.0, self.h_cz - (self.min_z - self.L))

