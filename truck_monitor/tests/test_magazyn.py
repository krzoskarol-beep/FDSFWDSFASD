import csv

from truck_monitor.magazyn import aktualizuj, wczytaj, zapisz
from truck_monitor.model import Oferta

T1, T2 = "2026-12-16T11:23Z", "2026-12-16T23:23Z"


def o(id_, cena=50000, zrodlo="premier"):
    return Oferta(zrodlo=zrodlo, id=id_, tytul="2022 Cascadia", rok=2022, cena=cena, przebieg=600000,
                  przelozenie=2.28, apu="baterie", link=f"https://x/{id_}")


def typy(zdarzenia):
    return sorted((z["typ"], z["klucz"]) for z in zdarzenia)


def test_nowe_oferty():
    stan, zd = aktualizuj({}, [o("A"), o("B")], {"premier"}, T1)
    assert typy(zd) == [("nowa", "premier:A"), ("nowa", "premier:B")]
    assert stan["premier:A"]["aktywna"] and stan["premier:A"]["pierwszy_raz"] == T1
    assert stan["premier:A"]["ocena"] > 0


def test_zmiana_ceny():
    stan, _ = aktualizuj({}, [o("A", 59900)], {"premier"}, T1)
    stan, zd = aktualizuj(stan, [o("A", 55900)], {"premier"}, T2)
    assert zd == [{"czas": T2, "typ": "zmiana_ceny", "klucz": "premier:A", "stara": 59900, "nowa": 55900,
                   "tytul": "2022 Cascadia", "link": "https://x/A"}]
    assert stan["premier:A"]["cena"] == 55900 and stan["premier:A"]["ostatni_raz"] == T2


def test_bez_zmian_brak_zdarzen():
    stan, _ = aktualizuj({}, [o("A")], {"premier"}, T1)
    assert aktualizuj(stan, [o("A")], {"premier"}, T2)[1] == []


def test_zniknela_tylko_gdy_zrodlo_dzialalo():
    stan, _ = aktualizuj({}, [o("A"), o("S", zrodlo="syverson")], {"premier", "syverson"}, T1)
    stan, zd = aktualizuj(stan, [], {"premier"}, T2)  # syverson nie odpowiedział
    assert typy(zd) == [("zniknela", "premier:A")]
    assert not stan["premier:A"]["aktywna"]
    assert stan["syverson:S"]["aktywna"]


def test_wrocila():
    stan, _ = aktualizuj({}, [o("A")], {"premier"}, T1)
    stan, _ = aktualizuj(stan, [], {"premier"}, T2)
    stan, zd = aktualizuj(stan, [o("A")], {"premier"}, "2026-12-17T11:23Z")
    assert typy(zd) == [("wrocila", "premier:A")] and stan["premier:A"]["aktywna"]


def test_duplikat_w_jednym_skanie():
    stan, zd = aktualizuj({}, [o("A"), o("A")], {"premier"}, T1)
    assert len(stan) == 1 and len(zd) == 1


def test_zapisz_i_wczytaj(tmp_path):
    stan, zd = aktualizuj({}, [o("A"), o("B")], {"premier"}, T1)
    stan, zd2 = aktualizuj(stan, [o("A", 45000)], {"premier"}, T2)
    zapisz(tmp_path, stan, zd)
    zapisz(tmp_path, stan, zd2)
    assert wczytaj(tmp_path) == stan
    surowe = (tmp_path / "oferty.csv").read_bytes()
    assert surowe.startswith(b"\xef\xbb\xbf")
    wiersze = list(csv.DictReader((tmp_path / "oferty.csv").open(encoding="utf-8-sig"), delimiter=";"))
    assert [w["klucz"] for w in wiersze] == ["premier:A"]  # tylko aktywne
    assert wiersze[0]["cena"] == "45000"
    historia = list(csv.DictReader((tmp_path / "historia_cen.csv").open(encoding="utf-8-sig"), delimiter=";"))
    assert [h["typ"] for h in historia] == ["nowa", "nowa", "zmiana_ceny", "zniknela"]


def test_wczytaj_pusty_katalog(tmp_path):
    assert wczytaj(tmp_path / "brak") == {}
