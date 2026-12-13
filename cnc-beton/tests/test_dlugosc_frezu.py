"""Czujnik długości frezu (pkt 2 zlecenia): dwa dotknięcia, przerwania, blokada frezarki, ważność mapy/frezu."""
import random

import pytest

from autolevel.dlugosc_frezu import (BladPomiaru, Sesja, SimCzujnik, Stanowisko, kalibruj_czujnik,
                                     kontrola_czujnika, oz_z_czujnika, zmierz_frez)


@pytest.fixture
def st():
    return Stanowisko()


def _kod(st, **kw):
    m = SimCzujnik(st, **kw)
    with pytest.raises(BladPomiaru) as e:
        zmierz_frez(m, st)
    assert m.z == st.z_bezp, "po przerwaniu frez musi wrócić na z_bezp"
    return e.value.kod, m


def test_pomiar_poprawny_dwa_dotkniecia(st):
    m = SimCzujnik(st, wysiew=1.234, h_cz=-30.0)
    w = zmierz_frez(m, st, "frez A")
    assert w["z_cz"] == pytest.approx(st.z_cz_nom + 1.234, abs=1e-9)
    assert len(w["dotyki"]) == 2 and w["rozrzut"] <= st.tol_powtarzalnosc
    assert [k for k, *_ in m.wpis].count("G38.3") == 4            # dojazd + szybki + 2 wolne
    assert m.z == st.z_bezp


def test_program_bez_wlaczenia_wrzeciona(st):
    m = SimCzujnik(st)
    zmierz_frez(m, st)
    assert all(k in ("G0", "G38.3") for k, *_ in m.wpis)


@pytest.mark.parametrize("usterka,kod", [
    ("przerwa", "PRZERWA"),            # przerwany przewód NC / przełącznik nie przełączył toru sondy
    ("zablokowany", "ZABLOKOWANY"),     # tłoczek wciśnięty (pył)
    ("brak_frezu", "BRAK_SYGNALU"),
    ("zwarty_nc", "NIESPOJNY"),
    ("brak_no", "PRZERWA"),
    ("praca", "BLOKADA"),               # przełącznik w PRACA – frezarka nie odcięta
    ("wrzeciono", "BLOKADA"),
    ("wrzeciono_w_trakcie", "BLOKADA"),
])
def test_przerwania(st, usterka, kod):
    k, _ = _kod(st, usterki=(usterka,))
    assert k == kod


def test_niespojne_dotkniecia(st):
    k, _ = _kod(st, usterki=(), szum_mm=0.05, seed=3)
    assert k == "NIESPOJNY"


def test_poza_zakresem_za_dlugi(st):
    k, _ = _kod(st, wysiew=st.wysiegi[1] + st.nadmiar + 0.5)
    assert k in ("POZA_ZAKRESEM",)


def test_poza_zakresem_za_krotki(st):
    k, _ = _kod(st, wysiew=st.wysiegi[0] - st.nadmiar - 0.5)
    assert k == "BRAK_SYGNALU"


def test_poza_oknem_ale_w_nadmiarze(st):
    k, _ = _kod(st, wysiew=st.wysiegi[0] - st.nadmiar / 2)
    assert k == "POZA_ZAKRESEM"


def test_zwarty_nc_nie_dochodzi_do_twardego_oporu(st):
    k, m = _kod(st, usterki=("zwarty_nc",), wysiew=st.wysiegi[1])
    assert k == "NIESPOJNY"
    assert m.wsuniecie_tloczka() < st.skok_tloczka - 1.0


def test_stanowisko_odrzuca_zbyt_duzy_zakres():
    with pytest.raises(ValueError):
        Stanowisko(wysiegi=(-5, 5)).sprawdz()


def test_kalibracja_i_kontrola():
    k = kalibruj_czujnik(-60.0, -35.0, 0.10, -60.004, -35.002)
    assert k["D"] == pytest.approx((-35.10 + 60.0 + -35.102 + 60.004) / 2)
    with pytest.raises(BladPomiaru):
        kalibruj_czujnik(-60.0, -35.0, 0.10, -60.05, -35.0)
    assert kontrola_czujnika(k, -60.01) == pytest.approx(-0.01)
    with pytest.raises(BladPomiaru):
        kontrola_czujnika(k, -60.05)


def test_wyprowadzenie_oz_dla_losowych_geometrii():
    """oz z czujnika = c_p − L niezależnie od rozłożenia sondy (c_p) i wysięgu frezu (L)."""
    rng = random.Random(7)
    for _ in range(200):
        h_pod, h_cz = rng.uniform(-40, -20), rng.uniform(-45, -25)
        L_wz, f = rng.uniform(30, 50), 0.1
        D = kalibruj_czujnik(h_cz + L_wz, h_pod + f + L_wz, f)["D"]
        c_p, L = rng.uniform(10, 20), rng.uniform(30, 50)           # nowe rozłożenie sondy, nowy frez
        zp_pod, z_cz = h_pod + c_p, h_cz + L
        oz = oz_z_czujnika(zp_pod, z_cz, D)
        assert oz == pytest.approx(c_p - L, abs=1e-3)
        s = rng.uniform(-5, 5)                                       # posadzka: mapa = s + c_p
        assert (s + c_p) - oz == pytest.approx(s + L, abs=1e-3)      # frez dotyka posadzki dokładnie tam


def _sesja():
    return Sesja(kalibruj_czujnik(-60.0, -35.0, 0.1))


def test_sesja_wymiana_frezu_tylko_pomiar(st):
    s = _sesja()
    s.nowa_mapa("abc", -20.0)
    s.nowy_frez(zmierz_frez(SimCzujnik(st, wysiew=0.5), st))
    oz1 = s.oz("abc")
    s.wymiana_frezu()
    with pytest.raises(BladPomiaru) as e:
        s.oz("abc")
    assert e.value.kod == "FREZ"
    s.nowy_frez(zmierz_frez(SimCzujnik(st, wysiew=-1.0), st))
    assert s.oz("abc") == pytest.approx(oz1 + 1.5, abs=1e-6)      # mapa ta sama, krótszy frez


def test_sesja_przestawienie_ramy_uniewaznia_mape(st, tmp_path):
    s = _sesja()
    s.nowa_mapa("abc", -20.0)
    s.nowy_frez(zmierz_frez(SimCzujnik(st), st))
    s.nowa_rama("przesunięcie na następną sekcję")
    for skrot in ("abc", "xyz"):
        with pytest.raises(BladPomiaru) as e:
            s.oz(skrot)
        assert e.value.kod == "MAPA"
    s.nowa_mapa("xyz", -19.5)
    assert s.oz("xyz") == pytest.approx(oz_z_czujnika(-19.5, s.frez["z_cz"], s.kal["D"]))
    s.zapisz(tmp_path / "s.json")
    s2 = Sesja.wczytaj(tmp_path / "s.json")
    assert s2.oz("xyz") == pytest.approx(s.oz("xyz"))
    with pytest.raises(BladPomiaru):
        s2.oz("abc")


def test_sesja_bez_kalibracji():
    with pytest.raises(BladPomiaru):
        Sesja({})


def test_za_dlugi_frez_zatrzymany_w_dojezdzie(st):
    k, m = _kod(st, wysiew=st.wysiegi[1] + st.nadmiar + 6.0)
    assert k == "POZA_ZAKRESEM"
    assert m.wsuniecie_tloczka() < 1.0          # przejazd za punkt przełączenia, daleko od twardego oporu


def test_kalibracja_przez_punkt_wspolny():
    """Podkładka poza zasięgiem frezu (geometria.PODKLADKA_G54): D z punktu P daje ten sam oz co metoda bezpośrednia."""
    from autolevel.dlugosc_frezu import kalibruj_przez_punkt
    rng = random.Random(11)
    for _ in range(100):
        h_pod, h_cz, f = rng.uniform(-40, -20), rng.uniform(-45, -25), 0.10
        c_p, L, s_p = rng.uniform(10, 20), rng.uniform(30, 50), rng.uniform(-5, 5)
        k = kalibruj_przez_punkt(h_cz + L, s_p + L + f, f, h_pod + c_p, s_p + c_p)
        assert k["D"] == pytest.approx(h_pod - h_cz, abs=1e-3)
        c2, s2 = rng.uniform(10, 20), rng.uniform(-5, 5)              # drugi komplet: nowe rozłożenie, inny punkt
        k2 = kalibruj_przez_punkt(h_cz + L, s_p + L + f, f, h_pod + c_p, s_p + c_p,
                                  drugi=(h_cz + L, s2 + L + f, h_pod + c2, s2 + c2))
        assert k2["D"] == pytest.approx(h_pod - h_cz, abs=1e-3)
    with pytest.raises(BladPomiaru):
        kalibruj_przez_punkt(-30.0, -10.0, 0.1, -20.0, -15.0, drugi=(-30.0, -10.0, -20.0, -15.05))
