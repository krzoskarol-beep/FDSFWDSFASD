"""Koszt w Polsce (bom/ceny_pl.csv -> bom/KOSZT_PL.md): pokrycie BOM, ilości, statusy, sumy, brak zmyślonych cen."""
import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bom"))

import bom as B  # noqa: E402
import koszt_pl as K  # noqa: E402


@pytest.fixture(scope="module")
def pl():
    return K.wczytaj_pl()


def test_csv_bez_przesunietych_pol():
    with open(ROOT / "bom" / "ceny_pl.csv", encoding="utf-8") as f:
        r = list(csv.reader(f, delimiter=";"))
    assert all(len(w) == len(r[0]) for w in r), [w[0] for w in r if len(w) != len(r[0])]


def test_kazda_pozycja_bom_ma_wiersz_pl(pl):
    us = {w["id"] for w in B.wczytaj()}
    assert us <= {w["bom_id"] for w in pl}
    assert len({w["id"] for w in pl}) == len(pl)


def test_ilosci_wystarczaja(pl):
    for w in pl:
        if w["status"] != "brak_ceny":
            assert int(w["opakowan"]) * int(w["opakowanie_szt"]) >= int(w["potrzeba"]), w["id"]


def test_ilosci_modelu_1do1(pl):
    """Pokrycie części z modelu 1:1 także w koszyku PL (np. tulejki N1 kupowane osobno)."""
    zl = B.zlaczne_modelu()
    kup = {}
    for w in pl:
        kup.setdefault(w["bom_id"], []).append(w)
    for nazwa, pozycja in B.POKRYCIE.items():
        assert pozycja in kup, nazwa
    n_tulejek = sum(n for k, n in zl.items() if "(N1)" in k)
    assert sum(int(w["opakowan"]) * int(w["opakowanie_szt"]) for w in kup["N1"] if w["id"] != "N1") >= n_tulejek
    r6 = next(w for w in pl if w["id"] == "R6")
    assert int(r6["potrzeba"]) >= zl["nakrętka T M5 do V-slot"] + 2 * zl["kątownik narożny 2020 (R9)"]


def test_statusy_i_zrodla(pl):
    for w in pl:
        assert w["status"] in K.STATUSY, w["id"]
        if w["status"] in ("sprawdzona", "niejednoznaczna"):
            assert w["waluta"] == "PLN" and w["link"].startswith("https://") and w["sprawdzono"], w["id"]
        if w["status"] == "przeliczenie":
            assert w["waluta"] != "PLN", w["id"]                # przeliczenie zawsze z obcej waluty
        if w["status"] == "brak_ceny":
            assert w["koszt"] is None and not w["cena_opak"], w["id"]
        else:
            assert w["koszt"] > 0, w["id"]


def test_sumy_i_raport(pl):
    tekst, m, s, sm = K.raport(pl)
    maszyna = sum(w["koszt"] for w in pl if w["koszt"] is not None and w["kategoria"] in B.KAT_MASZYNA)
    assert sum(sm) == pytest.approx(maszyna)
    assert m[0] < m[1] < s[0]
    assert "NIEZWERYFIKOWANE" in tekst and K.KURS_ZRODLO in tekst
    for w in pl:
        if w["status"] == "brak_ceny":
            assert f"{w['id']} {w['pozycja_pl']}" in tekst


def test_zlaczne_przeliczone_z_bom(pl):
    z_pl = sum(w["koszt"] for w in pl if w["kategoria"] == "złączne")
    z_us = sum(w["koszt"] for w in B.wczytaj() if w["kategoria"] == "złączne")
    assert z_pl == pytest.approx(z_us * K.KURS["USD"])


def test_raport_zgodny_z_repozytorium(pl):
    tekst, *_ = K.raport(pl)
    assert (ROOT / "bom" / "KOSZT_PL.md").read_text(encoding="utf-8") == tekst


def test_oszczednosci(pl):
    """Zamiany: koszt = towar (z VAT, gdy trzeba) + cło i opłata za pozycję; różnica wobec obecnych pozycji."""
    osz = K.oszczednosci(pl)
    po_id = {w["id"]: w for w in pl}
    assert {o["id"] for o in osz} and len({o["id"] for o in osz}) == len(osz)
    for o in osz:
        assert o["link"].startswith("https://") and o["sprawdzono"] and o["status"] in K.STATUSY[:2], o["id"]
        if o["waluta"] == "PLN":
            assert o["doliczyc_vat"] == "0" and o["pozycje_celne"] == "0", o["id"]   # ceny PL są już brutto
        jedn = (K.CLO_POZYCJA_EUR + K.OPLATA_POZYCJA_EUR) * K.KURS["EUR"]
        assert o["clo"] == pytest.approx(int(o["pozycje_celne"]) * jedn)
        baza = sum(po_id[i]["koszt"] or 0 for i in o["zastepuje"].split())
        assert o["roznica"] == pytest.approx(baza - o["koszt"])
    tekst, *_ = K.raport(pl)
    assert "Nie kupować z Chin" in tekst and all(o["id"] in tekst for o in osz)
    # elementy łańcucha bezpieczeństwa i 230 V nie mają zamian z Chin
    assert not any(i in ("E2", "E4", "E7", "E9", "E12", "E18", "W1", "B1") for o in osz for i in o["zastepuje"].split()
                   if o["waluta"] != "PLN" and int(o["pozycje_celne"]) > 0)
