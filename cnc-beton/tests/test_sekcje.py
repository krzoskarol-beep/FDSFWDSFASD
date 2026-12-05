"""Poślizg ramy (pkt 3 zlecenia): kontrola wzorca na posadzce między sekcjami, STOP bez wznowienia."""
import pytest

from autolevel.dlugosc_frezu import BladPomiaru, Sesja, kalibruj_czujnik
from nadzor.nadzorca import Nadzorca
from nadzor.scenariusze import WirtualnyGrblBeton, program_rowki, ustawienia
from nadzor.sekcje import TOL_RAMY, podziel_na_sekcje, wykonaj_sekcjami
from nadzor.wirtualny import Material


def test_podzial_kazda_sekcja_wlacza_i_wylacza_wrzeciono():
    prog = program_rowki(n=5)
    sek = podziel_na_sekcje(prog, 2)
    assert len(sek) == 3
    for s in sek:
        assert any(ln.startswith("M3") for ln in s) and "M5" in s
        assert s.index("M5") > max(i for i, ln in enumerate(s) if ln.startswith("G1"))
    ciecia = [ln for s in sek for ln in s if ln.startswith("G1")]
    assert ciecia == [ln for ln in prog if ln.startswith("G1")]        # nic nie zgubione, nic podwójnie


@pytest.mark.parametrize("zly", [["G21", "G0 X0 Y0", "G1 Z-1", "G1 X5"],      # bez odjazdu
                                 ["G21", "G0 X0 Y0", "G1 Z-1 F100", "G0 Z5", "M5"]])  # bez M3
def test_podzial_odrzuca_niejasny_program(zly):
    with pytest.raises(ValueError):
        podziel_na_sekcje(zly, 1)


def _uruchom(poslizg_po_linii=None, n_rowkow=6):
    us = {} if poslizg_po_linii is None else {"poslizg_ramy": (poslizg_po_linii, 0.40, 0.0)}
    m = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0), usterki=us)
    n = Nadzorca(m, None, ustawienia())
    s = Sesja(kalibruj_czujnik(-60.0, -35.0, 0.1))
    s.nowa_mapa("m1", -20.0)
    s.nowy_frez({"format": "alcnc-dlugosc/1", "z_cz": -60.0})
    wyn = wykonaj_sekcjami(n, m.wzorzec, program_rowki(n=n_rowkow), 2, sesja=s)
    return wyn, m, n, s


def test_bez_poslizgu_wszystkie_sekcje():
    wyn, m, n, s = _uruchom()
    assert wyn["koniec"] == "zakonczone" and wyn["wykonane"] == wyn["sekcji"] == 3
    assert all(max(abs(d[0]), abs(d[1])) <= TOL_RAMY for d in wyn["przesuniecia"])
    assert s.oz("m1") is not None


def test_poslizg_w_pierwszej_sekcji_zatrzymuje_reszte():
    wyn, m, n, s = _uruchom(poslizg_po_linii=22)
    assert wyn["koniec"] == "poslizg" and wyn["wykonane"] == 1
    assert wyn["przesuniecia"][-1] == pytest.approx((0.40, 0.0), abs=0.01)
    assert wyn["zdarzenia"][-1]["typ"] == "POŚLIZG RAMY – STOP"
    with pytest.raises(BladPomiaru) as e:                       # stara mapa nieważna -> skan
        s.oz("m1")
    assert e.value.kod == "MAPA"
    assert not m.wrzeciono


def test_brak_wzorca_nie_zaczyna():
    m = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0))
    m.wzorzec.h = -50.0                                          # wzorzec zerwany / poza zasięgiem sondy
    n = Nadzorca(m, None, ustawienia())
    wyn = wykonaj_sekcjami(n, m.wzorzec, program_rowki(n=2), 1)
    assert wyn["koniec"] == "brak_wzorca" and wyn["wykonane"] == 0
