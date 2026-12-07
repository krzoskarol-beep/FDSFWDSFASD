"""Nadzór pracy grblHAL – beton (docs/10, docs/11): ustawienia z obliczeń, granice uprawnień, scenariusze."""
import pytest

from nadzor import protokol as PR
from nadzor.analiza import prompt_dla_ai
from nadzor.nadzorca import Nadzorca
from nadzor.scenariusze import (SCENARIUSZE, WirtualnyGrblBeton, WzorzecPosadzki, przesuniecie_ramy, program_rowki,
                                uruchom, ustawienia)
from nadzor.wirtualny import CzujnikMocy, Material


def test_ustawienia_z_obliczen_betonu():
    u = ustawienia()
    import weryfikacja as W
    ps = W.poslizg()
    assert W.ocena(W.REK)["f_dop"] == pytest.approx(42.4, abs=0.5)       # baza z torem 2080 i stopkami (K1)
    assert u.f_dop == pytest.approx(min(W.ocena(W.REK)["f_dop"], ps["F_obrot"] / 2))
    assert u.f_dop == pytest.approx(39.0, abs=0.5)                       # wiąże połowa siły ruszenia ramy z obrotem
    assert u.f_stop == pytest.approx(min(2 * u.f_dop, 0.8 * ps["F_obrot"]))
    assert u.f_stop < ps["F_obrot"] < ps["F_slizg"]
    assert (u.d_narz, u.obroty, u.k_szczyt, u.u_min) == (6.0, 25000.0, 1.0, 2.0)


def test_sila_z_mocy_zgodna_z_docs02():
    """Moc z u = 5,6 J/mm³ przy przejeździe B -> siła wariantu B (30 N) – ten sam model co docs/02."""
    u = ustawienia()
    n = Nadzorca(None, None, u)
    p_mech = 5.6 * 6.0 * 0.5 * 600 / 60
    assert n.sila_z_mocy(u.p_jalowy + p_mech / u.sprawnosc) == pytest.approx(30.0, rel=0.03)


def test_wzorzec_geometria_i_przesuniecie():
    wz = WzorzecPosadzki()
    (_, x0, y0), (_, xs, ys), (_, xt, yt) = wz.punkty()
    assert wz.wysokosc(x0, y0) == wz.h
    assert wz.wysokosc(xs + 0.3, ys) == pytest.approx(wz.wysokosc(xs, ys) - 0.3)
    przed = {"wierzch": 8.0, "skos X": 4.0, "skos Y": 4.0}
    po = {"wierzch": 8.1, "skos X": 3.8, "skos Y": 4.1}        # rama podniesiona o 0,1 i przesunięta o +0,3 w X
    assert przesuniecie_ramy(przed, po) == pytest.approx((0.3, 0.0))
    assert przesuniecie_ramy(przed, {**po, "skos Y": None}) is None


def test_poslizg_ramy_nie_rusza_krancowek():
    m = WirtualnyGrblBeton(Material(d_narz=6.0), usterki={"poslizg_ramy": (1, 0.5, 0.0)})
    n = Nadzorca(m, None, ustawienia())
    przed = n.punkt_krancowki("X")
    n.wyslij(["G90", "G0 X0"])
    assert m.rama == [0.5, 0.0]
    assert n.punkt_krancowki("X") == pytest.approx(przed, abs=0.01)


def test_uzbroj_liczy_usterke_od_biezacej_linii():
    m = WirtualnyGrblBeton()
    n = Nadzorca(m, None, ustawienia())
    n.wyslij(["G90", "G0 X1", "G0 X2"])
    m.uzbroj({"alarm_linia": 2, "zgubione_kroki": (5, 0.1, 0, 0)})
    assert m.u["alarm_linia"] == m.wykonane + 2 and m.u["zgubione_kroki"][0] == m.wykonane + 5


class Rejestrator:
    def __init__(self, m):
        self.m, self.rt, self.ov_max = m, [], 100

    def zapisz(self, b):
        if len(b) == 1 and (b[0] in (0x18, 0x7E, 0x21, 0x3F, 0x85) or 0x90 <= b[0] <= 0x9F):
            self.rt.append(b)
        self.m.zapisz(b)
        self.ov_max = max(self.ov_max, self.m.ov)

    def czytaj_linie(self):
        return self.m.czytaj_linie()

    def krok(self, dt):
        self.m.krok(dt)


@pytest.mark.parametrize("mat", [dict(u=4.0), dict(u=8.0), dict(u=12.0), dict(u=5.0, sek=(0.0, -60.0, 8.0, 15.0))])
def test_nadzor_tylko_zwalnia_i_wstrzymuje(mat):
    m = WirtualnyGrblBeton(Material(d_narz=6.0, **mat))
    r = Rejestrator(m)
    ust = ustawienia()
    Nadzorca(r, CzujnikMocy(m, p_jalowy=ust.p_jalowy, sprawnosc=ust.sprawnosc), ust).wykonaj(program_rowki())
    assert set(r.rt) <= {PR.RT_STATUS, PR.RT_WSTRZYMAJ, PR.RT_POSUW_MINUS_10, PR.RT_POSUW_PLUS_10}
    assert r.ov_max <= 100 and m.ov >= ust.ov_min


@pytest.fixture(scope="module")
def sc():
    return {s[0]: uruchom(s[0]) for s in SCENARIUSZE}


def test_s1_bez_ingerencji(sc):
    p = sc["S1"]["pods"]
    assert p["koniec"] == "zakonczone" and not sc["S1"]["wynik"].zdarzenia and p["nadpisanie_min_proc"] == 100


def test_s2_s3_nadzor_trzyma_sile(sc):
    bez, z = sc["S2"]["pods"], sc["S3"]["pods"]
    assert bez["sila_maks_N"] > 40 and bez["czas_ponad_F_dop_s"] > 30
    assert z["czas_ponad_F_dop_s"] < 1 and 50 <= z["nadpisanie_mediana_proc"] < 100
    assert z["u_mediana_J_mm3"] == pytest.approx(8.0, abs=0.1)
    assert any(x.startswith("CAM: posuw") for x in sc["S3"]["propozycje"])


def test_s4_ziarno_10hz_wstrzymuje_1hz_nie_widzi(sc):
    assert sc["S4"]["pods"]["koniec"] == "wstrzymane" and sc["S4"]["pods"]["sila_maks_N"] > ustawienia().f_stop
    assert sc["S5"]["pods"]["koniec"] == "zakonczone" and sc["S5"]["pods"]["sila_maks_N"] < 30


@pytest.mark.parametrize("sid,koniec", [("S6", "wstrzymane"), ("S7", "alarm"), ("S8", "wstrzymane")])
def test_s6_s8_zatrzymania(sc, sid, koniec):
    assert sc[sid]["pods"]["koniec"] == koniec


def test_s9_czujnik_martwy_nie_przyspiesza(sc):
    w = sc["S9"]["wynik"]
    t_off = next(e["t"] for e in w.zdarzenia if e["typ"] == "UWAGA")
    assert not [e for e in w.zdarzenia if e["typ"] == "POSUW" and e["t"] > t_off]
    assert sc["S9"]["maszyna"].ov < 100 and sc["S9"]["pods"]["koniec"] == "zakonczone"


def test_s10_zgubione_kroki_widzi_krancowka(sc):
    k = {o: (d, ok) for o, d, ok in sc["S10"]["kontrola"]}
    assert not k["Y"][1] and k["Y"][0] == pytest.approx(-0.30, abs=0.01) and k["X"][1]
    assert sc["S10"]["rama"][1] == pytest.approx(0.30, abs=0.01)
    assert [e["typ"] for e in sc["S10"]["wynik"].zdarzenia] == ["ZGUBIONE KROKI"]


def test_s11_poslizg_ramy_widzi_tylko_wzorzec(sc):
    assert all(ok for _, _, ok in sc["S11"]["kontrola"])            # krańcówki i krążek: bez zmian
    assert sc["S11"]["rama"] == pytest.approx((0.40, 0.0), abs=0.01)
    assert [e["typ"] for e in sc["S11"]["wynik"].zdarzenia] == ["POŚLIZG RAMY"]


def test_prompt_dla_betonu_tylko_doradczy(sc):
    from nadzor.__main__ import KONTEKST, MASZYNA
    txt = prompt_dla_ai(sc["S3"]["pods"], sc["S3"]["propozycje"], KONTEKST, maszyna=MASZYNA)
    assert "do betonu" in txt and "tylko propozycje" in txt and "E-stopu" in txt and "odciąg" in txt


# ------------------------------------------------------------------ sonda boczna: znaczenie Pn:P (docs/04)
def test_schowana_sonda_daje_pn_p_i_nie_wstrzymuje_pracy(sc):
    m = WirtualnyGrblBeton(Material(d_narz=6.0))
    assert not m.sonda_rozlozona and "P" in m.pn()                # stan spoczynkowy na maszynie do betonu
    assert ustawienia().sonda_schowana_pn
    assert sc["S1"]["pods"]["koniec"] == "zakonczone"             # całe zadanie z Pn:P w każdym raporcie


def test_s8_brak_pn_p_przy_pracy_wstrzymuje(sc):
    w = sc["S8"]["wynik"]
    assert [e["typ"] for e in w.zdarzenia] == ["WSTRZYMANIE"]
    assert "brak Pn:P" in w.zdarzenia[0]["opis"] and "$6=1" in w.zdarzenia[0]["opis"]


def test_rozlozona_sonda_wstrzymuje_zaraz_po_starcie_wrzeciona():
    m = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0))
    n = Nadzorca(m, None, ustawienia())
    n.wyslij(["G90", "G0 Z40"])
    m.sonda_rozlozona = True                                      # operator zapomniał schować sondę po skanie
    assert "P" not in m.pn()
    w = n.wykonaj(program_rowki())
    assert w.koniec == "wstrzymane"
    assert m.rzeczywista()[2] + m.sonda[2] > 0                    # stopka (15 mm pod frezem) nie doszła do posadzki


def test_regula_sondy_dla_krazka_bez_zmian():
    """Domyślne ustawienia (frezarka do drewna z krążkiem): Pn:P w trakcie pracy to usterka, brak P to norma."""
    from nadzor.nadzorca import Ustawienia
    from nadzor.wirtualny import WirtualnyGrbl
    assert not Ustawienia().sonda_schowana_pn
    prog = ["G90", "M3 S10000", "G1 X20 F600", "G1 X0", "M5"]
    assert Nadzorca(WirtualnyGrbl(), None, Ustawienia()).wykonaj(prog).koniec == "zakonczone"
    w = Nadzorca(WirtualnyGrbl(usterki={"sonda_od_linii": 2}), None, Ustawienia()).wykonaj(prog)
    assert w.koniec == "wstrzymane" and "Pn:P" in w.zdarzenia[-1]["opis"]


# ------------------------------------------------------------------ wirtualny grblHAL: G38.5, stan sondy, G54
def _odp(m, linie, t=30.0):
    """Wysyła linie do wirtualnego grblHAL i zwraca wszystkie odpowiedzi."""
    for ln in linie:
        m.zapisz((ln + "\n").encode())
    out = []
    for _ in range(int(t / 0.02)):
        m.krok(0.02)
        out += m.czytaj_linie()
    return out


def test_g38_5_schowana_przechodzi_rozlozona_alarm_4():
    """Test „sonda schowana” z pliku po korekcie: G91 G38.5 Z1, G0 Z-1, G90."""
    test = ["G91 G38.5 Z1 F200", "G0 Z-1", "G90"]
    m = WirtualnyGrblBeton(Material(d_narz=6.0))
    z0 = m.mpos[2]
    odp = _odp(m, test)
    assert not [o for o in odp if o.startswith("ALARM")] and odp.count("ok") == 3
    assert any(o.startswith("[PRB:") and o.endswith(":0]") for o in odp)       # stan się nie zmienił – bez błędu
    assert m.mpos[2] == pytest.approx(z0)                                       # +1 mm i powrót
    m = WirtualnyGrblBeton(Material(d_narz=6.0))
    _odp(m, ["G90", "G0 Z40"], t=3.0)
    m.sonda_rozlozona = True
    odp = _odp(m, test)
    assert "ALARM:4" in odp and m.stan == "Alarm"
    assert m.mpos[2] == pytest.approx(40.0)                                     # ruch nie ruszył


def test_g38_2_wymaga_nieaktywnej_sondy():
    m = WirtualnyGrblBeton(Material(d_narz=6.0))                                # schowana = wejście aktywne
    assert "ALARM:4" in _odp(m, ["G90", "G38.2 Z-10 F60"])


def test_g10_ustawia_g54_i_pole_wco():
    from nadzor.wirtualny import WirtualnyGrbl
    m = WirtualnyGrbl()
    n = Nadzorca(m, None)
    n.wyslij(["G10 L2 P1 X100 Y50 Z-20", "G90", "G0 X10 Y5 Z3"])
    assert m.mpos == pytest.approx([110.0, 55.0, -17.0])
    assert n.wco == pytest.approx((100.0, 50.0, -20.0))
    assert n.stan.pozycja_robocza(n.wco) == pytest.approx((10.0, 5.0, 3.0))
    assert "error:20" in _odp(WirtualnyGrbl(), ["G10 L20 P1 X0"])               # inne warianty G10 nieobsługiwane
    m.reset_twardy()
    assert m.wco == [0.0, 0.0, 0.0]


def test_moc_skrawania_liczona_od_z0_ukladu_roboczego():
    from nadzor.wirtualny import WirtualnyGrbl
    moce = []
    for wco_z in (0.0, -30.0):
        m = WirtualnyGrbl(Material(d_narz=6.0, u=5.0))
        n = Nadzorca(m, None)
        n.wyslij([f"G10 L2 P1 Z{wco_z:g}", "G90", "M3 S25000", "G1 Z-0.5 F100"])
        m.zapisz(b"G1 X50 F600\n")
        for _ in range(50):
            m.krok(0.02)
        moce.append(m.moc_skrawania_mech())
    assert moce[0] > 0 and moce[1] == pytest.approx(moce[0])


# ------------------------------------------------------------------ zegar nadzoru
def test_czas_nadzoru_z_zegara_transportu():
    """Port szeregowy: obieg pętli trwa dłużej niż dt – progi czasowe reguł mają liczyć czas rzeczywisty."""
    class WolnyTransport(Rejestrator):
        def __init__(self, m):
            super().__init__(m)
            self.zegar = 1000.0

        def krok(self, dt):
            super().krok(dt)
            self.zegar += 3 * dt                                  # sleep(dt) + obsługa portu

        def czas(self):
            return self.zegar

    m = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0))
    tr = WolnyTransport(m)
    n = Nadzorca(tr, None, ustawienia())
    n.wyslij(["G90", "G0 X1"])
    assert n.t == pytest.approx(tr.zegar - 1000.0) and n.t > 0
    kroki = round(n.t / (3 * n.dt))
    assert n.t == pytest.approx(3 * n.dt * kroki)                 # 3× więcej niż suma dt


def test_error_mowi_ze_nie_wolno_wznawiac():
    from nadzor.wirtualny import WirtualnyGrbl
    w = Nadzorca(WirtualnyGrbl(), None).wykonaj(["G90", "G1 X10", "G0 X0"])     # G1 bez F -> error:22
    assert w.koniec == "błąd"
    assert "error:22" in w.zdarzenia[-1]["opis"] and "NIE wznawiać" in w.zdarzenia[-1]["opis"]
