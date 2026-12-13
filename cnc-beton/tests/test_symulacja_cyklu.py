"""Pełny cykl programów na symulatorach (scripts/symulacja_cyklu.py) – wyniki muszą trzymać kryteria."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def wyn():
    spec = importlib.util.spec_from_file_location("symulacja_cyklu", ROOT / "scripts" / "symulacja_cyklu.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    w, linie = mod.przebieg()
    w["_mod"], w["_linie"] = mod, linie
    return w


def test_a_normalny_cykl(wyn):
    a, mod = wyn["A"], wyn["_mod"]
    assert not a["walidacja"]
    assert a["oz"] == pytest.approx(mod.C_P - mod.L0, abs=0.01)          # oz z czujnika = geometria
    assert a["wejscia"]["ok"]
    assert a["gleb"]["bl_max"] <= mod.TOL_GLEB
    assert a["bez_mapy"]["bl_max"] > 5 * a["gleb"]["bl_max"]             # mapa naprawdę coś daje


def test_b_wymiana_frezu_tylko_pomiar(wyn):
    b, a, mod = wyn["B"], wyn["A"], wyn["_mod"]
    assert b["blokada"] == "FREZ"
    assert b["oz"] == pytest.approx(a["oz"] - 0.5, abs=0.01)
    assert b["gleb"]["bl_max"] <= mod.TOL_GLEB
    assert b["stary_oz"]["min"] > 0.8 + 0.4                               # bez pomiaru: o 0,5 mm za głęboko


def test_c_poslizg_zatrzymuje_i_uniewaznia_mape(wyn):
    c = wyn["C"]
    ok, zly = c["bez poślizgu"], c["poślizg ramy X +0,40 mm w 1. sekcji"]
    assert ok["koniec"] == "zakonczone" and ok["wykonane"] == ok["sekcji"]
    assert zly["koniec"] == "poslizg" and zly["wykonane"] == 1 and not zly["wrzeciono"]
    assert "MAPA" in c["po_poslizgu"]
    assert ok["pods"]["sila_maks_N"] < ok["pods"]["F_dop_N"]


def test_c_obrot_ramy_widzi_dopiero_drugi_wzorzec(wyn):
    c = wyn["C"]
    jeden = c["obrót ramy 0,05° wokół wzorca S7, tylko S7"]
    dwa = c["obrót ramy 0,05° wokół wzorca S7, wzorce S7 i S7b"]
    assert jeden["koniec"] == "zakonczone"                 # luka jednego wzorca
    assert dwa["koniec"] == "poslizg" and dwa["wykonane"] == 1 and not dwa["wrzeciono"]


def test_d_przerwa_czujnika_konczy_na_z_bezp(wyn):
    d = wyn["D"]
    assert d["kod"] == "PRZERWA" and d["z_koniec"] == d["z_bezp"]


def test_e_garb_pod_wejsciem_blokuje(wyn):
    e = wyn["E"]
    assert not e["walidacja"]                                             # sama mapa go nie widzi
    assert not e["wejscia"]["ok"] and e["wejscia"]["zle"][0]["powod"] == "garb"


def test_f_ai_tylko_tekst(wyn):
    f = wyn["F"]
    assert "tylko propozycje" in f["prompt"] and f["propozycje"]


def test_docs18_aktualny(wyn):
    doc = (ROOT / "docs" / "18_symulacja_cyklu.md").read_text(encoding="utf-8")
    assert "\n".join(wyn["_linie"]) in doc, "uruchom: python scripts/symulacja_cyklu.py --md docs/18_symulacja_cyklu.md"
