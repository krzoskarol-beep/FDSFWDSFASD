"""Pomiar długości frezu przez protokół grblHAL (G53, G38.3, M66), nie przez SimCzujnik."""
import pytest

from autolevel.dlugosc_frezu import BladPomiaru, Stanowisko, zmierz_frez
from autolevel.grbl_maszyna import MaszynaGrbl, WirtualnyCzujnik
from nadzor.wirtualny import WirtualnyGrbl


def _para(st, **kw):
    ster = WirtualnyCzujnik(st, **kw)
    return MaszynaGrbl(ster), ster


def test_pomiar_g53_g38_3_dwa_dotkniecia():
    st = Stanowisko()
    m, ster = _para(st, wysiew=1.0, h_cz=-30.0)
    w = zmierz_frez(m, st, "frez A")
    assert w["z_cz"] == pytest.approx(st.z_cz_nom + 1.0, abs=0.02)
    assert w["rozrzut"] <= st.tol_powtarzalnosc
    assert ster.mpos[2] == pytest.approx(st.z_bezp, abs=0.02)
    # G53 nie dodaje WCO: po G10 cel maszynowy zostaje tam, gdzie stoi numer w linii
    g = WirtualnyGrbl()
    MaszynaGrbl(g)._ruchy(["G10 L2 P1 X100 Y0 Z-20", "G53 G0 X5 Y0 Z1"])
    assert g.mpos == pytest.approx([5.0, 0.0, 1.0])


@pytest.mark.parametrize("usterka,kod", [
    ("przerwa", "PRZERWA"),
    ("zablokowany", "ZABLOKOWANY"),
    ("brak_frezu", "BRAK_SYGNALU"),
    ("zwarty_nc", "NIESPOJNY"),
    ("brak_no", "PRZERWA"),
    ("praca", "BLOKADA"),
    ("wrzeciono", "BLOKADA"),
    ("wrzeciono_w_trakcie", "BLOKADA"),
])
def test_przerwania_na_adapterze(usterka, kod):
    st = Stanowisko()
    m, ster = _para(st, usterki=(usterka,))
    with pytest.raises(BladPomiaru) as e:
        zmierz_frez(m, st)
    assert e.value.kod == kod
    assert ster.mpos[2] == pytest.approx(st.z_bezp, abs=0.05)


def test_zwarty_nc_nie_dochodzi_do_twardego_oporu():
    st = Stanowisko()
    m, ster = _para(st, usterki=("zwarty_nc",), wysiew=st.wysiegi[1])
    with pytest.raises(BladPomiaru):
        zmierz_frez(m, st)
    assert ster.wsuniecie_tloczka() < st.skok_tloczka - 1.0


def test_g38_3_bez_dotyku_nie_jest_alarmem():
    g = WirtualnyGrbl()
    out = MaszynaGrbl(g)._ruchy(["G53 G38.3 Z-5 F200"])
    assert any(s.endswith(":0]") for s in out)
    assert g.stan == "Idle"
