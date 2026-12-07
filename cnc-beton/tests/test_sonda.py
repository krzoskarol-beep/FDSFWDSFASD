"""Program sondowania, odczyt logu, zachowanie sondy w symulatorze (G38.x, ALARM 4/5)."""
import dataclasses

import pytest

from autolevel import sim as S
from autolevel.probe_log import BladLogu, parsuj, punkty_z_logu
from autolevel.probe_program import (BladProgramu, program_punktow, program_sondy,
                                     siatka_dla_obszaru)

from conftest import rozloz, skanuj


def test_program_sondy_struktura(cfg):
    m = siatka_dla_obszaru(0, 400, 0, 600, 100, cfg)
    assert (m.nx, m.ny) == (5, 7)
    p = program_sondy(m, cfg)
    assert {"G49", "G92.1", "M5"} <= set(p[:8])
    assert sum(l.startswith("G38.2") for l in p) == 2 * (35 + 1)      # 2 dotyki/punkt + powtórka
    # nagłówek: Z max, nad 1. punkt, Z przejazdu; narzędzie jedzie do punktu MINUS offset sondy
    assert p[7:10] == [f"G0 Z{cfg.z_max:g}", "G0 X-60 Y0", f"G0 Z{cfg.z_przejazd_sondy:g}"]
    assert p[10] == "G0 X-60 Y0"
    assert "F25" in p[13] and "F150" in p[11]


def test_zakres_szukania_nie_pozwala_wbic_frezu(cfg):
    with pytest.raises(BladProgramu, match="zacięta sonda"):
        program_sondy(siatka_dla_obszaru(0, 100, 0, 100, 50, cfg),
                      dataclasses.replace(cfg, zakres_szukania=14.5))


def test_punkt_nieosiagalny_dla_sondy(cfg):
    # sonda 60 mm w prawo od frezu -> lewy pas X<-10 niemierzalny
    with pytest.raises(BladProgramu, match="poza obszar mierzalny"):
        siatka_dla_obszaru(-30, 400, 0, 600, 100, cfg)
    with pytest.raises(BladProgramu, match="nieosiągalny"):
        program_punktow([(-20, 100)], cfg, "x")


def test_zacieta_sonda_alarm5_frez_nad_betonem(cfg):
    sm = S.SimMaszyna(S.nachylona(), sonda_rozlozona=True, sonda_zacieta=True)
    with pytest.raises(S.AlarmMaszyny, match="ALARM:5"):
        skanuj(None, cfg, maszyna=sm)
    assert sm.min_luz_freza_bez_wrzeciona > 0.5      # frez zatrzymał się nad betonem


def test_sonda_schowana_program_sondy_nie_rusza(cfg):
    sm = S.SimMaszyna(S.plaska())
    with pytest.raises(S.AlarmMaszyny, match="ALARM:4"):
        sm.wykonaj(program_punktow([(100, 100)], cfg, "x"))  # sonda schowana
    assert sm.zatrzymana and sm.w[2] == pytest.approx(cfg.z_przejazd_sondy)


def test_log_pomija_prb_z_raportu_hash_i_wykrywa_alarm(cfg):
    m, sm = skanuj(S.plaska(), cfg, x1=100, y1=100, krok=100)
    d = parsuj(sm.tekst_logu())
    assert d["wco"] == (100.0, 50.0, -80.0) and len(d["prb"]) == 2 * 5
    with pytest.raises(BladLogu, match="ALARM"):
        punkty_z_logu(sm.tekst_logu() + "\nALARM:5", [(0, 0)] * 5, cfg)


def test_log_niepelny_i_zly_offset(cfg):
    m, sm = skanuj(S.plaska(), cfg, x1=100, y1=100, krok=100)
    pkt = [(x, y) for _, _, x, y in m.punkty()] + [(0, 0)]
    log = sm.tekst_logu()
    with pytest.raises(BladLogu, match="raportów PRB"):
        linie = log.splitlines()
        ostatni_prb = max(k for k, l in enumerate(linie) if l.startswith("[PRB"))
        punkty_z_logu("\n".join(linie[:ostatni_prb]), pkt, cfg)   # przerwany przed końcem
    with pytest.raises(BladLogu, match="offset sondy"):
        punkty_z_logu(log, pkt, dataclasses.replace(cfg, sonda_dx=59.0))
    with pytest.raises(BladLogu, match=r"\$#"):
        punkty_z_logu("\n".join(l for l in log.splitlines() if "G54" not in l), pkt, cfg)


def test_brak_kontaktu_w_logu(cfg):
    log = "[G54:0,0,0]\n[PRB:-60,0,10:0]\n[PRB:-60,0,10:0]"
    with pytest.raises(BladLogu, match="brak kontaktu"):
        punkty_z_logu(log, [(0, 0)], cfg)


def test_offset_sondy_xy_trafia_w_punkt(cfg):
    """Garb tylko w (300,300): z offsetem 60 mm mapa musi go mieć w (300,300), nie w (360,300)."""
    pw = S.Powierzchnia(lambda x, y: 1.0 if abs(x - 300) < 3 and abs(y - 300) < 3 else 0.0)
    m, _ = skanuj(pw, cfg)
    assert m.z_wyzw[3][3] - m.z_wyzw[3][2] == pytest.approx(1.0, abs=1e-6)
    assert m.z_wyzw[3][4] == pytest.approx(m.z_wyzw[3][2], abs=1e-6)


def test_naglowek_nie_zjezdza_w_biezacym_xy_po_dotyku_podkladki(cfg):
    """Po dotyku podkładki (8 mm, poza polem frezu) kolejny program nie może zjechać na Z przejazdu nad nią:
    stopka sondy (15 mm pod frezem) usiadłaby na podkładce. Nagłówek: Z max -> XY 1. punktu -> Z przejazdu."""
    from autolevel import sim as S
    from autolevel.probe_program import program_punktow
    import geometria as G

    pw = S.plaska()
    pw.zaklocenia[G.PODKLADKA_G54] = (G.PODKLADKA_R, G.PODKLADKA_H)
    sm = S.SimMaszyna(pw)
    rozloz(sm)
    sm.wykonaj(program_punktow([G.PODKLADKA_G54], cfg, "podkladka", zp=30.0))
    sm.wykonaj(program_punktow([(200.0, 300.0)], cfg, "dalej"))        # Naruszenie, gdyby zjechał w miejscu
    assert sm.min_luz_sondy > 0.0
    nag = program_punktow([(200.0, 300.0)], cfg, "x")
    i_xy = next(i for i, ln in enumerate(nag) if ln.startswith("G0 X"))
    assert nag[i_xy - 1] == f"G0 Z{cfg.z_max:g}" and nag[i_xy + 1] == f"G0 Z{cfg.z_przejazd_sondy:g}"
