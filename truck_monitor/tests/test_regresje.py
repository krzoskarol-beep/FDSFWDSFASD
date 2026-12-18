"""Testy regresji: filtry obowiązkowe, APU, linki Syverson, statusy skanu, VIN, raport, CI, limit ceny, Fyda."""

import json
import re
from pathlib import Path

import pytest

from truck_monitor import __main__ as cli
from truck_monitor import config, magazyn, raport
from truck_monitor.magazyn import DO_WERYFIKACJI, POTWIERDZONA
from truck_monitor.model import (
    APU_BATERIE, APU_BRAK, APU_NIE, APU_SPALINOWE, APU_TAK, DOMYSLNA_MAX_CENA, SKAN_CZESCIOWY, SKAN_NIEUDANY,
    SKAN_PELNY, SKAN_WYLACZONY, Filtr, Oferta, Skan, klasyfikuj, rodzaj_apu, wariant_modelu,
)
from truck_monitor.zrodla import DOMYSLNE, WYLACZONE, ZRODLA, premier, syverson, wspolne

KORZEN = Path(__file__).resolve().parents[2]
FIX = Path(__file__).parent / "fixtures"
T1, T2, T3 = "2026-12-18T05:23Z", "2026-12-18T13:23Z", "2026-12-18T21:23Z"
VIN_A = "1FUJHHDR2NLMJ4500"  # prawdziwy VIN z kopii strony Premier (poprawna cyfra kontrolna)
VIN_B = "3AKJHHDR0NSNA6947"


def pelna(**kw) -> Oferta:
    """Oferta z kompletem wymaganych danych, spełniająca domyślny filtr."""
    dane = dict(zrodlo="premier", id="1", tytul="2022 Freightliner Cascadia 126", rok=2022, cena=60000,
                przebieg=500000, silnik="Detroit DD15", km=455, skrzynia="DT12", przelozenie=2.28,
                apu=APU_BATERIE, link="https://x/1")
    dane.update(kw)
    return Oferta(**dane)


# --- 1. Filtry obowiązkowe: rocznik, model, DD15, DT12, moc ----------------------------------

@pytest.mark.parametrize("zmiana,powod", [
    (dict(rok=2019), "rocznik"),
    (dict(tytul="2022 Freightliner Cascadia 116"), "Cascadia 116"),
    (dict(tytul="2022 Freightliner CA116"), "Cascadia 116"),
    (dict(silnik="Detroit DD13"), "silnik"),
    (dict(silnik="Cummins X15"), "silnik"),
    (dict(skrzynia="Eaton Fuller 10 Speed Manual"), "skrzynia"),
    (dict(skrzynia="Allison"), "skrzynia"),
    (dict(km=370), "moc"),
])
def test_znana_zla_wartosc_odrzuca(zmiana, powod):
    w = klasyfikuj(pelna(**zmiana), Filtr())
    assert w.odrzucona and any(powod in p for p in w.powody)


@pytest.mark.parametrize("zmiana,brak", [
    (dict(rok=None), "rocznik"),
    (dict(tytul="2022 Freightliner Cascadia"), "model"),
    (dict(silnik=""), "silnik"),
    (dict(skrzynia="AMT"), "skrzynia"),  # zautomatyzowana, ale nie wiadomo, czy DT12
    (dict(km=None), "moc"),
    (dict(cena=None), "cena"),
    (dict(przelozenie=None), "przełożenie"),
])
def test_brakujace_dane_do_osobnej_kategorii(zmiana, brak):
    w = klasyfikuj(pelna(**zmiana), Filtr())
    assert not w.odrzucona and w.braki == [brak]


def test_komplet_danych_bez_brakow():
    w = klasyfikuj(pelna(), Filtr())
    assert not w.odrzucona and w.braki == [] and w.powody == []


def test_dd15_i_dt12_z_opisu_gdy_brak_pol():
    o = pelna(silnik="", skrzynia="", opis="Detroit DD15 engine with 455 HP paired with a Detroit DT12 transmission")
    assert klasyfikuj(o, Filtr()).braki == []


def test_max_rok_i_max_km():
    f = Filtr(max_rok=2022, max_km=455)
    assert klasyfikuj(pelna(rok=2023), f).odrzucona
    assert klasyfikuj(pelna(km=505), f).odrzucona
    assert not klasyfikuj(pelna(), f).odrzucona


def test_puste_wymagania_wylaczaja_warunek():
    f = Filtr(model="", silnik="", skrzynia="")
    o = pelna(tytul="2022 Cascadia 116", silnik="DD13", skrzynia="Manual")
    assert not klasyfikuj(o, f).odrzucona


@pytest.mark.parametrize("tekst,wariant", [
    ("2022 Freightliner CA126 - Sleeper", "126"),
    ("2026 Freightliner CASCADIA 126", "126"),
    ("2022 FREIGHTLINER Cascadia PT126SLP Heavy Duty", "126"),
    ("2021 Cascadia PE116DC", "116"),
    ("2022 Freightliner Cascadia", ""),
    ("Cascadia 126 ... CA116", ""),  # sprzeczne dane = do weryfikacji
])
def test_wariant_modelu(tekst, wariant):
    assert wariant_modelu(tekst) == wariant


def test_prawdziwa_strona_premier_potwierdzona():
    o = premier.parsuj_szczegoly((FIX / "premier_SMJ4500.md").read_text(encoding="utf-8"), "https://x.md")
    assert klasyfikuj(o, Filtr()).braki == [] and not klasyfikuj(o, Filtr()).odrzucona


def test_filtr_z_env_nowe_zmienne(monkeypatch):
    for nazwa, wartosc in {"MIN_ROK": "2020", "MAX_ROK": "2023", "MODEL": "", "SILNIK": "DD15",
                           "SKRZYNIA": "", "MIN_KM": "425", "MAX_KM": "0"}.items():
        monkeypatch.setenv(nazwa, wartosc)
    f = config.filtr_z_env()
    assert (f.min_rok, f.max_rok, f.model, f.silnik, f.skrzynia, f.min_km, f.max_km) == \
        (2020, 2023, "", "DD15", "", 425, None)


def test_filtr_z_env_domyslne(monkeypatch):
    for nazwa in ("MAX_CENA", "MIN_ROK", "MAX_ROK", "MODEL", "SILNIK", "SKRZYNIA", "MIN_KM", "MAX_KM"):
        monkeypatch.delenv(nazwa, raising=False)
    assert config.filtr_z_env() == Filtr()


# --- 2. APU ----------------------------------------------------------------------------------

@pytest.mark.parametrize("tekst,oczekiwane", [
    ("Thermo King TriPac EV", APU_BATERIE),
    ("TriPac EV all-electric APU", APU_BATERIE),
    ("Tri-Pac EV", APU_BATERIE),
    ("Bergstrom NITE system", APU_BATERIE),
    ("Bergstrom no-idle A/C", APU_BATERIE),
    ("Electric APU, 2 bunks", APU_BATERIE),
    ("EPU, Raised Roof", APU_BATERIE),
    ("eAPU installed", APU_BATERIE),
    ("Thermo King TriPac APU", APU_SPALINOWE),  # zwykły TriPac jest spalinowy
    ("Green APU", APU_SPALINOWE),
    ("No APU", APU_NIE),
    ("NO APU. Fridge, inverter", APU_NIE),
    ("Without APU", APU_NIE),
    ("APU: None", APU_NIE),
    ("APU: N/A", APU_NIE),
    ("Working APU", APU_TAK),
    ("Fridge, inverter", APU_BRAK),
])
def test_rodzaj_apu_regresje(tekst, oczekiwane):
    assert rodzaj_apu(tekst) == oczekiwane


# --- 3. Syverson: linki względne → pełne adresy ------------------------------------------------

def _syverson_wzglednie() -> str:
    html = (FIX / "syverson_lista.html").read_text(encoding="utf-8")
    html = html.replace("https://www.syversontruck.com/inventory/SpecSheet_res", "/inventory/SpecSheet_res")
    return html.replace("https://www.syversontruck.com/freightliner/used-trucks-for-sale.aspx?&Page=2",
                        "used-trucks-for-sale.aspx?&Page=2")


def test_syverson_linki_wzgledne_na_pelne():
    oferty = syverson.parsuj_liste(_syverson_wzglednie(), syverson.URL)
    assert oferty and all(o.link.startswith("https://www.syversontruck.com/inventory/SpecSheet_res?ID=")
                          for o in oferty)


def test_syverson_nastepna_strona_wzgledna():
    assert syverson._nastepna_strona(_syverson_wzglednie(), syverson.URL) == \
        "https://www.syversontruck.com/freightliner/used-trucks-for-sale.aspx?&Page=2&Sort="


# --- 4. Status skanu: pełny / częściowy / nieudany ---------------------------------------------

class KlientStron:
    def __init__(self, strony: dict, domyslna=None):
        self.strony, self.domyslna, self.pobrane = strony, domyslna, []

    def tekst(self, url):
        self.pobrane.append(url)
        if url in self.strony:
            tresc = self.strony[url]
            if isinstance(tresc, Exception):
                raise tresc
            return tresc
        if self.domyslna is not None:
            return self.domyslna
        raise RuntimeError(f"404 {url}")


def test_syverson_pada_druga_strona_skan_czesciowy():
    strona1 = (FIX / "syverson_lista.html").read_text(encoding="utf-8")
    klient = KlientStron({syverson.URL: strona1})
    skan = syverson.pobierz(klient, Filtr())
    assert skan.oferty and skan.problemy and "strona listy 2" in skan.problemy[0]


def test_syverson_pierwsza_strona_pada_wyjatek():
    with pytest.raises(RuntimeError):
        syverson.pobierz(KlientStron({}), Filtr())


def test_premier_pada_druga_strona_listy_skan_czesciowy():
    lista = (FIX / "premier_lista.md").read_text(encoding="utf-8")
    klient = KlientStron({premier.url_listy(Filtr()): lista},
                         domyslna=(FIX / "premier_SMJ4500.md").read_text(encoding="utf-8"))
    klient.strony[premier.parsuj_liste(lista)[1]] = RuntimeError("503")
    skan = premier.pobierz(klient, Filtr())
    assert len(skan.oferty) == 24 and any("strona listy 2" in p for p in skan.problemy)


def test_magazyn_czesciowy_skan_nie_dezaktywuje():
    stan, _ = magazyn.aktualizuj({}, [pelna(id="A"), pelna(id="B")], {"premier"}, T1)
    stan, zd = magazyn.aktualizuj(stan, [pelna(id="A")], set(), T2)  # premier: skan częściowy
    assert zd == [] and stan["premier:B"]["aktywna"]
    assert stan["premier:B"]["kategoria"] == DO_WERYFIKACJI
    stan, zd = magazyn.aktualizuj(stan, [pelna(id="A")], {"premier"}, T3)  # pełny skan
    assert [(z["typ"], z["klucz"]) for z in zd] == [("zniknela", "premier:B")]


def _cli_env(monkeypatch):
    monkeypatch.setenv("PAUZA_MIN", "0")
    monkeypatch.setenv("PAUZA_MAX", "0")


def test_cli_czesciowy_skan_status_ostrzezenie_i_brak_dezaktywacji(monkeypatch, tmp_path, capsys):
    _cli_env(monkeypatch)
    monkeypatch.setattr(cli, "ZRODLA", {"premier": lambda k, f: Skan([pelna(id="A"), pelna(id="B")])})
    assert cli.main(["--dane", str(tmp_path), "--zrodla", "premier"]) == 0

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(cli, "ZRODLA", {"premier": lambda k, f: Skan([pelna(id="A")], ["strona listy 2: 503"])})
    assert cli.main(["--dane", str(tmp_path), "--zrodla", "premier", "--wymagaj", "premier"]) == 0
    assert "::warning title=Ciężarówki: premier — skan częściowy::strona listy 2: 503" in capsys.readouterr().out

    stan = magazyn.wczytaj(tmp_path)
    assert stan["premier:B"]["aktywna"] is True
    zrodla = magazyn.wczytaj_zrodla(tmp_path)
    assert zrodla["premier"]["status"] == SKAN_CZESCIOWY
    assert "ostatni_pelny" in zrodla["premier"]  # zachowany z pierwszego, pełnego skanu
    tekst = (tmp_path / "RAPORT.md").read_text(encoding="utf-8")
    assert "Niepełny skan: premier" in tekst and "częściowy" in tekst


def test_cli_wymagane_zrodlo_nieudane_kod_2_ale_zapisuje(monkeypatch, tmp_path):
    _cli_env(monkeypatch)

    def pada(k, f):
        raise RuntimeError("timeout")

    monkeypatch.setattr(cli, "ZRODLA", {"premier": pada})
    assert cli.main(["--dane", str(tmp_path), "--zrodla", "premier", "--wymagaj", "premier"]) == 2
    assert magazyn.wczytaj_zrodla(tmp_path)["premier"]["status"] == SKAN_NIEUDANY
    assert (tmp_path / "RAPORT.md").exists()


def test_cli_zero_ofert_to_skan_nieudany(monkeypatch, tmp_path):
    _cli_env(monkeypatch)
    monkeypatch.setattr(cli, "ZRODLA", {"premier": lambda k, f: Skan([])})
    cli.main(["--dane", str(tmp_path), "--zrodla", "premier"])
    assert magazyn.wczytaj_zrodla(tmp_path)["premier"]["status"] == SKAN_NIEUDANY


# --- 5. Deduplikacja po VIN między źródłami ----------------------------------------------------

def test_ten_sam_vin_w_dwoch_zrodlach_jeden_wpis():
    a = pelna(zrodlo="premier", id=VIN_A, vin=VIN_A, cena=65000, link="https://premier/a")
    b = pelna(zrodlo="syverson", id="R1", vin=VIN_A, cena=64000, link="https://syverson/r1")
    c = pelna(zrodlo="syverson", id="R2", vin=VIN_B)
    stan, zd = magazyn.aktualizuj({}, [a, b, c], {"premier", "syverson"}, T1)
    assert sorted(stan) == [f"premier:{VIN_A}", "syverson:R2"]
    wpis = stan[f"premier:{VIN_A}"]
    assert wpis["zrodla"] == ["premier", "syverson"]
    assert wpis["inne_oferty"][0]["link"] == "https://syverson/r1"
    assert [z["typ"] for z in zd] == ["nowa", "nowa"]


def test_vin_z_innego_zrodla_w_kolejnym_skanie_to_ta_sama_oferta():
    a = pelna(zrodlo="premier", id=VIN_A, vin=VIN_A)
    stan, _ = magazyn.aktualizuj({}, [a], {"premier"}, T1)
    b = pelna(zrodlo="syverson", id="R1", vin=VIN_A)
    stan, zd = magazyn.aktualizuj(stan, [b], {"syverson"}, T2)  # premier: częściowy, syverson: pełny
    assert zd == [] and list(stan) == [f"premier:{VIN_A}"]
    assert stan[f"premier:{VIN_A}"]["aktywna"] and stan[f"premier:{VIN_A}"]["ostatni_raz"] == T2


def test_wpis_z_dwoch_zrodel_znika_dopiero_po_pelnych_skanach_obu():
    a = pelna(zrodlo="premier", id=VIN_A, vin=VIN_A)
    b = pelna(zrodlo="syverson", id="R1", vin=VIN_A)
    stan, _ = magazyn.aktualizuj({}, [a, b], {"premier", "syverson"}, T1)
    stan, zd = magazyn.aktualizuj(stan, [], {"premier"}, T2)
    assert zd == []
    stan, zd = magazyn.aktualizuj(stan, [], {"premier", "syverson"}, T3)
    assert [z["typ"] for z in zd] == ["zniknela"]


def test_wczesniejsze_osobne_wpisy_scalane_bez_falszywego_znikniecia():
    stan, _ = magazyn.aktualizuj({}, [pelna(zrodlo="syverson", id="R1")], {"syverson"}, T1)  # bez VIN
    a = pelna(zrodlo="premier", id=VIN_A, vin=VIN_A)
    b = pelna(zrodlo="syverson", id="R1", vin=VIN_A)  # dealer dopisał VIN
    stan, zd = magazyn.aktualizuj(stan, [a, b], {"premier", "syverson"}, T2)
    aktywne = [k for k, w in stan.items() if w["aktywna"]]
    assert len(aktywne) == 1
    assert "zniknela" not in [z["typ"] for z in zd]


def test_bez_vin_bez_deduplikacji():
    stan, _ = magazyn.aktualizuj({}, [pelna(zrodlo="premier", id="X"), pelna(zrodlo="syverson", id="X")],
                                 {"premier", "syverson"}, T1)
    assert len(stan) == 2


def test_vin_z_cyfra_kontrolna():
    assert wspolne.poprawny_vin(VIN_A) and wspolne.poprawny_vin(VIN_B)
    assert not wspolne.poprawny_vin("1FUJHHDR2NLMJ4501")  # zła cyfra kontrolna
    assert wspolne.vin(f"Stock #: X VIN: {VIN_A} Odometer") == VIN_A
    assert wspolne.vin("ABCDEFGHJKLMNPRST") == ""


def test_premier_wypelnia_vin():
    o = premier.parsuj_szczegoly((FIX / "premier_SMJ4500.md").read_text(encoding="utf-8"), "https://x.md")
    assert o.vin == VIN_A


# --- 6. Raport: potwierdzone vs do weryfikacji, status źródeł, data potwierdzenia -------------

def test_raport_rozdziela_potwierdzone_i_do_weryfikacji():
    ok = pelna(id="OK", tytul="2022 Cascadia 126 OK")
    bez_ceny = pelna(id="BC", tytul="2022 Cascadia 126 BEZ_CENY", cena=None, braki=["cena"])
    stan, zd = magazyn.aktualizuj({}, [ok, bez_ceny], {"premier"}, T1)
    assert stan["premier:OK"]["kategoria"] == POTWIERDZONA
    assert stan["premier:BC"]["kategoria"] == DO_WERYFIKACJI
    zrodla = magazyn.aktualizuj_zrodla({}, {
        "premier": {"status": SKAN_PELNY, "oferty": 2, "pasujace": 2, "problemy": []},
        "fyda": {"status": SKAN_WYLACZONY, "problemy": [WYLACZONE["fyda"]]},
    }, T1)
    tekst = raport.zbuduj(stan, zd, zrodla, T1)
    potwierdzone = tekst.split("## Potwierdzone")[1].split("## Wymagają weryfikacji")[0]
    weryfikacja = tekst.split("## Wymagają weryfikacji")[1]
    assert "OK" in potwierdzone and "BEZ_CENY" not in potwierdzone
    assert "BEZ_CENY" in weryfikacja and "brak: cena" in weryfikacja
    assert f"potwierdzono {T1}" in potwierdzone
    status = tekst.split("## Status źródeł")[1].split("## Nowe oferty")[0]
    assert f"| premier | {SKAN_PELNY} | 2 / 2 | {T1} |" in status
    assert f"| fyda | {SKAN_WYLACZONY} |" in status and "niedostępna" in status


def test_raport_pokazuje_ostatni_pelny_skan_po_awarii():
    z = magazyn.aktualizuj_zrodla({}, {"premier": {"status": SKAN_PELNY, "oferty": 5, "pasujace": 3}}, T1)
    z = magazyn.aktualizuj_zrodla(z, {"premier": {"status": SKAN_NIEUDANY, "problemy": ["HTTPError: 503"]}}, T2)
    assert z["premier"]["ostatni_pelny"] == T1 and z["premier"]["ostatnia_proba"] == T2
    tekst = raport.zbuduj({}, [], z, T2)
    assert f"| premier | {SKAN_NIEUDANY} | 0 / 0 | {T1} | HTTPError: 503 |" in tekst


def test_csv_ma_kategorie_i_vin(tmp_path):
    import csv
    stan, zd = magazyn.aktualizuj({}, [pelna(id="A", vin=VIN_A), pelna(id="B", cena=None, braki=["cena"])],
                                  {"premier"}, T1)
    magazyn.zapisz(tmp_path, stan, zd, {})
    with (tmp_path / "oferty.csv").open(encoding="utf-8-sig") as f:
        wiersze = list(csv.DictReader(f, delimiter=";"))
    assert [(w["klucz"], w["kategoria"]) for w in wiersze] == [("premier:A", POTWIERDZONA),
                                                               ("premier:B", DO_WERYFIKACJI)]
    assert wiersze[0]["vin"] == VIN_A and wiersze[1]["do_sprawdzenia"] == "brak: cena"
    assert json.loads((tmp_path / "zrodla.json").read_text(encoding="utf-8")) == {}


# --- 7. Harmonogram GitHub Actions -------------------------------------------------------------

WORKFLOW = (KORZEN / ".github/workflows/ciezarowki.yml").read_text(encoding="utf-8")


def _krok(nazwa: str) -> str:
    m = re.search(rf"- name: {re.escape(nazwa)}\n(.*?)(?=\n      - |\Z)", WORKFLOW, re.S)
    assert m, nazwa
    return m.group(1)


def test_workflow_trzy_skany_dziennie():
    crony = re.findall(r"cron:\s*'([^']+)'", WORKFLOW)
    godziny = [g for c in crony for g in c.split()[1].split(",")]
    assert len(godziny) == 3


def test_workflow_archiwizuje_i_zapisuje_mimo_bledu_skanu():
    skan = _krok("Skan dealerów")
    assert "id: skan" in skan and "continue-on-error: true" in skan
    assert "if: always()" in _krok("Archiwum wyników")
    assert "if: always() && github.event_name != 'pull_request'" in _krok("Zapisz oferty w repozytorium")
    assert "steps.skan.outcome == 'failure'" in _krok("Zgłoś błąd skanu")


def test_workflow_przekazuje_nowe_filtry():
    for zmienna in ("MAX_CENA", "MIN_ROK", "MODEL", "SILNIK", "SKRZYNIA", "MIN_KM"):
        assert f"{zmienna}: ${{{{ vars.{zmienna}" in WORKFLOW


# --- 8. Jeden limit ceny w kodzie, CI i dokumentacji; Fyda wyłączona i opisana ----------------

def test_limit_ceny_spojny():
    assert Filtr().max_cena == DOMYSLNA_MAX_CENA == 70000
    assert re.search(r"vars\.MAX_CENA \|\| '(\d+)'", WORKFLOW).group(1) == str(DOMYSLNA_MAX_CENA)
    readme = (KORZEN / "truck_monitor/README.md").read_text(encoding="utf-8")
    assert f"| `MAX_CENA` | {DOMYSLNA_MAX_CENA} |" in readme
    assert "$70 000" in readme and "$60" not in readme
    spec = (KORZEN / "docs/superpowers/specs/2026-12-16-ciezarowki-monitor-design.md").read_text(encoding="utf-8")
    assert "70 000" in spec and "60 000" not in spec and "$60k" not in spec


def test_fyda_wylaczona_i_udokumentowana():
    assert "fyda" in ZRODLA and "fyda" in WYLACZONE and "fyda" not in DOMYSLNE
    assert DOMYSLNE == ["premier", "syverson"]
    readme = (KORZEN / "truck_monitor/README.md").read_text(encoding="utf-8")
    assert "Fyda" in readme and "niedostępn" in readme
    assert "--wymagaj fyda" not in WORKFLOW and "fyda" not in re.search(r"run: python -m truck_monitor.*", WORKFLOW).group()


def test_cli_domyslnie_bez_fydy(monkeypatch, tmp_path):
    _cli_env(monkeypatch)
    wywolane = []

    def zrodlo(nazwa):
        def pobierz(k, f):
            wywolane.append(nazwa)
            return Skan([pelna(zrodlo=nazwa, id="1")])
        return pobierz

    monkeypatch.setattr(cli, "ZRODLA", {n: zrodlo(n) for n in ("premier", "syverson", "fyda")})
    cli.main(["--dane", str(tmp_path)])
    assert wywolane == ["premier", "syverson"]
    assert magazyn.wczytaj_zrodla(tmp_path)["fyda"]["status"] == SKAN_WYLACZONY
