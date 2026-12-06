"""Jedna komenda: plik z CAM do ostatniej sekcji, z pomiarem frezu przez grblHAL."""
import pytest

from autolevel.__main__ import main
from autolevel.cykl import wykonaj
from autolevel.dlugosc_frezu import Sesja


def _cam(n=4, gleb=0.5):
    """Rowki w polu, które sonda (offset +60 mm w X) jeszcze dosięga."""
    L = ["G21 G90", "M3 S25000", "G4 P1", "G0 Z5"]
    for i in range(n):
        y = 80.0 + 20.0 * i
        L += [f"G0 X80 Y{y:.0f}", f"G1 Z-{gleb:.2f} F100", "G1 X160 F600", "G0 Z5"]
    L += ["M5", "M30"]
    return L


def test_cykl_od_cam_do_ostatniej_sekcji(tmp_path):
    sesja = tmp_path / "sesja.json"
    w = wykonaj(_cam(), sesja, glebokosc=0.5, krok=40)
    assert w["koniec"] == "zakonczone" and w["sekcje"] == "2/2"
    assert w["glebokosc_max_blad"] <= 0.05
    s = Sesja.wczytaj(sesja)
    assert s.oz(w["mapa"]) == pytest.approx(w["oz"])
    assert s.frez["z_cz"] == w["z_cz"]


def test_rysunek_wspornika(tmp_path):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cad"))
    import czujnik_dlugosci as R
    w = R.wymiary()
    assert w["polka"] > 20 and w["skok"] == 6.5
    dxf = R.dxf_wspornika(tmp_path / "wspornik.dxf")
    assert "LWPOLYLINE" in dxf.read_text(encoding="utf-8")
    png = R.arkusz(tmp_path / "arkusz.png")
    assert png.stat().st_size > 1000


def test_cli_cykl(tmp_path):
    z = tmp_path / "zadanie.nc"
    z.write_text("\n".join(_cam(n=2)) + "\n", encoding="utf-8")
    sesja = tmp_path / "s.json"
    assert main(["cykl", str(z), "--sesja", str(sesja), "--glebokosc", "0.5"]) == 0
    assert sesja.is_file()
