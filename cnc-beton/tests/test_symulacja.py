"""Pełny przebieg na symulatorze: skan -> walidacja -> (zagęszczenie) -> kalibracja frezu
-> weryfikacja -> korekta -> grawer. Głębokość liczona względem PRAWDZIWEJ powierzchni.

Kryterium (docs/06): rozrzut głębokości dna <= 0,30 mm na płycie płaskiej i pochylonej.
Symulacja ma być dużo lepsza (<= 0,05 mm), bo nie zawiera ugięć ani zużycia narzędzia –
zapas jest na zjawiska fizyczne, których tu nie ma.
"""
import dataclasses
import math

import pytest

from autolevel import MARKER, sim as S, toolcal, verify
from autolevel.__main__ import main
from autolevel.correct import koryguj
from autolevel.heightmap import BladMapy
from autolevel.iosender import wczytaj_map

from conftest import GLEBOKOSC, graweruj, kalibruj, skanuj, sonduj_punkty, weryfikuj


def statystyka(g):
    return min(g), max(g), max(abs(d - GLEBOKOSC) for d in g)


@pytest.mark.parametrize("pw", [S.plaska(), S.nachylona(ax=0.01, ay=-0.005)], ids=["plaska", "pochylona"])
def test_pelny_przebieg(pw, cfg):
    m, sm = skanuj(pw, cfg, szum_sondy=0.005)
    assert m.waliduj(cfg) == []
    kal = kalibruj(m, pw, cfg)
    assert kal["oz"] == pytest.approx(15.0, abs=0.02)
    assert weryfikuj(m, sm, cfg)["ok"]
    wy, r, g = graweruj(m, kal["oz"], sm, cfg)
    assert len(g) > 3000 and r.blokady_sondy == 2
    gmin, gmax, bl = statystyka(g)
    assert bl <= 0.03, (gmin, gmax)


def test_bez_korekty_pochylenie_daje_rozne_glebokosci(cfg):
    """Punkt odniesienia: Z0 ustawione w jednym punkcie, bez mapy – tak jak bez autolevelu."""
    pw = S.nachylona(ax=0.01, ay=-0.005)
    sm = S.SimMaszyna(pw)
    sm.wykonaj(S.zadanie_tekstowe(glebokosc=GLEBOKOSC))     # Z0 = powierzchnia w (200,300)
    g = [d for _, _, d in S.glebokosci(sm, None, GLEBOKOSC)]
    assert max(g) - min(g) > 1.0 and max(g) > 2.0             # część liter 2+ mm, część ledwo


def test_nierowna_garb_w_wezle_potwierdzenie_i_zageszczenie(cfg):
    pw = S.nierowna()
    m, sm = skanuj(pw, cfg)
    with pytest.raises(BladMapy, match=r"odstający \(200,300\)"):
        m.waliduj(cfg)
    # operator: ponowny pomiar punktu -> ten sam wynik -> rzeczywisty garb
    z = sonduj_punkty(sm, [(200, 300)], cfg)
    r = m.scal_ponowny_pomiar({(200, 300): z[0]}, 0.1)
    assert len(r["potwierdzone"]) == 1
    assert any("potwierdzona" in o for o in m.waliduj(cfg))
    nx, ny = m.propozycja_zageszczenia(cfg.tol_interpolacja)
    assert 150 in nx and 250 in nx and 250 in ny and 350 in ny
    g = m.zageszczona(nx, ny)
    brak = [(x, y) for _, _, x, y in g.brakujace()]
    for (x, y), zz in zip(brak, sonduj_punkty(sm, brak, cfg)):
        g.z_wyzw[g.ys.index(y)][g.xs.index(x)] = zz
    g.waliduj(cfg)
    kal = kalibruj(g, pw, cfg, punkty=((60, 520), (70, 530), (80, 520)))
    _, _, gl = graweruj(g, kal["oz"], sm, cfg)
    _, _, bl = statystyka(gl)
    assert bl <= 0.15


def test_garb_miedzy_wezlami_wymaga_gestej_siatki_nad_zadaniem(cfg):
    """OGRANICZENIE: garb sigma 40 mm między węzłami siatki 100 mm jest niewidoczny.
    Procedura: siatka 100 mm do poziomowania + siatka 25 mm nad obszarem zadania."""
    pw = S.nierowna(garb=(250.0, 190.0, 40.0, 0.8))
    m, sm = skanuj(pw, cfg)
    m.waliduj(cfg)                                           # przechodzi – mapa „wygląda dobrze”
    kal = kalibruj(m, pw, cfg, punkty=((60, 520), (70, 530), (80, 520)))
    _, _, g100 = graweruj(m, kal["oz"], sm, cfg)
    assert statystyka(g100)[2] > 0.3                         # błąd ponad tolerancję
    zad = S.zadanie_tekstowe(glebokosc=GLEBOKOSC)
    from autolevel.correct import obszar_skrawania
    x0, x1, y0, y1 = obszar_skrawania(zad)
    m25, sm = skanuj(pw, cfg, x0=x0 - 10, x1=x1 + 10, y0=y0 - 10, y1=y1 + 10, krok=25, maszyna=sm)
    m25.waliduj(cfg)
    kal = kalibruj(m25, pw, cfg, punkty=((60, 160), (70, 170), (80, 160)))
    _, _, g25 = graweruj(m25, kal["oz"], sm, cfg, zad)
    assert statystyka(g25)[2] <= 0.10       # błąd interpolacji ~h²f''/8 na oś ≈ 0,04–0,06 mm


def test_kamyk_pod_sonda_wykryty_oczyszczony_zmierzony_ponownie(cfg):
    pw = S.nachylona()
    pw.zaklocenia[(300, 400)] = (1.0, 1.5)
    m, sm = skanuj(pw, cfg)
    with pytest.raises(BladMapy, match=r"odstający \(300,400\)"):
        m.waliduj(cfg)
    pw.oczysc()
    z = sonduj_punkty(sm, [(300, 400)], cfg)
    r = m.scal_ponowny_pomiar({(300, 400): z[0]}, 0.1)
    assert len(r["zastapione"]) == 1 and m.waliduj(cfg) == []


def test_kamyk_ktory_zostal_blokuje_mape(cfg):
    pw = S.plaska()
    pw.zaklocenia[(100, 200)] = (1.0, 1.0)
    m, sm = skanuj(pw, cfg)
    z = sonduj_punkty(sm, [(100, 200)], cfg)   # nikt nie oczyścił – potwierdzony „garb”
    m.scal_ponowny_pomiar({(100, 200): z[0]}, 0.1)
    ostrz = m.waliduj(cfg)
    assert any("potwierdzona" in o for o in ostrz)   # nie przechodzi po cichu – ostrzeżenie


def test_rozlozona_sonda_blokuje_wrzeciono(cfg):
    pw = S.plaska()
    m, sm = skanuj(pw, cfg)
    kal = kalibruj(m, pw, cfg)
    wy, _ = koryguj(S.zadanie_tekstowe(), m, kal["oz"], cfg)
    sm.sonda_rozlozona = True                       # operator zapomniał schować sondę
    sm.log.clear()
    sm.min_luz_sondy = math.inf
    with pytest.raises(S.AlarmMaszyny, match="ALARM:4"):
        sm.wykonaj(wy)
    assert not sm.wrzeciono and not sm.ciecia       # wrzeciono nie ruszyło, nic nie wycięto
    assert sm.min_luz_sondy >= 5.0 and sm.w[2] >= cfg.z_max - 1   # tylko w górę, potem stop


def test_bez_blokady_symulator_wykrywa_naruszenie(cfg):
    """Kontrprzykład: plik bez testu G38.5 (np. surowy z CAM) przy rozłożonej sondzie."""
    sm = S.SimMaszyna(S.plaska(), sonda_rozlozona=True)
    with pytest.raises(S.Naruszenie, match="rozłożonej sondzie|wleczona"):
        sm.wykonaj(S.zadanie_tekstowe())


@pytest.mark.parametrize("dz,ok", [(0.02, True), (0.3, False), (-0.3, False)])
def test_weryfikacja_po_przestawieniu_ramy(dz, ok, cfg):
    pw = S.nachylona()
    m, sm = skanuj(pw, cfg)
    f = pw.f
    sm.pow = S.Powierzchnia(lambda x, y: f(x, y) + dz + 0.0002 * (x - 200))   # osiadła i lekko przechylona
    w = weryfikuj(m, sm, cfg)
    assert w["ok"] is ok
    if not ok:
        assert any("przesunięte" in u for u in w["uwagi"]) or w["max_abs_delta"] > 0.1


def test_powtarzalnosc_rozkladania_sondy_nie_wplywa_na_glebokosc(cfg):
    pw = S.nachylona()
    m, sm = skanuj(pw, cfg)
    kal = kalibruj(m, pw, cfg)
    sm.sonda_dz = -15.04                                   # inne rozłożenie przy weryfikacji
    w = weryfikuj(m, sm, cfg)
    assert w["ok"] and w["max_abs_delta"] == pytest.approx(0.04, abs=0.005)
    _, _, g = graweruj(m, kal["oz"], sm, cfg)
    assert statystyka(g)[2] <= 0.03


def test_blad_odczytu_kalibracji_przenosi_sie_1do1(cfg):
    pw = S.plaska()
    m, sm = skanuj(pw, cfg)
    kal = kalibruj(m, pw, cfg, blad_odczytu=0.10)          # frez dosunięty o 0,1 mm za wysoko
    _, _, g = graweruj(m, kal["oz"], sm, cfg)
    assert sum(g) / len(g) == pytest.approx(GLEBOKOSC - 0.10, abs=0.01)


def test_kalibracja_poza_zakresem_i_poza_mapa(cfg):
    pw = S.plaska()
    m, _ = skanuj(pw, cfg)
    with pytest.raises(toolcal.BladKalibracji, match="przesunięcie sonda–frez"):
        toolcal.kalibruj(m, [(200, 300, 7.0)], 0.1, cfg)       # pomyłka: Z=7 zamiast ~0.1
    with pytest.raises(toolcal.BladKalibracji, match="poza mapą"):
        toolcal.kalibruj(m, [(450, 300, 0.1)], 0.1, cfg)


def test_szum_sondy(cfg):
    pw = S.nachylona()
    m, sm = skanuj(pw, cfg, szum_sondy=0.01, seed=7)
    m.waliduj(cfg)
    kal = kalibruj(m, pw, cfg)
    _, _, g = graweruj(m, kal["oz"], sm, cfg)
    assert statystyka(g)[2] <= 0.06


def test_import_iosender(tmp_path, cfg):
    pw = S.nachylona()
    m, _ = skanuj(pw, cfg)
    pkt = "".join(f'<point X="{i}" Y="{j}">{m.z_wyzw[j][i] - 15.0:.4f}</point>'
                  for j in range(m.ny) for i in range(m.nx))
    p = tmp_path / "mapa.map"
    p.write_text(f'<?xml version="1.0"?><heightmap MinX="0" MinY="0" MaxX="400" MaxY="600" SizeX="5" '
                 f'SizeY="7" ZOffset="15">{pkt}</heightmap>')
    mi = wczytaj_map(p, cfg.sonda_dx, cfg.sonda_dy)
    assert mi.z_interp(123, 456) == pytest.approx(m.z_interp(123, 456), abs=1e-3)
    assert any("dryftu" in o for o in mi.waliduj(cfg))      # ioSender nie robi powtórki


def test_cli_od_skanu_do_pliku(tmp_path, cfg, capsys):
    pw = S.nachylona()
    T = lambda n: str(tmp_path / n)  # noqa: E731
    zad = tmp_path / "zadanie.nc"
    zad.write_text("\n".join(S.zadanie_tekstowe()))
    assert main(["siatka", "--zadanie", str(zad), "--krok", "50", "-o", T("m0.json")]) == 0
    assert main(["program-sondy", T("m0.json"), "-o", T("sonda.nc")]) == 0
    sm = S.SimMaszyna(pw, sonda_rozlozona=True)
    sm.raport_hash()
    sm.wykonaj(open(T("sonda.nc")).read().splitlines())
    open(T("log.txt"), "w").write(sm.tekst_logu())
    assert main(["wczytaj-log", T("m0.json"), T("log.txt"), "-o", T("mapa.json")]) == 0
    assert main(["program-kalibracji", T("mapa.json"), "--punkty", "100,180;110,190", "-o", T("kal.nc")]) == 0
    pom = ";".join(f"{x},{y},{pw.z(x, y) + 0.1:.4f}" for x, y in [(100, 180), (110, 190)])
    assert main(["kalibracja-narzedzia", T("mapa.json"), "--pomiary", pom, "--szczelinomierz", "0.1",
                 "-o", T("kal.json")]) == 0
    assert main(["koryguj", str(zad), "--mapa", T("mapa.json"), "--kalibracja", T("kal.json"),
                 "-o", T("out.nc")]) == 2                    # brak weryfikacji -> odmowa
    assert main(["weryfikacja-program", T("mapa.json"), "-o", T("wer.nc")]) == 0
    sm.log.clear(); sm.raport_hash(); sm.wykonaj(open(T("wer.nc")).read().splitlines())
    open(T("wlog.txt"), "w").write(sm.tekst_logu())
    assert main(["weryfikacja-sprawdz", T("mapa.json"), T("wlog.txt"), "-o", T("wer.json")]) == 0
    assert main(["koryguj", str(zad), "--mapa", T("mapa.json"), "--kalibracja", T("kal.json"),
                 "--weryfikacja", T("wer.json"), "-o", T("out.nc")]) == 0
    out = open(T("out.nc")).read()
    assert MARKER in out.splitlines()[0]
    assert main(["koryguj", T("out.nc"), "--mapa", T("mapa.json"), "--kalibracja", T("kal.json"),
                 "--weryfikacja", T("wer.json"), "-o", T("out2.nc")]) == 2   # podwójna korekta
    sm.sonda_rozlozona = False
    sm.log.clear(); sm.ciecia.clear()
    sm.wykonaj(out.splitlines())
    g = [d for _, _, d in S.glebokosci(sm, None, GLEBOKOSC)]
    dno = [d for d in g if d > GLEBOKOSC - 0.1]
    assert max(abs(d - GLEBOKOSC) for d in dno) <= 0.05
