"""Niezależna weryfikacja (docs/10): druga metoda musi potwierdzać docs/02 albo wykazać zapas."""
import pytest

from calc import mechanika_drewno as M
from calc import weryfikacja as V


def test_lancuch_x_zawiera_obrot_wozka_wokol_pionu():
    nazwy = [n for n, _ in M.lancuch("X", M.WB, naped="sruba")]
    assert any(n.startswith("wózek X – obrót wokół pionu") for n in nazwy)


def test_model_bryl_potwierdza_poprawiony_lancuch_x():
    r = V.porownanie(0.0)["X"]
    assert r["d_bryly"] == pytest.approx(r["d_docs"], rel=0.05)


@pytest.mark.parametrize("os_", ["Y", "Z"])
def test_lancuch_y_z_zachowawczy_wzgledem_modelu_bryl(os_):
    for x in (0.0, V.X_POLE):
        r = V.porownanie(x)[os_]
        assert r["d_bryly"] <= r["d_docs"]


def test_bez_obrotu_wokol_pionu_model_bryl_wykrywa_brak():
    """Gdyby człon wrócił do zera, model brył pokazałby rozbieżność > 20 %."""
    el = [k for n, k in M.lancuch("X", M.WB, naped="sruba") if not n.startswith("wózek X – obrót wokół pionu")]
    d_stary = M.WB.fxy * sum(1 / k for k in el)
    assert V.porownanie(0.0)["X"]["d_bryly"] > 1.2 * d_stary


def test_mes_zgodny_ze_wzorami():
    for _, wzor, mes in V.sprawdz_mes():
        assert mes == pytest.approx(wzor, rel=0.01)


@pytest.mark.parametrize("w", M.WARIANTY, ids=lambda w: w.nazwa)
def test_kienzle_srednia_rowna_energii(w):
    ft_sr, szczyt, _ = V.kienzle(w)
    assert ft_sr == pytest.approx(w.moc / w.vc, rel=0.01)
    assert szczyt > ft_sr


def test_sila_utkniecia_jak_w_planie_proby():
    assert [round(V.sila_utkniecia(x)) for x in (0.26, 0.50, 0.70)] == [66, 127, 178]


def test_predkosc_krytyczna_powyzej_ustawien():
    for L in (M.P.SRUBA_X_L, M.P.SRUBA_Y_L):
        assert 0.8 * V.obroty_krytyczne(L) * M.P.SRUBA_SKOK_XY > 3000


def test_monte_carlo_powtarzalne_i_napisy_prawie_zawsze():
    _, p1, _ = V.monte_carlo(n=300, seed=3)
    _, p2, _ = V.monte_carlo(n=300, seed=3)
    assert p1 == p2
    _, pa, _ = V.monte_carlo(n=300, seed=3, w=M.WARIANTY[0])
    assert pa > 0.85 and pa > p1


def test_energia_skrawania_dominuje_wrazliwosc():
    arr, _, _ = V.monte_carlo(n=400, seed=2)
    assert V.wrazliwosc(arr)[0][0] == "u"


def test_ulepszenia_nie_pogarszaja_i_rekomendacja_ma_zapas():
    ul = V.ulepszenia()
    assert ul[0]["zapas"] > 0
    assert all(u["f_dop"] >= ul[0]["f_dop"] - 1e-9 for u in ul)
