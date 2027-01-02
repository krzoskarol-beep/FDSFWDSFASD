from pathlib import Path

from truck_monitor.model import Filtr
from truck_monitor.zrodla import ZRODLA, fyda, premier, syverson

FIX = Path(__file__).parent / "fixtures"


def czytaj(nazwa: str) -> str:
    return (FIX / nazwa).read_text(encoding="utf-8")


# --- Premier ---------------------------------------------------------------

def test_premier_lista():
    sciezki, nastepna = premier.parsuj_liste(czytaj("premier_lista.md"))
    assert len(sciezki) == 24
    assert sciezki[0] == "/inventory/Used-2015-FREIGHTLINER-Cascadia-1FUJGBDV7FLGH8177-950.md"
    assert nastepna is not None and "page=2" in nastepna


def test_premier_lista_ostatnia_strona():
    tekst = czytaj("premier_lista.md").replace(
        " · next /inventory.md?condition=Used&make=FREIGHTLINER&model=Cascadia&price_max=60000&sort=price_asc&page=2", "")
    assert premier.parsuj_liste(tekst)[1] is None


def test_premier_szczegoly_baterie():
    url = "https://premiertruck.com/inventory/Used-2022-FREIGHTLINER-Cascadia-1FUJHHDR2NLMJ4500-966"
    o = premier.parsuj_szczegoly(czytaj("premier_SMJ4500.md"), url + ".md")
    assert o.zrodlo == "premier" and o.id == "1FUJHHDR2NLMJ4500"
    assert (o.rok, o.cena, o.przebieg, o.przelozenie) == (2022, 53999, 658969, 2.15)
    assert o.apu == "baterie"
    assert o.km == 455 and o.silnik == "Detroit DD15" and o.skrzynia == "DT12"
    assert o.dealer == "Premier Truck Group of Knoxville"
    assert o.telefon == "(865) 824-2400"
    assert o.lokalizacja == "Knoxville, Tennessee"
    assert o.link == url


def test_premier_szczegoly_spalinowe():
    o = premier.parsuj_szczegoly(czytaj("premier_SMC0313.md"), "https://premiertruck.com/x.md")
    assert o.apu == "spalinowe" and o.km == 400 and o.cena == 59900
    assert o.lokalizacja == "Strafford, Missouri"


def test_premier_day_cab_odrzucony():
    tekst = czytaj("premier_SMC0313.md").replace("Conventional Sleeper Truck", "Conventional Day Cab Truck")
    assert premier.parsuj_szczegoly(tekst, "https://premiertruck.com/x.md") is None


def test_premier_pobierz_przechodzi_strony_i_pomija_bledy():
    lista2 = "| 2021 FREIGHTLINER Cascadia | Used | X | /inventory/zly.md |\n"
    strony = {
        premier.url_listy(Filtr()): czytaj("premier_lista.md"),
        "https://premiertruck.com/inventory.md?condition=Used&make=FREIGHTLINER&model=Cascadia"
        "&price_max=60000&sort=price_asc&page=2": lista2,
    }

    class Klient:
        def tekst(self, url):
            if url in strony:
                return strony[url]
            if url.endswith("zly.md"):
                raise RuntimeError("404")
            return czytaj("premier_SMJ4500.md")

    skan = premier.pobierz(Klient(), Filtr())
    assert len(skan.oferty) == 24  # 24 szczegóły z 1. strony, zły link z 2. strony pominięty
    assert skan.problemy and "zly.md" in skan.problemy[0]  # pominięta oferta = skan częściowy


# --- Syverson --------------------------------------------------------------

def test_syverson_lista():
    oferty = {o.id: o for o in syverson.parsuj_liste(czytaj("syverson_lista.html"))}
    o = oferty["R46910"]
    assert (o.rok, o.cena, o.przebieg, o.przelozenie, o.apu) == (2022, 72900, 475405, 2.16, "baterie")
    assert o.link.endswith("SpecSheet_res?ID=16481168")
    assert o.dealer == "Dave Syverson Truck Centers" and o.telefon == "800-423-6663"
    bez_ceny = oferty["R46936"]
    assert bez_ceny.cena is None and bez_ceny.przelozenie == 2.28 and bez_ceny.apu == "baterie"
    assert oferty["R46917"].apu == "spalinowe"  # Carrier APU + „Battery Disconnect Switch”
    assert all("Day Cab" not in o.opis for o in oferty.values())
    assert "R46868" not in oferty  # day cab


# --- Fyda ------------------------------------------------------------------

def test_fyda_lista():
    oferty, stron = fyda.parsuj_liste(czytaj("fyda_lista.html"))
    assert stron == 6
    po_id = {o.id: o for o in oferty}
    assert "M2" not in " ".join(o.tytul for o in oferty)
    o = po_id["370820"]
    assert (o.rok, o.cena, o.przebieg, o.przelozenie, o.apu) == (2024, 119900, 347737, 2.28, "baterie")
    assert o.lokalizacja == "Youngstown OH" and o.km == 455
    assert o.link.startswith("https://www.fydafreightliner.com/")
    assert po_id["367969"].apu == "baterie"  # „electric APU” w opisie


def test_rejestr_zrodel():
    assert set(ZRODLA) == {"premier", "syverson", "fyda"}
