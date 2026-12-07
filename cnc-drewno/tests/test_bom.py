"""BOM: spójność ilości i kosztów, uczciwość wniosku o budżecie."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bom"))
import bom as B  # noqa: E402


def test_linki_i_statusy():
    for r in B.wczytaj():
        assert r["status_ceny"] in ("sprawdzona", "szacunek", "niejednoznaczna"), r["id"]
        if r["status_ceny"] == "sprawdzona":
            assert r["link"].startswith("https://"), r["id"]


def test_koszt_rekomendacji_i_alternatywy():
    tekst, maszyna, pasek, po_bez = B.raport()
    assert B.MD.REK == "sruba"
    assert abs((maszyna - pasek) - (B.MD.koszt_napedu("sruba") - B.MD.koszt_napedu("pasek"))) < 1e-6
    assert po_bez < maszyna
    assert "nie spina się" in tekst            # cel 750 nieosiągnięty – raport musi to powiedzieć
    assert maszyna > B.CEL[1]


def test_cieciom_nie_podlegaja_bezpieczenstwo_i_odciag():
    zmiany = " ".join(c[2] for c in B.ciecia(B.wczytaj())).lower()
    for slowo in ("e-stop", "przekaźnik", "osłon", "odciąg", "odkurzacz"):
        assert slowo not in zmiany


def test_proba_jednej_osi_tansza_od_maszyny():
    tekst, maszyna, *_ = B.raport()
    assert "Najtańsza próba jednej osi" in tekst
    ids = {r["id"] for r in B.wczytaj()}
    assert set(B.PROBA_X) <= ids
    assert not ({"W1", "N10", "NS1", "X1", "X2"} & set(B.PROBA_X))   # bez frezarki, Z, osi Y i odciągu
