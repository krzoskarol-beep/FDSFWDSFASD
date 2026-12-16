import pytest

from truck_monitor.config import filtr_z_env
from truck_monitor.model import (
    Filtr,
    Oferta,
    liczba,
    ocena,
    pasuje,
    rodzaj_apu,
    wyciagnij_przelozenie,
)


def oferta(**kw):
    baza = dict(zrodlo="test", id="1", tytul="2022 Cascadia", rok=2022, cena=54000, przebieg=600000,
                przelozenie=2.28, apu="baterie")
    baza.update(kw)
    return Oferta(**baza)


@pytest.mark.parametrize("tekst,oczekiwane", [
    ("Detroit DT12 Transmission, 2.16 Rear Axle Ratio, 12,000# Front Axle", 2.16),
    ("- Rear Axle Ratio: 2.15", 2.15),
    ("DT12 12 Speed Automatic Transmission\n2.85 Rear End Ratio", 2.85),
    ("Ratio2.28", 2.28),
    ("Ratio 2.41", 2.41),
    ("DD15 455HP, 2.28 Ratio, 13,300# Front Axle", 2.28),
    ("12,000# Front Axle, 40K Rear Axle", None),
    ("", None),
])
def test_wyciagnij_przelozenie(tekst, oczekiwane):
    assert wyciagnij_przelozenie(tekst) == oczekiwane


@pytest.mark.parametrize("tekst,oczekiwane", [
    ("Raised Roof Sleeper, Electric APU, 475,405 Miles", "baterie"),
    ("APU: Battery", "baterie"),
    ("ParkSmart Electric APU", "baterie"),
    ("Park Smart Battery APU", "baterie"),
    ("Thermo King TriPac APU", "spalinowe"),
    ("Carrier APU, Detroit Assurance", "spalinowe"),
    ("APU: Diesel", "spalinowe"),
    ("DPF FILTERS JUST REPLACED. WORKING APU", "tak"),
    ("Factory Installed Fridge", "brak/nieznane"),
])
def test_rodzaj_apu(tekst, oczekiwane):
    assert rodzaj_apu(tekst) == oczekiwane


def test_liczba():
    assert liczba("$53,999") == 53999
    assert liczba("658,969 mi") == 658969
    assert liczba("Call for price") is None
    assert liczba("$119,900.00") == 119900


def test_klucz():
    assert oferta(zrodlo="premier", id="VIN1").klucz == "premier:VIN1"


def test_pasuje_cena_i_przelozenie():
    f = Filtr(max_cena=60000, max_przelozenie=2.41, nieznane_przelozenie_ok=True)
    assert pasuje(oferta(cena=60000), f)
    assert not pasuje(oferta(cena=60001), f)
    assert pasuje(oferta(cena=None), f)
    assert not pasuje(oferta(przelozenie=2.85), f)
    assert pasuje(oferta(przelozenie=None), f)
    assert not pasuje(oferta(przelozenie=None), Filtr(60000, 2.41, False))


def test_ocena_preferuje_lepsza_oferte():
    dobra = oferta(apu="baterie", przelozenie=2.28, rok=2022, cena=54000, przebieg=600000)
    slaba = oferta(apu="spalinowe", przelozenie=2.64, rok=2019, cena=59000, przebieg=750000)
    nic = oferta(apu="brak/nieznane", przelozenie=None, rok=None, cena=None, przebieg=None)
    assert ocena(dobra) > ocena(slaba) > ocena(nic) >= 0
    assert ocena(dobra) <= 100


def test_filtr_z_env(monkeypatch):
    monkeypatch.setenv("MAX_CENA", "55000")
    monkeypatch.setenv("MAX_PRZELOZENIE", "2.28")
    monkeypatch.setenv("NIEZNANE_PRZELOZENIE_OK", "0")
    assert filtr_z_env() == Filtr(55000, 2.28, False)
    monkeypatch.delenv("MAX_CENA")
    assert filtr_z_env().max_cena == 70000
