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
    assert u.f_dop == pytest.approx(min(W.ocena(W.REK)["f_dop"], W.poslizg()["F_slizg"] / 2))
    assert u.f_dop == pytest.approx(42.4, abs=0.5)                       # baza z torem 2080 i stopkami (K1)
    assert u.f_stop == pytest.approx(min(2 * u.f_dop, 0.8 * W.poslizg()["F_slizg"]))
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
