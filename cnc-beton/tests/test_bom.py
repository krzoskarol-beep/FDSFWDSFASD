"""BOM (przegląd K2/W3/W5): suma, złączne z modelu 1:1 z ceną i numerem, pokrycie części niestandardowych."""
import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bom"))

import bom as B  # noqa: E402


@pytest.fixture(scope="module")
def wiersze():
    return B.wczytaj()


def test_csv_bez_przesunietych_pol():
    with open(ROOT / "bom" / "bom.csv", encoding="utf-8") as f:
        r = list(csv.reader(f, delimiter=";"))
    assert all(len(w) == len(r[0]) for w in r), [w[0] for w in r if len(w) != len(r[0])]


def test_id_unikalne(wiersze):
    ids = [w["id"] for w in wiersze]
    assert len(ids) == len(set(ids))


def test_suma_rowna_sumie_pozycji(wiersze):
    s = B.sumy(wiersze)
    assert sum(s.values()) == pytest.approx(sum(float(w["cena_opak_usd"]) * int(w["opakowan"]) for w in wiersze))
    _, maszyna, _ = B.raport(wiersze)
    assert maszyna == pytest.approx(sum(w["koszt"] for w in wiersze if w["kategoria"] in B.KAT_MASZYNA))


def test_kazda_normalia_modelu_ma_cene_i_numer(wiersze):
    zl = B.zlaczne_modelu()
    normalie = {B.klucz_normalii(n): k for n, k in zl.items() if n not in B.POKRYCIE}
    z = {w["pozycja"].split(" – ")[0]: w for w in wiersze if w["kategoria"] == "złączne"}
    assert set(z) == set(normalie)
    for k, n in normalie.items():
        w = z[k]
        assert w["link"].startswith(("https://boltdepot.com/", "https://www.boltdepot.com/")), k
        assert w["uwagi"].startswith("nr "), k
        assert int(w["opakowan"]) * int(w["opakowanie_szt"]) >= B.kup_sztuk(n) >= n + B.ZAPAS_MIN


def test_zlaczne_to_setki_sztuk_nie_jedna_pozycja(wiersze):
    """K2: ~300 szt. z modelu 1:1 nie może wisieć na jednym zestawie M5×8–14 (R6)."""
    n = sum(B.zlaczne_modelu().values())
    assert n > 250
    assert sum(1 for w in wiersze if w["kategoria"] == "złączne") >= 20


def test_czesci_niestandardowe_pokryte(wiersze):
    assert B.braki_pokrycia(wiersze) == []


def test_brak_ceny_to_blad():
    with pytest.raises(KeyError):
        B.pozycje_zlacznych({"śruba M7×13 ISO 4762 (nie istnieje)": 3})


def test_paczka_tylko_gdy_taniej():
    for w in B.pozycje_zlacznych():
        if w["opakowanie_szt"] == "100":
            kup = int(w["uwagi"].split("kupić ")[1].split(" ")[0])
            k = B.klucz_normalii(w["pozycja"].split(" – ")[0])
            szt = float(next(c for c in B._csv("katalog_zlacznych.csv") if c["klucz"] == k)["cena_szt_usd"])
            assert float(w["cena_opak_usd"]) <= kup * szt + 1e-9


def test_zapas():
    assert B.kup_sztuk(1) == 3 and B.kup_sztuk(100) == 110 and B.kup_sztuk(15) == 17
    assert all(B.kup_sztuk(n) * 10 >= n * 11 for n in range(1, 300))


def test_s5_paczka_5_kup_jedna(wiersze):
    s5 = next(w for w in wiersze if w["id"] == "S5")
    assert s5["opakowanie_szt"] == "5" and s5["opakowan"] == "1"


def test_szacunki_oznaczone(wiersze):
    for w in wiersze:
        assert w["status_ceny"] in ("sprawdzona", "szacunek", "niejednoznaczna"), w["id"]
        if w["status_ceny"] == "sprawdzona":
            assert w["link"].startswith("http") and w["sprawdzono"], w["id"]


def test_cena_stanowiska_rozdziela_sprawdzone_od_szacunkow(wiersze):
    import re
    txt = "\n".join(B.stanowisko(wiersze))
    m = re.search(r"\*\*razem\*\* \| \*\*([\d.]+)\*\* \| \*\*([\d.]+)–([\d.]+)\*\*", txt)
    kat = B.KAT_MASZYNA + ("odciąg (kupno)", "narzędzia", "bezpieczeństwo", "pomocnicze")
    spr = sum(w["koszt"] for w in wiersze if w["kategoria"] in kat and w["status_ceny"] == "sprawdzona")
    sza = sum(w["koszt"] for w in wiersze if w["kategoria"] in kat and w["status_ceny"] != "sprawdzona")
    assert float(m.group(1)) == pytest.approx(spr, abs=0.01)
    assert float(m.group(2)) == pytest.approx(sza + B.WYSYLKA[0], abs=0.01)
    assert float(m.group(3)) == pytest.approx(sza + B.WYSYLKA[1], abs=0.01)
    assert "NIE WYCENIONE" in txt                                   # pomiar pyłu respirabilnego nie jest zerem
    for i in B.ELEKTRYKA_BEZP + ("X1", "W4", "B1"):                 # blokady, odciąg, osłona, półmaska w cenie
        assert any(w["id"] == i for w in wiersze), i
