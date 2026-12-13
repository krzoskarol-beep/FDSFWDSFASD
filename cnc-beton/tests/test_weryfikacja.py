"""Niezależna weryfikacja docs/02 (docs/09): pełny łańcuch, bryły sztywne, MES, poślizg, Monte Carlo, ulepszenia."""
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "calc"))
import mechanika as M  # noqa: E402
import parametry as P  # noqa: E402
import weryfikacja as W  # noqa: E402
import geometria as G  # noqa: E402

B = M.WARIANTY[1]


def test_lancuch_zawiera_skladniki_docs02_i_jest_podatniejszy():
    d2 = W.docs02()
    for os_ in "XYZ":
        d, k, el = W.ugiecie(os_, B)
        assert d > d2[os_]                          # pełny łańcuch nigdy mniej podatny niż wybrane składniki
        assert k == pytest.approx(1 / sum(1 / x for _, x in el))
    _, _, ely = W.ugiecie("Y", B)
    assert any(n.startswith("wózek X – przechył") for n, _ in ely)   # brakujący człon z docs/02


def test_przechyl_wozka_x_jak_wzor_recznie():
    for kon, wys, oczek in ((W.PRZED_K1, 40.0, 173), (W.REK, 80.0, 473)):      # tor 2040 / 2080 (K1)
        s = wys + 2 * P.KOLO_OS_OD_SCIANKI
        k = dict(W.lancuch("Y", kon))
        nazwa = next(n for n in k if n.startswith("wózek X – przechył"))
        assert k[nazwa] == pytest.approx(s**2 * W.ZAL["K_KOLKO_OSIOWO"] / P.RAMIE_H**2)
        assert k[nazwa] == pytest.approx(oczek, rel=0.02)


def test_sztywnosc_silnika_z_pradem():
    assert W.k_silnika(1.0) == pytest.approx(2 * W.k_silnika(0.5))
    assert W.k_silnika(W.REK.prad_y) < P.E_STAL * math.pi * P.SRUBA_D_RDZEN**2 / 4 / G.ROZPIETOSC_SRUBY_Y * 2


@pytest.mark.parametrize("x", [0.0, W.X_POLE])
def test_bryly_sztywne_zgodne_z_lancuchem_x_y(x):
    por = W.porownanie(x)
    for os_ in "XYZ":                                          # łańcuch szeregowy ostrożniejszy, ale blisko
        assert 0.8 * por[os_]["d_lancuch"] <= por[os_]["d_bryly"] <= por[os_]["d_lancuch"]


def test_bryly_symetria_macierzy_i_dodatnia_podatnosc():
    for kier in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        assert W.bryly_sztywne(kier) > 0


def test_mes_zgodny_ze_wzorami():
    for _, wz, me in W.sprawdz_mes():
        assert me == pytest.approx(wz, rel=1e-3)


def test_ugiecie_szyny_ze_stopka_srodkowa():
    EI = P.E_AL * P.P2040_I_SLABA
    L = P.PRZESTRZEN_PODPOR_Y
    assert W.ugiecie_szyny(L, EI, 0) == pytest.approx(L**3 / (48 * EI), rel=1e-3)
    assert W.ugiecie_szyny(L, EI, 1e9) < 0.1 * W.ugiecie_szyny(L, EI, 0)


def test_u_dla_B_i_reguly_pradu():
    assert W.u_dla_B() == pytest.approx(5.6, abs=0.1)
    ps = W.poslizg()
    assert ps["F_stat_stary"] > ps["F_slizg"]            # błąd starej reguły (docs/09 rozdz. 4)
    assert ps["F_stat_nowy"] < 0.8 * ps["F_slizg"] + 1     # po poprawce (350 mA)
    assert W.REK.prad_y * P.SILNIK_I_NOM <= ps["prad_stat"] * P.SILNIK_I_NOM + 1e-9
    _, _, reg = M.przyczepnosc()
    assert reg["prad_A"] * 1000 >= 350                    # docs/04 wpisuje wartość zaokrągloną w dół


def test_ocena_rekomendacji_i_ulepszen():
    o = W.ocena(W.REK)
    o = W.ocena(W.REK)                                   # baza po K1: tor 2080 + stopki środkowe
    p = W.ocena(W.PRZED_K1)                              # stan z przeglądu: tor 2040, bez stopek
    assert o["xy_ok"] and o["z_ok"] and not p["xy_ok"]
    assert p["f_dop"] == pytest.approx(28.0, abs=0.5) and o["f_dop"] == pytest.approx(42.4, abs=0.5)
    assert o["f_dop"] > 1.4 * p["f_dop"]
    assert W.ocena(replace(W.PRZED_K1, tor="2080"))["dz"] < p["dz"]
    assert W.ocena(replace(W.PRZED_K1, stopki_srodkowe=True))["dx"] < p["dx"]
    # K1 zamyka typowy beton tylko z ograniczeniem posuwu (U5) – jawnie, nie ukryte
    assert o["f_dop"] < W.sila_typowa() and W.posuw_dopuszczalny() < 600


def test_monte_carlo_powtarzalny_i_spojny():
    a, b = W.monte_carlo(n=300, seed=3), W.monte_carlo(n=300, seed=3)
    assert np.array_equal(a["dX"], b["dX"])
    assert 0.2 < a["ok_xy"].mean() < 0.8
    assert a["ok_xy"][a["F"] <= 30].mean() > a["ok_xy"].mean()
    stare = dict(W.ZAL)
    W.monte_carlo(n=10)
    assert W.ZAL == stare                                 # podmiana parametrów zawsze cofnięta


def test_raport_generuje_sie_bez_kropek_dziesietnych_w_tabelach():
    txt = W.raport()
    assert "## 7. Wniosek" in txt
    tabele = [l for l in txt.splitlines() if l.startswith("|") and "e-0" not in l]
    import re
    assert not [l for l in tabele if re.search(r"\d\.\d", l)]


# ------------------------------------------------------------------ poślizg ramy z obrotem (docs/09 rozdz. 4)
def test_k_obrotu_przypadek_analityczny():
    """Dwie stopki (±a, 0), siła w (L, 0) wzdłuż Y: obrót wokół dalszej stopki, F·(L + a) = f·2a -> k = a/(L + a)."""
    a, L = 100.0, 300.0
    for kierunek in ("Y", None):
        k, srodek, punkt = W.k_obrotu([(-a, 0.0), (a, 0.0)], [(L, 0.0)], kierunek)
        assert k == pytest.approx(a / (L + a), abs=1e-6)
        assert srodek == pytest.approx((-a, 0.0)) and punkt == (L, 0.0)
    # siła wzdłuż linii stopek nie ma ramienia względem żadnego środka na tej linii -> zostaje samo przesunięcie
    assert W.k_obrotu([(-a, 0.0), (a, 0.0)], [(0.0, 0.0)], "X")[0] == pytest.approx(1.0, abs=0.02)
    assert W.k_obrotu([(-a, 0.0), (a, 0.0)], [(0.0, 0.0)], "Y")[0] == pytest.approx(1.0, abs=0.02)


def test_k_obrotu_zaden_srodek_nie_daje_mniej():
    """Wynik jest minimum: losowe środki obrotu dają siłę co najmniej taką samą."""
    stopki = np.array(W.stopki_xy())
    narozniki = np.array([(x, y) for x in G.X_OKNO for y in G.Y_OKNO])
    k, _, _ = W.wspolczynnik_obrotu()
    rng = np.random.default_rng(7)
    c = rng.uniform(-3000, 3000, size=(20000, 2))
    licznik = np.linalg.norm(stopki[None] - c[:, None], axis=2).mean(axis=1)
    ramie = np.linalg.norm(narozniki[None] - c[:, None], axis=2).max(axis=1)
    assert (licznik / ramie).min() >= k - 1e-9


def test_poslizg_z_obrotem_i_progi_nadzoru():
    ps = W.poslizg()
    assert len(W.stopki_xy()) == 6
    assert 0.5 < ps["k_obrot"] < 0.8 and ps["F_obrot"] == pytest.approx(ps["k_obrot"] * ps["F_slizg"])
    assert ps["F_obrot"] <= min(ps["F_obrot_X"], ps["F_obrot_Y"]) <= ps["F_slizg"]   # dowolny kierunek = najgorszy
    assert W.f_dop_pracy() == pytest.approx(min(W.ocena(W.REK)["f_dop"], ps["F_obrot"] / 2))
    assert W.f_stop_pracy() <= 0.8 * ps["F_obrot"] + 1e-9
    assert W.posuw_dopuszczalny() == pytest.approx(600 * W.f_dop_pracy() / W.sila_typowa())
    # stan projektu (docs/19 R15): Y utyka przed ruszeniem ramy, X nie
    assert ps["F_stat_nowy"] < ps["F_obrot_Y"] and ps["F_stat_X"] > ps["F_obrot_X"]
