"""Nadzór pracy grblHAL (docs/11, docs/12): protokół, strumień, reguły, granice uprawnień."""
import pytest

from nadzor import protokol as PR
from nadzor.analiza import prompt_dla_ai
from nadzor.nadzorca import Nadzorca, Ustawienia
from nadzor.scenariusze import program_rowki, uruchom, ustawienia
from nadzor.strumien import Strumien
from nadzor.wirtualny import CzujnikMocy, Material, WirtualnyGrbl


# ------------------------------------------------------------------ protokół
def test_parsuj_status_pelny():
    s = PR.parsuj_status("<Run|MPos:1.000,-2.500,-0.400|Bf:15,1000|Ln:7|FS:1500,24000|Pn:XP|WCO:0.000,0.000,1.000"
                         "|Ov:90,100,100|A:S|H:1>")
    assert s.stan == "Run" and s.mpos == (1.0, -2.5, -0.4) and s.posuw == 1500 and s.obroty == 24000
    assert s.pn == "XP" and s.ov == (90, 100, 100) and s.bf == (15, 1000) and s.ln == 7
    assert s.pozycja_robocza() == pytest.approx((1.0, -2.5, -1.4))
    assert s.inne["A"] == "S" and s.inne["H"] == "1"


def test_parsuj_status_alarm_z_podstanem_i_wpos():
    s = PR.parsuj_status("<Alarm:5|WPos:0.000,0.000,3.000|FS:0,0>")
    assert s.stan == "Alarm" and s.podstan == "5" and s.pozycja_robocza() == (0.0, 0.0, 3.0)


@pytest.mark.parametrize("linia,oczek", [("ok", ("ok", None)), ("error:20", ("error", 20)),
                                         ("ALARM:1", ("alarm", 1)), ("[MSG:Reset]", ("komunikat", "[MSG:Reset]"))])
def test_parsuj_odpowiedz(linia, oczek):
    assert PR.parsuj_odpowiedz(linia) == oczek


def test_parsuj_sonde():
    rodzaj, (xyz, ok) = PR.parsuj_odpowiedz("[PRB:0.000,0.000,-10.004:1]")
    assert rodzaj == "sonda" and ok and xyz[2] == pytest.approx(-10.004)


def test_oczysc_linie():
    assert PR.oczysc_linie("g1 x10 (komentarz) y2 ; reszta") == "G1X10Y2"
    with pytest.raises(ValueError):
        PR.oczysc_linie("G1X" + "1" * 300)


def test_kody_rt_jak_w_grblhal():
    assert (PR.RT_POSUW_100, PR.RT_POSUW_PLUS_10, PR.RT_POSUW_MINUS_10) == (b"\x90", b"\x91", b"\x92")
    assert (PR.RT_WSTRZYMAJ, PR.RT_CYKL_START, PR.RT_RESET, PR.RT_JOG_ANULUJ) == (b"!", b"~", b"\x18", b"\x85")


# ------------------------------------------------------------------ strumień
@pytest.mark.parametrize("bufor", [128, 1024])
def test_strumien_nie_przepelnia_bufora(bufor):
    m = WirtualnyGrbl(rx=bufor)
    prog = program_rowki(n=12)
    st = Strumien(prog, m, bufor=bufor)
    for _ in range(200000):
        st.pompuj()
        m.krok(0.02)
        for l in m.czytaj_linie():
            r, w = PR.parsuj_odpowiedz(l)
            if r in ("ok", "error"):
                st.potwierdz(r, w)
        assert st.zajete <= bufor
        if st.skonczony and m.stan == "Idle":
            break
    assert not m.przepelnienie and st.potwierdzone == len(prog) and not st.bledy


def test_strumien_zatrzymuje_sie_na_bledzie():
    m = WirtualnyGrbl()
    n = Nadzorca(m, None, Ustawienia())
    w = n.wykonaj(["G90", "G1 X10", "G0 X0"])     # G1 bez F -> error:22
    assert w.koniec == "błąd" and any("error:22" in e["opis"] for e in w.zdarzenia)


# ------------------------------------------------------------------ granice uprawnień nadzoru
class Rejestrator:
    """Przepuszcza do wirtualnego grblHAL i zapisuje każdy bajt czasu rzeczywistego."""

    def __init__(self, m):
        self.m, self.rt, self.ov_max = m, [], 100

    def zapisz(self, b):
        if len(b) == 1 and b[0] in (0x18, 0x7E, 0x21, 0x3F, 0x85) or 0x90 <= b[0] <= 0x9F:
            self.rt.append(b)
        self.m.zapisz(b)
        self.ov_max = max(self.ov_max, self.m.ov)

    def czytaj_linie(self):
        return self.m.czytaj_linie()

    def krok(self, dt):
        self.m.krok(dt)


@pytest.mark.parametrize("u,sek", [(0.15, None), (0.08, (0.0, -60.0, 10.0, 0.35)), (0.20, None)])
def test_nadzor_tylko_zwalnia_i_wstrzymuje(u, sek):
    m = WirtualnyGrbl(Material(u=u, sek=sek))
    r = Rejestrator(m)
    ust = ustawienia()
    Nadzorca(r, CzujnikMocy(m, p_jalowy=ust.p_jalowy, sprawnosc=ust.sprawnosc), ust).wykonaj(program_rowki())
    dozwolone = {PR.RT_STATUS, PR.RT_WSTRZYMAJ, PR.RT_POSUW_MINUS_10, PR.RT_POSUW_PLUS_10}
    assert set(r.rt) <= dozwolone            # nigdy '~' (wznowienie), reset, 0x90, nadpisania szybkich/wrzeciona
    assert r.ov_max <= 100                   # nigdy szybciej niż program
    assert m.ov >= ust.ov_min


# ------------------------------------------------------------------ scenariusze
@pytest.fixture(scope="module")
def sc():
    return {i: uruchom(i) for i in ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "S10")}


def test_s1_praca_normalna_bez_ingerencji(sc):
    p = sc["S1"]["pods"]
    assert p["koniec"] == "zakonczone" and not sc["S1"]["wynik"].zdarzenia and p["nadpisanie_min_proc"] == 100


def test_s2_s3_nadzor_trzyma_sile_w_granicy(sc):
    bez, z = sc["S2"]["pods"], sc["S3"]["pods"]
    assert bez["czas_ponad_F_dop_s"] > 30
    assert z["czas_ponad_F_dop_s"] < 3 and 50 <= z["nadpisanie_mediana_proc"] <= 70
    assert z["u_mediana_J_mm3"] == pytest.approx(0.15, abs=0.01)


def test_s4_sek_wstrzymuje_przy_10hz_a_1hz_nie_widzi(sc):
    assert sc["S4"]["pods"]["koniec"] == "wstrzymane"
    assert sc["S5"]["pods"]["koniec"] == "zakonczone" and sc["S5"]["pods"]["sila_maks_N"] < 20


def test_s6_zlamany_frez(sc):
    assert sc["S6"]["pods"]["koniec"] == "wstrzymane"
    assert any("brak mocy" in e["opis"] for e in sc["S6"]["wynik"].zdarzenia)


def test_s7_alarm_zatrzymuje_strumien(sc):
    assert sc["S7"]["pods"]["koniec"] == "alarm"
    assert sc["S7"]["maszyna"].nr_linii <= 9 + 16 + 30    # nie wysyła dalej po alarmie


def test_s8_sonda_w_trakcie_pracy(sc):
    assert sc["S8"]["pods"]["koniec"] == "wstrzymane"


def test_s9_awaria_czujnika_nie_przyspiesza(sc):
    w = sc["S9"]["wynik"]
    t_off = next(e["t"] for e in w.zdarzenia if e["typ"] == "UWAGA")
    assert not [e for e in w.zdarzenia if e["typ"] == "POSUW" and e["t"] > t_off]
    assert sc["S9"]["maszyna"].ov < 100 and sc["S9"]["pods"]["koniec"] == "zakonczone"


def test_s10_zgubione_kroki_wykryte_po_zadaniu(sc):
    k = dict((o, (d, ok)) for o, d, ok in sc["S10"]["kontrola"])
    assert not k["X"][1] and k["X"][0] == pytest.approx(-0.30, abs=0.01)
    assert k["Z"][1]


def test_propozycje_i_prompt_tylko_doradcze(sc):
    r = sc["S3"]
    assert any("900 mm/min" in x for x in r["propozycje"])
    txt = prompt_dla_ai(r["pods"], r["propozycje"])
    assert "tylko propozycje" in txt and "E-stopu" in txt
