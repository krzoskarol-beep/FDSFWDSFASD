"""Stopki kotwiące (opcja, docs/15 rozdz. 6): geometria, obliczenia, raport w docs/15, BOM poza ceną maszyny.

Bez CadQuery – model i DXF sprawdza job „cad” (cad/out/kolizje.md, tests/test_plaskie.py) i „szczegoly”.
"""
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "calc"))
sys.path.insert(0, str(ROOT / "bom"))

import geometria as G  # noqa: E402
import kotwienie as K  # noqa: E402
import parametry as P  # noqa: E402
import bom as B  # noqa: E402


@pytest.fixture(scope="module")
def b():
    return K.bilans()


def test_geometria_katownika():
    a, t = P.KOTWA_KAT
    assert G.KOTWA_Y0 == pytest.approx(G.POP_Y + 20.0)                       # lico zewnętrzne poprzeczki 2040
    assert P.Z_POPRZECZKA[0] < G.KOTWA_Z_M5 < P.Z_POPRZECZKA[1]               # M5 w bocznym rowku poprzeczki
    assert G.KOTWA_Z_M5 + P.KOTWA_FASOLKA <= a                                # fasolka mieści się w półce
    assert G.KOTWA_Y0 + t < G.KOTWA_OTW_Y - P.KOTWA_OTW_D / 2                 # otwór wkręta poza półką pionową
    assert G.KOTWA_OTW_Y + P.KOTWA_OTW_D / 2 < G.KOTWA_Y0 + a                 # i w obrysie półki poziomej
    assert G.KOTWA_RAMIE == pytest.approx(G.KOTWA_Z_M5 - t / 2)


def test_katownik_poza_balastem_i_silnikami():
    """|X| kątownika: poza workami balastu (środek poprzeczki) i przed oprawami silników Y (|X| ≥ 354)."""
    assert P.KOTWA_X + P.KOTWA_L / 2 < 354.0
    assert P.KOTWA_X - P.KOTWA_L / 2 > 100.0
    for dx in (-P.KOTWA_M5_DX, P.KOTWA_M5_DX):                               # M5 w obrysie odcinka z mostkiem
        assert abs(dx) + 5.5 / 2 + 3.0 <= P.KOTWA_L / 2


def test_podatnosc_wzor():
    I = P.KOTWA_L * G.KOTWA_T ** 3 / 12
    assert I == pytest.approx(625.0)
    pod = K.podatnosc()
    assert pod["ramie"] == pytest.approx(G.KOTWA_RAMIE ** 3 / (3 * P.E_STAL * I))
    assert pod["z_polka"] > pod["ramie"]
    # cieńszy kątownik z BOM USA: sztywność ~ t³
    assert K.podatnosc(K.T_US)["ramie"] / pod["ramie"] == pytest.approx((G.KOTWA_T / K.T_US) ** 3)


def test_ramie_trzyma_w_kryterium(b):
    assert b["F_kat"] == pytest.approx(K.F_S4 / K.N_KAT)
    assert b["dY"] < b["dY_max"] <= K.KRYTERIUM
    assert b["dY_max_us"] <= K.KRYTERIUM


def test_docisk_m5_z_zapasem(b):
    assert b["N_m5_wym"] == pytest.approx(K.F_S4 / (K.MI_STAL_AL * K.N_M5))
    assert b["N_m5"] == pytest.approx(3000.0)
    assert b["zapas_m5"] > 10


def test_temperatura(b):
    assert b["dl_y"] == pytest.approx(11e-6 * 2 * G.KOTWA_OTW_Y * K.DT_PRACA)
    assert b["dt_poslizg_x"] < K.DT_PRACA                    # dlatego w procedurze: poluzować i dokręcić M5
    assert b["dl_x"] / 2 < K.KRYTERIUM


def test_masa_i_regulacja(b):
    assert b["masa_kat"] == pytest.approx(0.27, abs=0.01)
    assert b["regulacja"] == (P.H_STOPA - P.KOTWA_FASOLKA, P.H_STOPA + P.KOTWA_FASOLKA)


def test_sila_s4_zgodna_z_docs11():
    tekst = (ROOT / "docs" / "11_nadzor_symulacja.md").read_text(encoding="utf-8")
    assert f"{K.F_S4:.1f}".replace(".", ",") in tekst


def test_raport_w_docs15_aktualny():
    tekst = K.DOC.read_text(encoding="utf-8")
    assert K.wstaw(tekst, K.raport()) == tekst, "uruchom: python calc/kotwienie.py"
    assert "NIEZWERYFIKOWANE" in K.raport()
    assert "PRZEKROCZONE" not in K.raport()


def test_raport_oznacza_przekroczenie():
    b = K.bilans(F=K.F_S4 * 10)
    assert "PRZEKROCZONE" in K.raport(b)


def test_f_bez_minus_zera():
    assert K.f(-0.00001) == "0,0"
    assert K.f(math.pi, 2) == "3,14"


def test_bom_opcja_poza_cena_maszyny():
    w = {x["id"]: x for x in B.wczytaj()}
    for i in ("R11", "R12"):
        assert w[i]["kategoria"] == B.KAT_KOTWIENIE
        assert B.KAT_KOTWIENIE not in B.KAT_MASZYNA
    assert B.POKRYCIE["wkręt do betonu 7,5×60 (R12)"] == "R12"
    zl = B.zlaczne_modelu()
    assert zl["wkręt do betonu 7,5×60 (R12)"] == K.N_KAT
    assert int(w["R12"]["potrzeba"]) == K.N_KAT
    assert int(w["R6"]["potrzeba"]) == zl["nakrętka T M5 do V-slot"]
    tekst, _, _ = B.raport(list(w.values()))
    assert "opcja kotwienia" in tekst
