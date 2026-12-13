"""Nadzór pracy grblHAL: strumień + deterministyczne reguły w pętli czasu rzeczywistego.

Moduł wspólny dla cnc-beton i cnc-drewno (drewno importuje go z cnc-beton/nadzor).
Ustawienia (F_dop, narzędzie, obroty) podaje każdy projekt ze swoich obliczeń – domyślne poniżej to
wariant B drewna. Zasady (cnc-beton/docs/10, cnc-drewno/docs/11):
- reguły są proste, sprawdzalne i działają lokalnie; żaden model językowy nie jest w tej pętli,
- nadzór może tylko ZWOLNIĆ (nadpisanie posuwu ≤ 100 %), WSTRZYMAĆ ('!') albo przestać wysyłać –
  nigdy nie przyspiesza ponad program, nie wznawia sam po wstrzymaniu, nie wysyła własnych ruchów
  w trakcie zadania,
- E-stop, pętla zezwolenia frezarki i blokady sondy działają bez komputera; awaria nadzoru
  = zwykła praca grblHAL bez nadzoru, nie mniej bezpieczna.
"""
from __future__ import annotations

import math
import statistics
from collections import deque
from dataclasses import dataclass, field

from .protokol import (ALARMY, RT_JOG_ANULUJ, RT_POSUW_MINUS_10, RT_POSUW_PLUS_10, RT_STATUS, RT_WSTRZYMAJ,
                       parsuj_odpowiedz)
from .strumien import Strumien


@dataclass
class Ustawienia:
    """Wartości domyślne = drewno, wariant B; projekt nadpisuje je funkcją `ustawienia()` w scenariusze.py."""
    f_dop: float = 14.5            # N – z docs/02 (ocena('sruba').f_dop); siła szczytowa Fxy w tolerancji
    f_stop: float = 29.0           # N – powyżej: wstrzymanie (2 × f_dop; wariant C to 56 N)
    d_narz: float = 6.35           # mm
    obroty: float = 24000.0
    k_szczyt: float = 2.5          # jak docs/02 – siła szczytowa z mocy średniej
    k_r: float = 1.0
    sprawnosc: float = 0.6         # η silnika frezarki: P_mech = η·ΔP_el [KALIBRACJA T-4]
    p_jalowy: float = 150.0        # W, bieg jałowy [KALIBRACJA T-4, przed każdym zadaniem]
    szum: float = 3.0              # W, odchylenie odczytu mocy
    ov_min: int = 50               # % – niżej nie zwalnia, tylko wstrzymuje
    przerwa_ov: float = 0.6        # s między kolejnymi zmianami nadpisania
    powrot_po: float = 2.0         # s z siłą < 0,7 f_dop, zanim wróci o +10 % (maks. 100 %)
    zlamany_po: float = 2.0        # s bez mocy skrawania przy oczekiwanym skrawaniu -> wstrzymanie
    u_min: float = 0.05            # J/mm³ – najmniejsza energia drewna (docs/02 U_ZAKRES)
    czujnik_martwy: float = 1.0    # s bez odczytu -> adaptacja wyłączona
    okres_statusu: float = 0.1     # s
    szybki: float = 3000.0         # mm/min – `$110`, rozróżnia G0 od G1 w raporcie
    adaptacja: bool = True         # False = tylko zapis mocy/siły (porównanie „bez nadzoru”)
    # Co znaczy litera P w Pn raportu w trakcie pracy. False (drewno): krążek NC wpięty w gniazdo – P = usterka.
    # True (beton, docs/04): schowana sonda boczna rozwiera obwód (S_dep), więc P ma być widoczne przez całe
    # zadanie, a usterką jest jego BRAK (sonda rozłożona albo przewód zwarty do GND).
    sonda_schowana_pn: bool = False
    skok_z: float = 100.0          # mm – pełny skok Z; licznik cykli sprężyny przeciwwagi (docs/17)
    # grblHAL wysyła `ok`, gdy linia trafi do planera, a cykl startuje dopiero w następnym obiegu pętli
    # (protocol.c: protocol_auto_cycle_start po przetworzeniu linii). Raport Idle po ostatnim `ok` nie dowodzi
    # więc końca ruchu. `G4 P0` na końcu: mc_dwell → protocol_buffer_synchronize, czyli `ok` tej linii przychodzi
    # dopiero przy pustym planerze (motion_control.c). True w betonie; drewno (domyślne) – bez zmian.
    synchronizacja: bool = False
    wybieg_s: float = 0.0          # s – postój po sekcji przed ręcznym rozłożeniem sondy (beton: parametry.py)


@dataclass
class Wynik:
    koniec: str = "?"               # zakonczone / wstrzymane / alarm / błąd / limit czasu
    zdarzenia: list = field(default_factory=list)
    probki: list = field(default_factory=list)    # (t, stan, x, y, z, posuw, ov, moc, sila)
    pozycja_prb: tuple | None = None
    czas: float = 0.0
    droga_z_mm: float = 0.0        # suma |ΔZ| z raportów stanu – zużycie sprężyny przeciwwagi (docs/17)


class Nadzorca:
    def __init__(self, transport, czujnik=None, ust: Ustawienia | None = None, dt=0.02):
        self.tr = transport
        self.cz = czujnik
        self.u = ust or Ustawienia()
        self.dt = dt
        # Transport z zegarem (`czas()`, port szeregowy) – progi czasowe reguł liczone w czasie rzeczywistym;
        # bez niego (wirtualny grblHAL) czas to suma kroków symulacji.
        self._zegar = getattr(transport, "czas", None)
        self._t0 = self._zegar() if self._zegar else 0.0
        self.t = 0.0
        self.stan = None
        self.wco = None
        self.ov = 100
        self._t_ov = -1e9
        self._t_niska = None
        self._t_bez_mocy = None
        self._adaptacja = czujnik is not None
        self._t_status = -1e9
        self.nr_statusu = 0
        self.droga_z = 0.0
        self._poprz_mpos = None
        self._sily = deque(maxlen=3)       # mediana z 3 odczytów – pojedynczy szum nie zmienia posuwu
        self._t_odczyt = None
        self.w = Wynik()

    # ----------------------------------------------------------- narzędzia
    def zdarzenie(self, typ, opis, **dane):
        self.w.zdarzenia.append({"t": round(self.t, 3), "typ": typ, "opis": opis, **dane})

    def rt(self, b):
        self.tr.zapisz(b)

    def vc(self):
        return math.pi * self.u.d_narz * 1e-3 * self.u.obroty / 60.0

    def sila_z_mocy(self, p_el):
        """Szczytowa Fxy [N] z mocy elektrycznej: (P − P_jałowy)·η / vc · k_szczyt · √(1 + k_r²)."""
        dp = max(0.0, p_el - self.u.p_jalowy)
        return dp * self.u.sprawnosc / self.vc() * self.u.k_szczyt * math.sqrt(1 + self.u.k_r**2)

    def _skrawa(self):
        """Czy wg raportu narzędzie powinno skrawać (G1, wrzeciono, poniżej wierzchu) i jaka moc minimalna."""
        s = self.stan
        if not s or s.stan != "Run" or not s.posuw or not s.obroty or s.mpos is None:
            return False, 0.0
        if s.posuw >= 0.95 * self.u.szybki:
            return False, 0.0
        z = s.pozycja_robocza(self.wco)[2]
        if z > -0.2:
            return False, 0.0
        dp_min = self.u.u_min * self.u.d_narz * (-z) * s.posuw / 60.0 / self.u.sprawnosc
        return True, dp_min

    # ----------------------------------------------------------- reguły
    def _odpowiedz(self, linia, strumien):
        rodzaj, wart = parsuj_odpowiedz(linia)
        if rodzaj in ("ok", "error"):
            if strumien:
                strumien.potwierdz(rodzaj, wart)
            if rodzaj == "error":
                # linie za błędną są już w buforze i wykonałyby się – wstrzymaj i oddaj decyzję człowiekowi
                self.rt(RT_WSTRZYMAJ)
                self.zdarzenie("STOP", f"error:{wart} – strumień zatrzymany, ruch wstrzymany. Linie wysłane przed "
                                       "błędem zostały w buforze sterownika: NIE wznawiać (~), tylko reset (Ctrl-X) "
                                       "i ocena przez operatora", kod=wart)
                self.w.koniec = "błąd"
        elif rodzaj == "alarm":
            if strumien:
                strumien.zatrzymaj(f"ALARM:{wart}")
            self.zdarzenie("STOP", f"ALARM:{wart} {ALARMY.get(wart, '')} – strumień zatrzymany", kod=wart)
            self.w.koniec = "alarm"
        elif rodzaj == "status" and wart:
            self.stan = wart
            self.nr_statusu += 1
            if wart.mpos:
                if self._poprz_mpos is not None:
                    self.droga_z += abs(wart.mpos[2] - self._poprz_mpos[2])
                self._poprz_mpos = wart.mpos
            if wart.wco:
                self.wco = wart.wco
            if wart.ov:
                self.ov = int(wart.ov[0])
        elif rodzaj == "sonda":
            self.w.pozycja_prb = wart[0] if wart[1] else None

    def _regula_sondy(self, strumien):
        s = self.stan
        if not (s and s.stan == "Run" and s.obroty):
            return
        if ("P" in s.pn) == self.u.sonda_schowana_pn:
            return
        self.rt(RT_WSTRZYMAJ)
        if self.u.sonda_schowana_pn:
            powod = "sonda nie jest schowana w trakcie pracy"
            opis = ("brak Pn:P przy pracującej frezarce – sonda boczna nie jest schowana albo przewód sondy zwarty "
                    "(schowana sonda ma dawać Pn:P: łącznik S_dep rozwarty, $6=1 – docs/04)")
        else:
            powod = "sonda aktywna w trakcie pracy"
            opis = "sonda/krążek aktywny przy pracującej frezarce (Pn:P) – sprawdzić gniazdo GX16"
        if strumien:
            strumien.zatrzymaj(powod)
        self.zdarzenie("WSTRZYMANIE", opis)
        self.w.koniec = "wstrzymane"

    def _reguly_mocy(self, strumien):
        if not self._adaptacja:
            return
        odczyt = self.cz.odczyt(self.t)
        if odczyt is None or self.t - odczyt[0] > self.u.czujnik_martwy:
            self._adaptacja = False
            self.zdarzenie("UWAGA", "czujnik mocy nie odpowiada – adaptacja posuwu wyłączona, nadpisanie bez zmian "
                                    "(nie rośnie); reszta reguł działa")
            return
        t_p, p = odczyt
        if t_p != self._t_odczyt:
            self._t_odczyt = t_p
            self._sily.append(self.sila_z_mocy(p))
        F = statistics.median(self._sily)
        s = self.stan
        if s and s.mpos:
            x, y, z = s.pozycja_robocza(self.wco)
            self.w.probki.append((round(self.t, 3), s.stan, x, y, z, s.posuw, self.ov, round(p, 1), round(F, 2)))
        if not s or s.stan != "Run" or not self.u.adaptacja:
            self._t_niska = self._t_bez_mocy = None
            return
        # R3: siła za duża
        if F > self.u.f_stop or (F > 1.2 * self.u.f_dop and self.ov <= self.u.ov_min):
            self.rt(RT_WSTRZYMAJ)
            if strumien:
                strumien.zatrzymaj("siła skrawania")
            powod = (f"> f_stop {self.u.f_stop:.0f} N" if F > self.u.f_stop
                     else f"> 1,2·F_dop przy posuwie już {self.ov} %")
            self.zdarzenie("WSTRZYMANIE", f"siła ~{F:.0f} N {powod} – sęk / tępy frez / zły CAM", sila=F)
            self.w.koniec = "wstrzymane"
            return
        if F > self.u.f_dop and self.ov > self.u.ov_min and self.t - self._t_ov >= self.u.przerwa_ov:
            self.rt(RT_POSUW_MINUS_10)
            self.ov -= 10
            self._t_ov = self.t
            self._t_niska = None
            self.zdarzenie("POSUW", f"siła ~{F:.1f} N > F_dop {self.u.f_dop:.1f} N -> nadpisanie {self.ov} %", sila=F)
        # R4: powrót tylko w trakcie skrawania (szybkie przejazdy nie „uczą” posuwu), nigdy powyżej 100 %
        skrawa, dp_min = self._skrawa()
        if skrawa and F < 0.7 * self.u.f_dop and self.ov < 100:
            self._t_niska = self._t_niska if self._t_niska is not None else self.t
            if self.t - self._t_niska >= self.u.powrot_po and self.t - self._t_ov >= self.u.przerwa_ov:
                self.rt(RT_POSUW_PLUS_10)
                self.ov += 10
                self._t_ov = self.t
                self._t_niska = self.t
                self.zdarzenie("POSUW", f"siła ~{F:.1f} N niska -> nadpisanie {self.ov} %", sila=F)
        else:
            self._t_niska = None
        # R5: frez złamany / wysunięty / brak materiału
        if skrawa and dp_min > 4 * self.u.szum and p - self.u.p_jalowy < 0.5 * dp_min:
            self._t_bez_mocy = self._t_bez_mocy if self._t_bez_mocy is not None else self.t
            if self.t - self._t_bez_mocy >= self.u.zlamany_po:
                self.rt(RT_WSTRZYMAJ)
                if strumien:
                    strumien.zatrzymaj("brak skrawania")
                self.zdarzenie("WSTRZYMANIE", f"brak mocy skrawania przez {self.u.zlamany_po:g} s przy G1 poniżej "
                                              "wierzchu – frez złamany / wysunięty z tulejki / brak materiału")
                self.w.koniec = "wstrzymane"
        else:
            self._t_bez_mocy = None

    # ----------------------------------------------------------- pętla
    def _tik(self, strumien=None):
        if strumien:
            strumien.pompuj()
        self.tr.krok(self.dt)
        self.t = self._zegar() - self._t0 if self._zegar else self.t + self.dt
        if self.t - self._t_status >= self.u.okres_statusu:
            self.rt(RT_STATUS)
            self._t_status = self.t
        for linia in self.tr.czytaj_linie():
            self._odpowiedz(linia, strumien)

    def _z_synchronizacja(self, linie):
        return list(linie) + (["G4 P0"] if self.u.synchronizacja else [])

    def wykonaj(self, program, t_max=3600.0):
        st = Strumien(self._z_synchronizacja(program), self.tr)
        self.w.koniec = "?"
        while self.t < t_max:
            self._tik(st)
            if self.w.koniec in ("alarm", "błąd", "wstrzymane"):
                break
            self._regula_sondy(st)
            if self.w.koniec == "wstrzymane":
                break
            self._reguly_mocy(st)
            if self.w.koniec == "wstrzymane":
                break
            if st.skonczony and self.stan and self.stan.stan == "Idle" and not st.zatrzymany:
                self.w.koniec = "zakonczone"
                break
        else:
            self.w.koniec = "limit czasu"
        self.w.czas = round(self.t, 2)
        self.w.droga_z_mm = round(self.droga_z, 2)
        if self.tr.__dict__.get("przepelnienie"):
            self.zdarzenie("BŁĄD", "przepełnienie bufora RX – strumień nie liczy znaków poprawnie")
        return self.w

    # ----------------------------------------------------------- kontrole poza zadaniem (zgubione kroki)
    def _czekaj_bezczynny(self, t_max=120.0):
        """Czeka na stan Idle/Alarm z raportu wysłanego PO rozpoczęciu czekania (stary raport nie liczy się)."""
        t0, nr0 = self.t, self.nr_statusu
        while self.t - t0 < t_max:
            self._tik()
            if self.nr_statusu >= nr0 + 2 and self.stan.stan in ("Idle", "Alarm"):
                return self.stan.stan
        return "limit"

    def wejscie_sondy(self):
        """Stan wejścia sondy (litera P w Pn) z raportu wysłanego po zatrzymaniu maszyny."""
        self._czekaj_bezczynny()
        return "P" in self.stan.pn

    def wyslij(self, linie):
        st = Strumien(self._z_synchronizacja(linie), self.tr)
        while not st.skonczony:
            self._tik(st)
            if st.zatrzymany:
                break
        return self._czekaj_bezczynny()

    def punkt_krancowki(self, os_="X", start=-240.0, droga=10.0, szybko=60.0, wolno=3.0, odjazd=0.5):
        """MPos zadziałania krańcówki: dojazd $J szybko, odjazd, drugi dojazd wolno, odczyt Pn w raporcie.

        Rozdzielczość ≈ wolno/60 · okres_statusu (3 mm/min, 0,1 s -> 0,005 mm). Wymaga $21=0 (twarde krańcówki
        wyłączone) na czas testu – inaczej grblHAL zgłosi ALARM:1 przy dotknięciu."""
        i = "XYZ".index(os_)
        self.wyslij(["G90", f"G0 {os_}{start:.3f}"])
        wynik = None
        for posuw, d in ((szybko, droga), (wolno, 2 * odjazd)):
            self.tr.zapisz(f"$J=G91 {os_}{-d:.3f} F{posuw:g}\n".encode())
            t0, nr0 = self.t, self.nr_statusu
            wynik = None
            while self.t - t0 < d / posuw * 60 + 2:
                self._tik()
                if self.nr_statusu >= nr0 + 2 and os_ in self.stan.pn:
                    self.rt(RT_JOG_ANULUJ)
                    wynik = self.stan.mpos[i]
                    break
            if wynik is None:
                self.rt(RT_JOG_ANULUJ)
                return None
            self._czekaj_bezczynny()
            self.wyslij(["G91", f"G0 {os_}{odjazd:.3f}", "G90"])
        return wynik

    def punkt_krazka(self, x=0.0, y=0.0, z_start=5.0, zakres=20.0, posuw=60.0):
        """MPos Z dotknięcia krążka w tym samym XY (G38.2)."""
        self.w.pozycja_prb = None
        self.wyslij(["G90", f"G0 Z{z_start:.3f}", f"G0 X{x:.3f} Y{y:.3f}", f"G38.2 Z{z_start - zakres:.3f} F{posuw:g}",
                     f"G0 Z{z_start:.3f}"])
        return self.w.pozycja_prb[2] if self.w.pozycja_prb else None


def kontrola_zgubionych_krokow(przed: dict, po: dict, tol=0.05):
    """Porównanie punktów odniesienia przed i po zadaniu. Zwraca listę (oś, różnica, ok)."""
    wyn = []
    for k in przed:
        if przed[k] is None or po.get(k) is None:
            wyn.append((k, None, False))
            continue
        d = po[k] - przed[k]
        wyn.append((k, d, abs(d) <= tol))
    return wyn
