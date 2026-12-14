"""Poślizg ramy (pkt 3 zlecenia): kontrola wzorca na posadzce między sekcjami, STOP bez wznowienia."""
import pytest

from autolevel.dlugosc_frezu import BladPomiaru, Sesja, kalibruj_czujnik
from nadzor.nadzorca import Nadzorca
from nadzor.scenariusze import (BladSondy, SondaBoczna, WirtualnyGrblBeton, pomiar_wzorca, program_rowki,
                                sonda_wirtualna, ustawienia)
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
    wyn = wykonaj_sekcjami(n, m.wzorzec, program_rowki(n=n_rowkow), 2, sesja=s, sonda=sonda_wirtualna(m))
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
    wyn = wykonaj_sekcjami(n, m.wzorzec, program_rowki(n=2), 1, sonda=sonda_wirtualna(m))
    assert wyn["koniec"] == "brak_wzorca" and wyn["wykonane"] == 0


# ------------------------------------------------------------------ podział: różne postprocesory
KONTUR = ["G1 Z-0.5 F100", "G1 X60 F600", "G0 Z5"]


def _wrzeciono_przy_cieciu(sekcja):
    """Dla każdej linii tnącej (Z < 0): czy wrzeciono jest włączone. Prosty interpreter M3/M4/M5."""
    pracuje, wynik = False, []
    for ln in sekcja:
        u = ln.upper().replace(" ", "")
        if u.startswith(("M3", "M4")):
            pracuje = True
        elif u.startswith("M5"):
            pracuje = False
        elif "Z-" in u:
            wynik.append(pracuje)
    return wynik


@pytest.mark.parametrize("poczatek", [
    ["G21 G90", "M5", "G0 Z5", "G0 X50 Y50", "M3 S25000", "G4 P3"],          # M5 w nagłówku, M3 po dojeździe
    ["G21 G90", "G0 Z5", "M3 S25000", "G4 P3", "G0 X50 Y50"],                # M3 przed pierwszym ruchem XY
    ["G21 G90", "G0 X50 Y50", "G0 Z5", "S25000", "M3"],                      # XY przed Z, S osobno
    ["G21G90", "G0Z5", "M3S25000", "G0X50Y50"],                              # bez spacji
], ids=["m5-w-naglowku", "m3-na-poczatku", "xy-przed-z", "bez-spacji"])
def test_podzial_niezalezny_od_kolejnosci_poczatku(poczatek):
    prog = poczatek + KONTUR + ["G0 X50 Y70"] + KONTUR + ["G0 X50 Y90"] + KONTUR + ["M5", "G0 X0 Y0", "M30"]
    sek = podziel_na_sekcje(prog, 1)
    assert len(sek) == 3
    for s in sek:
        tnie = _wrzeciono_przy_cieciu(s)
        assert tnie == [True], s                                 # jedno zejście w materiał, wrzeciono pracuje
        assert s[-2:] == ["M5", "G0 Z5"] or s[-4:] == ["M5", "G0 Z5", "G0 X0 Y0", "M30"]
        assert any("S25000" in ln.replace(" ", "") for ln in s)
    assert [("M30" in s) for s in sek] == [False, False, True]   # koniec programu tylko w ostatniej sekcji
    assert sum(ln == "G0 X0 Y0" for s in sek for ln in s) == 1
    i_m5 = max(i for i, ln in enumerate(sek[-1]) if ln == "M5")
    assert sek[-1].index("M30") > i_m5


def test_podzial_wielu_blokow_m3_m5_zachowuje_obroty_kazdego():
    blok = lambda y, s: [f"G0 X50 Y{y}", f"M3 S{s}", "G4 P2"] + KONTUR + ["M5"]      # noqa: E731
    prog = ["G21 G90", "G0 Z5"] + blok(50, 20000) + blok(70, 25000) + blok(90, 25000) + ["M30"]
    sek = podziel_na_sekcje(prog, 2)
    assert len(sek) == 2
    assert [ln for ln in sek[0] if ln.startswith("M3 ")] == ["M3 S20000", "M3 S25000"]
    assert [ln for ln in sek[1] if ln.startswith("M3 ")] == ["M3 S25000"]
    assert sek[0].count("M5") == 2 and sek[1][-3:] == ["M5", "G0 Z5", "M30"]         # M5 z CAM między blokami
    assert all(_wrzeciono_przy_cieciu(s) and all(_wrzeciono_przy_cieciu(s)) for s in sek)
    assert sek[0].count("G4 P2") == 2 and sek[1].count("G4 P2") == 1                # postój po każdym włączeniu
    ciecia = [ln for s in sek for ln in s if ln.startswith("G1")]
    assert ciecia == [ln for ln in prog if ln.startswith("G1")]                     # nic nie zgubione ani podwójnie


@pytest.mark.parametrize("zly,czego", [
    (["(ALCNC-CORRECTED mapa=abc)", "G21 G90", "M3 S1000", "G0 X0 Y0", "G1 Z-1 F100", "G0 Z5", "M5"], "korekcie"),
    (["G21 G90", "M3 S1000", "G0 X0 Y0", "G91", "G1 Z-1 F100", "G90", "G0 Z5", "M5"], "G91"),
    (["G21 G90", "M3 S1000", "G0 X0 Y0", "G38.2 Z-5 F50", "G0 Z5", "M5"], "G38"),
    (["G21 G90", "M0", "M3 S1000", "G0 X0 Y0", "G1 Z-1 F100", "G0 Z5", "M5"], "M0"),
    (["G21 G90", "M3", "G0 X0 Y0", "G1 Z-1 F100", "G0 Z5", "M5"], "bez obrotów S"),
    (["G21 G90", "M3 S1000", "M5", "G0 X0 Y0", "G1 Z-1 F100", "G0 Z5"], "wyłączonym wrzecionie"),
    (["G21 G90", "M3 S1000", "G0 X0 Y0", "G1 Z-1 F100", "M5", "G0 Z5"], "w trakcie cięcia"),
    (["G21 G90", "M3 S1000", "G0 Z5"], "brak konturów"),
])
def test_podzial_odrzuca_z_powodem(zly, czego):
    with pytest.raises(ValueError, match=czego):
        podziel_na_sekcje(zly, 1)
    with pytest.raises(ValueError, match="co najmniej 1"):
        podziel_na_sekcje(zly, 0)


# ------------------------------------------------------------------ pełny łańcuch: CAM -> sekcje -> korekta
def test_lancuch_cam_sekcje_korekta_na_symulatorze_maszyny(cfg):
    """Każda sekcja korygowana osobno i wykonana na SimMaszyna (nierówna posadzka): głębokość jak w zadaniu,
    żadnego Naruszenia (sonda schowana przed M3, przejazdy nad posadzką)."""
    from autolevel import sim as S
    from autolevel.correct import koryguj
    from conftest import GLEBOKOSC, kalibruj, skanuj

    pw = S.nachylona(ax=0.01, ay=-0.005)
    m, sm = skanuj(pw, cfg, szum_sondy=0.005)
    oz = kalibruj(m, pw, cfg)["oz"]
    zadanie = S.zadanie_tekstowe(glebokosc=GLEBOKOSC)
    sekcje = podziel_na_sekcje(zadanie, 2)
    assert len(sekcje) == 5                                      # 8 konturów liter + okrąg
    sm.sonda_rozlozona = False
    sm.ciecia.clear()
    for sek in sekcje:
        wy, r = koryguj(sek, m, oz, cfg)
        assert r.blokady_sondy >= 1
        sm.wykonaj(wy)
        assert not sm.wrzeciono                                  # każda sekcja kończy na M5
    g = [d for _, _, d in S.glebokosci(sm, lambda x, y: m.z_interp(x, y) - oz, GLEBOKOSC)]
    assert len(g) > 3000
    assert max(abs(d - GLEBOKOSC) for d in g) <= 0.03
    # to samo zadanie w jednym pliku daje te same próbki dna – podział niczego nie zgubił
    _, sm2 = skanuj(pw, cfg, szum_sondy=0.005)
    sm2.sonda_rozlozona = False
    sm2.ciecia.clear()
    sm2.wykonaj(koryguj(zadanie, m, oz, cfg)[0])
    assert len(S.glebokosci(sm2, lambda x, y: m.z_interp(x, y) - oz, GLEBOKOSC)) == len(g)


def _mapa_plaska(h=0.0, oz=15.0):
    from autolevel.heightmap import Mapa
    m = Mapa.siatka(-150, 150, 4, -150, 50, 3, sonda_dx=60, wco_g54=[0, 0, 0])
    for i, j, x, y in m.punkty():
        m.z_wyzw[j][i] = oz + h + 0.002 * x
    return m, oz


def test_lancuch_cam_sekcje_korekta_nadzor(cfg):
    """Sekcje po korekcie (z testem G38.5 „sonda schowana”) przechodzą przez nadzór na wirtualnym grblHAL."""
    from autolevel.correct import koryguj
    mapa, oz = _mapa_plaska()
    # program_rowki ma zero w środku wirtualnego stanowiska, nie w rogu pola.
    cfg.x_min, cfg.x_max, cfg.y_min, cfg.y_max = mapa.granice()
    m = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0))
    n = Nadzorca(m, None, ustawienia())
    wyslane = []

    def przygotuj(sek):
        wy = koryguj(sek, mapa, oz, cfg)[0]
        wyslane.append(wy)
        return wy

    wyn = wykonaj_sekcjami(n, m.wzorzec, program_rowki(n=4), 2, sonda=sonda_wirtualna(m), przygotuj=przygotuj)
    assert wyn["koniec"] == "zakonczone" and wyn["wykonane"] == 2, wyn["zdarzenia"]
    assert len(wyslane) == 2 and all(any("G38.5" in ln for ln in wy) for wy in wyslane)
    assert not m.wrzeciono and not m.sonda_rozlozona


def test_blad_korekty_zatrzymuje_przed_pierwszym_ruchem(cfg):
    m = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0))
    n = Nadzorca(m, None, ustawienia())
    wywolania, start = [], list(m.mpos)

    def przygotuj(sek):
        wywolania.append(sek)
        if len(wywolania) == 2:
            raise RuntimeError("sekcja poza mapą")
        return sek

    with pytest.raises(RuntimeError):
        wykonaj_sekcjami(n, m.wzorzec, program_rowki(n=4), 2, sonda=sonda_wirtualna(m), przygotuj=przygotuj)
    assert m.wykonane == 0 and m.mpos == start


# ------------------------------------------------------------------ sonda boczna przy pomiarze wzorca
def _sonda_zepsuta(m, rozklada=True, chowa=True):
    s = sonda_wirtualna(m)
    return SondaBoczna(s.rozloz if rozklada else (lambda: None), s.schowaj if chowa else (lambda: None),
                       s.dx, s.dy, s.dz)


def test_pomiar_wzorca_stopka_sondy_a_nie_frezem():
    m = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0))
    n = Nadzorca(m, None, ustawienia())
    wyn = pomiar_wzorca(n, m.wzorzec, sonda=sonda_wirtualna(m))
    dz = m.sonda[2]
    assert wyn["wierzch"] == pytest.approx(m.wzorzec.h - dz, abs=0.01)       # MPos Z frezu = wzorzec + 15 mm
    assert wyn["skos X"] == pytest.approx(m.wzorzec.h - m.wzorzec.skos / 2 - dz, abs=0.01)
    assert not m.sonda_rozlozona and "P" in m.pn()                            # po pomiarze schowana


def test_sonda_nie_rozlozona_albo_nie_schowana_zatrzymuje():
    for kw, wykonane in ((dict(rozklada=False), 0), (dict(chowa=False), 0)):
        m = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0))
        n = Nadzorca(m, None, ustawienia())
        with pytest.raises(BladSondy):
            pomiar_wzorca(n, m.wzorzec, sonda=_sonda_zepsuta(m, **kw))
        m = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0))
        n = Nadzorca(m, None, ustawienia())
        wyn = wykonaj_sekcjami(n, m.wzorzec, program_rowki(n=2), 1, sonda=_sonda_zepsuta(m, **kw))
        assert wyn["koniec"] == "sonda" and wyn["wykonane"] == wykonane
        assert wyn["zdarzenia"][-1]["typ"] == "SONDA – STOP"
        assert not m.wrzeciono


def test_sondowanie_schowana_sonda_konczy_alarmem_bez_ruchu_w_dol():
    """Bez obsługi sondy bocznej (stare wywołanie) G38.2 przy schowanej sondzie daje ALARM 4 – frez nie jedzie
    w dół na wzorzec."""
    m = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0))
    n = Nadzorca(m, None, ustawienia())
    wyn = wykonaj_sekcjami(n, m.wzorzec, program_rowki(n=2), 1)
    assert wyn["koniec"] == "brak_wzorca"
    assert m.stan == "Alarm" and m.mpos[2] == pytest.approx(12.0)


# ------------------------------------------------------------------ drugi wzorzec S7b: obrót ramy (2026-12-13)
def _pom(dx, dy):
    """Pomiar wzorca po przesunięciu (dx, dy): skosy 45° zmieniają wysokość o −dx i −dy (przesuniecie_ramy)."""
    return {"wierzch": 0.0, "skos X": -dx, "skos Y": -dy}


def test_ruch_ramy_jeden_wzorzec_nie_widzi_obrotu_dwa_widza():
    import math
    import geometria as GE
    from nadzor.scenariusze import WzorzecPosadzki, ruch_ramy
    (x1, y1), (x2, y2) = GE.WZORCE_G54
    w1, w2 = WzorzecPosadzki(x1, y1), WzorzecPosadzki(x2, y2)
    th = math.radians(0.05)                     # obrót ramy wokół S7 (najgorszy przypadek dla jednego wzorca)
    d2 = (-th * (y2 - y1), th * (x2 - x1))
    pole = [(0.0, 0.0), (GE.P.POLE_X, 0.0), (0.0, GE.P.POLE_Y), (GE.P.POLE_X, GE.P.POLE_Y)]
    zero = _pom(0.0, 0.0)
    jeden = ruch_ramy(zero, _pom(0.0, 0.0), w1, pole)
    assert jeden["max"] == pytest.approx(0.0, abs=1e-12)        # alarm by nie zadziałał
    dwa = ruch_ramy([zero, zero], [_pom(0.0, 0.0), _pom(*d2)], [w1, w2], pole)
    assert dwa["kat"] == pytest.approx(th, rel=1e-9)
    assert dwa["rozciagniecie"] == pytest.approx(0.0, abs=1e-12)
    # najdalszy narożnik pola (0, 600): przesunięcie X = −θ·(600 − 100), Y = θ·(0 − 461)
    assert dwa["punkt"] == (0.0, GE.P.POLE_Y)
    assert dwa["w_punkcie"][0] == pytest.approx(-th * (GE.P.POLE_Y - y1))
    assert dwa["max"] > TOL_RAMY


def test_ruch_ramy_czyste_przesuniecie_jak_dawniej_i_niespojnosc():
    import geometria as GE
    from nadzor.scenariusze import WzorzecPosadzki, ruch_ramy
    w = [WzorzecPosadzki(*xy) for xy in GE.WZORCE_G54]
    zero = _pom(0.0, 0.0)
    r = ruch_ramy([zero, zero], [_pom(0.03, -0.02), _pom(0.03, -0.02)], w, [(0, 0), (400, 600)])
    assert r["kat"] == pytest.approx(0.0, abs=1e-12) and r["max"] == pytest.approx(0.03)
    # S7b „odjechał” wzdłuż odcinka S7–S7b (oś Y): bryła sztywna tak nie może – wzorzec odklejony / potrącony
    r = ruch_ramy([zero, zero], [_pom(0.0, 0.0), _pom(0.0, 0.08)], w, [])
    assert r["rozciagniecie"] == pytest.approx(0.08)
    assert ruch_ramy([zero, zero], [zero, {"wierzch": None, "skos X": 0.0, "skos Y": 0.0}], w) is None


def _obrot(wzorce):
    """Rama obraca się o 0,05° wokół pierwszego wzorca po linii 40 – w 1. sekcji także przy dwóch wzorcach
    (pomiar bazowy dwóch wzorców zajmuje więcej linii niż jednego)."""
    w0 = wzorce[0]
    m = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0), wzorzec=wzorce,
                           usterki={"obrot_ramy": (40, 0.05, w0.x, w0.y)})
    n = Nadzorca(m, None, ustawienia())
    return wykonaj_sekcjami(n, wzorce if len(wzorce) > 1 else wzorce[0], program_rowki(n=6), 2,
                            sonda=sonda_wirtualna(m))


def test_obrot_wokol_wzorca_jeden_wzorzec_przepuszcza_dwa_zatrzymuja():
    from nadzor.scenariusze import WzorzecPosadzki
    s7, s7b = WzorzecPosadzki(150.0, 60.0), WzorzecPosadzki(150.0, -240.0)
    jeden = _obrot([s7])
    assert jeden["koniec"] == "zakonczone"                    # luka jednego wzorca – dlatego S7b
    assert max(jeden["max_w_obszarze"]) <= TOL_RAMY
    dwa = _obrot([s7, s7b])
    assert dwa["koniec"] == "poslizg" and dwa["wykonane"] == 1
    assert dwa["obroty_deg"][0] == pytest.approx(0.05, abs=0.005)
    assert dwa["max_w_obszarze"][0] > TOL_RAMY
    assert "obrót ramy" in dwa["zdarzenia"][-1]["opis"]


def test_dwa_wzorce_bez_ruchu_i_przy_przesunieciu():
    from nadzor.scenariusze import WzorzecPosadzki
    wz = [WzorzecPosadzki(150.0, 60.0), WzorzecPosadzki(150.0, -240.0)]
    for us, koniec in (({}, "zakonczone"), ({"poslizg_ramy": (40, 0.40, 0.0)}, "poslizg")):
        m = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0), wzorzec=wz, usterki=us)
        wyn = wykonaj_sekcjami(Nadzorca(m, None, ustawienia()), wz, program_rowki(n=4), 2, sonda=sonda_wirtualna(m))
        assert wyn["koniec"] == koniec
        assert all(abs(k) < 0.002 for k in wyn["obroty_deg"])


@pytest.mark.parametrize(("ruchy", "granice"), [
    (["G0 X50 Y440", "G2 X350 I150 J0"], (50, 350, 440, 590)),
    (["G0 X50 Y440", "G3 X350 R150"], (50, 350, 290, 440)),
    (["G0 X1 Y0", "G3 X0 Y1 R-1"], (0, 2, 0, 2)),
    (["G0 X100 Y100", "G2 X100 Y100 I20", "X100 Y100 I-10"], (80, 140, 80, 120)),
])
def test_obrys_xy_obejmuje_ekstrema_lukow(ruchy, granice):
    from nadzor.sekcje import obrys_xy
    xmin, xmax, ymin, ymax = granice
    assert set(obrys_xy(["G21 G90 G17", *ruchy])) == {
        (x, y) for x in (xmin, xmax) for y in (ymin, ymax)
    }


def test_obrot_ramy_zatrzymuje_prace_gdy_tylko_luk_przekracza_limit(monkeypatch):
    from types import SimpleNamespace
    import nadzor.sekcje as sekcje

    wzorce = [SimpleNamespace(x=461, y=y) for y in (100, 560)]
    monkeypatch.setattr(sekcje, "pomiar_wzorca", lambda *args, **kw: next(pomiary))
    d = iter([(0.046, 0.040), (-0.046, 0.040)] * 2)
    monkeypatch.setattr("nadzor.scenariusze.przesuniecie_ramy", lambda *a: next(d))
    wykonane = []
    zdarzenia = []
    n = SimpleNamespace(
        w=SimpleNamespace(zdarzenia=zdarzenia),
        wykonaj=lambda sek: (wykonane.append(sek), SimpleNamespace(koniec="zakonczone"))[1],
        zdarzenie=lambda typ, opis: zdarzenia.append({"typ": typ, "opis": opis}),
    )
    prog = ["G21 G90 G17", "G0 Z5", "M3 S25000",
            "G0 X50 Y440", "G1 Z-0.5 F100", "G2 X350 I150 J0 F600", "G0 Z5",
            "G0 X50 Y440", "G1 Z-0.5 F100", "G1 X350", "G0 Z5", "M5"]
    # Jeśli kontrola przepuści pierwszą sekcję, pomiar po drugiej ma być dostępny.
    pomiary = iter([[{"z": z}, {"z": z}] for z in (0, 1, 2)])
    wynik = wykonaj_sekcjami(n, wzorce, iter(prog), 1)
    assert wynik["koniec"] == "poslizg"
    assert wynik["sekcji"] == 2
    assert wynik["wykonane"] == len(wykonane) == 1
    assert wynik["max_w_obszarze"] == pytest.approx([0.052])

@pytest.mark.parametrize("luk", ["G2 X350 R50", "G2 X350 I150 R150", "G18 G2 X350 I150"])
def test_bledny_luk_jest_odrzucony_przed_pierwszym_pomiarem(luk):
    prog = ["G21 G90 G17", "G0 Z5", "M3 S25000", "G0 X50 Y440",
            "G1 Z-0.5 F100", luk, "G0 Z5", "M5"]
    with pytest.raises(ValueError, match="linia 6"):
        wykonaj_sekcjami(None, [], prog, wco=(0, 0, 0))
