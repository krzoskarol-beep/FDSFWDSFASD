"""Ścieżki na fizyczny sprzęt: wzorzec z geometrii, czujnik mocy, port szeregowy, dziennik i licznik."""
import json
from types import SimpleNamespace

import pytest


def test_wzorzec_na_porcie_z_geometrii_nie_z_symulacji():
    """Transport szeregowy nie ma własnego wzorca – uruchom ma wziąć ten z geometria.WZORZEC_G54,
    a nie domyślny (150, 60) ze świata wirtualnego sterownika."""
    import geometria as GE
    from nadzor.__main__ import wzorzec_z_geometrii
    wz = wzorzec_z_geometrii()
    assert [(w.x, w.y) for w in wz] == list(GE.WZORCE_G54)       # S7 i S7b (obrót ramy)
    assert wz[0].x == GE.WZORZEC_G54[0] and wz[0].y == GE.WZORZEC_G54[1]
    assert all((w.pol, w.skos, w.h) == GE.WZORZEC_WYM for w in wz)


class _PortLinii:
    def __init__(self, linie):
        self.linie = list(linie)

    def czytaj_linie(self):
        w, self.linie = self.linie, []
        return w


def test_czujnik_szeregowy_parsuje_moc_i_pamieta_czas_probki():
    from nadzor.czujnik import CzujnikSzeregowy
    cz = CzujnikSzeregowy(_PortLinii(["# RP2040 start", "183,4", "smieci", ""]))
    assert cz.odczyt(10.0) == (10.0, 183.4)
    assert cz.bledne == 1
    assert cz.odczyt(11.0) == (10.0, 183.4)          # brak nowych linii: próbka starzeje się (nadzór to wykryje)
    cz.tr = _PortLinii(["250.0"])
    assert cz.odczyt(11.5) == (11.5, 250.0)


class FalszywyPortGrbl:
    """grblHAL po kablu: odpowiada `ok` i raportem na `?`, ale nie ma atrybutów wirtualnego sterownika.
    M66 jak w grblHAL (gcode.c, report.c): bez odpowiedzi tekstowej, wynik w #5399 i raz w polu `|In:`
    najbliższego raportu. `piny` – stan wejść pomocniczych (-1 = wejście niedostępne / brak portu)."""

    def __init__(self, piny=None, stary_format=False, m66_nieobslugiwane=False):
        self.wyj = []
        self.mpos = [0.0, 0.0, -2.0]
        self.piny = {0: 0, 1: 1} if piny is None else piny
        self.stary_format = stary_format            # wymyślona odpowiedź `[PIN:n:v]` – grblHAL jej nie wysyła
        self.m66_nieobslugiwane = m66_nieobslugiwane
        self.var5399, self.raport_m66 = -2, False

    def zapisz(self, dane):
        if dane == b"?":
            wej = ""
            if self.raport_m66 and self.var5399 > -2:
                wej, self.raport_m66 = f"|In:{self.var5399}", False
            self.wyj.append(f"<Idle|MPos:{','.join(f'{v:.3f}' for v in self.mpos)}|FS:0,0{wej}>")
            return
        for ln in dane.decode().splitlines():
            s = ln.strip()
            if not s:
                continue
            if s.startswith("M66"):
                if self.m66_nieobslugiwane:
                    self.wyj.append("error:20")
                    continue
                p = int(s.split("P")[1].split()[0])
                if self.stary_format:
                    self.wyj.append(f"[PIN:{p}:{self.piny.get(p, 0)}]")
                else:
                    self.var5399, self.raport_m66 = self.piny.get(p, -1), True
            elif "G38" in s:
                self.wyj.append(f"[PRB:{self.mpos[0]:.3f},{self.mpos[1]:.3f},{self.mpos[2]:.3f}:1]")
            self.wyj.append("ok")

    def czytaj_linie(self):
        w, self.wyj = self.wyj, []
        return w

    def krok(self, dt):
        pass


def test_maszyna_grbl_na_porcie_szeregowym():
    import geometria as G
    from autolevel.dlugosc_frezu import Wejscia
    from autolevel.grbl_maszyna import MaszynaGrbl
    m = MaszynaGrbl(FalszywyPortGrbl())
    m.jedz(x=G.CZUJNIK_DL_G54[0], y=G.CZUJNIK_DL_G54[1])        # koniec dopiero po Idle, nie po samym `ok`
    assert m.szukaj(-60.0, 100.0) == (True, -2.0)
    w = m.wejscia()                                            # raport bez segmentu Pn nie wywraca odczytu
    assert w == Wejscia(sonda=False, czujnik_no=False, pomiar=True, wrzeciono=False)
    w = MaszynaGrbl(FalszywyPortGrbl(piny={0: 1, 1: 0})).wejscia()
    assert (w.czujnik_no, w.pomiar) == (True, False)


@pytest.mark.parametrize("port,kod", [
    (dict(stary_format=True), "BRAK_M66"),          # `[PIN:n:v]` nie jest odczytem – nie zgadujemy stanu
    (dict(piny={0: -1, 1: 1}), "BRAK_M66"),         # #5399 = -1: wejście nieskonfigurowane w firmware
    (dict(m66_nieobslugiwane=True), "BLAD_STEROWNIKA"),
])
def test_m66_bez_wyniku_przerywa_pomiar(port, kod):
    """Brak wyniku M66 to błąd, nie „przełącznik w PRACA”: inaczej usterka firmware wyglądałaby jak BLOKADA."""
    from autolevel.dlugosc_frezu import BladPomiaru
    from autolevel.grbl_maszyna import MaszynaGrbl
    m = MaszynaGrbl(FalszywyPortGrbl(**port))
    with pytest.raises(BladPomiaru) as e:
        m.wejscia()
    assert e.value.kod == kod


def test_wirtualny_m66_jak_grblhal():
    """Wirtualny sterownik: M66 bez odpowiedzi tekstowej, `|In:` tylko w najbliższym raporcie, L wymagane."""
    from nadzor.wirtualny import WirtualnyGrbl
    g = WirtualnyGrbl()
    assert "|In:" not in g.raport()                  # przed pierwszym M66 (#5399 = -2) pola nie ma
    assert g._parsuj("M66 P0 L0") == "ok"
    assert not any(s.startswith("[") for s in g.wyjscie)
    assert g.raport().endswith("|In:0>")
    assert "|In:" not in g.raport()
    assert g._parsuj("M66 P0") == "error:28"


def test_cli_pomiar_frez_zapisuje_sesje(tmp_path, monkeypatch):
    import nadzor.__main__ as NM
    from autolevel.__main__ import main
    from autolevel.dlugosc_frezu import Sesja, Stanowisko
    from autolevel.grbl_maszyna import WirtualnyCzujnik
    st = Stanowisko()
    ster = WirtualnyCzujnik(st, h_cz=0.0)
    monkeypatch.setattr(NM, "TransportSzeregowy", lambda port: ster)
    kal = tmp_path / "kal.json"
    kal.write_text(json.dumps({"format": "alcnc-czujnik/1", "D": -4.0}), encoding="utf-8")
    sesja = tmp_path / "sesja.json"
    assert main(["pomiar-frez", "--port", " wirtualny", "--sesja", str(sesja),
                 "--kalibracja", str(kal), "--narzedzie", "frez A"]) == 0
    s = Sesja.wczytaj(sesja)
    assert s.frez["narzedzie"] == "frez A"
    assert s.frez["z_cz"] == pytest.approx(st.z_cz_nom, abs=0.05)


def test_licznik_serwisu_sumuje_cykle_sprezyny(tmp_path):
    from nadzor.analiza import aktualizuj_licznik
    w = SimpleNamespace(czas=12.0, droga_z_mm=400.0, probki=[])
    p = tmp_path / "serwis.json"
    aktualizuj_licznik(p, w, skok_z=100.0)
    licz = aktualizuj_licznik(p, w, skok_z=100.0)
    assert licz["zadania"] == 2
    assert licz["cykle_sprezyny"] == pytest.approx(4.0)       # 2 zadania × 400 mm / (2 × 100 mm)


def test_nadzor_liczy_droge_z_z_raportow():
    from nadzor.scenariusze import uruchom
    w = uruchom("S1")["wynik"]
    assert w.droga_z_mm > 0


def _cam(n=2):
    L = ["G21 G90", "M3 S25000", "G4 P1", "G0 Z5"]
    for i in range(n):
        y = 80.0 + 20.0 * i
        L += [f"G0 X80 Y{y:.0f}", "G1 Z-0.50 F100", "G1 X160 F600", "G0 Z5"]
    return L + ["M5", "M30"]


def test_uruchom_zapisuje_dziennik_i_licznik(tmp_path):
    from datetime import datetime, timezone

    from autolevel import sim as S
    from autolevel import toolcal
    from autolevel.config import Konfiguracja
    from autolevel.cykl import SONDA_DZ
    from autolevel.przebieg import skanuj
    from nadzor.__main__ import uruchom_na_porcie
    from nadzor.nadzorca import Nadzorca
    from nadzor.scenariusze import WirtualnyGrblBeton, ustawienia
    from nadzor.wirtualny import Material
    pw = S.nachylona(ax=0.004, ay=-0.002)
    cfg = Konfiguracja()
    m, _ = skanuj(pw, cfg, x0=70, x1=170, y0=70, y1=150, krok=50, maszyna=S.SimMaszyna(pw, sonda_dz=SONDA_DZ))
    mapa = tmp_path / "mapa.json"
    m.zapisz(mapa)
    kal = tmp_path / "kal.json"
    toolcal.zapisz({"format": "alcnc-toolcal/1", "oz": 15.0, "mapa": m.skrot(), "rozrzut": 0.0,
                    "punkty": [], "narzedzie": "test"}, kal)
    z = tmp_path / "zadanie.nc"
    z.write_text("\n".join(_cam()) + "\n", encoding="utf-8")
    wer = tmp_path / "wer.json"
    wer.write_text(json.dumps({"format": "alcnc-verify/1", "mapa": m.skrot(), "ok": True, "max_abs_delta": 0.01,
                               "utworzono": datetime.now(timezone.utc).isoformat()}), encoding="utf-8")
    mg = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0))
    n = Nadzorca(mg, None, ustawienia())
    dz, licz = tmp_path / "dziennik.jsonl", tmp_path / "serwis.json"
    a = SimpleNamespace(bez_czujnika=True, czujnik=None, mapa=str(mapa), kalibracja=str(kal),
                        weryfikacja=str(wer), bez_weryfikacji=False, plik=str(z), kontury=2, port=None,
                        dziennik=str(dz), licznik=str(licz))
    kod, wyn = uruchom_na_porcie(a, nadzorca=n, pytaj=lambda t: None)
    assert kod == 0 and wyn["koniec"] == "zakonczone"
    assert dz.is_file() and dz.stat().st_size > 0
    s = json.loads(licz.read_text(encoding="utf-8"))
    assert s["zadania"] == 1 and s["droga_z_mm"] > 0 and s["cykle_sprezyny"] > 0


class _PortZRuchem:
    """grblHAL po kablu z ruchem trwającym `n_run` raportów: najpierw stary raport Idle (wysłany zanim sterownik
    przyjął linię), potem `ok`, potem Run, na końcu Idle."""

    def __init__(self, n_run=5):
        self.wyj = ["<Idle|MPos:0.000,0.000,0.000|FS:0,0>"]       # raport sprzed ruchu, już w buforze portu
        self.n_run = n_run
        self.ruch = False
        self.raporty_run = 0

    def zapisz(self, dane):
        if dane == b"?":
            if self.ruch and self.raporty_run < self.n_run:
                self.raporty_run += 1
                self.wyj.append("<Run|MPos:1.000,0.000,0.000|FS:500,0>")
            else:
                self.ruch = False
                self.wyj.append("<Idle|MPos:5.000,0.000,0.000|FS:0,0>")
            return
        for ln in dane.decode().splitlines():
            if ln.strip():
                self.ruch = True
                self.wyj.append("ok")

    def czytaj_linie(self):
        w, self.wyj = self.wyj, []
        return w

    def krok(self, dt):
        pass


def test_koniec_ruchu_dopiero_po_idle_nowszym_niz_ok():
    """Raport Idle sprzed przyjęcia linii nie może zakończyć czekania – maszyna jeszcze jedzie."""
    from autolevel.grbl_maszyna import MaszynaGrbl
    port = _PortZRuchem(n_run=5)
    MaszynaGrbl(port)._ruchy(["G90", "G53 G0 X5"])
    assert port.raporty_run == 5 and not port.ruch


class _PortGrblHAL:
    """grblHAL po kablu jak w źródłach: `ok` ruchu przy przyjęciu do planera, cykl startuje dopiero po `zwloka`
    raportach (Idle w tym czasie), ruch trwa `n_run` raportów; `ok` dla G4 dopiero przy pustym planerze."""

    def __init__(self, n_run=5, zwloka=2):
        self.wyj, self.n_run, self.zwloka = [], n_run, zwloka
        self.do_startu = self.run = self.g4 = 0
        self.skonczone = 0

    def _rap(self, stan):
        self.wyj.append(f"<{stan}|MPos:0.000,0.000,0.000|FS:0,0|Pn:P>")

    def zapisz(self, dane):
        if dane == b"?":
            if self.do_startu:
                self.do_startu -= 1
                if not self.do_startu:
                    self.run = self.n_run
                self._rap("Idle")                      # planer pełny, cykl jeszcze nie ruszył
            elif self.run:
                self.run -= 1
                if self.run:
                    self._rap("Run")
                else:
                    self.skonczone += 1
                    self.wyj += ["ok"] * self.g4
                    self.g4 = 0
                    self._rap("Idle")
            else:
                self._rap("Idle")
            return
        for ln in dane.decode().splitlines():
            s = ln.replace(" ", "").upper()
            if not s:
                continue
            if s.startswith("G4"):
                if self.do_startu or self.run:
                    self.g4 += 1
                    continue
            elif any(o in s for o in "XYZ"):
                if not (self.do_startu or self.run):
                    self.do_startu = self.zwloka
            self.wyj.append("ok")

    def czytaj_linie(self):
        w, self.wyj = self.wyj, []
        return w

    def krok(self, dt):
        pass


def test_koniec_ruchu_po_synchronizacji_g4_nie_po_idle_przed_startem_cyklu():
    """P5 i N1 (docs/19 pkt 12): raport Idle po ostatnim `ok`, ale przed startem cyklu, nie kończy ruchu."""
    from autolevel.grbl_maszyna import MaszynaGrbl
    from nadzor.nadzorca import Nadzorca
    from nadzor.scenariusze import ustawienia
    port = _PortGrblHAL()
    MaszynaGrbl(port)._ruchy(["G90", "G53 G0 X5"])
    assert port.skonczone == 1 and not port.run
    port = _PortGrblHAL()
    n = Nadzorca(port, None, ustawienia())
    assert n.wykonaj(["G90", "G0 X5"]).koniec == "zakonczone"
    assert port.skonczone == 1 and not port.run
    port = _PortGrblHAL()
    n = Nadzorca(port, None, ustawienia())
    assert n.wyslij(["G90", "G0 X5"]) == "Idle" and port.skonczone == 1


def test_po_sekcji_postoj_na_wybieg_przed_rozlozeniem_sondy():
    """Po M5 frez wybiega; polecenie „ROZŁÓŻ sondę” dopiero po G4 P<wybieg> (parametry.WYBIEG_FREZARKI_S)."""
    import parametry as P
    from nadzor import sekcje as S
    from nadzor.scenariusze import ustawienia
    wyslane = []

    class _N:
        u = ustawienia()
        w = SimpleNamespace(zdarzenia=[])

        def wyslij(self, linie):
            wyslane.append(list(linie))

        def wykonaj(self, sek):
            wyslane.append("SEKCJA")
            return SimpleNamespace(koniec="zakonczone")

    pomiary = []

    def pomiar(n, wz, sonda=None):
        pomiary.append(list(wyslane))
        return [{"a": 0.0} for _ in wz]
    sonda = SimpleNamespace(dx=60.0, dy=0.0, dz=-15.0)
    prog = ["G21 G90", "M3 S25000", "G0 X10 Y10", "G1 Z-0.5 F100", "G1 X20 F600", "G0 Z5", "M5", "M30"]
    bez_ruchu = {"d": [(0.0, 0.0)], "kat": 0.0, "rozciagniecie": 0.0, "max": 0.0, "punkt": (0, 0), "w_punkcie": (0, 0)}
    orig_pomiar, orig_ruch = S.pomiar_wzorca, S.ruch_ramy
    S.pomiar_wzorca, S.ruch_ramy = pomiar, lambda a, b, w, p: bez_ruchu
    try:
        assert S.wykonaj_sekcjami(_N(), None, prog, sonda=sonda)["koniec"] == "zakonczone"
    finally:
        S.pomiar_wzorca, S.ruch_ramy = orig_pomiar, orig_ruch
    assert pomiary[1][-2:] == ["SEKCJA", [f"G4 P{P.WYBIEG_FREZARKI_S:g}"]]
