"""Proste Z na płaskim drewnie: makro krążka, test płaskości, tryb płaski z blokadami."""
import pytest

from autolevel import MARKER, sim as S
from autolevel.correct import BladKorekcji
from alw import krazek as K
from alw.plaski import BladPrzygotowania, glebokosc_max, limit_glebokosci, przygotuj
from alw.przebieg_drewno import (GLEBOKOSC, graweruj_plasko, maszyna_z_krazkiem, plaskosc, z0_krazkiem,
                                 zadanie)
from alw.sim_drewno import garb, plyta

import parametry as P

K0 = K.Krazek(h=P.KRAZEK_H, zakres=P.KRAZEK_ZAKRES)


def test_makro_z0_ustawia_zero_na_powierzchni():
    pw = plyta(z0=7.3)                       # G54 Z0 przed makrem przypadkowe
    sm = z0_krazkiem(maszyna_z_krazkiem(pw, K0), K0)
    assert pw.z(200, 300) == pytest.approx(0.0, abs=1e-6)
    assert sm.w[2] == pytest.approx(K0.h + K0.odjazd, abs=1e-6)
    assert sm.pauzy == 1                     # M0: wyjmij krążek


def test_zakres_dluzszy_niz_krazek_odrzucony():
    with pytest.raises(K.BladKrazka, match="dotknąłby"):
        K.program_z0(K.Krazek(h=8.0, zakres=10.0))


def test_brak_krazka_pod_frezem_frez_nie_dotyka_materialu():
    """Krążek wpięty, ale nie leży pod frezem: frez startuje na wysokości góry krążka (najgorzej)."""
    pw = plyta()
    sm = maszyna_z_krazkiem(pw, K0, sonda_zacieta=True)     # nigdy nie wyzwoli
    sm.wykonaj([f"G90 G0 Z{K0.h + 15}", "G0 X100 Y100", f"G0 Z{K0.h:.3f}"])
    with pytest.raises(S.AlarmMaszyny, match="ALARM:5"):
        sm.wykonaj(K.program_z0(K0))
    assert sm.min_luz_freza_bez_wrzeciona >= K0.h - K0.zakres - 1e-6 >= 1.0


def test_puste_gniazdo_alarm_przed_ruchem():
    pw = plyta()
    sm = maszyna_z_krazkiem(pw, K0)
    sm.sonda_rozlozona = False               # nic nie wpięte = obwód otwarty = wyzwolona
    sm.wykonaj(["G90 G0 X100 Y100 Z40"])
    z = sm.w[2]
    with pytest.raises(S.AlarmMaszyny, match="ALARM:4"):
        sm.wykonaj(K.program_z0(K0))
    assert sm.w[2] == z


def test_plaskosc_plaska_plyta_ok_i_grawer_w_tolerancji(cfg):
    pw = plyta(z0=2.0)
    sm = z0_krazkiem(maszyna_z_krazkiem(pw, K0, szum_sondy=0.005), K0)
    w = plaskosc(sm, K0, P.TOL_Z)
    assert w["ok"] and w["rozrzut"] <= 0.03
    wy, info, g = graweruj_plasko(sm, cfg)
    assert wy[0].startswith(f"({MARKER}") and info["raport"].blokady_sondy == 2
    assert len(g) > 2000
    assert max(abs(d - GLEBOKOSC) for d in g) <= 0.02


def test_plaskosc_wygieta_plyta_kaze_uzyc_mapy(cfg):
    """Płyta wygięta 0,3 mm na 600 mm: jedno Z0 daje rowek nierównej głębokości – test to wykrywa."""
    pw = plyta(bow=0.3)
    sm = z0_krazkiem(maszyna_z_krazkiem(pw, K0), K0, x=200, y=300)
    w = plaskosc(sm, K0, P.TOL_Z)
    assert not w["ok"] and "mapy" in w["decyzja"] and w["rozrzut"] > P.TOL_Z
    _, _, g = graweruj_plasko(sm, cfg)
    assert max(g) - min(g) > P.TOL_Z          # to, czego test płaskości chronił


def test_wpiety_krazek_blokuje_plik_zadania(cfg):
    pw = plyta()
    sm = z0_krazkiem(maszyna_z_krazkiem(pw, K0), K0)
    wy, _ = przygotuj(zadanie(), cfg, 19.0, True)
    # operator zapomniał wyjąć krążka: obwód zamknięty -> G38.5 w nagłówku -> ALARM 4 przed M3
    with pytest.raises(S.AlarmMaszyny, match="ALARM:4"):
        sm.wykonaj(wy)
    assert not sm.wrzeciono and not sm.ciecia


@pytest.mark.parametrize("gleb,grubosc,podklad,ok", [
    (18.0, 19.0, False, True), (18.5, 19.0, False, False), (19.4, 19.0, True, True), (19.6, 19.0, True, False)])
def test_ochrona_blatu_glebokosc(cfg, gleb, grubosc, podklad, ok):
    zad = zadanie(glebokosc=gleb)
    assert glebokosc_max(zad) == pytest.approx(gleb)
    if ok:
        przygotuj(zad, cfg, grubosc, podklad)
    else:
        with pytest.raises(BladPrzygotowania, match="głębokość"):
            przygotuj(zad, cfg, grubosc, podklad)


def test_limit_glebokosci():
    assert limit_glebokosci(19.0, False) == 18.0
    assert limit_glebokosci(19.0, True) == 19.5


def test_tryb_plaski_odrzuca_plik_juz_przygotowany_i_kody_zabronione(cfg):
    wy, _ = przygotuj(zadanie(), cfg, 19.0, True)
    with pytest.raises(BladPrzygotowania, match="skorygowany"):
        przygotuj(wy, cfg, 19.0, True)
    zad = zadanie()
    zad.insert(3, "G92 Z0")
    with pytest.raises(BladPrzygotowania, match="G92"):
        przygotuj(zad, cfg, 19.0, True)


def test_tryb_plaski_poza_zakresem(cfg):
    zad = S.zadanie_tekstowe(x0=380.0, y0=100.0, wysokosc=70.0, okrag=None)
    with pytest.raises(BladPrzygotowania, match="poza zakresem"):
        przygotuj(zad, cfg, 19.0, True)
