import csv

import pytest

from truck_monitor import __main__ as cli
from truck_monitor import magazyn, raport
from truck_monitor.model import APU_BATERIE, Oferta

T1 = "2026-12-16T11:23Z"
T2 = "2026-12-16T23:23Z"


def o(id_, cena=50000, zrodlo="premier", **kw):
    dane = dict(tytul=f"2022 Cascadia {id_}", rok=2022, przebieg=600000, przelozenie=2.28,
                apu=APU_BATERIE, link=f"https://x/{id_}", dealer="Premier", lokalizacja="Knoxville, TN")
    dane.update(kw)
    return Oferta(zrodlo=zrodlo, id=id_, cena=cena, **dane)


def test_raport_sekcje_i_obnizka():
    stan, _ = magazyn.aktualizuj({}, [o("A", 59900), o("B", 45000)], {"premier"}, T1)
    stan, zdarzenia = magazyn.aktualizuj(stan, [o("A", 55900), o("B", 45000), o("C", 52000)], {"premier"}, T2)
    tekst = raport.zbuduj(stan, zdarzenia, {"fyda": "HTTPError: 503"}, T2)
    for naglowek in ("Status źródeł", "Nowe oferty", "Obniżki cen", "Potwierdzone", "Wymagają weryfikacji"):
        assert naglowek in tekst
    assert "$59,900 → $55,900" in tekst
    assert "2022 Cascadia C" in tekst.split("Nowe oferty")[1].split("Obniżki cen")[0]
    assert "fyda" in tekst and "503" in tekst


def test_raport_bez_zdarzen_i_bledow():
    stan, _ = magazyn.aktualizuj({}, [o("A")], {"premier"}, T1)
    tekst = raport.zbuduj(stan, [], {}, T2)
    assert "brak" in tekst.lower()
    assert "2022 Cascadia A" in tekst  # w Top 15


def test_raport_podwyzka_nie_jest_obnizka():
    stan, _ = magazyn.aktualizuj({}, [o("A", 50000)], {"premier"}, T1)
    stan, zdarzenia = magazyn.aktualizuj(stan, [o("A", 52000)], {"premier"}, T2)
    tekst = raport.zbuduj(stan, zdarzenia, {}, T2)
    sekcja = tekst.split("Obniżki cen")[1].split("Potwierdzone")[0]
    assert "$52,000" not in sekcja


@pytest.fixture
def zrodla(monkeypatch):
    def dobre(klient, filtr):
        return [o("A", 55000), o("DROGA", 90000), o("ZLE_PRZELOZENIE", 40000, przelozenie=3.36)]

    def zepsute(klient, filtr):
        raise RuntimeError("strona nie odpowiada")

    monkeypatch.setattr(cli, "ZRODLA", {"premier": dobre, "fyda": zepsute})
    monkeypatch.setenv("PAUZA_MIN", "0")
    monkeypatch.setenv("PAUZA_MAX", "0")


def test_cli_jedno_zrodlo_pada(zrodla, tmp_path):
    kod = cli.main(["--dane", str(tmp_path), "--zrodla", "premier,fyda"])
    assert kod == 0
    stan = magazyn.wczytaj(tmp_path)
    assert list(stan) == ["premier:A"]  # filtr ceny i przełożenia zadziałał
    tekst = (tmp_path / "RAPORT.md").read_text(encoding="utf-8")
    assert "strona nie odpowiada" in tekst
    with (tmp_path / "oferty.csv").open(encoding="utf-8-sig") as f:
        assert [w["klucz"] for w in csv.DictReader(f, delimiter=";")] == ["premier:A"]


def test_cli_wymagaj_zrodla_z_bledem(zrodla, tmp_path):
    assert cli.main(["--dane", str(tmp_path), "--zrodla", "premier,fyda", "--wymagaj", "fyda"]) == 2
    assert (tmp_path / "RAPORT.md").exists()  # i tak zapisuje to, co się udało


def test_cli_wymagaj_dzialajacego(zrodla, tmp_path):
    assert cli.main(["--dane", str(tmp_path), "--zrodla", "premier,fyda", "--wymagaj", "premier"]) == 0


def test_cli_nieznane_zrodlo(zrodla, tmp_path):
    with pytest.raises(SystemExit):
        cli.main(["--dane", str(tmp_path), "--zrodla", "premier,ebay"])


def test_cli_padniete_zrodlo_nie_kasuje_ofert(monkeypatch, tmp_path):
    monkeypatch.setenv("PAUZA_MIN", "0")
    monkeypatch.setenv("PAUZA_MAX", "0")
    monkeypatch.setattr(cli, "ZRODLA", {"fyda": lambda k, f: [o("F1", zrodlo="fyda")]})
    cli.main(["--dane", str(tmp_path), "--zrodla", "fyda"])

    def pada(k, f):
        raise RuntimeError("timeout")

    monkeypatch.setattr(cli, "ZRODLA", {"fyda": pada})
    cli.main(["--dane", str(tmp_path), "--zrodla", "fyda"])
    assert magazyn.wczytaj(tmp_path)["fyda:F1"]["aktywna"] is True
